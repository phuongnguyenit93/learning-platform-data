# Đặt ranh giới giữa Service, Repository và Mapper

Trong ứng dụng Java dùng MyBatis, `Service`, `Repository` và `Mapper` có thể cùng xuất hiện trên đường đi đến cơ sở dữ liệu. Nếu không phân định trách nhiệm, service dễ chứa SQL và quy tắc ánh xạ, repository trở thành một lớp chuyển tiếp không có ý nghĩa, còn mapper bị giao cả quyết định nghiệp vụ lẫn quản lý giao dịch.

Không có yêu cầu rằng mọi ứng dụng MyBatis đều phải có đủ ba lớp. Điều cần thiết là xác định nơi sở hữu use case, hợp đồng lưu trữ và chi tiết SQL. Từ đó mới quyết định có cần một repository riêng hay service gọi mapper trực tiếp đã đủ rõ.

## 1. Ba vai trò giải quyết ba nhóm câu hỏi

| Vai trò | Câu hỏi chính | Trách nhiệm điển hình |
|---|---|---|
| Service ứng dụng | Use case này cần diễn ra như thế nào? | Điều phối thao tác, áp dụng chính sách truy cập, gọi hành vi nghiệp vụ, xác định ranh giới giao dịch |
| Repository | Mô hình hoặc tập dữ liệu nghiệp vụ được lưu và khôi phục qua hợp đồng nào? | Che chi tiết lưu trữ, tạo mô hình từ dữ liệu, phối hợp các mapper cần thiết cho một thao tác lưu trữ |
| MyBatis Mapper | SQL nào chạy và dữ liệu Java được truyền, nhận ra sao? | Khai báo statement, tham số, `resultMap`, kiểu kết quả, key generation và kết quả cập nhật |

Quy tắc nghiệp vụ có thể nằm trong domain object, domain service hoặc một service phù hợp với độ phức tạp ứng dụng. Service ứng dụng điều phối việc áp dụng quy tắc đó; không nhất thiết phải chứa toàn bộ các điều kiện nghiệp vụ trong thân phương thức của nó.

Repository ở đây là một vai trò thiết kế. Nó không đồng nghĩa với JPA repository và không được tạo tự động chỉ vì lớp có annotation `@Repository`.

MyBatis Mapper cũng không phải một entity manager. Nó ánh xạ các statement được khai báo; việc gọi một phương thức Java không tự khiến MyBatis suy ra mọi thao tác lưu object graph.

## 2. Hai cấu trúc hợp lệ

### Service gọi Mapper trực tiếp

```text
Controller / tác nhân đầu vào
    → Service
        → Mapper
            → SQL / Database
```

Cấu trúc này phù hợp khi:

- Ứng dụng chủ yếu là các use case CRUD hoặc truy vấn có hợp đồng đơn giản.
- Kiểu dữ liệu mà service cần không khác đáng kể kiểu mapper trả về.
- Chưa có việc tải và lưu một mô hình phức tạp qua nhiều statement.
- Dependency vào MyBatis ở phần ứng dụng là một lựa chọn đã được chấp nhận.

Service vẫn giữ nghiệp vụ và giao dịch; mapper vẫn giữ SQL và mapping. Không cần tạo một repository chỉ để viết lại tất cả phương thức mapper với cùng tên, tham số và kiểu trả về.

### Service gọi Repository, Repository dùng Mapper

```text
Controller / tác nhân đầu vào
    → Service
        → Repository interface
            → MyBatis repository implementation
                → Một hoặc nhiều Mapper
                    → SQL / Database
```

Cấu trúc này hữu ích khi:

- Domain model cần độc lập với cấu trúc hàng dữ liệu.
- Một thao tác tải hoặc lưu cần nhiều statement.
- Cần tập trung việc chuyển đổi giữa dữ liệu lưu trữ và mô hình nghiệp vụ.
- Cần một hợp đồng lưu trữ ổn định, không để service biết statement hoặc XML cụ thể.
- Có nhiều adapter lưu trữ thực sự hoặc cần bảo vệ ranh giới module.

