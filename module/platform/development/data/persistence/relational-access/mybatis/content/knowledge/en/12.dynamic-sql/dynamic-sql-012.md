# Phân biệt thiếu thuộc tính, null, chuỗi rỗng và giá trị số không

Một yêu cầu cập nhật có thể không gửi trường ghi chú, gửi ghi chú bằng NULL, gửi chuỗi rỗng hoặc gửi một nội dung mới. Với số tiền, giá trị `0` có thể là yêu cầu hợp lệ; với trạng thái, `false` có thể là chủ đích tắt chức năng. Nếu mọi trường hợp đều được kiểm tra bằng một mẫu điều kiện chung, mapper dễ bỏ qua dữ liệu người gọi muốn cập nhật.

Trong chương **SQL động** của MYBATIS, cần giữ rõ ý nghĩa của dữ liệu từ đầu vào Java đến OGNL và SQL. MyBatis cho phép chủ động viết câu lệnh, ánh xạ tham số qua JDBC và kết quả về đối tượng, nhưng không tự khôi phục thông tin “trường có được gửi hay không” nếu tầng chuyển đổi đầu vào đã làm mất nó.

Bài học dùng một cấu hình khách hàng với tên hiển thị, ghi chú, hạn mức và trạng thái nhận thông báo. Ví dụ SQL sử dụng PostgreSQL, nơi chuỗi rỗng được phân biệt với SQL NULL trong các cột văn bản của ví dụ.

## 1. Các trạng thái có thể nhìn giống nhau nhưng mang nghĩa khác

Xét các đầu vào minh họa:

```json
{}
```

```json
{"note": null}
```

```json
{"note": ""}
```

```json
{"note": "   "}
```

```json
{"creditLimit": 0, "notificationEnabled": false}
```

Một hợp đồng cập nhật từng phần có thể định nghĩa:

| Trạng thái | Ý nghĩa minh họa |
|---|---|
| Không gửi note | Giữ nguyên ghi chú đang lưu |
| Gửi note bằng NULL | Xóa ghi chú về SQL NULL |
| Gửi note bằng chuỗi rỗng | Lưu một chuỗi có độ dài 0 |
| Gửi note chỉ có khoảng trắng | Giữ hoặc chuẩn hóa theo quy tắc riêng |
| Gửi creditLimit bằng 0 | Đặt hạn mức thành 0 |
| Gửi notificationEnabled bằng false | Tắt nhận thông báo |

Đây là các quy tắc nghiệp vụ, không phải những ý nghĩa MyBatis tự áp đặt. Một ứng dụng có thể chọn chuẩn hóa chuỗi rỗng về NULL, nhưng cần làm có chủ đích và biết trạng thái nào bị gộp lại.

## 2. “Thiếu thuộc tính” có ít nhất ba nghĩa khác nhau

### 2.1. Request không có một trường

Đầu vào không gửi `note` là thông tin về sự hiện diện trong request. Để giữ sự khác biệt với `"note": null`, tầng chuyển request sang Java cần một cách biểu diễn presence.

Nếu cả hai đầu vào đều trở thành một bean có `note == null` và không còn thông tin bổ sung, mapper không thể biết đầu vào ban đầu là trường hợp nào.

### 2.2. JavaBean không có thuộc tính đang được tham chiếu

Lớp chỉ có `note`, nhưng XML viết:

```xml
<if test="patch.notes != null">
    ...
</if>
```

Đây có thể là lỗi tên thuộc tính, không phải yêu cầu bỏ qua ghi chú. Việc truy cập một thuộc tính không tồn tại trên bean có thể gây lỗi phản chiếu hoặc lỗi đánh giá biểu thức, tùy vị trí và ngữ cảnh.

Không dùng “thiếu thuộc tính trong request” để giải thích mọi lỗi không tìm thấy property của lớp Java.

### 2.3. Không có tên tham số trong ngữ cảnh mapper

Interface đặt:

```java
@Param("patch") SettingsPatch patch
```

nhưng XML dùng `data.note`. Tên `data` có thể không tồn tại trong map tham số mà MyBatis tạo. Đây là lỗi hợp đồng mapper và có thể dẫn tới lỗi binding tham số.

