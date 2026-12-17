# Lựa chọn khóa tự nhiên, khóa thay thế và quy tắc định danh

## 1. Vì sao chọn khóa ảnh hưởng trực tiếp tới độ tin cậy của báo cáo?

Trong **Business Intelligence (BI)**, dữ liệu bán hàng từ POS, đơn trực tuyến từ website, cửa hàng từ ERP và khách hàng từ CRM thường có những mã định danh khác nhau. Nếu chỉ nối bảng theo cột có tên giống nhau, báo cáo có thể **ghép nhầm hai đơn**, đếm một khách hàng thành hai người, nhân đôi doanh thu hoặc gán giao dịch cũ vào vùng kinh doanh hiện tại thay vì vùng tại thời điểm bán.

Giả sử POS và website đều có đơn mang mã `000175`. Đây có thể là **hai đơn hoàn toàn khác nhau** vì mỗi hệ thống cấp số trong phạm vi riêng. Hoặc một cửa hàng chuyển từ Vùng Bắc sang Vùng Nam: nếu mọi giao dịch đều nối với bản thông tin cửa hàng hiện tại, báo cáo “doanh thu theo vùng tại thời điểm bán” sẽ đổi số liệu của các tháng trước.

Bài học thuộc chương **Mô hình dữ liệu** của học phần **BUSINESS_INTELLIGENCE**. Mục tiêu là lựa chọn đúng **khóa tự nhiên**, **khóa thay thế** và **quy tắc định danh** khi tạo fact, dimension, từ điển KPI và dashboard trên Excel, Power BI, Tableau hoặc Looker.

Sau bài, người học có thể:

1. Phân biệt khóa tự nhiên, khóa nghiệp vụ, khóa ghép, khóa thay thế, khóa dòng fact và mã nguồn.
2. Chọn khóa theo **grain**, phạm vi duy nhất, tính ổn định và yêu cầu quản lý lịch sử.
3. Thiết kế bảng ánh xạ định danh khi dữ liệu đến từ nhiều hệ thống.
4. Dùng khóa thay thế cho dimension có lịch sử (SCD Type 2) và liên kết fact theo thời điểm.
5. Kiểm tra trùng, thiếu, khóa mồ côi, va chạm định danh và phép nối làm nhân số liệu.
6. Xử lý bản ghi đến muộn, thay đổi mã, gộp/tách thực thể và điều chỉnh KPI có kiểm soát.

## 2. Bắt đầu bằng grain và phạm vi duy nhất

**Grain (hạt dữ liệu)** mô tả chính xác **một dòng trong bảng biểu diễn điều gì**. Chọn grain trước khi xác định khóa: khóa đúng của bảng “mỗi đơn hàng” thường không đủ để định danh từng dòng sản phẩm hoặc từng lần hoàn tiền.

| Bảng | Một dòng biểu diễn | Ứng viên khóa nghiệp vụ | Ví dụ lỗi nếu chọn sai |
|---|---|---|---|
| `fact_order_current` | Một đơn hiện hành trên mỗi hệ thống | (`source_system`, `source_order_id`) | Chỉ dùng `source_order_id` làm gộp đơn POS và WEB |
| `fact_sales_line` | Một dòng sản phẩm của một lần bán | (`source_system`, `source_order_id`, `source_line_id`) | Chỉ dùng `order_id` làm mất các dòng hàng còn lại |
| `fact_refund_event` | Một sự kiện hoàn tiền độc lập | (`source_system`, `source_refund_id`) | Một đơn có hai lần hoàn bị gộp thành một |
| `dim_store_current` | Một cửa hàng ở phiên bản hiện hành | `store_id` chuẩn | Dùng tên cửa hàng gây nhầm khi đổi tên |
| `dim_store_history` | Một **phiên bản có hiệu lực** của cửa hàng | `store_sk`; duy nhất (`store_id`, `valid_from`) nếu các mốc không trùng | Dùng `store_id` như khóa chính duy nhất sẽ mất các phiên bản lịch sử |
| `fact_inventory_snapshot` | Một SKU × cửa hàng × thời điểm chụp | (`snapshot_at`, `store_id`, `product_id`) trong phạm vi đã xác nhận | Chỉ dùng SKU làm ghi đè tồn giữa nhiều cửa hàng |

Một **khóa** chỉ thực sự duy nhất khi có điều kiện cụ thể:

- **Không gian định danh:** toàn doanh nghiệp, trong hệ thống POS, trong một cửa hàng hay trong năm tài chính?
- **Thời gian:** mã có được tái sử dụng sau khi đóng đơn, thay ERP hoặc mở lại chi nhánh không?
- **Phiên bản:** bảng hiện hành có một dòng/thực thể, còn bảng sự kiện hoặc lịch sử có nhiều dòng/thực thể?
- **Mức chi tiết:** khóa định danh đơn, dòng đơn, lần thanh toán hay sự kiện thay đổi?

Nếu không biết các điều kiện đó, chưa nên áp dụng ràng buộc `UNIQUE` hoặc gộp bản ghi theo cảm tính. Ví dụ `invoice_number = 0008` có thể lặp hợp lệ theo **năm tài chính**; khi đó phạm vi khóa cần bao gồm `fiscal_year` hoặc một định danh nguồn ổn định khác, theo xác nhận của chủ hệ thống.

## 3. Phân biệt khóa tự nhiên, khóa nghiệp vụ và khóa thay thế

### 3.1. Khóa tự nhiên (*natural key*)

Khóa tự nhiên là một hoặc nhiều **thuộc tính vốn tồn tại trong dữ liệu nghiệp vụ** có thể phân biệt thực thể trong một phạm vi đã biết. Ví dụ: mã cửa hàng `ST-001` do tổ chức quản lý, hoặc cặp (`source_system`, `source_order_id`) nếu số đơn chỉ duy nhất trong từng hệ thống.

Ưu điểm:

- Có ý nghĩa hoặc liên hệ trực tiếp với nghiệp vụ nên dễ đối chiếu nguồn.
- Hữu ích khi import, cập nhật, phát hiện trùng và giải thích nguồn gốc.
- Có thể dùng làm khóa công bố nếu đủ ổn định và quy tắc cấp mã rõ ràng.

Hạn chế:

- Có thể thay đổi khi doanh nghiệp đổi cách đánh mã, hợp nhất hệ thống hoặc tái sử dụng mã.
- Có thể là khóa ghép dài, chứa giá trị nhạy cảm hoặc không tối ưu cho các phép nối lớn.
- Tính duy nhất thường **chỉ đúng trong một phạm vi**, không tự mở rộng khi tích hợp nguồn mới.

**Không phải mọi cột có tên `code` hoặc `id` đều là khóa tự nhiên đáng tin cậy.** Phải xác nhận điều kiện duy nhất, không rỗng, không đổi ý nghĩa và có nguồn chịu trách nhiệm cấp mã.

### 3.2. Khóa nghiệp vụ (*business key*) và định danh bền vững

