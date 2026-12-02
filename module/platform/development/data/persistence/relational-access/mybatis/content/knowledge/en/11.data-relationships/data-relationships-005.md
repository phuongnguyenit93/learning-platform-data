# Xử lý bảng con không có dữ liệu trong LEFT JOIN

Một khách hàng có thể chưa tạo hồ sơ bổ sung và chưa có đơn hàng. Khi đọc khách hàng bằng `LEFT JOIN`, ứng dụng thường vẫn cần giữ khách hàng trong kết quả, đồng thời biểu diễn quan hệ thiếu bằng `null` hoặc collection rỗng.

Trong chương **Quan hệ dữ liệu** của MYBATIS, xử lý đúng tình huống này cần phối hợp hai lớp: SQL phải giữ đúng bản ghi cha, còn resultMap phải nhận diện đúng sự tồn tại của bản ghi con. MyBatis hỗ trợ chuyển dữ liệu JDBC về đối tượng Java, nhưng không tự sửa một điều kiện `WHERE` đã loại cha hoặc suy ra ý nghĩa của mọi giá trị mặc định trong SQL.

Bài học dùng ví dụ khách hàng có hồ sơ tùy chọn và danh sách đơn đang mở. SQL phù hợp PostgreSQL. Các mapping sử dụng nested result từ cùng bộ kết quả join, không gọi truy vấn phụ cho từng quan hệ.

## 1. LEFT JOIN trả gì khi không có hàng con?

Xét:

```sql
SELECT c.customer_id, p.profile_id
FROM customer c
LEFT JOIN customer_profile p ON p.customer_id = c.customer_id;
```

Nếu khách hàng tồn tại nhưng không có hồ sơ khớp điều kiện `ON`, kết quả vẫn có một hàng cho khách hàng, với `p.profile_id = NULL`.

```text
customer_id | profile_id
------------+-----------
1           | 201
2           | NULL
```

Điều này khác với:

- Không có khách hàng trong bảng cha.
- Khách hàng bị điều kiện lọc loại khỏi truy vấn.
- Có hồ sơ thật nhưng một trường mô tả của hồ sơ là NULL.

LEFT JOIN bảo toàn hàng phía trái trong quá trình join. Các điều kiện lọc sau đó vẫn có thể làm hàng đó biến mất.

## 2. Mô hình kết quả nên biểu diễn sự thiếu dữ liệu thế nào?

| Tình huống | Biểu diễn mong muốn |
|---|---|
| Không có khách hàng theo ID | Không có đối tượng khách hàng kết quả |
| Có khách hàng nhưng không có hồ sơ | `customer.profile == null` |
| Có hồ sơ nhưng bio chưa được nhập | Có đối tượng profile với ID thật, bio có thể NULL hoặc theo biểu thức hiển thị |
| Có khách hàng nhưng không có đơn đang mở | `customer.openOrders` là danh sách rỗng |
| Có nhiều đơn đang mở | Collection có các phần tử mang định danh riêng |

Không dùng một đối tượng con có `id == null` như cách mặc định để biểu diễn “không có quan hệ”. Tầng gọi có thể phân biệt một đối tượng thiếu trường với một quan hệ không tồn tại, nên hợp đồng cần rõ ràng.

Với collection, danh sách rỗng khác danh sách chứa một phần tử có tất cả trường NULL.

## 3. Schema và các trường hợp dữ liệu

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE customer_profile (
    profile_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL UNIQUE,
    bio VARCHAR(300),
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
);

CREATE TABLE purchase_order (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(40) NOT NULL,
    status VARCHAR(20) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
);

CREATE INDEX idx_purchase_order_customer_status
    ON purchase_order(customer_id, status);

INSERT INTO customer (customer_id, customer_name)
VALUES
    (1, 'Nguyễn An'),
    (2, 'Trần Bình'),
    (3, 'Lê Chi'),
    (4, 'Phạm Dũng');

INSERT INTO customer_profile (profile_id, customer_id, bio)
VALUES
    (201, 1, 'Khách hàng cá nhân'),
    (203, 3, NULL);

INSERT INTO purchase_order (order_id, customer_id, order_code, status)
VALUES
    (101, 1, 'ORD-101', 'OPEN'),
    (102, 1, 'ORD-102', 'OPEN'),
    (103, 1, 'ORD-103', 'CLOSED'),
    (301, 3, 'ORD-301', 'CLOSED'),
    (401, 4, 'ORD-401', 'OPEN');
