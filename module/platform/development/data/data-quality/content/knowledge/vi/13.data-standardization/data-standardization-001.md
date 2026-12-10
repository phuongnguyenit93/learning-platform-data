# Thiết kế chuỗi làm sạch có thứ tự và có thể kiểm chứng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **thứ tự làm sạch dữ liệu** ảnh hưởng đến tính đúng đắn, khả năng tái lập và các chỉ số chất lượng dữ liệu.
2. Thiết kế một **cleaning pipeline có hợp đồng rõ ràng**, từ dữ liệu nguồn bất biến đến bảng chuẩn hóa, bảng cách ly và kết quả kiểm tra.
3. Phân biệt các thao tác **chuẩn hóa biểu diễn**, **phân tích cú pháp**, **kiểm tra hợp lệ**, **đối chiếu danh mục**, **phân giải định danh**, **khử trùng** và **công bố**.
4. Giữ được dữ liệu gốc, dấu vết biến đổi, mã lý do lỗi, phiên bản quy tắc và snapshot để chứng minh một thay đổi là an toàn.
5. Viết ví dụ **PostgreSQL** xử lý tiền VND dạng chuỗi, ngày giờ ISO có offset, alias quốc gia và bản ghi lặp/xung đột mà không để phép ép kiểu trên dữ liệu lỗi làm hỏng cả batch.
6. Hiện thực chuỗi tương đương bằng **Java 17** với kiểu bất biến, parser nghiêm ngặt, quyết định `ACCEPT` / `REJECT` / `HOLD_CONFLICT` / `SKIP_IDENTICAL_REPLAY`.
7. Xây bộ kiểm chứng gồm **đếm bảo toàn, đối soát tổng tiền, kiểm tra idempotency, kiểm tra các chiều DATA_QUALITY, giám sát theo công đoạn** và bài tập phân tích thứ tự biến đổi.

## 1. Vì sao “làm sạch xong” chưa đủ để tin dữ liệu?

Trong module **DATA_QUALITY**, chất lượng dữ liệu không chỉ là giá trị đúng định dạng. Một pipeline đáng tin phải kiểm soát **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; đồng thời lưu được bằng chứng dữ liệu đã trải qua những quy tắc nào.

Giả sử hệ thống nhận đơn có các trường thô:

~~~text
order_id_raw = " 00042 "
amount_raw   = "1.250.000"
currency_raw = " vnd "
country_raw  = "Viet Nam"
event_at_raw = "2026-12-09T09:00:00+07:00"
~~~

Một chuỗi làm sạch phù hợp với **hợp đồng nguồn cụ thể** có thể tạo:

~~~text
order_id     = "00042"
amount_minor = 1250000
currency     = "VND"
country_code = "VN"
event_at     = 2026-12-09T02:00:00Z
~~~

Tuy nhiên, nếu làm sai thứ tự hoặc tự suy đoán:

- Ép `" 00042 "` thành số nguyên `42` làm **mất số 0 đầu**, có thể gộp hai đối tượng khác nhau.
- Dùng `REPLACE(amount_raw, '.', '')` với **mọi** chuỗi biến `"12.34"` thành `1234` dù nhóm nghìn không hợp lệ.
- Thay một quốc gia không nhận diện được bằng `"VN"` làm **đẹp số liệu nhưng mất dấu lỗi**.
- Chọn hàng có `row_id` lớn nhất làm “bản mới” có thể ghi đè một đơn đúng bằng dữ liệu replay lỗi.
- Đổi `event_at_raw` thành thời điểm ingest làm độ trễ đầu cuối có vẻ ngắn hơn thực tế.

**Một chuỗi làm sạch tốt phải biến đổi giá trị có kiểm soát và giữ lại khả năng trả lời:** giá trị gốc là gì, luật nào tạo giá trị mới, sự kiện nào bị loại, tại sao và tác động tới số liệu cuối cùng ra sao?

## 2. Làm sạch và kiểm soát chất lượng: không phải một hành động duy nhất

### 2.1. Các loại thao tác

| Loại | Câu hỏi | Ví dụ | Hành động đúng |
|---|---|---|---|
| **Surface normalization** | Biểu diễn có khác nhau nhưng vẫn cùng nghĩa không? | `" vnd "` → `"VND"` | Chỉ thực hiện khi hợp đồng chấp thuận |
| **Parsing** | Chuỗi có chuyển được sang kiểu đích theo ngữ pháp nguồn không? | `"1.250.000"` → `1250000` VND | Kiểm tra pattern trước khi cast |
| **Validity check** | Giá trị có thuộc miền/điều kiện hợp lệ không? | Số tiền SALE phải dương | Gắn mã lỗi nếu vi phạm |
| **Reference mapping** | Bí danh có ánh xạ chuẩn được quản lý không? | `"Viet Nam"` → `"VN"` | Dùng mapping đã duyệt và version |
| **Cross-field check** | Các trường có cùng ngữ nghĩa và nhất quán không? | SALE có amount dương, currency đúng | Đánh giá sau khi parse thành công |
| **Identity / uniqueness** | Có phải cùng một sự kiện/đối tượng đã tồn tại không? | Đơn `00042` gửi lại với cùng nội dung | Xác minh business key và payload |
| **Reconciliation** | Đầu ra có khớp danh sách/giá trị kỳ vọng không? | Raw → accepted + rejects + hold + replay | Đối soát số lượng, tổng tiền hợp lệ |
| **Publication gate** | Đầu ra đủ tin để phục vụ người dùng chưa? | Mã đơn xung đột chưa phân xử | Chặn/cách ly theo rủi ro |

**Không phải mọi giá trị khác nhau đều cần bị sửa**, và không phải mọi lỗi đều có một giá trị thay thế an toàn. Với ID, tiền hoặc thông tin nhạy cảm, một “sửa tự động” thiếu căn cứ có thể tạo lỗi accuracy nghiêm trọng hơn dữ liệu gốc.

### 2.2. Sáu chiều DATA_QUALITY trong chuỗi làm sạch

| Chiều | Ví dụ rủi ro | Kiểm chứng |
|---|---|---|
| **Đầy đủ** | Thiếu `order_id` hoặc một sự kiện không đi tới đích | Required fields, manifest nguồn–đích |
| **Hợp lệ** | `"12.34"` sai ngữ pháp tiền VND; ngày 30/02 không tồn tại | Regex, kiểm tra lịch nghiêm ngặt |
| **Chính xác** | Đổi số tiền thiếu chứng từ; dùng tỷ giá sai | Đối soát nguồn chuẩn |
| **Nhất quán** | `"Viet Nam"` chưa mapping; country khác mã danh mục | Crosswalk/reference có version |
| **Duy nhất** | Replay bản ghi đã xử lý; hai payload khác nhau cùng business key | So khóa và payload đã chuẩn hóa |
| **Kịp thời** | Bản ghi nằm trong quarantine quá thời hạn | Tuổi lỗi, event-to-publish latency |

Để đạt một chiều, không được làm hỏng chiều khác. Ví dụ loại hết các dòng lỗi có thể tăng tỷ lệ validity trong bảng `clean`, nhưng khiến **completeness trên nguồn kỳ vọng giảm**. Phải công bố cả kết quả trên tập đã nhận và mẫu số nguồn.

## 3. Nguyên tắc thiết kế trước khi viết mã

### 3.1. Dữ liệu gốc phải có dấu vết và không bị ghi đè

Ưu tiên thiết kế nhiều lớp:

~~~text
RAW (bất biến)
   -> STANDARDIZED (biểu diễn và kiểu đã được kiểm chứng)
   -> VALIDATED (đạt quy tắc nghiệp vụ)
   -> RESOLVED (khóa, bản ghi lặp và xung đột đã xử lý)
   -> PUBLISHED (đủ điều kiện được phục vụ)

Mỗi bước không đạt:
   -> QUARANTINE / HOLD
   -> exception record + rule version + source reference
~~~

RAW nên giữ **payload gốc hoặc tham chiếu bất biến**, nguồn, thời điểm quan sát, offset/batch, event ID và hash kiểm tra nếu cần. Không được xóa raw để sau này không thể tái diễn một sai lệch.

### 3.2. Mỗi quy tắc có hợp đồng riêng

Tối thiểu cần mô tả:

- `rule_id`, `rule_version`, owner và ngày hiệu lực.
- Dataset/source, grain, khóa, schema version.
- Điều kiện áp dụng (`APPLIES_IF`) và tập đủ điều kiện.
- Giá trị đầu vào và **ngữ pháp đầu vào được chấp nhận**.
- Chuyển đổi/kiểm tra, kiểu đầu ra, chính sách NULL.
- Mã lỗi, mức độ nghiêm trọng, hành động `REJECT`/`HOLD`/`WARN`.
- Giới hạn về sai số, currency, timezone, danh mục tham chiếu.
- Cutoff/snapshot, điều kiện công bố và dấu vết bằng chứng.

Ví dụ hợp đồng minh họa cho một nguồn đơn VND:

~~~yaml
contract_id: ORDER-PORTAL-VN-v1
source_system: PORTAL_VN
grain: one current order per source order_id
business_key: [source_system, order_id]
order_id:
  type: text
  strip_outer_ascii_spaces: true
  preserve_leading_zeros: true
  case_sensitive: true
amount:
  source_type: text
  currency: VND
  grammar: digits with optional dot groups of exactly three
  target_unit: VND integer minor unit
  sign_rule: strictly_positive_for_sale
currency:
  accepted_code_after_ascii_trim_and_upper: VND
country:
  reference: approved_country_alias_map_v1
event_at:
  format: ISO-8601 date-time with explicit +07:00 offset
  strict_calendar: true
deduplication:
  same_business_key_same_normalized_payload: identical_replay
  same_business_key_different_payload: hold_conflict
publication:
  no_failed_rules: true
  no_unresolved_conflicts: true
~~~

**Đây là đặc tả minh họa trong bài học**, không phải file cấu hình ngoài phạm vi hoặc quy định chung cho mọi nguồn. Ví dụ chỉ xét đơn `SALE` với tiền dương. Nguồn có `REFUND`, currency khác, DST hoặc mã định danh khác phải có **hợp đồng riêng**.

### 3.3. Các trạng thái kết quả nên tách biệt

| Trạng thái | Nghĩa | Hướng xử lý |
|---|---|---|
| `ACCEPT` | Đủ điều kiện xuất bản theo snapshot và version | Publish có idempotency |
| `REJECT` | Có lỗi có bằng chứng, chưa thể chuyển đổi an toàn | Quarantine, trả thông tin cho nguồn |
| `HOLD_CONFLICT` | Cùng khóa nghiệp vụ nhưng payload chuẩn hóa khác | Không tự chọn bản thắng |
| `SKIP_IDENTICAL_REPLAY` | Bản phát lại đã xác minh giống payload chuẩn | Không cộng đôi, vẫn giữ vết retry |
| `PENDING_REFERENCE` | Danh mục hoặc nguồn chuẩn chưa sẵn, vẫn trong hạn | Đánh giá lại có deadline |
| `UNKNOWN` | Chưa đủ chứng cứ đánh giá | Không coi PASS |
| `NOT_APPLICABLE` | Ngoài phạm vi quy tắc có lý do rõ | Báo tách khỏi mẫu số áp dụng |

