# So sánh chênh lệch với kỳ trước và kiểm tra kỳ bị thiếu

Trong **Business Intelligence (BI)**, câu hỏi “Tháng này tăng hay giảm so với tháng trước?” tưởng đơn giản nhưng rất dễ gây sai lệch khi dữ liệu **thiếu một kỳ, chưa nạp đủ hoặc có doanh số thực sự bằng 0**. Một PivotTable có thể tính chênh lệch rất nhanh bằng **Show Values As → Difference From** và **% Difference From**; tuy nhiên, thao tác đó không tự kiểm tra kỳ trước có đúng là **tháng liền kề trên lịch** hay dữ liệu của tháng đó đã **hoàn tất** hay chưa.

Bài học thuộc chương **PivotTable và PivotChart** của module `BUSINESS_INTELLIGENCE`, nơi chuẩn hóa chỉ số, mô hình dữ liệu, kiểm tra số liệu và tổ chức cập nhật báo cáo cần đi cùng nhau. Nội dung hướng dẫn thao tác trong **Excel**, giải thích giới hạn của phép so kỳ trước và cách đối soát trước khi dùng kết quả trên bảng điều khiển hoặc chuyển sang Power BI, Tableau và Looker.

Sau bài học, bạn có thể:

- Tính **chênh lệch tuyệt đối** và **tỷ lệ biến động so kỳ trước** bằng PivotTable mà không sửa các ô dữ liệu nguồn.
- Thiết lập **Base field** và **Base item = (previous)** đúng thứ tự tháng, tránh so sai năm hoặc sai kỳ.
- Phân biệt **không có dòng dữ liệu**, **dòng đã chốt có giá trị 0**, **kỳ chưa chốt** và **kỳ nằm ngoài phạm vi báo cáo**.
- Xây **bảng lịch × đơn vị** cùng cờ hoàn tất để chặn phép so sánh không hợp lệ, kể cả khi PivotTable vẫn hiển thị số.
- Dựng PivotChart không biến kỳ thiếu thành 0, đối soát kết quả và kiểm thử sau mỗi lần Refresh.

## 1. Định nghĩa chính xác phép so sánh kỳ trước

Giả định KPI là **doanh số sau chiết khấu của giao dịch bán hợp lệ**, đơn vị **triệu VND**. Mỗi tháng được nhận diện bằng **ngày đầu tháng thực sự là kiểu Date của Excel**, ví dụ `DATE(2026,3,1)` để biểu diễn **tháng 03/2026**.

Với cửa hàng `s` và tháng `m`, quy ước:

- **Doanh số tháng:** `Sales(s,m)` là tổng của các giao dịch đã đủ điều kiện và đã xác nhận đầy đủ trong tháng.
- **Kỳ trước liền kề:** `PrevMonth(m) = EDATE(m,-1)`, ví dụ 04/2026 phải so với **03/2026**, không phải “dòng trước đang hiện”.
- **Chênh lệch tuyệt đối:** `Delta(s,m) = Sales(s,m) - Sales(s,PrevMonth(m))`, đơn vị **triệu VND**.
- **Biến động phần trăm:** `ChangePct(s,m) = Delta(s,m)/Sales(s,PrevMonth(m)) × 100%`, chỉ khi hai tháng **đủ dữ liệu** và mẫu số kỳ trước **khác 0**.

Trong thực tế, cần thêm điều kiện **cùng phạm vi** (cửa hàng, kênh, tiền tệ, tập giao dịch hợp lệ) và **cùng phiên bản KPI**. Nếu mô hình nguồn tháng 3 có thiếu giao dịch, một kết quả dương của tháng 4 so với tháng 3 không đủ để kết luận tháng 4 tăng trưởng thật.

| Câu hỏi | Phép đo cần trình bày | Không được nhầm với |
|---|---|---|
| Tháng 4 bán nhiều hơn tháng 3 bao nhiêu tiền? | `Sales_Apr - Sales_Mar` (**triệu VND**). | Tổng tháng 4 hoặc chênh so kế hoạch. |
| Tháng 4 tăng bao nhiêu phần trăm? | `(Sales_Apr / Sales_Mar - 1) × 100%` khi mẫu số khác 0. | **Điểm phần trăm** của một tỷ lệ khác. |
| Tháng 4 đã hoàn tất chưa? | Trạng thái pipeline, kiểm soát số dòng và ngày chốt. | Thấy có số trên PivotTable. |
| Tháng 3 không có dòng, có phải doanh số 0? | Chỉ kết luận 0 nếu nguồn xác nhận hoàn tất và chỉ số thực bằng 0. | Ô trống, ô ẩn hoặc phần tử bị bỏ khỏi Pivot. |
| Tháng 4 cần so với tháng nào? | Tháng 3 theo lịch chuẩn. | Mục xuất hiện gần nhất trong Pivot. |

**Cảnh báo quan trọng:** `Difference From` và `% Difference From` là **các cách hiển thị lại cùng số đo** dựa trên cấu trúc Pivot. Chúng không chứng minh dữ liệu đã hoàn tất, không tự thiết lập quy tắc kỳ tài chính và không phân biệt ô 0 thật với kỳ bị thiếu.

## 2. Bộ dữ liệu giả định để tự thực hành

Toàn bộ ví dụ dưới đây là **dữ liệu học tập giả định**, không phải kết quả kinh doanh của một tổ chức có thật. Doanh nghiệp có ba cửa hàng **A, B, C**, xem bốn tháng từ **01/2026 đến 04/2026**. Thời điểm báo cáo là **03/05/2026, 08:00 (Asia/Ho_Chi_Minh)**. Mỗi bản ghi doanh số là một tổng **tháng × cửa hàng** và đã dùng chung công thức doanh số hợp lệ.

### 2.1. Bảng doanh số thực tế `SalesFact`

Tạo worksheet `Data`, nhập đúng bảng dưới đây ở vùng `A1:C12`, rồi chọn vùng và nhấn **Ctrl+T** (xác nhận có tiêu đề) để tạo Excel Table tên **`SalesFact`**.

| Hàng | `month_start` | `store` | `net_sales` (triệu VND) |
|---:|---|---|---:|
| 2 | 2026-01-01 | A | 100 |
| 3 | 2026-01-01 | B | 80 |
| 4 | 2026-01-01 | C | 50 |
| 5 | 2026-02-01 | A | 120 |
| 6 | 2026-02-01 | B | 100 |
| 7 | 2026-02-01 | C | **0** |
| 8 | 2026-03-01 | A | 90 |
| 9 | 2026-03-01 | C | 70 |
| 10 | 2026-04-01 | A | 150 |
| 11 | 2026-04-01 | B | 130 |
| 12 | 2026-04-01 | C | 60 |

