# Thiết lập kiểm thử hồi quy và lưu bằng chứng xác nhận số liệu

## 1. Vì sao báo cáo cần kiểm thử hồi quy?

Một báo cáo có thể hiển thị đúng hôm nay nhưng sai sau khi nhóm dữ liệu thay đổi nguồn, sửa công thức KPI, bổ sung trạng thái đơn hàng, cập nhật quan hệ giữa các bảng hoặc điều chỉnh bộ lọc. Lỗi có thể không làm dashboard ngừng hoạt động; các biểu đồ vẫn hiện số nhưng doanh thu, số đơn hoặc tỷ lệ đã thay đổi ngoài dự kiến.

Kiểm thử hồi quy (regression testing) là quá trình chạy lại các kiểm tra đã xác định sau một thay đổi để phát hiện tác động ngoài dự kiến lên dữ liệu, mô hình, chỉ số và nội dung báo cáo. Mục tiêu là xác nhận thay đổi mới đáp ứng yêu cầu mà các kết quả quan trọng trước đó vẫn đúng.

Trong module **BUSINESS_INTELLIGENCE**, kiểm thử hồi quy là một phần của việc chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế báo cáo và tổ chức cập nhật định kỳ. Một báo cáo chỉ nên được phát hành khi nhóm có thể giải thích số liệu đến từ đâu, phép tính nào tạo ra nó, đã kiểm tra ra sao và ai xác nhận kết quả.

Sau bài học, bạn có thể:

- Xây dựng bộ kiểm thử hồi quy cho KPI và báo cáo.
- Chọn dữ liệu chuẩn (golden dataset) và kết quả kỳ vọng.
- Kiểm tra chất lượng nguồn, phép biến đổi, mô hình và dashboard.
- Đối soát tổng, số lượng, tỷ lệ và số liệu theo phân khúc.
- Thiết lập ngưỡng sai lệch phù hợp với từng chỉ tiêu.
- Lưu bằng chứng đủ để người khác tái lập và review.
- Phân loại lỗi, xác định cổng phát hành và quyết định chạy lại kiểm thử.
- Tổ chức lịch sử kết quả kiểm thử qua các lần thay đổi.

## 2. Phân biệt các loại kiểm thử

Các loại kiểm thử có mục tiêu khác nhau nhưng bổ trợ cho nhau:

| Loại kiểm thử | Câu hỏi chính | Ví dụ |
|---|---|---|
| Data quality test | Dữ liệu có đầy đủ, hợp lệ và nhất quán không? | Khóa đơn hàng không NULL, không trùng |
| Unit test | Một phép tính hoặc bước biến đổi có đúng không? | Net Revenue = Gross - Discount - Return |
| Integration test | Các bảng và lớp mô hình kết hợp đúng không? | Join Orders với Order Items không nhân doanh thu |
| Regression test | Thay đổi mới có làm hỏng kết quả đã đúng trước đó không? | Tổng doanh thu tháng không đổi ngoài dự kiến |
| Report/UI test | Dashboard hiển thị đúng trường, filter và định dạng không? | Date range lọc tất cả KPI cùng kỳ |
| Access test | Người dùng chỉ thấy dữ liệu được cấp không? | Quản lý miền Bắc không xem được miền Nam |
| UAT | Người dùng nghiệp vụ có xác nhận kết quả đáp ứng nhu cầu không? | Finance duyệt doanh thu thuần |

Một lần kiểm thử hồi quy có thể gọi lại data quality test, unit test, integration test, report test và access test. Không phải mọi thay đổi đều cần chạy toàn bộ bộ kiểm thử; phạm vi cần dựa trên phân tích tác động.

## 3. Xác định hợp đồng kiểm thử cho KPI

Trước khi tạo test case, ghi rõ định nghĩa chỉ số. Nếu KPI không có định nghĩa ổn định, không thể biết kết quả mới là lỗi hay là thay đổi nghiệp vụ hợp lệ.