Không dùng **một cột `is_valid`** để diễn tả toàn bộ tình trạng bản ghi, vì một row có thể đạt parser nhưng thất bại identity resolution. Cần lưu cả **stage results** và **final disposition**.

## 4. Chuỗi làm sạch đúng thứ tự

~~~mermaid
flowchart LR
    A["1. Ingest RAW bất biến"] --> B["2. Xác minh nguồn, schema, grain"]
    B --> C["3. Chuẩn hóa bề mặt có hợp đồng"]
    C --> D["4. Kiểm tra hình dạng / parse nghiêm ngặt"]
    D --> E["5. Kiểm tra domain và đối chiếu reference"]
    E --> F["6. Kiểm tra chéo thuộc tính"]
    F --> G["7. Phân giải business key, replay/conflict"]
    G --> H["8. Đối soát, đo metric và kiểm chứng"]
    H --> I{"Đủ điều kiện?"}
    I -->|Có| J["9. Publish idempotent + audit"]
    I -->|Không| K["Quarantine / hold / alert"]
~~~

### Bước 1 — Nhận dữ liệu gốc và ghi nhận chứng cứ

Ghi `raw_record_id`, `source_system`, schema version, batch/offset, payload gốc, `ingested_at` và tham chiếu đến manifest. Không chuẩn hóa hoặc thay giá trị tại bước này.

Nếu schema không đọc được, vẫn lưu payload gốc và **lỗi schema**, không bỏ hàng rồi báo số lượng bằng 0.

### Bước 2 — Xác nhận nguồn, grain, schema và đơn vị

Trước khi chuyển đổi, xác minh:

- Nguồn là `PORTAL_VN` hay một nguồn khác có quy ước khác?
- Một hàng là **đơn hiện hành**, **sự kiện đơn**, hay **lần thử thanh toán**?
- `amount_raw` có là VND **đơn vị nguyên** hay dạng số thập phân hai chữ số?
- `event_at_raw` có offset hay chỉ là local date-time?
- `order_id` có phân biệt `"00042"` với `"42"` không?

Không dùng một parser tiền chung để tự đoán các chuỗi `"1,234.56"` và `"1.234,56"`. Nếu không biết locale, nên **REJECT/UNKNOWN_SOURCE_CONTRACT**, không đoán rồi âm thầm tạo tiền sai.

### Bước 3 — Chuẩn hóa bề mặt an toàn

Chỉ thực hiện biến đổi được cam kết, ví dụ:

- Bỏ **khoảng trắng ASCII đầu/cuối** khỏi `order_id`, `currency` và alias country.
- Đưa mã `currency` về chữ hoa ASCII khi contract nói không phân biệt hoa/thường.
- Chuẩn hóa Unicode NFC cho **văn bản được phép**; không tự sửa mọi source ID theo cách này.
- Giữ **số 0 đầu** của `order_id`.
- Không bỏ dấu tiếng Việt hoặc dấu gạch nối để tăng tỷ lệ match nếu không có chính sách.

Đây là bước **chuẩn hóa biểu diễn**, không phải bước tuyên bố bản ghi đã đúng thực tế.

### Bước 4 — Kiểm tra ngữ pháp rồi mới parse

Ví dụ `amount_raw` của nguồn PORTAL_VN:

~~~text
"1250000"   -> hợp lệ
"1.250.000" -> hợp lệ
"125.000"   -> hợp lệ
"12.34"     -> sai nhóm nghìn
"1,250,000" -> sai quy ước nguồn
"-40.000"   -> không hợp lệ cho SALE
"NaN"       -> không phải tiền
~~~

Phải **xác minh grammar trước khi loại dấu phân nhóm và ép kiểu**. Nếu dùng `REPLACE(amount_raw, '.', '')` cho toàn tập, `"12.34"` biến thành `"1234"`, tạo một giá trị có vẻ hợp lệ nhưng sai nghĩa.

Với thời gian, regex cho hình dạng `YYYY-MM-DDTHH:MM:SS+07:00` vẫn **không chứng minh ngày 30/02 tồn tại**. Phải kiểm tra lịch Gregorian, giờ/phút/giây và offset; parser nghiêm ngặt hoặc bộ kiểm tra ngày an toàn là bắt buộc.

### Bước 5 — Kiểm tra miền và danh mục

Sau khi parse:

- Với đơn SALE của ví dụ: `amount_minor > 0`.
- `currency = VND`.
- Country phải ánh xạ qua **danh mục alias đã duyệt**, không dùng fuzzy match mặc định.
- Event time hợp lệ và nằm trong phạm vi chấp nhận nếu contract yêu cầu.
- Không tự điền missing amount bằng 0: số 0 là **một giá trị nghiệp vụ**, không tương đương thiếu.

Danh mục tham chiếu cũng phải có **version, owner, thời gian hiệu lực**. Nếu hai alias cùng có hiệu lực nhưng trỏ hai mã khác nhau, đó là **mâu thuẫn reference** cần xử lý, không được chọn mapping ngẫu nhiên.

### Bước 6 — Kiểm tra các trường có quan hệ

Ví dụ quy tắc chéo:

~~~text
IF event_type = SALE
THEN amount_minor > 0
AND currency = VND
AND event_at is valid
AND order_id is present
~~~

Trong pipeline rộng hơn:

- `REFUND` có chính sách dấu riêng.
- `settlement_date` không được suy tùy tiện từ ingest time.
- Tổng dòng chi tiết phải phù hợp tổng order theo quy tắc thuế/phí.
- Một payment chỉ có thể liên kết tới một order hợp lệ theo contract.

Không gọi `VALID` chỉ vì từng cột riêng lẻ đã parse.

### Bước 7 — Phân giải khóa và bản ghi lặp

Sau khi có **business key và payload chuẩn hóa đủ tin**, đối chiếu trên cùng scope:

- **Cùng khóa, cùng payload sau chuẩn hóa:** có thể là **replay giống hệt**.
- **Cùng khóa, payload khác:** **conflict** nếu bảng đích chỉ cho phép một bản và chưa có quy tắc phiên bản.
- **Khác business key nhưng cùng số tiền/tên:** không tự gọi duplicate.
- **Khác raw ID nhưng cùng business key:** raw ID kỹ thuật khác nhau không chứng minh hai đơn khác nhau.

Trong ví dụ, dữ liệu là **một bảng đơn hiện hành**; nếu là event log, khóa và logic dedup phải thay bằng `event_id` hoặc idempotency key đã thỏa thuận.

### Bước 8 — Đối soát và kiểm chứng

Tối thiểu:

\[
N_{\mathrm{raw}}
= N_{\mathrm{accepted}}
+ N_{\mathrm{rejected}}
+ N_{\mathrm{replay}}
+ N_{\mathrm{held}}
\]

Công thức áp dụng khi mỗi **hàng raw** có đúng một disposition cuối. Các lỗi theo từng rule có thể **đếm chồng nhau**, vì một hàng có thể sai nhiều điều kiện.

Phải tính thêm:

- Số khóa nghiệp vụ đã công bố.
- Số ID nguồn kỳ vọng chưa có đích.
- Tổng tiền đầu ra **trên tập được phép công bố**.
- Số xung đột chưa xử lý, tuổi lỗi, tỷ lệ parse fail và lỗi danh mục.
- Chất lượng trước–sau từng stage theo mẫu số và snapshot.

### Bước 9 — Công bố idempotent, giữ ngoại lệ

Chỉ công bố những bản ghi đạt đủ điều kiện, với `rule_version`, `reference_version`, `snapshot_id`, `published_at`. Giữ bản raw và disposition trong kho audit/quarantine được phân quyền.

Không tự **DELETE** lỗi hoặc ghi đè source of truth để làm sạch báo cáo.

## 5. Thứ tự biến đổi có thể thay đổi kết quả

### 5.1. Bỏ dấu phân nhóm trước kiểm tra hình dạng

Sai:

~~~text
input    = "12.34"
replace "." -> ""
output   = "1234"   (một giá trị trông hợp lệ)
~~~

Đúng:

~~~text
input = "12.34"
check grammar "groups of three digits" -> FAIL_AMOUNT_FORMAT
stop; preserve original and evidence
~~~

### 5.2. Dùng CAST trước khi xác minh

Nếu SQL thực thi `amount_raw::numeric` trên chuỗi không hợp lệ, **một hàng lỗi có thể làm hỏng toàn truy vấn**. Hãy phân loại/validate ở CTE trước và chỉ cast trong nhánh đã kiểm tra chắc chắn, hoặc dùng chức năng safe parse phù hợp phiên bản database.

### 5.3. Khử trùng trước chuẩn hóa

Hai payload biểu diễn khác nhau:

~~~text
R01: order_id=" 00042 ", amount="1.250.000", currency=" vnd "
R07: order_id="00042",   amount="1250000",   currency="VND"
~~~

Nếu so chuỗi thô trước khi chuẩn hóa theo contract, có thể coi chúng là **hai đơn**. Nhưng sau khi chuẩn hóa và xác minh ngữ nghĩa, chúng có thể là **một bản ghi lặp giống hệt**, cần tránh công bố hai lần.

Ngược lại, **chuẩn hóa quá mạnh** (bỏ số 0 đầu, bỏ ký tự có nghĩa) có thể gộp nhầm hai đối tượng thật. Đúng thứ tự **không cứu được quy tắc chuẩn hóa sai**; phải có contract.

### 5.4. Điền giá trị mặc định trước khi đo thiếu

Nếu `country_raw = NULL` và pipeline điền ngay `"VN"`, các chỉ số required-field completeness sẽ không thấy lỗi. Hãy **đo missing trên raw**, chỉ sau đó mới áp dụng fallback nếu nghiệp vụ phê duyệt và lưu `imputed_flag`.

Không tự tính giá trị được suy diễn là **đã được nguồn xác nhận**.

### 5.5. Join reference trước khi xác nhận khóa duy nhất

Nếu danh mục alias country có hai hàng cho cùng `alias_text`, join sẽ nhân một order thành hai hàng. Sau đó `COUNT(*)` và `SUM(amount)` đều sai.

Hãy kiểm tra **uniqueness/hiệu lực của danh mục trước khi join**; nếu mapping mơ hồ, trạng thái **UNKNOWN/CONFLICT**, không chọn một hàng bằng `LIMIT 1`.

### 5.6. Sửa lỗi bằng bản đến sau

Nếu hai raw rows có cùng `order_id` nhưng số tiền khác nhau, chọn bản có `ingested_at` lớn nhất có thể nhận **replay cũ đến muộn**. Chỉ chọn bản mới khi có **version/sequence authoritative**, chính sách xử lý tie và bằng chứng thay đổi.

### 5.7. Cộng tiền sau join 1:N

Đơn O01 có ba dòng chi tiết. Join order với item rồi cộng `order.amount` làm order bị cộng ba lần. Trong bước đối soát, phải **đặt đúng grain và cardinality**, không dùng `SUM(DISTINCT amount)` để chữa, vì các đơn khác nhau có thể có số tiền bằng nhau.

