# Quản lý chiều dùng chung và kết hợp nhiều quy trình nghiệp vụ

Một doanh nghiệp bán lẻ muốn xem **doanh số, hàng hoàn trả và tồn kho** trên cùng dashboard. Ba chỉ số đến từ ba quy trình khác nhau: đặt/bán hàng, xử lý hàng trả và chụp số dư kho. Nếu nối trực tiếp tất cả bảng giao dịch theo mã sản phẩm, một sản phẩm có nhiều dòng bán và nhiều dòng trả có thể khiến số lượng lẫn doanh thu bị nhân lên. Nếu mỗi hệ thống đặt mã sản phẩm hoặc lịch báo cáo khác nhau, kết quả còn khó so sánh dù phép JOIN chạy được.

Trong **Business Intelligence (BI)**, cách giải quyết ở lớp mô hình dữ liệu là thiết kế **chiều dùng chung (conformed dimensions)** cho những khái niệm nghiệp vụ thống nhất, giữ **mỗi quy trình một bảng fact đúng độ hạt**, rồi kết hợp kết quả ở mức phân tích chung đã xác định. Bài này trình bày phương pháp đó để xây báo cáo phục vụ quyết định kinh doanh trên Excel, Power BI, Tableau hoặc Looker.

> **Nguyên tắc xuyên suốt:** Dùng chung một chiều chỉ khi các hệ thống thực sự thống nhất **đối tượng, mã định danh và ý nghĩa thuộc tính**; kết hợp nhiều quy trình bằng cách **tổng hợp riêng từng fact rồi ghép theo chiều chung**, trừ khi có quan hệ chi tiết được định nghĩa rõ ràng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **fact**, **dimension**, **độ hạt (grain)**, **chiều dùng chung** và **vai trò của chiều ngày**.
2. Lập **ma trận bus** để xác định chiều nào áp dụng được cho các quy trình nghiệp vụ.
3. Thiết kế **dim_product** hoặc **dim_date** dùng chung mà vẫn bảo đảm khóa, mã nghiệp vụ và định nghĩa nhất quán.
4. Kết hợp dữ liệu bán hàng, hoàn trả và tồn kho mà không tạo **fanout** hoặc cộng dồn sai ảnh chụp số dư.
5. Nêu quy tắc quản trị khi hệ thống nguồn đổi mã, danh mục thay đổi theo thời gian hoặc một chiều không dùng được ở một quy trình.

## 2. Từ câu hỏi quản trị đến mô hình nhiều quy trình

Một câu hỏi BI có thể liên quan đến nhiều quy trình:

| Câu hỏi | Quy trình phát sinh dữ liệu | Fact cần có | Thời điểm nghiệp vụ |
|---|---|---|---|
| Tháng này bán được bao nhiêu sản phẩm và bao nhiêu tiền? | Bán hàng | **fact_sales_line** | Ngày bán/ghi nhận bán được xác nhận |
| Tháng này đã hoàn trả bao nhiêu sản phẩm và bao nhiêu tiền? | Hoàn trả | **fact_return_line** | Ngày hoàn trả được ghi nhận |
| Cuối tháng còn bao nhiêu hàng? | Quản lý kho | **fact_inventory_daily** | Thời điểm chụp số dư cuối ngày |

Ba bảng không có cùng loại dòng dữ liệu:

- Một dòng bán hàng biểu diễn **một dòng hàng trên chứng từ bán**.
- Một dòng hoàn trả biểu diễn **một dòng hàng trả**; một dòng bán có thể được hoàn trả nhiều lần hoặc trả một phần.
- Một dòng tồn kho biểu diễn **tồn của một sản phẩm tại một kho và một thời điểm chụp**, không phải giao dịch bán hoặc trả.

Nếu cố ghép ba bảng theo `product_id` ngay ở cấp giao dịch, cùng một sản phẩm có **3 dòng bán × 2 dòng trả × 4 dòng tồn kho theo kho/ngày** sẽ tạo tới **24 dòng** trước khi tính tổng. Dù không có bản ghi trùng trong từng bảng, **kết quả JOIN vẫn nhân số dòng**.

### 2.1. Fact và dimension đảm nhiệm việc gì?

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Fact** | Ghi sự kiện hoặc trạng thái có số đo, tại một độ hạt cụ thể. | Số lượng bán, tiền bán, số lượng trả, tồn kho cuối ngày. |
| **Dimension** | Ghi thuộc tính dùng để lọc, nhóm và giải thích fact. | Sản phẩm, khách hàng, thời gian, cửa hàng, kho. |
| **Dimension dùng chung** | Cùng một định nghĩa chiều được dùng nhất quán qua nhiều quy trình. | Một sản phẩm chuẩn có cùng mã và nhóm ngành hàng trong cả sales và returns. |
| **Conformed attribute** | Thuộc tính có định nghĩa/tập giá trị nhất quán để nhóm số liệu từ các fact khác nhau. | `product_category`, `fiscal_month`. |

**Chiều dùng chung không chỉ là hai bảng có cột cùng tên.** Hai cột `customer_id` có thể dùng mã nội bộ khác nhau, hai cột `region` có thể phân vùng địa lý khác nhau và hai trường `date` có thể đại diện cho những sự kiện khác nhau.

## 3. Thiết kế ma trận bus (bus matrix)

**Bus matrix** là bảng có **quy trình nghiệp vụ ở các dòng** và **chiều phân tích ở các cột**. Nó giúp nhìn thấy những chiều có thể chuẩn hóa để kết hợp nhiều quy trình. Dấu ✓ biểu thị chiều có áp dụng, dấu — biểu thị không có hoặc không phù hợp ở độ hạt đó.

