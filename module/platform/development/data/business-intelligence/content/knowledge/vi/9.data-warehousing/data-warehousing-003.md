# Thiết kế phân lớp dữ liệu thô, chuẩn hóa và dữ liệu phục vụ báo cáo

Trong **Business Intelligence (BI)**, kho dữ liệu không chỉ là nơi lưu nhiều bảng. Nó phải giúp doanh nghiệp biến dữ liệu từ hệ thống bán hàng, thanh toán, vận hành hay CRM thành **số liệu được định nghĩa nhất quán, truy vết được và có thể cập nhật an toàn**. Nếu dashboard truy vấn thẳng dữ liệu nguồn chưa kiểm soát, một giao dịch được gửi lại, một đơn bị hủy hoặc một bản ghi đến muộn đều có thể làm doanh thu thay đổi khó giải thích.

Một kiến trúc hữu ích chia đường đi của dữ liệu thành ba lớp: **dữ liệu thô (raw)**, **dữ liệu chuẩn hóa (standardized)** và **dữ liệu phục vụ báo cáo (reporting/serving)**. Ba lớp thường được gọi tương ứng là *bronze, silver, gold* trong kiến trúc lakehouse, nhưng tên gọi và công nghệ lưu trữ không bắt buộc phải giống nhau. Điểm cốt lõi là **trách nhiệm và hợp đồng dữ liệu của từng lớp**.

Sau bài học, người học có thể:

- Giải thích vì sao cần tách dữ liệu đầu vào, dữ liệu đã làm sạch và dữ liệu dành cho KPI/dashboard.
- Thiết kế bảng, khóa, mức chi tiết (*grain*), quy tắc biến đổi và kiểm tra cho từng lớp.
- Xử lý dữ liệu trùng, thiếu, sai kiểu, thay đổi trạng thái và đến muộn mà không làm sai chỉ số.
- Xây dựng luồng cập nhật có khả năng chạy lại (*idempotent*), truy vết và đối soát.
- Chuẩn bị lớp báo cáo để Excel, Power BI, Tableau hoặc Looker cùng sử dụng một định nghĩa kinh doanh.

## 1. Phân lớp giải quyết vấn đề gì?

Một hệ thống thương mại điện tử có thể gửi dữ liệu đơn hàng mỗi vài phút; ứng dụng cửa hàng gửi một tệp mỗi tối; CRM cập nhật phân khúc khách hàng theo ngày. Những nguồn này khác định dạng, múi giờ, khóa định danh và độ trễ. Khi nhà phân tích tự nối trực tiếp các nguồn vào bảng tính, thường xuất hiện các lỗi:

- Một sự kiện bị gửi lại được cộng thành **hai giao dịch**.
- Cột số tiền dạng chuỗi bị cộng sai, đơn vị tiền hoặc kiểu dữ liệu không đồng nhất.
- Trạng thái `CANCELLED`, `PAID`, `REFUNDED` bị diễn giải khác nhau ở mỗi dashboard.
- Báo cáo “ngày 01/07” trộn ngày theo UTC với ngày địa phương Việt Nam.
- Sau khi dữ liệu đến muộn, không biết vì sao KPI kỳ đã công bố thay đổi.
- Người kiểm toán không lần được con số trên biểu đồ về bản ghi gốc.

Phân lớp giúp xác định nơi nào **giữ bằng chứng gốc**, nơi nào **giải quyết chất lượng và quy ước**, và nơi nào **áp dụng công thức KPI cùng mô hình phân tích**. Ví dụ, không nên tự sửa giá trị nguồn ở raw chỉ để một dashboard đẹp hơn; cũng không nên buộc mọi dashboard tự làm sạch cùng một chuỗi ngày tháng.

```mermaid
flowchart LR
    A[Hệ thống đơn hàng] --> R[(RAW)]
    B[CRM / danh mục sản phẩm] --> R
    C[Tệp Excel / API] --> R
    R -->|Làm sạch, chuẩn hóa, hợp nhất| S[(STANDARDIZED)]
    S -->|Định nghĩa KPI, mô hình fact/dimension| G[(REPORTING)]
    G --> D[Power BI / Tableau / Looker]
    G --> E[Excel / PivotTable]
    S --> Q[Kiểm tra chất lượng / cách ly lỗi]
    R -.-> L[Metadata, lineage, giám sát]
    S -.-> L
    G -.-> L
```

Sơ đồ là **kiến trúc logic**. Ba lớp có thể nằm trong một warehouse, các schema khác nhau, hoặc kết hợp object storage với công cụ xử lý và warehouse. Không bắt buộc có ba máy chủ hay ba hệ quản trị riêng.

## 2. Vai trò và hợp đồng của từng lớp

| Đặc điểm | **Raw — dữ liệu thô** | **Standardized — dữ liệu chuẩn hóa** | **Reporting — dữ liệu phục vụ báo cáo** |
|---|---|---|---|
| Mục đích | Giữ dấu vết của những gì nguồn cung cấp. | Tạo dữ liệu có kiểu, khóa, nghĩa và quy tắc chất lượng thống nhất. | Cung cấp mô hình và KPI ổn định cho quyết định kinh doanh. |
| Đối tượng dùng | Kỹ sư dữ liệu, vận hành, kiểm toán. | Nhóm dữ liệu, người xây mô hình phân tích. | Nhà phân tích, quản lý, dashboard, bảng tính. |
| Grain | Bản tin, dòng tệp, sự kiện CDC hoặc bản chụp từ nguồn. | Thực thể/sự kiện đã chuẩn hóa ở grain được công bố. | Dòng fact, dòng dimension hoặc bản tổng hợp theo grain báo cáo. |
| Kiểu dữ liệu | Giữ định dạng nguồn và metadata nạp. | Kiểu thống nhất: thời gian, số, trạng thái, định danh. | Dễ phân tích: ngày, kênh, sản phẩm, số tiền và measure được định nghĩa. |
| Bản ghi trùng/lỗi | Giữ lại để điều tra và chạy lại. | Phân loại, khử trùng lặp có quy tắc, cách ly lỗi. | Chỉ dùng bản ghi đủ điều kiện; công bố chỉ số chất lượng liên quan. |
| Thay đổi dữ liệu | Ưu tiên ghi thêm, lưu phiên bản nguồn. | Hợp nhất cập nhật và duy trì lịch sử theo nhu cầu. | Nạp tăng dần hoặc tính lại phần bị ảnh hưởng, có phiên bản báo cáo. |
| Truy cập | Hạn chế vì có thể chứa dữ liệu nhạy cảm. | Theo vai trò nghiệp vụ, giảm dữ liệu thừa. | Chỉ trường cần dùng; phân quyền dòng/cột nếu cần. |

### 2.1. Raw: bảo tồn bằng chứng nguồn

Lớp raw cần giữ đủ dữ liệu để **tái tạo** quá trình xử lý trong phạm vi thời gian lưu trữ được phê duyệt. Các trường thường có:

- `source_system`, `source_object`: nguồn và đối tượng dữ liệu.
- `source_event_id` hoặc khóa bản ghi từ nguồn, `source_updated_at`: hỗ trợ nhận diện cập nhật/sự kiện.
- `ingested_at`, `ingestion_id`, `batch_id`: lúc hệ thống BI nhận dữ liệu và lượt nạp.
- `payload` hoặc các cột dữ liệu **theo dạng nguồn**, kèm phiên bản schema.
- `source_file`, `file_row_number`, `api_cursor` hoặc `cdc_position` nếu thích hợp để truy vết.

Raw thường **append-only** hoặc có cơ chế lưu phiên bản bất biến. Không xóa một bản tin chỉ vì nó là lần gửi lại; nó là bằng chứng để phân tích vì sao trùng. Nếu nguồn chứa dữ liệu cá nhân, raw vẫn phải tuân thủ chính sách truy cập, mã hóa, lưu giữ và xóa theo quy định; “giữ raw” **không có nghĩa là lưu mọi thứ vô hạn**.

**Ví dụ tên bảng:** `raw.sales_line_events`, `raw.crm_customers`, `raw.inventory_files`. Đây là ví dụ tên logic; doanh nghiệp có thể dùng schema, dataset hoặc prefix khác.

### 2.2. Standardized: thống nhất dữ liệu dùng chung

Lớp chuẩn hóa trả lời: “Bản ghi này **có nghĩa gì**, khóa chính là gì, kiểu dữ liệu đúng là gì, có đáng tin để tính không?” Những thao tác thường bao gồm:

1. **Chuẩn hóa kiểu:** chuyển số tiền sang kiểu thập phân chính xác; không dùng số thực nhị phân cho tiền nếu cần khớp số lẻ; kiểm soát dấu thập phân và đơn vị.
2. **Thống nhất thời gian:** lưu timestamp theo UTC nếu thích hợp và có trường ngày nghiệp vụ theo múi giờ được chốt, ví dụ `Asia/Ho_Chi_Minh`.
3. **Chuẩn hóa mã:** ánh xạ `Paid`, `paid`, `THANH_TOAN` vào trạng thái nghiệp vụ đã thống nhất nếu các nguồn thực sự cùng ý nghĩa.
4. **Nhận diện bản ghi:** dùng khóa tự nhiên có namespace nguồn; kiểm tra trùng và chọn phiên bản hiện hành theo quy tắc cập nhật.
5. **Xác thực:** phát hiện mã thiếu, số lượng không hợp lệ, tiền âm bất thường, khóa không khớp, bản ghi vượt miền giá trị.
6. **Phân loại:** gắn `ELIGIBLE`, `EXCLUDED`, `INVALID`, `PENDING_REVIEW` hoặc mã tương đương theo hợp đồng; giữ mã lý do, không âm thầm loại bỏ dòng.
7. **Hợp nhất nguồn:** chuẩn hóa `customer_id`, `product_id`, kênh, cửa hàng; giải quyết xung đột theo hệ thống chủ (*system of record*) và quy tắc lịch sử.

Lớp standardized có thể có nhiều bảng: **lịch sử sự kiện chuẩn hóa**, **trạng thái mới nhất của một thực thể**, và **bảng lỗi/quarantine**. Chúng không nhất thiết là một bảng duy nhất. Chẳng hạn dữ liệu giao dịch cần giữ cả sự kiện hoàn tiền lịch sử, không thể chỉ giữ trạng thái cuối nếu KPI yêu cầu tính dòng tiền theo ngày.

### 2.3. Reporting: thiết kế theo chỉ số và người sử dụng

Lớp báo cáo nên cung cấp các đối tượng ổn định, dễ hiểu:

- **Fact:** `reporting.fact_sales_line` ở grain **một dòng hàng hợp lệ của đơn bán**; `fact_inventory_daily` ở grain **SKU/cửa hàng/ngày**; không trộn grain tùy tiện.
- **Dimension:** `dim_date`, `dim_product`, `dim_customer`, `dim_channel` chứa thuộc tính phân tích và khóa hợp lệ.
- **Data mart / bảng tổng hợp:** `mart_daily_sales_by_channel` ở grain **ngày × kênh**, phục vụ dashboard phổ biến nếu cần tối ưu tốc độ.
- **Semantic layer / metric contract:** tên KPI, tử số, mẫu số, điều kiện loại trừ, thời điểm chốt và quyền truy cập được định nghĩa một lần.

Bảng mart có thể lưu sẵn tổng doanh thu, số dòng hay số đơn, nhưng phải chỉ ra **có thể cộng lại theo chiều nào**. Ví dụ tỷ lệ chuyển đổi và giá trị đơn hàng trung bình không được lấy trung bình các tỷ lệ ngày; cần tính lại từ tổng tử số và mẫu số thích hợp.

## 3. Thiết kế từ grain và hợp đồng dữ liệu, không từ tên bảng

Trước khi tạo bảng, viết một hợp đồng tối thiểu:

| Câu hỏi | Cách xác định trong ví dụ bán hàng |
|---|---|
| **Câu hỏi kinh doanh** | Tổng tiền của các dòng hàng đã thanh toán hợp lệ theo ngày và kênh là bao nhiêu? |
| **Grain nguồn** | Một **bản tin nhận từ nguồn** cho một dòng đơn, có thể gửi lại hoặc cập nhật. |
| **Grain standardized** | Một **trạng thái hiện hành của dòng đơn** tại thời điểm chốt dữ liệu, duy nhất theo `(source_system, order_id, line_no)`. |
| **Grain reporting** | Một **dòng hàng đã thanh toán hợp lệ** trong bảng `fact_sales_line`; có khóa truy vết về dòng chuẩn hóa. |
| **Ngày nghiệp vụ** | `sale_date_local` lấy từ thời điểm bán theo `Asia/Ho_Chi_Minh`, không dùng ngày ETL tải dữ liệu. |
| **Đơn vị** | Số lượng là đơn vị sản phẩm; tiền là **nghìn đồng Việt Nam** (`nghìn VND`). |
| **Định nghĩa tiền** | `net_amount = quantity × unit_price - line_discount`, không gồm thuế, phí vận chuyển hoặc hoàn tiền trong ví dụ. |
| **Đủ điều kiện** | Trạng thái cuối tại as-of là `PAID`, khóa và số liệu hợp lệ; hủy không được tính. |
| **Tính lại** | Cùng một as-of và phiên bản quy tắc phải tái tạo cùng kết quả. |

**Lưu ý:** “Dòng đã thanh toán” ở ví dụ là phép đo phục vụ dashboard bán hàng. Nó **không đương nhiên là doanh thu ghi nhận theo chuẩn kế toán**. Báo cáo tài chính có thể cần quy tắc ghi nhận, hoàn trả, thuế và đối soát sổ cái khác.

