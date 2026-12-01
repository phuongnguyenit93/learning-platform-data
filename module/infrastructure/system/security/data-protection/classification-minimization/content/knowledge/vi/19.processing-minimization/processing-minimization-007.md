# Tính toán tại nguồn: giảm di chuyển dữ liệu và giới hạn phạm vi xử lý

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **tính toán tại nguồn** (*compute at source*, *data-local processing*) trong **minimization xử lý**, phân biệt với việc chỉ lưu dữ liệu tại nguồn hoặc chỉ mã hóa đường truyền.
2. Xác định **dữ liệu gốc**, **ranh giới xử lý tin cậy**, **mục đích**, **bên nhận** và **kết quả tối thiểu** để quyết định phần tính toán nào nên thực hiện gần nơi dữ liệu đang được bảo vệ.
3. Thiết kế **lọc bản ghi, chọn cột, biến đổi, tổng hợp, kiểm tra điều kiện và giảm độ chi tiết** tại nguồn trước khi dữ liệu đi qua API, event, ETL hoặc hệ thống bên ngoài.
4. Đánh giá ưu điểm và giới hạn của **query pushdown, edge/on-device processing, federated queries/analytics, secure aggregation** và các kỹ thuật xử lý tại chỗ.
5. Kết hợp tính toán tại nguồn với **data classification, labeling, purpose limitation, least privilege, masking, retention, xóa và kiểm soát các bản sao**.
6. Nhận diện rủi ro vẫn còn sau khi xử lý tại nguồn: **tái nhận diện từ kết quả, nhóm quá nhỏ, truy vấn lặp, log SQL, intermediate files, cache, model output** và quyền của hệ thống gọi.
7. Viết contract, SQL, pseudocode, ví dụ Spring Boot, test bảo mật và checklist để chứng minh **raw data không bị chuyển ra ngoài ranh giới nếu không cần thiết**.

> **Nguyên tắc:** Nếu bên nhận chỉ cần một **kết quả**, hãy xem liệu kết quả đó có thể được tính **trong ranh giới đang giữ dữ liệu nguồn** rồi chỉ xuất **biểu diễn tối thiểu** hay không. **Tính toán tại nguồn không đồng nghĩa dữ liệu an toàn tuyệt đối**: mục đích, quyền, độ chi tiết kết quả và vòng đời bản sao vẫn phải được kiểm soát.

Bài thuộc chương **Minimization xử lý** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê và nhãn nhạy cảm tới mục đích, phạm vi chia sẻ, masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Tính toán tại nguồn là gì?

**Tính toán tại nguồn** là cách tổ chức xử lý trong đó dữ liệu được **lọc, kiểm tra, biến đổi hoặc tổng hợp tại nơi đang lưu hoặc trong một ranh giới xử lý gần nguồn được phép**, trước khi đưa phần kết quả cần thiết sang hệ thống khác.

Ví dụ: bộ phận báo cáo muốn biết **số đơn hàng theo nhóm sản phẩm và tuần**.

**Cách chuyển nhiều dữ liệu không cần:**

1. ETL đọc toàn bộ bảng orders.
2. Chuyển mã đơn, địa chỉ, email, ghi chú và thông tin giao dịch sang kho phân tích.
3. Warehouse mới nhóm theo tuần và nhóm sản phẩm.
4. Dashboard cuối cùng chỉ hiển thị số đếm.

**Cách giảm xử lý và chia sẻ:**

1. Workload phân tích được cấp quyền thực hiện một phép tổng hợp đã duyệt trong ranh giới dữ liệu nguồn.
2. Query đọc chỉ các thuộc tính cần để tính **nhóm sản phẩm, tuần và count**.
3. Bên nhận chỉ nhận **bảng tổng hợp đã đánh giá về khả năng nhận diện và mục đích**.
4. Email, địa chỉ và ghi chú không rời khỏi vùng lưu nguồn vì báo cáo này không cần chúng.

Sự khác nhau không chỉ là vị trí CPU; quan trọng là **dữ liệu nào thực sự được đọc, biến đổi, gửi, ghi log, lưu và truy cập**.

### 1.1. “Nguồn” là gì?

Nguồn có thể là:

- Database nghiệp vụ nơi dữ liệu được ghi nhận.
- Data lake có kho dữ liệu gốc được bảo vệ.
- Dịch vụ chuyên trách quản lý một loại thông tin.
- Thiết bị người dùng, cảm biến hoặc edge gateway.
- Kho dữ liệu của một tổ chức/đơn vị không được phép xuất raw records.
- Môi trường được cô lập để thực hiện truy vấn hoặc phép tính được kiểm soát.

**Nguồn không nhất thiết chỉ là máy chủ đầu tiên thu thập dữ liệu.** Ranh giới quyết định thường là **nơi đã có quyền, dữ liệu và biện pháp bảo vệ thích hợp**. Nếu di chuyển dữ liệu từ production database tới một cluster “gần đó” nhưng mở quyền cho hàng chục người hoặc giữ bản copy không giới hạn, thiết kế chưa thực sự giảm rủi ro.

### 1.2. Xác định ranh giới xử lý

Một **trust boundary** mô tả phạm vi mà trong đó quyền truy cập, dịch vụ, danh tính workload, key management, logging, retention và chính sách sử dụng đã được kiểm soát.

Cần hỏi:

- Dữ liệu raw nằm ở hệ thống nào?
- Ai có quyền truy cập bên trong ranh giới?
- Thành phần tính toán chạy dưới danh tính nào?
- Có ghi intermediate table, temporary file hoặc cache không?
- Kết quả đi đến hệ thống nào, vì mục đích gì?
- Có những đường xuất khác (backup, log, exception, trace, event, query history) không?

Không nên mô tả “đã tính tại nguồn” nếu thực tế raw data được copy sang một vùng xử lý không được quản trị.

## 2. Compute-at-source nằm ở đâu trong data minimization?

Có ba nhóm quyết định khác nhau nhưng phải phối hợp:

| Giai đoạn | Câu hỏi | Ví dụ |
|---|---|---|
| **Collection minimization** | Có cần thu raw field này không? | Không thu lịch sử GPS khi chỉ cần tìm cửa hàng gần |
| **Processing minimization** | Có cần chuyển và xử lý toàn bộ raw field ở hệ khác không? | Tính vùng tại nơi giữ địa chỉ, chỉ gửi mã vùng khi phù hợp |
| **Storage minimization** | Kết quả, dữ liệu gốc và bản tạm được giữ bao lâu? | Không lưu raw request hoặc bảng staging không cần |

Ngoài ra:

- **Classification/labeling** xác định category, sensitivity và các quy tắc xử lý cần thiết.
- **Access minimization** giới hạn chủ thể, field, record và thao tác.
- **Purpose limitation** ràng buộc kết quả với nhiệm vụ đã được phép.
- **Masking/redaction** điều chỉnh biểu diễn được cung cấp.
- **Deletion/retention** xử lý kết thúc vòng đời cho cả raw và derived data.

### 2.1. Một phép tính tại nguồn chưa chắc là minimization

Nếu báo cáo chỉ cần count, nhưng service tại nguồn đọc toàn bộ hồ sơ khách, tạo file CSV tạm rồi xóa file sau khi tổng hợp, thì dữ liệu raw đã bị **xử lý và tạo thêm bề mặt rủi ro** không cần thiết.

Nên dùng:

- **Column projection** thay SELECT toàn bộ cột.
- **Row filtering** thay quét toàn bộ customer history khi chỉ xét phạm vi cụ thể.
- **Aggregation/derivation** theo mục đích.
- **Output allowlist** để chỉ gửi thuộc tính được duyệt.
- **No raw debug output** ở log hoặc exception.

### 2.2. So sánh “chuyển dữ liệu” và “chuyển phép tính”

| Tiêu chí | Chuyển raw data sang nơi nhận | Tính toán tại nguồn, gửi kết quả |
|---|---|---|
| Dữ liệu qua mạng | Có thể gồm nhiều field/bản ghi | Có thể chỉ gồm kết quả được duyệt |
| Bản sao raw | Thường tăng nếu có warehouse/staging | Có thể tránh phát sinh ở hệ nhận |
| Phân quyền | Cần quản trị raw ở nhiều nơi | Tập trung raw trong boundary được phép |
| Retention | Có nhiều kho cần dọn | Raw có thể giữ một nguồn; output có chính sách riêng |
| Hiệu năng | Thuận tiện cho phân tích linh hoạt nhưng truyền dữ liệu lớn | Giảm truyền dữ liệu; có thể tăng tải nguồn |
| Tính năng | Bên nhận phân tích tự do hơn | Cần thiết kế các phép tính/contract đã duyệt |
| Rủi ro riêng tư | Bề mặt dữ liệu rộng | Vẫn có thể lộ qua kết quả hoặc truy vấn |
| Khả năng kiểm toán | Khó biết từng bản copy dùng raw ra sao | Có thể audit phép tính và kết quả ở điểm xuất |

Không có một phương án tối ưu cho mọi trường hợp. Mục tiêu là **giảm dữ liệu di chuyển và được xử lý ngoài phạm vi cần thiết**, trong khi vẫn đáp ứng chất lượng, thời gian và độ tin cậy của nghiệp vụ.

## 3. Mô hình quyết định theo mục đích: Input → Operation → Output

Trước khi triển khai hãy mô tả:

~~~text
Purpose:       Kết quả nghiệp vụ cần tạo
Raw inputs:    Những trường thực sự cần cho phép tính
Operation:     Filter / join / derive / compare / aggregate
Execution:     Ranh giới nguồn và workload được phép
Output:        Biểu diễn tối thiểu bên nhận cần
Recipients:    Chủ thể/hệ thống được nhận
Retention:     Dữ liệu input, intermediate và output giữ đến đâu
Evidence:      Cách xác minh không phát tán raw data
~~~

### 3.1. Ví dụ: báo cáo đơn hàng

| Thuộc tính | Quyết định |
|---|---|
| Purpose | OPERATIONS_REPORTING |
| Outcome | Số đơn đã hoàn thành theo nhóm sản phẩm và tuần |
| Raw inputs | product_group, completed_at, trạng thái nếu cần |
| Không cần đọc/đưa ra | customer_email, shipping_address, support_note |
| Operation | Lọc đơn hợp lệ, nhóm theo sản phẩm và tuần, COUNT |
| Execution | View/job trong boundary dữ liệu nguồn được duyệt |
| Output | product_group, report_week, order_count |
| Recipient | Reporting workload được phê duyệt |
| Retention | Chính sách riêng cho dataset tổng hợp |
| Risk review | Nhóm nhỏ, khả năng kết hợp với dữ liệu khác |

