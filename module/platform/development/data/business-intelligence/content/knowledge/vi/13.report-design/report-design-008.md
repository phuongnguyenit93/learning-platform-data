# Thiết kế phiên bản in, xuất tệp và trình bày trên thiết bị nhỏ

## 1. Một báo cáo BI, ba bối cảnh sử dụng

Một dashboard bán hàng có thể trông rõ ràng trên màn hình máy tính nhưng gặp vấn đề khi lãnh đạo **in ra giấy**, nhân viên **xuất tệp để đối soát**, hoặc quản lý cửa hàng **xem trên điện thoại**. Ví dụ, biểu đồ chỉ phân biệt bằng màu có thể mất nghĩa khi in đen trắng; tệp CSV có mã cửa hàng 0012 có thể bị Excel hiểu thành số 12; bảng mười lăm cột trên điện thoại có thể buộc người dùng thu nhỏ đến mức không đọc nổi.

Trong module **BUSINESS_INTELLIGENCE**, phần **Thiết kế báo cáo** không chỉ là chọn màu và bố cục. Báo cáo phục vụ quyết định kinh doanh phải giữ được **định nghĩa chỉ số, bộ lọc, kỳ, phiên bản dữ liệu và quyền truy cập** khi chuyển giữa Excel, Power BI, Tableau, Looker và các đầu ra in, PDF, CSV, XLSX hoặc điện thoại.

| Bối cảnh | Nhu cầu chính | Nguyên tắc thiết kế |
|---|---|---|
| **In giấy hoặc PDF cố định** | Đọc liên tục, ký duyệt, lưu hồ sơ, so sánh phiên bản | Trang có kích thước xác định, nội dung đủ ngữ cảnh, số trang, ngày chốt, không phụ thuộc tương tác. |
| **Xuất tệp CSV/XLSX** | Lọc, đối soát, tính tiếp, tích hợp hệ thống | Dữ liệu đúng grain, đúng kiểu, có metadata và quy tắc bảo mật; không đánh đồng dữ liệu chi tiết với bảng tóm tắt. |
| **Thiết bị nhỏ** | Xem nhanh tại hiện trường, tra nguyên nhân và thực hiện hành động | Bố cục thích ứng, nội dung ưu tiên, bộ lọc dễ thao tác, biểu đồ/bảng vẫn đọc được. |

Sau bài này, người học có thể lập **hợp đồng phát hành báo cáo**, thiết kế phiên bản in có thể đối soát, xác định nội dung tệp xuất, xây cách hiển thị trên màn hình nhỏ và kiểm thử tính nhất quán giữa các kênh.

## 2. Thiết kế từ một nguồn sự thật thống nhất

Trước khi điều chỉnh giao diện, hãy xác định **báo cáo đang nói về dữ liệu nào**. Không được lấy trang PDF theo số đã chốt ngày hôm qua, CSV từ nguồn đã cập nhật sáng nay rồi kết luận hai bản lệch là do công cụ vẽ biểu đồ.

Một hợp đồng phát hành tối thiểu nên gồm:

| Trường hợp đồng | Nội dung cần xác nhận |
|---|---|
| **report_id và report_version** | Tên báo cáo và phiên bản cấu trúc/logic hiển thị. |
| **metric_version** | Công thức doanh thu, số đơn, AOV, cách xử lý hoàn tiền và trạng thái đơn. |
| **grain** | Bảng tổng hợp theo vùng/cửa hàng/ngày hay danh sách từng đơn/dòng hàng. |
| **reporting_period và timezone** | Kỳ nghiệp vụ, giờ địa phương và quy tắc xác định ngày kinh doanh. |
| **data_as_of_utc** | Mốc dữ liệu được sử dụng để tạo kết quả, không phải thời điểm người dùng tải tệp. |
| **filters và scope** | Vùng, kênh, cửa hàng, trạng thái, đơn vị tiền và phạm vi quyền truy cập. |
| **data_status** | Tạm tính, đã chốt hoặc bản điều chỉnh; lý do nếu kỳ chưa hoàn tất. |
| **owner và nguồn đối soát** | Nhóm chịu trách nhiệm, bảng chuẩn và quy tắc kiểm tra tổng số. |
| **export_profile** | Bản tóm tắt để trình bày hay tệp chi tiết để xử lý tiếp; CSV/XLSX/PDF. |

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu đã kiểm tra\nFact + Dimension + phiên bản"] --> B["Semantic layer\nKPI, bộ lọc, quyền, as-of"]
    B --> C["Kết quả truy vấn nhất quán"]
    C --> D["Bản in / PDF"]
    C --> E["CSV / XLSX"]
    C --> F["Desktop / điện thoại"]
    B --> G["Nhật ký phát hành và đối soát"]
~~~

**Nguyên tắc quan trọng:** ba đầu ra có thể **khác hình thức và mức chi tiết** nhưng phải trùng các tổng KPI nếu chọn **cùng bộ lọc, cùng as-of, cùng phiên bản và cùng phạm vi quyền**. Nếu PDF chỉ hiển thị Top 3 cửa hàng, không được gọi tổng của Top 3 là tổng toàn doanh nghiệp; phải gắn nhãn “Top 3” và giữ phép đối chiếu với toàn bộ tập dữ liệu.

## 3. Ví dụ xuyên suốt: báo cáo bán hàng tháng 7

