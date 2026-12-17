# Quản lý thay đổi ở nguồn và cập nhật báo cáo phụ thuộc

Trong **Business Intelligence (BI)**, báo cáo thường phụ thuộc vào nhiều hệ thống nguồn như ERP, CRM, nền tảng thanh toán, kho vận hoặc ứng dụng nội bộ. Khi một hệ thống nguồn đổi tên cột, thay đổi kiểu dữ liệu, sửa ý nghĩa trạng thái hoặc chuyển múi giờ, các bảng warehouse, semantic model, KPI và dashboard phía sau có thể sai hoặc ngừng hoạt động. Một thay đổi có vẻ nhỏ ở nguồn đôi khi ảnh hưởng đến nhiều nhóm người dùng.

**Quản lý thay đổi ở nguồn và cập nhật báo cáo phụ thuộc** là quy trình nhận biết thay đổi, đánh giá tác động, thông báo cho các bên liên quan, chuẩn bị phương án tương thích, kiểm thử và triển khai đồng bộ. Mục tiêu là duy trì tính chính xác và khả dụng của báo cáo trong suốt quá trình hệ thống nguồn thay đổi.

Bài học thuộc chương **Vận hành** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là quản lý thay đổi ở nguồn và cập nhật báo cáo phụ thuộc, bao gồm hợp đồng dữ liệu, phân loại thay đổi, lineage và consumer mapping, đánh giá tác động, thông báo, chiến lược tương thích, migration, backfill, đối soát, rollback và giám sát sau thay đổi.

Sau bài học, bạn có thể:

- Giải thích vì sao thay đổi nguồn có thể ảnh hưởng đến nhiều báo cáo.
- Phân biệt thay đổi tương thích, thay đổi phá vỡ và thay đổi ngữ nghĩa.
- Thiết lập hợp đồng dữ liệu giữa nhóm nguồn và nhóm BI.
- Truy vết phụ thuộc từ bảng nguồn đến warehouse, semantic model và dashboard.
- Đánh giá mức độ ảnh hưởng và ưu tiên xử lý.
- Lập thông báo thay đổi với thời điểm, phạm vi và người chịu trách nhiệm.
- Chọn cách migration như mở rộng trước, chạy song song hoặc chuyển đổi trực tiếp.
- Lập kế hoạch backfill và đối soát dữ liệu lịch sử.
- Kiểm thử consumer, triển khai, rollback và đóng thay đổi có bằng chứng.

## 1. Vì sao thay đổi ở nguồn cần được quản lý?

Một hệ thống nguồn có thể phục vụ nhiều mục đích. Ví dụ bảng đơn hàng trong ERP được dùng cho:

- Báo cáo doanh thu ngày.
- Báo cáo hiệu quả bán hàng theo khu vực.
- Báo cáo công nợ và đối soát thanh toán.
- Phân tích tỷ lệ hủy đơn.
- Dashboard điều hành và cảnh báo theo ngưỡng.

Nếu nhóm ERP đổi `order_status` từ chuỗi sang mã số mà không thông báo, truy vấn downstream có thể lỗi hoặc phân loại sai trạng thái. Nếu nguồn thay đổi ý nghĩa `confirmed_at`, báo cáo có thể vẫn chạy nhưng gán giao dịch vào sai ngày. Loại lỗi thứ hai nguy hiểm vì kết quả trông hợp lệ nhưng sai nghiệp vụ.

Quản lý thay đổi giúp:

1. Biết thay đổi nào đang được đề xuất và khi nào có hiệu lực.
2. Xác định tất cả consumer có thể bị ảnh hưởng.
3. Đánh giá tác động kỹ thuật và nghiệp vụ trước khi triển khai.
4. Chuẩn bị tương thích, migration và kiểm thử.
5. Phối hợp lịch phát hành giữa nhóm nguồn và nhóm BI.
6. Có phương án phục hồi nếu kết quả không đạt.

Không phải thay đổi nào cũng cần quy trình phức tạp. Đổi mô tả nội bộ có thể chỉ cần cập nhật metadata; đổi grain hoặc ý nghĩa trạng thái cần đánh giá và phê duyệt rộng hơn.

## 2. Phân loại thay đổi nguồn

Phân loại thay đổi là bước đầu để xác định mức kiểm soát và cách migration.

### 2.1. Thay đổi tương thích (Compatible/Additive)

Thay đổi bổ sung mà consumer hiện tại vẫn hoạt động theo hợp đồng cũ.

Ví dụ:

- Thêm cột `sales_channel` nullable.
- Thêm một giá trị trạng thái mới mà consumer cũ có thể bỏ qua an toàn theo hợp đồng.
- Thêm bảng dimension mới không làm thay đổi bảng đang dùng.
- Bổ sung metadata hoặc mô tả.

