# Bài toán N+1 và sự khác nhau giữa ý định đối tượng với thực thi SQL

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích cách truy vấn hướng đối tượng biểu đạt yêu cầu trên entity và quan hệ giữa entity.
- Phân biệt thao tác điều hướng object graph trong mã nguồn với số câu SQL thực tế được gửi tới cơ sở dữ liệu.
- Nhận biết bài toán N+1 phát sinh từ lazy loading và các lần truy cập quan hệ lặp lại.
- Chọn cách nạp dữ liệu phù hợp: lazy loading, fetch join, entity graph, batch fetching hoặc DTO projection.
- Nhận diện các rủi ro khi nạp nhiều collection, phân trang, serialize object graph và truy cập dữ liệu ngoài transaction.
- Đo số câu SQL, kiểm tra kế hoạch thực thi và viết kiểm thử để bảo đảm truy vấn vừa đúng vừa hiệu quả.

## 1. Truy vấn đối tượng mô tả điều gì?

Trong ứng dụng hướng đối tượng, dữ liệu thường được biểu diễn thành các đối tượng có trạng thái và quan hệ. Ví dụ, một cửa hàng có các lớp:

```java
class Customer {
    Long id;
    String name;
    List<Order> orders;
}

class Order {
    Long id;
    Instant createdAt;
    Customer customer;
    List<OrderItem> items;
}

class OrderItem {
    Long id;
    Product product;
    int quantity;
}

class Product {
    Long id;
    String name;
    BigDecimal price;
}
```

Mã ứng dụng có thể diễn đạt ý định bằng cách làm việc với đối tượng:

```java
Customer customer = customerRepository.findById(customerId)
    .orElseThrow();

for (Order order : customer.getOrders()) {
    System.out.println(order.getCreatedAt());
}
```

Người viết đang yêu cầu một Customer và các Order liên quan. Trong mô hình đối tượng, `customer.getOrders()` trông giống như đọc một thuộc tính hoặc gọi một phương thức thông thường.

Nhưng nếu các đối tượng được ánh xạ tới cơ sở dữ liệu quan hệ thông qua ORM (*Object-Relational Mapping*), việc đọc thuộc tính có thể kích hoạt truy vấn SQL. Một quan hệ lazy có thể chưa được nạp khi Customer được lấy về. Khi mã gọi `getOrders()`, ORM có thể gửi thêm SQL để tải các hàng liên quan.

Vì vậy cần phân biệt hai lớp:

- **Ý định ở cấp đối tượng**: lấy một khách hàng, điều hướng tới các đơn hàng, sản phẩm hoặc quan hệ khác.
- **Thực thi ở cấp dữ liệu**: ORM tạo câu SQL, gửi tới DBMS, nhận hàng, ánh xạ thành entity và quản lý trạng thái trong persistence context.

Một câu truy vấn hướng đối tượng không nhất thiết tương ứng với đúng một câu SQL. ORM có thể phát một câu, nhiều câu, trì hoãn việc truy vấn đến lúc truy cập thuộc tính, hoặc biến đổi yêu cầu thành một kế hoạch truy xuất khác.

## 2. Object graph và quan hệ trong cơ sở dữ liệu

Object graph là mạng các đối tượng có tham chiếu tới nhau. Ví dụ:

```text
Customer
   |
   +-- orders
          |
          +-- Order
          |     |
          |     +-- items
          |            |
          |            +-- OrderItem
          |                    |
          |                    +-- product
          |
          +-- Order
                |
                +-- items
```

Trong cơ sở dữ liệu quan hệ, các quan hệ này thường được lưu bằng khóa chính và khóa ngoại:

```text
customers
---------
id (PK)
name

orders
------
id (PK)
customer_id (FK -> customers.id)
created_at

order_items
-----------
id (PK)
order_id (FK -> orders.id)
product_id (FK -> products.id)
quantity

products
--------
id (PK)
name
price
```

ORM nối hai cách biểu diễn bằng metadata ánh xạ:

- Một entity thường ánh xạ tới một bảng hoặc một nguồn dữ liệu.
- Thuộc tính đơn giản ánh xạ tới cột.
- Quan hệ một-nhiều thường được biểu diễn bằng khóa ngoại ở phía nhiều.
- Quan hệ nhiều-nhiều thường được biểu diễn qua bảng liên kết.
- Persistence context theo dõi entity đã nạp và trạng thái của chúng trong một đơn vị làm việc.

