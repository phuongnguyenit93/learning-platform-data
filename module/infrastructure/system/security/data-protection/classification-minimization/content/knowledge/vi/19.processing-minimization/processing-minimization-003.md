# Query projection

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **query projection** là gì, phân biệt **projection theo cột/trường** với **selection theo hàng/bản ghi**, filtering, masking và aggregation.
- Áp dụng nguyên tắc **chỉ truy vấn các trường cần cho mục đích xử lý** thay vì dùng `SELECT *` hoặc tải cả entity rồi loại bớt tại giao diện.
- Thiết kế **field–purpose contract** cho từng API, use case, worker, báo cáo và người nhận; kết hợp nhãn phân loại, quan hệ nghiệp vụ, tenant và quyền hành động.
- Sử dụng các mẫu projection trong **SQL, Spring Data JPA/ORM, MongoDB, GraphQL, search/analytics** và nhận biết trường hợp framework vẫn tải dữ liệu ngoài dự kiến.
- Phân biệt **projection pushdown** với **predicate pushdown**, hiểu cả lợi ích hiệu năng lẫn giới hạn bảo mật khi một cột không xuất hiện trong kết quả nhưng vẫn được dùng trong `WHERE`, `JOIN`, `ORDER BY` hoặc hàm tính toán.
- Ngăn **rò rỉ gián tiếp** qua kết quả tổng hợp, nhóm quá nhỏ, count, facet, thời gian trả lời, error message và các truy vấn lặp có khả năng suy luận.
- Kiểm tra projection ở **database boundary**, API response, event/export, ETL, cache và AI/RAG; bảo vệ log, bản sao, dữ liệu test, retention và xóa của các dẫn xuất.
- Viết kiểm thử hợp đồng, phân quyền và kế hoạch migration từ query trả dữ liệu rộng sang projection tối thiểu có thể kiểm chứng.

Bài thuộc chương **Minimization xử lý** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu của mô-đun là kiểm kê, phân loại, gắn nhãn nhạy cảm, giới hạn mục đích sử dụng và phạm vi chia sẻ, thực hành masking, hạn chế thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu thử nghiệm trong toàn bộ vòng đời. **Query projection** là một kỹ thuật thiết kế trực tiếp trong giai đoạn xử lý: **chỉ đưa vào và ra khỏi mỗi bước những trường thực sự cần**.

## 1. Query projection là gì?

Trong mô hình quan hệ, **projection (phép chiếu)** chọn những **thuộc tính/cột** của quan hệ để tạo tập kết quả. Trong SQL, phép chiếu thường được diễn đạt bằng danh sách biểu thức sau `SELECT`. Tuy nhiên, SQL có ngữ nghĩa **bag/multiset** mặc định, còn phép chiếu trong đại số quan hệ tập hợp truyền thống loại trùng; vì vậy không nên đồng nhất hoàn toàn chúng nếu đang phân tích số hàng hoặc `DISTINCT`.

Ví dụ bảng `support_cases` có các cột:

```text
case_id, tenant_id, assigned_agent_id, status, updated_at,
customer_email, customer_address, identity_document_ref,
identity_ocr_text, internal_notes, attachment_metadata
```

Giao diện danh sách ticket chỉ cần `case_id`, `status` và `updated_at`. Projection giúp truy vấn đúng ba trường đó:

```sql
SELECT case_id, status, updated_at
FROM support_cases
WHERE tenant_id = :authorized_tenant_id;
```

Trái lại, câu lệnh dưới đây trả cả dữ liệu không phục vụ màn hình:

```sql
SELECT *
FROM support_cases
WHERE tenant_id = :authorized_tenant_id;
```

Dù frontend chỉ hiển thị ba giá trị, những cột như `identity_ocr_text` có thể đã được **database trả qua kết nối, deserialize vào object, lưu ở cache, xuất hiện trong debug log hoặc được ghi vào APM span**. Không thể gọi đó là minimization chỉ vì JSON response cuối cùng có ít thuộc tính hơn.

### Projection không phải row filtering

Phân biệt rõ hai chiều:

- **Projection / vertical minimization:** chọn **cột hoặc biểu thức** cần thiết.
- **Selection / row filtering / horizontal minimization:** chọn **hàng/tài sản** được phép xử lý, ví dụ đúng tenant và ticket được phân công.

Ví dụ query chỉ có ba cột nhưng không lọc tenant vẫn có thể làm lộ trạng thái các hồ sơ của người khác. Ngược lại, query lọc đúng một ticket nhưng `SELECT *` vẫn tải các trường không cần.

```text
Dữ liệu nguồn: N hàng x M cột

Row filter          -> chỉ hàng đúng tenant/tài nguyên/purpose
Column projection   -> chỉ trường cần cho hành động/người nhận
Output controls     -> masking, giới hạn export và retention theo policy

Cả ba điều kiện đều cần được kiểm tra.
```

## 2. Tại sao projection là data minimization trong giai đoạn xử lý?

Ngay cả khi thu thập dữ liệu đã có căn cứ, **không phải mọi dịch vụ hoặc người nhận đều cần xử lý toàn bộ trường đã lưu**.

Lợi ích của projection:

1. **Giảm dữ liệu đi qua ranh giới xử lý:** DB → service → API → client, DB → ETL → warehouse, source → model provider.
2. **Giảm bề mặt tiết lộ:** ít field nhạy cảm nằm trong DTO, buffer, serializer, trace hoặc đối tượng bị ghi log nhầm.
3. **Giảm khả năng tái sử dụng sai mục đích:** job chỉ nhận trường đã được duyệt nên khó lạm dụng các field còn lại.
4. **Giảm chi phí vận chuyển và bộ nhớ:** nhiều database/driver có thể tránh trả các cột lớn hoặc LOB không cần.
5. **Giúp hợp đồng API rõ ràng hơn:** một thay đổi schema nguồn không tự động bổ sung trường vào response.
6. **Hỗ trợ quyền theo field:** màn hình `read_masked` không cần truy vấn bản scan hoặc secret gốc.
7. **Đơn giản hóa retention của dữ liệu dẫn xuất:** dataset output chỉ chứa trường phục vụ purpose, tránh tạo thêm bản sao ngoài nhu cầu.

**Giới hạn cần nhớ:** projection có thể giảm các giá trị được trả khỏi query, nhưng **không tự đảm bảo database không đọc page, index, cột ở điều kiện lọc, hoặc không ghi thông tin vào log/plan**. Mức giảm I/O phụ thuộc engine, indexing, storage layout và query plan. Projection cũng **không thay thế authorization, encryption, retention hoặc hợp đồng xử lý dữ liệu**.

## 3. Từ purpose đến field: không bắt đầu bằng SELECT *

Trước khi viết query, nên xác định **đầu ra tối thiểu** cho từng hoạt động.

Một công ty vận hành bán hàng và hỗ trợ có các luồng:

| Activity | Người nhận | Trường có thể cần | Không mặc định cần |
| --- | --- | --- | --- |
| Danh sách ticket của nhân viên | Agent được phân công | `case_id`, `status`, `updated_at` | Ảnh giấy tờ, OCR text, full address |
| Chi tiết trạng thái xác minh | Agent đúng ticket | `case_id`, `verification_status` | Raw identity document và bằng chứng ảnh |
| Bước xác minh đặc biệt | Reviewer được ủy quyền | Trường/tài liệu được duyệt để đối chiếu | Toàn bộ hồ sơ của mọi khách hàng |
| Thông báo đơn hàng | Notification worker | `order_ref`, `status`, kênh liên hệ cần thiết | Lịch sử hỗ trợ hoặc token |
| Báo cáo hoạt động hỗ trợ | BI đã được phê duyệt | Số lượng/trung bình tổng hợp theo kỳ | Email, số định danh, bản ghi từng khách hàng |
| Theo dõi hiệu năng | SRE/observability | Correlation ID, mã lỗi, độ trễ | Payload, mật khẩu, access token |
| RAG trả lời trạng thái case | Công cụ được gọi dưới quyền user | Đoạn/field đúng nguồn, đúng scope | Toàn bộ tài liệu không liên quan |
| Export cho đối tác | Processor/recipient được duyệt | Mã giao dịch và trạng thái cần dùng | Entity raw, các field ngoài hợp đồng |

**“Có thể cần” không phải phê duyệt tự động**. Business owner xác nhận nhu cầu; data owner đánh giá nhãn/lineage; privacy/security xác minh điều kiện xử lý và điểm xuất khi phù hợp.

### Mẫu field–purpose contract

```text
Activity: ACT-RESOLVE-CASE
Subject: assigned_support_agent
Resource: one assigned case in authorized tenant
Action: read_case_status
Purpose: answer_status_question
Fields: case_id, status, updated_at
Excluded: identity_ocr_text, identity_document_ref, payment_details
Destination: approved support UI
Retention of response/cache: policy-bound, avoid raw payload logging
```