Thay đổi additive vẫn cần kiểm tra. Một consumer có thể dùng `SELECT *`, hoặc một kiểm tra accepted values có thể thất bại khi xuất hiện giá trị mới.

### 2.2. Thay đổi phá vỡ (Breaking Change)

Thay đổi khiến consumer hiện tại không còn hoạt động hoặc kết quả thay đổi ngoài hợp đồng đã thống nhất.

Ví dụ:

- Xóa hoặc đổi tên cột đang được sử dụng.
- Đổi kiểu dữ liệu từ số sang chuỗi.
- Đổi grain từ một dòng mỗi đơn hàng sang một dòng mỗi dòng hàng.
- Thay đổi khóa chính hoặc cách join.
- Đổi timezone hoặc quy tắc gán kỳ.
- Thay đổi quy tắc hủy/hoàn trả làm thay đổi KPI.

Breaking change cần thông báo trước, đánh giá consumer, kế hoạch migration và thời điểm ngừng hỗ trợ phiên bản cũ.

### 2.3. Thay đổi ngữ nghĩa (Semantic Change)

Schema có thể không đổi nhưng ý nghĩa dữ liệu thay đổi.

Ví dụ:

- `status = 2` trước đây nghĩa là Confirmed, nay nghĩa là Packed.
- `net_amount` trước đây chưa trừ hoàn trả, nay đã trừ hoàn trả.
- `created_at` đổi từ thời điểm tạo đơn sang thời điểm đơn được xác nhận.
- Một vùng kinh doanh được chuyển sang đơn vị quản lý khác.

Semantic change có thể gây sai lệch KPI mà không làm query lỗi. Cần coi đây là thay đổi trọng yếu, cập nhật từ điển dữ liệu/KPI và chạy kiểm thử hồi quy.

### 2.4. Ma trận phân loại

| Loại thay đổi | Ví dụ | Rủi ro | Kiểm soát gợi ý |
|---|---|---|---|
| Additive | Thêm cột nullable | Thấp đến trung bình | Kiểm tra schema, consumer và giá trị mới |
| Breaking | Xóa/đổi tên cột | Cao | Version mới, migration, deprecation |
| Type change | INT sang STRING | Cao | Kiểm tra kiểu, parse, join và sort |
| Grain change | Order sang order line | Rất cao | Thiết kế lại mô hình, measure và đối soát |
| Semantic change | Đổi ý nghĩa status | Rất cao | Owner phê duyệt, mapping mới, KPI regression |
| Timing change | Đổi cutoff hoặc timezone | Cao | Kiểm tra kỳ, freshness, lịch refresh và lịch sử |

Không chỉ dựa vào việc schema diff báo thêm hay xóa cột. Cần xác định ý nghĩa và hành vi dữ liệu có thay đổi không.

## 3. Thiết lập hợp đồng dữ liệu với hệ thống nguồn

**Hợp đồng dữ liệu (Data Contract)** mô tả thỏa thuận giữa bên cung cấp và bên tiêu thụ dữ liệu. Hợp đồng giúp nhóm BI biết dữ liệu nào được cung cấp, theo cấu trúc và quy tắc nào, khi nào thay đổi và ai cần được thông báo.

### 3.1. Thành phần của hợp đồng

| Thành phần | Nội dung |
|---|---|
| Producer | Hệ thống/nhóm chịu trách nhiệm phát dữ liệu. |
| Consumer | Warehouse, semantic model, report hoặc nhóm sử dụng. |
| Schema | Tên trường, kiểu dữ liệu, nullable, khóa và grain. |
| Semantics | Ý nghĩa nghiệp vụ, danh mục trạng thái, đơn vị và timezone. |
| Quality rules | Not null, uniqueness, accepted values, relationship và freshness. |
| Delivery | Batch/stream, lịch, cutoff, watermark và SLA. |
| Change policy | Cách đề xuất, thông báo, versioning và deprecation. |
| Ownership | Data Owner, technical contact và đầu mối hỗ trợ. |
| Recovery | Cách xử lý batch lỗi, dữ liệu đến muộn và phát hành lại. |

### 3.2. Ví dụ hợp đồng cho bảng đơn hàng

Giả sử nguồn ERP cung cấp bảng `erp_orders`:

