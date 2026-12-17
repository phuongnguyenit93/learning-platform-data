# Thiết kế bảng số liệu có tổng cộng, phân cấp và định dạng dễ đọc

## 1. Bảng báo cáo là công cụ ra quyết định, không chỉ là nơi đặt số

Trong **Business Intelligence (BI)**, một bảng số liệu thường trả lời đồng thời ba câu hỏi: **tổng thể ra sao, nhóm nào tạo ra kết quả đó và có thể xem sâu tới đâu?** Người quản lý muốn thấy doanh thu toàn chuỗi, so sánh vùng, mở tới cửa hàng và kiểm tra kênh bán; bộ phận tài chính muốn đối soát tổng tiền; còn người vận hành muốn biết dữ liệu của một cửa hàng đã cập nhật đủ hay chưa.

Một bảng có nhiều cột, nhiều màu và vô số dòng có thể chứa thông tin đúng nhưng vẫn **khó đọc, dễ hiểu nhầm hoặc dẫn đến quyết định sai**. Ví dụ:

- Dòng **Tổng cộng** vô tình cộng cả **dòng chi tiết lẫn dòng tổng vùng**, làm doanh thu tăng gấp đôi.
- Tổng của cột **tỷ lệ hoàn** được tính bằng cách cộng các tỷ lệ phần trăm của từng cửa hàng.
- Số **đơn hàng** bị cộng từ các dòng sản phẩm trong cùng một đơn.
- Kế hoạch chỉ có ở **cấp cửa hàng**, nhưng khi mở tới kênh POS và WEB, mỗi kênh lại được gán nguyên kế hoạch cửa hàng.
- Nhóm **chưa gửi dữ liệu** được hiển thị 0, trông giống một cửa hàng có doanh thu thực sự bằng không.
- Người dùng chỉ xem được một vùng nhưng dòng tổng lại lấy cả các vùng ngoài quyền truy cập.

Vì vậy, **thiết kế bảng báo cáo** là kết hợp *mô hình dữ liệu, định nghĩa KPI, cấu trúc phân cấp, phép tổng hợp, định dạng hiển thị và cơ chế kiểm tra*. Đây là một kỹ năng trọng tâm của chương **Thiết kế báo cáo** trong học phần **BUSINESS_INTELLIGENCE**, phục vụ xây dựng hệ thống báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**.

Sau bài học, người học có thể:

1. Chọn **grain của một dòng**, bố trí chiều/measure và sắp xếp thứ tự cột cho đúng nhu cầu quyết định.
2. Thiết kế **tổng cộng, tổng phụ, mở rộng/thu gọn và các cấp phân cấp** mà không đếm trùng.
3. Phân biệt phép đo **cộng được, cộng có điều kiện và không cộng được** để tính tổng chính xác.
4. Trình bày **đơn vị, số âm, số 0, NULL, tỷ lệ và thời gian** theo quy ước dễ đọc.
5. Thiết kế một bảng có thể vừa **lướt để hiểu** vừa **drill-down để giải thích**, kể cả khi có phân quyền.
6. Xây ví dụ tính toán, kiểm tra SQL/measure và bộ tiêu chí nghiệm thu trước khi phát hành.

## 2. Bắt đầu từ câu hỏi kinh doanh và người đọc bảng

Không nên quyết định bảng cần “20 cột cho đủ dữ liệu” trước khi biết người dùng đang hỏi gì. Hãy xác định **quyết định**, **đối tượng**, **KPI**, **phạm vi**, **cấp chi tiết** và **hành động sau khi đọc**.

| Người đọc | Câu hỏi cần trả lời | Cấp xem mặc định | Cấp mở sâu | Cột ưu tiên |
|---|---|---|---|---|
| Ban điều hành | Toàn chuỗi đạt kế hoạch chưa? | Tổng toàn chuỗi, vùng | Cửa hàng | Actual, Plan, Δ, Δ%, tình trạng dữ liệu |
| Trưởng vùng | Cửa hàng nào đóng góp lớn nhất vào chênh lệch? | Vùng → cửa hàng | Kênh bán, ngày | Doanh thu, số đơn, chênh lệch, xu hướng |
| Quản lý cửa hàng | POS hay WEB đang giảm? | Cửa hàng → kênh | Ngày, nhóm sản phẩm | Doanh thu, đơn, AOV, tỷ lệ hoàn |
| Tài chính/kiểm soát | Tổng bảng có khớp nguồn không? | Kỳ × đơn vị kinh doanh | Chứng từ/dòng tiền | Gộp, giảm giá, hoàn, thuần, trạng thái đối soát |
| Quản trị dữ liệu | Báo cáo có đủ dữ liệu chưa? | Kỳ × nguồn/đơn vị | Batch và ngoại lệ | Độ đầy đủ, mốc cập nhật, số dòng/giá trị lỗi |

**Mặc định nên thể hiện ít cột nhưng đủ quyết định**, ví dụ: *Vùng/Cửa hàng*, *Thực tế*, *Kế hoạch*, *Chênh VND*, *Chênh %*, *Số đơn*. Những thông tin kiểm toán chi tiết hơn có thể đặt ở bảng phụ hoặc một thao tác mở sâu.

Trước khi thiết kế, chốt **hợp đồng bảng báo cáo**:

- **Kỳ và phạm vi:** tháng nào, giờ kinh doanh theo múi giờ nào, cửa hàng/kênh nào thuộc phạm vi?
- **KPI:** doanh thu là gộp, sau giảm giá hay thuần sau hoàn; số đơn đếm đơn đặt hay đơn hoàn tất?
- **Grain:** một dòng trong dữ liệu đầu vào và một dòng trên giao diện đại diện điều gì?
- **Phân cấp:** vùng → cửa hàng → kênh; hay nhóm sản phẩm → SKU? Có sự thay đổi phân cấp theo thời gian không?
- **Phép tổng hợp:** SUM, DISTINCT COUNT, số dư cuối kỳ, tỷ lệ tính lại hay giá trị không được cộng?
- **Quyền:** người dùng có thể xem tổng cấp cao, mở sâu và xuất tệp ở mức nào?
- **Cập nhật:** dữ liệu chốt khi nào, có thể sửa kỳ cũ không, biểu diễn nguồn thiếu ra sao?

## 3. Grain: điều kiện đầu tiên để tổng cộng đúng

**Grain** (*hạt dữ liệu*) mô tả **một dòng đại diện cho một đơn vị quan sát nào**.

Ví dụ nguồn bán hàng có grain **một dòng sản phẩm trong đơn**. Một đơn có ba sản phẩm được biểu diễn bằng ba dòng. Nếu thẻ `Số đơn` tính `COUNT(*)` trên bảng đó, nó cho ra **ba dòng**, không phải **một đơn**.

| Lớp | Grain minh họa | Khóa cần bảo đảm | Phép tổng hợp phù hợp |
|---|---|---|---|
| `fact_sales_line` | Một dòng sản phẩm của một đơn | (`source_system`, `order_id`, `line_id`) | Tổng giá trị dòng, tổng số lượng |
| `fact_refund_event` | Một giao dịch hoàn được duyệt | (`source_system`, `refund_id`) | Tổng số tiền hoàn theo ngày ghi nhận |
| `mart_sales_daily_store_channel` | Ngày × cửa hàng × kênh | (`business_date`, `store_id`, `channel_id`) | Tổng theo cửa hàng/vùng/tháng nếu các nhóm không chồng lấn |
| `fact_plan_store_month` | Tháng × cửa hàng × phiên kế hoạch | (`month_start`, `store_id`, `plan_version`) | Tổng Plan theo cửa hàng/vùng của một phiên đã chọn |
| Bảng hiển thị tổng quan | Tháng × vùng/cửa hàng | Một nhóm hiển thị và cấp phân cấp | Tính theo measure từ các dòng cơ sở hoặc bảng đã căn grain |

