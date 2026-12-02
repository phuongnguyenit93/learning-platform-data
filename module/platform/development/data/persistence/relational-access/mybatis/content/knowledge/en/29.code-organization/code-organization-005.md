# Quy ước tên statement, tham số và `resultMap`

Tên trong MyBatis không chỉ để người đọc mã hiểu ý định. `namespace`, statement `id`, tên trong `@Param`, đường dẫn trong `#{...}` và `resultMap` là những phần của hợp đồng liên kết Java với SQL. Sai một tên có thể làm mapper không tìm được statement, không đọc được tham số hoặc ánh xạ thiếu dữ liệu.

Một bộ quy ước tốt cần đáp ứng hai mục tiêu: phản ánh đúng hành vi của truy vấn và giúp các tên ở interface, XML, log, kiểm thử khớp với nhau. Bài này xây dựng một quy ước có thể áp dụng cho dự án MyBatis; các tên minh họa là lựa chọn của dự án, không phải những tiền tố mà framework bắt buộc.

## 1. Bản đồ các tên cần phân biệt

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Interface mapper | `com.example.user.persistence.UserMapper` | API Java cho các thao tác SQL |
| XML namespace | `com.example.user.persistence.UserMapper` | Phạm vi tên của mapper |
| Statement ID ngắn | `findSummaryById` | Tên thao tác trong namespace |
| Statement ID đầy đủ | `com.example.user.persistence.UserMapper.findSummaryById` | Định danh mapped statement trong configuration |
| Tên tham số | `criteria`, `tenantId`, `user` | Tên được tham chiếu từ SQL |
| Property Java | `displayName` | Thuộc tính trên đối tượng tham số hoặc kết quả |
| Column hoặc column label | `display_name`, `user_display_name` | Tên cột hoặc alias mà JDBC cung cấp |
| Result map ID | `userSummaryMap` | Tên quy tắc ánh xạ kết quả |
| SQL fragment ID | `userSearchPredicate` | Tên đoạn SQL dùng lại qua `<include>` |

Không gọi tất cả các tên này là “tên query”. Mỗi loại có một cơ chế tra cứu riêng. Ví dụ, `userSummaryMap` là một cấu hình ánh xạ, không phải statement có thể gọi để thực thi SQL.

## 2. `namespace` đi theo tên đầy đủ của interface mapper

Với interface:

```java
package com.example.user.persistence;

public interface UserMapper {
    UserSummaryRow findSummaryById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

XML tương ứng:

```xml
<mapper namespace="com.example.user.persistence.UserMapper">
    <!-- Các statement và resultMap của mapper. -->
</mapper>
```

Trong cách tổ chức mapper interface thông thường, dùng tên đầy đủ của interface làm namespace giúp MyBatis liên kết phương thức Java với statement.

Không dùng đường dẫn resource hoặc tên file làm namespace:

```text
mapper/user/UserMapper.xml          -- Đường dẫn resource
com.example.user.persistence.UserMapper -- Namespace
```

Hai giá trị có thể được tổ chức gần nhau để dễ tìm, nhưng không đồng nghĩa. File XML còn phải được nạp vào đúng configuration; namespace đúng không tự khiến một resource chưa đăng ký được đọc.

Quy ước thực hành:

- Mỗi interface mapper có một namespace rõ ràng.
- XML dùng đúng tên package và class, kể cả chữ hoa/thường.
- Khi đổi package, cập nhật namespace và các tham chiếu đầy đủ liên quan.
- Nếu tách XML thành nhiều resource, quản lý rõ quyền sở hữu ID và việc nạp resource; không để hai file vô tình định nghĩa cùng statement.

## 3. Statement ID trùng với tên phương thức mapper

Một phương thức:

```java
UserSummaryRow findSummaryById(...);
```

đi với:

```xml
<select id="findSummaryById" resultMap="userSummaryMap">
    ...