```

Dữ liệu có bốn trường hợp:

| Khách hàng | Hồ sơ | Đơn đang mở |
|---|---|---|
| `1` | Có hồ sơ `201` | Có hai đơn `101`, `102` |
| `2` | Không có | Không có |
| `3` | Có hồ sơ `203`, bio NULL | Không có đơn mở, nhưng có đơn đã đóng |
| `4` | Không có | Có đơn `401` |

Khách hàng `3` giúp phân biệt “không có bản ghi con trong kết quả đã lọc” với “không có bản ghi con nào trong cơ sở dữ liệu”.

## 4. Đặt điều kiện bảng con ở ON khi cần giữ cha

Truy vấn đúng với yêu cầu “mọi khách hàng, kèm đơn đang mở”:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_code
FROM customer c
LEFT JOIN purchase_order o
    ON o.customer_id = c.customer_id
   AND o.status = 'OPEN';
```

Điều kiện trạng thái xác định những đơn nào khớp quan hệ. Nếu không có đơn mở, khách hàng vẫn xuất hiện với các cột đơn là NULL.

Cách sau có ý nghĩa khác:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.order_code
FROM customer c
LEFT JOIN purchase_order o
    ON o.customer_id = c.customer_id
WHERE o.status = 'OPEN';
```

Với khách hàng không có hàng con, `o.status` là NULL. Biểu thức `NULL = 'OPEN'` không cho kết quả TRUE, nên hàng bị WHERE loại. Khách hàng chỉ có đơn đóng cũng không còn trong kết quả.

### Thêm OR IS NULL chưa chắc giữ đúng mọi cha

Cách sửa sau vẫn không tương đương đưa điều kiện vào ON:

```sql
WHERE o.status = 'OPEN' OR o.order_id IS NULL
```

Khách hàng `2` có thể được giữ vì không có đơn nào. Nhưng khách hàng `3` đã join được với đơn `CLOSED`: `order_id` không NULL, trạng thái không OPEN, nên hàng vẫn bị loại.

Nếu nghiệp vụ cần giữ mọi khách hàng, hãy mô tả điều kiện chọn con trong `ON` theo đúng yêu cầu. Nếu nghiệp vụ chỉ cần khách hàng có đơn mở, việc lọc ở SQL lại là chủ đích hợp lệ; có thể dùng join hoặc `EXISTS` thích hợp.

Điều kiện trên bảng cha, như `WHERE c.customer_id = #{id}`, vẫn có thể đặt ở WHERE mà không làm thay đổi ý nghĩa tùy chọn của con.

## 5. Chọn cột nhận diện sự tồn tại của con

Một hồ sơ thật có `profile_id` không NULL theo khóa chính. Nhưng `bio` được phép NULL. Vì vậy:

```text
profile_id khác NULL → có hàng hồ sơ
bio khác NULL        → chỉ chứng minh có dữ liệu mô tả ở cột đó
```

Không dùng một cột mô tả nullable làm dấu hiệu duy nhất cho sự tồn tại. Hồ sơ `203` của khách hàng `3` sẽ bị hiểu nhầm là không có nếu chỉ xét bio.

Tương tự, `order_id` nhận diện dòng đơn. `order_code` hoặc một chuỗi hiển thị có thể có quy tắc khác; các biểu thức được tính trong SQL càng cần được xét riêng.

Dấu hiệu phải xuất phát từ hàng con thật trong hình dạng truy vấn hiện tại. Không dùng:

```sql
COALESCE(p.profile_id, 0) AS profile_id
```

rồi kiểm tra “khác NULL” để xác định tồn tại, vì hàng không có hồ sơ cũng nhận giá trị `0`.

## 6. Mô hình Java cho association và collection

### CustomerProfileView

```java
package example.customers;

public class CustomerProfileView {
    private Long id;
    private String bio;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getBio() {
        return bio;
    }

    public void setBio(String bio) {
        this.bio = bio;
    }
}
```

### OrderSummary

```java
package example.customers;

public class OrderSummary {
    private Long id;
    private String code;
    private String status;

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

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

### CustomerView

```java
package example.customers;

import java.util.ArrayList;
import java.util.List;

public class CustomerView {
    private Long id;
    private String name;
    private CustomerProfileView profile;
    private List<OrderSummary> openOrders = new ArrayList<>();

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

    public CustomerProfileView getProfile() {
        return profile;
    }

    public void setProfile(CustomerProfileView profile) {
        this.profile = profile;
    }

    public List<OrderSummary> getOpenOrders() {
        return openOrders;
    }

