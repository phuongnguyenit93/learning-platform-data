# Chứng nhận tập dữ liệu và quản lý thay đổi có tương thích

## 1. Vì sao lớp ngữ nghĩa cần cơ chế chứng nhận?

Trong Business Intelligence (BI), một công ty có thể tạo nhiều bảng hoặc dashboard cùng tên “Doanh thu”, nhưng kết quả khác nhau do mỗi nhóm chọn trạng thái đơn, ngày ghi nhận, thuế, chiết khấu hoặc thời điểm cập nhật khác nhau. Việc chỉ đưa một bảng vào kho dữ liệu không tự biến nó thành **nguồn số liệu đáng tin cậy để ra quyết định**.

**Lớp ngữ nghĩa (semantic layer)** là nơi ánh xạ dữ liệu kỹ thuật thành các khái niệm nghiệp vụ có định nghĩa thống nhất: tập dữ liệu, số đo (*measure*), chỉ số (*metric/KPI*), chiều phân tích (*dimension*), quan hệ, phân cấp thời gian, bộ lọc và quyền sử dụng. Nó tạo một ngôn ngữ chung để Excel, Power BI, Tableau hoặc Looker có thể sử dụng các phép tính tương đương, thay vì mỗi báo cáo tự viết công thức.

**Chứng nhận tập dữ liệu (dataset certification)** là quy trình có bằng chứng để xác nhận **một tập dữ liệu hoặc mô hình ngữ nghĩa, trong một phạm vi và phiên bản xác định**, đáp ứng tiêu chí sử dụng đã được chủ sở hữu nghiệp vụ và dữ liệu phê duyệt. Chứng nhận không có nghĩa dữ liệu “đúng trong mọi hoàn cảnh”: nó gắn với **định nghĩa, nguồn, mức chi tiết, phạm vi, thời gian, chất lượng, quyền truy cập và các trường hợp sử dụng** được nêu rõ.

Song song, lớp ngữ nghĩa phải có cơ chế **quản lý thay đổi tương thích (compatibility management)**. Nếu một người đổi cách tính `net_revenue` từ “chưa VAT” sang “gồm VAT”, mọi dashboard đang dùng tên cũ có thể đổi kết quả mà không ai biết. Một lần sửa tên trường, đổi kiểu dữ liệu hay thêm quan hệ nối nhiều–nhiều cũng có thể làm hỏng báo cáo, dù bảng dữ liệu vẫn chạy được.

Sau bài học thuộc chương **Lớp ngữ nghĩa**, người học có thể:

- Phân biệt bản nháp, bản đã xác minh, bản được chứng nhận và bản không còn được khuyến nghị.
- Xây bộ tiêu chí chứng nhận có thể kiểm thử: định nghĩa KPI, grain, lineage, chất lượng, độ mới, bảo mật và người chịu trách nhiệm.
- Thiết kế **hợp đồng ngữ nghĩa (semantic contract)** để các nhóm báo cáo sử dụng nhất quán.
- Phân loại thay đổi **tương thích ngược**, **có điều kiện** và **phá vỡ tương thích**; không chỉ dựa vào việc SQL còn chạy.
- Lập kế hoạch phiên bản hóa, thông báo, thử nghiệm hồi quy, di chuyển người dùng và ngừng phiên bản cũ.
- Dùng ví dụ dữ liệu bán lẻ để kiểm thử KPI, quyền truy cập và tác động khi đổi định nghĩa.

## 2. Tập dữ liệu được chứng nhận là gì?

Một **dataset** có thể là bảng fact/dimension, data mart, mô hình semantic trong công cụ BI hoặc một giao diện dữ liệu được xuất bản cho người dùng. **Certification** cần xác nhận chính xác **đối tượng được chứng nhận**: bảng nào, mô hình nào, phiên bản nào và có bao gồm những measure, dimension, quan hệ nào. Chứng nhận một bảng `fact_sales_line` **không tự động chứng nhận** mọi measure tự viết trong từng workbook Excel.

Có thể quản lý vòng đời với các trạng thái sau (tên trạng thái mang tính quy ước nội bộ, không phải chuẩn chung bắt buộc của mọi công cụ):

| Trạng thái | Ý nghĩa | Cách người dùng nên sử dụng |
| --- | --- | --- |
| **DRAFT** | Đang phát triển, định nghĩa hoặc nguồn chưa ổn định | Chỉ dùng thử, không làm cơ sở ra quyết định đã chốt |
| **VALIDATED** | Đã qua một phần hoặc toàn bộ kiểm thử kỹ thuật, chờ phê duyệt nghiệp vụ/quyền | Dùng thử trong nhóm được phép, ghi rõ giới hạn |
| **CERTIFIED** | Có chủ sở hữu, hợp đồng và bằng chứng nghiệm thu đủ điều kiện công bố | Ưu tiên cho các báo cáo thuộc phạm vi chứng nhận |
| **DEPRECATED** | Còn hoạt động nhưng có phiên bản thay thế hoặc sắp ngừng hỗ trợ | Chỉ duy trì báo cáo cũ trong giai đoạn chuyển đổi |
| **RETIRED** | Không còn được hỗ trợ/truy cập phục vụ báo cáo thông thường | Ngừng sử dụng; tài liệu lịch sử được lưu theo chính sách |
| **SUSPENDED** | Tạm ngừng tin cậy do lỗi chất lượng, quyền hoặc thay đổi nguồn | Không công bố dữ liệu mới như đã được chứng nhận cho tới khi tái nghiệm thu |

**Trạng thái phải có hiệu lực và lịch sử.** Một tập dữ liệu được chứng nhận ngày 01/11 không đồng nghĩa nó vẫn đạt tiêu chí ngày 15/12 nếu pipeline đã lỗi, nguồn đổi schema hoặc quyền truy cập bị cấu hình sai. Không nên để biểu tượng “Certified” tồn tại mãi khi các điều kiện đã bị vi phạm.

### 2.1. Ai được quyền chứng nhận?

