# Ánh xạ collection và đối tượng con có cấu trúc bất biến

Một đơn hàng thường chứa thông tin khách hàng và nhiều dòng hàng. Trong Java, ta có thể biểu diễn cấu trúc đó bằng một đối tượng bất biến: các trường được xác lập khi khởi tạo, đối tượng con cũng bất biến, còn danh sách dòng hàng không cho phép thêm hoặc xóa từ bên ngoài.

Trong MyBatis, bài toán này khó hơn ánh xạ một hàng thành một object. Kết quả của phép JOIN là nhiều hàng phẳng, trong khi ứng dụng cần một aggregate có cấu trúc lồng nhau. Muốn kết quả thực sự bất biến, cần biết lúc nào dữ liệu của cả aggregate đã được thu thập đầy đủ và lúc nào được phép gọi constructor cuối cùng.

Bài học sử dụng Java 17, MyBatis Mapper XML và một mô hình đơn hàng để làm rõ cách ánh xạ, các giới hạn cần kiểm tra theo phiên bản, và một cách triển khai có ranh giới bất biến rõ ràng.

## 1. Phân biệt ba mức bất biến

Giả sử ta khai báo:

```java
public record OrderView(Long id, List<OrderLine> lines) {}
```

Record chỉ ngăn gán lại tham chiếu `lines` sau khi khởi tạo. Nó không tự đóng băng danh sách được truyền vào:

```java
List<OrderLine> source = new ArrayList<>();
OrderView view = new OrderView(10L, source);
source.add(new OrderLine(100L, "BOOK-01", 2));

// view.lines() cũng nhìn thấy phần tử vừa thêm.
```

Cần tách ba khái niệm:

| Mức bảo vệ | Điều được bảo vệ | Điều chưa được bảo vệ |
| --- | --- | --- |
| Trường `final` hoặc thành phần record | Không gán lại tham chiếu sau constructor | Object được tham chiếu vẫn có thể thay đổi |
| Collection không cho sửa | Không thêm, xóa, thay phần tử qua collection đó | Phần tử bên trong có thể là object mutable |
| Cấu trúc bất biến toàn bộ | Collection và mọi phần tử, đối tượng con đều bất biến | Vẫn cần tránh kiểu dữ liệu giữ trạng thái mutable bên trong |

`Collections.unmodifiableList(source)` chỉ tạo một view không cho sửa. Nếu còn ai giữ `source` và sửa nó, view vẫn thay đổi. `List.copyOf(source)` tạo kết quả không bị ảnh hưởng bởi các thay đổi sau đó trên collection nguồn, nhưng chỉ sao chép các tham chiếu phần tử. Vì vậy `OrderLine` cũng phải bất biến.

Với phần tử như `Date`, mảng hoặc một DTO có setter, chỉ dùng `List.copyOf` vẫn chưa đạt bất biến toàn bộ. Hãy chọn kiểu bất biến như `LocalDate`, sao chép phòng vệ khi cần, và không làm lộ tham chiếu mutable qua accessor.

## 2. Vì sao JOIN không khớp trực tiếp với constructor của aggregate?

Giả sử truy vấn trả về:

| order_id | order_number | customer_id | customer_name | line_id | sku | quantity |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | ORD-10 | 7 | An | 101 | BOOK-01 | 2 |
| 10 | ORD-10 | 7 | An | 102 | PEN-02 | 3 |
| 11 | ORD-11 | 8 | Bình | NULL | NULL | NULL |

Ứng dụng cần hai đơn hàng:

```text
Order(10, ORD-10)
  customer = CustomerSnapshot(7, An)
  lines = [OrderLine(101, BOOK-01, 2), OrderLine(102, PEN-02, 3)]

Order(11, ORD-11)
  customer = CustomerSnapshot(8, Bình)
  lines = []
```

