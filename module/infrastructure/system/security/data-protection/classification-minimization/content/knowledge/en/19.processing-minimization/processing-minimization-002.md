# Không load toàn bộ record: tối thiểu hóa dữ liệu ngay trong bước xử lý

## 1. Tại sao không nên load toàn bộ record?

Trong chương **Minimization xử lý**, nguyên tắc **“không load toàn bộ record”** có nghĩa: **khi một tác vụ chỉ cần một số thuộc tính và bản ghi nhất định, đừng mặc định đọc toàn bộ hàng dữ liệu hoặc toàn bộ object nghiệp vụ vào ứng dụng**. Thay vào đó, hãy xác định dữ liệu cần cho mục đích, lọc bản ghi tại nguồn, chọn đúng cột và đưa ra ngoài đúng projection được phép.

Ví dụ, một API trả về trạng thái giao hàng chỉ cần **mã đơn, trạng thái, thời điểm cập nhật**. Nếu code gọi ORM đọc nguyên OrderEntity có cả tên khách hàng, số điện thoại, địa chỉ, ghi chú tự do và lịch sử mua, nhiều trường nhạy cảm đã đi vào bộ nhớ ứng dụng dù JSON cuối cùng chỉ trả ba trường. Một lỗi log, mapper, cache, debugger, serializer hoặc một đường xử lý mới có thể khiến các trường dư bị sao chép hay phơi lộ.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nguyên tắc này là một bước của **phân loại và tối thiểu hóa theo mục đích**: kiểm kê tài sản và trường, gắn nhãn nhạy cảm, giới hạn truy cập, thu thập và chia sẻ, lựa chọn masking, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

> **Tư duy trọng tâm:** Không có trường nào được load “vì entity vốn có sẵn” nếu use case không cần trường đó. Hãy giảm cả **số cột, số hàng, số quan hệ liên kết và độ chi tiết của dữ liệu** trước khi nó đi qua ranh giới xử lý không cần thiết.

### Người học cần đạt được

1. Phân biệt **không load toàn bộ record**, **chỉ ẩn trường ở UI**, **masking**, **authorization** và **xóa dữ liệu nguồn**.
2. Chuyển mục đích nghiệp vụ thành tập cột/hàng cần thiết, với lý do và owner rõ ràng.
3. Dùng SQL projection, DTO, interface projection hoặc truy vấn tổng hợp để giảm dữ liệu truyền từ database sang ứng dụng.
4. Áp dụng kỹ thuật phù hợp trong Java, Spring Boot và Spring Data JPA; nhận diện các trường hợp ORM vẫn load dư.
5. Giới hạn truy vấn theo tenant, quyền đối tượng, purpose, thời gian, phân trang và kích thước lô.
6. Đánh giá rủi ro cache, log, tracing, event, export và dữ liệu dẫn xuất dù API đã trả ít trường.
7. Kiểm chứng bằng test về SQL, serialized payload, quyền, số bản ghi và vòng đời.

## 2. Hiểu đúng “load toàn bộ record”

**Record** ở đây có thể là một hàng database, một document NoSQL, một object trong ORM, một kết quả API hoặc một phần tử của một tập dữ liệu. “Load” thường nói đến việc **đưa dữ liệu từ nơi lưu trữ/nguồn sang bộ nhớ của thành phần xử lý**.

Một số cách làm dễ gây nhầm:

| Cách làm | Điều xảy ra | Có giảm dữ liệu ngay tại nguồn không? |
| --- | --- | --- |
| **SELECT * FROM orders** | Truy xuất các cột của hàng được chọn, có thể đưa cả trường không cần tới driver/app. | **Không** đối với cột. |
| **repository.findById(id)** rồi chỉ đọc status | JPA thường load các thuộc tính cơ bản của entity được truy vấn, dù code chỉ dùng một trường. | **Thường không**; phải xem SQL thật. |
| Load entity, map sang DTO có ba trường | Response giảm trường nhưng entity đầy đủ đã tới tầng ứng dụng. | **Không** ở ranh giới DB → app. |
| Dùng @JsonIgnore trên trường nhạy cảm | Có thể ngăn serializer đưa trường vào JSON ở một số đường xử lý. | **Không** ngăn ORM load trường. |
| **SELECT order_ref, status, updated_at** | DB chỉ trả các cột đã chọn tới client theo query. | **Có**, ở ranh giới truy vấn/truyền kết quả. |
| JPQL constructor projection / DTO query | ORM tạo object chứa trường được chọn từ kết quả query. | **Có**, nếu SQL sinh ra đúng và không có đường load dư. |
| COUNT/GROUP BY tại database | Trả số liệu tổng hợp thay vì từng record. | **Có thể giảm mạnh**; vẫn cần đánh giá nhóm nhỏ/suy luận. |
| LIMIT 100 hoặc paging | Giới hạn số hàng mỗi lần trả. | **Có** về hàng mỗi lần, **chưa chắc** về cột hay tổng dữ liệu toàn job. |

**Phạm vi lời hứa kỹ thuật:** SELECT danh sách cột giảm trường trong **kết quả từ DB sang application**, chứ không có nghĩa database engine không đọc bất cứ trang lưu trữ chứa cột khác khi thực hiện truy vấn. Tối ưu truy vấn, vật lý lưu trữ, bộ đệm DB và quy trình xóa là những vấn đề liên quan nhưng khác nhau.

### Một ví dụ cụ thể

Record nguồn giả định:

~~~json
{
  "order_ref": "ORD-DEMO-0042",
  "tenant_ref": "TENANT-A",
  "customer_ref": "CUSTOMER-021",
  "recipient_name": "Nguoi Nhan Mau",
  "recipient_phone": "0000000000",
  "delivery_address": "Dia chi gia lap",
  "free_text_note": "Ghi chu gia lap",
  "purchase_history": ["ITEM-A", "ITEM-B"],
  "delivery_status": "IN_TRANSIT",
  "updated_at": "2026-11-30T07:00:00Z"
}
~~~

Trang hiển thị trạng thái đơn không cần tên, số điện thoại, địa chỉ, ghi chú hay lịch sử mua. Output tối thiểu cho use case đó có thể là:

~~~json
{
  "order_ref": "ORD-DEMO-0042",
  "delivery_status": "IN_TRANSIT",
  "updated_at": "2026-11-30T07:00:00Z"
}
~~~

Các giá trị trên là **dữ liệu giả**, không quy định mọi hệ thống chỉ được sử dụng ba trường. Nếu một use case cần tên điểm giao, hãy đánh giá và thêm đúng trường trong mapping của use case đó, thay vì mặc định lấy nguyên hồ sơ.

## 3. Động cơ bảo mật: dữ liệu thừa tạo thêm điểm phơi lộ

Không load toàn bộ record thường cải thiện độ trễ, RAM, truyền mạng và độ rõ ràng của API. Tuy nhiên, trong module này lợi ích quan trọng hơn là **giảm phạm vi dữ liệu được đưa tới thành phần không cần biết nó**.

### 3.1. Confidentiality

Nếu một service, trace, bản heap dump, cache hoặc tài khoản vận hành bị lạm dụng, lượng thông tin đã xuất hiện trong service ảnh hưởng đến hậu quả của sự cố. Việc load cả tên, địa chỉ và lịch sử mua để đọc mỗi trạng thái đơn làm tăng dữ liệu có thể phơi lộ.

### 3.2. Integrity

Entity được quản lý bởi ORM có thể có cơ chế dirty checking, flush hoặc cập nhật quan hệ. Loading đầy đủ không tự gây sai dữ liệu, nhưng đưa một object giàu trạng thái qua nhiều lớp có thể làm tăng khả năng sửa không chủ đích hoặc cập nhật nhầm khi code thay đổi. Projection chỉ đọc giúp thể hiện rõ một use case **không cần sửa toàn bộ hồ sơ**. Dù vậy, projection **không thay các kiểm tra toàn vẹn, optimistic locking và validation**.

### 3.3. Availability

Đọc hàng nghìn record và quan hệ liên quan có thể dùng nhiều RAM, băng thông, connection và thời gian; trong kịch bản xấu, tăng nguy cơ nghẽn hoặc quá tải. Giới hạn cột/hàng, phân trang và tổng hợp ở nguồn giúp giảm khối lượng, nhưng cần đo kết quả thực tế thay vì khẳng định mọi phép projection luôn nhanh hơn.

### 3.4. Accountability và minimization