**Không lặp một dòng Plan theo mọi dòng Actual.** Nếu Plan của cửa hàng là 18 triệu VND mà dữ liệu Actual có POS và WEB, JOIN sai grain có thể tạo hai dòng Plan 18 triệu, khiến tổng Plan bị nhân đôi thành 36 triệu. Plan phải được tổng hợp **riêng** theo cửa hàng/tháng rồi mới kết hợp với Actual cùng grain, hoặc thể hiện ở cấp cửa hàng mà không tự phân bổ xuống kênh.

Với dashboard có nhiều dimension, cần xác định **điểm tính duy nhất của measure**. Cùng một khách hàng mua nhiều ngày thì khách duy nhất trong tháng **không bằng** tổng khách duy nhất từng ngày. Một cửa hàng chuyển vùng giữa tháng cũng có thể làm các nhóm theo vùng chồng lấn nếu quy tắc thời gian chưa rõ.

## 4. Thiết kế phân cấp rõ ràng trước khi thêm subtotal

Một phân cấp (*hierarchy*) là cấu trúc có quan hệ cấp trên–cấp dưới mà người dùng có thể theo dõi hoặc mở/thu gọn.

```mermaid
flowchart TD
    A[Toàn chuỗi] --> B[Vùng Bắc]
    A --> C[Vùng Nam]
    B --> D[HN-01]
    B --> E[HN-02]
    C --> F[HCM-01]
    C --> G[HCM-02]
    D --> H[POS]
    D --> I[WEB]
    E --> J[POS / WEB]
    F --> K[POS / WEB]
    G --> L[POS / WEB]
```

Trong ví dụ, **Vùng → Cửa hàng → Kênh** là đường phân tích doanh thu. Cần lưu ý **kênh không phải thực thể con vĩnh viễn của cửa hàng**; đây là chiều phân tích giao cắt theo từng cửa hàng. Một kênh có thể xuất hiện ở nhiều cửa hàng và không được coi là một mã cửa hàng mới.

### 4.1. Thiết kế trải nghiệm mở/thu gọn

- **Cấp mặc định:** mở đến vùng/cửa hàng tùy người dùng; giám đốc thường cần vùng trước, quản lý cửa hàng có thể vào thẳng cửa hàng của mình.
- **Cấp con:** chỉ hiển thị khi có dữ liệu, quyền và định nghĩa measure ở cấp đó.
- **Nhãn:** nên có `Vùng Bắc` → `HN-01` → `POS`; không chỉ hiển thị ba chuỗi mã rời rạc.
- **Cấp không áp dụng:** nếu một cửa hàng chưa triển khai WEB, nhãn nên là **Không áp dụng** khi cần kiểm soát phạm vi, không mặc định 0 doanh thu WEB.
- **Thứ tự:** vùng/cửa hàng theo thứ tự kinh doanh đã duyệt hoặc theo KPI khi người dùng cần xếp hạng; tránh thứ tự chữ cái ngẫu nhiên làm mất trật tự địa lý.
- **Dấu hiệu điều hướng:** biểu tượng mở/thu gọn, thụt dòng, đường phân cấp và nút quay về cấp trên cần rõ.
- **Breadcrumb/drill path:** khi đã mở đến `Bắc / HN-01 / WEB`, người dùng phải biết đang xem **phạm vi nào**.

### 4.2. Phân cấp và thay đổi lịch sử

Cửa hàng có thể chuyển từ Vùng Bắc sang Vùng Nam từ đầu tháng sau. Báo cáo cần chọn **vùng tại thời điểm giao dịch** hay **vùng hiện hành**. Nếu gộp lịch sử theo vùng hiện hành, số liệu vùng của tháng trước có thể đổi dù doanh thu giao dịch không đổi. Quy tắc này phải có trong tên báo cáo, từ điển KPI và mô hình dimension; không sửa cấu trúc vùng chỉ để “bảng nhìn đẹp”.

### 4.3. Phân cấp không đều và quan hệ nhiều–nhiều

Một số danh mục có nhiều cấp không đồng đều (*ragged hierarchy*), ví dụ Tập đoàn → Chi nhánh trực thuộc, trong khi chi nhánh khác thuộc trung gian Vùng. Không nên tạo cấp “Giả” có số liệu trùng hoặc đưa thực thể vào hai cha cùng lúc rồi cộng cả hai nhánh. Với quan hệ một thực thể thuộc nhiều nhóm, cần **quy tắc phân bổ** hoặc một bảng phân loại không cộng chồng, và công bố điều kiện tính tổng.

## 5. Ba loại dòng trên bảng: chi tiết, tổng phụ và tổng cộng

Một bảng phân cấp có thể có:

1. **Dòng chi tiết (*detail row*):** số của một cửa hàng, kênh, SKU hoặc mức thấp nhất được phép xem.
2. **Dòng tổng phụ (*subtotal*):** kết quả của một nhóm, chẳng hạn tổng Vùng Bắc.
3. **Dòng tổng cộng (*grand total*):** kết quả toàn bộ **phạm vi đang được người dùng xem**, theo bộ lọc và quyền truy cập.

**Không nên coi dòng subtotal là một giao dịch thực.** Trong mô hình dữ liệu dùng lại cho báo cáo khác, nếu tạo các dòng `VÙNG BẮC TỔNG` chung bảng với dòng cửa hàng, rồi dùng `SUM` một lần nữa, sẽ đếm trùng. Nên **tính subtotal trong phép truy vấn hoặc semantic layer** từ dữ liệu cơ sở. Nếu materialize các cấp tổng trong một bảng vì hiệu năng, phải có `row_level` / `grouping_id` và quy tắc truy vấn bảo đảm **không cộng cùng lúc nhiều cấp**.

| Loại dòng | Phạm vi giá trị | Cách nhấn mạnh | Trách nhiệm kiểm soát |
|---|---|---|---|
| Chi tiết cửa hàng | Một cửa hàng trong kỳ và bộ lọc | Chữ thường, có thể mở sâu | Khóa và dữ liệu nguồn đúng |
| Cộng vùng | Các cửa hàng thuộc vùng hợp lệ | Nhãn **Cộng vùng**, chữ đậm, đường phân cách nhẹ | Không cộng trùng, đủ thành viên |
| Tổng toàn chuỗi | Các vùng/cửa hàng **được phép và đang lọc** | Đậm, nằm cuối hoặc trên cùng theo bố cục | Khớp dữ liệu cơ sở, đúng quyền và tỷ lệ |

Với tổng theo bộ lọc, cần quyết định liệu dòng tổng có phản ánh **mọi bản ghi đang được lọc** hay một **benchmark toàn công ty cố định**. Hai con số đều có thể hữu ích nhưng phải có **nhãn khác nhau**. Một dòng ghi “Tổng cộng” mà thực ra là tổng toàn công ty ngoài bộ lọc sẽ khiến người dùng dễ hiểu sai.

## 6. Phép đo nào được cộng, phép đo nào phải tính lại?

**Tổng cộng đúng phụ thuộc ý nghĩa của measure**, không phụ thuộc định dạng cột là số.

