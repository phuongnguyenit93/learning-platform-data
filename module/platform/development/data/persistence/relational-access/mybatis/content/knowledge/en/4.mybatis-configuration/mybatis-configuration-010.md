# Cấu hình ánh xạ tự động và quy ước tên thuộc tính

## 1. Mục tiêu và phạm vi

Trong chương **Cấu hình** của module **MYBATIS**, ánh xạ tự động giúp giảm việc khai báo lặp lại khi tên cột trong kết quả SQL có quan hệ rõ ràng với tên thuộc tính Java. Cơ chế này hữu ích vì lập trình viên vẫn chủ động viết SQL, nhưng không phải mô tả lại từng cặp cột–thuộc tính trong mọi truy vấn đơn giản.

Ví dụ, bảng dùng tên `display_name`, còn lớp Java dùng `displayName`. MyBatis có thể nối hai tên đó theo cấu hình. Tuy nhiên, nó không tự hiểu rằng `contact_address` chắc chắn là thuộc tính `email`, cũng không tự xây dựng chính xác mọi đồ thị đối tượng từ một câu JOIN.

Bài học tập trung vào kết quả SELECT: cách nhận diện tên cột, tìm thuộc tính đích và chọn phạm vi tự động ánh xạ. Đây là nền tảng để kết hợp Mapper, SqlSession, resultMap và TypeHandler một cách nhất quán, trước khi đánh giá tác động của SQL động, cache, batch hoặc tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Cấu hình `mapUnderscoreToCamelCase` và `autoMappingBehavior`.
- Phân biệt nhãn cột, tên cột vật lý và tên thuộc tính Java.
- Kết hợp mapping tường minh với mapping tự động.
- Nhận diện giới hạn khi dùng JOIN, thuộc tính lồng và kiểu Map.
- Chọn cách phát hiện cột không được ánh xạ và cách xử lý SQL NULL.

## 2. Từ một dòng SQL đến đối tượng Java

Với một truy vấn trả đối tượng, MyBatis cần xác định:

```text
Tên/nhãn cột trong ResultSet
    -> Thuộc tính đích trong lớp Java
    -> Kiểu Java cần nhận
    -> TypeHandler phù hợp
    -> Đọc giá trị và gán vào đối tượng
```

Ánh xạ tự động chủ yếu giảm phần khai báo tên cột tương ứng với thuộc tính. TypeHandler vẫn cần chuyển giá trị JDBC thành kiểu Java phù hợp.

Ví dụ:

| Cột hoặc nhãn kết quả | Thuộc tính Java | Điều kiện để ánh xạ theo quy ước |
| --- | --- | --- |
| `id` | `id` | Tên tương ứng trực tiếp |
| `DISPLAYNAME` | `displayName` | MyBatis có thể tìm thuộc tính không phân biệt hoa thường |
| `display_name` | `displayName` | Bật quy tắc underscore sang camelCase hoặc dùng alias/mapping tường minh |
| `email_address` | `email` | Cần alias hoặc mapping tường minh vì khác tên theo ngữ nghĩa |

Điều kiện còn lại là lớp đích phải có cách nhận dữ liệu và kiểu tương thích. Bật quy tắc tên không tự tạo thuộc tính còn thiếu hoặc sửa kiểu Java sai.

## 3. Quy ước tên thuộc tính Java

Trong lớp JavaBean thông thường:

```java
public class UserRow {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Tên thuộc tính là `displayName`. Nó không phải `getDisplayName`, `setDisplayName` hoặc `display_name`.

MyBatis sử dụng cơ chế phản chiếu để tìm nơi nhận dữ liệu. Tùy cấu trúc lớp, nó có thể làm việc với accessor, trường hoặc constructor mapping. Trong bài này, ví dụ dùng JavaBean có constructor không tham số và getter/setter để giảm các yếu tố cần suy luận.

Với đối tượng bất biến, constructor nhiều đối số hoặc record, cần xem xét riêng cách khởi tạo và ánh xạ constructor. Cấu hình đổi tên underscore không tự giải quyết mọi vấn đề thứ tự đối số, tên tham số và kiểu constructor.

Một quy ước dễ duy trì là:

- Tên cột dùng `snake_case`.
- Thuộc tính Java dùng `camelCase`.
- Các tên khác nhau về ý nghĩa được nối bằng alias hoặc resultMap.
- Không tạo nhiều thuộc tính chỉ khác nhau về hoa thường rồi kỳ vọng MyBatis phân biệt theo ý đồ nghiệp vụ.

## 4. mapUnderscoreToCamelCase

### 4.1. Bật quy tắc trong XML

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true" />
</settings>
```

Trong cấu hình mặc định thông thường của MyBatis 3, giá trị này là `false`.

Khi bật, những tên như:

```text
display_name -> displayName
created_at   -> createdAt
account_id   -> accountId
```

có thể được nhận diện trong quá trình tìm thuộc tính Java cho mapping tự động.

Đây là quy tắc kết nối tên, không phải một phép chuyển đổi dữ liệu. Nó không thay đổi giá trị của cột, không đổi tên cột trong database và không thêm alias vào câu SQL.

### 4.2. Cấu hình bằng API Java

```java
Configuration configuration = new Configuration(environment);
configuration.setMapUnderscoreToCamelCase(true);
```

Ví dụ giả định `environment` đã được tạo và cần import `org.apache.ibatis.session.Configuration`. Nên xác định cấu hình lúc xây dựng factory, trước khi ứng dụng phục vụ các yêu cầu.

Không nên thay setting của một factory đang chạy theo từng lời gọi Mapper để đáp ứng những quy ước tên khác nhau. Dùng mapping cục bộ cho các ngoại lệ sẽ dễ kiểm soát hơn.

### 4.3. Không áp dụng quy tắc này như phép đổi tên mọi nơi

Nếu Mapper nhận một đối tượng có thuộc tính `displayName`, placeholder tham số vẫn cần chỉ đúng thuộc tính đó:

```xml
#{displayName}
```

Không nên viết `#{display_name}` rồi kỳ vọng setting ánh xạ kết quả tự đổi nó thành `displayName` trên đường đọc tham số.

Tương tự, một `<result property="...">` nên ghi đúng tên thuộc tính Java. Cấu hình tự động không phải lý do để dùng tên thuộc tính không tồn tại trong mapping tường minh.

## 5. autoMappingBehavior: tự động đến mức nào?

Setting này quyết định phạm vi tự động ánh xạ khi resultMap không có lựa chọn cục bộ khác.

| Giá trị | Ý nghĩa chính |
| --- | --- |
| `NONE` | Tắt ánh xạ tự động theo chính sách toàn cục |
| `PARTIAL` | Tự động ánh xạ đối với những result map không có ánh xạ kết quả lồng tương ứng |
| `FULL` | Cho phép tự động ánh xạ cả trong các trường hợp có ánh xạ kết quả lồng |

Giá trị mặc định thông thường là `PARTIAL`.

Ví dụ cấu hình:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
</settings>
```

### 5.1. PARTIAL không có nghĩa là chỉ đọc một phần cột ngẫu nhiên

Tên `PARTIAL` nói về phạm vi áp dụng cơ chế tự động khi có mapping lồng, không phải việc MyBatis chọn một vài cột bất kỳ rồi bỏ các cột còn lại.

Với một đối tượng phẳng dùng `resultType`, `PARTIAL` vẫn có thể ánh xạ đầy đủ các cột có tên và kiểu phù hợp.

### 5.2. FULL không có nghĩa là hiểu đầy đủ nghiệp vụ

`FULL` mở rộng phạm vi tự động. Nó không biết cột `id` trong một dòng JOIN thuộc về người dùng hay phòng ban nếu thiết kế cột và mapping không phân biệt rõ.

Do đó, bật FULL chỉ để một truy vấn hết thiếu dữ liệu có thể che giấu vấn đề thiết kế resultMap. Với kết quả lồng, cần ưu tiên nhãn cột duy nhất và mapping có chủ đích.

### 5.3. NONE vẫn có thể được ghi đè tại resultMap

Có thể kiểm soát cục bộ:

```xml
<resultMap id="userMap" type="example.persistence.UserRow"
           autoMapping="true">
    <id property="id" column="user_id" />