Hàng đầu tiên chưa đủ dữ liệu để hoàn thành đơn hàng 10. Cần đọc thêm hàng thứ hai, nhận biết chúng thuộc cùng cha, rồi mới biết danh sách dòng hàng đầy đủ.

MyBatis hỗ trợ `association`, `collection`, ánh xạ constructor và nhận diện object bằng `id` trong `resultMap`. Tuy nhiên, việc ghép chúng thành constructor chứa collection bất biến phụ thuộc vào cách cấu hình và khả năng của phiên bản đang dùng. Không nên suy ra rằng mọi cấu hình `<collection>` đều có thể được thay bằng một tham số constructor `List` với cùng hành vi.

Một số phiên bản mới có xử lý chuyên biệt cho collection trong constructor. Khi chọn cách đó, cần kiểm tra đúng phiên bản MyBatis, cấu hình constructor mapping, thứ tự kết quả và các tình huống collection rỗng hoặc bị nhân hàng. Bài này chọn một cách dễ kiểm soát hơn: ánh xạ từng hàng thành projection bất biến, gom dữ liệu bằng bộ tích lũy nội bộ, rồi tạo aggregate bất biến sau cùng.

```mermaid
flowchart LR
    A[SQL JOIN] --> B[Danh sách OrderRow]
    B --> C[Gom theo orderId]
    C --> D[Thu thập và kiểm tra dòng hàng]
    D --> E[Constructor Order]
    E --> F[List.copyOf và đối tượng con bất biến]
```

## 3. Định nghĩa mô hình trả về

Các record sau nằm trong package `com.example.order`; mỗi public record được đặt trong một file Java riêng. Những điều kiện kiểm tra minh họa invariant của mô hình, có thể điều chỉnh theo nghiệp vụ thực tế.

### 3.1. Đối tượng con bất biến

```java
package com.example.order;

import java.util.Objects;

public record CustomerSnapshot(Long id, String name) {
    public CustomerSnapshot {
        Objects.requireNonNull(id, "customer.id");
        Objects.requireNonNull(name, "customer.name");
    }
}
```

```java
package com.example.order;

import java.util.Objects;

public record OrderLine(Long id, String sku, int quantity) {
    public OrderLine {
        Objects.requireNonNull(id, "line.id");
        Objects.requireNonNull(sku, "line.sku");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

### 3.2. Aggregate bảo vệ collection ngay trong constructor

```java
package com.example.order;

import java.util.List;
import java.util.Objects;

public record Order(
        Long id,
        String number,
        CustomerSnapshot customer,
        List<OrderLine> lines) {

    public Order {
        Objects.requireNonNull(id, "order.id");
        Objects.requireNonNull(number, "order.number");
        Objects.requireNonNull(customer, "order.customer");
        lines = List.copyOf(Objects.requireNonNull(lines, "order.lines"));
    }
}
```

Trong compact constructor của record, việc gán `lines = ...` thay giá trị sẽ được gán cho thành phần record. Sau constructor, accessor `lines()` trả về danh sách không cho sửa. Các phần tử `OrderLine` và `CustomerSnapshot` cũng chỉ chứa dữ liệu bất biến.

`List.copyOf` không chấp nhận phần tử `null`. Đây là lựa chọn thích hợp nếu mô hình quy định mỗi phần tử phải là một dòng hàng hợp lệ. Một đơn hàng không có dòng hàng được biểu diễn bằng danh sách rỗng, không phải danh sách chứa một phần tử `null`.

## 4. Ánh xạ SQL thành projection phẳng

### 4.1. Dùng kiểu nullable tại ranh giới SQL

```java
package com.example.order;

