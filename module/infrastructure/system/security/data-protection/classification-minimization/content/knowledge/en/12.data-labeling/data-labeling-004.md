# Label propagation — Lan truyền nhãn phân loại dữ liệu

## 1. Label propagation là gì?

**Label propagation** (lan truyền nhãn) là quá trình **mang theo, kế thừa, kết hợp và cập nhật nhãn phân loại** khi dữ liệu được sao chép, truy vấn, biến đổi, truyền giữa các dịch vụ, đưa vào báo cáo, lưu bản sao hoặc tạo sản phẩm dữ liệu mới. Mục tiêu là bảo đảm dữ liệu vẫn được **bảo vệ đúng mức** ngay cả khi rời khỏi nơi đầu tiên được gắn nhãn.

Trong module về **phân loại và tối thiểu hóa dữ liệu**, nhãn là một thành phần của chính sách quản trị, không chỉ là một dòng chú thích trong database. Hệ thống cần biết dữ liệu đang ở đâu, được dùng cho mục đích gì, ai nhận, giữ đến khi nào và phải áp dụng masking, mã hóa hoặc xóa ở những vị trí nào.

Ví dụ, trường `customers.email` mang nhãn `Restricted` trong database khách hàng. Một pipeline gửi toàn bộ bảng sang warehouse rồi tạo bảng `customer_segments`. Nếu bảng mới không kế thừa thông tin phân loại, người dùng BI có thể được cấp quyền xem email dù trước đó không có quyền truy cập trường nguồn.

Ngược lại, một báo cáo tổng hợp doanh thu **không chứa thông tin khách hàng** có thể không cần nhãn của mọi trường nguồn nếu quá trình biến đổi được đánh giá và chứng minh rằng đầu ra không cho phép suy luận ra thông tin nhạy cảm. Vì vậy, label propagation không chỉ có một câu lệnh “sao chép nhãn của bảng gốc”: nó cần quy tắc về **nguồn, phép biến đổi, ngữ cảnh và mức bảo vệ kết quả**.

**Phân biệt thuật ngữ:** trong học máy, “label propagation” còn có thể chỉ thuật toán bán giám sát lan truyền nhãn qua đồ thị điểm dữ liệu. Bài này nói về **lan truyền nhãn bảo mật/quản trị dữ liệu**, không phải thuật toán dự đoán lớp trong machine learning.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả các loại nhãn và thành phần metadata cần đi theo dữ liệu trong một hệ thống đa dịch vụ.
2. Thiết kế quy tắc lan truyền nhãn qua `SELECT`, `JOIN`, `UNION`, lọc, aggregation, masking, tokenization và xuất dữ liệu.
3. Phân biệt **kế thừa bảo vệ**, **nâng nhãn theo ngữ cảnh** và **hạ nhãn có thẩm định**.
4. Kết nối nhãn với data lineage, mục đích xử lý, bên nhận, địa điểm lưu và retention.
5. Thiết kế các điểm thực thi trong database, ETL, stream/event, API, object storage và hệ thống AI.
6. Kiểm thử các trường hợp mất nhãn khi schema thay đổi, backup/restore, export, log hoặc chuyển sang nhà cung cấp khác.
7. Xử lý nhãn chưa xác định, ngoại lệ và bất đồng giữa nguồn/đích mà không mặc định cho phép chia sẻ.

## 2. Nhãn có những thành phần nào?

Một nhãn tối giản có thể là `Confidential`, nhưng quản trị đầy đủ thường cần thêm **ngữ cảnh**.

| Thành phần metadata | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Classification level** | Dữ liệu cần bảo vệ mạnh tới mức nào? | `Internal`, `Confidential`, `Restricted` |
| **Category/tag** | Đây là loại dữ liệu gì? | `personal_contact`, `contract_terms`, `payment_reference` |
| **Purpose constraint** | Dữ liệu được dùng cho mục đích nào? | `order_fulfillment`, `transaction_notice` |
| **Recipient/share constraint** | Ai có thể nhận hoặc đọc? | Dịch vụ giao vận được duyệt, nhóm hợp đồng |
| **Owner/steward** | Ai chịu trách nhiệm về quyết định nhãn? | Customer Data Owner |
| **Source/lineage** | Nhãn từ nguồn và phép biến đổi nào? | `commerce.customers.email` → `support_view` |
| **Retention reference** | Khi nào xử lý/xóa theo chính sách? | `policies/customer-contact-retention` |
| **Confidence/evidence** | Nhãn đã xác minh hay do máy suy luận? | `confirmed`, `inferred`, `needs_review` |
| **Policy version** | Nhãn được quyết định theo phiên bản nào? | `classification-policy-v3` |
| **Location** | Tài nguyên nào đang giữ bản sao? | DB, object store, queue, SaaS, backup |

Phân biệt rõ **classification label** với **policy constraints**. Mức `Confidential` không tự bao hàm mọi quy tắc về mục đích, vùng lưu, nhà cung cấp hay thời hạn. Các thuộc tính này cần mô tả và được đánh giá riêng; một nhãn mức độ thấp không đồng nghĩa dữ liệu được phép dùng cho bất cứ mục đích nào.

### 2.1. Nhãn và nhãn hiển thị

Một số hệ thống cho phép gắn nhãn trên UI hoặc ở metadata của object. Đây là tín hiệu hữu ích, nhưng chưa đủ:

- `document.classification = "confidential"` giúp người dùng và dịch vụ nhìn thấy mức nhạy cảm.
- **Policy enforcement** mới quyết định ai có quyền tải, đọc, xuất hoặc chỉnh sửa tài liệu.
- **Audit** mới ghi được hành động nào diễn ra và có khớp mục đích được phép hay không.
- **Lineage** mới chỉ ra báo cáo hoặc bản sao nào phải kế thừa thông tin bảo vệ.

Không coi metadata string là kiểm soát bảo mật nếu API hoặc warehouse bỏ qua nó.

## 3. Mô hình mức nhãn và quy tắc kết hợp

Một mô hình thường gặp dùng bốn cấp độ bảo vệ:

~~~text
Public < Internal < Confidential < Restricted
~~~

Đây là **thứ tự bảo vệ tham khảo**, không phải bảng phân loại bắt buộc của mọi tổ chức. Khi một kết quả chứa nhiều thành phần có nhãn khác nhau, chính sách bảo vệ mặc định có thể lấy **mức cao nhất** (*maximum/join trong chuỗi mức*):

