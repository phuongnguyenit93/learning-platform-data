# Quản lý chỉ số dùng lại và tránh nhân bản logic giữa các báo cáo

> **Chương:** Lớp ngữ nghĩa  
> **Phạm vi:** Business Intelligence (BI) phục vụ ra quyết định: chuẩn hóa chỉ số, xây dựng mô hình dữ liệu, thiết kế báo cáo và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

Hai báo cáo cùng ghi “doanh thu thuần tháng 11” nhưng một báo cáo trả **3,05 triệu VND**, báo cáo khác trả **3,28 triệu VND**. Người dùng không biết bản nào để đưa vào cuộc họp; đội BI phải lục lại SQL, DAX, công thức Excel và các điều kiện lọc riêng của từng báo cáo. Cốt lõi của vấn đề có thể là **mỗi báo cáo tự tạo một phiên bản logic KPI** thay vì dùng một định nghĩa chung.

**Lớp ngữ nghĩa (semantic layer)** biến trường và bảng kỹ thuật thành các khái niệm kinh doanh có tên, định nghĩa, quan hệ, phép tính, phạm vi lọc và quyền truy cập thống nhất. Quản lý chỉ số dùng lại không có nghĩa mọi báo cáo phải trông giống nhau: báo cáo có thể có giao diện và chiều phân tích khác nhau, nhưng cùng một KPI, kỳ và phạm vi phải trả về **cùng kết quả có thể đối soát**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt bảng dữ liệu vật lý, lớp mô hình dữ liệu, **metric/measure**, chiều phân tích và lớp ngữ nghĩa.
2. Tạo **hợp đồng chỉ số (metric contract)** đủ rõ để nhiều báo cáo dùng lại cùng một định nghĩa.
3. Tổ chức **metric catalog**, chủ sở hữu, phụ thuộc giữa chỉ số gốc và chỉ số dẫn xuất, trạng thái chứng nhận và vòng đời phiên bản.
4. Nhận diện những cách nhân bản logic thường gặp trong SQL, DAX, Excel, Tableau và Looker, rồi chọn điểm tái sử dụng phù hợp.
5. Thiết kế phép tổng hợp đúng cho doanh thu, số đơn, AOV, tỷ trọng và các tỷ lệ; tránh trung bình tỷ lệ sai hoặc JOIN làm nhân bản fact.
6. Kiểm thử việc tái sử dụng qua nhiều báo cáo, bộ lọc, kỳ, quyền xem và snapshot; quản lý thay đổi mà không âm thầm làm lệch số liệu cũ.

## 2. Từ dữ liệu thô đến một ngữ nghĩa được công nhận

Người dùng kinh doanh hỏi “Doanh thu thuần của cửa hàng là bao nhiêu?”, không nhất thiết biết bảng `order_header` có cột `gross_amount`, bảng khác có `refund_amount` hay một trạng thái đơn có tên `COMPLETED`. Lớp ngữ nghĩa nối hai cách nhìn:

~~~text
ERP / CRM / thanh toán / nguồn dữ liệu đã kiểm định
                      |
              Mô hình dữ liệu chuẩn
       (fact, dimension, grain, khóa, lịch sử)
                      |
              LỚP NGỮ NGHĨA
       +------------------------------------+
       | Từ điển kinh doanh                 |
       | KPI/measure dùng chung             |
       | Công thức, bộ lọc, quan hệ, đơn vị  |
       | Quyền, version, nguồn, kiểm thử     |
       +------------------------------------+
                      |
           Các cách tiêu thụ hợp lệ
          /             |           \
   Power BI / Looker  Tableau    Excel / SQL
   các báo cáo         workbook   báo cáo được quản trị
~~~

**Không phải công cụ nào cũng đọc trực tiếp một semantic model của công cụ khác.** Đây là **kiến trúc logic mục tiêu**: cần chọn nền tảng chia sẻ metric, endpoint truy vấn, mô hình hoặc dataset được chứng nhận và cơ chế xuất dữ liệu phù hợp. Ví dụ một measure DAX trong Power BI không tự biến thành calculated field của Tableau hoặc LookML trong Looker. Nếu có nhiều nền tảng, tổ chức phải xác định **nơi nào là chuẩn**, cách các nền tảng sử dụng hoặc triển khai có kiểm thử tương đương.

| Thành phần | Nhiệm vụ | Ví dụ |
|---|---|---|
| **Dữ liệu nguồn** | Ghi nhận sự kiện và thực thể nghiệp vụ | Đơn hàng, thanh toán, hoàn tiền, cửa hàng |
| **Mô hình chuẩn** | Làm sạch, định nghĩa hạt, quan hệ, khóa, thời gian | `fact_order` một dòng/đơn; `dim_store` một dòng/cửa hàng |
| **Dimension** | Trả lời *phân tích theo chiều nào?* | `store`, `report_date`, `region` |
| **Base measure** | Tổng hợp đại lượng gốc theo phạm vi lọc | `completed_order_count`, `net_revenue_vnd` |
| **Derived metric** | Phép tính dựa trên measure đã chuẩn | `aov_vnd` = doanh thu thuần / số đơn |
| **Metric catalog** | Định nghĩa, chủ sở hữu, version, nguồn, trạng thái | `KPI-SALES-01` — Doanh thu thuần |
| **Lớp tiêu thụ** | Trình bày, xuất, cảnh báo, dashboard | Biểu đồ theo cửa hàng, thẻ KPI, báo cáo tháng |

**Phân biệt hai việc:** *chuẩn hóa dữ liệu* làm cho fact và dimension đáng tin; *chuẩn hóa ngữ nghĩa* làm cho cùng một câu hỏi kinh doanh được tính thống nhất. Cả hai đều cần thiết. Một semantic layer không thể sửa doanh thu bị nhân đôi do khóa nguồn sai mà không có quy tắc xử lý đúng.

## 3. Dấu hiệu KPI đang bị nhân bản logic

Một số biểu hiện dễ gặp:

- Cùng chỉ số nhưng ba dashboard có ba công thức `SUM(...)` khác nhau.
- Nhóm tài chính loại đơn `CANCELLED`; nhóm marketing lại đếm tất cả đơn có tạo phiếu.
- Một báo cáo tính AOV = doanh thu / số đơn, báo cáo khác lấy trung bình AOV từng cửa hàng.
- Một file Excel tự trừ thêm khoản hoàn tiền, nhưng bản Power BI chưa nhận thay đổi.
- Hai measure cùng tên “Profit Margin” nhưng một bên lấy **lợi nhuận/doanh thu**, bên kia lấy **lợi nhuận/giá vốn**.
- Người dùng sao chép dashboard rồi sửa DAX/SQL ngay trong bản sao; không có lịch sử xét duyệt.
- Cùng chỉ số xuất hiện dưới nhiều tên như `Net Sales`, `Net Revenue`, “Doanh số thuần”, không rõ có phải một nghĩa.

Vấn đề không chỉ là **trùng văn bản công thức**. Có hai trường hợp khác nhau:

1. **Trùng nghĩa nhưng nhiều triển khai:** nên hợp nhất thành một metric dùng chung hoặc nhiều triển khai được kiểm tra tương đương.
2. **Trùng tên nhưng khác nghĩa:** phải tách thành hai metric có tên và đặc tả rõ, ví dụ `Đơn đặt` và `Đơn hoàn tất`, không ép dùng cùng một công thức vì tên gần giống.