Khả năng đổi database trong tương lai không phải lý do duy nhất để thêm repository. Giá trị thường gặp hơn là làm rõ ranh giới hiện tại và giảm kiến thức về lưu trữ mà service phải nắm.

Hai cách có thể cùng tồn tại nếu có quy ước rõ. Ví dụ các thao tác ghi vào domain model đi qua repository, còn một màn hình báo cáo dùng một query component riêng trả projection. Tránh để cùng một hành vi ghi khi thì qua repository, khi thì đi thẳng mapper và bỏ qua bất biến mà repository đang bảo đảm.

## 3. Ranh giới bằng ví dụ hủy đơn hàng

Giả sử hệ thống có quy tắc đơn giản:

- Chỉ đơn ở trạng thái `CREATED` mới được hủy.
- Đơn thuộc một tenant xác định.
- Mỗi thay đổi trạng thái có kiểm tra version để tránh ghi đè thay đổi đồng thời.

Ví dụ chỉ xét phần trạng thái của đơn hàng, không mô hình hóa thanh toán, hoàn tiền hay tồn kho. Những hành vi đó cần use case và quy tắc riêng nếu có trong hệ thống thật.

Luồng mong muốn:

```mermaid
sequenceDiagram
    participant S as OrderService
    participant R as OrderRepository
    participant M as OrderMapper
    participant DB as Database
    S->>R: findById(tenantId, orderId)
    R->>M: selectById(tenantId, orderId)
    M->>DB: SELECT trạng thái và version
    DB-->>M: Dữ liệu lưu trữ
    M-->>R: OrderData
    R-->>S: Order
    S->>S: order.cancel() kiểm tra quy tắc
    S->>R: save(order đã hủy)
    R->>M: updateStatus(..., expectedVersion)
    M->>DB: UPDATE có điều kiện version
    DB-->>M: Số dòng cập nhật
    M-->>R: affectedRows
    R-->>S: Order có version mới hoặc lỗi xung đột
```

Ranh giới giao dịch bao quanh use case, không phải từng mũi tên riêng lẻ.

## 4. Domain giữ quy tắc; Repository công bố hợp đồng

Ví dụ domain dùng Java 17 để biểu diễn một giá trị bất biến:

```java
package com.example.order.domain;

import java.util.Objects;

public record Order(
    long tenantId,
    long id,
    OrderStatus status,
    long version
) {
    public Order {
        Objects.requireNonNull(status, "status");
        if (tenantId <= 0 || id <= 0 || version < 0) {
            throw new IllegalArgumentException("Invalid order identity/version");
        }
    }

    public Order cancel() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException("Order cannot be cancelled");
        }
        return new Order(tenantId, id, OrderStatus.CANCELLED, version);
    }
}
```

```java
package com.example.order.domain;

public enum OrderStatus {
    CREATED,
    SHIPPED,
    CANCELLED
}
```

`cancel()` biết quy tắc trạng thái nhưng không biết SQL, JDBC, XML hoặc `SqlSession`. Version chưa tăng tại đây vì chưa có thao tác lưu thành công.

Hợp đồng repository:

```java
package com.example.order.domain;

import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(long tenantId, long orderId);

    // Hợp đồng ví dụ: lưu trạng thái của một đơn đã tồn tại,
    // kiểm tra version và trả về đối tượng có version mới.
    Order save(Order order);
}
```

Tên `save` cần có ngữ nghĩa được thống nhất. Trong ví dụ nó không có nghĩa upsert, không tự tạo đơn mới và không cập nhật mọi bảng liên quan đến một đơn hàng. Nếu tên `updateStatus` diễn đạt hợp đồng của dự án rõ hơn, có thể chọn tên đó.

Repository interface không cần lộ `MappedStatement`, `RowBounds`, `BoundSql`, `SqlSession` hoặc JDBC connection. Nếu service cần các kiểu này chỉ để thực hiện thao tác nghiệp vụ, abstraction lưu trữ có thể đang bị rò rỉ.

## 5. Service điều phối và đặt ranh giới giao dịch

