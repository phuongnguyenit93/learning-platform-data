# Đối chiếu PivotTable dùng Data Model với tổng kiểm soát từ bảng nguồn

Một **PivotTable dùng Data Model (Power Pivot)** có thể cho phép phân tích doanh số theo cửa hàng, kênh, ngày và nhiều bảng liên quan mà không cần sao chép công thức vào từng cột Excel. Nhưng khi kết quả trên PivotTable **khác tổng của bảng nguồn**, không thể chỉ kết luận rằng Power Pivot “tính sai”. Chênh lệch có thể đến từ **định nghĩa KPI, ngữ cảnh lọc, trạng thái dữ liệu, quan hệ giữa bảng, khóa không khớp, hoặc lần làm mới dữ liệu**. Đôi khi **Grand Total vẫn đúng** nhưng tổng những cửa hàng được liệt kê trên báo cáo lại thiếu một phần doanh số.

Bài học thuộc chương **Power Pivot trong Excel** của module `BUSINESS_INTELLIGENCE`. Mục tiêu là xây dựng một quy trình kiểm tra có thể lặp lại: **định nghĩa số kiểm soát độc lập → tạo Data Model/measure → đối soát tổng và từng lát cắt → điều tra chênh lệch → sửa nguồn/mô hình → xác minh sau Refresh**. Đây cũng là nền tảng khi chuyển mô hình sang Power BI, Tableau hoặc Looker.

Sau bài học, bạn có thể:

- Phân biệt **tổng tất cả dòng nguồn**, **KPI hợp lệ theo trạng thái**, và **tổng theo bộ lọc hiện tại** của PivotTable.
- Tạo Excel Tables, nạp vào Data Model, thiết lập quan hệ một-nhiều và định nghĩa measure DAX.
- So sánh **Grand Total**, số dòng giao dịch, tổng theo cửa hàng/kênh và **số kiểm soát độc lập**.
- Phát hiện fact có **khóa cửa hàng không khớp dimension**, hiểu hàng `(blank)` và tác động của việc ẩn/bỏ lọc nhóm đó.
- Xác minh tính đúng sau khi sửa bảng danh mục hoặc làm mới dữ liệu, đồng thời xây checklist dùng khi bàn giao báo cáo BI.

## 1. Trước khi so: hai con số có thực sự cùng định nghĩa không?

**Đối soát (reconciliation)** không chỉ là so hai con số rồi trừ nhau. Muốn kết luận đúng/sai, hai bên phải có **cùng hợp đồng số đo**:

| Thành phần | Cần giống nhau giữa nguồn và Pivot |
|---|---|
| **KPI** | Doanh số *sau chiết khấu*, không nhầm doanh số gộp hoặc tiền thu. |
| **Grain** | Một dòng trên mỗi đơn trong ví dụ; không nhân bản đơn do join dimension. |
| **Trạng thái** | Chỉ các đơn `PAID` nếu đang đối soát KPI đã thanh toán. |
| **Kỳ thời gian** | Cùng tập ngày nghiệp vụ và múi giờ, cùng thời điểm dữ liệu đã chốt. |
| **Phạm vi tổ chức** | Cùng cửa hàng/kênh/tenant; cùng chính sách lọc và quyền truy cập. |
| **Đơn vị tiền** | Cùng **triệu VND**; không so VND nguyên với triệu VND. |
| **Phiên bản dữ liệu** | Nguồn và Data Model được nạp từ cùng snapshot hoặc đã điều chỉnh theo cùng quy tắc. |
| **Độ đầy đủ** | Không coi bản ghi thiếu hoặc chưa nạp xong là doanh số bằng 0. |

Trong Excel, công thức `SUM(FactSales[net_amount])` trên worksheet thường cộng cả dòng `CANCELLED` và `REFUNDED` nếu còn trong Table. Một measure DAX `Paid Net Sales` có điều kiện `status = "PAID"` có thể trả số nhỏ hơn **mà hoàn toàn đúng**. Ngược lại, nếu Pivot đang lọc riêng kênh `web`, phải so với **số kiểm soát của kênh web**, không được dùng tổng toàn bộ hai kênh làm chuẩn.

### 1.1. Ba tầng đối soát

```mermaid
flowchart TD
    A[Excel Table nguồn / snapshot đã chốt] --> B[Số kiểm soát độc lập]
    A --> C[Data Model và quan hệ]
    C --> D[Measure DAX]
    D --> E[PivotTable / PivotChart]
    B --> F{Cùng KPI, kỳ, bộ lọc, quyền?}
    E --> F
    F -- Chưa --> G[Chuẩn hóa phạm vi so sánh]
    F -- Rồi --> H{Tổng và phân rã khớp?}
    H -- Không --> I[Kiểm tra nguồn, khóa, quan hệ, refresh]
    H -- Có --> J[Đối soát chi tiết, nghiệm thu]
```

**Nguyên tắc:** luôn giữ **số kiểm soát ngoài PivotTable đang được kiểm tra**. Nếu lấy kết quả của một Pivot khác trên **cùng Data Model** làm chuẩn duy nhất, hai báo cáo có thể cùng mắc một lỗi và vẫn khớp nhau.

## 2. Bộ dữ liệu thực hành: 12 đơn bán trong tháng 7

Toàn bộ số liệu trong bài là **giả định để học**, không phản ánh hoạt động của doanh nghiệp có thật. Giả định các đơn có ngày bán thuộc **03–14/07/2026**, dữ liệu đã chốt tại **15/08/2026 08:00 (Asia/Ho_Chi_Minh)**. Mỗi dòng là **một đơn duy nhất**. Số tiền tính bằng **triệu VND**; các giá trị đã chuẩn hóa cùng tiền tệ và chưa xét hoàn tiền ngoài trạng thái ví dụ.

### 2.1. Bảng fact `FactSales`

Tạo worksheet `Data`, nhập các cột `A:H` từ hàng 1 đến hàng 13. Cột `net_amount` là kết quả **gross_amount − discount_amount**; trong ví dụ đã ghi sẵn để tiện kiểm tra.

| `order_id` | `sale_date` | `store_id` | `channel` | `status` | `gross_amount` | `discount_amount` | `net_amount` |
|---|---|---|---|---|---:|---:|---:|
| S01 | 03/07/2026 | A | web | PAID | 120 | 10 | **110** |
| S02 | 04/07/2026 | A | store | PAID | 180 | 0 | **180** |
| S03 | 05/07/2026 | B | web | PAID | 230 | 30 | **200** |
| S04 | 06/07/2026 | B | store | PAID | 150 | 10 | **140** |
| S05 | 07/07/2026 | C | web | PAID | 160 | 10 | **150** |
| S06 | 08/07/2026 | C | store | PAID | 110 | 0 | **110** |
| S07 | 09/07/2026 | A | web | **CANCELLED** | 90 | 0 | **90** |
| S08 | 10/07/2026 | B | web | **REFUNDED** | 70 | 0 | **70** |
| S09 | 11/07/2026 | A | store | PAID | 95 | 5 | **90** |
| S10 | 12/07/2026 | C | web | PAID | 210 | 10 | **200** |
| S11 | 13/07/2026 | **D** | web | PAID | 140 | 20 | **120** |
| S12 | 14/07/2026 | B | store | PAID | 80 | 0 | **80** |