Nếu một workflow chuyển từ xem trạng thái sang rà soát định danh, hãy **thiết kế một hoạt động và projection khác**, thay vì tăng quyền mọi query trạng thái cho toàn bộ thông tin.

## 4. Những kiểu projection cần phân biệt

| Kiểu | Ý nghĩa | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Column/field projection** | Chỉ trả một số cột | `SELECT id, status` | Cần ràng buộc row filter và policy |
| **Expression projection** | Trả giá trị biến đổi | `CASE WHEN ... THEN ... END` | Biểu thức vẫn có thể đọc cột nhạy cảm |
| **Masked projection** | Trả phần giá trị được che | Số liên hệ chỉ còn phần cuối | Cần bảo vệ query gốc và kiểm thử masking |
| **Aggregated projection** | Trả SUM/COUNT/AVG theo nhóm | Số ticket theo tuần | Nhóm nhỏ, filter lặp có thể suy luận cá nhân |
| **Join projection** | Trả cột từ nhiều nguồn | `SELECT o.id, s.status` | JOIN có thể mở rộng quan hệ, tăng rủi ro và số dòng |
| **Nested/document projection** | Lấy một số field trong JSON/document | `status`, `customer.contact_masked` | Nested object có thể lộ field phụ nếu chọn quá rộng |
| **Derived projection** | Tạo output từ trường nguồn | `verification_status` | Đầu ra cần nhãn, owner, purpose và lineage riêng |
| **API/GraphQL selection** | Client yêu cầu các trường hiển thị | `{ caseId status }` | Client selection không phải quyền; server vẫn phải enforce |

Một projection có thể **giảm số trường nhưng vẫn chứa thông tin nhạy cảm**. Ví dụ chỉ trả `identity_number` là một cột, nhưng là cột rủi ro cao. Cần phân loại theo nội dung và ngữ cảnh, không tính “càng ít cột thì càng công khai”.

## 5. Kiến trúc tối thiểu hóa từ query tới người nhận

```mermaid
flowchart TD
  REQ["Yêu cầu từ user / job / recipient"] --> ACT["Xác định activity và purpose phía server"]
  ACT --> SCOPE["Phân giải subject, tenant, relationship, action"]
  SCOPE --> POLICY{"Policy cho resource và field?"}
  META["Data inventory, label, owner, lineage"] --> POLICY
  POLICY -- "DENY / REVIEW" --> STOP["Không truy vấn/trả dữ liệu ngoài quyền"]
  POLICY -- "ALLOW với projection" --> QUERY["Query cột cần + row filter đã kiểm chứng"]
  QUERY --> DB["Database / data source"]
  DB --> DTO["DTO/view tối thiểu, không raw entity"]
  DTO --> REDACT["Mask/redact/aggregate nếu cần"]
  REDACT --> EGRESS{"Kiểm tra đích và export action?"}
  EGRESS -- "Không" --> STOP
  EGRESS -- "Có" --> OUT["Đúng output cho người nhận"]
  OUT --> AUDIT["Audit metadata, không raw payload"]
  OUT --> LIFE["TTL/cache/retention/xóa theo policy"]
```

Sơ đồ là **kiến trúc logic**: ở nhiều hệ thống, policy được enforce tại database/view hoặc nhiều PEP chứ không chỉ trong một controller. Điều quan trọng là không có đường gọi thẳng table, object, export hoặc search index vượt kiểm tra.

**Không cho client quyết định authorization bằng cách gửi `purpose=approved`, `tenant_id` hay `allowed_fields`.** Server xác minh mục đích theo workflow và lấy quyền từ nguồn đáng tin; client có thể yêu cầu tập field nhỏ hơn trong **phạm vi được phép**, nhưng không được mở rộng.

## 6. SQL: chọn cột cụ thể và lọc hàng đúng phạm vi

### 6.1. Query có dữ liệu dư

```sql
-- Anti-pattern: lấy cả record rồi hiển thị vài trường.
SELECT *
FROM support_cases
WHERE case_id = :case_id;
```

Lỗi có hai lớp: lấy **mọi field** và thiếu **tenant/relationship authorization**. Việc một ID khó đoán không thay thế kiểm tra quyền tài nguyên.

### 6.2. Query tối thiểu cho một nhân viên được phân công

Ví dụ một hệ thống có bảng `support_cases` và `case_assignments`:

```sql
-- Các tham số đều được server xác minh và bind an toàn.
SELECT
    c.case_id,
    c.status,
    c.updated_at
FROM support_cases AS c
WHERE c.case_id = :requested_case_id
  AND c.tenant_id = :authorized_tenant_id
  AND EXISTS (
      SELECT 1
      FROM case_assignments AS a
      WHERE a.case_id = c.case_id
        AND a.agent_id = :authenticated_actor_id
        AND a.assignment_state = 'ACTIVE'
  );
```

Query chỉ trả các trường cần cho màn hình; điều kiện `EXISTS` kiểm tra quan hệ mà không tạo thêm hàng do JOIN nhiều lần. Trong thực tế còn cần bảo đảm tenant của assignment, hiệu lực phân công, vai trò supervisor, action, classification và purpose theo mô hình dữ liệu thực.

**Param binding** cần dùng cho giá trị do request ảnh hưởng. Không ghép raw `case_id` vào chuỗi SQL. Tuy nhiên, bind parameter không giải quyết **thiếu điều kiện tenant/authorization**.

### 6.3. Projection cho màn hình chi tiết nhưng đã che dữ liệu

Trong một số trường hợp, backend cần truy cập giá trị gốc để tính masked result. Nếu chính sách cho phép, có thể dùng **view/function được phân quyền** trả output đã giảm dữ liệu; không cấp raw column cho người dùng cuối.

```sql
-- Ví dụ logic mask phụ thuộc định dạng và database.
-- Không coi SQL này là redaction/permission policy hoàn chỉnh.
SELECT
    c.case_id,
    c.status,
    CASE
        WHEN c.contact_last4 IS NOT NULL
        THEN CONCAT('***-***-', c.contact_last4)
        ELSE NULL
    END AS contact_masked
FROM support_case_views AS c
WHERE c.case_id = :requested_case_id
  AND c.tenant_id = :authorized_tenant_id;
```

Giả định `contact_last4` là thuộc tính đã được tạo/lưu hợp lệ cho masked view. Cách này có thể tránh đưa full contact vào query path. Nếu muốn mask từ raw contact tại database, engine vẫn phải đọc raw value trong ngữ cảnh được phân quyền, và **cần kiểm soát quyền query, function, log, cache và kiểu dữ liệu**.

### 6.4. Không dùng SELECT * trong JOIN

```sql
-- Anti-pattern: trả mọi cột của nhiều bảng, dễ trùng key và lộ dữ liệu.
SELECT *
FROM orders AS o
JOIN customers AS cu ON o.customer_id = cu.customer_id
WHERE o.order_id = :order_id;

-- Projection có chủ đích cho thông báo trạng thái:
SELECT
    o.order_id,
    o.status,
    o.updated_at
FROM orders AS o
WHERE o.order_id = :order_id
  AND o.tenant_id = :authorized_tenant_id;
```

Nếu job chỉ cần trạng thái đơn, thậm chí **không cần JOIN bảng customers**. Nếu thật sự cần JOIN một trường liên hệ, phải xác minh mục đích và chỉ lấy trường đó qua đường được kiểm soát.

## 7. Projection không ngăn mọi đường suy luận

**Cột không nằm trong SELECT vẫn có thể ảnh hưởng kết quả.** Đây là giới hạn quan trọng:

```sql
-- Chỉ trả ID, nhưng WHERE suy ra thông tin từ trường nhạy cảm.
SELECT customer_id
FROM customer_profiles
WHERE medical_flag = TRUE;
```

Kết quả có thể tiết lộ ai thuộc nhóm có `medical_flag` dù cột đó **không xuất hiện trực tiếp trong output**.

Tương tự:

- `WHERE salary > ...` cho phép suy luận khoảng lương bằng truy vấn lặp.
- `ORDER BY private_score` làm thứ tự kết quả tiết lộ thông tin về điểm.
- `GROUP BY sensitive_category` tạo nhóm gắn với đặc tính cần bảo vệ.
- `HAVING COUNT(*) = 1` có thể làm lộ nhóm gồm một người.
- `JOIN` với bảng nhạy cảm xác nhận sự tồn tại/mối liên hệ của một record.
- `COUNT(*)`, pagination totals, facet counts hoặc timing có thể là kênh suy luận.
- Error message “record exists but forbidden” đôi khi lộ trạng thái tồn tại của tài sản.

