# Truyền List, array và collection có tên rõ ràng

## Mục tiêu bài học

Một danh sách ID thường được truyền vào MyBatis để tạo điều kiện `IN`, thêm nhiều dòng hoặc cập nhật một tập bản ghi. Khó khăn không nằm ở việc Java có `List` hay array, mà ở tên tham số MyBatis nhìn thấy, đường dẫn mà XML sử dụng và hợp đồng khi tập đầu vào không có phần tử.

Bài thuộc chương **Tham số** của module **MYBATIS**. Nội dung giúp lập trình viên chủ động viết SQL đồng thời bind dữ liệu nhất quán, tạo nền tảng cho SQL động, `BoundSql`, `TypeHandler`, giao dịch, batch, kiểm thử và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Truyền `List`, array và `Collection` bằng tên rõ ràng qua `@Param`.
- Chọn đúng giá trị `collection` trong `foreach` khi có một hoặc nhiều tham số.
- Phân biệt tên tập đầu vào, biến phần tử và biến chỉ mục.
- Thiết kế hành vi cho collection null, rỗng, có phần tử null và trùng giá trị.
- Tránh ghép chuỗi để tạo `IN` hoặc vô tình bỏ điều kiện của thao tác ghi.
- Kiểm tra SQL sau xử lý động và xác nhận kết quả bằng dữ liệu thử nghiệm.

## 1. Đặt tên là một phần của hợp đồng Mapper

Xét phương thức:

```java
List<Customer> findByIds(@Param("ids") List<Long> ids);
```

`@Param("ids")` là annotation `org.apache.ibatis.annotations.Param`. Nó đặt một tên mà SQL Mapper có thể tham chiếu rõ ràng:

```xml
<foreach collection="ids" item="id" open="(" separator="," close=")">
    #{id}
</foreach>
```

Ba tên có vai trò khác nhau:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Tên tham số | `ids` | Tập đầu vào được Mapper công bố |
| Biến phần tử | `id` | Giá trị của một phần tử trong mỗi lượt lặp |
| Biến chỉ mục tùy chọn | `index` | Chỉ mục khi lặp list hoặc array |

`collection="ids"` là một biểu thức truy cập tập dữ liệu trong ngữ cảnh tham số. Nó không phải tên bảng, tên cột hoặc từ khóa bắt buộc phải là `list`.

```mermaid
flowchart TD
    A[Java List hoặc array] --> B[Mapper có @Param ids]
    B --> C[Ngữ cảnh tham số có tên ids]
    C --> D[foreach duyệt từng phần tử]
    D --> E[SQL với các vị trí JDBC]
    D --> F[Ánh xạ giá trị của từng phần tử]
    E --> G[Bind qua TypeHandler và JDBC]
    F --> G
```

Đặt tên tường minh giúp XML ổn định khi phương thức có thêm tham số hoặc cấu hình biên dịch Java thay đổi.

## 2. Ví dụ cơ bản với List

### 2.1. Interface có hai tham số rõ tên

```java
package example;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<Customer> findByIds(
        @Param("tenantId") long tenantId,
        @Param("ids") List<Long> ids
    );
}
```

Ở đây `tenantId` là điều kiện phạm vi bắt buộc. Ứng dụng phải kiểm tra quyền đối với tenant trước khi gọi Mapper.

### 2.2. Mapper XML xử lý tập không có phần tử

```xml
<select id="findByIds" resultMap="customerResultMap">
    SELECT id, tenant_id, email
    FROM customers
    WHERE tenant_id = #{tenantId}
    <choose>
        <when test="ids != null and ids.size() > 0">
            AND id IN
            <foreach collection="ids" item="id"
                     open="(" separator="," close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
    ORDER BY id
</select>
```

Trong ví dụ, tập rỗng không có nghĩa “bỏ bộ lọc ID”. Nó có nghĩa “không có ID nào được chọn”, nên SQL trả không có kết quả. Nhánh dự phòng cũng ngăn một lời gọi trực tiếp với `ids = null` mở rộng truy vấn ngoài dự kiến; tầng ứng dụng vẫn có thể từ chối null theo hợp đồng chặt hơn.

