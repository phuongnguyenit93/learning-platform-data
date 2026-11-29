# Phân biệt gửi câu lệnh thành công với commit giao dịch

## 1. Mục tiêu và phạm vi

Trong chương **Câu lệnh CRUD** của module **MYBATIS**, một lệnh INSERT hoặc UPDATE trả về số dòng mong đợi mới xác nhận một phần của quá trình ghi dữ liệu. Nó chưa tự chứng minh rằng toàn bộ giao dịch đã được commit hoặc nghiệp vụ đã hoàn thành.

MyBatis cho phép lập trình viên chủ động viết SQL, ánh xạ tham số và kết quả. Việc xác nhận thay đổi còn phụ thuộc SqlSession, chế độ thực thi, auto-commit, transaction manager và cơ sở dữ liệu. Đây là ranh giới cần hiểu rõ trước khi dùng batch, cache hoặc tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Phân biệt gọi Mapper, thực thi SQL và commit giao dịch.
- Giải thích vì sao số dòng ảnh hưởng hoặc khóa vừa sinh chưa phải bằng chứng commit.
- Viết một đơn vị công việc nhiều câu lệnh với commit/rollback rõ ràng.
- Phân biệt SIMPLE, BATCH và auto-commit.
- Kiểm chứng thay đổi bằng một ngữ cảnh đọc phù hợp.
- Nhận diện tình huống commit có kết quả chưa xác định do lỗi kết nối.

Các ví dụ chính dùng MyBatis 3 thuần, transaction JDBC và các bảng hỗ trợ giao dịch. Không áp dụng nguyên mẫu quản lý thủ công cho các session do MyBatis-Spring quản lý.

## 2. Có nhiều mốc “thành công” khác nhau

| Mốc | Điều đã xảy ra | Điều chưa được chứng minh |
| --- | --- | --- |
| Mapper nhận đầu vào | Java gọi được phương thức và bắt đầu xử lý | SQL đã tới database |
| Tham số được bind | Giá trị được chuẩn bị cho câu lệnh JDBC | Database đã thực thi câu lệnh |
| SQL thực thi thành công | Trong chế độ thông thường, driver nhận được kết quả thực thi | Các thay đổi trong giao dịch đã được commit |
| Các bước nghiệp vụ hoàn tất trong transaction | Những lệnh cần thiết đã chạy và điều kiện đã được kiểm tra | Commit không còn có thể lỗi |
| Commit trả thành công | Cơ chế giao dịch đã xác nhận commit theo cấu hình | Mọi hệ thống bên ngoài đều đã nhận sự kiện hoặc bản sao đọc đã đồng bộ |
| Ứng dụng trả kết quả cho bên gọi | Phản hồi đã đi qua một ranh giới ứng dụng | Mọi thao tác bên ngoài transaction được bảo đảm nguyên tử cùng database |

Trong bài, “câu lệnh thành công” chủ yếu chỉ trường hợp một lệnh ghi ở chế độ SIMPLE được thực thi và trả kết quả không có lỗi. Khái niệm này mạnh hơn việc chỉ gửi vài byte lên mạng, nhưng vẫn khác commit.

Với BATCH, ngay cả lời gọi Mapper trả về cũng có thể mới ở giai đoạn thêm lệnh vào lô, chưa phải kết quả thực thi cuối của database.

## 3. Một UPDATE trả 1 có ý nghĩa gì?

Ví dụ:

```java
int rows = mapper.updateDisplayName(101L, "An Nguyễn");
```

Trong chế độ ghi thông thường, `rows == 1` cho biết driver báo một dòng bị tác động theo ngữ nghĩa của câu lệnh và hệ quản trị.

Nó không có nghĩa:

- Session đã tự commit.
- Các câu lệnh tiếp theo chắc chắn thành công.
- Một transaction bên ngoài không còn có thể rollback.
- Dữ liệu đã xuất hiện trên mọi replica hoặc trong mọi cache ứng dụng.

Câu lệnh có thể đã thay đổi dữ liệu trong transaction hiện tại, giữ khóa tương ứng và cho chính transaction đó thấy trạng thái mới. Nếu rollback xảy ra trước commit, thay đổi có thể bị hoàn tác theo cơ chế của database.