Giả sử doanh nghiệp bán hàng tại Việt Nam, ngày kinh doanh theo **Asia/Ho_Chi_Minh**, kỳ từ **01/07 đến hết 03/07/2026**. Bản phát hành được chốt từ một snapshot lúc **08:00 ngày 04/07/2026, giờ Việt Nam**. Đây là **số liệu minh họa**, không phải dữ liệu thật. Mỗi dòng dưới đây là **một đơn thanh toán hợp lệ**, không có hoàn tiền, không có đơn bị hủy và mỗi đơn thuộc đúng một cửa hàng. Doanh thu thuần đã được tính ở grain đơn, đơn vị VND.

| Ngày nghiệp vụ | Mã đơn | Khu vực | Cửa hàng | Doanh thu thuần (VND) |
|---|---|---|---|---:|
| 01/07 | O101 | Bắc | HN01 | 900.000 |
| 01/07 | O102 | Bắc | HN01 | 600.000 |
| 02/07 | O103 | Bắc | HN01 | 400.000 |
| 01/07 | O104 | Bắc | HN02 | 800.000 |
| 03/07 | O105 | Bắc | HN02 | 200.000 |
| 02/07 | O201 | Nam | SG01 | 1.200.000 |
| 03/07 | O202 | Nam | SG01 | 500.000 |

Một đơn có thể gồm nhiều dòng sản phẩm. Nhưng vì bảng mẫu đã được chuẩn hóa về **một hàng mỗi order_id**, đếm bảy dòng là bảy đơn. Nếu xuất bảng dòng sản phẩm khác grain, phải tính lại số đơn bằng khóa phân biệt và không lặp lại số tiền cấp đơn trên mỗi dòng.

### Tổng chuẩn để kiểm tra mọi phiên bản

| Phạm vi | Doanh thu thuần (VND) | Số đơn | AOV thuần (VND/đơn) |
|---|---:|---:|---:|
| Bắc — HN01 | 1.900.000 | 3 | 633.333,33 |
| Bắc — HN02 | 1.000.000 | 2 | 500.000 |
| **Bắc** | **2.900.000** | **5** | **580.000** |
| Nam — SG01 | 1.700.000 | 2 | 850.000 |
| **Nam** | **1.700.000** | **2** | **850.000** |
| **Toàn doanh nghiệp** | **4.600.000** | **7** | **657.142,86** |

Các kết quả kiểm tra: **2.900.000 + 1.700.000 = 4.600.000 VND**; số đơn **5 + 2 = 7**; AOV toàn công ty là **4.600.000 / 7 ≈ 657.142,86 VND/đơn**, không phải trung bình đơn giản của AOV Bắc và Nam. Tỷ trọng doanh thu Bắc là **63,04%**, Nam **36,96%**, trước khi làm tròn tổng đúng 100%.

Theo ngày nghiệp vụ: **01/07 = 2.300.000 VND, 3 đơn**; **02/07 = 1.600.000 VND, 2 đơn**; **03/07 = 700.000 VND, 2 đơn**. Cộng ba ngày ra **4.600.000 VND và 7 đơn**. Những con số này sẽ được dùng để kiểm thử bản in, bản xuất và giao diện điện thoại.

## 4. Thiết kế phiên bản in: điều gì còn lại khi không thể tương tác?

Khi báo cáo in ra, người đọc không thể rê chuột xem tooltip, đổi bộ lọc, mở cấp dưới hay nhấn vào chú giải. Vì vậy **mọi thông tin thiết yếu phải có mặt trên trang**, không chỉ tồn tại trong trạng thái tương tác của dashboard.

### 4.1. Chọn khổ giấy và mục đích của bản in

| Thành phần | Gợi ý thiết kế | Lý do |
|---|---|---|
| **Khổ giấy** | A4 dọc cho bản tóm tắt; A4 ngang cho bảng nhiều cột. Có thể dùng Letter khi tổ chức yêu cầu. | Khớp thực tế in của người nhận, tránh tự động thu nhỏ. |
| **Lề và vùng an toàn** | Chừa lề đủ cho máy in, đóng gáy và số trang; xác minh bằng bản in thử. | Máy in có thể không in sát mép như màn hình. |
| **Tiêu đề** | Tên báo cáo, kỳ, phạm vi vùng/cửa hàng, đơn vị tiền. | Bản giấy phải tự giải thích khi tách khỏi hệ thống. |
| **KPI đầu trang** | 3–5 KPI trọng yếu cùng đơn vị, mức so sánh và trạng thái dữ liệu. | Đáp ứng nhu cầu đọc nhanh của lãnh đạo. |
| **Bảng / biểu đồ** | Đặt nhãn trực tiếp, chú giải rõ ràng, trục bắt đầu hợp lý và chú thích nguồn. | Khi in đen trắng vẫn hiểu được. |
| **Chân trang** | Mã báo cáo, as-of, phiên bản, nguồn, người chịu trách nhiệm, số trang. | Hỗ trợ đối soát và kiểm toán. |
| **Dữ liệu nhạy cảm** | Chỉ đưa chi tiết được phép công bố, có nhãn phân loại khi cần. | Giấy có thể bị chuyển tiếp hoặc thất lạc. |

