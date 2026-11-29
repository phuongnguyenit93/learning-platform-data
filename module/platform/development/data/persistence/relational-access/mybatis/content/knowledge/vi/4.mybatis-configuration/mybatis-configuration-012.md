# Cấu hình cache, tải lười và phạm vi cache cục bộ

## 1. Ba cơ chế cần được nhìn riêng

Một lời gọi Mapper không nhất thiết tạo một lần truy vấn mới xuống cơ sở dữ liệu. MyBatis có thể lấy kết quả từ cache, và một thuộc tính của object trả về có thể chỉ được truy vấn khi ứng dụng truy cập vào nó.

Trong chương **Cấu hình** của module **MYBATIS**, cần phân biệt ba cơ chế:

- **Local cache:** lưu kết quả phục vụ executor/phiên hiện tại, còn gọi là cache cấp một.
- **Cache cấp hai:** chia sẻ kết quả qua các phiên theo namespace hoặc cache được tham chiếu khi có khai báo phù hợp.
- **Tải lười:** trì hoãn việc nạp một quan hệ cho tới khi cần truy cập; cơ chế này có thể phát sinh SQL bổ sung.

MyBatis cho phép ứng dụng Java chủ động viết SQL và ánh xạ kết quả về đối tượng. Cấu hình ba cơ chế trên ảnh hưởng thời điểm SQL chạy, độ mới của dữ liệu, số truy vấn và vòng đời tài nguyên. Vì thế, không thể chọn cấu hình chỉ dựa vào mong muốn “ít SQL hơn”.

## 2. Bảng đối chiếu các thiết lập chính

| Thiết lập hoặc khai báo | Chức năng | Giá trị/đặc điểm thường gặp trong MyBatis 3 hiện đại |
| --- | --- | --- |
| `cacheEnabled` | Cho phép sử dụng cache cấp hai đã cấu hình | Mặc định `true`; không tự tạo cache cho mọi Mapper |
| `localCacheScope` | Phạm vi duy trì local cache | Mặc định `SESSION`; có thể chọn `STATEMENT` |
| `<cache/>` | Khai báo cache cho namespace Mapper | Không tự có chỉ vì bật `cacheEnabled` |
| `<cache-ref/>` | Dùng cache của namespace khác | Tạo phạm vi chia sẻ và vô hiệu hóa liên quan |
| `useCache` của statement | Quyết định statement có dùng cache cấp hai hay không | Select thông thường mặc định `true` |
| `flushCache` của statement | Yêu cầu làm sạch cache theo cơ chế thực thi | Select thông thường mặc định `false`; insert/update/delete mặc định `true` |
| `lazyLoadingEnabled` | Mặc định toàn cục cho tải lười của quan hệ hỗ trợ | Mặc định `false` |
| `aggressiveLazyLoading` | Có nạp mọi thuộc tính lazy khi gọi phương thức trên proxy hay không | Mặc định `false` trong MyBatis 3 hiện đại |
| `lazyLoadTriggerMethods` | Nhóm tên phương thức có thể kích hoạt nạp các thuộc tính lazy | Mặc định gồm `equals`, `clone`, `hashCode`, `toString` |
| `fetchType` trên association/collection | Chọn `lazy` hoặc `eager` cho quan hệ cụ thể | Có thể thay lựa chọn toàn cục cho quan hệ đó |

Với dự án dùng phiên bản cũ, cần kiểm tra giá trị mặc định theo phiên bản đang chạy, đặc biệt các lựa chọn về lazy loading. Cấu hình tường minh các quyết định quan trọng giúp giảm phụ thuộc vào mặc định không được người đọc nhận biết.

## 3. Local cache: một phiên có thể không truy vấn lại

### 3.1. Phạm vi SESSION

Với cấu hình:

```xml
<settings>
  <setting name="localCacheScope" value="SESSION"/>
</settings>
```

Hai lời gọi có cùng thông tin tạo khóa cache trong một phiên có thể dùng lại kết quả:

```java
try (SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    Product first = mapper.findById(1L);
    Product second = mapper.findById(1L);
}
```