</resultMap>
```

Giá trị `autoMapping` trên resultMap là lựa chọn trực tiếp cho result map đó. Nó giúp bật hoặc tắt hành vi theo phạm vi cụ thể thay vì phải đổi setting chung cho mọi truy vấn.

Ngược lại, `autoMapping="false"` hữu ích khi muốn mapping chỉ dựa trên các thành phần đã khai báo tường minh.

## 6. Ví dụ hoàn chỉnh: đối tượng phẳng và quy ước snake_case

Giả sử bảng `app_user` có các cột `id`, `display_name`, `email`, `status`. Truy vấn chỉ lấy ba cột đầu để tạo mô hình đọc.

### 6.1. Lớp kết quả

```java
package example.persistence;

public class UserRow {
    private Long id;
    private String displayName;
    private String email;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

### 6.2. Mapper interface

```java
package example.persistence;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    List<UserRow> findByStatus(@Param("status") String status);
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.UserMapper">
    <select id="findByStatus" resultType="example.persistence.UserRow">
        SELECT id, display_name, email
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>
</mapper>
```

Với `mapUnderscoreToCamelCase=true` và `autoMappingBehavior=PARTIAL`, MyBatis có thể ánh xạ `display_name` sang `displayName`.

`resultType` chỉ kiểu của một phần tử kết quả, không phải `java.util.List`. Mapper trả `List<UserRow>` vì có thể có nhiều dòng, còn mỗi dòng được ánh xạ thành một `UserRow`.

Để thực thi, dự án còn cần DataSource, JDBC driver, schema và dữ liệu, đăng ký Mapper và nạp XML tương ứng. Đoạn SQL và lớp Java ở trên không tự tạo bảng hoặc factory.

### 6.4. Khi tắt quy tắc underscore

Nếu không dùng resultMap hoặc alias và `mapUnderscoreToCamelCase=false`, cột `display_name` không tự trở thành thuộc tính `displayName` chỉ vì người đọc thấy hai tên gần giống nhau.

Các thuộc tính `id` và `email` có thể vẫn nhận dữ liệu bình thường. Vì thế, một lỗi quy ước tên có thể tạo đối tượng “đúng một phần” thay vì làm toàn bộ truy vấn thất bại.

Cần kiểm tra giá trị từng thuộc tính quan trọng, không chỉ kiểm tra danh sách có số phần tử mong đợi.

## 7. Nhãn cột, alias và useColumnLabel

JDBC phân biệt tên cột với nhãn cột. MyBatis có setting `useColumnLabel`, mặc định thông thường là `true`, để dùng nhãn cột do ResultSet cung cấp.

Ví dụ:

```sql
SELECT id, display_name AS displayName, email
FROM app_user
```

Khi driver trả alias làm nhãn cột và MyBatis dùng nhãn cột, `displayName` có thể khớp trực tiếp với thuộc tính Java, kể cả khi không bật underscore sang camelCase.

Một alias cũng giải quyết sự khác biệt về ý nghĩa:

```sql
SELECT contact_address AS email
FROM legacy_user
```

Không có quy tắc underscore nào tự suy ra `contact_address` là `email`. Alias thể hiện quyết định của người viết SQL.

### 7.1. Chọn alias hay resultMap?

| Tình huống | Cách thường dễ hiểu |
| --- | --- |
| Tên cột đúng quy ước snake_case | Bật underscore mapping cho đối tượng phẳng |
| Một vài tên khác biệt trong truy vấn riêng | Alias SQL hoặc resultMap cục bộ |
| Nhiều truy vấn cùng dùng quy tắc đặc thù | resultMap có thể tái sử dụng |
| Kết quả JOIN có quan hệ lồng | Alias duy nhất và resultMap tường minh |
| Một thuộc tính cần chuyển đổi kiểu đặc biệt | Mapping chỉ định TypeHandler phù hợp |

Driver có thể chuẩn hóa hoa thường của identifier và alias không đặt trong dấu ngoặc kép. MyBatis có cơ chế tìm thuộc tính không phân biệt hoa thường, nhưng khi làm việc với tên đặc biệt hoặc Map vẫn phải kiểm chứng nhãn mà driver thực sự trả về.

Đổi `useColumnLabel=false` chỉ để thử khắc phục một mapping có thể làm các alias đang dùng ở truy vấn khác mất ý nghĩa. Nên xác định driver và nhãn cột trước khi đổi setting toàn cục.

## 8. Kết hợp resultMap tường minh với ánh xạ tự động

Giả sử truy vấn cũ trả `user_id`, `display_name` và `email`. Thuộc tính Java vẫn là `id`, `displayName`, `email`.

```xml
<resultMap id="userMap" type="example.persistence.UserRow"
           autoMapping="true">
    <id property="id" column="user_id" />
</resultMap>

<select id="findLegacyUsers" resultMap="userMap">
    SELECT user_id, display_name, email
    FROM legacy_user
    ORDER BY user_id
</select>
```

Ở đây:

- `user_id` được ánh xạ tường minh vào `id`.
- `display_name` có thể ánh xạ tự động vào `displayName` nếu bật underscore mapping.
- `email` có thể khớp trực tiếp.

MyBatis không cần ánh xạ tự động lại cùng những phần đã được mô tả tường minh theo mapping tương ứng. Cách kết hợp này giúp giảm khai báo nhưng vẫn thể hiện các ngoại lệ quan trọng.

Nếu muốn mọi cột phải được mô tả rõ:

```xml
<resultMap id="strictUserMap" type="example.persistence.UserRow"
           autoMapping="false">
    <id property="id" column="user_id" />
    <result property="displayName" column="display_name" />
    <result property="email" column="email" />
</resultMap>
```

Với `autoMapping=false`, không nên kỳ vọng một cột mới tự được gán chỉ vì tên của nó khớp thuộc tính. Bạn phải cập nhật mapping khi hợp đồng kết quả thay đổi.

## 9. JOIN và thuộc tính lồng: khi quy ước tên chưa đủ

Giả sử mỗi người dùng có thể thuộc một phòng ban. Kết quả Java có dạng:

```text
UserView
    id
    displayName
    department
        id
        name
```

Một câu SQL như sau gây khó kiểm soát:

```sql
SELECT u.id, u.display_name, d.id, d.name
FROM app_user u
LEFT JOIN department d ON d.id = u.department_id
```

Có hai cột cùng tên `id`. Quy tắc camelCase không biết cột nào cần gán vào `UserView.id`, cột nào cần gán vào `department.id`.

Hãy đặt nhãn rõ ràng:

```sql
SELECT u.id AS user_id,
       u.display_name,
       d.id AS dept_id,
       d.name AS dept_name
FROM app_user u
LEFT JOIN department d ON d.id = u.department_id
ORDER BY u.id
```

Mapping minh họa:

```xml
<resultMap id="departmentMap"
           type="example.persistence.DepartmentRow"
           autoMapping="false">
    <id property="id" column="id" />
    <result property="name" column="name" />
</resultMap>

<resultMap id="userViewMap"
           type="example.persistence.UserView"
           autoMapping="false">
    <id property="id" column="user_id" />
    <result property="displayName" column="display_name" />
    <association property="department"
                 resultMap="departmentMap"
                 columnPrefix="dept_"
                 notNullColumn="id" />
</resultMap>
```

Ví dụ giả định `DepartmentRow` có thuộc tính `id`, `name`, còn `UserView` có `id`, `displayName`, `department` cùng cách khởi tạo và gán dữ liệu thích hợp.

`columnPrefix="dept_"` làm các cột `id` và `name` trong mapping phòng ban được đọc theo các nhãn `dept_id`, `dept_name` của truy vấn này. `notNullColumn="id"` được xét cùng tiền tố để xác định trường hợp quan hệ có dữ liệu theo cột ID.

Cấu hình này giúp biểu đạt rõ trường hợp LEFT JOIN không có phòng ban thay vì để cơ chế tự động đoán từ các cột phía người dùng.

Với mapping lồng, bật FULL có thể khiến những cột còn chưa được mô tả đi vào đối tượng không mong muốn nếu tên thuộc tính trùng. Alias riêng, `columnPrefix` và mapping có phạm vi rõ ràng giúp tránh rủi ro đó. FULL không phải biện pháp thay thế thiết kế kết quả JOIN.

## 10. Phát hiện cột không được ánh xạ

Setting `autoMappingUnknownColumnBehavior` điều khiển phản ứng khi quá trình tự động gặp cột không xác định được thuộc tính hoặc không tìm được ánh xạ kiểu phù hợp trong phạm vi xử lý tương ứng.

| Giá trị | Hành vi khái quát |
| --- | --- |
| `NONE` | Không thực hiện hành động cảnh báo/lỗi theo setting này |
| `WARNING` | Ghi cảnh báo qua cơ chế logging tương ứng |
| `FAILING` | Ném lỗi khi phát hiện trường hợp không xác định trong ánh xạ tự động |

Mặc định thông thường là `NONE`.

Ví dụ cấu hình để phát hiện sớm trong một môi trường kiểm tra:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
    <setting name="autoMappingUnknownColumnBehavior" value="FAILING" />
</settings>
```

Ví dụ SELECT có cột `temporary_note` nhưng lớp đích không có thuộc tính tương ứng có thể làm lộ lỗi theo chính sách này, nếu cột đi qua nhánh ánh xạ tự động.

Có hai giới hạn cần hiểu:

1. Đây không phải công cụ so khớp schema toàn bộ. Nếu truy vấn không trả một cột mà thuộc tính Java mong đợi, setting này không tự chứng minh rằng mọi thuộc tính bắt buộc đã có dữ liệu.
2. Với FULL và kết quả lồng, các cột dành cho đối tượng khác có thể tạo cảnh báo hoặc lỗi không đúng với kỳ vọng của người cấu hình nếu không giới hạn mapping rõ ràng.

Nếu dùng `WARNING`, cần cấu hình logging để cảnh báo thực sự được quan sát. Nếu dùng `autoMapping=false`, các cột được chủ động bỏ qua không nhất thiết đi qua cơ chế phát hiện này như khi tự động ánh xạ.

## 11. SQL NULL và giá trị mặc định của thuộc tính

### 11.1. callSettersOnNulls

Setting `callSettersOnNulls` có giá trị mặc định thông thường là `false`. Nó ảnh hưởng việc gán giá trị null qua cơ chế mapping tương ứng, gồm cả tình huống đưa giá trị null vào Map.

Ví dụ lớp có giá trị khởi tạo:

```java
public class ContactRow {
    private String email = "chưa cập nhật";

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Nếu cột `email` là SQL NULL và việc gán null bị bỏ qua, giá trị khởi tạo có thể vẫn còn. Khi đó, đối tượng Java không thể hiện trực tiếp SQL NULL theo cách bạn có thể kỳ vọng.

Cấu hình:

```xml
<setting name="callSettersOnNulls" value="true" />
```

cho phép các lần gán null phù hợp được thực hiện, nhưng không làm cho kiểu nguyên thủy như `int` hoặc `boolean` có thể nhận Java null.

Nếu dữ liệu cần phân biệt số 0 với không có số, hãy cân nhắc kiểu wrapper như `Integer` hoặc `Long`, đồng thời bảo đảm TypeHandler giữ đúng ngữ nghĩa NULL.

### 11.2. Một dòng toàn NULL và returnInstanceForEmptyRow

`returnInstanceForEmptyRow` là setting khác, mặc định thông thường là `false`. Nó liên quan đến việc trả một đối tượng rỗng hay null khi các giá trị của dòng được ánh xạ đều rỗng theo cơ chế tương ứng.

Không nhầm hai câu hỏi:

```text
Có gán null vào từng thuộc tính không?
    -> callSettersOnNulls

Có tạo/giữ đối tượng cho một kết quả toàn giá trị null không?
    -> returnInstanceForEmptyRow và cấu trúc result mapping
```

Với quan hệ LEFT JOIN, còn cần xem `notNullColumn`, các cột định danh và mapping lồng. Không bật một setting toàn cục chỉ để sửa một trường hợp quan hệ chưa được mô tả đúng.

## 12. Khi kiểu kết quả là Map

Ví dụ:

```xml
<select id="findRawUser" resultType="map">
    SELECT id, display_name
    FROM app_user
    WHERE id = #{id}
</select>
```

`Map` không có một thuộc tính JavaBean tên `displayName` để MyBatis tìm như đối với `UserRow`. Các key thường dựa trên tên hoặc nhãn cột mà driver cung cấp.

Vì vậy, không nên kỳ vọng `mapUnderscoreToCamelCase=true` tự đổi mọi key `display_name` thành `displayName` trong kết quả Map.

Nếu API cần bộ key ổn định:

- Có thể chọn alias rõ ràng và kiểm chứng cách driver trả nhãn.
- Có thể chuyển Map sang mô hình dữ liệu theo hợp đồng riêng.
- Có thể dùng DTO khi hình dạng kết quả đã biết và cần kiểm soát tên, kiểu dữ liệu tốt hơn.

Ngoài ra, một cột có giá trị NULL có thể liên quan đến việc key có được đưa vào Map hay không theo cấu hình gán null. Kiểm tra số key không thay thế kiểm tra giá trị dữ liệu và hợp đồng API.

## 13. Kết hợp cấu hình theo một chính sách nhất quán

Với một dự án có quy ước cột snake_case và DTO JavaBean camelCase, có thể khởi đầu bằng:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
    <setting name="autoMappingUnknownColumnBehavior" value="WARNING" />
</settings>
```

Đây là một phương án chính sách, không phải cấu hình tối ưu cho mọi dự án. Cần thống nhất:

- Các truy vấn phẳng được dùng resultType khi tên và kiểu rõ ràng.
- Ngoại lệ về tên hoặc kiểu dùng alias, resultMap hoặc TypeHandler tường minh.
- Kết quả JOIN có nhãn cột duy nhất và mapping lồng được review riêng.
- Cách xử lý NULL phải phù hợp với mô hình Java và hợp đồng nghiệp vụ.
- Các cảnh báo ánh xạ được theo dõi, không chỉ bật rồi bỏ qua.

Trong MyBatis thuần có thể cấu hình XML hoặc API Java. Trong Spring Boot cần dùng đúng đường cấu hình mà SqlSessionFactory thực tế nhận được. Khi có nhiều factory, không suy ra rằng sửa một cấu hình sẽ tự áp dụng cho mọi nguồn dữ liệu.

Những setting này cần được hoàn thiện lúc xây dựng cấu hình. Đừng dùng việc thay đổi setting đang chạy như cách xử lý riêng lẻ cho từng Mapper.

## 14. Kiểm chứng và chẩn đoán

| Biểu hiện | Điều cần kiểm tra |
| --- | --- |
| `id` và `email` có dữ liệu, `displayName` là null | Tên cột, underscore mapping, alias và thuộc tính Java |
| Alias trong SQL không có tác dụng như dự kiến | `useColumnLabel` và metadata do driver trả |
| Một cột thừa bị bỏ qua âm thầm | Chính sách unknown column và phạm vi tự động mapping |
| Bật FULL làm JOIN gán dữ liệu lạ | Nhãn cột trùng, thuộc tính trùng và resultMap lồng |
| SQL NULL nhưng Java còn giá trị khởi tạo | `callSettersOnNulls`, kiểu thuộc tính và setter |
| Map không có key camelCase | Không áp dụng nhầm quy tắc JavaBean vào key Map |
| Tên khớp nhưng đọc giá trị lỗi | Kiểu Java, kiểu JDBC và TypeHandler |
| Cấu hình đã sửa nhưng không đổi hành vi | Factory thực tế, vòng đời cấu hình và môi trường tích hợp |

Một kiểm thử tích hợp hữu ích cần kiểm tra nội dung từng thuộc tính quan trọng, không chỉ số dòng. Nên có ít nhất các trường hợp:

1. Cột snake_case ánh xạ sang thuộc tính camelCase.
2. Alias giải quyết tên khác về ý nghĩa.
3. SQL NULL được biểu diễn đúng theo hợp đồng.
4. Một cột không có thuộc tính tương ứng được xử lý đúng chính sách.
5. LEFT JOIN không có bản ghi phía con không tạo đối tượng mang dữ liệu nhầm.
6. Kiểu dữ liệu tùy chỉnh được chuyển đổi bằng handler mong muốn.

Mock Mapper có thể giúp kiểm thử service, nhưng không chứng minh cấu hình ánh xạ thực tế. Cần chạy truy vấn với cấu hình, driver và schema đại diện để kiểm chứng ranh giới JDBC–Java.

Các trường hợp trên là hướng dẫn áp dụng trong dự án; không phải xác nhận rằng các ví dụ của bài đã được chạy trong môi trường hiện tại.

## 15. Tự kiểm tra

1. Bật `mapUnderscoreToCamelCase` có đổi tên cột trong database không?
2. Vì sao `email_address` chưa chắc tự đi vào thuộc tính `email`?
3. `PARTIAL` có nghĩa là chỉ ánh xạ một số cột ngẫu nhiên không?
4. Khi nào nên dùng `autoMapping=false` trên resultMap?
5. Vì sao FULL cần thận trọng với JOIN và đối tượng lồng?
6. Setting phát hiện unknown column có chứng minh mọi thuộc tính bắt buộc đã có dữ liệu không?
7. Vì sao Map trả về chưa chắc có key `displayName` dù đã bật underscore mapping?
8. `callSettersOnNulls=true` có cho phép gán null vào thuộc tính `int` không?

**Gợi ý trả lời:**

1. Không. Nó tham gia việc nhận diện tên thuộc tính Java trong mapping tự động.
2. Hai tên khác nhau về ngữ nghĩa, không chỉ khác dấu gạch dưới; cần alias hoặc mapping tường minh.
3. Không. Nó giới hạn phạm vi tự động trong các trường hợp có mapping kết quả lồng.
4. Khi muốn kiểm soát hoàn toàn các cột–thuộc tính được ánh xạ, đặc biệt ở kết quả phức tạp hoặc hợp đồng cần tường minh.
5. Nhiều cột có thể trùng tên thuộc tính của các đối tượng khác nhau; tự động rộng hơn không đồng nghĩa hiểu đúng quan hệ.
6. Không. Nó chủ yếu phản ứng với những cột không được xác định trong đường tự động, không tự xác nhận các thuộc tính bị thiếu cột nguồn.
7. Map dùng key từ kết quả theo cơ chế riêng; quy tắc tìm thuộc tính JavaBean không tự chuyển mọi key.
8. Không. Kiểu nguyên thủy không nhận Java null; cần kiểu và chính sách dữ liệu phù hợp.

Ánh xạ tự động phát huy tốt khi tên và hình dạng kết quả có quy ước rõ ràng. Khi truy vấn có ngoại lệ về tên, kiểu hoặc quan hệ, hãy dùng alias và resultMap để biến các quyết định đó thành cấu hình nhìn thấy được, thay vì để cơ chế tự động suy đoán thay cho hợp đồng dữ liệu.