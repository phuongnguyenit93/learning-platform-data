# Nguy cơ tải quan hệ ngoài thời điểm dự kiến

Trong MyBatis, một lệnh gọi Mapper có thể trả về đối tượng mà một số quan hệ vẫn chưa được nạp. Khi chương trình truy cập các thuộc tính đó, MyBatis mới thực hiện câu SQL tương ứng. Đây là cơ chế tải trì hoãn (*lazy loading*) của quan hệ dùng nested select.

Cơ chế này hữu ích khi quan hệ có thể không được sử dụng. Tuy nhiên, nó cũng làm thời điểm chạy SQL lệch khỏi thời điểm gọi Mapper: một dòng ghi log, quá trình chuyển đối tượng thành JSON hoặc thao tác xem biến trong debugger có thể trở thành nơi phát sinh truy vấn.

Trong chương **Quan hệ dữ liệu** của module **MYBATIS**, mục tiêu của bài này là nhận biết các điểm kích hoạt ngoài dự kiến và thiết kế cách tải dữ liệu có thể quan sát, kiểm thử và kiểm soát trong ứng dụng Java.

## 1. Một đối tượng được trả về chưa chắc đã chứa đủ dữ liệu

Giả sử ứng dụng có đơn hàng và khách hàng:

```java
public class Order {
    private Long id;
    private String orderNumber;
    private Long customerId;
    private Customer customer;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public Customer getCustomer() {
        return customer;
    }

    public void setCustomer(Customer customer) {
        this.customer = customer;
    }
}
```

Lớp `Customer` là JavaBean có các thuộc tính `id`, `name` cùng getter và setter. Mapper ánh xạ quan hệ bằng nested select:

```xml
<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderWithLazyCustomer"
               type="com.example.order.Order">
        <id property="id" column="id"/>
        <result property="orderNumber" column="order_number"/>
        <result property="customerId" column="customer_id"/>

        <association property="customer"
                     javaType="com.example.customer.Customer"
                     column="customer_id"
                     select="selectCustomerById"
                     fetchType="lazy"/>
    </resultMap>

    <select id="selectById"
            resultMap="orderWithLazyCustomer">
        SELECT id, order_number, customer_id
        FROM orders
        WHERE id = #{id}
    </select>

    <select id="selectCustomerById"
            resultType="com.example.customer.Customer">
        SELECT id, name
        FROM customers
        WHERE id = #{id}
    </select>

</mapper>
```

Interface Java tương ứng:

```java
public interface OrderMapper {
    Order selectById(@Param("id") long id);

    Customer selectCustomerById(@Param("id") long id);
}
```

`select="selectCustomerById"` tham chiếu statement trong cùng namespace. Giá trị `customer_id` lấy từ hàng kết quả của đơn hàng được dùng làm tham số cho truy vấn khách hàng.

Với quan hệ này, luồng xử lý có thể diễn ra như sau:

```java
Order order = mapper.selectById(100L);

// Các cột này đã nằm trong kết quả truy vấn đơn hàng.
Long orderId = order.getId();
String number = order.getOrderNumber();

// Điểm này có thể chạy SELECT customers.
String customerName = order.getCustomer().getName();
```

MyBatis gắn cơ chế tải trì hoãn vào đối tượng trả về thông qua proxy. Đối tượng vẫn được sử dụng theo kiểu `Order`, nhưng một lời gọi phương thức có thể làm MyBatis nạp quan hệ trước khi trả kết quả.

Không nên suy luận rằng `customer` bằng `null` trước khi gọi getter, hoặc có thể kiểm tra trạng thái chưa nạp bằng `getCustomer() == null`. Chính phép kiểm tra qua getter đã có thể kích hoạt việc tải.

### Phạm vi của cơ chế

Ở ví dụ này, khả năng tải trì hoãn đến từ `association` có `select`. `collection` dùng nested select cũng có vấn đề tương tự.

