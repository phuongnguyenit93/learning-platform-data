# Nhận biết tên phương thức quá dài và thời điểm chuyển cách truy vấn

Derived query của Spring Data JPA có thể diễn đạt một truy vấn ngắn bằng một dòng khai báo như `findByStatus(...)`. Khi yêu cầu phát triển thêm phạm vi tenant, khoảng thời gian, điều kiện OR, nhiều bộ lọc tùy chọn và sắp xếp, tên method có thể trở thành một biểu thức khó đọc hơn chính JPQL hoặc Criteria API.

Thời điểm chuyển cách truy vấn không được quyết định chỉ bằng số ký tự. Câu hỏi quan trọng hơn là: người đọc có hiểu đúng tập kết quả, nhóm logic, hợp đồng null và điều kiện bắt buộc mà không phải tự giải mã tên dài hay không? Bài này trình bày cách nhận biết giới hạn đó và chọn bước chuyển phù hợp trong Spring Data JPA.

Các ví dụ lấy API Spring Data JPA 3.5 làm mốc. Những kiểu như `PurchaseOrder`, `OrderStatus` đại diện cho mô hình được mô tả trong bài; khi áp dụng phải dùng đúng entity name và property path của dự án.

## 1. Khi derived query vẫn là lựa chọn tốt

Những method sau thường dễ hiểu nếu phù hợp use case:

```java
Optional<PurchaseOrder> findByOrderNumber(String orderNumber);

List<PurchaseOrder> findByStatus(OrderStatus status);

boolean existsByTenantIdAndOrderNumber(Long tenantId, String orderNumber);

Page<PurchaseOrder> findByTenantIdAndStatus(
        Long tenantId,
        OrderStatus status,
        Pageable pageable);
```

Chúng có một số đặc điểm thuận lợi:

- Điều kiện ít và ổn định.
- Property path ngắn, không có nhiều khả năng phân tách gây nhầm.
- Nhóm logic đơn giản.
- Số và ý nghĩa tham số dễ nhận ra.
- Kiểu kết quả, phân trang hoặc existence check khớp nhu cầu.

Không cần chuyển mọi derived method thành `@Query` chỉ để đồng nhất hình thức. Một dòng method rõ nghĩa có thể ít chi phí bảo trì hơn một chuỗi JPQL phải viết tay.

Tài liệu Spring Data JPA cũng chỉ ra rằng declared query phù hợp khi parser không hỗ trợ điều muốn diễn đạt hoặc tên method trở nên không cần thiết phức tạp. [Spring Data JPA 3.5: Declared Queries](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.declared-queries).

## 2. Một tên dài đang nói điều gì?

Giả sử entity `PurchaseOrder` có các thuộc tính:

| Thuộc tính | Kiểu minh họa | Ý nghĩa |
|---|---|---|
| `id` | Long | Định danh đơn. |
| `tenantId` | Long | Phạm vi tổ chức. |
| `status` | OrderStatus | Trạng thái đơn. |
| `priority` | int | Mức ưu tiên. |
| `createdAt` | Instant | Thời điểm tạo. |
| `totalAmount` | BigDecimal | Giá trị đơn. |
| `customer.email` | String qua quan hệ Customer | Email khách hàng. |

Một khai báo có thể phát triển thành:

```java
Page<PurchaseOrder> findByTenantIdAndStatusInAndCreatedAtGreaterThanEqualAndCreatedAtLessThanAndTotalAmountGreaterThanEqualAndCustomer_EmailContainingIgnoreCaseOrderByCreatedAtDescIdDesc(
        Long tenantId,
        Collection<OrderStatus> statuses,
        Instant fromInclusive,
        Instant untilExclusive,
        BigDecimal minimumTotal,
        String customerEmail,
        Pageable pageable);
```

Mỗi thành phần có thể có ý nghĩa hợp lệ, nhưng người đọc phải liên tục ghép:

```text
tenantId
AND status IN ...
AND createdAt >= ...
AND createdAt < ...
AND totalAmount >= ...
AND customer.email chứa chuỗi, không phân biệt hoa/thường
ORDER BY createdAt DESC, id DESC
```

Độ dài là tín hiệu về nhiều quyết định được nén vào một tên. Không thể xử lý triệt để chỉ bằng cách xuống dòng các tham số hoặc viết tắt property thành những chữ khó hiểu hơn.

