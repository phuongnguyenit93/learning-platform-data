# Trả kết quả dạng Map và vai trò của @MapKey

## 1. Mục tiêu và phạm vi

Trong chương **Mapper** của module **MYBATIS**, kiểu `Map` có thể diễn đạt hai nhu cầu rất khác nhau: lưu các cột của một dòng hoặc tạo bảng tra cứu cho nhiều đối tượng. Phân biệt hai nhu cầu này là điều kiện để chọn đúng chữ ký phương thức, cấu hình kết quả và annotation `@MapKey`.

MyBatis cho phép chủ động viết SQL, ánh xạ tham số và nhận kết quả Java theo cấu trúc mong muốn. `Map` là một lựa chọn cho cấu trúc đó; nó không thay thế việc xác định hình dạng kết quả, kiểu dữ liệu và tính duy nhất của khóa.

Sau bài học, bạn có thể:

- Phân biệt `Map<String, Object>`, `List<Map<String, Object>>` và `Map<Long, UserSummary>`.
- Giải thích chính xác `@MapKey` chọn khóa từ đâu.
- Kết hợp `@MapKey` với kết quả DTO hoặc Map của từng dòng.
- Dự đoán hành vi khi không có dữ liệu, khóa trùng hoặc khóa NULL.
- Nhận diện giới hạn về thứ tự, kiểu JDBC và việc gom nhóm một–nhiều.

Các ví dụ dùng MyBatis 3, giả định DataSource, JDBC driver, schema và Mapper đã được cấu hình phù hợp trước khi gọi.

## 2. Hai cấp cấu trúc cần phân biệt

### 2.1. Map biểu diễn một dòng

Một dòng SQL:

```text
id | display_name | email
10 | An Nguyễn    | an@example.com
```

có thể trở thành:

```text
{
  "id": 10,
  "displayName": "An Nguyễn",
  "email": "an@example.com"
}
```

Map này chứa dữ liệu của **một bản ghi**. Key là tên được mapping lựa chọn, value là giá trị của từng cột hoặc thuộc tính đã ánh xạ.

Chữ ký thường gặp:

```java
Map<String, Object> findRawById(@Param("id") Long id);
```

Không cần `@MapKey` chỉ để biểu diễn một dòng dưới dạng Map.

### 2.2. Map làm bảng tra cứu nhiều kết quả

Với nhiều người dùng, có thể muốn:

```text
{
  10: UserSummary(id=10, displayName="An Nguyễn"),
  20: UserSummary(id=20, displayName="Bình Trần")
}
```

Map này có một entry cho mỗi khóa tra cứu. Value là một đối tượng kết quả hoàn chỉnh, không phải một cột riêng lẻ.

Chữ ký tương ứng:

```java
@MapKey("id")
Map<Long, UserSummary> indexByStatus(@Param("status") String status);
```

`@MapKey("id")` yêu cầu lấy thuộc tính `id` từ mỗi đối tượng `UserSummary` đã được ánh xạ để làm key của Map ngoài.

### 2.3. Bảng đối chiếu

| Hợp đồng Java | Ý nghĩa | Có cần @MapKey cho nhu cầu này? |
| --- | --- | --- |
| `Map<String, Object>` | Một dòng gồm nhiều giá trị đặt tên | Không |
| `List<Map<String, Object>>` | Nhiều dòng, mỗi dòng là một Map | Không |
| `List<UserSummary>` | Nhiều dòng/đối tượng theo mapping | Không |
| `Map<Long, UserSummary>` | Nhiều đối tượng được đánh chỉ mục theo ID | Có trong cách khai báo Mapper thông thường |
| `Map<Long, Map<String, Object>>` | Nhiều Map dòng được đánh chỉ mục theo ID | Có trong cách khai báo Mapper thông thường |

Đừng chỉ nhìn thấy từ `Map` rồi thêm annotation. Hãy xác định đang mô tả một dòng hay đang đánh chỉ mục cả tập kết quả.

## 3. @MapKey hoạt động sau bước ánh xạ từng kết quả

