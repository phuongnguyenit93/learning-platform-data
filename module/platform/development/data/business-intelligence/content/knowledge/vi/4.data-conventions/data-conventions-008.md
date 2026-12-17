# Ghi nhận nguồn gốc dữ liệu và quan hệ truy vết đến báo cáo

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **nguồn gốc dữ liệu (data provenance)**, **quan hệ truy vết (data lineage)** và **nhật ký xử lý (audit/processing log)** trong hệ thống Business Intelligence (BI).
2. Lập sơ đồ và bảng ánh xạ từ **hệ thống nguồn → dữ liệu chuẩn hóa → mô hình phân tích → KPI → thành phần báo cáo**.
3. Ghi lại quy tắc biến đổi, mức hạt, khóa liên kết, thời điểm cập nhật, phiên bản và người chịu trách nhiệm để có thể truy ngược một con số.
4. Sử dụng thông tin truy vết để đối soát kết quả, tìm lỗi dữ liệu và đánh giá tác động khi thay đổi hệ thống nguồn hoặc định nghĩa KPI.
5. Đề xuất cách duy trì tài liệu truy vết khi triển khai báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Vì sao báo cáo BI cần truy vết?

Một dashboard có thể hiển thị **doanh thu thuần tháng 11 = 1,5 triệu đồng**. Để tin vào con số này, người sử dụng cần trả lời được:

- Dữ liệu bắt đầu từ hệ thống và bảng nào? Ai sở hữu dữ liệu?
- Cụ thể những giao dịch, khoản giảm giá và hoàn tiền nào đã được tính?
- Dữ liệu đã được làm sạch, nối bảng, lọc và quy đổi như thế nào?
- Chỉ số “doanh thu thuần” được định nghĩa ở đâu, phiên bản nào?
- Báo cáo phản ánh dữ liệu đến thời điểm nào? Có xử lý giao dịch đến muộn không?
- Nếu số liệu sai hoặc nguồn thay đổi, ai xác định được báo cáo nào bị ảnh hưởng?

Trong module **BUSINESS_INTELLIGENCE**, nhiệm vụ xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh bao gồm chuẩn hóa chỉ số, mô hình dữ liệu, bảng tính, dashboard, đối soát và lịch cập nhật. **Ghi nhận nguồn gốc và quan hệ truy vết** tạo bằng chứng nối các công việc ấy với nhau. Thiếu truy vết, nhóm BI có thể biết một số đang sai nhưng không biết **sai từ nguồn, từ phép biến đổi, từ cách tính KPI hay từ bộ lọc trên báo cáo**.

Truy vết cũng giúp bảo trì: khi nguồn đổi tên trường hoặc nghiệp vụ sửa công thức, nhóm phụ trách biết cần kiểm tra những đối tượng nào trước khi phát hành bản báo cáo mới.

## 2. Ba khái niệm liên quan nhưng không giống nhau

| Khái niệm | Trả lời câu hỏi | Ví dụ thông tin được ghi |
|---|---|---|
| **Data provenance – nguồn gốc dữ liệu** | Dữ liệu được tạo ra ở đâu, bởi ai/hệ thống nào, trong hoàn cảnh và thời điểm nào? | Hệ thống POS, mã giao dịch nguồn, thời điểm ghi nhận, đơn vị tiền, người sở hữu, phiên bản trích xuất |
| **Data lineage – quan hệ truy vết** | Dữ liệu đi qua những bước nào, phụ thuộc vào những cột/bảng/quy tắc nào, cuối cùng xuất hiện ở báo cáo nào? | `POS.sale_amount` → `stg_sales.amount` → `fact_revenue.net_change` → KPI `net_revenue` → thẻ doanh thu |
| **Processing/audit log – nhật ký thực thi** | Một lần tải hoặc biến đổi cụ thể đã chạy khi nào, với phiên bản nào, có thành công không? | Run ID, giờ bắt đầu/kết thúc, số dòng đọc/ghi, lỗi, đối soát, bản code triển khai |

**Provenance** giải thích xuất xứ và ngữ cảnh; **lineage** giải thích quan hệ phụ thuộc và biến đổi; **log** cung cấp bằng chứng về một lần thực thi. Để tái hiện chính xác một số đã phát hành tại thời điểm quá khứ, thường cần kết hợp cả ba, cùng với việc lưu dữ liệu lịch sử hoặc phiên bản ảnh chụp thích hợp.

### 2.1. Các mức độ truy vết

