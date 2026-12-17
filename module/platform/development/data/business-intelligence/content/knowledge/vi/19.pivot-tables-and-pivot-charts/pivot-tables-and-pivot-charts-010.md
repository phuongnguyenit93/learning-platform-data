# Truy ngược ô tổng về giao dịch gốc để giải thích chênh lệch

## 1. Từ một ô tổng “lệch” đến chứng cứ giao dịch

Một quản lý mở PivotTable trong Excel và thấy doanh thu tháng **vượt kế hoạch 60.000 VND**. Nhưng bộ phận kiểm soát lại báo **thiếu 90.000 VND**. Hai số này dẫn đến hai quyết định hoàn toàn khác: tiếp tục kế hoạch hiện tại hay phải điều tra nguyên nhân không đạt mục tiêu.

Thay vì sửa tay ô tổng, người làm **Business Intelligence (BI)** cần lần ngược từ **chỉ số → phạm vi tổng hợp → các dòng đóng góp → mã giao dịch nguồn → quy tắc tính và đối soát**. Excel PivotTable cung cấp một thao tác rất hữu ích: **Show Details** (thường gọi là *drill-through* từ ô giá trị), cho phép tạo một worksheet chứa các bản ghi chi tiết đóng góp vào ô tổng đang chọn, khi loại nguồn và thiết lập PivotTable hỗ trợ.

Tuy nhiên, thao tác này **không tự bảo đảm ô tổng đúng**. Show Details chỉ có thể cho thấy những bản ghi **được bao gồm trong phạm vi hiện tại của PivotTable và nguồn mà PivotTable đang dùng**. Một khoản hoàn tiền bị loại bởi bộ lọc, một file chưa nạp, hay một đơn đã bị nhân bản trước khi vào Pivot có thể không hiện đúng cách trong bản trích xuất.

Bài này thuộc chương **PivotTable và PivotChart** của mô-đun **BUSINESS_INTELLIGENCE**: chuẩn hóa chỉ số, mô hình hóa dữ liệu, xây bảng tính và bảng điều khiển phục vụ quyết định kinh doanh, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt **Show Details**, **Expand/Collapse**, **Drill Down** và lọc bằng PivotChart.
2. Truy từ một ô tổng hoặc tổng phụ tới tập giao dịch đóng góp, có ghi lại **kỳ, kênh, bộ lọc và phiên dữ liệu**.
3. Xác minh vì sao kết quả bị lệch do **lọc nhầm trạng thái, bản ghi trùng, khác grain, ngày ghi nhận, nguồn thiếu hoặc cache chưa cập nhật**.
4. So sánh tập dòng Show Details với **nguồn kiểm toán độc lập**, thay vì chỉ tin vào các dòng đã được Pivot chọn.
5. Đối soát **thực tế – kế hoạch** mà không nhân bản Plan khi nối với bảng giao dịch.
6. Lưu bằng chứng và quy trình xử lý sự cố, kể cả trong PivotTable dùng Data Model hoặc nguồn ngoài.
7. Thiết kế bài kiểm thử và thực hành độc lập đủ để giải thích một chênh lệch xuống tới mã giao dịch.

## 2. Phân biệt các thao tác dễ bị gọi chung là “drill”

| Thao tác | Người dùng làm gì? | Kết quả | Có đưa ra dòng giao dịch gốc không? |
|---|---|---|---|
| **Expand/Collapse** | Bấm dấu `+/-` ở nhãn vùng/cửa hàng hoặc dùng lệnh mở cấp | Hiện cấp thấp hơn trong **phân cấp Pivot** | **Không nhất thiết**; chỉ mở một nhóm tổng thành các nhóm con |
| **Show Details từ ô giá trị** | Nháy đúp **ô số** hoặc chuột phải ô số → **Show Details**, nếu được hỗ trợ | Một worksheet mới chứa những bản ghi nằm trong ngữ cảnh ô tổng | **Có thể** trả bản ghi chi tiết trong Pivot cache/nguồn hỗ trợ |
| **Filter/Slicer/Timeline** | Chọn kỳ, vùng, trạng thái, kênh | Thay tập bản ghi đóng góp vào tất cả ô liên quan | Không tự xuất giao dịch |
| **PivotChart drill/field button** | Mở cấp, chọn trường hoặc lọc trên PivotChart | Thay mức nhìn của biểu đồ và Pivot liên kết | Không thay thế thao tác Show Details |
| **Đối soát nguồn** | Tra mã sự kiện/batch từ file hoặc hệ thống nghiệp vụ | Bằng chứng dữ liệu có/thiếu, đã nhân/loại ở đâu | **Có**, nếu được cấp quyền và có đường truy vết |

**Cách thao tác an toàn:** với một PivotTable thông thường tạo từ Excel Table/range, chọn **ô giá trị số** (ví dụ tổng doanh thu kênh WEB), rồi nháy đúp hoặc nhấp chuột phải → **Show Details**. Excel thường tạo **sheet mới** chứa dữ liệu chi tiết dùng để tính ô đó. Tên lệnh có thể khác theo ngôn ngữ giao diện; trên một số phiên bản/nguồn dữ liệu, tính năng có thể bị tắt hoặc bị giới hạn.

Nếu nháy đúp **nhãn dòng** `Vùng Bắc`, Excel có thể **mở/thu cấp phân cấp** thay vì xuất dữ liệu chi tiết. Vì vậy cần phân biệt chính xác **ô nhãn** và **ô giá trị** được chọn.

Trong các nguồn **OLAP, Power Pivot/Data Model, kết nối ngoài hoặc measure phức tạp**, khả năng Show Details, các cột được trả, giới hạn dòng, lệnh drill-through và phân quyền **phụ thuộc cấu hình và nguồn**. Không mặc định mọi PivotTable đều có thể xuất đầy đủ các giao dịch.

## 3. Hợp đồng dữ liệu trước khi tin vào một ô tổng

Một phép truy ngược chỉ có nghĩa khi biết **ô tổng đại diện cho KPI nào** và **một dòng dữ liệu đại diện cho gì**.

| Thuộc tính | Quy tắc dùng trong ví dụ chính | Phải kiểm chứng ở dự án thật |
|---|---|---|
| **KPI** | Tác động doanh thu sau giảm giá và hoàn: `Gross − Discount − Approved Refund` | Công ty dùng doanh thu gộp, thuần, tiền thu hay ghi nhận kế toán? |
| **Grain nguồn** | Một **dòng bán đã xác nhận** hoặc một **sự kiện hoàn được duyệt** | Có nhiều dòng hàng/đơn, nhiều lần hoàn, retry hay bản điều chỉnh không? |
| **Khóa sự kiện** | `event_id` duy nhất; `order_id` có thể lặp qua nhiều dòng/sự kiện | Khóa cần namespace hệ thống và phiên bản không? |
| **Kỳ** | Tháng 11/2026 theo ngày nghiệp vụ tại Việt Nam | Theo ngày hoàn tất, ngày duyệt hoàn hay ngày nạp? |
| **Trạng thái** | Chỉ bán hợp lệ và hoàn đã duyệt; dữ liệu ví dụ đã xác nhận | Có đơn hủy, hoàn chờ duyệt, refund bị đảo không? |
| **Tiền tệ** | VND chưa VAT; Number chính xác cho mục đích bài học | Cần chuyển đổi ngoại tệ hoặc phân tách VAT/phí không? |
| **Độ đầy đủ** | Đã nhận đủ các file của kỳ và đối soát được với kiểm soát nguồn | Có thiếu cửa hàng/kênh/batch không? |
| **Kế hoạch** | Một hàng `tháng × kênh × phiên kế hoạch` | Có bị lặp kế hoạch xuống từng đơn/dòng hàng không? |

Trong bài, **`net_effect_vnd`** là tác động có dấu của từng sự kiện:

```text
Với dòng SALE:
    net_effect_vnd = gross_vnd - discount_vnd

Với sự kiện REFUND đã duyệt:
    net_effect_vnd = -refund_vnd

Doanh thu tháng trong hợp đồng bài học:
    SUM(net_effect_vnd) trên toàn bộ SALE và REFUND hợp lệ
    thuộc kỳ và phạm vi đã được chốt.
```

Khoản hoàn của một đơn được tính vào **tháng phê duyệt hoàn** trong ví dụ. Nếu chính sách doanh nghiệp yêu cầu phân bổ hoàn về tháng bán gốc, phải xây lại KPI và query đối chứng theo cùng định nghĩa; không tự đổi thời điểm khi chỉ muốn hai con số khớp.

