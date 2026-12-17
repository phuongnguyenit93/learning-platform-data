# Các thành phần và luồng dữ liệu của một hệ thống BI

## 1. Vì sao cần hiểu kiến trúc BI?

Business Intelligence (BI) là quá trình biến dữ liệu từ hoạt động kinh doanh thành thông tin nhất quán để người quản lý theo dõi tình hình và ra quyết định. Một biểu đồ đẹp chưa đủ để tạo thành hệ thống BI: số liệu trên biểu đồ phải có nguồn gốc, quy tắc tính, thời điểm cập nhật và người chịu trách nhiệm rõ ràng.

Ví dụ, giám đốc bán hàng muốn biết: **“Doanh thu thuần theo cửa hàng hôm qua là bao nhiêu, và cửa hàng nào giảm so với tuần trước?”** Đơn hàng nằm trong hệ thống bán hàng, thông tin cửa hàng nằm trong phần mềm quản lý, khoản hoàn tiền có thể đến từ hệ thống thanh toán. Hệ thống BI phải kết nối các nguồn này, xử lý đúng nghiệp vụ và cung cấp cùng một kết quả cho những người cùng xem chỉ số.

Sau bài này, người học có thể:

- Nhận diện các thành phần chính của hệ thống BI và trách nhiệm của từng thành phần.
- Mô tả đường đi của dữ liệu từ hệ thống nghiệp vụ đến bảng điều khiển (dashboard).
- Phân biệt nơi lưu dữ liệu, nơi biến đổi dữ liệu, nơi chuẩn hóa chỉ số và nơi hiển thị báo cáo.
- Chỉ ra các điểm cần kiểm tra chất lượng, bảo mật và lịch cập nhật để báo cáo đáng tin cậy.
- Phác thảo luồng dữ liệu phù hợp cho một yêu cầu báo cáo kinh doanh cụ thể.

## 2. Các thành phần chính

Một hệ thống BI điển hình gồm các lớp chức năng sau. Đây là **các vai trò trong kiến trúc**, không nhất thiết là bảy phần mềm khác nhau: một sản phẩm có thể đảm nhiệm nhiều vai trò, và hệ thống nhỏ có thể gộp một số lớp.

| Thành phần | Trách nhiệm | Ví dụ đầu vào hoặc đầu ra |
| --- | --- | --- |
| **Nguồn dữ liệu (data sources)** | Ghi nhận giao dịch, đối tượng và sự kiện kinh doanh | Đơn hàng từ POS, khách hàng từ CRM, tồn kho từ ERP, tệp Excel, API |
| **Thu thập và tích hợp (ingestion/integration)** | Đưa dữ liệu từ các nguồn về nơi xử lý theo lịch hoặc gần thời gian thực | Đồng bộ bảng đơn hàng hằng ngày, nhận sự kiện hoàn tiền |
| **Lưu trữ và tổ chức dữ liệu** | Giữ dữ liệu gốc, dữ liệu đã làm sạch và dữ liệu phục vụ phân tích | Vùng raw, staging, data warehouse, data mart hoặc lakehouse |
| **Biến đổi và mô hình hóa (transformation/modeling)** | Chuẩn hóa kiểu dữ liệu, ghép khóa, áp quy tắc nghiệp vụ và xác định mức chi tiết | Bảng sự kiện bán hàng, bảng chiều cửa hàng, bảng tổng hợp theo ngày |
| **Lớp ngữ nghĩa và chỉ số (semantic/metrics layer)** | Cung cấp định nghĩa chung về doanh thu, số đơn, tỷ lệ chuyển đổi và cách lọc | Chỉ số “doanh thu thuần”, quan hệ bảng, quyền xem theo khu vực |
| **Phân tích và trình bày (consumption)** | Cho phép người dùng khám phá, lọc, so sánh và chia sẻ kết quả | Báo cáo Excel, dashboard Power BI, Tableau hoặc Looker |
| **Điều phối, quản trị và giám sát** | Quản lý lịch chạy, chất lượng, bảo mật, nguồn gốc và cảnh báo | Lịch tải dữ liệu, log lỗi, kiểm tra độ mới, phân quyền, data lineage |

