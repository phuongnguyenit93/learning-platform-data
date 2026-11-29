# Xử lý nhiều constructor và cấu hình lựa chọn tường minh

## 1. Vấn đề khi một lớp có nhiều cách khởi tạo

Một lớp bất biến có thể có nhiều constructor để phục vụ những nhu cầu khác nhau: tạo đối tượng với dữ liệu tối thiểu, tạo đối tượng đầy đủ, hoặc cung cấp một cách gọi thuận tiện cho mã ứng dụng. Khi MyBatis đọc một hàng SQL thành đối tượng đó, người viết Mapper cần chỉ rõ cách khởi tạo phù hợp với dữ liệu truy vấn.

Ví dụ, một truy vấn danh sách chỉ lấy mã và tên khách hàng, còn truy vấn chi tiết lấy thêm email. Việc cả hai truy vấn cùng trả về lớp `CustomerCard` không có nghĩa chúng phải dùng cùng một constructor. Mỗi truy vấn cần một hợp đồng rõ ràng giữa các cột được lấy và chữ ký Java được gọi.

Bài học dùng hai lựa chọn: khai báo `<constructor>` tường minh trong `resultMap`, hoặc chọn một constructor cho cơ chế tự động ánh xạ bằng `@AutomapConstructor`. Hai lựa chọn có phạm vi khác nhau và cần được đánh giá theo mapped statement thực sự đang chạy.

## 2. Bắt đầu từ chữ ký Java thực tế

Xét lớp sau:

```java
package example.customer;

import java.util.Objects;
import org.apache.ibatis.annotations.Param;

public final class CustomerCard {
    private final Long id;
    private final String name;
    private final String email;

    public CustomerCard(
            @Param("id") Long id,
            @Param("name") String name) {
        this(id, name, null);
    }

    public CustomerCard(
            @Param("id") Long id,
            @Param("name") String name,
            @Param("email") String email) {
        this.id = Objects.requireNonNull(id, "id");
        this.name = Objects.requireNonNull(name, "name");
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

Lớp có hai chữ ký:

| Constructor | Dữ liệu cần cung cấp | Ý nghĩa trong ví dụ |
| --- | --- | --- |
| `(Long, String)` | `id`, `name` | Thẻ khách hàng tối thiểu; email chưa được nạp |
| `(Long, String, String)` | `id`, `name`, `email` | Thẻ có thông tin email từ truy vấn |

Constructor hai đối số gọi tiếp constructor ba đối số để tái sử dụng phần kiểm tra bất biến. Điều đó không làm hai chữ ký trở thành một. Nếu MyBatis gọi constructor hai đối số thì lời gọi `this(id, name, null)` là hành vi Java do lớp quy định.

Trong ví dụ, `email == null` được phép. Với mô hình nghiệp vụ mà email bắt buộc phải có, không nên tạo constructor rút gọn như trên chỉ để phục vụ một truy vấn thiếu cột. Khi đó, một lớp kết quả dành riêng cho danh sách có thể thể hiện dữ liệu chính xác hơn.

## 3. Chọn constructor bằng resultMap tường minh

`<constructor>` cho phép mô tả từng đối số bằng `idArg` hoặc `arg`. Khi sử dụng tên đối số, `name` phải khớp tên constructor mà MyBatis nhận diện được; có thể dùng `@Param` hoặc tên được giữ trong bytecode cùng cấu hình phù hợp. `javaType` làm rõ kiểu cần truyền. [Tài liệu MyBatis về constructor mapping](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

Với lớp `CustomerCard`, tạo hai result map:

```xml
<resultMap id="customerCardBrief"
           type="example.customer.CustomerCard"
           autoMapping="false">
  <constructor>
    <idArg name="id" column="customer_id"
           javaType="java.lang.Long"/>
    <arg name="name" column="customer_name"
         javaType="java.lang.String"/>
  </constructor>
</resultMap>

<resultMap id="customerCardDetail"
           type="example.customer.CustomerCard"
           autoMapping="false">
  <constructor>
    <idArg name="id" column="customer_id"
           javaType="java.lang.Long"/>
    <arg name="name" column="customer_name"
         javaType="java.lang.String"/>
    <arg name="email" column="customer_email"
         javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

