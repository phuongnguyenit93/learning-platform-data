# Rà soát liên kết ngoài, vùng đặt tên và nguồn dữ liệu không còn cập nhật

Một báo cáo Excel có thể mở bình thường, không có ô lỗi và vẫn đưa ra **quyết định sai**. Nguyên nhân đôi khi không nằm ở phép SUM, mà ở **nguồn thực tế của phép SUM**: một công thức vẫn đọc workbook kế hoạch cũ; vùng đặt tên không bao gồm dòng mới; Power Query đã lấy dữ liệu tuần trước; hoặc PivotTable hiển thị cache của lần refresh trước. Những lỗi này đặc biệt nguy hiểm vì số liệu thường **trông hợp lý**.

Bài học thuộc chương **Kiểm toán bảng tính** của mô-đun **BUSINESS_INTELLIGENCE**. Trong công việc xây dựng báo cáo hỗ trợ quyết định kinh doanh, người phân tích phải kiểm chứng không chỉ **công thức tính gì** mà còn **công thức lấy dữ liệu từ đâu, phiên bản nào, có đủ kỳ hay không và lần cập nhật cuối có thành công không**. Những nguyên tắc ở đây áp dụng cho Excel và có thể chuyển sang Power BI, Tableau hoặc Looker khi nguồn là workbook, tệp, truy vấn hay mô hình dữ liệu được làm mới định kỳ.

Sau bài học, người học có thể:

1. Phân loại liên kết ngoài giữa workbook, **defined names (vùng/tên đã đặt)**, truy vấn/connection và Pivot cache.
2. Lập danh mục phụ thuộc, xác định **nguồn và phiên bản có thẩm quyền**, phát hiện liên kết lỗi hoặc vẫn hoạt động nhưng đã lỗi thời.
3. Kiểm tra Name Manager, phạm vi tên, vùng tham chiếu, liên kết ẩn trong công thức, biểu đồ và quy tắc hiển thị.
4. Xác minh **thời điểm làm mới**, **mốc dữ liệu được bao phủ** và tình trạng chất lượng của Power Query/PivotTable.
5. Đo tác động lên KPI, sửa có kiểm soát, đối soát kết quả trước/sau và lưu bằng chứng kiểm toán.

## 1. Bốn loại phụ thuộc dễ bị bỏ sót

Trong Excel, không phải mọi đường đi tới dữ liệu bên ngoài đều xuất hiện trong cùng một cửa sổ quản lý.

| Loại phụ thuộc | Ví dụ | Nơi cần kiểm tra | Rủi ro chính |
|---|---|---|---|
| **Liên kết công thức ngoài workbook** | Công thức đọc ô trong tệp kế hoạch khác | **Data → Workbook Links** hoặc **Edit Links** tùy phiên bản; tìm công thức | Tệp cũ vẫn tồn tại nên trả số cũ |
| **Defined names** | Tên **ApprovedTarget** tham chiếu dải ô của workbook khác | **Formulas → Name Manager**; tên cấp workbook/sheet | Tên trỏ sai phiên bản, sai vùng hoặc xung đột scope |
| **Dữ liệu từ kết nối/truy vấn** | Power Query lấy CSV, folder, database, SharePoint hoặc API | **Data → Queries & Connections**, nguồn trong Power Query, thuộc tính connection | Refresh thất bại nhưng bảng vẫn giữ lần tải cũ |
| **Bộ nhớ đệm/bảng tổng hợp** | PivotTable từ Table, connection hoặc Data Model | Nguồn Pivot, cache, slicer, trạng thái refresh | Raw đã đổi nhưng Pivot/biểu đồ vẫn cho tổng cũ |

Ngoài ra cần xét **biểu đồ thường, PivotChart, Data Validation, Conditional Formatting, macro, bảng tính ẩn, nguồn Data Model** hoặc công thức **INDIRECT**; chúng có thể phụ thuộc vào tên/đường dẫn mà danh sách Workbook Links không cho thấy đầy đủ.

**Phân biệt:**

- **Hyperlink** dẫn người dùng mở trang web hoặc tệp thường không phải công thức lấy số cho KPI.
- **External workbook formula** lấy giá trị từ workbook khác.
- **Power Query** nạp dữ liệu theo query và có thể lưu lại kết quả; workbook có thể không chứa dấu ngoặc tên tệp trong công thức.
- **Dữ liệu dán tĩnh** không còn liên kết nào, nhưng vẫn có thể là một snapshot đã cũ.

Do đó, **“Workbook Links không có dòng nào” không có nghĩa dữ liệu đang mới**.

## 2. Tình huống xuyên suốt: số đúng nhưng lấy kế hoạch sai phiên bản

Tất cả dữ kiện ở bài là **giả định dùng cho học tập**, không phải hệ thống hoặc nguồn của doanh nghiệp thực. Một báo cáo chiến dịch bán hàng trong **hai ngày 07–08/11/2026** (múi giờ nghiệp vụ **Asia/Ho_Chi_Minh**) cần so doanh thu đã thanh toán với mục tiêu được duyệt.

Workbook nhận hai nguồn:

- **POS:** tệp **sales_campaign_2026-11-07_08.csv**, có các dòng bán từ CN01, CN02, CN03, đã được xác minh đủ kỳ.
- **Kế hoạch:** **CampaignTargets_v3.xlsx** là bản **được phê duyệt** cho chiến dịch. Bản **CampaignTargets_v2.xlsx** vẫn tồn tại trong thư mục cũ nhưng **không còn là bản dùng để ra quyết định**.

Trên một sheet báo cáo cũ, công thức tính mục tiêu vẫn tham chiếu **CampaignTargets_v2.xlsx**. Tệp này mở được và không báo #REF!, nhưng kết luận đạt kế hoạch sẽ bị đảo ngược.

### 2.1. Nguồn POS: tblSales

**Grain:** một dòng là một đơn đã thanh toán, **SaleID duy nhất**; PaidVND là số tiền sau chiết khấu, chưa trừ hoàn, không gồm thuế/phí. Bộ dữ liệu không có giao dịch hoàn hoặc đơn hủy; khi áp dụng thực tế cần đưa trạng thái/chính sách hoàn vào định nghĩa KPI.

| SaleID | BusinessDate | StoreID | PaidVND | Status |
|---|---|---|---:|---|
| S01 | 07/11/2026 | CN01 | 400.000 | PAID |
| S02 | 07/11/2026 | CN02 | 240.000 | PAID |
| S03 | 07/11/2026 | CN03 | 160.000 | PAID |
| S04 | 08/11/2026 | CN01 | 500.000 | PAID |
| S05 | 08/11/2026 | CN02 | 260.000 | PAID |
| S06 | 08/11/2026 | CN03 | 180.000 | PAID |

Lưu bảng vào Excel Table **tblSales**. BusinessDate là **Date thật**, mã là Text, PaidVND là Number theo VND.

Kiểm tra số tiền nguồn:

- CN01: 400.000 + 500.000 = **900.000 VND**.
- CN02: 240.000 + 260.000 = **500.000 VND**.
- CN03: 160.000 + 180.000 = **340.000 VND**.
- Tổng: **1.740.000 VND**, gồm **6** dòng PAID.

Theo ngày: 07/11 = **800.000 VND**; 08/11 = **940.000 VND**. Hai cách cộng đều cho 1.740.000 VND.

### 2.2. Mục tiêu cũ v2 và mục tiêu đã duyệt v3

Bảng mục tiêu có grain **một phiên bản kế hoạch × một chiến dịch × một cửa hàng**. Cùng một StoreID có thể xuất hiện ở nhiều phiên bản, nhưng **chỉ một** bản được phép dùng cho bản báo cáo chính thức.

| CampaignID | PlanVersion | StoreID | TargetVND | Trạng thái phiên bản |
|---|---|---|---:|---|
| CMP1107 | v2 | CN01 | 880.000 | Đã thay thế |
| CMP1107 | v2 | CN02 | 460.000 | Đã thay thế |
| CMP1107 | v2 | CN03 | 310.000 | Đã thay thế |
| CMP1107 | v3 | CN01 | 950.000 | Đã phê duyệt |
| CMP1107 | v3 | CN02 | 550.000 | Đã phê duyệt |
| CMP1107 | v3 | CN03 | 350.000 | Đã phê duyệt |

Với dữ liệu gộp cả hai phiên bản trong Excel Table **tblTargets**, các cột CampaignID, PlanVersion, StoreID đều là **Text**, TargetVND là Number. Phải chọn **đúng PlanVersion = v3**. Nếu chỉ SUM mục tiêu theo StoreID mà quên phiên bản, mục tiêu bị cộng **v2 + v3** sai hoàn toàn.

### 2.3. Hai kết luận trái ngược khi link sai phiên bản

| Chỉ số | Dùng v2 — sai | Dùng v3 — đúng |
|---|---:|---:|
| Doanh thu thực tế | 1.740.000 | 1.740.000 |
| Tổng mục tiêu | **1.650.000** | **1.850.000** |
| Chênh Actual − Target | **+90.000** | **−110.000** |
| Achievement = Actual/Target | **105,45%** | **94,05%** |
| Kết luận | Đạt mục tiêu | Chưa đạt mục tiêu |