Nhập `sale_date` là **kiểu ngày Excel**, không phải chuỗi văn bản. Chọn toàn bộ `A1:H13` → **Insert → Table** hoặc **Ctrl+T**, đánh dấu bảng có tiêu đề và đặt tên Table **`FactSales`**. Kiểm tra `net_amount` là kiểu số, `order_id` không rỗng và **12 ID không trùng**.

### 2.2. Bảng chiều ban đầu `DimStore`

Tạo worksheet `Stores`, nhập `A1:C4`, chuyển thành Excel Table tên **`DimStore`**:

| `store_id` | `store_name` | `region` |
|---|---|---|
| A | Cửa hàng A | Bắc |
| B | Cửa hàng B | Nam |
| C | Cửa hàng C | Nam |

**Cố ý có lỗi dữ liệu tham chiếu:** `FactSales` có đơn **S11 thuộc cửa hàng D**, nhưng `DimStore` **chưa có D**. Đây là một **khóa ngoại không khớp danh mục (orphan / unmatched dimension key)**, dùng để luyện điều tra chênh lệch. Không mặc định xóa S11 khỏi fact để báo cáo có vẻ khớp.

### 2.3. Các tổng kiểm soát tính trực tiếp từ fact

| Phạm vi kiểm soát | Số đơn | Tổng gross | Tổng discount | Tổng net |
|---|---:|---:|---:|---:|
| **Tất cả trạng thái** | **12** | **1.635** | **95** | **1.540** |
| **Chỉ PAID** | **10** | **1.475** | **95** | **1.380** |
| CANCELLED + REFUNDED | 2 | 160 | 0 | 160 |

Đối soát: `1.635 − 95 = 1.540` cho toàn bộ nguồn; **doanh số PAID** là `1.475 − 95 = 1.380`. Hai dòng bị loại khỏi KPI PAID có net `90 + 70 = 160`. Nếu Pivot báo **1.380** mà worksheet tổng tất cả trạng thái báo **1.540**, chênh **160** **không phải lỗi quan hệ** — đó là **hai phạm vi KPI khác nhau**.

### 2.4. Số kiểm soát PAID theo cửa hàng và kênh

| Cửa hàng | web | store | Tổng PAID |
|---|---:|---:|---:|
| A | 110 | 270 | **380** |
| B | 200 | 220 | **420** |
| C | 350 | 110 | **460** |
| **D (chưa có trong DimStore)** | **120** | 0 | **120** |
| **Tổng** | **780** | **600** | **1.380** |

Hàng D có doanh số PAID **120**. Tổng A/B/C là `380 + 420 + 460 = 1.260`; cộng D mới được **1.380**. Những số này là **đáp án độc lập** để đối chiếu khi dùng các chiều của Data Model.

## 3. Nạp các Excel Tables vào Data Model

Các thao tác dưới đây áp dụng cho **Excel desktop có hỗ trợ Data Model và Power Pivot** (chức năng/giao diện có thể khác theo phiên bản và giấy phép). Một số bản Excel trên nền tảng khác không có đầy đủ trình quản trị Power Pivot; khi đó có thể dùng Excel Windows phù hợp hoặc Power BI Desktop để thực hiện phần mô hình hóa. Không cố tìm tab Power Pivot ở phiên bản không hỗ trợ.

### 3.1. Chuẩn hóa nguồn trước khi nạp

1. Kiểm tra tên Table là `FactSales` và `DimStore`, tiêu đề cột khớp ví dụ.
2. `FactSales[order_id]`: duy nhất và không rỗng; các cột tiền là số; `sale_date` là ngày Excel hợp lệ.
3. `DimStore[store_id]`: **không trùng** A/B/C và không trống. **D chưa có** ở giai đoạn thử lỗi.
4. Không thêm dòng **Grand Total** vào Table fact. Dòng tổng nằm trong fact sẽ bị DAX cộng như giao dịch nếu không có điều kiện loại.
5. Xác nhận kỳ đang học và giá trị `status` dùng đúng `PAID`, `CANCELLED`, `REFUNDED` (không có khoảng trắng cuối hay cách viết thay thế).

### 3.2. Đưa Table vào Data Model

Có hai luồng thao tác phổ biến:

- **Power Pivot → Add to Data Model:** đặt con trỏ vào từng Table, dùng chức năng thêm vào Data Model.
- **Data → Get Data / From Table/Range → Power Query → Close & Load To... → Only Create Connection + Add this data to the Data Model:** phù hợp khi cần làm sạch, đổi kiểu hoặc kiểm tra trước khi nạp.

Sau khi thêm cả hai bảng, mở **Power Pivot → Manage** để xác nhận `FactSales` và `DimStore` xuất hiện với đúng số dòng. Đường đi menu có thể khác theo bản Excel; điều quan trọng là **hai bảng nằm trong cùng Data Model**, không chỉ tồn tại trên hai worksheet.

### 3.3. Thiết lập quan hệ đúng hướng

Trong **Diagram View**, tạo quan hệ:

```text
DimStore[store_id] (một, duy nhất)
        1  ───────────────<  *
FactSales[store_id] (nhiều, khóa ngoại)
```

Ý nghĩa: một cửa hàng có thể có **nhiều đơn**, mỗi đơn thuộc **một mã cửa hàng**. `DimStore[store_id]` phải duy nhất và cùng kiểu dữ liệu với `FactSales[store_id]`. Việc fact còn mã D chưa có trong dimension **không làm phép nối trở thành quan hệ nhiều-nhiều**; nó là **vấn đề dữ liệu tham chiếu** phải kiểm tra riêng.

```mermaid
erDiagram
    DIM_STORE ||--o{ FACT_SALES : "store_id"
    DIM_STORE {
        string store_id PK
        string store_name
        string region
    }
    FACT_SALES {
        string order_id PK
        date sale_date
        string store_id FK
        string channel
        string status
        decimal gross_amount
        decimal discount_amount
        decimal net_amount
    }
```

Lúc này `DimStore` chỉ có A/B/C. **Không xóa mã D khỏi FactSales**, cũng không sửa mã D thành C để “đẹp bảng”. Tình huống này sẽ giúp phát hiện một loại chênh lệch rất phổ biến: **tổng fact đúng, phân rã theo tên chiều bị thiếu**.

## 4. Tạo measure DAX có hợp đồng rõ ràng

