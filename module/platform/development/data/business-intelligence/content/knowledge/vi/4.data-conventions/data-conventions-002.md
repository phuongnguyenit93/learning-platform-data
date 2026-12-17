# Chuẩn hóa tên trường, kiểu dữ liệu, mã định danh và giá trị hợp lệ

## 1. Vì sao BI cần quy ước dữ liệu thống nhất?

Trong **Business Intelligence (BI)**, báo cáo phải kết hợp dữ liệu từ nhiều nguồn như POS, CRM, ERP, bảng tính Excel và kho dữ liệu. Cùng một ý nghĩa kinh doanh có thể xuất hiện dưới nhiều dạng:

- Cửa hàng: `CN01`, `CH_01`, `store-001`.
- Trạng thái đơn: `Đã giao`, `Hoàn tất`, `completed`, `1`.
- Ngày giao dịch: `15/12/2026`, `2026-12-15`, `12/15/2026`.
- Số tiền: `1.250.000`, `1250000`, `1,250,000`.
- Mã đơn: `000175` trong hệ thống POS, nhưng Excel lại tự đổi thành số `175`.

Nếu đưa trực tiếp các giá trị này lên dashboard, bộ lọc có thể tách một cửa hàng thành nhiều nhóm, phép nối bảng thất bại, thời gian bị lệch ngày, còn doanh thu bị cộng sai hoặc mất dòng. **Chuẩn hóa dữ liệu** là thống nhất cách *đặt tên, lưu kiểu, định danh đối tượng và biểu diễn giá trị* trước khi sử dụng để tính KPI.

Đây là phần nền của chương **Quy ước dữ liệu** trong học phần BUSINESS_INTELLIGENCE: xây dựng hệ thống báo cáo hỗ trợ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Soạn quy ước tên trường rõ nghĩa và ổn định giữa nguồn, mô hình và báo cáo.
2. Chọn kiểu dữ liệu đúng cho ngày giờ, mã định danh, số tiền, tỷ lệ và trạng thái.
3. Thiết kế khóa định danh không mất số 0 đầu, không va chạm giữa các nguồn và truy vết được.
4. Định nghĩa tập giá trị hợp lệ, bảng ánh xạ nguồn và quy tắc xử lý dữ liệu không hợp lệ.
5. Tạo từ điển dữ liệu, kiểm thử quy ước và quản lý thay đổi để các dashboard tính số nhất quán.

## 2. “Chuẩn hóa” ở ba lớp khác nhau

Ba lớp có mục đích riêng và cần liên kết với nhau:

| Lớp | Vai trò | Ví dụ |
|---|---|---|
| **Nguồn / raw** | Giữ lại nguyên trạng dữ liệu nhận được để đối chiếu, tái xử lý | `Order No` = `000175`, `Status` = `Đã giao` |
| **Dữ liệu chuẩn / curated** | Chuyển sang hợp đồng chung về tên, kiểu, khóa và giá trị | `source_order_id` = `000175`, `order_status` = `completed` |
| **Ngữ nghĩa / semantic và báo cáo** | Gắn ý nghĩa nghiệp vụ, KPI, nhãn tiếng Việt và quy tắc tổng hợp | “Đơn hoàn tất”, “Doanh thu thuần” trên Power BI/Tableau/Looker |

Không nên sửa trực tiếp dữ liệu raw rồi mất dấu thông tin gốc. Ví dụ `Đã giao` được ánh xạ thành `completed` trong lớp chuẩn, nhưng giá trị nguồn và phiên bản bảng ánh xạ cần được lưu để giải thích khi có tranh luận về số liệu.

**Hợp đồng dữ liệu (data contract)** là bản thỏa thuận giữa bên tạo và bên dùng dữ liệu: trường nào có mặt, kiểu nào, quy tắc hợp lệ, khóa nào là duy nhất, lịch cập nhật, cách xử lý lỗi và ai chịu trách nhiệm. Quy ước nên được ghi thành hợp đồng có thể kiểm tra, thay vì chỉ ghi “dữ liệu phải sạch”.

Một quy tắc quan trọng: **chọn hạt dữ liệu (*grain*) trước khi định nghĩa khóa và phép tổng hợp**. Nếu một dòng là *dòng hàng của đơn* thì `order_id` có thể lặp hợp lệ; khóa dòng là `order_line_id` hoặc cặp (`order_id`, `line_number`). Nếu một dòng là *đơn hàng* thì `order_id` mới có thể là khóa duy nhất trong phạm vi bảng đó. Nhầm grain là nguyên nhân phổ biến làm doanh thu bị nhân đôi khi nối bảng.

## 3. Chuẩn hóa tên trường

### 3.1. Bộ quy tắc đặt tên đề xuất

Không có một cách đặt tên bắt buộc cho mọi nền tảng, nhưng nhóm cần áp dụng **một quy tắc nhất quán trong lớp dữ liệu chuẩn**. Một lựa chọn phổ biến, dễ dùng với SQL và các công cụ BI là:

- Dùng tên kỹ thuật tiếng Anh không dấu, chữ thường, các từ cách nhau bằng dấu gạch dưới: `snake_case`.
- Tên mô tả **nghĩa nghiệp vụ**, không chỉ vị trí hoặc nguồn: `order_completed_at_utc` rõ hơn `date1`.
- Một khái niệm dùng một tên xuyên suốt; tránh cùng lúc dùng `cust_id`, `customer_no` và `client_code` cho cùng một định danh mà không có lý do.
- Ghi **đơn vị** hoặc **ngữ cảnh** khi dễ hiểu nhầm: `net_sales_amount_vnd`, `weight_kg`, `discount_rate`.
- Dùng hậu tố có quy tắc cho kiểu dữ liệu; phân biệt `_date` (ngày), `_at_utc` (thời điểm UTC), `_id` (khóa), `_code` (mã phân loại).
- Tránh tên quá chung như `value`, `type`, `status` khi một mô hình chứa nhiều ngữ nghĩa; tránh từ khóa dành riêng của công cụ nếu có thể.
- Không gắn năm, số thứ tự tệp hoặc tên dashboard vào trường bền vững nếu ý nghĩa không phụ thuộc vào chúng: tránh `sales_2026_final_v2`.
- Tên hiển thị cho người dùng có thể là tiếng Việt có dấu: cột vật lý `net_sales_amount_vnd` hiển thị “Doanh thu thuần (VND)”. Đổi nhãn không được âm thầm đổi ý nghĩa KPI.

