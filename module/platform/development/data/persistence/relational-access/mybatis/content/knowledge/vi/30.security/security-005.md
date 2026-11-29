# Áp dụng điều kiện phân quyền và phân tách đơn vị thuê

Trong ứng dụng nhiều đơn vị thuê, một câu SQL bind tham số đúng vẫn có thể trả dữ liệu của đơn vị khác nếu thiếu điều kiện phạm vi. Tương tự, người dùng đã đăng nhập không tự được phép đọc hoặc sửa mọi bản ghi trong tenant của họ.

Với MyBatis, cần đưa các điều kiện phân quyền và tenant vào thiết kế mapper, SQL, giao dịch và cache. Mục tiêu là mỗi đường truy cập dữ liệu đều thực hiện đúng phạm vi đã được xác định, kể cả truy vấn danh sách, cập nhật theo ID, thao tác theo lô và các query phụ.

Bài này lấy mô hình dùng chung bảng với cột `tenant_id` làm ví dụ chính. Tenant là đơn vị thuê hoặc tổ chức có dữ liệu cần tách biệt theo hợp đồng của ứng dụng.

## 1. Phân biệt xác thực, quyền thao tác và phạm vi bản ghi

| Lớp kiểm soát | Câu hỏi |
|---|---|
| Xác thực | Chủ thể đang gọi là ai? |
| Quyền chức năng | Chủ thể có được gọi thao tác đọc, sửa, xuất hoặc quản trị không? |
| Tenant | Thao tác đang áp dụng trong đơn vị thuê nào và chủ thể có quyền vào đó không? |
| Quyền bản ghi | Trong tenant đó, chủ thể được thao tác trên những bản ghi nào? |
| Quyền trường dữ liệu | Những cột hoặc thuộc tính nào được đọc/thay đổi? |

Ví dụ, người dùng có quyền xem đơn hàng nhưng chỉ được xem đơn mình phụ trách. Quản lý có thể xem mọi đơn trong một tenant, nhưng không vì vậy mà được xem tenant khác.

Các lớp này cần kết hợp. Chỉ kiểm tra một role ở controller không thay thế điều kiện bản ghi trong truy vấn, nhất là khi cùng service được gọi từ job, message handler hoặc một API khác.

## 2. Tenant phải đến từ một ngữ cảnh được xác nhận

Client có thể gửi tenant đang chọn trong path, header hoặc request body. Giá trị đó là một yêu cầu chọn ngữ cảnh, không phải bằng chứng có quyền.

Một luồng hợp lý:

```text
Thông tin xác thực
  -> xác định actor
  -> lấy tenant được yêu cầu
  -> kiểm tra actor còn có quyền vào tenant
  -> tạo ngữ cảnh truy cập nội bộ
  -> service kiểm tra thao tác
  -> mapper nhận tenant/actor đã được xác nhận
```

Không nhận một DTO từ request rồi chuyển nguyên `tenantId`, `actorId` hoặc `isAdmin` của DTO xuống mapper như nguồn quyền đáng tin cậy.

Ngữ cảnh nội bộ nên biểu diễn đủ thông tin cần dùng và được giữ ổn định trong một thao tác. Nếu thiếu ngữ cảnh bắt buộc, từ chối thao tác; không tự chọn tenant mặc định, tenant đầu tiên hoặc bỏ điều kiện tenant.

Danh tính đã xác thực cũng không bảo đảm membership chưa bị thu hồi. Cơ chế kiểm tra và cache quyền phải đáp ứng yêu cầu về độ mới của quyền trong hệ thống.

## 3. Một điều kiện tenant bắt buộc trong query cơ bản

Mapper đọc một đơn của người phụ trách:

```java
public interface OrderQueryMapper {
    OrderDetailView findOwnedOrder(
        @Param("tenantId") long tenantId,
        @Param("actorId") long actorId,
        @Param("orderId") long orderId
    );
}
```

SQL:

```xml
<select id="findOwnedOrder" resultMap="orderDetailMap">
  SELECT
    o.id,
    o.order_code,
    o.state,
    o.total_amount
  FROM purchase_order o
  WHERE o.tenant_id = #{tenantId}
    AND o.owner_id = #{actorId}
    AND o.id = #{orderId}
    AND o.deleted_at IS NULL
</select>
```

