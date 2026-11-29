# Tiêm Mapper vào dịch vụ nghiệp vụ

Trong ứng dụng Java tích hợp MyBatis với Spring, service nên nhận mapper qua dependency injection thay vì tự mở `SqlSession` hoặc tự tạo đối tượng truy cập dữ liệu. Spring quản lý mapper như một bean proxy; proxy chuyển lời gọi phương thức Java sang mapped statement rồi thực thi qua `SqlSessionTemplate`.

Cách tổ chức này giúp service tập trung vào quy tắc nghiệp vụ và ranh giới giao dịch, còn mapper tập trung vào SQL, tham số và ánh xạ kết quả. Constructor injection làm quan hệ phụ thuộc rõ ràng và cho phép kiểm thử service mà không cần khởi động cơ sở dữ liệu cho mọi tình huống.

## 1. Mapper được tiêm thực chất là gì?

Giả sử có interface:

```java
public interface ProductMapper {
    Product findById(long id);
}
```

Ứng dụng không cần tự viết `ProductMapperImpl`. MyBatis-Spring tạo mapper proxy và đăng ký nó vào Spring container khi cấu hình scan đúng.

```mermaid
flowchart LR
    Request[Yêu cầu ứng dụng] --> Service[Service nghiệp vụ]
    Service --> Proxy[Mapper proxy do Spring quản lý]
    Proxy --> Template[SqlSessionTemplate]
    Template --> Session[SqlSession phù hợp với giao dịch]
    Session --> SQL[Mapped statement và JDBC]
    SQL --> DB[Cơ sở dữ liệu]
```

Service chỉ cần biết hợp đồng của interface. Cơ chế session, ánh xạ statement và kết nối được quản lý ở tầng tích hợp.

Điều này cũng giải thích vì sao một interface Java đơn thuần chưa đủ để inject: phải có bước đăng ký mapper bean, và mapper phải được gắn với factory/template phù hợp.

## 2. Constructor injection là cách dùng mặc định nên chọn

```java
@org.springframework.stereotype.Service
public class ProductQueryService {
    private final ProductMapper productMapper;

    public ProductQueryService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    public Product getRequired(long id) {
        Product product = productMapper.findById(id);
        if (product == null) {
            throw new ProductNotFoundException(id);
        }
        return product;
    }
}
```

Với một constructor duy nhất trong cách cấu hình Spring thông thường, không cần thêm `@Autowired` chỉ để Spring chọn constructor đó.

Lợi ích cụ thể:

- Đối tượng service không thể được tạo mà thiếu mapper bắt buộc.
- Field có thể là `final`, tránh thay phụ thuộc sau khi khởi tạo.
- Người đọc nhìn ngay được service phụ thuộc những thành phần nào.
- Unit test có thể truyền mapper giả lập qua constructor.

Field injection như `@Autowired private ProductMapper mapper;` vẫn có thể hoạt động, nhưng làm việc tạo service trong test và thể hiện phụ thuộc kém trực tiếp hơn. Không cần kết hợp nhiều kiểu injection cho cùng một phụ thuộc.

Quan trọng hơn, đừng viết `new ProductQueryService(...)` ở controller trong ứng dụng thực rồi kỳ vọng Spring áp dụng `@Transactional` hoặc các interceptor lên service tự tạo. Các thành phần cần cơ chế Spring nên được lấy từ container qua dependency injection.

## 3. Đăng ký mapper để Spring tìm thấy

Một cấu hình scan rõ ràng:

```java
@org.springframework.context.annotation.Configuration
@org.mybatis.spring.annotation.MapperScan(
    basePackages = "com.example.shop.persistence",
    sqlSessionTemplateRef = "shopSqlSessionTemplate"
)
public class MapperRegistrationConfig {
}
```

Các interface trong package được chọn sẽ được đăng ký theo cơ chế mapper scan. Với cách này, không cần gắn `@Mapper` lên từng interface chỉ để lặp lại cùng nhiệm vụ scan.

Một lựa chọn khác trong ứng dụng có hạ tầng tự cấu hình phù hợp, chẳng hạn MyBatis Spring Boot Starter, là dùng `@Mapper` cho từng interface để cơ chế scan tự động nhận biết:

```java
@org.apache.ibatis.annotations.Mapper
public interface ProductMapper {
    Product findById(long id);
}
```