Các vai trò nên rõ ràng, tránh một người vừa tự tạo, tự kiểm thử vừa tự phê duyệt chỉ số quan trọng mà không có kiểm soát:

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Business owner/KPI owner** | Phê duyệt ý nghĩa nghiệp vụ, công thức, phạm vi, các ngoại lệ và cách đọc KPI |
| **Data owner/steward** | Xác nhận nguồn có thẩm quyền, phân loại dữ liệu, từ điển trường, quy tắc chất lượng và vòng đời |
| **Data engineer/BI engineer** | Thiết kế mô hình, kiểm thử grain/joins, pipeline, quyền truy cập, cập nhật và lineage |
| **Người quản trị BI/semantic** | Kiểm soát tên công bố, phiên bản, quyền xuất bản, danh mục và trạng thái chứng nhận |
| **Người dùng kiểm thử (UAT)** | Đối chiếu trường hợp thực tế, xác minh số và khả năng khai thác |

Ở nhóm nhỏ, một người có thể kiêm nhiệm nhiều công việc, nhưng **ai phê duyệt điều gì** vẫn phải được ghi nhận. Phê duyệt nghiệp vụ không thay thế kiểm tra kỹ thuật; kiểm tra kỹ thuật thành công không thay thế việc chủ KPI xác nhận công thức.

## 3. Các trụ cột của một tập dữ liệu có thể được chứng nhận

Chứng nhận nên dựa trên **bằng chứng**, không chỉ cảm giác dữ liệu “có vẻ đúng”.

| Trụ cột | Câu hỏi kiểm tra | Bằng chứng/tiêu chí ví dụ |
| --- | --- | --- |
| **Mục đích và phạm vi** | Dành cho quyết định nào? Kỳ, kênh, công ty nào thuộc phạm vi? | Mô tả use case, điều kiện bao gồm/loại trừ, giới hạn sử dụng |
| **Ngữ nghĩa KPI** | “Doanh thu thuần” là gì? Thuế, hoàn tiền, trạng thái và thời gian nào? | Từ điển KPI có công thức, đơn vị, người phê duyệt và ví dụ tính tay |
| **Grain, khóa, quan hệ** | Một dòng đại diện cho gì? Join có làm nhân fact? | Kiểm thử khóa duy nhất, khóa ngoại, cardinality và các chiều được phép |
| **Nguồn và lineage** | Chỉ số được tính từ hệ thống/bảng/trường nào? | Mapping nguồn → staging → mart → measure, run ID và phiên bản |
| **Chất lượng và đối soát** | Dữ liệu thiếu/trùng/méo hoặc khác nguồn bao nhiêu? | Kết quả kiểm thử tự động, số kiểm soát và ngoại lệ đã phê duyệt |
| **Độ mới và vận hành** | Lúc nào cập nhật, trễ bao lâu là lỗi, ai xử lý? | SLA/SLO, `data_as_of`, `last_successful_refresh`, cảnh báo |
| **Bảo mật và tuân thủ** | Ai được xem cửa hàng, khách hàng hoặc dữ liệu cá nhân? | Quy tắc RLS/CLS, kiểm thử quyền, chính sách xuất dữ liệu |
| **Khả năng sử dụng và hiệu năng** | Người dùng có hiểu trường? Dashboard phản hồi ổn định? | Tên nghiệp vụ, mô tả, phân cấp, thời gian truy vấn và kịch bản UAT |
| **Quản lý thay đổi** | Sửa mô hình có làm báo cáo cũ sai/hỏng không? | Hợp đồng công bố, version, test hồi quy, owner và kế hoạch di chuyển |

Một dataset có thể **đạt** các kiểm tra cần thiết dù vẫn có giá trị `NULL`: điều quan trọng là những giá trị đó có **ý nghĩa và chính sách** rõ, không bị che giấu. Ngược lại, một bảng hoàn toàn không có `NULL` vẫn có thể sai nếu các dòng được nhân đôi sau phép nối nhiều–nhiều.

### 3.1. Điều kiện chứng nhận phải đo được

Ví dụ tiêu chí phê duyệt cho mart doanh thu theo dòng bán:

1. `order_item_id` duy nhất trong tenant; không có khóa bắt buộc rỗng trong các dòng được công bố.
2. Mọi giao dịch trong phạm vi có `order_status` thuộc từ điển đã phê duyệt; bản ghi lỗi được cách ly và báo cáo.
3. Tổng doanh thu ngày/tháng đối soát với nguồn quản trị theo **cùng định nghĩa**, khác biệt nằm trong ngưỡng được duyệt và giải thích được.
4. Mỗi giao dịch nối đúng **một** phiên bản cửa hàng tại ngày bán; không có nhân bản ghi khi mở chiều vùng/sản phẩm.
5. Nguồn đã hoàn tất dữ liệu tới ít nhất hết ngày hôm qua trước mốc công bố đã thống nhất; dữ liệu chưa đủ được đánh dấu rõ.
6. Quản lý vùng chỉ xem đúng cửa hàng được phân quyền, kể cả khi xuất dữ liệu chi tiết; người dùng khác không thấy trường cá nhân bị hạn chế.
7. Công thức và bộ lọc có ví dụ tính tay, test trong SQL và so sánh kết quả trên công cụ BI mục tiêu.

**Ngưỡng đạt không nên bịa theo cảm tính** (ví dụ “99% luôn đạt”). Với chỉ số tài chính trọng yếu, tổ chức có thể yêu cầu đối soát tuyệt đối cho một số trường; chỉ số vận hành có thể cho phép độ trễ công bố cụ thể. Chủ sở hữu nghiệp vụ và nhóm dữ liệu phải phê duyệt ngưỡng theo rủi ro thực tế.

## 4. Hợp đồng ngữ nghĩa: mô tả những gì người dùng được phép dựa vào

**Semantic contract** là cam kết ở giao diện công bố dữ liệu: tên định danh, định nghĩa, kiểu/đơn vị, grain, bộ lọc, các chiều tương thích, quy tắc tổng hợp, quyền truy cập, mức độ ổn định và chính sách thay đổi. Nó có thể được lưu trong catalog, mã cấu hình semantic, tài liệu phiên bản hoặc mô hình BI được quản lý.

