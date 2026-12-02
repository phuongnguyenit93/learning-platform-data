# Tách mô hình lưu trữ khỏi DTO giao tiếp bên ngoài

MyBatis ánh xạ SQL về đối tượng Java, nhưng đối tượng thuận tiện để đọc một bảng chưa chắc là đối tượng phù hợp để gửi qua HTTP, message hoặc tích hợp với hệ thống khác. Nếu dùng cùng một lớp cho cả hai mục đích, thay đổi ở cơ sở dữ liệu có thể vô tình trở thành thay đổi giao diện bên ngoài; một trường nội bộ mới cũng có thể bị serializer đưa ra ngoài mà không có quyết định thiết kế rõ ràng.

Tách mô hình lưu trữ khỏi DTO giúp mỗi phía có một hợp đồng riêng: mapper hiểu cách lưu và đọc dữ liệu, còn DTO thể hiện những gì bên ngoài được phép gửi hoặc nhận. Việc tách này không bắt buộc tạo thêm nhiều tầng cho mọi thao tác. Điều quan trọng là giữ rõ quyền sở hữu trường dữ liệu, hướng chuyển đổi và nơi áp dụng quy tắc nghiệp vụ.

## 1. Bốn loại đối tượng dễ bị trộn lẫn

| Loại | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Mô hình lưu trữ | Dữ liệu của truy vấn hoặc cơ chế lưu trữ được biểu diễn thế nào trong Java? | `UserProfileRow`, `UserCredentialsRow` |
| Mô hình nghiệp vụ | Đối tượng có trạng thái và quy tắc nghiệp vụ gì? | `UserAccount` với quy tắc khóa tài khoản |
| DTO đầu vào | Bên ngoài được phép yêu cầu hoặc cung cấp gì? | `UpdateUserProfileRequest` |
| DTO đầu ra | Bên ngoài được phép nhìn thấy gì? | `UserProfileResponse` |

Một ứng dụng CRUD đơn giản có thể không cần một mô hình nghiệp vụ riêng cho mọi màn hình. Tuy vậy, DTO đầu vào và đầu ra vẫn không nên mặc nhiên trở thành bản sao toàn bộ cấu trúc lưu trữ.

Trong MyBatis, đối tượng kết quả cũng không bắt buộc tương ứng một-một với bảng. Một truy vấn join hoặc tổng hợp có thể trả về projection nội bộ chỉ chứa các cột cần thiết. Tên `Row` trong bài biểu thị vai trò ở ranh giới lưu trữ, không khẳng định đối tượng luôn là nguyên một hàng của một bảng.

## 2. Vấn đề khi một lớp làm mọi việc

Giả sử một lớp ban đầu có ba trường:

```java
public class User {
    private Long id;
    private String displayName;
    private String email;

    // Getter và setter.
}
```

Mapper trả `User`, controller cũng trả `User`, còn endpoint cập nhật nhận `User`. Sau đó hệ thống thêm:

```text
passwordHash
internalNote
statusCode
version
```

Các rủi ro xuất hiện ở cả hai hướng:

- **Đầu ra**: serializer có thể xuất trường mới khi có getter, dù API không định công bố nó.
- **Đầu vào**: cơ chế binding có thể nhận trường nội bộ do client gửi nếu lớp cho phép, và mã cập nhật có thể dùng nhầm giá trị đó.
- **Tương thích**: đổi tên cột hoặc tên property phục vụ mapper có thể đổi tên trường JSON.
- **Ngữ nghĩa**: mã trạng thái `A` trong database bị đưa thành một hợp đồng khó hiểu cho hệ thống khác.
- **Bảo trì**: annotation cho SQL, validation và serialization cùng dồn vào một lớp với mục tiêu khác nhau.

Việc binder nhận một property chưa có nghĩa cơ sở dữ liệu chắc chắn bị thay đổi; còn phụ thuộc câu SQL và mã gọi mapper. Tuy nhiên, dùng DTO có danh sách trường rõ cùng SQL cập nhật tường minh làm ranh giới dễ kiểm tra hơn nhiều.

## 3. Luồng dữ liệu được tách rõ

```text
Bên ngoài
   |
   | UpdateUserProfileRequest
   v
Controller hoặc consumer
   |
   v
Service: kiểm tra quyền, validation, quy tắc nghiệp vụ
   |
   | Tham số cập nhật được chọn rõ
   v
MyBatis mapper
   |
   v
SQL và database
   |
   | Các cột được chọn
   v
UserProfileRow
   |
   | Chuyển đổi có chủ đích
   v
UserProfileResponse
   |
   v
Bên ngoài
```