| Quy trình / Fact | Ngày chuẩn | Sản phẩm chuẩn | Khách hàng chuẩn | Kênh bán | Cửa hàng/điểm xử lý | Kho |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Bán hàng / `fact_sales_line` | ✓ ngày bán | ✓ | ✓ nếu biết | ✓ | ✓ điểm bán | — hoặc có theo thiết kế |
| Hoàn trả / `fact_return_line` | ✓ ngày trả | ✓ | ✓ nếu có định danh | ✓ theo quy ước | ✓ điểm nhận trả | — hoặc có |
| Tồn kho / `fact_inventory_daily` | ✓ ngày chụp | ✓ | — | — | — | ✓ |

Từ ma trận, **ngày** và **sản phẩm** là hai chiều có khả năng sử dụng chung cho cả ba quy trình. Tuy nhiên:

- **Ngày bán, ngày trả và ngày chụp kho** là **ba vai trò của cùng lịch chuẩn**, không phải cùng một sự kiện nghiệp vụ.
- **Khách hàng** không có ý nghĩa tự nhiên ở mức tồn kho sản phẩm/kho; không thêm `customer_id` giả vào fact tồn kho chỉ để đồng bộ cột.
- **Điểm bán và điểm nhận trả** có thể dùng chung bảng địa điểm nếu cùng hệ thống định danh, nhưng chúng là **vai trò khác nhau**; một hàng trả có thể được nhận ở nơi khác điểm bán.
- **Kho** và **cửa hàng** có thể cùng một địa điểm vật lý ở một số doanh nghiệp, nhưng không thể coi là một chiều duy nhất nếu định nghĩa nghiệp vụ và phạm vi khác nhau.

Ma trận bus cũng là kế hoạch triển khai: có thể bắt đầu với chiều **sản phẩm** và **ngày**, sau đó bổ sung khách hàng, kênh, địa điểm khi đã giải quyết các khác biệt về định danh và phạm vi.

## 4. Thế nào là một chiều thực sự dùng chung?

Chiều dùng chung phải đáp ứng **đồng nhất về nghiệp vụ** và **có thể tham chiếu đúng trong dữ liệu**.

### 4.1. Mã chung và ánh xạ mã nguồn

Ví dụ cùng một sản phẩm được nhận diện ở các hệ thống:

| Hệ thống | Mã nguồn | Mã sản phẩm doanh nghiệp | Tên chuẩn |
|---|---|---|---|
| POS | `POS-1001` | `P01` | Bình giữ nhiệt 500 mL |
| Website | `WEB-FLASK-05` | `P01` | Bình giữ nhiệt 500 mL |
| ERP | `FG-0001` | `P01` | Bình giữ nhiệt 500 mL |
| Quản lý kho | `KHO-01` | `P01` | Bình giữ nhiệt 500 mL |

Đây là **ánh xạ minh họa**, không phải danh mục sản phẩm của một doanh nghiệp có thật. Một bảng `map_product_source` có thể chứa `source_system`, `source_product_code`, `enterprise_product_code`, `valid_from`, `valid_to`, `mapping_status` và `approved_by`.

Các bước cần làm:

1. Chốt **định nghĩa sản phẩm** (SKU/biến thể/quy cách đóng gói) được xem là một đối tượng trong BI.
2. Chọn **khóa định danh doanh nghiệp** ổn định, không suy đoán mã chung bằng cách cắt chuỗi nguồn.
3. Kiểm tra tính duy nhất của ánh xạ **theo nguồn và thời gian hiệu lực**: một mã nguồn phải ánh xạ về đúng một sản phẩm chuẩn tại thời điểm cần tra.
4. Giữ mã nguồn và lịch sử mapping để truy vết và nạp lại dữ liệu.
5. Đưa trường hợp chưa ánh xạ hoặc ánh xạ mâu thuẫn vào hàng đợi xác minh; không tự gán sang một sản phẩm chỉ vì tên gần giống.

**Chú ý:** Hai hệ thống có thể sử dụng cùng chuỗi `1001` cho hai sản phẩm hoàn toàn khác nhau. Khóa ánh xạ thường cần **`source_system + source_product_code`** và thời gian hiệu lực.

### 4.2. Chuẩn hóa thuộc tính, đơn vị và phân cấp

Một chiều sản phẩm dùng chung thường có:

| Thuộc tính | Cách chuẩn hóa |
|---|---|
| `product_key` | Khóa kỹ thuật một dòng trong chiều, duy nhất. |
| `enterprise_product_code` | Mã nghiệp vụ chuẩn được các hệ thống ánh xạ tới. |
| `product_name` | Tên hiển thị theo từ điển sản phẩm đã phê duyệt. |
| `brand`, `category`, `subcategory` | Phân cấp thống nhất; không tự gộp danh mục chỉ vì tên giống. |
| `base_unit` | Đơn vị số lượng chuẩn, ví dụ **chiếc**; quy tắc hộp → chiếc được quản lý riêng theo SKU. |
| `effective_from`, `effective_to` nếu lưu lịch sử | Thời điểm một phiên bản thuộc tính có hiệu lực. |
| `record_status` | Hiện hành/ngừng bán/không rõ theo quy tắc nghiệp vụ. |