**Quan trọng:** tháng **03/2026 không có dòng B** trong `SalesFact`, vì dữ liệu của B chưa nạp đủ. Ngược lại, tháng **02/2026 của C có một dòng 0 đã được xác minh đầy đủ**. Hai trạng thái hoàn toàn khác nhau dù một số cách hiển thị PivotTable có thể khiến chúng cùng trông như ô trống/0.

Các ô cột A phải là **ngày Excel thật**, không phải văn bản `"2026-01-01"`. Có thể nhập `=DATE(2026,1,1)`, `=DATE(2026,2,1)`... rồi dán giá trị, sau đó định dạng hiển thị `mm/yyyy`; dùng ngày đầu tháng làm khóa để Excel vẫn phân biệt 01/2026 với 01/2027. Cột `net_sales` là số, không chứa chuỗi “triệu”.

### 2.2. Bảng trạng thái đầy đủ `Coverage`

Để biết **những cửa hàng/tháng đáng lẽ phải có dữ liệu**, tạo worksheet `CoverageSheet` với `A1:C13`, chuyển thành Excel Table tên **`Coverage`**:

| `month_start` | `store` | `load_status` |
|---|---|---|
| 2026-01-01 | A | COMPLETE |
| 2026-01-01 | B | COMPLETE |
| 2026-01-01 | C | COMPLETE |
| 2026-02-01 | A | COMPLETE |
| 2026-02-01 | B | COMPLETE |
| 2026-02-01 | C | COMPLETE |
| 2026-03-01 | A | COMPLETE |
| 2026-03-01 | **B** | **PENDING** |
| 2026-03-01 | C | COMPLETE |
| 2026-04-01 | A | COMPLETE |
| 2026-04-01 | B | COMPLETE |
| 2026-04-01 | C | COMPLETE |

Đây là **danh sách kỳ × đơn vị được mong đợi**, gồm **12 tổ hợp**. `SalesFact` có **11 dòng**: thiếu đúng **B/03/2026**, và `Coverage` giải thích lý do là `PENDING`. `COMPLETE` nghĩa là nguồn đã được kiểm tra theo quy tắc chốt kỳ; **không chỉ** là có một dòng trong bảng nguồn. Trong sản xuất, trạng thái này nên đến từ hệ thống kiểm soát pipeline, không được suy ra một cách máy móc từ việc có/không có bản ghi.

### 2.3. Tổng nguồn để đối soát

| Tháng | A | B | C | Tổng những dòng đã nạp | Đủ 3/3 cửa hàng? |
|---|---:|---:|---:|---:|---|
| 01/2026 | 100 | 80 | 50 | **230** | Có |
| 02/2026 | 120 | 100 | **0** | **220** | Có |
| 03/2026 | 90 | **chưa có** | 70 | **160** | **Không — chỉ 2/3** |
| 04/2026 | 150 | 130 | 60 | **340** | Có |

`160` là tổng **hai dòng đã nạp** trong tháng 3, **không phải doanh số đầy đủ toàn công ty**. Không lấy 160 để tính “toàn công ty tháng 4 tăng 112,5%”; một phần tháng 3 còn thiếu nên tỷ lệ ấy không hợp lệ. Tháng 2 có dòng C = 0 nhưng **vẫn đủ 3/3**.

## 3. Tạo PivotTable cơ bản theo đúng lịch tháng

Đặt con trỏ trong Table `SalesFact` → **Insert → PivotTable** → tạo PivotTable trên worksheet mới tên `Pivot`. Trong danh sách trường, thiết lập:

| Vùng Pivot | Trường | Mục đích |
|---|---|---|
| **Rows** | `store` rồi `month_start` | Xem từng cửa hàng theo thứ tự tháng. |
| **Values** | `net_sales` (Sum) | Tổng doanh số của từng cửa hàng/tháng. |
| **Filters** (tùy chọn) | Không cần cho ví dụ cơ sở | Tránh lọc mất một tháng mà không nhận ra. |

Đảm bảo vùng Values ghi **Sum of net_sales**, không phải **Count of net_sales**. Nếu Excel tự chọn Count, kiểm tra cột tiền có số nhập dạng văn bản hoặc ô không hợp lệ; chọn **Value Field Settings → Summarize Values By → Sum** sau khi đã làm sạch nguồn.

**Nếu Excel tự Group cột ngày** thành Years, Quarters hoặc Months, cần kiểm tra cấu trúc trường. Vì `month_start` đã là **ngày đầu mỗi tháng**, có thể **Ungroup** và dùng trực tiếp trường Date đó để có đúng một item/tháng; hoặc dùng **Years + Months** từ bảng lịch với khóa năm-tháng bảo đảm. Chỉ dùng nhãn tháng như “Jan”, “Feb” mà bỏ năm sẽ trộn dữ liệu của các năm khác nhau khi nguồn mở rộng.

Sắp `month_start` **tăng theo thời gian thực**. Không sắp theo doanh số từ lớn xuống nhỏ khi dùng `(previous)`, vì “phần tử trước” trong bảng sắp khác thứ tự thời gian có thể không còn là kỳ trước theo lịch. Định dạng số tiền rõ **triệu VND** và chèn nhãn kỳ báo cáo.

### 3.1. Những gì Pivot ban đầu cho thấy

Ở cấp `store × month_start`, số doanh số xuất hiện như bảng ở mục 2.3. Với cửa hàng B, tháng 3 **không có dòng trong fact** nên tùy bố cục và thiết lập hiển thị, nó có thể không xuất hiện như một item con hoặc hiện ô trống. **Không lấy cách Excel hiển thị để khẳng định doanh số B/03 bằng 0.**

Ở cấp toàn doanh nghiệp, Pivot có thể hiển thị **160** cho tháng 3 vì đã cộng A và C; đây là **tổng nguồn chưa đầy đủ**. PivotTable không tự đọc ý nghĩa `PENDING` ở bảng `Coverage` nếu ta chưa đưa logic kiểm tra vào quy trình báo cáo.

## 4. Hiển thị chênh lệch và tỷ lệ chênh lệch bằng PivotTable

Trong PivotTable, kéo trường **`net_sales` vào Values ba lần** để có ba bản sao của cùng số đo. Có thể đặt các tên hiển thị: **Thực hiện (triệu VND)**, **Chênh kỳ trước (triệu VND)**, **Biến động kỳ trước (%)**.

### 4.1. Bản sao thứ nhất — Giá trị gốc

Giữ **Value Field Settings → Show Values As → No Calculation** (hiển thị Sum bình thường). Trường này cần luôn hiện để người đọc đối chiếu được tử số và mẫu số, thay vì chỉ thấy “+20%”.

