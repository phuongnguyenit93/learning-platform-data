# Tùy biến tạo đối tượng bằng ObjectFactory

Khi đọc kết quả truy vấn, MyBatis cần tạo đối tượng Java trước khi gán các giá trị từ cột vào thuộc tính hoặc tập hợp các phần tử vào collection. `ObjectFactory` là điểm mở rộng phụ trách bước khởi tạo đó.

Trong phần lớn ứng dụng, factory mặc định đã đủ: tạo DTO bằng constructor phù hợp, tạo `ArrayList` cho `List`, rồi để cơ chế ánh xạ tiếp tục làm việc. Chỉ nên thay factory khi có một quy tắc khởi tạo dùng chung mà cấu hình `resultMap`, constructor hoặc thiết kế DTO chưa diễn đạt phù hợp.

Bài này trình bày phạm vi của `ObjectFactory`, cách mở rộng `DefaultObjectFactory`, giữ đúng constructor arguments và collection, cùng cách đăng ký và kiểm thử trong ứng dụng MyBatis hoặc Spring Boot.

## 1. Tạo đối tượng khác với ánh xạ dữ liệu

Xét truy vấn:

```sql
SELECT id, order_code
FROM purchase_order
WHERE id = #{id}
```

Và kiểu kết quả:

```java
public class OrderView {
    private Long id;
    private String orderCode;

    public OrderView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public void setOrderCode(String orderCode) {
        this.orderCode = orderCode;
    }
}
```

Với mapping theo thuộc tính, có thể hình dung luồng đơn giản:

```text
ResultSet
  -> MyBatis xác định kiểu kết quả
  -> ObjectFactory tạo OrderView
  -> MyBatis đọc cột bằng TypeHandler phù hợp
  -> MyBatis gán id và orderCode
  -> đưa đối tượng vào kết quả
```

`ObjectFactory` trả lời câu hỏi “tạo một đối tượng thuộc kiểu này như thế nào?”. Nó không tự quyết định `order_code` ánh xạ tới thuộc tính nào, không bind `#{id}` và không chọn TypeHandler cho cột.

Với mapping qua constructor, MyBatis đọc các giá trị cần thiết rồi truyền kiểu và giá trị constructor arguments cho factory. Luồng khởi tạo khác đi, nhưng trách nhiệm của factory vẫn là tạo đối tượng từ yêu cầu đã nhận.

## 2. Phân biệt với các điểm mở rộng khác

| Nhu cầu | Công cụ phù hợp để xem xét trước |
|---|---|
| Ánh xạ tên cột sang thuộc tính | `resultMap`, alias SQL hoặc cấu hình ánh xạ tên |
| Chuyển giá trị JDBC thành một kiểu Java | `TypeHandler` |
| Chọn constructor và ánh xạ tham số constructor | `<constructor>` trong `resultMap` hoặc cấu hình constructor mapping phù hợp |
| Tùy biến cách truy cập thuộc tính của đối tượng đặc biệt | `ObjectWrapperFactory` và `ObjectWrapper` |
| Chặn một số hoạt động thực thi MyBatis | Plugin `Interceptor` |
| Tùy biến cách khởi tạo DTO/collection | `ObjectFactory` |
| Cấp repository hoặc service cho nghiệp vụ | Cơ chế dependency injection của ứng dụng |

Nếu `orderCode` đang bị `null` do tên cột không khớp, thêm `ObjectFactory` không sửa được nguyên nhân. Nếu một cột JSON cần chuyển thành cấu trúc Java, `TypeHandler` thường là đúng tầng hơn.

Phân biệt này giúp tránh đưa SQL, truy cập database hoặc logic nghiệp vụ vào một factory vốn được gọi ở nhiều đường xử lý nội bộ.

## 3. Hợp đồng của ObjectFactory

Các phương thức chính của hợp đồng là:

```java
void setProperties(Properties properties);

<T> T create(Class<T> type);

<T> T create(
    Class<T> type,
    List<Class<?>> constructorArgTypes,
    List<Object> constructorArgs
);

<T> boolean isCollection(Class<T> type);
```

