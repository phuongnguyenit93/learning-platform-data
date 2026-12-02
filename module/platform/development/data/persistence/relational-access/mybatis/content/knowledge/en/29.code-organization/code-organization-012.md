# Tránh giả định MyBatis-Plus hoặc tiện ích bên ngoài là khả năng của lõi

Một dự án có thể dùng MyBatis cùng Spring Boot, MyBatis-Plus, PageHelper, MyBatis Generator và nhiều tiện ích nội bộ. Các thành phần cùng xuất hiện trên đường truy cập dữ liệu nên người đọc dễ nghĩ tất cả API đều là khả năng sẵn có của MyBatis.

Sự nhầm lẫn này ảnh hưởng trực tiếp đến tổ chức mã: một module được giới thiệu là dùng MyBatis thuần nhưng lại yêu cầu `BaseMapper`, một DTO API phụ thuộc kiểu phân trang của plugin, hoặc một câu SQL tự viết được cho là tự động có điều kiện xóa mềm. Để giữ chủ động với SQL và mapping, cần biết tính năng đến từ thành phần nào, cần cấu hình gì và có phạm vi tác động đến đâu.

## 1. MyBatis là lõi; hệ sinh thái bổ sung các vai trò khác

MyBatis lõi cung cấp các khái niệm như:

- `SqlSessionFactory`, `SqlSession`, executor và mapped statement.
- Mapper interface liên kết với SQL XML hoặc annotation.
- Binding tham số qua `#{...}`, named parameters và các quy tắc liên quan.
- SQL động XML như `<if>`, `<foreach>`, `<where>`, `<set>`, `<choose>`.
- `resultMap`, association, collection và ánh xạ kết quả.
- `TypeHandler`, plugin `Interceptor`, `LanguageDriver`.
- Local cache và second-level cache theo cấu hình MyBatis.
- Giao dịch qua cơ chế transaction được cấu hình và các thao tác session tương ứng.

Các khả năng đó không tự đồng nghĩa MyBatis có một lớp CRUD generic cho mọi entity, tự viết SQL phân trang theo mọi database, tự thêm tenant, tự cấu hình Spring transaction hoặc tự sinh Java model từ bảng.

Những chức năng bổ sung có thể được cung cấp bởi thư viện khác hoặc bằng mã tự viết. Việc một khả năng không nằm trong lõi không làm nó kém giá trị; điều cần thiết là nhận diện đúng dependency và hợp đồng của nó.

## 2. Bản đồ các thành phần thường gặp

| Thành phần | Vai trò chính | Ví dụ nhận diện |
|---|---|---|
| MyBatis lõi | Thực thi SQL và mapping | `org.apache.ibatis.session.SqlSession`, `org.apache.ibatis.annotations.Select` |
| MyBatis-Spring | Tích hợp MyBatis với Spring | `SqlSessionTemplate`, `@MapperScan`, tham gia giao dịch Spring theo cấu hình |
| MyBatis Spring Boot starter | Hỗ trợ cấu hình trong Spring Boot | Auto-configuration và cấu hình `mybatis.*` phù hợp phiên bản tích hợp |
| MyBatis-Plus | Mở rộng MyBatis với CRUD, wrapper và các tiện ích khác | `BaseMapper`, `LambdaQueryWrapper`, các annotation `com.baomidou...` |
| PageHelper | Cơ chế hỗ trợ phân trang qua tích hợp/plugin | `com.github.pagehelper.PageHelper` |
| MyBatis Generator | Sinh mã từ metadata database | Model, Mapper, XML hoặc loại đầu ra theo target runtime |
| MyBatis Dynamic SQL | Thư viện riêng để dựng SQL bằng DSL Java | API trong `org.mybatis.dynamic.sql` |
| Tiện ích của dự án | Quy ước và hành vi do nhóm tự xây | `TenantContext`, `BaseRepository`, wrapper hoặc interceptor nội bộ |

