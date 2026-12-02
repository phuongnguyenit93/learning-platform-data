# Cursor hoặc quan hệ tải lười được dùng sau khi đóng tài nguyên

Một method mapper trả về được đối tượng không có nghĩa là mọi dữ liệu bên trong đã được đọc xong. `Cursor` còn đọc các hàng tiếp theo từ JDBC; một quan hệ lazy có thể chưa chạy truy vấn phụ cho đến khi getter được gọi. Nếu tài nguyên hoặc ngữ cảnh giao dịch đã kết thúc, việc sử dụng chúng ở tầng gọi bên ngoài có thể thất bại hoặc thực hiện truy vấn trong một ngữ cảnh khác với dự kiến.

Bài học thuộc chương **Chẩn đoán lỗi** của module **MYBATIS**. Mục tiêu là phân biệt vòng đời cursor với cơ chế lazy loading, nhận diện điểm đóng `SqlSession`, và thiết kế việc đọc dữ liệu sao cho SQL, ánh xạ kết quả và giao dịch có phạm vi rõ ràng trong Java và Spring Boot.

## 1. Không phải mọi kết quả mapper có cùng vòng đời

| Kết quả | Điều gì thường đã xảy ra khi method trả về? | Điều gì có thể còn chờ? |
| --- | --- | --- |
| `List<UserRow>` với mapping không lazy | Các hàng của truy vấn đã được đọc và ánh xạ | Công việc của ứng dụng trên dữ liệu đã có |
| `Cursor<UserRow>` | Có một cursor để duyệt kết quả | Đọc thêm hàng từ ResultSet |
| Đối tượng có nested select lazy | Đối tượng gốc đã được tạo | Truy vấn quan hệ khi bị kích hoạt |
| DTO đã được tạo đầy đủ | Dữ liệu cần cho DTO đã được sao chép | Không cần tải quan hệ nếu DTO không giữ proxy/cursor |

Một `List` vẫn có thể chứa đối tượng có quan hệ lazy. Việc materialize danh sách ngoài không tự materialize mọi quan hệ bên trong.

Cũng cần tách hai vấn đề:

- **Cursor** phụ thuộc trực tiếp tài nguyên JDBC còn sống để tiếp tục duyệt.
- **Lazy relation** phụ thuộc bộ nạp dữ liệu trì hoãn. Trong một số điều kiện, MyBatis có thể mở executor và giao dịch mới để tải sau khi executor ban đầu đóng; điều đó không bảo đảm giữ nguyên ngữ cảnh cũ.

Do đó, không áp dụng máy móc kết luận “đóng session thì mọi getter lazy chắc chắn ném lỗi”. Với lazy loading, có cả trường hợp lỗi lẫn trường hợp truy vấn âm thầm chạy ở ngữ cảnh khác.

## 2. Vòng đời của Cursor

Cursor MyBatis triển khai `Iterable` và có thể đóng qua `close()`. Nó cho phép ứng dụng tiêu thụ kết quả theo tiến độ duyệt thay vì nhận toàn bộ thành một danh sách ngay từ đầu.

Các tài nguyên liên quan thường gồm:

```text
SqlSession
  -> Executor
     -> JDBC Connection / Statement
        -> ResultSet
           -> Cursor đang duyệt
```

Đóng session hoặc tài nguyên bên dưới có thể làm cursor không thể đọc tiếp. Đóng cursor cũng giải phóng các tài nguyên đọc gắn với nó theo cơ chế của implementation.

Các thông báo có thể gặp, tùy phiên bản và driver:

```text
A Cursor is already closed.
```

```text
ResultSet is closed
```

```text
Statement is closed
```

Nếu toàn bộ dữ liệu đã được sao chép thành DTO độc lập trước khi đóng tài nguyên, việc dùng các DTO đó không còn là duyệt cursor. Hai trường hợp cần được phân biệt khi đọc code.

### Trạng thái cursor không thay cho thiết kế vòng đời