| Mức | Theo dõi đối tượng nào? | Công dụng |
|---|---|---|
| **Hệ thống / nguồn (system-level)** | POS, ERP, CRM, bảng tính, kho dữ liệu, dịch vụ API | Biết dữ liệu đến từ đâu và hệ thống nào bị ảnh hưởng khi sự cố xảy ra |
| **Bảng / mô hình (dataset-level)** | Bảng nguồn, bảng staging, fact, dimension, data mart | Phân tích phụ thuộc và tác động khi đổi cấu trúc bảng |
| **Cột / chỉ số (column-level)** | Cột nguồn, phép biến đổi, thành phần tử/mẫu số của KPI | Giải thích công thức và tìm nguyên nhân sai một số cụ thể |
| **Bản ghi / sự kiện (record-level)** | Mã giao dịch hoặc mã sự kiện nguồn, khóa liên kết, bản ghi kết quả | Đối soát chênh lệch, kiểm tra trùng hoặc mất bản ghi |
| **Lần cập nhật (run-level)** | Thời điểm chốt, run ID, trạng thái job, phiên bản code và snapshot | Xác định báo cáo đang dùng dữ liệu của lần chạy nào |

Không phải mọi hệ thống đều tự động lưu được truy vết ở tất cả các mức. **Hãy công bố rõ độ chi tiết thực sự đang có**: một sơ đồ phụ thuộc giữa các bảng không đủ để khẳng định có thể tìm lại chính xác mọi giao dịch nguồn.

## 3. Bản đồ từ nguồn dữ liệu tới người đọc báo cáo

Một tuyến dữ liệu BI thường gồm:

~~~mermaid
flowchart LR
    A["Nguồn bán hàng POS/OMS"] --> C["Staging: dữ liệu trích xuất"]
    B["Nguồn hoàn tiền"] --> C
    C --> D["Chuẩn hóa và kiểm tra"]
    D --> E["Fact doanh thu và Dimension"]
    E --> F["Measure: doanh thu thuần"]
    F --> G["Dashboard doanh thu"]
    G --> H["Quyết định kinh doanh"]
    I["Log lần tải + phiên bản"] -. "Gắn bằng chứng" .-> D
    I -. "Gắn phiên bản" .-> G
~~~

Sơ đồ cho thấy **đường đi** nhưng chưa đủ để nghiệm thu. Đối với mỗi mũi tên, cần ghi được **đầu vào, đầu ra, quy tắc tính, điều kiện lọc và cách kiểm tra kết quả**. Đường truy vết hai chiều mang lại hai câu hỏi quan trọng:

- **Truy vết ngược (backward lineage):** từ thẻ KPI trên dashboard, lần về measure, fact, bước xử lý và giao dịch nguồn nào tạo ra số đó?
- **Truy vết xuôi (forward lineage/impact analysis):** nếu cột `refund_amount` của nguồn thay đổi, mô hình nào, KPI nào, bảng tính hay dashboard nào có thể bị tác động?

Mũi tên trong sơ đồ là **quan hệ phụ thuộc có chủ đích**, không chứng minh rằng một bước xử lý đã chạy thành công. Thông tin chạy thực tế và đối soát cần lấy từ log, kiểm tra dữ liệu và lịch phát hành.

## 4. Quy ước metadata tối thiểu cho một nguồn dữ liệu

**Metadata** là dữ liệu mô tả dữ liệu. Nhóm BI nên lưu dưới dạng có cấu trúc, đủ để người khác hiểu và kiểm tra mà không cần hỏi lại người viết dashboard.

| Nhóm metadata | Nội dung cần ghi | Ví dụ minh họa |
|---|---|---|
| Định danh nguồn | Mã hệ thống, tên bảng/tệp, môi trường, vị trí logic | `OMS_PROD.sales_line`; không lưu mật khẩu hoặc chuỗi kết nối bí mật |
| Chủ sở hữu | Đầu mối nghiệp vụ, đầu mối kỹ thuật, người phê duyệt định nghĩa | Trưởng bộ phận bán hàng; phụ trách hệ thống OMS |
| Ý nghĩa dữ liệu | Mục đích bảng, định nghĩa trường quan trọng, đơn vị | `gross_amount_vnd`: doanh số trước giảm giá, đơn vị VND |
| Mức hạt và khóa | Mỗi dòng đại diện cho gì, khóa duy nhất, quan hệ bảng | Một dòng hàng bán; khóa `sale_line_id` |
| Thời gian | Thời điểm nghiệp vụ, giờ trích xuất, múi giờ, chính sách dữ liệu đến muộn | `posted_at` theo giờ Việt Nam, chốt lúc 07:00 |
| Phạm vi | Trạng thái hợp lệ, ngoại lệ và điều kiện loại trừ | Chỉ sự kiện `POSTED`, loại bản ghi thử nghiệm |
| Kỹ thuật biến đổi | Tên job/mô hình, công thức, khóa nối, phiên bản xử lý | `build_revenue_events` v1.2 |
| Chất lượng | Quy tắc khóa trùng, NULL, đối soát, số dòng và ngưỡng cảnh báo | `sale_line_id` không trùng; tổng tiền nguồn khớp số đã nạp |
| Bảo mật | Phân loại nhạy cảm, quyền xem, quy tắc che hoặc tổng hợp | Báo cáo tổng hợp không để lộ danh tính khách hàng |
| Vòng đời | Tần suất làm mới, thời hạn lưu, chính sách thay đổi, mức độ tin cậy | Cập nhật mỗi sáng; lưu bản công bố theo chính sách nội bộ |