MyBatis Generator và MyBatis Dynamic SQL thuộc hệ sinh thái MyBatis nhưng vẫn là thành phần riêng cần được chọn và cấu hình. “Cùng hệ sinh thái” không có nghĩa các API đó có sẵn khi chỉ khai báo dependency lõi.

MyBatis lõi cũng có một số API dựng SQL bằng Java, chẳng hạn `org.apache.ibatis.jdbc.SQL`, cùng cơ chế SQL provider. Không nên gọi mọi hình thức dựng SQL bằng Java là MyBatis Dynamic SQL; cần xem đúng API đang dùng.

## 3. Nhìn import trước khi kết luận về tính năng

Ví dụ mapper thuần:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface OrderMapper {
    @Select("SELECT id FROM orders WHERE status = #{status}")
    java.util.List<Long> findIdsByStatus(@Param("status") String status);
}
```

SQL của phương thức được khai báo rõ. MyBatis biết statement nào tương ứng với lời gọi đó.

Một ví dụ khác:

```java
import com.baomidou.mybatisplus.core.mapper.BaseMapper;

public interface OrderPlusMapper extends BaseMapper<OrderEntity> {
}
```

`BaseMapper` ở đây là API của MyBatis-Plus. Lớp generic này không phải một interface CRUD trong MyBatis lõi mà mọi mapper đều có thể kế thừa sau khi chỉ thêm `org.mybatis:mybatis`.

Ngay cả khi dự án compile được do một dependency bắc cầu cung cấp class, vẫn cần cấu hình runtime phù hợp để các statement được mở rộng hoạt động. Thêm một import không tự cấu hình toàn bộ cơ chế tích hợp.

### Import là dấu hiệu, artifact là bằng chứng đầy đủ hơn

| Import hoặc API | Nguồn cần kiểm tra |
|---|---|
| `org.apache.ibatis.annotations.Mapper` | MyBatis lõi |
| `org.mybatis.spring.annotation.MapperScan` | MyBatis-Spring |
| `org.springframework.transaction.annotation.Transactional` | Spring transaction |
| `com.baomidou.mybatisplus.core.mapper.BaseMapper` | MyBatis-Plus |
| `com.baomidou.mybatisplus.annotation.TableName` | MyBatis-Plus |
| `com.github.pagehelper.PageHelper` | PageHelper |
| `org.mybatis.dynamic.sql...` | MyBatis Dynamic SQL |

Tên package là cách tìm nhanh, nhưng để kết luận dependency thực tế cần xem artifact được resolve và phiên bản của nó. Một class được kéo vào qua starter hoặc dependency bắc cầu vẫn có nguồn sở hữu riêng.

## 4. Ví dụ CRUD của MyBatis-Plus cần được gọi đúng tên

Một entity minh họa:

```java
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;

