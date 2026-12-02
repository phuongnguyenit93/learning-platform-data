# Thứ tự BEFORE và AFTER của selectKey

Trong MYBATIS, lập trình viên chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về đối tượng Java. Khi khóa chính được lấy bằng một câu SQL riêng, MyBatis cần biết phải chạy câu lấy khóa trước hay sau câu lệnh ghi. Thuộc tính `order` của `<selectKey>` thể hiện quyết định này bằng hai giá trị `BEFORE` và `AFTER`.

Bài học thuộc chương **Khóa sinh**, tập trung vào thứ tự thực thi của `selectKey`, thời điểm thuộc tính Java nhận khóa và mối quan hệ với giao dịch. Hiểu đúng phần này giúp viết Mapper nhất quán, sử dụng SqlSession an toàn về mặt hợp đồng dữ liệu và tránh nhầm lẫn khi chuyển sang batch hoặc tích hợp Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Mô tả đúng luồng `selectKey → INSERT` và `INSERT → selectKey`.
- Chọn `BEFORE` khi khóa phải có trước để truyền vào SQL ghi.
- Chọn `AFTER` khi khóa chỉ có sau khi cơ sở dữ liệu thực hiện thao tác ghi.
- Phân biệt thời điểm statement hoàn tất với thời điểm giao dịch commit.
- Giải thích trạng thái đối tượng Java khi một bước trong luồng sinh khóa thất bại.
- Nhận biết giới hạn của một lần `selectKey` với lệnh nhiều dòng và batch.

## 2. selectKey là một bước SQL có thứ tự rõ ràng

Một khai báo khái quát:

```xml
<insert id="insert">
    <selectKey keyProperty="id"
               resultType="java.lang.Long"
               order="BEFORE">
        <!-- SQL lấy khóa phù hợp với cơ sở dữ liệu -->
    </selectKey>

    <!-- SQL ghi dữ liệu -->
</insert>
```

Các thành phần chính:

| Thành phần | Ý nghĩa |
| --- | --- |
| SQL bên trong `selectKey` | Lấy giá trị khóa theo cơ chế của cơ sở dữ liệu |
| `keyProperty` | Thuộc tính của đối tượng tham số nhận giá trị khóa |
| `resultType` | Kiểu kết quả mà câu lấy khóa trả về |
| `order="BEFORE"` | Chạy câu lấy khóa và gán kết quả trước câu ghi |
| `order="AFTER"` | Chạy câu lấy khóa và gán kết quả sau câu ghi |

`order` chỉ điều khiển thứ tự của hai bước trong việc thực thi mapped statement. Nó không quyết định chiến lược sinh khóa của cơ sở dữ liệu, không tự thêm cột `id` vào SQL và không tự mở hay commit một giao dịch nghiệp vụ.

Vị trí bạn nhìn thấy `<selectKey>` trong XML không thay thế ý nghĩa của `order`. Hãy đọc thuộc tính này để hiểu thời điểm thực thi.

### 2.1. So sánh hai luồng

```text
BEFORE
------
1. Chạy SQL lấy khóa
2. Gán khóa vào đối tượng tham số
3. Chạy INSERT, có thể dùng khóa vừa được gán
4. Trả kết quả thao tác ghi về phía gọi

AFTER
-----
1. Chạy INSERT
2. Chạy SQL lấy khóa của thao tác vừa thực hiện
3. Gán khóa vào đối tượng tham số
4. Trả kết quả thao tác ghi về phía gọi
```

Trong cả hai luồng, giao dịch có thể còn đang mở sau bước cuối. Không có bước nào trong sơ đồ mặc nhiên tương đương với commit.

## 3. Đối tượng và Mapper dùng trong ví dụ

Giả sử cần thêm một tài khoản với thuộc tính `id`, `email`, `displayName`:

```java
package com.example.account;

public class UserAccount {
    private Long id;
    private String email;
    private String displayName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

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
}
```

```java
package com.example.account;

public interface UserAccountMapper {
    int insert(UserAccount account);
}
```

`Long id` có thể mang `null` để biểu diễn đối tượng chưa được cấp khóa. Đối tượng có setter giúp đích gán của `keyProperty` rõ ràng.