Với phương thức Map có `@MapKey`, luồng khái niệm là:

```text
SQL trả các dòng
    -> Ánh xạ thành các đối tượng kết quả
    -> Đọc thuộc tính được chỉ định bởi @MapKey
    -> Đưa từng đối tượng vào Map ngoài bằng khóa đó
```

Có thể hình dung bằng mã Java gần tương đương:

```java
Map<Long, UserSummary> index = new HashMap<>();
for (UserSummary user : users) {
    index.put(user.getId(), user);
}
```

Đây là mô hình giải thích, không phải mã MyBatis cần bạn tự viết để annotation có tác dụng. Ở đường thực thi tương ứng, Mapper sử dụng khả năng như `SqlSession.selectMap` để tạo cấu trúc đánh chỉ mục.

Điểm quan trọng là `@MapKey` chọn **thuộc tính của kết quả Java đã ánh xạ**, không trực tiếp chọn một tên cột bất kỳ trong SQL.

Nếu SQL có:

```sql
SELECT user_id FROM legacy_user
```

và resultMap đưa `user_id` vào thuộc tính Java `id`, annotation thường là:

```java
@MapKey("id")
```

không phải `@MapKey("user_id")` trên DTO không có thuộc tính đó.

Với value là Map dòng, đường dẫn key cần tương ứng với key thật của Map dòng sau ánh xạ. Vì vậy, phải kiểm soát cả mapping bên trong lẫn khóa bên ngoài.

## 4. Ví dụ đầy đủ với DTO làm value

Giả sử bảng `app_user` có các cột `id`, `display_name`, `email`, `team_id`, `status`. Cột `id` là khóa chính; `team_id` biểu diễn nhóm của người dùng.

### 4.1. Mô hình kết quả

```java
package example.persistence;

public class UserSummary {
    private Long id;
    private String displayName;
    private Long teamId;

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

    public Long getTeamId() {
        return teamId;
    }

    public void setTeamId(Long teamId) {
        this.teamId = teamId;
    }
}
```

### 4.2. Mapper interface

```java
package example.persistence;

import java.util.List;
import java.util.Map;

import org.apache.ibatis.annotations.MapKey;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    List<UserSummary> findByStatus(@Param("status") String status);

    @MapKey("id")
    Map<Long, UserSummary> indexByStatus(@Param("status") String status);

    Map<String, Object> findRawById(@Param("id") Long id);

    List<Map<String, Object>> findRawByStatus(@Param("status") String status);

    @MapKey("id")
    Map<Long, Map<String, Object>> indexRawByStatus(
        @Param("status") String status
    );
}
```