Ở đây:

- Tenant giới hạn đơn vị dữ liệu.
- Owner giới hạn bản ghi trong tenant.
- ID chọn đối tượng cần đọc.
- `deleted_at` là một quy tắc hiển thị khác, không thay cho tenant hay owner.

Dùng `#{...}` để bind các giá trị. Binding ngăn dữ liệu trở thành cú pháp SQL, còn các điều kiện hiện diện trong query mới thực thi nghĩa phạm vi đã thiết kế.

Không dựa vào giả định “ID rất khó đoán” hoặc “ID là duy nhất toàn hệ thống” để bỏ điều kiện quyền. Một ID hợp lệ của tenant khác vẫn không phải dữ liệu được phép đọc.

## 4. Quyền xem toàn tenant nên có đường gọi rõ

Có thể tách hai phương thức:

```text
findOwnedOrder(tenantId, actorId, orderId)
findOrderInTenant(tenantId, orderId)
```

Service chỉ gọi phương thức thứ hai sau khi xác nhận quyền xem toàn tenant. Dù xem toàn tenant, query vẫn giữ `tenant_id`.

Cách khác là một criteria nội bộ biểu diễn phạm vi bằng một tập giá trị hữu hạn. Nếu dùng SQL động, mọi giá trị không nhận diện phải bị từ chối hoặc dẫn tới không có quyền, thay vì rơi vào nhánh rộng nhất.

Không dùng quy ước như:

```text
actorId = null  -> xem mọi owner
 tenantId = null -> xem mọi tenant
```

cho một mapper được dùng rộng rãi. Một lỗi truyền tham số có thể biến thành mở rộng quyền. Tách đường quản trị hoặc kiểu phạm vi rõ giúp người đọc nhìn thấy nơi quyền được nâng lên.

## 5. Nhóm AND/OR đúng để không thoát phạm vi tenant

Khi quyền đọc gồm “là owner hoặc có grant”, tenant phải áp dụng cho toàn bộ nhóm quyền:

```xml
WHERE o.tenant_id = #{tenantId}
  AND (
    o.owner_id = #{actorId}
    OR EXISTS (
      SELECT 1
      FROM order_access_grant g
      WHERE g.tenant_id = o.tenant_id
        AND g.order_id = o.id
        AND g.actor_id = #{actorId}
        AND g.permission_code = 'ORDER_READ'
    )
  )
```

Không viết logic theo kiểu:

```text
 tenant phù hợp AND là owner OR có grant
```

rồi hy vọng SQL hiểu tenant áp dụng cho cả hai nhánh. Dấu ngoặc phải diễn đạt đúng cấu trúc quyền.

Nếu grant có thời hạn, trạng thái hoặc bị thu hồi, query hoặc cơ chế quyền tương ứng phải kiểm tra các yếu tố đó. Không chỉ kiểm tra rằng từng có một hàng grant tồn tại.

`EXISTS` thường diễn đạt tốt điều kiện có quyền và tránh nhân một hàng đơn thành nhiều hàng khi có nhiều grant phù hợp. Tuy nhiên, vẫn cần kiểm tra index và kế hoạch thực thi theo dữ liệu thật.

## 6. Join và query con phải giữ quan hệ tenant

Đọc đơn kèm items:

```xml
SELECT
  o.id AS order_id,
  o.order_code,
  i.id AS item_id,
  i.product_name_snapshot,
  i.quantity
FROM purchase_order o
LEFT JOIN order_item i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.id
WHERE o.tenant_id = #{tenantId}
  AND o.owner_id = #{actorId}
  AND o.id = #{orderId}
```

Không chỉ kiểm tra bảng parent rồi join child bằng một ID có thể trùng giữa tenant. Điều kiện join cần phản ánh đúng khóa và mô hình dữ liệu.

Với query children riêng, cũng cần tenant:

```xml
WHERE i.tenant_id = #{tenantId}
  AND i.order_id IN
  <foreach collection="authorizedOrderIds"
           item="orderId"
           open="(" separator="," close=")">
    #{orderId}
  </foreach>
```

Danh sách parent phải đến từ một bước đã xác định phạm vi quyền theo thiết kế, không chỉ đổi tên danh sách request thành `authorizedOrderIds`.