`Cursor` có các phương thức `isOpen()`, `isConsumed()` và `getCurrentIndex()`. Chúng hữu ích để quan sát nhưng không phải cách “giữ sống” tài nguyên.

Đặc biệt, với implementation mặc định, cursor mới tạo có thể chưa ở trạng thái đang mở đọc cho đến khi bắt đầu duyệt. Vì vậy, `isOpen() == false` ngay sau khi tạo không tự chứng minh session đã bị đóng. Cần xét cả thời điểm và trạng thái tiêu thụ.

Cursor cũng không phải collection có thể lặp lại tùy ý. Một số implementation chỉ cho một iterator; lỗi “không thể mở nhiều iterator” là vấn đề sử dụng cursor, khác với lỗi tài nguyên bị đóng.

## 3. Mẫu sai: trả cursor ra ngoài try-with-resources

```java
public Cursor<UserRow> openUsers(long tenantId) {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        return session.getMapper(UserMapper.class).scan(tenantId);
    }
}
```

Dù câu lệnh `return` nằm trong block, Java vẫn thực thi việc đóng `session` trước khi trả quyền điều khiển cho caller. Caller nhận một cursor nhưng không còn được bảo đảm có tài nguyên để duyệt.

```java
try (Cursor<UserRow> users = service.openUsers(tenantId)) {
    for (UserRow user : users) {
        export(user);
    }
}
```

Đặt `try` quanh cursor ở caller chỉ giúp đóng cursor. Nó không mở lại session đã đóng trong `openUsers`.

Quy tắc cần nhớ là **phạm vi tạo tài nguyên phải bao trùm toàn bộ quá trình tiêu thụ phụ thuộc tài nguyên đó**.

## 4. Cách đúng với MyBatis thuần: tạo và duyệt trong cùng phạm vi

Mapper:

```java
package com.example.user;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface UserMapper {
    Cursor<UserRow> scan(@Param("tenantId") long tenantId);
}
```

XML minh họa:

```xml
<select id="scan"
        resultType="com.example.user.UserRow"
        fetchSize="200"
        resultSetType="FORWARD_ONLY">
  SELECT id, display_name AS displayName
  FROM app_user
  WHERE tenant_id = #{tenantId}
  ORDER BY id
</select>
```

Giả định `UserRow` có thuộc tính `id`, `displayName` cùng đường ánh xạ phù hợp. `fetchSize` là gợi ý cho driver; nó không tự bảo đảm driver truyền từng nhóm hàng hay bộ nhớ luôn bị chặn ở đúng 200 hàng. Cách streaming thực tế phụ thuộc database, JDBC driver và cấu hình kết nối/giao dịch.

Tiêu thụ:

```java
public long processUsers(long tenantId, Consumer<UserRow> consumer) {
    long count = 0;

    try (SqlSession session = sqlSessionFactory.openSession();
         Cursor<UserRow> users = session.getMapper(UserMapper.class)
             .scan(tenantId)) {

        for (UserRow user : users) {
            consumer.accept(user);
            count++;
        }
    }
    return count;
}
```

Ví dụ dùng `java.util.function.Consumer`, `org.apache.ibatis.session.SqlSession` và `org.apache.ibatis.cursor.Cursor`. `sqlSessionFactory` là dependency đã được cung cấp cho lớp.

Các resource được đóng theo thứ tự ngược: cursor trước, session sau. Khi consumer ném lỗi hoặc vòng lặp kết thúc sớm, block vẫn đóng tài nguyên.

Consumer được gọi ngay trong phạm vi đó. Nếu consumer chỉ đẩy đối tượng có lazy relation vào một hàng đợi để xử lý sau, phần việc trì hoãn vẫn có thể vượt khỏi vòng đời dự kiến; khi cần chuyển dữ liệu, hãy chuyển DTO đã có đủ giá trị.

## 5. Spring Boot: giao dịch phải bao trùm cả vòng lặp

Khi mapper chạy qua MyBatis-Spring mà không có giao dịch bao ngoài phù hợp, session cho lời gọi mapper có thể được đóng sau khi lời gọi hoàn tất. Trả `Cursor` về rồi mới duyệt ở service hoặc controller là một nguồn lỗi phổ biến.