    public void setOpenOrders(List<OrderSummary> openOrders) {
        this.openOrders = openOrders;
    }
}
```

`profile` bắt đầu bằng NULL vì quan hệ tùy chọn. `openOrders` bắt đầu bằng danh sách rỗng vì quan hệ nhiều phần tử.

Không tự tạo `new CustomerProfileView()` trong bean nếu muốn dùng NULL biểu diễn không có hồ sơ. Việc MyBatis bỏ qua tạo con từ một hàng không nhất thiết sẽ xóa một đối tượng mà lớp đã tự khởi tạo sẵn.

Tên `openOrders` cũng làm rõ collection chỉ chứa đơn thỏa bộ lọc, không đại diện toàn bộ lịch sử đơn của khách hàng.

## 7. resultMap với định danh và notNullColumn

Interface:

```java
package example.customers;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerView> findCustomersWithOpenOrders();

    CustomerView findByIdWithOpenOrders(@Param("id") Long id);
}
```

Các cấu hình XML đặt trong namespace `example.customers.CustomerMapper`:

```xml
<resultMap id="profileMap"
           type="example.customers.CustomerProfileView"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="bio" column="bio"/>
</resultMap>

<resultMap id="orderSummaryMap"
           type="example.customers.OrderSummary"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="code" column="code"/>
    <result property="status" column="status"/>
</resultMap>

<resultMap id="customerViewMap"
           type="example.customers.CustomerView"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="name" column="customer_name"/>

    <association property="profile"
                 resultMap="profileMap"
                 columnPrefix="profile_"
                 notNullColumn="id"/>

    <collection property="openOrders"
                resultMap="orderSummaryMap"
                columnPrefix="order_"
                notNullColumn="id"/>
</resultMap>
```

Ý nghĩa tại hai quan hệ:

| Mapping | Cột nhận diện sau prefix | Khi cột NULL |
|---|---|---|
| `profile` | `profile_id` | Không tạo hồ sơ từ hàng join đó |
| `openOrders` | `order_id` | Không thêm một đơn giả từ hàng join đó |

`notNullColumn` được xét cùng `columnPrefix`. Không điền lại prefix vào tên này nếu cấu hình đang thêm prefix rồi, để tránh tên như `profile_profile_id`.

Phần tử `<id>` giúp nhận diện đối tượng trong kết quả lồng nhau khi dữ liệu cha lặp qua nhiều hàng. `notNullColumn` kiểm soát dấu hiệu tồn tại. Hai phần có vai trò khác nhau.

Nếu khai báo nhiều tên phân cách bằng dấu phẩy trong `notNullColumn`, điều kiện là có ít nhất một cột khác NULL, không phải tất cả cột phải khác NULL. Với ví dụ này, một khóa chính của phía con đã là dấu hiệu rõ ràng.

## 8. SQL và alias cung cấp hợp đồng tương ứng

```xml
<sql id="customerWithOpenOrdersQuery">
    SELECT
        c.customer_id AS customer_id,
        c.customer_name AS customer_name,
        p.profile_id AS profile_id,
        COALESCE(p.bio, 'Chưa bổ sung') AS profile_bio,
        o.order_id AS order_id,
        o.order_code AS order_code,
        o.status AS order_status
    FROM customer c
    LEFT JOIN customer_profile p
        ON p.customer_id = c.customer_id
    LEFT JOIN purchase_order o
        ON o.customer_id = c.customer_id
       AND o.status = 'OPEN'
</sql>

<select id="findCustomersWithOpenOrders" resultMap="customerViewMap">
    <include refid="customerWithOpenOrdersQuery"/>
    ORDER BY c.customer_id, o.order_id
</select>

<select id="findByIdWithOpenOrders" resultMap="customerViewMap">
    <include refid="customerWithOpenOrdersQuery"/>
    WHERE c.customer_id = #{id}
    ORDER BY c.customer_id, o.order_id
</select>
```

Toàn bộ resultMap, SQL fragment và statement được đặt trong:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <!-- Các khai báo của ví dụ đặt trong phần tử này. -->
</mapper>
```

### Vì sao COALESCE ở bio không làm xuất hiện hồ sơ giả?

Với khách hàng `2`, biểu thức `profile_bio` vẫn trả `Chưa bổ sung`. Nhưng `profile_id` là NULL, nên điều kiện ở association không cho tạo một hồ sơ từ hàng đó.

Với khách hàng `3`, `profile_id = 203` nên hồ sơ được tạo, còn bio nhận giá trị hiển thị `Chưa bổ sung` từ SQL.

Hai trường hợp có cùng chuỗi hiển thị trong một cột SQL nhưng có ý nghĩa tồn tại khác nhau. Kiểm tra bằng khóa giúp giữ được sự khác biệt đó.

