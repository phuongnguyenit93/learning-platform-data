# Điều tra số liệu sai và truy vết đến nguồn hoặc logic tính toán

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân loại triệu chứng sai số trong báo cáo BI và xác định phạm vi ảnh hưởng.
2. Ghi nhận đủ ngữ cảnh để tái hiện vấn đề: bộ lọc, kỳ dữ liệu, người dùng, thời điểm và phiên bản.
3. Lần theo lineage từ hệ thống nguồn qua ingestion, staging, mart, semantic model đến dashboard.
4. Phân biệt lỗi dữ liệu nguồn, lỗi nạp/biến đổi, lỗi grain/join, lỗi công thức, filter context và lỗi hiển thị.
5. Kiểm tra khóa trùng, bản ghi thiếu, dữ liệu đến muộn, trạng thái nghiệp vụ và chênh lệch giữa các lớp.
6. Phát hiện join fanout khi kết hợp bảng có grain khác nhau.
7. Đối soát KPI theo cùng định nghĩa, ngày nghiệp vụ, tiền tệ và phạm vi lọc.
8. Sử dụng SQL và công cụ BI để cô lập lớp gây sai lệch.
9. Sửa nguyên nhân gốc, chạy lại dữ liệu và kiểm thử hồi quy.
10. Ghi nhận bằng chứng, mức độ ảnh hưởng, cách khắc phục và bài học vận hành.

## 1. Vì sao phải điều tra theo lineage?

Khi người dùng báo “doanh thu dashboard sai”, đó mới là triệu chứng, chưa phải nguyên nhân. Số liệu có thể sai từ hệ thống nguồn, từ batch ingestion, từ phép biến đổi, từ quan hệ trong semantic model hoặc từ filter của visual.

Một số tình huống thường gặp:

- Tổng doanh thu cao hơn nguồn vì join một dòng hàng với nhiều dòng thanh toán.
- Doanh thu tháng này thấp vì đơn đến muộn chưa được nạp.
- Số đơn thay đổi khi thêm Region vào bảng vì measure đang đếm dòng thay vì đếm đơn duy nhất.
- KPI card khác tổng trong bảng vì filter context hoặc cách tính total khác nhau.
- Doanh thu theo ngày lệch một ngày do timezone hoặc dùng Order Date thay cho Recognition Date.
- Một dashboard cho kết quả khác workbook vì một bên loại đơn hủy, bên kia không loại.
- Dữ liệu đã sửa ở nguồn nhưng incremental refresh chỉ append dòng mới.
- Tổng tiền đúng nhưng phân bổ theo sản phẩm sai do join sai grain.

Điều tra hiệu quả cần bắt đầu từ một sai lệch có thể tái hiện, sau đó lần theo từng lớp dữ liệu và tìm **lớp đầu tiên mà kết quả khác với kỳ vọng**. Khi tìm được lớp đó, có thể khoanh vùng nguyên nhân thay vì sửa ngẫu nhiên ở dashboard.

Phạm vi của module BUSINESS_INTELLIGENCE là: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Vì vậy, kết luận điều tra phải dựa trên định nghĩa KPI đã thống nhất và bằng chứng có thể truy xuất.

## 2. Phân loại triệu chứng trước khi truy vết

Ghi lại loại sai lệch quan sát được. Điều này giúp chọn phép kiểm tra đầu tiên.

| Triệu chứng | Dấu hiệu | Nhóm nguyên nhân cần kiểm tra |
|---|---|---|
| Tổng quá cao | KPI lớn hơn nguồn hoặc tăng sau khi thêm dimension | Join fanout, duplicate, filter thiếu |
| Tổng quá thấp | Thiếu đơn, thiếu ngày hoặc một vùng | Ingestion, filter, quyền RLS, late-arriving |
| Chỉ một kỳ sai | Tháng/ngày cụ thể lệch | Cutoff, timezone, backfill, partition |
| Chỉ một nhóm sai | Vùng/sản phẩm/nhân viên cụ thể lệch | Mapping dimension, join key, RLS |
| KPI card khác bảng | Tổng chung không bằng tổng các dòng | Non-additive measure, filter context, total expression |
| Hai báo cáo khác nhau | Cùng tên KPI nhưng kết quả khác | Metric definition, date field, status, currency |
| Số liệu đổi sau refresh | Kết quả thay đổi bất thường | Snapshot, duplicate load, late update, refresh window |
| Số liệu cũ | Dashboard không phản ánh giao dịch mới | Pipeline, cache, schedule, source watermark |
| Chỉ export bị sai | Màn hình đúng, file tải xuống khác | Export grain, underlying data, formatting |
| Chỉ một user thấy khác | Người khác thấy số liệu đúng | RLS, CLS, user attribute, quyền cộng dồn |

### 2.1. Phân biệt lỗi số liệu và khác biệt định nghĩa

Hai con số khác nhau chưa chắc một con số sai. Trước khi so sánh, xác nhận:

- Cùng metric definition.
- Cùng grain.
- Cùng date field và timezone.
- Cùng status được bao gồm/loại trừ.
- Cùng currency và tỷ giá.
- Cùng thời điểm snapshot.
- Cùng phạm vi Region, Product, Channel và Customer.
- Cùng quy tắc return, discount, tax và adjustment.

Ví dụ báo cáo bán hàng dùng Order Date còn báo cáo Finance dùng Recognition Date. Nếu một đơn đặt ngày cuối tháng nhưng ghi nhận sang tháng sau, hai báo cáo có thể hợp lệ nhưng không thể so sánh trực tiếp.

## 3. Ghi nhận vấn đề và tái hiện

Không bắt đầu bằng việc sửa công thức. Trước tiên tạo một bản ghi điều tra có đủ ngữ cảnh.

### 3.1. Thông tin cần thu thập

| Trường | Ví dụ |
|---|---|
| Incident ID | BI-INC-2026-014 |
| Report/visual | Sales Overview / Net Revenue card |
| Người báo | Sales Operations |
| Thời điểm quan sát | 2026-02-05 09:20 Asia/Ho_Chi_Minh |
| Kỳ dữ liệu | 2026-02-01 đến 2026-02-04 |
| Filter | Region = North, Status = Complete |
| Expected | 340.000 nghìn VND |
| Actual | 590.000 nghìn VND |
| Chênh lệch | +250.000 nghìn VND |
| Data as-of | 2026-02-05 06:00 |
| Last refresh | 2026-02-05 06:12 |
| User context | Persona Sales North |
| Model/version | sales_semantic v1.8 |

Đây là ví dụ minh họa; trong thực tế dùng giá trị, đơn vị và thời điểm của incident đang xử lý.

### 3.2. Cố định ngữ cảnh truy vấn

Khi tái hiện, cố định:

1. Report URL và tên visual.
2. Filter, slicer, parameter và drill path.
3. Kỳ dữ liệu và timezone.
4. Tài khoản hoặc persona.
5. Data as-of timestamp và refresh ID.
6. Metric version, model version và nguồn dữ liệu.
7. Thao tác chính xác làm phát sinh sai lệch.

Nếu một người dùng nói “số lúc sáng khác số bây giờ”, cần biết refresh hoặc dữ liệu nguồn đã thay đổi chưa. Nếu không giữ snapshot hoặc query ID, việc tái hiện có thể không còn cùng dữ kiện.

### 3.3. Xác định độ ưu tiên

- **Critical:** sai số ảnh hưởng báo cáo tài chính, quyết định điều hành trọng yếu hoặc có dấu hiệu lộ dữ liệu.
- **High:** KPI trọng yếu sai hoặc một nhóm người dùng nhận số liệu sai đáng kể.
- **Medium:** một phân tích phụ sai nhưng có workaround.
- **Low:** lỗi định dạng/nhãn không làm thay đổi ý nghĩa số liệu.

Ưu tiên theo ảnh hưởng và độ nhạy của quyết định, không chỉ theo số tiền tuyệt đối. Một sai lệch nhỏ ở báo cáo hoa hồng cá nhân có thể nhạy cảm hơn sai lệch lớn ở một biểu đồ xu hướng không dùng để quyết toán.

## 4. Lập bản đồ lineage và tìm lớp sai đầu tiên

Một luồng BI phổ biến:

~~~mermaid
flowchart LR
    A[Source system] --> B[Ingestion / CDC]
    B --> C[Raw / Landing]
    C --> D[Staging / Clean]
    D --> E[Fact and Dimension Mart]
    E --> F[Semantic Model]
    F --> G[Measure / Calculation]
    G --> H[Dashboard / Export]
    I[Metric Contract] --> F
    I --> G
    J[Refresh and Access Policy] --> H
~~~

Điều tra từ đầu tới cuối nhưng so sánh từng ranh giới:

1. Nguồn có đúng bản ghi không?
2. Raw/Landing có nhận đủ và đúng bản ghi từ nguồn không?
3. Staging có chuẩn hóa, deduplicate và giữ đúng trạng thái không?
4. Fact/dimension có đúng grain và quan hệ không?
5. Semantic model có join/filter đúng không?
6. Measure có đúng công thức và aggregation không?
7. Visual có filter context, date và formatting đúng không?

Ghi lại số dòng, khóa, tổng tiền và thời điểm ở từng lớp. Lớp đầu tiên lệch so với lớp trước hoặc nguồn là nơi cần điều tra sâu hơn.

### 4.1. Bảng so sánh theo lớp

| Lớp | Kiểm tra | Bằng chứng |
|---|---|---|
| Source | Bản ghi và trạng thái nghiệp vụ | Query nguồn hoặc báo cáo hệ thống |
| Raw | Đã nhận đủ event chưa? Có event trùng không? | Batch ID, source sequence |
| Staging | Chuẩn hóa ngày, tiền, status và khóa đúng chưa? | Transform SQL và quality tests |
| Mart | Grain, join, SCD và aggregate đúng chưa? | Row count, key test, reconciliation |
| Semantic | Relationship, measure và filter đúng chưa? | Model metadata, DAX/LookML/calculation |
| Visual | Filter, context, total và format đúng chưa? | Query/visual result và screenshot |