**Số đơn** không được suy từ số dòng ledger: một đơn có nhiều dòng sản phẩm; refund có thể là một sự kiện mới nhưng **không phải đơn bán mới**. Muốn kiểm tra số đơn, cần nguồn header đơn duy nhất hoặc distinct đúng khóa và trạng thái.

## 4. Bộ dữ liệu minh họa: bảy sự kiện của hai kênh

Tình huống giả định về bán lẻ: có hai kênh `POS` và `WEB`, hai cửa hàng `HN-01` và `HN-02`. Dữ liệu tháng **11/2026** đã chốt, không có phí vận chuyển/VAT trong phép tính và dùng một tiền tệ VND.

Worksheet `Ledger` chứa **Excel Table** tên `tblLedger`, mỗi hàng là một sự kiện đã đối chiếu nguồn. Mã sự kiện có duy nhất một bản; số 0 đầu trong mã đơn, nếu có, phải được giữ là Text.

| event_id | Ngày nghiệp vụ | Kênh | Cửa hàng | order_id | event_type | Gross (VND) | Discount (VND) | Refund (VND) | net_effect (VND) |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|
| `S-001` | 10/11/2026 | POS | HN-01 | O-001 | SALE | 600.000 | 60.000 | 0 | **540.000** |
| `S-002` | 10/11/2026 | POS | HN-01 | O-001 | SALE | 400.000 | 40.000 | 0 | **360.000** |
| `S-003` | 11/11/2026 | POS | HN-02 | O-002 | SALE | 700.000 | 0 | 0 | **700.000** |
| `S-004` | 15/11/2026 | WEB | HN-01 | O-003 | SALE | 900.000 | 90.000 | 0 | **810.000** |
| `S-005` | 25/11/2026 | WEB | HN-02 | O-004 | SALE | 500.000 | 50.000 | 0 | **450.000** |
| `R-006` | 28/11/2026 | WEB | HN-01 | O-003 | REFUND | 0 | 0 | 150.000 | **−150.000** |
| `S-007` | 30/11/2026 | WEB | HN-02 | O-005 | SALE | 300.000 | 0 | 0 | **300.000** |
| **Tổng raw hợp lệ** | | | | | | **3.400.000** | **240.000** | **150.000** | **3.010.000** |

**Vì sao `O-001` xuất hiện hai lần?** Đây là **một đơn có hai dòng hàng khác nhau** (`S-001` và `S-002`), không phải hai đơn hay bản trùng. `R-006` là một khoản hoàn của `O-003`, không phải một đơn mới. Tổng đơn bán hoàn tất theo `order_id` trong bộ mẫu là **5**: POS có `O-001`, `O-002`; WEB có `O-003`, `O-004`, `O-005`.

### 4.1. Hai cách cộng phải khớp

```text
Gross bán hợp lệ = 600.000 + 400.000 + 700.000
                 + 900.000 + 500.000 + 300.000
                 = 3.400.000 VND

Giảm giá = 60.000 + 40.000 + 90.000 + 50.000
         = 240.000 VND

Hoàn được duyệt = 150.000 VND

Tổng tác động thuần = 3.400.000 - 240.000 - 150.000
                    = 3.010.000 VND

Tổng cộng theo từng sự kiện:
540.000 + 360.000 + 700.000 + 810.000
 + 450.000 - 150.000 + 300.000
 = 3.010.000 VND.
```

Hai phép tính giúp phát hiện lỗi **bỏ refund**, **đếm trùng dòng** hoặc **sai dấu**. Tuy nhiên, đây mới là đối chiếu trong **bộ nguồn đã biết đầy đủ**; với dữ liệu thật còn phải có danh mục kỳ vọng và control totals ngoài workbook.

### 4.2. Kế hoạch không nằm cùng grain với giao dịch

Worksheet `Plan` có Excel Table `tblPlan`:

| month_start (Date) | channel_id | plan_version | plan_net_vnd |
|---|---|---|---:|
| 01/11/2026 | POS | `APPROVED_V1` | **1.650.000** |
| 01/11/2026 | WEB | `APPROVED_V1` | **1.450.000** |
| **Tổng phiên V1** | | | **3.100.000** |

Plan là **một hàng/tháng/kênh/phiên**, còn `Ledger` là **một hàng/sự kiện**. Không nối trực tiếp từng dòng ledger vào Plan rồi `SUM(plan_net_vnd)`: Plan WEB có thể bị lặp bốn lần trên bốn sự kiện (bao gồm refund), làm sai kế hoạch.

Khi muốn so sánh Actual–Plan, phải tính Actual theo tháng/kênh, tính Plan theo cùng tháng/kênh từ **một phiên đã duyệt**, rồi ghép hai tập tổng tương thích. Trong Excel có thể xây hai PivotTable riêng hoặc tra Plan bằng công thức kiểm soát.

## 5. Kết quả đúng và bảng PivotTable đang gây tranh cãi

### 5.1. Tổng đúng khi không loại REFUND

| Kênh | Gross | Giảm giá | Hoàn | **Actual thuần** | **Plan** | **Actual − Plan** |
|---|---:|---:|---:|---:|---:|---:|
| POS | 1.700.000 | 100.000 | 0 | **1.600.000** | 1.650.000 | **−50.000** |
| WEB | 1.700.000 | 140.000 | 150.000 | **1.410.000** | 1.450.000 | **−40.000** |
| **Tổng hai kênh** | **3.400.000** | **240.000** | **150.000** | **3.010.000** | **3.100.000** | **−90.000** |

Phần trăm chênh theo từng kênh:

```text
POS: -50.000 / 1.650.000 × 100% ≈ -3,03%
WEB: -40.000 / 1.450.000 × 100% ≈ -2,76%
Tổng: -90.000 / 3.100.000 × 100% ≈ -2,90%
```

Không lấy trung bình hai tỷ lệ kênh để thành tỷ lệ chênh toàn công ty: **mẫu số Plan khác nhau**. Tỷ lệ tổng phải tính từ tổng tử số và tổng mẫu số.

### 5.2. Điều gì xảy ra khi PivotTable bị lọc chỉ `SALE`?

Một người tạo PivotTable đã đặt `event_type = SALE` trong **Filters**, rồi quên rằng KPI còn phải trừ refund. Pivot hiển thị:

| Kênh | **Actual trong Pivot SALE-only** | Plan | Chênh hiển thị |
|---|---:|---:|---:|
| POS | **1.600.000** | 1.650.000 | **−50.000** |
| WEB | **1.560.000** | 1.450.000 | **+110.000** |
| **Grand Total** | **3.160.000** | **3.100.000** | **+60.000** |

Đối chiếu với bảng đúng:

```text
WEB Pivot sai   = 810.000 + 450.000 + 300.000
                = 1.560.000 VND

WEB đúng        = 1.560.000 - 150.000
                = 1.410.000 VND

Chênh Pivot sai so đúng = +150.000 VND.

Tổng Pivot sai  = 3.160.000 VND
Tổng đúng       = 3.010.000 VND
Chênh tổng      = +150.000 VND.

Chênh so Plan bị đảo chiều:
Sai = +60.000 VND; đúng = -90.000 VND.
```

Mục tiêu khi **truy ngược ô WEB 1.560.000** không chỉ là chứng minh ba dòng bán cộng được 1.560.000. Người phân tích cần nhận ra **một sự kiện hoàn 150.000 không nằm trong tập đóng góp do bộ lọc**, rồi xác minh nó thực sự thuộc KPI/kỳ/phạm vi đang so sánh.

## 6. Tạo PivotTable đúng trước khi truy ngược

### 6.1. Chuẩn hóa bảng đầu vào

Trên worksheet `Ledger`:

1. Đặt tên cột duy nhất, không để tiêu đề rỗng hoặc gộp ô trong bảng nguồn.
2. Chuyển vùng nguồn thành **Excel Table** bằng `Ctrl+T`, xác nhận **My table has headers**, đặt tên `tblLedger`. Dòng dữ liệu không chứa sẵn **subtotal/grand total**.
3. `event_id`, `order_id`, `channel_id` và mã cửa hàng là **Text**; `business_date` là **Date thực**; ba trường tiền và `net_effect_vnd` là Number.
4. Tạo `month_start` là ngày đầu tháng dạng Date. Nếu `business_date` ở ô Date hoặc cột Table:

```excel
=DATE(YEAR([@business_date]),MONTH([@business_date]),1)
```

5. Với mọi sự kiện đã qua kiểm tra, tính `net_effect_vnd` từ các thành phần. Ví dụ dữ liệu đã có đủ cột Number, trạng thái SALE/REFUND đúng và dấu tiền thống nhất:

```excel
=[@gross_vnd]-[@discount_vnd]-[@refund_vnd]
```

**Tiền đề:** mọi dòng dùng công thức trên đều đã qua kiểm tra kiểu, trạng thái và đủ nguồn; một khoản hoàn không được ghi âm ở `gross_vnd` rồi tiếp tục trừ thêm ở `refund_vnd`. Nếu một dòng thiếu tiền hoặc chưa đủ điều kiện, phải có cột `quality_status` và ngăn công bố, thay vì điền số 0 để công thức chạy.

### 6.2. Tạo bố cục Pivot

1. Chọn một ô trong `tblLedger` → **Insert → PivotTable** → chọn **New Worksheet**.
2. Chọn `month_start` vào **Filters** (hoặc Rows ở cấp trên), chọn **01/11/2026**.
3. Kéo `channel_id` vào **Rows**; có thể đặt `store_id` sau kênh để mở sâu.
4. Kéo `net_effect_vnd` vào **Values**, đặt **Summarize Values By → Sum**, không phải Count hay Average.
5. Đặt nhãn giá trị, chẳng hạn **`Sum of net_effect_vnd`**, định dạng **VND** với dấu nhóm hàng nghìn.
6. Để `event_type` ở **(All)** khi KPI bao gồm cả bán và hoàn; nếu cần xem riêng bán/hoàn, tạo bảng chẩn đoán nhưng đặt nhãn rõ.
7. Bật **Grand Totals** thích hợp; kiểm tra tổng 3.010.000 VND và bảng đúng ở phần 5.
8. Thực hiện **Data → Refresh** hoặc lệnh làm mới Pivot phù hợp sau khi dữ liệu nguồn đổi, rồi kiểm tra lại **Data Source** và thời điểm refresh.

Việc chọn **Sum** không tự kiểm chứng dữ liệu. Nếu `net_effect_vnd` là Text, giá trị có thể bị bỏ qua; nếu trùng giao dịch hoặc thiếu refund, tổng Sum vẫn trả một con số hợp lệ về mặt kỹ thuật.

### 6.3. Pivot cache và phạm vi nguồn

Một PivotTable truyền thống có thể dùng **PivotCache** lưu dữ liệu theo lần cập nhật gần nhất. Người dùng sửa `tblLedger` rồi nhìn Pivot cũ không thể kết luận Pivot đã tính lại. Cần phân biệt:

- **Dữ liệu hiện hành ở worksheet nguồn**.
- **Dữ liệu trong cache của Pivot sau lần refresh gần nhất**.
- **Bộ lọc hiện hành** của Pivot, slicer/timeline và các field đang hiển thị.
- **Tệp nguồn hoặc batch** mà worksheet được nạp từ đó.

Nếu nguồn ban đầu là vùng cố định `A1:J8` mà file mới thêm dòng 9, lệnh Refresh có thể vẫn **không bao gồm dòng mới**. Excel Table thường giúp vùng nạp mở rộng tốt hơn, nhưng vẫn cần kiểm tra số dòng và nguồn dữ liệu trong PivotTable.

## 7. Truy ngược từ ô WEB đến các dòng đóng góp bằng Show Details

Giả sử Pivot đang ở trạng thái sai `event_type=SALE`, hiển thị **WEB = 1.560.000 VND**.

### 7.1. Quy trình thao tác

1. **Chụp bối cảnh**: ghi `month_start=01/11/2026`, `channel_id=WEB`, `event_type=SALE`, slicer/timeline, mã kỳ và thời điểm làm mới.
2. Chọn đúng **ô số 1.560.000** của hàng WEB trong cột **Sum of net_effect_vnd**. Không chọn nhãn WEB, ô Plan hay tổng ở sheet khác.
3. Nháy đúp ô số, hoặc chuột phải vào **ô giá trị → Show Details** (khi tính năng khả dụng).
4. Excel thường tạo một worksheet mới chứa những dòng dữ liệu mà Pivot đang sử dụng cho **ô giá trị đó**. Đổi tên dễ truy vết như `Drill_WEB_202611_SALE_only`.
5. Trên sheet trích xuất, kiểm tra **số dòng, event_id, event_type, order_id, ngày, tiền** và cộng lại cột `net_effect_vnd`.
6. So với **nguồn đầy đủ và bộ kiểm soát độc lập**; tìm các event đáng lẽ thuộc kỳ/kênh nhưng **không xuất hiện** trong bản Show Details.
7. Ghi nguyên nhân bộ lọc hoặc lỗi nguồn, sửa tại đúng lớp, **Refresh**, rồi Show Details lần nữa để xác nhận.

### 7.2. Kết quả của ô đang sai

Với ví dụ, Show Details từ WEB khi filter `SALE` sẽ cho tập đóng góp tương đương:

| event_id | event_type | Kênh | net_effect_vnd |
|---|---|---|---:|
| S-004 | SALE | WEB | 810.000 |
| S-005 | SALE | WEB | 450.000 |
| S-007 | SALE | WEB | 300.000 |
| **Tổng sheet drill** | | | **1.560.000** |

**Kết luận đúng ở bước này:** bảng chi tiết **giải thích được cách Pivot tạo 1.560.000**. **Chưa đủ để kết luận doanh thu WEB thực tế là 1.560.000**, bởi sheet drill chỉ có các giao dịch bán được bộ lọc cho phép.

Đọc danh sách kiểm toán sự kiện hoàn của kênh WEB trong cùng kỳ cho thấy:

| event_id bị loại khỏi Pivot | event_type | Ngày duyệt hoàn | Khoản hoàn | net_effect_vnd |
|---|---|---|---:|---:|
| **R-006** | REFUND | 28/11/2026 | **150.000** | **−150.000** |

Khi chuyển filter `event_type` về **(All)**, ô WEB phải là **1.410.000**. Show Details trên ô WEB đã sửa sẽ bao gồm **ba dòng SALE và một dòng REFUND** (nếu nguồn và chức năng drill hỗ trợ); tổng:

```text
810.000 + 450.000 + 300.000 - 150.000
= 1.410.000 VND.
```

Sự thay đổi **−150.000 VND** đúng bằng tác động sự kiện `R-006`. Kết quả này hỗ trợ kết luận về **lọc sai loại sự kiện** khi đã xác minh khoản hoàn thuộc định nghĩa, kỳ và trạng thái.

### 7.3. Nguyên tắc “không thấy trong drill” khác “không tồn tại”

Một sự kiện vắng mặt trong sheet Show Details có thể vì:

- Bị **lọc khỏi Pivot** (`event_type`, kênh, kỳ, slicer, nhãn, bộ lọc báo cáo).
- Không có trong **Pivot cache** vì chưa refresh hoặc nguồn Pivot lấy phạm vi cũ.
- Bị loại trong **Power Query/ETL** trước khi vào Table.
- Không nhận được từ **nguồn nghiệp vụ**, đang chờ batch hoặc bị thất bại khi nhập.
- Bị thay đổi trạng thái/ngày/kênh và không còn thuộc **phạm vi KPI**.
- Có bản ghi trong nguồn nhưng **bị loại hợp lệ** theo hợp đồng; cần kiểm tra chứ không tự đưa tất cả vào tổng.

Vì vậy, **Show Details là công cụ giải thích tập dòng được chọn**, không phải “máy tìm mọi giao dịch đã từng xảy ra”. Muốn kết luận mất dữ liệu phải có danh sách nguồn độc lập, số kiểm soát và mốc `as_of` tương ứng.

## 8. Từ tổng toàn kỳ xuống kênh, cửa hàng, ngày và sự kiện

Một hành trình truy vết có nhiều tầng:

```mermaid
flowchart TD
    A["Grand Total tháng 11: 3.160.000 (đang sai)"] --> B["POS: 1.600.000"]
    A --> C["WEB: 1.560.000"]
    C --> D["HN-01: 810.000 khi lọc SALE"]
    C --> E["HN-02: 750.000 khi lọc SALE"]
    D --> F["Show Details: S-004"]
    E --> G["Show Details: S-005, S-007"]
    H["Nguồn sự kiện độc lập"] --> I["R-006: -150.000"]
    I --> J["Sửa bộ lọc và đối soát"]
    F --> J
    G --> J
    J --> K["WEB đúng: 1.410.000; Grand: 3.010.000"]
```

