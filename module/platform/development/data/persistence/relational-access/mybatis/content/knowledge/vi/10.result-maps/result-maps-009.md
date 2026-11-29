# Chọn cấu trúc kết quả theo discriminator và case

Một bảng hoặc một truy vấn có thể trả các hàng thuộc nhiều loại dữ liệu. Chẳng hạn, thông điệp email có người nhận và tiêu đề, còn thông điệp SMS có số điện thoại và nội dung ngắn. Phần định danh có thể giống nhau, nhưng cấu trúc Java phù hợp cho từng hàng lại khác nhau.

Trong chương **resultMap** của MYBATIS, `discriminator` cho phép đọc một giá trị cột rồi chọn resultMap theo các nhánh `case`. Ứng dụng vẫn chủ động viết SQL; MyBatis sử dụng cấu hình kết quả tương ứng để ánh xạ từng hàng JDBC về đối tượng Java.

Bài học xây dựng một ví dụ thông điệp nhiều kênh, làm rõ cách tái sử dụng mapping trường chung, xử lý giá trị không khớp và kiểm soát kiểu trả về của mapper. Các ví dụ chính dùng JavaBean và một bảng đơn, chưa cần truy vấn phụ hoặc ánh xạ collection lồng nhau.

## 1. discriminator là quyết định về cách đọc một hàng

Có thể hình dung một quy tắc:

```text
Đọc delivery_channel
    EMAIL → tạo EmailMessageView
    SMS   → tạo SmsMessageView
    khác  → dùng cấu hình nền theo hợp đồng đã chọn
```

Dạng XML:

```xml
<discriminator column="delivery_channel"
               javaType="java.lang.String">
    <case value="EMAIL" resultMap="emailMessageMap"/>
    <case value="SMS" resultMap="smsMessageMap"/>
</discriminator>
```

`discriminator` không phải một điều kiện `WHERE`. Nó không loại bỏ hàng không khớp, không tự chạy lại truy vấn và không làm cơ sở dữ liệu trả các cột khác nhau cho từng nhánh.

SQL vẫn quyết định những hàng và cột được trả về. `discriminator` quyết định cách ánh xạ một hàng đã có trong kết quả.

## 2. Thành phần của cấu hình

| Thành phần | Vai trò |
|---|---|
| `column` trên discriminator | Cột kết quả chứa giá trị chọn nhánh |
| `javaType` trên discriminator | Kiểu Java dùng để đọc giá trị phân loại |
| `jdbcType` nếu được khai báo | Thông tin JDBC tham gia chọn cách xử lý kiểu |
| `typeHandler` nếu được khai báo | Cách đọc/chuyển đổi giá trị phân loại đặc biệt |
| `case value` | Giá trị cần khớp với kết quả phân loại |
| `case resultMap` | ResultMap được chọn khi nhánh khớp |
| `case resultType` | Dạng khai báo nội tuyến kiểu kết quả của nhánh |

Ví dụ chính dùng các resultMap có tên riêng và tham chiếu bằng `resultMap`. Cách này làm cấu hình của từng loại đối tượng dễ đọc và tái sử dụng.

Giá trị `case` trong XML là chuỗi. Việc đọc giá trị cột chịu ảnh hưởng của `javaType` và handler, sau đó MyBatis sử dụng biểu diễn của giá trị đó để tìm nhánh tương ứng. Vì vậy cần thống nhất kiểu và cách biểu diễn, không chỉ nhìn giá trị trong công cụ quản trị cơ sở dữ liệu.

## 3. Schema thực hành

Một bảng lưu thông điệp ở trạng thái chuẩn bị gửi:

```sql
CREATE TABLE message_outbox (
    outbox_id BIGINT PRIMARY KEY,
    message_code VARCHAR(40) NOT NULL,
    delivery_channel VARCHAR(16) NOT NULL,
    email_address VARCHAR(200),
    email_subject VARCHAR(200),
    phone_number VARCHAR(32),
    sms_text VARCHAR(500)
);

INSERT INTO message_outbox (
    outbox_id, message_code, delivery_channel,
    email_address, email_subject, phone_number, sms_text
)
VALUES (
    101, 'WELCOME-101', 'EMAIL',
    'an@example.test', 'Chào mừng bạn', NULL, NULL
);

INSERT INTO message_outbox (
    outbox_id, message_code, delivery_channel,
    email_address, email_subject, phone_number, sms_text
)
VALUES (
    102, 'ORDER-102', 'SMS',
    NULL, NULL, '0900000000', 'Đơn hàng của bạn đã được tiếp nhận'
);

INSERT INTO message_outbox (
    outbox_id, message_code, delivery_channel,
    email_address, email_subject, phone_number, sms_text
)
VALUES (
    103, 'NOTICE-103', 'PUSH',
    NULL, NULL, NULL, NULL
);
```