### 4.2. Dùng phương pháp chia đôi phạm vi

Nếu lineage dài, so sánh kết quả tại các điểm trung gian theo thứ tự. Khi raw đúng nhưng staging sai, tập trung vào transform; không cần tiếp tục điều tra visual trước khi xử lý lớp staging.

Có thể dùng cách chia đôi:

- So sánh source với raw.
- Nếu đúng, so sánh raw với staging.
- Nếu đúng, so sánh staging với mart.
- Tiếp tục đến semantic và visual.

Mỗi lần chỉ thay đổi một biến điều tra. Không sửa nhiều filter, join và công thức cùng lúc vì sẽ khó xác định thay đổi nào làm kết quả đúng.

## 5. Kiểm tra dữ liệu nguồn và ingestion

### 5.1. Xác minh source of truth

Xác định hệ thống có thẩm quyền cho từng trường:

- Order system quản lý trạng thái đơn.
- Billing/Finance system quản lý bút toán ghi nhận.
- CRM quản lý khách hàng và account owner.
- Product master quản lý mã và phân loại sản phẩm.
- HR system quản lý nhân viên và phòng ban.

Không mặc định một hệ thống là nguồn chuẩn cho mọi thuộc tính. Ví dụ Order System có thể là nguồn chuẩn cho Order Date nhưng Finance System là nguồn chuẩn cho Recognition Date.

### 5.2. Kiểm tra bản ghi ở nguồn

Truy vấn một tập khóa cụ thể, ưu tiên các dòng gây chênh lệch:

~~~sql
SELECT
  order_line_id,
  order_id,
  order_date,
  order_status,
  region,
  quantity,
  unit_price,
  discount_amount,
  updated_at
FROM source_sales.order_lines
WHERE order_id IN ('O100', 'O101', 'O103')
ORDER BY order_id, order_line_id;
~~~

Đối chiếu:

- Khóa có tồn tại ở nguồn không?
- Trạng thái hiện tại và lịch sử trạng thái là gì?
- Có cập nhật hoặc hủy sau thời điểm warehouse nạp không?
- Bản ghi có bị xóa mềm hoặc hard delete không?
- Thời gian cập nhật nguồn có lớn hơn watermark không?

### 5.3. Kiểm tra ingestion và CDC

Một giao dịch có thể tồn tại ở nguồn nhưng chưa có trong warehouse do:

- Batch thất bại hoặc bị bỏ qua.
- CDC checkpoint nhảy qua event lỗi.
- Event đến sai thứ tự.
- Watermark dựa trên Event Date thay vì ingestion/update time.
- Schema mới làm parser loại bỏ bản ghi.
- Retry tạo duplicate.
- Delete event không được chuyển thành tombstone.

So sánh số event, source sequence, batch ID và thời điểm ingest. Nếu raw thiếu event, không sửa mart bằng cách cộng tay một dòng; cần khôi phục pipeline hoặc nạp lại có kiểm soát.

### 5.4. Kiểm tra dữ liệu đến muộn

Đơn có Order Date ngày 30/01 nhưng đến warehouse ngày 05/02 vẫn phải xuất hiện trong kỳ tháng 1 nếu metric dùng Order Date. Nếu metric dùng Recognition Date, cần xác định ngày ghi nhận thực tế.

Kiểm tra:

- Source created_at/updated_at.
- Event date/business date.
- Ingested_at.
- Incremental refresh window.
- Backfill history.

Không dùng MAX(Event Date) làm watermark duy nhất nếu nguồn có late-arriving records.

## 6. Kiểm tra grain và join fanout

Đây là một nguyên nhân phổ biến làm tổng tiền cao bất thường.

### 6.1. Grain của bảng

Grain mô tả một dòng đại diện cho điều gì:

- Sales Order Header: một dòng mỗi đơn hàng.
- Sales Order Line: một dòng mỗi dòng hàng trong đơn.
- Payment: một dòng mỗi lần thanh toán.
- Shipment: một dòng mỗi lần giao hàng.
- Refund: một dòng mỗi lần hoàn tiền.

Nếu một đơn có 3 dòng hàng và 2 lần thanh toán, join trực tiếp Order Line với Payment theo Order ID có thể tạo 6 dòng. Revenue của mỗi dòng hàng bị lặp 2 lần.

### 6.2. Ví dụ dữ liệu

Bảng Sales Order Line:

| Order Line | Order | Region | Status | Net Revenue |
|---|---|---|---|---:|
| L001 | O100 | North | Complete | 180 |
| L002 | O100 | North | Complete | 70 |
| L003 | O101 | North | Complete | 90 |
| L004 | O103 | South | Cancelled | 50 |

Bảng Payment:

| Payment ID | Order | Amount |
|---|---|---:|
| P01 | O100 | 100 |
| P02 | O100 | 150 |
| P03 | O101 | 90 |

Nếu KPI Net Revenue chỉ tính đơn Complete:

- O100 = 180 + 70 = 250.
- O101 = 90.
- O103 bị loại vì Cancelled.
- Tổng đúng = **340**.

### 6.3. Phép join gây fanout

~~~sql
SELECT
  SUM(l.net_revenue) AS net_revenue,
  COUNT(*) AS joined_rows,
  COUNT(DISTINCT l.order_line_id) AS distinct_order_lines
FROM mart.sales_order_lines AS l
JOIN mart.orders AS o
  ON o.order_id = l.order_id
LEFT JOIN mart.payments AS p
  ON p.order_id = l.order_id
WHERE o.order_status = 'Complete';
~~~

O100 có hai dòng hàng và hai dòng thanh toán. Sau join, hai dòng hàng được lặp hai lần:

- L001: 180 + 180.
- L002: 70 + 70.
- L003: 90.
- Tổng sai = **590**.
- Tổng đúng = **340**.

Chênh lệch **250** chính là phần doanh thu của O100 bị cộng lặp do hai payment rows. Các bảng riêng lẻ vẫn có thể đúng; lỗi nằm ở grain của phép join.

### 6.4. Cách phát hiện fanout

~~~sql
SELECT
  COUNT(*) AS joined_row_count,
  COUNT(DISTINCT l.order_line_id) AS distinct_line_count,
  COUNT(DISTINCT l.order_id) AS distinct_order_count,
  SUM(l.net_revenue) AS joined_revenue
FROM mart.sales_order_lines AS l
JOIN mart.orders AS o
  ON o.order_id = l.order_id
LEFT JOIN mart.payments AS p
  ON p.order_id = l.order_id
WHERE o.order_status = 'Complete';
~~~

Nếu joined_row_count lớn hơn distinct_line_count trong khi fact được kỳ vọng có một dòng mỗi order_line_id, cần kiểm tra quan hệ one-to-many. Đây là tín hiệu chẩn đoán; không phải mọi trường hợp nhiều dòng đều sai vì grain có thể khác theo thiết kế.

### 6.5. Cách sửa an toàn

**Cách 1: Không join bảng payment nếu KPI không cần payment.**

~~~sql
SELECT
  SUM(l.net_revenue) AS net_revenue
FROM mart.sales_order_lines AS l
JOIN mart.orders AS o
  ON o.order_id = l.order_id
WHERE o.order_status = 'Complete';
~~~

**Cách 2: Tổng hợp payment về grain một dòng mỗi order trước khi join.**

~~~sql
WITH sales_by_order AS (
  SELECT
    l.order_id,
    SUM(l.net_revenue) AS net_revenue
  FROM mart.sales_order_lines AS l
  JOIN mart.orders AS o
    ON o.order_id = l.order_id
  WHERE o.order_status = 'Complete'
  GROUP BY l.order_id
),
payment_by_order AS (
  SELECT
    order_id,
    SUM(amount) AS paid_amount
  FROM mart.payments
  GROUP BY order_id
)
SELECT
  SUM(s.net_revenue) AS net_revenue,
  SUM(p.paid_amount) AS paid_amount
FROM sales_by_order AS s
LEFT JOIN payment_by_order AS p
  ON p.order_id = s.order_id;
~~~

Hai CTE đều có grain một dòng mỗi Order ID trước khi join. Vì vậy, payment amount không bị lặp theo số dòng hàng. Nếu cần phân tích cả hai chỉ số theo một dimension khác, dimension đó phải được xác định ở grain tương thích hoặc được phân bổ theo quy tắc nghiệp vụ rõ ràng.

**Cách 3: Dùng hai fact riêng và measure riêng.**

Giữ Sales Line Fact và Payment Fact ở grain tự nhiên; kết nối qua dimension Order hoặc semantic relationship được thiết kế có chủ đích. Không ép hai fact khác grain thành một bảng phẳng chỉ để tiện vẽ dashboard.

Không dùng SUM(DISTINCT net_revenue) để chữa fanout. Hai dòng hàng hợp lệ có thể có cùng số tiền; DISTINCT sẽ loại nhầm giá trị và làm tổng thấp hơn.

## 7. Kiểm tra khóa, mapping và quan hệ dimension

### 7.1. Khóa trùng và khóa thiếu

~~~sql
SELECT
  order_line_id,
  COUNT(*) AS row_count
FROM mart.sales_order_lines
GROUP BY order_line_id
HAVING COUNT(*) > 1;
~~~

Nếu grain yêu cầu một dòng mỗi order_line_id, kết quả phải rỗng. Nếu bảng lưu nhiều phiên bản lịch sử, phải kiểm tra composite key hoặc current-row flag thay vì giả định một khóa duy nhất.

### 7.2. Orphan keys