public record OrderRow(
        Long orderId,
        String orderNumber,
        Long customerId,
        String customerName,
        Long lineId,
        String lineSku,
        Integer lineQuantity) {
}
```

`lineQuantity` là `Integer` vì các cột của phía phải trong `LEFT JOIN` có thể là `NULL`, kể cả khi cột gốc trong bảng được khai báo `NOT NULL`. Chỉ chuyển sang `int` khi đã xác nhận có dòng hàng thật.

Projection phản ánh hình dạng kết quả SQL; aggregate phản ánh invariant của ứng dụng. Hai kiểu này có thể khác nhau mà vẫn giữ ánh xạ rõ ràng.

### 4.2. Khai báo Mapper

```java
package com.example.order;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderQueryMapper {
    List<OrderRow> selectRowsByOrderIds(
            @Param("orderIds") List<Long> orderIds);
}
```

### 4.3. Khai báo constructor resultMap tường minh

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderQueryMapper">

    <resultMap id="orderRowMap"
               type="com.example.order.OrderRow"
               autoMapping="false">
        <constructor>
            <idArg name="orderId" column="order_id"
                   javaType="java.lang.Long"/>
            <arg name="orderNumber" column="order_number"
                 javaType="java.lang.String"/>
            <arg name="customerId" column="customer_id"
                 javaType="java.lang.Long"/>
            <arg name="customerName" column="customer_name"
                 javaType="java.lang.String"/>
            <arg name="lineId" column="line_id"
                 javaType="java.lang.Long"/>
            <arg name="lineSku" column="line_sku"
                 javaType="java.lang.String"/>
            <arg name="lineQuantity" column="line_quantity"
                 javaType="java.lang.Integer"/>
        </constructor>
    </resultMap>

    <select id="selectRowsByOrderIds" resultMap="orderRowMap">
        SELECT
            o.id       AS order_id,
            o.number   AS order_number,
            c.id       AS customer_id,
            c.name     AS customer_name,
            l.id       AS line_id,
            l.sku      AS line_sku,
            l.quantity AS line_quantity
        FROM orders o
        JOIN customers c ON c.id = o.customer_id
        LEFT JOIN order_lines l ON l.order_id = o.id
        WHERE
        <choose>
            <when test="orderIds != null and !orderIds.isEmpty()">
                o.id IN
                <foreach collection="orderIds" item="orderId"
                         open="(" separator="," close=")">
                    #{orderId}
                </foreach>
            </when>
            <otherwise>
                1 = 0
            </otherwise>
        </choose>
        ORDER BY o.id, l.id
    </select>
</mapper>
```

Các điểm cần hiểu:

- Alias được khai báo cho từng cột, tránh nhầm nhiều cột cùng tên `id` hoặc `name`.
- Thứ tự các argument trong XML trùng canonical constructor của `OrderRow`; `name` làm rõ ý nghĩa từng argument. Dự án phải dùng phiên bản MyBatis tương thích với record và cấu hình nhận diện tên constructor phù hợp. Bật `-parameters` khi biên dịch Java là lựa chọn nên dùng cho các lớp constructor thông thường.
- `javaType` dùng đúng kiểu wrapper của projection. Không dùng alias cho primitive nếu constructor nhận `Long` hoặc `Integer`.
- `idArg` mô tả vai trò định danh của trường trong result map. Với kết quả phẳng này, mỗi hàng SQL vẫn tạo một `OrderRow`; MyBatis không tự gom thành `Order` chỉ vì có `idArg`.
- Giá trị `orderId` được bind bằng `#{...}`. Không ghép danh sách ID thành SQL qua `${...}`.
- Danh sách ID rỗng hoặc `null` cho kết quả rỗng. Điều này tránh câu `IN ()` và tránh vô tình bỏ điều kiện để đọc toàn bảng.
- `JOIN customers` thể hiện khách hàng là bắt buộc trong ví dụ. Nếu nghiệp vụ cho phép thiếu khách hàng, cần đổi JOIN và thiết kế lại biểu diễn thiếu dữ liệu ở tầng mô hình.

`ORDER BY o.id, l.id` tạo thứ tự ổn định cho đầu ra và cho collection trong mỗi đơn. Nếu nghiệp vụ có `line_position`, hãy dùng thứ tự đó kèm một khóa phụ ổn định. Không dựa vào thứ tự tự nhiên của bảng hoặc thứ tự ngẫu nhiên của execution plan.

