# Cập nhật một phần hoặc toàn bộ các trường được phép

## 1. Mục tiêu và phạm vi

Trong chương **Câu lệnh CRUD** của module **MYBATIS**, UPDATE cần thể hiện rõ những cột được phép thay đổi và ý nghĩa của từng giá trị đầu vào. “Cập nhật toàn bộ” không nhất thiết là ghi lại mọi cột của bảng, còn “cập nhật một phần” không đơn giản là bỏ qua mọi giá trị null.

MyBatis cho phép chủ động viết SQL, bind tham số Java và sử dụng SQL động để tạo tập cột SET phù hợp. Lập trình viên vẫn phải xác định hợp đồng dữ liệu, điều kiện WHERE, quyền sửa trường và ranh giới giao dịch.

Sau bài học, bạn có thể:

- Phân biệt thay thế toàn bộ nhóm trường được phép với cập nhật một tập con.
- Thiết kế đầu vào có thể biểu diễn “không gửi”, “gửi giá trị” và “yêu cầu xóa giá trị”.
- Dùng thẻ `set` cho UPDATE động mà không tạo dấu phẩy thừa.
- Chặn yêu cầu rỗng và tránh cập nhật các trường ngoài quyền sửa.
- Kiểm tra số dòng ảnh hưởng và dùng version để phát hiện cập nhật cạnh tranh.

Các ví dụ dùng MyBatis 3 với SqlSession thuần và giao dịch JDBC thông thường. Khi tích hợp Spring Boot/MyBatis-Spring, ranh giới giao dịch phải được điều phối theo cơ chế Spring tương ứng.

## 2. “Toàn bộ” phải có một phạm vi xác định

Giả sử bảng `app_user` có:

| Cột | Vai trò | Ai được quyết định thay đổi trong ví dụ? |
| --- | --- | --- |
| `id` | Định danh người dùng | Dùng làm điều kiện, không phải nội dung sửa |
| `tenant_id` | Phạm vi dữ liệu | Nguồn ngữ cảnh đã được ứng dụng xác thực |
| `display_name` | Tên hiển thị | Cho phép sửa |
| `email` | Email liên hệ, có thể NULL | Cho phép sửa |
| `role_code` | Quyền của người dùng | Không thuộc API sửa hồ sơ này |
| `created_at` | Thời điểm tạo | Không thuộc nội dung sửa |
| `updated_at` | Thời điểm cập nhật | SQL/ứng dụng quản lý |
| `version` | Kiểm soát cập nhật cạnh tranh | SQL và quy tắc giao dịch quản lý |

Trong bài, “toàn bộ các trường được phép” là **display_name và email**. Nó không bao gồm role_code, tenant_id hay created_at.

Không lấy một Map tùy ý từ request rồi dùng các key làm tên cột SET. Các tên cột được ghi sẵn trong Mapper XML là danh sách cho phép dễ kiểm tra và review.

Các điều kiện tenant và quyền truy cập cũng phải có nguồn đáng tin cậy. Thêm `tenant_id = #{tenantId}` không tự xác nhận người gọi được phép lựa chọn bất kỳ tenantId nào.

## 3. Hai hợp đồng cập nhật

### 3.1. Thay thế toàn bộ nhóm trường được phép

Yêu cầu cung cấp trạng thái đích của cả hai trường:

```text
Tên mới: bắt buộc và không rỗng
Email mới: có thể là chuỗi hoặc NULL theo hợp đồng
```

SQL luôn SET cả display_name và email. Nếu email là null, cột email được đặt thành SQL NULL; không giữ nguyên email cũ.

Lựa chọn này phù hợp khi biểu mẫu hoặc API thật sự sở hữu toàn bộ nhóm trường và có thể gửi trạng thái đích đầy đủ.

### 3.2. Cập nhật một phần

Yêu cầu chỉ thay các trường đã được chỉ định. Với từng trường, cần phân biệt:

| Trạng thái yêu cầu | Ý nghĩa |
| --- | --- |
| Không gửi trường | Giữ nguyên giá trị hiện tại |
| Gửi giá trị khác NULL | Ghi giá trị mới |
| Gửi NULL | Xóa giá trị nếu trường được phép NULL; nếu không thì từ chối |

Ví dụ:

```json
{"displayName": "An Nguyễn"}
```

chỉ sửa tên, giữ email.

```json
{"email": null}
```

yêu cầu xóa email theo hợp đồng của bài.

```json
{}
```

