# Quản lý dữ liệu lịch sử, ảnh chụp và thời hạn lưu trữ

## 1. Vì sao kho dữ liệu BI phải quản lý được lịch sử?

Kho dữ liệu (data warehouse) không chỉ lưu **số liệu hiện tại**. Để phục vụ quyết định kinh doanh, người dùng còn cần biết một cửa hàng thuộc vùng nào khi phát sinh đơn, tồn kho tại cuối tháng trước là bao nhiêu và vì sao số doanh thu đã công bố hôm qua lại thay đổi sau khi nhận dữ liệu hoàn tiền đến muộn. Nếu chỉ ghi đè giá trị mới nhất, nhiều câu hỏi lịch sử sẽ không còn đủ bằng chứng để trả lời.

Ví dụ, cửa hàng S01 chuyển từ vùng Bắc sang vùng Trung vào ngày 10/11/2026. Báo cáo đánh giá hiệu quả quản lý *theo cơ cấu tổ chức tại ngày bán* phải giữ doanh thu trước ngày chuyển ở vùng Bắc. Báo cáo quản lý danh mục cửa hàng *theo cơ cấu hiện tại* có thể quy toàn bộ doanh thu lịch sử của S01 cho vùng Trung. Cả hai góc nhìn đều có thể hữu ích, nhưng phải có định nghĩa và cách lưu dữ liệu phù hợp.

Trong module **BUSINESS_INTELLIGENCE**, việc quản lý lịch sử, ảnh chụp và thời hạn lưu trữ tạo nền tảng cho chuẩn hóa KPI, mô hình dữ liệu, kiểm tra số liệu và cập nhật báo cáo trên Excel, Power BI, Tableau hoặc Looker. Chủ đề thuộc chương **Kho dữ liệu** và tập trung vào thiết kế dữ liệu có thể truy lại, không mặc định sử dụng một công nghệ kho dữ liệu cụ thể.

Sau bài học, người học có thể:

- Phân biệt **thời gian nghiệp vụ**, **thời gian hệ thống nhận/ghi dữ liệu** và **thời điểm chốt báo cáo**.
- Chọn giữa ghi đè thuộc tính, lịch sử SCD Type 2, nhật ký sự kiện và bảng ảnh chụp theo đặc điểm KPI.
- Xây mô hình để nối fact với phiên bản dimension đúng tại thời điểm sự kiện, tránh nhân dòng hoặc viết lại lịch sử.
- Tính chỉ số từ ảnh chụp tồn kho/công nợ đúng cách và nhận diện các phép tổng hợp thời gian sai.
- Lập chính sách thời hạn lưu trữ theo lớp dữ liệu, yêu cầu phục hồi, bảo mật, quyền riêng tư, khả năng đối soát và chi phí.
- Đề xuất kiểm tra, nhật ký xử lý và quy trình nạp lại khi dữ liệu đến muộn hoặc định nghĩa KPI thay đổi.

## 2. Các loại thời gian cần phân biệt

Từ “dữ liệu ngày 10/11” không đủ chính xác nếu nguồn có cập nhật hồi tố. Một bản ghi có thể đồng thời có nhiều dấu thời gian:

| Loại thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Thời gian nghiệp vụ / sự kiện** (*event time*) | Khi đơn bán, xuất kho hoặc hoàn tiền thực sự phát sinh | Đơn được bán lúc 09:00 ngày 09/11 theo giờ Việt Nam |
| **Thời gian hiệu lực của thuộc tính** (*valid time*) | Khi trạng thái hoặc quan hệ được xem là đúng trong thực tế nghiệp vụ | S01 thuộc vùng Trung từ 00:00 ngày 10/11 |
| **Thời gian hệ thống ghi nhận** (*system/transaction time*) | Khi nguồn hoặc kho dữ liệu biết về thay đổi | Bản ghi điều chuyển vùng được đồng bộ lúc 06:00 ngày 11/11 |
| **Thời điểm ảnh chụp/chốt** (*snapshot/as-of time*) | Trạng thái được quan sát tại mốc đã định | Tồn kho cuối ngày 30/11 hoặc báo cáo chốt lúc 08:00 |
| **Thời điểm nạp/xử lý** (*ingested_at/processed_at*) | Khi pipeline tiếp nhận và xử lý bản ghi | Batch cập nhật thành công lúc 07:30 ngày 12/11 |

Trong phân tích theo ngày, phải quy đổi timestamp về **múi giờ nghiệp vụ đã thống nhất** trước khi lấy ngày. Nếu nguồn lưu UTC và doanh nghiệp báo cáo theo múi giờ `Asia/Ho_Chi_Minh`, một giao dịch lúc 18:00 UTC ngày 09/11 thuộc ngày **10/11 tại Việt Nam**. Không dùng ngày nạp làm ngày bán chỉ vì cột đó dễ lấy.

### 2.1. “Đúng ở thời điểm đó” và “điều chúng ta biết tại thời điểm đó”

Hai câu hỏi sau khác nhau:

1. **Tại ngày 09/11, cửa hàng S01 thuộc vùng nào theo sự thật nghiệp vụ hiện đã được xác nhận?** Đây là truy vấn theo *valid time*.
2. **Vào lúc báo cáo được công bố sáng 10/11, hệ thống BI đang biết S01 thuộc vùng nào?** Đây là truy vấn theo *system time* tại thời điểm công bố.