</select>
```

Định danh đầy đủ là:

```text
com.example.user.persistence.UserMapper.findSummaryById
```

`MappedStatement.getId()` trả định danh statement, nên tên này còn có thể xuất hiện trong log, metrics, thông báo lỗi và kiểm thử. Tên mang ý nghĩa giúp chẩn đoán tốt hơn những ID như `select1`, `queryData` hoặc `getListNew`.

Không ghép số lượng tham số hoặc tên kiểu Java vào ID chỉ để mô phỏng chữ ký phương thức. MyBatis không phân biệt các mapped statement trong cùng namespace bằng danh sách kiểu tham số như cơ chế overload của Java.

### Tránh overload phương thức mapper cho các SQL khác nhau

Ví dụ gây nhầm lẫn:

```java
UserSummaryRow findById(long id);
UserSummaryRow findById(String externalId);
```

Cả hai cùng có tên `findById`; không thể tạo hai statement XML khác nhau có cùng ID trong một namespace rồi mong MyBatis tự chọn theo kiểu `long` hay `String`.

Đặt tên khác theo ý nghĩa:

```java
UserSummaryRow findByInternalId(@Param("id") long id);
UserSummaryRow findByExternalId(@Param("externalId") String externalId);
```

Các biến thể SQL theo `databaseId` là một cơ chế cấu hình riêng cho nhiều database, không phải cách cung cấp overload theo tham số Java.

## 4. Chọn động từ và số lượng có chủ đích

Một quy ước nhất quán có thể là:

| Dạng thao tác | Tên gợi ý | Ý nghĩa nên rõ |
|---|---|---|
| Đọc tối đa một bản ghi | `findById`, `findByEmail` | Có thể không tìm thấy |
| Đọc một projection | `findSummaryById` | Không trả toàn bộ dữ liệu người dùng |
| Đọc nhiều bản ghi | `findSummaries`, `findByTenantId` | Trả collection |
| Đọc một trang | `findPage`, hoặc tên kết hợp với đối tượng trang | Có hợp đồng phân trang rõ |
| Đếm | `countMatching`, `countSummaries` | Tập dữ liệu được đếm phải xác định |
| Thêm một bản ghi | `insert` hoặc `insertUser` | Không hàm ý tự quyết định update |
| Sửa một nhóm trường | `updateProfile`, `changeStatus` | Nêu rõ phạm vi thay đổi |
| Xóa theo định danh | `deleteById` | Có điều kiện đích cụ thể |
| Xóa mềm | `markDeletedById`, `deactivateById` | Không gây hiểu nhầm là xóa vật lý |

Framework không gán ngữ nghĩa đặc biệt cho từ `find` hay `get`. Nếu dự án dùng `selectById`, `selectPage`, hãy dùng nhất quán. Sự khác nhau giữa “không tìm thấy thì trả null” và “không tìm thấy thì ném lỗi” thường được service hoặc kiểu trả về thể hiện; chỉ đặt tên `get` không tự thay đổi hành vi MyBatis.

Các tên như `save` dễ mơ hồ nếu không biết nó insert, update hay upsert. Nếu dùng, phải có hợp đồng rõ và SQL tương ứng. Không để một tên ngắn che đi hành vi ghi có ảnh hưởng lớn.

## 5. Tên tham số: ưu tiên `@Param` ở ranh giới mapper

```java
import org.apache.ibatis.annotations.Param;

UserSummaryRow findSummaryById(
    @Param("tenantId") long tenantId,
    @Param("id") long id
);
```

XML:

```xml
WHERE u.tenant_id = #{tenantId}
  AND u.id = #{id}
```

Tên trong `@Param` là tên được SQL dùng, không phải tên cột. Nó nên theo `camelCase` và diễn đạt vai trò của giá trị.

Không dựa vào những tên tự sinh như `param1`, `param2` hoặc những tên gắn với cách biên dịch như `arg0`. MyBatis có cơ chế nhận diện tên tham số thực khi cấu hình và thông tin bytecode phù hợp, nhưng dùng `@Param` rõ ràng giúp hợp đồng không phụ thuộc ngầm vào tùy chọn compiler.

Ngay cả với một tham số đơn giản, tên `@Param("id")` cũng làm ý định rõ hơn. Không suy ra rằng một biểu thức bất kỳ hoạt động với tham số đơn sẽ hoạt động giống vậy khi phương thức được thêm tham số thứ hai.

## 6. Đối tượng điều kiện nên có một tên gốc ổn định

Ví dụ tìm kiếm cần điều kiện và cửa sổ phân trang:

```java
List<UserSummaryRow> findSummaries(
    @Param("criteria") UserSearchCriteria criteria,
    @Param("page") PageWindow page
);