**Khổ giấy không phải tỷ lệ màn hình.** Một trang báo cáo 16:9 đưa thẳng vào A4 thường tạo chữ quá nhỏ hoặc dư khoảng trắng. Nên xây bố cục riêng cho in thay vì chỉ dùng chức năng “Print screen” của dashboard.

### 4.2. Phác thảo bản tóm tắt A4 dọc

~~~text
┌────────────────────────────────────────────────────┐
│ BÁO CÁO BÁN HÀNG | 01–03/07/2026                   │
│ Phạm vi: Toàn doanh nghiệp | Tiền: VND             │
│ Trạng thái: Đã chốt | As-of: 04/07/2026 08:00 ICT  │
├────────────────────────────────────────────────────┤
│  DOANH THU THUẦN         SỐ ĐƠN           AOV       │
│  4.600.000 VND           7                657.143   │
├────────────────────────────────────────────────────┤
│ DOANH THU THEO KHU VỰC                            │
│ Bắc  █████████████████████ 2.900.000 (63,04%)       │
│ Nam  ████████████          1.700.000 (36,96%)       │
├────────────────────────────────────────────────────┤
│ Khu vực      Doanh thu       Số đơn       AOV       │
│ Bắc          2.900.000       5            580.000   │
│ Nam          1.700.000       2            850.000   │
│ Tổng         4.600.000       7            657.143   │
├────────────────────────────────────────────────────┤
│ Nguồn: mart_sales_order | KPI v1 | Báo cáo RD-008   │
│ Trang 1/1 | Nội bộ                                │
└────────────────────────────────────────────────────┘
~~~

Phác thảo này cho biết **thứ tự nội dung**, không cố định chiều rộng cột thực tế. Khi dàn trang, cần xem bản in ở kích thước thật. Số AOV hiển thị làm tròn đến VND để đọc nhanh; bản xuất dữ liệu có thể giữ phần thập phân theo quy tắc tính toán, và không được dùng số AOV đã làm tròn để đối soát tổng tiền.

### 4.3. Trình bày số liệu không phụ thuộc màu sắc

- Dùng **nhãn trực tiếp** như “Bắc — 2.900.000 (63,04%)” thay vì chỉ dùng hai màu.
- Ưu tiên cột/thanh cho so sánh; nếu dùng biểu đồ tròn, vẫn ghi phần trăm và tên vùng bên cạnh.
- Giữ thứ tự nhất quán giữa bảng và biểu đồ, đồng thời ghi rõ thang đo; không cắt trục cột một cách gây hiểu nhầm.
- Hạn chế nền đậm toàn trang, họa tiết và hiệu ứng; kiểm tra tương phản trong bản **đen trắng** và bản photocopy.
- Nếu doanh thu hiển thị “triệu VND” trong biểu đồ, phải ghi đơn vị ngay trên biểu đồ; không trộn 2,9 triệu với 2.900.000 VND thiếu nhãn.

## 5. Phân trang PDF và xử lý báo cáo nhiều trang

Với tài liệu dài, các lỗi hay gặp là một hàng bị cắt ngang, tiêu đề cột chỉ có ở trang đầu, tổng nhóm nằm ở trang khác, hoặc biểu đồ quá cao khiến trang sau có khoảng trắng lớn.

### Quy tắc phân trang

1. **Lặp lại tiêu đề bảng** trên mỗi trang có dòng dữ liệu khi công cụ xuất hỗ trợ.
2. **Tránh chia một hàng bảng hoặc khối KPI** giữa hai trang. Với một nhóm gồm nhiều hàng, cân nhắc đánh dấu đầu nhóm và lặp khóa nhóm để người đọc không mất ngữ cảnh.
3. **Đặt tổng nhóm đúng vị trí** và nhãn rõ “Tổng khu vực” hay “Tổng toàn công ty”; nếu cần chuyển trang, nhắc lại tiêu đề nhóm.
4. **Gắn mã bản phát hành và số trang**; ví dụ Trang 2/5 để phát hiện thiếu trang sau khi in.
5. **Giữ chú thích và nguồn biểu đồ** gần chính biểu đồ, tránh ghi nguồn ở một trang khác.
6. **Định nghĩa chính sách trang trống**: một báo cáo không phát sinh đơn nên in “Không có giao dịch hợp lệ trong kỳ”, không in bảng trống khiến người dùng nghĩ lỗi tải dữ liệu.
7. **Không tự động giảm cỡ chữ quá mức** để ép 20 cột vào một trang; nên chọn khổ ngang, chia bảng thành phần hoặc chuyển chi tiết sang phụ lục.

Với HTML xuất qua công cụ có hỗ trợ CSS cho in, có thể bắt đầu từ quy tắc minh họa:

~~~css
@media print {
  @page {
    size: A4 portrait;
    margin: 14mm;
  }
  .screen-only { display: none !important; }
  .print-only { display: block !important; }
  table { width: 100%; border-collapse: collapse; }
  thead { display: table-header-group; }
  tr, .kpi-card, figure { break-inside: avoid; }
  .report-footer { font-size: 9pt; }
}
~~~

**Lưu ý:** thuộc tính `@page`, `break-inside`, việc lặp `thead` và đánh số trang **khác nhau giữa trình duyệt, thư viện xuất PDF và công cụ BI**; phải thử trên engine thực tế. Ví dụ CSS là điểm bắt đầu, không phải bảo đảm sẽ hoạt động y hệt trong mọi công cụ. Nội dung bảo mật, footer và số trang có thể cần được tạo bằng template PDF chuyên dụng.