Nếu doanh nghiệp cần tái hiện số liệu đúng **như đã biết khi báo cáo được xuất bản**, chỉ lịch sử hiệu lực (SCD Type 2) có thể chưa đủ. Có thể cần lưu **ảnh chụp báo cáo**, phiên bản bảng dữ liệu theo lần chạy hoặc mô hình **hai thời gian (bitemporal)**, gồm cả thời gian hiệu lực và thời gian hệ thống ghi nhận.

Ví dụ, một điều chỉnh được nhập ngày 12/11 nhưng có hiệu lực từ 09/11. Báo cáo hiện tại về ngày 09/11 có thể cần áp điều chỉnh; trong khi bản báo cáo đã chốt ngày 10/11 phải vẫn truy xuất được kết quả trước khi biết điều chỉnh đó. Không tự đồng nhất “lịch sử đúng ở hiện tại” với “lịch sử thông tin hệ thống từng biết”.

## 3. Chọn chiến lược lưu lịch sử theo loại dữ liệu

Không có một phương án lưu lịch sử tối ưu cho mọi bảng. Cần xem **grain**, tần suất thay đổi, cách dùng trong KPI và yêu cầu truy vết.

| Chiến lược | Cách lưu | Phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **Ghi đè / SCD Type 1** | Cập nhật giá trị hiện tại, không giữ phiên bản cũ tại bảng đó | Sửa lỗi chính tả không ảnh hưởng ý nghĩa lịch sử | Không thể truy vấn giá trị trước đó từ chính bảng nếu không có log/raw |
| **SCD Type 2** | Tạo hàng mới khi thuộc tính theo dõi thay đổi; giữ khoảng hiệu lực và khóa thay thế | Lịch sử vùng cửa hàng, phân khúc khách, người phụ trách tại ngày giao dịch | Phải bảo đảm mỗi khóa nghiệp vụ chỉ có một phiên bản hiệu lực tại mỗi thời điểm |
| **SCD Type 3** | Giữ một vài giá trị trước/hiện tại trong các cột riêng | So sánh một trạng thái cũ gần nhất với trạng thái mới | Không giữ được lịch sử thay đổi không giới hạn |
| **Fact giao dịch/sự kiện** | Mỗi giao dịch hoặc sự kiện thay đổi là một dòng, có khóa và thời điểm | Bán hàng, hoàn tiền, điều chuyển kho, log chuyển trạng thái | Để biết trạng thái tại một mốc phải tái dựng từ sự kiện hoặc có ảnh chụp bổ trợ |
| **Ảnh chụp định kỳ (periodic snapshot)** | Một dòng cho mỗi đối tượng ở một mốc định kỳ | Tồn kho cuối ngày, công nợ cuối tháng, số dư tài khoản, pipeline CRM theo tuần | Kết quả chỉ có ở mốc lấy ảnh chụp; không suy được biến động giữa các mốc nếu không có sự kiện |
| **Ảnh chụp quá trình (accumulating snapshot)** | Một dòng theo dõi vòng đời đối tượng với các mốc tiến độ được cập nhật | Quy trình đặt đơn → xác nhận → đóng gói → giao | Nếu cập nhật đè, có thể mất lịch sử các lần quay lại trạng thái nếu không giữ event log |

**SCD (Slowly Changing Dimension)** là cách quản lý thuộc tính của bảng chiều thay đổi theo thời gian. Chẳng hạn tên hiển thị cửa hàng có thể được sửa lỗi bằng Type 1, nhưng **vùng quản lý** dùng để phân tích trách nhiệm lịch sử thường cần Type 2. Một dimension có thể áp các chiến lược khác nhau cho từng nhóm thuộc tính, theo chính sách nghiệp vụ đã duyệt.

### 3.1. Không biến mọi thay đổi thành SCD Type 2

Nếu bảng đơn hàng nhận cập nhật trạng thái liên tục, chưa chắc phải tạo một phiên bản dimension cho mỗi trạng thái. Đơn hàng có thể được biểu diễn bằng **event fact** hoặc **fact hiện hành + lịch sử trạng thái**, tùy câu hỏi. Tương tự, số tiền giao dịch bị điều chỉnh có thể yêu cầu bản ghi điều chỉnh/phiên bản fact và chính sách tái trình bày, không chỉ thay một dòng trong bảng chiều.

Đối với dữ liệu cần kiểm toán, phải làm rõ liệu có cần **append-only raw/CDC**, log thao tác, lịch sử bảng, snapshot cố định, hay cả ba. Khả năng “time travel” sẵn có của một nền tảng có thể hữu ích khi sửa nhầm dữ liệu, nhưng thường bị giới hạn thời gian và **không tự thay thế** chính sách lịch sử nghiệp vụ hoặc lưu trữ lâu dài.

## 4. SCD Type 2: giữ lịch sử vùng của cửa hàng

**Dữ liệu minh họa giả định:** cửa hàng S01 thuộc vùng **Bắc** từ đầu năm 2026, chuyển sang **Trung** có hiệu lực từ **00:00 ngày 10/11/2026**, tính theo giờ Việt Nam. Để người dùng xem doanh thu theo **vùng tại thời điểm bán**, bảng dimension có thể như sau:

| `store_sk` | `store_id` | Vùng | `valid_from` (giờ VN) | `valid_to` (giờ VN) | Hiện hành |
| ---: | --- | --- | --- | --- | --- |
| 101 | S01 | Bắc | 01/01/2026 00:00 | 10/11/2026 00:00 | Không |
| 102 | S01 | Trung | 10/11/2026 00:00 | Không giới hạn phía trên | Có |

