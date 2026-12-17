# Phân biệt trường tính toán ở nguồn dữ liệu với trường riêng của biểu đồ

## 1. Vì sao cần chọn đúng nơi tạo calculated field?

Trong Data Studio (trước đây là Looker Studio, và ban đầu là Google Data Studio), calculated field cho phép tạo dimension hoặc metric mới từ các trường đã có. Ví dụ, từ doanh thu gộp, giảm giá và hoàn tiền, người phân tích có thể tính doanh thu thuần; từ doanh thu và chi phí quảng cáo, họ có thể tính ROAS.

Calculated field có thể được tạo ở hai nơi:

- **Data source calculated field:** tạo trong data source, có thể dùng lại trong mọi report sử dụng data source đó.
- **Chart-specific calculated field:** tạo trực tiếp trong một biểu đồ của report, chỉ tồn tại ở biểu đồ đó.

Vị trí tạo field quyết định phạm vi tái sử dụng, quyền cần có, khả năng dùng với blended data và cách quản lý công thức. Chọn sai nơi có thể khiến người dùng phải sao chép công thức vào nhiều biểu đồ, hoặc không thể dùng một trường trong blend như mong muốn.

Bài này giải thích sự khác biệt, hướng dẫn tạo từng loại, trình bày giới hạn quan trọng và dùng ví dụ bán hàng kết hợp chi phí quảng cáo để xác định khi nào nên dùng mỗi loại.

Đây là bài thuộc chương **Data Studio (Looker Studio)** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt calculated field ở cấp data source và chart.
2. Chọn nơi tạo field dựa trên phạm vi tái sử dụng và loại dữ liệu.
3. Tạo calculated field dùng chung cho nhiều report.
4. Tạo calculated field riêng cho một biểu đồ.
5. Hiểu quyền chỉnh sửa cần thiết và tùy chọn Field Editing in Reports.
6. Nhận biết giới hạn khi dùng calculated field với blended data.
7. Viết công thức đúng mức tổng hợp và kiểu dữ liệu.
8. Đối soát kết quả bằng bảng dữ liệu mẫu và kiểm tra chart.

## 2. Hai cấp độ calculated field

### 2.1. Calculated field ở data source

Field được tạo trong data source có thể được dùng như một field thông thường trong các report sử dụng data source đó. Người dùng có thể:

- Chọn field trong biểu đồ.
- Dùng field trong control và filter.
- Dùng field trong các calculated field khác.
- Tái sử dụng cùng định nghĩa ở nhiều trang hoặc report kết nối tới data source.

Muốn tạo hoặc sửa loại field này, người dùng phải có quyền chỉnh sửa data source.

### 2.2. Calculated field riêng của chart

Chart-specific calculated field được tạo ngay trong cấu hình một biểu đồ. Field chỉ tồn tại ở chart nơi nó được tạo.

Loại này phù hợp khi:

- Công thức chỉ có ý nghĩa với một biểu đồ hoặc một phần báo cáo.
- Người tạo report không có quyền chỉnh sửa data source nhưng có quyền sửa report.
- Công thức cần dùng các trường từ blended data.
- Cần áp dụng custom value format ngay khi tạo field.

Muốn tạo chart-specific calculated field, data source phải bật **Field Editing in Reports** và người tạo phải có quyền chỉnh sửa report.

### 2.3. Bảng so sánh

| Tiêu chí | Data source calculated field | Chart-specific calculated field |
|---|---|---|
| Nơi tạo | Trong data source | Trong cấu hình một chart |
| Phạm vi | Mọi report dùng data source | Chỉ chart đã tạo field |
| Quyền cần có | Edit data source | Edit report và Field Editing in Reports được bật |
| Dùng trong blended data | Không dùng trực tiếp | Có thể dùng với blended data |
| Dùng trong calculated field khác | Có thể được tham chiếu | Không thể tham chiếu chart-specific field khác |
| Dùng trong control/filter | Có thể dùng như field thông thường | Phạm vi giới hạn ở chart |
| Custom value format khi tạo | Không | Có |
| Quản lý công thức | Tập trung ở data source | Nằm trong từng chart |

Quy tắc quan trọng: **nếu công thức là định nghĩa dùng chung, đặt ở data source; nếu công thức chỉ phục vụ một chart hoặc cần blended data, đặt ở chart.**