### 2.1. Nguồn dữ liệu: nơi phát sinh sự thật nghiệp vụ

Nguồn dữ liệu có thể là cơ sở dữ liệu giao dịch, tệp do nhân viên nhập, dịch vụ bên thứ ba hay luồng sự kiện. Mỗi nguồn có mục đích vận hành riêng: POS tối ưu ghi nhận thanh toán; CRM quản lý quan hệ khách hàng; ERP phục vụ mua hàng, kho và kế toán. Những hệ thống này thường dùng tên cột, mã định danh, múi giờ và quy tắc trạng thái khác nhau.

Khi khảo sát nguồn, cần xác định **chủ sở hữu**, khóa định danh, ý nghĩa trường dữ liệu, tần suất thay đổi và độ tin cậy. Chẳng hạn, một đơn hàng có thể có `created_at`, `paid_at`, `cancelled_at`; chọn nhầm trường thời gian sẽ làm doanh thu theo ngày lệch đi dù phép cộng đúng.

### 2.2. Thu thập dữ liệu: đưa đúng dữ liệu về đúng lúc

Ba cách phổ biến:

| Cách thu thập | Đặc điểm | Trường hợp phù hợp |
| --- | --- | --- |
| **Batch** | Đồng bộ theo đợt: hằng giờ, hằng ngày hoặc theo lịch | Báo cáo doanh thu được chốt vào buổi sáng |
| **CDC (Change Data Capture)** | Đọc những thay đổi đã ghi nhận ở nguồn như thêm/sửa/xóa | Cập nhật kho dữ liệu liên tục mà không đọc lại mọi dòng |
| **API, webhook hoặc streaming** | Nhận dữ liệu qua giao diện dịch vụ hoặc sự kiện | Theo dõi giao dịch, sự kiện phát sinh với độ trễ thấp |

Tần suất đồng bộ phải xuất phát từ nhu cầu sử dụng. Dashboard phục vụ họp lúc 8:00 có thể chỉ cần hoàn tất tải và kiểm tra dữ liệu lúc 7:30. Một màn hình theo dõi gian lận có thể cần độ trễ vài giây. Cập nhật càng thường xuyên thường càng tăng yêu cầu về hạ tầng, xử lý lỗi và chi phí vận hành.

Trong quá trình thu thập, cần tính đến dữ liệu đến muộn, chạy lại không tạo bản ghi trùng (*idempotency*), và thao tác cập nhật/xóa sau khi đơn đã được ghi nhận.

### 2.3. Lưu trữ và biến đổi: từ dữ liệu gốc thành dữ liệu phân tích

- **Raw/landing** giữ dữ liệu nhận được từ nguồn, kèm thông tin thời điểm nạp và nguồn gửi. Đây là cơ sở đối chiếu và xử lý lại khi quy tắc thay đổi.
- **Staging** chuẩn hóa tên trường, kiểu dữ liệu, khóa và giá trị bất thường; ví dụ chuyển cùng một trạng thái `paid`, `PAID`, `Đã thanh toán` thành một mã thống nhất.
- **Data warehouse** tổ chức dữ liệu đã tích hợp để truy vấn phân tích ổn định. **Data mart** là phần dữ liệu được thiết kế cho một chủ đề hay phòng ban, chẳng hạn doanh thu hoặc vận hành kho. **Lakehouse** là một cách tổ chức có thể kết hợp lưu trữ dữ liệu linh hoạt với các khả năng quản lý và truy vấn phục vụ phân tích.