| Measure | Cách xử lý khi lên cấp vùng/tháng | Lỗi cần tránh |
|---|---|---|
| **Doanh thu gộp, giảm giá, hoàn tiền** | `SUM` nếu mỗi sự kiện đã tính một lần, đơn vị và kỳ nhất quán | JOIN fact bán với fact hoàn ở grain khác nhau làm nhân tiền |
| **Doanh thu thuần** | `SUM(gross) - SUM(discount) - SUM(refund)` theo định nghĩa | Cộng gộp và thuần cùng một bảng như hai measure bổ sung |
| **Số đơn hoàn tất** | `SUM` số đơn từ các nhóm **không chồng lấn về định danh đơn**; hoặc đếm đơn duy nhất từ nguồn chuẩn | `COUNT(*)` dòng sản phẩm rồi gọi là số đơn |
| **Giá trị đơn trung bình (AOV)** | Tính lại từ **tổng tử số / tổng số đơn** | Cộng AOV của cửa hàng hoặc lấy trung bình không trọng số |
| **Tỷ lệ đạt kế hoạch** | `(SUM(Actual)-SUM(Plan))/SUM(Plan)` | `SUM(variance_pct)` hay `AVG(variance_pct)` |
| **Biên lợi nhuận %** | `SUM(lãi gộp)/SUM(doanh thu tương ứng)` | Trung bình % lãi của nhóm |
| **Khách hàng duy nhất** | `DISTINCT COUNT` trên tập khách có thể trùng giữa nhóm, hoặc thuật toán được duyệt | Cộng `daily_distinct_customers` qua ngày |
| **Tồn cuối kỳ/số dư** | Lấy snapshot **cuối kỳ**, có thể cộng theo SKU/cửa hàng tại cùng mốc | Cộng tồn cuối ngày của nhiều ngày |
| **Tỷ lệ hoàn thành SLA** | `SUM(số đạt)/SUM(tổng đủ điều kiện)` | Trung bình tỷ lệ của các đơn vị có cỡ mẫu khác nhau |

### 6.1. Ví dụ tính lại tỷ lệ ở cấp tổng

Giả sử vùng Bắc có Actual **30,5 triệu** và Plan **32 triệu**; vùng Nam có Actual **30,5 triệu** và Plan **28 triệu**.

```text
Tỷ lệ chênh Bắc = (30,5 - 32) / 32
               ≈ -4,69%

Tỷ lệ chênh Nam = (30,5 - 28) / 28
               ≈ +8,93%

Tổng Actual = 30,5 + 30,5 = 61 triệu
Tổng Plan   = 32 + 28 = 60 triệu

Tỷ lệ chênh toàn chuỗi = (61 - 60) / 60
                       ≈ +1,67%
```

**Không tính** `-4,69% + 8,93% = 4,24%` hay trung bình hai tỷ lệ ≈ **2,12%** làm kết quả toàn chuỗi. Con số **+1,67%** phải được tính từ **tổng Actual và tổng Plan**.

### 6.2. Khi chỉ số không có nghĩa ở cấp cha

Không phải mọi measure đều nên hiển thị tổng ở cấp trên. Ví dụ **đơn giá bán một SKU** không có một tổng cộng theo nhiều SKU khác loại; có thể thay bằng **giá thực nhận bình quân gia quyền** nếu đơn vị so sánh tương thích và nghiệp vụ xác nhận. Nếu không, hiển thị **N/A** ở cấp tổng thay vì một con số giả.

Trường hợp mẫu số bằng 0 cần trả về **blank/N/A theo định nghĩa**, không chia 0 hoặc tự báo đạt kế hoạch 100%. Phân biệt **tổng bằng 0 có xác nhận** với **tổng chưa xác định do thiếu nguồn**.

## 7. Dữ liệu giả định xuyên suốt: doanh thu tháng 11/2026

Giả sử chuỗi bán lẻ có hai vùng, mỗi vùng hai cửa hàng, mỗi cửa hàng có hai kênh POS và WEB. Báo cáo tháng **11/2026** theo giờ Việt Nam, tiền **triệu VND chưa VAT**; mọi nguồn đều đã chốt, trạng thái bán/hoàn hợp lệ và dữ liệu đã qua đối soát. Doanh thu thuần trong ví dụ:

```text
Net = Gross - Discount - Approved Refund
```

**Quy tắc đếm đơn:** `completed_orders` là số **đơn bán hoàn tất duy nhất**, mỗi đơn thuộc đúng một cửa hàng và kênh trong kỳ; khoản hoàn phát sinh không tự giảm số đơn. Các nguồn fact đã loại bản gửi trùng, không đếm dòng hàng như số đơn. Plan được phê duyệt **ở cấp tháng × cửa hàng**, **không có Plan riêng cho từng kênh**.

### 7.1. Nguồn đã căn grain ngày/tháng × cửa hàng × kênh

Mọi tiền ở bảng dưới tính bằng **triệu VND**, số lượng đơn là **đơn**. Sử dụng dấu phẩy làm dấu thập phân khi hiển thị.

| Vùng | Cửa hàng | Kênh | Gộp | Giảm giá | Hoàn | **Thuần** | Đơn |
|---|---|---|---:|---:|---:|---:|---:|
| Bắc | HN-01 | POS | 12,00 | 1,00 | 0,50 | **10,50** | 80 |
| Bắc | HN-01 | WEB | 8,00 | 0,80 | 0,20 | **7,00** | 40 |
| Bắc | HN-02 | POS | 10,00 | 1,00 | 0,00 | **9,00** | 60 |
| Bắc | HN-02 | WEB | 5,00 | 0,50 | 0,50 | **4,00** | 30 |
| Nam | HCM-01 | POS | 15,00 | 1,50 | 0,50 | **13,00** | 100 |
| Nam | HCM-01 | WEB | 5,00 | 0,50 | 0,00 | **4,50** | 25 |
| Nam | HCM-02 | POS | 8,00 | 0,80 | 0,20 | **7,00** | 50 |
| Nam | HCM-02 | WEB | 7,00 | 0,70 | 0,30 | **6,00** | 35 |
| **Tổng dữ liệu cơ sở** | | | **70,00** | **6,80** | **2,20** | **61,00** | **420** |

Tổng doanh thu thuần: `70,00 - 6,80 - 2,20 = 61,00 triệu VND`. Số đơn: `80+40+60+30+100+25+50+35 = 420`.

### 7.2. Kế hoạch được chốt ở cấp cửa hàng

| Vùng | Cửa hàng | Plan thuần (triệu VND) |
|---|---|---:|
| Bắc | HN-01 | 18,00 |
| Bắc | HN-02 | 14,00 |
| Nam | HCM-01 | 17,00 |
| Nam | HCM-02 | 11,00 |
| **Tổng** | | **60,00** |

Không được lặp `18,00` của HN-01 vào hai dòng POS/WEB rồi lấy SUM: số này là **kế hoạch cả cửa hàng**, không phải mỗi kênh được giao 18 triệu. Nếu muốn Plan theo kênh, phải có **quy tắc phân bổ được phê duyệt** (ví dụ theo tỷ trọng kế hoạch) và lưu phiên bản phân bổ.

## 8. Tạo bảng tổng hợp có cấp cửa hàng, tổng vùng và tổng toàn chuỗi

Từ dữ liệu chi tiết ở phần 7, nên tạo **bảng mặc định ở cấp Vùng → Cửa hàng**, với Plan ở đúng cấp có dữ liệu. Đây là bảng dành cho người đọc so sánh kết quả, không phải bảng lưu fact chi tiết.