## 3. Dữ liệu mẫu

Giả sử nhóm BI kết nối một data source bán hàng có grain một dòng cho mỗi đơn hàng:

| Order ID | Order Date | Campaign | Order Status | Gross Sales | Discount Amount | Refund Amount |
|---|---|---|---|---:|---:|---:|
| O-001 | 2026-01-01 | Search | Completed | 1.000 | 50 | 0 |
| O-002 | 2026-01-01 | Social | Completed | 800 | 80 | 0 |
| O-003 | 2026-01-02 | Search | Completed | 1.200 | 0 | 100 |
| O-004 | 2026-01-02 | Social | Refunded | 500 | 50 | 450 |
| O-005 | 2026-01-03 | Search | Completed | 600 | 30 | 0 |

Đơn vị tiền trong ví dụ là nghìn VND. Doanh thu thuần của mỗi đơn được định nghĩa:

```text
Net Sales = Gross Sales - Discount Amount - Refund Amount
```

Kết quả theo từng đơn:

| Order ID | Net Sales |
|---|---:|
| O-001 | 950 |
| O-002 | 720 |
| O-003 | 1.100 |
| O-004 | 0 |
| O-005 | 570 |
| **Tổng** | **3.340** |

Một nguồn quảng cáo riêng có grain một dòng cho mỗi ngày-campaign:

| Date | Campaign | Ad Cost |
|---|---|---:|
| 2026-01-01 | Search | 200 |
| 2026-01-01 | Social | 180 |
| 2026-01-02 | Search | 250 |
| 2026-01-02 | Social | 100 |
| 2026-01-03 | Search | 150 |

Tổng chi phí quảng cáo là 880. Khi kết hợp doanh thu và chi phí quảng cáo, cần ghép theo Date và Campaign, đồng thời bảo đảm mỗi nguồn được tổng hợp đúng grain trước khi blend.

## 4. Tạo calculated field ở data source

Data source field thích hợp khi công thức là định nghĩa chuẩn mà nhiều biểu đồ hoặc report cần dùng.

### 4.1. Các bước tạo

1. Mở report có kết nối tới data source.
2. Chọn **Resource > Manage added data sources** hoặc mở data source từ danh sách nguồn dữ liệu.
3. Chọn **Edit** để mở data source.
4. Chọn **ADD A FIELD**.
5. Chọn **Add calculated field**.
6. Nhập tên field và công thức.
7. Kiểm tra kiểu dữ liệu và aggregation.
8. Chọn **Save** để lưu field vào data source.

Calculated field sẽ xuất hiện trong danh sách field của data source, thường có biểu tượng fx. Tất cả report sử dụng data source đó có thể dùng field mới.

### 4.2. Ví dụ: tạo Net Sales dùng chung

Tạo field:

- Name: Net Sales
- Formula:

```text
Gross Sales - Discount Amount - Refund Amount
```

Đây là công thức row-level: với mỗi dòng đơn hàng, lấy doanh thu gộp trừ giảm giá và hoàn tiền. Các trường đầu vào phải là giá trị số chưa tổng hợp ở cấp bản ghi (unaggregated numeric dimensions). Kết quả là một trường số ở cấp dòng; khi đưa vào chart, chọn aggregation Sum để cộng doanh thu thuần của các dòng trong phạm vi đang xem.

Kết quả theo dữ liệu mẫu là 3.340 nghìn VND.

Field Net Sales có thể được sử dụng trong nhiều chart:

- Scorecard tổng doanh thu thuần.
- Time series doanh thu theo ngày.
- Bar chart doanh thu theo campaign.
- Bảng doanh thu theo mã đơn hàng.
- Filter hoặc control nếu cần lọc theo giá trị field.

Khi định nghĩa doanh thu thuần thay đổi, chỉnh sửa một lần ở data source sẽ cập nhật logic cho các report đang dùng nguồn đó. Vì vậy, cần review ảnh hưởng trước khi thay đổi công thức dùng chung.

### 4.3. Ví dụ: phân loại trạng thái đơn

Một calculated dimension có thể phân loại giá trị văn bản:

```text
CASE
  WHEN Order Status = "Completed" THEN "Hoàn tất"
  WHEN Order Status = "Refunded" THEN "Đã hoàn tiền"
  WHEN Order Status = "Cancelled" THEN "Đã hủy"
  ELSE "Khác"
END
```

Đặt tên field là Nhóm trạng thái đơn. Vì công thức trả về văn bản, kiểu dữ liệu của field là Text. Field có thể dùng trong biểu đồ, filter và các report cùng data source.

Một dimension phân nhóm campaign có thể dùng công thức tương tự:

```text
CASE
  WHEN Campaign = "Search" THEN "Tìm kiếm"
  WHEN Campaign = "Social" THEN "Mạng xã hội"
  ELSE "Khác"
END
```

### 4.4. Quyền và ảnh hưởng

Người tạo hoặc sửa calculated field ở data source phải có quyền edit data source. Người chỉ có quyền edit report nhưng không có quyền edit data source sẽ không thể thay đổi định nghĩa dùng chung.

Thay đổi ở data source ảnh hưởng tới mọi chart và report dùng field đó. Trước khi đổi công thức, cần kiểm tra:

- Report nào đang sử dụng field.
- Aggregation và filter nào phụ thuộc field.
- Kiểu dữ liệu và định dạng có thay đổi không.
- Các calculated field khác có tham chiếu field này không.

## 5. Tạo calculated field riêng cho chart

Chart-specific field phù hợp khi công thức chỉ phục vụ một chart hoặc cần kết hợp dữ liệu đã blend.

### 5.1. Các bước tạo

1. Mở report ở chế độ Edit.
2. Chọn chart cần chỉnh sửa hoặc thêm chart mới.
3. Trong tab **Setup** của Properties panel, chọn **+ Add dimension** hoặc **+ Add metric**.
4. Ở cuối danh sách field, chọn **+ Add a field**.
5. Nhập tên field và công thức.
6. Chọn **Apply**.
7. Kiểm tra Type, Aggregation, Display Format và các tùy chọn hiển thị.

Field được lưu trong cấu hình chart. Nếu tạo chart khác, field không tự xuất hiện trong chart đó.

### 5.2. Ví dụ: tỷ lệ doanh thu thuần trên doanh thu gộp

Giả sử biểu đồ cần hiển thị tỷ lệ doanh thu thuần trên doanh thu gộp. Tạo chart-specific metric:

```text
SUM(Net Sales) / SUM(Gross Sales)
```

Với dữ liệu mẫu:

```text
Net Sales = 3.340
Gross Sales = 4.100
Net Sales Rate = 3.340 / 4.100 = 81,46%
```

Đặt kiểu hiển thị là Percent. Công thức này chỉ cần cho một scorecard trong report thì có thể để ở chart; nếu nhiều chart hoặc report cùng cần chỉ số này, cân nhắc tạo một field chuẩn ở data source (nếu không dùng blended data).

Lưu ý về aggregation: ví dụ giả định Gross Sales và Net Sales là các giá trị số ở cấp giao dịch có thể cộng. Nếu connector cung cấp metric đã được tổng hợp sẵn, không tự bọc thêm SUM khi công thức hoặc connector không hỗ trợ tái tổng hợp. Hãy kiểm tra aggregation mặc định và kiểu field trước khi viết công thức.

### 5.3. Chart-specific field không thể tham chiếu chart-specific field khác

Giả sử trong cùng chart đã tạo hai field riêng:

- Net Sales Total
- Gross Sales Total

Không thể tạo một chart-specific field mới rồi tham chiếu hai chart-specific field trên theo tên để tính tỷ lệ. Nếu cần dùng lại công thức trung gian, có thể:

- Đưa logic dùng chung vào data source calculated field, nếu dữ liệu không phải blended data.
- Viết lại biểu thức cần thiết trực tiếp trong công thức chart-specific.
- Chuyển logic về hệ thống nguồn nếu cần dùng chung ở quy mô lớn.

Chart-specific calculated field có thể tham chiếu data source calculated field trong ngữ cảnh không bị giới hạn bởi blended data, nhưng không thể tham chiếu một chart-specific calculated field khác.

## 6. Khác biệt quan trọng khi dùng blended data

Blended data kết hợp dữ liệu từ hai hoặc nhiều nguồn trong một chart. Ví dụ, nhóm BI muốn so sánh doanh thu bán hàng với chi phí quảng cáo theo ngày và campaign.