Với đầu vào:

```text
tenantId = 7
ids = [11, 19, 25]
```

SQL về ý nghĩa là:

```sql
SELECT id, tenant_id, email
FROM customers
WHERE tenant_id = ?
  AND id IN (?, ?, ?)
ORDER BY id
```

Các giá trị bind theo thứ tự:

```text
7L, 11L, 19L, 25L
```

Khoảng trắng do MyBatis tạo có thể khác cách trình bày trên, nhưng cấu trúc điều kiện và vị trí bind phải tương ứng.

## 3. Vì sao ưu tiên @Param thay vì dựa vào tên mặc định?

MyBatis có quy tắc bọc tham số cho collection và array khi chỉ có một tham số thông thường không dùng `@Param`.

| Chữ ký đơn giản không có @Param | Tên bọc thường dùng trong MyBatis core |
|---|---|
| Một `List` | `list` và `collection` |
| Một `Collection` không phải List | `collection` |
| Một array | `array` |

Ví dụ:

```java
List<Customer> findByIds(List<Long> ids);
```

có thể được viết với:

```xml
<foreach collection="list" item="id" open="(" separator="," close=")">
    #{id}
</foreach>
```

Tuy nhiên, quy tắc bọc trên không phải một lời hứa rằng tên `list` tồn tại trong mọi Mapper có tham số kiểu List.

### 3.1. Thêm tham số làm thay đổi cách đóng gói

Nếu sau đó đổi thành:

```java
List<Customer> findByIds(long tenantId, List<Long> ids);
```

MyBatis phải biểu diễn nhiều tham số cùng nhau. Không nên giữ nguyên XML và giả định collection vẫn có tên mặc định `list` như khi chỉ truyền một List.

Tên thực tế có thể liên quan metadata tên tham số, cấu hình `useActualParamName`, tùy chọn biên dịch hoặc các tên tổng quát như `param1`, `param2`. Phụ thuộc vào những tên đó làm hợp đồng khó đọc và dễ thay đổi ngoài ý muốn.

Cách rõ ràng hơn:

```java
List<Customer> findByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);
```

### 3.2. Có @Param thì dùng tên đã khai báo

Với:

```java
List<Customer> findByIds(@Param("ids") List<Long> ids);
```

hãy dùng `collection="ids"`. Không tiếp tục yêu cầu tên `list` hoặc `collection` mặc định phải tồn tại như đường truyền một tham số không có annotation.

### 3.3. Chỉ đổi tên biến Java chưa chắc đổi tên trong XML

Đổi biến từ `ids` thành `customerIds` trong mã nguồn không đồng nghĩa XML được phép dùng tên mới ở mọi cấu hình build. `@Param("customerIds")` công bố tên một cách chủ động và dễ kiểm tra hơn.

Khi đổi tên trong `@Param`, cần đổi đồng thời các biểu thức `test`, `collection` và placeholder liên quan trong XML.

## 4. Truyền array bằng tên tường minh

### 4.1. Array đối tượng

```java
List<Customer> findByIdArray(
    @Param("tenantId") long tenantId,
    @Param("ids") Long[] ids
);
```

XML tương ứng:

```xml
<select id="findByIdArray" resultMap="customerResultMap">
    SELECT id, tenant_id, email
    FROM customers
    WHERE tenant_id = #{tenantId}
    <choose>
        <when test="ids != null and ids.length > 0">
            AND id IN
            <foreach collection="ids" item="id"
                     open="(" separator="," close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
    ORDER BY id
</select>
```

`List` dùng `size()`, còn array có `length`. Đừng đổi chữ ký sang array nhưng giữ một biểu thức điều kiện giả định đối tượng có phương thức List.

### 4.2. Array nguyên thủy

Có thể truyền array nguyên thủy qua `foreach`:

