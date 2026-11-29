# Sử dụng @InsertProvider, @UpdateProvider và @DeleteProvider

SQL Provider cho phép một phương thức Java tạo ra SQL để MyBatis thực thi. Với các thao tác ghi, `@InsertProvider`, `@UpdateProvider` và `@DeleteProvider` liên kết phương thức Mapper với phương thức sinh SQL tương ứng. Cách này hữu ích khi cần chọn cột chèn, chọn cột cập nhật hoặc ghép điều kiện bằng logic Java nhưng vẫn muốn MyBatis quản lý tham số và thực thi statement.

Provider trả về **cấu trúc SQL**, không trả số dòng và không tự thực hiện thao tác ghi. Số dòng bị tác động là kết quả của phương thức Mapper sau khi MyBatis chạy statement. Giữ ranh giới này rõ ràng giúp tránh ghép dữ liệu người dùng vào SQL và tránh đưa quản lý giao dịch vào lớp sinh chuỗi truy vấn.

## 1. Luồng thực thi và vai trò của ba annotation

```text
Service gọi Mapper
    -> MyBatis xác định phương thức Provider
    -> Provider tạo SQL chứa #{...}
    -> MyBatis phân tích và bind giá trị
    -> JDBC thực thi statement
    -> Mapper trả số dòng bị tác động
```

| Annotation | SQL chính mà Provider tạo | Ví dụ |
|---|---|---|
| `@InsertProvider` | `INSERT` | Chèn người dùng, có thể bỏ cột để dùng default |
| `@UpdateProvider` | `UPDATE` | Sửa một số trường và tăng version |
| `@DeleteProvider` | `DELETE` | Xóa đúng một bản ghi theo khóa và điều kiện |

Cách khai báo tường minh:

```java
@InsertProvider(type = UserSqlProvider.class, method = "insert")
int insert(@Param("user") NewUser user);
```

`type` là lớp chứa logic sinh SQL; `method` là tên phương thức được gọi. Phương thức Provider trong bài là `public static`, trả `String` và không giữ trạng thái dùng chung.

MyBatis cũng có cơ chế phân giải tên phương thức hoặc Provider mặc định ở các phiên bản hỗ trợ, nhưng khai báo rõ `type` và `method` giúp ví dụ dễ theo dõi. Xem API [InsertProvider](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/InsertProvider.html), [UpdateProvider](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/UpdateProvider.html) và [DeleteProvider](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/DeleteProvider.html).

Không cần dùng Provider cho mọi statement. Một câu `DELETE` cố định có thể viết trực tiếp bằng `@Delete`; Provider phù hợp khi nhóm muốn gom logic tạo SQL hoặc cần các nhánh xây dựng rõ ràng bằng Java.

## 2. Schema và hợp đồng của ví dụ

Ví dụ dùng bảng người dùng có định danh trong từng tenant:

```sql
CREATE TABLE app_user (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(100) DEFAULT 'Unnamed',
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, id)
);
```

Giả định:

- Ứng dụng đã có `tenant_id` và `id` trước khi chèn; schema này không tự sinh khóa.
- `email` bắt buộc có giá trị, được kiểm tra theo chính sách ứng dụng.
- Bỏ cột `display_name` khỏi `INSERT` nghĩa là dùng default `Unnamed`.
- Cập nhật `display_name` thành SQL `NULL` là thao tác được phép.
- `version` dùng để phát hiện yêu cầu cập nhật/xóa dựa trên dữ liệu cũ.

Các Provider luôn giữ điều kiện tenant cùng định danh khi cập nhật hoặc xóa. Đây là phạm vi dữ liệu của statement; việc kiểm tra người gọi có quyền thao tác vẫn thuộc quy trình nghiệp vụ.

## 3. Các đối tượng tham số

Đối tượng tạo mới:

```java
package com.example.users;

public final class NewUser {
    private final Long tenantId;
    private final Long id;
    private final String email;
    private final String displayName;

    public NewUser(Long tenantId, Long id,
                   String email, String displayName) {
        this.tenantId = tenantId;
        this.id = id;
        this.email = email;
        this.displayName = displayName;
    }

    public Long getTenantId() { return tenantId; }
    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }
}
```