Data source calculated field không thể được sử dụng trực tiếp với blended data. Khi cần tính toán dựa trên dữ liệu đã blend, hãy tạo chart-specific calculated field trong chart sử dụng blend.

### 6.1. Chuẩn bị blend

Nguồn Orders có Date, Campaign, Gross Sales, Discount Amount và Refund Amount.

Nguồn Ads có Date, Campaign và Ad Cost.

Trong Blend Data:

1. Thêm Orders làm bảng thứ nhất.
2. Thêm Ads làm bảng thứ hai.
3. Chọn Date và Campaign làm join keys ở cả hai bảng.
4. Thêm các metric cần thiết từ từng bảng.
5. Kiểm tra join configuration và dữ liệu sau blend.

Điều quan trọng là hai phía phải có grain tương thích. Nếu Orders có nhiều order trong một ngày-campaign và Ads có một dòng cho ngày-campaign, hãy đưa Date và Campaign vào dimensions của từng bảng trong blend, rồi đưa các giá trị bán hàng và chi phí vào metrics. Data Studio tổng hợp từng phía theo các dimensions đã chọn trước khi ghép. Kiểm tra khóa Date × Campaign, dòng thiếu và kết quả sau blend để phát hiện trường hợp join làm nhân bản metric.

### 6.2. Tạo ROAS ở chart level

ROAS (Return on Ad Spend) được tính bằng doanh thu chia chi phí quảng cáo:

```text
ROAS = Net Sales / Ad Cost
```

Vì Net Sales ở blend cần được tính từ các trường nguồn thô, tạo chart-specific field:

```text
CASE
  WHEN Ad Cost = 0 THEN NULL
  ELSE (
    Gross Sales
    - Discount Amount
    - Refund Amount
  ) / Ad Cost
END
```

Tên field: ROAS.

Trong ví dụ này, Gross Sales, Discount Amount, Refund Amount và Ad Cost được thêm vào blend dưới dạng metrics có aggregation Sum. Công thức chart-level sử dụng các giá trị đã được tổng hợp theo dimensions của chart, nên không bọc thêm SUM lần nữa. Nếu connector cung cấp metric đã tổng hợp sẵn, luôn dùng đúng giá trị metric và aggregation mà blend trả về.

Với dữ liệu mẫu:

| Campaign | Net Sales | Ad Cost | ROAS |
|---|---:|---:|---:|
| Search | 2.620 | 600 | 4,37 |
| Social | 720 | 280 | 2,57 |
| **Tổng** | **3.340** | **880** | **3,80** |

ROAS = 3,80 nghĩa là mỗi 1 VND chi phí quảng cáo tạo ra khoảng 3,80 VND doanh thu thuần theo định nghĩa của ví dụ. ROAS không phải lợi nhuận; chỉ số chưa trừ giá vốn, chi phí vận hành và các khoản khác.

### 6.3. Calculated field bên trong từng bảng của blend

Trong giao diện quản lý blend, bạn cũng có thể tạo calculated field trong một bảng cụ thể. Field đó chỉ được tham chiếu các trường thuộc chính bảng đó.

Ví dụ:

- Calculated field trong bảng Orders chỉ dùng Gross Sales, Discount Amount, Refund Amount.
- Calculated field trong bảng Ads chỉ dùng Ad Cost.
- Nếu công thức cần trường từ cả Orders và Ads, tạo chart-specific calculated field ở chart dùng blend.

Điều này giúp xác định đúng nơi đặt logic và tránh tham chiếu field chưa nằm trong bảng tương ứng của blend.

## 7. Phân biệt field dùng chung và field riêng theo phạm vi nghiệp vụ

Một công thức có thể được dùng ở nhiều nơi, nhưng không phải công thức nào cũng cần được đưa vào data source.

| Tình huống | Nơi nên tạo | Lý do |
|---|---|---|
| Doanh thu thuần dùng trong nhiều report | Data source | Định nghĩa dùng chung, cần nhất quán |
| Nhóm trạng thái đơn dùng trong nhiều chart | Data source | Dùng lại trong chart, filter và report |
| Tỷ lệ chỉ xuất hiện ở một scorecard | Chart-specific | Phạm vi hẹp, không cần sửa data source |
| ROAS dùng trường từ blend Orders + Ads | Chart-specific | Công thức dựa trên blended data |
| Một phép thử nhanh trong report nháp | Chart-specific | Thử nghiệm mà không thay đổi data source |
| Metric chuẩn do BI quản trị | Data source hoặc upstream model | Dễ kiểm soát định nghĩa và tái sử dụng |