Dấu gạch dưới trong `Customer_Email` giúp xác định ranh giới property traversal theo quy ước phù hợp. Nó không phải dấu phân nhóm điều kiện hay tên cột SQL.

## 3. Các dấu hiệu nên xem lại cách diễn đạt

| Dấu hiệu | Vì sao đáng xem lại |
|---|---|
| Người review phải tách từng keyword mới hiểu | Chi phí đọc đã cao hơn lợi ích của khai báo ngắn. |
| Nhiều `And` và `Or` trộn lẫn | Dễ hiểu sai nhóm logic. |
| Nhiều tham số cùng kiểu | Dễ đảo vị trí mà compiler không phát hiện. |
| Mỗi bộ lọc mới tạo thêm nhiều method gần giống | Repository đang chịu số tổ hợp của một màn hình tìm kiếm. |
| Có nhiều tham số tùy chọn | Tên cố định không diễn đạt rõ việc bật/tắt từng predicate. |
| Nhiều cấp quan hệ hoặc cùng một từ lặp lại | Property path khó nhận diện và dễ sai khi refactor mô hình. |
| Cần aggregate, nhóm hoặc kết quả báo cáo đặc biệt | Hình dạng truy vấn có thể đã vượt mục tiêu của derived method. |
| Cần kiểm soát fetch, count query hoặc SQL riêng | Một tên method không mô tả đủ hợp đồng thực thi cần quản lý. |

Một đội có thể có quy tắc lint về độ dài, nhưng đó là quy ước bảo trì. Nó không phải ranh giới ngữ nghĩa chung rằng method dưới một số ký tự luôn tốt và trên số đó luôn sai.

Tên ngắn cũng có thể nguy hiểm nếu nó che điều kiện sai. Tên dài vẫn có thể chấp nhận nếu điều kiện ít thay đổi và mọi người hiểu rõ, nhưng nên đánh giá bằng use case cùng chi phí thay đổi thật.

## 4. AND/OR là dấu hiệu mạnh hơn số ký tự

Xét method:

```java
List<PurchaseOrder> findByTenantIdAndStatusOrPriority(
        Long tenantId,
        OrderStatus status,
        int priority);
```

Cách đọc mong muốn của nghiệp vụ có thể là:

```text
tenantId = T AND (status = S OR priority = P)
```

Nhưng parser chia theo các phần OR, với những điều kiện AND bên trong từng phần. Method trên diễn đạt dạng:

```text
(tenantId = T AND status = S) OR priority = P
```

`PartTree.OrPart` mô tả cấu trúc các phần tách bởi OR và ghép các phần con bằng AND. [Spring Data Commons: PartTree.OrPart](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/parser/PartTree.OrPart.html).

Ví dụ dữ liệu:

| Đơn | Tenant | Status | Priority |
|---|---|---|---:|
| A | 10 | PENDING | 1 |
| B | 20 | CLOSED | 9 |

Khi gọi với tenant 10, PENDING và priority 9, biểu thức không được nhóm đúng có thể đưa cả B vào kết quả. Điều kiện tenant không còn bao quanh mọi nhánh.

Không chèn chữ `OpenBracket` hoặc một mô tả tự đặt vào tên rồi mặc định parser hiểu dấu ngoặc. Nếu cần nhóm logic rõ ràng, chuyển sang cách có biểu thức tường minh thường dễ review hơn việc lặp lại các điều kiện để biến đổi đại số trong tên method.

Đây là thời điểm nên chuyển dù tên method chưa quá dài.

## 5. Chuyển sang @Query khi hình dạng truy vấn cố định

Nếu use case luôn cần cùng một tập điều kiện, JPQL nhiều dòng có thể diễn đạt trực tiếp:

```java
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
            select o
            from PurchaseOrder o
            where o.tenantId = :tenantId
              and (o.status = :status or o.priority = :priority)
            order by o.createdAt desc, o.id desc
            """)
    List<PurchaseOrder> findAttentionCandidates(
            @Param("tenantId") Long tenantId,
            @Param("status") OrderStatus status,
            @Param("priority") int priority);
}
```