Trong Power Pivot, tạo các **measures** (ví dụ ở Calculation Area hoặc qua **Power Pivot → Measures → New Measure** tùy phiên bản), không dùng một calculated column cộng lặp lại toàn bảng cho từng đơn.

```dax
Net Amount := SUM(FactSales[net_amount])

Paid Net Sales :=
CALCULATE(
    [Net Amount],
    FactSales[status] = "PAID"
)

Paid Gross :=
CALCULATE(
    SUM(FactSales[gross_amount]),
    FactSales[status] = "PAID"
)

Paid Discounts :=
CALCULATE(
    SUM(FactSales[discount_amount]),
    FactSales[status] = "PAID"
)

Paid Orders :=
CALCULATE(
    DISTINCTCOUNT(FactSales[order_id]),
    FactSales[status] = "PAID"
)

Paid Net Check := [Paid Gross] - [Paid Discounts] - [Paid Net Sales]
```

Lưu ý cách ghi `:=` ở đầu minh họa là **cú pháp khai báo tên measure**; trong cửa sổ **New Measure**, hãy nhập **tên** và **phần biểu thức sau dấu `=`/`:=`** vào đúng ô theo giao diện. DAX ở một số cấu hình khu vực dùng dấu `;` thay dấu `,` để phân cách đối số.

Các giá trị kỳ vọng **khi chưa lọc cửa hàng/kênh**:

| Measure | Kết quả | Vì sao? |
|---|---:|---|
| `[Net Amount]` | **1.540** | Cộng cả 12 đơn, gồm CANCELLED/REFUNDED. |
| `[Paid Net Sales]` | **1.380** | Chỉ 10 đơn PAID. |
| `[Paid Gross]` | **1.475** | Gross của 10 đơn PAID. |
| `[Paid Discounts]` | **95** | Discount của 10 đơn PAID. |
| `[Paid Orders]` | **10** | 10 `order_id` khác nhau có trạng thái PAID. |
| `[Paid Net Check]` | **0** | `1.475 − 95 − 1.380 = 0`. |

**Phân biệt `SUM` của Excel và DAX:** `SUM(FactSales[net_amount])` trong **DAX** được tính trong **filter context của Pivot**. Nó có thể thay đổi theo cửa hàng hoặc kênh được chọn. `SUM(FactSales[net_amount])` viết trong **ô worksheet Excel** trên Excel Table thì không tự thay đổi khi người dùng chỉ lọc/ẩn hàng của Table. Vì vậy, chỉ so những phép tính thực sự cùng điều kiện.

### 4.1. `CALCULATE` và điều kiện trạng thái

Measure `[Paid Net Sales]` **cố định điều kiện `PAID`**, nhưng vẫn chịu các bộ lọc khác như `DimStore[region]` hoặc `FactSales[channel]`. Khi người xem thêm một bộ lọc trực tiếp trên chính `FactSales[status]`, điều kiện trong `CALCULATE` có thể **ghi đè bộ lọc status cùng cột**. Đây là lựa chọn có chủ đích nếu measure phải luôn đo **doanh số đã thanh toán**; cần đặt tên/note rõ, hoặc dùng `KEEPFILTERS` nếu nghiệp vụ muốn **giao** điều kiện PAID với những lựa chọn trạng thái khác. Tránh hiển thị slicer trạng thái gây hiểu nhầm với KPI có điều kiện cố định.

Đối với dữ liệu fact **mỗi dòng là một dòng hàng trong đơn** thay vì một đơn như ví dụ, `COUNTROWS(FactSales)` không còn là số đơn. Nên xác định **grain** và dùng `DISTINCTCOUNT(order_id)` khi đo số đơn, đồng thời kiểm tra dòng hàng trùng/điều chỉnh để tổng tiền không bị nhân đôi.

## 5. Tạo bảng Control độc lập bằng công thức Excel

Tạo worksheet **`Control`** nằm ngoài Pivot. Các công thức dưới đây đọc **trực tiếp Excel Table nguồn `FactSales`**, không lấy lại số từ Power Pivot. Dùng dấu phẩy phân cách đối số; Excel ở một số cấu hình dùng dấu chấm phẩy.

| Mục kiểm soát | Công thức worksheet | Kỳ vọng |
|---|---|---:|
| Số bản ghi tất cả trạng thái | `=COUNTA(FactSales[order_id])` | **12** |
| Tổng net tất cả trạng thái | `=SUM(FactSales[net_amount])` | **1.540** |
| Số dòng trạng thái PAID | `=COUNTIFS(FactSales[status],"PAID")` | **10** |
| Tổng net PAID | `=SUMIFS(FactSales[net_amount],FactSales[status],"PAID")` | **1.380** |
| Tổng gross PAID | `=SUMIFS(FactSales[gross_amount],FactSales[status],"PAID")` | **1.475** |
| Tổng discount PAID | `=SUMIFS(FactSales[discount_amount],FactSales[status],"PAID")` | **95** |
| Tổng PAID kênh web | `=SUMIFS(FactSales[net_amount],FactSales[status],"PAID",FactSales[channel],"web")` | **780** |
| Tổng PAID kênh store | `=SUMIFS(FactSales[net_amount],FactSales[status],"PAID",FactSales[channel],"store")` | **600** |

`COUNTA` chỉ cho biết số ô có dữ liệu, **không bảo đảm order_id là duy nhất**. Với mẫu nhỏ có thể kiểm tra bằng `=ROWS(UNIQUE(FactSales[order_id]))` trên Excel hỗ trợ mảng động; với file không hỗ trợ, dùng cột phụ `COUNTIF` hoặc kiểm tra trùng khóa bằng Power Query. Nếu nguồn có bản ghi lỗi trống ID, phải cách ly/đánh dấu thay vì tiếp tục đối soát số đơn như dữ liệu hợp lệ.

### 5.1. Số kiểm soát theo từng cửa hàng

Trong `Control`, liệt kê mã cửa hàng **A, B, C, D** ở `A14:A17`. Tại `B14`, tính số PAID theo mã:

```excel
=SUMIFS(
    FactSales[net_amount],
    FactSales[status],"PAID",
    FactSales[store_id],A14
)
```

Kéo tới `B17`. Kết quả theo thứ tự **380, 420, 460, 120**; cộng lại **1.380**. Danh sách mã có thể xuất từ **tập khóa duy nhất của fact** để không vô tình bỏ mã D, ví dụ trên Excel có hỗ trợ mảng động: `=SORT(UNIQUE(FactSales[store_id]))`. Với dữ liệu lớn, có thể dùng Power Query **Group By** theo khóa fact để tạo đối soát độc lập, không chỉ dựa vào danh mục `DimStore` đang có lỗi.

### 5.2. Kiểm tra dòng nào chưa khớp dimension

Thêm vào **Excel Table `FactSales`** một cột hỗ trợ tên `store_match_count`; tại hàng dữ liệu đầu tiên của cột này nhập:

```excel
=COUNTIF(DimStore[store_id],[@store_id])
```

Excel Table sẽ tự mở công thức xuống 12 đơn. Với **S11/D** kết quả là **0**; các dòng có mã A/B/C là **1**. Giá trị **lớn hơn 1** cảnh báo bảng `DimStore` bị trùng khóa. Công thức trên là kiểm tra **worksheet**, không phải quan hệ DAX; sau khi thêm cột vào nguồn, chỉ nạp lại model khi thật sự cần sử dụng cột audit trong Data Model.

Trong `Control`, tổng net PAID của mã **không khớp** là:

```excel
=SUMIFS(
    FactSales[net_amount],
    FactSales[status],"PAID",
    FactSales[store_match_count],0
)
```

Kết quả **120 triệu VND**, đúng bằng đơn S11. Kiểm tra thêm số bản ghi không khớp: `=COUNTIFS(FactSales[status],"PAID",FactSales[store_match_count],0)` → **1**. Nếu có mã trùng ở dimension, xử lý **tính duy nhất** trước khi nối, không chấp nhận mối quan hệ mơ hồ chỉ để làm hết lỗi cảnh báo.

**Đối soát độc lập tối thiểu:** tổng PAID nguồn `1.380`; phần mã khớp dimension `1.260`; phần không khớp `120`; `1.260 + 120 = 1.380`. Tất cả ở **cùng phạm vi và phiên bản fact**.

## 6. Tạo PivotTable từ Data Model và kiểm tra Grand Total

Từ Excel: chọn **Insert → PivotTable → From Data Model** (hoặc **Power Pivot → PivotTable**, tùy giao diện). Tạo Pivot mới trên worksheet **`Pivot`**, bảo đảm chọn **Data Model**, không phải một Pivot thông thường chỉ từ Table `FactSales`.

Đầu tiên, **không chọn slicer hay bộ lọc**. Chỉ đưa `[Paid Net Sales]`, `[Paid Orders]` và `[Paid Net Check]` vào **Values**. Kỳ vọng lần lượt **1.380**, **10**, **0**. Điều này xác nhận measure ở phạm vi tổng đang phù hợp, nhưng **chưa kiểm chứng được bảng chiều `DimStore` đầy đủ**.

### 6.1. Phân rã theo khóa/nhãn cửa hàng của dimension

Kéo `DimStore[store_name]` vào **Rows**; giữ `[Paid Net Sales]` trong Values.

| Hàng Pivot theo `DimStore[store_name]` | Paid Net Sales, triệu VND |
|---|---:|
| Cửa hàng A | **380** |
| Cửa hàng B | **420** |
| Cửa hàng C | **460** |
| **`(blank)` / thành viên chưa khớp** | **120** |
| **Grand Total** | **1.380** |

Trong một mô hình quan hệ tabular, các bản ghi fact không khớp khóa dimension có thể được quy về một **thành viên trống/unknown** trong phép phân rã theo chiều. Tên nhãn và cách thể hiện có thể thay đổi theo phiên bản Excel/cấu hình báo cáo. Vì vậy cần xác nhận **đơn S11/D** bằng bước kiểm tra khóa, thay vì chỉ nhìn xem có hiện chữ `(blank)` không.

**Điểm dễ nhầm:** `Grand Total = 1.380` **có thể vẫn đúng** trong khi người dùng chỉ nhìn ba cửa hàng có tên A/B/C và cộng được **1.260**. Chênh **120** không nhất thiết do DAX cộng sai; nó có thể thuộc **nhóm chưa khớp danh mục**. Nếu người dùng **lọc bỏ `(blank)`**, phần D sẽ bị loại khỏi phạm vi hiển thị/tổng đã lọc, thường còn **1.260**. Khi so với số kiểm soát nguồn, phải ghi **bộ lọc bỏ unknown** chứ không âm thầm gọi đây là toàn doanh nghiệp.

### 6.2. Tách lỗi số đo khỏi lỗi phân loại

| Dấu hiệu | Nhóm nguyên nhân cần xem trước |
|---|---|
| Grand Total Pivot **1.540**, nhưng Control PAID **1.380** | Có thể dùng nhầm `[Net Amount]` thay `[Paid Net Sales]` hoặc thiếu điều kiện trạng thái. |
| Grand Total Pivot **1.380**, nhưng ba hàng A/B/C chỉ **1.260** | Có thể có mã fact chưa khớp dimension (D = 120) hoặc mục bị ẩn. |
| Grand Total Pivot **1.260** sau khi lọc bỏ `(blank)` | **Phạm vi Pivot đã khác** nguồn; cần hiện trạng thái lọc và truy nguyên unknown. |
| Grand Total Pivot **khác 1.380 dù không lọc** | Kiểm tra nguồn nạp, lần Refresh, kiểu tiền, điều kiện measure, ngày, khóa và tình trạng dữ liệu. |
| Tổng đúng, nhưng B/C hoán đổi | Kiểm tra `store_id`–`store_name` trong dimension, không chỉ chênh tổng. |

**Tổng khớp chưa đủ:** hai cửa hàng có thể bị gán sai tên nhưng tổng toàn bộ vẫn đúng. Phải kiểm tra **từng lát cắt theo cùng grain** và một số giao dịch mẫu, nhất là khi dimension có mã đổi tên hay lịch sử quản lý tổ chức.

## 7. Đối soát theo cửa hàng × kênh trước khi sửa dimension

Giữ `DimStore[store_name]` trong **Rows**, kéo `FactSales[channel]` vào **Columns** và `[Paid Net Sales]` vào **Values**. Không bật bộ lọc nào khác. Bảng kỳ vọng:

| Hàng Pivot | web | store | Grand Total |
|---|---:|---:|---:|
| Cửa hàng A | 110 | 270 | **380** |
| Cửa hàng B | 200 | 220 | **420** |
| Cửa hàng C | 350 | 110 | **460** |
| **`(blank)` / mã D chưa khớp** | **120** | — | **120** |
| **Grand Total** | **780** | **600** | **1.380** |

Trong ô **không có dòng PAID**, ví dụ D/store, Pivot có thể hiển thị trống thay vì `0`. Đó không phải lỗi nếu **không có giao dịch hợp lệ** và cách hiển thị được ghi rõ. Khi cần phân biệt *không có quan sát* với *0 đã xác minh*, phải dựa vào kiểm tra nguồn; không mặc định mọi ô trống đều là số 0.

### 7.1. So cùng bộ lọc bằng một số kiểm soát tương ứng

Khi dùng bộ lọc hoặc slicer **`channel = web`**, `[Paid Net Sales]` trong Pivot phải là **780**, không phải 1.380. Dòng A/B/C/unknown lần lượt **110, 200, 350, 120**. Số kiểm soát độc lập là:

```excel
=SUMIFS(
    FactSales[net_amount],
    FactSales[status],"PAID",
    FactSales[channel],"web"
)
```

Kỳ vọng **780**. Tương tự chọn `channel = store` cho **600**. Không gọi hiệu `1.380 − 780 = 600` là một sai lệch của Pivot; đó là **phần bị loại bởi bộ lọc kênh**.

Để kiểm tra cửa hàng B và kênh store, dùng:

```excel
=SUMIFS(
    FactSales[net_amount],
    FactSales[status],"PAID",
    FactSales[store_id],"B",
    FactSales[channel],"store"
)
```

Kỳ vọng **220**, khớp hàng B/cột store của Pivot. Muốn lập bảng kiểm tra toàn bộ các ô, sử dụng danh sách mã cửa hàng từ **fact**, rồi kết hợp `SUMIFS` theo mã và kênh, không chỉ chép các tên đang nhìn thấy từ dimension.

### 7.2. Cẩn thận khi lọc theo trường chiều

Nếu sử dụng `DimStore[region]` làm slicer, mô hình ban đầu có:

- Vùng **Bắc**: A = **380**.
- Vùng **Nam**: B + C = `420 + 460 = **880**`.
- D chưa có vùng trong `DimStore`, nên **120** không thuộc các lựa chọn vùng đã được ánh xạ; có thể xuất hiện dưới **`(blank)`**.

Không thể cộng `380 + 880 = 1.260` rồi khẳng định **toàn công ty chỉ có 1.260**. Đây là tổng **những cửa hàng đã khớp dimension**. Trước khi công bố doanh số theo vùng, cần xử lý D hoặc đặt nhãn rõ **“Chưa gán vùng: 120”** và công bố phạm vi của số tổng.

## 8. Sửa nguyên nhân: bổ sung cửa hàng D rồi kiểm tra lại

Đã xác định có một fact PAID mã D chưa được ánh xạ. Quy trình sửa đúng là **xác minh mã D từ danh mục cửa hàng nguồn/đơn vị phụ trách**, sau đó cập nhật bản ghi tham chiếu được phê duyệt. Trong **bài tập giả định**, xác nhận D là một cửa hàng hợp lệ, thuộc vùng **Trung**.

Thêm dòng sau vào **cuối Excel Table `DimStore`**:

| `store_id` | `store_name` | `region` |
|---|---|---|
| **D** | **Cửa hàng D** | **Trung** |

Thực hiện:

1. Kiểm tra `DimStore[store_id]` còn duy nhất, không có D thứ hai và không có ký tự trắng thừa.
2. Xác nhận Table đã mở rộng để bao gồm dòng D. Nếu dữ liệu đến từ **Power Query**, sửa tại **nguồn/danh mục hoặc bước truy vấn được quản trị**, không tự sửa tạm trên bảng kết quả có thể bị Refresh ghi đè.
3. Dùng **Data → Refresh All** hoặc thao tác Refresh thích hợp để Data Model và PivotTable nhận bản cập nhật; xác minh phiên bản và số dòng sau Refresh.
4. Mở lại Pivot theo `DimStore[store_name]` và `[Paid Net Sales]`.
5. Đối chiếu từng cửa hàng, tổng, kênh và kết quả kiểm tra khóa ở `Control`.

Kết quả sau sửa:

| Cửa hàng | web | store | Tổng PAID |
|---|---:|---:|---:|
| A | 110 | 270 | **380** |
| B | 200 | 220 | **420** |
| C | 350 | 110 | **460** |
| **D** | **120** | 0 | **120** |
| **Grand Total** | **780** | **600** | **1.380** |

Ở cấp vùng: **Bắc = 380, Nam = 880, Trung = 120**, tổng **1.380**. Sau khi công thức `store_match_count` tính lại, **S11/D có match count = 1**; tổng PAID của mã không khớp giảm từ **120 về 0**. **Không có đồng nào doanh số mới được sinh ra**: chỉ có phân loại tham chiếu được hoàn thiện.

### 8.1. Vì sao không nên sửa bằng cách loại D khỏi Pivot?

Nếu xóa giao dịch S11 hoặc lọc bỏ nhóm `(blank)` để “khớp” với 1.260, báo cáo sẽ **thay đổi phạm vi nghiệp vụ**. Đây không phải cách sửa quan hệ. Chỉ loại giao dịch nếu có **quy tắc loại trừ được phê duyệt và bằng chứng S11 không hợp lệ**; khi đó **cả số kiểm soát nguồn cũng phải áp cùng quy tắc** và có dấu vết điều chỉnh.

Một số báo cáo cho phép hiển thị nhóm **Unknown/Unmapped** có chủ ý trong khi đợi bổ sung danh mục. Khi đó cần kèm **số lượng, tổng tiền, tỷ lệ chưa khớp, nguyên nhân và người xử lý**, không diễn giải nhóm này như một cửa hàng thật.

## 9. Những lỗi mô hình làm Pivot sai dù số nguồn đúng

| Hiện tượng | Nguyên nhân có thể | Cách phát hiện và sửa |
|---|---|---|
| **Khóa bên một bị trùng** | `DimStore` có hai dòng mã B. | Kiểm tra `COUNTIF > 1`; xây dimension duy nhất theo khóa thực tế. Không tạo quan hệ mơ hồ. |
| **Fact không khớp dimension** | S11 dùng D nhưng bảng cửa hàng chỉ có A/B/C. | Tách `UNMAPPED`, đo chênh theo mã và bổ sung dimension sau xác minh. |
| **Kiểu khóa không đồng nhất** | Fact dùng số `001`, dimension lưu text `001`, hoặc khoảng trắng. | Chuẩn hóa kiểu/định dạng khóa theo thiết kế; không làm mất số 0 đầu với mã định danh. |
| **Nối sai grain** | Fact theo dòng hàng nhưng dimension chứa nhiều phiên bản cùng mã. | Xác định khóa thay thế/version; bảo đảm một khóa bên dimension là duy nhất. |
| **Không có quan hệ hiệu lực** | Dùng trường chiều không có đường lọc tới Fact. | Xem Diagram View, quan hệ active và hướng/đường lọc đang áp dụng. |
| **Sai KPI/measure** | Dùng tổng net mọi trạng thái thay vì PAID. | So `1.540` với `1.380`, kiểm tra biểu thức DAX. |
| **Giá trị bị nhân trước khi nạp** | Merge Power Query làm một đơn thành nhiều dòng. | Đối soát 12 `order_id` và tổng 1.540 ở **từng bước** làm sạch/merge. |
| **Thiếu dòng khi nạp** | Filter trong Power Query đã bỏ S11 hoặc một ngày dữ liệu. | Kiểm tra Applied Steps, row count, kỳ/snapshot, bảng được load. |
| **Mã tên bị gán sai** | Mã B trỏ nhầm sang “Cửa hàng C”. | So mã fact/dimension và số từng cửa hàng; Grand Total đúng không bảo đảm tên đúng. |
| **Trộn kỳ hoặc đơn vị tiền** | Một bảng dùng triệu VND, bảng khác dùng VND nguyên. | Chuẩn hóa đơn vị, kỳ, tiền tệ và `as_of` trước khi so. |