Nếu POS bán theo **hộp** và kho theo **chiếc**, số lượng phải được chuyển về cùng **đơn vị cơ sở** trước khi tổng hợp. Nếu giá trị tiền đến từ các nguồn khác tiền tệ, cần chuẩn hóa tỷ giá và ghi rõ phương pháp quy đổi; việc dùng chung `dim_product` không tự giải quyết được sai khác đơn vị đo.

### 4.3. Phân biệt chiều dùng chung toàn phần và một phần

Hai miền dữ liệu có thể thống nhất **mã sản phẩm và ngành hàng** nhưng không thống nhất mọi thuộc tính. Chẳng hạn, nhóm tiếp thị phân loại sản phẩm theo chiến dịch, còn nhóm tài chính phân loại theo nhóm hạch toán. Khi đó:

- **Thuộc tính dùng chung** (mã sản phẩm, tên chuẩn, ngành hàng đã phê duyệt) được dùng để phân tích xuyên quy trình.
- **Thuộc tính chuyên biệt** (phân khúc marketing, nhóm tài khoản) cần được đặt tên rõ và có owner riêng, thậm chí là chiều/bảng quan hệ riêng.
- Trường `category` của hai nguồn **không tự trở thành chiều dùng chung** nếu bộ giá trị và quy tắc gán khác nhau.

Một chiều chỉ là **conformed** ở các thuộc tính và phạm vi đã được thống nhất.

## 5. Chiều ngày dùng chung và các vai trò thời gian

**dim_date** thường có một dòng trên một ngày với các thuộc tính chuẩn như `date_key`, ngày thực, tuần, tháng, quý, năm và tháng/năm tài chính (nếu doanh nghiệp có lịch tài chính).

| `date_key` | Ngày | Tháng dương lịch | Năm | Kỳ tài chính minh họa |
|---|---|---|---|---|
| 20261101 | 01/11/2026 | 11 | 2026 | FY2026-P11 |
| 20261130 | 30/11/2026 | 11 | 2026 | FY2026-P11 |

Cùng một **dim_date** có thể được sử dụng theo nhiều **role-playing dimensions**:

- `fact_sales_line.sale_date_key → dim_date.date_key`
- `fact_return_line.return_date_key → dim_date.date_key`
- `fact_inventory_daily.snapshot_date_key → dim_date.date_key`

Để diễn giải chính xác, tên trường/quan hệ phải cho thấy đây là **ngày bán**, **ngày trả** hay **ngày tồn kho**. Trong công cụ BI, có thể sử dụng nhiều quan hệ hoặc nhiều bản tham chiếu logic của `dim_date` tùy khả năng mô hình; người dùng phải biết bộ lọc thời gian tác động đến vai trò nào.

**Không lấy số lượng trả trong tháng chia số lượng bán cùng tháng rồi mặc định gọi là tỷ lệ đơn/thành phẩm bị trả của lô bán tháng đó.** Hàng trả tháng 11 có thể thuộc đơn bán tháng 10. Muốn đo **tỷ lệ trả hàng theo lứa đơn (cohort)** cần nối giao dịch trả về đơn/dòng bán gốc, chọn khoảng quan sát đủ dài và định nghĩa cách xử lý đơn chưa hết thời hạn đổi trả.

### 5.1. So sánh cùng kỳ nhưng khác mốc nghiệp vụ

Một dashboard vận hành có thể hiển thị **bán trong tháng 11** và **hoàn trả xảy ra trong tháng 11** bên cạnh nhau, với ghi chú rõ mốc sự kiện. Đó là phép so sánh hai **luồng hoạt động cùng kỳ lịch**, không phải quan hệ “các hàng trả này đều phát sinh từ hàng đã bán trong kỳ”.

Khi cần phân tích theo *ngày bán gốc* của hàng trả, phải bổ sung một **vai trò ngày bán gốc** trong quy trình trả hoặc liên kết tới giao dịch bán, và quyết định xử lý những khoản trả không tìm thấy đơn gốc.

## 6. Mỗi fact có độ hạt và quy tắc tổng hợp riêng

| Fact | Độ hạt đã chọn | Số đo chính | Tính cộng dồn |
|---|---|---|---|
| `fact_sales_line` | Một dòng sản phẩm trong giao dịch bán | `sold_qty`, `gross_amount_vnd` | Có thể cộng theo sản phẩm, địa điểm, thời gian nếu không chồng lặp và cùng định nghĩa. |
| `fact_return_line` | Một dòng sản phẩm trong giao dịch trả | `return_qty`, `refund_amount_vnd` | Có thể cộng theo sự kiện trả, sau khi chống trùng sự kiện và chuẩn hóa đơn vị. |
| `fact_inventory_daily` | Một sản phẩm × một kho × một ngày snapshot | `on_hand_qty` | **Bán cộng dồn** (*semi-additive*): cộng được qua sản phẩm/kho tại **cùng thời điểm**, không cộng số dư qua các ngày. |

Nếu có 15 chiếc tồn ngày 29/11 và 18 chiếc tồn ngày 30/11, **tồn cuối kỳ = 18 chiếc**, không phải 33 chiếc. Muốn tính tồn bình quân tháng, cần định nghĩa các ngày chụp, độ đầy đủ snapshot và phép bình quân thích hợp.

Đơn vị đo cũng phải tương thích: không được cộng 2 **thùng** từ hệ thống kho với 10 **chiếc** từ hệ thống bán mà không có tỷ lệ quy đổi theo sản phẩm.

### 6.1. Không nối fact trực tiếp để tính KPI tổng