**Mở cấp** `WEB → HN-01` bằng dấu `+` chỉ cho thấy nhóm cửa hàng, còn **Show Details** trên ô giá trị HN-01 mới đưa ra dòng sự kiện đóng góp khi Pivot hỗ trợ. Nếu refund nằm ở HN-01 nhưng filter `SALE` đang bật, mở cấp cũng **không làm refund xuất hiện**.

### Thứ tự khoanh vùng nhanh

1. Kiểm tra **Grand Total** có đúng đơn vị/kỳ và đã đối soát nguồn không.
2. So **từng kênh** để tìm nơi chênh lệch; trong ví dụ chỉ WEB sai 150.000.
3. Mở đến **cửa hàng/nguồn/ngày** để xem nhóm nào chịu ảnh hưởng.
4. Dùng **Show Details** lấy danh sách event_id đang đóng góp.
5. So với **danh sách sự kiện kỳ vọng** để tìm mã **chỉ có ở một bên**.
6. Kiểm tra dấu tiền, trạng thái, timezone, khóa, phiên nguồn và bộ lọc.
7. Sửa, làm mới, tính lại và giữ bản điều tra.

Mục tiêu là **giảm phạm vi tìm kiếm** nhưng không bỏ qua tính đầy đủ. Một chênh ở WEB có thể là nhiều sự kiện bù trừ nhau; không kết luận chỉ vì tổng chênh trùng giá trị của một refund nếu chưa đối chiếu các event.

## 9. Những nguyên nhân chênh lệch thường bị bỏ sót

| Nhóm lỗi | Dấu hiệu trong Pivot | Cần truy thêm gì? |
|---|---|---|
| **Lọc sai trạng thái** | Chỉ SALE, thiếu REFUND; hoặc chỉ completed ở một phía | Danh sách trạng thái nguồn, event_id bị loại, công thức KPI |
| **Bản gửi trùng** | Một event_id/source_event_id xuất hiện hai lần trong drill | Lịch sử ingest, `batch_id`, retry, unique key, hash nội dung |
| **Nhầm grain** | Một đơn xuất hiện nhiều dòng, `COUNT(*)` cao hơn số đơn | `order_id`, `line_id`, nguồn order header, distinct theo namespace |
| **Sai ngày** | Sự kiện đầu/cuối tháng nằm ở kỳ không mong đợi | UTC và ngày nghiệp vụ VN, ngày hoàn tất/duyệt hoàn |
| **Thiếu nguồn** | Một cửa hàng/kênh không có dòng, tổng nhìn vẫn hợp lệ | Danh sách nguồn kỳ vọng, số batch, control totals |
| **Đổi mã/cấp tổ chức** | Giao dịch xuất hiện ở cửa hàng/vùng khác | Master ID, lịch sử vùng, ngày hiệu lực |
| **Số ở dạng Text** | Pivot mặc định Count hoặc Sum thấp hơn nguồn | `ISNUMBER`, `ISTEXT`, locale, parse exception |
| **Trùng khi JOIN** | Tiền tăng sau khi thêm dimension hoặc Plan | Grain, cardinality, khóa ghép và bản dimension hiệu lực |
| **Pivot cache cũ** | Sheet nguồn đã sửa nhưng Pivot không đổi | Refresh, nguồn Pivot, thời điểm cache, file ngoài |
| **Nguồn khác phiên** | Audit và Pivot cùng tính đúng riêng nhưng khác con số | `as_of`, batch, kế hoạch phiên V1/V2, backfill |

Đừng phân loại mọi chênh là “Excel sai”. Một Pivot có thể hoạt động **đúng theo cấu hình hiện tại**, nhưng **cấu hình đó không phản ánh hợp đồng KPI**. Nêu đúng lớp lỗi giúp giao việc sửa cho đúng người.

## 10. Đối soát bằng công thức Excel độc lập với ô Pivot

Khi kiểm tra một Pivot tạo từ `tblLedger`, có thể dùng **công thức khác đường tính** để kiểm tra nhanh. Đây là **độc lập về phép tổng hợp so với Pivot**, nhưng **chưa độc lập về dữ liệu gốc** nếu vẫn dùng chính `tblLedger`.

### 10.1. Tính từ bảng ledger đầy đủ, không theo filter của Pivot

Giả sử `tblLedger` có cột `month_start`, `channel_id`, `event_type`, `gross_vnd`, `discount_vnd`, `refund_vnd` và `net_effect_vnd`.

```excel
=SUMIFS(
    tblLedger[net_effect_vnd],
    tblLedger[month_start],DATE(2026,11,1),
    tblLedger[channel_id],"WEB"
)
// 1.410.000 nếu dữ liệu đủ, đúng kiểu, gồm cả refund.
```

Phép so sánh thành phần:

```excel
=SUMIFS(
    tblLedger[gross_vnd],
    tblLedger[month_start],DATE(2026,11,1),
    tblLedger[channel_id],"WEB"
)
// 1.700.000

=SUMIFS(
    tblLedger[discount_vnd],
    tblLedger[month_start],DATE(2026,11,1),
    tblLedger[channel_id],"WEB"
)
// 140.000

=SUMIFS(
    tblLedger[refund_vnd],
    tblLedger[month_start],DATE(2026,11,1),
    tblLedger[channel_id],"WEB"
)
// 150.000
```

Kiểm chứng `1.700.000 − 140.000 − 150.000 = 1.410.000`. Nếu Pivot đang hiển thị 1.560.000, kiểm tra ngay filter `event_type` và **số dòng REFUND** trong cùng phạm vi.

```excel
=COUNTIFS(
    tblLedger[month_start],DATE(2026,11,1),
    tblLedger[channel_id],"WEB",
    tblLedger[event_type],"REFUND"
)
// 1 sự kiện hoàn trong mẫu.
```

**Không dùng Excel `SUMIFS` từ cùng bảng làm bằng chứng nguồn đầy đủ**. Nếu `tblLedger` bị thiếu file hoàn, cả Pivot và SUMIFS đều có thể cho kết quả giống nhau nhưng sai so với nguồn. Cần đối chiếu bộ đếm sự kiện, trạng thái batch và tổng nguồn độc lập.

### 10.2. Lấy chính con số Pivot bằng GETPIVOTDATA

Giả sử PivotTable bắt đầu tại `BaoCao!$A$3`, tên trường dòng là `channel_id`, nhãn trường giá trị hiển thị là `Sum of net_effect_vnd`. Có thể lấy giá trị WEB:

```excel
=GETPIVOTDATA(
    "Sum of net_effect_vnd",
    BaoCao!$A$3,
    "channel_id","WEB"
)
```

Kết quả là **1.560.000** nếu Pivot đang lọc `SALE`, và **1.410.000** sau khi bỏ filter, refresh đúng. `GETPIVOTDATA` đọc **ô kết quả Pivot theo ngữ cảnh Pivot hiện hành**; nó **không phải kiểm tra độc lập** cho chất lượng nguồn. Tên trường giá trị phải khớp **caption thực tế** ở Pivot (có thể khác theo ngôn ngữ Excel hoặc tên được người tạo đổi).

Tạo các cột:

| Tháng/kênh | Pivot Actual | Control Actual từ nguồn đầy đủ | `Pivot - Control` | Trạng thái |
|---|---:|---:|---:|---|
| 11/2026 / POS | 1.600.000 | 1.600.000 | 0 | PASS về tính tổng tại kênh |
| 11/2026 / WEB | 1.560.000 | 1.410.000 | **+150.000** | FAIL |
| **Toàn kỳ** | **3.160.000** | **3.010.000** | **+150.000** | FAIL |

Điểm cốt lõi là kết hợp **GETPIVOTDATA** để lấy con số đang trình bày với **một phép tính đối chứng có phạm vi rõ**. Nếu đối chứng chỉ đọc cùng bảng, ghi giới hạn: kiểm tra logic Pivot, chưa chứng minh khâu nhập đủ dữ liệu.

### 10.3. Sai số do làm tròn, mẫu số bằng 0 và định dạng