### Ranh giới giữa quy tắc dùng chung và quy tắc KPI

Ở standardized, hệ thống nên **bảo toàn đầy đủ trạng thái** (`PAID`, `CANCELLED`, ...), đánh giá hợp lệ của dữ liệu và chuẩn hóa số tiền; ở reporting, KPI bán hàng mới chọn **những trạng thái được phép vào mẫu số hoặc tổng**. Nếu một đối tượng bị loại theo quy tắc KPI, cần giữ lý do và khả năng đối soát thay vì xóa vĩnh viễn từ tầng chuẩn hóa.

Một số quy tắc, chẳng hạn bỏ bản ghi test khỏi môi trường phân tích, có thể là chính sách chung; dù thực hiện ở lớp nào, vẫn phải được tài liệu hóa và kiểm chứng không làm mất những trường hợp có giá trị điều tra.

## 4. Ví dụ xuyên suốt: từ bản tin nguồn đến báo cáo doanh số

Đây là **dữ liệu giả định để học**, không phải dữ liệu thực tế. Một cửa hàng tích hợp kênh `web`, `app`, `store` vào kho dữ liệu. Mỗi bản tin có `ingestion_id`, khóa dòng đơn `(source_system, order_id, line_no)`, trạng thái tại `source_updated_at_utc` và thời điểm nạp `ingested_at_utc`. Để bảng ngắn gọn, tất cả bản tin trong ví dụ đến từ **cùng một hệ thống nguồn** `SHOP`; ngày bán hiển thị là ngày địa phương Việt Nam, tiền tính bằng **nghìn VND**.

### 4.1. Lớp raw nhận tám bản tin

| Lượt nạp | Đơn-dòng | Ngày bán | Kênh | Trạng thái | SL | Đơn giá | Giảm giá dòng | Ghi chú |
|---|---|---|---|---|---:|---:|---:|---|
| R01 | O101-1 | 01/07/2026 | web | PAID | 2 | 100 | 10 | Bản tin hợp lệ. |
| R02 | O101-2 | 01/07/2026 | web | PAID | 1 | 300 | 0 | Dòng thứ hai của O101. |
| R03 | O102-1 | 01/07/2026 | app | PAID | 1 | 200 | 20 | Bản tin hợp lệ. |
| R04 | O103-1 | 02/07/2026 | store | PAID | 1 | 150 | 0 | Bản tin hợp lệ. |
| R05 | O104-1 | 02/07/2026 | web | **CANCELLED** | 1 | 250 | 0 | Hủy, không thuộc KPI trong ví dụ. |
| R06 | O102-1 | 01/07/2026 | app | PAID | 1 | 200 | 20 | **Gửi lại giống hệt R03**, cùng phiên bản nguồn. |
| R07 | O105-1 | 02/07/2026 | app | PAID | **-1** | 120 | 0 | Số lượng âm trái hợp đồng số lượng bán. |
| R08 | O106-1 | 02/07/2026 | app | PAID | 1 | 400 | 0 | Đến kho lúc **08:00 ngày 03/07/2026** giờ VN. |

Để diễn giải ví dụ nhất quán, giả định R01–R07 đều được nạp trước **00:00 ngày 03/07/2026** giờ Việt Nam; R08 đến sau mốc này như ghi trong bảng. Các bản tin mang thời điểm cập nhật từ nguồn hợp lệ; R03 và R06 có **cùng thời điểm cập nhật và cùng payload**, chỉ khác định danh lượt nạp. Những khóa còn lại không có bản cập nhật mới hơn trong khoảng xem xét.

Ta cần hai phiên bản báo cáo:

- **Bản phát hành đầu:** `as_of = 2026-07-03 00:00:00 +07:00`, chưa nhận R08.
- **Bản tính lại:** `as_of = 2026-07-04 00:00:00 +07:00`, đã nhận R08.

`as_of` ở đây là **ngưỡng bản tin kho dữ liệu đã nhận** (`ingested_at < as_of`), không phải ngày bán. Cùng một giao dịch bán ngày 02/07 có thể đến kho ngày 03/07. Với sản xuất thực tế, cần lưu chính xác timezone, thời điểm chốt và lịch sử tải để tái lập được phiên bản.

### 4.2. Standardized khử trùng lặp, kiểm tra và phân loại

Tại bản tính lại 04/07, sau khi chuẩn hóa kiểu và chọn **một bản ghi hiện hành** trên mỗi `(source_system, order_id, line_no)`:

| Đơn-dòng | Trạng thái dữ liệu | Lý do | `net_amount` nếu hợp lệ (nghìn VND) |
|---|---|---|---:|
| O101-1 | ELIGIBLE | Đã thanh toán, số liệu hợp lệ. | 190 |
| O101-2 | ELIGIBLE | Đã thanh toán, số liệu hợp lệ. | 300 |
| O102-1 | ELIGIBLE | Chỉ giữ một bản ghi hiện hành; R06 là bản gửi lại R03. | 180 |
| O103-1 | ELIGIBLE | Đã thanh toán, số liệu hợp lệ. | 150 |
| O104-1 | EXCLUDED | Đơn đã hủy theo quy tắc KPI. | — |
| O105-1 | INVALID | SL `-1` trái hợp đồng dòng bán; cần cách ly và xử lý. | — |
| O106-1 | ELIGIBLE | Bản tin đến muộn nhưng thuộc ngày bán 02/07. | 400 |

Kiểm tra số bản ghi: **8 bản tin raw → 7 khóa dòng đơn hiện hành = 5 đủ điều kiện + 1 bị loại theo KPI + 1 lỗi**. Bản gửi lại R06 được giữ ở raw nhưng chỉ góp **một** dòng vào kết quả chuẩn hóa. Dòng `INVALID` phải có mã lỗi, thời điểm phát hiện và chủ sở hữu xử lý; không được coi là dòng có doanh số bằng 0 nếu thực tế chưa biết con số đúng.

Tổng doanh số của **5 dòng ELIGIBLE**:

\[
190 + 300 + 180 + 150 + 400 = 1.220\ \text{nghìn VND}.
\]

Số đơn khác nhau là **4** (`O101`, `O102`, `O103`, `O106`), vì O101 có hai dòng. Tổng số lượng sản phẩm là `2 + 1 + 1 + 1 + 1 = 6`.

### 4.3. Reporting tạo fact và bảng tổng hợp dùng cho dashboard

Bảng `reporting.fact_sales_line` chọn 5 dòng `ELIGIBLE`, giữ khóa `order_id`, `line_no`, ngày bán, kênh và số tiền. Theo kênh:

| Kênh | Dòng bán | Số đơn khác nhau | Số lượng | Doanh số (nghìn VND) |
|---|---:|---:|---:|---:|
| web | 2 | 1 | 3 | 490 |
| app | 2 | 2 | 2 | 580 |
| store | 1 | 1 | 1 | 150 |
| **Tổng** | **5** | **4** | **6** | **1.220** |