~~~text
effective_level = max(level(input_1), level(input_2), ...)
~~~

Ví dụ:

- `Internal + Confidential → Confidential`.
- `Confidential + Restricted → Restricted`.
- Một bảng gồm trường Public, Internal và Restricted có thể cần mức bảo vệ **cấp bảng là Restricted** để bảo vệ khi cấp quyền đọc cả bảng.

Nhưng **quy tắc max chỉ phù hợp với trục mức độ nhạy cảm có thứ tự**. Các tag về loại dữ liệu, quyền, nghĩa vụ, hạn sử dụng và mục đích thường không nằm trên cùng một thang:

- `personal_contact` và `trade_secret` là **hai loại dữ liệu**, không có nghĩa một loại “cao hơn” loại kia.
- Mục đích `order_delivery` và `fraud_prevention` không thể cộng thành một sự cho phép mới.
- Hai nguồn có danh sách người nhận được phép khác nhau thì không thể mặc định lấy **hợp** hai danh sách để mở rộng chia sẻ.
- Hai chính sách retention khác nhau cần đánh giá nghĩa vụ và tập dữ liệu đầu ra; không tự chọn giá trị lớn hơn hoặc nhỏ hơn chỉ dựa trên tên nhãn.

Một cách biểu diễn có thể sử dụng:

~~~text
classification = (level, categories, purpose_constraints,
                  recipient_constraints, retention_ref, lineage)

combine_level(inputs)       = max(inputs.level)
combine_categories(inputs)  = union(inputs.categories)
combine_permissions(inputs) = policy_review_required
combine_retention(inputs)   = lifecycle_review_required
~~~

`combine_permissions` không nhất thiết là phép giao đơn giản trong mọi tình huống: có thể có các cơ sở xử lý và điều kiện riêng cho hoạt động tạo đầu ra. Mục tiêu là **không tự động mở rộng** quyền chỉ vì hai tập dữ liệu được nối hoặc sao chép.

## 4. Đơn vị lan truyền nhãn: asset, bảng, cột, dòng, thông điệp

Nhãn có thể được gắn ở nhiều độ chi tiết:

| Đơn vị | Cách gắn nhãn | Ưu điểm | Rủi ro khi chỉ dùng đơn vị này |
|---|---|---|---|
| **Kho/asset** | Cả database, bucket hoặc storage account | Có chính sách mặc định cho toàn bộ vùng lưu | Không phân biệt trường, file hoặc dataset khác nhãn |
| **Dataset/bảng** | `commerce.orders = Confidential` | Dễ theo dõi owner và luồng ETL | Một cột Restricted có thể bị xử lý quá lỏng |
| **Cột/trường** | `customers.email = Restricted` | Hỗ trợ masking/projection và DLP | JOIN/lookup có thể tạo độ nhạy cảm mới |
| **Dòng/bản ghi** | Theo tenant, loại hợp đồng hoặc vụ việc | Giới hạn đối tượng được đọc | Tốn công quản lý lineage và quyền theo bản ghi |
| **Object/file** | Nhãn trên PDF, CSV, ảnh, object storage | Phù hợp export, dữ liệu phi cấu trúc | Metadata file có thể mất khi tải xuống/chuyển định dạng |
| **Event/message** | Nhãn trên payload/topic/field | Theo dõi truyền giữa dịch vụ | Header không được consumer hiểu hoặc bị mất |
| **Span/đoạn chat** | Nhãn cho vùng nhạy cảm của hội thoại | Cho masking chính xác | Nhãn cấp thread phải bảo vệ khi nhiều span được kết hợp |
| **Derived dataset/model artifact** | Nhãn trên report, index, embedding | Bao phủ dữ liệu phái sinh | Dễ đánh giá thấp khả năng tái nhận dạng |

**Chính sách kế thừa mặc định:** vùng chứa được bảo vệ đủ mạnh cho dữ liệu nhạy cảm nhất mà vùng đó chứa hoặc cho phép truy cập, trừ khi có phân vùng và biện pháp kiểm soát thực tế. Một file đã được đánh giá không còn trường nhạy cảm vẫn có thể mang nhãn riêng thấp hơn nhưng phải có bằng chứng.

### 4.1. Quy tắc tăng mức

Nếu một bảng `Internal` sau khi JOIN với bảng tra cứu tạo thành hồ sơ khách hàng có khả năng nhận diện, kết quả có thể cần nhãn `Confidential` hoặc `Restricted` tùy ngữ cảnh. **Không được chỉ lấy mức của một cột được hiển thị** mà bỏ qua việc đầu ra có thể tiết lộ thông tin qua điều kiện lọc, thứ tự, số lượng hoặc mối liên hệ.

## 5. Quy tắc propagation cho những phép biến đổi phổ biến

### 5.1. Copy, replica, backup và export nguyên vẹn

Khi dữ liệu được **sao chép mà không thay đổi nội dung**, bản sao phải nhận mức phân loại và những ràng buộc quản trị tương ứng của nguồn, đồng thời ghi lại vị trí và người nhận mới:

~~~text
Source: commerce.customers.email
Label:  Restricted
Copy:   backup-objects/customers-snapshot
Label:  Restricted  (mặc định kế thừa)
~~~

Mã hóa file export hoặc backup không tự làm giảm mức nhạy cảm: bên có quyền giải mã có thể thấy nội dung gốc. Cần áp quyền, mã hóa, quản lý khóa, retention và kiểm soát restore.

### 5.2. Projection — chỉ lấy một số cột

Khi `SELECT` chỉ chọn các trường được phép, nhãn đầu ra được tính theo **các trường thực sự đóng góp thông tin vào kết quả** và ngữ cảnh truy vấn.

Ví dụ:

~~~sql
SELECT order_id, status, order_total
FROM commerce.orders
WHERE tenant_id = :authenticated_tenant_id;
~~~

Nếu không trả `delivery_address`, bảng kết quả không nhất thiết phải kế thừa mức Restricted của riêng cột địa chỉ. Tuy nhiên, `order_id`, `status`, `order_total` và điều kiện lọc vẫn có thể tiết lộ lịch sử giao dịch cá nhân; cần đánh giá mức nhãn của **kết quả thực tế**.

