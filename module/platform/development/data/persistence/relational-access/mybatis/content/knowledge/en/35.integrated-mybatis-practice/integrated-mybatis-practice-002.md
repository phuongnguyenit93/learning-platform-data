# Thiết kế Mapper XML có tham số rõ ràng và resultMap tường minh

Bài thực hành này xây dựng một mapper quản lý người dùng theo tenant. Hợp đồng Java đặt tên rõ cho mọi tham số; XML chủ động viết SQL và ánh xạ từng cột về DTO. Kết quả cần đạt là người đọc có thể lần theo một giá trị từ lời gọi Java đến placeholder JDBC, rồi từ cột kết quả về thuộc tính mà không phải suy đoán.

Bài thuộc chương **Thực hành tổng hợp** của module **MYBATIS**. Phạm vi gồm Mapper, SQL động, `resultMap`, TypeHandler enum, generated key, tích hợp giao dịch Spring và kiểm thử hợp đồng. Ví dụ sử dụng Java hiện đại có `java.time`, Spring Boot/MyBatis-Spring và PostgreSQL; cơ chế identity, `timestamptz` và `LIMIT` cần điều chỉnh nếu dùng database khác.

## 1. Yêu cầu và hợp đồng dữ liệu

Xây dựng bốn thao tác:

1. Tìm một người dùng theo `tenantId` và `userId`.
2. Tìm danh sách theo tenant, email/trạng thái tùy chọn và cursor id.
3. Thêm người dùng, nhận id do database sinh.
4. Cập nhật tên hiển thị và trạng thái theo tenant/id.

Quy ước:

- Mọi truy vấn nghiệp vụ đều giới hạn tenant.
- Tenant lấy từ ngữ cảnh ứng dụng đã xác thực, không tin tùy ý giá trị trong request body.
- Email được so sánh bằng giá trị đã chuẩn hóa theo quy tắc nghiệp vụ của ứng dụng.
- Trạng thái Java và giá trị database dùng cùng tên `ACTIVE`, `DISABLED`.
- Trang kết quả sắp xếp id tăng dần; `afterId` là id cuối trang trước.
- `limit` phải được kiểm tra trong khoảng 1 đến 100 trước khi gọi mapper.
- UPDATE trong bài là thay thế hai trường bắt buộc; null không có nghĩa “giữ nguyên”.

Hợp đồng này giúp SQL động chỉ biểu diễn điều kiện tùy chọn thật sự, không phải tự đoán ý nghĩa của đầu vào.

## 2. Schema PostgreSQL cho môi trường thực hành

```sql
CREATE TABLE app_user (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    bigint NOT NULL,
    email        varchar(320) NOT NULL,
    display_name varchar(100) NOT NULL,
    status       varchar(20) NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_app_user_tenant_email UNIQUE (tenant_id, email),
    CONSTRAINT ck_app_user_status
        CHECK (status IN ('ACTIVE', 'DISABLED'))
);

CREATE INDEX idx_app_user_tenant_id
ON app_user (tenant_id, id);
```

Unique constraint bảo vệ email trong từng tenant. Nó không tự thực hiện chuẩn hóa chữ hoa/thường; cần định nghĩa yêu cầu đó riêng và áp dụng nhất quán ở schema/ứng dụng nếu nghiệp vụ cần.

Index `(tenant_id, id)` là điểm khởi đầu cho cách duyệt trang trong bài, không thay việc xem kế hoạch trên workload thực tế. Một truy vấn lọc trạng thái phổ biến có thể cần đánh giá riêng khi dữ liệu lớn.

## 3. DTO kết quả có hợp đồng truy cập rõ

Enum:

```java
package com.example.user;

public enum UserStatus {
    ACTIVE,
    DISABLED
}
```

DTO:

```java
package com.example.user;

import java.time.OffsetDateTime;

public class UserRow {
    private Long id;
    private Long tenantId;
    private String email;
    private String displayName;
    private UserStatus status;
    private OffsetDateTime createdAt;

    public UserRow() {
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public UserStatus getStatus() { return status; }
    public void setStatus(UserStatus status) { this.status = status; }

    public OffsetDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(OffsetDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
```

Bài dùng bean có constructor không tham số và accessor rõ để tập trung vào XML. Nếu thay bằng kiểu bất biến, cần thiết kế constructor mapping tương ứng, không giữ nguyên mapping setter rồi giả định mọi kiểu đối tượng đều tương đương.