Đối tượng cập nhật từng phần:

```java
package com.example.users;

public final class UserPatch {
    private final Long tenantId;
    private final Long userId;
    private final Long expectedVersion;
    private final String email;
    private final boolean displayNameSpecified;
    private final String displayName;

    public UserPatch(Long tenantId, Long userId, Long expectedVersion,
                     String email, boolean displayNameSpecified,
                     String displayName) {
        this.tenantId = tenantId;
        this.userId = userId;
        this.expectedVersion = expectedVersion;
        this.email = email;
        this.displayNameSpecified = displayNameSpecified;
        this.displayName = displayName;
    }

    public Long getTenantId() { return tenantId; }
    public Long getUserId() { return userId; }
    public Long getExpectedVersion() { return expectedVersion; }
    public String getEmail() { return email; }
    public boolean isDisplayNameSpecified() { return displayNameSpecified; }
    public String getDisplayName() { return displayName; }
}
```

Trong `UserPatch`, `email == null` nghĩa là không sửa email, vì ví dụ không cho phép xóa email. Cờ `displayNameSpecified` tách “không sửa tên” khỏi “chủ động đặt tên thành null”.

| Giá trị | Ý nghĩa |
|---|---|
| `displayNameSpecified = false` | Bỏ qua cột `display_name` |
| `displayNameSpecified = true`, tên khác null | Ghi tên mới |
| `displayNameSpecified = true`, tên null | Ghi SQL `NULL` |

Đây là hợp đồng do ứng dụng chọn, không phải quy tắc null được Provider tự suy ra. Nếu mọi trường đều cần ba trạng thái, nên dùng mô hình hiện diện nhất quán hơn thay vì bổ sung các ngoại lệ khó đoán.

## 4. Khai báo Mapper cho ba thao tác ghi

```java
package com.example.users;

import org.apache.ibatis.annotations.DeleteProvider;
import org.apache.ibatis.annotations.InsertProvider;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.UpdateProvider;

public interface UserWriteMapper {
    @InsertProvider(type = UserSqlProvider.class, method = "insert")
    int insert(@Param("user") NewUser user);

    @UpdateProvider(type = UserSqlProvider.class, method = "update")
    int update(@Param("patch") UserPatch patch);

    @DeleteProvider(type = UserSqlProvider.class, method = "deleteById")
    int deleteById(
            @Param("tenantId") Long tenantId,
            @Param("userId") Long userId,
            @Param("expectedVersion") Long expectedVersion);
}
```

Ba phương thức Mapper có ba mapped statement riêng. Đừng đồng thời khai báo XML `<insert id="insert">`, `<update id="update">` hoặc `<delete id="deleteById">` trong cùng namespace với kỳ vọng XML bổ sung SQL cho Provider; chúng sẽ cạnh tranh cùng định danh statement.

Annotation Provider phải phù hợp với loại thao tác. Nếu nghiệp vụ “xóa” thực chất là `UPDATE deleted = true`, hãy dùng `@UpdateProvider` cho statement đó. Tên nghiệp vụ không làm thay đổi loại SQL mà MyBatis cần quản lý.

## 5. Tạo SQL bằng lớp org.apache.ibatis.jdbc.SQL

Đây là lớp Provider hoàn chỉnh cho Mapper trên:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.jdbc.SQL;

public final class UserSqlProvider {
    private UserSqlProvider() {}

    public static String insert(@Param("user") NewUser user) {
        if (user == null) {
            throw new IllegalArgumentException("Thiếu dữ liệu tạo người dùng");
        }
        requireTarget(user.getTenantId(), user.getId());
        if (user.getEmail() == null || user.getEmail().trim().isEmpty()) {
            throw new IllegalArgumentException("Email không được để trống");
        }

        SQL sql = new SQL()
                .INSERT_INTO("app_user")
                .VALUES("tenant_id", "#{user.tenantId}")
                .VALUES("id", "#{user.id}")
                .VALUES("email", "#{user.email,jdbcType=VARCHAR}");

        if (user.getDisplayName() != null) {
            sql.VALUES("display_name", "#{user.displayName,jdbcType=VARCHAR}");
        }
        return sql.toString();
    }