Khi danh sách rỗng, service trả ngay hoặc mapper có nhánh không trả hàng. Không bỏ điều kiện ID và đọc toàn bộ children của tenant ngoài ý định.

## 7. Danh sách, count, tổng hợp và export phải cùng chính sách

Một API có thể giữ query dữ liệu đúng nhưng query count thiếu điều kiện owner. Dù không trả bản ghi chi tiết, tổng số vẫn có thể làm lộ thông tin ngoài phạm vi.

Những đường cần kiểm tra cùng nhau:

| Đường đọc | Điều cần giữ |
|---|---|
| Danh sách | Chỉ những bản ghi được phép, sort/phân trang đúng |
| Chi tiết | Không đọc theo ID đơn lẻ mà bỏ quyền |
| Count | Đếm cùng tập dữ liệu được phép |
| Tổng hợp | Chỉ cộng/nhóm dữ liệu được phép |
| Export | Không dùng mapper rộng hơn vì bỏ phân trang |
| Autocomplete | Không làm lộ tên hoặc mã của tenant/bản ghi khác |
| Query phụ | Giữ đúng tenant và phạm vi liên quan |

Có thể tái sử dụng một SQL fragment khi ngữ cảnh alias và quyền thật sự giống nhau. Fragment cần có hợp đồng rõ, không trở thành cơ chế chèn điều kiện tùy tiện khiến người đọc không biết query cuối có tenant hay không.

Khi quyền ở các use case khác nhau, cần diễn đạt sự khác nhau thay vì ép mọi query dùng chung một fragment quá tổng quát.

## 8. Kiểm tra điều kiện ngay trong UPDATE hoặc DELETE

Một luồng chỉ “SELECT để kiểm tra quyền, sau đó UPDATE theo ID” có khoảng hở nếu owner, trạng thái hoặc quyền liên quan thay đổi giữa hai bước.

Khi có thể biểu diễn quyền bằng điều kiện dữ liệu, đưa điều kiện cần thiết vào chính câu lệnh ghi:

```xml
<update id="updateOwnedDraftNote">
  UPDATE purchase_order
  SET internal_note = #{note},
      version = version + 1
  WHERE tenant_id = #{tenantId}
    AND id = #{orderId}
    AND owner_id = #{actorId}
    AND state = 'DRAFT'
    AND version = #{expectedVersion}
</update>
```

Service vẫn kiểm tra quyền chức năng trước. Predicate trong UPDATE bổ sung việc chỉ thay đổi hàng còn khớp tenant, owner, trạng thái và version tại thời điểm câu lệnh được database xử lý theo cơ chế đồng thời của nó.

Nếu số hàng tác động không đạt kỳ vọng, không báo thành công như thể dữ liệu đã được cập nhật. Trường hợp không khớp có thể do không tồn tại, không có quyền, sai trạng thái hoặc xung đột version.

Cách phân loại response cần theo hợp đồng API. Không cần truy vấn rộng hơn để tiết lộ cho client rằng ID của tenant khác thật sự tồn tại chỉ nhằm phân biệt lỗi.

Với executor batch, giá trị trả sớm từ lời gọi mapper không nhất thiết là số hàng đã ghi thực tế. Phải xử lý kết quả flush và giao dịch phù hợp trước khi kết luận thao tác thành công.

## 9. INSERT cũng có phạm vi quyền

Không chỉ đọc và cập nhật mới cần tenant. Khi tạo đơn:

- `tenant_id` lấy từ ngữ cảnh đã xác nhận.
- Owner được chọn theo quyền của thao tác, không mặc định tin giá trị request.
- Các khóa liên quan như customer, project hoặc parent phải thuộc phạm vi cho phép.
- Không cho request gán thêm các cột quyền/trạng thái ngoài hợp đồng.

Khi tạo child, có thể kiểm tra parent trong cùng transaction hoặc dùng cấu trúc INSERT từ tập parent đủ điều kiện, tùy thiết kế. Điều quan trọng là ID parent hợp lệ về kiểu không đồng nghĩa parent thuộc tenant và được phép dùng.

Tránh truyền một model có mọi field database từ request xuống `insert`/`update` một cách không kiểm soát. Chọn các cột được ghi và giá trị do hệ thống sở hữu một cách tường minh.