Hai phần tiếp theo là hai phương án theo hai hệ quản trị khác nhau. Chọn đúng phương án cho môi trường thực tế; không đặt cả hai statement `insert` vào cùng một namespace.

## 4. BEFORE: lấy khóa trước, rồi truyền khóa vào INSERT

### 4.1. Tình huống phù hợp

`BEFORE` phù hợp khi ứng dụng cần có khóa trước khi chạy SQL ghi. Một ví dụ điển hình là lấy giá trị mới từ sequence, gán vào đối tượng rồi dùng chính giá trị đó làm tham số `INSERT`.

Trong trường hợp này, `selectKey` không tìm “khóa của một dòng đã thêm”. Nó cấp một giá trị để dòng sắp được thêm sử dụng.

### 4.2. Ví dụ với Oracle sequence

Schema minh họa cho Oracle:

```sql
CREATE SEQUENCE user_account_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE user_account (
    id NUMBER(19) PRIMARY KEY,
    email VARCHAR2(255) NOT NULL,
    display_name VARCHAR2(120) NOT NULL
);
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.UserAccountMapper">

    <insert id="insert">
        <selectKey keyProperty="id"
                   resultType="java.lang.Long"
                   order="BEFORE">
            SELECT user_account_seq.NEXTVAL
            FROM dual
        </selectKey>

        INSERT INTO user_account (
            id,
            email,
            display_name
        )
        VALUES (
            #{id},
            #{email},
            #{displayName}
        )
    </insert>

</mapper>
```

Điểm cần nhìn thấy là `#{id}` trong câu `INSERT`. Biểu thức này đọc thuộc tính vừa được `selectKey` gán trước đó.

Nếu sequence cấp `427`, luồng dữ liệu là:

```text
Trước khi gọi Mapper:
    account.id = null

Sau SELECT user_account_seq.NEXTVAL:
    kết quả = 427

Sau bước gán keyProperty:
    account.id = 427

Tham số gửi cho INSERT:
    id = 427
    email = giá trị từ account.email
    display_name = giá trị từ account.displayName
```

### 4.3. Cột khóa có trong danh sách ghi

Vì ứng dụng đã lấy khóa trước, SQL cần ghi khóa đó vào dòng mới. Nếu bỏ cột `id` khỏi `INSERT` nhưng schema không có một cơ chế khác để sinh hoặc gán giá trị cho cột này, thao tác ghi sẽ không có định danh như mong muốn.

Cũng không nên vừa lấy một giá trị sequence vào Java, vừa để một cơ chế độc lập khác cấp giá trị khác cho cột `id`. Khi đó, thuộc tính Java có thể không còn đại diện cho khóa thật của dòng dữ liệu.

Hợp đồng cần thống nhất:

```text
Giá trị selectKey trả về
          =
Giá trị được gán vào account.id
          =
Giá trị truyền vào cột user_account.id
```

### 4.4. BEFORE không bảo đảm lần thêm sẽ thành công

Sau khi sequence đã cấp khóa, `INSERT` vẫn có thể thất bại vì dữ liệu không hợp lệ, ràng buộc duy nhất, khóa ngoại hoặc lỗi kết nối.

Trong tình huống đó:

- Đối tượng Java có thể đã có `id`.
- Dòng tương ứng có thể chưa được tạo.
- Giá trị sequence đã lấy không nên được xem là một số sẽ tự trả lại khi rollback.

Không dùng `account.getId() != null` làm bằng chứng rằng dòng đã được thêm thành công. Với `BEFORE`, khóa có thể được gán trước cả khi cơ sở dữ liệu thử ghi dòng.

## 5. AFTER: ghi trước, rồi lấy khóa của lần ghi

### 5.1. Tình huống phù hợp

`AFTER` phù hợp khi cơ sở dữ liệu sinh khóa trong quá trình thực hiện `INSERT`, sau đó cung cấp một cách lấy khóa của thao tác vừa chạy.

Câu lấy khóa phải được chọn theo đúng hệ quản trị và ngữ cảnh kết nối. Không có một câu SQL lấy “id cuối cùng” dùng đúng cho tất cả cơ sở dữ liệu.

### 5.2. Ví dụ với MySQL AUTO_INCREMENT

Schema minh họa cho MySQL:

```sql
CREATE TABLE user_account (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(120) NOT NULL
);
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.UserAccountMapper">

    <insert id="insert">
        <selectKey keyProperty="id"
                   resultType="java.lang.Long"
                   order="AFTER">
            SELECT LAST_INSERT_ID()
        </selectKey>

        INSERT INTO user_account (
            email,
            display_name
        )
        VALUES (
            #{email},
            #{displayName}
        )
    </insert>

</mapper>
```

Cột `id` không có trong danh sách ghi vì ở phương án này MySQL cấp giá trị khi `INSERT` chạy.

Đây là ví dụ cho một lần thêm một dòng thông thường. Không mở rộng nguyên giả định này sang `INSERT IGNORE`, upsert hoặc statement thêm nhiều dòng mà chưa xem lại cách MySQL báo kết quả và cung cấp khóa.

### 5.3. Ý nghĩa của cùng kết nối

`LAST_INSERT_ID()` trong MySQL gắn với ngữ cảnh kết nối. Một kết nối khác không có nghĩa vụ biết khóa của lần ghi trên kết nối trước đó.

Khi `selectKey` nằm trong mapped statement, MyBatis thực hiện bước lấy khóa theo ngữ cảnh giao dịch của thao tác đó. Đừng tự tách câu lấy khóa sang một SqlSession mới hoặc một lời gọi chạy trên kết nối độc lập rồi kỳ vọng vẫn nhận đúng giá trị.

Luồng đúng về mặt ngữ cảnh:

```text
Cùng ngữ cảnh kết nối của thao tác

INSERT user_account ...
          |
          v
SELECT LAST_INSERT_ID()
          |
          v
Gán account.id
```

Không chia sẻ một `SqlSession` cho nhiều luồng đồng thời để cố tận dụng cùng kết nối. SqlSession cần được sử dụng theo vòng đời và quy tắc luồng phù hợp của ứng dụng.

### 5.4. Vì sao không chạy câu này với BEFORE?

Nếu dùng:

```xml
<selectKey keyProperty="id"
           resultType="java.lang.Long"
           order="BEFORE">
    SELECT LAST_INSERT_ID()
</selectKey>
```

thì câu lấy khóa chạy trước lần `INSERT` hiện tại. Giá trị đọc được có thể phản ánh trạng thái trước đó của kết nối, không phải định danh mà dòng sắp được thêm sẽ nhận.

Đổi riêng `order` không biến hàm lấy khóa sau ghi thành một cơ chế cấp khóa trước ghi. Phải chọn SQL và thứ tự như một cặp thống nhất.

## 6. So sánh quyết định BEFORE và AFTER

| Câu hỏi | BEFORE | AFTER |
| --- | --- | --- |
| SQL lấy khóa chạy khi nào? | Trước SQL ghi | Sau SQL ghi |
| Khóa có sẵn cho tham số của `INSERT` không? | Có, nếu câu lấy khóa thành công | Không từ lần `selectKey` này |
| Cột id thường được ghi thế nào trong ví dụ? | Truyền `#{id}` tường minh | Để cơ sở dữ liệu tự sinh |
| Cơ chế minh họa | Oracle sequence `NEXTVAL` | MySQL `LAST_INSERT_ID()` |
| Nếu bước lấy khóa đầu tiên thất bại? | `INSERT` chưa được thực hiện | `INSERT` có thể đã thực hiện trước lỗi lấy khóa |
| Có tự commit không? | Không | Không |
| Có thể còn id trong Java sau lỗi/rollback không? | Có | Có, nếu đã gán trước khi rollback |

Quy tắc lựa chọn thực dụng:

1. Xác định ai cấp giá trị khóa: ứng dụng lấy trước hay cơ sở dữ liệu cấp khi ghi.
2. Xác định SQL lấy giá trị có ý nghĩa trước hay sau thao tác ghi.
3. Chọn `order` tương ứng.
4. Viết danh sách cột và tham số của `INSERT` phù hợp với quyết định đó.
5. Kiểm thử quan hệ giữa khóa trong đối tượng và dòng thực tế.

Không chọn `BEFORE` chỉ vì muốn có id sớm nếu cơ chế đang dùng không cấp được id trước. Cũng không chọn `AFTER` chỉ vì câu lấy khóa được đặt ở cuối XML.

