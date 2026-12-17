# Kiểm tra mức tổng hợp trước khi phối dữ liệu để tránh nhân chi phí

Trong **Business Intelligence (BI)**, báo cáo lợi nhuận thường kết hợp dữ liệu doanh thu từ hệ thống bán hàng với dữ liệu chi phí từ kế toán hoặc vận hành. Hai nguồn có thể lưu dữ liệu ở mức chi tiết khác nhau: doanh thu có một dòng cho mỗi sản phẩm trong đơn hàng, còn chi phí có nhiều dòng cho từng khoản logistics, đóng gói hoặc dịch vụ. Nếu nối trực tiếp hai bảng ở mức chi tiết mà không kiểm tra grain, cùng một khoản doanh thu hoặc chi phí có thể bị lặp nhiều lần.

Trong **Looker Studio (trước đây là Google Data Studio)**, Data Blending cho phép kết hợp nhiều nguồn dữ liệu theo các trường khóa chung. Mỗi bảng trong blend có tập dimension và metric riêng; tổ hợp dimension được chọn quyết định mức tổng hợp của bảng trước khi kết hợp. Vì vậy, người thiết kế cần xác định grain đích, kiểm tra tính duy nhất của khóa nối và tổng hợp từng nguồn ở cùng mức phù hợp trước khi tính lợi nhuận.

Bài học thuộc chương **Data Studio (Looker Studio)** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là kiểm tra mức tổng hợp trước khi phối dữ liệu để tránh nhân chi phí, phát hiện quan hệ nhiều-nhiều, cấu hình blend an toàn và đối soát kết quả sau khi kết hợp.

Sau bài học, bạn có thể:

- Giải thích grain của nguồn doanh thu và nguồn chi phí.
- Nhận biết hiện tượng fanout khi nối hai nguồn có nhiều dòng trên cùng khóa.
- Chọn grain đích phù hợp cho báo cáo.
- Tổng hợp từng nguồn trước khi phối dữ liệu.
- Chọn join key có cùng ý nghĩa, kiểu dữ liệu và phạm vi.
- Cấu hình dimension, metric và join trong Looker Studio.
- Phân biệt chi phí ở cấp khu vực với chi phí được phân bổ xuống sản phẩm.
- Kiểm tra doanh thu, chi phí, lợi nhuận và tỷ lệ chi phí sau blend.

## 1. Grain quyết định cách phối dữ liệu

**Grain** là mức chi tiết mà một dòng dữ liệu đại diện. Trước khi phối dữ liệu, hãy viết rõ một dòng của từng nguồn mô tả điều gì.

Ví dụ:

- Bảng Sales Lines: một dòng cho một sản phẩm trong một đơn hàng.
- Bảng Cost Entries: một dòng cho một khoản chi phí, chẳng hạn vận chuyển hoặc đóng gói.
- Báo cáo mục tiêu: một dòng cho một tháng và một khu vực.

Trong tình huống này, Sales Lines có thể có nhiều dòng cho một tháng/khu vực; Cost Entries cũng có thể có nhiều dòng cho cùng tháng/khu vực. Nếu nối trực tiếp hai bảng theo Month và Region, nhiều dòng ở một phía sẽ kết hợp với nhiều dòng ở phía còn lại.

Trước khi tạo blend, trả lời ba câu hỏi:

1. Một dòng của từng nguồn đại diện cho đối tượng nào?
2. Báo cáo cuối cùng cần một dòng ở mức nào?
3. Khóa nối có nhận diện duy nhất một dòng ở cả hai phía sau khi tổng hợp không?

Không chọn khóa nối chỉ vì hai bảng có cùng tên trường. Khóa phải thể hiện cùng một khái niệm nghiệp vụ và cùng phạm vi thời gian, địa lý hoặc tổ chức.

## 2. Tình huống thực hành: doanh thu và chi phí theo khu vực

Toàn bộ tên sản phẩm, khoản chi phí và số liệu dưới đây là **giả định để học**. Đơn vị tiền là **triệu VND**. Báo cáo cần so sánh doanh thu và chi phí theo tháng, khu vực.

### 2.1. Nguồn doanh thu ở mức dòng sản phẩm