DTO đầu vào không cần có cùng trường với DTO đầu ra. Mô hình lưu trữ cũng không cần chứa mọi cột của bảng. Tách kiểu dữ liệu giúp diễn đạt đúng sự bất đối xứng này.

## 4. Ví dụ: thông tin hồ sơ người dùng

Giả sử bảng có các cột:

```text
app_user
    id
    display_name
    email
    password_hash
    internal_note
    status_code
    created_at
    version
```

API hồ sơ cần trả:

```json
{
  "id": 42,
  "displayName": "Minh",
  "email": "minh@example.test",
  "state": "ACTIVE",
  "registeredAt": "2026-11-28T02:00:00Z",
  "revision": 7
}
```

Đây là hợp đồng minh họa; định dạng thời gian và enum thực tế phải được cấu hình, kiểm thử theo serializer của ứng dụng.

Hai quyết định được thể hiện rõ:

- `password_hash` và `internal_note` không thuộc dữ liệu hồ sơ được truy vấn hoặc công bố.
- `status_code`, `created_at` và `version` được chuyển thành các khái niệm giao tiếp `state`, `registeredAt` và `revision` theo một quyết định riêng.

Việc trả `revision` là có chủ đích để hỗ trợ kiểm soát cập nhật đồng thời. Tách DTO không có nghĩa mọi chi tiết có nguồn gốc từ lưu trữ đều bị cấm xuất; mỗi trường cần có lý do và hợp đồng rõ ràng.

## 5. Mô hình lưu trữ chỉ phục vụ truy vấn cần thiết

Ví dụ dùng một JavaBean thông thường để mapper ánh xạ:

```java
package com.example.user.persistence;

import java.time.Instant;

public class UserProfileRow {
    private long id;
    private String displayName;
    private String email;
    private String statusCode;
    private Instant createdAt;
    private int version;

    public long getId() {
        return id;
    }

    public void setId(long id) {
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

    public String getStatusCode() {
        return statusCode;
    }

    public void setStatusCode(String statusCode) {
        this.statusCode = statusCode;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }

    public int getVersion() {
        return version;
    }

    public void setVersion(int version) {
        this.version = version;
    }
}
```

Ví dụ giả định schema, driver và `TypeHandler` của dự án đã xác định cách ánh xạ cột thời gian sang `Instant`. Nếu cột là thời gian không kèm múi giờ, cần có quy ước chuyển đổi rõ; đổi tên thành `registeredAt` ở DTO không tự giải quyết ngữ nghĩa thời gian.

`UserProfileRow` không có `passwordHash` vì truy vấn hồ sơ không cần giá trị đó. Nếu luồng xác thực cần đọc thông tin xác thực, hãy dùng truy vấn và kiểu kết quả có phạm vi riêng, thay vì mở rộng mọi đối tượng đọc người dùng.

## 6. Mapper ánh xạ vào kiểu lưu trữ

Interface:

```java
package com.example.user.persistence;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {

    UserProfileRow findProfileById(@Param("id") long id);

    int updateProfile(
        @Param("id") long id,
        @Param("displayName") String displayName,
        @Param("email") String email,
        @Param("expectedVersion") int expectedVersion
    );
}
```

XML:

```xml
<mapper namespace="com.example.user.persistence.UserMapper">

    <resultMap id="userProfileRowMap"
               type="com.example.user.persistence.UserProfileRow">
        <id column="id" property="id"/>
        <result column="display_name" property="displayName"/>
        <result column="email" property="email"/>
        <result column="status_code" property="statusCode"/>
        <result column="created_at" property="createdAt"/>
        <result column="version" property="version"/>
    </resultMap>

    <select id="findProfileById" resultMap="userProfileRowMap">
        SELECT id,
               display_name,
               email,
               status_code,
               created_at,
               version
        FROM app_user
        WHERE id = #{id}
    </select>

    <update id="updateProfile">
        UPDATE app_user
        SET display_name = #{displayName},
            email = #{email},
            version = version + 1
        WHERE id = #{id}
          AND version = #{expectedVersion}
    </update>

</mapper>
```

Không dùng `SELECT *` giúp tránh đọc thêm cột chỉ vì schema thay đổi. Câu `UPDATE` cũng ghi rõ danh sách cột cho phép. Dù DTO hoặc một lớp Java khác có thêm `statusCode`, mapper này không tự cập nhật trạng thái.

