# Tạo danh sách trường cập nhật bằng set

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về Java. Khi một thao tác chỉ cập nhật những trường được cung cấp, danh sách phép gán trong câu `UPDATE` sẽ thay đổi theo đầu vào. Phần tử `<set>` giúp ghép danh sách đó, thêm từ khóa `SET` và xử lý dấu phẩy cuối phù hợp.

Bài học thuộc chương **SQL động**, tập trung vào cách kết hợp `<set>` với `<if>`, kiểm soát lệnh không có trường cập nhật và phân biệt bỏ qua một trường với chủ động ghi `NULL`. Những nguyên tắc này hỗ trợ việc thiết kế Mapper, giao dịch, kiểm thử và batch trong ứng dụng Java hoặc Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Dùng `<set>` để tạo danh sách phép gán có số lượng thay đổi.
- Giải thích cơ chế thêm `SET` và bỏ dấu phẩy cuối.
- Giữ điều kiện `WHERE` bắt buộc độc lập với các trường cập nhật.
- Chặn đầu vào không có thay đổi thay vì dựa vào `<set>` để tạo SQL hợp lệ.
- Xử lý đúng giá trị `false`, `0` và yêu cầu ghi SQL `NULL`.
- Kiểm chứng rằng thao tác chỉ sửa những trường thuộc hợp đồng.

## 2. Vấn đề của danh sách cập nhật động

Một câu cập nhật cố định:

```sql
UPDATE user_account
SET email = ?,
    display_name = ?,
    enabled = ?
WHERE id = ?;
```

Khi cho phép chỉ đổi tên hoặc chỉ đổi cờ `enabled`, không phải mọi phép gán đều cần xuất hiện.

Tự ghép bằng các `<if>` mà chưa xử lý dấu phẩy dễ tạo:

```sql
UPDATE user_account
SET display_name = ?,
WHERE id = ?;
```

hoặc làm mất dấu phẩy giữa hai phép gán. Điều này thường xuất hiện ở một số tổ hợp đầu vào, trong khi những tổ hợp khác vẫn chạy được.

`<set>` hỗ trợ giữ cấu trúc của danh sách phép gán:

```xml
<set>
    <if test="email != null">
        email = #{email},
    </if>
    <if test="displayName != null">
        display_name = #{displayName},
    </if>
</set>
```

Mỗi nhánh có thể viết một dấu phẩy cuối. Sau khi các nhánh được lựa chọn, `<set>` thêm tiền tố và loại dấu phẩy cuối theo cơ chế của nó.

## 3. set xử lý văn bản SQL, không tự tìm thuộc tính thay đổi

Luồng khái quát:

```text
Đối tượng đầu vào
    → các test của if được đánh giá
    → những phép gán được chọn
    → set ghép thành mệnh đề SET
    → placeholder được liên kết qua JDBC
    → cơ sở dữ liệu thực hiện UPDATE
```

`<set>` không:

- So sánh đối tượng Java với dữ liệu hiện có để tự biết trường nào thay đổi.
- Tự duyệt mọi field của JavaBean để tạo tên cột.
- Tự thêm `WHERE` hoặc giới hạn số dòng cập nhật.
- Tự xác nhận giá trị hợp lệ theo nghiệp vụ.
- Tự quyết định `null` nghĩa là bỏ qua hay ghi `NULL`.

Người viết Mapper vẫn chọn từng phép gán và điều kiện xuất hiện của nó.

## 4. Ví dụ hoàn chỉnh: cập nhật một phần hồ sơ tài khoản

### 4.1. Schema và hợp đồng

```sql
CREATE TABLE user_account (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    enabled BOOLEAN NOT NULL,
    biography VARCHAR(1000),
    version INTEGER NOT NULL DEFAULT 0
);
```

Cú pháp cột boolean có thể cần điều chỉnh theo hệ quản trị. Các nguyên tắc ghép SQL và mô hình đầu vào Java không phụ thuộc riêng cách biểu diễn cờ ở schema.

Thao tác chính trong ví dụ có hợp đồng:

```text
Định vị tài khoản bằng tenantId và accountId bắt buộc.
Chỉ được đổi email, displayName và enabled.
Một trường đầu vào null nghĩa là không cập nhật trường đó.
Phải có ít nhất một trường được cung cấp.
Email và tên khi được cung cấp phải hợp lệ theo quy tắc ứng dụng.
```