| Thành phần | Nội dung cần ghi |
|---|---|
| Metric ID | Mã định danh ổn định, ví dụ net_revenue |
| Tên hiển thị | Doanh thu thuần |
| Ý nghĩa | Doanh thu sau chiết khấu và hàng trả lại |
| Công thức | Gross - Discount - Return |
| Grain | Một dòng cho mỗi đơn hàng |
| Phạm vi | Chỉ đơn PAID; loại đơn CANCELLED |
| Thời gian | Ngày ghi nhận kế toán |
| Đơn vị | VND |
| NULL/zero | Trường tiền bắt buộc không NULL; mẫu số 0 trả về NULL |
| Rounding | Giữ độ chính xác ở phép tính, chỉ làm tròn khi trình bày |
| Owner | Finance |
| Nguồn đối soát | Sổ doanh thu đã chốt |

Hợp đồng KPI là cơ sở cho expected result, SQL test, dashboard label và quyết định chấp nhận sai lệch. Khi định nghĩa nghiệp vụ thay đổi, cập nhật hợp đồng và phê duyệt trước khi sửa expected value.

## 4. Tạo dữ liệu chuẩn để kiểm thử

Golden dataset là tập dữ liệu nhỏ, có kiểm soát, dùng để kiểm tra công thức và hành vi của báo cáo. Nó cần đủ đơn giản để tính tay được nhưng có các trường hợp đại diện cho nghiệp vụ.

Ví dụ bảng analytics.orders, một dòng cho mỗi đơn:

| order_id | accounting_date | org_unit | status | gross_amount | discount_amount | return_amount |
|---|---|---|---|---:|---:|---:|
| O001 | 2026-01-05 | NORTH | PAID | 1.000.000 | 100.000 | 0 |
| O002 | 2026-01-06 | NORTH | PAID | 500.000 | 50.000 | 50.000 |
| O003 | 2026-01-07 | SOUTH | PAID | 2.000.000 | 200.000 | 100.000 |
| O004 | 2026-01-08 | SOUTH | CANCELLED | 700.000 | 0 | 0 |

Định nghĩa cho fixture:

\[
\text{Net Revenue} =
\text{Gross Amount} -
\text{Discount Amount} -
\text{Return Amount}
\]

Chỉ tính đơn có status = PAID. Tất cả số tiền là VND; các trường amount không NULL; fixture chỉ có một dòng cho mỗi order_id.

Kết quả tính tay:

| Order | Trạng thái | Net Revenue | Có tính vào KPI? |
|---|---|---:|---|
| O001 | PAID | 900.000 | Có |
| O002 | PAID | 400.000 | Có |
| O003 | PAID | 1.700.000 | Có |
| O004 | CANCELLED | 700.000 | Không |
| **Tổng KPI** | | **3.000.000** | **3 đơn** |

Các kết quả kỳ vọng:

- Gross của đơn PAID = 3.500.000 VND.
- Discount của đơn PAID = 350.000 VND.
- Return của đơn PAID = 150.000 VND.
- Net Revenue = 3.000.000 VND.
- Order Count = 3.
- Average Order Value (AOV) = 3.000.000 / 3 = 1.000.000 VND/đơn.
- NORTH = 1.300.000 VND; SOUTH = 1.700.000 VND.

Fixture có cả đơn hủy để kiểm tra phạm vi lọc. Nếu vô tình tính O004, Net Revenue tăng sai lên 3.700.000 VND. Nếu quên trừ Discount, kết quả thành 3.350.000 VND; nếu quên trừ Return, kết quả thành 3.150.000 VND.

## 5. Chọn baseline và expected result

Baseline là kết quả đã được xác nhận của một phiên bản dữ liệu/báo cáo. Expected result là kết quả đúng cần đạt cho một test case cụ thể. Hai khái niệm liên quan nhưng không hoàn toàn giống nhau:

- Expected result được xác định từ hợp đồng KPI, fixture hoặc nguồn đối soát được phê duyệt.
- Baseline ghi lại trạng thái đã được chấp nhận ở một lần phát hành cụ thể.
- Candidate result là kết quả từ phiên bản đang được kiểm tra.

Không dùng số liệu production gần nhất làm expected một cách tự động. Nếu production đang có lỗi, việc lấy nó làm baseline sẽ bảo vệ lỗi cũ.

### 5.1. Các loại baseline

