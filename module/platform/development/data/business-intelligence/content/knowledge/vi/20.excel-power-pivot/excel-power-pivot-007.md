# Tính tỷ lệ và giải thích vì sao tổng cuối bảng khác tổng các tỷ lệ dòng

> **Chương:** Power Pivot trong Excel  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **số đo cộng được (additive measure)** với **tỷ lệ không cộng được (non-additive measure)** trong Power Pivot.
- Giải thích chính xác tại sao **Grand Total của tỷ lệ được tính lại trên bối cảnh tổng**, không nhất thiết bằng tổng hay trung bình các tỷ lệ của những dòng đang nhìn thấy.
- Tính **tỷ lệ đạt mục tiêu (attainment)**, **biên lợi nhuận gộp (gross margin)**, **tỷ trọng trong tổng (share)** và **tỷ lệ chênh mục tiêu**, với tử số và mẫu số đúng nghĩa.
- Thiết kế Data Model có hai bảng fact **doanh thu** và **mục tiêu** cùng dimension **cửa hàng, tháng**, tránh nhân giá trị mục tiêu khi nối bảng.
- Tạo các measure DAX với `SUM`, `DIVIDE`, `CALCULATE`, `VALUES` và áp dụng đúng **filter context** của PivotTable.
- Phân biệt trường hợp Grand Total khác do **trung bình có trọng số** với trường hợp tổng sai vì **mẫu số, grain, quan hệ hoặc bộ lọc không nhất quán**.
- Đối soát số tiền và tỷ lệ tại cấp cửa hàng, vùng, tháng và toàn kỳ; xử lý mẫu số bằng 0, dữ liệu thiếu, quyền truy cập và làm tròn.

## 2. Câu hỏi nghiệp vụ thường gặp

Một PivotTable có ba cửa hàng với tỷ lệ đạt kế hoạch lần lượt **120%**, **80%**, **40%**. Người xem có thể hỏi:

> “Tại sao tổng cuối bảng là 73,33% chứ không phải 240% hay trung bình 80%? Excel có tính sai không?”

Thông thường **không sai**. Mỗi tỷ lệ là **một phép chia**:

`Tỷ lệ đạt kế hoạch = Doanh thu thực tế / Doanh thu mục tiêu`.

Đến dòng tổng, Power Pivot tính lại:

`Tỷ lệ đạt kế hoạch toàn bộ = Tổng doanh thu thực tế / Tổng doanh thu mục tiêu`.

Không có quy tắc nào yêu cầu **cộng các tỷ lệ** hoặc **trung bình các tỷ lệ** khi các cửa hàng có mức mục tiêu khác nhau. Việc lấy tổng tử số chia tổng mẫu số tương đương **trung bình có trọng số theo mẫu số**, với điều kiện các nhóm không chồng lấn và mẫu số hợp lệ.

### 2.1. Khi nào được cộng và khi nào không?

| Loại chỉ số | Ví dụ | Có thể cộng giữa cửa hàng/tháng không? | Vì sao? |
|---|---|---|---|
| **Giá trị cộng được** | Doanh thu thuần, chi phí, lợi nhuận gộp | **Có**, nếu grain và kỳ không chồng lấn | Tổng bằng tổng các giá trị thành phần |
| **Giá trị đếm riêng biệt** | Số đơn duy nhất | **Không luôn**, nếu một đơn xuất hiện ở nhiều nhóm | Cộng distinct count theo nhóm có thể đếm trùng |
| **Tỷ lệ/biên** | Attainment %, gross margin %, conversion rate | **Không** | Mẫu số thay đổi theo bối cảnh tổng |
| **Giá trị bình quân** | Doanh thu/đơn, giá bán bình quân | **Không** | Phải tính lại từ tổng tử số và mẫu số |
| **Số dư tại thời điểm** | Tồn kho cuối ngày | Có thể cộng theo cửa hàng cùng thời điểm, **không** cộng tùy ý qua ngày | Đây là chỉ số bán cộng được theo một số chiều |

**Nguyên tắc:** nếu một measure có dạng `A / B`, hãy hỏi **A và B là gì, có cộng được không, và mẫu số tại cấp tổng là gì?** trước khi quyết định cách hiển thị Grand Total.

## 3. Bộ dữ liệu mẫu: cửa hàng × tháng

### 3.1. Phạm vi và giả định

Ví dụ mô phỏng một doanh nghiệp bán lẻ có ba cửa hàng **HN01, HN02, SG01**, thuộc hai vùng **Bắc** và **Nam**. Phân tích hai tháng **11 và 12/2026**, tính theo kỳ kế toán tháng và múi giờ `Asia/Ho_Chi_Minh`. Mọi giá trị tiền dưới đây có đơn vị **triệu VND**.

- `ActualNet`: doanh thu thuần của những đơn đủ điều kiện ghi nhận theo định nghĩa quản trị, đã tổng hợp theo tháng × cửa hàng.
- `TargetNet`: doanh thu thuần mục tiêu đã được phê duyệt **cùng tháng × cửa hàng**.
- `COGS`: giá vốn tương ứng với `ActualNet` trong cùng phạm vi.
- `GrossProfit = ActualNet − COGS`.
- `Attainment = ActualNet / TargetNet`.
- `GrossMargin = GrossProfit / ActualNet`.
- Các bảng là **số liệu giả lập để học**, không phải kết quả thực tế của một doanh nghiệp.
- Không có đơn hoàn trả, tiền tệ hỗn hợp, giao dịch đến muộn hoặc thay đổi phiên bản trong ví dụ. Thực tế cần xử lý các trường hợp này theo hợp đồng KPI.

Danh mục cửa hàng:

| StoreKey | Vùng |
|---|---|
| HN01 | Bắc |
| HN02 | Bắc |
| SG01 | Nam |

Bảng dữ liệu mẫu đã căn cùng grain tháng × cửa hàng:

| Tháng | StoreKey | ActualNet | TargetNet | COGS | GrossProfit |
|---|---|---:|---:|---:|---:|
| 11/2026 | HN01 | 120 | 100 | 90 | 30 |
| 11/2026 | HN02 | 240 | 300 | 180 | 60 |
| 11/2026 | SG01 | 80 | 200 | 76 | 4 |
| 12/2026 | HN01 | 210 | 200 | 147 | 63 |
| 12/2026 | HN02 | 110 | 200 | 88 | 22 |
| 12/2026 | SG01 | 180 | 400 | 135 | 45 |
| **Toàn kỳ** | | **940** | **1.400** | **716** | **224** |

Trong Data Model chuẩn, **ActualNet/COGS** và **TargetNet** nên nằm ở **hai fact riêng** để kiểm soát đúng nguồn và grain; bảng trên là **bảng trình bày đã ghép theo khóa tháng–cửa hàng** cho người học dễ đối chiếu.

### 3.2. Kiểm tra bằng tay theo tháng

**Tháng 11:**

- Actual = `120 + 240 + 80 = 440` triệu VND.
- Target = `100 + 300 + 200 = 600` triệu VND.
- COGS = `90 + 180 + 76 = 346` triệu VND.
- GrossProfit = `440 − 346 = 94` triệu VND.
- **Attainment = `440/600 ≈ 73,33%`**.
- **GrossMargin = `94/440 ≈ 21,36%`**.

**Tháng 12:**

- Actual = `210 + 110 + 180 = 500` triệu VND.
- Target = `200 + 200 + 400 = 800` triệu VND.
- COGS = `147 + 88 + 135 = 370` triệu VND.
- GrossProfit = `500 − 370 = 130` triệu VND.
- **Attainment = `500/800 = 62,50%`**.
- **GrossMargin = `130/500 = 26,00%`**.

**Gộp cả hai tháng:**

- Actual = `440 + 500 = 940`.
- Target = `600 + 800 = 1.400`.
- GrossProfit = `94 + 130 = 224`.
- **Attainment cả kỳ = `940/1.400 ≈ 67,14%`**.
- **GrossMargin cả kỳ = `224/940 ≈ 23,83%`**.

**Điểm quan trọng:** trung bình đơn giản của Attainment tháng 11 và 12 là `(73,33% + 62,50%)/2 ≈ 67,92%`, **khác** Attainment cả kỳ **67,14%**, vì mục tiêu tháng 12 (**800**) lớn hơn tháng 11 (**600**). Các số phần trăm được tính bằng tỷ lệ gốc đầy đủ trước khi làm tròn.

## 4. Vì sao Grand Total khác tỷ lệ ở từng dòng?

### 4.1. PivotTable riêng tháng 11 theo cửa hàng