| Vùng | Cửa hàng / cấp hiển thị | **Actual thuần** | **Plan thuần** | **Chênh** | **Chênh %** | **Số đơn** |
|---|---|---:|---:|---:|---:|---:|
| Bắc | ↳ HN-01 | 17,50 | 18,00 | −0,50 | −2,78% | 120 |
| Bắc | ↳ HN-02 | 13,00 | 14,00 | −1,00 | −7,14% | 90 |
| **Bắc** | **Cộng Vùng Bắc** | **30,50** | **32,00** | **−1,50** | **−4,69%** | **210** |
| Nam | ↳ HCM-01 | 17,50 | 17,00 | +0,50 | +2,94% | 125 |
| Nam | ↳ HCM-02 | 13,00 | 11,00 | +2,00 | +18,18% | 85 |
| **Nam** | **Cộng Vùng Nam** | **30,50** | **28,00** | **+2,50** | **+8,93%** | **210** |
| **Tất cả vùng** | **TỔNG TOÀN CHUỖI** | **61,00** | **60,00** | **+1,00** | **+1,67%** | **420** |

<em>Đơn vị ba cột tiền: triệu VND, số đo chưa VAT; tỷ lệ được làm tròn hai chữ số. Dữ liệu giả định và đã xác nhận đầy đủ.</em>

Đọc bảng trong **5 giây đầu**:

1. Toàn chuỗi **vượt kế hoạch 1,00 triệu**, tương đương **+1,67%**.
2. Bắc **thiếu 1,50 triệu**; Nam **vượt 2,50 triệu**; hai tác động bù nhau thành tổng **+1,00 triệu**.
3. HCM-02 có chênh dương **+2,00 triệu** và tỷ lệ **+18,18%** nhưng giá trị tuyệt đối nhỏ hơn quy mô tổng chuỗi; cần đọc cả tiền và phần trăm.
4. HN-02 giảm **1,00 triệu**, là cửa hàng đóng góp âm lớn nhất trong hai cửa hàng miền Bắc ở ví dụ.
5. Bảng cho phép mở HN-02 ra POS/WEB để điều tra, nhưng **chưa được kết luận nguyên nhân** chỉ từ bảng tổng.

### 8.1. Kiểm tra tổng và subtotal

```text
HN-01 Actual = 10,50 + 7,00 = 17,50
HN-02 Actual =  9,00 + 4,00 = 13,00
Bắc Actual   = 17,50 + 13,00 = 30,50
Bắc Plan     = 18,00 + 14,00 = 32,00

HCM-01 Actual = 13,00 + 4,50 = 17,50
HCM-02 Actual =  7,00 + 6,00 = 13,00
Nam Actual    = 17,50 + 13,00 = 30,50
Nam Plan      = 17,00 + 11,00 = 28,00

Grand Actual = 30,50 + 30,50 = 61,00
Grand Plan   = 32,00 + 28,00 = 60,00
Grand Δ      = -1,50 + 2,50 = +1,00
Orders       = 120 + 90 + 125 + 85 = 420
```

**Nếu bảng xuất chứa cả 4 dòng cửa hàng, 2 dòng tổng vùng và 1 dòng tổng toàn chuỗi, không lấy SUM trên cả 7 dòng.** Khi đó sẽ đếm chồng chi tiết, subtotal và grand total. Phần xuất phục vụ phân tích nên có **chỉ các dòng cấp cơ sở**, hoặc gắn `row_type`/`hierarchy_level` để người dùng biết cấp nào được phép tổng hợp tiếp.

### 8.2. Mở sâu kênh nhưng giữ đúng Plan

Khi mở HN-01:

| Phạm vi | Actual thuần (triệu VND) | Plan thuần (triệu VND) |
|---|---:|---:|
| ↳ POS | 10,50 | — |
| ↳ WEB | 7,00 | — |
| **Cộng HN-01** | **17,50** | **18,00** |

Dấu **—** trong cột Plan của hai kênh nghĩa là **Plan chưa được phân bổ xuống cấp kênh**, *không có nghĩa bằng 0*. Tỷ lệ đạt Plan theo kênh cũng chưa xác định. Đừng hiển thị chênh `10,50 - 0` cho POS rồi gọi là vượt kế hoạch.

## 9. Cách tính chỉ số tỷ lệ và tổng theo ngữ cảnh bộ lọc

Một bảng có thể hiển thị đúng các dòng tiền nhưng sai cột tỷ lệ nếu dùng hàm tổng hợp không đúng.

### 9.1. Chênh lệch phần trăm

```text
Variance amount = Actual - Plan
Variance %      = (Actual - Plan) / Plan × 100%
```

Tại mỗi cấp, dùng **Actual/Plan của chính cấp đó**. Tỷ lệ tổng toàn chuỗi là `(61-60)/60=+1,67%`, không phải trung bình tỷ lệ của bốn cửa hàng. Nếu Plan bằng 0, trả **N/A** cho tỷ lệ và giữ chênh tuyệt đối; nếu Actual thiếu vì nguồn chưa gửi, không được coi chênh bằng `0 - Plan`.

### 9.2. AOV và tỷ lệ tính lại

Định nghĩa minh họa **AOV bán hoàn tất trước ảnh hưởng hoàn theo ngày khác**:

```text
Sales after discount = Gross - Discount
AOV_sales = SUM(Sales after discount) / SUM(Completed orders)
          = (70,00 - 6,80) triệu VND / 420 đơn
          = 63,20 triệu / 420
          ≈ 150.476,19 VND/đơn
```

Không dùng `(AOV_HN01 + AOV_HN02 + AOV_HCM01 + AOV_HCM02)/4`:

| Cửa hàng | Bán sau giảm giá (triệu VND) | Đơn | AOV_sales (VND/đơn, xấp xỉ) |
|---|---:|---:|---:|
| HN-01 | 18,20 | 120 | 151.666,67 |
| HN-02 | 13,50 | 90 | 150.000,00 |
| HCM-01 | 18,00 | 125 | 144.000,00 |
| HCM-02 | 13,50 | 85 | 158.823,53 |

Trung bình **không trọng số** của bốn AOV ≈ **151.122,55 VND/đơn**, khác AOV chung ≈ **150.476,19 VND/đơn**. Khác biệt xuất hiện vì mỗi cửa hàng có số đơn khác nhau. Phải lưu **tử số và mẫu số**, tính lại theo bộ lọc.

### 9.3. Tổng khi lọc, xếp hạng hoặc ẩn nhóm

Trước khi phát hành, quyết định rõ:

- **Tổng theo lọc:** khi người dùng lọc chỉ Vùng Bắc, tổng = **30,50 triệu Actual**, **32,00 triệu Plan**, không còn là 61/60 triệu.
- **Tổng các mục đang hiển thị:** nếu chọn “Top 3 cửa hàng”, tổng có thể được hiểu là tổng ba cửa hàng đã chọn. Nếu hệ thống lại hiển thị grand total của **toàn bộ bốn cửa hàng**, phải đổi nhãn thành **Tổng phạm vi đầy đủ**, hoặc thêm nhóm **Các cửa hàng còn lại**.
- **Tổng sau phân quyền:** một trưởng vùng chỉ được phép xem Bắc không nên nhìn thấy tổng Nam qua dòng grand total hoặc khi xuất Excel.
- **Tổng cho một tháng:** không lẫn việc chọn tháng với cộng nhiều tháng khi một KPI là số dư/tồn kho chụp tại thời điểm.

Tổng phụ và tổng cộng phải **được tính lại từ các dòng hợp lệ theo phạm vi dữ liệu được phép**, không cộng những dòng subtotal đã xuất hiện trên giao diện.

## 10. Quy tắc định dạng giúp đọc số đúng và nhanh

Định dạng không thể sửa dữ liệu sai, nhưng có thể giảm đáng kể lỗi đọc và so sánh.

