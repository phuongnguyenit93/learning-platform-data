# Phân loại lỗi có thể tự sửa và lỗi cần nghiệp vụ xác minh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **lỗi biểu diễn có thể tự sửa an toàn**, **lỗi cần nghiệp vụ xác minh**, **bản gửi lại giống hệt** và **xung đột dữ liệu nguồn**.
2. Xây tiêu chí tự sửa dựa trên hợp đồng nguồn, tính xác định, bảo toàn ý nghĩa, khả năng đối soát và quyền phê duyệt.
3. Thiết kế trạng thái `ACCEPT_UNCHANGED`, `AUTO_FIXED`, `HOLD_BUSINESS_REVIEW`, `HOLD_CONFLICT`, `SKIP_IDENTICAL_REPLAY`, `PENDING` và `ERROR_EVALUATING`.
4. Giữ raw bất biến và phân biệt **giá trị ứng viên đã chuẩn hóa** với **giá trị được phép công bố**.
5. Phân loại bộ 16 raw deliveries có lỗi thiếu tiền, số âm, dấu phân tách không rõ, currency ngoài hợp đồng, status chưa biết, amount/status khác reference và replay.
6. Triển khai kiểm tra, quyết định và đối soát bằng **PostgreSQL** và **Java 17**, với nguyên tắc idempotent và không làm tròn hoặc sửa tiền tùy tiện.
7. Thiết kế quarantine, business review, correction, audit, SLI/SLO và kiểm thử theo sáu chiều của **DATA_QUALITY**: đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời.

## 1. Đặt vấn đề: sửa được về kỹ thuật chưa chắc đúng nghiệp vụ

Trong chương **Xử lý dữ liệu lỗi**, một bản ghi có thể sai cú pháp, thiếu, mâu thuẫn, bị gửi lặp hoặc không có nguồn đối chiếu. Mục tiêu của **DATA_QUALITY** không chỉ là parse được chuỗi: cần bảo vệ **completeness, validity, accuracy, consistency, uniqueness và timeliness** xuyên suốt quá trình lấy dữ liệu, profiling, đánh giá quy tắc, xử lý bản ghi lỗi và giám sát pipeline.

Hãy xét các giá trị giả lập:

~~~text
amount_raw = " 120000 "       # Có khoảng trắng bao ngoài
currency_raw = " vnd "        # Mã tiền tệ chưa canonical
status_raw = "canceled"       # Alias có thể được nguồn phê duyệt

amount_raw = "1.200.000"      # Dấu phân nhóm, locale chưa biết
amount_raw = "-50000"        # Âm trên topic amount không âm
amount_raw = NULL            # Thiếu tiền
currency_raw = "USD"         # Nguồn dùng contract VND-only
status_raw = "UNKNOWN"       # Chưa có nghĩa nghiệp vụ rõ
amount_raw = "320000"        # Khác sổ cái 300000 dù format đúng
~~~

Máy có thể viết lệnh thay `NULL` bằng 0, xóa dấu chấm ở `1.200.000`, đổi `USD` thành `VND` hoặc thay amount bằng giá trị sổ cái. Nhưng **có thể lập trình thao tác** không đồng nghĩa **được phép coi kết quả là sự thật**.

**Nguyên tắc:** tự sửa chỉ khi phép biến đổi được hợp đồng cho phép, bảo toàn nghĩa đã được xác minh, xác định, có thể tái lập, được kiểm chứng bằng đầy đủ rule và có dấu vết. Các thao tác làm thay đổi ý nghĩa tiền tệ, danh tính, trạng thái, đơn vị hoặc số lượng sự kiện cần chứng cứ nghiệp vụ và người có thẩm quyền.

> **Một giá trị đã được “làm đẹp” không tự trở thành dữ liệu đúng.** Những thay đổi không có chứng cứ có thể khiến lỗi nguồn biến mất khỏi dashboard trong khi báo cáo downstream đã sai.

### 1.1. Bốn khái niệm cần tách

| Giai đoạn | Câu hỏi | Đầu ra |
|---|---|---|
| **Detection** | Raw vi phạm rule hay khác kỳ vọng ở đâu? | Rule PASS/FAIL/UNKNOWN |
| **Classification** | Nguyên nhân nào; có tự sửa biểu diễn được không? | Reason code, remediation class |
| **Candidate transformation** | Giá trị ứng viên sẽ có dạng gì? | Canonical candidate có provenance |
| **Authorized publication** | Có đủ điều kiện công bố bản ứng viên không? | Publish/hold/skip, audit |

Nếu nhảy từ “ứng viên hợp lý” thẳng sang “bản ghi đã sửa”, hệ thống có thể che **accuracy mismatch** hoặc **duplicate** mà không ai hay biết.

### 1.2. Tỷ lệ tự sửa cao không phải mục tiêu duy nhất

Giả sử 99% lỗi chỉ cần trim và 1% còn lại là số tiền quyết toán khác sổ cái. Một công cụ tự động “sửa” 100% bằng cách chép sổ cái vào raw sẽ có tỷ lệ tự sửa đẹp nhưng **không chứng minh dữ liệu nguồn chính xác hơn**.

Chỉ tiêu quan trọng gồm tỷ lệ false acceptance của auto-fix, số critical issues chưa xác minh, bằng chứng cho từng quyết định, thời gian chờ xử lý, downstream reconciliation và khả năng replay/correction có kiểm toán.

## 2. Tiêu chí một phép biến đổi AUTO_SAFE

Một phép sửa được xem là tự động an toàn khi **đồng thời** thỏa mọi yêu cầu sau.

### 2.1. Hợp đồng dữ liệu xác định

Ví dụ contract của một nguồn:

~~~text
source_system   = PORTAL_VN
source_event_id = event identity used for idempotency
order_id        = ASCII text matching ^O[0-9]{3}$
amount_raw      = non-negative VND integer, 1..12 ASCII digits
currency_raw    = VND only; ASCII case-insensitive
status_raw      = PAID | PENDING | CANCELLED
approved_alias  = CANCELED -> CANCELLED
trim_policy     = remove only outer ASCII spaces
reference       = authoritative expected amount and status
publishing      = only after every required gate passes
~~~

Với contract này, các phép trim khoảng trắng ngoài, uppercase mã VND và đổi alias đã được nguồn xác nhận có thể tạo **ứng viên sửa an toàn**. Không áp dụng cùng parser/alias cho một nguồn khác nếu nguồn đó chưa phê duyệt cách hiểu.

### 2.2. Xác định, ổn định và có thể kiểm thử

- Với cùng raw, rule version, reference snapshot và cutoff, cùng một kết quả phải xuất hiện.
- Không dựa vào “giá trị phổ biến nhất”, điểm trung vị, bản đến cuối hoặc phỏng đoán AI để thay tiền pháp lý.
- Không tự coi một số có dấu chấm là dấu phân nhóm khi locale chưa được định nghĩa.
- Không tự coi `NULL` là `0`; NULL là chưa biết, số 0 là một quan sát có nghĩa.
- Không tự chuyển `PENDING` thành `PAID` vì reference hiện tại là PAID mà chưa kiểm tra event-time ordering.

### 2.3. Không thay đổi identity, đơn vị hoặc ý nghĩa

Một mã định danh `00123` bị ép thành số `123` có thể là **đối tượng khác**. Một amount `180000 USD` chuyển thành `180000 VND` không phải chuẩn hóa biểu diễn mà là **thay đơn vị tiền**. Một status `CANCELLED` và `PENDING` không phải hai kiểu viết của cùng ý nghĩa.

Khi chuẩn hóa, cần kiểm tra:

1. Có giữ nguyên business entity không?
2. Có giữ nguyên currency/scale/timezone không?
3. Có thông tin nào bị loại không thể khôi phục không?
4. Có chứng cứ độc lập khi xác minh độ chính xác không?
5. Các rule cross-field và uniqueness còn đạt không?

### 2.4. Không bỏ qua lỗi nghiêm trọng khác

Một candidate parse được nhưng:

- Sai amount so với reference.
- Currency ngoài hợp đồng.
- Status không biết nghĩa.
- Quan hệ amount–status sai.
- Có bản khác cùng source event ID nhưng payload xung đột.
- Source reference bắt buộc chưa có.

thì **không được publish**, dù bước trim/uppercase hoàn toàn đúng. **AUTO_FIXED** chỉ được gắn sau khi mọi gate bắt buộc PASS.

### 2.5. Có raw, lineage, replay và rollback

Cần lưu raw bất biến, source event ID, candidate canonical, transformation ID/version, rule result, reference snapshot, cutoff, reason, actor, approval, thời gian và correction history. Việc chạy lại cùng sự kiện không được cộng doanh thu hay ghi downstream thêm một lần.

## 3. Bảng phân loại lỗi và hành động

| Raw condition | Ví dụ | Nhóm xử lý | Vì sao |
|---|---|---|---|
| Trim hợp đồng cho phép | `" 120000 "` | AUTO_SAFE_CANDIDATE | Cùng số tiền nguyên |
| Uppercase currency | `" vnd "` | AUTO_SAFE_CANDIDATE | VND đã được source duyệt |
| Alias đã được phê duyệt | `canceled → CANCELLED` | AUTO_SAFE_CANDIDATE | Một nghĩa rõ trong source version |
| Sẵn canonical | `"150000", "VND", "PAID"` | ACCEPT_UNCHANGED | Không phải sửa |
| Identical event replay | Same event ID, same raw payload | SKIP_IDENTICAL_REPLAY | Không phát side effect lần hai |
| Event ID xung đột | Same event ID, different raw payload | HOLD_CONFLICT | Không biết phiên bản đúng |
| Dấu phân tách không thuộc grammar | `"1.200.000"` | HOLD_BUSINESS_REVIEW | Không đoán locale/scale |
| Số âm | `"-50000"` | HOLD_BUSINESS_REVIEW | Có thể refund hoặc lỗi dấu |
| Amount thiếu | NULL | HOLD_BUSINESS_REVIEW | Không tự điền từ reference |
| Currency sai hợp đồng | `USD` trên VND-only | HOLD_BUSINESS_REVIEW | Chuyển đổi cần FX/as-of |
| Status chưa biết | `UNKNOWN` | HOLD_BUSINESS_REVIEW | Không tự suy trạng thái |
| Amount khác sổ cái | 320000 vs 300000 | HOLD_BUSINESS_REVIEW | Không sửa source bằng kết quả so |
| Status khác reference | PENDING vs PAID | HOLD_BUSINESS_REVIEW | Có thể event-time/reference lệch |
| Reference không tồn tại | Order chưa có trong snapshot | HOLD_BUSINESS_REVIEW | Chưa đủ evidence |
| Reference service timeout | HTTP 503 | RETRY_TECHNICAL / ERROR_EVALUATING | Lỗi kiểm tra, không kết luận source sai |
| Cửa sổ chưa final | Event đang trong watermark | PENDING | Chưa đủ tuổi kiểm tra |

**Ngữ cảnh quan trọng:** Một status khác reference **không chứng minh nguồn sai**. Có thể raw phản ánh thời điểm trước khi trạng thái chuyển, reference bị trễ hoặc dữ liệu bị out-of-order. `STATUS_REFERENCE_MISMATCH` là **quan sát kỹ thuật**, không phải nhãn “gian lận” hay “nguồn chắc chắn sai”.

### 3.1. Khi nào thay đổi phân loại từ REVIEW sang AUTO_SAFE?

Cần source owner xác minh nghiệp vụ; bổ sung/phiên bản hóa contract; golden tests cho cả ca hợp lệ và không hợp lệ; đánh giá tác động tài chính/pháp lý; phê duyệt; canary; rollback; xác định phạm vi thời gian áp dụng. Không đổi phân loại chỉ để tăng auto-fix rate.

### 3.2. Quyền phê duyệt khác quyền vận hành

Một kỹ sư có quyền sửa mapping không nhất thiết có quyền xác nhận số tiền đúng. Với các Critical Data Elements (CDE), người đề xuất và người phê duyệt có thể cần tách vai trò, có bằng chứng và kiểm soát truy cập.

## 4. Taxonomy trạng thái và reason code

### 4.1. Rule result không phải publication decision

| Trường | Giá trị điển hình | Ý nghĩa |
|---|---|---|
| `input_status` | VALID / MISSING / INVALID | Kiểm tra raw |
| `rule_status` | PASS / FAIL / UNKNOWN / NOT_APPLICABLE / ERROR | Trạng thái từng rule |
| `reference_status` | MATCHED / MISMATCHED / NOT_FOUND / UNAVAILABLE | Có nguồn so hay không |
| `replay_status` | FIRST / IDENTICAL_REPLAY / CONFLICT | Hành vi delivery |
| `evaluation_status` | EVALUATED / PENDING / ERROR_EVALUATING | Có đủ điều kiện ra quyết định chưa |
| `disposition` | ACCEPT / AUTO_FIXED / HOLD / SKIP | Hành động kỹ thuật |
| `investigation_result` | PENDING / SOURCE_ERROR / REFERENCE_ERROR / APPROVED_EXCEPTION | Kết quả sau xác minh |

