# Cắt quan hệ vòng và giới hạn độ sâu của mô hình đọc

Một khách hàng có danh sách đơn hàng; mỗi đơn lại tham chiếu khách hàng. Nếu mô hình đọc mở rộng đầy đủ cả hai chiều, ứng dụng có thể đi từ khách hàng sang đơn, quay về khách hàng, rồi tiếp tục đọc đơn. Tình huống tương tự xuất hiện ở phòng ban cha–con, bình luận trả lời lẫn nhau hoặc danh mục nhiều tầng.

Trong chương **Quan hệ dữ liệu** của MYBATIS, cần thiết kế điểm dừng của mô hình đọc thay vì để mọi quan hệ trong cơ sở dữ liệu trở thành đường mở rộng đối tượng. MyBatis giúp ứng dụng Java chủ động viết SQL và ánh xạ tham số, kết quả về đối tượng; phạm vi dữ liệu được đọc vẫn là quyết định của SQL, Mapper, resultMap và tầng dịch vụ.

Bài học trình bày hai hướng bổ sung cho nhau: cắt vòng bằng DTO và tham chiếu định danh, đồng thời giới hạn độ sâu khi thực sự cần đọc dữ liệu phân cấp. Ví dụ SQL sử dụng PostgreSQL; phần cây dùng recursive CTE với đường đi để tránh lặp nút trên cùng một nhánh.

## 1. Vòng trong dữ liệu, vòng trong mapping và vòng trong đối tượng

Ba dạng vòng cần được phân biệt:

| Dạng | Ví dụ | Điều cần kiểm soát |
|---|---|---|
| Quan hệ có thể đi hai chiều | Customer có Orders, Order có Customer | Hình dạng mô hình đọc của từng trường hợp sử dụng |
| Đường gọi mapping quay lại | findCustomer → findOrders → findCustomer | Số truy vấn, tham số và điểm dừng tải quan hệ |
| Tham chiếu đối tượng thành chu trình | order.customer.orders chứa lại order | Duyệt đối tượng, serialize, equals, hashCode, toString |

Một quan hệ hai chiều hợp lệ trong nghiệp vụ không nhất thiết là dữ liệu lỗi. Nhưng không vì thế mọi phản hồi API đều phải chứa đầy đủ cả hai chiều.

Ngược lại, một bảng phòng ban chỉ có một cột `parent_id` vẫn có thể chứa chu trình dữ liệu nếu các bản ghi trỏ cha theo vòng. Ràng buộc khóa ngoại chỉ bảo đảm bản ghi cha được tham chiếu tồn tại; nó không tự chứng minh cấu trúc là một cây không có chu trình.

Một mô hình không có vòng cũng có thể quá sâu. Chuỗi 10.000 nút khác nhau không lặp ID nhưng vẫn có thể gây quá nhiều truy vấn, bộ nhớ hoặc độ sâu khi xử lý.

## 2. Vì sao mở rộng mọi quan hệ là một hợp đồng khó kiểm soát?

Xét cấu trúc:

```text
Customer
    orders[]
        customer
            orders[]
                customer
                    ...
```

Nếu mapper tiếp tục gọi truy vấn cho từng quan hệ, số câu SQL có thể tăng mạnh. Nếu một cơ chế tái sử dụng đối tượng giữ được cùng thực thể trong bộ nhớ, đồ thị vẫn có thể chứa vòng tham chiếu.

Những lỗi có thể xuất hiện ở nhiều nơi:

- Nested select tạo truy vấn lặp hoặc N+1 qua nhiều tầng.
- Serialize theo các getter tiếp tục mở rộng quan hệ lazy.
- `toString()` đệ quy qua hai phía làm log rất lớn hoặc tràn ngăn xếp.
- `equals()` và `hashCode()` đi qua đồ thị quan hệ có vòng.
- Phản hồi trả dữ liệu vượt nhu cầu màn hình hoặc quyền đọc của trường hợp sử dụng.

MyBatis có những cơ chế nhận diện và xử lý tham chiếu trong một số luồng mapping. Không nên xem chúng là một chính sách giới hạn độ sâu cho nghiệp vụ. Một cấu hình không phát sinh đệ quy vô hạn vẫn có thể trả một đồ thị quá lớn hoặc không thể serialize theo hợp đồng mong muốn.