Trong bảng thật, cột `valid_from`/`valid_to` nên dùng kiểu thời gian thống nhất và quy đổi đúng múi giờ; ví dụ lưu `TIMESTAMP` UTC. Sử dụng **khoảng nửa mở** `[valid_from, valid_to)`: bao gồm đầu kỳ, loại trừ cuối kỳ. Như vậy giao dịch đúng 00:00 ngày 10/11 chỉ khớp **phiên bản Trung**, không khớp đồng thời hai phiên bản.

`store_sk` là **khóa thay thế (surrogate key)** cho *phiên bản* dimension. `store_id` là **khóa nghiệp vụ** ổn định cho cửa hàng. Nếu giao dịch giữ `store_sk` đã được giải đúng khi nạp, có thể nối fact trực tiếp qua khóa thay thế. Nếu fact chỉ có `store_id`, phải nối theo **khóa nghiệp vụ và thời gian hiệu lực**.

### 4.1. Tính doanh thu theo vùng lịch sử và vùng hiện tại

Các dòng bán minh họa đều thuộc đơn hoàn tất, không gồm VAT, đã trừ hoàn theo quy tắc doanh thu quản trị. Đơn vị VND.

| Mã dòng bán | Ngày bán | Cửa hàng | Doanh thu thuần (VND) |
| --- | --- | --- | ---: |
| L01 | 09/11/2026 | S01 | 1.000.000 |
| L02 | 10/11/2026 | S01 | 500.000 |
| L03 | 11/11/2026 | S01 | 1.500.000 |
| **Tổng** | | | **3.000.000** |

Kết quả có hai cách trình bày:

| Cách nhìn báo cáo | Vùng Bắc | Vùng Trung | Tổng |
| --- | ---: | ---: | ---: |
| **Vùng có hiệu lực tại ngày bán** | 1.000.000 | 2.000.000 | **3.000.000** |
| **Vùng quản lý hiện tại** | 0 | 3.000.000 | **3.000.000** |

Hai dòng đều có thể đúng **nếu nhãn và quy tắc báo cáo rõ ràng**. Không nên dùng thuộc tính vùng hiện tại để âm thầm “viết lại” toàn bộ lịch sử của báo cáo đã được mô tả là theo vùng tại ngày bán.

### 4.2. SQL minh họa phép nối theo thời điểm hiệu lực

Đoạn sau dùng cú pháp **GoogleSQL (BigQuery)**, trên bảng `fact_sales_line` có `sold_at` dạng TIMESTAMP, `store_id`, `net_revenue_vnd`, `order_status`; bảng `dim_store_scd2` có `valid_from` và `valid_to` kiểu TIMESTAMP. Giá trị `valid_to = NULL` biểu thị còn hiệu lực tới tương lai, theo quy ước riêng của ví dụ.

```sql
SELECT
  DATE(f.sold_at, 'Asia/Ho_Chi_Minh') AS sale_date,
  COALESCE(d.region, 'CHUA_ANH_XA') AS region_at_sale,
  SUM(f.net_revenue_vnd) AS net_revenue_vnd
FROM fact_sales_line AS f
LEFT JOIN dim_store_scd2 AS d
  ON f.store_id = d.store_id
 AND f.sold_at >= d.valid_from
 AND (d.valid_to IS NULL OR f.sold_at < d.valid_to)
WHERE f.order_status = 'COMPLETED'
  AND f.sold_at >= TIMESTAMP('2026-11-01 00:00:00', 'Asia/Ho_Chi_Minh')
  AND f.sold_at <  TIMESTAMP('2026-12-01 00:00:00', 'Asia/Ho_Chi_Minh')
GROUP BY sale_date, region_at_sale
ORDER BY sale_date, region_at_sale;
```

**Vì sao dùng LEFT JOIN?** Một giao dịch không tìm được phiên bản cửa hàng phải được **giữ lại để phát hiện lỗi**, thay vì âm thầm mất doanh thu qua INNER JOIN. Tuy nhiên, `CHUA_ANH_XA` chỉ là nhóm cảnh báo, không phải cách tự sửa dimension. Nếu các khoảng hiệu lực **chồng lấn**, một dòng fact có thể khớp **hai phiên bản** và bị nhân tiền: cần kiểm tra tính duy nhất theo thời điểm trước khi công bố.

Quy tắc nghiệm thu quan trọng: **mỗi giao dịch thuộc phạm vi bắt buộc khớp đúng một phiên bản dimension tại thời điểm bán**; nếu không khớp hoặc khớp nhiều hơn một, phải ghi ngoại lệ và xử lý. Phép nối theo ngày thay cho timestamp có thể sai nếu chuyển vùng giữa ngày; chỉ dùng ngày khi nghiệp vụ phê duyệt hiệu lực theo ngày.

### 4.3. Khi thuộc tính lịch sử được cập nhật muộn

Giả sử ngày 13/11 hệ thống mới nhận thông báo S01 thực tế đã chuyển vùng vào 10/11. Pipeline cần đóng phiên bản Bắc đúng mốc, tạo phiên bản Trung và xác định những fact đã nạp từ ngày 10/11 cần được **ánh xạ lại theo quy tắc lịch sử**. Nếu fact lưu sẵn `store_sk=101` cho giao dịch ngày 11/11, không thể chỉ cập nhật bảng dimension mà bỏ qua việc giải lại khóa thay thế của fact.

Lưu dấu **phiên bản nguồn, thời điểm hệ thống nhận điều chỉnh, lần chạy sửa lịch sử và số KPI bị ảnh hưởng**. Nếu phải tái tạo báo cáo như đã công bố ngày 11/11, cần giữ snapshot/report version hoặc system-time history tương ứng.