| Thiếu ở đâu? | Bản chất |
|---|---|
| Trường đầu vào không được gửi | Trạng thái nghiệp vụ cần giữ nếu có ý nghĩa |
| Thuộc tính không tồn tại trên bean | Lỗi mô hình hoặc sai tên trong mapping |
| Tên @Param không tồn tại | Lỗi tham chiếu tham số |

Ba trường hợp không nên được tự chuyển hết thành NULL rồi tiếp tục truy vấn.

## 3. Bean nullable và primitive giữ được những thông tin nào?

Một bean:

```java
private String note;
private Integer retryLimit;
private Boolean enabled;
```

có thể biểu diễn NULL cho từng trường. Nhưng riêng `note == null` chưa thể hiện được note vắng mặt hay đã được gửi NULL nếu tầng binding gộp cả hai trường hợp.

Với primitive:

```java
private int retryLimit;
private boolean enabled;
```

giá trị mặc định lần lượt là `0` và `false`. Nếu request không gửi trường mà bộ chuyển đổi vẫn tạo một bean với các giá trị mặc định đó, ứng dụng có thể không phân biệt được với yêu cầu chủ động gửi `0` hoặc `false`.

| Kiểu | Biểu diễn NULL được không? | Tự phân biệt vắng mặt với NULL tường minh không? |
|---|---|---|
| `int`, `boolean` | Không | Không |
| `Integer`, `Boolean` | Có | Không nếu chỉ giữ một giá trị nullable |
| Giá trị cộng cờ presence | Có thể | Có khi tầng đầu vào cập nhật cờ đúng |
| Map thông thường cộng containsKey | Có thể | Có khi map thực sự giữ các key đã gửi |

Chọn wrapper giúp phân biệt NULL với 0 hoặc false. Để phân biệt thêm sự hiện diện, cần thiết kế bổ sung.

## 4. OGNL không phải một phép kiểm tra “đã nhập” chung cho mọi kiểu

Trong MyBatis, `test` được đánh giá bằng OGNL rồi kết quả được chuyển thành quyết định có áp dụng đoạn SQL hay không.

Các điều kiện sau không có cùng ý nghĩa:

```xml
<if test="patch.creditLimit">
```

```xml
<if test="patch.creditLimit != null">
```

Điều kiện thứ nhất dùng giá trị số như điều kiện boolean; số không có thể không kích hoạt nhánh. Điều kiện thứ hai kiểm tra sự có mặt của giá trị và vẫn giữ `BigDecimal.ZERO`.

Tương tự:

```xml
<if test="patch.notificationEnabled">
```

chỉ phù hợp khi ý định là nhánh chạy lúc giá trị đúng. Nó không phù hợp khi ý định là “người gọi đã truyền Boolean, kể cả FALSE”.

Điều kiện tương ứng cho một Boolean tùy chọn thường là:

```xml
<if test="patch.notificationEnabled != null">
```

Với một chuỗi, không dựa vào `test="name"` để coi chuỗi rỗng là false. Một giá trị tham chiếu không NULL không được mặc định xử lý như quy tắc chuỗi không rỗng mà ứng dụng mong muốn.

## 5. Viết điều kiện theo đúng kiểu dữ liệu

| Dữ liệu và ý định | Điều kiện minh họa |
|---|---|
| Số tùy chọn, cho phép 0 | `amount != null` |
| Chỉ giá trị số dương là hợp lệ | Kiểm tra khác NULL và điều kiện số, kết hợp validation theo hợp đồng |
| Boolean tùy chọn, giữ cả true/false | `enabled != null` |
| Chỉ thực hiện nhánh khi Boolean đúng | `enabled != null and enabled` |
| Chuỗi được phép rỗng nhưng không NULL | `text != null` |
| Chuỗi không NULL và không rỗng | `text != null and text != ''` |
| List có phần tử | `ids != null and ids.size() > 0` |
| Trường patch đã được chỉ định, kể cả NULL | Cờ presence hoặc `containsKey` |

Trong thuộc tính XML, có thể biểu diễn ký hiệu so sánh bằng entity phù hợp, ví dụ `&gt;` cho `>` và `&lt;` cho `<`.