@TableName("orders")
public class OrderEntity {
    @TableId
    private Long id;
    private String status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

Mapper:

```java
import com.baomidou.mybatisplus.core.mapper.BaseMapper;

public interface OrderPlusMapper extends BaseMapper<OrderEntity> {
}
```

Tạo điều kiện bằng wrapper:

```java
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;

LambdaQueryWrapper<OrderEntity> condition =
    new LambdaQueryWrapper<OrderEntity>()
        .eq(OrderEntity::getStatus, "OPEN");

java.util.List<OrderEntity> rows = mapper.selectList(condition);
```

Đây là cách dùng MyBatis-Plus. Generic CRUD, metadata entity và wrapper thuộc lớp mở rộng đó. Chúng không phải cú pháp thay thế có sẵn trong mapper XML của MyBatis lõi.

Ví dụ chỉ mô tả điều kiện trạng thái, không đại diện cho mọi điều kiện nghiệp vụ của một hệ thống đa tenant. Dự án vẫn phải xác định tenant, quyền truy cập, xóa mềm và giới hạn truy vấn theo hợp đồng thực tế.

Nếu chuyển đoạn mã sang một module chỉ có MyBatis lõi, cần thay wrapper và generic CRUD bằng SQL hoặc một cơ chế dựng SQL khác được module đó sử dụng. Không thể chỉ đổi tên dependency rồi giữ nguyên mọi API.

## 5. Phân trang: RowBounds, SQL tự viết và plugin là ba lựa chọn khác nhau

### RowBounds là khái niệm của lõi

`RowBounds` có trong MyBatis, nhưng không nên mặc định nó sẽ chuyển mọi câu SELECT thành SQL phân trang vật lý đúng dialect. Cơ chế giới hạn ở tầng MyBatis/JDBC và khả năng driver có thể khác với một câu SQL có `LIMIT/OFFSET` hoặc cú pháp tương ứng.

Một plugin có thể can thiệp để tạo phân trang vật lý, nhưng đó là hành vi của plugin và cấu hình thực tế, không phải bảo đảm chung chỉ vì phương thức nhận `RowBounds`.

### SQL phân trang có thể viết bằng MyBatis thuần

Ví dụ cho PostgreSQL:

```java
public interface OrderSearchMapper {
    java.util.List<OrderRow> search(
        @org.apache.ibatis.annotations.Param("status") String status,
        @org.apache.ibatis.annotations.Param("limit") int limit,
        @org.apache.ibatis.annotations.Param("offset") long offset
    );
}
```

```xml
<mapper namespace="com.example.OrderSearchMapper">
  <resultMap id="orderRow" type="com.example.OrderRow">
    <id property="id" column="id"/>
    <result property="status" column="status"/>
  </resultMap>

  <select id="search" resultMap="orderRow">
    SELECT id, status
    FROM orders
    <where>
      <if test="status != null">
        status = #{status}
      </if>
    </where>
    ORDER BY id DESC
    LIMIT #{limit} OFFSET #{offset}
  </select>
</mapper>
```

Interface trong ví dụ thuộc package `com.example`; DTO `OrderRow` có các thuộc tính tương ứng. Giá trị limit và offset cần được kiểm tra trước khi gọi.

Ở đây SQL vật lý được lập trình viên viết trực tiếp. Không có một đối tượng page tự biết tổng số bản ghi; nếu use case cần tổng, cần thêm truy vấn đếm hoặc một thiết kế khác phù hợp.

### PageHelper và phân trang MyBatis-Plus là phần mở rộng

Nếu thấy `PageHelper.startPage(...)`, hãy tìm dependency và cấu hình PageHelper. Nếu thấy `Page`, `IPage` hoặc interceptor phân trang của MyBatis-Plus, hãy xác định đúng lớp và cấu hình của MyBatis-Plus.

Không cài đồng thời nhiều cơ chế phân trang lên cùng đường truy vấn mà không kiểm chứng thứ tự và phạm vi. Việc một plugin thêm phân trang rồi SQL lại có phân trang sẵn có thể gây biến đổi ngoài mong muốn.

## 6. Những tính năng thường bị gán nhầm cho lõi

| Tính năng được nhắc tới | Điều cần xác định trước khi dùng |
|---|---|
| “Mapper có sẵn insert/update/delete cho entity” | Do generic mapper nào cung cấp, cấu hình metadata ra sao |
| “Tự thêm điều kiện tenant” | Plugin hoặc SQL nào thực hiện; đường nào được bao phủ |
| “Tự xóa mềm” | Annotation/cấu hình của tiện ích nào; SQL tự viết có áp dụng không |
| “Tự optimistic locking bằng version” | Cơ chế nào thêm điều kiện và tăng version; method nào được hỗ trợ |
| “Tự điền createdAt, updatedAt” | Java-side fill handler, database default, trigger hay mã ứng dụng |
| “Tự sinh ID” | JDBC generated key, `selectKey`, database sequence hay bộ sinh ID ứng dụng |
| “Tự tạo schema từ entity” | Công cụ nào thực hiện; MyBatis mapping không tự là migration |
| “Cache sẵn dùng Redis” | Cache adapter và cấu hình nào; lõi không tự chọn Redis |
| “Có transaction nhờ BaseMapper” | Transaction manager và ranh giới service thực tế là gì |

Không chỉ hỏi “có tính năng không”. Cần hỏi thêm “tính năng này áp dụng ở đâu và khi nào không áp dụng”.

## 7. Annotation mở rộng không bảo đảm mọi SQL tự viết được biến đổi

### Xóa mềm

Một annotation hoặc cấu hình xóa mềm của MyBatis-Plus có thể tác động tới các thao tác được cơ chế đó quản lý. Không suy luận rằng một câu XML tự viết bất kỳ sẽ luôn tự có:

```sql
AND deleted = 0
```

Tùy loại thao tác và cách tích hợp, custom SQL có thể cần biểu diễn điều kiện rõ ràng. Hợp đồng cần được xác minh bằng SQL cuối cùng và kết quả trả về.

### Optimistic locking

Có field version không tự ngăn lost update. Cần một cơ chế thực sự tạo điều kiện expected version, cập nhật version và diễn giải kết quả. Các plugin có thể chỉ hỗ trợ một số dạng method, tham số hoặc câu lệnh theo phiên bản.

Nếu custom SQL không nằm trong phạm vi hỗ trợ, cần viết và kiểm tra điều kiện đó. Không dựa vào tên annotation để kết luận mọi câu UPDATE đều an toàn trước cạnh tranh đồng thời.

### Tự động điền field

Một handler điền thời gian ở phía Java khác với `DEFAULT` hoặc trigger ở database. Nó có thể không chạy cho một đường ghi dữ liệu khác, một câu SQL đặc thù hoặc một ứng dụng ngoài hệ thống.

Phải biết nguồn nào là chuẩn cho giá trị và những writer nào tuân theo quy ước đó.

### Tenant và cache

Một plugin thêm tenant không tự được chứng minh đúng với cache chỉ vì SQL lúc cache miss đã có điều kiện. Cần xác minh thời điểm biến đổi, tham số và cache key. Các tác nhân dùng SQL thô hoặc datasource khác cũng có thể nằm ngoài phạm vi plugin.

Các vấn đề này thuộc hợp đồng của phần mở rộng và cách dự án sử dụng nó; chúng không được giải quyết chỉ bằng việc gọi mọi thành phần là MyBatis.

## 8. Spring integration là một ranh giới khác

Một method có `@Transactional` dùng khả năng quản lý giao dịch của Spring theo cấu hình. MyBatis-Spring giúp session và các thao tác MyBatis tham gia phù hợp vào môi trường đó.

Phân biệt:

```text
MyBatis lõi:
    có session, executor và cơ chế transaction được cấu hình.

MyBatis-Spring:
    tích hợp mapper/session với Spring và giao dịch Spring.

Spring Boot starter:
    hỗ trợ cấu hình tích hợp trong ứng dụng Spring Boot.

MyBatis-Plus:
    thêm các khả năng truy cập dữ liệu và tiện ích theo cấu hình.
```

Kế thừa `BaseMapper` không tự thiết lập một giao dịch use case kéo dài qua nhiều thao tác. Ranh giới commit/rollback vẫn cần được xác định trong service và transaction manager phù hợp.

Khi có nhiều `SqlSessionFactory`, mapper và plugin phải gắn với đúng factory. Thấy class interceptor trong dependency tree không chứng minh nó đã được đăng ký vào factory mà use case đang dùng.

## 9. Tổ chức mã để dependency mở rộng có phạm vi rõ

Nếu miền nghiệp vụ không cần biết MyBatis-Plus hoặc PageHelper, có thể giữ chúng ở adapter persistence:

```text
order/
├── domain/
│   ├── Order.java
│   └── OrderRepository.java
├── application/
│   └── OrderService.java
└── persistence/
    └── mybatisplus/
        ├── OrderEntity.java
        ├── OrderPlusMapper.java
        └── MyBatisPlusOrderRepository.java
```

Nếu chỉ dùng MyBatis lõi, package có thể là `persistence/mybatis`. Tên package không phải yêu cầu kỹ thuật; nó giúp người đọc nhận ra implementation và dependency được chọn.

Không cần tạo cả hai implementation nếu dự án chỉ có một lựa chọn. Tách adapter có ích khi nó giữ một hợp đồng thực sự; không cần bọc lại mọi phương thức chỉ để thêm tên lớp.

### Đừng để kiểu page của tiện ích lan ra ngoài ý muốn

Nếu API công khai hoặc domain contract trả trực tiếp `IPage` hoặc một kiểu page của plugin, các bên phụ thuộc vào thư viện đó. Điều này có thể chấp nhận được trong ứng dụng nội bộ, nhưng cần là quyết định có chủ ý.

Một hợp đồng riêng có thể chỉ chứa dữ liệu cần thiết:

```java
public record PageResult<T>(
    java.util.List<T> items,
    long total,
    int page,
    int size
) {
}
```

Adapter chuyển kết quả từ tiện ích sang hợp đồng này. Ví dụ yêu cầu Java 17; dự án Java cũ có thể dùng class thông thường.

Chỉ dùng `total` nếu use case thực sự cần và có cách tính đúng. Một hợp đồng “còn trang tiếp theo hay không” có thể phù hợp hơn nếu không muốn chạy query đếm.

## 10. Cách đọc một dự án để xác định khả năng thực tế

### Bước 1: kiểm tra dependency đã resolve

Xem build file và cây dependency để biết:

- Có `org.mybatis:mybatis` ở phiên bản nào.
- Có MyBatis-Spring hoặc Spring Boot starter nào.
- Có MyBatis-Plus, PageHelper hoặc generic mapper khác không.
- Có dependency bắc cầu hoặc phiên bản bị ghi đè không.

Không đoán theo tên repository hoặc README cũ. Một starter có thể mang theo các thành phần khác, và runtime classpath mới quyết định class nào thực sự được dùng.

### Bước 2: kiểm tra import và kiểu được mở rộng

Tìm `BaseMapper`, wrapper, page, annotation entity và các lớp cấu hình. Với một class tên `BaseRepository`, mở đúng định nghĩa của dự án: tên đó không chứng minh nó thuộc MyBatis hoặc bất kỳ thư viện nào.

### Bước 3: kiểm tra cấu hình runtime

Xác định factory nào quản lý mapper, interceptor nào được đăng ký, thứ tự của chúng, cấu hình driver và cấu hình cache. Một dependency hiện diện nhưng chưa được gắn vào runtime có thể không tạo tác động nào.

### Bước 4: kiểm tra SQL cuối và hành vi

Dùng môi trường kiểm thử để quan sát câu SQL, giá trị bind phù hợp và kết quả. Kiểm tra các đường quan trọng như generic CRUD, custom XML, batch, cache hit và giao dịch.

Log SQL giúp hiểu một lần thực thi, nhưng không chứng minh tất cả đường gọi khác cũng có cùng hành vi. Đặc biệt, cache hit có thể không gửi SQL mới xuống JDBC.

### Bước 5: ghi nhận nguồn và điều kiện của tính năng

Một mô tả hữu ích có dạng:

```text
Phân trang vật lý của màn hình tìm đơn hàng:
- Được cung cấp bởi cơ chế X.
- Được gắn vào SqlSessionFactory Y.
- Áp dụng cho nhóm mapper Z.
- Custom SQL loại W cần xử lý riêng.
```

Mô tả này có ích hơn câu “MyBatis có phân trang tự động”.

## 11. Khi dùng tài liệu hoặc ví dụ bên ngoài

Trước khi chép một đoạn mã, kiểm tra:

1. Ví dụ dùng thư viện và target runtime nào.
2. Import đầy đủ của các kiểu như `Mapper`, `Page`, `QueryWrapper`.
3. Cấu hình nào đã bị lược bỏ vì người viết giả định sẵn có.
4. Phiên bản của thư viện có tương thích với môi trường dự án không.
5. Ví dụ có dùng plugin nội bộ hoặc base class riêng không.
6. Hành vi có giới hạn với custom SQL, database dialect hoặc method cụ thể không.

Không ghép tùy ý nhiều starter và tự ghi đè các phiên bản nền chỉ để giải quyết một class bị thiếu. Trước hết cần chọn bộ tích hợp phù hợp và xem thành phần nào đã được starter cung cấp.

Khi nâng cấp, kiểm chứng dựa trên API và hợp đồng của phiên bản đang dùng. Tên tính năng giống nhau không bảo đảm mọi chi tiết về dependency, phương thức và cấu hình giữ nguyên giữa các phiên bản.

## 12. Kiểm thử tại đúng ranh giới của phần mở rộng

| Tuyên bố của ứng dụng | Điều nên được kiểm chứng |
|---|---|
| Mọi truy vấn nghiệp vụ có tenant | Các nhóm mapper và custom SQL trong phạm vi, cache, đường ghi/đọc liên quan |
| Xóa mềm không làm lộ bản ghi đã xóa | Generic CRUD và truy vấn tự viết thực tế |
| Optimistic locking bảo vệ cập nhật | Hai thao tác cạnh tranh và dữ liệu cuối |
| Phân trang trả đúng dữ liệu | SQL vật lý, thứ tự ổn định, page/count và dialect |
| Tự điền thời gian cho mọi thao tác ghi cần thiết | Từng đường ghi được hỗ trợ, bao gồm null và custom method |
| Use case rollback toàn bộ | Gọi qua cấu hình giao dịch thật và kiểm tra dữ liệu sau lỗi |

Không cần viết lại test cho toàn bộ thư viện ngoài. Cần chứng minh cách tích hợp và các giả định mà nghiệp vụ của dự án đang dựa vào.

Một test chỉ mock `BaseMapper` không chứng minh interceptor tenant đã chạy. Một test chỉ nhìn annotation `@TableLogic` cũng không chứng minh custom XML đã loại dữ liệu xóa mềm. Hành vi cần được kiểm tra ở nơi SQL và cấu hình thực sự gặp nhau.

## 13. Nguyên tắc ghi tên khả năng trong mã và tài liệu

Nên diễn đạt chính xác:

- “Mapper dùng MyBatis-Plus `BaseMapper` cho CRUD cơ bản.”
- “Truy vấn này viết phân trang PostgreSQL trực tiếp trong XML.”
- “PageHelper cung cấp phân trang cho nhóm mapper được cấu hình.”
- “Spring quản lý giao dịch của use case qua MyBatis-Spring.”
- “MyBatis Generator tạo model và mapper từ lược đồ tham chiếu.”

Những mô tả đó chỉ ra nguồn, điều kiện và trách nhiệm. Chúng giúp người bảo trì biết cần đọc cấu hình nào, kiểm thử ở đâu và thay đổi gì khi bỏ hoặc nâng cấp một dependency.

MyBatis lõi cung cấp nền tảng SQL và mapping linh hoạt. Các phần mở rộng có thể làm công việc thuận tiện hơn, nhưng cần được nhận diện như dependency có hợp đồng và phạm vi riêng. Tổ chức mã theo ranh giới đó giúp dự án dùng tiện ích có chủ ý mà vẫn hiểu rõ SQL nào được thực thi và cơ chế nào bảo đảm hành vi mong muốn.