Nếu không có thao tác làm sạch cache xen giữa và đường thực thi phù hợp, lần gọi thứ hai có thể không gửi SQL mới xuống JDBC.

Khóa cache không chỉ là tên phương thức. Trong truy vấn thông thường, MyBatis sử dụng các thông tin như statement ID, SQL đã tạo, tham số, giới hạn hàng và định danh môi trường liên quan. Vì vậy, lời gọi cùng phương thức với `id=1` và `id=2` không được xem là cùng một kết quả chỉ vì tên phương thức giống nhau.

Local cache thuộc executor của phiên, không phải một map dùng chung cho mọi `SqlSession` của factory.

### 3.2. Kết quả mutable có thể được dùng lại

Trong phạm vi SESSION, kết quả được dùng lại có thể chứa cùng object Java:

```java
Product first = mapper.findById(1L);
first.setName("Tên chỉ sửa trong bộ nhớ");
Product second = mapper.findById(1L);
```

Ứng dụng không nên giả định `second` luôn là bản dữ liệu vừa được đọc mới từ cơ sở dữ liệu. Sự thay đổi object trong bộ nhớ có thể ảnh hưởng kết quả được quan sát trong cùng phiên.

Thay thuộc tính Java cũng không tự tạo câu UPDATE. MyBatis không tự theo dõi và đồng bộ mọi thay đổi object theo mô hình dirty checking của một số ORM.

Giữ phiên ngắn hạn và không sửa tùy tiện các object kết quả đang được tái sử dụng giúp phạm vi ảnh hưởng dễ kiểm soát hơn.

### 3.3. Những thời điểm làm sạch local cache

Trong luồng MyBatis thông thường, thao tác ghi có cơ chế làm sạch local cache; commit, rollback và đóng phiên cũng xử lý trạng thái cache theo vòng đời tương ứng. Có thể chủ động gọi:

```java
session.clearCache();
```

Lời gọi này xóa local cache của phiên. Nó không có nghĩa mọi cache cấp hai hoặc cache của hệ thống bên ngoài đều bị xóa.

Đối với truy vấn, thuộc tính `flushCache="true"` cũng có thể yêu cầu làm sạch cache theo quy tắc thực thi của statement.

## 4. Phạm vi STATEMENT và giới hạn của nó

```xml
<settings>
  <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

Với STATEMENT, MyBatis không giữ local cache để chia sẻ kết quả qua các lời gọi statement độc lập theo cách SESSION làm. Cơ chế cache vẫn có thể phục vụ nội bộ quá trình xử lý một truy vấn, chẳng hạn phối hợp các truy vấn lồng nhau; không nên diễn giải STATEMENT thành “bên trong engine không còn bất kỳ cấu trúc cache nào”.

### Khi nào cân nhắc STATEMENT?

- Một đơn vị công việc thực sự cần tránh dùng lại local result giữa các truy vấn độc lập.
- Muốn giảm tác động của object mutable được trả lại nhiều lần trong cùng phiên.
- Cần quan sát rõ số truy vấn thực tế trong một bài kiểm tra cấu hình.

Đổi phạm vi này có thể làm tăng số lần truy cập cơ sở dữ liệu. Không dùng nó như cách thay thế cho việc sửa một phiên bị giữ quá lâu hoặc một thiết kế truy vấn chưa rõ ràng.

### STATEMENT không bảo đảm dữ liệu mới nhất

Hai lớp khác vẫn có thể ảnh hưởng dữ liệu đọc:

1. Cache cấp hai nếu statement được phục vụ từ cache đó.
2. Mức isolation hoặc snapshot của giao dịch cơ sở dữ liệu.

Ngay cả khi SQL thực sự được gửi lại, giao dịch có snapshot ổn định vẫn có thể đọc trạng thái theo snapshot ấy. Phạm vi local cache không đổi mức cô lập và không tạo giao dịch mới.

## 5. Cache cấp hai cần khai báo theo namespace

### 5.1. Bật toàn cục và khai báo cache là hai việc

Thiết lập:

```xml
<setting name="cacheEnabled" value="true"/>
```

cho phép MyBatis sử dụng cache cấp hai đã được cấu hình. Để một Mapper có cache, có thể khai báo:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
  <cache/>
  <!-- Các resultMap và statement. -->
</mapper>
```