### 4.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.UserMapper">
    <resultMap id="userSummaryMap"
               type="example.persistence.UserSummary"
               autoMapping="false">
        <id property="id" column="user_id" javaType="java.lang.Long" />
        <result property="displayName" column="display_name" />
        <result property="teamId" column="team_id"
                javaType="java.lang.Long" />
    </resultMap>

    <resultMap id="rawUserMap" type="map" autoMapping="false">
        <id property="id" column="user_id" javaType="java.lang.Long" />
        <result property="displayName" column="display_name"
                javaType="java.lang.String" />
        <result property="email" column="email"
                javaType="java.lang.String" />
    </resultMap>

    <sql id="summaryColumns">
        id AS user_id, display_name, team_id
    </sql>

    <sql id="rawColumns">
        id AS user_id, display_name, email
    </sql>

    <select id="findByStatus" resultMap="userSummaryMap">
        SELECT <include refid="summaryColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>

    <select id="indexByStatus" resultMap="userSummaryMap">
        SELECT <include refid="summaryColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>

    <select id="findRawById" resultMap="rawUserMap">
        SELECT <include refid="rawColumns" />
        FROM app_user
        WHERE id = #{id}
    </select>

    <select id="findRawByStatus" resultMap="rawUserMap">
        SELECT <include refid="rawColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>

    <select id="indexRawByStatus" resultMap="rawUserMap">
        SELECT <include refid="rawColumns" />
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>
</mapper>
```

Hai statement `findByStatus` và `indexByStatus` có cùng SQL nhưng khác hợp đồng nhận tập kết quả. Mỗi tên phương thức vẫn cần statement ID tương ứng; `@MapKey` không tự đổi phương thức này sang statement của phương thức kia.

Trong `rawUserMap`, `property="displayName"` xác định key trong Map dòng. `javaType` tường minh giúp giá trị như `id` có kiểu Java dự kiến thay vì chỉ dựa vào suy luận từ metadata JDBC.

Việc tách resultMap DTO và resultMap Map dòng cũng giúp thấy rõ: Map ngoài do `@MapKey` tạo ra không phải đối tượng mà từng dòng SQL được ánh xạ trực tiếp vào.

### 4.4. Sử dụng

```java
try (SqlSession session = factory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);

    Map<Long, UserSummary> users = mapper.indexByStatus("ACTIVE");
    UserSummary user = users.get(10L);

    Map<String, Object> rawUser = mapper.findRawById(10L);
    Map<Long, Map<String, Object>> rawIndex =
        mapper.indexRawByStatus("ACTIVE");
}
```

Ví dụ cần import `SqlSession`, `Map` và các lớp kết quả tương ứng. `factory` phải được xây dựng trước, có Mapper và XML đã nạp đúng.

`users.get(10L)` tìm theo key kiểu Long. Giá trị bên trong `rawIndex.get(10L)` là Map của một người dùng, ví dụ có key `id`, `displayName`, `email` theo resultMap.

Các kết quả thông thường trong ví dụ đã được vật chất hóa. Chúng không phải Cursor đọc dần; không nên hiểu cấu trúc Map là một cơ chế streaming dữ liệu lớn.

## 5. Một Map dòng không cần @MapKey

Phương thức:

```java
Map<String, Object> findRawById(@Param("id") Long id);
```

không có `@MapKey`, nên trường hợp này thể hiện lấy một kết quả có cấu trúc Map. SQL và resultMap phải tương ứng với một dòng mong đợi.

Trong đường SELECT một kết quả thông thường:

- Không có dòng: có thể trả `null`.
- Có một kết quả: trả Map dòng.
- Có nhiều kết quả: có thể ném `TooManyResultsException`.

Không nên dùng `Map<String, Object>` để nhận tùy ý nhiều dòng rồi kỳ vọng tên cột làm key và các dòng tự được gom thành danh sách bên trong.

Nếu muốn tất cả dòng ở dạng Map, dùng:

```java
List<Map<String, Object>> findRawByStatus(@Param("status") String status);
```

Nếu muốn tra cứu các dòng đó bằng ID, dùng Map ngoài với `@MapKey` như ví dụ.

Đặc biệt, khai báo `Map<Long, UserSummary>` mà quên `@MapKey` không có nghĩa MyBatis tự suy ra ID từ generic đầu tiên. Phương thức Map không có annotation có thể đi qua đường lấy một kết quả, dẫn đến lỗi số lượng kết quả hoặc kết quả không tương thích với kỳ vọng của bên gọi.

## 6. resultType nói về value từng kết quả, không phải Map ngoài

Với:

```java
@MapKey("id")
Map<Long, UserSummary> indexByStatus(@Param("status") String status);
```

nếu dùng `resultType` thay cho resultMap, kiểu cần khai báo là kiểu từng đối tượng:

```xml
<select id="indexByStatus" resultType="example.persistence.UserSummary">
    SELECT id,
           display_name AS displayName,
           team_id AS teamId
    FROM app_user
    WHERE status = #{status}
