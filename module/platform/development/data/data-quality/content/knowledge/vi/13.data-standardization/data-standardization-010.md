# Xử lý giá trị thiếu và giá trị thay thế trong bước làm sạch

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **giá trị thiếu (missing)**, **không xác định (unknown)**, **không áp dụng (not applicable)**, **bị che giấu (redacted)**, **không hợp lệ (invalid)** và **giá trị có thật bằng 0**.
2. Xác định vì sao `NULL`, chuỗi rỗng, khoảng trắng, `N/A`, `UNKNOWN`, `0`, `-1` và ngày mặc định không được tự động coi là tương đương.
3. Thiết kế **chính sách thay thế theo từng trường và hợp đồng nguồn**, phân biệt việc chuẩn hóa cách hiển thị với việc suy đoán giá trị nghiệp vụ.
4. Giữ **giá trị gốc**, loại thiếu, quy tắc thay thế, phiên bản quy tắc, cờ giá trị suy diễn và bằng chứng đối chiếu để quá trình làm sạch có thể được kiểm chứng.
5. Viết **PostgreSQL** để profile dữ liệu thiếu, kiểm tra định dạng trước khi ép kiểu, thay thế có điều kiện, cách ly bản ghi lỗi và đo tác động của từng phép thay thế.
6. Viết **Java 17** thực hiện cùng chính sách bằng kiểu dữ liệu an toàn, bảo toàn mã định danh và số tiền chính xác.
7. Đánh giá ảnh hưởng của imputation đến **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, xây metric/SLO, bài kiểm thử và quy trình xử lý ngoại lệ.

## 1. Vì sao một giá trị “đã được điền” chưa chắc là dữ liệu tốt?

Trong module **DATA_QUALITY**, chất lượng dữ liệu không chỉ nằm ở việc mọi ô đều có giá trị. Nếu pipeline tự điền một số tiền thiếu bằng `0`, bản ghi có thể vượt qua `NOT NULL` nhưng lại làm tổng doanh thu sai. Nếu pipeline điền mọi mã khách hàng trống bằng `UNKNOWN`, hàng nghìn đối tượng khác nhau có thể bị ghép thành **cùng một khách hàng giả**.

Xét hai đơn hàng:

~~~text
Đơn A: order_id="O101", amount_vnd="0"
Đơn B: order_id="O102", amount_vnd=NULL
~~~

Đơn A **có giá trị tiền bằng 0 được cung cấp**; điều này có thể hợp lệ nếu hợp đồng cho phép đơn miễn phí. Đơn B **không có số tiền được cung cấp**. Chúng không tương đương về mặt ngữ nghĩa:

- Giá trị `0` có thể là **bằng chứng** đơn miễn phí.
- Giá trị `NULL` có thể do nguồn chưa thu thập, dữ liệu chưa về, bị lỗi mapping hoặc bị che bởi quyền truy cập.
- Nếu đổi NULL thành 0 rồi xóa cờ nguồn gốc, người dùng không thể phân biệt “đơn miễn phí” với “đơn chưa xác minh tiền”.
- Nếu thay tất cả NULL bằng chuỗi `"N/A"`, kết quả chỉ là **một chuỗi không rỗng**, chưa chứng minh quy tắc nghiệp vụ được đáp ứng.

**Thông điệp chính:** làm sạch tốt không phải cố điền kín mọi trường; đó là **chọn hành động phù hợp với ý nghĩa của sự thiếu hụt, mức độ tin cậy và rủi ro nghiệp vụ**, rồi đo và ghi lại tác động.

### 1.1. Sáu chiều DATA_QUALITY cùng chịu ảnh hưởng

| Chiều | Nếu xử lý thiếu sai | Kiểm soát cần có |
|---|---|---|
| **Đầy đủ (completeness)** | Chỉ số 100% sau khi điền mặc định che tỷ lệ thiếu ban đầu | Đo raw completeness và coverage nguồn–đích |
| **Hợp lệ (validity)** | `"N/A"` được ép vào trường số hoặc ngày không tồn tại | Phân loại placeholder; parse nghiêm ngặt |
| **Chính xác (accuracy)** | Điền `amount=0` dù không có chứng từ | Chỉ suy diễn nếu có bằng chứng hoặc hợp đồng |
| **Nhất quán (consistency)** | Một nguồn hiểu `NULL` là không áp dụng, nguồn khác hiểu chưa biết | Mapping ngữ nghĩa theo source/schema version |
| **Duy nhất (uniqueness)** | Mọi khách thiếu ID đều nhận `"UNKNOWN"` | Không thay ID bắt buộc bằng khóa giả dùng chung |
| **Kịp thời (timeliness)** | Dữ liệu chờ tham chiếu quá hạn vẫn được coi đã hoàn tất | Theo dõi trạng thái pending và tuổi ngoại lệ |

Một trường có thể trở nên **không NULL** nhưng chất lượng **accuracy và completeness thực tế không tăng**. Vì thế phải phân biệt **có giá trị để hiển thị** với **có giá trị được nguồn xác minh**.

## 2. Phân loại đúng những thứ thường bị gọi chung là “thiếu”

### 2.1. Bảy tình trạng khác nhau

| Tình trạng | Ví dụ | Điều cần hiểu | Hành động có thể phù hợp |
|---|---|---|---|
| **SQL NULL** | `customer_id IS NULL` | Cơ sở dữ liệu không có giá trị ở ô này; chưa biết tại sao | Xem quy tắc bắt buộc, nguồn và lý do |
| **Rỗng/blank** | `""`, `"   "` | Chuỗi có thể coi là thiếu theo hợp đồng | Chuẩn hóa sang NULL có dấu vết |
| **Sentinel/placeholder** | `"N/A"`, `"UNKNOWN"`, `"-1"` | Giá trị đặc biệt do nguồn hoặc nhập liệu quy ước | Chỉ diễn giải khi contract đã xác nhận |
| **UNKNOWN** | Quốc gia chưa xác minh | Có giá trị cần biết nhưng chưa có chứng cứ | PENDING/HOLD; không tự đoán |
| **NOT_APPLICABLE** | `return_reason` của đơn chưa từng hoàn trả | Thuộc tính không có ý nghĩa ở trường hợp này | Không tính là vi phạm completeness áp dụng |
| **REDACTED / WITHHELD** | Số định danh bị ẩn vì quyền truy cập | Dữ liệu có thể tồn tại nhưng bị hạn chế | Tôn trọng phân quyền, không tự khôi phục |
| **INVALID / PARSE_FAILED** | `"12.34"` với quy ước nghìn bằng dấu chấm | Có chuỗi đầu vào, nhưng không chuyển được an toàn | Giữ raw, báo lỗi; không tự coi là thiếu |

**Một số giá trị không được tự phân loại:**

- `"0"` có thể là **số tiền hợp lệ**, **mã khuyến mãi hợp lệ** hoặc một sentinel do nguồn định nghĩa. Phải xem tên trường và hợp đồng.
- `-1` có thể là **giá trị đo hợp lệ** (ví dụ nhiệt độ) nhưng cũng có thể là mã “chưa biết” trong một nguồn khác.
- Chuỗi `"UNKNOWN"` có thể là **tên nhãn hiển thị chính thức** trong một hệ thống, không nhất thiết là dữ liệu lỗi.
- `1970-01-01` hoặc `1900-01-01` đôi khi được dùng làm ngày mặc định; cũng có thể là ngày thật. Không đổi sang NULL nếu chưa xác minh.
- Dữ liệu **chưa đến pipeline** không xuất hiện thành hàng có NULL; chỉ đối soát với manifest/nguồn kỳ vọng mới phát hiện được.

### 2.2. Phân biệt “không có trường” với “trường có NULL”

Trong JSON hoặc các sự kiện cấu trúc, hai payload khác nhau:

~~~json
{"order_id": "O101"}
{"order_id": "O101", "discount_vnd": null}
~~~

Có nguồn quy định cả hai đều biểu thị “không có giảm giá”; có nguồn phân biệt **field chưa gửi** với **giá trị đã được xác nhận là không biết**. Pipeline cần giữ `field_present` hoặc trạng thái tương đương nếu điều đó ảnh hưởng nghiệp vụ.

Đối với cập nhật từng phần (*partial update*), field vắng mặt còn có thể nghĩa là **không thay đổi giá trị hiện hành**, trong khi field hiện diện với NULL có thể nghĩa là **xóa giá trị**. Tự `COALESCE` hoặc gộp cả hai trường hợp sẽ làm sai cập nhật.

### 2.3. Thiếu giá trị và thiếu bản ghi là hai bài toán

- **Field-level missing:** một order có hàng nhưng thiếu `customer_id`.
- **Record-level missing:** hệ thống nguồn kỳ vọng 1.000 order nhưng đích chỉ có 980; 20 order không xuất hiện dưới dạng hàng chứa NULL.

Không thể phát hiện 20 order bị mất chỉ bằng `COUNT(*) FILTER (WHERE customer_id IS NULL)`. Cần manifest, khóa nguồn hoặc danh sách ID kỳ vọng và đối soát nguồn–đích.

## 3. Giá trị thiếu không nên được hiểu giống nhau ở mọi trường

### 3.1. Chính sách theo vai trò nghiệp vụ của trường

| Trường | Có thể thay bằng gì? | Cần tránh | Hành động minh họa |
|---|---|---|---|
| `order_id` bắt buộc | **Không tự thay bằng ID giả** | `UNKNOWN`, random UUID rồi coi là đơn gốc | REJECT/HOLD, yêu cầu nguồn |
| `customer_id` bắt buộc | Chỉ resolve qua crosswalk có bằng chứng | Gộp tất cả NULL vào một khách | HOLD/REJECT |
| `gross_amount_vnd` bắt buộc | Không suy ra 0 khi thiếu | Giả mạo doanh thu bằng mặc định | REJECT/HOLD |
| `discount_vnd` | 0 **nếu nguồn quy định null = không giảm giá** | Áp dụng cùng mặc định cho mọi nguồn | Default có cờ/phiên bản |
| `channel_code` tùy chọn | Label hiển thị “CHƯA XÁC ĐỊNH” | Ghi đè NULL thành WEB/POS khi chưa biết | Giữ fact NULL, có label dự phòng |
| `promo_code` tùy chọn | NULL khi contract định nghĩa blank/N/A = không dùng mã | Coi mã `"0"` là thiếu nếu nó hợp lệ | Giữ code string `"0"` |
| `country_code` đăng ký | Mapping có version từ alias được phê duyệt | Tự điền quốc gia theo IP/sở thích | UNKNOWN/HOLD |
| `event_at` bắt buộc | Không thay bằng `NOW()` nếu cần event time thật | Làm latency/snapshot sai | REJECT/HOLD; giữ ingest time riêng |