Đây là vấn đề quyền gán trường dữ liệu; `#{...}` vẫn bind an toàn một `tenantId` sai nếu ứng dụng cung cấp giá trị đó.

## 10. Ràng buộc database hỗ trợ giữ dữ liệu đúng tenant

Với ID có phạm vi trong tenant, có thể dùng khóa ghép. Ví dụ cấu trúc rút gọn:

```sql
CREATE TABLE purchase_order (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    order_code VARCHAR(64) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, order_code)
);

CREATE TABLE order_item (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, id)
);
```

Khóa ngoại ghép giúp ngăn một child khai tenant A nhưng tham chiếu parent chỉ tồn tại ở tenant B qua quan hệ đó.

Nó không thay thế phân quyền actor và không tự thêm tenant predicate vào SELECT. Database constraint giữ invariant dữ liệu; mapper và cơ chế quyền quyết định tập hàng được thao tác.

Nếu ID parent duy nhất toàn hệ thống, vẫn cần đánh giá ràng buộc nào bảo đảm `tenant_id` trên child khớp parent. Duy nhất toàn cục của ID và tính nhất quán tenant là hai điều khác nhau.

## 11. Thao tác theo lô cần định nghĩa “toàn bộ” hay “phần được phép”

Giả sử client gửi mười ID, trong đó một ID không được phép. API cần xác định:

- Từ chối toàn bộ yêu cầu và không giữ thay đổi nào?
- Chỉ xử lý các hàng được phép và trả kết quả từng phần?
- Hay dùng một quy tắc khác được mô tả rõ?

Không âm thầm cập nhật chín hàng rồi trả thành công chung nếu hợp đồng yêu cầu mười hàng cùng thành công.

Các câu lệnh vẫn cần tenant và điều kiện quyền. Nếu thực hiện kiểm tra rồi ghi thành nhiều bước, phải thiết kế giao dịch và cơ chế đồng thời tương ứng.

Không so sánh máy móc `affectedRows == ids.size()` trong mọi trường hợp: danh sách có thể trùng ID, cách đếm hàng thay đổi/khớp có thể phụ thuộc loại thao tác và driver, hoặc batch chưa thực thi xong. Chuẩn hóa đầu vào và kiểm chứng hợp đồng số hàng theo môi trường thật.

Với trường hợp cần toàn bộ thành công, phát hiện kết quả không đạt phải dẫn tới hành vi rollback theo thiết kế, không chỉ ghi một cảnh báo rồi commit phần còn lại.

## 12. Không tin cache chỉ vì SQL đã có tenant ở đâu đó

Cache là một ranh giới dữ liệu quan trọng. Kết quả cho tenant hoặc phạm vi quyền khác nhau phải không bị dùng lại nhầm.

Khi tenant/actor là tham số thật sự tham gia truy vấn, những giá trị liên quan cần được phản ánh đúng trong khóa cache của đường chạy. Nhưng các trường hợp sau dễ gây lỗi:

- Plugin thêm điều kiện sau khi khóa cache liên quan đã được tạo mà không giữ nhất quán.
- Tenant chỉ nằm trong `ThreadLocal` hoặc trạng thái connection, trong khi SQL và tham số dùng tạo cache key giống nhau.
- Thêm tenant vào một map tham số nhưng giá trị đó không tham gia SQL/mapping liên quan rồi giả định khóa cache tự biết phân biệt.
- Cache ở tầng service dùng mỗi `orderId` cho nhiều tenant.
- Cache dữ liệu quyền không đáp ứng yêu cầu thu hồi quyền.

`useCache="false"` của một select không có nghĩa mọi cache ở mọi tầng đã tắt; cần phân biệt cache cấp namespace với local cache trong session và cache của ứng dụng.

Không tái sử dụng một `SqlSession` qua các ngữ cảnh quyền/tenant theo cách không được kiểm soát. Với cache có dữ liệu phụ thuộc quyền, cần chính sách khóa, invalidation và độ mới rõ ràng. TTL đơn thuần không đáp ứng yêu cầu thu hồi ngay nếu hợp đồng đòi hỏi như vậy.

## 13. Plugin tenant có thể giảm lặp nhưng không tự chứng minh đúng quyền