Trong bảng trên, các kênh không chồng lấn đối với mỗi đơn nên tổng số đơn theo kênh bằng tổng toàn bộ ví dụ. Trong hệ thống thực, một đơn có thể gắn nhiều kênh theo dòng, lượt tương tác hoặc mô hình quy thuộc; khi đó **không được mặc định cộng số đơn `DISTINCT` của từng nhóm** để ra toàn hệ thống.

Với bản phát hành đầu **03/07 00:00 +07**, R08 chưa có trong kho. Vì thế chỉ có **4 dòng**, **3 đơn**, **5 sản phẩm**, **820 nghìn VND**. Khi nhận R08 và tính lại bản 04/07, doanh số tăng **400 nghìn VND**, số đơn tăng **1** và số lượng tăng **1**. Chênh lệch được giải thích bằng `ingested_at` và bảng đối soát, không quy chụp là thay đổi bất thường về hoạt động bán ngày 03/07.

> **Bài học từ ví dụ:** Raw cho biết *điều gì đã đến kho*; standardized cho biết *trong số đó, bản ghi nào là bản hợp lệ và hiện hành*; reporting cho biết *theo định nghĩa KPI đã phê duyệt, con số dùng để ra quyết định là bao nhiêu*.

## 5. Chuyển dữ liệu giữa các lớp bằng quy tắc cụ thể

### 5.1. Nạp vào raw: xác định ranh giới và tính đầy đủ

Có ba kiểu nguồn phổ biến:

| Kiểu nguồn | Cách nạp | Điều cần kiểm soát |
|---|---|---|
| **API/CDC sự kiện** | Đọc theo cursor, vị trí log hoặc khoảng thời gian có checkpoint. | Gửi lại, cập nhật không theo thứ tự, mất sự kiện, thời điểm nguồn. |
| **Tệp định kỳ** | Nạp một file/batch với checksum và thông tin nguồn. | Tệp trùng, thiếu file, encoding, dấu phân cách, schema thay đổi. |
| **Bảng snapshot** | Chụp toàn bộ hoặc theo ngày, lưu dấu thời điểm. | Phân biệt “không xuất hiện” với “đã xóa”; không cộng snapshot qua thời gian. |

Không phải hệ thống nào cũng bảo đảm *exactly-once delivery*. Thiết kế thực tế thường chấp nhận **at-least-once**: bản tin có thể được gửi lại, nên bước downstream phải khử trùng lặp theo khóa/phiên bản. Nếu dùng `MERGE` để cập nhật trạng thái, phải có quy tắc duy nhất cho bản ghi được chọn và xử lý sự kiện đến sai thứ tự.

Với mọi batch, nên lưu `load_started_at`, `load_finished_at`, `row_count`, mã phiên bản schema, checkpoint và trạng thái `SUCCESS/FAILED`. Chỉ tăng checkpoint sau khi ghi thành công và đã kiểm tra mức tối thiểu; nếu thất bại cần nạp lại mà không làm nhân dữ liệu reporting.

### 5.2. Chuẩn hóa: một bộ quy tắc có thể chạy lại

Quá trình chuẩn hóa nên thực hiện theo thứ tự dễ kiểm chứng:

1. **Kiểm tra khóa:** `source_system`, `order_id`, `line_no` không thiếu; khóa thiếu được đưa vào vùng lỗi riêng, không gom toàn bộ `NULL` thành một “đơn”.
2. **Chuyển kiểu có kiểm soát:** số lượng/đơn giá/giảm giá dạng chuỗi phải được parse; lỗi chuyển kiểu gắn mã `INVALID_NUMBER` thay vì rơi khỏi pipeline.
3. **Chuẩn hóa thời gian:** lưu UTC chính xác và tạo `sale_date_local` theo múi giờ nghiệp vụ; dùng khoảng thời gian `[đầu kỳ, đầu kỳ sau)`.
4. **Nhận diện phiên bản:** với cùng khóa dòng đơn, chọn bản cập nhật hợp lệ mới nhất tại `as_of`, ưu tiên `source_updated_at` hoặc số phiên bản nguồn có tính thứ tự được xác nhận; `ingested_at` là mốc phục vụ chạy lại và phân xử bản gửi trùng, không thay cho trình tự nghiệp vụ.
5. **Xử lý xung đột:** hai sự kiện có cùng khóa/phiên bản nhưng nội dung khác nhau phải được gắn cờ; không tùy tiện “lấy dòng cuối” nếu đó là lỗi đồng bộ.
6. **Kiểm tra số liệu:** `quantity > 0`, `unit_price >= 0`, `discount >= 0` và `discount <= quantity × unit_price` trong ví dụ; nghiệp vụ hoàn trả cần **mô hình sự kiện riêng** chứ không tự biến mọi quantity âm thành bán hàng thường.
7. **Ghi trạng thái:** tách `ELIGIBLE`, `EXCLUDED`, `INVALID`, `PENDING_REVIEW` và `reason_code`; giữ record nguồn và phiên bản quy tắc.

Lưu ý với dữ liệu **thay đổi trạng thái**: nếu một đơn chuyển từ `PAID` sang `CANCELLED`, bảng *trạng thái hiện hành* phải chọn bản cập nhật mới nhất; nếu phân tích luồng sự kiện, cần thêm bảng lịch sử. Tránh dùng cùng một bảng snapshot hiện hành để suy luận lịch sử chuyển trạng thái không còn được lưu.

### 5.3. Reporting: bảo vệ ý nghĩa KPI

Trước khi dựng bảng mart, cần ghi rõ:

- **Grain:** một dòng bán hay một đơn? một SKU/ngày hay một giao dịch?
- **Cohort:** ngày đặt, ngày trả tiền hay ngày ghi nhận bán?
- **Tập hợp lệ:** trạng thái nào tham gia số đo, trường hợp hủy/hoàn trả/test xử lý ra sao?
- **Công thức:** `SUM(net_amount)` cho doanh số, `COUNT(DISTINCT order_id)` cho số đơn; tỷ lệ tính lại từ tử/mẫu.
- **Kích thước phân tích:** kênh, ngày, nhóm hàng, vùng; các dimension phải có khóa phù hợp để không nhân dòng fact.
- **Thời điểm chốt:** phiên bản tính và quy tắc tái công bố dữ liệu đến muộn.

Không xây mart bằng cách nối fact nhiều-nhiều với bảng nhãn rồi cộng tiền, vì số tiền có thể nhân theo số nhãn. Nếu cần phân bổ một giao dịch cho nhiều chiến dịch, phải có **quy tắc phân bổ và bảng bridge** rõ ràng.

## 6. Minh họa xử lý bằng SQL