```java
List<Customer> findByPrimitiveIds(
    @Param("tenantId") long tenantId,
    @Param("ids") long[] ids
);
```

Cách tham chiếu vẫn là `collection="ids"`, và điều kiện độ dài dùng `ids.length`. Chỉ tên statement cần khớp phương thức mới nếu sử dụng mẫu này.

Array nguyên thủy không chứa phần tử null; array `Long[]` có thể có. Cả hai vẫn có khả năng chính array là null hoặc có độ dài 0.

Không cần đổi tên collection thành `array` khi đã đặt `@Param("ids")`.

## 5. Collection, Set và Iterable

### 5.1. Collection cho phép hợp đồng rộng hơn

```java
List<Customer> findByCollection(
    @Param("tenantId") long tenantId,
    @Param("ids") java.util.Collection<Long> ids
);
```

Với `Collection`, có thể dùng `size()` để kiểm tra và `foreach` để duyệt. Một `List` hoặc `Set` phù hợp đều có thể là đầu vào.

Chọn interface rộng khi bạn thực sự không cần đặc điểm riêng như truy cập theo chỉ mục hoặc giữ phần tử trùng. Không mở rộng kiểu chỉ để tránh quyết định hợp đồng dữ liệu.

### 5.2. Set không bảo đảm thứ tự kết quả SQL

Một Set có thể loại phần tử trùng ở đầu vào theo quy tắc của Java. Nhưng:

- Thứ tự duyệt phụ thuộc triển khai Set.
- `IN` không yêu cầu hệ quản trị trả dữ liệu theo thứ tự phần tử đầu vào.
- Muốn kết quả có thứ tự, phải có `ORDER BY` phù hợp.

Ví dụ `ids = [25, 11]` cùng `ORDER BY id` trả theo ID tăng dần, không theo thứ tự mà người gọi chọn.

Nếu nghiệp vụ cần giữ thứ tự đầu vào, phải thiết kế SQL hoặc bước sắp xếp lại có chủ đích, đồng thời quyết định xử lý ID không tồn tại và ID trùng.

### 5.3. Iterable cần cẩn thận với kiểm tra kích thước

`foreach` hỗ trợ các nguồn lặp phù hợp như `Iterable`. Tuy nhiên, không phải mọi `Iterable` đều có `size()` hoặc có thể duyệt lại nhiều lần với cùng kết quả.

Nếu cần kiểm tra số phần tử, loại null, chia nhóm hoặc dựng lại SQL để chẩn đoán, thường dễ kiểm soát hơn khi chuyển đầu vào thành một List ổn định trước khi gọi Mapper.

Không truyền trực tiếp một `Stream` rồi giả định nó là collection mà `foreach` tự xử lý như List. Hãy thu thập dữ liệu theo hợp đồng đầu vào đã chọn.

## 6. Một DTO chứa collection: truy cập theo đường dẫn thuộc tính

Khi có nhiều điều kiện tìm kiếm, dùng một đối tượng có cấu trúc có thể dễ quản lý hơn một danh sách tham số dài.

```java
package example;

import java.util.List;

public class CustomerFilter {
    private Long tenantId;
    private List<Long> ids;

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }

    public List<Long> getIds() { return ids; }
    public void setIds(List<Long> ids) { this.ids = ids; }
}
```

Mapper:

```java
List<Customer> search(@Param("filter") CustomerFilter filter);
```

XML dùng đường dẫn từ tên đã công bố:

```xml
<select id="search" resultMap="customerResultMap">
    SELECT id, tenant_id, email
    FROM customers
    WHERE tenant_id = #{filter.tenantId}
    <choose>
        <when test="filter != null and filter.ids != null and filter.ids.size() > 0">
            AND id IN
            <foreach collection="filter.ids" item="id"
                     open="(" separator="," close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
    ORDER BY id
</select>
```