Khi chỉ tải đúng dữ liệu cần, code dễ kiểm tra **field nào đi tới dịch vụ nào**. Mapping rõ giúp chứng minh mục đích của từng luồng và phát hiện các trường mới bị thêm không qua review. Nhưng minimization không tự chứng minh quyền xử lý hợp lệ; **purpose, căn cứ/điều kiện xử lý, authorization và nhãn phân loại** phải được đánh giá tương ứng.

## 4. Bắt đầu từ purpose-to-field mapping

Trước khi chọn câu SQL, hãy nêu **tác vụ cần giải quyết**, **ai sử dụng**, **trường nào**, **bao nhiêu bản ghi** và **dữ liệu cần chính xác tới mức nào**.

### Ba use case của cùng một hệ thống đơn hàng

| Trường dữ liệu | UC1: Hiển thị trạng thái đơn | UC2: Giao đơn được phân công | UC3: KPI giao đúng hạn theo tỉnh |
| --- | --- | --- | --- |
| order_ref | Cần để định danh đơn. | Cần làm tham chiếu đơn/đợt giao. | Có thể dùng nội bộ để đếm trùng, không cần trong kết quả cuối. |
| delivery_status | Cần. | Cần nếu điều phối theo trạng thái. | Có thể cần để tính chỉ số theo định nghĩa. |
| updated_at | Cần nếu UI hiển thị thời điểm cập nhật. | Cần có điều kiện. | Không tự cần nếu đã có kỳ báo cáo. |
| recipient_name | Không cần. | Có điều kiện theo quy trình giao được duyệt. | Không cần. |
| recipient_phone | Không cần. | Chỉ khi phương thức liên hệ được duyệt thật sự cần. | Không cần. |
| delivery_address | Không cần. | Cần mức chi tiết phù hợp với địa điểm giao theo flow. | Thường chỉ cần mã tỉnh hoặc vùng chuẩn hóa. |
| purchase_history | Không cần. | Không cần cho giao đơn thông thường giả định. | Không cần cho KPI đúng hạn. |
| free_text_note | Không cần. | Chỉ xem nếu là hướng dẫn giao hợp lệ và có nhu cầu đã đánh giá. | Không cần. |
| tenant_ref | Có thể cần trong điều kiện truy vấn/quyền, không nhất thiết trả về UI. | Cần để giới hạn đối tác/phạm vi trong truy vấn. | Cần nếu báo cáo được tách theo tenant. |

**Điểm khác biệt:** một trường có thể cần trong điều kiện WHERE/JOIN để **giới hạn quyền**, nhưng không cần đưa vào **SELECT/output**. Ví dụ tenant_ref phải dùng để tách tenant mà không bắt buộc lộ mã tenant ở response.

### Một mapping nên ghi tối thiểu

- **purpose_id** và mô tả kết quả cần đạt.
- **asset_ref / source** của dữ liệu.
- **field_id**, quyết định required/conditional/derived/not-needed và lý do.
- **row scope**: tenant, đơn, người được phân công, thời gian.
- **granularity**: trường đầy đủ, mã khu vực, dữ liệu đã che hay số tổng hợp.
- **actor/recipient** và phạm vi quyền.
- **classification/impact** dự kiến và các ràng buộc chia sẻ.
- **retention và điểm xóa** cho kết quả, cache và bản sao.
- **owner, version và trigger review** khi schema/mục đích đổi.

**Không dùng nhãn Confidential như một giấy phép để load toàn bộ record.** Một hệ thống bảo vệ chặt vẫn có thể xử lý quá nhiều dữ liệu so với tác vụ.

## 5. Ba giới hạn cần áp ngay trong truy vấn

### 5.1. Cột (column scope)

Chọn đúng những cột cần trả. Không dùng SELECT * chỉ vì tiện mapping. Với ORM, dùng projection thực sự thay vì đọc entity rồi bỏ trường ở mapper.

### 5.2. Hàng (row scope)

Chọn **đúng record** thuộc người dùng/tenant/nhóm công việc và mục đích. Một response có ba cột nhưng chứa dữ liệu của toàn bộ khách hàng vẫn có thể gây hậu quả lớn. Ràng buộc theo tenant, owner, trạng thái hoặc đơn được phân công cần nằm ở tầng tin cậy.

### 5.3. Thời gian và độ chi tiết

Chỉ truy vấn khoảng thời gian cần thiết, dùng phân trang hoặc lô có giới hạn nếu cần. Nếu mục đích là tổng số, hãy trả aggregate thay cho toàn bộ từng hàng. Dữ liệu quá chi tiết hoặc khả năng lọc nhóm nhỏ vẫn có thể làm lộ thông tin dù không có tên.

| Yêu cầu | Truy vấn thô dễ sai | Hướng giảm dữ liệu |
| --- | --- | --- |
| Xem trạng thái một đơn. | SELECT * cho đơn. | SELECT order_ref, status, updated_at; giới hạn tenant/đơn. |
| Xem đơn đang xử lý của nhân viên. | Load mọi đơn rồi filter trong Java. | WHERE trạng thái, tenant và quyền phân công; SELECT cột cần cho danh sách. |
| Tổng số đơn theo ngày. | Load từng OrderEntity, stream trong bộ nhớ để đếm. | COUNT/GROUP BY tại DB theo kỳ và quyền phù hợp. |
| Xuất dữ liệu giao nhận. | Truyền nguyên bảng khách hàng cho đối tác. | Chọn trường và đơn đúng đối tác, tạo DTO export riêng. |
| Chạy batch trên tập lớn. | findAll() rồi xử lý một danh sách khổng lồ. | Phân lô/cursor hoặc xử lý tại nguồn, có checkpoint và giới hạn. |

## 6. SQL projection: chỉ đưa cột cần thiết qua ranh giới database

Giả sử database có bảng **orders** chứa cả thông tin giao nhận và lịch sử. Use case UC1 chỉ cần trạng thái.

### 6.1. Truy vấn không phù hợp

~~~sql
-- Trả về cả những trường không phục vụ màn hình trạng thái.
SELECT *
FROM orders
WHERE order_ref = :order_ref;
~~~

Rủi ro gồm: không giới hạn tenant, trả quá nhiều cột, thay schema có thể làm số trường kết quả âm thầm tăng. Một mapper chỉ chọn ba trường sau đó **không khắc phục việc dữ liệu thừa đã được truyền tới ứng dụng**.

### 6.2. Truy vấn đúng hướng

~~~sql
-- Các tham số tenant/order phải xuất phát từ ngữ cảnh được xác minh.
SELECT
    o.order_ref,
    o.delivery_status,
    o.updated_at
FROM orders AS o
WHERE o.tenant_ref = :authorized_tenant_ref
  AND o.order_ref = :authorized_order_ref;
~~~

Truy vấn chỉ trả những cột cần cho màn hình. Nhưng **điều kiện tenant không tự bảo đảm authorization ở cấp đối tượng**: một nhân viên trong cùng tenant có thể không được đọc mọi đơn. Tầng quyền phải kiểm tra phân công hoặc quan hệ phù hợp, hoặc đưa điều kiện đó vào truy vấn tin cậy.

### 6.3. Giới hạn theo người được phân công

~~~sql
-- Thiết kế minh họa: staff_order_assignments chứa các đơn được giao.
-- :actor_ref phải được xác định từ danh tính đã xác thực.
SELECT
    o.order_ref,
    o.delivery_status,
    o.updated_at
FROM orders AS o
JOIN staff_order_assignments AS a
  ON a.order_ref = o.order_ref
 AND a.tenant_ref = o.tenant_ref
WHERE o.tenant_ref = :authorized_tenant_ref
  AND o.order_ref = :authorized_order_ref
  AND a.staff_ref = :authenticated_actor_ref
  AND a.active = TRUE;
~~~

Ở hệ thống thật, cần xác định quy tắc quyền theo nghiệp vụ: người dùng có thể có vai trò khác, được ủy quyền trong thời hạn cụ thể hoặc bị thu hồi giữa các lần gọi. Mẫu JOIN chỉ minh họa việc lọc tại nguồn, **không phải cơ chế phân quyền hoàn chỉnh**.

### 6.4. Kết quả tổng hợp tại database

~~~sql
-- Giả định mỗi hàng là một lần giao được tính theo định nghĩa KPI.
SELECT
    province_code,
    delivery_month,
    COUNT(*) AS total_deliveries,
    SUM(CASE WHEN on_time_flag = 1 THEN 1 ELSE 0 END)
      AS on_time_deliveries
