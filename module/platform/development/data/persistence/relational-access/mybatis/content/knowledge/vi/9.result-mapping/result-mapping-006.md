# Phân biệt `resultType` với kiểu collection bao ngoài

Trong MyBatis, `resultType` mô tả kiểu dữ liệu của **một kết quả được ánh xạ**, còn `List`, `Set`, array hoặc một lớp bao được Mapper hỗ trợ mô tả cách phía Java nhận tập kết quả. Vì vậy, một phương thức trả `List<CustomerRow>` thường dùng `resultType="com.example.customer.CustomerRow"`, không dùng `resultType="java.util.List"`.

Bài này thuộc chương **Ánh xạ kết quả** của module **MYBATIS**. Khi chủ động viết SQL và ánh xạ về Java, cần tách hai tầng: hình dạng đối tượng kết quả và hình dạng giá trị trả về của phương thức Mapper. Sự phân biệt này giúp dùng đúng `resultType`, `resultMap`, scalar, Map, collection và các cách duyệt kết quả qua `SqlSession`.

## 1. Hai tầng cần phân biệt

Với câu truy vấn trả ba khách hàng:

```text
ResultSet từ JDBC
├── dòng khách hàng A
├── dòng khách hàng B
└── dòng khách hàng C
```

MyBatis có thể ánh xạ thành:

```text
Tầng ánh xạ kết quả
├── CustomerRow A
├── CustomerRow B
└── CustomerRow C

Tầng giá trị trả về
└── List<CustomerRow>
    ├── A
    ├── B
    └── C
```

Trong trường hợp phẳng thông thường:

- `CustomerRow` là kiểu đối tượng nhận dữ liệu của mỗi hàng.
- `List<CustomerRow>` là collection chứa các kết quả đã được ánh xạ.

Cấu hình:

```xml
<select id="findActive"
        resultType="com.example.customer.CustomerRow">
    SELECT id, full_name AS fullName, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

Chữ ký Mapper:

```java
List<CustomerRow> findActive();
```

Đây không phải hai khai báo mâu thuẫn. Chúng mô tả hai tầng khác nhau.

Với `resultMap` có quan hệ lồng nhau, nhiều hàng SQL còn có thể được gộp thành một đồ thị đối tượng. Khi đó không được khẳng định rằng số hàng SQL luôn bằng số phần tử collection ngoài. Nguyên tắc tách kiểu đối tượng được ánh xạ khỏi collection bao ngoài vẫn giữ nguyên.

## 2. Ví dụ nền với `CustomerRow`

### 2.1. Schema và dữ liệu

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL
);

INSERT INTO customer (id, full_name, status)
VALUES (101, 'Nguyễn Linh', 'ACTIVE');

INSERT INTO customer (id, full_name, status)
VALUES (102, 'Trần An', 'ACTIVE');

INSERT INTO customer (id, full_name, status)
VALUES (103, 'Lê Bình', 'INACTIVE');
```

### 2.2. Kiểu của một kết quả

```java
package com.example.customer;

public class CustomerRow {
    private Long id;
    private String fullName;
    private String status;

    public CustomerRow() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

### 2.3. Mapper trả một đối tượng hoặc danh sách

```java
package com.example.customer;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerRow findById(@Param("id") Long id);

    List<CustomerRow> findActive();
}
```

### 2.4. Hai statement có cùng `resultType`

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <select id="findById"
            resultType="com.example.customer.CustomerRow">
        SELECT id, full_name AS fullName, status
        FROM customer
        WHERE id = #{id}
    </select>

    <select id="findActive"
            resultType="com.example.customer.CustomerRow">
        SELECT id, full_name AS fullName, status
        FROM customer
        WHERE status = 'ACTIVE'
        ORDER BY id
    </select>
</mapper>
```

Cả hai statement đều ánh xạ dữ liệu vào `CustomerRow`. Chữ ký phương thức quyết định bên gọi nhận một đối tượng hay nhiều đối tượng.

Ví dụ dùng alias `fullName` để làm rõ tên thuộc tính Java. Nếu dự án bật `mapUnderscoreToCamelCase` và cho phép auto mapping, có thể dùng trực tiếp nhãn cột `full_name` phù hợp với `fullName`.