Dòng `PUSH` cố ý chưa có nhánh mapping cụ thể để quan sát hành vi không khớp. Trong ứng dụng thực tế, tập giá trị hợp lệ và các cột bắt buộc của từng kênh cần được kiểm soát bằng quy tắc dữ liệu và nghiệp vụ thích hợp.

Việc một hàng có `delivery_channel='EMAIL'` không tự bảo đảm `email_address` có giá trị. `discriminator` chọn cấu trúc; nó không kiểm tra toàn bộ tính hợp lệ của thông điệp.

## 4. Mô hình Java có kiểu nền chung

### 4.1. MessageView

```java
package example.messages;

public class MessageView {
    private Long id;
    private String code;
    private String channel;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public String getChannel() {
        return channel;
    }

    public void setChannel(String channel) {
        this.channel = channel;
    }
}
```

Lớp nền được để ở dạng có thể khởi tạo. Nhờ đó, ví dụ có thể nhận một đối tượng chung cho kênh chưa có nhánh cụ thể. Đây là một lựa chọn hợp đồng, không phải yêu cầu rằng mọi hệ thống phải chấp nhận kênh lạ.

### 4.2. EmailMessageView

```java
package example.messages;

public class EmailMessageView extends MessageView {
    private String recipient;
    private String subject;

    public String getRecipient() {
        return recipient;
    }

    public void setRecipient(String recipient) {
        this.recipient = recipient;
    }

    public String getSubject() {
        return subject;
    }

    public void setSubject(String subject) {
        this.subject = subject;
    }
}
```

### 4.3. SmsMessageView

```java
package example.messages;

public class SmsMessageView extends MessageView {
    private String phone;
    private String text;

    public String getPhone() {
        return phone;
    }

    public void setPhone(String phone) {
        this.phone = phone;
    }

    public String getText() {
        return text;
    }

    public void setText(String text) {
        this.text = text;
    }
}
```

`EmailMessageView` và `SmsMessageView` đều có thể được sử dụng qua kiểu `MessageView`. Điều đó phù hợp với một mapper trả tập kết quả đa hình.

## 5. resultMap nền chọn các resultMap con

Interface:

```java
package example.messages;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface MessageMapper {
    List<MessageView> findAll();

    MessageView findById(@Param("id") Long id);
}
```

XML mapper:

```xml
<mapper namespace="example.messages.MessageMapper">
    <resultMap id="messageBaseMap"
               type="example.messages.MessageView"
               autoMapping="false">
        <id property="id" column="outbox_id"/>
        <result property="code" column="message_code"/>
        <result property="channel" column="delivery_channel"/>

        <discriminator column="delivery_channel"
                       javaType="java.lang.String">
            <case value="EMAIL" resultMap="emailMessageMap"/>
            <case value="SMS" resultMap="smsMessageMap"/>
        </discriminator>
    </resultMap>

    <resultMap id="emailMessageMap"
               type="example.messages.EmailMessageView"
               extends="messageBaseMap"
               autoMapping="false">
        <result property="recipient" column="email_address"/>
        <result property="subject" column="email_subject"/>
    </resultMap>

    <resultMap id="smsMessageMap"
               type="example.messages.SmsMessageView"
               extends="messageBaseMap"
               autoMapping="false">
        <result property="phone" column="phone_number"/>
        <result property="text" column="sms_text"/>
    </resultMap>

    <select id="findAll" resultMap="messageBaseMap">
        SELECT
            outbox_id,
            message_code,
            delivery_channel,
            email_address,
            email_subject,
            phone_number,
            sms_text
        FROM message_outbox
        ORDER BY outbox_id
    </select>

    <select id="findById" resultMap="messageBaseMap">
        SELECT
            outbox_id,
            message_code,
            delivery_channel,
            email_address,
            email_subject,
            phone_number,
            sms_text
        FROM message_outbox
        WHERE outbox_id = #{id}
    </select>
</mapper>
```