Nếu kết quả thực tế chỉ dùng **tổng số**, không đưa ra **các row order_id** “để kiểm tra lại” theo mặc định.

### 3.2. Ví dụ: xác minh điều kiện tuổi

Một hệ thống có thể cần biết **đạt ngưỡng tuổi hay chưa** cho một chức năng. Nếu điều kiện xác minh cho phép, thành phần chuyên trách có thể trả:

~~~json
{
  "eligibility_reference": "DEMO_VERIFICATION_01",
  "eligible": true
}
~~~

Thay vì gửi ngày sinh/ảnh giấy tờ cho mọi service.

Tuy nhiên, bản thân dịch vụ xác minh vẫn cần đánh giá **dữ liệu thu, độ tin cậy kết quả, khả năng gian lận, các nghĩa vụ áp dụng và retention**. Không khẳng định mọi hệ thống đều có thể dùng một boolean thay tài liệu gốc.

### 3.3. Mục đích không được xác lập bằng lời tự khai của client

Một client gửi **purpose=ANALYTICS** không tự khiến truy vấn vào thông tin cá nhân trở nên hợp lệ. Purpose phải được gắn với **workflow và policy đã được phê duyệt**, actor được xác thực và phép tính đã được cấp quyền.

## 4. Các chiều có thể tối thiểu hóa khi xử lý tại nguồn

Không chỉ đếm số byte truyền qua mạng.

| Chiều | Cách giảm | Ví dụ |
|---|---|---|
| **Số field** | Chọn cột cần thiết | Không tải customer_email để đếm đơn |
| **Số bản ghi** | Filter theo scope/time | Chỉ xét đơn thuộc kỳ báo cáo |
| **Độ chi tiết** | Derive/aggregate | Dùng vùng giao thay địa chỉ chi tiết |
| **Thời gian xử lý** | Tính đúng lúc, giải phóng state | Không giữ bảng tạm cả năm |
| **Số bên nhận** | Chỉ gửi cho recipient cần | BI nhận aggregate, không nhận raw |
| **Số bản sao** | Tránh staging/raw export | Không dump bảng vào object storage |
| **Quyền truy cập** | Field/row scope, service identity | Role report không SELECT raw contacts |
| **Thời hạn lưu** | TTL/purge theo mục đích | Xóa temporary result đúng policy |
| **Mức độ liên kết** | Không đưa stable ID khi không cần | Không gửi order_id kèm tổng hợp |
| **Khả năng suy luận** | Review nhóm nhỏ và repeated queries | Không công bố count nhóm một người |

Các chiều này có thể xung đột. Ví dụ tăng mức tổng hợp giảm chi tiết, nhưng nếu lọc một nhóm hiếm thì kết quả vẫn tiết lộ hành vi cá nhân. Cần xem **nội dung, ngữ cảnh và khả năng kết hợp**, không chỉ cấu trúc dữ liệu.

## 5. Luồng tham chiếu: compute trong boundary nguồn

~~~mermaid
flowchart LR
    A["Ứng dụng/BI yêu cầu kết quả"] --> B["API xác thực + Purpose Policy"]
    B --> C["Check operation, scope, labels, recipient"]
    C --> D["Workload xử lý trong boundary nguồn"]
    D --> E[("Source data: raw classified fields")]
    E --> F["Filter + projection + derivation"]
    F --> G["Disclosure/aggregation review"]
    G --> H["Approved minimal output"]
    H --> I["Recipient / reporting view"]
    D --> J["Safe audit metadata"]
    E --> K[("Backup theo policy nguồn")]
    H --> L["Output retention / deletion"]
~~~

**Điểm mấu chốt:** raw data không được trả từ E thẳng đến I chỉ vì recipient có một tài khoản truy cập mạng. Những thao tác F và G phải được thực hiện dưới danh tính và quyền được phê duyệt.

### 5.1. Data contract của phép tính

Một phép tính có thể được biểu diễn là:

- **Input assets và field allowlist**.
- **Allowed operations**: COUNT, SUM, VALIDATE, DERIVE_ZONE...
- **Record scope**: tenant, thời gian, transaction đã được phân quyền.
- **Output schema và classification**.
- **Maximum precision/allowed groupings** nếu cần.
- **Recipients và export policy**.
- **Logging/retention rules**.
- **Version và approval references**.

**Phê duyệt một SQL job** không đồng nghĩa cho phép job thực hiện truy vấn tùy ý mới khi schema thay đổi.

### 5.2. Điểm kiểm soát nằm ở đâu?

Có thể ở:

- Database view, stored procedure hoặc materialized aggregate.
- Query service ở cùng boundary.
- Data access layer với projection và authorization.
- Edge gateway hoặc ứng dụng thiết bị.
- Federated query gateway.
- Compute sandbox được cô lập và được cấp quyền theo nhiệm vụ.
- Policy enforcement tại API/export.

Không nhất thiết phải triển khai một nền tảng riêng chỉ để dùng thuật ngữ compute-at-source.

## 6. Query pushdown: lọc và tổng hợp ngay trong database

**Predicate pushdown** đẩy điều kiện lọc tới tầng đọc; **projection pushdown** chỉ yêu cầu các cột cần; **aggregation pushdown** đưa phép nhóm/tổng hợp tới nơi dữ liệu được lưu.

### 6.1. Anti-pattern: tải toàn bộ hàng rồi mới lọc

~~~sql
-- Ví dụ nguy cơ: kết quả có cả những trường không cần.
SELECT *
FROM orders;
~~~

Nếu ứng dụng tải tất cả hàng vào bộ nhớ rồi mới lọc theo kỳ, nhiều dữ liệu có thể đi qua mạng, ORM, logs và heap ngoài nhu cầu.

### 6.2. Lọc, chọn cột và tổng hợp tại nguồn

~~~sql
-- Minh họa cú pháp PostgreSQL-like. Quyền và policy cần cấu hình riêng.
SELECT
    product_group,
    DATE_TRUNC('week', completed_at) AS report_week,
    COUNT(*) AS order_count
FROM orders
WHERE order_status = 'COMPLETED'
  AND completed_at >= :start_time
  AND completed_at < :end_time
GROUP BY
    product_group,
    DATE_TRUNC('week', completed_at);
~~~

Query này chỉ trả **nhóm, tuần và số đếm**, thay vì tất cả field. Tuy nhiên database engine vẫn phải truy cập những thuộc tính phục vụ phép tính; quyền service account và đường truy cập tới dữ liệu nguồn vẫn cần được kiểm soát.

### 6.3. Chọn đúng cột cũng áp dụng cho từng bản ghi

Khi API cần trạng thái đơn:

~~~sql
SELECT order_id, order_status
FROM orders
WHERE order_id = :order_id
  AND customer_id = :authenticated_customer_id;
~~~

So với:

~~~sql
SELECT *
FROM orders
WHERE order_id = :order_id;
~~~

Câu đầu vừa giảm field vừa giới hạn record theo chủ thể đã xác thực. Tuy nhiên giá trị **authenticated_customer_id** phải đến từ **security context tin cậy**, không lấy trực tiếp từ tham số client rồi coi là quyền.

### 6.4. Query pushdown không tự kiểm soát disclosure

Một đối tác có thể yêu cầu:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE customer_email = :specific_email;
~~~

Dù chỉ trả một con số, câu trả lời **0/1** có thể tiết lộ một người có giao dịch hay không. Vì vậy cần **phê duyệt phép truy vấn, groupings, filters, số lượng request và đối tượng nhận**, không chỉ tối ưu vị trí chạy câu SQL.

### 6.5. Sự khác nhau giữa chỉ số kỹ thuật và riêng tư

- **Bytes scanned** thấp có thể tốt cho hiệu năng, nhưng không tự chứng minh không đọc field nhạy cảm.
- **Bytes transferred** thấp giảm đường truyền raw nhưng một kết quả nhỏ vẫn có thể cực kỳ nhạy cảm.
- **Query duration** ngắn không chứng minh truy vấn đúng purpose.
- **Chỉ SELECT aggregate** không tự đồng nghĩa kết quả ẩn danh.

Đánh giá quyền và rủi ro của **output** là bước độc lập.

## 7. Thiết kế aggregation tại nguồn mà không để lộ nhóm nhỏ

### 7.1. Kịch bản nhóm một người

Báo cáo “số đơn theo mã vùng/tuần” có thể tạo:

| Vùng | Tuần | Số đơn |
|---|---|---:|
| ZONE_A | W1 | 318 |
| ZONE_B | W1 | 2 |
| ZONE_C | W1 | 1 |

**ZONE_C/W1** có thể tương ứng một cá nhân hoặc giao dịch dễ nhận biết qua thông tin khác. Raw address không rời boundary nhưng kết quả vẫn có khả năng tiết lộ.

### 7.2. Biện pháp có thể cân nhắc

- Dùng vùng rộng hơn hoặc kỳ dài hơn khi vẫn đáp ứng outcome.
- Thiết lập tiêu chí **minimum cohort size** đã được đánh giá cho mục đích.
- Suppress nhóm quá nhỏ hoặc kết hợp nhóm phù hợp.
- Giới hạn drill-down/filter tuỳ ý.
- Không cho nhiều truy vấn chồng lấn dễ suy ra hiệu số.
- Kiểm soát khối lượng/tần suất query và quyền truy vấn.
- Xem xét phương pháp bảo vệ thống kê như **differential privacy** nếu phù hợp.

**Một ngưỡng k duy nhất không bảo đảm không tái nhận diện**. Nếu k nhỏ, dữ liệu hiếm hoặc có truy vấn lặp/chênh lệch, vẫn có thể suy ra thông tin. Ngưỡng và phương pháp cần đánh giá theo bài toán thật.

### 7.3. Ví dụ query có suppression cơ bản

~~~sql
-- Pseudocode SQL: threshold là tham số chính sách đã được duyệt.
SELECT
    delivery_zone,
    reporting_week,
    CASE
      WHEN COUNT(*) >= :approved_min_group_size
      THEN COUNT(*)
      ELSE NULL
    END AS disclosed_order_count
FROM approved_order_reporting_source
WHERE reporting_week >= :from_week
  AND reporting_week < :to_week
GROUP BY delivery_zone, reporting_week;
~~~

Kết quả NULL hoặc nhãn suppressed cần được xử lý nhất quán; việc trả **danh sách đầy đủ những nhóm bị suppress** cũng có thể lộ thông tin. Hơn nữa, filter/grouping cố định và các truy vấn bổ sung vẫn cần kiểm soát.

### 7.4. Không chỉ dùng COUNT