| Loại baseline | Khi sử dụng | Điều kiện |
|---|---|---|
| Golden fixture | Kiểm tra công thức và quy tắc nghiệp vụ | Dữ liệu nhỏ, cố định, expected được tính độc lập |
| Snapshot đã chốt | Kiểm tra dữ liệu lịch sử | Có ngày snapshot, phiên bản nguồn và người xác nhận |
| Reconciliation source | Đối soát với hệ thống có thẩm quyền | Đã thống nhất định nghĩa, grain và thời điểm chốt |
| Production baseline | So sánh trước/sau phát hành | Chỉ dùng sau khi kết quả cũ được xác nhận đúng |

### 5.2. Khi nào cập nhật baseline?

Chỉ cập nhật baseline khi có thay đổi được phê duyệt, chẳng hạn Finance thay đổi định nghĩa Net Revenue hoặc tổ chức thống nhất cách ghi nhận ngày. Lưu lại:

- Baseline cũ và mới.
- Lý do thay đổi.
- Người phê duyệt.
- Ngày hiệu lực.
- Các test case chịu ảnh hưởng.
- Kết quả so sánh trước và sau.

Không sửa expected chỉ để làm cho test đang fail chuyển thành pass.

## 6. Thiết kế các lớp kiểm thử hồi quy

Một bộ kiểm thử báo cáo nên bao phủ nhiều lớp, từ nguồn đến giao diện:

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu"] --> B["Kiểm tra schema và chất lượng"]
    B --> C["Kiểm thử transform và grain"]
    C --> D["Kiểm thử model và KPI"]
    D --> E["Kiểm thử dashboard, filter và quyền"]
    E --> F["Đối soát nghiệp vụ"]
    F --> G{"Đạt tiêu chí phát hành?"}
    G -->|"Có"| H["Lưu bằng chứng và phát hành"]
    G -->|"Không"| I["Ghi lỗi, sửa và chạy lại"]
    I --> B
~~~

### 6.1. Kiểm thử nguồn dữ liệu

- Bảng và cột bắt buộc còn tồn tại.
- Kiểu dữ liệu không đổi ngoài kế hoạch.
- Khóa chính không NULL và không trùng.
- Trường amount, date, status có miền giá trị hợp lệ.
- Số dòng không giảm/tăng bất thường.
- Dữ liệu đến đúng lịch và có watermark mới nhất.

### 6.2. Kiểm thử biến đổi

- Điều kiện lọc trạng thái đúng.
- Công thức tính tiền đúng.
- Quy tắc timezone và ngày nghiệp vụ đúng.
- Join không làm nhân bản dòng.
- Mapping mã vùng/kênh/sản phẩm đúng.
- Xử lý NULL, zero, refund và cancellation theo hợp đồng.

### 6.3. Kiểm thử mô hình và KPI

- Grain của từng view/table đúng.
- Measure không bị fanout.
- Tử số, mẫu số và đơn vị đúng.
- Tổng KPI bằng tổng các phân khúc trong cùng phạm vi.
- Tỷ lệ được tính từ tổng tử số/mẫu số, không lấy trung bình tỷ lệ dòng.
- Các bộ lọc và date range áp dụng đúng.

### 6.4. Kiểm thử dashboard và quyền

- Chart hiển thị đúng metric và dimension.
- Date range control tác động đúng chart.
- Filter kênh/vùng không làm một nguồn bị lọc còn nguồn khác không lọc.
- Định dạng tiền, phần trăm và số thập phân đúng.
- Drill, download và scheduled delivery giữ đúng phạm vi.
- Người dùng chỉ xem dữ liệu được cấp.

## 7. Xây dựng test case có thể tái lập

Mỗi test case cần có mã, mục tiêu, đầu vào, điều kiện, expected result, actual result và trạng thái.

Ví dụ:

| Thuộc tính | Giá trị |
|---|---|
| Test ID | KPI-REV-001 |
| Tên | Đối soát Net Revenue tháng 01/2026 |
| Mục tiêu | Xác nhận loại đơn hủy và trừ chiết khấu/trả hàng |
| Input | Golden fixture O001–O004 |
| Filter | accounting_date trong tháng 01/2026; status = PAID |
| Expected | 3.000.000 VND |
| Actual | Điền sau khi chạy |
| Tolerance | 0 VND cho fixture số nguyên chính xác |
| Owner | Data QA |
| Reviewer | Finance |

Một test case tốt không phụ thuộc vào người thực hiện. Người khác có thể chạy lại với cùng dữ liệu, filter và phiên bản mà thu được cùng kết quả.