Hai trình tự xử lý thường gặp là **ETL (Extract → Transform → Load)**, biến đổi trước khi tải vào kho đích, và **ELT (Extract → Load → Transform)**, tải dữ liệu vào nền tảng rồi biến đổi tại đó. Chọn cách nào phụ thuộc vào nền tảng, khối lượng, yêu cầu bảo mật và nhu cầu tái sử dụng dữ liệu; cả hai đều hướng đến dữ liệu có cấu trúc, kiểm soát được.

Khi thiết kế mô hình phân tích, cần xác định **grain (mức chi tiết) của mỗi bảng** trước khi tính chỉ số. Ví dụ:

- `fact_orders`: một dòng cho **một đơn hàng**; có `order_id`, khóa cửa hàng, ngày đơn, tổng tiền, hoàn tiền, trạng thái.
- `dim_store`: một dòng cho **một cửa hàng** theo thiết kế hiện hành; có mã cửa hàng, tên, khu vực.
- `dim_date`: thông tin ngày, tuần, tháng, quý dùng chung khi phân tích theo thời gian.

Đó là một **mô hình sao (star schema)** đơn giản: bảng sự kiện lưu phép đo và khóa, các bảng chiều cung cấp ngữ cảnh để lọc và nhóm. Nếu ghép `fact_orders` với bảng nhiều dòng hàng hóa của mỗi đơn mà không xử lý grain, tổng tiền đơn có thể bị cộng lặp. Khi một thuộc tính như khu vực cửa hàng thay đổi, cũng cần quyết định báo cáo lịch sử theo khu vực **tại thời điểm bán** hay **hiện tại**.

### 2.4. Lớp ngữ nghĩa: cùng một chỉ số, cùng một ý nghĩa

Một bảng tổng hợp chưa trả lời hết các câu hỏi: “Doanh thu” có bao gồm VAT không? Đơn bị hủy có tính không? Hoàn tiền ghi nhận theo ngày bán hay ngày hoàn? Khi hai phòng ban dùng quy tắc khác nhau, họ có thể đưa ra những con số đều tính đúng theo công thức riêng nhưng không thể đối chiếu.

Lớp ngữ nghĩa hoặc danh mục chỉ số cần làm rõ ít nhất:

| Thuộc tính chỉ số | Ví dụ minh họa |
| --- | --- |
| Tên và mục đích | Doanh thu thuần theo ngày đặt đơn, phục vụ quản trị bán hàng |
| Công thức | Tổng `gross_amount - refund_amount` của các đơn có trạng thái `PAID` |
| Điều kiện loại trừ | Không tính đơn `CANCELLED` |
| Trục thời gian | Ngày đặt đơn theo múi giờ `Asia/Ho_Chi_Minh`; hoàn tiền được quy về ngày của đơn gốc |
| Mức chi tiết | Theo ngày, cửa hàng; cộng được lên toàn hệ thống |
| Đơn vị và tần suất | VND; làm mới hằng ngày trước 8:00 |
| Chủ sở hữu | Bộ phận kinh doanh xác nhận định nghĩa; nhóm dữ liệu triển khai và kiểm thử |

Định nghĩa này là **ví dụ về KPI quản trị**, không mặc nhiên đồng nhất với doanh thu kế toán được ghi nhận theo chuẩn mực tài chính. Nếu báo cáo tài chính dùng quy tắc khác, phải tách tên và định nghĩa chỉ số.

Lớp ngữ nghĩa cũng có thể giữ quan hệ giữa các bảng, định dạng đơn vị, các phép đo dùng chung và quy tắc phân quyền. Người xem có thể dùng nhiều công cụ nhưng vẫn dựa trên một logic KPI đã được thống nhất.

### 2.5. Lớp trình bày: biến kết quả thành hành động

**Báo cáo** phù hợp với số liệu chi tiết, bảng và đối chiếu theo kỳ; **dashboard** tập trung vào ít chỉ số và biến động quan trọng để theo dõi nhanh; **phân tích tự phục vụ** cho phép người dùng đủ quyền tự lọc, phân nhóm và đi sâu vào dữ liệu.

