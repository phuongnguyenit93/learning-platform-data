# Tải ngay và tải lười theo cấu hình quan hệ

Một màn hình chi tiết đơn hàng có thể luôn cần tên khách hàng nhưng chỉ đôi khi cần các dòng hàng. Nếu tải mọi quan hệ ngay, ứng dụng đọc thêm dữ liệu chưa chắc được dùng. Nếu trì hoãn toàn bộ, những lần gọi getter sau đó có thể phát sinh SQL ở một nơi không được dự tính.

Trong chương **Quan hệ dữ liệu** của MYBATIS, tải ngay và tải lười là lựa chọn về **thời điểm thực hiện truy vấn lấy quan hệ**. MyBatis cho phép ứng dụng Java chủ động viết SQL, đồng thời cấu hình cách ánh xạ tham số và kết quả về đối tượng. Vì vậy, chiến lược tải phải được đọc cùng Mapper, resultMap, SqlSession và ranh giới giao dịch.

Bài học sử dụng nested select để đọc đơn hàng, khách hàng và dòng hàng. Các ví dụ SQL có thể thực hành trên PostgreSQL. Ví dụ Java dùng các bean có getter/setter để cơ chế proxy của MyBatis có thể can thiệp khi ứng dụng truy cập quan hệ.

## 1. Tải ngay và tải lười khác nhau ở thời điểm nào?

**Tải ngay**, hay eager loading, lấy dữ liệu quan hệ trong quá trình xử lý kết quả của truy vấn ban đầu. Khi mapper trả về, quan hệ được cấu hình eager đã được giải quyết trong luồng đọc đó, có thể bằng truy vấn phụ hoặc dữ liệu đã có trong cache.

**Tải lười**, hay lazy loading, đăng ký công việc lấy quan hệ để thực hiện khi quan hệ được truy cập hoặc khi một thao tác khác kích hoạt tải. Một lời gọi như `getItems()` vì thế có thể không chỉ đọc một trường trong bộ nhớ.

```text
Eager:
Gọi mapper
    → SELECT đơn hàng
    → SELECT khách hàng
    → SELECT dòng hàng
    → trả đối tượng đã có các quan hệ cần tải ngay

Lazy cho dòng hàng:
Gọi mapper
    → SELECT đơn hàng
    → chuẩn bị cách lấy dòng hàng
    → trả đối tượng
Gọi getItems()
    → SELECT dòng hàng nếu chưa được giải quyết
    → trả collection
```

Hai khái niệm này không đồng nghĩa với hai kiểu SQL:

- Eager không bắt buộc là một câu JOIN duy nhất. Một nested select eager vẫn có thể chạy thêm câu SQL.
- Lazy không phải cơ chế chạy bất đồng bộ trong nền. Lần truy cập kích hoạt có thể phải chờ truy vấn hoàn tất.
- Lazy không tự giảm tổng lượng công việc nếu cuối cùng ứng dụng truy cập mọi quan hệ.

## 2. Quan hệ nào trong MyBatis có thể trì hoãn truy vấn?

Xét hai cách khai báo:

```xml
<collection property="items"
            column="{orderId=order_id}"
            select="findItemsByOrderId"
            fetchType="lazy"/>
```

và:

```xml
<collection property="items"
            resultMap="itemMap"
            columnPrefix="item_"/>
```

Ở dạng thứ nhất, `select` chỉ một mapped statement khác. MyBatis có một truy vấn quan hệ để thực hiện ngay hoặc trì hoãn.

Ở dạng thứ hai, các cột dòng hàng đã nằm trong cùng bộ kết quả, thường từ JOIN. MyBatis dựng collection từ những hàng đã được truy vấn. Đặt một ý định lazy vào kiểu mapping này không làm cơ sở dữ liệu ngừng gửi các cột hoặc trì hoãn chi phí JOIN đã xảy ra.