| Phương thức | Trách nhiệm |
|---|---|
| `setProperties` | Nhận cấu hình cho factory qua cơ chế hỗ trợ thuộc tính |
| `create(type)` | Tạo đối tượng khi lời gọi không truyền constructor arguments tường minh |
| `create(type, types, args)` | Tạo đối tượng với kiểu và giá trị constructor arguments đã xác định |
| `isCollection(type)` | Cho MyBatis biết kiểu có được xử lý như collection hay không |

Factory không nhận `ResultSet`, tên cột, statement ID, `SqlSession` hoặc `BoundSql` trong các phương thức này. Không thiết kế một quy tắc dựa vào “cột hiện tại” hoặc “mapper hiện tại” rồi giả định factory có sẵn những thông tin đó.

Kiểu trả về phải tương thích với `type` mà MyBatis yêu cầu. Khi được yêu cầu tạo `OrderView`, trả một đối tượng không liên quan rồi ép kiểu sẽ làm lỗi xuất hiện ở factory hoặc ở bước xử lý tiếp theo.

## 4. Vì sao nên kế thừa DefaultObjectFactory?

`DefaultObjectFactory` đã xử lý những công việc thường gặp:

- Chọn lớp triển khai cho một số interface quen thuộc.
- Tìm constructor theo yêu cầu khởi tạo.
- Truyền constructor arguments cho constructor đó.
- Xử lý việc truy cập constructor theo cơ chế reflection và quyền truy cập của môi trường chạy.
- Nhận diện các kiểu triển khai `Collection` theo hành vi mặc định.

Một số lựa chọn triển khai mặc định đáng biết:

| Kiểu được yêu cầu | Lớp triển khai mặc định thường dùng |
|---|---|
| `List` | `ArrayList` |
| `Collection` | `ArrayList` |
| `Map` | `HashMap` |
| `Set` | `HashSet` |
| `SortedSet` | `TreeSet` |

Đây không phải cơ chế tự tìm mọi implementation trong classpath. Một interface nghiệp vụ như `OrderProjection` không tự được ánh xạ sang `DefaultOrderProjection` chỉ vì hai kiểu cùng tồn tại.

Nếu chỉ cần bổ sung một hành vi nhỏ, kế thừa factory mặc định và chuyển tiếp phần còn lại bằng `super.create(...)` thường an toàn hơn tự viết toàn bộ reflection.

Việc kế thừa cũng không loại bỏ mọi ràng buộc constructor. Module Java, quyền truy cập và constructor thực tế vẫn phải cho phép MyBatis khởi tạo đối tượng.

## 5. Ví dụ: đặt metadata mặc định cho một nhóm DTO

Giả sử ứng dụng muốn đối tượng `OrderView` do MyBatis tạo có một nhãn kỹ thuật `creationSource`. Nhãn này chỉ mô tả đường khởi tạo, không phải dữ liệu nghiệp vụ hay bằng chứng audit từ database.

### 5.1. DTO có cả constructor rỗng và constructor nhận dữ liệu

```java
package example.mybatis.model;

public class OrderView {
    private Long id;
    private String orderCode;
    private String creationSource;

    public OrderView() {
    }

    public OrderView(Long id, String orderCode) {
        this.id = id;
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public void setOrderCode(String orderCode) {
        this.orderCode = orderCode;
    }

    public String getCreationSource() {
        return creationSource;
    }

    public void setCreationSource(String creationSource) {
        this.creationSource = creationSource;
    }
}
```

### 5.2. Factory mở rộng