`biography`, `version` nằm trong schema để dùng ở các phần mở rộng sau. Chúng không tự được cập nhật bởi thao tác sửa hồ sơ chỉ vì bảng có những cột đó.

### 4.2. JavaBean đầu vào

```java
package com.example.account;

public class AccountProfilePatch {
    private String email;
    private String displayName;
    private Boolean enabled;

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }

    public boolean hasChanges() {
        return email != null
            || displayName != null
            || enabled != null;
    }
}
```

`Boolean` biểu diễn ba trạng thái: chưa cung cấp, `true`, `false`. Với `boolean`, giá trị mặc định `false` không phân biệt được hai trạng thái “không gửi trường” và “chủ động tắt”.

`hasChanges()` kiểm tra có trường được cung cấp theo hợp đồng này. Nó không chứng minh giá trị mới khác dữ liệu trong cơ sở dữ liệu.

### 4.3. Mapper interface

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    int updateProfile(
        @Param("tenantId") Long tenantId,
        @Param("accountId") Long accountId,
        @Param("patch") AccountProfilePatch patch
    );
}
```

Tên `patch` do `@Param` công bố, vì vậy XML dùng `patch.email`, `patch.displayName`, `patch.enabled`.

### 4.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountMapper">

    <update id="updateProfile">
        UPDATE user_account
        <set>
            <if test="patch.email != null">
                email = #{patch.email},
            </if>
            <if test="patch.displayName != null">
                display_name = #{patch.displayName},
            </if>
            <if test="patch.enabled != null">
                enabled = #{patch.enabled},
            </if>
        </set>
        WHERE tenant_id = #{tenantId}
          AND id = #{accountId}
    </update>

</mapper>
```

Các điều kiện `WHERE` không nằm trong `<set>` và không bị bọc trong các nhánh tùy chọn. Lớp gọi phải chuẩn bị `patch` không null trước khi truy cập các thuộc tính của nó theo hợp đồng Mapper này.

Danh sách tên cột được viết cố định trong XML. Chỉ giá trị được truyền qua `#{...}`; người dùng không trực tiếp quyết định một chuỗi tên cột SQL tùy ý.

## 5. Kiểm tra đầu vào trước khi gọi Mapper

Một lớp dịch vụ cần bảo vệ hợp đồng mà XML đang dựa vào:

```java
package com.example.account;

public class AccountService {
    private final AccountMapper mapper;

    public AccountService(AccountMapper mapper) {
        this.mapper = mapper;
    }

    public int updateProfile(
        Long tenantId,
        Long accountId,
        AccountProfilePatch patch
    ) {
        if (tenantId == null || accountId == null) {
            throw new IllegalArgumentException("Thiếu định danh tài khoản");
        }

        if (patch == null || !patch.hasChanges()) {
            throw new IllegalArgumentException("Không có trường cập nhật");
        }

        if (patch.getEmail() != null
                && patch.getEmail().isBlank()) {
            throw new IllegalArgumentException("Email không được rỗng");
        }

        if (patch.getDisplayName() != null
                && patch.getDisplayName().isBlank()) {
            throw new IllegalArgumentException("Tên không được rỗng");
        }

        return mapper.updateProfile(tenantId, accountId, patch);
    }
}
```

Ví dụ dùng `String.isBlank()` và giả định phiên bản Java hỗ trợ phương thức này. Kiểm tra rỗng chưa phải toàn bộ validation của email hoặc tên: độ dài, định dạng, quy tắc chuẩn hóa và quyền sửa tài khoản cần được áp dụng theo ứng dụng thực tế.

`tenantId` cần đến từ ngữ cảnh xác thực/phân quyền thích hợp. Việc có một tham số tên `tenantId` trong Mapper không tự kiểm tra người gọi được phép chọn tenant đó.

Nếu phía gọi có nhiều đường đi tới Mapper, cần duy trì hợp đồng validation ở nơi mọi đường đi được kiểm soát. Không chỉ thêm kiểm tra trong một controller rồi giả định tất cả tác vụ nền hoặc lời gọi khác đều đã được bảo vệ.