| Cửa hàng | Actual | Target | Attainment % | GrossProfit | GrossMargin % |
|---|---:|---:|---:|---:|---:|
| HN01 | 120 | 100 | **120,00%** | 30 | 25,00% |
| HN02 | 240 | 300 | **80,00%** | 60 | 25,00% |
| SG01 | 80 | 200 | **40,00%** | 4 | 5,00% |
| **Grand Total** | **440** | **600** | **73,33%** | **94** | **21,36%** |

Ba phép tổng khác nhau:

1. **Tổng các tỷ lệ dòng:** `120% + 80% + 40% = 240%` — **không** mang nghĩa “đạt 240% kế hoạch toàn công ty”.
2. **Trung bình không trọng số:** `(120% + 80% + 40%)/3 = 80%` — trả lời “trung bình một cửa hàng đạt bao nhiêu phần trăm, mỗi cửa hàng có trọng số ngang nhau”.
3. **Tỷ lệ tổng:** `(120 + 240 + 80)/(100 + 300 + 200) = 440/600 ≈ 73,33%` — trả lời “công ty thực hiện được bao nhiêu phần trăm tổng mục tiêu tiền”.

**Với KPI đạt mục tiêu doanh thu của toàn doanh nghiệp, cách 3 là đúng**, vì mỗi đồng mục tiêu đều đóng góp vào mẫu số chung.

### 4.2. Trung bình có trọng số theo mục tiêu

Với mỗi cửa hàng `i`:

`rᵢ = Actualᵢ / Targetᵢ`, trọng số `wᵢ = Targetᵢ / ΣTarget`.

Khi các Target **dương, có đủ dữ liệu, không chồng lấn**, ta có:

`Attainment tổng = Σ(rᵢ × wᵢ) = ΣActualᵢ / ΣTargetᵢ`.

Đưa số tháng 11 vào:

- HN01: `120% × 100/600 = 20` điểm phần trăm.
- HN02: `80% × 300/600 = 40` điểm phần trăm.
- SG01: `40% × 200/600 = 13,333...` điểm phần trăm.

Cộng các đóng góp đã nhân trọng số:

`20% + 40% + 13,333...% = 73,333...%`.

**Trọng số là Target, không phải tự đặt mỗi cửa hàng bằng 1/3.** Nếu mục tiêu là đo kết quả “cửa hàng điển hình” thì trung bình cửa hàng có thể có ích, nhưng phải **đặt tên riêng** và không dùng thay Attainment tổng.

### 4.3. Với gross margin, trọng số lại khác

GrossMargin của cửa hàng = `GrossProfit / ActualNet`.

Tháng 11:

- HN01: `30/120 = 25%`.
- HN02: `60/240 = 25%`.
- SG01: `4/80 = 5%`.

Tổng ba tỷ lệ = **55%**; trung bình đơn giản = `55%/3 ≈ 18,33%`.

Trong khi đó, **biên gộp công ty**:

`(30 + 60 + 4)/(120 + 240 + 80) = 94/440 ≈ 21,36%`.

Trọng số của gross margin là **ActualNet** (doanh thu thực tế), **không phải TargetNet**. Điều này cho thấy “trung bình có trọng số” đúng hay sai phụ thuộc **mẫu số của chính KPI đang xét**.

### 4.4. So sánh số tổng khi đổi chiều sang tháng

| Nhóm | Actual | Target | Attainment % | GrossProfit | GrossMargin % |
|---|---:|---:|---:|---:|---:|
| Tháng 11 | 440 | 600 | 73,33% | 94 | 21,36% |
| Tháng 12 | 500 | 800 | 62,50% | 130 | 26,00% |
| **Grand Total** | **940** | **1.400** | **67,14%** | **224** | **23,83%** |

Không cộng `73,33 + 62,50` để ra tỷ lệ năm, và không lấy trung bình hai tháng khi Target khác nhau.

### 4.5. Khi nào tổng khác là dấu hiệu lỗi?

Grand Total **được phép khác tổng dòng** đối với tỷ lệ. Nhưng cần điều tra nếu:

- Tổng **Actual**, **Target** hoặc **COGS** khác tổng các cửa hàng/kỳ không chồng lấn.
- Target bị **nhân lên** sau JOIN vì một mục tiêu cửa hàng–tháng khớp nhiều dòng giao dịch.
- Measure dùng `AVERAGE` của tỷ lệ dòng nhưng được gắn nhãn “Attainment tổng”.
- Grand Total ở bối cảnh lọc khác các dòng đang xem do measure cố ý bỏ lọc hoặc có quan hệ sai.
- Công thức tính tỷ lệ trên **các giá trị đã làm tròn**, tạo chênh bất thường.
- Một hoặc nhiều hàng thiếu mẫu số, bằng 0 hoặc nhận mẫu số của nhóm khác.

**Không “sửa” measure tỷ lệ đúng chỉ để Grand Total bằng tổng phần trăm dòng.** Trước tiên kiểm tra hợp đồng KPI và bối cảnh lọc.

## 5. Những kiểu tỷ lệ khác nhau và ý nghĩa Grand Total

| KPI | Tử số | Mẫu số | Cách hiểu cấp tổng |
|---|---|---|---|
| **Attainment %** | ActualNet | TargetNet | Tổng Actual / Tổng Target |
| **GrossMargin %** | GrossProfit | ActualNet | Tổng Profit / Tổng Actual |
| **Variance %** | ActualNet − TargetNet | TargetNet | Tổng chênh / Tổng Target |
| **Average Order Value** | NetRevenue | Distinct OrderCount | Tổng Net / tổng số đơn duy nhất trong bối cảnh |
| **Conversion Rate** | Số lượt chuyển đổi đủ điều kiện | Số lượt truy cập đủ điều kiện | Tổng chuyển đổi / tổng lượt, theo định nghĩa |
| **Store Share of Total %** | Actual của cửa hàng đang xét | Actual của tập tham chiếu | Tổng tỷ trọng các nhóm không chồng lấn thường 100% |
| **MoM Growth %** | Actual hiện tại − Actual kỳ trước | Actual kỳ trước | Phải xác định đầu và cuối phạm vi, không cộng tăng trưởng tháng |
| **Percent of Grand Total** | Measure ở dòng | Measure của tập tham chiếu (Grand Total) | Khác hẳn Attainment nếu mẫu số là Target |

### 5.1. Không nhầm hai tỷ lệ có cùng ký hiệu %

Ở tháng 11, HN01:

- **Attainment** = `120/100 = 120%`: vượt mục tiêu cửa hàng.
- **Tỷ trọng doanh thu trong công ty** = `120/440 ≈ 27,27%`: đóng góp doanh thu công ty.

Hai con số đều là phần trăm nhưng **mẫu số và câu hỏi khác nhau**. Nếu PivotTable dùng tùy chọn **Show Values As → % of Grand Total** cho Actual, nó biểu diễn **tỷ trọng**; điều này **không thay** measure Attainment đã định nghĩa là Actual/Target.

Tỷ trọng doanh thu theo cửa hàng tháng 11 là:

| Cửa hàng | Actual | Tỷ trọng trong Actual tháng 11 |
|---|---:|---:|
| HN01 | 120 | 27,27% |
| HN02 | 240 | 54,55% |
| SG01 | 80 | 18,18% |
| **Grand Total** | **440** | **100,00%** |

Ở đây tổng tỷ trọng bằng 100% **vì mẫu số chung là 440, các nhóm không chồng nhau và phủ hết phạm vi**. Không lấy quy tắc này áp cho Attainment có **mẫu số riêng theo cửa hàng**.

## 6. Thiết kế Data Model trong Power Pivot

### 6.1. Mô hình dữ liệu khuyến nghị

Một triển khai có hai fact:

- `FactSalesStoreMonth`: một dòng **MonthStart × StoreKey**, chứa `ActualNet_mVND` và `COGS_mVND`.
- `FactTargetStoreMonth`: một dòng **MonthStart × StoreKey**, chứa `TargetNet_mVND`.

Hai bảng chiều:

- `DimStore`: một dòng cho mỗi `StoreKey`, có `Region`.
- `DimMonth`: một dòng cho mỗi `MonthStart`, có nhãn tháng/năm và khóa sắp xếp.

~~~mermaid
flowchart LR
    S[DimStore: StoreKey duy nhất] --> F[FactSalesStoreMonth]
    S --> T[FactTargetStoreMonth]
    M[DimMonth: MonthStart duy nhất] --> F
    M --> T
    F --> A[Measures Actual / COGS / GrossProfit]
    T --> B[Measure Target]
    A --> C[Attainment / GrossMargin]
    B --> C
~~~

