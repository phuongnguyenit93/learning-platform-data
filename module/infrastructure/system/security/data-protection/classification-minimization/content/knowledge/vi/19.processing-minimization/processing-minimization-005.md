# Filter sớm

Trong chương **Minimization xử lý** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **filter sớm** (*early filtering*) là nguyên tắc **xác định và loại bỏ dữ liệu không cần thiết càng gần nguồn và càng trước các bước xử lý, sao chép, truyền tải hoặc xuất dữ liệu càng tốt**. Khi một tác vụ chỉ cần các đơn hàng của một đối tác trong ngày hiện tại, hệ thống không nên đọc toàn bộ kho đơn hàng rồi lọc ở trình duyệt. Khi một báo cáo chỉ cần số lượng đơn theo khu vực, pipeline không nên chuyển tên, số điện thoại và địa chỉ đầy đủ qua nhiều hệ thống trước khi tạo báo cáo.

Filter sớm giúp thực thi **data minimization theo mục đích**: đúng tập bản ghi, đúng trường, đúng khoảng thời gian, đúng người nhận. Lợi ích gồm giảm bề mặt rò rỉ, số bản sao dữ liệu nhạy cảm, lưu lượng mạng, chi phí tính toán và gánh nặng quản lý retention/xóa. Nhưng filter sớm **không tự cấp quyền truy cập, không chứng minh dữ liệu đã vô danh, không thay masking và không thay kiểm soát vòng đời**.

> **Nguyên tắc trọng tâm:** Quyết định **dữ liệu nào cần cho tác vụ được phép** trước; thực thi bộ lọc tại **ranh giới đáng tin gần nguồn nhất có thể**; kiểm tra dữ liệu thật sự đi qua các ranh giới về quyền, mạng, bộ nhớ, log, cache và downstream. Không lấy lý do tăng hiệu năng để bỏ qua phân quyền, kiểm toán hoặc nghĩa vụ giữ dữ liệu.

Bài viết phân tích filter sớm trong database, API, ETL, stream processing, message broker, BI, công cụ quan sát và luồng dữ liệu cho đối tác. Nội dung gắn với thiết kế chính sách phân loại, masking, giới hạn thu thập, retention, xóa và bảo vệ log, backup, dữ liệu test xuyên suốt vòng đời.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **filter sớm** ở cấp bản ghi, trường, thời gian, phạm vi tenant, mục đích và nơi nhận.
2. Phân biệt **filter nghiệp vụ**, **authorization filter**, **field projection**, **masking**, **aggregation**, **retention** và **predicate pushdown**.
3. Chỉ ra dữ liệu không cần thiết bị xử lý ở đâu nếu lọc quá muộn.
4. Thiết kế bộ lọc theo nguyên tắc **deny-by-default**, không dựa vào client tự khai quyền.
5. Viết truy vấn SQL với WHERE, projection, pagination và điều kiện tenant/assignment phù hợp.
6. Thiết kế service/API Spring Boot lọc trên server và chống overfetch, cross-tenant, mass assignment.
7. Lựa chọn vị trí đặt bộ lọc trong ETL/ELT, streaming, event/Webhook, data warehouse và search.
8. Xử lý tác động của filtering lên dữ liệu đến muộn, join, aggregate, nhóm nhỏ và tính toàn vẹn nghiệp vụ.
9. Gắn label, C/I/A và nghĩa vụ vào quá trình quyết định dữ liệu được đi tiếp.
10. Giới hạn log, trace, cache, file export, backup, dev/test và AI pipeline sau các bước lọc.
11. Kiểm thử không rò dữ liệu, không bỏ sót dữ liệu cần thiết và không làm sai kết quả.
12. Theo dõi bằng chứng thực thi filter, các bản sao còn lại và điều kiện rà soát chính sách.

## 2. Filter sớm là gì và vì sao quan trọng?

Xét một tác vụ: **nhóm vận hành cần xem danh sách các đơn giao trong ngày của đội giao vận đang đăng nhập**. Một cách triển khai không phù hợp là:

~~~text
Database: 10 triệu đơn của nhiều merchant và đối tác
     |
     | SELECT * FROM orders
     v
Backend: tải toàn bộ dữ liệu
     |
     | chuyển JSON lớn qua API
     v
Browser: lọc đơn theo ngày/đối tác bằng JavaScript
     |
     v
UI: chỉ hiện 30 đơn đúng phạm vi
~~~

Kết quả **giao diện** trông đúng nhưng 10 triệu bản ghi đã có thể đi qua bộ nhớ ứng dụng, JSON serializer, log, cache và trình duyệt. Người dùng có thể không thấy nhưng vẫn nhận dữ liệu chưa được phép.

Filter sớm thiết kế lại:

~~~text
Người dùng xác thực và có assignment được kiểm tra
     |
     v
Backend xác định tenant, mục đích, thời gian và record scope
     |
     v
Database query với WHERE và SELECT chỉ cột cần thiết
     |
     v
Backend áp field-level policy và masking
     |
     v
API trả tối đa phần dữ liệu người dùng được phép
~~~

Hệ thống vẫn có thể cần xử lý dữ liệu gốc cho nghiệp vụ khác, nhưng **luồng này** không tạo bản sao rộng không cần thiết.

### 2.1. Filter sớm tác động tới cả bảo mật và hiệu năng

| Lợi ích | Giải thích | Điều kiện cần |
|---|---|---|
| Giảm phơi nhiễm | Bớt dữ liệu nhạy cảm ra khỏi vùng nguồn | Filter thực sự áp trước ranh giới tin cậy |
| Giảm bản sao | Ít trường/bản ghi trong cache, export, trace | Không có đường khác serialize payload gốc |
| Giảm chi phí xử lý | Ít dòng/cột, băng thông và bộ nhớ | Query plan/pushdown phù hợp |
| Dễ kiểm soát quyền | Phạm vi được ràng buộc theo tenant và assignment | Kiểm tra ở server, không tin client |
| Dễ quản lý vòng đời | Ít dữ liệu ở downstream cần xóa | Có inventory và lineage cho bản sao còn lại |
| Giảm rủi ro nhà cung cấp | Chỉ gửi trường đối tác cần | Có purpose, thẩm quyền và hợp đồng phù hợp |
| Cải thiện chất lượng dữ liệu | Tác vụ chỉ xử lý phần dữ liệu hợp lệ | Predicate chính xác, không vô tình loại phần bắt buộc |

**Lọc nhanh nhưng sai scope là lỗi bảo mật; lọc an toàn nhưng làm mất thông tin cần cho chứng từ hoặc đối soát là lỗi nghiệp vụ.** Cần thỏa cả hai.

## 3. Phân biệt các thao tác minimization

Các thao tác sau bổ sung cho nhau, nhưng không đồng nghĩa.

| Thao tác | Quyết định | Ví dụ |
|---|---|---|
| **Row filtering** | Bản ghi nào được đưa vào? | Chỉ đơn thuộc merchant và delivery assignment |
| **Column projection** | Trường nào được đọc/trả? | Chỉ order_ref, status, delivery_region |
| **Purpose filtering** | Dữ liệu có phục vụ tác vụ được phép không? | Chỉ xử lý đơn cần giao, không dùng cho marketing |
| **Temporal filtering** | Khoảng thời gian nào cần xử lý? | Đơn được cập nhật trong cửa sổ cần kiểm tra |
| **Event filtering** | Loại sự kiện nào consumer thực sự cần? | Nhận status change, không nhận full customer updates |
| **Predicate pushdown** | Điều kiện có được đẩy tới nguồn/engine sớm không? | WHERE chạy tại database thay vì lọc sau fetch |
| **Masking** | Được nhìn chi tiết tới mức nào? | ******4567 thay số điện thoại |
| **Redaction/omission** | Nội dung nào bị loại khỏi đầu ra? | Không gửi ghi chú khách vào webhook |
| **Aggregation** | Thay giá trị đơn lẻ bằng thống kê có điều kiện? | Tổng đơn theo ngày/vùng |
| **Retention/deletion** | Dữ liệu đã tồn tại được giữ/xử lý tới khi nào? | Xóa export khi hết mục đích hợp lệ |

**Filter sớm** là nguyên tắc về **thời điểm và vị trí áp thao tác giảm dữ liệu**, không phải tên của một thuật toán duy nhất.

### 3.1. Chỉ giới hạn số lượng dòng không đủ

Query lấy **LIMIT 100** có thể vẫn gồm 100 hồ sơ không thuộc quyền hoặc 100 bản ghi có hàng chục trường nhạy cảm. LIMIT là công cụ giới hạn tải, không thay điều kiện tenant, purpose và cột.

### 3.2. Chỉ chọn ít cột cũng không đủ

Một truy vấn chọn tên, điện thoại của đúng 10 đơn có thể vẫn sai nếu người dùng **không được phép truy cập các đơn đó**. Projection và row authorization phải hoạt động cùng nhau.

### 3.3. Mask sau khi dữ liệu đã đi xa chưa phải filter sớm

Trả JSON bản rõ cho browser rồi ẩn một phần trên UI không giảm dữ liệu đã truyền. Với các luồng có yêu cầu bảo mật, quyết định trường/bản ghi cần được áp **trước serialization hoặc trước khi rời trust boundary**.

## 4. Chọn ranh giới đặt bộ lọc

Không phải lúc nào “càng sớm càng tốt” theo thứ tự xử lý mã là đủ. Cần xác định **ranh giới tin cậy** và nơi nào thực sự có khả năng kiểm soát dữ liệu.

Một kiến trúc tham khảo:

~~~mermaid
flowchart LR
    A["Source DB / protected store"] --> B["Trusted query with tenant + purpose + time"]
    B --> C["Approved field projection"]
    C --> D["Server authorization + transforms"]
    D --> E["API / partner / event / report"]
    E --> F["Downstream handling + retention"]
    G["Identity / assignment / policy"] --> B
    H["Data catalog / field labels"] --> C
    H --> D
    D --> I["Metadata-only audit"]
~~~

### 4.1. Các ranh giới thường gặp

- **Database → application:** lọc dòng và cột ngay tại query hoặc view/RLS khi phù hợp.
- **Application → browser:** kiểm tra field/record permissions, mask/omit trước response.
- **Internal service → external service:** chỉ gửi payload đã được duyệt theo mục đích và bên nhận.
- **Raw → staging/analytics:** loại dữ liệu không cần trước khi sao vào kho phân tích nếu mô hình dữ liệu cho phép.
- **Event producer → broker:** publish event schema tối thiểu; không đợi mọi consumer tự bỏ trường.
- **App → log collector:** tạo diagnostic event an toàn tại nguồn; không gửi raw payload để redaction quá muộn.
- **Production → test:** biến đổi/tạo dữ liệu giả trước khi sao sang môi trường quyền rộng hơn.