long countSummaries(
    @Param("criteria") UserSearchCriteria criteria
);
```

Đường dẫn trong XML:

```xml
#{criteria.tenantId}
#{criteria.statusCode}
#{page.limit}
#{page.offset}
```

Một JavaBean điều kiện có thể là:

```java
public final class UserSearchCriteria {
    private final long tenantId;
    private final String statusCode;

    public UserSearchCriteria(long tenantId, String statusCode) {
        this.tenantId = tenantId;
        this.statusCode = statusCode;
    }

    public long getTenantId() {
        return tenantId;
    }

    public String getStatusCode() {
        return statusCode;
    }
}
```

Và cửa sổ trang:

```java
public final class PageWindow {
    private final int limit;
    private final long offset;

    public PageWindow(int limit, long offset) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }
        if (offset < 0) {
            throw new IllegalArgumentException("Invalid offset");
        }
        this.limit = limit;
        this.offset = offset;
    }

    public int getLimit() {
        return limit;
    }

    public long getOffset() {
        return offset;
    }
}
```

Khi chọn tiền tố `criteria`, hãy dùng nó trong mọi statement nhận đối tượng đó. Không để một statement dùng `#{statusCode}`, statement khác dùng `#{criteria.statusCode}` nhưng cả hai lại nhận cùng một kiểu theo hai cách khó nhận biết.

Tên gốc cũng là một hợp đồng: đổi `@Param("criteria")` thành `@Param("filter")` đòi hỏi đổi các biểu thức SQL, `test` và fragment liên quan.

## 7. Tên trong `#{...}` và tên trong `test` phải thống nhất

```xml
<if test="criteria.statusCode != null">
    AND u.status_code = #{criteria.statusCode}
</if>
```

Điều kiện dùng OGNL và placeholder tham số cùng trỏ đến một cấu trúc tham số. Sai ở một bên có thể khiến nhánh SQL không được tạo như dự kiến hoặc khiến quá trình gán tham số thất bại.

Ví dụ không thống nhất:

```xml
<if test="criteria.status != null">
    AND u.status_code = #{criteria.statusCode}
</if>
```

Nếu đối tượng chỉ có property `statusCode`, tên `status` không trở thành alias của nó chỉ vì cột database là `status_code`.

Tên property phải theo API Java mà MyBatis có thể đọc, không theo cách viết `snake_case` của database. Cấu hình `mapUnderscoreToCamelCase` phục vụ ánh xạ kết quả không tự đổi mọi biểu thức tham số thành tên property đúng.

## 8. Collection và biến `<foreach>` có tên riêng

```java
List<UserSummaryRow> findByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);
```