là yêu cầu rỗng và bị từ chối trong ví dụ này.

Không nên chỉ dùng một field String nullable rồi kỳ vọng nó tự phân biệt trường vắng mặt với trường có mặt mang null. Bước chuyển đổi request sang đối tượng cập nhật phải bảo toàn thông tin có mặt của trường.

## 4. Vì sao if field != null chưa đủ?

Một cách UPDATE động thường gặp:

```xml
<set>
    <if test="displayName != null">
        display_name = #{displayName},
    </if>
    <if test="email != null">
        email = #{email},
    </if>
</set>
```

Cách này chỉ phù hợp nếu hợp đồng đã quyết định rõ rằng null luôn có nghĩa “không cập nhật”. Nó không thể diễn đạt yêu cầu “đặt email thành NULL”.

Các giá trị rỗng khác cũng cần chính sách riêng:

- `""` là chuỗi rỗng, không phải tự động là “không gửi”.
- `0` là một số có giá trị, không phải tự động là “không gửi”.
- `false` là một lựa chọn boolean, không phải tự động là “không gửi”.

Vì vậy, hợp đồng cập nhật cần được thiết kế trước biểu thức `if`. Không chọn điều kiện chỉ vì nó làm SQL ngắn hơn.

## 5. Đối tượng đầu vào cho hai cách cập nhật

### 5.1. Đối tượng thay thế

```java
package example.persistence;

public class ProfileReplacement {
    private String displayName;
    private String email;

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

Đối tượng này chỉ chứa hai trường được phép sửa. ID, tenantId và version kỳ vọng sẽ được truyền theo tham số riêng, thay vì để toàn bộ thực thể database trở thành nội dung chỉnh sửa.

Nếu API nhận JSON, bước tiếp nhận yêu cầu phải bảo đảm trạng thái đích đáp ứng hợp đồng. Không mặc định rằng cấu trúc Java đơn giản đã chứng minh mọi field JSON bắt buộc đều có mặt.

### 5.2. Đối tượng cập nhật một phần

```java
package example.persistence;

public class ProfilePatch {
    private boolean displayNameSpecified;
    private String displayName;
    private boolean emailSpecified;
    private String email;

    public boolean isDisplayNameSpecified() {
        return displayNameSpecified;
    }