```java
package com.example.order.application;

import java.util.NoSuchElementException;

import com.example.order.domain.Order;
import com.example.order.domain.OrderRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Order cancel(long tenantId, long orderId) {
        Order current = repository.findById(tenantId, orderId)
            .orElseThrow(() -> new NoSuchElementException("Order not found"));

        Order cancelled = current.cancel();
        return repository.save(cancelled);
    }
}
```

Trong ứng dụng thật, tenant và quyền thao tác phải được xác định từ ngữ cảnh đã xác thực hoặc được kiểm tra theo chính sách phù hợp. Việc mapper có điều kiện tenant giúp giới hạn dữ liệu nhưng không thay thế mọi quyết định phân quyền.

Service không cần biết XML có tên gì hoặc điều kiện version được viết bằng SQL nào. Nó biết hợp đồng repository có thể báo xung đột khi dữ liệu đã đổi.

Các điểm về Spring cần giữ rõ:

- `@Transactional` có hiệu lực theo cơ chế quản lý giao dịch đã cấu hình, thường qua proxy. Gọi nội bộ một phương thức trên chính đối tượng có thể không đi qua proxy.
- Dùng `new OrderService(...)` trong unit test không tự tạo giao dịch Spring.
- Cấu hình transaction manager, datasource và MyBatis factory phải tương thích để các lời gọi tham gia cùng giao dịch.
- Rollback mặc định của Spring thường áp dụng cho `RuntimeException` và `Error`; nếu use case dùng checked exception cần cấu hình rollback phù hợp.
- Repository không nên tự mở một giao dịch `REQUIRES_NEW` cho từng statement nếu use case cần tính nguyên tử chung.

## 6. Mapper sở hữu SQL và ánh xạ dữ liệu

Mapper phía MyBatis:

```java
package com.example.order.persistence.mybatis;

import com.example.order.domain.OrderStatus;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderData selectById(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );

    int updateStatus(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId,
        @Param("status") OrderStatus status,
        @Param("expectedVersion") long expectedVersion
    );
}
```

`OrderData` là JavaBean dữ liệu lưu trữ với các thuộc tính `tenantId`, `id`, `status`, `version`, có constructor không tham số và getter/setter phù hợp. Trong ví dụ, `status` của bean là `String`, được chuyển sang enum ở adapter.

XML:

```xml
<mapper namespace="com.example.order.persistence.mybatis.OrderMapper">
  <resultMap id="orderData"
             type="com.example.order.persistence.mybatis.OrderData">
    <id property="id" column="id"/>
    <result property="tenantId" column="tenant_id"/>
    <result property="status" column="status"/>
    <result property="version" column="version"/>
  </resultMap>

  <select id="selectById" resultMap="orderData">
    SELECT tenant_id, id, status, version
    FROM orders
    WHERE tenant_id = #{tenantId}
      AND id = #{orderId}
  </select>

  <update id="updateStatus">
    UPDATE orders
    SET status = #{status},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{orderId}
      AND version = #{expectedVersion}
  </update>
</mapper>
```

Ví dụ giả định bảng có khóa hoặc ràng buộc duy nhất phù hợp cho định danh đơn trong tenant, `version` không null và mọi đường ghi liên quan đều tuân thủ quy ước tăng version. Enum được ghi theo tên với cách xử lý enum mặc định phù hợp; nếu dự án lưu mã khác tên enum, cần cấu hình `TypeHandler` tương ứng.

Mapper không kiểm tra toàn bộ luật “đơn này có được hủy hay không”. Tuy nhiên, việc SQL có điều kiện version là cần thiết để bảo vệ cập nhật trước cạnh tranh đồng thời. Đưa quy tắc nghiệp vụ ra khỏi mapper không có nghĩa loại bỏ các ràng buộc an toàn dữ liệu khỏi SQL và database.

## 7. Repository adapter chuyển đổi dữ liệu và diễn giải kết quả lưu