### 9.1. Vì sao quan hệ một-nhiều cần khóa duy nhất?

Trong mô hình sao, `DimStore` có **một bản ghi hợp lệ cho mỗi khóa** và `FactSales` có nhiều đơn cho khóa đó. Nếu `DimStore` có hai dòng B với cùng `store_id`, không thể mặc định Power Pivot biết dòng nào mô tả B; một quan hệ một-nhiều chuẩn sẽ yêu cầu khóa ở phía một **duy nhất**. Không giải quyết bằng cách ép sang nhiều-nhiều mà không hiểu **grain, tính duy nhất và ý nghĩa thời gian**.

Nếu doanh nghiệp cần giữ **lịch sử đổi vùng của B**, có thể dùng `store_key` thay thế theo từng phiên bản (*slowly changing dimension*) và gán đúng `store_key` cho fact theo thời gian hiệu lực. Không tạo hai bản ghi cùng khóa `store_id` trên phía một rồi hy vọng Power Pivot tự chọn đúng vùng theo ngày.

### 9.2. Đối soát sau mỗi bước Power Query

Khi nguồn được nạp qua Power Query, một phép **Merge** có thể làm mất dòng (*inner join* với mã thiếu) hoặc tạo dòng lặp (bảng ghép có mã trùng). Nên giữ các phép kiểm tra:

- **Trước Merge:** số dòng, tổng gross, discount, net, số khóa giao dịch duy nhất.
- **Sau Merge:** cùng các số đo; xác nhận không nhân dòng, không biến mất các mã chưa khớp ngoài ý muốn.
- **Sau lọc `PAID`:** 10 đơn, gross **1.475**, discount **95**, net **1.380**.
- **Sau ánh xạ vùng:** cả bốn cửa hàng được phân loại hoặc tồn tại nhóm **UNMAPPED** có đối soát rõ.

Không dựa hoàn toàn vào việc các cột đều có vẻ “đủ tên” trong Pivot: một Merge sai có thể tạo nhiều hàng giống nhau hoặc bỏ những hàng khó nhìn thấy.

## 10. Dùng Power Query để tìm khóa chưa khớp bằng Left Anti Join

Ngoài cột `COUNTIF` trên worksheet, có thể dùng Power Query làm phép kiểm tra tham chiếu trong quy trình ETL:

1. Tạo query nguồn cho `FactSales` và `DimStore`, chuẩn hóa kiểu `store_id` (cùng kiểu text, quy tắc dấu trắng/case đã định).
2. Chọn **query `FactSales` làm bảng bên trái** và `DimStore` làm bảng bên phải.
3. **Merge Queries** theo `store_id`, chọn kiểu nối **Left Anti (rows only in first)**. Ý nghĩa: lấy các fact **không khớp bất kỳ dòng dimension nào**.
4. Trước khi xem kết quả, áp điều kiện KPI cần audit, ví dụ **status = PAID**, hoặc báo cáo cả hai mức **toàn nguồn** và **PAID**.
5. Kết quả đối với dữ liệu ban đầu là **S11/D**, `net_amount = 120` (1 dòng PAID); sau khi bổ sung D, phải **không còn dòng PAID unmatched**.

Nếu mục tiêu là biết **mã cửa hàng nào chưa có**, có thể lấy tập khóa duy nhất của fact rồi Left Anti tới dimension; nếu mục tiêu là **tác động tiền và số đơn**, phải giữ fact theo grain đơn để tổng hợp. Quan hệ Left Anti trong **bảng kiểm tra chất lượng** không được vô tình thay thế nguồn fact chính bằng tập đã loại các mã không khớp.

**Cơ chế khác nhau:** `Left Anti` là phép truy vấn phát hiện **không khớp**; một quan hệ Data Model cho phép lọc/nhóm từ dimension xuống fact. Dùng đúng công cụ cho đúng vấn đề thay vì tạo một loạt `VLOOKUP` rồi xóa các dòng có `#N/A`.

## 11. Phạm vi lọc, Grand Total và số kiểm soát phải đi cùng nhau

Một PivotTable tính measure trong **filter context** bao gồm trường Rows, Columns, slicer, report filter và một số bộ lọc/quan hệ trong Data Model. Vì vậy, không so **tổng toàn nguồn** với **tổng đã lọc** rồi báo lỗi.

| Phạm vi trên báo cáo sau khi sửa D | Paid Net Sales từ Pivot | Số kiểm soát trực tiếp nguồn |
|---|---:|---:|
| Toàn bộ cửa hàng, mọi kênh | **1.380** | `SUMIFS(net,status,"PAID") = 1.380`. |
| Chỉ kênh web | **780** | `SUMIFS(net,status,"PAID",channel,"web") = 780`. |
| Chỉ kênh store | **600** | `SUMIFS(net,status,"PAID",channel,"store") = 600`. |
| Chỉ cửa hàng A | **380** | `SUMIFS(net,status,"PAID",store_id,"A") = 380`. |
| Chỉ cửa hàng B và kênh store | **220** | `SUMIFS(net,status,"PAID",store_id,"B",channel,"store") = 220`. |
| Chỉ vùng Nam (B+C) | **880** | `SUMIFS` PAID của B **420** + C **460**. |
| Chỉ vùng Bắc và kênh web | **110** | PAID của A/web **110**. |
| Chỉ vùng Trung (D) | **120** | PAID của D **120**. |

Trong bảng, `net`, `status`, `channel`, `store_id` là cách viết tắt tên cột `FactSales[...]` để dễ đọc. Trong Excel cần dùng **đúng structured references** như các công thức ở mục 5 và 7, hoặc dùng bảng kiểm soát theo các mã đã được xác nhận.

### 11.1. Khi Grand Total không bằng tổng các ô đang nhìn thấy

Hãy hỏi lần lượt:

1. Có **nhóm `(blank)`**, mục bị ẩn hoặc trường chiều thiếu mapping không?
2. Có bộ lọc **Label Filter, Value Filter**, slicer hoặc phân cấp khiến một số mục không hiện không?
3. Có đang trộn **measure không cộng được** (như tỷ lệ, khách hàng duy nhất) vào phép cộng các dòng không?
4. Có một **measure riêng của Grand Total** được DAX tính lại trong ngữ cảnh tổng, thay vì đơn giản cộng các phần tử hàng không? Điều này có thể đúng về mặt toán học với chỉ số không cộng được.
5. Các số tiền có bị **làm tròn khi hiển thị**? Tổng các nhãn đã làm tròn có thể lệch nhẹ so với phép tính từ giá trị gốc.