| Nhóm trường | Ví dụ công bố | Điều cần ghi |
| --- | --- | --- |
| Định danh dataset | `sales_semantic_v1` | Tên ổn định, phiên bản, phạm vi, chủ sở hữu |
| Grain nền | `tenant_id + order_item_id` | Mỗi dòng là một mặt hàng trong đơn, không phải một đơn |
| Khóa nghiệp vụ | `order_item_id`, `order_id` | Cách tính số đơn distinct và cách nối chiều |
| Metric | `net_revenue_vnd` | Công thức doanh thu thuần chưa VAT; trạng thái hợp lệ, hoàn/giảm trừ |
| Metric | `completed_orders` | `COUNT(DISTINCT order_id)` tại phạm vi hiện tại |
| Dimension | `sale_date`, `store_id`, `sales_region`, `channel`, `product_group` | Quan hệ, lịch sử hiệu lực, bộ lọc và phân cấp |
| Ngữ nghĩa thời gian | `sale_date` theo `Asia/Ho_Chi_Minh` | Ngày bán, biên kỳ, cách xử lý cập nhật hồi tố |
| Quy tắc cộng | Doanh thu cộng theo dòng; số đơn phải distinct | Không cộng số đơn từ từng nhóm hàng lên toàn bộ đơn |
| Độ mới | Ngày đã chốt + `data_as_of` | Cảnh báo kỳ chưa đủ, lịch cập nhật |
| Quyền xem | Vai trò vùng xem cửa hàng thuộc vùng | RLS thực thi từ lớp phù hợp, không chỉ ẩn bộ lọc |
| Thay đổi | Bổ sung dimension tùy chọn trong v1; đổi nghĩa KPI phải tạo v2 | Chính sách tương thích, thông báo và ngày hết hỗ trợ |

### 4.1. Ví dụ cấu hình hợp đồng bằng YAML (minh họa)

Đây là **mẫu khái niệm để đọc và kiểm thử**, không phải cú pháp bắt buộc chạy được của Power BI, Tableau, Looker hay một framework cụ thể.

```yaml
dataset:
  name: sales_semantic
  major_version: 1
  status: CERTIFIED
  owner: sales_analytics_owner
  grain: [tenant_id, order_item_id]
  business_time:
    column: sale_date
    timezone: Asia/Ho_Chi_Minh
  source: mart_sales_line
  dimensions:
    - name: store_id
      type: string
    - name: channel
      type: string
    - name: sales_region_at_sale
      type: string
  metrics:
    - name: net_revenue_vnd
      unit: VND
      aggregation: sum
      definition: "Tiền bán chưa VAT trừ hoàn/giảm trừ đã phân bổ"
      eligibility: "order_status = COMPLETED"
    - name: completed_orders
      unit: order
      aggregation: count_distinct
      key: order_id
      eligibility: "order_status = COMPLETED"
  governance:
    scope: "Đơn bán hoàn tất trong phạm vi đơn vị được phê duyệt"
    freshness: "Ngày trước đã đối soát xong trước mốc công bố"
    permission: "RLS theo cửa hàng được phân quyền"
    owner_approval: "Đã phê duyệt theo quy trình nội bộ"
```

Trong triển khai thật, cần liên kết thông tin này với **version của code và bảng nguồn**, bộ test và quyền truy cập thực thi. Dòng `status: CERTIFIED` trong tệp cấu hình **không tự chứng minh** rằng mọi điều kiện chứng nhận đã đạt: trạng thái chỉ có giá trị khi gắn với bằng chứng, người phê duyệt, thời điểm và quy trình thu hồi.

### 4.2. Dimension có thể dùng cùng metric không?

Không phải chiều nào xuất hiện trong catalog cũng được phép dùng với mọi KPI. Ví dụ:

- Doanh thu dòng bán theo **nhóm sản phẩm** là hợp lệ nếu mỗi dòng thuộc đúng một nhóm theo quy tắc đã duyệt.
- **Số đơn duy nhất** theo nhóm sản phẩm có thể hợp lệ **trong từng nhóm**, nhưng cộng số đơn các nhóm sẽ đếm trùng đơn chứa nhiều nhóm.
- Chỉ tiêu tháng theo **cửa hàng–tháng** không tự chia được theo SKU hoặc kênh nếu chưa có dữ liệu/phương án phân bổ được phê duyệt.
- Một đơn có nhiều chiến dịch marketing được gán vào có thể tạo quan hệ nhiều–nhiều; phân tích doanh thu theo chiến dịch cần luật attribution hoặc bridge có trọng số, không trực tiếp `SUM` qua từng campaign.

Lớp semantic cần xác định **những tổ hợp metric × dimension hợp lệ**, cách drill-down và cả giới hạn không hỗ trợ. Chứng nhận một KPI ở grain tháng–cửa hàng **không có nghĩa** nó đáng tin ở grain ngày–SKU.

## 5. Ví dụ bán lẻ: từ bảng sạch tới metric được chứng nhận

Ví dụ sau là **dữ liệu giả định phục vụ học tập**. Công ty có hai cửa hàng S01, S02 và doanh thu tháng **11/2026** được đối soát đủ. Bảng `mart_sales_line` có **một dòng cho một `order_item_id`**, đã phân bổ hoàn tiền tới dòng bán; các số tiền đều là VND **chưa VAT**. Kênh được gắn ở đơn, mỗi đơn chỉ thuộc một kênh trong ví dụ.

| `order_id` | `order_item_id` | Cửa hàng | Kênh | Nhóm hàng | Trạng thái | Tiền bán | Hoàn đã phân bổ |
| --- | --- | --- | --- | --- | --- | ---: | ---: |
| O100 | L01 | S01 | WEB | Phụ kiện | COMPLETED | 1.100.000 | 100.000 |
| O100 | L02 | S01 | WEB | Điện tử | COMPLETED | 500.000 | 0 |
| O101 | L03 | S02 | STORE | Phụ kiện | COMPLETED | 700.000 | 0 |
| O102 | L04 | S01 | WEB | Điện tử | CANCELLED | 400.000 | 0 |

