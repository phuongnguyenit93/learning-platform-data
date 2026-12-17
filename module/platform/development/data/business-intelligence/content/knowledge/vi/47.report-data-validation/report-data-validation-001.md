# Xây dựng kế hoạch kiểm thử từ nguồn đến báo cáo cuối

> **Chương:** Kiểm tra số liệu  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một dashboard có thể hiển thị đẹp, tải nhanh và vẫn đưa ra quyết định sai nếu nguồn bị thiếu dòng, phép nối nhân bản đơn hàng, KPI được định nghĩa không nhất quán hoặc bộ lọc loại nhầm dữ liệu. Vì vậy, kiểm thử báo cáo BI cần theo dấu dữ liệu từ nguồn ban đầu qua các bước tải, làm sạch, biến đổi, mô hình ngữ nghĩa, biểu đồ và lần phân phối cuối cùng.

Bài này hướng dẫn xây dựng một kế hoạch kiểm thử có thể thực thi và lưu bằng chứng. Bạn sẽ xác định hợp đồng chỉ số, tạo bộ dữ liệu chuẩn, lập ma trận kiểm thử theo từng tầng, đối chiếu bằng SQL, kiểm tra quyền truy cập và đặt tiêu chí chấp nhận trước khi phát hành báo cáo.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định phạm vi, mục tiêu, rủi ro và người chịu trách nhiệm kiểm thử báo cáo.
2. Viết định nghĩa KPI đủ rõ để người khác tính lại độc lập.
3. Chuẩn bị dữ liệu mẫu có kết quả kỳ vọng và các tình huống biên.
4. Lập kế hoạch kiểm thử từ nguồn, staging, biến đổi, mô hình đến báo cáo.
5. Kiểm tra tính đầy đủ, hợp lệ, duy nhất, nhất quán và kịp thời của dữ liệu.
6. Đối chiếu tổng số, số dòng, số đơn, doanh thu và tỷ lệ qua từng tầng.
7. Phát hiện lỗi grain, join, fanout, null, timezone và filter.
8. Kiểm thử công thức KPI, bộ lọc, phân quyền theo hàng và lịch refresh.
9. Phân loại lỗi, lưu bằng chứng và quyết định điều kiện phát hành.
10. Tổ chức kiểm thử hồi quy sau khi thay đổi nguồn, LookML, DAX, Power Query hoặc dashboard.

## 2. Kế hoạch kiểm thử bắt đầu từ quyết định cần hỗ trợ

Trước khi viết test case, xác định báo cáo phục vụ quyết định nào. Ví dụ, dashboard Sales Performance hỗ trợ quản lý theo dõi doanh thu đã thanh toán theo tháng và khu vực để đánh giá kết quả kinh doanh.

Một kế hoạch kiểm thử tối thiểu phải trả lời:

| Câu hỏi | Ví dụ |
|---|---|
| Báo cáo nào được kiểm thử? | Sales Performance |
| Người dùng chính là ai? | Giám đốc kinh doanh, quản lý khu vực |
| Quyết định được hỗ trợ? | Đánh giá doanh thu và hiệu quả theo khu vực |
| KPI quan trọng? | Paid Revenue, Paid Orders, Average Order Value |
| Nguồn dữ liệu nào? | Orders, Customers, Order Items |
| Phạm vi thời gian? | Tháng 01–03/2026 |
| Nhịp cập nhật? | Hằng ngày lúc 07:00 ICT |
| Ai chịu trách nhiệm dữ liệu? | Data owner / BI owner |
| Điều kiện phát hành? | Đạt đối soát, phân quyền, refresh và UAT |

Không bắt đầu bằng câu hỏi “dashboard có chạy không?”. Hãy bắt đầu bằng câu hỏi “con số nào có thể làm người dùng đưa ra quyết định sai nếu bị tính hoặc hiển thị sai?”.

## 3. Viết hợp đồng chỉ số trước khi kiểm thử

Mỗi KPI cần có định nghĩa, đơn vị, grain, phạm vi, cách xử lý dữ liệu thiếu và ví dụ tính.

Ví dụ hợp đồng chỉ số:

| KPI | Định nghĩa | Công thức | Đơn vị |
|---|---|---|---|
| Total Orders | Số đơn duy nhất trong phạm vi thời gian, mọi trạng thái | COUNT DISTINCT order_id | Đơn |
| Paid Orders | Số đơn có status = paid | COUNT DISTINCT order_id với status = paid | Đơn |
| Paid Revenue | Tổng giá trị đơn đã thanh toán | SUM(order_total) với status = paid | Nghìn VND |
| Average Order Value | Giá trị trung bình mỗi đơn đã thanh toán | Paid Revenue / Paid Orders | Nghìn VND/đơn |
| Cancellation Rate | Tỷ lệ đơn bị hủy trên tổng đơn | Cancelled Orders / Total Orders | % |