**Projection là kiểm soát dữ liệu trực tiếp được chọn; không phải biện pháp chống suy luận hoàn chỉnh.** Cần ràng buộc **được phép truy vấn trên những thuộc tính nào**, giới hạn filter/order/aggregation, quy tắc công bố nhóm, rate limit và đánh giá nguy cơ truy vấn chênh lệch theo use case.

### Sơ đồ về phép chiếu và đường suy luận

```mermaid
flowchart LR
  RAW["Nguồn có cột nhạy cảm"] --> SEL["WHERE/JOIN/ORDER/GROUP trên cột nguồn"]
  SEL --> PROJ["SELECT chỉ một vài field"]
  PROJ --> OUT["Kết quả ngắn"]
  SEL -. "Số hàng, thứ tự, nhóm, thời gian" .-> LEAK["Khả năng suy luận"]
  OUT --> REVIEW["Đánh giá quyền và nội dung"]
  LEAK --> REVIEW
```

Không có một ngưỡng kích thước nhóm chung bảo đảm ẩn danh cho mọi dữ liệu. Với báo cáo công bố, xem xét các truy vấn lặp, side information, dữ liệu ngoài và các kỹ thuật giảm rủi ro phù hợp với mô hình phân tích.

## 8. Projection pushdown và predicate pushdown

Đây là khái niệm hiệu năng thường xuất hiện trong database, dataframe, SQL engine và hệ thống phân tích phân tán.

- **Projection pushdown:** đưa việc chọn cột cần thiết xuống gần nguồn đọc, để tránh tải các cột không sử dụng lên các tầng xử lý nếu engine có khả năng hỗ trợ.
- **Predicate pushdown:** đưa bộ lọc hàng `WHERE` xuống nguồn, giảm số hàng phải chuyển.
- **Aggregation pushdown:** thực hiện tổng hợp ở nguồn khi khả thi, thay vì gửi raw rows lên service để đếm/tính.

Ví dụ:

```text
Không pushdown:
  DB -> tải nhiều field và nhiều hàng -> application filter/project
  -> API trả vài field

Có pushdown khi engine hỗ trợ:
  DB áp row filter + column projection
  -> application chỉ nhận dữ liệu cần
  -> API trả view tối thiểu
```

### Tránh ngộ nhận về khả năng pushdown

1. Viết `SELECT a, b` không bảo đảm mọi DB chỉ đọc hai cột ở tầng vật lý. Row store có thể đọc cả page; index hoặc columnar store có chiến lược khác.
2. Query optimizer có thể biến đổi kế hoạch, materialize dữ liệu hoặc dùng temporary storage. Cần đo và kiểm chứng **query plan/metrics** khi rủi ro hoặc hiệu năng quan trọng.
3. `WHERE` có thể truy cập cột nhạy cảm không được trả. Quyền với predicate cũng phải được xét.
4. Một ORM có thể **load full entity** trước khi application mapping sang DTO; đó không phải database-level projection.
5. Một connector ETL có thể truyền toàn bộ row dù downstream chỉ chọn vài field nếu không hỗ trợ pushdown hoặc cấu hình không đúng.
6. API response ít trường chưa chứng minh database query không trả field thừa.

Mục tiêu bảo mật không phụ thuộc hoàn toàn vào optimizer: cần **contract trường ở từng biên dữ liệu và kiểm soát quyền tại nguồn**.

## 9. Spring Data JPA/ORM: trả DTO thay vì Entity rộng

Trong ứng dụng Spring Boot, một anti-pattern là repository trả entity chứa nhiều trường nhạy cảm rồi controller chỉ lấy ba thuộc tính từ entity đó.

### Entity đầy đủ có thể mang dữ liệu ngoài mục đích

```java
// Minh họa: repository trả entity chứa nhiều dữ liệu,
// sau đó mapping tại controller có thể vẫn tải field dư.
SupportCase entity = repository.findById(caseId).orElseThrow();

return new CaseListItem(
    entity.getId(),
    entity.getStatus(),
    entity.getUpdatedAt()
);
```

Ngoài vấn đề thiếu tenant và relationship filter trong ví dụ, việc load entity có thể lấy nhiều cột hơn cần thiết. Lazy loading và các quan hệ EAGER/FETCH/JOIN làm hành vi thực tế phụ thuộc mapping và query.

### DTO projection bằng JPQL

```java
package com.example.support;

import java.time.Instant;
import java.util.UUID;

public record CaseListItem(
    UUID caseId,
    String status,
    Instant updatedAt
) {}
```

```java
package com.example.support;

import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface CaseReadRepository extends Repository<SupportCase, UUID> {

    @Query("""
        SELECT new com.example.support.CaseListItem(
            c.id,
            c.status,
            c.updatedAt
        )
        FROM SupportCase c
        WHERE c.id = :caseId
          AND c.tenantId = :tenantId
          AND EXISTS (
              SELECT 1 FROM CaseAssignment a
              WHERE a.supportCase = c
                AND a.agentId = :actorId
                AND a.assignmentState = 'ACTIVE'
          )
        """)
    Optional<CaseListItem> findAuthorizedCaseListItem(
        @Param("caseId") UUID caseId,
        @Param("tenantId") UUID tenantId,
        @Param("actorId") UUID actorId
    );
}
```

Đây là **mã minh họa theo các entity giả định**, chưa phải dự án biên dịch được nguyên trạng. Các giá trị `tenantId` và `actorId` phải đến từ xác thực/server-side context; còn policy có thể yêu cầu xét cả role, purpose, classification và action trước hoặc cùng lúc query.

**DTO constructor projection** giúp chỉ định những thuộc tính cần cho output. Cần bật quan sát SQL tại môi trường kiểm thử có dữ liệu giả để xác minh query do ORM sinh ra **thật sự chỉ lấy các cột dự kiến**.

### Interface-based projection

Spring Data JPA cũng hỗ trợ projection qua interface trong một số trường hợp. Tuy nhiên, **nested projections, open projections dùng SpEL, entity graph, eager relation hoặc custom mapper** có thể làm ORM tải object/quan hệ ngoài nhu cầu. Đừng khẳng định mọi interface projection đều giảm query giống constructor DTO; phải kiểm tra SQL thực tế và phiên bản thư viện đang sử dụng.

### Quy tắc triển khai với ORM

- Dùng **request-specific DTO** và repository method gắn với use case.
- Tránh trả entity JPA trực tiếp qua REST serializer.
- Kiểm soát column/row authorization ngay ở query hoặc data access layer đáng tin.
- Dùng pagination, tránh load cả tập dữ liệu rồi cắt trong memory.
- Chú ý `@EntityGraph`, lazy/eager, N+1, mapping không cần và `getReference`.
- Không để mapper gọi getter nhạy cảm chỉ để tạo một view ít trường.
- Phân biệt lệnh `findAll` cho admin thực sự với luồng thường.
- Kiểm tra generated SQL khi thay đổi mapping/schema, không chỉ kiểm thử JSON trả ra.
- Rà soát SQL logging/profiling để không lưu raw bind parameters có PII/secret.

## 10. GraphQL: client chọn field không phải authorization

GraphQL thường cho client định nghĩa selection set:

```graphql
query CaseStatus($caseId: ID!) {
  case(id: $caseId) {
    id
    status
    updatedAt
  }
}
```

Điều này có thể phù hợp với projection, nhưng **chưa chứng minh backend chỉ tải ba field**. Resolver có thể load full entity từ database rồi GraphQL serializer chỉ trả ba trường. Nếu schema cho phép client yêu cầu `identityOcrText`, việc một client thông thường không hỏi trường đó cũng **không phải bảo vệ**.

### Cần kiểm soát ít nhất ba tầng

1. **Field authorization:** trường nào được phép truy cập theo role, resource, purpose và action?
2. **Resource authorization:** case/tenant/relationship nào được phép truy vấn?
3. **Data access projection:** resolver chọn đúng cột/field tương ứng; tránh fetch cả entity hoặc nested relation không cần.

Một GraphQL resolver cần kiểm tra quyền trên **field nhạy cảm ngay cả khi field nằm trong nested object**, không chỉ kiểm tra query root. Field selection của client là **yêu cầu dữ liệu**, không phải policy.

### Những rủi ro riêng

- **Nested queries:** một truy vấn có thể đi sâu qua nhiều quan hệ và trích dữ liệu ngoài scope.
- **Aliases:** thay tên field trong query không thay quyền thực thi.
- **Introspection:** biết schema không tự cấp quyền dữ liệu, nhưng cần xem xét việc lộ metadata theo bối cảnh.
- **Batching/DataLoader:** tối ưu N+1 nhưng cache phải tách theo user/tenant/purpose nếu nội dung nhạy cảm.
- **Query complexity/depth:** selection không hạn chế có thể gây tải nặng hoặc phơi lộ lớn.
- **Error paths:** không đưa giá trị nhạy cảm vào exception/GraphQL error extensions.
- **Subscription:** truy cập hợp lệ lúc kết nối có thể không còn hợp lệ khi event tới; cần xét lại quyền theo resource.