### Đừng so sánh số với chuỗi rỗng

Mẫu được sao chép nhầm:

```xml
<if test="patch.creditLimit != null and patch.creditLimit != ''">
    credit_limit = #{patch.creditLimit},
</if>
```

đang dùng một điều kiện chuỗi cho số. OGNL có cơ chế chuyển kiểu khi so sánh; việc so với chuỗi rỗng có thể khiến số 0 bị xử lý trái ý định do ép kiểu.

Hãy dùng:

```xml
<if test="patch.creditLimit != null">
    credit_limit = #{patch.creditLimit},
</if>
```

Nếu số âm bị cấm, điều đó thuộc miền giá trị và cần được kiểm tra riêng. Không dùng chuỗi rỗng làm một cách vòng vo để kiểm tra số hợp lệ.

## 6. Chuỗi rỗng và chuỗi trắng phải có chính sách riêng

```java
String empty = "";
String spaces = "   ";
String content = "Ghi chú";
```

`text != ''` loại chuỗi rỗng nhưng không tự loại chuỗi chỉ gồm khoảng trắng. Một quy tắc chuẩn hóa đơn giản có thể là:

```java
private static String normalizeOptionalText(String value) {
    if (value == null) {
        return null;
    }
    String normalized = value.trim();
    return normalized.isEmpty() ? null : normalized;
}
```

Hàm này có chủ đích gộp NULL, chuỗi rỗng và những chuỗi trắng được `trim()` xử lý về NULL. Nếu ứng dụng cần giữ sự khác biệt để cập nhật hoặc hiển thị, không áp dụng hàm đó cho trường này một cách tự động.

Một mã hoặc một nội dung có khoảng trắng mang ý nghĩa cũng không nên bị chuẩn hóa tùy tiện. Chính sách chuỗi phải dựa trên ý nghĩa của trường, không chỉ tiện cho một điều kiện XML.

Ví dụ tiếp theo giữ nguyên các trạng thái của note. Với tên hiển thị, hợp đồng lại cấm tên mới rỗng hoặc chỉ có khoảng trắng thông thường.

## 7. Schema thực hành

```sql
CREATE TABLE customer_settings (
    settings_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    note VARCHAR(300),
    credit_limit NUMERIC(15, 2) NOT NULL DEFAULT 0,
    notification_enabled BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO customer_settings (
    settings_id, tenant_id, display_name, note,
    credit_limit, notification_enabled
)
VALUES (
    101, 1, 'Nguyễn An', 'Ghi chú ban đầu',
    100000.00, TRUE
);
```

Các trạng thái được chấp nhận:

- Note có thể là NULL, chuỗi rỗng hoặc chuỗi có nội dung.
- Credit limit không NULL và có thể bằng 0.
- Notification enabled không NULL nhưng có thể bằng FALSE.
- Tên hiển thị không được đặt NULL; dịch vụ còn kiểm tra quy tắc không rỗng của tên mới.

Default của bảng không thay thế mọi đầu vào NULL. Bỏ cột trong INSERT và truyền NULL tường minh là hai hành vi khác nhau; một NULL truyền vào cột NOT NULL còn có thể gây lỗi.

## 8. DTO cập nhật giữ presence của note

```java
package example.settings;

import java.math.BigDecimal;

public class SettingsPatch {
    private String name;
    private String note;
    private boolean noteSpecified;
    private BigDecimal creditLimit;
    private Boolean notificationEnabled;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
        this.noteSpecified = true;
    }

    public boolean isNoteSpecified() {
        return noteSpecified;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }

    public Boolean getNotificationEnabled() {
        return notificationEnabled;
    }

    public void setNotificationEnabled(Boolean notificationEnabled) {
        this.notificationEnabled = notificationEnabled;
    }
}
```

Setter note vừa gán giá trị vừa ghi nhận ý định:

```java
SettingsPatch absent = new SettingsPatch();
// absent.isNoteSpecified() == false

SettingsPatch clear = new SettingsPatch();
clear.setNote(null);
// clear.isNoteSpecified() == true, clear.getNote() == null

SettingsPatch empty = new SettingsPatch();
empty.setNote("");
// empty.isNoteSpecified() == true, empty.getNote().length() == 0
```

