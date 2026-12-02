# Giảm dữ liệu đưa vào analytics — Tối thiểu hóa dữ liệu cho phân tích và báo cáo

## 1. Vấn đề: analytics cần câu trả lời, không mặc định cần dữ liệu thô

**Giảm dữ liệu đưa vào analytics** là việc chủ động giới hạn **loại thông tin, số bản ghi, độ chi tiết, thời gian quan sát, đối tượng nhận và thời gian lưu** của dữ liệu được thu thập, truyền hoặc xử lý nhằm tạo chỉ số, dashboard, báo cáo hay mô hình phân tích.

Trong chương **Minimization xử lý** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, đây là phần kết nối **phân loại dữ liệu** với một nguyên tắc kỹ thuật: *chỉ xử lý những dữ liệu cần để trả lời câu hỏi đã được xác định*. Một warehouse có khả năng chứa toàn bộ production database không có nghĩa warehouse **nên** nhận toàn bộ dữ liệu.

Ví dụ, nhóm vận hành hỏi:

> Trong tháng vừa qua, tỷ lệ đơn giao trễ theo nhóm khu vực là bao nhiêu?

Để trả lời, có thể chỉ cần số đơn đến hạn, số đơn giao trễ, tháng và nhóm khu vực. Không mặc định cần tên người nhận, email, số điện thoại, địa chỉ cụ thể, nội dung chat, mã thanh toán hay lịch sử mua hàng của từng khách.

Điều quan trọng là phân biệt:

- **Phân tích được phê duyệt:** một mục đích, một nhóm chỉ số và phạm vi người sử dụng đã được xác định.
- **Dữ liệu có thể truy xuất:** bất cứ thứ gì hệ thống nguồn đang lưu, có thể nhiều hơn đáng kể so với nhu cầu phân tích.
- **Dữ liệu thực sự cần xử lý:** tập trường và bản ghi nhỏ nhất đủ tạo kết quả chính xác, tin cậy và phù hợp với nghĩa vụ áp dụng.
- **Dữ liệu được phép công bố:** có thể còn ít chi tiết hơn dữ liệu được dùng tạm thời để tính toán.

**Mục tiêu không phải làm analytics vô dụng.** Mục tiêu là giảm dữ liệu thô và rủi ro không cần thiết mà vẫn bảo đảm độ đúng, khả năng giải thích và mức độ hữu ích của chỉ số.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển mục tiêu phân tích thành **metric specification** và danh sách trường tối thiểu.
2. Thiết kế event instrumentation hạn chế thu thập mặc định các định danh và payload thô.
3. Lựa chọn giữa phân tích tại nguồn, aggregation, projection, sampling, data mart và việc cần giữ dữ liệu chi tiết.
4. Đánh giá rủi ro **join/linkability**, nhóm nhỏ, dữ liệu thời gian/vị trí và suy luận qua dashboard.
5. Phân biệt pseudonymization, hashing, tokenization, masking và dữ liệu tổng hợp; không đánh đồng chúng với ẩn danh hoàn toàn.
6. Xây dựng kiểm soát cho ETL/ELT, warehouse, BI, analytics SDK, nhà cung cấp và các pipeline AI.
7. Quy định nhãn, mục đích, quyền, retention, xóa và khả năng truy vết cho dataset analytics.
8. Kiểm thử việc không phát sinh trường không cần, không mở rộng người nhận và không lưu dữ liệu quá hạn.

## 2. Vì sao “thu thập tất cả rồi lọc sau” không phải minimization?

Một pipeline thường gặp:

~~~text
Production DB / ứng dụng
  -> raw event SDK
  -> queue / landing bucket
  -> warehouse staging
  -> normalized tables
  -> BI dashboard
  -> CSV export / vendor
~~~

Nếu raw event chứa `email`, `phone`, `full_address` hoặc `request_body` thì việc xóa các cột đó **chỉ ở dashboard cuối** không xóa rủi ro tại queue, bucket, staging và các bản sao đã phát sinh.

| Quyết định thiết kế | Hệ quả |
|---|---|
| Thu toàn bộ request rồi lọc ở warehouse | Dữ liệu dư đã đi qua collector, network, queue và log |
| Sao chép toàn bộ bảng khách hàng để làm báo cáo đơn giao trễ | Tăng nơi lưu thông tin liên hệ không liên quan |
| Dùng `SELECT *` ở ETL | Cột nhạy cảm mới có thể tự đi vào analytics khi schema đổi |
| Gửi raw chat tới công cụ phân tích chủ đề | Bên nhận có thể thấy PII, secret và câu chuyện riêng tư |
| Hash ID khách hàng rồi coi dữ liệu đã ẩn danh | Có thể tiếp tục theo dõi và liên kết hành vi một người |
| Chỉ giới hạn quyền dashboard | Người có quyền query warehouse hoặc export vẫn có thể đọc bản thô |

**Nguyên tắc ưu tiên:** trước khi dữ liệu rời khỏi nơi được kiểm soát, hãy xác định **phần nào không cần thu, phần nào không cần chuyển, phần nào có thể tổng hợp**. Chỉ những phần thực sự cần mới đi tiếp.

### 2.1. Phân biệt thu thập, xử lý và lưu giữ

Ba câu hỏi độc lập:

1. **Collection minimization:** có cần phát sinh/gửi field này ngay từ đầu không?
2. **Processing minimization:** có cần đưa field vào phép JOIN, phân loại, phân tích, huấn luyện hoặc chuyển đổi không?
3. **Storage minimization:** có cần materialize và lưu bản sao, và nếu có thì trong bao lâu?

Một trường được giữ tạm trong bộ nhớ để tính tổng hợp có thể không cần lưu ở warehouse. Nhưng xử lý tạm thời vẫn là xử lý dữ liệu, cần căn cứ mục đích, quyền truy cập và môi trường phù hợp.

## 3. Bắt đầu từ câu hỏi nghiệp vụ và metric specification

Bước đầu tiên không phải viết SQL, mà là **định nghĩa chỉ số**.

Ví dụ yêu cầu: “Đánh giá chất lượng giao hàng theo tháng”.

Một bản đặc tả:

| Thành phần | Giá trị minh họa | Vai trò |
|---|---|---|
| **Business question** | Tỷ lệ đơn giao sau hạn hẹn | Xác định quyết định cần hỗ trợ |
| **Metric** | `late_delivery_rate` | Tên chỉ số chuẩn |
| **Numerator** | Số đơn hoàn tất sau thời hạn giao | Cần quy tắc “trễ” rõ |
| **Denominator** | Số đơn đủ điều kiện trong kỳ | Tránh dùng số đơn hủy sai |
| **Time grain** | Tháng | Không lưu timestamp đến mili-giây nếu không cần |
| **Geographic grain** | Nhóm vùng đủ rộng | Không cần địa chỉ nhà |
| **Dimensions** | `report_month`, `region_group` | Phạm vi phân tích |
| **Filters** | Chỉ đơn hợp lệ, tenant được phê duyệt | Giới hạn dữ liệu |
| **Owner** | Delivery analytics owner | Người chịu trách nhiệm |
| **Purpose** | `delivery_quality_reporting` | Căn cứ xử lý |
| **Recipient** | Đội vận hành giao hàng | Không tự mở cho marketing |
| **Retention** | Theo chính sách reporting được phê duyệt | Không giữ raw vô thời hạn |
| **Disclosure review** | Kiểm tra nhóm nhỏ và suy luận | Bảo vệ kết quả |

### 3.1. Từ chỉ số đến tập trường

Giả sử nguồn có:

~~~text
orders(
    order_id,
    tenant_id,
    customer_id,
    full_name,
    email,
    phone,
    delivery_address,
    region_group,
    promised_delivery_at,
    delivered_at,
    status,
    payment_reference,
    order_total
)
~~~

Để tính tỷ lệ giao trễ theo tháng/nhóm vùng:

- Có thể cần: trạng thái đủ điều kiện, thời hạn hẹn, thời điểm giao thực tế, kỳ báo cáo và nhóm vùng.
- Có thể cần một **khóa chống đếm trùng trong vùng xử lý đáng tin**, nếu đơn phát sinh nhiều event.
- **Không mặc định cần**: tên, email, số điện thoại, địa chỉ chi tiết, token thanh toán, nội dung chat hay lịch sử đặt hàng đầy đủ.

Nếu business yêu cầu phân tích khác, phải viết **metric specification mới** rồi review trường cần bổ sung. Không “dự phòng dữ liệu” bằng cách copy tất cả PII vì các câu hỏi tương lai chưa xác định.