### 3.1. Kiểm kê trước khi hợp nhất

Tạo bảng đối chiếu các công thức hiện có:

| Vị trí | Tên đang dùng | Công thức/phạm vi thực tế | Phát hiện |
|---|---|---|---|
| Dashboard điều hành | Doanh thu thuần | Đơn `COMPLETED`, trừ giảm giá và hoàn tiền | Ứng viên định nghĩa chuẩn |
| Dashboard vận hành | Doanh số | Tiền hàng của đơn `COMPLETED`, chưa trừ giảm giá | **Chỉ số khác**, không phải cùng KPI |
| Excel tài chính | Net Revenue | Đơn `COMPLETED`, trừ giảm giá, hoàn tiền theo snapshot chốt | Cần thống nhất chính sách kỳ/snapshot với chuẩn |
| Biểu đồ theo vùng | Doanh thu bình quân | `AVERAGE` của doanh thu từng cửa hàng | Không phải doanh thu toàn vùng; cần đặt tên đúng |

Đối với từng nơi, lưu **đường dẫn báo cáo, người sở hữu, công thức, dữ liệu nguồn, phiên bản, tần suất sử dụng và mức ảnh hưởng**. Hợp nhất từ từ theo mức độ rủi ro, không xóa các measure cũ trước khi biết báo cáo nào đang phụ thuộc vào chúng.

## 4. Một KPI dùng lại cần “hợp đồng” gì?

Một **metric contract** là bản mô tả đủ chính xác để người khác có thể triển khai, đối soát và biết khi nào không được dùng chỉ số. Tài liệu không cần quá dài, nhưng các trường quan trọng không nên mơ hồ.

| Trường | Ý nghĩa | Ví dụ cho `KPI-SALES-NET-01` |
|---|---|---|
| **Mã bền vững** | ID không đổi chỉ vì đổi nhãn hiển thị | `KPI-SALES-NET-01` |
| **Tên hiển thị và bí danh** | Từ kinh doanh được chấp thuận | Doanh thu thuần (VND); `Net Revenue` |
| **Câu hỏi được trả lời** | Người dùng được phép suy luận điều gì? | Tổng tiền thuần của đơn hoàn tất theo kỳ tạo đơn đã chuẩn hóa |
| **Định nghĩa và công thức** | Thành phần cộng/trừ; không chỉ có tên | Tổng `gross_vnd - discount_vnd - refund_vnd` |
| **Tập bản ghi hợp lệ** | Bộ lọc mặc định, ngoại lệ | Chỉ `status = 'COMPLETED'` |
| **Mức hạt** | Mỗi dòng gốc đại diện cho gì? | Một dòng/đơn trên một snapshot |
| **Nguồn và quan hệ** | Fact, dimension, join path, khóa | `fact_order`, `dim_store` qua `store_id` |
| **Chiều được phép** | Có thể phân tích theo trường nào? | Cửa hàng, vùng, tháng tạo đơn |
| **Thời gian và cutoff** | Ngày nào, múi giờ nào, có khóa sổ không? | `created_date_local` theo `Asia/Ho_Chi_Minh`, kỳ đầu bao gồm/cuối loại trừ |
| **Đơn vị/định dạng** | Giá trị lưu và cách hiển thị | VND; lưu số nguyên tiền, hiển thị dấu phân tách hàng nghìn |
| **Quy tắc NULL/0** | Thiếu nguồn, mẫu số 0, số âm | Chặn thiếu trường tiền bắt buộc; AOV không xác định nếu 0 đơn |
| **Phạm vi lọc/quyền** | Ai được xem số của đối tượng nào? | Người quản lý chỉ xem các cửa hàng được cấp |
| **Phụ thuộc** | Metric nào xây từ metric nào? | AOV phụ thuộc doanh thu thuần và số đơn hoàn tất |
| **Tần suất và độ mới** | Số thay đổi khi nào? | Refresh mỗi ngày; bản chốt theo lịch duyệt |
| **Người chịu trách nhiệm** | Ai phê duyệt nghĩa; ai vận hành | Chủ KPI kinh doanh/tài chính, nhóm BI chịu trách nhiệm kỹ thuật |
| **Version/trạng thái** | Phạm vi hiệu lực và lịch thay đổi | `v1.0`, `CERTIFIED` cho kỳ đã phê duyệt |
| **Kiểm thử và nguồn tham chiếu** | Làm sao chứng minh đúng? | Tập mẫu, đáp án độc lập, tổng đối soát theo cửa hàng |

Không nên định nghĩa “doanh thu chuẩn” chỉ bằng `SUM(amount)`. Cần biết `amount` là tiền hàng, tiền thanh toán, doanh thu kế toán hay giá trị dự kiến, và các phép JOIN có nhân bản dòng không.

### 4.1. Metric ID khác nhãn

Nhãn người dùng có thể thay “Doanh số thuần” thành “Doanh thu thuần” để dễ hiểu mà **không đổi ngữ nghĩa**. Ngược lại, thay từ kỳ *tạo đơn* sang kỳ *thanh toán* là thay đổi định nghĩa, dù nhãn không đổi. Vì vậy nên có **mã ID bền vững** cùng **phiên bản định nghĩa**, thay vì nhận dạng một KPI chỉ bằng tên trên màn hình.

### 4.2. Metric gốc và metric dẫn xuất

Xây một **đồ thị phụ thuộc** đơn giản:

~~~text
fact_order (một dòng / đơn hợp lệ)
         |
         +---- gross_revenue_vnd
         +---- discount_vnd
         +---- refund_vnd
         +---- completed_order_count
         |
         v
  net_revenue_vnd
         |
         +------------------+
         |                  |
         v                  v
      aov_vnd       revenue_share (có quy tắc mẫu số)
~~~

\[
\text{Net Revenue}=\text{Gross Revenue}-\text{Discount}-\text{Refund}
\]

\[
\text{AOV}=\frac{\text{Net Revenue}}{\text{Completed Order Count}}
\]

**AOV không phải cột cộng được**. Khi chuyển từ cửa hàng lên vùng, phép tính đúng là **tổng doanh thu / tổng số đơn**, không phải trung bình AOV từng cửa hàng. Giữ các base measure dùng chung giúp tránh lặp và tránh tổng hợp sai.

## 5. Ví dụ xuyên suốt: xây metric dùng chung từ dữ liệu đơn hàng

Đây là **bộ dữ liệu giả lập độc lập** cho bài học, không phải dữ liệu doanh nghiệp thực tế. Giả sử `fact_order` có đúng **một dòng cho một đơn trong một snapshot thống nhất**; các trường tiền đều là VND, không rỗng, không có JOIN phát sinh thêm dòng. `created_date_local` đã chuẩn hóa theo giờ Việt Nam; chỉ lấy tháng 11/2026.