    public static String update(@Param("patch") UserPatch patch) {
        if (patch == null) {
            throw new IllegalArgumentException("Thiếu yêu cầu cập nhật");
        }
        requireTarget(patch.getTenantId(), patch.getUserId());
        requireVersion(patch.getExpectedVersion());

        if (patch.getEmail() == null && !patch.isDisplayNameSpecified()) {
            throw new IllegalArgumentException("Không có trường cần cập nhật");
        }
        if (patch.getEmail() != null && patch.getEmail().trim().isEmpty()) {
            throw new IllegalArgumentException("Email không được để trống");
        }

        SQL sql = new SQL().UPDATE("app_user");
        if (patch.getEmail() != null) {
            sql.SET("email = #{patch.email,jdbcType=VARCHAR}");
        }
        if (patch.isDisplayNameSpecified()) {
            sql.SET("display_name = #{patch.displayName,jdbcType=VARCHAR}");
        }
        sql.SET("version = version + 1");
        sql.WHERE("tenant_id = #{patch.tenantId}");
        sql.WHERE("id = #{patch.userId}");
        sql.WHERE("version = #{patch.expectedVersion}");
        return sql.toString();
    }

    public static String deleteById(
            @Param("tenantId") Long tenantId,
            @Param("userId") Long userId,
            @Param("expectedVersion") Long expectedVersion) {
        requireTarget(tenantId, userId);
        requireVersion(expectedVersion);

        return new SQL()
                .DELETE_FROM("app_user")
                .WHERE("tenant_id = #{tenantId}")
                .WHERE("id = #{userId}")
                .WHERE("version = #{expectedVersion}")
                .toString();
    }

    private static void requireTarget(Long tenantId, Long userId) {
        if (tenantId == null || tenantId <= 0 || userId == null || userId <= 0) {
            throw new IllegalArgumentException("Thiếu tenant hoặc định danh hợp lệ");
        }
    }

    private static void requireVersion(Long version) {
        if (version == null || version < 0) {
            throw new IllegalArgumentException("Thiếu phiên bản hợp lệ");
        }
    }
}
```

Lớp `SQL` hỗ trợ tạo các phần `VALUES`, `SET`, `WHERE` và xử lý cách ghép chúng. Nó không tự kiểm tra nghiệp vụ, không xác thực tên cột và không tự bind dữ liệu JDBC. Các placeholder vẫn phải được MyBatis xử lý ở bước tiếp theo. Xem [tài liệu SQL Builder](https://mybatis.org/mybatis-3/statement-builders.html).

Mỗi lần gọi tạo một đối tượng `SQL` cục bộ mới. Không đặt một builder có thể thay đổi trong field `static` rồi tái sử dụng giữa nhiều lời gọi; nội dung các truy vấn và các thread có thể ảnh hưởng lẫn nhau.

## 6. @InsertProvider: bỏ cột khác với chèn null

Lời gọi:

```java
NewUser user = new NewUser(10L, 1001L, "an@example.test", null);
int rows = userWriteMapper.insert(user);
```

Do `displayName` là null, Provider tạo cấu trúc tương đương:

```sql
INSERT INTO app_user (tenant_id, id, email)
VALUES (?, ?, ?);
```

Cơ sở dữ liệu áp dụng default của `display_name` vì cột không xuất hiện trong danh sách chèn. `version` cũng lấy default `0`.

Nếu SQL luôn bao gồm cột và bind null:

```sql
INSERT INTO app_user (tenant_id, id, email, display_name)
VALUES (?, ?, ?, ?);
```

thì một giá trị null được gửi vào cột; không nên mặc định nó có cùng ý nghĩa với việc bỏ cột để dùng default. Nếu cần cả “dùng default”, “ghi null” và “ghi giá trị”, đầu vào tạo mới phải biểu diễn được cả ba trạng thái.

Schema ví dụ dùng khóa do ứng dụng cung cấp. `@InsertProvider` không tự sinh `id` chỉ vì tên annotation có chữ `Insert`. Nếu chuyển sang khóa do database sinh, cần thay schema, SQL cùng cơ chế nhận khóa, chẳng hạn `@Options(useGeneratedKeys = true, ...)` hoặc `@SelectKey` phù hợp. Đường dẫn nhận khóa phải tính đến tiền tố `@Param`, ví dụ `user.id`, và đối tượng đích phải có khả năng nhận giá trị.

Không thêm tùy chọn generated keys một cách máy móc vào mô hình bất biến và câu `INSERT` đang gửi khóa tường minh ở trên.

## 7. @UpdateProvider: cập nhật đúng tập trường và kiểm tra phiên bản

Ví dụ chỉ sửa email:

```java
UserPatch patch = new UserPatch(
        10L, 1001L, 0L,
        "an.new@example.test", false, null);