FROM delivery_reporting_source
WHERE tenant_ref = :authorized_tenant_ref
  AND delivery_month >= :from_month
  AND delivery_month < :to_month_exclusive
GROUP BY province_code, delivery_month;
~~~

Không cần đưa tên, điện thoại hay địa chỉ chi tiết vào application để đếm theo tỉnh/tháng. Nếu một đơn có nhiều sự kiện, phải xác định **đơn vị đếm** và xử lý trùng lặp đúng cách. Báo cáo tổng hợp vẫn cần kiểm tra khả năng suy luận từ **nhóm nhỏ, bộ lọc giao nhau và dữ liệu phụ trợ**.

## 7. Java và Spring Data JPA: projection thay cho entity đầy đủ

Spring Data JPA có thể trả **entity, interface projection, DTO/record projection hoặc kết quả truy vấn tùy chỉnh**. Để giảm dữ liệu truyền từ DB, hãy kiểm tra **SQL thực sự được ORM tạo ra**, không chỉ nhìn kiểu return của method.

### 7.1. Anti-pattern: đọc entity rồi map

~~~java
// Ví dụ minh họa: findById trả entity, có thể tải nhiều cột
// mặc dù response chỉ dùng 3 trường.
OrderEntity order = orderRepository.findById(orderId)
    .orElseThrow(NotFoundException::new);

return new OrderStatusDto(
    order.getOrderRef(),
    order.getDeliveryStatus(),
    order.getUpdatedAt()
);
~~~

Đoạn code này có thể có chỗ dùng hợp lệ khi nghiệp vụ cần **entity được quản lý để cập nhật** hoặc kiểm tra nhiều thuộc tính. Nhưng đối với màn hình chỉ đọc ba trường, nó không đạt mục tiêu giảm dữ liệu tại ranh giới DB → ứng dụng nếu query tải toàn bộ cột cơ bản.

### 7.2. DTO constructor projection rõ ràng

Giả định:

- Entity tên **OrderEntity** thuộc package do dự án định nghĩa.
- Entity có thuộc tính **tenantRef, orderRef, deliveryStatus, updatedAt**.
- Kiểu **deliveryStatus** trong ví dụ là String và **updatedAt** là Instant.
- Service gọi repository **sau khi xác minh quyền truy vấn dữ liệu tương ứng**.

~~~java
package com.example.orders;

import java.time.Instant;

public record OrderStatusDto(
    String orderRef,
    String deliveryStatus,
    Instant updatedAt
) {}
~~~

~~~java
package com.example.orders;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository extends JpaRepository<OrderEntity, Long> {

    @Query("""
        select new com.example.orders.OrderStatusDto(
            o.orderRef,
            o.deliveryStatus,
            o.updatedAt
        )
        from OrderEntity o
        where o.tenantRef = :tenantRef
          and o.orderRef = :orderRef
        """)
    Optional<OrderStatusDto> findStatusForTenant(
        @Param("tenantRef") String tenantRef,
        @Param("orderRef") String orderRef
    );
}
~~~

JPQL constructor expression tạo **DTO chứa ba thuộc tính được chọn**, không cần materialize nguyên OrderEntity làm kết quả. Tuy nhiên, còn phụ thuộc mapping và query sinh ra; phải kiểm chứng trong ứng dụng thật. Không sao chép tên trường của ví dụ vào dự án khi schema khác.

### 7.3. Service xác thực quyền trước khi đọc

~~~java
package com.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderStatusService {

    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;

    public OrderStatusService(
        OrderRepository orders,
        OrderAccessPolicy accessPolicy
    ) {
        this.orders = orders;
        this.accessPolicy = accessPolicy;
    }

    @Transactional(readOnly = true)
    public OrderStatusDto getStatus(
        AuthenticatedActor actor,
        String orderRef
    ) {
        // Policy phải xác minh quyền đọc đúng đối tượng và mục đích.
        accessPolicy.requireCanReadStatus(actor, orderRef);

        String tenantRef = actor.authorizedTenantRef();

        return orders.findStatusForTenant(tenantRef, orderRef)
            .orElseThrow(OrderNotFoundException::new);
    }
}
~~~

Các kiểu **OrderEntity, AuthenticatedActor, OrderAccessPolicy, OrderNotFoundException** là thành phần giả định; code này nhằm minh họa **cách kết hợp quyền và projection**, không phải dự án hoàn chỉnh có thể build độc lập. **@Transactional(readOnly = true)** chủ yếu là tín hiệu tối ưu/hành vi giao dịch tùy provider, **không phải authorization hoặc bảo vệ dữ liệu tự động**.

### Phòng ngừa lỗi phân quyền do kiểm tra tách rời

Khi kiểm tra quyền rồi mới query, trạng thái phân công có thể đổi giữa hai bước. Tùy mức rủi ro và kiến trúc, cần kiểm tra điều kiện quyền trong **cùng query**, dùng chính sách cơ sở dữ liệu, version, transaction phù hợp hoặc cơ chế khác để tránh sai lệch **time-of-check to time-of-use**. Không xem đoạn service trên là đủ cho mọi race condition.

## 8. Interface projection và các bẫy ORM

Spring Data JPA cũng hỗ trợ interface projection:

~~~java
public interface OrderStatusView {
    String getOrderRef();
    String getDeliveryStatus();
    java.time.Instant getUpdatedAt();
}
~~~

Trong nhiều truy vấn đơn giản, projection dạng này giúp giảm dữ liệu được chọn ở **các thuộc tính top-level**. Nhưng không nên mặc định mọi **nested projection** hoặc biểu thức tùy biến đều chỉ load đúng vài cột. Cách Spring Data JPA và JPA provider thực hiện JOIN/materialization phụ thuộc kiểu truy vấn và mapping.

### Các điểm cần xem khi review query

| Kỹ thuật/đặc điểm | Rủi ro over-fetch | Cách kiểm tra |
| --- | --- | --- |
| **repository.findById** | Entity cơ bản có thể được load toàn bộ cột đã map. | Quan sát SQL và số cột thực tế. |
| **DTO constructor projection** | Khớp đúng trường ở kết quả query, nhưng có thể thêm JOIN không cần. | Kiểm tra SELECT, JOIN và kích thước kết quả. |
| **Interface projection** | Có thể tối ưu thuộc tính đơn giản; quan hệ lồng nhau có thể kéo thêm dữ liệu. | Test SQL cho từng method, tránh giả định. |
| **@EntityGraph** | Dùng để tải các quan hệ mong muốn, dễ kéo cả entity/quan hệ quá rộng nếu áp sai use case. | Chỉ dùng khi cần quan hệ đó; không coi EntityGraph là column projection. |
| **Fetch join** | Có thể load object liên quan, tạo kết quả lớn hoặc lặp hàng. | Chỉ fetch quan hệ thực sự cần; xem SQL và số hàng. |
| **EAGER association** | Có thể làm truy vấn/load entity chạm nhiều bảng ngoài mục đích. | Review mapping và hành vi provider. |
| **LAZY association** | Tránh một số load ban đầu nhưng getter/serializer có thể kích hoạt query phụ. | Kiểm soát traversal, DTO và test N+1. |
| **Entity trả thẳng qua REST** | Serializer có thể đọc nhiều thuộc tính, lộ trường hoặc kích hoạt lazy load. | Không trả managed entity trực tiếp cho API nhạy cảm. |

### N+1 và over-fetch là hai vấn đề liên quan nhưng khác nhau

**Over-fetch** là lấy nhiều dữ liệu hơn mục đích cần. **N+1** là hiện tượng query bổ sung cho mỗi phần tử khi đọc quan hệ, có thể gây vấn đề hiệu năng. Một fetch join có thể giảm N+1 nhưng vẫn **load quá nhiều dữ liệu nhạy cảm**; một DTO projection có thể giảm cột nhưng vẫn N+1 nếu service gọi thêm getter/repository cho từng hàng.

Giải pháp nên tối ưu **đúng câu hỏi nghiệp vụ**: một truy vấn chọn những trường cần từ quan hệ thực sự dùng, giới hạn hàng, tránh cả N+1 lẫn object graph không liên quan. Đừng sửa một vấn đề hiệu năng bằng cách load mọi quan hệ.

## 9. Tránh load toàn bộ tập record: paging, keyset, batch và streaming