### 4.2. Bản sao thứ hai — Difference From

Nhấp phải một ô thuộc bản sao thứ hai → **Show Values As → More Options...** (hoặc **Value Field Settings → Show Values As**):

1. Chọn **Difference From**.
2. **Base field:** chọn trường thời gian `month_start` (hoặc trường tháng đúng trong lịch nếu Pivot đang group).
3. **Base item:** chọn **`(previous)`**.
4. Định dạng Number phù hợp đơn vị **triệu VND**, giữ dấu `+`/`−` nếu muốn chỉ rõ hướng.

Về mặt ý nghĩa, Pivot dùng **giá trị của item hiện tại trừ item đứng trước trong Base field**. Khi Base field có chuỗi tháng đầy đủ và tăng dần, đó chính là so tháng liền trước. Khi tháng **bị thiếu**, item “đứng trước” **không tự bảo đảm** là tháng liền kề trên lịch, nhất là nếu toàn bộ tháng đã biến mất khỏi tập item. Không dùng kết quả này làm chứng cứ hoàn tất kỳ.

### 4.3. Bản sao thứ ba — % Difference From

Lặp lại cấu hình nhưng chọn **`% Difference From`**, `Base field = month_start`, `Base item = (previous)`. Định dạng **Percentage**, ví dụ hai chữ số thập phân.

Nếu hai kỳ đều đầy đủ và **giá trị kỳ trước khác 0**, đây là tỷ lệ **(hiện tại − trước) / trước**. Khi kỳ trước bằng **0 thật**, phần trăm không xác định theo công thức thông thường; Excel có thể hiển thị lỗi, trống hoặc ký hiệu khác tùy cách xử lý dữ liệu, định dạng và phiên bản. **Không diễn giải ô đó thành tăng trưởng 0%, 100% hay vô cực.**

### 4.4. Khi nào `(previous)` đáng tin?

Một kết quả so kỳ trước chỉ đủ điều kiện công bố khi đồng thời thỏa:

1. Tháng hiện tại và tháng kỳ trước được xác định theo **cùng một lịch chuẩn**.
2. **Cả hai kỳ đều đầy đủ** với **cùng tập cửa hàng/kênh** cần so.
3. Trường tháng có **đủ các kỳ liên tiếp** và sắp theo thời gian.
4. Không có bộ lọc nào làm một kỳ biến mất hoặc làm hai phía có **phạm vi khác nhau**.
5. Với % tăng trưởng, **mẫu số kỳ trước phải khác 0**.

Trong ví dụ, các điều kiện đó chỉ đúng cho **một số ô** của Pivot, không đúng cho tất cả. Vì vậy bước đối chiếu trong mục tiếp theo là bắt buộc.

## 5. Tính kết quả đúng và nhận diện các ô không được so

### 5.1. So từng cửa hàng với tháng liền kề

| Cửa hàng | Kỳ | Doanh số kỳ này | Doanh số tháng trước đã xác minh | Chênh tuyệt đối | Biến động % | Trạng thái |
|---|---|---:|---:|---:|---:|---|
| A | 01/2026 | 100 | — | — | — | Không có tháng 12/2025 trong phạm vi bài. |
| A | 02/2026 | 120 | 100 | **+20** | **+20,00%** | Hợp lệ. |
| A | 03/2026 | 90 | 120 | **−30** | **−25,00%** | Hợp lệ. |
| A | 04/2026 | 150 | 90 | **+60** | **+66,67%** | Hợp lệ. |
| B | 01/2026 | 80 | — | — | — | Không có kỳ trước trong phạm vi bài. |
| B | 02/2026 | 100 | 80 | **+20** | **+25,00%** | Hợp lệ. |
| B | 03/2026 | **chưa có** | 100 | **N/A** | **N/A** | **PENDING**: kỳ hiện tại thiếu. |
| B | 04/2026 | 130 | **chưa có** | **N/A** | **N/A** | Kỳ trước 03/2026 thiếu. |
| C | 01/2026 | 50 | — | — | — | Không có kỳ trước trong phạm vi bài. |
| C | 02/2026 | **0** | 50 | **−50** | **−100,00%** | Hợp lệ: **0 thật**. |
| C | 03/2026 | 70 | **0** | **+70** | **N/A** | Chênh tiền hợp lệ; **mẫu số bằng 0**. |
| C | 04/2026 | 60 | 70 | **−10** | **−14,29%** | Hợp lệ. |

Ở B/04, nếu một báo cáo **vô tình** so 130 của tháng 4 với 100 của tháng 2, nó sẽ hiển thị **+30 triệu (+30%)**. Đây là **so hai tháng không liền kề**; phải đánh dấu sai và **không công bố** là chênh lệch so tháng trước. Tùy dữ liệu Pivot có những item nào, bộ lọc, bố cục và cách hiện item thiếu, Excel có thể cho ô trống hoặc hiển thị phép so khác; không dựa vào một kết quả UI cụ thể để suy ra tính đúng.

**C/03** minh họa giới hạn của tỷ lệ phần trăm: 70 so với 0 cho chênh tuyệt đối **+70 triệu VND**, nhưng tỷ lệ `(70−0)/0` **không xác định**. Nếu cần báo cáo hoạt động phục hồi, có thể dùng nhãn **“Từ nền 0 lên 70”**, không bịa **+100%**.

### 5.2. So ở cấp toàn công ty

| Tháng | Tổng doanh số đã nạp | Độ đầy đủ | Có thể so với tháng trước? | Kết quả hợp lệ |
|---|---:|---|---|---|
| 01/2026 | 230 | 3/3 `COMPLETE` | Chưa có 12/2025 trong bài | Không tính. |
| 02/2026 | 220 | 3/3 `COMPLETE` | **Có** (01/2026 cũng đầy đủ) | **−10 triệu, −4,35%**. |
| 03/2026 | **160** | **2/3**, B `PENDING` | **Không** | Không gọi 160 là tổng công ty hoàn tất. |
| 04/2026 | 340 | 3/3 `COMPLETE` | **Không**, vì 03/2026 thiếu | Không tính MoM toàn công ty. |

Phép tính tháng 2 là `220−230 = −10` triệu và `−10/230 × 100% ≈ −4,35%`. **Không lấy tổng tháng 4 là 340 trừ 160 của tháng 3 rồi tuyên bố tăng +180 triệu (+112,5%)**: giá trị tháng 3 chỉ chứa A+C. Nếu cố ý so **tập cửa hàng chung A+C** từ tháng 3 sang tháng 4 thì kết quả `210−160 = +50 triệu (+31,25%)`, nhưng phải đặt tên báo cáo rõ **“A+C, không gồm B”**, không gọi là chỉ số toàn công ty.