### 7.1. Mã hóa nhóm test

Có thể dùng quy ước:

- SRC: kiểm tra nguồn.
- TRF: kiểm tra biến đổi.
- MOD: kiểm tra mô hình.
- KPI: kiểm tra chỉ số.
- RPT: kiểm tra báo cáo.
- SEC: kiểm tra quyền.
- OPS: kiểm tra refresh và vận hành.

Ví dụ SRC-KEY-001, KPI-REV-001, SEC-ORG-002, RPT-DATE-003. Mã ổn định giúp liên kết test case với lỗi, pull request, release và bằng chứng.

## 8. Ví dụ SQL để kiểm tra chất lượng dữ liệu

Các truy vấn sau dùng cú pháp SQL phổ biến; có thể cần điều chỉnh kiểu ngày, ép kiểu số và tên schema theo warehouse.

### 8.1. Kiểm tra khóa đơn hàng trùng

~~~sql
SELECT
  order_id,
  COUNT(*) AS row_count
FROM analytics.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Expected result là không có dòng nào nếu hợp đồng dữ liệu quy định một dòng mỗi đơn hàng.

### 8.2. Kiểm tra khóa hoặc trường tiền bị thiếu

~~~sql
SELECT
  COUNT(*) AS invalid_rows
FROM analytics.orders
WHERE order_id IS NULL
   OR accounting_date IS NULL
   OR org_unit IS NULL
   OR gross_amount IS NULL
   OR discount_amount IS NULL
   OR return_amount IS NULL;
~~~

Với fixture, expected invalid_rows = 0. Trong production, nếu nghiệp vụ cho phép NULL ở một trường, phải có quy tắc xử lý và test riêng thay vì bỏ điều kiện một cách tùy tiện.

### 8.3. Kiểm tra trạng thái ngoài danh mục

~~~sql
SELECT DISTINCT status
FROM analytics.orders
WHERE status NOT IN ('PAID', 'CANCELLED');
~~~

Expected result phụ thuộc danh mục trạng thái đã được phê duyệt. Nếu nguồn thêm trạng thái mới như PARTIALLY_REFUNDED, test cần fail hoặc cảnh báo để nhóm xác định cách đưa trạng thái vào KPI.

### 8.4. Kiểm tra số tiền âm hoặc không hợp lệ

~~~sql
SELECT
  order_id,
  gross_amount,
  discount_amount,
  return_amount
FROM analytics.orders
WHERE gross_amount < 0
   OR discount_amount < 0
   OR return_amount < 0
   OR discount_amount + return_amount > gross_amount;
~~~

Điều kiện cuối là quy tắc minh họa cho fixture, không phải luật đúng với mọi ngành. Nếu doanh nghiệp cho phép điều chỉnh hoặc hoàn tiền lớn hơn giá trị đơn gốc, thay bằng quy tắc nghiệp vụ được duyệt.

## 9. SQL đối soát KPI với expected result

Truy vấn dưới đây tính các KPI cho tháng 01/2026, chỉ lấy đơn PAID:

~~~sql
WITH scoped_orders AS (
  SELECT
    order_id,
    org_unit,
    gross_amount - discount_amount - return_amount AS net_revenue
  FROM analytics.orders
  WHERE accounting_date >= DATE '2026-01-01'
    AND accounting_date < DATE '2026-02-01'
    AND status = 'PAID'
),
actual AS (
  SELECT
    COUNT(DISTINCT order_id) AS order_count,
    SUM(net_revenue) AS net_revenue,
    SUM(net_revenue) / NULLIF(COUNT(DISTINCT order_id), 0) AS aov
  FROM scoped_orders
)
SELECT
  order_count,
  net_revenue,
  aov
FROM actual;
~~~

Expected result:

| order_count | net_revenue | aov |
|---:|---:|---:|
| 3 | 3.000.000 | 1.000.000 |

Đối soát theo đơn vị:

~~~sql
SELECT
  org_unit,
  COUNT(DISTINCT order_id) AS order_count,
  SUM(gross_amount - discount_amount - return_amount) AS net_revenue
FROM analytics.orders
WHERE accounting_date >= DATE '2026-01-01'
  AND accounting_date < DATE '2026-02-01'
  AND status = 'PAID'