```java
package example.mybatis.factory;

import java.util.List;
import java.util.Properties;

import example.mybatis.model.OrderView;
import org.apache.ibatis.reflection.factory.DefaultObjectFactory;

public final class OrderViewObjectFactory extends DefaultObjectFactory {
    private static final long serialVersionUID = 1L;

    // Thiết lập lúc khởi tạo cấu hình; không đổi theo request.
    private String creationSource = "mybatis";

    @Override
    public void setProperties(Properties properties) {
        super.setProperties(properties);

        String configuredSource = properties.getProperty(
            "creationSource", "mybatis"
        ).trim();
        if (configuredSource.isEmpty()) {
            throw new IllegalArgumentException(
                "creationSource không được rỗng"
            );
        }
        creationSource = configuredSource;
    }

    @Override
    public <T> T create(
        Class<T> type,
        List<Class<?>> constructorArgTypes,
        List<Object> constructorArgs
    ) {
        T instance = super.create(
            type, constructorArgTypes, constructorArgs
        );

        if (instance instanceof OrderView) {
            OrderView orderView = (OrderView) instance;
            orderView.setCreationSource(creationSource);
        }

        return instance;
    }
}
```

Trong `DefaultObjectFactory`, đường `create(type)` chuyển tiếp sang overload có constructor arguments. Vì vậy, ở ví dụ này chỉ cần override overload ba tham số để bổ sung hành vi cho cả hai cách gọi.

Điểm quan trọng là factory luôn chuyển tiếp nguyên `constructorArgTypes` và `constructorArgs`. Nó không thay một yêu cầu gọi constructor có tham số thành lời gọi constructor rỗng.

Điều kiện `instanceof OrderView` áp dụng cả với lớp con của `OrderView`. Nếu chỉ muốn đúng một kiểu, có thể kiểm tra `type == OrderView.class` theo chính sách cụ thể. Chọn phạm vi có chủ đích thay vì để điều kiện mở rộng ngoài ý muốn.

Factory cũng có thể được gọi để tạo list hoặc map. Với các kiểu đó, nhánh `OrderView` không chạy và hành vi mặc định được giữ nguyên.

### 5.3. Result map theo thuộc tính

```xml
<resultMap id="orderViewMap"
           type="example.mybatis.model.OrderView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="orderCode" column="order_code"/>
</resultMap>

<select id="findById" resultMap="orderViewMap">
  SELECT id, order_code
  FROM purchase_order
  WHERE id = #{id}
</select>
```

Ở đây, MyBatis tạo đối tượng, factory đặt `creationSource`, rồi mapper gán hai thuộc tính dữ liệu đã khai báo. `creationSource` không được ánh xạ từ kết quả SQL.

Nếu một mapping khác chủ động gán `creationSource`, hoặc auto-mapping tìm thấy cột tương ứng, giá trị sau đó có thể ghi đè giá trị do factory đặt. Giá trị khởi tạo không có ưu tiên cao hơn result mapping.

Không dùng cách đặt mặc định này để thay thế điều kiện tenant, kiểm soát truy cập hoặc dữ liệu audit đáng tin cậy. Đó là những yêu cầu cần nguồn dữ liệu và vòng đời rõ ràng hơn một nhãn trên DTO.

## 6. Giữ đúng đường tạo đối tượng qua constructor

Có thể ánh xạ chính DTO trên bằng constructor:

```xml
<resultMap id="orderViewConstructorMap"
           type="example.mybatis.model.OrderView"
           autoMapping="false">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="order_code" javaType="java.lang.String"/>
  </constructor>
</resultMap>

<select id="findByIdUsingConstructor"
        resultMap="orderViewConstructorMap">
  SELECT id, order_code
  FROM purchase_order
  WHERE id = #{id}
</select>
```

Với cấu hình này, factory nhận yêu cầu tương ứng về mặt ý nghĩa:

```java
create(
    OrderView.class,
    Arrays.<Class<?>>asList(Long.class, String.class),
    Arrays.<Object>asList(42L, "ORD-42")
);
```

Kết quả được tạo bằng constructor `OrderView(Long, String)`, rồi factory bổ sung `creationSource`.

Không viết factory như sau:

```java
// Sai: làm mất yêu cầu constructor mà MyBatis đã xác định.
return super.create(type, null, null);
```

Đoạn đó có thể hoạt động trong một bài kiểm tra chỉ dùng DTO có constructor rỗng, nhưng làm hỏng DTO bất biến hoặc mapper đã khai báo constructor mapping.