**Chính sách phải gắn với `source_system`, `schema_version` và điều kiện áp dụng.** Một nguồn dùng NULL discount để nói “không giảm giá”; nguồn khác dùng NULL để nói “chưa nhận được thông tin giảm giá”. Hai nguồn không được dùng chung phép điền 0 nếu ngữ nghĩa khác nhau.

### 3.2. Nhóm trường thường không nên suy đoán

Đặc biệt thận trọng với:

- **ID khách hàng, mã tài khoản, số giấy tờ và khóa liên kết**.
- **Tiền, thuế, tỷ giá, số dư, nghĩa vụ thanh toán**.
- **Ngày giờ xảy ra sự kiện** hoặc mốc có tính pháp lý.
- **Trạng thái phê duyệt, quyền truy cập, chứng nhận**.
- Thuộc tính nhạy cảm và thông tin liên quan đến quyết định đối với cá nhân.

Đối với các trường này, thay bằng trung bình, giá trị phổ biến hoặc `UNKNOWN` chỉ để thỏa schema thường **không phù hợp**. Nếu cần tính toán tạm, phải phân biệt rõ **estimate/provisional** với **verified** và xem chính sách rủi ro.

### 3.3. Trường hiển thị có thể linh hoạt hơn trường dữ liệu thực

Một ứng dụng có thể hiển thị:

~~~text
channel_code          = NULL
channel_display       = "CHƯA XÁC ĐỊNH"
channel_display_filled= true
~~~

Đó là **fallback ở tầng trình bày**, không phải bằng chứng kênh thực là một kênh có mã `"CHƯA XÁC ĐỊNH"`. Không dùng label này làm khóa join, tập group nghiệp vụ có thẩm quyền hoặc nguồn tính KPI theo kênh nếu không mô tả chính sách riêng.

## 4. Trình tự làm sạch và thay thế đúng

Một pipeline khuyến nghị:

~~~mermaid
flowchart LR
    A["RAW bất biến + nguồn/manifest"] --> B["Profile và phân loại thiếu theo contract"]
    B --> C["Chuẩn hóa bề mặt, bảo toàn giá trị gốc"]
    C --> D["Kiểm tra shape rồi parse nghiêm ngặt"]
    D --> E["Kiểm tra required/domain/cross-field"]
    E --> F{"Có phép thay thế được phê duyệt?"}
    F -->|Có| G["Thay có điều kiện + ghi provenance"]
    F -->|Không| H["REJECT / HOLD / UNKNOWN"]
    G --> I["Đánh giá lại các quy tắc downstream"]
    I --> J["Đối soát, kiểm tra uniqueness và publish"]
    H --> K["Quarantine + SLA xử lý + audit"]
~~~

### Bước 1 — Giữ raw và đo thiếu trước khi điền

Lưu `raw_record_id`, `source_system`, `ingested_at`, `schema_version`, payload gốc hoặc tham chiếu bất biến, `source_snapshot_id`. Đếm NULL, blank, sentinel **trước** mọi `COALESCE`.

Nếu dữ liệu chưa tới đích, chỉ tập raw không đủ: đối soát `expected_event_id` theo manifest.

### Bước 2 — Chuẩn hóa bề mặt theo từng trường

Chỉ đổi cách biểu diễn được contract cho phép:

- `"  O101  "` → `"O101"` nếu khoảng trắng ASCII đầu/cuối không có nghĩa.
- `" web "` → `"WEB"` nếu channel không phân biệt hoa/thường.
- `""`, `"   "` → NULL nếu trường xem chuỗi trống là không cung cấp.
- `" N/A "` → **trạng thái cụ thể** nếu trường/source định nghĩa chính xác.

**Không tự xóa số 0 đầu** của ID, dấu thập phân, dấu nhóm nghìn hoặc tất cả dấu Unicode chỉ để tăng tỷ lệ parse.

### Bước 3 — Kiểm tra format và parse trước khi thay

Một chuỗi tiền `"12.34"` không theo ngữ pháp nghìn `"12.345"` phải được gắn `INVALID_FORMAT`, không tự coi là NULL để điền tiền trung bình.

Với timestamp, `2026-02-30` sai ngày lịch dù đúng shape; không thay thành ngày hôm nay. Phân biệt **missing input** với **invalid input** để quy trình sửa không bị nhầm.

### Bước 4 — Xác minh hợp đồng cho phép thay giá trị nào

Quyết định dựa trên:

1. Loại trường, nguồn, đối tượng, trạng thái nghiệp vụ.
2. Loại thiếu và nguyên nhân có bằng chứng.
3. Giá trị thay thế có **suy ra chắc chắn từ hợp đồng** không, hay chỉ là ước lượng?
4. Thay thế có ảnh hưởng **tổng tiền, khóa, FK, thời gian, quyền truy cập** không?
5. Có cần chủ sở hữu phê duyệt hay hard gate trước publish không?

Nếu thiếu chứng cứ, nên giữ `UNKNOWN` hoặc `HOLD` thay vì tự đoán.

### Bước 5 — Gắn cờ và ghi provenance

Một giá trị được thay nên có thông tin tối thiểu:

~~~text
field_name: discount_vnd
original_raw_value: NULL
clean_value: 0
missing_kind: SOURCE_NULL
replacement_method: CONTRACT_DEFAULT
replacement_rule_id: DQ-DISCOUNT-DEFAULT-01
rule_version: v1
source_contract: PORTAL_VN-v1
is_replaced: true
confidence: CONTRACT_CONFIRMED
observed_at: 2026-12-10T02:00:00Z
~~~

Với fallback ở màn hình:

~~~text
field_name: channel_code
clean_value: NULL
display_value: CHƯA XÁC ĐỊNH
display_fallback_applied: true
replacement_method: PRESENTATION_ONLY
~~~

Lưu **đúng mức thông tin cần thiết**, theo phân quyền và chính sách lưu trữ; không đổ dữ liệu nhạy cảm vào log công khai.

### Bước 6 — Kiểm tra lại sau thay thế

Một hàng đã nhận giá trị default có thể ảnh hưởng:

- `gross - discount`, tổng tiền, báo cáo.
- Consistency giữa status và các trường.
- Khóa join, uniqueness hoặc quan hệ cha–con.
- Quy tắc miền, ngưỡng SLO và thời gian.
- Phân loại PASS/UNKNOWN ở những quy tắc khác.

Do đó không đánh dấu toàn hàng `PASS` ngay khi một phép `COALESCE` hoàn thành. Phải **chạy lại các quy tắc liên quan trên giá trị kết quả** và giữ trạng thái nguồn ban đầu.

## 5. Giá trị thay thế: có nhiều cấp độ tin cậy

### 5.1. Contractual default — giá trị được định nghĩa bởi nguồn

Ví dụ nguồn `PORTAL_VN` có cam kết:

> Khi trường `discount_vnd` vắng mặt hoặc NULL ở đơn SALE, nghĩa là **không có khoản giảm giá**, tương đương số tiền giảm giá bằng 0 VND.

Trong phạm vi hợp đồng này, có thể tính `discount_vnd = 0` kèm cờ `discount_defaulted=true`. **Không tổng quát hóa** sang hệ thống thanh toán khác nếu nguồn đó sử dụng NULL vì chưa tính xong giảm giá.

### 5.2. Mapping từ danh mục hoặc từ nguồn authoritative

Ví dụ `country_raw = "Viet Nam"` → `country_code = "VN"` bằng danh mục được duyệt. Đây là **chuẩn hóa qua reference**, không phải suy đoán dựa trên tên gần giống.

Điều kiện:

- Một alias không có nhiều mapping mâu thuẫn cùng hiệu lực.
- Có owner, version, valid_from/valid_to nếu cần.
- Không tự đổi `"XX"` thành VN chỉ vì phần lớn hồ sơ thuộc Việt Nam.

### 5.3. Giá trị kế thừa theo quan hệ có bằng chứng

Ví dụ một dòng order item thiếu `currency`, nhưng hợp đồng nói **mọi item luôn cùng currency với order header đã xác minh**. Có thể điền từ header khi:

- FK item→header đúng identity.
- Header có currency đã được xác minh.
- Nguồn nói item không được có currency khác.
- Khoảng thời gian hiệu lực và phiên bản phù hợp.

Nếu item có thể thanh toán nhiều currency, phép kế thừa này **không an toàn**.

### 5.4. Statistical imputation — giá trị ước lượng

Ví dụ thay tuổi thiếu bằng median hoặc dự đoán từ mô hình. Đây là **ước lượng thống kê**, không phải giá trị nguồn có thẩm quyền. Có thể hữu ích cho mô hình phân tích theo chính sách, nhưng cần:

- Tập học/validation phù hợp, tránh **data leakage**.
- Phân tích mức độ thiếu và khả năng thiếu không ngẫu nhiên.
- Cờ imputed, version mô hình, nhóm mẫu và sai số.
- Kiểm thử tác động tới phân phối, nhóm đối tượng và quyết định downstream.
- Không tự đưa ước lượng vào bản ghi tài chính/pháp lý như giá trị thật.

**Imputation không phục hồi tự động “sự thật bị thiếu”.** Trong nhiều trường hợp, chính sách đúng là giữ NULL và tính aggregate trên tập đủ điều kiện, kèm mức độ bao phủ.

### 5.5. Display fallback — chỉ dành cho giao diện

Ví dụ mã kênh chưa biết thì hiển thị “CHƯA XÁC ĐỊNH”. Giá trị được thay **ở presentation layer**, trong khi fact vẫn là NULL. Đây thường là lựa chọn ít rủi ro hơn tự gán `WEB` hoặc `POS` cho một giao dịch.

## 6. Bộ dữ liệu ví dụ: 12 đơn hàng từ một nguồn

Giả sử nguồn `PORTAL_VN` phát bảng **một hàng cho mỗi đơn SALE hiện hành**. Chúng ta đánh giá một batch chưa có duplicate business key; trong production vẫn phải kiểm tra uniqueness giữa các batch.

Hợp đồng minh họa:

- `order_id` và `customer_id`: **bắt buộc**, là chuỗi; không tự điền ID.
- `gross_vnd_raw`: bắt buộc; chấp nhận số nguyên VND dưới dạng `"250000"` hoặc nhóm nghìn `"250.000"`; **0 hợp lệ** cho đơn miễn phí.
- `discount_vnd_raw`: nguồn quy ước **NULL/blank = không giảm giá**, tức 0 VND; giá trị có thật phải là số nguyên không âm và **không vượt gross**.
- `channel_raw`: tùy chọn; `NULL`, blank và `"N/A"` nghĩa là **kênh chưa được cung cấp**. Chỉ mã `WEB`, `APP`, `POS` được xác minh; thiếu channel được hiển thị “CHƯA XÁC ĐỊNH”, nhưng `channel_code` vẫn NULL.
- `promo_raw`: tùy chọn; blank và `"N/A"` nghĩa là **không có mã khuyến mãi**; `"0"` là **mã chuỗi hợp lệ**, không được tự coi là số 0 hay thiếu.
- Khoảng trắng ASCII đầu/cuối được phép bỏ theo hợp đồng; không tự xóa số 0 đầu hoặc đổi mã customer.

### 6.1. Dữ liệu đầu vào

| raw_id | order_id | customer_id | gross_vnd_raw | discount_vnd_raw | channel_raw | promo_raw |
|---|---|---|---|---|---|---|
| R01 | `" O101 "` | C01 | `"100000"` | `"0"` | `" WEB "` | NULL |
| R02 | O102 | C02 | `"250.000"` | NULL | APP | `" N/A "` |
| R03 | O103 | NULL | `"50000"` | `"0"` | WEB | NULL |
| R04 | `"   "` | C04 | `"40000"` | NULL | WEB | NULL |
| R05 | O105 | C05 | NULL | `"0"` | WEB | NULL |
| R06 | O106 | C06 | `"12.34"` | `"0"` | WEB | NULL |
| R07 | O107 | C07 | `"0"` | `"0"` | `""` | NULL |
| R08 | O108 | C08 | `"80000"` | `"-1000"` | POS | NULL |
| R09 | O109 | C09 | `"90000"` | `"100000"` | WEB | NULL |
| R10 | O110 | C10 | `"120000"` | `"10000"` | `" N/A "` | SPRING |
| R11 | O111 | C11 | `"300000"` | NULL | POS | `"   "` |
| R12 | O112 | C12 | `"200000"` | `"10000"` | WEB | `"0"` |

Trong bảng, `raw_id` là **ID kỹ thuật của hàng nhận vào**, không phải business order ID. Cột `promo_raw` ở R12 chứa ký tự `0`; không có cơ sở để gọi đó là missing vì contract nói mã chuỗi này hợp lệ.

### 6.2. Phân loại mong đợi trước khi viết SQL

| raw_id | Kết quả | Lý do hoặc phép xử lý |
|---|---|---|
| R01 | **ACCEPT** | Trim order ID và channel; discount 0 nguồn cung cấp |
| R02 | **ACCEPT** | Gross 250.000 VND; discount NULL → 0 theo contract; promo N/A → không mã |
| R03 | **REJECT_MISSING_CUSTOMER_ID** | Không tự gán customer giả |
| R04 | **REJECT_MISSING_ORDER_ID** | Chuỗi blank là thiếu khóa bắt buộc |
| R05 | **REJECT_MISSING_GROSS** | Không tự gán gross 0 |
| R06 | **REJECT_GROSS_FORMAT** | `12.34` không đúng nhóm nghìn |
| R07 | **ACCEPT** | Gross 0 có thật; channel thiếu nên chỉ fallback label |
| R08 | **REJECT_DISCOUNT_FORMAT** | Dấu âm trái ngữ pháp nguồn |
| R09 | **REJECT_DISCOUNT_GT_GROSS** | Giảm giá lớn hơn gross |
| R10 | **ACCEPT** | Channel N/A → code NULL, display fallback |
| R11 | **ACCEPT** | Discount NULL → 0; promo blank → không mã |
| R12 | **ACCEPT** | Giữ promo code `"0"` như chuỗi hợp lệ |

Có **6 ACCEPT và 6 REJECT**. Trong sáu bản được chấp nhận:

- **2** bản điền `discount=0` từ contract (**R02, R11**).
- **2** bản cần label channel dự phòng (**R07, R10**).
- **1** bản có `gross=0` **do nguồn thực sự cung cấp** (**R07**).
- **1** bản có `promo_code="0"` hợp lệ (**R12**).

### 6.3. Đối soát tổng tiền trên phần được phép công bố

| raw_id | Gross VND | Discount VND | Net VND |
|---|---:|---:|---:|
| R01 | 100.000 | 0 | 100.000 |
| R02 | 250.000 | 0 (theo contract) | 250.000 |
| R07 | 0 | 0 | 0 |
| R10 | 120.000 | 10.000 | 110.000 |
| R11 | 300.000 | 0 (theo contract) | 300.000 |
| R12 | 200.000 | 10.000 | 190.000 |
| **Tổng** | **970.000** | **20.000** | **950.000** |

Không được tính R03–R06, R08–R09 vào tổng đã công bố. **Không nên gọi 950.000 VND là “tổng tiền đúng thực tế” chỉ vì phép cộng đúng**: accuracy của doanh thu vẫn cần đối soát với chứng từ và nguồn authoritative.

## 7. PostgreSQL: tạo bảng raw và profile tình trạng thiếu

Ví dụ sử dụng **PostgreSQL** với bảng tạm. Các hàng intentionally giữ NULL, blank, sentinel và dữ liệu sai để kiểm tra. Tên bảng chỉ dành cho bài thực hành; không ghi thêm bất kỳ file cấu hình nào.

### 7.1. Tạo dữ liệu

~~~sql
CREATE TEMP TABLE dq_missing_raw_orders (
    raw_id TEXT PRIMARY KEY,
    order_id_raw TEXT,
    customer_id_raw TEXT,
    gross_vnd_raw TEXT,
    discount_vnd_raw TEXT,
    channel_raw TEXT,
    promo_raw TEXT
);

INSERT INTO dq_missing_raw_orders VALUES
 ('R01',' O101 ','C01','100000','0',' WEB ',NULL),
 ('R02','O102','C02','250.000',NULL,'APP',' N/A '),
 ('R03','O103',NULL,'50000','0','WEB',NULL),
 ('R04','   ','C04','40000',NULL,'WEB',NULL),
 ('R05','O105','C05',NULL,'0','WEB',NULL),
 ('R06','O106','C06','12.34','0','WEB',NULL),
 ('R07','O107','C07','0','0','',NULL),
 ('R08','O108','C08','80000','-1000','POS',NULL),
 ('R09','O109','C09','90000','100000','WEB',NULL),
 ('R10','O110','C10','120000','10000',' N/A ','SPRING'),
 ('R11','O111','C11','300000',NULL,'POS','   '),
 ('R12','O112','C12','200000','10000','WEB','0');
~~~

### 7.2. Đo missing trên RAW trước mọi thay thế

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE order_id_raw IS NULL
           OR BTRIM(order_id_raw) = ''
    ) AS missing_order_id_rows,
    COUNT(*) FILTER (
        WHERE customer_id_raw IS NULL
           OR BTRIM(customer_id_raw) = ''
    ) AS missing_customer_id_rows,
    COUNT(*) FILTER (
        WHERE gross_vnd_raw IS NULL
           OR BTRIM(gross_vnd_raw) = ''
    ) AS missing_gross_rows,
    COUNT(*) FILTER (
        WHERE discount_vnd_raw IS NULL
           OR BTRIM(discount_vnd_raw) = ''
    ) AS missing_discount_rows,
    COUNT(*) FILTER (
        WHERE channel_raw IS NULL
           OR BTRIM(channel_raw) = ''
           OR UPPER(BTRIM(channel_raw)) = 'N/A'
    ) AS unspecified_channel_rows,
    COUNT(*) FILTER (
        WHERE promo_raw IS NULL
           OR BTRIM(promo_raw) = ''
           OR UPPER(BTRIM(promo_raw)) = 'N/A'
    ) AS no_promo_code_rows
FROM dq_missing_raw_orders;
~~~

Kết quả:

~~~text
raw_rows                = 12
missing_order_id_rows   = 1
missing_customer_id_rows= 1
missing_gross_rows      = 1
missing_discount_rows   = 3
unspecified_channel_rows= 2
no_promo_code_rows      = 10
~~~

Ba hàng thiếu discount **trên RAW** là R02, R04 và R11. Nhưng R04 **bị từ chối vì thiếu order ID**, nên chỉ có **hai** giá trị discount được thay theo contract **trong tập ACCEPT**. Đây là lý do cần nêu rõ **mẫu số và điều kiện đo**.

Tương tự, `no_promo_code_rows=10` không nhất thiết là “10 lỗi thiếu”: hợp đồng nói không có promo là **trạng thái tùy chọn hợp lệ**, không phải yêu cầu mọi đơn đều có mã khuyến mãi.

### 7.3. Hồ sơ theo nguồn và phân nhóm

Trong pipeline thật, nên có `source_system`, `tenant_id`, `schema_version`, `ingested_at`, `event_at` và `snapshot_id` ở raw. Khi phân nhóm, đừng so tỷ lệ NULL giữa các nguồn có **định nghĩa thiếu khác nhau** mà không đưa contract vào ngữ cảnh.

**Không dùng `COUNT(non_null_column)` làm mẫu số toàn bộ một cách vô thức.** `COUNT(column)` bỏ qua NULL nhưng vẫn tính chuỗi rỗng và sentinel. `COUNT(*)` luôn đếm hàng.

## 8. PostgreSQL: chuẩn hóa, parse an toàn và thay giá trị có điều kiện

### 8.1. Ngữ pháp tiền VND của ví dụ

Hợp đồng chấp nhận:

~~~text
"0"       -> 0
"100000"  -> 100000
"250.000" -> 250000
"12.34"   -> INVALID
"-1000"   -> INVALID
"100,50"  -> INVALID
~~~

Dùng regex trước khi loại dấu nhóm nghìn:

~~~sql
SELECT
    raw_id,
    gross_vnd_raw,
    COALESCE(
        BTRIM(gross_vnd_raw) ~
          '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$',
        FALSE
    ) AS gross_shape_ok
FROM dq_missing_raw_orders
ORDER BY raw_id;
~~~

**Không dùng** phép `REPLACE(gross_vnd_raw,'.','')::numeric` trên toàn bộ raw rồi hy vọng mọi giá trị chuyển được. Chuỗi `12.34` sẽ biến thành 1234, mặc dù không phù hợp định dạng nguồn.