Nếu dữ liệu quan hệ được lấy ngay bằng một câu JOIN rồi ánh xạ bằng nested results, các hàng quan hệ đã đi qua JDBC trong câu SQL ban đầu. Thêm ý tưởng “lazy” vào thiết kế đối tượng không làm các hàng JOIN đó được tải ở một thời điểm khác. Cần phân biệt chiến lược lấy dữ liệu với cách tổ chức đối tượng Java.

## 2. Những cấu hình quyết định phạm vi kích hoạt

Ba thiết lập cần đọc cùng nhau là:

| Thiết lập | Ý nghĩa cần quan tâm |
| --- | --- |
| `lazyLoadingEnabled` | Bật hoặc tắt lazy loading ở mức cấu hình chung. |
| `fetchType` trên `association` hoặc `collection` | Chọn `lazy` hoặc `eager` cho quan hệ dùng nested select, ghi đè lựa chọn chung cho quan hệ đó. |
| `aggressiveLazyLoading` | Khi bật, việc gọi phương thức trên đối tượng có thể làm nạp mọi quan hệ trì hoãn của đối tượng. Khi tắt, MyBatis có thể tải theo thuộc tính được truy cập, trừ các phương thức kích hoạt được cấu hình riêng. |
| `lazyLoadTriggerMethods` | Danh sách tên phương thức mà khi được gọi sẽ kích hoạt việc tải các quan hệ trì hoãn. |

Ví dụ cấu hình để phân tích hành vi một cách rõ ràng:

```xml
<configuration>
    <settings>
        <setting name="lazyLoadingEnabled" value="true"/>
        <setting name="aggressiveLazyLoading" value="false"/>
        <setting name="lazyLoadTriggerMethods"
                 value="equals,clone,hashCode,toString"/>
    </settings>
</configuration>
```

Đây là lựa chọn minh họa được khai báo tường minh. Khi làm việc trên dự án thực tế, hãy kiểm tra cấu hình thực sự đang được nạp và phiên bản MyBatis đang sử dụng.

Với cấu hình trên, `aggressiveLazyLoading=false` không có nghĩa là chỉ getter của quan hệ mới có thể chạy SQL. `toString()`, `equals()` hoặc `hashCode()` vẫn có thể là điểm kích hoạt vì nằm trong `lazyLoadTriggerMethods`.

Ngoài ra, nếu một phương thức do ứng dụng viết tự gọi `getCustomer()`, nó vẫn có thể kích hoạt tải khách hàng ngay cả khi tên phương thức đó không nằm trong danh sách trigger.

Các cấu hình này điều khiển cách proxy tải dữ liệu. Chúng không thay thế việc thiết kế ranh giới dữ liệu và không đảm bảo rằng mọi thư viện đều chỉ truy cập các thuộc tính mong muốn.

## 3. Những điểm thường làm quan hệ được nạp bất ngờ

### 3.1. Ghi log đối tượng

```java
Order order = mapper.selectById(100L);
log.info("Loaded order: {}", order);
```

Logger thường cần biểu diễn đối tượng thành chuỗi khi thực sự ghi bản tin. Nếu `toString` là trigger, thao tác đó có thể tải các quan hệ còn chờ.

Ngay cả khi bỏ `toString` khỏi danh sách trigger, cách triển khai `toString()` của lớp vẫn quan trọng:

```java
@Override
public String toString() {
    return "Order{id=" + getId()
        + ", customerName=" + getCustomer().getName() + "}";
}
```

Phương thức trên trực tiếp gọi getter quan hệ. Khi được thực thi, nó vẫn có thể phát sinh truy vấn.

Một dạng khác còn dễ bị bỏ sót hơn:

```java
log.debug("Customer name: {}", order.getCustomer().getName());
```

Đối số Java được tính trước khi gọi `debug`. Vì vậy, getter vẫn được thực thi khi mức DEBUG bị tắt. Cú pháp log có placeholder chỉ tránh một số chi phí định dạng; nó không trì hoãn việc tính đối số Java thông thường.