| order_id | created_date_local | store_id | status | gross_vnd | discount_vnd | refund_vnd |
|---|---|---|---|---:|---:|---:|
| O-01 | 2026-11-02 | CH-BAC | COMPLETED | 1.000.000 | 100.000 | 0 |
| O-02 | 2026-11-03 | CH-BAC | COMPLETED | 500.000 | 0 | 50.000 |
| O-03 | 2026-11-04 | CH-NAM | COMPLETED | 800.000 | 80.000 | 20.000 |
| O-04 | 2026-11-05 | CH-NAM | CANCELLED | 900.000 | 0 | 0 |
| O-05 | 2026-11-06 | CH-BAC | PENDING | 400.000 | 0 | 0 |
| O-06 | 2026-11-07 | CH-NAM | COMPLETED | 300.000 | 0 | 0 |
| O-07 | 2026-11-08 | CH-BAC | COMPLETED | 200.000 | 0 | 0 |
| O-08 | 2026-11-09 | CH-NAM | COMPLETED | 600.000 | 50.000 | 50.000 |

Các KPI trong ví dụ:

| Mã logic | Tên | Cách tính chuẩn |
|---|---|---|
| `gross_revenue_vnd` | Tiền hàng hợp lệ | Tổng `gross_vnd` của đơn `COMPLETED` |
| `discount_vnd` | Giảm giá đơn hợp lệ | Tổng `discount_vnd` của cùng tập đơn |
| `refund_vnd` | Hoàn tiền đơn hợp lệ | Tổng `refund_vnd` của cùng tập đơn và snapshot |
| `net_revenue_vnd` | Doanh thu thuần | `gross_revenue_vnd - discount_vnd - refund_vnd` |
| `completed_order_count` | Số đơn hoàn tất | Số mã đơn `COMPLETED` duy nhất |
| `aov_vnd` | Giá trị đơn bình quân | `net_revenue_vnd / completed_order_count` |
| `store_revenue_share` | Tỷ trọng doanh thu cửa hàng | Doanh thu cửa hàng / doanh thu toàn phạm vi tham chiếu được định nghĩa |

### 5.1. Tự đối soát trước khi viết measure

Tập được tính gồm **O-01, O-02, O-03, O-06, O-07, O-08**. O-04 hủy và O-05 chờ xử lý không được tính. Thành phần tiền:

\[
\text{Gross}=1.000.000+500.000+800.000+300.000+200.000+600.000
=3.400.000
\]

\[
\text{Discount}=100.000+80.000+50.000=230.000
\]

\[
\text{Refund}=50.000+20.000+50.000=120.000
\]

\[
\text{Net}=3.400.000-230.000-120.000
=\boxed{3.050.000\ \text{VND}}
\]

Kết quả theo cửa hàng:

| Cửa hàng | Đơn hoàn tất | Gross (VND) | Giảm giá (VND) | Hoàn tiền (VND) | Net (VND) | AOV (VND/đơn) |
|---|---:|---:|---:|---:|---:|---:|
| **CH-BAC** | 3 | 1.700.000 | 100.000 | 50.000 | **1.550.000** | **516.666,67** |
| **CH-NAM** | 3 | 1.700.000 | 130.000 | 70.000 | **1.500.000** | **500.000** |
| **Tổng** | **6** | **3.400.000** | **230.000** | **120.000** | **3.050.000** | **508.333,33** |

Tỷ trọng doanh thu CH-BAC = \(1.550.000/3.050.000\approx50,82\%\); CH-NAM \(\approx49,18\%\). Tổng AOV là **3.050.000 / 6 = 508.333,33 VND/đơn**; không tính bằng cách cộng hai AOV. Trong bộ mẫu này số đơn ở hai cửa hàng bằng nhau, nên trung bình của hai AOV tình cờ trùng tổng; điều đó **không làm phép trung bình đơn giản trở thành quy tắc tổng quát**.

### 5.2. Logic “dùng một lần” và logic “dùng lại”

**Cách dễ gây lệch:** mỗi báo cáo tự viết:

~~~sql
-- Báo cáo A: còn tính cả đơn CANCELLED nếu không có điều kiện lọc.
SELECT SUM(gross_vnd - discount_vnd - refund_vnd)
FROM fact_order;
~~~

~~~sql
-- Báo cáo B: có lọc COMPLETED nhưng lại quên trừ hoàn tiền.
SELECT SUM(gross_vnd - discount_vnd)
FROM fact_order
WHERE status = 'COMPLETED';
~~~

Cả hai công thức đều tạo ra một con số có vẻ hợp lý nhưng không phải KPI `net_revenue_vnd` đã định nghĩa. Cần **một định nghĩa có chủ sở hữu và phép kiểm tra**, rồi các báo cáo sử dụng qua lớp ngữ nghĩa hoặc truy vấn được quản trị.

## 6. Thiết kế lớp chỉ số dùng chung bằng SQL

SQL có thể đóng vai trò **nguồn triển khai chuẩn** cho nhiều nền tảng khi tổ chức quyết định cung cấp một view/bảng đã kiểm định. Dưới đây là một phép truy vấn độc lập minh họa logic; cú pháp `DATE '...'` có thể cần điều chỉnh theo hệ quản trị SQL.

~~~sql
WITH eligible_orders AS (
    -- Hạt: một dòng / đơn COMPLETED, tại một snapshot thống nhất.
    SELECT
        order_id,
        store_id,
        gross_vnd,
        discount_vnd,
        refund_vnd,
        gross_vnd - discount_vnd - refund_vnd AS net_vnd
    FROM fact_order
    WHERE status = 'COMPLETED'
      AND created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
),
by_store AS (
    -- Hạt: một dòng / cửa hàng.
    SELECT
        store_id,
        COUNT(DISTINCT order_id) AS completed_order_count,
        SUM(gross_vnd) AS gross_revenue_vnd,
        SUM(discount_vnd) AS discount_vnd,
        SUM(refund_vnd) AS refund_vnd,
        SUM(net_vnd) AS net_revenue_vnd
    FROM eligible_orders
    GROUP BY store_id
)
SELECT
    store_id,
    completed_order_count,
    net_revenue_vnd,
    1.0 * net_revenue_vnd
        / NULLIF(completed_order_count, 0) AS aov_vnd,
    1.0 * net_revenue_vnd
        / NULLIF(SUM(net_revenue_vnd) OVER (), 0)
        AS store_revenue_share
FROM by_store
ORDER BY store_id;
~~~

Kết quả sẽ có hai dòng CH-BAC và CH-NAM, với tổng doanh thu **3.050.000 VND** như đáp án. Khi thiết kế thành **view chuẩn**, có thể đưa bộ lọc ngày thành điều kiện do truy vấn tiêu thụ cung cấp, nhưng phải đảm bảo ngữ nghĩa KPI giống hợp đồng. **Không hardcode tháng 11 cho view dùng lâu dài** nếu mục đích là phân tích nhiều kỳ.

Nếu nhiều báo cáo cùng dùng dữ liệu qua **view `eligible_orders` được quản trị**, cần phân biệt:

- View định nghĩa **tập đơn hợp lệ và trường tiền ở mức đơn**.
- Lớp metric định nghĩa **base measure và metric dẫn xuất** trong bộ lọc được yêu cầu.
- Dashboard quyết định **chiều hiển thị, màu sắc, bộ lọc người dùng** mà không sửa công thức KPI.