Đừng dùng “chỉ trả field client yêu cầu” thay cho field allowlist hoặc policy. Query projection đúng cần kết hợp cả **lựa chọn tối thiểu** và **quyền được phép**.

## 11. MongoDB/document database và nested projection

Trong document store, cần tránh tải nguyên document chỉ để đọc một số trường. Ví dụ với MongoDB:

```javascript
// Ví dụ giả lập dùng cú pháp MongoDB driver/shell.
db.supportCases.find(
  {
    caseId: "CASE-EXAMPLE-104",
    tenantId: "TENANT-EXAMPLE-A"
  },
  {
    _id: 0,
    caseId: 1,
    status: 1,
    updatedAt: 1
  }
);
```

Ở đây `_id: 0` minh họa việc **bỏ field _id mặc định** khỏi result khi không cần. Các điều kiện truy vấn phải lấy tenant và resource scope từ server đáng tin; ví dụ chưa có kiểm tra phân công/role đầy đủ.

### Lưu ý với nested object

Nếu một field `customer` chứa `name`, `email`, `address` và `identityDocument`, việc chọn toàn bộ `customer` có thể trả nhiều dữ liệu không cần. Nên chọn subfield được phép và kiểm thử mapping nested array/object, schema thay đổi, null/missing fields và aggregate pipelines.

Với `aggregate`, các stage như `$match`, `$project`, `$group` có thể được dùng để lọc/tổng hợp. Nhưng database engine vẫn cần đọc những trường tham gia filter hoặc phép tính; chúng không vì thế trở thành public. Người dùng có quyền query qua pipeline cần được giới hạn những thao tác/filter nhạy cảm để tránh suy luận.

### Search engines và source filtering

Một số search engine cho phép source filtering để trả một tập trường từ index. Tuy nhiên:

- `_source includes/excludes` hoặc tùy chọn tương đương **không tự động là field-level security**.
- Index, inverted term dictionary, highlight, facet, aggregation và query filter vẫn có thể chứa/tiết lộ dấu hiệu từ field nhạy cảm.
- Một projection tại response search không nhất thiết loại field khỏi **index storage hoặc replica**.
- Search snippet, title, hit count có thể tiết lộ dữ liệu ngoài quyền.
- Nếu nguồn bị xóa/nâng nhãn, cần reindex/invalidate và xử lý cache/replica theo policy.

## 12. Query projection trong ETL, BI và data warehouse

Một pipeline phân tích thường đọc nhiều dòng và tạo bản dẫn xuất. Projection nên thực hiện càng gần nguồn dữ liệu càng tốt **trong giới hạn công nghệ và nghiệp vụ**.

```mermaid
flowchart LR
  OLTP["Operational DB: nhiều field"] --> CT["Source filter: tenant, purpose, column allowlist"]
  CT --> STAGE["Staging tối thiểu"]
  STAGE --> AGG["Aggregate / join đã được duyệt"]
  AGG --> MART["Data mart theo audience"]
  MART --> BI["Dashboard / export"]
  STAGE -. "Không raw debug payload" .-> OBS["Metadata metrics/audit"]
  OLTP -. "Backup riêng theo policy" .-> BACKUP["Backup / restore"]
  MART --> LIFE["Retention, owner, lineage, sharing"]
```

### Không chọn mọi cột “để tiện báo cáo về sau”

Ví dụ BI cần tổng số ticket theo tuần:

```sql
-- Một ví dụ tổng hợp đã giảm trường đầu ra.
SELECT
    DATE_TRUNC('week', created_at) AS ticket_week,
    COUNT(*) AS ticket_count
FROM support_cases
WHERE tenant_id = :authorized_tenant_id
  AND created_at >= :window_start
  AND created_at < :window_end
GROUP BY DATE_TRUNC('week', created_at);
```

Cú pháp `DATE_TRUNC` phụ thuộc database; ví dụ chỉ minh họa. Output không có email hoặc OCR text. Tuy nhiên **`tenant_id`, `created_at` và sự tồn tại record vẫn được xử lý để tính toán**; `COUNT(*)` có thể lộ dữ liệu nhóm nhỏ khi filter cho phép. Phải đánh giá chính sách báo cáo, tập đối tượng, khả năng kết hợp truy vấn và quyền xem kết quả.

### Khác biệt giữa dataset raw và data mart

- **Raw landing zone:** có thể tiếp nhận nhiều trường theo ingest được duyệt; không mặc định mở quyền cho BI.
- **Curated dataset:** áp schema, label, lineage, field selection và chất lượng dữ liệu.
- **Data mart:** chỉ chứa trường và aggregate cần cho audience/mục đích cụ thể.
- **Export/report:** một bản dẫn xuất mới có người nhận, retention và yêu cầu xem xét riêng.

Nếu nhu cầu phân tích chỉ cần tổng hợp, tổ chức nên cân nhắc tránh gửi raw customer rows sang data mart. Không phải mọi aggregate đều ẩn danh; nguy cơ nhóm nhỏ và truy vấn chênh lệch vẫn cần review.

### Partition, columnar và execution plan

Các hệ thống lưu trữ columnar có thể giảm đọc các cột không cần khi query cho phép; partition pruning và predicate pushdown giúp giảm lượng dữ liệu quét theo điều kiện. Kết quả hiệu năng phụ thuộc định dạng file, thống kê, engine, clustering và index.

Trong bài toán bảo mật, đừng lấy “bytes scanned giảm 90%” làm bằng chứng mọi trường nhạy cảm đã được bảo vệ. Phải kiểm tra **quyền nguồn, query plan/field list, nơi staging, dữ liệu đích và điểm xuất**.

## 13. Projection với JSON, nested fields và computed values

Dữ liệu không phải lúc nào cũng nằm thành cột đơn giản. Một cột JSON có thể lưu cả hồ sơ.

```json
{
  "caseId": "CASE-EXAMPLE-104",
  "customer": {
    "contactEmail": "example@example.test",
    "identityDocument": "DO-NOT-SEND-RAW-DOCUMENT",
    "address": "EXAMPLE-ONLY"
  },
  "status": "OPEN"
}
```

Nếu query chỉ chọn cột `payload` chứa toàn JSON, dù `SELECT payload` chỉ trả **một cột**, nó vẫn mang nhiều field nhạy cảm. Nên truy xuất cụ thể nested property hoặc thiết kế schema hợp lý với mục đích.

### Projection cần phân tích theo dữ liệu thực tế

- **Cột chứa JSON blob:** một field kỹ thuật có thể tương đương hàng chục thuộc tính nghiệp vụ.
- **Cột encrypted blob:** có thể chứa nhiều thông tin; giải mã ở app rồi chọn ít field vẫn đưa raw vào memory/app.
- **Computed field:** giá trị tính từ dữ liệu nhạy cảm có thể tiết lộ hoặc suy luận thuộc tính.
- **Joined identifier:** hai mã giả kết hợp có thể tăng khả năng tái định danh.
- **User-defined functions:** có thể đọc dữ liệu ngoài những cột được trả.
- **Map/array:** chọn parent object có thể bao gồm nhiều nested fields không cần.
- **Full text:** trích một snippet từ tài liệu vẫn phải kiểm tra nguồn, quyền và rủi ro snippet.

**Đếm số cột trên SQL không đủ để kiểm chứng data minimization.** Cần inventory theo **field nghiệp vụ và nội dung**, kể cả dữ liệu bên trong JSON/file/array.

## 14. Field-level authorization và query projection

Projection trả ít trường không tự động khiến các trường đó **được phép**. Một chính sách đúng thường cần kết hợp:

```text
ALLOW projection only if:
  subject is authenticated and active
  AND resource/tenant/relationship are authorized
  AND processing activity & purpose are approved
  AND action (read_masked/read_original/export/aggregate) is permitted
  AND every projected field is within the server-side allowlist
  AND label/compartment/review conditions are satisfied
  AND destination/recipient is approved when data leaves the boundary
```

### So sánh policy hai vai trò

| Trường | Support agent đúng ticket | Identity reviewer được ủy quyền |
| --- | --- | --- |
| `case_id` | Có thể xem | Có thể xem |
| `status` | Có thể xem | Có thể xem |
| `contact_masked` | Có thể xem khi cần | Có thể xem khi cần |
| `contact_original` | Không mặc định | Chỉ khi purpose/điều kiện cho phép |
| `identity_document_ref` | Không mặc định | Có thể cần trong workflow xác minh |
| `identity_ocr_text` | Không mặc định | Chỉ phần cần đối chiếu nếu được duyệt |
| `payment_secret` | Không | Không chỉ vì được phép xem giấy tờ |
| `bulk_export` | Hành động tách riêng | Hành động tách riêng |