### 4.2. Nếu bộ lọc sớm làm mất khả năng xử lý bắt buộc?

Ví dụ một quy trình kế toán cần chứng từ đầy đủ theo nghĩa vụ được xác minh; xóa trường trước khi ghi sổ có thể làm mất chứng cứ. Cách đúng là **thiết kế các luồng riêng**: nghiệp vụ bắt buộc giữ trường trong kho được bảo vệ; phân tích/vận hành chỉ nhận projection cần thiết.

**Không áp một filter toàn cục mù quáng** cho mọi chức năng. Quyết định minimization phải gắn với mục đích và trách nhiệm của từng luồng.

## 5. Phân loại dữ liệu là đầu vào, không phải quyết định duy nhất

Filter sớm có thể dựa trên metadata:

- Mức nhãn: Public, Internal, Confidential, Restricted theo rubric tổ chức.
- Field category: contact, address, financial, authentication secret, free text.
- Impact C/I/A: hậu quả nếu lộ/sửa/mất khả dụng.
- Obligation tags: nghĩa vụ luật/hợp đồng theo phạm vi thực tế.
- Purpose và recipient: được phép dùng và chia sẻ tới ai.
- Asset lineage: trường xuất phát từ đâu, có biến đổi và liên kết với nguồn nào.
- Retention/deletion state: bản ghi có còn được phép xử lý không.

### 5.1. Ví dụ ma trận trường theo mục đích

| Trường | Giao vận đúng đơn | Hỗ trợ theo ticket | Phân tích hiệu suất |
|---|---|---|---|
| order_ref | Có | Có | Chỉ khi cần, cân nhắc mã tham chiếu |
| status | Có | Có | Tổng hợp |
| recipient_phone | Bản rõ khi thật sự cần gọi | Mask hoặc có unmask theo nhiệm vụ | Omit |
| shipping_address | Đúng địa chỉ đơn được phân công | Tối thiểu theo tác vụ | Chỉ vùng tổng hợp đã kiểm tra |
| order_total | Chỉ khi nghiệp vụ thực sự yêu cầu | Theo chức năng | Tổng hợp |
| payment_secret | Omit/deny | Omit/deny | Omit/deny |
| customer_free_text | Chỉ phần ghi chú giao nhận cần thiết | Theo ticket và review | Omit |

Một nhãn Confidential không có nghĩa dữ liệu luôn phải bị loại; người giao vận có mục đích hợp lệ có thể cần địa chỉ. Nhưng không được vì một tác vụ hợp lệ mà **cấp quyền xem toàn bộ dataset**.

### 5.2. Missing label không có nghĩa Public

Một trường được thêm vào schema mà chưa có classification phải được xét như **unknown**. Với output nhạy cảm, không để policy mặc định phát hành trường đó. Sử dụng field allowlist, quarantine/review hoặc hành vi fail-safe theo chính sách.

### 5.3. C/I/A khác mức chi tiết cần xem

Field có Confidentiality cao thường cần hạn chế đọc; trường có Integrity cao có thể cần kiểm tra sửa/chứng từ, nhưng không nhất thiết mask khi đọc công khai. Filter phục vụ hạn chế phơi nhiễm, còn quyền update và tính toàn vẹn phải có kiểm soát riêng.

## 6. Xác định tập dữ liệu tối thiểu trước khi viết query

Một workflow nên có **data requirement contract**:

1. **Actor/consumer:** người hoặc service nào gọi?
2. **Purpose:** việc nào đang được thực hiện?
3. **Resource scope:** tenant, merchant, assigned orders, trường hợp nghiệp vụ nào?
4. **Record predicate:** trạng thái, khoảng thời gian, điều kiện hợp lệ.
5. **Field allowlist:** những thuộc tính thực sự cần.
6. **Output transformation:** emit, omit, mask, aggregate, tokenize.
7. **Destination:** UI, API, Kafka, BI, đối tác, log, file.
8. **Volume/cadence:** giới hạn kích thước, rate, batch và thời gian.
9. **Lifecycle:** dữ liệu có được lưu tiếp, trong bao lâu và xóa khi nào?
10. **Owner/approval:** ai chịu trách nhiệm, bằng chứng và policy version nào?

### 6.1. Ví dụ hợp đồng cho báo cáo giao trễ

~~~yaml
contract_id: DELIVERY-LATE-REPORT-EXAMPLE
state: illustrative_not_approved
consumer: approved_operations_analytics
purpose: daily_delivery_performance

input_scope:
  tenants: authorized_merchant_scope
  records:
    - delivery_completed_in_approved_period
  fields:
    - delivered_at
    - promised_at
    - delivery_region

processing:
  derive:
    - is_late
  aggregate_by:
    - report_day
    - approved_region
  review_small_groups: true

output:
  fields:
    - report_day
    - approved_region
    - total_deliveries
    - late_deliveries
  prohibit:
    - recipient_name
    - recipient_phone
    - raw_address
    - payment_secret

lifecycle:
  retention_policy_ref: APPROVED-REPORTING-RETENTION
  lineage_tracking: required
~~~

Đây là hợp đồng minh họa. Việc một báo cáo chỉ có số lượng đơn **chưa tự chứng minh vô danh**; khi nhóm nhỏ hoặc có dữ liệu phụ, vẫn có thể suy ngược.

## 7. SQL: WHERE và SELECT có điều kiện ở nguồn

Một cách triển khai cần tránh:

~~~sql
-- Không phù hợp: lấy toàn bộ dòng/cột rồi lọc ở application.
SELECT *
FROM orders;
~~~

Sau đó service làm filter theo tenant, time hoặc role bằng code. Ngay cả khi không trả hết ra client, hệ thống đã tăng vùng dữ liệu đi qua bộ nhớ, cache, debug và logging.

Một mẫu thích hợp hơn:

~~~sql
-- Mẫu khái niệm, tham số phải được bind bởi driver/ORM.
SELECT
    order_ref,
    status,
    promised_at,
    delivered_at,
    delivery_region
FROM orders
WHERE merchant_id = :verified_merchant_id
  AND status IN ('IN_DELIVERY', 'DELIVERED')
  AND updated_at >= :from_time
  AND updated_at < :to_time
ORDER BY updated_at DESC, order_ref DESC
LIMIT :approved_limit;
~~~

**verified_merchant_id phải lấy từ danh tính và phạm vi đã xác minh tại server**, không chỉ lấy nguyên từ URL/query string. Những tham số khác cũng phải được kiểm tra theo policy. SQL trên minh họa một workflow; với mỗi tác vụ cần chọn đúng field và record predicate của mình.

### 7.1. Predicate pushdown

Trong data processing, **predicate pushdown** là khả năng thực thi điều kiện lọc gần nguồn hoặc trong tầng lưu trữ, tránh đọc và chuyển dữ liệu bị loại không cần thiết. Database optimizer có thể tự đẩy predicate xuống table scan hoặc storage engine khi an toàn về ngữ nghĩa.

Ví dụ:

~~~text
Không tối ưu:
  đọc 1 triệu hàng -> chuyển lên service -> lọc 10 nghìn hàng

Tối ưu có kiểm chứng:
  database áp predicate -> trả đúng 10 nghìn hàng cần thiết
~~~

Nhưng **predicate pushdown là tối ưu thực thi, không phải bảo đảm bảo mật**. Cần có kiểm soát truy cập được thực thi tại ranh giới tin cậy; query optimizer có thể thay đổi plan mà vẫn đúng semantics. Không dựa vào thứ tự vật lý của SQL WHERE để bảo đảm một biểu thức nhạy cảm luôn được đánh giá sau biểu thức khác.

### 7.2. Projection pushdown

**Projection pushdown** giúp engine chỉ đọc/chuyển các cột cần. Với columnar storage và định dạng có hỗ trợ, khác biệt về I/O có thể lớn.

Tuy vậy, một SELECT chỉ chứa cột không nhạy cảm không tự làm query an toàn nếu **filter, join, sort hoặc COUNT trên cột nhạy cảm** gây suy thông tin.

### 7.3. Cần xem query plan thực tế

Sử dụng EXPLAIN/EXPLAIN ANALYZE theo quy trình phù hợp để kiểm tra plan, index, scan và rows. Đừng lưu plan cùng SQL bind values nhạy cảm vào ticket công khai. **EXPLAIN ANALYZE** thực thi query trên một số hệ cơ sở dữ liệu, nên cân nhắc tác động trước khi chạy production.

### 7.4. LIMIT và ORDER BY

Một query LIMIT 100 sau khi lọc đúng scope có thể giới hạn kích thước output, nhưng phải xét:

- Trả bản ghi nào khi nhiều dòng có cùng timestamp?
- Có cần stable ordering và cursor không?
- LIMIT áp trước/sau join có làm sai kết quả không?
- Có trả số dòng/tổng count tiết lộ dữ liệu ngoài scope không?
- Việc phân trang có giữ bộ lọc quyền ổn định ở mọi request không?

## 8. Lọc theo tenant và assignment không được tin client

Một lỗi quan trọng là **BOLA/IDOR**: người gọi thay order_id, merchant_id hoặc tenant_id để xem dữ liệu khác scope.

Ví dụ không an toàn:

~~~text
GET /orders?merchant_id=merchantB
X-Client-Role: ADMIN
~~~

Nếu backend chỉ dựa vào merchant_id và X-Client-Role do client cung cấp để query, kẻ gọi có thể tự chọn dữ liệu ngoài quyền.

### 8.1. Quy tắc lấy scope

- Xác thực danh tính với cơ chế phù hợp.
- Tải tenant/merchant/assignment từ nguồn đáng tin.
- Kiểm tra quan hệ actor–resource ở server.
- Nếu giao diện cho chọn merchant, phải kiểm tra merchant được chọn thuộc **allowed merchant set**.
- Áp tenant/assignment predicate tại query, view/RLS hoặc service truy cập tin cậy.
- Tách quyền READ, EXPORT, UPDATE, SEARCH và SHARE.
- Audit quyết định bằng metadata tối thiểu, không log payload nhạy cảm.

### 8.2. Multi-tenant row filter

~~~sql
SELECT
    order_ref,
    status,
    updated_at
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND order_ref = :requested_order_ref;
~~~