Ví dụ dưới đây dùng **GoogleSQL (BigQuery)** để minh họa cú pháp `SAFE_CAST`, `QUALIFY`/window function, timestamp và `COUNTIF`. Bảng `raw.sales_line_events` giả định có các cột `ingestion_id`, `source_system`, `order_id`, `line_no`, `source_updated_at_utc`, `ingested_at_utc`, `sale_at_utc`, `channel_raw`, `status_raw`, `quantity_raw`, `unit_price_raw`, `discount_raw`. Giá trị tiền dạng chuỗi của raw được diễn giải bằng **nghìn VND**. Cột khóa định danh đã vượt qua bước kiểm tra rỗng, có `order_id`/`line_no` hợp lệ; các dòng thiếu khóa được đưa vào bảng quarantine riêng **trước truy vấn minh họa**.

### 6.1. Standardized: chọn phiên bản hiện hành và phân loại

```sql
-- GoogleSQL (BigQuery). Giữ lại bản ghi mới nhất đã nạp trước mốc as-of.
WITH parsed AS (
  SELECT
    ingestion_id,
    source_system,
    order_id,
    line_no,
    source_updated_at_utc,
    ingested_at_utc,
    DATE(sale_at_utc, 'Asia/Ho_Chi_Minh') AS sale_date_local,
    LOWER(TRIM(channel_raw)) AS channel,
    UPPER(TRIM(status_raw)) AS order_status,
    SAFE_CAST(quantity_raw AS INT64) AS quantity,
    SAFE_CAST(unit_price_raw AS NUMERIC) AS unit_price,
    SAFE_CAST(discount_raw AS NUMERIC) AS line_discount
  FROM `raw.sales_line_events`
  WHERE ingested_at_utc < TIMESTAMP('2026-07-04 00:00:00+07:00')
), latest AS (
  SELECT * EXCEPT (rn)
  FROM (
    SELECT
      parsed.*,
      ROW_NUMBER() OVER (
        PARTITION BY source_system, order_id, line_no
        ORDER BY source_updated_at_utc DESC,
                 ingested_at_utc DESC, ingestion_id DESC
      ) AS rn
    FROM parsed
  )
  WHERE rn = 1
), classified AS (
  SELECT
    *,
    CASE
      WHEN sale_date_local IS NULL
        OR channel IS NULL OR channel = ''
        OR quantity IS NULL OR quantity <= 0
        OR unit_price IS NULL OR unit_price < 0
        OR line_discount IS NULL OR line_discount < 0
        OR line_discount > quantity * unit_price
        THEN 'INVALID'
      WHEN order_status = 'CANCELLED' THEN 'EXCLUDED'
      WHEN order_status = 'PAID' THEN 'ELIGIBLE'
      ELSE 'PENDING_REVIEW'
    END AS record_state
  FROM latest
)
SELECT
  source_system, order_id, line_no, sale_date_local,
  channel, order_status, quantity, unit_price, line_discount,
  record_state,
  CASE WHEN record_state = 'ELIGIBLE'
       THEN quantity * unit_price - line_discount
       ELSE NULL END AS net_amount
FROM classified;
```

Để chạy trên dữ liệu thực, cần mở rộng kiểm tra `order_status`/`channel` theo danh mục mã đã phê duyệt, xác minh khóa không trùng bất thường, và lưu `reason_code` cụ thể. Việc dùng `ORDER BY` theo ngày cập nhật nguồn chỉ an toàn khi hệ thống nguồn cung cấp **thứ tự phiên bản đáng tin**. Với hai bản cùng khóa và `source_updated_at` có payload xung đột, nên tách sang kiểm tra thay vì dùng `ingestion_id` để che vấn đề.

Không suy ra các dòng `INVALID` là doanh số bằng 0. Chúng phải có quy trình sửa hoặc bổ sung dữ liệu rồi được xử lý lại vào phiên bản được phép.

### 6.2. Reporting: nhóm theo ngày và kênh

Giả sử bước 6.1 đã tạo bảng `standardized.sales_line_current` với các trường `sale_date_local`, `channel`, `record_state`, `net_amount`, `order_id`, `quantity`, được đóng băng đúng `as_of`. Bảng này có **một dòng cho mỗi khóa dòng đơn** sau chuẩn hóa.

```sql
SELECT
  sale_date_local,
  channel,
  COUNT(*) AS sales_lines,
  COUNT(DISTINCT order_id) AS orders,
  SUM(quantity) AS units_sold,
  SUM(net_amount) AS net_sales_thousand_vnd
FROM `standardized.sales_line_current`
WHERE record_state = 'ELIGIBLE'
  AND sale_date_local >= DATE '2026-07-01'
  AND sale_date_local < DATE '2026-08-01'
GROUP BY sale_date_local, channel
ORDER BY sale_date_local, channel;
```

Nếu cần mart tổng theo tháng/kênh, hãy tổng hợp lại **từ fact cấp dòng** hoặc dữ liệu đã chuẩn hóa, dùng `COUNT(DISTINCT order_id)` ở cấp nhóm yêu cầu. Không cộng `orders` từ bảng đã nhóm theo ngày lên tháng nếu một đơn có thể trải qua nhiều ngày hoặc nhiều kênh, trừ khi hợp đồng quy định mỗi đơn thuộc một nhóm duy nhất.

Để tính lại bản đầu thay vì bản sau, đổi ngưỡng `as_of` thành `TIMESTAMP('2026-07-03 00:00:00+07:00')`, dựng lại snapshot từ raw và so sánh kết quả. Không chỉ đổi ngày báo cáo mà giữ nguyên snapshot hiện tại, vì như vậy sẽ không tái tạo đúng dữ liệu từng có ở thời điểm phát hành trước.

## 7. Tổ chức các bảng và luồng phụ thuộc

Một cách tổ chức có thể triển khai:

```text
raw/
  sales_line_events               # dữ liệu nguồn + thông tin lượt nạp
  product_catalog_events          # lịch sử thay đổi sản phẩm
standardized/
  sales_line_current              # một phiên bản hiện hành/dòng đơn tại as-of
  sales_line_history              # tùy nhu cầu phân tích lịch sử biến đổi
  dim_product_master              # danh mục sản phẩm thống nhất
  sales_line_rejected             # bản ghi lỗi và lý do
reporting/
  fact_sales_line                 # sự kiện bán hàng đủ điều kiện
  dim_date
  dim_product
  dim_channel
  mart_daily_sales_by_channel     # ngày x kênh
ops/
  pipeline_runs                   # lượt nạp, checkpoint, trạng thái
  data_quality_results            # kết quả kiểm tra
  report_publications             # phiên bản báo cáo và thời điểm chốt
```

Đây là cấu trúc logic tham khảo; đường dẫn thật phụ thuộc BigQuery, Snowflake, SQL Server, Fabric, lakehouse hoặc hệ thống đang dùng. `ops` không nhất thiết là một lớp dữ liệu nghiệp vụ; nó là nơi lưu **thông tin vận hành và kiểm toán**.