Mỗi dòng là một sản phẩm bán ra:

| Sales Line | Month | Region | Product | Revenue |
|---|---|---|---|---:|
| S-001 | 2026-01 | North | P01 | 100 |
| S-002 | 2026-01 | North | P02 | 200 |
| S-003 | 2026-01 | South | P01 | 150 |
| S-004 | 2026-01 | South | P02 | 50 |

### 2.2. Nguồn chi phí ở mức khoản chi

Mỗi dòng là một khoản chi phí:

| Cost Entry | Month | Region | Cost Type | Cost |
|---|---|---|---|---:|
| C-001 | 2026-01 | North | Logistics | 30 |
| C-002 | 2026-01 | North | Packaging | 20 |
| C-003 | 2026-01 | South | Logistics | 25 |
| C-004 | 2026-01 | South | Packaging | 15 |

### 2.3. Grain của hai nguồn và báo cáo đích

| Nguồn | Grain ban đầu | Số dòng trên mỗi Month + Region |
|---|---|---:|
| Sales Lines | Một dòng/sản phẩm trong đơn | North: 2; South: 2 |
| Cost Entries | Một dòng/khoản chi phí | North: 2; South: 2 |
| Báo cáo đích | Một dòng/tháng/khu vực | North: 1; South: 1 |

Báo cáo cần hai chỉ số ở cùng grain:

- Tổng doanh thu trong tháng và khu vực.
- Tổng chi phí trong tháng và khu vực.

Vì vậy, cả hai nguồn phải được tổng hợp về **Month + Region** trước khi phối.

## 3. Vì sao nối trực tiếp có thể nhân doanh thu và chi phí?

Giả sử nối hai bảng gốc theo Month và Region. Ở North, có hai dòng doanh thu và hai dòng chi phí. Mỗi dòng doanh thu sẽ khớp với cả hai dòng chi phí, tạo thành bốn dòng kết quả.

### 3.1. Kết quả nối thô ở North

| Product | Revenue | Cost Type | Cost |
|---|---:|---|---:|
| P01 | 100 | Logistics | 30 |
| P01 | 100 | Packaging | 20 |
| P02 | 200 | Logistics | 30 |
| P02 | 200 | Packaging | 20 |
| **Tổng sau join** | **600** |  | **100** |

Số đúng trước khi nối là doanh thu 300 và chi phí 50. Sau join, cả hai measure đều bị nhân đôi:

- Revenue: 100 + 100 + 200 + 200 = **600**, thay vì 300.
- Cost: 30 + 20 + 30 + 20 = **100**, thay vì 50.

South cũng gặp tình trạng tương tự:

- Revenue đúng: 150 + 50 = **200**; sau join thành **400**.
- Cost đúng: 25 + 15 = **40**; sau join thành **80**.

### 3.2. Nguyên nhân

Đây là hiện tượng **fanout** do quan hệ nhiều-nhiều tại khóa nối. Với mỗi khóa Month + Region:

- Có M dòng ở nguồn doanh thu.
- Có N dòng ở nguồn chi phí.
- Join thô có thể tạo M × N dòng.

Nếu cộng Revenue hoặc Cost sau join, các giá trị bị lặp theo số dòng khớp ở phía bên kia. Việc đổi thứ tự cột hoặc đổi cách hiển thị trong biểu đồ không sửa được vấn đề grain.

## 4. Tổng hợp từng nguồn về cùng grain

Giải pháp là tổng hợp riêng từng nguồn theo Month + Region trước khi phối. Sau bước này, mỗi nguồn chỉ có một dòng cho mỗi khóa nối.

### 4.1. Tổng hợp nguồn doanh thu

| Month | Region | Total Revenue |
|---|---|---:|
| 2026-01 | North | 300 |
| 2026-01 | South | 200 |

### 4.2. Tổng hợp nguồn chi phí

| Month | Region | Total Cost |
|---|---|---:|
| 2026-01 | North | 50 |
| 2026-01 | South | 40 |

### 4.3. Phối hai nguồn sau tổng hợp