Giả sử sản phẩm P01 có **2 dòng bán**, **3 dòng trả**. JOIN `fact_sales_line` với `fact_return_line` chỉ trên `product_key` sẽ có **2 × 3 = 6 dòng**. Mỗi dòng bán bị lặp ba lần và mỗi dòng trả bị lặp hai lần.

Quy trình đúng cho báo cáo tổng theo sản phẩm/tháng:

1. **Tổng hợp doanh số** từ fact bán theo sản phẩm và kỳ của ngày bán.
2. **Tổng hợp hoàn trả** từ fact trả theo sản phẩm và kỳ của ngày trả.
3. **Lấy một snapshot tồn** cho ngày chốt, tổng hợp qua kho theo sản phẩm.
4. **Ghép các bảng đã tổng hợp** theo khóa sản phẩm chuẩn (và kỳ phân tích nếu có nhiều kỳ).
5. **Tính các chỉ số kết hợp** từ giá trị tổng đã kiểm tra.

Đây còn được gọi là **drill-across** trong mô hình chiều: đối chiếu các fact tại **tập chiều chung và mức hạt phân tích chung**, thay vì tạo một bảng fact khổng lồ bằng JOIN giao dịch chéo.

## 7. Ví dụ xuyên suốt: bán, trả và tồn kho tháng 11/2026

Giả định doanh nghiệp A dùng **VND** và số lượng theo **chiếc**, đã chuẩn hóa mã sản phẩm. Bảng **dim_product** trong ví dụ này có **một dòng trên một sản phẩm** (chưa xét lịch sử SCD Type 2).

| `product_key` | Mã sản phẩm chuẩn | Tên sản phẩm | Ngành hàng |
|---:|---|---|---|
| 101 | P01 | Bình giữ nhiệt | Gia dụng |
| 102 | P02 | Tai nghe | Điện tử |

Hai fact về hoạt động trong tháng 11/2026 và snapshot kho **cuối ngày 30/11/2026** sau khi đã tổng hợp về sản phẩm:

| Sản phẩm | Bán trong tháng (chiếc) | Tiền bán (VND) | Trả trong tháng (chiếc) | Tiền hoàn (VND) | Tồn cuối 30/11 (chiếc) |
|---|---:|---:|---:|---:|---:|
| P01 | 12 | 2.400.000 | 2 | 400.000 | 25 |
| P02 | 8 | 1.200.000 | 1 | 150.000 | 15 |
| **Tổng** | **20** | **3.600.000** | **3** | **550.000** | **40** |

Các giá trị là **dữ liệu giả định để luyện mô hình**, không phải số liệu doanh nghiệp thực.

### 7.1. Những kết quả có thể suy ra

- **Số lượng bán trong kỳ:** `12 + 8 = 20 chiếc`.
- **Tiền bán trong kỳ:** `2.400.000 + 1.200.000 = 3.600.000 VND`.
- **Giá bán bình quân trên một chiếc đã bán:** `3.600.000 / 20 = 180.000 VND/chiếc`.
- **Tiền hoàn trả phát sinh trong kỳ:** `400.000 + 150.000 = 550.000 VND`.
- **Chênh lệch luồng tiền bán trừ khoản hoàn trong cùng kỳ** (chỉ là chỉ số quản trị minh họa): `3.600.000 - 550.000 = 3.050.000 VND`.
- **Tồn cuối kỳ:** `25 + 15 = 40 chiếc`, với điều kiện snapshot đầy đủ và không đếm cùng tồn ở nhiều kho/bản chụp.

**Không tự gọi 3.050.000 VND là “doanh thu thuần kế toán”**: hai luồng có thể khác kỳ của giao dịch gốc và quy tắc ghi nhận kế toán có thể khác. Tương tự, `3 / 20 = 15%` chỉ là tỷ số **số chiếc trả phát sinh trong tháng / số chiếc bán trong tháng**; nó **không xác định tỷ lệ trả hàng theo lứa bán tháng 11**. Cần nêu rõ tên và hạn chế khi hiển thị.

### 7.2. Sơ đồ logic của mô hình

~~~mermaid
flowchart LR
    DP[dim_product: product_key chuẩn] --> FS[fact_sales_line]
    DP --> FR[fact_return_line]
    DP --> FI[fact_inventory_daily]
    DD[dim_date: lịch dùng chung] --> FS
    DD --> FR
    DD --> FI
    FS --> AS[Tổng bán theo sản phẩm và kỳ]
    FR --> AR[Tổng trả theo sản phẩm và kỳ]
    FI --> AI[Tồn theo sản phẩm tại ngày chốt]
    AS --> R[Báo cáo tổng hợp theo chiều chung]
    AR --> R
    AI --> R
~~~

Các đường nối trong sơ đồ thể hiện **cùng sử dụng dimension**, không có nghĩa ba fact được nối trực tiếp với nhau ở cấp từng dòng.

## 8. Ví dụ SQL kết hợp các fact mà không nhân dòng

Giả sử các bảng đã được nạp hợp lệ:

- `dim_product(product_key, product_code, product_name)` có **một dòng cho mỗi product_key**.
- `fact_sales_line(product_key, sale_date, sold_qty, gross_amount_vnd)` có một dòng cho mỗi dòng hàng bán.
- `fact_return_line(product_key, return_date, return_qty, refund_amount_vnd)` có một dòng cho mỗi dòng hàng trả.
- `fact_inventory_daily(product_key, warehouse_key, snapshot_date, on_hand_qty)` có một dòng cho mỗi sản phẩm, kho, ngày chụp; ngày 30/11 đã đủ tất cả kho cần báo cáo.
- Mã sản phẩm trong ba fact đã được ánh xạ về **cùng product_key**, số lượng đã chuẩn hóa sang **chiếc** và số tiền về **VND**. Ví dụ dùng cú pháp SQL tương thích với PostgreSQL và nhiều hệ quản trị SQL phổ biến.