### 2.5. Cách sử dụng

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    CustomerRow one = mapper.findById(101L);
    List<CustomerRow> active = mapper.findActive();

    System.out.println(one.getFullName());
    System.out.println(active.size());
}
```

Ví dụ giả định `SqlSessionFactory`, DataSource và Mapper đã được cấu hình. Với dữ liệu mẫu, truy vấn thứ nhất lấy khách hàng `101`; truy vấn thứ hai nhận hai phần tử.

## 3. Số lượng kết quả là một phần của hợp đồng Mapper

Với kết quả phẳng thông thường:

| Chữ ký phương thức | Không có kết quả | Có một kết quả | Có nhiều kết quả |
| --- | --- | --- | --- |
| `CustomerRow find...()` | Thường trả `null` | Trả đối tượng | Phát sinh lỗi do nhận nhiều hơn một kết quả |
| `List<CustomerRow> find...()` | Danh sách rỗng | Danh sách một phần tử | Danh sách nhiều phần tử |

Trong MyBatis thuần, trường hợp truy vấn một đối tượng nhưng có nhiều kết quả dẫn đến `TooManyResultsException`. Khi dùng framework tích hợp, exception có thể được bọc hoặc chuyển đổi theo cơ chế của framework.

Một phương thức trả `CustomerRow` không tự thêm `LIMIT 1`, không tự chọn dòng đầu và không làm điều kiện SQL trở thành duy nhất.

Ví dụ thiết kế đáng nghi:

```java
CustomerRow findActive();
```

nếu SQL là:

```sql
SELECT id, full_name AS fullName, status
FROM customer
WHERE status = 'ACTIVE';
```

Nhiều khách hàng có thể cùng hoạt động. Hãy trả collection nếu đó là ý nghĩa truy vấn. Nếu nghiệp vụ thật sự cần một khách hàng, phải xác định tiêu chí duy nhất hoặc cách chọn một kết quả có thứ tự rõ ràng trong SQL.

## 4. Vì sao `resultType="java.util.List"` thường là sai?

Một cấu hình như:

```xml
<select id="findActive" resultType="java.util.List">
    SELECT id, full_name, status
    FROM customer
    WHERE status = 'ACTIVE'
</select>
```

không có nghĩa “hãy gom các hàng thành một List khách hàng”. Nó khai báo `List` tại tầng kiểu đối tượng kết quả, nơi đáng ra cần kiểu nhận các cột của hàng.

Hệ quả có thể là ánh xạ không sử dụng được hoặc lỗi lúc thực thi, tùy đường xử lý và kiểu kết quả. Điều cốt lõi là MyBatis chưa được mô tả một `CustomerRow` để nhận `id`, `fullName`, `status`.

Cũng không viết cú pháp generic của Java trong `resultType`:

```xml
resultType="java.util.List<com.example.customer.CustomerRow>"
```

`resultType` cần một tên kiểu hoặc alias mà MyBatis phân giải được. Nó không phải nơi khai báo kiểu generic theo cú pháp Java.

Cấu hình đúng cho phương thức trả `List<CustomerRow>` là:

```xml
resultType="com.example.customer.CustomerRow"
```

hoặc một `resultMap` có `type` là `CustomerRow`.

## 5. Khi dùng `resultMap`, nguyên tắc vẫn như vậy

Nếu cần ánh xạ tường minh:

```xml
<resultMap id="customerRowResult"
           type="com.example.customer.CustomerRow"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="full_name" property="fullName"/>
    <result column="status" property="status"/>
</resultMap>

<select id="findActive"
        resultMap="customerRowResult">
    SELECT id, full_name, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

Chữ ký vẫn là:

```java
List<CustomerRow> findActive();
```

`type` của `resultMap` là kiểu đối tượng được ánh xạ. Không đổi nó thành `List` chỉ vì Mapper trả danh sách.

Với một statement, hãy chọn `resultType` hoặc `resultMap` phù hợp thay vì khai báo hai hợp đồng cạnh tranh. `resultType` gọn cho kết quả có thể tự ánh xạ; `resultMap` hữu ích khi cần mô tả tên cột, cấu trúc lồng nhau, constructor hoặc chuyển đổi riêng.

## 6. Scalar cũng có kiểu phần tử và lớp bao

Không phải mỗi kết quả đều là một POJO nhiều thuộc tính.

### 6.1. Một danh sách ID

Mapper:

```java
List<Long> findActiveIds();
```

XML:

```xml
<select id="findActiveIds" resultType="long">
    SELECT id
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

Một kết quả được ánh xạ là một giá trị `Long`. Collection bao ngoài là `List<Long>`.

`long` ở đây là alias kiểu mà MyBatis cung cấp, không phải chỉ thị lấy toàn bộ danh sách thành một số.

### 6.2. Một giá trị đếm

Mapper:

```java
long countActive();
```

XML:

```xml
<select id="countActive" resultType="long">
    SELECT COUNT(*)
    FROM customer
    WHERE status = 'ACTIVE'
</select>
```

Truy vấn `COUNT(*)` không có `GROUP BY` thường tạo một hàng chứa giá trị đếm, kể cả khi không có khách hàng thỏa điều kiện. Mapper nhận một scalar, không cần collection.

### 6.3. Kết quả tổng hợp nhiều nhóm

Nếu SQL có:

```sql
SELECT status, COUNT(*) AS customer_count
FROM customer
GROUP BY status;
```

thì mỗi kết quả gồm trạng thái và số lượng. Có thể dùng một DTO như `StatusCount`, và Mapper trả `List<StatusCount>`.

Không dùng `resultType="long"` chỉ vì một trong các cột là số đếm nếu bạn cần nhận cả các cột còn lại. Kiểu đối tượng kết quả phải mô tả đúng projection.

## 7. `Map` có hai ý nghĩa rất khác nhau

### 7.1. Map đại diện cho một hàng

Mapper:

```java
Map<String, Object> findRawById(@Param("id") Long id);
```

XML:

```xml
<select id="findRawById" resultType="map">
    SELECT id, full_name, status
    FROM customer
    WHERE id = #{id}
</select>
```

Trong trường hợp này, một `Map` đại diện cho các cột của một hàng:

```text
Map của một khách hàng
├── id
├── full_name
└── status
```

Các key phụ thuộc nhãn cột và hành vi liên quan của JDBC/MyBatis. Đừng giả định bật chuyển snake case sẽ tự đổi toàn bộ key của Map sang camel case.

Nếu SQL trả nhiều hàng nhưng phương thức có ý nghĩa nhận một Map của một hàng và không dùng cơ chế lập chỉ mục bằng `@MapKey`, nó không tự trở thành một Map chứa toàn bộ khách hàng.

### 7.2. Danh sách các Map, mỗi Map là một hàng

Mapper:

```java
List<Map<String, Object>> findRawActive();
```

XML vẫn dùng:

```xml
<select id="findRawActive" resultType="map">
    SELECT id, full_name, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

Ở đây:

```text
resultType = map
return type = List<Map<String, Object>>
```

Lớp bao ngoài là danh sách. Mỗi phần tử bên trong là một Map của một hàng.

### 7.3. Map lập chỉ mục theo một thuộc tính bằng `@MapKey`

Mapper có thể dùng:

```java
import org.apache.ibatis.annotations.MapKey;

@MapKey("id")
Map<Long, CustomerRow> indexActive();
```

XML:

```xml
<select id="indexActive"
        resultType="com.example.customer.CustomerRow">
    SELECT id, full_name AS fullName, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

Lần này, một kết quả được ánh xạ là `CustomerRow`, còn Map ngoài dùng thuộc tính `id` để lập chỉ mục:

```text
Map<Long, CustomerRow>
├── 101 -> CustomerRow của Linh
└── 102 -> CustomerRow của An
```

`@MapKey("id")` chỉ thuộc tính trên đối tượng đã được ánh xạ, không tự có nghĩa là tên cột tùy ý của bảng.

### 7.4. `@MapKey` không tự nhóm nhiều giá trị cùng key

Nếu nhiều đối tượng có cùng key, một Map thông thường không giữ được nhiều giá trị độc lập dưới key đó; giá trị đưa vào sau có thể thay giá trị trước.

Vì vậy, `@MapKey("status")` không tự tạo `Map<String, List<CustomerRow>>` chứa nhóm khách hàng theo trạng thái.

Nếu cần nhóm nhiều khách hàng, có thể lấy danh sách rồi nhóm rõ ràng:

```java
Map<String, List<CustomerRow>> grouped = mapper.findActive()
    .stream()
    .collect(Collectors.groupingBy(CustomerRow::getStatus));