Đặt discriminator sau các mapping thuộc tính trong resultMap theo cấu trúc XML MyBatis. Cấu hình dùng `autoMapping="false"` tại từng resultMap để các trường được nhận đều có nguồn khai báo rõ.

### Tại sao các nhánh có extends?

Một `case` tham chiếu một resultMap riêng sẽ chọn chính cấu hình đó để ánh xạ hàng. Không nên mặc định cấu hình ngoài đã chọn nhánh thì mọi mapping thuộc tính ở ngoài sẽ tự được ghép vào resultMap riêng ấy.

`extends="messageBaseMap"` làm rõ rằng các trường `id`, `code`, `channel` được dùng lại ở từng loại. Mapping con bổ sung các trường riêng của email hoặc SMS.

Kế thừa cấu hình mapping và kế thừa lớp Java là hai việc riêng. Trong ví dụ, cả hai cùng được khai báo để kiểu và dữ liệu đều tương thích.

## 6. Một hàng được xử lý theo luồng nào?

Với hàng có ID `101`:

```text
delivery_channel = EMAIL
    → chọn emailMessageMap
    → tạo EmailMessageView
    → gán id, code, channel từ mapping chung
    → gán recipient, subject từ mapping riêng
```

Với hàng có ID `102`:

```text
delivery_channel = SMS
    → chọn smsMessageMap
    → tạo SmsMessageView
    → gán id, code, channel từ mapping chung
    → gán phone, text từ mapping riêng
```

Không có một lượt tạo `MessageView` rồi đổi lớp của đối tượng Java đang tồn tại. ResultMap được chọn quyết định cách tạo và điền đối tượng phù hợp cho hàng đó.

Cũng không có một câu SQL phụ chỉ vì xuất hiện hai nhánh `case`. Số truy vấn tăng hay không còn phụ thuộc những mapping khác như truy vấn con; riêng việc chọn nhánh này không yêu cầu truy vấn lại.

## 7. Giá trị không khớp và kiểu nền

Với hàng `PUSH`, không có `case value="PUSH"`. MyBatis tiếp tục dùng cấu hình không được chuyển sang một nhánh phù hợp, ở đây là `messageBaseMap`.

Kết quả ví dụ là:

```text
MessageView {
    id      = 103
    code    = NOTICE-103
    channel = PUSH
}
```

Các trường chung vẫn có mapping rõ ràng. Không có một lớp `PushMessageView` được tạo tự động.

### Không có cú pháp default theo kiểu switch Java

Một nhánh như:

```xml
<case value="DEFAULT" resultMap="someMap"/>
```

chỉ khớp giá trị thực sự có biểu diễn `DEFAULT`. Nó không tự trở thành nhánh cho mọi giá trị còn lại.

Nếu cần một cấu trúc chung khi không khớp, hãy thiết kế resultMap nền thích hợp. Nếu cần từ chối dữ liệu lạ, hãy thêm quy tắc kiểm tra tại cơ sở dữ liệu hoặc tầng ứng dụng, thay vì mặc định discriminator sẽ ném lỗi cho mọi kênh chưa biết.

### Khi lớp nền là abstract hoặc interface

Có thể xây dựng mô hình với một kiểu nền không được khởi tạo trực tiếp nếu mọi hàng hợp lệ đều chọn được một kiểu cụ thể. Nhưng khi xuất hiện giá trị lạ hoặc NULL dẫn tới không chọn được nhánh thích hợp, kiểu nền không tạo được đối tượng có thể làm mapping thất bại.

Vì vậy, cần xác định chiến lược trước: chấp nhận một đối tượng chung, ánh xạ rõ một loại khác, hay từ chối dữ liệu không hợp lệ.

### NULL khác lỗi chuyển kiểu

Một giá trị discriminator NULL có thể không khớp các nhánh đã khai báo và đi theo hành vi không khớp. Còn nếu cấu hình cố đọc chữ `EMAIL` thành một kiểu số, lỗi chuyển kiểu có thể xảy ra trước khi có quyết định nhánh.

Không coi mọi vấn đề dữ liệu đều có thể được xử lý bằng việc để trống một `case`.

## 8. Giữ giá trị case và kiểu đọc nhất quán

Với `javaType="java.lang.String"`, cần thống nhất các mã như:

```text
EMAIL
SMS
PUSH
```

Các giá trị `email`, `EMAIL ` hoặc một mã đã đổi tên không tự bảo đảm khớp `EMAIL`. Việc so khớp sau khi đọc không phải một câu SQL có thể dựa vào collation để tự bỏ qua mọi khác biệt.