## 5. Ảnh chụp dữ liệu: số dư và trạng thái tại một mốc

**Snapshot** là tập dữ liệu biểu diễn trạng thái ở thời điểm xác định. Các loại thường gặp:

- **Ảnh chụp tồn kho định kỳ:** mỗi dòng là một SKU tại một cửa hàng vào cuối ngày, với số lượng có sẵn/số lượng tồn theo định nghĩa đã chốt.
- **Ảnh chụp công nợ:** mỗi khách hàng hoặc hóa đơn có số dư tại ngày chốt; cần phân biệt tuổi nợ theo ngày đến hạn và các khoản điều chỉnh sau chốt.
- **Ảnh chụp pipeline CRM:** giá trị cơ hội ở từng giai đoạn vào cuối tuần; nếu chỉ có trạng thái hiện tại thì không thể tái hiện tất cả tuần trước.
- **Ảnh chụp chỉ số đã công bố:** các số tổng hợp, bộ lọc, định nghĩa KPI, phiên bản kế hoạch và mốc dữ liệu dùng tại một kỳ phát hành.

### 5.1. Grain của snapshot quyết định cách cộng dữ liệu

Giả sử kho chứa bảng `fact_inventory_daily_snapshot` có grain **một cửa hàng – một SKU – một ngày chốt**. Với cửa hàng S01 và SKU P01:

| Ngày chụp cuối ngày | Tồn kho (sản phẩm) |
| --- | ---: |
| 29/11/2026 | 100 |
| 30/11/2026 | 80 |
| 01/12/2026 | 90 |

**Tồn kho cuối tháng 11 là 80 sản phẩm** nếu ảnh chụp cuối ngày 30/11 đã được xác nhận. Không cộng `100 + 80 = 180` để gọi là “tồn kho tháng 11”; số dư tồn kho là một **measure bán cộng được (semi-additive)**: có thể cộng giữa các SKU/cửa hàng tại *cùng thời điểm* khi không trùng phạm vi, nhưng không cộng qua các ngày.

Trung bình tồn kho tháng cũng phải có định nghĩa: trung bình số dư cuối ngày của **tất cả ngày thuộc kỳ** khác trung bình hai ngày mẫu 29 và 30/11. Nếu snapshot 30/11 bị thiếu, **không tự đặt tồn kho bằng 0**. Một chính sách riêng có thể lấy ảnh chụp hợp lệ gần nhất trước mốc, nhưng phải có ngưỡng dữ liệu cũ tối đa, đánh dấu dữ liệu thay thế và được chủ KPI chấp thuận.

### 5.2. SQL truy xuất snapshot cuối ngày

Giả sử nguồn có thể gửi lại cùng snapshot nhiều lần; trường `snapshot_at` là thời điểm trạng thái được đo và `ingested_at` là khi kho nhận dữ liệu. Với BigQuery, lấy bản chụp cuối cùng **trong ngày đã định**, sau khi nguồn đã xác nhận tính đầy đủ:

```sql
WITH daily_latest AS (
  SELECT
    store_id,
    sku_id,
    DATE(snapshot_at, 'Asia/Ho_Chi_Minh') AS snapshot_date,
    on_hand_qty,
    ROW_NUMBER() OVER (
      PARTITION BY store_id, sku_id,
                   DATE(snapshot_at, 'Asia/Ho_Chi_Minh')
      ORDER BY snapshot_at DESC, ingested_at DESC, snapshot_id DESC
    ) AS rn
  FROM fact_inventory_snapshot_events
)
SELECT store_id, sku_id, snapshot_date, on_hand_qty
FROM daily_latest
WHERE rn = 1
  AND snapshot_date = DATE '2026-11-30';
```

Truy vấn này **chỉ** chọn bản ghi muộn nhất của **ngày 30/11** theo khóa trong ví dụ, không tự thực hiện *carry-forward* từ 29/11. Nếu cần tồn kho tại cuối kỳ từ nguồn sự kiện nhập/xuất thay vì snapshot định kỳ, phải có **số dư mở kỳ đáng tin cậy + toàn bộ biến động** đến mốc, xử lý sửa/xóa và đơn vị tính; không suy ra số dư từ một số sự kiện ngẫu nhiên.

### 5.3. Snapshot có thể được điều chỉnh: nên quản lý phiên bản công bố

Một đợt nạp tồn kho muộn có thể sửa số cuối ngày 30/11 từ 80 thành 78. Kho cần phân biệt:

1. **Snapshot nghiệp vụ mới nhất có hiệu lực** cho cuối ngày 30/11: có thể dùng 78 sau khi đối soát.
2. **Snapshot từng được công bố** lúc 08:00 ngày 01/12: có thể là 80 nếu nguồn khi đó chưa nhận chỉnh sửa.

Không nhất thiết mọi người dùng cần hai bản số, nhưng nếu báo cáo dùng để giải trình quyết định hoặc đóng sổ vận hành, nên lưu **mốc as-of, run ID, phiên bản dữ liệu và chính sách sửa lịch sử** để có thể giải thích chênh lệch.

## 6. Dữ liệu đến muộn, tái xử lý và ảnh hưởng đến lịch sử

Ba nhóm biến động cần phân biệt:

| Tình huống | Ví dụ | Hành động ở kho dữ liệu |
| --- | --- | --- |
| **Late-arriving fact** | Đơn bán 08/11 tới kho ngày 12/11 | Gán theo **ngày bán**, nạp bổ sung fact, tính lại KPI kỳ 08/11 và các bảng tổng liên quan |
| **Late-arriving dimension** | Ngày 13/11 mới biết cửa hàng chuyển vùng từ 10/11 | Bổ sung/chỉnh khoảng hiệu lực, giải lại ánh xạ fact trong kỳ ảnh hưởng |
| **Correction / restatement** | Kế toán hoặc nghiệp vụ phê duyệt sửa số tiền kỳ cũ | Giữ bằng chứng điều chỉnh, áp định nghĩa KPI, tái đối soát và công bố phiên bản được sửa |

Ví dụ **độc lập với bảng S01 phía trên**, một đơn hợp lệ ngày 08/11 trị giá **400.000 VND** được nhận ngày 12/11. Nếu KPI tính theo ngày bán, 400.000 phải làm tăng kết quả **ngày 08/11**, không trở thành doanh thu mới của ngày 12/11. Khi báo cáo ngày 08/11 đã công bố, hệ thống cần có chính sách **cập nhật hồi tố** hoặc **giữ bản chốt kèm bản điều chỉnh**, thay vì âm thầm thay số mà không có log.

### 6.1. Quy trình tái xử lý an toàn

1. **Xác định phạm vi ảnh hưởng:** ngày nghiệp vụ, cửa hàng, dimension, KPI và các bảng tổng hợp cần tính lại.
2. **Ghi nhận dữ liệu gốc và nguồn thay đổi:** raw event, CDC, phiên bản, `ingested_at`, người hoặc hệ thống phát hành điều chỉnh.
3. **Cố định phiên bản quy tắc:** dùng cùng code, mapping, chính sách KPI và các thông số mốc chốt; nếu thay đổi quy tắc, ghi rõ phiên bản mới.
4. **Tính lại idempotent:** dùng upsert/merge hoặc thay đúng phân vùng sau khi dữ liệu đã được chuẩn bị, không chèn trùng fact trên khóa nghiệp vụ.
5. **Kiểm thử và đối soát:** số khóa, số dòng ảnh hưởng, tổng tiền trước/sau, các nhóm chiều, giới hạn chênh lệch đã thống nhất.
6. **Công bố có dấu vết:** chỉ chuyển phiên bản dữ liệu phục vụ dashboard khi đạt điều kiện nghiệm thu; lưu run ID và ghi chú chỉnh sửa.

Nếu kho hỗ trợ phân vùng, nên phân vùng bảng fact theo **ngày nghiệp vụ hoặc chiến lược truy vấn được đánh giá**, nhưng không giả định mọi bản ghi cập nhật có ngày nạp trùng với ngày nghiệp vụ. Muốn sửa dữ liệu cũ, pipeline phải chủ động xác định **phân vùng cũ bị ảnh hưởng**; chỉ đọc phân vùng ngày nạp mới sẽ không cập nhật được tất cả số lịch sử.

## 7. Thời hạn lưu trữ: quản trị vòng đời thay vì chỉ đặt lịch xóa

**Retention (thời hạn lưu trữ)** xác định một tập dữ liệu được giữ bao lâu, bắt đầu từ mốc nào, ở lớp lưu trữ nào và điều gì xảy ra khi hết hạn. Nó liên quan đến **khả năng tính lại báo cáo**, thời gian đáp ứng truy vấn, chi phí, bảo mật, quyền riêng tư và các nghĩa vụ của tổ chức.

Không nên chọn thời hạn theo cảm tính. Một bảng cần phân tích tăng trưởng **36 tháng** nhưng dữ liệu nguồn chỉ còn **12 tháng** có thể không tái dựng được lịch sử sau khi thay đổi định nghĩa KPI, trừ khi đã giữ bản raw/phiên bản dữ liệu hoặc snapshot phù hợp. Ngược lại, lưu vô thời hạn từng sự kiện web chứa định danh cá nhân có thể không cần thiết và làm tăng rủi ro.

### 7.1. Ví dụ bảng chính sách retention (minh họa, không phải yêu cầu pháp lý)

Các con số sau **chỉ là một cấu hình giả định để học thiết kế**. Doanh nghiệp phải xác nhận nhu cầu phân tích, nghĩa vụ theo pháp luật/hợp đồng, chính sách dữ liệu cá nhân, yêu cầu kiểm toán và khả năng phục hồi trước khi áp dụng.

| Lớp dữ liệu | Ví dụ | Thời hạn **minh họa** | Lý do và cách kết thúc |
| --- | --- | --- | --- |
| Raw giao dịch đã kiểm soát | Dòng đơn bán và bản cập nhật nguồn | 36 tháng kể từ ngày sự kiện | Phục vụ nạp lại và đối soát; hết hạn thì xóa/lưu trữ theo chính sách |
| Staging tạm | Dữ liệu trung gian có thể tạo lại | 90 ngày từ ngày nạp thành công | Giảm chi phí; chỉ xóa khi đã xác nhận bản sạch, log lỗi và checkpoint cần thiết |
| Fact chi tiết phục vụ BI | Doanh thu theo dòng bán | 36 tháng ngày nghiệp vụ | Truy vấn lịch sử và KPI; xem xét phân vùng, nén và quyền truy cập |
| Snapshot tồn kho hằng ngày | Cửa hàng – SKU – ngày | 18 tháng từ ngày chụp | Phân tích vận hành gần; có thể chuyển sang tổng hợp tháng theo chính sách |
| Snapshot/tổng hợp tháng không nhận diện cá nhân | KPI theo tháng – cửa hàng | 60 tháng từ cuối kỳ | So sánh xu hướng dài hạn nếu vẫn đủ ngữ nghĩa, đối soát và được phép lưu |
| Log pipeline và metadata lineage | Run ID, phiên bản quy tắc, số dòng | 36 tháng từ lần chạy | Điều tra chênh lệch; loại bỏ bí mật, PII không cần thiết trong log |
| Bản sao dự phòng | Backup kho dữ liệu | 30 ngày theo chu kỳ backup | Phục hồi sự cố; có chính sách riêng cho xóa và dữ liệu phải xử lý theo yêu cầu |

