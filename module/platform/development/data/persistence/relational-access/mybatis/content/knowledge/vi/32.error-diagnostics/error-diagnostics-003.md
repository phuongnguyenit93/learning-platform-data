# Lỗi Parameter not found và tên @Param

Trong MyBatis, câu SQL có thể đúng cú pháp nhưng lời gọi mapper vẫn thất bại vì tên tham số trong SQL không khớp với đối tượng tham số mà MyBatis tạo ra. Lỗi thường xuất hiện dưới dạng:

```text
org.apache.ibatis.binding.BindingException:
Parameter 'id' not found. Available parameters are [userId, param1]
```

Thông báo này cho biết MyBatis đang tìm khóa `id`, trong khi lời gọi hiện tại cung cấp các khóa khác. Thứ tự các tên trong danh sách có thể khác nhau; điều cần đọc là tên bị thiếu và tập tên hiện có.

Bài học thuộc chương **Chẩn đoán lỗi** của **MYBATIS**, tập trung vào cách đặt tên tham số nhất quán giữa phương thức mapper, SQL XML hoặc annotation và biểu thức SQL động. Mục tiêu là sửa đúng hợp đồng truyền tham số, đồng thời tránh cách sửa tình thế khiến lỗi tái xuất hiện sau khi đổi chữ ký phương thức hoặc cách biên dịch Java.

## 1. Tái hiện lỗi từ một ví dụ nhỏ

Giả sử phương thức mapper khai báo:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findById(@Param("userId") Long userId);
}
```

Trong XML, câu SQL lại dùng một tên khác:

```xml
<mapper namespace="example.persistence.UserMapper">
    <select id="findById" resultType="example.domain.User">
        SELECT id, display_name
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

Khi gọi:

```java
User user = userMapper.findById(42L);
```

MyBatis biết giá trị `42L` dưới tên `userId` do `@Param("userId")` quy định. Với lời gọi mapper này, nó còn có tên tổng quát `param1`. XML yêu cầu `id`, nên việc lấy giá trị thất bại.

Cách sửa trực tiếp là thống nhất tên:

```xml
WHERE id = #{userId}
```

Cũng có thể đổi annotation thành `@Param("id")` nếu đó là quy ước đã chọn của mapper. Không cần đổi tên cột SQL: tên cột `id` và tên tham số `userId` thuộc hai phía khác nhau.

```text
Tên cột trong database       id
Tên biến trong Java         userId
Tên công khai cho MyBatis   userId, do @Param("userId") quy định
Biểu thức lấy giá trị       #{userId}
```

## 2. MyBatis nhìn thấy gì khi gọi mapper?

Khi dùng mapper proxy, MyBatis xử lý các đối số Java trước khi xây dựng và thực thi câu SQL. Đối tượng đưa vào hệ thống SQL không phải lúc nào cũng là một map chứa tên biến Java.

```mermaid
flowchart LR
    A[Đối số của phương thức mapper] --> B[Phân giải tên tham số]
    B --> C[Đối tượng đơn hoặc map tham số]
    C --> D[Đánh giá SQL động]
    D --> E[Lấy giá trị cho placeholder]
    E --> F[Bind vào JDBC và thực thi SQL]
```

Đối với lỗi tên tham số, điều quan trọng là xác định hình dạng của đối tượng tại bước C. `parameterType` trong XML không tạo thêm các khóa còn thiếu và không thay thế vai trò của `@Param`.

Các trường hợp thường gặp:

| Chữ ký mapper | Cách truy cập thông thường trong SQL | Điểm cần nhớ |
|---|---|---|
| `find(Filter filter)` | `#{status}`, `#{ownerId}` | Với một POJO không có `@Param`, các thuộc tính của POJO nằm ở gốc |
| `find(@Param("filter") Filter filter)` | `#{filter.status}` | Có `@Param` thì phải đi qua tên đã khai báo |
| `find(@Param("status") String s, @Param("ownerId") Long o)` | `#{status}`, `#{ownerId}` | Tên annotation quyết định tên dùng trong SQL |
| `find(Map<String, Object> params)` | `#{status}` nếu map có khóa `status` | Các khóa do mã gọi chuẩn bị quyết định |
| `find(@Param("params") Map<String, Object> params)` | `#{params.status}` | Map được đặt dưới khóa `params` |
| `find(@Param("ids") List<Long> ids)` | `collection="ids"` trong `foreach` | Dùng tên rõ ràng thay vì dựa vào tên mặc định |