Object graph có thể được mở rộng dần trong lúc chương trình chạy. Nhưng DBMS chỉ hiểu câu SQL và dữ liệu quan hệ. ORM phải quyết định lúc nào tải quan hệ, tải bằng cách nào và làm sao giữ tính nhất quán của entity.

Đây là nguồn gốc của một khác biệt quan trọng: **mã nguồn có thể trông như đang đọc dữ liệu trong bộ nhớ, trong khi thực tế nó đang kích hoạt I/O tới cơ sở dữ liệu**.

## 3. Lazy loading và eager loading

ORM thường cung cấp các chiến lược nạp quan hệ. Hai khái niệm phổ biến là lazy loading và eager loading.

### 3.1. Lazy loading

Lazy loading trì hoãn việc tải quan hệ cho đến khi ứng dụng thực sự truy cập quan hệ đó.

Ví dụ với JPA:

```java
@Entity
class Customer {
    @Id
    private Long id;

    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<Order> orders;
}
```

Khi chạy:

```java
Customer customer = entityManager.find(Customer.class, 42L);
```

ORM có thể chỉ lấy hàng trong bảng customers. Collection orders chưa được tải. Khi gọi:

```java
customer.getOrders().size();
```

ORM có thể phát thêm SQL để lấy các đơn hàng của customer đó.

Ưu điểm của lazy loading:

- Không phải tải mọi quan hệ khi ứng dụng không dùng đến.
- Giảm lượng dữ liệu đọc ở những luồng chỉ cần entity gốc.
- Hạn chế tạo object graph lớn không cần thiết.
- Cho phép ứng dụng truy cập quan hệ theo nhu cầu.

Rủi ro:

- Một lần truy cập thuộc tính có thể phát SQL ẩn.
- Vòng lặp qua nhiều entity có thể tạo nhiều truy vấn.
- Truy cập lazy ngoài persistence context đang hoạt động có thể gây lỗi, tùy ORM và cấu hình.
- Serialize entity hoặc gọi getter trong template có thể kích hoạt truy vấn ngoài dự kiến.

Lazy loading là một chiến lược trì hoãn, không phải cam kết rằng dữ liệu sẽ không được tải.

### 3.2. Eager loading

Eager loading yêu cầu quan hệ được nạp sớm theo hợp đồng mapping hoặc kế hoạch truy vấn.

Trong JPA:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

EAGER nói rằng quan hệ cần được nạp khi entity được tải theo ngữ nghĩa JPA. Nhưng điều đó **không bảo đảm ORM sẽ dùng một câu SQL JOIN duy nhất**. Tùy query, provider và kế hoạch, ORM có thể dùng join hoặc phát thêm câu SELECT.

Đặt EAGER cho nhiều quan hệ có thể khiến các truy vấn đơn giản cũng kéo theo lượng dữ liệu lớn. Nó có thể làm tăng số hàng được đọc, số object được tạo và nguy cơ nhân bản hàng do join nhiều quan hệ.

Do đó, không nên hiểu:

- LAZY = luôn chỉ một câu SQL khi chưa truy cập.
- EAGER = luôn một câu SQL có JOIN.

Fetch mode mô tả yêu cầu nạp dữ liệu ở cấp ORM; cách thực thi vật lý phụ thuộc provider và truy vấn cụ thể.

### 3.3. Chọn chiến lược theo trường hợp sử dụng

Một entity có thể được dùng trong nhiều luồng nghiệp vụ:

- Màn hình danh sách chỉ cần tên khách hàng.
- Màn hình chi tiết cần khách hàng và các đơn hàng gần đây.
- Báo cáo cần tổng tiền theo khách hàng.
- API xuất dữ liệu cần một số trường từ khách hàng và đơn hàng.

Một chiến lược fetch cố định cho mọi luồng thường không phù hợp. Nên xác định dữ liệu cần cho từng use case, sau đó dùng query hoặc fetch plan thích hợp.

## 4. Bài toán N+1 là gì?

Bài toán N+1 (*N+1 query problem*) xảy ra khi ứng dụng chạy một truy vấn để lấy N entity gốc, sau đó phát thêm một truy vấn cho mỗi entity khi truy cập một quan hệ lazy.

Ví dụ, lấy danh sách 100 khách hàng:

```java
List<Customer> customers = entityManager.createQuery(
    "select c from Customer c",
    Customer.class
).getResultList();

for (Customer customer : customers) {
    System.out.println(customer.getOrders().size());
}
```

Một cách thực thi có thể là:

1. Một SQL lấy 100 khách hàng.
2. Mỗi lần gọi `getOrders()`, ORM gửi một SQL lấy đơn hàng của khách hàng đó.

Tổng cộng:

```text
1 truy vấn lấy Customer
+
N truy vấn lấy Orders cho từng Customer
=
N + 1 truy vấn
```

Với N = 100, có thể có 101 câu SQL. Với N = 1.000, số câu có thể lên tới 1.001.

### 4.1. Minh họa SQL

Truy vấn đầu:

```sql
SELECT c.id, c.name
FROM customers AS c;
```

Sau đó ORM phát lặp lại:

```sql
SELECT o.id, o.customer_id, o.created_at
FROM orders AS o
WHERE o.customer_id = ?;
```

Câu SQL thứ hai có thể được gửi một lần cho mỗi customer. Giá trị tham số thay đổi nhưng hình dạng truy vấn giống nhau.

### 4.2. Vì sao N+1 nguy hiểm?

Một truy vấn riêng lẻ có thể chạy rất nhanh, nhưng hàng trăm lần round trip tới DBMS tạo ra độ trễ tổng lớn.

Chi phí có thể gồm:

- Độ trễ mạng và giao tiếp giữa ứng dụng với DBMS.
- Chi phí parse, bind và thực thi câu SQL.
- Chi phí lấy connection và đồng bộ.
- Chi phí ánh xạ hàng thành entity.
- Chi phí quản lý persistence context và cache.
- Tải tăng trên database khi nhiều request cùng chạy.

Nếu mỗi lần round trip mất vài mili giây, hàng trăm truy vấn nối tiếp có thể làm request chậm rõ rệt dù tổng số hàng không lớn.

N+1 đặc biệt dễ xuất hiện ở API trả danh sách entity, trang quản trị, báo cáo và serializer duyệt quan hệ.

### 4.3. N+1 có thể lồng nhiều tầng

Ví dụ lấy khách hàng, đơn hàng và từng mặt hàng:

```java
for (Customer customer : customers) {
    for (Order order : customer.getOrders()) {
        for (OrderItem item : order.getItems()) {
            System.out.println(item.getProduct().getName());
        }
    }
}
```

Nếu mỗi tầng đều lazy và chưa được tải, số truy vấn có thể tăng theo số khách hàng, số đơn hàng và số mặt hàng. Không còn đơn giản chỉ là N+1 ở một quan hệ.

Cần đo toàn bộ luồng sử dụng object graph, bởi chỉ tối ưu quan hệ Customer → Order có thể vẫn để lại N+1 ở Order → Items hoặc Item → Product.

## 5. Ý định đối tượng khác với số SQL thực thi

Một biểu thức đối tượng thường mô tả *cần những dữ liệu nào*. ORM phải dịch ý định đó thành cách truy cập quan hệ.

Ví dụ:

```java
List<Customer> customers = customerRepository.findAll();

customers.forEach(customer ->
    customer.getOrders().forEach(this::renderOrder)
);
```

Ở cấp đối tượng, chương trình duyệt danh sách khách hàng và các đơn hàng. Nhưng SQL thực tế có thể là:

```text
SELECT customers ...
SELECT orders WHERE customer_id = ?
SELECT orders WHERE customer_id = ?
SELECT orders WHERE customer_id = ?
...
```

Một cách viết khác có thể yêu cầu tải trước quan hệ:

```java
List<Customer> customers = entityManager.createQuery(
    "select distinct c from Customer c left join fetch c.orders",
    Customer.class
).getResultList();
```

SQL có thể chuyển thành một JOIN:

```sql
SELECT c.id, c.name, o.id, o.customer_id, o.created_at
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id;
```

Số round trip có thể giảm từ N+1 xuống một câu. Nhưng câu JOIN có thể trả về nhiều hàng cho cùng một customer. ORM phải gom các hàng đó thành object graph.

Vì vậy, không thể đánh giá chỉ bằng số câu SQL. Cần xem cả:

- Số round trip.
- Tổng số hàng DBMS trả về.
- Dữ liệu bị lặp giữa các hàng JOIN.
- Số entity và collection được khởi tạo.
- Bộ nhớ và thời gian ánh xạ.
- Độ phức tạp của execution plan.