Mỗi mô hình downstream cần xác định **phụ thuộc** và **điều kiện chạy được**: mart doanh số chỉ chạy sau khi bản chuẩn hóa theo kỳ đã đạt kiểm tra khóa, kiểu và độ đầy đủ; dashboard chỉ được làm mới sau khi mart được xuất bản thành công. Tránh để dashboard lấy bản fact mới với dimension cũ gây thiếu khóa hoặc sai nhóm.

### 7.1. Chọn cách làm mới theo dữ liệu

| Tình huống | Cách tiếp cận | Điều kiện an toàn |
|---|---|---|
| Dữ liệu nhỏ, theo ngày | Tính lại toàn bộ phần có liên quan. | Đối soát tổng và công bố sau khi hoàn tất. |
| Lượng lớn, có khóa thay đổi | Nạp tăng dần rồi `MERGE` theo khóa và phiên bản nguồn. | Không có bản ghi nguồn trùng khóa tại thời điểm merge; cập nhật/hủy được xử lý. |
| Có dữ liệu đến muộn | Làm mới lại các phân vùng ngày nghiệp vụ chịu ảnh hưởng. | Theo dõi *watermark* nạp và quy tắc sửa kỳ quá hạn. |
| Nguồn CDC | Dựa vào thứ tự log/offset và lịch sử thay đổi. | Xử lý lại sự kiện an toàn, tránh mất trạng thái do nhận sai thứ tự. |
| Báo cáo phải giữ nguyên khi đã công bố | Lưu snapshot/version của mart hoặc kết quả KPI. | Có mốc as-of, phiên bản công thức và quy trình tái công bố. |

**Idempotent** nghĩa là chạy lại cùng đầu vào, cùng mốc chốt và cùng phiên bản logic cho **cùng trạng thái kết quả**, không tăng doanh số vì chèn lặp. Có thể thực hiện bằng khóa duy nhất, `MERGE` xác định, thay thế phân vùng bằng thao tác nguyên tử hoặc dựng bảng tạm rồi hoán đổi sau kiểm tra. Nếu pipeline thất bại giữa chừng, không để dashboard nhìn thấy bảng mart mới được nạp **một nửa**.

### 7.2. Quản lý dữ liệu đến muộn và cập nhật hồi tố

Cần phân biệt:

- **Event time:** khi giao dịch thực sự xảy ra (ví dụ 02/07).
- **Source updated time:** khi hệ thống vận hành ghi nhận/cập nhật dữ liệu.
- **Ingestion time:** khi kho dữ liệu nhận bản tin (ví dụ 03/07 lúc 08:00).
- **Publication/as-of time:** mốc dữ liệu mà báo cáo đã công bố được phép biết.

Lịch làm mới nên dựa trên nhu cầu: chẳng hạn mỗi sáng nạp các thay đổi đã đến, làm mới lại **N ngày gần nhất** và chạy kiểm tra đối soát trước khi xuất bản. Con số `N` không có giá trị chung; phải chọn theo phân bố độ trễ thực tế và mức chấp nhận điều chỉnh của doanh nghiệp. Các bản ghi đến sau cửa sổ thông thường cần hàng đợi điều chỉnh kỳ cũ và người phê duyệt, không bị bỏ qua vĩnh viễn.

Một phiên bản công bố nên lưu `report_period`, `as_of`, `transformation_version`, `row_count`, tổng kiểm tra, người/điều kiện phê duyệt và thời điểm phát hành. Nhờ đó có thể giải thích tại sao báo cáo tháng 7 được tăng 400 nghìn VND sau khi R08 đến muộn.

## 8. Kiểm tra chất lượng và đối soát giữa các lớp

Một luồng chỉ được coi là hoàn tất khi các lớp **giải thích được chênh lệch số dòng và số tiền**. Không so trực tiếp số tiền thô với số tiền báo cáo nếu raw chứa giao dịch hủy, gửi lại hoặc dữ liệu lỗi; trước hết phải đối soát theo **nhóm nguyên nhân**.

| Kiểm tra | Cách kiểm | Kỳ vọng tại as-of 04/07 trong ví dụ |
|---|---|---|
| Raw completeness | Đếm bản tin theo `batch_id`, nguồn, ngày nạp; đối soát với checkpoint. | **8** bản tin, bao gồm R08. |
| Trùng bản tin/khóa | Xác định bản gửi lại cùng khóa và phiên bản. | R06 trùng R03: giảm **1** trong tập hiện hành. |
| Bản ghi hiện hành | Đếm khóa dòng đơn khác nhau. | **7** dòng. |
| Phân loại trạng thái | Tổng các nhóm phải bằng số dòng hiện hành. | `5 ELIGIBLE + 1 EXCLUDED + 1 INVALID = 7`. |
| Hợp lệ số đo | Kiểm tra số lượng, đơn giá và giảm giá của dòng đủ điều kiện. | Không có dòng hợp lệ `quantity <= 0`. |
| Grain fact | Một dòng/`source_system, order_id, line_no` trong fact. | **5** dòng, không trùng. |
| Đối soát tiền | Tổng từng dòng với tổng theo ngày/kênh và toàn kỳ. | `490 + 580 + 150 = 1.220` nghìn VND. |
| Đếm đơn | Đếm đơn khác nhau ở fact. | **4**, không nhầm 5 dòng thành 5 đơn. |
| Dữ liệu đến muộn | So sánh hai phiên bản as-of. | 820 → 1.220, tăng **400** từ O106-1. |
| Thời gian mới nhất | Độ trễ từ thời điểm nguồn đến lúc báo cáo. | Theo SLA đã chốt; có cảnh báo khi vượt ngưỡng. |

Ngoài các kiểm tra trên, cần bảo đảm **referential integrity** giữa fact và dimension, nhận diện các mã sản phẩm không khớp danh mục, kiểm tra mốc giờ/múi giờ, phát hiện phân bố số liệu bất thường và giám sát tỷ lệ lỗi theo nguồn. Một bảng kiểm tra nên có `check_name`, `scope`, `run_id`, `observed_value`, `expected_rule`, `status`, `checked_at` và `owner`.

Không phải mọi cảnh báo đều phải chặn toàn bộ luồng. Ví dụ:

- **Chặn công bố:** không đọc được nguồn bắt buộc, khóa fact bị trùng, schema không tương thích hoặc kiểm tra số tiền đối soát thất bại.
- **Công bố có điều kiện và cảnh báo:** một số ít bản ghi lỗi đã được cách ly, tỷ lệ phủ dữ liệu vẫn trên ngưỡng đã phê duyệt và KPI công bố rõ mức thiếu.
- **Theo dõi riêng:** tăng độ trễ của một nguồn không ảnh hưởng KPI đang xem nhưng có thể ảnh hưởng kỳ sau.