SUM, AVG, MIN, MAX hoặc tỷ lệ có thể làm lộ giá trị của một nhóm nhỏ. Ví dụ nhóm một đơn với doanh thu total sẽ tiết lộ giá trị đơn. Do đó cần review **từng phép tổng hợp và dữ liệu đầu ra**, không chỉ count.

## 8. Tính toán trong service sở hữu dữ liệu: API trả kết quả

Một microservice sở hữu dữ liệu có thể cung cấp **API theo tác vụ** thay vì API tải toàn bộ entity.

### 8.1. Anti-pattern API raw

~~~text
GET /customers/{id}/full-profile
-> trả tên, địa chỉ, số điện thoại, ngày sinh,
   lịch sử đơn và ghi chú hỗ trợ
~~~

Nếu một service chỉ cần biết **khách có đơn đang giao hay không**, API này cung cấp nhiều dữ liệu quá mức.

### 8.2. API theo kết quả

~~~text
GET /customers/{id}/delivery-eligibility
-> trả trạng thái cho mục đích được duyệt,
   theo quyền của workload và scope của customer
~~~

Response giả định:

~~~json
{
  "customer_reference": "DEMO_CUSTOMER",
  "has_active_delivery": true
}
~~~

**Boolean vẫn có thể nhạy cảm** nếu người gọi không có quyền biết trạng thái giao hàng của một người. Vì vậy endpoint cần authorization, purpose, rate limit và kiểm soát những truy vấn đối tượng ngoài phạm vi.

### 8.3. Không tạo một endpoint “query anything”

Một service nhận SQL hoặc expression tùy ý từ bên gọi để chạy “tại nguồn” có thể trở thành **cổng trích xuất dữ liệu**. Nên ưu tiên **operation catalog được duyệt**, parameter validation, rate limits và không cho caller đổi projection vượt mục đích.

### 8.4. Phép tính chỉ đọc những field cần thiết

Để kiểm tra đơn có đủ điều kiện giao, service có thể chỉ đọc status và dữ liệu assignment cần; không cần load **customer_email, shipping_address hoặc payment_reference** nếu chúng không tham gia quyết định.

Minimization xảy ra **cả phía trong service**, không chỉ ở response.

## 9. Spring Boot: DTO/projection thay vì export entity

Ví dụ Java/Spring Boot minh họa cách xây endpoint trả aggregate thay vì trả bản ghi chi tiết. Đây là kiến trúc tham khảo, **không phải một project chạy độc lập hoặc code production đã được kiểm chứng**.

### 9.1. Định nghĩa result DTO

~~~java
record OrderCountByProduct(
    String productGroup,
    long orderCount
) {}

record OrderReportResponse(
    String reportPeriod,
    java.util.List<OrderCountByProduct> items
) {}
~~~

DTO không chứa customerEmail, shippingAddress, paymentReference hoặc supportNote.

### 9.2. Repository projection

~~~java
// Ví dụ Spring Data JPA-style projection, minh họa ý tưởng.
interface ProductCountView {
    String getProductGroup();
    Long getOrderCount();
}

interface OrderReportingRepository {
    // Trong triển khai thực, dùng @Query hoặc repository adapter
    // với tham số kỳ báo cáo và quyền workload được xác minh.
    java.util.List<ProductCountView> countByProductForPeriod(
        java.time.Instant from,
        java.time.Instant to
    );
}
~~~

Ý tưởng quan trọng: **database trả result projection**, không yêu cầu ứng dụng serialize toàn OrderEntity để tự tính COUNT.

### 9.3. Service giới hạn purpose và operation

~~~java
// Pseudocode Java/Spring-style: các component phụ thuộc được lược bỏ.
public OrderReportResponse getProductCounts(
        AuthenticatedWorkload actor,
        java.time.Instant from,
        java.time.Instant to) {

    if (!actor.isApprovedReportingWorkload()) {
        throw new AccessDeniedException("Not authorized");
    }

    if (!purposePolicy.permits(
            actor, "OPERATIONS_REPORTING",
            "READ_PRODUCT_COUNTS", from, to)) {
        throw new AccessDeniedException("Not authorized");
    }

    validateAllowedPeriod(from, to);

    var counts = reportingRepository.countByProductForPeriod(from, to);

    var safeResults = disclosurePolicy.applyApprovedRules(counts);

    return new OrderReportResponse(
        reportingPeriodLabel(from, to),
        safeResults
    );
}
~~~

**Điều cần lưu ý:**

- Reporting workload phải có identity/scope đáng tin cậy.
- Các khoảng thời gian, filter và số lượng query phải bị giới hạn theo policy.
- Repository/query thực tế phải có **tenant/record scope** nếu hệ thống đa tenant.
- Disclosure policy đánh giá nhóm nhỏ và đầu ra; không chỉ mask string.
- Error/log không được in dữ liệu nguồn.
- Nếu database view đã có row/column rules thì service vẫn phải kiểm tra purpose và recipient.

### 9.4. Sử dụng SQL aggregation tại nguồn

~~~sql
SELECT product_group, COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'COMPLETED'
  AND completed_at >= :from_time
  AND completed_at < :to_time
GROUP BY product_group;
~~~

**authorized_tenant_id** phải được xác định từ security context, không lấy giá trị tự khai của caller. Query có thể cần thêm quy tắc chống disclosure khi chỉ có một đơn trong nhóm.

### 9.5. Không log SQL parameter nhạy cảm

Việc bật SQL debug có thể in **bind parameters** chứa email, token hoặc ID cá nhân. Dù response chỉ là count, log SQL của query có thể vẫn giữ raw inputs. Cần kiểm tra cấu hình ORM, JDBC, APM, query history và exception output.

## 10. Phân quyền khi thực thi tại nguồn

Việc giảm dữ liệu truyền đi **không cho phép** service vượt quyền đọc field hoặc record ở nguồn.

### 10.1. Quy tắc theo chủ thể, phép tính và kết quả

~~~text
function authorizeSourceComputation(actor, operation, asset, context):
    policy = operationRegistry.get(operation)
    label = catalog.getReviewedLabel(asset, context.schemaVersion)
    purpose = purposeRegistry.get(policy.purposeId)

    if actor is not authenticated:
        return DENY

    if policy is missing or policy.state != APPROVED:
        return DENY_OR_REQUIRE_REVIEW

    if label is missing or label.reviewState != APPROVED:
        return DENY_OR_REQUIRE_REVIEW

    if purpose is missing or purpose.state != APPROVED:
        return DENY

    if not policy.permitsActor(actor, context):
        return DENY

    if not policy.permitsSourceScope(asset, context.recordScope):
        return DENY

    if not policy.permitsOutputRecipient(context.recipient):
        return DENY

    return ALLOW_WITH_BOUND_INPUT_AND_OUTPUT_CONTRACT
~~~

Pseudocode này không thay thế kiểm tra quyền của database, bảng/field, tenant isolation, lỗi đồng thời hay xử lý giá trị unknown; các điểm phải được giải quyết trong hệ thống thật.

### 10.2. Quyền tính aggregate không đồng nghĩa quyền đọc raw

Một reporting role có thể được phép gọi một stored procedure hoặc view tổng hợp nhưng không được:

~~~sql
SELECT customer_email, shipping_address FROM orders;
~~~

Cần cấu hình quyền database/role và kiểm thử các đường bypass, không chỉ dựa vào quy ước rằng “nhóm BI sẽ không truy vấn raw”.

### 10.3. Row-level và field-level restriction

Một báo cáo của tenant A không được cộng dữ liệu tenant B nếu chưa có mục đích/điều kiện chia sẻ được duyệt. Một phép tổng hợp cross-tenant có thể cần policy riêng. Least privilege phải bao gồm **nguồn bản ghi tham gia tính toán** chứ không chỉ field đầu ra.

### 10.4. Chỉ định workload identity riêng

Compute worker nên có:

- Định danh workload rõ.
- Quyền chỉ đọc những asset/field cần và chỉ thao tác cần.
- Không có quyền EXPORT_RAW hoặc tạo bản copy không được duyệt.
- Secret/token có scope và thời hạn phù hợp.
- Audit metadata tối thiểu, không chứa kết quả raw nhạy cảm.
- Quy tắc revoke khi mục đích/job/đối tác kết thúc.

Không sử dụng shared superuser của database chỉ vì câu SQL chạy ở nguồn.

## 11. Data classification và label propagation

### 11.1. Phân loại input và output là hai quyết định

Ví dụ input **shipping_address** có category PERSONAL_LOCATION và mức bảo vệ phù hợp. Output **delivery_zone** là dữ liệu dẫn xuất; mức bảo vệ của nó phụ thuộc:

- Còn gắn customer_id/order_id không?
- Vùng đủ rộng hay rất cụ thể?
- Bên nhận có bảng ánh xạ hoặc lịch sử ngoài không?
- Có thể JOIN với timestamp/transaction để suy ra người không?
- Mục đích và người nhận nào được duyệt?

Không tự gán output=PUBLIC chỉ vì raw address đã được biến thành mã vùng.

### 11.2. Metadata chính sách minh họa

~~~yaml
computation_id: ORDER_COUNT_BY_ZONE_WEEK_V1
execution_boundary: ORDER_DATA_PROTECTED_ZONE
purpose_id: OPERATIONS_REPORTING
owner: order_data_owner
review_state: NEEDS_REVIEW
input_assets:
  - asset_id: commerce.orders
    allowed_fields:
      - completed_at
      - order_status
      - delivery_zone
    allowed_record_scope: APPROVED_TENANT_AND_PERIOD
    denied_fields:
      - customer_email
      - shipping_address
      - support_note
operation:
  type: GROUP_AND_COUNT
  grouping:
    - delivery_zone
    - reporting_week
output:
  schema:
    - delivery_zone
    - reporting_week
    - order_count
  classification: REQUIRES_REVIEW
  disclosure_policy_id: REPORT_AGGREGATE_REVIEW_V1
  raw_data_egress_allowed: false
recipients:
  - approved_operations_reporting_service
intermediate_data:
  persistent_raw_staging_allowed: false
  log_raw_input_allowed: false
  retention_policy_id: RET_EPHEMERAL_JOB_V1
output_retention_policy_id: RET_APPROVED_REPORT_V1
review_triggers:
  - NEW_GROUPING_DIMENSION
  - NEW_RECIPIENT
  - NEW_PURPOSE
  - SOURCE_SCHEMA_CHANGE
  - PRIVACY_RISK_CHANGE
~~~

Đây là **metadata ví dụ**, không phải policy đã phê duyệt. Trạng thái NEEDS_REVIEW yêu cầu xác minh mục đích, dữ liệu thực, disclosure rule và nguồn truy cập trước khi cấp quyền vận hành.