~~~sql
SELECT
  l.product_id,
  COUNT(*) AS affected_lines
FROM mart.sales_order_lines AS l
LEFT JOIN mart.dim_product AS d
  ON d.product_id = l.product_id
WHERE d.product_id IS NULL
GROUP BY l.product_id;
~~~

Orphan key có thể làm mất dòng khi dùng INNER JOIN hoặc làm dimension hiển thị Unknown khi dùng LEFT JOIN. Xác định đó là lỗi mapping, dimension chưa được nạp hay giá trị hợp lệ cần thêm vào master.

### 7.3. Slowly Changing Dimension

Nếu dimension lưu lịch sử theo thời gian, join cần xét hiệu lực:

- effective_from <= event timestamp.
- effective_to > event timestamp hoặc effective_to là open-ended.
- Chỉ một version dimension được khớp tại thời điểm giao dịch.

Nếu một fact khớp nhiều version dimension, tổng có thể bị nhân. Nếu luôn join vào current row, báo cáo lịch sử có thể hiển thị Region/Owner hiện tại thay cho thuộc tính tại thời điểm phát sinh.

## 8. Kiểm tra định nghĩa metric và filter context

### 8.1. Đối chiếu metric contract

Trước khi xem công thức, đọc định nghĩa:

- Grain đầu vào.
- Date field.
- Trạng thái được tính.
- Cách xử lý return/discount/tax.
- Currency và exchange rate.
- NULL/zero/negative.
- Aggregation.
- Filter mặc định.

Nếu dashboard dùng metric khác contract, đó là lỗi semantic dù SQL chạy thành công.

### 8.2. Tổng, distinct count và tỷ lệ

Không phải measure nào cũng cộng được:

- Revenue thường additive theo các dimension phù hợp.
- Distinct Customer Count không additive qua Region nếu một khách mua ở nhiều vùng.
- Average Order Value = Revenue / Distinct Orders; không cộng các AOV theo vùng để ra AOV toàn công ty.
- Margin Rate = Profit / Revenue; phải tính lại từ tổng tử số và mẫu số.
- Inventory balance là semi-additive theo thời gian; không cộng số dư cuối ngày qua nhiều ngày.

Ví dụ AOV:

~~~sql
SELECT
  SUM(net_revenue) / NULLIF(COUNT(DISTINCT order_id), 0) AS aov
FROM mart.sales_order_lines
WHERE order_status = 'Complete';
~~~

Không lấy AOV từng Region cộng lại để tính AOV tổng. Phải tính lại từ tổng doanh thu và số đơn duy nhất ở phạm vi tổng.

### 8.3. Filter context

Kiểm tra các filter đến từ:

- Report/page/visual filters.
- Slicer và parameter.
- Drill-through.
- Cross-filter từ visual khác.
- Row-level security.
- Filter trong measure hoặc semantic model.

Một measure có thể đúng khi xem toàn bộ dữ liệu nhưng sai trong một visual do filter context. Kiểm tra filter pane và điều kiện ẩn trong calculation.

### 8.4. Date field và timezone

Một model có thể có Order Date, Ship Date, Payment Date và Recognition Date. Xác nhận visual dùng đúng date relationship hoặc date field.

Với timestamp UTC:

- Chuyển về timezone nghiệp vụ trước khi xác định ngày nếu quy tắc yêu cầu.
- Xác định cutoff ngày và giờ.
- Kiểm tra bản ghi gần nửa đêm.
- Kiểm tra daylight saving nếu hoạt động ở nhiều quốc gia.

Nếu một giao dịch lúc 17:30 UTC ngày 31/01 tương ứng 00:30 ngày 01/02 ở Việt Nam, grouping theo UTC và Asia/Ho_Chi_Minh sẽ cho hai tháng khác nhau.

## 9. Kiểm tra logic tính toán trong công cụ BI

### 9.1. Power BI và DAX

Ví dụ measure:

~~~dax
Net Revenue :=
CALCULATE(
    SUM(SalesLines[NetRevenue]),
    Orders[Status] = "Complete"
)
~~~

Khi kết quả sai, kiểm tra:

- Relationship giữa SalesLines và Orders có đúng cardinality không?
- Có quan hệ many-to-many hoặc bidirectional ngoài ý muốn không?
- Status filter có được truyền tới fact không?
- Measure có dùng ALL, REMOVEFILTERS hoặc ALLEXCEPT làm bỏ filter không?
- Date relationship nào đang active?
- RLS có làm user nhìn thấy một tập dữ liệu khác không?
- Visual total có dùng measure khác hoặc calculation group không?

Tạo một table visual chẩn đoán gồm Order ID, Order Line ID, Status và NetRevenue để so sánh từng dòng với query SQL tham chiếu.

### 9.2. Tableau

Khi Tableau khác SQL, kiểm tra:

- Data source relationship hay physical join.
- Cardinality và referential integrity assumptions.
- Filter order và context filters.
- FIXED/INCLUDE/EXCLUDE LOD expressions.
- Table calculations và addressing/partitioning.
- Aggregation như SUM, AVG, COUNTD và ATTR.
- Extract snapshot có mới không.