Excel có thể kết hợp Power Query, PivotTable và mô hình dữ liệu để phân tích; Power BI hỗ trợ mô hình ngữ nghĩa và dashboard/báo cáo; Tableau tập trung vào phân tích trực quan; Looker hỗ trợ mô hình chỉ số có quản trị và khám phá dữ liệu. Công cụ hiển thị **không tự bảo đảm độ đúng của số liệu**: nguồn, grain, phép tính, quyền truy cập và lịch cập nhật vẫn phải được kiểm soát.

Một dashboard tốt nên ghi rõ kỳ dữ liệu, thời điểm cập nhật gần nhất, đơn vị, điều kiện lọc và nơi tra cứu định nghĩa KPI. Người dùng phải phân biệt được “doanh thu giảm” với “dữ liệu hôm nay chưa tải xong”.

## 3. Luồng dữ liệu BI từ đầu đến cuối

Sơ đồ dưới đây biểu diễn một kiến trúc tham chiếu. Trong hệ thống nhỏ, một số hộp có thể cùng nằm trong một công cụ; thứ tự về mặt trách nhiệm vẫn cần được làm rõ.

```mermaid
flowchart TD
    A["Câu hỏi kinh doanh và định nghĩa KPI"] --> B["Nguồn: POS, CRM, ERP, Excel, API"]
    B --> C["Thu thập: batch, CDC, API, sự kiện"]
    C --> D["Lưu dữ liệu gốc (raw)"]
    D --> E{"Kiểm tra dữ liệu"}
    E -->|Không đạt| X["Cách ly lỗi, thông báo người phụ trách"]
    E -->|Đạt| F["Chuẩn hóa, ghép dữ liệu, kiểm tra quy tắc"]
    F --> G["Kho dữ liệu / data mart / mô hình sao"]
    G --> H["Lớp ngữ nghĩa và KPI thống nhất"]
    H --> I["Báo cáo, dashboard, phân tích"]
    I --> J["Ra quyết định và phản hồi nghiệp vụ"]
    J -.-> A
```

Diễn giải theo trình tự:

1. **Đặt câu hỏi và chốt định nghĩa.** Xác định người dùng, quyết định cần hỗ trợ, KPI, lát cắt phân tích và mức độ mới của dữ liệu. Đây là điểm xuất phát của BI, dù mũi tên đầu tiên trên sơ đồ dẫn đến nguồn dữ liệu.
2. **Khảo sát và trích xuất nguồn.** Kiểm tra cột cần lấy, khóa nối, quyền truy cập, thay đổi dữ liệu và giới hạn của hệ thống nghiệp vụ.
3. **Nạp dữ liệu có thể theo dõi.** Ghi nhận lần đồng bộ, số bản ghi, thời điểm chốt nguồn và lỗi. Giữ dữ liệu đủ để có thể kiểm tra, đối chiếu hoặc chạy lại.
4. **Làm sạch, tích hợp và kiểm thử.** Chuẩn hóa trạng thái, tiền tệ, múi giờ; xử lý trùng, null, dữ liệu đến muộn; đối soát với nguồn theo quy tắc đã công bố.
5. **Tạo mô hình phục vụ truy vấn.** Sắp xếp fact, dimension, data mart hoặc bảng tổng hợp theo grain cần phân tích.
6. **Định nghĩa phép đo dùng chung.** Áp quy tắc KPI, bộ lọc và quyền truy cập ở tầng có thể tái sử dụng.
7. **Xuất bản, giám sát và cải tiến.** Phân phối dashboard theo vai trò, kiểm soát độ mới, nhận phản hồi để sửa định nghĩa hoặc bổ sung dữ liệu khi nhu cầu kinh doanh thay đổi.

**Điểm cần phân biệt:** *luồng dữ liệu* mô tả dữ liệu di chuyển và được biến đổi qua các lớp; *luồng quyết định* bắt đầu bằng câu hỏi kinh doanh và kết thúc ở hành động của người dùng. BI chỉ có giá trị khi hai luồng nối với nhau.