Nếu cùng một chỉ số xuất hiện ở nhiều chart nhưng công thức vẫn được sao chép ở từng chart, nguy cơ sai khác theo thời gian sẽ tăng. Khi đó nên chuẩn hóa thành data source field hoặc tính ở tầng dữ liệu nguồn.

## 8. Aggregation và kiểu dữ liệu

Calculated field có thể tạo ra dimension hoặc metric. Kiểu dữ liệu phụ thuộc vào các toán tử và hàm trong công thức; có thể cần kiểm tra hoặc điều chỉnh Type sau khi tạo.

### 8.1. Row-level và aggregated formula

Row-level formula tính trên từng bản ghi:

```text
Gross Sales - Discount Amount - Refund Amount
```

Sau đó chart tổng hợp kết quả bằng SUM:

```text
SUM(Net Sales)
```

Aggregated formula tính trên các giá trị đã tổng hợp:

```text
SUM(Gross Sales) - SUM(Discount Amount) - SUM(Refund Amount)
```

Hai công thức có thể cho cùng kết quả nếu chúng dùng cùng tập dòng, cùng quy tắc NULL và cùng aggregation. Nhưng không được tùy tiện trộn dimension với metric hoặc áp dụng hàm tổng hợp lần nữa lên metric đã tổng hợp sẵn.

### 8.2. Không tái tổng hợp metric đã tổng hợp

Một số connector cung cấp metric đã được tổng hợp ở phía nguồn. Ví dụ Sessions của Google Analytics thường đã là metric tổng hợp theo truy vấn. Nếu connector không hỗ trợ tái tổng hợp, công thức SUM(Sessions) có thể báo lỗi hoặc không hợp lệ về ngữ nghĩa.

Trước khi viết công thức:

1. Kiểm tra field là Dimension hay Metric.
2. Kiểm tra aggregation mặc định: Sum, Average, Count, Auto hoặc None.
3. Xác định dữ liệu ở grain giao dịch hay đã tổng hợp.
4. Chỉ dùng SUM, AVG, COUNT hoặc các hàm tổng hợp khi phù hợp với loại dữ liệu.
5. Không cộng một metric đã tổng hợp lần thứ hai.

### 8.3. Không trộn dimension và metric tùy tiện

Một công thức dimension thường trả về text, date hoặc phân loại. Một công thức metric thường trả về số và có aggregation. Không đưa dimension và metric vào cùng hàm nếu hàm không hỗ trợ kiểu kết hợp đó.

Ví dụ phân loại dimension:

```text
CASE
  WHEN Campaign = "Search" THEN "Tìm kiếm"
  WHEN Campaign = "Social" THEN "Mạng xã hội"
  ELSE "Khác"
END
```

Ví dụ metric:

```text
SUM(Gross Sales) - SUM(Discount Amount)
```

Nếu công thức báo lỗi type mismatch, kiểm tra kiểu của từng trường và dùng hàm chuyển đổi kiểu phù hợp như CAST khi được hỗ trợ.

## 9. NULL, chia cho 0 và định dạng giá trị

Trong phép toán, nếu một toán hạng là NULL, kết quả có thể là NULL. Đừng giả định NULL tự động bằng 0.

Ví dụ:

```text
IFNULL(Refund Amount, 0)
```

Có thể dùng IFNULL để thay NULL bằng 0 khi nghiệp vụ xác nhận rằng không có giá trị đồng nghĩa không phát sinh khoản đó.

Với tỷ lệ:

```text
CASE
  WHEN SUM(Ad Cost) = 0 THEN NULL
  ELSE SUM(Net Sales) / SUM(Ad Cost)
END
```

Trả về NULL khi mẫu số bằng 0 giúp tránh hiển thị một tỷ lệ không có ý nghĩa. Nếu nghiệp vụ yêu cầu hiển thị 0, cần thống nhất rõ cách diễn giải.