Kiểu của constructor cũng cần chính xác. `Long.class` và `long.class` là hai kiểu reflection khác nhau; không mặc định chúng luôn thay thế được nhau khi tìm constructor theo chữ ký. Khi dùng kiểu nguyên thủy trong mapping, chọn khai báo `javaType` tương ứng chính xác, chẳng hạn alias `_long` cho `long`.

Các giá trị `null` càng làm việc giữ danh sách kiểu quan trọng: chỉ nhìn `constructorArgs` không đủ để suy ra kiểu của một đối số đang `null`.

## 7. Đối tượng bất biến: bắt đầu từ mapping constructor

Với một kiểu bất biến:

```java
public final class OrderSnapshot {
    private final Long id;
    private final String orderCode;

    public OrderSnapshot(Long id, String orderCode) {
        this.id = id;
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }
}
```

Giải pháp đầu tiên là cấu hình constructor mapping phù hợp, không phải thêm factory để cố tạo một đối tượng rỗng rồi gán vào field `final`.

Factory không tự có các giá trị của hàng dữ liệu nếu MyBatis chưa cung cấp chúng qua constructor arguments. Nó cũng không bổ sung được một tham số nghiệp vụ bắt buộc chỉ bằng việc biết `Class<T>`.

Nếu cần dùng static factory hoặc builder, phải thiết kế rõ cách chuyển yêu cầu khởi tạo của MyBatis sang cách tạo đó, phạm vi kiểu được hỗ trợ và hành vi với mọi constructor mapping liên quan. Với DTO đơn giản, constructor tường minh thường dễ đọc và kiểm thử hơn.

Các kiểu record hoặc DTO nhiều constructor cũng cần kiểm tra quy tắc chọn constructor theo phiên bản và cấu hình MyBatis đang dùng. Không coi việc cài `ObjectFactory` là cách tự động giải quyết mọi trường hợp constructor mapping.

## 8. Tùy biến implementation của collection

Một nhu cầu khác là muốn những nơi yêu cầu `Set` sử dụng `LinkedHashSet` để giữ thứ tự chèn, thay vì hành vi mặc định của `HashSet`.

Có thể mở rộng điểm chọn implementation trong factory mặc định:

```java
package example.mybatis.factory;

import java.util.LinkedHashSet;
import java.util.Set;

import org.apache.ibatis.reflection.factory.DefaultObjectFactory;

public final class StableSetObjectFactory extends DefaultObjectFactory {
    private static final long serialVersionUID = 1L;

    @Override
    protected Class<?> resolveInterface(Class<?> type) {
        if (type == Set.class) {
            return LinkedHashSet.class;
        }
        return super.resolveInterface(type);
    }
}
```

Đặc điểm của cách này:

- Chỉ thay trường hợp yêu cầu đúng interface `Set`.
- Không ép mọi collection thành `LinkedHashSet`.
- Không đổi một yêu cầu tạo `TreeSet`, `List` hoặc lớp collection cụ thể thành kiểu không tương thích.
- Giữ các đường constructor và nhận diện collection còn lại theo factory mặc định.

Thứ tự chèn chỉ giữ thứ tự phần tử MyBatis đưa vào collection. Nếu cần thứ tự ổn định từ database, truy vấn vẫn cần `ORDER BY` phù hợp. `LinkedHashSet` không tạo ra một thứ tự nghiệp vụ mà SQL chưa quy định.

Set vẫn loại phần tử trùng theo `equals` và `hashCode`. Vì vậy, đổi implementation không sửa được lỗi định nghĩa equality của DTO.

Nếu cần cả metadata của `OrderView` và lựa chọn `LinkedHashSet`, phải gộp hai hành vi vào một implementation hoặc một thiết kế ủy quyền có chủ đích. Một `Configuration` giữ một `ObjectFactory`; đây không phải danh sách plugin để đăng ký nối tiếp nhiều factory độc lập.

## 9. Vì sao isCollection quan trọng?

MyBatis dùng thông tin collection ở nhiều đường xử lý, chẳng hạn nhận diện kiểu trả về nhiều phần tử hoặc khởi tạo thuộc tính collection của kết quả lồng nhau.