**Không dùng rank classification một mình** để cho phép query. Một nhân viên có clearance `RESTRICTED` vẫn không được xem record của tenant khác hoặc ticket không được phân công.

### Authorization cho cột WHERE và phép tính

Một người không được xem `identity_number` cũng không mặc nhiên được phép lọc dữ liệu bằng `identity_number` để xác định người đó có trong hệ thống hay không. Policy cần phân biệt:

- `may_return_field`: được xem giá trị?
- `may_filter_by_field`: được dùng làm điều kiện tìm kiếm?
- `may_group_by_field`: được tạo nhóm?
- `may_order_by_field`: được sắp xếp theo thuộc tính?
- `may_aggregate_field`: được thống kê?
- `may_export_field`: được gửi ra ngoài?

Một hệ thống query builder cho người dùng tự do chọn WHERE/GROUP mà chỉ khóa SELECT vẫn có thể để lộ thông tin.

## 15. Dynamic projection: client không được tự mở field

Một API đôi khi hỗ trợ `fields=caseId,status`. Tính năng này giúp client yêu cầu ít trường, nhưng có thể thành lỗ hổng nếu backend lấy bất kỳ tên cột nào do client gửi.

### Anti-pattern

```text
GET /cases/CASE-104?fields=caseId,status,identityOcrText
```

Nếu server chuyển thẳng `fields` thành danh sách SELECT hoặc serializer mapping, attacker có thể yêu cầu field vốn không xuất hiện trên UI. Khi tên cột được ghép trực tiếp vào SQL còn phát sinh rủi ro injection; bind parameter thường không dùng để thay tên identifier.

### Thiết kế đúng: server-side field allowlist

```javascript
// Pseudocode minh họa, không kết nối database thật.
const views = {
  case_status: ["case_id", "status", "updated_at"],
  case_masked_contact: ["case_id", "status", "contact_masked"]
};

function allowedProjection(viewName, subject, resource, purpose) {
  if (!policyAllowsView(subject, resource, viewName, purpose)) {
    throw new Error("ACCESS_DENIED");
  }
  return views[viewName]; // Mapping tĩnh do server kiểm soát.
}

// Query builder phải dùng mapping đã duyệt, parameterize giá trị,
// không nối raw tên field từ request vào SQL.
```

Trong triển khai thật, cần xét **action, tenant, relationship, classification, consent/điều kiện xử lý khi áp dụng và recipient**. Client có thể yêu cầu một tập con của view đã được duyệt, nhưng **không thể thêm trường** ngoài contract server. Kết quả không nên thay đổi âm thầm theo tên field lạ mà thiếu test/telemetry để phát hiện client lỗi.

### Khi cần truy vấn adhoc có quyền cao

Với data scientist/analyst được phép xây query động, không nhất thiết cấm mọi truy vấn tùy chỉnh. Nên sử dụng dataset/view đã được duyệt, hạn chế field và phạm vi, truy cập có thời hạn, logging metadata, review export và chính sách truy vấn nhóm nhỏ. **Được truy vấn động không đồng nghĩa được xem mọi cột production**.

## 16. Masking, redaction, tokenization và projection

| Kiểm soát | Làm gì? | Khác biệt cần nhớ |
| --- | --- | --- |
| **Projection** | Không đưa các field không cần vào output/query path | Không biến field được chọn thành ít nhạy cảm |
| **Row filtering** | Giới hạn những bản ghi được đọc/trả | Không giảm số field của mỗi bản ghi |
| **Masking** | Che một phần giá trị khi xem | Nếu query tải raw về app, raw vẫn đã được xử lý |
| **Redaction** | Loại nội dung khỏi bản chia sẻ | Cần kiểm tra text layer, metadata, object nhúng và version |
| **Tokenization** | Thay giá trị bằng token có mapping | Vault/mapping vẫn cần giới hạn quyền và retention |
| **Pseudonymization** | Thay định danh, vẫn có thể liên kết | Không tự thành anonymous |
| **Aggregation** | Tổng hợp thay từng bản ghi | Nhóm nhỏ/filter lặp vẫn có nguy cơ suy luận |
| **Encryption** | Bảo vệ dữ liệu khi lưu/truyền ở điều kiện phù hợp | Khi giải mã hoặc query hợp lệ, quyền và purpose vẫn phải kiểm tra |

Một API nên ưu tiên **projection field tối thiểu trước khi serializing**, sau đó masking/redaction theo quyền. Nếu chỉ cần một trạng thái từ dịch vụ xác minh, query trạng thái đó sẽ ít mở rộng xử lý hơn so với tải nguyên file giấy tờ rồi che tại frontend.

### Nhãn cho bản projection dẫn xuất

Một projection có thể được lưu thành **view, materialized view, cache, report hoặc export**. Khi đó nó là tài sản dữ liệu có:

- `derived_asset_id` và danh sách nguồn.
- Danh sách field và phép biến đổi.
- Purpose và owner.
- Nhãn được đánh giá dựa trên **thông tin còn lại và khả năng suy luận**.
- Tenant/compartment/ACL và người nhận.
- Retention và điều kiện cập nhật/xóa theo nguồn.
- Những bản sao ở cache, log, backup, BI hoặc processor.

Không tự gắn `PUBLIC` vì output ít cột hơn nguồn. Một cột là số định danh vẫn cần bảo vệ; một aggregate được phê duyệt có thể được xem xét nhãn riêng nếu nguy cơ đã được kiểm chứng.

## 17. Query projection trong OCR, AI và RAG

Một pipeline AI dễ vô tình đưa **toàn bộ record** hoặc tài liệu vào prompt trong khi câu hỏi chỉ cần vài trường.

### Ví dụ câu hỏi trạng thái hỗ trợ

Người dùng được xác thực hỏi: “Yêu cầu xác minh của tôi đã hoàn tất chưa?” Hệ thống có thể dùng:

```text
Input đã được kiểm tra quyền: case_id
Query projection: case_id, verification_status, last_updated
Output: trạng thái và thời điểm cập nhật (nếu cần)
Không cần: ảnh giấy tờ, OCR text, raw document, payment details
```

Nếu câu trả lời có thể lấy trực tiếp từ nguồn có thẩm quyền, **không cần đưa toàn bộ tài liệu vào RAG/model**. Đây cũng là data minimization: tránh một điểm xuất tới provider khi không cần thiết.

### RAG có truy vấn theo quyền và chọn chunk tối thiểu

```mermaid
flowchart TD
  USER["User + workflow"] --> AUTH["Authn, tenant, relationship, purpose"]
  SOURCE["Document + label + ACL + source version"] --> INDEX["Index / chunk / metadata"]
  AUTH --> RETRIEVE["Query chỉ scope được phép"]
  INDEX --> RETRIEVE
  RETRIEVE --> CHECK{"Xác minh quyền từng chunk/source"}
  CHECK -- "Thiếu quyền / metadata" --> DENY["Không gửi vào prompt"]
  CHECK -- "Hợp lệ" --> PROJECT["Chọn đoạn/field cần, không full document"]
  PROJECT --> MODEL["Model/provider được duyệt"]
  MODEL --> OUTPUT["Review output/citation/egress"]
  OUTPUT --> CACHE["Cache theo tenant/subject/policy/version"]
  SOURCE --> INVALIDATE["Thu hồi quyền / sửa / xóa"]
  INVALIDATE --> INDEX
  INVALIDATE --> CACHE
```

Các điểm cần nhớ:

1. **Retrieval filter trước prompt**, không lấy mọi chunk rồi yêu cầu model “không tiết lộ”.
2. Search snippet/title/citation cũng có thể tiết lộ nội dung; phải kiểm tra như output.
3. Projection của vector store có thể trả ít metadata, nhưng **embedding/index vẫn là dẫn xuất có nguy cơ**, không tự anonymous.
4. Prompt builder không được serialize nguyên `Customer`, `SupportCase` hoặc tool response rộng quyền.
5. Tool call phải kiểm tra quyền như API độc lập; model không có thẩm quyền thay user.
6. Cache theo truy vấn không đủ nếu bỏ qua subject/tenant/source ACL.
7. Log prompt và output cần hạn chế nội dung; đừng biến dữ liệu tạm thành log lưu dài.
8. Training/evaluation có purpose riêng; quyền trả lời một ticket không tự cho phép dùng dữ liệu cho training.
9. Khi nguồn đổi nhãn/xóa, cần xử lý chunk, embedding, summary và cache theo lineage.

### Projection trong pipeline ingest

Nếu tài liệu PDF có nhiều trang nhưng mô hình chỉ cần trích một số thuộc tính được duyệt, có thể chọn trang/vùng/field trước khi gọi OCR hoặc model. Tuy nhiên, phương pháp này phải **đảm bảo độ đúng nhiệm vụ**, không cắt mất dữ liệu cần thiết để xác minh. Nếu parser phải đọc toàn bộ file để xác định vị trí field, vẫn cần bảo vệ file đầu vào và dữ liệu trung gian như nguồn.