Tiền VND nguyên theo bộ mẫu cần **khớp tuyệt đối**. Ở dữ liệu thực có tỷ giá hoặc decimal, quy định sai số cho phép theo **chính sách kế toán/KPI**, kiểm tra các thành phần trước khi làm tròn. Khi so chênh lệch % với Plan, nếu Plan bằng 0, hiển thị **N/A** thay vì chia 0; số thiếu nguồn cũng không được hiển thị như 0 thật.

## 11. Kiểm tra kế hoạch và tình huống Pivot nhân Plan

Khi bảng Actual ở grain **dòng sự kiện** và Plan ở grain **tháng × kênh**, nếu nối Plan vào từng dòng bằng `channel_id + month_start` rồi Pivot `SUM(plan_net_vnd)`, kết quả bị **nhân theo số sự kiện**.

Trong mẫu đầy đủ:

- POS có **3 dòng SALE**, mỗi dòng nếu bị gán Plan POS 1.650.000 thì `SUM(Plan) = 4.950.000`, **không phải 1.650.000**.
- WEB có **4 dòng sự kiện** (3 SALE, 1 REFUND), nếu mỗi dòng đều bị gán Plan WEB 1.450.000 thì `SUM(Plan) = 5.800.000`, **không phải 1.450.000**.
- Kết quả Plan bị nhân thành **10.750.000** nếu cộng bảy dòng, trong khi Plan đúng là **3.100.000**.

**Tính toán minh họa fanout:** `3×1.650.000 + 4×1.450.000 = 4.950.000 + 5.800.000 = 10.750.000`. Đây là lỗi mô hình JOIN, không sửa bằng cách lấy `AVERAGE` của Plan trong mọi trường hợp.

### Cách đúng

1. Tổng hợp Actual theo `month_start × channel_id` từ dòng sự kiện đã xác minh.
2. Chọn đúng **một phiên Plan** và tổng hợp Plan ở cùng `month_start × channel_id`.
3. Ghép hai tập **đã căn grain** (hoặc thiết kế semantic model với dimension tháng/kênh và measure riêng).
4. Tính `variance = actual - plan`, `variance_pct = variance / plan` nếu Plan hợp lệ và khác 0.
5. Kiểm tra **số dòng trước/sau JOIN**, độ duy nhất của khóa nhóm và tổng Plan.

```text
Kỳ 11/2026:
Actual đúng = 3.010.000
Plan đúng   = 3.100.000
Variance    =   -90.000 VND.
```

Nếu Show Details từ ô Plan của một Pivot đã nối sai grain, sheet drill có thể cho thấy Plan **lặp trên từng giao dịch**. Đừng chấp nhận số đó chỉ vì cộng các dòng trong drill đúng bằng Pivot: **nguồn và mô hình đã nhân Plan từ trước**.

## 12. Quy trình điều tra có kiểm soát từ ô tổng đến nguồn

Để tránh xử lý theo cảm tính, có thể dùng quy trình:

```mermaid
flowchart TD
    A["Phát hiện KPI Pivot lệch"] --> B["Chụp ô/kỳ/bộ lọc/phiên dữ liệu"]
    B --> C["Show Details ô bị lệch"]
    C --> D["Kiểm sum/count/event_id của dòng đóng góp"]
    D --> E["Đối chứng nguồn độc lập và control totals"]
    E --> F{"Có thiếu/trùng/sai trạng thái không?"}
    F -->|Có| G["Truy vết event, batch, JOIN, trạng thái hoặc timezone"]
    F -->|Không| H["Kiểm công thức, cache, Plan, quyền, định dạng"]
    G --> I["Sửa đúng lớp; làm mới/tái tính"]
    H --> I
    I --> J["Kiểm lại Pivot, drill và KPI tổng"]
    J --> K{"Đã khớp và đủ nguồn?"}
    K -->|Chưa| E
    K -->|Có| L["PASS, lưu bằng chứng và phát hành"]
```

### 12.1. Bước 1 — Ghi phạm vi trước khi thao tác

Lưu ít nhất:

| Metadata | Ví dụ |
|---|---|
| `report_id` | `SALES_PIVOT_202611` |
| `metric_id` | `NET_EFFECT_VND` |
| `period` / timezone | Tháng 11/2026 / `Asia/Ho_Chi_Minh` |
| `selected_cell` / row label | WEB / ô `Sum of net_effect_vnd` |
| `pivot_filters` | `event_type=SALE`; channel WEB; kỳ 11/2026 |
| `refresh_at` / `as_of` | Thời điểm dữ liệu được làm mới và chốt |
| `source_batch_id` | Lô kiểm toán đang dùng |
| `pivot_actual` / `control_actual` | 1.560.000 / 1.410.000 VND |
| `difference` | +150.000 VND |
| `owner` / `reviewer` | Người điều tra, người duyệt |

**Không đổi filter rồi mới chụp màn hình**: như vậy mất chứng cứ cấu hình đã gây sai. Khi cần tái hiện, dùng một bản copy phân tích và lưu workbook/bản xuất trước/sau theo chính sách bảo mật.

### 12.2. Bước 2 — Xác nhận sum của sheet drill

Trên sheet Show Details, kiểm:

- Bao nhiêu dòng, có những `event_id` nào?
- Cột giá trị đang cộng là **gross, net sau giảm hay tác động thuần sau refund**?
- Tiền có phải Number hay Text? Có dòng âm không?
- Có trùng `event_id` hoặc một `order_id` có nhiều dòng hợp lệ?
- Có cùng kỳ/kênh/cửa hàng như ô Pivot và có dấu thời điểm dữ liệu không?

Một ô số trùng giữa Pivot và sheet drill là **điều kiện kỹ thuật**, chưa đủ cho kết luận kinh doanh.

### 12.3. Bước 3 — Tìm dòng chỉ xuất hiện ở một phía

Với hai danh sách event được chuẩn hóa, có thể:

1. Tạo khóa sự kiện đủ namespace `source_system + source_event_id`.
2. Kiểm trùng **riêng từng danh sách**.
3. Dùng `XLOOKUP` hoặc `INDEX/MATCH`, Power Query **anti join**, hay SQL `NOT EXISTS` để tìm sự kiện chỉ có ở audit và chỉ có ở Pivot.
4. Xác nhận ngày, trạng thái, giá trị và lý do loại của từng sự kiện.

**Ví dụ chính:** `R-006` chỉ có trong nguồn đầy đủ, không có trong sheet drill `SALE-only`. Nhìn bộ lọc `event_type` và nghiệp vụ hoàn là căn cứ trực tiếp để xác định lỗi. Nhưng nếu một sự kiện hoàn bị loại **đúng theo chính sách KPI khác**, nó không phải lỗi; cần quay lại hợp đồng.

### 12.4. Bước 4 — Sửa nguyên nhân và kiểm hồi quy

Sau khi bỏ filter chỉ SALE, kiểm:

```text
WEB: 1.560.000 -> 1.410.000  (thay -150.000)
POS: 1.600.000 -> 1.600.000  (không đổi)
Grand: 3.160.000 -> 3.010.000
Variance Plan: +60.000 -> -90.000.
```

Đây là dấu vết thay đổi **có thể giải thích đến event_id**. Lưu lại kết quả cả trước và sau, không sửa hằng số trong ô tổng hay ẩn refund nhằm giữ một câu chuyện báo cáo “đẹp”.

## 13. Sự khác biệt giữa “Show Details tạo sheet mới” và nguồn kiểm toán

Worksheet được tạo từ Show Details **không mặc nhiên là bản sao pháp lý của file nguồn**. Cần hiểu các giới hạn:

- Nó phản ánh **lần chọn ô và ngữ cảnh của Pivot**; những giao dịch bị lọc không nằm trong đó.
- Với Pivot truyền thống, dữ liệu có thể đến từ **cache**; sau khi refresh hoặc cập nhật source, sheet drill đã tạo **không tự trở thành báo cáo thời gian thực**.
- Có thể xuất các trường đang có trong nguồn cache, nhưng **không phải mọi trường nguồn nghiệp vụ** đều nhất thiết sẵn có ở cache hoặc xuất hiện trong sheet kết quả.
- Với Data Model/OLAP/nguồn ngoài, có thể có **giới hạn dòng**, quyền truy cập hoặc cấu hình không cho drill-through; một phần mẫu dòng **không được xem là toàn bộ giao dịch** nếu chưa xác minh.
- Nếu file đã qua Power Query/ETL với quy tắc lọc/chuẩn hóa, Show Details thường chỉ thấy **dữ liệu sau biến đổi**, không tự truy về bản raw bị loại.
- Dòng tổng được tính từ **measure phức tạp, distinct count, snapshot cuối kỳ hoặc tỷ lệ** không nhất thiết có một tập dòng đơn giản có thể cộng để ra giá trị. Cần giải thích measure và phép tính thích hợp.