### 3.2. Data necessity matrix

| Trường nguồn | Cần để tính chỉ số? | Cách xử lý tốt hơn |
|---|---|---|
| `promised_delivery_at` | Có, trong phép tính | Tính chậm/đúng hạn tại nguồn; không cần gửi timestamp thô khi không dùng |
| `delivered_at` | Có, trong phép tính | Chuyển thành cờ `late` hoặc bucket đã duyệt |
| `status` | Có | Chỉ giữ trạng thái ảnh hưởng mẫu số |
| `region_group` | Có | Nhóm khu vực đủ rộng, không gửi địa chỉ |
| `tenant_id` | Có để scope nội bộ | Dùng để kiểm soát truy cập; chỉ truyền nếu output thực sự cần |
| `order_id` | Có thể cần chống trùng tạm thời | Dùng trong xử lý có quyền, không lưu vào data mart tổng hợp |
| `customer_id` | Không cho chỉ số cơ bản | Không đưa vào output và tránh xử lý nếu không cần |
| `email` / `phone` | Không | Không collect hoặc transfer sang analytics |
| `delivery_address` | Không | Chỉ nhóm vùng tại nguồn khi phù hợp |
| `payment_reference` | Không | Không đưa vào pipeline |
| `order_total` | Không cho tỷ lệ giao trễ | Không thu chỉ vì có trong bảng |

**Bằng chứng minimization** là mapping rõ giữa *chỉ số → phép tính → trường thật sự cần*, không phải một câu tuyên bố “dataset đã được xử lý PII”.

## 4. Thiết kế event analytics không thu dữ liệu quá mức

Analytics thường nhận sự kiện click, view, conversion, lỗi, tương tác sản phẩm và hành vi phiên. Một SDK có thể thu metadata mặc định nhiều hơn những gì nhóm thiết kế dự định.

### 4.1. Event trước và sau khi tối thiểu hóa

**Ví dụ event quá rộng:**

~~~json
{
  "event": "order_delivery_completed",
  "customerId": "CUST-1042",
  "email": "demo@example.invalid",
  "fullAddress": "[SENSITIVE_ADDRESS]",
  "phone": "[SENSITIVE_CONTACT]",
  "orderId": "ORD-1042",
  "rawRequest": "{...}",
  "exactCoordinates": "[SENSITIVE_LOCATION]",
  "deliveredAt": "2026-11-30T08:15:13.245Z",
  "userAgent": "[FULL_USER_AGENT]",
  "fullUrl": "/orders/ORD-1042?contact=[SENSITIVE_VALUE]"
}
~~~

**Ví dụ sự kiện cho mục đích đo chất lượng giao hàng:**

~~~json
{
  "event": "delivery_outcome_count",
  "schemaVersion": 2,
  "reportMonth": "2026-11",
  "regionGroup": "REGION-NORTH",
  "deliveryOutcome": "LATE",
  "count": 1
}
~~~

Trường `count: 1` vẫn có thể tạo ra rủi ro khi kết hợp với sự kiện hiếm, timestamp truyền hoặc metadata vận chuyển; đây là **hình thức giảm trường**, không tự chứng nhận dữ liệu đã ẩn danh. Nếu analytics chỉ cần tỷ lệ tổng, có thể tổng hợp nhiều sự kiện trong vùng nguồn và gửi kết quả sau khi kiểm tra ngưỡng/disclosure.

### 4.2. Event taxonomy

Nên định nghĩa **event contract** cho mỗi loại event:

| Mục | Ví dụ |
|---|---|
| Event name | `delivery_outcome_count` |
| Purpose ID | `delivery_quality_reporting` |
| Allowed fields | `reportMonth`, `regionGroup`, `deliveryOutcome`, `count` |
| Prohibited fields | `email`, `phone`, `fullAddress`, `rawRequest`, `accessToken` |
| Type/format | Tháng dạng `YYYY-MM`, vùng từ danh mục được duyệt |
| Validation | Reject hoặc quarantine field không hợp lệ |
| Destination | Analytics collector được duyệt |
| Retention | Chính sách report aggregate |
| Owner | Delivery analytics owner |
| Review triggers | New field, destination, purpose, classification change |

### 4.3. Metadata mặc định của SDK

Không chỉ kiểm tra custom event properties. Một SDK có thể xử lý hoặc gửi:

- IP, device ID, advertising ID, cookie/session ID.
- Referrer, URL đầy đủ và query parameters.
- User-agent, trình duyệt, thông tin thiết bị.
- Vị trí chính xác hoặc suy luận vị trí.
- Screen recordings, heatmaps, session replay.
- Nội dung form, chat, search terms, error logs.
- Automatic page view và event enrichment.

Việc các trường này có được thu và lưu hay không phụ thuộc **SDK, cấu hình, proxy, vùng xử lý và hợp đồng dịch vụ thực tế**; không mặc định một cờ cấu hình có thể chặn mọi dữ liệu tại mọi điểm nhận. Cần kiểm tra traffic thực, tài liệu nhà cung cấp và nơi lưu phát sinh.

### 4.4. Schema allowlist thay vì “thu trước, bỏ sau”

~~~text
function acceptAnalyticsEvent(event, trustedContext):
    contract = loadApprovedContract(event.name, event.schemaVersion)

    if not contract.exists:
        return reject_or_quarantine()

    if not purposeIsAuthorized(trustedContext, contract.purposeId):
        return reject_or_quarantine()

    if hasUnknownFields(event, contract.allowedFields):
        return reject_and_record_metadata_only()

    validated = validateTypesAndRanges(event, contract)
    minimized = projectAllowedFields(validated, contract.allowedFields)

    if containsProhibitedSensitivePatterns(minimized):
        return reject_or_handle_under_review()

    publishToApprovedDestination(minimized, contract.destination)
    auditContractDecisionWithoutPayload(event.name, contract.version)
~~~

Đây là **giả mã**, không phải thư viện thực thi. DLP có false negative nên **schema allowlist và phép chiếu** là lớp chủ động quan trọng hơn việc trông chờ detector nhận diện mọi dữ liệu nhạy cảm.

## 5. Giảm dữ liệu tại nguồn trước khi sang warehouse

Một pipeline tốt thường **thu hẹp dữ liệu sớm** và tránh materialize raw dữ liệu ở những vùng không cần.

~~~mermaid
flowchart TD
    A["Business metric + approved purpose"] --> B["Metric-to-field mapping"]
    B --> C["Authorized source data<br/>role, tenant, retention"]
    C --> D["Project / filter<br/>trường và dòng cần thiết"]
    D --> E["Compute / aggregate<br/>trong vùng tin cậy"]
    E --> F{"Output disclosure<br/>và recipient review"}
    F -->|"Chưa đạt"| G["Giảm grain hoặc hạn quyền<br/>review tiếp"]
    F -->|"Đạt"| H["Approved analytics dataset"]
    H --> I["Warehouse / dashboard<br/>role + field scope"]
    H --> J["Copy registry + lifecycle"]
    G --> E
    J --> K["Retention / deletion / audit"]
~~~

Các quyết định cần được ghi rõ:

1. **Filter sớm:** đúng tenant, đúng mục đích, khoảng thời gian và trạng thái.
2. **Projection sớm:** chỉ các field cần cho phép tính.
3. **Aggregation trước transfer:** nếu downstream chỉ cần tổng thì không đưa từng dòng.
4. **Review output:** đánh giá khả năng suy luận và rủi ro nhóm nhỏ.
5. **Destination scope:** dataset, user, role và quyền export.
6. **Lifecycle:** chỉ giữ bản sao thực sự cần, xác định retention từ đầu.

### 5.1. Ví dụ SQL tính tỷ lệ giao trễ

Một truy vấn minh họa trên nguồn đã được cấp quyền:

~~~sql
WITH eligible_orders AS (
    SELECT
        DATE_TRUNC('month', promised_delivery_at) AS report_month,
        region_group,
        CASE
            WHEN delivered_at > promised_delivery_at THEN 1
            ELSE 0
        END AS late_flag
    FROM orders_for_approved_delivery_reporting
    WHERE status = 'DELIVERED'
      AND promised_delivery_at >= :period_start
      AND promised_delivery_at < :period_end
),
aggregate_result AS (
    SELECT
        report_month,
        region_group,
        COUNT(*) AS eligible_orders,
        SUM(late_flag) AS late_orders
    FROM eligible_orders
    GROUP BY report_month, region_group
)
SELECT
    report_month,
    region_group,
    eligible_orders,
    late_orders,
    CASE
        WHEN eligible_orders > 0
        THEN 1.0 * late_orders / eligible_orders
        ELSE NULL
    END AS late_delivery_rate