</select>
```

Ví dụ này là lựa chọn thay thế cho statement cùng tên trong phần trước, không phải một định nghĩa bổ sung để nạp đồng thời.

Không đặt `resultType="java.util.Map"` chỉ vì phương thức ngoài cùng trả Map nếu bạn vẫn mong mỗi value là `UserSummary`.

Ngược lại, với:

```java
@MapKey("id")
Map<Long, Map<String, Object>> indexRawByStatus(...);
```

thì mỗi value mới là Map dòng. Khi đó có thể dùng `resultType="map"` với nhãn cột phù hợp hoặc resultMap Map tường minh như ví dụ.

Sự khác nhau nằm ở **kiểu value của từng phần tử**, còn `@MapKey` quyết định cách tổ chức tập phần tử thành Map ngoài.

## 7. Tên key: thuộc tính DTO, key Map và nhãn cột

### 7.1. Khi value là DTO

`@MapKey("id")` đọc thuộc tính `id` trên đối tượng đã ánh xạ. Nếu DTO chỉ có `userId`, cần dùng tên phù hợp:

```java
@MapKey("userId")
Map<Long, SomeUserView> indexUsers();
```

`SomeUserView` là lớp minh họa có thuộc tính `userId` và được mapping tương ứng. MyBatis không tự coi mọi tên `id`, `userId`, `user_id` là cùng một đường dẫn key.

### 7.2. Khi value là Map dòng

Nếu dùng `resultType="map"` và SQL trả cột `USER_ID`, Map dòng có thể dùng key theo nhãn mà driver cung cấp. `@MapKey("id")` không tự tạo key `id` còn thiếu bên trong Map đó.

Setting `mapUnderscoreToCamelCase` phục vụ việc tìm thuộc tính Java theo quy ước trong mapping tương ứng. Nó không bảo đảm tự đổi mọi key của kết quả Map thành camelCase.

Để ổn định tên, có thể dùng resultMap tường minh, như `rawUserMap` đã đặt key `id` từ cột `user_id`. Alias SQL cũng là một lựa chọn, nhưng cần kiểm chứng cách driver xử lý hoa thường của alias.

### 7.3. Khóa có thể dùng đường dẫn thuộc tính

MyBatis có cơ chế đọc thuộc tính từ kết quả bằng đường dẫn. Tuy nhiên, với khóa lồng cần bảo đảm đối tượng trung gian và giá trị cuối tồn tại đúng như hợp đồng.

Trong hầu hết bảng tra cứu đơn giản, một thuộc tính phẳng, ổn định và không null như ID giúp cấu hình dễ đọc và tránh những tình huống thiếu dữ liệu trong đường dẫn.

## 8. Khóa trùng: entry sau có thể thay entry trước

Giả sử sau bước ánh xạ có ba đối tượng:

```text
UserSummary(id=10, teamId=1)
UserSummary(id=20, teamId=1)
UserSummary(id=30, teamId=2)
```

Nếu chọn:

```java
@MapKey("teamId")
Map<Long, UserSummary> indexByTeam();
```

hai đối tượng đầu có cùng key `1`. Cơ chế đưa vào Map thông thường dùng thao tác `put`, nên đối tượng đến sau có thể thay đối tượng trước dưới cùng key.

`@MapKey` không tự báo lỗi khóa trùng, không tự chọn người dùng “mới nhất” theo nghiệp vụ và không tự tạo một danh sách value.

Ngay cả khi SQL có `ORDER BY`, việc “dòng cuối thắng” chỉ mô tả tác động của thứ tự xử lý lên Map, không phải một chiến lược lựa chọn dữ liệu đáng tin cậy nếu hợp đồng SQL chưa biểu đạt điều đó.

Nếu cần một kết quả cho mỗi nhóm theo quy tắc cụ thể, hãy diễn đạt quy tắc trong SQL hoặc xử lý tường minh rồi kiểm thử. Nếu mọi người dùng đều cần được giữ, không dùng Map có value đơn cho khóa teamId bị lặp.

Ngoài ra, một cột là khóa chính ở bảng gốc chưa bảo đảm mỗi kết quả truy vấn phẳng có key khác nhau. JOIN một–nhiều có thể làm cùng ID xuất hiện nhiều lần. Cần xét tính duy nhất của **kết quả sau mapping**, không chỉ của một bảng nguồn.

## 9. @MapKey không phải GROUP BY và không tự gom danh sách

Khai báo một Map theo nhóm với value là List không khiến MyBatis tự tập hợp các dòng dưới từng key:

```text
Map<teamId, List<UserSummary>>
```

Đây là cấu trúc gom nhóm một–nhiều, khác với thao tác đánh chỉ mục mỗi kết quả bằng một thuộc tính.

Nếu đã có danh sách DTO, có thể gom nhóm trong Java:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<UserSummary> users = mapper.findByStatus("ACTIVE");

Map<Long, List<UserSummary>> usersByTeam = users.stream()
    .collect(Collectors.groupingBy(UserSummary::getTeamId));
```