| Thành phần | Khuyến nghị | Điều nên tránh |
|---|---|---|
| **Tên cột** | Ngắn, rõ ý nghĩa: `Thực tế`, `Kế hoạch`, `Chênh`, `Chênh %` | `Value1`, `KPI2`, cắt tên khó hiểu |
| **Đơn vị** | Ghi một lần ở tiêu đề/nhóm cột: **triệu VND**, **đơn**, **%** | Một số dòng VND, số khác nghìn VND trong cùng cột |
| **Số và tiền** | Căn **phải**, cùng số chữ số thập phân trong cột | Dùng text căn trái hoặc độ chính xác lẫn lộn |
| **Nhãn và phân cấp** | Căn trái, thụt mức con, nhấn subtotal/grand total | Dùng chỉ màu để thể hiện cấp |
| **Dấu âm** | `−1,50` hoặc `(1,50)` theo quy chuẩn doanh nghiệp | Bỏ dấu âm, hiển thị `1,50` làm hiểu sai |
| **Số dương chênh** | Có thể dùng `+2,50` để phân biệt với Actual tuyệt đối | Mọi cột đều thêm dấu + gây rối |
| **Tỷ lệ** | Cột riêng, `−4,69%`, `+8,93%`, thường 1–2 chữ số | Trộn tỷ lệ 0,0893 với hiển thị 8,93 |
| **Ngày và kỳ** | `Tháng 11/2026`; bên trong là Date hoặc khóa tháng | Chuỗi `11/26` dễ lẫn định dạng ngày |
| **NULL / không có dữ liệu** | Trạng thái `Chưa nhận`, `Chưa xác minh` hoặc dấu — có chú giải | Tự điền 0 khiến nguồn thiếu giống không phát sinh |
| **Tổng phụ/tổng cộng** | Chữ đậm, phân cách nhẹ, vị trí dễ nhận biết | In đậm mọi dòng; quá nhiều màu/tô nền |
| **Số quá dài** | Dùng nghìn/triệu/tỷ phù hợp và ghi đơn vị rõ | Cắt chữ số không báo đơn vị |
| **Bảng rộng** | Ưu tiên 5–8 cột cần quyết định, phần khác mở rộng | Cuộn ngang nhiều cột mà mất nhãn hàng |

### 10.1. Locale và sự thống nhất hiển thị

Trong ngữ cảnh Việt Nam, có thể dùng **dấu chấm phân cách hàng nghìn và dấu phẩy thập phân**: `1.234.567,89`. Nhưng tệp CSV/API có thể chứa `1,234,567.89` hoặc số thập phân không có dấu phân cách. **Đừng dựa vào cách nhìn của ô để đoán kiểu/locale dữ liệu đầu vào**: kiểu và quy tắc parse phải chuẩn hóa trước khi format.

Ví dụ `30,50` trong cột **triệu VND** nghĩa là **30.500.000 VND**; người dùng không nên phải đoán đó là 30,50 VND, 30,50 tỷ hay phần trăm. Khi xuất CSV, giá trị nên lưu dưới dạng số với schema, định dạng hiển thị tách khỏi giá trị nguồn.

### 10.2. Số 0, số thiếu và không áp dụng

| Trạng thái dữ liệu | Trình bày ví dụ | Diễn giải |
|---|---|---|
| Đã xác nhận có 0 đơn | `0` | Không phát sinh theo nguồn đã chốt và đủ phạm vi |
| Chưa nhận batch cửa hàng | `—` + “Chưa nhận dữ liệu” | Chưa biết Actual, không được tự tính thành 0 |
| Cửa hàng chưa có kênh WEB | `N/A` | Không áp dụng đối tượng/kênh |
| Plan chưa phân bổ xuống kênh | `—` + “Không có Plan cấp kênh” | Không thể tính chênh kênh so Plan |
| Chưa đủ dữ liệu để tổng | “Chưa chốt” + phạm vi thiếu | Không công bố grand total như đầy đủ |

Không mã hóa thiếu bằng giá trị giả như `−1` hoặc `999999` trong cột tiền. Lưu **giá trị số** và **trạng thái chất lượng** ở cột khác, để phép cộng không bị sai.

## 11. Tô màu có điều kiện và khả năng tiếp cận

Màu có thể giúp tìm ngoại lệ nhưng **không tự quyết định tính tốt/xấu bằng dấu số**:

- Doanh thu chênh **dương** thường thuận lợi nhưng chưa nói lên lợi nhuận; chi phí chênh **dương** có thể bất lợi.
- Với tỷ lệ khiếu nại, tỷ lệ lỗi hoặc thời gian giao hàng, **giảm** mới có thể là tốt.
- Nếu chỉ tô đỏ/xanh mà không có nhãn/dấu, người dùng mù màu hoặc bản in trắng đen sẽ khó hiểu.

Một chính sách đơn giản:

1. Thể hiện **dấu +/−, số tiền và %** trước.
2. Dùng màu **có chủ đích** cho trạng thái vượt/không đạt khi KPI có quy tắc rõ; có thể thêm biểu tượng hoặc chữ `Vượt` / `Chưa đạt`.
3. Dùng cảnh báo riêng cho **thiếu nguồn, số liệu đang chờ, lỗi đối soát**; không xếp chung với “kinh doanh kém”.
4. Không tô gradient quá mạnh che chữ; giữ độ tương phản đủ đọc.
5. Không dùng 10 màu để phân biệt 10 cấp/nhóm; ưu tiên nhãn và cấu trúc.
6. Với người đọc dùng bàn phím hoặc công cụ hỗ trợ, bảo đảm tiêu đề bảng/cột rõ, thứ tự điều hướng hợp lý và trạng thái không chỉ truyền bằng màu.

Ví dụ, ở HN-02 có chênh **−1,00 triệu** và nhãn **Dưới kế hoạch**; ở ST-03 chưa gửi dữ liệu thì nhãn phải là **Chưa nhận**, không tô cùng màu như một cửa hàng âm doanh thu.

## 12. Sắp xếp, lọc, cố định nhãn và đọc bảng lớn

**Thứ tự** cũng là một phần của câu trả lời. Có thể chọn:

- **Phân cấp kinh doanh:** Vùng Bắc → cửa hàng theo mã/tên đã phê duyệt → kênh POS/WEB. Phù hợp đối soát và theo dõi tổ chức.
- **Xếp hạng:** cửa hàng theo **Δ VND tăng/giảm**, theo % chênh hoặc theo doanh thu; ghi rõ điều kiện xếp hạng.
- **Thời gian:** tháng tăng dần theo giá trị Date, không sắp xếp theo chuỗi `Tháng 1, Tháng 10, Tháng 2`.
- **Ngoại lệ:** lọc/đưa nhóm thiếu nguồn lên danh sách điều tra; không trộn chúng vào thứ hạng doanh thu thấp.

Khi bảng có nhiều dòng:

- Cố định **tiêu đề cột** và **cột nhãn phân cấp** khi cuộn.
- Giữ chiều rộng nhất quán và tránh xuống dòng tùy tiện trong nhãn KPI.
- Có tìm kiếm cửa hàng/SKU, lọc vùng, thời gian và trạng thái dữ liệu.
- Khi sắp xếp theo Δ, cần xác định **chỉ sắp xếp cửa hàng bên trong từng vùng** hay sắp xếp toàn chuỗi; không để dòng subtotal lẫn vào thứ hạng các cửa hàng.
- Nếu giới hạn **Top N**, công bố số lượng đang hiển thị và nguyên tắc xử lý **Other/Phần còn lại**, bảo đảm tổng được giải thích đúng.
- Có đường xem **chi tiết đã phân quyền** để trả lời “số này đến từ đâu?”.