## 6. Kiểm tra kỳ bị thiếu: từ danh sách kỳ × đơn vị đến trạng thái nguồn

Một Pivot thông thường được tạo từ **các dòng đang có**. Để phát hiện dòng **đáng lẽ có nhưng chưa xuất hiện**, cần một nguồn **danh sách kỳ × đơn vị được kỳ vọng** — ở đây chính là Table `Coverage` với 12 dòng.

### 6.1. Phân biệt bốn trạng thái

| Tình huống | Có dòng doanh số? | Trạng thái nguồn | Cách xử lý KPI |
|---|---|---|---|
| **Đầy đủ, doanh số dương** | Có, ví dụ A/03 = 90. | `COMPLETE` | Có thể so khi kỳ trước cũng đủ. |
| **Đầy đủ, doanh số bằng 0** | Có, ví dụ C/02 = 0. | `COMPLETE` | Chênh tuyệt đối có nghĩa; % phụ thuộc mẫu số. |
| **Chưa có dữ liệu/đang nạp** | Không có B/03. | `PENDING` | Không tự đổi thành 0; không so B/03 hoặc B/04. |
| **Không có kỳ trước trong phạm vi** | Không có 12/2025 trong bài. | `NO_PRIOR` theo báo cáo | Không tính hoặc mở rộng nguồn về 12/2025. |

Một tháng không xuất hiện trên trục thời gian cũng có thể do người dùng **lọc mất**, do Pivot cache giữ/bỏ item cũ, do sai kiểu Date hoặc do **không có giao dịch nhưng nguồn đã chốt bằng 0**. Vì vậy **thiếu item trong Pivot không đủ để phân loại nguyên nhân**. Cần kiểm tra định nghĩa cửa hàng hoạt động, lịch tháng và trạng thái pipeline.

### 6.2. Bật hiển thị tháng không có dữ liệu là chưa đủ

Trong một số bố cục PivotTable, có tùy chọn **Field Settings → Layout & Print → Show items with no data** hoặc tùy chọn tương đương khi dùng Data Model/bảng lịch. Nó có thể giúp hiện những tháng có trong danh mục nhưng không có fact. Tuy nhiên:

- Nếu **tháng 3 hoàn toàn không có trong nguồn hoặc danh mục tháng**, tùy chọn không thể tự chứng minh tháng đó đáng lẽ phải tồn tại; cần **bảng lịch đầy đủ**.
- Nếu một ô không có số, **PivotTable Options → Layout & Format → For empty cells show: 0** chỉ thay **cách trình bày**, không biến `PENDING` thành số 0 đã xác nhận.
- Việc Pivot vẫn có một **item tháng 3** không chứng minh **mọi cửa hàng** đã nạp đủ tháng 3.
- Khi đổi kỳ, mở/đóng cửa hàng hoặc dùng lịch tài chính, danh sách tổ hợp kỳ × đơn vị cần phản ánh những đơn vị **thực sự được kỳ vọng** trong mỗi kỳ.

**Quy tắc kiểm soát:** hệ thống dữ liệu xác định **kỳ nào cần xuất hiện và kỳ nào đã chốt**; Pivot chỉ giúp trình bày và tương tác trên kết quả được phép công bố.

## 7. Lập bảng kiểm tra kỳ trước trong Excel

Để không phụ thuộc vị trí item đang hiển thị trong Pivot, mở rộng Table `Coverage` với các cột:

```text
A month_start       (ngày đầu tháng; Date)
B store             (mã cửa hàng)
C load_status       (COMPLETE hoặc PENDING)
D current_sales     (giá trị khi nguồn đã chốt)
E prior_month       (tháng liền trước đúng lịch)
F prior_status      (trạng thái tháng liền trước của cùng cửa hàng)
G prior_sales       (giá trị kỳ trước khi nguồn đã chốt)
H delta             (chênh tuyệt đối)
I delta_pct         (biến động tỷ lệ, định dạng Percentage)
J comparison_state  (trạng thái phép so)
```

Trong ví dụ, tất cả dòng của Table `Coverage` có mặt vì đó là **12 tổ hợp được mong đợi**, kể cả B/03 không có trong `SalesFact`. `SalesFact` được cam kết là **một dòng trên mỗi khóa `(month_start, store)` khi `COMPLETE`**. Các công thức dưới đây sử dụng dấu `,` phân cách đối số; một số cấu hình Excel cần dấu `;`.

### 7.1. Lấy giá trị kỳ hiện tại khi đã chốt

Tại ô `CoverageSheet!D2`, nhập:

```excel
=IF(C2<>"COMPLETE","",
   IF(COUNTIFS(SalesFact[month_start],A2,SalesFact[store],B2)<>1,
      "SOURCE_ERROR",
      SUMIFS(SalesFact[net_sales],SalesFact[month_start],A2,SalesFact[store],B2)))
```

`COUNTIFS` kiểm tra **đúng một dòng** ở grain tháng × cửa hàng; nếu không có dòng hoặc có hai dòng, trả `SOURCE_ERROR` thay vì cộng nhầm. Dòng B/03 có trạng thái `PENDING` nên `current_sales` để **trống có chủ đích**, không phải 0. Dòng C/02 `COMPLETE`, có một dòng fact giá trị 0, nên trả **số 0 hợp lệ**.

**Giới hạn áp dụng:** công thức kiểm tra `COUNTIFS(...)=1` chỉ hợp lý khi đầu vào là **bảng tổng hợp tháng/cửa hàng một dòng một khóa**. Nếu nguồn là fact giao dịch nhiều dòng/tháng, phải tổng hợp về grain này hoặc thay điều kiện bằng kiểm tra số bản ghi/độ đầy đủ đúng của pipeline, không đòi mỗi tháng chỉ có một giao dịch.

### 7.2. Xác định tháng liền kề bằng lịch, không dùng vị trí dòng

Tại `CoverageSheet!E2`:

```excel
=EDATE(A2,-1)
```

Vì `A2` luôn là **ngày đầu tháng**, `EDATE` đi từ 04/2026 về **03/2026**, từ 01/2026 về **12/2025**. Không dùng phép trừ `30` ngày vì tháng có 28, 29, 30, 31 ngày. Khi doanh nghiệp dùng lịch tài chính 4-4-5, phải tra bằng **mã kỳ/khóa lịch tài chính**, không dùng `EDATE` theo tháng dương.

### 7.3. Tra trạng thái kỳ trước của đúng cửa hàng

Tại `CoverageSheet!F2`:

```excel
=XLOOKUP(1,
    (Coverage[month_start]=E2)*(Coverage[store]=B2),
    Coverage[load_status],"NO_PRIOR")
```