Định nghĩa metric đã được chủ sở hữu nghiệp vụ phê duyệt:

- **Doanh thu thuần**: chỉ các dòng thuộc đơn `COMPLETED`, tính `SUM(sale_amount_excl_vat - allocated_refund_excl_vat)`; không gồm VAT và phí vận chuyển; hoàn được gán vào kỳ bán gốc theo chính sách.
- **Số đơn hoàn tất**: `COUNT(DISTINCT order_id)` trên các dòng thuộc đơn `COMPLETED`, không đếm số dòng bán thành số đơn.
- **Chiều hợp lệ**: tháng, cửa hàng, kênh, nhóm hàng ở grain dòng. Trường hợp nhóm hàng với số đơn phải áp dụng distinct **tại mỗi nhóm truy vấn**, không cộng distinct giữa các nhóm.

| Phạm vi | Doanh thu thuần | Số đơn hoàn tất |
| --- | ---: | ---: |
| S01 / WEB | 1.500.000 | 1 |
| S02 / STORE | 700.000 | 1 |
| **Toàn hệ thống** | **2.200.000** | **2** |

Tiền doanh thu hợp lệ: `(1.100.000 − 100.000) + 500.000 + 700.000 = 2.200.000 VND`. Dòng L04 thuộc đơn hủy bị loại. Số đơn là **2** (O100 và O101), không phải **3** dòng hoàn tất.

### 5.1. SQL làm phép tính tham chiếu

Cú pháp dưới đây là **SQL minh họa theo cú pháp phổ biến**, trên bảng đã xác nhận `order_item_id` duy nhất, mã đơn không trùng giữa tenant hoặc đã áp bộ lọc đúng tenant.

```sql
SELECT
    store_id,
    channel,
    SUM(sale_amount_excl_vat
        - COALESCE(allocated_refund_excl_vat, 0)) AS net_revenue_vnd,
    COUNT(DISTINCT order_id) AS completed_orders
FROM mart_sales_line
WHERE order_status = 'COMPLETED'
  AND sale_date >= DATE '2026-11-01'
  AND sale_date <  DATE '2026-12-01'
GROUP BY store_id, channel
ORDER BY store_id, channel;
```

Nếu `allocated_refund_excl_vat` bị thiếu do **lỗi nguồn** thay vì quy ước “không có hoàn = 0”, `COALESCE` có thể che lỗi. Vì vậy, chứng nhận cần kiểm tra **tình trạng dữ liệu hoàn đầy đủ** và định nghĩa của `NULL` trước khi dùng công thức. Tương tự, việc bổ sung một bảng đơn–chiến dịch nhiều–nhiều vào truy vấn mà không kiểm soát grain có thể nhân doanh thu dù công thức `SUM` không đổi.

### 5.2. Đối soát khác nhau giữa KPI cấp dòng và cấp đơn

| Kiểm tra | Giá trị mong đợi |
| --- | --- |
| Số dòng nguồn | 4 |
| Số khóa `order_item_id` duy nhất | 4 |
| Số dòng thuộc đơn hoàn tất | 3 |
| Số đơn hoàn tất duy nhất | 2 |
| Tổng tiền bán chưa VAT trên dòng hoàn tất | 2.300.000 VND |
| Tổng hoàn phân bổ trên dòng hoàn tất | 100.000 VND |
| Tổng doanh thu thuần | **2.200.000 VND** |

Nếu dự án có KPI **tỷ lệ hoàn thành mục tiêu** từ bảng target ở grain **một cửa hàng–một tháng**, mục tiêu giả định của S01 là **2.000.000 VND**, S02 là **1.000.000 VND**. Tỷ lệ hoàn thành lần lượt là `1.500.000/2.000.000 = 75%` và `700.000/1.000.000 = 70%`. Tỷ lệ toàn hệ thống phải là `2.200.000/3.000.000 ≈ 73,33%`, **không lấy trung bình giản đơn** 75% và 70%. Không được nhân target tháng vào mỗi dòng bán khi join.

### 5.3. Metadata của bản chứng nhận mẫu

Một hồ sơ chứng nhận cho `sales_semantic_v1` có thể chứa:

| Trường | Giá trị ví dụ |
| --- | --- |
| `dataset_id` | `sales_semantic` |
| `version` | `1.0.0` |
| `certification_status` | `CERTIFIED` sau UAT và kiểm tra đạt |
| `business_owner` | Người phụ trách số liệu bán hàng |
| `technical_owner` | Nhóm BI/data engineering |
| `metric_contract` | Doanh thu thuần và số đơn hoàn tất như mục trên |
| `grain` | Một dòng bán theo `order_item_id` |
| `last_verified_at` | Mốc kiểm tra gần nhất và run ID |
| `data_as_of` | Mốc dữ liệu nguồn đã được đối soát |
| `quality_evidence` | Kết quả test khóa, số dòng, tổng tiền, quyền truy cập |
| `approved_by` | Người phê duyệt nghiệp vụ/dữ liệu theo quy trình |
| `known_limitations` | Chưa hỗ trợ phân bổ doanh thu theo nhiều chiến dịch |

Không tự điền `CERTIFIED` nếu chưa có bằng chứng thực tế. Mẫu này mô tả **các trường cần quản trị**, không khẳng định ví dụ giả định đã được một tổ chức chứng nhận thật.

## 6. Thay đổi tương thích và thay đổi phá vỡ hợp đồng

**Backward compatibility (tương thích ngược)** nghĩa là người dùng/báo cáo đang tiêu thụ hợp đồng cũ vẫn hoạt động và **giữ ý nghĩa kết quả đã cam kết**, không phải sửa ngay khi phiên bản mới được triển khai. **Breaking change** là thay đổi làm hỏng truy vấn, kết quả, quyền hoặc cách diễn giải đã được công bố cho một consumer hợp lệ.