Một bảng chứa 100.000 dòng không tự trở nên hữu ích chỉ nhờ tính năng cuộn. Nên mặc định theo cấp tổng phù hợp, dùng lọc và drill thay vì tải tất cả giao dịch vào trang đầu.

## 13. Xây tổng phụ và tổng cộng bằng SQL

Giả sử hệ thống đã chuẩn bị bảng `mart_monthly_store_reporting` có **một dòng đã đối soát cho mỗi tháng × cửa hàng × phiên kế hoạch**, gồm các cột:

```text
month_start, plan_version, region_name, store_id,
gross_sales_vnd, discount_vnd, approved_refunds_vnd,
actual_net_vnd, plan_net_vnd, completed_orders
```

**Tiền đề:** dữ liệu tháng đầy đủ, mỗi cửa hàng thuộc đúng một vùng theo quy tắc của báo cáo, dòng Plan/Actual đã được căn grain và phiên bản đã được chọn; `actual_net_vnd = gross - discount - refunds`. Bảng này **không chứa sẵn** dòng subtotal hay grand total. SQL ví dụ dùng cú pháp tương thích với PostgreSQL có `GROUPING SETS` và `GROUPING`; có thể cần chỉnh ở hệ SQL khác.

```sql
SELECT
    CASE
        WHEN GROUPING(region_name) = 1
            THEN 'TOÀN CHUỖI'
        ELSE region_name
    END AS region_label,
    CASE
        WHEN GROUPING(region_name) = 1
            THEN 'TỔNG TOÀN CHUỖI'
        WHEN GROUPING(store_id) = 1
            THEN 'CỘNG VÙNG'
        ELSE store_id
    END AS store_label,
    SUM(actual_net_vnd) AS actual_net_vnd,
    SUM(plan_net_vnd) AS plan_net_vnd,
    SUM(actual_net_vnd) - SUM(plan_net_vnd)
        AS variance_vnd,
    ROUND(
        100.0 * (SUM(actual_net_vnd) - SUM(plan_net_vnd))
        / NULLIF(SUM(plan_net_vnd), 0),
        2
    ) AS variance_pct,
    SUM(completed_orders) AS completed_orders,
    CASE
        WHEN GROUPING(region_name) = 1 THEN 2
        WHEN GROUPING(store_id) = 1 THEN 1
        ELSE 0
    END AS row_level
FROM mart_monthly_store_reporting
WHERE month_start = DATE '2026-11-01'
  AND plan_version = 'APPROVED_V1'
GROUP BY GROUPING SETS (
    (region_name, store_id),
    (region_name),
    ()
)
ORDER BY
    GROUPING(region_name),
    region_name,
    GROUPING(store_id),
    store_id;
```

Kết quả có **4 dòng cửa hàng + 2 subtotal vùng + 1 grand total**. Trường `row_level` có thể dùng để định dạng hoặc lọc khi xuất; giá trị `0` là chi tiết, `1` là tổng vùng, `2` là tổng toàn chuỗi. **`GROUPING` phân biệt dòng tổng do hệ thống tạo với giá trị NULL thật của dimension**; nếu có cửa hàng chưa ánh xạ vùng, phải xử lý hoặc trình bày nhóm `Chưa xác định` theo chính sách, không gộp lẫn với grand total.

**Không SUM tất cả bảy dòng đầu ra của SQL** vì có các cấp tổng được tính lại. SQL trên dựa trên bảng **đã đối soát và đầy đủ**; nếu thiếu một cửa hàng nguồn, truy vấn có thể cho một tổng số học đúng với phần có sẵn nhưng **không phải tổng kinh doanh đầy đủ**. Cổng chất lượng/bảng bao phủ phải xác nhận tính đầy đủ **trước khi phát hành**, không chỉ dựa vào `GROUPING SETS`.

### 13.1. Kiểm tra chênh do cộng trùng Plan

Nếu `fact_plan_store_month` có nhiều phiên bản, mỗi cửa hàng/tháng chỉ lấy **một `plan_version` được phê duyệt** trong cùng phép so sánh. Khi ghép với Actual kênh POS/WEB, phải **tổng hợp Actual về cửa hàng trước**:

```sql
-- Ví dụ các dòng ở grain cửa hàng sau khi đã đối soát:
WITH actual_store AS (
    SELECT
        store_id,
        SUM(net_sales_vnd) AS actual_net_vnd,
        SUM(completed_orders) AS completed_orders
    FROM mart_sales_daily_store_channel
    WHERE business_date >= DATE '2026-11-01'
      AND business_date < DATE '2026-12-01'
    GROUP BY store_id
),
plan_store AS (
    SELECT
        store_id,
        SUM(plan_net_vnd) AS plan_net_vnd
    FROM fact_plan_store_month
    WHERE month_start = DATE '2026-11-01'
      AND plan_version = 'APPROVED_V1'
    GROUP BY store_id
)
SELECT
    a.store_id,
    a.actual_net_vnd,
    p.plan_net_vnd,
    a.completed_orders
FROM actual_store AS a
JOIN plan_store AS p
    ON a.store_id = p.store_id;
```

Truy vấn này **không thay thế kiểm tra bao phủ**: `INNER JOIN` sẽ loại cửa hàng chỉ xuất hiện ở một bên. Trong sản xuất nên dùng **tập cửa hàng/kỳ vọng đã xác định**, `LEFT/FULL OUTER JOIN` hoặc bảng kiểm tra ngoại lệ trước khi công bố; kiểm tra cả trường hợp cửa hàng có Plan nhưng thiếu Actual và ngược lại. Trước phép nối, kiểm tra **mỗi cửa hàng có một dòng Actual tổng và một dòng Plan đã duyệt**, không tự xem tổng bằng 0 khi thiếu nguồn.

## 14. Triển khai bằng Excel, Power BI, Tableau và Looker

| Công cụ | Cách tổ chức bảng phân cấp | Cách xử lý tổng/tỷ lệ | Điều cần thử |
|---|---|---|---|
| **Excel / PivotTable** | Đưa `Vùng → Cửa hàng → Kênh` vào Rows; đặt measure vào Values | Tính SUM từ chi tiết; tỷ lệ cần calculated field/measure phù hợp hoặc tính trên bảng tổng đã đối soát | Subtotal/grand total, refresh, lọc, kiểu dữ liệu và mẫu số 0 |
| **Power BI Matrix** | Rows theo hierarchy, Values là DAX measures; bật/tắt subtotal từng cấp | DAX measure tính lại trong **filter context** cấp vùng/tổng | Quan hệ star schema, totals khác cộng ô, RLS, drill và export |
| **Tableau Crosstab** | Rows theo dimension; measure ở Text; thiết lập subtotal/grand total | Calculated fields/LOD theo grain; totals có thể cần tính lại measure | Grand total khác trung bình %, filter và join |
| **Looker Table/Pivot** | Explore theo dimension vùng/cửa hàng/kênh và các measure; xem pivot khi phù hợp | Measure định nghĩa bằng metric/SQL đúng grain, không cộng % | Query totals, giới hạn hàng, fanout join, quyền truy cập |

### 14.1. Excel: cẩn thận giữa SUM và tính lại ratio

Nếu bảng dữ liệu chuẩn chỉ chứa **dòng cơ sở**, PivotTable có thể cộng doanh thu và số đơn theo vùng/cửa hàng. Với một bảng tóm tắt đã đủ Actual và Plan, công thức chênh trong Excel:

```text
Giả sử B2 là Actual, C2 là Plan:

D2 = B2 - C2
E2 = IF(C2=0, NA(), (B2-C2)/C2)

Định dạng E2 dạng Percentage.
```

Khi xây grand total, **không SUM cột E các dòng chi tiết**; tính lại từ ô tổng Actual và tổng Plan. Lưu ý `NA()` thể hiện không xác định, nhưng với trường hợp dữ liệu Actual chưa nhận còn cần cột **trạng thái nguồn**; không nên để công thức coi ô trống là 0.

Nên dùng bảng dữ liệu gốc có tên rõ ràng, kiểu cột đúng, PivotTable tạo subtotal, refresh có kiểm soát và kiểm thử khi người dùng bật bộ lọc.

### 14.2. Power BI: measure trong ngữ cảnh lọc

Giả sử mô hình có **fact đã chuẩn ở grain ngày × cửa hàng × kênh**, bảng Plan ở tháng × cửa hàng và dimension ngày/cửa hàng/kênh dùng đúng quan hệ, có thể tạo measures:

```dax
Actual Net VND =
SUM ( FactSales[net_sales_vnd] )

Plan Net VND =
SUM ( FactPlan[plan_net_vnd] )

Variance VND =
[Actual Net VND] - [Plan Net VND]

Variance % =
DIVIDE ( [Variance VND], [Plan Net VND] )

Completed Orders =
SUM ( FactSales[completed_orders] )
```

Trong thiết kế trên, `Completed Orders` chỉ cộng được vì **đơn không chồng lấn giữa các nhóm fact đã xác nhận**, không phải vì mọi bảng đều có cột `completed_orders`. `Variance %` được tính lại ở cấp tổng trong ngữ cảnh lọc, nên tổng không phải trung bình các tỷ lệ dòng.

**Cảnh báo quan trọng về cấp kênh:** vì `FactPlan` chỉ có Plan ở cửa hàng/tháng, bộ lọc kênh trong Matrix có thể **không lọc được Plan**, khiến mỗi kênh thấy lại nguyên Plan cửa hàng. Cần thiết kế measure **không hiển thị Plan/Variance ở cấp kênh** khi chưa phân bổ, hoặc tạo bảng Plan kênh được duyệt. Có thể kiểm tra level bằng `ISINSCOPE` với dimension kênh:

```dax
Plan At Supported Level VND =
IF (
    ISINSCOPE ( DimChannel[channel_id] ),
    BLANK (),
    [Plan Net VND]
)
```

Measure minh họa này chỉ giải quyết **ẩn Plan ở cấp kênh**, không thay thế kiểm tra **filter context, quyền, quan hệ và Plan ở cấp cửa hàng**. Cần dùng measure Plan tương thích cấp để tính chênh và tỷ lệ; không vừa ẩn Plan mà vẫn hiển thị chênh kênh tính với Plan gốc.

### 14.3. Tableau và Looker: bảo vệ grain khi drill

Trong Tableau, cần kiểm tra grand total của tỷ lệ được **tính lại từ tử/mẫu** thay vì SUM/AVG của trường tỷ lệ đã có; mức chi tiết LOD, relationship hoặc join có thể ảnh hưởng. Trong Looker, cần khai báo primary key và quan hệ join đúng; khi Explore thêm chiều từ fact khác, kết quả có thể bị **fanout**. Những trường hợp này phải được kiểm thử bằng dữ liệu nhỏ đã biết kết quả, không chỉ xem bảng “trông hợp lý”.

Trong cả hai công cụ, khi bảng có subtotal và xuất CSV/Excel, cần xác nhận file xuất gồm **dòng cơ sở hay dòng tổng** và người nhận có được phép cộng lại những dòng đó hay không.

## 15. Kiểm thử bảng số liệu trước khi phát hành

Một bảng tốt phải **đúng về số, đúng về cấu trúc, dễ đọc và vận hành được**. Bộ kiểm thử nên có:

| Nhóm | Bài kiểm thử cụ thể | Kết quả mong đợi |
|---|---|---|
| **KPI** | Doanh thu thuần = gộp − giảm − hoàn; số đơn không trùng line | Công thức khớp nguồn/semantic |
| **Grain** | Không có trùng khóa ngày × cửa hàng × kênh; Plan có một phiên đã duyệt | Không nhân giá trị khi JOIN |
| **Subtotal** | Bắc = HN-01 + HN-02; Nam = HCM-01 + HCM-02 | Bắc/Nam đều **30,50** triệu Actual |
| **Grand total** | Tổng hai vùng từ **dòng cơ sở** | **61,00** Actual, **60,00** Plan, **420** đơn |
| **Ratio** | `(61−60)/60`, không AVG % cửa hàng | **+1,67%** |
| **Drill** | Mở HN-01 từ cửa hàng xuống POS/WEB | `10,50 + 7,00 = 17,50`; không nhân Plan |
| **Filter** | Chỉ Vùng Bắc | Tổng theo phạm vi Bắc **30,50** Actual |
| **Source missing** | Giả lập không nhận WEB HN-01 | Không công bố 7,00 là 0; có trạng thái chưa chốt |
| **Zero/N/A** | Kênh không triển khai; cửa hàng xác nhận 0 đơn | Hai trạng thái được hiển thị khác nhau |
| **Quyền** | Đăng nhập vai trò quản lý Bắc và thử xuất dữ liệu | Không lộ Nam trong dòng tổng hoặc file xuất |
| **Định dạng** | Tiền theo triệu VND, %, âm, ngày tháng, in và export | Không mất dấu/đổi đơn vị, cột rõ nghĩa |
| **Tải và refresh** | Bảng có nhiều cửa hàng, kỳ dài và filter | Mở/thu gọn, sắp xếp, tải đúng lịch, hiệu năng chấp nhận |

Kiểm thử cần bao gồm **trường hợp âm và rỗng**. Ví dụ một cửa hàng có ngày chỉ ghi hoàn tiền nên doanh thu thuần ngày âm; một cửa hàng mở nhưng chưa nhận file không được thay bằng 0; một tháng không có Plan thì chênh % phải thể hiện không xác định.

**Tính đúng của subtotal không chứng minh tính đầy đủ của nguồn.** Nếu hẳn một cửa hàng bị thiếu, tổng có thể vẫn khớp giữa những dòng còn lại. Cần một bảng **expected store × period × source** để xác nhận những đối tượng đáng lẽ phải có dữ liệu trước khi chấp nhận grand total.

## 16. Bài thực hành: thiết kế bảng hai cấp có tổng cộng

**Bối cảnh độc lập:** Nhóm BI cần báo cáo doanh thu tháng **12/2026** theo **Vùng → Cửa hàng → Kênh**. Kỳ tính theo giờ Việt Nam; mọi tiền là **triệu VND chưa VAT**; chỉ có đơn bán hoàn tất và khoản hoàn đã duyệt. Dữ liệu nguồn được xác nhận đầy đủ, không có bản trùng. Mỗi đơn thuộc đúng một cửa hàng/kênh/tháng. **Kế hoạch chỉ có ở cấp cửa hàng/tháng**, không có kế hoạch ở cấp kênh.

### 16.1. Dữ liệu Actual theo kênh

| Vùng | Cửa hàng | Kênh | Gộp | Giảm giá | Hoàn | Đơn hoàn tất |
|---|---|---|---:|---:|---:|---:|
| Bắc | N1 | POS | 5,00 | 0,50 | 0,20 | 25 |
| Bắc | N1 | WEB | 3,00 | 0,30 | 0,10 | 15 |
| Bắc | N2 | POS | 4,00 | 0,40 | 0,00 | 20 |
| Bắc | N2 | WEB | 2,00 | 0,20 | 0,10 | 10 |
| Nam | S1 | POS | 6,00 | 0,60 | 0,40 | 30 |
| Nam | S1 | WEB | 4,00 | 0,40 | 0,20 | 20 |