Ví dụ này giả định mọi `teamId` trong danh sách đều khác null. Nếu có người dùng chưa thuộc nhóm, cần xác định chính sách riêng trước khi dùng cách gom nhóm đó.

Nếu nhu cầu là trả về đối tượng nhóm có collection người dùng, một resultMap có `collection` cùng SQL thích hợp có thể phù hợp hơn. SQL `GROUP BY` lại dùng để tổng hợp dữ liệu theo quy tắc SQL; nó không tương đương việc nhóm các đối tượng Java vào danh sách.

## 10. Khóa NULL và không có kết quả

### 10.1. Khóa NULL không được tự bảo vệ bởi annotation

Nếu thuộc tính key là null, việc đưa vào Map phụ thuộc khả năng chấp nhận null key của loại Map được sử dụng. Một Map cho phép null có thể chỉ giữ một entry dưới khóa null; các kết quả khác cũng có khóa null sẽ thay nhau ở entry đó.

Không dùng `@MapKey` như một ràng buộc NOT NULL. Cần bảo vệ bằng schema, SQL hoặc kiểm tra dữ liệu theo hợp đồng.

Với Map dòng, key mong muốn không tồn tại cũng có thể dẫn đến giá trị khóa không như dự kiến. Với DTO và đường dẫn thuộc tính không hợp lệ, có thể gặp lỗi phản chiếu. Phải phân biệt “thuộc tính có giá trị null” với “đặt sai tên thuộc tính”.

### 10.2. Không có dòng

Với đường tạo Map tra cứu thông thường, truy vấn không có kết quả thường trả một Map rỗng. Điều này khác với phương thức lấy một Map dòng, vốn có thể trả null khi không có bản ghi.

| Phương thức | Khi không có dữ liệu tương ứng |
| --- | --- |
| Lấy một dòng dạng Map | Thường là null |
| Lấy List các Map dòng | Thường là List rỗng |
| Lấy Map tra cứu bằng @MapKey | Thường là Map rỗng |

Các trường hợp dữ liệu toàn NULL hoặc cấu hình resultMap đặc biệt cần được kiểm tra riêng; không đánh đồng chúng với truy vấn không có dòng.

### 10.3. Cột NULL trong Map dòng

Nếu một cột như `email` là SQL NULL, sự hiện diện của key `email` có thể chịu ảnh hưởng của `callSettersOnNulls`. Với cấu hình không gán null tương ứng, Map có thể không chứa key đó.

Hai phép kiểm tra có ý nghĩa khác nhau:

```java
rawUser.containsKey("email");
rawUser.get("email");
```

`get` trả null không đủ để kết luận rằng key tồn tại và cột đã được ánh xạ thành null. Nếu API yêu cầu mọi key luôn có mặt, cần thiết kế mapping và cấu hình phù hợp rồi kiểm thử trực tiếp.

## 11. Kiểu key phải được ánh xạ đúng

Generic `Map<Long, UserSummary>` không tự biến mọi số do JDBC trả về thành Long. Khi lấy key từ thuộc tính `id` của DTO kiểu Long, mapping của thuộc tính đó giúp tạo hợp đồng rõ ràng.

Với Map dòng không chỉ định kiểu, driver và metadata có thể ảnh hưởng kiểu Java của giá trị. Một con số nhìn giống `10` trên log vẫn có thể là `Integer`, `Long` hoặc một kiểu số khác.

Trong Java:

```java
Long.valueOf(10L).equals(Integer.valueOf(10)); // false
```

Do đó, `index.get(10L)` có thể không tìm được một key thực tế là Integer có giá trị số 10.

Ví dụ đầy đủ đã khai báo:

```xml
<id property="id" column="user_id" javaType="java.lang.Long" />
```

để thể hiện kiểu key mong muốn. TypeHandler tương ứng tham gia chuyển giá trị JDBC thành kiểu Java đó. Với kiểu key tùy chỉnh, cần bảo đảm ánh xạ, `equals` và `hashCode` đúng; generic trong chữ ký không thay thế các điều kiện này.

`@MapKey` cũng không ghép tự động nhiều cột thành một khóa composite. Nếu cần khóa ghép, hãy thiết kế mô hình khóa và cách xây dựng bảng tra cứu có chủ đích.

## 12. Thứ tự, phân trang và bộ nhớ

### 12.1. Thứ tự Map không tự được bảo đảm

SQL có `ORDER BY id` giúp xác định thứ tự kết quả mà truy vấn trả về. Nhưng Map kết quả không mặc nhiên giữ thứ tự đó; loại Map do cơ chế tạo đối tượng sử dụng có thể không có cam kết thứ tự chèn.

Nếu API cần một danh sách có thứ tự, `List` thường diễn đạt trực tiếp hơn. Nếu thật sự cần Map có thứ tự, cần kiểm soát loại Map hoặc tự chuyển đổi sang cấu trúc phù hợp và kiểm thử hợp đồng.

Không dựa vào thứ tự tình cờ của `HashMap` trong một lần chạy để xây giao diện hoặc kết quả xuất dữ liệu.

### 12.2. Map chỉ chứa dữ liệu đã truy vấn

Nếu SQL được phân trang, Map chỉ đánh chỉ mục tập dữ liệu của trang đó. Không tìm được key trong Map không chứng minh bản ghi không tồn tại ở database.

Tương tự, nếu dùng `RowBounds`, không mặc định rằng MyBatis đã tự viết lại SQL thành phân trang hiệu quả tại máy chủ. Cần kiểm tra cơ chế phân trang và SQL thực tế của dự án.

### 12.3. Đánh chỉ mục có chi phí bộ nhớ

Đường tạo Map tra cứu thông thường phải nhận các kết quả và xây cấu trúc Map trong bộ nhớ. Với nhiều dữ liệu, còn có chi phí entry, key và đối tượng value.

`@MapKey` thuận tiện cho một tập kết quả có giới hạn, cần nhiều lần tra cứu theo khóa trong cùng luồng xử lý. Nó không phải công cụ giảm bộ nhớ khi đọc hàng triệu bản ghi.

Với dữ liệu lớn, hãy giới hạn phạm vi truy vấn, phân trang hoặc cân nhắc Cursor/ResultHandler cùng quản lý tài nguyên phù hợp. Chọn cấu trúc theo cách tiêu thụ dữ liệu thực tế.

## 13. Phạm vi trách nhiệm của annotation

| Yêu cầu | @MapKey có tự thực hiện không? |
| --- | --- |
| Chọn một thuộc tính kết quả làm khóa Map ngoài | Có |
| Tạo WHERE theo khóa | Không |
| Bảo đảm khóa duy nhất hoặc khác NULL | Không |
| Gom nhiều value cùng khóa thành List | Không |
| Tự chuyển mọi key số thành Long | Không |
| Bảo đảm thứ tự duyệt Map | Không |
| Tạo cache dùng chung cho ứng dụng | Không |
| Tự commit giao dịch | Không |

Nếu gọi Mapper nhiều lần, sự tồn tại của Map trả về không tự tạo một cache toàn cục. Cache cục bộ, cache cấp hai và cache ứng dụng có phạm vi và chính sách khác.

Khi tích hợp Spring Boot, `@MapKey` vẫn là một phần hợp đồng kết quả Mapper. Giao dịch và vòng đời session tuân theo cấu hình MyBatis-Spring; annotation không thay thế các thành phần đó.

Nếu chuyển Map có key số thành JSON, tầng serialization có thể biểu diễn key theo quy tắc của JSON và thư viện sử dụng. Không suy ra rằng hình dạng bên ngoài API sẽ giữ nguyên kiểu Long của key Java.