`resultMap` giải quyết ánh xạ cột sang property Java. Nó không phải nơi nên quyết định trường nào của JSON được công bố hoặc client có quyền thay đổi trạng thái tài khoản hay không.

## 7. DTO đầu ra mô tả hợp đồng giao tiếp

Ví dụ dưới đây dùng Java 17:

```java
package com.example.user.api;

public enum UserState {
    ACTIVE,
    DISABLED
}
```

```java
package com.example.user.api;

import java.time.Instant;

public record UserProfileResponse(
    long id,
    String displayName,
    String email,
    UserState state,
    Instant registeredAt,
    int revision
) {
}
```

DTO này không có setter và chỉ nhận dữ liệu được truyền vào constructor. `record` thuận tiện cho đối tượng dữ liệu bất biến theo các component của nó; nếu một component là collection hoặc đối tượng mutable, vẫn phải xem xét việc sao chép và thay đổi nội dung bên trong.

Nếu ứng dụng đang dùng Java cũ hơn, có thể dùng lớp thông thường với các field `final`, constructor và getter. Mục tiêu tách hợp đồng không phụ thuộc riêng vào cú pháp `record`.

## 8. Chuyển đổi tường minh giữa hai mô hình

```java
package com.example.user.application;

import com.example.user.api.UserProfileResponse;
import com.example.user.api.UserState;
import com.example.user.persistence.UserProfileRow;

public final class UserProfileAssembler {

    private UserProfileAssembler() {
    }

    public static UserProfileResponse toResponse(UserProfileRow row) {
        return new UserProfileResponse(
            row.getId(),
            row.getDisplayName(),
            row.getEmail(),
            toPublicState(row.getStatusCode()),
            row.getCreatedAt(),
            row.getVersion()
        );
    }

    private static UserState toPublicState(String statusCode) {
        if ("A".equals(statusCode)) {
            return UserState.ACTIVE;
        }
        if ("D".equals(statusCode)) {
            return UserState.DISABLED;
        }
        throw new IllegalStateException("Unsupported user state");
    }
}
```

Nơi chuyển đổi thể hiện những quyết định mà phép sao chép property theo tên không tự hiểu:

- `statusCode` phải được giải nghĩa thành trạng thái công khai.
- `createdAt` được công bố dưới tên `registeredAt`.
- `version` được đưa ra như `revision` theo hợp đồng cập nhật đồng thời.
- Các trường không xuất hiện trong constructor không có đường tự động đi vào DTO.

Ví dụ từ chối một mã trạng thái chưa được biết. Một hệ thống khác có thể có trạng thái công khai `UNKNOWN`, nhưng cần định nghĩa rõ thay vì tự biến dữ liệu bất thường thành `ACTIVE`.

Có thể dùng công cụ sinh mapping khi số lượng kiểu lớn. Tuy nhiên, cấu hình vẫn cần chỉ rõ field đổi tên, giá trị dẫn xuất và cách xử lý field chưa được ánh xạ. Công cụ không thay thế quyết định về quyền công bố dữ liệu.

## 9. DTO đầu vào là danh sách thay đổi được cho phép

```java
package com.example.user.api;

public record UpdateUserProfileRequest(
    String displayName,
    String email,
    int expectedRevision
) {
}
```

Không có các trường sau:

```text
id
passwordHash
internalNote
statusCode
createdAt
```

ID đích có thể lấy từ path hoặc ngữ cảnh người dùng đã xác thực, tùy thiết kế API. Không có `id` trong body không tự bảo đảm quyền truy cập; service vẫn phải xác nhận người gọi được sửa hồ sơ nào.

`expectedRevision` là điều kiện kiểm soát đồng thời do API chủ động hỗ trợ. Nó không trao quyền cho client ghi một giá trị version tùy ý vào database. Mapper so sánh nó với version hiện có rồi tự tăng version khi cập nhật thành công.

Nếu người dùng cần thay đổi trạng thái tài khoản, hãy thiết kế một lệnh riêng với quyền và quy tắc riêng. Không thêm `statusCode` vào DTO cập nhật hồ sơ chỉ để dùng lại một lớp Java.

## 10. Service giữ validation, quyền và ranh giới giao dịch

Một luồng cập nhật có thể gồm:

```java
public UserProfileResponse updateProfile(
        long targetUserId,
        UpdateUserProfileRequest request) {

    accessPolicy.requireCanEditProfile(targetUserId);
    validateProfileChange(request);

    int changed = userMapper.updateProfile(
        targetUserId,
        request.displayName(),
        request.email(),
        request.expectedRevision()
    );

    if (changed != 1) {
        throw new ProfileUpdateConflictException();
    }

    UserProfileRow row = userMapper.findProfileById(targetUserId);
    if (row == null) {
        throw new ProfileNotFoundException();
    }

    return UserProfileAssembler.toResponse(row);
}
```

Đây là phần thân luồng ứng dụng; `accessPolicy`, validation và các exception là thành phần do dự án định nghĩa. Trong Spring Boot, có thể đặt luồng vào một service với transaction phù hợp và mapper gắn với cùng cơ chế quản lý transaction.

Những trách nhiệm cần giữ rõ:

- **Validation đầu vào**: độ dài tên, định dạng và độ dài email, miền giá trị của revision, cùng các ràng buộc khác của API.
- **Phân quyền**: người gọi có được sửa hồ sơ đích không.
- **Quy tắc nghiệp vụ**: trạng thái nào cho phép thay đổi email, có cần xác minh lại hay không.
- **Lưu trữ**: câu SQL cập nhật và điều kiện version.
- **Chuyển lỗi**: xử lý xung đột, không tồn tại và ràng buộc database thành lỗi ứng dụng phù hợp.

`changed == 0` có thể do bản ghi không tồn tại hoặc version không khớp. Ví dụ dùng một lỗi xung đột chung; ứng dụng có thể chọn phân biệt theo yêu cầu, quyền tiết lộ thông tin và cách truy vấn bổ sung.

Không coi việc có DTO là đã hoàn thành validation hoặc phân quyền. DTO chỉ làm phạm vi dữ liệu rõ hơn.

## 11. Vì sao không dùng sao chép toàn bộ property?

Các tiện ích sao chép theo tên thường làm mã ngắn hơn:

```java
copyProperties(request, persistenceObject);
```

Nhưng ở ranh giới bên ngoài, cách này dễ tạo sự phụ thuộc ngầm:

- Thêm một property cùng tên vào cả hai lớp có thể làm nó được ghi mà không có quyết định rõ.
- Không phân biệt trường client sở hữu với trường server sở hữu.
- Khó diễn đạt chuyển mã trạng thái, chuẩn hóa dữ liệu hoặc xử lý giá trị thiếu.
- Có thể ghi đè bằng `null` ngoài ý muốn.

Chuyển đổi tường minh hoặc mapping được cấu hình chặt giúp một thay đổi field trở thành thay đổi mã có thể review. Với chiều cập nhật, câu SQL có danh sách cột rõ vẫn là lớp kiểm soát cần thiết.

Tránh nhận một DTO rồi chuyển thành “đối tượng đầy đủ” có nhiều field chưa được gán, sau đó gọi một câu update ghi mọi cột. Các field thiếu có thể làm mất dữ liệu đang có trong database.

## 12. Tách kiểu không tự giải quyết cập nhật từng phần

Giả sử endpoint PATCH nhận:

```json
{
  "displayName": "Minh mới"
}
```

Cần phân biệt ba trạng thái với một field có thể xóa:

1. Field không xuất hiện: giữ nguyên.
2. Field xuất hiện với giá trị: cập nhật.
3. Field xuất hiện với `null`: xóa hoặc từ chối theo hợp đồng.

Một DTO Java chỉ dùng `String email` có thể không giữ được sự khác nhau giữa “không gửi” và “gửi null”, tùy cách binding. Không tự lấy `null` làm quy tắc “bỏ qua” cho mọi endpoint.

Có thể thiết kế DTO với cơ chế thể hiện presence, dùng định dạng patch thích hợp hoặc tách lệnh theo hành động. Sau đó mapper mới tạo SQL tương ứng. SQL động cần bảo đảm vẫn có cột cập nhật hợp lệ và không cho phép client chọn tên cột tùy ý.

Bài toán này thuộc hợp đồng cập nhật, không phải một tác dụng tự động của việc đổi tên lớp thành `Request`.

## 13. Có thể ánh xạ SQL trực tiếp vào DTO đọc không?

Có, nhưng cần hiểu mức độ gắn kết mà bạn chấp nhận.

Ví dụ một màn hình báo cáo chỉ đọc có thể có projection:

```text
CustomerSalesView
    customerId
    customerName
    completedOrderCount
    totalAmount
```

MyBatis có thể ánh xạ trực tiếp truy vấn tổng hợp vào một kiểu phục vụ ca sử dụng đó. Không bắt buộc tạo một đối tượng trung gian có các field giống hệt chỉ để sao chép.

Điều cần phân biệt là:

- **Projection đọc nội bộ**: kiểu được thiết kế theo một truy vấn hoặc ca sử dụng.
- **DTO công khai**: kiểu có hợp đồng với client, message consumer hoặc đối tác.

Cho hai vai trò dùng cùng một kiểu là một quyết định kiến trúc, không phải điều cấm tuyệt đối. Nó dễ chấp nhận hơn với màn hình nội bộ nhỏ, phạm vi thay đổi chung và không có dữ liệu nhạy cảm. Khi có API công khai, nhiều consumer hoặc lịch thay đổi khác nhau, tách riêng thường giúp kiểm soát tốt hơn.

Nếu ánh xạ vào constructor hoặc record, cần cấu hình constructor mapping hoặc cơ chế hỗ trợ thích hợp trong MyBatis của dự án. Đổi `resultType` sang một DTO bất biến không tự bảo đảm mọi constructor được nhận diện đúng.

## 14. Quy tắc phụ thuộc giữa package

Một cách tổ chức theo tính năng:

```text
com.example.user
    api
        UpdateUserProfileRequest
        UserProfileResponse
        UserState
        UserController
    application
        UserProfileService
        UserProfileAssembler
    persistence
        UserMapper
        UserProfileRow
```

Với cấu trúc này:

- `persistence` không cần import DTO HTTP chỉ để mapper hoạt động.
- `api` không trả trực tiếp `UserProfileRow`.
- `application` điều phối và thực hiện chuyển đổi giữa hai phía.

Một dự án áp dụng kiến trúc khác có thể đặt interface repository ở tầng ứng dụng hoặc miền nghiệp vụ rồi để adapter MyBatis triển khai. Đó là bước tách phụ thuộc sâu hơn, không phải điều kiện bắt buộc để tách DTO khỏi kiểu lưu trữ.

Tổ chức package chỉ giúp nhìn thấy ý định. Nếu controller vẫn trả một object lưu trữ nằm trong package khác, ranh giới chưa được giữ.

## 15. Chú ý collection, lazy loading và cache

Không nên để serializer tự duyệt một đồ thị đối tượng lưu trữ không giới hạn. Việc truy cập các association hoặc collection có thể:

- Kích hoạt thêm truy vấn nếu cấu hình lazy loading áp dụng.
- Tạo N+1 query mà luồng service không thể hiện rõ.
- Đụng tới vòng tham chiếu giữa các đối tượng.
- Phụ thuộc vào session hoặc trạng thái tải dữ liệu.
- Xuất nhiều dữ liệu hơn endpoint cần.

DTO nên thể hiện rõ độ sâu dữ liệu được trả. Service chủ động tải dữ liệu cần thiết rồi tạo DTO trong ranh giới thích hợp.

Cũng tránh sửa trực tiếp một object kết quả mapper để “xóa tạm” các field trước khi trả ra ngoài. Trong một số đường cache hoặc trong cùng session, object kết quả có thể được tái sử dụng. Chuyển sang một DTO riêng rõ ràng hơn việc đặt `passwordHash = null` trên object lưu trữ rồi hy vọng không có tác động khác.

Nếu DTO chứa danh sách, cân nhắc sao chép để tránh thay đổi ngoài ý muốn. Danh sách bất biến bề ngoài chưa làm các phần tử mutable bên trong trở thành bất biến.

## 16. Kiểm thử những ranh giới có ý nghĩa

### 16.1. Kiểm thử ánh xạ MyBatis

Dùng database kiểm thử để xác nhận:

- Alias và `resultMap` điền đúng property.
- Kiểu thời gian và mã trạng thái được đọc đúng theo quy ước.
- Truy vấn hồ sơ không đọc những cột bí mật không cần thiết.
- Cập nhật chỉ thay đổi tên, email và version.
- Version không khớp không ghi đè dữ liệu.

Cách kiểm tra cập nhật quan trọng hơn việc chỉ assert đối tượng Java có setter nào. Gửi thêm một field lạ không được phép không được dẫn tới thay đổi cột nội bộ.

### 16.2. Kiểm thử chuyển đổi