Ngoài danh sách cột đầu ra, **predicate, JOIN key, nhóm và thứ tự** cũng có thể tạo suy luận. Một câu truy vấn `COUNT(*) WHERE sensitive_condition` không trở thành vô hại chỉ vì không xuất cột nhạy cảm.

### 5.3. Filter — giảm số dòng

Lọc một số dòng không mặc định làm giảm mức nhạy cảm. Dữ liệu của **một khách hàng cụ thể** vẫn có thể là Restricted; đôi khi ít dòng còn khiến việc nhận diện dễ hơn.

| Biến đổi | Ví dụ | Quy tắc bảo vệ |
|---|---|---|
| Chỉ lấy đơn của một tenant | `WHERE tenant_id = ...` | Giữ nhãn dữ liệu; kiểm tra quyền tenant |
| Chỉ lấy đơn chưa giao | `WHERE status = 'PENDING'` | Không hạ nhãn vì tập kết quả nhỏ hơn |
| Chỉ xuất trường được phép | `SELECT order_id, status` | Đánh giá lại đầu ra và khả năng nối/tra cứu |
| Loại hẳn nội dung mật khỏi kết quả | Projection có kiểm chứng | Có thể đề xuất nhãn thấp hơn sau review phù hợp |

### 5.4. JOIN — kết hợp dữ liệu

JOIN có thể nâng nhãn do **tái liên kết định danh** hoặc suy luận:

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_total,
    o.placed_at
FROM commerce.customers AS c
JOIN commerce.orders AS o
  ON o.customer_id = c.customer_id;
~~~

Nếu bảng giao dịch ban đầu chỉ có mã khách hàng, bảng JOIN chứa tên thật cùng lịch sử chi tiêu có thể yêu cầu mức bảo vệ cao hơn. Chính sách không chỉ lấy mức cao nhất từng nguồn mà cần **xem xét rủi ro tổ hợp**.

### 5.5. UNION và ghép nguồn

`UNION ALL` thường gom bản ghi từ nhiều nguồn. Nếu các nguồn có mức khác nhau, nhãn bảo vệ toàn bộ kết quả ít nhất phải đủ cho **dòng nhạy cảm nhất**, trừ khi hệ thống quản lý quyền theo dòng và chứng minh phân tách an toàn.

Nếu các nguồn có mục đích được phép khác nhau, việc gộp không tự tạo một mục đích chung hợp lệ. Phải rà soát điều kiện xử lý và phạm vi dữ liệu được chuyển vào tập đích.

### 5.6. Tổng hợp và thống kê

Aggregation có thể giảm khả năng nhận diện nếu chỉ xuất thống kê phù hợp, nhưng **không tự động làm dữ liệu vô danh**:

- Nhóm quá nhỏ có thể cho phép suy ra thông tin của một người.
- Nhiều truy vấn gần giống nhau có thể được trừ để tìm giá trị riêng lẻ.
- Khu vực quá hẹp hoặc thời điểm quá chính xác có thể liên kết với dữ liệu công khai.
- Metadata và khóa nối trong bảng trung gian vẫn có thể chứa thông tin mật.

Một view có thể xuất tháng, vùng rộng, số đơn, tổng doanh thu; cần chính sách kiểm tra **nhóm nhỏ, truy vấn chênh lệch và khả năng liên kết** trước khi hạ nhãn.

### 5.7. Masking và redaction

Che một phần số điện thoại hoặc loại nội dung bí mật có thể tạo đầu ra cần ít quyền hơn, nhưng phải xét:

- Có còn đủ ký tự để đối chiếu một người?
- Người nhận có thể truy vấn nhiều lần để suy ra phần bị che không?
- Dữ liệu gốc còn trong network response, log, cache hoặc file export không?
- Việc che diễn ra **trước khi rời ranh giới tin cậy** hay chỉ che trên giao diện?

**Masking ở UI không hạ nhãn payload backend** nếu backend đã trả bản rõ. Đầu ra che và dữ liệu gốc cần được quản lý như các tài sản khác nhau.

### 5.8. Hashing, tokenization, encryption

| Biến đổi | Mức nhạy cảm tự giảm không? | Lý do |
|---|---|---|
| TLS/mã hóa lưu trữ | **Không tự động** | Có điểm giải mã và quyền đọc bản rõ |
| Hash email không có salt/không đủ thiết kế | **Không tự động** | Có nguy cơ đoán hoặc nối qua từ điển |
| Token hóa có bảng ánh xạ | **Không tự động** | Có thể tra về giá trị gốc, khóa/token có tính liên kết |
| Pseudonymization | **Không tự động** | Dữ liệu vẫn có thể tái nhận dạng theo điều kiện |
| Loại bỏ trường, tổng hợp được đánh giá | **Có thể đề xuất giảm** | Cần chứng minh đầu ra còn rủi ro nào |
| Dữ liệu giả lập/tổng hợp không tái hiện cá nhân | **Có thể đánh giá riêng** | Cần kiểm tra nguồn, phương pháp sinh và rò rỉ mẫu |

### 5.9. Mô hình/AI và dữ liệu phái sinh

Khi tài liệu Confidential được đưa vào RAG, summarizer hoặc quy trình huấn luyện, nhãn phải được xem xét ở **prompt, đoạn trích, embedding, vector index, model output, logs và artifacts**. Một embedding không chứa câu gốc dưới dạng dễ đọc vẫn có thể mang thông tin về nguồn; không coi nó là Public chỉ vì không thể đọc trực tiếp.

Bản tóm tắt bỏ số điện thoại có thể ít nhạy cảm hơn hội thoại gốc, nhưng phải đánh giá: nó có nêu tên, mã đơn, đặc điểm riêng hoặc thông tin có thể nối khác không? Output kiểm tra đúng mục đích và quyền mới được chia sẻ.

## 6. Mô hình lineage để lan truyền nhãn

**Data lineage** mô tả dữ liệu đến từ đâu, đi qua phép biến đổi nào và kết thúc ở đâu. Đó là nền tảng để tính nhãn, tìm bản sao và xác định nơi cần xóa.