    public void setDisplayNameSpecified(boolean displayNameSpecified) {
        this.displayNameSpecified = displayNameSpecified;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public boolean isEmailSpecified() {
        return emailSpecified;
    }

    public void setEmailSpecified(boolean emailSpecified) {
        this.emailSpecified = emailSpecified;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public boolean hasChanges() {
        return displayNameSpecified || emailSpecified;
    }
}
```

Cờ `emailSpecified` tách việc có yêu cầu sửa khỏi giá trị email:

```java
ProfilePatch clearEmail = new ProfilePatch();
clearEmail.setEmailSpecified(true);
clearEmail.setEmail(null);
```

Yêu cầu chỉ sửa tên:

```java
ProfilePatch rename = new ProfilePatch();
rename.setDisplayNameSpecified(true);
rename.setDisplayName("An Nguyễn");
```

Những cờ này là mô hình nội bộ minh họa. Không bắt buộc public API phải yêu cầu người dùng gửi các field `emailSpecified`. Tầng chuyển đổi request có thể đặt cờ dựa trên sự hiện diện thật của field JSON hoặc định dạng đầu vào đang dùng.

Không tự đặt cờ chỉ vì giá trị khác null; làm vậy sẽ lại mất khả năng biểu diễn yêu cầu xóa email.

## 6. Mapper interface với định danh và version riêng

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface ProfileMapper {
    int replaceAllowedFields(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("expectedVersion") Long expectedVersion,
        @Param("changes") ProfileReplacement changes
    );

    int patchAllowedFields(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("expectedVersion") Long expectedVersion,
        @Param("changes") ProfilePatch changes
    );
}
```

Tên phương thức phân biệt hai hợp đồng. @Param giúp đường dẫn như `changes.email` ổn định trong XML.

Giá trị trả về là số dòng ảnh hưởng trong chế độ thực thi ghi thông thường. Ví dụ dùng session SIMPLE để giữ rõ ý nghĩa này; không diễn giải giá trị trả ngay của ExecutorType.BATCH theo cùng giả định.

## 7. SQL thay thế toàn bộ các trường được phép

```xml
<update id="replaceAllowedFields">
    UPDATE app_user
    SET display_name = #{changes.displayName, jdbcType=VARCHAR},
        email = #{changes.email, jdbcType=VARCHAR},
        version = version + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE id = #{id, jdbcType=BIGINT}
      AND tenant_id = #{tenantId, jdbcType=BIGINT}
      AND version = #{expectedVersion, jdbcType=BIGINT}
</update>
```

Chỉ hai trường nội dung được ghi. version và updated_at là metadata do quy trình cập nhật quản lý.

Khi email mới là null, khai báo `jdbcType=VARCHAR` giúp diễn đạt kiểu SQL cho đường bind null. Không cần dùng `${...}` và không đặt dấu nháy quanh placeholder.

SQL không tự kiểm tra displayName hợp lệ về nghiệp vụ. Tầng service phải từ chối tên null hoặc chỉ chứa khoảng trắng; schema cũng nên có các ràng buộc phù hợp.

Thay thế toàn bộ không nên được triển khai bằng cách lấy một thực thể đã đọc từ lâu rồi UPDATE mọi field của thực thể đó. Cách đó có thể ghi đè các giá trị người gọi không có ý định thay đổi hoặc không được phép sửa.

## 8. SQL cập nhật một phần với set

```xml
<update id="patchAllowedFields">
    UPDATE app_user
    <set>
        <if test="changes != null and changes.displayNameSpecified">
            display_name = #{changes.displayName, jdbcType=VARCHAR},
        </if>
        <if test="changes != null and changes.emailSpecified">
            email = #{changes.email, jdbcType=VARCHAR},
        </if>
        version = version + 1,
        updated_at = CURRENT_TIMESTAMP
    </set>
    WHERE id = #{id, jdbcType=BIGINT}
      AND tenant_id = #{tenantId, jdbcType=BIGINT}
      AND version = #{expectedVersion, jdbcType=BIGINT}
    <if test="changes == null
              or (!changes.displayNameSpecified and !changes.emailSpecified)">
        AND 1 = 0
    </if>
</update>
```

Thẻ `set` thêm từ khóa SET và xử lý dấu phẩy cuối theo cơ chế trim tương ứng. Nó giúp các nhánh động tạo cú pháp đúng mà không phải tự đoán nhánh cuối cùng.

Hai điều cần tách rõ:

1. **Cú pháp SET hợp lệ:** ví dụ luôn có version và updated_at.
2. **Yêu cầu có ý nghĩa nghiệp vụ:** phải có ít nhất một trường được phép sửa được chỉ định.

Nếu chỉ thêm metadata để tránh SET rỗng mà không kiểm tra yêu cầu rỗng, một request không sửa nội dung vẫn có thể tăng version và thay updated_at. Ví dụ chặn điều đó ở service, đồng thời có điều kiện `AND 1 = 0` làm lớp bảo vệ cho trường hợp patch null hoặc không có field nào được chỉ định.

Nhánh bảo vệ không cập nhật dòng nào. Nó không thay thông báo lỗi đầu vào của service bằng một kết quả “thành công không làm gì”.

### 8.1. SQL khi chỉ đổi tên

Với `displayNameSpecified=true`, `emailSpecified=false`:

```sql
UPDATE app_user
SET display_name = ?,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = ?
  AND tenant_id = ?
  AND version = ?
```

Cột email không nằm trong SET nên được giữ nguyên.

### 8.2. SQL khi xóa email

Với `emailSpecified=true`, email null và không chỉ định tên:

```sql
UPDATE app_user
SET email = ?,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = ?
  AND tenant_id = ?
  AND version = ?
```

Placeholder email được bind thành SQL NULL theo kiểu phù hợp. Việc cột có chấp nhận NULL hay không vẫn do schema và hợp đồng dữ liệu quyết định.

## 9. Ghép hai statement vào Mapper XML

Hai khối update ở trên nằm trong cùng namespace:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.ProfileMapper">
    <!-- Đặt update replaceAllowedFields ở đây. -->
    <!-- Đặt update patchAllowedFields ở đây. -->
</mapper>
```

Đây là khung vị trí, không phải một XML có đầy đủ SQL để chạy nếu chưa ghép các statement đã trình bày. Mỗi ID khớp một phương thức trong interface.

Các ví dụ còn cần bảng có cột version không null, các kiểu cột phù hợp, dữ liệu ban đầu và cơ chế nạp Mapper. MyBatis không tự tạo schema từ DTO.

## 10. Service kiểm tra đầu vào và commit

Ví dụ sau quản lý MyBatis thuần. Các giá trị định danh phải được lấy từ ngữ cảnh đã được ứng dụng cho phép truy cập.

```java
package example.service;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

import example.persistence.ProfileMapper;
import example.persistence.ProfilePatch;
import example.persistence.ProfileReplacement;

public final class ProfileService {
    private final SqlSessionFactory factory;

    public ProfileService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void replace(
            Long tenantId,
            Long id,
            Long expectedVersion,
            ProfileReplacement changes) {
        validateTarget(tenantId, id, expectedVersion);
        if (changes == null) {
            throw new IllegalArgumentException("Thiếu nội dung thay thế");
        }
        validateDisplayName(changes.getDisplayName());

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE)) {
            ProfileMapper mapper = session.getMapper(ProfileMapper.class);
            int rows = mapper.replaceAllowedFields(
                tenantId, id, expectedVersion, changes
            );
            requireOneRow(rows);
            session.commit();
        }
    }