Các trường hợp đáng kiểm tra:

| Đầu vào lưu trữ | Kỳ vọng DTO |
|---|---|
| `statusCode = "A"` | `state = ACTIVE` |
| `statusCode = "D"` | `state = DISABLED` |
| Mã trạng thái không được hỗ trợ | Hành vi lỗi hoặc fallback đúng hợp đồng |
| `createdAt` hợp lệ | `registeredAt` giữ đúng thời điểm |
| `version = 7` | `revision = 7` |

Không cần kiểm thử từng getter và setter đơn giản. Tập trung vào đổi tên, chuyển ngữ nghĩa, trường bị loại bỏ và lỗi dữ liệu.

### 16.3. Kiểm thử hợp đồng đầu ra

Nếu ứng dụng dùng Jackson, có thể serialize bằng chính `ObjectMapper` đã cấu hình cho ứng dụng rồi xác nhận tập field. Đoạn kiểm tra minh họa:

```java
String json = objectMapper.writeValueAsString(response);
JsonNode node = objectMapper.readTree(json);

Set<String> actualFields = new HashSet<>();
node.fieldNames().forEachRemaining(actualFields::add);

assertEquals(
    Set.of(
        "id",
        "displayName",
        "email",
        "state",
        "registeredAt",
        "revision"
    ),
    actualFields
);
```

Các kiểu trong đoạn này là `JsonNode` của Jackson, `Set` và `HashSet` của `java.util`; `assertEquals` thuộc framework kiểm thử đang dùng. Dùng serializer của ứng dụng giúp kiểm tra luôn quy tắc naming, thời gian và enum thực tế.

Kiểm tra tập field chính xác phát hiện cả việc vô tình thêm trường mới. Với request, cần xác định chính sách field không biết là từ chối hay bỏ qua, rồi kiểm tra rằng chúng không thể làm thay đổi các cột ngoài danh sách cho phép.

## 17. Chuyển đổi một hệ thống đang dùng chung lớp

Có thể thực hiện theo từng endpoint:

1. Ghi lại hợp đồng request và response hiện tại.
2. Tạo DTO đầu ra chỉ chứa các field đã quyết định công bố.
3. Thêm mapping tường minh và kiểm thử serialization.
4. Đổi controller hoặc consumer sang trả DTO mới.
5. Tạo DTO đầu vào theo đúng các thao tác được cho phép.
6. Thu hẹp câu SQL cập nhật và kiểm thử các cột không được thay đổi.
7. Giữ kiểu lưu trữ ở phía mapper, rồi xử lý tiếp endpoint khác.

Không đổi đồng thời tên field API chỉ vì đang tách lớp. Việc chuyển cấu trúc mã và việc thay đổi hợp đồng bên ngoài có thể được kiểm soát riêng. Nếu cần thay đổi hợp đồng, phải có cách chuyển tiếp phù hợp với consumer đang sử dụng.

Một đợt migration schema sau đó có thể đổi tên cột hoặc cách mã hóa trạng thái mà không làm client đổi theo, miễn mapper và phần chuyển đổi tiếp tục tạo đúng DTO đã cam kết.

## 18. Những quy tắc thực hành

| Tình huống | Cách tổ chức phù hợp |
|---|---|
| Endpoint chỉ đọc vài cột hồ sơ | Projection lưu trữ nhỏ và DTO đầu ra rõ |
| Luồng xác thực cần mật khẩu băm | Truy vấn và kiểu kết quả riêng, không dùng lại response hồ sơ |
| Client cập nhật vài trường | Request riêng và SQL cập nhật danh sách cột cho phép |
| Nhiều quy tắc thay đổi trạng thái | Lệnh và mô hình nghiệp vụ phù hợp, không chỉ copy field |
| Báo cáo nội bộ đơn giản | Có thể dùng projection trực tiếp sau khi chấp nhận mức gắn kết |
| API công khai có nhiều consumer | Ưu tiên hợp đồng DTO riêng và kiểm thử serialization |
| Cần che field trước khi trả | Tạo DTO riêng thay vì sửa object lưu trữ đang có |

Mô hình lưu trữ phục vụ việc truy vấn và ghi dữ liệu; DTO phục vụ một hợp đồng giao tiếp. Giữ rõ hai vai trò giúp MyBatis tiếp tục ánh xạ SQL một cách trực tiếp, đồng thời cho phép ứng dụng kiểm soát chính xác dữ liệu đi qua ranh giới bên ngoài.