Ngưỡng và mức nghiêm trọng phải do chủ sở hữu dữ liệu và người sở hữu chỉ số phê duyệt; không nên tự đặt ngưỡng tùy tiện cho mọi nguồn.

## 9. Lưu vết, bảo mật và quản lý thay đổi

### 9.1. Data lineage: lần ngược từ dashboard về nguồn

Mỗi chỉ số cần trả lời được chuỗi câu hỏi:

```text
Dashboard: Net Sales (tháng 07/2026)
  -> reporting.mart_daily_sales_by_channel.net_sales
  -> reporting.fact_sales_line.net_amount
  -> standardized.sales_line_current [ELIGIBLE]
  -> raw.sales_line_events [ingestion_id, source key, source version]
  -> hệ thống SHOP / bản tin nguồn
```

Lưu **mã phiên bản logic biến đổi**, `batch_id`/`run_id`, `as_of` và khóa truy vết cho phép tái tạo con số. Nếu phát hiện công thức giảm giá sai, cần tìm các mart đã chịu ảnh hưởng và biết có phải xuất bản lại lịch sử không. Sơ đồ lineage có thể được thu thập tự động hoặc lưu metadata quản lý được; quan trọng là đúng với luồng thực tế.

### 9.2. Bảo mật theo mức cần thiết

- **Raw** có thể chứa email, số điện thoại, địa chỉ, nội dung tự do hoặc thông tin chưa được phân loại; chỉ nhóm có quyền mới truy cập.
- **Standardized** nên giảm hoặc mã hóa dữ liệu định danh, áp dụng phân quyền theo công việc và theo mục đích sử dụng.
- **Reporting** chỉ xuất các trường cần cho phân tích; áp dụng quyền xem theo khu vực/nhóm kinh doanh nếu có yêu cầu, tránh để người dùng tải toàn bộ dữ liệu nhạy cảm qua Excel.
- **Nhật ký vận hành** không nên ghi lộ payload hoặc thông tin cá nhân; chính sách lưu giữ/xóa phải áp dụng qua các lớp và bản sao phù hợp.

### 9.3. Quản lý thay đổi schema và định nghĩa chỉ số

Nếu nguồn đổi `price` từ nghìn VND thành VND mà không đổi tên cột, một pipeline vẫn chạy thành công có thể báo doanh số sai gấp 1.000 lần. Vì vậy, hợp đồng đầu vào cần **đơn vị, kiểu, tính bắt buộc, thời điểm có hiệu lực và người sở hữu**. Một thay đổi tương thích có thể bổ sung cột tùy chọn; thay đổi ý nghĩa cột, kiểu không tương thích hoặc khóa phải được kiểm thử và phát hành theo phiên bản.

Tương tự, nếu KPI từ `PAID` chuyển sang `DELIVERED`, đó là **đổi định nghĩa báo cáo**, không chỉ là tối ưu SQL. Cần duyệt, ghi ngày hiệu lực và công bố sự khác biệt khi so sánh chuỗi thời gian. Các dashboard và file Excel dùng cùng một phiên bản hợp đồng chỉ số.

## 10. Phục vụ các công cụ BI mà không lặp lại logic

### 10.1. Excel

Người dùng có thể kết nối qua Power Query đến `reporting.fact_sales_line` hoặc mart đã xác nhận, sau đó dùng PivotTable theo ngày/kênh. Tránh nhập raw CSV rồi tự chọn `Remove Duplicates`, điền 0 vào ô trống và lọc trạng thái mỗi lần làm báo cáo: quy tắc sẽ tách thành nhiều phiên bản khó đối soát.

Nếu chỉ được cấp bảng `mart_daily_sales_by_channel`, người dùng cần biết **grain** là *ngày × kênh* và các cột cộng được. Số đơn khác nhau không luôn cộng được từ từng nhóm lên mức tổng khác; khi cần số đơn toàn kỳ chính xác, lấy measure từ fact hoặc mart có cấp tổng thích hợp.

### 10.2. Power BI

Mô hình sao ở reporting có quan hệ một-nhiều từ `DimDate`, `DimChannel`, `DimProduct` tới `FactSalesLine`. Định nghĩa measure cơ sở:

```dax
Net Sales = SUM('FactSalesLine'[net_amount])
Sales Lines = COUNTROWS('FactSalesLine')
Orders = DISTINCTCOUNT('FactSalesLine'[order_id])
Average Order Value = DIVIDE([Net Sales], [Orders])
```

Với dữ liệu mẫu tại as-of 04/07, `Net Sales = 1.220` nghìn VND, `Sales Lines = 5`, `Orders = 4`, `Average Order Value = 305` nghìn VND/đơn. Nếu có nhiều hệ thống nguồn mà `order_id` có thể trùng nhau, phải dùng **khóa đơn toàn cục** theo hợp đồng (ví dụ `source_system` + `order_id`), không `DISTINCTCOUNT(order_id)` riêng lẻ.

Dashboard nên hiển thị **mốc cập nhật/as-of** và có đường xem thông tin chất lượng dữ liệu. Nếu báo cáo dùng Import mode, refresh Power BI phải chạy **sau khi** phiên bản reporting được công bố; nếu dùng DirectQuery, cần tránh truy vấn vào bảng đang được ghi chưa hoàn tất.

### 10.3. Tableau và Looker

Trong Tableau, dùng bảng fact và dimension đã quản trị, khai báo relationship theo khóa/grain; không tùy tiện nối các bảng nguồn nhiều-nhiều ở physical layer để tính tổng. Trong Looker, khai báo view và Explore/measure trên lớp reporting, quản lý `primary_key` và quan hệ join để tránh *fanout*. Cả hai công cụ cần kế thừa cùng điều kiện đủ điều kiện và quy tắc ngày nghiệp vụ từ hợp đồng chỉ số, không sao chép logic làm sạch vào từng workbook hay Explore.

Các công cụ có thể hiển thị khác nhau nhưng **định nghĩa và kết quả** phải đối soát: cùng `as_of`, cùng phạm vi, cùng tổng **1.220 nghìn VND** của ví dụ.

## 11. Sai lầm thường gặp và cách xử lý