Một truy vấn JOIN quá rộng có thể giảm round trip nhưng trả về lượng dữ liệu khổng lồ. Mục tiêu là một fetch plan phù hợp, không phải ép mọi quan hệ vào một SQL.

## 6. Các cách xử lý N+1

Không có một giải pháp phù hợp cho mọi trường hợp. Hãy chọn theo hình dạng dữ liệu, nhu cầu màn hình và giới hạn của ORM.

### 6.1. Fetch join

Với JPA/JPQL, có thể dùng JOIN FETCH để tải quan hệ cùng entity gốc:

```java
List<Customer> customers = entityManager.createQuery(
    "select distinct c " +
    "from Customer c " +
    "left join fetch c.orders",
    Customer.class
).getResultList();
```

`left join fetch` yêu cầu tải quan hệ orders cùng Customer trong truy vấn. LEFT JOIN vẫn giữ customer chưa có order; INNER JOIN sẽ loại customer không có hàng liên quan.

Ưu điểm:

- Có thể giảm N+1 xuống một truy vấn.
- Mối quan hệ cần tải được thể hiện rõ trong query.
- Phù hợp với use case cần cả entity gốc và quan hệ.

Hạn chế:

- JOIN collection làm nhân số hàng SQL theo số phần tử collection.
- Nhiều collection có thể tạo tích nhân hàng lớn.
- Phân trang trên collection fetch join có thể không hoạt động như mong đợi.
- Một số ORM có giới hạn khi fetch nhiều collection dạng bag.

Từ khóa DISTINCT trong JPQL có thể yêu cầu loại entity gốc trùng trong kết quả đối tượng theo ngữ nghĩa JPQL/provider. Nó không có nghĩa dữ liệu lặp ở mức SQL biến mất miễn phí; DBMS vẫn có thể phải xử lý các hàng JOIN lặp.

### 6.2. Entity graph

JPA cung cấp EntityGraph để mô tả các thuộc tính cần được nạp cho một thao tác truy vấn hoặc tìm entity.

Ví dụ:

```java
EntityGraph<Customer> graph =
    entityManager.createEntityGraph(Customer.class);

graph.addAttributeNodes("orders");

List<Customer> customers = entityManager.createQuery(
    "select c from Customer c",
    Customer.class
)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
```

Entity graph mô tả fetch plan ở cấp thuộc tính. Provider quyết định cách triển khai, có thể dùng JOIN hoặc các truy vấn bổ sung. Vì vậy vẫn cần đo SQL thực tế và không mặc định entity graph luôn tạo một truy vấn.

Entity graph hữu ích khi muốn tách yêu cầu dữ liệu của một use case khỏi mapping mặc định của entity.

### 6.3. Batch fetching

Batch fetching gom việc tải nhiều quan hệ lazy vào một truy vấn thay vì gửi một truy vấn cho từng entity.

Ví dụ khái quát, thay vì:

```sql
SELECT * FROM orders WHERE customer_id = 1;
SELECT * FROM orders WHERE customer_id = 2;
SELECT * FROM orders WHERE customer_id = 3;
```

ORM có thể phát một truy vấn dùng danh sách khóa:

```sql
SELECT *
FROM orders
WHERE customer_id IN (1, 2, 3);
```

Với Hibernate, có thể cấu hình batch size bằng `@BatchSize` hoặc `hibernate.default_batch_fetch_size` tùy phạm vi cấu hình.

Batch fetching giảm số round trip nhưng vẫn cho phép tải quan hệ theo nhu cầu. Nếu N entity được chia thành các batch kích thước B, số truy vấn tải quan hệ có thể giảm gần về `ceil(N / B)`, ngoài truy vấn lấy entity gốc. Đây là mô hình ước lượng; provider còn phụ thuộc cache, tập khóa cần tải và giới hạn tham số của DBMS.

Batch fetching là tính năng phụ thuộc ORM, không phải cú pháp chuẩn chung của JPA.

### 6.4. Subselect fetching

Một số ORM, ví dụ Hibernate, hỗ trợ tải collection của một nhóm entity bằng truy vấn con dựa trên truy vấn đã lấy các entity gốc.

Ý tưởng là thay vì chạy một câu cho từng customer, ORM có thể lấy collection cho nhóm customer bằng một câu truy vấn chung.