Custom value formatting cũng khác nhau:

- Data source calculated field không hỗ trợ áp dụng custom value format ngay trong lúc tạo hoặc sửa field ở data source. Có thể định dạng field ở Setup tab của chart.
- Chart-specific calculated field cho phép áp dụng custom value format trong quá trình tạo.
- Định dạng hiển thị không thay đổi giá trị số được tính.

Ví dụ ROAS nên hiển thị dạng số lần như 4,37x; Net Sales nên hiển thị theo tiền tệ VND; Net Sales Rate nên hiển thị phần trăm.

## 10. Quyền chỉnh sửa và cài đặt Field Editing in Reports

Để tạo hoặc sửa calculated field:

| Vị trí | Quyền cần có | Cài đặt liên quan |
|---|---|---|
| Data source | Có quyền edit data source | Quyền chỉnh sửa nguồn dữ liệu |
| Chart-specific | Có quyền edit report | Field Editing in Reports phải được bật trong data source |

Nếu người dùng không thấy tùy chọn Add a field ở chart:

1. Xác nhận report đang ở chế độ Edit.
2. Xác nhận người dùng có quyền chỉnh sửa report.
3. Kiểm tra data source có bật Field Editing in Reports.
4. Kiểm tra loại connector và quyền của tài khoản.

Nếu người dùng không thể sửa field ở data source, cần kiểm tra quyền chỉnh sửa data source hoặc quyền sở hữu nguồn dữ liệu.

## 11. Cách chỉnh sửa và tái sử dụng

### 11.1. Sửa data source calculated field

1. Mở data source ở chế độ Edit.
2. Tìm field có biểu tượng fx.
3. Chọn biểu tượng fx cạnh tên field.
4. Sửa công thức hoặc tên.
5. Lưu và kiểm tra các report đang dùng field.

### 11.2. Sửa chart-specific calculated field

1. Mở report ở chế độ Edit.
2. Chọn đúng chart.
3. Mở tab Setup.
4. Tìm field có biểu tượng fx trong danh sách dimension hoặc metric.
5. Chọn fx để sửa công thức.
6. Chọn Apply và kiểm tra kết quả.

### 11.3. Sao chép chart

Khi sao chép chart có chart-specific calculated field, bản sao giữ các calculated field đã định nghĩa trong chart gốc. Tuy nhiên, đây là bản sao công thức, không phải một field dùng chung. Nếu sửa công thức ở chart gốc, chart đã sao chép không tự động nhận thay đổi.

Với công thức cần quản trị tập trung, hãy đưa về data source nếu phù hợp hoặc tính ở tầng dữ liệu nguồn.

## 12. Quy trình lựa chọn

Trước khi tạo calculated field, trả lời lần lượt:

1. Công thức có cần dùng trong nhiều chart hoặc nhiều report không?
2. Có cần dùng field trong filter, control hoặc calculated field khác không?
3. Công thức có cần tham chiếu dữ liệu từ blend không?
4. Người thực hiện có quyền edit data source không?
5. Công thức có phụ thuộc aggregation hoặc định dạng riêng của chart không?

Quyết định:

| Câu trả lời | Hướng xử lý |
|---|---|
| Dùng lại ở nhiều report và không cần blend | Tạo ở data source |
| Dùng trong filter/control và nhiều calculated field khác | Ưu tiên data source |
| Chỉ dùng ở một chart | Chart-specific |
| Cần kết hợp trường từ nhiều nguồn trong blend | Chart-specific |
| Không có quyền sửa data source nhưng có quyền sửa report | Chart-specific nếu Field Editing in Reports được bật |
| Là metric chuẩn có nhiều hệ thống cùng dùng | Cân nhắc tính ở tầng dữ liệu nguồn hoặc data source dùng chung |

## 13. Quy trình kiểm thử calculated field

### Bước 1: Kiểm tra dữ liệu đầu vào

Xác minh kiểu dữ liệu của từng field, grain của nguồn, NULL và giá trị thiếu, aggregation mặc định, trường hợp giá trị âm, bằng 0 hoặc ngoại lệ.

### Bước 2: Tính tay trên một tập dữ liệu nhỏ

Với ví dụ doanh thu:

- O-001: 1.000 - 50 - 0 = 950.
- O-002: 800 - 80 - 0 = 720.
- O-003: 1.200 - 0 - 100 = 1.100.
- O-004: 500 - 50 - 450 = 0.
- O-005: 600 - 30 - 0 = 570.
- Tổng: 3.340.

### Bước 3: Kiểm tra ở nhiều chart

Nếu field ở data source, dùng cùng field trong scorecard, table, time series và bar chart. Kết quả cần thống nhất khi cùng filter, date range và aggregation.

Nếu field ở chart, kiểm tra đúng chart đó và không giả định field tự xuất hiện ở chart khác.

### Bước 4: Kiểm tra blend

Với blend Orders và Ads:

- Kiểm tra join keys Date và Campaign.
- Đảm bảo mỗi bảng được tổng hợp ở cùng grain trước khi ghép.
- So sánh tổng doanh thu, tổng chi phí quảng cáo và ROAS.
- Kiểm tra campaign hoặc ngày không có dữ liệu ở một phía.
- Kiểm tra NULL và mẫu số bằng 0.

### Bước 5: Kiểm tra thay đổi định nghĩa

Nếu sửa data source field, mở các report quan trọng để kiểm tra ảnh hưởng. Nếu sửa chart-specific field, kiểm tra chart hiện tại và các chart được sao chép từ trước.

## 14. Lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Field chỉ xuất hiện trong một chart | Đã tạo ở chart level | Tạo lại ở data source nếu cần dùng chung |
| Không tạo được field trong data source | Thiếu quyền edit data source | Xin quyền phù hợp hoặc dùng chart-specific field |
| Không thấy Add a field trong chart | Field Editing in Reports bị tắt hoặc thiếu quyền edit report | Kiểm tra cài đặt data source và quyền report |
| Không dùng được data source calculated field với blend | Giới hạn của blended data | Tạo chart-specific field từ các trường được đưa vào blend |
| Chart-specific field không dùng được trong chart khác | Field chỉ thuộc chart đã tạo | Chuyển logic dùng chung về data source hoặc upstream |
| Không tham chiếu được chart-specific field khác | Chart-specific calculated fields không thể lồng tham chiếu nhau | Viết lại biểu thức hoặc tạo data source field |
| Công thức báo lỗi re-aggregation | Đang tổng hợp lại metric đã tổng hợp | Kiểm tra aggregation của connector và bỏ phép tổng hợp thừa |
| Công thức báo type mismatch | Trộn kiểu Text, Number, Date không phù hợp | Kiểm tra kiểu dữ liệu và chuyển đổi khi cần |
| Tỷ lệ trả NULL | Mẫu số NULL hoặc bằng 0 | Xác định quy tắc xử lý NULL/zero |
| ROAS sau blend quá cao | Join keys hoặc grain gây nhân bản doanh thu/chi phí | Đối chiếu từng nguồn theo Date × Campaign trước blend |
| Tổng doanh thu khác nhau giữa chart | Filter, date range hoặc aggregation không giống nhau | Chuẩn hóa điều kiện và kiểm tra grain |
| Sửa một field làm nhiều report thay đổi | Đó là data source calculated field dùng chung | Review tác động trước khi sửa |

## 15. Bài thực hành độc lập: chọn cấp độ calculated field

**Tình huống giả định riêng:** nhóm BI có data source Orders và data source Ads. Người dùng cần doanh thu thuần dùng trong nhiều report, một tỷ lệ hiển thị riêng ở scorecard và ROAS kết hợp dữ liệu bán hàng với quảng cáo.

### 15.1. Dữ liệu Orders

| Order ID | Date | Campaign | Order Status | Gross Sales | Discount Amount | Refund Amount |
|---|---|---|---|---:|---:|---:|
| O-001 | 2026-01-01 | Search | Completed | 1.000 | 50 | 0 |
| O-002 | 2026-01-01 | Social | Completed | 800 | 80 | 0 |
| O-003 | 2026-01-02 | Search | Completed | 1.200 | 0 | 100 |
| O-004 | 2026-01-02 | Social | Refunded | 500 | 50 | 450 |
| O-005 | 2026-01-03 | Search | Completed | 600 | 30 | 0 |

### 15.2. Dữ liệu Ads