## 7. keyProperty phải khớp hình dạng tham số

Các ví dụ trước dùng một JavaBean không có `@Param`, nên `keyProperty="id"` truy cập trực tiếp thuộc tính của đối tượng.

Nếu Mapper được đổi thành:

```java
import org.apache.ibatis.annotations.Param;

int insert(@Param("account") UserAccount account);
```

thì nên thể hiện đường dẫn có tên tham số một cách nhất quán:

```xml
<insert id="insert">
    <selectKey keyProperty="account.id"
               resultType="java.lang.Long"
               order="BEFORE">
        SELECT user_account_seq.NEXTVAL
        FROM dual
    </selectKey>

    INSERT INTO user_account (
        id,
        email,
        display_name
    )
    VALUES (
        #{account.id},
        #{account.email},
        #{account.displayName}
    )
</insert>
```

Đây vẫn là phương án Oracle sequence. Nếu chọn phương án MySQL `AFTER`, đường dẫn đích cũng là `account.id`, còn câu ghi tiếp tục bỏ cột identity như đã trình bày.

`order` đúng nhưng `keyProperty` sai vẫn làm hợp đồng nhận khóa thất bại. Hai cấu hình giải quyết hai vấn đề khác nhau:

```text
order       → thời điểm gán
keyProperty → vị trí gán
```

Nếu có nhiều tham số, hãy chỉ rõ đối tượng nào nhận khóa, chẳng hạn `account.id`, thay vì để một thuộc tính `id` không thể hiện chủ sở hữu.

## 8. resultType và số lượng kết quả

Câu lấy một khóa thường nên trả về một dòng, một giá trị với kiểu phù hợp:

```xml
<selectKey keyProperty="id"
           resultType="java.lang.Long"
           order="BEFORE">
    SELECT user_account_seq.NEXTVAL
    FROM dual
</selectKey>
```

Không đưa vào một truy vấn có thể trả tùy ý nhiều dòng:

```sql
SELECT id FROM user_account;
```

MyBatis kỳ vọng kết quả phục vụ phép gán khóa theo hợp đồng của `selectKey`; truy vấn không có dòng hoặc trả nhiều dòng sẽ không đáp ứng cách dùng lấy một khóa trong ví dụ. Một truy vấn trả về đúng một dòng cũng chưa chắc đúng nếu dòng đó không liên quan tới thao tác hiện tại.

Kiểu Java cần phù hợp với miền giá trị khóa. Với khóa số lớn, dùng `Long` thay vì chọn `Integer` chỉ vì dữ liệu thử nghiệm đang nhỏ. Khi khóa là UUID hoặc một kiểu khác, `resultType`, thuộc tính Java và SQL phải cùng biểu diễn được kiểu đó.

## 9. Thứ tự statement khác với giao dịch

### 9.1. Luồng nhận khóa chưa kết thúc giao dịch

Ở thực thi thông thường, phía gọi có thể nhận lại quyền điều khiển sau khi cả câu ghi lẫn bước lấy khóa hoàn tất. Giao dịch vẫn có thể tiếp tục:

```text
Mapper insert hoàn tất
        |
        v
account.id đã được gán
        |
        v
thêm địa chỉ hoặc dữ liệu liên quan
        |
        +--- thành công ---> commit
        |
        +--- thất bại ----> rollback
```

Không hiểu `AFTER` là “sau commit”. Nó có nghĩa sau câu SQL ghi trong quá trình xử lý mapped statement.

### 9.2. Nếu AFTER lấy khóa thất bại

Một tình huống có thể xảy ra:

1. `INSERT` đã được cơ sở dữ liệu thực hiện.
2. SQL trong `selectKey AFTER` bị lỗi, hoặc kết quả không phù hợp.
3. Mapper ném lỗi về phía gọi.

Ứng dụng cần xử lý lỗi theo ranh giới giao dịch đã thiết kế. Với giao dịch còn mở và cơ sở dữ liệu hỗ trợ rollback cho thao tác đó, rollback có thể hủy lần ghi. Nếu thao tác đã ở chế độ auto-commit, không được mặc định rằng chỉ vì Mapper báo lỗi mà dòng chắc chắn không tồn tại.