## 6. SQL được tạo cho từng tổ hợp

### 6.1. Chỉ đổi tên

```java
AccountProfilePatch patch = new AccountProfilePatch();
patch.setDisplayName("Nguyễn Minh");
service.updateProfile(7L, 10L, patch);
```

SQL khái niệm:

```sql
UPDATE user_account
SET display_name = ?
WHERE tenant_id = ?
  AND id = ?;
```

### 6.2. Đổi email và tắt tài khoản

```java
AccountProfilePatch patch = new AccountProfilePatch();
patch.setEmail("minh.nguyen@example.test");
patch.setEnabled(Boolean.FALSE);
service.updateProfile(7L, 10L, patch);
```

SQL khái niệm:

```sql
UPDATE user_account
SET email = ?,
    enabled = ?
WHERE tenant_id = ?
  AND id = ?;
```

Nhánh `display_name` không xuất hiện. Dấu phẩy sau phép gán cuối trong XML không còn nằm trước `WHERE` ở SQL cuối cùng.

`false` vẫn là giá trị được cập nhật vì test là `patch.enabled != null`, không phải test theo tính đúng/sai của cờ.

### 6.3. Tất cả trường được cung cấp

Khi cả ba trường khác null, mọi `<if>` đều có thể tham gia. Đây là các nhánh độc lập, không phải một chuỗi chỉ chọn một nhánh.

SQL có ba phép gán, theo thứ tự được khai báo trong Mapper. Thứ tự này phục vụ khả năng đọc; mỗi cặp cột–placeholder xác định quan hệ cần cập nhật.

## 7. Không có trường cập nhật: set không tạo phép gán thay thế

Nếu mọi nhánh đều bị bỏ, nội dung của `<set>` rỗng. Nó không tự phát minh một phép gán hợp lệ.

Có thể thu được cấu trúc không hợp lệ như:

```sql
UPDATE user_account
WHERE tenant_id = ?
  AND id = ?;
```

Thêm guard `patch != null` cho mọi test chỉ tránh một lỗi truy cập thuộc tính; nếu tất cả test đều false, vấn đề danh sách gán rỗng vẫn còn.

Cần chọn chính sách cho yêu cầu không có thay đổi:

| Chính sách | Cách thực hiện |
| --- | --- |
| Từ chối yêu cầu | Validation trước Mapper, như ví dụ chính |
| Xem là không làm gì | Lớp dịch vụ không gọi Mapper và công bố rõ ý nghĩa kết quả |
| Luôn có một thao tác ghi cố định | Chỉ dùng khi nghiệp vụ thật sự yêu cầu cập nhật một cột cố định |

Không thêm tùy tiện `id = id` chỉ để tránh lỗi cú pháp. Một UPDATE không đổi giá trị vẫn có thể tác động đến khóa, trigger, audit, số dòng báo về hoặc tài nguyên xử lý theo cơ sở dữ liệu và cấu hình.

Nếu có `updated_at = CURRENT_TIMESTAMP` luôn xuất hiện, câu SQL có thể hợp lệ ngay cả khi mọi trường tùy chọn bị bỏ. Điều đó có nghĩa yêu cầu rỗng vẫn ghi thời gian cập nhật. Hãy chọn và kiểm tra hành vi này có chủ đích, không coi nó là một bản vá kỹ thuật không có tác động nghiệp vụ.

## 8. Bỏ qua trường khác với ghi NULL

Với mô hình chính:

```xml
<if test="patch.displayName != null">
    display_name = #{patch.displayName},
</if>
```

`displayName = null` nghĩa là không tạo phép gán. Nó không tạo `display_name = NULL`.

Đây là hợp đồng phù hợp cho các trường bắt buộc trong ví dụ, nhưng chưa đủ nếu một cột nullable như `biography` cần hỗ trợ:

```text
Không đề cập biography → giữ nguyên.
Cung cấp một chuỗi     → thay nội dung.
Chủ động cung cấp null → xóa nội dung về SQL NULL.
```

Một giá trị `String` có thể null chỉ có hai trạng thái, nên cần thêm thông tin về sự hiện diện.

### 8.1. Mô hình đầu vào có cờ hiện diện