### 16.2. Plan đã phê duyệt

| Vùng | Cửa hàng | Plan thuần (triệu VND) |
|---|---|---:|
| Bắc | N1 | 7,50 |
| Bắc | N2 | 5,00 |
| Nam | S1 | 9,00 |

**Nhiệm vụ:**

1. Chọn **grain của bảng chi tiết** và **grain bảng hiển thị**; mô tả cấu trúc phân cấp và những dòng subtotal/grand total cần có.
2. Tính `net = gross − discount − refund` cho mỗi kênh, rồi tính Actual, Plan, chênh VND, chênh % và số đơn cho từng cửa hàng, mỗi vùng và toàn bộ phạm vi.
3. Tạo bảng thể hiện **tổng vùng in đậm**, dòng toàn bộ, đơn vị tiền trong tiêu đề, âm/dương dễ phân biệt. Giải thích vì sao cột Plan theo kênh phải để **không có phân bổ**.
4. Tính **AOV của doanh thu bán sau giảm giá trước hoàn** trên toàn phạm vi bằng tử/mẫu đúng; giải thích tại sao không `AVG` AOV của ba cửa hàng.
5. Nêu ít nhất **sáu phép kiểm tra** cần chạy khi triển khai trong Excel/Power BI/Tableau/Looker, bao gồm trường hợp Top N, quyền và dữ liệu thiếu.
6. Giả sử bản WEB của N2 chưa tới nhưng các dòng khác đã nhận. Có được hiển thị Actual N2 = 3,60 triệu và kết luận dưới/vượt Plan không? Đề xuất cách ghi trạng thái và phát hành.
7. Mô tả lý do **không được SUM** tất cả dòng cửa hàng + dòng tổng vùng + dòng tổng toàn bộ sau khi xuất bảng ra Excel.

### 16.3. Gợi ý tự đối chiếu

**Theo cửa hàng:**

| Vùng | Cửa hàng | Actual thuần | Plan thuần | Chênh | Chênh % | Đơn |
|---|---|---:|---:|---:|---:|---:|
| Bắc | N1 | **6,90** | 7,50 | **−0,60** | **−8,00%** | 40 |
| Bắc | N2 | **5,30** | 5,00 | **+0,30** | **+6,00%** | 30 |
| **Bắc** | **Cộng vùng** | **12,20** | **12,50** | **−0,30** | **−2,40%** | **70** |
| Nam | S1 | **8,40** | 9,00 | **−0,60** | **−6,67%** | 50 |
| **Nam** | **Cộng vùng** | **8,40** | **9,00** | **−0,60** | **−6,67%** | **50** |
| **Tất cả** | **TỔNG** | **20,60** | **21,50** | **−0,90** | **−4,19%** | **120** |

Tổng gộp = **24,00 triệu**; giảm giá = **2,40 triệu**; hoàn = **1,00 triệu**; thuần = `24,00 − 2,40 − 1,00 = 20,60 triệu VND`. Tổng số đơn = **120**. Doanh thu bán sau giảm giá = `24,00−2,40=21,60 triệu VND`. AOV bán = `21.600.000/120 = 180.000 VND/đơn`. Chênh toàn phạm vi = `20,60−21,50=−0,90 triệu`, tỷ lệ `−0,90/21,50≈−4,19%`.

**Kênh:** N1 POS thuần **4,30** và WEB thuần **2,60**; N2 POS **3,60**, WEB **1,70**; S1 POS **5,00**, WEB **3,40** (triệu VND). Plan kênh không có nên không tính `variance_pct` riêng cho POS/WEB.

**Nếu N2 WEB thiếu:** không thể khẳng định Actual N2 = **3,60 triệu** là kết quả đầy đủ; **1,70 triệu** chỉ là giá trị từ bảng hoàn chỉnh của đề bài mà hệ thống trong tình huống thiếu chưa nhận được. Hãy ghi `SOURCE_MISSING`, hiển thị **phần tạm đã nhận** với nhãn rõ nếu chính sách cho phép, không chốt chênh so Plan của N2, vùng Bắc hoặc toàn báo cáo. Để công bố đầy đủ phải kiểm chứng N2 WEB đã chốt/khôi phục, đối soát và chạy lại bảng.

## 17. Checklist nghiệm thu bảng số liệu trước khi phát hành

- [ ] Câu hỏi kinh doanh, người dùng, kỳ, KPI, độ chi tiết mặc định và đường drill-down đã được xác nhận.
- [ ] **Grain** từng bảng fact, Plan và bảng hiển thị rõ ràng; không JOIN khác grain làm nhân doanh thu.
- [ ] Có **hierarchy** hợp lệ và quy tắc thay đổi theo thời gian; các nhãn cấp không làm mất ý nghĩa dữ liệu.
- [ ] **Subtotal và grand total** tính từ dữ liệu cơ sở, không cộng trùng dòng subtotal/chi tiết.
- [ ] Tỷ lệ, AOV, distinct count và snapshot được **tính lại đúng theo cấp**, không SUM hoặc AVG tùy tiện.
- [ ] Plan có phiên bản được duyệt và **không lặp xuống cấp kênh** khi chưa phân bổ.
- [ ] Tổng được xác định theo **bộ lọc, Top N, phạm vi và phân quyền**; nhãn giải thích rõ phần đang xem.
- [ ] Tiền, số đơn, tỷ lệ, ngày, đơn vị và số âm được định dạng nhất quán; không trộn giá trị nguồn và nhãn hiển thị.
- [ ] **0, NULL, N/A và dữ liệu chưa chốt** có trạng thái riêng; không che lỗi thu thập bằng số 0.
- [ ] Màu và biểu tượng có quy tắc theo KPI, không chỉ dựa vào dấu số; bảng vẫn đọc được khi in trắng đen.
- [ ] Bảng rộng/dài có thứ tự cột, cố định nhãn, phân nhóm, lọc và phân cấp phù hợp; không tạo quá nhiều cột vô ích.
- [ ] Có **đối soát** tổng/kỳ/nhóm với dữ liệu đã xác nhận và bộ dữ liệu mẫu biết trước kết quả.
- [ ] Các nhóm **chỉ có hoàn, số âm, cửa hàng không có WEB, thay đổi vùng, Plan = 0 và nguồn trễ** đã được kiểm thử.
- [ ] Người dùng chỉ thấy và xuất được dữ liệu **trong quyền được cấp**, kể cả subtotal/grand total.
- [ ] File xuất/đầu ra có hướng dẫn **dòng tổng là dòng trình bày**, không phải giao dịch có thể SUM lại.
- [ ] Có thời điểm cập nhật, phiên KPI/Plan, người chịu trách nhiệm và quy trình điều tra khi số không khớp.

**Bảng số liệu tốt là bảng vừa đúng vừa giúp người đọc hành động.** Khi phân cấp phản ánh tổ chức thực tế, subtotal và grand total được tính đúng grain, tỷ lệ được tính lại từ tử/mẫu và đơn vị/ngoại lệ được trình bày rõ, người quản lý có thể chuyển từ tổng toàn chuỗi đến vùng, cửa hàng và kênh mà không đánh mất ý nghĩa KPI. Đó là nền tảng để các báo cáo Excel, Power BI, Tableau và Looker trở thành công cụ quyết định kinh doanh đáng tin cậy.