Thời hạn trong các lớp có **quan hệ phụ thuộc**. Ví dụ, nếu snapshot tháng giữ 60 tháng nhưng raw chỉ giữ 36 tháng, doanh nghiệp có thể **xem** số tháng cũ nhưng không còn đủ dữ liệu để **tính lại** theo công thức mới. Đây phải là giới hạn được ghi nhận trong tài liệu báo cáo, không phải lỗi được che đi. Nếu bắt buộc tái dựng 60 tháng, cần thiết kế dữ liệu nguồn, bản lưu/phiên bản và retention tương ứng.

### 7.2. Những trường tối thiểu của một retention policy

| Trường | Câu hỏi cần giải quyết |
| --- | --- |
| `dataset`, chủ sở hữu | Ai có quyền quyết định giữ, xóa, lưu trữ và phê duyệt ngoại lệ? |
| `classification` | Dữ liệu công khai, nội bộ, nhạy cảm hoặc chứa thông tin nhận diện cá nhân? |
| `retention_basis` | Tính tuổi dữ liệu từ **event date**, ngày chốt kỳ, ngày tạo hay ngày nạp? |
| `retention_period` | Giữ bao lâu, có ngoại lệ theo hệ thống/quốc gia/hợp đồng không? |
| `storage_tier` | Ở kho truy vấn nhanh, lưu trữ giá thấp hay bản lưu không trực tuyến? |
| `dependencies` | KPI, lịch sử SCD, snapshot, công cụ báo cáo, bảng hợp nhất và backup nào phụ thuộc? |
| `legal_hold` và ngoại lệ | Khi có yêu cầu bảo toàn/chưa được xóa, ai xác nhận và ghi thời hạn giữ? |
| `deletion_method` | Xóa/anonymize theo chính sách; xử lý cả bản sao, cache, export và backup ra sao? |
| `restore_test` và bằng chứng | Có thể khôi phục/đối soát theo mục tiêu không; log xóa và phê duyệt ở đâu? |

**Mốc tính tuổi phải nhất quán.** Nếu dùng `ingested_at` để xóa dữ liệu đã lưu 36 tháng, một bản ghi giao dịch cũ được nạp lại hôm nay có thể được giữ thêm 36 tháng trái ý định quản trị dựa trên **ngày giao dịch**. Ngược lại, một bản ghi rất cũ mới đến hôm nay có thể cần thời gian tạm giữ để xử lý sự cố. Cách giải quyết là ghi rõ **căn cứ retention và ngoại lệ**, không đổi mốc tùy ý giữa các bảng.

### 7.3. Xóa, ẩn danh, lưu trữ lạnh và dữ liệu phải giữ theo nghĩa vụ

Các lựa chọn vòng đời gồm:

- **Giữ trực tuyến:** cần cho dashboard và đối soát thường xuyên, chi phí truy cập nhanh cao hơn.
- **Lưu trữ ít truy cập:** chuyển dữ liệu đã chốt sang tầng chi phí thấp, có thời gian khôi phục và quy trình truy vấn được công bố.
- **Tổng hợp hoặc giảm nhận diện:** giữ số xu hướng đủ phục vụ phân tích, loại bớt trường chi tiết không còn cần thiết; phải đánh giá nguy cơ tái nhận diện khi nhóm quá nhỏ.
- **Xóa hoặc ẩn danh theo chính sách:** thực hiện trên mọi bản sao và vật dẫn dữ liệu có liên quan trong phạm vi quyền kiểm soát, ghi bằng chứng; chú ý bản xuất Excel, bản lưu dashboard và cache.
- **Tạm dừng xóa khi có nghĩa vụ bảo toàn:** thực hiện theo quy trình được phê duyệt, không tùy tiện hủy hồ sơ đang cần lưu giữ.

Không khẳng định một thời hạn cụ thể là bắt buộc theo pháp luật cho mọi tổ chức. Việc xóa theo yêu cầu quyền riêng tư và việc giữ dữ liệu theo nghĩa vụ tài chính/kiểm toán có thể cần đánh giá trường hợp cụ thể với bộ phận pháp chế/bảo mật. Không coi “ẩn khỏi dashboard” là đã xóa dữ liệu ở raw, staging, kho, backup và tệp được xuất ra.

### 7.4. Backup và time travel không phải chính sách lưu trữ lịch sử

**Backup** chủ yếu dùng khôi phục khi xảy ra sự cố. Nó có chu kỳ, thời gian giữ và khả năng khôi phục riêng, không phải kho truy vấn để phân tích mọi thay đổi nghiệp vụ. **Time travel** (nếu nền tảng hỗ trợ) cho phép xem một trạng thái bảng ở một mốc quá khứ trong giới hạn nhà cung cấp/cấu hình; không bảo đảm còn dữ liệu mãi mãi, không tự mang đầy đủ ý nghĩa SCD và không thay thế run manifest.

Muốn tái hiện báo cáo lịch sử, cần xác minh **dữ liệu đầu vào, lịch sử thuộc tính, phiên bản code/KPI, kế hoạch, mốc chốt và các bảng liên quan** còn được lưu đầy đủ. Một bản backup chỉ chứa trạng thái hôm qua không tự khôi phục định nghĩa KPI từng áp dụng cách đây hai năm.