`RowBounds` và `ResultHandler` là các loại đối số đặc biệt mà cơ chế phân giải tham số mapper không đưa vào tập tham số SQL thông thường. Không tính chúng như một điều kiện truy vấn khi suy luận số lượng hoặc vị trí tham số.

### 2.1 Một POJO không có @Param: truy cập thuộc tính ở gốc

```java
public final class UserFilter {
    private String status;
    private Long ownerId;

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Long getOwnerId() {
        return ownerId;
    }

    public void setOwnerId(Long ownerId) {
        this.ownerId = ownerId;
    }
}
```

Mapper nhận đúng một đối tượng nghiệp vụ:

```java
List<User> findUsers(UserFilter filter);
```

SQL truy cập trực tiếp:

```xml
<select id="findUsers" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    <where>
        <if test="status != null">
            status = #{status}
        </if>
        <if test="ownerId != null">
            AND owner_id = #{ownerId}
        </if>
    </where>
</select>
```

Không thêm `filter.` chỉ vì tên biến trong chữ ký Java là `filter`. Trong trường hợp này, đối tượng gốc chính là `UserFilter`, không phải một map có khóa `filter`.

Nếu biểu thức yêu cầu thuộc tính không tồn tại trên POJO, lỗi có thể là lỗi getter hoặc phản chiếu, thay vì đúng chuỗi `Parameter not found`. Cần phân biệt hình dạng sai của đường dẫn với việc thiếu khóa trong map tham số.

### 2.2 Thêm @Param làm thay đổi đường dẫn truy cập

Đổi phương thức thành:

```java
List<User> findUsers(@Param("filter") UserFilter filter);
```

Khi đó SQL phải đổi đồng bộ:

```xml
<select id="findUsers" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    <where>
        <if test="filter != null and filter.status != null">
            status = #{filter.status}
        </if>
        <if test="filter != null and filter.ownerId != null">
            AND owner_id = #{filter.ownerId}
        </if>
    </where>
</select>
```

Nếu chỉ thêm annotation mà giữ `#{status}` và `test="status != null"`, mapper đã thay đổi hợp đồng tham số nhưng SQL vẫn theo hợp đồng cũ.

Điều kiện `filter != null` xử lý trường hợp đối tượng được truyền vào có giá trị `null`. Nó không sửa được lỗi viết nhầm tên gốc, chẳng hạn dùng `criteria` khi annotation khai báo `filter`.

### 2.3 Một giá trị đơn có thể khiến người học hiểu nhầm

Với một đối số đơn giản được MyBatis xử lý bằng `TypeHandler`, chẳng hạn `Long`, một placeholder có thể được bind bằng chính giá trị đối số. Vì vậy, một số mapper một tham số không có `@Param` vẫn chạy dù tên trong `#{...}` không thể hiện một thuộc tính Java thực sự.

Không nên từ đó kết luận rằng mọi tên placeholder đều hợp lệ trong mọi phương thức. Khi thêm đối số thứ hai hoặc thêm `@Param`, MyBatis có thể chuyển sang đối tượng map và yêu cầu tên khóa cụ thể. Đây là lý do một truy vấn từng hoạt động có thể bắt đầu báo lỗi sau một lần mở rộng chữ ký.

Với tham số đơn có ý nghĩa nghiệp vụ rõ ràng, có thể thống nhất ngay:

```java
User findById(@Param("userId") Long userId);
```

```xml
WHERE id = #{userId}
```

## 3. Nhiều tham số: tên Java chưa chắc là tên MyBatis

Xét phương thức:

```java
List<User> findUsers(String status, Long ownerId);
```

Nếu không có annotation, tên MyBatis có thể sử dụng phụ thuộc vào cấu hình `useActualParamName` và metadata tham số trong bytecode. Mặc định `useActualParamName` được bật ở các phiên bản MyBatis hiện đại, nhưng để lấy đúng tên tham số Java qua reflection, mã cần được biên dịch với tùy chọn `-parameters`.

Trong môi trường không giữ metadata đó, các tên do reflection cung cấp thường có dạng `arg0`, `arg1`. Khi tắt `useActualParamName`, MyBatis sử dụng các tên theo chỉ số như `0`, `1`. Với map nhiều tham số, các tên tổng quát `param1`, `param2` cũng thường được bổ sung.

Vì vậy, một lỗi có thể cho thấy:

```text
Parameter 'status' not found.
Available parameters are [arg1, arg0, param1, param2]
```