Các quan hệ được kỳ vọng **một chiều từ dimension sang fact**, với khóa dimension duy nhất và khóa fact tương ứng. Không nối trực tiếp FactSales ↔ FactTarget theo `StoreKey` nếu mỗi nguồn có nhiều tháng; làm vậy có thể tạo quan hệ nhiều-nhiều và nhân giá trị.

**Lưu ý:** trong dữ liệu thật, FactSales thường ở grain dòng hàng/ngày còn FactTarget ở grain tháng–cửa hàng. Khi đó vẫn có thể dùng các dimension phù hợp để lọc cả hai fact, hoặc tổng hợp Actual lên cùng grain mục tiêu trước khi so. **Không ghi Target tháng lên từng dòng giao dịch rồi SUM**.

### 6.2. Quy tắc quan hệ và phân cấp

| Vùng cần kiểm | Cách kiểm tra |
|---|---|
| `DimStore[StoreKey]` | Khóa duy nhất, không trùng, không rỗng |
| `DimMonth[MonthStart]` | Ngày đầu tháng duy nhất, đúng kiểu Date |
| `FactSalesStoreMonth` | Không có hai dòng cùng StoreKey × MonthStart nếu grain quy định một dòng |
| `FactTargetStoreMonth` | Không có hai bản Target cùng khóa kỳ/cửa hàng/phiên bản được chọn |
| Quan hệ | Hai dimension lọc **cả hai fact** trên cùng phạm vi |
| Bộ lọc vùng | Region từ `DimStore`, không dùng cột text vùng không chuẩn hóa riêng từng fact |
| Bộ lọc tháng | Tháng từ `DimMonth`, không dùng tháng chuỗi thiếu năm |
| Quyền và as-of | Không trộn dữ liệu actual/target từ hai snapshot hoặc các quyền khác nhau |

### 6.3. Tránh nhân mẫu số mục tiêu

Giả sử Target tháng 11 HN01 = **100 triệu VND**. Nếu Sales được lưu ở **hai dòng đơn** của HN01 rồi nối Target vào từng dòng, một PivotTable SUM Target có thể ra **200**, khiến Attainment giả giảm từ 120% xuống 60%.

Phải giữ Target trong fact riêng ở grain **tháng × cửa hàng** và tính measure trên đúng nguồn. Chỉ phân bổ mục tiêu xuống dòng đơn/sản phẩm khi có **quy tắc phân bổ chính thức**, và phải kiểm tổng phân bổ bằng mục tiêu gốc.

## 7. Viết measure DAX đúng trong Power Pivot

### 7.1. Những measure nền tảng

Giả định đã nạp bốn bảng vào Excel Data Model với tên/cột đúng như trên. Các công thức DAX dưới đây minh họa cú pháp **measure**; trong một số giao diện tạo measure ký hiệu phân cách tên measure và biểu thức được hệ thống hỗ trợ khác nhau. Tại vùng tính toán Power Pivot, có thể thấy dạng `MeasureName := expression`; trong hộp thoại tạo measure, nhập tên và biểu thức riêng theo giao diện.

~~~dax
Actual Net :=
    SUM ( FactSalesStoreMonth[ActualNet_mVND] )

Target Net :=
    SUM ( FactTargetStoreMonth[TargetNet_mVND] )

COGS :=
    SUM ( FactSalesStoreMonth[COGS_mVND] )

Gross Profit :=
    [Actual Net] - [COGS]

Attainment % :=
    DIVIDE ( [Actual Net], [Target Net] )

Gross Margin % :=
    DIVIDE ( [Gross Profit], [Actual Net] )

Variance :=
    [Actual Net] - [Target Net]

Variance % :=
    DIVIDE ( [Variance], [Target Net] )
~~~

Đây là **tám định nghĩa measure độc lập** để tạo riêng trong Data Model, **không** phải một script DAX nhiều lệnh chạy trong một ô Excel.

`SUM` hoạt động trên cột tiền có thể cộng được; `DIVIDE` tính tỷ lệ theo **bối cảnh lọc hiện tại** và trả `BLANK()` mặc định khi mẫu số bằng 0 hoặc trống. Đặt định dạng tỷ lệ **Percentage** cho Attainment, Gross Margin và Variance %, thay vì nhân `100` trong DAX rồi lại định dạng % (sẽ hiển thị sai gấp 100).

### 7.2. Tại sao nên dùng DIVIDE thay cho dấu /?

Dùng:

~~~dax
Attainment % :=
    DIVIDE ( [Actual Net], [Target Net] )
~~~

Lợi ích:

- Khi Target bằng **0** hoặc không có, measure có thể trả **BLANK()**, tránh hiển thị tỷ lệ vô nghĩa.
- Có thể khai báo giá trị dự phòng khi nghiệp vụ yêu cầu, nhưng không nên mặc định `0` vì **“không có mục tiêu” khác “đạt 0%”**.
- Công thức đọc rõ tử số/mẫu số, dễ tái sử dụng trong PivotTable và báo cáo BI.

Ví dụ độc lập: cửa hàng có Actual **50** nhưng Target **0**. Tỷ lệ `50/0` **không xác định**, không phải “vô cùng phần trăm” và cũng không phải **0%**. Cần báo trạng thái **ZERO_TARGET** riêng.

### 7.3. Measure khác calculated column thế nào?

| Khái niệm | Được tính khi nào? | Hợp với tỷ lệ tổng? |
|---|---|---|
| **Calculated column** | Tính giá trị cho từng dòng khi dữ liệu/model được xử lý/làm mới; lưu giá trị theo hàng | Tốt cho thuộc tính hoặc cờ dòng; **không** nên SUM tỷ lệ để ra Grand Total KPI |
| **Explicit measure** | Đánh giá lại biểu thức trong **filter context của từng ô PivotTable** | **Phù hợp** cho Attainment và GrossMargin tổng |
| **Implicit aggregation** | PivotTable tự SUM/AVERAGE một cột được kéo vào Values | Phù hợp cho số tiền cộng được; dễ sai ý nghĩa nếu cột chứa phần trăm |

Một cột tỷ lệ đơn giản:

~~~dax
-- Ví dụ calculated column ở FactSalesStoreMonth,
-- giả sử có cột TargetNet_mVND đã được ánh xạ 1:1 hợp lệ:
RowRatio =
    DIVIDE (
        FactSalesStoreMonth[ActualNet_mVND],
        FactSalesStoreMonth[TargetNet_mVND]
    )
~~~

Nếu kéo `RowRatio` vào Values và chọn **Sum**, tổng của ba tỷ lệ tháng 11 sẽ là **240%** — đúng là tổng số học của cột, nhưng **sai KPI đạt mục tiêu toàn công ty**. Chọn **Average** cho ra **80%**, cũng không phải tỷ lệ tổng.

**Khuyến nghị:** dùng calculated column cho thuộc tính cần ở grain dòng khi thích hợp; dùng **measure** cho KPI tỷ lệ có ý nghĩa ở nhiều cấp tổng hợp.

### 7.4. Định dạng kết quả

- Các measure tiền: **triệu VND**, dấu phân cách hàng nghìn và số thập phân phù hợp.
- Tỷ lệ: định dạng `0.00%` hoặc theo chuẩn báo cáo; lưu nội bộ dưới dạng `0.733333...`, hiển thị **73,33%**.
- Khoảng chênh phần trăm: phân biệt **điểm phần trăm** và **% tương đối**.
- Với `DIVIDE` trả BLANK, hiển thị nhãn **“Không có mẫu số hợp lệ”** khi phù hợp; tránh tự thay mọi blank thành 0%.


## 8. Filter context: vì sao cùng một measure có nhiều kết quả khác nhau?

### 8.1. Filter context trong PivotTable là gì?

Khi đặt `DimStore[StoreKey]` vào **Rows**, `DimMonth[MonthStart]` vào **Columns**, rồi thêm measure `[Attainment %]` vào **Values**, mỗi ô được đánh giá với một **tập bộ lọc** khác nhau:

| Vị trí của ô | Bối cảnh lọc giả định | Công thức được tính lại |
|---|---|---|
| HN01 – tháng 11 | Store=HN01 và Month=11/2026 | `120/100 = 120%` |
| HN02 – tháng 11 | Store=HN02 và Month=11/2026 | `240/300 = 80%` |
| SG01 – tháng 11 | Store=SG01 và Month=11/2026 | `80/200 = 40%` |
| **Total tháng 11** | Month=11/2026, **không giới hạn vào một Store** | `440/600 ≈ 73,33%` |
| **Total HN01** | Store=HN01, **cả hai tháng** | `330/300 = 110%` |
| **Grand Total** | Tất cả Store và hai Month trong phạm vi người dùng | `940/1.400 ≈ 67,14%` |