Một thay đổi có thể **hợp lệ về schema** nhưng **phá vỡ về ngữ nghĩa**. Ví dụ giữ nguyên cột `net_revenue_vnd` kiểu số nhưng đổi công thức sang gồm VAT: các truy vấn SQL vẫn chạy, song KPI doanh thu tăng không phải do kinh doanh tăng mà do định nghĩa đổi. Ngược lại, thêm cột nullable không liên quan có thể tương thích với nhiều consumer nhưng vẫn làm hỏng báo cáo dùng `SELECT *`, ánh xạ theo vị trí hoặc export schema cố định; phải kiểm thử trên consumer thực.

| Thay đổi đề xuất | Phân loại dự kiến | Vì sao / biện pháp |
| --- | --- | --- |
| Thêm chiều `campaign_source` **tùy chọn**, không thay grain hoặc join mặc định | **Thường tương thích**, nếu consumer chịu được cột mới | Kiểm tra `SELECT *`, xuất file theo thứ tự cột và khả năng lọc |
| Thêm một metric mới có tên riêng, không đổi metric cũ | **Thường tương thích** | Cần test khai báo, quyền và hiệu năng |
| Sửa lỗi nhãn hiển thị/tooltip nhưng không đổi định nghĩa và tên kỹ thuật | **Thường tương thích** | Cập nhật mô tả, thông báo nếu người dùng dựa vào nhãn |
| Đổi tên `sales_region` thành `region` rồi xóa tên cũ | **Breaking** | Dashboard, workbook và truy vấn tham chiếu tên cũ có thể lỗi |
| Đổi `net_revenue_vnd` từ chưa VAT sang gồm VAT nhưng giữ tên | **Breaking về ngữ nghĩa** | Tạo metric có tên/phiên bản mới, ghi rõ khác biệt; không sửa âm thầm |
| Đổi grain từ một dòng hàng sang một đơn mà không đổi hợp đồng | **Breaking** | Số dòng, phép cộng, chiều sản phẩm và unique key thay đổi |
| Thêm join đến bảng nhiều–nhiều làm `SUM` tăng | **Breaking dù schema không đổi** | Kiểm tra cardinality, dùng bridge/weight hoặc mô hình riêng |
| Đổi khóa cửa hàng từ `store_id` sang mã khác | **Có thể breaking** | Cần migration map và thử lại mọi quan hệ |
| Đổi kiểu `INTEGER` sang `DECIMAL` | **Phụ thuộc consumer** | SQL/công cụ BI có thể tự chuyển, nhưng export/API/schema nghiêm ngặt có thể lỗi |
| Bắt buộc thêm filter mặc định `channel='WEB'` | **Breaking về phạm vi** | KPI tổng trở thành KPI web mà người dùng không được báo |
| Thu hẹp quyền xem dữ liệu chi tiết vì bảo mật | **Có thể làm consumer cũ lỗi hoặc thiếu dữ liệu** | Yêu cầu bảo mật ưu tiên; quản lý chuyển đổi và thông báo, không giữ lỗ hổng để bảo đảm tương thích |
| Sửa lỗi dữ liệu lịch sử theo định nghĩa cũ | **Thay đổi giá trị có chủ đích**, cần phân loại theo chính sách | Có thể là sửa lỗi không đổi hợp đồng; cần restatement, ghi version/run và thông báo nếu trọng yếu |

**Không thể quyết định tương thích chỉ bằng bảng trên.** Phải xem tập consumer thực tế, mức cam kết và thỏa thuận nghiệp vụ. Việc thêm một chiều tính toán còn có thể làm thay đổi tổng số nếu tạo quan hệ nhiều–nhiều, nên test dữ liệu và cardinality quan trọng không kém schema diff.

### 6.1. Quy tắc phiên bản hóa có thể áp dụng

Một cách làm là dùng **Semantic Versioning** ở mức hợp đồng, chẳng hạn `MAJOR.MINOR.PATCH`, với quy ước **do nhóm quản trị công bố**:

- **MAJOR:** thay đổi phá vỡ cách dùng hoặc ý nghĩa đã cam kết; ví dụ từ `sales_semantic_v1` sang `sales_semantic_v2`, đổi grain hay thay định nghĩa KPI.
- **MINOR:** bổ sung chức năng tương thích đã được kiểm thử; ví dụ metric mới hoặc chiều mới tùy chọn mà không đổi kết quả cũ.
- **PATCH:** sửa lỗi kỹ thuật không thay đổi hợp đồng dự kiến; tuy nhiên bản vá dữ liệu có tác động số liệu đã công bố vẫn phải có run log và thông báo theo mức độ nghiêm trọng.

Con số phiên bản **không thay cho test**. Một thay đổi gọi là `1.1.0` nhưng lại xóa cột đang được sử dụng vẫn là breaking. Đối với hợp đồng được xuất bản ra nhiều công cụ, nên dùng **tên semantic ổn định hoặc alias có quản trị**, đồng thời cố định major version để các báo cáo trọng yếu không bị đổi ý nghĩa ngoài ý muốn.

## 7. Quy trình quản lý thay đổi có tương thích

Quy trình từ lúc đề xuất đến lúc phát hành nên có các bước có bằng chứng:

```mermaid
flowchart TD
    A["Đề xuất thay đổi semantic/dataset"] --> B["Mô tả lý do, KPI, phạm vi và consumer"]
    B --> C["So sánh contract/schema/định nghĩa cũ và mới"]
    C --> D{"Có thể phá vỡ consumer hoặc ý nghĩa không?"}
    D -->|Không| E["Thay đổi tương thích: bổ sung test và release minor/patch"]
    D -->|Có hoặc chưa rõ| F["Đánh giá tác động, tạo version mới/adapter"]
    E --> G["Kiểm thử hồi quy và UAT"]
    F --> G
    G --> H{"Kết quả, quyền và KPI đều đạt?"}
    H -->|Không| I["Sửa lỗi/giữ phiên bản hiện hành"]
    I --> G
    H -->|Có| J["Phê duyệt, công bố version và changelog"]
    J --> K["Theo dõi consumer, freshness, số liệu và lỗi"]
    K --> L["Thông báo deprecation, di chuyển và ngừng bản cũ có kiểm soát"]
```

### 7.1. Trước khi đổi: kiểm kê consumer và bề mặt hợp đồng