Quy tắc của ví dụ:

- Paid Revenue chỉ tính đơn có trạng thái paid.
- Pending và cancelled không được cộng vào Paid Revenue.
- Total Orders vẫn đếm cả ba trạng thái.
- AOV chỉ chia cho số đơn đã thanh toán.
- Nếu Paid Orders bằng 0, AOV trả null hoặc “N/A” theo quy ước báo cáo, không tự thay mẫu số bằng 1.
- Các phép tính thực hiện ở đơn vị nghìn VND; chỉ làm tròn ở lớp trình bày.

Ghi rõ ngày nghiệp vụ, timezone, quy tắc ghi nhận đơn và cách xử lý đơn hoàn tiền. Nếu doanh nghiệp có trạng thái refunded, partial payment hoặc nhiều lần thanh toán, cần bổ sung định nghĩa trước khi mở rộng bộ test.

## 4. Bộ dữ liệu kiểm thử có thể đối soát độc lập

Dùng ba bảng nhỏ để mọi kết quả có thể tính bằng tay và bằng SQL.

**orders** — một dòng cho một đơn hàng:

| order_id | customer_id | order_date | status | order_total |
|---|---|---|---|---:|
| 1001 | C01 | 2026-01-05 | paid | 100 |
| 1002 | C02 | 2026-01-11 | paid | 80 |
| 1003 | C01 | 2026-02-03 | pending | 200 |
| 1004 | C03 | 2026-02-18 | paid | 150 |
| 1005 | C02 | 2026-03-02 | paid | 90 |
| 1006 | C03 | 2026-03-20 | cancelled | 60 |

**customers** — một dòng cho một khách hàng:

| customer_id | region |
|---|---|
| C01 | North |
| C02 | South |
| C03 | North |

**order_items** — một dòng cho một dòng hàng:

| item_id | order_id | product | line_sales |
|---|---|---|---:|
| I001 | 1001 | A | 60 |
| I002 | 1001 | B | 40 |
| I003 | 1002 | A | 80 |
| I004 | 1003 | A | 120 |
| I005 | 1003 | B | 80 |
| I006 | 1004 | C | 150 |
| I007 | 1005 | B | 90 |
| I008 | 1006 | C | 60 |

Tất cả giá trị tiền trong bộ dữ liệu đều tính bằng nghìn VND.

### 4.1. Grain và quan hệ

| Bảng | Grain | Khóa chính | Quan hệ |
|---|---|---|---|
| orders | Một đơn hàng | order_id | Nhiều đơn có thể thuộc một customer |
| customers | Một khách hàng | customer_id | Một khách hàng có thể có nhiều đơn |
| order_items | Một dòng hàng | item_id | Một đơn có thể có nhiều dòng hàng |

Quan hệ nối:

- orders.customer_id → customers.customer_id: many-to-one.
- orders.order_id → order_items.order_id: one-to-many.

### 4.2. Kết quả chuẩn

| Phạm vi | Total Orders | Paid Orders | Paid Revenue |
|---|---:|---:|---:|
| North | 4 | 2 | 250 |
| South | 2 | 2 | 170 |
| Toàn bộ | 6 | 4 | 420 |

Các chỉ số tổng hợp:

- Total Orders = 6.
- Paid Orders = 4.
- Pending Orders = 1.
- Cancelled Orders = 1.
- Paid Revenue = 420 nghìn VND.
- Average Order Value = 420 / 4 = 105 nghìn VND/đơn.
- Cancellation Rate = 1 / 6 = 16,67%.
- Tổng order_total của mọi trạng thái = 680 nghìn VND.
- Tổng line_sales của 8 dòng hàng = 680 nghìn VND.

Paid Revenue theo tháng:

| Tháng | Paid Orders | Paid Revenue |
|---|---:|---:|
| 2026-01 | 2 | 180 |
| 2026-02 | 1 | 150 |
| 2026-03 | 1 | 90 |

Đây là bộ số chuẩn để kiểm tra các tầng phía sau. Không cộng Total Order Value (680) với Paid Revenue (420): chúng có phạm vi trạng thái khác nhau.

## 5. Phân chia kiểm thử theo luồng dữ liệu

Một báo cáo BI điển hình có thể được kiểm thử theo luồng:

~~~text
Nguồn nghiệp vụ
      |
      v
Kiểm tra nguồn và hợp đồng dữ liệu
      |
      v
Ingestion / Staging
      |
      v
Làm sạch và biến đổi
      |
      v
Mô hình dữ liệu / Semantic Layer
      |
      v
Measure, filter và logic báo cáo
      |
      v
Dashboard / Spreadsheet
      |
      v
Refresh, phân quyền và phân phối
      |
      v
Nghiệm thu và giám sát production
~~~