`OffsetDateTime` được dùng theo hợp đồng JDBC/driver hỗ trợ cột thời gian có múi giờ của PostgreSQL. Khi kiểm thử, cần so thời điểm theo semantics mong muốn, không giả định database luôn trả nguyên offset mà ứng dụng đã gửi.

## 4. Đối tượng lọc chỉ chứa tham số của tìm kiếm

```java
package com.example.user;

public final class UserFilter {
    private final String email;
    private final UserStatus status;
    private final Long afterId;
    private final int limit;

    public UserFilter(String email, UserStatus status,
                      Long afterId, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be in [1, 100]");
        }
        if (afterId != null && afterId < 0) {
            throw new IllegalArgumentException("afterId must be non-negative");
        }
        this.email = email;
        this.status = status;
        this.afterId = afterId;
        this.limit = limit;
    }

    public String getEmail() { return email; }
    public UserStatus getStatus() { return status; }
    public Long getAfterId() { return afterId; }
    public int getLimit() { return limit; }
}
```

Null ở `email`, `status`, `afterId` nghĩa là không có bộ lọc tương ứng. Chuỗi rỗng không tự động có nghĩa null; lớp xử lý đầu vào phải chuẩn hóa hoặc từ chối theo hợp đồng API.

Không đưa `tenantId` vào filter tùy ý của request. Nó được truyền riêng từ ngữ cảnh đáng tin cậy để điều kiện bắt buộc dễ nhận ra khi review mapper.

## 5. Mapper interface đặt tên mọi tham số

```java
package com.example.user;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    UserRow findById(
        @Param("tenantId") long tenantId,
        @Param("userId") long userId
    );

    List<UserRow> search(
        @Param("tenantId") long tenantId,
        @Param("filter") UserFilter filter
    );

    int insert(@Param("user") UserRow user);

    int updateProfile(
        @Param("tenantId") long tenantId,
        @Param("userId") long userId,
        @Param("displayName") String displayName,
        @Param("status") UserStatus status
    );
}
```

Các tên là một phần hợp đồng với XML:

| Java | Đường dẫn trong XML |
| --- | --- |
| `@Param("tenantId")` | `#{tenantId}` |
| `@Param("filter") UserFilter` | `#{filter.email}`, `filter.status` trong biểu thức |
| `@Param("user") UserRow` | `#{user.email}`, `keyProperty="user.id"` |
| `@Param("displayName")` | `#{displayName}` |

Không dựa vào tên tham số có còn trong bytecode hoặc tên mặc định như `param1`. Khi đổi tên `@Param`, phải cập nhật cả placeholder và biểu thức SQL động liên quan.

Không đặt overload cùng tên để biểu diễn các SQL khác nhau. Statement được liên kết với namespace và tên method; tên như `findById`, `search`, `insert`, `updateProfile` thể hiện trách nhiệm rõ hơn.

## 6. Mapper XML hoàn chỉnh