GROUP BY org_unit
ORDER BY org_unit;
~~~

Expected result:

| org_unit | order_count | net_revenue |
|---|---:|---:|
| NORTH | 2 | 1.300.000 |
| SOUTH | 1 | 1.700.000 |

Tổng theo đơn vị phải khớp tổng toàn bộ trong cùng filter. Nếu không khớp, kiểm tra NULL, nhóm UNKNOWN, join, điều kiện lọc và phân loại đơn vị.

## 10. So sánh expected với actual và đặt tolerance

Không phải chỉ tiêu nào cũng cần so sánh tuyệt đối bằng nhau. Tolerance là ngưỡng sai lệch được chấp nhận theo định nghĩa, độ chính xác nguồn và mục đích báo cáo.

| Chỉ tiêu | Cách kiểm tra gợi ý |
|---|---|
| Số đơn, số khách duy nhất | So sánh chính xác nếu dữ liệu đã chốt |
| Tiền tệ ở cấp VND nguyên | So sánh chính xác hoặc tolerance 1 VND nếu có quy tắc làm tròn |
| Tỷ lệ phần trăm | So sánh trước làm tròn hoặc dùng tolerance đã thống nhất |
| Số liệu từ nguồn cập nhật trễ | So sánh theo watermark/snapshot cùng thời điểm |
| Số liệu ước tính | Dùng tolerance nghiệp vụ đã được owner phê duyệt |

Không dùng một tolerance chung cho mọi KPI. Ví dụ, cho phép doanh thu lệch 1% có thể che giấu lỗi nghiêm trọng; còn so sánh tỷ lệ đã làm tròn ở hai chữ số có thể cần tolerance khác với so sánh giá trị gốc.

### 10.1. Sai lệch tuyệt đối và tương đối

\[
\text{Absolute Delta} = \text{Actual} - \text{Expected}
\]

\[
\text{Relative Delta} =
\frac{\text{Actual} - \text{Expected}}{\text{Expected}}
\]

Relative Delta không xác định khi Expected = 0. Khi đó cần dùng ngưỡng tuyệt đối hoặc quy tắc riêng.

Ví dụ:

| Metric | Expected | Actual | Absolute Delta | Relative Delta |
|---|---:|---:|---:|---:|
| Net Revenue | 3.000.000 | 3.000.000 | 0 | 0% |
| Order Count | 3 | 3 | 0 | 0% |
| AOV | 1.000.000 | 1.000.000 | 0 | 0% |

### 10.2. Bảng kết quả kiểm thử

| Test ID | Expected | Actual | Tolerance | Status |
|---|---:|---:|---:|---|
| KPI-REV-001 | 3.000.000 | 3.000.000 | 0 | PASS |
| KPI-ORD-001 | 3 | 3 | 0 | PASS |
| KPI-AOV-001 | 1.000.000 | 1.000.000 | 0 | PASS |
| KPI-REV-002 | 1.300.000 | 1.300.000 | 0 | PASS |
| KPI-REV-003 | 1.700.000 | 1.700.000 | 0 | PASS |

Nếu actual lệch expected, test phải lưu con số lệch và nguyên nhân nếu đã xác định. Không chỉ ghi FAIL mà không có dữ liệu để điều tra.

## 11. Kiểm thử hồi quy theo chiều thời gian và phân khúc

Tổng doanh thu toàn tháng có thể đúng trong khi một ngày hoặc một khu vực bị sai. Vì vậy, kiểm thử nên đi từ tổng xuống các lát cắt quan trọng.

### 11.1. Theo ngày

- So tổng doanh thu từng ngày với nguồn chuẩn.
- Kiểm tra ngày đầu/cuối kỳ.
- Kiểm tra timezone và ngày ghi nhận.
- Kiểm tra ngày không có giao dịch có được hiển thị đúng hay không.
- Kiểm tra dữ liệu đến trễ hoặc được cập nhật lại.

### 11.2. Theo phân khúc

- Region/Branch.
- Product/Category.
- Channel/Campaign.
- Customer segment.
- Status.

Tổng các phân khúc phải khớp tổng chung khi các nhóm loại trừ lẫn nhau và bao phủ toàn bộ tập dữ liệu. Nếu dimension cho phép nhiều nhãn trên một bản ghi, không cộng các nhóm như thể chúng độc lập.