int rows = userWriteMapper.update(patch);
```

SQL tương đương:

```sql
UPDATE app_user
SET email = ?, version = version + 1
WHERE tenant_id = ?
  AND id = ?
  AND version = ?;
```

Ví dụ chủ động xóa tên hiển thị:

```java
UserPatch patch = new UserPatch(
        10L, 1001L, 1L,
        null, true, null);

int rows = userWriteMapper.update(patch);
```

SQL có `display_name = ?`, và placeholder được bind thành null với kiểu JDBC `VARCHAR`.

Ba điểm cần giữ:

1. Command không có thay đổi bị từ chối trước khi tạo một cập nhật chỉ tăng version.
2. Điều kiện tenant, định danh và phiên bản luôn xuất hiện, không phụ thuộc trường nào được sửa.
3. Version trong cơ sở dữ liệu tăng bằng SQL; đối tượng `UserPatch` vẫn giữ `expectedVersion` cũ.

Với executor thực thi cập nhật thông thường, `rows == 1` cho biết một dòng phù hợp được cập nhật. `rows == 0` có thể do bản ghi không tồn tại, khác tenant hoặc version đã thay đổi. Không chỉ dựa vào số `0` để kết luận chắc chắn đó là một nguyên nhân cụ thể.

Cơ chế phiên bản là SQL do ứng dụng chủ động viết. Provider không tự thêm optimistic locking và mọi đường ghi liên quan phải tuân thủ giao thức phiên bản nếu muốn phát hiện thay đổi đồng thời nhất quán.

## 8. @DeleteProvider: điều kiện bắt buộc không được biến thành tùy chọn

Lời gọi sau yêu cầu xóa một người dùng đúng tenant và phiên bản:

```java
int rows = userWriteMapper.deleteById(10L, 1001L, 2L);
```

SQL tương đương:

```sql
DELETE FROM app_user
WHERE tenant_id = ?
  AND id = ?
  AND version = ?;
```

Không viết Provider theo dạng thiếu `userId` thì bỏ điều kiện `id`, thiếu tenant thì bỏ điều kiện tenant. Trong một thao tác xóa theo khóa, đó là đầu vào không hợp lệ, không phải một bộ lọc tùy chọn.

Việc kiểm tra dữ liệu giúp Provider không tạo ra statement khác ý định, nhưng không thay thế kiểm tra quyền người gọi. Service cần xác nhận người gọi được phép thao tác tenant và bản ghi liên quan trước khi thực hiện ghi.

Nếu bản ghi được các bảng khác tham chiếu, việc xóa còn chịu constraint hoặc cascade của cơ sở dữ liệu. `@DeleteProvider` không tự xóa các đối tượng con vì chúng xuất hiện trong một mô hình Java.

Một chức năng xóa hàng loạt nên có phương thức riêng với hợp đồng riêng, thay vì tái sử dụng `deleteById` và diễn giải `null` thành “xóa tất cả”.

## 9. Hai tầng tên tham số dễ bị nhầm

Trong bộ ví dụ có hai hợp đồng đồng thời:

```text
Tầng 1: Đối số Mapper -> Đối số phương thức Provider
Tầng 2: Đối số Mapper -> Các placeholder trong SQL Provider trả về
```

Ví dụ Mapper và Provider đều đặt tên `patch`:

```java
// Mapper
int update(@Param("patch") UserPatch patch);