```java
package com.example.account;

public class AccountBiographyPatch {
    private boolean biographyPresent;
    private String biography;

    public boolean isBiographyPresent() {
        return biographyPresent;
    }

    public void setBiographyPresent(boolean biographyPresent) {
        this.biographyPresent = biographyPresent;
    }

    public String getBiography() {
        return biography;
    }

    public void setBiography(String biography) {
        this.biography = biography;
    }
}
```

Lớp tiếp nhận dữ liệu cần đặt đúng cờ theo hợp đồng đầu vào. Một cơ chế deserialize không giữ phân biệt trường vắng mặt và trường null sẽ không tự tạo đầy đủ ba trạng thái chỉ nhờ lớp này tồn tại.

Ví dụ tạo yêu cầu xóa:

```java
AccountBiographyPatch patch = new AccountBiographyPatch();
patch.setBiographyPresent(true);
patch.setBiography(null);
```

### 8.2. Tạo phép gán khi trường hiện diện

Mapper bổ sung:

```java
int updateBiography(
    @Param("tenantId") Long tenantId,
    @Param("accountId") Long accountId,
    @Param("patch") AccountBiographyPatch patch
);
```

Statement bổ sung:

```xml
<update id="updateBiography">
    UPDATE user_account
    <set>
        <if test="patch.biographyPresent">
            biography = #{patch.biography,jdbcType=VARCHAR},
        </if>
    </set>
    WHERE tenant_id = #{tenantId}
      AND id = #{accountId}
</update>
```

Ví dụ chủ động ghi giá trị null và chỉ rõ kiểu JDBC của cột nullable. Cách xử lý null/TypeHandler cần phù hợp với driver và schema đang dùng.

Trước khi gọi, vẫn phải kiểm tra `patch != null`, định danh hợp lệ và `biographyPresent = true`; nếu không có phép gán thì không gọi statement. Cờ hiện diện giải quyết ý nghĩa null, không loại bỏ yêu cầu xử lý danh sách rỗng.

Nếu ghép nhiều trường kiểu này vào một patch, hàm `hasChanges()` nên xét cờ hiện diện theo đúng từng trường, không chỉ kiểm tra giá trị khác null.

## 9. false, 0 và chuỗi rỗng cần quy tắc riêng

### 9.1. Boolean false

Sai với hợp đồng cập nhật cả hai giá trị:

```xml
<if test="patch.enabled">
    enabled = #{patch.enabled},
</if>
```

Cách này không đưa phép gán vào SQL khi cờ là `false`. Test `!= null` phù hợp hơn khi null biểu diễn trạng thái không cung cấp.

### 9.2. Giá trị số 0

Nếu cập nhật số lượng tồn bằng `Integer stockQuantity`, test sự hiện diện có thể là:

```xml
<if test="patch.stockQuantity != null">
    stock_quantity = #{patch.stockQuantity},
</if>
```

Đây là ví dụ mở rộng, yêu cầu JavaBean và schema có thuộc tính/cột tương ứng. Giá trị `0` phải được giữ nếu nó biểu diễn hết hàng. Không dùng chính giá trị số như một cờ hiện diện.

### 9.3. Chuỗi rỗng

Chuỗi rỗng có thể bị từ chối, được chuẩn hóa hoặc mang ý nghĩa riêng. Không tự dùng:

```xml
<if test="patch.email != null and patch.email != ''">
```

để âm thầm bỏ yêu cầu đổi email rỗng nếu API đáng lẽ phải báo dữ liệu không hợp lệ.

Đặc biệt, validation `hasChanges()` ở Java và test trong XML phải thống nhất. Nếu Java coi chuỗi rỗng là một trường được cung cấp nhưng XML bỏ nó, yêu cầu tưởng có thay đổi vẫn có thể tạo danh sách `SET` rỗng.

## 10. set tương đương một trường hợp dùng trim

Có thể diễn đạt cơ chế ghép tương tự bằng:

```xml
<trim prefix="SET" suffixOverrides=",">
    <if test="patch.email != null">
        email = #{patch.email},
    </if>
    <if test="patch.displayName != null">
        display_name = #{patch.displayName},
    </if>
</trim>
```

Với danh sách cập nhật thông thường, `<set>` thể hiện mục đích rõ hơn. `trim` phù hợp khi cần một quy tắc ghép khác hoặc muốn hiểu cơ chế tiền tố/hậu tố.

