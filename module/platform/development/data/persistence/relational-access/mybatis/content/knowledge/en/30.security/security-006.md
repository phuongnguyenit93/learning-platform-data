# Phân biệt lọc theo quyền với chỉ nhận định danh từ người dùng

Một câu SQL có `WHERE id = #{id}` chỉ xác định bản ghi mà người gọi muốn thao tác. Nó chưa chứng minh người gọi được phép đọc, sửa hoặc xóa bản ghi đó.

Trong MyBatis, `#{...}` giúp truyền giá trị qua parameter binding. Đây là cơ chế xử lý tham số SQL, không phải cơ chế phân quyền đối tượng. Một request không có SQL injection vẫn có thể truy cập dữ liệu của người khác nếu ứng dụng chỉ tin ID được gửi lên.

Bài này phân biệt bộ lọc lựa chọn dữ liệu với phạm vi truy cập được cấp quyền, rồi đưa các điều kiện đó vào Mapper và luồng nghiệp vụ một cách nhất quán.

## 1. ID trả lời câu hỏi nào?

Xét API:

```text
GET /orders/812
```

Giá trị `812` trả lời: “người gọi đang yêu cầu đơn hàng nào?”. Nó không trả lời:

- Người gọi là ai?
- Đơn hàng thuộc tenant nào?
- Người gọi có còn là thành viên hợp lệ không?
- Người gọi có quyền đọc đơn này không?
- Quyền đọc có bao gồm quyền hủy hoặc sửa đơn không?

Mapper sau chỉ lọc định danh:

```java
@Select("SELECT id, status, total_amount FROM orders WHERE id = #{id}")
OrderRow findById(@Param("id") long id);
```

Nếu service dùng trực tiếp phương thức đó để trả dữ liệu mà không có kiểm soát quyền phù hợp, người gọi có thể thay ID và nhận một đối tượng ngoài phạm vi của mình. Đây là dạng lỗi phân quyền ở mức đối tượng, thường được gọi là IDOR hoặc BOLA trong ngữ cảnh API.

Đổi ID tuần tự sang UUID có thể làm việc đoán ID khó hơn, nhưng không thay thế kiểm tra quyền. Một ID có thể xuất hiện trong link, log, dữ liệu chia sẻ hoặc một luồng hợp lệ khác.

## 2. Tách bốn loại thông tin

| Loại thông tin | Nguồn và ý nghĩa | Có thể tin trực tiếp như quyền không? |
|---|---|---|
| Định danh được yêu cầu | Path, query hoặc body, ví dụ `orderId` | Không; chỉ là đối tượng muốn truy cập |
| Bộ lọc do người dùng chọn | Trạng thái, khoảng ngày, khách hàng | Không; chỉ thu hẹp yêu cầu tìm kiếm |
| Danh tính đã xác thực | Ngữ cảnh xác thực phía server | Là đầu vào cho đánh giá quyền, chưa thay mọi chính sách quyền |
| Phạm vi quyền được xác định | Tenant hợp lệ, ownership, membership, grant, role | Được dùng theo chính sách đã kiểm tra và yêu cầu độ mới của quyền |

Ví dụ body chứa:

```json
{
  "orderId": 812,
  "userId": 45,
  "tenantId": 7,
  "isAdmin": true
}
```

không chứng minh người gọi là user 45 hoặc là quản trị viên tenant 7. Các giá trị này là dữ liệu request cho đến khi được xác thực và phân quyền theo chính sách.

Một hệ thống có thể cho người dùng chọn tenant đang thao tác. Điều đó vẫn cần được chuyển thành ngữ cảnh đã kiểm tra membership hoặc quyền tương ứng; không chỉ sao chép header `tenantId` vào SQL rồi coi là phân quyền hoàn chỉnh.

## 3. Bộ lọc người dùng phải giao với phạm vi quyền

Có thể hình dung tập kết quả:

```text
Kết quả được trả
    = phạm vi tenant hợp lệ
    ∩ phạm vi được phép cho thao tác
    ∩ bộ lọc người dùng yêu cầu
    ∩ các điều kiện nghiệp vụ liên quan.
```