Không chờ đến dashboard mới kiểm tra. Nếu staging đã thiếu một đơn, các tầng sau có thể cùng hiển thị một con số sai nhưng nhất quán với nhau.

## 6. Các loại kiểm thử cần có trong kế hoạch

| Loại kiểm thử | Câu hỏi chính | Ví dụ |
|---|---|---|
| Unit test | Một phép biến đổi hoặc công thức có đúng không? | Chuẩn hóa status, tính Paid Revenue |
| Data quality test | Dữ liệu có đầy đủ, hợp lệ, duy nhất và nhất quán không? | Không trùng order_id |
| Integration test | Dữ liệu có đi đúng qua các bảng/tầng không? | Orders nối đúng Customers |
| Reconciliation test | Tổng nguồn và đích có khớp theo cùng phạm vi không? | Paid Revenue nguồn = mart |
| Semantic/model test | Grain, relationship và measure có đúng không? | Không nhân bản đơn khi join order_items |
| Report functional test | Dashboard có hiển thị và lọc đúng không? | Chọn North trả 250 Paid Revenue |
| Security test | Người dùng có chỉ thấy dữ liệu được phép không? | North manager không thấy South |
| Performance test | Thời gian phản hồi có đạt yêu cầu không? | Dashboard tải dưới ngưỡng đã thống nhất |
| Refresh test | Lịch cập nhật có hoàn tất và dữ liệu có mới không? | Last refreshed sau batch thành công |
| Regression test | Thay đổi mới có làm hỏng kết quả cũ không? | Đổi join không làm thay Paid Revenue |
| UAT | Người dùng nghiệp vụ xác nhận báo cáo dùng được không? | Quản lý ký nghiệm thu KPI |

Không nhất thiết chạy mọi loại test ở mọi thay đổi. Tuy nhiên, thay đổi định nghĩa KPI, join, quyền truy cập hoặc lịch refresh phải kích hoạt các kiểm thử liên quan.

## 7. Kiểm thử tầng nguồn: completeness, validity và uniqueness

Tại nguồn, xác minh dữ liệu thực sự được ghi nhận đúng trước khi ETL/ELT xử lý.

### 7.1. Completeness — tính đầy đủ

- Có đủ các ngày hoặc kỳ cần báo cáo không?
- Có thiếu file, partition hoặc batch không?
- Các cột bắt buộc có null không?
- Có nguồn nào chưa đến thời điểm chốt dữ liệu không?

Với dữ liệu mẫu, kỳ kiểm thử phải có đủ 6 đơn, 3 khách hàng và 8 dòng hàng.

### 7.2. Validity — tính hợp lệ

- status chỉ nhận paid, pending, cancelled theo hợp đồng.
- order_total không âm.
- order_date đúng kiểu Date/Timestamp.
- customer_id và order_id đúng định dạng.
- line_sales không âm nếu nghiệp vụ không cho phép điều chỉnh âm.

### 7.3. Uniqueness — tính duy nhất

- orders.order_id không trùng.
- customers.customer_id không trùng.
- order_items.item_id không trùng.

### 7.4. Referential integrity — toàn vẹn tham chiếu

- Mọi orders.customer_id phải tồn tại trong customers.
- Mọi order_items.order_id phải tồn tại trong orders.
- Một order không bị gán nhầm sang khách hàng khác.

## 8. Kiểm thử ingestion và staging

Sau khi nạp dữ liệu vào staging, kiểm tra:

1. Số dòng nạp vào bằng số dòng nguồn trong cùng batch.
2. Không có batch bị bỏ qua hoặc nạp lặp.
3. Watermark hoặc thời điểm cập nhật cuối được ghi nhận.
4. Kiểu dữ liệu không bị chuyển sai, ví dụ order_id thành số thực hoặc ngày thành chuỗi không chuẩn.
5. Các bản ghi bị loại có lý do và có thể truy vết.
6. Retry không tạo bản ghi trùng.
7. Incremental load có xử lý bản ghi cập nhật/xóa theo thiết kế.

Ví dụ bảng kiểm soát:

| Bảng | Số dòng nguồn | Số dòng staging kỳ vọng | Khác biệt |
|---|---:|---:|---:|
| orders | 6 | 6 | 0 |
| customers | 3 | 3 | 0 |
| order_items | 8 | 8 | 0 |

Nếu số dòng khác nhau, không tự động kết luận ETL lỗi. Có thể nguồn có filter hợp lệ hoặc staging loại bản ghi theo quy tắc. Khi đó phải có số lượng và lý do từng loại bản ghi bị loại, cùng đối soát tổng theo phạm vi tương ứng.

## 9. Kiểm thử biến đổi và quy tắc làm sạch

Kiểm tra mỗi quy tắc biến đổi bằng dữ liệu trước và sau:

| Quy tắc | Dữ liệu đầu vào | Kết quả kỳ vọng |
|---|---|---|
| Chuẩn hóa status | PAID, paid, Paid | paid nếu quy ước không phân biệt hoa/thường |
| Chuẩn hóa ngày | Timestamp có timezone | Ngày nghiệp vụ đúng timezone quy định |
| Chuẩn hóa Region | north, NORTH, North | North |
| Xử lý customer_id rỗng | Null hoặc chuỗi rỗng | Gắn cờ lỗi hoặc đưa quarantine theo quy tắc |
| Loại bản ghi trùng | Hai bản ghi cùng order_id | Chọn bản ghi hợp lệ theo quy tắc dedup đã phê duyệt |
| Chuẩn hóa tiền | Decimal hoặc chuỗi số | Kiểu decimal, đúng scale |

Không xóa null, duplicate hoặc outlier chỉ để dashboard đẹp hơn. Trước khi làm sạch, xác định ý nghĩa nghiệp vụ và lưu lại số lượng bản ghi bị thay đổi, loại bỏ hoặc đưa vào quarantine.

Với incremental load, kiểm thử ít nhất ba trường hợp: bản ghi mới, bản ghi cũ được cập nhật và bản ghi nguồn bị xóa/đánh dấu hủy. Nếu pipeline chỉ append mà không xử lý cập nhật, trạng thái hoặc doanh thu có thể sai dù row count tăng đều.

## 10. Kiểm thử bằng SQL tại nguồn và tầng đích

Các câu SQL dưới đây dùng cú pháp phổ biến. Có thể cần điều chỉnh tên schema, kiểu dữ liệu hoặc hàm ngày theo database.

### 10.1. Kiểm tra số dòng và tổng cơ bản

~~~sql
SELECT
  COUNT(*) AS row_count,
  COUNT(DISTINCT order_id) AS distinct_orders,
  SUM(order_total) AS all_status_order_value,
  SUM(CASE WHEN status = 'paid' THEN 1 ELSE 0 END) AS paid_orders,
  SUM(CASE WHEN status = 'paid' THEN order_total ELSE 0 END) AS paid_revenue
FROM orders;
~~~

Kết quả kỳ vọng:

| row_count | distinct_orders | all_status_order_value | paid_orders | paid_revenue |
|---:|---:|---:|---:|---:|
| 6 | 6 | 680 | 4 | 420 |

### 10.2. Tìm khóa đơn hàng bị trùng

~~~sql
SELECT order_id, COUNT(*) AS occurrences
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Kết quả kỳ vọng: không có dòng.

### 10.3. Tìm khóa khách hàng không tồn tại

~~~sql
SELECT o.order_id, o.customer_id
FROM orders o
LEFT JOIN customers c
  ON o.customer_id = c.customer_id
WHERE c.customer_id IS NULL;
~~~

Kết quả kỳ vọng: không có dòng.

### 10.4. Đối chiếu giá trị đơn với tổng dòng hàng

~~~sql
SELECT
  o.order_id,
  o.order_total,
  SUM(i.line_sales) AS item_total
FROM orders o
LEFT JOIN order_items i
  ON o.order_id = i.order_id
GROUP BY o.order_id, o.order_total
HAVING COUNT(i.item_id) = 0
    OR COALESCE(o.order_total, 0) <> COALESCE(SUM(i.line_sales), 0);
~~~

Kết quả kỳ vọng: không có dòng trong bộ dữ liệu mẫu. Với nguồn thực có thể có phí giao hàng, giảm giá, thuế hoặc điều chỉnh, hãy đưa các thành phần đó vào công thức đối soát trước khi yêu cầu bằng nhau tuyệt đối.

### 10.5. Kiểm tra quan hệ dòng hàng không có đơn

~~~sql
SELECT i.item_id, i.order_id
FROM order_items i
LEFT JOIN orders o
  ON i.order_id = o.order_id
WHERE o.order_id IS NULL;
~~~

Kết quả kỳ vọng: không có dòng.

### 10.6. Tìm trường bắt buộc bị null

~~~sql
SELECT order_id
FROM orders
WHERE order_id IS NULL
   OR customer_id IS NULL
   OR order_date IS NULL
   OR status IS NULL
   OR order_total IS NULL;
~~~

Kết quả kỳ vọng: không có dòng nếu tất cả trường trên được định nghĩa là bắt buộc.

### 10.7. Tìm trạng thái ngoài danh mục hoặc giá trị tiền âm

~~~sql
SELECT order_id, status, order_total
FROM orders
WHERE status NOT IN ('paid', 'pending', 'cancelled')
   OR order_total < 0;
~~~

Kết quả kỳ vọng: không có dòng. Nếu nguồn có trạng thái mới hoặc điều chỉnh âm hợp lệ, cập nhật hợp đồng dữ liệu và quy tắc kiểm thử trước khi thay đổi danh mục.

