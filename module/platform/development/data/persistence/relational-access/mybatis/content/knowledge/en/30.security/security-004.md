# Ngăn SQL động cập nhật hoặc xóa ngoài phạm vi cho phép

Một câu `UPDATE` hoặc `DELETE` có thể dùng toàn bộ `#{...}` mà vẫn nguy hiểm nếu điều kiện xác định phạm vi bị mất. Trong MyBatis, `<where>`, `<set>` và `<if>` giúp tạo SQL hợp lệ về hình thức; chúng không tự hiểu thao tác được phép tác động đến một bản ghi, một tenant hay một tập ID cụ thể.

Bài này tập trung vào cách giữ các điều kiện bắt buộc, xử lý đầu vào rỗng theo hướng không mở rộng phạm vi và kiểm tra kết quả trước khi transaction được commit. Mục tiêu là làm cho trường hợp thiếu hoặc sai dữ liệu dẫn đến từ chối thao tác hoặc không có bản ghi bị tác động, thay vì trở thành một lệnh rộng hơn.

## 1. Trước hết phải định nghĩa phạm vi

“Có `WHERE`” chưa đủ để nói một lệnh an toàn. Cần biết hợp đồng thao tác:

| Loại lệnh | Phạm vi điển hình |
|---|---|
| Sửa hồ sơ | Một ID thuộc tenant và quyền của người gọi |
| Đổi trạng thái theo phiên bản | Một ID, tenant và version hiện hành |
| Xóa một tập đã chọn | Tập ID không rỗng, thuộc tenant, có giới hạn kích thước |
| Dọn dữ liệu cũ | Tenant hoặc phạm vi quản trị đã xác định, mốc thời gian bắt buộc, xử lý theo lô |
| Xóa toàn bộ theo nghiệp vụ đặc biệt | Lệnh riêng, quyền riêng và quy trình có chủ đích |

Một thao tác “sửa một người dùng” không được âm thầm biến thành “sửa mọi người dùng trong tenant” khi ID bị thiếu. Tương tự, một bộ lọc tùy chọn không nên mặc nhiên mang ý nghĩa “không có bộ lọc thì xử lý tất cả”.

## 2. Bẫy của `<where>` với điều kiện tùy chọn

Ví dụ không an toàn:

```xml
<delete id="deleteByFilter">
    DELETE FROM app_user
    <where>
        <if test="tenantId != null">
            tenant_id = #{tenantId}
        </if>
        <if test="id != null">
            AND id = #{id}
        </if>
    </where>
</delete>
```

Nếu cả `tenantId` và `id` đều thiếu, phần `<where>` có thể không sinh điều kiện nào. SQL còn lại là:

```sql
DELETE FROM app_user
```

Nếu chỉ có `tenantId`, thao tác có thể xóa mọi bản ghi trong tenant đó dù người dùng chỉ định xóa một bản ghi.

`<where>` chỉ thêm từ khóa `WHERE` khi có nội dung và xử lý một số toán tử nối ở đầu. Nó không yêu cầu phải có ID, tenant hoặc bất kỳ điều kiện nghiệp vụ nào.

Tương tự, viết:

```sql
WHERE 1 = 1
```

rồi nối các điều kiện tùy chọn không làm phạm vi an toàn hơn. Khi không có điều kiện bổ sung, biểu thức vẫn đúng với mọi bản ghi.

## 3. Giữ điều kiện bắt buộc ở phần SQL cố định

Với thao tác xóa đúng một người dùng trong tenant:

```java
public interface UserMapper {
    int deleteById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

```xml
<delete id="deleteById">
    DELETE FROM app_user
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</delete>
```

`@Param` ở đây thuộc `org.apache.ibatis.annotations.Param`. Hai điều kiện không nằm trong `<if>` nên không bị bỏ vì một giá trị thiếu.

Service vẫn phải kiểm tra ID hợp lệ theo miền dữ liệu và người gọi có quyền thao tác. Kiểu `long` không tự chứng minh quyền hoặc tính hợp lệ. Điểm quan trọng là thiết kế mapper không dùng sự vắng mặt của ID như một tín hiệu để nới rộng SQL.

Nếu có quyền sở hữu theo người dùng, trạng thái hoặc version bắt buộc, thêm các điều kiện đó theo hợp đồng. Không biến chúng thành tùy chọn chỉ để dùng chung một statement cho nhiều luồng khác nhau.

## 4. Phạm vi tenant phải đến từ ngữ cảnh đã kiểm tra

Một request có thể gửi:

```json
{
  "tenantId": 999,
  "ids": [10, 11]
}
```

Không có gì trong `#{tenantId}` xác nhận người gọi thuộc tenant 999. Placeholder chỉ giữ giá trị riêng khỏi cú pháp SQL.

Luồng phù hợp thường là:

```text
Danh tính đã xác thực
        |
        v
Xác định tenant và quyền thao tác
        |
        v
Kết hợp với đích do request lựa chọn
        |
        v
Mapper nhận tenant đã được xác minh
```

Với thao tác quản trị có thể chọn tenant, phải có kiểm tra quyền tương ứng. Không dùng cùng một phương thức service cho thao tác thông thường và thao tác toàn hệ thống chỉ bằng cách cho phép `tenantId = null`.

## 5. Xóa theo danh sách: danh sách rỗng không được mở rộng phạm vi

Interface:

```java
int deleteByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);
```

SQL có nhánh không tác động khi danh sách không dùng được:

```xml
<delete id="deleteByIds">
    DELETE FROM app_user
    WHERE tenant_id = #{tenantId}
      AND
      <choose>
          <when test="ids != null and !ids.isEmpty()">
              id IN
              <foreach collection="ids"
                       item="id"
                       open="("
                       separator=","
                       close=")">
                  #{id}
              </foreach>
          </when>
          <otherwise>
              1 = 0
          </otherwise>
      </choose>
</delete>
```

Nếu `ids` rỗng hoặc `null`, SQL vẫn có điều kiện không thể đúng. Không có tình huống bỏ `IN` rồi chỉ còn tenant hoặc toàn bảng.

Đây là lớp phòng vệ ở mapper. Service nên từ chối danh sách rỗng trước khi truy vấn để trả lỗi đầu vào rõ và tránh thực hiện công việc không cần thiết.

Không viết theo mẫu sau:

```xml
<if test="ids != null and !ids.isEmpty()">
    AND id IN (...)
</if>
```

nếu việc bỏ điều kiện đó làm thay đổi phạm vi lệnh. Một nhánh SQL tùy chọn chỉ phù hợp khi chính điều kiện đó thật sự là tùy chọn theo nghiệp vụ.

## 6. Kiểm tra danh sách ở service

Ví dụ giới hạn tối đa 100 ID, không chấp nhận null, giá trị không hợp lệ hoặc trùng lặp:

```java
static List<Long> validateIds(List<Long> requestedIds) {
    if (requestedIds == null || requestedIds.isEmpty()) {
        throw new IllegalArgumentException("ids must not be empty");
    }
    if (requestedIds.size() > 100) {
        throw new IllegalArgumentException("too many ids");
    }

    Set<Long> uniqueIds = new LinkedHashSet<>();

    for (Long id : requestedIds) {
        if (id == null || id <= 0) {
            throw new IllegalArgumentException("invalid id");
        }
        if (!uniqueIds.add(id)) {
            throw new IllegalArgumentException("duplicate id");
        }
    }

    return new ArrayList<>(uniqueIds);
}
```

Các collection ở ví dụ thuộc `java.util`. Điều kiện `id > 0` là quy ước miền dữ liệu minh họa, cần điều chỉnh nếu hệ thống dùng một miền ID khác.

Có thể chọn chuẩn hóa trùng lặp thay vì từ chối, nhưng khi đó phải kiểm tra số dòng theo số ID khác nhau. Không so sánh số dòng bị xóa với độ dài danh sách có trùng rồi kết luận phạm vi sai.

Giới hạn số phần tử cũng giúp kiểm soát chi phí, số placeholder và giới hạn của database hoặc driver.

## 7. `<set>` không bảo vệ phạm vi cập nhật

Ví dụ:

```xml
<update id="updateByFilter">
    UPDATE app_user
    <set>
        <if test="displayName != null">
            display_name = #{displayName},
        </if>
        <if test="email != null">
            email = #{email},
        </if>
    </set>
    <where>
        <if test="id != null">
            id = #{id}
        </if>
    </where>
</update>
```

Nếu có tên mới nhưng thiếu ID, một SQL hợp lệ có thể cập nhật toàn bảng. Nếu không có cột nào được chọn, `<set>` cũng không tự chuyển thao tác thành một “không làm gì” có hợp đồng rõ; SQL có thể không hợp lệ.

Cần xử lý riêng hai câu hỏi:

1. **Được thay đổi cột nào?**
2. **Được thay đổi bản ghi nào?**

Danh sách cột cho phép không thay thế điều kiện đích. Điều kiện đích đúng cũng không cho phép client sửa mọi cột của bản ghi.

## 8. Biểu diễn patch bằng ý định rõ

Chỉ kiểm tra `value != null` có thể không phân biệt được:

- Không yêu cầu thay đổi field.
- Yêu cầu đặt field thành `null`.

Một kiểu đầu vào nội bộ có thể giữ cờ thay đổi riêng:

```java
public final class ProfilePatch {
    private final boolean changeDisplayName;
    private final String displayName;
    private final boolean changeEmail;
    private final String email;

    public ProfilePatch(
            boolean changeDisplayName,
            String displayName,
            boolean changeEmail,
            String email) {
        this.changeDisplayName = changeDisplayName;
        this.displayName = displayName;
        this.changeEmail = changeEmail;
        this.email = email;
    }

    public boolean isChangeDisplayName() {
        return changeDisplayName;
    }

    public String getDisplayName() {
        return displayName;
    }

    public boolean isChangeEmail() {
        return changeEmail;
    }

    public String getEmail() {
        return email;
    }
}
```

Service quyết định cột nào được phép xóa giá trị, kiểm tra ràng buộc và từ chối patch không có thay đổi. Client không được gửi tên cột hoặc một chuỗi `SET` tự do.

Đối tượng này minh họa cách thể hiện ý định ở bên trong ứng dụng. Cách endpoint JSON biểu diễn field không có mặt cần được thiết kế tương ứng; một cờ boolean không tự xuất hiện đúng chỉ vì binder nhận một DTO.

## 9. Update động với điều kiện đích cố định

Interface:

```java
int updateProfile(
    @Param("tenantId") long tenantId,
    @Param("id") long id,
    @Param("expectedVersion") int expectedVersion,
    @Param("patch") ProfilePatch patch
);
```

XML:

```xml
<update id="updateProfile">
    UPDATE app_user
    <set>
        <if test="patch != null and patch.changeDisplayName">
            display_name = #{patch.displayName},
        </if>
        <if test="patch != null and patch.changeEmail">
            email = #{patch.email},
        </if>
        version = version + 1
    </set>
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
      AND
      <choose>
          <when test="patch != null and
                      (patch.changeDisplayName or patch.changeEmail)">
              1 = 1
          </when>
          <otherwise>
              1 = 0
          </otherwise>
      </choose>
</update>
```

Các điểm bảo vệ:

- Tenant, ID và version luôn có trong `WHERE`.
- Chỉ tên và email có thể được thay đổi; không có `${setClause}`.
- Version được tăng bởi SQL, không lấy một version mới tùy ý từ client.
- Patch rỗng hoặc `null` không thay đổi bản ghi, kể cả version.
- Phần `SET` vẫn có hình thức hợp lệ nhờ phép tăng version, nhưng chỉ được thực thi khi điều kiện patch cho phép.

Service vẫn nên từ chối patch rỗng trước mapper. Nhánh `1 = 0` là phòng vệ khi có đường gọi khác hoặc lỗi tích hợp, không thay thế thông báo lỗi đầu vào.

## 10. Kiểm tra số dòng trước khi transaction kết thúc

Với thao tác xóa một tập ID, có hai hợp đồng phổ biến:

- Xóa tất cả ID hợp lệ thuộc phạm vi; ID không tồn tại được bỏ qua.
- Yêu cầu mọi ID đã chọn đều thuộc phạm vi và bị xóa; thiếu một ID thì rollback toàn bộ.

Cần chọn rõ. Ví dụ dưới đây dùng hợp đồng thứ hai:

```java
@Transactional
public int deleteUsers(List<Long> requestedIds) {
    long tenantId = tenantContext.requireTenantId();
    accessPolicy.requireCanDeleteUsers(tenantId);

    List<Long> ids = validateIds(requestedIds);
    int affected = userMapper.deleteByIds(tenantId, ids);

    if (affected != ids.size()) {
        throw new IllegalStateException("Delete scope mismatch");
    }

    return affected;
}
```

`tenantContext` và `accessPolicy` là thành phần ứng dụng cung cấp. `@Transactional` trong ví dụ là cơ chế transaction của Spring; phương thức phải được gọi qua cơ chế áp dụng transaction đúng, mapper phải tham gia cùng transaction và exception phải dẫn đến rollback theo cấu hình thực tế.

Điều kiện số dòng phải được kiểm tra **trước commit**. Nếu lệnh đã chạy trong auto-commit hoặc một transaction khác, ném exception sau đó không tự phục hồi dữ liệu đã commit.

Không coi số dòng là lớp bảo vệ duy nhất. Một lệnh quá rộng vẫn có thể gây chi phí khóa và xử lý trước khi bị rollback; điều kiện phạm vi trong SQL phải đúng ngay từ đầu.

## 11. Hiểu giới hạn của số dòng bị tác động

Cách diễn giải row count phụ thuộc loại lệnh, database, driver và cấu hình. Với update không làm thay đổi giá trị, một số cấu hình có thể phản ánh số dòng khớp hoặc số dòng thực sự thay đổi khác nhau.

Cần xác nhận hợp đồng trên môi trường mục tiêu. Đặc biệt:

- Không tự coi `0` luôn có nghĩa là không tồn tại nếu update có thể giữ nguyên dữ liệu.
- Với optimistic locking, việc tăng version giúp thao tác cập nhật thành công tạo ra thay đổi rõ, nhưng vẫn cần kiểm thử số dòng thực tế.
- Trigger hoặc cascade có thể tác động đến dữ liệu liên quan mà số dòng mapper trả về không mô tả đầy đủ.
- Với batch, kết quả từ lần gọi mapper chưa chắc là row count cuối cùng của từng lệnh.

Khi dùng `ExecutorType.BATCH`, phải xét thời điểm flush, `BatchResult` và kết quả JDBC. Các giá trị đặc biệt như `Statement.SUCCESS_NO_INFO` không cho biết một số dòng chính xác để so sánh với kích thước tập ID. Nếu hợp đồng bắt buộc biết chính xác phạm vi, phải chọn cơ chế thực thi và kiểm chứng đáp ứng được yêu cầu đó.

Không áp dụng nguyên xi ví dụ kiểm tra `affected` của chế độ thực thi thông thường cho batch rồi giả định có cùng ý nghĩa.

## 12. Cẩn thận với `OR` và dấu ngoặc

SQL sau có thể vượt phạm vi tenant:

```sql
WHERE tenant_id = ?
  AND status_code = ?
   OR email_verified = FALSE
```

Do độ ưu tiên toán tử, điều kiện `email_verified = FALSE` có thể chọn bản ghi ngoài tenant mong muốn.

Nếu ý định là giới hạn tenant trước rồi chọn một trong hai điều kiện:

```sql
WHERE tenant_id = ?
  AND (
      status_code = ?
      OR email_verified = FALSE
  )
```

Trong SQL động, các nhánh bật/tắt có thể làm nhóm điều kiện trở nên khó đọc. Nên giữ nhóm ngoặc rõ và kiểm thử từng tổ hợp có ý nghĩa, đặc biệt với lệnh ghi.

Có tenant trong văn bản SQL không đủ; cần tenant ràng buộc toàn bộ biểu thức chọn bản ghi.

## 13. Xóa mềm vẫn là một lệnh ghi cần phạm vi

Xóa mềm thường có dạng:

```sql
UPDATE app_user
SET deleted_at = ?, version = version + 1
WHERE tenant_id = ?
  AND id = ?
  AND deleted_at IS NULL
  AND version = ?
```

Nếu điều kiện ID hoặc tenant bị bỏ, toàn bộ tập bản ghi có thể bị đánh dấu xóa. Việc không dùng từ khóa `DELETE` không giảm nhu cầu bảo vệ.

Điều kiện `deleted_at IS NULL` giúp diễn đạt trạng thái được phép chuyển, nhưng không thay thế tenant và ID. Cũng cần quy tắc về việc gọi lặp lại trả thành công idempotent hay báo xung đột; không tự dùng một row count duy nhất để suy ra mọi tình huống.

## 14. Luồng dọn dữ liệu diện rộng nên là một use case riêng

Một tác vụ có chủ đích xóa dữ liệu cũ không nên được kích hoạt bằng cách truyền `id = null` cho mapper xóa một bản ghi.

Thiết kế riêng có thể yêu cầu:

- Quyền và nguồn gọi được xác định.
- Mốc thời gian bắt buộc, có giới hạn theo chính sách.
- Trạng thái bản ghi đủ điều kiện.
- Giới hạn số bản ghi mỗi đợt hoặc cơ chế chọn tập khóa cụ thể.
- Ranh giới transaction và khả năng chạy lại rõ ràng.
- Ghi nhận metadata kết quả không làm lộ dữ liệu nhạy cảm.

Đọc trước số lượng là thông tin hữu ích, nhưng không tự bảo đảm câu delete sau đó tác động đúng cùng tập bản ghi nếu dữ liệu thay đổi giữa hai câu lệnh. Khi cần chính xác, phải thiết kế việc chọn và xử lý đích dưới điều kiện transaction hoặc cơ chế đồng thời phù hợp.

Tên như `deleteExpiredSessionsBefore` hoặc `purgeArchivedOrders` rõ hơn `deleteByFilter` có toàn bộ điều kiện tùy chọn.

## 15. Vai trò của interceptor và công cụ chặn SQL rộng

Một plugin có thể phát hiện lệnh không có `WHERE` hoặc kiểm tra statement nhạy cảm. Đây là một lớp hỗ trợ, không phải bằng chứng đầy đủ về phạm vi.

Những câu sau đều có `WHERE` nhưng vẫn có thể quá rộng:

```sql
WHERE 1 = 1
```

```sql
WHERE tenant_id = ?
```

```sql
WHERE tenant_id = ? AND id = ? OR 1 = 1
```

Plugin không tự biết request muốn sửa một dòng hay cả tenant. Regex tìm chữ `WHERE` cũng không hiểu đầy đủ ngữ pháp, comment, CTE hoặc dialect.

Nếu dùng công cụ phân tích SQL, cần xác định phạm vi statement được kiểm tra, dialect hỗ trợ và hành vi khi không phân tích được. Đừng âm thầm cho qua lệnh nhạy cảm chỉ vì parser không hiểu cú pháp đó. Đồng thời vẫn giữ điều kiện bắt buộc trong mapper và kiểm thử các ca sử dụng.

## 16. Ma trận kiểm thử phòng vệ

Dùng dữ liệu giả có ít nhất hai tenant và các ID dễ phân biệt. Kiểm tra cả trạng thái database sau thao tác, không chỉ giá trị trả về.

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Thiếu ID với lệnh một bản ghi | Bị từ chối hoặc không có dòng bị tác động |
| Danh sách `null` hoặc rỗng | Service từ chối; gọi mapper trực tiếp không xóa dữ liệu |
| ID trùng lặp | Đúng chính sách từ chối hoặc chuẩn hóa |
| Danh sách vượt giới hạn | Không thực thi lệnh ghi |
| ID thuộc tenant khác | Không sửa hoặc xóa bản ghi ngoài tenant |
| Trộn ID đúng và sai phạm vi | Đúng hợp đồng rollback hoặc bỏ qua đã xác định |
| Patch rỗng | Không thay đổi cả dữ liệu lẫn version |
| Chỉ đổi một field | Các field khác giữ nguyên |
| Yêu cầu đặt null có chủ đích | Đúng validation và hợp đồng presence |
| Version không khớp | Không ghi đè dữ liệu mới hơn |
| Nhánh có `OR` | Tenant vẫn giới hạn toàn bộ tập đích |
| Exception sau lệnh ghi | Rollback thật sự diễn ra khi hợp đồng yêu cầu |
| Batch nếu có | Flush và kết quả từng lệnh được xử lý đúng |