## 6. Bộ dữ liệu thực hành: mười hai hàng, một hợp đồng nguồn

Nguồn minh họa `PORTAL_VN` phát **mỗi đơn hiện hành theo khóa `(source_system, order_id)`**. Tiền là VND nguyên; country là quốc gia đăng ký, được ánh xạ từ danh mục duyệt; timestamp bắt buộc dạng `YYYY-MM-DDTHH:MM:SS+07:00`. Tất cả raw ID chỉ dùng để truy vết.

| raw_id | order_id_raw | amount_raw | currency_raw | country_raw | Vấn đề / kỳ vọng |
|---|---|---|---|---|---|
| R01 | `" 00042 "` | `"1.250.000"` | `" vnd "` | Viet Nam | Bản hợp lệ sau chuẩn hóa |
| R02 | `"00043"` | `"200.000"` | VND | VN | Hợp lệ riêng lẻ, chờ kiểm tra khóa |
| R03 | `"00044"` | `"-40.000"` | VND | Vietnam | Sai ngữ pháp SALE/âm |
| R04 | `"00045"` | `"12.34"` | VND | VN | Nhóm nghìn sai |
| R05 | `"00046"` | `"100.000"` | VND | XX | Alias quốc gia chưa duyệt |
| R06 | `"00047"` | `"100.000"` | VND | VN | Ngày 30/02 không tồn tại |
| R07 | `"00042"` | `"1250000"` | VND | VN | Replay chuẩn hóa trùng R01 |
| R08 | `"00043"` | `"201.000"` | VND | VN | Cùng khóa R02 nhưng khác tiền |
| R09 | `"00048"` | `"150.000"` | USD | VN | Currency ngoài hợp đồng |
| R10 | `"   "` | `"150.000"` | VND | VN | Thiếu order ID |
| R11 | `"00050"` | `"50.000"` | VND | Việt Nam | Hợp lệ; alias được duyệt |
| R12 | `"00051"` | `"300.000"` | VND | VN | Hợp lệ |

Các mốc `event_at_raw` tương ứng là:

~~~text
R01 2026-12-09T09:00:00+07:00
R02 2026-12-09T09:05:00+07:00
R03 2026-12-09T09:10:00+07:00
R04 2026-12-09T09:15:00+07:00
R05 2026-12-09T09:20:00+07:00
R06 2026-02-30T09:00:00+07:00  <-- ngày không tồn tại
R07 2026-12-09T09:00:00+07:00
R08 2026-12-09T09:05:00+07:00
R09 2026-12-09T09:30:00+07:00
R10 2026-12-09T09:35:00+07:00
R11 2026-12-09T09:40:00+07:00
R12 2026-12-09T10:00:00+07:00
~~~

### 6.1. Kết quả mong đợi

Sau **các rule theo thứ tự**, kết quả được phân nhóm:

| Quyết định cuối | raw_id | Số hàng |
|---|---|---:|
| `ACCEPT` | R01, R11, R12 | **3** |
| `SKIP_IDENTICAL_REPLAY` | R07 | **1** |
| `HOLD_CONFLICT` | R02, R08 | **2** |
| `REJECT` theo các mã lỗi cụ thể | R03, R04, R05, R06, R09, R10 | **6** |
| **Tổng** | | **12** |

Tổng tiền có thể công bố trong ví dụ:

\[
1.250.000+50.000+300.000
=1.600.000\text{ VND}.
\]

Không cộng R02 hoặc R08 vào tổng khi chưa giải quyết xung đột. R07 là bản phát lại cùng nội dung đã được chứng minh, nên cũng không được cộng lần thứ hai.

**Kết quả 3 ACCEPT không có nghĩa pipeline “làm sạch 100%”.** Chỉ 3/12 hàng raw có thể được công bố; 9 hàng còn lại có disposition cụ thể, trong đó một replay giống hệt có thể là hiện tượng vận hành được chấp nhận. Phải phân loại rủi ro và mẫu số trước khi gắn nhãn chất lượng.

## 7. PostgreSQL: tạo raw và danh mục alias

Các ví dụ chạy trên PostgreSQL với **bảng tạm**, phù hợp môi trường thực hành. Trong hệ thống thật, raw nên ở vùng bất biến có retention và phân quyền.

~~~sql
CREATE TEMP TABLE dq_raw_orders (
    raw_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    order_id_raw TEXT,
    amount_raw TEXT,
    currency_raw TEXT,
    country_raw TEXT,
    event_at_raw TEXT
);

CREATE TEMP TABLE dq_country_alias (
    alias_text TEXT PRIMARY KEY,
    canonical_country TEXT NOT NULL
);

INSERT INTO dq_country_alias VALUES
    ('VN', 'VN'),
    ('Viet Nam', 'VN'),
    ('Vietnam', 'VN'),
    ('Việt Nam', 'VN');

INSERT INTO dq_raw_orders VALUES
 ('R01','PORTAL_VN',' 00042 ','1.250.000',' vnd ',
  'Viet Nam','2026-12-09T09:00:00+07:00'),
 ('R02','PORTAL_VN','00043','200.000','VND',
  'VN','2026-12-09T09:05:00+07:00'),
 ('R03','PORTAL_VN','00044','-40.000','VND',
  'Vietnam','2026-12-09T09:10:00+07:00'),
 ('R04','PORTAL_VN','00045','12.34','VND',
  'VN','2026-12-09T09:15:00+07:00'),
 ('R05','PORTAL_VN','00046','100.000','VND',
  'XX','2026-12-09T09:20:00+07:00'),
 ('R06','PORTAL_VN','00047','100.000','VND',
  'VN','2026-02-30T09:00:00+07:00'),
 ('R07','PORTAL_VN','00042','1250000','VND',
  'VN','2026-12-09T09:00:00+07:00'),
 ('R08','PORTAL_VN','00043','201.000','VND',
  'VN','2026-12-09T09:05:00+07:00'),
 ('R09','PORTAL_VN','00048','150.000','USD',
  'VN','2026-12-09T09:30:00+07:00'),
 ('R10','PORTAL_VN','   ','150.000','VND',
  'VN','2026-12-09T09:35:00+07:00'),
 ('R11','PORTAL_VN','00050','50.000','VND',
  'Việt Nam','2026-12-09T09:40:00+07:00'),
 ('R12','PORTAL_VN','00051','300.000','VND',
  'VN','2026-12-09T10:00:00+07:00');
~~~

Trong bộ dữ liệu này, alias quốc gia được viết **chính xác như cách nguồn được phép gửi**. SQL minh họa chỉ `BTRIM` khoảng trắng; nếu một hệ thống gửi chuỗi Unicode ở dạng NFD, bước Unicode NFC phải được thực hiện theo contract ở tầng nhận/chuẩn hóa và ghi version. Không mặc định PostgreSQL `UPPER()` tương đương đầy đủ với Unicode casefold trong mọi locale.

### 7.1. Data profiling trước khi sửa

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE order_id_raw IS NULL
           OR BTRIM(order_id_raw) = ''
    ) AS raw_missing_order_id,
    COUNT(*) FILTER (
        WHERE amount_raw IS NULL
           OR BTRIM(amount_raw) = ''
    ) AS raw_missing_amount,
    COUNT(*) FILTER (
        WHERE currency_raw IS NULL
           OR BTRIM(currency_raw) = ''
    ) AS raw_missing_currency,
    COUNT(*) FILTER (
        WHERE country_raw IS NULL
           OR BTRIM(country_raw) = ''
    ) AS raw_missing_country,
    COUNT(*) FILTER (
        WHERE event_at_raw IS NULL
           OR BTRIM(event_at_raw) = ''
    ) AS raw_missing_event_time
FROM dq_raw_orders;
~~~

Kết quả: `raw_rows = 12`, `raw_missing_order_id = 1` (R10), các cột missing khác bằng **0**. Nhưng **không có missing amount** không có nghĩa amount đã hợp lệ: R03/R04 vẫn phải bị kiểm tra cú pháp.

Trước mọi phép join reference, kiểm tra bảng `dq_country_alias` không có hai mapping khác nhau cùng hiệu lực. `PRIMARY KEY(alias_text)` ở ví dụ ngăn một alias trùng vật lý; trong bảng reference versioned, phải kiểm tra thêm **khoảng thời gian hiệu lực không chồng nhau**.

## 8. PostgreSQL: parse an toàn và phân loại lỗi theo thứ tự

### 8.1. Tránh cast trực tiếp một chuỗi chưa hợp lệ

Ví dụ **không nên chạy trên dữ liệu thô không tin cậy**:

~~~sql
-- Sai về thứ tự: REPLACE sẽ che "12.34".
SELECT REPLACE(amount_raw, '.', '')::numeric
FROM dq_raw_orders;
~~~

Câu lệnh trên biến R04 thành 1234 và có nguy cơ gây lỗi khi chuỗi chứa ký tự không phải số. Cần xác minh grammar trước và chỉ cast những giá trị hợp lệ.

### 8.2. Kiểm tra mẫu số tiền VND

Trong ví dụ, amount chỉ có hai dạng:

- Chữ số liên tục: `"1250000"`.
- Nhóm nghìn chuẩn bằng dấu chấm: `"1.250.000"`.

Regex PostgreSQL minh họa:

~~~sql
SELECT raw_id, amount_raw,
       BTRIM(amount_raw) ~
           '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$'
           AS amount_shape_ok
FROM dq_raw_orders
ORDER BY raw_id;
~~~

Regex yêu cầu **một hoặc nhiều nhóm ba chữ số** nếu có dấu chấm. Vì vậy R04 `"12.34"` bị từ chối. Regex không tự kiểm tra **mức tiền dương**, hạn mức sản phẩm hoặc tính chính xác so với chứng từ; đó là các quy tắc riêng sau parse.

### 8.3. Kiểm tra lịch trước khi chuyển timestamp

Ngày `2026-02-30` có hình dạng ISO đúng nhưng **không tồn tại**. Trong SQL PostgreSQL, `::timestamptz` có thể ném lỗi với chuỗi lịch sai. Một cách an toàn cho **format +07:00 cố định của ví dụ** là:

1. Kiểm tra biểu thức chính quy về đúng từng vị trí.
2. Tách các thành phần số **chỉ khi hình dạng đạt**.
3. Tính số ngày tối đa của tháng, bao gồm năm nhuận.
4. Kiểm tra giờ 0–23, phút/giây 0–59.
5. Chỉ cast khi mọi điều kiện đều đạt.

Cách dưới đây **không phải parser timestamp phổ quát**: nó chỉ thực hiện hợp đồng nguồn `PORTAL_VN` với offset `+07:00`. Với nhiều timezone và DST, nên dùng parser nghiêm ngặt theo IANA zone trong Java/dịch vụ chuyên biệt, hoặc chức năng kiểm tra đầu vào phù hợp phiên bản PostgreSQL.

### 8.4. Tạo view kết quả chuẩn hóa đã kiểm tra