FIXED LOD có thể được tính ở mức chi tiết khác với dimension trong view và chịu thứ tự filter khác với người mới học thường dự đoán. Hãy đối chiếu filter order và grain của phép tính, không chỉ nhìn công thức.

### 9.3. Looker và LookML

Khi measure Looker bị tăng hoặc giảm:

- Kiểm tra join relationship khai báo one_to_one, many_to_one, one_to_many hay many_to_many có đúng thực tế không.
- Kiểm tra join key và điều kiện sql_on.
- Kiểm tra fanout từ bảng child.
- Kiểm tra measure type: sum, count, count_distinct, average hoặc number.
- Kiểm tra symmetric aggregates và fanout handling của dialect/model.
- Kiểm tra access_filter và user attributes.
- Kiểm tra Explore có thêm join làm thay đổi grain.

Không khai báo relationship many_to_one chỉ để tránh lỗi. Relationship phải phản ánh dữ liệu thực; khai báo sai có thể làm kết quả trông đúng ở một truy vấn nhưng sai ở truy vấn khác.

### 9.4. Excel và Power Query

Kiểm tra:

- Source range/table có bao phủ hết dòng mới không.
- Power Query có filter hoặc remove duplicates ngoài ý muốn không.
- Merge Queries có tạo nhiều dòng cho một khóa không.
- Data type của date/decimal có bị chuyển sai locale không.
- PivotTable đang dùng cache cũ hay đã refresh.
- SUMIFS/COUNTIFS có đúng điều kiện và vùng tham chiếu không.
- Formula copy xuống đủ dòng không.
- External links đang trỏ đúng file và sheet không.

Nếu Merge Queries tạo thêm dòng, kiểm tra số match ở bảng bên phải cho mỗi khóa. Một khóa đáng lẽ một match nhưng thực tế nhiều match là dấu hiệu join fanout.

## 10. Kiểm tra refresh, snapshot và dữ liệu lịch sử

### 10.1. Last refresh không phải data as-of

Phân biệt:

- Last refresh: thời điểm job hoàn tất.
- Source watermark: mốc dữ liệu nguồn đã được nạp.
- Data as-of: thời điểm nghiệp vụ mà dữ liệu phản ánh.
- Business period complete: kỳ đã nhận đủ dữ liệu theo quy tắc.

Job có thể Success nhưng source chưa hoàn tất. Khi đó báo cáo mới về thời gian kỹ thuật nhưng vẫn thiếu giao dịch.

### 10.2. Kiểm tra incremental refresh

Nếu số liệu cũ không thay đổi sau khi nguồn điều chỉnh:

- Kiểm tra refresh window.
- Kiểm tra watermark.
- Kiểm tra updated_at/ingested_at.
- Kiểm tra CDC update/delete event.
- Kiểm tra overlap và deduplication.
- Kiểm tra partition nào thực sự được refresh.
- Kiểm tra backfill cho kỳ ngoài lookback.

Không kết luận dữ liệu lịch sử đúng chỉ vì partition mới nhất đã refresh thành công.

### 10.3. Kiểm tra cache và extract

Nếu SQL mới nhưng dashboard cũ:

- Kiểm tra semantic cache/query cache.
- Kiểm tra Tableau extract timestamp.
- Kiểm tra Power BI refresh history/DirectQuery behavior.
- Kiểm tra Looker PDT build và datagroup trigger.
- Kiểm tra Excel connection refresh và Pivot cache.
- Kiểm tra Looker Studio data freshness/cache.

Ghi riêng thời điểm dữ liệu ở nguồn, thời điểm model/extract được cập nhật và thời điểm visual được truy vấn.

## 11. Đối soát theo từng lớp bằng SQL

Một bộ truy vấn điều tra nên trả lời được bốn câu hỏi:

1. Có bao nhiêu dòng?
2. Có bao nhiêu khóa duy nhất?
3. Tổng KPI là bao nhiêu?
4. Phân bổ theo ngày/trạng thái/vùng có gì khác?

### 11.1. So sánh row count và distinct key

~~~sql
SELECT
  'staging' AS layer_name,
  COUNT(*) AS row_count,
  COUNT(DISTINCT order_line_id) AS distinct_keys
FROM bi_prod.staging.sales_order_lines
UNION ALL
SELECT
  'mart' AS layer_name,
  COUNT(*) AS row_count,
  COUNT(DISTINCT order_line_id) AS distinct_keys
FROM bi_prod.mart.sales_order_lines;
~~~

Nếu mart có nhiều dòng hơn staging, kiểm tra join hoặc duplicate trong transform. Nếu ít hơn, kiểm tra filter, INNER JOIN, rejected rows và deduplication.

### 11.2. So sánh KPI theo ngày và vùng