Danh sách thực tế là bằng chứng của lần chạy hiện tại. Không đoán tên dựa trên cấu hình IDE hoặc dựa trên việc mã nguồn vẫn ghi `status`.

Cách khai báo dễ kiểm soát:

```java
List<User> findUsers(
        @Param("status") String status,
        @Param("ownerId") Long ownerId);
```

```xml
<select id="findUsers" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    WHERE status = #{status}
      AND owner_id = #{ownerId}
</select>
```

Tên biến Java có thể đổi thành `requestedStatus`, nhưng nếu annotation vẫn là `@Param("status")` thì tên dùng trong SQL vẫn là `status`.

### Tại sao không sửa thành param1, param2 cho nhanh?

Các tên tổng quát giúp đọc thông báo lỗi và hiểu cơ chế, nhưng chúng gắn ý nghĩa truy vấn với thứ tự đối số. Đổi thứ tự hai đối số cùng kiểu có thể làm câu SQL nhận sai giá trị mà không còn lỗi tên tham số.

Ví dụ, `param1` và `param2` không cho biết giá trị nào là `tenantId`, giá trị nào là `ownerId`. Dùng `@Param("tenantId")` và `@Param("ownerId")` giúp thể hiện hợp đồng ngay tại mapper.

Tên `@Param` trong một phương thức cũng phải khác nhau. Nếu hai đối số dùng cùng một tên, map tham số có thể ghi đè giá trị thay vì tạo ra một lỗi giúp nhận biết ngay. Tránh đặt tên nghiệp vụ trùng với các tên tổng quát `param1`, `param2` để hợp đồng dễ đọc và dễ dự đoán.

## 4. Lỗi tên tham số trong SQL động

Không chỉ `#{...}` sử dụng tên tham số. Các biểu thức trong `if`, `when`, `bind` và `foreach` cũng phải nhìn thấy cùng một cấu trúc tham số.

### 4.1 Sửa placeholder nhưng quên điều kiện if

Mapper:

```java
List<User> search(@Param("keyword") String keyword);
```

XML sai:

```xml
<if test="name != null and name != ''">
    AND display_name = #{keyword}
</if>
```

`#{keyword}` đã đúng nhưng `name` trong `test` vẫn sai. Lỗi có thể xảy ra ngay khi MyBatis đánh giá biểu thức để tạo SQL, trước khi bind các placeholder vào JDBC.

XML thống nhất:

```xml
<if test="keyword != null and keyword != ''">
    AND display_name = #{keyword}
</if>
```

Khi đổi tên tham số, kiểm tra toàn bộ statement, bao gồm các SQL fragment được đưa vào qua `include`. Một tên cũ nằm trong fragment vẫn có thể làm lời gọi mới thất bại.

### 4.2 Nhầm tên collection với item của foreach

Mapper:

```java
List<User> findByIds(@Param("ids") List<Long> ids);
```

XML đúng:

```xml
<select id="findByIds" resultType="example.domain.User">
    SELECT id, display_name
    FROM app_user
    WHERE id IN
    <foreach collection="ids"
             item="userId"
             open="("
             separator=","
             close=")">
        #{userId}
    </foreach>
</select>
```

Hai tên có vai trò khác nhau:

- `ids` là tên collection được truyền vào qua `@Param`.
- `userId` là tên biến đại diện cho một phần tử trong vòng lặp.

Không đổi `collection="ids"` thành `collection="userId"`. Bên trong vòng lặp, bind phần tử bằng `#{userId}`, không bind toàn bộ danh sách bằng `#{ids}`.

Với phần tử là đối tượng, đường dẫn bắt đầu từ `item`:

```xml
<foreach collection="users" item="user" separator=",">
    (#{user.id}, #{user.displayName})
</foreach>
```

Xử lý danh sách rỗng là một yêu cầu riêng. Cần xác định mapper trả về rỗng, bỏ điều kiện hay báo lỗi trước khi gọi SQL; sửa tên tham số không tự giải quyết được câu `IN` không có phần tử.

### 4.3 Khi nào tên list, collection hoặc array tồn tại?

Với một đối số collection không có `@Param`, MyBatis có cơ chế bọc để cung cấp các tên thuận tiện:

- Một `Collection` có tên `collection`.
- Nếu đó là `List`, có thêm tên `list`.
- Một mảng có tên `array`.

Trong những phiên bản có hỗ trợ tương ứng và khi lấy được tên thực, wrapper còn có thể chứa tên tham số thực. Không nên coi tên biến trong Java luôn có mặt chỉ vì một môi trường hiện tại đang hoạt động.