## 8. Kiểm soát chất lượng và chi phí của dữ liệu lịch sử

Việc lưu nhiều phiên bản và snapshot mở rộng khả năng phân tích nhưng tăng chi phí và nguy cơ lỗi. Chất lượng phải được kiểm soát trước khi công bố và khi chuyển tầng lưu trữ.

| Rủi ro | Kiểm tra/biện pháp | Dấu hiệu cần cảnh báo |
| --- | --- | --- |
| SCD Type 2 chồng lấn | Mỗi `store_id` có tối đa một phiên bản hợp lệ tại từng thời điểm | Một fact nối vào hai dòng dimension, tổng doanh thu bị nhân |
| SCD Type 2 có khoảng trống | Kiểm tra tính liên tục nếu nghiệp vụ đòi hỏi, hoặc ghi trạng thái chưa biết | Fact không khớp dimension tại ngày bán |
| Snapshot thiếu ngày/cuối kỳ | Kiểm tra khóa `store_id + sku_id + snapshot_date`, thời điểm chốt, độ mới nguồn | Tồn kho cuối tháng hiển thị null hoặc số cũ không cảnh báo |
| Snapshot bị đếm trùng | Có quy tắc chọn phiên bản snapshot cho cùng khóa+mốc | Tổng kho tăng bất thường do hai bản chụp |
| Dữ liệu đến muộn | Theo dõi `event_time`, `ingested_at`, watermark và phân vùng tính lại | Số kỳ cũ thay đổi mà không có log |
| Retention gây đứt lịch sử | Kiểm thử truy vấn và khả năng tái dựng sau khi lưu trữ/xóa | Dashboard YoY/YTD mất kỳ gốc hoặc không thể đối soát |
| Xóa không hết bản sao | Có danh mục phụ thuộc, export, cache và backup, cơ chế xử lý được phê duyệt | Dữ liệu đã hết hạn vẫn xuất hiện ở nơi khác |
| Chi phí tăng | Phân vùng, clustering/index theo khả năng nền tảng, nén, tổng hợp thích hợp | Quét toàn bộ lịch sử cho một báo cáo ngày |

### 8.1. Không hy sinh tính đúng để tiết kiệm dung lượng

Có thể lưu fact chi tiết 36 tháng và tổng hợp theo tháng dài hơn, nhưng phải công bố **mức chi tiết còn truy vấn được**. Nếu đã xóa dữ liệu dòng bán, báo cáo tổng hợp tháng không thể tự phục hồi phân tích theo SKU/đơn khi những chiều đó không được giữ. Nếu giữ lịch sử vùng nhưng xóa toàn bộ bảng mapping theo hiệu lực, tổng cũ có thể không còn tái tính nhất quán.

Tương tự, bảng snapshot cuối ngày có thể rất lớn theo số SKU và cửa hàng. Có thể phân vùng theo ngày, chỉ nạp SKU đang theo dõi và dùng chính sách lưu hằng ngày/gộp hằng tháng. Nhưng nếu yêu cầu kiểm toán cần chứng minh số dư của mọi ngày, việc xóa snapshot hằng ngày sau một tháng có thể **không đáp ứng** yêu cầu đó. Quyết định phải đến từ nhu cầu và chính sách đã xác nhận.

## 9. Quy trình thiết kế và vận hành một kho lịch sử có thể truy vết

```mermaid
flowchart TD
    A[Khảo sát KPI và câu hỏi lịch sử] --> B[Chốt grain, khóa, event time, valid time]
    B --> C[Chọn SCD, fact sự kiện và periodic snapshot]
    C --> D[Thiết kế raw/CDC, phiên bản, mốc chốt]
    D --> E[Thiết lập nạp gia tăng và xử lý dữ liệu muộn]
    E --> F[Kiểm tra khoảng hiệu lực, khóa và tổng số liệu]
    F --> G{Nghiệm thu đúng?}
    G -->|Chưa| E
    G -->|Đạt| H[Công bố mart, KPI và data_as_of]
    H --> I[Áp retention theo dataset và dependency]
    I --> J[Giám sát lưu trữ, truy vấn, xóa và khôi phục]
```

Một lần nạp nên lưu **run manifest** tối thiểu:

| Metadata | Công dụng |
| --- | --- |
| `run_id`, phiên bản mã/quy tắc | Chứng minh đợt nào tạo và công bố dữ liệu |
| `source_window_start/end`, `data_as_of` | Biết mốc nguồn được bao phủ |
| `business_date` hoặc vùng phân vùng ảnh hưởng | Biết KPI của kỳ nào cần tính lại |
| Số dòng raw, cập nhật, xóa, fact và snapshot | Đối soát hành trình dữ liệu |
| Số khóa SCD không khớp/chồng lấn | Phát hiện join sai trước khi công bố |
| Tổng KPI trước/sau điều chỉnh, lý do điều chỉnh | Giải thích restatement |
| Mốc thành công và trạng thái kiểm tra | Ngăn dashboard hiểu một lần nạp dở là đã hoàn tất |
| Phiên bản retention policy và hành động archive/delete | Chứng minh tuân thủ vòng đời |

**Quy tắc phát hành:** chỉ nâng `last_successful_refresh` cho số liệu báo cáo khi dữ liệu và các kiểm tra bắt buộc hoàn tất. Nếu nguồn hoặc snapshot chưa được chốt, có thể dùng bản đã xác minh gần nhất **kèm nhãn thời điểm dữ liệu** hoặc đánh dấu chưa hoàn chỉnh theo chính sách nghiệp vụ.

