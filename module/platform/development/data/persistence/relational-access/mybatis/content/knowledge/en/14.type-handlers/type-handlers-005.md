# EnumTypeHandler và ánh xạ enum theo tên

Một thuộc tính Java có kiểu enum giúp giới hạn tập giá trị hợp lệ trong mã, chẳng hạn trạng thái đơn hàng chỉ có CREATED, PAID hoặc CANCELLED. Khi lưu thuộc tính đó, ứng dụng còn phải xác định biểu diễn SQL: tên hằng enum, vị trí số thứ tự hay một mã nghiệp vụ riêng.

Trong chương **TypeHandler** của MYBATIS, `EnumTypeHandler` thực hiện ánh xạ enum theo tên. MyBatis vẫn cho phép chủ động viết SQL và ánh xạ tham số, kết quả về đối tượng Java; handler chịu trách nhiệm chuyển giá trị ở ranh giới JDBC theo một quy tắc xác định.

Bài học dùng enum trạng thái đơn hàng với cột `VARCHAR`. Ví dụ SQL phù hợp PostgreSQL. Đây là ánh xạ enum Java vào cột văn bản thông thường, không sử dụng kiểu enum native riêng của PostgreSQL.

## 1. Hợp đồng của EnumTypeHandler

Với enum:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}
```

quy tắc chính là:

```text
Chiều ghi:
OrderStatus.PAID → tên "PAID" → tham số JDBC → cột SQL

Chiều đọc:
Chuỗi "PAID" từ JDBC → OrderStatus.PAID → thuộc tính Java
```

Ở chiều ghi, handler dùng `Enum.name()`. Ở chiều đọc giá trị khác NULL, nó chọn hằng tương ứng theo tên thông qua quy tắc của `Enum.valueOf`.

| Giá trị Java | Dữ liệu văn bản tương ứng |
|---|---|
| `OrderStatus.CREATED` | `CREATED` |
| `OrderStatus.PAID` | `PAID` |
| `OrderStatus.CANCELLED` | `CANCELLED` |
| NULL | SQL NULL khi binding và schema cho phép |

Handler cần biết lớp enum cụ thể. Chuỗi PAID không tự xác định được nó thuộc OrderStatus hay một enum khác cũng có hằng PAID.

## 2. name(), toString(), nhãn hiển thị và mã nghiệp vụ

Một enum có thể chứa nhãn hiển thị:

```java
package example.orders;

public enum OrderStatus {
    CREATED("Mới tạo"),
    PAID("Đã thanh toán"),
    CANCELLED("Đã hủy");

    private final String label;

    OrderStatus(String label) {
        this.label = label;
    }

    public String getLabel() {
        return label;
    }

    @Override
    public String toString() {
        return label;
    }
}
```

Với `OrderStatus.PAID`:

```java
OrderStatus status = OrderStatus.PAID;

System.out.println(status.name());     // PAID
System.out.println(status.getLabel()); // Đã thanh toán
System.out.println(status.toString()); // Đã thanh toán
```

`EnumTypeHandler` vẫn lưu PAID. Việc override toString không đổi quy tắc của handler này.

Tương tự, thêm một trường `code`, một annotation phục vụ JSON hoặc một nhãn đa ngôn ngữ không tự làm EnumTypeHandler dùng các giá trị đó. Handler đang ánh xạ tên hằng Java.

Điều này giúp đổi nhãn hiển thị mà không phải đổi chuỗi trạng thái đã lưu. Nhưng nếu chính tên hằng được đổi, đó lại là thay đổi hợp đồng lưu trữ.

## 3. Khi nào MyBatis chọn handler này?

`EnumTypeHandler` là handler mặc định thông thường cho enum trong MyBatis khi không có cấu hình khác thay thế quy tắc cho kiểu liên quan.

Ví dụ có thể khai báo lựa chọn mặc định rõ ràng trong cấu hình:

```xml
<settings>
    <setting name="defaultEnumTypeHandler"
             value="org.apache.ibatis.type.EnumTypeHandler"/>