| Trường | Kiểu | Quy tắc |
|---|---|---|
| `order_id` | STRING | Bắt buộc; mã đơn ổn định. |
| `customer_id` | STRING | Có thể null theo một số loại đơn được duyệt. |
| `order_status` | STRING | Theo danh mục trạng thái có version. |
| `order_created_at` | TIMESTAMP | UTC; thời điểm tạo đơn. |
| `order_confirmed_at` | TIMESTAMP | UTC; thời điểm xác nhận. |
| `net_amount` | DECIMAL(18,2) | VND; định nghĩa chưa gồm/đã gồm hoàn trả phải ghi rõ. |
| `updated_at` | TIMESTAMP | UTC; thời điểm bản ghi được cập nhật. |

Hợp đồng còn phải nêu:

- Grain: một dòng cho mỗi đơn hàng hiện hành.
- Cơ chế phát dữ liệu: batch mỗi 30 phút.
- Watermark: batch hoàn tất đến thời điểm nguồn xác nhận.
- Quy tắc late arriving: bản ghi sửa đổi có thể được phát lại trong cửa sổ 7 ngày.
- Người thông báo thay đổi: ERP Data Owner.
- Thời hạn thông báo breaking change: ví dụ tối thiểu 10 ngày làm việc trước ngày hiệu lực.

Các thông số trên là giả định học tập. Mỗi tổ chức cần thống nhất thời hạn theo khả năng nguồn và mức độ quan trọng của consumer.

### 3.3. Versioning hợp đồng

Có thể áp dụng quy tắc:

- Major: breaking change hoặc thay đổi ngữ nghĩa làm thay đổi kết quả.
- Minor: bổ sung tương thích như trường mới được công bố theo hợp đồng.
- Patch: sửa mô tả hoặc lỗi tài liệu không đổi hành vi dữ liệu.

Ví dụ `erp_orders` contract v1.2 thêm cột `sales_channel` nullable; v2.0 đổi grain hoặc xóa `order_status`. Không bắt buộc dùng đúng quy tắc này, nhưng cần có cách nhận biết phiên bản và hiệu lực.

## 4. Truy vết phụ thuộc và xác định consumer

Trước khi thay đổi nguồn, nhóm BI cần biết tài sản nào phụ thuộc trực tiếp hoặc gián tiếp vào dữ liệu đó.

### 4.1. Chuỗi phụ thuộc điển hình

```mermaid
flowchart TD
  A[ERP Orders] --> B[Raw erp_orders]
  B --> C[Warehouse fct_sales_order]
  C --> D[Sales Semantic Model]
  D --> E[Daily Sales Dashboard]
  D --> F[Regional Sales Report]
  D --> G[Cancellation Rate Alert]
  C --> H[Finance Reconciliation Model]
  H --> I[Monthly Finance Report]
```

Một thay đổi ở `erp_orders` có thể ảnh hưởng cả nhánh bán hàng và tài chính. Chỉ kiểm tra dashboard đầu tiên tìm thấy là chưa đủ.

### 4.2. Consumer registry

Duy trì danh mục consumer có thể gồm:

| Trường | Ví dụ |
|---|---|
| Source Asset | `erp_orders` |
| Consumer ID | `BI-SALES-MODEL-001` |
| Consumer Type | Semantic Model |
| Downstream Asset | Daily Sales Dashboard |
| Owner | Sales BI Owner |
| Criticality | High |
| Refresh Schedule | Daily |
| Contact | BI Operations |
| Change Notification | Email/issue/project channel theo quy trình |
| Last Verified | Ngày kiểm tra phụ thuộc gần nhất |

Consumer registry nên được cập nhật khi tạo hoặc ngừng một tài sản. Có thể kết hợp lineage tự động từ warehouse/catalog với danh sách consumer nghiệp vụ do owner xác nhận.

### 4.3. Phân biệt lineage kỹ thuật và phụ thuộc nghiệp vụ

- **Lineage kỹ thuật:** bảng nào được tạo từ bảng nào, model nào tham chiếu field nào.
- **Phụ thuộc nghiệp vụ:** báo cáo phục vụ cuộc họp nào, KPI ảnh hưởng quyết định nào, người nào cần được thông báo.

Lineage kỹ thuật có thể không nhận diện được một file Excel tải xuống rồi dùng lại trong quy trình ngoài hệ thống. Vì vậy, cần kết hợp metadata, phỏng vấn owner và consumer registry.

## 5. Đánh giá tác động trước khi thay đổi

Impact assessment giúp xác định phạm vi kiểm thử, thời gian chuyển đổi và mức độ cần phê duyệt.

### 5.1. Các câu hỏi đánh giá