Với measure **doanh số cộng được** trong ví dụ, việc tổng 1.380 nhưng ba hàng A/B/C chỉ 1.260 là **tín hiệu kiểm tra dữ liệu tham chiếu**, không phải dấu hiệu nên sửa công thức Grand Total bằng cách cộng thủ công các ô hiển thị.

## 12. Refresh đúng để tránh số cũ và bản nguồn mới bị đem so

Một workbook có thể chứa **Excel Table nguồn mới**, **Power Query kết quả cũ**, **Data Model chưa nạp lại**, và **Pivot cache/báo cáo chưa Refresh**. Các tầng này không nhất thiết cùng cập nhật chỉ vì người dùng nhìn thấy một dòng mới trên worksheet.

Quy trình vận hành gợi ý:

1. **Chốt snapshot/phiên bản nguồn:** kỳ, múi giờ, quy tắc ghi nhận doanh số và số giao dịch hợp lệ.
2. **Kiểm tra chất lượng bảng nguồn:** ID duy nhất, đủ ngày, đúng kiểu số, không có lỗi giao dịch chưa giải quyết.
3. **Cập nhật dimension:** mã cửa hàng, tên, vùng và phiên bản có hiệu lực, bảo đảm khóa phía một duy nhất.
4. **Refresh các query/connection và Data Model:** dùng **Data → Refresh All** hoặc thứ tự phụ thuộc đã được thiết kế; xác minh log/kết quả thực tế, không chỉ nhấn nút.
5. **Refresh PivotTable/PivotChart** nếu cần, xác nhận bảng mới và bộ lọc hiện hành.
6. **Đọc lại `Control` độc lập** từ nguồn tương ứng với snapshot đó và đối chiếu: tổng, số đơn, theo cửa hàng, theo kênh.
7. **Ghi kết quả kiểm tra:** phiên bản dữ liệu, thời điểm, rule/KPI, người thực hiện, lỗi còn mở và trạng thái phát hành.

Nếu người dùng dùng **slicer/filter còn lưu từ lần xem trước**, một Pivot có thể trông thiếu dữ liệu dù vừa Refresh thành công. Trước kiểm thử tổng toàn bộ, hãy **Clear All Filters** hoặc ghi rõ bộ lọc nào vẫn đang hoạt động; sau đó kiểm thử lại các lát cắt đã thiết kế.

**Không công bố khi chưa đủ kỳ:** dù báo cáo mẫu chỉ có tháng 7 đã chốt, trong vận hành thực cần tách **kỳ đã hoàn tất** và **kỳ đang tải**. Số 0 đã xác nhận khác dữ liệu đến muộn; đừng lấy giá trị tạm trong một Pivot làm kết luận cuối kỳ.

## 13. Bộ kiểm thử chấp nhận mẫu Data Model

| Mã ca | Nội dung kiểm tra | Kết quả kỳ vọng |
|---|---|---|
| T01 | Tổng 12 đơn tất cả trạng thái ở worksheet | **1.540**, 12 bản ghi. |
| T02 | Tổng 10 đơn PAID ở Control | **1.380**, gross 1.475, discount 95. |
| T03 | Tổng measures chưa lọc | `[Net Amount]=1.540`, `[Paid Net Sales]=1.380`, `[Paid Orders]=10`. |
| T04 | Kiểm tra `[Paid Net Check]` | **0** cho toàn bộ và các lát cắt hợp lệ trong ví dụ. |
| T05 | Pivot theo cửa hàng **trước sửa D** | A380, B420, C460, unknown120, **Grand Total 1.380**. |
| T06 | Chỉ cộng các hàng A/B/C | **1.260**, chênh với Control **120** cần giải thích. |
| T07 | Kiểm tra `store_match_count` trước sửa | S11/D = **0**; tổng PAID unmatched = **120**. |
| T08 | Lọc kênh web trước sửa | A110, B200, C350, unknown120, **Grand Total 780**. |
| T09 | Bổ sung D hợp lệ và Refresh | Có cửa hàng D = **120**, không còn unknown, tổng **1.380**. |
| T10 | Kiểm tra vùng sau sửa | Bắc380, Nam880, Trung120; tổng **1.380**. |
| T11 | Kiểm tra khóa dimension trùng | Mỗi `store_id` của `DimStore` có **đúng một** dòng. |
| T12 | Kiểm tra scope B/store | Pivot và Control cùng **220**. |
| T13 | Kiểm tra sau khi bật rồi xóa slicer | Giá trị theo bộ lọc thay đổi đúng; sau reset trở lại **1.380**. |
| T14 | Thử sửa trùng ID đơn trong bản sao thử | Kiểm tra duy nhất thất bại; không coi tổng tăng là tăng trưởng thật. |
| T15 | Thử người xem ít quyền | Chỉ xem/xuất được đúng phạm vi; không dùng Control chứa dữ liệu ngoài quyền để phát tán. |

**Đặc biệt:** `Paid Net Check = 0` chỉ chứng minh phép đối chiếu **gross − discount = net** trong cùng Data Model. Nó **không tự chứng minh** model đủ mọi giao dịch nguồn, mapping đúng tên hoặc quyền truy cập đã an toàn. Vì vậy phải giữ thêm kiểm soát **độc lập từ nguồn** và đối soát từng khóa.

## 14. Bài tập thực hành

Dùng **đúng 12 dòng FactSales**, danh mục **A/B/C ban đầu**, sau đó bổ sung D theo hướng dẫn ở mục 8. Mọi số tiền tính bằng **triệu VND**. Hãy tự giải trước khi xem đáp án.

1. Tính tổng `net_amount` toàn bộ nguồn và tổng chỉ các đơn `PAID`. Vì sao hai số khác nhau?
2. Viết công thức worksheet Excel để đối soát KPI `PAID` và measure DAX tương ứng trong Data Model.
3. Lập Pivot theo `DimStore[store_name]` và `[Paid Net Sales]` trước khi bổ sung D. Ba hàng tên cửa hàng có tổng bao nhiêu? Vì sao Grand Total vẫn có thể là **1.380**?
4. Khi người dùng ẩn `(blank)` trong Pivot rồi thấy tổng **1.260**, có nên sửa measure thành tổng `1.260` để khớp giao diện không? Giải thích.
5. Tính **PAID** theo hai kênh `web`/`store`, kiểm tra tổng và liệt kê doanh số từng kênh của cửa hàng B.
6. Dùng `COUNTIF(DimStore[store_id],[@store_id])` trên fact, cho biết đơn nào không khớp và tác động tiền là bao nhiêu. Làm gì với dòng đó trước khi công bố?
7. Sau khi danh mục được xác minh và bổ sung **D = Cửa hàng D, vùng Trung**, báo cáo theo vùng phải cho ba con số nào? Grand Total có thay đổi không?
8. Giả sử `DimStore` chứa **hai dòng B**. Vì sao không thể tùy ý giữ quan hệ một-nhiều chuẩn? Nêu ít nhất hai cách kiểm tra lỗi tham chiếu.
9. Pivot đã lọc riêng `web`, nhưng người kiểm tra dùng `Control` tổng tất cả kênh. Chênh lệch sẽ là bao nhiêu? Nên sửa quy trình đối soát thế nào?
10. Viết các bước tối thiểu để phát hiện một sự khác biệt phát sinh **sau khi Refresh**, phân biệt lỗi nguồn, quan hệ, công thức DAX và bộ lọc.
11. Nếu chuyển nguồn từ **một dòng/đơn** thành **nhiều dòng/mặt hàng trong đơn**, công thức đo **số đơn** và kiểm tra chênh KPI cần lưu ý điều gì?
12. Vì sao việc `[Paid Net Check]=0` và Grand Total của Pivot khớp nguồn vẫn **chưa đủ** để xác nhận báo cáo theo cửa hàng đúng hoàn toàn?