**Chủ sở hữu nghiệp vụ** chịu trách nhiệm giải thích ý nghĩa chỉ số và ngoại lệ. **Chủ sở hữu kỹ thuật** chịu trách nhiệm cách tải, lưu và vận hành dữ liệu. Nếu một số trên dashboard không có người xác nhận định nghĩa, chưa nên mặc định nó là KPI chuẩn của tổ chức.

### 4.1. Ghi rõ ba loại thời điểm

Trong thực tế có thể tồn tại:

1. **Thời điểm sự kiện nghiệp vụ (event/effective time):** lúc bán hàng, hoàn tiền hoặc trạng thái bắt đầu có hiệu lực.
2. **Thời điểm ghi nhận/nạp dữ liệu (ingestion time):** lúc hệ thống phân tích nhận được bản ghi.
3. **Thời điểm công bố báo cáo (publication/refresh time):** lúc dữ liệu được tính và dashboard hiển thị phiên bản mới.

Một giao dịch bán lúc 23:50 có thể đến kho dữ liệu lúc 00:10 sáng hôm sau. Nếu báo cáo quy theo **ngày bán**, giao dịch thuộc ngày trước; nếu tính theo **ngày hạch toán**, phải theo quy tắc kế toán đã được xác nhận. Metadata phải ghi rõ dùng thời điểm nào và ảnh hưởng của giao dịch đến muộn lên số liệu đã công bố.

## 5. Bảng ánh xạ nguồn đến KPI và thành phần báo cáo

Một **source-to-report mapping** cần theo dõi từ nguồn đến cả phần hiển thị. Ví dụ dưới đây là mẫu thiết kế cho chỉ số **doanh thu thuần theo ngày hạch toán**, không phải cấu trúc bắt buộc của mọi doanh nghiệp.

| ID | Nguồn/trường | Quy tắc biến đổi | Đích trung gian | Dùng ở KPI/báo cáo |
|---|---|---|---|---|
| MAP-01 | `sales_line.gross_amount_vnd` | Nhận giá trị bán đã ghi sổ; giữ nguyên đơn vị VND | `fact_revenue_event.amount_vnd` (thành phần dương) | `net_revenue_vnd` |
| MAP-02 | `sales_line.discount_amount_vnd` | Trừ giảm giá áp dụng cho dòng bán | Cùng sự kiện bán đã chuẩn hóa | `net_revenue_vnd` |
| MAP-03 | `refund.refund_amount_vnd` | Đưa hoàn tiền đã ghi sổ thành sự kiện âm; liên kết đúng dòng bán gốc | `fact_revenue_event.amount_vnd` (thành phần âm) | `net_revenue_vnd` |
| MAP-04 | `sales_line.store_id` | Gắn cửa hàng cho bán và các hoàn tiền tương ứng | `fact_revenue_event.store_id` → `dim_store` | Bộ lọc cửa hàng/vùng |
| MAP-05 | `posted_at` của từng sự kiện | Chuẩn hóa múi giờ, xác định ngày hạch toán | `fact_revenue_event.posting_date` → `dim_date` | Bộ lọc ngày/tháng |
| MAP-06 | `fact_revenue_event.amount_vnd` | SUM các sự kiện hợp lệ theo bộ lọc | Measure `net_revenue_vnd` | Thẻ KPI doanh thu và biểu đồ theo vùng |

Với mỗi dòng ánh xạ còn phải có **phiên bản logic**, người duyệt, ngày hiệu lực và tham chiếu đến phép kiểm thử. Với tỷ lệ hoặc KPI không cộng được, bảng mapping phải ghi cả **tử số, mẫu số và quy tắc tính lại khi thay đổi bộ lọc**.

**Mức hạt của bảng fact sự kiện** trong ví dụ là **một sự kiện bán hoặc một sự kiện hoàn tiền**. Hai loại sự kiện phải có `source_system`, `source_event_type` và `source_event_id` để tránh nhầm các mã được sinh ở những hệ thống khác nhau. Bảng hoàn tiền có thể có nhiều dòng tham chiếu cùng một dòng bán; quan hệ đó cần được giữ đúng khi liên kết.