Một mẫu phù hợp là đặt toàn bộ việc duyệt trong method service có giao dịch:

```java
@Service
public class UserExportService {
    private final UserMapper userMapper;

    public UserExportService(UserMapper userMapper) {
        this.userMapper = userMapper;
    }

    @Transactional(readOnly = true)
    public long processUsers(long tenantId, Consumer<UserRow> consumer) {
        long count = 0;
        try (Cursor<UserRow> users = userMapper.scan(tenantId)) {
            for (UserRow user : users) {
                consumer.accept(user);
                count++;
            }
        }
        return count;
    }
}
```

Các annotation thuộc Spring; các kiểu còn lại tương ứng ví dụ trước. Mẫu này giả định mapper, `SqlSessionFactory`, datasource và transaction manager được nối đúng với nhau theo cấu hình MyBatis-Spring.

Ba điều kiện cần kiểm tra:

1. Method thực sự chạy qua cơ chế quản lý giao dịch của Spring, thường là lời gọi qua bean proxy.
2. Việc duyệt diễn ra cùng luồng và trước khi method giao dịch kết thúc.
3. Transaction manager quản lý đúng datasource mà factory của mapper sử dụng.

Trong cơ chế proxy thông thường, tự gọi một method `@Transactional` từ method khác trên cùng instance không kích hoạt advice giao dịch như lời gọi từ ngoài proxy. Không chỉ nhìn annotation để kết luận giao dịch đã có hiệu lực.

Không tự đóng `SqlSessionTemplate` hoặc tự quản lý commit của session do Spring quản lý. Nếu đang dùng cấu hình chuẩn MyBatis-Spring, để transaction manager quản lý session/giao dịch và chỉ đóng cursor theo phạm vi tiêu thụ.

### Gắn @Transactional vào method trả cursor vẫn chưa đủ

```java
@Transactional(readOnly = true)
public Cursor<UserRow> openUsers(long tenantId) {
    return userMapper.scan(tenantId);
}
```

Nếu chính method này là ranh giới giao dịch và caller chỉ bắt đầu duyệt sau khi method trả về, giao dịch đã kết thúc. Annotation giữ tài nguyên cho phần thực thi trong method, không kéo dài tự động đến hết vòng lặp của caller.

Nếu có một giao dịch bao ngoài thực sự đang hoạt động và bao trùm caller, hành vi có thể khác. Cần đọc toàn bộ ranh giới giao dịch thực tế thay vì kết luận từ riêng một method.

## 6. Stream, HTTP streaming và tác vụ bất đồng bộ

Các API trì hoãn thường che thời điểm dữ liệu thực sự được đọc:

```java
@Transactional(readOnly = true)
public Stream<UserRow> streamUsers(long tenantId) {
    // Trả về stream trì hoãn dựa trên cursor.
    return createStreamFromCursor(userMapper.scan(tenantId));
}
```

`createStreamFromCursor` chỉ là tên minh họa cho code chuyển đổi, không phải API có sẵn của MyBatis. Terminal operation của stream có thể chạy sau khi method đã trả về. Tài nguyên chưa được bảo vệ chỉ vì code tạo stream nằm trong giao dịch.

Tương tự, callback xuất HTTP có thể chạy ở luồng khác hoặc sau khi controller/service trả về. Trong Spring với transaction manager dựa trên luồng, giao dịch không tự đi theo đối tượng được chuyển sang luồng mới.

Thiết kế cần đặt việc mở session/giao dịch và tiêu thụ cursor bên trong tác vụ thực sự đọc dữ liệu. Với tác vụ bất đồng bộ, tác vụ đó phải có phạm vi tài nguyên riêng; không chia sẻ một `SqlSession` thuần hoặc một cursor đang duyệt giữa các luồng.