Khóa nghiệp vụ là định danh được sử dụng để nhận diện **cùng một thực thể theo quy tắc kinh doanh**. Nó có thể là khóa tự nhiên có sẵn, hoặc một mã chuẩn do doanh nghiệp tạo để hợp nhất nhiều mã nguồn.

Ví dụ cửa hàng có mã `CN01` trong POS và `CH_01` trong ERP nhưng cùng đại diện **Cửa hàng số 1**. Doanh nghiệp có thể xác lập `store_id = ST-001` làm **định danh cửa hàng bền vững** (*durable entity identifier*), rồi lưu ánh xạ:

| source_system | source_store_code | store_id chuẩn | Bằng chứng ánh xạ |
|---|---|---|---|
| POS | `CN01` | `ST-001` | Chủ cửa hàng xác nhận cùng địa điểm/đơn vị |
| ERP | `CH_01` | `ST-001` | Bảng master và ngày hiệu lực đã duyệt |
| POS | `CN02` | `ST-002` | Danh mục cửa hàng |

`store_id` chuẩn trong ví dụ có thể là **mã nghiệp vụ nội bộ do tổ chức cấp**, không phải thuộc tính nguyên gốc của POS hay ERP. Giá trị của nó nằm ở tính nhất quán và ổn định; không nên đánh đồng nguồn gốc của mọi khóa có dạng chuỗi.

### 3.3. Khóa thay thế (*surrogate key*)

Khóa thay thế là khóa kỹ thuật do lớp mô hình cấp, **không mang ý nghĩa nghiệp vụ**; ví dụ `store_sk = 501`. Nó thường là số nguyên, UUID hoặc một giá trị kỹ thuật có quy tắc quản lý ổn định.

Ưu điểm:

- Không phụ thuộc trực tiếp vào việc mã nguồn được sửa hoặc đổi định dạng.
- Hữu ích để nối fact tới **đúng phiên bản dimension** khi quản lý lịch sử.
- Có thể tạo khóa đơn cột cho dimension khi khóa tự nhiên dài hoặc ghép.

Giới hạn:

- Không tự cho biết hai bản ghi từ hai hệ thống có phải cùng thực thể không.
- Không được tự cấp khóa mới cho mọi lần tải cùng một thực thể nếu mô hình cần idempotency.
- Không được coi khóa tự tăng trên **hai môi trường độc lập** là cùng một ID có thể liên kết.
- Cần giữ mapping tới khóa nghiệp vụ/nguồn để truy vết và tái xử lý.

| Đặc điểm | Khóa tự nhiên/nghiệp vụ | Khóa thay thế |
|---|---|---|
| Xuất phát | Từ nghiệp vụ hoặc quy tắc nhận dạng thực thể | Do lớp dữ liệu/hệ thống mô hình cấp |
| Có ý nghĩa với người dùng | Thường có hoặc truy ngược được | Thường không |
| Độ ổn định | Phụ thuộc quy tắc cấp mã và thay đổi nghiệp vụ | Ổn định trong phạm vi hệ thống quản lý khóa |
| Dùng trong tích hợp | Hỗ trợ nhận dạng và đối chiếu nguồn | Hỗ trợ liên kết nội bộ sau khi nhận dạng |
| Dùng trong SCD Type 2 | Một mã thực thể có thể có nhiều phiên bản | Mỗi **dòng phiên bản** có một khóa thay thế riêng |
| Rủi ro chính | Trùng mã, đổi mã, mã chỉ duy nhất trong nguồn | Mất mapping, cấp lại khi chạy lại, sai phiên bản liên kết |

**Cần cả hai khi có lịch sử:** khóa nghiệp vụ bền vững xác định *đây là cửa hàng nào*; `store_sk` của dimension xác định *đây là thông tin cửa hàng ở phiên bản thời gian nào*.

## 4. Các loại khóa liên quan trong mô hình BI

Ngoài natural/surrogate key, cần hiểu vai trò của từng trường:

| Thuật ngữ | Vai trò | Ví dụ |
|---|---|---|
| **Primary key** | Ràng buộc định danh duy nhất mỗi dòng của bảng | `dim_store_history.store_sk` |
| **Candidate key** | Một trong các bộ thuộc tính đủ điều kiện duy nhất | (`source_system`, `source_order_id`) trong bảng đơn hiện hành |
| **Composite key** | Khóa từ hai hay nhiều cột | (`source_system`, `source_order_id`, `source_line_id`) |
| **Foreign key** | Liên kết tới bảng khác theo khóa được chọn | `fact_sales_line.store_sk → dim_store_history.store_sk` |
| **Durable entity key** | Nhận dạng một thực thể qua nhiều phiên bản | `store_id = ST-001` |
| **Row/version surrogate key** | Nhận dạng **một dòng/phiên bản** cụ thể | `store_sk = 501` và `502` là hai phiên bản của ST-001 |
| **Degenerate dimension** | Mã nghiệp vụ hữu ích để lọc/truy vết nhưng không cần bảng dimension riêng | Số đơn đã chuẩn hóa trên dòng fact |
| **Idempotency key** | Dùng nhận biết cùng một sự kiện/bản ghi khi dữ liệu được gửi lại | (`source_system`, `source_event_id`) |

Các tên gọi có thể khác giữa công cụ/đội ngũ. Điều cần thống nhất là **khóa nào xác định thực thể, khóa nào xác định dòng dữ liệu và khóa nào xác định phiên bản**. Khóa dùng để nạp chống trùng không nhất thiết là khóa dùng để phân tích lịch sử.

Ví dụ hai lần hoàn của cùng một đơn phải có **hai `refund_id`**, dù cùng `order_id`. Nếu chỉ dùng `order_id` làm khóa idempotency của hoàn tiền, lần hoàn thứ hai có thể bị xóa nhầm.

## 5. Khung lựa chọn khóa phù hợp

Đối với mỗi thực thể/bảng, trả lời lần lượt:

1. **Grain:** một dòng đại diện một đơn, một dòng hàng, một sự kiện hay một phiên bản?
2. **Khóa từ nguồn:** có trường/cặp trường nào được nguồn cam kết không trùng, không rỗng và không tái sử dụng?
3. **Phạm vi:** khóa duy nhất trong hệ thống, tổ chức, cửa hàng, năm tài chính hay toàn bộ công ty?
4. **Đổi mã:** nghiệp vụ có thể đổi tên/mã hoặc ghép/tách thực thể sau này không?
5. **Nhiều nguồn:** hai ID từ các nguồn khác nhau có thể trùng? Có cách xác minh cùng một thực thể?
6. **Lịch sử:** cần xem “theo cơ cấu tại thời điểm phát sinh” hay “theo cơ cấu hiện tại”?
7. **Hiệu năng và bảo mật:** khóa có dài, chứa dữ liệu cá nhân hoặc khó sử dụng qua các nền tảng không?
8. **Khôi phục:** chạy lại một batch có tái dùng đúng khóa cũ không, kể cả khi thứ tự đọc thay đổi?