Hai điều kiện `(tháng trước, cửa hàng)` phải đồng thời đúng. Công thức trả `COMPLETE`, `PENDING`, hoặc `NO_PRIOR` nếu kỳ trước không thuộc bảng kỳ vọng. Vì `Coverage` phải có **một dòng/khóa**, cần kiểm tra trùng khóa riêng; `XLOOKUP` có thể lấy dòng đầu khi quyền/kỳ bị trùng và che lỗi chất lượng dữ liệu.

### 7.4. Tra doanh số kỳ trước nếu có thể kiểm chứng

Tại `CoverageSheet!G2`:

```excel
=IF(F2<>"COMPLETE","",
   IF(COUNTIFS(SalesFact[month_start],E2,SalesFact[store],B2)<>1,
      "SOURCE_ERROR",
      SUMIFS(SalesFact[net_sales],SalesFact[month_start],E2,SalesFact[store],B2)))
```

Với B/04, `E2` của dòng đó là tháng 03/2026; `F2` là `PENDING` nên `G2` **không chứa số 100 của tháng 02/2026**. Do đó không có phép so chệch một tháng. Với C/03, doanh số trước là **số 0**, không phải dữ liệu thiếu.

### 7.5. Tính chênh lệch, tỷ lệ và trạng thái

Tại `CoverageSheet!H2`:

```excel
=IF(AND(C2="COMPLETE",F2="COMPLETE",ISNUMBER(D2),ISNUMBER(G2)),
   D2-G2,"")
```

Tại `CoverageSheet!I2`:

```excel
=IF(AND(ISNUMBER(H2),ISNUMBER(G2),G2<>0),H2/G2,"")
```

Tại `CoverageSheet!J2`:

```excel
=IF(C2<>"COMPLETE","CURRENT_INCOMPLETE",
   IF(F2="NO_PRIOR","NO_PRIOR_IN_SCOPE",
   IF(F2<>"COMPLETE","PRIOR_INCOMPLETE",
   IF(NOT(AND(ISNUMBER(D2),ISNUMBER(G2))),"SOURCE_ERROR",
   IF(G2=0,"ZERO_BASELINE","READY")))))
```

Kéo các công thức đến hết **12 dòng** của Table. Với `J = READY`, có thể công bố **chênh và %**. Với `J = ZERO_BASELINE`, có thể công bố **chênh tuyệt đối**, nhưng **không tính %**. Với `CURRENT_INCOMPLETE`, `PRIOR_INCOMPLETE`, `NO_PRIOR_IN_SCOPE` và `SOURCE_ERROR`, cần ghi trạng thái hoặc xử lý dữ liệu, không biến thành tăng trưởng 0%.

**Lưu ý:** ví dụ dùng `""` để giữ các ô tính toán trống khi không có dữ liệu được phép tính. Trong dashboard thật, luôn đi kèm **cột `comparison_state`** vì nhìn một ô trống thôi không biết do lỗi, chưa có kỳ trước hay mẫu số bằng 0. Không xuất tỷ lệ trống rồi dùng định dạng màu để suy luận nó bằng 0.

### 7.6. Đối chiếu kết quả của bảng kiểm tra

| Cửa hàng/kỳ | `comparison_state` | `delta` | `delta_pct` |
|---|---|---:|---:|
| A/02 | READY | +20 | +20,00% |
| A/03 | READY | −30 | −25,00% |
| A/04 | READY | +60 | +66,67% |
| B/02 | READY | +20 | +25,00% |
| **B/03** | **CURRENT_INCOMPLETE** | — | — |
| **B/04** | **PRIOR_INCOMPLETE** | — | — |
| C/02 | READY | −50 | −100,00% |
| **C/03** | **ZERO_BASELINE** | **+70** | **N/A** |
| C/04 | READY | −10 | −14,29% |

Các dòng tháng 1 có `NO_PRIOR_IN_SCOPE` trong phạm vi tập dữ liệu đang có. Kết quả bảng kiểm tra này là **mốc chuẩn độc lập** để so với những gì PivotTable hiển thị. Không dùng cùng chính phép `Difference From` để tạo đáp án kiểm thử cho nó.

## 8. Kiểm tra đầy đủ ở cấp toàn công ty trước khi tổng hợp

Ngay cả khi một số cửa hàng đủ dữ liệu, **tổng của những cửa hàng đủ** không tự động là **tổng công ty**. Tháng 3 đã có A và C, nhưng B chưa nạp. Tạo một bảng kiểm tra độ phủ theo từng tháng:

| Tháng | Tổ hợp cửa hàng mong đợi | Có `COMPLETE` | Kết luận |
|---|---:|---:|---|
| 01/2026 | 3 | 3 | Đã chốt đủ. |
| 02/2026 | 3 | 3 | Đã chốt đủ. |
| 03/2026 | 3 | **2** | **Không được công bố KPI toàn công ty hoàn tất**. |
| 04/2026 | 3 | 3 | Đã chốt đủ, nhưng tháng trước chưa đủ. |

Trong một bảng riêng liệt kê tháng đầu kỳ tại cột A, có thể đếm các đơn vị đã chốt bằng:

```excel
=COUNTIFS(Coverage[month_start],A2,Coverage[load_status],"COMPLETE")
```

Với **bộ ví dụ cố định ba cửa hàng hoạt động toàn bộ bốn tháng**, điều kiện `=3` cho biết số cửa hàng đã chốt đủ theo bảng `Coverage`; nhưng vẫn phải kiểm tra không có khóa lặp và dữ liệu `SalesFact` thực sự đã đối soát. Trong hệ thống thực, **mẫu số cửa hàng mong đợi phải đến từ danh mục đơn vị có hiệu lực từng tháng**, không hard-code 3 mãi mãi.

Để công bố **MoM toàn công ty** tại một tháng, cần kiểm tra **cả tháng hiện tại lẫn tháng liền trước** đều đủ **cùng phạm vi đơn vị đã định nghĩa**. Nếu cửa hàng mới mở, cần quyết định so **tổng hệ thống theo tập đơn vị thay đổi** hay so **same-store sales** (các cửa hàng hoạt động đủ cả hai kỳ) và ghi đúng tên chỉ số. Không tùy ý loại B ra khỏi tổng mà tiếp tục ghi nhãn “toàn công ty”.

## 9. Thiết kế PivotChart không che giấu kỳ bị thiếu

Sau khi đã kiểm tra dữ liệu và logic kỳ trước, có thể tạo **PivotChart** từ PivotTable (chọn Pivot → **PivotTable Analyze → PivotChart**, hoặc thao tác Insert phù hợp phiên bản). Hai hình thức hữu ích:

### 9.1. Cột chênh lệch theo tháng/cửa hàng

- Trục X: `month_start`, theo thứ tự thời gian.
- Nhóm/legend: `store` hoặc bộ lọc chọn từng cửa hàng.
- Trục Y: `Chênh kỳ trước`, **triệu VND**, có đường mốc **0** để phân biệt tăng/giảm.
- Chỉ hiển thị điểm **`READY` hoặc chênh tuyệt đối được phép với `ZERO_BASELINE`** từ bảng đã kiểm chứng; các kỳ thiếu có nhãn trạng thái thay vì cột 0.

Một biểu đồ tập trung vào **A** sẽ cho tháng 2 `+20`, tháng 3 `−30`, tháng 4 `+60`. Nếu chọn **B**, không nên vẽ cột 0 cho tháng 3 hoặc tháng 4 vì **chưa có phép so hợp lệ**.

### 9.2. Đường doanh số thực tế theo tháng

- Trục X: lịch tháng 01–04/2026 **liên tục**.
- Trục Y: doanh số **triệu VND**.
- Với B: tháng 1 **80**, tháng 2 **100**, tháng 3 **thiếu**, tháng 4 **130**. Tránh tự nối khoảng trống rồi diễn giải đường liền là một xu hướng đã được đo qua tháng 3.
- Với C: tháng 2 **0** là một giá trị thật, cần thể hiện rõ điểm bằng 0 nếu muốn xem xu hướng bán.

Một số PivotChart và phiên bản Excel có tùy chọn thể hiện ô trống khác nhau; nếu cần **giữ khoảng trống thực sự trên trục tháng** và kèm trạng thái dữ liệu, có thể tạo **biểu đồ Excel thông thường từ bảng kiểm tra `Coverage`** thay vì ép PivotChart tự giải thích thiếu kỳ. Điều quan trọng là **ngữ nghĩa của dữ liệu được trình bày**, không phải cố dùng đúng một loại biểu đồ trong mọi trường hợp.

### 9.3. Wireframe dashboard nhỏ

```text
┌──────────────────────────────────────────────────────────────────┐
│ DOANH SỐ THÁNG VÀ CHÊNH LỆCH THÁNG TRƯỚC — 01–04/2026            │
│ Mốc dữ liệu: 03/05/2026 08:00 +07 | Đơn vị: triệu VND            │
├──────────────────────────────────────────────────────────────────┤
│ Chất lượng nguồn: 11/12 tổ hợp đã có; B/03 PENDING               │
│ Công ty: tháng 02 so 01 = -10 (-4,35%); tháng 03–04 chưa so được │
├────────────────────────────────┬─────────────────────────────────┤
│ Chênh theo cửa hàng/tháng      │ Bảng kiểm tra kỳ và trạng thái   │
│ A: +20  -30  +60               │ B/03: CURRENT_INCOMPLETE        │
│ B: +20  N/A  N/A               │ B/04: PRIOR_INCOMPLETE          │
│ C: -50  +70  -10               │ C/03: ZERO_BASELINE (% N/A)     │
├────────────────────────────────┴─────────────────────────────────┤
│ [Chọn cửa hàng] [Kỳ] [Định nghĩa KPI] [Refresh/As-of]            │
└──────────────────────────────────────────────────────────────────┘
```

Wireframe chỉ minh họa **luồng thông tin**, không đại diện một file dashboard đã tạo. Con số `11/12` là **số tổ hợp có bản ghi trong ví dụ**; dấu `COMPLETE` còn đòi hỏi kiểm tra pipeline theo hợp đồng, không chỉ đếm dòng. Một báo cáo đáng tin hiển thị **cảnh báo thiếu kỳ** trước khi đưa ra kết luận biến động.

## 10. Refresh, bộ lọc, Pivot cache và các lỗi dễ bị bỏ qua

| Tình huống | Rủi ro | Cách kiểm tra/khắc phục |
|---|---|---|
| Thêm dòng tháng mới vào nguồn nhưng không Refresh | Pivot giữ kết quả cũ. | Dùng Excel Table làm nguồn, chạy **Refresh** và đối chiếu `as_of`. |
| Nguồn là vùng cố định không gồm dòng mới | Refresh vẫn thiếu dữ liệu. | Kiểm tra **Change Data Source** hoặc dùng `SalesFact` Table mở rộng. |
| Chỉ nhập tên tháng như `Tháng 1` | Trộn các năm hoặc sắp chữ sai thứ tự. | Dùng Date thật `month_start`, khóa năm-tháng hoặc dimension lịch. |
| Group Month mà không giữ Year | Tháng 1 nhiều năm bị gộp. | Giữ năm trong trục hoặc dùng ngày đầu tháng có đủ năm. |
| Lọc bỏ tháng 03 rồi dùng `(previous)` | Tháng 04 có thể bị hiểu là so với mục hiển thị trước. | Kiểm chứng kỳ trước bằng `EDATE` và bảng trạng thái. |
| Bật “For empty cells show 0” | B/03 `PENDING` trông giống C/02 = 0 thật. | Không thay trạng thái nghiệp vụ bằng định dạng số 0. |
| Pivot cache còn item kỳ đã xóa | Trục vẫn có nhãn kỳ cũ, gây hiểu lầm. | Refresh, kiểm tra tùy chọn lưu item đã xóa và đối soát với lịch chuẩn. |
| Có một dòng giả số 0 để lấp thiếu | Tạo chênh giảm/tăng giả. | Chỉ đưa số 0 khi nguồn đã xác nhận `COMPLETE` và giá trị 0. |
| Tháng hiện tại chưa kết thúc | So 10 ngày với cả tháng trước. | Dùng MTD so cùng tiến độ hoặc chặn báo cáo MoM hoàn tất. |
| Mẫu số kỳ trước bằng 0 | % tăng trưởng vô nghĩa hoặc bị lỗi. | Hiển thị chênh tuyệt đối và nhãn `ZERO_BASELINE`. |
| Tổng công ty cộng những cửa hàng đủ nguồn | Biến tổng bộ phận thành tổng công ty giả. | Kiểm tra độ đầy đủ cho **mọi đơn vị mong đợi** ở cả hai kỳ. |
| Data Model có quan hệ nhiều-nhiều không kiểm soát | Nhân bản doanh số khi phân rã. | Kiểm tra grain, khóa duy nhất và đối soát tổng trước/sau join. |

**Lưu ý riêng về Pivot cache:** Excel có thể giữ danh sách phần tử từ lần Refresh trước trong một số cấu hình. Sự hiện diện của nhãn **03/2026** sau khi xóa hết dòng nguồn không tự chứng minh dữ liệu tháng đó đã đủ. Ngược lại, việc ẩn các item không có dữ liệu không đồng nghĩa kỳ đó không được mong đợi. **Bảng lịch và kiểm soát độ đầy đủ** mới là nguồn xác nhận cho logic so kỳ trước.