Không viết từ khóa `SET` cả bên ngoài lẫn bên trong `<set>`:

```xml
UPDATE user_account SET
<set>
    ...
</set>
```

Cách đó có thể tạo `SET SET ...`. Tương tự, mỗi phép gán vẫn cần dấu phân cách; `<set>` xử lý phần ghép theo hợp đồng của nó, không tự phân tích và sửa một biểu thức SQL bất kỳ bị sai.

Nên giữ mỗi phép gán cùng dấu phẩy ở một nhánh rõ ràng, tránh chèn dấu phẩy rời trong nhiều nhánh khó đối chiếu.

## 11. SET và WHERE là hai ranh giới độc lập

Danh sách cập nhật xác định **cột nào được ghi**. Điều kiện xác định **dòng nào được ghi**.

Một statement có `<set>` hoàn toàn đúng vẫn có thể cập nhật nhiều dòng ngoài ý muốn nếu điều kiện không đầy đủ.

Trong ví dụ:

```xml
WHERE tenant_id = #{tenantId}
  AND id = #{accountId}
```

là phạm vi bắt buộc. Không biến các định danh đó thành các điều kiện tùy chọn như:

```xml
<if test="accountId != null">
    WHERE id = #{accountId}
</if>
```

Nếu id thiếu, điều kiện có thể biến mất. Quy tắc đúng là từ chối hoặc xử lý đầu vào thiếu trước khi chạy một statement yêu cầu định danh.

Không dùng chung nguyên một fragment bộ lọc tìm kiếm tùy chọn cho lệnh cập nhật theo khóa mà chưa xác định lại những điều kiện nào bắt buộc. Reuse SQL không thay cho hợp đồng phạm vi tác động.

## 12. Số dòng tác động và giao dịch

Với executor thông thường, phương thức `int updateProfile(...)` cung cấp thông tin số dòng mà thao tác báo về. Lớp dịch vụ cần giải thích nó theo driver, cấu hình và loại UPDATE đang sử dụng.

Trong một số môi trường, giá trị có thể phản ánh hàng khớp hoặc hàng thực sự thay đổi theo cấu hình. Vì vậy, `0` không nên được diễn giải máy móc thành “id không tồn tại” nếu câu lệnh chỉ đặt lại cùng giá trị và môi trường có cách đếm khác.

Nếu nghiệp vụ cần phân biệt không tồn tại, không có quyền, không thay đổi hay xung đột phiên bản, hãy thiết kế rõ cơ chế và hợp đồng lỗi. Chỉ một số đếm không luôn phân biệt được tất cả trạng thái đó.

Giao dịch quyết định một chuỗi cập nhật liên quan được commit hay rollback. `<set>` không tự mở hoặc hoàn tất giao dịch. Khi tích hợp Spring, đặt ranh giới giao dịch ở lớp phù hợp theo cơ chế quản lý của Spring; với SqlSession tự quản lý, thực hiện commit/rollback theo cùng hợp đồng nghiệp vụ.

## 13. Cập nhật một phần không tự giải quyết ghi đồng thời

Hai yêu cầu có thể cùng cập nhật một trường hoặc dựa vào trạng thái đã đọc trước đó. Việc chỉ ghi các trường được cung cấp giảm khả năng vô tình ghi lại toàn bộ một đối tượng cũ, nhưng không tự tạo chính sách xử lý xung đột.

Một phương án dùng version:

```xml
<update id="updateProfileWithVersion">
    UPDATE user_account
    <set>
        <if test="patch.email != null">
            email = #{patch.email},
        </if>
        <if test="patch.displayName != null">
            display_name = #{patch.displayName},
        </if>
        <if test="patch.enabled != null">
            enabled = #{patch.enabled},
        </if>
        version = version + 1,
    </set>
    WHERE tenant_id = #{tenantId}
      AND id = #{accountId}
      AND version = #{expectedVersion}
</update>
```

Đây là phương án mở rộng, cần thêm phương thức Mapper có các `@Param` phù hợp và cung cấp `expectedVersion`.

Điểm cần hiểu:

- `version = version + 1` luôn là một phép gán nên SQL không rỗng dù patch không có trường nào.
- Nếu nghiệp vụ không chấp nhận một yêu cầu rỗng chỉ làm tăng version, vẫn cần validation trước.
- Kết quả không cập nhật được cần được xử lý theo hợp đồng xung đột/không tồn tại của ứng dụng.
- MyBatis không tự cập nhật version trong đối tượng `patch` chỉ vì SQL đã tăng cột.

Cơ chế version là một phần thiết kế giao dịch đồng thời, không phải tác dụng mặc định của `<set>`.

## 14. Batch và các hình dạng SQL khác nhau

Với nhiều patch:

```text
Patch A → SET email = ?
Patch B → SET enabled = ?
Patch C → SET email = ?, enabled = ?
```

Cùng một mapped statement có thể tạo những chuỗi SQL khác nhau. Khi dùng executor batch, cách gom nhóm phụ thuộc statement và hình dạng SQL thực tế; không nên mặc định mọi lần gọi cùng phương thức sẽ thành một nhóm batch duy nhất.

Các nguyên tắc cần giữ:

- Chặn patch rỗng cho từng phần tử trước khi xếp batch.
- Không dùng số trả về ngay sau từng lần gọi batch như số dòng thực thi hoàn tất.
- Quan sát kết quả và lỗi ở thời điểm flush thích hợp.
- Giữ giao dịch theo yêu cầu toàn bộ thành công hoặc rollback.
- Đánh giá chi phí của các hình dạng phổ biến nếu batch là đường xử lý quan trọng.

Không đổi thứ tự các cập nhật chỉ để gom cùng hình dạng SQL nếu điều đó làm thay đổi thứ tự nghiệp vụ hoặc xung đột giữa các lần ghi cùng một bản ghi.

## 15. Kiểm chứng rằng chỉ các trường được chọn thay đổi

Các đoạn dưới đây là hướng dẫn kiểm thử tích hợp trong ứng dụng, giả định dữ liệu, Mapper và framework kiểm thử đã được chuẩn bị.

Dữ liệu ban đầu:

```sql
INSERT INTO user_account (
    id, tenant_id, email, display_name, enabled, biography, version
)
VALUES (
    10,
    7,
    'old@example.test',
    'Tên cũ',
    TRUE,
    'Thông tin đang có',
    0
);
```

### 15.1. Chỉ đổi một trường

```java
AccountProfilePatch patch = new AccountProfilePatch();
patch.setDisplayName("Tên mới");

service.updateProfile(7L, 10L, patch);
```

Đọc lại qua một truy vấn phù hợp và kiểm tra:

```text
display_name = Tên mới
email        = old@example.test
enabled      = true
biography    = Thông tin đang có
version      = 0
```

Trường ngoài hợp đồng hoặc chưa được cung cấp vẫn giữ nguyên. Nếu chỉ kiểm tra tên mới mà không kiểm tra email và enabled, có thể bỏ sót một Mapper ghi đè các trường còn lại thành giá trị không mong muốn.

### 15.2. false có hiệu lực

```java
AccountProfilePatch patch = new AccountProfilePatch();
patch.setEnabled(Boolean.FALSE);

service.updateProfile(7L, 10L, patch);
```

Kiểm tra cờ thành false, còn email và tên giữ nguyên theo fixture của ca thử. Mỗi ca nên chuẩn bị lại trạng thái rõ ràng thay vì vô tình phụ thuộc kết quả ca trước.

### 15.3. Yêu cầu rỗng bị chặn trước statement

```java
assertThrows(
    IllegalArgumentException.class,
    () -> service.updateProfile(7L, 10L, new AccountProfilePatch())
);
```

Đây là một kiểm tra quy tắc ở lớp dịch vụ. Các ca đi qua Mapper thật vẫn cần để xác nhận việc ghép `SET`, placeholder và dữ liệu cơ sở dữ liệu.

### 15.4. Các ca cần bao phủ