| Ý nghĩa | Tên khuyến nghị | Tên nên tránh | Lý do |
|---|---|---|---|
| Khóa đơn hàng chuẩn | `order_id` | `id`, `ma` | Nêu rõ thực thể |
| Mã đơn trong nguồn | `source_order_id` | `order_number` nếu chưa rõ phạm vi | Phân biệt định danh gốc với khóa chuẩn |
| Khóa cửa hàng | `store_id` | `branch`, `chinhanh` lẫn lộn | Đồng nhất khi nối bảng |
| Ngày kinh doanh địa phương | `business_date` | `date` | Không nhầm với thời điểm UTC |
| Thời điểm phát sinh sự kiện | `order_event_at_utc` | `timestamp` | Rõ sự kiện và múi giờ |
| Trạng thái đơn hàng | `order_status` | `flag`, `stt` | Dễ đọc tập giá trị |
| Tổng tiền trước giảm giá | `gross_sales_amount_vnd` | `money1` | Thể hiện loại số tiền và đơn vị |
| Giá trị giảm giá | `discount_amount_vnd` | `discount` | Phân biệt số tiền với tỷ lệ |
| Tỷ lệ giảm giá | `discount_rate` | `discount_pct` nếu chưa rõ thang | Quy ước kiểu tỷ lệ 0–1 |
| Số lượng bán | `quantity_sold` | `qty` ở nơi cần phân biệt tồn/bán | Rõ loại số lượng |

Không nhất thiết đổi tên vật lý mọi bảng trong hệ thống nguồn. Lớp raw giữ nguyên tên nguồn, còn lớp chuẩn công bố tên thống nhất và một bản **mapping tên nguồn → tên chuẩn**.

### 3.2. Quy ước cho bảng và khóa

Một mô hình dữ liệu phục vụ BI có thể dùng `fact_sales_order_line` cho các dòng hàng bán, `dim_store` cho thông tin cửa hàng, `dim_product` cho sản phẩm, `dim_date` cho lịch. Tên bảng phải phản ánh **grain** và **chức năng**. Chữ `fact` và `dim` là gợi ý cho mô hình hình sao, không bắt buộc mọi hệ thống phải dùng.

Các trường dùng để liên kết phải có định nghĩa tương thích. Nếu `fact_sales_order_line.store_id` trỏ tới `dim_store.store_id`, hai trường nên có cùng kiểu và cùng quy tắc biểu diễn. Không nối bằng tên cửa hàng vì tên có thể trùng hoặc thay đổi.

## 4. Chọn kiểu dữ liệu đúng với ý nghĩa

Kiểu dữ liệu không chỉ ảnh hưởng lưu trữ; nó quyết định khả năng sắp xếp, cộng trừ, lọc, nối bảng và diễn giải kết quả.

| Loại dữ liệu | Kiểu đích gợi ý | Ví dụ | Kiểm soát chính |
|---|---|---|---|
| Mã đơn, mã cửa hàng, SKU | `STRING/TEXT` | `000175`, `ST-001` | Giữ số 0 đầu, không coi mã là số đo |
| Số lượng nguyên | `INTEGER` | `3` | Quy định có cho phép số âm/0 theo nghiệp vụ không |
| Tiền VND | `DECIMAL(p,0)` hoặc kiểu số thập phân chính xác phù hợp | `1250000` | Không dùng số thực dấu phẩy động để đối soát tiền |
| Tiền nhiều đơn vị / có phần lẻ | `DECIMAL(p,s)` theo từng tiền tệ và quy tắc làm tròn | `1250.75` | Lưu kèm mã tiền tệ; không cộng hai đồng tiền khác nhau |
| Tỷ lệ | `DECIMAL` với quy ước khoảng 0–1 khi phù hợp | `0.15` biểu diễn 15% | Phân biệt 0.15 với 15; nêu cách làm tròn và mẫu số |
| Ngày không có giờ | `DATE` | `2026-12-15` | Không tự gán múi giờ khi chỉ có ngày |
| Thời điểm có múi giờ | `TIMESTAMP` có timezone hoặc UTC được quy ước rõ | `2026-12-15T02:10:00Z` | Chuyển đổi múi giờ và giờ mùa hè nếu có |
| Giá trị đúng/sai | `BOOLEAN` | `true`, `false` | Xác định ý nghĩa của giá trị thiếu |
| Trạng thái/danh mục | `STRING` có miền giá trị hoặc khóa tham chiếu | `completed`, `cancelled` | Danh sách hợp lệ và ánh xạ được quản lý |
| Nội dung mô tả | `STRING/TEXT` | “Khách yêu cầu giao lại” | Giữ Unicode, kiểm soát độ dài và dữ liệu nhạy cảm |

`DECIMAL(p,s)` biểu diễn tối đa `p` chữ số, trong đó `s` chữ số sau dấu thập phân; cấu hình cụ thể phải dựa vào độ lớn dữ liệu và nền tảng. `DECIMAL(18,0)` là một lựa chọn minh họa để lưu **số tiền VND nguyên**, không phải giới hạn bắt buộc. Nếu đơn giá có số lẻ hoặc nhiều loại tiền, cần chọn scale và quy tắc làm tròn phù hợp.

### 4.1. Mã định danh tuyệt đối không được ép thành số

Chuỗi `000175` khác `175` về mặt định danh. Khi Excel tự chuyển `000175` thành số `175`, dữ liệu có thể mất thông tin không khôi phục được nếu không còn bản gốc. Khi nhập CSV hoặc Power Query, cần **đặt kiểu Text trước khi chuyển đổi** cho mã đơn, SKU, số điện thoại, mã bưu chính và mã khách hàng dạng số.

Số điện thoại cũng không phải số đo: có thể có dấu `+`, các số 0 đầu, định dạng quốc gia khác nhau; không dùng phép cộng hay so sánh lớn nhỏ.

### 4.2. Ngày, giờ và múi giờ

`15/12/2026` phù hợp với định dạng ngày/tháng/năm, còn `12/15/2026` phù hợp với tháng/ngày/năm. Không nên để công cụ tự đoán từ chuỗi nếu dữ liệu đến từ nhiều nơi. Quy định:

1. Nguồn nào dùng định dạng gì, ngôn ngữ/locale nào?
2. Giá trị chỉ là **ngày** hay là **thời điểm**?
3. Thời điểm nguồn có múi giờ hay đang dùng giờ địa phương?
4. Ngày kinh doanh dùng múi giờ nào, và khi nào ngày được chốt?

Ví dụ dữ liệu POS có `15/12/2026 09:10` theo `Asia/Ho_Chi_Minh` (UTC+07:00), tương đương `2026-12-15T02:10:00Z`. Có thể lưu `order_event_at_utc` cho thời điểm và `business_date = 2026-12-15` cho ngày nghiệp vụ Việt Nam. Ngày kinh doanh phải được tính theo **múi giờ nghiệp vụ đã chọn**, không đơn thuần cắt phần ngày của timestamp UTC.