Power Pivot **không bắt buộc cộng các giá trị phần trăm đã được hiển thị rồi dùng làm dòng tổng**. Với measure `DIVIDE([Actual Net],[Target Net])`, engine **đánh giá lại cả tử số và mẫu số** trong filter context của ô Grand Total.

### 8.2. Slicer vẫn ảnh hưởng Grand Total

Nếu người dùng lọc **chỉ vùng Bắc trong tháng 11**:

- HN01: Actual 120, Target 100.
- HN02: Actual 240, Target 300.
- **Grand Total trong bộ lọc**: Actual `360`, Target `400`, Attainment **90%**.

Nếu người dùng bỏ bộ lọc vùng nhưng vẫn giữ tháng 11, Grand Total trở về **73,33%**. Hai kết quả đều hợp lệ vì **phạm vi phân tích khác nhau**.

**Trục Rows, Columns, Filters và Slicer đều ảnh hưởng filter context**, nhưng một measure có dùng `ALL`, `ALLSELECTED` hoặc thay bộ lọc qua `CALCULATE` có thể cố ý tạo mẫu số khác bối cảnh mặc định. Vì thế phải đọc công thức measure, không chỉ xem tên cột “Total”.

### 8.3. Một ô tổng không nhất thiết là “tổng ô con”

Coi Grand Total của measure là **một truy vấn đánh giá trong bối cảnh rộng hơn**, không phải số được tính từ các ô tỷ lệ đã được vẽ ra. Với measure cộng được `[Actual Net]`, hai cách tình cờ giống nhau. Với measure tỷ lệ, chúng thường khác nhau.

Một số **distinct count**, **median**, **average** và measure có `CALCULATE`/phân nhánh theo bối cảnh cũng có thể cho kết quả tổng không bằng tổng dòng. Không nên áp dụng một quy tắc “Grand Total luôn cộng dòng” cho mọi loại measure.

## 9. So sánh ba measure DAX có vẻ giống nhau

### 9.1. Measure đúng cho doanh thu đạt mục tiêu

~~~dax
Attainment % :=
    DIVIDE ( [Actual Net], [Target Net] )
~~~

Tháng 11: **73,33%**. Hai tháng: **67,14%**.

Measure này dùng đúng tổng doanh thu và tổng mục tiêu trong bối cảnh hiện tại.

### 9.2. Trung bình không trọng số theo cửa hàng

Có thể cố ý tạo một measure **khác nghĩa**:

~~~dax
Average Store Attainment % :=
    AVERAGEX (
        VALUES ( DimStore[StoreKey] ),
        [Attainment %]
    )
~~~

Với ba cửa hàng tháng 11, kết quả là **80%**, vì nó coi **mỗi cửa hàng là một đơn vị có trọng số ngang nhau**, bất kể Target là 100, 300 hay 200.

Measure này có thể hữu ích khi câu hỏi là “mức đạt mục tiêu trung bình theo cửa hàng?”, nhưng **không** thể gắn nhãn đơn giản “Attainment tổng”. Nếu chỉ có một cửa hàng được chọn, hai measure có thể bằng nhau; khi tổng hợp nhiều cửa hàng, chúng khác nhau.

Trong toàn bộ hai tháng, tỷ lệ theo **mỗi cửa hàng gộp cả kỳ** là:

- HN01: `330/300 = 110%`.
- HN02: `350/500 = 70%`.
- SG01: `260/600 ≈ 43,33%`.

Trung bình không trọng số theo cửa hàng = `(110% + 70% + 43,33%)/3 ≈ 74,44%`, vẫn **khác** Attainment toàn kỳ **67,14%**. Không trộn phép “trung bình cửa hàng” với “trung bình tháng”: hai chiều nhóm tạo ra KPI trung bình khác nhau.

### 9.3. Tổng các tỷ lệ dòng: một measure khác nhưng thường sai mục đích

Ví dụ chỉ để hiểu sai lầm:

~~~dax
Sum of Store Attainment % :=
    SUMX (
        VALUES ( DimStore[StoreKey] ),
        [Attainment %]
    )
~~~

Tháng 11 nó cho **240%**. Kết quả không phải lỗi cú pháp DAX; nó tính **đúng tổng của ba tỷ lệ** theo biểu thức đã viết. Nhưng **tên và ý nghĩa “doanh nghiệp đạt bao nhiêu phần trăm mục tiêu” là sai**.

Không nên dùng `SUMX` như mẹo “sửa Grand Total cho bằng các dòng hiển thị” nếu KPI thật yêu cầu `SUM(Actual) / SUM(Target)`.

### 9.4. Trung bình có trọng số không phải công thức mặc định cho mọi KPI

Đẳng thức của tỷ lệ có trọng số:

`Σ(Actualᵢ/Targetᵢ × Targetᵢ) / ΣTargetᵢ = ΣActualᵢ / ΣTargetᵢ`.

Nó đúng khi mẫu số **dương/có dữ liệu đầy đủ**, các nhóm được tổng hợp đúng và không chồng nhau. Trên dữ liệu kinh doanh có **Target = 0 hoặc thiếu**, tỷ lệ hàng có thể BLANK và công thức nhân tỷ lệ hàng với Target có thể **bỏ một phần Actual**.

Vì vậy, measure chính vẫn nên tính trực tiếp **tổng tử số chia tổng mẫu số** theo hợp đồng KPI, và dùng cách trung bình có trọng số chủ yếu để **giải thích bằng toán học** hoặc kiểm tra trên tập dữ liệu đủ điều kiện.

## 10. Kiểm chứng theo cửa hàng, vùng và kỳ

### 10.1. Tổng hợp theo cửa hàng trên hai tháng

| Cửa hàng | Actual | Target | Attainment | COGS | GrossProfit | GrossMargin |
|---|---:|---:|---:|---:|---:|---:|
| HN01 | 330 | 300 | 110,00% | 237 | 93 | 28,18% |
| HN02 | 350 | 500 | 70,00% | 268 | 82 | 23,43% |
| SG01 | 260 | 600 | 43,33% | 211 | 49 | 18,85% |
| **Grand Total** | **940** | **1.400** | **67,14%** | **716** | **224** | **23,83%** |

Đối soát:

- Actual = `330+350+260=940`.
- Target = `300+500+600=1.400`.
- COGS = `237+268+211=716`.
- GrossProfit = `93+82+49=224`.
- Attainment = `940/1.400≈67,14%`.
- GrossMargin = `224/940≈23,83%`.

**Tổng các tỷ lệ Attainment theo cửa hàng** = `110%+70%+43,33%≈223,33%`; không phải KPI tổng. **Trung bình không trọng số** ≈ **74,44%**, cũng không phải **67,14%**.

### 10.2. Tổng hợp theo vùng

| Kỳ | Vùng | Actual | Target | Attainment | GrossProfit | GrossMargin |
|---|---|---:|---:|---:|---:|---:|
| 11/2026 | Bắc | 360 | 400 | 90,00% | 90 | 25,00% |
| 11/2026 | Nam | 80 | 200 | 40,00% | 4 | 5,00% |
| 12/2026 | Bắc | 320 | 400 | 80,00% | 85 | 26,56% |
| 12/2026 | Nam | 180 | 400 | 45,00% | 45 | 25,00% |
| **Hai tháng** | **Bắc** | **680** | **800** | **85,00%** | **175** | **25,74%** |
| **Hai tháng** | **Nam** | **260** | **600** | **43,33%** | **49** | **18,85%** |
| **Hai tháng** | **Toàn công ty** | **940** | **1.400** | **67,14%** | **224** | **23,83%** |

Nếu PivotTable drill từ **vùng Bắc → HN01/HN02**, hai dòng cửa hàng phải cộng đúng Actual **680**, Target **800**, Profit **175**. Nhưng hai tỷ lệ cửa hàng **110%** và **70%** **không cộng** để ra Attainment Bắc; Attainment Bắc = `680/800 = 85%`.

### 10.3. Đặt một đơn vị kiểm tra chéo

Với mỗi bối cảnh chọn (tháng, vùng, cửa hàng), phải kiểm tra đẳng thức:

`[Gross Profit] = [Actual Net] − [COGS]`.

Nếu không khớp, vấn đề là **nguồn/measure/grain**, không phải chuyện Grand Total phần trăm. Sau đó xác nhận:

`[Attainment %] × [Target Net] ≈ [Actual Net]`

khi Target hợp lệ và không có sai số làm tròn đáng kể. Nếu hiển thị phần trăm với hai chữ số, dùng **giá trị measure gốc** để kiểm tra, không nhân số **67,14% đã làm tròn** rồi đòi bằng tuyệt đối.