Ứng dụng nên từ chối `filter = null` và `filter.tenantId = null` trước lời gọi. Nhánh điều kiện là bảo vệ cho collection, không thay thế kiểm tra toàn bộ đối tượng đầu vào.

Nếu truyền trực tiếp một bean không có `@Param`, đường dẫn thường bắt đầu từ thuộc tính của bean, ví dụ `ids`. Khi đã dùng `@Param("filter")`, đường dẫn là `filter.ids`. Không trộn hai mô hình trong cùng một statement.

Với Mapper nhiều tham số hoặc có `@Param`, thường có thể bỏ `parameterType` trong XML để MyBatis xác định theo ngữ cảnh. Không thêm `parameterType="java.util.List"` chỉ vì một thuộc tính đầu vào là List trong khi cấu trúc tham số thực tế đã có tên hoặc là một DTO.

## 7. Thiết kế riêng ba trạng thái null, rỗng và có phần tử

Không có một quy tắc nghiệp vụ duy nhất cho mọi collection.

| Đầu vào | Hợp đồng tìm theo lựa chọn ID trong bài | Cách xử lý chính |
|---|---|---|
| `null` | Đầu vào không hợp lệ | Service từ chối; XML có thể phòng vệ bằng điều kiện không khớp |
| `[]` | Không chọn ID nào | Trả danh sách rỗng hoặc không tác động dòng nào |
| `[11, 19]` | Chỉ xét hai ID được chọn | Tạo `IN (?, ?)` |

Trong một bộ lọc tìm kiếm khác, null có thể có nghĩa “không lọc theo ID”. Nếu chọn hợp đồng đó, phải công bố rõ và viết SQL tương ứng. Không dùng cùng một Mapper mơ hồ để phục vụ cả “không chọn gì” và “chọn tất cả”.

### 7.1. Collection rỗng không được tạo `IN ()`

Mẫu chỉ có:

```xml
AND id IN
<foreach collection="ids" item="id" open="(" separator="," close=")">
    #{id}
</foreach>
```

không tự xác định đầy đủ hành vi khi `ids` rỗng. Phần vòng lặp có thể không tạo nội dung, để lại một mảnh SQL thiếu biểu thức.

Nếu bỏ cả điều kiện bằng `if`, truy vấn lại có thể mở rộng phạm vi thay vì trả rỗng. Cần một nhánh `choose` hoặc xử lý trước lời gọi, như ví dụ ở mục 2.

### 7.2. `nullable` không định nghĩa nghiệp vụ collection rỗng

Một số phiên bản/cấu hình MyBatis cho phép điều chỉnh cách `foreach` xử lý collection null bằng thuộc tính `nullable` hoặc setting liên quan.

Khả năng bỏ qua một collection null không tự có nghĩa truy vấn an toàn hay đúng nghiệp vụ. Nếu phần `IN` nằm ngoài vòng lặp, SQL vẫn có thể sai; nếu cả điều kiện biến mất, thao tác có thể rộng hơn dự kiến.

Ưu tiên biểu đạt rõ null và rỗng ở hợp đồng, thay vì dùng một setting toàn cục để thay thế quyết định đó.

## 8. Phần tử null, trùng và thứ tự

### 8.1. Null trong danh sách giá trị

```text
ids = [11, null, 19]
```

Danh sách này không có nghĩa `IN` tự tìm thêm các dòng có ID NULL. SQL dùng logic ba giá trị với NULL, không coi NULL như một giá trị bằng nhau thông thường.

Với các khóa ID bắt buộc, cách dễ hiểu là từ chối phần tử null trước Mapper. Nếu nghiệp vụ thật sự cần tìm cột nullable, viết nhánh `IS NULL` riêng và định nghĩa cách kết hợp điều kiện.

Đặc biệt, `NOT IN` với tập chứa NULL có thể làm kết quả khác xa kỳ vọng, do các phép so sánh rơi vào trạng thái unknown. Không dùng việc bỏ qua lỗi bind để “xử lý” trường hợp này.