Ngược lại, việc UPDATE trả 0 cũng không luôn có nghĩa kết nối hoặc giao dịch lỗi. Có thể không có dòng khớp WHERE, version đã thay đổi hoặc điều kiện nghiệp vụ không còn đúng.

## 4. SqlSession và auto-commit

### 4.1. Phiên không bật auto-commit

Trong cách dùng thuần thông thường:

```java
try (SqlSession session = factory.openSession()) {
    ProfileMapper mapper = session.getMapper(ProfileMapper.class);
    mapper.updateDisplayName(101L, "An Nguyễn");
    session.commit();
}
```

`openSession()` mặc định thông thường không bật auto-commit. Ứng dụng gọi commit sau khi các thao tác cần thiết đều thành công.

Ví dụ giả định Mapper và statement đã được cấu hình. try-with-resources đóng tài nguyên, còn `commit()` thể hiện quyết định xác nhận giao dịch.

Nếu bỏ commit, việc câu UPDATE đã chạy không đủ để lưu thay đổi theo mục đích ứng dụng.

### 4.2. Phiên bật auto-commit

```java
try (SqlSession session = factory.openSession(true)) {
    ProfileMapper mapper = session.getMapper(ProfileMapper.class);
    mapper.updateDisplayName(101L, "An Nguyễn");
}
```

Trong chế độ JDBC tương ứng, auto-commit làm các thao tác được xác nhận tự động theo ranh giới của từng câu lệnh, thay vì chờ một commit chung do ứng dụng gọi cuối đơn vị công việc.

Điều đó có thể phù hợp với thao tác độc lập có chủ đích. Nó không phù hợp nếu hai câu ghi phải thành công hoặc thất bại cùng nhau mà lại được thực hiện như hai giao dịch tự commit riêng biệt.

Đóng session sau khi lệnh sau lỗi không hoàn tác một lệnh trước đã được commit.

### 4.3. Cấu hình giao dịch phải phù hợp

Các ví dụ trên giả định cơ chế JDBC transaction phù hợp. Nếu transaction do container hoặc framework bên ngoài quản lý, trách nhiệm commit/rollback có thể thuộc thành phần khác.

Không suy ra ai sở hữu giao dịch chỉ từ việc biến Java có kiểu SqlSession. Cần biết factory và transaction manager thực tế được cấu hình như thế nào.

## 5. Ví dụ: tạo đơn và giữ tồn kho phải đi cùng nhau

Giả sử nghiệp vụ yêu cầu:

1. Tạo một đơn hàng.
2. Giảm lượng tồn kho khả dụng theo số lượng đặt.
3. Nếu không đủ hàng, không giữ lại đơn hàng vừa tạo.

Hai bảng tham gia:

```text
purchase_order
    id, tenant_id, product_id, quantity, status

inventory
    tenant_id, product_id, available_qty
```

Giả định ID đơn là duy nhất, còn inventory có ràng buộc duy nhất phù hợp cho cặp tenant_id và product_id. Các bảng nằm trong cùng nguồn dữ liệu và hỗ trợ giao dịch theo yêu cầu.

### 5.1. Đối tượng đầu vào

```java
package example.persistence;

public final class PlaceOrderCommand {
    private final Long orderId;
    private final Long tenantId;
    private final Long productId;
    private final Integer quantity;

    public PlaceOrderCommand(
            Long orderId,
            Long tenantId,
            Long productId,
            Integer quantity) {
        this.orderId = orderId;
        this.tenantId = tenantId;
        this.productId = productId;
        this.quantity = quantity;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public Long getProductId() {
        return productId;
    }

    public Integer getQuantity() {
        return quantity;
    }
}
```

ID được cung cấp sẵn để ví dụ tập trung vào transaction, chưa cần cơ chế sinh khóa. Các giá trị tenant và quyền thao tác phải được ứng dụng xác nhận từ ngữ cảnh được phép truy cập.