Nếu người dùng chọn `ownerId=99`, lựa chọn đó không mở rộng quyền sang dữ liệu của user 99. Nó chỉ có thể thu hẹp dữ liệu mà người gọi đã được phép xem.

Tương tự, request `includeAll=true` không tự cấp quyền bỏ điều kiện owner. Nếu quản trị viên có quyền xem toàn tenant, quyền đó phải do server xác định từ chính sách, không phải một cờ request được chuyển nguyên vào `<if>`.

### Tenant không đồng nghĩa quyền đối tượng

Điều kiện:

```sql
WHERE tenant_id = ?
  AND id = ?
```

có thể ngăn truy cập chéo tenant nhưng vẫn cho phép một thành viên xem mọi đơn hàng trong cùng tenant. Nếu chính sách yêu cầu owner hoặc quyền chia sẻ, cần thêm điều kiện đó.

Ngược lại, chỉ lọc `owner_id = ?` cũng chưa chắc thể hiện đúng phạm vi tenant hoặc các quy tắc membership hiện tại. Điều kiện phải phản ánh chính sách đầy đủ mà ứng dụng cam kết.

## 4. Xây chính sách cụ thể trước khi viết Mapper

Ví dụ trong bài sử dụng chính sách đơn giản:

- Người dùng đã được xác thực.
- Người dùng còn là thành viên active của tenant đang thao tác.
- Đọc đơn: là owner hoặc có grant `can_read`.
- Hủy đơn: là owner hoặc có grant `can_cancel`, đồng thời đơn ở trạng thái `CREATED`.

Cấu trúc dữ liệu minh họa:

```text
orders
    tenant_id, id, owner_id, status, total_amount

tenant_member
    tenant_id, user_id, active

order_permission
    tenant_id, order_id, user_id, can_read, can_cancel
```

Các bảng và cột này chỉ là ví dụ biểu diễn chính sách, không phải mô hình bắt buộc cho mọi hệ thống. Chúng cần có ràng buộc và index phù hợp với dữ liệu thực tế.

Quyền đọc và quyền hủy được xét riêng. Không suy luận rằng vì đã lấy được đối tượng ở màn hình trước nên một request hủy gửi sau luôn được phép.

## 5. Mapper đọc có điều kiện quyền rõ ràng

```java
package com.example.order.persistence.mybatis;

import org.apache.ibatis.annotations.Param;

public interface OrderAccessMapper {
    OrderSummaryRow findVisible(
        @Param("tenantId") long tenantId,
        @Param("actorId") long actorId,
        @Param("orderId") long orderId
    );

    int cancelAccessible(
        @Param("tenantId") long tenantId,
        @Param("actorId") long actorId,
        @Param("orderId") long orderId
    );
}
```

SQL đọc, minh họa cho PostgreSQL:

```xml
<mapper namespace="com.example.order.persistence.mybatis.OrderAccessMapper">
  <resultMap id="summary"
             type="com.example.order.persistence.mybatis.OrderSummaryRow">
    <id property="id" column="id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="findVisible" resultMap="summary">
    SELECT o.id, o.status, o.total_amount
    FROM orders o
    WHERE o.tenant_id = #{tenantId}
      AND o.id = #{orderId}
      AND EXISTS (
        SELECT 1
        FROM tenant_member tm
        WHERE tm.tenant_id = o.tenant_id
          AND tm.user_id = #{actorId}
          AND tm.active = TRUE
      )
      AND (
        o.owner_id = #{actorId}
        OR EXISTS (
          SELECT 1
          FROM order_permission p
          WHERE p.tenant_id = o.tenant_id
            AND p.order_id = o.id
            AND p.user_id = #{actorId}
            AND p.can_read = TRUE
        )
      )
  </select>
</mapper>
```

`OrderSummaryRow` là DTO có các thuộc tính theo `resultMap`. Mapper trả null khi không có hàng phù hợp với toàn bộ điều kiện.

Những chi tiết có ý nghĩa:

- `orderId` vẫn đến từ yêu cầu của người dùng.
- `actorId` đến từ danh tính đã xác thực phía server.
- `tenantId` đến từ ngữ cảnh tenant đã được xử lý theo chính sách.
- Membership và grant được đối chiếu với đúng tenant của đơn hàng.
- Điều kiện owner và grant được đặt trong ngoặc, cùng chịu các điều kiện tenant và membership bên ngoài.

Nếu viết sai nhóm:

```sql
WHERE tenant_condition
  AND owner_condition
  OR grant_condition
```

thì nhánh `OR` có thể không còn chịu ràng buộc như người viết dự định. Với các điều kiện quyền, cần review cách kết hợp AND/OR như một phần của chính sách bảo mật.

## 6. Service không nhận actorId từ body như danh tính của người gọi

Một thiết kế service có thể là:

```java
@Service
public class OrderQueryService {
    private final CurrentActor currentActor;
    private final OrderAccessMapper mapper;

    public OrderQueryService(
            CurrentActor currentActor,
            OrderAccessMapper mapper) {
        this.currentActor = currentActor;
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public OrderSummaryRow getOrder(long requestedOrderId) {
        if (requestedOrderId <= 0) {
            throw new IllegalArgumentException("Invalid order id");
        }

        Actor actor = currentActor.requireAuthenticated();
        OrderSummaryRow result = mapper.findVisible(
            actor.activeTenantId(),
            actor.userId(),
            requestedOrderId
        );

        if (result == null) {
            throw new OrderUnavailableException();
        }
        return result;
    }
}
```

Trong ví dụ, `CurrentActor` là abstraction do ứng dụng cung cấp để đọc ngữ cảnh xác thực tin cậy; nó không phải API sẵn có của MyBatis. `Actor` chứa user và tenant đang thao tác đã được xác định phía server. SQL vẫn kiểm tra membership active theo chính sách minh họa.

`OrderUnavailableException` là lỗi hợp đồng của ứng dụng. Lớp HTTP có thể chuyển thành phản hồi phù hợp, chẳng hạn không công khai sự khác nhau giữa không tồn tại và không được phép nếu sản phẩm chọn chính sách đó.

`@Transactional(readOnly = true)` không cấp quyền và không tự thêm điều kiện vào SQL. Nó liên quan đến ranh giới giao dịch theo cấu hình Spring. Mapper vẫn phải được dùng trong một luồng có chính sách truy cập đúng.

Ngữ cảnh người gọi nên là dữ liệu riêng của request. Không lưu user hoặc tenant hiện tại vào field mutable của service singleton. Nếu dùng `ThreadLocal`, cần có cơ chế dọn ngữ cảnh và truyền ngữ cảnh đúng qua các cách thực thi của ứng dụng để tránh lẫn danh tính.

## 7. Thao tác ghi cũng cần lọc theo quyền của chính thao tác đó

Không nên triển khai:

```text
1. Client đã xem đơn hàng trước đó.
2. Client gửi orderId để hủy.
3. UPDATE orders SET status = 'CANCELLED' WHERE id = orderId.
```

Quyền có thể đã thay đổi, trạng thái có thể đã đổi hoặc client chưa từng xem đơn qua luồng hợp lệ.

Statement hủy cho chính sách ví dụ:

```xml
<update id="cancelAccessible">
  UPDATE orders AS o
  SET status = 'CANCELLED'
  WHERE o.tenant_id = #{tenantId}
    AND o.id = #{orderId}
    AND o.status = 'CREATED'
    AND EXISTS (
      SELECT 1
      FROM tenant_member tm
      WHERE tm.tenant_id = o.tenant_id
        AND tm.user_id = #{actorId}
        AND tm.active = TRUE
    )
    AND (
      o.owner_id = #{actorId}
      OR EXISTS (
        SELECT 1
        FROM order_permission p
        WHERE p.tenant_id = o.tenant_id
          AND p.order_id = o.id
          AND p.user_id = #{actorId}
          AND p.can_cancel = TRUE
      )
    )
</update>
```