1. Trường, bảng, khóa hoặc grain nào thay đổi?
2. Ý nghĩa nghiệp vụ hoặc danh mục giá trị có thay đổi không?
3. Những model, report, dashboard, alert và export nào phụ thuộc?
4. Thay đổi có ảnh hưởng lịch sử hoặc so sánh giữa kỳ không?
5. Có ảnh hưởng RLS, masking hoặc phân loại dữ liệu không?
6. Có ảnh hưởng freshness, SLA, lịch refresh hoặc chi phí query không?
7. Có consumer ngoài hệ thống được ghi nhận không?
8. Cần chạy song song hay có thể chuyển trực tiếp?
9. Điều kiện rollback là gì và dữ liệu có thể khôi phục ra sao?

### 5.2. Xếp mức độ tác động

| Mức | Dấu hiệu | Cách xử lý |
|---|---|---|
| Low | Metadata hoặc mô tả thay đổi, không ảnh hưởng schema/hành vi. | Cập nhật tài liệu và thông báo owner liên quan. |
| Medium | Thêm trường tương thích hoặc thay đổi không ảnh hưởng KPI trọng yếu. | Kiểm tra schema, consumer và staging. |
| High | Đổi tên/kiểu trường, thay đổi mapping hoặc lịch dữ liệu. | Impact assessment, migration plan, regression và sign-off. |
| Critical | Đổi grain, KPI, khóa, bảo mật hoặc logic ghi nhận tài chính. | Hội đồng/owner phê duyệt, chạy song song, đối soát và kế hoạch rollback. |

Mức độ không chỉ dựa vào số consumer. Một báo cáo tài chính có ít người dùng nhưng rủi ro quyết định cao vẫn có thể cần mức Critical.

### 5.3. Ví dụ tác động: đổi tên trường

Nguồn thay `customer_code` thành `customer_id`.

Các thành phần cần kiểm tra:

- Ingestion mapping và raw schema.
- Warehouse staging và dimension Customer.
- Khóa join trong fact.
- Semantic model và relationship.
- Report có drill-through theo khách hàng.
- Export/API hoặc báo cáo ngoài nền tảng.
- Quyền truy cập và masking nếu trường định danh có phân loại nhạy cảm.

Nếu chỉ đổi tên ở nguồn và sửa một query, các consumer khác vẫn có thể hỏng. Cần truy vết tới mọi consumer được biết và xác nhận chủ sở hữu.

## 6. Lập thông báo thay đổi và kế hoạch phối hợp

Thông báo phải đủ sớm để consumer có thể đánh giá, sửa và kiểm thử trước ngày hiệu lực.

### 6.1. Nội dung thông báo

- Mã yêu cầu/thay đổi.
- Producer và owner.
- Bảng, field, API hoặc semantics bị ảnh hưởng.
- Hiện trạng và trạng thái mới.
- Lý do thay đổi.
- Loại thay đổi và mức độ tác động.
- Ngày bắt đầu hỗ trợ phiên bản mới.
- Ngày ngừng phiên bản cũ nếu có.
- Consumer được xác định.
- Hành động cần thực hiện và deadline.
- Môi trường kiểm thử và dữ liệu mẫu.
- Liên hệ hỗ trợ và kế hoạch rollback.

### 6.2. Mẫu thông báo

```text
Change ID: SRC-ERP-2026-014
Source: ERP Orders
Change: customer_code -> customer_id
Type: Breaking schema change
Reason: Chuẩn hóa mã khách hàng trên các hệ thống
Effective date: 2026-12-28
Compatibility window: 2026-12-14 to 2026-12-27
Consumers: Sales Warehouse, Customer Dimension, Finance Reports
Required action: Chuyển mapping và kiểm thử join
Validation: Row count, unmatched customer, KPI reconciliation
Owner: ERP Data Owner
BI Contact: BI Operations
Rollback: Khôi phục mapping cũ nếu consumer trọng yếu không đạt
```

Đây là ví dụ giả định. Ngày hiệu lực, thời gian tương thích và danh sách consumer phải được các owner thống nhất.

### 6.3. Lập ma trận trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Source Owner/Producer | Mô tả thay đổi, cung cấp schema mới và ngày hiệu lực. |
| Data Engineering | Cập nhật ingestion, staging, warehouse và kiểm tra dữ liệu. |
| BI Model Owner | Cập nhật semantic model, measures và quan hệ. |
| Report Owner | Kiểm tra dashboard, filter, export và lịch phân phối. |
| Metric Owner | Xác nhận tác động tới định nghĩa và kết quả KPI. |
| Data Governance/Security | Xác nhận phân loại, quyền và chính sách lưu trữ nếu bị ảnh hưởng. |
| Release Owner | Điều phối thời điểm triển khai và quyết định rollback theo thẩm quyền. |

Một người có thể kiêm nhiều vai trò, nhưng trách nhiệm và quyền quyết định phải được ghi rõ.

## 7. Chọn chiến lược migration tương thích