Nếu nguồn chỉ cung cấp ngày, không được giả vờ biết chính xác giờ giao dịch bằng cách thêm `00:00:00Z` rồi dùng cho phân tích theo giờ.

### 4.3. Giá trị thiếu khác số không

- `NULL`: không có giá trị hoặc chưa xác định theo quy ước đã công bố.
- `0`: có giá trị và giá trị bằng không, ví dụ đơn bị hủy có doanh thu ghi nhận bằng 0 theo định nghĩa.
- Chuỗi rỗng `""` hoặc khoảng trắng: thường là biểu hiện dữ liệu thiếu trong nguồn và cần xử lý theo quy tắc.
- Mã `unknown`: chỉ sử dụng khi **được định nghĩa có chủ đích** cho một miền phân loại; không phải cách tự động thay mọi `NULL`.

Ví dụ `discount_rate = NULL` có thể nghĩa là chưa biết mức giảm giá, khác với `discount_rate = 0` là biết chắc không giảm. Nếu thay mọi `NULL` bằng 0, trung bình tỷ lệ giảm giá có thể bị lệch và che tình trạng thiếu dữ liệu.

### 4.4. Phần trăm, đơn vị, số tiền và làm tròn

Quy ước `discount_rate = 0.15` nghĩa là **15%**; nếu giao diện hiển thị 15% thì không nhân 100 thêm một lần trong mô hình. Chỉ số phần trăm không nhất thiết luôn nằm trong khoảng 0–1 (ví dụ tăng trưởng có thể âm hoặc vượt 100%); **miền hợp lệ phụ thuộc nghĩa từng trường**.

Các trường tiền nên ghi đơn vị như `gross_amount_vnd` hoặc lưu `amount` cùng `currency_code`. Nếu lưu nhiều tiền tệ, phải có **quy tắc quy đổi, tỷ giá, ngày tỷ giá và đơn vị kết quả** trước khi cộng tổng. Không dựa vào format dấu phẩy/dấu chấm để suy đơn vị hoặc locale.

## 5. Chuẩn hóa mã định danh và khóa liên kết

### 5.1. Phân biệt mã nghiệp vụ, mã nguồn và khóa thay thế

| Loại khóa | Ý nghĩa | Ví dụ | Lưu ý |
|---|---|---|---|
| **Mã nguồn** (*source ID*) | Mã đối tượng trong hệ thống phát sinh | POS: `000175` | Chỉ có thể duy nhất **trong một nguồn** |
| **Mã nghiệp vụ chuẩn** (*business key*) | Mã nhận diện thực thể theo quy tắc dùng chung | Cửa hàng: `ST-001` | Cần cơ chế ánh xạ nếu nguồn gọi tên khác nhau |
| **Khóa thay thế** (*surrogate key*) | Khóa nội bộ do lớp dữ liệu cấp | `store_sk = 101` | Giúp quản lý lịch sử phiên bản thực thể, không thay mã nghiệp vụ công bố |
| **Khóa ghép** (*composite key*) | Nhiều thành phần cùng xác định đối tượng | (`source_system`, `source_order_id`) | Dùng khi ID của hai hệ thống có thể trùng |

Nếu POS có đơn `000175` và website cũng có đơn `000175` thì nối hai đơn chỉ bằng chuỗi này là sai. Cặp (`POS`, `000175`) khác (`WEB`, `000175`). Có thể cấp một `order_id` chuẩn khác nhau cho từng cặp; lưu lại các trường nguồn để truy vết.

Không lấy tên khách, email hoặc số điện thoại làm khóa thay thế mặc định: chúng có thể thay đổi, không duy nhất, có dữ liệu thiếu và chứa thông tin cá nhân. Nếu cần giải quyết danh tính khách hàng giữa nhiều hệ thống, phải có quy tắc đối chiếu, quyền truy cập và kiểm tra nhầm ghép/thiếu ghép.

### 5.2. Quy tắc xác định một khóa hợp lệ

- **Phạm vi duy nhất:** duy nhất toàn công ty, theo nguồn hay theo chi nhánh? Ghi rõ trong từ điển.
- **Ổn định:** khi tên cửa hàng đổi, khóa cửa hàng không đổi nếu vẫn là cùng thực thể theo chính sách.
- **Không mất định dạng:** giữ số 0 đầu, dấu nối, chữ hoa/thường theo quy tắc của nguồn.
- **Không tự đoán khi thiếu:** mã cửa hàng thiếu không được điền bằng tên gần giống mà không có quyết định dữ liệu.
- **Không tái sử dụng tùy tiện:** mã đã cấp cho thực thể cũ không nên dùng lại cho đối tượng mới nếu làm sai lịch sử báo cáo.
- **Có quản lý quan hệ:** fact tham chiếu khóa dimension hợp lệ, ngoại lệ được ghi nhận.

Ví dụ dimension cửa hàng có thể chứa:

| store_id | store_name | source_system | source_store_code |
|---|---|---|---|
| `ST-001` | Cửa hàng Quận 1 | POS | `CN01` |
| `ST-001` | Cửa hàng Quận 1 | ERP | `CH_01` |
| `ST-002` | Cửa hàng Quận 3 | POS | `CN02` |

Bảng trên minh họa **các dòng ánh xạ nguồn → cửa hàng chuẩn**, không phải bảng dimension có `store_id` duy nhất. Trong `dim_store` sẽ có **một dòng hiện hành cho một cửa hàng** nếu không quản lý lịch sử; khi dùng dimension lịch sử kiểu SCD, một `store_id` có thể có nhiều phiên bản với khóa thay thế và khoảng hiệu lực, phải nối đúng phiên bản theo thời điểm.

### 5.3. Kiểm tra khóa và chống đếm lặp

Một bảng đơn hàng có thể yêu cầu mỗi cặp (`source_system`, `source_order_id`) chỉ xuất hiện một lần **trong ảnh chụp trạng thái hiện hành**. Nhưng bảng lịch sử sự kiện có thể có nhiều dòng cùng đơn với thời điểm sự kiện khác nhau; khi đó phải thiết kế thêm `event_id` hoặc khóa bao gồm mã sự kiện. Quy tắc duy nhất phải gắn với **grain của bảng**, không áp dụng máy móc.

Khi nối `fact_sales_order_line` với `dim_store`, khóa tham chiếu phải khớp kiểu và ánh xạ. Nếu một cửa hàng có nhiều dòng lịch sử mà phép nối không lọc phiên bản phù hợp, mỗi dòng bán có thể bị nhân nhiều lần. **Luôn kiểm tra số dòng và tổng tiền trước/sau phép nối**.

## 6. Định nghĩa tập giá trị hợp lệ và quy tắc ánh xạ