Ngược lại, `cacheEnabled=false` vô hiệu hóa việc sử dụng cache cấp hai trong cấu hình đó, nhưng không tắt local cache của phiên.

Cùng một factory có thể có Mapper có cache và Mapper không có cache. Không suy ra “cấp hai đã bật cho cả ứng dụng” chỉ vì thấy một setting toàn cục.

### 5.2. Các thuộc tính thường dùng của cache

Ví dụ có lựa chọn tường minh:

```xml
<cache eviction="LRU"
       size="256"
       flushInterval="60000"
       readOnly="false"/>
```

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `eviction="LRU"` | Chọn chiến lược loại bỏ theo mức độ sử dụng gần đây |
| `size="256"` | Giới hạn số entry theo cơ chế cache, không phải 256 byte hoặc 256 hàng SQL |
| `flushInterval="60000"` | Khoảng thời gian làm mới tính bằng mili giây |
| `readOnly="false"` | Chế độ đọc/ghi của cache mặc định có cơ chế sao chép qua tuần tự hóa |

Khai báo `<cache/>` mặc định sử dụng các lựa chọn như LRU, kích thước 1024 entry và chế độ read/write; không tự có một khoảng hết hạn định kỳ khi không khai báo `flushInterval`.

`flushInterval` không nên được hiểu là một scheduler đảm bảo dữ liệu được làm mới chính xác ở từng thời điểm bất kể có truy cập hay không. Cơ chế cache kiểm tra thời gian theo đường hoạt động của nó; đây không phải cam kết về độ trễ cập nhật của toàn hệ thống.

### 5.3. readOnly nói về cache, không nói về giao dịch

Với cache mặc định có `readOnly=false`, các kết quả được lưu cần phù hợp cơ chế tuần tự hóa; các lớp kết quả và đồ thị đối tượng liên quan cần đáp ứng yêu cầu đó.

Với `readOnly=true`, cache có thể trả lại cùng các tham chiếu kết quả. Ứng dụng phải coi dữ liệu trả về là dữ liệu chỉ đọc phù hợp, không sửa object hoặc cấu trúc dùng chung.

Tùy chọn này không cấm Mapper chạy UPDATE và không biến kết nối thành giao dịch read-only. “Read-only” ở đây mô tả cách sử dụng dữ liệu cache.

## 6. Ví dụ cache cấp hai cho dữ liệu sản phẩm

### 6.1. Đối tượng kết quả có thể tuần tự hóa

```java
package com.example.domain;

import java.io.Serializable;

public class Product implements Serializable {
    private static final long serialVersionUID = 1L;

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

Đây là object phẳng gồm các trường có thể tuần tự hóa, thuận tiện cho việc quan sát cache mà chưa trộn quan hệ lazy vào cùng ví dụ.

Mapper:

```java
package com.example.persistence;

import com.example.domain.Product;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    int rename(@Param("id") long id, @Param("name") String name);
}
```

### 6.2. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.ProductMapper">
  <cache eviction="LRU" size="256" readOnly="false"/>

  <resultMap id="productResult" type="com.example.domain.Product">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
  </resultMap>

  <select id="findById" resultMap="productResult" useCache="true">
    SELECT id, name
    FROM product
    WHERE id = #{id}
  </select>

  <update id="rename" flushCache="true">
    UPDATE product
    SET name = #{name}
    WHERE id = #{id}
  </update>
</mapper>
```

Schema và dữ liệu minh họa:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