Không load toàn bộ record còn mang nghĩa **không kéo hàng triệu hàng cùng lúc** chỉ để xử lý một lô hoặc hiển thị một trang.

### 9.1. Paging có giới hạn

~~~sql
-- Minh họa phân trang SQL; cú pháp LIMIT/OFFSET tùy hệ quản trị.
SELECT order_ref, delivery_status, updated_at
FROM orders
WHERE tenant_ref = :authorized_tenant_ref
  AND delivery_status = :requested_status
ORDER BY updated_at DESC, order_ref DESC
LIMIT :page_size OFFSET :offset;
~~~

**page_size** phải có giới hạn do server kiểm soát; không cho client đặt số cực lớn. Sort cần ổn định với tie-breaker; lọc quyền phải nằm **trước khi phân trang hợp lý**, không lấy 10.000 record rồi lọc trong app khiến kết quả vừa sai vừa lộ data tới bộ nhớ.

### 9.2. Keyset/seek pagination cho tập lớn

Với danh sách có khóa sắp xếp phù hợp, có thể dùng vị trí cuối trang trước để truy vấn tiếp:

~~~sql
-- :cursor_updated_at và :cursor_order_ref thuộc trang trước,
-- đã được bảo vệ và gắn với cùng bộ lọc/quyền.
SELECT order_ref, delivery_status, updated_at
FROM orders
WHERE tenant_ref = :authorized_tenant_ref
  AND delivery_status = :requested_status
  AND (
       updated_at < :cursor_updated_at
       OR (updated_at = :cursor_updated_at
           AND order_ref < :cursor_order_ref)
  )
ORDER BY updated_at DESC, order_ref DESC
LIMIT :page_size;
~~~

Keyset có thể giảm chi phí offset lớn và tránh một số vấn đề di chuyển vị trí, nhưng phải thiết kế **sắp xếp, khóa duy nhất, quyền, trạng thái dữ liệu thay đổi và cursor** đúng. Cursor không phải quyền truy cập: nó cần được kiểm tra/tái ràng buộc với actor, tenant, bộ lọc hoặc ký/đóng gói theo kiến trúc.

### 9.3. Streaming và batch

Khi cần xử lý nhiều hàng thật sự, dùng **batch giới hạn, streaming có quản lý tài nguyên, checkpoint** hoặc xử lý ngay tại database khi phù hợp. Streaming không đồng nghĩa giảm **tổng dữ liệu đã đọc**; nó chủ yếu thay đổi cách giữ dữ liệu trong bộ nhớ. Nếu stream SELECT * qua một triệu record, toàn bộ những trường đó vẫn đi qua đường xử lý.

Với JPA, stream có thể cần transaction/connection mở trong thời gian đọc; phải **đóng stream, quản lý transaction, fetch size và backpressure** theo provider. Không giữ entity trong persistence context vô hạn. Nếu chỉ tính tổng, hãy để DB tính thay vì stream từng hàng để cộng thủ công.

### 9.4. Hạn chế số hàng ở đúng phạm vi

Một endpoint xem lịch sử có thể chỉ cần **30 ngày gần đây**; một batch giao vận chỉ cần **đơn được phân công chưa hoàn tất**. Giới hạn theo khoảng thời gian/điều kiện trước khi phân trang. Không tự đặt quy tắc 30 ngày cho mọi nghiệp vụ; thời hạn phải theo use case và policy được phê duyệt.

## 10. Xử lý tổng hợp ở nguồn thay vì tải từng record để tính toán

Một mục đích phổ biến là KPI, dashboard và báo cáo. Nếu chỉ cần tổng, tỷ lệ, min/max hoặc số bản ghi, ứng dụng thường không cần dữ liệu ở cấp từng người.

### Cách dễ bị over-processing

~~~java
// Ý tưởng không phù hợp khi chỉ cần số đếm:
// List<OrderEntity> allOrders = orderRepository.findAll();
// long count = allOrders.stream()
//     .filter(o -> o.getTenantRef().equals(tenant))
//     .filter(o -> o.getDeliveryStatus().equals("DELIVERED"))
//     .count();
~~~

Mã ví dụ đã bị comment để nhấn mạnh việc đọc quá nhiều bản ghi và lọc quyền trong bộ nhớ. Nếu dự án thực sự chạy kiểu này, dữ liệu ngoài phạm vi đã đi vào application **trước khi bị filter**.

### Hướng dùng query tổng hợp có điều kiện

~~~sql
SELECT COUNT(*) AS delivered_count
FROM orders
WHERE tenant_ref = :authorized_tenant_ref
  AND delivery_status = 'DELIVERED'
  AND updated_at >= :from_utc
  AND updated_at < :to_utc;
~~~

Phía ứng dụng nhận một con số thay vì cả tập OrderEntity. Nhưng thống kê vẫn cần kiểm soát **phạm vi tenant, nhóm nhỏ, bộ lọc, tần suất query, sai lệch do dữ liệu trùng** và quyền hiển thị. Không tự coi COUNT trả về là dữ liệu Public chỉ vì không chứa tên.

### Giới hạn của “push computation to database”

Hàm/điều kiện SQL vẫn có thể xử lý dữ liệu nhạy cảm **bên trong DB**. Mục tiêu ở đây là tránh **truyền chi tiết không cần ra khỏi DB**, không phải khẳng định dữ liệu không được xử lý chút nào. DBA, engine, audit truy vấn và backup vẫn cần bảo vệ theo classification và chính sách.

## 11. Chỉ đọc khi cần: tránh eager load và prefetch thiếu mục đích

Ngay cả khi từng query đã chọn đúng cột, ứng dụng vẫn có thể **đọc sớm hoặc đọc nền quá nhiều**:

- Trang danh sách chỉ hiển thị tên danh mục nhưng prefetch tất cả hồ sơ chi tiết cho mọi dòng.
- API login load toàn bộ profile, lịch sử và danh sách quyền mở rộng trong khi chỉ cần xác thực và thông tin tối thiểu.
- Worker nạp dữ liệu 12 tháng của mọi tenant để tạo báo cáo một tuần của một tenant.
- Một ứng dụng mobile tự tải tất cả đơn và địa chỉ “để dùng offline” dù người dùng chỉ mở một đơn.
- Một GraphQL resolver truy cập toàn bộ entity rồi lọc các trường theo query selection.

**Prefetch có thể hợp lệ** khi đáp ứng use case đã được phê duyệt, nhưng phải cân đối độ trễ với **scope, dung lượng, độ tươi, quyền, vùng lưu tạm và retention**. Không coi “có thể người dùng sẽ mở sau” là lý do mặc định tải thông tin nhạy cảm của nhiều người.

### Tách summary và detail

Một API có thể có:

~~~text
GET /orders/{ref}/status
    -> chỉ dữ liệu trạng thái đã được phép.

GET /orders/{ref}/delivery-contact
    -> chỉ thông tin liên hệ cần cho người có nhiệm vụ,
       sau kiểm tra quyền và mục đích riêng.

GET /reports/delivery-performance
    -> số liệu tổng hợp theo phạm vi được duyệt.
~~~

Cách tách này giúp từng đường có **purpose, DTO, quyền, cache và retention** phù hợp. Tránh ép mọi use case đi qua một method **getFullCustomerProfile()** rồi loại bỏ trường ở cuối.

## 12. Trường cần cho điều kiện lọc khác trường cần đưa ra ngoài

Minimization không có nghĩa bỏ mọi trường nhạy cảm khỏi toàn bộ phép xử lý bất chấp mục đích. Một trường có thể được dùng **trong DB để lọc/quyết định**, nhưng không cần rời nguồn.

Ví dụ, để xác định đơn thuộc đối tác nào, DB có thể cần **carrier_ref**, nhưng payload trả cho khách chỉ cần **trạng thái đơn**. Để tính tổng doanh thu theo kỳ, DB có thể cần trường giá trị giao dịch, nhưng kết quả cuối chỉ là **số tổng**, không có từng giao dịch.

| Trường | Dùng ở đâu | Có cần ra response không? |
| --- | --- | --- |
| tenant_ref | WHERE/JOIN để tách tenant. | Thường không, trừ use case có nhu cầu hợp lệ. |
| staff_ref | Điều kiện kiểm tra đơn được phân công. | Không tự cần trong UI khách hàng. |
| delivery_address | Bước thực hiện giao vật lý khi có mục đích. | Không cho dashboard trạng thái hoặc KPI thông thường. |
| order_amount | Tính tổng/đối soát trong xử lý được duyệt. | Không cần trả từng dòng cho báo cáo chỉ cần tổng. |
| status | Hiển thị trạng thái và lọc danh sách. | Có, trong use case xem trạng thái. |