```

Ở đây việc nhóm do Java thực hiện sau khi Mapper đã trả danh sách, không phải do `resultType`.

## 8. `Set` và array là lớp bao, không phải kiểu ánh xạ cột

Những chữ ký như sau vẫn cần kiểu đối tượng kết quả là `CustomerRow`:

```java
Set<CustomerRow> findActiveSet();
CustomerRow[] findActiveArray();
```

Các statement tương ứng có thể dùng cùng projection và:

```xml
resultType="com.example.customer.CustomerRow"
```

MyBatis ánh xạ các kết quả rồi chuyển sang hình dạng trả về mà Mapper hỗ trợ.

Cần lưu ý với `Set`:

- Việc coi hai phần tử là trùng phụ thuộc `equals` và `hashCode` của kiểu phần tử.
- POJO chỉ dùng định nghĩa mặc định của `Object` không tự coi hai đối tượng có cùng `id` là bằng nhau.
- Không mặc định collection Set sẽ giữ thứ tự từ SQL.
- Dùng Set không thay thế việc chọn đúng dữ liệu bằng SQL, `DISTINCT` hoặc cấu trúc ánh xạ phù hợp.

Với `List`, thứ tự nhận theo kết quả truy vấn không có nghĩa SQL đã có thứ tự ổn định. Nếu thứ tự là một phần của hợp đồng nghiệp vụ, hãy khai báo `ORDER BY` phù hợp.

Không phải mọi lớp bao tùy ý đều được MyBatis tự hỗ trợ. Một kiểu phân trang của thư viện ngoài hoặc một wrapper riêng cần bộ tích hợp hoặc bước chuyển đổi tương ứng; không chỉ thay kiểu trả về rồi giữ nguyên cấu hình là đủ.

## 9. `Cursor<T>` vẫn có kiểu kết quả là `T`

Để duyệt kết quả theo cursor:

```java
Cursor<CustomerRow> scanActive();
```

XML:

```xml
<select id="scanActive"
        resultType="com.example.customer.CustomerRow">
    SELECT id, full_name AS fullName, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
</select>
```

Mỗi đối tượng đọc từ cursor vẫn là một `CustomerRow`.

Vòng đời tài nguyên cần được giữ đúng:

```java
try (SqlSession session = sqlSessionFactory.openSession();
     Cursor<CustomerRow> cursor = session
         .getMapper(CustomerMapper.class)
         .scanActive()) {

    for (CustomerRow customer : cursor) {
        System.out.println(customer.getId());
    }
}
```

Ví dụ cần thêm phương thức `scanActive` vào Mapper và import `org.apache.ibatis.cursor.Cursor`.

Không đóng `SqlSession` trước rồi trả một cursor chưa được duyệt cho phía gọi. Cursor phụ thuộc tài nguyên JDBC và phiên đang mở. Việc chọn Cursor cũng không tự bảo đảm mọi driver sẽ truyền dữ liệu theo cùng cách hoặc dùng cùng mức bộ nhớ; fetch size và hành vi driver cần được xem riêng.

`Stream<CustomerRow>` không nên được coi là kiểu thay thế tự động cho `Cursor<CustomerRow>` trong MyBatis cơ bản. Nếu dự án có cơ chế hỗ trợ Stream, cần làm theo bộ tích hợp cụ thể đó.

## 10. Collection bên trong đối tượng khác collection bên ngoài

Giả sử một khách hàng có nhiều địa chỉ:

```text
List<CustomerDetail>             collection ngoài
└── CustomerDetail
    ├── id
    └── addresses                collection trong đối tượng
        ├── AddressRow
        └── AddressRow
```

Hai collection này được cấu hình ở hai nơi khác nhau:

| Thành phần | Mô tả ở đâu? |
| --- | --- |
| Danh sách khách hàng bên ngoài | Kiểu trả về `List<CustomerDetail>` của Mapper |
| Đối tượng khách hàng | `type` của `resultMap` gốc |
| Danh sách địa chỉ của một khách hàng | `<collection property="addresses">` |
| Một địa chỉ bên trong danh sách | `ofType` của `<collection>` hoặc resultMap con |

Ví dụ cấu trúc ánh xạ:

```xml
<resultMap id="customerDetailResult"
           type="com.example.customer.CustomerDetail"
           autoMapping="false">
    <id column="customer_id" property="id"/>

    <collection property="addresses"
                ofType="com.example.customer.AddressRow"
                notNullColumn="address_id">
        <id column="address_id" property="id"/>
        <result column="address_city" property="city"/>
    </collection>