### 4.2. Disposition có ý nghĩa công bố rõ

- **`ACCEPT_UNCHANGED`:** dữ liệu raw đã canonical, toàn bộ hard rules đạt, cho phép publish.
- **`AUTO_FIXED`:** canonical candidate khác raw, phép biến đổi được duyệt và tất cả gate đạt; publish **candidate**, không ghi đè raw.
- **`SKIP_IDENTICAL_REPLAY`:** giữ trace physical delivery nhưng không tạo side effect thứ hai.
- **`HOLD_BUSINESS_REVIEW`:** không publish; chờ source correction/owner xác minh.
- **`HOLD_CONFLICT`:** không publish toàn nhóm xung đột source event; không tự lấy bản sau nhất.
- **`PENDING`:** chưa đủ tuổi hoặc watermark; không thể PASS/FAIL cuối.
- **`ERROR_EVALUATING`:** hệ thống rule/reference thất bại; không coi dữ liệu đã qua kiểm tra.

### 4.3. Reason codes trong bài

~~~text
ELIGIBLE_VERIFIED
IDENTICAL_REPLAY
SOURCE_EVENT_PAYLOAD_CONFLICT
MISSING_BUSINESS_KEY
INVALID_BUSINESS_KEY_GRAMMAR
MISSING_AMOUNT
NEGATIVE_AMOUNT
AMOUNT_FORMAT_NOT_IN_CONTRACT
UNSUPPORTED_CURRENCY
UNRECOGNIZED_STATUS
CROSS_FIELD_CONFLICT
REFERENCE_NOT_FOUND
AMOUNT_REFERENCE_MISMATCH
STATUS_REFERENCE_MISMATCH
~~~

Ngoài ra production nên có `REFERENCE_UNAVAILABLE`, `UNFINALIZED_WINDOW`, `RULE_ENGINE_FAILURE`, `APPROVED_MANUAL_EXCEPTION` và các mã về source lineage.

**Một primary reason** có ích để phân hàng chờ theo owner, nhưng không thay thế bảng **toàn bộ rule violations**. Một raw có thể đồng thời sai amount, không có reference và đến muộn.

## 5. Thứ tự xử lý dữ liệu lỗi có thể kiểm chứng

~~~mermaid
flowchart TD
    A["Raw bất biến + metadata nguồn"] --> B["Idempotency: event ID / raw equality"]
    B --> C{"Payload conflict?"}
    C -->|Có| X["HOLD_CONFLICT cả nhóm"]
    C -->|Không| D{"Identical replay không phải lần đầu?"}
    D -->|Có| Y["SKIP; không lặp side effect"]
    D -->|Không| E["Tạo canonical candidate"]
    E --> F["Grammar / domain / key / currency / status"]
    F --> G{"Thiếu, sai hoặc mơ hồ?"}
    G -->|Có| H["HOLD_BUSINESS_REVIEW"]
    G -->|Không| I["Cross-field và reference as-of"]
    I --> J{"Đủ evidence & khớp?"}
    J -->|Không| H
    J -->|Có| K{"Canonical khác raw?"}
    K -->|Có| L["AUTO_FIXED + audit"]
    K -->|Không| M["ACCEPT_UNCHANGED"]
    L --> N["Idempotent publish"]
    M --> N
    X --> O["Quarantine & conflict owner"]
    H --> P["Business review & correction"]
    O --> P
    P --> Q["Re-evaluate có version"]
~~~

### 5.1. Replay và conflict phải được đánh giá sớm

Với cùng `source_event_id`:

- Raw payload **giống hệt** → lần giao thứ hai được log `SKIP_IDENTICAL_REPLAY`.
- Payload **khác nhau** → toàn nhóm `HOLD_CONFLICT`, kể cả bản đầu, khi đánh giá trên snapshot đầy đủ.

Không dùng `last-arrival-wins` nếu source contract chưa định nghĩa sequence/correction. Hash có thể hỗ trợ tìm nhóm nhưng quyết định bằng chứng vẫn cần equality đủ tin cậy; một hash đơn lẻ không thay thế so payload.

### 5.2. Kiểm tra lại tất cả quy tắc sau canonicalization

Trim amount không đủ: còn kiểm tra currency, status, cross-field, reference, uniqueness và quyền công bố. Nguồn reference lỗi kết nối thì dùng `ERROR_EVALUATING` hoặc `RETRY_TECHNICAL`, **không** giả là `REFERENCE_NOT_FOUND`.

### 5.3. Tránh thao tác làm mất bằng chứng

Không xóa raw duplicate, không `SELECT DISTINCT` để “sạch bảng”, không ghi giá trị sửa trực tiếp lên raw. Sử dụng **staging candidate**, bảng disposition, audit, rồi idempotent publish từ **accepted subset**.

## 6. Bộ dữ liệu thực hành: 16 raw deliveries

### 6.1. Hợp đồng giả lập

~~~text
source = PORTAL_VN
physical key = raw_id
idempotency key = source_event_id
order key = ^O[0-9]{3}$, type TEXT
amount = VND integer, 1..12 ASCII digits
currency = VND-only, input case-insensitive
status = PAID | PENDING | CANCELLED
approved status alias = CANCELED -> CANCELLED
PAID requires amount > 0
CANCELLED requires amount = 0
PENDING may have amount >= 0
reference = approved source snapshot by order_id
publish only ACCEPT_UNCHANGED / AUTO_FIXED
~~~

`PENDING` là **status nghiệp vụ** cho đơn, khác `PENDING` là trạng thái xử lý lỗi. Trong hệ thống thực, hai enum này phải là hai trường tách biệt.

### 6.2. Raw data và dự kiến phân loại

| Raw | Event ID | Order | Amount raw | Currency | Status raw | Quyết định dự kiến |
|---|---|---|---|---|---|---|
| R01 | EVT001 | `" O001 "` | `" 120000 "` | `" vnd "` | `" paid "` | AUTO_FIXED |
| R02 | EVT002 | O002 | 150000 | VND | PAID | ACCEPT_UNCHANGED |
| R03 | EVT003 | O003 | `" 250000 "` | vnd | PAID | AUTO_FIXED |
| R04 | EVT004 | O004 | `1.200.000` | VND | PAID | HOLD: amount grammar |
| R05 | EVT005 | O005 | `-50000` | VND | PAID | HOLD: negative |
| R06 | EVT006 | O006 | NULL | VND | PAID | HOLD: missing amount |
| R07 | EVT007 | O007 | 0 | VND | canceled | AUTO_FIXED |
| R08 | EVT008 | O008 | 180000 | USD | PAID | HOLD: currency |
| R09 | EVT009 | O009 | 200000 | VND | UNKNOWN | HOLD: status |
| R10 | EVT010 | O010 | 320000 | VND | PAID | HOLD: ref amount mismatch |
| R11 | EVT011 | O011 | 450000 | VND | PENDING | HOLD: ref status mismatch |
| R12 | EVT012 | O012 | `" 400000 "` | VND | PAID | AUTO_FIXED |
| R13 | EVT002 | O002 | 150000 | VND | PAID | SKIP_IDENTICAL_REPLAY |
| R14 | EVT014 | O014 | `" 500000 "` | `" vnd "` | PAID | AUTO_FIXED |
| R15 | EVT015 | O015 | 600000 | VND | PAID | ACCEPT_UNCHANGED |
| R16 | EVT016 | O016 | 700000 | VND | PAID | HOLD: reference missing |

`R13` cùng `source_event_id` và **bốn raw business payload fields** như R02, chỉ khác physical raw ID và ingest timestamp. Bộ mẫu không chứa conflicting replay, nhưng bài sẽ kiểm thử bổ sung tình huống đó.

### 6.3. Reference snapshot được xem là có thẩm quyền trong bài

| Order | Reference amount (VND) | Reference status |
|---|---:|---|
| O001 | 120000 | PAID |
| O002 | 150000 | PAID |
| O003 | 250000 | PAID |
| O004 | 1200000 | PAID |
| O005 | 50000 | PAID |
| O006 | 60000 | PAID |
| O007 | 0 | CANCELLED |
| O008 | 180000 | PAID |
| O009 | 200000 | PAID |
| O010 | 300000 | PAID |
| O011 | 450000 | PAID |
| O012 | 400000 | PAID |
| O014 | 500000 | PAID |
| O015 | 600000 | PAID |
| O016 | **Không có hàng** | **Không có** |

Từ reference không được tự điền R06, không được đổi USD của R08 và không được sửa amount R10: đó là những **khác biệt cần business verification**. Một reference match cũng không tự hợp thức hóa grammar của R04.

### 6.4. Expected result và đối soát

| Disposition | Raw IDs | Số hàng |
|---|---|---:|
| AUTO_FIXED | R01, R03, R07, R12, R14 | **5** |
| ACCEPT_UNCHANGED | R02, R15 | **2** |
| HOLD_BUSINESS_REVIEW | R04, R05, R06, R08, R09, R10, R11, R16 | **8** |
| SKIP_IDENTICAL_REPLAY | R13 | **1** |
| **Tổng raw** | | **16** |

\[
16=5+2+8+1.
\]

Bảy đơn được chấp nhận: **O001, O002, O003, O007, O012, O014, O015**. Tổng amount chấp nhận:

\[
120000+150000+250000+0+400000+500000+600000
=\mathbf{2\,020\,000\ VND}.
\]

Tổng này **không** phải doanh thu toàn nguồn: tám bản đang HOLD chưa được giải quyết. Không được gọi completeness=100% chỉ vì accepted subset tự nó không chứa NULL.

### 6.5. Những trạng thái cần giữ riêng

~~~text
raw_received: 16
unique_source_events: 15
accepted: 7
auto_fixed: 5
accepted_unchanged: 2
business_hold: 8
identical_replay_skipped: 1
conflict_hold: 0
accepted_amount_vnd: 2020000
confirmed_source_error: NOT_YET_INVESTIGATED
~~~

Tỷ lệ auto-fix trên raw là **5/16 = 31,25%**; không phải tỷ lệ dữ liệu sai thực sự và càng không phải một mục tiêu nên tối đa hóa vô điều kiện.

## 7. Phân loại theo mức độ thay đổi ý nghĩa

### 7.1. R04: dấu chấm không thuộc grammar

`"1.200.000"` có thể biểu thị 1.200.000 VND theo một locale, nhưng hợp đồng đang chỉ nhận ASCII digits sau trim. **Không tự xóa dấu chấm**. Nếu nguồn chứng minh grammar phân nhóm được phép, phải bổ sung rule/parser có version và test malformed inputs như `"1..200.000"`, `"1.20.000"` và decimal separator khác.

### 7.2. R05: số âm có thể là refund

`-50000` có thể là refund/reversal hoặc lỗi dấu trên topic đơn hàng không âm. Không tự dùng `ABS(amount)`, không tự đổi về 0. Nguồn cần xác minh transaction type, event flow, currency và sổ cái.

### 7.3. R06: thiếu tiền dù reference biết

Không dùng `COALESCE(amount,reference_amount)` để biến raw thiếu thành dữ liệu nguồn đã cung cấp. Business có thể phát hành một **correction có nguồn và dấu vết**, nhưng bản thiếu ban đầu vẫn phải được ghi nhận.

### 7.4. R07: alias status được phê duyệt

`canceled` thành `CANCELLED` chỉ an toàn do mapping theo **nguồn cụ thể** và amount=0, reference cùng trạng thái. Không áp cho mọi hệ thống vì trong một số hệ thống “cancel request” khác “cancel completed”.

### 7.5. R08: không tự chuyển currency

`USD` trên nguồn VND-only là semantic mismatch. Trùng số 180000 với reference VND cũng không chứng minh giá trị hai currency tương đương. Chuyển đổi cần tỷ giá, thời điểm, quy tắc phí/làm tròn và phê duyệt.

### 7.6. R10 và R11: sai reference chưa chắc sai raw

R10 amount=320000 khác reference=300000; R11 status PENDING khác reference PAID. Cần phân biệt lỗi nguồn, reference stale, cutoff khác, business event đến muộn hoặc thiếu event. Nếu reference được sửa có chứng cứ, phải phát hành **reference correction** rồi re-evaluate, không xóa rule.

### 7.7. R16: không có evidence không phải FAIL accuracy