## 11. Kiểm thử grain, join và fanout trong mô hình dữ liệu

Grain là cấp độ đại diện của một dòng trong bảng hoặc một mark trong báo cáo. Khi nối bảng khác grain, số dòng trung gian có thể tăng.

Trong ví dụ:

- orders có 6 dòng, mỗi dòng là một đơn.
- order_items có 8 dòng, mỗi dòng là một dòng hàng.
- O-1001 có hai dòng hàng.
- O-1003 có hai dòng hàng.

Nếu nối orders với order_items rồi tính SUM(orders.order_total) trực tiếp, tổng có thể bị nhân bản. Với bộ dữ liệu mẫu:

- Tổng order_total đúng = 680.
- Tổng order_total sau join ngây thơ = 980.
- Tổng line_sales đúng = 680.

Kiểm thử mô hình:

1. Xác nhận khóa chính từng bảng là duy nhất.
2. Kiểm tra cardinality khai báo trong mô hình.
3. Đối chiếu số đơn trước và sau join bằng COUNT DISTINCT order_id.
4. Đối chiếu measure ở grain đơn và grain dòng hàng riêng biệt.
5. Kiểm tra symmetric aggregates hoặc pre-aggregation nếu nền tảng có hỗ trợ.
6. Kiểm tra các dimension mới có làm thay đổi grain kết quả ngoài ý muốn không.

Không dùng SUM(DISTINCT order_total) như cách chữa chung cho fanout. Hai đơn hàng khác nhau có thể có cùng giá trị, và phép SUM DISTINCT khi đó sẽ loại mất một đơn hợp lệ. Cần bảo vệ measure theo khóa thực thể hoặc tổng hợp ở đúng grain.

## 12. Kiểm thử semantic layer và công thức KPI

Kiểm tra lớp ngữ nghĩa trong Power BI, Tableau, Looker hoặc công cụ tương đương:

- Measure dùng đúng aggregation.
- Dimension trỏ đúng trường và cấp thời gian.
- Relationship và filter direction không tạo đường lọc ngoài ý muốn.
- KPI có cùng định nghĩa giữa các workbook/dashboard.
- Null, zero và giá trị không áp dụng được xử lý rõ ràng.
- Currency, decimal scale và rounding nhất quán.
- Filter bắt buộc và access filter được áp dụng đúng.

Ví dụ công thức logic:

~~~sql
SUM(CASE
      WHEN status = 'paid' THEN order_total
      ELSE 0
    END)
~~~

Paid Revenue phải bằng 420 trên bộ dữ liệu mẫu. Nếu measure trả 680, có khả năng status filter chưa được áp dụng hoặc báo cáo đang hiển thị Total Order Value thay cho Paid Revenue.

Average Order Value phải bằng 105:

~~~sql
paid_revenue / NULLIF(paid_orders, 0)
~~~

NULLIF tránh chia cho 0. Trong semantic layer, có thể dùng measure riêng cho Paid Revenue và Paid Orders, sau đó tạo ratio theo quy tắc của nền tảng. Kiểm tra ratio ở tổng toàn bộ và từng nhóm; không lấy trung bình cộng AOV của các khu vực nếu cần AOV toàn công ty.

## 13. Kiểm thử đối soát xuyên tầng

Đối soát phải dùng cùng khoảng thời gian, timezone, trạng thái, đơn vị tiền và điều kiện loại trừ.

Ma trận tổng kiểm tra:

| Chỉ số | Source | Staging | Mart | Dashboard |
|---|---:|---:|---:|---:|
| Total Orders | 6 | 6 | 6 | 6 |
| Paid Orders | 4 | 4 | 4 | 4 |
| Paid Revenue | 420 | 420 | 420 | 420 |
| All-status Order Value | 680 | 680 | 680 | 680 |
| Order Items rows | 8 | 8 | 8 | Không nhất thiết hiển thị |

Khi đối chiếu:

1. Chốt một thời điểm snapshot hoặc watermark.
2. Dùng cùng filter ngày và trạng thái.
3. So sánh count, sum và distinct count.
4. So sánh theo từng Region và Month, không chỉ tổng toàn bộ.
5. Nếu có sai lệch, tìm tầng đầu tiên mà số liệu bắt đầu khác.
6. Ghi lại chênh lệch tuyệt đối và tỷ lệ chênh lệch.

Công thức:

\[
\text{Chênh lệch tuyệt đối} = \text{Giá trị đích} - \text{Giá trị nguồn}
\]

\[
\text{Tỷ lệ chênh lệch} =
\frac{\text{Giá trị đích} - \text{Giá trị nguồn}}
{\text{Giá trị nguồn}} \times 100\%
\]