Bài học tập trung vào `association` và `collection` dùng thuộc tính `select`. Khi đánh giá lazy, trước hết cần xác định quan hệ thực sự được lấy bằng nested select hay nested result.

## 3. Cấu hình toàn cục và ưu tiên cục bộ

### 3.1. lazyLoadingEnabled

Có thể đặt trong cấu hình MyBatis:

```xml
<settings>
    <setting name="lazyLoadingEnabled" value="true"/>
    <setting name="aggressiveLazyLoading" value="false"/>
</settings>
```

`lazyLoadingEnabled` xác định lựa chọn mặc định cho quan hệ nested select khi mapping không khai báo lựa chọn riêng. Giá trị mặc định thông thường của thiết lập này là `false`.

Bật toàn cục không có nghĩa mọi cột scalar đều được tải lười. Nó cũng không biến các dữ liệu đã đọc bằng JOIN thành những truy vấn riêng trì hoãn đến getter.

### 3.2. fetchType trên từng quan hệ

```xml
fetchType="eager"
```

hoặc:

```xml
fetchType="lazy"
```

cho phép chọn tại chính association hoặc collection. Lựa chọn cục bộ này ghi đè mặc định từ `lazyLoadingEnabled` cho quan hệ đó.

| lazyLoadingEnabled | fetchType trên nested select | Lựa chọn của quan hệ |
|---|---|---|
| `false` | Không khai báo | Tải ngay |
| `true` | Không khai báo | Tải lười |
| `false` | `lazy` | Tải lười |
| `true` | `eager` | Tải ngay |
| Bất kỳ | `eager` | Tải ngay |
| Bất kỳ | `lazy` | Tải lười |

`fetchType` không phải một tham số của câu SQL phụ và không đổi điều kiện truy vấn. Dữ liệu cần lấy vẫn do statement được tham chiếu xác định.

Một thay đổi toàn cục có thể ảnh hưởng nhiều mapper không khai báo `fetchType`. Với những quan hệ quan trọng đối với một API, khai báo rõ tại chỗ giúp người đọc hiểu thời điểm dữ liệu được lấy.

## 4. Schema thực hành

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE purchase_order (
    order_id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
);

CREATE TABLE order_item (
    item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(order_id)
);

CREATE INDEX idx_order_item_order_id ON order_item(order_id);

INSERT INTO customer (customer_id, customer_name)
VALUES (101, 'Nguyễn An');

INSERT INTO purchase_order (order_id, order_code, customer_id)
VALUES
    (1001, 'ORD-1001', 101),
    (1002, 'ORD-1002', 101);

INSERT INTO order_item (item_id, order_id, sku, quantity)
VALUES
    (5001, 1001, 'SKU-A', 1),
    (5002, 1001, 'SKU-B', 2);
```

Hai đơn cùng khách hàng. Đơn `1001` có hai dòng, đơn `1002` không có dòng. Dữ liệu này dùng để quan sát cả quan hệ nhiều–một dùng chung ID và collection rỗng.

## 5. Các JavaBean cho mapping

### CustomerView

```java
package example.orders;

public class CustomerView {
    private Long id;
    private String name;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

### OrderItemView

```java
package example.orders;

public class OrderItemView {
    private Long id;
    private String sku;
    private Integer quantity;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
```

### OrderView

```java
package example.orders;

import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long id;
    private String code;
    private CustomerView customer;
    private List<OrderItemView> items = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public CustomerView getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerView customer) {
        this.customer = customer;
    }

    public List<OrderItemView> getItems() {
        return items;
    }

    public void setItems(List<OrderItemView> items) {
        this.items = items;
    }
}
```

Trong mô hình này, proxy của đối tượng cha có thể can thiệp khi getter quan hệ được gọi. Collection khởi tạo rỗng không chứng minh truy vấn lấy dòng hàng đã chạy. Với một đối tượng lazy, cần phân biệt trạng thái trường Java đang nhìn thấy với công việc tải còn được MyBatis đăng ký.

Không truy cập trực tiếp field để kiểm tra một quan hệ lazy. Cơ chế tải dựa trên các phương thức được proxy can thiệp, không phải mọi thao tác đọc bộ nhớ tùy ý.

## 6. Mapper: khách hàng eager, dòng hàng lazy

### 6.1. Interface

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(@Param("id") Long id);