INSERT INTO product (id, name) VALUES (1, 'Bàn phím');
```

`rename` yêu cầu flush cache và thay đổi dữ liệu trong namespace này. Việc thay đổi cache cấp hai còn được phối hợp với vòng đời giao dịch của MyBatis, không phải cứ gọi phương thức ghi là mọi phiên đang chạy lập tức chuyển sang cùng một trạng thái mới.

### 6.3. Quan sát qua hai phiên liên tiếp

```java
try (SqlSession firstSession = factory.openSession()) {
    Product first = firstSession
        .getMapper(ProductMapper.class)
        .findById(1L);

    if (first == null) {
        throw new IllegalStateException("Thiếu dữ liệu mẫu");
    }
    firstSession.commit();
}

try (SqlSession secondSession = factory.openSession()) {
    Product second = secondSession
        .getMapper(ProductMapper.class)
        .findById(1L);

    System.out.println(second.getName());
}
```

Commit ở phiên đầu tạo một điểm kết thúc rõ ràng để quan sát cache trong ví dụ MyBatis thuần. Với điều kiện phù hợp, phiên thứ hai có thể nhận kết quả từ cache cấp hai mà không gửi lại SQL.

Trong cơ chế MyBatis, trạng thái cache cấp hai có tính phối hợp theo giao dịch: kết quả hoặc yêu cầu xóa cache được xử lý theo các mốc commit/rollback và đóng phiên thích hợp. Không coi một truy vấn còn ở trong phiên ghi chưa hoàn tất là dữ liệu chắc chắn đã được công bố an toàn cho phiên khác.

Trong Spring, để lớp tích hợp thực hiện vòng đời phiên/giao dịch; không sao chép các lời gọi commit thủ công trên `SqlSessionTemplate`.

## 7. useCache, flushCache và clearCache không đồng nghĩa

| Lựa chọn | Tác dụng chính | Điều không được suy ra |
| --- | --- | --- |
| `useCache="false"` trên select | Không dùng cache cấp hai cho truy vấn đó | Local cache tự bị tắt |
| `flushCache="true"` | Yêu cầu làm sạch cache liên quan theo luồng thực thi | Mọi cache của ứng dụng hoặc mọi namespace đều bị xóa |
| `session.clearCache()` | Xóa local cache của phiên | Cache cấp hai bị xóa hoặc giao dịch đổi snapshot |
| `cacheEnabled=false` | Vô hiệu hóa sử dụng cache cấp hai trong cấu hình | Phiên không còn local cache |
| `localCacheScope=STATEMENT` | Không giữ local cache qua các statement độc lập như SESSION | Cache cấp hai tự bị tắt |

Nếu muốn kiểm tra một lần đọc thực sự tới JDBC, cần xem đồng thời local cache, cache cấp hai và log SQL. Chỉ đặt `useCache=false` rồi gọi lại hai lần trong cùng phiên SESSION có thể chưa tạo bằng chứng mong muốn.

Không dùng các cờ cache để giải quyết truy vấn khóa một cách máy móc. Với `SELECT ... FOR UPDATE`, việc lấy một kết quả cache không thay thế được tác dụng khóa hàng ở cơ sở dữ liệu; loại truy vấn này cần cấu hình và vòng đời riêng để bảo đảm SQL được thực thi theo yêu cầu.

## 8. Namespace không tự theo dõi mọi bảng liên quan

Giả sử `ProductMapper` và `AdminProductMapper` cùng truy cập bảng `product`, nhưng mỗi namespace có một cache riêng. Một UPDATE trong `AdminProductMapper` không tự làm MyBatis phân tích mọi câu SELECT của namespace khác để xóa tất cả cache chứa dữ liệu bảng đó.

Một lựa chọn khi thực sự muốn cùng phạm vi cache là:

```xml
<mapper namespace="com.example.persistence.AdminProductMapper">
  <cache-ref namespace="com.example.persistence.ProductMapper"/>
  <!-- Statement của Mapper quản trị. -->