| Tình huống | Lựa chọn khuyến nghị | Lý do |
|---|---|---|
| Bảng danh mục nhỏ, mã nghiệp vụ ổn định và duy nhất toàn tổ chức | Có thể dùng trực tiếp mã nghiệp vụ trong bảng hiện hành | Dễ hiểu, ít lớp ánh xạ |
| Bảng tích hợp cùng loại thực thể từ nhiều hệ thống | Dùng khóa nguồn có namespace; ánh xạ sang định danh thực thể chuẩn | Ngăn va chạm ID, xác nhận cùng thực thể |
| Dimension có lịch sử SCD Type 2 | Dùng `_sk` riêng cho từng phiên bản; giữ `business_key` bền vững | Fact gắn đúng thuộc tính tại thời điểm |
| Bảng fact từ nhiều nguồn | Khóa nghiệp vụ/sự kiện nguồn để dedupe; khóa fact thay thế nếu cần kỹ thuật | Ngăn nạp trùng và hỗ trợ liên kết |
| Thực thể không có ID đáng tin | Cần làm rõ quy tắc nhận dạng với chủ dữ liệu trước khi hợp nhất | Sinh UUID mới không giải quyết trùng thực thể |
| Khóa chứa email/số điện thoại | Chọn định danh thay thế và mapping bảo vệ riêng | Giá trị có thể đổi, không duy nhất, mang dữ liệu cá nhân |

Không có quy tắc “mọi bảng đều phải dùng surrogate key” hoặc “business key là đủ cho mọi trường hợp”. Quyết định phải gắn với **yêu cầu báo cáo và khả năng thay đổi dữ liệu**.

## 6. Thiết kế định danh cho dữ liệu đa hệ thống

Giả sử POS và WEB đều phát sinh đơn mã `000175`:

| source_system | source_order_id | Ý nghĩa |
|---|---|---|
| `POS` | `000175` | Đơn POS thứ 175 trong phạm vi mã của POS |
| `WEB` | `000175` | Đơn website thứ 175 trong phạm vi mã của WEB |

Hai hàng có khóa ghép khác nhau: (`POS`, `000175`) và (`WEB`, `000175`). Nếu bỏ `source_system` rồi `JOIN` hoặc `GROUP BY` theo `source_order_id`, có thể gộp hai đơn không liên quan.

### 6.1. Bảng ánh xạ định danh (*identity crosswalk*)

Một bảng ánh xạ có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| `source_system` | Tên nguồn trong danh mục đã duyệt |
| `source_entity_type` | Loại thực thể: store, customer, order... |
| `source_entity_id` | Mã nguồn ở dạng giữ nguyên, thường là Text |
| `canonical_entity_id` | Mã thực thể thống nhất ở lớp dữ liệu BI |
| `valid_from` / `valid_to` | Khoảng hiệu lực ánh xạ, nếu mã có thể tái sử dụng/đổi |
| `match_method` | Phương pháp xác nhận: master chính thức, khóa chung, duyệt thủ công... |
| `evidence_ref` / `approved_by` | Dấu vết xác nhận và người phê duyệt |
| `mapping_version` / `updated_at_utc` | Phiên bản và thời gian thay đổi |

**Khóa của crosswalk** phải xác định phạm vi nguồn và thời gian; nếu cùng mã có thể được tái sử dụng, cần các khoảng hiệu lực **không chồng lấn** trong cùng một nguồn. Chỉ khi xác minh hai mã nguồn cùng thực thể mới ánh xạ chúng về cùng một `canonical_entity_id`.

### 6.2. Trường hợp khách hàng và kiểm soát ghép danh tính

Khách mua trực tiếp có mã `C-19` trên POS, người đăng ký website có mã `U-84` trên WEB. Hai mã **có thể** cùng một người, nhưng không thể kết luận chỉ vì họ có tên giống nhau. Email hoặc số điện thoại cũng có thể được chia sẻ, sửa, tái cấp hoặc thiếu.

Quy trình định danh khách hàng cần có **căn cứ, quy tắc xác suất/sai lệch nếu dùng thuật toán, kiểm tra trường hợp không chắc chắn, quyền sử dụng dữ liệu và lịch sử quyết định**. Với kết quả chưa chắc, ưu tiên giữ hai hồ sơ hoặc chuyển xử lý ngoại lệ theo chính sách, thay vì âm thầm gộp rồi làm sai số khách hàng duy nhất (*distinct customers*).

Việc tạo một `customer_sk` mới cho từng dòng không giải quyết bài toán “hai hồ sơ có cùng người thật không”; đó là **identity resolution**, khác với việc cấp khóa kỹ thuật.

### 6.3. Cảnh báo với hash ID và UUID

- UUID có thể cấp khóa kỹ thuật không phụ thuộc thứ tự tăng số, nhưng **UUID mới mỗi lần nạp** sẽ làm mất tính idempotent nếu không lưu mapping ổn định.
- Hash của khóa nguồn có thể giúp tái tạo định danh một cách tất định, nhưng cần quy ước **namespace, chuẩn hóa, ký tự phân cách, encoding, thuật toán, quản lý va chạm**. Hash không tự bảo đảm hai ID khác nguồn là cùng thực thể.
- Hash trực tiếp dữ liệu cá nhân **không mặc nhiên làm dữ liệu ẩn danh**; cần chính sách bảo vệ, phân quyền và đánh giá khả năng liên kết/ngược danh tính.
- Khóa tăng số `IDENTITY`/`SEQUENCE` trong database rất tiện làm surrogate key, nhưng phải **tra mapping hiện hữu trước khi cấp** và không suy ra nó ổn định qua bản sao dữ liệu không đồng bộ.

## 7. Khóa thay thế và lịch sử dimension SCD Type 2

**Slowly Changing Dimension Type 2 (SCD2)** lưu **nhiều phiên bản của cùng thực thể** khi thuộc tính cần lưu lịch sử thay đổi, ví dụ cửa hàng đổi vùng, nhân viên đổi phòng hoặc sản phẩm đổi nhóm ngành hàng.

Giả sử cửa hàng `ST-001` chuyển từ **Vùng Bắc** sang **Vùng Nam** có hiệu lực từ **01/07/2026**. Dimension có thể là:

| store_sk | store_id | store_name | region_code | valid_from | valid_to | is_current |
|---:|---|---|---|---|---|---|
| 501 | `ST-001` | Cửa hàng 1 | `NORTH` | 2026-01-01 | 2026-07-01 | false |
| 502 | `ST-001` | Cửa hàng 1 | `SOUTH` | 2026-07-01 | NULL | true |
| 503 | `ST-002` | Cửa hàng 2 | `NORTH` | 2026-01-01 | NULL | true |

Quy ước khoảng hiệu lực **[`valid_from`, `valid_to`)**: bao gồm ngày bắt đầu, **không bao gồm ngày kết thúc**. Như vậy giao dịch 30/06 dùng `store_sk=501` và giao dịch 01/07 dùng `store_sk=502`. Ngày hết hiệu lực dùng `NULL` cho phiên bản hiện hành. Nếu dùng timestamp thay ngày, phải quy định timezone và so khớp bằng thời điểm tương ứng.

**Ba thuộc tính cần giữ đồng thời:**

