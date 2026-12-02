# Ngăn SQL động tạo UPDATE hoặc DELETE không có điều kiện

Một câu SQL động có thể hợp lệ về cú pháp nhưng tác động rộng hơn dự kiến. Trong MyBatis, điều này thường xảy ra khi tất cả điều kiện trong `<where>` đều nằm trong các nhánh `<if>`. Khi các nhánh không được chọn, `<where>` không tạo ra từ khóa `WHERE`, còn câu `UPDATE` hoặc `DELETE` vẫn được thực thi.

Ví dụ, một thao tác dự kiến xóa các đơn hàng của một khách hàng có thể trở thành:

```sql
DELETE FROM orders
```

Mục tiêu trong chương **SQL động** của module **MYBATIS** là thiết kế để đầu vào thiếu hoặc không hợp lệ dẫn tới từ chối thao tác hoặc không khớp hàng nào, thay vì âm thầm mở rộng tập dữ liệu bị tác động.

Điều cần bảo đảm không chỉ là “SQL có chữ WHERE”. Đó là **mỗi thao tác ghi chỉ tác động đúng phạm vi mà hợp đồng nghiệp vụ cho phép**.

## 1. Cách một câu lệnh mất điều kiện

Xét mapper sau:

```xml
<delete id="deleteOrders">
    DELETE FROM orders
    <where>
        <if test="customerId != null">
            AND customer_id = #{customerId}
        </if>
        <if test="status != null">
            AND status = #{status}
        </if>
    </where>
</delete>
```

Nếu có ít nhất một tham số, mapper tạo một phần `WHERE`. Nếu cả hai tham số đều `null`, không nhánh nào sinh SQL:

```sql
DELETE FROM orders
```

`<where>` đang làm đúng chức năng của nó: không tạo mệnh đề `WHERE` rỗng. Nó không biết đây là một lệnh xóa cần bị chặn.

Vấn đề tương tự xảy ra với cập nhật:

```xml
<update id="changeStatus">
    UPDATE orders
    SET status = #{newStatus}
    <where>
        <if test="id != null">
            AND id = #{id}
        </if>
    </where>
</update>
```

Khi `id=null`:

```sql
UPDATE orders
SET status = ?
```

Việc bổ sung một điều kiện tùy chọn mới không xử lý được gốc rễ. Cần quy định rõ điều kiện nào bắt buộc phải tồn tại.

## 2. Xác định hợp đồng chọn hàng trước khi viết mapper

Các thao tác khác nhau cần các điều kiện khác nhau:

| Thao tác | Phạm vi cần giữ |
| --- | --- |
| Sửa một đơn hàng | ID hoặc khóa duy nhất, cùng phạm vi tenant nếu có. |
| Xóa một tập đơn hàng | Tập ID không rỗng, cùng phạm vi được phép. |
| Cập nhật có kiểm soát đồng thời | Khóa xác định hàng và version mong đợi. |
| Đóng các bản ghi hết hạn | Phạm vi nghiệp vụ cùng mốc thời gian bắt buộc. |
| Thao tác quản trị nhiều hàng | Một hợp đồng riêng, quyền riêng và giới hạn rõ ràng. |

Không nên dùng một phương thức kiểu `deleteByOptionalFilters` cho cả xóa một hàng, xóa một nhóm và dọn dữ liệu toàn hệ thống.

Tên phương thức nên phản ánh phạm vi, chẳng hạn:

```java
deleteById(...)
deleteByIds(...)
updateStatusByIdAndVersion(...)
deleteExpiredTemporaryOrders(...)
```

Từ hợp đồng đó, xác định đầu vào nào phải bị từ chối trước khi gọi Mapper và điều kiện nào phải luôn có trong SQL.

## 3. Giữ điều kiện bắt buộc là phần tĩnh của SQL

Nếu thao tác chỉ được xóa một đơn hàng, ID không phải bộ lọc tùy chọn.

```java
public interface OrderMapper {
    int deleteById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

```xml
<delete id="deleteById">
    DELETE FROM orders
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</delete>
```

Dù ứng dụng thay đổi các bộ lọc khác, hai predicate xác định phạm vi vẫn tồn tại.

Cách này dễ đánh giá hơn:

```xml
<where>
    <if test="tenantId != null">
        AND tenant_id = #{tenantId}
    </if>
    <if test="id != null">
        AND id = #{id}
    </if>
