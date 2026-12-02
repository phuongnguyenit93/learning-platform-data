# Chia sẻ danh sách cột với bí danh nhất quán

Một thông tin người dùng có thể xuất hiện trong nhiều truy vấn: đọc riêng một tài khoản, liệt kê tài khoản hoặc đọc người tạo và người duyệt của cùng một phiếu xử lý. Nếu mỗi truy vấn đặt nhãn cột khác nhau, resultMap khó dùng chung. Nếu JOIN hai tài khoản mà cùng trả các nhãn `id`, `name`, dữ liệu của hai vai trò lại dễ bị đọc nhầm.

Trong chương **Tái sử dụng SQL** của MYBATIS, danh sách cột dùng chung cần một hợp đồng rõ về nguồn cột, bí danh bảng và nhãn kết quả. MyBatis cho phép chủ động viết SQL, chèn fragment bằng include và ánh xạ kết quả về đối tượng Java theo hợp đồng đó.

Bài học dùng một fragment thông tin người dùng cho cả truy vấn độc lập và hai phía của JOIN. Ví dụ SQL sử dụng PostgreSQL; các alias kết quả viết chữ thường với dấu gạch dưới để tránh phụ thuộc vào cách giữ tên camelCase bằng dấu trích dẫn riêng của hệ quản trị.

## 1. Bí danh bảng và bí danh cột là hai phần khác nhau

Trong câu SQL:

```sql
SELECT u.display_name AS user_name
FROM app_user u;
```

có ba tên cần phân biệt:

| Thành phần | Vai trò |
|---|---|
| `u` | Alias bảng, dùng để xác định nguồn cột trong SQL |
| `display_name` | Tên cột nguồn trong bảng |
| `user_name` | Nhãn cột của bộ kết quả |

Với cấu hình thông thường `useColumnLabel=true`, MyBatis đọc theo nhãn cột mà JDBC cung cấp. Vì vậy, resultMap dùng:

```xml
<result property="name" column="user_name"/>
```

Thay alias bảng từ u thành account không bắt buộc thay nhãn `user_name`. Nhưng nếu đổi `AS user_name` thành `AS display_text`, mapping kết quả phải được xem lại.

```text
Alias bảng xác định nơi SQL lấy dữ liệu.
Nhãn cột xác định tên dữ liệu trong bộ kết quả JDBC.
Property xác định nơi đối tượng Java nhận dữ liệu.
```

Chia sẻ danh sách cột hiệu quả khi giữ được ba vai trò này riêng và nhất quán.

## 2. Vấn đề của SELECT * và nhãn trùng trong JOIN

Giả sử một phiếu có người tạo và người duyệt, đều nằm trong `app_user`. Truy vấn thiếu nhãn rõ ràng:

```sql
SELECT creator.user_id, creator.display_name,
       approver.user_id, approver.display_name
FROM ticket t
LEFT JOIN app_user creator ON creator.user_id = t.created_by
LEFT JOIN app_user approver ON approver.user_id = t.approved_by;
```

Bộ kết quả có thể có hai cột cùng nhãn `user_id` và hai cột cùng nhãn `display_name`.

Một `column="user_id"` không biểu đạt rõ vai trò nào cần đọc. Việc driver chấp nhận truy cập một nhãn trùng không phải bảo đảm MyBatis sẽ lấy đúng phía mà nghiệp vụ mong muốn.

Nếu dùng `SELECT *`, danh sách kết quả còn có thể thay đổi khi schema thêm cột và làm số nhãn trùng tăng lên.

Một projection có mục đích nên có nhãn riêng:

```text
creator_id, creator_name, creator_email
approver_id, approver_name, approver_email
```

Hai nhóm cùng cấu trúc người dùng nhưng có không gian tên theo vai trò.

## 3. Chọn hợp đồng cho fragment cột

Có hai tình huống thường gặp:

| Tình huống | Hợp đồng nhãn kết quả |
|---|---|
| Nhiều truy vấn đều trả một UserSummary | Giữ cùng các nhãn `id`, `name`, `email` |
| Một truy vấn chứa nhiều UserSummary theo vai trò | Thêm prefix như `creator_`, `approver_` |

Có thể dùng một fragment nhận hai thuộc tính cấu hình:

```text
tableAlias   → alias của nguồn SQL
resultPrefix → prefix của nhãn kết quả
```

Ví dụ:

```xml
<sql id="userSummaryColumns">
    ${tableAlias}.user_id AS ${resultPrefix}id,
    ${tableAlias}.display_name AS ${resultPrefix}name,
    ${tableAlias}.email AS ${resultPrefix}email
</sql>
```

Một lần include sẽ cung cấp các chuỗi cấu hình cố định cho hai thuộc tính này. Các giá trị bản ghi cần tìm vẫn được bind bằng `#{...}` tại runtime.

Không cần cho mọi fragment nhận hàng loạt biến cấu hình. Hai thuộc tính ở đây có trách nhiệm cụ thể: đổi nguồn SQL nhưng giữ cấu trúc projection, đồng thời đặt tên các nhóm kết quả theo vai trò khi cần.

## 4. Schema và dữ liệu thực hành

```sql
CREATE TABLE app_user (
    user_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    email VARCHAR(200)
);

CREATE TABLE ticket (
    ticket_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    subject VARCHAR(200) NOT NULL,
    created_by BIGINT NOT NULL,
    approved_by BIGINT,
    FOREIGN KEY (created_by) REFERENCES app_user(user_id),
    FOREIGN KEY (approved_by) REFERENCES app_user(user_id)
);

INSERT INTO app_user (user_id, tenant_id, display_name, email)
VALUES
    (101, 1, 'Nguyễn An', 'an@example.test'),
    (102, 1, 'Trần Bình', NULL),
    (201, 2, 'Người dùng tenant khác', 'other@example.test');

INSERT INTO ticket (
    ticket_id, tenant_id, subject, created_by, approved_by
)
VALUES
    (1001, 1, 'Duyệt hồ sơ', 101, 102),
    (1002, 1, 'Phiếu chưa duyệt', 101, NULL),
    (1003, 1, 'Cùng người tạo và duyệt', 101, 101);
```

Ba phiếu giúp quan sát:

- Hai vai trò có ID khác nhau.
- Vai trò người duyệt chưa tồn tại.
- Hai vai trò tham chiếu cùng một người dùng.

Các điều kiện JOIN phía dưới còn giữ tenant giữa phiếu và người dùng. Alias cột rõ ràng không thay thế những điều kiện phạm vi hoặc quan hệ cần thiết trong SQL.

## 5. Kiểu Java dùng chung

### 5.1. UserSummary

```java
package example.users;

public class UserSummary {
    private Long id;
    private String name;
    private String email;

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

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

### 5.2. TicketView

```java
package example.tickets;

import example.users.UserSummary;

public class TicketView {
    private Long id;
    private String subject;
    private UserSummary createdBy;
    private UserSummary approvedBy;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSubject() {
        return subject;
    }

    public void setSubject(String subject) {
        this.subject = subject;
    }

    public UserSummary getCreatedBy() {
        return createdBy;
    }

    public void setCreatedBy(UserSummary createdBy) {
        this.createdBy = createdBy;
    }

    public UserSummary getApprovedBy() {
        return approvedBy;
    }

    public void setApprovedBy(UserSummary approvedBy) {
        this.approvedBy = approvedBy;
    }
}
```

Hai association cùng dùng kiểu `UserSummary`. Vai trò của từng đối tượng nằm ở thuộc tính trên TicketView và prefix ánh xạ, không phải một suy luận từ tên cột gốc `user_id`.

## 6. Định nghĩa fragment và resultMap người dùng

### 6.1. Interface UserReadMapper

```java
package example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserReadMapper {
    UserSummary findById(
        @Param("tenantId") Long tenantId,
        @Param("userId") Long userId
    );

    List<UserSummary> findAll(@Param("tenantId") Long tenantId);
}
```

### 6.2. XML

```xml
<mapper namespace="example.users.UserReadMapper">
    <resultMap id="userSummaryMap"
               type="example.users.UserSummary"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="email" column="email"/>
    </resultMap>

    <sql id="userSummaryColumns">
        ${tableAlias}.user_id AS ${resultPrefix}id,
        ${tableAlias}.display_name AS ${resultPrefix}name,
        ${tableAlias}.email AS ${resultPrefix}email
    </sql>

    <select id="findById" resultMap="userSummaryMap">
        SELECT
        <include refid="userSummaryColumns">
            <property name="tableAlias" value="u"/>
            <property name="resultPrefix" value=""/>
        </include>
        FROM app_user u
        WHERE u.tenant_id = #{tenantId}
          AND u.user_id = #{userId}
    </select>

    <select id="findAll" resultMap="userSummaryMap">
        SELECT
        <include refid="userSummaryColumns">
            <property name="tableAlias" value="account"/>
            <property name="resultPrefix" value=""/>
        </include>
        FROM app_user account
        WHERE account.tenant_id = #{tenantId}
        ORDER BY account.user_id
    </select>