## 3. Xác định mô hình đọc theo từng yêu cầu

Một thiết kế hữu ích bắt đầu bằng câu hỏi: người gọi cần biết gì trong phản hồi này?

| Trường hợp sử dụng | Cấu trúc đọc phù hợp để xem xét |
|---|---|
| Chi tiết một đơn | Đơn, khách hàng tóm tắt, các dòng đơn cần dùng |
| Danh sách đơn của khách hàng | Một trang đơn tóm tắt, mỗi đơn giữ customerId nếu cần |
| Chi tiết khách hàng | Thông tin khách hàng và thống kê hoặc liên kết đến trang đơn |
| Cây phòng ban | Một gốc và các mức con trong giới hạn đã quy định |
| Điều hướng từ con về cha | parentId hoặc một đối tượng cha tóm tắt có điểm dừng |

Không có yêu cầu rằng một bảng chỉ được ánh xạ vào đúng một lớp Java trong mọi truy vấn. Có thể có `OrderSummary`, `OrderDetailView`, `CustomerSummary` và các projection riêng cho báo cáo.

Một mô hình đọc là cấu trúc phục vụ lấy dữ liệu, không nhất thiết là bản sao toàn bộ quan hệ của schema hoặc mọi hành vi của domain model.

## 4. Cắt vòng bằng đối tượng tóm tắt và ID tham chiếu

Với màn hình chi tiết đơn hàng, chọn cấu trúc:

```text
OrderDetailView
    id
    code
    customer: CustomerSummary
        id
        name
    items[]: OrderItemView
        id
        orderId
        sku
        quantity
```

Điểm dừng được thể hiện ngay trong kiểu:

- `CustomerSummary` không có collection `orders`.
- `OrderItemView` giữ `orderId`, không có trường `order` quay về toàn bộ cha.
- Không tiếp tục mở rộng lịch sử, địa chỉ hoặc những quan hệ chưa thuộc phản hồi.

Một tham chiếu ID không làm mất quan hệ trong cơ sở dữ liệu. Nó giữ khả năng định danh và điều hướng có chủ đích mà không nhúng lại toàn bộ đồ thị.

Nếu một màn hình cần thông tin cha, có thể dùng một `ParentSummary` chỉ chứa ID và tên, thay vì cho chính kiểu cha đầy đủ lồng vào con rồi quay lại danh sách con.

## 5. Ví dụ hoàn chỉnh: mô hình đọc đơn hàng không quay ngược

### 5.1. Schema thực hành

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
VALUES (1001, 'ORD-1001', 101);

INSERT INTO order_item (item_id, order_id, sku, quantity)
VALUES
    (5001, 1001, 'SKU-A', 1),
    (5002, 1001, 'SKU-B', 2);
```

### 5.2. CustomerSummary

```java
package example.orders;

public class CustomerSummary {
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

### 5.3. OrderItemView

```java
package example.orders;

public class OrderItemView {
    private Long id;
    private Long orderId;
    private String sku;
    private Integer quantity;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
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

### 5.4. OrderDetailView

```java
package example.orders;

import java.util.ArrayList;
import java.util.List;

public class OrderDetailView {
    private Long id;
    private String code;
    private CustomerSummary customer;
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