Nếu mục tiêu chỉ là xác nhận đơn hàng đã được đọc, hãy log những giá trị đã có:

```java
log.info("Loaded order id={}, number={}, customerId={}",
    order.getId(),
    order.getOrderNumber(),
    order.getCustomerId());
```

Cách log này phù hợp khi các thuộc tính vô hướng trên đã được nạp và cấu hình proxy không bật chế độ tải mọi quan hệ khi gọi bất kỳ phương thức nào.

### 3.2. Chuyển đối tượng sang JSON

```java
@GetMapping("/orders/{id}")
public Order getOrder(@PathVariable long id) {
    return orderService.findById(id);
}
```

Một bộ tuần tự hóa JSON có thể tìm và gọi các getter để tạo response. Khi tới `getCustomer()`, nó có thể phát sinh truy vấn.

Các hệ quả thường gặp:

- SQL chạy sau khi phương thức service đã trả về.
- Một endpoint chỉ định lấy thông tin đơn hàng lại đọc cả dữ liệu khách hàng.
- Thêm một thuộc tính vào response có thể làm số truy vấn tăng.
- Quan hệ hai chiều có thể gây vòng lặp khi tuần tự hóa, ngoài vấn đề tải dữ liệu.
- Lỗi truy vấn có thể xuất hiện trong giai đoạn ghi HTTP response.

Hành vi cụ thể phụ thuộc thư viện và cấu hình tuần tự hóa. Điều cần kiểm soát là không để hình dạng response vô tình quyết định cách truy cập cơ sở dữ liệu.

### 3.3. So sánh, băm và đưa vào collection

```java
Set<Order> orders = new HashSet<>();
orders.add(order);
```

`HashSet` cần tính `hashCode()`. Nếu phương thức này là trigger, việc thêm phần tử có thể nạp quan hệ.

Tương tự, `contains()`, `equals()` hoặc một thao tác loại trùng có thể làm SQL xuất hiện ở nơi không có lời gọi Mapper rõ ràng.

Nếu dùng Lombok hoặc công cụ sinh code, hãy xem cấu trúc `equals`, `hashCode` và `toString` được sinh. Việc đưa quan hệ vào các phương thức này có thể tạo thêm truy vấn, vòng lặp hoặc chi phí lớn. Loại quan hệ khỏi code được sinh giúp tránh việc duyệt trực tiếp quan hệ, nhưng vẫn cần kiểm tra danh sách phương thức kích hoạt của MyBatis.

### 3.4. Debugger và công cụ quan sát

IDE có thể tự hiển thị đối tượng qua `toString()`, hoặc đánh giá một biểu thức do người dùng chọn. Nếu biểu thức đó truy cập getter quan hệ, dữ liệu có thể được nạp trong lúc dừng chương trình.

Vì vậy, “chỉ thấy truy vấn khi debug” là một dấu hiệu hữu ích. Trong tình huống này:

1. Tắt chế độ tự đánh giá `toString` hoặc getter liên quan nếu IDE hỗ trợ.
2. Chạy lại tình huống không gắn debugger.
3. Đối chiếu log SQL với vị trí chương trình thực sự truy cập quan hệ.

Quan sát đối tượng không phải lúc nào cũng là thao tác thụ động.

### 3.5. Ánh xạ DTO, template và xử lý stream

```java
List<String> customerNames = orders.stream()
    .map(order -> order.getCustomer().getName())
    .toList();
```

Đoạn code trông như xử lý bộ nhớ nhưng có thể chạy nhiều câu SELECT. Các công cụ ánh xạ DTO hoặc template cũng có thể gọi getter tương tự.

Việc đặt code vào một lambda không làm nó mất khả năng truy cập cơ sở dữ liệu. Với stream, cần chú ý thời điểm terminal operation thực thi; đó mới là lúc các getter trong pipeline được gọi.