</mapper>
```

Hai statement dùng alias nguồn khác nhau, nhưng cùng trả nhãn:

```text
id, name, email
```

Do đó, cả hai có thể sử dụng `userSummaryMap` không prefix. Alias của nguồn được thay đúng theo caller, trong khi nhãn kết quả vẫn giữ cùng hợp đồng.

`resultPrefix` rỗng là một giá trị cấu hình có chủ đích trong truy vấn độc lập. Nó khác việc không cung cấp một property mà fragment cần.

## 7. Dùng hai lần cùng fragment trong một JOIN

### 7.1. Interface TicketReadMapper

```java
package example.tickets;

import org.apache.ibatis.annotations.Param;

public interface TicketReadMapper {
    TicketView findById(
        @Param("tenantId") Long tenantId,
        @Param("ticketId") Long ticketId
    );
}
```

### 7.2. XML ánh xạ hai vai trò

```xml
<mapper namespace="example.tickets.TicketReadMapper">
    <resultMap id="ticketViewMap"
               type="example.tickets.TicketView"
               autoMapping="false">
        <id property="id" column="ticket_id"/>
        <result property="subject" column="ticket_subject"/>

        <association property="createdBy"
                     resultMap="example.users.UserReadMapper.userSummaryMap"
                     columnPrefix="creator_"
                     notNullColumn="id"/>

        <association property="approvedBy"
                     resultMap="example.users.UserReadMapper.userSummaryMap"
                     columnPrefix="approver_"
                     notNullColumn="id"/>
    </resultMap>

    <select id="findById" resultMap="ticketViewMap">
        SELECT
            t.ticket_id AS ticket_id,
            t.subject AS ticket_subject,
            <include refid="example.users.UserReadMapper.userSummaryColumns">
                <property name="tableAlias" value="creator"/>
                <property name="resultPrefix" value="creator_"/>
            </include>,
            <include refid="example.users.UserReadMapper.userSummaryColumns">
                <property name="tableAlias" value="approver"/>
                <property name="resultPrefix" value="approver_"/>
            </include>
        FROM ticket t
        LEFT JOIN app_user creator
          ON creator.user_id = t.created_by
         AND creator.tenant_id = t.tenant_id
        LEFT JOIN app_user approver
          ON approver.user_id = t.approved_by
         AND approver.tenant_id = t.tenant_id
        WHERE t.tenant_id = #{tenantId}
          AND t.ticket_id = #{ticketId}
    </select>
</mapper>
```

Phần tử include dùng tên đầy đủ vì fragment nằm trong namespace khác. Cả hai XML cần được nạp vào cùng cấu hình MyBatis đang phục vụ mapper này.

Fragment không có dấu phẩy dư cuối. Statement đặt dấu phẩy giữa nhóm cột phiếu, nhóm creator và nhóm approver. Việc chèn fragment không tự bổ sung dấu phân cách cho danh sách SELECT.

Mỗi lần include có các property riêng. Việc một lần dùng alias creator không buộc lần còn lại cũng dùng creator; giá trị được cung cấp tại đúng vị trí chèn.

## 8. Hợp đồng giữa resultPrefix và columnPrefix

Hai thuộc tính có liên quan nhưng thuộc hai lớp khác nhau:

| Thuộc tính | Nằm ở đâu? | Làm việc gì? |
|---|---|---|
| `resultPrefix` trong ví dụ | Property tự đặt cho include | Tạo nhãn SQL như `creator_id` |
| `columnPrefix` | Association của resultMap | Khi đọc, thêm prefix vào tên cột mà mapping con yêu cầu |

`resultPrefix` không phải một thuộc tính tích hợp đặc biệt của MyBatis; đó là tên biến cấu hình do fragment của bài tự định nghĩa.

Với vai trò creator:

```text
Fragment:
    creator.user_id AS creator_id

ResultMap con:
    column="id"

Association:
    columnPrefix="creator_"

Cột được đọc:
    creator_ + id = creator_id