**Cần phân loại cả quá trình xử lý ở nguồn**: hạn chế người được định nghĩa query, quyền truy cập DB và phương thức chạy, ngay cả khi kết quả trả ra ít trường.

## 13. An toàn dữ liệu khi update: không load toàn bộ record có luôn đúng?

Với tác vụ **chỉ đọc**, projection thường là lựa chọn tự nhiên. Với tác vụ **cập nhật**, tối ưu đọc có thể cần cách tiếp cận khác.

### 13.1. Khi chỉ đổi một trạng thái

Nếu nghiệp vụ cho phép và quyền/invariant có thể được kiểm soát đúng, một lệnh UPDATE có điều kiện có thể tránh đọc toàn bộ object vào bộ nhớ:

~~~sql
-- Giả định có optimistic version và policy đã xác minh thao tác.
UPDATE orders
SET delivery_status = :new_status,
    version = version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND order_ref = :authorized_order_ref
  AND version = :expected_version;
~~~

Sau khi chạy, hệ thống phải kiểm tra số hàng cập nhật để nhận diện **không tìm thấy, thiếu quyền/điều kiện hoặc xung đột version** theo cách không làm lộ sự tồn tại của object ngoài quyền. Một UPDATE trực tiếp không tự tạo ra authorization, audit, validation hay domain event.

### 13.2. Khi nào cần load thêm dữ liệu?

Nếu thay đổi phụ thuộc vào trạng thái khác, quy tắc kinh doanh phức tạp hoặc ràng buộc nhiều quan hệ, **đọc dữ liệu cần thiết và thực thi transaction đúng** quan trọng hơn việc giảm số cột bằng mọi giá. Có thể dùng projection cho validation, SELECT ... FOR UPDATE khi phù hợp hoặc entity được quản lý nếu cần lifecycle hooks; mỗi lựa chọn cần kiểm thử đầy đủ.

**Đừng thay update nghiệp vụ có kiểm soát bằng một lệnh UPDATE “nhanh”** chỉ để loại bỏ entity load nhưng lại bỏ qua bất biến miền, kiểm toán, thông báo sự kiện hoặc kiểm tra quyền. Mục tiêu là **không load dữ liệu dư**, không phải bỏ những dữ liệu thật sự cần cho tính đúng đắn.

## 14. Không đưa dữ liệu đã load dư sang API, log, cache hoặc message

Đọc toàn bộ record gây rủi ro nhất khi object đi tiếp qua nhiều tầng:

~~~mermaid
flowchart LR
    A[("Database: hồ sơ đầy đủ")] --> B["Service query"]
    B --> C["Projection theo purpose"]
    C --> D["Authorization và DTO API"]
    D --> E["Response đúng trường"]
    C --> F["Cache chỉ giữ projection cần"]
    C --> G["Event có schema tối thiểu"]
    D -. "Metadata cần thiết" .-> H[("Audit / log có quyền")]
    B -. "Không truyền entity đầy đủ" .-> I["Ngăn over-processing"]
    E --> J["Bên nhận đã được kiểm tra"]
~~~

### 14.1. API / response

Không trả **managed entity** trực tiếp làm API contract cho tài sản nhạy cảm. Dùng DTO gắn với use case và kiểm tra serializer có đưa ra trường mới khi entity thay đổi hay không. Nếu chọn GraphQL, trường do client yêu cầu không tự cho phép client truy cập mọi trường; resolver vẫn cần field-level authorization và hạn chế độ sâu/khối lượng phù hợp.

### 14.2. Cache

**Chỉ cache projection**, không cache entity giàu dữ liệu vì tiện. Xét key, tenant, actor scope, TTL và invalidation. Cache hit không được bỏ qua authorization, đặc biệt sau khi quyền bị thu hồi. TTL không chứng minh dữ liệu đã bị xóa khỏi snapshot/backup.

### 14.3. Event và queue

Consumer chỉ cần **order_ref + status** thì không nên publish nguyên CustomerEntity hoặc OrderEntity. Nếu event phục vụ nhiều consumer, tránh giả định mọi consumer đều được phép nhận toàn bộ dữ liệu của consumer nhạy cảm nhất. Có thể chia event theo mục đích/miền và quản lý schema, quyền và retention tương ứng.

### 14.4. Log, tracing, exception

Không log nguyên entity, request body hoặc result set khi debug. Hibernate SQL logging, bind parameter logging, APM và error reporting có thể vô tình chứa dữ liệu nhạy cảm. Cần chính sách log metadata tối thiểu và quyền vận hành riêng.

### 14.5. Export và đối tác

Một đối tác giao vận hợp lệ vẫn chỉ nên nhận **đúng đơn được phân công và đúng trường cần cho giao**. DTO export và điều kiện WHERE là hai lớp tối thiểu hóa khác nhau; việc có nhãn Confidential và kết nối TLS không hợp thức hóa gửi dữ liệu thừa.

## 15. Data map cho “không load toàn bộ record”

Để đánh giá tính hiệu lực, cần xem không chỉ SQL mà **toàn tuyến dữ liệu**:

~~~mermaid
flowchart TD
    P["Purpose + field/row mapping đã duyệt"] --> Q["Query chọn cột/hàng cần"]
    S[("Nguồn có dữ liệu nhạy cảm")] --> Q
    A["Danh tính + quyền + tenant"] --> Q
    Q --> D["DTO / projection"]
    D --> U["API/UI đúng phạm vi"]
    D --> V["Service nghiệp vụ được phân quyền"]
    D --> R["Kết quả tổng hợp nếu cần"]
    D -. "Chỉ phần cần cache" .-> C[("Application / Redis cache")]
    D -. "Chỉ metadata phù hợp" .-> L[("Log / trace / audit")]
    V --> E["Event / export đúng schema"]
    S -. "Backup theo lịch" .-> B[("Backup nguồn")]
    C -. "Persistence nếu bật" .-> T[("Cache snapshot")]
    P --> X["Review khi mục đích/schema/quyền đổi"]
    X --> Q
~~~

### Câu hỏi cần trả lời ở mỗi node

1. **Nguồn:** tài sản, bảng, cột và nhãn nào đang có?
2. **Query:** có SELECT * / query không giới hạn hoặc JOIN quan hệ thừa không?
3. **Projection:** mapping có chứa trường chỉ vì entity có sẵn không?
4. **Application memory:** có giữ entity hoặc tập record lớn lâu hơn nhiệm vụ cần không?
5. **API/export:** actor và recipient có quyền với **cột lẫn hàng** không?
6. **Cache:** entry chứa field nào, TTL bao lâu, key có PII không?
7. **Log/audit:** có ghi result set, query bind values, stack trace chứa payload không?
8. **Backup/test:** có bản sao dữ liệu thật ở nơi yếu quyền hơn không?
9. **Retention/deletion:** các bản dẫn xuất có được xử lý đúng khi hết mục đích không?

Một thay đổi từ SELECT * sang projection **không sửa những bản sao cũ**. Cần kế hoạch xử lý cache, log, file export, dữ liệu test và backup hiện hữu theo lịch và chính sách được phê duyệt.

## 16. Những cân nhắc hiệu năng khi giảm dữ liệu xử lý

Giảm cột/hàng thường giúp giảm dữ liệu truyền và kích thước object, nhưng không nên gắn nhãn mọi projection là “luôn nhanh hơn”.

### 16.1. Index và query plan

Nếu query phải JOIN nhiều bảng hoặc filter trên cột thiếu index, thời gian xử lý vẫn có thể cao. Tùy hệ quản trị, một **covering index** có thể giúp một truy vấn chỉ đọc những trường nằm trong index, nhưng không thể suy từ SQL mà không xem execution plan. Không tạo index chứa quá nhiều dữ liệu nhạy cảm chỉ để lấy tốc độ khi chưa đánh giá storage/backup/quyền.

### 16.2. N+1 và query nhỏ quá mức

Đôi khi việc thay một query thành hàng trăm query riêng để lấy từng trường làm tăng tải và giữ connection lâu. Cần đo **số query, tổng bytes, latency, allocations, CPU và quyền**. Một query có JOIN chính xác và projection phù hợp có thể tốt hơn việc đọc cột nhỏ nhưng gọi vô số lần.