### 8.2. Tạo view làm sạch với cờ truy vết

~~~sql
CREATE TEMP VIEW dq_missing_clean_evaluated AS
WITH surface AS (
    SELECT
        r.raw_id,
        NULLIF(BTRIM(r.order_id_raw), '') AS order_id,
        NULLIF(BTRIM(r.customer_id_raw), '') AS customer_id,
        NULLIF(BTRIM(r.gross_vnd_raw), '') AS gross_text,
        NULLIF(BTRIM(r.discount_vnd_raw), '') AS discount_text,
        CASE
          WHEN r.channel_raw IS NULL
            OR BTRIM(r.channel_raw) = ''
            OR UPPER(BTRIM(r.channel_raw)) = 'N/A'
            THEN NULL
          ELSE UPPER(BTRIM(r.channel_raw))
        END AS channel_code,
        CASE
          WHEN r.promo_raw IS NULL
            OR BTRIM(r.promo_raw) = ''
            OR UPPER(BTRIM(r.promo_raw)) = 'N/A'
            THEN NULL
          ELSE BTRIM(r.promo_raw)
        END AS promo_code
    FROM dq_missing_raw_orders AS r
),
shape AS (
    SELECT
        s.*,
        COALESCE(
          gross_text ~
            '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$',
          FALSE
        ) AS gross_shape_ok,
        COALESCE(
          discount_text ~
            '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$',
          FALSE
        ) AS discount_shape_ok
    FROM surface AS s
),
typed AS (
    SELECT
        x.*,
        CASE
          WHEN gross_shape_ok
            THEN REPLACE(gross_text, '.', '')::numeric
        END AS gross_vnd,
        CASE
          WHEN discount_text IS NULL
            THEN 0::numeric
          WHEN discount_shape_ok
            THEN REPLACE(discount_text, '.', '')::numeric
        END AS discount_vnd,
        (discount_text IS NULL)
            AS discount_defaulted_from_contract
    FROM shape AS x
),
decided AS (
    SELECT
        t.*,
        CASE
          WHEN order_id IS NULL
            THEN 'REJECT_MISSING_ORDER_ID'
          WHEN customer_id IS NULL
            THEN 'REJECT_MISSING_CUSTOMER_ID'
          WHEN gross_text IS NULL
            THEN 'REJECT_MISSING_GROSS'
          WHEN NOT gross_shape_ok
            THEN 'REJECT_GROSS_FORMAT'
          WHEN discount_text IS NOT NULL
            AND NOT discount_shape_ok
            THEN 'REJECT_DISCOUNT_FORMAT'
          WHEN gross_vnd < 0
            THEN 'REJECT_GROSS_DOMAIN'
          WHEN discount_vnd > gross_vnd
            THEN 'REJECT_DISCOUNT_GT_GROSS'
          WHEN channel_code IS NOT NULL
           AND channel_code NOT IN ('WEB', 'APP', 'POS')
            THEN 'REJECT_CHANNEL_VALUE'
          ELSE 'ACCEPT'
        END AS disposition
    FROM typed AS t
)
SELECT
    raw_id,
    order_id,
    customer_id,
    gross_vnd,
    discount_vnd,
    CASE
      WHEN disposition = 'ACCEPT'
        THEN gross_vnd - discount_vnd
    END AS net_vnd,
    channel_code,
    COALESCE(
        channel_code, 'CHƯA_XÁC_ĐỊNH'
    ) AS channel_display,
    (channel_code IS NULL)
        AS channel_display_fallback,
    discount_defaulted_from_contract,
    promo_code,
    disposition
FROM decided;
~~~

**Tại sao SQL này an toàn hơn việc `COALESCE(raw_amount,0)`?**

- `gross_text` bắt buộc: thiếu gross tạo **REJECT**, không tự điền 0.
- `discount_text` được thay 0 **chỉ vì contract của nguồn này nói NULL/blank có nghĩa không giảm giá**.
- Regex kiểm tra định dạng trước khi `REPLACE(... )::numeric`, không biến `12.34` thành tiền hợp lệ.
- `channel_code` vẫn là NULL khi thiếu; `channel_display` chỉ là nhãn dự phòng.
- `promo_code="0"` vẫn là chuỗi `"0"`, không bị biến thành NULL.
- Mỗi hàng giữ `raw_id`, disposition và cờ `discount_defaulted_from_contract` để truy nguyên khi đối soát với raw.

**Lưu ý giới hạn:** Đây là parser theo **một nguồn và một ngữ pháp tiền nguyên VND**. Production cần kiểm soát hạn mức tiền, kích thước chuỗi, nguồn/currency, data types, concurrency, phiên bản hợp đồng và tham chiếu raw. `numeric` được chọn vì không có sai số nhị phân kiểu `double`; không coi `numeric` làm bằng chứng giá trị tiền đúng thực tế.

### 8.3. Xem kết quả

~~~sql
SELECT
    raw_id, order_id, customer_id,
    gross_vnd, discount_vnd, net_vnd,
    channel_code, channel_display,
    channel_display_fallback,
    discount_defaulted_from_contract,
    promo_code, disposition
FROM dq_missing_clean_evaluated
ORDER BY raw_id;
~~~

Kết quả chính:

~~~text
R01 ACCEPT
R02 ACCEPT, discount_defaulted_from_contract=true
R03 REJECT_MISSING_CUSTOMER_ID
R04 REJECT_MISSING_ORDER_ID
R05 REJECT_MISSING_GROSS
R06 REJECT_GROSS_FORMAT
R07 ACCEPT, gross_vnd=0, channel_display_fallback=true
R08 REJECT_DISCOUNT_FORMAT
R09 REJECT_DISCOUNT_GT_GROSS
R10 ACCEPT, channel_display_fallback=true
R11 ACCEPT, discount_defaulted_from_contract=true
R12 ACCEPT, promo_code="0"
~~~

### 8.4. Một lỗi có thể che lỗi khác nếu chỉ giữ first-fail

Nếu R04 thiếu order ID và discount NULL, `disposition` của ví dụ là `REJECT_MISSING_ORDER_ID`; tuy nhiên vẫn có cờ `discount_defaulted_from_contract=true` do việc diễn giải contract xảy ra trước quyết định cuối.

Điều đó **không có nghĩa R04 đã được chấp nhận hoặc một giá trị 0 đã được công bố**. Trong production nên lưu tách:

- `raw_missing_flags`: thông tin thiếu ở nguồn.
- `per_rule_results`: các rule PASS/FAIL/UNKNOWN.
- `clean_candidate`: giá trị chuẩn hóa có cờ nguồn gốc.
- `final_disposition`: quyết định có thể công bố hay không.

Nếu muốn tránh tạo candidate default cho hàng đã fail hard gate, có thể chỉ thực thi phép thay sau các required checks. Nhưng dù chọn cách nào, **số default được xuất bản** phải đếm trên `ACCEPT`, không đếm mọi candidate đã thử.

## 9. PostgreSQL: kiểm chứng số lượng, tiền và dấu vết giá trị thay

### 9.1. Đếm theo disposition, không làm mất hàng lỗi

~~~sql
SELECT
    COUNT(*) AS evaluated_rows,
    COUNT(*) FILTER (
        WHERE disposition = 'ACCEPT'
    ) AS accepted_rows,
    COUNT(*) FILTER (
        WHERE disposition <> 'ACCEPT'
    ) AS rejected_rows,
    COUNT(*) FILTER (
        WHERE disposition = 'ACCEPT'
          AND discount_defaulted_from_contract
    ) AS accepted_discount_defaults,
    COUNT(*) FILTER (
        WHERE disposition = 'ACCEPT'
          AND channel_display_fallback
    ) AS accepted_channel_fallbacks
FROM dq_missing_clean_evaluated;
~~~

Kết quả:

~~~text
evaluated_rows           = 12
accepted_rows            = 6
rejected_rows            = 6
accepted_discount_defaults = 2
accepted_channel_fallbacks = 2
~~~

Cần kiểm tra cùng `raw_id` không bị nhân ở view. Nếu join reference mơ hồ làm một hàng raw sinh hai hàng evaluated, `COUNT(*)` có thể vượt 12 mà không báo được kết quả chính xác. Kiểm tra row conservation và uniqueness của `raw_id` trong từng stage.

### 9.2. Tổng tiền được phép công bố

~~~sql
SELECT
    COUNT(*) AS published_orders,
    SUM(gross_vnd) AS published_gross_vnd,
    SUM(discount_vnd) AS published_discount_vnd,
    SUM(net_vnd) AS published_net_vnd
FROM dq_missing_clean_evaluated
WHERE disposition = 'ACCEPT';
~~~

Kết quả mong đợi:

~~~text
published_orders       = 6
published_gross_vnd    = 970000
published_discount_vnd = 20000
published_net_vnd      = 950000
~~~

**Không cộng `gross_vnd` từ các hàng REJECT** rồi gọi đó là tổng có thể công bố. Một số hàng lỗi vẫn parse được tiền nhưng thiếu ID, không được tự xem là đơn hợp lệ.

### 9.3. Đo tình trạng thiếu trước–sau với mẫu số đúng

~~~sql
SELECT
    COUNT(*) AS accepted,
    COUNT(*) FILTER (
      WHERE discount_defaulted_from_contract
    ) AS replaced_discount,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE discount_defaulted_from_contract
      ) / NULLIF(COUNT(*), 0), 2
    ) AS discount_default_share_pct,
    COUNT(*) FILTER (
      WHERE channel_code IS NULL
    ) AS channel_actually_unknown,
    COUNT(*) FILTER (
      WHERE channel_display_fallback
    ) AS channel_label_fallback_rows
FROM dq_missing_clean_evaluated
WHERE disposition = 'ACCEPT';
~~~

Kết quả: accepted = **6**, `replaced_discount=2`, discount default share **33,33%**; `channel_actually_unknown=2`, label fallback **2**.

Không nói `discount completeness = 100%` rồi bỏ qua **2 giá trị điền từ contract**. Báo cả `original_discount_provided_rate` và `discount_usable_rate`. Với ví dụ, 4/6 accepted có discount được cung cấp (kể cả số 0), 2/6 được điền theo contract.

### 9.4. Truy nguyên lỗi để sửa nguồn

~~~sql
SELECT
    e.raw_id,
    e.disposition,
    r.order_id_raw,
    r.customer_id_raw,
    r.gross_vnd_raw,
    r.discount_vnd_raw,
    r.channel_raw