Nếu dữ liệu cần chuẩn hóa, nên xác định quy tắc đó rõ ở nơi ghi, trong SQL hoặc một handler phù hợp. Không thay đổi dữ liệu ngầm chỉ để làm một nhánh trông như đã hoạt động.

Với cột mã số, có thể khai báo kiểu Java số tương ứng và các `case value="1"`, `case value="2"`. Cần hiểu giá trị sau khi handler đọc sẽ có biểu diễn nào; không dùng một định dạng có thêm ký hiệu tùy ý nếu kiểu đọc không tạo ra định dạng đó.

Trong mọi trường hợp, chọn một cột discriminator có ngữ nghĩa ổn định. Nếu đổi thuật ngữ nghiệp vụ, cần xem đồng thời dữ liệu lưu và các nhánh mapping đang sử dụng.

## 9. Alias và cột phân loại được tính từ SQL

`column` của discriminator cũng tuân theo hợp đồng cột kết quả như mapping thuộc tính.

Nếu SQL trả:

```sql
SELECT
    outbox_id,
    delivery_channel AS channel_key
FROM message_outbox;
```

thì discriminator tương ứng cần đọc `channel_key` theo cấu hình dùng nhãn cột thông thường. Giữ `column="delivery_channel"` trong khi kết quả chỉ có alias khác có thể làm việc đọc không đúng.

Không bắt buộc lớp Java phải có một thuộc tính mang đúng tên cột discriminator. MyBatis đọc cột để chọn mapping; việc có ánh xạ giá trị đó vào một thuộc tính như `channel` hay không là quyết định riêng.

Nếu quyết định cấu trúc phụ thuộc nhiều điều kiện, SQL có thể tính một nhãn phân loại duy nhất bằng `CASE` và trả alias rõ ràng, rồi discriminator đọc alias ấy. Tuy nhiên, cần giữ quy tắc phân loại nhất quán với ý nghĩa dữ liệu và tránh chọn một loại chỉ vì một cột tình cờ đang NULL.

Một discriminator không thay thế một bộ quy tắc nghiệp vụ nhiều bước. Nó nên biểu diễn một quyết định hình dạng kết quả có thể giải thích được bằng giá trị cột đang đọc.

## 10. Dạng case khai báo nội tuyến

Ngoài tham chiếu resultMap có tên, có thể mô tả một nhánh nội tuyến bằng `resultType` và các mapping riêng:

```xml
<case value="EMAIL" resultType="example.messages.EmailMessageView">
    <result property="recipient" column="email_address"/>
    <result property="subject" column="email_subject"/>
</case>
```

Đoạn này được đặt trong discriminator của một resultMap phù hợp, không phải một phần tử độc lập ở cấp mapper. Cấu trúc nội tuyến được MyBatis xây dựng thành mapping nhánh từ ngữ cảnh khai báo và các trường bổ sung.

Dạng này có thể thuận tiện khi nhánh ngắn, chỉ dùng một nơi. Khi một loại có nhiều trường hoặc cần tái sử dụng, resultMap có định danh riêng giúp theo dõi hợp đồng rõ hơn.

Không khai báo cả `resultMap` và `resultType` trên cùng một nhánh với mong muốn chúng tự bổ sung cho nhau. Chọn cách tham chiếu hoặc khai báo nội tuyến phù hợp và xác minh đầy đủ những trường chung, trường riêng mà nhánh phải nhận.