Chiến lược migration phụ thuộc loại thay đổi, số consumer, thời gian cho phép và khả năng duy trì phiên bản cũ.

### 7.1. Expand–Migrate–Contract

Với breaking change có thể duy trì hai trường trong một khoảng thời gian, dùng ba giai đoạn:

1. **Expand:** thêm trường/cấu trúc mới mà chưa xóa trường cũ.
2. **Migrate:** chuyển consumer sang trường mới, chạy song song và đối soát.
3. **Contract:** sau khi tất cả consumer đã chuyển, ngừng trường cũ.

Ví dụ:

- Release A: nguồn phát cả `customer_code` và `customer_id`.
- Release B: warehouse hỗ trợ cả hai và kiểm tra mapping.
- Release C: semantic model và dashboard chuyển sang `customer_id`.
- Release D: xác nhận không còn consumer dùng `customer_code`, sau đó xóa trường cũ.

### 7.2. Adapter hoặc compatibility view

Nếu nguồn đổi tên trường nhưng consumer cần thời gian chuyển đổi, tạo view tương thích:

```sql
CREATE OR REPLACE VIEW staging.erp_orders_compat AS
SELECT
  order_id,
  customer_id AS customer_code,
  order_status,
  order_created_at
FROM raw.erp_orders;
```

View này giúp consumer cũ tiếp tục dùng tên trường cũ trong giai đoạn chuyển đổi. Không duy trì alias vĩnh viễn nếu nó gây nhầm lẫn; phải ghi ngày hết hạn và owner.

### 7.3. Versioned interface

Với thay đổi lớn không thể chạy song song trong cùng schema, có thể tạo interface version mới:

- `erp_orders_v1` tiếp tục phục vụ consumer cũ.
- `erp_orders_v2` phục vụ consumer mới.
- Các consumer được chuyển lần lượt theo kế hoạch.
- Khi không còn consumer v1, kết thúc hỗ trợ và lưu trữ theo chính sách.

Versioning interface làm tăng chi phí vận hành trong thời gian chuyển tiếp. Chỉ dùng khi lợi ích giảm rủi ro lớn hơn chi phí duy trì hai phiên bản.

### 7.4. Chuyển đổi trực tiếp

Chỉ nên chuyển đổi trực tiếp khi:

- Thay đổi nhỏ, đã xác định hết consumer.
- Có thời gian bảo trì phù hợp.
- Có thể khôi phục nhanh.
- Bộ test và đối soát đủ tin cậy.
- Các owner đồng ý với downtime hoặc ảnh hưởng tạm thời.

Không chọn cutover trực tiếp chỉ vì muốn tiết kiệm một bước migration.

## 8. Cập nhật mô hình, KPI và báo cáo phụ thuộc

Sau khi nguồn thay đổi, cập nhật theo thứ tự phụ thuộc để tránh dashboard sử dụng model chưa sẵn sàng.

### 8.1. Thứ tự cập nhật

1. Ingestion connector và raw schema.
2. Staging/mapping và chuẩn hóa dữ liệu.
3. Warehouse fact/dimension hoặc data mart.
4. Semantic model/Explore và measure.
5. Dashboard, report, filter và drill-through.
6. Subscription, scheduled delivery và threshold alert.
7. Tài liệu, catalog, data dictionary và consumer registry.

Nếu thay đổi chỉ tác động đến một nhánh, có thể cập nhật nhánh đó độc lập sau khi kiểm tra phụ thuộc. Không refresh dashboard trước khi model và nguồn đã đạt điều kiện.

### 8.2. Kiểm tra mapping

Khi chuyển từ `customer_code` sang `customer_id`, cần kiểm tra:

- Tỷ lệ mapping thành công.
- Mã khách hàng không tìm thấy.
- Một mã cũ ánh xạ tới nhiều mã mới.
- Nhiều mã cũ gộp thành một mã mới.
- Thời điểm hiệu lực của mapping.
- Các đơn lịch sử có cần giữ mã tại thời điểm giao dịch hay dùng mã hiện hành.

Không giả định mapping là quan hệ một-một. Việc hợp nhất hoặc tách khách hàng có thể ảnh hưởng báo cáo lịch sử.

### 8.3. Kiểm tra KPI phụ thuộc

Ví dụ thay đổi trường trạng thái:

- Trước: `order_status = 'CONFIRMED'`.
- Sau: nguồn phát `status_code = 20`.

Warehouse cần mapping trạng thái có version, chẳng hạn `20 -> Confirmed`, và giữ lịch sử khi định nghĩa thay đổi. Sau đó chạy regression cho Orders, Cancellation Rate và Net Sales theo từng trạng thái.