## 5. Gom dữ liệu rồi tạo object bất biến

Bộ tích lũy được phép mutable trong lúc xử lý, nhưng không được lộ ra khỏi phương thức. Ranh giới quan trọng là aggregate được tạo sau khi đã thu thập đủ các hàng thuộc nó.

```java
package com.example.order;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class OrderAssembler {
    private OrderAssembler() {
    }

    public static List<Order> assemble(List<OrderRow> rows) {
        Objects.requireNonNull(rows, "rows");
        Map<Long, Accumulator> groups = new LinkedHashMap<>();

        for (OrderRow row : rows) {
            Objects.requireNonNull(row, "row");
            Long orderId = Objects.requireNonNull(row.orderId(), "orderId");
            Accumulator accumulator = groups.computeIfAbsent(
                    orderId, ignored -> new Accumulator(row));
            accumulator.accept(row);
        }

        List<Order> orders = new ArrayList<>(groups.size());
        for (Accumulator accumulator : groups.values()) {
            orders.add(accumulator.freeze());
        }
        return List.copyOf(orders);
    }

    private static final class Accumulator {
        private final Long id;
        private final String number;
        private final CustomerSnapshot customer;
        private final Map<Long, OrderLine> linesById = new LinkedHashMap<>();

        private Accumulator(OrderRow first) {
            id = first.orderId();
            number = Objects.requireNonNull(first.orderNumber(), "orderNumber");
            customer = new CustomerSnapshot(
                    first.customerId(), first.customerName());
        }

        private void accept(OrderRow row) {
            if (!Objects.equals(id, row.orderId())
                    || !Objects.equals(number, row.orderNumber())
                    || !Objects.equals(customer.id(), row.customerId())
                    || !Objects.equals(customer.name(), row.customerName())) {
                throw new IllegalStateException(
                        "Conflicting parent data for order " + id);
            }

            if (row.lineId() == null) {
                if (row.lineSku() != null || row.lineQuantity() != null) {
                    throw new IllegalStateException(
                            "Child data without lineId for order " + id);
                }
                return;
            }

            Integer quantity = Objects.requireNonNull(
                    row.lineQuantity(), "lineQuantity");
            OrderLine line = new OrderLine(
                    row.lineId(), row.lineSku(), quantity);
            OrderLine previous = linesById.putIfAbsent(line.id(), line);

            if (previous != null && !previous.equals(line)) {
                throw new IllegalStateException(
                        "Conflicting data for line " + line.id());
            }
        }

        private Order freeze() {
            return new Order(
                    id, number, customer, new ArrayList<>(linesById.values()));
        }
    }
}
```

Đoạn mã này chủ động xử lý các trường hợp mà một vòng lặp gom nhóm đơn giản dễ bỏ qua:

1. `LinkedHashMap` giữ thứ tự xuất hiện đầu tiên của đơn hàng và dòng hàng.
2. Hàng `LEFT JOIN` không có con tạo danh sách rỗng.
3. Dữ liệu cha lặp lại được đối chiếu, tránh âm thầm lấy giá trị từ hàng đầu khi các hàng sau mâu thuẫn.
4. Dòng hàng được nhận diện bằng `lineId`. Nếu phép JOIN làm cùng một dòng xuất hiện nhiều lần với dữ liệu giống nhau, nó chỉ được đưa vào collection một lần.
5. Cùng ID nhưng dữ liệu khác nhau gây lỗi rõ ràng, không bị ghi đè theo hàng cuối.
6. Constructor `Order` sao chép collection. Danh sách kết quả ngoài cùng cũng được đóng băng.