## 11. Mẫu số bằng 0, thiếu dữ liệu hoặc giá trị âm

### 11.1. Không có mục tiêu không đồng nghĩa 0% hoàn thành

Ba trường hợp cần phân biệt:

| Actual | Target | Tình trạng | Cách thể hiện |
|---:|---:|---|---|
| 0 | 100 | Có Target hợp lệ nhưng chưa có doanh thu | Attainment **0%** nếu Actual thực sự bằng 0 |
| 50 | 0 | Có mục tiêu bằng 0, Actual dương | **Không xác định** với phép chia; báo ZERO_TARGET |
| 50 | *không có dòng kế hoạch* | Thiếu dữ liệu Target | **Thiếu mục tiêu**; báo MISSING_TARGET |

Dùng `DIVIDE` không có alternate result để tỷ lệ cho Target 0/BLANK là BLANK. Tạo measure kiểm trạng thái riêng khi cần.

Ví dụ minh họa trên mô hình có một dòng Target hợp lệ cho mỗi Store × Month:

~~~dax
Target Rows :=
    COUNTROWS ( FactTargetStoreMonth )

Target Status :=
    SWITCH (
        TRUE (),
        [Target Rows] = 0, "MISSING_TARGET",
        ISBLANK ( [Target Net] ), "MISSING_TARGET",
        [Target Net] = 0, "ZERO_TARGET",
        [Target Net] < 0, "NEGATIVE_TARGET_REVIEW",
        "OK"
    )
~~~

**Lưu ý:** `COUNTROWS` trả BLANK khi bảng không có dòng trong một số bối cảnh; nếu điều kiện phát hiện cần cứng hơn, có thể dùng `COALESCE([Target Rows],0)=0` trong môi trường hỗ trợ `COALESCE`, hoặc `ISBLANK([Target Rows]) || [Target Rows]=0`. Quan trọng hơn, nếu Target có nhiều dòng phiên bản, cần lọc **chỉ phiên bản được phê duyệt** trước khi kiểm.

### 11.2. Dữ liệu Target bằng 0 nhưng được phép

Ở một số hoạt động thử nghiệm, mục tiêu bằng 0 có thể là **đúng nghiệp vụ**. Không tự xóa dòng Target=0 khỏi dữ liệu và cũng không tự thay bằng một mẫu số nhỏ như 0,01 để “tránh lỗi chia 0”. Hãy ghi rõ quy tắc quản trị: tỷ lệ không xác định, báo Actual và Target bên cạnh.

### 11.3. Giá trị âm, hoàn trả và giảm giá

GrossMargin và Attainment có thể khác cách diễn giải thông thường khi Actual, Target hoặc GrossProfit **âm**:

- Lợi nhuận gộp âm trên Actual dương ⇒ GrossMargin âm là có nghĩa.
- Actual âm do hoàn trả thuần vượt doanh số ⇒ GrossMargin `GrossProfit / Actual` có thể khó diễn giải nếu không tách kỳ hoặc giải thích nguyên nhân.
- Target âm thường là dấu hiệu cần xác minh loại mục tiêu hoặc lỗi dữ liệu, không tự động cho phép.

Công thức toán học `ΣActual/ΣTarget` có thể tính được với mẫu số âm, nhưng việc gọi đó là “tỷ lệ hoàn thành kế hoạch” đòi **quy tắc nghiệp vụ được phê duyệt**.

### 11.4. Nhiều dòng không có Target: tránh tổng “trông đúng”

Giả sử một cửa hàng mới có **Actual 50** nhưng chưa được giao Target. Nếu measure tổng cộng Actual của nó vào tử số, còn mẫu số chỉ cộng Target các cửa hàng cũ, Attainment tổng **có thể tăng**, dù một phần doanh thu **không có mục tiêu đối ứng**.

Tùy hợp đồng KPI, có thể:

- Ghi chú “tỷ lệ tổng có bao gồm doanh thu không được giao mục tiêu”, kèm chỉ số **Actual không có Target**.
- Loại khỏi cả tử số và mẫu số **của tỷ lệ so sánh được**, nhưng vẫn hiển thị Actual toàn doanh nghiệp riêng.
- Bổ sung Target chính thức đúng kỳ, sau khi được phê duyệt.

**Không tự lặng lẽ loại hoặc cộng**; đây là lựa chọn về phạm vi KPI, không phải mẹo DAX. Tập dữ liệu mẫu chính ở mục 3 không có trường hợp thiếu Target.

## 12. Lỗi grain và quan hệ khiến Grand Total thật sự sai

### 12.1. Hai fact khác grain

Trong thực tế:

- `FactSalesLine`: một dòng sản phẩm trong một đơn, có thể nhiều dòng **một cửa hàng–tháng**.
- `FactTargetStoreMonth`: một dòng mục tiêu cho **một cửa hàng–tháng**.

Nếu nối trực tiếp FactTarget vào từng dòng FactSalesLine rồi `SUM(Target)`, mục tiêu bị nhân theo số dòng giao dịch. **Grand Total của tiền Target** lúc này đã sai; Attainment tỷ lệ đương nhiên sai theo.

**Phòng tránh:** dùng mô hình dimension chung và measure riêng; kiểm cardinality trước/sau JOIN, đối soát Target với bảng kế hoạch gốc.

### 12.2. Mục tiêu cấp cửa hàng không có ở cấp sản phẩm

Khi drill từ cửa hàng sang nhóm sản phẩm, có thể tính được Actual theo nhóm. Nhưng nếu kế hoạch chỉ ở grain tháng × cửa hàng, **không có Target nhóm hợp lệ**.

Không:

- Sao chép nguyên Target cửa hàng cho mỗi nhóm.
- Chia đều Target nếu chưa được phê duyệt.
- Phân bổ theo tỷ trọng Actual phát sinh rồi trình bày là kế hoạch gốc.

Nếu cần Attainment cấp nhóm, phải có **bảng phân bổ Target được duyệt, ghi kỳ hiệu lực, phương pháp và điều kiện tổng phân bổ đúng Target gốc**. Trong trường hợp chưa có, chỉ hiển thị Actual theo nhóm và ghi “Không có mục tiêu nhóm”.

### 12.3. Sự cố lọc giữa hai bảng fact

Nếu `DimStore` chỉ có quan hệ với FactSales nhưng **không lọc** FactTarget, PivotTable theo Store có thể hiển thị:

- Actual HN01 = 120.
- Target của **toàn công ty** = 600.
- Attainment HN01 = 20%.

Số 20% là **phép chia hợp lệ của hai số**, nhưng **không cùng phạm vi**. Lỗi không nằm ở `DIVIDE`, mà ở mô hình/quan hệ của Data Model.

Trước khi xét Grand Total, hãy luôn đặt các measure **Actual, Target, COGS** ở cùng PivotTable và so sánh từng dòng với nguồn.

### 12.4. Nhiều phiên bản Target trong cùng kỳ

Nếu Target được duyệt lần 1 và điều chỉnh lần 2, bảng kế hoạch có thể có **hai dòng cho cùng Month × Store**. Nếu cả hai được cộng, mẫu số tăng sai.

Cần một trong các chính sách:

- Chọn **một phiên bản chính thức** theo kỳ as-of.
- Tách riêng `Budget v1`, `Latest Plan` và KPI tương ứng.
- Có khóa gồm `plan_version`/`scenario_id` và bộ lọc phiên bản bắt buộc.

Đừng lấy `MAX(Target)` để “khử trùng” nếu không có quy tắc nghiệp vụ bảo đảm đó là bản kế hoạch đúng.

## 13. Thao tác tạo PivotTable trên Data Model trong Excel

Tên tab và chức năng có thể khác giữa các phiên bản Excel. Ví dụ dưới đây giả định môi trường hỗ trợ **Data Model/Power Pivot và DAX measures**.