## 6. Ví dụ xuyên suốt: lần ngược doanh thu thuần từ dashboard

Giả sử doanh nghiệp minh họa có một hệ thống quản lý bán hàng và một hệ thống hoàn tiền. Trong khoảng **03–06/11/2026**, tất cả giao dịch mẫu đều có trạng thái **POSTED**, cùng đơn vị VND và thời điểm hạch toán theo **Asia/Ho_Chi_Minh**. Mỗi dòng bán có một khóa duy nhất; một khoản hoàn liên kết với đúng dòng bán gốc. Dữ liệu hoàn tiền trong ví dụ được tính giảm doanh thu **vào ngày hạch toán hoàn tiền**, không viết lại ngày bán.

### 6.1. Dữ liệu nguồn giả định

**Bảng bán hàng `sales_line`:**

| sale_line_id | Ngày hạch toán | Cửa hàng | Tiền hàng trước giảm (VND) | Giảm giá (VND) | Tiền sau giảm (VND) |
|---|---|---|---:|---:|---:|
| SL01 | 03/11 | A | 1.200.000 | 200.000 | 1.000.000 |
| SL02 | 03/11 | B | 800.000 | 0 | 800.000 |
| SL03 | 04/11 | A | 500.000 | 50.000 | 450.000 |
| **Tổng** | | | **2.500.000** | **250.000** | **2.250.000** |

**Bảng hoàn tiền `refund`:**

| refund_id | Ngày hạch toán | sale_line_id gốc | Số tiền hoàn (VND) |
|---|---|---|---:|
| RF01 | 05/11 | SL02 | 300.000 |
| RF02 | 06/11 | SL03 | 450.000 |
| **Tổng** | | | **750.000** |

Định nghĩa KPI đã được người phụ trách nghiệp vụ chấp nhận cho tình huống này:

> **Doanh thu thuần theo ngày hạch toán** = tổng tiền bán sau giảm giá có trạng thái POSTED trong kỳ **trừ** tổng tiền hoàn có trạng thái POSTED trong kỳ. Số tiền hoàn được gán về cửa hàng của dòng bán gốc. Các nguồn và dữ liệu mẫu chỉ nhằm minh họa phương pháp truy vết.

Vì vậy, toàn kỳ 03–06/11/2026:

~~~text
Doanh thu bán sau giảm = 1.000.000 + 800.000 + 450.000
                       = 2.250.000 VND
Tiền hoàn              = 300.000 + 450.000
                       = 750.000 VND
Doanh thu thuần        = 2.250.000 - 750.000
                       = 1.500.000 VND

Cửa hàng A             = 1.000.000 + 450.000 - 450.000
                       = 1.000.000 VND
Cửa hàng B             = 800.000 - 300.000
                       = 500.000 VND
Tổng theo cửa hàng     = 1.500.000 VND
~~~

### 6.2. Ghi lại dòng dữ liệu trung gian

Ở bước biến đổi, mỗi dòng nguồn tạo ra một **sự kiện doanh thu có dấu**, giữ thông tin truy xuất nguồn:

| event_type | source_event_id | posting_date | store_id | amount_vnd | Dẫn về nguồn |
|---|---|---|---|---:|---|
| SALE | SL01 | 03/11 | A | +1.000.000 | `sales_line.SL01` |
| SALE | SL02 | 03/11 | B | +800.000 | `sales_line.SL02` |
| SALE | SL03 | 04/11 | A | +450.000 | `sales_line.SL03` |
| REFUND | RF01 | 05/11 | B | −300.000 | `refund.RF01` → `sales_line.SL02` |
| REFUND | RF02 | 06/11 | A | −450.000 | `refund.RF02` → `sales_line.SL03` |

Việc giữ `source_event_id` cho phép kiểm tra một khoản trong KPI bắt nguồn từ bản ghi nào. Tuy nhiên, **một mã nguồn không đủ nếu bảng nguồn thay đổi theo thời gian**: để tái hiện số liệu đã phát hành còn cần snapshot hoặc bản ghi lịch sử tương ứng với lần chạy.

**SQL minh họa logic biến đổi** (tên bảng và cú pháp ngày giờ cần điều chỉnh theo hệ quản trị; `posting_date` giả định đã chuẩn hóa theo múi giờ báo cáo):

~~~sql
WITH revenue_events AS (
    SELECT
        'SALE' AS source_event_type,
        s.sale_line_id AS source_event_id,
        s.posting_date,
        s.store_id,
        s.gross_amount_vnd - s.discount_amount_vnd AS amount_vnd
    FROM stg_sales_line s
    WHERE s.status = 'POSTED'

    UNION ALL

    SELECT
        'REFUND' AS source_event_type,
        r.refund_id AS source_event_id,
        r.posting_date,
        s.store_id,
        -r.refund_amount_vnd AS amount_vnd
    FROM stg_refund r
    JOIN stg_sales_line s
      ON r.sale_line_id = s.sale_line_id
    WHERE r.status = 'POSTED'
)
SELECT store_id, SUM(amount_vnd) AS net_revenue_vnd
FROM revenue_events
WHERE posting_date BETWEEN DATE '2026-11-03' AND DATE '2026-11-06'
GROUP BY store_id;
~~~