    public void patch(
            Long tenantId,
            Long id,
            Long expectedVersion,
            ProfilePatch changes) {
        validateTarget(tenantId, id, expectedVersion);
        if (changes == null || !changes.hasChanges()) {
            throw new IllegalArgumentException("Không có trường cần cập nhật");
        }
        if (changes.isDisplayNameSpecified()) {
            validateDisplayName(changes.getDisplayName());
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE)) {
            ProfileMapper mapper = session.getMapper(ProfileMapper.class);
            int rows = mapper.patchAllowedFields(
                tenantId, id, expectedVersion, changes
            );
            requireOneRow(rows);
            session.commit();
        }
    }

    private static void validateTarget(
            Long tenantId, Long id, Long expectedVersion) {
        if (tenantId == null || tenantId <= 0L
                || id == null || id <= 0L
                || expectedVersion == null || expectedVersion < 0L) {
            throw new IllegalArgumentException("Định danh hoặc version không hợp lệ");
        }
    }

    private static void validateDisplayName(String displayName) {
        if (displayName == null || displayName.trim().isEmpty()) {
            throw new IllegalArgumentException("Tên hiển thị không được rỗng");
        }
    }

    private static void requireOneRow(int rows) {
        if (rows != 1) {
            throw new IllegalStateException("Không cập nhật đúng một hồ sơ");
        }
    }
}
```

Ví dụ mới chỉ kiểm tra các điều kiện tối thiểu để làm rõ luồng. Định dạng email, độ dài, chuẩn hóa dữ liệu và các quy tắc nghiệp vụ khác cần được bổ sung theo schema và yêu cầu ứng dụng.

Phép kiểm tra `trim().isEmpty()` không tự lưu tên đã trim. Nếu muốn chuẩn hóa tên trước khi ghi, cần thực hiện rõ ràng ở bước xử lý đầu vào.

Nếu có ngoại lệ trước commit, session vẫn được đóng. Với session thuần, transaction JDBC và các thao tác ghi được MyBatis theo dõi như ví dụ, phần ghi chưa xác nhận được xử lý theo cơ chế rollback khi kết thúc tương ứng. Không mở rộng giả định này sang các giao dịch do bên ngoài quản lý hoặc thao tác ngoài theo dõi của session.

## 11. Version và cập nhật cạnh tranh

Giả sử bản ghi có version 5. Hai người cùng đọc trạng thái đó:

```text
Người A gửi đổi tên, expectedVersion=5.
Người B gửi đổi email, expectedVersion=5.
```

Lệnh A cập nhật thành công và tăng version lên 6. Lệnh B chạy sau với điều kiện version 5 sẽ không còn khớp bản ghi đó.

Điều này giúp phát hiện rằng B đang dựa trên một trạng thái cũ. Không tự chạy lại B bằng version mới nếu chưa có chính sách xử lý xung đột; hành động đó có thể bỏ qua một thay đổi cần người dùng xem lại.

Ngay cả hai patch sửa các cột khác nhau cũng xung đột theo mô hình version cho toàn bản ghi trong bài. Đây là lựa chọn bảo vệ tính nhất quán của hồ sơ, không phải một hệ thống tự merge từng field.

Nếu nghiệp vụ cho phép merge theo trường, cần thiết kế điều kiện cạnh tranh và các bất biến liên trường phù hợp. UPDATE động tự nó không giải quyết bài toán đó.

MyBatis lõi không tự tăng version hoặc thêm điều kiện optimistic locking chỉ vì DTO có thuộc tính version. Trong ví dụ, SQL biểu đạt cả hai việc.

## 12. Diễn giải số dòng bị ảnh hưởng

Với ID duy nhất, tenant đúng và version khớp, kỳ vọng là một dòng:

| Kết quả | Cách hiểu cần xem xét |
| --- | --- |
| 1 | Có một dòng được cập nhật theo điều kiện, nhưng vẫn cần commit để xác nhận giao dịch |
| 0 | Không có dòng phù hợp, version cũ, sai phạm vi hoặc nhánh bảo vệ patch rỗng |
| Lớn hơn 1 | Điều kiện hoặc giả định về tính duy nhất có vấn đề |
| Ngoại lệ | Có thể lỗi bind, SQL, ràng buộc hoặc kết nối; không coi là một kết quả 0 bình thường |

Chỉ từ số 0, không thể luôn phân biệt bản ghi không tồn tại với bản ghi ở tenant khác hoặc version đã thay đổi. Ứng dụng cần quyết định cách phản hồi phù hợp, tránh vô tình tiết lộ dữ liệu ngoài quyền truy cập.

Các driver/hệ quản trị có thể khác nhau khi báo số dòng khớp hoặc thật sự thay đổi với một UPDATE không đổi giá trị. Ví dụ luôn tăng version khi cập nhật hợp lệ, nên ngay cả tên/email giống giá trị cũ vẫn có một thay đổi metadata có chủ đích.

Nếu nghiệp vụ muốn bỏ qua yêu cầu không làm thay đổi nội dung, cần thiết kế thêm cách nhận diện và phản hồi. Đó là chính sách khác với “patch không có field nào”.

## 13. Những cách viết dễ gây lỗi

### 13.1. Bỏ điều kiện định danh khi ID null

Không dùng điều kiện động theo hướng chỉ thêm WHERE id khi id khác null rồi vẫn cho UPDATE chạy khi id thiếu. Với thao tác sửa một hồ sơ, định danh là bắt buộc và WHERE phải có cấu trúc cố định.

Thẻ `set` chỉ xử lý phần SET; nó không bảo đảm UPDATE có WHERE an toàn hoặc đúng phạm vi.

### 13.2. Ghi lại tất cả thuộc tính của thực thể

Một entity có thể chứa role, tenant, trạng thái quản trị và metadata. Dùng chính nó làm payload rồi UPDATE mọi thuộc tính mở rộng phạm vi sửa quá mức.

DTO chỉ chứa trường được phép và các cột SET viết cố định giúp kiểm soát vấn đề này. Kiểm tra quyền và schema vẫn cần tồn tại ở các lớp phù hợp.

### 13.3. Dùng COALESCE để giữ cũ nhưng vẫn muốn cho phép xóa

```sql
SET email = COALESCE(?, email)
```

thể hiện null nghĩa là giữ email cũ. Nó không thể đồng thời biểu đạt null nghĩa là xóa email trong cùng hợp đồng chỉ dựa trên giá trị đó.

Nếu cần ba trạng thái, phải thêm thông tin hiện diện như patch của bài hoặc một cấu trúc tương đương.

### 13.4. Tự ghép tên cột bằng đầu vào

Không chuyển từ DTO hai trường sang SQL kiểu `${columnName} = #{value}` với columnName do người gọi tùy ý cung cấp. Bind value không bảo vệ phần cấu trúc được ghép trực tiếp.