Đây là chiến lược phụ thuộc provider. Cần kiểm tra cách nó hoạt động với phân trang, bộ lọc, persistence context và số entity hiện có.

### 6.5. DTO projection

Nếu màn hình chỉ cần một số trường, không nhất thiết phải tải đầy đủ entity và toàn bộ quan hệ. Có thể truy vấn thẳng DTO:

```java
public record CustomerOrderSummary(
    Long customerId,
    String customerName,
    Long orderCount
) {}
```

JPQL constructor projection:

```java
List<CustomerOrderSummary> summaries =
    entityManager.createQuery(
        "select new com.example.CustomerOrderSummary(" +
        "c.id, c.name, count(o)) " +
        "from Customer c " +
        "left join c.orders o " +
        "group by c.id, c.name",
        CustomerOrderSummary.class
    ).getResultList();
```

DTO projection chỉ lấy dữ liệu cần cho use case, giảm việc khởi tạo entity và nguy cơ lazy loading ngoài ý muốn.

Đổi lại, DTO không phải entity được quản lý trong persistence context. Nếu cần cập nhật aggregate hoặc áp dụng hành vi miền trên entity, projection có thể không phù hợp.

### 6.6. Aggregate trước, rồi JOIN

Nếu cần số lượng đơn hàng mỗi khách hàng, có thể dùng aggregate thay vì tải collection rồi gọi `size()`:

```sql
SELECT
    c.id,
    c.name,
    COUNT(o.id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
GROUP BY c.id, c.name;
```

Cách này để DBMS tính tổng hợp và trả về kết quả phẳng. Nó thường phù hợp cho danh sách, báo cáo và màn hình chỉ hiển thị số lượng.

Cần nhớ COUNT trên khóa chính của bảng con để tránh đếm hàng NULL được tạo bởi LEFT JOIN. Nếu kết hợp thêm các quan hệ một-nhiều khác, phép nhân hàng có thể làm tổng bị đếm sai; hãy aggregate từng quan hệ hoặc dùng truy vấn con/CTE thích hợp.

## 7. Phân trang và fetch collection

Phân trang là một tình huống N+1 thường gặp nhưng cũng dễ tạo lỗi khi dùng fetch join.

Giả sử muốn lấy 20 customer và toàn bộ orders của họ. Nếu JOIN customers với orders trước rồi áp dụng LIMIT 20 trên hàng SQL, 20 hàng có thể chỉ thuộc về vài customer vì một customer có nhiều orders.

Ví dụ:

```text
Customer 1 -> 8 orders
Customer 2 -> 7 orders
Customer 3 -> 9 orders
...
```

Giới hạn 20 hàng JOIN không tương đương với 20 customer.

Một số ORM cảnh báo hoặc phải áp dụng phân trang trong bộ nhớ khi kết hợp pagination với collection fetch join. Điều này có thể gây đọc quá nhiều dữ liệu và giảm hiệu năng.

### 7.1. Chiến lược hai bước

Một cách phổ biến:

**Bước 1: lấy trang ID của entity gốc**

```sql
SELECT c.id
FROM customers AS c
ORDER BY c.created_at DESC, c.id DESC
OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY;
```

**Bước 2: lấy entity cùng collection cho các ID đó**

```sql
SELECT c.*, o.*
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
WHERE c.id IN ( ... danh sách ID ... );
```

Sau đó sắp xếp lại kết quả theo thứ tự ID ở bước một nếu cần, vì IN không bảo đảm thứ tự kết quả.

Cách hai bước bảo đảm phân trang áp dụng lên entity gốc. Tuy nhiên, cần xử lý danh sách ID rỗng, giới hạn số tham số của DBMS, transaction consistency và việc bảo toàn thứ tự.

### 7.2. Entity graph và phân trang

Entity graph có thể hữu ích khi phân trang, nhưng provider vẫn quyết định cách nạp quan hệ. Hãy kiểm tra SQL thực tế, số hàng, số câu truy vấn và cảnh báo của ORM. Không giả định dùng EntityGraph là tự động tránh N+1 hoặc luôn an toàn cho collection pagination.

## 8. Những nguyên nhân N+1 ngoài vòng lặp rõ ràng

N+1 không chỉ đến từ một vòng for dễ nhận thấy.

### 8.1. Serializer và JSON API