Một interceptor thêm tenant predicate có thể hữu ích, nhưng phải kiểm chứng:

| Câu hỏi | Vì sao quan trọng? |
|---|---|
| Chặn tại điểm nào? | Cache hit có thể không đi tới một điểm JDBC thấp |
| Áp dụng những statement nào? | Mapper mới hoặc query phụ có thể bị bỏ sót |
| SQL nào được hỗ trợ? | Join, CTE, UNION và subquery cần hiểu đúng cấu trúc |
| Thay SQL trước/sau cache key? | Phải giữ SQL, tham số và cache nhất quán |
| Phối hợp phân trang/count ra sao? | Query dữ liệu và query đếm cần cùng phạm vi |
| Thiếu tenant thì làm gì? | Không được biến thành bỏ điều kiện |
| Đường quản trị được nhận diện thế nào? | Không dùng một cờ client có thể bật |

Nối `AND tenant_id = ...` bằng regex hoặc thay chuỗi không đủ để xử lý mọi SQL và alias. Plugin còn phải giữ parameter mappings và additional parameters của SQL động đúng.

Ngay cả khi tenant plugin đúng, quyền theo owner, grant hoặc trường dữ liệu vẫn cần thiết kế riêng. Tenant isolation và authorization có liên hệ nhưng không phải một quy tắc duy nhất.

## 14. Ngữ cảnh thread và công việc bất đồng bộ

Nếu ứng dụng dùng `ThreadLocal` chứa tenant hoặc actor, phải có vòng đời rõ:

```text
Thiết lập ngữ cảnh đã xác nhận
  -> xử lý thao tác
  -> phục hồi hoặc xóa trong finally
```

Thread pool tái sử dụng thread. Thiếu cleanup sau một lỗi có thể khiến công việc sau nhận ngữ cảnh trước đó.

Lời gọi lồng cần phục hồi ngữ cảnh cũ khi thoát, không chỉ xóa tùy ý. Công việc bất đồng bộ không tự nhận đúng ngữ cảnh của thread gửi; cần cơ chế truyền dữ liệu nội bộ đã được kiểm soát và xác định chính sách kiểm tra quyền tại thời điểm chạy.

Job không có HTTP request vẫn cần một chủ thể dịch vụ và tenant/phạm vi rõ. Không tạo quy tắc “không có request thì xem toàn bộ” như một mặc định chung.

Nếu message chứa tenant, cần xem xét nguồn message, quyền của bên phát và cách xử lý ở consumer. Đổi kênh truyền không tự biến tenant thành một quyền hợp lệ.

## 15. Schema/database riêng cũng cần định tuyến đúng

Các mô hình thường gặp:

| Mô hình | Ranh giới cần giữ |
|---|---|
| Dùng chung bảng, có tenant_id | Predicate, khóa/join và cache phân biệt tenant |
| Schema riêng | Chọn schema từ cấu hình đã xác nhận, tránh trạng thái session rò qua pool |
| Database/datasource riêng | Chọn đúng datasource/factory và transaction tương ứng |

Khi dùng định tuyến datasource, tenant phải được xác định trước khi connection/giao dịch được gắn với nguồn dữ liệu cần dùng. Đổi một biến tenant giữa giao dịch không có nghĩa connection hiện tại tự chuyển database.

Không chèn schema request trực tiếp bằng `${schema}`. Cần ánh xạ từ tenant được phép sang cấu hình/identifier do hệ thống quản lý.

Tách database có thể tăng mức cô lập nhưng không tự giải quyết quyền actor trong mỗi database, định tuyến sai hoặc việc giữ ngữ cảnh của request trước.

## 16. Row-level security cần phối hợp với connection pool và cache

Một số database hỗ trợ row-level security để thực thi chính sách theo hàng. Đây có thể là một lớp bảo vệ bổ sung hoặc một phần chính sách trung tâm, tùy kiến trúc.

Nếu chính sách dựa vào ngữ cảnh đặt trên connection, phải bảo đảm:

- Ngữ cảnh được thiết lập trên đúng physical connection phục vụ câu SQL.
- Vòng đời ngữ cảnh khớp giao dịch/thao tác.
- Connection không quay về pool với trạng thái quyền sai.
- Đường lỗi, timeout và hủy tác vụ đều được xử lý phù hợp.
- Tài khoản database thực tế không vô tình bỏ qua chính sách vì đặc quyền hoặc vai trò sở hữu.