~~~mermaid
flowchart LR
    A[("Customers DB<br/>email: Restricted")] --> E["ETL projection<br/>loại cột không cần"]
    B[("Orders DB<br/>customer_id: Confidential")] --> E
    E --> S[("Staging<br/>bảo vệ theo nguồn")]
    S --> R["Aggregate + kiểm tra<br/>rủi ro suy luận"]
    R --> W[("Revenue report<br/>nhãn sau review")]
    A --> C[("Backup<br/>Restricted")]
    A --> N["Notification event<br/>trường tối thiểu"]
    N --> P["Email provider<br/>recipient review"]
    S -. "audit lineage" .-> L["Label registry<br/>policy + evidence"]
    W -. "review record" .-> L
~~~

Mỗi cạnh nên có thông tin:

- `flow_id`, `source_asset`, `destination_asset`, `transformation_id`.
- Danh sách cột/loại dữ liệu **đã dùng** và cột **đã xuất**.
- Mục đích, bên nhận, chủ sở hữu và phạm vi bản ghi.
- Phân loại nguồn, phân loại đầu ra, lý do nâng/hạ nhãn.
- Vị trí lưu/xử lý, thời gian tạo và phiên bản chính sách.
- Retention, trigger xóa và trạng thái xác minh.

Nếu thiếu một cạnh (ví dụ có dữ liệu từ nguồn ngoài chưa ghi danh mục), không thể khẳng định nhãn kết quả đã đầy đủ.

### 6.1. Ví dụ metadata một luồng

~~~yaml
flow_id: orders-to-monthly-revenue
source_assets:
  - commerce.orders
  - commerce.customer_regions
transformation:
  id: monthly-revenue-aggregate
  kind: group_by_and_sum
  output_fields: [month, broad_region, order_count, revenue_total]
destination:
  asset_id: analytics.monthly_revenue
  location_ref: warehouse.reporting
  recipient_ref: finance-analytics
purpose: approved_financial_reporting
classification:
  source_levels: [confidential, restricted]
  output_provisional_level: confidential
  output_status: needs_inference_review
  basis: aggregated_without_direct_identifiers
constraints:
  output_schema_allowlist: required
  group_size_review: required
  recipient_access_review: required
  onward_transfer: approval_required
lifecycle:
  retention_ref: policies/monthly-revenue
lineage:
  source_contract_refs: [orders-v3, customer-regions-v2]
  policy_version: classification-policy-v3
  reviewed_by: null
~~~

Đây là **mẫu mô tả**, không phải cấu hình chạy của công cụ cụ thể. Trường `needs_inference_review` nghĩa là chưa được tự hạ nhãn sang Internal/Public. Cần xác minh thực tế đầu ra và khả năng suy luận.

## 7. Thuật toán lan truyền nhãn trong pipeline

Một pipeline có thể xem xét ba thao tác riêng:

1. **Collect:** lấy nhãn và ràng buộc từ các nguồn thực sự ảnh hưởng đầu ra.
2. **Transform:** áp các quy tắc của phép biến đổi, đánh giá nội dung kết quả và rủi ro mới.
3. **Decide:** tính mức bảo vệ tạm, thực hiện các bước review cần thiết, áp chính sách tại đích.

Giả mã:

~~~text
function propagateLabels(inputs, transform, destination, purpose):
    requireKnownAndAuthorizedSources(inputs, purpose)

    sourcePolicies = loadEffectivePolicies(inputs)
    provenance = buildColumnAndRecordLineage(inputs, transform)
    outputShape = inspectTransformSchema(transform)

    provisionalLevel = maxProtectionLevel(
        sourcePolicies.relevantTo(provenance)
    )

    categories = combineDataCategories(sourcePolicies, provenance)
    newRisks = analyzeJoinInferenceAndIdentifiability(
        transform, outputShape, categories
    )

    provisionalLevel = elevateIfNecessary(
        provisionalLevel, newRisks
    )

    if transform.claimsReducedSensitivity:
        requireVerifiedReductionEvidence(transform)
        requireAuthorizedDeclassificationDecision(
            transform, destination, purpose
        )
        finalLevel = approvedOutputLevel(transform)
    else:
        finalLevel = provisionalLevel

    requireRecipientAndPurposeAuthorization(
        destination, purpose, sourcePolicies, finalLevel
    )

    requireRetentionAndLocationReview(destination, sourcePolicies)

    saveLineageAndLabelDecision(
        inputs, destination, transform, finalLevel,
        purpose, provenance, evidence, policyVersion
    )

    enforceDestinationControls(destination, finalLevel)
    return finalLevel
~~~

Đây là thuật toán khái niệm, không đảm bảo đầy đủ tự động. `provisionalLevel` là mức thận trọng ban đầu; nếu nhãn đầu vào thiếu hoặc bằng chứng không đáng tin cậy thì cần chính sách `needs_review` hoặc bảo vệ cao hơn, không gán mặc định `Public`.

### 7.1. Xử lý nhãn thiếu hoặc xung đột

| Tình huống | Phản ứng an toàn |
|---|---|
| Một source thiếu label | Gắn `unknown/needs_review`; tạm giới hạn chia sẻ, yêu cầu owner xác minh |
| Hai nguồn gắn nhãn khác nhau cho cùng một đối tượng | Giữ mức bảo vệ đủ cao trong lúc đối chiếu |
| Source nói Confidential nhưng output detector phát hiện secret | Nâng bảo vệ, đánh dấu sự sai lệch, xem xét nhãn nguồn |
| Bản sao gửi tới đích không hỗ trợ metadata | Ghi nhãn trong registry/manifest đáng tin cậy, kiểm soát quyền tại đích |
| Pipeline không thu thập lineage đầy đủ | Đánh dấu lineage chưa được xác minh, hạn chế xuất rộng |
| Người dùng đề nghị hạ nhãn | Yêu cầu chứng cứ biến đổi, thẩm quyền duyệt, lý do và audit |
| Policy cập nhật phiên bản mới | Tái đánh giá các asset và luồng bị ảnh hưởng theo phạm vi có kế hoạch |

## 8. Thực thi label propagation ở các thành phần hệ thống

### 8.1. Database và SQL

Có thể lưu nhãn trong data catalog, bảng metadata hoặc chính sách riêng cho từng trường. **COMMENT trong database chỉ là metadata hiển thị**, không tự ép quyền đọc.

Ví dụ định nghĩa nguồn minh họa:

~~~sql
-- Nhãn minh họa được quản trị ngoài câu lệnh SQL này.
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(320),
    display_name VARCHAR(255)
);