### 11.3. Provenance/lineage để truy đường dữ liệu

Một phép tính cần ghi được:

~~~text
commerce.orders.shipping_address
    -> derived delivery_zone in protected boundary
    -> aggregate order_count_by_zone_week
    -> reporting API
    -> BI dashboard / approved export
~~~

Lineage phục vụ:

- Chứng minh raw không đi vào BI.
- Đánh giá output sau phép biến đổi.
- Xác định vị trí cần xem lại khi purpose hoặc classification đổi.
- Truy các bản sao đã có khi thực hiện retention/xóa.
- Điều tra khi có incident hoặc kết quả bất thường.

**Chỉ có sơ đồ lineage không tự bảo đảm không có data flow ngoài sơ đồ**; phải kiểm tra runtime và các sink thật.

## 12. Compute near source trong ETL và data pipeline

Một job ETL có thể tối thiểu hóa dữ liệu bằng cách đẩy filter/aggregation về tầng nguồn rồi chỉ xuất result set nhỏ.

### 12.1. Pipeline không mong muốn

~~~text
Source DB
  -> SELECT *
  -> raw CSV/Parquet staging
  -> data lake
  -> notebook transform
  -> grouped report
~~~

Rủi ro:

- Raw field lan sang nhiều storage.
- Service account/staging job có quyền rộng.
- Backup và log của warehouse chứa dữ liệu không cần.
- Mục đích có thể thay đổi mà không review.
- Xóa dữ liệu nguồn không tự xóa raw staging.
- Notebook tạo output/artifact mới.

### 12.2. Pipeline tối thiểu hơn

~~~text
Source DB
  -> approved filter + projection + aggregation
  -> disclosure check
  -> approved aggregate dataset
  -> report
~~~

Tập dữ liệu báo cáo vẫn cần **owner, classification, retention và quyền truy cập**, nhưng không nhất thiết có raw địa chỉ hoặc email.

### 12.3. Kiểm soát intermediate state

Một query engine có thể:

- Spill dữ liệu ra disk khi thiếu bộ nhớ.
- Materialize bảng tạm.
- Cache partial result.
- Ghi query profile với sample rows.
- Tạo checkpoint hoặc retry payload.
- Ghi debug trace khi lỗi.

Nên kiểm tra **temporary storage, encryption, permission, retention, cleanup và giới hạn logging**. Không kết luận “không tạo bản copy” chỉ dựa trên việc không có lệnh COPY trong source code.

### 12.4. CDC và streaming

Nếu hệ thống đã gửi Change Data Capture (CDC) chứa toàn bộ row sang warehouse, việc tính aggregate ở warehouse **không làm mất đi bản sao raw đã được truyền trước đó**.

Giải pháp cần xem lại **source connector, event contract và field projection** ở điểm phát, không chỉ sửa job cuối pipeline.

## 13. Federated analytics: phép tính ở nhiều nguồn, tổng hợp ở một điểm

Trong kiến trúc nhiều đơn vị, mỗi bên có thể giữ dữ liệu trong boundary riêng và gửi **kết quả thống kê cần thiết** tới bộ tổng hợp.

~~~mermaid
flowchart TB
    Q["Yêu cầu thống kê được phê duyệt"] --> A["Nguồn A: filter + aggregate"]
    Q --> B["Nguồn B: filter + aggregate"]
    Q --> C["Nguồn C: filter + aggregate"]
    A --> X["Output review A"]
    B --> Y["Output review B"]
    C --> Z["Output review C"]
    X --> M["Coordinator: combine approved results"]
    Y --> M
    Z --> M
    M --> R["Final result + disclosure review"]
~~~

### 13.1. Ví dụ: số giao dịch mỗi vùng

Ba đơn vị muốn tính tổng số giao dịch đủ điều kiện. Nếu kết quả có thể được ghép từ số đếm địa phương, không cần chuyển **từng customer row** của cả ba bên tới một kho chung.

Tuy nhiên:

- Định nghĩa “giao dịch đủ điều kiện” phải nhất quán.
- Phải xử lý duplicate, late events và các bản ghi chung.
- Output địa phương có thể nhạy cảm nếu số lượng nhỏ.
- Coordinator có thể suy ra thống kê của từng bên.
- Quyền yêu cầu và kết hợp truy vấn cần được kiểm soát.
- Chia sẻ kết quả vẫn là hoạt động xử lý và có thể có yêu cầu riêng.

### 13.2. Federated query khác federated learning

- **Federated query/analytics:** truy vấn nhiều nguồn và kết hợp các phép tính/kết quả.
- **Federated learning:** huấn luyện mô hình theo nhiều nguồn, chia sẻ thông tin cập nhật mô hình thay vì raw dataset trong thiết kế thông thường.
- **Secure aggregation:** kỹ thuật mật mã nhằm hạn chế bên phối hợp nhìn thấy đóng góp riêng lẻ trong một số giao thức.

Không đồng nhất các kỹ thuật này với bảo đảm **không lộ thông tin cá nhân**. Model updates, gradient, query output hoặc metadata vẫn có thể tiết lộ thông tin; cần đánh giá kỹ thuật và threat model.

### 13.3. Khi nào federated processing không phù hợp?

- Phép tính cần nhiều bước JOIN chi tiết không thể phân rã an toàn.
- Kết quả cần mức chính xác không thể đạt qua aggregate cục bộ.
- Nguồn không đủ khả năng chạy job.
- Có rủi ro query lặp và suy luận thông tin từ từng bên.
- Cần xử lý sự khác biệt chất lượng dữ liệu hoặc semantics lớn.
- Chi phí liên lạc/đồng bộ vượt lợi ích đối với mục đích hợp lệ.

Trong các trường hợp này có thể xem một **vùng xử lý được phê duyệt riêng** với quyền và dữ liệu tối thiểu, thay vì mặc định sao chép toàn bộ.

## 14. On-device và edge processing

Khi dữ liệu phát sinh trên thiết bị, có thể xử lý ngay tại thiết bị hoặc gateway để chỉ gửi **kết quả cần thiết**.

### 14.1. Ví dụ: phát hiện sự kiện ở cảm biến

Thay vì gửi liên tục luồng dữ liệu chi tiết, thiết bị có thể tính:

~~~json
{
  "device_reference": "DEMO_DEVICE",
  "event_type": "THRESHOLD_EXCEEDED",
  "event_time": "2026-01-01T10:00:00Z"
}
~~~

Nếu hệ thống chỉ cần cảnh báo một ngưỡng, không nhất thiết cần lưu toàn bộ chuỗi giá trị raw trên server.

Nhưng device_reference và thời điểm có thể vẫn liên kết tới người hoặc hành vi; phải xem mục đích, độ chính xác, retention và bên nhận.

### 14.2. Ví dụ: tìm điểm nhận gần nhất

Một ứng dụng có thể:

1. Cho người dùng chọn khu vực hoặc cấp quyền vị trí theo thao tác.
2. Tính khoảng cách tới danh sách điểm nhận ngay trên thiết bị nếu dữ liệu và tính năng cho phép.
3. Chỉ gửi **ID điểm nhận được chọn** tới backend cho giao dịch.
4. Không tạo lịch sử GPS liên tục chỉ để tìm một điểm nhận.

Nếu dùng SDK bản đồ hoặc API ngoài, phải xác minh **dữ liệu nào thực sự được gửi**; ứng dụng chạy phép tính local không bảo đảm mọi thư viện bên thứ ba đều không có network traffic.

### 14.3. Hạn chế của on-device

- Thiết bị có thể bị root/jailbreak hoặc bị phần mềm độc hại.
- Dữ liệu có thể tồn tại trong local cache, backup thiết bị, crash reports.
- Không phải mọi phép tính đều đủ nhanh hoặc tin cậy trên device.
- Kết quả do client tự gửi có thể bị giả mạo.
- Thiết bị có thể thiếu version policy hoặc model mới.
- Cần thiết kế thu hồi/đồng bộ và đảm bảo tính toàn vẹn khi quyết định có tác động cao.

**Local processing** giúp giảm dữ liệu tới server khi thiết kế đúng, nhưng không thay thế **server-side validation và quyền**, đặc biệt đối với nghiệp vụ chống gian lận hoặc quyết định có giá trị cao.

## 15. Tính toán tại nguồn cho xác minh và giao dịch

### 15.1. Trường hợp chỉ cần kết quả kiểm tra

Một bên nhận chỉ cần:

- Giao dịch đã được xác minh hay chưa.
- Mã tham chiếu thanh toán có hợp lệ với tác vụ không.
- Có đủ điều kiện dùng một chức năng không.
- Một ngưỡng nghiệp vụ có đạt không.
- Một đơn đã được phân công cho bên giao chưa.

Nếu có thể, **dịch vụ sở hữu dữ liệu** thực hiện kiểm tra và trả result kèm một tham chiếu có scope, không phát toàn bộ hồ sơ nguồn.

### 15.2. Chú ý thông tin tiết lộ qua quyết định

Một API trả **eligible=false** vẫn có thể tiết lộ thông tin nếu người gọi có thể thử ngẫu nhiên ID để xác định trạng thái của người khác. Do đó:

- Chỉ cho phép kiểm tra đối tượng thuộc scope.
- Xác thực requester và context nghiệp vụ.
- Giới hạn truy vấn bulk/rate khi cần.
- Không lộ lý do chi tiết ngoài nhu cầu.
- Theo dõi lạm dụng bằng audit metadata tối thiểu.
- Xem retention của result và request.

### 15.3. Không dùng xử lý tại nguồn để bỏ qua điều kiện pháp lý

Một phép kiểm tra “không xuất raw” vẫn sử dụng dữ liệu nguồn để tạo kết quả. Nếu mục đích xử lý chưa được xác lập hoặc không được phép, đổi vị trí chạy code **không tự làm phép tính trở nên hợp lệ**.

## 16. Kỹ thuật mật mã tăng cường quyền riêng tư: lợi ích và giới hạn

Có những bài toán không muốn chủ thể thực thi nhìn thấy raw input ở dạng rõ. Có thể cân nhắc kỹ thuật bổ sung, nhưng phải hiểu giới hạn.