```

Bảng đối chiếu đầy đủ:

| Vai trò | Cột nguồn | Nhãn trả về | Thuộc tính Java |
|---|---|---|---|
| Creator | `creator.user_id` | `creator_id` | `createdBy.id` |
| Creator | `creator.display_name` | `creator_name` | `createdBy.name` |
| Creator | `creator.email` | `creator_email` | `createdBy.email` |
| Approver | `approver.user_id` | `approver_id` | `approvedBy.id` |
| Approver | `approver.display_name` | `approver_name` | `approvedBy.name` |
| Approver | `approver.email` | `approver_email` | `approvedBy.email` |

Không đổi mapping con thành `column="creator_id"` rồi vẫn dùng `columnPrefix="creator_"`. Cấu hình đó có thể khiến tên cần đọc thành `creator_creator_id`, khác bộ kết quả.

Tương tự, `notNullColumn="id"` được xét cùng prefix, nên kiểm tra `creator_id` hoặc `approver_id` theo đúng association.

## 9. Quan hệ không có dữ liệu và cột mô tả NULL

Với phiếu `1002`, cột `approved_by` là NULL. LEFT JOIN không có người duyệt tương ứng và các cột phía approver là NULL. Association có:

```xml
columnPrefix="approver_" notNullColumn="id"
```

nên dùng `approver_id` làm dấu hiệu tồn tại.

Kết quả mong muốn:

```text
approvedBy = null
```

Với phiếu `1001`, người duyệt `102` có email NULL nhưng ID và tên tồn tại. Kết quả vẫn phải có một `approvedBy` hợp lệ, chỉ `approvedBy.email` là NULL.

Không dùng một trường mô tả nullable như email để quyết định có tạo association hay không. Cũng không thay ID bằng một giá trị COALESCE khác NULL chỉ để hiển thị, rồi dùng chính cột đó làm dấu hiệu tồn tại.

Các nhãn nhất quán giúp cấu hình nhận diện đúng nguồn; ngữ nghĩa NULL vẫn cần được giữ đúng theo cấu trúc quan hệ.

## 10. Khi hai vai trò có cùng ID

Phiếu `1003` có cùng người tạo và người duyệt là người dùng `101`.

Hai association cần nhận:

```text
createdBy.id = 101
approvedBy.id = 101
```

Vai trò không bị hợp nhất chỉ vì hai cột có cùng giá trị số. Prefix vẫn xác định nhóm kết quả dành cho mỗi association.

Không dựa vào phép so sánh tham chiếu Java `createdBy == approvedBy` để xác định hợp đồng này. Việc dùng cùng một instance hay các instance biểu diễn cùng người dùng phụ thuộc quá trình mapping và cấu trúc kết quả; điều nghiệp vụ cần đối chiếu là định danh và giá trị của từng vai trò.

Một bộ dữ liệu chỉ có cùng người tạo và duyệt có thể che lỗi gán nhầm nhãn. Cần cả tình huống hai ID và hai tên khác nhau để phát hiện việc đọc nhầm phía JOIN.

## 11. Property cấu hình không phải tham số runtime

Fragment dùng:

```xml
${tableAlias}.user_id AS ${resultPrefix}id
```

cùng các property cố định như:

```xml
<property name="tableAlias" value="creator"/>
```

Đây là thay văn bản trong quá trình mở rộng include. Nó giúp tạo cú pháp tên bảng/cột mà JDBC không thể nhận như một giá trị thông thường.

Các giá trị dữ liệu vẫn dùng:

```xml
#{tenantId}
#{ticketId}
```

Không viết `#{tableAlias}.user_id` để mong dấu hỏi JDBC trở thành alias bảng. Cũng không cần nhận một alias tùy ý từ request để dùng mẫu cột này.

Nguồn các property của ví dụ là cấu hình mapper do tác giả kiểm soát. Nếu đưa chuỗi cú pháp từ người gọi vào những vị trí thay văn bản, đó là một thiết kế khác cần giới hạn tên hợp lệ rõ ràng; nó không phải yêu cầu của việc chia sẻ projection trong bài.

Đổi tên property trong fragment cần cập nhật tất cả vị trí include. Đổi property `resultPrefix` cũng cần đối chiếu `columnPrefix` tại resultMap sử dụng kết quả.

## 12. Nhãn nhất quán không tự chuyển cấu trúc Java

Nếu một DTO phẳng có thuộc tính:

```text
creatorId, creatorName, approverId, approverName
```

có thể dùng một resultMap phẳng hoặc quy tắc tên phù hợp.

Nhưng `TicketView` trong bài có:

```text
createdBy: UserSummary
approvedBy: UserSummary
```

Bật `mapUnderscoreToCamelCase` không tự biến nhóm `creator_id`, `creator_name` thành một đối tượng `createdBy` với mapping định danh và điều kiện tồn tại.

Cần tiếp tục khai báo association theo cấu trúc Java thật. Bí danh kết quả tạo nguồn dữ liệu rõ ràng; resultMap mô tả hình dạng đối tượng cần nhận.

Với các mapping tường minh trong bài, không cần dựa vào quy tắc camelCase để nối nhãn `name` với thuộc tính `name`, hoặc `ticket_subject` với thuộc tính `subject`.

## 13. Những thứ cần giữ ổn định ngoài tên nhãn

### Kiểu dữ liệu

Một nhãn `id` nên tiếp tục mang dữ liệu tương thích với thuộc tính Long trong UserSummary. Đổi một biểu thức số thành chuỗi định dạng rồi giữ cùng alias không tự làm kiểu dữ liệu tương thích.

### Ý nghĩa dữ liệu

`name` ở projection cần cùng ý nghĩa khi được dùng qua các caller. Một truy vấn trả tên pháp lý còn truy vấn khác trả một chuỗi mô tả khác phải có quyết định rõ về việc có cùng hợp đồng DTO hay không.

### Tập cột

Nếu cần thêm một thuộc tính, cần cập nhật fragment và mapping liên quan. Nếu một truy vấn chỉ cần ID và tên, có thể có một projection nhỏ hơn thay vì luôn tải cả dữ liệu rộng hơn chỉ vì đã có fragment dùng chung.

### Phạm vi sử dụng của cú pháp

Fragment chứa `AS ...` phù hợp danh sách SELECT. Không sao chép nguyên nó vào danh sách cột INSERT hoặc phần SET của UPDATE rồi mong mọi cú pháp đều hợp lệ.

Danh sách đọc, danh sách ghi và các phép gán có thể cần những fragment riêng dù xuất phát từ cùng các cột vật lý.

## 14. Mở rộng bằng cột tính toán hoặc nguồn khác

Một truy vấn có thể trả dữ liệu từ view hoặc biểu thức nhưng giữ nhãn ổn định để dùng cùng resultMap, nếu ý nghĩa và kiểu vẫn tương thích.

Ví dụ một nhãn `name` có thể được tạo bằng một biểu thức đã thống nhất. Tuy nhiên, cần xác định đó là tên lưu trong dữ liệu hay một tên hiển thị đã biến đổi. Không làm một fragment chung chứa ngầm logic đặc biệt chỉ phục vụ một màn hình.

Nếu cần thêm một cột riêng cho phiếu, statement có thể chọn thêm cột đó ngoài fragment người dùng, với nhãn riêng và mapping phù hợp. Caller phải quản lý dấu phẩy giữa các nhóm.

Không để một cột tính toán mới trùng nhãn với một cột đã có trong fragment. Chia sẻ fragment không tự phát hiện mọi trùng nhãn trong danh sách SELECT hoàn chỉnh.