**Quan trọng:** SQL view không tự đảm bảo rằng một nguồn Power BI hay Looker đang kết nối **đúng version, đúng snapshot và đúng quyền**. Các thành phần kết nối, quy tắc refresh, bộ lọc quyền và kiểm thử cần được quản lý cùng định nghĩa.

### 6.1. Chia KPI dẫn xuất bằng thành phần gốc

Với một metric tỷ lệ, giữ tử số/mẫu số làm base measure riêng:

~~~sql
WITH eligible_orders AS (
    SELECT
        order_id,
        store_id,
        gross_vnd - discount_vnd - refund_vnd AS net_vnd
    FROM fact_order
    WHERE status = 'COMPLETED'
      AND created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
)
SELECT
    SUM(net_vnd) AS net_revenue_vnd,
    COUNT(DISTINCT order_id) AS completed_order_count,
    1.0 * SUM(net_vnd)
        / NULLIF(COUNT(DISTINCT order_id), 0) AS aov_vnd
FROM eligible_orders;
~~~

Đây là cách tính lại AOV ở **tổng toàn phạm vi**, không cộng hoặc lấy trung bình vô điều kiện từ các AOV của các nhóm. Sử dụng `COUNT(DISTINCT)` giúp làm rõ đối tượng đếm, nhưng **không sửa được doanh thu bị nhân bản** nếu JOIN trước đó đã nhân các dòng đơn. Phải kiểm tra grain và khóa của bảng nguồn trước.

## 7. Dùng lại trong Power BI, Tableau, Looker và Excel

Các công cụ có cú pháp và kiến trúc khác nhau. Mục tiêu không phải sao chép nguyên công thức, mà là **chốt một hợp đồng KPI** rồi cấu hình điểm chia sẻ khả thi và kiểm thử kết quả.

### 7.1. Power BI: base measure và derived measure

Giả sử bảng `Orders` có đúng một dòng/đơn trong snapshot và các cột tiền số. Một triển khai DAX minh họa:

~~~dax
Gross Revenue VND =
    CALCULATE(
        SUM('Orders'[gross_vnd]),
        KEEPFILTERS('Orders'[status] = "COMPLETED")
    )

Discount VND =
    CALCULATE(
        SUM('Orders'[discount_vnd]),
        KEEPFILTERS('Orders'[status] = "COMPLETED")
    )

Refund VND =
    CALCULATE(
        SUM('Orders'[refund_vnd]),
        KEEPFILTERS('Orders'[status] = "COMPLETED")
    )

Net Revenue VND =
    [Gross Revenue VND] - [Discount VND] - [Refund VND]

Completed Order Count =
    CALCULATE(
        DISTINCTCOUNT('Orders'[order_id]),
        KEEPFILTERS('Orders'[status] = "COMPLETED")
    )

AOV VND =
    DIVIDE([Net Revenue VND], [Completed Order Count])
~~~

Đây là **một nhóm measure dùng chung**; AOV chỉ tham chiếu hai base measure, nên nếu logic hoàn tiền có thay đổi được phê duyệt, các KPI phụ thuộc có thể được cập nhật và kiểm thử cùng nhau. `KEEPFILTERS` giao điều kiện hợp lệ với bộ lọc hiện có; khi dùng slicer `status` chỉ chọn `CANCELLED`, metric này không tự bỏ điều kiện của người dùng để lấy `COMPLETED`. Cần quyết định trước báo cáo có nên cho người dùng lọc trạng thái của KPI đã định nghĩa cố định hay không.

Để tính tỷ trọng doanh thu **trong tất cả cửa hàng được quyền xem**, một lựa chọn DAX khi dimension cửa hàng là `Store`:

~~~dax
Store Revenue Share =
    DIVIDE(
        [Net Revenue VND],
        CALCULATE(
            [Net Revenue VND],
            REMOVEFILTERS('Store')
        )
    )
~~~

Định nghĩa này loại bộ lọc dimension cửa hàng khi tính mẫu số, nhưng **không thể vượt qua quyền Row-Level Security đã thực thi**. Nếu nghiệp vụ muốn tỷ trọng trong **tập cửa hàng người dùng đang chọn**, cần một cách tính khác theo ngữ cảnh chọn, được kiểm thử riêng; không thể mặc định `REMOVEFILTERS` và `ALLSELECTED` thay nhau mà không đổi nghĩa.

**Điểm tái sử dụng:** xuất bản semantic model được quản trị, cho các report được phép dùng trực tiếp measure đó; hạn chế việc tạo measure cùng tên trong từng báo cáo mà không quản lý version. Kiểm tra quyền build, chia sẻ và xuất dữ liệu trong tenant/workspace đang dùng.

### 7.2. Tableau: calculated field từ nguồn đã chuẩn hóa

Với bảng fact có `net_vnd` ở hạt đơn và trường `status`, có thể định nghĩa các phép tổng hợp:

~~~text
// Doanh thu thuần
SUM(IF [status] = 'COMPLETED' THEN [net_vnd] END)

// Số đơn hoàn tất
COUNTD(IF [status] = 'COMPLETED' THEN [order_id] END)

// AOV
IF COUNTD(IF [status] = 'COMPLETED' THEN [order_id] END) = 0
THEN NULL
ELSE
    SUM(IF [status] = 'COMPLETED' THEN [net_vnd] END)
    /
    COUNTD(IF [status] = 'COMPLETED' THEN [order_id] END)
END
~~~

Đây là **cú pháp minh họa** cho phép tính tổng hợp. Khi triển khai, nên định nghĩa các trường được quản trị trong data source được xuất bản, hoặc đưa số đo/logic vào tầng nguồn dùng chung. Xác minh ảnh hưởng của dimension, filter và thứ tự tính toán (bao gồm table calculation/LOD nếu có) trước khi xác nhận dashboard khớp KPI chuẩn. Không để từng workbook sao chép rồi sửa công thức không lưu lịch sử.

### 7.3. Looker: mô hình được quản lý và measure phụ thuộc

Trong Looker, người triển khai có thể đặt định nghĩa `dimension`, `measure`, quan hệ JOIN và quyền trong một mô hình **LookML được quản lý bằng phiên bản**. Với bài toán một dòng/đơn, nên có measure doanh thu và số đơn hoàn tất, rồi một measure AOV tham chiếu **hai measure tổng**, thay vì tính bình quân của AOV các dòng.

Khi tạo metric:

- Xác định `primary_key` của view có **thật sự duy nhất**.
- Xác định đúng hạt và `relationship` giữa các view; nhiều–nhiều không được “giấu” bằng khai báo 1:N.
- Kiểm tra phép tính có được đẩy xuống SQL và xử lý fanout như đặc tả không.
- Dùng quy trình kiểm thử, review và version cho thay đổi LookML; những dashboard dùng chung Explore có thể chịu tác động.

Looker có cơ chế tính toán và xử lý aggregation riêng, nhưng **không làm thay** trách nhiệm định nghĩa đúng KPI, kiểm tra hạt và kiểm soát quyền. “Measure được viết trong LookML” chưa tự đồng nghĩa “được nghiệp vụ chứng nhận”.

### 7.4. Excel: tránh công thức chỉ tồn tại trong từng tệp

Một file Excel hoàn toàn có thể dùng KPI chuẩn nếu có **nguồn được quản trị**:

1. Kết nối Power Query/Data Model tới bảng hoặc dataset đã chứng nhận, có mã phiên bản hoặc mốc cập nhật.
2. Khi cần tính cục bộ, sử dụng một bảng quy tắc và các measure dùng chung trong Data Model/Power Pivot (nếu môi trường hỗ trợ), thay vì công thức rải rác ở các ô đã sao chép.
3. Đối chiếu tổng tiền, số đơn và AOV với bộ dữ liệu chuẩn khi làm mới.
4. Ghi rõ phiên bản nguồn, thời gian cập nhật, những bước chuyển đổi trong Power Query và quyền chia sẻ/xuất.

Với bản Excel **chỉ chứa kết quả xuất ra dạng giá trị**, người dùng có thể xem số chuẩn tại thời điểm xuất, nhưng đó là **snapshot**, không phải một semantic layer động. Nếu họ sửa số trong sheet, file ấy không còn tương đương với dataset được chứng nhận trừ khi có cơ chế quản lý điều chỉnh.

### 7.5. Khi phải hỗ trợ nhiều công cụ

Không nên hứa một DAX measure tự chạy trong Looker hoặc một workbook Tableau là semantic model cho mọi nền tảng. Có ba cách thường gặp:

| Chiến lược | Ưu điểm | Giới hạn cần quản trị |
|---|---|---|
| **Một semantic model làm điểm tiêu thụ chung** | Cùng logic KPI được thực thi một lần cho nhiều report hỗ trợ kết nối | Công cụ khác có thể không hỗ trợ kết nối trực tiếp; cần quyền, định dạng và hiệu năng phù hợp |
| **Lớp dữ liệu/metric được phục vụ qua SQL/API chung** | Nhiều công cụ cùng truy vấn theo ngữ nghĩa được cung cấp | Phải đảm bảo API/SQL bảo toàn bộ lọc, grain, quyền và version |
| **Các triển khai song song từ cùng hợp đồng KPI** | Linh hoạt theo tính năng từng nền tảng | Có nguy cơ lệch logic; bắt buộc có bộ test đối chiếu kết quả, version và chủ sở hữu chung |

Chọn cách triển khai theo thực tế kỹ thuật; nguyên tắc là **một định nghĩa nghiệp vụ được công nhận**, không nhất thiết chỉ một bản mã thực thi trong toàn tổ chức.

## 8. Đặt tên, danh mục và quy tắc sử dụng lại

Một **metric catalog** cần giúp người dùng *tìm đúng* KPI, *hiểu đúng* và *sử dụng đúng*. Mẫu tên nên có quy ước nhất quán:

| Trường | Ví dụ | Quy tắc |
|---|---|---|
| `metric_id` | `KPI-SALES-NET-01` | ID ổn định, không dùng nhãn giao diện làm khóa |
| `metric_key` | `net_revenue_vnd` | Tên kỹ thuật ngắn, mô tả nghĩa và đơn vị |
| `display_name_vi` | Doanh thu thuần | Dễ hiểu, đã được chủ KPI duyệt |
| `description` | Tổng tiền đơn hoàn tất trừ giảm giá và hoàn tiền | Ghi rõ phạm vi và ngày ghi nhận |
| `owner` | Bộ phận tài chính/kinh doanh | Người có quyền phê duyệt nghĩa KPI |
| `steward` | Nhóm dữ liệu/BI | Người xử lý chất lượng và thực thi |
| `definition_version` | `1.0.0` | Chỉ ra phiên bản công thức |
| `status` | `DRAFT`, `CERTIFIED`, `DEPRECATED` | Thể hiện độ tin cậy và khả năng dùng chính thức |
| `source_model` | `fact_order` tại snapshot chốt | Có nguồn và hạt rõ |
| `tests` | `TEST-NET-01`... | Có phép kiểm tra và kỳ vọng |

Có thể thêm **bí danh** để người tìm “doanh số” thấy gợi ý “doanh thu thuần”, nhưng không được tự mặc định chúng đồng nghĩa. Nếu hai thuật ngữ khác định nghĩa, cần tạo hai entry và giải thích cách liên hệ.

### 8.1. Định nghĩa trạng thái

Một quy trình tối thiểu có thể là:

~~~text
PROPOSED -> DRAFT -> REVIEWED -> CERTIFIED
                          |          |
                          v          v
                        REJECTED  DEPRECATED -> RETIRED
~~~

- **DRAFT:** công thức đang nghiên cứu, không đưa lên báo cáo quyết định chính thức.
- **REVIEWED:** đã được kiểm tra kỹ thuật/đối soát nhưng chưa chắc được phê duyệt nghiệp vụ.
- **CERTIFIED:** chủ KPI đã phê duyệt định nghĩa, nguồn, phạm vi và phép kiểm tra cần thiết.
- **DEPRECATED:** vẫn còn để tương thích có thời hạn, nhưng không khuyến khích dùng cho báo cáo mới.
- **RETIRED:** không còn là metric khả dụng; hồ sơ và phiên bản cũ được lưu theo chính sách.

Các tên trạng thái chỉ là **mẫu quy trình**. Tổ chức có thể đặt tên khác; điều quan trọng là các quyền và điều kiện chuyển trạng thái **được ghi rõ**.

### 8.2. Một metric không nên có nhiều “chủ” tự phát

Thống nhất vai trò:

| Vai trò | Trách nhiệm |
|---|---|
| **Business owner** | Duyệt ý nghĩa, công thức, ngoại lệ và tác động lên quyết định |
| **Data owner/steward** | Xác nhận nguồn, điều kiện chất lượng, quyền truy cập và vấn đề dữ liệu |
| **BI/semantic model owner** | Triển khai logic, quản lý quan hệ, version, test và cách tiêu thụ |
| **Report owner** | Thiết kế giao diện, bộ lọc và diễn giải; không tự thay KPI chuẩn |
| **Người phê duyệt phát hành** | Kiểm tra đối soát, phạm vi thay đổi, thời gian hiệu lực và kế hoạch chuyển đổi |

Một người có thể kiêm vai trò trong đội nhỏ. Nhưng cần tránh tình huống mọi chủ báo cáo đều có thể âm thầm đổi công thức chung rồi tự tuyên bố đó là chuẩn.

## 9. Các tình huống khó: cùng tên nhưng khác ngữ nghĩa

### 9.1. “Doanh thu” và “doanh thu ghi nhận kế toán”

Doanh thu đơn hoàn tất theo **ngày tạo đơn** là metric được chọn cho ví dụ, nhưng báo cáo kế toán có thể ghi nhận theo **ngày hoàn thành nghĩa vụ** hoặc chính sách đóng sổ. Hai con số khác nhau không nhất thiết là lỗi. Giải pháp là đặt **hai metric riêng**, mỗi metric có ID, owner, ngày ghi nhận và tình huống được sử dụng.

Không nên sửa bộ lọc ngày trong dashboard để “làm khớp” báo cáo kế toán nếu làm vậy thay đổi ý nghĩa của KPI tác nghiệp.

### 9.2. Tỷ lệ chuyển đổi và trung bình tỷ lệ nhóm

Giả sử hai kênh có dữ liệu không trùng nhau:

| Kênh | Phiên đủ điều kiện | Phiên chuyển đổi | Tỷ lệ |
|---|---:|---:|---:|
| Organic | 100 | 12 | 12% |
| Paid | 900 | 45 | 5% |
| **Tổng** | **1.000** | **57** | **5,7%** |

**Metric tỷ lệ chuyển đổi tổng** phải được định nghĩa từ hai base measure:

\[
\text{Conversion Rate}=
\frac{\text{Converted Sessions}}{\text{Eligible Sessions}}
=\frac{57}{1.000}=\boxed{5,7\%}
\]

Trung bình không trọng số \((12\%+5\%)/2=8,5\%\) chỉ trả lời câu hỏi **trung bình tỷ lệ của hai kênh với trọng số ngang nhau**. Không nên đặt tên cả hai là `conversion_rate` rồi dùng thay thế. Quy tắc cộng tử/mẫu chỉ áp dụng khi các tập phiên **không bị đếm chồng lấn**.

### 9.3. Distinct user không cộng được qua ngày

Nếu ngày 1 có 100 người dùng riêng, ngày 2 có 120 và có 60 người dùng xuất hiện cả hai ngày thì số người dùng duy nhất hai ngày bằng **160**, không phải 220. Vì vậy không thể xây metric `monthly_active_users` bằng `SUM(daily_active_users)` trừ khi các tập chắc chắn rời nhau. Lớp ngữ nghĩa phải chỉ ra loại phép tổng hợp **không hợp lệ**, hoặc bảo đảm dữ liệu đủ chi tiết để tính `DISTINCT` ở phạm vi đang xem.

### 9.4. Biên lợi nhuận không được lấy trung bình tùy tiện

\[
\text{Gross Margin}=\frac{\text{Gross Profit}}{\text{Net Revenue}}
\]

Ở cấp toàn bộ, phải lấy **tổng lợi nhuận / tổng doanh thu**, không dùng `AVG` cột biên lợi nhuận từng sản phẩm nếu cơ cấu doanh thu khác nhau. Nếu dữ liệu có doanh thu bằng 0 hoặc âm, cần quy tắc diễn giải riêng; không tự coi phần trăm là 0.

### 9.5. Fanout và quan hệ nhiều–nhiều

Một `fact_order` có một dòng/đơn nhưng `order_items` có nhiều dòng/đơn. Nếu measure `SUM(order.net_revenue)` được tính **sau JOIN ở hạt dòng sản phẩm**, tiền đơn có thể bị cộng lặp. Lớp ngữ nghĩa cần xác định quan hệ, tính duy nhất của khóa, hướng lọc và grain; một tên measure chuẩn **không tự chữa** lỗi mô hình.

Với đơn liên quan nhiều chiến dịch, cần tách **doanh thu có liên quan** (đơn được tính trọn trong từng nhóm) và **doanh thu phân bổ** (nhân trọng số). Hai metric có thể cùng xuất hiện nhưng phải khác tên, khác hợp đồng; không tự cộng doanh thu có liên quan của các chiến dịch để gọi là doanh thu toàn bộ.

## 10. Quản lý bộ lọc, ngữ cảnh và quyền truy cập

Một metric không chỉ có công thức. Nó còn có **ngữ cảnh tính toán**, gồm:

1. **Bộ lọc bắt buộc:** ví dụ đơn `COMPLETED`, loại giao dịch thử nghiệm.
2. **Bộ lọc của người dùng:** thời gian, vùng, cửa hàng, kênh, loại khách.
3. **Bộ lọc tham chiếu:** tỷ trọng so với toàn doanh nghiệp hay so với tập cửa hàng đang chọn?
4. **Quyền dữ liệu:** người dùng được phép đọc những cửa hàng/khách hàng nào.
5. **Snapshot/cutoff:** dữ liệu đã làm mới hoặc đóng sổ đến thời điểm nào.

Ví dụ khi người dùng CH-BAC chỉ có quyền xem CH-BAC:

- `net_revenue_vnd` của họ trong bộ mẫu là **1.550.000 VND**.
- Nếu tính tỷ trọng **trong toàn bộ dữ liệu họ được quyền xem**, CH-BAC có thể chiếm **100%**, không có nghĩa chiếm 100% doanh thu doanh nghiệp.
- Không được vô tình đưa **3.050.000 VND** (cả CH-NAM) vào mẫu số nếu chính sách quyền không cho người ấy biết doanh thu CH-NAM. Dù không hiển thị giá trị tuyệt đối, tỷ lệ có thể làm lộ thông tin ngoài phạm vi quyền.

Để tránh mơ hồ, metric catalog nên đặt tên phân biệt:

| Metric | Mẫu số/phạm vi | Gợi ý sử dụng |
|---|---|---|
| `store_share_of_authorized_scope` | Tổng doanh thu trong phạm vi quyền hiện có | Dashboard cá nhân hóa theo vai trò |
| `store_share_of_selected_stores` | Tổng doanh thu của các cửa hàng đang được chọn và được phép xem | Báo cáo so sánh nhóm cửa hàng |
| `store_share_of_company` | Tổng doanh thu toàn công ty | Chỉ cung cấp khi quyền và chính sách cho phép |

Không cấu hình metric toàn công ty chỉ bằng cách **xóa bộ lọc trên giao diện**. Kiểm soát quyền phải nằm ở tầng truy vấn/dữ liệu; cần kiểm tra cả drill-through, truy vấn trực tiếp và xuất file.

## 11. Đổi định nghĩa KPI mà không làm vỡ các báo cáo

Định nghĩa chỉ số có thể phải thay do quy định nghiệp vụ, nguồn dữ liệu hoặc chính sách hoàn tiền. Nhưng thay một metric dùng lại có thể ảnh hưởng hàng chục báo cáo.

### 11.1. Quy trình thay đổi tối thiểu

1. **Ghi yêu cầu thay đổi:** KPI nào, lý do, ai yêu cầu, hiệu lực từ khi nào; phân biệt sửa lỗi và thay ngữ nghĩa.
2. **Tìm phụ thuộc:** báo cáo, measure dẫn xuất, cảnh báo, tệp xuất, API và người dùng nào đang dùng metric.
3. **Tạo bản định nghĩa mới:** ghi công thức trước/sau, thay đổi nguồn, grain, kỳ, bộ lọc và version.
4. **Chạy song song trên snapshot tương đương:** so từng KPI theo ngày, cửa hàng, vùng, trạng thái; lập bảng sai khác có nguyên nhân.
5. **Kiểm thử dữ liệu và quyền:** KPI gốc/derived, tổng phụ, grand total, mẫu số 0, dữ liệu đến muộn, RLS và xuất.
6. **Xin phê duyệt nghiệp vụ:** người có thẩm quyền chấp thuận tác động và thời điểm hiệu lực.
7. **Phát hành có kiểm soát:** thông báo thay đổi, chuyển báo cáo sang metric mới, đánh dấu metric cũ `DEPRECATED` khi cần.
8. **Giữ khả năng tái lập:** các báo cáo đã chốt phải xác định được version KPI và snapshot dùng vào thời điểm đó.

### 11.2. Phân biệt thay đổi tương thích và phá vỡ ngữ nghĩa