Ví dụ controller trả về entity:

```java
@GetMapping("/customers")
public List<Customer> customers() {
    return customerRepository.findAll();
}
```

Serializer có thể gọi getter của từng quan hệ để tạo JSON. Khi đó, việc serialize kích hoạt lazy loading và tạo N+1 dù code controller không có vòng lặp.

Nó còn có thể gây:

- Tải object graph sâu hơn dự kiến.
- Vòng tham chiếu giữa Customer và Order.
- Lỗi lazy initialization nếu persistence context đã đóng.
- API response quá lớn hoặc thay đổi theo quan hệ mới được thêm.

Nên định nghĩa DTO hoặc response model rõ ràng cho API, và nạp đúng dữ liệu cần thiết trong transaction/service.

### 8.2. Template và view

Template engine có thể gọi getter khi render danh sách. Một trang hiển thị 50 đơn hàng và tên khách hàng có thể phát thêm 50 truy vấn nếu quan hệ Customer chưa được nạp.

Cần kiểm tra cả tầng trình bày và dữ liệu mà nó truy cập, không chỉ repository method.

### 8.3. Mapper và logging

Object mapper chuyển entity thành DTO có thể truy cập quan hệ lazy. Logging bằng `toString()`, debugger hoặc công cụ quan sát cũng có thể gọi getter tùy cách triển khai.

Không nên viết `toString()` của entity để duyệt toàn bộ collection hoặc quan hệ hai chiều. Điều này vừa có nguy cơ đệ quy, vừa có thể kích hoạt truy vấn không mong muốn.

## 9. Transaction, persistence context và lazy loading

Persistence context là vùng quản lý entity của ORM. Trong JPA, EntityManager gắn với persistence context; trong Hibernate, Session đóng vai trò tương tự.

Lazy proxy hoặc collection thường cần persistence context còn hoạt động để tải dữ liệu khi được truy cập. Nếu truy cập sau khi context đã đóng, ứng dụng có thể gặp lỗi lazy initialization.

Ví dụ:

```java
Customer customer;

try (EntityManager em = emf.createEntityManager()) {
    customer = em.find(Customer.class, 42L);
}

// Persistence context đã đóng
customer.getOrders().size();
```

Đoạn mã có thể lỗi nếu orders chưa được khởi tạo trước khi EntityManager đóng.

Không nên giải quyết mặc định bằng cách mở persistence context xuyên suốt mọi tầng hoặc giữ transaction quá lâu. Cách tốt hơn là xác định dữ liệu cần thiết trong use case, tải chúng trong phạm vi phù hợp và chuyển thành DTO trước khi rời tầng truy cập dữ liệu.

Cũng cần tránh truy cập dữ liệu lazy trong vòng lặp sau khi transaction kết thúc, hoặc dùng Open Session in View mà không hiểu các truy vấn phát sinh trong lúc render response.

## 10. Đo và phát hiện N+1

Không thể xác nhận N+1 chỉ bằng cách đọc repository method. Cần quan sát SQL thực tế.

### 10.1. SQL logging

Có thể bật logging SQL của ORM trong môi trường phát triển hoặc kiểm thử. Ví dụ với Hibernate, cấu hình logging SQL và bind parameter giúp thấy:

- Câu SELECT lấy entity gốc.
- Các SELECT lặp theo từng khóa ngoại.
- Số lần một mẫu SQL được gọi.
- Giá trị tham số thay đổi theo từng entity.

Không nên bật log bind parameter chứa dữ liệu nhạy cảm ở môi trường production nếu chưa có cơ chế bảo vệ phù hợp.

### 10.2. Thống kê của ORM

Hibernate có thể cung cấp Statistics để đếm số lần prepare statement, entity load, collection fetch và query execution. Các chỉ số này giúp phát hiện số truy vấn tăng theo số entity.

Có thể so sánh khi N tăng:

| Số customer | Cách lazy gây N+1 | Một fetch query |
|---:|---:|---:|
| 1 | 2 truy vấn | Có thể 1 truy vấn |
| 10 | 11 truy vấn | Có thể 1 truy vấn |
| 100 | 101 truy vấn | Có thể 1 truy vấn |

Bảng chỉ minh họa trường hợp một quan hệ collection được tải bằng một câu cho mỗi customer. Cache, batch fetching, quan hệ khác và provider có thể làm số liệu thực tế khác.