// Provider
public static String update(@Param("patch") UserPatch patch) {
    // Kiểm tra patch và chọn các fragment SQL.
    return "UPDATE app_user SET email = #{patch.email} "
            + "WHERE tenant_id = #{patch.tenantId} AND id = #{patch.userId}";
}
```

Đoạn Provider rút gọn trên chỉ minh họa tên tham số; bản đầy đủ ở phần trước mới có giao thức version và các kiểm tra cần thiết.

`@Param` trên phương thức Provider giúp MyBatis chọn đúng giá trị từ vùng tên đối số Mapper. SQL trả về vẫn được bind với cấu trúc tham số của Mapper, vì vậy placeholder vẫn là `#{patch.email}`, không tự chuyển thành `#{email}` chỉ vì thân Provider đang nhận một biến `UserPatch`.

Một phương thức Provider không nhận đối số cũng có thể trả SQL cố định chứa placeholder:

```java
public static String deleteSql() {
    return "DELETE FROM app_user "
            + "WHERE tenant_id = #{tenantId} AND id = #{userId}";
}
```

Cách đó không đồng nghĩa SQL không có tham số: MyBatis vẫn bind từ lời gọi Mapper. Nếu Provider cần kiểm tra giá trị hoặc chọn nhánh thì mới cần nhận các đối số liên quan.

Ngược lại, một biến cục bộ chỉ tồn tại bên trong Provider không tự trở thành tham số SQL:

```java
String normalizedEmail = patch.getEmail().trim();
// #{normalizedEmail} không tự truy cập được biến cục bộ này.
```

Nếu cần chuẩn hóa đầu vào, nên chuẩn hóa trước khi gọi Mapper hoặc thiết kế rõ đối tượng tham số mang giá trị đã chuẩn hóa. Tránh sửa lén đối tượng trong Provider rồi làm hợp đồng đầu vào khó dự đoán.

Cách MyBatis gọi Provider và tiếp tục tạo `BoundSql` từ đối tượng tham số được thể hiện trong [ProviderSqlSource](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/annotation/ProviderSqlSource.html).

## 10. Không ghép giá trị dữ liệu vào chuỗi SQL

Không làm như sau:

```java
return "UPDATE app_user SET email = '" + patch.getEmail() + "' "
        + "WHERE id = " + patch.getUserId();
```

Ngoài việc thiếu tenant và version của hợp đồng mẫu, giá trị email đang bị chèn trực tiếp vào cấu trúc SQL. Dấu nháy và nội dung đầu vào có thể làm câu lệnh sai hoặc thay đổi ý nghĩa.

Cách đúng trong Provider là chọn fragment cố định và để giá trị trong placeholder:

```java
sql.SET("email = #{patch.email,jdbcType=VARCHAR}");
```

Lớp `SQL` không tự làm sạch nội dung truyền cho `SET`, `WHERE` hay `INSERT_INTO`. Nếu đưa dữ liệu tùy ý vào các phương thức đó, dùng builder vẫn không giải quyết được vấn đề.

Placeholder giá trị cũng không thay được tên bảng hoặc tên cột. Nếu nghiệp vụ thực sự cần chọn tên cột động, hãy ánh xạ một tập lựa chọn được kiểm soát sang identifier cố định trong mã; không dùng một key tùy ý từ request làm tên cột để ghi.

## 11. Giao dịch, batch và vòng đời Provider

Provider nên là phép tạo SQL có đầu vào rõ ràng. Không mở connection, chạy truy vấn phụ, gọi API bên ngoài hoặc commit trong phương thức Provider. Các thao tác ghi thuộc cùng một ca sử dụng nên được điều phối tại service trong giao dịch thích hợp.

Trong Spring Boot tích hợp MyBatis-Spring, Mapper tham gia transaction manager đã cấu hình; đặt `@Transactional` ở service khi cần một chuỗi thao tác nguyên tử. Nếu dùng MyBatis thuần, quản lý vòng đời `SqlSession`, commit và rollback theo cách ứng dụng đã chọn.

Với `ExecutorType.BATCH`, các lời gọi ghi có thể được xếp hàng và chỉ thực thi khi flush. Không áp dụng trực tiếp quy tắc kiểm tra `rows == 1` ngay sau từng lời gọi Mapper như cách thực thi thông thường. Cần xử lý kết quả batch và lỗi tại thời điểm phù hợp.