## 14. Kiểm chứng và chẩn đoán

| Biểu hiện | Điều cần kiểm tra |
| --- | --- |
| Map có ít entry hơn số đối tượng kỳ vọng | Key trùng, key NULL hoặc số đối tượng đã thay đổi qua mapping lồng |
| Truy vấn nhiều dòng nhưng báo TooManyResultsException | Phương thức Map có thiếu @MapKey trong nhu cầu đánh chỉ mục không |
| Có key null hoặc lỗi đọc thuộc tính | Tên trong @MapKey có khớp kết quả Java không |
| `get(10L)` không ra kết quả dù log có số 10 | Kiểu thực tế của key và quy tắc equals |
| Map dòng có key USER_ID nhưng cần id | Nhãn cột, alias, driver và resultMap |
| Cột NULL biến thành key bị thiếu | Cấu hình gán null và mapping Map dòng |
| Duyệt Map không đúng thứ tự SQL | Loại Map và hợp đồng thứ tự |
| Map chỉ có dữ liệu một phần | WHERE, phân trang và phạm vi truy vấn |

Trong kiểm thử tích hợp, nên có:

1. Hai dòng có ID khác nhau để kiểm tra key và value.
2. Một truy vấn không có kết quả để xác nhận Map rỗng.
3. Một tình huống có key trùng để hiểu hành vi mất entry và sửa thiết kế nếu không được phép.
4. Một trường nullable trong Map dòng để kiểm tra sự hiện diện của key.
5. Xác nhận kiểu runtime của key, không chỉ giá trị hiển thị.
6. Một truy vấn JOIN đại diện nếu bảng tra cứu được xây từ dữ liệu nhiều bảng.

Mock Mapper chỉ kiểm tra được cách service dùng một Map đã dựng sẵn. Nó không chứng minh MyBatis đọc đúng thuộc tính @MapKey hoặc mapping đúng kiểu key qua JDBC.

Các tình huống này là hướng dẫn áp dụng trong dự án, không phải xác nhận rằng các ví dụ đã được chạy trong môi trường hiện tại.

## 15. Tự kiểm tra

1. Vì sao phương thức trả `Map<String, Object>` cho một dòng không cần @MapKey?
2. Với DTO có thuộc tính `id` nhận dữ liệu từ cột `user_id`, annotation chọn key nên tham chiếu tên nào?
3. Hai người dùng cùng teamId có tự trở thành một List dưới key teamId không?
4. Generic `Map<Long, ...>` có tự ép mọi key số thành Long không?
5. Có ORDER BY trong SQL thì Map có chắc giữ thứ tự không?
6. Khi Map tra cứu không có key 99, có thể kết luận database không có bản ghi ID 99 không?
7. Vì sao cần kiểm tra cả containsKey và get khi cột có thể NULL?

**Gợi ý trả lời:**

1. Map đó là hình dạng của một kết quả, không phải cấu trúc đánh chỉ mục nhiều kết quả.
2. Dùng tên thuộc tính Java `id`; mapping đã xử lý sự khác biệt với tên cột.
3. Không. Value đơn dưới cùng khóa có thể bị thay thế; muốn gom nhóm cần cấu trúc và bước xử lý phù hợp.
4. Không. Kiểu thực tế đến từ đối tượng hoặc Map dòng đã được ánh xạ.
5. Không. Thứ tự duyệt còn phụ thuộc loại Map.
6. Không, vì truy vấn có thể có điều kiện lọc hoặc chỉ trả một trang dữ liệu.
7. get trả null có thể biểu thị key không có mặt hoặc có mặt với value null; hai trạng thái có thể khác nhau theo hợp đồng API.

Hãy chọn rõ hai lớp hợp đồng: **mỗi kết quả được ánh xạ thành gì, và tập kết quả được tổ chức theo cách nào**. `@MapKey` xử lý lớp tổ chức thành Map tra cứu; tính đúng của tên thuộc tính, kiểu key, tính duy nhất và phạm vi dữ liệu vẫn phải được thiết kế trong SQL và mapping.