**Giả định cần kiểm tra trong dự án thật:** `sale_line_id` là duy nhất, khoản hoàn tham chiếu đúng một dòng bán, số hoàn không vượt chính sách hoàn hợp lệ, `POSTED` có cùng ý nghĩa giữa hai hệ thống và đơn vị tiền tệ đã thống nhất. Nếu bảng bán chứa nhiều phiên bản trạng thái của cùng dòng, phải chọn phiên bản hợp lệ theo quy tắc trước khi JOIN; nếu không, khoản hoàn có thể bị nhân bản.

### 6.3. Truy vết một thẻ KPI

Một tài liệu ngắn cho thẻ **“Doanh thu thuần”** trên dashboard có thể ghi:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Report ID / thành phần | `RPT_SALES_DAILY` / `CARD_NET_REVENUE` |
| Metric ID / phiên bản | `net_revenue_vnd` / `1.0` |
| Công thức | SUM(`fact_revenue_event.amount_vnd`) theo ngày hạch toán |
| Mức hạt nguồn measure | Một sự kiện bán hoặc hoàn tiền, với khóa loại sự kiện + mã nguồn |
| Tầng dữ liệu | `stg_sales_line`, `stg_refund` → `fact_revenue_event` |
| Bộ lọc ví dụ | 03–06/11/2026; tất cả cửa hàng; `POSTED` |
| Kết quả chờ đối soát | **1.500.000 VND** |
| Chủ sở hữu định nghĩa | Người phụ trách nghiệp vụ doanh thu (chỉ định cụ thể khi triển khai) |
| Lần tải báo cáo | Run ID và thời gian chốt phải lấy từ thực tế của lần chạy, không suy từ ngày dữ liệu |
| Phiên bản logic | Mã phiên bản mô hình và từ điển chỉ số áp dụng cho lần công bố |

Người sử dụng báo cáo không nhất thiết nhìn thấy toàn bộ metadata, nhưng nhóm vận hành phải có cách tra cứu **từ Report ID đến Metric ID, mô hình và nguồn**. Nếu cần khoan sâu để đối soát, việc truy xuất chi tiết phải tuân thủ phân quyền nguồn.

### 6.4. Quy tắc đối soát và kiểm tra chất lượng

Đặt kiểm tra tại nhiều bước, thay vì chỉ xem tổng trên dashboard:

| Vị trí kiểm tra | Điều kiện kiểm tra | Kết quả mẫu |
|---|---|---|
| Sau trích xuất | 3 dòng bán và 2 dòng hoàn, khóa nguồn không trùng | **3 SALE + 2 REFUND** |
| Sau chuẩn hóa | Không thiếu mã nguồn, thời gian hoặc cửa hàng cần cho báo cáo; tiền hợp lệ | 5 sự kiện có thể tổng hợp |
| Sau biến đổi | SUM thành phần bán sau giảm = 2.250.000; SUM trị tuyệt đối hoàn = 750.000 | **Đạt** |
| Ở fact/measure | Tổng toàn kỳ = tổng theo từng cửa hàng, với cùng phạm vi lọc | **1.500.000 = 1.000.000 + 500.000** |
| Ở báo cáo | Thẻ tổng và biểu đồ theo cửa hàng dùng cùng metric và kỳ | **Khớp** |
| Sau cập nhật | Ghi Run ID, giờ chốt, số dòng, kết quả kiểm tra và cảnh báo nếu lỗi | Cần log lần chạy thực |

Không nên đặt ngưỡng “cho phép lệch 1%” tùy tiện cho phép đối soát vốn phải bằng nhau theo số tiền chính xác. Nếu quy trình có làm tròn, chênh lệch cho phép phải được định nghĩa theo quy tắc làm tròn và đơn vị đo, không lấy lý do “dữ liệu lớn” để bỏ qua sai lệch.

## 7. Tình huống điều tra: vì sao số trên báo cáo bị thấp?

Giả sử báo cáo sau một lần cập nhật hiển thị doanh thu thuần **900.000 VND** thay vì **1.500.000 VND** trong dữ liệu mẫu. Khi lần ngược lineage, nhóm BI phát hiện bảng hoàn `refund.RF01` đã được JOIN trực tiếp với **ba sự kiện trạng thái giao hàng** của dòng bán SL02. Vì JOIN không bảo đảm một khoản hoàn ứng với một dòng ở phía liên kết, số tiền hoàn RF01 = 300.000 bị nhân thành **900.000**.