### 5.2. Mapper interface

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface CheckoutMapper {
    int createOrder(@Param("cmd") PlaceOrderCommand command);

    int reserveStock(
        @Param("tenantId") Long tenantId,
        @Param("productId") Long productId,
        @Param("quantity") Integer quantity
    );

    long countOrder(
        @Param("tenantId") Long tenantId,
        @Param("orderId") Long orderId
    );
}
```

### 5.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.CheckoutMapper">
    <insert id="createOrder">
        INSERT INTO purchase_order (
            id, tenant_id, product_id, quantity, status
        )
        VALUES (
            #{cmd.orderId, jdbcType=BIGINT},
            #{cmd.tenantId, jdbcType=BIGINT},
            #{cmd.productId, jdbcType=BIGINT},
            #{cmd.quantity, jdbcType=INTEGER},
            'CREATED'
        )
    </insert>

    <update id="reserveStock">
        UPDATE inventory
        SET available_qty = available_qty - #{quantity, jdbcType=INTEGER}
        WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
          AND product_id = #{productId, jdbcType=BIGINT}
          AND available_qty &gt;= #{quantity, jdbcType=INTEGER}
    </update>

    <select id="countOrder" resultType="long">
        SELECT COUNT(*)
        FROM purchase_order
        WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
          AND id = #{orderId, jdbcType=BIGINT}
    </select>
</mapper>
```

Điều kiện tồn kho được đặt ngay trong UPDATE. Nó tránh việc chỉ SELECT tồn kho rồi giả định số lượng không đổi cho tới lần ghi sau.

MyBatis không tự biết createOrder và reserveStock phải đi cùng nhau. Đơn vị giao dịch cần được tổ chức ở tầng điều phối.

## 6. Service chỉ commit sau khi cả hai thao tác đạt yêu cầu

```java
package example.service;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

import example.persistence.CheckoutMapper;
import example.persistence.PlaceOrderCommand;

public final class CheckoutService {
    private final SqlSessionFactory factory;

    public CheckoutService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void placeOrder(PlaceOrderCommand command) {
        validate(command);

        try (SqlSession session = factory.openSession(
                ExecutorType.SIMPLE, false)) {
            try {
                CheckoutMapper mapper = session.getMapper(CheckoutMapper.class);

                int inserted = mapper.createOrder(command);
                if (inserted != 1) {
                    throw new IllegalStateException("Không tạo đúng một đơn hàng");
                }

                int reserved = mapper.reserveStock(
                    command.getTenantId(),
                    command.getProductId(),
                    command.getQuantity()
                );
                if (reserved != 1) {
                    throw new IllegalStateException("Không giữ được tồn kho");
                }

                session.commit();
            } catch (RuntimeException failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void validate(PlaceOrderCommand command) {
        if (command == null
                || command.getOrderId() == null
                || command.getOrderId() <= 0L
                || command.getTenantId() == null
                || command.getTenantId() <= 0L
                || command.getProductId() == null
                || command.getProductId() <= 0L
                || command.getQuantity() == null
                || command.getQuantity() <= 0) {
            throw new IllegalArgumentException("Thông tin đặt hàng không hợp lệ");
        }
    }
}
```

Ví dụ yêu cầu factory đã đăng ký Mapper, schema và nguồn dữ liệu phù hợp. SIMPLE được chọn tường minh để số dòng trả về có ý nghĩa theo đường thực thi ghi thông thường; auto-commit được tắt.

### 6.1. Khi đủ hàng

```text
INSERT đơn trả 1
    -> UPDATE tồn kho trả 1
    -> Commit thành công
    -> Đóng session
```

Hai thay đổi được xác nhận trong cùng transaction.

### 6.2. Khi không đủ hàng

```text
INSERT đơn trả 1
    -> UPDATE tồn kho trả 0
    -> Ứng dụng ném lỗi
    -> Rollback
    -> Đóng session
```

INSERT đã thực thi thành công ở bước đầu, nhưng đơn hàng không được giữ lại sau rollback thành công. Đây là sự khác biệt cốt lõi giữa kết quả một câu lệnh và kết quả toàn giao dịch.