### 10.3. Kiểm tra execution plan

Sau khi xác định số SQL, hãy xem kế hoạch thực thi của các câu truy vấn tốn thời gian:

- Có index trên khóa ngoại không?
- DBMS có dùng index scan/seek phù hợp không?
- Có full table scan không cần thiết không?
- Số hàng ước lượng và thực tế có chênh lệch lớn không?
- JOIN có tạo lượng hàng trung gian quá lớn không?
- Sort, hash hoặc temporary spill có tốn tài nguyên không?

Giảm số câu SQL không đồng nghĩa tự động giảm tổng chi phí. Một JOIN khổng lồ có thể tốn hơn nhiều truy vấn nhỏ nếu lượng dữ liệu nhân lên quá lớn. Cần đo round trip, số hàng, bộ nhớ và thời gian.

## 11. Kiểm thử để ngăn N+1 quay lại

Một tối ưu chỉ được giữ vững nếu có kiểm thử phù hợp. Các bài kiểm thử nghiệp vụ thông thường có thể không phát hiện N+1 vì dữ liệu test chỉ có một hoặc hai entity.

### 11.1. Kiểm thử với số lượng đủ lớn

Tạo nhiều entity gốc, mỗi entity có một số quan hệ. Ví dụ:

- 30 khách hàng.
- Mỗi khách hàng có 3 đơn hàng.
- Mỗi đơn hàng có 2 mặt hàng.

Sau đó gọi đúng service hoặc API cần kiểm tra và đo số truy vấn.

Nếu số truy vấn tăng tuyến tính theo số customer hoặc order, có thể đang tồn tại N+1 ở một tầng quan hệ.

### 11.2. Đặt ngưỡng query count

Có thể dùng Hibernate Statistics, datasource proxy hoặc công cụ đếm SQL trong test để đặt ngưỡng:

```text
Given: 30 customers with orders
When: load customer summary
Then: query count stays within expected bound
```

Không nên kiểm tra một con số quá cứng nếu provider hoặc phiên bản có thể thay đổi kế hoạch hợp lệ. Hãy đặt ngưỡng gắn với yêu cầu hiệu năng và cấu trúc use case, đồng thời kiểm tra số lượng truy vấn tăng thế nào khi dữ liệu lớn hơn.

### 11.3. Test phải kích hoạt việc truy cập quan hệ

Nếu test chỉ gọi repository và không truy cập collection, lazy loading chưa xảy ra và N+1 có thể bị bỏ sót.

Hãy thực hiện đúng thao tác mà ứng dụng thực hiện: map DTO, render response hoặc tính toán từ quan hệ. Sau đó flush/clear khi cần để tránh cache persistence context làm che số truy vấn.

### 11.4. Kiểm tra kết quả, không chỉ số truy vấn

Một fetch join hoặc DTO projection có thể giảm query count nhưng vô tình:

- Bỏ customer không có order do dùng INNER JOIN.
- Làm trùng customer trong kết quả.
- Đếm sai do join nhiều collection.
- Làm mất thứ tự phân trang.
- Không tải đủ trường mà response cần.

Kiểm thử phải xác minh cả kết quả nghiệp vụ, tính đầy đủ của dữ liệu và giới hạn số truy vấn.

## 12. Cách chọn fetch plan theo use case

| Use case | Cách tiếp cận thường phù hợp | Điểm cần kiểm tra |
|---|---|---|
| Danh sách chỉ hiển thị thuộc tính entity gốc | Query entity hoặc DTO đơn giản | Không vô tình serialize quan hệ lazy |
| Danh sách có số lượng hoặc tổng hợp quan hệ | Aggregate query hoặc DTO projection | JOIN có nhân bản hàng và đếm sai không |
| Chi tiết một entity cùng một collection nhỏ | Fetch join hoặc entity graph | Số hàng JOIN và duplicate root |
| Danh sách nhiều entity cùng collection | Batch fetching hoặc hai bước lấy ID rồi fetch | Phân trang, giới hạn tham số, query count |
| Báo cáo đọc nhiều bảng, chỉ cần một số cột | DTO/projection hoặc SQL chuyên biệt | Execution plan và lượng dữ liệu truyền |
| Luồng cập nhật aggregate | Load entity và quan hệ cần cho nghiệp vụ | Transaction, consistency và dirty checking |