Nhóm BI cần xác định ai đang dùng dataset và dùng thành phần nào:

- Dashboard Power BI/Tableau/Looker, bảng tính Excel, truy vấn SQL, export CSV/API hoặc dashboard tự động gửi email.
- Cột, metric, dimension, filter, drill-down, quan hệ và ngữ cảnh thời gian mà từng consumer dùng.
- Quyền truy cập, bản báo cáo đã được duyệt, SLA và mức độ quan trọng đối với quyết định.
- Các dependency gián tiếp: một mô hình trung gian có thể được nhiều báo cáo sử dụng dù không truy cập trực tiếp bảng gốc.

Nếu chưa có catalog/lineage tự động, có thể bắt đầu bằng **danh sách người sở hữu report + đường dẫn nguồn + truy vấn tiêu biểu**, xác minh với chủ báo cáo. Không thể tuyên bố thay đổi “an toàn vì không thấy consumer” nếu thực tế không có cách theo dõi các bản export/bảng tính tải thủ công.

### 7.2. Trường hợp phá vỡ: chiến lược mở rộng rồi thu hẹp

Ví dụ doanh nghiệp muốn có **doanh thu gồm phí vận chuyển**. Metric hiện hành `net_revenue_vnd` chưa bao gồm khoản phí này. Cách thay đổi an toàn là:

1. **Giữ nguyên `net_revenue_vnd` trong v1** để các báo cáo hiện tại không đổi ngữ nghĩa.
2. **Tạo `revenue_including_shipping_v2`** hoặc dataset major v2 với công thức, phạm vi, loại phí và đơn vị được phê duyệt.
3. **Chạy song song** v1/v2 cho cùng kỳ và bộ lọc; tính chênh lệch có giải thích, không coi mọi khác biệt là lỗi.
4. **Công bố changelog:** số nào đổi, vì sao, thời điểm hiệu lực, ví dụ trước/sau, dashboard nào cần chuyển.
5. **Migrate các consumer** theo thứ tự quan trọng, có kiểm thử UAT và người chịu trách nhiệm phê duyệt.
6. **Đánh dấu v1 DEPRECATED**, công bố thời hạn hỗ trợ theo kế hoạch đã thỏa thuận và giám sát lượt sử dụng trước khi ngừng.

Không tự xóa phiên bản cũ ngay khi v2 xuất bản nếu các báo cáo đang hoạt động còn phụ thuộc vào nó. Nếu có lỗi bảo mật nghiêm trọng, có thể cần **thu hồi truy cập ngay** theo chính sách an ninh thay vì chờ đủ thời hạn deprecation; trường hợp này vẫn cần ghi nhận tác động và kế hoạch khôi phục an toàn.

### 7.3. Thay đổi cần bảo đảm cả dữ liệu lịch sử

Một KPI thay đổi cách tính hoàn tiền hoặc cách phân vùng có thể ảnh hưởng các kỳ đã chốt. Có ít nhất hai chính sách:

- **Restatement:** tính lại các kỳ cũ theo định nghĩa mới và lưu dấu phiên bản, mốc áp dụng, kết quả trước/sau; phù hợp khi cần so sánh theo một quy tắc mới thống nhất.
- **Effective-dated definitions:** giữ kết quả cũ theo định nghĩa cũ và áp định nghĩa mới từ một kỳ hiệu lực, ghi cảnh báo các kỳ có thể không tương đương hoàn toàn.

Quyết định phải được chủ sở hữu nghiệp vụ phê duyệt. Khi hiển thị YoY/MoM, người xem cần biết hai kỳ **có cùng định nghĩa KPI** hay không; chỉ hai biểu đồ trông liên tục không chứng minh chúng có thể so sánh trực tiếp.

## 8. Kiểm thử hồi quy và chứng nhận lại sau thay đổi

Nên tổ chức kiểm thử ở nhiều tầng, từ cấu trúc dữ liệu tới kết quả nghiệp vụ:

| Tầng kiểm thử | Thao tác | Tiêu chí ví dụ |
| --- | --- | --- |
| **Schema contract** | So tên, kiểu, nullable, kiểu thời gian, mặt giao diện | Không xóa hoặc đổi trường đã cam kết trong minor release |
| **Grain và khóa** | So `COUNT(*)`, `COUNT(DISTINCT key)`, kiểm tra quan hệ chiều | Một dòng bán/khóa, không nhân dòng khi join |
| **Metric golden cases** | Tính tay bộ dữ liệu mẫu, đối chiếu SQL và BI measure | Doanh thu 2.200.000 VND, số đơn 2 |
| **Aggregation semantics** | Truy vấn theo cửa hàng, nhóm hàng, tổng hệ thống | Doanh thu cộng đúng; số đơn không cộng distinct sai |
| **Period/time** | Kiểm tra biên kỳ, timezone, dữ liệu muộn | Ngày bán đúng Việt Nam; kỳ chưa đủ không gắn 0 giả |
| **Baseline diff** | Chạy v1 và v2 trên cùng snapshot nguồn | Metric không đổi phải khớp; metric đổi có chênh lệch giải thích |
| **Access control** | Test role, RLS, ẩn field nhạy cảm, export | Không truy cập ngoài cửa hàng được phân quyền |
| **Freshness/reliability** | Test pipeline, mốc chốt, cảnh báo | SLA/độ mới theo hợp đồng; lỗi chặn công bố có tín hiệu |
| **Consumer/UAT** | Mở dashboard/workbook, refresh, kiểm tra drill/filter | Không lỗi, đúng quyền, đúng KPI và hiệu năng chấp nhận được |

Một thay đổi **bổ sung cột** vẫn cần test rằng quan hệ mặc định và tổng metric cũ không thay đổi. Một sửa lỗi dữ liệu làm tổng doanh thu khác baseline có thể là **sửa đúng**, không nên auto-fail theo quy tắc “mọi con số phải y như trước”; phải có **nhật ký chênh lệch được phê duyệt**.

### 8.1. Một số câu SQL kiểm tra trên bộ dữ liệu mẫu