Đơn vị tiền ở bảng là **VND**. Với v3, tỷ lệ chính xác trước làm tròn là 1.740.000/1.850.000 ≈ **94,054%**; hiển thị hai chữ số là **94,05%**. Với v2, 1.740.000/1.650.000 ≈ **105,455%**, hiển thị **105,45%** theo làm tròn thông thường hai chữ số (chênh ở ranh giới phụ thuộc giá trị chính xác; phép chia chính xác là 1,054545..., tương ứng 105,4545...%, nên làm tròn 105,45%).

**Sai lệch mục tiêu giữa hai bản là 200.000 VND**. Vì thế variance bị đổi từ +90.000 sang −110.000, tức điều chỉnh **−200.000 VND**. Độ mới của liên kết là **một phần trong kiểm toán ý nghĩa KPI**, không phải lỗi giao diện phụ.

### 2.4. Những phụ thuộc cụ thể của ca

~~~text
Workbook BI_Campaign_Report.xlsx
|
+-- 01_Raw_Sales: qSales lấy CSV chiến dịch -> tblSales
|                         |
|                         v
+-- 02_Calculations: Actual theo StoreID
|
+-- 03_Targets: target theo phiên bản v2/v3
|                 ^
|                 |
|     External link cũ tới CampaignTargets_v2.xlsx
|     / hoặc tên ApprovedTarget trỏ v2
|
+-- 04_Dashboard: Actual, Target, Variance, Achievement
|                 |
|                 v
|             PivotTable/PivotChart
|
+-- 05_Audit_Log: nguồn, tham chiếu, refresh, phiên bản
~~~

Sơ đồ minh họa **các đường đi số liệu cần kiểm tra**; không có workbook/tệp thật nào được tạo trong bài.

## 3. Xây danh mục phụ thuộc trước khi sửa

Mục tiêu đầu tiên của kiểm toán không phải bấm **Update Links**, mà là lập danh sách mọi nguồn có thể ảnh hưởng KPI.

### 3.1. Sổ kiểm kê tối thiểu

| Thuộc tính | Ví dụ cần ghi |
|---|---|
| DependencyID | DEP-001 |
| Loại | Công thức ngoài workbook / Name / Power Query / Pivot |
| Vị trí sử dụng | Dashboard!C8 hoặc Name Manager |
| Đích thực tế | CampaignTargets_v2.xlsx, sheet Targets, ô C5 |
| Đích được duyệt | CampaignTargets_v3.xlsx, kỳ CMP1107 |
| Chủ nguồn | Finance Planning |
| KPI bị tác động | TargetVND, Variance, Achievement |
| Tình trạng | VALID_BUT_OBSOLETE, BROKEN, UNVERIFIED, CURRENT |
| Bằng chứng | Công thức, đường dẫn, phiên bản, log, đối soát |
| Hành động và người duyệt | Chuyển v3 sau kiểm tra, ghi version |

Các trạng thái nên phân biệt:

- **BROKEN:** nguồn không mở/không truy cập được, công thức trả lỗi hoặc tham chiếu không hợp lệ.
- **VALID_BUT_OBSOLETE:** liên kết vẫn trả số nhưng nguồn/phiên bản **không còn được duyệt**.
- **STALE_REFRESH:** đã có nguồn mới nhưng query/Pivot chưa nạp hoặc refresh thành công.
- **UNVERIFIED:** chưa có bằng chứng về nguồn, kỳ, phiên bản hoặc độ đầy đủ.
- **CURRENT:** nguồn, phạm vi, version và lần cập nhật đã được kiểm tra theo quy trình.

**BROKEN dễ thấy, VALID_BUT_OBSOLETE thường nguy hiểm hơn**, vì dashboard có vẻ bình thường.

### 3.2. Chuỗi phụ thuộc cần kiểm tra

Với mỗi KPI trọng yếu, truy từ **giá trị hiển thị về nguồn**:

~~~text
KPI trên Dashboard
  -> công thức/GETPIVOTDATA/biểu đồ
  -> PivotTable hoặc bảng tính toán
  -> Excel Table / query / defined name
  -> tệp, kết nối hoặc hệ thống gốc
  -> phiên bản và mốc bao phủ đã được duyệt
~~~

Có thể dùng **Formulas → Trace Precedents / Trace Dependents**, **Show Formulas**, tìm kiếm công thức và **Evaluate Formula** để hiểu đường đi trong workbook. Các công cụ này hữu ích nhưng **không phải một bản kiểm kê hoàn chỉnh** cho mọi nguồn Power Query, macro, Data Model hoặc tham chiếu ẩn.

## 4. Kiểm tra liên kết ngoài workbook

### 4.1. Nơi quản lý Workbook Links

Trên Excel desktop, có thể xem **Data → Workbook Links** hoặc **Data → Edit Links** tùy phiên bản và loại workbook. Các lựa chọn thường cho phép xác định nguồn, cập nhật, đổi nguồn hoặc ngắt liên kết. Giao diện và mức hỗ trợ trên Excel web/Mac/desktop có thể khác nhau.

Trước khi hành động:

1. Mở **bản sao kiểm toán hoặc phiên bản thử nghiệm** của workbook, không sửa trực tiếp bản phát hành.
2. Ghi **tên workbook nguồn, đường dẫn, trạng thái truy cập, phiên bản và ngày sửa tệp** nếu có.
3. Xác minh **nguồn nào được nghiệp vụ phê duyệt**, không chọn tệp mới nhất theo tên hoặc timestamp một cách máy móc.
4. Xác minh quyền truy cập và vị trí của các nguồn: ổ mạng, thư mục cá nhân, OneDrive/SharePoint hoặc đường dẫn tuyệt đối.
5. Kiểm tra số và phạm vi trước/sau một thao tác đổi nguồn.

**Không dùng Break Links như thao tác dọn dẹp vô hại.** Với liên kết công thức, ngắt link có thể chuyển công thức đang tham chiếu bên ngoài thành **giá trị hiện tại**; làm mất khả năng cập nhật và truy vết. Chỉ làm khi chủ báo cáo thật sự muốn **snapshot cố định**, đã lưu bằng chứng và hiểu hậu quả.

### 4.2. Tìm công thức tham chiếu tệp ngoài

Ví dụ một công thức cũ trên Dashboard:

~~~excel
='[CampaignTargets_v2.xlsx]Targets'!$C$5
~~~

Nó có thể trả **880.000 VND** khi bảng mục tiêu v2 còn khả dụng. Không có dấu lỗi nhưng sai về **phiên bản**.