Hai đối số `(Long, String)` xác định chữ ký rút gọn. Ba đối số `(Long, String, String)` xác định chữ ký đầy đủ. Ở đây không có thuộc tính `constructor="brief"` hay tên phương thức Java để chọn; chính tập đối số và kiểu của chúng mô tả lời gọi cần thực hiện.

`autoMapping="false"` giúp ví dụ chỉ sử dụng những liên kết đã khai báo, thay vì tự động điền thêm thuộc tính từ cột chưa được mapping. Nó không vô hiệu hóa các đối số trong `<constructor>`.

Các truy vấn tham chiếu result map tương ứng:

```xml
<select id="findBrief" resultMap="customerCardBrief">
  SELECT id AS customer_id,
         name AS customer_name
  FROM customer
  WHERE id = #{id}
</select>

<select id="findDetail" resultMap="customerCardDetail">
  SELECT id AS customer_id,
         name AS customer_name,
         email AS customer_email
  FROM customer
  WHERE id = #{id}
</select>
```

Mapper interface tương ứng:

```java
package example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerCard findBrief(@Param("id") Long id);

    CustomerCard findDetail(@Param("id") Long id);
}
```

Giả sử hàng nguồn là `id=41`, `name='Lan'`, `email='lan@example.test'`:

| Phương thức | Chữ ký nhận dữ liệu từ mapping | Kết quả email |
| --- | --- | --- |
| `findBrief(41L)` | `(Long, String)` | `null`, do constructor rút gọn quy định |
| `findDetail(41L)` | `(Long, String, String)` | `"lan@example.test"` |

Cần phân biệt email chưa được truy vấn với email thực sự `NULL` trong cơ sở dữ liệu. Nếu nghiệp vụ phải phân biệt hai trạng thái, dùng hai kiểu kết quả riêng hoặc biểu diễn trạng thái nạp dữ liệu rõ ràng; chỉ một field nullable có thể không đủ thông tin.

## 4. Chọn constructor cho tự động ánh xạ

Khi dùng `resultType` và cơ chế tự động ánh xạ constructor, có thể đánh dấu constructor dự định dùng bằng `@AutomapConstructor`. Annotation này có mục đích chọn constructor cho automatic mapping. [Javadoc của AutomapConstructor](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/AutomapConstructor.html).

Ví dụ một lớp kết quả khác có hai constructor và không có constructor không tham số:

```java
package example.customer;

import org.apache.ibatis.annotations.AutomapConstructor;
import org.apache.ibatis.annotations.Param;

public final class CustomerRow {
    private final Long id;
    private final String name;
    private final String email;

    public CustomerRow(Long id) {
        this(id, null, null);
    }

    @AutomapConstructor
    public CustomerRow(
            @Param("id") Long id,
            @Param("name") String name,
            @Param("email") String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

Nếu chọn tự động ánh xạ theo tên trên MyBatis hỗ trợ setting này, cấu hình trong `<settings>` là:

```xml
<setting name="argNameBasedConstructorAutoMapping" value="true"/>
```

Setting `argNameBasedConstructorAutoMapping` có từ MyBatis 3.5.10 và điều khiển việc tìm cột bằng tên đối số trong constructor auto-mapping. [Tài liệu cấu hình MyBatis](https://mybatis.org/mybatis-3/configuration.html#settings).

Mapped statement có thể là:

```xml
<select id="findRow" resultType="example.customer.CustomerRow">
  SELECT email AS email,
         id AS id,
         name AS name
  FROM customer
  WHERE id = #{id}