### 11.3. Theo bộ lọc

Kiểm tra các filter thường dùng:

- Date range.
- Region.
- Channel.
- Product category.
- Order status.

Xác nhận mỗi filter áp dụng lên đúng chart và đúng nguồn. Với dashboard có blended data, kiểm tra từng thành phần của blend có chịu cùng phạm vi lọc hay không.

## 12. Kiểm thử mô hình, join và fanout

Một thay đổi join có thể làm tổng bị nhân lên mà số chart vẫn hiển thị bình thường.

Ví dụ:

- Orders có một dòng mỗi order_id.
- Order Items có nhiều dòng mỗi order_id.
- Join một đơn có ba dòng hàng tạo ba dòng kết hợp.

Nếu Net Revenue cấp đơn được cộng sau join mà không có biện pháp xử lý fanout đúng, giá trị đơn có thể bị lặp. Kiểm thử cần xác nhận:

- Khóa primary key thực sự duy nhất.
- Relationship one-to-one, one-to-many hoặc many-to-one đúng dữ liệu.
- Số đơn distinct trước và sau join phù hợp.
- Tổng measure ở grain đơn không bị nhân.
- Tổng measure ở grain dòng hàng vẫn khớp nguồn chi tiết.
- Không có hàng bị nhân hoặc mất do join key NULL/không khớp.

Không chỉ kiểm tra số dòng sau join. Cần so cả tổng, distinct key và phân bố theo nhóm.

## 13. Lưu bằng chứng xác nhận số liệu

Bằng chứng phải giúp người khác hiểu test nào đã chạy, chạy trên dữ liệu nào, bằng phiên bản nào, kết quả ra sao và ai đã xác nhận.

### 13.1. Thành phần của một bộ bằng chứng

| Thành phần | Nội dung cần lưu |
|---|---|
| Run ID | Mã lần chạy duy nhất |
| Test suite version | Phiên bản bộ kiểm thử |
| Commit/build | Commit ID hoặc phiên bản model/report |
| Environment | Dev, staging hoặc production |
| Data snapshot | Ngày snapshot, batch ID hoặc watermark |
| Metric definition | Phiên bản hợp đồng KPI |
| Query/config | SQL, filter, parameter và cấu hình liên quan |
| Expected result | Giá trị kỳ vọng và nguồn phê duyệt |
| Actual result | Kết quả chạy thực tế |
| Delta/tolerance | Sai lệch và ngưỡng chấp nhận |
| Evidence | CSV, query result, log, screenshot có ngữ cảnh |
| Owner/reviewer | Người thực hiện và người xác nhận |
| Decision | PASS, FAIL, WAIVED hoặc BLOCKED |
| Timestamp | Thời điểm chạy và thời điểm phê duyệt |

### 13.2. Cấu trúc thư mục gợi ý

~~~text
report-validation/
  2026-01-release-014/
    manifest.yml
    test-cases.csv
    results.csv
    queries/
      net-revenue.sql
      order-count.sql
    evidence/
      revenue-by-region.csv
      dashboard-date-filter.png
      refresh-log.txt
    approvals/
      finance-signoff.md
~~~

Đây là cấu trúc gợi ý; tổ chức có thể lưu trong hệ thống quản lý kiểm thử, kho artifact hoặc thư mục có quyền truy cập phù hợp. Không lưu dữ liệu khách hàng nhạy cảm hoặc thông tin xác thực trong bằng chứng nếu không cần thiết.

### 13.3. Manifest cho lần chạy

~~~yaml
run_id: 2026-01-release-014
environment: staging
commit: abc1234
data_snapshot: 2026-02-01T02:00:00Z
test_suite: report-validation-v3
metric_contract: revenue-kpi-v2
report: sales-overview
date_range:
  from: 2026-01-01
  to_exclusive: 2026-02-01
timezone: Asia/Ho_Chi_Minh
owner: data-qa
reviewer: finance
decision: PASS
~~~

Giá trị trong manifest chỉ là ví dụ. Commit, snapshot, timezone, owner và reviewer phải phản ánh lần chạy thực tế. Không sao chép manifest cũ rồi quên cập nhật run ID hoặc snapshot.