Khi chuyển dữ liệu request sang DTO, chỉ gọi `setNote` nếu trường note thực sự được chỉ định theo hợp đồng. Hành vi của thư viện binding đang dùng cần giữ được quy tắc này; MyBatis không tự thực hiện bước chuyển request đó.

Ví dụ chỉ cần presence riêng cho note vì đó là trường cho phép xóa về NULL. Với các trường không nullable, chính sách là NULL không có giá trị cập nhật; nếu API muốn từ chối NULL tường minh của những trường này, tầng đầu vào cũng phải giữ presence để phát hiện và báo lỗi.

## 9. Đối tượng kết quả và mapper

### 9.1. SettingsView

```java
package example.settings;

import java.math.BigDecimal;

public class SettingsView {
    private Long id;
    private String name;
    private String note;
    private BigDecimal creditLimit;
    private Boolean notificationEnabled;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }

    public Boolean getNotificationEnabled() {
        return notificationEnabled;
    }

    public void setNotificationEnabled(Boolean notificationEnabled) {
        this.notificationEnabled = notificationEnabled;
    }
}
```

### 9.2. Interface

```java
package example.settings;

import java.util.Map;
import org.apache.ibatis.annotations.Param;

public interface SettingsMapper {
    int patch(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("patch") SettingsPatch patch
    );

    SettingsView findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    int patchFromMap(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("patch") Map<String, Object> patch
    );
}
```

Phương thức map được minh họa riêng phía dưới. Những tên `tenantId`, `id`, `patch` là hợp đồng với XML; đổi tên cần cập nhật các biểu thức tương ứng.

## 10. SQL động giữ đúng NULL, chuỗi rỗng, 0 và false

```xml
<mapper namespace="example.settings.SettingsMapper">
    <resultMap id="settingsViewMap"
               type="example.settings.SettingsView"
               autoMapping="false">
        <id property="id" column="settings_id"/>
        <result property="name" column="display_name"/>
        <result property="note" column="note"/>
        <result property="creditLimit" column="credit_limit"/>
        <result property="notificationEnabled" column="notification_enabled"/>
    </resultMap>

    <update id="patch">
        UPDATE customer_settings
        <set>
            <if test="patch.name != null">
                display_name = #{patch.name},
            </if>
            <if test="patch.noteSpecified">
                note = #{patch.note,jdbcType=VARCHAR},
            </if>
            <if test="patch.creditLimit != null">
                credit_limit = #{patch.creditLimit,jdbcType=NUMERIC},
            </if>
            <if test="patch.notificationEnabled != null">
                notification_enabled = #{patch.notificationEnabled,jdbcType=BOOLEAN},
            </if>
        </set>
        WHERE tenant_id = #{tenantId}
          AND settings_id = #{id}
    </update>

    <select id="findById" resultMap="settingsViewMap">
        SELECT
            settings_id,
            display_name,
            note,
            credit_limit,
            notification_enabled
        FROM customer_settings
        WHERE tenant_id = #{tenantId}
          AND settings_id = #{id}
    </select>
</mapper>
```

Từng điều kiện có nhiệm vụ riêng:

| Điều kiện | Dữ liệu vẫn được bảo toàn |
|---|---|
| `patch.name != null` | Chỉ đổi tên khi có một giá trị mới theo hợp đồng DTO |
| `patch.noteSpecified` | Giữ cả note NULL lẫn chuỗi rỗng khi chúng được chỉ định |
| `patch.creditLimit != null` | Giữ hạn mức bằng 0 |
| `patch.notificationEnabled != null` | Giữ trạng thái FALSE |

`jdbcType=VARCHAR` ở tham số note làm rõ binding khi giá trị Java NULL. Khai báo đó không tự tạo cờ presence, cũng không biến NULL thành chuỗi rỗng.

`set` xử lý danh sách phép gán và dấu phẩy cuối. Nó không tự giải quyết yêu cầu patch không có phép gán nào; dịch vụ vẫn phải xử lý trường hợp đó trước mapper.