Đặt tài nguyên, chẳng hạn `mybatis/user/UserMapper.xml`, vào vị trí được cấu hình nạp. Nội dung:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.user.UserMapper">

  <resultMap id="userRowResult"
             type="com.example.user.UserRow"
             autoMapping="false">
    <id property="id" column="id"
        javaType="java.lang.Long" jdbcType="BIGINT"/>
    <result property="tenantId" column="tenant_id"
            javaType="java.lang.Long" jdbcType="BIGINT"/>
    <result property="email" column="email"
            javaType="java.lang.String" jdbcType="VARCHAR"/>
    <result property="displayName" column="display_name"
            javaType="java.lang.String" jdbcType="VARCHAR"/>
    <result property="status" column="status"
            javaType="com.example.user.UserStatus"
            jdbcType="VARCHAR"
            typeHandler="org.apache.ibatis.type.EnumTypeHandler"/>
    <result property="createdAt" column="created_at"
            javaType="java.time.OffsetDateTime"
            jdbcType="TIMESTAMP_WITH_TIMEZONE"/>
  </resultMap>

  <sql id="userColumns">
    u.id, u.tenant_id, u.email, u.display_name, u.status, u.created_at
  </sql>

  <select id="findById" resultMap="userRowResult">
    SELECT <include refid="userColumns"/>
    FROM app_user u
    WHERE u.tenant_id = #{tenantId,jdbcType=BIGINT}
      AND u.id = #{userId,jdbcType=BIGINT}
  </select>

  <select id="search" resultMap="userRowResult">
    SELECT <include refid="userColumns"/>
    FROM app_user u
    <where>
      u.tenant_id = #{tenantId,jdbcType=BIGINT}
      <if test="filter.email != null">
        AND u.email = #{filter.email,jdbcType=VARCHAR}
      </if>
      <if test="filter.status != null">
        AND u.status = #{filter.status,
          javaType=com.example.user.UserStatus,
          jdbcType=VARCHAR,
          typeHandler=org.apache.ibatis.type.EnumTypeHandler}
      </if>
      <if test="filter.afterId != null">
        AND u.id &gt; #{filter.afterId,jdbcType=BIGINT}
      </if>
    </where>
    ORDER BY u.id ASC
    LIMIT #{filter.limit,jdbcType=INTEGER}
  </select>

  <insert id="insert"
          useGeneratedKeys="true"
          keyProperty="user.id"
          keyColumn="id">
    INSERT INTO app_user (tenant_id, email, display_name, status)
    VALUES (
      #{user.tenantId,jdbcType=BIGINT},
      #{user.email,jdbcType=VARCHAR},
      #{user.displayName,jdbcType=VARCHAR},
      #{user.status,
        javaType=com.example.user.UserStatus,
        jdbcType=VARCHAR,
        typeHandler=org.apache.ibatis.type.EnumTypeHandler}
    )
  </insert>

  <update id="updateProfile">
    UPDATE app_user
    SET display_name = #{displayName,jdbcType=VARCHAR},
        status = #{status,
          javaType=com.example.user.UserStatus,
          jdbcType=VARCHAR,
          typeHandler=org.apache.ibatis.type.EnumTypeHandler}
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND id = #{userId,jdbcType=BIGINT}
  </update>

</mapper>
```

Các placeholder nhiều dòng chỉ để dễ đọc; tên property và các thuộc tính của mapping vẫn là cùng một biểu thức `#{...}`.

### Vì sao thiết kế như vậy?

- Namespace khớp tên đầy đủ của interface.
- Mỗi id statement khớp một method tương ứng.
- `resultMap` mô tả đầy đủ các thuộc tính cần dùng.
- `autoMapping="false"` giúp bài không phụ thuộc cấu hình tự động toàn cục.
- Fragment chỉ chứa danh sách cột, không có dấu phẩy cuối hay FROM/WHERE.
- Tenant luôn có mặt, không nằm trong một `<if>` có thể biến mất.
- Giá trị được bind bằng `#{...}`; không có thay văn bản từ đầu vào bằng `${...}`.
- Enum dùng TypeHandler theo tên, không theo ordinal dễ lệch khi đổi thứ tự enum.
- Generated key chỉ rõ đối tượng nhận bằng `user.id`.

Việc ghi rõ `javaType`/`jdbcType` ở ví dụ nhằm làm hợp đồng nhìn thấy được. Trong project thực tế có thể lược bớt thông tin MyBatis đã suy ra đáng tin cậy; không thêm kiểu sai chỉ để mapper trông “tường minh hơn”.

## 7. Cấu hình tích hợp tối thiểu

Ví dụ cấu hình tài nguyên qua Spring Boot starter:

```yaml
mybatis:
  mapper-locations: classpath*:/mybatis/user/*.xml
```

Đăng ký interface bằng cơ chế scan của ứng dụng, chẳng hạn:

```java
@Configuration
@MapperScan("com.example.user")
public class UserMyBatisConfiguration {
}
```

`Configuration` thuộc Spring và `MapperScan` thuộc MyBatis-Spring. Ví dụ giả định một datasource/factory đã được cấu hình phù hợp. Với nhiều factory, cần chỉ rõ mapper thuộc factory/template nào theo cấu hình của project.

Không đồng thời khai báo SQL annotation trên các method đã được định nghĩa bằng XML trong bài. Điều đó có thể đăng ký trùng mapped statement.

Pattern nạp tài nguyên cần khớp artifact thật. Chỉ có file trong thư mục nguồn chưa chứng minh nó đã được đóng gói và được factory sử dụng.

## 8. Service đặt ranh giới giao dịch và kiểm tra đầu vào

Ví dụ thao tác tạo:

```java
@Transactional
public UserRow createUser(long trustedTenantId,
                          String normalizedEmail,
                          String displayName) {
    if (trustedTenantId <= 0) {
        throw new IllegalArgumentException("tenantId must be positive");
    }
    if (normalizedEmail == null || normalizedEmail.isBlank()) {
        throw new IllegalArgumentException("email is required");
    }
    if (displayName == null || displayName.isBlank()) {
        throw new IllegalArgumentException("displayName is required");
    }

    UserRow user = new UserRow();
    user.setTenantId(trustedTenantId);
    user.setEmail(normalizedEmail);
    user.setDisplayName(displayName);
    user.setStatus(UserStatus.ACTIVE);

    int affected = userMapper.insert(user);
    if (affected != 1 || user.getId() == null) {
        throw new IllegalStateException("Insert did not satisfy its contract");
    }

    UserRow stored = userMapper.findById(trustedTenantId, user.getId());
    if (stored == null) {
        throw new IllegalStateException("Inserted user could not be read");
    }
    return stored;
}
```

Ví dụ giả định mapper chạy theo executor thông thường có update count tức thời, không phải `ExecutorType.BATCH`. Trong batch, giá trị trả về của mapper không có cùng ý nghĩa và generated key có thể chỉ sẵn sàng sau flush theo driver/cấu hình.

Chỉ id được cấu hình nhận bằng generated key. `createdAt` do database sinh không tự được gán vào bean chỉ vì insert thành công; truy vấn lại trong ví dụ giúp trả DTO đầy đủ theo hợp đồng.

Giao dịch phải thực sự được kích hoạt, chẳng hạn lời gọi qua bean proxy Spring trong cấu hình tương ứng. Một annotation trên method bị tự gọi nội bộ không tự bảo đảm advice đã chạy.

Kiểm tra độ dài, định dạng và chuẩn hóa email/tên cần được hoàn thiện theo yêu cầu ứng dụng. Unique constraint vẫn là lớp bảo vệ khi hai yêu cầu cạnh tranh; kiểm tra “đã tồn tại chưa” trước insert không thay thế constraint.

## 9. Cập nhật: tách không tồn tại khỏi dữ liệu không hợp lệ

Ví dụ service:

```java
@Transactional
public void updateProfile(long trustedTenantId,
                          long userId,
                          String displayName,
                          UserStatus status) {
    if (trustedTenantId <= 0 || userId <= 0) {
        throw new IllegalArgumentException("Invalid identity");
    }
    if (displayName == null || displayName.isBlank() || status == null) {
        throw new IllegalArgumentException("Profile values are required");
    }

    int affected = userMapper.updateProfile(
        trustedTenantId, userId, displayName, status
    );
    if (affected != 1) {
        throw new UserNotFoundException(userId);
    }
}
```

`UserNotFoundException` là ngoại lệ ứng dụng cần cung cấp. Đối với PostgreSQL và UPDATE theo khóa trong bài, hợp đồng số hàng được kiểm thử theo driver đang dùng. Với hệ quản trị/driver khác, cần xác nhận semantics update count trước khi dùng cùng điều kiện xử lý.

Tenant sai cũng không được phép sửa bản ghi. Cách phản hồi không tồn tại cần phù hợp chính sách tránh tiết lộ dữ liệu giữa tenant.

Nếu yêu cầu chống ghi đè khi cập nhật đồng thời, bổ sung cột version và điều kiện optimistic locking. Mapper hiện tại chưa cung cấp cơ chế đó; một WHERE theo id không tự ngăn lost update.

## 10. Đọc và phân trang theo hợp đồng

Lời gọi trang đầu:

```java
UserFilter firstPage = new UserFilter(
    null, UserStatus.ACTIVE, null, 20
);
List<UserRow> rows = userMapper.search(trustedTenantId, firstPage);
```

Trang tiếp theo dùng id cuối cùng của trang trước nếu có dữ liệu:

```java
Long afterId = rows.get(rows.size() - 1).getId();
UserFilter nextPage = new UserFilter(
    null, UserStatus.ACTIVE, afterId, 20
);
```

Đoạn lấy phần tử cuối chỉ chạy khi danh sách không rỗng. Bộ lọc khác và tenant phải được giữ nhất quán khi đi tiếp.

`ORDER BY id ASC` và điều kiện `id > afterId` tạo cách đi tiếp rõ ràng. Nó không phải API nhảy tới trang số bất kỳ, và không tự tạo snapshot cố định trước các thay đổi dữ liệu đồng thời.