</where>
```

Nếu một tham số là bắt buộc, đừng biểu diễn nó trong mapper như một lựa chọn có thể bỏ.

### Phạm vi tenant không thay thế ID

Câu sau vẫn có thể xóa rất nhiều hàng:

```sql
DELETE FROM orders
WHERE tenant_id = ?
```

Nó có `WHERE`, nhưng không đáp ứng hợp đồng “xóa một đơn hàng”.

Tương tự, `WHERE deleted = FALSE` hoặc `WHERE status = 'DRAFT'` có thể khớp phần lớn dữ liệu. Cần giữ predicate xác định hàng hoặc tập hàng, không chỉ giữ một điều kiện bất kỳ.

### Tham số phạm vi phải có nguồn đáng tin cậy

`tenantId` cần được xác định từ ngữ cảnh truy cập đã được xác thực. Không coi việc client gửi một tenant ID là đủ để cho phép thao tác trong tenant đó.

Kiểu `long` tránh trạng thái `null` ở chữ ký, nhưng không chứng minh rằng giá trị đúng nghiệp vụ hoặc đúng quyền. Các ràng buộc về miền giá trị và quyền vẫn cần được xử lý ở tầng ứng dụng.

## 4. Kiểm tra đầu vào trước khi tạo SQL

Một command sửa trạng thái có thể chứa:

```java
public class ChangeStatusCommand {
    private Long orderId;
    private Long expectedVersion;
    private String newStatus;

    // Getter và setter.
}
```

Service kiểm tra các giá trị bắt buộc trước khi gọi Mapper:

```java
@Transactional
public void changeStatus(ChangeStatusCommand command) {
    if (command == null) {
        throw new IllegalArgumentException("command is required");
    }

    if (command.getOrderId() == null
            || command.getOrderId() <= 0) {
        throw new IllegalArgumentException("orderId is invalid");
    }

    if (command.getExpectedVersion() == null
            || command.getExpectedVersion() < 0) {
        throw new IllegalArgumentException(
            "expectedVersion is invalid"
        );
    }

    if (command.getNewStatus() == null
            || command.getNewStatus().isBlank()) {
        throw new IllegalArgumentException(
            "newStatus is required"
        );
    }

    long tenantId = tenantContext.requiredTenantId();

    int affected = orderMapper.updateStatus(
        tenantId,
        command.getOrderId(),
        command.getExpectedVersion(),
        command.getNewStatus()
    );

    if (affected != 1) {
        throw new IllegalStateException(
            "Order update did not match the expected row"
        );
    }
}
```

Ví dụ giả định ID hợp lệ phải dương, version bắt đầu từ 0 và `tenantContext` cung cấp tenant hiện tại đã được xác thực. Những quy tắc miền giá trị này cần được điều chỉnh theo ứng dụng thực tế.

Ngoài việc không rỗng, trạng thái mới còn cần nằm trong tập giá trị được phép và tuân thủ quy tắc chuyển trạng thái nghiệp vụ.

### Mapper cập nhật có version

```java
int updateStatus(
    @Param("tenantId") long tenantId,
    @Param("id") long id,
    @Param("expectedVersion") long expectedVersion,
    @Param("newStatus") String newStatus
);
```

```xml
<update id="updateStatus">
    UPDATE orders
    SET status = #{newStatus},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