Vì vậy, lỗi nhận khóa cần được xem là lỗi của cả thao tác nghiệp vụ, đồng thời trạng thái dữ liệu phải được đánh giá theo cơ chế giao dịch thực tế.

### 9.3. Ví dụ SqlSession quản lý giao dịch tường minh

```java
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public Long createAccount(
    SqlSessionFactory sessionFactory,
    String email,
    String displayName
) {
    UserAccount account = new UserAccount();
    account.setEmail(email);
    account.setDisplayName(displayName);

    try (SqlSession session = sessionFactory.openSession(false)) {
        try {
            UserAccountMapper mapper =
                session.getMapper(UserAccountMapper.class);

            int affectedRows = mapper.insert(account);

            if (affectedRows != 1 || account.getId() == null) {
                throw new IllegalStateException(
                    "Không ghi được tài khoản hoặc chưa nhận được khóa"
                );
            }

            session.commit();
            return account.getId();
        } catch (RuntimeException exception) {
            session.rollback();
            throw exception;
        }
    }
}
```

Ví dụ dùng executor thông thường và một lần thêm một dòng; Mapper XML chọn phương án phù hợp với cơ sở dữ liệu. Khi tích hợp Spring Boot và giao dịch do Spring quản lý, hãy đặt ranh giới giao dịch bằng cơ chế Spring tương ứng thay vì tự commit hoặc rollback SqlSession được quản lý.

### 9.4. Đối tượng Java không tự hoàn nguyên khi rollback

Giả sử id đã được gán là `427`, sau đó tạo dữ liệu liên quan thất bại và giao dịch rollback. Thuộc tính Java vẫn có thể là `427`.

Đó là trạng thái của đối tượng trong bộ nhớ, không phải bằng chứng rằng dòng đã được lưu bền vững. Nếu tái sử dụng đối tượng để thử lại, cần xem lại chiến lược id và hợp đồng thao tác; không dùng nguyên đối tượng như thể nó chắc chắn đại diện cho một dòng đã tồn tại.

## 10. Những cách lấy khóa sai không được sửa bằng order

### 10.1. SELECT MAX(id)

```xml
<selectKey keyProperty="id"
           resultType="java.lang.Long"
           order="AFTER">
    SELECT MAX(id)
    FROM user_account
</selectKey>
```

`MAX(id)` tìm giá trị lớn nhất mà truy vấn nhìn thấy, không định danh riêng dòng do statement hiện tại thêm. Một giao dịch khác có thể thêm dòng xen vào; mô hình cô lập hoặc cách cấp khóa cũng có thể khác với giả định của người viết.

Không dùng cách này để thay thế cơ chế lấy khóa được cơ sở dữ liệu cung cấp. Việc viết `AFTER` chỉ bảo đảm câu truy vấn chạy sau, không tạo ra quan hệ đúng giữa kết quả và lần ghi.

### 10.2. Lấy khóa kế tiếp bằng MAX(id) + 1

Hai yêu cầu đồng thời có thể cùng tính một giá trị “kế tiếp”. Đây không phải cơ chế cấp khóa an toàn chỉ nhờ đặt trong `BEFORE`.

Sequence, identity hoặc chiến lược định danh của ứng dụng cần có hợp đồng cấp phát thích hợp với tính đồng thời.

### 10.3. Đổi order nhưng giữ sai hình dạng INSERT

Ví dụ lấy sequence với `BEFORE`, gán `account.id`, nhưng câu ghi lại để một identity khác sinh khóa. Giá trị trong Java và giá trị cột có thể khác nhau.

Ngược lại, chọn `AFTER` trong khi câu ghi vẫn bắt buộc `#{id}` đã có sẵn có thể khiến SQL nhận `NULL` trước khi bước lấy khóa được chạy.

Cần đọc cả cụm gồm `selectKey`, `keyProperty`, danh sách cột và các tham số ghi.

### 10.4. Trông chờ giá trị trả về là id

Với phương thức:

```java
int insert(UserAccount account);
```

giá trị trả về là thông tin số dòng tác động trong chế độ thực thi thông thường. Khóa được gán vào `account.id`. `order` không đổi ý nghĩa giá trị trả về thành định danh.

## 11. Một statement nhiều dòng và batch

### 11.1. Một lần selectKey không tự lặp theo từng phần tử