Chính sách khử trùng theo ID phù hợp khi collection biểu diễn tập các thực thể con duy nhất. Nếu nghiệp vụ cho phép nhiều lần xuất hiện của cùng đối tượng hoặc thứ tự lặp có ý nghĩa, cần dùng khóa thể hiện đúng từng lần xuất hiện. Không áp dụng khử trùng một cách máy móc cho mọi `List`.

Bộ gom nhóm trên không yêu cầu các hàng cùng cha đứng liền nhau, vì nó giữ map cho toàn bộ tập kết quả. Bộ nhớ sử dụng tăng theo số cha và số con được đọc. Muốn xử lý streaming với bộ nhớ giới hạn, cần thiết kế một thuật toán khác, bảo đảm SQL sắp xếp liên tiếp theo cha và chỉ phát aggregate khi đã kết thúc nhóm đó.

### Sử dụng trong service

```java
public List<Order> findOrders(List<Long> orderIds) {
    if (orderIds == null || orderIds.isEmpty()) {
        return List.of();
    }
    return OrderAssembler.assemble(
            orderQueryMapper.selectRowsByOrderIds(orderIds));
}
```

Nếu dùng MyBatis thuần, quản lý `SqlSession` bằng phạm vi đọc phù hợp, chẳng hạn `try-with-resources`. Nếu tích hợp Spring Boot và MyBatis-Spring, gọi mapper được quản lý bởi Spring; với một nghiệp vụ gồm nhiều lần đọc cần nhất quán, đặt ranh giới giao dịch ở service.

## 6. Khi nào ánh xạ trực tiếp đối tượng con bằng constructor hợp lý?

Đối tượng con một-một thường đơn giản hơn collection vì mọi dữ liệu cần thiết của nó có thể nằm trên cùng một hàng. Ví dụ một projection chỉ chứa đơn hàng và thông tin khách hàng:

```java
public record OrderHeader(
        Long id,
        String number,
        CustomerSnapshot customer) {
}
```

Có thể dùng một constructor result map cho con, sau đó tham chiếu nó từ argument của constructor cha:

```xml
<resultMap id="customerSnapshotMap"
           type="com.example.order.CustomerSnapshot"
           autoMapping="false">
    <constructor>
        <idArg name="id" column="id" javaType="java.lang.Long"/>
        <arg name="name" column="name" javaType="java.lang.String"/>
    </constructor>
</resultMap>

<resultMap id="orderHeaderMap"
           type="com.example.order.OrderHeader"
           autoMapping="false">
    <constructor>
        <idArg name="id" column="order_id" javaType="java.lang.Long"/>
        <arg name="number" column="order_number"
             javaType="java.lang.String"/>
        <arg name="customer" javaType="com.example.order.CustomerSnapshot"
             resultMap="customerSnapshotMap" columnPrefix="customer_"/>
    </constructor>
</resultMap>
```

Truy vấn tương ứng phải trả về alias `order_id`, `order_number`, `customer_id`, `customer_name`. Trong result map con, `id` và `name` là phần tên chưa có prefix; `columnPrefix` bổ sung `customer_` khi sử dụng từ cha. Không vừa ghi `customer_id` trong map con vừa thêm cùng prefix ở cha, vì điều đó có thể dẫn đến tìm nhầm `customer_customer_id`.

Ví dụ này giả định khách hàng luôn tồn tại. Với association tùy chọn, hãy quyết định rõ `null` có được chấp nhận trong constructor cha hay không, và kiểm thử cách phiên bản MyBatis đang dùng xử lý toàn bộ cột con là `NULL`. Các thiết lập tạo instance khi hàng rỗng có thể ảnh hưởng kết quả; không nên để một object con với các trường `null` xuất hiện ngoài dự kiến.

Ánh xạ constructor trực tiếp thích hợp khi hình dạng dữ liệu rõ ràng và invariant được đáp ứng tại thời điểm khởi tạo. Projection phẳng cộng assembler vẫn hữu ích nếu có nhiều quy tắc kiểm tra, nhiều association tùy chọn hoặc cần hợp nhất dữ liệu từ nhiều truy vấn.