Cách này tốt hơn lấy theo order_ref rồi kiểm tra tenant sau khi đã đọc và serialize. Trong trường hợp concurrency hoặc truy cập nhạy cảm cao, cần bảo đảm **điều kiện authorization và đọc dữ liệu nhất quán**, ví dụ kiểm tra assignment trong cùng truy vấn/giao dịch thích hợp.

### 8.3. Row-Level Security (RLS)

Một số database hỗ trợ row-level security theo session identity hoặc policy. RLS có thể là lớp phòng vệ quan trọng, nhưng phải kiểm tra:

- Ứng dụng set identity/context an toàn; không để client tự giả role.
- Connection pool không để lại context tenant giữa các request.
- Tài khoản đặc quyền/owner/bypass có thể có quy tắc khác.
- Export, replica và jobs ngoài đường truy vấn chính có áp policy không?
- Các chính sách filter theo field vẫn cần thiết sau row filter.

Không coi RLS một mình thay cho field projection, authorization theo purpose và audit.

## 9. Java/Spring Boot: lọc ở repository trước khi trả DTO

Ví dụ dưới đây minh họa một API danh sách đơn tối thiểu. Code được giữ ở mức cấu trúc dễ đọc; các interface, cơ chế xác thực và quy tắc nghiệp vụ phải được hiện thực và kiểm thử trong ứng dụng thật.

### 9.1. Projection DTO

~~~java
public record DeliveryOrderListItem(
    String orderRef,
    String status,
    String region,
    java.time.Instant updatedAt
) {}
~~~

Không có phone, address, payment credential hay ghi chú tự do.

### 9.2. Spring Data repository minh họa

~~~java
import java.time.Instant;
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface DeliveryOrderReadRepository
        extends Repository<OrderEntity, Long> {

    @Query("""
        select new com.example.delivery.DeliveryOrderListItem(
            o.orderRef, o.status, o.region, o.updatedAt
        )
        from OrderEntity o
        where o.tenantId = :tenantId
          and o.assignedOperatorId = :operatorId
          and o.updatedAt >= :fromTime
          and o.updatedAt < :toTime
        order by o.updatedAt desc, o.orderRef desc
        """)
    List<DeliveryOrderListItem> findAssignedOrders(
        @Param("tenantId") String tenantId,
        @Param("operatorId") String operatorId,
        @Param("fromTime") Instant fromTime,
        @Param("toTime") Instant toTime,
        Pageable pageable
    );
}
~~~

**OrderEntity** và package name là ví dụ cần tự định nghĩa. Trong production, có thể dùng Slice/Page, keyset cursor hoặc API truy vấn khác; cần kiểm tra plan và semantics cụ thể. Đặc biệt, việc gắn operatorId phải dựa trên **identity và assignment đáng tin**, không chỉ một tham số do client tự chọn.

### 9.3. Service xác minh scope

~~~java
import java.time.Instant;
import java.util.List;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

@Service
public class DeliveryQueryService {
    private final DeliveryOrderReadRepository repository;
    private final VerifiedAccessContextService access;

    public DeliveryQueryService(
            DeliveryOrderReadRepository repository,
            VerifiedAccessContextService access) {
        this.repository = repository;
        this.access = access;
    }

    public List<DeliveryOrderListItem> listMyOrders(
            String authenticatedSubject,
            Instant fromTime,
            Instant toTime,
            int requestedLimit) {

        VerifiedDeliveryContext ctx =
            access.resolveForAssignedDelivery(authenticatedSubject);

        if (!fromTime.isBefore(toTime)
                || !access.isApprovedTimeWindow(ctx, fromTime, toTime)) {
            throw new SecurityException("INVALID_TIME_SCOPE");
        }

        int approvedLimit = Math.max(1, Math.min(requestedLimit, 100));
        return repository.findAssignedOrders(
            ctx.tenantId(),
            ctx.operatorId(),
            fromTime,
            toTime,
            PageRequest.of(0, approvedLimit)
        );
    }
}
~~~

**VerifiedAccessContextService** và **VerifiedDeliveryContext** là contract cần triển khai. Trong thực tế, định danh actor lấy từ security context đã xác minh; cần xử lý lỗi, page/cursor, policy version, authorization theo chức năng và trường. Không dùng một String do request body cung cấp để giả làm authenticatedSubject.

### 9.4. Điều gì còn thiếu trong code minh họa?

- Authorization của chính endpoint/action LIST.
- Kiểm tra role/purpose/session thực.
- Validation timestamp, time zone và ràng buộc phân trang.
- Query consistency khi assignment thay đổi.
- Filter theo trạng thái đơn thực sự được phép.
- Audit metadata và không log dữ liệu raw.
- Chặn export/bulk query nếu không có entitlement.
- Retention/cache chính sách cho kết quả.
- Security tests cho cross-tenant và serializer.

**Đoạn mã là ví dụ học cách đẩy lọc vào query, không phải giải pháp hoàn chỉnh cho production.**

## 10. Filtering và projection phải phối hợp với field-level access

Bộ lọc WHERE chọn bản ghi, nhưng các trường nhạy cảm vẫn có thể bị trả nếu dùng SELECT * hoặc serialize entity. Vì vậy, nên thiết kế kết quả theo ba lớp:

~~~text
1) Authorized records  -> WHERE / RLS / relationship predicate
2) Authorized fields   -> SELECT projection / DTO allowlist
3) Authorized detail   -> OMIT / MASK / DERIVE / EMIT_RAW
~~~

### 10.1. Ví dụ cùng dữ liệu, nhiều output

| Luồng | Row filter | Field filter | Hành động |
|---|---|---|---|
| Support theo ticket | Ticket active được gắn với đơn | Mã, trạng thái, điện thoại masked | View |
| Giao vận | Đúng vận đơn được giao | Tên, địa chỉ, điện thoại cần thiết | View có thời hạn |
| Finance | Giao dịch thuộc phạm vi đối soát | Ref, số tiền, trạng thái tài chính | Reconcile |
| BI | Tập được phê duyệt cho thống kê | Ngày, vùng, số lượng | Aggregate |
| Audit | Sự kiện thuộc case được giao | Metadata tối thiểu, reference | Investigate |

Không dùng một **fullOrderResponse** rồi xóa vài field trên client để phục vụ mọi use case.

### 10.2. Filter trước rồi mask không có nghĩa mọi bước raw đều vô hại

Đôi khi cần đọc phone bản rõ từ database để tạo masked phone cho support. Việc đó phải diễn ra trong **service tin cậy**, với kiểm soát quyền, không ghi log raw và không xuất raw qua cache/event. Nếu có thể dùng kết quả derived từ nguồn phù hợp, càng giảm nguy cơ.

## 11. Đẩy lọc xuống nguồn: ETL và kho dữ liệu

Pipeline thường gồm extract, staging, transform, analytics và export. Một thiết kế không phù hợp có thể chuyển toàn bộ production dataset sang data lake rồi mới lọc cho từng báo cáo.

### 11.1. ETL không nên lấy tất cả “phòng khi cần”

Nếu mục tiêu là báo cáo giao trễ, pipeline có thể chỉ đọc thời gian, trạng thái và vùng (trong scope đã duyệt). Không cần sao phone/address/notes sang data lake để rồi bỏ ở bước cuối.

~~~mermaid
flowchart LR
    A["Operational DB"] --> B["Approved source query: tenant, time, columns"]
    B --> C["Small trusted staging"]
    C --> D["Derive late flag + validate"]
    D --> E["Aggregate and inference review"]
    E --> F["Reporting dataset"]
    F --> G["BI with access controls"]
    H["Raw source stays separately protected"] --- A
~~~

### 11.2. ETL vs ELT

- **ETL:** Transform trước khi load vào đích; có thể giảm dữ liệu trước khi nó rời nguồn/landing zone.
- **ELT:** Load trước rồi transform trong data warehouse; thường thuận tiện cho tái xử lý nhưng **tạo bản sao raw trong môi trường đích**.

Không mặc định ETL luôn an toàn và ELT luôn sai. Nếu raw landing được phép, có mục đích rõ, quyền, retention, encryption và controls phù hợp thì có thể dùng. Tuy nhiên, nguyên tắc minimization yêu cầu đánh giá **raw copy có thật sự cần không** và tránh sao quá phạm vi.

### 11.3. Partition pruning và projection

Với bảng phân vùng theo ngày, filter ngày có thể giúp đọc ít partition. Với Parquet hoặc format cột, chọn cột giảm I/O khi engine hỗ trợ. Nhưng:

- Partition field cần tương thích câu query.
- Thứ tự lọc/transform có thể ảnh hưởng semantics.
- Data lake permission ở file/path có thể khác policy ở hàng/cột.
- Query engine optimizer không bảo đảm chính sách bảo mật nếu service có đường raw access.

**Hiệu năng được đo bằng query plan; phân quyền được chứng minh bằng enforcement và security tests.**

### 11.4. Chỉ gửi dữ liệu cần cho từng job

Trong orchestration, job A có thể cần raw key để join trong vùng tin cậy, còn job B chỉ cần tổng hợp. Chọn phạm vi theo job; đừng để mọi downstream có quyền đọc bảng staging raw vì thuận tiện.

## 12. Filter trước join: lợi ích và cạm bẫy ngữ nghĩa

Đẩy filter trước join có thể giảm nhiều dữ liệu, nhưng **không phải mọi phép đổi thứ tự đều tương đương**.

Ví dụ:

~~~sql
SELECT
    o.order_ref,
    o.status
FROM orders o
JOIN delivery_assignments a
  ON a.order_id = o.id
WHERE o.tenant_id = :verified_tenant_id
  AND a.operator_id = :verified_operator_id
  AND a.active = TRUE;
~~~

Khi điều kiện được đặt đúng trong truy vấn, database có thể tối ưu scan và join. Nhưng nếu lập trình viên lọc assignment **sau khi** kéo full orders về app, dữ liệu không thuộc quyền đã bị đưa vào service.

### 12.1. Outer join không thể tùy ý chuyển filter

~~~sql
-- Ví dụ minh họa sự khác biệt về kết quả:
SELECT o.order_ref, a.status
FROM orders o
LEFT JOIN delivery_assignments a
  ON a.order_id = o.id
 AND a.active = TRUE;
~~~