Nhánh rollback đặt trong phạm vi session còn mở. Nếu rollback cũng lỗi, ngoại lệ ban đầu được giữ và lỗi rollback được gắn dưới dạng suppressed. Không nuốt lỗi rồi trả kết quả thành công cho bên gọi.

## 7. Đọc lại trong cùng session chưa chứng minh commit

Sau khi createOrder trả 1 nhưng trước commit, chính transaction có thể đọc thấy đơn vừa tạo:

```java
long count = mapper.countOrder(tenantId, orderId);
```

`count == 1` trong ngữ cảnh này chưa chứng minh giao dịch khác đã nhìn thấy đơn hoặc dữ liệu đã được commit.

Có hai yếu tố cần nhớ:

- Transaction có thể nhìn thấy thay đổi của chính nó.
- MyBatis có cache theo cấu hình; một kết quả quan sát có thể không phải một lần đọc JDBC mới.

Để kiểm tra sau commit, có thể mở session mới trên đúng database và gọi phép đọc phù hợp. Nếu muốn kiểm chứng đường database, cần kiểm soát cache liên quan, đặc biệt cache cấp hai nếu dự án có bật.

Đối với việc quan sát trước commit từ một connection khác, hành vi phụ thuộc mức cô lập và cơ chế database. Ở ngữ cảnh READ COMMITTED thông thường, không nên kỳ vọng đọc thấy dữ liệu chưa commit; một truy vấn có thể không thấy dòng hoặc phải chờ theo điều kiện khóa. Không viết phép kiểm thử mặc định rằng mọi hệ quản trị đều cho cùng hành vi tức thời.

Ngoài ra, nếu đọc từ replica hoặc một snapshot giao dịch cũ, “session mới” hoặc “SELECT thành công” chưa tự bảo đảm nhìn thấy trạng thái vừa commit theo thời điểm mong muốn. Phải xác định đúng nguồn và ngữ cảnh đọc.

## 8. Khóa sinh tự động không phải xác nhận commit

Trong một INSERT dùng cơ chế lấy khóa, MyBatis có thể gán ID vừa sinh vào đối tượng đầu vào trước khi toàn transaction kết thúc.

Nếu sau đó rollback:

- Bản ghi có thể không còn tồn tại.
- Đối tượng Java vẫn có thể đang giữ giá trị ID đã được gán.
- Giá trị sequence hoặc identity có thể đã được sử dụng và không được tái cấp lại theo cách người đọc kỳ vọng.

Không dùng điều kiện “ID khác null” như bằng chứng đơn hàng đã được lưu bền vững.

Tương tự, không xem một khoảng trống trong dãy ID là lỗi cần sửa bằng cách cố gắng rollback bộ sinh số. Ý nghĩa ID và cơ chế cấp số phải được hiểu theo database và thiết kế hệ thống.

## 9. Flush batch không thay thế commit

Với ExecutorType.BATCH, cần thêm một mốc vào mô hình:

```text
Gọi Mapper ghi
    -> Thiết lập tham số/thêm lệnh vào batch
    -> Flush: thực thi lô lệnh theo cơ chế JDBC
    -> Commit: xác nhận giao dịch
```

Ví dụ khái niệm:

```java
try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
    BatchMapper mapper = session.getMapper(BatchMapper.class);

    // Gọi các phương thức ghi đã được cấu hình.

    session.flushStatements();
    session.commit();
}
```

`BatchMapper` ở đây là interface minh họa của dự án, chưa được định nghĩa trong ví dụ checkout dùng SIMPLE.

Sau flush thành công, transaction vẫn có thể rollback nếu chưa commit. Nếu flush lỗi, những thành phần đã được driver xử lý trong lô cần được xem xét trong ngữ cảnh transaction và kết quả batch; không suy ra tính nguyên tử của toàn lô chỉ từ cách gọi Java.

Giá trị trả ngay từ từng phương thức ghi trong chế độ BATCH không nên được dùng như số dòng cuối cùng mà database đã xác nhận theo mẫu service SIMPLE.