</mapper>
```

Cache-ref khiến các statement liên quan sử dụng cùng cache được tham chiếu, từ đó có chung phạm vi vô hiệu hóa thích hợp. Đây vẫn là quyết định kiến trúc: chia sẻ quá rộng có thể làm cache bị xóa thường xuyên.

Các thay đổi từ ứng dụng khác, thao tác SQL trực tiếp hoặc một service riêng cũng không tự gửi thông báo vô hiệu hóa tới cache MyBatis trong mọi JVM. Cache mặc định trong một ứng dụng không biến thành cache phân tán chỉ vì nhiều instance dùng chung cơ sở dữ liệu.

Chọn cache cho dữ liệu đọc nhiều, có chính sách cập nhật rõ ràng và chấp nhận được độ trễ theo thiết kế. Với dữ liệu cần tính mới chặt chẽ, cần đánh giá riêng thay vì mặc định bật cache cho tất cả Mapper.

## 9. Tải lười là trì hoãn truy vấn quan hệ

Lazy loading thường xuất hiện khi một `association` hoặc `collection` được ánh xạ bằng nested select. MyBatis có thể trả object gốc trước, rồi truy vấn quan hệ khi getter hoặc phương thức kích hoạt được gọi.

Ví dụ một khách hàng có địa chỉ. Truy vấn khách hàng trả `id`, `name`, `address_id`; quan hệ `address` được nạp qua một statement khác.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant M as MyBatis
    participant D as Cơ sở dữ liệu
    A->>M: findCustomerById(10)
    M->>D: SELECT khách hàng và address_id
    D-->>M: Hàng khách hàng
    M-->>A: Customer có khả năng tải lười
    A->>M: customer.getAddress()
    M->>D: SELECT địa chỉ khi chưa được nạp hoặc phục vụ từ cache
    D-->>M: Hàng địa chỉ
    M-->>A: Address
```

Lazy loading không chia một cột bất kỳ của cùng câu SELECT thành tải riêng. Nếu câu SELECT gốc đã chọn cột đó, dữ liệu cột đã được trả về theo truy vấn ấy. Cơ chế cần một ánh xạ quan hệ và một cách nạp bổ sung phù hợp.

## 10. Ví dụ association tải lười

### 10.1. Các lớp JavaBean

```java
package com.example.domain;

public class Address {
    private Long id;
    private String line;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getLine() { return line; }
    public void setLine(String line) { this.line = line; }
}
```

```java
package com.example.domain;

public class Customer {
    private Long id;
    private String name;
    private Address address;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public Address getAddress() { return address; }
    public void setAddress(Address address) { this.address = address; }
}
```

Các lớp của ví dụ không được khai báo final và có cấu trúc JavaBean thuận tiện cho cơ chế proxy tải lười. Môi trường chạy cũng cần đáp ứng yêu cầu thư viện proxy của phiên bản MyBatis đang dùng.

Mapper:

```java
package com.example.persistence;

import com.example.domain.Address;
import com.example.domain.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findCustomerById(@Param("id") long id);
    Address findAddressById(@Param("id") long id);
}
```

### 10.2. Mapper XML không khai báo cache cấp hai

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <resultMap id="addressResult" type="com.example.domain.Address">
    <id property="id" column="id"/>
    <result property="line" column="address_line"/>
  </resultMap>

  <resultMap id="customerResult" type="com.example.domain.Customer">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
    <association property="address"
                 javaType="com.example.domain.Address"
                 column="address_id"
                 select="findAddressById"
                 fetchType="lazy"/>
  </resultMap>

  <select id="findCustomerById" resultMap="customerResult">
    SELECT id, name, address_id
    FROM customer
    WHERE id = #{id}
  </select>

  <select id="findAddressById" resultMap="addressResult">
    SELECT id, address_line
    FROM address
    WHERE id = #{id}
  </select>
</mapper>
```

Schema minh họa:

```sql
CREATE TABLE address (
    id BIGINT PRIMARY KEY,
    address_line VARCHAR(200) NOT NULL
);

CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    address_id BIGINT REFERENCES address(id)
);

INSERT INTO address (id, address_line)
VALUES (100, 'Quận 1, Thành phố Hồ Chí Minh');