Ví dụ:

```java
public interface OrderMapper {
    Set<OrderView> findAll();
}
```

Việc trả `Set` có thể cần một bước chuyển kết quả nhiều phần tử sang kiểu collection được khai báo. Các nested collection trong `resultMap` cũng có nhu cầu tạo và bổ sung phần tử.

Nếu tự triển khai `ObjectFactory` rồi luôn trả `false` từ `isCollection`, MyBatis có thể không nhận diện đúng các kiểu mà ứng dụng muốn xử lý như collection.

Ngược lại, trả `true` cho một lớp bất kỳ không biến lớp đó thành collection đầy đủ. Các thao tác thêm phần tử, truy cập thông qua `MetaObject` và những đường xử lý liên quan vẫn phải được hỗ trợ.

Do đó:

- Khi chỉ bổ sung khởi tạo cho DTO hoặc đổi implementation của `Set`, thường giữ `isCollection` của `DefaultObjectFactory`.
- Khi hỗ trợ một cấu trúc dữ liệu đặc biệt, kiểm tra đồng thời cơ chế khởi tạo, nhận diện collection và truy cập/thêm phần tử.
- Không xử lý `Map` như một `Collection` chỉ vì cả hai đều chứa nhiều giá trị; MyBatis có các contract khác nhau cho chúng.

## 10. Ánh xạ interface nghiệp vụ cần thiết kế đầy đủ

Giả sử có:

```java
public interface OrderProjection {
    Long getId();
    String getOrderCode();
}
```

Và `DefaultOrderProjection` là lớp triển khai. Factory có thể được mở rộng để chọn implementation tương thích, nhưng tạo được đối tượng mới chỉ là một phần yêu cầu.

Cần xác định thêm:

1. MyBatis dùng kiểu nào để suy luận thuộc tính, setter hoặc constructor trước và sau khởi tạo?
2. Interface và implementation có đủ hợp đồng để mapping đã khai báo hoạt động không?
3. Constructor arguments dành cho kiểu yêu cầu có phù hợp implementation không?
4. Khi có lazy loading hoặc proxy khác, các ràng buộc kiểu còn được đáp ứng không?

Nếu không có yêu cầu mạnh phải giữ result type là interface, đặt `resultMap` trỏ thẳng tới DTO triển khai thường dễ hiểu hơn. Không giả định chỉ override `resolveInterface` là mọi trường hợp mapping interface sẽ tự hoạt động.

Tương tự, trả một lớp con thay cho lớp được yêu cầu phải giữ tương thích kiểu, constructor và hành vi thuộc tính. Factory không phải nơi tùy ý thay mô hình dữ liệu mà mapper đang dựa vào.

## 11. Đăng ký bằng cấu hình XML

Đặt `objectFactory` trong vị trí phù hợp của cấu hình MyBatis:

```xml
<configuration>
  <properties resource="database.properties"/>

  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>

  <objectFactory type="example.mybatis.factory.OrderViewObjectFactory">
    <property name="creationSource" value="order-query"/>
  </objectFactory>

  <!-- environments, mappers và các phần khác theo cấu hình ứng dụng -->
</configuration>
```

Đây là phần cấu hình minh họa cho factory; ứng dụng vẫn cần môi trường kết nối và mapper hợp lệ. Nếu dùng XML cấu hình theo DTD của MyBatis, thứ tự các phần tử phải tuân theo cấu trúc được hỗ trợ.

Cơ chế cấu hình XML sẽ khởi tạo factory và truyền các property tương ứng. Vì vậy, class cần đáp ứng cách khởi tạo của cơ chế này, thường là có constructor không tham số có thể truy cập.

Thuộc tính `creationSource` trong ví dụ là quy ước của factory do ứng dụng viết, không phải một setting có sẵn của MyBatis.

## 12. Đăng ký bằng Java và khi tích hợp Spring Boot

### 12.1. Cấu hình Java

Nếu ứng dụng xây `Configuration` trực tiếp, hãy tạo và cấu hình factory trước khi xây `SqlSessionFactory`:

```java
Properties properties = new Properties();
properties.setProperty("creationSource", "order-query");

OrderViewObjectFactory objectFactory = new OrderViewObjectFactory();
objectFactory.setProperties(properties);

// environment đã chứa DataSource và TransactionFactory phù hợp.
Configuration configuration = new Configuration(environment);
configuration.setObjectFactory(objectFactory);
configuration.addMapper(OrderMapper.class);

SqlSessionFactory sqlSessionFactory =
    new SqlSessionFactoryBuilder().build(configuration);
```

Khi tự tạo instance bằng Java, không có lý do để cho rằng property sẽ tự đến `setProperties`. Đoạn khởi tạo ứng dụng phải cung cấp chúng như ví dụ hoặc qua API cấu hình riêng do factory thiết kế.

Cài factory trước khi các thành phần sử dụng cấu hình được khởi tạo và trước khi factory phục vụ session. Không thay `ObjectFactory` giữa các request để đổi hành vi theo người dùng.

### 12.2. MyBatis-Spring và Spring Boot

Nếu ứng dụng cấu hình `SqlSessionFactoryBean` trực tiếp, bean đó có điểm đặt factory:

```java
// Một phần của cấu hình factory đã có DataSource và mapper resources.
factoryBean.setObjectFactory(objectFactory);
```

Đối với cấu hình tự động trong Spring Boot, cần dùng điểm tùy biến mà integration và phiên bản ứng dụng hỗ trợ, hoặc dùng cấu hình XML được integration nạp. Một bean `ObjectFactory` được khai báo trong Spring chỉ có tác dụng khi quá trình xây `SqlSessionFactory` thật sự sử dụng bean đó.

Không tạo thêm một `SqlSessionFactory` chỉ để thử factory mà quên mapper đang gắn với factory cũ. Hãy kiểm tra cấu hình cuối:

```java
ObjectFactory actualFactory =
    sqlSessionFactory.getConfiguration().getObjectFactory();

System.out.println(actualFactory.getClass().getName());
```

Với nhiều datasource/factory, kiểm tra từng factory. `ObjectFactory` thuộc `Configuration`, không tự lan sang mọi nguồn dữ liệu trong ứng dụng.

## 13. ObjectFactory không phải bộ lấy bean nghiệp vụ

Một cách triển khai dễ gây lỗi là:

```java
// Không dùng như quy tắc chung để tạo đối tượng kết quả.
return applicationContext.getBean(type);
```

Nếu bean của kiểu đó có scope singleton, nhiều hàng có thể nhận cùng một instance. Mapping hàng sau ghi đè thuộc tính của hàng trước; danh sách kết quả có thể chứa nhiều tham chiếu tới cùng đối tượng đã bị thay đổi.

Ngay cả với prototype bean, vẫn cần giải quyết constructor arguments từ MyBatis, phạm vi kiểu được phép lấy bean, chi phí tạo bean và vòng đời tài nguyên. Đưa DI vào factory không tự biến entity/DTO thành service được thiết kế đúng.

Có thể để chính instance `ObjectFactory` được Spring quản lý nhằm nhận cấu hình hoặc một phụ thuộc nhẹ phù hợp. Điều đó khác với việc yêu cầu mọi đối tượng kết quả của SQL đều là bean Spring.

Đối tượng kết quả nên mang dữ liệu của lần ánh xạ. Không tiêm repository hoặc gọi service từ constructor DTO chỉ vì factory có khả năng truy cập container.

## 14. Vòng đời, đồng thời và trạng thái dùng chung

Một `ObjectFactory` trong `Configuration` có thể được nhiều session và nhiều thread sử dụng. Thiết kế an toàn thường có:

- Cấu hình được xác định lúc khởi tạo và không thay theo request.
- Dữ liệu của một lần tạo nằm trong biến cục bộ.
- Mỗi yêu cầu tạo DTO thông thường nhận một instance mới.
- Không lưu `ResultSet`, `Connection`, tenant hiện tại hoặc đối tượng đang được ánh xạ vào field dùng chung.