FROM aggregate_result;
~~~

**Phạm vi:** `orders_for_approved_delivery_reporting` là nguồn/view giả định đã áp authorization và purpose. `DATE_TRUNC` có cú pháp theo một số SQL dialect, không phải SQL phổ quát. Định nghĩa kỳ báo cáo theo *ngày hẹn giao* là một lựa chọn nghiệp vụ; nếu tổ chức tính theo *ngày giao thực tế*, metric phải đổi nhất quán.

**Vấn đề tính đúng:** nếu có nhiều event giao thành công cho cùng một đơn, cần chọn bản ghi nguồn chuẩn hoặc khử trùng theo một ID trong vùng xử lý có quyền; không thể dùng `COUNT(*)` trên raw event không chuẩn rồi coi mỗi dòng là một đơn.

### 5.2. Nếu downstream cần drill-down thì sao?

Tính năng drill-down không nhất thiết yêu cầu tải **mọi bản ghi chi tiết lên dashboard hoặc warehouse chung**. Các lựa chọn:

- Chỉ lưu kết quả aggregate; truy vấn nguồn qua API có quyền khi drill-down.
- Lưu dataset chi tiết trong vùng quản trị hạn chế, tách khỏi data mart tổng hợp.
- Chỉ cung cấp drill-down cho nhóm có nhiệm vụ và đúng tenant/record.
- Hạn số lượng, trường và khoảng thời gian trả về.
- Audit truy vấn hoặc xuất dữ liệu chi tiết theo chính sách.

**Khả năng trả lời câu hỏi bổ sung** cần được thiết kế như chức năng có quyền, không phải lý do mặc định copy toàn production.

## 6. Granularity: giảm độ chi tiết mà vẫn giữ chỉ số hữu ích

Ngoài việc bỏ trường, có thể giảm **độ phân giải**:

| Trục dữ liệu | Độ chi tiết cao | Dạng giảm độ chi tiết | Rủi ro còn lại |
|---|---|---|---|
| Thời gian | Timestamp đến mili-giây | Ngày/tuần/tháng | Sự kiện hiếm vẫn có thể nhận diện |
| Vị trí | Địa chỉ/số nhà/điểm tọa độ | Nhóm vùng phù hợp | Vùng ít người vẫn rủi ro |
| Hành vi | Mọi click và đường dẫn | Số phiên hoặc sự kiện theo nhóm | Chuỗi hành vi hiếm có thể lộ |
| Giá trị | Số tiền từng giao dịch | Tổng/doanh thu theo kỳ | Nhóm chỉ có một khách dễ suy luận |
| Tuổi | Ngày sinh đầy đủ | Nhóm tuổi nếu được phép | Nhóm nhỏ kết hợp biến khác có thể nhận diện |
| Định danh | User ID lâu dài | Không có ID hoặc ID ngắn hạn khi thực sự cần | ID tạm vẫn liên kết trong khoảng có hiệu lực |
| Văn bản tự do | Chat nguyên văn | Chủ đề/phân loại đã duyệt | Topic hiếm hoặc trích dẫn có thể nhạy cảm |

**Không có một mức group size, độ rộng vùng hay kỳ thời gian phù hợp cho mọi dataset.** Cần dựa trên threat model, người nhận, mức độ hiếm, khả năng JOIN và chức năng truy vấn.

### 6.1. Nhóm nhỏ và nguy cơ disclosure

Báo cáo “doanh thu theo tháng của một khu vực” có thể tiết lộ giá trị giao dịch của một khách hàng nếu khu vực chỉ có một đơn. Dù không có tên/email, việc người nhận biết “chỉ có một cửa hàng ở vùng đó” có thể đủ để suy ra thông tin.

Biện pháp có thể xem xét:

- Gộp các khu vực/nhóm thời gian nhỏ.
- Suppress cell hoặc không xuất nhóm dưới ngưỡng có căn cứ.
- Giới hạn các truy vấn chênh lệch và kết hợp nhiều filter.
- Áp quyền khác nhau cho dữ liệu chi tiết và dashboard tổng hợp.
- Sử dụng kỹ thuật thống kê bảo vệ riêng tư khi phù hợp và được đánh giá.

Không quảng bá `HAVING COUNT(*) >= N` như bằng chứng ẩn danh hoàn toàn: nhiều truy vấn có thể được **trừ chênh lệch**, và số lượng bản ghi không tương đương số chủ thể độc lập.

### 6.2. Ví dụ SQL suppression đơn giản

~~~sql
WITH grouped AS (
    SELECT
        report_month,
        broad_region,
        COUNT(*) AS order_count,
        COUNT(DISTINCT customer_ref) AS distinct_customers,
        SUM(order_total) AS revenue_total
    FROM authorized_reporting_rows
    GROUP BY report_month, broad_region
)
SELECT
    report_month,
    broad_region,
    order_count,
    revenue_total
FROM grouped
WHERE distinct_customers >= :approved_min_group_size;
~~~

Đây chỉ là **một kiểm tra phụ trợ**. `customer_ref` có thể được dùng nội bộ để đếm chủ thể rồi **không xuất**; dữ liệu vẫn cần được phân quyền trong vùng tính. Ngưỡng `approved_min_group_size` phải do chính sách và đánh giá rủi ro quyết định, không có số cố định cho mọi ngữ cảnh.

Cần kiểm tra thêm khả năng suy luận từ tổng các nhóm, truy vấn lặp, snapshot qua thời gian hoặc dữ liệu nguồn đã có ở bên nhận. Khi rủi ro vẫn cao, cần hạn chế query, thay đổi grouping hoặc dùng phương pháp khác.

## 7. Pseudonymization, hashing, tokenization và ẩn danh

Đổi dạng định danh có thể giảm rủi ro nhưng **không tự chứng minh dữ liệu đã ẩn danh**.

| Kỹ thuật | Có thể giúp gì? | Giới hạn |
|---|---|---|
| **Loại bỏ định danh trực tiếp** | Không còn email/tên ở bảng đầu ra | Các trường khác có thể tái nhận dạng |
| **Pseudonymization** | Thay ID thật bằng mã thay thế | Vẫn có thể liên kết hành vi; bảng ánh xạ còn tồn tại |
| **Hashing** | Bảo vệ biểu diễn hoặc hỗ trợ đối chiếu | Hash giá trị đoán được có thể bị đối chiếu từ điển |
| **Tokenization** | Tách giá trị thật khỏi hệ thống nhận | Token có thể tra ngược hoặc dùng làm ID liên kết |
| **Encryption** | Bảo vệ dữ liệu lưu/truyền | Bên được giải mã vẫn thấy dữ liệu gốc |
| **Aggregation** | Giảm độ chi tiết từng bản ghi | Nhóm nhỏ, differencing, truy vấn kết hợp vẫn có nguy cơ |
| **Sampling** | Giảm khối lượng cần xử lý | Không mặc định giảm nhạy cảm của mỗi bản ghi mẫu |
| **Synthetic data** | Giảm nhu cầu dùng dữ liệu thật cho test/demo | Cần đánh giá cách sinh để tránh tái hiện bản ghi thật |
| **Differential privacy** | Có thể giới hạn rò rỉ từ thống kê theo mô hình được thiết kế | Cần xác định đơn vị bảo vệ, ngân sách riêng tư và thành phần truy vấn; có đánh đổi độ chính xác |

### 7.1. Hash email không phải “xóa định danh”

Ví dụ một analytics pipeline thay email bằng `SHA256(email)`. Cùng email sẽ tạo cùng hash nếu không có cơ chế bổ sung; người có danh sách email ứng viên có thể tính hash đối chiếu. Điều này tạo một **định danh bền vững**, có thể kết hợp nhiều hoạt động của cùng người.

Khi nghiệp vụ không cần nhận biết từng người, cách tốt hơn thường là **không đưa email hoặc hash email vào analytics**.

### 7.2. Khi thật sự cần định danh theo phiên

Một số chỉ số như phân tích bước chuyển trong một phiên có thể cần liên kết vài sự kiện. Khi đó nên:

- Xác định mục đích và thời gian liên kết cần thiết.
- Cân nhắc ID có phạm vi/tuổi thọ giới hạn, không dùng định danh bền vững toàn sản phẩm nếu không cần.
- Giới hạn khả năng join cross-purpose/cross-vendor.
- Bảo vệ ID như dữ liệu có thể liên kết, không gọi là Public mặc định.
- Xóa/hạn chế liên kết khi thời gian nghiệp vụ kết thúc.