## 4. Ví dụ xuyên suốt: báo cáo doanh thu thuần theo cửa hàng

Một chuỗi bán lẻ có bảng đơn hàng từ POS và danh sách cửa hàng từ hệ thống quản lý. Người quản lý cần xem doanh thu thuần của ngày 01–02/12/2026 theo cửa hàng trong buổi họp sáng hôm sau.

Giả sử đã thống nhất: số tiền tính bằng **VND**, mỗi dòng là **một đơn hàng**, ngày trên bảng là ngày đặt đơn theo múi giờ Việt Nam; đơn `CANCELLED` không tạo doanh thu; với đơn `PAID`, khoản hoàn được trừ vào ngày của đơn gốc.

| `order_id` | `order_date` | `store_id` | `gross_amount` | `refund_amount` | `status` |
| --- | --- | --- | ---: | ---: | --- |
| O101 | 2026-12-01 | A | 1.200.000 | 200.000 | PAID |
| O102 | 2026-12-01 | B | 800.000 | 0 | CANCELLED |
| O103 | 2026-12-02 | A | 600.000 | 0 | PAID |
| O104 | 2026-12-02 | B | 400.000 | 0 | PAID |

**Bước 1 — Nạp nguồn.** Đồng bộ bốn đơn hàng từ POS, đồng bộ tên/khu vực của cửa hàng A và B, lưu dấu thời điểm nhận dữ liệu. Nếu POS điều chỉnh khoản hoàn của O101 sau lần tải đầu, lần đồng bộ tiếp theo phải cập nhật cùng `order_id` thay vì tạo đơn mới.

**Bước 2 — Chuẩn hóa và kiểm tra.** Xác nhận `order_id` duy nhất; `store_id` có trong danh mục cửa hàng; tiền không âm; `refund_amount` không vượt `gross_amount` theo chính sách ví dụ; `status` thuộc danh sách cho phép. Các bản ghi lỗi được giữ để xử lý, không tự âm thầm biến thành số 0.

**Bước 3 — Tính chỉ số.** Một truy vấn SQL minh họa trên bảng đã làm sạch `stg_orders` có thể là:

```sql
SELECT
    order_date,
    store_id,
    SUM(
        CASE
            WHEN status = 'PAID'
                THEN gross_amount - COALESCE(refund_amount, 0)
            ELSE 0
        END
    ) AS net_revenue_vnd
FROM stg_orders
GROUP BY order_date, store_id
ORDER BY order_date, store_id;
```

Truy vấn giả định `order_date` đã được chuyển đúng sang ngày địa phương, một `order_id` chỉ xuất hiện một lần, và nghiệp vụ chấp nhận quy tắc ngày hoàn đã nêu. Với dữ liệu khác, cần điều chỉnh mô hình và công thức trước khi tái sử dụng.

**Bước 4 — Đối chiếu kết quả.**

| Ngày | Cửa hàng A | Cửa hàng B | Toàn hệ thống |
| --- | ---: | ---: | ---: |
| 01/12/2026 | 1.000.000 | 0 | 1.000.000 |
| 02/12/2026 | 600.000 | 400.000 | 1.000.000 |
| **Cộng hai ngày** | **1.600.000** | **400.000** | **2.000.000** |

Đơn O102 có tổng tiền 800.000 VND nhưng bị hủy nên đóng góp 0 VND. Đơn O101 đóng góp `1.200.000 - 200.000 = 1.000.000` VND. Nếu dashboard hiển thị 2.800.000 VND, cần kiểm tra ngay khả năng cộng cả đơn hủy; nếu hiển thị 3.000.000 VND, có thể đã bỏ qua điều kiện hủy và khoản hoàn.