```java
package com.example.order.persistence.mybatis;

import java.util.Optional;

import com.example.order.domain.Order;
import com.example.order.domain.OrderRepository;
import com.example.order.domain.OrderStatus;
import org.springframework.stereotype.Repository;

@Repository
public class MyBatisOrderRepository implements OrderRepository {
    private final OrderMapper mapper;

    public MyBatisOrderRepository(OrderMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(long tenantId, long orderId) {
        return Optional.ofNullable(mapper.selectById(tenantId, orderId))
            .map(row -> new Order(
                row.getTenantId(),
                row.getId(),
                OrderStatus.valueOf(row.getStatus()),
                row.getVersion()
            ));
    }

    @Override
    public Order save(Order order) {
        int affectedRows = mapper.updateStatus(
            order.tenantId(),
            order.id(),
            order.status(),
            order.version()
        );

        if (affectedRows != 1) {
            throw new OrderWriteConflictException(order.id());
        }

        return new Order(
            order.tenantId(),
            order.id(),
            order.status(),
            order.version() + 1
        );
    }
}
```

Một exception của hợp đồng ghi có thể là:

```java
package com.example.order.persistence.mybatis;

public class OrderWriteConflictException extends RuntimeException {
    public OrderWriteConflictException(long orderId) {
        super("Order could not be updated: " + orderId);
    }
}
```

Nếu application layer cần bắt loại lỗi này để đưa ra chính sách xử lý, nên đặt loại exception ở một package hợp đồng mà application được phép phụ thuộc, chẳng hạn cạnh repository interface. Không bắt application import một lớp nội bộ của adapter chỉ để hiểu lỗi thuộc hợp đồng lưu trữ.

Trong dự án thật, có thể phân biệt xung đột version, bản ghi không còn tồn tại và vi phạm bất biến kỹ thuật theo nhu cầu. Một `UPDATE` trả 0 không tự cho biết chính xác nguyên nhân; adapter không nên khẳng định đã biết một nguyên nhân mà dữ liệu trả về chưa chứng minh.

### Vì sao adapter này có giá trị?

Nó thực hiện các công việc mà service không cần biết:

- Chuyển dữ liệu hàng thành domain object.
- Chuyển ngữ nghĩa số dòng cập nhật thành hợp đồng thành công hoặc xung đột.
- Quản lý cách version sau lưu được phản ánh ra đối tượng trả về.
- Tập trung dependency vào mapper cụ thể.

Nếu adapter chỉ gọi `mapper.find(...)` rồi trả nguyên cùng kiểu dữ liệu mà không có ranh giới cần bảo vệ, lợi ích có thể nhỏ hơn chi phí thêm lớp.

### Giới hạn liên quan tới batch

Ví dụ `save(...)` giả định statement được thực thi ngay để số dòng trả về có ý nghĩa kiểm tra. Với `ExecutorType.BATCH`, không thể dùng nguyên cách diễn giải này cho giá trị trả về trước khi flush.

Nếu muốn dùng batch, hợp đồng repository phải thể hiện lúc nào SQL thực sự chạy, lúc nào lỗi hoặc xung đột được xác định và cách xử lý kết quả flush. Không thay executor bằng BATCH rồi giữ nguyên mọi giả định của thao tác lưu tức thời.

## 8. Repository có được gọi nhiều Mapper không?

Có, nếu việc đó phục vụ một hợp đồng lưu trữ gắn kết. Ví dụ tải một aggregate đơn hàng có thể cần:

```text
OrderRepository.findById
    → OrderHeaderMapper.selectById
    → OrderItemMapper.selectByOrderId
    → ghép thành Order
```

Service chỉ cần biết nó nhận một `Order` theo hợp đồng. Repository không cần công bố chi tiết tải thành hai statement hay một câu JOIN.

Tương tự, lưu một aggregate có thể cần lưu header và các dòng hàng. Ranh giới giao dịch phải bảo vệ toàn bộ thao tác theo use case. Nếu repository có thể được gọi độc lập ngoài service, dự án cần xác định hợp đồng giao dịch của nó thay vì ngầm giả định lúc nào cũng có transaction.

Không nên để repository gọi API gửi email, xử lý hoàn tiền hoặc quyết định quy trình phê duyệt. Đó là điều phối nghiệp vụ hoặc tích hợp ngoài phạm vi lưu trữ. Nếu cần ghi outbox cùng giao dịch, hãy thiết kế rõ ai quyết định sự kiện nào được phát ra và adapter nào chịu trách nhiệm lưu bản ghi.