</select>
```

Ví dụ cố ý đổi thứ tự cột để thể hiện chủ đích dùng tên. Nó cần chạy trong cấu hình đã bật ánh xạ theo tên và có các tên tham số khả dụng như `@Param` ở trên. Không sao chép riêng truy vấn rồi mặc định rằng nó cũng hoạt động đúng với cấu hình tự động ánh xạ theo thứ tự cột.

Chỉ đánh dấu một constructor bằng `@AutomapConstructor`. Trong nhánh tự động ánh xạ, MyBatis báo lỗi khi nhiều constructor cùng được đánh dấu; khi bật ánh xạ theo tên và lớp có nhiều constructor mà chưa chọn constructor, MyBatis cũng yêu cầu lựa chọn rõ ràng. Nếu có constructor mapping tường minh, MyBatis xử lý mapping đó trước; annotation tự động không thay thế danh sách đối số XML. [Mã nguồn tạo đối tượng của DefaultResultSetHandler](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/resultset/DefaultResultSetHandler.html).

## 5. Không sửa nhầm cơ chế lựa chọn

Trước khi thêm annotation hoặc sửa setting, xác định mapped statement đang dùng cách nào:

| Cấu hình đang dùng | Nơi thể hiện lựa chọn | Việc cần kiểm tra |
| --- | --- | --- |
| `resultMap` có `<constructor>` | Các `idArg` và `arg` | Số đối số, tên, kiểu, cột và constructor tương ứng |
| `resultType` dựa vào constructor auto-mapping | Constructor được đánh dấu và settings liên quan | Lựa chọn duy nhất, tên hoặc thứ tự cột, kiểu dữ liệu |
| Lớp có constructor không tham số và không có mapping constructor tường minh | Có thể đi vào đường khởi tạo không tham số | Đối tượng có đang được điền qua property/field thay vì constructor mong muốn hay không |

`@Autowired` của Spring không phải chỉ thị lựa chọn constructor cho MyBatis. Một đối tượng kết quả truy vấn do MyBatis tạo ra cũng không tự trở thành Spring bean chỉ vì lớp của nó có annotation Spring.

Tương tự, đặt `@AutomapConstructor` lên một constructor ba đối số không sửa được XML đang khai báo hai `arg` sai kiểu. Muốn kiểm tra cách tường minh, đọc đúng `resultMap`; muốn kiểm tra tự động, đọc constructor và cấu hình tự động đang có hiệu lực.

Không thêm constructor không tham số rồi gán các field bất biến về giá trị mặc định chỉ để làm lỗi ánh xạ biến mất. Cách thay đổi đó có thể chuyển đường tạo đối tượng và cho phép một trạng thái mà thiết kế lớp ban đầu không chấp nhận.

## 6. Các lỗi thường gặp khi có overload

### Khai báo thiếu hoặc dư đối số

Nếu lớp chỉ còn constructor `(Long, String, String)` nhưng mapping vẫn mô tả `(Long, String)`, hợp đồng đã lỗi thời. MyBatis không tự hiểu rằng đối số email còn thiếu nên phải điền `null` theo ý định của người viết.

Trong ví dụ `CustomerCard`, email được điền `null` vì thực sự có constructor hai đối số và constructor đó chủ động gọi `this(id, name, null)`. Đây là hành vi được thiết kế trong lớp, không phải quy tắc bù đối số của XML.

### Khai báo kiểu gần giống nhưng khác chữ ký

`Long` và `long`, `Integer` và `int` cần được kiểm tra chính xác. Với XML, dùng tên lớp đầy đủ cho wrapper giúp đọc rõ chữ ký. Nếu constructor nhận primitive, kiểm tra alias primitive tương ứng và tình huống `SQL NULL`.

Hai constructor như sau là hai overload khác nhau:

```java
public CustomerToken(Long id, String label) { /* ... */ }
public CustomerToken(long id, String label) { /* ... */ }
```

Chỉ nhìn giá trị `41` trong cơ sở dữ liệu chưa đủ để kết luận overload nào được chọn. Mapping phải mô tả kiểu Java mong muốn; đồng thời thiết kế cần lý do rõ ràng để giữ cả hai overload gần giống nhau.

### Dựa vào vị trí constructor trong mã nguồn

Đặt constructor mong muốn lên đầu file không phải một hợp đồng ánh xạ. Thứ tự khai báo trong mã nguồn không diễn đạt được yêu cầu rằng truy vấn danh sách phải dùng constructor hai đối số và truy vấn chi tiết phải dùng constructor ba đối số. Hãy thể hiện điều đó ở mapping hoặc ở annotation phục vụ cơ chế tự động.

### Nhầm lỗi trong constructor với lỗi chọn constructor

Constructor có thể đã được chọn đúng nhưng từ chối dữ liệu. Trong `CustomerCard`, hàng có `name=NULL` sẽ vi phạm `Objects.requireNonNull(name, "name")`. Khi đó cần xem dữ liệu và nguyên nhân ngoại lệ gốc; sửa overload có thể che mất vi phạm bất biến cần xử lý.

## 7. Thiết kế nhiều truy vấn mà vẫn giữ hợp đồng dễ đọc

Một lớp được dùng bởi nhiều truy vấn cần có hình dạng dữ liệu nhất quán. Nếu mỗi truy vấn bỏ một tập cột khác nhau rồi gọi một overload khác, số trạng thái đối tượng có thể tăng nhanh. Người dùng lớp không còn biết field `null` do dữ liệu thiếu, do truy vấn không lấy, hay do constructor rút gọn tự gán.

Có thể cân nhắc các thiết kế sau theo nhu cầu:

- Dùng một constructor đầy đủ và result map riêng cho những truy vấn thực sự cùng hình dạng dữ liệu.
- Dùng `CustomerListItem` và `CustomerDetail` khi danh sách và chi tiết có hợp đồng khác nhau.
- Dùng constructor phụ để thuận tiện cho mã ứng dụng nhưng vẫn khai báo constructor nhận dữ liệu SQL rõ ràng trong Mapper.
- Dùng factory nghiệp vụ sau bước đọc dữ liệu nếu việc tạo domain object cần thêm quy tắc, dịch vụ hoặc context ngoài một hàng SQL.

Một static factory như `CustomerCard.fromDatabase(...)` không được gọi chỉ bằng cách đặt tên của nó vào `<constructor>`. Nếu muốn một bước chuyển đổi qua factory, hãy mô tả bước đó rõ trong mã ứng dụng hoặc dùng cơ chế mở rộng phù hợp; đừng coi factory là một overload constructor.

## 8. Lập phép kiểm chứng cho constructor đã chọn

Khi chuẩn bị kiểm thử tích hợp, kiểm tra giá trị phản ánh được hợp đồng của từng truy vấn:

```java
CustomerCard brief = mapper.findBrief(41L);
CustomerCard detail = mapper.findDetail(41L);