Các kiểm thử rollback phải quan sát trạng thái từ ranh giới thích hợp sau khi transaction kết thúc. Đừng chỉ dựa vào object còn nằm trong bộ nhớ hoặc một session có cache.

## 17. Kiểm tra SQL được sinh cho các nhánh nguy hiểm

Ngoài kiểm thử database, có thể tạo `BoundSql` từ mapped statement với các tổ hợp tham số:

```text
tenant hợp lệ + ids có phần tử
 tenant hợp lệ + ids rỗng
 tenant hợp lệ + ids null
 patch có một field
 patch có hai field
 patch rỗng
 patch null
```

Mục tiêu là xác nhận:

- Điều kiện tenant và ID bắt buộc không biến mất.
- Nhánh rỗng tạo điều kiện không tác động hoặc bị từ chối theo thiết kế.
- Không có `IN ()` ngoài ý muốn.
- Mapping tham số vẫn tương ứng SQL.
- Không có dữ liệu request đi vào tên cột, `SET` hoặc `WHERE` bằng `${...}`.

Kiểm tra chuỗi SQL là lớp hỗ trợ. Nó không chứng minh logic quyền đúng hoặc database có cùng hành vi với suy luận của người đọc; các ca tích hợp vẫn là bằng chứng quan trọng.

## 18. Những cách sửa cần tránh

| Cách sửa | Vì sao chưa đủ |
|---|---|
| Thêm `WHERE 1 = 1` | Biểu thức vẫn đúng với toàn bộ bảng |
| Cho mọi điều kiện vào `<where>` | Điều kiện bắt buộc có thể cùng biến mất |
| Chỉ chuyển `${...}` thành `#{...}` | Ngăn thay cú pháp nhưng không tạo điều kiện phạm vi |
| Chỉ kiểm tra người gọi đã đăng nhập | Chưa xác nhận quyền với tenant và đối tượng đích |
| Đếm trước rồi xóa không ràng buộc lại | Dữ liệu có thể thay đổi giữa hai câu lệnh |
| Phát hiện quá nhiều dòng sau auto-commit | Không còn transaction để rollback thay đổi vừa commit |
| Chặn mọi SQL không có chữ `WHERE` bằng regex | Không hiểu ngữ nghĩa của điều kiện hoặc mọi dialect |
| Dùng một mapper cho cả một dòng và toàn hệ thống | Thiếu giá trị có thể bị hiểu nhầm thành quyền mở rộng |

## 19. Một bộ quy tắc thực hành

- Mỗi lệnh ghi có hợp đồng phạm vi cụ thể.
- Điều kiện tenant, ID, quyền sở hữu hoặc version bắt buộc được giữ cố định trong SQL phù hợp với use case.
- Đầu vào thiếu hoặc rỗng không được làm tập đích rộng hơn.
- Danh sách cột cập nhật được ứng dụng kiểm soát, không nhận đoạn SQL từ request.
- Service kiểm tra quyền, miền giá trị và kích thước thao tác trước mapper.
- Kiểm tra row count trong transaction khi hợp đồng cần, với hiểu biết về driver và chế độ thực thi.
- Các lệnh diện rộng được thiết kế riêng và xử lý theo phạm vi có chủ đích.
- Kiểm thử dữ liệu ngoài phạm vi phải chứng minh chúng không bị thay đổi.

SQL động hữu ích khi các lựa chọn thật sự là tùy chọn. Với điều kiện quyết định một lệnh được phép chạm vào dữ liệu nào, hãy làm nó rõ ràng, bắt buộc và có bằng chứng kiểm thử ở cả đường bình thường lẫn đường thiếu dữ liệu.