## 7. Những cách dễ làm mất bất biến hoặc mất dữ liệu

### 7.1. Đóng băng collection trước khi MyBatis điền xong

Với cách mapping collection theo cơ chế tạo object rồi bổ sung phần tử, đoạn constructor sau có thể cắt đứt liên hệ với collection mà mapper đang bổ sung:

```java
public Order(Long id, List<OrderLine> lines) {
    this.id = id;
    this.lines = List.copyOf(lines);
}
```

Constructor trên đúng cho một lớp bất biến khi được gọi bằng danh sách đã đầy đủ. Vấn đề nằm ở thời điểm gọi: nếu danh sách truyền vào mới có một phần dữ liệu và mapper tiếp tục sửa danh sách nguồn sau đó, bản sao bên trong `Order` không nhận được phần còn lại.

Một biến thể khác là cung cấp collection không cho sửa trong khi cơ chế mapping cần gọi `add`. Khi đó có thể xuất hiện `UnsupportedOperationException`. Không sửa bằng cách bỏ bất biến khỏi domain một cách âm thầm; hãy dùng một tầng tích lũy, hoặc cấu hình constructor collection đã được xác nhận hỗ trợ đúng trên phiên bản dự án.

### 7.2. Dùng setter hoặc phản chiếu như hợp đồng của mô hình bất biến

Một lớp không có setter chưa chắc bất biến nếu mapper vẫn dựa vào việc ghi trường sau constructor. Record có trường final và các ràng buộc riêng; không nên thiết kế dựa trên giả định MyBatis sẽ luôn ghi được mọi trường private final bằng phản chiếu.

Với immutable type, khai báo constructor mapping rõ ràng hoặc một chiến lược tạo object phù hợp. `ObjectFactory` có thể hỗ trợ tạo instance trong các trường hợp tùy biến, nhưng riêng việc tạo được instance không tự giải quyết thời điểm hoàn thành collection hay invariant của aggregate.

### 7.3. Lazy loading association hoặc collection của domain bất biến

Lazy loading cần khả năng trì hoãn việc lấy dữ liệu và thường liên quan tới proxy. Record là final; nhiều cơ chế proxy cho lớp không áp dụng trực tiếp. Hơn nữa, một object nhìn như đã hoàn tất nhưng còn kích hoạt truy vấn về sau có thể gây khó khăn cho vòng đời session và kỳ vọng về dữ liệu đã được chụp tại thời điểm đọc.

Nếu kết quả trả ra là snapshot bất biến, hãy hoàn tất các truy vấn và lắp ghép trước khi trả về. Nếu cần tải theo yêu cầu, thiết kế một API truy vấn riêng thay vì giấu việc tải trong collection của snapshot.

### 7.4. Dùng constructor nested select mà bỏ qua số lượng truy vấn

Một argument constructor có thể được cung cấp qua nested select phù hợp. Điều đó không có nghĩa chi phí đọc nhiều cha sẽ thấp: một truy vấn cha cộng một truy vấn con cho từng cha vẫn có thể thành N+1.

Cache có thể giảm một số lần đọc lặp lại nhưng không phải bằng chứng rằng thiết kế đã tránh N+1. Hãy đo số statement thực thi với dữ liệu có nhiều cha khác nhau. Khi chọn nested select, cần kiểm tra cả trạng thái đầy đủ của collection trước khi đóng băng và chi phí truy vấn thực tế.

## 8. Hai truy vấn theo lô cho tập dữ liệu lớn

Một JOIN lớn có thể lặp lại dữ liệu cha rất nhiều lần. Khi cùng tải hai collection độc lập, chẳng hạn 5 dòng hàng và 4 nhãn, một đơn có thể tạo ra 20 hàng. Việc khử trùng trong Java chỉ xử lý hình dạng kết quả, không loại bỏ chi phí truyền và xử lý những hàng đã nhân lên.