Không nên giả định `@Mapper` một mình sẽ cấu hình mọi hạ tầng trong một Spring context bất kỳ. Vẫn cần MyBatis-Spring và cơ chế đăng ký mapper phù hợp.

Nên chọn một chiến lược scan nhất quán, giới hạn package đúng chỗ, tránh đăng ký cùng mapper nhiều lần qua các cấu hình chồng nhau. Đồng thời, component scan phải tìm thấy các class `@Service`; mapper scan không thay thế component scan của service.

## 4. Ví dụ nghiệp vụ: tạo đơn và trừ tồn kho

Ví dụ dùng hai mapper:

- `InventoryMapper` thực hiện cập nhật tồn kho có điều kiện.
- `PurchaseOrderMapper` ghi đơn hàng.

Service chịu trách nhiệm kiểm tra đầu vào, phối hợp hai thao tác và bảo đảm chúng thành một giao dịch khi nghiệp vụ yêu cầu.

Giả định bảng `stock` có một dòng cho mỗi `product_id`, và `purchase_order` có khóa chính `id`.

```sql
CREATE TABLE stock (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL
);
```

Schema minh họa có thể bổ sung constraint, khóa ngoại và các trường nghiệp vụ theo hệ quản trị cơ sở dữ liệu thực tế. Mã đơn hàng trong ví dụ do bên gọi cung cấp để không phụ thuộc cơ chế lấy khóa tự sinh.

### 4.1. Interface của các mapper

```java
package com.example.shop.persistence;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int reserve(@Param("productId") long productId,
                @Param("quantity") int quantity);
}
```

```java
package com.example.shop.persistence;

import org.apache.ibatis.annotations.Param;

public interface PurchaseOrderMapper {
    int insert(@Param("orderId") long orderId,
               @Param("productId") long productId,
               @Param("quantity") int quantity);
}
```

`@Param` làm tên tham số dùng trong XML rõ ràng, không phụ thuộc việc trình biên dịch có giữ tên tham số Java hay không.

### 4.2. SQL của InventoryMapper

```xml
<mapper namespace="com.example.shop.persistence.InventoryMapper">
    <update id="reserve">
        UPDATE stock
        SET available_quantity = available_quantity - #{quantity}
        WHERE product_id = #{productId}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

Dấu `>` được escape thành `&gt;` trong ví dụ XML. Giá trị tham số dùng `#{...}` để MyBatis bind qua JDBC, không ghép trực tiếp vào chuỗi SQL.

Điều kiện cập nhật nằm ngay trong câu SQL. Cách này tránh mô hình đọc tồn kho rồi quyết định trừ dựa trên một kết quả có thể đã cũ khi nhiều giao dịch chạy đồng thời.

### 4.3. SQL của PurchaseOrderMapper

```xml
<mapper namespace="com.example.shop.persistence.PurchaseOrderMapper">
    <insert id="insert">
        INSERT INTO purchase_order (id, product_id, quantity)
        VALUES (#{orderId}, #{productId}, #{quantity})
    </insert>
</mapper>
```

Tên `namespace` phải trùng tên đầy đủ của mapper interface; ID statement phải khớp phương thức. Inject được mapper bean không tự chứng minh các statement XML đã được nạp đúng.

## 5. Service nhận cả hai mapper qua constructor

Exception nghiệp vụ:

```java
package com.example.shop.service;

public class OutOfStockException extends RuntimeException {
    public OutOfStockException(long productId) {
        super("Không thể giữ đủ tồn kho cho sản phẩm " + productId);
    }
}
```

Service:

```java
package com.example.shop.service;

import com.example.shop.persistence.InventoryMapper;
import com.example.shop.persistence.PurchaseOrderMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {
    private final InventoryMapper inventoryMapper;
    private final PurchaseOrderMapper orderMapper;

    public CheckoutService(InventoryMapper inventoryMapper,
                           PurchaseOrderMapper orderMapper) {
        this.inventoryMapper = inventoryMapper;
        this.orderMapper = orderMapper;
    }

    @Transactional(transactionManager = "shopTransactionManager")
    public void placeOrder(long orderId, long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity phải lớn hơn 0");
        }

        int reserved = inventoryMapper.reserve(productId, quantity);
        if (reserved != 1) {
            throw new OutOfStockException(productId);
        }

        int inserted = orderMapper.insert(orderId, productId, quantity);
        if (inserted != 1) {
            throw new IllegalStateException("Không ghi được đúng một đơn hàng");
        }
    }
}
```