Có thể dùng **Find & Select → Find**, tìm chuỗi như **.xlsx**, dấu **[**, tên thư mục cũ hoặc tên workbook; đặt **Look in = Formulas** và phạm vi tìm trong workbook nếu hỗ trợ. Vì ký tự hoặc tên xuất hiện trong nhiều ngữ cảnh, cần kiểm tra các kết quả thay vì khẳng định mọi dấu [ đều là link ngoài.

Tìm thêm:

- Các công thức **SUM, XLOOKUP, INDEX/MATCH, VLOOKUP** trỏ đến tệp khác.
- Chart series/series formula đọc dải của workbook ngoài.
- Defined names có **Refers to** trỏ nguồn ngoài.
- Các vùng dùng **Data Validation** hoặc **Conditional Formatting** phụ thuộc tên ngoài.
- Công thức trong sheet ẩn, vùng ngoài màn hình và bảng cũ không còn hiển thị.
- Những phụ thuộc không thể thấy bằng Find thuần, như query M, connection hoặc macro được vận hành hợp pháp.

**Không tự giả định** kết quả tìm kiếm bằng 0 nghĩa workbook không có external dependency.

### 4.3. Công thức dùng đường dẫn cố định

Ví dụ một nguồn trên ổ cá nhân:

~~~text
C:\Users\Analyst\Desktop\CampaignTargets_v2.xlsx
~~~

Có thể hoạt động trên máy người tạo nhưng không tồn tại trên máy người nhận. Một nguồn UNC hoặc thư viện doanh nghiệp được quản trị thường **dễ cộng tác hơn** đường dẫn ổ cục bộ, nhưng vẫn cần quyền và phiên bản rõ. **Đổi từ đường dẫn cá nhân sang đường dẫn chung không tự bảo đảm số đúng** nếu tệp chung chứa dữ liệu chưa duyệt.

Đối với nguồn liên kết, lưu **canonical URL/path, người sở hữu, kỳ, phiên bản và mã lần phê duyệt**. Không đưa mật khẩu, token, đường dẫn nhạy cảm không cần thiết lên dashboard công khai.

### 4.4. Liên kết còn hoạt động nhưng kết quả cũ

Hãy phân biệt:

| Dấu hiệu | Khả năng xảy ra | Bằng chứng cần thêm |
|---|---|---|
| **#REF!** | Ô/vùng bị xóa hoặc liên kết không hợp lệ | Formula, Name Manager, trạng thái nguồn |
| **#VALUE! / #N/A** | Kiểu, phép tra cứu hoặc dữ liệu nguồn khác quy tắc | Kiểm tra công thức và input |
| Giá trị vẫn là **880.000**, không lỗi | Link còn dùng **v2** hoặc snapshot cũ | Đường dẫn, version, kế hoạch được phê duyệt |
| Lúc mở file được hỏi cập nhật links | Có phụ thuộc công thức ngoài | Xác định nguồn và chính sách cập nhật trước khi chọn |
| Workbook Links trống | Có thể không có link dạng công thức được phát hiện ở công cụ đó | Tiếp tục kiểm tra query, names, pasted values, Pivot |
| Giá trị đổi khi mở nguồn ngoài | Link đang phụ thuộc trạng thái tệp/kết quả tính | Ghi điều kiện tái hiện và version nguồn |

**Đừng sửa chỉ theo biểu hiện.** Thấy #REF! không đủ để thay mọi tham chiếu thành 0; thấy giá trị đổi không chứng minh nó đã đến đúng kỳ kinh doanh.

## 5. Kiểm toán defined names và Name Manager

### 5.1. Vì sao vùng đặt tên dễ bị quên?

Một công thức trên Dashboard có thể chỉ viết:

~~~excel
=SUM(SalesAmountRange)
~~~

Người đọc không thấy cột hay sheet nguồn. Cần mở **Formulas → Name Manager** (ở các phiên bản Excel desktop có hỗ trợ) để xem **Name, Value, Refers To, Scope, Comment**.

Ví dụ sổ tên:

| Name | Scope | Refers To | Rủi ro |
|---|---|---|---|
| SalesAmountRange | Workbook | ='01_Raw_Sales'!$D$2:$D$6 | Chỉ có 5 dòng, bỏ dòng thứ 6 |
| CampaignPeriodStart | Workbook | ='04_Dashboard'!$B$2 | Cần xác minh là ngày kỳ hiện hành |
| ApprovedTarget | Workbook | ='[CampaignTargets_v2.xlsx]Targets'!$C$5:$C$7 | Tên nghe đúng nhưng trỏ **v2** |
| CampaignPeriodStart | 03_Calculations | ='03_Calculations'!$B$2 | Trùng tên ở sheet scope, có thể bị ưu tiên trong sheet đó |

**Tên gọi không phải bằng chứng phê duyệt.** Một tên **ApprovedTarget** vẫn có thể trỏ v2. Ngược lại, tên **OldData** có thể đang được dùng trong một quy trình lịch sử hợp lệ; không xóa chỉ vì nghe cũ.

### 5.2. Phạm vi Workbook và Worksheet

**Workbook-level name** thường dùng được trên nhiều sheet. **Worksheet-level name** chỉ thuộc một sheet; khi có tên trùng giữa workbook và sheet, công thức trong sheet đó có thể dùng **tên cục bộ** theo quy tắc độ ưu tiên của Excel.

Ví dụ:

- Workbook name **CampaignPeriodStart** trỏ **Dashboard!B2 = 07/11/2026**.
- Sheet-local name cũng tên đó trên **03_Calculations** trỏ **B2 = 01/11/2026**.
- Công thức trên Calculations chỉ viết **CampaignPeriodStart** có thể lấy **01/11**, trong khi công thức cùng chữ trên Dashboard lấy **07/11**.

Đây là loại sai lệch **không có lỗi cú pháp**. Khi kiểm toán, kiểm tra cả **Name và Scope**; không chỉ kiểm tra cột Refers To.

### 5.3. Vùng cố định bỏ sót bản ghi mới

Với sáu dòng trong tblSales ở các hàng 2–7 và PaidVND ở cột D:

- **SalesAmountRange** trỏ đến **$D$2:$D$6** chỉ chứa năm dòng đầu.
- **SUM(SalesAmountRange)** = 400.000 + 240.000 + 160.000 + 500.000 + 260.000 = **1.560.000 VND**.
- **SUM(tblSales[PaidVND])** = **1.740.000 VND**.

Khoản bị bỏ = **180.000 VND**, đúng bằng dòng **S06** của CN03 ngày 08/11. Nếu KPI Dashboard lấy vùng đặt tên cũ, nó sẽ báo thiếu tiền dù tblSales đã có đủ sáu dòng.

**Cách sửa ưu tiên:** thay tên tham chiếu dải cứng bằng Excel Table/structured reference theo thiết kế phù hợp:

~~~excel
=SUM(tblSales[PaidVND])
~~~

Với nguồn hỗn hợp nhiều trạng thái, dùng **SUMIFS trên Table với điều kiện KPI**, không chỉ SUM toàn cột. Khi sửa tên, kiểm tra các công thức, chart, Data Validation và Pivot liên quan đến tên đó.

### 5.4. Cảnh báo về OFFSET, INDIRECT và tên động

Một số workbook dùng **OFFSET + COUNTA** để tạo dải động. Chúng có thể khó kiểm soát khi có dòng trống, dữ liệu xen kẽ; **OFFSET là hàm volatile**, dễ làm tăng lần tính lại trong workbook lớn.

**INDIRECT** có thể xây tham chiếu từ chuỗi văn bản; việc dò tìm phụ thuộc và xử lý workbook ngoài có thể khó hơn. Trong nhiều tình huống, **INDIRECT tham chiếu workbook ngoài đang đóng không hoạt động** như tham chiếu trực tiếp. Không dùng INDIRECT như cách “lách” yêu cầu quản lý liên kết.

Ưu tiên **Excel Table**, một bảng dữ liệu đầu ra có schema ổn định hoặc tên động được kiểm thử về số dòng/khóa/giới hạn. Khi cần vùng thay đổi chiều dài, phải đối soát **số dòng kỳ vọng** trước khi công bố.

### 5.5. Tên lỗi và tên ẩn

- **Refers To chứa #REF!:** có thể đã mất sheet hoặc bị xóa phạm vi; kiểm tra điểm sử dụng trước khi sửa.
- **Tên chỉ còn giá trị cũ:** nếu Refers To là hằng số, nó không tự cập nhật theo nguồn; phải kiểm tra chính sách phiên bản.
- **Tên không xuất hiện trong Name Manager:** một số tên ẩn, tên hệ thống hoặc tên tạo bởi công cụ/macro có thể không hiện theo cách kiểm tra thông thường. Không kết luận không có name chỉ từ một danh sách UI.
- **Xóa tên:** có thể gây lỗi hàng loạt công thức hoặc chart. Phải dò **dependents**, thử trên bản sao và ghi kết quả trước/sau.

Không cố sửa Name Manager trước khi biết **tên có đang được dùng hợp lệ ở một nơi khác hay không**.

## 6. Kiểm tra nguồn trong Power Query và Connections

### 6.1. Truy cập và đọc đúng thông tin

Vào **Data → Queries & Connections** để xem các query và connection của workbook (nếu phiên bản Excel hỗ trợ). Mở Power Query Editor để kiểm tra các bước **Source**, Navigation, lọc ngày, lọc trạng thái, đổi kiểu, Merge và Load. Tên menu có thể thay đổi theo hệ điều hành/phiên bản; không nên dựa vào một lộ trình UI duy nhất.

Với query **qSales**, cần xác nhận:

- Nguồn thực là **sales_campaign_2026-11-07_08.csv**, không phải file chiến dịch tuần trước.
- Có **6 dòng** với đúng ba cửa hàng, hai ngày, và không bị lọc mất bản ghi.
- BusinessDate là **Date**, PaidVND là **Number**, mã là **Text**.
- Đúng **ngày nghiệp vụ** và múi giờ nếu nguồn chứa timestamp UTC.
- Query được **load vào tblSales** hoặc mô hình báo cáo thực sự đang sử dụng.
- Không có bước loại lỗi/mã NULL không được ghi lý do.
- Đã hoàn tất refresh **thành công**, không chỉ bắt đầu chạy.

### 6.2. Các điểm nguồn có thể cũ dù công thức không có external link

Một query M có thể chứa đường dẫn tệp:

~~~powerquery
let
    Source = Csv.Document(
        File.Contents("C:\BI\Inbound\sales_campaign_2026-11-07_08.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    )
in
    Source
~~~

Đây là **khung minh họa cho bước Source**, chưa chứa thao tác xử lý header, kiểu dữ liệu, giao dịch hủy và kiểm tra chất lượng. Cú pháp và tùy chọn cần được kiểm tra theo định dạng tệp thực tế. Quan trọng nhất ở đây: nguồn nằm **trong query**, không nhất thiết có công thức Excel nào ghi **[filename.xlsx]**.

Một query có thể trỏ đến:

- Một **CSV cũ nhưng vẫn đọc được**.
- Một **folder** mà bước sắp xếp/lọc lấy nhầm tệp cũ.
- Một **database view** được cập nhật muộn hoặc ngừng cập nhật.
- Một **API** trả về dữ liệu cache hoặc chỉ một phần bản ghi.
- Một **SharePoint/OneDrive file** trùng tên nhưng thuộc thư mục/bản khác.
- Một **tham số query** trỏ môi trường thử nghiệm thay vì môi trường báo cáo.

**Workbook Links hoặc Find .xlsx không thay thế việc mở Query Source.**

### 6.3. Refresh thành công không bảo đảm nguồn mới

Ví dụ **qSales chạy xong lúc 09:00 ngày 09/11/2026** nhưng đang đọc nhầm file **sales_campaign_2026-10-31_11-01.csv**. Dù query không lỗi, số liệu **không thuộc kỳ 07–08/11**. Đây là lỗi **phạm vi nguồn**, không phải lỗi thời điểm refresh.

Cần ít nhất ba điều kiện độc lập:

1. **Source identity:** tên/đường dẫn/phiên bản của tệp hoặc dataset có đúng không?
2. **Coverage:** nguồn có được xác nhận đủ **ngày 07–08/11/2026**, đúng phạm vi các cửa hàng và trạng thái PAID không?
3. **Refresh:** lượt query/model/Pivot đã **hoàn tất thành công** sau khi nguồn đúng sẵn sàng chưa?

Chỉ khi cả ba được xác minh mới có cơ sở ghi **“Dữ liệu đã cập nhật và đủ kỳ”**.

### 6.4. Thuộc tính refresh và thông tin xác thực

Tùy loại connection và Excel phiên bản, có thể có thiết lập **Refresh on open**, **Refresh every n minutes**, **Background refresh** và thông tin xác thực/đường kết nối. Những tùy chọn này là **cấu hình dự kiến**, không phải chứng cứ rằng một lần refresh thực tế đã thành công.

Nếu query thất bại do **hết quyền truy cập, đổi schema, nguồn không tồn tại hoặc lỗi privacy**, workbook vẫn có thể hiển thị **kết quả lần tải trước**. Cần ghi trạng thái lỗi và mốc lần refresh thành công cuối; không tự lấy thời gian hiện tại để báo dữ liệu mới.

Không lưu mật khẩu/token trong sheet công khai hoặc log gửi cho mọi người. Khi kiểm toán, chỉ ghi **tình trạng quyền và người sở hữu**, không tiết lộ thông tin đăng nhập.


## 7. PivotTable, PivotChart và Data Model: nguồn mới nhưng hình vẫn cũ

Sau khi tblSales được làm mới, báo cáo có thể vẫn chứa **Pivot cache** chưa cập nhật. Một PivotTable không nhất thiết tính lại từ nguồn ngay khi ô được thay; PivotChart thường phản ánh kết quả của PivotTable tương ứng, chứ không chứng minh tầng nhập nguồn đã mới.

### 7.1. Truy ngược nguồn PivotTable

Chọn PivotTable đang cấp số liệu cho KPI/biểu đồ, kiểm tra:

1. **PivotTable Analyze → Change Data Source** hoặc thông tin connection tương ứng.
2. Pivot lấy từ **tblSales**, một bảng tổng, **connection bên ngoài** hay **Data Model**?
3. Nếu Pivot lấy từ dải ô cứng, vùng nguồn có chứa dòng mới không?
4. **Value Field Settings** là SUM của PaidVND, hay bị đổi thành COUNT?
5. Bộ lọc **BusinessDate, Status, StoreID** và các slicer hiện đang chọn gì?
6. Lần refresh Pivot đã **thực sự hoàn tất** chưa?
7. Nếu có nhiều Pivot, chúng cùng nguồn/cache hoặc connection phù hợp để dùng chung slicer không?

**Refresh Pivot không đồng nghĩa refresh Power Query** ở mọi cấu hình. Thứ tự an toàn là xác nhận nguồn có dữ liệu mới, chạy các query phụ thuộc hoàn tất, rồi làm mới Pivot/Data Model và cuối cùng đối soát từng KPI.

### 7.2. Cách nhận diện cache cũ

| Tầng | Dấu hiệu | Giá trị kỳ vọng |
|---|---|---|
| Nguồn POS có sáu dòng | Bảng nhận có S01–S06 | **1.740.000 VND** |
| tblSales hiện tại | SUM(tblSales[PaidVND]) | **1.740.000 VND** |
| Pivot từ tblSales | Grand Total theo CN01–CN03 | **1.740.000 VND** |
| PivotChart | Cột các cửa hàng tương ứng Pivot | **900.000 / 500.000 / 340.000 VND** |
| Dashboard | KPI tổng thực tế | **1.740.000 VND** |

Nếu **tblSales đúng nhưng Pivot chỉ có S01–S05**, grand total có thể là **1.560.000 VND**, thiếu **180.000 VND**. Nhưng cùng biểu hiện đó cũng có thể do **defined name SalesAmountRange** chỉ tới năm dòng, hoặc Pivot lọc mất S06. Cần phân biệt **nguồn Pivot, phạm vi Table, filter và cache** trước khi sửa.

### 7.3. Không nhầm Pivot cache và nguồn được duyệt

Ngay cả khi Pivot refresh thành công từ tblSales, dashboard vẫn có thể sai vì **tblSales đã nạp nhầm một CSV cũ**. Kiểm toán đi theo thứ tự:

**Đúng nguồn → đúng thời điểm/phiên bản → đúng bảng đã nạp → đúng phép tính → đúng Pivot → đúng KPI hiển thị.**

Một bước thành công **không bù trừ được** bước trước sai.

### 7.4. Data Model và liên kết qua bảng quan hệ

Nếu PivotTable sử dụng **Data Model/Power Pivot**, cần kiểm tra thêm quan hệ giữa bảng thực tế và bảng kế hoạch. Một bảng mục tiêu có một dòng cho mỗi cửa hàng–chiến dịch–phiên bản có thể bị **nhân giá trị** nếu JOIN vào từng đơn hàng rồi SUM Target.

Trong ví dụ, mục tiêu đúng là **1.850.000 VND** cho ba cửa hàng ở bản v3. Nếu mục tiêu CN01 950.000 bị ghép vào **hai** dòng bán CN01 rồi cộng, riêng CN01 đã thành **1.900.000 VND**; đó không phải thay đổi mục tiêu mà là **sai grain của phép nối**. Cần tổng hợp hoặc thiết kế relationship/measure ở đúng grain, không chữa bằng định dạng hiển thị.

## 8. Phát hiện dữ liệu dán tĩnh và nguồn không có kết nối

Một báo cáo có thể được tạo bằng cách:

1. Xuất CSV từ hệ thống.
2. Dán vào sheet **RawSales**.
3. Gõ một dòng “Cập nhật 09/11”.
4. Dùng Pivot/biểu đồ tính từ bảng đã dán.

Không có query hoặc external formula nào, nhưng nếu tệp xuất thực tế là của tháng trước thì dữ liệu **vẫn lỗi thời**. Vì vậy phải kiểm tra:

- **Tệp gốc/snapshot nào** tạo nên dữ liệu dán?
- Có **mã lô, kỳ dữ liệu, nguồn và thời gian chốt** hay không?
- Ngày lớn nhất trong dữ liệu có phù hợp kỳ cần báo cáo không?
- Có bằng chứng **tập bản ghi đầy đủ**, chứ không chỉ có một giao dịch mới nhất?
- Ngày mốc của nguồn khác **thời điểm dán thủ công** thế nào?
- Có thể tái lập phép nhập và đối soát nếu người khác cần kiểm tra không?

**MAX(BusinessDate)** chỉ là ngày lớn nhất nhìn thấy. Nó **không chứng minh tất cả giao dịch trước ngày đó đã có**, đặc biệt khi nguồn đến muộn hoặc chỉ một cửa hàng được nạp thành công.

### 8.1. Kiểm tra trạng thái “còn cập nhật” theo thời gian

Một bảng có sáu giao dịch đủ cho chiến dịch 07–08/11 vẫn có thể **hợp lệ** khi người dùng xem lại vào tháng 12 vì kỳ đã đóng và lưu lịch sử. “Nguồn không còn cập nhật” không tự động là lỗi nếu:

- Báo cáo được thiết kế là **snapshot đã chốt**, với phiên bản và kỳ rõ.
- Nguồn đã ngừng ghi vì chiến dịch kết thúc và không dự kiến có thay đổi.
- Quy trình quy định kỳ này không được tự làm mới, chỉ phát hành bản điều chỉnh khi có phê duyệt.

Ngược lại, với một dashboard **doanh thu trong ngày**, snapshot từ hôm qua là lỗi freshness. Điều kiện kiểm toán phải gắn với **SLA/cadence, kỳ và mục đích sử dụng**, không đơn giản kiểm tra “đã hơn 24 giờ”.

## 9. Xác minh mốc dữ liệu: năm đồng hồ khác nhau

Không dùng một trường **last_updated** không giải thích nguồn gốc cho mọi mục đích.

| Mốc | Ý nghĩa | Cần xác minh bằng |
|---|---|---|
| **source_covered_through** | Phạm vi nghiệp vụ mà nguồn xác nhận đã đầy đủ | Watermark/manifest, xác nhận đóng kỳ, tổng kiểm soát |
| **source_snapshot_at** | Snapshot/tệp được hệ thống nguồn tạo lúc nào | Metadata tệp hoặc hệ thống phát hành |
| **query_refresh_completed_at** | Lượt nạp/biến đổi kết thúc thành công lúc nào | Log hoặc metadata lượt chạy |
| **pivot_or_model_refreshed_at** | Pivot/Data Model đã đọc bản dữ liệu mới lúc nào | Trạng thái refresh và đối soát |
| **report_published_at** | Bản báo cáo đã nghiệm thu được phát hành lúc nào | Log công bố, version, người duyệt |

Có thể thêm **viewed_at** khi cần nghiên cứu hành vi người dùng; thời gian này **không chứng minh dữ liệu mới**.

### 9.1. Ví dụ metadata đúng nghĩa

Mốc thời gian dưới đây **hoàn toàn giả định** cho một lượt công bố ngày **09/11/2026**:

~~~text
report_id: campaign_sales_cmp1107
business_timezone: Asia/Ho_Chi_Minh (UTC+07)
report_period: [2026-11-07, 2026-11-09)    # ngày cuối loại trừ
source: POS campaign sales
source_covered_through: hết ngày nghiệp vụ 08/11/2026
source_coverage_verified: true
sales_query_refresh_completed_at: 09/11/2026 07:30 +07:00
pivot_refresh_completed_at: 09/11/2026 07:40 +07:00
plan_version_approved: v3
report_version: v1.0
report_published_at: 09/11/2026 08:00 +07:00
quality_status: PASS
~~~

Những giá trị này là **mẫu cấu trúc kiểm toán**, không được ghi vào báo cáo thực tế khi chưa có log xác minh. Nếu source_covered_through chỉ hết ngày 07/11 nhưng nhãn báo cáo ghi đủ 07–08/11, đó là **sai phạm vi**, dù query refresh lúc 07:30 hôm sau.

### 9.2. Kiểm tra các nguồn có lịch khác nhau

Một dashboard ghép POS, mục tiêu Finance và CRM có thể có:

- POS: đóng đủ dữ liệu bán ngày 08/11.
- Finance: mục tiêu phiên bản v3, được duyệt theo chiến dịch.
- CRM: danh mục khách được đồng bộ sau chiến dịch.

KPI **Actual/Target** phụ thuộc POS và Finance; CRM chậm không nhất thiết phải chặn KPI này nếu không được dùng trong công thức. Nhưng báo cáo **doanh thu theo phân khúc khách** cần cả POS lẫn CRM và phải công bố rõ **phân khúc tại thời điểm bán hay tại thời điểm cập nhật**.

Nguồn chậm phải được đánh giá theo **phụ thuộc của KPI**, không dựa trên một timestamp chung cho toàn workbook.

## 10. Kiểm toán bằng công thức Excel và kiểm tra đối chiếu

### 10.1. Tạo bảng kiểm tra nguồn đã lọc đúng kỳ

Trên sheet **05_Audit_Log**, có thể đặt:

- **B2:** ngày bắt đầu = **07/11/2026** (Date thật).
- **C2:** ngày kết thúc bao gồm = **08/11/2026** (Date thật).
- **B3:** mã chiến dịch = **CMP1107**.
- **C3:** phiên bản mục tiêu được duyệt = **v3**.

**Đếm dòng PAID trong kỳ:**

~~~excel
=COUNTIFS(
  tblSales[Status],"PAID",
  tblSales[BusinessDate],">="&$B$2,
  tblSales[BusinessDate],"<"&($C$2+1)
)
~~~

Kết quả kỳ vọng **6**.

**Tính doanh thu nguồn PAID trong kỳ:**

~~~excel
=SUMIFS(
  tblSales[PaidVND],
  tblSales[Status],"PAID",
  tblSales[BusinessDate],">="&$B$2,
  tblSales[BusinessDate],"<"&($C$2+1)
)
~~~

Kết quả kỳ vọng **1.740.000 VND**. Khoảng **[07/11, 09/11)** bao gồm hết ngày 08/11 khi các cột là Date hoặc timestamp đã được quy về đúng múi giờ.

### 10.2. Xác minh target ở đúng phiên bản bằng COUNTIFS

Giả sử **A8** chứa **CN01**; các dòng sau là CN02, CN03.

~~~excel
=COUNTIFS(
  tblTargets[CampaignID],$B$3,
  tblTargets[PlanVersion],$C$3,
  tblTargets[StoreID],$A8
)
~~~

Kết quả phải bằng **1** cho mỗi cửa hàng, nếu bảng mục tiêu có đủ và không lặp bản theo phiên bản. **0 là thiếu; lớn hơn 1 là mơ hồ**, không được dùng XLOOKUP lấy một dòng tùy ý.

### 10.3. Tra mục tiêu đã phê duyệt

Sau bước kiểm tra số ứng viên đúng một:

~~~excel
=IF(
  COUNTIFS(
    tblTargets[CampaignID],$B$3,
    tblTargets[PlanVersion],$C$3,
    tblTargets[StoreID],$A8
  )<>1,
  NA(),
  XLOOKUP(
    1,
    (tblTargets[CampaignID]=$B$3)*
    (tblTargets[PlanVersion]=$C$3)*
    (tblTargets[StoreID]=$A8),
    tblTargets[TargetVND],
    NA(),
    0
  )
)
~~~

Với **B3 = CMP1107, C3 = v3, A8 = CN01**, trả **950.000 VND**. Nếu C3 đổi thành v2, công thức trả **880.000 VND**; đó là **đúng về kỹ thuật nhưng sai mục tiêu quản trị** nếu v2 không còn được duyệt. Bước phê duyệt phiên bản **không thể chỉ dựa vào công thức Excel**; phải có bằng chứng từ chủ kế hoạch.

**Sự tương thích:** XLOOKUP cần phiên bản Excel hỗ trợ; khi cần tương thích với bản cũ, có thể dùng INDEX/MATCH với khóa ghép đã xác minh hoặc Power Query. Excel ở một số locale dùng dấu **;** thay vì **,** giữa các đối số; phải điều chỉnh theo cấu hình, không đổi ý nghĩa công thức.

### 10.4. Tính variance và tỷ lệ hoàn thành

Với bảng trên Dashboard:

| Cột | Ý nghĩa |
|---|---|
| A | StoreID |
| B | ActualVND từ tblSales trong kỳ |
| C | TargetVND theo phiên bản |
| D | VarianceVND = Actual − Target |
| E | Achievement = Actual / Target |

**Actual của một cửa hàng ở B8:**

~~~excel
=SUMIFS(
  tblSales[PaidVND],
  tblSales[StoreID],$A8,
  tblSales[Status],"PAID",
  tblSales[BusinessDate],">="&'05_Audit_Log'!$B$2,
  tblSales[BusinessDate],"<"&('05_Audit_Log'!$C$2+1)
)
~~~

**Variance ở D8:**

~~~excel
=B8-C8
~~~

**Achievement ở E8:**

~~~excel
=IF(
  AND(ISNUMBER(C8),C8>0),
  B8/C8,
  NA()
)
~~~

Không dùng **IFERROR(B8/C8,0)** vô điều kiện: thiếu target không đồng nghĩa **0% hoàn thành**. Với tổng toàn chuỗi, phải tính **SUM Actual / SUM Target**, không lấy trung bình tỷ lệ của ba cửa hàng.

### 10.5. Vì sao số dư bằng 0 chưa chứng minh được nguồn đúng?

Một cách kiểm tra cân bằng:

~~~excel
=SUM(tblSales[PaidVND])
 -SUMIFS(tblSales[PaidVND],tblSales[Status],"PAID")
~~~

Với bộ mẫu toàn bộ PAID, kết quả bằng **0 VND**. Nhưng nếu tblSales đã bỏ dòng S06 từ lúc nạp, cả hai phép SUM đều chỉ cộng năm dòng và vẫn cho 0. Phép kiểm tra quan hệ nội bộ **không thay thế được** kiểm tra **số dòng nguồn, tổng từ manifest và tập SaleID**.

Tương tự, một workbook có thể đồng thời dùng **Actual thiếu dòng** và **mục tiêu sai phiên bản**; chỉ nhìn Achievement sẽ không xác định được nguyên nhân.

## 11. Đo mức ảnh hưởng của từng lỗi lên quyết định

Mục tiêu của audit là chỉ ra **lỗi nào có thể đổi quyết định** chứ không chỉ đếm số liên kết cũ.

### 11.1. Lỗi mục tiêu v2

| StoreID | ActualVND | Target v2 | Variance theo v2 | Target v3 | Variance theo v3 |
|---|---:|---:|---:|---:|---:|
| CN01 | 900.000 | 880.000 | +20.000 | 950.000 | **−50.000** |
| CN02 | 500.000 | 460.000 | +40.000 | 550.000 | **−50.000** |
| CN03 | 340.000 | 310.000 | +30.000 | 350.000 | **−10.000** |
| **Tổng** | **1.740.000** | **1.650.000** | **+90.000** | **1.850.000** | **−110.000** |

Nếu người quản lý dùng v2, cả ba cửa hàng có vẻ **vượt kế hoạch**. Với v3, cả ba **chưa đạt**. Đây là một lỗi **nghiêm trọng có khả năng đảo chiều hành động**, cần ưu tiên sửa và xem lại các phiên bản báo cáo đã phát hành.

### 11.2. Lỗi vùng tên SalesAmountRange

Giả sử công thức báo cáo dùng **SUM(SalesAmountRange)** với tên chỉ trỏ năm dòng đầu, kết quả **1.560.000 VND** thay vì **1.740.000 VND**. Lỗi thiếu **180.000 VND**, đúng bằng S06 của CN03.

Nếu đồng thời bảng mục tiêu vẫn dùng **v2 = 1.650.000**, báo cáo sai có thể hiển thị:

- Actual sai: **1.560.000 VND**.
- Target sai: **1.650.000 VND**.
- Variance sai: **−90.000 VND**.
- Achievement sai: 1.560.000/1.650.000 ≈ **94,55%**.

Con số **94,55%** tình cờ gần **94,05%** của bản đúng, dù **cả tử số lẫn mẫu số đều sai**. Đây là ví dụ quan trọng: **hai lỗi có thể bù nhau khiến một KPI trông đáng tin**. Không được nghiệm thu chỉ bằng cách thấy tỷ lệ “gần đúng”.

### 11.3. Ma trận ưu tiên xử lý

| Lỗi | Khả năng tác động | Mức ưu tiên gợi ý |
|---|---|---|
| Link kế hoạch v2 đảo kết luận đạt/chưa đạt | 200.000 VND variance, đổi quyết định | **Cao — chặn công bố** |
| Tên SalesAmountRange thiếu dòng S06 | Thiếu 180.000 VND doanh thu | **Cao — chặn công bố** |
| Query refresh thất bại nhưng giữ cache cũ | Không biết số mới; có thể sai nhiều KPI | **Cao hoặc trung bình tùy mục đích/SLA** |
| Hyperlink tới tài liệu hướng dẫn hết hiệu lực | Người dùng có thể đọc tài liệu cũ; không trực tiếp đổi tiền | **Theo tác động và chính sách** |
| Một tên cũ không còn được dùng | Chưa phát hiện ảnh hưởng tới số | **Kiểm tra dependents trước khi dọn** |

Không mặc định mọi lỗi có cùng mức khẩn cấp. Ưu tiên dựa trên **mức tiền, phạm vi người dùng, quyết định bị ảnh hưởng, tính pháp lý/bảo mật và khả năng khôi phục**.

## 12. Quy trình khắc phục an toàn: không sửa thẳng bản chính thức

### 12.1. Bước 1 — Đóng băng và ghi bằng chứng

- Lưu **bản workbook đang phát hành** cùng version và nơi lưu theo quy trình.
- Ghi công thức, Refers To của name, đường dẫn nguồn, trạng thái connection, kỳ và tổng tiền **trước sửa**.
- Đánh dấu KPI/biểu đồ đang bị tác động, người nhận báo cáo đã sử dụng số nào.
- Không gỡ link hoặc xóa tên trên bản chính khi chưa có kế hoạch rollback.

### 12.2. Bước 2 — Xác nhận nguồn đích đúng

Đối với ca ví dụ, xin xác nhận **CampaignTargets_v3.xlsx** là bản mục tiêu cuối được chủ kế hoạch phê duyệt cho **CMP1107**. Đối chiếu tổng **1.850.000 VND** và phân bổ **CN01 950.000 / CN02 550.000 / CN03 350.000**.

Nếu chỉ có tên tệp “v3” nhưng không có phê duyệt, không giả định v3 là đúng chỉ vì số phiên bản lớn hơn. Cần bảo đảm **đúng chiến dịch, đúng ngày và đúng đơn vị tiền**.

### 12.3. Bước 3 — Chọn kiểu sửa theo loại lỗi

| Lỗi | Cách sửa có kiểm soát |
|---|---|
| Formula external link trỏ v2 | Đổi tham chiếu nguồn hoặc nạp bản mục tiêu đã duyệt thành bảng có version; không chỉ thay chuỗi tên tệp mà bỏ kiểm tra dữ liệu |
| Name trỏ v2 | Cập nhật Refers To **sau khi kiểm tra mọi nơi dùng name**; giữ log cũ và thử công thức |
| Name dải cứng thiếu dòng | Chuyển sang structured reference phù hợp hoặc mở rộng vùng theo hợp đồng; kiểm tra dòng tương lai |
| Query Source sai file/kỳ | Sửa Source/parameter tại Power Query, kiểm tra kiểu và schema, refresh thành công |
| Pivot cache cũ | Refresh Pivot sau khi nguồn đã xác minh, kiểm tra slicer và tổng |
| Bản sao dán tay | Thay bằng quy trình nhập có version hoặc ghi rõ snapshot, provenance và điều kiện cập nhật |
| Dữ liệu nguồn cũ nhưng kỳ đã chốt hợp lệ | Giữ snapshot với nhãn kỳ/version; không ép refresh không có yêu cầu |

**Không tự chuyển công thức thành giá trị cố định** để dập #REF! và tuyên bố lỗi đã được giải quyết. Đó có thể là lựa chọn hợp lệ chỉ khi chủ báo cáo quyết định **đóng băng một snapshot**, có nhãn và cơ chế quản lý riêng.

### 12.4. Bước 4 — Refresh theo đúng thứ tự

1. Kiểm tra **đường dẫn, quyền và version nguồn**.
2. Nạp dữ liệu bảng nguồn và tham chiếu.
3. Kiểm tra **số dòng, khóa và tổng tiền**.
4. Refresh các query phụ thuộc và chờ **hoàn tất**.
5. Tính lại công thức, names và các vùng dẫn xuất.
6. Refresh PivotTable/Data Model/PivotChart.
7. Kiểm tra bộ lọc, slicer, ngày, trường giá trị.
8. Đối soát **Actual, Target, Variance, Achievement**, theo cửa hàng và toàn chuỗi.
9. Ghi mốc source coverage, refresh, phiên bản và người duyệt.
10. Phát hành bản mới hoặc hoàn nguyên nếu kiểm tra không đạt.

**Không đổi timestamp cập nhật thành thời gian bấm Refresh.** Chỉ ghi lúc các bước liên quan đã hoàn tất thành công theo bằng chứng có sẵn.

### 12.5. Bước 5 — Xác nhận điều kiện khôi phục và thông báo

Nếu báo cáo v1.0 trước đó đã dùng v2 và công bố **“vượt mục tiêu 90.000 VND”**, bản sửa phải nêu **lý do thay mục tiêu, kỳ và phạm vi ảnh hưởng**, ví dụ phát hành **v1.1** với kết quả đúng **“thiếu 110.000 VND”**.

Cần giữ đường dẫn/bản snapshot v1.0 để đối chiếu, không âm thầm sửa rồi giữ cùng version khiến người đọc không biết số đã thay đổi. Thông báo cho đúng nhóm đã nhận báo cáo nếu thay đổi làm ảnh hưởng quyết định.


## 13. Biên bản kiểm toán: ai kiểm tra, bằng chứng gì và đạt hay không?

Để nhiều người có thể lặp lại kết quả, tạo một sheet **Audit_Log** hoặc một bảng quản trị riêng có quyền phù hợp. Mỗi hàng phản ánh **một phụ thuộc hoặc một phép kiểm tra**, không chỉ ghi chung “đã review workbook”.

### 13.1. Mẫu biên bản

| ID | Đối tượng | Kết quả phát hiện | Tác động | Hành động | Chủ xử lý | Kết quả kiểm lại |
|---|---|---|---|---|---|---|
| A01 | Dashboard target link | Đang trỏ CampaignTargets_v2 | Target thấp hơn 200.000 VND | Dùng bản được duyệt v3 | Finance + BI | Target = 1.850.000 |
| A02 | Name SalesAmountRange | Chỉ lấy 5/6 dòng | Thiếu 180.000 VND nếu công thức dùng name này | Chuyển sang tblSales/kiểm tra toàn cột | BI | Actual = 1.740.000 |
| A03 | qSales | Nguồn POS chiến dịch 07–08/11 | Chưa có lỗi ở ví dụ, nhưng cần kiểm chứng lần tải | Xác minh path/coverage/log | Data Ops | 6 dòng, đủ 2 ngày |
| A04 | Pivot bán hàng | Có khả năng dùng cache cũ | Có thể thiếu dòng mới | Refresh sau query, đối soát | BI | 1.740.000 |
| A05 | Dashboard result | Bản cũ có thể nói “đạt” | Đảo chiều kết luận | Phát hành bản điều chỉnh | Chủ báo cáo | Variance −110.000 |

Các tên người chịu trách nhiệm ở đây là **vai trò minh họa**, không chỉ định cá nhân thật. Cột kết quả chỉ được điền **PASS** khi đã có bằng chứng; không dùng mốc hoặc dữ liệu tưởng tượng để đóng kiểm tra thật.

### 13.2. Bằng chứng nên lưu

- **Vị trí công thức**: sheet, ô, nội dung công thức hoặc định danh query/connection.
- **Tên và Scope** của defined name; giá trị **Refers To** trước/sau.
- **Nguồn**: hệ thống, tệp, đường dẫn được duyệt, kỳ, phiên bản, chủ quản trị.
- **Lần chạy**: mã batch, thời điểm hoàn tất, trạng thái thành công/thất bại, số dòng.
- **Phép đối soát**: tổng tiền theo ngày/cửa hàng, số dòng, chênh target, trạng thái ngoại lệ.
- **Phê duyệt**: ai xác nhận bản kế hoạch và điều kiện công bố.
- **Đầu ra**: phiên bản workbook/report, mốc công bố, thay đổi KPI và phạm vi người nhận.

Không phải mọi bằng chứng đều phải nằm trong một sheet dễ xem. Có thể lưu **nhật ký kỹ thuật và hồ sơ phê duyệt** trong nơi quản trị phù hợp, sau đó đặt **ID tham chiếu** trong Audit_Log.

### 13.3. Phân vai kiểm tra

| Vai trò | Trách nhiệm |
|---|---|
| **Business owner / Finance Planning** | Xác nhận v3 là mục tiêu đúng, ngữ nghĩa KPI, ngưỡng đạt/chưa đạt |
| **Data owner / Data Ops** | Xác nhận POS đủ kỳ, dữ liệu nguồn, lịch nạp, lỗi kết nối và watermark |
| **BI analyst** | Kiểm tra công thức, defined names, Power Query, Pivot, đối soát và hiển thị |
| **Report publisher** | Lưu phiên bản, kiểm soát công bố, thông báo khi phải điều chỉnh |
| **Người sử dụng báo cáo** | Đọc trạng thái nguồn, kỳ và cảnh báo; phản hồi số liệu bất thường |

Không cần mỗi vai trò là một người khác nhau ở nhóm nhỏ, nhưng cần xác định **ai có quyền phê duyệt thay đổi số chính thức**, tách với người trực tiếp sửa ô công thức.

## 14. Checklist kiểm toán workbook trước khi phát hành

Có thể dùng checklist này cho từng chu kỳ hoặc mỗi lần đổi cấu trúc:

| Nhóm | Kiểm tra cụ thể | Tiêu chí đạt |
|---|---|---|
| **Định nghĩa KPI** | Tên, công thức, tiền tệ, grain, loại giao dịch | Được chủ nghiệp vụ xác nhận |
| **Kỳ và phạm vi** | 07–08/11/2026, UTC+07, CN01–CN03 | Đúng phạm vi, đủ ngày |
| **Nguồn có thẩm quyền** | POS và Plan v3 | Có bằng chứng xác minh |
| **External links** | Workbook Links/Edit Links và công thức ẩn/ngoài màn hình | Không dùng nguồn lỗi thời ngoài chính sách |
| **Defined names** | Name, Scope, Refers To, tình trạng tên ẩn | Không trỏ v2 hoặc bỏ dòng nguồn |
| **Queries & Connections** | Source path, params, credentials, load target | Đúng nguồn, refresh thành công |
| **Snapshot thủ công** | Tệp/batch nguồn, kỳ và trạng thái | Có provenance, không gắn nhãn dữ liệu live |
| **Pivot và Data Model** | Nguồn, cache, filter, relationship | Không mất/nhân dòng, cùng phạm vi KPI |
| **Bảo toàn dòng** | SaleID, số lượng dòng nguồn/đầu ra | Sáu SaleID duy nhất |
| **Bảo toàn tiền** | Tổng theo ngày/cửa hàng/toàn chuỗi | **1.740.000 VND** |
| **Mục tiêu** | CampaignID, PlanVersion, StoreID | Ba bản v3, tổng **1.850.000 VND** |
| **Variance** | Actual − Target, tổng theo cửa hàng | **−110.000 VND** |
| **Achievement** | SUM Actual / SUM Target | **94,05%** |
| **Độ mới** | source coverage khác query/Pivot refresh | Mốc đúng nghĩa, có log |
| **Phân quyền và bảo mật** | Tệp, query credentials, workbook được chia sẻ | Không lộ dữ liệu/bí mật ngoài quyền |
| **Phiên bản và công bố** | Changelog, người duyệt, file xuất | Có thể truy bản cũ/mới |

**Nguyên tắc chặn công bố:** Khi KPI trọng yếu vẫn dùng một **nguồn chưa được xác minh hoặc đã thay thế**, khi defined name thiếu dòng ảnh hưởng tổng, hoặc khi refresh báo cáo không đối soát được với nguồn, phải **khắc phục hoặc xin phê duyệt công bố sơ bộ có cảnh báo** theo chính sách tổ chức. Không gắn “PASS” chỉ vì Excel không hiện thông báo lỗi.

### 14.1. Thử ba kịch bản nhỏ trước khi bàn giao

1. **Thêm dòng mới vào tblSales:** xem tên/structured reference và Pivot có nhận đủ dòng hay không.
2. **Chọn bản mục tiêu v2 rồi v3 trên bản kiểm thử:** xem KPI đổi đúng từ **+90.000** sang **−110.000** và dashboard hiển thị đúng phiên bản.
3. **Giả lập refresh thất bại ở môi trường thử nghiệm:** xác minh báo cáo có giữ mốc lần thành công cuối và cảnh báo, không đổi timestamp thành “vừa cập nhật”.

Những kịch bản này nên thực hiện trên bản sao/test, không cố tình phá kết nối của bản đang được dùng để điều hành.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách phòng tránh |
|---|---|---|
| Chỉ tìm ô **#REF!** | Link v2 vẫn trả số hợp lệ | Kiểm tra nguồn/phiên bản được duyệt, không chỉ lỗi |
| Chỉ xem **Workbook Links** | Power Query, snapshot và Pivot có thể không hiện | Kiểm kê mọi đường phụ thuộc |
| Chọn **Update Links** mà không biết bản nguồn | Có thể lấy dữ liệu đang thử nghiệm hoặc chưa duyệt | Xác minh nguồn, version và điều kiện cập nhật |
| Dùng **Break Links** để xóa cảnh báo | Công thức biến thành snapshot, mất tính cập nhật | Chỉ làm khi chủ báo cáo chấp thuận đóng băng |
| Tin tên **ApprovedTarget** | Name có thể trỏ v2 | Kiểm tra Scope và Refers To |
| Không kiểm tra **worksheet-level name** | Công thức cùng tên đọc giá trị khác nhau giữa sheet | Lập danh sách cả Name và Scope |
| Dải tên cố định | Bỏ dòng S06, thiếu 180.000 VND | Table/structured refs và kiểm tra số dòng |
| Xóa tên cũ ngay | Làm hỏng công thức/biểu đồ/validation đang dùng | Dò phụ thuộc, thử trên bản sao |
| Dùng **INDIRECT** để nối chuỗi path | Khó kiểm tra nguồn, có thể lỗi khi workbook ngoài đóng | Ưu tiên kết nối/range có quản trị |
| Tạo query nhưng **load nhầm bảng** | Pivot vẫn đọc bảng cũ | Kiểm tra output/load target và nguồn Pivot |
| Chỉ xem giờ **Refresh All** | Nguồn có thể cũ hoặc query lỗi giữ cache | Coverage + log thành công + đối soát |
| Chỉ kiểm tra **MAX ngày** | Một giao dịch mới không chứng minh kỳ đầy đủ | Manifest/watermark và tổng kiểm soát |
| Tin vào PivotChart | Chart có thể vẽ cache cũ hoặc filter khác | Truy ngược Pivot và filter đến Raw |
| Trộn mục tiêu v2 và v3 | Mẫu số bị cộng hai phiên bản | Khóa CampaignID + PlanVersion + StoreID |
| AVG tỷ lệ hoàn thành ba cửa hàng | Sai tỷ lệ tổng có trọng số khác nhau | SUM Actual / SUM Target |
| IFERROR(...,0) cho tất cả | Thiếu target hoặc lỗi nguồn thành 0 giả | Phân loại lỗi và đánh dấu chưa xác minh |
| Chỉ kiểm tra KPI headline | Hai lỗi có thể bù nhau | Kiểm tra tử số, mẫu số, số dòng và nhóm |
| Âm thầm sửa bản đã công bố | Không biết vì sao số lịch sử đổi | Phát hành version điều chỉnh và thông báo |

## 16. Bài tập thực hành

Dùng duy nhất bộ dữ liệu giả định ở mục 2 và các thông tin giả định của bài. Các câu sau mô tả các lỗi **độc lập** trừ khi đề nói rõ đang kết hợp.

### Bài 1 — Phân loại phụ thuộc

Một workbook có:

- Công thức trên Dashboard trỏ **CampaignTargets_v2.xlsx**.
- Defined name **SalesAmountRange** trỏ **D2:D6** trên một bảng có sáu dòng D2:D7.
- Query **qSales** đọc một tệp CSV qua **File.Contents**.
- PivotTable lấy dữ liệu từ bảng đã load.
- Một hyperlink dẫn đến trang hướng dẫn công ty.

Hãy phân loại từng mục: **external workbook formula, defined name, external query/connection, Pivot cache hay hyperlink**. Mục nào có thể không hiện trong danh sách Workbook Links nhưng vẫn làm KPI bị cũ?

### Bài 2 — Chứng minh một liên kết đang hoạt động nhưng sai

Với Actual ba cửa hàng **900.000, 500.000, 340.000 VND**:

1. Tính tổng Actual.
2. Tính tổng Target v2 và v3.
3. Tính variance và Achievement theo từng bản.
4. Giải thích tại sao một công thức không báo lỗi vẫn phải bị đánh dấu **VALID_BUT_OBSOLETE**.
5. Đề xuất hai bằng chứng xác minh bản v3 thực sự được phê duyệt.

### Bài 3 — Rà soát Name Manager và scope

Giả sử **SalesAmountRange** là name cấp workbook, Refers To **='01_Raw_Sales'!$D$2:$D$6**. Table có sáu dòng, PaidVND tại D2:D7.

1. SUM(SalesAmountRange) bằng bao nhiêu?
2. Thiếu dòng nào và số tiền bao nhiêu?
3. Đề xuất công thức thay thế dùng Table.
4. Nếu có hai name **CampaignPeriodStart** ở scope workbook và 03_Calculations, vì sao hai công thức cùng chữ có thể trả kết quả khác nhau?
5. Vì sao không nên xóa name trước khi kiểm tra các công thức và chart sử dụng nó?

### Bài 4 — Kiểm tra nguồn cũ trong Power Query

Một người báo **“Refresh All thành công lúc 09:00”**, nhưng qSales đang đọc **sales_campaign_2026-10-31_11-01.csv** thay vì tệp chiến dịch ngày 07–08/11.

1. Đây là lỗi của source identity, coverage hay refresh? Có thể thuộc nhiều nhóm không?
2. Làm thế nào xác nhận query đã load vào Table mà PivotTable đang dùng?
3. Vì sao MAX(BusinessDate) không tự chứng minh nguồn đầy đủ?
4. Nêu ít nhất ba trường metadata cần có trước khi kết luận dữ liệu đúng kỳ.

### Bài 5 — Hai lỗi cùng tồn tại

Workbook vừa dùng **SalesAmountRange = D2:D6**, vừa lấy **mục tiêu v2**.

1. Tính Actual sai do thiếu dòng và Target sai.
2. Tính Variance và Achievement từ hai số sai.
3. So với **Actual đúng + Target v3**, chỉ ra chênh tuyệt đối của từng thành phần.
4. Vì sao một tỷ lệ gần kết quả đúng **không phải bằng chứng đối soát đạt**?

### Bài 6 — Viết công thức Excel kiểm tra

Trên Audit_Log: B2 = 07/11/2026, C2 = 08/11/2026, B3 = CMP1107, C3 = v3. Sheet Report ô A8 = CN01.

1. Viết **COUNTIFS** đếm dòng PAID trong kỳ.
2. Viết **SUMIFS** doanh thu PAID trong kỳ.
3. Viết **COUNTIFS** kiểm tra mỗi CampaignID + PlanVersion + StoreID có đúng một target.
4. Viết công thức lấy TargetVND của CN01 theo ba điều kiện, **không tự chọn** khi kết quả 0 hoặc nhiều hơn 1.
5. Nêu vì sao không nên dùng IFERROR(...,0) cho bước tra mục tiêu.

### Bài 7 — Kiểm tra Pivot và quyết định sửa lỗi

Nguồn tblSales đã có đủ sáu dòng **1.740.000 VND** nhưng PivotChart chỉ hiển thị tổng **1.560.000 VND**.

1. Nêu ít nhất bốn nguyên nhân khả dĩ.
2. Lập thứ tự kiểm tra từ nguồn đến chart.
3. Khi xác minh Pivot cache cũ, cần làm gì để cập nhật?
4. Khi nào cần ghi bản điều chỉnh thay vì âm thầm thay chart?
5. Có nên ngắt hết external links để tránh cảnh báo mở file không?

### Bài 8 — Lập biên bản kiểm toán và quy tắc công bố

Hãy lập một bảng ba dòng cho:

- Liên kết mục tiêu v2 đã bị thay thế.
- Name SalesAmountRange bỏ dòng mới.
- qSales không có log xác nhận coverage mới.

Mỗi dòng cần có: **đối tượng, nguồn hiện tại, nguồn yêu cầu, trạng thái, tác động, người phụ trách, bằng chứng và bước xử lý**. Đề xuất điều kiện **PASS / BLOCK / PROVISIONAL** cho báo cáo trước khi gửi quản lý.

## 17. Gợi ý tự đối chiếu

### Bài 1

- Công thức lấy ô trong **CampaignTargets_v2.xlsx** là **external workbook formula**.
- **SalesAmountRange** là **defined name**, có thể tồn tại và sai mà không phải external link.
- **qSales** là **query/connection**; Source path nằm trong Power Query.
- PivotTable/PivotChart có thể dùng **cache** cần refresh.
- Hyperlink chỉ dẫn trang hướng dẫn thường **không phải dependency tính KPI**.
- Cả query, name, Pivot và dữ liệu dán tĩnh đều có thể tạo số cũ dù Workbook Links trống.

### Bài 2

- Actual = **1.740.000 VND**.
- Target v2 = **1.650.000**, variance = **+90.000**, Achievement ≈ **105,45%**.
- Target v3 = **1.850.000**, variance = **−110.000**, Achievement ≈ **94,05%**.
- Link cũ vẫn trả số nhưng **không còn nguồn có thẩm quyền**. Cần bằng chứng như **biên bản/phê duyệt từ Finance** và **bảng kế hoạch có đúng CampaignID, thời gian hiệu lực, version, tổng/chi tiết**; chỉ tên “v3” chưa đủ.

### Bài 3

- SUM(D2:D6) = **1.560.000 VND**.
- Thiếu dòng **S06, CN03 ngày 08/11, 180.000 VND**.
- Với bộ mẫu tất cả PAID, **=SUM(tblSales[PaidVND])** trả **1.740.000**; nếu có nhiều trạng thái, dùng **SUMIFS** theo KPI.
- Name cấp sheet có thể được ưu tiên trong sheet đó so với name cấp workbook cùng tên. Cần kiểm tra **Scope + Refers To**.
- Xóa name khi chưa dò dependents có thể làm công thức hoặc chart đang sử dụng bị hỏng.

### Bài 4

- Query **refresh có thể thành công về kỹ thuật** nhưng **source identity sai**, nên **coverage không đúng yêu cầu**. Cần xem Query Source/parameter, load target, công thức và Pivot source.
- MAX ngày chỉ chứng minh có ít nhất một bản ghi tại mốc đó, không chứng minh các cửa hàng hoặc giao dịch trước mốc đã đủ.
- Metadata gồm **source file/version, report period, verified coverage, query refresh completed, số dòng/tổng kiểm soát và trạng thái chất lượng**.

### Bài 5

- Actual sai = **1.560.000 VND**, Target v2 = **1.650.000 VND**.
- Variance sai = **−90.000 VND**, Achievement sai ≈ **94,55%**.
- Actual đúng = **1.740.000** (tăng **180.000** so số sai); Target v3 = **1.850.000** (tăng **200.000**); Variance đúng **−110.000**, Achievement đúng **94,05%**.
- Tỷ lệ sai và đúng gần nhau vì **cả tử số và mẫu số đều bị thay**, không phải hai nguồn đã đối soát đạt.

### Bài 6

- COUNTIFS và SUMIFS theo kỳ có mẫu ở mục **10.1**, lần lượt **6 dòng** và **1.740.000 VND**.
- Kiểm tra target bằng **COUNTIFS(CampaignID, B3; PlanVersion, C3; StoreID, A8)**, kết quả **1**.
- Dùng **IF(MatchCount<>1,NA(),XLOOKUP(...))** như mục **10.3**; CN01 v3 trả **950.000 VND**.
- Không đổi thiếu mục tiêu thành 0 vì sẽ làm **variance và achievement** không còn đúng nghĩa.

### Bài 7

- Các nguyên nhân: **Pivot cache chưa refresh**, vùng nguồn dừng ở hàng 6, Pivot đang lọc mất S06, Pivot lấy **SalesAmountRange** chỉ có 5 dòng, hoặc chart là bản sao tĩnh.
- Kiểm theo chuỗi **tệp/nguồn → query → tblSales → Pivot source/cache/filter → PivotChart → Dashboard**.
- Khi đã xác minh nguồn đúng, refresh Pivot và kiểm tra tổng **1.740.000 VND**, rồi kiểm tra version công bố.
- Bản điều chỉnh cần có khi thay đổi KPI đã phát hành hoặc quyết định quản lý; không dùng **Break Links** đại trà vì sẽ mất cơ chế cập nhật/lineage.

### Bài 8

- Link v2: **VALID_BUT_OBSOLETE**, tác động 200.000 VND lên variance; Finance xác nhận v3, BI đổi nguồn và đối soát.
- SalesAmountRange: **RANGE_INCOMPLETE**, tác động 180.000 VND; BI xác minh dependents và chuyển structured reference.
- qSales không có bằng chứng coverage: **UNVERIFIED**, chưa đủ cơ sở gắn nhãn dữ liệu đã chốt; Data Ops cung cấp manifest/watermark/log.
- **PASS** khi tất cả nguồn trọng yếu đã xác minh, tổng tiền và target khớp, Pivot/Report cùng version; **BLOCK** khi nguồn sai hoặc không đối soát được; **PROVISIONAL** chỉ khi chính sách cho phép phát hành có cảnh báo, người phê duyệt và tác động được ghi rõ.

**Ghi nhớ:** Kiểm toán bảng tính BI không dừng ở việc tìm các ô có dấu **#REF!**. Cần truy đến **tệp, phiên bản, khoảng dữ liệu, defined name, Power Query và Pivot cache** thực sự đứng sau mỗi KPI; đồng thời xác minh **mốc nguồn bao phủ khác với thời điểm refresh**. Một liên kết vẫn hoạt động có thể đọc bản kế hoạch cũ; một tên có vẻ hợp lệ có thể bỏ dòng mới; hai sai sót có thể bù nhau tạo tỷ lệ gần đúng. Chỉ công bố báo cáo khi **đường đi số liệu có thể truy vết, tiền được đối soát ở đúng phạm vi và các thay đổi được ghi phiên bản có kiểm soát**.