</resultMap>
```

Đoạn này giả định `CustomerDetail` có thuộc tính `id`, `addresses` và `AddressRow` có thuộc tính `id`, `city`, với khả năng đọc/ghi phù hợp. Projection của truy vấn phải cung cấp các nhãn `customer_id`, `address_id`, `address_city`.

Mapper ngoài có thể là:

```java
List<CustomerDetail> findCustomersWithAddresses();
```

Nếu một khách hàng xuất hiện ở hai hàng join vì có hai địa chỉ, các khai báo định danh trong `resultMap` giúp MyBatis nhận diện đối tượng để xây cấu trúc kết quả. Số phần tử danh sách khách hàng không nhất thiết bằng số hàng SQL.

`ofType` không phải kiểu collection bao ngoài của Mapper. Trong ví dụ, nó mô tả một `AddressRow` bên trong thuộc tính `addresses`.

## 11. Với annotation, kiểu generic vẫn cần rõ ràng

Một Mapper dùng annotation có thể khai báo:

```java
@Select("""
    SELECT id, full_name AS fullName, status
    FROM customer
    WHERE status = 'ACTIVE'
    ORDER BY id
    """)
List<CustomerRow> findActive();
```

MyBatis có thể suy ra kiểu kết quả từ hợp đồng phương thức trong các trường hợp thông thường. Khai báo generic cụ thể giúp hợp đồng rõ ràng hơn:

```java
List<CustomerRow> findActive();
```

so với raw type:

```java
List findActive();
```

Raw type làm mất thông tin kiểu phần tử ở chữ ký và buộc người đọc hoặc bộ ánh xạ phải dựa vào nguồn thông tin khác. Tránh dùng nó như một cách “linh hoạt” cho truy vấn có hợp đồng cụ thể.

Text block trong ví dụ cần Java hỗ trợ cú pháp tương ứng. Cũng cần import `@Select` nếu dùng annotation.

Không đặt đồng thời SQL annotation và XML cho cùng một statement khi điều đó gây đăng ký trùng. Dù chọn hình thức nào, nguyên tắc kiểu phần tử và lớp bao ngoài không thay đổi.

## 12. `SqlSession` biểu lộ hai tầng rất rõ

Khi gọi trực tiếp:

```java
CustomerRow one = session.selectOne(
    "com.example.customer.CustomerMapper.findById",
    Map.of("id", 101L)
);

List<CustomerRow> many = session.selectList(
    "com.example.customer.CustomerMapper.findActive"
);
```

statement `findById` và `findActive` vẫn dùng kiểu kết quả `CustomerRow`. Sự khác biệt nằm ở API nhận một hay nhiều kết quả.

Đừng dùng `selectOne` cho một truy vấn nhiều kết quả để mong nó tự bọc danh sách. Đừng khai báo statement với `resultType="List"` chỉ vì phía gọi dùng `selectList`.

Khi dùng Mapper interface, MyBatis lựa chọn cách gọi phù hợp từ chữ ký phương thức, giúp mã nghiệp vụ không phải viết ID statement bằng chuỗi. Điều đó không loại bỏ yêu cầu phải giữ SQL, kiểu kết quả và chữ ký nhất quán.

## 13. Những lỗi thường gặp

| Hiện tượng hoặc cấu hình | Cách hiểu sai | Cách sửa |
| --- | --- | --- |
| Mapper trả `List<CustomerRow>`, XML dùng `resultType="List"` | Kiểu bao ngoài được dùng làm kiểu từng kết quả | Dùng `CustomerRow` hoặc resultMap có type tương ứng |
| Mapper trả một `CustomerRow` nhưng SQL có nhiều khách hàng | Cho rằng MyBatis lấy dòng đầu | Đổi hợp đồng sang collection hoặc làm SQL trả một kết quả có chủ đích |
| `List<Long>` nhưng SQL trả nhiều cột cần dùng | Chỉ chú ý cột số đầu tiên | Chọn một DTO mô tả toàn bộ projection |
| `Map<String, Object>` nhưng muốn nhiều hàng | Nhầm Map của một hàng với Map lập chỉ mục nhiều đối tượng | Dùng `List<Map<...>>` hoặc `@MapKey` với hợp đồng phù hợp |
| Dùng `@MapKey("status")` và mất khách hàng | Mong Map tự nhóm các giá trị cùng key | Lấy danh sách rồi nhóm hoặc dùng cấu trúc xử lý rõ ràng |
| Set vẫn có hai đối tượng cùng ID | Mong Set tự hiểu khóa cơ sở dữ liệu | Xét `equals`/`hashCode` và mục tiêu truy vấn |
| Cursor lỗi sau khi service trả về | Phiên đã đóng trước khi duyệt | Quản lý vòng đời phiên và cursor cùng phạm vi |
| Danh sách join ít phần tử hơn số hàng SQL | Nhầm hàng SQL với số đối tượng gốc | Xem resultMap lồng nhau và định danh đối tượng |

Cũng cần phân biệt danh sách rỗng với phần tử có thuộc tính `null`. Danh sách không có phần tử có thể là kết quả hợp lệ của điều kiện lọc; một thuộc tính đáng lẽ có dữ liệu nhưng `null` có thể là lỗi tên cột, alias hoặc cấu hình ánh xạ.

Cache, batch và giao dịch không biến `resultType` từ kiểu phần tử thành collection ngoài. Tuy nhiên, vòng đời phiên và giao dịch ảnh hưởng đến cách sử dụng Cursor hoặc các tài nguyên đọc kết quả.

## 14. Kiểm thử hợp đồng trả về

Kiểm thử Mapper nên xác nhận cả hình dạng ngoài và dữ liệu bên trong.

Với dữ liệu mẫu:

```java
CustomerRow one = mapper.findById(101L);
assertNotNull(one);
assertEquals(Long.valueOf(101L), one.getId());
assertEquals("Nguyễn Linh", one.getFullName());

