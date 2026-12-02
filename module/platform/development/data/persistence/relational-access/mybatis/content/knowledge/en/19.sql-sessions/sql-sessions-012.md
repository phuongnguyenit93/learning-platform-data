# Tránh giữ Mapper hoặc kết quả tải lười vượt vòng đời phiên

Một Mapper lấy từ `SqlSession` thuần là proxy dùng session đã cấp cho nó. Một kết quả có quan hệ lazy lại có thể mang logic nạp dữ liệu chưa được thực thi. Cả hai đều không nên bị coi như dữ liệu Java hoàn chỉnh có thể giữ lại hoặc chuyển sang nơi khác mà không quan tâm vòng đời truy cập database.

Mục tiêu không phải giữ session mở lâu hơn để mọi đối tượng tiếp tục hoạt động. Mục tiêu là đặt việc truy cập database vào một phạm vi rõ, rồi trả ra dữ liệu đã đủ cho nơi sử dụng. Cần phân biệt raw Mapper, Mapper bean do MyBatis-Spring quản lý, DTO đã nạp đầy đủ và đối tượng còn quan hệ chưa tải.

## 1. Phân loại đúng thứ đang được giữ lại

| Đối tượng | Có thể mang phụ thuộc thực thi? | Cách quản lý phù hợp |
|---|---|---|
| Mapper lấy từ raw `SqlSession` | Có, proxy giữ session | Dùng trong phạm vi raw session sở hữu nó |
| Mapper bean MyBatis-Spring | Đi qua template quản lý session | Có thể inject theo vòng đời framework đã cấu hình |
| DTO chỉ có các giá trị đã nạp | Không cần truy vấn thêm để đọc các giá trị đó | Có thể trả khỏi phạm vi session |
| Đối tượng có quan hệ lazy chưa tải | Có logic nạp khi truy cập thuộc tính/trigger | Hoàn thiện dữ liệu cần dùng trước khi ra ranh giới |
| Cursor/luồng kết quả chưa tiêu thụ | Còn phụ thuộc tài nguyên đọc | Tiêu thụ và đóng trong phạm vi tài nguyên phù hợp |

Một object có field `id`, `status` đã được nạp không chứng minh `customer` hoặc `lines` cũng đã được nạp. Tương tự, một interface Mapper không có field trong mã nguồn không có nghĩa proxy của nó không giữ tài nguyên thực thi.

## 2. Raw Mapper không tự chuyển sang session khác

Ví dụ lỗi:

```java
public OrderMapper createOrderMapper() {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        return session.getMapper(OrderMapper.class);
    }
}
```

Khi phương thức trả về, session đã đóng. Mapper vẫn gắn với session cũ; việc gọi SQL sau đó không tự tạo session mới cho proxy.

Một biến thể khác là lưu raw Mapper vào field của một service sống lâu dài hoặc cache static. Nếu session đóng, proxy hết phạm vi sử dụng; nếu giữ session mở mãi, tài nguyên, giao dịch và cache cục bộ bị kéo dài qua các công việc không liên quan.

Với MyBatis thuần, giữ factory và lấy Mapper tại phạm vi công việc:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    // Gọi Mapper trong khối này.
}
```

Mapper không cần close riêng. Session được mở bởi mã gọi phải được đóng. Phạm vi Mapper và session được mô tả trong [hướng dẫn MyBatis](https://mybatis.org/mybatis-3/getting-started.html#scope-and-lifecycle).

## 3. Tải lười có thể xảy ra sau khi truy vấn cha đã hoàn tất

Giả sử `purchase_order` và `customer` đều có `tenant_id`; định danh được phân biệt trong từng tenant. Đối tượng đơn hàng chứa một thuộc tính `Customer customer`.

Mapper khách hàng:

```java
package com.example.orders;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerMapper {
    @Select({
        "SELECT id, name FROM customer",
        "WHERE tenant_id = #{tenantId} AND id = #{customerId}"
    })
    Customer findByKey(@Param("tenantId") Long tenantId,
                       @Param("customerId") Long customerId);
}
```

Mapper đơn hàng:

```java
package com.example.orders;