Nếu reference service trả không có hàng và snapshot được xác nhận hoàn chỉnh cho phạm vi kiểm tra, reason là `REFERENCE_NOT_FOUND`. Nếu service timeout/không hoàn chỉnh, reason là `REFERENCE_UNAVAILABLE`; đây là **lỗi khả năng đánh giá**, không phải chắc chắn source record sai.

## 8. Mô hình trạng thái lifecycle và quyền phê duyệt

Một bản HOLD có thể đi qua:

~~~text
DETECTED -> CLASSIFIED -> HOLD_OPEN
                     -> AWAITING_SOURCE_EVIDENCE
                     -> AWAITING_BUSINESS_APPROVAL
                     -> CORRECTION_RECEIVED
                     -> REVALIDATED
                     -> PUBLISHED / REJECTED_FINAL / ESCALATED
~~~

Nên tách ba queue:

- **Technical retry:** reference HTTP 503, timeout, transient DB error; có bounded retry/backoff.
- **Business verification:** tiền, currency, status, source-of-truth mismatch; có owner/SLA.
- **Conflict resolution:** hai payload cùng event ID hoặc cùng business key mâu thuẫn; cần version/sequence và đối soát idempotency.

Quarantine **không phải thùng rác**. Nó lưu raw reference, reason, severity, owner, deadline, bằng chứng, lịch sử phê duyệt và lần re-evaluation. Không tự retry business HOLD hàng trăm lần như lỗi network.

### 8.1. Manual override không được tạo “lối đi tắt” tùy tiện

Nếu nghiệp vụ xác nhận R10 đúng còn reference sai:

1. Cập nhật reference có chứng cứ/version.
2. Re-evaluate raw trên snapshot mới.
3. Lưu incident và quyết định sửa reference.
4. Publish khi các gate còn lại PASS.

Nếu cho phép ngoại lệ, phải gắn `exception_policy_id`, phạm vi, expiration, approver và lý do; không có nút “force PASS” vô điều kiện.

### 8.2. Evidence ledger tối thiểu

~~~text
evaluation_id
raw_id
source_event_id
raw_payload_reference
candidate_payload
rule_set_version
source_contract_version
reference_snapshot_id
evaluation_cutoff
rule_failures[]
primary_reason_code
disposition
business_owner
approval_actor
approval_evidence_ref
approved_at
published_version
correction_id
~~~

Hệ thống thực cần phân quyền với order/customer IDs và tránh ghi thông tin nhạy cảm vào metric label công khai.

## 9. Điều kiện công bố và cách bảo vệ chất lượng

Chỉ những hàng `ACCEPT_UNCHANGED` hoặc `AUTO_FIXED` đã **đánh giá đầy đủ** mới được publish. Trước khi publish:

1. Source event ID và business key hợp lệ.
2. Không có conflict/replay chưa phân xử.
3. Format/domain/units/currency phù hợp contract.
4. Cross-field status–amount PASS.
5. Required reference có hiệu lực và khớp.
6. Candidate khác raw chỉ theo approved normalization.
7. Không có critical HOLD.
8. Consumer có quyền sử dụng dữ liệu.
9. Publication có idempotency key và audit.

Sáu chiều DATA_QUALITY vẫn phải được giám sát **trên raw lẫn kết quả publish**:

| Chiều | Trước/sau xử lý phải giữ |
|---|---|
| Completeness | Received, expected và accepted; không coi HOLD là mất khỏi nguồn |
| Validity | Raw invalid count, candidate valid count và lý do |
| Accuracy | Mismatch với authoritative reference; coverage của evidence |
| Consistency | Cross-field và cross-system rule failures |
| Uniqueness | Duplicate physical deliveries, source events và business orders |
| Timeliness | Age của HOLD, deadline, ingest-to-publish delay, correction lag |

Đặc biệt, tỷ lệ validity trên **accepted subset** thường cao là điều hiển nhiên vì đã lọc; không được dùng nó thay validity trên **raw expected population**.

## 10. Quy tắc ưu tiên reason cho ví dụ có thể chạy lại

Thứ tự kiểm tra chính:

1. `SOURCE_EVENT_PAYLOAD_CONFLICT`: cùng source event ID có raw payload khác nhau → HOLD toàn nhóm.
2. `IDENTICAL_REPLAY`: payload giống, không phải lần đầu → SKIP.
3. `MISSING_BUSINESS_KEY` / `INVALID_BUSINESS_KEY_GRAMMAR`.
4. `MISSING_AMOUNT`.
5. `NEGATIVE_AMOUNT`.
6. `AMOUNT_FORMAT_NOT_IN_CONTRACT`.
7. `UNSUPPORTED_CURRENCY`.
8. `UNRECOGNIZED_STATUS`.
9. `CROSS_FIELD_CONFLICT`.
10. `REFERENCE_NOT_FOUND`.
11. `AMOUNT_REFERENCE_MISMATCH`.
12. `STATUS_REFERENCE_MISMATCH`.
13. `ELIGIBLE_VERIFIED`.

Từ reason ra disposition:

| Reason | Disposition |
|---|---|
| ELIGIBLE_VERIFIED; raw đã canonical | ACCEPT_UNCHANGED |
| ELIGIBLE_VERIFIED; candidate khác raw | AUTO_FIXED |
| IDENTICAL_REPLAY | SKIP_IDENTICAL_REPLAY |
| SOURCE_EVENT_PAYLOAD_CONFLICT | HOLD_CONFLICT |
| Reason missing/ambiguous/mismatch khác | HOLD_BUSINESS_REVIEW |

Thứ tự này dùng để chọn **primary reason** trong bài. Production cần lưu **mọi rule failure** của một bản, không chỉ lỗi đầu tiên. Khi có reference downtime, trạng thái `REFERENCE_UNAVAILABLE / ERROR_EVALUATING` phải tách khỏi `REFERENCE_NOT_FOUND`.

## 11. PostgreSQL: dựng raw và reference snapshot

Ví dụ sử dụng PostgreSQL với `TEMP TABLE` trong cùng một phiên kết nối. Raw giữ **cả hai lần giao EVT002** để không mất bằng chứng về replay.

### 11.1. Bảng raw và 16 deliveries

~~~sql
CREATE TEMP TABLE dq_invalid_raw (
    raw_id TEXT PRIMARY KEY,
    source_event_id TEXT NOT NULL,
    order_id_raw TEXT,
    amount_raw TEXT,
    currency_raw TEXT,
    status_raw TEXT,
    received_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_invalid_raw (
    raw_id, source_event_id, order_id_raw,
    amount_raw, currency_raw, status_raw, received_at
) VALUES
 ('R01','EVT001',' O001 ',' 120000 ',' vnd ',' paid ',
  '2026-12-09 09:01:00+00'),
 ('R02','EVT002','O002','150000','VND','PAID',
  '2026-12-09 09:02:00+00'),
 ('R03','EVT003','O003',' 250000 ','vnd','PAID',
  '2026-12-09 09:03:00+00'),
 ('R04','EVT004','O004','1.200.000','VND','PAID',
  '2026-12-09 09:04:00+00'),
 ('R05','EVT005','O005','-50000','VND','PAID',
  '2026-12-09 09:05:00+00'),
 ('R06','EVT006','O006',NULL,'VND','PAID',
  '2026-12-09 09:06:00+00'),
 ('R07','EVT007','O007','0','VND','canceled',
  '2026-12-09 09:07:00+00'),
 ('R08','EVT008','O008','180000','USD','PAID',
  '2026-12-09 09:08:00+00'),
 ('R09','EVT009','O009','200000','VND','UNKNOWN',
  '2026-12-09 09:09:00+00'),
 ('R10','EVT010','O010','320000','VND','PAID',
  '2026-12-09 09:10:00+00'),
 ('R11','EVT011','O011','450000','VND','PENDING',
  '2026-12-09 09:11:00+00'),
 ('R12','EVT012','O012',' 400000 ','VND','PAID',
  '2026-12-09 09:12:00+00'),
 ('R13','EVT002','O002','150000','VND','PAID',
  '2026-12-09 10:02:00+00'),
 ('R14','EVT014','O014',' 500000 ',' vnd ','PAID',
  '2026-12-09 10:05:00+00'),
 ('R15','EVT015','O015','600000','VND','PAID',
  '2026-12-09 10:10:00+00'),
 ('R16','EVT016','O016','700000','VND','PAID',
  '2026-12-09 10:15:00+00');
~~~

`raw_id` là khóa physical delivery; `source_event_id` là khóa idempotency có thể xuất hiện nhiều lần trong raw. **Không** áp khóa UNIQUE cho `source_event_id` trên bảng raw rồi làm mất retry/conflict chưa được phân loại.

### 11.2. Bảng reference một-một

~~~sql
CREATE TEMP TABLE dq_invalid_reference (
    order_id TEXT PRIMARY KEY,
    expected_amount_vnd NUMERIC(18,0) NOT NULL,
    expected_status TEXT NOT NULL CHECK (
        expected_status IN ('PAID','PENDING','CANCELLED')
    )
);

INSERT INTO dq_invalid_reference VALUES
 ('O001',120000,'PAID'),
 ('O002',150000,'PAID'),
 ('O003',250000,'PAID'),
 ('O004',1200000,'PAID'),
 ('O005',50000,'PAID'),
 ('O006',60000,'PAID'),
 ('O007',0,'CANCELLED'),
 ('O008',180000,'PAID'),
 ('O009',200000,'PAID'),
 ('O010',300000,'PAID'),
 ('O011',450000,'PAID'),
 ('O012',400000,'PAID'),
 ('O014',500000,'PAID'),
 ('O015',600000,'PAID');
~~~

Reference không có O016. Trong thực tế, reference phải có version, effective time, nguồn có thẩm quyền và trạng thái completeness. Nếu hệ thống reference **không truy vấn được**, đừng coi kết quả không tìm thấy là business key không tồn tại.

### 11.3. Profiling ban đầu

~~~sql
SELECT
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT source_event_id) AS source_events,
    COUNT(DISTINCT BTRIM(order_id_raw))
        AS observed_order_ids,
    COUNT(*) FILTER (
        WHERE amount_raw IS NULL
           OR BTRIM(amount_raw) = ''
    ) AS missing_amount_raw,
    COUNT(*) FILTER (
        WHERE BTRIM(amount_raw) ~ '^-[0-9]+$'
    ) AS negative_amount_raw
FROM dq_invalid_raw;
~~~

Dự kiến **16 physical deliveries**, **15 source events**, **15 observed order IDs**, **1 missing amount**, **1 negative amount**. Đây là số lượng trên **những hàng đã nhận**, không phải completeness theo expected manifest.

### 11.4. Xác minh sự kiện giao nhiều lần

~~~sql
SELECT
    source_event_id,
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT ROW(
        order_id_raw,
        amount_raw,
        currency_raw,
        status_raw
    )) AS distinct_raw_payloads
FROM dq_invalid_raw
GROUP BY source_event_id
HAVING COUNT(*) > 1;
~~~

Kết quả: `EVT002` có **2 deliveries** và **1 payload variant**. Các trường ROW là **bốn field hợp đồng dùng để quyết định raw payload equality**; production phải bổ sung tất cả field có ý nghĩa, không dùng một hash như bằng chứng duy nhất mà không kiểm chứng equality.

## 12. PostgreSQL: phân loại có reason và disposition

Truy vấn sau tạo **candidate canonical** và **quyết định**, giữ toàn bộ raw. Nó kết hợp event-level conflict, business-key conflict theo giả định một final event/order, grammar/domain, cross-field và reference. Đây là **quy trình đánh giá** chứ không phải lệnh sửa dữ liệu nguồn.

### 12.1. View đánh giá hoàn chỉnh