Tên trường và kiểu chính xác chưa đủ. Trường `order_status` có kiểu Text nhưng các giá trị `Đã giao`, `Delivered`, `complete` có thể được hiểu là cùng trạng thái. Để tổng hợp thống nhất, cần một **miền giá trị (domain)** có chủ sở hữu.

Ví dụ miền trạng thái của **đơn hàng** trong bài học:

| Giá trị chuẩn | Ý nghĩa minh họa | Có tính là đơn hoàn tất? |
|---|---|---|
| `pending` | Đơn được ghi nhận, chưa hoàn tất | Không |
| `completed` | Đơn đã hoàn tất theo quy tắc của nghiệp vụ | Có |
| `cancelled` | Đơn đã hủy | Không |

Đây chỉ là miền **giả định cho ví dụ bán lẻ**. Doanh nghiệp thực tế có thể cần trạng thái giao hàng, thanh toán, hoàn trả hoặc hoàn tiền độc lập; không nên gộp `returned` vào `cancelled` nếu các trạng thái ảnh hưởng KPI khác nhau.

### 6.1. Bảng ánh xạ giá trị nguồn

| source_system | source_field | source_value | canonical_value |
|---|---|---|---|
| POS | `TrangThai` | `Đã giao` | `completed` |
| POS | `TrangThai` | `Chờ xử lý` | `pending` |
| POS | `TrangThai` | `Hủy` | `cancelled` |
| WEB | `order_state` | `complete` | `completed` |
| WEB | `order_state` | `new` | `pending` |
| WEB | `order_state` | `cancelled` | `cancelled` |

Trong triển khai thực tế, bảng mapping nên có thêm **chủ sở hữu, phiên bản/quy tắc hiệu lực, ngày cập nhật và giải thích ngoại lệ**. Không áp dụng tự động bảng ánh xạ trạng thái đơn cho trạng thái thanh toán hoặc giao vận vì tên giá trị có thể trùng nhưng nghĩa khác.

Trước khi mapping, có thể chuẩn hóa khoảng trắng, dạng Unicode, kiểu chữ theo **quy tắc riêng của trường**. Tuy nhiên, không tự ý bỏ dấu tiếng Việt, xóa mọi ký tự đặc biệt hoặc chuyển chữ hoa/thường nếu điều đó có thể làm hai mã hợp lệ thành một mã. Với định danh, sự phân biệt chữ hoa/chữ thường phải theo hợp đồng nguồn.

### 6.2. Miền hợp lệ ngoài danh mục trạng thái

| Trường | Ví dụ quy tắc | Nếu sai |
|---|---|---|
| `currency_code` | Mã ISO 4217 được hỗ trợ, ví dụ `VND`, `USD` | Đưa vào ngoại lệ, không cộng tổng với tiền tệ khác |
| `country_code` | Mã quốc gia được tổ chức chọn, ví dụ ISO 3166-1 alpha-2 | Yêu cầu ánh xạ/đối chiếu |
| `quantity_sold` | Số nguyên dương với dòng bán hợp lệ; dòng hoàn hàng được lưu ở luồng riêng | Báo lỗi nghiệp vụ hoặc kiểm tra loại giao dịch |
| `discount_rate` | Trong khoảng 0–1 nếu là tỷ lệ giảm giá trên giá gốc | Gắn ngoại lệ cho giá trị âm/vượt 1 |
| `store_id` | Có trong bảng cửa hàng hiệu lực tại thời điểm giao dịch | Không tự gán cho một cửa hàng khác |
| `order_status` | Thuộc tập trạng thái chuẩn được duyệt | Chờ ánh xạ hoặc xử lý nguồn |
| `order_event_at_utc` | Timestamp parse được và có nguồn múi giờ xác định | Cách ly dòng chưa rõ thời gian |

**Tập giá trị hợp lệ phải có phiên bản.** Khi nghiệp vụ thêm trạng thái `partially_refunded`, hệ thống không nên lặng lẽ gộp nó vào `completed`; cần quyết định xem đó là trạng thái đơn mới hay trạng thái hoàn tiền riêng, xác nhận ảnh hưởng đến KPI và cập nhật kiểm thử.

## 7. Xây từ điển dữ liệu và hợp đồng kiểm tra

Từ điển dữ liệu biến quy ước thành thứ mọi thành viên có thể tra cứu, từ người dùng nghiệp vụ đến người viết Power Query, SQL, DAX hoặc LookML.

Một dòng từ điển tối thiểu nên có:

| Thuộc tính | Mục đích |
|---|---|
| `field_name`, tên hiển thị | Tên kỹ thuật nhất quán và nhãn nghiệp vụ |
| Định nghĩa | Nói rõ trường đại diện điều gì, nằm ở grain nào |
| Data type, định dạng | `STRING`, `INTEGER`, `DECIMAL`, `DATE`, `TIMESTAMP`; quy tắc locale/timezone |
| Đơn vị/thang đo | VND, kg, chiếc, tỷ lệ 0–1, phần trăm hiển thị |
| Nullable/bắt buộc | Cho phép thiếu hay không; khi nào thiếu là hợp lệ |
| Khóa và phạm vi duy nhất | Khóa chính/ngoại, tổ hợp duy nhất, bảng tham chiếu |
| Miền hợp lệ | Danh sách/trường tham chiếu, khoảng giá trị, điều kiện chéo |
| Nguồn và phép biến đổi | Trường nguồn, mapping, công thức, phiên bản |
| Chủ sở hữu và SLA/SLO | Ai giải thích, sửa lỗi, lịch dữ liệu phải có |
| Quy tắc kiểm tra | Phép thử, ngưỡng đạt, quy trình xử lý khi không đạt |

Ví dụ hợp đồng thu gọn của một bảng dữ liệu đơn hàng **mỗi dòng là một đơn hiện hành**, trong đó thời điểm là thời điểm sự kiện/trạng thái cuối cùng, không mặc định là thời điểm bán hoàn tất:

| Field | Kiểu | Ràng buộc và ý nghĩa |
|---|---|---|
| `order_id` | STRING | Khóa chuẩn duy nhất trong bảng đơn hiện hành |
| `source_system` | STRING | `POS` hoặc `WEB` trong phạm vi ví dụ |
| `source_order_id` | STRING | Mã đơn giữ nguyên từ nguồn, không mất số 0 đầu |
| `store_id` | STRING | Bắt buộc; tồn tại trong bảng cửa hàng |
| `order_event_at_utc` | TIMESTAMP | Bắt buộc; thời điểm trạng thái/sự kiện được ghi nhận theo UTC |
| `business_date` | DATE | Ngày tính theo `Asia/Ho_Chi_Minh` từ thời điểm sự kiện |
| `order_status` | STRING | Một trong `pending`, `completed`, `cancelled` |
| `gross_amount_vnd` | DECIMAL(18,0) | Số nguyên VND không âm trong tình huống ví dụ |