    public CustomerSummary getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerSummary customer) {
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

Các bean này không chứa thuộc tính quay lại cha đầy đủ. `autoMapping` cũng sẽ được tắt trong ví dụ để phạm vi thuộc tính nhận dữ liệu được khai báo rõ.

Việc bỏ một quan hệ khỏi DTO đọc không xóa khóa ngoại, không thay đổi schema và không khiến MyBatis tự thực hiện thao tác ghi. Nếu ứng dụng cần cập nhật dữ liệu, mapper ghi vẫn là hợp đồng riêng.

## 6. resultMap có điểm dừng rõ ràng

Interface:

```java
package example.orders;

import org.apache.ibatis.annotations.Param;

public interface OrderReadMapper {
    OrderDetailView findDetailById(@Param("id") Long id);
}
```

XML:

```xml
<mapper namespace="example.orders.OrderReadMapper">
    <resultMap id="customerSummaryMap"
               type="example.orders.CustomerSummary"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
    </resultMap>

    <resultMap id="itemViewMap"
               type="example.orders.OrderItemView"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="orderId" column="order_id"/>
        <result property="sku" column="sku"/>
        <result property="quantity" column="quantity"/>
    </resultMap>

    <resultMap id="orderDetailMap"
               type="example.orders.OrderDetailView"
               autoMapping="false">
        <id property="id" column="order_id"/>
        <result property="code" column="order_code"/>

        <association property="customer"
                     resultMap="customerSummaryMap"
                     columnPrefix="customer_"
                     notNullColumn="id"/>

        <collection property="items"
                    resultMap="itemViewMap"
                    columnPrefix="item_"
                    notNullColumn="id"/>
    </resultMap>

    <select id="findDetailById" resultMap="orderDetailMap">
        SELECT
            o.order_id AS order_id,
            o.order_code AS order_code,
            c.customer_id AS customer_id,
            c.customer_name AS customer_name,
            i.item_id AS item_id,
            i.order_id AS item_order_id,
            i.sku AS item_sku,
            i.quantity AS item_quantity
        FROM purchase_order o
        LEFT JOIN customer c ON c.customer_id = o.customer_id
        LEFT JOIN order_item i ON i.order_id = o.order_id
        WHERE o.order_id = #{id}
        ORDER BY i.item_id
    </select>
</mapper>
```

`customerSummaryMap` không tham chiếu mapping đơn. `itemViewMap` cũng không tham chiếu `orderDetailMap`. Đường mở rộng kết thúc sau các nhóm thuộc tính đã chỉ định.

Mapping vẫn giữ ID cha và ID con để nhận diện các đối tượng từ các hàng join lặp. `notNullColumn` giúp không tạo phần tử con giả khi phía con không có hàng; nó không phải thuộc tính giới hạn độ sâu.

SQL này đọc một đơn. Độ rộng collection vẫn phụ thuộc số dòng hàng của đơn đó. Với đơn rất lớn, có thể cần một endpoint hoặc truy vấn phân trang dòng hàng riêng; mô hình hữu hạn về độ sâu chưa tự bảo đảm nhỏ về kích thước.

## 7. Sử dụng mô hình mà không mở thêm quan hệ

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và đăng ký mapper:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderReadMapper mapper = session.getMapper(OrderReadMapper.class);
    OrderDetailView order = mapper.findDetailById(1001L);

    if (order == null) {
        throw new IllegalStateException("Không tìm thấy đơn mẫu");
    }

    System.out.println(order.getCustomer().getName());
    for (OrderItemView item : order.getItems()) {
        System.out.println(item.getOrderId() + ": " + item.getSku());
    }
}
```

Với dữ liệu và khóa ngoại của ví dụ, khách hàng tồn tại. Một ứng dụng có thêm bộ lọc quyền hoặc quan hệ tùy chọn cần xử lý trạng thái quan hệ phù hợp với hợp đồng riêng.

Điểm dừng không phụ thuộc vào việc caller “nhớ đừng gọi thêm getter”. `CustomerSummary` không cung cấp `getOrders()`, và dòng hàng không cung cấp `getOrder()` để quay lại một đồ thị cha đầy đủ.

Một phản hồi tương ứng có hình dạng hữu hạn:

```json
{
  "id": 1001,
  "code": "ORD-1001",
  "customer": {
    "id": 101,
    "name": "Nguyễn An"
  },
  "items": [
    {"id": 5001, "orderId": 1001, "sku": "SKU-A", "quantity": 1},
    {"id": 5002, "orderId": 1001, "sku": "SKU-B", "quantity": 2}
  ]
}
```

Người gọi có thể dùng `customer.id` hoặc `orderId` để yêu cầu một tài nguyên khác khi thật sự cần, thay vì nhận toàn bộ những tài nguyên liên quan trong một lần đọc.

## 8. Lazy loading và cache không phải giới hạn độ sâu

### Lazy chỉ đổi thời điểm lấy quan hệ

Nếu mapping vẫn là:

```text
Customer → orders → customer → orders → ...
```

đặt các nhánh thành lazy không tự định nghĩa nơi kết thúc. Một serializer duyệt getter có thể lần lượt kích hoạt các quan hệ đó.

Lazy có thể tránh đọc dữ liệu không được truy cập, nhưng không thay thế một mô hình phản hồi có phạm vi rõ ràng.

### Cache chỉ dùng lại kết quả phù hợp

Cache có thể tránh một số truy vấn lặp cho cùng khóa và statement. Nó không quyết định một phản hồi chỉ được sâu hai mức và không bảo đảm một đồ thị có vòng sẽ được serialize theo ý muốn.

### autoMapping=false chỉ kiểm soát phần tự tìm thuộc tính

Thiết lập này không vô hiệu hóa các association hoặc collection đã được khai báo rõ. Một đường nested select có vòng vẫn cần được thiết kế lại; tắt tự động ánh xạ không tự cắt đường đó.

MyBatis không cung cấp một thuộc tính tổng quát `maxDepth` trên mọi resultMap để tự giới hạn tất cả quan hệ trong mô hình. Nếu ứng dụng đưa ra tham số độ sâu, SQL hoặc tầng tải dữ liệu phải thực sự thực thi chính sách đó.

## 9. Khi cần đọc cây, hãy định nghĩa độ sâu trước

Với cây phòng ban, có thể quy ước:

```text
Nút gốc:          depth = 0
Con trực tiếp:    depth = 1
Cháu trực tiếp:   depth = 2
```

Khi `maxDepth = 2`, chỉ mở rộng đến các nút sâu hai cạnh so với gốc. Đây là định nghĩa cần có trong hợp đồng; nói “hai cấp” mà không xác định có tính gốc hay không dễ gây lệch cách hiểu.

Giới hạn độ sâu cần được áp dụng lúc lấy dữ liệu hoặc trong một thuật toán tải có giới hạn. Tải toàn bộ cây bằng nhiều nested select rồi mới cắt DTO cuối cùng không tránh chi phí SQL đã phát sinh.

Một cấu trúc phân cấp có thể được đọc thành các hàng phẳng gồm ID, parentId và depth, sau đó dựng DTO trong tầng dịch vụ. Không bắt buộc resultMap phải tự đệ quy qua mọi cấp.

## 10. Ví dụ recursive CTE có giới hạn và chặn vòng trên đường đi

### 10.1. Bảng phòng ban

```sql
CREATE TABLE department (
    department_id BIGINT PRIMARY KEY,
    parent_id BIGINT,
    department_name VARCHAR(100) NOT NULL,
    FOREIGN KEY (parent_id) REFERENCES department(department_id)
);

CREATE INDEX idx_department_parent_id ON department(parent_id);

INSERT INTO department (
    department_id, parent_id, department_name
)
VALUES
    (1, NULL, 'Công ty'),
    (2, 1, 'Khối kỹ thuật'),
    (3, 2, 'Nhóm nền tảng'),
    (4, 3, 'Tổ dữ liệu'),
    (5, 1, 'Khối vận hành');
```

### 10.2. Hàng kết quả làm DTO phẳng

Với Java 17, có thể dùng record và mapping constructor tường minh:

```java
package example.departments;

public record DepartmentRow(
    Long id,
    Long parentId,
    String name,
    Integer depth
) {
}
```

Interface:

```java
package example.departments;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface DepartmentReadMapper {
    List<DepartmentRow> findSubtree(
        @Param("rootId") Long rootId,
        @Param("maxDepth") int maxDepth
    );
}
```

### 10.3. Mapper đọc một phần cây

```xml
<mapper namespace="example.departments.DepartmentReadMapper">
    <resultMap id="departmentRowMap"
               type="example.departments.DepartmentRow"
               autoMapping="false">
        <constructor>
            <idArg column="department_id" javaType="java.lang.Long"/>
            <arg column="parent_id" javaType="java.lang.Long"/>
            <arg column="department_name" javaType="java.lang.String"/>
            <arg column="depth" javaType="java.lang.Integer"/>
        </constructor>
    </resultMap>