Commit cũng có thể kích hoạt việc flush cần thiết. Nếu cần tách thời điểm xử lý kết quả lô và quyết định giao dịch, phải hiểu rõ API và hành vi của cấu hình dùng trong dự án.

## 10. close là giải phóng tài nguyên, không phải commit mặc định

Cách viết:

```java
try (SqlSession session = factory.openSession()) {
    // Thực hiện các thao tác ghi.
}
```

không tự thể hiện ý định commit khi thoát khối.

Trong MyBatis thuần với JDBC transaction và các thao tác ghi được session theo dõi, đóng session còn thay đổi chưa được xác nhận sẽ đi qua cơ chế rollback tương ứng. Đây là lớp bảo vệ tài nguyên, không phải một cách diễn đạt “công việc thành công”.

Nếu DataSource dùng pool, đóng session thường dẫn tới trả kết nối về pool theo cơ chế quản lý tài nguyên. Không nên giữ session mở để chờ người dùng xác nhận hoặc để tránh mở lại kết nối.

Nếu commit đã thành công rồi bước close lỗi, ứng dụng không được suy ra rằng dữ liệu đã tự rollback. Cần phân biệt lỗi giao dịch trước commit với lỗi giải phóng tài nguyên sau commit.

try-with-resources cũng có thể giữ lỗi đóng dưới dạng suppressed khi thân khối đã có lỗi chính. Đọc đầy đủ chuỗi ngoại lệ giúp biết mốc nào thực sự thất bại.

## 11. Commit có thể thất bại sau khi các câu lệnh đã chạy

Một transaction không hoàn tất chỉ vì mọi câu ghi đã trả kết quả. Commit còn có thể gặp:

- Mất kết nối hoặc lỗi mạng.
- Lỗi ràng buộc được kiểm tra muộn theo cấu hình database.
- Xung đột hoặc lỗi giao dịch chỉ được xác nhận tại cuối transaction.
- Lỗi tài nguyên hoặc cơ chế transaction phía hạ tầng.

Phân loại cụ thể phụ thuộc database và cơ chế giao dịch. Không viết luồng nghiệp vụ với giả định rằng sau câu UPDATE cuối cùng thì `commit()` không còn khả năng lỗi.

### 11.1. Khi không biết commit đã được chấp nhận hay chưa

Một tình huống quan trọng:

```text
Ứng dụng gửi yêu cầu commit
    -> Database có thể đã commit
    -> Kết nối mất trước khi ứng dụng nhận phản hồi
```

Ứng dụng nhận ngoại lệ nhưng trạng thái thật có thể chưa xác định ngay từ góc nhìn của nó. Gọi rollback trên connection đã lỗi không tự làm rõ mọi trường hợp đó, cũng không hoàn tác một commit đã thành công.

Không tự động thử lại một thao tác tạo mới chỉ dựa trên việc có ngoại lệ. Nếu lần đầu đã commit, lần thử sau có thể tạo tác động trùng.

Các cách xử lý cần được thiết kế theo nghiệp vụ, chẳng hạn:

- Một mã thao tác duy nhất và ràng buộc duy nhất để nhận diện lần thử lại.
- Quy trình đối chiếu kết quả bằng kết nối khỏe và nguồn dữ liệu phù hợp.
- Trạng thái xử lý cho phép giải quyết kết quả chưa xác định.

ID duy nhất của đơn trong ví dụ là một yếu tố hỗ trợ nhận diện, nhưng riêng ràng buộc ID không phải toàn bộ một thiết kế idempotency. Cần xác nhận cùng ID có thật sự đại diện cùng yêu cầu và kết quả được trả lại như thế nào.

### 11.2. Commit thành công có giới hạn theo cấu hình hạ tầng

Commit trả thành công xác nhận transaction theo hợp đồng của hệ quản trị và cấu hình đang dùng. Các bảo đảm về ghi bền, đồng bộ replica và khả năng đọc từ nguồn khác còn phụ thuộc cấu hình database/hạ tầng.

Không suy ra rằng mọi hệ thống tích hợp hoặc cache ngoài database đã đổi trạng thái ngay ở cùng thời điểm.