## 4. Ranh giới giao dịch có thể không trùng ranh giới tải dữ liệu

Xét service đọc đơn hàng trong một giao dịch rồi trả đối tượng ra ngoài:

```java
@Transactional(readOnly = true)
public Order findById(long id) {
    return orderMapper.selectById(id);
}
```

Giả sử lời gọi đi qua Spring proxy để giao dịch thực sự được mở. Quan hệ `customer` chưa được truy cập trong phương thức.

Một dòng thời gian có thể là:

| Thời điểm | Sự kiện |
| --- | --- |
| T1 | Spring mở giao dịch cho service. |
| T2 | Mapper chạy truy vấn lấy đơn hàng. |
| T3 | Service trả đối tượng, giao dịch kết thúc. |
| T4 | Bộ tuần tự hóa gọi `getCustomer()`. |
| T5 | MyBatis tìm cách thực hiện truy vấn khách hàng. |

Không nên mặc định rằng T5 chắc chắn thất bại ngay vì session ban đầu đã đóng. Trong MyBatis, bộ tải quan hệ có thể tạo executor và sử dụng kết nối khác khi executor cũ không còn dùng được hoặc khi điều kiện thực thi đòi hỏi như vậy, nếu môi trường và DataSource cho phép.

Ngược lại, cũng không được mặc định rằng T5 luôn thành công. Nó còn phụ thuộc cấu hình môi trường, kết nối, transaction factory và trạng thái tài nguyên. Kết luận thiết kế cần nhớ là: **đối tượng đã ra khỏi service không đảm bảo rằng mọi lần truy cập tiếp theo đều chỉ xử lý bộ nhớ**.

Nếu truy vấn sau chạy bằng một kết nối khác, nó không tự động tham gia vào giao dịch đã kết thúc ở T3. `readOnly=true` trên phương thức service cũng không mở rộng thời gian sống của giao dịch để bao phủ mọi truy cập sau này.

### Dữ liệu có thể được nhìn thấy ở hai thời điểm khác nhau

Ví dụ:

1. T2 đọc đơn hàng có `customer_id=7`.
2. Một giao dịch khác đổi tên khách hàng 7.
3. T5 mới đọc thông tin khách hàng 7.

Đối tượng trả về có thể kết hợp trạng thái đơn hàng ở T2 với trạng thái khách hàng ở T5. Đây có thể là hành vi chấp nhận được với một màn hình, nhưng cũng có thể vi phạm yêu cầu nghiệp vụ.

Nếu cần tính nhất quán, cần chủ động nạp dữ liệu trong phạm vi giao dịch phù hợp. Kết quả cụ thể còn phụ thuộc mức cô lập, loại truy vấn và cơ sở dữ liệu; việc chỉ đặt hai SELECT trong cùng một phương thức không tự nó chứng minh rằng cả hai cùng thấy một snapshot.

### Không chuyển proxy trì hoãn sang luồng khác

Tránh đẩy đối tượng có quan hệ chưa nạp sang `CompletableFuture`, tác vụ nền hoặc hàng đợi nội bộ rồi truy cập getter tại đó.

`SqlSession` không phải đối tượng dùng chung an toàn giữa các luồng. Ngữ cảnh giao dịch Spring thông thường gắn với luồng thực thi và không tự được truyền sang tác vụ bất đồng bộ. Khả năng MyBatis cố tạo tài nguyên để tải quan hệ sau này không phải là bảo đảm về tính an toàn hay tính nhất quán.

Hãy truyền DTO chứa dữ liệu đã nạp, hoặc truyền ID để tác vụ nền chủ động gọi service truy vấn trong ranh giới tài nguyên của chính nó.

## 5. Tải trì hoãn có thể biến thành N+1 ở tầng ngoài

Giả sử một trang có 50 đơn hàng:

```java
List<Order> orders = orderMapper.selectPage(offset, pageSize);
```

Truy vấn ban đầu lấy danh sách đơn hàng. Sau đó code tạo response đọc khách hàng của từng đơn hàng:

```java
for (Order order : orders) {
    responseRows.add(new OrderRow(
        order.getId(),
        order.getOrderNumber(),
        order.getCustomer().getName()
    ));
}
```

Nếu mỗi lần tải khách hàng phải truy cập cơ sở dữ liệu, tổng số truy vấn có thể là một truy vấn danh sách cộng thêm tối đa một truy vấn cho mỗi đơn hàng.

Số truy vấn thực tế không nhất thiết bằng đúng 51. Nhiều đơn hàng có thể trỏ tới cùng khách hàng; local cache, cache cấp hai hoặc dữ liệu đã được nạp có thể làm giảm số lần gửi SQL. Tuy nhiên, không nên dùng số liệu từ cache đang nóng để kết luận rằng thiết kế không có nguy cơ N+1.

Điểm bất ngờ là N+1 có thể không nằm ở repository. Nó xuất hiện khi controller, serializer hoặc bộ ánh xạ response duyệt danh sách.

Đổi `fetchType` từ `lazy` sang `eager` trên nested select thường chuyển thời điểm tải quan hệ về lúc đọc kết quả ban đầu. Việc đó không tự gộp các truy vấn thành một JOIN và không tự giải quyết N+1.

## 6. Chọn cách tải theo dữ liệu mà ca sử dụng cần

### 6.1. Dùng projection hoặc DTO để cố định dữ liệu đầu ra

Nếu màn hình danh sách luôn cần tên khách hàng, có thể truy vấn trực tiếp các cột đó:

```java
public class OrderSummary {
    private Long id;
    private String orderNumber;
    private String customerName;

    // Getter và setter thông thường.
}
```

```xml
<resultMap id="orderSummary"
           type="com.example.order.OrderSummary">
    <id property="id" column="order_id"/>
    <result property="orderNumber" column="order_number"/>
    <result property="customerName" column="customer_name"/>
</resultMap>

<select id="selectSummaries" resultMap="orderSummary">
    SELECT o.id AS order_id,
           o.order_number,
           c.name AS customer_name
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id
    ORDER BY o.id
    LIMIT #{limit} OFFSET #{offset}
</select>
```

Cú pháp phân trang trên cần được điều chỉnh theo hệ quản trị cơ sở dữ liệu. DTO chỉ chứa các giá trị được ánh xạ trực tiếp, nên việc đọc `customerName` không cần tải một đối tượng `Customer` khác.

Với quan hệ một-nhiều, cần thận trọng khi JOIN và phân trang vì nhiều hàng con có thể nhân số hàng của một thực thể cha. Khi đó, có thể phân trang ID của thực thể cha trước rồi tải dữ liệu liên quan theo tập ID.

### 6.2. Nạp tường minh trước khi tạo response

Một ca xem chi tiết có thể vẫn dùng nested select, nhưng hoàn tất việc đọc và chuyển DTO trong service:

```java
public record OrderDetailResponse(
    Long id,
    String orderNumber,
    String customerName
) {
}
```

```java
@Transactional(readOnly = true)
public OrderDetailResponse getDetail(long id) {
    Order order = orderMapper.selectById(id);

    if (order == null) {
        throw new OrderNotFoundException(id);
    }

    // Việc tải quan hệ, nếu cần, diễn ra trong ranh giới service.
    Customer customer = order.getCustomer();

    return new OrderDetailResponse(
        order.getId(),
        order.getOrderNumber(),
        customer == null ? null : customer.getName()
    );
}
```

Điểm quan trọng không phải chỉ là đã gọi getter một lần. Response trả ra chứa giá trị cần thiết, không giữ tham chiếu tới đối tượng có thể tiếp tục tải quan hệ.

DTO cũng phải được thiết kế theo nguyên tắc này. Một DTO có trường `Order order` hoặc `Customer customer` đang giữ proxy chưa nạp vẫn có thể đưa nguy cơ ra tầng ngoài.