~~~text
Đúng:  tổng hoàn = RF01 (300.000) + RF02 (450.000)
                 = 750.000 VND

Sai:   tổng hoàn = RF01 lặp 3 lần (900.000) + RF02 (450.000)
                 = 1.350.000 VND

Doanh thu thuần sai = 2.250.000 - 1.350.000
                    = 900.000 VND
Độ lệch so với đúng = -600.000 VND
~~~

Quy trình tìm lỗi hợp lý:

1. **Xác nhận phạm vi:** cùng kỳ hạch toán, bộ lọc, quyền xem, phiên bản metric và lần cập nhật.
2. **Kiểm tra lớp KPI:** thẻ dùng đúng measure; phép SUM không lọc mất một nhóm sự kiện.
3. **Lần về fact:** đối chiếu số sự kiện dự kiến (5), tìm `source_event_id` xuất hiện nhiều lần bất thường.
4. **Lần về bước JOIN:** phát hiện quan hệ một-nhiều đến bảng trạng thái giao hàng; xem khóa và điều kiện JOIN.
5. **Sửa nguyên nhân:** xác định đúng mức hạt của dữ liệu hoàn; không đưa bảng nhiều sự kiện trực tiếp vào phép tính tiền hoàn, hoặc chuẩn hóa một bản ghi liên kết hợp lệ theo quy tắc nghiệp vụ.
6. **Đối soát lại:** xác nhận tổng hoàn 750.000, doanh thu thuần 1.500.000, tổng theo cửa hàng khớp, log thay đổi có phiên bản.
7. **Đánh giá tác động:** kiểm tra mọi KPI và báo cáo khác sử dụng cùng fact đã bị nhân bản; nếu số từng công bố sai, ghi nhận và xử lý phát hành lại theo quy trình.

Đây là ví dụ vì sao cần **truy vết đến mức phép JOIN và khóa**, không chỉ một sơ đồ “bảng A → bảng B”. Việc thay đổi JOIN còn cần kiểm thử các trường hợp **đơn có nhiều lần giao, hoàn một phần và dữ liệu trạng thái đến muộn**.

## 8. Ghi quan hệ phụ thuộc để đánh giá thay đổi

Trong vận hành thực tế, rủi ro thường xuất hiện khi đổi cấu trúc bảng, lịch tải, công thức KPI hoặc nguồn dữ liệu.

Ví dụ: hệ thống hoàn tiền đổi trường `refund_amount_vnd` thành `approved_refund_amount_vnd`. Để đánh giá tác động, dùng truy vết xuôi:

~~~text
refund.refund_amount_vnd
    -> stg_refund.refund_amount_vnd
    -> build_revenue_events (logic hoàn tiền âm)
    -> fact_revenue_event.amount_vnd
    -> metric net_revenue_vnd
    -> RPT_SALES_DAILY / CARD_NET_REVENUE
    -> bảng tổng hợp doanh thu và người sử dụng có liên quan
~~~

**Câu hỏi bắt buộc trước khi thay đổi:**

- Trường mới có **cùng ý nghĩa nghiệp vụ** với trường cũ không, hay chuyển từ “tiền hoàn yêu cầu” sang “tiền hoàn được phê duyệt”?
- Kiểu dữ liệu, đơn vị, NULL, số âm và thời gian hiệu lực có đổi không?
- Các mô hình hoặc báo cáo nào phụ thuộc trực tiếp/gián tiếp? Có file Excel thủ công nào chưa được đăng ký trong danh mục?
- Dữ liệu lịch sử có cần tính lại theo định nghĩa mới? Nếu cần, giữ hay thay thế phiên bản đã công bố?
- Ai duyệt và cần kiểm tra đối soát nào trước khi phát hành?

Không coi việc đổi tên cột là thay đổi kỹ thuật thuần túy nếu **ngữ nghĩa nghiệp vụ** thay đổi. Khi thay KPI, nên ghi phiên bản mới, mốc hiệu lực, lý do, người phê duyệt và thông báo ảnh hưởng tới việc so sánh các kỳ.

## 9. Duy trì lineage với Excel, Power BI, Tableau và Looker

Nguyên tắc chung là **tài liệu hóa logic tại nơi quản lý được phiên bản** và liên kết tới danh mục report/metric. Mức tự động hóa thực tế phụ thuộc phiên bản công cụ, hạ tầng và cách tổ chức dữ liệu.