~~~sql
CREATE TEMP VIEW dq_invalid_decisions AS
WITH event_groups AS (
    SELECT
        source_event_id,
        COUNT(DISTINCT ROW(
            order_id_raw,
            amount_raw,
            currency_raw,
            status_raw
        )) AS payload_variants
    FROM dq_invalid_raw
    GROUP BY source_event_id
),
ranked AS (
    SELECT
        r.*,
        g.payload_variants,
        ROW_NUMBER() OVER (
            PARTITION BY r.source_event_id
            ORDER BY r.received_at, r.raw_id
        ) AS attempt_rank
    FROM dq_invalid_raw AS r
    JOIN event_groups AS g
      ON g.source_event_id = r.source_event_id
),
surface AS (
    SELECT
        r.*,
        NULLIF(BTRIM(r.order_id_raw),'') AS order_id,
        NULLIF(BTRIM(r.amount_raw),'') AS amount_text,
        UPPER(NULLIF(BTRIM(r.currency_raw),''))
            AS currency_code,
        UPPER(NULLIF(BTRIM(r.status_raw),''))
            AS status_text
    FROM ranked AS r
),
normalized AS (
    SELECT
        s.*,
        COALESCE(
            s.amount_text ~ '^[0-9]{1,12}$',
            FALSE
        ) AS amount_shape_ok,
        CASE
          WHEN s.status_text = 'CANCELED'
            THEN 'CANCELLED'
          WHEN s.status_text IN (
              'PAID','PENDING','CANCELLED'
          ) THEN s.status_text
        END AS status_code
    FROM surface AS s
),
typed AS (
    SELECT
        n.*,
        CASE WHEN n.amount_shape_ok
          THEN n.amount_text::numeric(18,0)
        END AS amount_vnd
    FROM normalized AS n
),
logical_groups AS (
    SELECT
        order_id,
        COUNT(DISTINCT source_event_id)
            AS distinct_source_events
    FROM typed
    WHERE order_id IS NOT NULL
    GROUP BY order_id
),
diagnosed AS (
    SELECT
        t.*,
        lg.distinct_source_events,
        ref.expected_amount_vnd,
        ref.expected_status,
        CASE
          WHEN t.payload_variants > 1
            THEN 'SOURCE_EVENT_PAYLOAD_CONFLICT'
          WHEN t.attempt_rank > 1
            THEN 'IDENTICAL_REPLAY'
          WHEN t.order_id IS NULL
            THEN 'MISSING_BUSINESS_KEY'
          WHEN t.order_id !~ '^O[0-9]{3}$'
            THEN 'INVALID_BUSINESS_KEY_GRAMMAR'
          WHEN lg.distinct_source_events > 1
            THEN 'BUSINESS_KEY_CONFLICT'
          WHEN t.amount_text IS NULL
            THEN 'MISSING_AMOUNT'
          WHEN t.amount_text ~ '^-[0-9]+$'
            THEN 'NEGATIVE_AMOUNT'
          WHEN NOT t.amount_shape_ok
            THEN 'AMOUNT_FORMAT_NOT_IN_CONTRACT'
          WHEN t.currency_code IS DISTINCT FROM 'VND'
            THEN 'UNSUPPORTED_CURRENCY'
          WHEN t.status_code IS NULL
            THEN 'UNRECOGNIZED_STATUS'
          WHEN (
              (t.status_code='PAID' AND t.amount_vnd<=0)
              OR
              (t.status_code='CANCELLED'
                AND t.amount_vnd<>0)
          ) THEN 'CROSS_FIELD_CONFLICT'
          WHEN ref.order_id IS NULL
            THEN 'REFERENCE_NOT_FOUND'
          WHEN t.amount_vnd IS DISTINCT FROM
               ref.expected_amount_vnd
            THEN 'AMOUNT_REFERENCE_MISMATCH'
          WHEN t.status_code IS DISTINCT FROM
               ref.expected_status
            THEN 'STATUS_REFERENCE_MISMATCH'
          ELSE 'ELIGIBLE_VERIFIED'
        END AS reason_code
    FROM typed AS t
    LEFT JOIN logical_groups AS lg
      ON lg.order_id = t.order_id
    LEFT JOIN dq_invalid_reference AS ref
      ON ref.order_id = t.order_id
),
decided AS (
    SELECT
        d.*,
        CASE
          WHEN d.reason_code IN (
              'SOURCE_EVENT_PAYLOAD_CONFLICT',
              'BUSINESS_KEY_CONFLICT'
          ) THEN 'HOLD_CONFLICT'
          WHEN d.reason_code='IDENTICAL_REPLAY'
            THEN 'SKIP_IDENTICAL_REPLAY'
          WHEN d.reason_code<>'ELIGIBLE_VERIFIED'
            THEN 'HOLD_BUSINESS_REVIEW'
          WHEN d.order_id_raw IS DISTINCT FROM d.order_id
            OR d.amount_raw IS DISTINCT FROM d.amount_vnd::text
            OR d.currency_raw IS DISTINCT FROM d.currency_code
            OR d.status_raw IS DISTINCT FROM d.status_code
            THEN 'AUTO_FIXED'
          ELSE 'ACCEPT_UNCHANGED'
        END AS disposition
    FROM diagnosed AS d
)
SELECT
    raw_id, source_event_id, received_at,
    order_id_raw, amount_raw, currency_raw, status_raw,
    attempt_rank, payload_variants, distinct_source_events,
    order_id AS candidate_order_id,
    amount_vnd AS candidate_amount_vnd,
    currency_code AS candidate_currency,
    status_code AS candidate_status,
    expected_amount_vnd, expected_status,
    reason_code, disposition
FROM decided;
~~~

### 12.2. Tại sao quy trình này được tách thành các CTE?

- `event_groups` so các payload theo source event ID. Nếu cùng event ID có các phiên bản khác nhau, **cả nhóm HOLD_CONFLICT**.
- `ranked` xác định lần nhận đầu khi **đã biết các payload giống hệt**, không suy bản đến cuối là đúng.
- `surface` chỉ trim/uppercase dưới contract.
- `normalized` tạo status alias được phê duyệt và cờ grammar.
- `typed` chỉ CAST khi regex cho phép, nên `"1.200.000"` và `"-50000"` không gây lỗi truy vấn.
- `logical_groups` chặn hai source event IDs khác nhau cùng order trong mô hình **một final event/order**. Với CDC lifecycle nhiều event/order, phải xây rule riêng theo event type và revision.
- `diagnosed` phân loại reason dựa trên **bằng chứng raw + reference**, không tự sửa tiền/source status.
- `decided` chỉ tạo `AUTO_FIXED` khi đã đạt `ELIGIBLE_VERIFIED` và candidate khác representation raw.
- `candidate_*` không tự cho phép publish mọi hàng; trạng thái quyết định là **gate bắt buộc**.

### 12.3. Xem kết quả theo raw

~~~sql
SELECT
    raw_id,
    source_event_id,
    candidate_order_id,
    reason_code,
    disposition
FROM dq_invalid_decisions
ORDER BY raw_id;
~~~

Kết quả quan trọng:

~~~text
R01 ELIGIBLE_VERIFIED AUTO_FIXED
R02 ELIGIBLE_VERIFIED ACCEPT_UNCHANGED
R03 ELIGIBLE_VERIFIED AUTO_FIXED
R04 AMOUNT_FORMAT_NOT_IN_CONTRACT HOLD_BUSINESS_REVIEW
R05 NEGATIVE_AMOUNT HOLD_BUSINESS_REVIEW
R06 MISSING_AMOUNT HOLD_BUSINESS_REVIEW
R07 ELIGIBLE_VERIFIED AUTO_FIXED
R08 UNSUPPORTED_CURRENCY HOLD_BUSINESS_REVIEW
R09 UNRECOGNIZED_STATUS HOLD_BUSINESS_REVIEW
R10 AMOUNT_REFERENCE_MISMATCH HOLD_BUSINESS_REVIEW
R11 STATUS_REFERENCE_MISMATCH HOLD_BUSINESS_REVIEW
R12 ELIGIBLE_VERIFIED AUTO_FIXED
R13 IDENTICAL_REPLAY SKIP_IDENTICAL_REPLAY
R14 ELIGIBLE_VERIFIED AUTO_FIXED
R15 ELIGIBLE_VERIFIED ACCEPT_UNCHANGED
R16 REFERENCE_NOT_FOUND HOLD_BUSINESS_REVIEW
~~~

### 12.4. Đối soát mọi hàng, không chỉ hàng đã chấp nhận

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE disposition='AUTO_FIXED'
    ) AS auto_fixed,
    COUNT(*) FILTER (
        WHERE disposition='ACCEPT_UNCHANGED'
    ) AS unchanged,
    COUNT(*) FILTER (
        WHERE disposition='HOLD_BUSINESS_REVIEW'
    ) AS held_business,
    COUNT(*) FILTER (
        WHERE disposition='HOLD_CONFLICT'
    ) AS held_conflict,
    COUNT(*) FILTER (
        WHERE disposition='SKIP_IDENTICAL_REPLAY'
    ) AS replay_skipped
FROM dq_invalid_decisions;
~~~

Dự kiến:

~~~text
raw_rows       = 16
auto_fixed     = 5
unchanged      = 2
held_business  = 8
held_conflict  = 0
replay_skipped = 1
~~~

Bảo toàn:

\[
16=5+2+8+0+1.
\]

Nếu một trạng thái không thuộc tập định nghĩa, một raw bị join nhân hoặc một record không có quyết định, **không được publish** cho đến khi xử lý nguyên nhân.

## 13. PostgreSQL: publishable subset, quarantine và đối soát

### 13.1. Chỉ bản được chấp nhận mới vào tập publish

~~~sql
SELECT
    source_event_id,
    candidate_order_id AS order_id,
    candidate_amount_vnd AS amount_vnd,
    candidate_currency AS currency_code,
    candidate_status AS order_status
FROM dq_invalid_decisions
WHERE disposition IN (
    'AUTO_FIXED','ACCEPT_UNCHANGED'
)
ORDER BY candidate_order_id;
~~~

Dự kiến **7 orders**:

~~~text
EVT001 O001 120000 VND PAID
EVT002 O002 150000 VND PAID
EVT003 O003 250000 VND PAID
EVT007 O007      0 VND CANCELLED
EVT012 O012 400000 VND PAID
EVT014 O014 500000 VND PAID
EVT015 O015 600000 VND PAID
~~~

R10 có thể có `candidate_amount_vnd=320000`, nhưng disposition của nó là HOLD nên không nằm trong bảng publishable. Một giá trị parse được **không tự là giá trị đã được nghiệp vụ công nhận**.

### 13.2. Đối soát số business orders và số tiền

~~~sql
SELECT
    COUNT(*) AS accepted_deliveries,
    COUNT(DISTINCT candidate_order_id)
        AS accepted_orders,
    COALESCE(SUM(candidate_amount_vnd),0)
        AS accepted_amount_vnd
FROM dq_invalid_decisions
WHERE disposition IN (
    'AUTO_FIXED','ACCEPT_UNCHANGED'
);
~~~

Kết quả: **7 accepted deliveries**, **7 distinct accepted business orders**, **2.020.000 VND**. Chỉ được gọi đây là **tổng của tập đã kiểm chứng**, không phải toàn bộ doanh thu kỳ; tám HOLD chưa có kết luận và chưa có expected manifest độc lập.

### 13.3. Giữ bản HOLD trong exception store

~~~sql
SELECT
    raw_id, source_event_id,
    order_id_raw, amount_raw,
    currency_raw, status_raw,
    reason_code, disposition, received_at
FROM dq_invalid_decisions
WHERE disposition IN (
    'HOLD_BUSINESS_REVIEW','HOLD_CONFLICT'
)
ORDER BY received_at, raw_id;
~~~

Kỳ vọng **8 business HOLD**. Quarantine cần thêm owner, severity, evidence, SLA và action history; không tự xóa raw sau khi chép vào queue.

### 13.4. Theo dõi tỷ lệ trên mẫu số rõ ràng

~~~sql
SELECT
    COUNT(*) AS raw_received,
    COUNT(*) FILTER (
        WHERE disposition='AUTO_FIXED'
    ) AS auto_fixed,
    COUNT(*) FILTER (
        WHERE disposition='ACCEPT_UNCHANGED'
    ) AS accepted_unchanged,
    COUNT(*) FILTER (
        WHERE disposition IN (
          'HOLD_BUSINESS_REVIEW','HOLD_CONFLICT'
        )
    ) AS held,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE disposition='AUTO_FIXED'
      ) / NULLIF(COUNT(*),0), 2
    ) AS auto_fix_rate_on_raw_pct
FROM dq_invalid_decisions;
~~~

Auto-fix rate = **5/16 = 31,25%** trên physical deliveries. Không dùng tỷ lệ này như xác suất lỗi nguồn hay mục tiêu cần tăng bằng mọi giá.

### 13.5. Không dùng upsert để nuốt xung đột

Một bảng publication thực tế cần ràng buộc khóa, kiểm soát concurrency và state idempotency giữa các batch. `ON CONFLICT DO NOTHING` một cách mù quáng có thể **nuốt bản có payload khác nhau** mà không phát cảnh báo.

Pseudo-protocol:

~~~text
BEGIN TRANSACTION
  protect idempotency key and business key
  if no approved version exists:
      insert canonical payload and lineage
  else if source event + revision + payload match:
      return ALREADY_PUBLISHED_NO_SIDE_EFFECT
  else if source-authorized correction has newer revision:
      append corrected version; reconcile downstream
  else:
      HOLD_CONFLICT; never overwrite silently
COMMIT
~~~