Nếu chuyển điều kiện a.active = TRUE từ ON sang WHERE, các order không có assignment active có thể bị loại và phép LEFT JOIN hoạt động gần như INNER JOIN với điều kiện đó. Vì vậy, **đẩy filter sớm phải bảo toàn kết quả nghiệp vụ**, nhất là outer join, null, window function và phép tổng hợp.

### 12.2. Quy tắc bảo mật không được tùy vào sự may rủi của optimizer

Đừng dựa vào “database chắc sẽ lọc trước khi đọc” để cho phép principal có quyền trực tiếp vào bảng không thuộc scope. Phải có **policy truy cập cấp hàng/cột, view hoặc service boundary** áp ổn định, và test cho mọi đường query.

### 12.3. Join có thể tăng nhạy cảm

Hai tập dữ liệu riêng lẻ có thể ít nhạy cảm hơn khi kết hợp. Join mã khách hàng với thông tin liên hệ và hành vi mua sắm có thể làm tăng tác động C. Vì vậy, sau join phải đánh giá label/lineage, khả năng suy ngược và quyền output; không lấy mức nhãn thấp nhất của các nguồn.

## 13. Filter thời gian và dữ liệu đến muộn

Filter thời gian giúp giảm phạm vi xử lý nhưng cần chọn đúng **thời gian sự kiện, thời gian cập nhật, hay thời gian ingest**.

### 13.1. Ba mốc thời gian khác nhau

| Mốc | Ví dụ | Nguy cơ nếu nhầm |
|---|---|---|
| Event time | Đơn được giao vào thời điểm T | Event tới muộn có thể không được xử lý |
| Processing time | Worker xử lý lúc T+2h | Không phản ánh đúng thời điểm nghiệp vụ |
| Ingestion time | Dữ liệu tới kho lúc T+1h | Lỗi nguồn hoặc retry làm sai báo cáo theo ngày |

Một filter updated_at >= 00:00 cho sync hôm nay có thể bỏ lỡ record được sửa trong hôm qua nhưng tới pipeline muộn, hoặc lặp record vì retry. Đừng dùng filter ngày chỉ để cải thiện hiệu năng khi yêu cầu nghiệp vụ cần **exactly-once semantics** hoặc cập nhật bổ sung.

### 13.2. Watermark và lateness

Với stream processing, **watermark** có thể hỗ trợ quyết định khi nào window đã đủ dữ liệu, nhưng đây là ước lượng tiến độ event-time tùy engine và cấu hình. Cần chính sách:

- Cửa sổ chấp nhận sự kiện muộn.
- Cách sửa kết quả aggregate đã xuất.
- Trường hợp phải kiểm tra thủ công.
- Retention cho state và late-event store.
- Không ghi payload raw vào log chỉ vì sự kiện đến muộn.

### 13.3. Đừng xóa nguồn vì đã lọc trong một job

Filter thời gian ở query/report chỉ giới hạn **dữ liệu được xử lý trong luồng đó**. Nó không phải lệnh xóa dữ liệu nguồn hoặc thay đổi retention đã phê duyệt.

## 14. Batch và pagination: ít mỗi lần chưa chắc ít toàn bộ

Khi đọc dữ liệu theo batch, cần phân biệt **batching** với **minimization**. Chia 10 triệu bản ghi thành 10.000 batch vẫn đọc toàn bộ 10 triệu nếu không có điều kiện scope.

### 14.1. Quy tắc phân trang

- Query phải chứa mọi điều kiện authorization ở mỗi trang.
- Có thứ tự ổn định, tránh skip/duplicate khi dữ liệu thay đổi.
- Cursor nên gắn với scope, purpose và thời gian hiệu lực khi cần.
- Không để client tăng limit vượt ngưỡng đã phê duyệt.
- Không để totalCount phản ánh toàn bộ tenant khác.
- Khi quyền bị thu hồi, trang tiếp theo phải được kiểm tra lại.
- Job bulk export cần entitlement riêng so với UI view.

### 14.2. Offset và keyset pagination

**OFFSET** dễ dùng nhưng có thể kém hiệu năng ở vị trí sâu và không ổn định khi dòng thay đổi. **Keyset pagination** có thể phù hợp khi có order key ổn định và filter nhất quán. Lựa chọn phải dựa trên requirements và database; cả hai đều cần record authorization.

### 14.3. Rate limit không thay quyền

Giới hạn 100 request/phút không làm một API cross-tenant trở nên hợp lệ. Rate limit chỉ giảm tốc độ tác động; filter đúng scope và field là yêu cầu độc lập.

## 15. Filter sớm tại API gateway và BFF

**API Gateway** và **Backend-for-Frontend (BFF)** có thể giới hạn một số request/response, nhưng trách nhiệm cần rõ.

### 15.1. Gateway làm tốt những việc gì?

- Xác thực token hoặc chuyển verified identity đúng cách.
- Kiểm tra route, request size và các điều kiện chung.
- Áp rate limit và quota.
- Chặn đường xuất không được phép.
- Giới hạn header, query params hoặc payload theo schema có kiểm soát.

Tuy nhiên, gateway có thể **không biết quan hệ nghiệp vụ** như người giao hàng được phân công cho đơn nào hoặc thông tin nào cần cho ticket. Authorization tại service/domain vẫn cần tồn tại.

### 15.2. BFF giảm trường theo màn hình

BFF có thể tạo view-specific DTO cho giao diện. Nhưng nếu BFF gọi downstream service lấy raw customer object, **dữ liệu thô đã vượt ranh giới giữa hai service**. Hãy cân nhắc downstream cung cấp endpoint có projection hoặc policy phù hợp, thay vì gửi toàn bộ rồi bỏ tại BFF.

### 15.3. Không tin filter do client tự cung cấp

~~~text
Client yêu cầu:
  GET /orders?tenant=OTHER&include_sensitive=true

Server cần:
  - xác minh tenant allowed scope
  - xác minh request/action/recipient
  - không chấp nhận include_sensitive như quyền
  - tạo projection đã phê duyệt
~~~

Một client có thể yêu cầu giảm tập con, nhưng không được **mở rộng** so với tập quyền của server.

## 16. Event filtering tại producer và consumer

Trong kiến trúc sự kiện, filter sớm thường thể hiện ở việc **định nghĩa event tối thiểu ngay tại producer**, thay vì publish một DTO lớn cho mọi subscriber.

### 16.1. Event schema tối thiểu

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "event_ref": "EVT-9012",
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "schema_version": "2"
}
~~~

Consumer chỉ cần biết trạng thái có thể xử lý event này mà không nhận phone, address, email hoặc payment field. **order_ref có thể vẫn liên kết với người**, nên vẫn cần label, quyền và retention.

### 16.2. Không dùng topic chung chứa mọi dữ liệu

Một topic “customer_changed” chứa full customer profile tạo bản sao rộng ở mọi consumer có quyền subscribe. Có thể phân tách event types/schemas theo nhu cầu hoặc áp projection có kiểm soát trước publish.

### 16.3. Consumer-side filtering vẫn cần

Có trường hợp event producer phải phát tới nhiều tác vụ được phép. Consumer vẫn nên kiểm tra purpose, record scope và version trước khi xử lý/lưu. Nhưng **consumer filter không thể xóa việc producer đã gửi payload thừa cho broker và mọi subscriber**.

### 16.4. Dead-letter queue (DLQ)

DLQ có thể chứa toàn message lỗi. Nếu message là raw customer object, DLQ là một bản sao dữ liệu nhạy cảm có quyền, hạn lưu và rủi ro riêng. Cần giảm payload ngay tại producer khi có thể, đồng thời bảo vệ DLQ, retry store và replay theo policy.

### 16.5. Event replay và yêu cầu xóa

Khi replay dữ liệu cũ, consumer phải xét trạng thái retention/deletion, quyền và mục đích **hiện hành**, không khôi phục sử dụng dữ liệu đã không còn được phép chỉ vì event nằm trong archive.

## 17. Streaming filters: filter, map và state

Một stream processing job có thể dùng các phép **filter**, **map/project**, **aggregate** và **join**. Thứ tự xử lý ảnh hưởng lượng dữ liệu đi tiếp và đôi khi **ý nghĩa kết quả**.

~~~text
Đầu vào có payload rộng
   |
   | xác thực nguồn và kiểm tra scope
   v
Filter event type / tenant / purpose
   |
   v
Project allowed fields
   |
   v
Transform / aggregate
   |
   v
Publish minimal output
~~~

### 17.1. Filtering trước stateful operators

Nếu có thể bỏ các event không liên quan trước khi lưu keyed state, ta giảm dữ liệu trong state store, checkpoint và snapshot. Tuy nhiên, filter **không được loại các event cần để tính chính xác state**, ví dụ một event CANCEL cần thiết để điều chỉnh tổng số đơn đã giao.

### 17.2. Tính đúng của event-time windows

Một filter sự kiện “chỉ lấy DELIVERED” trước một job tính tỷ lệ hủy có thể làm mất mẫu số hoặc mất các trạng thái trung gian. Xác định requirements trước khi tối ưu luồng.

### 17.3. Filter sau deserialize hay trước deserialize?

Ở một số broker, consumer buộc nhận bytes hoặc giải mã envelope trước khi xem field để filter. Điều đó có nghĩa dữ liệu **đã tới consumer**. Nếu mục tiêu là ngăn consumer nhận thông tin nhạy cảm, thiết kế đúng cần tách topic/event hoặc filter ở producer/proxy đáng tin, không chỉ thêm filter sau deserialize.

## 18. Search, index và data discovery

Search index thường được dựng từ nhiều trường; filter sớm cần xét cả **indexing** và **query**.

### 18.1. Chỉ index trường cần

Nếu chức năng hỗ trợ chỉ tìm đơn theo mã và trạng thái, không nên index toàn bộ ghi chú khách, địa chỉ, số điện thoại vào hệ tìm kiếm có quyền rộng. Trường nào được index cũng tạo một **bản sao dẫn xuất** với retention và quyền riêng.

### 18.2. Query-time authorization

Một kết quả search có thể chứa snippet hoặc highlight từ trường bị ẩn, ngay cả khi response chính chỉ hiển thị mã đơn. Áp policy ở query và trong kết quả:

- Tenant/record scope.
- Field permission cho search/filter/sort.
- Snippet/highlight/aggregation permissions.
- Pagination/count không tiết lộ dữ liệu ngoài quyền.
- Rate limit và phát hiện truy vấn suy luận.

### 18.3. Search filter và suy ngược

Một người không được xem risk_score nhưng được filter risk_score > 80 có thể suy một hồ sơ có nguy cơ cao. Vì vậy, quyền **FILTER** cần được xét riêng với quyền **READ**.