| Date | Campaign | Ad Cost |
|---|---|---:|
| 2026-01-01 | Search | 200 |
| 2026-01-01 | Social | 180 |
| 2026-01-02 | Search | 250 |
| 2026-01-02 | Social | 100 |
| 2026-01-03 | Search | 150 |

### 15.3. Nhiệm vụ

1. Tạo data source calculated field Net Sales.
2. Tạo dimension Campaign Group bằng CASE.
3. Dùng Net Sales trong scorecard, table và time series.
4. Tạo chart-specific field tính tỷ lệ Net Sales trên Gross Sales cho một scorecard.
5. Blend Orders và Ads theo Date + Campaign.
6. Tạo chart-specific field ROAS từ các trường trong blend.
7. Giải thích vì sao không thể dùng trực tiếp data source calculated field trong blend.
8. Xác định quyền cần có để tạo từng loại field.
9. Kiểm tra trường hợp Ad Cost bằng 0.
10. Đối chiếu tổng theo campaign và toàn bộ dữ liệu.

### 15.4. Gợi ý tự đối chiếu

**Net Sales**

| Campaign | Net Sales |
|---|---:|
| Search | 2.620 |
| Social | 720 |
| **Tổng** | **3.340** |

**Ad Cost**

| Campaign | Ad Cost |
|---|---:|
| Search | 600 |
| Social | 280 |
| **Tổng** | **880** |

**ROAS**

| Campaign | ROAS |
|---|---:|
| Search | 4,37 |
| Social | 2,57 |
| **Tổng** | **3,80** |

Net Sales là định nghĩa dùng chung nên phù hợp với data source. ROAS cần trường từ hai nguồn đã blend nên phù hợp với chart-specific field.

## 16. Checklist trước khi phát hành

- [ ] Đã xác định calculated field cần dùng chung hay chỉ cho một chart.
- [ ] Đã chọn đúng data source level hoặc chart level.
- [ ] Data source field có tên, kiểu dữ liệu và aggregation đúng.
- [ ] Công thức được kiểm tra với dữ liệu mẫu.
- [ ] Đã kiểm tra NULL, zero và giá trị ngoại lệ.
- [ ] Không tái tổng hợp metric đã được tổng hợp sẵn.
- [ ] Không trộn dimension và metric sai kiểu.
- [ ] Nếu dùng blend, đã tạo công thức ở chart level.
- [ ] Join keys và grain của từng bảng trong blend đã được kiểm tra.
- [ ] Chart-specific field không tham chiếu chart-specific field khác.
- [ ] Quyền edit data source/report và Field Editing in Reports đã được xác nhận.
- [ ] Đã kiểm tra định dạng Number, Currency hoặc Percent.
- [ ] Đã so sánh kết quả giữa các chart dùng cùng data source field.
- [ ] Đã kiểm tra ảnh hưởng khi sửa calculated field dùng chung.
- [ ] Đã lưu mô tả công thức và owner của metric quan trọng.

## 17. Tài liệu tham khảo

- Google Cloud Looker Studio: [About calculated fields](https://docs.cloud.google.com/data-studio/about-calculated-fields)
- Google Cloud Looker Studio: [Add, edit, and troubleshoot calculated fields](https://docs.cloud.google.com/data-studio/add-edit-and-troubleshoot-calculated-fields)
- Google Cloud Looker Studio: [Create, edit, and manage blends](https://docs.cloud.google.com/data-studio/create-edit-and-manage-blends)
- Google Cloud Looker Studio: [Create a ratio field based on filtered metrics](https://docs.cloud.google.com/data-studio/tutorial-create-a-ratio-field-based-on-filtered-metrics)
- Google Cloud Looker Studio: [Model your data](https://docs.cloud.google.com/data-studio/model-your-data)

**Kết luận:** Data source calculated field là nơi phù hợp cho định nghĩa chuẩn cần dùng lại trong nhiều report, filter và calculated field khác. Chart-specific calculated field phù hợp với phép tính chỉ phục vụ một chart hoặc cần dữ liệu blended. Trước khi quyết định, hãy kiểm tra quyền chỉnh sửa, aggregation, khả năng tái sử dụng, grain của nguồn và kết quả đối soát. Đặt công thức đúng nơi giúp báo cáo nhất quán, dễ bảo trì và giảm sai lệch giữa các biểu đồ.