| Kỹ thuật | Ý tưởng | Giới hạn cần đánh giá |
|---|---|---|
| **Encryption in transit/at rest** | Bảo vệ dữ liệu khi truyền/lưu | Khi giải mã để tính, dữ liệu có thể vẫn lộ ở compute environment |
| **Trusted Execution Environment (TEE)** | Cô lập vùng thực thi theo thuộc tính nền tảng | Cần xác thực môi trường, cấu hình, threat model và rủi ro side channel |
| **Secure Multi-Party Computation (MPC)** | Các bên phối hợp tính mà hạn chế tiết lộ input theo giao thức | Phụ thuộc mô hình đe dọa, chi phí và giao thức cụ thể |
| **Homomorphic Encryption (HE)** | Cho phép một số phép tính trên dữ liệu mã hóa | Tác vụ hỗ trợ, chi phí, quản lý khóa và đầu ra vẫn cần xem |
| **Secure Aggregation** | Hạn chế nhìn thấy đóng góp cá nhân trong bước tổng hợp | Aggregate cuối và metadata vẫn có thể lộ thông tin |
| **Differential Privacy (DP)** | Giới hạn ảnh hưởng của từng cá thể tới kết quả theo cơ chế được thiết kế | Cần tham số, privacy budget, định nghĩa neighbor và utility trade-off |
| **Tokenization** | Thay giá trị bằng reference | Mapping/key và khả năng liên kết vẫn cần bảo vệ |

**Không có kỹ thuật nào tự động đảm bảo mọi yêu cầu về riêng tư hoặc compliance.** Việc chọn cần dựa trên loại phép tính, dữ liệu, kẻ tấn công giả định, performance và điều kiện triển khai có thể kiểm chứng.

### 16.1. DP không chỉ là thêm nhiễu bất kỳ

Một query thêm noise không được xem là differential privacy nếu không có cơ chế được thiết kế và đánh giá theo định nghĩa phù hợp. Cần xem epsilon/delta nếu áp dụng, query composition, budget qua thời gian và chất lượng kết quả.

### 16.2. TEE không khiến truy vấn sai mục đích trở nên hợp lệ

Một truy vấn lấy danh sách người mua sản phẩm nhạy cảm có thể chạy trong enclave, nhưng nếu trả danh sách đó cho một bên không có quyền, rủi ro vẫn tồn tại. **Authorization và output minimization** vẫn là bắt buộc.

## 17. Chống suy luận từ nhiều lần truy vấn

### 17.1. Ví dụ phép trừ thống kê

Giả sử người gọi được phép xem:

~~~text
COUNT(all orders in a small group) = 12
COUNT(same group excluding a known customer) = 11
~~~

Hai câu trả lời có thể suy ra sự có mặt của khách đó. Mỗi query có thể trả một con số nhưng **tập kết quả liên hợp** làm lộ thông tin.

### 17.2. Kiểm soát có thể cần

- Giới hạn tập phép tính và filter.
- Không cấp truy vấn tùy ý trên nhóm quá nhỏ.
- Kiểm tra suppression và tránh tiết lộ group membership.
- Kiểm soát drill-down, query history và repeated query patterns.
- Đánh giá privacy budget nếu dùng cơ chế DP phù hợp.
- Đánh giá thông tin phụ trợ mà recipient có thể biết.
- Tách quyền xem aggregate khỏi quyền xem raw records.

Cần đặc biệt xem các câu trả lời **yes/no, min/max, top-k, histogram và model score**, vì output nhỏ có thể mang thông tin giàu ý nghĩa.

### 17.3. Tách rủi ro security và privacy

Dữ liệu có thể được truyền qua TLS, lưu encrypted và chỉ recipient đã đăng nhập được thấy nhưng **output disclosure vẫn vượt mục đích**. Tính toán tại nguồn là chiến thuật giảm di chuyển raw, không thay đánh giá nội dung mà bên nhận có thể biết.

## 18. Log, trace và observability khi xử lý gần dữ liệu

Ngay cả khi output trả cho caller chỉ là aggregate, log và trace có thể chứa raw input.

### 18.1. Các đường rò phổ biến

- Query log ghi **SQL parameters** như email, ID hoặc địa chỉ.
- Exception ghi giá trị một field khi parse thất bại.
- APM tự thu request/response body.
- Debug job ghi sample rows.
- SQL engine lưu temporary query result trong UI quản trị.
- Notebook lưu output cell và history.
- Tracing baggage chứa user identifiers.
- Retry/DLQ lưu raw message.
- Metrics label có cardinality cao và chứa giá trị người dùng.

### 18.2. Log schema an toàn hơn

~~~json
{
  "operation": "ORDER_COUNT_BY_PRODUCT",
  "purpose_id": "OPERATIONS_REPORTING",
  "policy_version": "1.0",
  "actor_type": "APPROVED_REPORTING_WORKLOAD",
  "decision": "ALLOW",
  "result_group_count": 8,
  "duration_ms": 87,
  "trace_reference": "DEMO_TRACE"
}
~~~

Ví dụ chỉ chứa metadata, nhưng metadata vẫn có thể liên kết đến cá nhân hoặc tập dữ liệu, do đó cần **quyền và retention riêng**. Không đưa raw SQL parameters hoặc địa chỉ vào audit ticket khi không cần.

### 18.3. Lỗi cũng phải theo policy

Không trả exception:

~~~text
"Failed to compute report for customer_email=real@example...,
 shipping_address=..."
~~~

Hãy dùng error code, trace ID và thông tin chẩn đoán vừa đủ. Phải kiểm thử **success, validation failure, timeout, retry và error path** vì các đường lỗi thường có khả năng log bản rõ hơn đường thành công.

## 19. Intermediate data, cache, queue và staging

### 19.1. Compute-at-source không bảo đảm không tạo bản sao

Một job có thể tạo:

- Bảng tạm SQL.
- Spill file trên đĩa.
- Cache của ORM hoặc query engine.
- Batch checkpoint.
- Temporary Parquet/CSV.
- Retry payload.
- Search index hoặc materialized view.
- Snapshot phục vụ backup.
- Đầu ra từ notebook hoặc ứng dụng analytics.

Cần inventory và phân loại những bản sao có thể chứa raw hoặc dữ liệu dẫn xuất có thể nhận diện.

### 19.2. Bảo vệ từng vòng đời

| Tài sản | Hướng kiểm soát |
|---|---|
| Temporary table | Role riêng, cleanup sau job, hạn chế raw fields |
| Spill/cache | Mã hóa, access scope, TTL và kiểm tra dọn |
| Retry/DLQ | Tránh raw payload; giới hạn retry và retention |
| Materialized aggregate | Label output, purpose/retention riêng |
| Notebook/artifact | Không lưu output nhạy cảm không cần, cleanup có bằng chứng |
| Log/query history | Redaction và phân quyền, retention |
| Backup | Bảo vệ theo nội dung thực tế, hạn lưu và restore policy |

### 19.3. Idempotency và bản sao

Nếu một job được chạy lại vì timeout, không nên mỗi lần tạo một export raw mới. Dùng job ID, retry logic, cleanup và kiểm soát việc phát output lặp. Các bản lưu không còn cần phải được xử lý theo chính sách.

## 20. Retention và deletion trong tính toán tại nguồn

### 20.1. Phân biệt các vòng đời

Có ít nhất ba nhóm cần quản lý:

1. **Nguồn raw:** phục vụ các mục đích đã xác định ở hệ thống sở hữu.
2. **Intermediate state:** phát sinh chỉ để thực hiện job và thường không cần tồn tại sau tác vụ.
3. **Output/derived dataset:** dùng cho recipient và purpose có retention riêng.

Không mặc định giữ output lâu bằng raw, cũng không dùng việc raw còn được giữ cho purpose A để hợp thức hóa output cho purpose B.

### 20.2. Ví dụ

- **Raw shipping_address:** phục vụ giao đơn và các lý do giữ hợp lệ được xác định.
- **delivery_zone trong boundary:** chỉ cần để tổng hợp theo vùng.
- **weekly_region_count:** kết quả báo cáo có policy và đánh giá nhận diện riêng.
- **temporary query cache:** cần cleanup theo vòng đời job.

### 20.3. Khi nguồn bị yêu cầu xóa hoặc hạn chế

Cần xác định:

- Những kết quả nào còn chứa thông tin có thể liên kết cá nhân.
- Output nào thực sự đã đủ giảm nhận diện và có căn cứ giữ riêng.
- Có raw intermediate copy nào chưa dọn.
- Có bên nhận hoặc data product nào cần cập nhật/xóa.
- Có backup/restore làm tái xuất hiện dữ liệu hoặc event replay không.

**Không khẳng định mọi aggregate bắt buộc xóa theo nguồn, cũng không khẳng định mọi aggregate luôn được giữ**. Quyết định phụ thuộc purpose, khả năng nhận diện, lineage và điều kiện áp dụng.

### 20.4. Restore và replay

Nếu backup cũ của source được phục hồi hoặc CDC event cũ được replay, cần **reconcile các quyết định xóa/hạn chế đang có hiệu lực** trước khi tiếp tục cấp quyền tính toán. Không để một job báo cáo tái tạo dataset đã bị hạn chế từ snapshot cũ.

## 21. Đối tác và cross-organization processing

### 21.1. Thay việc chia sẻ raw bằng API kết quả

Giả sử đối tác chỉ cần biết một đơn đã được giao thành công hay chưa.

Thay vì gửi toàn bộ:

~~~text
order, customer profile, address, payment, support history
~~~

Có thể cấp kết quả tối thiểu cho đúng đơn thuộc nhiệm vụ:

~~~json
{
  "order_reference": "DEMO_ORDER",
  "delivery_completed": true
}
~~~

Dù vậy, mã đơn và trạng thái vẫn có thể là thông tin cần kiểm soát; đối tác phải được xác thực và có **record scope**.

### 21.2. Trước khi cho phép bên nhận

Kiểm tra:

- Identity và scope của bên nhận.
- Mục đích đã được duyệt.
- Các field input cần thiết cho phép tính.
- Tính năng nào chạy tại nguồn, tính năng nào ở bên nhận.
- Output có thể tiết lộ thông tin không cần?
- Bên nhận có lưu/cache/chia sẻ output không?
- Retention, revocation và quyền xóa được xác định ra sao?
- Có subcontractor hoặc hệ thống AI downstream không?
- Cần những bằng chứng kỹ thuật/hợp đồng nào?

Không giả định việc không chuyển raw data thì không còn bất kỳ nghĩa vụ nào với dữ liệu được chia sẻ.

### 21.3. Privacy-preserving computation là một spectrum

Có thể chọn các mức:

- API trả boolean/result.
- View tổng hợp với nhóm đủ phù hợp.
- Đối tác gửi query template được duyệt tới dữ liệu nguồn.
- Federated aggregation với bộ điều phối.
- Secure aggregation/MPC/HE khi threat model và chi phí biện minh.
- Chuyển một tập tối thiểu vào enclave/clean room được duyệt.

Không có một mức duy nhất phù hợp mọi tác vụ; cần giảm quyền và dữ liệu **theo mục đích thực tế**.