Nếu giá trị nguồn bằng 0, không tính tỷ lệ bằng cách chia cho 0; báo cáo chênh lệch tuyệt đối và trạng thái riêng.

Đối với tiền tệ, thống nhất tolerance. Ví dụ, nếu nguồn và đích lưu decimal chính xác, yêu cầu chênh lệch bằng 0. Nếu có quy đổi tỷ giá hoặc làm tròn, quy định tolerance theo đơn vị nhỏ nhất được nghiệp vụ chấp nhận và ghi rõ tại hợp đồng KPI.

## 14. Kiểm thử dashboard và spreadsheet

Kiểm tra giao diện bằng cùng bộ dữ liệu chuẩn:

### 14.1. Giá trị và nhãn

- KPI card hiển thị Paid Revenue = 420.
- Paid Orders = 4.
- AOV = 105.
- Cancellation Rate = 16,67%.
- Đơn vị hiển thị là nghìn VND, không phải VND hoặc triệu VND.
- Tiêu đề thể hiện rõ trạng thái đơn và khoảng thời gian.
- Không dùng nhãn “Doanh thu” chung nếu chỉ số thực tế là Paid Revenue.

### 14.2. Bộ lọc và tương tác

- Chọn North → Paid Revenue = 250.
- Chọn South → Paid Revenue = 170.
- Chọn tháng 01/2026 → Paid Revenue = 180.
- Chọn tháng 02/2026 → Paid Revenue = 150.
- Chọn tháng 03/2026 → Paid Revenue = 90.
- Bỏ bộ lọc Region → tổng Paid Revenue = 420.
- Kết hợp Region và Month → kết quả đúng giao của hai điều kiện.

### 14.3. Trình bày và khả năng đọc

- Không cắt mất đơn vị, chú giải hoặc nhãn trục.
- Định dạng số và phần trăm thống nhất.
- Null và zero hiển thị khác nhau khi ý nghĩa nghiệp vụ khác nhau.
- Tooltip dùng cùng KPI definition với KPI card.
- Drill-through không làm đổi phạm vi dữ liệu trái với filter.
- Export CSV/XLSX/PDF giữ đúng filter và đơn vị đã chọn.

## 15. Kiểm thử bảo mật và phân quyền theo hàng

Nếu báo cáo phân quyền theo Region, kiểm thử cả người được phép và người không được phép:

| Vai trò thử | Dữ liệu được phép | Kết quả mong đợi |
|---|---|---|
| BI Admin | North và South | Paid Revenue = 420 |
| North Manager | North | Paid Revenue = 250 |
| South Manager | South | Paid Revenue = 170 |
| User không thuộc nhóm | Không có quyền | Không mở được báo cáo hoặc không thấy dữ liệu |

Kiểm tra:

1. Người dùng không thể xóa filter giao diện để xem vùng khác.
2. Drill-through và export không vượt phạm vi quyền.
3. Download underlying/full data tuân theo quyền đã duyệt.
4. Scheduled delivery không gửi dữ liệu toàn công ty cho người nhận chỉ được xem một vùng.
5. Access filter ở semantic layer được kiểm tra bằng tài khoản thực.
6. Quyền kế thừa từ nhóm và quyền cá nhân không tạo đường truy cập ngoài dự kiến.

Không coi một bộ lọc ẩn hoặc filter mặc định là cơ chế bảo mật. Ranh giới dữ liệu phải được thực thi ở semantic layer, database hoặc cơ chế row-level security phù hợp.

Với Power BI Service, RLS áp dụng cho người dùng có workspace role Viewer. Thành viên workspace có role Admin, Member hoặc Contributor có quyền chỉnh sửa semantic model và không bị giới hạn theo cách người xem thông thường. Vì vậy, hãy thử bằng tài khoản Viewer thực tế; không chỉ dùng một tài khoản có quyền quản trị để kết luận RLS đã bảo vệ người tiêu thụ báo cáo.

## 16. Kiểm thử refresh, freshness và phân phối

Một báo cáo đúng tại thời điểm phát triển vẫn có thể sai khi refresh production:

- Refresh thất bại nhưng dashboard vẫn hiển thị dữ liệu cũ.
- Incremental load bỏ sót bản ghi cập nhật.
- Timezone khiến đơn thuộc ngày khác.
- Lịch gửi chạy trước khi pipeline hoàn tất.
- Cache chưa được invalidated.
- Credentials hết hạn.

Các phép kiểm tra:

| Kiểm tra | Điều kiện chấp nhận |
|---|---|
| Refresh status | Thành công |
| Last refreshed | Hiển thị đúng thời điểm và timezone |
| Data watermark | Không cũ hơn SLA đã thống nhất |
| Row count | Khớp nguồn trong cùng snapshot |
| Control totals | Paid Revenue và Paid Orders khớp |
| Delivery | Người nhận nhận đúng định dạng và phạm vi dữ liệu |
| Failure alert | Có cảnh báo khi refresh hoặc delivery thất bại |