| Môi trường | Cách ghi nhận nên có | Điểm cần cảnh giác |
|---|---|---|
| **Excel / Power Query** | Tên file và phiên bản, sheet/bảng nguồn, truy vấn Power Query, phạm vi dữ liệu, bảng công thức, người chịu trách nhiệm và lần làm mới | Sao chép giá trị thủ công, sửa công thức tại ô, tệp gửi qua email và liên kết tệp ngoài có thể làm đứt chuỗi truy vết |
| **Power BI** | Dataset/semantic model, các truy vấn Power Query, quan hệ bảng, measure DAX, báo cáo/visual phụ thuộc, lịch refresh và log cập nhật | Một thẻ visual có thể có nhiều measure, filter và quan hệ; sơ đồ model một mình không chứng minh dữ liệu đã đối soát |
| **Tableau** | Data source, join/relationship, calculated field, worksheet, dashboard, bộ lọc, thời gian extract/refresh và chủ sở hữu | Calculated field hoặc lọc ở cấp worksheet có thể khiến số khác với kết quả trong nguồn |
| **Looker** | Connection/model, Explore, view, measure/dimension định nghĩa trong LookML, dashboard/tile và lịch chạy | Cần kiểm tra logic SQL sinh ra, điều kiện join, fanout và sự phụ thuộc vào lớp mô hình |

Một số nền tảng có chức năng xem phụ thuộc hoặc mô tả lineage tự động. Tuy vậy, **logic ngoại lệ nghiệp vụ, bảng tính ngoài hệ thống, việc đổi tên thủ công và dữ liệu chép tay** thường cần quy trình bổ sung. Đừng gắn nhãn “truy vết đầy đủ” khi chỉ theo dõi được quan hệ cấp dataset.

Trong dự án nhỏ, có thể bắt đầu bằng **bảng danh mục metadata**, **sơ đồ phụ thuộc** và **nhật ký lần cập nhật**. Khi hệ thống lớn hơn, tổ chức có thể quản lý chúng qua công cụ catalog, kho mã, bộ kiểm thử dữ liệu và metadata vận hành; cần giữ khóa định danh thống nhất giữa các nơi.

## 10. Quy trình vận hành và trách nhiệm

Một quy trình truy vết khả thi gồm:

1. **Đăng ký trước khi phát triển:** tạo ID cho nguồn, mô hình, metric, báo cáo; gán chủ sở hữu và ghi mức hạt, phạm vi, quyền.
2. **Ghi mapping cùng lúc viết logic:** có nguồn/đích, trường, điều kiện JOIN, filter, phép tính, phiên bản và phép kiểm thử.
3. **Chạy đối soát có log:** lưu lần chạy, phiên bản code, thời điểm dữ liệu, số lượng bản ghi, kết quả kiểm tra và thông tin lỗi.
4. **Liên kết với báo cáo:** mỗi KPI/visual quan trọng chỉ rõ metric, dataset và phiên bản đang dùng; hiển thị giờ cập nhật cho người xem.
5. **Quản lý thay đổi:** chạy kiểm tra tác động theo chiều xuôi, thử nghiệm lại số liệu, xác nhận định nghĩa, cập nhật tài liệu và phát hành theo quy trình.
6. **Rà soát định kỳ:** phát hiện nguồn không còn được cập nhật, cột không được sử dụng, báo cáo không có chủ sở hữu, truy vết bị đứt và quyền truy cập lỗi thời.

### Bảo mật khi truy vết

Lineage hữu ích vì có thể chỉ tới mã giao dịch gốc, nhưng đường truy vết **không phải lý do để mở toàn bộ dữ liệu cá nhân** cho người xem dashboard. Nên lưu ID kỹ thuật và liên kết nội bộ, giới hạn quyền xem bản ghi gốc, che thông tin nhạy cảm và tránh đưa mật khẩu, token hoặc dữ liệu khách hàng vào tài liệu hay log. Quyền truy vết chi tiết phải tương thích với quyền truy cập dữ liệu nguồn và quy định lưu giữ của tổ chức.

### Những lỗi tài liệu hóa thường gặp

| Sai sót | Tác động | Cách khắc phục |
|---|---|---|
| Chỉ ghi “nguồn ERP” | Không biết bảng/cột nào tạo KPI | Ghi tên logic nguồn, cột, khóa và chủ dữ liệu |
| Chỉ lưu câu SQL hiện tại | Không giải thích được kết quả đã công bố tháng trước | Lưu phiên bản xử lý và snapshot/log tương ứng |
| Không ghi cách xử lý hoàn/hủy | Tổng doanh thu khác giữa nghiệp vụ và BI | Chốt định nghĩa, phạm vi và ví dụ giao dịch |
| Bỏ qua mức hạt và tính duy nhất | JOIN nhân dòng khiến tiền bị cộng lặp | Ghi khóa, cardinality và kiểm thử đối soát sau JOIN |
| Không nối KPI với dashboard | Đổi metric nhưng quên báo cáo phụ thuộc | Gắn ID metric/dataset/report và kiểm tra ảnh hưởng xuôi |
| Không ghi giờ chốt, chỉ ghi “cập nhật hằng ngày” | Người xem không biết dữ liệu đã đến thời điểm nào | Hiển thị event cutoff, refresh time và trạng thái làm mới |
| Cho phép sửa trực tiếp trong file xuất mà không lưu nguồn | Không giải thích được khác biệt giữa các bản báo cáo | Ghi thay đổi, quản lý phiên bản và hạn chế thao tác ngoài luồng |