Câu UPDATE này dùng cú pháp alias của PostgreSQL. Dự án dùng database khác cần điều chỉnh cú pháp nhưng vẫn giữ nguyên nghĩa quyền và điều kiện trạng thái.

Với executor thực thi ngay, số dòng cập nhật bằng 0 có thể có nhiều nguyên nhân:

- Đơn không tồn tại trong tenant.
- Người gọi không còn membership hoặc grant phù hợp.
- Người gọi không phải owner.
- Trạng thái không còn cho phép hủy.

Không được tự suy luận “0 nghĩa là không tồn tại”. Cũng không nên chạy một truy vấn rộng không có quyền chỉ để trả thêm chi tiết cho client mà không xem xét nguy cơ lộ sự tồn tại dữ liệu.

Nếu dùng batch executor, giá trị trả về trước flush không phải cơ sở tương đương để xác định ngay số dòng đã cập nhật. Hợp đồng ghi và phản hồi cần phù hợp cách thực thi thực tế.

## 8. Kiểm tra trước rồi cập nhật có cửa sổ thay đổi

Một luồng có thể là:

```text
SELECT kiểm tra quyền
    → xử lý nghiệp vụ
    → UPDATE chỉ theo id
```

Giữa SELECT và UPDATE, quyền, membership hoặc trạng thái có thể thay đổi. Nếu câu ghi không còn thể hiện điều kiện cần bảo vệ, kết quả của lần kiểm tra trước có thể không còn đúng tại thời điểm ghi.

Đưa các điều kiện phù hợp vào câu ghi giúp gắn việc lựa chọn hàng với thao tác cập nhật và giảm cửa sổ so với một kiểm tra tách rời. Tuy nhiên, mức cô lập giao dịch và thứ tự các thay đổi đồng thời vẫn quyết định trạng thái mà câu lệnh nhìn thấy.

Nếu nghiệp vụ yêu cầu một quy tắc rất chặt về việc thu hồi quyền phải thắng mọi thao tác đang chạy, cần thiết kế thêm isolation, khóa hoặc cơ chế điều phối phù hợp. Không hứa rằng chỉ thêm `EXISTS` sẽ tạo ra mọi bảo đảm thứ tự trên các giao dịch đồng thời.

Optimistic locking có thể bảo vệ thay đổi trạng thái hoặc version của đối tượng. Nó không tự thay thế việc đánh giá quyền của người thực hiện thao tác.

## 9. Danh sách ID không phải danh sách đã được cấp quyền

Một API nhận:

```json
{ "orderIds": [812, 813, 999] }
```

chưa chứng minh cả ba đơn đều được phép thao tác.

Truy vấn batch cần kết hợp điều kiện ID với cùng phạm vi quyền:

```text
WHERE phạm_vi_tenant
  AND membership_hợp_lệ
  AND quyền_cho_thao_tác
  AND id IN các_ID_được_yêu_cầu
```

Trong MyBatis, `<foreach>` chỉ giúp dựng phần danh sách tham số. Nó không kiểm tra ownership hoặc quyền.

### Danh sách rỗng không được làm mất điều kiện

Một mẫu nguy hiểm là đặt cả `id IN (...)` trong `<if>` rồi bỏ điều kiện đó khi danh sách rỗng. Nếu đây là câu UPDATE hoặc DELETE, phạm vi có thể rộng hơn ý định.

Ứng dụng nên từ chối danh sách null/rỗng khi hợp đồng thao tác yêu cầu ID, giới hạn kích thước và xử lý trùng lặp có chủ ý. Ở SQL, có thể phòng vệ thêm bằng một nhánh không chọn hàng:

```xml
AND
<choose>
  <when test="ids != null and ids.size() > 0">
    o.id IN
    <foreach collection="ids" item="id" open="(" separator="," close=")">
      #{id}
    </foreach>
  </when>
  <otherwise>
    1 = 0
  </otherwise>
</choose>
```

Điều kiện tenant và quyền vẫn phải bắt buộc ở ngoài phần này.

### Toàn bộ hoặc một phần là quyết định nghiệp vụ

