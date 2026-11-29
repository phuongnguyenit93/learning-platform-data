# Tích hợp dịch vụ Spring với nhiều thao tác trong một giao dịch

Một nghiệp vụ thường cần nhiều câu SQL: tạo đơn hàng, trừ tồn kho, ghi dòng hàng và lưu dấu vết thay đổi. Nếu mỗi lời gọi mapper tự hoàn tất ở một phạm vi riêng, lỗi ở bước cuối có thể để lại dữ liệu dở dang. Bài thực hành này dùng service Spring làm ranh giới giao dịch cho toàn bộ nghiệp vụ.

Bài thuộc chương **Thực hành tổng hợp** của module **MYBATIS**. Mục tiêu là kết nối Mapper XML, `SqlSessionFactory`, datasource và transaction manager đúng cách, rồi chứng minh nhiều thao tác MyBatis cùng commit hoặc cùng rollback. Ví dụ dùng Spring Boot/MyBatis-Spring, một datasource PostgreSQL và executor có update count tức thời như SIMPLE.

## 1. Nghiệp vụ và bất biến

Thao tác `placeOrder` cần:

1. Tạo header đơn hàng và nhận id.
2. Với mỗi sản phẩm, trừ tồn kho nếu còn đủ.
3. Ghi dòng hàng.
4. Ghi dấu vết thay đổi tồn kho.
5. Trả kết quả khi method giao dịch kết thúc thành công qua Spring.

Bất biến:

- Không có tồn kho âm.
- Không có đơn thiếu các dòng dự kiến sau khi nghiệp vụ thành công.
- Mỗi dòng hàng có dấu vết trừ kho tương ứng.
- Nếu một sản phẩm không đủ hàng, không giữ header, dòng hàng hoặc lần trừ kho trước đó của nghiệp vụ.
- Tenant lấy từ ngữ cảnh đáng tin cậy và xuất hiện trong mọi thao tác.

Không có lời gọi thanh toán/email bên trong bài. Một giao dịch database cục bộ không tự rollback tác dụng phụ HTTP hoặc message ở hệ thống khác.

## 2. Schema PostgreSQL

```sql
CREATE TABLE inventory (
    tenant_id  bigint NOT NULL,
    product_id bigint NOT NULL,
    available  integer NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE purchase_order (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL,
    total     numeric(14, 2) NOT NULL CHECK (total >= 0),
    status    varchar(20) NOT NULL CHECK (status IN ('CREATED')),
    UNIQUE (tenant_id, id)
);

CREATE TABLE order_line (
    tenant_id  bigint NOT NULL,
    order_id   bigint NOT NULL,
    line_no    integer NOT NULL,
    product_id bigint NOT NULL,
    quantity   integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (tenant_id, order_id, line_no),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id)
        REFERENCES inventory (tenant_id, product_id)
);

CREATE TABLE inventory_change (
    tenant_id  bigint NOT NULL,
    order_id   bigint NOT NULL,
    product_id bigint NOT NULL,
    delta      integer NOT NULL CHECK (delta < 0),
    PRIMARY KEY (tenant_id, order_id, product_id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id)
        REFERENCES inventory (tenant_id, product_id)
);
```

Bài từ chối sản phẩm trùng trong cùng yêu cầu, nên khóa của `inventory_change` có ý nghĩa rõ. Nếu nghiệp vụ cho phép nhiều dòng cùng sản phẩm, cần gom hoặc thiết kế danh tính dấu vết khác.

Identity có thể có khoảng trống sau rollback; không dùng tính liên tục của id để kiểm tra tính nguyên tử.

## 3. Cấu hình một datasource và một transaction manager

Ví dụ cấu hình tài nguyên MyBatis:

```yaml
mybatis:
  mapper-locations: classpath*:/mybatis/order/*.xml
  configuration:
    default-executor-type: SIMPLE
```

Datasource được cấu hình theo project và cung cấp dưới dạng một bean `DataSource`. Cấu hình Java minh họa:

```java
@Configuration
@MapperScan("com.example.order")
public class OrderPersistenceConfiguration {
    @Bean
    public PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Các kiểu `Configuration`, `Bean`, `PlatformTransactionManager`, `DataSourceTransactionManager` thuộc Spring; `MapperScan` thuộc MyBatis-Spring và `DataSource` thuộc `javax.sql`.

Giả định starter tạo `SqlSessionFactory` từ chính datasource đó với tích hợp giao dịch MyBatis-Spring phù hợp. Nếu project đã có transaction manager đúng thì không cần khai báo thêm một bean trùng trách nhiệm.

Điều bắt buộc là factory của mapper và transaction manager phải quản lý đúng cùng datasource. Với nhiều datasource, cần chỉ rõ mapper/factory/template và transaction manager theo cấu hình project; không chọn chỉ vì tên bean trông giống nhau.

Không gọi `openSession()` riêng rồi `commit()` thủ công trong service bên dưới. Mapper Spring được quản lý sẽ tham gia phạm vi giao dịch qua cơ chế MyBatis-Spring.

## 4. Các kiểu Java

Command và kết quả có thể dùng record trong Java 17:

```java
package com.example.order;

import java.math.BigDecimal;
import java.util.List;

public record OrderItem(long productId, int quantity, BigDecimal unitPrice) {
}
```

```java
package com.example.order;

import java.util.List;

public record PlaceOrderCommand(List<OrderItem> items) {
    public PlaceOrderCommand {
        items = List.copyOf(items);
    }
}
```

```java
package com.example.order;

import java.math.BigDecimal;

public record OrderReceipt(long orderId, BigDecimal total) {
}
```

DTO header để nhận generated key:

```java
package com.example.order;

import java.math.BigDecimal;

public class OrderHeader {
    private Long id;
    private Long tenantId;
    private BigDecimal total;
    private String status;