## 11. Validation không được bỏ qua giá trị hợp lệ

Một bước kiểm tra minh họa:

```java
private static void validatePatch(SettingsPatch patch) {
    if (patch == null) {
        throw new IllegalArgumentException("Thiếu dữ liệu cập nhật");
    }

    if (patch.getName() != null && patch.getName().trim().isEmpty()) {
        throw new IllegalArgumentException("Tên mới không được rỗng");
    }

    if (patch.getCreditLimit() != null
            && patch.getCreditLimit().signum() < 0) {
        throw new IllegalArgumentException("Hạn mức không được âm");
    }

    boolean hasAssignment = patch.getName() != null
        || patch.isNoteSpecified()
        || patch.getCreditLimit() != null
        || patch.getNotificationEnabled() != null;

    if (!hasAssignment) {
        throw new IllegalArgumentException("Không có trường cần cập nhật");
    }
}
```

Hạn mức 0 được chấp nhận vì kiểm tra miền giá trị là không âm. Boolean FALSE vẫn được tính là một phép gán vì kiểm tra khác NULL.

Một note được chỉ định NULL cũng là một phép gán, vì đây là yêu cầu xóa ghi chú theo hợp đồng. Không dùng “mọi giá trị đều NULL” để kết luận patch rỗng khi DTO có các cờ presence.

Các quy tắc khác như độ dài chuỗi, precision/scale hoặc phạm vi truy cập vẫn phải phù hợp hệ thống. Không đưa tất cả validation vào điều kiện XML rồi âm thầm bỏ qua dữ liệu sai như thể caller chưa gửi nó.

## 12. Gọi cập nhật với 0, false và NULL tường minh

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình, đăng ký mapper và helper validation nằm trong lớp gọi phù hợp:

```java
SettingsPatch patch = new SettingsPatch();
patch.setNote(null);
patch.setCreditLimit(java.math.BigDecimal.ZERO);
patch.setNotificationEnabled(false);
validatePatch(patch);

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    SettingsMapper mapper = session.getMapper(SettingsMapper.class);
    int affectedRows = mapper.patch(1L, 101L, patch);

    if (affectedRows != 1) {
        throw new IllegalStateException("Không cập nhật đúng một cấu hình");
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    SettingsMapper mapper = session.getMapper(SettingsMapper.class);
    SettingsView stored = mapper.findById(1L, 101L);

    if (stored == null) {
        throw new IllegalStateException("Không tìm thấy cấu hình đã cập nhật");
    }

    System.out.println(stored.getNote() == null);
    System.out.println(stored.getCreditLimit().signum() == 0);
    System.out.println(Boolean.FALSE.equals(stored.getNotificationEnabled()));
}
```

SQL có ba phép gán theo ý định:

```sql
UPDATE customer_settings
SET note = ?,
    credit_limit = ?,
    notification_enabled = ?
WHERE tenant_id = ? AND settings_id = ?;
```

Tên không được sửa vì không có giá trị mới. Note được đặt SQL NULL, hạn mức thành 0 và nhận thông báo thành FALSE.

Nếu dùng MyBatis-Spring trong Spring Boot, dịch vụ có thể quản lý giao dịch thay cho SqlSession thủ công. Dù dùng cách nào, mô hình presence và điều kiện theo kiểu vẫn cần giống nhau để giữ đúng yêu cầu cập nhật.

## 13. Với Map, get và containsKey trả lời hai câu hỏi khác nhau

Một map Java thông thường:

```java
java.util.Map<String, Object> absent = new java.util.HashMap<>();

java.util.Map<String, Object> explicitNull = new java.util.HashMap<>();
explicitNull.put("note", null);
```

Kết quả:

| Phép kiểm tra | absent | explicitNull |
|---|---|---|
| `get("note")` | NULL | NULL |
| `containsKey("note")` | false | true |

Vì vậy:

```xml
<if test="patch.note != null">
```

không giữ được thao tác đặt note thành NULL. Còn:

```xml
<if test="patch.containsKey('note')">
```

kiểm tra key đã được chỉ định, không chỉ giá trị của key.