~~~sql
WITH sales AS (
    SELECT product_key,
           SUM(sold_qty) AS sold_qty,
           SUM(gross_amount_vnd) AS gross_sales_vnd
    FROM fact_sales_line
    WHERE sale_date >= DATE '2026-11-01'
      AND sale_date < DATE '2026-12-01'
    GROUP BY product_key
),
returns AS (
    SELECT product_key,
           SUM(return_qty) AS returned_qty,
           SUM(refund_amount_vnd) AS refunds_vnd
    FROM fact_return_line
    WHERE return_date >= DATE '2026-11-01'
      AND return_date < DATE '2026-12-01'
    GROUP BY product_key
),
stock AS (
    SELECT product_key,
           SUM(on_hand_qty) AS ending_stock_qty
    FROM fact_inventory_daily
    WHERE snapshot_date = DATE '2026-11-30'
    GROUP BY product_key
)
SELECT
    p.product_code,
    p.product_name,
    COALESCE(s.sold_qty, 0) AS sold_qty,
    COALESCE(s.gross_sales_vnd, 0) AS gross_sales_vnd,
    COALESCE(r.returned_qty, 0) AS returned_qty,
    COALESCE(r.refunds_vnd, 0) AS refunds_vnd,
    i.ending_stock_qty
FROM dim_product AS p
LEFT JOIN sales AS s ON s.product_key = p.product_key
LEFT JOIN returns AS r ON r.product_key = p.product_key
LEFT JOIN stock AS i ON i.product_key = p.product_key
WHERE s.product_key IS NOT NULL
   OR r.product_key IS NOT NULL
   OR i.product_key IS NOT NULL
ORDER BY p.product_code;
~~~

**Vì sao cách này an toàn hơn JOIN trực tiếp các fact?**

1. Mỗi CTE trả về **tối đa một dòng trên một product_key**.
2. Chiều sản phẩm có **khóa duy nhất**, nên mỗi tổng chỉ khớp một dòng sản phẩm.
3. Doanh số và hoàn trả dùng **mốc sự kiện riêng**; tồn kho chỉ lấy **ngày chốt**, không cộng snapshot qua thời gian.
4. **LEFT JOIN từ chiều sản phẩm** giúp vẫn thấy sản phẩm chỉ có trả hoặc chỉ có tồn, nếu bảng chiều chứa mã chuẩn hợp lệ.

**Điều kiện để diễn giải số 0 đúng:** `COALESCE(..., 0)` trong cột bán/trả chỉ hợp lý khi nguồn dữ liệu **đã được kiểm tra đủ kỳ và đủ phạm vi**. Nếu pipeline bán hàng chưa chạy hoặc mất dữ liệu, hiển thị 0 sẽ gây hiểu lầm; nên giữ NULL/trạng thái thiếu dữ liệu và cảnh báo. Với tồn kho, ví dụ cố ý để `i.ending_stock_qty` là NULL khi **không có snapshot**, vì thiếu số dư **không đồng nghĩa tồn bằng 0**.

Nếu báo cáo cần nhiều tháng, hãy tổng hợp **sales** theo `product_key, sale_month`, **returns** theo `product_key, return_month`, rồi ghép theo `product_key, calendar_month`. Với tồn kho, chọn **ngày cuối của từng kỳ** đã được xác nhận có snapshot đầy đủ; không nối mọi ngày tồn kho vào tất cả ngày giao dịch trong tháng.

### 8.1. Trường hợp dữ liệu không khớp chiều

Truy vấn trên bắt đầu từ **dim_product**. Nếu một fact có `product_key` không tồn tại trong chiều, dòng đó có nguy cơ **không xuất hiện** trong kết quả, gây thiếu doanh thu hoặc số lượng. Trước khi dùng:

~~~sql
SELECT f.product_key, COUNT(*) AS sales_lines
FROM fact_sales_line AS f
LEFT JOIN dim_product AS p
  ON p.product_key = f.product_key
WHERE p.product_key IS NULL
GROUP BY f.product_key;
~~~

Truy vấn phải **không có dòng kết quả** đối với tập sản phẩm cần được ánh xạ. Cần áp dụng kiểm tra tương tự cho các fact khác. Nếu có ngoại lệ, có thể đưa vào nhóm **Chưa ánh xạ** theo chính sách để bảo toàn tổng, đồng thời lưu danh sách lỗi và chặn các KPI chi tiết không đủ chất lượng.

## 9. Quản lý thay đổi chiều dùng chung theo thời gian

Sản phẩm có thể đổi ngành hàng, thương hiệu, tên hoặc quy cách. Khi chiều được dùng bởi nhiều fact, một thay đổi nhỏ có thể làm báo cáo bán hàng, hoàn trả và tồn kho cùng thay đổi cách phân nhóm.

### 9.1. SCD Type 1 và Type 2