~~~sql
SELECT
  order_date,
  region,
  order_status,
  COUNT(*) AS line_count,
  COUNT(DISTINCT order_id) AS order_count,
  SUM(net_revenue) AS net_revenue
FROM bi_prod.mart.sales_order_lines
GROUP BY order_date, region, order_status
ORDER BY order_date, region, order_status;
~~~

So sánh ở mức chi tiết trước khi chỉ nhìn grand total. Tổng chung có thể khớp do hai sai lệch bù trừ nhau.

### 11.3. Tìm khóa chỉ có ở một lớp

~~~sql
SELECT s.order_line_id
FROM bi_prod.staging.sales_order_lines AS s
LEFT JOIN bi_prod.mart.sales_order_lines AS m
  ON m.order_line_id = s.order_line_id
WHERE m.order_line_id IS NULL;
~~~

Truy vấn này tìm dòng có ở staging nhưng thiếu ở mart. Dùng truy vấn ngược lại để tìm dòng chỉ có ở mart. Nếu mart có lịch sử hoặc filter hợp lệ, hãy giới hạn so sánh cùng phạm vi trước khi kết luận.

## 12. Tìm nguyên nhân gốc và sửa đúng lớp

### 12.1. Root cause khác symptom

Ví dụ:

- Symptom: doanh thu cao hơn 250.
- Root cause: join Sales Line với Payment ở grain Order ID làm lặp các dòng hàng của đơn có nhiều payment.
- Fix: tách fact hoặc aggregate payment về một dòng mỗi order trước khi join.
- Regression: kiểm tra tổng theo ngày, vùng, đơn và sản phẩm; kiểm tra số dòng và khóa.

Không ghi “đã sửa dashboard” nếu nguyên nhân thực nằm ở mart hoặc semantic model. Cần mô tả lớp gây lỗi và vì sao cách sửa loại bỏ nguyên nhân.

### 12.2. Phân loại nguyên nhân

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Source | Trạng thái hoặc số tiền nguồn sai | Chuyển Data Owner/source owner xử lý |
| Ingestion | Thiếu event, duplicate, watermark sai | Replay/backfill batch có kiểm soát |
| Transformation | Filter, cast, timezone hoặc dedup sai | Sửa SQL/Power Query và test |
| Modeling | Join fanout, relationship sai, SCD overlap | Sửa grain/key/relationship |
| Metric | Công thức hoặc định nghĩa khác contract | Metric Owner phê duyệt sửa |
| Visualization | Filter context, total, table calc hoặc format | Sửa visual/calculation |
| Security | RLS/CLS hoặc credentials khác nhau | Sửa policy và chạy access tests |
| Freshness/cache | Extract/PDT/cache cũ | Refresh đúng lớp và xác nhận timestamp |

### 12.3. Sửa, replay và regression

1. Tạo bản sửa có kiểm soát trong Development.
2. Viết test tái hiện lỗi trước khi sửa nếu có thể.
3. Sửa đúng lớp và ghi lý do.
4. Chạy test đơn vị/quality test liên quan.
5. Chạy reconciliation ở cùng grain và cùng filter.
6. Chạy regression cho dashboard và consumer downstream.
7. Backfill/rebuild phạm vi bị ảnh hưởng nếu cần.
8. Review và triển khai theo release process.
9. Xác minh lại bằng tài khoản và dữ liệu production phù hợp.

Không chỉnh trực tiếp số liệu trên dashboard để ép khớp expected. Không sửa source data bằng tay trong warehouse nếu không có change record và audit trail.

## 13. Ghi nhận kết quả điều tra

Một incident record tối thiểu cần có:

| Trường | Nội dung |
|---|---|
| Incident ID | Mã duy nhất |
| Symptom | Người dùng thấy gì? |
| Scope | Report, KPI, kỳ, vùng, user bị ảnh hưởng |
| Expected/Actual | Giá trị và đơn vị |
| Reproduction | Filter, query, timestamp, persona |
| First incorrect layer | Lớp đầu tiên khác kỳ vọng |
| Root cause | Nguyên nhân gốc đã được chứng minh |
| Evidence | Query, log, screenshot, row IDs |
| Fix | Thay đổi nào được thực hiện |
| Backfill | Phạm vi và batch ID |
| Regression | Test đã chạy và kết quả |
| Owner | Người xử lý và người phê duyệt |
| User communication | Nội dung và thời điểm thông báo |

Evidence cần che thông tin cá nhân, token và dữ liệu nhạy cảm. Giữ query ID, batch ID và version để người khác có thể truy lại mà không cần lưu secret.

## 14. Bài thực hành: điều tra doanh thu tăng bất thường

Một dashboard Sales Overview hiển thị Net Revenue cao hơn báo cáo tham chiếu. Metric contract quy định:

- Grain: một dòng hàng trong đơn.
- Chỉ tính Order Status = Complete.
- Net Revenue đã trừ discount, chưa gồm VAT.
- Dùng Order Date theo timezone Asia/Ho_Chi_Minh.
- Không tính đơn Cancelled.