## 11. Gọi mapper và sử dụng kết quả đa hình

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và mapper XML đã đăng ký:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    MessageMapper mapper = session.getMapper(MessageMapper.class);
    java.util.List<MessageView> messages = mapper.findAll();

    for (MessageView message : messages) {
        if (message instanceof EmailMessageView) {
            EmailMessageView email = (EmailMessageView) message;
            System.out.println(email.getCode() + ": " + email.getRecipient());
        } else if (message instanceof SmsMessageView) {
            SmsMessageView sms = (SmsMessageView) message;
            System.out.println(sms.getCode() + ": " + sms.getPhone());
        } else {
            System.out.println("Kênh chưa có cấu trúc riêng: " + message.getChannel());
        }
    }
}
```

`List<MessageView>` diễn đạt kiểu nền chung. Mỗi phần tử có thể mang lớp cụ thể khác nhau.

Không khai báo một phương thức có khả năng nhận cả EMAIL lẫn SMS thành `EmailMessageView` rồi ép mọi kết quả về lớp email. Nếu một truy vấn chỉ được phép trả email, điều kiện và hợp đồng mapper cần thể hiện điều đó rõ ràng.

Trong ứng dụng lớn, hành vi xử lý từng loại còn có thể được tổ chức bằng đa hình, visitor hoặc một bộ xử lý phù hợp. Điều đó là thiết kế tầng nghiệp vụ; discriminator chỉ chịu trách nhiệm chọn cấu hình kết quả.

## 12. Discriminator trong kết quả join cần thêm định danh rõ ràng

Khi dùng với association hoặc collection, cần tiếp tục giữ các yêu cầu của resultMap lồng nhau:

- Các cột có alias không mơ hồ.
- Mỗi loại có các mapping định danh phù hợp.
- Các mapping chung được dùng lại một cách tường minh.
- SQL cung cấp đủ cột mà nhánh được chọn cần đọc.
- Giá trị phân loại của cùng một thực thể ổn định giữa các hàng join tương ứng.

Một join có thể lặp dữ liệu thông điệp qua nhiều hàng. Chọn đúng lớp con không tự bảo đảm collection được gộp đúng nếu các `<id>` hoặc nhãn cột còn sai.

Không để một cột `type` của bảng khác vô tình được dùng làm discriminator vì nhiều cột cùng nhãn. Khi truy vấn phức tạp hơn, tên như `message_channel` hoặc prefix theo đối tượng giúp hợp đồng nguồn dữ liệu rõ hơn.

## 13. Những lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Mọi hàng đều trở thành kiểu nền | Giá trị cột, kiểu đọc, alias và các `case value` có khớp không |
| Nhánh đúng nhưng ID hoặc mã bị thiếu | ResultMap riêng đã nhận các mapping chung bằng extends hoặc khai báo rõ chưa |
| Kênh lạ gây lỗi khởi tạo | Kiểu nền có tạo được đối tượng không; chiến lược cho giá trị không khớp là gì |
| Lỗi trước khi chọn nhánh | `javaType` hoặc handler có đọc được giá trị discriminator thực tế không |
| Nhánh được chọn nhưng trường riêng NULL | SQL có trả cột cần thiết không; dữ liệu có thật sự phù hợp loại đã chọn không |
| Đổi alias rồi phân loại sai hoặc lỗi | `column` của discriminator có được cập nhật không |
| Kết quả đúng lớp nhưng bị ép kiểu sai ở tầng gọi | Kiểu trả về và cách xử lý có hỗ trợ toàn bộ tập lớp có thể xuất hiện không |
| Join tạo đối tượng sai hoặc thiếu phần tử | Mapping định danh, alias và cấu trúc quan hệ có đúng không |

Không kết luận cấu hình đã đúng chỉ từ việc lớp cụ thể có tên mong muốn. Cần kiểm tra ID, trường chung, trường riêng và giá trị phân loại cho từng nhánh.

## 14. Bài tập thực hành

Với schema và mapper của bài:

1. Đọc ba hàng mẫu bằng `findAll`; ghi nhận lớp cụ thể của từng phần tử và các trường được điền.
2. Đọc riêng ID `101` và `102`; đối chiếu các mapping chung với mapping email/SMS.
3. Phân tích vì sao hàng `103` không bị loại khỏi danh sách dù không có `case value="PUSH"`.
4. Trong một cấu hình thực hành riêng, bỏ `extends` khỏi một resultMap nhánh và xác định những mapping chung nào không còn được khai báo cho nhánh đó.
5. Thử một mã khác cách viết như `email` và chọn chính sách chuẩn hóa hoặc từ chối phù hợp.
6. Đổi nhãn cột discriminator bằng alias và cập nhật cấu hình; chỉ ra vì sao việc đổi nhãn không tự đổi thuộc tính Java.
7. Thiết kế thêm một kênh mới: kiểu Java, các cột cần đọc, resultMap và case tương ứng, cùng hành vi khi dữ liệu thiếu trường bắt buộc.

Một cấu hình discriminator rõ ràng cần có giá trị phân loại ổn định, các nhánh ánh xạ đầy đủ và chiến lược cho trường hợp không khớp. SQL vẫn quyết định dữ liệu được cung cấp; resultMap của từng nhánh quyết định cách dữ liệu đó trở thành cấu trúc Java mà tầng gọi có thể sử dụng đúng kiểu.