// Các kiểm tra minh họa dành cho bộ kiểm thử của ứng dụng:
assertEquals(Long.valueOf(41L), brief.getId());
assertEquals("Lan", brief.getName());
assertNull(brief.getEmail());

assertEquals(Long.valueOf(41L), detail.getId());
assertEquals("Lan", detail.getName());
assertEquals("lan@example.test", detail.getEmail());
```

Nên chọn dữ liệu email khác `null` cho phép kiểm tra truy vấn chi tiết. Nếu email trong dữ liệu cũng là `NULL`, chỉ nhìn `getEmail()` sẽ khó phân biệt một mapping chi tiết đúng với một mapping rút gọn bị dùng nhầm.

Khi thêm overload mới, xem lại các truy vấn đang dựa vào tự động chọn constructor. Với mapping tường minh, đối chiếu lại chữ ký đã khai báo. Với mapping tự động, kiểm tra annotation chọn constructor vẫn đặt đúng chỗ và cấu hình tên/thứ tự cột vẫn phù hợp.

Ngoài giá trị thông thường, lựa chọn các tình huống có ý nghĩa với bất biến của lớp: cột nullable, tên khách hàng không hợp lệ, kiểu số gần giới hạn, hoặc một trường mới vừa thêm vào truy vấn. Phép kiểm tra cần phát hiện được hành vi sai cụ thể, thay vì chỉ kiểm tra Mapper trả về đối tượng khác `null`.

## 9. Checklist khi lớp kết quả có nhiều constructor

- Liệt kê các chữ ký thực sự có trong artifact đang chạy.
- Xác định mapped statement sử dụng constructor mapping tường minh hay tự động ánh xạ.
- Với `<constructor>`, khai báo đầy đủ cột, tên khi cần và kiểu Java của từng đối số.
- Với tự động ánh xạ, chọn duy nhất một constructor phù hợp và xác nhận settings liên quan.
- Đối chiếu dữ liệu `NULL` với primitive, wrapper và kiểm tra bất biến trong lớp.
- Kiểm tra từng truy vấn danh sách/chi tiết dùng đúng hợp đồng dữ liệu.
- Khi thêm overload, không dựa vào thứ tự khai báo hoặc việc IDE đang chạy thành công để kết luận việc lựa chọn đã rõ ràng.
- Nếu nhiều overload làm trạng thái đối tượng khó hiểu, cân nhắc lớp kết quả riêng cho từng hình dạng dữ liệu.