Một phương án thường rõ ràng hơn:

1. Truy vấn trang đơn hàng cùng dữ liệu một-một.
2. Lấy các ID cha trong trang; nếu trang rỗng thì kết thúc.
3. Truy vấn toàn bộ dòng hàng bằng `WHERE order_id IN (...)`.
4. Nếu có collection khác, đọc nó bằng một truy vấn theo lô riêng.
5. Gom con theo ID cha, rồi tạo từng aggregate bất biến với danh sách đã đầy đủ.

Cách này giúp phân trang theo cha và tránh N+1. Với giới hạn số bind parameter của cơ sở dữ liệu, chia danh sách ID thành các lô có kích thước phù hợp. Không ghép ID thành chuỗi SQL để vượt qua giới hạn.

Khi thứ tự của trang được xác định theo ngày tạo hoặc điểm xếp hạng, giữ nguyên thứ tự cha từ truy vấn trang. Truy vấn `IN (...)` không đảm bảo trả theo thứ tự ID đầu vào.

Hai truy vấn cũng tạo ra một yêu cầu về tính nhất quán. Nếu dữ liệu thay đổi giữa lần đọc cha và lần đọc con, snapshot có thể không phản ánh cùng một thời điểm. Giao dịch và mức cô lập phải phù hợp với yêu cầu nghiệp vụ và hệ quản trị đang dùng. `@Transactional(readOnly = true)` tự nó không bảo đảm mọi hệ quản trị, mọi mức cô lập đều cung cấp cùng một snapshot cho nhiều statement.

### Tránh phân trang trực tiếp trên hàng JOIN

Nếu đặt `LIMIT 10` lên kết quả JOIN, đó thường là giới hạn 10 hàng kết quả, không phải 10 đơn hàng. Một đơn nhiều dòng có thể bị cắt giữa chừng; constructor vẫn tạo được object nhưng collection sẽ thiếu dữ liệu.

Hãy phân trang danh sách cha trước rồi đọc con theo các ID đó, hoặc dùng truy vấn con/CTE phân trang cha trước khi JOIN. Ranh giới trang phải dựa trên aggregate cần trả về.

## 9. Kiểm thử ở hai ranh giới

Cần kiểm thử cả ánh xạ SQL sang projection và projection sang mô hình bất biến. Chỉ kiểm tra phương thức assembler không phát hiện lỗi alias cột, chọn sai constructor hoặc hành vi `NULL` từ JDBC driver.

| Trường hợp | Kỳ vọng cần xác nhận |
| --- | --- |
| Một cha có hai con | Một aggregate, hai dòng đúng dữ liệu và thứ tự |
| Hai cha, một cha không có con | Hai aggregate; collection của cha rỗng là `[]` |
| Cùng dòng con lặp lại do JOIN | Khử trùng theo khóa đã chọn, không thêm hai bản sao |
| Cùng ID con nhưng dữ liệu khác | Lỗi rõ ràng theo chính sách của assembler |
| Dữ liệu cha mâu thuẫn giữa các hàng | Không âm thầm lấy hàng đầu hoặc hàng cuối |
| Có `lineId` nhưng quantity thiếu | Lỗi dữ liệu, không biến `NULL` thành số 0 |
| Association bắt buộc bị thiếu | Bị phát hiện bởi mapping hoặc invariant |
| Danh sách ID đầu vào rỗng | Kết quả rỗng, không đọc toàn bảng |
| Collection nguồn bị sửa sau constructor | Aggregate giữ nguyên nội dung đã tạo |
| Sửa collection trả về | Bị chặn |
| Dữ liệu qua nhiều trang | Không aggregate nào bị cắt collection |

Ví dụ kiểm tra sao chép phòng vệ bằng JUnit 5:

```java
@Test
void orderMustOwnAnImmutableSnapshotOfItsLines() {
    List<OrderLine> source = new ArrayList<>();
    source.add(new OrderLine(101L, "BOOK-01", 2));

    Order order = new Order(
            10L, "ORD-10", new CustomerSnapshot(7L, "An"), source);

    source.clear();

    assertEquals(1, order.lines().size());
    assertThrows(UnsupportedOperationException.class,
            () -> order.lines().add(new OrderLine(102L, "PEN-02", 3)));
}
```

Với kiểm thử tích hợp MyBatis, dùng cấu hình mapper thật và cơ sở dữ liệu có hành vi tương thích với môi trường triển khai. Kiểm tra ít nhất trường hợp cha nhiều con và `LEFT JOIN` không có con. Nếu chọn mapping constructor collection trực tiếp, bổ sung trường hợp nhiều cha xen kẽ, cùng ID xuất hiện lặp lại, các alias có prefix và thiết lập result ordering mà dự án sử dụng.

Đếm số câu SQL khi kiểm thử chiến lược nested select hoặc đọc theo lô. Đo cả dữ liệu trả về lẫn số truy vấn; một kết quả đúng vẫn có thể được tạo bằng quá nhiều lần truy cập cơ sở dữ liệu.

## 10. Chọn chiến lược theo cấu trúc dữ liệu

| Cấu trúc cần đọc | Chiến lược khởi đầu phù hợp | Điều cần chú ý |
| --- | --- | --- |
| Object phẳng bất biến | Constructor resultMap | Tên cột, kiểu argument, `NULL` và constructor đúng |
| Cha và con một-một bất biến | Constructor lồng nhau qua resultMap | Prefix, association tùy chọn, invariant |
| Cha và một collection bất biến | Projection phẳng rồi assembler | Nhận diện con, hàng rỗng, thứ tự và bộ nhớ |
| Trang cha kèm nhiều collection | Đọc cha rồi đọc con theo lô | Tính nhất quán, giới hạn tham số, thứ tự trang |
| Collection trong constructor được hỗ trợ trực tiếp | Dùng cấu hình của đúng phiên bản và kiểm thử tích hợp | Thời điểm constructor chạy, dữ liệu đầy đủ, grouping |

`resultOrdered="true"` là lời cam kết về thứ tự dữ liệu cho một số cơ chế xử lý nested results; nó không sắp xếp SQL thay ứng dụng và không tự biến một mô hình mutable thành immutable. Chỉ bật khi truy vấn thực sự bảo đảm các hàng của mỗi cha được nhóm đúng như MyBatis yêu cầu.

Cache MyBatis cũng không tạo ra bất biến. Một collection không cho sửa vẫn có thể chứa phần tử mutable, và object có setter vẫn có thể bị bên gọi thay đổi. Hãy bảo đảm hợp đồng bất biến của kiểu Java trước, rồi mới đánh giá phạm vi chia sẻ object và cấu hình cache trong ứng dụng.

## 11. Các điểm cần ghi nhớ

- Bất biến phải áp dụng tới collection, phần tử và mọi đối tượng con được công khai.
- Constructor của aggregate cần nhận dữ liệu đã hoàn chỉnh; danh sách mới có một phần tử chưa phải collection cuối cùng của một kết quả JOIN.
- Constructor mapping của object một-một và constructor mapping có collection là hai bài toán có độ phức tạp khác nhau.
- Projection SQL có thể dùng wrapper nullable, còn mô hình domain có thể bắt buộc dữ liệu sau bước kiểm tra.
- Một bộ tích lũy mutable được giữ kín trong quá trình đọc là công cụ hợp lý để tạo kết quả bất biến.
- Alias, khóa nhận diện, thứ tự, association rỗng, phân trang và số lượng truy vấn đều là một phần của tính đúng đắn của ánh xạ.
- Nếu chọn khả năng ánh xạ collection trong constructor của MyBatis, hãy xác nhận trên phiên bản và cấu hình thực tế bằng kiểm thử tích hợp.