SQL động còn có thể tạo nhiều hình dạng statement khác nhau. Hai lần cập nhật với tập cột khác nhau không có cùng SQL; điều này ảnh hưởng khả năng tái sử dụng statement hoặc gom batch. Chỉ tối ưu việc nhóm theo hình dạng SQL khi có đo đạc và vẫn giữ đúng thứ tự, giao dịch cùng yêu cầu nghiệp vụ.

Ví dụ dùng phương thức `static` nên MyBatis không cần tạo instance Provider cho các phương thức đó. Với Provider instance, cơ chế khởi tạo cần phù hợp với MyBatis; không mặc định rằng Provider do MyBatis tạo sẽ được Spring inject các dependency như một service bean.

Đặt tên phương thức Provider riêng thay vì overload cùng tên với nhiều chữ ký. MyBatis phân giải phương thức Provider theo quy tắc của nó, không tương đương cơ chế Java compiler chọn overload tại một lời gọi trực tiếp.

## 12. Kiểm chứng Provider và statement thật

Có thể kiểm tra các nhánh tạo SQL của Provider, nhưng chỉ kiểm tra chuỗi không đủ bảo vệ hợp đồng bind và hành vi cơ sở dữ liệu. Những ca cần quan sát:

| Ca sử dụng | Kết quả cần xác nhận |
|---|---|
| INSERT có displayName | Giá trị được ghi đúng, tenant và id đúng |
| INSERT bỏ displayName | Cơ sở dữ liệu áp dụng default `Unnamed` |
| INSERT thiếu email | Bị từ chối hoặc gặp quy tắc dữ liệu đã thiết kế, không tạo người dùng thiếu email |
| UPDATE chỉ email | Không làm đổi displayName, version tăng một |
| UPDATE xóa displayName | Cột trở thành SQL `NULL` |
| UPDATE không có trường thay đổi | Bị từ chối theo hợp đồng |
| UPDATE dùng version cũ | Không ghi đè dữ liệu mới |
| DELETE đúng khóa và version | Chỉ xóa bản ghi mục tiêu |
| DELETE thiếu tenant/id | Bị từ chối, không tạo SQL với phạm vi rộng hơn |
| Hai tenant có cùng id | Cập nhật/xóa không tác động tenant còn lại |
| Email có dấu nháy đơn | Được bind như dữ liệu, không làm vỡ SQL |
| Giao dịch thất bại sau một thao tác ghi | Các thay đổi được rollback đúng ranh giới |

Khi kiểm chứng binding, cần gọi Mapper thật hoặc tạo `BoundSql` với cấu trúc tham số giống lời gọi Mapper. Gọi trực tiếp `UserSqlProvider.update(patch)` không kiểm chứng được việc `@Param("patch")` của Mapper có khớp các placeholder hay không.

Các lỗi cần phân biệt:

| Biểu hiện | Nơi nên kiểm tra |
|---|---|
| Không tìm thấy phương thức Provider | `type`, `method`, mức truy cập, kiểu trả về, overload |
| Không tìm thấy tham số `patch` | Tên `@Param` của Mapper và Provider, đường dẫn placeholder |
| SQL thiếu SET hoặc sai dấu phẩy | Các nhánh chọn cột, xử lý command rỗng, cách dựng SQL |
| UPDATE/DELETE tác động sai phạm vi | Điều kiện tenant, định danh, version và giá trị đầu vào |
| INSERT không dùng default | Có đang chèn null thay vì bỏ cột không |
| Provider chạy nhưng dữ liệu chưa thay đổi | Giao dịch chưa commit, batch chưa flush hoặc statement không khớp bản ghi |

Một Provider tốt giữ tên tham số dễ theo dõi, chỉ chọn các fragment SQL được phép và để MyBatis bind giá trị. Với `@InsertProvider`, `@UpdateProvider`, `@DeleteProvider`, phần quan trọng không chỉ là chuyển SQL sang Java mà còn là giữ rõ tập cột được ghi, điều kiện tác động và kết quả cần kiểm tra sau thực thi.