Nếu một câu `INSERT` dùng `<foreach>` để thêm nhiều dòng, không được mặc định rằng một `<selectKey>` đơn lẻ sẽ cấp hoặc trả về một khóa cho từng phần tử trong danh sách.

Một câu lấy sequence duy nhất chỉ lấy giá trị theo SQL của nó. Một hàm “khóa của lần insert” cũng không tự tạo thành danh sách khóa đã ánh xạ đúng thứ tự cho mọi đối tượng.

Với nhiều dòng, cần chọn chiến lược riêng, chẳng hạn cấp khóa cho từng đối tượng trước, dùng cơ chế generated keys được môi trường hỗ trợ hoặc thực thi từng thao tác theo cách đáp ứng yêu cầu. Không suy ra các khóa còn lại bằng phép cộng từ một khóa đầu tiên.

### 11.2. Batch executor thay đổi thời điểm statement thực sự chạy

Trong `ExecutorType.BATCH`, câu ghi có thể được xếp hàng thay vì gửi thực thi ngay tại từng lần gọi Mapper. Vì vậy:

- Với `BEFORE`, bước lấy khóa trước có thể đã chạy khi MyBatis chuẩn bị thao tác, trong khi câu ghi vẫn đang chờ batch thực thi.
- Với `AFTER`, bước xử lý khóa sau ghi gắn với lúc batch được thực thi, không thể mặc định khóa đã sẵn sàng ngay sau lời gọi xếp hàng.
- Cần quan sát dữ liệu sau `flushStatements()` theo cơ chế thực thi đang sử dụng.

Đặc biệt, một truy vấn lấy “khóa cuối cùng” theo kết nối như `LAST_INSERT_ID()` không tự phân biệt từng phần tử của một batch đã thực thi. Không xem ví dụ MySQL `AFTER` một dòng phía trên là một giải pháp tổng quát để nhận khóa cho mọi phần tử batch.

Nếu nghiệp vụ cần khóa dòng cha để tạo dòng con, hãy chọn chiến lược khóa và thứ tự thực thi có thể đáp ứng nhu cầu đó. Với sequence lấy trước, có thể có id trước khi flush nhưng vẫn chưa có dòng cha trong cơ sở dữ liệu; với khóa sinh khi ghi, phải chờ bước thực thi cần thiết.

## 12. So với useGeneratedKeys

`selectKey` không phải cách duy nhất nhận khóa trong MyBatis. Khi JDBC driver hỗ trợ generated keys phù hợp, có thể dùng:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO user_account (
        email,
        display_name
    )
    VALUES (
        #{email},
        #{displayName}
    )