### 10.1. Bộ lọc và slicer làm thay đổi mẫu số như thế nào?

Nếu người dùng lọc Pivot còn **cửa hàng A**, chênh của A vẫn đúng với phạm vi đó. Nếu họ lọc còn **A+C**, có thể đối chiếu tháng 3 và 4 cho tập A+C đã xác nhận, nhưng **không** được gắn nhãn chỉ số toàn công ty khi B đã bị loại. Tương tự, khi lọc **một kênh** trong dữ liệu thực, hai tháng phải áp **cùng tập kênh**; dữ liệu khuyết của kênh đó phải được kiểm tra riêng.

Trong workbook có nhiều PivotTable chia sẻ Slicer, xác nhận các kết nối Slicer áp cho những PivotTable mong muốn, tránh thẻ KPI và biểu đồ dùng **hai phạm vi lọc khác nhau**. Khi xuất sang PDF hoặc Excel khác, lưu thông tin **kỳ, bộ lọc, đơn vị và mốc cập nhật** để người đọc không nhầm hai kết quả.

## 11. Khi dùng Data Model hoặc các công cụ BI khác

**Excel PivotTable thông thường** thuận tiện khi đã có bảng tháng và số đo. Khi cần nhiều fact, lịch tài chính hoặc dùng chung KPI giữa công cụ, có thể dùng **Data Model/Power Pivot**: tạo bảng ngày/tháng có đủ kỳ, bảng đơn vị có khóa ổn định và quan hệ một-nhiều phù hợp với fact. Measure tổng phải được định nghĩa trong ngữ cảnh lọc rõ ràng.

Một nguyên tắc không thay đổi: **bảng lịch giúp xác định kỳ**, còn **bảng trạng thái nguồn giúp xác định có được phép so kỳ đó không**. Time intelligence trong DAX hoặc hàm so sánh trong công cụ trực quan có thể hỗ trợ lấy tháng trước nhưng không tự xác nhận việc nạp đủ dữ liệu.

| Công cụ | Cách áp dụng nguyên tắc | Điều cần kiểm tra |
|---|---|---|
| **Excel PivotTable/PivotChart** | `Show Values As → Difference From`, `% Difference From` với Base item `(previous)`. | Chuỗi tháng liên tục, điều kiện `COMPLETE`, số 0 thật và cách biểu đồ xử lý kỳ thiếu. |
| **Excel Data Model / Power Pivot** | Dùng bảng lịch và measure để tính chênh theo kỳ. | Quan hệ ngày, kỳ tài chính, trạng thái kỳ và filter context. |
| **Power BI** | Dùng dimension ngày, measure hiện tại/kỳ trước và phép trừ/chia có kiểm soát. | Kỳ trước liền kề, `BLANK()`/0, RLS và completeness trước khi công bố. |
| **Tableau** | Table calculation như `LOOKUP` hoặc phép so kỳ đã chuẩn hóa từ nguồn. | Đúng partition/addressing, tháng không có dòng, cách hiện giá trị trống. |
| **Looker** | Semantic layer/SQL khai báo KPI, kỳ trước và trạng thái nạp. | Không phụ thuộc thứ tự hàng ngoài lịch; giữ đủ tập đơn vị và grain khi join. |

Không giả định **“dòng trước trong bảng”** ở bất kỳ công cụ nào cũng đồng nghĩa **“tháng liền trước của cửa hàng này”**. Với kỳ bị thiếu, nên chuyển logic sang **lịch có khóa kỳ và cờ hoàn tất** thay vì chỉ dựa trên vị trí hiển thị.

## 12. Bộ kiểm thử chấp nhận báo cáo

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| T01 — Số tổ hợp nguồn | Đếm dòng của `SalesFact` và `Coverage`. | **11** dòng doanh số, **12** tổ hợp mong đợi. |
| T02 — Khóa dữ liệu | Kiểm tra `(month_start,store)` không trùng. | Mỗi khóa ở `SalesFact` không quá một dòng, ở `Coverage` đúng một dòng. |
| T03 — Tổng tháng đầy đủ | Tổng 01/2026 và 02/2026. | **230** và **220** triệu. |
| T04 — So MoM toàn công ty đủ dữ liệu | 02 so 01. | **−10 triệu, −4,35%**. |
| T05 — Kỳ chưa đủ | Chọn 03/2026. | B `PENDING`, công ty **không phát hành MoM đầy đủ**. |
| T06 — Kỳ trước chưa đủ | Chọn B/04. | `PRIOR_INCOMPLETE`, không so 130 với tháng 02. |
| T07 — Số 0 thật | Chọn C/02 và C/03. | C/02 `0` hợp lệ; C/03 chênh **+70**, % **N/A**. |
| T08 — Sắp thứ tự tháng | Đổi sắp xếp bảng và Refresh. | Công thức kiểm chứng vẫn dùng **tháng liền kề**, không phải dòng kế cận. |
| T09 — Lọc chỉ A | Đối soát A/04 so A/03. | **+60 triệu, +66,67%**. |
| T10 — Lọc A+C | So 04 với 03 cho tập đã xác nhận. | **+50 triệu, +31,25%**, nhãn **A+C**, không gọi toàn công ty. |
| T11 — Cố ý đặt trống thành 0 | Thử “For empty cells show 0” ở Pivot. | Không được thay trạng thái B/03 `PENDING` bằng `COMPLETE`. |
| T12 — Thêm dữ liệu sửa B/03 | Giả lập B/03 đã nạp và được chứng thực. | Chỉ khi `Coverage` đổi `COMPLETE`, tính lại B và tổng công ty; ghi `as_of` mới. |
| T13 — Tháng đầu phạm vi | Chọn tháng 01/2026. | `NO_PRIOR_IN_SCOPE`, không tuyên bố tăng 0%. |
| T14 — Đúng quyền dữ liệu | Xem báo cáo dưới tài khoản chỉ được xem A. | Không xem được B/C qua Pivot, slicer, chi tiết hoặc export được phép. |

**Lưu ý:** T12 là **tình huống thử nghiệm**, không hướng dẫn tự thay B/03 bằng số tùy ý. Trong sản xuất, chỉ cập nhật khi nguồn đã được xác thực và quyền chốt kỳ đã phê duyệt; phải đồng bộ cả bản ghi doanh số lẫn trạng thái `Coverage`.

## 13. Bài tập thực hành