| Month | Region | Total Revenue | Total Cost | Profit |
|---|---|---:|---:|---:|
| 2026-01 | North | 300 | 50 | 250 |
| 2026-01 | South | 200 | 40 | 160 |
| **Tổng** |  | **500** | **90** | **410** |

Sau tổng hợp, mỗi phía có đúng một dòng cho từng Month + Region. Join không tạo tích M × N nữa.

### 4.4. Chỉ số tính sau khi phối

Có thể tính:

- **Profit** = Total Revenue − Total Cost.
- **Cost Rate** = Total Cost / Total Revenue.

Kết quả:

| Region | Revenue | Cost | Profit | Cost Rate |
|---|---:|---:|---:|---:|
| North | 300 | 50 | 250 | 16,67% |
| South | 200 | 40 | 160 | 20,00% |
| **Tổng** | **500** | **90** | **410** | **18,00%** |

Cost Rate toàn bộ phải tính bằng tổng chi phí chia tổng doanh thu: 90 / 500 = **18%**. Không lấy trung bình đơn giản của 16,67% và 20%, vì hai khu vực có quy mô doanh thu khác nhau.

## 5. Tổng hợp trước bằng SQL khi dữ liệu lớn

Với nguồn trong BigQuery, có thể tạo hai tập dữ liệu tổng hợp trước khi đưa vào Looker Studio hoặc tạo một view đã phối ở warehouse.

### 5.1. Tổng hợp doanh thu

```sql
WITH sales_by_month_region AS (
  SELECT
    DATE_TRUNC(order_date, MONTH) AS month,
    region_id,
    SUM(net_sales) AS total_revenue
  FROM analytics.sales_lines
  GROUP BY
    DATE_TRUNC(order_date, MONTH),
    region_id
)
SELECT *
FROM sales_by_month_region;
```

### 5.2. Tổng hợp chi phí

```sql
WITH cost_by_month_region AS (
  SELECT
    DATE_TRUNC(cost_date, MONTH) AS month,
    region_id,
    SUM(cost_amount) AS total_cost
  FROM analytics.cost_entries
  GROUP BY
    DATE_TRUNC(cost_date, MONTH),
    region_id
)
SELECT *
FROM cost_by_month_region;
```

### 5.3. Join hai tập đã tổng hợp

```sql
WITH sales_by_month_region AS (
  SELECT
    DATE_TRUNC(order_date, MONTH) AS month,
    region_id,
    SUM(net_sales) AS total_revenue
  FROM analytics.sales_lines
  GROUP BY 1, 2
),
cost_by_month_region AS (
  SELECT
    DATE_TRUNC(cost_date, MONTH) AS month,
    region_id,
    SUM(cost_amount) AS total_cost
  FROM analytics.cost_entries
  GROUP BY 1, 2
)
SELECT
  s.month,
  s.region_id,
  s.total_revenue,
  c.total_cost,
  s.total_revenue - c.total_cost AS profit,
  SAFE_DIVIDE(c.total_cost, s.total_revenue) AS cost_rate
FROM sales_by_month_region AS s
LEFT JOIN cost_by_month_region AS c
  USING (month, region_id);
```

Ví dụ dùng cú pháp BigQuery. Nếu dùng database khác, điều chỉnh hàm xử lý ngày và phép chia an toàn theo SQL dialect tương ứng.

Truy vấn dùng LEFT JOIN để giữ các khóa có doanh thu. Nếu cần phát hiện cả khu vực/tháng có chi phí nhưng không có doanh thu, hãy chạy kiểm tra riêng hoặc cân nhắc FULL OUTER JOIN và xử lý khóa null có chủ đích.

Không tự động thay chi phí thiếu bằng 0 nếu chưa xác nhận rằng không có dòng chi phí thực sự có nghĩa là chi phí bằng 0. Có thể đó là dữ liệu chưa nạp hoặc khóa không khớp.

## 6. Kiểm tra khóa và mức tổng hợp trước khi blend

Trước khi kết hợp trong Looker Studio, cần xác nhận mỗi nguồn đã có tối đa một dòng cho mỗi khóa Month + Region.

### 6.1. Kiểm tra trùng khóa sau tổng hợp

Ví dụ với bảng doanh thu đã tổng hợp:

```sql
SELECT
  month,
  region_id,
  COUNT(*) AS row_count
FROM analytics.sales_by_month_region
GROUP BY month, region_id
HAVING COUNT(*) > 1;
```

Chạy kiểm tra tương tự trên bảng chi phí. Kết quả mong đợi là không có dòng nào được trả về.

### 6.2. Kiểm tra khóa null

```sql
SELECT COUNT(*) AS invalid_key_rows
FROM analytics.sales_by_month_region
WHERE month IS NULL
   OR region_id IS NULL;
```

Thực hiện tương tự cho nguồn chi phí. Khóa null thường không khớp được với bản ghi bên kia; cần xử lý hoặc đưa vào nhóm ngoại lệ để đối soát.

### 6.3. Đối chiếu tổng trước và sau tổng hợp

So sánh:

- Tổng net_sales ở nguồn chi tiết với tổng total_revenue ở bảng đã tổng hợp.
- Tổng cost_amount ở nguồn chi tiết với tổng total_cost ở bảng đã tổng hợp.
- Số khóa Month + Region phân biệt với số dòng của mỗi bảng tổng hợp.

Nếu tổng trước và sau tổng hợp không bằng nhau, kiểm tra filter thời gian, dòng null, điều kiện loại dữ liệu và cách xử lý hoàn trả hoặc điều chỉnh.

### 6.4. Kiểm tra sau join

Sau khi join hai bảng tổng hợp:

- Số dòng phải bằng số khóa Month + Region có trong phía trái nếu dùng LEFT JOIN và mỗi khóa phía phải duy nhất.
- Không có khóa bị lặp sau join.
- Tổng doanh thu vẫn là 500 triệu VND trong ví dụ.
- Tổng chi phí vẫn là 90 triệu VND.
- Tổng lợi nhuận là 410 triệu VND.

## 7. Cấu hình Data Blending trong Looker Studio

Looker Studio cho phép tạo blend từ nhiều nguồn để dùng trong biểu đồ hoặc báo cáo. Các thao tác có thể khác nhẹ theo giao diện và phiên bản, nhưng nguyên tắc cấu hình như sau.

### 7.1. Chuẩn bị hai nguồn

Tạo hoặc kết nối hai nguồn đã tổng hợp:

- Sales by Month Region: Month, Region ID, Total Revenue.
- Cost by Month Region: Month, Region ID, Total Cost.

Mỗi nguồn cần có một dòng cho mỗi cặp Month + Region ID. Nếu chưa thể tạo bảng tổng hợp ở warehouse, cấu hình dimension và metric trong từng bảng của blend sao cho mức tổng hợp hiệu dụng vẫn là Month + Region.

### 7.2. Tạo blend

1. Mở báo cáo Looker Studio.
2. Tạo blend mới từ biểu đồ hoặc khu vực quản lý blended data.
3. Thêm nguồn Sales by Month Region làm bảng đầu tiên.
4. Chọn dimension Month và Region ID.
5. Chọn metric Total Revenue với phép tổng hợp phù hợp, thường là SUM.
6. Thêm nguồn Cost by Month Region.
7. Chọn cùng dimension Month và Region ID làm trường nối.
8. Chọn metric Total Cost với phép tổng hợp SUM.
9. Kiểm tra điều kiện join và loại join theo mục tiêu báo cáo.
10. Lưu blend và kiểm tra kết quả bằng bảng trước khi tạo biểu đồ.

Tên lệnh có thể là Blend data hoặc Manage blends tùy nơi bạn tạo blend. Hãy xác nhận hai bảng đang nối theo cả Month và Region ID, không chỉ theo một trường.

### 7.3. Grain của mỗi bảng trong blend

Trong blend, tổ hợp các dimension được chọn cho mỗi bảng quyết định mức dữ liệu mà metric của bảng đó được tổng hợp trước khi kết hợp. Vì vậy:

- Sales table có Month và Region ID: metric Revenue được tổng hợp theo Month + Region.
- Cost table có Month và Region ID: metric Cost được tổng hợp theo Month + Region.
- Nếu thêm Product vào Sales table, grain phía Sales trở thành Month + Region + Product.
- Nếu Cost table vẫn ở Month + Region, chi phí khu vực có thể được lặp lại trên từng Product sau khi join.