| Ca | Kỳ vọng cần xác định |
| --- | --- |
| Chỉ trường đầu, chỉ trường giữa, chỉ trường cuối | Không có dấu phẩy thừa hoặc thiếu |
| Nhiều trường cùng được cung cấp | Mọi phép gán được chọn đều thực hiện |
| enabled false | Không bị bỏ nhánh |
| Giá trị số 0 nếu có | Được cập nhật theo hợp đồng |
| Patch null hoặc rỗng | Không phát sinh statement không có phép gán |
| Email/tên rỗng | Bị xử lý theo validation đã công bố |
| Biography hiện diện với null | Ghi SQL NULL |
| Biography vắng mặt | Giữ nguyên dữ liệu |
| Sai tenant | Không sửa dòng của tenant khác |
| Có version | Chỉ ghi khi điều kiện phiên bản phù hợp |
| Lỗi trong chuỗi giao dịch | Trạng thái sau rollback đúng yêu cầu |

Khi quan sát kết quả đọc lại, cần bảo đảm truy vấn xác minh thực sự đọc trạng thái phù hợp với giao dịch/session, không chỉ nhìn một đối tượng Java còn giữ dữ liệu cũ.

## 16. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân cần xem |
| --- | --- |
| SET SET trong SQL | Viết thêm SET bên ngoài phần tử set |
| Dấu phẩy nằm trước WHERE | Ghép thủ công hoặc đặt cấu trúc dấu phẩy ngoài phạm vi được xử lý |
| SQL không có phép gán | Mọi nhánh bị bỏ, chưa xử lý patch rỗng |
| Không tắt được cờ | Test theo giá trị boolean thay vì sự hiện diện |
| Không đặt được số lượng về 0 | Dùng số như cờ test |
| Không xóa được cột về NULL | Mô hình null đang có nghĩa bỏ qua |
| Có trường được cung cấp nhưng vẫn SET rỗng | Validation và test XML không cùng quy tắc chuỗi/hiện diện |
| Sửa nhiều dòng ngoài ý muốn | WHERE thiếu hoặc bị biến thành tùy chọn |
| Gọi Mapper lỗi tên thuộc tính | Đường dẫn không khớp @Param hoặc JavaBean |
| Cột ngoài ý định bị cập nhật | Dùng một mô hình quá rộng hoặc cho đầu vào quyết định tên cột |

`#{columnName}` không biến một giá trị thành tên cột. Ngược lại, `${columnName}` là chèn văn bản, không phải cách chung để cho người dùng chọn cột cập nhật. Một Mapper có danh sách cột được phép rõ ràng dễ kiểm tra và bảo trì hơn.

## 17. Bài tập thực hành

### Bài tập 1: danh sách phép gán

Thiết kế patch sản phẩm có `name`, `price`, `enabled`. Viết statement dùng `<set>` và `<if>`, đồng thời kiểm tra không có trường nào được cung cấp trước lời gọi Mapper.

### Bài tập 2: ghi NULL có chủ đích

Một hồ sơ có cột `phone_number` nullable. Thiết kế đầu vào phân biệt không sửa, đổi số và xóa số. Viết phép gán phù hợp và những kỳ vọng đọc lại cho ba trạng thái.

### Bài tập 3: false và 0

Cho phép tắt sản phẩm và đặt tồn kho bằng 0. Hãy chọn kiểu Java, test XML và dữ liệu kiểm thử để phát hiện hai giá trị này bị bỏ qua.

### Bài tập 4: điều kiện không được biến mất

Một lệnh cập nhật theo `tenant_id` và `id`. Viết validation và SQL để thiếu định danh không thể biến thành cập nhật toàn bảng. Giải thích vì sao set hợp lệ chưa đủ bảo đảm phạm vi ghi.

### Bài tập 5: phiên bản và patch rỗng

Thêm phép gán tăng version cố định. Quyết định yêu cầu không có thay đổi có nên làm tăng version hay không, rồi thể hiện quyết định ở lớp gọi thay vì để hành vi phát sinh ngẫu nhiên từ SQL.

## 18. Ghi nhớ

`<set>` hỗ trợ tạo mệnh đề cập nhật động bằng cách thêm `SET` và xử lý dấu phẩy cuối của danh sách được chọn. Các `<if>` vẫn quyết định cột nào được ghi, còn `WHERE` xác định dòng nào được ghi.

Giữ mô hình đầu vào rõ về sự hiện diện, null, false và 0. Chặn danh sách rỗng, giữ điều kiện bắt buộc và đọc lại dữ liệu để xác nhận những trường được chọn thay đổi còn những trường khác giữ đúng hợp đồng.