### 7.3. Differential privacy không phải “thêm noise là xong”

Nếu dùng differential privacy, phải định nghĩa **ai/đối tượng nào được bảo vệ**, dữ liệu đóng góp tối đa của một chủ thể, cách giới hạn contribution, thuật toán, ngân sách riêng tư được theo dõi và cách xuất bản nhiều kết quả. Không tùy ý thêm nhiễu vào tổng rồi khẳng định có bảo đảm toán học.

Trong nhiều tình huống, bước đầu hiệu quả hơn vẫn là **không thu các trường không cần**, giảm số bản sao và phân quyền output.

## 8. Sampling: giảm xử lý nhưng không phá tính đại diện

**Sampling** có thể giúp giảm khối lượng analytics khi việc đọc mọi bản ghi không cần thiết. Tuy nhiên:

- Mẫu cần đại diện cho chỉ số cần ước lượng.
- Dữ liệu hiếm có thể quan trọng với cảnh báo sự cố hoặc sai lệch chất lượng.
- Lấy mẫu theo người khác lấy mẫu theo event; người hoạt động nhiều có thể bị tính nhiều lần.
- Mẫu không tự bảo đảm an toàn riêng tư nếu vẫn chứa PII.
- Kết quả cần có phương pháp ước lượng, độ không chắc chắn và mức sai số phù hợp.

Ví dụ: nếu chỉ muốn xu hướng latency của API, một tập số đo đã lọc payload và lấy mẫu có phương pháp có thể đủ. Nhưng nếu cần **tổng số yêu cầu thất bại** cho điều tra sự cố hoặc đối soát tài chính, sampling không nhất thiết phù hợp.

### 8.1. Không dùng sampling để biện minh cho lưu raw PII

“Chỉ lưu 5% người dùng nhưng lưu đủ email, địa chỉ, lịch sử” vẫn có thể xử lý thông tin quá mức nếu chỉ số không cần các trường đó. Hãy **giảm trường và độ chi tiết trước**, sau đó quyết định có cần sampling hay không.

## 9. JOIN, segmentation và khả năng tái nhận dạng

Một dataset không có tên người có thể trở nên nhạy cảm sau phép JOIN.

Ví dụ:

~~~text
events(session_ref, event_time, product_category)
orders(customer_ref, session_ref, purchase_total)
customers(customer_ref, region, email)
~~~

Một pipeline JOIN có thể biến lịch sử xem sản phẩm thành lịch sử mua của người cụ thể. Ngay cả khi dashboard cuối chỉ hiển thị “segment A”, nơi staging vẫn từng chứa dữ liệu có khả năng nhận diện.

### 9.1. Nguyên tắc trước khi JOIN

1. **Purpose:** phép nối có cần để tạo metric đã duyệt không?
2. **Join key:** có thể thay bằng phép tính ở nguồn hoặc thống kê tổng hợp không?
3. **Data scope:** cần bao nhiêu trường và bao nhiêu thời gian lịch sử?
4. **Linkability:** kết quả có cho biết hành vi của một chủ thể không?
5. **Access:** ai được phép đọc bảng trung gian chứa join key?
6. **Lifecycle:** bảng staging/JOIN result được xóa khi nào?
7. **Output:** có cần suppression, giảm grain hoặc kiểm soát query không?

### 9.2. Không mở rộng quyền chỉ vì hai dataset đều được phép ở nguồn

Một nhóm có quyền xem bảng sự kiện theo purpose A và bảng khách hàng theo purpose B **không tự có quyền** JOIN chúng thành hồ sơ hành vi chi tiết cho purpose C. Phải xem ràng buộc mục đích, bên nhận, điều kiện nguồn, nhãn đầu ra và tác động mới.

### 9.3. Segmentation có thể gây tiết lộ gián tiếp

Nhóm “khách đã mua 1 sản phẩm rất hiếm tại vùng nhỏ” có thể dễ suy ra danh tính hơn nhóm “tất cả khách theo tháng”. Trước khi tạo segment hoặc chia sẻ danh sách nhóm, hãy xem mức độ hiếm, đặc tính bảo vệ, khả năng JOIN và liệu mục đích có thật sự cần **danh sách từng người** hay chỉ cần số liệu tổng hợp.

## 10. Thiết kế tầng dữ liệu analytics và phân quyền

Một kiến trúc có thể có nhiều tầng, mỗi tầng có phạm vi xử lý khác nhau:

~~~mermaid
flowchart LR
    S[("Production source<br/>classified records")] --> P["Purpose & scope gate<br/>tenant, fields, period"]
    P --> T["Trusted compute<br/>temporary limited data"]
    T --> A[("Approved aggregate<br/>reporting mart")]
    T -. "only if justified" .-> R[("Restricted detail zone<br/>separate ACL + TTL")]
    A --> B["BI dashboard<br/>approved viewers"]
    R --> E["Authorized drill-down<br/>audited & purpose-scoped"]
    A --> L["Copy register<br/>label + retention"]
    R --> L
    L --> D["Deletion / revalidation"]
~~~

Đây là mô hình minh họa. Không nhất thiết phải có `Restricted detail zone`; nếu nhu cầu chỉ cần aggregate, có thể bỏ toàn bộ nhánh đó.

### 10.1. Vùng tạm xử lý không phải vùng miễn bảo vệ

Staging, scratch table, spill-to-disk hoặc checkpoint có thể chứa raw PII. Cần:

- ACL tối thiểu, mã hóa theo chính sách, phân vùng môi trường.
- Time-to-live và cleanup cả khi job **thành công, thất bại hoặc retry**.
- Hạn quyền truy cập của data scientist/BI không cần xem dữ liệu thô.
- Không log sample rows, exception payload hoặc secret.
- Khả năng đối soát bản sao với inventory/lineage.

### 10.2. Data mart cho người dùng rộng hơn

Data mart được duyệt có thể giữ:

~~~text
delivery_monthly_quality(
    report_month,
    broad_region,
    eligible_orders,
    late_orders,
    late_delivery_rate
)
~~~

Không cần kéo `email`, `phone`, `customer_id`, `order_id` và địa chỉ chi tiết xuống bảng này. Tuy vậy, **không mặc định data mart là Public**. Cần đánh giá small cells, nguồn/công bố, quyền, mục đích và khả năng đối chiếu dữ liệu từ bên ngoài.

### 10.3. Row-level access và field-level access trong BI

- Người dùng BI có thể chỉ được xem số liệu của tenant hoặc nhóm mà họ được phân công.
- Một analyst hợp lệ có thể không được export file hoặc query staging.
- Một dashboard có thể lọc tenant nhưng **tài khoản warehouse** có quyền toàn bảng: cần kiểm tra quyền ở tầng đích.
- Authorized drill-down phải kiểm tra record scope trước khi trả dữ liệu, không chỉ ẩn hàng trên UI.

### 10.4. Giảm số bản sao phân tích

Nhiều dashboard có thể dùng chung một data mart đã được quản lý thay vì mỗi nhóm xuất bản raw CSV riêng. Nhưng reuse cũng cần review purpose: dùng chung một tài sản không cho phép tự mở mọi mục đích xử lý.

## 11. Gắn nhãn và provenance cho analytics output

Nhãn dữ liệu không tự mất khi chuyển sang warehouse. Hệ thống cần phân loại cả:

- Source raw columns và record scope.
- Staging/transient materialization.
- JOIN output.
- Báo cáo aggregate đã qua kiểm tra.
- Search index, feature store, model training/evaluation artifacts.
- File export, cache dashboard và bản sao nhà cung cấp.

### 11.1. Nhãn có thể khác nhau giữa source và output

| Tài sản | Đặc điểm | Nhãn tham khảo |
|---|---|---|
| `customers.email` | Định danh liên hệ | Restricted theo chính sách minh họa |
| Raw order events có `customer_id` | Lịch sử giao dịch gắn với người | Confidential/Restricted tùy ngữ cảnh |
| Staging chứa raw JOIN | Ghép danh tính và giao dịch | Bảo vệ ít nhất ở mức rủi ro thực |
| `monthly_delivery_by_broad_region` | Chỉ số tổng hợp theo tháng/vùng | Cần đánh giá và phê duyệt nhãn đầu ra |
| Export của báo cáo tổng hợp | Người nhận khác, file có thể được tải xuống | Đánh giá lại recipient và điều kiện chia sẻ |