</settings>
```

Không cần đăng ký một instance thủ công cho từng lần gọi mapper. MyBatis có thể xác định enum cụ thể từ kiểu thuộc tính, kiểu kết quả hoặc cấu hình javaType để tạo và sử dụng handler phù hợp.

Tuy nhiên, ứng dụng có thể:

- Đổi defaultEnumTypeHandler.
- Đăng ký handler cho một enum cụ thể.
- Chỉ định typeHandler trên một parameter mapping hoặc result mapping.

Vì vậy, chỉ nhìn tên thuộc tính là status chưa đủ để khẳng định nó đang được lưu theo name(). Cần kiểm tra kiểu Java và phạm vi cấu hình thực sự áp dụng.

## 4. Chọn cột SQL phù hợp

Schema minh họa:

```sql
CREATE TABLE order_record (
    order_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(32),
    total NUMERIC(15, 2) NOT NULL,
    CONSTRAINT ck_order_record_status
        CHECK (status IN ('CREATED', 'PAID', 'CANCELLED'))
);

INSERT INTO order_record (order_id, tenant_id, status, total)
VALUES
    (1001, 1, 'CREATED', 250000.00),
    (1002, 1, NULL, 120000.00);
```

Cột status cố ý cho phép NULL để quan sát hành vi đọc/ghi của handler. Trong PostgreSQL, ràng buộc CHECK trên không thay thế NOT NULL. Nếu nghiệp vụ bắt buộc trạng thái, cần khai báo NOT NULL và validation tương ứng.

Độ dài cột cần chứa được các tên enum hợp lệ. Một hằng mới có tên dài hơn không tự mở rộng VARCHAR của bảng.

Ràng buộc CHECK bảo vệ tập chuỗi được lưu bởi các đường ghi dữ liệu, nhưng nó vẫn phải được cập nhật phối hợp nếu tập trạng thái thay đổi. Java enum và ràng buộc SQL là hai định nghĩa cần cùng phản ánh hợp đồng nghiệp vụ.

## 5. Đối tượng Java và mapper

### 5.1. OrderRecord

```java
package example.orders;

import java.math.BigDecimal;