Hãy kiểm tra grain của **từng bảng trong blend**, không chỉ nhìn hai trường join.

## 8. Chọn join key và loại join phù hợp

### 8.1. Dùng khóa ổn định

Ưu tiên mã định danh như region_id thay vì tên hiển thị như North, nếu hai nguồn có cùng mã chuẩn. Với Month, chuẩn hóa ngày về cùng kiểu và cùng mốc tháng, ví dụ ngày đầu tháng.

Kiểm tra:

- Month ở hai nguồn cùng kiểu DATE hoặc cùng biểu diễn tháng.
- Region ID có cùng định dạng và quy tắc mã hóa.
- Không có khoảng trắng hoặc khác biệt chữ hoa/chữ thường trong khóa dạng text.
- Không dùng tên khu vực khác nhau để thay thế một khóa chưa được chuẩn hóa.
- Không ghép khóa từ nhiều trường bằng chuỗi tùy tiện nếu có nguy cơ va chạm.

### 8.2. Chọn loại join theo câu hỏi

| Loại join | Kết quả khái quát | Khi dùng |
|---|---|---|
| Left outer | Giữ mọi khóa từ bảng bên trái và ghép dữ liệu khớp bên phải. | Báo cáo lấy doanh thu làm tập chính, muốn giữ mọi kỳ/khu vực có doanh thu. |
| Inner | Chỉ giữ khóa có ở cả hai nguồn. | Chỉ phân tích các kỳ/khu vực có đủ cả doanh thu và chi phí; phải chấp nhận việc bỏ khóa không khớp. |
| Full outer | Giữ khóa từ cả hai phía, kể cả khi không có bản ghi khớp. | Đối soát các kỳ/khu vực có chi phí nhưng chưa có doanh thu hoặc ngược lại. |

Tên và lựa chọn join có thể khác tùy phiên bản giao diện. Dù dùng loại nào, cần kiểm tra các khóa không khớp và không xem giá trị thiếu là 0 nếu chưa có quy tắc nghiệp vụ.

## 9. Tính lợi nhuận và tỷ lệ chi phí trong blend

Khi blend đã có một dòng cho mỗi Month + Region, tạo calculated field cho chỉ số dẫn xuất.

### 9.1. Lợi nhuận

```text
Total Revenue - Total Cost
```

Với dữ liệu mẫu:

- North: 300 − 50 = 250 triệu VND.
- South: 200 − 40 = 160 triệu VND.
- Toàn bộ: 500 − 90 = 410 triệu VND.

### 9.2. Tỷ lệ chi phí

```text
CASE
  WHEN Total Revenue = 0 THEN NULL
  ELSE Total Cost / Total Revenue
END
```

Định dạng kết quả thành Percentage. Khi xem nhiều khu vực hoặc nhiều tháng, tỷ lệ tổng phải được tính bằng tổng chi phí chia tổng doanh thu ở phạm vi đang xem:

```text
SUM(Total Cost) / SUM(Total Revenue)
```

Không lấy trung bình đơn giản của các tỷ lệ khu vực. Ví dụ, tỷ lệ North là 16,67%, South là 20%; tỷ lệ toàn bộ là 18%, được tính từ 90 / 500.

Tên trường và cú pháp calculated field cần chọn theo trường thực tế trong blend. Nếu blend đã trả về đúng một dòng cho mỗi Month + Region, phép trừ và phép chia có thể tính trên các metric ở grain đó. Khi tổng hợp lên cấp cao hơn, phải dùng tỷ số của tổng metric, không cộng hoặc lấy trung bình các tỷ lệ.

## 10. Khi báo cáo cần chi phí theo sản phẩm

Một nguồn chi phí chỉ có dữ liệu ở mức khu vực không tự nhiên trở thành dữ liệu chi phí theo sản phẩm. Nếu đưa Product vào bảng doanh thu nhưng vẫn ghép chi phí Month + Region, cùng một tổng chi phí khu vực có thể xuất hiện trên mỗi sản phẩm.

Ví dụ North:

| Product | Revenue | Regional Cost được ghép |
|---|---:|---:|
| P01 | 100 | 50 |
| P02 | 200 | 50 |
| **Tổng nếu cộng Cost** | **300** | **100** |

Chi phí khu vực thực tế vẫn là 50. Con số 100 xuất hiện vì chi phí 50 bị lặp trên hai sản phẩm.

### 10.1. Không coi chi phí lặp là chi phí sản phẩm

Nếu chỉ muốn hiển thị chi phí khu vực bên cạnh sản phẩm để tham khảo, phải ghi rõ đó là **Regional Cost**, không phải Product Cost. Không cộng trường này qua các sản phẩm.

### 10.2. Phân bổ chi phí khi có quy tắc nghiệp vụ

Nếu doanh nghiệp phê duyệt phân bổ chi phí khu vực theo tỷ trọng doanh thu, có thể tính:

```text
Allocated Product Cost =
Regional Cost * Product Revenue / Regional Revenue
```

Với North:

- P01: 50 × 100 / 300 = **16,67 triệu VND**.
- P02: 50 × 200 / 300 = **33,33 triệu VND**.
- Tổng chi phí phân bổ = **50 triệu VND**.

Với South:

- P01: 40 × 150 / 200 = **30 triệu VND**.
- P02: 40 × 50 / 200 = **10 triệu VND**.
- Tổng chi phí phân bổ = **40 triệu VND**.

Sau phân bổ, tổng chi phí sản phẩm phải quay lại đúng tổng chi phí khu vực. Chỉ dùng quy tắc này khi chủ sở hữu nghiệp vụ xác nhận doanh thu là cơ sở phân bổ hợp lý. Nếu chi phí liên quan đến số kiện, trọng lượng, số đơn hoặc thời gian sử dụng, hãy dùng driver phù hợp thay vì mặc định phân bổ theo doanh thu.

## 11. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chi phí tăng gấp nhiều lần sau blend | Hai nguồn có nhiều dòng trên cùng khóa join. | Tổng hợp từng nguồn về cùng grain trước khi nối. |
| Doanh thu cũng tăng sau khi thêm bảng chi phí | Join tạo quan hệ nhiều-nhiều và lặp dòng Sales. | Kiểm tra số dòng mỗi khóa và đối chiếu tổng trước/sau join. |
| Chi phí khu vực bị cộng lặp theo Product | Sales có grain Month + Region + Product, Cost chỉ có Month + Region. | Không cộng Cost theo Product; tạo phân bổ có quy tắc hoặc báo cáo riêng ở cấp khu vực. |
| Blend thiếu một số khu vực | Join key khác định dạng hoặc loại join loại bỏ khóa không khớp. | Chuẩn hóa khóa và kiểm tra unmatched keys. |
| Chi phí bị null | Không có dòng khớp, nguồn chưa nạp hoặc khóa sai. | Điều tra nguyên nhân trước khi thay null bằng 0. |
| Tổng sau tổng hợp không khớp nguồn | Filter, điều kiện loại dòng hoặc xử lý hoàn trả khác nhau. | Đối chiếu phạm vi, thời gian và quy tắc nghiệp vụ. |
| Tỷ lệ chi phí tổng sai | Lấy trung bình tỷ lệ khu vực hoặc cộng phần trăm. | Tính tổng Cost chia tổng Revenue. |
| Chi phí theo tháng bị lệch | Hai nguồn dùng ngày giao dịch khác nhau hoặc mốc tháng khác nhau. | Thống nhất định nghĩa ngày và chuẩn hóa Month key. |
| Kết quả thay đổi khi thêm dimension | Dimension mới làm tăng grain của một bảng trong blend. | Xem lại danh sách dimension của từng bảng và grain đích. |
| Có chi phí nhưng không có doanh thu | Tập khóa chỉ lấy từ bảng Sales hoặc dùng inner join. | Dùng kiểm tra unmatched keys hoặc full outer join khi cần đối soát. |

## 12. Bài tập thực hành

Dùng dữ liệu Sales Lines và Cost Entries ở mục 2. Đơn vị tiền là triệu VND. Báo cáo đích cần một dòng cho mỗi Month + Region.