| Sai lầm | Tác động | Cách xử lý |
|---|---|---|
| Dashboard đọc trực tiếp raw. | Trùng bản tin, lỗi kiểu, thay đổi trạng thái làm sai KPI. | Cấp bảng/semantic model đã được chuẩn hóa và xác nhận. |
| Xóa bản tin trùng khỏi raw ngay khi nhận. | Mất bằng chứng nguồn, khó truy vết lỗi gửi lại. | Giữ raw theo chính sách; khử trùng lặp tại bản chuẩn hóa. |
| Chọn bản có `ingested_at` lớn nhất như phiên bản nguồn mới nhất. | Sự kiện cũ đến muộn có thể ghi đè trạng thái mới. | Dùng thứ tự phiên bản/cập nhật nguồn tin cậy và quản lý xung đột. |
| Dùng ngày tải thay cho ngày bán. | Sai kỳ báo cáo khi dữ liệu đến muộn. | Lưu `event_time`, `ingested_at`, `as_of` riêng; chọn ngày nghiệp vụ có chủ đích. |
| Coi `NULL`, `0`, `INVALID` là một. | Che lỗi dữ liệu và làm méo mẫu số. | Tách giá trị, trạng thái và lý do thiếu. |
| Tính tổng tiền sau khi join với bảng có khóa trùng. | Nhân doanh thu, KPI tăng giả. | Kiểm tra grain, khóa duy nhất và đối soát trước/sau join. |
| `INSERT` thêm khi chạy lại cùng batch. | Trùng dòng khi retry và tăng tổng. | Thiết kế idempotent bằng khóa/phiên bản, merge hoặc ghi đè phân vùng có kiểm soát. |
| Xuất mart trước khi quality check hoàn tất. | Người dùng thấy dữ liệu nửa chừng. | Dùng trạng thái publish, bảng staging và thao tác chuyển phiên bản sau kiểm tra. |
| Không lưu phiên bản định nghĩa KPI. | Số liệu kỳ cũ thay đổi mà không giải thích được. | Lưu hợp đồng chỉ số, phiên bản logic và chính sách restatement. |
| Chỉ theo dõi số tiền, không theo dõi số dòng lỗi. | Báo cáo nhìn đẹp vì loại nhiều dữ liệu chưa rõ. | Công bố tỷ lệ đủ dữ liệu và bảng đối soát nhóm loại trừ. |

## 12. Bài tập áp dụng và tự đối chiếu

Sử dụng **bảng tám bản tin R01–R08** ở mục 4, giữ nguyên đơn vị **nghìn VND** và quy ước dòng đã thanh toán hợp lệ. Tự giải trước khi xem đáp án:

1. Vì sao R03 và R06 phải cùng tồn tại ở raw nhưng chỉ tạo một dòng hiện hành trong standardized? Khóa nào hỗ trợ khử trùng lặp?
2. Hãy đối soát số dòng qua ba bước ở `as_of=04/07/2026 00:00+07`: bản tin nhận, khóa hiện hành, dòng đủ điều kiện. Nêu rõ số dòng bị loại và lỗi.
3. Tính doanh số của `web`, `app`, `store`, tổng số đơn và tổng số lượng trong reporting. Vì sao không dùng `COUNT(*)` cho số đơn?
4. Nếu bản phát hành đầu là `03/07 00:00+07` nhưng người xem chạy lại trên snapshot sau ngày 04/07, kết quả doanh số ngày 02/07 có giữ nguyên không? Điều kiện nào để tái tạo bản đầu?
5. Một kỹ sư tính `SUM(net_amount)` sau khi nối với bảng `campaign_tags`, nơi mỗi đơn có thể có hai nhãn chiến dịch. Có thể có sai lệch gì? Cần mô hình hóa ra sao?
6. Một nguồn nhập `unit_price=500` nhưng âm thầm đổi từ **nghìn VND** sang **VND**. Phải phát hiện ở lớp nào, bằng hợp đồng và kiểm tra gì trước khi xuất mart?

### Đáp án tự đối chiếu

1. Raw giữ hai lượt giao để truy vết cơ chế gửi lại; standardized dùng `(source_system, order_id, line_no)` kết hợp thứ tự phiên bản nguồn để chọn một trạng thái hiện hành. Hai bản cùng phiên bản nhưng payload mâu thuẫn phải được cảnh báo.
2. **8** bản tin → **7** khóa hiện hành (R06 là gửi lại) → **5** `ELIGIBLE`, **1** `EXCLUDED` (O104-1), **1** `INVALID` (O105-1). Tổng phân loại: `5 + 1 + 1 = 7`.
3. `web = 490`, `app = 580`, `store = 150`; tổng **1.220 nghìn VND**, **4 đơn**, **6 sản phẩm** trên **5 dòng** fact. O101 có hai dòng nên `COUNT(*)=5` không phải số đơn.
4. Snapshot mới đã có R08 nên **không** giữ nguyên kết quả khi thiếu bộ lọc phiên bản; tổng tại bản đầu là **820**, bản sau là **1.220**. Phải tái dựng raw với `ingested_at < as_of`, đúng logic và phiên bản nguồn, rồi tính lại; hoặc đọc snapshot đã lưu của lần công bố đầu.
5. Một dòng fact có thể nhân theo số nhãn, làm doanh số tăng giả. Cần bridge và quy tắc phân bổ có kiểm soát, hoặc đo riêng theo nhãn với cảnh báo tổng nhóm có thể chồng lấn; kiểm tra tổng đối soát.
6. Hợp đồng raw/standardized phải quy định **kiểu, đơn vị, phiên bản schema**; kiểm tra miền/biến động tỷ lệ và chênh lệch với nguồn trước khi chuẩn hóa. Chặn công bố reporting nếu thay đổi đơn vị chưa được ánh xạ và xác nhận.

## 13. Mẫu thiết kế ngắn để áp dụng vào dự án

| Hạng mục | Nội dung cần ghi trước khi triển khai |
|---|---|
| Nguồn và chủ sở hữu | Hệ thống nào cấp dữ liệu, ai xác nhận ý nghĩa và sự cố? |
| Raw | Đối tượng nguồn, định dạng, khóa thông điệp, metadata nạp, retention và quyền truy cập. |
| Standardized | Grain, khóa, ánh xạ trạng thái, đơn vị, múi giờ, quy tắc dedup/cập nhật và cách ly lỗi. |
| Reporting | Fact/dimension, grain mart, công thức KPI, điều kiện lọc và các chiều được phép phân tích. |
| Lịch làm mới | Tần suất, checkpoint, độ trễ, cửa sổ cập nhật lại và SLA công bố. |
| Chất lượng | Kiểm tra khóa, kiểu, độ đầy đủ, lý do loại trừ, đối soát số dòng và số tiền. |
| Phiên bản | `as_of`, phiên bản biến đổi và KPI, cách tái công bố lịch sử. |
| Bảo mật | Quyền xem raw, trường nhạy cảm, phạm vi dữ liệu đưa vào dashboard và xuất Excel. |
| Nghiệm thu | Bộ dữ liệu mẫu có đáp án và bài kiểm thử chạy lại không nhân số liệu. |

**Điểm cần ghi nhớ:** Raw lưu lại **những gì đã nhận**; standardized tạo ra **dữ liệu có nghĩa, có khóa và có chất lượng được kiểm soát**; reporting cung cấp **chỉ số có grain, phạm vi và công thức nhất quán**. Khi cả ba lớp có hợp đồng rõ, khả năng chạy lại, đối soát và lưu phiên bản, số liệu từ kho dữ liệu đến Excel, Power BI, Tableau hoặc Looker mới đủ tin cậy để hỗ trợ quyết định kinh doanh.