### 6.3. Tải theo tập khi cần nhiều đối tượng liên quan

Với một trang đơn hàng, chiến lược thường phù hợp hơn là:

1. Đọc trang đơn hàng.
2. Thu thập tập `customer_id` khác nhau và loại các giá trị không cần truy vấn.
3. Gọi một statement lấy khách hàng bằng `WHERE id IN (...)`.
4. Ghép kết quả qua `Map<Long, Customer>`.
5. Tạo DTO hoàn chỉnh.

MyBatis không tự biến các nested select trì hoãn thành một truy vấn `IN` như vậy. Ứng dụng cần chủ động viết statement và quy trình ghép dữ liệu.

Cần xử lý tập ID rỗng, giới hạn số tham số của cơ sở dữ liệu và kích thước từng đợt truy vấn. Không thay việc tải theo tập bằng cách gọi Mapper một lần cho từng ID rồi đặt tên phương thức là “batch”.

### 6.4. Chỉ dùng lazy loading khi thời điểm truy cập được kiểm soát

Lazy loading phù hợp hơn khi:

- Quan hệ có thể không được đọc trong ca sử dụng.
- Phạm vi sử dụng đối tượng ngắn và rõ ràng.
- Code biết getter nào có thể thực hiện I/O.
- Có kiểm thử hoặc quan sát số truy vấn.
- Đối tượng không được đưa trực tiếp tới serializer hoặc tác vụ nền ngoài kiểm soát.

Với dữ liệu bắt buộc phải có để hoàn tất response, truy vấn tường minh thường giúp người đọc code dự đoán hành vi dễ hơn.

## 7. Kiểm chứng thời điểm phát sinh SQL

Không chỉ kiểm tra giá trị trả về. Với một quan hệ trì hoãn, cần kiểm tra cả lúc truy vấn được thực thi.

### Thiết lập một phép quan sát đơn giản

Dùng môi trường kiểm thử có dữ liệu xác định:

- Một đơn hàng tồn tại và tham chiếu tới một khách hàng tồn tại.
- Một `SqlSession` mới cho tình huống kiểm tra.
- Cache cấp hai không ảnh hưởng tình huống, chẳng hạn tắt cache trong cấu hình kiểm thử.
- Không có code log hoặc debugger tự gọi phương thức kích hoạt.
- Bộ đếm SQL hoặc log JDBC ghi nhận các câu truy vấn thực sự.