FROM dq_missing_clean_evaluated AS e
JOIN dq_missing_raw_orders AS r
  ON r.raw_id = e.raw_id
WHERE e.disposition <> 'ACCEPT'
ORDER BY e.raw_id;
~~~

Trong dữ liệu sản xuất, giới hạn quyền truy cập và che dữ liệu cá nhân theo chính sách. Nên xuất reason code, raw reference và owner vào bảng ngoại lệ; không đưa thông tin nhạy cảm vào log hiển thị công khai.

### 9.5. Kiểm tra uniqueness trên tập đã chấp nhận

~~~sql
SELECT
    order_id,
    COUNT(*) AS copies
FROM dq_missing_clean_evaluated
WHERE disposition = 'ACCEPT'
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Kỳ vọng ví dụ **không có hàng**. Nhưng nếu có duplicate, không tự `DISTINCT`: phải phân biệt **replay giống hệt** với **conflicting payload** rồi xử lý theo version/bằng chứng nghiệp vụ. Việc làm sạch missing không thay thế kiểm tra uniqueness.

## 10. Java 17: hiện thực chính sách thay thế có dấu vết

Ví dụ Java 17 xử lý đúng 12 raw rows ở trên. Code giữ ID dưới dạng **String**, tiền ở **BigInteger** (đơn vị nguyên VND), chỉ thay discount khi contract cho phép và giữ channel code NULL khi không biết.

### 10.1. Chương trình hoàn chỉnh

~~~java
import java.math.BigInteger;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class MissingValueCleaning {
    private static final Pattern MONEY = Pattern.compile(
        "(?:[0-9]{1,3}(?:[.][0-9]{3})+|[0-9]+)"
    );
    private static final String UNKNOWN_CHANNEL_LABEL =
        "CHƯA_XÁC_ĐỊNH";

    record Raw(
        String rawId,
        String orderIdRaw,
        String customerIdRaw,
        String grossRaw,
        String discountRaw,
        String channelRaw,
        String promoRaw
    ) {}

    record Clean(
        String orderId,
        String customerId,
        BigInteger grossVnd,
        BigInteger discountVnd,
        BigInteger netVnd,
        String channelCode,
        String channelDisplay,
        boolean channelDisplayFallback,
        boolean discountDefaultedFromContract,
        String promoCode
    ) {}

    record Result(
        String rawId,
        String disposition,
        Clean cleaned
    ) {}

    // Match the example's contract: strip only outer ASCII spaces.
    static String normalizedText(String input) {
        if (input == null) return null;
        int left = 0;
        int right = input.length();
        while (left < right && input.charAt(left) == ' ') {
            left++;
        }
        while (right > left && input.charAt(right - 1) == ' ') {
            right--;
        }
        if (left == right) return null;
        return input.substring(left, right);
    }

    static boolean moneyShapeOk(String value) {
        return value != null && MONEY.matcher(value).matches();
    }

    static BigInteger parseMoney(String value) {
        if (!moneyShapeOk(value)) {
            throw new IllegalArgumentException(
                "Invalid money grammar");
        }
        return new BigInteger(value.replace(".", ""));
    }

    static Result reject(Raw raw, String code) {
        return new Result(raw.rawId(), code, null);
    }

    static Result evaluate(Raw raw) {
        // 1. Required business identifiers: never invent IDs.
        String orderId = normalizedText(raw.orderIdRaw());
        String customerId = normalizedText(raw.customerIdRaw());
        if (orderId == null) {
            return reject(raw, "REJECT_MISSING_ORDER_ID");
        }
        if (customerId == null) {
            return reject(raw, "REJECT_MISSING_CUSTOMER_ID");
        }

        // 2. Required gross amount: NULL is NOT an order for 0 VND.
        String grossText = normalizedText(raw.grossRaw());
        if (grossText == null) {
            return reject(raw, "REJECT_MISSING_GROSS");
        }
        if (!moneyShapeOk(grossText)) {
            return reject(raw, "REJECT_GROSS_FORMAT");
        }

        // 3. Discount has a SOURCE-CONTRACT default, not a guess.
        String discountText = normalizedText(raw.discountRaw());
        boolean discountDefaulted = discountText == null;
        if (!discountDefaulted && !moneyShapeOk(discountText)) {
            return reject(raw, "REJECT_DISCOUNT_FORMAT");
        }

        BigInteger gross = parseMoney(grossText);
        BigInteger discount = discountDefaulted
            ? BigInteger.ZERO : parseMoney(discountText);

        if (gross.signum() < 0) {
            return reject(raw, "REJECT_GROSS_DOMAIN");
        }
        if (discount.compareTo(gross) > 0) {
            return reject(raw, "REJECT_DISCOUNT_GT_GROSS");
        }

        // 4. Channel fallback changes only the DISPLAY label.
        String channel = normalizedText(raw.channelRaw());
        if (channel != null) {
            channel = channel.toUpperCase(Locale.ROOT);
            if (channel.equals("N/A")) {
                channel = null;
            }
        }
        if (channel != null
            && !Set.of("WEB", "APP", "POS").contains(channel)) {
            return reject(raw, "REJECT_CHANNEL_VALUE");
        }
        boolean channelFallback = channel == null;
        String display = channelFallback
            ? UNKNOWN_CHANNEL_LABEL : channel;

        // 5. Optional promo code: "0" remains a valid String.
        String promo = normalizedText(raw.promoRaw());
        if (promo != null && promo.equalsIgnoreCase("N/A")) {
            promo = null;
        }

        return new Result(
            raw.rawId(),
            "ACCEPT",
            new Clean(
                orderId, customerId,
                gross, discount, gross.subtract(discount),
                channel, display, channelFallback,
                discountDefaulted, promo
            )
        );
    }

    public static void main(String[] args) {
        List<Raw> rows = List.of(
            new Raw("R01"," O101 ","C01",
                "100000","0"," WEB ",null),
            new Raw("R02","O102","C02",
                "250.000",null,"APP"," N/A "),
            new Raw("R03","O103",null,
                "50000","0","WEB",null),
            new Raw("R04","   ","C04",
                "40000",null,"WEB",null),
            new Raw("R05","O105","C05",
                null,"0","WEB",null),
            new Raw("R06","O106","C06",
                "12.34","0","WEB",null),
            new Raw("R07","O107","C07",
                "0","0","",null),
            new Raw("R08","O108","C08",
                "80000","-1000","POS",null),
            new Raw("R09","O109","C09",
                "90000","100000","WEB",null),
            new Raw("R10","O110","C10",
                "120000","10000"," N/A ","SPRING"),
            new Raw("R11","O111","C11",
                "300000",null,"POS","   "),
            new Raw("R12","O112","C12",
                "200000","10000","WEB","0")
        );

        Set<String> seenRawIds = new HashSet<>();
        int accepted = 0;
        int rejected = 0;
        int replacedDiscount = 0;
        int channelFallbacks = 0;
        BigInteger totalGross = BigInteger.ZERO;
        BigInteger totalDiscount = BigInteger.ZERO;
        BigInteger totalNet = BigInteger.ZERO;

        for (Raw row : rows) {
            if (row.rawId() == null
                || !seenRawIds.add(row.rawId())) {
                throw new IllegalArgumentException(
                    "Missing or duplicate raw ID: " + row.rawId());
            }

            Result result = evaluate(row);
            System.out.println(
                result.rawId() + " => " + result.disposition());

            if (!result.disposition().equals("ACCEPT")) {
                rejected++;
                continue;
            }
            accepted++;
            Clean value = result.cleaned();
            totalGross = totalGross.add(value.grossVnd());
            totalDiscount = totalDiscount.add(
                value.discountVnd());
            totalNet = totalNet.add(value.netVnd());

            if (value.discountDefaultedFromContract()) {
                replacedDiscount++;
            }
            if (value.channelDisplayFallback()) {
                channelFallbacks++;
            }
        }

        System.out.printf(
            "raw=%d accepted=%d rejected=%d%n",
            rows.size(), accepted, rejected
        );
        System.out.printf(
            "discount_defaulted=%d channel_fallback=%d%n",
            replacedDiscount, channelFallbacks
        );
        System.out.println("gross_vnd=" + totalGross);
        System.out.println("discount_vnd=" + totalDiscount);
        System.out.println("net_vnd=" + totalNet);
    }
}
~~~

### 10.2. Kết quả mong đợi

~~~text
R01 => ACCEPT
R02 => ACCEPT
R03 => REJECT_MISSING_CUSTOMER_ID
R04 => REJECT_MISSING_ORDER_ID
R05 => REJECT_MISSING_GROSS
R06 => REJECT_GROSS_FORMAT
R07 => ACCEPT
R08 => REJECT_DISCOUNT_FORMAT
R09 => REJECT_DISCOUNT_GT_GROSS
R10 => ACCEPT
R11 => ACCEPT
R12 => ACCEPT
raw=12 accepted=6 rejected=6
discount_defaulted=2 channel_fallback=2
gross_vnd=970000
discount_vnd=20000
net_vnd=950000
~~~

### 10.3. Các đặc điểm quan trọng

- `0` là số tiền **hợp lệ** khi contract cho phép, không bị `isEmpty()` hoặc kiểm tra thiếu làm mất.
- `grossRaw=null` bị từ chối; chương trình **không tự điền gross=0**.
- `discountRaw=null` chỉ được thay bằng `BigInteger.ZERO` do contract rõ ràng và có cờ `discountDefaultedFromContract`.
- `channelCode=null` vẫn được giữ trong `Clean`; chuỗi `CHƯA_XÁC_ĐỊNH` chỉ nằm ở `channelDisplay`.
- `promoCode="0"` được giữ như một mã chuỗi, không biến thành số hoặc NULL.
- `BigInteger` giúp tính tổng VND nguyên không bị sai số dấu phẩy động.
- `Raw`, `Clean` và `Result` là các record bất biến, giúp phân biệt giá trị đầu vào/đầu ra và disposition.
- Java `HashSet` phát hiện `rawId` kỹ thuật trùng trong batch; business key vẫn cần unique constraint/đối soát riêng.

**Giới hạn của ví dụ:** chương trình chạy trên một batch nhỏ trong RAM, không có concurrent writes, source manifest hoặc các trạng thái `PENDING`. Với production phải bổ sung dữ liệu theo source/tenant/time, snapshot/rule version, lịch sử published business keys, parser/locale chính thức và các kiểm tra chéo tầng. Đây là minh họa nghiệp vụ chứ chưa thay cho hệ thống transactional idempotent.