### 16.3. Batch size

Batch quá lớn dễ tăng RAM và tác động khi lộ dữ liệu trong memory/dump; batch quá nhỏ tăng round trip. Chọn kích thước theo use case, dữ liệu và năng lực hệ thống, có giới hạn server và checkpoint. Không có một con số batch-size cố định an toàn cho mọi bài toán.

### 16.4. Kết quả cache và thay đổi quyền

Cache projection ít trường vẫn có thể chứa thông tin cá nhân hoặc thông tin về hoạt động. Đặt TTL/invalidation theo nhu cầu độ tươi và thu hồi quyền. Không thay kiểm tra quyền bằng việc “cache chỉ giữ ba cột”.

### 16.5. Các phép đo cần tách

| Metric | Ý nghĩa | Cảnh giác |
| --- | --- | --- |
| Cột trả về/query | Phát hiện SELECT * hoặc tăng trường ngoài ý muốn. | Số cột ít không bảo đảm không có secret. |
| Hàng đọc và hàng trả | Phát hiện truy vấn hoặc batch quá rộng. | DB có thể quét nhiều hàng nội bộ dù chỉ trả ít. |
| Bytes DB → app | Đo dữ liệu thực sự đi qua ranh giới. | Không tự phản ánh tất cả bản sao cache/log. |
| Độ trễ p95/p99 | Kiểm tra trải nghiệm sau khi thay đổi. | Không đánh đổi quyền và minimization chỉ vì latency. |
| Object allocations/heap | Đo tác động memory. | Không cần log nội dung object để đo. |
| Số query/JOIN | Phát hiện N+1 hoặc JOIN không cần. | Ít query vẫn có thể load nhiều dữ liệu thừa. |
| Sensitive-field leakage findings | Phát hiện field ngoài allowlist ở API/cache/log. | Dùng fixture và metadata; không ghi giá trị thật vào metric. |

## 17. Phân loại, masking và retention ở tầng xử lý

### 17.1. Nhãn không tự giới hạn query

Một bảng được gắn **Confidential** nhưng service account có quyền SELECT * vẫn có thể đọc hàng loạt cột ngoài mục đích. Nhãn phải chuyển thành **thiết kế quyền, data contract, query, DLP và review** ở các điểm có liên quan.

### 17.2. Masking không thay cho projection

Nếu app SELECT số điện thoại đầy đủ rồi chỉ hiển thị **000****000** ở UI, masking có thể hữu ích tại giao diện nhưng **số gốc đã được load**. Khi use case không cần số điện thoại, cách giảm tốt hơn là **không đưa cột đó vào truy vấn**. Khi use case cần một phần, có thể cân nhắc phép biến đổi tại nguồn hoặc DTO phù hợp với chính sách, đồng thời kiểm tra khả năng tái nhận diện và tính đúng của kết quả.

### 17.3. Retention và xóa dữ liệu nguồn

Không load trường dư **không xóa dữ liệu đang lưu**. Khi dữ liệu hết mục đích hoặc có yêu cầu xử lý theo chính sách, phải xem database, cache, bảng dẫn xuất, event, file export, search index, log, backup và môi trường thử nghiệm. Tránh giữ một bản ghi ở nơi khác chỉ vì hệ thống ban đầu đã truy vấn ít cột.

### 17.4. Dữ liệu thử nghiệm

Một query projection có thể được test bằng dữ liệu tổng hợp nhân tạo. Không cần sao chép toàn bộ bảng production vào staging để kiểm tra query chỉ trả ba trường. Nếu test cần tình huống nhạy cảm, dùng **field giả, record giả, tenant giả và chuỗi đánh dấu** để kiểm tra việc không load/không phát tán.

### 17.5. Aggregate impact

Ba cột được chọn từ **một triệu người** có thể gây tác động lớn hơn một record đầy đủ tùy loại thông tin. Nhiều projection nhỏ kết hợp ở một service cũng có thể tái tạo hồ sơ toàn diện. Vì thế phải đánh giá **tập dữ liệu và quyền ở cấp hệ thống**, không coi mỗi DTO nhỏ là bằng chứng rủi ro thấp.

## 18. Kiểm thử: chứng minh thật sự không load dư

### 18.1. Test SQL sinh ra

Với Spring Data JPA, cần kiểm tra SQL thực tế trong môi trường test theo cơ chế có kiểm soát (ví dụ SQL capture, test query instrumentation hoặc kiểm tra SELECT qua integration test). Xác minh query dùng projection và điều kiện tenant/quyền; không chỉ assert JSON có ba field.

**Cẩn trọng:** bật logging SQL kèm bind parameter ở production có thể ghi thông tin nhạy cảm vào log. Nên kiểm tra bằng fixture giả trong test và giữ dữ liệu query/trace theo quyền và lịch phù hợp.

### 18.2. Test serialized API

Dùng record giả có nhiều trường nhạy cảm, gọi endpoint theo actor có quyền và assert response chỉ chứa **field allowlist**. Test không cho các field bị cấm xuất hiện sau khi thêm trường mới vào entity.

### 18.3. Test quyền theo hàng và tenant

Tạo hai tenant với **cùng order_ref**, actor A chỉ có quyền tenant A, actor B thuộc tenant B. Đảm bảo A không đọc được B qua API, cache hoặc repository. Trong cùng tenant, thêm trường hợp một đơn **không thuộc phân công** để kiểm tra quyền ở cấp object.

### 18.4. Test truy cập bất hợp lệ

Cho actor có quyền đọc trạng thái nhưng không có quyền đọc thông tin liên hệ. Kiểm tra endpoint status không load, cache hoặc log thông tin liên hệ. Không chỉ xác minh response thiếu trường: cần kiểm tra projection và side effects.

### 18.5. Test phân trang và giới hạn

Tạo tập dữ liệu giả nhiều trang; yêu cầu page_size vượt giới hạn, cursor sai tenant, bộ lọc rỗng và danh sách lớn. Hệ thống phải giới hạn số bản ghi, kiểm tra quyền và không tải toàn bộ tập rồi mới cắt trong bộ nhớ.

### 18.6. Test cache/log/event

Chèn giá trị đánh dấu giả vào các trường không cần; thực thi use case chỉ đọc trạng thái. Kiểm tra **cache value, emitted event, log, tracing và export** không chứa các giá trị đó. Với một số hệ thống, không thể quan sát mọi bộ đệm nội bộ; hãy ghi rõ giới hạn và kiểm tra những thành phần trong phạm vi quản trị.

### Ma trận test theo ranh giới

| Ranh giới/kiểm tra | Dữ liệu thử | Tiêu chí đạt |
| --- | --- | --- |
| **DB → app** | Entity giả có 10 trường, màn hình cần 3. | SQL chỉ chọn trường cần, không materialize entity đầy đủ. |
| **Authorization** | Cùng tenant nhưng object ngoài phân công. | Không trả dữ liệu, không cho phép bypass bằng cách đổi ID. |
| **Cross-tenant** | Hai tenant có cùng mã đơn. | Không trả record của tenant khác. |
| **App → API** | Entity bổ sung field contact mới. | JSON schema không tự xuất hiện field mới. |
| **App → cache** | Cache status projection. | Entry không chứa customer profile/ghi chú. |
| **App → event** | Consumer chỉ cần ID/status. | Event schema không chứa địa chỉ hoặc lịch sử mua. |
| **App → log** | Lỗi mapper với chuỗi đánh dấu giả. | Log không dump value nhạy cảm hoặc nguyên entity. |
| **Batch** | Tập 20.000 bản ghi giả. | Không có findAll unbounded; có giới hạn/lô được kiểm soát. |
| **Report** | KPI theo tỉnh/tháng. | Ứng dụng nhận số tổng hợp, không load hồ sơ cá nhân. |
| **Permission revoked** | Thay đổi quyền giữa các lần gọi. | Truy cập tiếp theo tuân quyền hiện tại theo thiết kế. |
| **Retention** | Dữ liệu giả đã quá hạn. | Tác vụ và bản sao trong phạm vi được xử lý theo policy. |
| **Backup/test** | Fixture có dấu hiệu nhạy cảm giả. | Không cần snapshot production để test và không đưa raw payload vào staging. |

### Gherkin minh họa