Tự thực hiện trước khi xem đáp án:

1. Viết grain của Sales Lines và Cost Entries.
2. Tính tổng Revenue và Cost riêng cho North.
3. Tính tổng Revenue và Cost riêng cho South.
4. Giải thích vì sao nối thô theo Month + Region tạo bốn dòng ở mỗi khu vực.
5. Tổng hợp từng nguồn về Month + Region trước khi blend.
6. Chọn dimension và metric cho hai bảng trong blend.
7. Chọn join phù hợp nếu báo cáo lấy doanh thu làm tập chính.
8. Tính Profit và Cost Rate cho từng khu vực.
9. Giải thích vì sao không được cộng Regional Cost khi thêm Product vào bảng kết quả.
10. Nếu phân bổ chi phí theo doanh thu, tính chi phí phân bổ cho P01 và P02 ở North.

### Đáp án tự đối chiếu

1. Sales Lines: một dòng/sản phẩm trong đơn. Cost Entries: một dòng/khoản chi phí.
2. North Revenue = 100 + 200 = **300**; North Cost = 30 + 20 = **50 triệu VND**.
3. South Revenue = 150 + 50 = **200**; South Cost = 25 + 15 = **40 triệu VND**.
4. North có hai dòng Sales và hai dòng Cost nên join thô tạo 2 × 2 = 4 dòng; South cũng vậy.
5. Sales aggregate có North 300, South 200; Cost aggregate có North 50, South 40.
6. Cả hai bảng dùng Month và Region ID làm dimension; Revenue và Cost là metric SUM.
7. Left outer join từ Sales sang Cost giữ các kỳ/khu vực có doanh thu; cần kiểm tra riêng chi phí không có doanh thu.
8. North Profit = **250**, Cost Rate = 50/300 = **16,67%**. South Profit = **160**, Cost Rate = 40/200 = **20%**.
9. Chi phí khu vực 50 sẽ lặp trên mỗi sản phẩm North; cộng hai dòng thành 100 là sai. Chi phí vẫn ở grain khu vực.
10. North/P01 = 50 × 100/300 = **16,67 triệu VND**; North/P02 = 50 × 200/300 = **33,33 triệu VND**.

## 13. Checklist trước khi công bố blended data

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Grain nguồn** | Mô tả rõ một dòng của mỗi nguồn đại diện cho điều gì. |
| **Grain đích** | Xác định mức tổng hợp của báo cáo trước khi tạo blend. |
| **Dimension** | Các dimension trong từng bảng không vô tình làm tăng grain. |
| **Join key** | Khóa cùng ý nghĩa, cùng kiểu dữ liệu và cùng phạm vi. |
| **Tính duy nhất** | Mỗi bảng tổng hợp có tối đa một dòng cho mỗi tổ hợp khóa nối. |
| **Null** | Không bỏ qua khóa null hoặc bản ghi không khớp. |
| **Join type** | Chọn loại join theo mục tiêu và kiểm tra khóa bị loại. |
| **Đối soát nguồn** | Tổng Revenue và Cost trước/sau tổng hợp khớp. |
| **Đối soát blend** | Số dòng và tổng metric sau join không bị nhân. |
| **Tỷ lệ** | Cost Rate được tính từ tổng Cost chia tổng Revenue. |
| **Phân bổ** | Chỉ phân bổ xuống Product khi có driver được nghiệp vụ phê duyệt. |
| **Bàn giao** | Ghi rõ grain, join key, loại join và giới hạn diễn giải. |

**Ghi nhớ:** Trước khi blend, xác định grain của từng nguồn và grain đích của báo cáo. Nếu hai nguồn đều có nhiều dòng trên cùng khóa Month + Region, nối thô có thể tạo fanout và nhân cả doanh thu lẫn chi phí. Hãy tổng hợp từng nguồn về cùng mức, kiểm tra khóa duy nhất và null, rồi mới phối. Nếu chi phí chỉ có ở cấp khu vực, không cộng nó theo Product; muốn có chi phí sản phẩm phải dùng quy tắc phân bổ được nghiệp vụ xác nhận và đối soát lại tổng.