## 18. API, event, export và processor: nhiều lớp projection

Có thể query DB đúng ba cột rồi **lại nối thêm field nhạy cảm** ở service trước khi gửi. Vì vậy, một hợp đồng tối thiểu phải áp dụng cho **đầu ra cuối và từng điểm xuất**.

### Response DTO

```json
{
  "caseId": "CASE-EXAMPLE-104",
  "status": "RESOLVED",
  "updatedAt": "2026-11-30T09:30:00+07:00"
}
```

Không trả toàn bộ entity dưới một key `details` hoặc `metadata` nếu bên trong còn raw PII.

### Event schema được duyệt

```yaml
event_contract:
  event_type: case-status-changed
  version: 2
  activity_id: ACT-NOTIFY-CASE-STATUS
  fields:
    - case_id
    - status
    - occurred_at
  excluded_fields:
    - identity_document_image
    - identity_ocr_text
    - customer_full_profile
  allowed_consumers:
    - approved-notification-service
  log_raw_payload: false
```

Một event tối thiểu phải được kiểm chứng ở **producer serializer, broker schema, retry payload, DLQ và consumer**. File YAML minh họa không tự đảm bảo các nơi đó đã ngừng gửi field.

### CSV/PDF export

Một endpoint download có thể cần quyền khác so với màn hình đọc. Ngoài query projection, cần:

- Xác định audience, người nhận, mục đích và hành động `export`.
- Dùng server-side field allowlist; không cho client tự chọn raw field ngoài quyền.
- Kiểm tra output sau JOIN, computed field và aggregation.
- Với PDF redaction, kiểm tra text layer, metadata và embedded object.
- Gắn output ID/version, expiry hoặc retention theo chính sách.
- Xử lý signed URL, cache và bản sao tại nơi nhận trong giới hạn kiểm soát.

### Processor và đối tác

Một processor có thể được duyệt để nhận `status` nhưng không tự được nhận thông tin định danh. API projection cần kết hợp **destination policy**, hợp đồng bên nhận, khu vực xử lý, subprocessors và retention. TLS hoặc mã hóa khi truyền không cho phép gửi thêm field ngoài purpose.

## 19. Log, trace và query telemetry không được phá minimization

Một câu SQL trả rất ít cột vẫn có thể gây lộ nếu **ORM hoặc logging framework ghi raw bind values, SQL result, request body hoặc mapper exception**.

Những nơi cần kiểm tra:

- SQL debug log, Hibernate bind parameter tracing, ORM object `toString`.
- APM span có query text, parameters hoặc sample rows.
- Exception stack trace in result hoặc tên file có PII.
- BI query history và audit log chứa filter nhạy cảm.
- Data pipeline debug dump hoặc snapshot khi transformation lỗi.
- Cache key chứa giá trị định danh hoặc secret.
- Search logs, LLM prompt/response tracing và monitoring SaaS.

### Audit tối thiểu cho query

```yaml
query_audit_event:
  event_id: QUERY-EXAMPLE-001
  actor_ref: ACTOR-EXAMPLE-007
  activity_ref: ACT-RESOLVE-CASE
  asset_ref: SUPPORT-CASES
  projection_contract_ref: CASE-STATUS-V3
  projection_fields: [case_id, status, updated_at]
  action: read_case_status
  decision: ALLOW
  policy_version: AUTHZ-V4
  row_scope_ref: VERIFIED-ASSIGNMENT
  destination_ref: APPROVED-SUPPORT-UI
  result_count_bucket: "1"
  raw_result_values_logged: false
  raw_bind_parameters_logged: false
  retention_policy_ref: ACCESS-AUDIT-RETENTION
```

Bản ghi là **metadata giả lập**. `actor_ref`, `asset_ref` và result counts vẫn có thể liên quan cá nhân hoặc tiết lộ hoạt động, nên audit cần phân loại, phân quyền và retention riêng. Không in raw email, identity number, token hoặc toàn bộ query parameters chỉ để giải thích “query có projection”.

### Query plan có thể là nguồn thông tin

`EXPLAIN` hoặc query plan giúp kiểm tra cột/index và hiệu năng, nhưng trên một số hệ thống output có thể chứa tên bảng, predicate, tham số hoặc thông tin nội bộ nhạy cảm. Kiểm thử dùng dữ liệu giả/sanitized và hạn chế quyền/đường xuất của plan. Không cần công bố plan production cho bên không có nhu cầu.

## 20. Cache, data lineage, retention và xóa bản dẫn xuất

Mục tiêu projection là giảm dữ liệu được xử lý, không chỉ giảm kích thước response. Khi query result được **cache hoặc lưu lại**, cần đánh giá vòng đời riêng.

| Tài sản | Điểm cần kiểm soát |
| --- | --- |
| **In-memory DTO** | Không serialize vào log/dump ngoài mục đích; giải phóng theo runtime |
| **Distributed cache** | Scope user/tenant/action/purpose, TTL và invalidation |
| **Materialized view** | Source/column lineage, refresh policy, quyền và nhãn |
| **Search index** | Field lưu/index, ACL, reindex khi nguồn đổi |
| **BI data mart** | Mục đích/owner, nhóm nhỏ, retention và export |
| **CSV/PDF report** | Output version, người nhận, hạn sử dụng và bản sao |
| **Event/DLQ** | Schema allowlist, payload retry, TTL và bên nhận |
| **AI summary/embedding** | Nội dung nguồn, khả năng suy luận, quyền RAG và xóa theo lineage |
| **Log/audit** | Metadata tối thiểu, quyền truy cập và retention riêng |
| **Backup/restore** | Bản sao có thể chứa field gốc dù projection đã ngừng trả |

### Nếu field bị nâng nhãn hoặc xóa ở nguồn

Ví dụ `support_cases.identity_ocr_text` bị ngừng sử dụng và phải xử lý theo chính sách. Những thay đổi liên quan:

1. Query mới không còn chọn trường đó.
2. ORM/response mapper không còn lấy raw field do mapping rộng.
3. Event, export và report không còn truyền giá trị.
4. Cache, search index, OCR-derived summaries và bản snapshot phải được đánh giá.
5. Dữ liệu lịch sử, log, backup, processor copies được xử lý theo retention và nghĩa vụ riêng.
6. Nếu bản dữ liệu đang phục vụ mục đích khác hợp lệ, phải ghi rõ reason và phạm vi thay vì xóa mù.
7. Sau restore, không tái mở quyền hoặc tái xuất dữ liệu đã bị hạn chế/xóa theo quyết định hiện hành.

**Projection không tự xóa cột trong source database.** Nếu muốn **storage minimization**, cần thêm quy trình retirement/xóa và đánh giá nghĩa vụ. Nếu chỉ ngừng dùng field, các giá trị cũ vẫn cần phân loại và hạn chế quyền.

## 21. Đo hiệu quả và tính đúng

Cần đo cả **giảm dữ liệu thực tế** và **không gây lỗi nghiệp vụ/bỏ sót quyền**.

| Metric | Mục tiêu |
| --- | --- |
| Tỷ lệ query có explicit projection được duyệt | Giảm `SELECT *` trong luồng xử lý nhạy cảm |
| Số field nguồn được load so với field thực sự cần | Nhận diện ORM overfetch |
| Số byte result/transfer theo endpoint/job | Kiểm tra giảm dữ liệu truyền |
| Số lần field nhạy cảm xuất hiện ngoài view được duyệt | Phát hiện drift và egress sai |
| Tỷ lệ endpoint có row/tenant/resource authz test | Đảm bảo projection không thay thế horizontal filtering |
| Tỷ lệ field có purpose, label, owner | Độ phủ inventory |
| Tỷ lệ data mart/derived asset có lineage và retention | Kiểm soát output lưu lại |
| Số query adhoc dùng filter/group nhạy cảm ngoài quyền | Phát hiện inference surface |
| Tỷ lệ logging không có raw result/bind PII | Giảm bản sao trong observability |
| Độ trễ và I/O của query trước/sau thay đổi | Kiểm tra performance trade-off |
| Số lần cache/RAG trả dữ liệu từ nguồn đã thu hồi quyền | Đánh giá invalidation |
| Số regression vì consumer thiếu field | Giữ khả năng vận hành hợp lệ |

Không đánh giá thành công chỉ dựa số cột hoặc dung lượng giảm. Một query chỉ lấy `identity_number` có thể nhỏ hơn nhưng rủi ro hơn query tổng hợp 20 chỉ số phi định danh. Phải xem **mục đích, nội dung, người nhận và ràng buộc quyền**.

## 22. Kiểm thử Query projection

### Ma trận test