~~~gherkin
Feature: Processing minimization for order status

  Scenario: Read only the fields required for the status view
    Given a stored order contains contact details and purchase history
    And the actor is authorized to see the order status
    When the actor requests the order status
    Then the repository query selects only approved status fields
    And the API returns only order reference, status and update time
    And no unrelated contact fields are stored in the status cache

  Scenario: A summary endpoint must not read another tenant's data
    Given tenant A and tenant B have orders with the same reference
    And the actor belongs to tenant A
    When the actor requests the status
    Then the query is restricted to the authorized tenant and object
    And tenant B data is neither returned nor cached for tenant A

  Scenario: Analytics returns aggregates instead of raw customer records
    Given a reporting purpose needs delivery counts by province and month
    When the reporting job runs
    Then it queries the required aggregate dimensions and measures
    And it does not materialize raw contact details in the application
    And access to small groups follows the approved disclosure policy
~~~

Đây là **kịch bản nghiệm thu dự kiến**, không phải tuyên bố test đã chạy trên dự án. Cần xác minh SQL và side effects bằng tool phù hợp trong bước triển khai thực tế.

## 19. Tình huống xuyên suốt: ba cách viết API trạng thái đơn

**Bối cảnh:** một hệ thống thương mại điện tử có dữ liệu giao nhận và lịch sử đơn. Nhân viên hỗ trợ cần xem **trạng thái của đơn được phân công**. Nhà phân tích cần tỷ lệ giao đúng hạn theo tỉnh; đối tác giao vận cần một số thông tin giao của các đơn thuộc mình.

### Phương án A — Load entity toàn phần, filter trong Java

~~~text
orders = repository.findAll()
authorized = orders.filter(order -> order.tenant == actor.tenant)
                   .filter(order -> assignedToActor(order, actor))
statusDto = authorized.map(order -> fields(order.ref, order.status))
~~~

**Vấn đề:**

- Record ngoài quyền đã vào application trước khi được lọc.
- Các trường liên hệ, địa chỉ và lịch sử có thể bị load dù không dùng.
- Tập lớn tốn RAM/độ trễ, dễ gây lỗi khả dụng.
- Dễ vô tình log/cache nguyên entity.
- Không đảm bảo đúng quyền khi phân trang sau filter.

### Phương án B — Load đúng một entity rồi trả DTO

~~~text
order = repository.findById(orderId)
checkAuthorization(order, actor)
return statusDto(order.ref, order.status, order.updatedAt)
~~~

**Tiến bộ so với A:** không load cả bảng nếu findById dùng đúng. **Điểm yếu:** các cột còn lại của entity vẫn có thể vào bộ nhớ; kiểm tra quyền sau khi load có thể đưa record chưa được phép vào app. Trong một số use case update, entity đầy đủ có thể cần thiết, nhưng không nên coi B là tối ưu cho mọi trang chỉ đọc.

### Phương án C — Xác định quyền, chọn đúng hàng/cột, trả projection

~~~text
actorContext = verifiedIdentityAndPermissions()
query = statusProjectionQuery(
    authorizedTenant,
    authorizedOrderScope,
    requestedOrderRef
)
return query.oneAuthorizedResult()
~~~

**Ưu điểm:** giới hạn dữ liệu ở truy vấn, rõ use case, dễ test contract, ít trường có thể lộ qua cache/log hơn. **Điều kiện bắt buộc:** quyền ở cấp đối tượng và tenant phải thật, không tin biến client tự truyền; xử lý race condition và dữ liệu stale khi cần.

### Bảng so sánh

| Tiêu chí | A: load toàn bảng | B: load một entity | C: query projection có scope |
| --- | --- | --- | --- |
| **Số hàng vào app** | Có thể rất lớn. | Thường một entity. | Hàng đúng phạm vi truy vấn. |
| **Số cột vào app** | Nhiều cột ngoài mục đích. | Có thể toàn bộ cột entity. | Chỉ cột thực sự chọn. |
| **Authorization** | Filter sau load nguy hiểm. | Có thể kiểm tra sau khi nhận entity. | Có thể kiểm soát cả trước và trong query. |
| **Rủi ro log/cache dư** | Cao hơn vì có nhiều object đầy đủ. | Vẫn có thể xảy ra. | Giảm lượng dữ liệu có sẵn để bị ghi nhầm. |
| **Hiệu năng** | Dễ tăng RAM và query không giới hạn. | Tùy mapping và quan hệ. | Thường có lợi cho read-only use case; cần đo. |
| **Độ phù hợp tác vụ update** | Kém. | Có thể phù hợp khi cần domain invariants. | Cần thiết kế riêng nếu ghi dữ liệu. |

**C vẫn không phải giải pháp hoàn chỉnh** nếu mapping sai, quyền thiếu, output dẫn xuất chứa dữ liệu nhạy cảm hoặc bị gửi tới người nhận không hợp lệ.

## 20. Khi nào không nên cực đoan “chỉ lấy một trường”?

Minimization yêu cầu **đúng và đủ**. Có những tác vụ cần nhiều thuộc tính để giữ tính đúng đắn:

- Quyết định giao hàng có thể cần **điều kiện trạng thái, địa chỉ và phương thức giao**, nhưng chỉ trong luồng được duyệt.
- Đối soát thanh toán có thể cần **số tiền, loại giao dịch, thời điểm và mã tham chiếu** để tránh sai kết quả.
- Điều tra sự cố có thể cần một tập bằng chứng có giới hạn nhằm giải thích thay đổi; quyền và thời hạn phải riêng.
- Cập nhật nghiệp vụ có nhiều bất biến có thể cần một số entity/quan hệ đầy đủ trong transaction.
- Chuyển đổi dữ liệu có thể cần đọc nguồn chi tiết trong phạm vi tin cậy để tạo **output đã tổng hợp hoặc được loại trường**.

Không nên cắt những trường cần thiết rồi để hệ thống **suy đoán**, tạo sai lệch hoặc không thực hiện được tác vụ. Tuy nhiên, **lý do cần trường phải được ghi lại**, phạm vi xử lý phải giới hạn và phần dư không được tiếp tục lan sang các service khác.

### Một phương pháp quyết định

Với từng field/relationship, hỏi:

1. Nếu không load nó, tác vụ có còn đúng không?
2. Có thể thực hiện tính toán/lọc ngay tại nguồn mà không đưa giá trị tới app không?
3. Có thể thay giá trị chi tiết bằng mã tham chiếu, flag hoặc dữ liệu tổng hợp không?
4. Tác vụ cần nó **ở giai đoạn nào**, với quyền nào và trong bao lâu?
5. Có thể tách thành một use case/endpoint riêng thay vì đưa vào mọi request không?

Đây là cách tối thiểu hóa **theo mục đích và thời điểm**, không chỉ tối ưu số byte.

## 21. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| SELECT * rồi dùng ba cột. | Dữ liệu thừa đi vào application. | Chọn cột ở SQL/DTO projection. |
| findAll() rồi lọc tenant trong Java. | Load dữ liệu ngoài quyền và quá nhiều hàng. | Lọc tại truy vấn theo phạm vi đã xác minh. |
| findById() rồi @JsonIgnore. | Entity có thể đã load trường dù JSON không trả. | Dùng projection tại nguồn cho read-only. |
| Dùng chung full entity cho mọi endpoint. | Mỗi use case bị kéo theo trường của use case khác. | DTO và contract theo mục đích. |
| Thêm @EntityGraph để chữa mọi N+1. | Dễ fetch thêm cả graph nhạy cảm ngoài nhu cầu. | Tối ưu JOIN/projection theo query thực. |
| Trả entity trực tiếp qua REST. | Rủi ro lộ trường mới/lazy relation qua serializer. | Dùng DTO explicit và test schema. |
| Paging sau khi đã load toàn bộ. | RAM tăng và có thể lộ dữ liệu ngoài phạm vi. | Paging/limit từ query tin cậy. |
| Cursor được coi là authorization. | Người có cursor có thể đọc dữ liệu sai quyền. | Ràng buộc quyền/tenant trong mỗi query. |
| Chỉ giảm cột mà không giảm hàng. | Vẫn có thể lộ hoạt động của số lượng lớn cá nhân. | Row scope, thời gian, giới hạn và aggregate. |
| Đếm KPI bằng cách kéo mọi record. | Over-processing, nguy cơ rò rỉ và chậm. | COUNT/GROUP BY tại nguồn theo đúng đơn vị đếm. |
| Dùng projection nhưng cache entity gốc. | Cache tiếp tục chứa dữ liệu dư. | Cache đúng projection và quyền. |
| Ghi result set để kiểm tra performance. | Log trở thành kho dữ liệu nhạy cảm. | Đo số hàng/bytes/latency bằng metadata. |
| Service account đọc được mọi bảng. | Minimize API không bù được quyền DB quá rộng. | Least privilege ở DB và ranh giới xử lý. |
| Hạ classification vì DTO chỉ có ba field. | Vẫn có thể chứa thông tin nhạy cảm hoặc liên kết lại. | Đánh giá payload, quy mô, recipient và aggregate impact. |
| Xóa cache nhưng bỏ qua backup/export. | Dữ liệu cũ vẫn tồn tại ngoài nguồn. | Data map và retention/xóa theo bản sao. |
| Viết UPDATE trực tiếp bỏ qua domain rules. | Gây sai trạng thái/audit/authorization. | Dùng update có điều kiện và invariant phù hợp. |