COMMENT ON COLUMN customers.email
    IS 'classification=Restricted; category=personal_contact';
~~~

Muốn bảo vệ thực tế cần kiểm soát `GRANT`, role, row-level security, quyền view, mã hóa và API. Không cấp toàn bảng cho bên chỉ cần một cột; có thể tạo view chuyên biệt và xác minh quyền đọc bảng nguồn.

Ví dụ view cho nhiệm vụ không cần email:

~~~sql
CREATE VIEW customer_order_refs AS
SELECT customer_id, display_name
FROM customers;
~~~

View này không tự được phân loại Public: `customer_id` và `display_name` vẫn có thể giúp nhận diện một người. Nhãn đầu ra phải dựa trên khả năng truy cập và mục đích sử dụng thực tế.

### 8.2. ETL / batch

Khi pipeline tạo bảng mới, nên:

1. Truy xuất nhãn và chính sách của nguồn.
2. Ghi rõ mapping cột nguồn → cột đích.
3. Đánh giá điều kiện lọc, JOIN, nhóm, hàm biến đổi và trường đầu ra.
4. Đặt nhãn trước khi mở quyền cho người dùng hoặc job tiếp theo.
5. Ghi `lineage_version`, owner, điểm phát sinh và bằng chứng rà soát.
6. Dọn staging, file tạm và output thử nghiệm theo vòng đời của từng vị trí.

**Cấm mặc định rằng dữ liệu trong staging là Internal** chỉ vì staging phục vụ kỹ thuật. Nếu staging giữ email và địa chỉ chưa che, cần bảo vệ theo nội dung thật.

### 8.3. Event, queue và message broker

Một event chứa PII có thể mang metadata nhãn trong **envelope/header**, nhưng nhãn phải được kiểm soát tại consumer và có cơ chế đồng bộ với registry:

~~~json
{
  "eventId": "evt-10027",
  "eventType": "order.shipment.created",
  "purpose": "order_delivery",
  "classification": "restricted",
  "schemaVersion": 3,
  "payload": {
    "orderRef": "ORD-1042",
    "recipientContactRef": "contact-opaque-42"
  }
}
~~~

ID `recipientContactRef` có thể truy ngược về thông tin khách hàng: vẫn phải đánh giá rủi ro và quyền tra cứu. Trường `classification` do producer gắn không được consumer coi là **chứng thực độc lập** nếu producer không đáng tin cậy; cần schema contract, danh tính dịch vụ, kiểm tra quyền và chính sách nguồn đáng tin.

Consumer phải xử lý nhãn trên **payload**, kể cả khi header bị mất do bridge, retry hoặc dead-letter queue. DLQ có thể lưu lâu hơn queue chính và chứa cùng dữ liệu Restricted.

### 8.4. File, object storage và export

Có thể lưu metadata nhãn trong object tags, nhãn tài liệu hoặc một **manifest/sidecar** được kiểm soát. Tuy nhiên:

- Tải xuống CSV, đổi định dạng hay nén file có thể làm **mất metadata nhãn**.
- Đổi tên file hoặc chuyển bucket không thay đổi mức nhạy cảm.
- Nếu đích không hỗ trợ nhãn, cần policy enforcement tại hệ thống tạo export và registry ghi đích nhận, nội dung, mức bảo vệ và retention.
- File có thể chứa nhiều dataset; phải đánh giá mức nhạy cảm của **toàn bộ nội dung thực tế**.
- Link tải cần giới hạn người nhận, thời gian và quyền; tránh URL chia sẻ công khai không kiểm soát.

### 8.5. API và microservices

Không gửi cả entity rồi để bên nhận tự bỏ cột nhạy cảm. Thiết kế DTO/schema theo mục đích, áp lọc field và record trước khi serialize:

~~~text
function sendDeliveryEvent(actor, orderId, carrier):
    requireShipmentPermission(actor, orderId)
    requireApprovedRecipient(carrier, purpose="order_delivery")

    order = loadAuthorizedOrder(orderId, actor)
    payload = projectFieldsNeededForShipment(order)

    labels = deriveLabelsFromPayloadAndSource(payload)
    requireOutboundPolicy(carrier, labels, purpose="order_delivery")

    publishWithTrustedMetadata(carrier, payload, labels)
    auditWithoutPlaintext(actor, orderId, carrier, labels)
~~~

Nếu ứng dụng chỉ che nội dung trên UI nhưng API vẫn trả email, nhãn Restricted vẫn cần áp trên API response. Cũng không coi việc người dùng “đã đăng nhập” là quyền xem dữ liệu của mọi tenant.

### 8.6. SaaS và đối tác bên ngoài

Với bên nhận không dùng chung hệ thống nhãn, điều quan trọng là **giữ nguyên nghĩa vụ bảo vệ** qua data contract, điều kiện chia sẻ, kiểm soát truy cập thực tế và bằng chứng:

- Loại và trường dữ liệu được phép nhận.
- Mục đích và phạm vi sử dụng.
- Phân quyền, mã hóa, masking và hạn chế onward transfer.
- Địa điểm lưu/xử lý và nhà thầu phụ trong phạm vi cần xem xét.
- Chính sách giữ/xóa và xác nhận xử lý.
- Cơ chế thông báo thay đổi luồng hoặc sự cố.

Một hệ thống SaaS gắn nhãn “internal” cho tất cả file nhập **không có nghĩa** dữ liệu Confidential đã được hạ nhãn hợp lệ. Registry nguồn cần ghi lại nhãn, bên nhận và chính sách đã áp dụng.

## 9. Lan truyền ràng buộc mục đích, người nhận và retention

Thực thi đúng mức `Confidential` vẫn chưa đủ nếu dữ liệu được dùng cho mục đích mới mà không được đánh giá. Ví dụ dữ liệu được thu để **thực hiện đơn hàng** không tự được dùng cho **quảng cáo cá nhân hóa**.

Một mẫu policy ở mức metadata:

~~~yaml
asset_id: commerce.orders
classification:
  level: confidential
  categories: [transaction_data, indirect_identifier]
governance:
  owner: order-data-owner
  permitted_purposes: [order_fulfillment, approved_financial_reporting]
  approved_recipients: [order-service, finance-reporting-service]
  purpose_change_review: required