## 15. Gọi mapper và đối chiếu từng vai trò

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và nạp cả hai XML mapper:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    example.users.UserReadMapper users =
        session.getMapper(example.users.UserReadMapper.class);
    example.tickets.TicketReadMapper tickets =
        session.getMapper(example.tickets.TicketReadMapper.class);

    example.users.UserSummary user = users.findById(1L, 101L);
    example.tickets.TicketView first = tickets.findById(1L, 1001L);
    example.tickets.TicketView pending = tickets.findById(1L, 1002L);

    if (user == null || first == null || pending == null) {
        throw new IllegalStateException("Không tìm thấy dữ liệu mẫu");
    }

    System.out.println(user.getName());
    System.out.println(first.getCreatedBy().getId());
    System.out.println(first.getApprovedBy().getId());
    System.out.println(first.getApprovedBy().getEmail() == null);
    System.out.println(pending.getApprovedBy() == null);
}
```

Giá trị mong muốn:

```text
Nguyễn An
101
102
true
true
```

Cần đối chiếu cả ID và trường mô tả. Nếu chỉ kiểm tra association khác NULL, một lỗi lấy nhầm ID creator cho approver vẫn có thể không được phát hiện.

Dữ liệu ứng dụng thực tế có thể có các quan hệ tùy chọn hoặc bộ lọc khác; tầng gọi phải xử lý null theo hợp đồng của chúng trước khi gọi getter sâu.

## 16. Quan sát metadata và SQL cuối khi chẩn đoán

Bộ kết quả của truy vấn phiếu cần có các nhãn:

```text
ticket_id
ticket_subject
creator_id
creator_name
creator_email
approver_id
approver_name
approver_email
```

Khi cần chẩn đoán, có thể đối chiếu SQL đã mở rộng và metadata JDBC, đặc biệt `ResultSetMetaData.getColumnLabel(...)` trong môi trường dùng nhãn cột.

Tên nguồn như `creator.user_id` trong câu SQL không phải tên mà resultMap cần đọc nguyên dạng nếu truy vấn đã trả `AS creator_id`.

Trong một hệ thống có thay đổi `useColumnLabel` hoặc driver khác, cần kiểm tra cách metadata được cung cấp thay vì suy ra từ một giao diện quản trị cơ sở dữ liệu đang hiển thị cột.

Sự nhất quán nên được đánh giá ở cả ba tầng:

| Tầng | Câu hỏi |
|---|---|
| SQL sau include | Alias nguồn có tồn tại và nhãn có duy nhất theo vai trò không? |
| Bộ kết quả JDBC | Các nhãn và kiểu thực tế có khớp hợp đồng không? |
| Đối tượng Java | Từng association nhận đúng ID, tên, email của vai trò nào? |

## 17. Lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| SQL báo alias không tồn tại | Property tableAlias có khớp FROM/JOIN không |
| Người tạo và người duyệt nhận cùng dữ liệu ngoài ý muốn | Hai lần include có dùng nhầm source alias hoặc prefix không |
| Association thiếu thuộc tính | resultPrefix có khớp columnPrefix và tên cột trong mapping con không |
| Cột bị tìm với prefix lặp | Có đưa sẵn creator_ vào mapping con rồi lại thêm columnPrefix không |
| Không có approver nhưng vẫn có đối tượng giả | Dấu hiệu tồn tại có còn dựa trên ID thật, không bị biểu thức thay NULL không |
| Email NULL làm mất cả association | Đang dùng cột nullable làm notNullColumn thay vì ID hay không |
| Dùng chung fragment nhưng resultMap cũ không nhận dữ liệu | Nhãn hoặc kiểu biểu thức đã bị thay đổi mà mapping chưa cập nhật |
| SQL thừa dấu phẩy | Quy ước dấu phân cách giữa caller và fragment chưa thống nhất |
| Một truy vấn riêng hoạt động, JOIN hai vai trò lại sai | Chưa có không gian tên kết quả riêng cho từng lần dùng |
| Metadata thay đổi khi thêm cột schema | Có dùng SELECT * thay cho projection ổn định không |

Một tên fragment có thể dùng chung không chứng minh mọi nơi sử dụng đều cung cấp đúng property và resultMap. Những vị trí chèn là một phần của hợp đồng cần được xem cùng định nghĩa gốc.

## 18. Bài tập thực hành

Với schema và hai mapper của bài:

1. Đọc một UserSummary bằng findById và từ findAll; đối chiếu nhãn kết quả dù alias nguồn khác nhau.
2. Đọc phiếu 1001 và xác định từng cột của creator/approver đi vào thuộc tính nào.
3. Đọc phiếu 1002 để phân biệt không có approver với một approver có email NULL ở phiếu 1001.
4. Đọc phiếu 1003 và đối chiếu hai vai trò bằng ID, không dựa vào phép so sánh tham chiếu Java.
5. Trong một lượt thay đổi riêng, làm lệch resultPrefix và columnPrefix; xác định hợp đồng nhãn bị sai ở đâu trước khi sửa nhất quán.
6. Thêm một trường summary mới, liệt kê những nơi cần xem lại: schema hoặc biểu thức, fragment, resultMap, DTO và các caller.
7. Thiết kế một projection chỉ ID và tên cho một danh sách nhỏ, giải thích khi nào nên có fragment riêng thay vì dùng một projection quá rộng.
8. Đối chiếu các nhãn JDBC của truy vấn JOIN để phát hiện cột trùng hoặc prefix bị lặp.

Một danh sách cột chia sẻ tốt giữ được nguồn SQL rõ ràng và các nhãn kết quả ổn định theo vai trò. Khi fragment, property include và resultMap cùng tuân theo hợp đồng đó, các truy vấn có thể dùng lại projection mà không làm mơ hồ dữ liệu của từng đối tượng Java.