Giả sử `mart_sales_line` chứa dữ liệu như phần 5 và khóa `order_item_id` duy nhất trong tenant đã chọn:

```sql
-- Kiểm tra grain và lỗi trùng khóa
SELECT
    COUNT(*) AS rows_total,
    COUNT(DISTINCT order_item_id) AS distinct_items,
    SUM(CASE WHEN order_item_id IS NULL THEN 1 ELSE 0 END)
      AS missing_item_keys
FROM mart_sales_line
WHERE sale_date >= DATE '2026-11-01'
  AND sale_date < DATE '2026-12-01';
```

Kỳ vọng đối với **mẫu**: `rows_total=4`, `distinct_items=4`, `missing_item_keys=0`. Với dữ liệu nhiều tenant, uniqueness phải áp **khóa ghép `(tenant_id, order_item_id)`** hoặc phân vùng đúng tenant, không chỉ `order_item_id`.

```sql
-- Truy vấn đối soát metric ở cùng phạm vi và cùng kỳ
SELECT
    SUM(sale_amount_excl_vat
        - COALESCE(allocated_refund_excl_vat, 0)) AS net_revenue_vnd,
    COUNT(DISTINCT order_id) AS completed_orders
FROM mart_sales_line
WHERE order_status = 'COMPLETED'
  AND sale_date >= DATE '2026-11-01'
  AND sale_date < DATE '2026-12-01';
```

Kỳ vọng theo ví dụ: `net_revenue_vnd=2200000`, `completed_orders=2`. Đây là **test dữ liệu mẫu**, không thay thế việc đối soát với nguồn ERP/POS trên dữ liệu thật. Nếu quyền lọc của người chạy khác quyền dashboard, kết quả có thể khác hợp lệ theo RLS; cần ghi rõ **role và phạm vi** của mỗi phép kiểm tra.

### 8.2. Kiểm tra tương thích bằng hợp đồng và baseline

Khi phát hành `sales_semantic_v1.1` thêm một dimension, tập test nên lưu:

1. **Snapshot đầu vào cố định** và phiên bản bảng nguồn/logic để so cùng dữ liệu.
2. **Danh sách metric cũ** và kết quả theo các bộ lọc đại diện (toàn hệ thống, cửa hàng, kênh, tháng).
3. **So sánh trước–sau** theo từng grain được hỗ trợ; phân loại sai khác do thay đổi đã duyệt và sai khác ngoài ý muốn.
4. **Bản đồ phụ thuộc** để chạy thử dashboard và workbook chủ chốt.
5. **Kết quả kiểm tra bảo mật** trên vai trò người dùng, không chỉ tài khoản quản trị.
6. **Changelog và bằng chứng phê duyệt** gắn với mã commit, version dataset, thời điểm phát hành.

Nếu sửa metric `net_revenue_vnd` mà không đổi tên hoặc hợp đồng, việc các dashboard **vẫn mở được** là kiểm tra quá yếu; cần so KPI và cách diễn giải của các báo cáo cũ để phát hiện breaking change về ngữ nghĩa.

## 9. Giám sát trạng thái CERTIFIED trong vận hành

Một dataset từng được chứng nhận cần được **giám sát liên tục**. Một số tín hiệu có thể khiến trạng thái chuyển sang `SUSPENDED` hoặc yêu cầu chứng nhận lại:

- Nguồn thay đổi schema, giá trị enum hoặc hợp đồng API và pipeline không xử lý đúng.
- Đối soát doanh thu thất bại, khóa trùng, chiều cửa hàng nối nhiều lần hoặc lượng dòng quarantine vượt ngưỡng đã duyệt.
- Dữ liệu không đạt mốc cập nhật; nguồn ngày hôm trước chưa hoàn tất nhưng dashboard gắn nhãn đã chốt.
- Kiểu dữ liệu/đơn vị KPI bị sửa, bộ lọc mặc định đổi hoặc dashboard được kết nối tới bản semantic khác với bản đã chứng nhận.
- Quyền xem dữ liệu thay đổi làm người dùng nhìn thấy thông tin không được phép.
- Chủ sở hữu KPI thu hồi phê duyệt vì định nghĩa không còn phù hợp.

Nên hiển thị trên catalog hoặc mô hình báo cáo: **trạng thái chứng nhận hiện tại**, ngày kiểm tra gần nhất, **data as of**, đường dẫn mô tả KPI, người chịu trách nhiệm, phiên bản, các giới hạn và dataset thay thế khi có deprecation. Badge “Certified” là dấu hiệu để người dùng tìm **đúng nguồn tin cậy**, không phải bằng chứng rằng mọi truy vấn bất kỳ sẽ luôn đúng.

### 9.1. Khi có sự cố chất lượng

1. **Phát hiện và xác định phạm vi:** metric, nhóm người dùng, thời kỳ, version và dashboard nào bị ảnh hưởng.
2. **Tạm dừng công bố hoặc hạ trạng thái tin cậy** theo mức độ nghiêm trọng; giữ bản chốt cuối đã xác minh nếu chính sách cho phép, hiển thị rõ mốc dữ liệu.
3. **Tìm nguyên nhân:** nguồn, logic lọc, join nhiều–nhiều, dữ liệu muộn, định nghĩa KPI hoặc quyền.
4. **Sửa, tái xử lý và đối soát:** ghi run ID, version code, bằng chứng chênh lệch trước/sau.
5. **Chứng nhận lại có phê duyệt:** chỉ phục hồi trạng thái `CERTIFIED` khi bộ test bắt buộc đạt và các chủ sở hữu có thẩm quyền chấp thuận.
6. **Thông báo người dùng:** nếu KPI đã công bố bị sửa, cần ghi rõ kỳ và số bị điều chỉnh.

## 10. Checklist bàn giao một tập dữ liệu semantic được chứng nhận