List<CustomerRow> active = mapper.findActive();
assertEquals(2, active.size());
assertEquals(Long.valueOf(101L), active.get(0).getId());
assertEquals(Long.valueOf(102L), active.get(1).getId());

assertNull(mapper.findById(999L));
```

Đoạn xác nhận JUnit này cần fixture, Mapper thật và vòng đời `SqlSession` hoặc ngữ cảnh Spring của bộ kiểm thử. Thứ tự được xác nhận vì SQL ví dụ có `ORDER BY id`.

Các ca nên có khi dự án sử dụng những hình dạng tương ứng:

- Không có dữ liệu: một kết quả trả `null`, danh sách trả rỗng theo hợp đồng thông thường.
- Một kết quả: ánh xạ đủ các thuộc tính quan trọng.
- Nhiều kết quả: đúng số phần tử và thứ tự được SQL quy định.
- `@MapKey`: đủ key và mỗi key trỏ tới đúng đối tượng; không có key trùng ngoài ý định.
- Scalar: kiểu và giá trị phù hợp với projection.
- Quan hệ lồng nhau: đúng số đối tượng gốc và đúng số phần tử trong từng collection con.
- Cursor: duyệt trong lúc phiên còn mở và đóng tài nguyên đúng cách.

Mock Mapper không chứng minh XML có `resultType` đúng. Cần kiểm thử tích hợp thực thi statement khi cần bảo đảm hành vi ánh xạ.

## 15. Bài thực hành

Dùng bảng `customer` và lớp `CustomerRow` của bài:

1. Viết hai phương thức `findById` và `findActive` có cùng kiểu kết quả trong XML nhưng khác kiểu trả về Mapper.
2. Thêm `findActiveIds` trả `List<Long>` và chỉ chọn cột ID.
3. Thêm `findRawActive` trả `List<Map<String, Object>>`, quan sát một phần tử Map đại diện cho một hàng.
4. Thêm `indexActive` dùng `@MapKey("id")`, xác nhận giá trị mỗi entry là `CustomerRow`.
5. Thử một truy vấn nhận một đối tượng nhưng có nhiều kết quả để hiểu lỗi về số lượng.
6. Nếu dùng quan hệ một-nhiều, vẽ hai tầng collection ngoài và collection trong trước khi viết `resultMap`.

Bạn hoàn thành bài khi có thể trả lời riêng hai câu: “Một kết quả có kiểu gì?” và “Phía gọi nhận các kết quả ấy qua hình dạng nào?”.

## 16. Các điểm cần ghi nhớ

- `resultType` mô tả kiểu kết quả được ánh xạ, không phải collection bao ngoài của phương thức Mapper.
- `List<CustomerRow>` thường đi cùng `resultType="...CustomerRow"`.
- `resultMap.type` cũng là kiểu đối tượng kết quả; collection ngoài vẫn nằm trong chữ ký Mapper.
- Map của một hàng, danh sách Map và Map lập chỉ mục bằng `@MapKey` là những hợp đồng khác nhau.
- Kiểu trả về một đối tượng không tự giới hạn SQL còn một dòng.
- Collection bên trong đồ thị đối tượng được khai báo qua ánh xạ quan hệ, khác collection ngoài.
- Kiểm thử cần xác nhận cả hình dạng kết quả và giá trị của từng đối tượng quan trọng.