import org.apache.ibatis.annotations.One;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.mapping.FetchType;

public interface OrderMapper {
    @Select({
        "SELECT id, tenant_id, customer_id, status",
        "FROM purchase_order",
        "WHERE tenant_id = #{tenantId} AND id = #{orderId}"
    })
    @Results(id = "orderDetailMap", value = {
        @Result(column = "id", property = "id", id = true),
        @Result(column = "status", property = "status"),
        @Result(
            column = "{tenantId=tenant_id,customerId=customer_id}",
            property = "customer",
            one = @One(
                select = "com.example.orders.CustomerMapper.findByKey",
                fetchType = FetchType.LAZY
            )
        )
    })
    OrderDetail findById(@Param("tenantId") Long tenantId,
                         @Param("orderId") Long orderId);
}
```

Các lớp nhận kết quả dùng JavaBean có thể tạo proxy:

```java
package com.example.orders;

public class Customer {
    private Long id;
    private String name;

    public Customer() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

```java
package com.example.orders;

public class OrderDetail {
    private Long id;
    private String status;
    private Customer customer;

    public OrderDetail() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Customer getCustomer() { return customer; }
    public void setCustomer(Customer customer) { this.customer = customer; }
}
```

Ví dụ giả định hai Mapper được đăng ký đúng và cơ chế proxy lazy phù hợp có sẵn. Lớp chứa thuộc tính lazy và các phương thức cần được chặn không nên bị thiết kế theo cách ngăn proxy hoạt động.

Khi gọi `findById`, truy vấn đơn hàng có thể hoàn tất trong khi `customer` chưa được truy vấn. Lời gọi `getCustomer()` sau đó có thể là thời điểm database được truy cập.

## 4. MyBatis không luôn báo lỗi ngay khi lazy load sau close

Một hiểu nhầm là “mọi truy cập lazy sau khi session đóng chắc chắn ném lỗi”. Với MyBatis, không thể dựa vào quy tắc đó cho mọi cấu hình.

Trong triển khai tải lười, nếu executor gốc đã đóng hoặc việc tải diễn ra ở thread khác, MyBatis có thể tạo executor mới dựa trên `Environment`, datasource và transaction factory. Nếu thiếu cấu hình hoặc tài nguyên cần thiết, việc nạp có thể thất bại. Cơ chế này được thể hiện trong [ResultLoader của MyBatis](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/loader/ResultLoader.html).

Điều cần rút ra:

```text
Đọc quan hệ ngoài phạm vi ban đầu
    -> Có thể lỗi.
    -> Cũng có thể phát sinh SQL mới với ngữ cảnh thực thi khác.
```

Trường hợp chạy được vẫn có thể không đáp ứng hợp đồng ứng dụng:

- Truy vấn con không còn thuộc giao dịch đọc cha ban đầu.
- Một connection khác có thể cần được cấp.
- Dữ liệu con có thể được đọc tại thời điểm khác dữ liệu cha.
- Lỗi database có thể xuất hiện ở bước serialize hoặc xử lý phản hồi.
- Số lượng truy vấn bị dời sang một tầng mà service không còn kiểm soát rõ.

Không cần kỳ vọng một exception mang tên của một ORM khác để phát hiện vấn đề. Với MyBatis, kiểm tra thời điểm và ngữ cảnh chạy SQL quan trọng hơn việc chỉ chờ “lỗi lazy”.

## 5. Ví dụ trả đồ thị lazy ra ngoài service

```java
public OrderDetail findOrder(Long tenantId, Long orderId) {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        OrderMapper mapper = session.getMapper(OrderMapper.class);
        return mapper.findById(tenantId, orderId);
    }
}
```

Đoạn mã không trả Mapper, nhưng vẫn có thể trả một đối tượng chưa hoàn thiện. Controller hoặc serializer gọi:

```java
OrderDetail order = service.findOrder(10L, 100L);
String customerName = order.getCustomer().getName();
```

Việc lấy tên có thể kích hoạt truy vấn sau khi session đọc cha đã đóng. Ngoài vấn đề vòng đời còn có trường hợp không có khách hàng phù hợp, nên mã dùng kết quả cũng phải xử lý null theo nghiệp vụ.

Nếu một giao dịch khác đổi tên khách hàng giữa hai lần đọc, phản hồi có thể chứa trạng thái đơn hàng ở thời điểm trước và tên khách hàng ở thời điểm sau. Việc object Java đã được tạo không biến toàn bộ đồ thị thành một snapshot nhất quán.

## 6. Trả DTO hoàn chỉnh trước khi rời phạm vi đọc

Với Java 17, một DTO phản hồi đơn giản có thể là record:

```java
package com.example.orders;

public record OrderResponse(Long id, String status, String customerName) {
}
```

Hàm chuyển đổi chủ động truy cập quan hệ cần cho phản hồi:

```java
package com.example.orders;

public final class OrderResponses {
    private OrderResponses() {}

    public static OrderResponse from(OrderDetail order) {
        Customer customer = order.getCustomer();
        String customerName = customer == null ? null : customer.getName();
        return new OrderResponse(order.getId(), order.getStatus(), customerName);
    }
}
```

Với MyBatis thuần, thực hiện chuyển đổi trước khi đóng session:

```java
public OrderResponse findOrderResponse(Long tenantId, Long orderId) {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        OrderMapper mapper = session.getMapper(OrderMapper.class);
        OrderDetail order = mapper.findById(tenantId, orderId);
        if (order == null) {
            throw new java.util.NoSuchElementException("Không tìm thấy đơn hàng");
        }
        return OrderResponses.from(order);
    }
}
```

Sau khi phương thức trả về, `OrderResponse` chỉ chứa các giá trị đã đọc. Việc serializer truy cập record không cần gọi lại Mapper hoặc lazy loader của mô hình persistence.

Nếu DTO chứa danh sách, cần chuyển từng phần tử thành DTO đã hoàn chỉnh và sao chép collection theo hợp đồng. Chỉ sao chép một `List` nhưng giữ các phần tử còn proxy/lazy bên trong chưa tạo ra ranh giới dữ liệu đầy đủ.

Nạp trong cùng phạm vi đọc giúp kiểm soát transaction, nhưng mức nhất quán giữa nhiều statement còn phụ thuộc mức cô lập và hành vi database. Nếu yêu cầu một snapshot nghiêm ngặt, phải thiết kế thêm chiến lược đọc/giao dịch phù hợp; DTO không tự tạo snapshot database.

## 7. Với Spring, nạp và chuyển đổi trong phương thức service có giao dịch

```java
package com.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {
    private final OrderMapper orderMapper;

    public OrderQueryService(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(readOnly = true)
    public OrderResponse findResponse(Long tenantId, Long orderId) {
        OrderDetail order = orderMapper.findById(tenantId, orderId);
        if (order == null) {
            throw new java.util.NoSuchElementException("Không tìm thấy đơn hàng");
        }
        return OrderResponses.from(order);
    }
}
```

Ví dụ giả định service được gọi qua proxy giao dịch Spring, Mapper được quản lý bởi MyBatis-Spring và factory dùng đúng datasource/transaction manager. `readOnly = true` diễn đạt cách dùng giao dịch đọc; nó không tự bảo đảm mọi statement thấy một snapshot bất biến ở mọi database.

Mapper inject ở field là Mapper bean của framework, không phải raw Mapper được tạo rồi tách khỏi session. `SqlSessionTemplate` quản lý việc chọn session theo giao dịch hiện tại. Vì vậy, có thể giữ bean này trong service theo cấu hình thông thường; không đánh đồng nó với việc cache raw Mapper. Xem [tài liệu SqlSessionTemplate](https://mybatis.org/spring/sqlsession.html).

Đừng mở raw session khác bên trong hàm chuyển DTO rồi kỳ vọng nó thuộc cùng giao dịch đọc đang có. Mục đích của hàm chuyển đổi là hoàn tất dữ liệu theo phạm vi đã được service quản lý.

## 8. Chọn chiến lược nạp theo dữ liệu thực sự cần

DTO không phải lý do để tải toàn bộ đồ thị rồi mới bỏ phần lớn dữ liệu. Có thể chọn một chiến lược thích hợp ngay từ truy vấn:

| Nhu cầu | Hướng đọc đáng cân nhắc |
|---|---|
| Một chi tiết cần khách hàng và vài quan hệ | Nạp có chủ đích trong service, rồi tạo DTO |
| Màn hình chỉ cần tên khách hàng | Projection join lấy đúng các cột cần dùng |
| Danh sách nhiều đơn hàng và dòng hàng | Đọc theo tập khóa, nhóm kết quả, kiểm soát N+1 |
| Quan hệ luôn được dùng trong ca sử dụng | Mapping eager hoặc truy vấn riêng phục vụ ca đó |
| Quan hệ ít khi được dùng ở bên trong một phạm vi kiểm soát | Lazy có thể hữu ích nếu kiểm chứng thời điểm tải |

Chuyển mọi quan hệ thành eager có thể làm tăng lượng dữ liệu và số truy vấn. Giữ mọi quan hệ lazy rồi để serializer quyết định cũng làm chi phí khó dự đoán. Điều cần chọn là hợp đồng dữ liệu của từng ca sử dụng.

Với nested select, danh sách `N` bản ghi cha và việc truy cập quan hệ của mọi phần tử vẫn có thể dẫn đến N+1. Lazy chỉ trì hoãn việc tải; không tự gom các khóa thành một truy vấn batch.

## 9. Logger, debugger và serializer có thể kích hoạt tải

Tải lười không chỉ xuất hiện tại một dòng mã nghiệp vụ gọi getter một cách dễ thấy. Những thao tác sau có thể truy cập thuộc tính hoặc kích hoạt trigger:

- In cả đối tượng bằng `toString()`.
- Serializer đọc các getter để tạo JSON.
- Debugger tự mở rộng hoặc đánh giá đối tượng.
- `equals`/`hashCode` được thiết kế dựa trên quan hệ.
- Đưa đối tượng vào một cấu trúc dữ liệu làm gọi các phương thức đó.

MyBatis có các thiết lập `aggressiveLazyLoading` và `lazyLoadTriggerMethods`. Chúng ảnh hưởng hành vi nạp, vì vậy cần kiểm soát khi đếm truy vấn hoặc chẩn đoán lazy loading. Xem [cấu hình lazy loading](https://mybatis.org/mybatis-3/configuration.html#settings).

Không dùng `toString()` như một kỹ thuật “khởi tạo toàn bộ đồ thị” trước khi đóng session. Nó phụ thuộc cấu hình, có thể nạp nhiều hơn cần thiết và không làm lộ hợp đồng dữ liệu mà phản hồi thật sự yêu cầu.

Khi kiểm thử thời điểm SQL chạy, ghi nhận số truy vấn trước khi in hoặc serialize đối tượng. Nếu không, chính bước quan sát có thể thay đổi hành vi đang đo.

## 10. Cache, hàng đợi và tác vụ bất đồng bộ cần dữ liệu rõ ràng

Không lưu raw Mapper hoặc raw session vào cache, HTTP session hay thông điệp công việc. Cũng không mặc định một object có thể serialize là một payload persistence độc lập và ổn định.

Nếu gửi việc sang thread khác, ưu tiên một trong hai hợp đồng:

```text
Gửi định danh + ngữ cảnh nghiệp vụ cần thiết
    -> Task mở phạm vi đọc/ghi riêng tại thời điểm thực thi.

Gửi DTO snapshot đã hoàn chỉnh
    -> Task xử lý đúng dữ liệu tại thời điểm snapshot được tạo.
```

Hai cách này có ý nghĩa khác nhau: gửi id nghĩa là task có thể đọc trạng thái mới hơn; gửi snapshot nghĩa là task dùng dữ liệu đã chụp. Cần chọn theo nghiệp vụ, không để quyết định vô tình phụ thuộc một getter lazy.

Ví dụ sai phạm vi raw Mapper:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    executor.submit(() -> mapper.findById(10L, 100L));
}
```

Task có thể chạy sau close hoặc cùng lúc với thread sở hữu session. Mỗi tác vụ cần tài nguyên của chính phạm vi công việc, không capture raw Mapper từ tác vụ gọi.

Việc lazy loader có thể tạo executor khác khi đổi thread không làm toàn bộ đồ thị mutable trở thành an toàn cho truy cập đồng thời. Với Spring, transaction gắn với thread thông thường cũng không tự đi theo một task mới.

## 11. Không kéo dài session chỉ để trì hoãn thiết kế dữ liệu

Giữ session mở đến lúc render phản hồi có thể khiến truy vấn phát sinh ở tầng giao diện, giữ tài nguyên lâu hơn và làm điểm lỗi database xuất hiện muộn. Một kiến trúc có chủ đích có thể quy định phạm vi đọc rộng hơn, nhưng cần nắm rõ số truy vấn, giao dịch và trách nhiệm đóng tài nguyên.

Trong phần lớn service truy vấn có hợp đồng phản hồi rõ, cách dễ kiểm soát là kết thúc việc lấy dữ liệu ở service. Đừng để controller, template, serializer hoặc tác vụ log trở thành nơi ngầm quyết định dữ liệu nào phải nạp.

Nếu phản hồi quá lớn để nạp hết vào bộ nhớ, thiết kế streaming/chunking hoặc Cursor với phạm vi tài nguyên tường minh. Không trả một con trỏ đọc chưa tiêu thụ sau khi đã đóng session rồi kỳ vọng nó hoạt động như một danh sách hoàn chỉnh.

Đóng session đúng hạn và trả dữ liệu đã hoàn tất là hai việc bổ sung nhau. Không cần hy sinh việc đóng tài nguyên để che một hợp đồng lazy chưa rõ.

## 12. Kiểm chứng ranh giới dữ liệu và thời điểm truy vấn

Một mục tiêu kiểm chứng hữu ích là: sau khi service trả DTO, việc đọc hoặc serialize DTO không tạo thêm SQL.

| Tình huống | Điều cần quan sát |
|---|---|
| Raw Mapper bị gọi sau close trong fixture kiểm thử | Phát hiện việc dùng proxy ngoài phạm vi |
| Chỉ đọc trường scalar đã có | Không nạp quan hệ ngoài ý muốn theo cấu hình đã chọn |
| Truy cập customer trong service | SQL quan hệ chạy tại phạm vi đọc được quản lý |
| Serialize OrderResponse sau service | Không phát sinh truy vấn mới |
| Không có customer phù hợp | DTO biểu diễn null hoặc trạng thái thay thế theo hợp đồng |
| Logger/debugger đụng đồ thị lazy | Nhận biết các trigger làm thay đổi số truy vấn |
| Danh sách nhiều bản ghi cha | Đếm truy vấn để phát hiện N+1 |
| Chuyển sang thread khác | Không capture raw Mapper hoặc đồ thị chưa hoàn tất |
| Dữ liệu bị đổi giữa đọc cha và con | Đáp ứng mức nhất quán mà sản phẩm yêu cầu |
| Cache payload phản hồi | Không giữ proxy chưa tải hoặc tài nguyên persistence |

Không viết kiểm thử mặc định rằng mọi lazy access sau close đều phải ném cùng một exception; hành vi còn phụ thuộc cấu hình và khả năng mở executor mới. Thay vào đó, kiểm chứng hợp đồng ứng dụng: SQL diễn ra ở đâu, kết quả đã đầy đủ chưa và có truy vấn nào rò ra ngoài phạm vi service không.

Mock Mapper không tái hiện được proxy lazy hay ngữ cảnh session. Cần dùng cấu hình MyBatis thực tế, kiểm soát cache và quan sát truy vấn theo đúng đường tích hợp đang dùng.

Ranh giới nên rõ ở cả hai phía: proxy thực thi ở lại với cơ chế quản lý session của nó, còn dữ liệu đưa ra ngoài là dữ liệu đã được chuẩn bị cho nơi sử dụng. Cách tổ chức đó giúp MyBatis giữ quyền kiểm soát SQL mà ứng dụng không phụ thuộc các lần tải ngầm vượt khỏi vòng đời phiên.