Ví dụ giả định executor thông thường, chẳng hạn `ExecutorType.SIMPLE`, nơi số dòng ảnh hưởng được nhận khi thực thi DML. Không áp dụng nguyên logic kiểm tra `int` này cho BATCH executor: mapper batch có thể trả giá trị đánh dấu trước khi JDBC thực thi thật.

Phân chia trách nhiệm:

| Phần việc | Nơi thực hiện |
|---|---|
| Số lượng đầu vào có hợp lệ không? | Service |
| SQL trừ tồn kho có điều kiện | Inventory mapper |
| Không giữ đủ tồn kho thì biểu đạt lỗi gì? | Service |
| SQL chèn đơn và ánh xạ tham số | Order mapper |
| Hai thao tác cùng commit hay rollback | Ranh giới giao dịch service và transaction manager |

Nếu insert đơn thất bại vì trùng khóa, exception runtime được truyền ra và Spring rollback phần giữ tồn kho theo quy tắc mặc định. Nếu hết tồn kho, mapper đơn không được gọi.

## 6. Hạ tầng để ví dụ dùng đúng session và giao dịch

Cấu hình trực tiếp dưới đây giả định đã có một bean `DataSource` và chỉ dùng một datasource cho ví dụ:

```java
package com.example.shop.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@ComponentScan("com.example.shop.service")
@MapperScan(
    basePackages = "com.example.shop.persistence",
    sqlSessionTemplateRef = "shopSqlSessionTemplate"
)
public class ShopPersistenceConfig {

    @Bean("shopSqlSessionFactory")
    public SqlSessionFactory shopSqlSessionFactory(DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean bean = new SqlSessionFactoryBean();
        bean.setDataSource(dataSource);
        bean.setMapperLocations(
            new PathMatchingResourcePatternResolver().getResources(
                "classpath*:mybatis/shop/*.xml"
            )
        );
        return bean.getObject();
    }

    @Bean("shopSqlSessionTemplate")
    public SqlSessionTemplate shopSqlSessionTemplate(
            @Qualifier("shopSqlSessionFactory")
            SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("shopTransactionManager")
    public PlatformTransactionManager shopTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Hai file XML ví dụ được đặt trong resources theo mẫu `mybatis/shop/*.xml`. Không dùng đồng thời cấu hình scan rút gọn ở phần trước và cấu hình đầy đủ này như hai nguồn đăng ký trùng nhau; chúng là các cách minh họa cùng quan hệ wiring.

Nếu Spring Boot Starter đã cung cấp factory, template và transaction manager phù hợp, có thể tái sử dụng chúng thay vì khai báo lại. Dù theo cách nào, factory và transaction manager phải dùng đúng cùng tài nguyên datasource để các mapper tham gia giao dịch dự kiến.

Một controller hoặc application service khác cần inject `CheckoutService` rồi gọi bean đó. Trong mô hình proxy Spring thông thường, lời gọi nội bộ `this.placeOrder(...)` không tự đi qua proxy giao dịch.

## 7. Tại sao không mở SqlSession trong service này?

Không cần viết thêm:

```java
// Không thêm mô hình quản lý session thủ công vào service đã dùng mapper bean.
SqlSession session = sqlSessionFactory.openSession();
ProductMapper mapper = session.getMapper(ProductMapper.class);
```

Khi mapper đã được Spring quản lý qua template, tự mở session tạo thêm một con đường truy cập dữ liệu với vòng đời khác. Điều này làm việc xác định session nào thuộc giao dịch trở nên khó khăn và có thể tách thao tác ra khỏi đơn vị công việc mong muốn.

Service cũng không gọi `commit()`, `rollback()` hoặc `close()` trên `SqlSessionTemplate`. Template không cho application code tự quản lý những thao tác này; Spring và MyBatis-Spring chịu trách nhiệm theo vòng đời giao dịch.

Với mapper bean dùng đúng template, service chỉ gọi các phương thức đã được định nghĩa trong hợp đồng mapper. Trường hợp cần thao tác chuyên biệt như flush batch phải được thiết kế rõ ràng với template và executor phù hợp, không rải việc mở/đóng session vào từng nhánh nghiệp vụ.

## 8. Ranh giới giữa quy tắc nghiệp vụ và SQL

Không có nghĩa mọi điều kiện đều phải nằm trong Java hoặc mọi điều kiện đều phải nằm trong SQL. Cần đặt từng phần ở nơi bảo đảm đúng nhất.

Trong ví dụ:

- `quantity > 0` là kiểm tra đầu vào mà service có thể thực hiện sớm.
- `available_quantity >= quantity` là điều kiện phải được kiểm tra cùng lúc cập nhật để chống cạnh tranh.
- “Nếu không giữ được tồn kho thì không tạo đơn” là quyết định phối hợp của service.

Service không nên nhận chuỗi SQL tùy ý từ controller rồi chuyển cho mapper. Hợp đồng mapper nên thể hiện thao tác dữ liệu có tên rõ ràng, tham số có kiểu và kết quả có ý nghĩa.

Mapper cũng không nên trở thành nơi gọi HTTP, gửi email hoặc quyết định toàn bộ luồng checkout. Những tác dụng phụ đó cần ranh giới riêng; chúng không tự rollback chỉ vì transaction JDBC thất bại.

Với hệ thống lớn, có thể đặt một repository hoặc một cổng truy cập dữ liệu giữa service và mapper nếu kiến trúc yêu cầu. Trong ứng dụng MyBatis trực tiếp, inject mapper vào service là lựa chọn hợp lệ; không cần thêm một lớp chỉ chuyển tiếp mọi phương thức mà không mang trách nhiệm rõ ràng.

## 9. Tiêm nhiều mapper và vấn đề định danh bean

Một service có thể nhận nhiều mapper qua constructor như ví dụ checkout. Nếu ứng dụng có nhiều bean cùng kiểu Java, Spring cần biết bean nào được chọn.

```java
public SomeService(
        @org.springframework.beans.factory.annotation.Qualifier("reportMapper")
        ReportMapper mapper) {
    this.mapper = mapper;
}
```

`reportMapper` phải là tên hoặc qualifier thực sự được cấu hình cho mapper bean. Viết một qualifier tùy ý không tự tạo hay đổi tên mapper.

Trong ứng dụng nhiều datasource, nên tổ chức package mapper theo tài nguyên và cấu hình mỗi `@MapperScan` với đúng `sqlSessionTemplateRef` hoặc `sqlSessionFactoryRef`. Tránh để một package bị nhiều scan bắt vào các factory khác nhau.

Một sơ đồ wiring cần đọc được:

```text
CheckoutService
  -> InventoryMapper, PurchaseOrderMapper
  -> shopSqlSessionTemplate
  -> shopSqlSessionFactory
  -> shop DataSource

@Transactional("shopTransactionManager")
  -> transaction manager quản lý đúng shop DataSource
```

Inject thành công chỉ chứng minh Spring tìm được bean. Nó chưa chứng minh mapper đang truy cập đúng database hoặc cùng giao dịch với mapper khác. Cần kiểm tra cả đường wiring và kiểm thử tích hợp.

## 10. Vòng đời service không phải vòng đời session

Service thường là singleton, mapper proxy và template cũng có thể dùng chung như bean. Session thực tế được MyBatis-Spring lấy theo ngữ cảnh giao dịch.

Vì vậy, không giữ dữ liệu của một request trong field service:

```java
// Không dùng field dùng chung để giữ trạng thái của từng đơn.
private long currentOrderId;
private int currentQuantity;
```

Hãy giữ chúng trong tham số và biến cục bộ. Việc mapper proxy an toàn để dùng chung không làm các field nghiệp vụ có thể thay đổi của service trở nên an toàn giữa nhiều luồng.

Tương tự, transaction JDBC thông thường không tự truyền qua `CompletableFuture`, `parallelStream()` hoặc `@Async`. Nếu tách việc giữ tồn kho và ghi đơn sang các luồng riêng, ví dụ giao dịch chung ở trên không còn được giữ nguyên chỉ nhờ cả hai đều dùng mapper bean.

## 11. Kiểm thử unit cho quyết định nghiệp vụ

Constructor injection cho phép test service bằng mapper mock mà không cần Spring context:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void doesNotCreateOrderWhenStockCannotBeReserved() {
        InventoryMapper inventory = mock(InventoryMapper.class);
        PurchaseOrderMapper orders = mock(PurchaseOrderMapper.class);
        CheckoutService service = new CheckoutService(inventory, orders);

        when(inventory.reserve(10L, 3)).thenReturn(0);

        assertThrows(OutOfStockException.class,
            () -> service.placeOrder(9001L, 10L, 3));

        verifyNoInteractions(orders);
    }
}
```

Các import của lớp service và mapper trong ví dụ test được bổ sung theo package dự án. Test này kiểm tra một hợp đồng có ý nghĩa: khi không giữ được tồn kho, service không tạo đơn.

Có thể kiểm tra thêm đầu vào không hợp lệ và kết quả bất thường từ mapper. Không cần mock `SqlSessionFactory` hay `SqlSessionTemplate` chỉ để test quyết định nghiệp vụ của service khi nó chỉ phụ thuộc mapper interface.

Việc dùng `new CheckoutService(...)` trong unit test là có chủ đích để kiểm tra logic thuần. Annotation `@Transactional` không được áp dụng trong test này. Vì vậy, test trên không chứng minh rollback hoặc SQL thực tế hoạt động.

## 12. Kiểm thử tích hợp cho wiring và giao dịch

Kiểm thử tích hợp cần Spring context thật, mapper XML thật và cơ sở dữ liệu thử nghiệm phù hợp.

Một kịch bản quan trọng:

1. Chuẩn bị tồn kho của sản phẩm là 5.
2. Chuẩn bị một đơn có `id = 9001` để lần insert sau bị trùng khóa.
3. Gọi `CheckoutService.placeOrder(9001, productId, 2)` qua bean Spring.
4. Xác nhận lời gọi thất bại.
5. Đọc bằng giao dịch/connection mới và xác nhận tồn kho vẫn là 5.

Kịch bản này chứng minh mapper tồn kho và mapper đơn cùng tham gia giao dịch được rollback, thay vì chỉ chứng minh cả hai phương thức đã được gọi.

Nên có thêm ca thành công và ca thiếu tồn kho. Nếu ứng dụng có nhiều datasource, kiểm tra dữ liệu ở đúng datasource đích để phát hiện mapper bị gắn nhầm factory.

Tránh để giao dịch tự động của test che khuất giao dịch service. Một test `@Transactional` có thể khiến service `REQUIRED` tham gia transaction test và chỉ rollback khi test kết thúc. Để kiểm tra ranh giới commit/rollback của chính service, có thể gọi từ test không có transaction bao ngoài hoặc chủ động điều khiển vòng đời giao dịch test.

## 13. Chẩn đoán lỗi tiêm mapper thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Không có bean của kiểu mapper | Package chưa được scan, cấu hình chưa được import, thiếu hạ tầng MyBatis-Spring |
| Không có bean service | Component scan không tìm thấy package service hoặc service được tạo bằng `new` |
| Có nhiều bean phù hợp | Đăng ký trùng, nhiều factory cùng tạo mapper, thiếu qualifier phù hợp |
| `Invalid bound statement` | XML chưa được nạp, sai namespace, sai ID phương thức hoặc đường resource |
| Inject thành công nhưng SQL chạy nhầm database | Mapper scan tham chiếu nhầm factory/template |
| Lỗi mapper thứ hai nhưng thay đổi đầu vẫn còn | Thiếu transaction thực sự, self-invocation, chọn sai transaction manager hoặc mapper ngoài tài nguyên đó |
| Test mock pass nhưng ứng dụng lỗi | Unit test chưa kiểm tra wiring, XML, TypeHandler hoặc database thật |
| Dùng BATCH rồi số dòng trả về bất thường | Đang dùng kết quả đánh dấu trước khi batch thực thi thay vì update count cuối cùng |

Không sửa các lỗi này bằng cách thêm `@Autowired` ở mọi chỗ. Hãy lần theo quan hệ service → mapper bean → template/factory → datasource và kiểm tra statement tương ứng.

## 14. Nguyên tắc sử dụng

Tiêm mapper qua constructor làm service có phụ thuộc rõ ràng, dễ kiểm thử và không phải sở hữu session thủ công. Mapper scan cùng cấu hình template/factory bảo đảm interface trở thành bean truy cập dữ liệu; transaction ở service bảo đảm các thao tác phối hợp đúng đơn vị nghiệp vụ.

Khi thêm một mapper vào service, hãy xác định hợp đồng tham số/kết quả, datasource mà mapper sử dụng và giao dịch mà lời gọi sẽ tham gia. Ba thông tin đó quan trọng hơn việc chỉ làm cho Spring khởi động hết lỗi injection.