### 18.4. Xóa và reindex

Khi dữ liệu nguồn được xóa hợp lệ hoặc field không còn cần index, phải xử lý index, cache, snapshot và phiên bản cũ theo chính sách. Filter sớm cho dữ liệu mới **không tự loại dữ liệu đã index trước đó**.

## 19. Filter sớm cho dashboard, BI và báo cáo

Một dashboard có thể nhìn như đã minimization vì chỉ hiện biểu đồ, nhưng truy vấn nền hoặc materialized view vẫn chứa raw data.

### 19.1. Chọn dataset báo cáo tối thiểu

Với báo cáo số đơn trễ theo ngày/khu vực:

~~~sql
SELECT
    CAST(delivered_at AS DATE) AS report_day,
    delivery_region,
    COUNT(*) AS deliveries
FROM approved_delivery_reporting_view
WHERE tenant_id = :verified_tenant_id
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY CAST(delivered_at AS DATE), delivery_region;
~~~

Query này minh họa lọc trường và thời gian nhưng **chưa phải cơ chế hoàn chỉnh để công bố**. Cần xác định nhóm nhỏ, khả năng linkability và quyền xem/drill-down.

### 19.2. Count và nhóm nhỏ có thể tiết lộ thông tin

Một nhóm chỉ có một giao dịch có thể bị nhận diện nếu người xem biết sự kiện thực tế. Dù SQL không SELECT tên, kết quả vẫn có thể chứa thông tin liên quan tới cá nhân. Có thể cân nhắc gộp vùng/thời gian, ẩn nhóm, giới hạn truy vấn hoặc biện pháp thống kê khác theo tiêu chí được phê duyệt.

### 19.3. Drill-down và export

Một người có quyền xem số liệu tổng hợp không mặc định có quyền drill-down đến hồ sơ hoặc export bảng raw. Field/row authorization phải áp tại mọi cấp; report cache và file export cần label, quyền và retention riêng.

## 20. Filter sớm trong log, trace và monitoring

Observability thường là **điểm sao chép dữ liệu không cần thiết**. Nếu ứng dụng ghi raw HTTP body vào log rồi collector mới filter, payload đã đi qua logger, buffer, stdout hoặc APM agent.

### 20.1. Chỉ tạo sự kiện chẩn đoán cần thiết

Thay vì:

~~~text
LOG: request failed payload={name,phone,address,payment,...}
~~~

Ghi:

~~~json
{
  "operation": "delivery_update",
  "error_code": "INVALID_DELIVERY_STATE",
  "route_template": "/orders/{orderRef}",
  "status_class": "4xx",
  "duration_ms": 42,
  "trace_ref": "synthetic-safe-trace-ref"
}
~~~

Những trường này vẫn cần quyền/retention vì trace_ref có thể liên kết được, nhưng không sao chép bản rõ phone/address.

### 20.2. Lọc trước logging SDK và instrumentation

- Không serialize entity/DTO chứa dữ liệu nghiệp vụ khi log.
- Không ghi token, cookie, Authorization header hoặc SQL bind values.
- Không đưa thông tin cá nhân vào trace baggage hoặc metrics labels.
- Kiểm tra APM auto-capture và error handlers.
- Với AI/RAG, không tự log prompt, retrieved documents hoặc tool outputs.
- Dùng enum error code, schema version, latency, count và reference phù hợp.

### 20.3. Sampling khác minimization

Chỉ lưu 1% traces nhưng mỗi trace chứa credential vẫn là rò dữ liệu. Sampling giảm số event; **field filtering tại nguồn** giảm nội dung của event. Cần cả hai nếu bài toán yêu cầu.

## 21. Filter sớm cho API AI, RAG và ML

Một hệ thống AI thường có luồng **request → retrieval → context assembly → model/provider → output/log**. Filter sớm có thể giúp giảm lượng tài liệu hoặc trường nhạy cảm đi vào model và công cụ ngoài.

### 21.1. Retrieval theo quyền trước khi đưa vào context

Một vấn đề nguy hiểm là vector search trả tài liệu từ mọi tenant, sau đó app lọc kết quả trước khi hiển thị. Nếu đoạn văn của tenant khác đã được đưa vào LLM context, dữ liệu đã vượt ranh giới quyền.

Hướng đúng:

1. Xác thực principal và purpose.
2. Xác minh nguồn/collection có thể truy cập.
3. Áp **tenant/ACL/record metadata filter** tại retrieval engine nếu được hỗ trợ và đáng tin.
4. Kiểm tra lại doc-level permission khi lấy nội dung.
5. Chỉ đưa đoạn cần thiết vào context theo ngân sách dữ liệu.
6. Không gửi bí mật hay thông tin không cần sang provider ngoài.
7. Giới hạn logging/prompt capture và retention ở công cụ AI.
8. Kiểm tra output tránh tiết lộ qua câu trả lời hoặc tool response.

### 21.2. Vector filter không tự đủ nếu metadata sai

Nếu metadata ACL/tenant được index sai hoặc cập nhật chậm, filter có thể cho kết quả trái quyền. Cần kiểm tra theo nguồn policy đáng tin và xử lý cập nhật/xóa index.

### 21.3. Minimization trước model inference

Nếu model chỉ cần loại lỗi và schema version để gợi ý hướng xử lý, không cần gửi cả prompt người dùng, hồ sơ khách hàng và log thô. Thiết kế field projection hoặc redaction ở tầng chuẩn bị input theo mục đích.

### 21.4. Nội dung đưa vào model không tự thay đổi mục đích

Việc dữ liệu được phép sử dụng trong ứng dụng không có nghĩa được gửi tới API mô hình khác hoặc dùng để huấn luyện. Cần kiểm tra điều kiện xử lý, nhà cung cấp, nơi lưu và vòng đời.

## 22. Policy-as-code cho early filtering

Mẫu YAML dưới đây minh họa cách mô tả chính sách filter. Nó **không phải format bắt buộc của framework** và không phải file metadata bài học.

~~~yaml
policy_id: EARLY-PROCESSING-FILTER-EXAMPLE
version: 1
status: illustrative_not_approved

scope:
  service: delivery-operations
  actions:
    - READ_ASSIGNED_DELIVERIES
    - REPORT_DELIVERY_PERFORMANCE

trusted_context:
  - verified_principal
  - tenant_membership
  - active_assignment
  - approved_purpose
  - approved_recipient
  - source_label_and_field_tags
  - policy_version

defaults:
  unknown_field: deny_and_review
  missing_tenant_scope: deny
  missing_purpose: deny
  unapproved_bulk_export: deny
  source_query_must_apply_record_scope: true
  output_schema: allowlist_only
  raw_payload_logging: prohibit

profiles:
  assigned_delivery:
    purpose: fulfill_assigned_delivery
    required_predicates:
      - tenant_id_from_verified_context
      - operator_assignment_is_active
      - delivery_status_in_approved_set
    source_fields:
      - order_ref
      - status
      - recipient_name
      - recipient_phone
      - shipping_address
    output_fields:
      order_ref: emit
      status: emit
      recipient_name: emit_if_needed
      recipient_phone: emit_if_needed
      shipping_address: emit_if_needed
    prohibit:
      - payment_secret
      - marketing_preferences
      - unrelated_customer_notes

  delivery_performance:
    purpose: approved_operations_reporting
    required_predicates:
      - tenant_scope
      - approved_time_window
    source_fields:
      - delivered_at
      - promised_at
      - delivery_region
    transforms:
      - derive_late_indicator
      - aggregate_by_day_and_region
    output_fields:
      - report_day
      - approved_region
      - delivery_count
      - late_delivery_count
    inference_risk_review: required
    prohibit:
      - recipient_phone
      - shipping_address_raw
      - payment_secret

enforcement:
  do_not_trust_client_scope: true
  apply_before_crossing_trust_boundary: true
  validate_exact_output_schema: true
  check_field_filter_sort_export_permissions: true
  audit_without_raw_values: true

lifecycle:
  track_downstream_copies: true
  retention_policy_reference: approved_by_purpose
  deletion_and_restore_revalidation: required

review_triggers:
  - new_field_or_source_schema
  - new_analytics_join
  - new_recipient_or_purpose
  - classification_label_changed
  - tenant_or_assignment_model_changed
  - added_export_path
  - retention_or_legal_requirement_changed
~~~

### 22.1. Policy phải đi kèm enforcement

Một file YAML trong repository chưa chứng minh query, API và pipeline đã filter đúng. Cần có:

- Policy registry/owner/version.
- Parser/validator cho schema policy.
- Điểm thực thi ở query, service, exporter, event producer.
- Audit quyết định và kết quả thực tế.
- Test integration với dữ liệu giả lập.
- Cơ chế fail-safe và rollback khi policy lỗi.

### 22.2. Thay đổi trường cần review trước khi phát hành

Nếu source thêm health_note hoặc identity_document, default allowlist phải ngăn field mới tới downstream cho tới khi có nhãn, mục đích, trường hợp dùng và quyền được phê duyệt.

## 23. Pseudocode quyết định và thực thi filter sớm

~~~text
function fetchMinimalData(actor, request):
    principal = verifyIdentity(actor)
    purpose = resolveApprovedPurpose(principal, request.workflow)
    policy = loadCurrentPolicy(request.operation)

    if not policy.isAvailable() or not purpose.isApproved():
        return DENY_OR_HOLD

    resource = resolveResourceAndOwnership(request.resourceId)
    authorizedScope = authorization.resolveRecordScope(
        principal,
        resource,
        purpose,
        request.action
    )

    if authorizedScope.isEmptyOrUnknown():
        return DENY

    fieldDecisions = policy.resolveFieldActions(
        principal,
        resource.labels,
        purpose,
        request.action,
        request.recipient
    )

    if fieldDecisions.hasUnknownCriticalFields():
        return HOLD_FOR_REVIEW

    predicates = buildTrustedPredicates(
        authorizedScope,
        policy.approvedBusinessFilters,
        request.validatedTimeRange
    )

    projection = fieldDecisions.minimumSourceFields()
    rows = repository.queryWithBoundParameters(
        predicates,
        projection,
        policy.approvedRowLimit
    )

    output = transformToApprovedSchema(rows, fieldDecisions)
    assert output.fieldsWithinAllowlist()
    assert output.rowsWithinAuthorizedScope()

    auditMetadataOnly(
        principal.role,
        resource.assetRef,
        purpose.code,
        policy.version,
        request.action
    )

    return output