## 9. Quy tắc nào nằm ở đâu?

| Công việc | Vị trí khởi đầu hợp lý | Lưu ý |
|---|---|---|
| Kiểm tra người dùng có quyền hủy đơn | Chính sách truy cập và service/use case | Tenant trong SQL vẫn cần đúng |
| Kiểm tra trạng thái có cho phép hủy | Domain model hoặc nơi sở hữu luật nghiệp vụ | Không chỉ dựa vào tên method mapper |
| Điều phối hủy đơn và giải phóng giữ hàng | Service/use case | Xác định giao dịch và dependency giữa miền |
| SELECT, UPDATE, JOIN, ORDER BY | Mapper SQL | Cần đúng dialect và hiệu năng |
| Ánh xạ cột sang thuộc tính | `resultMap`, annotation hoặc cấu hình MyBatis | Không cần tự lặp lại ở service |
| Chuyển Row thành aggregate | Repository adapter khi có ranh giới này | Không bắt buộc nếu mapper đã trả kiểu phù hợp |
| Enum/JSON và kiểu JDBC | `TypeHandler` theo quy ước lưu trữ | Tách khỏi quy tắc nghiệp vụ |
| Diễn giải số dòng cập nhật có điều kiện | Repository adapter hoặc service trong kiến trúc trực tiếp | Phải nhất quán với batch và hợp đồng lỗi |
| Quyết định retry một use case | Tầng điều phối phù hợp | Cần đọc lại và đánh giá lại trạng thái |
| Commit/rollback use case | Quản lý giao dịch ở ranh giới ứng dụng | Không commit riêng từng mapper ngoài ý muốn |

Một quy tắc có thể cần được bảo vệ ở nhiều tầng với mục đích khác nhau. Ví dụ domain kiểm tra chuyển trạng thái hợp lệ, còn database giữ constraint và SQL kiểm tra version. Các bảo vệ này bổ sung cho nhau.

## 10. Các kiểu rò rỉ ranh giới thường gặp

### Service biết statement ID và thao tác SqlSession trực tiếp khắp nơi

Nếu service liên tục gọi `selectList("namespace.statement", ...)`, thay đổi namespace trở thành thay đổi nghiệp vụ trên diện rộng và kiểm tra kiểu yếu hơn. Mapper interface thường tạo hợp đồng Java rõ hơn.

Có những thành phần hạ tầng cần dùng `SqlSession` trực tiếp, nhưng nên giới hạn dependency đó ở nơi có trách nhiệm kỹ thuật cụ thể.

### Mapper trở thành nơi điều phối use case

Một mapper method hoặc provider không nên gọi gửi thông báo, lấy dữ liệu từ nhiều dịch vụ ngoài rồi quyết định nghiệp vụ tiếp theo. Các hành vi này làm SQL khó kiểm chứng và giao dịch khó hiểu.

SQL có thể chứa phép tính hoặc điều kiện nghiệp vụ để thực thi hiệu quả và an toàn, nhưng quyền sở hữu luật và hợp đồng của phép tính cần được thể hiện rõ trong thiết kế.

### Repository chỉ đổi tên mọi phương thức Mapper

Một lớp có hàng chục phương thức cùng tên, cùng tham số và cùng kiểu trả về với mapper có thể chỉ tạo thêm thao tác tìm kiếm khi đọc mã. Hãy xác định ranh giới nào nó bảo vệ. Nếu chưa có, kiến trúc service gọi mapper trực tiếp có thể phù hợp hơn.

### Repository che hết lỗi thành null hoặc false

`findById` trả `Optional.empty()` cho trường hợp không tìm thấy khác với lỗi kết nối database. Bắt mọi exception rồi trả rỗng biến sự cố hạ tầng thành kết quả nghiệp vụ sai.

Tương tự, trả `false` cho mọi lỗi lưu khiến service không phân biệt được xung đột, dữ liệu không hợp lệ và hệ thống không hoạt động. Hợp đồng lỗi nên đủ rõ cho quyết định của người gọi.

### Giữ một transaction cho thao tác chậm ngoài database mà không chủ ý