**Không tự động hạ nhãn vì bỏ một cột hoặc mã hóa file.** Nếu muốn hạ mức bảo vệ, cần xác minh khả năng nhận diện, khóa nối, nhóm nhỏ, truy vấn chênh lệch, metadata và mục đích.

### 11.2. Mẫu metadata lineage

~~~yaml
dataset_id: analytics.delivery_monthly_quality
source_assets:
  - commerce.orders
transformation:
  id: monthly_late_delivery
  source_fields:
    - promised_delivery_at
    - delivered_at
    - status
    - region_group
  output_fields:
    - report_month
    - broad_region
    - eligible_orders
    - late_orders
    - late_delivery_rate
  raw_person_identifiers_in_output: false
purpose:
  id: delivery_quality_reporting
  owner: delivery_analytics
  recipient_ref: approved_operations_team
  new_purpose_review: required
classification:
  source_level: confidential
  output_provisional_level: internal
  output_status: needs_disclosure_review
lineage:
  policy_version: classification-v4
  data_contract_version: delivery-quality-v2
controls:
  tenant_scope: required
  small_group_review: required
  raw_event_export: prohibited
  dashboard_export_review: required
lifecycle:
  retention_ref: policies/delivery-quality-reporting
  deletion_or_revalidation_on_source_change: reviewed_by_owner
~~~

Đây là **metadata mô tả**, không phải cấu hình chạy sẵn. `output_provisional_level: internal` là một đề xuất; `needs_disclosure_review` nghĩa là **chưa được xác nhận hạ nhãn** và không được tự mở rộng quyền theo nhãn đề nghị.

## 12. Retention và deletion: không để analytics thành kho lịch sử vô hạn

Một mục đích phân tích có thể cần một chuỗi thời gian, nhưng không có nghĩa phải giữ dữ liệu thô của từng người vĩnh viễn.

### 12.1. Tách vòng đời theo lớp

| Lớp | Câu hỏi retention | Biện pháp |
|---|---|---|
| Raw event ingress | Có cần lưu, hay chỉ xử lý streaming? | Không tạo bản sao lâu dài khi không cần |
| Landing/staging | Cần bao lâu để xử lý và khắc phục lỗi? | TTL, cleanup, giới hạn quyền |
| Detailed analytics dataset | Có mục đích thật sự đòi record-level history? | Hạn scope, review định kỳ |
| Aggregate report | Cần giữ kỳ báo cáo nào để so sánh? | Chính sách reporting và khả năng suy luận |
| Dashboard/query cache | Có cần cache lâu hoặc theo user không? | TTL, invalidation, scope-aware access |
| Model feature/embedding | Có tái liên kết về chủ thể không? | Lineage, mục đích, retention riêng |
| Export/CSV/partner | Ai giữ và khi nào xóa? | Recipient register, hợp đồng, xác nhận xử lý |
| Backup | Khi nào hết hạn, xử lý khi restore? | Backup lifecycle và reapply deletion/ACL |

Không có con số “giữ raw analytics đúng X ngày” áp dụng cho mọi hoạt động. Thời hạn phải dựa trên mục đích, nghĩa vụ, giá trị của số liệu, khả năng kỹ thuật và chính sách áp dụng.

### 12.2. Xóa nguồn và dữ liệu phân tích phái sinh

Khi có yêu cầu xử lý/xóa dữ liệu hợp lệ, hãy xác định:

1. Dataset chi tiết nào còn record liên kết với chủ thể?
2. Có bảng JOIN, feature, search/vector index, event replay hoặc cache nào cần cập nhật/xóa?
3. Aggregate có còn thông tin có thể liên kết/suy ra cá nhân không?
4. Có bản export/nhà cung cấp nào đã nhận dữ liệu phải xử lý theo phạm vi cam kết không?
5. Những backup nào có bản ghi cũ, và cơ chế ngăn **tái xuất** sau restore là gì?
6. Có nghĩa vụ lưu giữ hợp lệ nào hạn chế việc xóa ngay không?

**Không mặc định mọi aggregate đều phải xóa từng khi có yêu cầu đối với dữ liệu nguồn**, cũng không mặc định mọi aggregate vô danh. Quyết định phụ thuộc nội dung đầu ra, khả năng liên kết, nghĩa vụ và cơ sở xử lý áp dụng. Cần ghi trạng thái và bằng chứng cho các đích liên quan.

### 12.3. Ví dụ tracking trạng thái

~~~yaml
case_id: analytics-delete-2026-014
source_ref: customer-record-opaque-42
scope_review: completed
targets:
  - asset: commerce.customers
    status: verified_under_policy
  - asset: analytics.raw_events
    status: pending_verification
  - asset: analytics.customer_features
    status: pending_verification
  - asset: analytics.monthly_aggregate
    status: evaluated_under_aggregation_policy
  - asset: dashboard_cache
    status: scheduled_for_invalidation
  - asset: analytics_vendor_export
    status: recipient_follow_up_required
  - asset: backup_store
    status: controlled_retention_and_restore_gate
case_status: not_fully_verified
~~~

Các trạng thái này là minh họa, không phải bằng chứng đã xóa. Không tuyên bố **completed everywhere** khi có đích chưa được xác minh.

## 13. Analytics SDK và bên thứ ba: giảm dữ liệu ngoài phạm vi tin cậy

Nếu ứng dụng gửi analytics đến SaaS, cần quản lý bên nhận, nơi xử lý, điều kiện lưu và những bản phụ mà provider có thể tạo.

### 13.1. Checklist trước khi kết nối nhà cung cấp

- Mục đích analytics cụ thể là gì? Tính năng nào thật sự cần?
- Event/field nào được gửi **theo mặc định**, kể cả IP và URL?
- Có auto-capture form, session replay, heatmap hoặc error body không?
- Có thể tắt hoặc giới hạn collection tại **nguồn** không?
- Dữ liệu được xử lý/lưu tại đâu, có bên nhận phụ hoặc subprocessors không?
- Có được phép chia sẻ cho mục đích khác hoặc sử dụng dữ liệu theo điều kiện dịch vụ nào?
- Retention, deletion/export và quyền truy cập của nhà cung cấp như thế nào?
- Có cần đồng ý/lựa chọn từ người dùng hoặc cơ sở xử lý khác theo quy định áp dụng không?
- Hệ thống có chuyển secret, token, query parameters hoặc PII qua đường tích hợp không?
- Khi ngừng provider, dữ liệu, SDK, khóa, jobs và bản sao cũ được xử lý ra sao?

Không suy đoán rằng nhà cung cấp “không lưu” chỉ vì tài liệu marketing nói dữ liệu “được ẩn danh”. Cần xem **cấu hình và điều kiện dịch vụ thực tế** cùng luồng mạng và nơi lưu.

### 13.2. Không đưa raw URL/query parameters khi không cần

URL có thể chứa `order_id`, email, invite token, search phrase hoặc session keys. Analytics theo page route thường chỉ cần **tên mẫu route** như `/orders/:id` thay vì URL đầy đủ.

~~~json
{
  "event": "page_view_count",
  "routeTemplate": "/orders/:id",
  "reportDay": "2026-11-30",
  "count": 1
}
~~~

Ngay cả một event đã giảm field cũng cần đánh giá người nhận và tần suất; không thu thêm unique ID hoặc referrer chỉ vì SDK hỗ trợ.

## 14. Analytics và AI/ML: giảm dữ liệu trước feature engineering và huấn luyện

Analytics có thể mở rộng sang phân nhóm, dự báo hoặc ML. Các quy trình này thường tạo:

- Feature tables chứa ID và hành vi người dùng.
- Dataset train/validation/test.
- Model checkpoint, embeddings và vector indexes.
- Notebook, sample export và experiment artifacts.
- Prompt, transcript, model input/output và evaluation logs.

### 14.1. Hỏi “mô hình cần gì” trước khi kéo dữ liệu

Một mô hình dự báo **khối lượng đơn theo tuần** có thể chỉ cần số liệu tổng theo chuỗi thời gian, không cần hồ sơ từng khách hàng. Một mô hình ở mức cá nhân có thể cần nhiều dữ liệu hơn nhưng phải có **mục đích, phạm vi và căn cứ riêng**, không tự kế thừa quyền từ nhiệm vụ báo cáo tổng hợp.

### 14.2. Feature engineering có thể tạo rủi ro liên kết

Feature `number_of_orders_last_30_days` gắn `customer_id` vẫn là dữ liệu về từng người. Một vector/embedding từ chat cũng có thể mang thông tin nhạy cảm dù không trực tiếp chứa câu văn gốc. Vì vậy:

- Chỉ tạo feature cần thiết cho mục tiêu đã duyệt.
- Giảm độ chi tiết hoặc tổng hợp khi có thể.
- Giới hạn quyền train/evaluate/inference và truy xuất feature.
- Không log raw rows, prompt hoặc secret khi không cần.
- Kiểm soát copy trong notebook, object storage và provider.
- Có lineage và chính sách xử lý khi dữ liệu nguồn thay đổi hoặc hết mục đích.

### 14.3. Không tái dùng dữ liệu chỉ vì sẵn trong warehouse

Việc “dữ liệu đã nằm trong warehouse” không tự tạo quyền dùng cho một mô hình mới, quảng cáo mới hoặc chia sẻ với bên nhận mới. Cần **purpose change review**, đánh giá nhãn, người nhận, rủi ro và vòng đời của output.

## 15. Bảo đảm độ đúng, khả năng kiểm toán và tính tái lập với ít dữ liệu hơn

Một phản đối thường gặp là “không giữ raw thì không thể giải thích kết quả”. Có thể thiết kế **reproducibility** mà không copy vô hạn mọi bản ghi.

### 15.1. Những thứ có thể lưu thay vì bản thô

- Metric definition, business rules và SQL/query version.
- Nguồn và schema version, thời điểm truy vấn.
- Data quality statistics: tỷ lệ null, số event trùng, số bản ghi loại khỏi mẫu số.
- Version của hợp đồng dữ liệu và chính sách classification.
- Aggregation outputs và quyền đã được duyệt.
- Chữ ký/hash của artifact hoặc tham chiếu immutable theo thiết kế khi thích hợp, không coi hash là dữ liệu vô danh.
- Lineage/source snapshot reference nếu thật sự cần tái lập và snapshot có retention hợp lệ.

Khi nghĩa vụ đối soát đòi giữ dữ liệu chi tiết, hãy **tách vùng restricted với mục đích rõ**, quyền hạn chế và thời hạn phù hợp, không tự mở cho mọi dashboard.

### 15.2. Kiểm tra sai lệch số liệu

Giảm trường hoặc aggregate sớm phải tránh:

- **Đếm trùng** cùng order do retry/event duplication.
- Đếm cả order `CANCELLED` vào denominator không phù hợp.
- Nhầm timezone dẫn đến lệch kỳ tháng.
- Bỏ dữ liệu có giá trị null một cách sai lệch.
- Sampling thiên lệch nhóm người hoạt động nhiều.
- Không phản ánh late-arriving events hoặc backfill.
- Thay đổi định nghĩa chỉ số nhưng không tăng version.

**Minimization thành công** cần đo cả dữ liệu dư đã giảm **và** chất lượng số liệu vẫn đáp ứng mục đích được phê duyệt.

## 16. Quy trình triển khai data minimization cho analytics

Một quy trình thực tế:

1. **Register use case:** business question, owner, purpose, recipient, hạn thời gian.
2. **Specify metrics:** định nghĩa phép tính, grain, filters, denominator và các trường cần.
3. **Classify source:** loại dữ liệu, nhãn, khả năng liên kết và nghĩa vụ áp dụng.
4. **Choose architecture:** API/view/compute near data/aggregate trước transfer; chỉ materialize khi cần.
5. **Define allowlist:** contract các field và event được phép, reject unknown fields.
6. **Set access and environment:** row/field authorization, nơi xử lý, vendor review, encryption và audit.
7. **Review output disclosure:** nhóm nhỏ, khả năng suy luận, danh sách người nhận và khả năng query lặp.
8. **Set lifecycle:** retention, cleanup tạm, xóa, backup/restore và copy registry.
9. **Validate with tests:** chức năng/độ đúng, dữ liệu dư không xuất hiện, access và deletion.
10. **Monitor & revalidate:** schema change, purpose change, new recipient, new model, policy/label updates.

~~~mermaid
flowchart TD
    U["Analytics use case"] --> M["Metric spec<br/>purpose + grain + fields"]
    M --> S["Source classification<br/>row + field scope"]
    S --> D{"Need raw records<br/>outside source?"}
    D -->|"Không"| A["Aggregate / project<br/>near source"]
    D -->|"Có căn cứ"| R["Restricted processing zone<br/>minimum scope + TTL"]
    R --> A
    A --> V["Quality + inference review"]
    V --> P{"Approved output?"}
    P -->|"Chưa"| F["Redesign grouping / access"]
    F --> A
    P -->|"Có"| W["Analytics destination<br/>contract + RBAC + lifecycle"]
    W --> L["Lineage + copy register<br/>retention + deletion"]
~~~

### 16.1. Policy gate cho một luồng analytics

~~~text
function approveAnalyticsFlow(request, source, policy):
    requireAuthenticatedRequester(request.actor)
    requireApprovedPurpose(request.purposeId)
    metric = validateMetricSpecification(request.metricId)

    requiredFields = deriveFieldsFromMetric(metric)
    sourceLabels = classifyRelevantSourceData(source, requiredFields)

    assert request.requestedFields subset_of requiredFields
    assert request.rowScope matches approvedBusinessScope
    assert request.destination is registeredAndApproved

    alternatives = assessAggregationAndNoCopyOptions(
        metric, source, request.latencyRequirements
    )

    if alternatives.supportNoPersistentRawCopy:
        plan = useNearSourceAggregation(alternatives)
    else:
        requireExplicitJustificationForRawCopy(request)
        plan = restrictedTemporaryProcessing(
            fields=requiredFields,
            authorizedRows=request.rowScope,
            owner=request.owner,
            retention=request.retentionRef
        )

    output = evaluateOutputDisclosureRisks(plan, metric)
    requireRecipientAndPurposeReview(output, request.destination)
    requireLifecycleAndDeletionPlan(plan, output)

    registerDataContractAndLineage(plan, output, policy.version)
    return approvedPlanWithEnforcementTests(plan, output)
~~~

Đây là giả mã thiết kế, không phải trình thực thi tự động. `requiredFields` vẫn có thể phải bao gồm khóa khử trùng tạm hoặc biến hỗ trợ quality check; phải giải thích vì sao trường đó cần, không dùng “đã đưa trong code” làm căn cứ.

## 17. Mẫu hợp đồng dữ liệu cho reporting

Ví dụ YAML minh họa:

~~~yaml
contract_id: delivery-quality-reporting
version: 2026-11-30-v1
owner: delivery-analytics
business_question: late_delivery_rate_by_month_and_region
purpose:
  id: delivery_quality_reporting
  approved_recipients: [internal_operations]
source:
  asset_id: commerce.orders
  scope:
    status_in: [DELIVERED]
    report_window: approved_period_only
  source_fields_for_computation:
    - promised_delivery_at
    - delivered_at
    - region_group
    - status
  dedup_key_if_needed: order_id_in_trusted_compute_only
  never_export:
    - customer_id
    - customer_name
    - email
    - phone
    - delivery_address
    - payment_reference
output:
  destination: analytics.delivery_monthly_quality
  grain: [report_month, broad_region]
  allowed_fields:
    - report_month
    - broad_region
    - eligible_orders
    - late_orders
    - late_delivery_rate
  small_group_and_inference_review: required
  export_requires_recipient_review: true
classification:
  source: confidential
  output_provisional: internal
  output_approval_status: pending_review
controls:
  row_scope: enforced_by_trusted_source
  field_allowlist: required
  reject_unknown_fields: true
  no_raw_payload_logging: true
  staging_cleanup: required
  vendor_transfer: prohibited_unless_separately_approved
lifecycle:
  retention_ref: policies/delivery-quality-reporting
  raw_intermediate_ttl_ref: policies/temporary-processing
  deletion_reconciliation: required
  restore_gate: reapply_current_policies
lineage:
  source_to_output_mapping: delivery-quality-transform-v2
  review_on:
    - metric_definition_change
    - schema_change
    - purpose_change
    - recipient_change
    - classification_change
    - retention_change
~~~

**Quan trọng:** trường `output_approval_status: pending_review` nghĩa là nhãn đầu ra vẫn chưa được duyệt; không được tự thay quyền warehouse dựa trên `output_provisional: internal`. Các giá trị và đường dẫn policy ở đây chỉ là ví dụ; phải có owner, tài liệu thực và enforcement trong hệ thống triển khai.

## 18. Kiểm thử: chứng minh analytics thật sự nhận ít dữ liệu hơn

Chỉ nhìn dashboard “không thấy email” là chưa đủ. Cần kiểm tra cả **payload gửi đi, quyền, nơi lưu, sự kiện lỗi và bản sao phái sinh**.