### 9.1. Checklist nghiệm thu nhanh

1. **Lịch sử:** Có thể xác định thuộc tính tại thời điểm phát sinh và phân biệt với thuộc tính hiện tại.
2. **Grain và khóa:** Một dòng fact khớp đúng một phiên bản SCD tại event time; một khóa snapshot tại mốc chốt không nhân đôi.
3. **Ảnh chụp:** KPI số dư cuối kỳ không bị cộng theo ngày; thiếu ảnh chụp được phân biệt với số 0.
4. **Thời gian:** Múi giờ, mốc hiệu lực, biên khoảng và ngày công bố nhất quán.
5. **Điều chỉnh lịch sử:** Dữ liệu đến muộn, thay đổi vùng và KPI restatement có run ID và phạm vi nạp lại.
6. **Retention:** Mỗi lớp có thời hạn, mốc tính tuổi, chủ sở hữu, ngoại lệ và cách xử lý bản sao/backup.
7. **Khả năng tái hiện:** Có nguồn gốc, phiên bản rule/code, mốc chốt và dữ liệu còn đủ để đối soát theo yêu cầu.
8. **Bảo mật:** Snapshot, raw và log không lộ thông tin nhạy cảm không cần thiết; phân quyền và lịch xóa được áp dụng.

## 10. Bài thực hành và phần tự đối chiếu

**Tình huống độc lập:** Một doanh nghiệp lưu cửa hàng H01 thuộc vùng Đông từ ngày 01/01/2026 đến **trước 15/12/2026** và chuyển sang vùng Tây từ **00:00 ngày 15/12/2026** theo giờ Việt Nam. Hai đơn hoàn tất tại H01 có doanh thu thuần lần lượt **500.000 VND ngày 14/12** và **700.000 VND ngày 16/12**. Kho đồng thời có ảnh chụp cuối ngày tồn kho SKU K01 tại H01: **60 sản phẩm ngày 29/11**, **45 ngày 30/11**, **50 ngày 01/12**. Hệ thống cần giữ báo cáo chi tiết theo ngày trong 24 tháng và có yêu cầu xem xu hướng tháng trong 48 tháng, nhưng chưa có quyết định chính thức về thời hạn lưu raw và snapshot.

Hãy thực hiện:

1. Thiết kế hai dòng **SCD Type 2** cho H01, nêu khóa nghiệp vụ, khóa thay thế và khoảng hiệu lực nửa mở.
2. Tính doanh thu theo **vùng tại ngày bán** và theo **vùng hiện tại**; giải thích vì sao số tổng không thay đổi.
3. Xác định tồn kho cuối tháng 11 của K01 và giải thích vì sao không cộng các ảnh chụp ngày 29 và 30/11.
4. Đề xuất chính sách giữ raw, fact ngày, snapshot ngày và tổng hợp tháng, với mốc tính tuổi và điều kiện phải phê duyệt; nêu rủi ro nếu raw chỉ giữ 12 tháng.
5. Nêu ít nhất năm kiểm tra để ngăn trùng phiên bản SCD, thiếu snapshot, mất lịch sử khi xóa, KPI sai khi nạp dữ liệu muộn và lệch số đã công bố.

**Tự đối chiếu sau khi tự làm:**

- SCD Type 2 gồm **Đông** hiệu lực từ 01/01/2026 đến trước 15/12/2026 và **Tây** hiệu lực từ 15/12/2026 trở đi; mỗi phiên bản có khóa thay thế riêng, cùng khóa nghiệp vụ H01.
- Theo vùng tại ngày bán: **Đông 500.000 VND**, **Tây 700.000 VND**. Theo vùng hiện tại: **Tây 1.200.000 VND**, Đông 0; tổng đều là **1.200.000 VND** vì chỉ thay cách phân nhóm, không tự thêm hoặc loại giao dịch.
- Tồn kho cuối tháng 11 là **45 sản phẩm** nếu ảnh chụp cuối ngày 30/11 đầy đủ; không phải `60 + 45 = 105`. Nếu dữ liệu ngày 30/11 chưa xác nhận, phải ghi rõ trạng thái thay vì mặc định 45.
- Nhu cầu xem 48 tháng **không tự quyết định** phải giữ raw 48 tháng, nhưng nếu raw chỉ giữ 12 tháng thì có thể không **tính lại** số lịch sử theo quy tắc mới cho các kỳ xa hơn. Cần quyết định về dữ liệu tái tạo, mức chi tiết, snapshot, backup, quyền riêng tư và phê duyệt chính sách trước khi xóa.
- Kiểm tra phải bao gồm khoảng hiệu lực SCD không chồng lấn, fact khớp một phiên bản, snapshot ngày đích duy nhất/đúng mốc, đối soát tổng theo phiên bản báo cáo, và thử truy xuất/khôi phục sau khi chuyển dữ liệu sang kho lưu trữ.

**Ghi nhớ:** Kho dữ liệu BI có lịch sử đáng tin không chỉ vì “có lưu nhiều năm”, mà vì **phân biệt đúng thời gian, giữ đúng phiên bản thuộc tính, chọn đúng ảnh chụp theo KPI, ghi nhận điều chỉnh và kiểm soát được việc lưu trữ/xóa**. Đây là cơ sở để số liệu cũ vẫn có thể giải thích khi doanh nghiệp đổi tổ chức, công cụ báo cáo hoặc định nghĩa chỉ số.