Ví dụ PostgreSQL có cơ chế thiết lập cấu hình theo transaction. Nếu ứng dụng dùng cơ chế đó, cần một transaction thực sự và cùng connection; trong autocommit, một lệnh thiết lập chỉ có phạm vi transaction của chính nó có thể kết thúc trước query tiếp theo.

RLS không tự làm cache MyBatis hoặc service hiểu tenant. Một kết quả lấy từ cache có thể không đi xuống database để chính sách được đánh giá lại. Phải thiết kế cache theo phạm vi quyền và kiểm thử bằng vai trò database thực tế.

Nếu ứng dụng có quyền tự đặt tenant trên session database, cơ chế đó còn dựa vào sự đúng đắn của bước xác nhận ngữ cảnh ứng dụng; nó không tự bảo vệ trước mọi trường hợp thông tin truy cập database bị sử dụng sai.

## 17. Đường quản trị xuyên tenant phải được tách và kiểm soát

Có hệ thống cần tác vụ hỗ trợ hoặc vận hành đọc nhiều tenant. Hãy biểu diễn nó bằng một năng lực và đường thực thi rõ:

- Xác định ai hoặc service principal nào được dùng.
- Giới hạn thao tác và phạm vi thật sự cần.
- Ghi nhận ngữ cảnh truy cập phù hợp mà không log dữ liệu nhạy cảm quá mức.
- Dùng mapper/repository hoặc cấu hình riêng khi điều đó giúp tránh gọi nhầm.
- Kiểm thử không thể bật đường đó bằng tham số request thông thường.

Không dùng `tenantId = 0`, `tenantId = null` hoặc một tenant đặc biệt để âm thầm biểu diễn “bỏ mọi giới hạn” trong mapper nghiệp vụ chung.

Một admin của tenant A không tự là admin toàn hệ thống. Mô hình quyền cần phân biệt hai vai trò đó ở nơi quyết định quyền, không chỉ ở tên nút trên giao diện.

## 18. Kiểm thử bằng dữ liệu dễ phát hiện đọc chéo

Dữ liệu thử nghiệm nên có:

```text
Tenant A:
  đơn id 100, owner A1, nội dung chỉ thuộc A
  đơn id 101, owner A2

Tenant B:
  đơn id 100, owner B1, nội dung khác A
  child có dữ liệu đặc trưng của B
```

Nếu mô hình dùng ID toàn cục, vẫn tạo các bản ghi tenant khác có giá trị dễ phân biệt. Mục tiêu là làm lộ việc bỏ tenant hoặc dùng nhầm join/cache.

Ma trận quan trọng:

| Kịch bản | Kỳ vọng |
|---|---|
| A1 đọc đơn của mình trong A | Đúng dữ liệu |
| A1 đọc đơn A2 khi không có grant | Không nhận dữ liệu ngoài quyền |
| A1 gửi tenant B | Bị từ chối ở bước xác nhận hoặc không có truy cập theo contract |
| Admin A đọc tenant B | Không được nâng thành admin toàn hệ thống |
| Join parent/child | Không có child của tenant khác |
| Count/tổng hợp/export | Cùng phạm vi quyền với use case tương ứng |
| UPDATE sai owner/tenant/version | Không thay đổi hàng ngoài điều kiện |
| INSERT child tham chiếu parent tenant khác | Không tạo quan hệ sai tenant |
| Danh sách ID rỗng | Không mở rộng thao tác |
| Thiếu ngữ cảnh | Từ chối hoặc không có kết quả theo thiết kế an toàn |

Kiểm tra trạng thái database sau thao tác ghi, không chỉ response của service.

## 19. Kiểm thử cache, thu hồi quyền và đồng thời

Các kiểm tra quyền cần có tình huống liên tiếp:

```text
Đọc bằng tenant A để làm nóng cache.
Đọc bằng tenant B với khóa nghiệp vụ dễ trùng.
Đọc lại tenant A.
Xác nhận không lẫn dữ liệu ở cả ba lần.
```