Khi khai báo `@Param("ids")`, hãy dùng `ids`. Đừng kỳ vọng các tên thuận tiện `list` hoặc `collection` tự động được bổ sung cho mọi phương thức có collection, đặc biệt là phương thức có nhiều đối số hoặc đã dùng annotation.

Ví dụ nên dùng trong mã ứng dụng:

```java
List<User> findByIdsAndStatus(
        @Param("ids") List<Long> ids,
        @Param("status") String status);
```

```xml
WHERE status = #{status}
  AND id IN
<foreach collection="ids" item="id" open="(" separator="," close=")">
    #{id}
</foreach>
```

## 5. Map, đối tượng lồng nhau và giá trị null

### 5.1 Một Map không có @Param

```java
List<User> findByMap(Map<String, Object> params);
```

Mã gọi:

```java
Map<String, Object> params = new HashMap<>();
params.put("status", "ACTIVE");
params.put("ownerId", 7L);

List<User> users = mapper.findByMap(params);
```

XML dùng các khóa `status` và `ownerId` ở gốc:

```xml
WHERE status = #{status}
  AND owner_id = #{ownerId}
```

Tên biến `params` trong mã Java không tự tạo lớp bọc `params`. Nếu mapper đổi thành `@Param("params") Map<String, Object> params`, XML phải dùng `#{params.status}` và `#{params.ownerId}`.

Cũng cần phân biệt map thường của ứng dụng với map tham số nội bộ của mapper. Với một map thường, khóa không có mặt có thể được giải quyết thành `null`, thay vì luôn phát sinh `BindingException`. Vì vậy, không được dùng việc “không có exception” để kết luận rằng tất cả tên khóa đã đúng.

### 5.2 Tên tồn tại nhưng giá trị là null

```java
mapper.findUsers(null, 7L);
```

Nếu chữ ký đã có `@Param("status")` và `@Param("ownerId")`, khóa `status` vẫn tồn tại dù giá trị là `null`. Vấn đề có thể chuyển thành logic SQL hoặc cách JDBC xử lý `null`, nhưng không phải việc thiếu tên `status`.

Ngược lại, dùng `#{state}` khi chỉ khai báo `status` là lỗi tên, kể cả giá trị `status` có khác `null`.

Không thêm `jdbcType` để sửa lỗi tên:

```xml
<!-- Vẫn sai nếu mapper không hề cung cấp tên state -->
#{state, jdbcType=VARCHAR}
```

`jdbcType` mô tả cách bind một giá trị, còn tên trước dấu phẩy xác định phải lấy giá trị ở đâu.

### 5.3 Đường dẫn lồng nhau phải đúng ở mọi cấp

Với:

```java
List<User> find(@Param("filter") UserFilter filter);
```

`#{filter.ownerId}` cần cả khóa `filter` lẫn thuộc tính `ownerId`. Nếu viết đúng `filter` nhưng sai `ownerID`, lỗi thuộc tính vẫn còn. Tên Java phân biệt chữ hoa và chữ thường.

`mapUnderscoreToCamelCase` phục vụ ánh xạ tên cột và thuộc tính ở phía kết quả; nó không biến `#{owner_id}` thành `#{ownerId}` và không tự sửa đường dẫn tham số đầu vào.

## 6. Phân biệt mapper proxy với gọi SqlSession trực tiếp

Annotation trên phương thức mapper được sử dụng khi gọi qua mapper proxy:

```java
UserMapper mapper = sqlSession.getMapper(UserMapper.class);
User user = mapper.findById(42L);
```

Nếu gọi trực tiếp statement:

```java
User user = sqlSession.selectOne(
        "example.persistence.UserMapper.findById",
        parameterObject);
```

thì `parameterObject` do mã gọi quyết định. MyBatis không tìm annotation trên một phương thức Java chỉ vì chuỗi statement trùng tên phương thức đó.

Để SQL dùng `#{userId}` và giữ hợp đồng rõ ràng, có thể truyền map:

```java
Map<String, Object> parameters = new HashMap<>();
parameters.put("userId", 42L);

User user = sqlSession.selectOne(
        "example.persistence.UserMapper.findById",
        parameters);
```

Khi chẩn đoán, cần xem đường gọi thực tế. Đọc đúng mapper interface nhưng bỏ qua một nhánh mã đang dùng `SqlSession` trực tiếp có thể dẫn đến kết luận sai về các tên mà SQL nhận được.