Khi cần một API cập nhật tổng quát, vẫn phải có danh sách trường và kiểu được kiểm soát. Không biến yêu cầu linh hoạt thành quyền sửa mọi cột.

### 13.5. Bật batch rồi giữ nguyên giả định số dòng

Trong ExecutorType.BATCH, giá trị trả ngay của từng lời gọi UPDATE không nên được kiểm tra như số dòng cuối cùng theo mẫu service SIMPLE. Cần xử lý flush và kết quả batch theo hợp đồng riêng.

SQL động còn tạo các hình dạng SET khác nhau, có thể ảnh hưởng việc gom lệnh trong batch. Cần đo theo dữ liệu và cách dùng thực tế thay vì mặc định batch luôn tạo một lô đồng nhất.

## 14. Kiểm chứng bằng dữ liệu có giá trị phân biệt

Giả sử hồ sơ ban đầu:

```text
id=101, tenant_id=42
 display_name="An cũ"
 email="an.old@example.com"
 role_code="MEMBER"
 version=5
```

Các tình huống cần kiểm chứng trong dự án:

| Tình huống | Điều phải xác nhận |
| --- | --- |
| Thay thế tên và email | Cả hai field nhận trạng thái đích; role và created_at giữ nguyên |
| Thay thế với email null | Email trở thành SQL NULL nếu schema cho phép |
| Patch chỉ tên | Tên đổi, email không đổi |
| Patch chỉ xóa email | Email NULL, tên không đổi |
| Patch cả hai field | Cả hai đổi trong cùng giao dịch |
| Patch rỗng | Bị từ chối; version và updated_at không đổi |
| Tên được chỉ định nhưng null/rỗng | Bị từ chối theo hợp đồng |
| Sai tenant | Không cập nhật hồ sơ ngoài phạm vi |
| Version cũ | Không ghi đè trạng thái mới |
| Một thao tác liên quan phía sau thất bại | Rollback cả đơn vị công việc khi nghiệp vụ yêu cầu nguyên tử |