## 12. Tích hợp Spring Boot: ai thực hiện commit?

Với MyBatis-Spring, Mapper được inject thường dùng session qua thành phần tích hợp. Service có thể khai báo giao dịch bằng cơ chế Spring:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    int inserted = mapper.createOrder(command);
    if (inserted != 1) {
        throw new IllegalStateException("Không tạo được đơn");
    }

    int reserved = mapper.reserveStock(
        command.getTenantId(),
        command.getProductId(),
        command.getQuantity()
    );
    if (reserved != 1) {
        throw new IllegalStateException("Không giữ được tồn kho");
    }
}
```

Đoạn này là phương án service trong một ứng dụng Spring đã cấu hình Mapper, DataSource, transaction manager và cơ chế gọi qua proxy phù hợp. Cần kiểm tra đầu vào như ví dụ thuần; không tự tạo thêm session hoặc gọi commit/rollback trên template trong thân phương thức.

Việc thân phương thức đi đến cuối không nhất thiết là mốc commit đã trả thành công. Commit do interceptor quản lý tại ranh giới giao dịch phù hợp, có thể diễn ra sau khi thân phương thức trả về. Nếu phương thức tham gia một transaction bên ngoài, quyết định commit cuối cùng còn nằm ở ranh giới ngoài đó.

Các điểm cần kiểm tra gồm:

- Mapper dùng đúng DataSource mà transaction manager quản lý.
- Cơ chế giao dịch thực sự được áp dụng, không bị bỏ qua do cách gọi hoặc cấu hình.
- Chính sách rollback phù hợp với loại ngoại lệ; mặc định phổ biến của Spring không rollback mọi checked exception như mọi RuntimeException.
- Không bắt lỗi rồi trả bình thường mà vô tình làm luồng giao dịch hiểu sai kết quả.

Không dùng một dòng log “đã ghi đơn” trong thân service như bằng chứng transaction Spring đã commit.

## 13. Tác động bên ngoài database không tự rollback cùng giao dịch

Nếu gửi email hoặc gọi dịch vụ ngoài sau khi INSERT trả 1 nhưng trước commit, tác động bên ngoài có thể xảy ra dù transaction sau đó rollback.

Ngược lại, nếu commit xong rồi gửi thông báo nhưng bước gửi lỗi, database vẫn đã có dữ liệu. Một giao dịch JDBC thông thường không làm cả hai phía thành một đơn vị nguyên tử.

Với các luồng cần phát sự kiện đáng tin cậy, có thể cần cơ chế sau commit hoặc một thiết kế như transactional outbox tùy yêu cầu. Các cơ chế này phải có chính sách thử lại và xử lý trùng phù hợp; riêng việc chuyển lời gọi sang sau commit chưa giải quyết mọi lỗi phát sự kiện.

Điểm cần giữ trong phạm vi CRUD là phân biệt rõ:

```text
Kết quả câu SQL
Kết quả transaction database
Kết quả các tác động bên ngoài
```

Ba kết quả liên quan nhưng không tự đồng nhất.

## 14. Những điều kiện khiến suy luận rollback sai

| Giả định | Vì sao có thể sai? |
| --- | --- |
| Có try-with-resources thì lệnh trước được hoàn tác khi lệnh sau lỗi | Auto-commit hoặc transaction khác có thể đã xác nhận lệnh trước |
| Hai Mapper luôn cùng một transaction | Chúng có thể dùng các session, factory hoặc nguồn dữ liệu khác nhau |
| Một transaction JDBC bao trùm mọi thao tác database | Một số DDL hoặc loại bảng/hệ quản trị có hành vi khác |
| Bắt được ngoại lệ nghĩa là database chắc chắn chưa commit | Có thể mất phản hồi sau khi commit được chấp nhận |
| Đọc thấy thay đổi trong session nghĩa là đã commit | Transaction có thể đọc thấy thay đổi của chính nó |
| Flush thành công nghĩa là transaction xong | Flush thực thi lệnh; commit xác nhận giao dịch |
| Có khóa sinh tự động nghĩa là bản ghi còn tồn tại | ID có thể đã được gán trước rollback |

Cache không thay thế commit. TypeHandler chuyển đổi giá trị, không quyết định tính nguyên tử. ResultMap nhận dữ liệu, không xác nhận giao dịch thành công.

## 15. Kiểm chứng bằng hành vi dữ liệu

Với ví dụ checkout, nên chuẩn bị dữ liệu tồn kho và các ID đơn xác định trước để kiểm tra:

| Tình huống | Điều mong đợi |
| --- | --- |
| Đủ hàng, commit thành công | Có đơn và tồn kho giảm đúng số lượng |
| Không đủ hàng | Không có đơn mới sau rollback; tồn kho giữ nguyên |
| INSERT lỗi do ràng buộc | Không thực hiện thành công toàn bộ nghiệp vụ |
| Lỗi ứng dụng sau hai câu ghi nhưng trước commit | Cả hai thay đổi được rollback theo transaction đã thiết kế |
| Đọc trong chính session trước commit | Có thể thấy trạng thái chưa xác nhận; không dùng làm bằng chứng commit |
| Đọc phù hợp sau commit | Quan sát được kết quả đã xác nhận trên nguồn dữ liệu mục tiêu |
| BATCH flush rồi rollback | Các thay đổi chưa commit không được giữ lại theo cơ chế giao dịch tương ứng |
| Hai thao tác vô tình dùng auto-commit | Phép kiểm tra làm lộ khả năng còn đơn khi giữ tồn kho thất bại |

Để kiểm chứng commit thực, cần tránh một khung kiểm thử tự bao toàn bộ bài kiểm tra trong transaction rồi rollback cuối cùng mà người viết lại tưởng service đã commit riêng. Phải biết ai sở hữu transaction và thời điểm nó kết thúc.

Các thử nghiệm lỗi kết nối lúc commit cần môi trường và công cụ phù hợp; không thể suy ra đầy đủ bằng một mock Mapper chỉ trả số 1.

Những tình huống trên là hướng dẫn kiểm chứng trong dự án, không phải xác nhận rằng các đoạn mã trong bài đã được chạy ở môi trường hiện tại.

## 16. Tự kiểm tra

1. INSERT trả 1 có chứng minh bản ghi đã commit không?
2. Vì sao tạo đơn thành công vẫn có thể phải rollback khi giữ tồn kho trả 0?
3. try-with-resources có tự gọi commit khi thân khối thành công không?
4. Flush batch và commit khác nhau ở đâu?
5. ID được gán vào đối tượng có còn là bằng chứng tồn tại sau rollback không?
6. Khi commit ném ngoại lệ do mất kết nối, có luôn an toàn để chạy lại thao tác tạo mới không?
7. Trong Spring, thân phương thức @Transactional kết thúc có luôn là commit cuối cùng của transaction không?

**Gợi ý trả lời:**

1. Không. Nó phản ánh kết quả câu lệnh trong ngữ cảnh thực thi tương ứng; commit là mốc khác.
2. Nghiệp vụ yêu cầu hai thay đổi nguyên tử trong cùng transaction, nên đơn không được giữ nếu thiếu hàng.
3. Không. Nó đóng tài nguyên; quyết định commit cần được quản lý riêng.
4. Flush đưa lô lệnh tới giai đoạn thực thi phù hợp, còn commit xác nhận giao dịch.
5. Không. Đối tượng Java có thể giữ ID dù bản ghi đã bị hoàn tác.
6. Không. Có thể đã commit nhưng mất phản hồi; cần nhận diện thao tác và xử lý kết quả chưa xác định.
7. Không. Commit phụ thuộc interceptor và ranh giới thực tế, đặc biệt khi đang tham gia một transaction bên ngoài.

Một thao tác ghi chỉ được đánh giá đúng khi bạn chỉ ra được **câu lệnh nào đã thực thi, các câu lệnh nào thuộc cùng transaction, ai xác nhận commit và kết quả được kiểm chứng ở đâu**. Sự phân biệt này giúp tránh báo thành công quá sớm và giữ hành vi CRUD nhất quán khi ứng dụng gặp lỗi.