| Tình huống | Kỳ vọng |
| --- | --- |
| Query status đúng ticket, đúng tenant, đúng agent | Chỉ trả `case_id`, `status`, `updated_at` |
| Client gọi cùng endpoint nhưng khác tenant | `DENY` hoặc không trả record theo API contract |
| Nhân viên cùng role nhưng không được phân công | Không có kết quả ngoài quyền |
| SQL dùng `SELECT *` và DTO chỉ xuất ba field | Test SQL/query-plan contract phát hiện overfetch |
| Mapper truy cập `identity_ocr_text` ngoài view | Test phát hiện query/field read không được duyệt |
| JPA interface projection làm phát sinh fetch entity/association | Integration test generated SQL phát hiện cột/quan hệ dư |
| Client thêm `fields=identityOcrText` | Không mở quyền; reject/deny theo policy |
| JSON column chứa nested document | Projection trả subfield cần, không trả blob chứa raw PII |
| GraphQL query nested field ngoài quyền | Field resolver từ chối; không load raw cho người gọi |
| GraphQL client chỉ hỏi status nhưng resolver load full entity | Test data-access contract phát hiện dù response gọn |
| `WHERE` trên trường nhạy cảm với user không có quyền filter | `DENY` theo filter policy |
| Query COUNT với nhóm một người | Review/công bố theo policy, không tự xem là anonymous |
| Export đúng role nhưng chưa có `export` entitlement | `DENY` dù quyền `read` hợp lệ |
| BI job tự JOIN customer identity ngoài mục đích | `DENY/REVIEW` và không gửi raw hàng |
| Search chỉ trả snippet nhưng source ngoài ACL | Chặn trước khi trả snippet/title/count nhạy cảm |
| RAG prompt builder serialize full `Customer` | Test prompt bằng dữ liệu giả phát hiện và giảm field |
| Cache result không phân tách tenant/user | Không có chia sẻ chéo; kiểm tra key và authz |
| Log ORM ghi raw bind/email/token | Sanitizer/test logging phát hiện và chặn |
| Query trả chỉ status, nhưng event tiếp theo có full customer | Event contract test phát hiện |
| Nguồn nâng nhãn, derived materialized view chưa cập nhật | Chặn hoặc hạn chế quyền, cảnh báo propagation |
| Hết retention của derived report | Xử lý report/cache theo policy, không giữ vô hạn |
| Backup restore schema/result cũ | Áp lại projection policy, authz và quyết định xóa |
| Parser/metadata classification không đọc được | `DENY/REVIEW`, không tự cho phép full entity |
| Người được phép xem masked gọi direct object download | `DENY` tại storage gateway |

### Integration test cần kiểm tra gì?

- **SQL thực thi**: field list, bảng JOIN, predicate, số query do ORM sinh ra.
- **Response contract**: JSON/XML/CSV chỉ có field cho phép, kể cả lỗi và pagination metadata.
- **Authorization**: test cross-tenant, cross-record, field/action/scope; giả lập client gửi role/purpose sai.
- **Data minimization**: query không kéo raw field vào memory của service khi không cần.
- **Runtime drift**: thay mapping, thêm field vào entity hoặc GraphQL schema không tự mở dữ liệu.
- **Egress**: kiểm tra event, webhook, log, BI, AI prompt, export và processor.
- **Lifecycle**: khi nguồn đổi/xóa, cache và bản dẫn xuất được cập nhật theo policy.

### Mẫu assertion với dữ liệu giả

```text
GIVEN agent A được phân công CASE-001 thuộc tenant X
WHEN A đọc status view của CASE-001
THEN result fields == {case_id, status, updated_at}
 AND no identity_document_ref or identity_ocr_text is loaded
 AND query is scoped to tenant X and current assignment

GIVEN agent A cố yêu cầu identity_ocr_text qua dynamic fields
WHEN server resolves field projection
THEN field is not added to SELECT/response
 AND policy returns DENY for unsupported action/field

GIVEN GraphQL resolver returns only {id, status}
WHEN integration test observes database calls
THEN generated SQL must not fetch the full confidential entity

GIVEN source document is revoked
WHEN RAG retrieves chunks
THEN revoked chunks are not passed to the model
 AND cached responses do not bypass current authorization
```

Tùy ORM và database, kiểm tra “không được load” có thể cần instrumentation tại repository/driver hoặc truy vấn integration với dữ liệu test; **không suy từ JSON nhỏ** rằng nguồn chưa đọc cột nhạy cảm.

## 23. Rollout từ query rộng sang projection tối thiểu

Một quy trình migration có thể thực hiện theo các pha:

1. **Inventory:** tìm endpoint/job/query dùng `SELECT *`, entity rộng, JSON blob hoặc export raw; gắn data owner và processing activity.
2. **Phân tích nhu cầu:** field nào thật sự được dùng trong output và business logic; có consumer ít được quan sát, batch cuối kỳ hoặc processor nào không?
3. **Phân loại và review:** nhãn, tenant, purpose, nghĩa vụ và rủi ro về mặt dữ liệu dẫn xuất/nhóm nhỏ.
4. **Định nghĩa contract:** tạo DTO/view/field allowlist theo từng action và audience.
5. **Thiết kế row filter và access control:** không chuyển sang query cột hẹp mà quên tenant/record/purpose.
6. **Triển khai có phiên bản:** thêm repository query/endpoint/report version, migrate consumer, không gãy client hợp lệ.
7. **Kiểm thử generated SQL và output:** integration với dữ liệu giả có trường nhạy cảm canary nhưng không dùng credential thật.
8. **Quan sát:** so sánh field list, bytes transfer, query performance, log và điều kiện query khác.
9. **Ngừng đường rộng:** loại `findAll`/raw entity response, cấm export không cần, thu hồi quyền service/job quá rộng.
10. **Xử lý dữ liệu lịch sử:** cache, event, report, search index, backup và processor theo policy.
11. **Bằng chứng và phê duyệt:** owner, người nhận, purpose, phiên bản query/projection, kết quả test và exception.
12. **Giám sát drift:** thêm field/schema mới, serializer mới, GraphQL resolver mới hoặc job BI mới không được mở dữ liệu ngoài scope.

Không cần xóa mọi câu `SELECT *` trong toàn tổ chức bằng một thao tác mù quáng. Ưu tiên luồng xử lý dữ liệu nhạy cảm và output có bên nhận rộng; với công việc quản trị/cứu hộ cần đọc dữ liệu rộng, đặt **purpose, quyền, phê duyệt, thời hạn và audit** thích hợp thay vì bỏ qua review.

## 24. Mẫu metadata quản trị projection

Mẫu YAML dưới đây chỉ minh họa **contract được dự kiến và cần review**; không phải cấu hình chuẩn của một engine cụ thể.

```yaml
projection_contract_id: CASE-STATUS-QUERY-V3
status: REVIEW_REQUIRED
owner_role: support-data-owner
processing_activity_id: ACT-RESOLVE-CASE
purpose_ref: CASE-STATUS-LOOKUP

source:
  asset_id: SUPPORT-CASES
  source_schema_version: 5
  classification_ref: SUPPORT-CLASSIFICATION-V2

access:
  subject_role_family: [assigned_support_agent]
  tenant_scope: match_authenticated_subject
  relationship: active_case_assignment
  action: read_case_status
  destination: approved_support_ui

query:
  fields:
    - case_id
    - status
    - updated_at
  prohibited_output_fields:
    - identity_document_ref
    - identity_ocr_text
    - raw_payment_details
  mandatory_predicates:
    - authorized_tenant
    - requested_case_id
    - active_assignment
  user_supplied_column_identifiers: forbidden
  raw_result_logging: forbidden
  raw_bind_logging: forbidden

derived_output:
  asset_type: transient_api_view
  cache_policy_ref: CASE-STATUS-CACHE-POLICY
  retention_policy_ref: CASE-STATUS-OUTPUT-RETENTION
  audit_policy_ref: ACCESS-AUDIT-RETENTION

review:
  reviewer_role: data-governance
  evidence_ref: null
  sql_contract_test_ref: null
  egress_contract_test_ref: null
```

`status: REVIEW_REQUIRED` và `evidence_ref: null` thể hiện **chưa có phê duyệt cuối cùng**. Chỉ khi policy được thực thi và test thực tế, hệ thống mới có bằng chứng đáp ứng contract. Không nên thay trực tiếp nhãn tài sản nguồn chỉ vì bản query output có ít field.

## 25. Những lỗi thiết kế thường gặp