    <select id="findSubtree" resultMap="departmentRowMap">
        WITH RECURSIVE department_tree AS (
            SELECT
                d.department_id,
                d.parent_id,
                d.department_name,
                0 AS depth,
                ARRAY[d.department_id] AS path
            FROM department d
            WHERE d.department_id = #{rootId}

            UNION ALL

            SELECT
                child.department_id,
                child.parent_id,
                child.department_name,
                tree.depth + 1 AS depth,
                tree.path || child.department_id AS path
            FROM department child
            JOIN department_tree tree
              ON child.parent_id = tree.department_id
            WHERE tree.depth &lt; #{maxDepth}
              AND NOT (child.department_id = ANY(tree.path))
        )
        SELECT
            department_id,
            parent_id,
            department_name,
            depth
        FROM department_tree
        ORDER BY path
    </select>
</mapper>
```

`&lt;` là cách biểu diễn ký tự `<` trong XML. Bốn tham số constructor được khai báo theo thứ tự tương ứng bốn thành phần record; ví dụ không phụ thuộc vào việc tự suy tên thuộc tính cho constructor.

Câu truy vấn có hai điểm dừng độc lập:

| Điều kiện | Mục đích |
|---|---|
| `tree.depth < maxDepth` | Chỉ sinh mức con khi cha chưa ở mức giới hạn |
| Nút con chưa thuộc `tree.path` | Không quay lại một ID đã có trên cùng đường đi |

Với gốc `1`, `maxDepth = 2`, kết quả gồm các nút ở mức 0, 1 và 2; nút `4` ở mức 3 không được mở rộng tới.

`path` là thông tin phục vụ truy vấn, không được ánh xạ vào một quan hệ cha–con Java có vòng. `ORDER BY path` tạo thứ tự dựa trên các ID dọc đường đi trong ví dụ; nếu nghiệp vụ có thứ tự hiển thị riêng, cần bổ sung quy tắc tương ứng.

## 11. Giới hạn phải có hiệu lực trong quá trình mở rộng

Ở ví dụ CTE, điều kiện độ sâu nằm trong phần đệ quy. Nếu chỉ thêm một điều kiện lọc depth ở SELECT cuối mà vẫn để phần đệ quy tiếp tục, ứng dụng chưa bảo đảm tránh được chi phí mở rộng những mức sâu hơn.

Trước khi gọi mapper, dịch vụ có thể chấp nhận một phạm vi nhỏ có chủ đích:

```java
if (maxDepth < 0 || maxDepth > 3) {
    throw new IllegalArgumentException("Độ sâu phải nằm trong khoảng 0 đến 3");
}
```

Giới hạn `3` ở đây là lựa chọn minh họa của hợp đồng, không phải giá trị mặc định MyBatis. Khi `maxDepth = 0`, chỉ đọc gốc. Khi gốc không tồn tại, kết quả là danh sách rỗng.

Trong hệ thống nhiều tenant hoặc có quyền xem từng nhánh, điều kiện phạm vi phải được giữ ở cả phần gốc và phần mở rộng thích hợp. Không lọc quyền ở một nơi rồi để truy vấn đệ quy tự đi sang dữ liệu ngoài phạm vi được phép.

Nếu không dùng recursive CTE, có thể tải từng mức bằng truy vấn theo tập `parentId`, kiểm soát frontier và độ sâu trong dịch vụ. Cách đó cần một thuật toán tải riêng; một nested select gọi lại chính nó không tự trở thành thuật toán có giới hạn.

## 12. Chặn chu trình theo đường đi khác với loại mọi lần lặp ID

Ở ví dụ phòng ban một cha, kiểm tra ID trong path giúp ngăn quay lại một tổ tiên trong cùng nhánh.

Với một đồ thị tổng quát, một nút có thể được đi tới qua nhiều đường hợp lệ. Hai chính sách có ý nghĩa khác nhau:

- **Tập ID của đường hiện tại:** chặn việc quay về nút đã có trên nhánh đó.
- **Tập ID đã gặp trong toàn lượt duyệt:** mỗi nút chỉ được xử lý một lần trong toàn kết quả.

Chính sách thứ hai có thể làm mất một đường đi mà người dùng cần nhìn thấy. Chính sách thứ nhất có thể giữ nhiều đường tới cùng ID và tăng kích thước kết quả.

Cần chọn theo hợp đồng: trả một cây hiển thị, một danh sách nút duy nhất hay một tập đường đi. Không dùng một tập `visited` toàn cục mà không xác định việc bỏ một lần xuất hiện khác có hợp lệ hay không.

Giới hạn độ sâu vẫn cần thiết ngay cả khi đã có cơ chế chặn vòng, vì một chuỗi dài không lặp nút vẫn có thể vượt ngân sách đọc.

## 13. Phân biệt nút lá với nút chưa được mở rộng

Nếu một nút ở ranh giới độ sâu có `children = []`, người gọi có thể hiểu nhầm rằng nút đó không có con thật trong dữ liệu.

Có thể dùng trạng thái rõ ràng trong DTO phản hồi:

```json
{
  "id": 3,
  "name": "Nhóm nền tảng",
  "children": [],
  "childrenState": "NOT_EXPANDED"
}
```

Một hợp đồng minh họa:

| Trạng thái | Ý nghĩa |
|---|---|
| `LOADED` | Tập con thuộc phạm vi yêu cầu đã được đọc đầy đủ |
| `NOT_EXPANDED` | Chưa yêu cầu hoặc chưa cho phép mở rộng con ở mức này |
| `TRUNCATED` | Đã đọc một phần nhưng dừng theo giới hạn có khai báo |

Các tên trên là thiết kế DTO của ứng dụng, không phải thuộc tính sẵn có của MyBatis.

Nếu một nút thực sự đã được đọc đủ con và không có con, nó có thể mang `childrenState = LOADED` cùng collection rỗng. Không tự đặt `hasChildren=false` cho nút bị dừng vì độ sâu khi chưa có dữ liệu chứng minh.

Muốn trả `hasChildren` chính xác tại ranh giới, cần một cách kiểm tra tồn tại phù hợp, có thể theo tập thay vì một nested select cho từng nút. Việc bổ sung metadata cũng cần được tính vào chi phí truy vấn.

## 14. Độ sâu không giới hạn độ rộng và kích thước

Một cây chỉ sâu một mức vẫn có thể có 100.000 con. Vì vậy một hợp đồng đọc lớn có thể cần nhiều ngân sách:

- Độ sâu mở rộng tối đa.
- Số nút hoặc số phần tử con tối đa.
- Kích thước trang tại từng tài nguyên phù hợp.
- Kích thước phản hồi và thời gian xử lý chấp nhận được.

Ví dụ CTE ở trên giới hạn độ sâu và chặn chu trình trên nhánh; nó chưa thực hiện một ngân sách tổng số nút. Không nên dùng nó như một bảo đảm rằng cây có độ rộng bất kỳ sẽ được xử lý với cùng chi phí nhỏ.

Thêm LIMIT ở SELECT cuối có thể giới hạn số hàng được trả cho ứng dụng, nhưng không phải bảo đảm chung rằng cơ sở dữ liệu chỉ thực hiện đúng lượng công việc đó, đặc biệt khi còn cần đệ quy và sắp xếp. Cũng không nên cắt hàng âm thầm rồi biểu diễn kết quả như cây đầy đủ.

Nếu cần kiểm soát chặt cây lớn, có thể chọn đọc con trực tiếp theo trang hoặc tải từng mức theo ngân sách, kèm metadata về phần bị cắt. Quy tắc thứ tự và phần tiếp theo phải được xác định để người gọi có thể mở rộng dữ liệu một cách ổn định.

## 15. Cắt ở tầng serialize và cắt ở tầng đọc có mục đích khác nhau

Thư viện JSON có thể có annotation để bỏ thuộc tính hoặc xử lý tham chiếu. Những cơ chế này có thể giúp biểu diễn một đồ thị đã có trong bộ nhớ, nhưng không tự chứng minh truy vấn SQL đã được giới hạn.

| Cách kiểm soát | Điều nó có thể giải quyết | Điều vẫn cần thiết kế |
|---|---|---|
| Bỏ một trường khi serialize | Tránh xuất một nhánh trong phản hồi | Nhánh có được tải trước đó hay không |
| Dùng DTO không có đường quay lại | Hình dạng phản hồi có điểm dừng | SQL cung cấp đúng dữ liệu, độ rộng collection |
| Giới hạn trong truy vấn hoặc thuật toán tải | Phạm vi dữ liệu được mở rộng | Metadata về phần chưa đọc và hợp đồng API |
| Chặn chu trình khi duyệt | Không quay lại nút theo chính sách | Độ sâu, số nút và ý nghĩa lần xuất hiện lặp |

Một DTO được tạo bằng cách duyệt toàn bộ đồ thị lazy trước rồi mới bỏ bớt trường có thể vẫn chịu chi phí tải rất lớn. Nên xác định projection hoặc quá trình ghép DTO chỉ truy cập những dữ liệu cần dùng.

Trong Spring Boot, có thể hoàn thiện DTO trong dịch vụ với ranh giới giao dịch được quản lý, rồi trả một cấu trúc thuần không còn phụ thuộc các lazy loader. Không để quá trình serialize quyết định ngẫu nhiên phần nào của mô hình persistence sẽ được tải tiếp.

## 16. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra |
|---|---|
| Phản hồi tiếp tục lồng customer và orders | Hai chiều quan hệ đều dùng kiểu đầy đủ, không có điểm dừng |
| Không có vòng nhưng vẫn chạy quá nhiều SQL | Cây sâu hoặc nhiều nhánh nested select tạo N+1 |
| JSON không còn vòng nhưng thời gian đọc không giảm | Chỉ cắt ở serializer sau khi dữ liệu đã được tải |
| Đặt lazy mà serialize vẫn phát sinh truy vấn | Getter quan hệ vẫn bị duyệt và kích hoạt loader |
| Có visited nhưng mất đường đi hợp lệ | Dùng tập toàn cục trong khi hợp đồng cần nhiều đường tới cùng nút |
| Giới hạn độ sâu nhưng bỏ sót công việc sâu | Chỉ lọc ở bước cuối thay vì chặn phần mở rộng |
| Nút ở ranh giới bị báo là không có con | Không phân biệt chưa mở rộng với đã tải đủ và rỗng |
| Độ sâu nhỏ nhưng phản hồi rất lớn | Chưa giới hạn số con hoặc tổng số nút |
| SQL hữu hạn nhưng log tràn ngăn xếp | equals, hashCode hoặc toString của đối tượng vẫn duyệt tham chiếu vòng |
| Mô hình đọc mới vô tình kéo thêm quan hệ | Tái sử dụng một resultMap đầy đủ hoặc projection không phù hợp |

Khi dùng lại resultMap bằng định danh hoặc `extends`, cần xem cả association và collection nhận lại từ cấu hình nền. Một resultMap tên có vẻ là summary nhưng kế thừa các quan hệ sâu vẫn có thể mở rộng ngoài phạm vi mong muốn.

## 17. Bài tập thực hành

Với các ví dụ của bài:

1. Vẽ vòng Customer–Order nếu cả hai cùng dùng kiểu đầy đủ, rồi chỉ ra cạnh đã được cắt bằng `CustomerSummary` và `orderId`.
2. Đọc đơn `1001`, đối chiếu đầy đủ ID cha, ID khách hàng và ID dòng hàng trong mô hình hữu hạn.
3. Thiết kế một phản hồi danh sách đơn của khách hàng mà không nhúng lại toàn bộ khách hàng cùng danh sách đơn lần nữa.
4. Đọc cây phòng ban từ gốc `1` với maxDepth bằng `0`, `1`, `2`; xác định chính xác tập nút ở từng lượt.
5. Phân tích một chu trình giả định trong dữ liệu phòng ban và chỉ ra điều kiện path nào ngăn quay lại nút cũ trên nhánh.
6. Thiết kế metadata cho nút `3` khi dừng ở độ sâu `2`, tránh khẳng định sai rằng nó không có con.
7. Phân tích trường hợp gốc có số con rất lớn và bổ sung chính sách số nút, phân trang hoặc mở rộng từng nhánh.
8. Kiểm tra trong thiết kế đâu là giới hạn SQL, đâu là giới hạn DTO, đâu là chính sách serialize; không dùng một lớp để mặc định thay thế cả ba.

Một mô hình đọc có phạm vi rõ cần có hướng mở rộng, kiểu tóm tắt hoặc ID ở điểm dừng, và giới hạn thực thi khi dữ liệu phân cấp được duyệt động. Khi có phần chưa đọc, phản hồi cần biểu diễn đúng trạng thái đó để cấu trúc Java nhỏ gọn vẫn giữ được ý nghĩa của dữ liệu.