1. `store_id` không đổi khi đây vẫn là **cùng cửa hàng**.
2. `store_sk` **đổi** khi tạo phiên bản SCD2 mới.
3. Khoảng hiệu lực cho **cùng một store_id không được chồng lấn**, và phải có cách xử lý khoảng trống nếu lịch sử cần phủ toàn bộ giai đoạn hoạt động.

### 7.1. Fact phải nối vào đúng phiên bản

Giả sử các dòng bán hoàn tất đã được kiểm tra:

| sale_id | business_date | store_id | net_sales_amount_vnd |
|---|---|---|---:|
| `POS/T-1001` | 2026-06-30 | `ST-001` | 1.200.000 |
| `POS/T-1002` | 2026-07-02 | `ST-001` | 700.000 |
| `WEB/T-1001` | 2026-07-02 | `ST-002` | 500.000 |

Khi dùng quy tắc “vùng tại thời điểm bán”, fact tham chiếu các khóa phiên bản:

| sale_id | store_sk | region_code của phiên bản | net_sales_amount_vnd |
|---|---:|---|---:|
| `POS/T-1001` | 501 | `NORTH` | 1.200.000 |
| `POS/T-1002` | 502 | `SOUTH` | 700.000 |
| `WEB/T-1001` | 503 | `NORTH` | 500.000 |

**Doanh thu theo vùng lịch sử**: Bắc = **1.700.000 VND**, Nam = **700.000 VND**; tổng = **2.400.000 VND**.

Nếu lãnh đạo muốn xem **theo vùng hiện hành** ở thời điểm sau 01/07, có thể ánh xạ `store_id` của tất cả fact tới phiên bản hiện hành của cửa hàng: Bắc = **500.000 VND**, Nam = **1.900.000 VND**. Hai cách xem có cùng tổng 2.400.000 VND nhưng trả lời hai câu hỏi khác nhau. Phải ghi rõ nhãn, mô hình và từ điển KPI; không tự thay vùng lịch sử bằng vùng hiện hành mà không thông báo.

### 7.2. Ví dụ truy vấn chọn đúng store_sk

Đây là SQL minh họa, cú pháp ngày và ràng buộc có thể cần chỉnh cho hệ quản trị dữ liệu:

```sql
-- Staging có một dòng cho mỗi sự kiện bán duy nhất.
-- dim_store_history lưu khoảng [valid_from, valid_to).
SELECT
    s.source_system,
    s.source_sale_id,
    s.business_date,
    d.store_sk,
    s.net_sales_amount_vnd
FROM stg_sales_deduplicated AS s
LEFT JOIN dim_store_history AS d
    ON s.store_id = d.store_id
   AND s.business_date >= d.valid_from
   AND (d.valid_to IS NULL OR s.business_date < d.valid_to);
```

Sau `JOIN`, bắt buộc kiểm tra **mỗi dòng fact khớp đúng một phiên bản dimension**:

- Khớp **0 dòng**: mapping thiếu, khoảng hiệu lực bị hở hoặc giao dịch có ngày chưa đúng.
- Khớp **1 dòng**: hợp lệ nếu khóa, thời điểm và quyền sử dụng đã được xác nhận.
- Khớp **nhiều hơn 1 dòng**: khoảng hiệu lực chồng lấn hoặc bảng dimension có dữ liệu trùng; **không chọn bản đầu tiên tùy ý**.

`LEFT JOIN` giữ sự kiện khi thiếu dimension để đưa ngoại lệ vào kiểm tra. Không được lấy tổng tiền sau phép nối nhiều–nhiều mà chưa kiểm soát cardinality; một fact 700.000 VND ghép hai phiên bản sẽ bị nhân lên 1.400.000 VND.

## 8. Xây ràng buộc và kiểm tra khóa bằng SQL

### 8.1. Định nghĩa bảng dimension lịch sử

Ví dụ mang tính thiết kế (kiểu `IDENTITY`/`GENERATED AS IDENTITY` và cú pháp có thể khác giữa SQL Server, PostgreSQL, BigQuery, Snowflake...):

```sql
CREATE TABLE dim_store_history (
    store_sk        BIGINT PRIMARY KEY,
    store_id        VARCHAR(40) NOT NULL,
    store_name      VARCHAR(200) NOT NULL,
    region_code     VARCHAR(30) NOT NULL,
    valid_from      DATE NOT NULL,
    valid_to        DATE,
    is_current      BOOLEAN NOT NULL,
    CONSTRAINT uq_store_version
        UNIQUE (store_id, valid_from),
    CONSTRAINT ck_store_dates
        CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

`store_sk` sẽ do cơ chế cấp khóa của pipeline/database quản lý. Ràng buộc `UNIQUE(store_id, valid_from)` và kiểm tra ngày **chưa đủ để ngăn khoảng hiệu lực chồng lấn**; phải có phép kiểm riêng, hoặc constraint khoảng thời gian nếu hệ quản trị hỗ trợ.

### 8.2. Tìm phiên bản SCD2 chồng lấn

```sql
SELECT
    a.store_id,
    a.store_sk AS version_a,
    b.store_sk AS version_b
FROM dim_store_history AS a
JOIN dim_store_history AS b
    ON a.store_id = b.store_id
   AND a.store_sk < b.store_sk
   AND a.valid_from < COALESCE(b.valid_to, DATE '9999-12-31')
   AND b.valid_from < COALESCE(a.valid_to, DATE '9999-12-31');
```

Kết quả kỳ vọng là **0 dòng**. Quy tắc kiểm này giả định hai phiên bản có cùng kiểu ngày và khoảng nửa mở; cần bảo đảm `valid_from` không vượt giới hạn sentinel được chọn. Với hệ dùng timestamp, xử lý mốc thời gian tương ứng.

### 8.3. Tìm khóa nguồn trùng và mã dimension không xác định

```sql
-- Trong bảng một dòng cho mỗi đơn hiện hành:
SELECT
    source_system,
    source_order_id,
    COUNT(*) AS record_count
FROM order_current
GROUP BY source_system, source_order_id
HAVING COUNT(*) > 1;

-- Trong staging fact cần ghép đúng một phiên bản cửa hàng:
SELECT
    s.source_system, s.source_sale_id, s.store_id,
    s.business_date, COUNT(d.store_sk) AS matched_versions
FROM stg_sales_deduplicated AS s
LEFT JOIN dim_store_history AS d
    ON s.store_id = d.store_id
   AND s.business_date >= d.valid_from
   AND (d.valid_to IS NULL OR s.business_date < d.valid_to)
GROUP BY
    s.source_system, s.source_sale_id, s.store_id, s.business_date