**Bước 5 — Công bố.** Mô hình dữ liệu cung cấp chỉ số `net_revenue_vnd`; dashboard hiển thị theo ngày/cửa hàng với bộ lọc thời gian, mốc “dữ liệu cập nhật đến”, và đường dẫn đến định nghĩa. Nhóm vận hành phải phát hiện khi lần tải sáng không hoàn thành trước thời hạn đã cam kết.

### Dữ liệu đến muộn làm thay đổi kết quả thế nào?

Giả sử lúc 09:00 ngày 03/12/2026 hệ thống mới nhận thêm O105: ngày đơn **02/12/2026**, cửa hàng B, trạng thái `PAID`, tổng 300.000 VND, hoàn 50.000 VND. Theo định nghĩa hiện tại, O105 đóng góp **250.000 VND vào ngày 02/12**, dù thời điểm nạp là ngày 03/12. Sau khi cập nhật, doanh thu thuần ngày 02/12 thành **1.250.000 VND**, tổng hai ngày thành **2.250.000 VND**. Hệ thống cần biết tính lại ngày bị ảnh hưởng và thể hiện rõ thời điểm số liệu được chốt hoặc làm mới.

Đây là lý do cần phân biệt **thời gian xảy ra nghiệp vụ (event/business time)** và **thời gian hệ thống nhận dữ liệu (ingestion time)**. Gộp hai khái niệm sẽ tạo biến động giả trên biểu đồ theo ngày.

## 5. Chất lượng, quản trị và vận hành xuyên suốt

Các lớp của BI phải được giám sát như một chuỗi có phụ thuộc. Một dashboard vẫn mở được không có nghĩa dữ liệu bên trong còn mới hoặc chính xác.

| Rủi ro | Dấu hiệu | Kiểm soát đề xuất |
| --- | --- | --- |
| Thiếu hoặc chậm dữ liệu | Ngày hôm qua ít đơn bất thường, dashboard chưa cập nhật | Theo dõi thời điểm nạp cuối, số dòng và SLA cập nhật; cảnh báo khi trễ |
| Bản ghi trùng | Tổng tiền tăng sau khi chạy lại lịch đồng bộ | Khóa duy nhất, quy tắc upsert và xử lý chạy lại an toàn |
| Sai phép nối hoặc grain | Tổng doanh thu tăng khi thêm chiều sản phẩm | Kiểm tra tính duy nhất của khóa nối; đối soát trước/sau join |
| Định nghĩa KPI không thống nhất | Excel và dashboard cho doanh thu khác nhau | Từ điển KPI, chủ sở hữu phê duyệt, công thức tái sử dụng |
| Dữ liệu đến muộn hoặc điều chỉnh | Số quá khứ thay đổi không được giải thích | Cơ chế nạp bù, cập nhật kỳ ảnh hưởng, lưu lịch sử và thông báo |
| Truy cập vượt quyền | Một cửa hàng xem được dữ liệu nhạy cảm của cửa hàng khác | Phân quyền theo vai trò, lọc dữ liệu theo dòng khi cần, ghi log truy cập |

Tối thiểu, mỗi luồng cập nhật quan trọng nên có **kiểm tra cấu trúc** (đủ cột, đúng kiểu), **kiểm tra nghiệp vụ** (khóa, phạm vi giá trị, trạng thái), **kiểm tra đối soát** (số dòng và tổng tiền ở các bước phù hợp), **kiểm tra độ mới** và **cảnh báo người phụ trách**. Chênh lệch với sổ kế toán phải được giải thích bằng định nghĩa và kỳ ghi nhận, không ép hai số bằng nhau nếu bản chất khác nhau.

Quản trị dữ liệu còn gồm **data lineage**: biết cột trên dashboard được lấy từ trường nguồn nào, qua những phép biến đổi gì. Thông tin cá nhân như số điện thoại, địa chỉ khách hàng chỉ nên xuất hiện ở những lớp và với người dùng thực sự cần; báo cáo tổng hợp thường không cần sao chép các trường này.