~~~

Đây là pseudocode diễn giải ý tưởng, không phải security framework hoàn chỉnh. Trong triển khai thật cần chống TOCTOU, đồng bộ assignment, kiểm tra row scope ở query, lỗi policy service, pagination, concurrency, injection, log, cache và tính đúng của dữ liệu.

### 23.1. Không để filter dựa trên input không tin cậy

Request có thể chứa bộ lọc **bổ sung để thu hẹp** tập quyền, nhưng không được dùng để tự **mở rộng**:

~~~text
Effective rows =
    rows authorized for principal and purpose
    INTERSECT
    rows requested by validated client filter

Effective fields =
    fields authorized for action and recipient
    INTERSECT
    fields requested by client
~~~

Nếu client không yêu cầu danh sách field, đừng tự coi là cho toàn bộ; dùng profile output mặc định được phê duyệt.

### 23.2. Không có bảo đảm từ một hàm kiểm tra duy nhất

Một hàm hasForbiddenData() có thể bỏ sót chuỗi ngoài regex. Thiết kế chính cần dựa trên **scope và schema allowlist được xây ngay từ đầu**, kết hợp kiểm tra nội dung như phòng vệ bổ sung.

## 24. Kiểm soát hiệu năng mà không làm yếu bảo mật

Filter sớm có thể giúp hiệu năng, nhưng cần đo đúng chỉ số.

### 24.1. Các chỉ số kỹ thuật

- Rows scanned và rows returned.
- Columns read và bytes transferred.
- Query latency, CPU, memory và network egress.
- Số partition/file đọc.
- Độ trễ xử lý event, queue backlog và state store size.
- Batch size, cursor stability và lỗi retry.
- Số lần service phải fetch raw data rồi tự bỏ.
- Số field/record không cần đã vượt trust boundary.
- Lưu lượng tới observability, đối tác và AI provider.

### 24.2. Trade-off với truy vấn nhiều lần

Projection quá hẹp nhưng làm service gọi 20 API khác nhau có thể tăng độ trễ và tạo nhiều bản sao rải rác. Có thể thiết kế **profile dữ liệu tối thiểu theo một use case** để giảm round trips mà vẫn không trả trường không cần.

### 24.3. Index và partitioning

Đặt index theo tenant, assignment, time hoặc status có thể hỗ trợ filter, nhưng cần tính tới cardinality, write overhead, storage và nhu cầu query thực. Không tự đưa trường nhạy cảm vào index/search để tăng tốc nếu không có mục đích và quyền thích hợp.

### 24.4. Cache không được phá filter

Không cache raw response theo order_id dùng chung cho nhiều actor rồi lọc sau khi trả. Cache key hoặc cơ chế isolation phải xét tenant, scope, view profile, policy version và quyền có thể bị thu hồi. Với dữ liệu nhạy cảm, raw cache cần bảo vệ tương xứng nguồn.

## 25. Đánh giá chất lượng dữ liệu sau filter

Một bộ lọc có thể **rò quá nhiều** hoặc **bỏ quá nhiều**. Cả hai đều quan trọng.

| Lỗi | Hậu quả |
|---|---|
| Filter thiếu tenant | Dữ liệu ngoài quyền đi vào kết quả |
| Filter ngày sai time zone | Bỏ sót hoặc đếm trùng giao dịch |
| Chỉ lấy đơn DELIVERED cho tỷ lệ hủy | Sai mẫu số và báo cáo |
| Filter đặt sau join | Đọc/kết hợp dữ liệu không cần, có thể lộ |
| Filter schema cũ khi thêm field mới | Rò trường chưa phê duyệt |
| Sắp xếp sau khi limit sai chỗ | Kết quả top-N không đúng |
| Không xử lý late events | Bỏ mất cập nhật quan trọng |
| Chỉ lọc sau khi publish event | Broker/consumer vẫn nhận payload thừa |
| Filter quá rộng theo purpose “analytics” | Kho phân tích có dữ liệu không liên quan |
| Filter quá chặt làm mất audit bắt buộc | Không đáp ứng đối soát/chứng cứ |

### 25.1. Thước đo về dữ liệu được phép và dữ liệu đã lấy

Với tập **expected authorized output** được xác minh theo test:

~~~text
Over-collection =
    records/fields processed or exported but not required/authorized

Under-inclusion =
    records/fields required by approved task but missing

Policy correctness =
    no unauthorized exposure
    AND
    required business semantics preserved
~~~

Không tự động áp precision/recall của ML vào mọi tình huống; đây là hai nhóm tiêu chí kiểm thử nghiệp vụ và bảo mật. Với dữ liệu thực không thể xác minh tuyệt đối, nên dùng test oracle có dữ liệu synthetic và kiểm toán theo phạm vi.

### 25.2. Dữ liệu đối chứng

Một test suite nên có tenant A và B, các assignment active/inactive, thời điểm ranh giới, event đến muộn, field nhạy cảm giả và nhóm nhỏ. Kiểm tra query output, các bản sao downstream, log và file export.

## 26. Kế thừa nhãn và phân loại đầu ra sau filter

Filter sớm có thể làm output chứa **ít dữ liệu hơn nguồn**. Tuy nhiên, giảm số trường hoặc hàng không tự làm giảm mức tác động.

### 26.1. Khi giữ nhãn nguồn

Nếu một bản export chứa số điện thoại và địa chỉ của 100 đơn thay vì 1 triệu đơn, dữ liệu vẫn là thông tin cá nhân và cần bảo vệ theo nội dung, người nhận, quy mô và nghĩa vụ. Không mặc định Internal chỉ vì số dòng giảm.

### 26.2. Khi đánh giá lại output

Một báo cáo tổng hợp không còn thông tin định danh trực tiếp có thể là ứng viên để phân loại riêng. Trước khi hạ nhãn cần:

- Kiểm tra các trường còn lại và metadata ẩn.
- Xem nhóm nhỏ, khả năng liên kết và suy ngược.
- Xác định người nhận và mục đích.
- Đánh giá C/I/A và nghĩa vụ còn áp dụng.
- Có bằng chứng và thẩm quyền phê duyệt reclassification.
- Lưu asset ID mới, lineage, version transform và review trigger.

### 26.3. Không hạ nhãn nguồn vì output đã lọc

Bảng raw có thể là Confidential, report đã giảm là Internal sau phê duyệt. Hai tài sản giữ **nhãn và retention riêng**, liên kết qua lineage. Backup raw vẫn được bảo vệ theo dữ liệu gốc và quy mô.

### 26.4. Filter không biến dữ liệu thành vô danh

Ngay cả khi loại tên và điện thoại, mã đơn, ngày và khu vực nhỏ vẫn có thể liên kết với cá nhân. Hash/tokenization cũng không mặc nhiên là anonymization; cần xem bảng ánh xạ và khả năng của người nhận.

## 27. Retention và xóa dữ liệu liên quan filter sớm

Filter sớm giúp **không tạo** bản sao không cần. Nhưng dữ liệu đã tồn tại phải được quản trị theo vòng đời.

### 27.1. Tránh nhầm filter với delete

Một truy vấn WHERE created_at >= :from chỉ **không đọc** dữ liệu cũ trong truy vấn đó. Nó không xóa dữ liệu cũ ở nguồn, cache, index hoặc backup. Nếu chính sách retention yêu cầu xóa sau mốc hợp lệ, phải có hành động xóa/giảm dữ liệu riêng.

### 27.2. Retention theo mục đích

| Tài sản | Mục đích minh họa | Cần quyết định |
|---|---|---|
| Orders nguồn | Giao dịch, hỗ trợ, nghĩa vụ chứng từ | Trường nào cần giữ, mốc nào, ngoại lệ gì |
| Support view/cache | Xử lý ticket | TTL và thu hồi sau khi đóng ticket |
| Event status | Đồng bộ workflow | Broker retention, replay, DLQ |
| Analytics summary | Báo cáo vận hành | Lưu báo cáo bao lâu, quyền và công bố |
| Export cho đối tác | Thực hiện giao hàng | Hạn dùng, nghĩa vụ xóa/hoàn trả |
| Log/trace | Chẩn đoán lỗi | Metadata tối thiểu, thời hạn và quyền |
| Dev/test | Kiểm thử | Synthetic hoặc bản đã biến đổi, xóa artifacts |
| Backup | Phục hồi | Rotation, quyền restore và tái áp deletion |

### 27.3. Legal hold và dữ liệu bắt buộc giữ

Nếu một trường cần giữ theo nghĩa vụ hợp lệ, không được filter và xóa mù quáng tại source. Có thể giữ trong archive có quyền, chỉ cho luồng nghiệp vụ khác thấy projection tối thiểu. Hold phải có scope, thẩm quyền và rà soát riêng.

### 27.4. Xử lý yêu cầu xóa ở downstream

Khi có yêu cầu xử lý dữ liệu hợp lệ, cần tìm nơi dữ liệu đã đi qua **trước khi bổ sung filter**: data lake, cache, BI, index, mail, export, DLQ, ticket, APM, backup và đối tác. Policy mới không tự xóa bản sao cũ.

### 27.5. Restore từ backup

Sau restore, phải kiểm tra quyền, label, retention và trạng thái xóa hiện hành trước khi dữ liệu khôi phục được sử dụng. Với backup bất biến, áp lịch quay vòng và tái xử lý khi restore theo nghĩa vụ thực tế; không khẳng định xóa ngay nếu chưa được xác minh.

## 28. Data inventory và lineage cho các điểm lọc

Để chứng minh minimization, cần biết dữ liệu **đến từ đâu, bị lọc ở đâu, trường nào được đưa tiếp, ai nhận và các bản sao nào tồn tại**.

### 28.1. Ghi metadata về transform

~~~yaml
pipeline_id: delivery-analytics-daily
run_ref: RUN-SYNTHETIC-2048
source_asset: orders.delivery_contact
source_label: CONFIDENTIAL

filters:
  - verified_tenant_scope
  - approved_time_window
  - approved_delivery_status

projection:
  kept:
    - promised_at
    - delivered_at
    - delivery_region
  omitted:
    - recipient_name
    - recipient_phone
    - shipping_address
    - payment_secret

transform:
  - derive_late_flag
  - aggregate_daily

output:
  asset_id: analytics.delivery_daily_summary
  label_state: pending_output_review
  recipient_scope: approved_operations_analytics