public class OrderRecord {
    private Long id;
    private Long tenantId;
    private OrderStatus status;
    private BigDecimal total;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
```

Kiểu status là `OrderStatus`, không phải String. Điều này cung cấp kiểu Java cụ thể để MyBatis chọn handler và để tầng gọi sử dụng enum sau khi đọc.

### 5.2. Interface

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderRecordMapper {
    int insert(OrderRecord order);

    OrderRecord findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    List<OrderRecord> findByStatus(
        @Param("tenantId") Long tenantId,
        @Param("status") OrderStatus status
    );

    int updateStatus(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("status") OrderStatus status
    );
}
```

Ví dụ cho phép tìm những bản ghi status NULL bằng cách truyền NULL vào findByStatus. Đây là chính sách của statement được khai báo phía dưới, không phải một quy tắc tự có của enum handler.

## 6. XML mapper khi dùng mặc định ánh xạ tên

```xml
<mapper namespace="example.orders.OrderRecordMapper">
    <resultMap id="orderRecordMap"
               type="example.orders.OrderRecord"
               autoMapping="false">
        <id property="id" column="order_id"/>
        <result property="tenantId" column="tenant_id"/>
        <result property="status"
                column="status"
                javaType="example.orders.OrderStatus"
                jdbcType="VARCHAR"/>
        <result property="total" column="total"/>
    </resultMap>

    <insert id="insert" parameterType="example.orders.OrderRecord">
        INSERT INTO order_record (order_id, tenant_id, status, total)
        VALUES (
            #{id},
            #{tenantId},
            #{status,jdbcType=VARCHAR},
            #{total,jdbcType=NUMERIC}
        )
    </insert>

    <select id="findById" resultMap="orderRecordMap">
        SELECT order_id, tenant_id, status, total
        FROM order_record
        WHERE tenant_id = #{tenantId}
          AND order_id = #{id}
    </select>

    <select id="findByStatus" resultMap="orderRecordMap">
        SELECT order_id, tenant_id, status, total
        FROM order_record
        WHERE tenant_id = #{tenantId}
        <choose>
            <when test="status == null">
                AND status IS NULL
            </when>
            <otherwise>
                AND status = #{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR}
            </otherwise>
        </choose>
        ORDER BY order_id
    </select>

    <update id="updateStatus">
        UPDATE order_record
        SET status = #{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR}
        WHERE tenant_id = #{tenantId}
          AND order_id = #{id}
    </update>
</mapper>
```

Với cấu hình defaultEnumTypeHandler là EnumTypeHandler và không có handler khác ghi đè OrderStatus, các tham số enum và kết quả enum được chuyển theo tên.

ResultMap khai báo javaType để đích enum rõ ràng. Ở bean đơn giản, MyBatis thường có thể suy ra từ thuộc tính status; khai báo tường minh hữu ích cho việc đọc và đối chiếu hợp đồng.

Trong các phương thức nhiều tham số, javaType trên placeholder thể hiện rõ kiểu enum của tham số có tên. Giá trị SQL vẫn được bind qua `#{...}`.

## 7. Ghi và đọc lại một enum

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình, đăng ký mapper và enum của ví dụ:

```java
OrderRecord input = new OrderRecord();
input.setId(2001L);
input.setTenantId(1L);
input.setStatus(OrderStatus.PAID);
input.setTotal(new java.math.BigDecimal("350000.00"));

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderRecordMapper mapper = session.getMapper(OrderRecordMapper.class);
    int affectedRows = mapper.insert(input);

    if (affectedRows != 1) {
        throw new IllegalStateException("Không thêm được đơn hàng");
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderRecordMapper mapper = session.getMapper(OrderRecordMapper.class);
    OrderRecord stored = mapper.findById(1L, 2001L);

    if (stored == null) {
        throw new IllegalStateException("Không tìm thấy đơn đã lưu");
    }

    System.out.println(stored.getStatus() == OrderStatus.PAID);
    System.out.println(stored.getStatus().name());
    System.out.println(stored.getStatus().getLabel());
}
```

Kết quả mong muốn:

```text
true
PAID
Đã thanh toán
```

Một truy vấn SQL trực tiếp:

```sql
SELECT status
FROM order_record
WHERE order_id = 2001;
```

sẽ thấy PAID. Nếu log Java in `stored.getStatus()` và nhận nhãn tiếng Việt do toString, điều đó không có nghĩa cơ sở dữ liệu đã lưu nhãn ấy.

Nếu dùng MyBatis-Spring trong Spring Boot, giao dịch thường do dịch vụ Spring quản lý thay cho SqlSession thủ công. Quy tắc chuyển enum không thay đổi chỉ vì ranh giới giao dịch được quản lý bằng cách khác.

## 8. NULL là một trạng thái riêng

Với bản ghi 1002, JDBC đọc status là SQL NULL. EnumTypeHandler trả giá trị Java NULL thay vì gọi Enum.valueOf với một chuỗi tên.

Ở chiều ghi tham số NULL, cơ chế TypeHandler của MyBatis và JDBC xử lý binding NULL; `jdbcType=VARCHAR` làm rõ loại cột trong placeholder của ví dụ. Cột có cho phép NULL hay không vẫn do schema và nghiệp vụ quyết định.

Handler không tự đổi NULL thành CREATED, UNKNOWN hay hằng đầu tiên của enum.

Cần phân biệt:

```text
Không có bản ghi theo ID
    → findById trả đối tượng kết quả NULL trong truy vấn thông thường này.

Có bản ghi, cột status NULL
    → có OrderRecord, thuộc tính status NULL.
```

Trong điều kiện tìm kiếm, bind NULL vào `status = ?` không tự biến thành `status IS NULL`. Vì vậy findByStatus của ví dụ đã chọn nhánh SQL IS NULL riêng.

Ở UPDATE, `SET status = ?` với tham số NULL có ý nghĩa gán NULL nếu cột cho phép. Ý nghĩa đó khác phép so sánh trong WHERE.

## 9. Tên enum phải khớp chính xác

Quy tắc đọc theo tên có tính nghiêm ngặt:

| Chuỗi từ cột SQL | Với enum của bài |
|---|---|
| `PAID` | Đọc thành OrderStatus.PAID |
| `paid` | Không phải tên hằng đã khai báo |
| ` PAID ` | Có khoảng trắng, không khớp nguyên tên |
| `Đã thanh toán` | Là nhãn, không phải name() |
| Chuỗi rỗng | Không có hằng tên rỗng |
| `REFUNDED` | Chưa có hằng tương ứng |
| SQL NULL | Đọc thành Java NULL |

EnumTypeHandler không tự trim, đổi chữ hoa/thường hoặc dịch nhãn. Collation của phép so sánh SQL không tự thay đổi quy tắc Enum.valueOf trong Java.

Nếu hệ thống cũ lưu các mã theo quy ước khác, cần một quá trình chuẩn hóa dữ liệu hoặc handler có hợp đồng chuyển đổi phù hợp. Không đổi tên cột hoặc alias để hy vọng sửa một mã enum không khớp.

## 10. Giá trị không biết gây lỗi, không tự chọn mặc định

Nếu một cột văn bản legacy chứa REFUNDED nhưng enum chỉ có ba hằng trong bài, quá trình đọc sẽ không tìm được hằng tương ứng. Tầng gọi có thể nhận một ngoại lệ đọc/chuyển đổi được MyBatis hoặc framework bao lại, với nguyên nhân liên quan tới tên enum không tồn tại.

Một thông báo nguyên nhân có thể có dạng:

```text
No enum constant example.orders.OrderStatus.REFUNDED
```

Tên và lớp ngoại lệ bao ngoài phụ thuộc đường thực thi. Điều cần giữ là mapper không tự trả NULL hoặc chọn CREATED cho giá trị không biết.

Trong một truy vấn danh sách, một hàng có trạng thái không đọc được có thể làm cả lời gọi thất bại. Không coi những phần tử trước đó như một danh sách kết quả hoàn chỉnh đã được mapper chấp nhận.

Schema chính của bài có CHECK nên không cho ghi REFUNDED trực tiếp khi chưa thay ràng buộc. Những ví dụ dữ liệu sai này áp dụng khi có dữ liệu legacy, cột chưa được ràng buộc hoặc cấu hình/ràng buộc đã thay đổi khác với enum của phiên bản ứng dụng đang đọc.

Thêm hằng UNKNOWN cũng không làm mọi mã lạ tự chuyển thành UNKNOWN. EnumTypeHandler chỉ chọn UNKNOWN khi chuỗi đọc về đúng là UNKNOWN và hằng ấy thực sự tồn tại.

## 11. Chỉ định EnumTypeHandler cho một enum cụ thể

Có thể đăng ký theo kiểu Java trong cấu hình:

```xml
<typeHandlers>
    <typeHandler javaType="example.orders.OrderStatus"
                 handler="org.apache.ibatis.type.EnumTypeHandler"/>
</typeHandlers>
```

MyBatis dùng lớp OrderStatus cụ thể để tạo handler thích hợp. Không cần tự viết một subclass chỉ để lặp lại quy tắc name()/valueOf cho enum này.

Cách đăng ký này có ý nghĩa khi ứng dụng có nhiều chiến lược enum và muốn chọn theo kiểu. Nó cần được đặt trong đúng Configuration/SqlSessionFactory phục vụ mapper.

Một handler đăng ký cho enum khác không tự áp dụng sang OrderStatus chỉ vì hai enum có cùng tên hằng. Lớp Java cụ thể vẫn là một phần của hợp đồng chuyển đổi.

## 12. Chọn handler cục bộ trên kết quả và tham số

Trong một ứng dụng có mặc định enum khác, có thể chỉ định rõ trên mapping:

```xml
<result property="status"
        column="status"
        javaType="example.orders.OrderStatus"
        jdbcType="VARCHAR"
        typeHandler="org.apache.ibatis.type.EnumTypeHandler"/>
```

Phía tham số có thể viết:

```xml
#{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR,typeHandler=org.apache.ibatis.type.EnumTypeHandler}
```

Đây là những phương án cấu hình thay thế hoặc bổ sung có chủ đích cho vị trí tương ứng. Không cần thêm mọi cách đăng ký vào cùng một ứng dụng chỉ để làm mapping trông đầy đủ hơn.

Điều quan trọng là giữ nhất quán cả hai chiều:

```text
Handler ghi chọn biểu diễn theo tên
    ↔
Handler đọc hiểu cùng biểu diễn theo tên
```

Nếu chỉ ép resultMap đọc theo tên nhưng tham số ghi vẫn dùng một handler ordinal hoặc mã riêng, dữ liệu có thể được lưu bằng biểu diễn mà chiều đọc không hiểu.

| Phạm vi lựa chọn | Điều cần kiểm tra |
|---|---|
| Mặc định enum của cấu hình | Có đăng ký cụ thể hoặc lựa chọn cục bộ ghi đè không |
| Handler cho OrderStatus | Tất cả mapper dùng enum này có cùng mong muốn không |
| Handler trên result mapping | Những cột hoặc projection nào dùng cấu hình đó |
| Handler trên parameter mapping | INSERT, UPDATE và điều kiện tìm đều ghi/bind theo cách nào |

## 13. EnumTypeHandler, ordinal và mã ổn định là các hợp đồng khác nhau

| Chiến lược | Biểu diễn ví dụ | Ảnh hưởng cần biết |
|---|---|---|
| EnumTypeHandler | `PAID` | Tên hằng trở thành dữ liệu lưu trữ |
| EnumOrdinalTypeHandler | Một số theo vị trí enum | Thay đổi thứ tự hoặc chèn hằng có thể làm thay đổi ý nghĩa số |
| Handler dùng mã riêng | Ví dụ `P` hoặc `PAYMENT_DONE` | Cần quy tắc chuyển mã và xử lý giá trị không biết |

Đổi vị trí PAID trong khai báo enum không làm chuỗi name() đổi. Đây là một đặc tính hữu ích của ánh xạ theo tên.

Nhưng đổi tên PAID thành SETTLED làm chuỗi cần đọc/ghi đổi. Tính ổn định trước thay đổi thứ tự không có nghĩa ổn định trước mọi refactor.

Nếu hệ thống cần một mã lưu trữ độc lập tên hằng Java, cần mô hình mã riêng và handler phù hợp. Thêm getter `getCode()` vào enum không làm EnumTypeHandler tự chuyển sang dùng getter đó.

## 14. Thay đổi enum là thay đổi hợp đồng dữ liệu

### Thêm một hằng

Phiên bản mới có thể đọc các tên cũ và thêm tên mới. Nhưng phiên bản cũ chưa biết hằng mới có thể lỗi nếu đọc dữ liệu do phiên bản mới ghi.

Khi có nhiều phiên bản ứng dụng chạy song song, cần phối hợp khả năng đọc trước khi cho phép ghi tên mới. Ràng buộc CHECK, quy tắc nghiệp vụ và các hệ thống đọc dữ liệu khác cũng cần được xem cùng thay đổi.

### Đổi tên một hằng

Đổi CREATED thành NEW trong Java không tự cập nhật các hàng chứa CREATED. Một refactor được IDE xử lý trong source không phải migration dữ liệu.

Một lộ trình có thể cần:

1. Thiết kế giai đoạn đọc tương thích với biểu diễn cũ và mới nếu có yêu cầu triển khai liên tục.
2. Cập nhật các ràng buộc và đường ghi theo kế hoạch.
3. Chuyển đổi dữ liệu đã lưu.
4. Kiểm tra các consumer còn đọc tên cũ trước khi kết thúc giai đoạn tương thích.

Nếu cần chấp nhận đồng thời hai tên khác nhau như cùng một trạng thái, quy tắc name()/valueOf mặc định có thể chưa đủ; cần chiến lược chuyển đổi có chủ đích.

### Xóa một hằng

Xóa CANCELLED trong Java khi bảng vẫn có dữ liệu CANCELLED tạo ra giá trị không biết với phiên bản mới. Cần giải quyết dữ liệu và ý nghĩa lịch sử trước khi bỏ khả năng đọc.

### Đổi nhãn hiển thị

Đổi “Đã thanh toán” sang một nhãn khác không làm chuỗi PAID đổi nếu handler vẫn dùng name(). Không cần migration trạng thái chỉ vì nhãn giao diện được đổi.

## 15. Lưu ý khi tham số không còn là enum có kiểu

Với bean OrderRecord, getter status có kiểu OrderStatus. Nhưng một map thô có thể chứa:

```java
map.put("status", "PAID");
```

Giá trị đó là String, không phải OrderStatus.PAID. Đừng mặc định MyBatis sẽ tự coi mọi chuỗi có tên giống enum là một instance enum trước khi binding.

Nên chuyển dữ liệu đầu vào sang kiểu Java phù hợp tại ranh giới dịch vụ và xử lý lỗi mã không hợp lệ ở đó. Nếu mapper dùng map vì một lý do cụ thể, kiểu giá trị, javaType và handler phải cùng tương thích.

Việc ép javaType thành enum trong XML không làm một String bất kỳ trở thành một enum nghiệp vụ hợp lệ trong mọi đường thực thi. Khai báo không đúng với giá trị thực tế còn có thể gây lỗi gán hoặc chuyển kiểu.

## 16. Cột enum native cần được đánh giá riêng

Ví dụ trong bài dùng VARCHAR, nên biểu diễn chuỗi enum đi qua binding ký tự phù hợp.

Một kiểu enum native của cơ sở dữ liệu có thể có tên kiểu, quy tắc ép kiểu và cơ chế JDBC riêng. Chỉ vì nhãn native cũng là PAID không có nghĩa cùng một placeholder VARCHAR luôn được cơ sở dữ liệu chấp nhận ở mọi phép gán hoặc so sánh.

Khi chọn kiểu native, cần đánh giá SQL, JDBC driver và handler hoặc phép cast phù hợp. Không sao chép ví dụ VARCHAR rồi kết luận mọi loại cột có chữ enum đều dùng cùng một cấu hình không cần thay đổi.

Các annotation của một công nghệ persistence khác cũng không tự quyết định TypeHandler của MyBatis. Hợp đồng thực sự nằm ở mapper và cấu hình MyBatis đang được sử dụng.

## 17. Những lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Bảng lưu PAID nhưng log in nhãn tiếng Việt | Log đang gọi toString trong khi handler ghi name() |
| Đọc chuỗi paid bị lỗi | Giá trị có khớp đúng tên và cách viết hoa/thường của enum không |
| Đọc tên có khoảng trắng bị lỗi | Dữ liệu có cần được chuẩn hóa trước khi dùng handler nghiêm ngặt không |
| Thêm UNKNOWN nhưng mã mới vẫn lỗi | Có đang mong một nhánh fallback mà EnumTypeHandler không cung cấp không |
| Ghi được nhưng đọc lại lỗi | Hai chiều có dùng cùng biểu diễn tên/ordinal/mã riêng không |
| Đổi nhãn giao diện nhưng tưởng phải đổi dữ liệu | Có đang nhầm label hoặc toString với name() không |
| Đổi tên hằng rồi dữ liệu cũ không đọc được | Chưa có migration hoặc chiến lược tương thích |
| Handler không được chọn như dự tính | Kiểu Java thực tế, defaultEnumTypeHandler và các đăng ký cục bộ |
| NULL bị xem như trạng thái CREATED | Có giá trị khởi tạo hoặc quy tắc ứng dụng khác ngoài handler không |
| Điều kiện status bằng NULL không tìm thấy hàng | SQL đang dùng phép bằng thay vì IS NULL cho nhánh đó |

Khi chẩn đoán, nên đối chiếu chuỗi thật trong cột, lớp enum của giá trị đích và handler thực sự áp dụng. Một thuộc tính tên status có thể có nhiều kiểu hoặc quy tắc trong những mapper khác nhau.

## 18. Bài tập thực hành

Với schema và mapper của bài:

1. Insert một đơn PAID, đọc lại bằng session mới và đối chiếu name(), label, toString cùng chuỗi lưu trong bảng.
2. Đọc bản ghi status NULL, phân biệt đối tượng có thuộc tính NULL với việc không có bản ghi theo ID.
3. Tìm các đơn PAID và các đơn status NULL bằng findByStatus; chỉ ra vì sao nhánh SQL khác nhau.
4. Override nhãn hoặc toString của enum và xác định phần hợp đồng lưu trữ vẫn giữ nguyên.
5. Trong một tập dữ liệu thực hành riêng cho phép giá trị legacy, phân tích chuỗi sai tên hoặc khác chữ hoa/thường và đường lỗi khi đọc.
6. So sánh đổi thứ tự hằng với đổi tên hằng khi dùng ánh xạ theo name().
7. Thiết kế cấu hình chỉ một enum dùng EnumTypeHandler trong khi ứng dụng có mặc định khác, bảo đảm cả parameter và result mapping nhất quán.
8. Lập một kế hoạch thêm trạng thái mới khi phiên bản cũ và mới có thể cùng đọc bảng trong giai đoạn triển khai.

EnumTypeHandler phù hợp khi tên hằng Java được chọn làm biểu diễn lưu trữ ổn định và dữ liệu tuân thủ đúng tên đó. Khi kiểu Java, cột ký tự, cấu hình handler và vòng đời thay đổi enum cùng giữ một hợp đồng, MyBatis có thể chuyển enum qua JDBC một cách rõ ràng và nhất quán.