HAVING COUNT(d.store_sk) <> 1;
```

Đoạn cuối giả định (`source_system`, `source_sale_id`) là **khóa duy nhất của staging đã dedupe**. Nếu source ID có thể lặp trong kỳ/cửa hàng hoặc bảng là dòng đơn thay vì sự kiện bán, phải thay bằng khóa grain thực tế. **Phải so sánh cả tổng tiền và số dòng trước/sau join**, vì kết quả `COUNT` sẽ sai nếu khóa fact đã trùng ngay ở staging.

### 8.4. Kiểm tra sự ổn định của ánh xạ

Trong crosswalk, cần kiểm:

1. Mỗi khóa nguồn tại **một thời điểm** chỉ trỏ tới **một** thực thể chuẩn nếu quy tắc mapping là một–một.
2. Nguồn ID rỗng/không hợp lệ không được tự hợp nhất thành một thực thể.
3. Mỗi lần sửa mapping có người duyệt và khoảng hiệu lực, tránh “hồi tố” nhầm.
4. Có danh sách các source ID **chưa ánh xạ**, số giao dịch và giá trị tiền bị ảnh hưởng.
5. Sau khi cập nhật mapping, kiểm thử lại các fact/measure thuộc phạm vi thời gian liên quan.

Không nên chạy “remove duplicates” trên một cột khóa nguồn đơn lẻ nếu chưa biết grain, namespace và quy tắc phiên bản.

## 9. Khóa của fact và idempotency khi nạp dữ liệu

Dimension và fact có nhu cầu định danh hơi khác nhau. Fact thường cần xác định **một sự kiện kinh doanh duy nhất** ngay cả khi API trả lại hoặc job chạy lại nhiều lần.

Ví dụ dòng bán:

| source_system | source_order_id | source_line_id | net_amount_vnd | Ghi chú |
|---|---|---|---:|---|
| POS | `000175` | `1` | 800.000 | Bản đầu |
| POS | `000175` | `2` | 350.000 | Dòng hàng khác, hợp lệ |
| POS | `000175` | `1` | 800.000 | Bản gửi lại giống bản đầu |
| WEB | `000175` | `1` | 600.000 | Đơn khác nguồn, hợp lệ |

Khóa nghiệp vụ của dòng bán là (`source_system`, `source_order_id`, `source_line_id`). Sau khi xác minh dòng thứ ba là retry của dòng thứ nhất, tập sự kiện bán **hợp lệ có ba dòng** và tổng = **1.750.000 VND**. Nếu dedupe chỉ theo `source_order_id`, sẽ xóa nhầm dòng hàng thứ hai và đơn WEB; nếu không dedupe, tổng sai lên **2.550.000 VND**.

### Quy tắc thiết kế cho lần nạp an toàn

- **Khóa idempotency:** nhận diện cùng bản ghi/sự kiện của cùng nguồn; với sự kiện sửa cần thêm version hoặc mốc cập nhật đáng tin.
- **Khóa tự nhiên của fact:** phản ánh grain; có thể là khóa ghép nếu nguồn không cấp ID toàn cục.
- **Khóa kỹ thuật của fact (nếu có):** hỗ trợ quản lý nội bộ; phải giữ ánh xạ để lần chạy lại không tạo thêm dòng nghiệp vụ.
- **Dòng sửa nguồn:** không xem mọi bản ghi cùng khóa là “trùng bỏ đi”; cần chọn bản hiện hành theo version hoặc lưu lịch sử sự kiện theo hợp đồng.
- **Dòng xóa/hủy:** cần quy tắc delete/tombstone/cập nhật trạng thái, đặc biệt khi nạp tăng dần.
- **Giới hạn giao dịch:** chỉ công bố phiên dữ liệu sau khi dedupe, nối dimension và đối soát đạt.

**Không dùng khóa thay thế mới được cấp để dedupe đầu vào**: hai lần gửi cùng sự kiện có thể nhận hai `fact_sk` khác nhau. Dedupe phải dựa vào **định danh nguồn bền vững và phiên bản/sự kiện**.

## 10. Thay đổi mã nguồn, gộp/tách và dữ liệu đến muộn

### 10.1. Đổi mã nhưng không đổi thực thể

Cửa hàng `ST-001` đổi mã từ `CN01` sang `HN01` ở POS từ 01/08/2026. Nếu vẫn là cùng cửa hàng theo chủ nghiệp vụ, crosswalk có thể ánh xạ cả hai mã về `ST-001` theo khoảng hiệu lực. Không tự tạo cửa hàng mới chỉ vì tên/mã nguồn thay đổi.

Trường hợp một mã cũ được **cấp lại cho cửa hàng khác**, phải dùng lịch sử hiệu lực và bằng chứng; không áp dụng mapping hiện tại cho tất cả giao dịch lịch sử. Nếu nguồn không có ngày hiệu lực đáng tin, cần điều tra thay vì tự gán.

### 10.2. Gộp hoặc tách thực thể

Hai cửa hàng `ST-010` và `ST-011` gộp thành một cửa hàng mới `ST-020` có thể là quan hệ **nhiều–một theo thời gian**. Tùy nghiệp vụ, có thể giữ khóa cũ cho giao dịch trước ngày gộp và tạo khóa mới từ ngày hiệu lực. Báo cáo “theo cơ cấu hiện tại” có thể cần **bảng bridge/quan hệ tái tổ chức** để gộp lịch sử theo quyết định đã duyệt.

Không nên ghi đè mọi dòng lịch sử bằng `ST-020` nếu người dùng còn cần báo cáo theo từng cửa hàng tại thời điểm phát sinh. Với tách thực thể, cần quy tắc phân bổ các fact lịch sử; nếu không có bằng chứng phân bổ, không tự chia đều doanh thu.

### 10.3. Dimension đến muộn (*late-arriving dimension*)

Fact đến trước thông tin cửa hàng hoặc khách hàng. Có ba lựa chọn thực tế:

1. **Quarantine fact:** giữ ở staging, chờ mapping khi yêu cầu tính chính xác/đối soát là bắt buộc.
2. **Dùng thành viên “unknown” có kiểm soát:** tạo trạng thái chưa xác định để giữ số tổng, đồng thời theo dõi số dòng/giá trị không được phân loại; chỉ áp dụng nếu chủ KPI duyệt.
3. **Tạo thành viên suy diễn (*inferred member*):** nếu khóa thực thể được xác minh nhưng chưa có thuộc tính, tạo dimension tạm cho **đúng thực thể đó**, rồi bổ sung thuộc tính khi đến. Phải bảo đảm không tạo nhiều thực thể tạm cho cùng khóa nguồn.

Không tự gán mọi giao dịch thiếu mã sang một cửa hàng đang hoạt động. Dùng `store_sk = -1` cho các sự kiện chưa biết (nếu doanh nghiệp quy ước) không giải quyết vấn đề phân quyền, doanh thu theo cửa hàng hay lịch sử; cần chính sách đối soát và cập nhật fact khi mapping được xác nhận.

### 10.4. Fact đến muộn hoặc có điều chỉnh kỳ cũ

Một đơn ngày 30/06 có thể chỉ được nạp ngày 03/07. Khi cần “vùng tại thời điểm bán”, fact phải nối tới **phiên bản cửa hàng có hiệu lực ngày 30/06**, không phải phiên bản ngày nạp 03/07. Pipeline cần giữ `business_date/event_at`, `source_updated_at` và `ingested_at` khác nhau.

Khi sửa crosswalk hay SCD2 hồi tố, cần xác định **những fact cũ phải được tra khóa lại**, tính lại measure, đối soát và ghi thông báo cho các báo cáo đã phát hành. Tùy nhu cầu kiểm toán, cần phân biệt **hiệu lực nghiệp vụ** và **thời điểm hệ thống biết/ghi nhận thông tin** (*bitemporal*), thay vì sửa mất dấu các phiên bản công bố trước đó.

## 11. Ví dụ thực hành có số liệu: hợp nhất POS, WEB và lịch sử cửa hàng

Giả sử một chuỗi bán lẻ có hai cửa hàng và báo cáo doanh thu bán hoàn tất theo **vùng tại thời điểm phát sinh**. Tất cả số tiền dưới đây đều là **VND chưa VAT, đã trừ giảm giá, không có hoàn tiền**. Mọi dữ liệu chỉ phục vụ học tập.

**Crosswalk cửa hàng đã xác nhận:**

| source_system | source_store_code | store_id chuẩn |
|---|---|---|
| POS | `A001` | `ST-001` |
| ERP | `BH-01` | `ST-001` |
| POS | `A002` | `ST-002` |
| WEB | `S-02` | `ST-002` |

**Dimension SCD2** sử dụng các phiên bản:

| store_sk | store_id | Vùng | Bắt đầu hiệu lực | Kết thúc hiệu lực (không bao gồm) |
|---:|---|---|---|---|
| 501 | `ST-001` | Bắc | 2026-01-01 | 2026-07-01 |
| 502 | `ST-001` | Nam | 2026-07-01 | Hiện hành |
| 503 | `ST-002` | Bắc | 2026-01-01 | Hiện hành |

**Raw được gửi đến:**

| Dòng raw | Nguồn | sale_id nguồn | Ngày bán | store_code | net_sales_amount_vnd | Ghi chú |
|---:|---|---|---|---|---:|---|
| 1 | POS | `T-1001` | 2026-06-30 | `A001` | 1.200.000 | Bản hợp lệ |
| 2 | POS | `T-1002` | 2026-07-02 | `A001` | 700.000 | Bản hợp lệ |
| 3 | WEB | `T-1001` | 2026-07-02 | `S-02` | 500.000 | Mã đơn trùng chuỗi với POS nhưng khác nguồn |
| 4 | POS | `T-1003` | 2026-07-02 | `A099` | 200.000 | Mã cửa hàng chưa có mapping |
| 5 | POS | `T-1002` | 2026-07-02 | `A001` | 700.000 | Bản gửi lại **giống hệt** dòng 2 |

### 11.1. Khử bản gửi lại đúng phạm vi

- Không gộp dòng 1 và 3: cùng `T-1001` nhưng `source_system` khác.
- Dòng 5 là bản gửi lại của dòng 2 theo bằng chứng nguồn; **không tính hai lần**.
- Dòng 4 có mã `A099` chưa được xác minh, phải chuyển **quarantine** cho tới khi mapping chính thức được xác nhận.

Kiểm đếm: **5 dòng raw = 3 dòng duy nhất đã chấp nhận + 1 dòng duy nhất quarantine + 1 dòng retry**. Tổng raw nếu cộng ngây thơ: `1.200.000 + 700.000 + 500.000 + 200.000 + 700.000 = 3.300.000 VND`. Sau khử retry, tổng nguồn duy nhất là **2.600.000 VND**; phần được chấp nhận là **2.400.000 VND**; phần chưa phân loại do mapping là **200.000 VND**.

### 11.2. Gắn dimension theo đúng ngày

| Dòng được chấp nhận | store_id | Ngày bán | store_sk | Vùng lịch sử | Tiền (VND) |
|---|---|---|---:|---|---:|
| POS / T-1001 | `ST-001` | 2026-06-30 | 501 | Bắc | 1.200.000 |
| POS / T-1002 | `ST-001` | 2026-07-02 | 502 | Nam | 700.000 |
| WEB / T-1001 | `ST-002` | 2026-07-02 | 503 | Bắc | 500.000 |
| **Tổng đã chấp nhận** | | | | | **2.400.000** |

Theo vùng **lịch sử**, Bắc **1.700.000** và Nam **700.000 VND**. Theo cơ cấu vùng **hiện tại**, Bắc **500.000** và Nam **1.900.000 VND**. Hai tổng đều bằng **2.400.000 VND** đối với **phần đã chấp nhận**.

**Không công bố 2.400.000 VND là tổng doanh thu đầy đủ** cho tất cả giao dịch nguồn khi còn dòng `A099` trị giá 200.000 VND chưa biết thuộc cửa hàng nào. Dashboard nên hiển thị trạng thái **chưa đủ dữ liệu/ngoại lệ chưa ánh xạ**, hoặc chỉ trình bày số đã đối soát với nhãn giới hạn và quy trình chặn theo mức trọng yếu được duyệt.

### 11.3. Cách kiểm chứng phép nối

Nhóm cần xác nhận đồng thời:

- Ba dòng được chấp nhận khớp **đúng một** `store_sk` mỗi dòng.
- Tổng tiền trước và sau nối dimension là **2.400.000 VND**, không tăng vì join nhiều phiên bản.
- Tổng theo vùng lịch sử là **1.700.000 + 700.000 = 2.400.000**.
- Dòng 4 còn trong quarantine với `source_system`, `sale_id`, `source_store_code`, `batch_id` và nguyên nhân.
- Sau khi mapping `A099` được duyệt, chạy lại an toàn; không sinh thêm dòng retry hoặc thay khóa các fact đã đúng một cách tùy tiện.

## 12. Thiết kế thao tác cập nhật và bảng ánh xạ an toàn

Một luồng nạp dữ liệu có thể được tổ chức:

```mermaid
flowchart TD
    A[POS / WEB / ERP / CRM] --> B[Raw: giữ ID nguồn, batch, timestamp]
    B --> C[Chuẩn hóa kiểu và khóa theo grain]
    C --> D{Khóa nguồn hợp lệ, duy nhất?}
    D -->|Không| X[Quarantine / điều tra trùng]
    D -->|Có| E[Tra crosswalk có ngày hiệu lực]
    E --> F{Đã xác minh thực thể?}
    F -->|Không| Y[Quarantine hoặc unknown có kiểm soát]
    F -->|Có| G[Tra dimension theo thời điểm nghiệp vụ]
    G --> H{Khớp đúng một phiên bản?}
    H -->|Không| Z[Kiểm tra thiếu/chồng lấn SCD2]
    H -->|Có| I[Upsert fact không nhân bản ghi]
    I --> J[Đối soát số dòng, tiền, phân quyền]
    J --> K{Đạt cổng công bố?}
    K -->|Có| L[Semantic KPI và dashboard]
    K -->|Không| M[Dừng công bố, báo ngoại lệ]