governance:
  purpose: delivery_performance_reporting
  policy_version: "example-v1"
  retention_policy_ref: APPROVED-ANALYTICS-RETENTION
  review_triggers:
    - new_source_field
    - change_in_time_granularity
    - new_joins
    - external_publication_request
~~~

Nhãn nguồn và output là giả định; **label_state: pending_output_review** thể hiện chưa kết luận báo cáo được hạ nhãn/công bố.

### 28.2. Quan sát hiệu quả filter mà không log dữ liệu gốc

Có thể ghi số dòng vào/ra, byte count, filter policy version, output schema ID, duration, job ID và trạng thái. Không cần ghi toàn bộ record bị loại để chứng minh filter đã chạy.

### 28.3. Lineage phải bao phủ điểm chia sẻ

Nếu một export phát tới đối tác hoặc báo cáo được tải xuống, bản copy có thể ở nơi khác ngoài hệ thống nguồn. Cần liên kết quyết định filter với **tài sản phát hành, người nhận, thời hạn và điều kiện xử lý**.

## 29. Kiểm thử bảo mật và tính đúng của filter sớm

Bộ test phải xem cả **kết quả trả ra** và **dữ liệu đã đi qua các điểm trung gian**.

| Test case | Kết quả mong đợi |
|---|---|
| Client đổi tenant_id sang tenant khác | Không truy cập bản ghi khác tenant |
| Người giao vận đổi operator_id | Backend không tin, chỉ lấy assignment đã xác minh |
| User request tất cả fields | Chỉ trả field allowlist cho tác vụ |
| Trường payment_secret mới thêm vào schema | Không tự xuất qua API/export |
| Query với FROM/TO quá rộng | Bị giới hạn hoặc yêu cầu quyền riêng |
| LIMIT lớn bất thường | Backend giới hạn theo policy, không thay quyền |
| Pagination sau khi quyền bị thu hồi | Trang tiếp theo bị từ chối/giảm scope |
| Report dùng group nhỏ | Không tự công bố khi chưa đánh giá suy ngược |
| JOIN hai nguồn theo khóa nhận diện | Đánh giá nhãn và scope theo output |
| LEFT JOIN + filter trên bảng phải | Test bảo đảm không vô tình đổi semantics |
| Late event xuất hiện ngoài window | Xử lý theo policy lateness, không âm thầm mất |
| Status chuyển DELIVERED → CANCELLED | Kết quả aggregate được điều chỉnh đúng |
| GraphQL chọn field nhạy cảm | Field authorization vẫn áp dù query động |
| Search filter trên cột bị ẩn | Không suy dữ liệu trái quyền |
| Filter chạy sau log raw payload | Test phát hiện sentinel giả ở log/APM |
| Consumer chỉ cần status | Không nhận nguyên customer object |
| DLQ lưu event | Quyền/retention phù hợp và không chứa trường thừa |
| BFF lấy full record rồi bỏ trường | Kiểm tra ranh giới service-to-service |
| Policy/catalog không khả dụng | Không fallback trả raw |
| Cache có kết quả của role đặc quyền | Không phát cho role thấp |
| File export chứa hidden sheet | Kiểm tra nội dung và metadata thực |
| RAG retrieval cross-tenant | Không đưa tài liệu trái quyền vào model context |
| Parser/schema thay đổi | Filter và field allowlist được review/test |
| Test environment copy production | Không tự giảm label, ưu tiên synthetic |
| Backup restore | Tái áp xóa/quyền/retention trước khi dùng |
| Request hợp lệ cần chứng từ | Filter không làm mất bằng chứng bắt buộc |
| Bộ lọc theo thời gian lệch múi giờ | Test ranh giới UTC/local và interval |
| Filter được áp nhưng log in rows bị loại | Không để raw data qua observability |

### 29.1. Test với dữ liệu synthetic nhiều tenant

Tạo tenant A/B, merchant A/B và mã sentinel khác nhau để phát hiện khi trả nhầm. Các giá trị phải là **giả lập**, không chứa dữ liệu người dùng thật. Xác minh response, logs/traces, cache, export và event payload.

### 29.2. Test về semantics và độ bao phủ

Không chỉ assert “không có dữ liệu tenant B” mà còn assert **đủ đơn hợp lệ** của tenant A, đúng cửa sổ thời gian, đúng trạng thái và đủ field cho nhiệm vụ. Dùng dataset test có các trường hợp null, late, cancelled, duplicate, concurrent update và record vừa mất assignment.

### 29.3. Negative tests

- Không truyền purpose hoặc verified scope → từ chối.
- Client thêm include_all=true hoặc debug=true → không mở dữ liệu.
- Không đọc được metadata phân loại quan trọng → không coi Public.
- Thêm field lạ trong JSON/output → chặn từ serializer/projection.
- Gửi sort/filter trên field không được phép → không suy ngược.
- Backend lỗi trong quá trình lọc → không tự chuyển sang SELECT *.
- Thay đổi policy version trong lúc batch chạy → xử lý theo consistency policy.

## 30. Đo lường và giám sát minimization trong production

Những chỉ số hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Rows scanned / rows returned | Kiểm tra mức giảm dữ liệu và query performance |
| Source fields fetched vs approved fields | Phát hiện overfetch |
| Raw payload bytes crossing boundaries | Đo giảm dữ liệu qua service/network |
| Number of output fields per API profile | Phát hiện schema drift |
| Cross-tenant denials | Theo dõi quyền bị từ chối và lỗi có thể xảy ra |
| Number of bulk exports | Kiểm tra nhu cầu và phạm vi sao chép |
| Number of unreviewed new columns | Nêu điểm mù classification |
| Number of raw event payloads in DLQ | Đo bản sao async và quyền/retention |
| Debug sensitive-field findings | Tìm rò trong log/APM |
| Report small-group suppression cases | Kiểm tra inference review |
| Late event reconciliation errors | Đo tính đúng stream filtering |
| Downstream copy inventory coverage | Đánh giá khả năng xóa/kiểm kê |
| Policy deployment drift | So sánh policy approved với enforcement thật |
| Records wrongly excluded in verified tests | Phát hiện under-filtering theo nghĩa bỏ thiếu dữ liệu |
| Unauthorized records/fields exposed | Phát hiện over-collection và vi phạm quyền |

Chỉ số về lượng dữ liệu **không thay báo cáo chất lượng và bảo mật**. Một pipeline đọc rất ít bytes nhưng trả sai quyền vẫn không đạt yêu cầu.

### 30.1. Kiểm tra drift

Khi thêm trường mới, nguồn mới, mục đích, consumer hay nhà cung cấp, cần rà soát filter. Một pipeline có thể chạy đúng cả năm nhưng **không còn tối thiểu** sau khi nghiệp vụ thay đổi.

### 30.2. Audit tối thiểu

Ghi asset reference, policy version, actor role, purpose, action, row/field scope và outcome ở mức cần thiết. Không ghi payload raw chỉ để chứng minh query đã lọc.

## 31. Xử lý sự cố filter đặt sai vị trí

Giả sử một BFF từng nhận toàn bộ hồ sơ khách rồi chỉ bỏ field nhạy cảm ở response. Sau một bản nâng cấp APM, toàn bộ object nhận từ downstream bị chụp vào trace và gửi đến nhà cung cấp ngoài.

Các bước xử lý:

1. **Dừng tiếp tục sao chép:** sửa policy ở service hoặc chặn auto-capture, không chỉ ẩn trên UI.
2. **Xác định đường dữ liệu:** source → service → BFF → APM → provider → archive.
3. **Khoanh vùng:** trường, tenant, time, số request, điểm nhận, quyền truy cập.
4. **Hạn chế truy cập:** thu hồi export/search hoặc giảm quyền ở kho nhận khi phù hợp.
5. **Đánh giá hậu quả:** C/I/A, khả năng liên kết, người nhận, nghĩa vụ liên quan.
6. **Khắc phục dữ liệu đã thu:** xóa/hạn chế/rotation ở provider, log, export, backup theo khả năng và yêu cầu thực tế.
7. **Phối hợp đầu mối thẩm quyền:** Security, Privacy/Legal, Data owner và custodian.
8. **Đổi kiến trúc:** BFF gọi source projection tối thiểu, không nhận raw ngoài nhiệm vụ.
9. **Kiểm thử hồi quy:** ranh giới service, APM, log, cache, file export và error.
10. **Đóng sự cố có bằng chứng:** nêu rõ dữ liệu đã xử lý và phần chưa xác minh.

**Chỉ bổ sung WHERE cho request mới không xóa trace cũ**. Cần quản lý bản sao đã tạo và nghĩa vụ xử lý sự cố phù hợp.

## 32. Các anti-pattern cần tránh

| Anti-pattern | Tác hại | Cách sửa |
|---|---|---|
| SELECT * rồi filter trong browser | Dữ liệu thừa đã rời server | Query scope và DTO tại backend |
| Lọc tenant sau khi serialize entity | Rò qua log/cache/response | Áp predicate trong truy vấn tin cậy |
| Chỉ dùng LIMIT 100 | 100 dòng vẫn có thể trái quyền | Tenant/purpose/field authorization trước |
| Dùng query param role để lọc | Client giả quyền | Verified identity và assignment |
| Filter theo status nhưng không theo tenant | Cross-tenant leakage | Kết hợp record scope |
| Chỉ lọc theo tenant mà SELECT mọi cột | Overfetch secrets | Field projection allowlist |
| Copy raw trước rồi mới drop | Data lake/log tạo bản sao thừa | Giảm trước ranh giới khi có thể |
| Coi predicate pushdown là security | Optimizer không cấp quyền | PDP/PEP, RLS/authorization, test |
| Thay LEFT JOIN bằng filter WHERE tùy ý | Thay đổi kết quả nghiệp vụ | Test semantics join |
| Filter event chỉ ở consumer | Broker vẫn nhận full payload | Event projection ở producer |
| Chỉ dùng sampling | Mẫu còn lại chứa secrets | Field minimization độc lập |
| Cho filter/sort trên field bị ẩn | Suy dữ liệu qua truy vấn | Quyền operation-level |
| Chỉ lọc dữ liệu mới | Bản sao cũ chưa được xử lý | Inventory/lineage và lifecycle |
| Dùng hash ID và tự coi Public | Vẫn có linkability | Đánh giá output và tag nghĩa vụ |
| Coi aggregation là ẩn danh | Nhóm nhỏ hoặc query lặp | Inference review và hạn chế công bố |
| Dùng nhãn Internal cho test copy raw | Sai nội dung và quyền | Synthetic/biến đổi có đánh giá |
| Dùng retention theo label tự động | Giữ quá lâu/xóa sai căn cứ | Retention riêng theo purpose |
| Bật debug để ghi rows bị loại | Log hóa dữ liệu không cần | Chỉ thống kê, error code |
| RAG filter sau khi model đã nhận docs | Context đã tiết lộ tài liệu | ACL filter trước retrieval/context |
| Thiếu fail-safe khi policy service lỗi | Tự quay về truy vấn rộng | Deny/hold hoặc cache còn hiệu lực |
| Filter quá sớm làm mất event cần tính toán | Báo cáo sai, mất nghiệp vụ | Xác định semantics trước, test late updates |
| Quyền xem đồng nghĩa quyền export | Sao chép hàng loạt | Export scope và approval riêng |