### Khi xuất biểu đồ

Ưu tiên định dạng/vector phù hợp để chữ và đường nét rõ khi phóng to, hoặc ảnh raster đủ chất lượng cho kích thước in đã chọn. Bảo đảm font tiếng Việt hiển thị đúng dấu và được nhúng hoặc thay thế theo giấy phép/phần mềm có sẵn; không dựa vào font chỉ tồn tại trên máy người thiết kế. Thử mở PDF trên môi trường khác để kiểm tra nhảy dòng, tràn nhãn và thay font.

## 6. Xuất tệp: quyết định grain, định dạng và ý nghĩa của từng cột

Nút “Export” có thể đại diện cho ít nhất ba sản phẩm khác nhau:

| Loại tệp | Mục đích | Nội dung đề xuất |
|---|---|---|
| **PDF bản trình bày** | Chia sẻ/đọc/lưu phiên bản đã chốt | KPI, biểu đồ, bảng tổng hợp, nhãn nguồn, kỳ và as-of. |
| **XLSX phục vụ đối soát** | Người dùng lọc, kiểm tra công thức, lập PivotTable | Sheet README/Metadata, bảng chi tiết ở đúng grain, bảng tổng hợp/KPI có nhãn, định dạng kiểu rõ. |
| **CSV dữ liệu trao đổi** | Tích hợp hệ thống hoặc mở trong bảng tính | Một bảng phẳng, header chuẩn, quy ước encoding, phân cách, ngày giờ, NULL và kiểu dữ liệu được công bố. |

**CSV không chứa kiểu dữ liệu, nhiều sheet, công thức và style** như XLSX. Khi mở CSV bằng Excel hoặc công cụ khác, kiểu được suy đoán từ văn bản; vì vậy mã `0012`, ngày `03/07/2026` hoặc tiền có dấu chấm ngăn hàng nghìn có thể bị biến đổi ngoài ý muốn. Với dữ liệu cần giữ khóa định danh, hãy cung cấp **schema/README** và cân nhắc XLSX với kiểu text được thiết lập rõ ràng.

### 6.1. Tệp CSV ở grain một đơn

Ví dụ xuất đúng bảy đơn hàng đã sử dụng trong mục 3:

~~~csv
business_date,order_id,region_code,store_id,net_amount_vnd
2026-07-01,O101,BAC,HN01,900000
2026-07-01,O102,BAC,HN01,600000
2026-07-02,O103,BAC,HN01,400000
2026-07-01,O104,BAC,HN02,800000
2026-07-03,O105,BAC,HN02,200000
2026-07-02,O201,NAM,SG01,1200000
2026-07-03,O202,NAM,SG01,500000
~~~

Hợp đồng tệp minh họa: UTF-8, header một dòng, dấu phẩy là ký tự phân cách, các ngày ở định dạng ISO `YYYY-MM-DD`, tiền là **số nguyên VND không có dấu ngăn hàng nghìn**, khóa đơn/cửa hàng là **text**, thiếu dữ liệu có quy ước rõ ràng. Cần ghi riêng **thông tin xuất** như `report_id`, `as_of`, kỳ, filter, phiên bản KPI và đơn vị tiền (ví dụ trong một tệp metadata đi kèm hoặc manifest); không thêm dòng “Tổng cộng” vào cuối CSV mà hệ thống khác sẽ coi nhầm là một giao dịch.

Với text chứa dấu phẩy, dấu nháy kép hoặc xuống dòng, phải **tuân thủ quy tắc escape của CSV** (bao bằng nháy kép và nhân đôi nháy kép nội bộ theo quy ước CSV đang dùng). Không dựng CSV bằng cách nối chuỗi ngây thơ. Nếu tệp được mở trong phần mềm bảng tính có đặc thù về dấu phân cách/locale, cần thử với môi trường người nhận thay vì tự giả định mọi nơi nhận cùng cấu hình.

### 6.2. Thiết kế tệp XLSX dùng để đối soát

Một workbook nhiều sheet có thể gồm:

| Sheet | Nội dung |
|---|---|
| **README** | Mục đích, grain, phạm vi, as-of, timezone, trạng thái dữ liệu, version, từ điển trường và cách đọc. |
| **Orders** | Bảy dòng đơn với `order_id` giữ dạng text, ngày là date, doanh thu là number và định dạng hiển thị VND. |
| **Summary** | Doanh thu/số đơn/AOV theo khu vực và tổng công ty, có công thức hoặc giá trị đã kiểm chứng. |
| **Checks** | Tổng dòng, số khóa đơn duy nhất, số tiền; đối soát Summary với Orders và cảnh báo khi không khớp. |

Không nên chỉ dùng sheet đẹp với các ô gộp làm nguồn cho một quy trình tự động. **Sheet dữ liệu chi tiết cần dạng bảng phẳng**, có header ổn định và cột kiểu đúng. Nếu có công thức trong Summary, chỉ rõ công thức tính từ Orders hay chỉ là giá trị tĩnh được xuất tại as-of; khi người dùng thay đổi dữ liệu, số Summary có thể thay đổi hoặc **không** thay đổi tùy thiết kế.