## 11. Tính chất thống kê của dữ liệu thiếu và rủi ro imputation

Với các bảng phân tích lớn, một số giá trị thiếu không có default chắc chắn từ contract. Khi ấy có thể dùng **statistical imputation**, nhưng phải nhận biết khả năng thiên lệch.

### 11.1. MCAR, MAR và MNAR

| Cơ chế | Diễn giải gần đúng | Ví dụ | Lưu ý |
|---|---|---|---|
| **MCAR** — Missing Completely At Random | Khả năng thiếu độc lập với cả giá trị quan sát và chưa quan sát | Một lỗi thu thập ngẫu nhiên gây mất một phần mẫu, nếu thực sự không phụ thuộc dữ liệu | Giả định mạnh, khó chứng minh |
| **MAR** — Missing At Random | Sau khi điều kiện hóa theo biến đã quan sát, xác suất thiếu không còn phụ thuộc giá trị còn thiếu | Một nhóm thiết bị được quan sát có tỷ lệ gửi trường khác nhóm khác | Cần đưa biến quan sát liên quan vào mô hình |
| **MNAR** — Missing Not At Random | Việc thiếu vẫn phụ thuộc vào giá trị chưa quan sát hoặc cơ chế chưa mô tả | Giá trị nhạy cảm cao có xu hướng không được khai báo | Điền trung bình đơn giản có thể sai lệch mạnh |

Không thể chỉ nhìn một vài cột và chắc chắn tuyên bố missing là MCAR/MAR/MNAR. Cần phân tích cơ chế thu thập, nghiên cứu độ nhạy và đánh giá những biến liên quan.

### 11.2. Các phương án thống kê và giới hạn

| Phương án | Khi có thể hữu ích | Hạn chế |
|---|---|---|
| Giữ NULL, chỉ tính trên quan sát hợp lệ | Chỉ số có thể công bố với coverage minh bạch | Nguy cơ selection bias nếu dữ liệu thiếu có hệ thống |
| Mean/median/mode imputation | Thử nghiệm, baseline ở môi trường phân tích | Giảm phương sai giả, biến dạng phân phối và tương quan |
| Thay theo nhóm hoặc theo thời gian | Nhóm có quy tắc và lịch sử phù hợp | Có thể che khác biệt/biến động giữa nhóm |
| Forward-fill | Tín hiệu theo thời gian mà giá trị trước còn hiệu lực | Sai với trạng thái đổi nhanh, khoảng gap dài |
| Interpolation | Chuỗi đo gần liên tục, đã xác minh điều kiện | Không phù hợp ID, sự kiện, tiền giao dịch không liên tục |
| Mô hình dự đoán | Có dữ liệu học và cơ chế missing phù hợp | Sai số mô hình, leakage, thiên lệch, drift |
| Multiple imputation | Phân tích thống kê cần phản ánh bất định | Cần quy trình và giả định chặt chẽ |

**Không sử dụng trung bình/median để tạo giá trị tiền, ID, quyền truy cập hoặc ngày giờ pháp lý như thể đã được xác minh.** Nếu ứng dụng phân tích sử dụng estimated value, phải có `estimate_flag`, method/version, khoảng bất định khi phù hợp và nhãn **PROVISIONAL**.

### 11.3. Tránh data leakage

Nếu bạn ước lượng giá trị thiếu từ các feature trong mô hình ML:

1. Phân chia **train/validation/test** theo thiết kế phù hợp trước khi học thống kê điền khuyết.
2. Fit imputer **chỉ trên train**, áp dụng tham số đã học cho validation/test.
3. Nếu dữ liệu có thứ tự thời gian, **không dùng quan sát tương lai** để điền cho quá khứ trừ khi nhiệm vụ được phép dùng dữ liệu hồi tố.
4. Không dùng target hoặc biến bị rò thông tin để dự đoán missing.
5. Đánh giá kết quả theo nhóm và mức độ thiếu, không chỉ accuracy trung bình.

Một mô hình có hiệu năng cao trên dữ liệu đã điền nhưng gây sai lệch cho một nhóm khách hàng vẫn có thể tạo rủi ro nghiệp vụ lớn.

## 12. Khi nào giá trị thay được phép tham gia tính KPI?

### 12.1. Phải định nghĩa trạng thái tin cậy

Một trường numeric sau cleaning có thể có:

~~~text
status = SOURCE_PROVIDED
status = CONTRACT_DEFAULT
status = REFERENCE_DERIVED
status = STATISTICALLY_ESTIMATED
status = UNKNOWN
status = INVALID
status = NOT_APPLICABLE
~~~

Các trạng thái **không ngang nhau về độ tin cậy**.

Ví dụ KPI doanh thu giao dịch có thể cho phép `SOURCE_PROVIDED` và `CONTRACT_DEFAULT` của discount nếu owner xác nhận cả hai có nghĩa nghiệp vụ chính xác. Nhưng không thể tự cộng `STATISTICALLY_ESTIMATED` vào doanh thu thực mà không có quy định công bố estimate.

### 12.2. Công thức và mẫu số phải rõ

Giả sử trong sáu đơn ACCEPT có bốn discount do nguồn cung cấp và hai discount default từ contract:

\[
\operatorname{RawDiscountProvidedRate}
=\frac{4}{6}
\approx 66{,}67\%.
\]

\[
\operatorname{ContractDefaultShare}
=\frac{2}{6}
\approx 33{,}33\%.
\]

\[
\operatorname{UsableDiscountRate}
=\frac{6}{6}
=100\%
\quad\text{(chỉ theo hợp đồng áp dụng)}.
\]

Ba tỷ lệ mô tả **ba điều khác nhau**. Chúng không chứng minh nguồn có 100% discount được ghi thật. Dashboard phải thể hiện rõ **phần được cung cấp, phần được suy ra theo contract, phần chưa có giá trị**.

### 12.3. Đừng nhầm tỷ lệ hàng sạch với tỷ lệ dữ liệu nguồn đầy đủ

Ví dụ 6/6 hàng accepted đều có gross hợp lệ, nhưng raw có **một hàng thiếu gross** và toàn batch có **sáu hàng REJECT**. Báo “gross completeness 100%” mà không nói đang chỉ đếm hàng accepted sẽ gây hiểu nhầm.

Nên công bố:

- Raw missing rate trên tất cả **hàng đã nhận**.
- Usable value rate trên **phạm vi đủ điều kiện**.
- Accepted/rejected/pending rate trên **raw rows**.
- Coverage trên **ID nguồn kỳ vọng** nếu có manifest.
- Tỷ lệ imputed theo **phương pháp và source**.

## 13. SQL NULL và logic ba giá trị khi xử lý thiếu

### 13.1. NULL không so bằng dấu bằng

Trong PostgreSQL:

~~~sql
SELECT
    NULL = NULL AS equality_unknown,
    NULL IS NULL AS is_missing,
    NULL IS DISTINCT FROM NULL AS both_absent_not_distinct;
~~~

`NULL = NULL` trả **NULL/UNKNOWN**, không phải TRUE. `IS NULL` kiểm tra thiếu; `IS DISTINCT FROM` so hai giá trị một cách null-safe khi cần phát hiện thay đổi.

Không dùng `WHERE amount <> NULL`; điều kiện đó không chọn các hàng như mong đợi. Dùng `IS NOT NULL` cho phép đo có giá trị, nhưng vẫn cần kiểm tra blank, sentinel, shape/domain.

### 13.2. COALESCE đúng chỗ và sai chỗ

Đúng nếu **chỉ dùng để hiển thị**:

~~~sql
SELECT
    channel_code,
    COALESCE(
        channel_code, 'CHƯA_XÁC_ĐỊNH'
    ) AS display_label
FROM dq_missing_clean_evaluated;
~~~

Đúng trong **hợp đồng rõ** cho discount, kèm cờ nguồn:

~~~sql
SELECT
    discount_vnd,
    discount_defaulted_from_contract
FROM dq_missing_clean_evaluated
WHERE disposition = 'ACCEPT';
~~~

Rủi ro lớn nếu thực hiện một cách vô điều kiện:

~~~sql
-- KHÔNG áp dụng trên giá trị tiền gốc thiếu.
SELECT COALESCE(
    gross_vnd_raw::numeric, 0
)
FROM dq_missing_raw_orders;
~~~

Câu lệnh trên vừa có nguy cơ **cast lỗi trên dữ liệu xấu**, vừa biến missing gross thành số 0 dù không có căn cứ.

### 13.3. NULLIF và sentinel phải theo đúng source

~~~sql
SELECT
    NULLIF(BTRIM('   '), '') AS blank_as_null,
    NULLIF(BTRIM('0'), '') AS zero_stays_text;
~~~

`blank_as_null` là NULL; `zero_stays_text` vẫn là `"0"`.

Nếu nguồn định nghĩa `N/A` là không áp dụng ở `promo_raw` nhưng lại là **một nhãn thực** ở trường mô tả khác, không áp dụng một hàm “convert all N/A to NULL” toàn database. Với `REDACTED`, cần giữ tình trạng bảo vệ thay vì mặc định đánh giá là thiếu dữ liệu do lỗi.

### 13.4. Không dùng NULL-safe equality để khẳng định cùng danh tính

`IS NOT DISTINCT FROM` giúp so hai NULL trong phép đối chiếu, nhưng **hai customer_id cùng NULL không chứng minh hai hàng thuộc cùng một khách hàng**. Khi dedup hoặc join, chỉ dùng khóa nghiệp vụ đủ tin và đúng namespace; các hàng thiếu ID phải có trạng thái riêng.

## 14. Kiểm chứng và kiểm thử hồi quy

### 14.1. Bộ golden tests tối thiểu