1. **Chuẩn hóa nguồn:** tạo hai Excel Table riêng cho Sales và Target; tạo DimStore, DimMonth với khóa duy nhất. Kiểm Actual/Target/COGS đều là số và cùng triệu VND.
2. **Nạp Data Model:** qua lựa chọn **Add to Data Model** hoặc Power Pivot phù hợp với bản Excel được cấp.
3. **Tạo relationships** trong giao diện Diagram/Manage Relationships: DimStore → hai fact; DimMonth → hai fact.
4. **Kiểm tra join:** đặt Actual và Target theo từng Store/Month, so với bảng mục 3 trước khi thêm tỷ lệ.
5. **Tạo explicit measures**: `[Actual Net]`, `[Target Net]`, `[COGS]`, `[Gross Profit]`, `[Attainment %]`, `[Gross Margin %]`.
6. **Insert PivotTable** từ Data Model, đưa `Region/StoreKey` vào Rows và `MonthStart` vào Columns (hoặc Filters).
7. **Values:** đưa Actual, Target, Attainment và GrossMargin cạnh nhau. Định dạng measure tỷ lệ là Percentage hai chữ số.
8. **Bật Grand Totals** cho Rows/Columns, kiểm riêng kết quả theo tháng và cả hai tháng.
9. **Thêm Slicer** cho vùng/cửa hàng/tháng; kiểm các measure Actual và Target đổi **cùng phạm vi**.
10. **Lưu file kiểm thử** với kỳ, phiên bản nguồn, phiên bản Target và các giá trị đối soát.
11. **Refresh** khi nguồn thay đổi, rồi kiểm lại mô hình và công thức; không giả định PivotTable tự biết một bản Target mới là bản chính thức.
12. **Phân quyền đầu ra:** nếu file được gửi bên ngoài nhóm, không đưa dữ liệu chi tiết/giá vốn mà người nhận không được phép xem.

### 13.1. Nếu Power Pivot không hiện diện

Một số bản Excel hoặc môi trường do tổ chức quản lý có thể không hỗ trợ đầy đủ Power Pivot/Data Model, dù vẫn có PivotTable. Không tuyên bố một menu cố định áp dụng cho mọi máy.

Có thể:

- Xác nhận phiên bản/giấy phép và tính năng được bật theo chính sách tổ chức.
- Dùng bảng chuẩn hóa một dòng/Store × Month rồi công thức `SUMIFS` để đối soát.
- Dùng Power BI hoặc một semantic model khác để tính tỷ lệ theo filter context, nếu môi trường đó sẵn có.
- Bàn giao bảng số và định nghĩa KPI thay vì dựng một calculated column phần trăm rồi dùng **Sum**.

### 13.2. Kiểm tra kết quả Pivot theo từng bước

| Bước | Kết quả mong đợi |
|---|---|
| Lọc tháng 11 | Total Actual 440, Target 600 |
| Thêm measure Attainment | Total 73,33% |
| Chọn HN01 tháng 11 | 120/100 = 120% |
| Chọn vùng Bắc tháng 11 | 360/400 = 90% |
| Bỏ lọc tháng, xem HN01 | 330/300 = 110% |
| Bỏ mọi lọc trong phạm vi mẫu | 940/1.400 = 67,14% |
| Thêm GrossMargin ở Grand Total | 224/940 = 23,83% |

**Một dấu hiệu kiểm thử tốt:** sau khi bật/đổi Slicer, các cột **tử số và mẫu số** phải thay đổi theo **đúng cùng phạm vi**. Nếu Attainment thay đổi nhưng Target giữ nguyên toàn công ty, trước tiên kiểm Relationships.

## 14. DAX CALCULATE và tỷ trọng tổng: khi nào cố ý đổi mẫu số?

### 14.1. Attainment không tự loại lọc cửa hàng

Measure chuẩn:

~~~dax
Attainment % :=
    DIVIDE ( [Actual Net], [Target Net] )
~~~

Tuân theo bộ lọc tháng và Store. Trong tháng 11, HN01 là **120%**.

### 14.2. Tỷ trọng trong toàn bộ cửa hàng là một measure khác

Nếu muốn tính tỷ trọng của cửa hàng trong tổng doanh thu công ty cùng kỳ, có thể cố ý bỏ filter cửa hàng bằng `CALCULATE`:

~~~dax
Share of All Stores % :=
    DIVIDE (
        [Actual Net],
        CALCULATE (
            [Actual Net],
            ALL ( DimStore )
        )
    )
~~~

Với tháng 11 **không có bộ lọc cửa hàng/vùng bổ sung**, HN01 có tỷ trọng `120/440 ≈ 27,27%`. Phần mẫu số ở đây cố ý bỏ các điều kiện lọc từ `DimStore`, nhưng vẫn chịu bộ lọc **tháng** từ `DimMonth`.

**Điều kiện cần biết:**

- `ALL(DimStore)` bỏ các filter của chiều cửa hàng trong phép tính mẫu số (trừ các giới hạn bảo mật không thể vượt qua), nên khi người dùng chọn riêng Bắc, tỷ trọng hiển thị có thể vẫn so với **toàn doanh nghiệp** chứ không phải chỉ Bắc.
- Nếu yêu cầu là “tỷ trọng trong **tập đã chọn**”, cần thiết kế khác, có thể dùng `ALLSELECTED` và kiểm cụ thể sự tương tác với Slicer/hierarchy của PivotTable.
- Không gọi measure tỷ trọng này là Attainment vì mẫu số là **Actual của tập tham chiếu**, không phải Target.
- Không dùng `ALL` để làm cách “sửa” mọi Grand Total; nó chỉ đúng khi nghiệp vụ muốn cố ý thay phạm vi mẫu số.

### 14.3. Bộ lọc bảo mật và phạm vi

Mọi con số phải tuân theo quyền của người xem. `ALL` hoặc `CALCULATE` **không phải cách bỏ Row-Level Security**; giới hạn quyền truy cập cần được thi hành ở tầng hệ thống/mô hình và không bị vượt qua bởi công thức.

Trong file Excel gửi cho bên ngoài, bảo mật thực tế còn phụ thuộc việc có gửi kèm **dữ liệu đã nạp vào Data Model** hay không. Chỉ ẩn sheet hoặc bảo vệ giao diện không phải cơ chế bảo vệ dữ liệu nhạy cảm. Hãy xuất bảng tổng đã được phân quyền hoặc dùng nền tảng quản trị quyền phù hợp.


## 15. Diễn giải Grand Total trong báo cáo cho người dùng kinh doanh

Một PivotTable có tổng tỷ lệ khác tỷ lệ từng dòng dễ tạo nghi ngờ, đặc biệt khi người dùng quen cộng các cột số. Nên **chủ động giải thích công thức tại tiêu đề hoặc ghi chú**.

### 15.1. Viết nhãn KPI có mẫu số

Nhãn chưa rõ: **“Tỷ lệ %”**.

Nhãn rõ: **“Đạt mục tiêu doanh thu (%) = Tổng Actual / Tổng Target theo bộ lọc”**.

Nhãn chưa rõ: **“Margin (%)”**.

Nhãn rõ: **“Biên lợi nhuận gộp (%) = Tổng (Doanh thu thuần − Giá vốn) / Tổng Doanh thu thuần”**.

Dòng ghi chú đề xuất:

> **Grand Total của các tỷ lệ được tính lại từ tổng tử số và mẫu số.** Vì mục tiêu và doanh thu từng cửa hàng khác nhau, Grand Total không phải tổng hoặc trung bình cộng của tỷ lệ tại các dòng.

### 15.2. Hiển thị tử số/mẫu số cạnh tỷ lệ

Thay vì chỉ hiển thị Attainment 73,33%, cho người xem thấy:

| Phạm vi | Actual (triệu VND) | Target (triệu VND) | Attainment |
|---|---:|---:|---:|
| Toàn công ty, tháng 11 | 440 | 600 | **73,33%** |

Người dùng có thể kiểm phép chia bằng tay và hiểu ngay **mẫu số tổng = 600**.

Khi hiển thị tỷ lệ cho **vùng Bắc tháng 11**, cho thấy Actual 360, Target 400, Attainment 90%. Nếu không hiển thị các giá trị nền, người dùng có thể nhầm 90% là tỷ lệ trung bình của HN01 và HN02 (thực ra trung bình hai tỷ lệ 120% và 80% là **100%**).

### 15.3. Đừng dùng nhầm chế độ Show Values As

Trong PivotTable, tùy chọn như **Show Values As → % of Grand Total** thường chuyển **giá trị tiền** thành tỷ trọng theo tổng. Nó **không** tính Attainment theo Target nếu nguồn measure là Actual.

| Yêu cầu | Cách thực hiện đúng |
|---|---|
| HN01 đóng góp bao nhiêu doanh thu tháng 11? | `120 / 440 = 27,27%`, share of total |
| HN01 đạt bao nhiêu phần trăm mục tiêu riêng? | `120 / 100 = 120%`, Attainment |
| Công ty đạt bao nhiêu phần trăm mục tiêu tháng 11? | `440 / 600 = 73,33%`, Attainment tổng |
| Công ty có biên gộp bao nhiêu tháng 11? | `94 / 440 = 21,36%`, GrossMargin tổng |