```

Để vận hành được, nên có **hai nhóm bảng khác nhau**:

1. **Bảng nhận diện:** crosswalk `source_system + source_id → canonical_id` và dimension có phiên bản SCD2. Bảng này quản lý việc *ai/là thực thể nào*.
2. **Bảng giao dịch:** fact được nạp theo ID sự kiện/dòng nguồn, tham chiếu đúng `_sk` đã xác minh. Bảng này quản lý *sự kiện nào đã xảy ra*, không dùng khóa dimension để nhận diện trùng sự kiện.

Việc cấp `store_sk` hoặc `fact_sk` phải dựa trên cơ chế cấp khóa **ổn định trong hệ thống đích**, với ràng buộc/kiểm tra duy nhất và xử lý đồng thời phù hợp. Quy trình cập nhật mapping/SCD2 nên ở trong giao dịch có kiểm soát khi nền tảng hỗ trợ; không để hai job cùng cấp hai mã chuẩn cho cùng một thực thể.

### Quy tắc nghiệm thu cho một pipeline định danh

| Kiểm tra | Kết quả mong muốn |
|---|---|
| Dedupe đầu vào đúng grain/namespace | Retry không làm tăng số giao dịch duy nhất hoặc tổng tiền |
| Tính duy nhất khóa nguồn | Mỗi ID nguồn có một định nghĩa và phạm vi; các bản sửa được nhận biết theo version |
| Tính duy nhất mapping | Không có một mã nguồn trỏ đến hai canonical ID cùng thời điểm nếu quy tắc là một–một |
| Lịch sử dimension | Không có khoảng hiệu lực chồng lấn trong cùng một thực thể |
| Tính tham chiếu fact–dimension | Mỗi fact cần phân loại khớp **đúng một** phiên bản |
| Đối soát | Tổng tiền/trọng số KPI trước và sau nối khớp theo cùng kỳ, tiền tệ và trạng thái |
| Khả năng chạy lại | Cùng dữ liệu sau rerun không cấp lại ID hay nhân số |
| Độ minh bạch | Có danh sách chưa ánh xạ, giá trị bị ảnh hưởng và người chịu trách nhiệm |

## 13. Áp dụng khóa trong Excel, Power BI, Tableau và Looker

| Công cụ | Cách triển khai | Điểm cần tránh |
|---|---|---|
| **Excel / Power Query** | Đặt mã nguồn kiểu **Text** để giữ `000175`; dùng bảng crosswalk được quản lý; kiểm tra trùng khóa trước merge | Excel tự ép mã thành số; merge theo tên hoặc nối vào nhiều phiên bản |
| **Power BI** | Kết nối fact tới dimension bằng `_sk` cùng kiểu; kiểm tra tính duy nhất ở phía dimension và hướng lọc; measure trên mô hình star schema | Quan hệ many-to-many ngoài chủ đích; dùng ID nguồn không đủ namespace; gán vùng hiện hành cho báo cáo lịch sử |
| **Tableau** | Sử dụng nguồn chuẩn có grain/khóa rõ; kiểm tra relationship/join và mức chi tiết của measure; so sánh tổng trước/sau join | Nối fact với dimension SCD2 chỉ theo business key, tạo nhiều dòng |
| **Looker** | Khai báo khóa chính/`primary_key` theo grain được bảo đảm, xác định quan hệ join và measure từ mô hình chuẩn; kiểm tra Explore | Khai báo khóa không thật sự duy nhất làm sai kết quả hoặc che nhân dòng |

**Một giao diện hiển thị tên cửa hàng không có nghĩa mô hình nên nối bằng tên.** Có thể hiển thị “Cửa hàng 1” cho người dùng nhưng các phép nối dùng `store_sk` hoặc `store_id` theo thiết kế đã duyệt. Tránh đưa khóa kỹ thuật không có ý nghĩa nghiệp vụ vào báo cáo cuối nếu người dùng chỉ cần nhãn/cửa hàng.

Khi nhiều dashboard hoặc tệp Excel dùng cùng KPI, nên công bố **lớp semantic hoặc bảng dữ liệu chuẩn** để tất cả sử dụng cùng định nghĩa khóa và quy tắc vùng theo thời điểm, thay vì mỗi công cụ tự giải quyết ID và tự chọn phiên bản dimension.

## 14. Quản trị định danh, phân quyền và thay đổi theo thời gian

Một quy tắc định danh không nên sống trong ghi chú riêng của người phát triển. Cần có **hợp đồng dữ liệu/từ điển** cho mỗi thực thể:

| Thành phần | Nội dung cần công bố |
|---|---|
| Tên thực thể và grain | Cửa hàng hiện hành, lịch sử cửa hàng, dòng đơn, sự kiện hoàn... |
| Natural/business key | Trường nguồn, namespace, phạm vi duy nhất, cách xử lý rỗng và tái sử dụng |
| Surrogate key | Cơ chế cấp, phạm vi ổn định, mã phiên bản và cách dùng trong fact |
| Mapping | Nguồn nào ánh xạ tới định danh chuẩn, người duyệt và bằng chứng |
| Hiệu lực thời gian | `valid_from`/`valid_to`, timezone, quy tắc ranh giới |
| Quy tắc lịch sử | SCD1 hay SCD2 cho mỗi thuộc tính, xử lý sửa hồi tố |
| Chất lượng | Unique, referential integrity, overlap, unmapped rate, đối soát |
| Quyền truy cập | Ai xem/sửa crosswalk, ai xem thuộc tính nhận diện cá nhân |
| Quản trị thay đổi | Ai phê duyệt merge/split, ngày hiệu lực, log và kế hoạch cập nhật fact |

Không phải thuộc tính nào cũng cần SCD2. Nếu sửa lỗi chính tả tên hiển thị và doanh nghiệp không cần lịch sử tên, có thể cập nhật kiểu SCD1 theo phê duyệt. Nếu đổi vùng ảnh hưởng báo cáo theo kỳ, thường cần lưu lịch sử. Chọn theo **câu hỏi kinh doanh và nghĩa KPI**, không theo thói quen công nghệ.

### Khi nào cần rà soát lại toàn bộ quy tắc?

- Nguồn bắt đầu tái sử dụng mã hoặc thay năm tài chính/định dạng.
- Thêm CRM, ERP, POS hoặc kênh WEB mới có namespace khác.
- Cửa hàng được gộp/tách/chuyển vùng; tổ chức đổi định nghĩa thực thể.
- Khách hàng cần hợp nhất giữa kênh, phát sinh yêu cầu quyền riêng tư.
- Tần suất xuất hiện mã chưa ánh xạ/trùng tăng cao hoặc báo cáo bị nhân số.
- KPI chuyển từ “theo hiện tại” sang “theo thời điểm phát sinh” hay ngược lại.

Mỗi thay đổi phải có **ngày hiệu lực, tác động tới bảng/measure/dashboard, bộ kiểm thử hồi quy, người phê duyệt và cách giải thích số lịch sử**. Không âm thầm cập nhật crosswalk rồi để báo cáo kỳ trước thay đổi mà không có dấu vết.

## 15. Bài thực hành: chọn khóa, khử trùng và báo cáo vùng

**Tình huống độc lập:** Công ty giả định có hai điểm bán. Mã `ST-101` là định danh chuẩn của Điểm bán A; mã POS `C1` và mã ERP `E1` đã được chủ nguồn xác nhận cùng là `ST-101`. Điểm bán B có mã chuẩn `ST-102`; mã WEB của nó là `W2`. Đây là toàn bộ mapping hiện có; `C9` chưa được xác minh.

Dimension lịch sử:

| store_sk | store_id | Vùng | valid_from | valid_to |
|---:|---|---|---|---|
| 601 | `ST-101` | `A` | 2026-01-01 | 2026-09-01 |
| 602 | `ST-101` | `B` | 2026-09-01 | NULL |
| 603 | `ST-102` | `A` | 2026-01-01 | NULL |

Quy ước hiệu lực là **[`valid_from`, `valid_to`)** theo ngày kinh doanh. Bảng bán đầu vào có grain **một sự kiện bán hoàn tất**, số tiền **VND chưa VAT, đã trừ giảm giá, không có hoàn tiền**:

| Raw | Nguồn | sale_id | Ngày bán | Mã cửa hàng nguồn | net_sales_amount_vnd | Ghi chú |
|---:|---|---|---|---|---:|---|
| 1 | POS | `0009` | 2026-08-31 | `C1` | 900.000 | Hợp lệ |
| 2 | WEB | `0009` | 2026-09-01 | `W2` | 400.000 | Hợp lệ, cùng chuỗi sale_id với POS |
| 3 | POS | `0010` | 2026-09-02 | `C1` | 600.000 | Hợp lệ |
| 4 | POS | `0010` | 2026-09-02 | `C1` | 600.000 | Retry **giống hệt** dòng 3 |
| 5 | POS | `0011` | 2026-09-02 | `C9` | 100.000 | Mã cửa hàng chưa có mapping |

**Nhiệm vụ:**

1. Xác định khóa nghiệp vụ để chống nạp trùng các sự kiện bán; giải thích vì sao `sale_id` một mình không đủ.
2. Nêu khóa **thực thể cửa hàng bền vững**, khóa **phiên bản SCD2**, và đề xuất khóa nào fact nên tham chiếu khi báo cáo vùng theo thời điểm bán.
3. Phân loại năm dòng thành **chấp nhận**, **retry** và **quarantine**; tính tổng số tiền raw, tổng sau khử retry và phần đã chấp nhận.
4. Ánh xạ `store_sk` cho các dòng chấp nhận; tính doanh thu theo vùng **A/B tại thời điểm bán** và theo **vùng hiện hành**.
5. Đề xuất ít nhất **năm kiểm tra** trước khi công bố và cách xử lý dòng `C9` mà không tự suy ra `ST-101`.
6. Viết một nhận xét cho người sử dụng dashboard giải thích vì sao tổng 1.900.000 VND chưa đại diện đầy đủ cho tất cả giao dịch nguồn.

### Gợi ý tự đối chiếu

- Khóa idempotency của sự kiện bán là (`source_system`, `sale_id`) **trong giả định mỗi nguồn cấp sale_id duy nhất cho mỗi sự kiện**. Cặp `POS/0009` và `WEB/0009` khác nhau. Dòng 4 là retry của `POS/0010`.
- `ST-101` và `ST-102` là mã thực thể chuẩn; `store_sk` = 601, 602, 603 chỉ các **phiên bản**. Dòng 1 dùng 601; dòng 2 dùng 603; dòng 3 dùng 602.
- Tổng raw = `900.000 + 400.000 + 600.000 + 600.000 + 100.000 = 2.600.000 VND`. Sau khử retry = **2.000.000 VND**; trong đó **1.900.000 VND** của ba dòng được chấp nhận và **100.000 VND** từ dòng `C9` ở quarantine.
- Theo vùng lịch sử: vùng **A = 900.000 + 400.000 = 1.300.000 VND**, vùng **B = 600.000 VND**. Theo vùng hiện hành: vùng **A = 400.000 VND**, vùng **B = 900.000 + 600.000 = 1.500.000 VND**. Đây chỉ là phân bố của **ba giao dịch chấp nhận**.
- Kiểm tra: khóa nguồn duy nhất, crosswalk hợp lệ đúng ngày, khoảng hiệu lực SCD2 không chồng lấn, fact khớp đúng một dimension, tổng tiền trước/sau join, tình trạng `C9`, rerun không nhân bản ghi. `C9` chỉ được bổ sung mapping khi chủ dữ liệu cung cấp bằng chứng.
- Vì còn giao dịch **100.000 VND chưa thể phân loại cửa hàng**, không dùng **1.900.000 VND** để khẳng định tổng doanh thu đầy đủ hoặc tính tỷ trọng vùng toàn doanh nghiệp.

## 16. Checklist thiết kế khóa trước khi triển khai dashboard

- [ ] Đã viết rõ **grain** từng bảng fact/dimension.
- [ ] Đã xác định **khóa tự nhiên/khóa nguồn**, miền duy nhất, khả năng đổi/tái sử dụng và quy tắc NULL.
- [ ] Với nhiều nguồn, đã sử dụng **namespace** và crosswalk có căn cứ để ngăn va chạm mã.
- [ ] Đã tách **định danh thực thể bền vững** khỏi **khóa từng phiên bản SCD2** khi cần lưu lịch sử.
- [ ] Fact có **khóa sự kiện/dòng nguồn** để dedupe và tham chiếu dimension ở đúng thời điểm.
- [ ] SCD2 có khoảng hiệu lực rõ ràng, **không chồng lấn**, có xử lý khoảng trống/dữ liệu đến muộn.
- [ ] Đã thống nhất báo cáo **theo cơ cấu lịch sử hay cơ cấu hiện hành**, có tên KPI và kiểm tra tương ứng.
- [ ] Có kiểm tra **unique, foreign key, join cardinality, tổng tiền trước/sau nối và unmapped rate**.
- [ ] Job có thể **chạy lại không cấp trùng khóa hoặc nhân giao dịch**; lưu `batch_id`, version và mapping lịch sử.
- [ ] Mã nguồn không xác định, merge/split và điều chỉnh hồi tố đều có **quy trình phê duyệt, ngoại lệ và tái đối soát**.
- [ ] Không dùng **email, số điện thoại hoặc tên** như khóa mặc định khi dữ liệu có thể thay đổi, trùng hoặc nhạy cảm.
- [ ] Bảng semantic và dashboard có **định nghĩa KPI, nhãn, quyền và chú thích mức đầy đủ**; không coi phần đã chấp nhận là tổng đầy đủ nếu còn ngoại lệ trọng yếu.

Khóa dữ liệu là quyết định về **định danh và thời gian**, không chỉ là lựa chọn kiểu cột. Khóa tự nhiên giúp nhận biết và đối chiếu với nghiệp vụ; khóa thay thế giúp giữ quan hệ ổn định tới các phiên bản dữ liệu; quy tắc định danh liên nguồn quyết định liệu một thực thể đang được tính đúng một lần hay nhiều lần. Khi grain, phạm vi duy nhất, lịch sử và phép đối soát được định nghĩa rõ, các báo cáo Excel, Power BI, Tableau và Looker mới có nền tảng đáng tin cậy để hỗ trợ quyết định kinh doanh.