    public OrderHeader() {
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }

    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal total) { this.total = total; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

Trong một project thật, mỗi kiểu public nằm ở file tương ứng. Việc dùng record cho command không yêu cầu MyBatis ánh xạ kết quả vào record trong bài này; mapper nhận các giá trị đã được service truyền rõ ràng.

## 5. Mapper interface

```java
package com.example.order;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    int insertOrder(@Param("order") OrderHeader order);

    int decreaseStock(
        @Param("tenantId") long tenantId,
        @Param("productId") long productId,
        @Param("quantity") int quantity
    );

    int insertLine(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId,
        @Param("lineNo") int lineNo,
        @Param("productId") long productId,
        @Param("quantity") int quantity,
        @Param("unitPrice") BigDecimal unitPrice
    );

    int insertStockChange(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId,
        @Param("productId") long productId,
        @Param("delta") int delta
    );

    OrderHeader findOrder(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );
}
```

Mọi tham số được đặt tên bằng `@Param`; XML không phụ thuộc tên mặc định hoặc thông tin tên tham số trong bytecode.

## 6. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderMapper">

  <resultMap id="orderHeaderResult"
             type="com.example.order.OrderHeader"
             autoMapping="false">
    <id property="id" column="id"/>
    <result property="tenantId" column="tenant_id"/>
    <result property="total" column="total"/>
    <result property="status" column="status"/>
  </resultMap>

  <insert id="insertOrder"
          useGeneratedKeys="true"
          keyProperty="order.id"
          keyColumn="id">
    INSERT INTO purchase_order (tenant_id, total, status)
    VALUES (
      #{order.tenantId,jdbcType=BIGINT},
      #{order.total,jdbcType=NUMERIC},
      #{order.status,jdbcType=VARCHAR}
    )
  </insert>

  <update id="decreaseStock">
    UPDATE inventory
    SET available = available - #{quantity,jdbcType=INTEGER}
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND product_id = #{productId,jdbcType=BIGINT}
      AND available &gt;= #{quantity,jdbcType=INTEGER}
  </update>

  <insert id="insertLine">
    INSERT INTO order_line
      (tenant_id, order_id, line_no, product_id, quantity, unit_price)
    VALUES (
      #{tenantId,jdbcType=BIGINT},
      #{orderId,jdbcType=BIGINT},
      #{lineNo,jdbcType=INTEGER},
      #{productId,jdbcType=BIGINT},
      #{quantity,jdbcType=INTEGER},
      #{unitPrice,jdbcType=NUMERIC}
    )
  </insert>

  <insert id="insertStockChange">
    INSERT INTO inventory_change (tenant_id, order_id, product_id, delta)
    VALUES (
      #{tenantId,jdbcType=BIGINT},
      #{orderId,jdbcType=BIGINT},
      #{productId,jdbcType=BIGINT},
      #{delta,jdbcType=INTEGER}
    )
  </insert>

  <select id="findOrder" resultMap="orderHeaderResult" useCache="false">
    SELECT id, tenant_id, total, status
    FROM purchase_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND id = #{orderId,jdbcType=BIGINT}
  </select>

</mapper>
```

Trừ tồn kho bằng một UPDATE có điều kiện tránh mẫu “SELECT kiểm tra rồi UPDATE không điều kiện” dễ có khoảng tranh chấp. Check constraint là lớp bảo vệ bổ sung.

Khi update count bằng 0, bài gộp trường hợp không có inventory và không đủ số lượng thành “không thể đáp ứng sản phẩm”. Nếu nghiệp vụ cần phân biệt, phải thiết kế cách kiểm tra phù hợp mà không bỏ điều kiện bảo vệ ở UPDATE.

## 7. Service làm ranh giới giao dịch

```java
package com.example.order;

import java.math.BigDecimal;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderMapper orderMapper;

    public OrderService(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(transactionManager = "transactionManager")
    public OrderReceipt placeOrder(long trustedTenantId,
                                   PlaceOrderCommand command) {
        List<OrderItem> items = validateAndSort(trustedTenantId, command);
        BigDecimal total = items.stream()
            .map(item -> item.unitPrice().multiply(
                BigDecimal.valueOf(item.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        OrderHeader order = new OrderHeader();
        order.setTenantId(trustedTenantId);
        order.setTotal(total);
        order.setStatus("CREATED");

        requireOne(orderMapper.insertOrder(order), "insertOrder");
        if (order.getId() == null) {
            throw new IllegalStateException("Missing generated order id");
        }

        int lineNo = 0;
        for (OrderItem item : items) {
            int changed = orderMapper.decreaseStock(
                trustedTenantId, item.productId(), item.quantity()
            );
            if (changed != 1) {
                throw new InsufficientStockException(item.productId());
            }

            requireOne(orderMapper.insertLine(
                trustedTenantId, order.getId(), ++lineNo,
                item.productId(), item.quantity(), item.unitPrice()
            ), "insertLine");

            requireOne(orderMapper.insertStockChange(
                trustedTenantId, order.getId(), item.productId(),
                -item.quantity()
            ), "insertStockChange");
        }

        return new OrderReceipt(order.getId(), total);
    }

    private static List<OrderItem> validateAndSort(
            long tenantId, PlaceOrderCommand command) {
        if (tenantId <= 0 || command == null
                || command.items().isEmpty() || command.items().size() > 100) {
            throw new IllegalArgumentException("Invalid order command");
        }

        Set<Long> products = new HashSet<>();
        for (OrderItem item : command.items()) {
            if (item.productId() <= 0
                    || item.quantity() <= 0 || item.quantity() > 10000
                    || item.unitPrice() == null
                    || item.unitPrice().signum() < 0
                    || item.unitPrice().scale() > 2
                    || !products.add(item.productId())) {
                throw new IllegalArgumentException("Invalid order item");
            }
        }
        return command.items().stream()
            .sorted(Comparator.comparingLong(OrderItem::productId))
            .toList();
    }

    private static void requireOne(int affected, String operation) {
        if (affected != 1) {
            throw new IllegalStateException(operation + " affected " + affected);
        }
    }
}
```

Ngoại lệ nghiệp vụ:

```java
package com.example.order;

public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(long productId) {
        super("Stock could not be reserved for product " + productId);
    }
}
```

Bài dùng unchecked exception để phù hợp quy tắc rollback mặc định thông thường của Spring. Nếu đổi sang checked exception, phải cấu hình rollback theo hợp đồng, chẳng hạn `rollbackFor` phù hợp, và kiểm thử lại.

Sắp xếp theo product id tạo thứ tự lấy khóa nhất quán cho các đơn có nhiều sản phẩm, giúp giảm một số nguy cơ deadlock. Nó không bảo đảm không thể có deadlock với mọi workload hoặc tác vụ khác; vẫn cần chính sách xử lý lỗi cạnh tranh phù hợp.

Trong ứng dụng thương mại, giá thường được tra từ nguồn đáng tin cậy hoặc kiểm tra theo báo giá, không tin tùy ý giá từ client. Tham số `unitPrice` ở bài là dữ liệu đã được lớp nghiệp vụ xác định để tập trung vào giao dịch.

## 8. Vì sao return chưa phải commit bên trong method?

Trong mô hình proxy Spring phổ biến:

```text
caller gọi bean proxy
  -> bắt đầu/tham gia giao dịch
  -> thực thi OrderService.placeOrder
  -> method tạo OrderReceipt
  -> interceptor hoàn tất giao dịch
  -> caller nhận kết quả nếu hoàn tất thành công
```

Receipt được tạo trong method trước bước hoàn tất do interceptor quản lý. Nếu commit thất bại, lời gọi qua proxy có thể ném lỗi thay vì trả receipt cho caller.

Không gọi `new OrderService(...)` rồi mong annotation tự có hiệu lực. Cũng không dựa vào self-invocation trên cùng instance để mở một giao dịch mới trong cơ chế proxy thông thường.

Toàn bộ code mapper trong bài chạy cùng luồng. Chuyển một phần sang `CompletableFuture` hoặc executor khác không tự mang theo giao dịch dựa trên luồng của Spring.

## 9. Kịch bản thành công

Chuẩn bị cho tenant thử:

```text
Sản phẩm 101: available = 10
Sản phẩm 202: available = 8
```

Gọi service qua bean Spring:

```java
OrderReceipt receipt = orderService.placeOrder(
    trustedTenantId,
    new PlaceOrderCommand(List.of(
        new OrderItem(101L, 2, new BigDecimal("10.00")),
        new OrderItem(202L, 3, new BigDecimal("20.00"))
    ))
);
```

Xác minh bằng phạm vi đọc độc lập sau khi lời gọi hoàn tất:

- Một header có total 80.00 và status CREATED.
- Hai dòng hàng có đúng số lượng và giá.
- Tồn kho lần lượt là 8 và 5.
- Hai dấu vết delta là -2 và -3.
- Không có thay đổi ở tenant khác.

Không chỉ kiểm tra `receipt.orderId() > 0`. Id đã sinh không chứng minh mọi thao tác sau đó đã được giữ cùng một giao dịch.

## 10. Kịch bản rollback sau khi đã làm một phần

Dùng tenant/dữ liệu thử độc lập:

```text
Sản phẩm 101: available = 10
Sản phẩm 202: available = 1
```

Yêu cầu vẫn mua 2 sản phẩm 101 và 3 sản phẩm 202. Do thứ tự product id, sản phẩm 101 được xử lý trước; sản phẩm 202 không đủ hàng.

Kỳ vọng:

1. Service ném `InsufficientStockException`.
2. Không có header của lần đặt đơn thất bại.
3. Không có dòng hàng hoặc inventory change của lần đó.
4. Tồn kho sản phẩm 101 trở lại 10, không giữ mức 8.
5. Tồn kho sản phẩm 202 vẫn là 1.

Trong dữ liệu thử được cô lập theo tenant, có thể so snapshot trước/sau hoặc đếm các hàng thuộc lần thử. Đừng giả định toàn bảng rỗng nếu nó còn fixture hoặc dữ liệu của test khác.

Kịch bản này chứng minh một ngoại lệ sau một số SQL thành công vẫn rollback toàn bộ phạm vi. Nếu chỉ gây lỗi trước mapper đầu tiên, test chưa chứng minh nhiều thao tác cùng một giao dịch.

## 11. Kiểm thử lỗi database và cạnh tranh

Bổ sung các ca:

| Ca kiểm thử | Điều cần chứng minh |
| --- | --- |
| Constraint lỗi ở thao tác sau | Các thay đổi trước đó rollback |
| Generated key không có theo cấu hình sai | Lỗi lan ra và header không bị giữ lại |
| Tenant không có inventory phù hợp | Không sửa inventory tenant khác |
| Hai yêu cầu cùng mua số lượng hạn chế | Không tồn kho âm; số đơn thành công phù hợp |
| Mapper/factory dùng sai datasource trong fixture cấu hình | Phát hiện ranh giới quản lý không đúng |
| Ngoại lệ bị bắt trong service | Test phát hiện hành vi commit ngoài mong muốn nếu lỗi bị nuốt |

Ca cạnh tranh cần dùng các giao dịch độc lập trên các luồng/tác vụ riêng, với đồng bộ điểm bắt đầu khi cần. Không chia sẻ một `SqlSession` thuần giữa hai luồng.

Không yêu cầu mọi deadlock hoặc lỗi cạnh tranh được tự retry trong cùng giao dịch đã lỗi. Nếu thêm retry, thường phải chạy lại toàn nghiệp vụ ở ranh giới giao dịch thích hợp, có giới hạn và cân nhắc idempotency.

## 12. Bẫy khi viết test giao dịch Spring

Một test được bọc sẵn trong `@Transactional` có thể làm service tham gia giao dịch của test; commit thật chưa xảy ra khi service trả về. Rollback cuối test cũng có thể che việc bạn đang kiểm tra sai ranh giới production.

Đối với bài này, một cách rõ ràng là:

- Chuẩn bị fixture trong phạm vi riêng.
- Gọi service qua bean thật mà không có giao dịch test bao ngoài ngoài ý muốn.
- Đọc xác minh bằng transaction/session mới sau khi service hoàn tất hoặc ném lỗi.
- Dọn dữ liệu bằng cơ chế test có kiểm soát.

Nếu dùng `TransactionTemplate` trong test để tạo các phạm vi, ghi rõ phạm vi nào chuẩn bị, ghi nghiệp vụ và đọc xác minh. Không dùng cùng persistence context/cache làm bằng chứng dữ liệu đã commit nếu chưa kiểm tra database độc lập.

## 13. Những cách tích hợp làm mất tính nguyên tử

- Tự mở session rồi commit riêng trong một helper.
- Đặt `REQUIRES_NEW` cho một phần nghiệp vụ mà vẫn kỳ vọng rollback cùng phần ngoài.
- Dùng mapper thuộc datasource khác nhưng chỉ có một transaction manager cục bộ.
- Bắt ngoại lệ, log rồi trả kết quả như thành công.
- Chạy thao tác con ở luồng khác mà không thiết kế phạm vi giao dịch riêng.
- Chuyển sang BATCH nhưng vẫn kiểm tra update count ngay sau mỗi mapper call.
- Gọi hệ thống ngoài rồi giả định rollback database sẽ đảo tác dụng bên ngoài.

Nếu nghiệp vụ thực sự cần nhiều database hoặc hệ thống ngoài, phải chọn thiết kế phối hợp phù hợp. Giao dịch cục bộ trong bài chỉ bảo vệ tài nguyên database mà transaction manager đang quản lý.

## 14. Quan sát khi chạy bài

Gắn trace id để nối service và các statement. Ghi nhận lỗi theo giai đoạn: tạo header, trừ kho, ghi dòng, ghi dấu vết hoặc commit.

Có thể bật log một namespace với dữ liệu giả để xem thứ tự SQL. Không cần ghi toàn bộ command chứa dữ liệu người dùng. Khi lỗi, giữ cause JDBC và mã lỗi thay vì chỉ in `getMessage()`.

Đo thời gian giữ connection và giao dịch khi tăng số item. Bài giới hạn tối đa 100 item để hợp đồng có biên, nhưng con số phù hợp thực tế cần dựa vào workload. Một transaction dài vẫn có chi phí lock và tài nguyên dù nguyên tử đúng.

Không thêm cache cấp hai như một bước mặc định của bài. Trước hết kiểm chứng tính đúng của ghi/đọc và invalidation nếu sau này có nhu cầu cache.

## 15. Điều kiện hoàn thành

1. Mapper, factory, datasource và transaction manager được nối đúng.
2. Service là ranh giới giao dịch thực sự qua cơ chế Spring.
3. Nhiều SQL có tenant và tham số rõ, generated key được dùng đúng.
4. Thành công tạo đủ header, dòng, dấu vết và tồn kho đúng.
5. Lỗi sau thao tác đầu rollback toàn bộ phạm vi đã thiết kế.
6. Test đọc độc lập và không bị giao dịch test che kết quả commit.
7. Các giới hạn về batch, nhiều datasource, luồng khác và tác dụng ngoài database được hiểu đúng.

Một dịch vụ Spring tích hợp MyBatis tốt đặt SQL rõ ở mapper và đặt tính nguyên tử ở đúng ranh giới nghiệp vụ. Bằng chứng quan trọng là trạng thái dữ liệu sau cả đường thành công lẫn đường thất bại, không chỉ sự hiện diện của annotation `@Transactional`.