Nếu status code mới chưa có mapping, không tự động coi là Confirmed hoặc Posted. Đưa vào Unknown/Unmapped và chặn hoặc cảnh báo theo mức độ trọng yếu.

## 9. Backfill dữ liệu lịch sử và đối soát

Thay đổi nguồn đôi khi cần nạp lại dữ liệu cũ để thống nhất schema hoặc semantics. Backfill phải được lên kế hoạch riêng, vì nó có thể làm thay đổi số liệu đã công bố.

### 9.1. Khi nào cần backfill?

- Trường mới cần được điền cho dữ liệu lịch sử.
- Mapping dimension thay đổi.
- Lỗi ingestion trước đây làm thiếu bản ghi.
- Quy tắc tính toán hoặc timezone được sửa.
- Grain hoặc logic snapshot thay đổi.
- Nguồn phát lại các bản ghi đã điều chỉnh.

### 9.2. Kế hoạch backfill

Trước khi chạy:

1. Xác định phạm vi ngày/batch cần nạp lại.
2. Ước tính dung lượng, thời gian và chi phí.
3. Xác định cách chống nạp trùng và idempotency.
4. Chọn môi trường thử và cửa sổ chạy.
5. Xác định bảng downstream cần rebuild.
6. Chốt kết quả mong đợi và tolerance.
7. Xác định có cần khóa báo cáo hoặc phát hành bản sơ bộ.
8. Chuẩn bị snapshot/backup và phương án phục hồi.

### 9.3. Kiểm tra sau backfill

| Kiểm tra | Mục đích |
|---|---|
| Row count | Phát hiện thiếu hoặc nhân đôi bản ghi. |
| Distinct business keys | Xác nhận khóa và grain. |
| Null/unmapped rate | Phát hiện trường chưa được ánh xạ. |
| Sum/control totals | Đối soát tổng tiền và số lượng. |
| Period comparison | Xác định kỳ nào thay đổi. |
| Consumer regression | Xác nhận dashboard và KPI không sai ngoài dự kiến. |
| Freshness/watermark | Xác nhận dữ liệu đã hoàn tất tới cutoff. |

### 9.4. Ví dụ đối soát

Giả sử trước migration, bảng cũ có 10.000 đơn và Net Sales là 1.250.000 triệu VND. Sau migration, bảng mới có 10.000 đơn và Net Sales là 1.250.000 triệu VND.

Hai tổng bằng nhau là tín hiệu tốt nhưng chưa đủ. Cần so sánh theo:

- Ngày nghiệp vụ.
- Khu vực.
- Trạng thái đơn.
- Loại tiền tệ.
- Customer mapping.
- Các trường hợp hủy, hoàn trả và điều chỉnh.

Hai lỗi ở hai nhóm có thể bù trừ nhau làm tổng toàn công ty vẫn khớp. Vì vậy, đối soát theo nhóm và bản ghi mẫu là bắt buộc với thay đổi có ảnh hưởng KPI.

## 10. Kiểm thử thay đổi trước khi cutover

Một bộ kiểm thử cần bao gồm cả kỹ thuật và nghiệp vụ.

### 10.1. Test schema và contract

- Tên trường và kiểu dữ liệu đúng phiên bản hợp đồng.
- Trường bắt buộc không null.
- Khóa và grain không thay đổi ngoài kế hoạch.
- Danh mục giá trị có mapping đầy đủ.
- Watermark và lịch phát dữ liệu đạt.

### 10.2. Test dữ liệu và KPI

- Row count và distinct key.
- Tỷ lệ mapping thành công.
- Tổng tiền/số lượng theo ngày và nhóm.
- KPI trọng yếu khớp bộ dữ liệu đối chứng trong tolerance.
- Dữ liệu lịch sử và dữ liệu mới dùng cùng định nghĩa hoặc có version rõ.

### 10.3. Test consumer

- Model build và query thành công.
- Dashboard mở và filter đúng.
- Drill-down/drill-through hoạt động.
- Export và subscription không dùng schema cũ.
- Alert vẫn đánh giá đúng KPI.
- Người dùng có quyền chỉ xem đúng phạm vi.

### 10.4. Test trường hợp biên

- Bản ghi có mã khách hàng cũ không ánh xạ.
- Trạng thái mới chưa có mapping.
- Timestamp ở sát nửa đêm hoặc chuyển ngày.
- Bản ghi sửa đổi đến muộn.
- Một khách hàng cũ được gộp vào khách hàng mới.
- Batch bị phát lại nhiều lần.
- Nguồn phát watermark nhưng thiếu một phân vùng.

Không chỉ kiểm thử dữ liệu thuận lợi. Trường hợp biên thường là nơi thay đổi nguồn làm sai kỳ hoặc nhân đôi dữ liệu.