## 14. Bằng chứng cho dashboard và spreadsheet

SQL result là bằng chứng tốt cho phép tính dữ liệu nhưng chưa đủ để xác nhận trải nghiệm báo cáo. Cần lưu bằng chứng ở đúng lớp:

| Lớp | Bằng chứng phù hợp |
|---|---|
| Nguồn/warehouse | SQL, query result, snapshot ID |
| Transformation | Run log, row count, test result |
| Semantic model | Model version, metric definition, generated SQL |
| Dashboard | Screenshot có filter/date range, export dữ liệu chart, cấu hình chart |
| Spreadsheet | File/version, sheet/range, formula, kết quả đối soát |
| Refresh | Refresh history, thời điểm bắt đầu/kết thúc, trạng thái |
| Quyền | Tài khoản/role test, phạm vi kỳ vọng và kết quả truy cập |
| Nghiệp vụ | Biên bản hoặc sign-off của metric owner |

Screenshot phải có ngữ cảnh: tên report, kỳ ngày, filter đang chọn, thời điểm chụp và môi trường. Screenshot không thay thế query result khi cần chứng minh tính đúng của số liệu.

## 15. Phân loại lỗi và cổng phát hành

Không phải mọi test fail đều có cùng mức độ nghiêm trọng. Phân loại theo tác động lên quyết định, phạm vi dữ liệu và khả năng khắc phục:

| Mức độ | Ví dụ | Hành động |
|---|---|---|
| Critical | Rò rỉ dữ liệu, doanh thu sai nghiêm trọng, mất dữ liệu toàn báo cáo | Dừng phát hành, xử lý ngay |
| High | KPI chính sai, filter ngày/kênh áp dụng sai, join nhân doanh thu | Không phát hành cho đến khi sửa và retest |
| Medium | Một phân khúc hoặc chart phụ sai, có workaround rõ | Owner đánh giá, ghi nhận và phê duyệt xử lý |
| Low | Lỗi label, căn lề hoặc định dạng không làm đổi nghĩa | Ghi backlog hoặc sửa theo kế hoạch |

Quy tắc release gate gợi ý:

- Không có lỗi Critical hoặc High đang mở.
- Tất cả KPI trọng yếu có test PASS.
- Sai lệch ngoài tolerance có giải thích và phê duyệt chính thức.
- Data freshness đáp ứng SLA.
- Quyền truy cập được kiểm thử.
- Bằng chứng và sign-off được lưu.

Không tự chuyển FAIL thành PASS bằng cách tăng tolerance hoặc sửa expected result khi chưa có phê duyệt.

## 16. Khi nào cần chạy lại kiểm thử hồi quy?

Chạy test phù hợp khi có thay đổi ở:

- Schema hoặc nguồn dữ liệu.
- Logic ETL/ELT, SQL, Power Query hoặc Apps Script.
- Grain, primary key, join hoặc relationship.
- Định nghĩa KPI, filter hoặc date dimension.
- LookML, DAX, calculated field hoặc công thức spreadsheet.
- Dashboard, chart, control hoặc blend.
- Quyền truy cập, user attribute hoặc RLS.
- Lịch refresh, connector, gateway hoặc credential.

### 16.1. Chọn phạm vi retest

Phân tích tác động theo chuỗi phụ thuộc:

1. Xác định đối tượng thay đổi.
2. Tìm bảng, view, measure và report phụ thuộc.
3. Xác định KPI và người dùng chịu ảnh hưởng.
4. Chạy unit test ở thành phần đổi.
5. Chạy integration test qua các lớp liên quan.
6. Chạy regression test cho KPI/report trọng yếu.
7. Chạy access test nếu thay đổi có thể ảnh hưởng phạm vi dữ liệu.

Một thay đổi label có thể chỉ cần report/UI test; thay đổi relationship hoặc quyền cần phạm vi kiểm thử rộng hơn.

## 17. Bài tập thực hành

Một báo cáo bán hàng dùng quy tắc:

- Chỉ tính đơn PAID.
- Net Revenue = Gross - Discount - Return.
- Order Count = số order_id duy nhất.
- AOV = Net Revenue / Order Count.
- Ngày lọc là accounting_date trong tháng 01/2026.

Dữ liệu:

| order_id | org_unit | status | gross | discount | return |
|---|---|---|---:|---:|---:|
| X01 | NORTH | PAID | 800.000 | 80.000 | 20.000 |
| X02 | NORTH | PAID | 400.000 | 40.000 | 0 |
| X03 | SOUTH | PAID | 1.500.000 | 150.000 | 50.000 |
| X04 | SOUTH | CANCELLED | 600.000 | 0 | 0 |

Yêu cầu:

1. Tính Net Revenue kỳ vọng cho từng đơn.
2. Tính tổng Net Revenue, Order Count và AOV.
3. Tính Net Revenue theo NORTH và SOUTH.
4. Nêu ít nhất năm data quality test trước khi tính KPI.
5. Viết SQL đối soát tổng doanh thu.
6. Nêu expected result nếu logic vô tình tính cả đơn CANCELLED.
7. Đề xuất tolerance cho doanh thu, số đơn và AOV; giải thích cơ sở.
8. Lập manifest cho một lần chạy staging.
9. Nêu bằng chứng cần lưu để Finance xác nhận.
10. Phân loại mức độ lỗi nếu dashboard hiển thị doanh thu cao hơn nguồn 600.000.

### Đáp án tự đối chiếu

| Order | Net Revenue | Tính vào KPI? |
|---|---:|---|
| X01 | 700.000 | Có |
| X02 | 360.000 | Có |
| X03 | 1.300.000 | Có |
| X04 | 600.000 | Không |

Kết quả kỳ vọng:

- Net Revenue = 700.000 + 360.000 + 1.300.000 = 2.360.000 VND.
- Order Count = 3.
- AOV = 2.360.000 / 3 = 786.666,67 VND/đơn (giá trị gốc; hiển thị có thể làm tròn theo quy ước).
- NORTH = 1.060.000 VND.
- SOUTH = 1.300.000 VND.
- Nếu tính nhầm CANCELLED, Net Revenue tăng lên 2.960.000 VND, lệch 600.000 VND.

Với fixture cố định, có thể yêu cầu khớp chính xác số đơn và tổng VND nguyên. AOV được so sánh ở độ chính xác gốc hoặc theo tolerance đã thống nhất; không chỉ so chuỗi hiển thị đã làm tròn. Dashboard cao hơn nguồn đúng 600.000 VND có thể là lỗi High hoặc Critical tùy báo cáo và quyết định bị ảnh hưởng; cần điều tra nguyên nhân trước khi phân loại cuối.

## 18. Checklist và ghi nhớ

- [ ] Mỗi KPI có hợp đồng định nghĩa, grain, filter, đơn vị và owner.
- [ ] Có golden fixture và expected result được tính độc lập.
- [ ] Baseline gắn với phiên bản dữ liệu, model và báo cáo.
- [ ] Có test cho khóa, NULL, duplicate, miền giá trị và freshness.
- [ ] Có test cho công thức, filter, join, grain và fanout.
- [ ] Có test tổng, theo ngày, theo phân khúc và theo date range.
- [ ] Tỷ lệ được tính lại từ tổng tử số/mẫu số.
- [ ] Tolerance được định nghĩa theo từng KPI.
- [ ] Actual, expected, delta và kết luận được lưu.
- [ ] Bằng chứng có run ID, commit, snapshot, query và filter.
- [ ] Screenshot có tên report, kỳ ngày, filter và thời điểm.
- [ ] Quyền truy cập được kiểm thử với tài khoản đại diện.
- [ ] Lỗi được phân loại và có owner xử lý.
- [ ] Không phát hành khi còn lỗi Critical/High chưa xử lý.
- [ ] Baseline chỉ được cập nhật sau phê duyệt.

Kiểm thử hồi quy giúp xác nhận thay đổi dữ liệu và báo cáo không làm sai các kết quả đã được phê duyệt. Hãy bắt đầu từ hợp đồng KPI, tạo golden fixture, xác định expected result và kiểm tra lần lượt nguồn, biến đổi, mô hình, dashboard, quyền và refresh. Lưu bằng chứng có thể tái lập gồm phiên bản, snapshot, truy vấn, filter, expected/actual, sai lệch và sign-off. Chỉ phát hành khi các kiểm tra trọng yếu đạt, sai lệch được giải thích và người có trách nhiệm đã xác nhận.