Đây là hướng dẫn lựa chọn, không phải quy tắc cố định. Hãy dựa vào kích thước dữ liệu, độ sâu quan hệ, tính năng ORM và số liệu thực tế.

## 13. Những hiểu lầm thường gặp

**“Một repository method luôn tạo một SQL.”** Không đúng. Một lần gọi có thể phát nhiều SQL do eager fetch, lazy access, cascade, flush hoặc các thao tác ORM khác.

**“Lazy là chậm, eager là nhanh.”** Không đúng. Lazy giảm tải dữ liệu không cần; eager có thể tạo JOIN lớn hoặc nhiều truy vấn bổ sung. Tốc độ phụ thuộc use case và fetch plan.

**“EAGER luôn dùng JOIN.”** Không đúng. EAGER là yêu cầu nạp quan hệ; provider có thể phát SELECT riêng.

**“Chỉ cần fetch join mọi quan hệ để hết N+1.”** Không đúng. Nhiều collection có thể nhân số hàng, gây tốn bộ nhớ hoặc xung đột với pagination.

**“Dùng DISTINCT sẽ xóa mọi chi phí nhân hàng.”** Không đúng. DISTINCT có ngữ nghĩa ở cấp truy vấn/ORM, nhưng DBMS vẫn có thể phải xử lý các hàng JOIN trùng.

**“N+1 chỉ xảy ra trong vòng lặp.”** Không đúng. Serializer, mapper, template, debugger và logging đều có thể truy cập getter lazy.

**“Mở session lâu hơn luôn giải quyết lazy loading.”** Không đúng. Nó có thể che lỗi phạm vi persistence context nhưng làm phát sinh truy vấn ngoài dự kiến và kéo dài tài nguyên.

**“Giảm số query luôn làm ứng dụng nhanh hơn.”** Không đúng. Cần cân bằng round trip, số hàng, lượng dữ liệu, bộ nhớ, CPU và execution plan.

## 14. Quy trình xử lý N+1 trong một ứng dụng

Khi phát hiện một endpoint hoặc service chậm, có thể đi theo quy trình:

1. **Tái hiện với dữ liệu đủ lớn**: dùng nhiều entity gốc và nhiều quan hệ con.
2. **Thu SQL thực tế**: bật logging hoặc thống kê ORM trong môi trường phù hợp.
3. **Nhóm các câu SQL giống nhau**: tìm mẫu truy vấn lặp với tham số khóa ngoại thay đổi.
4. **Lần ngược về nơi truy cập object graph**: getter, mapper, serializer, template hoặc vòng lặp.
5. **Xác định dữ liệu use case thật sự cần**: entity đầy đủ, collection, aggregate hay một DTO.
6. **Chọn fetch plan**: fetch join, entity graph, batch, subselect hoặc projection.
7. **Kiểm tra pagination và quan hệ nhiều collection**: tránh tích nhân hàng và phân trang sai.
8. **Đo lại**: query count, số hàng, thời gian, bộ nhớ và execution plan.
9. **Viết regression test**: bảo đảm cả kết quả nghiệp vụ và số truy vấn nằm trong giới hạn chấp nhận được.

## Kết luận

Truy vấn đối tượng cho phép lập trình viên diễn đạt ý định bằng entity và quan hệ trong object graph. ORM chuyển ý định đó thành SQL, quản lý việc tải dữ liệu và ánh xạ kết quả trở lại đối tượng. Một thao tác điều hướng tưởng như đọc thuộc tính có thể phát sinh truy vấn tới cơ sở dữ liệu.

Bài toán N+1 xuất hiện khi một truy vấn lấy entity gốc được theo sau bởi nhiều truy vấn tải quan hệ, thường do lazy loading trong vòng lặp hoặc trong serializer. Có thể xử lý bằng fetch join, entity graph, batch fetching, subselect hoặc DTO projection, nhưng mỗi cách có giới hạn về số hàng, pagination, bộ nhớ và tính năng provider.

Khi tối ưu, hãy bắt đầu từ dữ liệu use case thực sự cần, quan sát SQL được phát ra và đo cả số round trip lẫn lượng dữ liệu. Kiểm thử với nhiều entity và truy cập đúng object graph của ứng dụng giúp phát hiện N+1 trước khi nó quay lại. Mục tiêu là giữ mã đối tượng dễ diễn đạt trong khi kiểm soát được cách ORM thực thi SQL.