| Cách quản lý | Ý nghĩa | Ảnh hưởng khi phân tích nhiều quy trình |
|---|---|---|
| **SCD Type 1** | Ghi đè thuộc tính bằng giá trị hiện hành, không giữ lịch sử trong chính chiều. | Các sự kiện lịch sử có thể được **phân nhóm lại theo danh mục mới**; thích hợp khi đây là yêu cầu báo cáo. |
| **SCD Type 2** | Tạo dòng phiên bản mới có khoảng hiệu lực, giữ dòng cũ. | Có thể xem sản phẩm **theo phân loại có hiệu lực tại thời điểm từng sự kiện**, nếu fact được gắn đúng phiên bản. |

Ví dụ P01 thuộc ngành **Gia dụng** đến hết 14/11 và chuyển sang **Quà tặng** từ 15/11. Với SCD Type 2:

| `product_sk` | `durable_product_code` | `category` | `valid_from` | `valid_to` (không gồm) |
|---:|---|---|---|---|
| 701 | P01 | Gia dụng | 01/01/2026 | 15/11/2026 |
| 808 | P01 | Quà tặng | 15/11/2026 | NULL |

Các fact phải tham chiếu đến **đúng product_sk tại thời điểm nghiệp vụ** hoặc truy vấn phải tìm phiên bản theo khoảng hiệu lực **không chồng lấn**. Nếu JOIN `fact_sales_line` với mọi phiên bản của P01 chỉ theo `durable_product_code`, mỗi dòng bán có thể bị nhân đôi.

Nếu muốn nhóm doanh số và hàng trả theo **ngành hàng hiện hành**, cần quyết định riêng: liên kết các phiên bản lịch sử qua **mã sản phẩm bền vững (durable key)** đến phân loại hiện hành đã được quản trị. Không được lẫn kết quả “theo ngành lúc giao dịch” với “theo ngành hiện tại” trong một dashboard mà không ghi rõ.

### 9.2. Quy tắc thời điểm và cập nhật hồi tố

Một trường hợp khó: hàng được bán khi P01 thuộc Gia dụng, sau đó được trả khi P01 đã chuyển sang Quà tặng. Nếu fact bán và fact trả đều gắn phiên bản chiều **theo ngày phát sinh sự kiện riêng**, hai số đo có thể được phân loại vào **hai ngành hàng khác nhau**.

Điều đó **có thể đúng** đối với báo cáo theo phân loại lúc phát sinh, nhưng **không đúng** nếu câu hỏi cần đối chiếu hàng trả với lô bán gốc theo nhóm ngành của ngày bán. Khi đó, phải liên kết dòng trả về dòng bán ban đầu hoặc thống nhất phân loại tham chiếu khác. Người sở hữu KPI cần phê duyệt cách diễn giải và chính sách điều chỉnh lại số quá khứ (*restatement*).

### 9.3. Không gán mã thay thế tùy tiện

Khi một nguồn gửi sản phẩm chưa có trong chiều:

- Lưu **mã nguồn, bản ghi gốc, thời gian và hệ thống phát sinh**.
- Gắn cờ **unmapped** và yêu cầu owner danh mục xác nhận ánh xạ.
- Có thể giữ số liệu ở nhóm **Chưa xác định** để không mất tổng, nhưng phải theo dõi số lượng và giá trị bị ảnh hưởng.
- Khi mapping được duyệt, nạp lại hoặc cập nhật liên kết theo quy tắc idempotent, rồi đối soát tổng trước và sau.

**Không dùng tên sản phẩm gần giống để suy ra cùng một SKU** khi chưa xác minh quy cách, biến thể và đơn vị bán.

## 10. Kết hợp chỉ số ở mức phân tích chung

### 10.1. Chỉ số cộng được và không cộng được

| Chỉ số | Kết hợp hợp lệ | Lỗi phổ biến |
|---|---|---|
| Tiền bán | Cộng các dòng bán đủ điều kiện, cùng tiền tệ và kỳ ghi nhận. | Cộng lại sau JOIN với hàng trả nhiều dòng. |
| Tiền hoàn | Cộng các sự kiện hoàn tiền đã chống trùng, cùng quy tắc thời điểm. | Gọi là khoản hoàn của hàng bán cùng tháng khi chưa liên kết lô bán. |
| Tồn kho cuối kỳ | Lấy số dư tại **cùng mốc chốt**, rồi cộng qua kho/sản phẩm cùng đơn vị. | SUM mọi ngày tồn kho trong tháng. |
| Giá bán bình quân | **Tổng tiền bán / Tổng số lượng bán** tại mức lọc hiện tại. | Lấy trung bình đơn giản bình quân từng sản phẩm. |
| Tỷ lệ trả theo lô bán | Tử số là lượng trả có nguồn gốc từ **tập bán được chọn**, mẫu số là lượng bán đủ điều kiện của tập đó. | Chia tổng trả tháng này cho tổng bán tháng này mà gọi là cohort rate. |
| Khách mua phân biệt | Đếm **khách phân biệt** trên tập giao dịch và phạm vi đã thống nhất. | Cộng distinct customers của nhiều fact/kênh khi một khách xuất hiện nhiều nơi. |

**Mẫu số, tử số và tập đối tượng phải cùng định nghĩa.** Kể cả với các fact đã dùng chung sản phẩm/ngày, không phải tỷ số nào cũng có thể tính bằng cách lấy hai tổng bất kỳ chia nhau.

### 10.2. Phân tích nhiều-nhiều cần mô hình riêng

Một giao dịch có thể gắn với **nhiều chiến dịch**; một sản phẩm có thể nằm trong **nhiều nhóm phân loại**. Nếu JOIN trực tiếp, tổng doanh thu có nguy cơ lặp.