Đây là thuật toán minh họa, không phải SQL DML hoàn chỉnh. Triển khai cần isolation level phù hợp, unique constraints, source revision contract và outbox đảm bảo side effect idempotent.

## 14. Kiểm thử conflict không được tự chọn “bản thắng”

Trong dataset chính, R13 là replay giống R02. Giả sử bản đến sau vẫn có `source_event_id=EVT002` nhưng amount đổi từ 150000 thành 151000.

~~~text
R02 event=EVT002 raw_amount=150000
R13 event=EVT002 raw_amount=151000

Expected on complete snapshot:
    R02 -> HOLD_CONFLICT
    R13 -> HOLD_CONFLICT
    reason -> SOURCE_EVENT_PAYLOAD_CONFLICT
    publication -> none for EVT002
~~~

Không chọn R13 vì đến sau, không chọn R02 vì đến trước, cũng không lấy bản khớp reference rồi xóa bản kia nếu chưa có **correction/revision contract**. Nguồn cần xác nhận phiên bản nào là business truth, ở thời điểm nào, và những downstream publications nào cần sửa.

### 14.1. Conflict phát hiện sau khi một bản đã publish

Khi R02 đã công bố trong batch trước rồi R13 khác payload xuất hiện:

- Không được xóa lịch sử và giả như R02 chưa từng publish.
- Đánh dấu `PUBLISHED_UNDER_REVIEW` và kiểm tra ảnh hưởng settlement.
- Có thể HOLD một nhóm giao dịch/consumer tùy mức criticality.
- Nếu cần sửa, phát hành correction/compensation có version.
- Giữ **as-was-known** và **restated snapshot**.
- Đảm bảo transaction/outbox không thực hiện cùng side effect nhiều lần.

### 14.2. Phân biệt grain của conflict

Cùng `source_event_id` khác payload là conflict **cấp sự kiện**. Hai `source_event_id` khác nhau cùng order có thể là final event trùng, hoặc là **hai lifecycle events hợp lệ** trong CDC. SQL bài giả định **một final event cho mỗi order trong một snapshot** nên có `BUSINESS_KEY_CONFLICT`; production nhiều event/order cần event type, sequence và state reconstruction.

## 15. So sánh phép sửa biểu diễn với phép sửa nghiệp vụ

| Thao tác | Quyết định mặc định | Vì sao |
|---|---|---|
| Trim ASCII spaces theo hợp đồng | AUTO_SAFE | Không đổi giá trị/identity |
| Uppercase VND theo hợp đồng | AUTO_SAFE | Case-insensitive code |
| Approved CANCELED→CANCELLED | AUTO_SAFE | Alias đã duyệt |
| `"000120000"`→120000 | Có điều kiện | Chỉ cho field amount nguyên, không cho mã ID |
| `"1.200.000"`→1200000 | REVIEW | Locale và grammar chưa được duyệt |
| `NULL`→0 | REVIEW | Missing không tương đương zero |
| `-50000`→50000 | REVIEW | Thay dấu, có thể refund |
| USD→VND | REVIEW | FX/as-of/rounding và nghiệp vụ |
| PENDING→PAID | REVIEW | Thay vòng đời |
| Chép reference vào raw amount | REVIEW | Có thể che nguồn thiếu/sai |
| Last-arrival-wins trên conflict | HOLD_CONFLICT | Chưa có version hợp lệ |
| Skip identical replay và audit | DEDUP_TECHNICAL | Không lặp side effect |
| Correction được người có thẩm quyền duyệt | AUTHORIZED_REMEDIATION | Có chứng cứ/version/đối soát |

Một phép `trim` chỉ AUTO_SAFE nếu không thay ý nghĩa theo **source contract cụ thể**. Một phép đổi tiền, định danh hoặc trạng thái phải xem **ngữ nghĩa, nguồn chứng cứ và mức độ ảnh hưởng**.

### 15.1. CDE và hard gates

Critical Data Elements như số tiền, tài khoản, order/customer ID, trạng thái pháp lý và quyền xử lý dữ liệu cần **hard gate độc lập với tỷ lệ auto-fix**:

- Chưa có source of truth → HOLD/UNKNOWN.
- Có mismatch chưa giải quyết → HOLD.
- Có conflict về identity hay currency → HOLD.
- Có approved correction → re-evaluate rồi mới publish.
- Rule engine/error evaluating → không tự PASS.

### 15.2. Một bản HOLD vẫn có thể được quan sát

Tách rõ ba quyền:

~~~text
VISIBLE_TO_AUTHORIZED_DQ_ANALYST = yes
RELEASED_TO_CANONICAL_TABLE = no
PERMITTED_FOR_FINANCIAL_SETTLEMENT = no
~~~

Một bản HOLD được hiển thị trong dashboard điều tra không đồng nghĩa được phép ra quyết định tài chính. Cần governance/privacy/entitlement gate riêng với quality score.

## 16. Quarantine, điều tra nghiệp vụ và correction có kiểm toán

### 16.1. Ngoại lệ được giữ như một đối tượng có lifecycle

Ví dụ exception record cho R10:

~~~yaml
exception_id: example-R10-20261209
raw_id: R10
source_event_id: EVT010
source_system: PORTAL_VN
order_id: O010
primary_reason: AMOUNT_REFERENCE_MISMATCH
disposition: HOLD_BUSINESS_REVIEW
raw_amount: "320000"
candidate_amount_vnd: 320000
reference_amount_vnd: 300000
difference_vnd: 20000
source_contract_version: v1
rule_version: v1
reference_snapshot_id: demo-ref-20261209
evaluation_cutoff: "2026-12-09T11:00:00Z"
investigation_status: AWAITING_EVIDENCE
owner: Settlement Data Owner
approved_override: false
~~~

Đây là **dữ liệu giả lập**, chưa có kết luận 320000 hay 300000 đúng. `candidate_amount_vnd` vẫn không được publish khi disposition HOLD.

### 16.2. Ba queue khác nhau

- **Technical retry:** reference service 503/timeout, kiểm tra lại có backoff và giới hạn số lần; không gán lỗi dữ liệu khi evaluator chưa chạy thành công.
- **Business verification:** tiền, currency, status, identity, nguồn tham chiếu và thiếu trường trọng yếu; cần owner/approval.
- **Conflict investigation:** source event/revision conflict hoặc nhiều business final events; giữ toàn nhóm và kiểm soát side effect.

Quarantine cần raw pointer, rule results, reference version, created_at, severity, owner, due_at, escalation, evidence, approval, released_at/correction_id. Không dùng trạng thái HOLD làm **thùng rác không hạn xử lý**, cũng không tự retry business issue mỗi giây.

### 16.3. Runbook khi nhận một bản HOLD

1. Xác minh raw ID, source event key, business key, source contract version và thời điểm nguồn.
2. Đối chiếu toàn bộ rule failures, không chỉ primary reason.
3. Kiểm tra nguồn reference có FINAL, đủ phạm vi và đúng effective time.
4. Đối chiếu invoice/payment/ledger hoặc nghiệp vụ liên quan.
5. Phân biệt source error, reference stale, correction event, late arrival, unit drift, mapping drift.
6. Phân loại impact với consumer và CDE; quyết định có chặn publication không.
7. Yêu cầu source correction hoặc reference correction có evidence và người duyệt.
8. Cập nhật version/approval, không ghi đè raw.
9. Re-evaluate **mọi rule** trên snapshot đã được xác minh, không chỉ rule ban đầu.
10. Publish/restate idempotently theo khóa/version, không đếm đôi.
11. Đối soát số lượng raw/accepted/HOLD và tổng tiền downstream.
12. Đóng incident với bằng chứng và triển khai regression tests ngăn tái diễn.

### 16.4. Kết luận nghiệp vụ khác kết luận của thuật toán

Bản R11 status=PENDING có thể là raw event cũ, trong khi reference=PAID là trạng thái mới. Người có thẩm quyền có thể quyết định:

- Giữ PENDING như lịch sử tại event time.
- Cập nhật materialized current state bằng sự kiện PAID mới, có sequence.
- Sửa reference nếu reference snapshot dùng sai thời điểm.
- Xác nhận source phát sai, yêu cầu correction.

Không lấy status PAID từ reference để ghi thẳng đè lên R11 rồi nói dữ liệu gốc không có lỗi.

## 17. Chỉ số và SLO để tránh “sửa sạch nhưng sai”

### 17.1. SLI theo đúng grain

| Metric | Grain/mẫu số | Giá trị trong ví dụ |
|---|---|---:|
| `raw_received_count` | Physical deliveries | 16 |
| `unique_source_events` | Source event ID | 15 |
| `accepted_count` | Raw disposition | 7 |
| `auto_fixed_count` | Raw disposition | 5 |
| `accepted_unchanged_count` | Raw disposition | 2 |
| `business_hold_count` | Raw disposition | 8 |
| `conflict_hold_count` | Raw disposition | 0 |
| `identical_replay_count` | Raw disposition | 1 |
| `auto_fix_rate_raw` | AUTO_FIXED/raw | 31,25% |
| `accepted_amount_vnd` | Accepted canonical orders | 2.020.000 |
| `expected_order_coverage` | Expected manifest | **Chưa xác định** |
| `confirmed_data_error_rate` | Investigations đã có kết luận | **Chưa xác định** |
| `auto_fix_precision` | Auto-fixes được audit | **Chưa xác định** |

Những giá trị “chưa xác định” không được thay bằng 0% hay 100%. Nếu expected manifest chưa có, không thể tuyên bố toàn bộ order nguồn đã được nhận.

### 17.2. SLO minh họa

Một data product có thể lựa chọn:

- **100% bản được publish** có raw/source reference, transformation version và các hard gates PASS.
- **0 bản HOLD_CONFLICT** được publish nếu chưa có correction contract được duyệt.
- **0 phép sửa tự động** đổi amount/currency/status nghiệp vụ ngoài danh sách approved mappings.
- **100% identical replay** không tạo side effect mới sau khi đã chứng minh equality.
- **100% technical evaluator failure** có trạng thái ERROR/RETRY độc lập, không bị ghi như record PASS.
- **≥99% business HOLD nghiêm trọng** được phân loại trong SLA đã thỏa thuận.
- **100% correction** ghi version trước/sau và đối soát downstream.

Đây chỉ là **mục tiêu minh họa**, không phải chuẩn bắt buộc. Cần thống nhất theo rủi ro nghiệp vụ, mức volume, nguồn và quyền sử dụng.

### 17.3. Dashboard phải cho thấy cả dữ liệu bị loại khỏi publication

Nếu chỉ giữ 7 accepted rows và tính validity=7/7=100%, dashboard có thể xanh giả dù có 8 HOLD và 1 replay. Nên công bố cùng lúc:

~~~text
RAW_RECEIVED       16
AUTO_FIXED          5
ACCEPT_UNCHANGED    2
BUSINESS_HOLD       8
CONFLICT_HOLD       0
REPLAY_SKIPPED      1
PUBLISHED           7
PUBLISHED_AMOUNT    2020000 VND
EXPECTED_UNIVERSE   unknown until manifest verified
BUSINESS_CONFIRMED_ERRORS   pending investigation
~~~

Tỷ lệ điểm trên accepted subset có thể dùng để giám sát chất lượng đầu ra, nhưng **không thay thế quality score của raw/expected population**. Trạng thái PENDING, UNKNOWN và ERROR_EVALUATING phải được theo dõi riêng.

### 17.4. Cảnh báo và ưu tiên điều tra

- **Critical/high:** payload conflict từng được publish; mismatch tiền/danh tính ở CDE; bypass hard gate.
- **Medium:** missing amount tăng, currency ngoài contract tăng, backlog reference not found hoặc hold age vượt SLA.
- **Technical:** reference outages, retry queue lag, rule version không truy cập được.
- **Info:** tăng tỷ lệ trim/uppercase hoặc status alias, có thể chỉ ra upstream format drift.
- **Timeliness:** số bản qua review nhưng correction propagation quá trễ.

Nên nhóm alert theo source, reason, severity, time window, owner và policy version. Raw order/customer IDs phải được lưu trong kho chi tiết có phân quyền, không dùng làm label của hàng triệu chuỗi metric.

## 18. Java 17: hiện thực phân loại, đối soát và giữ raw bất biến

Ví dụ sau dùng **Java 17**, cùng 16 raw records và 14 reference records như PostgreSQL. Nó tách raw/candidate/decision, kiểm tra source event groups **trước khi** đánh giá nội dung, chặn business key conflict và chỉ cộng amount của phần accepted.

Tiền VND trong hợp đồng giới hạn **1–12 chữ số**, do đó giá trị nằm trong miền `long`; khi cộng tổng, dùng `Math.addExact` để phát hiện overflow. Với đa currency hoặc số thập phân, phải dùng decimal/BigDecimal, rounding policy và currency metadata. Order ID luôn là **String**, không parse sang integer.