</update>
```

Các điều kiện không bị xóa khỏi SQL khi đầu vào thiếu. Cột version hỗ trợ kiểm soát cập nhật cạnh tranh; nó không thay thế ID hoặc điều kiện tenant.

Schema cần có khóa hoặc ràng buộc duy nhất bảo đảm phạm vi ID tương ứng chỉ xác định tối đa một hàng.

Nếu không khớp hàng nào, nguyên nhân có thể là bản ghi không tồn tại trong phạm vi truy cập hoặc version đã thay đổi. Cách phản hồi ra bên ngoài cần theo chính sách nghiệp vụ và quyền truy cập, không mặc định tiết lộ dữ liệu thuộc tenant khác.

## 5. SQL động có thể nằm ở SET, còn phạm vi WHERE vẫn cố định

Một thao tác patch thường cần chọn cột được cập nhật:

```xml
<update id="patchById">
    UPDATE orders
    <set>
        <if test="patch.status != null">
            status = #{patch.status},
        </if>
        <if test="patch.customerNotePresent">
            customer_note =
                #{patch.customerNote,jdbcType=VARCHAR},
        </if>
        version = version + 1
    </set>
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
</update>
```

Mapper có các tham số được đặt tên `tenantId`, `id`, `expectedVersion`, `patch`. Service phải bảo đảm `patch` không `null` và dữ liệu hợp lệ.

Hai phần có trách nhiệm khác nhau:

- `<set>` ghép các cột được chọn và xử lý dấu phẩy.
- `WHERE` tĩnh giữ phạm vi hàng được cập nhật.

Ở đây `customerNotePresent` là cờ biểu thị client có yêu cầu sửa ghi chú. Giá trị `customerNote=null` có thể là yêu cầu xóa ghi chú, nên chỉ kiểm tra `customerNote != null` sẽ không đủ để biểu diễn patch.

Service cũng cần từ chối patch không có thay đổi nghiệp vụ nào. Việc luôn tăng version giúp phần `SET` tồn tại, nhưng không phải lý do để chấp nhận một yêu cầu rỗng ngoài hợp đồng.

Nếu không có cột tĩnh nào trong `<set>` và tất cả nhánh bị bỏ, câu UPDATE có thể sai cú pháp. Đó là một lỗi khác với thiếu `WHERE`; cả tập cột cập nhật lẫn tập hàng bị tác động đều cần được kiểm soát riêng.

## 6. Tập ID rỗng phải dẫn tới không tác động hàng nào

Một mapper xóa theo tập ID dễ bị sửa sai theo cách sau:

```xml
<delete id="deleteByIds">
    DELETE FROM orders
    <where>
        tenant_id = #{tenantId}

        <if test="ids != null and !ids.isEmpty()">
            AND id IN
            <foreach collection="ids"
                     item="id"
                     open="("
                     separator=","
                     close=")">
                #{id}
            </foreach>
        </if>
    </where>
</delete>
```

Khi `ids` rỗng, mệnh đề `IN` biến mất:

```sql
DELETE FROM orders
WHERE tenant_id = ?
```

Nó tránh được lỗi `IN ()`, nhưng đã biến “xóa các ID này” thành “xóa toàn bộ đơn hàng của tenant”.

### Cách 1: xử lý tập rỗng ở service

```java
@Transactional
public int deleteOrders(List<Long> ids) {
    if (ids == null) {
        throw new IllegalArgumentException("ids is required");
    }

    if (ids.isEmpty()) {
        return 0;
    }

    if (ids.stream().anyMatch(id -> id == null || id <= 0)) {
        throw new IllegalArgumentException("ids contains invalid value");
    }

    long tenantId = tenantContext.requiredTenantId();

    return orderMapper.deleteByIds(tenantId, ids);
}
```

Ví dụ coi `null` là lỗi và tập rỗng là thao tác không làm gì. Có thể chọn từ chối cả tập rỗng nếu nghiệp vụ yêu cầu, nhưng không được dùng nó để mở rộng phạm vi.

Cần thêm giới hạn số lượng ID và xác thực quyền theo hợp đồng. Nếu dữ liệu đầu vào có thể bị thay đổi đồng thời, nên chuẩn bị một bản dữ liệu ổn định trước khi xác thực và thực thi.

### Cách 2: giữ nhánh không khớp trong mapper

Một mapper có thể phòng vệ thêm bằng `<choose>`:

```java
int deleteByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);
```

```xml
<delete id="deleteByIds">
    DELETE FROM orders
    WHERE tenant_id = #{tenantId}

    <choose>
        <when test="ids != null and !ids.isEmpty()">
            AND id IN
            <foreach collection="ids"
                     item="id"
                     open="("
                     separator=","
                     close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
</delete>
```

Khi danh sách thiếu hoặc rỗng:

```sql
DELETE FROM orders
WHERE tenant_id = ?
  AND 1 = 0
```

Không hàng nào được chọn. Service vẫn có thể phân biệt lỗi đầu vào với thao tác rỗng, thay vì luôn trả thành công một cách âm thầm.

`nullable="true"` trên `<foreach>` chỉ liên quan tới xử lý collection `null` ở các phiên bản hỗ trợ. Nó không tự tạo predicate luôn sai và không bảo đảm phạm vi xóa.

## 7. Những mẫu có WHERE nhưng vẫn nguy hiểm

### WHERE 1 = 1

```xml
DELETE FROM orders
WHERE 1 = 1
<if test="id != null">
    AND id = #{id}