| Hạng mục | Đã có bằng chứng hay chưa? |
| --- | --- |
| Dataset và version | ID duy nhất, tên công bố, owner, lịch sử phiên bản và trạng thái |
| KPI và chiều | Công thức/đơn vị, phạm vi, grain, tương thích dimension–measure |
| Nguồn gốc | Bảng nguồn, lineage, lịch cập nhật, thời gian nghiệp vụ và mapping |
| Đối soát | Test khóa, null, trạng thái, tổng KPI, dữ liệu mẫu và đối chiếu nguồn |
| Quyền | Chính sách RLS/CLS, nhóm người dùng, test quyền và export |
| Vận hành | `data_as_of`, SLA, cảnh báo, chủ xử lý lỗi và ngưỡng đình chỉ |
| Hợp đồng | Trường được hỗ trợ, thay đổi tương thích, các giới hạn và trường hợp không hỗ trợ |
| Phát hành | Changelog, bộ regression test, UAT, người phê duyệt và kế hoạch rollback |
| Consumer | Danh sách dashboard/workbook và người sở hữu, thông báo thay đổi |
| Vòng đời | Phiên bản kế nhiệm, ngày dự kiến deprecation/retirement khi có |

**Định nghĩa hoàn thành:** Bộ kiểm tra đạt theo tiêu chí đã thống nhất, chủ sở hữu nghiệp vụ và dữ liệu phê duyệt, phiên bản đã được công bố cho người dùng có quyền, và có cơ chế hạ/thu hồi chứng nhận khi vận hành không đạt. Việc “đặt tên Certified” bằng tay trong một công cụ chỉ là một phần nhỏ của quy trình.

## 11. Bài thực hành và tự đối chiếu

**Tình huống độc lập:** Một nhóm BI có dataset `store_sales_semantic_v1` tính doanh thu thuần theo tháng. Kỳ tháng 12/2026 đã đối soát, các đơn đều thuộc cửa hàng và kênh hợp lệ; tiền tính bằng **triệu VND chưa VAT**, một dòng là một dòng hàng:

| `order_id` | `item_id` | Cửa hàng | Nhóm hàng | Trạng thái | Tiền bán | Tiền hoàn |
| --- | --- | --- | --- | --- | ---: | ---: |
| A01 | I01 | H01 | Phụ kiện | COMPLETED | 3,0 | 0,5 |
| A01 | I02 | H01 | Điện tử | COMPLETED | 2,0 | 0 |
| A02 | I03 | H02 | Điện tử | COMPLETED | 4,0 | 0 |
| A03 | I04 | H02 | Phụ kiện | CANCELLED | 1,0 | 0 |

Doanh thu thuần v1 chỉ tính dòng `COMPLETED`, bằng tổng tiền bán chưa VAT trừ tiền hoàn, ghi theo ngày bán; số đơn hoàn tất đếm distinct `order_id`. Product owner đề xuất ba thay đổi:

- **Đề xuất X:** thêm chiều `promotion_code` nullable, không đổi các phép nối mặc định.
- **Đề xuất Y:** đổi `net_revenue_vnd` để **cộng thêm phí giao hàng** nhưng giữ nguyên tên metric.
- **Đề xuất Z:** đổi tên `store_id` thành `shop_id` và xóa trường cũ ngay trong bản công bố.

Hãy thực hiện:

1. Tính doanh thu thuần và số đơn hoàn tất của v1 ở cấp toàn hệ thống và theo cửa hàng; giải thích vì sao không được đếm dòng hàng thành đơn.
2. Phân loại X, Y, Z là tương thích, có điều kiện hay breaking; nêu kiểm thử cần thiết trước khi phát hành.
3. Đề xuất cách triển khai Y để dashboard hiện tại vẫn có đúng định nghĩa v1, gồm version, giai đoạn song song và thời điểm deprecation.
4. Viết ít nhất **sáu tiêu chí** chứng nhận dataset, bao gồm kiểm tra KPI, grain, độ mới, quyền và lineage.
5. Giải thích cần làm gì nếu hệ thống nguồn báo thiếu một ngày giao dịch tháng 12, mặc dù thẻ dataset đang có nhãn `CERTIFIED`.

**Tự đối chiếu sau khi làm:**

- H01: `(3,0−0,5)+2,0 = 4,5 triệu VND` và **1 đơn** (A01). H02: `4,0 triệu VND` và **1 đơn** (A02). Toàn hệ thống: **8,5 triệu VND** và **2 đơn**, dù có **3 dòng hàng hoàn tất**.
- **X thường tương thích có điều kiện**: phải kiểm tra các consumer nhạy với schema, quan hệ mới không làm nhân dòng và không đổi KPI cũ. **Y phá vỡ ngữ nghĩa**, cần metric/version mới; **Z phá vỡ cấu trúc** vì consumer đang dùng `store_id` sẽ lỗi. Có thể giữ alias cũ trong giai đoạn chuyển đổi.
- Với Y, giữ `net_revenue_vnd` v1, tạo metric mới gồm phí giao hàng với tên/định nghĩa rõ, chạy đối soát song song, thông báo, kiểm thử UAT và chỉ ngừng v1 khi hoàn tất chuyển đổi hoặc có lý do quản trị bắt buộc.
- Bộ chứng nhận phải có phạm vi/chủ sở hữu, định nghĩa metric, khóa duy nhất, đối soát số, trạng thái nguồn/độ mới, kiểm tra quyền, lineage, kiểm thử consumer và chính sách thay đổi.
- Một tháng thiếu ngày nguồn phải được đánh dấu **chưa hoàn tất**; không tự gán `0` và không tiếp tục công bố KPI mới như dữ liệu chốt chỉ vì nhãn Certified vẫn còn. Cần điều tra, giám sát/trì hoãn công bố phù hợp, sửa dữ liệu và chứng nhận lại.

**Ghi nhớ:** Chứng nhận lớp ngữ nghĩa không đơn thuần là gắn nhãn cho bảng có số liệu đúng, mà là **cam kết có kiểm chứng về ý nghĩa, phạm vi, chất lượng, quyền và khả năng vận hành của dữ liệu**. Quản lý thay đổi tương thích bảo vệ cam kết đó: báo cáo cũ không bị đổi ngữ nghĩa âm thầm, báo cáo mới được nâng cấp có kiểm thử và người dùng biết rõ phiên bản nào đang hỗ trợ quyết định kinh doanh.