### 18.1. Chương trình Java 17 hoàn chỉnh

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Pattern;

public final class SafeOrBusinessRepair {
    private static final Pattern ORDER =
        Pattern.compile("O[0-9]{3}");
    private static final Pattern AMOUNT =
        Pattern.compile("[0-9]{1,12}");
    private static final Pattern NEGATIVE =
        Pattern.compile("-[0-9]+");

    record Raw(
        String rawId,
        String sourceEventId,
        String orderIdRaw,
        String amountRaw,
        String currencyRaw,
        String statusRaw,
        Instant receivedAt
    ) {}

    record Reference(
        long amountVnd,
        String status
    ) {}

    record Decision(
        Raw raw,
        String candidateOrder,
        Long candidateAmountVnd,
        String candidateCurrency,
        String candidateStatus,
        String reason,
        String disposition
    ) {}

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T" + hhmm + ":00Z");
    }

    static Raw row(
        String rawId, String eventId,
        String order, String amount,
        String currency, String status,
        String hhmm
    ) {
        return new Raw(
            rawId, eventId, order,
            amount, currency, status, at(hhmm)
        );
    }

    // Exact counterpart of BTRIM for outer ASCII spaces.
    static String outerAsciiTrim(String raw) {
        if (raw == null) return null;
        int start = 0;
        int end = raw.length();
        while (start < end
                && raw.charAt(start) == ' ') {
            start++;
        }
        while (end > start
                && raw.charAt(end - 1) == ' ') {
            end--;
        }
        return start == end
            ? null : raw.substring(start, end);
    }

    static String uppercase(String raw) {
        String t = outerAsciiTrim(raw);
        return t == null
            ? null : t.toUpperCase(Locale.ROOT);
    }

    static String approvedStatus(String raw) {
        String s = uppercase(raw);
        if (s == null) return null;
        return switch (s) {
            case "PAID", "PENDING", "CANCELLED" -> s;
            case "CANCELED" -> "CANCELLED";
            default -> null;
        };
    }

    static boolean samePayload(Raw a, Raw b) {
        return Objects.equals(
                a.orderIdRaw(), b.orderIdRaw())
            && Objects.equals(
                a.amountRaw(), b.amountRaw())
            && Objects.equals(
                a.currencyRaw(), b.currencyRaw())
            && Objects.equals(
                a.statusRaw(), b.statusRaw());
    }

    static Decision decided(
        Raw raw, String order, Long amount,
        String currency, String status,
        String reason, String disposition
    ) {
        return new Decision(
            raw, order, amount, currency,
            status, reason, disposition
        );
    }

    static Map<String, Reference> reference() {
        return Map.ofEntries(
            Map.entry("O001",
                new Reference(120000,"PAID")),
            Map.entry("O002",
                new Reference(150000,"PAID")),
            Map.entry("O003",
                new Reference(250000,"PAID")),
            Map.entry("O004",
                new Reference(1200000,"PAID")),
            Map.entry("O005",
                new Reference(50000,"PAID")),
            Map.entry("O006",
                new Reference(60000,"PAID")),
            Map.entry("O007",
                new Reference(0,"CANCELLED")),
            Map.entry("O008",
                new Reference(180000,"PAID")),
            Map.entry("O009",
                new Reference(200000,"PAID")),
            Map.entry("O010",
                new Reference(300000,"PAID")),
            Map.entry("O011",
                new Reference(450000,"PAID")),
            Map.entry("O012",
                new Reference(400000,"PAID")),
            Map.entry("O014",
                new Reference(500000,"PAID")),
            Map.entry("O015",
                new Reference(600000,"PAID"))
        );
    }

    static List<Raw> sampleRaw() {
        return List.of(
            row("R01","EVT001"," O001 ",
                " 120000 "," vnd "," paid ","09:01"),
            row("R02","EVT002","O002",
                "150000","VND","PAID","09:02"),
            row("R03","EVT003","O003",
                " 250000 ","vnd","PAID","09:03"),
            row("R04","EVT004","O004",
                "1.200.000","VND","PAID","09:04"),
            row("R05","EVT005","O005",
                "-50000","VND","PAID","09:05"),
            row("R06","EVT006","O006",
                null,"VND","PAID","09:06"),
            row("R07","EVT007","O007",
                "0","VND","canceled","09:07"),
            row("R08","EVT008","O008",
                "180000","USD","PAID","09:08"),
            row("R09","EVT009","O009",
                "200000","VND","UNKNOWN","09:09"),
            row("R10","EVT010","O010",
                "320000","VND","PAID","09:10"),
            row("R11","EVT011","O011",
                "450000","VND","PENDING","09:11"),
            row("R12","EVT012","O012",
                " 400000 ","VND","PAID","09:12"),
            row("R13","EVT002","O002",
                "150000","VND","PAID","10:02"),
            row("R14","EVT014","O014",
                " 500000 "," vnd ","PAID","10:05"),
            row("R15","EVT015","O015",
                "600000","VND","PAID","10:10"),
            row("R16","EVT016","O016",
                "700000","VND","PAID","10:15")
        );
    }

    static Decision evaluateOne(
        Raw raw,
        Map<String, Reference> refs,
        Set<String> conflictingEvents,
        Map<String, String> firstRawIdByEvent,
        Map<String, Set<String>> businessEvents
    ) {
        String order = outerAsciiTrim(raw.orderIdRaw());
        String text = outerAsciiTrim(raw.amountRaw());
        String currency = uppercase(raw.currencyRaw());
        String status = approvedStatus(raw.statusRaw());

        if (conflictingEvents.contains(
                raw.sourceEventId())) {
            return decided(
                raw,order,null,currency,status,
                "SOURCE_EVENT_PAYLOAD_CONFLICT",
                "HOLD_CONFLICT"
            );
        }

        if (!raw.rawId().equals(
                firstRawIdByEvent.get(
                    raw.sourceEventId()))) {
            return decided(
                raw,order,null,currency,status,
                "IDENTICAL_REPLAY",
                "SKIP_IDENTICAL_REPLAY"
            );
        }

        if (order == null) {
            return decided(
                raw,order,null,currency,status,
                "MISSING_BUSINESS_KEY",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (!ORDER.matcher(order).matches()) {
            return decided(
                raw,order,null,currency,status,
                "INVALID_BUSINESS_KEY_GRAMMAR",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (businessEvents.getOrDefault(
                order,Set.of()).size() > 1) {
            return decided(
                raw,order,null,currency,status,
                "BUSINESS_KEY_CONFLICT",
                "HOLD_CONFLICT"
            );
        }

        if (text == null) {
            return decided(
                raw,order,null,currency,status,
                "MISSING_AMOUNT",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (NEGATIVE.matcher(text).matches()) {
            return decided(
                raw,order,null,currency,status,
                "NEGATIVE_AMOUNT",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (!AMOUNT.matcher(text).matches()) {
            return decided(
                raw,order,null,currency,status,
                "AMOUNT_FORMAT_NOT_IN_CONTRACT",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        Long amount = Long.valueOf(text);

        if (!"VND".equals(currency)) {
            return decided(
                raw,order,amount,currency,status,
                "UNSUPPORTED_CURRENCY",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (status == null) {
            return decided(
                raw,order,amount,currency,status,
                "UNRECOGNIZED_STATUS",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if ((status.equals("PAID") && amount <= 0)
            || (status.equals("CANCELLED")
                && amount != 0)) {
            return decided(
                raw,order,amount,currency,status,
                "CROSS_FIELD_CONFLICT",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        Reference ref = refs.get(order);
        if (ref == null) {
            return decided(
                raw,order,amount,currency,status,
                "REFERENCE_NOT_FOUND",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (amount.longValue() != ref.amountVnd()) {
            return decided(
                raw,order,amount,currency,status,
                "AMOUNT_REFERENCE_MISMATCH",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (!status.equals(ref.status())) {
            return decided(
                raw,order,amount,currency,status,
                "STATUS_REFERENCE_MISMATCH",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        boolean changed =
            !Objects.equals(raw.orderIdRaw(),order)
            || !Objects.equals(
                raw.amountRaw(), Long.toString(amount))
            || !Objects.equals(raw.currencyRaw(),currency)
            || !Objects.equals(raw.statusRaw(),status);

        return decided(
            raw,order,amount,currency,status,
            "ELIGIBLE_VERIFIED",
            changed ? "AUTO_FIXED" : "ACCEPT_UNCHANGED"
        );
    }

    static List<Decision> evaluateAll(
        List<Raw> input, Map<String,Reference> refs
    ) {
        Set<String> uniqueRawIds = new HashSet<>();
        Map<String,List<Raw>> byEvent = new HashMap<>();
        Map<String,Set<String>> businessEvents =
            new HashMap<>();

        for (Raw raw : input) {
            if (raw.rawId() == null
                || !uniqueRawIds.add(raw.rawId())) {
                throw new IllegalArgumentException(
                    "Missing or duplicated physical raw ID");
            }
            if (raw.sourceEventId() == null
                || raw.sourceEventId().isBlank()) {
                throw new IllegalArgumentException(
                    "Missing source event ID");
            }

            byEvent.computeIfAbsent(
                raw.sourceEventId(),
                ignored -> new ArrayList<>()
            ).add(raw);

            String order = outerAsciiTrim(raw.orderIdRaw());
            if (order != null) {
                businessEvents.computeIfAbsent(
                    order,ignored -> new HashSet<>()
                ).add(raw.sourceEventId());
            }
        }

        Map<String,String> firstByEvent =
            new HashMap<>();
        Set<String> conflictEvents = new HashSet<>();

        for (Map.Entry<String,List<Raw>> entry :
                byEvent.entrySet()) {
            List<Raw> attempts = entry.getValue();
            attempts.sort(
                Comparator.comparing(Raw::receivedAt)
                    .thenComparing(Raw::rawId)
            );
            Raw first = attempts.get(0);
            firstByEvent.put(
                entry.getKey(),first.rawId());

            for (Raw attempt : attempts) {
                if (!samePayload(first,attempt)) {
                    conflictEvents.add(entry.getKey());
                }
            }
        }

        List<Decision> output = new ArrayList<>();
        for (Raw raw : input) {
            output.add(evaluateOne(
                raw,refs,conflictEvents,
                firstByEvent,businessEvents
            ));
        }
        output.sort(Comparator.comparing(
            d -> d.raw().rawId()
        ));
        return output;
    }

    static void report(List<Decision> results) {
        Map<String,Integer> counts = new TreeMap<>();
        Set<String> acceptedOrders = new HashSet<>();
        long amountSum = 0;

        for (Decision d : results) {
            System.out.printf(
                Locale.ROOT,
                "%s reason=%s disposition=%s%n",
                d.raw().rawId(),
                d.reason(), d.disposition()
            );
            counts.merge(
                d.disposition(),1,Integer::sum);

            if (d.disposition().equals("AUTO_FIXED")
                || d.disposition().equals(
                    "ACCEPT_UNCHANGED")) {
                if (!acceptedOrders.add(
                        d.candidateOrder())) {
                    throw new IllegalStateException(
                        "Duplicate published order");
                }
                amountSum = Math.addExact(
                    amountSum, d.candidateAmountVnd()
                );
            }
        }

        System.out.println("raw=" + results.size());
        System.out.println("decisions=" + counts);
        System.out.println(
            "accepted_orders=" + acceptedOrders.size()
            + " accepted_amount_vnd=" + amountSum
        );

        if (results.size() != 16
            || counts.getOrDefault("AUTO_FIXED",0) != 5
            || counts.getOrDefault(
                "ACCEPT_UNCHANGED",0) != 2
            || counts.getOrDefault(
                "HOLD_BUSINESS_REVIEW",0) != 8
            || counts.getOrDefault(
                "SKIP_IDENTICAL_REPLAY",0) != 1
            || counts.getOrDefault("HOLD_CONFLICT",0) != 0
            || acceptedOrders.size() != 7
            || amountSum != 2020000) {
            throw new IllegalStateException(
                "Golden totals do not match");
        }
    }

    public static void main(String[] args) {
        List<Raw> raw = sampleRaw();
        Map<String,Reference> refs = reference();
        List<Decision> evaluated = evaluateAll(raw,refs);
        report(evaluated);

        // Second test: changed payload with same event ID.
        List<Raw> withConflict = new ArrayList<>(raw);
        for (int i = 0; i < withConflict.size(); i++) {
            Raw r = withConflict.get(i);
            if (r.rawId().equals("R13")) {
                withConflict.set(i,new Raw(
                    r.rawId(),r.sourceEventId(),
                    r.orderIdRaw(),"151000",
                    r.currencyRaw(),r.statusRaw(),
                    r.receivedAt()
                ));
            }
        }

        List<Decision> conflicts =
            evaluateAll(withConflict,refs);
        for (String id : List.of("R02","R13")) {
            String decision = conflicts.stream()
                .filter(d -> d.raw().rawId().equals(id))
                .findFirst().orElseThrow().disposition();
            if (!decision.equals("HOLD_CONFLICT")) {
                throw new IllegalStateException(
                    "Conflicting event leaked: " + id
                );
            }
        }
        System.out.println(
            "conflicting EVT002 => both HOLD_CONFLICT");
    }
}
~~~

### 18.2. Những kết quả Java phải khớp SQL

~~~text
R01 ELIGIBLE_VERIFIED AUTO_FIXED
R02 ELIGIBLE_VERIFIED ACCEPT_UNCHANGED
R03 ELIGIBLE_VERIFIED AUTO_FIXED
R04 AMOUNT_FORMAT_NOT_IN_CONTRACT HOLD_BUSINESS_REVIEW
R05 NEGATIVE_AMOUNT HOLD_BUSINESS_REVIEW
R06 MISSING_AMOUNT HOLD_BUSINESS_REVIEW
R07 ELIGIBLE_VERIFIED AUTO_FIXED
R08 UNSUPPORTED_CURRENCY HOLD_BUSINESS_REVIEW
R09 UNRECOGNIZED_STATUS HOLD_BUSINESS_REVIEW
R10 AMOUNT_REFERENCE_MISMATCH HOLD_BUSINESS_REVIEW
R11 STATUS_REFERENCE_MISMATCH HOLD_BUSINESS_REVIEW
R12 ELIGIBLE_VERIFIED AUTO_FIXED
R13 IDENTICAL_REPLAY SKIP_IDENTICAL_REPLAY
R14 ELIGIBLE_VERIFIED AUTO_FIXED
R15 ELIGIBLE_VERIFIED ACCEPT_UNCHANGED
R16 REFERENCE_NOT_FOUND HOLD_BUSINESS_REVIEW

raw=16
decisions={ACCEPT_UNCHANGED=2, AUTO_FIXED=5,
           HOLD_BUSINESS_REVIEW=8, SKIP_IDENTICAL_REPLAY=1}
accepted_orders=7 accepted_amount_vnd=2020000
conflicting EVT002 => both HOLD_CONFLICT
~~~

Thứ tự các lý do theo `raw_id` được quyết định rõ; `TreeMap` dùng để in danh sách disposition theo thứ tự khóa. Thí nghiệm conflict được tạo trên **bản copy trong RAM**, không làm thay đổi raw dataset gốc.

### 18.3. Java và SQL đang dùng cùng contract

- Event ID giữ nguyên, raw ID unique; replay chỉ được SKIP sau khi biết payload không có phiên bản xung đột.
- Business order ID là text, chuẩn hóa outer ASCII spaces rồi kiểm tra `^O[0-9]{3}$`.
- Amount là 1–12 ASCII digits, integer không âm; không bỏ dấu nhóm/mã currency.
- Currency uppercase rồi chỉ nhận VND.
- Status canonical PAID/PENDING/CANCELLED; alias CANCELED được duyệt.
- PAID cần amount>0, CANCELLED cần amount=0; PENDING không tự đổi thành PAID.
- Reference amount/status phải khớp, nếu thiếu thì HOLD.
- `AUTO_FIXED` chỉ xuất hiện sau toàn bộ checks và raw != canonical.
- Accepted sum cộng một lần cho mỗi logical order; duplicate accepted là lỗi.
- Source-event conflict giữ cả nhóm thay vì last-arrival-wins.

### 18.4. Giới hạn của chương trình demo

Chương trình dùng snapshot đã nạp đủ trong RAM, không xử lý event stream vô hạn; không có transactional publish, source watermark, reference unavailability, correction version, approval workflow hay quyền người dùng. Thực tế cần **durable idempotency store**, checkpoint, concurrency control và transaction/outbox; đừng coi `Map` trong JVM là nguồn duy nhất để chống replay liên batch.

Ngoài ra, `Long.valueOf` chỉ an toàn khi grammar/giới hạn độ dài đủ bảo đảm không tràn miền; demo giới hạn 12 chữ số nên ổn. Với số tiền có đơn vị thập phân hoặc quy đổi tỷ giá, cần dùng decimal và quy tắc rounding được duyệt.

## 19. Tích hợp vào pipeline DATA_QUALITY và cách tách trách nhiệm

### 19.1. Đề xuất kiến trúc

~~~text
[Raw ingestion + source manifest]
  -> [Schema/contract check]
  -> [Idempotency/replay/conflict]
  -> [Canonical candidate]
  -> [All validation/accuracy/consistency rules]
  -> [Disposition and evidence]
       | Accepted -> [Idempotent canonical publish]
       | Business HOLD -> [Quarantine + owner workflow]
       | Technical error -> [Retry with bounded backoff]
       | Replay -> [Audit, no downstream side effect]
  -> [Reconciliation + SLI/SLO + alerts]
  -> [Corrections -> Re-evaluate -> Versioned restatement]
~~~

### 19.2. Những boundary phải có

- **Raw layer:** không sửa nội dung đã nhận; chỉ thêm metadata lineage.
- **Evaluation layer:** mọi rule sinh PASS/FAIL/UNKNOWN/ERROR và candidate.
- **Decision layer:** policy theo use case quyết định accept/hold/skip.
- **Business review layer:** người đủ quyền duyệt, sửa nguồn, giải quyết conflict.
- **Publication layer:** chỉ accepted hoặc authorized correction; idempotent.
- **Observation layer:** đo cả raw/held/replayed/published, không chỉ accepted.

Nếu **đánh giá reference thất bại** thì publication không được coi là PASS. Nếu có **business override** thì phải đi qua dấu vết approval và downstream recomputation, không làm giả source event ban đầu.

### 19.3. A/B hoặc shadow policy trước khi nâng auto-fix

Nếu muốn đưa một loại lỗi REVIEW sang AUTO_SAFE:

1. Chạy policy mới **ở shadow mode**, không thay công bố.
2. So candidate với kết luận business và golden corpora.
3. Đo false acceptance ở CDE, không chỉ tỷ lệ auto-fixed.
4. Kiểm tra kết quả trên nhiều source versions và locales.
5. Xem ảnh hưởng completeness, accuracy, consistency và uniqueness.
6. Giới hạn thay đổi theo source/effective date và quyền người duyệt.
7. Có rollback, audit và cách restate nếu policy mới sai.

Không “nới parser” trên toàn bộ lịch sử để khớp nhiều raw hơn mà thiếu source-specific meaning.

## 20. Những lỗi thiết kế thường gặp

| Sai lầm | Tác hại | Cách làm đúng |
|---|---|---|
| Tự điền NULL thành 0 | Missing biến thành giá trị nghiệp vụ giả | Giữ MISSING, xác minh source |
| Xóa dấu nhóm trong mọi amount | Sai locale/scale hoặc chấp nhận malformed number | Source-specific grammar + tests |
| `ABS(amount)` cho số âm | Refund/lỗi dấu biến thành giao dịch dương | HOLD và xác minh loại sự kiện |
| Uppercase/mapping enum không theo nguồn | Hai trạng thái nghiệp vụ bị nhập làm một | Approved alias có version |
| Đổi USD thành VND vì số giống reference | Sai đơn vị tiền và tổng tiền | FX/as-of/rounding phải được phê duyệt |
| Chép amount reference vào raw | Che lỗi producer, sai lineage | Correction có chứng cứ, raw bất biến |
| Coi reference timeout là NOT_FOUND | Quy lỗi dữ liệu khi service outage | ERROR_EVALUATING/RETRY_TECHNICAL |
| Coi NOT_FOUND là xác nhận source sai | Reference snapshot có thể chưa đủ | HOLD và kiểm tra coverage/as-of |
| Tự đổi PENDING thành PAID | Mất lịch sử nghiệp vụ, sai event-time | Versioned lifecycle reconstruction |
| `SELECT DISTINCT` để bỏ duplicate | Mất chứng cứ replay/conflict | So payload/source event ID và audit |
| Chọn bản có timestamp mới nhất | Arrival order không chứng minh đúng | Source revision/sequence contract |
| Dedup source ID nhưng không xét business key | Nhiều events có thể ghi một order hai lần | Grain/contract và business-key conflict |
| Bỏ các bản HOLD khỏi mọi dashboard | Lỗi biến mất khỏi mẫu số | Báo raw, hold, replay, accepted riêng |
| Coi `AUTO_FIXED` là đã sửa raw nguồn | Sai provenance | Tách raw/candidate/published |
| Một rule PASS là cho publish | Có thể amount vẫn khác ledger | All required gates phải PASS |
| Dùng một reason chung INVALID | Không thể route ticket đúng owner | Stable reason code + full rule failures |
| Chỉ lưu primary reason | Các lỗi cùng bản bị che | Bảng kết quả từng rule |
| Không lưu source/reference version | Không thể tái lập quyết định | Snapshot, cutoff, rule version |
| Replay accepted mỗi khi batch chạy lại | Doanh thu bị tính đôi | Idempotency store và transactional writes |
| `ON CONFLICT DO NOTHING` cho payload khác | Nuốt conflict | Compare approved version/payload trước |
| Tự thay threshold để tăng auto-fix rate | Che rủi ro nghiệp vụ | Change approval và backtest |
| Chỉ đo auto-fix rate mà không đo false acceptance | Incentive làm sai dữ liệu | Audit precision, critical incidents |
| Quarantine không owner/SLA | HOLD bị bỏ quên | Triage và escalation |
| Không kiểm tra ảnh hưởng downstream | Correction source nhưng KPI vẫn sai | Recompute/reconciliation |
| Không xét expected manifest | Accepted subset trông đầy đủ giả | Completeness độc lập |
| Không phân quyền vào evidence | Rò rỉ dữ liệu nhạy cảm | Access control và retention |

### 20.1. Sai nghiêm trọng: chỉ đo validity sau khi lọc

Nếu dashboard chỉ lấy 7 accepted records rồi nói “100% record hợp lệ”, nhận định đó **chỉ đúng về tập đã được lọc**. Với 16 raw deliveries, vẫn có 8 business HOLD, một identical replay và nhiều lỗi source chưa có kết luận.

Để đánh giá **validity nguồn**, cần định nghĩa rõ population raw; để đánh giá **quality của canonical output**, có thể đo trên accepted nhưng phải nói đó là tập đã qua gate. Hai tỷ lệ này khác nhau.

### 20.2. Sai nghiêm trọng: thay đổi ngữ nghĩa nhưng ghi là “normalize”

Ví dụ tự sửa:

~~~text
Raw: status=PENDING, amount=450000
Reference: status=PAID, amount=450000

Wrong "normalization":
    status = reference.status  # PAID

Correct classification:
    STATUS_REFERENCE_MISMATCH
    HOLD_BUSINESS_REVIEW
    preserve raw, request event-time evidence
~~~

Đổi trạng thái vòng đời là **quyết định nghiệp vụ**, dù kỹ thuật chỉ là một phép gán string.

## 21. Bài tập thực hành có lời giải

### Bài tập A — Phân biệt sửa biểu diễn với sửa nghiệp vụ

Có bốn giá trị:

~~~text
" vnd "
" 120000 "
"1.200.000"
NULL
~~~

**Yêu cầu:** giá trị nào được tự chuẩn hóa trong nguồn VND-only theo hợp đồng của bài?

**Lời giải:** `" vnd " → "VND"` và `" 120000 " → 120000` có thể tạo **AUTO_SAFE_CANDIDATE**. `"1.200.000"` không thuộc grammar; NULL không phải zero. Cả hai cần HOLD nếu chưa có chứng cứ/contract mới. Với hai candidate đầu, chỉ publish khi các rule khác và reference đều PASS.

### Bài tập B — Chọn disposition cho R07

R07 amount=0, currency=VND, status raw=`canceled`, reference amount=0 và status=CANCELLED.

**Lời giải:** Với approved alias cụ thể cho nguồn, chuẩn hóa thành `CANCELLED`, qua cross-field và reference → **AUTO_FIXED**. Nếu alias không được nguồn phê duyệt, phải HOLD; cùng một text có thể mang nghĩa khác ở nguồn khác.

### Bài tập C — Thiếu amount nhưng reference đã có

R06 có amount NULL; reference ghi 60000 VND.

**Yêu cầu:** có được thay NULL bằng 60000 và gọi raw hợp lệ không?

**Lời giải:** Không. NULL là missing source evidence. Nếu nghiệp vụ cung cấp một correction được xác minh, xuất bản bản correction có version và giữ raw NULL; không giả rằng producer ban đầu đã gửi 60000.

### Bài tập D — Sai currency dù đúng amount numeric

R08 gửi amount=180000, currency=USD; reference amount=180000 VND.

**Lời giải:** **HOLD_BUSINESS_REVIEW/UNSUPPORTED_CURRENCY**. Không được đổi USD→VND hoặc coi số bằng nhau là cùng giá trị tiền. Cần currency contract, FX/as-of hoặc source correction.

### Bài tập E — Parse được chưa đủ chính xác

R10 raw amount=320000, reference=300000, status/currency hợp lệ.

**Yêu cầu:** validity và accuracy có thể khác nhau không, và chênh tiền bao nhiêu?

**Lời giải:** Có. Format/domain hợp lệ nhưng **accuracy mismatch**. Chênh = **+20.000 VND**. Phân loại HOLD, không auto overwrite source hoặc reference.

### Bài tập F — Replay giống hệt

R02 và R13 cùng source event ID EVT002, bốn raw payload fields giống nhau.

**Lời giải:** R02 là **ACCEPT_UNCHANGED** nếu toàn bộ checks PASS; R13 là **SKIP_IDENTICAL_REPLAY**. Raw cả hai vẫn lưu, nhưng chỉ một side effect publish.

### Bài tập G — Replay xung đột

Giữ EVT002 cho R02/R13 nhưng đổi amount R13 thành 151000.

**Lời giải:** Payload variants >1 nên **R02 và R13 đều HOLD_CONFLICT** trong snapshot được đánh giá cùng lúc. Không chọn bản khớp reference hay bản đến sau. Nếu R02 từng publish ở kỳ trước, phải mở incident và xem correction/restatement.

### Bài tập H — Logical order có hai source event IDs

Có EVT100 và EVT101 đều khai báo **final state** của cùng order O020 trong một snapshot; amounts khác nhau.

**Lời giải:** Với hợp đồng **một final event/order**, đây là `BUSINESS_KEY_CONFLICT` và cần HOLD. Nếu nguồn là **CDC lifecycle**, có thể có nhiều events/order hợp pháp; phải áp source revision/sequence và phép xây trạng thái, không dùng quy tắc demo một cách máy móc.

### Bài tập I — Status PENDING vs reference PAID

R11 status PENDING; reference status PAID, amount cả hai đều 450000.

**Yêu cầu:** có thể tự đổi PENDING thành PAID vì amount đã khớp không?

**Lời giải:** **Không.** Status nghiệp vụ khác nhau. Cần xác minh as-of/cutoff, event-time sequence, nguồn reference và correction. Phân loại `STATUS_REFERENCE_MISMATCH`.

### Bài tập J — Đếm trạng thái và đối soát

Dataset gồm 16 raw, 5 AUTO_FIXED, 2 ACCEPT_UNCHANGED, 8 HOLD_BUSINESS_REVIEW và 1 SKIP_IDENTICAL_REPLAY.

**Lời giải:** \(5+2+8+1=\mathbf{16}\). Accepted = **7 deliveries**; 7 distinct orders. Bản SKIP không được cộng doanh thu lần hai. Những HOLD vẫn là phần của raw audit.

### Bài tập K — Đối soát tổng tiền accepted

Các amount của bảy orders accepted: 120000, 150000, 250000, 0, 400000, 500000, 600000 VND.

**Lời giải:** Tổng = **2.020.000 VND**. Không gọi là doanh thu nguồn hoàn chỉnh: còn các HOLD chưa giải quyết và thiếu expected manifest độc lập.

### Bài tập L — Tỷ lệ tự sửa không phải accuracy

Một dashboard báo 5/16 raw được AUTO_FIXED.

**Lời giải:** Auto-fix rate = **31,25%** trên physical deliveries. Nó đo số hành động thay representation theo policy; không là xác suất lỗi, accuracy, hay tỷ lệ nguồn đã được xác minh đầy đủ. Cần audit sample, false acceptance và source-of-truth reconciliation.

### Bài tập M — Reference unavailable và reference not found

Thử tra O016 nhưng reference API timeout. Một lần khác API hoạt động tốt, snapshot final và không có O016.

**Lời giải:** Timeout → **REFERENCE_UNAVAILABLE/ERROR_EVALUATING**, technical retry. Reference hoạt động và thực sự không có key → **REFERENCE_NOT_FOUND**, business HOLD hoặc pending policy. Không gộp hai trường hợp.

### Bài tập N — Chọn người có quyền sửa

Một kỹ sư thấy R10 khác reference, tự sửa raw amount 320000 thành 300000 để “đồng bộ”.

**Lời giải:** Không hợp lệ nếu không có nguồn chứng cứ, quyền nghiệp vụ và audit. Cần source/reference owner xác minh, tạo correction event có version, revalidate và kiểm tra downstream. Người sửa parser không tự động có quyền duyệt settlement amount.

### Bài tập O — Parser nhận quá rộng

Một kỹ sư thay điều kiện grammar thành “xóa mọi ký tự không phải chữ số” để tăng tỷ lệ parse. Các chuỗi `"12-34"`, `"1..200.000"` và `"A50000"` được biến thành số.

**Lời giải:** Đây là **biến đổi mất nghĩa**, không phải parser an toàn. Phải kiểm tra grammar chính xác theo locale/source contract; malformed inputs vẫn FAIL/HOLD. Không lọc bằng regex loại mọi ký tự lạ rồi tuyên bố dữ liệu hợp lệ.

### Bài tập P — Late correction và lịch sử

R16 chưa có reference tại cutoff, sau hai giờ source reference có O016 amount=700000 PAID.

**Lời giải:** Không xóa dấu vết HOLD trước đó. Ghi thời điểm reference hoàn thiện, snapshot/reference version mới, **re-evaluate R16**, publish correction nếu mọi gate PASS, giữ kết quả **as-was-known** và **restated**. Kiểm tra timeliness/SLA và downstream impacts riêng.

### Bài tập Q — SLO và nguy cơ “tự sửa càng nhiều càng tốt”

Một team tăng AUTO_FIXED từ 30% lên 90% nhưng bắt đầu tự thay missing amount bằng giá trị trung vị. KPI nào chứng minh cải thiện thực?

**Lời giải:** Tỷ lệ auto-fix cao **không** chứng minh cải thiện. Phải đo **verified auto-fix precision**, false acceptance, số confirmed amount errors, evidence coverage, unresolved critical HOLD, downstream reconciliation, audit và tác động nghiệp vụ. Nguồn cần sửa missing hoặc cung cấp correction có chứng cứ.

## 22. Golden tests và checklist triển khai

### 22.1. Golden test vectors SQL–Java

| Test | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Trim amount và order key | R01 | AUTO_FIXED |
| Uppercase currency VND | R03 | AUTO_FIXED |
| Approved status alias | R07 canceled | AUTO_FIXED |
| Already canonical | R02 | ACCEPT_UNCHANGED |
| Dotted amount không thuộc grammar | R04 | AMOUNT_FORMAT_NOT_IN_CONTRACT |
| Negative amount | R05 | NEGATIVE_AMOUNT, HOLD |
| Missing amount | R06 | MISSING_AMOUNT, không 0 |
| Currency wrong | R08 USD | UNSUPPORTED_CURRENCY |
| Unknown status | R09 | UNRECOGNIZED_STATUS |
| Amount differs from ledger | R10 | AMOUNT_REFERENCE_MISMATCH |
| Status differs from ledger | R11 | STATUS_REFERENCE_MISMATCH |
| Reference missing | R16 | REFERENCE_NOT_FOUND |
| Identical replay | R13 like R02 | SKIP_IDENTICAL_REPLAY |
| Conflicting replay | R13 amount 151000 | R02 và R13 HOLD_CONFLICT |
| Different events, same final order | Two event IDs on same order | BUSINESS_KEY_CONFLICT |
| Raw count conservation | 16 physical deliveries | 5+2+8+1=16 |
| Accepted count | Accepted subset | 7 distinct orders |
| Accepted amount | Bảy orders | 2.020.000 VND |
| Unavailable reference | Service timeout | ERROR_EVALUATING, no publish |
| No source manifest | Không biết expected universe | Completeness UNKNOWN |
| Invalid source event ID | Missing ID | Không tự publish/skip |
| Raw ID duplicated | Hai physical IDs trùng | Chặn hoặc conflict |
| Long overflow | Amount/sum vượt miền | Không silent wrap |
| Re-run same snapshot | Rule/ref/source version cố định | Cùng decisions/sums |
| Retry publish | Same event/version | No extra side effects |
| Late correction | Authorized revision | Retain previous + restated |
| Out-of-order event | Status PENDING/PAID | Evaluate as-of, không last-arrival-wins |
| Hold is visible | Raw rejected from published | Audit and backlog retain record |
| Unauthorized override | Missing approval | Publication BLOCK |
| Changed alias mapping | New source contract | Golden tests + version |

### 22.2. Checklist sản xuất

- [ ] Đã khai báo **source-specific contract**, business grain, event ID, unit, schema and reference versions.
- [ ] Raw được giữ bất biến, có provenance, checksum/trace và retention thích hợp.
- [ ] Mọi rule có **PASS/FAIL/UNKNOWN/ERROR**, reason và owner.
- [ ] Phân biệt **technical retry**, **business HOLD** và **source conflict**.
- [ ] AUTO_SAFE chỉ dùng phép biến đổi **xác định, không mất nghĩa, được duyệt**, không tự impute giá trị CDE.
- [ ] Không xóa dấu phân nhóm tiền hoặc chuyển locale khi source chưa có grammar được xác minh.
- [ ] Không biến NULL thành 0, số âm thành dương, currency này thành currency khác một cách ngầm định.
- [ ] Approved alias có source/version/effective time và regression tests.
- [ ] Source event ID và business key được kiểm tra **ở đúng grain**.
- [ ] Exact replay không tạo downstream side effect mới.
- [ ] Payload conflicts được HOLD, không dùng last-arrival-wins vô căn cứ.
- [ ] Canonical candidate tách khỏi giá trị đã được publish.
- [ ] Reference có cardinality 1:1, snapshot completeness, validity-as-of và quyền nguồn.
- [ ] Không coi reference timeout là reference not found.
- [ ] Không tự thay giá trị nguồn bằng reference khi accuracy mismatch.
- [ ] All hard gates bao gồm format, domain, cross-field, accuracy, uniqueness và evidence coverage.
- [ ] Bản HOLD giữ raw, reason, rule version, owner, SLA, evidence và lifecycle history.
- [ ] Business correction có approval, source of truth, version và ngày hiệu lực.
- [ ] Publication có transaction/idempotency/outbox và xử lý đồng thời.
- [ ] Correction/replay không xóa lịch sử; giữ **as-was-known** và **restated**.
- [ ] Dashboard đo raw/expected/published/HOLD/replayed/unknown theo mẫu số rõ.
- [ ] Có golden tests SQL–Java, malformed inputs, duplicate/conflict, missing reference và source outage.
- [ ] Có SLO cho false acceptance, resolution latency, critical HOLD và correction propagation.
- [ ] CDE/financial/legal data có policy và permission gate riêng, không lấy auto-fix rate làm lý do bỏ gate.
- [ ] Đối soát sau xử lý theo đủ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## Ghi nhớ

- **Tự sửa an toàn khác với đoán giá trị đúng.** Trim/case/alias chỉ được tự động khi contract cho phép và toàn bộ rule khác PASS; không auto-fix missing amount, dấu âm, currency, status hoặc mismatch chưa có bằng chứng.
- **Raw và candidate phải tách biệt.** Bản gốc bất biến; chỉ `AUTO_FIXED` và `ACCEPT_UNCHANGED` đủ điều kiện publish, còn HOLD/CONFLICT/REPLAY có đường xử lý và audit riêng.
- **Replay giống hệt phải skip side effect; payload xung đột phải HOLD.** Không được xóa chứng cứ hoặc tự chọn bản đến sau nhất.
- **Trong bộ ví dụ:** 16 physical deliveries → **5 AUTO_FIXED, 2 ACCEPT_UNCHANGED, 8 HOLD_BUSINESS_REVIEW, 1 SKIP_IDENTICAL_REPLAY**; bảy orders được chấp nhận có tổng **2.020.000 VND**. Không nhầm số đó với doanh thu đầy đủ của toàn nguồn.
- Hệ thống xử lý dữ liệu lỗi đáng tin cần **source contract, phân loại reason, reference, business verification, idempotent publish, correction version, SLO, giám sát và kiểm soát đủ sáu chiều DATA_QUALITY**.