~~~sql
CREATE TEMP VIEW dq_cleaning_evaluated AS
WITH surface AS (
    SELECT
        raw_id,
        source_system,
        NULLIF(BTRIM(order_id_raw), '') AS order_id,
        NULLIF(BTRIM(amount_raw), '') AS amount_text,
        UPPER(NULLIF(BTRIM(currency_raw), '')) AS currency_code,
        NULLIF(BTRIM(country_raw), '') AS country_text,
        NULLIF(BTRIM(event_at_raw), '') AS event_time_text
    FROM dq_raw_orders
),
shape_checks AS (
    SELECT
        s.*,
        COALESCE(
          amount_text ~
            '^([0-9]{1,3}([.][0-9]{3})+|[0-9]+)$',
          FALSE
        ) AS amount_shape_ok,
        COALESCE(
          event_time_text ~
            '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[+]07:00$',
          FALSE
        ) AS time_shape_ok
    FROM surface AS s
),
parts AS (
    SELECT
        x.*,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 1, 4)::integer
        END AS yr,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 6, 2)::integer
        END AS mon,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 9, 2)::integer
        END AS dy,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 12, 2)::integer
        END AS hr,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 15, 2)::integer
        END AS mi,
        CASE WHEN time_shape_ok
             THEN SUBSTRING(event_time_text, 18, 2)::integer
        END AS sec
    FROM shape_checks AS x
),
calendar_days AS (
    SELECT
        p.*,
        CASE
          WHEN mon IN (1,3,5,7,8,10,12) THEN 31
          WHEN mon IN (4,6,9,11) THEN 30
          WHEN mon = 2 THEN
            CASE
              WHEN MOD(yr, 400) = 0
                OR (MOD(yr, 4) = 0 AND MOD(yr, 100) <> 0)
                THEN 29
              ELSE 28
            END
          ELSE 0
        END AS days_in_month
    FROM parts AS p
),
safe_parsed AS (
    SELECT
        d.*,
        CASE WHEN amount_shape_ok
             THEN REPLACE(amount_text, '.', '')::numeric
        END AS amount_minor,
        CASE
          WHEN time_shape_ok
           AND yr BETWEEN 1 AND 9999
           AND mon BETWEEN 1 AND 12
           AND dy BETWEEN 1 AND days_in_month
           AND hr BETWEEN 0 AND 23
           AND mi BETWEEN 0 AND 59
           AND sec BETWEEN 0 AND 59
          THEN event_time_text::timestamptz
        END AS event_at
    FROM calendar_days AS d
)
SELECT
    p.raw_id,
    p.source_system,
    p.order_id,
    p.amount_minor,
    p.currency_code,
    m.canonical_country AS country_code,
    p.event_at,
    CASE
      WHEN p.source_system IS DISTINCT FROM 'PORTAL_VN'
        THEN 'FAIL_UNKNOWN_SOURCE_CONTRACT'
      WHEN p.order_id IS NULL
        THEN 'FAIL_MISSING_ORDER_ID'
      WHEN p.currency_code IS DISTINCT FROM 'VND'
        THEN 'FAIL_CURRENCY'
      WHEN p.amount_text IS NULL
        THEN 'FAIL_MISSING_AMOUNT'
      WHEN NOT p.amount_shape_ok
        THEN 'FAIL_AMOUNT_FORMAT'
      WHEN p.amount_minor <= 0
        THEN 'FAIL_AMOUNT_DOMAIN'
      WHEN p.country_text IS NULL
        THEN 'FAIL_MISSING_COUNTRY'
      WHEN m.canonical_country IS NULL
        THEN 'FAIL_COUNTRY_UNMAPPED'
      WHEN p.event_time_text IS NULL
        THEN 'FAIL_MISSING_EVENT_TIME'
      WHEN p.event_at IS NULL
        THEN 'FAIL_TIMESTAMP'
      ELSE 'READY_FOR_DEDUP'
    END AS stage_result
FROM safe_parsed AS p
LEFT JOIN dq_country_alias AS m
  ON m.alias_text = p.country_text;
~~~

**Vì sao truy vấn này không chết khi có R06?** Giá trị timestamp chỉ được ép kiểu trong `CASE` sau khi đã kiểm tra hình dạng, tháng/năm nhuận/ngày và giờ. R06 có ngày 30/02 nên nhánh cast không được chọn; `event_at` là NULL và `stage_result = FAIL_TIMESTAMP`.

Các điểm cần lưu ý khi triển khai:

- Quy tắc SQL chỉ chấp nhận offset `+07:00` và giây nguyên từ `00` tới `59`; nếu nguồn hỗ trợ phần lẻ giây, offset khác hoặc timezone IANA, cần **mở rộng hợp đồng và parser**.
- `UPPER()` ở ví dụ áp dụng cho mã currency ASCII. Không nên tự UPPER mọi ID nguồn.
- `BTRIM` loại khoảng trắng theo mặc định ở hai đầu, **không làm mất số 0 đầu**.
- `LEFT JOIN` giúp country chưa mapping **vẫn có hàng để báo lỗi**.
- `source_system` phải được kiểm tra theo hợp đồng; nếu nguồn khác PORTAL_VN xuất hiện, cần từ chối hoặc chuyển đến parser của nguồn đó, không xử lý như dữ liệu cùng locale.
- View thể hiện **một reason code ưu tiên**; trong production nên lưu thêm **các cờ lỗi độc lập** nếu cần biết một hàng sai nhiều quy tắc cùng lúc.

### 8.5. Xem kết quả và số hàng mỗi mã lỗi

~~~sql
SELECT
    raw_id, order_id, amount_minor, currency_code,
    country_code, event_at, stage_result
FROM dq_cleaning_evaluated
ORDER BY raw_id;
~~~

~~~sql
SELECT stage_result, COUNT(*) AS affected_rows
FROM dq_cleaning_evaluated
GROUP BY stage_result
ORDER BY stage_result;
~~~

Kết quả mong đợi: `READY_FOR_DEDUP = 6`; sáu hàng còn lại có lỗi:

- R03, R04 → `FAIL_AMOUNT_FORMAT`.
- R05 → `FAIL_COUNTRY_UNMAPPED`.
- R06 → `FAIL_TIMESTAMP`.
- R09 → `FAIL_CURRENCY`.
- R10 → `FAIL_MISSING_ORDER_ID`.

R01, R02, R07, R08, R11, R12 **chỉ mới qua bước parse và validation**. Chúng chưa được tuyên bố đủ điều kiện công bố vì còn bước kiểm tra business key và payload.

## 9. PostgreSQL: khử trùng và giữ xung đột thay vì chọn ngẫu nhiên

### 9.1. Vì sao khử trùng sau parse?

R01 và R07 có chuỗi raw khác nhau nhưng cùng:

~~~text
source_system = PORTAL_VN
order_id      = 00042
amount_minor  = 1250000
currency      = VND
country_code  = VN
event_at      = 2026-12-09T02:00:00Z
~~~

Đây là **hai biểu diễn của cùng payload chuẩn hóa** trong hợp đồng bài học. Một bản có thể được xem là replay giống hệt; bản còn lại là đại diện được công bố **một lần**.

R02/R08 cùng `order_id=00043`, `event_at`, country, currency nhưng amount khác **200.000 và 201.000 VND**. Chúng là **xung đột nội dung**, không được tự chọn R08 chỉ vì xuất hiện sau.

### 9.2. Tạo view quyết định sau khi kiểm tra khóa

~~~sql
CREATE TEMP VIEW dq_order_disposition AS
WITH valid_rows AS (
    SELECT *
    FROM dq_cleaning_evaluated
    WHERE stage_result = 'READY_FOR_DEDUP'
),
by_business_key AS (
    SELECT
        source_system, order_id,
        COUNT(*) AS copies,
        COUNT(DISTINCT (
            amount_minor, currency_code, country_code, event_at
        )) AS distinct_payload_versions
    FROM valid_rows
    GROUP BY source_system, order_id
),
numbered AS (
    SELECT
        v.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, order_id
            ORDER BY raw_id
        ) AS occurrence
    FROM valid_rows AS v
)
SELECT
    n.*,
    g.copies,
    g.distinct_payload_versions,
    CASE
      WHEN g.distinct_payload_versions > 1
        THEN 'HOLD_CONFLICT'
      WHEN n.occurrence > 1
        THEN 'SKIP_IDENTICAL_REPLAY'
      ELSE 'ACCEPT'
    END AS disposition
FROM numbered AS n
JOIN by_business_key AS g
  ON g.source_system = n.source_system
 AND g.order_id = n.order_id;
~~~

**Điểm thiết kế:** `ROW_NUMBER()` được dùng để chọn một đại diện **chỉ sau khi đã chứng minh mọi payload trong nhóm bằng nhau**. Với nhóm có nhiều phiên bản payload, tất cả hàng bị `HOLD_CONFLICT`, không có “bản thắng” tự động.

Khi cần đối soát replay ngoài cùng batch, business key phải được so với **snapshot bảng đích và lịch sử xử lý**. Ví dụ chỉ minh họa dedup nội bộ một batch; nó không tự ngăn sự kiện được nạp lại ở batch kế tiếp.

### 9.3. Xem quyết định

~~~sql
SELECT
    raw_id, order_id, amount_minor,
    copies, distinct_payload_versions, disposition
FROM dq_order_disposition
ORDER BY raw_id;
~~~

Kết quả:

| raw_id | order_id | amount_minor | disposition |
|---|---|---:|---|
| R01 | 00042 | 1250000 | ACCEPT |
| R02 | 00043 | 200000 | HOLD_CONFLICT |
| R07 | 00042 | 1250000 | SKIP_IDENTICAL_REPLAY |
| R08 | 00043 | 201000 | HOLD_CONFLICT |
| R11 | 00050 | 50000 | ACCEPT |
| R12 | 00051 | 300000 | ACCEPT |

**Không coi một replay giống hệt là bản ghi bị mất hoặc bản ghi cần xóa khỏi raw.** Raw vẫn giữ cả R01 và R07, trong khi bảng sản phẩm chỉ có một order `00042`.

## 10. PostgreSQL: kiểm chứng kết quả trước khi công bố

### 10.1. Đếm bảo toàn toàn bộ raw rows

Dùng `LEFT JOIN` từ **tập raw** tới các view đánh giá để không làm mất những hàng bị từ chối.

~~~sql
WITH final_decisions AS (
    SELECT
        r.raw_id,
        CASE
          WHEN e.stage_result <> 'READY_FOR_DEDUP'
            THEN 'REJECT'
          ELSE d.disposition
        END AS final_disposition
    FROM dq_raw_orders AS r
    JOIN dq_cleaning_evaluated AS e
      ON e.raw_id = r.raw_id
    LEFT JOIN dq_order_disposition AS d
      ON d.raw_id = r.raw_id
)
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE final_disposition = 'ACCEPT'
    ) AS accepted,
    COUNT(*) FILTER (
        WHERE final_disposition = 'REJECT'
    ) AS rejected,
    COUNT(*) FILTER (
        WHERE final_disposition = 'HOLD_CONFLICT'
    ) AS held,
    COUNT(*) FILTER (
        WHERE final_disposition = 'SKIP_IDENTICAL_REPLAY'
    ) AS replay_skipped,
    COUNT(*) FILTER (
        WHERE final_disposition IS NULL
    ) AS unresolved