Không cache một instance DTO rồi trả lại cho những lần `create` tiếp theo để giảm cấp phát. DTO có thể đang được mapper gán thuộc tính; chia sẻ nó tạo lỗi trộn dữ liệu và race condition.

Đối với list, set hoặc map kết quả, việc trả một collection mutable dùng chung cũng gây lỗi tương tự. Trạng thái của truy vấn trước có thể xuất hiện trong kết quả truy vấn sau.

Nếu cần đếm số lần tạo cho mục đích đo đạc, phải dùng cơ chế an toàn luồng và hiểu đúng ý nghĩa số đo. Số lần gọi factory không bằng số hàng database hoặc số entity nghiệp vụ: có thể có collection được tạo, parent được gộp trong nested mapping, đối tượng bị loại sau xử lý hoặc đường trả về scalar không cần tạo DTO.

## 15. Những việc không nên làm trong create

### 15.1. Không truy vấn database để bổ sung dữ liệu

Nếu mỗi lần tạo `OrderView` lại gọi mapper lấy cấu hình, luồng có thể gây N+1, gọi lồng hoặc đệ quy khi mapper phụ lại cần factory tạo kết quả.

Những truy vấn phụ đó còn làm rối giao dịch và kéo dài thời gian mapping. Nếu dữ liệu bổ sung thuộc kết quả, đưa nó vào truy vấn, mapping quan hệ hoặc tầng service với kế hoạch truy cập dữ liệu rõ ràng.

### 15.2. Không sở hữu transaction hoặc connection

Factory không nhận quyền commit, rollback hoặc đóng connection. Nó không phải ranh giới giao dịch. Một đối tượng được tạo thành công không có nghĩa truy vấn, service hoặc giao dịch đã thành công.

### 15.3. Không coi constructor là nơi xử lý nghiệp vụ

Constructor có thể kiểm tra invariant của kiểu dữ liệu, nhưng không nên gửi email, phát sự kiện ra ngoài hoặc ghi audit chỉ vì một hàng được đọc từ database.

MyBatis có thể khởi tạo đối tượng ở những đường nội bộ không tương ứng một đối một với kết quả cuối. Side effect trong quá trình tạo làm việc đọc dữ liệu khó dự đoán và khó kiểm thử.

### 15.4. Không sửa dữ liệu dùng chung của cấu hình

Factory không nên thay `MappedStatement`, result map hoặc các thiết lập global theo kiểu đang tạo. Những cấu trúc cấu hình đó phục vụ nhiều lời gọi, trong khi một lần tạo đối tượng chỉ nên giải quyết yêu cầu khởi tạo hiện tại.

## 16. Kiểm thử factory theo hai mức

### 16.1. Kiểm thử khởi tạo độc lập

Với factory ví dụ, có thể xác nhận:

```java
OrderViewObjectFactory factory = new OrderViewObjectFactory();
Properties properties = new Properties();
properties.setProperty("creationSource", "test-mybatis");
factory.setProperties(properties);

OrderView first = factory.create(OrderView.class);
OrderView second = factory.create(OrderView.class);

// Kiểm tra bằng assertion của framework kiểm thử đang dùng:
// first khác tham chiếu second.
// Cả hai có creationSource = "test-mybatis".

OrderView constructorCreated = factory.create(
    OrderView.class,
    Arrays.<Class<?>>asList(Long.class, String.class),
    Arrays.<Object>asList(42L, "ORD-42")
);

// constructorCreated.id = 42L.
// constructorCreated.orderCode = "ORD-42".
// constructorCreated.creationSource = "test-mybatis".
```

Cũng cần kiểm tra một kiểu ngoài phạm vi, chẳng hạn `List.class`, để chứng minh factory vẫn giữ hành vi mặc định. Với factory tùy biến Set, kiểm tra kiểu trả về, thứ tự chèn và việc không thay đổi yêu cầu tạo `List` hoặc collection cụ thể khác.

Dùng trường hợp constructor argument chứa `null` để xác nhận factory không tự suy kiểu từ giá trị rồi làm hỏng yêu cầu constructor ban đầu.