Nếu bảng lưu **nhiều lần thay đổi trạng thái**, cần định nghĩa lại grain và khóa thành bảng sự kiện; không được tái dùng giả định “một đơn một dòng” của bảng hiện hành.

### Phân biệt quy tắc cứng và kiểm soát theo ngưỡng

Một số lỗi nên **chặn dòng hoặc chặn đợt nạp**, ví dụ mã cửa hàng không tồn tại, timestamp không đọc được, khóa chính trùng ngoài quy định. Các chỉ số khác có thể đo theo ngưỡng tùy mức trọng yếu, ví dụ tỷ lệ trễ cập nhật hoặc tỷ lệ thiếu trường mô tả không quan trọng. Không dùng “99% dữ liệu tốt” để hợp thức hóa lỗi ở một đơn giá trị lớn; kiểm tra thêm tác động bằng giá trị tiền và nhóm dữ liệu.

## 8. Quy trình chuẩn hóa từ raw đến dashboard

```mermaid
flowchart LR
    A[POS / CRM / ERP / Excel] --> B[Raw: giữ giá trị nguồn và metadata]
    B --> C[Chuẩn hóa tên, kiểu và thời gian]
    C --> D[Ánh xạ ID và miền giá trị]
    D --> E{Kiểm tra hợp đồng}
    E -->|Đạt| F[Curated: dữ liệu chuẩn]
    E -->|Không đạt| G[Quarantine: ngoại lệ có lý do]
    G --> H[Chủ dữ liệu xử lý và cho chạy lại]
    H --> C
    F --> I[Mô hình dữ liệu và KPI dùng chung]
    I --> J[Dashboard / báo cáo]
```

Triển khai theo các bước:

1. **Kiểm kê và mô tả nguồn:** ghi tên trường, kiểu nguồn, ví dụ giá trị, miền, locale, timezone, lịch cập nhật và người chịu trách nhiệm. Khảo sát cả giá trị bất thường chứ không chỉ hàng đầu.
2. **Chốt hợp đồng đích:** đặt tên chuẩn, kiểu, khóa, grain, tập giá trị, quy tắc thiếu và đơn vị.
3. **Giữ lớp raw:** lưu dữ liệu gốc, mã nguồn, thời điểm nhận, tên file/batch và khóa truy vết để có thể tái xử lý.
4. **Làm sạch có điều kiện:** loại khoảng trắng thừa ở trường cho phép; chuyển số, thời gian và trạng thái theo quy tắc **đã biết của từng nguồn**.
5. **Ánh xạ thực thể:** tra bảng mapping cho mã cửa hàng, sản phẩm, kênh; phát hiện mã chưa được ánh xạ và mối quan hệ nhiều–một bất thường.
6. **Kiểm tra hợp đồng:** kiểm tra kiểu, bắt buộc, phạm vi, duy nhất, khóa ngoại, miền hợp lệ, công thức liên trường và đối soát.
7. **Quản lý ngoại lệ:** giữ dòng chưa đạt ở vùng quarantine với lý do, người phụ trách và khả năng chạy lại; không âm thầm xóa, ép mặc định hoặc tính chung.
8. **Công bố và sử dụng:** chỉ đẩy tập dữ liệu đủ điều kiện vào mô hình BI; công bố ngày dữ liệu, phiên bản hợp đồng và chất lượng lần nạp.
9. **Theo dõi liên tục:** nhận diện thay đổi schema, giá trị danh mục mới, lỗi làm mới và chênh lệch số liệu qua thời gian.

Lớp quarantine có thể là bảng dữ liệu lỗi hoặc danh sách ngoại lệ trong một workbook nhỏ; điều quan trọng là **tổng số bản ghi đầu vào = số bản ghi được chấp nhận + số bản ghi ngoại lệ + số bản ghi bị loại có lý do theo chính sách**. Không được chỉ báo số dòng “sạch” mà không giải thích phần chênh.

## 9. Ví dụ xuyên suốt: hợp nhất đơn hàng POS và website

Giả sử một nhà bán lẻ muốn xây dashboard doanh thu theo cửa hàng. Đây là **dữ liệu giả định để học**, không phải số liệu doanh nghiệp thực.

**Quy ước nguồn đã xác minh:**

- POS: thời gian `dd/MM/yyyy HH:mm` theo giờ Việt Nam, tiền VND dùng dấu chấm phân cách hàng nghìn, mã đơn là chuỗi.
- Website: thời gian ISO 8601 có `Z` (UTC), tiền VND viết bằng chữ số nguyên, mã đơn là chuỗi.
- Bảng ánh xạ cửa hàng: `CN01` và `CH_01` → `ST-001`; `CN02` → `ST-002`.
- Trạng thái nguồn: POS `Đã giao` → `completed`, POS `Hủy` → `cancelled`, WEB `complete` → `completed`.
- Một dòng dữ liệu đầu vào là **trạng thái hiện hành của một đơn**; `amount` là giá trị đơn VND theo định nghĩa nguồn đã thống nhất, chưa tính hoàn tiền sau bán.

### 9.1. Dữ liệu thô

| Dòng | Nguồn | order_no (Text) | store_code | Thời gian gốc | Trạng thái | amount (Text) |
|---:|---|---|---|---|---|---|
| 1 | POS | `000175` | `CN01` | `15/12/2026 09:10` | `Đã giao` | `1.250.000` |
| 2 | WEB | `WEB-981` | `CH_01` | `2026-12-15T02:20:00Z` | `complete` | `350000` |
| 3 | POS | `000176` | `CN02` | `15/12/2026 09:30` | `Hủy` | `0` |
| 4 | POS | `000177` | `CN-99` | `15/12/2026 09:40` | `Đã giao` | `1,200,000` |

**Không tự hiểu** dòng 4 là hợp lệ. `CN-99` chưa có trong bảng cửa hàng; đồng thời `1,200,000` không theo định dạng POS đã khai báo. Trong nhiều locale, dấu phẩy có thể là dấu thập phân hoặc dấu tách hàng nghìn; tự xóa dấu phẩy để đoán thành 1.200.000 VND có thể gây sai số.

### 9.2. Áp dụng quy ước

- Dòng 1: `000175` giữ kiểu Text; `CN01` ánh xạ `ST-001`; thời điểm UTC là `2026-12-15T02:10:00Z`; số tiền thành `1250000`; trạng thái `completed`.
- Dòng 2: `CH_01` ánh xạ `ST-001`; timestamp đã là UTC `2026-12-15T02:20:00Z`; số tiền `350000`; trạng thái `completed`.
- Dòng 3: `CN02` ánh xạ `ST-002`; thời điểm UTC `2026-12-15T02:30:00Z`; số tiền `0`; trạng thái `cancelled`. Không suy rằng “hủy” và “hoàn tiền” là một loại sự kiện.
- Dòng 4: ghi vào **quarantine** với ít nhất hai mã lỗi: `UNKNOWN_STORE_CODE` và `INVALID_AMOUNT_FORMAT`, giữ nguyên trường nguồn để chủ dữ liệu làm rõ.