| Kiểu kiểm thử | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Zero thật | Gross `"0"` | Không bị coi missing |
| Gross thiếu | Gross NULL | REJECT_MISSING_GROSS |
| Customer thiếu | Customer `"  "` | REJECT_MISSING_CUSTOMER_ID |
| Discount NULL theo contract | `discount_raw=NULL` | 0, `defaulted=true` |
| Discount zero thật | `discount_raw="0"` | 0, `defaulted=false` |
| Discount sai format | `"-1000"` | REJECT_DISCOUNT_FORMAT |
| Nhóm nghìn sai | `"12.34"` | REJECT_GROSS_FORMAT |
| Discount vượt gross | 100000 trên gross 90000 | REJECT_DISCOUNT_GT_GROSS |
| Channel trống | `""` | `channel_code=NULL`, fallback label |
| Channel N/A | `" N/A "` | `channel_code=NULL`, fallback label |
| Channel lạ | `"KIOSK"` | REJECT_CHANNEL_VALUE nếu không thuộc miền |
| Promo code `0` | `promo_raw="0"` | Giữ chuỗi `"0"` |
| Promo không có | `promo_raw="N/A"` | NULL theo contract field này |
| Raw ID trùng | Hai hàng cùng raw_id | Phát hiện lỗi uniqueness đầu vào |
| Chạy lại cùng batch | Cùng dữ liệu + version | Cùng quyết định và tổng tiền |
| Nạp lại vào đích | Cùng business keys | Không tăng số đơn/tổng tiền ngoài dự kiến |

**Các trường hợp trên là kiểm thử đặc tả minh họa.** Nếu hợp đồng của một nguồn khác khác đi, kết quả mong đợi cũng phải được điều chỉnh và version rõ.

### 14.2. Đối chiếu SQL và Java

Hai triển khai phải tương đương về:

- Quy tắc `BTRIM` khoảng trắng ASCII đầu/cuối.
- Regex tiền, cách xử lý số 0 và nhóm nghìn.
- Kiểu tiền nguyên chính xác.
- Cách diễn giải channel `N/A` và promo `N/A`.
- Thứ tự mã lỗi ưu tiên.
- Cờ `discount_defaulted` và channel fallback.
- Mẫu số raw và accepted.

Ví dụ Java `String.strip()` (Unicode whitespace) có thể khác `BTRIM()` mặc định của PostgreSQL. Bài dùng **ASCII space** cụ thể để hạn chế bất đồng; trong production nên kiểm thử thêm tab, non-breaking space, các Unicode normalization form và locale.

### 14.3. Tính quyết định và idempotency

Một kết quả được coi có thể tái lập khi:

~~~text
result = clean(
  immutable_raw,
  source_contract_version,
  cleaning_rule_version,
  reference_snapshot,
  processing_cutoff
)
~~~

cho cùng giá trị và disposition khi mọi đầu vào trên không đổi.

Kiểm tra thêm **idempotent publish**: nếu chạy lại job, các đơn ACCEPT không được chèn/cộng tiền hai lần. Có thể dùng UNIQUE business key và transaction, nhưng `ON CONFLICT DO NOTHING` không được dùng để che các payload mâu thuẫn; phải phân loại identical replay hoặc conflicting update theo hợp đồng.

## 15. Giám sát chất lượng và SLO của dữ liệu thiếu

### 15.1. Danh mục metric

| Metric | Grain/mẫu số | Ý nghĩa |
|---|---|---|
| `raw_missing_required_key_rate` | Raw rows | ID bắt buộc thiếu trước làm sạch |
| `raw_gross_missing_rate` | Raw rows đủ điều kiện | Tiền gốc chưa được cung cấp |
| `invalid_gross_format_count` | Rows có gross text | Dữ liệu không parse được |
| `contract_default_discount_rate` | Accepted orders | Phần discount thay bằng 0 theo contract |
| `source_provided_discount_rate` | Accepted orders | Phần discount nguồn thực cung cấp |
| `channel_unknown_rate` | Accepted orders | Kênh thực tế chưa biết |
| `display_fallback_count` | Hàng được hiển thị | Nhãn trình bày được thay |
| `missing_promo_not_applicable_count` | Orders thuộc chính sách promo | Không dùng promo là trạng thái hợp lệ |
| `rejected_required_field_count` | Raw rows | Chặn do trường trọng yếu thiếu |
| `pending_reference_age_p95` | Hồ sơ đang chờ | Tuổi thông tin cần xác minh |
| `imputation_by_method` | Hàng/field được thay | Phân biệt contractual/statistical/reference |
| `accepted_business_coverage` | Business keys kỳ vọng | Mức đủ đơn ở đích |
| `published_amount_reconciliation_delta` | Đồng tiền/kỳ | Sai lệch tiền so với chứng từ |
| `late_corrected_count` | ID nguồn đủ tuổi | Dữ liệu được sửa/công bố trễ |

Các metric cần phân nhóm theo **source, tenant, ngày nghiệp vụ, field, schema version, rule version và nhóm quan trọng**. Không dùng raw ID làm metric label có cardinality quá cao; giữ trong exception/audit có phân quyền.

### 15.2. SLO minh họa, không phải ngưỡng phổ quát

Một tổ chức có thể đặt các mục tiêu sau cho dữ liệu đơn hàng đã final:

- **0 đơn được công bố** nếu thiếu `order_id`, `customer_id` hoặc gross amount chưa xác minh.
- **100% discount được default từ contract** phải có `source_contract_version` và `discount_defaulted=true`.
- **100% channel không biết** được giữ fact NULL, label dự phòng chỉ ở presentation.
- **≥99,9% expected business orders** nhận disposition chính thức trước deadline; pending quá hạn phải có cảnh báo.
- **0 giá trị tiền trọng yếu** được điền bằng ước lượng không được phê duyệt.

SLO cần định nghĩa **mẫu số nguồn kỳ vọng**, cutoff đủ tuổi, trạng thái `PROVISIONAL/FINAL/CORRECTED`, tính riêng nhóm chưa thể xác minh. Một tập dữ liệu không có hàng nào **không tự đạt 100%**; phải kiểm tra xem nguồn kỳ vọng có hoạt động hay không.

### 15.3. Chặn công bố khi nào?

Nên có hard gate hoặc yêu cầu duyệt khi:

- Thiếu hoặc xung đột **khóa nghiệp vụ**.
- Thiếu số tiền, thuế, tỷ giá hoặc dữ liệu có ảnh hưởng tài chính.
- Giá trị thay không có **quy tắc/bằng chứng/version**.
- Tỷ lệ missing tăng đột biến do nguồn đổi schema.
- Dữ liệu nhạy cảm bị che bởi quyền truy cập nhưng pipeline lại cố suy diễn.
- Imputation làm thay đổi phân phối/đánh giá quan trọng chưa được kiểm nghiệm.
- Không thể đối soát đầu ra với raw/manifest và nguồn có thẩm quyền.

Không nên chặn mọi báo cáo chỉ vì một label trình bày không trọng yếu chưa có; mức nghiêm trọng và cách xử lý phụ thuộc CDE (Critical Data Element) và ảnh hưởng nghiệp vụ.

## 16. Quy trình điều tra khi tỷ lệ missing tăng

1. **Xác minh tín hiệu:** nguồn nào, field nào, raw hay clean, số hàng, kỳ, snapshot, cutoff và rule version.
2. **Phân loại thiếu:** NULL, blank, sentinel, redacted, not applicable, parse fail hay bản ghi chưa tới.
3. **Xem thay đổi nguồn:** schema, API, CDC, batch window, mapper, permission, thời gian và locale.
4. **Đo tác động:** bao nhiêu bản ghi bị REJECT/HOLD; KPI số tiền, coverage, khóa join, SLA nào bị ảnh hưởng.
5. **Xác minh hợp đồng:** nguồn thực sự cho phép default không, và chính sách còn hiệu lực không.
6. **Tìm bằng chứng:** chứng từ, master data, crosswalk version và lịch sử sửa; không tự sửa chỉ dựa vào phần lớn dữ liệu hiện có.
7. **Chọn cách xử lý:** sửa upstream, cập nhật contract có owner, điều chỉnh parser, quarantine hoặc chờ reference có deadline.
8. **Nạp bù có kiểm soát:** replay cùng raw có version, không tạo duplicate, kiểm tra lại các điều kiện downstream.
9. **Đối soát sau sửa:** raw/accepted/reject counts, amount, business keys, timeliness và metric theo từng chiều.
10. **Lưu audit:** affected IDs, hành động, owner, thời điểm, quyết định, phiên bản trước/sau và thông tin liên hệ khi cần.

### 16.1. Khi nào việc “sửa missing” tạo lỗi mới?

- Điền `customer_id="UNKNOWN"` làm nhiều đơn liên kết vào **một khách giả**.
- Điền gross 0 làm tổng tiền và tỷ lệ đơn miễn phí sai.
- Điền `event_at=NOW()` làm sai latency và phân vùng event time.
- Điền channel WEB theo mode làm sai tỷ lệ phân bổ kênh.
- Điền country VN khi thiếu làm sai hồ sơ pháp lý hoặc thuế.
- Fill-forward một trạng thái phê duyệt đã hết hiệu lực có thể tạo hành vi không được phép.
- Kéo dài grace period vô hạn làm ngoại lệ quá hạn không còn bị phát hiện.

Các sửa đổi được phê duyệt cần chạy lại **validity, consistency, uniqueness, referential integrity, accuracy và timeliness** ở phạm vi liên quan, không chỉ kiểm tra cột đã thành non-NULL.

## 17. Những lỗi thực hành thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| `COALESCE(amount,0)` cho mọi trường | Thiếu tiền thành 0 thật | Chỉ default có contract, lưu cờ |
| Đổi mọi `"0"` thành NULL | Mất số 0 thật và mã chuỗi hợp lệ | Phân loại theo field/source |
| Dùng `N/A` chung mọi bảng | Trộn chưa biết với không áp dụng | State/mapping theo hợp đồng |
| `TRIM` mọi ID rồi `CAST` integer | Xóa số 0 đầu, làm collision | Giữ business ID ở dạng chuỗi |
| Điền ngày bằng `NOW()` | Giả thời gian nghiệp vụ | Giữ missing và nguồn thời gian riêng |
| Điền country theo IP | Suy sai quốc gia đăng ký pháp nhân | Chỉ mapping authoritative |
| Đưa label chưa biết vào fact | Khả năng join/KPI sai | Fact NULL, display fallback riêng |
| Chỉ đo completeness sau default | Che lỗi và biến đổi nguồn | Raw + clean quality metrics |
| Thay các trường bị parse fail như missing | Hủy phân biệt lỗi format với thiếu | Ghi `INVALID_FORMAT` riêng |
| Tự tin imputation thống kê là dữ liệu thật | Accuracy giả, giảm phương sai | Gắn `ESTIMATED`, bất định |
| Chọn mode toàn tập cho nhóm nhạy cảm | Thiên lệch theo nhóm | Phân tích bias/độ nhạy |
| Dùng feature tương lai để impute | Data leakage | Fit trên train và đúng event time |
| `SELECT DISTINCT` sau default ID | Che danh tính bị gộp | Không điền khóa tùy tiện |
| `ON CONFLICT DO NOTHING` bất kể payload | Giấu sự kiện mâu thuẫn | So replay và conflict |
| Không lưu version rule/reference | Không tái lập số liệu | Snapshot + provenance |
| Không có nguồn kỳ vọng | Bỏ qua bản ghi chưa đến | Manifest, heartbeat và cutoff |
| Dashboard tỷ lệ 100% từ accepted | Không thấy rows bị loại | Báo disposition theo raw |