lineage:
  parent_assets: [commerce.order_events]
  transforms: [validated_ingestion]
lifecycle:
  retention_ref: policies/order-retention
  deletion_propagation: required
controls:
  tenant_scope_enforcement: required
  schema_allowlist: required
  encryption_in_transit: required
  logging: metadata_only
~~~

Khi biến đổi dữ liệu này thành một dataset mới:

- **Mức nhạy cảm** phải được kế thừa hoặc đánh giá lại dựa trên thông tin thực tế.
- **Mục đích** của đích phải nằm trong phạm vi đã được xem xét; không tự thêm quyền mới vì đầu ra vẫn dùng cùng trường.
- **Bên nhận** cần được phê duyệt theo mục đích, kể cả dịch vụ nội bộ hoặc nhà cung cấp mới.
- **Retention** cần được xác định theo dataset đầu ra và nghĩa vụ đang áp dụng; không tự cộng các thời hạn để giữ lâu hơn.
- **Xóa** phải được truyền tới các bản sao và sản phẩm phái sinh khi điều kiện xóa phù hợp xảy ra.
- **Địa điểm** phải được kiểm tra nếu di chuyển region/account/cloud hoặc chuyển sang đối tác.

Không thể dùng một biểu thức `max(level)` để giải quyết các quy tắc này. Nên lưu chúng thành các **thuộc tính chính sách riêng** và có bước phê duyệt khi chúng xung đột.

## 10. Hạ nhãn và thay đổi nhãn có kiểm soát

**Declassification** là quyết định giảm mức bảo vệ sau khi đánh giá bằng chứng rằng nội dung đầu ra có mức nhạy cảm thấp hơn theo chính sách. **Reclassification** là đánh giá lại nhãn do dữ liệu, ngữ cảnh, người nhận, quy định hoặc rủi ro thay đổi; có thể nâng hoặc hạ.

### 10.1. Quy trình đề nghị hạ nhãn

1. Xác định asset đầu ra, owner và mục đích dự kiến.
2. Truy dòng nguồn và biến đổi tạo đầu ra.
3. Chứng minh trường/mối liên hệ nhạy cảm nào đã được loại bỏ hoặc biến đổi.
4. Đánh giá nhóm nhỏ, khóa nối, khả năng suy luận từ các nguồn khác, quyền và metadata còn lại.
5. Xem nghĩa vụ theo mục đích, bên nhận và thỏa thuận.
6. Người có thẩm quyền phê duyệt nhãn mới và phạm vi áp dụng.
7. Ghi policy version, người duyệt, bằng chứng, thời điểm hiệu lực.
8. Kiểm tra enforcement ở kho dữ liệu và luồng xuất trước khi giảm quyền bảo vệ.
9. Định kỳ đánh giá lại nếu nội dung hoặc bối cảnh thay đổi.

Ví dụ:

| Đầu ra | Được phép tự hạ nhãn? | Hướng xử lý |
|---|---|---|
| CSV mã hóa chứa email và địa chỉ | Không | Giữ Restricted, kiểm soát người đọc và khóa |
| Bảng chỉ có hash email có thể đối chiếu | Không | Đánh giá liên kết, mục đích và khóa |
| Báo cáo tổng doanh thu theo vùng rất nhỏ | Không | Rủi ro suy luận, cần tổng hợp thêm |
| Báo cáo đã tổng hợp với ngưỡng và kiểm tra tái nhận dạng phù hợp | Có thể xem xét | Review và ghi bằng chứng, không mặc định Public |
| Tài liệu hợp đồng đã được công bố hợp lệ | Có thể xem xét | Xác minh không còn phần chưa công bố/điều khoản mật |

### 10.2. Nâng nhãn phải xử lý dữ liệu đã đi trước

Nếu phát hiện `customer_ref` là định danh có thể truy ngược mà trước đó bị gắn Internal, cần xác định **những nơi đã nhận** trường này trong warehouse, log, export và nhà cung cấp. Không chỉ sửa nhãn nguồn rồi coi mọi bản sao đã được bảo vệ. Có thể phải thu hồi quyền, dọn bản sao dư thừa, cập nhật data contract và đánh giá sự cố tùy thực tế.

## 11. Đồng bộ nhãn khi có thay đổi và sự cố

Các sự kiện nên kích hoạt propagation lại:

- Schema thêm hoặc thay cột (nhất là `SELECT *` trong ETL).
- Thay đổi định nghĩa hoặc kết quả của phép JOIN/aggregation.
- Bổ sung người nhận, nguồn dữ liệu, mục đích hoặc vendor.
- Chuyển dữ liệu sang region, cloud account, test hoặc nơi lưu mới.
- Tạo bản export hàng loạt, snapshot, backup hoặc restore.
- Chuyển dữ liệu vào vector index, pipeline mô hình hoặc log mới.
- Phát hiện PII/secret trước đó bị gắn nhãn thấp.
- Xóa, chỉnh sửa hoặc xử lý yêu cầu hạn chế sử dụng.
- Chính sách phân loại hoặc yêu cầu bảo vệ thay đổi.

### 11.1. Quản lý phiên bản nhãn

Một hệ thống có thể lưu:

~~~yaml
asset_id: analytics.customer_segments
classification:
  level: restricted
  status: confirmed
  policy_version: classification-policy-v4
  label_version: 7
decision:
  reason: joinable_customer_segments
  owner: analytics-data-owner
  reviewed_at: 2026-11-30
lineage:
  parent_assets:
    - commerce.customers
    - commerce.orders
  transform_version: segmentation-pipeline-v6
revalidation:
  triggers: [source_label_change, schema_change, purpose_change, recipient_change]
~~~

Phiên bản không thay thế log audit; nó cho phép so sánh: *bảng ở thời điểm nào có nhãn nào, theo rule nào, và còn bản sao nào từ phiên bản cũ?*

### 11.2. Reconciliation và phát hiện nhãn trôi

Có thể định kỳ đối chiếu:

- Danh mục schema thực tế với data catalog.
- Nhãn cột nguồn với kết quả phân loại trong warehouse.
- Data lineage được khai báo với job/connector đang chạy.
- Các topic/queue, bucket, export và partner destinations với inventory.
- Nhãn metadata với quyền ACL/RBAC và cấu hình mã hóa.
- Retention chính sách với vòng đời object, DLQ và backup thực tế.