| Thay đổi | Tác động thường gặp | Cách xử lý |
|---|---|---|
| Sửa mô tả để dễ hiểu, công thức giữ nguyên | Không đổi số | Cập nhật tài liệu, kiểm thử tối thiểu |
| Đổi cách truy vấn nhưng ra kết quả tương đương | Không đổi ngữ nghĩa, có rủi ro hiệu năng | So kết quả và quyền trước/sau; review kỹ thuật |
| Đổi ngày tạo đơn sang ngày hoàn tất | Thay kết quả theo tháng | **Metric mới hoặc version phá vỡ tương thích**, phê duyệt và migration |
| Bổ sung loại hoàn tiền trước đây chưa tính | Có thể đổi doanh thu lịch sử | Đối soát chênh lệch, chốt phạm vi backfill và version có hiệu lực |
| Thay nguồn đã chứng nhận | Có thể đổi khóa, thời gian và độ đầy đủ | Chạy song song, kiểm tra lineage và các báo cáo phụ thuộc |
| Đổi tên hiển thị nhưng giữ ID | Có thể ảnh hưởng tìm kiếm/đào tạo | Thông báo alias, không làm sai ý nghĩa lịch sử |

Nếu sử dụng phiên bản kiểu `MAJOR.MINOR.PATCH`, có thể quy ước tăng MAJOR khi thay ngữ nghĩa hoặc làm vỡ hợp đồng, MINOR khi bổ sung khả năng tương thích, PATCH khi sửa tài liệu hoặc triển khai không đổi kết quả. Đây là **quy tắc quản trị tùy tổ chức**, không phải một tiêu chuẩn bắt buộc cho mọi metric.

### 11.3. Không sửa âm thầm số liệu lịch sử

Giả sử tháng 11 đã chốt theo `net_revenue_vnd v1`, sau đó quy tắc hoàn tiền được sửa trong `v2`. Một dashboard lịch sử cần nêu rõ **đang hiển thị số đã công bố theo v1** hay **số đã tái tính theo v2**. Nếu tạo lại báo cáo đã chốt theo v2, cần quy trình tái phát hành, giải thích chênh lệch và phê duyệt tương ứng.

## 12. Phát hành metric catalog và phát hiện logic bị sao chép

Quản lý dùng lại là một **quy trình liên tục**, không chỉ tạo một thư mục chứa công thức.

### 12.1. Luồng tạo KPI mới

~~~text
Đề xuất chỉ số
       |
Tìm trong catalog xem đã có metric tương đương?
       |
       +-- Có --> Dùng lại hoặc đề nghị mở rộng phạm vi được duyệt
       |
       +-- Chưa --> Viết metric contract + chọn owner
                         |
                   Triển khai/đối soát
                         |
                   Review nghiệp vụ và kỹ thuật
                         |
                    CERTIFIED + xuất bản
                         |
                  Giám sát sử dụng và thay đổi
~~~

Trước khi tạo một metric `Total Net Sales` mới, nên tìm `Net Revenue`, các bí danh, tài liệu và tập báo cáo phụ thuộc. Nếu đã có KPI tương đương, ưu tiên tái sử dụng. Nếu khác phạm vi (ví dụ **doanh thu tài chính đã khóa** so với **doanh thu tác nghiệp gần thời gian thực**), tách metric có tên khác và giải thích khác biệt.

### 12.2. Kiểm tra “logic trôi dạt” giữa các báo cáo

Một bộ kiểm tra có thể thực hiện định kỳ:

- Lập danh sách **công thức SQL/DAX/LOD/calculated field** hiện đang dùng trong các báo cáo trọng yếu.
- Đối chiếu tên, ID metric và **dấu vết phụ thuộc** tới semantic model hoặc nguồn được chứng nhận.
- Phát hiện **measure cùng tên khác công thức**, hoặc công thức gần giống nhưng khác điều kiện `status`, ngày ghi nhận hay `NULL`.
- Chạy bộ **golden dataset**: cùng KPI, kỳ, quyền và bộ lọc phải cho cùng kết quả trong các nền tảng khác nhau.
- Đánh dấu bản sao chưa chuẩn, thông báo chủ báo cáo và đề xuất **chuyển đổi có kiểm thử**, không âm thầm ghi đè.
- Theo dõi số lượng báo cáo dùng metric chuẩn, số KPI trùng nghĩa chưa xử lý, tỷ lệ đối soát đạt và thời gian xử lý thay đổi.

Đo cả **mức độ sử dụng** và **chất lượng**. Việc giảm từ 20 công thức xuống 1 công thức không có giá trị nếu công thức duy nhất ấy sai hoặc người dùng không thể tiếp cận số liệu theo quyền.

## 13. Bộ kiểm thử tiêu chí chấp nhận

Với dữ liệu mẫu mục 5, quy tắc KPI phải được triển khai và dùng lại theo đúng một hợp đồng. Các tiêu chí nghiệm thu sau có thể dùng trong pipeline và báo cáo:

| Mã | Điều kiện kiểm thử | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Lọc tháng 11/2026, chỉ đơn hoàn tất | Đúng **6** mã đơn; O-04 và O-05 không tham gia KPI chuẩn |
| **AC-02** | Đối soát các base measure toàn kỳ | Gross **3.400.000**, discount **230.000**, refund **120.000 VND** |
| **AC-03** | Tính `net_revenue_vnd` từ các base measure | **3.050.000 VND**; bằng tổng tiền theo đơn và theo cửa hàng |
| **AC-04** | Phân nhóm theo CH-BAC và CH-NAM | Net lần lượt **1.550.000** và **1.500.000 VND**; mỗi cửa hàng **3 đơn** |
| **AC-05** | Tính AOV ở cửa hàng và dòng tổng | CH-BAC **516.666,67**, CH-NAM **500.000**, tổng **508.333,33 VND/đơn** sau làm tròn |
| **AC-06** | Tính tỷ trọng khi người dùng có quyền cả hai cửa hàng | CH-BAC khoảng **50,82%**, CH-NAM khoảng **49,18%**; tổng **100%** trước làm tròn |
| **AC-07** | So thẻ KPI và bảng theo cửa hàng trên hai report dùng metric chuẩn | Cùng thời gian, snapshot, quyền và bộ lọc trả **cùng số** |
| **AC-08** | Thêm một đơn CANCELLED rồi làm mới | `net_revenue_vnd` và `completed_order_count` không thay đổi nếu kỳ/nguồn khác giữ nguyên |
| **AC-09** | Nhân bản một dòng đơn do JOIN với nhiều dòng sản phẩm | Kiểm thử grain/fanout **phát hiện sai**; metric chính thức không tăng tổng doanh thu |
| **AC-10** | Cho một thành phần tiền bắt buộc thành `NULL`, hoặc lọc phạm vi không có đơn | Dữ liệu thiếu được báo lỗi theo quy tắc; AOV khi 0 đơn hiển thị **NULL/N/A**, không ép thành 0 |
| **AC-11** | Tài khoản chỉ có quyền CH-BAC xem thẻ, bảng, drill-through và xuất file | Chỉ thấy số của CH-BAC; không suy ra số CH-NAM từ mẫu số không được phép |
| **AC-12** | Đổi phiên bản công thức đã phê duyệt | Có danh sách báo cáo phụ thuộc, số trước/sau, version hiệu lực và bằng chứng phê duyệt; không sửa âm thầm số chốt |
| **AC-13** | Làm mới cùng dữ liệu, cùng phiên bản KPI, cùng quyền và bộ lọc | Kết quả nhất quán; truy vết được `metric_id`, `definition_version`, `snapshot_id` |