Nếu dữ liệu phải hoàn tất trước 07:00 ICT, không đặt lịch gửi cứng lúc 07:00 mà chưa kiểm tra thời gian pipeline. Có thể dùng dependency/datamart trigger hoặc buffer phù hợp với kiến trúc để tránh gửi dữ liệu chưa hoàn tất.

## 17. Kiểm thử hiệu năng và khả năng vận hành

Đặt ngưỡng trước khi kiểm thử, ví dụ:

- Dashboard tổng quan tải trong tối đa 5 giây ở điều kiện tải chuẩn.
- Bộ lọc khu vực phản hồi trong tối đa 3 giây.
- Refresh hoàn tất trước thời điểm SLA.
- Truy vấn không quét dữ liệu vượt ngân sách đã thống nhất.

Đây chỉ là ngưỡng minh họa. Ngưỡng thực tế cần dựa trên số người dùng đồng thời, dung lượng dữ liệu, năng lực database, kiến trúc cache và mục tiêu dịch vụ.

Kiểm thử:

1. Ghi thời gian chạy truy vấn và thời gian render dashboard.
2. Chạy với filter hẹp và rộng.
3. Chạy trong giờ cao điểm hoặc tải đồng thời dự kiến.
4. Theo dõi query plan, scan bytes, memory và timeout.
5. So sánh trước/sau khi thêm join, dimension hoặc calculated field.
6. Ghi nhận điểm nghẽn ở nguồn, pipeline, semantic layer hay giao diện.

## 18. Ma trận test case và cách ưu tiên

Mẫu ma trận kiểm thử:

| ID | Tầng | Điều kiện đầu vào | Thao tác | Kết quả kỳ vọng | Mức độ |
|---|---|---|---|---|---|
| SRC-01 | Source | orders mẫu | Kiểm tra order_id | 6 khóa duy nhất | P1 |
| SRC-02 | Source | customers mẫu | Kiểm tra customer_id | 3 khóa duy nhất | P1 |
| ING-01 | Staging | Batch mẫu | So row count | 6/3/8 dòng | P1 |
| TRF-01 | Transform | orders mẫu | Tính Paid Revenue | 420 | P1 |
| MOD-01 | Model | Join orders-customers | Group by Region | North 250, South 170 paid revenue | P1 |
| MOD-02 | Model | Join orders-order_items | Kiểm tra fanout | Không nhân bản measure đơn | P0 |
| KPI-01 | Semantic | Paid Revenue và Paid Orders | Tính AOV | 105 | P1 |
| RPT-01 | Report | Không filter Region | Xem KPI card | Paid Revenue 420 | P1 |
| RPT-02 | Report | Filter North | Xem KPI card | Paid Revenue 250 | P1 |
| SEC-01 | Security | North Manager | Mở và export | Chỉ thấy North | P0 |
| REF-01 | Refresh | Batch mới | Chạy refresh | Watermark đạt SLA | P1 |
| UAT-01 | UAT | Dashboard hoàn chỉnh | Người dùng nghiệp vụ xác nhận | Ký duyệt | P1 |

Ưu tiên:

- **P0 — Critical:** có thể làm lộ dữ liệu, sai KPI trọng yếu hoặc gây quyết định sai nghiêm trọng. Không được phát hành khi còn lỗi P0.
- **P1 — High:** sai lệch chức năng hoặc dữ liệu đáng kể; phải sửa hoặc có phê duyệt ngoại lệ trước phát hành.
- **P2 — Medium:** ảnh hưởng nhỏ, có cách xử lý tạm thời và chủ sở hữu chấp nhận.
- **P3 — Low:** lỗi trình bày nhỏ, không ảnh hưởng ý nghĩa số liệu hoặc bảo mật.

Mỗi test case cần có người thực hiện, ngày chạy, phiên bản dữ liệu, kết quả thực tế, trạng thái Pass/Fail, bằng chứng và defect ID nếu thất bại.

## 19. Quy trình thực thi và quản lý lỗi

Một vòng kiểm thử có thể triển khai theo trình tự:

1. Chốt KPI contract, phạm vi và bộ dữ liệu kiểm thử.
2. Xác nhận nguồn và snapshot được dùng.
3. Chạy test source và ingestion.
4. Chạy test biến đổi, chất lượng và quan hệ dữ liệu.
5. Đối chiếu semantic layer và measure.
6. Kiểm thử dashboard, filter, export và quyền.
7. Kiểm thử refresh, lịch gửi và hiệu năng.
8. Ghi bằng chứng và tạo defect cho mọi kết quả Fail.
9. Sửa lỗi ở tầng đầu tiên gây sai lệch.
10. Chạy lại test thất bại và regression test liên quan.
11. Tổng hợp kết quả và xin phê duyệt phát hành.