FROM final_decisions;
~~~

Kết quả mong đợi:

~~~text
raw_rows       = 12
accepted       = 3
rejected       = 6
held           = 2
replay_skipped = 1
unresolved     = 0
~~~

Kiểm chứng đếm:

\[
12=3+6+2+1.
\]

**Giới hạn:** Truy vấn giả định mỗi raw ID có đúng một hàng trong `dq_cleaning_evaluated` và tối đa một hàng trong `dq_order_disposition`. Trong production nên kiểm tra **uniqueness của khóa theo từng stage** và xem `COUNT(*)` trước/sau join để không làm đẹp kết quả bằng một `JOIN` nhiều-nhiều ngoài dự kiến.

### 10.2. Kiểm chứng tổng tiền xuất bản

~~~sql
SELECT
    COUNT(*) AS published_orders,
    SUM(amount_minor) AS published_amount_vnd
FROM dq_order_disposition
WHERE disposition = 'ACCEPT';
~~~

Kết quả: **3 orders**, tổng tiền **1.600.000 VND**. Số tiền đang ở dạng `NUMERIC` nguyên VND nên phép cộng chính xác trong giới hạn hệ quản trị; không chuyển thành `float` trước khi so nguồn.

**Không so tổng 1.600.000 với tổng mọi raw amount** vì raw có lỗi parse, replay và xung đột. Cần chia các nhóm rõ và đối soát với nguồn chuẩn của **tập đơn đã được phép công bố**.

### 10.3. Kiểm tra khóa nghiệp vụ ở đầu ra

~~~sql
SELECT
    source_system, order_id, COUNT(*) AS copies
FROM dq_order_disposition
WHERE disposition = 'ACCEPT'
GROUP BY source_system, order_id
HAVING COUNT(*) > 1;
~~~

Kỳ vọng **không có dòng**. Nếu có, phải chặn publish vì bước dedup hoặc phép join đã vi phạm grain.

### 10.4. Không dùng tỷ lệ PASS trên phần còn lại làm đánh giá toàn nguồn

Nếu chỉ công bố bảng accepted và tính `COUNT(valid)/COUNT(*)`, có thể nhận **100%** vì tất cả hàng không đạt đã bị loại. Con số này chỉ cho thấy **quy tắc ở tầng đích** đang giữ guardrail, không phản ánh **chất lượng nguồn**.

Dashboard nên có đồng thời:

- Raw rows và expected source IDs.
- Row-level disposition: accepted, reject, replay, hold.
- Unique business keys accepted.
- Error count theo reason code, tuổi lỗi và phân nhóm nguồn.
- Chênh lệch amount giữa tập accepted và chứng từ/manifest kỳ vọng.
- Số bản ghi chưa công bố và thời điểm trượt SLO.

## 11. Java 17: hiện thực chuỗi làm sạch có thứ tự

Ví dụ Java sau dùng các kiểu bất biến (`record`), phân tích `VND` theo ngữ pháp đã xác nhận và `OffsetDateTime` với ngày lịch nghiêm ngặt. Mỗi hàng nhận **kết quả ở bước đầu tiên không đạt**; chỉ những hàng `READY_FOR_DEDUP` được phân nhóm theo khóa.

### 11.1. Mã minh họa đầy đủ

~~~java
import java.math.BigInteger;
import java.text.Normalizer;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class OrderedCleaningPipeline {
    private static final Pattern VND_AMOUNT = Pattern.compile(
        "(?:[0-9]{1,3}(?:[.][0-9]{3})+|[0-9]+)"
    );
    private static final Pattern VIETNAM_OFFSET_TIME = Pattern.compile(
        "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
            + "[0-9]{2}:[0-9]{2}:[0-9]{2}[+]07:00"
    );
    private static final Map<String, String> COUNTRY_MAP = Map.of(
        "VN", "VN",
        "Viet Nam", "VN",
        "Vietnam", "VN",
        "Việt Nam", "VN"
    );

    record Raw(
        String rawId,
        String sourceSystem,
        String orderIdRaw,
        String amountRaw,
        String currencyRaw,
        String countryRaw,
        String eventAtRaw
    ) {}

    record Clean(
        String sourceSystem,
        String orderId,
        BigInteger amountMinor,
        String currency,
        String countryCode,
        Instant eventAt
    ) {}

    record Key(String sourceSystem, String orderId) {}

    record Parsed(Raw raw, Clean clean, String stageStatus) {}

    record Decision(
        String rawId,
        String disposition,
        String reason
    ) {}

    // Only ASCII space is stripped from the two ends,
    // matching the specified source contract and SQL BTRIM.
    static String trimOuterAsciiSpace(String value) {
        if (value == null) return null;
        int start = 0;
        int end = value.length();
        while (start < end && value.charAt(start) == ' ') {
            start++;
        }
        while (end > start && value.charAt(end - 1) == ' ') {
            end--;
        }
        return value.substring(start, end);
    }

    static String required(String value) {
        String normalized = trimOuterAsciiSpace(value);
        return normalized == null || normalized.isEmpty()
            ? null : normalized;
    }

    static Parsed fail(Raw raw, String code) {
        return new Parsed(raw, null, code);
    }

    static Parsed parse(Raw raw) {
        // 1. Source contract and required business key.
        if (!"PORTAL_VN".equals(raw.sourceSystem())) {
            return fail(raw, "FAIL_UNKNOWN_SOURCE_CONTRACT");
        }
        String orderId = required(raw.orderIdRaw());
        if (orderId == null) {
            return fail(raw, "FAIL_MISSING_ORDER_ID");
        }

        // 2. Currency representation and domain.
        String currency = required(raw.currencyRaw());
        if (currency != null) {
            currency = currency.toUpperCase(Locale.ROOT);
        }
        if (!"VND".equals(currency)) {
            return fail(raw, "FAIL_CURRENCY");
        }

        // 3. Validate amount grammar BEFORE stripping separators.
        String amountText = required(raw.amountRaw());
        if (amountText == null) {
            return fail(raw, "FAIL_MISSING_AMOUNT");
        }
        if (!VND_AMOUNT.matcher(amountText).matches()) {
            return fail(raw, "FAIL_AMOUNT_FORMAT");
        }
        BigInteger amount = new BigInteger(
            amountText.replace(".", "")
        );
        if (amount.signum() <= 0) {
            return fail(raw, "FAIL_AMOUNT_DOMAIN");
        }

        // 4. Normalize only the approved textual field.
        String country = required(raw.countryRaw());
        if (country == null) {
            return fail(raw, "FAIL_MISSING_COUNTRY");
        }
        country = Normalizer.normalize(
            country, Normalizer.Form.NFC
        );
        String countryCode = COUNTRY_MAP.get(country);
        if (countryCode == null) {
            return fail(raw, "FAIL_COUNTRY_UNMAPPED");
        }

        // 5. Strict offset-aware timestamp parsing.
        String timestampText = required(raw.eventAtRaw());
        if (timestampText == null) {
            return fail(raw, "FAIL_MISSING_EVENT_TIME");
        }
        if (!VIETNAM_OFFSET_TIME.matcher(
                timestampText).matches()) {
            return fail(raw, "FAIL_TIMESTAMP");
        }

        final OffsetDateTime eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                timestampText,
                DateTimeFormatter.ISO_OFFSET_DATE_TIME
            );
        } catch (DateTimeParseException ex) {
            return fail(raw, "FAIL_TIMESTAMP");
        }
        if (!eventTime.getOffset().equals(
                ZoneOffset.ofHours(7))) {
            return fail(raw, "FAIL_TIMESTAMP");
        }

        Clean clean = new Clean(
            raw.sourceSystem(),
            orderId,
            amount,
            currency,
            countryCode,
            eventTime.toInstant()
        );
        return new Parsed(raw, clean, "READY_FOR_DEDUP");
    }

    static Map<String, Decision> decide(
        List<Raw> rawRows
    ) {
        Map<String, Decision> result = new LinkedHashMap<>();
        Map<Key, List<Parsed>> groups = new HashMap<>();
        Set<String> rawIdsSeen = new HashSet<>();

        // 6. Parse/validate all rows before identity resolution.
        for (Raw raw : rawRows) {
            if (raw.rawId() == null
                    || !rawIdsSeen.add(raw.rawId())) {
                throw new IllegalArgumentException(
                    "Duplicate raw ID: " + raw.rawId());
            }
            Parsed parsed = parse(raw);
            if (!"READY_FOR_DEDUP".equals(parsed.stageStatus())) {
                result.put(raw.rawId(), new Decision(
                    raw.rawId(), "REJECT", parsed.stageStatus()
                ));
                continue;
            }
            Clean c = parsed.clean();
            Key key = new Key(c.sourceSystem(), c.orderId());
            groups.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(parsed);
        }

        // 7. Same normalized payload => identical replay.
        // Conflicting payloads => hold ALL records in the group.
        for (List<Parsed> group : groups.values()) {
            group.sort(Comparator.comparing(
                p -> p.raw().rawId()
            ));
            Clean first = group.get(0).clean();
            boolean samePayload = group.stream().allMatch(
                p -> p.clean().equals(first)
            );

            if (!samePayload) {
                for (Parsed p : group) {
                    result.put(p.raw().rawId(), new Decision(
                        p.raw().rawId(),
                        "HOLD_CONFLICT",
                        "CONFLICTING_NORMALIZED_PAYLOAD"
                    ));
                }
            } else {
                for (int i = 0; i < group.size(); i++) {
                    Parsed p = group.get(i);
                    result.put(p.raw().rawId(), new Decision(
                        p.raw().rawId(),
                        i == 0 ? "ACCEPT"
                               : "SKIP_IDENTICAL_REPLAY",
                        i == 0 ? "VALID_UNIQUE_ORDER"
                               : "IDENTICAL_REPLAY"
                    ));
                }
            }
        }

        return result;
    }

    public static void main(String[] args) {
        String base = "2026-12-09T";
        List<Raw> raw = List.of(
            new Raw("R01","PORTAL_VN"," 00042 ",
                "1.250.000"," vnd ","Viet Nam",
                base + "09:00:00+07:00"),
            new Raw("R02","PORTAL_VN","00043",
                "200.000","VND","VN",
                base + "09:05:00+07:00"),
            new Raw("R03","PORTAL_VN","00044",
                "-40.000","VND","Vietnam",
                base + "09:10:00+07:00"),
            new Raw("R04","PORTAL_VN","00045",
                "12.34","VND","VN",
                base + "09:15:00+07:00"),
            new Raw("R05","PORTAL_VN","00046",
                "100.000","VND","XX",
                base + "09:20:00+07:00"),
            new Raw("R06","PORTAL_VN","00047",
                "100.000","VND","VN",
                "2026-02-30T09:00:00+07:00"),
            new Raw("R07","PORTAL_VN","00042",
                "1250000","VND","VN",
                base + "09:00:00+07:00"),
            new Raw("R08","PORTAL_VN","00043",
                "201.000","VND","VN",
                base + "09:05:00+07:00"),
            new Raw("R09","PORTAL_VN","00048",
                "150.000","USD","VN",
                base + "09:30:00+07:00"),
            new Raw("R10","PORTAL_VN","   ",
                "150.000","VND","VN",
                base + "09:35:00+07:00"),
            new Raw("R11","PORTAL_VN","00050",
                "50.000","VND","Việt Nam",
                base + "09:40:00+07:00"),
            new Raw("R12","PORTAL_VN","00051",
                "300.000","VND","VN",
                base + "10:00:00+07:00")
        );

        Map<String, Decision> decided = decide(raw);
        long accepted = 0;
        long rejected = 0;
        long held = 0;
        long replay = 0;
        BigInteger publishedAmount = BigInteger.ZERO;

        for (Raw row : raw) {
            Decision d = decided.get(row.rawId());
            System.out.println(
                row.rawId() + " => "
                    + d.disposition() + " / " + d.reason()
            );
            switch (d.disposition()) {
                case "ACCEPT" -> {
                    accepted++;
                    publishedAmount = publishedAmount.add(
                        parse(row).clean().amountMinor()
                    );
                }
                case "REJECT" -> rejected++;
                case "HOLD_CONFLICT" -> held++;
                case "SKIP_IDENTICAL_REPLAY" -> replay++;
                default -> throw new IllegalStateException(
                    "Unexpected disposition"
                );
            }
        }

        System.out.printf(
            "raw=%d accepted=%d rejected=%d held=%d replay=%d%n",
            raw.size(), accepted, rejected, held, replay
        );
        System.out.println(
            "published_amount_vnd=" + publishedAmount
        );
    }
}
~~~