Cũng không nên giữ kết nối database mở chỉ để chờ client tải chậm trong thời gian dài. Với xuất dữ liệu lớn, có thể đọc theo trang hoặc keyset, tạo tệp theo tác vụ nền rồi phục vụ tệp, tùy yêu cầu nhất quán và kích thước dữ liệu.

## 7. Lazy loading: truy vấn quan hệ được trì hoãn

Ví dụ nested select:

```xml
<resultMap id="userWithOrders" type="com.example.user.User">
  <id property="id" column="id"/>
  <result property="displayName" column="display_name"/>
  <collection property="orders"
              ofType="com.example.order.Order"
              column="id"
              select="com.example.order.OrderMapper.findByUserId"
              fetchType="lazy"/>
</resultMap>
```

Trong ví dụ, lớp `User` có thuộc tính `orders` phù hợp. Khi MyBatis dùng lazy loading cho mapping này, danh sách đơn hàng có thể chưa được tải ngay cùng truy vấn người dùng.

```java
User user = userMapper.findWithOrders(id);
// Một lần truy cập phù hợp có thể kích hoạt nested select.
List<Order> orders = user.getOrders();
```

Việc truy vấn bị kích hoạt còn phụ thuộc cấu hình proxy, `lazyLoadingEnabled`, `aggressiveLazyLoading`, `lazyLoadTriggerMethods` và mapping cụ thể. Không giả định chỉ duy nhất `getOrders()` có thể kích hoạt tải. Serializer, debugger, `toString()`, `equals()` hoặc code logging cũng có thể chạm vào cơ chế proxy tùy cấu hình.

Do đó, thời điểm getter được gọi trong mã nghiệp vụ chưa chắc là thời điểm đầu tiên quan hệ được tải.

## 8. Lazy loading sau khi đóng session: có thể lỗi hoặc mở ngữ cảnh mới

MyBatis có cơ chế bộ nạp kết quả trì hoãn. Khi executor ban đầu đã đóng, hoặc việc tải diễn ra ở luồng khác trong những điều kiện liên quan, bộ nạp có thể tạo executor mới dựa trên cấu hình environment, datasource và transaction factory để chạy truy vấn.

Hệ quả quan trọng:

- Không phải mọi lần truy cập lazy ngoài session đều ném lỗi đóng kết nối.
- Một lần truy cập thành công không chứng minh nó nằm trong giao dịch ban đầu.
- Kết nối, snapshot dữ liệu, cache và ngữ cảnh định tuyến datasource có thể khác.
- Việc tải có thể thất bại nếu không có môi trường/datasource thích hợp hoặc ngữ cảnh cần thiết không còn.

Ví dụ nghiệp vụ:

1. Trong giao dịch A, đọc thông tin người dùng.
2. Giao dịch A kết thúc.
3. Một giao dịch khác thay đổi đơn hàng.
4. Khi serialize phản hồi, truy vấn lazy mới đọc danh sách đơn hàng.

Phản hồi có thể kết hợp thông tin người dùng từ thời điểm trước và đơn hàng từ thời điểm sau. Không có exception vẫn có thể có vấn đề nhất quán.

Nếu datasource được định tuyến theo tenant hoặc thông tin gắn với request/luồng, việc tải muộn còn cần được kiểm tra đặc biệt về ngữ cảnh thực tế. Không dựa vào proxy để ngầm tái tạo mọi thông tin của lần đọc đầu.

Hãy coi lazy loading là cơ chế có truy vấn trì hoãn cần quản lý, không phải bảo đảm dữ liệu đã được đóng gói độc lập trong một POJO.

## 9. Chuẩn bị dữ liệu trước khi rời phạm vi truy cập

### 9.1. Tạo DTO đầy đủ trong service

```java
@Transactional(readOnly = true)
public UserDetailsDto getDetails(long id) {
    User user = userMapper.findWithOrders(id);
    if (user == null) {
        throw new UserNotFoundException(id);
    }

    List<OrderDto> orders = user.getOrders().stream()
        .map(order -> new OrderDto(order.getId(), order.getTotal()))
        .toList();

    return new UserDetailsDto(
        user.getId(), user.getDisplayName(), orders
    );
}
```