## 22. Khi nào không nên hoặc không thể tính hoàn toàn tại nguồn?

Một số trường hợp yêu cầu dữ liệu hoặc phép tính liên nguồn phức tạp, cần xử lý tập trung có giới hạn.

| Trở ngại | Ví dụ | Hướng đánh giá |
|---|---|---|
| **JOIN nhiều nguồn** | Phát hiện gian lận đa hệ thống | Xem phân rã phép tính, tham chiếu/token hoặc secure boundary được duyệt |
| **Nguồn yếu/giới hạn** | IoT không đủ CPU/bộ nhớ | Dùng edge gateway được kiểm soát |
| **Latency** | Query phức tạp gây chậm giao dịch chính | Replica/view/aggregate được duyệt, không mở raw tùy ý |
| **Data quality** | Dữ liệu cần chuẩn hóa nhiều bước | Chuẩn hóa tại nguồn hoặc shared processing zone có quyền |
| **Phân tích cần chi tiết** | Điều tra sự cố với tập record cụ thể | JIT, scoped access và retention ngoại lệ |
| **Yêu cầu audit/đối chiếu** | Chứng cứ cần bảo toàn nguyên trạng | Storage/processing boundary chuyên trách |
| **Mô hình huấn luyện** | Cần dữ liệu phong phú để đạt chất lượng | Xem synthetic, feature reduction, federated hoặc review riêng |
| **Chi phí** | Tính lại aggregate quá thường xuyên gây tải nguồn | Materialized aggregate có lifecycle riêng |

### 22.1. Chọn fallback theo rủi ro

Nếu không thể xử lý hoàn toàn tại nguồn, quy trình nên:

1. Chứng minh vì sao mục đích cần chuyển dữ liệu.
2. Giới hạn field, row, time range và độ chi tiết.
3. Chọn vùng nhận được kiểm soát quyền/retention phù hợp.
4. Bảo vệ transfer và storage.
5. Hạn chế debug/log/raw export.
6. Lập kế hoạch xóa bản staging và các bản sao.
7. Đánh giá lại nếu kiến trúc thay đổi.

**Không dùng compute-at-source như khẩu hiệu để che đi việc vẫn chuyển toàn bộ dữ liệu sang một cluster “nội bộ”.**

## 23. Trade-off về hiệu năng và độ chính xác

### 23.1. Các thước đo cần đánh giá

| Nhóm | Chỉ số |
|---|---|
| **Minimization** | Raw fields exported, rows transferred, bytes across boundary |
| **Access** | Số principal có quyền raw, wildcard grants, denied bypass |
| **Copies** | Số raw staging files, cache entries, external raw datasets |
| **Retention** | Thời gian tồn tại của intermediate và output, deletion lag |
| **Quality** | Sai lệch kết quả so với baseline nghiệp vụ |
| **Latency** | p95/p99 hoặc thời gian job theo mục tiêu được duyệt |
| **Load** | CPU/IO/locks trên nguồn, tác động tới tác vụ chính |
| **Disclosure** | Kết quả nhóm nhỏ, khả năng suy luận, repeated query risk |
| **Governance** | Coverage của purpose, label, policy, lineage và test |

### 23.2. Minh họa giảm egress

Giả sử một job trước đây chuyển **1 triệu hàng**, mỗi hàng chứa nhiều field, nhưng output chỉ có **20 nhóm aggregate**. Có thể báo:

~~~text
Before: 1,000,000 raw records transferred
After:  20 reviewed aggregate records transferred
~~~

Đây là **ví dụ số học minh họa**, không phải một kết quả benchmark hoặc bằng chứng riêng tư. Muốn kết luận cải thiện thật cần kiểm tra:

- Bytes và schema thực sự truyền.
- Query log/temporary copies vẫn tồn tại hay không.
- Dữ liệu còn ở staging/BI cũ.
- Tập aggregate có thể làm lộ điều gì.
- Chất lượng và tác động tải lên DB nguồn.

### 23.3. Không gây quá tải nguồn

Pushdown có thể giảm egress nhưng làm tăng CPU/IO ở database nghiệp vụ. Cân nhắc:

- Scheduling ở cửa sổ ít tải.
- Read replica được kiểm soát.
- Index phù hợp và query plan đã xét.
- Materialized aggregate có hạn lưu.
- Resource quota và query timeout.
- Tách workload nhưng giữ ranh giới quyền và dữ liệu tối thiểu.

Di chuyển compute ra một replica chỉ hữu ích nếu replica vẫn có **quyền truy cập, retention, audit và đối tượng nhận** phù hợp.

## 24. Workflow thiết kế một phép tính tại nguồn

~~~mermaid
flowchart TD
    A["Đề xuất output cho một mục đích"] --> B["Xác định dữ liệu nguồn và owner"]
    B --> C["Field/record necessity và data classification"]
    C --> D{"Có thể compute trong approved boundary?"}
    D -- "Có" --> E["Filter + project + derive/aggregate"]
    D -- "Không" --> F["Đánh giá fallback: minimal scoped transfer"]
    E --> G["Output disclosure review"]
    F --> G
    G --> H{"Purpose, recipient, access được duyệt?"}
    H -- "Không" --> I["DENY/NEEDS_REVIEW"]
    H -- "Có" --> J["Implement policy + output contract"]
    J --> K["Test no raw egress, no bypass, retention"]
    K --> L{"Kết quả và risk đạt?"}
    L -- "Không" --> C
    L -- "Có" --> M["Deploy + runtime monitoring + re-review triggers"]
~~~

### Bước 1 — Ghi một outcome cụ thể

Không bắt đầu bằng “đồng bộ toàn bộ customer table sang AI”. Hãy bắt đầu bằng:

> Hệ thống cần biết số lượng ticket theo loại lỗi để phân bổ nhân sự hằng tuần.

Từ đó xem raw content có cần rời service hỗ trợ không.

### Bước 2 — Liệt kê raw inputs thực sự cần

Kiểm tra:

- Trường nào phải đọc để tính kết quả?
- Có thể dùng metadata hoặc nhãn ticket đã có?
- Có cần toàn bộ nội dung note không?
- Có cần customer_id ở output không?
- Tập record nào thuộc kỳ/phạm vi được phép?

### Bước 3 — Chọn ranh giới phù hợp

- Dịch vụ nào sở hữu data và policy?
- Query có thể chạy ở DB nguồn hay cần service adapter?
- Có phân quyền field/row và tenant isolation không?
- Có thể thực hiện phép biến đổi trong sandbox có kiểm soát không?
- Những thành phần nào sẽ ghi log/spill/cache?

### Bước 4 — Thiết kế output tối thiểu và risk review

Xác định schema output, nhóm được phép, ngưỡng/điều kiện disclosure khi cần, recipient, retention và phiên bản. Không mặc định mọi aggregate được công bố.

### Bước 5 — Triển khai và kiểm chứng

Kiểm tra **runtime data flow**, không chỉ logic trong source code. Một pipeline viết đúng về mặt SQL vẫn có thể có plugin tự xuất query result hoặc bật logging raw.

### Bước 6 — Theo dõi và tái đánh giá

Kích hoạt re-review khi:

- Có mục đích hoặc recipient mới.
- Thêm field/schema hoặc filter mới.
- Đổi cách grouping hoặc độ chi tiết output.
- Source/retention/classification thay đổi.
- Model/analytics job hoặc SDK thay đổi.
- Có finding về rò raw data/nhóm nhỏ.
- Dữ liệu có thêm mối liên kết ngoài dự kiến.

## 25. Policy-as-code và metadata của computation

Một computation cần có quyết định rõ về **được phép đọc gì, chạy ở đâu, trả gì, tới ai**.

~~~yaml
operation_id: ORDER_AGGREGATE_FOR_REPORTING_V1
purpose_id: OPERATIONS_REPORTING
owner: operations_data_owner
status: NEEDS_REVIEW
source_boundary: ORDER_SERVICE_DATA_ZONE
authorized_subjects:
  - service: approved_reporting_job
    permitted_action: EXECUTE_APPROVED_AGGREGATION
source_access:
  asset_id: commerce.orders
  fields:
    - product_group
    - order_status
    - completed_at
  record_scope: APPROVED_TENANT_AND_PERIOD
  raw_export_allowed: false
processing:
  type: FILTER_GROUP_COUNT
  input_projection_enforced: true
  temporary_raw_persistence: DENIED
  debug_sample_rows: DENIED
output:
  allowed_fields:
    - product_group
    - report_week
    - order_count
  classification: PENDING_OUTPUT_REVIEW
  disclosure_policy_id: AGGREGATE_DISCLOSURE_V1
  allowed_recipients:
    - operations_reporting_dataset
  output_retention_policy_id: RET_OPERATIONS_REPORT_V1
audit:
  log_raw_input: false
  log_raw_parameters: false
  log_metadata:
    - operation_id
    - actor_reference
    - purpose_id
    - decision
    - policy_version
revalidate_on:
  - SOURCE_SCHEMA_CHANGE
  - PURPOSE_CHANGE
  - RECIPIENT_CHANGE
  - QUERY_FILTER_CHANGE
  - CLASSIFICATION_CHANGE
  - RETENTION_CHANGE
~~~

**Nhận xét:** Cấu hình này mô tả yêu cầu; các flag như **raw_export_allowed: false** không tự chặn SQL/client nếu chưa có PEP, database grant, contract, job runner và test sử dụng chúng. **NEEDS_REVIEW** không được coi là cho phép chạy trong production.

### 25.1. Phân tách quyền quản trị

Người có quyền viết SQL không nhất thiết được tự sửa:

- Approved input asset.
- Danh sách recipient.
- Disclosure policy.
- Retention rule.
- Role grant.
- Audit retention.

Các thay đổi mở rộng quyền hoặc output có thể cần phê duyệt độc lập theo mức rủi ro.

## 26. Kiểm thử tính toán tại nguồn

### 26.1. Không chuyển raw field cho reporting

~~~text
GIVEN reporting purpose only needs order counts by product and week
WHEN the approved computation executes
THEN output schema contains only product_group, report_week, order_count
AND raw customer_email, shipping_address, support_note do not cross
    the reporting trust boundary
~~~

### 26.2. Input projection đúng

~~~text
GIVEN computation contract permits fields product_group, status, completed_at
WHEN query is planned/executed
THEN no unapproved source columns are selected for result materialization
AND effective query permissions prevent arbitrary raw SELECT
~~~

Một query optimizer có thể đọc thêm index/internal metadata theo cơ chế kỹ thuật; kiểm thử nên tập trung vào **dữ liệu nhạy cảm thực được đưa vào kết quả/bản tạm hoặc quyền truy cập**, không tuyên bố database engine tuyệt đối không chạm đến bất kỳ byte nào khác.