Nên đọc lại bằng ngữ cảnh phù hợp sau commit và xác nhận cả những cột không được phép đổi. Chỉ kiểm tra số dòng bằng 1 có thể bỏ sót một UPDATE đã sửa thêm role hoặc xóa nhầm email.

Nếu hệ quản trị hoặc driver khác môi trường phát triển, cần kiểm tra cách bind null, thời gian, số dòng ảnh hưởng và ràng buộc schema trên hệ mục tiêu.

Các tình huống trên là hướng dẫn áp dụng, không phải xác nhận rằng các ví dụ trong bài đã được chạy ở môi trường hiện tại.

## 15. Tích hợp vào Spring Boot

Trong ứng dụng MyBatis-Spring, Mapper thường được inject vào service và ranh giới giao dịch được cấu hình bằng cơ chế Spring phù hợp. Không tự mở một session thuần riêng rồi giả định nó tham gia giao dịch hiện có.

Các nguyên tắc hợp đồng vẫn giữ nguyên:

- Chỉ đưa các cột cho phép vào SET.
- Giữ định danh, phạm vi dữ liệu và version trong WHERE theo yêu cầu.
- Phân biệt trường không gửi với yêu cầu đặt null.
- Kiểm tra số dòng theo chế độ thực thi được dùng.
- Xác nhận commit/rollback bằng giao dịch thực tế.

Cache không thay thế kiểm soát cạnh tranh. TypeHandler không thay quyết định trường nào được sửa. ResultMap dùng để nhận dữ liệu đọc, không tự quyết định danh sách cột UPDATE.

## 16. Tự kiểm tra

1. “Cập nhật toàn bộ” có nghĩa phải SET tất cả các cột của bảng không?
2. Vì sao chỉ kiểm tra email khác null không biểu đạt được yêu cầu xóa email?
3. Thẻ set có bảo đảm UPDATE không thiếu WHERE không?
4. Vì sao patch rỗng vẫn cần được chặn nếu SQL luôn cập nhật updated_at?
5. Version có tự được MyBatis tăng chỉ vì DTO có field version không?
6. Số dòng bằng 0 có luôn nghĩa là bản ghi không tồn tại không?
7. Hai patch sửa hai cột khác nhau có chắc không xung đột không?

**Gợi ý trả lời:**

1. Không. Phải định nghĩa nhóm trường được phép sửa cho API hoặc nghiệp vụ cụ thể.
2. Null đã bị dùng để biểu thị không cập nhật; cần thêm thông tin hiện diện để phân biệt yêu cầu xóa.
3. Không. set chủ yếu xử lý cú pháp SET và dấu phẩy; điều kiện định danh/phạm vi phải được thiết kế riêng.
4. Nếu không chặn, một yêu cầu không sửa nội dung vẫn có thể đổi metadata hoặc tăng version ngoài ý định.
5. Không. SQL hoặc cơ chế bổ sung được cấu hình phải thể hiện quy tắc đó.
6. Không. Có thể sai tenant, version cũ hoặc nhánh bảo vệ không cho cập nhật.
7. Không chắc. Với version cho toàn bản ghi như ví dụ, patch thứ hai dựa trên version cũ sẽ bị phát hiện là xung đột.

Một UPDATE rõ ràng phải trả lời được **trường nào được phép đổi, trường nào thật sự được yêu cầu đổi, NULL có ý nghĩa gì và bản ghi nào được phép nhận thay đổi**. Khi hợp đồng đó được thể hiện đồng bộ trong DTO, service và SQL, MyBatis có thể thực thi cập nhật linh hoạt mà vẫn giữ được phạm vi kiểm soát.