**Không sửa trực tiếp số trong sheet Show Details rồi kỳ vọng Pivot cập nhật.** Sheet được tạo để **xem/điều tra**; nếu cần sửa lỗi, thực hiện ở **nguồn hoặc bước biến đổi có chủ sở hữu**, sau đó Refresh và kiểm tra lại.

## 14. PivotTable dùng Data Model, Power Pivot và nguồn OLAP

Trong PivotTable dựa trên **Data Model/Power Pivot** hoặc một kết nối **OLAP**, Show Details có thể hoạt động khác Pivot từ Excel Table:

| Tình huống | Khả năng xảy ra | Cách làm an toàn |
|---|---|---|
| Measure DAX tính từ nhiều fact | Không có một cột `net_effect_vnd` đơn giản cho mỗi dòng | Xem định nghĩa measure và truy tới fact/ID theo grain tương ứng |
| `DISTINCTCOUNT(order_id)` | Số đơn không bằng số dòng chi tiết | Xuất bộ khóa đơn duy nhất ở đúng phạm vi, không `COUNT(*)` |
| Tính tỷ lệ `SUM(refund)/SUM(sales)` | Giá trị ô là một tỷ lệ, không phải tổng của dòng phần trăm | Tái tính từ tổng tử số và mẫu số |
| Measure ở nguồn OLAP/semantic model | Lệnh Show Details phụ thuộc nhà cung cấp, thiết lập và quyền | Kiểm tra chế độ drillthrough/query chi tiết mà kết nối thực sự hỗ trợ |
| Dữ liệu bị giới hạn quyền | Có thể không trả đủ trường hoặc không cho xuất | Tuân thủ RLS/quyền xuất, dùng bản kiểm toán được phép |
| Refresh/caching nhiều lớp | Kết quả Pivot và truy vấn nguồn có thời điểm khác nhau | Đồng bộ `as_of`, version và làm mới trước đối soát |

### 14.1. Distinct order không thể suy từ số dòng drill

Trong bộ mẫu chính, có **7 dòng sự kiện** nhưng **5 đơn bán hoàn tất**. Nếu bấm Show Details từ một ô tổng tiền và nhìn thấy bảy dòng, không được ghi “7 đơn”. Phải phân loại:

- `S-001` và `S-002` là **hai dòng của cùng `O-001`**.
- `R-006` là **refund cho `O-003`**, không tạo đơn mới.
- Các `O-002`, `O-003`, `O-004`, `O-005` là bốn đơn còn lại.

Do đó, muốn xác nhận KPI `completed_orders=5`, nên dùng **bảng đơn header duy nhất** hoặc distinct đúng khóa cho những **đơn được hoàn tất** và cùng phạm vi. DAX `DISTINCTCOUNT` hay Data Model có thể hỗ trợ, nhưng chỉ hợp lệ khi grain/namespace/trạng thái chuẩn.

### 14.2. Tỷ lệ trên Pivot không được SUM dòng phần trăm

Nếu Pivot hiển thị **tỷ lệ hoàn = refund / sales_after_discount**, tổng hai kênh phải tính:

```text
REFUND tổng = 150.000
Sales after discount tổng = 3.160.000
Refund ratio tổng = 150.000 / 3.160.000 × 100%
                  ≈ 4,75%.
```

POS có 0%; WEB có `150.000/1.560.000≈9,62%`. **Không lấy (0% + 9,62%)/2 = 4,81%** để thay tỷ lệ tổng. Với KPI tỷ lệ, truy nguyên các tử số/mẫu số là cần thiết hơn việc xuất một bảng phần trăm trên từng sự kiện.

## 15. PivotChart giúp khoanh vùng nhưng không thay thế kiểm chứng giao dịch

Một **PivotChart** được kết nối với PivotTable có thể cho thấy kênh WEB “vượt kế hoạch” trong biểu đồ cột. Nếu Pivot nguồn bị lọc chỉ SALE, **PivotChart cũng đang kể câu chuyện sai**. Đổi loại biểu đồ không sửa được định nghĩa KPI.

### Quy trình đi từ PivotChart về nguồn

1. Xác định **điểm dữ liệu** (ví dụ cột WEB tháng 11/2026) và kỳ/giá trị/đơn vị.
2. Mở **PivotTable liên kết** để xem ô giá trị tương ứng; chú ý Chart có thể dùng field buttons/slicer chung.
3. Kiểm tra **bộ lọc Pivot và ngữ cảnh thời gian** của điểm dữ liệu.
4. Dùng **Show Details trên ô giá trị trong PivotTable** nếu chức năng và nguồn hỗ trợ.
5. Đối chiếu event_id với bộ nguồn kiểm toán, giải thích chênh và cập nhật Pivot/Chart cùng phiên.

Nếu PivotChart tổng hợp dữ liệu ở mức tháng mà PivotTable chi tiết đã mở xuống cửa hàng, cần xác nhận **cùng filter context** và tránh so một điểm WEB với toàn bộ tháng của hai kênh.

### Lựa chọn cách hiển thị chênh lệch

| Mục đích | Cách hiển thị |
|---|---|
| Nhận biết kênh nào đang hụt/vượt | Bảng Actual, Plan, Δ VND, Δ% và cột so sánh |
| Tìm ngày bắt đầu khác biệt | Đường theo ngày nhưng giữ hợp đồng ghi nhận và xử lý ngày âm |
| Giải thích tổng giảm do những nhóm nào | Waterfall đóng góp **không đếm trùng** |
| Điều tra đến giao dịch | PivotTable/Show Details hoặc bảng chi tiết có mã sự kiện và bộ lọc |

Biểu đồ tốt phải nối được đến bằng chứng và thuyết minh rằng **Actual là doanh thu thuần hay chỉ doanh thu sau giảm giá**. Không ẩn bộ lọc sự kiện hoàn rồi tô màu “đạt kế hoạch”.

## 16. Quyền truy cập, dữ liệu nhạy cảm và dấu vết kiểm toán

Worksheet được tạo bằng Show Details có thể chứa nhiều cột chi tiết hơn PivotTable ban đầu, chẳng hạn mã khách hàng, mã giao dịch hoặc thông tin vận hành. Vì thế:

- Chỉ thực hiện Show Details và **xuất file** khi có quyền phù hợp.
- Kiểm tra danh sách cột xuất: thông tin cá nhân như email/số điện thoại/địa chỉ **không nên tự động chia sẻ** chỉ vì người xem được tổng.
- Bảo vệ workbook hoặc hạn chế truy cập hệ thống nguồn theo chính sách; Pivot từ dữ liệu đã cache có thể mang dữ liệu cũ trên máy nhận.
- Nếu cần gửi bằng chứng, ưu tiên **event_id, tiền, ngày, kênh, trạng thái và mã batch** theo nguyên tắc tối thiểu; che trường không cần thiết.
- Ghi `run_id`, `source_batch_id`, `data_as_of`, `pivot_refresh_at`, công thức KPI, phiên Plan, bộ lọc, người kiểm tra và kết luận.
- Không chỉnh sửa sheet drill đã trích để tạo “bằng chứng đã khớp”. Nếu phải chú thích, thêm cột ghi chú riêng hoặc lập bảng sự cố có đường dẫn nguồn.

Một báo cáo tổng đúng nhưng để lộ dữ liệu người mua ngoài quyền vẫn là **sự cố chất lượng và quản trị BI**, không phải thành công kỹ thuật.

## 17. Quản lý dữ liệu đến muộn, sửa hồi tố và đối soát định kỳ

Giả sử khoản hoàn được duyệt ngày 28/11 nhưng file chỉ đến ngày 02/12. Hai báo cáo có cùng nhãn “Tháng 11” nhưng trích ở **hai mốc khác nhau** có thể chênh **150.000 VND**. Muốn xác định lỗi:

1. Khóa **định nghĩa KPI**: refund theo ngày duyệt hay ngày nhận?
2. Khóa **mốc dữ liệu `as_of`** và phiên batch của hai phía.
3. Xác định **sự kiện đến muộn** có cần backfill tháng trước theo chính sách hay không.
4. Chạy lại tổng và Show Details **trên hai phiên dữ liệu có thể so sánh**.
5. Lưu **lý do tái phát hành** và các kỳ bị ảnh hưởng; không ghi đè lịch sử mà không có dấu vết.

### Nhịp kiểm tra đề xuất

| Thời điểm | Kiểm tra trọng tâm | Hành động khi FAIL |
|---|---|---|
| Sau mỗi lần Refresh | Nguồn/đối tượng kỳ vọng đã đủ, dòng lỗi/trùng, ngày và trạng thái | Gắn cờ chưa chốt, không gửi kết luận kinh doanh |
| Trước gửi báo cáo ngày | Tổng actual theo kênh và số sự kiện chính so control | Drill vào kênh lệch, truy event_id |
| Chốt tháng | Plan phiên đã duyệt, refund muộn, đối soát tháng và cửa hàng | Backfill theo chính sách, lưu log và phê duyệt |
| Sau đổi ETL, measure, master | Kiểm hồi quy nhiều kỳ, các trường hợp trùng/âm/thiếu | Dừng phát hành cho đến khi giải thích chênh |

**Đừng đặt mặc định rằng 0 sự kiện hoàn nghĩa là không có hoàn.** Nếu hệ thống hoàn chưa gửi file, đó là `SOURCE_MISSING`; chỉ khi đã xác nhận lô hoàn hoàn chỉnh mới được kết luận refund của kỳ bằng 0.

## 18. Bài thực hành độc lập: Pivot sai vì thiếu refund và trùng bản gửi

**Bối cảnh riêng**, không cộng số với bộ ví dụ ở phần 4. Nhóm BI kiểm tra doanh thu tháng **12/2026** theo kênh POS/WEB. Dữ liệu là **bài tập giả định**:

- Một dòng `SALE` là một dòng sản phẩm của đơn bán hoàn tất; nhiều dòng có thể cùng `order_id`.
- Một dòng `REFUND` là một sự kiện hoàn được duyệt **trong tháng**, tác động âm. KPI `net_effect = gross − discount − refund`.
- `source_event_id` định danh **sự kiện gốc**; `batch_row_id` định danh một dòng trong file nhập. Nếu cùng source_event_id xuất hiện lại từ retry và nội dung/nguồn xác minh là giống hệt, chỉ tính một lần.
- `store_id` phải nằm trong master `ST-01` và `ST-02`; `ST-99` chưa ánh xạ. Không tự loại khỏi phần kiểm soát tổng nguồn.
- Toàn bộ tiền VND chưa VAT; tháng kinh doanh giờ Việt Nam; các dòng thuộc tháng 12 và có Number hợp lệ.
- Kế hoạch đã khóa: **POS = 1.300.000 VND**, **WEB = 1.400.000 VND**, tổng **2.700.000 VND**.
- Nguồn kiểm toán xác nhận **B007 là bản gửi lại của B006** (cùng `source_event_id=EV-006`), không phải một giao dịch mới. Các dòng khác có source_event_id khác nhau.

### 18.1. Bảng raw của tháng 12/2026

| batch_row_id | source_event_id | event_type | Kênh | Cửa hàng | order_id | Gross | Discount | Refund |
|---|---|---|---|---|---|---:|---:|---:|
| **B001** | EV-001 | SALE | POS | ST-01 | O-100 | 450.000 | 50.000 | 0 |
| **B002** | EV-002 | SALE | POS | ST-01 | O-100 | 250.000 | 0 | 0 |
| **B003** | EV-003 | SALE | POS | ST-02 | O-101 | 700.000 | 100.000 | 0 |
| **B004** | EV-004 | SALE | WEB | ST-01 | O-102 | 800.000 | 80.000 | 0 |
| **B005** | EV-005 | REFUND | WEB | ST-01 | O-102 | 0 | 0 | 120.000 |
| **B006** | EV-006 | SALE | WEB | ST-02 | O-103 | 500.000 | 0 | 0 |
| **B007** | EV-006 | SALE | WEB | ST-02 | O-103 | 500.000 | 0 | 0 |
| **B008** | EV-008 | SALE | WEB | ST-02 | O-104 | 300.000 | 30.000 | 0 |
| **B009** | EV-009 | SALE | WEB | **ST-99** | O-105 | 100.000 | 0 | 0 |

Giả sử PivotTable sản xuất **bị lọc `event_type=SALE`**, chỉ hiển thị **cửa hàng đã có trong master**, nhưng **chưa loại bản retry B007**. Đây là cấu hình sai có chủ ý dùng để luyện kỹ năng truy ngược.

### 18.2. Yêu cầu thực hành

1. Tính `net_effect_vnd` của từng raw row; xác định dòng có dấu âm, dòng nguồn bị lặp và dòng chưa ánh xạ.
2. Tính **gross raw, discount raw, refund raw, net raw**, giải thích vì sao raw chưa phải tổng sau kiểm tra.
3. Thiết kế PivotTable trên dòng raw và dùng filter/slicer để **tái hiện Pivot sai** nêu trong đề. Tính Actual POS, WEB và Grand Total của Pivot sai.
4. Chỉ ra các dòng mà **Show Details từ ô WEB Pivot sai** có thể trả về trong bộ giả định; lập tổng từ các dòng đó.
5. So với nguồn kiểm toán: xác định **sự kiện hoàn bị lọc**, **sự kiện bị tính hai lần** và **cửa hàng chưa ánh xạ**. Phân biệt lỗi tạo **chênh với tổng đã xác minh** và các dòng đang trong ngoại lệ.
6. Tính tổng **Actual được chấp nhận** sau khi giữ một bản `EV-006`, giữ refund đã duyệt và **chưa nhận B009 vào phạm vi master**. Tính số đơn bán duy nhất của tập đó, không dùng số dòng.
7. Tính **chênh Actual − Plan** theo kênh và tổng từ số đã chấp nhận. So với kết luận Pivot sai.
8. Lập bảng `raw = accepted + duplicate + unmapped` trên **net_effect**; giải thích giá trị này chỉ là **đối soát phân loại**, không chứng minh dữ liệu toàn công ty đã đầy đủ.
9. Viết ít nhất **sáu kiểm tra nghiệm thu** trước khi cho phép gửi PivotChart cho lãnh đạo.
10. Mô tả phải làm gì nếu `Show Details` bị vô hiệu do workbook dùng Data Model hoặc nguồn OLAP.

### 18.3. Gợi ý tự đối chiếu

**Theo từng dòng:**

| Dòng | Net effect (VND) | Cách xử lý |
|---|---:|---|
| B001 | **400.000** | Giữ |
| B002 | **250.000** | Giữ; cùng O-100 nhưng khác event |
| B003 | **600.000** | Giữ |
| B004 | **720.000** | Giữ |
| B005 | **−120.000** | Giữ refund approved |
| B006 | **500.000** | Giữ bản sự kiện EV-006 được xác minh |
| B007 | **500.000** | `DUPLICATE_VERIFIED`, không tính vào KPI |
| B008 | **270.000** | Giữ |
| B009 | **100.000** | `UNMAPPED_STORE`, giữ trong ngoại lệ |

**Tổng raw:**

```text
Gross raw      = 3.600.000 VND
Discount raw   =   260.000 VND
Refund raw     =   120.000 VND
Net raw        = 3.600.000 - 260.000 - 120.000
               = 3.220.000 VND.
```

**Pivot sai (SALE-only, chỉ cửa hàng mapped, gồm cả B007):**

```text
POS = 400.000 + 250.000 + 600.000
    = 1.250.000 VND

WEB = 720.000 + 500.000 + 500.000 + 270.000
    = 1.990.000 VND

Grand = 1.250.000 + 1.990.000
      = 3.240.000 VND

Sai lệch nếu so với Plan 2.700.000:
3.240.000 - 2.700.000 = +540.000 VND
```

Show Details của ô WEB đang sai phải thể hiện tập đóng góp có **B004, B006, B007, B008**; không có **B005 (refund)** vì filter SALE, không có **B009** vì chỉ chọn cửa hàng mapped. Trên drill, `source_event_id EV-006` xuất hiện hai lần (B006/B007) dù hai `batch_row_id` khác nhau.

**Tập được chấp nhận sau kiểm tra:**