INSERT INTO customer (id, name, address_id)
VALUES (10, 'Lan', 100);
```

`column="address_id"` lấy giá trị từ hàng khách hàng để truyền cho nested select. `fetchType="lazy"` chọn tải lười cho quan hệ này kể cả khi thiết lập toàn cục đang là không tải lười.

Không khai báo cache cấp hai cho Mapper ví dụ giúp quan sát thời điểm truy vấn địa chỉ mà chưa trộn vấn đề tuần tự hóa proxy và đồ thị lazy vào cùng bài thực nghiệm.

### 10.3. Quan sát trong phiên còn hoạt động

```java
try (SqlSession session = factory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);
    Customer customer = mapper.findCustomerById(10L);
    if (customer == null) {
        throw new IllegalStateException("Thiếu khách hàng mẫu");
    }

    System.out.println(customer.getName());
    String line = customer.getAddress().getLine();
    System.out.println(line);
}
```

Với `aggressiveLazyLoading=false` và không có thao tác kích hoạt khác xen vào, lấy `name` không phải mục đích nạp quan hệ `address`; truy cập `getAddress()` mới yêu cầu nạp quan hệ đó.

Bài mẫu giữ việc đọc quan hệ trong phạm vi phiên để ranh giới rõ ràng. Nếu để object lazy thoát khỏi phiên, không nên giả định truy vấn phát sinh sau đó vẫn tham gia giao dịch gốc. Một số đường lazy loading của MyBatis có thể tạo thực thi mới khi phiên ban đầu không còn dùng được; đó không phải sự tiếp nối nguyên vẹn của cùng snapshot hoặc giao dịch.

## 11. Cấu hình toàn cục và hành vi kích hoạt lazy

Một nhóm thiết lập tường minh:

```xml
<settings>
  <setting name="cacheEnabled" value="true"/>
  <setting name="localCacheScope" value="SESSION"/>
  <setting name="lazyLoadingEnabled" value="false"/>
  <setting name="aggressiveLazyLoading" value="false"/>
  <setting name="lazyLoadTriggerMethods"
           value="equals,clone,hashCode,toString"/>