Tên `findAttentionCandidates` mô tả ý định; query diễn đạt điều kiện. `@Query` làm method không còn phải dựa vào việc giải mã toàn bộ tên như một derived query. Named parameters còn giúp giảm rủi ro ghép nhầm vị trí đối số. [Spring Data JPA: Using Query and Named Parameters](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.at-query).

Tên ngắn không được quá mơ hồ. `findData`, `getEverything` hoặc `search2` không giúp hiểu use case. Nên chọn tên gắn với ý định hoặc tập kết quả có ý nghĩa trong dự án.

Nếu số kết quả có thể lớn, chọn thêm `Page`, `Slice` hoặc giới hạn phù hợp. Ví dụ List ở trên chỉ minh họa nhóm logic, không khuyến nghị trả toàn bộ dữ liệu không giới hạn cho mọi màn hình.

## 6. Chuyển sang Specification khi predicate thay đổi theo input

Một màn hình tìm kiếm có nhiều filter tùy chọn thường cần xây predicate theo tập input thực sự được cung cấp, thay vì khai báo một method cho từng tổ hợp.

Với sáu filter có/không có, số tổ hợp về mặt lý thuyết có thể lên tới 64. Không phải ứng dụng nào cũng cần đủ tổ hợp, nhưng việc liên tục bổ sung các method chỉ khác một đoạn `And...` là tín hiệu nên chuyển cách xây truy vấn.

Spring Data JPA cung cấp `Specification` cùng `JpaSpecificationExecutor` để xây và kết hợp các predicate trên Criteria API. [Spring Data JPA 3.5: Specifications](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/specifications.html).

### Repository và filter minh họa

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                JpaSpecificationExecutor<PurchaseOrder> {
}
```

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderFilter(
        OrderStatus status,
        Instant fromInclusive,
        Instant untilExclusive,
        BigDecimal minimumTotal) {
}
```

Trong hợp đồng minh họa này, các field null nghĩa là không thêm filter tương ứng. Phạm vi tenant không nằm trong nhóm tùy chọn; nó được cung cấp riêng từ ngữ cảnh đã xác thực hoặc kiểm tra quyền phù hợp.

### Predicate có thể ghép

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import jakarta.persistence.criteria.Predicate;
import org.springframework.data.jpa.domain.Specification;

public final class OrderSpecifications {

    private OrderSpecifications() {
    }

    public static Specification<PurchaseOrder> inTenant(Long tenantId) {
        Objects.requireNonNull(tenantId, "tenantId is required");
        return (root, query, cb) ->
                cb.equal(root.get("tenantId"), tenantId);
    }

    public static Specification<PurchaseOrder> matches(OrderFilter filter) {
        Objects.requireNonNull(filter, "filter is required");
        if (filter.fromInclusive() != null
                && filter.untilExclusive() != null
                && !filter.fromInclusive().isBefore(filter.untilExclusive())) {
            throw new IllegalArgumentException("Invalid time interval");
        }

        return (root, query, cb) -> {
            List<Predicate> predicates = new ArrayList<>();

            if (filter.status() != null) {
                predicates.add(cb.equal(root.get("status"), filter.status()));
            }
            if (filter.fromInclusive() != null) {
                predicates.add(cb.greaterThanOrEqualTo(
                        root.<Instant>get("createdAt"),
                        filter.fromInclusive()));
            }
            if (filter.untilExclusive() != null) {
                predicates.add(cb.lessThan(
                        root.<Instant>get("createdAt"),
                        filter.untilExclusive()));
            }
            if (filter.minimumTotal() != null) {
                predicates.add(cb.ge(
                        root.get("totalAmount"),
                        filter.minimumTotal()));
            }

            return cb.and(predicates.toArray(new Predicate[0]));
        };
    }
}
```

Đoạn mã giả định property đúng kiểu như bảng mô hình ở đầu bài. Nếu dùng static metamodel được sinh tương thích, có thể thay các property string để tăng hỗ trợ refactor ở mức kiểu.

Gọi với phân trang và sort ổn định:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.desc("createdAt"), Sort.Order.desc("id")));

Page<PurchaseOrder> result = repository.findAll(
        OrderSpecifications.inTenant(authenticatedTenantId)
                .and(OrderSpecifications.matches(filter)),
        pageable);
```