Nếu dữ liệu Restricted có mặt tại một nơi chỉ được đánh dấu Internal, đó là **classification drift** cần xử lý; không chỉ là vấn đề sửa tài liệu.

## 12. Kiểm thử label propagation

| Ca kiểm thử | Đầu vào | Kỳ vọng |
|---|---|---|
| Sao chép bảng nguyên vẹn | Dataset Restricted → staging | Đích giữ nhãn và quyền tối thiểu |
| Chỉ xuất cột không nhạy cảm | Projection từ bảng hỗn hợp | Output được đánh giá theo trường thực tế, không tự Public |
| JOIN có thể nhận diện | Mã khách hàng + bảng tên | Có thể nâng nhãn theo rủi ro kết hợp |
| UNION nguồn khác mức | Internal + Confidential | Kết quả được bảo vệ ít nhất tới Confidential, trừ phân vùng bảo vệ phù hợp |
| Tổng hợp nhóm nhỏ | Báo cáo doanh thu nhóm một khách hàng | Không tự hạ nhãn khi có thể suy luận |
| Hash email | Email → hash để join | Không coi hash tự động là vô danh |
| Đổi schema nguồn | Thêm `email` vào record | Data contract chặn xuất cột mới ngoài allowlist |
| Consumer mất header nhãn | Event Restricted qua bridge | Không mặc định Public; registry/contract và policy vẫn áp dụng |
| Export file từ warehouse | CSV tải về | Ghi nhãn/manifest và kiểm soát người nhận, quyền tải |
| Backup/restore | Database chứa trường Restricted | Khôi phục nhãn và chính sách quyền; xử lý dữ liệu đã xóa |
| AI tạo bản tóm tắt | Thread Restricted → summary | Phân loại output, không tự truyền raw transcript |
| User không thuộc tenant | Đọc dataset Confidential | Từ chối theo row/tenant authorization |
| Mục đích mới | Data marketing từ dữ liệu giao dịch | Kích hoạt review, không mở luồng mặc định |
| Hạ nhãn không có chứng cứ | Admin tự đổi Restricted → Internal | Từ chối hoặc đưa vào phê duyệt |
| Policy mới | Classification policy version thay đổi | Xác định các asset/flow cần đánh giá lại |

### 12.1. Kiểm thử metadata và enforcement riêng biệt

Hai loại kiểm tra đều cần:

1. **Metadata test:** output có nhãn, provenance, policy version, owner và phạm vi ràng buộc đúng không?
2. **Enforcement test:** người không có quyền có thực sự bị chặn tại DB, API, view, file hoặc hệ thống nhận không?

Một pipeline có thể ghi nhãn hoàn hảo nhưng warehouse vẫn cho `SELECT *` với người dùng không được phép. Ngược lại, cơ chế phân quyền tốt vẫn khó duy trì nếu dữ liệu chuyển đến SaaS mà thiếu lineage và điều kiện xóa.

## 13. Tình huống thực hành: lan truyền nhãn qua data pipeline

Một nền tảng xử lý đơn hàng có ba nguồn:

~~~text
customers(
    customer_id, full_name, email, phone, home_city
)

orders(
    order_id, customer_id, order_total, placed_at,
    delivery_address, status
)

product_catalog(
    product_id, display_name, published_price
)
~~~

Chính sách ví dụ:

| Trường | Nhãn nguồn |
|---|---|
| `product_catalog.display_name`, `published_price` | Public (đã công bố) |
| `orders.order_id`, `customer_id`, `order_total`, `status` | Confidential |
| `customers.full_name`, `email`, `phone`, `orders.delivery_address` | Restricted |
| `customers.home_city` | Confidential trong ngữ cảnh hồ sơ khách hàng |

Đội dữ liệu xây các nhánh:

**Nhánh A — Giao hàng:** tạo event chứa `order_id`, `full_name`, `phone`, `delivery_address` rồi gửi cho carrier.

**Nhánh B — BI:** lấy `order_total`, `placed_at`, `home_city` để tính tổng doanh thu theo tháng/thành phố. Có một số thành phố rất ít đơn.

**Nhánh C — Hỗ trợ khách hàng:** tạo view chứa `order_id`, `status`, `email`, rồi che email trên UI.

**Nhánh D — AI:** đưa transcript ticket và mã đơn vào chatbot để đề xuất câu trả lời; hệ thống ghi prompt và response vào log.

**Nhánh E — Sao lưu và kiểm thử:** snapshot primary DB, rồi clone một bản sang QA để test ETL.

### Yêu cầu

1. Vẽ lineage cho năm nhánh và xác định các cột nguồn đóng góp vào output.
2. Gắn nhãn tạm cho event, báo cáo BI, view hỗ trợ, prompt/output AI, backup và QA.
3. Giải thích khi nào **max-level** là đủ và khi nào phải đánh giá thêm **khả năng liên kết/suy luận**.
4. Đề xuất **ba thay đổi tối thiểu hóa** để giảm dữ liệu đi qua pipeline.
5. Thiết kế metadata label + purpose + retention cho một nhánh.
6. Xác định hai tình huống được phép đề xuất hạ nhãn và bằng chứng cần kiểm tra.
7. Đề xuất kiểm thử để phát hiện **mất nhãn khi đổi schema, export hoặc restore**.
8. Nêu quy trình xóa một hồ sơ khách hàng ở nguồn và cách xử lý các bản sao ở đích theo chính sách.

### Hướng giải tham khảo

| Nhánh | Nhận định nhãn/đầu ra | Kiểm soát quan trọng |
|---|---|---|
| A | Event chứa tên, số và địa chỉ; bảo vệ Restricted theo chính sách mẫu | Chỉ các trường giao hàng cần thiết, carrier được duyệt, quyền và retention |
| B | Báo cáo có thể giảm định danh trực tiếp nhưng nhóm nhỏ làm tăng rủi ro suy luận | Tổng hợp vùng đủ rộng, kiểm tra nhóm nhỏ, bảo vệ staging |
| C | View chứa email bản rõ Restricted; che trên UI không hạ nhãn view/API | Projection và masking trước API, quyền theo đơn/tenant |
| D | Transcript và prompt có thể có dữ liệu Restricted; output phải được phân loại lại | Giảm context, kiểm soát provider và output, không log plaintext |
| E | Snapshot/clone giữ thông tin nguồn, không tự hạ nhãn ở QA | Backup policy, hạn quyền, ưu tiên dữ liệu giả lập/tổng hợp |