Đây là ví dụ với map con thông thường được truyền qua `@Param("patch")`. Map tham số đặc biệt do MyBatis tạo cho các tên mapper có thể có cách báo lỗi khi truy cập tên không tồn tại; không khái quát rằng mọi map trong mọi ngữ cảnh đều âm thầm trả NULL cho tên sai.

## 14. Phương án mapper cập nhật từ Map

Thêm statement này vào namespace của `SettingsMapper` nếu thực hành phương án map:

```xml
<update id="patchFromMap">
    UPDATE customer_settings
    <set>
        <if test="patch.containsKey('note')">
            note = #{patch.note,jdbcType=VARCHAR},
        </if>
        <if test="patch.containsKey('creditLimit')">
            credit_limit = #{patch.creditLimit,javaType=java.math.BigDecimal,jdbcType=NUMERIC},
        </if>
        <if test="patch.containsKey('notificationEnabled')">
            notification_enabled = #{patch.notificationEnabled,javaType=java.lang.Boolean,jdbcType=BOOLEAN},
        </if>
    </set>
    WHERE tenant_id = #{tenantId}
      AND settings_id = #{id}
</update>
```

Đây là một hợp đồng map chỉ cho phép ba key đã liệt kê. Trước mapper, dịch vụ cần:

- Yêu cầu map không NULL và có ít nhất một key được phép.
- Từ chối tên key ngoài hợp đồng hoặc xử lý chúng theo chính sách rõ ràng.
- Bảo đảm creditLimit, notificationEnabled có kiểu phù hợp và không NULL nếu được gửi.
- Cho phép note NULL theo quy tắc đã chọn.

`Map<String, Object>` không tự kiểm tra rằng một giá trị tiền là `BigDecimal`. Một chuỗi rỗng gửi vào trường tiền phải được phát hiện ở bước chuyển kiểu hoặc validation, không được mặc định xử lý như “không gửi”.

Khai báo javaType không biến mọi dữ liệu thô trong map thành giá trị nghiệp vụ hợp lệ. DTO có kiểu thường giúp hợp đồng rõ hơn; Map có ích khi presence qua key là một lựa chọn có chủ đích và việc kiểm tra đầu vào được giữ đầy đủ.

## 15. SQL NULL trong điều kiện tìm kiếm khác NULL trong phép gán

Phép gán:

```sql
SET note = NULL
```

đặt cột về trạng thái NULL.

Điều kiện:

```sql
WHERE note = NULL
```

không phải cách tìm các hàng có note NULL. SQL cần:

```sql
WHERE note IS NULL
```

Do đó, một bộ lọc muốn phân biệt “không lọc note” và “lọc note NULL” cũng cần presence hoặc một chế độ rõ ràng. Ví dụ với một mô hình filter có `noteRequested` và `note`:

```xml
<if test="filter.noteRequested">
    <choose>
        <when test="filter.note == null">
            AND note IS NULL
        </when>
        <otherwise>
            AND note = #{filter.note,jdbcType=VARCHAR}
        </otherwise>
    </choose>
</if>
```

Đây là một đoạn điều kiện cho filter riêng, không phải thay trực tiếp vào statement patch. Với note bằng chuỗi rỗng, nhánh so sánh giá trị tìm `note = ''` theo ngữ nghĩa PostgreSQL của ví dụ.

Một cờ presence giống nhau về hình thức vẫn có thể phục vụ hai thao tác khác: cập nhật giá trị hoặc yêu cầu một bộ lọc. Cần đặt tên và hợp đồng theo hành vi đang thực hiện.

## 16. Những cách gộp trạng thái không giải quyết được patch nhiều nghĩa

### COALESCE giữ giá trị cũ khi tham số NULL

```sql
SET note = COALESCE(?, note)
```

có thể phù hợp một quy tắc “NULL nghĩa là không sửa”, nhưng không thể đồng thời dùng cùng tham số đó để biểu đạt “xóa note về NULL”. Hai ý định đã bị gộp.

### Đổi NULL thành chuỗi rỗng