**Phần trăm và trung bình không được cộng trực tiếp.** Bảng Summary phải tính lại AOV theo `SUM(revenue) / COUNT(DISTINCT order_id)` cùng phạm vi. Nếu hệ thống đưa sẵn `AOV = 657.142,86`, không nên lấy trung bình các AOV cửa hàng để khớp “tổng công ty”.

## 7. Bảo mật và độ tin cậy khi xuất dữ liệu

Một dashboard có row-level security (RLS) không có nghĩa tệp đã tải về vẫn được bảo vệ bằng cùng cơ chế. Sau khi xuất, tệp có thể được chuyển tiếp hoặc lưu ở nơi khác. Vì vậy cần áp dụng quyền **ngay tại truy vấn/tạo tệp**, không chỉ ẩn nút xuất trong giao diện.

### Kiểm soát thực tế

- **Cấp quyền theo vai trò và phạm vi dữ liệu:** quản lý Bắc có thể chỉ được xuất đơn của Bắc; việc chỉnh URL, bộ lọc hoặc tham số yêu cầu không được mở quyền Nam.
- **Tối thiểu hóa dữ liệu:** nếu báo cáo chỉ cần tổng doanh thu theo vùng, không tự xuất thông tin khách hàng, địa chỉ, số điện thoại hoặc chi tiết giao dịch.
- **Bản ghi kiểm toán:** lưu ai xuất, xuất khi nào, bộ lọc, định dạng, lượng dòng, as-of, phiên bản và trạng thái chốt theo chính sách tổ chức.
- **Quy tắc lưu và chia sẻ:** nhãn bảo mật, thời hạn lưu, vị trí tải, quyền truy cập liên kết và cách thu hồi trong khả năng của hệ thống. Không gửi tệp nhạy cảm qua kênh không được phê duyệt.
- **Quản lý xuất lớn:** giới hạn quy mô, phân trang/khối hợp lý, báo rõ xuất đủ hay bị cắt; không âm thầm xuất 10.000 dòng đầu rồi đặt tên “Toàn bộ”.
- **An toàn CSV/formula injection:** dữ liệu text không tin cậy bắt đầu bằng ký tự như `=`, `+`, `-`, `@` hoặc có ký tự điều khiển có thể bị ứng dụng bảng tính hiểu thành công thức.

Với **CSV dành để mở trực tiếp trong phần mềm bảng tính**, cần áp dụng quy tắc vô hiệu hóa công thức cho **trường text không tin cậy**, đồng thời kiểm thử cách Excel và các ứng dụng đích diễn giải. Một biện pháp thường được cân nhắc là đặt tiền tố dấu nháy đơn cho giá trị có nguy cơ, nhưng nó **thay đổi dữ liệu thực trong tệp** và không phải giải pháp trung lập cho tích hợp máy–máy. Vì thế nên phân biệt rõ hai profile: **CSV trao đổi dữ liệu thuần** theo hợp đồng và **CSV an toàn để mở trong bảng tính** theo chính sách của tổ chức. Với XLSX, ghi trường không tin cậy dưới dạng **kiểu text**, không đưa giá trị nguồn vào công thức hoặc liên kết động.

Ví dụ tên cửa hàng trong dữ liệu nguồn chứa `=1+1` phải được xem là **văn bản người dùng nhập**, không được để phần mềm xuất biến nó thành ô công thức tính ra 2. Vấn đề này đặc biệt quan trọng với các cột tên khách, ghi chú, mã ngoài hệ thống và các trường tự do.

## 8. Thiết kế cho thiết bị nhỏ: thay đổi bố cục, không làm mất thông tin cốt lõi

Màn hình điện thoại có ít không gian ngang và thường được xem khi người quản lý đang di chuyển. **Responsive design** không đơn giản là thu toàn bộ dashboard từ màn hình rộng xuống 30% kích thước; cần sắp xếp lại theo mức quan trọng và mục đích sử dụng.

### 8.1. Ưu tiên nội dung theo luồng quyết định

Một thứ tự phù hợp cho báo cáo ví dụ:

1. **Tiêu đề ngắn + kỳ + trạng thái dữ liệu**; hiển thị mốc as-of trong phần mở rộng hoặc dòng phụ rõ ràng.
2. **KPI chính**: doanh thu thuần, số đơn, AOV, mỗi KPI có nhãn và đơn vị.
3. **So sánh theo khu vực**: biểu đồ thanh xếp dọc với tên và giá trị trực tiếp.
4. **Bộ lọc thiết yếu**: kỳ, vùng, cửa hàng; các bộ lọc ít dùng đặt trong ngăn mở riêng.
5. **Chi tiết có thể mở**: danh sách cửa hàng/đơn và nút chuyển sang trang chi tiết.

~~~text
┌─────────────────────────────┐
│ BÁN HÀNG | 01–03/07         │
│ Đã chốt • Xem as-of        │
├─────────────────────────────┤
│ Doanh thu thuần             │
│ 4.600.000 VND               │
├──────────────┬──────────────┤
│ Số đơn       │ AOV          │
│ 7            │ 657.143 VND  │
├─────────────────────────────┤
│ [Kỳ ▼] [Vùng ▼] [Lọc thêm]  │
├─────────────────────────────┤
│ Bắc    2.900.000  63,04%    │
│ ████████████████████        │
│ Nam    1.700.000  36,96%    │
│ ████████████                │
├─────────────────────────────┤
│ Xem cửa hàng                │
│ HN01  1.900.000       [>]   │
│ HN02  1.000.000       [>]   │
│ SG01  1.700.000       [>]   │
└─────────────────────────────┘
~~~