### Đáp án tự đối chiếu

1. Toàn bộ nguồn **1.540**; chỉ `PAID` **1.380**; hai dòng `CANCELLED` và `REFUNDED` có net `90 + 70 = 160`, bị loại khỏi KPI PAID.
2. Worksheet: `=SUMIFS(FactSales[net_amount],FactSales[status],"PAID")` → **1.380**. DAX: `Paid Net Sales := CALCULATE(SUM(FactSales[net_amount]),FactSales[status]="PAID")` → **1.380** trong ngữ cảnh tổng chưa lọc.
3. A **380**, B **420**, C **460** → tổng tên cửa hàng **1.260**. Fact S11/D **120** chưa có mã ở dimension, nên Data Model có thể nhóm dưới `(blank)` trong Pivot và Grand Total **1.380**.
4. **Không.** 1.260 là tổng sau khi loại nhóm chưa khớp hoặc chỉ cộng ba hàng có tên, **khác phạm vi** toàn nguồn PAID. Cần đối soát D và bổ sung dimension hợp lệ hoặc công bố nhóm chưa gán, không tùy ý thay measure.
5. Kênh **web 780**, **store 600**, cộng **1.380**. B/web **200**, B/store **220**, tổng B **420**.
6. **S11/D** có `store_match_count=0`, net **120**. Kiểm tra D trong danh mục chính thức, bổ sung mapping đúng vùng/hiệu lực hoặc đưa nhóm chưa khớp vào báo cáo chất lượng; không âm thầm xóa đơn.
7. **Bắc 380, Nam 880, Trung 120**, tổng **1.380**. Việc bổ sung D chỉ sửa **phân loại**, không làm phát sinh doanh thu mới.
8. Khóa ở phía một của quan hệ chuẩn phải **duy nhất**. Kiểm tra `COUNTIF`/Power Query Group By số lần mã xuất hiện, kiểm tra tính duy nhất và phiên bản hiệu lực; phải chuẩn hóa dimension hoặc dùng khóa thay thế đúng lịch sử thay vì ép quan hệ sai.
9. `1.380 − 780 = **600 triệu**` là phần doanh số PAID của kênh store, **không phải lỗi** của Pivot. Phải áp **cùng điều kiện `channel="web"`** cho số kiểm soát nguồn; khi đó hai bên đều **780**.
10. Chốt cùng snapshot/`as_of`, kiểm tra nguồn và số đơn/tiền; xác nhận các Table/Query/Model đã Refresh; kiểm tra biểu thức DAX và status; xóa/ghi nhận bộ lọc Pivot; đối soát tổng **và theo store/channel**, tìm unmatched/duplicate keys; lưu kết quả kiểm tra trước phát hành.
11. `COUNTROWS` có thể đếm **dòng hàng**, không phải đơn. Cần `DISTINCTCOUNT(order_id)` nếu phù hợp; kiểm tra tổng `net_amount` và grain của các phép join/chiết khấu để không nhân tiền hoặc đếm trùng đơn.
12. Có thể có **mã gán sai tên/vùng**, bộ lọc ẩn nhóm, hoặc hai phía cùng dùng một nguồn/logic sai. Phải so **từng khóa**, kiểm tra unmatched, quyền truy cập, tính duy nhất ID, mẫu giao dịch và **số kiểm soát độc lập** ngoài Data Model.

## 15. Checklist bàn giao PivotTable dùng Data Model

| Câu hỏi cần xác nhận | Tiêu chí nghiệm thu |
|---|---|
| **KPI** | `Paid Net Sales` dùng cùng trạng thái, grain, đơn vị và kỳ với số kiểm soát. |
| **Nguồn** | Excel Table/Power Query đã nạp đúng **12 dòng**, kiểm tra trùng, đủ kỳ và mốc chốt. |
| **Measure** | `[Net Amount]=1.540`, `[Paid Net Sales]=1.380`, `[Paid Orders]=10`. |
| **Độc lập** | Có worksheet `Control` tính trực tiếp nguồn, không chỉ một Pivot thứ hai. |
| **Khóa quan hệ** | `DimStore[store_id]` duy nhất; `FactSales[store_id]` đúng kiểu và cùng quy ước. |
| **Chưa khớp** | D/S11 được phát hiện và xử lý; không bỏ `(blank)` vô cớ. |
| **Phân rã** | A380, B420, C460, D120; kênh web780 và store600. |
| **Lọc** | Khi bật slicer, số kiểm soát nguồn dùng cùng phạm vi/kỳ/quyền. |
| **Refresh** | Bảng, query, Data Model và Pivot cùng snapshot đã được xác minh sau Refresh. |
| **Chất lượng** | Không có dòng nhân bản, dữ liệu thiếu bị coi là 0 hoặc mã sai phân loại. |
| **Bảo mật** | Người dùng xem/xuất đúng phạm vi, không dùng ẩn hàng/slicer thay phân quyền. |
| **Vận hành** | Có người sở hữu KPI/nguồn, quy trình thay đổi dimension, ghi lỗi và kết quả đối soát. |

**Ghi nhớ:** Một PivotTable dùng Data Model **có thể đúng ở Grand Total nhưng sai hoặc thiếu khi phân rã theo dimension**. Đối soát đáng tin cậy phải bắt đầu từ **tổng kiểm soát nguồn độc lập**, dùng **cùng KPI, kỳ và bộ lọc**, kiểm tra **khóa/quan hệ và thành viên chưa khớp**, sau đó **Refresh và thử lại từng lát cắt**. Chỉ khi cả tổng, chi tiết và phạm vi dữ liệu được đối chiếu nhất quán, báo cáo Power Pivot mới đủ cơ sở để hỗ trợ quyết định kinh doanh.