Giá trị hiển thị là một lựa chọn của ví dụ. Một ứng dụng có thể giữ bio NULL trong DTO và xử lý chuỗi thay thế ở giao diện; điều kiện tồn tại vẫn nên dựa vào định danh thích hợp.

## 9. Kết quả mong muốn ở Java

```text
Customer 1
    profile.id = 201
    openOrders = [101, 102]

Customer 2
    profile = null
    openOrders = []

Customer 3
    profile.id = 203
    profile.bio = "Chưa bổ sung"
    openOrders = []

Customer 4
    profile = null
    openOrders = [401]
```

SQL có thể trả nhiều hàng cho khách hàng `1` vì có hai đơn đang mở. ResultMap dùng định danh cha để dựng một khách hàng với collection gồm hai đơn.

Nếu chỉ dùng `resultType` của một bean phẳng, việc có các alias giống thuộc tính không tự mô tả cách gộp một–nhiều này. Cần cấu trúc collection và mapping định danh phù hợp.

## 10. Đọc kết quả mà không dereference quan hệ thiếu

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và mapper được đăng ký:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);
    java.util.List<CustomerView> customers =
        mapper.findCustomersWithOpenOrders();

    for (CustomerView customer : customers) {
        String profileId = customer.getProfile() == null
            ? "không có hồ sơ"
            : customer.getProfile().getId().toString();

        System.out.println(
            customer.getId() + ": " + profileId
            + ", đơn mở=" + customer.getOpenOrders().size()
        );
    }
}
```

Nếu tìm theo ID không tồn tại, đối tượng khách hàng kết quả là NULL trong truy vấn thông thường này. Nếu ID tồn tại nhưng thiếu hồ sơ, khách hàng vẫn có ID và tên, chỉ `profile` là NULL.

Không tạo đối tượng giả chỉ để tránh một lần kiểm tra NULL. Tầng gọi nên hiểu quan hệ nào tùy chọn và collection nào luôn có thể rỗng.

## 11. Đếm bản ghi con sau LEFT JOIN

Một lỗi thường gặp là dùng `COUNT(*)` như số lượng đơn:

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_row_count,
    COUNT(o.order_id) AS open_order_count
FROM customer c
LEFT JOIN purchase_order o
    ON o.customer_id = c.customer_id
   AND o.status = 'OPEN'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Với khách hàng không có đơn mở:

```text
joined_row_count = 1
open_order_count = 0
```

LEFT JOIN vẫn giữ một hàng phía cha, nên `COUNT(*)` đếm hàng đó. `COUNT(o.order_id)` không đếm NULL và phản ánh số đơn khớp trong truy vấn này.

Nếu join thêm nhiều collection độc lập, số hàng có thể bị nhân lên và ngay cả cách đếm cột cũng cần được xem lại. ResultMap có thể gộp đối tượng ở Java, nhưng không tự sửa một phép đếm SQL bị nhân do join.

## 12. Collection rỗng không chứng minh bảng con hoàn toàn không có hàng

Khách hàng `3` có một đơn CLOSED nhưng `openOrders` rỗng. Collection phản ánh đúng những hàng thỏa điều kiện của truy vấn, không phải mọi hàng trong bảng `purchase_order`.

Nếu giao diện cần phân biệt “chưa từng có đơn” với “không có đơn đang mở”, cần một thông tin riêng, chẳng hạn một phép kiểm tra tồn tại trên toàn bộ đơn hoặc một truy vấn báo cáo phù hợp.

Không suy ra trạng thái nghiệp vụ từ dữ liệu đã bị lọc mà không giữ rõ bộ lọc. Đặt tên phương thức và thuộc tính theo tập con đang đọc giúp tránh hiểu nhầm này.

Tương tự, một hồ sơ không khớp điều kiện thêm trong ON có thể không được trả về dù có hàng trong bảng. Cần mô tả “không có hồ sơ phù hợp với truy vấn” nếu đó mới là điều được chứng minh.

## 13. NULL, mặc định Java và các cấu hình liên quan

Các kiểu tham chiếu như `Long` giúp quan sát trạng thái chưa có giá trị. Một primitive `long` có giá trị mặc định `0` không tự chứng minh cơ sở dữ liệu có bản ghi con với ID `0`.

Các cài đặt khác cũng cần được giữ đúng vai trò:

| Cài đặt hoặc cơ chế | Vai trò | Không thay thế được |
|---|---|---|
| `notNullColumn` | Dấu hiệu xét mapping con trong hàng join | Quy tắc đầy đủ dữ liệu nghiệp vụ |
| `callSettersOnNulls` | Cách gán giá trị NULL vào thuộc tính hoặc map | Điều kiện giữ cha trong SQL |
| `returnInstanceForEmptyRow` | Cách xử lý một hàng có toàn giá trị NULL | Dấu hiệu tồn tại cụ thể của một quan hệ |
| `autoMapping` | Có tự tìm các cặp cột–thuộc tính hay không | Mapping quan hệ và điều kiện join |

Không bật một thiết lập toàn cục rồi mặc định mọi trường hợp thiếu con đã có cùng hành vi mong muốn. Với quan hệ tùy chọn, dấu hiệu tồn tại nên được biểu đạt tại chính mapping đó.

## 14. Khi dữ liệu lớn hoặc có phân trang

Một cha có nhiều con tạo nhiều hàng SQL. Nếu giới hạn trực tiếp các hàng join bằng LIMIT, có thể nhận thiếu con hoặc ít cha hơn kích thước trang mong muốn.

Nếu mục tiêu là trang khách hàng, cần lấy tập khách hàng của trang trước rồi join con, hoặc thiết kế một cách tải theo lô phù hợp. Phần ánh xạ thiếu con vẫn phải giữ đúng `null` và collection rỗng ở mỗi phương án.

Một truy vấn đếm tổng số khách hàng cũng cần đếm theo đơn vị cha, không dùng tùy tiện số hàng join. Các điều kiện con trong ON/WHERE phải nhất quán với yêu cầu của trang để kết quả và tổng số không diễn đạt hai tập dữ liệu khác nhau.

## 15. Các lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Khách hàng không có con biến mất | Có điều kiện bảng con trong WHERE đang loại hàng NULL không |
| Thêm OR IS NULL nhưng khách hàng chỉ có con không thỏa lọc vẫn mất | Điều kiện chọn con có cần đặt trong ON không |
| Không có hồ sơ nhưng vẫn nhận đối tượng profile | COALESCE hoặc giá trị khởi tạo Java có làm đối tượng xuất hiện không |
| Có hồ sơ nhưng bio NULL làm profile bị bỏ qua | Cột nhận diện tồn tại có đang dùng trường mô tả nullable không |
| Collection có phần tử ID NULL | `notNullColumn`, alias và mapping định danh con đã đúng chưa |
| Driver báo không thấy cột kiểm tra | Có lặp prefix hoặc dùng nhãn không có trong SELECT không |
| Số lượng con là 1 dù không có con | Có dùng COUNT(*) sau LEFT JOIN không |
| Collection rỗng bị diễn giải thành chưa từng có dữ liệu | Có đang quên bộ lọc ở quan hệ không |
| Trang có ít cha hoặc thiếu phần tử | LIMIT có đang áp trên hàng join thay vì tập cha không |

Khi chẩn đoán, nên xem một hàng SQL thực tế cho từng tình huống: có con, không có con, có con nhưng không khớp bộ lọc và có con với trường mô tả NULL. Chỉ một ca dữ liệu đầy đủ không chứng minh mapping đã xử lý đúng mọi trường hợp.

## 16. Bài tập thực hành

Với schema và mapper của bài:

1. Đọc bốn khách hàng và đối chiếu profile cùng danh sách ID trong `openOrders`.
2. Di chuyển điều kiện `o.status = 'OPEN'` từ ON sang WHERE trong một lượt thực hành riêng; xác định những khách hàng bị loại.
3. Thử cách thêm `OR o.order_id IS NULL` và giải thích vì sao khách hàng chỉ có đơn CLOSED vẫn là một trường hợp khác.
4. Bỏ `notNullColumn` của profile khi giữ COALESCE bio; quan sát nguy cơ nhận một hồ sơ không có ID.
5. Giữ `notNullColumn` dựa trên khóa và xác nhận hồ sơ `203` vẫn được tạo dù bio gốc là NULL.
6. So sánh COUNT(*) và COUNT(o.order_id) cho khách hàng `2`, `3`.
7. Thiết kế thêm thông tin “có bất kỳ đơn nào” mà không diễn giải sai collection chỉ chứa đơn đang mở.

Một kết quả LEFT JOIN đúng cần giữ đúng cha, nhận diện đúng con và biểu diễn đúng sự vắng mặt trong Java. SQL kiểm soát tập hàng cùng bộ lọc; resultMap kiểm soát định danh và cấu trúc đối tượng; tầng gọi sử dụng hợp đồng null hoặc collection rỗng đã được xác định rõ.