Một quy trình xuất bản báo cáo có thể theo thứ tự: thử trên dữ liệu mẫu → đối chiếu một kỳ thực tế với nghiệp vụ → nghiệm thu định nghĩa và bộ lọc → thiết lập quyền xem → đặt lịch cập nhật → theo dõi lỗi và phản hồi. Khi đổi công thức KPI, cần ghi nhận phiên bản hoặc ngày hiệu lực để người xem hiểu sự thay đổi của chuỗi số liệu.

## 6. Chọn mức độ phức tạp phù hợp

Không phải mọi nhóm đều cần xây kho dữ liệu lớn ngay từ đầu. Một nhóm nhỏ có thể nhập dữ liệu có kiểm soát vào Excel, làm sạch bằng Power Query, tạo bảng phân tích và phát hành báo cáo theo ngày. Khi nguồn tăng, nhiều người dùng cùng theo dõi KPI hoặc cần kiểm soát quyền chi tiết, nên tách rõ luồng nạp, lưu trữ, mô hình dùng chung và tầng trình bày.

Khi thiết kế, hãy trả lời bốn câu hỏi trước khi chọn công cụ:

1. **Quyết định nào cần dữ liệu?** Ai sử dụng và cần xem ở mức đơn, khách hàng, cửa hàng hay ngày?
2. **Dữ liệu đến từ đâu?** Khóa nối, thay đổi phát sinh và chủ sở hữu của từng nguồn là gì?
3. **Thế nào là số đúng và đủ mới?** KPI loại trừ gì, dùng múi giờ nào, cần làm mới sau bao lâu?
4. **Ai vận hành và chịu trách nhiệm?** Ai xử lý đồng bộ lỗi, ai duyệt thay đổi định nghĩa, ai được phép xem?

Excel, Power BI, Tableau và Looker là những phương tiện có thể tham gia vào các phần khác nhau của kiến trúc. Tên sản phẩm không thay thế cho việc thiết kế **một dòng dữ liệu có thể kiểm chứng từ nguồn tới quyết định**.

## 7. Bài thực hành tự kiểm tra

**Tình huống:** Công ty có dữ liệu đơn hàng trong POS, thông tin cửa hàng trong ERP và mục tiêu doanh thu từng cửa hàng trong Excel. Ban giám đốc muốn xem vào **8:00 mỗi sáng**: doanh thu thuần hôm trước, so sánh với mục tiêu và thứ hạng cửa hàng.

Hãy phác thảo một pipeline từ nguồn đến dashboard, trong đó ghi rõ: nguồn của từng trường; khóa nối; bảng sự kiện và bảng chiều; định nghĩa doanh thu thuần và tỷ lệ hoàn thành mục tiêu; thời điểm nạp, kiểm tra chất lượng, cách xử lý nạp trễ; người phê duyệt KPI và người chịu trách nhiệm khi cập nhật lỗi.

**Gợi ý tự đối chiếu:** Một thiết kế hợp lý có `fact_orders` ở grain một đơn, `dim_store` chứa thông tin cửa hàng và bảng `store_targets` có grain một cửa hàng–một ngày (hoặc một kỳ mục tiêu đã xác định). Có thể tính `achievement_rate = net_revenue / target_revenue` khi mục tiêu lớn hơn 0; kỳ thời gian và đơn vị hai vế phải khớp nhau. Luồng cập nhật theo batch phải đủ thời gian cho bước nạp, kiểm thử và xuất bản trước 8:00. Người học cần tự quyết định và ghi rõ cách xử lý mục tiêu bằng 0, đơn hoàn sau ngày bán và dữ liệu đến muộn.

**Ghi nhớ:** Khi lần theo một con số trên dashboard, hãy luôn trả lời được ba câu: *Nó bắt nguồn từ đâu? Nó được tính theo quy tắc nào? Nó đã được cập nhật và kiểm tra đến thời điểm nào?* Đó là nền tảng để hệ thống BI thực sự phục vụ quyết định kinh doanh.