    List<OrderView> findAll();

    CustomerView findCustomerById(@Param("customerId") Long customerId);

    List<OrderItemView> findItemsByOrderId(@Param("orderId") Long orderId);
}
```

### 6.2. Các resultMap

```xml
<resultMap id="customerMap"
           type="example.orders.CustomerView"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="name" column="customer_name"/>
</resultMap>

<resultMap id="itemMap"
           type="example.orders.OrderItemView"
           autoMapping="false">
    <id property="id" column="item_id"/>
    <result property="sku" column="sku"/>
    <result property="quantity" column="quantity"/>
</resultMap>

<resultMap id="orderMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>

    <association property="customer"
                 javaType="example.orders.CustomerView"
                 column="{customerId=customer_id}"
                 select="findCustomerById"
                 fetchType="eager"/>

    <collection property="items"
                ofType="example.orders.OrderItemView"
                column="{orderId=order_id}"
                select="findItemsByOrderId"
                fetchType="lazy"/>
</resultMap>
```

Hai quan hệ có chính sách riêng:

| Quan hệ | Khóa lấy từ hàng đơn | Statement phụ | Thời điểm mong muốn |
|---|---|---|---|
| `customer` | `customer_id` | `findCustomerById` | Trong luồng đọc ban đầu |
| `items` | `order_id` | `findItemsByOrderId` | Khi quan hệ cần được truy cập |

Cú pháp `column="{orderId=order_id}"` đưa giá trị cột `order_id` vào tham số có tên `orderId` cho truy vấn phụ. Nó khác `#{orderId}` trong SQL: một bên chuẩn bị tham số quan hệ từ hàng kết quả, bên kia bind giá trị vào câu SQL.

### 6.3. SQL của các statement

```xml
<select id="findById" resultMap="orderMap">
    SELECT order_id, order_code, customer_id
    FROM purchase_order
    WHERE order_id = #{id}
</select>

<select id="findAll" resultMap="orderMap">
    SELECT order_id, order_code, customer_id
    FROM purchase_order
    ORDER BY order_id
</select>

<select id="findCustomerById" resultMap="customerMap">
    SELECT customer_id, customer_name
    FROM customer
    WHERE customer_id = #{customerId}
</select>

<select id="findItemsByOrderId" resultMap="itemMap">
    SELECT item_id, sku, quantity
    FROM order_item
    WHERE order_id = #{orderId}
    ORDER BY item_id
</select>
```

Các resultMap và statement được đặt trong:

```xml
<mapper namespace="example.orders.OrderMapper">
    <!-- Các khai báo của ví dụ đặt tại đây. -->
</mapper>
```

Không cần thêm một JOIN để nested select hoạt động. Câu đọc đơn phải trả đủ cột khóa mà các quan hệ dùng làm tham số; nếu bỏ `customer_id` hoặc đặt alias khác, cần cập nhật hợp đồng tương ứng.