### 11.2. Kết quả mong đợi

~~~text
R01 => ACCEPT / VALID_UNIQUE_ORDER
R02 => HOLD_CONFLICT / CONFLICTING_NORMALIZED_PAYLOAD
R03 => REJECT / FAIL_AMOUNT_FORMAT
R04 => REJECT / FAIL_AMOUNT_FORMAT
R05 => REJECT / FAIL_COUNTRY_UNMAPPED
R06 => REJECT / FAIL_TIMESTAMP
R07 => SKIP_IDENTICAL_REPLAY / IDENTICAL_REPLAY
R08 => HOLD_CONFLICT / CONFLICTING_NORMALIZED_PAYLOAD
R09 => REJECT / FAIL_CURRENCY
R10 => REJECT / FAIL_MISSING_ORDER_ID
R11 => ACCEPT / VALID_UNIQUE_ORDER
R12 => ACCEPT / VALID_UNIQUE_ORDER
raw=12 accepted=3 rejected=6 held=2 replay=1
published_amount_vnd=1600000
~~~

### 11.3. Những điểm có chủ ý của Java

- Mỗi bước kiểm tra và trả về **reason code sớm nhất** theo thứ tự đã công bố.
- `BigInteger` lưu tiền nguyên, không dùng `double` rồi so equality.
- `OffsetDateTime.parse` kiểm tra lịch; ngày `2026-02-30` bị từ chối thay vì tự chuyển sang tháng 3.
- Mã đơn là **chuỗi**, giữ `00042` thay vì đổi thành integer 42.
- Country mapping là danh mục **được phép**; tên giống nhau ngoài danh mục không được tự xác minh.
- `record Clean` giúp so payload chuẩn hóa có kiểu (bao gồm source, order, currency, country, amount và instant) thay vì nối chuỗi tùy tiện.
- Conflict **giữ mọi bản liên quan** để điều tra. Chọn bản đầu chỉ khi đã chứng minh **cùng payload chuẩn** trong phạm vi đo.

### 11.4. Giới hạn khi đưa vào production

- Ví dụ sử dụng **một source**, **một đồng tiền**, **một kiểu sự kiện SALE**, **một format timestamp**. Hệ thống thật cần dispatcher theo source/schema version và hợp đồng riêng.
- `HashMap` giữ toàn bộ batch trong RAM. Dữ liệu lớn cần chia partition theo **business key**, giữ state/checkpoint, và đối chiếu với dữ liệu đã publish của các batch trước.
- Ngữ pháp amount ví dụ chấp nhận số chữ số dài tùy ý. Trong production cần thêm **giới hạn giá trị/độ dài**, kiểu đích, hạn mức nghiệp vụ và biện pháp chống payload cực lớn.
- `rawId` trong cùng batch phải duy nhất. Việc `rawId` khác nhau không bảo đảm logical event khác nhau.
- Với timezone IANA có DST, không đủ chỉ parse offset; cần xác định **zone/offset hợp lệ tại local time** và xử lý giờ không tồn tại/giờ lặp.
- Unicode NFC áp dụng cho country text, nhưng SQL minh họa giả định alias đã được chuẩn hóa ở nguồn. Cần giữ tương thích giữa Java, SQL và đặc tả mapping để tránh hai implementation cho ra kết quả khác nhau.
- Hợp đồng đã dùng trạng thái `ACCEPT` như kết quả **nội bộ batch**; để công bố thật vẫn cần **đối soát nguồn, ràng buộc database và publication transaction**.

## 12. Chứng minh tính quyết định, idempotency và khả năng tái lập

### 12.1. Deterministic transformation

Một phép biến đổi có tính quyết định khi **cùng raw, rule version, reference version và môi trường ngữ nghĩa** cho ra cùng kết quả.

Ví dụ:

~~~text
clean(
  raw_record,
  rule_version="v1",
  country_alias_version="2026-12-01",
  source_contract="PORTAL_VN-v1"
) -> same normalized fields and disposition
~~~

Các yếu tố làm kết quả thay đổi không mong đợi:

- Dùng thời gian hiện tại `now()` làm `event_at`.
- Query tra bảng alias **đang cập nhật** mà không chốt version.
- `ROW_NUMBER` không có thứ tự quyết định.
- Áp dụng timezone mặc định của server khác nhau.
- Lấy “bản thắng” theo thứ tự arrival không gắn event version.
- Chuẩn hóa phụ thuộc locale mặc định trên từng máy.

**Lưu `rule_version`, `reference_version`, `source_snapshot_id` và `run_id`** để tái lập các trường hợp bất thường.

### 12.2. Idempotency trong một batch và qua nhiều batch

Hai tầng cần phân biệt:

1. **Idempotent transform:** chạy lại cùng input có thể tạo cùng record chuẩn hóa và quyết định.
2. **Idempotent publish:** chạy lại job không chèn thêm một đơn nghiệp vụ hoặc cộng tiền hai lần.

Ngay cả khi hàm Java tạo cùng output, nếu khâu publish làm:

~~~sql
-- Minh họa lỗi trong hệ thống thiếu business UNIQUE:
INSERT INTO orders_mart (...)
SELECT ...
FROM cleaned_orders;
~~~

mỗi lần backfill có thể tăng số bản ghi. Cần unique constraint theo business key và chiến lược `UPSERT`/merge có kiểm soát. `ON CONFLICT DO NOTHING` chỉ an toàn khi payload mới **thực sự trùng** hoặc chính sách cho phép bỏ qua; với payload khác phải tạo **CONFLICTING_PAYLOAD** và đối soát nguồn chuẩn.

### 12.3. Thử nghiệm idempotency cần làm gì?

Với một batch cố định:

- Chạy pipeline lần một, ghi nhận snapshot và hash/đếm.
- Chạy lại **cùng input, cùng versions**.
- So **accepted business keys**, amount, country, timestamp, số rejects và mã lỗi.
- So bảng đích: **không tăng số đơn hoặc tổng tiền**.
- Xác minh các bản ghi quarantine không nhân vô hạn; lưu `(run_id, raw_id, rule_id)` hoặc khóa phù hợp để audit.
- Thử replay cùng payload và retry khác payload để kiểm chứng hai hành vi **SKIP vs HOLD**.

Không dùng hash một mình để “chứng minh” hai bản ghi cùng đối tượng nếu serialize payload không rõ ràng hoặc có nguy cơ va chạm. Lưu danh tính nghiệp vụ và bản chuẩn hóa có version.

## 13. Kiểm chứng dữ liệu sau mỗi stage, không chỉ cuối pipeline

Một pipeline nên có các **assertions** và metric cho từng biên:

| Stage | Kiểm tra kỹ thuật | Kiểm tra chất lượng |
|---|---|---|
| RAW | ID raw không trùng trong batch; đủ số hàng manifest | Có đầy đủ source/event ID và payload gốc |
| Surface | Đầu ra không làm mất key, giữ giá trị gốc | Không mất số 0 đầu; normalization đúng contract |
| Parse | Không có cast exception; loại dữ liệu sai shape | Ngày giờ lịch thực, amount hợp lệ |
| Reference | Một alias có tối đa một mapping có hiệu lực | Mapping đã duyệt, không bị thiếu hoặc mơ hồ |
| Cross-field | Các giá trị có kiểu thích hợp | Ràng buộc giữa amount/currency/status |
| Dedup | Mọi key có một disposition, không nhân hàng | Replay giống hệt hay conflict được phân biệt |
| Publication | UNIQUE đúng business key; transaction atomic | Đối soát số đơn, tổng tiền và nguồn kỳ vọng |
| Quarantine | Có reason code và nguồn truy vết | Không mất bản ghi lỗi, theo dõi tuổi tồn đọng |

### 13.1. Stage count và row conservation

Ở mỗi bước, cần phân biệt:

- **Rows entering stage.**
- **Rows passing stage.**
- **Rows failing stage.**
- **Rows pending/unknown stage.**

Nếu một bước **không sinh/nhân hàng theo thiết kế**, có thể yêu cầu:

\[
N_{\mathrm{in}}=
N_{\mathrm{pass}}+N_{\mathrm{fail}}+N_{\mathrm{pending}}.
\]

Nếu một bước cố ý tách một order thành nhiều line items, conservation phải được diễn đạt theo **đơn vị logic hoặc mapping nguồn–đích**, không thể đòi số hàng vật lý bằng nhau một cách mù quáng.

### 13.2. Đo số lỗi của từng rule và số hàng bị lỗi là hai thước đo khác nhau

Một raw row có thể đồng thời:

- Missing `order_id`.
- Invalid amount.
- Unmapped country.
- Invalid timestamp.

Nếu hệ thống lưu **tất cả lỗi**, tổng `rule_violation_count` có thể **lớn hơn số hàng `REJECT`**, vì một hàng nhiều lỗi. Nếu hệ thống chỉ lưu **reason đầu tiên**, tổng các reason code bằng số hàng reject nhưng **không mô tả đầy đủ mọi lỗi còn lại**.

Nên quyết định rõ:

- `first_fail_code`: phục vụ hành động xử lý ưu tiên.
- `all_rule_failures`: phục vụ profiling và sửa nguồn.
- `disposition`: quyết định tại cuối pipeline.

### 13.3. Data quality SLI theo toàn bộ nguồn và phần đánh giá được

Đặt:

- \(R\): số bản ghi raw đã nhận.
- \(E\): số ID nguồn được kỳ vọng từ manifest đã final.
- \(A\): số record được công bố.
- \(Q\): số record REJECT.
- \(H\): số record HOLD.
- \(D\): số record replay hợp lệ không xuất bản.
- \(U\): số ID kỳ vọng chưa xuất hiện trong raw/đích.

Một số metric hữu ích:

\[
\operatorname{RawRequiredKeyRate}
=\frac{\text{raw rows có key bắt buộc}}{R}.
\]

\[
\operatorname{AcceptedRecordRate}
=\frac{A}{R}
\quad\text{(nêu rõ replay được đưa vào mẫu số)}.
\]

\[
\operatorname{PublishedBusinessCoverage}
=\frac{\text{business keys kỳ vọng đã được xuất bản}}
{\text{business keys kỳ vọng có thẩm quyền}}.
\]

Không đồng nhất `AcceptedRecordRate` với `PublishedBusinessCoverage`, vì nguồn có thể có nhiều delivery attempts cho một đơn. Cũng không gọi A/R là **accuracy**: việc một bản qua các quy tắc không chứng minh số tiền đúng so với chứng từ thực tế.

### 13.4. Cách xử lý mẫu số bằng không hoặc manifest thiếu

- Nếu `R = 0`: `AcceptedRecordRate` **không xác định**, không tự đặt 100%.
- Nếu nguồn không có manifest nhưng đáng lẽ có đơn: trạng thái **UNKNOWN_SOURCE_NOT_READY**.
- Nếu danh mục reference chưa final: không tự coi các bản ghi không mapping là sai vĩnh viễn; dùng **PENDING_REFERENCE** trong grace period, sau hạn phải phân xử.
- Nếu một record bị HOLD lâu hơn SLA: cần cảnh báo **tuổi lỗi** và ảnh hưởng tới báo cáo downstream.

## 14. Tái kiểm tra sau khi sửa rule hoặc danh mục

### 14.1. Quy trình replay có kiểm soát

Giả sử mapping mới bổ sung alias `"XX"` có nghĩa là một quốc gia cụ thể. Không nên sửa `dq_raw_orders.country_raw` thành mã mới; thay vào đó:

1. Ghi lại **bằng chứng và phê duyệt** alias mới.
2. Phát hành `country_alias_version=v2`.
3. Chọn raw IDs bị ảnh hưởng (R05 cùng các batch khác) theo version cũ.
4. Tính lại **cùng raw** với version v2.
5. So kết quả trước/sau: reason codes, số accepted, amount, uniqueness và reference.
6. Kiểm tra không tạo business key conflict mới với đơn đã công bố.
7. Cập nhật mart có **transaction/idempotency**, lưu `correction_run_id` và thông báo theo mức ảnh hưởng.

**Không giả định XX là một mã hợp lệ hoặc tự mapping nó thành VN.** Chỉ cập nhật khi có nguồn tham chiếu được quản lý.

### 14.2. Quy tắc mới có thể làm giảm hoặc tăng tỷ lệ PASS

Nếu quy tắc cũ cho phép `"12.34"` và quy tắc mới chặn, số rejects sẽ tăng — đây có thể là **cải thiện kiểm soát**, không phải chất lượng dữ liệu nguồn tự nhiên xấu đi. Khi so trend, phải lưu **rule_version** và phân biệt:

- Chất lượng đầu vào thay đổi.
- Quy tắc đánh giá thay đổi.
- Danh mục tham chiếu hoặc chuẩn hóa thay đổi.
- Cutoff và tỷ lệ dữ liệu chưa đến thay đổi.

Không so hai tỷ lệ qua hai version như thể chúng đo cùng một hợp đồng.

### 14.3. “Sửa được một lỗi” có thể tạo lỗi khác

Giả sử sau khi R05 được mapping hợp lệ, nó trùng order ID với một đơn đã có ở mart. Khi đó phải chạy lại **dedup + reconciliation**, không chỉ cập nhật country rồi công bố ngay.

Mọi thay đổi làm tăng tập `READY_FOR_DEDUP` cần **đánh giá lại những bước downstream**.

## 15. Giám sát, SLO và xử lý ngoại lệ

### 15.1. Dashboard theo stage và theo nguồn

| Metric | Phạm vi / mẫu số | Ý nghĩa |
|---|---|---|
| `raw_received_rows` | Raw batch/cửa sổ | Tổng dữ liệu đã nhận |
| `expected_source_events` | Manifest nguồn | Tập kỳ vọng độc lập |
| `missing_required_key_rows` | Raw rows | Khóa thiếu trước khi sửa |
| `amount_format_fail_count` | Rows áp dụng rule tiền | Grammar/locale sai |
| `timestamp_invalid_count` | Rows áp dụng rule thời gian | Lịch/offset không hợp lệ |
| `reference_unmapped_count` | Rows yêu cầu mapping | Alias chưa có chứng cứ |
| `cross_field_fail_count` | Rows đã parse | Vi phạm miền/ngữ nghĩa |
| `business_conflict_keys` | Nhóm business key | Một khóa có nhiều payload |
| `replay_skipped_rows` | Delivery attempts | Bản gửi lại giống hệt |
| `accepted_business_keys` | Grain đơn hàng | Số đơn có thể công bố |
| `published_amount_vnd` | Accepted VND orders | Tổng tiền của tập cho phép |
| `quarantine_age_p95` | Lỗi chưa giải quyết | Độ trễ xử lý lỗi |
| `mapping_version`, `rule_version` | Metadata của run | Khả năng tái lập |
| `publish_latency_p95` | Sự kiện đã công bố | Tốc độ chuyển đến người dùng |
| `overdue_not_published` | ID nguồn đủ tuổi | Không che missing dưới p95 |

**Không dùng `raw_id` làm label cho từng chuỗi metrics** có cardinality cao. Dùng raw ID trong bảng ngoại lệ/trace được bảo vệ, còn metric aggregate theo source, tenant, loại lỗi, stage và ngày.

### 15.2. Ví dụ chính sách SLO

Một policy minh họa có thể yêu cầu:

- **100% bản ghi công bố** có amount parse an toàn, country mapping đã duyệt, timestamp hợp lệ và khóa nghiệp vụ không xung đột.
- **0 bản công bố** thuộc nhóm `HOLD_CONFLICT` chưa phân xử.
- **Ít nhất 99,9% ID nguồn đủ tuổi** có kết quả `ACCEPT` hoặc disposition hợp lệ theo hợp đồng trong thời gian cam kết.
- **0 bản ghi tài chính trọng yếu** được tự động sửa số tiền bằng phỏng đoán.
- Tuổi tồn đọng lỗi có `severity=HIGH` không vượt ngưỡng do owner phê duyệt.

Đây là **mục tiêu minh họa**. Muốn dùng thực tế cần xác định mẫu số theo **event ID**, **delivery attempt** hay **business order**, cách xử lý replay hợp lệ, thời hạn/source finality và mức nghiêm trọng.

### 15.3. Khi nào chặn công bố?

Nên cân nhắc hard gate cho:

- Số tiền không thể parse hoặc xung đột giữa các bản cùng business key.
- Currency không theo hợp đồng hoặc conversion thiếu tỷ giá nguồn chuẩn.
- ID quan trọng chưa xác minh, hoặc có nguy cơ nhập nhầm đối tượng.
- Quá nhiều bản ghi chưa kiểm chứng làm báo cáo không đủ coverage.
- Cơ chế làm sạch gây tăng/giảm bất thường số lượng hay tổng tiền.
- Không thể xác định quy tắc/reference version dùng để tạo số liệu đã công bố.

Với lỗi hiển thị không trọng yếu và có phương án degrade được phê duyệt, một số pipeline có thể `WARN` nhưng vẫn publish. **Chính sách phải theo rủi ro**, không áp dụng một phản ứng chung cho mọi trường.

### 15.4. Quy trình điều tra

1. Xác định **source contract, schema version, grain và cutoff**.
2. Kiểm tra **raw payload và trace**; không lấy bản cleaned làm bằng chứng duy nhất.
3. Tìm **stage đầu tiên bị lỗi** và tất cả rule violations có liên quan.
4. Phân biệt **lỗi dữ liệu nguồn**, lỗi parser, lỗi danh mục, lỗi identity và lỗi đo lường.
5. Xác minh **nguồn chuẩn độc lập** với các trường trọng yếu như tiền/định danh.
6. Chọn cách xử lý: yêu cầu nguồn sửa, cập nhật rule/reference có phê duyệt, quarantine, hold hoặc replay idempotent.
7. Tính lại **các stage downstream**, kiểm tra bảo toàn, uniqueness và tổng tiền.
8. Lưu phiên bản trước/sau, affected IDs, owner và lịch sử công bố/hiệu chỉnh.
9. Theo dõi **không tái diễn** qua cảnh báo và regression tests.

## 16. Các bẫy phổ biến khi thiết kế chuỗi làm sạch

| Sai lầm | Tác hại | Cách đúng |
|---|---|---|
| Chỉ có bảng clean, không giữ raw | Không thể truy nguyên hoặc tái kiểm chứng | Lưu raw bất biến và lineage |
| Đổi `order_id` sang số | Mất `00042` và có thể ghép sai danh tính | Giữ ID dạng chuỗi theo namespace |
| Bỏ dấu nhóm nghìn trước regex | `"12.34"` thành `1234` | Kiểm tra grammar rồi parse |
| Parse ngày bằng chế độ lenient | Ngày 30/02 bị “sửa” thành tháng khác | Kiểm tra lịch nghiêm ngặt |
| Dùng `NOW()` thay event time | Latency thấp giả, sai kỳ nghiệp vụ | Giữ event time gốc và offset/zone |
| Tự thay country không mapping bằng VN | Che lỗi reference và có thể đổi quốc gia thật | Quarantine hoặc pending reference |
| Join alias không kiểm tra uniqueness | Nhân bản ghi và tổng tiền | Registry có version và kiểm soát overlap |
| Dedup bằng ID kỹ thuật của row | Retry tạo ID mới không bị phát hiện | Dedup theo business/event identity |
| Chọn payload đến sau cho conflict | Replay muộn có thể ghi đè bản đúng | Dùng version nguồn hoặc HOLD |
| `DISTINCT *` để loại duplicate | Che nguyên nhân và bỏ mất thông tin | So payload có kiểu, giữ evidence |
| `ON CONFLICT DO NOTHING` mọi trường hợp | Bỏ qua thay đổi tiền không được phê duyệt | Phân biệt replay giống hệt và xung đột |
| Chỉ đo chất lượng bảng accepted | Tỷ lệ 100% trên tập đã loại lỗi | Đo raw, manifest, rejects/hold |
| Bỏ các hàng lỗi khỏi mẫu số SLO | Không thấy backlog | Đo trên ID nguồn kỳ vọng đủ tuổi |
| Tối ưu tốc độ bằng bỏ validation | Accuracy/validity suy giảm | Tối ưu thuật toán, giữ hard gate |
| Chuẩn hóa Unicode/locale tùy máy | Kết quả SQL/Java khác nhau | Contract, version và test chéo |
| Thay đổi rule nhưng không version | Không giải thích được trend và báo cáo cũ | Lưu version/cutoff/snapshot |
| Cộng tiền sau join 1:N | Fan-out, số tiền tăng giả | Tổng hợp ở grain nghiệp vụ |
| Auto sửa hết lỗi không có owner | Sai sót không được phê duyệt | Phân loại severity/disposition và trách nhiệm |