Việc đó làm mất sự khác nhau giữa không có giá trị và chuỗi có độ dài 0. Nếu hợp đồng cần khác nhau, đây là thay đổi dữ liệu chứ không phải một cách sửa binding.

### Dùng 0 hoặc false làm giá trị đặc biệt

Nếu hạn mức 0 và trạng thái FALSE đều hợp lệ, không dùng chúng như tín hiệu “không cập nhật”. Một sentinel chỉ có nghĩa khi miền dữ liệu và hợp đồng xác định rõ; wrapper/presence thường diễn đạt trực tiếp hơn.

### Cấu hình gán NULL ở chiều đọc

Các thiết lập như `callSettersOnNulls` tác động cách điền kết quả vào đối tượng hoặc map. Chúng không khôi phục trường request đã bị bỏ mất và không tự sửa điều kiện OGNL ở chiều ghi.

Tương tự, một thuộc tính kết quả là NULL có thể do SQL trả NULL, do không chọn cột hoặc do mapping không khớp. Không dùng trạng thái của một bean kết quả để suy ra chắc chắn presence ban đầu của request.

## 17. Ma trận hành vi cho ví dụ

| Yêu cầu | Trạng thái Java cần giữ | SQL hoặc validation mong muốn |
|---|---|---|
| Không gửi note | noteSpecified false | Không có phép gán note |
| Gửi note NULL | noteSpecified true, note NULL | `note = ?` với giá trị NULL |
| Gửi note rỗng | noteSpecified true, note `""` | Lưu chuỗi rỗng theo hợp đồng |
| Gửi note trắng | noteSpecified true, giữ chuỗi | Giữ hoặc chuẩn hóa theo chính sách đã công bố |
| Gửi tên rỗng | name khác NULL nhưng không hợp lệ | Dịch vụ từ chối |
| Gửi hạn mức 0 | BigDecimal bằng 0, khác NULL | Có phép gán hạn mức |
| Gửi nhận thông báo false | Boolean.FALSE, khác NULL | Có phép gán trạng thái |
| Không có trường cập nhật | Không có assignment theo presence | Dịch vụ xử lý trước khi tạo UPDATE rỗng |
| XML viết sai tên notes | Không có thuộc tính hợp lệ đó | Sửa hợp đồng mapper, không xem như request thiếu note |
| Map có note nhưng giá trị NULL | containsKey true | Giữ ý định xóa note |

Khi đối chiếu, cần nhìn cả nội dung SQL lẫn giá trị bind. Một câu UPDATE hợp lệ nhưng bỏ mất phép gán 0 hoặc FALSE vẫn sai yêu cầu.

## 18. Bài tập thực hành

Với schema và mapper của bài, thực hiện từng yêu cầu riêng từ trạng thái dữ liệu phù hợp:

1. Không chỉ định note, rồi chỉ định note NULL; đối chiếu số phép gán trong SQL và trạng thái sau khi đọc lại.
2. Gán note chuỗi rỗng và so sánh điều kiện `note = ''` với `note IS NULL`.
3. Gán hạn mức 0 và nhận thông báo FALSE; xác định vì sao kiểm tra khác NULL giữ được hai giá trị này.
4. Phân tích lỗi khi dùng giá trị số trực tiếp trong test hoặc so số với chuỗi rỗng.
5. Tạo hai map cùng trả NULL từ get nhưng có containsKey khác nhau; mô tả SQL tương ứng của phương án map.
6. Thiết kế bước chuyển request sang DTO sao cho không gọi setter note khi trường vắng mặt, nhưng có gọi khi NULL được gửi tường minh.
7. Phân tích một tên @Param sai và một thuộc tính bean không tồn tại, phân biệt chúng với đầu vào không gửi trường.
8. Xác định chính sách cho chuỗi trắng và NULL tường minh ở các trường NOT NULL trước khi viết thêm điều kiện mapper.

Một SQL động đúng cần giữ được cả sự hiện diện, kiểu và ý nghĩa của giá trị. Khi các trạng thái được biểu diễn rõ trong Java, điều kiện OGNL có thể chọn đoạn SQL phù hợp mà không vô tình biến NULL, chuỗi rỗng, số 0 và FALSE thành cùng một yêu cầu.