## 7. Quan sát thời điểm getter chạy SQL

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã được cấu hình, đăng ký mapper và có các thiết lập lazy đã nêu:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    OrderView order = mapper.findById(1001L);

    if (order == null) {
        throw new IllegalStateException("Không tìm thấy đơn mẫu");
    }

    System.out.println(order.getCode());
    System.out.println(order.getCustomer().getName());

    int firstCount = order.getItems().size();
    int secondCount = order.getItems().size();

    System.out.println(firstCount);
    System.out.println(secondCount);
}
```

Trong một lượt đọc chưa có dữ liệu cache, không có thao tác debug hoặc trigger khác can thiệp, luồng dự kiến là:

1. `findById` truy vấn đơn và lấy khách hàng eager.
2. `getCode()` chỉ cần giá trị đã có, khi `aggressiveLazyLoading=false` và getter không thuộc tập phương thức kích hoạt đặc biệt.
3. `getCustomer()` đọc quan hệ đã được lấy.
4. Lần đầu `getItems()` giải quyết quan hệ lazy, có thể chạy truy vấn dòng hàng.
5. Lần truy cập sau dùng quan hệ đã được tải cho đối tượng đó, không mặc định truy vấn lại mỗi lần gọi getter.

Với dữ liệu mẫu, cả hai số lượng dòng hàng là `2`.

Thứ tự và số lần SQL vật lý còn phụ thuộc dữ liệu đã có trong cache, phạm vi session và các thao tác truy cập ngoài đoạn mã. Vì vậy nên quan sát log SQL thực tế, không chỉ đếm số phương thức mapper được gọi trực tiếp trong mã ứng dụng.

## 8. aggressiveLazyLoading và phương thức kích hoạt

### 8.1. aggressiveLazyLoading

Khi `aggressiveLazyLoading=true`, một lời gọi phương thức trên proxy có thể làm toàn bộ các quan hệ lazy của đối tượng được tải. Khi đặt `false`, việc truy cập thông thường có thể chỉ tải quan hệ cần dùng.

Không nên giải thích một cấu hình `fetchType="lazy"` mà bỏ qua thiết lập này. Nếu vừa đọc đơn đã gọi một phương thức khác và thấy dòng hàng được lấy ngay, cần xem cơ chế kích hoạt trước khi kết luận `fetchType` bị bỏ qua.

Ví dụ dùng `false` để giữ khả năng quan sát việc truy cập từng quan hệ.

### 8.2. lazyLoadTriggerMethods

MyBatis còn có tập phương thức có thể kích hoạt tải các quan hệ lười. Tập mặc định thông thường gồm:

```text
equals, clone, hashCode, toString
```

Điều này đáng chú ý trong các tình huống:

- Ghi log cả đối tượng bằng một công cụ gọi `toString()`.
- Đưa proxy vào cấu trúc dữ liệu có gọi `hashCode()` hoặc `equals()`.
- IDE hoặc debugger tự đánh giá biểu diễn đối tượng.
- Một thư viện chuyển đổi dữ liệu gọi các getter để tạo JSON.

Serializer có thể tải quan hệ bằng chính getter, dù không dùng một phương thức trong danh sách trên. Tắt aggressive loading không làm mọi thao tác ghi log hoặc serialize chắc chắn không có I/O.

Có thể cấu hình tập trigger theo yêu cầu, nhưng việc thay đổi chỉ nên dựa trên hành vi đã hiểu rõ. Bỏ một tên khỏi danh sách không ngăn chính phần thân phương thức hoặc thư viện khác truy cập getter quan hệ.

## 9. Proxy đặt ra yêu cầu cho lớp Java

MyBatis sử dụng cơ chế proxy để nhận biết truy cập phương thức và giải quyết quan hệ lazy. Vì vậy, một kết quả lazy không chỉ là bean thuần đã có đủ dữ liệu.

Các điều kiện thiết kế cần xem xét:

- Lớp và các phương thức cần được can thiệp phải phù hợp cơ chế proxy đang dùng.
- Một lớp `final`, record hoặc getter `final` không phải lựa chọn có thể mặc định dùng như bean lazy trong ví dụ này.
- Constructor, thuộc tính và setter phải tương thích cách MyBatis tạo, điền đối tượng.
- Không dựa vào tên lớp runtime chính xác bằng `getClass()` để nhận diện mọi đối tượng proxy như một bean không proxy.
- Không dùng cùng một `SqlSession` để truy cập từ nhiều thread; session không được thiết kế để chia sẻ đồng thời như vậy.

Một DTO bất biến có thể rất phù hợp để trả từ API sau khi dữ liệu đã được chuẩn bị đầy đủ. Điều đó khác với việc yêu cầu chính DTO ấy giữ các loader của MyBatis để truy cập sau này.

Nếu một mô hình cần constructor mapping đặc biệt, hãy xác minh cả khả năng tạo đối tượng lẫn cơ chế tải quan hệ. Chỉ việc SQL trả đúng cột chưa chứng minh lazy proxy hoạt động với mọi kiểu Java.

## 10. SqlSession đóng rồi có tải lười được không?

Không nên áp dụng một kết luận đơn giản rằng mọi lazy getter sau khi đóng session đều chắc chắn lỗi, cũng không nên dựa vào việc nó đã chạy thành công một lần để xem đó là hợp đồng ổn định.

Trong một số môi trường, khi executor gốc không còn sử dụng được, MyBatis có thể tạo executor phục vụ việc tải muộn dựa trên cấu hình môi trường, data source và transaction factory. Nếu thiếu điều kiện cần thiết, việc tải có thể thất bại.

Ngay cả khi lấy được dữ liệu sau đó, điều này không bảo đảm:

- Dùng cùng connection với truy vấn đơn ban đầu.
- Vẫn nằm trong giao dịch dịch vụ đã kết thúc.
- Quan sát cùng snapshot dữ liệu.
- Lỗi SQL được phát hiện ở cùng tầng đang chịu trách nhiệm đọc nghiệp vụ.

Một getter chạy tại tầng serialize phản hồi có thể vì thế tạo SQL và ném lỗi sau khi phương thức dịch vụ đã trả về.

Nếu API cần đầy đủ quan hệ, nên tải và chuyển dữ liệu trong ranh giới dịch vụ/giao dịch được quản lý. Lazy phù hợp khi ứng dụng chủ động kiểm soát thời điểm truy cập, không phải một cách mặc định chuyển mọi truy vấn sang tầng gọi sau.

## 11. Khi tích hợp Spring Boot

Với MyBatis-Spring, mapper thường tham gia giao dịch do Spring quản lý. Một phương thức dịch vụ có giao dịch có thể đọc đơn, truy cập những quan hệ cần dùng và tạo DTO trước khi kết thúc luồng xử lý đó.

Ví dụ về ý tưởng chuẩn bị dữ liệu trong một phương thức dịch vụ đã có `OrderMapper mapper` được inject:

```java
@org.springframework.transaction.annotation.Transactional(readOnly = true)
public OrderView loadOrderWithItems(Long id) {
    OrderView order = mapper.findById(id);
    if (order == null) {
        return null;
    }

    // Truy cập có chủ đích trong phạm vi dịch vụ để giải quyết collection.
    order.getItems().size();
    return order;
}
```

Đây là một đoạn phương thức minh họa, với cấu hình giao dịch Spring thực sự có hiệu lực tại điểm gọi. Trong một API cần hợp đồng dữ liệu độc lập với persistence, bước tiếp theo thường là chép các trường cần dùng sang DTO thuần ngay trong phương thức dịch vụ.

Lời gọi `size()` ở đây có mục đích minh họa tải collection; nó không phải lời khuyên gọi mọi getter vô điều kiện. Dịch vụ cần biết chính xác quan hệ nào thuộc phản hồi.

Không tự mở một `SqlSession` thủ công riêng trong phương thức Spring chỉ để tải tiếp quan hệ nếu các thao tác cần tham gia cùng giao dịch. Cũng không trông cậy việc serializer sẽ hoàn tất việc tải thay cho dịch vụ mà vẫn giữ được cùng điều kiện đọc.

`readOnly=true` không có nghĩa dữ liệu tự được tải hết hay mọi câu đọc có cùng snapshot. Mức cô lập và cơ chế giao dịch vẫn quyết định những bảo đảm đó.

## 12. Tải lười và vấn đề N+1

Giả sử `findAll()` trả `N` đơn, mỗi đơn có collection `items` lazy. Nếu chỉ dùng mã đơn, các truy vấn items có thể chưa cần chạy.

Nhưng đoạn mã:

```java
for (OrderView order : orders) {
    System.out.println(order.getItems().size());
}
```

có thể tạo một truy vấn dòng hàng cho từng `orderId` khác nhau. Khi cache chưa có dữ liệu, phần tải đơn và dòng hàng có thể trở thành `1 + N` truy vấn, chưa tính quan hệ khác như khách hàng eager.

Lazy đã trì hoãn chi phí đến vòng lặp, không tự gom `N` khóa thành một câu `WHERE order_id IN (...)`.

Với khách hàng dùng chung, cache có thể tránh một số câu đọc lặp cùng statement và tham số. Tuy nhiên, các đơn khác ID có những tập dòng hàng khác nhau; dữ liệu cache của đơn này không tự đáp ứng tập con của đơn khác.

Nếu màn hình luôn cần items của cả trang đơn, có thể xem xét:

- Nested result với JOIN và mapping định danh rõ ràng.
- Lấy trang đơn rồi một truy vấn theo lô lấy các dòng cho tập ID của trang.
- Một projection chỉ chứa các thông tin tổng hợp mà màn hình cần, chẳng hạn số dòng hoặc tổng tiền.

Cần đo số câu SQL, số hàng truyền và độ trễ theo cách truy cập thực tế. “Lazy” không phải một bảo đảm hiệu năng.

## 13. Tính nhất quán và lỗi tải muộn

Dữ liệu có thể thay đổi giữa lúc đọc đơn và lúc lấy dòng hàng. Ngay cả trong cùng một transaction, các statement có thể quan sát snapshot khác nhau tùy mức cô lập của hệ quản trị.

Nếu luồng nghiệp vụ cần một cấu trúc dữ liệu nhất quán theo một quy tắc cụ thể, phải chọn chiến lược truy vấn và giao dịch phù hợp. Không coi trạng thái “đã có đối tượng cha” là chứng minh mọi quan hệ sau đó phản ánh cùng thời điểm.

Tải muộn còn đổi vị trí xuất hiện lỗi:

```text
Eager: lỗi truy vấn quan hệ có thể xuất hiện trong lời gọi mapper ban đầu.
Lazy: lỗi có thể xuất hiện ở lời gọi getter đầu tiên cần quan hệ.
```

Một câu getter bị lỗi không nên bị xử lý như một danh sách rỗng hợp lệ. Cần phân biệt:

- Quan hệ đã tải thành công và không có hàng con.
- Quan hệ chưa được tải.
- Quan hệ tải thất bại.

Đơn `1002` của ví dụ cần nhận collection rỗng sau một lần lấy dòng hàng thành công. Đây không phải cùng trạng thái với việc không chạy được SQL.

## 14. Thay đổi cấu hình theo từng tình huống

| Nhu cầu | Hướng cấu hình hoặc thiết kế |
|---|---|
| Chi tiết luôn cần khách hàng | `fetchType="eager"` cho association phù hợp |
| Một quan hệ ít được dùng trong luồng có kiểm soát | Cân nhắc nested select lazy, với thời điểm truy cập rõ ràng |
| API luôn trả mọi dòng của mọi đơn trong một trang | Đánh giá JOIN hoặc tải theo lô để tránh N+1 |
| Chỉ cần mã đơn cho danh sách | Projection riêng có thể rõ hơn việc trả cả mô hình quan hệ |
| Phản hồi phải độc lập với session | Chuẩn bị dữ liệu và DTO thuần tại ranh giới dịch vụ |
| Dữ liệu quan hệ đã lấy bằng JOIN | Kiểm soát SQL và nested result; lazy không hoàn tác chi phí join |
| Muốn đổi mặc định của ứng dụng | Kiểm tra các quan hệ chưa có fetchType trước khi đổi toàn cục |

Một ứng dụng có thể dùng eager và lazy cho những quan hệ khác nhau. Điều quan trọng là mỗi mapper thể hiện được nhu cầu đọc của một trường hợp sử dụng, thay vì dùng cùng một đồ thị đối tượng cho mọi màn hình rồi để getter quyết định ngẫu nhiên số truy vấn.

## 15. Chẩn đoán các hành vi bất ngờ

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Đặt lazy nhưng dữ liệu được lấy sớm | `fetchType`, cache, aggressive loading và những phương thức đã được gọi |
| Chỉ ghi log mà thấy nhiều SQL | Công cụ có gọi toString hoặc các getter không |
| Tắt aggressive mà serializer vẫn tải con | Serializer có đang truy cập trực tiếp getter quan hệ không |
| Eager vẫn có nhiều câu SQL | Quan hệ đang dùng nested select thay vì JOIN |
| Đọc danh sách nhanh nhưng serialize chậm | SQL quan hệ có bị trì hoãn đến lúc tạo phản hồi không |
| Getter lỗi sau khi dịch vụ kết thúc | Phạm vi session, cấu hình môi trường và giao dịch lúc tải muộn |
| Collection trông rỗng khi xem field | Đó có phải giá trị khởi tạo trước khi lazy getter được giải quyết không |
| Cùng getter được gọi nhiều lần nhưng chỉ có một truy vấn | Quan hệ đã được tải hoặc kết quả có thể được đáp ứng từ cache |
| Không thấy lazy hoạt động với mô hình bất biến | Lớp, phương thức và cách tạo proxy có tương thích không |
| Số truy vấn tăng theo số đơn | Đã duyệt mọi collection lazy và tạo mẫu N+1 hay chưa |

Để chẩn đoán, cần biết thao tác nào thực sự được gọi giữa mapper và getter đang quan sát. IDE, logger và mapper dữ liệu khác đều có thể là một phần của đường truy cập đó.

## 16. Bài tập thực hành

Với schema và mapper của bài, thực hiện các lượt riêng, giữ rõ trạng thái cache:

1. Đọc đơn `1001` và chỉ truy cập mã đơn cùng tên khách hàng; quan sát truy vấn nào đã chạy.
2. Gọi `getItems()` lần đầu rồi lần thứ hai trên cùng đối tượng; đối chiếu số truy vấn với số lần gọi getter.
3. Đọc đơn `1002` và xác định thời điểm collection rỗng được lấy thành công.
4. Đổi items sang `fetchType="eager"`, giữ nguyên SQL và quan sát thời điểm truy vấn thay đổi mà số statement cần thiết chưa chắc giảm.
5. Bỏ fetchType của một quan hệ, thay lazyLoadingEnabled trong từng lượt và xác định vai trò của mặc định toàn cục.
6. Quan sát aggressive loading cùng các trigger bằng một luồng ghi log có kiểm soát; không để debugger tự đánh giá đối tượng làm nhiễu phép quan sát.
7. Đọc danh sách đơn rồi truy cập mọi items; giải thích vì sao lazy vẫn có thể tạo N+1 và thiết kế một cách tải theo lô cho cùng trang.
8. Xác định những trường một API cần trả, rồi chuẩn bị DTO chứa dữ liệu đó trong ranh giới dịch vụ thay vì để quá trình serialize tải tiếp quan hệ.

Một cấu hình quan hệ rõ ràng cần trả lời được dữ liệu được lấy bằng câu SQL nào, tại thời điểm nào, trong ngữ cảnh giao dịch nào và thao tác Java nào có thể kích hoạt thêm I/O. Khi các câu trả lời này rõ ràng, eager và lazy trở thành những lựa chọn có thể kiểm soát trong thiết kế truy vấn và ánh xạ kết quả.