Nếu yêu cầu là “chỉ thực hiện khi mọi ID đều hợp lệ và có quyền”, cần một hợp đồng nguyên tử phù hợp, xử lý các trường hợp trạng thái và cạnh tranh đồng thời trong giao dịch.

Nếu cho phép xử lý một phần, phản hồi cần được thiết kế để không công khai thông tin ngoài quyền. Không báo chi tiết một đối tượng bị từ chối chỉ vì nó xuất hiện trong danh sách người dùng tự gửi.

So sánh số dòng cập nhật với độ dài list chưa đủ nếu list có ID trùng, trạng thái khiến một số hàng không cập nhật hoặc cách driver báo số dòng có ngữ nghĩa khác dự kiến.

## 10. Danh sách, tổng đếm và xuất dữ liệu phải cùng phạm vi

Một lỗi thường gặp là SELECT danh sách đã có quyền nhưng query `COUNT(*)` không có cùng điều kiện. API có thể không trả hàng nhạy cảm nhưng vẫn tiết lộ tổng số dữ liệu ngoài phạm vi hoặc tạo phân trang sai.

Cần xem các đường dữ liệu liên quan:

- Danh sách và chi tiết.
- Query đếm tổng.
- Export và báo cáo.
- Cursor hoặc batch đọc nền.
- Endpoint tải tệp đính kèm.
- Nested query lấy association hoặc collection.

Nếu đơn hàng đã được cấp quyền, dữ liệu con vẫn cần được liên kết đúng với đơn và tenant. Một nested query chỉ nhận ID dòng hàng do người dùng cung cấp có thể mở lại vấn đề ở một lớp khác.

Quyền truy cập đối tượng cũng không tự cho phép mọi thuộc tính của đối tượng đó. SQL và DTO trả về cần phù hợp quyền ở mức trường nếu sản phẩm có yêu cầu như vậy.

## 11. Cache có thể làm quyền cũ sống lâu hơn dự kiến

SQL có điều kiện quyền rõ ràng chưa đủ nếu kết quả được lấy từ cache mà không đánh giá lại các điều kiện đó.

Hai vấn đề cần phân biệt:

### Không phân biệt ngữ cảnh người gọi

Nếu SQL và tham số tham gia cache key không phản ánh actor hoặc tenant có liên quan, hai ngữ cảnh có thể dùng nhầm kết quả. Đặc biệt cần xem xét plugin thêm quyền quá muộn sau khi khóa đã được tính.

Trong ví dụ, actor và tenant là tham số xuất hiện trong SQL ngay từ đầu, giúp danh tính truy vấn chuẩn phân biệt các bộ giá trị đó.

### Quyền thay đổi nhưng bộ tham số vẫn như cũ

Cùng actor, tenant và orderId có thể có quyền hôm qua nhưng đã bị thu hồi hôm nay. Khóa cache giống nhau không có nghĩa quyết định quyền vẫn đúng.

Cập nhật bảng `order_permission` qua một namespace khác không mặc định làm mọi cache chứa query đơn hàng được vô hiệu hóa. MyBatis không tự theo dõi tất cả bảng và điều kiện quyền trong SQL để quản lý invalidation xuyên hệ thống.

Các lựa chọn thiết kế có thể gồm:

- Không dùng second-level cache cho các truy vấn có quyết định quyền cần độ mới cao.
- Giữ session ngắn và chọn phạm vi local cache phù hợp.
- Thiết kế invalidation hoặc phiên bản quyền nhất quán nếu thực sự cache kết quả liên quan tới quyền.
- Xác định rõ độ trễ thu hồi quyền được sản phẩm chấp nhận.

`useCache=false` không tương đương tắt mọi local cache. Tắt một tầng cache không giải quyết mọi tầng còn lại. Cần kiểm chứng cách cấu hình hoạt động trong session và giao dịch mà ứng dụng thật sử dụng.

## 12. Quản trị viên và tác vụ hệ thống cần đường cấp quyền rõ ràng

Một hệ thống có thể có use case được phép đọc toàn tenant hoặc xử lý dữ liệu nền trên nhiều tenant. Các quyền đó cần được biểu diễn như khả năng phía server:

```text
Policy xác nhận actor có quyền quản trị tenant
    → chọn thao tác đọc phù hợp trong tenant.
```

Không dùng:

```text
Request gửi isAdmin=true
    → bỏ điều kiện quyền.
```

Một mapper method có phạm vi rộng có thể cần thiết cho tác vụ quản trị, nhưng nên có tên, call site và quyền sử dụng rõ ràng. Không để nó trở thành lối đi mặc định mà mọi service đều dùng vì ít tham số hơn.

Interceptor tenant, xóa mềm hoặc tiện ích bên ngoài không tự biết toàn bộ quyền đối tượng của ứng dụng. Nếu dùng các cơ chế này, phải công bố phạm vi chúng bảo đảm và kiểm tra những statement hoặc tác nhân nằm ngoài phạm vi đó.

## 13. Kiểm thử bằng các cặp danh tính và đối tượng

Dữ liệu kiểm thử nên có ít nhất:

- Hai tenant.
- Hai người dùng cùng tenant với ownership khác nhau.
- Một người có grant đọc nhưng không có quyền hủy.
- Một membership đã bị vô hiệu hóa.
- Một quyền vừa bị thu hồi.
- Các đối tượng ở trạng thái cho phép và không cho phép thao tác.

Ma trận ví dụ:

| Tình huống | Kết quả theo chính sách minh họa |
|---|---|
| Owner active đọc đơn của mình | Được đọc |
| Thành viên khác, không grant | Không được đọc |
| Có grant đọc | Được đọc |
| Có grant đọc nhưng không có quyền hủy | Không được hủy chỉ nhờ grant đọc |
| Không còn membership active dù là owner | Không được truy cập |
| Gửi ID đơn tenant khác | Không được truy cập |
| Đổi userId hoặc tenantId trong request | Không thay danh tính đã xác thực hoặc vượt chính sách |
| Có quyền nhưng đơn không còn CREATED | Không hủy theo luồng này |
| Batch trộn ID có và không có quyền | Đúng hợp đồng toàn bộ hoặc một phần đã công bố |

Các kiểm chứng có giá trị gồm:

- Request đi qua authentication và service thật, không chỉ gọi SQL bằng actor hợp lệ.
- Không đọc hoặc ghi được đối tượng ngoài phạm vi khi chỉ thay ID.
- COUNT và export dùng cùng điều kiện quyền.
- Thu hồi quyền có hiệu lực theo hợp đồng cache và giao dịch.
- Lời gọi đồng thời không dùng lẫn ngữ cảnh actor/tenant.
- Lỗi từ chối không trả dữ liệu hoặc thông tin tồn tại ngoài hợp đồng.

Mock mapper để luôn trả một hàng không chứng minh SQL đã lọc theo quyền. Test tích hợp cần xác nhận cả hàng được chọn và những hàng phải bị loại.

## 14. Những câu hỏi cần đặt khi review một Mapper nhận ID

1. ID này là đối tượng người dùng yêu cầu hay là dữ liệu đã được xác định quyền?
2. Actor được lấy từ đâu và có đường nào cho request giả mạo actor không?
3. Tenant, membership, ownership và grant nào là bắt buộc cho thao tác?
4. Mọi nhánh OR có còn nằm trong phạm vi tenant không?
5. Câu UPDATE/DELETE có giữ các điều kiện cần bảo vệ tại lúc ghi không?
6. Danh sách, tổng đếm, export và dữ liệu con có cùng phạm vi không?
7. Cache và thay đổi quyền tương tác thế nào?

Một định danh hợp lệ chỉ là đầu vào để tìm đối tượng. Phân quyền là quyết định về việc actor có được thực hiện một thao tác cụ thể trên đối tượng đó trong ngữ cảnh hiện tại hay không. Với MyBatis, cần giữ quyết định ấy trong luồng service và trong các điều kiện truy vấn phù hợp, thay vì xem parameter binding hoặc việc người dùng biết ID là bằng chứng đủ về quyền.