| Ca kiểm thử | Thiết lập | Kỳ vọng |
|---|---|---|
| Event SDK thêm field email | Developer thêm `email` vào event | Collector reject/quarantine vì ngoài allowlist |
| Auto-capture URL | Page URL chứa token trong query | Analytics chỉ nhận route template đã duyệt |
| New source schema column | Bảng nguồn thêm `customer_phone` | ETL không tự xuất qua `SELECT *` |
| Quét lưu lượng mạng | Client gửi event | Không có field/metadata bị cấm theo cấu hình |
| Duplicate delivery events | Một đơn có nhiều event retry | Metric không đếm một đơn thành nhiều |
| Null/timezone | Thời gian giao lệch múi giờ | Số liệu đúng định nghĩa và kỳ |
| Cross-tenant report | Analyst tenant A query | Không xem số liệu ngoài scope được duyệt |
| Drill-down | User dashboard yêu cầu xem đơn | Authorization ở nguồn/đích trước trả bản ghi |
| Small-group inference | Vùng chỉ có một chủ thể | Review/suppression/hạn quyền theo policy |
| Differencing | Hai filter gần giống nhau | Có biện pháp giảm suy luận qua query lặp |
| Raw staging | Job thành công hoặc thất bại | Cleanup/TTL được kiểm chứng, không raw copy vô hạn |
| Logs/APM | Pipeline phát exception | Không ghi PII/secret hoặc sample row |
| Analytics vendor | Gửi event ra SaaS | Đúng contract và không có trường/metadata không được phép |
| New purpose | Marketing muốn dùng dataset giao hàng | Purpose change review, không tự mở quyền |
| New recipient | File export gửi đối tác mới | Recipient review, giới hạn trường và thời gian |
| Hash identity | Email được hash để làm user key | Không coi tự động là anonymous/public |
| Feature store | ML pipeline dùng hành vi khách hàng | Chỉ feature được duyệt; lineage và retention |
| Delete record | Nguồn đã xử lý yêu cầu xóa | Các đích có trạng thái và bằng chứng theo policy |
| Restore backup | Khôi phục data warehouse từ snapshot | Reapply ACL/nhãn/deletion records trước sử dụng |
| Copy inventory | Phát hiện bucket không có owner | Được giới hạn/rà xét, không xem là copy hợp lệ |

### 18.1. Test với dữ liệu giả lập

~~~yaml
test_case: minimal_delivery_analytics
source_records:
  - order_id: ORD-TEST-1
    tenant_id: TENANT-TEST-A
    status: DELIVERED
    promised_delivery_at: 2026-11-10T00:00:00Z
    delivered_at: 2026-11-11T00:00:00Z
    region_group: REGION-A
    email: demo@example.invalid
    phone: "[SYNTHETIC_CONTACT]"
  - order_id: ORD-TEST-2
    tenant_id: TENANT-TEST-A
    status: DELIVERED
    promised_delivery_at: 2026-11-12T00:00:00Z
    delivered_at: 2026-11-12T00:00:00Z
    region_group: REGION-A
    email: sample@example.invalid
    phone: "[SYNTHETIC_CONTACT]"
expected_aggregate:
  eligible_orders: 2
  late_orders: 1
  late_delivery_rate: 0.5
expected_output_excludes:
  - order_id
  - tenant_id
  - email
  - phone
  - customer_name
  - delivery_address
~~~

Bộ dữ liệu chỉ có hai đơn để **kiểm tra phép tính và schema**, không đủ để kết luận bảng kết quả có thể được công bố rộng. Với môi trường thật, phải đánh giá nhóm nhỏ và khả năng suy luận trước khi cho người nhận xem.

### 18.2. Bất biến kiểm thử cho pipeline

~~~text
for each analytics_dataset in inventory:
    assert analytics_dataset.owner is not null
    assert analytics_dataset.purpose is approved
    assert analytics_dataset.field_contract is versioned
    assert analytics_dataset.recipient_scope is reviewed
    assert analytics_dataset.retention_policy_ref is not null
    assert analytics_dataset.lineage_ref is not null

for each event_or_output:
    assert fields(event_or_output) subset_of approved_allowlist
    assert no_prohibited_sensitive_fields(event_or_output)
    assert destination_is_approved(event_or_output)

for each raw_temporary_copy:
    assert access_controls_enforced(raw_temporary_copy)
    assert expiration_or_cleanup_job_exists(raw_temporary_copy)
    assert deletion_verification_is_recorded(raw_temporary_copy)
~~~

Đây là các **invariant mong muốn**, không phải mã chạy trực tiếp. Detector nhạy cảm vẫn có false negative; test field allowlist và policy source giúp giảm phụ thuộc vào việc nhận diện chuỗi nhạy cảm.

## 19. Tình huống thực hành: analytics cho nền tảng thương mại

Một hệ thống thương mại lưu:

~~~text
customers(
    customer_id, full_name, email, phone, home_address
)

orders(
    order_id, tenant_id, customer_id, status,
    order_total, placed_at, promised_delivery_at,
    delivered_at, delivery_address, region_group
)

support_chats(
    thread_id, tenant_id, customer_id,
    message_content, attachment_ref, created_at
)

product_catalog(
    product_id, category, published_price
)
~~~

Theo hệ phân loại mẫu: thông tin liên hệ và địa chỉ chi tiết cần bảo vệ ở mức Restricted; lịch sử giao dịch gắn mã khách hàng là Confidential; nội dung chat và attachment có thể chứa mức nhạy cảm khác nhau; thông tin sản phẩm đã công bố có thể Public.

### 19.1. Năm yêu cầu phân tích

**A — Delivery quality:** đội vận hành muốn biết tỷ lệ giao trễ theo tháng và nhóm vùng.

**B — Product trends:** đội sản phẩm muốn biết nhóm sản phẩm nào được xem/mua nhiều; SDK hiện gửi `user_id` lâu dài, full URL, IP và event body.

**C — Support quality:** nhóm hỗ trợ cần số ticket theo loại và thời gian giải quyết; dự án đề xuất gửi mọi transcript và ảnh hóa đơn đến một nhà cung cấp phân tích bên ngoài.

**D — Finance:** đội tài chính muốn tổng doanh thu theo tenant được phân công, hiện job copy toàn bộ `orders` vào warehouse.

**E — ML forecasting:** nhóm ML muốn dự báo lượng đơn tuần tới nhưng đề xuất tạo feature store chứa email, địa chỉ và lịch sử mỗi người.

### 19.2. Yêu cầu người học

1. Viết business question và metric specification cho từng yêu cầu.
2. Xác định **tập field tối thiểu**, những field chỉ cần xử lý tạm và những field tuyệt đối không cần đưa vào output.
3. Đề xuất **kiến trúc giảm dữ liệu trước transfer** cho ít nhất ba luồng.
4. Thiết kế một event contract cho product trends không tự thu thông tin cá nhân dư thừa.
5. Phân tích nguy cơ small-group disclosure khi báo cáo theo vùng hoặc tenant ít giao dịch.
6. Giải thích vì sao `hash(user_id)` không tự thành anonymous và khi nào có thể bỏ hoàn toàn user ID.
7. Đánh giá việc gửi transcript/file của support đến vendor: purpose, fields, recipient, retention và bản sao phái sinh.
8. Tạo YAML data contract cho một metric, gồm scope, nhãn, người nhận và vòng đời.
9. Thiết kế test khi source schema thêm cột `customer_phone`.
10. Đề xuất quy trình xử lý yêu cầu xóa ở nguồn, warehouse, feature store, logs, exports, vendor và backup.
11. Nêu phương án giữ khả năng giải thích số liệu mà không lưu raw dataset vô hạn.
12. Đề xuất chỉ số chứng minh dữ liệu analytics đã giảm và kết quả vẫn đúng.

### 19.3. Gợi ý giải pháp

| Nhu cầu | Dữ liệu thật sự phục vụ câu hỏi | Cách giảm dữ liệu |
|---|---|---|
| **A — Delivery** | Trạng thái đủ điều kiện, mốc giao/hẹn và nhóm vùng | Tính cờ trễ + aggregate theo tháng/vùng tại nguồn, bỏ liên hệ/địa chỉ |
| **B — Product** | Danh mục sản phẩm, kỳ đo, số lượt hoặc số đơn | Hạn chế user ID bền vững, URL query, IP, raw payload; event allowlist |
| **C — Support** | Loại ticket, thời gian xử lý, trạng thái đóng | Lưu metric/topic đã duyệt; không gửi transcript/ảnh hóa đơn nếu không cần |
| **D — Finance** | Tổng order amount theo kỳ và tenant được phép | Phép tổng hợp row-scoped, không full customer export |
| **E — Forecasting** | Chuỗi thời gian số đơn và biến giải thích đủ căn cứ | Ưu tiên aggregate time series, không tạo feature cá nhân nếu mục tiêu không yêu cầu |