### 26.3. BOLA và tenant isolation

~~~text
GIVEN reporting_workload is scoped to tenant_A
WHEN it requests aggregates for tenant_B
THEN access is denied
AND neither raw rows nor tenant_B aggregates are returned
~~~

### 26.4. Không bypass qua API tùy ý

~~~text
GIVEN caller can invoke approved aggregate operation
WHEN caller attempts to pass custom SQL selecting customer_email
THEN the request is rejected
AND only approved operations and parameters are accepted
~~~

### 26.5. Nhóm quá nhỏ

~~~text
GIVEN a requested reporting group fails the approved disclosure rule
WHEN aggregation result is prepared
THEN the group is withheld, coarsened or processed according to policy
AND repeated/filtering queries cannot trivially bypass the control
~~~

Các biện pháp chống suy luận cần được đánh giá bằng threat model; một test nhóm nhỏ đơn giản chưa chứng minh không thể tái nhận diện.

### 26.6. Dữ liệu phi cấu trúc

~~~text
GIVEN support_notes may contain sensitive free text
WHEN a categorization job runs
THEN only the minimal approved category output is exported
AND raw note content is not emitted to analytics logs or event payloads
~~~

Nếu phép phân loại cần xử lý nội dung nhạy cảm, workload trong boundary vẫn cần quyền, kiểm soát input, retention và xử lý lỗi.

### 26.7. Logging và error path

~~~text
GIVEN a test record contains controlled fake personal-data markers
WHEN success, timeout and exception paths execute
THEN markers do not appear in approved logs, traces or query history
AND the external error response does not contain raw values
~~~

### 26.8. Temporary data và cleanup

~~~text
GIVEN a source-side job materializes temporary intermediate data
WHEN the job succeeds, fails or retries
THEN intermediate storage follows the approved lifecycle
AND no unapproved persistent raw staging file remains
~~~

### 26.9. Output retention

~~~text
GIVEN an output dataset's approved purpose has ended
WHEN lifecycle processing runs
THEN the output is removed/restricted per policy
AND known copies in BI/export/cache are handled and verified
~~~

### 26.10. Khi source bị xóa hoặc restore

~~~text
GIVEN a source record was deleted under approved lifecycle policy
WHEN an old backup or event is replayed
THEN current deletion/restriction decisions are reconciled
AND the reporting job cannot silently regenerate forbidden raw output
~~~

### 26.11. Schema evolution

~~~text
GIVEN orders adds a new field customer_health_note
WHEN existing source computation is redeployed
THEN the new field is not automatically added to the query/output
AND source/output classification and purpose review are triggered
~~~

### 26.12. Bên thứ ba và scope

~~~text
GIVEN a partner is assigned to a specific transaction
WHEN partner requests transaction verification
THEN the service returns only a scoped approved status
AND requests for unrelated transactions are denied
~~~

### 26.13. Độ đúng của kết quả

~~~text
GIVEN a synthetic labeled dataset with known expected aggregates
WHEN compute-at-source and approved baseline calculations run
THEN results agree within the documented business tolerance
AND disclosure rules are separately verified
~~~

Không tối ưu privacy bằng cách tạo báo cáo sai hoặc thiếu dữ kiện quan trọng; cần kiểm tra **utility và correctness** song song với minimization.

### 26.14. Benchmark egress và quyền thực tế

~~~text
GIVEN a repeatable test workload
WHEN old and proposed processing flows execute
THEN raw egress fields/rows/bytes and destination copies are measured
AND effective DB/IAM permissions are checked
AND the reported reduction includes known sinks and limitations
~~~

**Lưu ý:** Đây là **đặc tả kiểm thử**, chưa phải evidence từ một hệ thống thực. Chỉ kết luận PASS khi đã chạy trên cấu hình và đường dữ liệu được kiểm soát.

## 27. Bài toán xuyên suốt: Order Analytics tại nguồn

### 27.1. Bối cảnh

Một nền tảng thương mại có:

- **Order Database:** giữ order_id, trạng thái, nhóm sản phẩm, thời điểm, địa chỉ, email và tham chiếu thanh toán.
- **Delivery Service:** xử lý những đơn được phân công.
- **Support Service:** lưu ticket, ghi chú văn bản tự do.
- **Analytics:** cần báo cáo số đơn theo sản phẩm, vùng và kỳ.
- **Observability:** giám sát hiệu năng hệ thống.
- **Backup/Test:** phục hồi và thử nghiệm.
- **External Partner:** nhận trạng thái những giao dịch thuộc nhiệm vụ.

Hiện tại job BI mỗi đêm **SELECT \*** toàn bảng và tải dữ liệu về warehouse. Cùng lúc, middleware log request body.

### 27.2. Vấn đề

- Email, địa chỉ và ghi chú đi vào warehouse dù báo cáo không cần.
- Raw staging file có thể xuất hiện ở object storage và backup.
- Người phân tích được cấp role đọc nhiều cột nhạy cảm.
- Log và query history có thể chứa raw parameter.
- Retention của warehouse không khớp mục đích giao dịch.
- Khi field mới được thêm vào orders, SELECT \* tự đưa nó sang BI.
- Xóa ở nguồn không đồng nghĩa dữ liệu đã mất khỏi warehouse.

### 27.3. Thiết kế sau cải tiến

~~~mermaid
flowchart LR
    O[("Orders DB: raw protected")] --> C["Approved source-side computation"]
    C --> F["Filter by authorized scope"]
    F --> P["Project necessary columns"]
    P --> G["Aggregate by group/zone/period"]
    G --> R["Disclosure review"]
    R --> D[("Minimal reporting dataset")]
    D --> B["BI dashboard"]
    O --> L["Safe audit/log metadata"]
    O --> S[("Backup: protected restore")]
    T["Synthetic test generator"] --> V["Test pipeline"]
~~~

Đối với **vùng giao**:

1. Xem có thể dùng trường vùng đã được suy ra tại nguồn hay không.
2. Nếu phải suy ra từ địa chỉ raw, thực hiện trong ranh giới được cấp quyền.
3. Không gửi địa chỉ hoặc identifier raw tới BI.
4. Đánh giá vùng/nhóm nhỏ và khả năng tái nhận diện.
5. Ghi lineage, retention của raw và output.

### 27.4. Ma trận operation

| Operation | Dữ liệu cần trong boundary | Output cho recipient | Kiểm soát |
|---|---|---|---|
| Count by product | product_group, status, completed_at | product_group, week, count | Tenant/period, disclosure |
| Count by delivery zone | delivery_zone hoặc địa chỉ cho bước derive có quyền | zone, period, count | Không export raw address |
| Has assigned shipment | order_id, partner assignment, status | Boolean/status theo đúng order | BOLA/assignment authorization |
| Support category frequency | ticket category, period | category, count | Không xuất raw free text |
| Payment verification | reference và trạng thái cần trong boundary phù hợp | Result/reference tối thiểu | Scope và chống enumeration |
| Log diagnostics | Mã lỗi, route, duration | Metadata an toàn | Không log raw request |
| Test pipeline | Synthetic fixtures | Test results | Không copy production tùy tiện |

### 27.5. Đường ngoại lệ

Nếu cần điều tra một giao dịch có tranh chấp và buộc phải xem raw records:

- Xác định purpose và yêu cầu nghiệp vụ/chuyên môn.
- Cấp quyền theo record/field cụ thể, trong thời gian cần.
- Kiểm soát export và log.
- Không biến ngoại lệ thành quyền standing của BI.
- Rà soát và thu hồi sau khi nhiệm vụ kết thúc.

Tính toán tại nguồn **không cấm mọi truy cập raw**, mà buộc raw access phải có **lý do và phạm vi riêng**.

### 27.6. Đánh giá kết quả

Nhóm triển khai phải thu bằng chứng:

- Dataset BI không còn cột raw contact/location.
- Query/source view đúng projection và scope.
- Database role của BI không thể đọc bảng raw.
- Kết quả aggregate đủ chính xác theo yêu cầu.
- Nhóm quá nhỏ được xử lý theo disclosure policy.
- Log/traces, staging, cache và retries không tạo bản sao raw không cần.
- Output có label và retention đã duyệt.
- Các bản copy cũ được kiểm kê và xử lý theo kế hoạch.

Không đánh dấu **COMPLIANT** chỉ vì đã thay SELECT \* thành COUNT(*); toàn bộ data flow và purpose phải được xác minh.

## 28. Những sai lầm thường gặp

| Sai lầm | Vì sao chưa đúng | Hướng xử lý |
|---|---|---|
| “Tính tại nguồn nên luôn an toàn” | Output có thể làm lộ hoặc bị dùng sai mục đích | Review output, actor, purpose, recipient |
| “Chỉ truyền một boolean nên không nhạy cảm” | Có thể tiết lộ thuộc tính cá nhân | Record scope và chống enumeration |
| “COUNT là dữ liệu công khai” | Nhóm nhỏ/hiệu số có thể suy luận | Disclosure/rate/query controls |
| “Mã hóa raw khi chuyển cũng là minimization” | Vẫn chuyển đầy đủ dữ liệu và tạo bản sao | Không chuyển field không cần |
| “SELECT \* rồi bỏ cột ở ứng dụng là đủ” | Raw đã bị đọc, truyền và có thể log | Projection/filter ở tầng nguồn |
| “Chạy trong cùng VPC là tại nguồn” | Vẫn có thể copy sang boundary/quyền khác | Xem trust boundary và bản sao |
| “Aggregation tự động ẩn danh” | Có thể join/re-identify | Đánh giá context và derived labels |
| “Đã dùng view nên role không thể đọc bảng” | Quyền khác/owner có thể bypass | Effective grant review và test |
| “Mục đích do client tự khai” | Có thể lợi dụng chuỗi purpose | Xác minh workflow/actor phía server |
| “Cấp report workload SELECT mọi bảng” | Quyền raw quá rộng | Operation/view/field-level scope |
| “Tính gần data nên không cần retention” | Intermediate/output vẫn được lưu | Vòng đời riêng từng loại |
| “Job thành công nghĩa là không tạo file tạm” | Engine có spill/cache/query history | Inventory runtime sink |
| “Không còn raw CSV mới là đủ” | Log, event và warehouse cũ còn bản sao | Lineage, backup, migration cleanup |
| “On-device không có rủi ro” | Cache, thiết bị bị xâm nhập, output giả mạo | Threat model và server validation |
| “Federated learning không lộ dữ liệu” | Gradient/updates và metadata có thể lộ | Threat model, secure aggregation khi phù hợp |
| “Dùng HE/MPC/TEE là được xử lý mọi mục đích” | Mật mã không cấp quyền sử dụng | Purpose/access/retention review |
| “Nhóm có 5 bản ghi là chắc chắn an toàn” | Truy vấn lặp hoặc dữ liệu phụ trợ vẫn lộ | Đánh giá rủi ro thống kê theo ngữ cảnh |
| “Một output classification được copy từ nguồn” | Rủi ro sau biến đổi khác | Review output và lineage |
| “Không log response nên không lộ raw” | SQL bind/debug, APM và exception có thể log | Test nhiều sink, nhất là lỗi |
| “Kết quả ít byte tức là ít rủi ro” | Một bit có thể tiết lộ thông tin nhạy cảm | Disclosure review theo ý nghĩa |
| “Job pushdown luôn nhanh hơn” | Có thể làm quá tải DB nguồn | Benchmark, quota, replica có kiểm soát |
| “Xóa raw nguồn là mọi derived data phải giữ/xóa như nhau” | Mục đích và khả năng nhận diện khác | Đánh giá từng derived dataset |
| “Data clean room mặc định cho phép mọi truy vấn” | Query và output vẫn có thể lạm dụng | Query templates, budgets, policy và audit |
| “Chỉ cần thiết kế sơ đồ đẹp” | Code/runtime có thể vẫn phát raw | Evidence từ contract, grant và runtime tests |