Khi xuất PivotTable ra Excel khác, Power BI, Tableau hoặc Looker, **giữ định nghĩa KPI và kiểm lại kết quả**. Không mặc định một phép tổng hợp tỷ lệ sẽ giống nhau nếu mỗi công cụ đang tính các trường/mẫu số khác nhau.

### 15.4. Chênh lệch phần trăm và điểm phần trăm

HN01 tháng 11 đạt **120%** mục tiêu, tức vượt **20 điểm phần trăm** so với mốc 100%. Nó không có nghĩa doanh thu cao hơn Target **120% tương đối**.

Giữa tháng 11 và tháng 12, Attainment toàn công ty đổi từ khoảng **73,33%** xuống **62,50%**, tức giảm **10,83 điểm phần trăm** dựa trên số hiển thị làm tròn. Đây không phải “giảm 10,83% tương đối”.

Khi cần phân tích tăng trưởng doanh thu theo tháng, dùng một KPI khác:

`MoM Actual tháng 12 = (500 − 440) / 440 ≈ 13,64%`.

Tăng trưởng Actual dương **13,64%** nhưng Attainment giảm, vì Target tháng 12 tăng từ **600 lên 800**. Đây là ví dụ tại sao **không nên thay tỷ lệ đạt kế hoạch bằng tỷ lệ tăng trưởng**.

## 16. Kiểm toán kết quả bằng bảng đối soát

Trước khi điều chỉnh định dạng Grand Total, cần xác minh **đầu vào tiền** và **quan hệ dữ liệu**.

### 16.1. Bảng đối soát cơ bản

| Bộ lọc | Actual | Target | GrossProfit | Attainment | GrossMargin |
|---|---:|---:|---:|---:|---:|
| 11/2026 – HN01 | 120 | 100 | 30 | 120,00% | 25,00% |
| 11/2026 – HN02 | 240 | 300 | 60 | 80,00% | 25,00% |
| 11/2026 – SG01 | 80 | 200 | 4 | 40,00% | 5,00% |
| 11/2026 – Bắc | 360 | 400 | 90 | 90,00% | 25,00% |
| 11/2026 – Toàn bộ | 440 | 600 | 94 | 73,33% | 21,36% |
| 12/2026 – Toàn bộ | 500 | 800 | 130 | 62,50% | 26,00% |
| 11–12/2026 – Toàn bộ | 940 | 1.400 | 224 | 67,14% | 23,83% |

Mỗi dòng phải khớp **tử số/mẫu số được công bố**, không cần khớp tổng các tỷ lệ dòng khác cấp.

### 16.2. Thứ tự điều tra khi tỷ lệ sai

1. **Kiểm phạm vi:** bộ lọc tháng, vùng, cửa hàng và quyền người dùng.
2. **Kiểm bản ghi nguồn:** có đủ sáu dòng Sales và sáu dòng Target thuộc phiên bản đã chọn không?
3. **Kiểm khóa:** DimStore/DimMonth duy nhất; hai fact không bị nhân khi JOIN.
4. **Kiểm số tiền:** Actual, Target, COGS có cộng đúng theo bộ lọc không?
5. **Kiểm công thức measure:** tỷ lệ có dùng `DIVIDE(Actual,Target)` hay đang dùng `AVERAGE` trên cột phần trăm?
6. **Kiểm mẫu số rỗng/0:** báo trạng thái, không giả định bằng 0%.
7. **Kiểm định dạng:** `0,7333` hiển thị thành **73,33%**, không phải **0,73%** hay **7.333%**.
8. **Kiểm refresh:** các bảng có cùng cut-off và phiên bản không?
9. **Kiểm mức làm tròn:** tính tỷ lệ từ số gốc rồi mới hiển thị, không tính ngược từ phần trăm đã làm tròn.
10. **Kiểm thống nhất:** cùng filter ở Excel Data Model và nguồn đối soát độc lập phải ra cùng kết quả.

### 16.3. Nguyên tắc ngăn “sửa sai bằng số cứng”

Không đặt một dòng tổng thủ công bằng **73,33%** chỉ để khớp ví dụ, trong khi measure hoặc dữ liệu đã thay đổi. Không dùng `IF` để phát hiện dòng Grand Total rồi trả một giá trị cố định hoặc trung bình tỷ lệ cho đẹp.

Giá trị tổng phải **có thể tái tạo** bằng công thức KPI trên dữ liệu nguồn tại đúng bối cảnh lọc, kể cả khi người dùng thêm cửa hàng, đổi kỳ hoặc chỉnh phạm vi.

## 17. Bộ kiểm thử nghiệm thu

Các ca sau dùng dữ liệu **mục 3**, trừ trường hợp được đánh dấu là **thử biên độc lập**.

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Nguồn hai tháng | 6 dòng mỗi fact cùng grain Store × Month, không trùng khóa |
| **AC-02** | Tổng Actual/Target | **940 / 1.400 triệu VND** |
| **AC-03** | Tổng COGS/GrossProfit | **716 / 224 triệu VND** |
| **AC-04** | Tháng 11 HN01 | Attainment **120%**, GrossMargin **25%** |
| **AC-05** | Tháng 11 HN02 | Attainment **80%**, GrossMargin **25%** |
| **AC-06** | Tháng 11 SG01 | Attainment **40%**, GrossMargin **5%** |
| **AC-07** | Grand Total tháng 11 | **440/600 = 73,33%**, không phải 240% hoặc 80% |
| **AC-08** | GrossMargin tháng 11 | **94/440 = 21,36%**, không phải 55% |
| **AC-09** | Grand Total tháng 12 | **500/800 = 62,50%**, GrossMargin **26%** |
| **AC-10** | Grand Total cả hai tháng | **940/1.400 = 67,14%**, GrossMargin **23,83%** |
| **AC-11** | Tổng HN01 hai tháng | Actual **330**, Target **300**, Attainment **110%** |
| **AC-12** | Tổng HN02 hai tháng | Actual **350**, Target **500**, Attainment **70%** |
| **AC-13** | Tổng SG01 hai tháng | Actual **260**, Target **600**, Attainment **43,33%** |
| **AC-14** | Bộ lọc Bắc tháng 11 | **360/400 = 90%**, GrossProfit **90** |
| **AC-15** | Bộ lọc Bắc cả hai tháng | **680/800 = 85%**, GrossProfit **175** |
| **AC-16** | Dùng AVERAGEX trên tỷ lệ cửa hàng tháng 11 | **80%**; được đặt tên “Average Store Attainment”, không giả danh Attainment tổng |
| **AC-17** | Dùng SUMX trên tỷ lệ cửa hàng tháng 11 | **240%**; thể hiện lỗi nghiệp vụ nếu dùng làm Attainment tổng |
| **AC-18** | Xem Actual % of Grand Total tháng 11 theo cửa hàng | 27,27% + 54,55% + 18,18% ≈ **100%** |
| **AC-19** | Một store có Target = 0 (thử riêng) | Attainment trả BLANK/trạng thái ZERO_TARGET, không chia 0 |
| **AC-20** | Store thiếu dòng Target (thử riêng) | Cảnh báo MISSING_TARGET và quy tắc phạm vi, không tự tạo Target |
| **AC-21** | Thử JOIN hai dòng Sales với một Target | Phát hiện Target bị nhân bản nếu JOIN sai grain |
| **AC-22** | Lọc DimStore nhưng không lọc được FactTarget | Phát hiện mismatch giữa Actual/Target, không xem tỷ lệ là hợp lệ |
| **AC-23** | Thêm một phiên bản Target cùng tháng/cửa hàng | Chỉ chọn bản được duyệt, không cộng hai kế hoạch |
| **AC-24** | Nâng/giảm mức hiển thị tỷ lệ | Số tiền nguồn không đổi, tỷ lệ chỉ đổi cách làm tròn hiển thị |
| **AC-25** | Refresh, xuất Pivot sang báo cáo khác | Cùng kỳ/bộ lọc/nguồn cho cùng kết quả trong sai số được quy định |
| **AC-26** | Người nhận có quyền xem một vùng | Không truy cập được dữ liệu ngoài quyền qua Pivot, slicer hoặc file xuất |

Với từng ca, ghi: **phiên bản workbook, phiên bản nguồn/Target, filter context, dữ liệu đầu vào, công thức/measure, expected, actual, PASS/FAIL**. Các trường hợp phân quyền/refresh cần kiểm thử trên môi trường thực tế; bộ dữ liệu giả lập chỉ xác định đáp án toán học.

## 18. Bài tập thực hành độc lập