Cần các import `Page`, `Pageable`, `PageRequest`, `Sort` từ Spring Data. `authenticatedTenantId` minh họa phạm vi đã được ứng dụng xác định, không phải một field tùy chọn cho phép bỏ trống ở HTTP input.

Việc tách tenant scope không tự khiến mọi caller trong toàn ứng dụng an toàn. Các entry point vẫn phải bảo đảm không bỏ qua predicate bắt buộc và dùng đúng giá trị được cấp quyền.

## 7. Null và bộ lọc tùy chọn không có cùng nghĩa mặc định

Một derived query kiểm tra equality với tham số null, nếu null được hợp đồng gọi cho phép, có thể được chuyển thành `IS NULL`. Nó không tự có nghĩa “bỏ điều kiện này”. [Spring Data JPA: Supported Query Keywords](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.query-creation).

Vì vậy, chuyển từ:

```java
findByStatus(status)
```

sang một Specification bỏ predicate khi status null có thể đổi tập kết quả:

```text
Cũ: tìm những đơn có status IS NULL
Mới: không lọc status
```

Đó là thay đổi hành vi, không chỉ refactor hình thức.

Một bản thiết kế filter cần ghi rõ:

| Input | Những cách hiểu có thể khác nhau |
|---|---|
| null | Bỏ filter, tìm IS NULL hoặc từ chối request. |
| Chuỗi rỗng | Tìm rỗng, bỏ filter hoặc lỗi validation. |
| Collection rỗng | Không có kết quả, không lọc hoặc input không hợp lệ. |
| Khoảng thiếu một đầu | Tìm nửa khoảng hoặc từ chối theo nghiệp vụ. |
| Ngày giờ không có timezone rõ | Cần chuẩn hóa theo hợp đồng dữ liệu. |

Không để provider hoặc một câu `if` mới vô tình lựa chọn thay cho nghiệp vụ. Khi đổi phương pháp truy vấn, phải giữ hoặc chủ động thay hợp đồng với bằng chứng kiểm tra tương ứng.

## 8. Khi không nên biến @Query thành một chuỗi điều kiện tùy chọn khổng lồ

Một query có thể dùng mẫu:

```text
(:status is null or o.status = :status)
```

cho một điều kiện tùy chọn. Với nhiều field, chuỗi query có thể lại trở thành một biểu thức dài, khó review, có join không còn cần thiết và nhiều nhánh OR.

Đây không mặc định là cách sai. Nếu số điều kiện ít, ổn định và database có kế hoạch phù hợp, nó có thể đủ rõ. Nhưng cần xem:

- Có dễ đọc nhóm logic không?
- Mỗi null có cùng quy ước không?
- Query plan của những tổ hợp input quan trọng có phù hợp không?
- Có nhiều join vẫn xuất hiện khi filter tương ứng không được dùng không?
- Count query có mang cùng semantics không?

Không giả định Specification luôn nhanh hơn chuỗi JPQL có optional predicate. Mục tiêu đầu tiên là diễn đạt đúng; hiệu năng cần xem SQL và execution plan trên dữ liệu đại diện.

Nếu Specification cũng đã thành một method Criteria hàng trăm dòng, tiếp tục tách những predicate có ý nghĩa hoặc chuyển sang fragment/query builder phù hợp. Chỉ đổi ngôn ngữ biểu diễn không tự làm thiết kế đơn giản hơn.

## 9. Những lựa chọn khác và thời điểm dùng

| Cách truy vấn | Nhu cầu phù hợp | Điều cần cân nhắc |
|---|---|---|
| Derived query | Điều kiện ngắn, ổn định, property path rõ. | Hạn chế cách biểu đạt và độ dài. |
| JPQL qua @Query | Query cố định cần nhóm logic hoặc join/aggregate rõ. | Giữ query string, tham số và entity model đồng bộ. |
| Specification / Criteria API | Predicate động, cần ghép theo filter. | Kiểm soát join, distinct, count và độ phức tạp Criteria. |
| Querydsl | Muốn biểu thức query có hỗ trợ kiểu theo metamodel sinh. | Dependency, annotation processor và phiên bản tích hợp. |
| Custom repository fragment | Cần luồng truy vấn hoặc cơ chế thực thi riêng. | Trách nhiệm mapping, transaction và tài nguyên. |
| Native SQL | Cần tính năng hoặc tối ưu gắn với database. | Dialect, result mapping, count và migration. |
| Query by Example | Tìm kiếm đơn giản phù hợp mô hình example/matcher. | Không thay thế mọi nhu cầu OR, range hoặc query phức tạp. |