Ở đây “Xem cửa hàng” là cách **drill-through**: khi người dùng chọn HN01, trang chi tiết cần giữ kỳ 01–03/07 và phạm vi HN01, hoặc cho biết rõ bộ lọc nào đã thay đổi. Kết quả không được âm thầm chuyển sang “mọi kỳ” khi mở chi tiết.

### 8.2. Bảng nhiều cột trên điện thoại

| Phương án | Khi nên dùng | Nhược điểm/cần kiểm tra |
|---|---|---|
| **Thẻ theo đối tượng** | Danh sách cửa hàng hoặc đơn có 3–5 thông tin chính | Khó so sánh chính xác nhiều dòng; cần sắp xếp và lọc rõ. |
| **Bảng cuộn ngang** | Người dùng cần giữ cấu trúc bảng chi tiết | Có thể bỏ lỡ cột ngoài màn hình; nên cố định cột định danh khi công cụ hỗ trợ. |
| **Ẩn bớt cột ít quan trọng** | Xem nhanh KPI chính, vẫn mở được chi tiết | Không được ẩn thông tin ảnh hưởng cách diễn giải chỉ số, như đơn vị/kỳ. |
| **Chuyển bảng sang biểu đồ** | So sánh ít nhóm có trật tự rõ | Biểu đồ không thay thế được mọi số liệu cần đối soát. |

Không nên biến một bảng 12 cột thành hình ảnh bé không thể phóng hợp lý. Khi cần đối soát từng đơn, một trang chi tiết hoặc tệp XLSX có thể phù hợp hơn; giao diện điện thoại nên đưa người dùng tới đó mà không làm sai ngữ cảnh.

### 8.3. Trải nghiệm thao tác và khả năng truy cập

- Vùng chạm đủ lớn và đủ khoảng cách để không bấm nhầm, nhất là nút lọc/xuất; kiểm thử với thiết bị thật thay vì chỉ trình giả lập.
- Chữ và số rõ ở cỡ đọc thường; tránh dùng màu đơn độc để thể hiện tăng/giảm hoặc đạt/chưa đạt.
- Bộ lọc có nhãn dễ hiểu, cho thấy **đang áp dụng gì**; có đường xóa lọc hoặc về mặc định rõ ràng.
- Giữ trạng thái tải dữ liệu: đang tải, lỗi, rỗng thật và **không có quyền** phải khác nhau; không hiển thị 0 doanh thu nếu truy vấn thất bại.
- Hỗ trợ xoay màn hình, phóng chữ, chế độ tối nếu có, trình đọc màn hình và điều hướng bàn phím cho giao diện web.
- Biểu đồ trên màn hình nhỏ cần nhãn và chú giải ngắn; nếu các nhãn dài chồng nhau, chuyển sang danh sách/thanh ngang hoặc bảng.

**Thiết kế mobile-first không có nghĩa bỏ desktop.** Cả hai cùng dùng semantic layer; desktop thuận lợi khi so nhiều biểu đồ, còn mobile ưu tiên câu trả lời nhanh và khả năng chuyển vào chi tiết.

## 9. Quy tắc kỹ thuật và ví dụ bố cục thích ứng

Nếu xây báo cáo web tùy biến, có thể dùng lưới một cột ở màn hình hẹp, chuyển thành nhiều cột khi đủ rộng. Đây là **ví dụ CSS độc lập với một framework**:

~~~css
.report-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
}
.kpi-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
}
.data-table-wrap {
  overflow-x: auto;
}
@media (min-width: 720px) {
  .report-layout {
    grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
  }
  .kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
~~~

Ngưỡng **720 px chỉ là ví dụ**: hãy chọn breakpoint theo nội dung thực, chiều dài nhãn tiếng Việt, mức thu phóng và cấu trúc thiết bị, không chỉ dựa vào tên “tablet/mobile”. Với bảng, `overflow-x: auto` cho phép cuộn ngang; trong bản thật cần báo hiệu có cột nằm ngoài màn hình và không để thao tác cuộn gây mất quyền truy cập nút quan trọng.

Khi công cụ BI hỗ trợ bố cục điện thoại riêng, nên **thiết kế và kiểm thử bố cục đó** thay vì giả định trang desktop tự chuyển hợp lý. Tính năng cụ thể của Power BI, Tableau hoặc Looker có thể thay đổi theo phiên bản và chế độ triển khai; áp dụng nguyên tắc UX tương ứng với khả năng thực tế.

## 10. Quy tắc triển khai trên Excel, Power BI, Tableau và Looker

| Công cụ | Thiết kế cho in/xuất | Thiết kế cho thiết bị nhỏ |
|---|---|---|
| **Excel / Power Query** | Sheet Summary để in theo vùng in và thiết lập trang; sheet Orders chuẩn kiểu để đối soát; xuất XLSX hoặc PDF theo nhu cầu. | Xem bằng ứng dụng di động với các bảng ngắn, thông tin trọng yếu đặt trước; không giả định workbook phức tạp sẽ sử dụng tốt trên điện thoại. |
| **Power BI** | Xác định đường xuất dữ liệu/Excel/PDF theo tính năng và quyền hiện có; với tài liệu nhiều trang có cấu trúc cố định, cân nhắc báo cáo dạng phân trang. | Thiết kế bố cục cho điện thoại nếu chế độ xuất bản hỗ trợ; kiểm tra filter context, số biểu đồ và thời gian tải. |
| **Tableau** | Kiểm tra thiết lập kích thước trang/dashboard, cách xuất PDF/hình/tệp dữ liệu và phạm vi bộ lọc tại thời điểm xuất. | Dùng thiết kế theo kích thước thiết bị nếu môi trường hỗ trợ; ưu tiên biểu đồ, nhãn và tương tác đọc được. |
| **Looker** | Xác định báo cáo tóm tắt, bảng dữ liệu được phép tải và giới hạn dung lượng của hình thức chia sẻ; lưu ngữ cảnh as-of. | Tối ưu dashboard cho không gian nhỏ và kiểm tra trong trình duyệt/ứng dụng đích; không phụ thuộc tooltip chứa thông tin cốt lõi. |

Những thao tác cụ thể phụ thuộc phiên bản sản phẩm, license, quyền quản trị, chế độ kết nối và khả năng xuất của từng nền tảng. Trước khi viết hướng dẫn thao tác cho nhân viên, đội BI nên xác minh tính năng trong **môi trường tổ chức đang sử dụng** thay vì mặc định mọi chế độ đều giống nhau.

### Một quy trình phát hành hợp lý

~~~mermaid
flowchart TD
    A["Chốt KPI, grain và phạm vi"] --> B["Tạo dataset theo phiên bản/as-of"]
    B --> C["Kiểm tra số liệu với nguồn chuẩn"]
    C --> D{"Đạt ngưỡng chất lượng?"}
    D -->|Có| E["Tạo bản desktop + mobile + in/PDF + export"]
    D -->|Không| F["Đánh dấu tạm tính hoặc chặn phát hành"]
    E --> G["Kiểm thử hiển thị, quyền và đối soát"]
    G --> H{"Tất cả đầu ra khớp?"}
    H -->|Có| I["Phát hành, lưu phiên bản và nhật ký"]
    H -->|Không| J["Sửa bố cục/truy vấn, đối chiếu lại"]
    J --> G
~~~

Trong quy trình này, **chất lượng dữ liệu được kiểm trước**, **tính nhất quán của đầu ra được kiểm sau**. Không sửa tổng tiền thủ công trong PDF cho “khớp trang đẹp”: mọi chỉnh sửa phải đi về nguồn dữ liệu hoặc quy tắc tính đã duyệt, rồi sinh lại các bản.

## 11. Kiểm thử chéo ba định dạng trước khi phát hành

Một bộ kiểm thử có thể dùng như tiêu chí nghiệm thu:

| Nhóm kiểm thử | Kịch bản cụ thể | Kết quả mong đợi |
|---|---|---|
| **Tổng KPI** | In, XLSX, CSV và mobile cùng kỳ/as-of/filter | Doanh thu **4.600.000**, **7 đơn**, AOV tính lại từ 4.600.000/7. |
| **Lọc phạm vi** | Chỉ chọn Bắc | **2.900.000 VND, 5 đơn** trên mọi kênh; không lẫn Nam. |
| **Bản in** | In A4 dọc, A4 ngang, đen trắng, PDF trên máy khác | Không tràn trang, chữ đủ đọc, font tiếng Việt đúng, tiêu đề/chú thích/số trang đầy đủ. |
| **Bảng dài** | Xuất nhiều trang | Header cột lặp phù hợp, không cắt hàng, tổng nhóm không bị mất. |
| **Kiểu CSV/XLSX** | Mã `0012`, ngày ISO, tiền, dấu tiếng Việt, chuỗi có dấu phẩy/nháy | Giữ định danh, kiểu và giá trị; CSV tuân thủ escape, XLSX có kiểu cột đúng. |
| **An toàn xuất** | Trường tên ghi `=1+1`, người dùng chỉ có quyền xem Bắc | Không thực thi công thức nguồn; không xuất dữ liệu Nam hoặc thông tin ngoài quyền. |
| **Giới hạn dòng** | Báo cáo vượt ngưỡng xuất | Thông báo giới hạn hoặc cơ chế xuất đúng phạm vi; không âm thầm cắt mà ghi “đầy đủ”. |
| **Trống và lỗi** | Không có đơn, lỗi nạp dữ liệu, thiếu quyền | Ba trạng thái được phân biệt; không dùng `0` để che lỗi. |
| **Màn hình nhỏ** | Thử chiều rộng khoảng 320, 375, 768 px và thiết bị thực | Không tràn ngang trang ngoài phần bảng cho phép; thao tác lọc/drill dễ dùng. |
| **Khả năng truy cập** | Tắt màu, tăng cỡ chữ, dùng bàn phím/trình đọc màn hình | Có nhãn rõ, nội dung cốt lõi không phụ thuộc màu hoặc hover. |
| **Version và as-of** | Cùng kỳ nhưng dữ liệu được điều chỉnh sau chốt | Người dùng biết đang xem bản nào; có lịch sử bản cũ nếu chính sách yêu cầu. |
| **Tái tạo và đối soát** | Tải lại cùng report_version/metric_version/data_as_of | Có thể giải thích hoặc tái tạo số tiền, số đơn bằng nguồn và snapshot tương ứng. |

Không chỉ kiểm tra “file tải thành công”. Tệp có thể mở được nhưng sai bộ lọc, trùng dòng, mất dấu tiếng Việt hoặc tiết lộ trường không được phép. Cần ghi bằng chứng test: phiên bản, môi trường, thiết bị/engine, bộ lọc, tổng KPI và người duyệt.

## 12. Bài tập thực hành

Dùng đúng **7 đơn hàng** của mục 3, cùng quy tắc doanh thu, ngày kinh doanh và bản chốt. Đội BI cần tạo ba đầu ra: **PDF 1 trang A4 dọc** cho lãnh đạo, **CSV ở grain một đơn** cho đối soát, và **dashboard điện thoại** cho quản lý khu vực. Không thay đổi hoặc thêm giao dịch.

**Yêu cầu:**

1. Xác định ba KPI chính trên bản in và số liệu của từng KPI. Phải ghi những thông tin nào để trang in vẫn hiểu được khi tách khỏi dashboard?
2. Với bảng in theo khu vực, tính doanh thu/số đơn của Bắc và Nam, tỷ trọng doanh thu từng vùng. Vì sao AOV toàn công ty không bằng trung bình đơn giản AOV hai vùng?
3. CSV chi tiết phải có bao nhiêu dòng dữ liệu, grain gì, và tối thiểu những cột nào để đối soát doanh thu theo vùng/ngày? Có nên thêm dòng “Tổng cộng” vào CSV máy–máy không?
4. Một cửa hàng có mã **0012**, và một cột ghi chú do người dùng nhập chứa **`=1+1`**. Nêu cách tránh mất mã số 0 đầu và tránh công thức bị thực thi khi mở file.
5. Vẽ luồng giao diện trên điện thoại từ KPI tổng đến một cửa hàng; nêu hai điều cần giữ khi người dùng drill sang danh sách đơn.
6. Giả sử PDF và mobile hiển thị doanh thu **4.600.000 VND**, nhưng CSV chỉ có **6 đơn** và tổng **4.100.000 VND**. Hãy tính chênh lệch và nêu quy trình điều tra trước khi phát hành.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | Doanh thu thuần **4.600.000 VND**, **7 đơn**, AOV **657.142,86 VND/đơn** (có thể hiển thị 657.143). Bản in ghi kỳ 01–03/07/2026, vùng/toàn công ty, VND, as-of 04/07/2026 08:00 giờ Việt Nam, trạng thái đã chốt, nguồn/phiên bản và số trang. |
| 2 | Bắc **2.900.000 VND / 5 đơn / 63,04%**, Nam **1.700.000 VND / 2 đơn / 36,96%**. AOV chung là **4.600.000/7**, không phải `(580.000 + 850.000)/2 = 715.000`; các vùng có số đơn khác nhau. |
| 3 | **7 dòng dữ liệu**, grain **một order_id đã thanh toán**. Tối thiểu: business_date, order_id, region_code, store_id, net_amount_vnd; kèm hợp đồng tệp và metadata as-of/kỳ. Không thêm dòng “Tổng cộng” vào CSV tích hợp vì có thể bị xử lý như đơn thật. |
| 4 | Giữ **0012** ở kiểu text trong XLSX và schema import CSV; không để Excel tự ép thành số. Với trường do người dùng nhập như `=1+1`, xử lý theo chính sách export an toàn: kiểu text trong XLSX, quy tắc vô hiệu hóa công thức khi tạo CSV để mở bằng bảng tính, không làm biến đổi ngầm profile dữ liệu thuần. |
| 5 | KPI tổng → chọn vùng → danh sách cửa hàng → chọn cửa hàng → bảng đơn. Phải giữ **kỳ và bộ lọc vùng/cửa hàng**, cùng phạm vi quyền và as-of khi xem chi tiết. |
| 6 | Chênh doanh thu **500.000 VND**, thiếu **1 đơn** so với 7 đơn. Đối chiếu danh sách `order_id`, bộ lọc, phân trang/giới hạn dòng, quyền, trạng thái, as-of và version; xác nhận nguồn/cấu hình xuất rồi **tạo lại tệp**, không tự sửa tay giá trị tổng. |

Nếu bảng CSV có đủ các dòng nhưng vẫn sai tổng, cần kiểm tra **kiểu số, đơn vị tiền, dấu phân cách, trùng khóa và chuyển đổi locale**. Nếu bản PDF chỉ trình bày Top N, phải ghi rõ bản đó là tập con thay vì kỳ vọng tổng riêng Top N bằng tổng của file đầy đủ.

## 13. Ghi nhớ

Thiết kế báo cáo tốt không kết thúc ở màn hình desktop. **Bản in** cần trang cố định, nhãn tự giải thích và dấu phiên bản; **tệp xuất** cần grain, kiểu dữ liệu, metadata, bảo mật và khả năng đối soát; **thiết bị nhỏ** cần ưu tiên thông tin, bố cục linh hoạt và thao tác rõ ràng. Khi cả ba đều dựa trên một định nghĩa KPI và cùng phạm vi dữ liệu, Excel, Power BI, Tableau hoặc Looker sẽ hỗ trợ người dùng đọc, chia sẻ và kiểm tra kết quả mà không làm đổi ý nghĩa của chỉ số kinh doanh.