</insert>
```

Đây là phương án thay thế cho chiến lược MySQL `selectKey AFTER` trong ví dụ, tùy khả năng driver và cấu hình cơ sở dữ liệu. Không đặt thêm `selectKey` vào chỉ để hy vọng hai cơ chế cùng bù lỗi cho nhau.

Khác biệt cốt lõi:

| Cách nhận khóa | Nơi khai báo cách lấy |
| --- | --- |
| `selectKey` | Người viết Mapper cung cấp SQL lấy khóa và `order` |
| `useGeneratedKeys` | MyBatis sử dụng khả năng generated keys của JDBC |

Cả hai vẫn cần một đích gán khóa đúng, chẳng hạn `keyProperty="id"` hoặc `keyProperty="account.id"`. Chọn cơ chế rõ ràng theo schema và môi trường thay vì phối hợp các cấu hình một cách ngẫu nhiên.

## 13. Cách kiểm tra một Mapper có selectKey

Khi đọc Mapper, hãy lần theo thứ tự sau:

1. Xác định hệ quản trị và cơ chế cấp khóa của bảng.
2. Đọc SQL bên trong `selectKey` và hỏi giá trị đó có ý nghĩa trước hay sau lần ghi hiện tại.
3. Đọc `order` để xác nhận thứ tự.
4. Kiểm tra `keyProperty` trỏ đúng đối tượng có thuộc tính ghi được.
5. Kiểm tra kiểu `resultType` phù hợp với thuộc tính và miền giá trị khóa.
6. Đối chiếu việc có hoặc không có cột id trong `INSERT`.
7. Xác định executor đang dùng và ranh giới commit/rollback.

Một bảng trạng thái giúp tìm lỗi nhanh hơn chỉ quan sát `id` cuối cùng:

| Tình huống | Đã có id trong Java? | Có thể kết luận dòng đã commit? |
| --- | --- | --- |
| BEFORE lấy khóa thành công, chưa chạy INSERT | Có thể có | Không |
| BEFORE lấy khóa thành công, INSERT thất bại | Có thể còn | Không |
| AFTER INSERT thành công, câu lấy khóa chưa xong | Có thể chưa | Không |
| AFTER đã gán khóa, giao dịch chưa commit | Có | Không |
| Đã gán khóa rồi giao dịch rollback | Có thể còn | Không |
| Toàn bộ giao dịch commit thành công | Theo kết quả ánh xạ | Cần dựa vào thành công của giao dịch, không chỉ giá trị id |

Đây là các trạng thái để suy luận, không phải một cơ chế tự đồng bộ lại đối tượng Java với cơ sở dữ liệu.

## 14. Bài tập thực hành

### Bài tập 1: chọn đúng thứ tự

Với từng cơ chế dưới đây, chọn `BEFORE` hoặc `AFTER` và giải thích:

1. Oracle sequence cấp một giá trị `NEXTVAL`, ứng dụng phải truyền vào cột `id`.
2. MySQL sinh `AUTO_INCREMENT` trong lần `INSERT`, sau đó đọc bằng `LAST_INSERT_ID()`.
3. Ứng dụng đã tạo UUID trước khi gọi Mapper và truyền sẵn vào đối tượng.

Với tình huống thứ ba, hãy xét xem có cần `selectKey` nữa hay không; không phải mọi id có trước khi ghi đều cần đi qua một câu SQL lấy khóa.

### Bài tập 2: phát hiện lỗi

```xml
<insert id="insert">
    <selectKey keyProperty="id"
               resultType="java.lang.Long"
               order="AFTER">
        SELECT user_account_seq.NEXTVAL
        FROM dual
    </selectKey>

    INSERT INTO user_account (id, email, display_name)
    VALUES (#{id}, #{email}, #{displayName})
</insert>
```

Giả sử đối tượng đầu vào có `id = null`, schema Oracle yêu cầu ứng dụng truyền id và không có trigger/default cấp id. Hãy chỉ ra vì sao thứ tự này không đáp ứng hợp đồng, rồi sửa thành phương án phù hợp.

### Bài tập 3: phân biệt khóa và giao dịch

Một thao tác `BEFORE` cấp id `900`, thêm tài khoản thành công, nhưng thêm địa chỉ thất bại và giao dịch rollback. Trả lời:

1. `account.getId()` có bắt buộc trở lại `null` không?
2. Có thể trả thành công cho người dùng chỉ vì id đã khác `null` không?
3. Có nên kỳ vọng lần tạo tiếp theo được cấp lại `900` không?

### Bài tập 4: kiểm thử hợp đồng với cơ sở dữ liệu thực tế

Trong môi trường thực hành của bạn:

1. Chọn đúng một cơ chế sinh khóa và Mapper tương ứng.
2. Thêm một đối tượng có email dễ nhận biết.
3. Đọc lại dòng theo id được gán và đối chiếu email.
4. Thử một lỗi ràng buộc để quan sát trạng thái đối tượng và giao dịch.
5. Nếu dùng batch, quan sát trước và sau flush thay vì áp dụng giả định của executor thông thường.

Kiểm thử chỉ xác nhận `id != null` chưa đủ: một giá trị lấy từ trạng thái kết nối cũ cũng có thể khác `null`. Cần xác nhận id đó trỏ đến đúng dữ liệu của thao tác hiện tại.

## 15. Ghi nhớ

`BEFORE` lấy và gán khóa trước câu ghi; `AFTER` lấy và gán khóa sau câu ghi. Thứ tự phải phù hợp với ý nghĩa của SQL lấy khóa và cách cột id được ghi vào bảng.

Hãy đọc `order`, `keyProperty`, câu lấy khóa và câu `INSERT` như một hợp đồng thống nhất. Khóa trong đối tượng cho biết kết quả gán ở một thời điểm; trạng thái thành công của nghiệp vụ còn phụ thuộc kết quả thực thi và giao dịch.