Service phải từ chối `filter == null` hoặc tạo filter mặc định hợp lệ trước lời gọi mapper. XML trong bài dùng hợp đồng filter bắt buộc, không tự suy ra giá trị khi đối tượng này vắng mặt.

## 11. Ma trận kiểm thử cần thực hiện

### Hợp đồng tham số

- `findById` đọc đúng khi có tenant/id hợp lệ.
- Cùng user id nhưng tenant khác không trả dữ liệu.
- Mọi tên `@Param` khớp XML.
- Filter null bị xử lý trước mapper theo hợp đồng.

### Ánh xạ

- `tenant_id` được gán vào `tenantId`.
- `display_name` được gán vào `displayName`.
- Enum đọc đúng cả ACTIVE và DISABLED.
- `created_at` ánh xạ đúng thời điểm theo TypeHandler/driver.
- Không phụ thuộc `mapUnderscoreToCamelCase` vì result map đã tường minh.

### SQL động và trang

- Không có bộ lọc tùy chọn vẫn giữ tenant và LIMIT.
- Chỉ email, chỉ status, chỉ afterId và các tổ hợp đều hợp lệ.
- Kết quả tăng theo id và không lặp giữa hai trang với dữ liệu cố định.
- Limit ngoài khoảng bị từ chối.
- Trang không có dữ liệu trả danh sách rỗng.

### Ghi và giao dịch

- Insert nhận id và truy vấn lại có createdAt.
- Email trùng trong cùng tenant bị constraint từ chối.
- Email giống nhau ở hai tenant được xử lý theo schema đã định.
- Update không thay đổi dữ liệu tenant khác.
- Một lỗi trong giao dịch gây rollback đúng phạm vi.
- Enum/database value không hợp lệ không bị chuyển thành một trạng thái mặc định âm thầm.

Dùng PostgreSQL hoặc môi trường tương ứng schema/driver của bài cho kiểm thử tích hợp. Một database thay thế có dialect hoặc kiểu thời gian khác có thể không chứng minh đúng các hợp đồng này.

## 12. Khi cần chẩn đoán lỗi trong bài

| Dấu hiệu | Nơi kiểm tra trước |
| --- | --- |
| Không tìm thấy mapped statement | Namespace, method id, scan và mapperLocations |
| Parameter không tồn tại | Tên `@Param` và đường dẫn như `filter.email` |
| Không có getter cho `user`/`filter` | Hình dạng tham số thực tế so với XML |
| Không gán được property | `property`, DTO, kiểu cột và TypeHandler |
| Enum không đọc được | Giá trị database và tên enum, không đổi sang ordinal để che lỗi |
| Insert không có id | Key property, key column và khả năng generated key của driver |
| SQL chỉ lỗi ở một bộ lọc | SQL cuối cùng của đúng nhánh động |
| Trùng statement/resultMap | Bản sao mapper hoặc SQL annotation chồng XML |

Khi xem SQL, có thể dùng `BoundSql` hoặc log được khoanh phạm vi với dữ liệu giả. DEBUG có thể ghi tham số và TRACE có thể ghi hàng kết quả; không dùng dữ liệu thật chỉ để kiểm tra cách ánh xạ tên.

## 13. Điều kiện hoàn thành bài thực hành

Bài được xem là hoàn thành khi:

1. Interface, namespace và statement id nhất quán.
2. Mọi tham số có tên rõ, không phụ thuộc tên mặc định của compiler/MyBatis.
3. Cột và property được nối bằng `resultMap` tường minh.
4. SQL động giữ điều kiện tenant, thứ tự và giới hạn đúng hợp đồng.
5. Enum, thời gian và generated key được kiểm chứng trên driver/database dự kiến.
6. Service quản lý kiểm tra đầu vào, giao dịch và kết quả ghi.
7. Các ca đọc/ghi, tenant, nhánh động và rollback trong ma trận được kiểm tra.

Thiết kế Mapper XML rõ ràng tạo ra ba hợp đồng có thể review riêng: Java truyền gì, SQL thực thi gì và kết quả được ánh xạ về đâu. Khi ba hợp đồng khớp nhau, việc mở rộng truy vấn, kiểm thử và tối ưu MyBatis sẽ có nền tảng dễ kiểm chứng hơn.