Mẫu defect:

| Trường | Nội dung ví dụ |
|---|---|
| Defect ID | BI-VAL-001 |
| Tiêu đề | Paid Revenue bị cộng cả đơn pending |
| Môi trường | QA |
| KPI | Paid Revenue |
| Expected | 420 |
| Actual | 620 |
| Tầng phát sinh | Semantic measure |
| Mức độ | P1 |
| Bằng chứng | SQL, ảnh dashboard, query ID |
| Nguyên nhân | Measure thiếu điều kiện status = paid |
| Cách sửa | Cập nhật measure theo KPI contract |
| Regression | Kiểm tra lại Paid Revenue, AOV và breakdown Region/Month |

Không sửa số trên dashboard bằng cách ghi đè giá trị hoặc thêm filter tạm để che lỗi ở tầng nguồn. Sửa tại tầng đầu tiên có sai lệch, rồi kiểm thử lại các tầng phụ thuộc.

## 20. Tiêu chí nghiệm thu và quyết định phát hành

Chỉ phát hành khi các điều kiện phù hợp với phạm vi đã thống nhất:

- Không còn lỗi P0.
- Mọi KPI trọng yếu khớp hợp đồng chỉ số và kết quả đối soát.
- Không có sai lệch chưa giải thích giữa source, staging, mart và dashboard.
- Grain, join và fanout đã được kiểm tra.
- Filter và timezone hoạt động đúng.
- Quyền truy cập và row-level security đã được kiểm tra bằng tài khoản thực.
- Refresh, freshness và delivery đạt SLA.
- Hiệu năng đạt ngưỡng đã phê duyệt.
- Người dùng nghiệp vụ hoàn tất UAT.
- Có owner, tài liệu vận hành và phương án rollback.

Nếu có lỗi P1 hoặc P2 được chấp nhận tạm thời, phải ghi rõ ảnh hưởng, người phê duyệt, thời hạn khắc phục và biện pháp giảm rủi ro. Không tự coi một lỗi là được chấp nhận chỉ vì dashboard vẫn tải được.

## 21. Checklist hoàn chỉnh cho kế hoạch kiểm thử

- [ ] Đã xác định quyết định kinh doanh mà báo cáo hỗ trợ?
- [ ] Đã xác định người dùng, owner và phạm vi kiểm thử?
- [ ] Đã có KPI contract gồm công thức, grain, đơn vị và trạng thái?
- [ ] Đã có dữ liệu mẫu và kết quả kỳ vọng độc lập?
- [ ] Đã xác định snapshot, timezone và watermark?
- [ ] Đã kiểm tra completeness, validity, uniqueness và referential integrity?
- [ ] Đã kiểm tra ingestion, retry, incremental load và batch count?
- [ ] Đã kiểm tra quy tắc làm sạch và biến đổi?
- [ ] Đã xác minh primary key, relationship, join và fanout?
- [ ] Đã đối chiếu KPI tại semantic layer?
- [ ] Đã đối chiếu tổng nguồn, staging, mart và dashboard?
- [ ] Đã kiểm tra bộ lọc, drill, export và định dạng?
- [ ] Đã kiểm tra quyền theo hàng bằng tài khoản thực?
- [ ] Đã kiểm tra refresh, cache, delivery và cảnh báo lỗi?
- [ ] Đã kiểm tra hiệu năng theo tải dự kiến?
- [ ] Đã lưu test case, kết quả, bằng chứng và defect ID?
- [ ] Đã chạy regression sau khi sửa lỗi?
- [ ] Đã hoàn tất UAT và ghi nhận phê duyệt?
- [ ] Đã xác định điều kiện rollback và người vận hành?

**Ghi nhớ:** Một kế hoạch kiểm thử BI tốt xác định trước KPI đúng nghĩa là gì, dữ liệu chuẩn phải cho kết quả nào và tầng nào chịu trách nhiệm nếu sai lệch xuất hiện. Kiểm tra từ nguồn đến báo cáo, tìm tầng đầu tiên làm thay đổi con số, bảo vệ quyền dữ liệu và lưu bằng chứng để có thể lặp lại sau mỗi lần thay đổi.

**Tài liệu tham khảo chính thức:**

- [Add data tests to your DAG — dbt documentation](https://docs.getdbt.com/docs/build/data-tests)
- [Data tests — dbt documentation](https://docs.getdbt.com/reference/resource-properties/data-tests)
- [Power BI implementation planning: Validate content](https://learn.microsoft.com/power-bi/guidance/powerbi-implementation-planning-content-lifecycle-management-validate)
- [Row-level security (RLS) with Power BI](https://learn.microsoft.com/power-bi/service-admin-rls)