Tài liệu Spring Data JPA cho phép chuyển tới custom implementation khi các kỹ thuật khai báo không đủ, với khả năng làm việc trực tiếp cùng EntityManager hoặc công cụ truy vấn khác. [Spring Data JPA: Other Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html#jpa.query-methods.at-query.other).

Không chọn native SQL chỉ vì một method name dài. Nếu vấn đề chỉ là diễn đạt dấu ngoặc cho ba predicate, JPQL thường đã đủ. Native query cần một lý do liên quan hình dạng dữ liệu, tính năng database hoặc quyền kiểm soát thực thi.

## 10. Projection và hình dạng kết quả có thể là lý do chuyển

Một màn hình danh sách chỉ cần ID, ngày tạo và tổng tiền. Nếu tải cả entity rồi truy cập nhiều quan hệ để dựng response, việc rút ngắn tên query chưa xử lý đúng bài toán đọc.

Có thể cần một query trả projection hoặc DTO, cùng những cột và aggregate thực sự cần. Spring Data JPA hỗ trợ các mô hình projection, nhưng mapping và query rewriting có quy tắc riêng. [Spring Data JPA 3.5: Projections](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html).

Các yêu cầu như sau thường nên được diễn đạt bằng query rõ ràng hoặc cơ chế chuyên biệt:

- Tổng doanh thu theo tháng và trạng thái.
- Chọn những đơn có số dòng vượt ngưỡng.
- Lấy bản ghi mới nhất cho mỗi nhóm.
- Trả một báo cáo nhiều aggregate.
- Dùng subquery hoặc tính năng SQL đặc thù.

Không ép mọi dạng báo cáo vào tên method chỉ vì repository interface cho phép khai báo thêm method. Trước hết xác định kết quả cần là entity managed, DTO hay scalar.

## 11. Sort, pagination và count cũng là một phần hợp đồng

Một tên dài có thể chứa đoạn `OrderByCreatedAtDescIdDesc`. Khi sort là lựa chọn của caller, có thể chuyển phần đó sang `Sort` hoặc `Pageable` phù hợp thay vì tạo nhiều method chỉ khác đuôi thứ tự.

Tuy nhiên:

- Những thứ tự bắt buộc theo nghiệp vụ phải được giữ có chủ đích.
- Khi phân trang, nên có tie-breaker ổn định nếu field đầu có thể trùng.
- Không cho input ngoài tự chọn mọi property nhạy cảm hoặc đường join tốn kém.
- Không đổi Page thành List rồi cắt trang trong bộ nhớ chỉ để làm chữ ký ngắn.

Một `Page` có thể cần thêm thao tác đếm tổng. Với query join hoặc native phức tạp, count query phải phản ánh cùng tập kết quả. Một query lấy dữ liệu đúng nhưng totalElements sai vẫn là lỗi hợp đồng phân trang.

Không thêm fetch join collection vào mọi query mới để “tối ưu” mà chưa xem cardinality và pagination. Nhân hàng do join, distinct và count cần được xử lý cùng thiết kế truy vấn.

## 12. Chuyển cách viết không tự làm query nhanh hơn

Một derived query ngắn và một JPQL viết tay có thể dẫn tới SQL tương đương. Chi phí proxy hoặc việc tên method dài không phải lý do mặc định khiến database chậm.

Những yếu tố thường đáng đo hơn:

- Điều kiện có tận dụng index phù hợp không?
- Có dùng hàm lên cột hoặc wildcard đầu chuỗi không?
- Join có làm nhân số hàng không?
- Có tải graph lớn hơn nhu cầu không?
- Count query và phân trang có phù hợp kích thước dữ liệu không?
- Có N+1 khi service xử lý kết quả không?

Chuyển sang query tường minh giúp nhìn và kiểm soát biểu thức, nhưng không thay thế việc đánh giá SQL và execution plan. Ngược lại, giữ derived query không có nghĩa từ bỏ tối ưu nếu query còn rõ và SQL đáp ứng nhu cầu.

Không chọn cách viết bằng một thứ hạng chung như “native luôn nhanh nhất” hoặc “Specification luôn chậm”. Phải so sánh truy vấn thực trên dữ liệu và điều kiện triển khai liên quan.

## 13. Quy trình refactor không làm đổi ngữ nghĩa ngoài ý định

### Bước 1: viết lại hợp đồng bằng biểu thức rõ ràng

Trước khi đổi code, ghi ra:

```text
Phạm vi bắt buộc
AND (nhóm lựa chọn)
AND khoảng thời gian [from, until)
AND những filter được bật
ORDER BY ...
```

Mô tả cả null, collection rỗng, cách so chuỗi và kiểu kết quả. Nếu mọi người đang hiểu method hiện tại khác nhau, giải quyết sự khác nhau đó trước khi chuyển hình thức.

### Bước 2: chọn công cụ theo hình dạng query

Query cố định, chủ yếu cần rõ logic: xem JPQL. Filter động, cần ghép nhiều predicate: xem Specification hoặc một builder phù hợp. Điều khiển thực thi và mapping riêng: xem fragment. Không đổi sang một cơ chế rộng hơn mức bài toán cần.

### Bước 3: chuyển một use case có ranh giới

Giữ tên nghiệp vụ rõ và một điểm gọi được xác định. Nếu cần giai đoạn song song để so sánh, kiểm soát dữ liệu và chi phí; không giữ hai bộ query gần giống nhau vô thời hạn mà không biết đâu là nguồn chuẩn.

### Bước 4: kiểm tra dữ liệu ở các ranh giới

Đặc biệt chú ý:

- AND/OR và điều kiện phạm vi bắt buộc.
- Đầu khoảng được bao gồm hay loại trừ.
- Nullable association và loại join.
- Null, chuỗi rỗng và collection rỗng.
- Sort khi có nhiều bản ghi cùng field đầu.
- Số phần tử, count và projection.

### Bước 5: xem SQL và tác động vận hành

Xem query thực, số lần truy vấn và kế hoạch khi cần. Xác nhận transaction, fetch và result mapping vẫn phù hợp. Chỉ đổi assertion để test xanh nếu hợp đồng mới đã được chủ động chấp nhận, không dùng nó để che một thay đổi vô tình.

## 14. Những thay đổi ngữ nghĩa dễ bị bỏ sót

| Khi refactor | Rủi ro |
|---|---|
| Đổi `Between` sang `>=` và `<` | Between thường bao gồm cả hai đầu, còn khoảng mới loại trừ đầu trên. |
| Đổi null equality thành bỏ predicate | Tập bản ghi có thể mở rộng đáng kể. |
| Đổi traversal sang join tường minh | Inner/left join có thể thay đổi việc giữ bản ghi không có association. |
| Đổi `Containing` sang LIKE viết tay | Quy tắc escape `%`, `_` và wildcard có thể khác. |
| Đổi `IgnoreCase` sang xử lý chuỗi ở Java | Collation, locale hoặc biểu thức database có thể không tương đương. |
| Bỏ `Distinct` hoặc thêm nó tùy tiện | Số hàng, entity trùng, projection và count có thể khác. |
| Bỏ sort cố định | Kết quả phân trang có thể không ổn định hoặc đổi thứ tự. |
| Gộp mọi method vào một `search` | Điều kiện nghiệp vụ bắt buộc có thể trở thành tùy chọn. |

Spring Data có xử lý sanitize đối số cho một số derived predicate dạng chứa/bắt đầu/kết thúc chuỗi. Vì vậy, một JPQL LIKE viết tay cần được đánh giá với input có ký tự wildcard, không chỉ các từ thông thường. [Spring Data JPA: Query Lookup and LIKE Handling](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html).

Nếu thay đổi là chủ đích, hãy mô tả đó là thay đổi hành vi. Nếu chỉ refactor, phải giữ những quy tắc này tương đương trong giới hạn use case đã cam kết.

## 15. Dữ liệu kiểm tra nên làm lộ lỗi logic

Một bộ dữ liệu toàn bản ghi cùng tenant, cùng trạng thái và ngày ở giữa khoảng sẽ không phát hiện nhiều lỗi.

Nên có những nhóm đối chứng:

| Nhóm dữ liệu | Lỗi có thể phát hiện |
|---|---|
| Bản ghi tenant khác nhưng khớp nhánh OR | Thiếu phạm vi ở một nhánh. |
| Ngày đúng bằng from và until | Sai bao gồm/loại trừ biên. |
| Hai bản ghi cùng createdAt, khác ID | Sort thiếu tie-breaker. |
| Bản ghi không có customer | Thay đổi do loại join. |
| Chuỗi chứa `%` hoặc `_` | LIKE wildcard/escape bị đổi. |
| Status null và không null | Hợp đồng null khác khi chuyển cách query. |
| Collection filter rỗng | Chính sách empty không được xác định. |
| Nhiều hàng con cho cùng cha | Join nhân hàng, distinct và count. |

Những test này cần thực thi cơ chế query thật với persistence test phù hợp. Mock repository chỉ trả một danh sách đã chuẩn bị không kiểm tra được parser, JPQL, Criteria hay SQL mà bạn vừa đổi.

Không cần viết test khóa nguyên văn từng ký tự SQL nếu hợp đồng không yêu cầu. Kiểm tra tập kết quả và các ranh giới ngữ nghĩa trước, sau đó dùng quan sát SQL/plan cho mục tiêu hiệu năng riêng.

## 16. Một cây quyết định ngắn

```text
Điều kiện ít, ổn định và tên rõ?
    |
    +-- Có -> giữ derived query
    |
    +-- Không
          |
          +-- Query cố định cần rõ nhóm logic/join?
          |       -> JPQL @Query
          |
          +-- Filter thay đổi theo input?
          |       -> Specification hoặc builder phù hợp
          |
          +-- Kết quả báo cáo hoặc projection riêng?
          |       -> Query tường minh theo hình dạng kết quả
          |
          +-- Cần tính năng database/luồng thực thi đặc biệt?
                  -> Fragment và công cụ truy vấn phù hợp
```

Các nhánh có thể kết hợp trong một dự án. Không cần chọn duy nhất một cách cho tất cả repository. Điều cần thống nhất là tiêu chí, nơi đặt điều kiện bắt buộc và cách kiểm tra hợp đồng.

## 17. Tự kiểm tra cách hiểu

**Method vượt một số ký tự có mặc định là sai không?**

Không. Độ dài là tín hiệu bảo trì; phải xem khả năng đọc, nhóm logic, tính ổn định và nhu cầu thay đổi.

**Tên ngắn có luôn rõ hơn không?**

Không. Một tên ngắn có nhóm AND/OR sai hoặc thiếu phạm vi bắt buộc vẫn nguy hiểm. Tên nghiệp vụ ngắn chỉ tốt khi biểu thức bên trong được diễn đạt rõ.

**Một màn hình có nhiều filter tùy chọn có nên tiếp tục tạo method cho từng tổ hợp không?**

Khi số tổ hợp và chi phí bảo trì tăng, nên xem cơ chế ghép predicate. Không cần đợi mọi tổ hợp đều đã có method mới chuyển.

**Chuyển sang @Query có tự làm query nhanh hơn không?**

Không. Hiệu năng phụ thuộc SQL, plan, dữ liệu, fetch và cách dùng kết quả; hình thức khai báo không tạo bảo đảm tốc độ.

**Nếu null trong query cũ nghĩa IS NULL, chuyển sang bỏ filter có phải refactor thuần túy không?**

Không. Nó có thể thay đổi tập kết quả và cần được quyết định, kiểm tra như một thay đổi hành vi.

**Vì sao cần dữ liệu tenant khác khi kiểm tra biểu thức OR?**

Để phát hiện điều kiện phạm vi không bao quanh mọi nhánh. Dữ liệu chỉ một tenant có thể làm lỗi này không xuất hiện.

**Có nên dùng một method search thật ngắn cho mọi nghiệp vụ không?**

Không mặc định. Một API quá tổng quát có thể làm điều kiện bắt buộc thành tùy chọn và che ý định của từng use case.

Tên derived method nên giúp người đọc hiểu truy vấn với ít công giải mã. Khi điều kiện và hợp đồng đã cần một biểu thức rõ ràng hơn, chuyển cách truy vấn là một bước thiết kế tầng persistence: chọn công cụ vừa đủ, giữ các ranh giới ngữ nghĩa và xác nhận kết quả trên dữ liệu có khả năng làm lộ lỗi.