```xml
AND u.id IN
<foreach collection="ids"
         item="id"
         index="itemIndex"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Ở đây:

- `ids` là tên tham số collection.
- `id` là biến phần tử trong phạm vi vòng lặp.
- `itemIndex` là biến chỉ mục; chỉ cần đặt hoặc sử dụng khi có nhu cầu.

Với danh sách đối tượng:

```xml
<foreach collection="users" item="user" separator=",">
    (#{user.tenantId}, #{user.displayName}, #{user.email})
</foreach>
```

Tránh dùng cùng một tên cho đối tượng gốc và biến lặp lồng nhau. Những tên như `item`, `item2`, `data` chỉ nên dùng khi ngữ nghĩa thật sự hiển nhiên; `user`, `role` hoặc `orderLine` giúp đọc truy vấn dễ hơn.

Nếu danh sách rỗng không có ý nghĩa hợp lệ, service hoặc mapper adapter phải từ chối hay trả kết quả rỗng theo hợp đồng. Không tự bỏ điều kiện `IN` rồi biến một thao tác có đích giới hạn thành truy vấn hoặc cập nhật toàn bộ dữ liệu.

Không phụ thuộc vào tên additional parameter mà MyBatis phát sinh nội bộ khi xử lý vòng lặp. Đó không phải tên API để ứng dụng tự xây dựng hoặc lưu lại.

## 9. Đặt tên `resultMap` theo loại kết quả

Các tên có ý nghĩa:

```text
userSummaryMap
userDetailMap
userWithRolesMap
orderHeaderMap
orderWithLinesMap
```

Tên nên giúp trả lời “map này tạo loại đối tượng và mức dữ liệu nào?”. Tránh các tên như `map1`, `defaultMap2`, `newResultMap`.

Hậu tố `Map` chỉ là quy ước đặt tên cho cấu hình ánh xạ. Một `resultMap` tên `userSummaryMap` hoàn toàn có thể tạo `UserSummaryRow`; nó không có nghĩa kết quả Java là `java.util.Map`.

Ví dụ:

```xml
<resultMap id="userSummaryMap"
           type="com.example.user.persistence.UserSummaryRow"
           autoMapping="false">
    <id column="user_id" property="id"/>
    <result column="user_display_name" property="displayName"/>
    <result column="user_email" property="email"/>
    <result column="user_status_code" property="statusCode"/>
</resultMap>
```

Kiểu `UserSummaryRow` trong ví dụ cần có các property tương ứng với getter/setter hoặc cơ chế ánh xạ được cấu hình phù hợp. `autoMapping="false"` thể hiện lựa chọn dùng mapping tường minh cho map này; nó không phải yêu cầu bắt buộc của mọi dự án.

## 10. Alias cột và property Java thuộc hai không gian tên khác nhau

```sql
SELECT u.id AS user_id,
       u.display_name AS user_display_name,
       u.email AS user_email,
       u.status_code AS user_status_code
FROM app_user u
```

Ánh xạ:

```xml
<result column="user_display_name" property="displayName"/>
```

- `column` trỏ đến column label mà truy vấn trả ra.
- `property` trỏ đến thuộc tính Java của đối tượng kết quả.

Không dùng `column="u.display_name"` chỉ vì SQL tham chiếu bảng bằng alias `u`. Nếu truy vấn đã trả label `user_display_name`, mapping cần dùng label đó.

Với join, alias rõ đặc biệt quan trọng. Hai bảng đều có `id`, `name` hoặc `status` sẽ tạo sự mơ hồ nếu dùng `SELECT *` hoặc label trùng nhau.

Cần kiểm tra cách driver và database xử lý chữ hoa/thường của label, nhất là khi dùng identifier có quote. Một quy ước nhất quán vẫn phải được xác nhận trên hệ quản trị mục tiêu.

## 11. `columnPrefix` giúp tái sử dụng mapping quan hệ

Ví dụ một vai trò có mapping cơ bản:

```xml
<resultMap id="roleMap"
           type="com.example.user.persistence.RoleRow">
    <id column="id" property="id"/>
    <result column="name" property="name"/>
</resultMap>
```

Một kết quả người dùng có vai trò chính:

```xml
<resultMap id="userWithPrimaryRoleMap"
           type="com.example.user.persistence.UserWithRoleRow">
    <id column="user_id" property="id"/>
    <result column="user_display_name" property="displayName"/>
    <association property="primaryRole"
                 resultMap="roleMap"
                 columnPrefix="role_"/>
</resultMap>
```

SQL cần cung cấp các label tương ứng:

```sql
SELECT u.id AS user_id,
       u.display_name AS user_display_name,
       r.id AS role_id,
       r.name AS role_name
FROM app_user u
LEFT JOIN app_role r ON r.id = u.primary_role_id
```

Mapping con dùng `id`, `name`; `columnPrefix="role_"` tạo cách tham chiếu tới `role_id`, `role_name`. Không đồng thời sửa mapping con thành `role_id` rồi vẫn thêm prefix `role_`, vì khi đó tên được tìm sẽ không còn như dự kiến.

Nếu một map có quan hệ hoặc collection phức tạp, tên nên phản ánh mức dữ liệu đó thay vì tái dùng tên `userSummaryMap` cho một đồ thị khác hẳn.

## 12. Một ví dụ XML thống nhất từ đầu đến cuối

Với `findSummaryById`, `findSummaries` và `countSummaries`, có thể tổ chức:

```xml
<mapper namespace="com.example.user.persistence.UserMapper">

    <resultMap id="userSummaryMap"
               type="com.example.user.persistence.UserSummaryRow"
               autoMapping="false">
        <id column="user_id" property="id"/>
        <result column="user_display_name" property="displayName"/>
        <result column="user_email" property="email"/>
        <result column="user_status_code" property="statusCode"/>
    </resultMap>

    <sql id="userSummaryColumns">
        u.id AS user_id,
        u.display_name AS user_display_name,
        u.email AS user_email,
        u.status_code AS user_status_code
    </sql>

    <sql id="userSearchPredicate">
        WHERE u.tenant_id = #{criteria.tenantId}
        <if test="criteria.statusCode != null">
            AND u.status_code = #{criteria.statusCode}
        </if>
    </sql>

    <select id="findSummaryById" resultMap="userSummaryMap">
        SELECT <include refid="userSummaryColumns"/>
        FROM app_user u
        WHERE u.tenant_id = #{tenantId}
          AND u.id = #{id}
    </select>

    <select id="findSummaries" resultMap="userSummaryMap">
        SELECT <include refid="userSummaryColumns"/>
        FROM app_user u
        <include refid="userSearchPredicate"/>
        ORDER BY u.id ASC
        LIMIT #{page.limit} OFFSET #{page.offset}
    </select>

    <select id="countSummaries" resultType="long">
        SELECT COUNT(*)
        FROM app_user u
        <include refid="userSearchPredicate"/>
    </select>

</mapper>
```

Ví dụ phân trang dùng dialect hỗ trợ `LIMIT ... OFFSET ...`; thay cú pháp khi dùng database khác. Quy ước đặt tên không làm SQL tự trở nên độc lập dialect.

Các tên có quan hệ rõ:

- `findSummaries` và `countSummaries` cùng nhận `criteria`.
- `userSearchPredicate` dựa trên tên gốc đó và cùng alias bảng `u`.
- `userSummaryColumns` cung cấp đúng label mà `userSummaryMap` yêu cầu.
- `findSummaryById` không dùng fragment điều kiện tìm kiếm vì nó có hợp đồng tham số khác.

SQL fragment là tái sử dụng văn bản SQL. Nó không tự có danh sách tham số độc lập hay tự đổi alias cho nơi gọi. Tên fragment nên kèm một phạm vi rõ và các giả định của nó cần nhìn thấy được.

## 13. `keyProperty` cũng phải theo tên gốc của tham số

Giả sử thêm người dùng bằng đối tượng có property `id` mutable:

```java
int insert(@Param("user") UserInsertRow user);
```

XML:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="user.id"
        keyColumn="id">
    INSERT INTO app_user (
        tenant_id,
        display_name,
        email,
        status_code
    )
    VALUES (
        #{user.tenantId},
        #{user.displayName},
        #{user.email},
        #{user.statusCode}
    )
</insert>
```

Vì đối tượng được đặt dưới tên `user`, cả placeholder và đường dẫn nhận khóa sinh đều theo gốc đó:

```text
#{user.email}
keyProperty="user.id"
```

`keyColumn="id"` là tên cột khóa ở database; `keyProperty="user.id"` là đường dẫn property Java nhận kết quả. Hai khái niệm không thay thế cho nhau. Khả năng trả khóa còn phụ thuộc database, driver và cách insert đang dùng.

Giá trị trả về `int` của mapper insert biểu thị số dòng chịu tác động theo cơ chế cập nhật, không phải ID mới. ID được điền vào đối tượng theo cấu hình generated key và khả năng hỗ trợ thực tế.

Nếu đổi chữ ký từ một đối tượng không bọc sang `@Param("user")`, phải kiểm tra lại `keyProperty` cùng các biểu thức tham số. Chỉ đổi interface mà giữ XML cũ có thể làm việc đọc hoặc ghi property sai đường dẫn.

## 14. Tham chiếu nội bộ và tham chiếu đầy đủ

Trong cùng namespace:

```xml
<select id="findSummaryById" resultMap="userSummaryMap">
    ...
</select>
```

Khi chủ động dùng map từ namespace khác, tham chiếu đầy đủ giúp tránh mơ hồ:

```xml
resultMap="com.example.user.persistence.UserMapper.userSummaryMap"
```

Tương tự, tham chiếu `<include refid="...">` cần trỏ đúng fragment và namespace. Đừng dùng đường dẫn file XML làm `refid`.

Không nên biến mọi result map thành tài nguyên dùng chung giữa nhiều tính năng chỉ để giảm vài dòng XML. Một thay đổi ở map dùng chung có thể ảnh hưởng nhiều truy vấn; tên và phạm vi sở hữu phải phản ánh mức tái sử dụng thực sự cần thiết.

Nếu dùng annotation mapper, các tên khai báo qua `@Results(id = "...")` và tham chiếu qua `@ResultMap` cũng cần tuân theo quy ước nhất quán. Tránh định nghĩa trùng cấu hình ánh xạ bằng cả XML và annotation trong cùng phạm vi mà không có thiết kế rõ.

## 15. Không dùng tên tham số để hợp thức hóa `${...}`

Một tên có vẻ hợp lệ như `sortColumn` không làm giá trị của nó trở thành SQL an toàn:

```xml
ORDER BY ${sortColumn}
```

`${...}` là chèn văn bản trực tiếp; `#{...}` là cơ chế tham số hóa giá trị. Tên tham số chỉ giúp tra cứu dữ liệu, không kiểm tra quyền sử dụng một tên bảng, cột hoặc biểu thức SQL.

Nếu API có lựa chọn sắp xếp, ánh xạ một tập giá trị cho phép sang các đoạn SQL cố định, chẳng hạn dùng `<choose>` hoặc chọn statement thích hợp. Không dùng dữ liệu request làm tên statement hay đoạn SQL tùy ý chỉ vì các chuỗi đó theo đúng quy ước `camelCase`.

Quy ước tên là công cụ tổ chức và kiểm tra hợp đồng; nó không thay thế validation hay phân quyền.

## 16. Kiểm thử liên kết Java và XML

Những kiểm thử có giá trị gồm:

1. Nạp đúng configuration và mapper XML để phát hiện ID trùng hoặc tham chiếu không hợp lệ.
2. Gọi từng phương thức mapper với bộ tham số hợp lệ.
3. Bật và tắt các nhánh SQL động để phát hiện property chỉ được dùng trong một nhánh.
4. Kiểm tra mapping của các cột có alias, nhất là các field dễ bị để `null` khi tên sai.
5. Kiểm tra collection rỗng, một phần tử và nhiều phần tử theo hợp đồng.
6. Kiểm tra generated key thực sự được điền vào đúng property.

Khởi tạo ứng dụng thành công không chứng minh mọi đường dẫn tham số đúng. Một biểu thức chỉ được đánh giá khi nhánh SQL tương ứng được thực thi.

Có thể kiểm tra trực tiếp sự tồn tại của một statement bằng configuration:

```java
String statementId =
    "com.example.user.persistence.UserMapper.findSummaryById";

assertTrue(configuration.hasStatement(statementId));
```

Kiểm tra này xác nhận định danh được đăng ký. Nó chưa xác nhận SQL hợp lệ trên database, tham số được bind đúng hay result map điền đủ dữ liệu; những điều đó cần lời gọi tích hợp thực tế.

## 17. Cách chẩn đoán lỗi theo loại tên

| Biểu hiện | Nhóm tên cần kiểm tra |
|---|---|
| Không tìm thấy bound statement | Namespace, statement ID, tên phương thức và resource đã nạp |
| Báo không tìm thấy parameter | `@Param`, tên gốc và đường dẫn property trong XML |
| Nhánh `<if>` không hoạt động hoặc lỗi | Biểu thức `test` và property trên criteria |
| Không tìm thấy result map | `resultMap` ID và namespace tham chiếu |
| Không tìm thấy SQL fragment | `refid`, namespace và resource chứa fragment |
| Một field kết quả luôn `null` | Column label, alias, property và cấu hình ánh xạ |
| Generated key không điền đúng | `keyProperty`, tiền tố tham số, setter và hỗ trợ driver |
| Join ánh xạ nhầm đối tượng | Alias trùng, `<id>`, `columnPrefix` và phạm vi result map |

Không chữa lỗi bằng cách đổi ngẫu nhiên `id`, `param1`, `value` cho đến khi chạy được. Trước hết xác định đối tượng hoặc map tham số mà mapper đang nhận, rồi đối chiếu từng đường dẫn với hợp đồng đã khai báo.

## 18. Đổi tên an toàn

Khi đổi một tên, cần xác định các điểm phụ thuộc:

| Tên được đổi | Điểm cần xem lại |
|---|---|
| Interface hoặc package mapper | Namespace, cấu hình quét, tham chiếu đầy đủ, chuỗi statement ID |
| Phương thức mapper | Statement ID, call site Java, lời gọi `SqlSession` bằng chuỗi |
| Tên `@Param` | `#{...}`, `${...}` nếu có, `test`, `collection`, `keyProperty`, fragment |
| Property của criteria | Mọi đường dẫn truy cập property trong SQL động |
| Alias cột | Result map và các mapping dùng prefix |
| Result map ID | `resultMap`, `extends`, association, collection và annotation tham chiếu |
| SQL fragment ID | Các `<include refid="...">` |

Các tên còn có thể được dùng trong cấu hình quan sát hoặc kiểm thử. Khi đổi statement ID, kiểm tra nhãn theo dõi và quy tắc phân loại lỗi nếu ứng dụng dựa vào chúng.

Không dùng hậu tố `V2`, `New`, `Final` để né việc hiểu chỗ đang tham chiếu tên cũ. Nếu thực sự có hai hợp đồng cùng tồn tại, đặt tên theo khác biệt hành vi; nếu chỉ refactor, cập nhật các tham chiếu và loại bỏ cấu hình không còn dùng.

## 19. Một bộ quy ước ngắn cho nhóm

Có thể bắt đầu với các quy tắc sau:

- Namespace bằng tên đầy đủ của interface mapper.
- Mỗi phương thức ánh xạ một statement ID cùng tên; không overload để chọn SQL khác nhau.
- Tên thao tác dùng `camelCase`, động từ rõ và phản ánh phạm vi kết quả hoặc cập nhật.
- Tham số mapper có `@Param` rõ; đối tượng tìm kiếm dùng gốc `criteria`, phân trang dùng gốc `page` khi phù hợp.
- Property Java dùng `camelCase`; cột và alias SQL theo quy ước database của dự án.
- Result map mang tên loại kết quả, chẳng hạn `userSummaryMap` hoặc `userWithRolesMap`.
- Join dùng column label không mơ hồ và prefix nhất quán.
- Fragment có tên theo nội dung, đồng thời giữ rõ giả định về alias và tham số.
- Generated key dùng đường dẫn property phù hợp với cách bọc tham số.
- Mọi thay đổi tên được kiểm tra trên lời gọi mapper thực tế, gồm các nhánh SQL động liên quan.

Khi các tên phản ánh cùng một hợp đồng từ Java đến XML, MyBatis vẫn giữ được ưu điểm SQL tường minh mà giảm đáng kể những lỗi liên kết khó nhìn thấy khi chỉ đọc từng file riêng lẻ.