Bảng chuẩn sau kiểm tra:

| order_id | source_system | source_order_id | store_id | order_event_at_utc | business_date | order_status | gross_amount_vnd |
|---|---|---|---|---|---|---|---:|
| `ORD-000001` | `POS` | `000175` | `ST-001` | `2026-12-15T02:10:00Z` | `2026-12-15` | `completed` | 1250000 |
| `ORD-000002` | `WEB` | `WEB-981` | `ST-001` | `2026-12-15T02:20:00Z` | `2026-12-15` | `completed` | 350000 |
| `ORD-000003` | `POS` | `000176` | `ST-002` | `2026-12-15T02:30:00Z` | `2026-12-15` | `cancelled` | 0 |

Các `order_id` đích được cấp theo cơ chế định danh nội bộ **minh họa**, không phải lấy ngẫu nhiên rồi gán lại sau mỗi lần nạp. Trong triển khai thực, phải lưu quan hệ ổn định giữa (`source_system`, `source_order_id`) và `order_id`.

Kiểm đếm: **4 dòng raw = 3 dòng đạt + 1 dòng quarantine**. Tổng `gross_amount_vnd` của các đơn `completed` được chấp nhận là **1.250.000 + 350.000 = 1.600.000 VND**. Đây chưa phải “doanh thu thuần” vì chưa xử lý hoàn tiền sau bán, giảm giá hoặc các quy tắc kế toán khác nếu chúng tồn tại. Khi xây KPI doanh thu, phải bổ sung định nghĩa, dữ liệu và phép đối soát phù hợp.

**Không công bố 1.600.000 VND như tổng đầy đủ của tất cả đơn nguồn** nếu dòng quarantine có thể chứa doanh thu đáng kể. Dashboard cần hiển thị phạm vi dữ liệu đã đạt, trạng thái kiểm tra và thông báo số liệu chưa đủ khi ảnh hưởng trọng yếu.

### 9.3. Ví dụ quy tắc kiểm tra bằng SQL

Các câu SQL dưới đây minh họa **kiểm tra bảng đã chuẩn hóa**; tên bảng và cú pháp có thể cần điều chỉnh cho hệ quản trị dữ liệu đang dùng.

Kiểm tra mã đơn nguồn trùng trong bảng trạng thái hiện hành:

```sql
SELECT
    source_system,
    source_order_id,
    COUNT(*) AS record_count
FROM curated_order_current
GROUP BY source_system, source_order_id
HAVING COUNT(*) > 1;
```

Kiểm tra các giá trị trạng thái ngoài miền hợp lệ hoặc bị thiếu:

```sql
SELECT order_id, order_status
FROM curated_order_current
WHERE order_status IS NULL
   OR order_status NOT IN ('pending', 'completed', 'cancelled');
```

Kiểm tra khóa cửa hàng không tồn tại và số tiền bất hợp lệ:

```sql
SELECT o.order_id, o.store_id, o.gross_amount_vnd
FROM curated_order_current AS o
LEFT JOIN dim_store AS s
    ON o.store_id = s.store_id
WHERE o.store_id IS NULL
   OR s.store_id IS NULL
   OR o.gross_amount_vnd IS NULL
   OR o.gross_amount_vnd < 0;
```

Đoạn nối trên giả định `dim_store` có **một dòng cho mỗi `store_id`**. Với dimension có lịch sử nhiều phiên bản, cần kiểm tra khóa thay thế và khoảng hiệu lực, tránh tạo kết quả nhân dòng khi nối. Ngoài ra, kiểm tra tổng doanh thu theo kỳ trước và sau phép nối, và so với báo cáo nguồn đã xác nhận.

Một bảng kết quả kiểm tra có thể gồm `check_id`, `batch_id`, `table_name`, `failed_count`, `failed_amount_vnd`, `owner`, `checked_at_utc`, `status`. Đo cả số lượng dòng lỗi và giá trị tiền bị ảnh hưởng.

## 10. Áp dụng quy ước với Excel, Power BI, Tableau và Looker

| Công cụ | Thực hành phù hợp | Lỗi cần tránh |
|---|---|---|
| **Excel** | Khi nhập CSV, xác định cột mã là Text; định dạng ngày/tiền theo locale; dùng Data Validation cho danh mục nhập tay | Mất số 0 đầu, ngày tự đổi, người dùng nhập trạng thái khác nhau |
| **Power Query / Power BI** | Chỉ định kiểu cột và locale khi parse; dùng bảng mapping; xác nhận quan hệ và cardinality; tạo measure KPI từ dữ liệu đã chuẩn | Dùng “Changed Type” tự động khiến mã bị chuyển số; measure tính tiền từ chuỗi |
| **Tableau** | Khai báo data type, relationships và calculated fields phù hợp; dùng nguồn đã kiểm tra; đặt alias hiển thị không thay đổi khóa nguồn | Nối các bảng khác grain, dùng alias trực quan để che giá trị nguồn không hợp lệ |
| **Looker** | Khai báo dimension/measure và quan hệ grain theo mô hình; tận dụng bảng chuẩn/mapping từ tầng dữ liệu; phân quyền và kiểm thử Explore | Coi format hiển thị là chuẩn hóa dữ liệu; đếm trùng từ join một–nhiều |

Ví dụ thao tác với Power Query:

1. **Nhập nguồn với ý thức về kiểu:** mã đơn/mã cửa hàng phải là Text trước các bước tự động chuyển kiểu.
2. **Parse bằng locale đã xác nhận:** với POS, dùng quy tắc ngày/tháng/năm và phân cách số phù hợp; với WEB, parse timestamp ISO UTC.
3. **Tham chiếu mapping:** nối bằng cặp (`source_system`, `source_store_code`), tìm giá trị không khớp để đưa vào ngoại lệ.
4. **Đặt kiểu đích có kiểm soát:** số tiền kiểu thập phân chính xác khi phù hợp, ngày là Date, timestamp là DateTimeZone/UTC theo khả năng công cụ.
5. **Tách dữ liệu đạt và dữ liệu lỗi:** công bố bảng chuẩn kèm báo cáo ngoại lệ, không chỉ lọc bỏ các dòng lỗi.
6. **Kiểm tra trước refresh chính thức:** đối chiếu số dòng, số tiền, khóa và miền giá trị.