## 33. Bài tập tình huống

### Tình huống A — Lọc dữ liệu ở frontend

Ứng dụng giao hàng lấy 20.000 đơn từ API, sau đó dùng JavaScript lọc 25 đơn của nhân viên đang đăng nhập. Giao diện chỉ hiện 25 đơn.

**Câu hỏi:** Vấn đề bảo mật ở đâu?

**Gợi ý:** API đã truyền dữ liệu vượt scope vào client. Thiết kế filter tenant/assignment ở source query và projection chỉ trường cần. Kiểm tra cache, log và endpoint export.

### Tình huống B — Báo cáo SQL đổi semantics

Một kỹ sư chuyển điều kiện assignment từ ON của LEFT JOIN sang WHERE để “lọc sớm”, khiến số đơn chưa có người nhận bị biến mất khỏi báo cáo.

**Câu hỏi:** Vì sao tối ưu này sai?

**Gợi ý:** WHERE trên trường bảng phải có thể loại các hàng null do LEFT JOIN tạo ra. Cần xác định mục tiêu báo cáo và test dữ liệu chưa assignment trước khi thay phép toán.

### Tình huống C — BFF lọc muộn

Backend-for-Frontend gọi service trả toàn customer object rồi bỏ phone và address trước khi gửi trình duyệt. Một công cụ APM mới được bật tự ghi method arguments.

**Câu hỏi:** Người dùng có thấy dữ liệu thừa không và vẫn có rủi ro gì?

**Gợi ý:** UI có thể không thấy nhưng APM/service đã nhận raw. Cần nguồn trả projection phù hợp và cấu hình tracing chỉ metadata; đánh giá bản sao APM.

### Tình huống D — Event rộng

Producer phát ORDER_STATUS_CHANGED kèm toàn bộ hồ sơ khách, trong khi hầu hết consumer chỉ cần order_ref và status.

**Câu hỏi:** Đặt filter ở đâu có lợi nhất?

**Gợi ý:** Tạo event schema tối thiểu tại producer; consumer vẫn kiểm tra scope. Không chỉ lọc sau khi broker đã nhận đầy đủ payload.

### Tình huống E — Search trên trường bị ẩn

Một hệ thống không cho nhân viên đọc internal_risk_score nhưng cho tìm order với filter risk_score > X.

**Câu hỏi:** Vì sao dữ liệu vẫn có thể lộ?

**Gợi ý:** Truy vấn lặp và count/order có thể suy giá trị. Cần quyền FILTER/SEARCH riêng, không chỉ ẩn field trong response.

### Tình huống F — Báo cáo aggregate nhóm một người

Data analyst bỏ tên và điện thoại rồi tạo tổng số đơn theo vùng rất nhỏ và thời gian cụ thể; một nhóm có một khách hàng.

**Câu hỏi:** Có thể gắn nhãn Public ngay không?

**Gợi ý:** Chưa. Cần kiểm tra linkability, nhóm nhỏ, người nhận, truy vấn lặp và quyết định phát hành; giữ nhãn nguồn riêng với report.

### Tình huống G — RAG lọc sau retrieval

Một bộ tìm kiếm ngữ nghĩa trả 20 tài liệu thuộc nhiều tenant; ứng dụng đưa cả 20 vào LLM rồi mới xóa citation của tenant khác khi hiển thị.

**Câu hỏi:** Filter cần áp lúc nào?

**Gợi ý:** ACL/tenant filter trước khi đưa tài liệu vào context, xác minh từng tài liệu tại nguồn. Xóa citation sau inference không thu hồi dữ liệu đã gửi model.

### Tình huống H — Filter thời gian làm mất đơn

Pipeline chỉ đọc event có event_time trong hôm nay; sự kiện giao hàng hôm qua tới muộn hai giờ không được tính vào báo cáo ngày hôm qua.

**Câu hỏi:** Cần thay đổi thiết kế nào?

**Gợi ý:** Xác định event time vs ingestion/processing time, watermark/late-arrival policy, update aggregate và test trường hợp trễ. Không chọn filter theo ngày chỉ vì query nhanh.

### Tình huống I — Đã lọc dữ liệu mới nhưng dữ liệu cũ vẫn tồn tại

Đội vận hành sửa ETL để không sao địa chỉ vào BI. Tuy nhiên warehouse vẫn chứa các bảng cũ và backup trước khi sửa.

**Câu hỏi:** Đã hoàn tất minimization chưa?

**Gợi ý:** Chưa đối với bản sao hiện hữu. Cần inventory, lineage, retention, cleanup/migration, kiểm tra backup và quyền để xử lý dữ liệu không còn cần theo nghĩa vụ áp dụng.

### Tình huống J — Xuất hàng loạt

Một nhân viên có quyền xem đơn riêng lẻ được phép gọi API 10.000 lần để tải dữ liệu vào CSV.

**Câu hỏi:** Giới hạn mỗi request có đủ không?

**Gợi ý:** Không. Cần entitlement cho bulk/export, rate/quota, purpose, row/field scope, audit và retention. Rate limit không thay quyền.

### Tình huống K — Data lake raw do ELT

Một nhóm muốn dùng ELT để lưu tất cả raw events trong một data lake, với lý do “sau này có thể hữu ích”.

**Câu hỏi:** Những câu hỏi nào cần trả lời trước?

**Gợi ý:** Purpose, necessity, quyền, loại/nhãn dữ liệu, raw copy có thực sự bắt buộc, nơi lưu, nhà cung cấp, retention/xóa, bảo vệ log và bản sao. Có thể tách luồng archive bắt buộc với dataset analytics tối thiểu.

### Tình huống L — Filter sai làm mất kiểm toán

Một hệ thống bỏ toàn bộ sự kiện cập nhật trạng thái không thành công để giảm dữ liệu, nhưng audit nghiệp vụ cần chứng minh các lần thay đổi bị từ chối.

**Câu hỏi:** Làm thế nào vừa minimization vừa bảo toàn trách nhiệm giải trình?

**Gợi ý:** Tách audit event tối thiểu theo schema (actor ref, operation, status, reason code, time) khỏi raw request payload. Không bỏ bằng chứng cần thiết và không log dữ liệu không cần.

## 34. Checklist triển khai filter sớm

- [ ] Xác định purpose, actor/consumer, recipient và output contract cho từng luồng.
- [ ] Có inventory, classification label, C/I/A và field category liên quan.
- [ ] Có record/tenant/assignment scope được xác minh ở server.
- [ ] Mọi query nhạy cảm có WHERE đúng scope và projection trường cần.
- [ ] Không dùng SELECT * mặc định cho API/export.
- [ ] Không dùng LIMIT thay authorization và data minimization.
- [ ] Không tin role/tenant/purpose do client tự khai.
- [ ] Có quyền riêng cho SEARCH, FILTER, SORT, AGGREGATE, EXPORT và UPDATE.
- [ ] Chọn vị trí filter gần nguồn, trước trust boundary nếu khả thi.
- [ ] Kiểm tra query plan, partition pruning và projection pushdown khi cần tối ưu.
- [ ] Không đồng nhất query optimization với cơ chế bảo mật.
- [ ] Test outer join, window, aggregate và semantics khi đổi vị trí filter.
- [ ] Xử lý late events, retry, idempotency và time-zone boundaries.
- [ ] Có pagination/cursor ổn định và kiểm tra scope ở mọi trang.
- [ ] Không phát full event payload khi consumer chỉ cần vài trường.
- [ ] Producer, broker, DLQ và replay có policy phù hợp.
- [ ] Search index chỉ chứa trường cần và có quyền query/result.
- [ ] BI có review khả năng suy ngược nhóm nhỏ, drill-down và export.
- [ ] RAG/retrieval kiểm tra quyền trước khi đưa tài liệu vào model context.
- [ ] Logs/traces/APM không chứa raw data bị loại ở output.
- [ ] Cache theo scope/policy và được thu hồi khi quyền thay đổi.
- [ ] Policy-as-code có owner, version, review và enforcement tests.
- [ ] Field mới mặc định unknown/deny, không tự phát hành.
- [ ] Không tự hạ nhãn dữ liệu gốc vì đã tạo output lọc/tổng hợp.
- [ ] Mọi bản sao raw/derived có lineage, quyền, retention và cơ chế xóa.
- [ ] Backup/restore có quy trình tái áp retention và deletion state.
- [ ] Test/dev ưu tiên synthetic hoặc dữ liệu đã biến đổi có bằng chứng.
- [ ] Có kiểm thử over-collection **và** under-inclusion.
- [ ] Có test cross-tenant, schema drift, search inference, bulk export và logging.
- [ ] Có monitoring về rows/columns/bytes và policy drift, không log dữ liệu gốc.
- [ ] Có quy trình sự cố khi phát hiện filtering bị bỏ qua hoặc chạy quá muộn.

---

**Điểm cần ghi nhớ:** **Filter sớm** nghĩa là quyết định **đúng bản ghi, đúng trường, đúng thời gian và đúng mục đích** rồi giảm dữ liệu **ngay tại nguồn hoặc trước ranh giới tin cậy**. Nó giúp tránh xử lý và tạo bản sao thông tin không cần thiết, nhưng chỉ hiệu quả khi đi cùng **authorization cấp bản ghi/trường, label, field projection, masking, kiểm thử tính đúng và kiểm soát downstream**. WHERE, predicate pushdown và LIMIT không tự bảo đảm bảo mật; aggregation không tự tạo dữ liệu vô danh; filter ở client không thu hồi dữ liệu đã truyền. Dữ liệu chưa cần đưa đi thì không đưa, còn dữ liệu đã tồn tại ở log, cache, file, BI, backup và đối tác phải tiếp tục được quản trị bằng **retention, xóa và lineage**.