Các DTO và ngoại lệ ở đây là kiểu của ứng dụng. Giả định mapping trả collection không null theo hợp đồng hoặc ứng dụng đã xử lý trường hợp null phù hợp.

Việc tạo DTO xảy ra trong phạm vi giao dịch và sao chép các giá trị cần thiết. DTO không giữ `Cursor`, proxy lazy hoặc đối tượng con còn quan hệ trì hoãn mà phản hồi sẽ dùng sau.

Đừng chỉ gọi một getter để “khởi tạo” rồi trả cả đồ thị đối tượng nếu serializer còn duyệt thêm nhiều quan hệ chưa được tải.

### 9.2. Chọn chiến lược truy vấn theo use case

| Nhu cầu | Lựa chọn có thể phù hợp |
| --- | --- |
| Một đối tượng nhỏ cần đủ quan hệ | Tải quan hệ có chủ đích trong service |
| Danh sách cần cùng một quan hệ cho nhiều phần tử | Truy vấn gom theo tập id hoặc JOIN phù hợp |
| Chỉ cần một vài cột cho API | Mapper trả DTO trực tiếp |
| Duyệt tập dữ liệu lớn | Cursor trong phạm vi tài nguyên, hoặc đọc theo trang/keyset |
| Phản hồi không cần quan hệ | DTO bỏ quan hệ đó |

Đổi mọi quan hệ sang eager có thể làm hết truy vấn muộn nhưng tạo N+1, tăng số hàng JOIN hoặc tăng bộ nhớ. Cần chọn theo hợp đồng dữ liệu và số lượng truy vấn thực tế.

Với cursor chứa đối tượng có lazy relation, truy cập quan hệ trong vòng lặp có thể phát sinh truy vấn phụ khi ResultSet chính còn mở. Khả năng thực thi nhiều statement trên cùng kết nối trong tình huống đó phụ thuộc driver/database; đồng thời dễ tạo N+1. Ưu tiên projection, truy vấn gom hoặc thiết kế luồng đọc phù hợp thay vì mặc định mô hình này luôn hoạt động tốt.

## 10. Cách chẩn đoán một lỗi sau khi method trả về

### Bước 1: Xác định đối tượng nào còn trì hoãn công việc

Đó là cursor, stream bọc cursor, bean có lazy relation hay callback? Đừng chỉ nhìn kiểu trả về là `List` hoặc một class DTO có tên quen thuộc; kiểm tra nội dung và mapping.

### Bước 2: Vẽ mốc tạo, đóng và sử dụng

```text
t0: mở session / bắt đầu giao dịch
 t1: gọi mapper, nhận cursor hoặc đối tượng có lazy relation
 t2: method trả về, tài nguyên/giao dịch kết thúc
 t3: caller duyệt cursor hoặc serializer gọi getter
```

Nếu công việc phụ thuộc tài nguyên xảy ra ở `t3`, cần xác định cách nó còn truy cập dữ liệu. Với cursor, session cũ thường không còn sử dụng được. Với lazy relation, kiểm tra có truy vấn mới ở ngữ cảnh khác hay không.

### Bước 3: Đọc chuỗi nguyên nhân

Phân biệt:

- Cursor đã đóng.
- ResultSet/statement/connection đã đóng.
- Lỗi tạo executor hoặc lấy kết nối cho lazy load.
- Lỗi SQL của nested select, dù vòng đời tài nguyên vẫn đúng.
- Lỗi mapping khi đọc hàng, không phải lỗi session.

Không quy mọi ngoại lệ xuất hiện lúc `getOrders()` thành lỗi đóng session. Getter có thể chỉ là nơi một câu SQL sai được kích hoạt.

### Bước 4: Xác nhận giao dịch và luồng thực tế

Ghi nhận trace id, tên tác vụ, tên luồng, datasource/factory và mốc begin/end ở mức log phù hợp. Kiểm tra lời gọi có qua proxy và callback có bị trì hoãn hoặc chuyển luồng hay không.