</if>
```

Khi thiếu ID, điều kiện nền luôn đúng. Từ khóa `WHERE` tồn tại nhưng mọi hàng vẫn có thể bị xóa.

`WHERE 1 = 1` có thể tiện cho việc nối điều kiện ở một số truy vấn, nhưng không phải biện pháp bảo vệ thao tác ghi.

### Tham số null làm điều kiện trở thành tùy chọn

```sql
DELETE FROM orders
WHERE (? IS NULL OR id = ?)
```

Nếu hai placeholder đều nhận ID `NULL`, nhánh `? IS NULL` đúng. Predicate không còn giới hạn theo ID.

Đây có thể là một mẫu có chủ định cho bộ lọc tìm kiếm, nhưng không phù hợp khi ID là điều kiện bắt buộc của thao tác xóa.

### OR làm thoát khỏi phạm vi tenant

```sql
UPDATE orders
SET status = ?
WHERE tenant_id = ?
  AND id = ?
   OR status = 'DRAFT'
```

Do độ ưu tiên của `AND` và `OR`, nhánh `status = 'DRAFT'` có thể khớp dữ liệu ngoài tenant.

Nếu nghiệp vụ thật sự cần một nhóm lựa chọn, phải nhóm rõ:

```sql
WHERE tenant_id = ?
  AND (id = ? OR external_reference = ?)
```

Dấu ngoặc chỉ giữ cấu trúc logic. Từng nhánh trong nhóm vẫn phải phù hợp hợp đồng chọn hàng.

### Điều kiện tồn tại ở sai cấp truy vấn

Một statement có thể chứa từ khóa `WHERE` trong subquery nhưng phần UPDATE hoặc DELETE bên ngoài vẫn không có giới hạn mong muốn.

Vì vậy, kiểm tra đơn giản bằng cách tìm chuỗi `"WHERE"` không đủ để chứng minh câu lệnh an toàn.

## 8. Kiểm tra số hàng là lớp phát hiện, không phải bộ chặn trước SQL

Mapper cập nhật hoặc xóa thông thường có thể trả về số hàng bị tác động:

```java
int affected = mapper.deleteById(tenantId, id);