## 17. Bài tập thực hành có lời giải

### Bài tập A — Vì sao thứ tự quan trọng?

Một nguồn VND gửi:

~~~text
amount_raw = "12.34"
currency_raw = "VND"
~~~

Pipeline A chạy `REPLACE('.', '')` rồi `CAST` và kiểm tra tiền dương. Pipeline B kiểm tra regex nhóm nghìn ba chữ số, sau đó mới parse.

**Câu hỏi:**

1. Pipeline A tạo giá trị nào?
2. Pipeline B trả kết quả nào?
3. Có thể khẳng định giá trị thực tế là 1.234 VND hoặc 12,34 VND không?
4. Quy tắc nào phải được thêm để nguồn gửi các định dạng khác nhau mà vẫn an toàn?

**Đáp án:**

1. Pipeline A tạo **1234** và có nguy cơ coi là hợp lệ.
2. Pipeline B trả **FAIL_AMOUNT_FORMAT** vì `"12.34"` không theo ngữ pháp VND của bài.
3. **Không.** Dữ liệu mơ hồ; không được tự suy tiền khi chưa có chứng từ/contract.
4. Dispatcher/parser theo **source + currency + schema version + locale được phê duyệt**, với kiểu đích/scale rõ, test và quarantine khi không phân biệt được.

### Bài tập B — Tính số hàng sau từng stage

Dùng mười hai raw rows ở mục 6:

- Sáu hàng bị từ chối tại các bước required/format/reference/time.
- Sáu hàng đạt `READY_FOR_DEDUP`.
- Nhóm `00042` có hai payload chuẩn hóa giống nhau.
- Nhóm `00043` có hai payload khác tiền.
- Hai khóa `00050` và `00051` là singleton hợp lệ.

**Câu hỏi:**

1. Có bao nhiêu raw rows, bao nhiêu hàng có thể công bố?
2. Bao nhiêu hàng REJECT, replay skipped, hold conflict?
3. Kiểm chứng phương trình bảo toàn.
4. Tổng tiền VND của các đơn ACCEPT?
5. Tỷ lệ `ACCEPT/raw rows` có đại diện cho completeness theo nguồn không?

**Đáp án:**

1. **12 raw, 3 ACCEPT**.
2. **6 REJECT, 1 SKIP_IDENTICAL_REPLAY, 2 HOLD_CONFLICT**.
3. **12 = 3 + 6 + 1 + 2**.
4. **1.600.000 VND**.
5. **Không.** Raw chứa delivery attempts và replay. Completeness phải dùng tập business/event IDs kỳ vọng từ nguồn có thẩm quyền; accepted/raw chỉ là chỉ số disposition theo hàng raw.

### Bài tập C — Replay hay xung đột?

Hai hàng sau khi parse:

~~~text
A: source=PORTAL_VN, order_id=00042, amount=1250000,
   currency=VND, country=VN, event_at=02:00:00Z
B: source=PORTAL_VN, order_id=00042, amount=1250000,
   currency=VND, country=VN, event_at=02:00:00Z
C: source=PORTAL_VN, order_id=00042, amount=1260000,
   currency=VND, country=VN, event_at=02:00:00Z
~~~

**Câu hỏi:** Nếu chỉ có A và B, xử lý thế nào? Nếu thêm C, có thể tiếp tục công bố A không? Nếu có nguồn version authoritative chứng minh C là bản sửa hợp lệ thì phải làm gì?

**Đáp án:**

- A và B là **identical replay** theo payload đã kiểm chứng: công bố một đại diện, giữ lịch sử cả hai raw.
- Khi có thêm C, nhóm business key có **conflicting payload**; theo hợp đồng bài học phải **HOLD toàn nhóm** thay vì chọn A hoặc C.
- Nếu owner và nguồn chuẩn xác nhận C là **version mới hợp lệ**, xử lý theo quy tắc version mới, lưu sự kiện sửa/thu hồi và **đối soát/tính lại KPI** thay vì dùng “last arrival wins” không kiểm chứng.

### Bài tập D — Timestamp không tồn tại

Nguồn gửi `2026-02-30T09:00:00+07:00`.

**Câu hỏi:**

1. Regex hình dạng ISO có thể cho PASS không?
2. Ngày đó có tồn tại không?
3. Tại sao `::timestamptz` trước kiểm tra lịch là rủi ro?
4. Nên thay thành 02/28 hoặc 03/02 để pipeline không bị lỗi không?

**Đáp án:** Hình dạng **có thể đúng**, nhưng ngày 30/02 **không tồn tại**. Cast trực tiếp có thể ném exception và làm hỏng batch. Không tự đổi sang ngày khác; phải phân loại `FAIL_TIMESTAMP`, giữ raw, yêu cầu nguồn/chứng từ xác minh và chỉ sửa theo quy trình có chứng cứ.

### Bài tập E — Canonicalization không phải identity resolution

Có hai ID nguồn `"00042"` và `"42"`, hợp đồng nguồn khẳng định là **hai đơn khác nhau**. Một bước làm sạch đổi cả hai thành integer 42 rồi kết luận “duplicate”.

**Câu hỏi:** Bước nào sai và có thể gây hậu quả gì?

**Đáp án:** Sai ở bước **chuẩn hóa ID**: đã làm mất số 0 đầu trái contract, tạo collision. Khi dedup sẽ gộp nhầm hai đơn, gây lỗi completeness, accuracy, uniqueness và tổng tiền. Cần giữ ID gốc dạng chuỗi, khôi phục dữ liệu và kiểm tra ảnh hưởng downstream.

### Bài tập F — Điểm khác giữa SQL và Java

SQL minh họa chỉ `BTRIM` chuỗi country, còn Java thực hiện Unicode NFC cho country trước khi tra danh mục.

**Câu hỏi:**

1. Hai triển khai có thể cho kết quả khác nhau không?
2. Muốn chứng minh tương đương cần làm gì?
3. Nên thay mọi source ID bằng Unicode normalized hay không?

**Đáp án:**

1. **Có**, nếu nguồn gửi chuỗi country ở dạng NFD khác với alias stored NFC.
2. Chỉ rõ **Unicode normalization trong contract**, thực hiện trước bước mapping ở cả hai implementation hoặc bảo đảm upstream đã chuẩn hóa, xây **golden test vectors** cho NFC/NFD, khoảng trắng, case, alias chưa duyệt.
3. **Không.** ID nguồn có thể nhạy với ký tự/byte; chỉ chuẩn hóa theo hợp đồng từng trường và version.

### Bài tập G — SLO xanh giả

Trong một ngày, bảng accepted có 9.900 bản ghi và tất cả đều đạt rule. Nhưng manifest nguồn kỳ vọng 10.000 sự kiện, 100 sự kiện bị quarantine hoặc chưa đến.

**Câu hỏi:** Có được báo `DQ pass = 100%` cho toàn nguồn không? Cần các chỉ số nào?

**Đáp án:** **Không.** 100% chỉ mô tả tập **đã được xuất bản**, không phải toàn nguồn. Cần ít nhất **coverage 9.900/10.000 = 99%** (với giả định mỗi accepted tương ứng một sự kiện kỳ vọng và không có replay), số chưa công bố, nguyên nhân/tuổi lỗi, SLO timeliness và số liệu reconciliation. Không thể thay mẫu số manifest bằng tập accepted.

## 18. Checklist trước khi vận hành

- [ ] Mỗi nguồn có **schema, grain, key, currency/đơn vị, locale, timezone, status và source contract** được xác nhận.
- [ ] RAW được giữ **bất biến**, có raw ID, manifest/cutoff, source reference và quyền truy cập phù hợp.
- [ ] Chuẩn hóa biểu diễn **theo từng trường**, không tự xóa số 0 đầu hoặc ký tự có nghĩa của ID.
- [ ] Parser kiểm tra **ngữ pháp trước cast**, ngày giờ kiểm tra lịch và offset nghiêm ngặt.
- [ ] Không tự điền missing/sai thành giá trị mặc định làm che quality issues.
- [ ] Reference mapping có **owner, trạng thái APPROVED/VERIFIED, hiệu lực và version**, không bị trùng/chồng.
- [ ] Kiểm tra **cross-field rules** sau khi giá trị có kiểu và reference đáng tin.
- [ ] Dedup theo **business/event identity** đã phê duyệt, không theo raw row ID hoặc tên gần giống.
- [ ] Replay giống hệt được tách khỏi **conflicting payload**, không tự chọn bản đến sau.
- [ ] Có `REJECT`/`HOLD`/`PENDING`/`UNKNOWN` cùng reason code và dấu vết; không xóa âm thầm.
- [ ] Có **row conservation** và đối soát theo đúng grain qua mọi bước.
- [ ] Tổng tiền được tính bằng **kiểu chính xác** theo currency và đúng tập accepted.
- [ ] Số ID nguồn kỳ vọng chưa tới được theo dõi bằng **manifest**, không loại khỏi SLO.
- [ ] `rule_version`, `reference_version`, `snapshot_id`, `run_id` có thể tái lập.
- [ ] Pipeline **deterministic** với input cố định và **idempotent** khi chạy lại/nạp bù.
- [ ] Có regression/golden test cho locale, Unicode, NULL, năm nhuận, retry, conflict, join fan-out và các biên số.
- [ ] Có SLO/cảnh báo theo source, stage, loại lỗi và ảnh hưởng nghiệp vụ, đặc biệt **số tiền/định danh trọng yếu**.
- [ ] Khi sửa một rule, chạy lại **các bước downstream**, không chỉ patch đầu ra.
- [ ] Đối soát với **nguồn chuẩn**, giám sát đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## Ghi nhớ

- **Chuỗi làm sạch là một hợp đồng có thứ tự**, không phải tập hợp các hàm `TRIM`, `UPPER`, `CAST` được chạy tùy ý.
- **Giữ raw, kiểm tra shape trước parse, kiểm tra domain/reference trước identity, phân biệt replay và conflict trước publish** là đường đi cơ bản để có kết quả giải thích được.
- **Một giá trị nhìn hợp lệ sau biến đổi chưa chắc đúng thực tế.** Không ép ID thành số, không đoán locale/số tiền, không sửa ngày lịch sai hoặc mapping quốc gia không có chứng cứ.
- Cần chứng minh **bảo toàn số lượng, đúng grain, tổng tiền hợp lệ, tính quyết định, idempotency và khả năng tái lập**; chất lượng của bảng accepted không thể thay cho chất lượng toàn nguồn.
- PostgreSQL và Java 17 hỗ trợ hiện thực chuỗi kiểm soát, nhưng dữ liệu đáng tin đòi hỏi **người sở hữu quy tắc, nguồn chuẩn, phiên bản, audit, giám sát pipeline và phối hợp đủ sáu chiều DATA_QUALITY**.