Dữ liệu test ở bảng Sales Order Line:

| Order Line | Order | Region | Status | Net Revenue |
|---|---|---|---|---:|
| L001 | O100 | North | Complete | 180 |
| L002 | O100 | North | Complete | 70 |
| L003 | O101 | North | Complete | 90 |
| L004 | O103 | South | Cancelled | 50 |

Dữ liệu Payment:

| Payment ID | Order | Amount |
|---|---|---:|
| P01 | O100 | 100 |
| P02 | O100 | 150 |
| P03 | O101 | 90 |

Đơn vị tiền trong bộ dữ liệu giả lập là nghìn VND. Hai dòng hàng của O100 có hai payment; O101 có một payment. Dashboard hiển thị 590 trong khi metric contract kỳ vọng 340.

Yêu cầu:

1. Tính Net Revenue đúng theo metric contract.
2. Xác định grain của Sales Order Line và Payment.
3. Mô tả số dòng sau khi join hai bảng theo Order ID.
4. Viết query phát hiện fanout bằng COUNT(*) và COUNT(DISTINCT order_line_id).
5. Xác định lớp đầu tiên cần kiểm tra trong lineage.
6. Đề xuất hai cách sửa mà không dùng SUM(DISTINCT amount).
7. Nêu các regression tests theo ngày, vùng, đơn và sản phẩm.
8. Xác định evidence cần lưu trong incident record.

### Gợi ý tự đối chiếu

- O100 = 180 + 70 = 250.
- O101 = 90.
- O103 bị loại vì Cancelled.
- Net Revenue đúng = **340 nghìn VND**.
- Join với Payment tạo bốn dòng cho O100 (hai line × hai payment) và một dòng cho O101, tổng năm dòng; revenue bị tính thành **590 nghìn VND**.
- Chênh lệch = **250 nghìn VND**, chính là phần doanh thu O100 bị lặp thêm một lần.
- Sửa bằng cách bỏ join Payment nếu không cần, aggregate Payment về grain Order trước khi join, hoặc giữ hai fact riêng.
- Không dùng SUM(DISTINCT Net Revenue), vì hai dòng hàng hợp lệ có thể có cùng giá trị.

## 15. Checklist trước khi đóng incident

### Tái hiện và phạm vi

- [ ] Có Incident ID, report, visual, kỳ dữ liệu và persona.
- [ ] Expected/Actual có đơn vị và metric definition.
- [ ] Filter, timezone, data-as-of và refresh ID được ghi lại.
- [ ] Đã xác định người dùng, KPI và báo cáo downstream bị ảnh hưởng.

### Truy vết và nguyên nhân

- [ ] Đã kiểm tra source of truth.
- [ ] Đã so sánh source, raw, staging, mart, semantic và visual.
- [ ] Đã kiểm tra khóa trùng, khóa thiếu và orphan keys.
- [ ] Đã xác minh grain và cardinality của join.
- [ ] Đã kiểm tra filter, date field, timezone, status và currency.
- [ ] Đã kiểm tra watermark, late-arriving, cache và refresh.
- [ ] Root cause có bằng chứng tái hiện.

### Khắc phục và đóng incident

- [ ] Fix nằm ở đúng lớp.
- [ ] Có test tái hiện lỗi và regression tests.
- [ ] Reconciliation PASS theo tolerance được phê duyệt.
- [ ] Backfill/rebuild có batch ID và audit trail.
- [ ] Security và quyền truy cập được kiểm tra nếu liên quan.
- [ ] Report Owner/Metric Owner xác nhận kết quả.
- [ ] Người dùng được thông báo về ảnh hưởng và thời điểm khôi phục.
- [ ] Incident record lưu fix, evidence, owner và bài học.

## Ghi nhớ

**Đừng sửa con số trước khi tìm được lớp đầu tiên làm nó sai.** Tái hiện cùng filter và thời điểm, xác nhận metric contract, lần theo source → ingestion → staging → mart → semantic → visual, rồi kiểm tra grain, join, filter context, date và refresh. Một root cause tốt phải giải thích được sai lệch, có bằng chứng và có regression test chứng minh lỗi không quay lại.

## Tài liệu tham khảo

- [Microsoft Learn — Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Microsoft Learn — DAX overview](https://learn.microsoft.com/dax/dax-overview)
- [Tableau Help — Relationships, joins, and unions](https://help.tableau.com/current/pro/desktop/en-us/relate_tables.htm)
- [Tableau Help — Order of Operations](https://help.tableau.com/current/pro/desktop/en-us/order_of_operations.htm)
- [Google Cloud — Looker joins](https://cloud.google.com/looker/docs/working-with-joins)
- [Google Cloud — LookML reference: relationship](https://cloud.google.com/looker/docs/reference/param-explore-join-relationship)
- [Google Cloud — BigQuery query syntax](https://cloud.google.com/bigquery/docs/reference/standard-sql/query-syntax)
- [dbt — Data tests](https://docs.getdbt.com/docs/build/data-tests)