Khai báo `jdbcType` giúp điều khiển cách bind giá trị null khi cần, nhưng không đổi ngữ nghĩa SQL của NULL.

### 8.2. Giá trị trùng trong IN

```text
ids = [11, 11, 19]
```

Với truy vấn thông thường trên bảng có ID duy nhất, `IN` không nhân đôi dòng có ID 11 chỉ vì giá trị đầu vào xuất hiện hai lần. Tuy nhiên, SQL có thêm vị trí bind, làm câu lệnh dài hơn.

Nếu chọn loại trùng, phải xác định đây là xử lý đúng hợp đồng. Trong INSERT nhiều dòng, lặp lại một khóa không còn chỉ là chi phí thừa: nó có thể vi phạm ràng buộc hoặc mang ý nghĩa nghiệp vụ khác.

### 8.3. Không thay đổi collection trong lúc Mapper đang sử dụng

`foreach` cần duyệt đầu vào để dựng SQL và binding. Nếu luồng khác thay đổi collection cùng lúc, có thể phát sinh lỗi duyệt hoặc một tập giá trị không như người gọi dự kiến.

Tạo một bản sao phù hợp trước lời gọi giúp ổn định tập đầu vào, nhưng bản sao nông không làm các đối tượng phần tử trở nên bất biến. Với phần tử là DTO có thể thay đổi, cũng cần quản lý quyền sở hữu dữ liệu.

## 9. Ví dụ đầy đủ: hợp đồng đầu vào và SQL nhất quán

### 9.1. Bảng và đối tượng kết quả

Ví dụ dùng bảng quan hệ:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL
);
```

JavaBean:

```java
package example;

public class Customer {
    private Long id;
    private Long tenantId;
    private String email;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

### 9.2. Mapper XML hoàn chỉnh cho List

Dùng interface `example.CustomerMapper` ở mục 2:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <resultMap id="customerResultMap" type="example.Customer">
        <id property="id" column="id"/>
        <result property="tenantId" column="tenant_id"/>
        <result property="email" column="email"/>
    </resultMap>