```text
POS hợp lệ = B001 + B002 + B003
            = 400.000 + 250.000 + 600.000
            = 1.250.000 VND.

WEB hợp lệ = B004 + B005 + B006 + B008
            = 720.000 - 120.000 + 500.000 + 270.000
            = 1.370.000 VND.

Tổng hợp lệ = 2.620.000 VND.

POS variance = 1.250.000 - 1.300.000 = -50.000
WEB variance = 1.370.000 - 1.400.000 = -30.000
Grand variance = 2.620.000 - 2.700.000
               = -80.000 VND.

Chênh Pivot sai so accepted = 3.240.000 - 2.620.000
                            = +620.000 VND
                            = 500.000 duplicate + 120.000 refund bị bỏ.
```

**Đối soát raw theo trạng thái:**

```text
Net raw = 3.220.000
Accepted = 2.620.000
Duplicate EV-006 = 500.000
Unmapped ST-99   = 100.000

2.620.000 + 500.000 + 100.000 = 3.220.000 VND.
```

Lưu ý: **raw 3.220.000** và **Pivot sai 3.240.000** là **hai con số khác nhau** do Pivot sai loại refund và cửa hàng chưa ánh xạ, nhưng vẫn giữ bản trùng. Việc chúng khác nhau chỉ 20.000 VND **không có nghĩa lỗi nhỏ**: các tác động **+120.000 (bỏ refund)** và **−100.000 (loại unmapped)** bù một phần cho nhau. Không chỉ so tổng cuối; phải so **loại sự kiện, bản trùng, phạm vi mapped/unmapped và từng event_id**.

**Số đơn được chấp nhận:** POS có `O-100` và `O-101` (**2**), WEB có `O-102`, `O-103`, `O-104` (**3**) → **5 đơn bán duy nhất**. B001/B002 cùng `O-100` không làm số đơn thành 6; B005 refund không tạo đơn mới.

**Điều kiện nghiệm thu:** bảng ngoại lệ được xử lý/duyệt, dữ liệu nguồn đủ, loại trùng đúng grain và có log; Pivot actual và control cùng phạm vi/as-of; Plan đúng phiên và grain; lọc trạng thái đúng; số tiền Number và dấu refund đúng; kiểm timezone; RLS/quyền export; lưu ảnh/bản đối soát trước/sau. Với Data Model/OLAP không hỗ trợ Show Details, dùng truy vấn nguồn/semantic drill-through được cấp quyền và tái tính bằng fact cùng KPI.

## 19. Những lỗi tư duy thường gặp khi truy ngược ô tổng

| Sai lầm | Vì sao gây quyết định sai | Cách làm đúng |
|---|---|---|
| Nháy đúp nhãn dòng và nghĩ đã truy giao dịch | Chỉ expand nhóm trong phân cấp | Chọn **ô giá trị** để Show Details |
| Sheet drill cộng khớp Pivot nên kết luận nguồn đúng | Cả hai dùng cùng filter/cache sai | So với **đường nguồn độc lập** và control |
| Refund không có trong drill nên cho rằng không tồn tại | Bộ lọc `SALE` đã loại refund | Kiểm trạng thái trong nguồn, hợp đồng kỳ và filter |
| Pivot refresh nhưng dữ liệu mới vẫn thiếu | Nguồn dùng range cố định, không bao gồm dòng mới | Xem Change Data Source/Table và kiểm số dòng |
| Cộng số dòng drill thành số đơn | Một đơn có nhiều line/refund | Đếm đúng khóa đơn đã hoàn tất |
| Xóa các dòng trùng `order_id` | Một đơn có nhiều sản phẩm hợp lệ | Kiểm `source_event_id`, `line_id` và grain |
| Không xử lý `source_event_id` lặp do retry | Doanh thu bị nhân | Phân biệt retry, phiên bản và giao dịch hợp lệ |
| JOIN Plan xuống từng event | Nhân Plan theo số giao dịch | Tổng hợp hai fact **cùng grain** trước khi so |
| Lấy `AVG` % chênh cửa hàng làm % tổng | Tỷ lệ có mẫu số khác | Tính lại từ tổng tử/mẫu |
| Dùng `IFERROR(...,0)` khi nguồn thiếu | Lỗi thành 0, tạo cảm giác không có giao dịch | Giữ trạng thái `MISSING/INVALID` và xử lý |
| Dùng sheet drill như tệp nguồn đã được duyệt | Cache có thể cũ/thiếu trường, bị filter | Lưu `as_of` và đối soát log nguồn |
| Không ghi filter trước khi sửa | Không tái hiện được sai lệch ban đầu | Lưu ảnh/metadata và bản chạy |
| Show Details bị giới hạn nhưng gọi kết quả là đầy đủ | OLAP/nguồn ngoài có thể giới hạn drill | Kiểm khả năng kết nối và số dòng độc lập |
| Phát hành PivotChart sai cùng Pivot | Chart kế thừa metric/filter của Pivot | Sửa nguồn/KPI rồi Refresh cả hai |

## 20. Checklist trước khi ký xác nhận một chênh lệch đã được giải thích

- [ ] KPI có công thức, trạng thái, đơn vị, thời điểm ghi nhận và phạm vi được duyệt.
- [ ] Đã biết **grain của mỗi dòng** trong fact, khóa event/đơn/line và namespace nguồn.
- [ ] Ghi rõ ô Pivot bị lệch, tháng/kênh/cửa hàng, **bộ lọc/slicer**, Plan version và thời điểm refresh.
- [ ] Đã phân biệt **Expand/Collapse** với **Show Details** từ ô giá trị.
- [ ] Sheet Show Details được gắn nhãn **bản trích xuất theo ngữ cảnh hiện hành**, không nhầm với raw/audit.
- [ ] Đã đối chiếu tổng dòng drill với ô Pivot **trong cùng ngữ cảnh**.
- [ ] Đã kiểm tra filter về **trạng thái, ngày, kênh, cửa hàng, refund và các nhóm ẩn**.
- [ ] Đã kiểm **cache, source range/Table, thời điểm Refresh** và các bước Power Query/ETL trước khi vào Pivot.
- [ ] Danh sách `event_id`/`source_event_id` được kiểm **duy nhất đúng grain**; bản gửi trùng có bằng chứng xử lý.
- [ ] Dòng hàng của cùng một đơn và sự kiện refund **không bị đếm nhầm thành đơn mới**.
- [ ] Trường tiền là Number, cùng VND/VAT, dấu âm refund và quy tắc chốt đúng.
- [ ] Có so sánh **tập sự kiện chỉ ở Pivot** và **chỉ ở nguồn kiểm toán**, không chỉ so Grand Total.
- [ ] Đã phân biệt **nguồn chưa đến** với 0 phát sinh và dòng unmapped với giao dịch không hợp lệ.
- [ ] Plan được tính từ **một phiên đã duyệt**, không lặp theo dòng event hoặc bị nhân khi JOIN.
- [ ] Chênh theo kênh và tổng **khớp bằng số chưa làm tròn**, tỷ lệ tính từ đúng Plan.
- [ ] Với Data Model/OLAP đã xác minh giới hạn drill-through, phân quyền và đường truy vấn thay thế.
- [ ] Khi sửa đã làm mới Pivot/PivotChart, đối soát **trước–sau** và kiểm lại sự kiện gây chênh.
- [ ] Sheet drill và bằng chứng chỉ chứa thông tin **được phép xem/xuất**, không tự gửi dữ liệu khách hàng nhạy cảm.
- [ ] Kết luận ghi rõ **nguyên nhân đã xác minh, sự kiện chứng minh, phần còn chưa xác minh, owner và hành động tiếp theo**.
- [ ] Có `run_id`, `source_batch_id`, `as_of`, thời điểm kiểm tra và người phê duyệt, không xóa lịch sử lỗi.

**Kết luận:** Một ô tổng PivotTable chỉ là điểm xuất phát. **Show Details** giúp xác định **những giao dịch đã đóng góp** vào giá trị hiển thị, nhưng nguyên nhân một chênh lệch kinh doanh chỉ được làm rõ khi kiểm cả **những giao dịch không xuất hiện**, quy tắc lọc, grain, phiên nguồn và số kiểm soát độc lập. Khi lần truy vết từ **ô tổng → dòng sự kiện → mã chứng từ → nguồn → điều chỉnh → đối soát** có thể tái hiện, Excel PivotTable và PivotChart trở thành công cụ giải thích quyết định đáng tin cậy thay vì chỉ là bảng tổng hợp số đẹp.