Khi nghiệp vụ thực sự có quan hệ nhiều–nhiều, có thể dùng **bridge table** thể hiện các quan hệ và **trọng số phân bổ** nếu KPI cần phân bổ tiền. Ví dụ, doanh thu 1.000.000 VND của một đơn được gán 60% cho chiến dịch A và 40% cho B, tổng phân bổ phải bằng 100%. Việc phân bổ cần có **quy tắc đã được phê duyệt**, không tự đặt trọng số chỉ để tổng trông khớp.

Nếu mục tiêu chỉ là xem danh sách chiến dịch đã chạm tới đơn hàng, có thể không cần phân bổ tiền; nhưng phải tránh trình bày “tổng doanh thu theo chiến dịch” như những phần cộng được khi một đơn có nhiều chiến dịch.

## 11. Quản trị chiều dùng chung và kiểm tra chất lượng

Vì được dùng ở nhiều quy trình, chiều chung cần có **chủ sở hữu và cơ chế thay đổi rõ ràng**.

| Vai trò | Trách nhiệm minh họa |
|---|---|
| **Data owner sản phẩm** | Xác nhận sản phẩm nào là một SKU, ngành hàng chuẩn, đơn vị cơ sở và quy tắc đổi mã/hợp nhất mã. |
| **Data steward / MDM** | Quản lý ánh xạ mã nguồn, từ điển thuộc tính, phiên bản, ngoại lệ và kiểm tra chất lượng. |
| **Data engineering** | Duy trì pipeline nạp dimension/fact, khóa, thời gian hiệu lực, kiểm tra tham chiếu, nạp lại và lineage. |
| **KPI owner** | Chốt cách tính, cách xử lý lịch sử, phân nhóm và sử dụng nguồn dữ liệu phù hợp với báo cáo. |
| **Nhóm BI / semantic model** | Thiết kế quan hệ, filter propagation, measure và kiểm tra trước khi xuất bản dashboard. |

Các kiểm tra nên tự động hóa:

1. **Uniqueness:** `product_key` duy nhất ở chiều đang JOIN; ánh xạ mã nguồn không có hai sản phẩm đích đồng thời hợp lệ.
2. **Referential integrity:** tất cả fact quan trọng tra được sản phẩm, ngày và các chiều bắt buộc, hoặc có ngoại lệ được quản lý.
3. **SCD validity:** không có khoảng hiệu lực chồng lấn cho cùng mã bền vững; tại một thời điểm mỗi mã xác định được đúng một phiên bản.
4. **Grain/cardinality:** một dòng fact ghép tối đa một dòng ở chiều nhiều–một; số dòng/tổng tiền không tăng bất ngờ sau JOIN.
5. **Coverage:** dữ liệu bán/trả đủ kỳ; snapshot tồn đủ kho và sản phẩm cho ngày chốt.
6. **Units and currency:** tiền tệ, số lượng, dấu giá trị và quy ước hoàn tiền đồng nhất giữa các fact.
7. **Business reconciliation:** tổng từ từng fact trước khi kết hợp bằng tổng trên báo cáo ở cùng bộ lọc; trường hợp chênh được ghi nguyên nhân.
8. **Change impact:** đổi tên, mã, phân cấp hay phạm vi của một chiều phải được đánh giá tác động đến mọi fact/dashboard dùng nó.

### 11.1. Kết nối với công cụ BI

- **Excel / Power Query:** tạo bảng danh mục sản phẩm chuẩn, ánh xạ mã nguồn trước khi Merge; dùng bảng tổng hợp theo sản phẩm/kỳ rồi mới ghép. Kiểm tra số dòng trước và sau Expand khi dùng Merge.
- **Power BI:** xây mô hình sao với `DimProduct`, `DimDate` lọc các bảng fact; chú ý quan hệ một–nhiều, hướng lọc và các vai trò ngày. Dùng measure `SUM` cho các fact cộng được; dùng measure chọn snapshot cuối kỳ cho tồn kho.
- **Tableau:** dùng các mối quan hệ phù hợp độ hạt và kiểm tra aggregation qua nhiều logical tables. Nếu dùng physical joins, đặc biệt chú ý nhân dòng ở fact khác độ hạt.
- **Looker:** định nghĩa dimensions/measures và quan hệ join ở LookML phù hợp khóa và cardinality; cân nhắc các Explore/aggregate riêng theo quy trình rồi dùng kết quả đã tổng hợp cho báo cáo xuyên quy trình.

Ở mọi công cụ, nên tạo **một nguồn định nghĩa có thẩm quyền** cho sản phẩm/ngày/KPI, đồng thời giữ đủ metadata để biết mỗi báo cáo đang dùng chiều phiên bản nào.

## 12. Bài thực hành: xây dashboard ba quy trình

Giả sử doanh nghiệp B dùng chung hai sản phẩm và đơn vị **chiếc**, tiền tệ **VND**. Hai hệ thống bán hàng có mã sản phẩm nguồn khác nhau; bảng chuẩn đã được xác nhận:

| Mã website | Mã POS | Mã doanh nghiệp | Ngành hàng chuẩn |
|---|---|---|---|
| W-F01 | S-001 | P01 | Gia dụng |
| W-H02 | S-002 | P02 | Điện tử |

Dữ liệu giả định tháng **11/2026** (đã tổng hợp từng fact theo sản phẩm, thời gian và chuẩn hóa số tiền):