1. **`SELECT *` rồi lọc tại frontend:** database/service vẫn xử lý và có thể log raw field.
2. **Dùng projection thay row-level authorization:** chỉ trả ít cột nhưng trả dữ liệu của tenant khác.
3. **Tin client-supplied fields/purpose:** client mở field nhạy cảm bằng query param hoặc GraphQL selection.
4. **Query DTO nhưng ORM load full entity:** không kiểm tra SQL generated và eager relationships.
5. **Coi field không trong SELECT là không bị xử lý:** `WHERE`/`JOIN`/`ORDER BY` vẫn có thể đọc/suy luận.
6. **Không kiểm soát predicate trên dữ liệu nhạy cảm:** dùng count/filter lặp để suy ra giá trị cá nhân.
7. **Chọn cả JSON blob khi chỉ cần một subfield:** một cột kỹ thuật vẫn có nhiều dữ liệu nhạy cảm.
8. **Cho phép nested GraphQL query không có field authz:** resolver mở quan hệ/hồ sơ ngoài quyền.
9. **Không kiểm soát export/CSV:** quyền xem view bị sử dụng để tải raw data.
10. **Over-fetch ở data loader:** load cả bảng/tenant vào RAM rồi cắt theo ticket.
11. **Tin projection chắc chắn giảm I/O vật lý:** phụ thuộc database, index và query plan.
12. **Cache không theo scope:** output của user/tenant A bị phục vụ cho B.
13. **Báo cáo COUNT được coi ẩn danh:** nhóm nhỏ và truy vấn chênh lệch có thể tiết lộ người.
14. **Không gắn lineage cho materialized view/report:** không biết sửa/xóa nguồn ảnh hưởng gì.
15. **Gắn output PUBLIC vì còn ít cột:** một cột có thể là secret hoặc định danh trực tiếp.
16. **Log raw SQL parameter/result để debug:** observability tạo thêm bản sao nhạy cảm.
17. **Chỉ kiểm tra API response:** event, webhook, BI, search, RAG vẫn gửi raw entity.
18. **Dùng một DTO/entity cho mọi purpose:** signup, support, export và analytics cần trường khác nhau.
19. **Không kiểm thử mapping sau nâng cấp framework:** ORM/resolver/serializer có thể thay đổi cách fetch.
20. **Bỏ qua quyền processor/subprocessor:** query tối thiểu ở DB nhưng payload gửi nhà cung cấp lại mở rộng.
21. **Projection thiếu field integrity cần thiết:** cắt nhầm khóa/phiên bản khiến dữ liệu bị ghép hoặc quyết định sai.
22. **Không quản lý version và compatibility:** client/consumer cũ lỗi do mất field mà không có migration.
23. **Dữ liệu test từ production:** query test và SQL log chứa PII/secret thật.
24. **Nhầm ngừng query với xóa dữ liệu:** field vẫn tồn tại trong source, backup, cache, export và vendor.
25. **Thiếu review khi yêu cầu query rộng:** các truy vấn quản trị đặc biệt có thể cần JIT/approval, không phải quyền thường trực.

## 26. Bài thực hành tổng hợp: tối thiểu hóa query cho nền tảng hỗ trợ

Một công ty có hệ thống xử lý ticket bán hàng và xác minh tài khoản. Bảng `support_cases` gồm:

```text
case_id, tenant_id, assigned_agent_id, status, created_at, updated_at,
customer_email, customer_phone, shipping_address,
identity_document_ref, identity_ocr_text, payment_token_ref,
verification_status, internal_notes
```

Hệ thống hiện có những đường truy cập:

- **A — Ticket list:** nhân viên hỗ trợ nhận `SELECT * FROM support_cases` rồi frontend chỉ hiển thị `case_id`, `status`, `updated_at`.
- **B — Status API:** client gửi `tenant_id` và `fields` tùy ý, backend ghép tên field vào SQL.
- **C — Identity review:** reviewer có quyền đặc biệt cần đối chiếu một số trường của một hồ sơ trong thời gian ngắn.
- **D — BI report:** dashboard chỉ cần số ticket theo tuần nhưng ETL copy mọi cột vào staging.
- **E — GraphQL:** client hỏi `status` nhưng resolver load full entity có OCR và contact.
- **F — RAG:** index tạo chunk từ ticket và OCR text, thiếu metadata assignment cho một số chunk.
- **G — Export/monitoring:** API export trả entity raw; ORM debug log có bind values, trong đó có email và token reference.
- **H — Backup/test:** database snapshot production và dataset test giữ các field thừa; có một processor OCR bên ngoài.

### Yêu cầu

1. Thiết kế **field–purpose matrix** cho ticket list, status, identity review, BI và RAG.
2. Viết hai SQL query: **status view có row/tenant authorization** và **BI aggregate** chỉ dùng các trường cần; mô tả vì sao chúng chưa đủ thay thế những kiểm tra policy khác.
3. Đề xuất DTO projection với Spring Data JPA và cách xác minh ORM không fetch `identity_ocr_text`.
4. Thiết kế chính sách `fields` ở API và kiểm soát GraphQL resolver, kể cả nested fields.
5. Giải thích vì sao `SELECT case_id WHERE identity_ocr_text LIKE ...` vẫn có thể tiết lộ thông tin dù không trả OCR text.
6. Thiết kế xử lý RAG chunk thiếu ACL, kiểm tra quyền trước prompt và cache đúng scope.
7. Đưa ra ba test dương, sáu test âm và hai test dữ liệu lịch sử/restore.
8. Ghi một projection contract YAML với owner, purpose, field list, predicates, recipient, retention và bằng chứng.
9. Mô tả migration từ `SELECT *` không làm gãy các client hợp lệ, và kế hoạch xử lý log/BI/export đã chứa dữ liệu lịch sử.

### Gợi ý đáp án

| Luồng | Projection hoặc output tối thiểu | Kiểm soát bổ sung |
| --- | --- | --- |
| **A — Ticket list** | `case_id`, `status`, `updated_at` | Row filter theo tenant/phân công; không fetch entity rộng |
| **B — Status API** | View cố định được server duyệt | Không tin `tenant_id`/`fields`; bind giá trị và không ghép raw identifier |
| **C — Identity review** | Chỉ trường cần đối chiếu của hồ sơ đang duyệt | Quyền JIT, action riêng, purpose, nhãn, audit |
| **D — BI** | Count theo tuần/nhóm được duyệt | Không truyền raw identity; review nhóm nhỏ và filter suy luận |
| **E — GraphQL** | Field được phép theo selection | Field/resolver authz và query projection thực tế |
| **F — RAG** | Chunk đúng nguồn, ACL, tenant, purpose | Chặn index thiếu metadata; kiểm tra trước prompt |
| **G — Export/log** | Export đúng contract; log metadata | Quyền export riêng, sanitizer cho SQL parameters/result |
| **H — Backup/test** | Synthetic test khi phù hợp; backup theo nghĩa vụ | Retention, restore reconciliation và hạn chế quyền |

**Test dương:** agent được phân công xem đúng ba trường; identity reviewer được phê duyệt xem đúng trường/hồ sơ; BI nhận số liệu tổng hợp đã qua đánh giá.

**Test âm:** agent tenant A xem ticket B; yêu cầu `fields=identityOcrText`; GraphQL nested query lấy contact ngoài quyền; SQL ORM vẫn fetch OCR text; RAG trả chunk thiếu ACL; API export raw theo role chỉ được masked; log in token/email; query filter trên trường nhạy cảm ngoài quyền.

**Test lịch sử/restore:** dữ liệu raw trong staging/report cũ được kiểm kê, xử lý theo retention; snapshot khôi phục không tái mở field đã bị cấm trong API, search hoặc export.

### Câu hỏi tự kiểm tra

- `SELECT id, status` có đủ bảo vệ nếu thiếu tenant filter không?
- Một API trả ít JSON field có chứng minh database không load field nhạy cảm không?
- Cột chỉ xuất hiện trong `WHERE` có thể làm rò thông tin không?
- GraphQL selection set tự động là field-level authorization không?
- Projection cho BI có tự động biến kết quả aggregate thành anonymous không?
- Ngừng SELECT một cột có đồng nghĩa cột đó và mọi bản sao được xóa không?

Cả sáu câu trả lời đều là **không**. Phải kiểm tra **đúng người, đúng tài sản, đúng trường, đúng phép tính, đúng mục đích, đúng bên nhận** và tất cả bản dẫn xuất.

## Ghi nhớ

**Query projection là kỹ thuật chỉ lấy những cột/trường hoặc biểu thức cần thiết cho một hoạt động xử lý đã được phê duyệt**, thay vì tải mọi dữ liệu rồi che bớt ở cuối luồng. Projection cần đi cùng **row/tenant authorization, field-level policy, purpose limitation, masking/aggregation khi phù hợp, output contract và kiểm thử generated query**. Việc ít field xuất hiện trong kết quả không loại trừ suy luận từ `WHERE`, `JOIN` hoặc `COUNT`, cũng không tự xóa dữ liệu khỏi log, cache, BI, backup, processor và AI/RAG. Từ database tới mọi điểm xuất, mục tiêu luôn là xử lý **đủ thông tin để hoàn thành nhiệm vụ, không xử lý thêm dữ liệu không cần**.