Với Excel, có thể lưu các danh mục và bảng mapping ở sheet có kiểm soát. Với hệ thống lớn, nên quản lý ở cơ sở dữ liệu hoặc quy trình dữ liệu tập trung; Excel/Power BI/Tableau/Looker dùng chung định nghĩa đã chuẩn. Nền tảng nào cũng cần **người sở hữu nghiệp vụ và lịch sử thay đổi**.

## 11. Các nhóm kiểm tra dữ liệu phải được tự động hóa

| Nhóm kiểm tra | Ví dụ | Xử lý khi không đạt |
|---|---|---|
| **Schema** | Thiếu `store_id`, đổi kiểu `gross_amount_vnd` từ số sang Text | Báo thay đổi hợp đồng; chặn hoặc chuyển luồng kiểm tra |
| **Completeness** | `order_id` hay `order_event_at_utc` rỗng | Quarantine nếu là trường bắt buộc |
| **Uniqueness** | Trùng khóa cặp nguồn trong snapshot hiện hành | Phân tích trùng nguồn hay lỗi nạp |
| **Domain/format** | Trạng thái `finished` chưa được ánh xạ; mã tiền tệ lạ | Chờ xác nhận mapping/miền hợp lệ |
| **Referential integrity** | `store_id` không tồn tại trong dimension đúng phiên bản | Kiểm tra mapping, dữ liệu đến muộn và khóa |
| **Range/cross-field** | Tiền âm không hợp lệ cho dòng bán; `end_date < start_date` | Kiểm tra loại giao dịch và logic nguồn |
| **Timeliness** | Bản cập nhật mới nhất trễ hơn SLO | Cảnh báo dữ liệu cũ trên dashboard |
| **Reconciliation** | Chênh tổng tiền POS với bảng đã chuẩn hóa | Dừng công bố nếu vượt ngưỡng trọng yếu |

Không nên viết một quy tắc “mọi tiền âm là sai” cho toàn hệ thống: giá trị âm có thể là nghiệp vụ hợp lệ với hoàn hàng, điều chỉnh hoặc bút toán kế toán. Quy tắc phải **gắn với loại bản ghi, trạng thái và cách ghi nhận**.

### Mẫu bảng kiểm soát chất lượng theo batch

| batch_id | Tổng raw | Đạt | Quarantine | Tỷ lệ đạt | Chênh tiền đã đối soát | Kết luận |
|---|---:|---:|---:|---:|---|---|
| `B-20261215-01` | 4 | 3 | 1 | 75% | Chưa thể chốt do dòng 4 | Chưa công bố tổng đầy đủ |

Tỷ lệ đạt ở đây = `3 / 4 = 75%`, **không phải mục tiêu chất lượng** cho sản xuất. Nếu dòng lỗi có giá trị tiền lớn, tác động có thể nghiêm trọng hơn tỷ lệ số dòng. Nên quy định ngưỡng theo **mức trọng yếu nghiệp vụ**, và lưu số lượng cùng giá trị lỗi.

## 12. Quản lý phiên bản, trách nhiệm và thay đổi quy ước

Quy ước dữ liệu có thể thay đổi khi mở rộng kênh bán hoặc hệ thống nguồn. Ví dụ thêm `partially_refunded` vào `order_status`, thay bảng mã cửa hàng hoặc bổ sung `currency_code` cho giao dịch quốc tế. Đó là **thay đổi hợp đồng dữ liệu** cần được đánh giá tác động tới dashboard và KPI.

| Vai trò | Trách nhiệm |
|---|---|
| **Business owner / chủ KPI** | Xác nhận ý nghĩa trường, miền hợp lệ và tác động đến KPI |
| **Data owner/steward** | Quản lý mã, bảng ánh xạ, dữ liệu thiếu/sai và ngoại lệ |
| **Data engineer** | Triển khai chuyển kiểu, ánh xạ, lưu raw, kiểm tra và pipeline |
| **BI developer** | Dùng đúng mô hình chuẩn, kiểm thử dashboard, thông báo thay đổi cách tính |
| **IT/bảo mật** | Kiểm soát quyền truy cập và xử lý dữ liệu nhạy cảm |

Quy trình thay đổi tối thiểu:

1. Ghi đề xuất, lý do, trường/bảng liên quan và ngày mong muốn áp dụng.
2. Phân tích bảng, công thức, dashboard và người dùng đang phụ thuộc.
3. Xác nhận với chủ KPI, data owner và các vai trò chịu ảnh hưởng.
4. Cập nhật từ điển, hợp đồng và bảng mapping kèm **phiên bản/ngày hiệu lực**.
5. Chạy kiểm tra trên dữ liệu mẫu và dữ liệu lịch sử bị tác động; kiểm thử hồi quy.
6. Triển khai có kế hoạch tương thích hoặc chuyển đổi dữ liệu; thông báo cách diễn giải số liệu trước/sau.
7. Giám sát lô dữ liệu đầu sau triển khai, có phương án quay lại nếu phát hiện lỗi.

Thay tên vật lý một trường đang được dùng là thay đổi có thể làm gãy truy vấn, workbook, measure hoặc dashboard. Khi cần đổi tên, có thể duy trì alias/lớp tương thích tạm thời, công bố thời hạn chuyển đổi rồi loại bỏ theo quy trình. **Không sửa âm thầm tên, kiểu hoặc ý nghĩa trường trong mô hình đang sản xuất.**

## 13. Những lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Mã `000175` bị ép thành 175 | Không nối được dữ liệu hoặc nhầm thực thể | Đặt kiểu Text ở điểm nhập và kiểm tra dữ liệu gốc |
| Đồng nhất mã `01` từ hai hệ thống | Gộp nhầm đơn/khách/cửa hàng | Dùng khóa có phạm vi nguồn hoặc bảng đối chiếu chuẩn |
| Tự động parse ngày theo locale máy người chạy | Lệch ngày/tháng, sai báo cáo kỳ | Cấu hình locale và múi giờ theo nguồn |
| Dùng FLOAT cho tiền hoặc làm tròn ở từng bước | Lệch tổng sau tính toán | Kiểu thập phân chính xác và quy tắc làm tròn đã duyệt |
| Trộn `15` và `0.15` cho tỷ lệ 15% | Biểu đồ sai gấp 100 lần | Hợp đồng thang 0–1, chỉ nhân khi hiển thị |
| Gộp `NULL`, `0` và `unknown` | Che thiếu dữ liệu, sai trung bình và KPI | Định nghĩa rõ từng ý nghĩa và quy tắc hiển thị |
| Thay mọi trạng thái lạ bằng `completed` | Phóng đại doanh số | Mapping có kiểm soát, quarantine giá trị chưa xác nhận |
| Nối bảng bằng tên hoặc sai grain | Nhân dòng, nhân doanh thu | Khóa ổn định, kiểm tra cardinality và tổng trước/sau join |
| Xóa mọi dòng không hợp lệ | Tổng nhìn “sạch” nhưng thiếu số liệu | Giữ raw, quarantine, báo lượng và giá trị ngoại lệ |
| Chỉ chuẩn hóa nhãn trên dashboard | Nguồn và KPI vẫn sai, các báo cáo mâu thuẫn | Chuẩn hóa ở tầng dữ liệu và từ điển chung |