| Mã doanh nghiệp | Số lượng bán trong tháng | Tiền bán (VND) | Số lượng trả trong tháng | Tiền hoàn (VND) | Tồn 30/11 (chiếc) |
|---|---:|---:|---:|---:|---:|
| P01 | 12 | 2.400.000 | 2 | 400.000 | 25 |
| P02 | 8 | 1.200.000 | 1 | 150.000 | 15 |

**Yêu cầu:**

1. Viết ba **grain** phù hợp cho fact bán, fact trả và fact tồn kho; chỉ ra các chiều có thể dùng chung.
2. Tính **tiền bán, tiền hoàn, số lượng bán, số lượng trả, tồn cuối kỳ** và **giá bán bình quân** của toàn doanh nghiệp.
3. Giải thích vì sao không JOIN trực tiếp dòng bán với dòng trả chỉ theo **mã sản phẩm**, và vì sao không cộng số dư kho ngày 29/11 với ngày 30/11.
4. Ban quản lý muốn gọi `số lượng trả trong tháng / số lượng bán trong tháng` là “tỷ lệ hàng bán tháng 11 bị trả”. Hãy chỉ ra vấn đề và nêu dữ liệu cần thêm nếu muốn đo chính xác tỷ lệ theo **lứa bán tháng 11**.
5. Nếu sản phẩm P01 đổi ngành hàng vào giữa tháng 11, mô tả cách lưu chiều để so sánh **phân loại theo thời điểm giao dịch** với **phân loại hiện tại**.

### Đáp án tự đối chiếu

1. Grain đề xuất: **một dòng hàng bán/đơn**, **một dòng hàng trả/chứng từ hoàn trả**, **một sản phẩm × một kho × một ngày snapshot**. Chiều chung khả thi: **sản phẩm chuẩn** và **ngày chuẩn**; vai trò ngày theo từng quy trình khác nhau. Không ép chiều khách hàng vào tồn kho.
2. **Tiền bán = 3.600.000 VND; tiền hoàn = 550.000 VND; bán = 20 chiếc; trả = 3 chiếc; tồn cuối kỳ = 40 chiếc; giá bán bình quân = 3.600.000 / 20 = 180.000 VND/chiếc.**
3. JOIN giữa hai fact theo sản phẩm tạo quan hệ **nhiều–nhiều**, làm tăng số dòng. Cần tổng hợp riêng trước khi ghép. Tồn kho là **số dư tại một thời điểm**; hai ngày là hai trạng thái liên tiếp, không phải hai lượng hàng độc lập để cộng.
4. Tỷ số hoạt động cùng kỳ là `3/20 = 15%`, nhưng **hàng trả trong tháng có thể xuất phát từ hàng bán trước tháng 11**. Để tính cohort return rate, cần liên kết dòng trả với **dòng bán gốc**, xác định điều kiện trả hợp lệ, thời hạn quan sát và tập bán đủ điều kiện.
5. Dùng **SCD Type 2** với khóa phiên bản và thời gian hiệu lực khi muốn xem theo phân loại lúc phát sinh; dùng **mã sản phẩm bền vững** nối sang phân loại hiện hành khi muốn xem lại toàn bộ lịch sử theo nhóm mới. Hai góc nhìn phải đặt tên phân biệt.

**Mở rộng:** giả sử có ngày 30/11 một kho chưa gửi snapshot của P02. Khi đó không được xem tổng **15 chiếc của P02** là tồn toàn doanh nghiệp nếu chưa biết dữ liệu các kho đã đầy đủ. Hãy đề xuất một cờ **snapshot_completeness** và quy tắc cảnh báo trước khi xuất bản số dư cuối kỳ.

## 13. Checklist triển khai chiều dùng chung

- [ ] Xác định câu hỏi BI và **grain từng fact** trước khi vẽ quan hệ.
- [ ] Lập **bus matrix** để nhận diện chiều thực sự dùng chung; không ép chiều không có ý nghĩa vào mọi quy trình.
- [ ] Chuẩn hóa khóa doanh nghiệp, ánh xạ mã nguồn, đơn vị đo và từ điển thuộc tính.
- [ ] Xác định **vai trò ngày** cho từng quy trình và diễn giải đúng ngày bán/ngày trả/ngày chụp.
- [ ] Bảo đảm khóa chiều duy nhất trong phạm vi JOIN và fact có tham chiếu hợp lệ.
- [ ] Quản lý **SCD**, khoảng hiệu lực, phân loại hiện hành/lịch sử và thay đổi hồi tố theo chính sách.
- [ ] **Tổng hợp từng fact trước khi ghép** ở mức phân tích chung; tránh JOIN giao dịch nhiều–nhiều.
- [ ] Áp dụng đúng tính chất **additive, semi-additive, non-additive** của mỗi measure.
- [ ] Định nghĩa KPI kết hợp với tử số, mẫu số, tập đối tượng và mốc thời gian tương thích.
- [ ] Đối soát số dòng, tổng số tiền, snapshot và trạng thái dữ liệu thiếu trước khi xuất bản.
- [ ] Phân công **data owner, steward, kỹ thuật và KPI owner** cho chiều chung và thay đổi định nghĩa.

Một mô hình BI có thể kết hợp nhiều quy trình đáng tin cậy khi các bảng **cùng nói về một sản phẩm, một kỳ và một phạm vi theo quy ước đã thống nhất**, nhưng vẫn giữ đúng **sự kiện và độ hạt riêng** của từng quy trình. Quản lý chiều dùng chung giúp các bảng điều khiển theo bán hàng, hoàn trả, kho và các lĩnh vực khác mở rộng cùng nhau mà không làm sai số liệu gốc.