Một doanh nghiệp khác phân tích **tháng 01/2027** với ba cửa hàng. Các bảng có **một dòng cho mỗi cửa hàng × tháng**, không có giao dịch trùng, thiếu mục tiêu, hoàn trả hoặc cập nhật sau kỳ chốt. Tiền trong bài tập tính bằng **triệu VND**. Đây là **bộ dữ liệu độc lập**, không được cộng với các số ở mục 3–16.

| Cửa hàng | Vùng | ActualNet | TargetNet | COGS |
|---|---|---:|---:|---:|
| DG01 | Đông | 90 | 100 | 60 |
| DG02 | Đông | 240 | 200 | 180 |
| TN01 | Tây | 60 | 300 | 57 |

**Nhiệm vụ:**

1. Tính `GrossProfit`, `Attainment %` và `GrossMargin %` cho từng cửa hàng.
2. Tính Grand Total **Actual**, **Target**, **COGS**, **GrossProfit**, Attainment và GrossMargin.
3. Tính tổng ba tỷ lệ Attainment và trung bình cộng không trọng số; giải thích vì sao cả hai đều **không phải Attainment của toàn doanh nghiệp**.
4. Tính Attainment toàn doanh nghiệp bằng **trung bình có trọng số theo Target** và đối chiếu với tổng Actual / tổng Target.
5. Tính GrossMargin toàn doanh nghiệp; giải thích tại sao không lấy trung bình ba GrossMargin cửa hàng.
6. Lọc vùng **Đông** và tính Actual, Target, GrossProfit, Attainment, GrossMargin.
7. Viết measure DAX cho Actual, Target, COGS, GrossProfit, Attainment và GrossMargin trên Data Model có hai fact cùng dimension Store/Month.
8. Giả sử có một cửa hàng thử nghiệm **độc lập** với `Actual=40` và `Target=0`. Chọn cách hiển thị tỷ lệ và trạng thái mà không thay đổi các tổng của bộ dữ liệu chính.
9. Nêu bốn kiểm tra mô hình/nguồn cần làm trước khi cho người dùng xem Grand Total.

### Gợi ý tự đối chiếu

**Từng cửa hàng:**

| Store | GrossProfit | Attainment | GrossMargin |
|---|---:|---:|---:|
| DG01 | `90−60=30` | `90/100 = 90%` | `30/90 ≈ 33,33%` |
| DG02 | `240−180=60` | `240/200 = 120%` | `60/240 = 25,00%` |
| TN01 | `60−57=3` | `60/300 = 20%` | `3/60 = 5,00%` |

**Tổng:**

- Actual = `90+240+60 = 390`.
- Target = `100+200+300 = 600`.
- COGS = `60+180+57 = 297`.
- GrossProfit = `30+60+3 = 93`.
- **Grand Total Attainment = `390/600 = 65%`**.
- **Grand Total GrossMargin = `93/390 ≈ 23,85%`**.

**So với cách tính không phù hợp:**

- Cộng tỷ lệ Attainment dòng: `90% + 120% + 20% = 230%`.
- Trung bình không trọng số: `230%/3 ≈ 76,67%`.
- Bình quân có trọng số theo Target: `(90%×100 + 120%×200 + 20%×300)/600 = 390/600 = 65%`.
- Trung bình không trọng số của GrossMargin ≈ `(33,33%+25%+5%)/3 ≈ 21,11%`, **khác** GrossMargin tổng **23,85%**. Công thức tổng đúng là `ΣGrossProfit / ΣActual`.

**Vùng Đông:**

- Actual `90+240=330`; Target `100+200=300`.
- GrossProfit `30+60=90`.
- Attainment `330/300 = 110%`.
- GrossMargin `90/330 ≈ 27,27%`.

**Thử biên Target bằng 0:** `40/0` không xác định; measure nên trả `BLANK()` và cột/cảnh báo **ZERO_TARGET**, không lấy 40 vào bộ dữ liệu bài tập chính hoặc tự tăng mẫu số.

## 19. Những lỗi thường gặp và checklist

### 19.1. Những lỗi cần tránh

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| `SUM` trên cột tỷ lệ từng dòng | Grand Total 240% không đúng nghĩa Attainment | Dùng measure `DIVIDE(SUM(Actual),SUM(Target))` |
| `AVERAGE` trên cột tỷ lệ | Cửa hàng Target nhỏ được cân ngang Target lớn | Chỉ dùng nếu thật sự muốn trung bình cửa hàng, đặt tên riêng |
| Cộng tỷ lệ qua các tháng | Attainment toàn kỳ vô nghĩa | Tổng Actual/Target theo cả kỳ rồi chia |
| Dùng Target làm trọng số của GrossMargin | Biên gộp tổng sai | GrossMargin dùng Actual làm mẫu số/trọng số |
| Đặt Show Values As % of Grand Total cho Actual | Hiển thị tỷ trọng thay vì Attainment | Kiểm công thức và nhãn KPI |
| Tạo cột tỷ lệ rồi kéo vào Pivot với phép Sum | Sai cách tổng hợp KPI | Explicit measure DAX |
| JOIN Target vào từng dòng đơn | Nhân mẫu số, tỷ lệ giảm giả | Fact riêng/dimension chung, kiểm grain |
| Chỉ lọc Sales, không lọc Target | Tử và mẫu khác phạm vi | Kiểm relationship và DimStore/DimMonth |
| Trộn kế hoạch phiên bản cũ và mới | Target bị cộng hoặc không thể tái hiện | Chọn phiên bản kế hoạch chính thức |
| Target=0/BLANK bị đổi thành tỷ lệ 0% | Che lỗi/không xác định | DIVIDE + trạng thái riêng |
| Dùng 73,33% đã làm tròn để đối soát tiền | Sai vài đơn vị do làm tròn | Dùng số measure gốc |
| Dùng ALL không rõ mục đích | Mẫu số không tuân filter người dùng mong đợi | Ghi rõ “all stores” hay “selected stores” |
| Drill xuống sản phẩm không có kế hoạch nhóm | Tạo Target giả | Chỉ hiển thị Actual hoặc phân bổ có phê duyệt |
| Giả định Excel ẩn sheet là bảo mật | Lộ dữ liệu nguồn/giá vốn | Giới hạn dữ liệu thực sự được xuất |

### 19.2. Checklist trước khi công bố

| Kiểm tra | Điều kiện đạt |
|---|---|
| **KPI** | Tên, tử số, mẫu số, tình huống thiếu/0 được mô tả rõ |
| **Grain** | Một dòng thuộc một đơn vị quan sát, không nhân fact qua JOIN |
| **Quan hệ** | DimStore/DimMonth lọc cả Actual và Target đúng phạm vi |
| **Nguồn** | Actual, Target, COGS cùng kỳ, đơn vị, as-of và phiên bản đã duyệt |
| **Measure** | Tỷ lệ tạo bằng explicit DAX measure, không Sum tỷ lệ dòng |
| **Grand Total** | Tổng tử số chia tổng mẫu số, không cố làm bằng tổng phần trăm |
| **Đối soát** | Actual/Target/COGS/Profit khớp số mẫu ở mọi cấp |
| **Blank/zero** | Không dùng 0% để che thiếu Target hoặc mẫu số bằng 0 |
| **Tỷ trọng** | Không nhầm Actual share với Attainment |
| **Mở rộng/drill** | Cửa hàng → vùng → tháng không làm Target lặp |
| **Slicer và quyền** | Bộ lọc áp dụng đúng, không lộ dữ liệu ngoài phạm vi |
| **Làm tròn** | Tính bằng dữ liệu gốc, chỉ làm tròn khi hiển thị |
| **Nghiệm thu** | Ca kiểm thử PASS, phiên bản và phạm vi được lưu |

## 20. Ghi nhớ

**Tỷ lệ là chỉ số không cộng được.** Trong Power Pivot, một measure như `DIVIDE([Actual Net],[Target Net])` sẽ được **đánh giá lại tại bối cảnh của mỗi ô PivotTable**, kể cả Grand Total. Vì vậy **120%, 80%, 40%** ở ba cửa hàng có thể cho **tỷ lệ tổng 73,33%**: đó là **440 triệu VND Actual chia 600 triệu VND Target**, không phải lỗi cộng phần trăm.

Muốn có Grand Total đúng, hãy **cộng tử số và mẫu số ở cùng phạm vi rồi chia**, hiểu **trọng số phụ thuộc mẫu số của từng KPI**, phân biệt Attainment với tỷ trọng doanh thu và trung bình cửa hàng, đồng thời kiểm quan hệ dữ liệu, grain, mốc cập nhật và quyền. Không thay đổi cách tính chỉ để làm dòng tổng giống phép cộng các hàng; mục tiêu là **một chỉ số giải thích được, kiểm chứng được và đáng tin cậy cho quyết định kinh doanh**.