## 29. Bài tập thực hành: giảm xử lý và xuất dữ liệu của Order Platform

**Tình huống:** Một tổ chức muốn hai kết quả:

- **R1:** số đơn hoàn tất theo nhóm sản phẩm và tuần để phân bổ hàng.
- **R2:** tỷ lệ giao đúng hạn theo vùng để đánh giá vận hành.

Hệ thống nguồn lưu:

~~~text
orders(
  order_id,
  tenant_id,
  customer_id,
  customer_email,
  shipping_address,
  delivery_zone,
  product_group,
  order_status,
  delivery_due_at,
  delivered_at,
  payment_reference,
  support_note,
  created_at
)
~~~

Hiện tại mỗi đêm job ETL xuất **SELECT \***, lưu raw Parquet trong data lake rồi mới chạy aggregate. Cùng lúc, một analyst có thể viết SQL bất kỳ trên warehouse, log JDBC đang bật debug parameter và một đối tác muốn nhận báo cáo theo vùng.

### 29.1. Yêu cầu

1. Viết purpose và output schema tối thiểu cho R1 và R2.
2. Xác định **field input tối thiểu** cho hai phép tính; nêu field không cần.
3. Phác thảo query pushdown tại nguồn với phạm vi tenant và kỳ.
4. Đề xuất cách loại raw data khỏi BI/đối tác và xử lý warehouse cũ.
5. Nêu ít nhất ba rủi ro disclosure dù chỉ trả aggregate.
6. Thiết kế role/permission để reporting workload không đọc raw fields tùy ý.
7. Xác định những intermediate sinks cần kiểm tra.
8. Tạo metadata computation với input/output/purpose/recipient/retention.
9. Viết ít nhất bốn test bảo mật và một test correctness.
10. Đề xuất cách theo dõi bytes/rows egress, bản sao raw, latency và deletion lag.
11. Nêu trường hợp hợp lý phải dùng vùng xử lý khác nguồn và cách giảm dữ liệu khi đó.
12. Đánh giá thay đổi khi xuất hiện field mới **delivery_personal_note**.

### 29.2. Hướng lời giải cho R1

**Input:** tenant_id để scope, product_group, order_status, delivered_at hoặc mốc hoàn tất đã được xác định; không cần email, địa chỉ, payment_reference hay support_note.

**Output:** product_group, reporting_week, completed_order_count.

~~~sql
SELECT
    product_group,
    DATE_TRUNC('week', delivered_at) AS reporting_week,
    COUNT(*) AS completed_order_count
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'COMPLETED'
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY product_group, DATE_TRUNC('week', delivered_at);
~~~

Giả định này dùng **delivered_at** làm mốc hoàn tất trong tình huống ví dụ; hệ thống thật phải xác nhận lại với data owner, đặc biệt nếu có đơn hoàn tất nhưng không giao tận nơi hoặc mốc hoàn thành khác.

### 29.3. Hướng lời giải cho R2

**Input:** tenant_id, delivery_zone, delivery_due_at, delivered_at và trạng thái cần để xác định mẫu số. Không cần địa chỉ bản rõ nếu delivery_zone đã được suy ra phù hợp tại boundary.

Một định nghĩa giả định: trong các đơn giao thành công được đưa vào báo cáo, đơn đúng hạn khi **delivered_at <= delivery_due_at**.

~~~sql
SELECT
    delivery_zone,
    COUNT(*) AS delivered_orders,
    SUM(
        CASE
          WHEN delivered_at <= delivery_due_at THEN 1
          ELSE 0
        END
    ) AS on_time_orders
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_status = 'DELIVERED'
  AND delivered_at >= :from_time
  AND delivered_at < :to_time
GROUP BY delivery_zone;
~~~

**Cẩn thận:** Đây chỉ là một định nghĩa mẫu. Trong hệ thống thật phải làm rõ đơn hủy, giao nhiều lần, thời hạn đổi, timezone, missing timestamp và các trường hợp tranh chấp. Mẫu số và logic phải được owner duyệt; nhóm nhỏ vẫn cần disclosure review trước khi output.

### 29.4. Đánh giá disclosure

Đối tác có thể nhận báo cáo vùng, nhưng cần xem:

- Có vùng chỉ một hoặc hai đơn không?
- Có thể JOIN vùng/tuần với danh sách sự kiện công khai không?
- Đối tác có quyền query tùy ý để suy luận doanh thu/giao dịch cá nhân không?
- Có cần report riêng theo đối tác, giới hạn các đơn được phân công không?
- Có thể cung cấp chỉ số cao hơn hoặc theo kỳ dài hơn không?

**Không cấp quyền xem tổng của tất cả đơn cho mọi đối tác** chỉ vì report không có email.

### 29.5. Kiểm thử mẫu

~~~text
GIVEN report R1 is requested for tenant_A
WHEN computation runs
THEN source projection excludes customer_email, shipping_address,
     payment_reference and support_note
AND result contains only approved R1 fields

GIVEN reporting_role has execute privilege on aggregate view
WHEN it queries raw orders.customer_email
THEN access is denied

GIVEN a small group appears in R2
WHEN disclosure policy evaluates output
THEN the group is processed according to approved restriction
AND repeated query filters cannot trivially reveal protected details

GIVEN an error occurs during computation
WHEN logs, traces and query history are inspected
THEN controlled fake personal-data markers do not appear

GIVEN synthetic orders with known due and delivery timestamps
WHEN R2 executes
THEN on_time_orders and delivered_orders match approved business rules
~~~

### 29.6. Kết quả mong đợi

Một phương án được xem là đáp ứng mục tiêu học tập khi:

- Không còn pipeline mặc định nhân raw orders vào BI cho hai mục đích này.
- R1/R2 có input và output contract xác định.
- Query/filter/projection thực sự chạy trong boundary phù hợp.
- Quyền SQL, recipient và tenant scope được kiểm thử.
- Các nhóm kết quả nhạy cảm được đánh giá.
- Log, staging, backup, notebook và dữ liệu cũ được kiểm kê.
- Output có classification, retention và owner riêng.
- Có bằng chứng từ test và runtime measurement, không chỉ tuyên bố kiến trúc.

## 30. Checklist triển khai “Tính toán tại nguồn”

- [ ] Đã xác định mục đích, outcome và recipient rõ ràng trước khi thiết kế pipeline.
- [ ] Có inventory raw data, field labels, sensitivity, owner và nguồn.
- [ ] Biết ranh giới nguồn và các hệ thống bên trong/ngoài boundary.
- [ ] Đã xác định field/record tối thiểu cần cho phép tính.
- [ ] Cân nhắc filter, projection, derive và aggregate ở nguồn trước khi export raw.
- [ ] Không dùng SELECT \* hoặc serialize toàn entity khi chỉ cần result cụ thể.
- [ ] Dùng query templates/operation catalog và policy theo purpose thay vì SQL tùy ý.
- [ ] Xác thực actor/workload và kiểm tra tenant, assignment, field, record scope.
- [ ] Không tin purpose và tenant ID chỉ do client tự khai.
- [ ] Reporting/partner role không được quyền raw SELECT/export ngoài mục đích.
- [ ] Có output schema, classification và disclosure review.
- [ ] Aggregate nhóm nhỏ, truy vấn lặp và khả năng kết hợp đã được đánh giá.
- [ ] On-device/edge xử lý data tại chỗ khi phù hợp và có threat model.
- [ ] Federated/secure computation được chọn vì nhu cầu thật, không mặc định an toàn tuyệt đối.
- [ ] Log/trace/query history không in raw field hoặc parameter không cần.
- [ ] Temporary table, spill, cache, DLQ, notebook và staging có kiểm soát/lifecycle.
- [ ] API/event/ETL xuất đúng dữ liệu tối thiểu cho từng consumer.
- [ ] Output và intermediate data có purpose/retention riêng.
- [ ] Data lineage chỉ rõ nguồn → phép biến đổi → output → bên nhận.
- [ ] Cleanup/xóa ở nguồn được đánh giá tác động tới derived datasets và bản sao.
- [ ] Backup/restore/replay không vô tình tái tạo dữ liệu đã bị hạn chế.
- [ ] Đối tác/AI tool chỉ nhận input hoặc result cần theo nhiệm vụ.
- [ ] Có fallback đã duyệt nếu không thể tính ở nguồn, giới hạn dữ liệu chuyển.
- [ ] Đã đo raw egress, copies, latency, load và chất lượng kết quả.
- [ ] Có kiểm thử allow/deny, query bypass, BOLA, small-group, logging và cleanup.
- [ ] Khi thêm field/recipient/purpose/filter mới có trigger review.
- [ ] Có owner, policy version, bằng chứng triển khai và residual risk được ghi nhận.

**Ghi nhớ:** **Tính toán tại nguồn** là một cách **tối thiểu hóa xử lý**: đưa phép tính tới ranh giới đang bảo vệ dữ liệu, **lọc và biến đổi raw inputs**, rồi chỉ chuyển **kết quả cần thiết** cho đúng mục đích và người nhận. Nó có thể giảm dữ liệu qua mạng, bản sao và số bên có quyền xem bản rõ, nhưng **không tự bảo đảm output không tiết lộ thông tin**. Phải kết hợp **classification, purpose, least privilege, field/record scope, disclosure review, log minimization, retention, xóa và kiểm chứng runtime** để đạt hiệu quả thực sự.