### 16.2. Kiểm thử với mapper thật

Khởi tạo `SqlSessionFactory` thật cùng database kiểm thử phù hợp và chạy mapper. Các điểm cần đối chiếu:

| Tình huống | Điều cần xác nhận |
|---|---|
| Mapping theo setter | Dữ liệu cột đúng và metadata khởi tạo còn đúng theo mapping |
| Mapping theo constructor | Constructor arguments được giữ nguyên |
| Nhiều hàng | Các DTO có tham chiếu độc lập, không bị ghi đè chéo |
| Nested collection | Parent/child và collection được tạo đúng |
| Kiểu scalar | Không giả định factory DTO được gọi cho mọi giá trị trả về |
| Kiểu trả về Set | Implementation và equality cho kết quả đúng như thiết kế |
| Kiểu ngoài phạm vi tùy biến | Hành vi mặc định không bị phá |
| Lỗi constructor | Lỗi lộ rõ, không bị đổi thành kết quả null ngoài ý muốn |
| Nhiều thread | Không trộn dữ liệu hoặc cấu hình theo request |
| Nhiều factory | Chỉ factory được cấu hình sử dụng implementation mong muốn |

Nếu ứng dụng dùng lazy loading, cursor hoặc các kiểu kết quả đặc biệt, bổ sung đường kiểm thử tương ứng. Tạo được DTO trực tiếp trong unit test chưa chứng minh toàn bộ quá trình ánh xạ và vòng đời kết quả đều đúng.

## 17. Chẩn đoán lỗi thường gặp

| Biểu hiện | Nguyên nhân cần kiểm tra |
|---|---|
| Factory tùy biến không được gọi | Đăng ký nhầm factory, XML không được nạp hoặc đường kết quả không cần tạo DTO đó |
| Thiếu constructor rỗng | Mapping đang yêu cầu tạo không tham số trong khi kiểu chỉ có constructor có tham số |
| Không tìm thấy constructor có tham số | Sai danh sách kiểu, nhầm primitive/wrapper hoặc factory bỏ qua constructor arguments |
| Thuộc tính vẫn null | Mapping/TypeHandler sai, không phải chỉ do khởi tạo |
| Giá trị mặc định bị đổi | Result mapping hoặc auto-mapping gán lại thuộc tính sau khi tạo |
| Nhiều phần tử có cùng dữ liệu cuối | Factory trả lại cùng một instance mutable hoặc singleton bean |
| Nested collection không hoạt động | `isCollection`, implementation hoặc cơ chế thêm phần tử không phù hợp |
| Tạo interface bị lỗi | Chưa có implementation được chọn hoặc mapping không đáp ứng hợp đồng của interface |
| Lỗi chỉ xuất hiện đồng thời | Field dùng chung chứa trạng thái từng lời gọi |
| Đọc dữ liệu rất chậm | Constructor/factory làm IO, gọi mapper hoặc thực hiện công việc nặng |

Khi điều tra, bắt đầu bằng lớp factory thực tế trong `Configuration`, kiểu mà `create` nhận và hai danh sách constructor arguments. Không log toàn bộ giá trị constructor nếu chúng có dữ liệu nhạy cảm; tên kiểu và thông tin vị trí thường đã đủ để khoanh vùng chữ ký không khớp.

## 18. Cách chọn một giải pháp vừa đủ

Dùng factory mặc định khi DTO và collection đã có cách khởi tạo bình thường. Dùng constructor mapping cho đối tượng bất biến. Dùng TypeHandler cho chuyển đổi giá trị cột. Chỉ mở rộng `ObjectFactory` khi vấn đề thật sự nằm ở cách tạo đối tượng.

Khi cần mở rộng, bắt đầu từ `DefaultObjectFactory`, giới hạn đúng nhóm kiểu, giữ nguyên constructor arguments và chuyển tiếp những trường hợp còn lại. Cấu hình một lần trước khi phục vụ session, kiểm tra bằng mapper thật và giữ bước tạo đối tượng gọn, không có side effect nghiệp vụ.