## 22. Bài tập thực hành: giảm dữ liệu xử lý trong hệ thống đặt lịch

### Bối cảnh

Một hệ thống đặt lịch phục vụ nhiều tenant có bảng **appointments** gồm:

- appointment_ref, tenant_ref, service_type, location_code, appointment_time, status, updated_at;
- customer_name, contact_email, contact_phone, home_address;
- free_text_note, support_history, identity_document_ref.

Hiện tại:

1. API **GET /appointments/{ref}/status** gọi **findAll()**, lọc tenant sau đó, rồi chỉ trả trạng thái và thời gian.
2. API danh sách lịch trả entity đầy đủ trong một page lớn; JSON serializer bỏ bớt trường bằng annotation.
3. Dashboard **đếm số lịch theo cơ sở/tuần** nhưng service load toàn bộ AppointmentEntity và dùng Java Stream để GROUP BY.
4. Khi cache miss, ứng dụng ghi nguyên JSON AppointmentEntity vào debug log.
5. Redis cache toàn bộ object với key chỉ là **appointment_ref**.
6. Export cho đối tác dịch vụ gửi cả **support_history** dù đối tác chỉ cần lịch được phân công.
7. Staging dùng snapshot production để test performance của màn hình chỉ hiển thị status.

### Yêu cầu

1. Chỉ ra **ít nhất tám** nguy cơ về minimization, phân quyền, log, cache và dữ liệu thử nghiệm.
2. Lập **purpose-to-field mapping** cho ba use case: xem status, nhắc lịch theo kênh được chọn, báo cáo số lịch theo cơ sở/tuần.
3. Thiết kế **DTO status** và câu SQL SELECT giới hạn đúng cột, tenant và object scope.
4. Giải thích vì sao dùng DTO sau findById vẫn có thể load quá nhiều dữ liệu.
5. Viết một repository Spring Data JPA dùng projection cho use case status; nêu cách kiểm tra SQL sinh ra.
6. Thiết kế phân trang ổn định cho danh sách lịch đã phân quyền; khi nào cân nhắc keyset?
7. Viết SQL aggregate để đếm lịch theo cơ sở/tuần; xác định đơn vị đếm và rủi ro nhóm nhỏ.
8. Đề xuất cách phân tách quyền và key cache cho hai tenant có cùng mã lịch, đồng thời giải thích vì sao key không thay authorization.
9. Lập kế hoạch xử lý log, cache, export, backup và dữ liệu test theo mục đích và retention.
10. Viết ít nhất **tám ca kiểm thử**, trong đó có kiểm tra SQL, payload sau serializer, cross-tenant, thu hồi quyền, pagination, log, cache và dữ liệu mới thêm vào entity.

### Gợi ý giải

Với màn hình status, chỉ cần **appointment_ref, appointment_time, status, updated_at**, cộng thêm service_type/location_code nếu UI thực sự sử dụng chúng. Trường liên hệ dành cho luồng nhắc lịch có điều kiện, không tự phải có trong status projection. Báo cáo cơ sở/tuần có thể dùng **location_code, khoảng thời gian và đơn vị đếm** để GROUP BY, không cần danh tính/địa chỉ. Với nhóm ít lịch, cần xem khả năng suy luận nếu công bố kết quả.

Truy vấn nên giới hạn **tenant được xác thực, lịch thuộc quyền xem, cột cần và số hàng**. Redis có thể cache projection nếu có nhu cầu được chứng minh, nhưng không cache full entity và phải kiểm tra quyền sau thu hồi. Debug log chỉ cần namespace, trạng thái hit/miss, thời gian và mã tương quan; không chứa object. Thử nghiệm bằng fixture giả với hai tenant dùng cùng appointment_ref và giá trị nhạy cảm giả để kiểm tra trường không được load/ghi.

### Mẫu đánh giá bài nộp

| Tiêu chí | Cần thể hiện |
| --- | --- |
| **Purpose/field matrix** | Rõ trường nào dùng cho use case nào và vì sao. |
| **SQL/JPA projection** | Không SELECT *, không materialize entity đầy đủ trong đường chỉ đọc. |
| **Row-scope authorization** | Điều kiện tenant và quyền object được xác minh. |
| **Performance** | Số hàng, pagination, SQL JOIN, dữ liệu truyền và memory có giới hạn. |
| **No secondary copies** | Cache, log, event, export và staging không nhận trường thừa. |
| **Lifecycle** | Nhãn, owner, retention, xóa và trigger review có dấu vết. |
| **Validation** | Test được thực hiện ở các ranh giới dữ liệu, không chỉ JSON response. |

## 23. Checklist triển khai “không load toàn bộ record”

1. **Mục đích đã cụ thể chưa?** Có nêu output, người dùng, người nhận và hành động cần dữ liệu?
2. **Đã lập mapping trường chưa?** Trường nào required/conditional/derived và trường nào không cần?
3. **Có SELECT * / findAll không giới hạn không?** Có thể thay bằng projection, tổng hợp và paging?
4. **DB → app có thực sự chỉ nhận cột cần không?** Đã xem SQL ORM sinh ra, không chỉ lớp DTO?
5. **Đã giới hạn hàng đúng quyền chưa?** Tenant, object, assignment và thời gian có ràng buộc ở tầng tin cậy?
6. **Có tách quyền với cách tạo cache key không?** Cache hit không bỏ qua authorization?
7. **Query có quan hệ JOIN thừa không?** Có thể giảm fetch graph và phòng N+1 cùng lúc?
8. **Batch/paging có giới hạn server chưa?** Không cắt dữ liệu sau khi load toàn bộ?
9. **Thống kê có tính ở nguồn không?** Tránh đọc chi tiết cá nhân khi chỉ cần aggregate?
10. **Có trả entity trực tiếp không?** API dùng DTO/schema explicit và test khi thêm field?
11. **Event và export có giảm dữ liệu không?** Consumer và đối tác nhận đúng trường/hàng theo purpose?
12. **Cache có lưu đúng projection không?** TTL, invalidation, key, persistence và bản sao đã được đánh giá?
13. **Log/tracing có an toàn không?** Không dump entity, bind parameter, token hoặc response body?
14. **Có phân loại payload dẫn xuất không?** Đã xét nhãn, linkability và aggregate impact?
15. **Có giữ tính đúng đắn khi update không?** Không bỏ invariant, authorization, transaction và audit vì muốn giảm load?
16. **Retention và xóa đã bao quát chưa?** DB, cache, event, export, backup, test và restore có trách nhiệm rõ?
17. **Test dùng dữ liệu giả và kiểm tra đúng ranh giới chưa?** SQL, serialized output, row-scope, cache/log và quyền được thử?
18. **Có đo hiệu quả và review thay đổi không?** Trường mới, query mới, mục đích mới và người nhận mới kích hoạt đánh giá lại?

**Không load toàn bộ record là một kỹ thuật tối thiểu hóa tại thời điểm xử lý: chỉ đọc đúng cột, hàng, quan hệ và khoảng dữ liệu cần thiết cho mục đích đã xác định.** Lợi ích bảo mật xuất hiện khi **dữ liệu không cần thiết không rời khỏi nguồn để đi vào bộ nhớ ứng dụng**, qua đó giảm cơ hội bị log, cache, xuất hoặc chia sẻ ngoài phạm vi. SQL projection, DTO và aggregate cần đi cùng **authorization theo đối tượng/tenant, phân loại, kiểm soát dữ liệu dẫn xuất, kiểm thử, retention và xóa** để tạo thành chính sách bảo vệ dữ liệu có thể kiểm chứng xuyên suốt vòng đời.