Đối với mỗi AC nên lưu **tập dữ liệu thử, kỳ, bộ lọc, quyền, SQL/measure version, đáp án độc lập, kết quả thực tế, PASS/FAIL và bằng chứng**. Một metric chỉ nên chuyển sang trạng thái được chứng nhận khi các điều kiện bắt buộc đã đạt, đặc biệt là quyền dữ liệu và khả năng đối soát.

## 14. Bài tập vận dụng: hợp nhất ba công thức AOV

**Bộ dữ liệu thực hành độc lập**, không cộng với ví dụ mục 5. Bảng `practice_orders` có một dòng/đơn và các cột `order_id`, `store_id`, `status`, `gross_vnd`, `discount_vnd`, `refund_vnd`. Tất cả dòng ở tháng 11/2026 theo giờ Việt Nam.

| order_id | store_id | status | gross_vnd | discount_vnd | refund_vnd |
|---|---|---|---:|---:|---:|
| P-01 | CH-DONG | COMPLETED | 400.000 | 40.000 | 0 |
| P-02 | CH-DONG | COMPLETED | 600.000 | 0 | 100.000 |
| P-03 | CH-TAY | COMPLETED | 500.000 | 50.000 | 0 |
| P-04 | CH-TAY | CANCELLED | 800.000 | 0 | 0 |
| P-05 | CH-DONG | COMPLETED | 200.000 | 0 | 0 |
| P-06 | CH-DONG | PENDING | 300.000 | 0 | 0 |

Ba báo cáo đang có ba công thức mang tên “AOV”:

| Báo cáo | Logic hiện tại |
|---|---|
| **A** | `SUM(gross_vnd - discount_vnd - refund_vnd)` trên đơn `COMPLETED`, chia số đơn `COMPLETED` |
| **B** | `SUM(gross_vnd)` trên **mọi trạng thái**, chia `COUNT(DISTINCT order_id)` trên mọi trạng thái |
| **C** | Tính AOV từng cửa hàng theo đơn `COMPLETED`, sau đó lấy `AVG` của hai AOV cửa hàng |

**Yêu cầu:**

1. Tính `gross_revenue_vnd`, `discount_vnd`, `refund_vnd`, `net_revenue_vnd`, `completed_order_count` trên toàn bộ tập đơn hợp lệ.
2. Tính doanh thu, số đơn, AOV của CH-DONG và CH-TAY; tính AOV toàn bộ từ hai base measure.
3. Tính kết quả ba báo cáo A, B, C và giải thích **vì sao B, C không thay thế được định nghĩa chuẩn**.
4. Viết metric contract tối thiểu cho `aov_vnd`: ID, công thức, hạt, nguồn, tập đơn hợp lệ, đơn vị, xử lý mẫu số 0, owner, phụ thuộc và trạng thái.
5. Đề xuất hai AC: một AC kiểm tra **AOV dòng tổng** khi số đơn giữa các cửa hàng khác nhau, một AC kiểm tra **báo cáo Excel và Power BI cùng phiên bản KPI** trả kết quả giống nhau.
6. Nếu chủ KPI quyết định chuyển kỳ từ **ngày tạo đơn** sang **ngày thanh toán**, bạn sẽ sửa trực tiếp cùng metric hay tạo version/metric mới? Giải thích tác động tới số lịch sử và phê duyệt.

### Gợi ý tự đối chiếu

- Tập hợp lệ gồm **P-01, P-02, P-03, P-05**: **4 đơn**. Gross = **1.700.000**, discount = **90.000**, refund = **100.000**, net = **1.510.000 VND**.
- CH-DONG: net \(360.000+500.000+200.000=\boxed{1.060.000}\) VND, **3 đơn**, AOV ≈ **353.333,33 VND/đơn**.
- CH-TAY: net **450.000 VND**, **1 đơn**, AOV **450.000 VND/đơn**.
- **AOV chuẩn toàn bộ (báo cáo A):** \(1.510.000/4=\boxed{377.500\ \text{VND/đơn}}\).
- **Báo cáo B:** tổng gross tất cả trạng thái = \(1.700.000+800.000+300.000=2.800.000\) VND; **6 đơn**; AOV theo logic B ≈ **466.666,67 VND/đơn**. Đây là “gross trên mọi đơn”, không phải AOV của đơn hoàn tất.
- **Báo cáo C:** trung bình hai AOV cửa hàng \((353.333,33+450.000)/2\approx401.666,67\) VND/đơn, **khác 377.500** do CH-DONG có 3 đơn còn CH-TAY có 1 đơn.
- Chuyển sang ngày thanh toán là **thay đổi ngữ nghĩa của kỳ**: cần quản lý version/metric riêng, đánh giá tác động lịch sử, đối soát và phê duyệt thay vì âm thầm sửa mọi báo cáo.

## 15. Checklist để một KPI thật sự được dùng lại

- [ ] Metric có **ID, tên, mô tả và câu hỏi kinh doanh** rõ ràng?
- [ ] Có chỉ ra **nguồn, grain, khóa, quan hệ, thời gian, đơn vị** và tập bản ghi hợp lệ?
- [ ] Có base measure dùng chung để dẫn xuất AOV, tỷ lệ, biên lợi nhuận thay vì tính lại độc lập trong từng báo cáo?
- [ ] Tổng phụ, grand total và trường hợp mẫu số 0 có quy tắc được kiểm tra?
- [ ] Tên trùng nghĩa/khác nghĩa đã được phân loại, không vô tình gộp hai KPI khác nhau?
- [ ] Người sở hữu KPI, người quản trị triển khai và người phê duyệt đã được xác định?
- [ ] Nơi triển khai chuẩn cho Excel, Power BI, Tableau, Looker đã được quyết định phù hợp với khả năng kết nối thật?
- [ ] Các báo cáo dùng chung cùng metric ID/version, snapshot, quyền và bộ lọc cho kết quả nhất quán?
- [ ] Đã kiểm tra fanout, DISTINCT, biến động cơ cấu nhóm và tổng hợp tỷ lệ đúng hạt?
- [ ] Có kiểm soát quyền tại lớp dữ liệu/truy vấn, kể cả tính tỷ trọng và xuất dữ liệu?
- [ ] Có bộ dữ liệu vàng, đáp án độc lập, kiểm thử hồi quy và dấu vết các lần phát hành?
- [ ] Có quy trình tìm phụ thuộc, thông báo, phê duyệt và deprecate metric cũ khi định nghĩa thay đổi?

**Nguyên tắc cốt lõi:** Không phải “mọi báo cáo đều phải gọi cùng một hàm”, mà là **mỗi câu hỏi kinh doanh phải có định nghĩa được công nhận, có người chịu trách nhiệm, có phạm vi rõ và có thể kiểm tra kết quả**. Lớp ngữ nghĩa giúp các công cụ BI nói cùng một ngôn ngữ; quản trị chỉ số dùng lại giúp ngăn việc sao chép công thức biến thành nhiều “sự thật” mâu thuẫn.