Có thể quan sát trạng thái giao dịch Spring qua API hỗ trợ chẩn đoán, nhưng một cờ “có giao dịch” chưa đủ chứng minh đúng datasource. Cần đối chiếu cấu hình nhiều datasource nếu ứng dụng sử dụng chúng.

### Bước 5: Sửa phạm vi rồi xác minh dữ liệu

Di chuyển phần tiêu thụ vào phạm vi tài nguyên, hoặc materialize dữ liệu cần thiết trước khi ra ngoài. Sau đó kiểm tra số truy vấn, số hàng, dữ liệu và thời gian giữ kết nối. Việc không còn exception chưa đủ nếu bản sửa tạo N+1 hoặc giữ kết nối quá lâu.

## 11. Kiểm thử vòng đời một cách có ý nghĩa

Một bộ kiểm thử phù hợp nên bao phủ các trường hợp sau:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Duyệt cursor trong session | Đọc đủ dữ liệu và đóng tài nguyên |
| Dừng vòng lặp sớm | Cursor và session vẫn được đóng |
| Consumer ném lỗi | Không rò kết nối, lỗi được truyền đúng |
| Method Spring bao cả vòng lặp | Giao dịch tồn tại trong lúc duyệt |
| Method chỉ trả cursor | Phát hiện thiết kế vượt ranh giới tài nguyên |
| Serialize DTO ngoài service | Không phát sinh truy vấn lazy ngoài ý muốn |
| Chuyển tác vụ sang luồng khác | Tác vụ tự có phạm vi tài nguyên đúng |
| Dữ liệu lớn | Bộ nhớ và thời gian giữ kết nối phù hợp với driver thực tế |

Với lazy loading, kiểm thử nên quan sát SQL hoặc bộ đếm truy vấn để biết lúc nào truy vấn quan hệ chạy. Không chỉ kiểm tra “getter không ném lỗi”, vì nó có thể đã mở một truy vấn mới ngoài giao dịch mong muốn.

Cẩn thận với test được bọc sẵn trong `@Transactional`: giao dịch của test có thể sống đến sau lời gọi service, che mất lỗi mà production gặp khi service trả về. Thiết kế test phải tái hiện đúng thời điểm kết thúc giao dịch trước khi caller hoặc serializer sử dụng kết quả.

Tương tự, debugger có thể vô tình kích hoạt lazy load khi hiển thị đối tượng. Khi kiểm chứng thời điểm tải, dựa vào quan sát SQL và code kiểm thử có kiểm soát thay vì chỉ nhìn cửa sổ biến.

## 12. Những cách sửa thường làm lệch vấn đề

- Giữ session mở tùy ý đến cuối request mà không xác định ai đóng và lúc nào.
- Trả cursor từ method giao dịch rồi giả định annotation đi theo cursor.
- Chuyển cursor hoặc session thuần sang executor khác để duyệt.
- Gọi `toString()` để hy vọng mọi quan hệ lazy đều đã được tải.
- Chuyển tất cả quan hệ sang eager mà không kiểm tra số truy vấn và kích thước kết quả.
- Materialize toàn bộ dữ liệu lớn thành list chỉ để tránh lỗi vòng đời, vượt quá ngân sách bộ nhớ.
- Dựa vào khả năng MyBatis mở executor mới để mặc định dữ liệu vẫn cùng snapshot/giao dịch.

Cách sửa tốt bắt đầu từ hợp đồng use case: dữ liệu nào cần sẵn trước khi method kết thúc, công việc nào cần streaming, tài nguyên nào phải bao trùm công việc đó và ai chịu trách nhiệm đóng.

Cursor nên được tiêu thụ trong phạm vi có tài nguyên đọc còn sống. Quan hệ lazy cần được tải có chủ đích trước ranh giới yêu cầu nhất quán, hoặc được thay bằng truy vấn/DTO rõ ràng. Hai quy tắc này giúp tránh cả lỗi đóng tài nguyên lẫn những truy vấn muộn khó nhìn thấy trong ứng dụng MyBatis.