    <select id="findByIds" resultMap="customerResultMap">
        SELECT id, tenant_id, email
        FROM customers
        WHERE tenant_id = #{tenantId}
        <choose>
            <when test="ids != null and ids.size() > 0">
                AND id IN
                <foreach collection="ids" item="id"
                         open="(" separator="," close=")">
                    #{id}
                </foreach>
            </when>
            <otherwise>
                AND 1 = 0
            </otherwise>
        </choose>
        ORDER BY id
    </select>
</mapper>
```

### 9.3. Service kiểm tra và chụp tập đầu vào

```java
package example;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class CustomerQueryService {
    private final SqlSessionFactory factory;

    public CustomerQueryService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public List<Customer> findSelected(long authorizedTenantId,
                                       List<Long> requestedIds) {
        if (requestedIds == null) {
            throw new IllegalArgumentException("Danh sách ID không được null");
        }

        List<Long> ids = new ArrayList<>(requestedIds);
        for (Long id : ids) {
            if (id == null) {
                throw new IllegalArgumentException("ID không được null");
            }
        }
        if (ids.isEmpty()) {
            return Collections.emptyList();
        }

        try (SqlSession session = factory.openSession()) {
            return session.getMapper(CustomerMapper.class)
                .findByIds(authorizedTenantId, ids);
        }
    }
}
```

Giả sử factory đã được cấu hình, Mapper đăng ký và `authorizedTenantId` đã qua kiểm tra quyền. Service không cần mở session cho danh sách rỗng. XML vẫn có nhánh phòng vệ nếu Mapper được gọi trực tiếp từ một đường khác.

Hợp đồng trên không hứa trả đủ một phần tử cho mỗi ID đầu vào: ID không tồn tại hoặc không thuộc tenant sẽ không có trong kết quả. Nó cũng không hứa giữ phần tử trùng hoặc thứ tự đầu vào, vì SQL đang sắp xếp theo ID.

Nếu ứng dụng yêu cầu “mọi ID phải tồn tại và được phép truy cập”, cần một bước xác nhận riêng dựa trên tập ID hợp lệ. Không so `result.size()` với `requestedIds.size()` một cách máy móc nếu đầu vào cho phép trùng.

## 10. Collection phần tử là đối tượng

Với phần tử phức hợp, `item` là tên đại diện cho một đối tượng, rồi truy cập thuộc tính của nó:

```java
int insertRows(@Param("rows") List<CustomerInput> rows);
```

Giả sử `CustomerInput` có getter cho `id`, `tenantId`, `email`. SQL nhiều dòng:

```xml
<insert id="insertRows">
    INSERT INTO customers (id, tenant_id, email)
    VALUES
    <foreach collection="rows" item="row" separator=",">
        (#{row.id}, #{row.tenantId}, #{row.email})
    </foreach>
</insert>
```

Service phải từ chối hoặc xử lý `rows` null/rỗng trước lời gọi, vì câu `INSERT ... VALUES` không có nhóm giá trị không phải câu lệnh hoàn chỉnh trong ví dụ này. Cũng cần kiểm tra phần tử null và các trường bắt buộc.

Đây là một câu INSERT có nhiều nhóm VALUES. Nó không tự đồng nghĩa executor đang dùng `ExecutorType.BATCH`. Hai cách có khác biệt về hình dạng SQL, số lần gọi, generated keys và thời điểm nhận lỗi.

Nếu bên gọi được phép chỉ định tenant cho mỗi phần tử, phải kiểm tra tất cả phần tử thuộc phạm vi được phép. Đặt tên collection rõ ràng không tự tạo cơ chế phân quyền.

## 11. Collection trong thao tác UPDATE hoặc DELETE

Với thao tác ghi, việc collection rỗng làm mất bộ lọc có thể gây hậu quả lớn. Hãy giữ điều kiện bắt buộc và nhánh không khớp rõ ràng.

Ví dụ một Mapper riêng cho cập nhật trạng thái, trên bảng có thêm cột `status`:

```java
int updateStatusByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids,
    @Param("status") String status
);
```

```xml
<update id="updateStatusByIds">
    UPDATE customers
    SET status = #{status}
    WHERE tenant_id = #{tenantId}
    <choose>
        <when test="ids != null and ids.size() > 0">
            AND id IN
            <foreach collection="ids" item="id"
                     open="(" separator="," close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
</update>
```

Ứng dụng cần kiểm tra collection, từng ID và trạng thái đích trước khi thực hiện. Đặt commit/rollback theo đơn vị nghiệp vụ; số dòng ảnh hưởng không tự chứng minh giao dịch đã commit.

Không viết điều kiện ID chỉ dưới một `if` khiến khi danh sách rỗng câu UPDATE còn lại có thể sửa mọi khách hàng trong tenant. Nhánh `AND 1 = 0` trong ví dụ giữ ý nghĩa “không có lựa chọn thì không tác động dòng nào”.

Tùy hợp đồng, service có thể trả 0 ngay cho danh sách rỗng hoặc báo lỗi đầu vào. Cả hai đều cần được xác định trước và kiểm thử.

## 12. Không bind cả collection vào một placeholder đơn

Mẫu không tạo danh sách vị trí JDBC như mong đợi:

```xml
WHERE id IN (#{ids})
```

Một placeholder `#{ids}` là một vị trí tham số. Nó không tự mở rộng List thành `?, ?, ?` trong điều kiện IN thông thường.

Cũng không nên làm:

```java
String ids = "11,19,25";
```

rồi:

```xml
WHERE id IN (${ids})
```

Cách chèn văn bản này làm dữ liệu trở thành cấu trúc SQL và tạo rủi ro nếu nguồn chuỗi không được kiểm soát. Nó còn gây khó khăn với kiểm tra kiểu, null và quy tắc tạo câu lệnh.

Dùng `foreach` với `#{id}` cho từng phần tử. Nếu chủ động sử dụng kiểu array đặc thù của cơ sở dữ liệu và cú pháp như phép so sánh với một SQL array, đó là một thiết kế khác, cần driver, kiểu JDBC và `TypeHandler` phù hợp; không phải tính năng tự có của `IN (#{ids})`.

## 13. Quan sát BoundSql và lỗi tên tham số

Có thể dựng `BoundSql` từ statement đã đăng ký để kiểm tra số vị trí bind và SQL sau vòng lặp:

```java
Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 7L);
parameters.put("ids", Arrays.asList(11L, 19L));

MappedStatement statement = factory.getConfiguration().getMappedStatement(
    "example.CustomerMapper.findByIds"
);
BoundSql boundSql = statement.getBoundSql(parameters);

System.out.println(boundSql.getSql());
System.out.println("mappingCount="
    + boundSql.getParameterMappings().size());
```

Đoạn mã dùng các kiểu `java.util.Map`, `HashMap`, `Arrays`, `org.apache.ibatis.mapping.MappedStatement`, `BoundSql`; giả sử `factory` đã khởi tạo.

Với ví dụ có hai ID, có ba mapping giá trị: tenant và hai ID. Khi gọi thẳng `getBoundSql`, cần tự tạo Map với đúng tên `tenantId`, `ids`; nó không tự mô phỏng mọi bước đóng gói tham số của Mapper proxy.

Tên mapping nội bộ của phần tử vòng lặp không nhất thiết là `ids[0]`, `ids[1]`. Cách MyBatis bảo toàn binding cho từng phần tử phụ thuộc triển khai; các giá trị có thể liên quan additional parameters hoặc thông tin binding tương ứng.

Không tìm mọi giá trị bằng `parameters.get("id")` rồi kết luận MyBatis bind null, vì `id` là biến vòng lặp chứ không phải khóa đầu vào độc lập.

### Bảng chẩn đoán nhanh

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không tìm thấy tham số `ids` | `@Param` có đúng tên không, XML có dùng tên cũ không |
| Không tìm thấy `list` sau khi thêm tenant | XML đang dựa vào quy tắc một tham số cũ |
| Biểu thức `size()` lỗi với array | Dùng `length` cho array, kiểm tra null trước |
| SQL thiếu phần sau IN | Collection rỗng và vị trí mảnh SQL ngoài foreach |
| Kết quả trả toàn bộ phạm vi | Điều kiện ID bị bỏ khi collection null/rỗng |
| SQL có một placeholder cho cả danh sách | Đang dùng `#{ids}` thay vì foreach |
| Kết quả không theo thứ tự đầu vào | SQL thiếu hoặc có ORDER BY khác hợp đồng mong đợi |
| Log không tìm được giá trị phần tử | Công cụ log bỏ qua binding do foreach tạo |

## 14. Danh sách lớn và giới hạn truy vấn

Mỗi phần tử trong `IN` thông thường tạo thêm một vị trí bind. Khi số lượng tăng, cần xem:

- Giới hạn số tham số của driver/hệ quản trị.
- Giới hạn cú pháp cho danh sách hoặc câu lệnh.
- Kích thước SQL, chi phí chuẩn bị và lập kế hoạch.
- Bộ nhớ để giữ đầu vào và kết quả.
- Số lần truy cập dữ liệu nếu chia thành nhiều nhóm.

Không có một kích thước nhóm cố định phù hợp mọi cơ sở dữ liệu. Chọn theo hệ quản trị và phép đo thực tế.

Nếu chia truy vấn thành nhiều nhóm, phải thiết kế việc hợp nhất: thứ tự, phần tử trùng, phân trang và tính nhất quán giữa các lần đọc. Nếu chia thao tác ghi thành nhiều nhóm, quyết định chúng cùng một giao dịch hay được commit độc lập.

Các chiến lược như bảng tạm, bảng staging hoặc SQL array là lựa chọn riêng theo hệ quản trị. `foreach` không tự chọn chiến lược tối ưu cho bạn.

## 15. Kiểm thử hợp đồng collection

| Đầu vào hoặc tình huống | Điều nên xác nhận |
|---|---|
| Null collection | Service báo lỗi theo hợp đồng; không mở rộng truy vấn ngoài ý muốn |
| List rỗng | Trả rỗng hoặc không ghi theo chính sách đã công bố |
| Một ID | Một vị trí IN, bind đúng kiểu |
| Nhiều ID | Đúng số vị trí và đúng tập kết quả |
| Có phần tử null | Bị từ chối hoặc có ngữ nghĩa SQL được thiết kế rõ |
| Có ID trùng | Không suy sai số bản ghi; chính sách loại trùng nhất quán |
| ID không tồn tại | Kết quả phản ánh hợp đồng tìm kiếm hoặc kiểm tra tồn tại |
| ID thuộc tenant khác | Không trả hoặc sửa dữ liệu ngoài phạm vi |
| Long[] và long[] | Dùng đúng tên và biểu thức độ dài |
| DTO chứa collection | Đường dẫn `filter.ids` và tham số bắt buộc đúng |
| UPDATE với tập rỗng | Không tác động những dòng ngoài lựa chọn |
| Danh sách gần giới hạn thực tế | Hành vi driver/hệ quản trị và chiến lược chia nhóm được xác minh |

Mock Mapper hữu ích để kiểm tra service từ chối null hoặc trả rỗng sớm, nhưng không chứng minh `foreach` tạo SQL đúng. Cần kiểm thử tích hợp với Mapper và cơ sở dữ liệu mục tiêu cho những nhánh quan trọng.

Nếu kiểm tra thao tác ghi, đối chiếu dữ liệu sau khi commit hoặc rollback bằng một phiên làm việc phù hợp. Chỉ thấy count trả về không đủ để chứng minh phạm vi thay đổi đúng.

## 16. Tự kiểm tra

1. Với `@Param("ids") List<Long> ids`, tại sao nên viết `collection="ids"` thay vì `collection="list"`?
2. Vì sao thêm một tham số `tenantId` có thể làm XML dựa trên tên mặc định bị lỗi?
3. `Long[]` dùng `size()` hay `length` trong điều kiện độ dài?
4. Danh sách rỗng có nên tự động mang nghĩa bỏ bộ lọc không?
5. `IN (#{ids})` có tự mở rộng thành nhiều vị trí JDBC không?
6. Vì sao đầu vào `[19, 11]` không bảo đảm kết quả theo thứ tự đó?
7. INSERT có foreach nhiều nhóm VALUES có mặc nhiên là executor BATCH không?

### Gợi ý trả lời

1. `ids` là tên hợp đồng đã công bố bằng annotation; các alias mặc định của đường truyền không annotation không nên được giả định tồn tại ở đây.
2. Nhiều tham số được đóng gói khác với một collection đơn. Đặt tên tường minh cho cả hai giúp XML ổn định.
3. Dùng `length`; List/Collection mới có `size()`.
4. Không. Phải quyết định theo nghiệp vụ; trong ví dụ, rỗng có nghĩa không chọn dòng nào.
5. Không. Dùng foreach hoặc một thiết kế kiểu dữ liệu đặc thù đã cấu hình riêng.
6. `IN` xác định tập điều kiện, không sắp xếp kết quả theo thứ tự phần tử. Cần hợp đồng ORDER BY hoặc bước sắp xếp riêng.
7. Không. Một SQL nhiều dòng và cơ chế JDBC batch là hai cách thực thi khác nhau.

Một collection có tên rõ ràng cần đi cùng hợp đồng về null, rỗng, phần tử và thứ tự. Đặt tên bằng `@Param`, truy cập đúng đường dẫn và bind từng giá trị bằng `#{...}` giúp Mapper dễ đọc, đồng thời làm các nhánh SQL động có thể dự đoán và kiểm thử được.