## 7. Quy trình chẩn đoán có thể áp dụng ngay

### Bước 1: Đọc nguyên nhân gốc

Trong ứng dụng Spring Boot, exception có thể được bọc trong một exception tích hợp khác. Tìm `BindingException` và thông báo chứa `Parameter '...' not found` trong chuỗi nguyên nhân.

Ghi lại ba dữ kiện:

1. Statement hoặc phương thức mapper đang chạy.
2. Tên mà MyBatis báo không tìm thấy.
3. Danh sách `Available parameters` nếu có.

Không bắt đầu bằng cách thay đổi `resultMap`, transaction hoặc cấu hình connection pool khi bằng chứng hiện tại chỉ ra tên tham số đầu vào.

### Bước 2: Đối chiếu chữ ký và cách gọi

Kiểm tra mapper nhận một POJO, nhiều đối số, một map hay một collection. Xác định mọi `@Param`, kể cả trường hợp chỉ một trong nhiều đối số có annotation.

Annotation đúng phải là:

```java
import org.apache.ibatis.annotations.Param;
```

Các annotation cùng tên từ thư viện khác không có vai trò thay thế `org.apache.ibatis.annotations.Param` đối với cơ chế đặt tên của MyBatis. Annotation nhận tham số HTTP ở controller cũng không tự tạo tên cho mapper.

### Bước 3: Kiểm tra toàn bộ nơi sử dụng tên

Tìm tên bị thiếu trong statement và các fragment liên quan:

```text
#{...}
${...}
<if test="...">
<when test="...">
<foreach collection="...">
<bind name="..." value="...">
```

Với `bind`, phân biệt `name` là biến mới được tạo và `value` là biểu thức đọc các tham số đã có. Ví dụ, biểu thức tạo một biến từ `filter.keyword` vẫn cần đúng tên `filter` trước khi biến mới có thể sử dụng.

Kiểm tra cả SQL trong annotation và SQL do provider tạo nếu mapper đang dùng những cách khai báo đó.

### Bước 4: Chọn một hợp đồng nhất quán

Với nhiều đối số có ý nghĩa riêng, khai báo `@Param` rõ ràng cho từng đối số SQL. Với một POJO, chọn cách dùng thuộc tính ở gốc hoặc một tên bọc như `filter`, rồi sửa đồng bộ SQL theo lựa chọn đó.

Nếu dự án chủ đích dùng tên tham số Java thay cho annotation, phải xác nhận cấu hình MyBatis và cấu hình biên dịch của artifact thực tế. Việc chạy được trong IDE không chứng minh artifact triển khai giữ cùng metadata.

### Bước 5: Thực thi lại qua mapper thật

Gọi chính phương thức mapper với cùng kiểu đầu vào đã gây lỗi. Một kiểm thử mock trả về dữ liệu sẵn không chạy cơ chế phân giải tham số và không phát hiện được sự không khớp này.

Nếu lỗi chỉ xảy ra khi có bộ lọc, kiểm tra cả trường hợp bộ lọc có giá trị và trường hợp không có giá trị. SQL động có thể chỉ tham chiếu một tên sai khi một nhánh cụ thể được bật.

## 8. Kiểm thử hồi quy nhỏ trong Spring Boot

Ví dụ sau kiểm tra trực tiếp hợp đồng của hai tham số. Giả sử dự án đã có cấu hình kiểm thử MyBatis với `mybatis-spring-boot-starter-test` và một database H2 dành cho kiểm thử.

Mapper dùng annotation SQL để ví dụ không phụ thuộc vào một file XML bổ sung:

```java
package example.persistence;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface UserCountMapper {

    @Select("SELECT COUNT(*) FROM app_user "
            + "WHERE status = #{status} AND id >= #{minId}")
    long countByStatus(
            @Param("status") String status,
            @Param("minId") long minId);
}
```

Kiểm thử JUnit 5 đặt trong cùng package gốc ứng dụng hoặc vùng package mà cấu hình kiểm thử quét được mapper:

```java
package example.persistence;

import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;

@MybatisTest
@Sql(statements = {
        "CREATE TABLE app_user (id BIGINT PRIMARY KEY, status VARCHAR(20))",
        "INSERT INTO app_user (id, status) VALUES (1, 'ACTIVE')",
        "INSERT INTO app_user (id, status) VALUES (2, 'ACTIVE')",
        "INSERT INTO app_user (id, status) VALUES (3, 'LOCKED')"
})
class UserCountMapperTest {

    @Autowired
    private UserCountMapper mapper;

    @Test
    void bindsBothNamedParameters() {
        assertEquals(1L, mapper.countByStatus("ACTIVE", 2L));
        assertEquals(1L, mapper.countByStatus("LOCKED", 2L));
        assertEquals(0L, mapper.countByStatus("ACTIVE", 10L));
    }
}
```

Ví dụ giả định database kiểm thử sạch, chưa có bảng `app_user`. Trong dự án có migration hoặc schema dùng chung, chuẩn bị dữ liệu theo cơ chế sẵn có thay vì tạo lại bảng.

Các giá trị kiểm thử được chọn để kiểm tra cả `status` lẫn `minId` thực sự tác động đến kết quả. Kiểm thử sẽ đi qua mapper proxy, phân giải tên, tạo SQL và bind JDBC; vì vậy nó kiểm tra được vấn đề mà mock mapper bỏ qua.

Với statement XML đang sửa, kiểm thử nên gọi chính mapper dùng XML đó. Không thay toàn bộ statement bằng `@Select` chỉ để làm kiểm thử dễ chạy, vì như vậy phần XML có tên sai sẽ không được thực thi.

## 9. Các cách sửa dễ làm sai hướng

| Cách sửa | Vì sao chưa giải quyết đúng vấn đề | Cách xử lý phù hợp |
|---|---|---|
| Đổi `#{userId}` sang `${userId}` | Vẫn cần tên đúng; đồng thời chuyển sang chèn chuỗi trực tiếp | Giữ bind `#{...}` và thống nhất tên |
| Thêm `parameterType="map"` | Không tự tạo map hoặc khóa còn thiếu cho lời gọi mapper | Sửa chữ ký, annotation hoặc đối tượng truyền vào |
| Thêm `jdbcType` | Không tạo ra tên tham số bị thiếu | Sửa tên trước, xử lý kiểu bind khi có lỗi tương ứng |
| Bật `mapUnderscoreToCamelCase` | Không sửa tên khóa đầu vào | Dùng đúng đường dẫn thuộc tính Java |
| Thay hết bằng `param1`, `param2` | Làm ý nghĩa tham số phụ thuộc thứ tự | Đặt tên nghiệp vụ bằng `@Param` |
| Chỉ sửa `#{...}` | Có thể còn tên cũ trong SQL động hoặc fragment | Đối chiếu tất cả biểu thức trong statement |
| Bắt exception rồi trả danh sách rỗng | Che giấu lỗi hợp đồng mapper thành kết quả nghiệp vụ | Sửa mapper và thêm kiểm thử qua mapper thật |
| Thử xóa cache | Không thay đổi các tên mà lời gọi mapper cung cấp | Đọc cấu trúc tham số và nguyên nhân gốc |

Với giá trị dữ liệu, `#{...}` vẫn là lựa chọn để MyBatis bind vào prepared statement. `${...}` chỉ nên được dùng trong những trường hợp chèn cấu trúc SQL đã được thiết kế và kiểm soát riêng; nó không phải cách chữa lỗi phân giải tên.

## 10. Tự kiểm tra khả năng đọc hợp đồng tham số

Với mapper:

```java
List<User> search(
        @Param("criteria") UserFilter filter,
        @Param("limit") int limit);
```

Hãy xác định cách viết đúng trước khi xem phần giải thích:

```xml
<if test="criteria != null and criteria.status != null">
    AND status = #{criteria.status}
</if>
LIMIT #{limit}
```

Tên `criteria` đến từ annotation; tên biến Java `filter` không phải tên công khai của tham số trong SQL. `status` là thuộc tính bên trong đối tượng được đặt dưới `criteria`. `limit` là một khóa khác trong map tham số.

Nếu đổi chữ ký thành một tham số duy nhất `search(UserFilter filter)` và bỏ toàn bộ annotation, đường dẫn thông thường sẽ trở lại `#{status}`. Vì vậy, thay đổi chữ ký mapper luôn cần được xem cùng thay đổi SQL liên quan.

Khi gặp `Parameter not found`, hãy bắt đầu từ câu hỏi cụ thể: **statement đang yêu cầu đường dẫn nào, và lời gọi hiện tại thực sự cung cấp cấu trúc tham số nào?** Trả lời được hai vế này sẽ chỉ ra cần sửa tên annotation, đường dẫn XML, khóa map hay cách gọi `SqlSession`.