Thực hiện theo những phạm vi session và cache mà ứng dụng thật sự dùng. Nếu có cache cấp namespace, cần tạo điều kiện để nó được dùng; chỉ chạy mọi thứ trong một session không chứng minh hành vi giữa các session.

Với quyền có thể thu hồi:

```text
Actor có grant -> đọc được.
Thu hồi grant theo quy trình ứng dụng.
Sau mốc hiệu lực mà hợp đồng quy định -> không còn đọc được.
```

Kiểm tra cả cache dữ liệu và cache quyền. Quyết định về độ trễ thu hồi phải rõ, không suy rằng cache tự biến mất đúng lúc.

Với đồng thời, thử owner hoặc version thay đổi quanh thao tác cập nhật. Kiểm tra số hàng, rollback và kết quả cuối theo isolation/locking thực tế. Một test tuần tự không chứng minh đã xử lý được khoảng hở giữa kiểm tra và ghi.

## 20. Phản hồi và quan sát cần giữ giới hạn thông tin

API cần có quy tắc cho trường hợp không tồn tại và không có quyền. Tùy hợp đồng, có thể trả cùng một dạng kết quả bên ngoài để tránh tiết lộ sự tồn tại của một bản ghi ngoài phạm vi.

Log nội bộ có thể ghi statement ID, tenant, actor và loại thao tác theo chính sách xử lý dữ liệu của hệ thống. Không cần ghi toàn bộ bản ghi hoặc các bí mật để chứng minh đã kiểm tra quyền.

Phân biệt các sự kiện:

- Từ chối quyền trước khi gọi mapper.
- Query không tìm thấy hàng trong phạm vi.
- UPDATE không đạt điều kiện/version.
- Lỗi database hoặc giao dịch.

Không coi mọi trường hợp số hàng bằng 0 là lỗi hạ tầng, cũng không coi nó luôn là thành công không cần xử lý.

## 21. Những lỗi thiết kế thường gặp

| Lỗi | Hướng sửa |
|---|---|
| Tin tenantId trong body | Xác nhận membership và tạo ngữ cảnh nội bộ |
| Chỉ kiểm tra quyền ở controller | Giữ kiểm soát ở đường service/use case và SQL cần thiết |
| Query theo ID rồi lọc Java | Giới hạn dữ liệu ngay trong query phù hợp |
| Thiếu ngoặc quanh các nhánh OR | Tenant áp dụng cho toàn bộ biểu thức quyền |
| Join child chỉ bằng ID | Join theo khóa đúng và quan hệ tenant |
| Count/export dùng mapper rộng | Áp dụng cùng chính sách theo hợp đồng use case |
| SELECT kiểm quyền rồi UPDATE chỉ theo ID | Giữ điều kiện quyền/trạng thái/version cần thiết trong câu ghi |
| Tenant null thì bỏ filter | Fail closed và từ chối ngữ cảnh không hợp lệ |
| RLS nên cache không cần tenant | Thiết kế cache riêng theo phạm vi dữ liệu/quyền |
| ThreadLocal có nhưng không cleanup | Phục hồi/xóa đúng vòng đời, kể cả khi lỗi |
| Admin tenant đồng nghĩa admin hệ thống | Phân biệt năng lực và đường gọi rõ |

Khi sửa một mapper thiếu tenant, cần kiểm tra các phương thức liên quan trong cùng use case: list, count, detail, children và write. Một điều kiện chỉ được thêm vào đường chính chưa làm toàn bộ chức năng được cô lập đúng.

## 22. Nguyên tắc áp dụng

Lấy tenant và chủ thể từ ngữ cảnh đã xác nhận, kiểm tra quyền thao tác và biểu diễn phạm vi bản ghi trong những câu SQL liên quan. Giữ điều kiện tenant bắt buộc, nhóm logic quyền rõ và kiểm tra điều kiện cần thiết ngay tại câu lệnh ghi.

Thiết kế join, constraint, cache, plugin và connection lifecycle cùng theo một ranh giới dữ liệu. Kiểm chứng bằng ít nhất hai tenant, nhiều mức quyền, đường cache và thao tác đồng thời để chứng minh ứng dụng không chỉ chạy đúng với người dùng được phép, mà còn từ chối đúng những truy cập nằm ngoài phạm vi.