## 11. Bài thực hành: truy nguồn và đánh giá tác động

Sử dụng **toàn bộ dữ liệu giả định** ở mục 6, không cần truy cập hệ thống ngoài. Giả sử dashboard có các bộ lọc ngày hạch toán và cửa hàng.

1. Vẽ chuỗi từ bảng bán và hoàn tiền đến fact, metric và thẻ doanh thu thuần. Chú thích **mức hạt và khóa** tại mỗi điểm.
2. Viết một dòng mapping cho chỉ số `net_revenue_vnd`: liệt kê trường nguồn, cách tính tiền bán và hoàn, cột đích và ID báo cáo.
3. Tính doanh thu thuần **cửa hàng B trong khoảng 03–06/11/2026**, rồi nêu những ID nguồn cần kiểm tra nếu thẻ của B hiển thị sai.
4. Giả sử RF01 bị nhân ba do JOIN với bảng trạng thái giao hàng. Tính tổng hoàn sai, tổng doanh thu thuần sai; chỉ rõ phép kiểm tra nào sẽ phát hiện lỗi.
5. Giả sử `refund_amount_vnd` được đổi tên và đồng thời đổi ý nghĩa thành “số hoàn được phê duyệt”, nhưng khoản hoàn thực tế có thể phát sinh sau phê duyệt. Nêu ít nhất **ba câu hỏi** cần làm rõ trước khi cập nhật metric và báo cáo.
6. Đề xuất **ba trường metadata vận hành** để người phụ trách biết thẻ KPI đang dùng dữ liệu của lần cập nhật nào.

### Gợi ý tự đối chiếu

- Chuỗi hợp lý: `sales_line` và `refund` → bước staging/chuẩn hóa có khóa nguồn → `fact_revenue_event` (một sự kiện bán/hoàn) → `net_revenue_vnd` → `RPT_SALES_DAILY.CARD_NET_REVENUE`.
- Nguồn tiền bán là `gross_amount_vnd - discount_amount_vnd`; nguồn hoàn là `refund_amount_vnd` với dấu âm, gắn `store_id` từ dòng bán gốc và dùng ngày hạch toán từng sự kiện.
- Cửa hàng B = **800.000 − 300.000 = 500.000 VND**. Các nguồn liên quan trực tiếp là **SL02 và RF01**; cần kiểm tra cả quan hệ và số bản ghi sau JOIN.
- RF01 bị lặp ba lần thì tổng hoàn = **900.000 + 450.000 = 1.350.000 VND**; doanh thu thuần báo cáo = **2.250.000 − 1.350.000 = 900.000 VND**. Đối soát tổng hoàn với nguồn, kiểm tra khóa sự kiện duy nhất và đếm dòng fact theo ID nguồn sẽ phát hiện sai lệch.
- Cần hỏi liệu ngày hạch toán lấy lúc **phê duyệt** hay lúc **chi tiền**, giá trị có thể thay đổi sau phê duyệt không, ai xác nhận định nghĩa mới, có phải tính lại lịch sử và báo cáo nào bị ảnh hưởng.
- Có thể lưu **run_id**, **source_data_cutoff_at** (mốc dữ liệu đã chốt), **refreshed_at** (giờ cập nhật), cùng với phiên bản metric/model và kết quả kiểm tra chất lượng.

## Ghi nhớ

**Một con số BI đáng tin phải lần được đường đi từ báo cáo về KPI, mô hình dữ liệu, phép biến đổi và nguồn gốc.** Hệ thống truy vết cần ghi cả ý nghĩa nghiệp vụ lẫn kỹ thuật: mức hạt, khóa, phép tính, quy tắc thời gian, chủ sở hữu, phiên bản và bằng chứng chạy thực tế. Truy vết ngược giúp điều tra sai số; truy vết xuôi giúp kiểm soát ảnh hưởng của thay đổi. Kết hợp metadata, lineage và đối soát trong quy trình cập nhật sẽ giúp bảng tính, báo cáo và dashboard trên Excel, Power BI, Tableau hoặc Looker phục vụ quyết định kinh doanh có cơ sở kiểm chứng.