Sau đó chia thao tác thành các mốc:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);

    Order order = mapper.selectById(100L);
    // Mốc A: quan sát SQL sau lời gọi Mapper.

    Long id = order.getId();
    // Mốc B: quan sát SQL sau khi đọc thuộc tính vô hướng.

    Customer first = order.getCustomer();
    // Mốc C: quan sát SQL sau lần đầu truy cập quan hệ.

    Customer second = order.getCustomer();
    // Mốc D: quan sát SQL sau lần truy cập lặp lại.
}
```

Với mapping và cấu hình minh họa, dữ liệu hợp lệ và cache không ảnh hưởng, kỳ vọng là truy vấn đơn hàng ở A, chưa thêm truy vấn khách hàng ở B, truy vấn khách hàng ở C, rồi không tải lại cùng quan hệ chỉ vì getter được gọi lần nữa ở D.

Bộ đếm ở mức JDBC hữu ích khi cần biết số lần truy cập cơ sở dữ liệu. Bộ đếm lời gọi Mapper hoặc executor ở một tầng khác có thể bao gồm cả thao tác được cache phục vụ; hãy xác định rõ đang đo điều gì.

### Kiểm thử cả đường đi HTTP

Một kiểm thử chỉ gọi service rồi dừng ở đó có thể bỏ qua truy vấn do JSON serialization phát sinh. Để phát hiện vấn đề, hãy kiểm thử đường đi thực sự cần bảo đảm:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Đọc danh sách | Số truy vấn không tăng tuyến tính ngoài chủ định khi tăng số đơn hàng. |
| Ghi log đối tượng | SQL có phát sinh sau khi gọi logger hoặc `toString` không. |
| Tạo HTTP response | Mọi dữ liệu đã được nạp trước khi tầng ghi response bắt đầu. |
| Service đã trả về | Truy cập response DTO không cần kết nối cơ sở dữ liệu. |
| Khách hàng không tồn tại | DTO xử lý quan hệ vắng mặt theo yêu cầu nghiệp vụ. |
| Tác vụ nền | Tác vụ tự mở ranh giới truy vấn cần thiết, không phụ thuộc proxy được truyền từ request. |

Khi kiểm thử số truy vấn, hãy giữ dữ liệu, cache và phạm vi đo ổn định. Một truy vấn đếm tổng cho phân trang hoặc một truy vấn nghiệp vụ khác cần được phân biệt với truy vấn tải quan hệ.

## 8. Chẩn đoán theo triệu chứng

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| SQL xuất hiện sau khi service kết thúc | Tìm getter được gọi trong serializer, template hoặc bộ ánh xạ response. |
| Thêm dòng log làm truy vấn tăng | Kiểm tra đối số log, `toString` và `lazyLoadTriggerMethods`. |
| Chỉ thấy hành vi khi debug | Kiểm tra tính năng tự đánh giá getter hoặc `toString` của IDE. |
| Đưa đối tượng vào `HashSet` làm truy vấn chạy | Kiểm tra `hashCode`, `equals` và các phương thức kích hoạt. |
| Một lần gọi getter làm nhiều quan hệ được nạp | Kiểm tra `aggressiveLazyLoading`, trigger và các lời gọi getter bên trong phương thức. |
| Trang càng nhiều bản ghi càng nhiều SELECT | Tìm nested select bị gọi theo từng phần tử; đo lại với cache không che khuất hành vi. |
| Đã đổi sang eager nhưng số SELECT vẫn lớn | Kiểm tra xem chiến lược vẫn là nested select cho từng quan hệ hay đã đổi cách truy vấn. |
| Dữ liệu quan hệ thay đổi giữa hai lần quan sát | Kiểm tra thời điểm tải, ranh giới giao dịch, mức cô lập và nơi đối tượng được truyền tới. |

Khi đọc log, hãy gắn truy vấn với request và mốc nghiệp vụ để phân biệt truy vấn chủ định với truy vấn do truy cập thuộc tính. Tránh chẩn đoán bằng cách thêm một dòng log toàn bộ đối tượng, vì chính dòng log đó có thể làm thay đổi hành vi đang quan sát.

## 9. Nguyên tắc thiết kế cần giữ

Một quan hệ khai báo là lazy không phải là quan hệ “không tốn chi phí cho tới khi người dùng yêu cầu”. Nó sẽ được nạp khi chương trình hoặc thư viện chạm vào điểm kích hoạt, kể cả khi người viết ca sử dụng không chủ định truy vấn lúc đó.

Để giữ quyền chủ động viết SQL trong ứng dụng Java dùng MyBatis:

- Xem getter của đối tượng có quan hệ trì hoãn như một điểm có khả năng thực hiện I/O.
- Quy định dữ liệu cần thiết cho từng ca sử dụng và nạp dữ liệu trong ranh giới service đã xác định.
- Trả DTO chứa giá trị đã hoàn chỉnh cho HTTP response, thông điệp hoặc tác vụ nền.
- Đọc đồng thời mapping quan hệ, cấu hình proxy và code dùng đối tượng.
- Đo số truy vấn ở đúng phạm vi và kiểm thử cả bước tạo kết quả đầu ra.

Khi thời điểm tải được thiết kế rõ ràng, việc ánh xạ đối tượng vẫn thuận tiện, đồng thời số truy vấn, ranh giới giao dịch và dữ liệu được trả ra đều có thể dự đoán.