Ba cải tiến có thể là: **loại email khỏi view nếu chỉ cần trạng thái đơn; chỉ xuất thống kê theo vùng đủ rộng thay vì dữ liệu từng cá nhân; dùng dữ liệu giả cho QA và tránh ghi prompt thô vào log**.

Nếu nhánh B tạo bảng chỉ có số tổng hợp, có thể đề xuất hạ nhãn sau khi kiểm tra nhóm nhỏ, khả năng liên kết, mục đích và người nhận. Nếu nhánh C tạo một API thực sự **không có email và không có mã nhận diện cần bảo vệ**, vẫn phải đánh giá đầu ra trước khi hạ nhãn. Ngược lại, hash email hoặc mã hóa file không đủ để tự hạ nhãn.

**Tiêu chí đạt:** bài làm chỉ rõ *dữ liệu nào đi vào đâu, nhãn phát sinh thế nào, điểm nào cần review và quyền/retention được thực thi ra sao*. Chỉ viết “mọi dữ liệu lấy nhãn cao nhất” là chưa đủ vì không giải quyết minimization, dữ liệu phái sinh và mục đích.

## 14. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Hướng xử lý |
|---|---|---|
| Chỉ gắn nhãn ở bảng nguồn | Bản sao và báo cáo mất bảo vệ | Tích hợp nhãn vào lineage và output registration |
| Copy ciphertext rồi hạ nhãn | Có nơi giải mã và quyền khóa | Giữ nhãn theo nội dung, quản lý khóa/ACL |
| Mặc định staging/test là Internal | Dữ liệu nguồn có thể Restricted | Kế thừa nhãn và hạn quyền ở mọi môi trường |
| Chỉ lấy max nhãn mà bỏ qua rủi ro JOIN | Kết quả có thể nhạy cảm hơn nguồn riêng lẻ | Đánh giá ngữ cảnh, suy luận và định danh |
| Cho rằng aggregation luôn vô danh | Nhóm nhỏ hoặc truy vấn chênh lệch làm lộ | Kiểm tra disclosure và truy vấn kết hợp |
| Hạ nhãn khi xóa một cột | Cột khác hoặc predicate vẫn tiết lộ thông tin | Đánh giá toàn bộ output và lineage |
| Lưu nhãn nhưng không áp quyền | Người không có quyền vẫn đọc dữ liệu | Test enforcement ở DB, API, export và SaaS |
| Consumer tin header tự khai | Producer không đáng tin hoặc metadata bị mất | Xác thực nguồn, schema contract, registry |
| Gộp mục đích của hai nguồn | Mở rộng xử lý trái phạm vi | Purpose change review và quyền theo flow |
| Chọn retention lớn nhất khi JOIN | Giữ dữ liệu lâu không có căn cứ | Lifecycle review theo nghĩa vụ và mục đích |
| Không ghi bên nhận tiếp theo | Data map thiếu bản sao | Recipient register, onward transfer, xác nhận xóa |
| Không tính đến log/vector index/backup | Dữ liệu nhạy cảm sống ở nơi khác | Đánh nhãn và kiểm soát toàn bộ bản sao |
| Không xử lý khi nhãn được nâng | Bản sao cũ đã có quyền quá rộng | Reconciliation, thu hồi quyền, điều tra nếu cần |
| Dùng confidence thấp làm nhãn Public | Tăng khả năng lộ dữ liệu chưa nhận diện | `unknown/needs_review` và kiểm soát thận trọng |

## 15. Checklist thiết kế label propagation

- [ ] Có hệ phân loại và định nghĩa mức bảo vệ nhất quán, owner chịu trách nhiệm.
- [ ] Có nhãn ở cấp asset, dataset, cột/dòng hoặc đối tượng cần thiết cho rủi ro.
- [ ] Có metadata về purpose, recipient, retention, source và policy version.
- [ ] Copy, replica, snapshot, backup và export giữ chính sách bảo vệ tương ứng.
- [ ] Các phép projection, filter, JOIN, UNION, aggregation được xử lý theo ngữ nghĩa đầu ra.
- [ ] Khả năng tái nhận dạng, suy luận, nhóm nhỏ và dữ liệu phái sinh được đánh giá.
- [ ] Hashing, tokenization hoặc encryption không tự động làm giảm nhãn.
- [ ] Hạ nhãn có người duyệt, lý do và bằng chứng, không chỉ thay chuỗi metadata.
- [ ] Nhãn chưa rõ có trạng thái `unknown/needs_review`, không mặc định Public.
- [ ] Pipeline ghi lineage nguồn → biến đổi → đích và các trường tham gia.
- [ ] Label metadata không bị mất qua event bridge, export, đổi định dạng hoặc restore.
- [ ] Quyền truy cập và masking được thực thi tại DB/API/ETL/recipient, không chỉ hiển thị nhãn.
- [ ] Có data contract/schema allowlist ngăn cột mới tự xuất theo `SELECT *`.
- [ ] Mục đích, bên nhận và retention được kiểm tra độc lập với mức classification.
- [ ] Nhãn bao phủ log, cache, queue, DLQ, index, AI, QA, backup và bên thứ ba.
- [ ] Đổi schema, mục đích, recipient hoặc nguồn dữ liệu kích hoạt đánh giá nhãn lại.
- [ ] Khi xóa dữ liệu, các bản sao và sản phẩm phái sinh được xử lý hoặc theo dõi theo chính sách.
- [ ] Có kiểm thử metadata và enforcement cùng cơ chế phát hiện classification drift.

**Điểm cần ghi nhớ:** *Label propagation* bảo đảm nhãn và nghĩa vụ bảo vệ **đi theo dữ liệu, không dừng ở hệ thống nguồn**. Quy tắc lấy mức cao nhất giúp tạo mức bảo vệ ban đầu khi kết hợp dữ liệu, nhưng kết quả có thể cần **nâng nhãn do JOIN/suy luận** hoặc **hạ nhãn sau biến đổi và thẩm định**. Muốn lan truyền nhãn có ý nghĩa, phải gắn nó với lineage, purpose, recipient, retention và các biện pháp kiểm soát thực sự ở mọi nơi dữ liệu được sử dụng.