## 11. Cutover, rollback và xử lý sự cố

Cutover là thời điểm chuyển consumer sang phiên bản nguồn hoặc model mới. Cần xác định điều kiện bắt đầu và tiêu chí dừng trước khi thực hiện.

### 11.1. Điều kiện cutover

- Consumer trọng yếu đã chuyển sang phiên bản mới hoặc có kế hoạch chuyển được duyệt.
- Schema contract mới đạt.
- Mapping và KPI regression PASS.
- Security test PASS.
- Backfill hoàn tất nếu có.
- Data Owner, BI Owner và Metric Owner đã xác nhận phần liên quan.
- Có artifact/backup hoặc cách khôi phục.
- Lịch refresh và phân phối đã được cập nhật.

### 11.2. Tiêu chí rollback

Rollback hoặc tạm dừng chuyển đổi khi:

- KPI trọng yếu lệch ngoài tolerance.
- Bản ghi bị thiếu/trùng vượt ngưỡng.
- RLS hoặc bảo mật trường bị sai.
- Consumer trọng yếu không thể truy vấn.
- Freshness vượt SLA và không có phương án sơ bộ được duyệt.
- Schema mới không tương thích với một phụ thuộc quan trọng chưa được phát hiện.

### 11.3. Quy trình rollback

1. Dừng các job hoặc lịch gửi đang phát hành kết quả sai.
2. Chuyển consumer về view/interface/model ổn định nếu còn hỗ trợ.
3. Khôi phục mapping hoặc artifact trước đó.
4. Xác minh dữ liệu và quyền sau khôi phục.
5. Gắn nhãn báo cáo bị ảnh hưởng và thông báo người dùng.
6. Giữ log, batch ID, thời điểm và phạm vi dữ liệu.
7. Phân tích nguyên nhân và bổ sung test trước lần thử lại.

Rollback code không tự động hoàn tác dữ liệu đã ghi. Nếu migration đã ghi đè hoặc xóa dữ liệu, cần kế hoạch khôi phục dữ liệu riêng và đã được kiểm thử.

## 12. Theo dõi sau thay đổi và đóng yêu cầu

Sau cutover, theo dõi một khoảng thời gian phù hợp với tần suất dữ liệu và mức độ rủi ro.

### 12.1. Chỉ số theo dõi

- Tỷ lệ batch thành công.
- Freshness và watermark.
- Row count và distinct key.
- Tỷ lệ mapping không thành công.
- Chênh lệch KPI trước/sau.
- Query duration và refresh duration.
- Số consumer còn gọi interface cũ.
- Số lỗi dashboard, alert hoặc subscription.
- Phản hồi của người dùng và số sự cố phát sinh.

### 12.2. Điều kiện đóng thay đổi

Một thay đổi chỉ được đóng khi:

- Consumer trong phạm vi đã được kiểm tra.
- Các KPI và tổng đối soát đạt.
- Không còn consumer trọng yếu dùng interface cũ hoặc đã có ngoại lệ được duyệt.
- Tài liệu và contract đã cập nhật.
- Consumer registry và lineage phản ánh trạng thái mới.
- Lịch refresh, alert và subscription đã được kiểm tra.
- Lỗi phát sinh đã đóng hoặc có owner/thời hạn rõ.
- Có biên bản triển khai, kết quả test và quyết định cutover.

### 12.3. Kết thúc thời gian tương thích

Khi hết compatibility window:

1. Kiểm tra log sử dụng và consumer registry.
2. Liên hệ owner của consumer còn dùng phiên bản cũ.
3. Xác nhận không còn phụ thuộc bắt buộc.
4. Ngừng trường/interface cũ theo lịch đã thông báo.
5. Chạy regression sau khi loại bỏ.
6. Cập nhật trạng thái contract và lưu lịch sử.

Không xóa phiên bản cũ chỉ vì thời hạn đã đến nếu vẫn còn consumer trọng yếu. Khi cần gia hạn, ghi lý do, người duyệt và ngày kết thúc mới.

## 13. Bài tập thực hành

Hệ thống ERP thông báo thay đổi bảng đơn hàng. Dữ kiện giả định:

- Trường `customer_code` sẽ được thay bằng `customer_id`.
- Trường `order_status` sẽ được thay bằng `status_code`.
- Mã `20` đại diện trạng thái Confirmed.
- Ngày hiệu lực dự kiến là 28/12/2026.
- Nguồn có thể phát đồng thời trường cũ và mới từ 14/12 đến 27/12/2026.
- Warehouse có fact đơn hàng; semantic model có Net Sales và Orders; dashboard Daily Sales và Regional Sales dùng model này.

Tự giải trước khi xem đáp án:

1. Phân loại từng thay đổi là additive, breaking hay semantic.
2. Xác định các consumer cần kiểm tra.
3. Đề xuất các bước Expand–Migrate–Contract.
4. Nêu test mapping customer cũ sang customer mới.
5. Nêu cách kiểm tra status code 20 và các mã chưa biết.
6. Đề xuất kiểm tra KPI Net Sales và Orders trước cutover.
7. Nêu dữ liệu cần backfill và các kiểm tra sau backfill.
8. Xác định điều kiện rollback.
9. Nêu nội dung cần có trong thông báo thay đổi.
10. Xác định bằng chứng cần lưu để đóng change request.

### Đáp án tự đối chiếu

1. Thay trường `customer_code` bằng `customer_id` là breaking schema change; thay `order_status` bằng `status_code` là breaking schema và cần semantic mapping; ý nghĩa mã trạng thái là phần semantic cần xác nhận.
2. Raw ingestion, staging, fact đơn hàng, Customer Dimension, Sales Semantic Model, Daily Sales, Regional Sales, alert, subscription, export/API và báo cáo tài chính có dùng bảng đơn hàng.
3. Expand: nguồn phát cả hai trường; Migrate: warehouse/model/dashboard chuyển sang trường mới và chạy song song; Contract: chỉ xóa trường cũ sau khi consumer đã chuyển và được xác nhận.
4. Kiểm tra tỷ lệ mapping, mã không tìm thấy, một-một/nhiều-một, thời điểm hiệu lực và các đơn lịch sử.
5. Xác nhận mapping 20 thành Confirmed; kiểm tra accepted values; mã lạ đưa vào Unmapped/Unknown và không tự gán trạng thái.
6. Đối chiếu tổng và theo ngày/khu vực/trạng thái, kiểm tra đơn hủy, hoàn trả, đơn trùng và số đơn duy nhất.
7. Backfill mã khách hàng và mapping trạng thái cho lịch sử theo phạm vi đã duyệt; kiểm tra row count, key, null, mapping, control totals và consumer regression.
8. Rollback khi KPI lệch ngoài tolerance, thiếu/trùng dữ liệu, bảo mật sai hoặc consumer trọng yếu không hoạt động.
9. Change ID, producer, schema/semantics thay đổi, lý do, loại/mức tác động, ngày hiệu lực, compatibility window, consumer, hành động, test, owner và rollback.
10. Contract version, thông báo, impact assessment, test log, kết quả đối soát, UAT/sign-off, artifact version, thời điểm cutover, consumer registry và quyết định đóng.

## 14. Checklist quản lý thay đổi nguồn và báo cáo phụ thuộc

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Change request** | Có mã, lý do, owner, phạm vi và ngày hiệu lực. |
| **Data contract** | Schema, grain, semantics, quality, freshness và change policy được ghi rõ. |
| **Classification** | Xác định additive, breaking, type, grain, timing hoặc semantic change. |
| **Lineage** | Truy vết từ nguồn tới warehouse, semantic model và báo cáo. |
| **Consumer registry** | Có owner, mức độ trọng yếu và liên hệ của consumer. |
| **Impact assessment** | Đánh giá schema, KPI, bảo mật, lịch refresh, export và consumer ngoài hệ thống. |
| **Communication** | Thông báo đủ sớm, có compatibility window và hành động cụ thể. |
| **Migration plan** | Chọn expand–migrate–contract, adapter, versioned interface hoặc cutover trực tiếp có lý do. |
| **Backfill** | Có phạm vi, chống trùng, snapshot, thời lượng và đối soát. |
| **Testing** | Contract, mapping, KPI, security, consumer và trường hợp biên PASS. |
| **Cutover** | Có owner phê duyệt, thời điểm và điều kiện bắt đầu/dừng. |
| **Rollback** | Có interface/artifact ổn định và kế hoạch phục hồi dữ liệu nếu cần. |
| **Monitoring** | Theo dõi freshness, mapping, row count, KPI, query và consumer cũ. |
| **Closure** | Tài liệu, lineage, registry, lịch refresh và bằng chứng được cập nhật. |

**Ghi nhớ:** Thay đổi ở nguồn có thể làm hỏng cấu trúc hoặc thay đổi ý nghĩa KPI mà không tạo lỗi truy vấn. Hãy quản lý bằng data contract, phân loại thay đổi, lineage và danh sách consumer. Thông báo trước, chạy song song khi cần, kiểm tra dữ liệu lịch sử và KPI theo nhiều chiều, chỉ cutover khi các điều kiện đã đạt. Giữ phương án rollback và chỉ đóng thay đổi khi consumer, tài liệu và bằng chứng đều được cập nhật.