Gửi HTTP request hoặc chờ xử lý lâu trong giao dịch có thể kéo dài thời gian giữ connection và khóa. Service là nơi đủ ngữ cảnh để thiết kế ranh giới, chọn outbox hoặc điều phối phù hợp nếu cần.

Annotation `@Transactional` không tự làm một HTTP call hoặc hai datasource độc lập trở thành một phần nguyên tử của cùng giao dịch cục bộ.

### Trả Cursor ra ngoài mà không có hợp đồng vòng đời

Nếu repository trả `Cursor` hoặc kiểu streaming, người gọi cần biết ai giữ session, ai đóng tài nguyên và giao dịch sống tới khi nào. Không thể bọc cursor trong một tên miền nghiệp vụ rồi bỏ qua vòng đời MyBatis/JDBC.

Nếu không cần streaming, trả kết quả đã nạp với giới hạn thích hợp có thể là hợp đồng dễ sử dụng hơn.

## 11. Kiểm thử theo trách nhiệm

### Domain hoặc quy tắc nghiệp vụ

Kiểm tra các trạng thái được và không được phép hủy mà không cần database. Những test này chứng minh luật, không chứng minh SQL.

### Service ứng dụng

Dùng repository giả hoặc mock khi cần kiểm chứng điều phối: không tìm thấy đơn, hủy thành công, quy tắc từ chối hoặc repository báo xung đột. Không cần dựng MyBatis chỉ để kiểm tra service gọi đúng hợp đồng.

Mock repository không chứng minh transaction rollback hoạt động. Cần test tích hợp cho ranh giới giao dịch nếu đó là phần quan trọng của use case.

### Repository và Mapper

Dùng database kiểm thử phù hợp để kiểm tra SQL, binding, `resultMap`, chuyển đổi kiểu, tenant và optimistic locking. Với ví dụ trên, hai thao tác đọc cùng version rồi cùng cập nhật phải không thể đều ghi thành công bằng cùng expected version.

Nếu mọi đường ghi đều tuân thủ version, một thao tác thành công sẽ khiến thao tác còn lại thất bại điều kiện version. Test cần kiểm tra dữ liệu cuối và phản ứng của adapter, không chỉ kiểm tra một giá trị trả về.

### Giao dịch tích hợp

Thực thi use case qua thành phần Spring được quản lý, tạo một lỗi sau một phần công việc và kiểm tra dữ liệu đã rollback theo hợp đồng. Nếu test tự bọc sẵn transaction, cần hiểu nó có thể che giấu việc service thực tế chưa được cấu hình transaction đúng.

Một bộ kiểm thử có ranh giới rõ giúp tìm lỗi nhanh: luật sai nằm ở domain, SQL sai nằm ở mapper, chuyển đổi hoặc diễn giải lưu trữ sai nằm ở adapter, còn thứ tự và ranh giới use case nằm ở service.

## 12. Cách quyết định có cần Repository

Hãy xét các câu hỏi cụ thể:

1. Service có đang biết quá nhiều về cấu trúc bảng hoặc nhiều statement cần để khôi phục một mô hình không?
2. Có logic chuyển đổi và diễn giải kết quả lưu trữ lặp ở nhiều service không?
3. Có một hợp đồng lưu trữ ổn định đáng để bảo vệ khỏi MyBatis không?
4. Repository dự kiến sẽ làm gì ngoài việc gọi lại mapper cùng tên?
5. Nhóm có thể giải thích ai sở hữu giao dịch, lỗi và quy tắc nghiệp vụ sau khi thêm lớp đó không?

Nếu câu trả lời chỉ là “mọi dự án đều có repository”, chưa đủ cơ sở để thêm tầng. Nếu repository giúp tập trung một hợp đồng thực sự, nó có thể làm service đơn giản và domain độc lập hơn mà vẫn giữ SQL tường minh trong MyBatis.

Ranh giới hữu ích là ranh giới làm trách nhiệm dễ kiểm chứng: service sở hữu use case, repository sở hữu hợp đồng lưu trữ khi cần, mapper sở hữu statement và mapping. Số lượng lớp nên theo mức độ phức tạp thực tế của ứng dụng.