Dùng **đúng dữ liệu 11 dòng `SalesFact` và 12 dòng `Coverage` ở mục 2**. Tất cả tiền tính bằng **triệu VND**; tháng hiển thị là tháng dương lịch năm 2026. Tự giải trước khi xem đáp án.

1. Trong PivotTable, cần đưa trường nào vào **Rows**, trường nào vào **Values**, và cấu hình hai bản sao của `net_sales` như thế nào để thấy chênh tuyệt đối và tỷ lệ so kỳ trước?
2. Tính doanh số **A/02**, **A/03**, **A/04** so với tháng liền trước, gồm cả chênh tuyệt đối và %.
3. Tính doanh số **B/04** so với B/03. Vì sao **không được** lấy B/02 làm tháng trước chỉ vì B/03 không có dòng nguồn?
4. Tính kết quả **C/02 so với C/01** và **C/03 so với C/02**. Trường hợp nào không có phần trăm tăng trưởng hợp lệ, vì sao?
5. Tính chênh và % của **toàn công ty 02/2026 so 01/2026**. Có được tính tương tự cho 03/2026 và 04/2026 không?
6. Nếu người dùng chọn “For empty cells show 0”, tại sao không thể kết luận **B/03 có doanh số 0**? Cần kiểm tra bảng nào?
7. Viết công thức Excel lấy **ngày đầu tháng trước** từ ô `A2` là kiểu Date, không sử dụng phép trừ 30 ngày.
8. Tạo PivotChart cho cửa hàng B. Tại tháng 3, nên hiển thị một điểm **0**, một khoảng **chưa có dữ liệu**, hay một kết luận giảm 100%? Giải thích.
9. Chỉ lấy **A+C** của tháng 3 và tháng 4. Tính chênh tuyệt đối, phần trăm; ghi một nhãn báo cáo đúng phạm vi.
10. Nếu mở rộng dữ liệu qua 01/2027, điều gì có thể sai khi Pivot chỉ nhóm theo tên **Tháng 1** mà không có trường **năm**?

### Đáp án tự đối chiếu

1. Rows: `store` và `month_start` theo lịch; Values: ba bản sao `Sum of net_sales`: **No Calculation**, **Difference From** và **% Difference From**; với hai bản sao cuối, Base field `month_start`, Base item `(previous)`. Kiểm tra đủ kỳ và trạng thái `COMPLETE` riêng.
2. A/02: `120−100=+20`, **+20,00%**. A/03: `90−120=−30`, **−25,00%**. A/04: `150−90=+60`, **+66,67%**.
3. B/03 chưa có số vì `PENDING`, nên **B/04 không có phép so hợp lệ** với tháng trước. So `130−100=+30` dùng tháng 02, không phải tháng liền kề, vì vậy **không phải MoM 04/2026**.
4. C/02: `0−50=−50`, **−100%**. C/03: `70−0=+70`, **phần trăm không xác định** vì mẫu số kỳ trước bằng 0 đã xác nhận.
5. Công ty 02/2026: `220−230=−10`, `−10/230≈−4,35%`. Không công bố MoM toàn công ty 03/2026 vì thiếu B/03; không công bố 04/2026 so 03/2026 vì kỳ trước thiếu.
6. Tùy chọn hiển thị chỉ **trình bày ô trống thành 0**, không kiểm chứng dữ liệu đã đủ. `Coverage` ghi **B/03 PENDING** nên không được coi là doanh số 0.
7. `=EDATE(A2,-1)` với `A2` là ngày đầu tháng thật.
8. Hiển thị **thiếu dữ liệu/PENDING** và giữ lỗ hổng trên timeline hoặc ghi chú rõ. Không dựng giá trị 0 hoặc chênh −100% từ một tháng chưa nạp đủ.
9. A+C tháng 03 = `90+70=160`; tháng 04 = `150+60=210`; chênh **+50 triệu**, tỷ lệ `50/160×100%=+31,25%`. Nhãn ví dụ: **“Doanh số A+C, tháng 04 so tháng 03”**, không phải toàn công ty.
10. Excel có thể **gộp tháng 01 của nhiều năm** nếu chỉ nhóm `Months` mà bỏ `Years`, làm số tiền và kỳ trước sai. Dùng `month_start` kiểu Date có đủ năm, hoặc nhóm Years + Months theo lịch chuẩn.

## 14. Checklist trước khi phát hành PivotTable/PivotChart

| Cần xác nhận | Tiêu chí đạt |
|---|---|
| **KPI và grain** | Doanh số cùng định nghĩa, một dòng/tháng × cửa hàng ở bảng mẫu, đơn vị triệu VND. |
| **Khóa tháng** | Kiểu Date thật, ngày đầu tháng, có năm, đúng lịch báo cáo. |
| **Base field/item** | Đúng trường tháng và `(previous)` theo thứ tự thời gian. |
| **Đầy đủ kỳ** | Có danh sách kỳ × cửa hàng mong đợi và trạng thái `COMPLETE/PENDING`. |
| **Phân biệt 0/thiếu** | C/02 bằng 0 đã chốt khác B/03 không có nguồn. |
| **Mẫu số kỳ trước** | Khác 0 trước khi công bố %; nếu 0, chỉ hiển thị chênh tiền và nhãn `ZERO_BASELINE`. |
| **Tổng toàn công ty** | Chỉ công bố khi tất cả đơn vị thuộc phạm vi đã chốt **cả hai kỳ**. |
| **Số tiền đối soát** | Jan 230; Feb 220; March 160 **chưa đủ**; Apr 340; MoM Feb **−10/−4,35%**. |
| **Chart và bộ lọc** | Không nối/đổ 0 qua kỳ thiếu; biểu đồ, thẻ KPI, slicer cùng phạm vi. |
| **Refresh/nguồn** | Excel Table mở rộng, Refresh xong, Pivot cache và ngày `as_of` đúng. |
| **Quyền và chia sẻ** | Chỉ dữ liệu được cấp quyền xuất hiện khi drill/export. |
| **Vận hành** | Có chủ sở hữu nguồn, kiểm thử định kỳ, lịch cập nhật và chính sách điều chỉnh lịch sử. |

**Ghi nhớ:** PivotTable giúp tính **chênh và % so kỳ trước** rất nhanh qua **Difference From / % Difference From**, nhưng **`(previous)` là khái niệm item của Pivot, không phải bằng chứng tháng trước liền kề đã đủ dữ liệu**. Muốn báo cáo BI đáng tin, hãy dùng **lịch tháng rõ ràng, trạng thái nạp cho mỗi đơn vị, phân biệt 0 thật với kỳ thiếu, kiểm tra mẫu số bằng 0 và đối soát toàn bộ phạm vi** trước khi biến phép tính thành kết luận hoặc biểu đồ phục vụ quyết định kinh doanh.