</settings>
```

Các setting này đặt trong `mybatis-config.xml` trước các nhóm như `environments` và `mappers`. Đăng ký các tài nguyên ProductMapper và CustomerMapper theo cấu trúc classpath của ứng dụng; khởi tạo factory và dữ liệu mẫu theo môi trường kiểm tra đang dùng.

Trong ví dụ, chỉ quan hệ có `fetchType="lazy"` được chọn riêng để tải lười. Nếu đặt `lazyLoadingEnabled=true`, các quan hệ nested select không chỉ định lựa chọn khác sẽ dùng mặc định toàn cục tương ứng. `fetchType="eager"` cho phép yêu cầu nạp sớm một quan hệ cụ thể.

### aggressiveLazyLoading

Khi bật aggressive lazy loading, việc gọi phương thức trên proxy có thể khiến mọi thuộc tính lazy của object được nạp. Vì vậy, không kiểm chứng được hành vi “chỉ truy vấn địa chỉ khi getter địa chỉ được gọi” nếu đồng thời dùng một chế độ khiến các phương thức khác cũng kích hoạt nạp toàn bộ.

### lazyLoadTriggerMethods

Ngay cả khi aggressive lazy loading tắt, các phương thức trong danh sách trigger vẫn có thể yêu cầu nạp các thuộc tính lazy. Một ví dụ dễ gặp là:

```java
System.out.println(customer);
```

Việc in object có thể gọi `toString`, làm thay đổi thời điểm truy vấn trước khi người kiểm tra gọi `getAddress()`.

Debugger, trình log và bộ tuần tự hóa JSON cũng có thể truy cập phương thức hoặc getter. Khi đếm SQL, cần quan sát cả các công cụ đang tự đọc object, không chỉ các dòng nghiệp vụ mà người viết chú ý.

Thay danh sách trigger không loại bỏ mọi truy cập getter từ serializer và không tự giải quyết N+1. Thiết kế dữ liệu trả ra vẫn phải chỉ rõ những quan hệ thực sự cần nạp.

## 12. Lazy loading, cache và vấn đề N+1

Giả sử truy vấn danh sách trả về 50 khách hàng rồi mã hiển thị đọc địa chỉ của từng người. Nested select có thể tạo một truy vấn danh sách và nhiều truy vấn địa chỉ tiếp theo.

Local cache có thể giảm số truy vấn nếu nhiều khách hàng trỏ cùng địa chỉ và các thông tin tạo khóa cache trùng nhau trong cùng phạm vi. Cache cấp hai cũng có thể ảnh hưởng nếu có khai báo. Nhưng không được coi những tình huống hit cache là bằng chứng thiết kế luôn tránh N+1.

Các hướng thiết kế cần cân nhắc gồm:

- Dùng join và resultMap thích hợp khi cần đồng thời dữ liệu gốc và quan hệ.
- Truy vấn một nhóm khóa liên quan rồi ghép kết quả có kiểm soát.
- Dùng DTO chỉ chứa dữ liệu cần cho màn hình hoặc API.
- Giữ lazy cho quan hệ thật sự ít được truy cập, sau khi đo số truy vấn thực tế.

Đổi `fetchType` từ lazy sang eager của một nested select không tự biến nhiều câu SQL thành một join. Nó chủ yếu đổi thời điểm nạp; hình dạng truy vấn cần được thiết kế riêng.

## 13. Cách kiểm chứng từng cơ chế mà không bị cơ chế khác che khuất

| Mục tiêu | Cách tổ chức quan sát | Điều dễ làm sai kết luận |
| --- | --- | --- |
| Local cache SESSION | Cùng phiên, cùng đầu vào, không có flush xen giữa | Cache cấp hai đã có dữ liệu hoặc log chưa bật đúng mức |
| Local cache STATEMENT | Cấu hình ngay khi bootstrap; gọi statement độc lập lặp lại | Vẫn nhận kết quả từ cache cấp hai |
| Cache cấp hai | Phiên đầu hoàn tất thích hợp, phiên sau đọc cùng dữ liệu | Phiên đầu chưa công bố cache hoặc namespace chưa có cache |
| Vô hiệu hóa sau cập nhật | Commit thao tác ghi, dùng phạm vi đọc mới để kiểm tra | Đọc từ local cache của một phiên dài hạn hoặc snapshot cũ |
| Lazy loading | Không in/serialize object trước mốc kiểm tra, truy cập getter trong phiên | `toString`, debugger hoặc aggressive loading kích hoạt sớm |
| N+1 | Đếm truy vấn cho tập dữ liệu có nhiều khóa quan hệ khác nhau | Fixture quá nhỏ hoặc các khóa đều trùng nhau nên cache che số truy vấn |

Để phân lập một bài thực nghiệm local cache, có thể dùng một cấu hình kiểm tra với cache cấp hai tắt từ đầu hoặc một Mapper không có cache. Không đổi setter cấu hình dùng chung qua lại giữa các request đang chạy để mô phỏng từng chế độ.

Để kiểm tra rollback, tạo thay đổi chưa commit rồi hủy và xác minh từ một phạm vi độc lập. Chỉ thấy cache miss hoặc một log UPDATE không chứng minh dữ liệu cuối cùng đã được chấp nhận.

Với tích hợp Spring Boot, phạm vi phiên còn liên quan giao dịch do framework quản lý. Xác nhận transaction boundary, factory và Mapper thực tế trước khi so sánh số truy vấn với ví dụ MyBatis thuần.

## 14. Những nhầm lẫn cần loại bỏ

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “cacheEnabled=false tắt toàn bộ cache.” | Nó không tắt local cache của phiên. |
| “useCache=false làm mọi lần gọi đều tới database.” | Local cache và các lớp khác vẫn cần được xét. |
| “STATEMENT bảo đảm luôn thấy dữ liệu mới nhất.” | Cache cấp hai và isolation có thể ảnh hưởng kết quả. |
| “Hai namespace cùng đọc một bảng nên tự xóa cache cho nhau.” | MyBatis không tự suy luận mọi phụ thuộc bảng để invalidation liên namespace. |
| “readOnly=true cấm UPDATE.” | Nó mô tả cách sử dụng dữ liệu cache, không phải quyền ghi của kết nối. |
| “Lazy loading luôn chỉ chạy khi gọi đúng getter quan hệ.” | Trigger method, aggressive loading và công cụ truy cập object có thể kích hoạt sớm. |
| “Eager nested select tự sửa được N+1.” | Thời điểm nạp thay đổi nhưng số câu SQL có thể vẫn lớn. |
| “Đóng phiên rồi đọc lazy vẫn là giao dịch cũ.” | Thực thi bổ sung, nếu xảy ra, không được giả định giữ nguyên giao dịch/snapshot gốc. |
| “Cache mặc định dùng chung giữa mọi instance ứng dụng.” | Cần một cơ chế phân tán và tích hợp riêng nếu muốn chia sẻ qua nhiều tiến trình. |

## 15. Bài tập củng cố

### Bài tập 1: Phân biệt hai cấp cache

Một Mapper không có `<cache>` nhưng gọi cùng truy vấn hai lần trong một phiên chỉ thấy một SQL. Có thể kết luận cache cấp hai đang hoạt động không?

**Gợi ý:** không. Local cache SESSION có thể giải thích hiện tượng; phải kiểm tra phạm vi và khai báo trước khi kết luận.

### Bài tập 2: Kiểm tra tính mới

Đổi sang STATEMENT rồi vẫn đọc dữ liệu cũ trong một giao dịch có snapshot ổn định. Nên kết luận setting không có tác dụng ngay không?

**Gợi ý:** chưa. Xác định SQL có thực sự được gửi không, cache cấp hai có tham gia không và cơ sở dữ liệu đang áp dụng isolation nào.

### Bài tập 3: Tìm truy vấn phát sinh sớm

Đã tắt aggressive loading nhưng thêm dòng in `customer` thì truy vấn địa chỉ xuất hiện trước getter mong đợi. Hãy giải thích.

**Gợi ý:** `toString` thuộc nhóm trigger mặc định. Việc in object có thể kích hoạt tải quan hệ lazy.

### Bài tập 4: Đánh giá invalidation liên namespace

Một Mapper quản trị đổi tên sản phẩm; Mapper phục vụ tra cứu có cache riêng vẫn trả tên cũ. Vì sao cùng đọc bảng product chưa đủ để cache tự đồng bộ?

**Gợi ý:** phạm vi cache tổ chức theo namespace/cache tham chiếu, không theo một đồ thị phụ thuộc bảng được MyBatis tự phân tích. Cần thiết kế lại phạm vi hoặc chính sách cache phù hợp.

### Bài tập 5: Phân biệt sửa object và sửa cơ sở dữ liệu

Đọc một Product, gọi `setName`, rồi đọc lại trong cùng phiên và thấy tên mới. Có thể khẳng định database đã được cập nhật không?

**Gợi ý:** không. Có thể đang quan sát cùng object từ local cache. Phải có câu ghi thích hợp, hoàn tất giao dịch và xác minh từ phạm vi phù hợp.

## 16. Những nguyên tắc cấu hình cần giữ

Chọn phạm vi local cache theo đơn vị công việc; chỉ bật cache cấp hai cho những namespace có chính sách độ mới và vô hiệu hóa rõ ràng. Phân biệt cờ cấu hình cache với dữ liệu cache đang tồn tại.

Chọn lazy hoặc eager theo nhu cầu sử dụng quan hệ và hình dạng SQL. Quan sát cả các truy cập do log, debugger và serializer tạo ra, đồng thời đo số truy vấn trên dữ liệu có khả năng bộc lộ N+1.

Cache và tải lười không thay thế thiết kế giao dịch. Vòng đời phiên, thời điểm commit/rollback và isolation của cơ sở dữ liệu vẫn quyết định phần quan trọng của dữ liệu mà ứng dụng thực sự nhìn thấy.