### 19.4. Ví dụ SQL cho Finance

~~~sql
SELECT
    tenant_id,
    DATE_TRUNC('month', placed_at) AS report_month,
    SUM(order_total) AS revenue_total
FROM orders_for_approved_finance
WHERE status = 'COMPLETED'
  AND placed_at >= :start_at
  AND placed_at < :end_at
GROUP BY tenant_id, DATE_TRUNC('month', placed_at);
~~~

`orders_for_approved_finance` là nguồn giả định đã scope đúng tenant và purpose, không phải bảng cho mọi người dùng truy vấn. Dữ liệu đầu ra còn `tenant_id` nên vẫn cần row-level access và recipient review. Hãy xác định quy ước doanh thu của tổ chức (đơn hoàn tất, hoàn trả, thuế, chiết khấu, tiền tệ…) trước khi dùng phép `SUM` trong vận hành thực tế.

### 19.5. Tiêu chí đạt

Một lời giải tốt chứng minh được:

- **Tại sao mỗi field được đưa vào analytics là cần thiết** cho phép tính đã duyệt.
- Các điểm sao chép dữ liệu thô đã được loại bỏ hoặc giảm tối đa theo nhu cầu thực.
- Dữ liệu không bị mở rộng mục đích/recipient do tích hợp sẵn với warehouse hoặc vendor.
- Output không tự được công bố khi còn nguy cơ suy luận hay liên kết.
- Dataset còn có owner, label, quyền, retention, lineage và khả năng kiểm chứng xóa.
- Chất lượng metric vẫn được kiểm tra sau khi thay đổi pipeline.

## 20. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| “Thu mọi thứ, lọc ở dashboard” | Raw PII đã đi qua nhiều vùng lưu và bên nhận | Project/aggregate trước transfer |
| Không có metric specification | Không chứng minh được trường nào cần | Map business question → metric → fields |
| Gửi toàn bộ request body qua analytics SDK | Ghi nhận secret, liên hệ, tài khoản | Event contract và deny unknown fields |
| Không kiểm tra auto-capture metadata | IP/URL/session replay đi ngoài dự kiến | Audit SDK config và network egress |
| Coi hash ID là anonymous | Có thể tiếp tục nhận diện và nối hành vi | Bỏ ID nếu không cần; đánh giá linkability |
| Coi aggregate luôn vô danh | Nhóm nhỏ và query chênh lệch tiết lộ dữ liệu | Disclosure review, giới hạn truy vấn/nhóm |
| Chỉ dùng suppression với ngưỡng tùy tiện | Không bảo vệ khỏi mọi phép suy luận | Threat model, nhiều lớp kiểm soát |
| Thêm noise rồi gọi differential privacy | Không có bảo đảm toán học thực tế | Thiết kế/đánh giá contribution và privacy budget |
| Sampling nhưng vẫn giữ raw PII | Giảm dung lượng nhưng không giảm nhu cầu xử lý từng người | Field minimization trước sampling |
| ETL dùng `SELECT *` | Cột mới chảy thẳng sang warehouse | Schema allowlist và kiểm thử hồi quy |
| JOIN hai nguồn để làm “future analytics” | Tạo hồ sơ chi tiết ngoài purpose | Review mục đích và rủi ro tổ hợp |
| Data mart có nhãn thấp tự động | Đánh giá thiếu linkability và nguồn | Output classification với evidence |
| Dashboard lọc nhưng warehouse mở rộng | User query/export raw bên dưới | Enforce row/field permissions ở đích |
| Dùng CSV export thay shared data mart | Nhiều bản sao khó thu hồi | Hạn export, owner và retention |
| Gửi transcript/file cho vendor để đếm ticket | Bên thứ ba thấy dữ liệu không cần | Tính metric/topic tại vùng tin cậy |
| Giữ staging vô thời hạn “để debug” | Dữ liệu dư trở thành kho ngầm | TTL, cleanup khi fail/retry, evidence riêng nếu cần |
| Chỉ xóa primary | Feature/index/vendor còn dữ liệu | Data map và deletion reconciliation |
| Quên backup khi xóa/restore | Bản ghi/ACL cũ có thể tái xuất | Lifecycle và restore gate |
| Dùng ít dữ liệu nhưng metric sai | Quyết định nghiệp vụ sai, giảm độ tin cậy | Test denominator, dedup, timezone và dữ liệu đến trễ |
| Thấy warehouse sẵn có rồi tái dùng cho mục đích mới | Mở rộng xử lý ngoài review | Purpose change và recipient review |
| Đo thành công chỉ bằng số GB giảm | Có thể mất dữ liệu cần đối soát hoặc không giảm field nhạy cảm | Kết hợp necessity, quality, lifecycle và access coverage |

## 21. Checklist triển khai giảm dữ liệu đưa vào analytics

- [ ] Mỗi luồng analytics có business question, owner, purpose và người nhận cụ thể.
- [ ] Có metric specification rõ mẫu số/tử số, grain, filters và thời gian.
- [ ] Từng field được map tới nhu cầu phép tính, không chỉ “có thể hữu ích”.
- [ ] Đã xem giải pháp aggregate/projection tại nguồn trước khi copy raw.
- [ ] Chỉ thu/truyền trường và bản ghi cần cho mục đích đã được duyệt.
- [ ] Analytics event có schema allowlist, type validation và version.
- [ ] Unknown field và raw sensitive payload bị từ chối hoặc review theo policy.
- [ ] Đã kiểm tra metadata mặc định của SDK: IP, URL, session ID, replay, form fields.
- [ ] Không chuyển secret, token, email, địa chỉ hoặc raw chat nếu phép tính không cần.
- [ ] Data contract quy định destination và recipient, không cho gửi đến nhà cung cấp tự động.
- [ ] Khi cần ID để khử trùng hoặc tính số chủ thể, ID được xử lý tối thiểu trong vùng tin cậy.
- [ ] Không coi hashing, tokenization, encryption hay pseudonymization tự tạo ẩn danh.
- [ ] Có đánh giá small-group disclosure, linkability, segmentation và query differencing.
- [ ] Sampling có phương pháp và kiểm thử sai lệch; không dùng sampling thay field minimization.
- [ ] Có row-level và field-level access ở warehouse, BI, search và export.
- [ ] Staging, cache, logs, queue, feature store và notebook có scope/TTL phù hợp.
- [ ] Data lineage, classification và output approval được ghi cho mọi dataset cần quản lý.
- [ ] Mục đích mới và người nhận mới phải được review trước khi dùng lại dataset.
- [ ] Retention có căn cứ; xóa/giới hạn sử dụng được đối soát ở nguồn, đích và bản sao.
- [ ] Backup/restore tái áp ACL, label và deletion decisions hiện hành khi cần.
- [ ] Không tự tuyên bố đã xóa mọi nơi khi vẫn có đích `pending_verification`.
- [ ] Test phát hiện cột mới từ source không lọt qua analytics pipeline.
- [ ] Có kiểm thử độ đúng metric: đếm trùng, null, timezone, trạng thái, backfill và sampling bias.
- [ ] Đo việc giảm field/bản sao nhạy cảm cùng chất lượng báo cáo, không chỉ giảm dung lượng.
- [ ] Review lại khi schema, metric, purpose, recipient, vendor hoặc chính sách thay đổi.

**Điểm cần ghi nhớ:** *Giảm dữ liệu đưa vào analytics* bắt đầu bằng **câu hỏi cần trả lời**, không phải khả năng trích xuất dữ liệu. Khi xác định metric và trường tối thiểu, tổ chức có thể **lọc, tổng hợp và kiểm soát tại nguồn** để tránh đưa PII, bí mật và bản ghi chi tiết không cần thiết qua nhiều lớp ETL, warehouse, dashboard và nhà cung cấp. Các kỹ thuật biến đổi giúp giảm rủi ro nhưng không tự tạo ẩn danh; cần đánh giá **khả năng suy luận, quyền, mục đích, nhãn, retention và xóa**. Analytics tốt là analytics **đủ dữ liệu để đúng, nhưng không xử lý nhiều hơn mức có thể giải trình**.