## 18. Bài tập thực hành có lời giải

### Bài tập A — NULL và số 0 khác nhau

Một nguồn phát:

~~~text
order=O01, gross="0", discount="0"
order=O02, gross=NULL, discount="0"
order=O03, gross="200000", discount=NULL
~~~

Hợp đồng cho phép gross 0 cho đơn miễn phí; discount NULL nghĩa là không giảm giá.

**Câu hỏi:** bản ghi nào phải bị từ chối? Bản ghi nào được điền 0, và tại sao?

**Đáp án:** O01 có gross 0 thật, hợp lệ nếu các trường khác đạt. O02 thiếu gross bắt buộc → **REJECT/HOLD**, không tự thay bằng 0. O03 được dùng discount 0 **theo hợp đồng**, kèm `discount_defaulted=true` và giữ raw NULL.

### Bài tập B — Tính đúng các chỉ số

Dùng 12 raw rows ở mục 6.

**Yêu cầu:**

1. Bao nhiêu raw, ACCEPT và REJECT?
2. Bao nhiêu raw rows có discount NULL?
3. Bao nhiêu accepted rows được default discount?
4. Bao nhiêu accepted rows có channel code NULL nhưng được hiển thị fallback?
5. Tính accepted default share và tổng gross/discount/net.

**Đáp án:**

1. **12 raw, 6 ACCEPT, 6 REJECT**.
2. **3 raw rows** (R02, R04, R11).
3. **2 accepted rows** (R02, R11).
4. **2** (R07, R10).
5. Default share = **2/6 = 33,33%**; gross **970.000 VND**, discount **20.000 VND**, net **950.000 VND**.

### Bài tập C — Placeholder khác nhau theo trường

~~~text
channel_raw = " N/A "
promo_raw   = " N/A "
order_id    = " 00042 "
promo_raw_2 = "0"
~~~

**Câu hỏi:** có nên chuyển tất cả về một kiểu `NULL`? Có nên ép order ID thành 42 không?

**Đáp án:** Không. Hợp đồng của bài nói `N/A` tại channel là **kênh chưa được cung cấp**, tại promo là **không có mã khuyến mãi** — cùng chuỗi nhưng ý nghĩa trạng thái khác nhau. `promo_raw_2="0"` là mã hợp lệ, phải giữ. `order_id` được trim khoảng trắng ngoài nhưng giữ `"00042"`; ép integer 42 làm mất thông tin danh tính.

### Bài tập D — Thứ tự thao tác có ảnh hưởng gì?

Hai pipeline xử lý `gross_raw="12.34"`.

- Pipeline A: xóa dấu chấm, ép số, sau đó xét số có không âm.
- Pipeline B: kiểm tra grammar VND, sau đó mới ép số nếu đạt.

**Câu hỏi:** pipeline nào đúng với hợp đồng bài học? Vì sao?

**Đáp án:** Pipeline B đúng, vì `12.34` có nhóm nghìn sai nên **REJECT_GROSS_FORMAT**. Pipeline A biến chuỗi lỗi thành 1234, gây sai accuracy và che nguồn lỗi.

### Bài tập E — Thiếu do không có dữ liệu đến

Nguồn có manifest final gồm 1.000 order ID, pipeline raw nhận được 980 ID; trong 980 có 20 hàng thiếu customer ID.

**Câu hỏi:** `COUNT(customer_id IS NULL)` có thể phát hiện cả 40 vấn đề không? Nên công bố gì?

**Đáp án:** Không. Có **20 order chưa đến**, không xuất hiện thành dòng NULL; và **20 hàng đã nhận thiếu customer ID**. Cần báo **received coverage = 980/1.000 = 98%**, missing customer trong raw = **20/980 ≈ 2,04%** và các trạng thái điều tra theo ID/snapshot. Không cộng thành “40 bản ghi thiếu customer ID”, vì 20 ID chưa đến có thể chưa biết nội dung.

### Bài tập F — Imputation thống kê và nguồn thời gian

Một mô hình dự đoán nhu cầu dùng median của toàn năm 2026 để điền giá trị thiếu của tháng 1/2026, rồi đánh giá hiệu năng như một dự đoán **tại thời điểm tháng 1**.

**Câu hỏi:** rủi ro gì? Hướng xử lý?

**Đáp án:** Median toàn năm chứa thông tin **tương lai** so với thời điểm dự đoán, gây **data leakage**. Cần học tham số imputer từ dữ liệu quá khứ/tập train có sẵn tại thời điểm đó, áp dụng cho tập đánh giá tương lai, ghi version và đánh giá bias/uncertainty.

### Bài tập G — Có được “sửa” bằng modal value không?

90% đơn đến từ kênh WEB, 10% từ POS/APP. Có 50 đơn không có channel. Một rule gán tất cả channel NULL thành WEB.

**Câu hỏi:** sau default tỷ lệ non-NULL là 100% có đủ chứng minh dữ liệu chính xác không? Biện pháp thay thế?

**Đáp án:** Không. Việc gán mode làm **mất trạng thái unknown** và có thể sai với 50 đơn, làm tăng giả tỷ lệ WEB. Nên giữ `channel_code=NULL`, hiển thị label dự phòng, theo dõi `unknown_channel_rate` và sửa upstream. Nếu mô hình phân tích dùng estimate, phải đánh dấu **ESTIMATED** và đánh giá tác động theo nhóm; không biến thành mã thực đã xác minh.

### Bài tập H — Quản trị thay đổi hợp đồng

Nguồn `PORTAL_VN` ban đầu dùng discount NULL = không giảm giá. Sau cập nhật API, NULL nghĩa là **discount chưa được tính xong**.

**Câu hỏi:** có tiếp tục `COALESCE(discount,0)` được không? Cần sửa gì?

**Đáp án:** **Không.** Hợp đồng mới làm thay đổi ngữ nghĩa. Cần phiên bản mới cho source contract, điều chỉnh rule để NULL thành `PENDING_DISCOUNT`/HOLD theo rủi ro, bảo toàn timestamp, xác minh cutoff, regression test và đánh giá lại các kỳ bị ảnh hưởng. Không nên dùng một rule cũ trên hai schema versions.

## 19. Checklist trước khi vận hành

- [ ] Có **hợp đồng trường theo source/schema version**: required/optional, đơn vị, namespace, loại missing và ý nghĩa sentinel.
- [ ] Giữ raw bất biến, source reference, manifest, cutoff, `raw_id`, `ingested_at` và quyền truy cập phù hợp.
- [ ] Profile NULL, blank, placeholder **trước** mọi default hoặc imputation.
- [ ] Phân biệt `UNKNOWN`, `NOT_APPLICABLE`, `REDACTED`, `INVALID` và giá trị zero thật.
- [ ] Kiểm tra shape và domain trước parse; không dùng parse fail như bằng chứng một giá trị vốn không tồn tại.
- [ ] Không điền ID bắt buộc, gross amount, event time hoặc quyền truy cập bằng giá trị suy đoán.
- [ ] Mỗi phép thay có `replacement_method`, `rule_version`, `is_replaced`, evidence và owner.
- [ ] Default theo contract chỉ áp dụng khi **đúng nguồn, đúng trạng thái và đúng phiên bản**.
- [ ] Label trình bày và giá trị fact tách nhau; không lấy `CHƯA_XÁC_ĐỊNH` làm identity.
- [ ] Không xóa số 0 đầu của ID hoặc coi mã chuỗi `"0"` là thiếu.
- [ ] Giá trị dự đoán/ước lượng có cờ, sai số, phương pháp và giới hạn sử dụng.
- [ ] Đã kiểm thử leakage, bias, tương quan, phân phối và nhóm dữ liệu khi dùng statistical imputation.
- [ ] Kiểm tra lại cross-field/domain/reference/uniqueness và tổng tiền sau thay thế.
- [ ] Có row conservation và phân loại `ACCEPT`, `REJECT`, `HOLD`, `PENDING`, `UNKNOWN` đúng ngữ nghĩa.
- [ ] Chỉ công bố KPI đã có chính sách rõ về `SOURCE_PROVIDED`, `CONTRACT_DEFAULT` và `ESTIMATED`.
- [ ] Có đối soát source–target bằng manifest, không chỉ đo tỷ lệ trên accepted rows.
- [ ] Có cờ/metric về giá trị thay trên phần accepted và tỷ lệ raw missing trước thay.
- [ ] Publish idempotent; xử lý xung đột payload thay vì bỏ qua tất cả `ON CONFLICT`.
- [ ] Có hồi quy SQL–Java cho NULL, blank, sentinel, zero, Unicode và các biên tiền.
- [ ] Có SLO/cảnh báo theo source, field, nhóm đối tượng và tuổi pending/quarantine.
- [ ] Khi thay đổi contract/rule, giữ lịch sử phiên bản và tái đánh giá kỳ có liên quan.
- [ ] Kiểm soát đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## Ghi nhớ

- **Thiếu giá trị không có một ý nghĩa duy nhất**: NULL, blank, sentinel, không áp dụng, bị che giấu, parse failed và không nhận được bản ghi là các trường hợp khác nhau.
- **Không phải ô nào cũng cần được điền**. Với khóa định danh, tiền và thời gian trọng yếu, giữ trạng thái thiếu có truy vết thường an toàn hơn tạo một “giá trị có vẻ hợp lệ”.
- **Chỉ thay giá trị khi có hợp đồng hoặc phương pháp được phê duyệt**, đồng thời lưu raw, method, cờ thay thế, rule version và bằng chứng. Label hiển thị không đồng nghĩa fact đã được xác minh.
- **Đo chất lượng trước và sau làm sạch với mẫu số rõ ràng**; một bảng accepted toàn giá trị non-NULL không chứng minh nguồn đầy đủ hay dữ liệu chính xác.
- PostgreSQL và Java 17 giúp chuẩn hóa và kiểm chứng, nhưng pipeline đáng tin còn cần **source of truth, provenance, đối soát, idempotency, SLO và giám sát đủ sáu chiều DATA_QUALITY**.