## 14. Bài thực hành: xây hợp đồng cho dữ liệu đơn hàng

**Tình huống giả định:** Một nhóm BI hợp nhất đơn hiện hành của POS và WEB để lên dashboard doanh thu theo ngày và cửa hàng. Bản dữ liệu nguồn được cung cấp dưới dạng Text để tránh mất mã:

| Dòng | source_system | source_order_id | source_store_code | event_time_text | status_text | amount_text |
|---:|---|---|---|---|---|---|
| 1 | POS | `000052` | `CN01` | `15/12/2026 10:00` | `Đã giao` | `230.000` |
| 2 | POS | `000053` | `CN02` | `15/12/2026 10:05` | `Hủy` | `0` |
| 3 | WEB | `000052` | `CH_01` | `2026-12-15T03:10:00Z` | `complete` | `120000` |
| 4 | POS | `000054` | `CN-99` | `15/12/2026 10:15` | `Đã giao` | `90.000` |
| 5 | POS | `000055` | `CN01` | `15/12/2026 10:20` | `Xong?` | `150.000` |

**Giả định đã được nghiệp vụ xác nhận:**

- POS dùng `dd/MM/yyyy HH:mm` theo giờ Việt Nam và dấu chấm để tách hàng nghìn VND; WEB dùng ISO UTC và số nguyên VND.
- `CN01` và `CH_01` ánh xạ `ST-001`; `CN02` ánh xạ `ST-002`; chưa có ánh xạ cho `CN-99`.
- `Đã giao` và `complete` → `completed`; `Hủy` → `cancelled`; chưa biết `Xong?` có nghĩa gì.
- Giá trị `amount_text` của một đơn hiện hành không âm. Chỉ cộng các đơn `completed` đã đạt kiểm tra để tính **tổng giá trị đơn hoàn tất trong tập được chấp nhận**; đây không mặc định là KPI doanh thu thuần.

**Nhiệm vụ:**

1. Đề xuất tên và kiểu đích cho bảy trường nguồn, bổ sung `store_id`, `order_event_at_utc` và `business_date`; viết miền hợp lệ cho `order_status`.
2. Xác định khóa nào có thể định danh duy nhất một đơn trong hai hệ thống; giải thích vì sao không thể chỉ dùng `source_order_id`.
3. Chuyển ba dòng hợp lệ đầu thành dạng chuẩn; nêu cách tính ngày nghiệp vụ và thời điểm UTC.
4. Đánh dấu những dòng cần quarantine, mỗi dòng cần một **mã lỗi và hành động xử lý**; không xóa dữ liệu raw.
5. Tính số dòng đạt, số dòng lỗi và tổng tiền của các đơn `completed` đã được chấp nhận. Đề xuất hai kiểm tra tự động cần bổ sung trước khi làm dashboard.

### Gợi ý tự đối chiếu

- Khóa logic của đơn từ hai nguồn là cặp (`source_system`, `source_order_id`): `POS/000052` khác `WEB/000052`. Có thể cấp `order_id` chuẩn và lưu mapping hai chiều.
- Dòng 1: `store_id = ST-001`, `order_event_at_utc = 2026-12-15T03:00:00Z`, `business_date = 2026-12-15`, `completed`, `amount = 230000`.
- Dòng 2: `store_id = ST-002`, `2026-12-15T03:05:00Z`, `cancelled`, `amount = 0`. Dòng 3: `store_id = ST-001`, `2026-12-15T03:10:00Z`, `completed`, `amount = 120000`.
- Dòng 4 cần quarantine vì `CN-99` chưa được ánh xạ; dòng 5 vì `Xong?` chưa có ý nghĩa được phê duyệt. Không đoán `Xong? = completed`.
- Tổng **5 raw = 3 đạt + 2 quarantine**. Tổng giá trị của đơn hoàn tất trong tập được chấp nhận: `230000 + 120000 = 350000 VND`. Đây **không phải tổng chắc chắn của toàn bộ nguồn** vì còn hai dòng ngoại lệ.
- Các kiểm tra hữu ích: duy nhất theo cặp nguồn/mã đơn, khóa cửa hàng tồn tại, miền trạng thái hợp lệ, parse thời gian/tiền đúng locale, kiểm đếm và đối soát số tiền theo batch.

## 15. Checklist trước khi đưa dữ liệu chuẩn vào mô hình BI

- [ ] Mỗi trường có tên thống nhất, định nghĩa rõ và phù hợp **grain** của bảng.
- [ ] Mã định danh lưu dạng Text nếu mang ý nghĩa mã; giữ số 0 đầu và quy tắc chữ hoa/thường.
- [ ] Đã công bố kiểu, đơn vị, locale, timezone và cách biểu diễn `NULL` / 0 / giá trị chưa biết.
- [ ] Mã nguồn có phạm vi duy nhất rõ ràng, ánh xạ được tới mã chuẩn; khóa nối bảng không dựa vào tên dễ đổi.
- [ ] Mỗi trường phân loại có miền giá trị chuẩn, bảng mapping, người duyệt và ngày hiệu lực.
- [ ] Phép parse ngày giờ, số tiền và tỷ lệ sử dụng **quy tắc xác nhận từ nguồn**, không để công cụ tự đoán.
- [ ] Có kiểm tra schema, bắt buộc, duy nhất, khóa ngoại, giá trị hợp lệ, phạm vi, độ trễ và đối soát.
- [ ] Dòng lỗi được lưu ở quarantine với lý do, nguồn, batch và người xử lý; không âm thầm loại bỏ.
- [ ] Có từ điển/hợp đồng dữ liệu và lịch sử phiên bản, cho phép truy vết từ KPI và dashboard về trường nguồn.
- [ ] Dashboard hiển thị kỳ dữ liệu, ngày cập nhật, trạng thái chất lượng và giới hạn của số liệu nếu chưa đủ.

**Quy ước dữ liệu là một phần của quản trị BI, không chỉ là thao tác làm sạch.** Khi tên trường rõ nghĩa, kiểu phản ánh đúng đơn vị, định danh ổn định và miền giá trị được kiểm soát, các phép nối và KPI mới có cơ sở đáng tin cậy. Khi có sự thay đổi, duy trì hợp đồng, kiểm thử và truy vết giúp Excel, Power BI, Tableau hay Looker báo cáo nhất quán qua nhiều nguồn và nhiều kỳ.