if (affected != 1) {
    throw new IllegalStateException("Unexpected affected row count");
}
```

Kiểm tra này có ích, nhưng diễn ra **sau khi SQL đã được thực thi**.

Nếu một câu lệnh sai đã tác động 10.000 hàng, việc phát hiện số hàng không tự hoàn tác thay đổi. Cần có giao dịch đang hoạt động và lỗi phải dẫn tới rollback phù hợp.

Cũng cần hiểu cách JDBC driver và cơ sở dữ liệu báo số hàng cho UPDATE: có môi trường phân biệt số hàng khớp với số hàng thực sự thay đổi. Một cập nhật gán lại cùng giá trị có thể không có cùng số đếm trong mọi cấu hình.

Ví dụ có `version = version + 1` làm mỗi hàng khớp có thay đổi rõ ràng, nhưng vẫn cần kiểm tra hợp đồng driver, trigger và cơ sở dữ liệu thực tế.

Với executor `BATCH`, giá trị trả về tức thời của từng lần gọi không nhất thiết là số hàng cuối cùng. Phải xem kết quả sau khi flush batch. Không áp dụng máy móc kiểm tra `affected == 1` ngay sau từng lời gọi trong chế độ đó.

## 9. Giao dịch phải bao phủ thực thi và kiểm tra

Với MyBatis tích hợp Spring:

```java
@Transactional
public void deleteOne(long id) {
    long tenantId = tenantContext.requiredTenantId();

    int affected = orderMapper.deleteById(tenantId, id);

    if (affected != 1) {
        throw new IllegalStateException(
            "Delete did not affect exactly one row"
        );
    }
}
```

Ví dụ giả định:

- Lời gọi đi qua cơ chế transaction của Spring.
- MyBatis sử dụng đúng DataSource và cấu hình transaction tích hợp.
- Exception không bị bắt rồi nuốt trước khi cơ chế giao dịch xử lý.
- Schema bảo đảm khóa mục tiêu xác định tối đa một hàng.

Với cơ chế Spring thông thường, runtime exception dẫn tới rollback theo quy tắc mặc định; nếu ứng dụng dùng checked exception hoặc quy tắc rollback khác, cần cấu hình phù hợp.

Nếu dùng `SqlSession` trực tiếp, cần quản lý giao dịch rõ ràng:

```java
try (SqlSession session =
         sqlSessionFactory.openSession(false)) {
    try {
        OrderMapper mapper =
            session.getMapper(OrderMapper.class);

        int affected = mapper.deleteById(tenantId, id);

        if (affected != 1) {
            throw new IllegalStateException(
                "Unexpected affected row count"
            );
        }

        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

Không commit trước khi kiểm tra kết quả. Trong chế độ autocommit, một exception Java được ném sau lời gọi có thể đến quá muộn để rollback câu lệnh đã commit.

Giao dịch vẫn là lớp cuối để giữ tính nguyên tử, không phải lý do chấp nhận một mapper có thể tùy tiện mất phạm vi.

## 10. SELECT đếm trước không loại bỏ mọi rủi ro

Một chiến lược có thể là:

1. Chạy `SELECT COUNT(*)` theo điều kiện.
2. Nếu số lượng nằm trong giới hạn thì chạy UPDATE hoặc DELETE.

Bước xem trước hữu ích cho một số tác vụ quản trị, nhưng có hai giới hạn:

- SELECT và câu ghi có thể dùng predicate khác nhau do lỗi triển khai.
- Dữ liệu có thể thay đổi giữa hai lần thực thi.

Không nên coi một lần đếm nhỏ là bằng chứng rằng câu ghi sau đó chắc chắn tác động đúng số hàng đó.

Nếu cần chọn một tập cụ thể rồi thao tác trên tập đó, có thể xác định tập khóa và dùng chính tập khóa ấy ở câu ghi, kèm phạm vi truy cập bắt buộc. Tính nhất quán giữa bước chọn và bước ghi còn phụ thuộc giao dịch, mức cô lập, khóa và kiểm soát đồng thời.

Với một thao tác theo ID, cách đơn giản hơn thường là giữ ID trong WHERE và kiểm tra kết quả trong cùng giao dịch.

## 11. Chặn bổ sung ở tầng SQL và cơ sở dữ liệu

MyBatis không mặc định biến mọi câu UPDATE hoặc DELETE thiếu WHERE thành lỗi. Nếu dự án cần một lớp kiểm tra chung, có thể bổ sung quy tắc trước khi statement được thực thi.

Một bộ chặn có ích nên:

- Kiểm tra SQL cuối cùng sau khi các nhánh động được giải quyết.
- Phân biệt loại statement và phạm vi tác động.
- Hiểu cấu trúc SQL thay vì chỉ tìm chuỗi.
- Có chính sách riêng cho thao tác quản trị nhiều hàng đã được cho phép.
- Được kiểm chứng với dialect thực tế và những cú pháp mà dự án sử dụng.

Biểu thức chính quy hoặc phép `contains("WHERE")` dễ bị đánh lừa bởi comment, literal, subquery hoặc CTE. Nếu dùng bộ phân tích SQL, cần bảo đảm nó hỗ trợ dialect và không âm thầm bỏ qua những câu không hiểu.

Lớp chặn chung chỉ là phòng vệ bổ sung. Nó không biết đầy đủ hợp đồng nghiệp vụ như “được sửa một đơn hàng thuộc tenant hiện tại”.

Ở cơ sở dữ liệu, có thể áp dụng quyền tài khoản tối thiểu hoặc cơ chế giới hạn hàng khi hệ quản trị hỗ trợ và dự án thiết kế chính sách tương ứng. Quyền UPDATE hoặc DELETE trên một bảng, tự nó, thường không giới hạn câu lệnh chỉ được tác động một hàng.

Không dựa duy nhất vào một tùy chọn “safe updates” trong công cụ làm việc cá nhân, vì session JDBC của ứng dụng có thể có cấu hình khác.

## 12. Tách thao tác nhiều hàng có chủ định

Có những công việc cần cập nhật hoặc xóa nhiều hàng, chẳng hạn dọn đơn tạm đã hết hạn. Không nên buộc chúng đi qua một mapper “xóa theo ID” với cờ bỏ qua mọi kiểm tra.

Hãy tạo một hợp đồng riêng với phạm vi rõ ràng:

```java
int deleteExpiredTemporaryOrders(
    @Param("tenantId") long tenantId,
    @Param("cutoff") Instant cutoff
);
```

```xml
<delete id="deleteExpiredTemporaryOrders">
    DELETE FROM orders
    WHERE tenant_id = #{tenantId}
      AND temporary = TRUE
      AND expires_at &lt; #{cutoff}
</delete>
```

Ví dụ yêu cầu `cutoff` bắt buộc, kiểu cột thời gian và cách ánh xạ `Instant` phải phù hợp cấu hình MyBatis cùng cơ sở dữ liệu.

Quyền chạy thao tác, giới hạn thời điểm cutoff, kích thước mỗi đợt và giao dịch cần được thiết kế theo tác vụ đó. Tên phương thức và điều kiện tĩnh cho thấy đây là thao tác nhiều hàng có chủ định, không phải hệ quả khi tham số tùy chọn biến mất.

## 13. Kiểm chứng những trường hợp dễ làm mở rộng phạm vi

Một mapper ghi cần được kiểm chứng bằng cả hình dạng SQL và dữ liệu sau thực thi.

| Tình huống | Kỳ vọng |
| --- | --- |
| Thiếu ID bắt buộc | Bị từ chối trước Mapper hoặc không thể biến thành thao tác rộng. |
| Tập ID rỗng | Không thực thi hoặc tác động 0 hàng theo hợp đồng. |
| Tập ID chứa `null` hoặc giá trị không hợp lệ | Được xử lý rõ, không âm thầm mở rộng phạm vi. |
| Thiếu tenant | Bị từ chối, predicate tenant không bị bỏ. |
| ID thuộc tenant khác | Không bị sửa hoặc xóa. |
| Version sai | Không cập nhật hàng và phản hồi theo hợp đồng. |
| Patch rỗng | Bị từ chối nếu không được phép. |
| Các nhánh tùy chọn đều sai | Điều kiện bắt buộc vẫn có trong SQL. |
| Có nhóm OR | Không thoát khỏi phạm vi bắt buộc. |
| Số hàng khác kỳ vọng | Phát hiện và rollback trong giao dịch phù hợp. |

Dữ liệu kiểm thử nên có:

- Hàng mục tiêu.
- Hàng không phải mục tiêu nhưng có trạng thái tương tự.
- Dữ liệu của ít nhất một tenant khác khi hệ thống có tenant.
- Các hàng nằm sát ranh giới thời gian nếu thao tác theo cutoff.

Sau câu lệnh, không chỉ kiểm tra hàng mục tiêu đã thay đổi. Hãy xác nhận các hàng không được phép tác động vẫn giữ nguyên.

Có thể kiểm tra `BoundSql` để xem SQL động được tạo khi tham số thiếu hoặc rỗng. Tuy nhiên, kiểm tra chuỗi SQL không thay thế kiểm thử tích hợp với cơ sở dữ liệu và ranh giới giao dịch thực tế.

## 14. Các nguyên tắc cần giữ trong thiết kế

Một luồng cập nhật hoặc xóa đáng tin cậy nên thể hiện được chuỗi trách nhiệm:

```text
Xác định phạm vi và quyền
          |
          v
Xác thực tham số bắt buộc
          |
          v
Dựng SQL giữ predicate bắt buộc
          |
          v
Thực thi trong giao dịch phù hợp
          |
          v
Kiểm tra kết quả trước commit
```

Trong mapper:

- Giữ ID, tenant, version hoặc điều kiện nghiệp vụ bắt buộc ngoài các nhánh có thể bị bỏ.
- Quy định đầu vào rỗng dẫn tới lỗi hoặc không tác động, không dẫn tới tập lớn hơn.
- Bind giá trị bằng `#{...}`, không chèn predicate do client cung cấp bằng `${...}`.
- Không dùng sự tồn tại của từ khóa WHERE làm tiêu chuẩn duy nhất.
- Tách thao tác một hàng, một tập khóa và thao tác bảo trì nhiều hàng thành những hợp đồng rõ ràng.

SQL động vẫn có thể linh hoạt ở các cột hoặc bộ lọc phụ. Phạm vi được phép ghi cần giữ như một bất biến của thao tác, để thiếu dữ liệu đầu vào không thể âm thầm trở thành quyền sửa hoặc xóa nhiều dữ liệu hơn.
