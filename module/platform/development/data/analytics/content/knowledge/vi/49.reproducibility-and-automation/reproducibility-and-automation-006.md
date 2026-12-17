# Kiểm tra dữ liệu đầu vào và các giả định quan trọng trước khi chạy

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một phân tích tái lập được phải bắt đầu từ **đầu vào đã xác định và được kiểm tra**, không phải từ việc chạy notebook thành công.
2. Viết **data contract** mô tả nguồn, schema, grain, khóa, đơn vị, timezone, phạm vi thời gian và quy tắc nghiệp vụ.
3. Kiểm tra schema, kiểu dữ liệu, missing values, duplicates, khóa ngoại, domain, range, tính nhất quán và độ đầy đủ của dữ liệu.
4. Phân biệt **lỗi dữ liệu phải dừng**, cảnh báo cần xem xét và giới hạn có thể chấp nhận theo mục tiêu phân tích.
5. Kiểm tra freshness, watermark, late-arriving events, cohort maturity và nguy cơ so sánh các kỳ chưa hoàn chỉnh.
6. Phân biệt data-quality checks với **giả định thống kê/phân tích** như độc lập, randomization, missingness, leakage, seasonality và model assumptions.
7. Viết các kiểm tra đầu vào bằng **Python/pandas** và **base R**, trả về lỗi có thể hành động và tái lập được.
8. Thiết kế pipeline có manifest, version, seed, log, snapshot và tiêu chí fail/warn rõ ràng.
9. Lưu vết cách xử lý lỗi, quarantine và data correction để người khác có thể chạy lại, đối chiếu và giải thích kết quả.
10. Lập checklist trước khi chạy phân tích, kiểm định giả thuyết, thử nghiệm, phân khúc hoặc dự báo.

Bài thuộc chương **Tái lập và tự động hóa** của dịch vụ **DATA_ANALYTICS**. Dịch vụ chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Vì vậy, kiểm tra đầu vào là một phần của phương pháp phân tích: nó xác định **dữ liệu nào đã được dùng, dữ liệu có đáp ứng định nghĩa hay không và những giả định nào còn phải được kiểm chứng**.

> **Nguyên tắc:** Chạy được code không có nghĩa dữ liệu đúng; dữ liệu đúng định dạng cũng không có nghĩa giả định phân tích đã được đáp ứng.

**Dữ liệu trong bài:** Tất cả bảng, timestamp, kết quả và tình huống dưới đây là fixture giả định để học tập. Không có PRACTICE_CONTEXT bổ sung; SPECIAL_NOTE được giao là rỗng. Các tình huống được đánh dấu độc lập, không cộng dồn thành một dataset thực.

## 1. Tại sao phải kiểm tra trước khi chạy?

### 1.1. Một phân tích sai vẫn có thể chạy hoàn hảo

Giả sử một pipeline tính conversion rate:

\[
\mathrm{CR}=\frac{\text{eligible sessions có booking đủ điều kiện}}
{\text{eligible sessions}}.
\]

Notebook chạy không lỗi và trả về CR=31%. Nhưng nếu bảng session bị duplicate 15%, hoặc booking bị join nhiều lần, con số đó có thể sai dù câu lệnh SQL/Python hoàn toàn hợp lệ.

Các lỗi thường gặp:

- **Schema drift:** một cột đổi tên, đổi kiểu hoặc đổi ý nghĩa sau release.
- **Duplicate grain:** một session xuất hiện nhiều dòng nhưng code đếm từng dòng.
- **Join fanout:** một session có nhiều event/booking, join làm nhân bản numerator hoặc denominator.
- **Wrong units:** tiền VND bị hiểu là USD, milliseconds bị hiểu là seconds.
- **Wrong time zone:** event cuối ngày bị chuyển sang tuần khác.
- **Incomplete period:** ngày cuối kỳ chưa được ingest hoặc conversion window chưa đóng.
- **Invalid domain:** status mới xuất hiện nhưng pipeline chỉ biết các status cũ.
- **Silent missingness:** NULL bị thay thành 0, làm metric có vẻ tốt hơn.
- **Selection leakage:** phân loại khách bằng thông tin xảy ra sau outcome.
- **Assumption mismatch:** chạy kiểm định hai mẫu độc lập trong khi cùng user xuất hiện ở cả hai nhóm.

### 1.2. Ba tầng cần kiểm tra riêng

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Input/data quality** | Dữ liệu có đúng cấu trúc, phạm vi và quy tắc đã cam kết? | Unique session ID, timestamp hợp lệ, amount dương |
| **Analysis design** | Cách lấy mẫu, đơn vị phân tích và biến có phù hợp câu hỏi? | Randomization unit, repeated users, denominator, leakage |
| **Method/model assumptions** | Phương pháp thống kê có phù hợp đặc tính dữ liệu? | Independence, residual diagnostics, seasonality, stationarity |

Một kiểm tra schema thành công không chứng minh dữ liệu độc lập. Một kiểm định residual tốt cũng không sửa được lỗi join. Hãy quản lý ba tầng bằng **các gate riêng**, với kết quả và owner rõ ràng.

### 1.3. Trước khi chạy phải biết mình đang định làm gì

Không có một danh sách kiểm tra chung phù hợp mọi bài toán. Cần biết:

1. Câu hỏi kinh doanh và quyết định cần hỗ trợ.
2. Population/đối tượng nghiên cứu.
3. Đơn vị phân tích (session, user, booking, store, ngày, cohort...).
4. Outcome, predictors và thời điểm đo.
5. Kỳ dữ liệu, timezone và cửa sổ quan sát.
6. Phương pháp dự kiến (descriptive, A/B, regression, forecast...).
7. Định nghĩa loại trừ, missingness và dữ liệu được phép dùng.
8. Điều kiện dừng, cảnh báo và cách xử lý ngoại lệ.

Nếu chưa xác định được grain hoặc metric definition, chưa nên tự chọn một phép deduplicate hay thay NULL bằng 0. Đó là quyết định nghiệp vụ cần được làm rõ.

## 2. Viết data contract trước khi viết pipeline

### 2.1. Data contract là gì?

**Data contract** là thỏa thuận có thể kiểm tra giữa bên tạo dữ liệu và bên sử dụng, mô tả:

- Tên bảng/file và mục đích.
- Grain: mỗi dòng đại diện cho điều gì.
- Schema, data types và cột bắt buộc/tùy chọn.
- Primary key, foreign keys và quan hệ.
- Domain hợp lệ, units và timezone.
- Business rules và các trạng thái.
- Thời gian dữ liệu, freshness SLA, watermark và maturity.
- Quy tắc versioning, correction, retention và owner.

Contract không phải tài liệu viết xong rồi để đó. Nó nên được thể hiện trong validation code, tests và log để mỗi lần chạy có thể kiểm tra.

### 2.2. Ví dụ contract cho session và booking

Fixture dùng hai bảng:

**sessions — một dòng cho một session đã được định danh**

| Field | Kiểu | Required? | Ý nghĩa/quy tắc |
| --- | --- | --- | --- |
| session_id | string | Có | Khóa duy nhất của session |
| user_id | string | Có | Người thực hiện session; có thể lặp giữa sessions |
| session_start_utc | timestamp UTC | Có | Thời điểm bắt đầu session |
| channel_at_start | enum/string | Có | Organic hoặc Paid trong fixture |
| eligible | boolean | Có | Session đủ điều kiện vào denominator |
| converting_booking_id | string/NULL | Không | Booking được gắn với session; NULL nếu chưa convert |

**bookings — một dòng cho một booking**

| Field | Kiểu | Required? | Ý nghĩa/quy tắc |
| --- | --- | --- | --- |
| booking_id | string | Có | Khóa duy nhất của booking |
| session_id | string | Có | Session đã tạo booking |
| booking_created_utc | timestamp UTC | Có | Booking time không trước session start |
| amount_vnd | integer/decimal | Có | Giá trị gross tính bằng VND, lớn hơn 0 |
| status | enum/string | Có | confirmed hoặc cancelled trong fixture |
| cancelled_at_utc | timestamp/NULL | Không | Có giá trị khi booking đã hủy |

**Giả định riêng của fixture:** mỗi converting session liên kết tối đa một qualified booking. Đây là simplification để minh họa kiểm tra quan hệ. Trong hệ thống thực có thể có nhiều booking/session; khi đó phải thay contract, grain và công thức aggregation. Không tự áp quy tắc một booking/session cho dữ liệu thật.

### 2.3. Định nghĩa metric đi kèm contract

Trong fixture:

- **Eligible session:** eligible = TRUE.
- **Converting session:** eligible session có converting_booking_id hợp lệ và booking đủ điều kiện theo contract.
- **CR:** unique converting eligible sessions / unique eligible sessions.
- **Booking count:** số booking_id đủ điều kiện, không mặc định bằng số session nếu hệ thống thật cho phép nhiều booking/session.
- **GBV:** tổng amount_vnd của booking thuộc trạng thái và scope đã định; không tự gọi là recognized revenue hoặc profit.

Phải ghi rõ booking status nào được tính, cancellation/refund có làm restate metric không, và attribution window là bao lâu. Nếu thay status policy, tăng version contract và đánh giá tác động lên lịch sử.

### 2.4. Grain quan trọng hơn tên cột

Ví dụ sessions có grain một dòng/session, booking_events có thể nhiều dòng/booking, page_views có thể nhiều dòng/session. Join trực tiếp ba bảng có thể tạo:

| session_id | booking_id | page_view_id |
| --- | --- | --- |
| s-001 | b-001 | pv-01 |
| s-001 | b-001 | pv-02 |
| s-001 | b-001 | pv-03 |

COUNT(*) trả về 3 dù chỉ có một session và một booking. Phải aggregate từng fact về grain phù hợp trước khi join, hoặc dùng COUNT(DISTINCT session_id)/booking_id theo metric contract. DISTINCT không phải phép chữa mọi join sai: nó có thể che duplicate thực hoặc làm mất ý nghĩa của nhiều giao dịch hợp lệ.

## 3. Fixture dữ liệu hợp lệ để thực hành

### 3.1. Sessions

| session_id | user_id | session_start_utc | channel_at_start | eligible | converting_booking_id |
| --- | --- | --- | --- | --- | --- |
| s-001 | u-01 | 2026-11-02 02:00:00 | Organic | TRUE | b-001 |
| s-002 | u-02 | 2026-11-02 02:10:00 | Paid | TRUE | NULL |
| s-003 | u-03 | 2026-11-03 03:00:00 | Paid | TRUE | b-002 |
| s-004 | u-04 | 2026-11-04 01:00:00 | Organic | TRUE | NULL |
| s-005 | u-05 | 2026-11-05 02:00:00 | Paid | TRUE | b-003 |
| s-006 | u-06 | 2026-11-06 02:00:00 | Organic | FALSE | NULL |

### 3.2. Bookings

| booking_id | session_id | booking_created_utc | amount_vnd | status | cancelled_at_utc |
| --- | --- | --- | ---: | --- | --- |
| b-001 | s-001 | 2026-11-02 02:20:00 | 1.200.000 | confirmed | NULL |
| b-002 | s-003 | 2026-11-03 03:30:00 | 850.000 | confirmed | NULL |
| b-003 | s-005 | 2026-11-05 02:25:00 | 2.000.000 | confirmed | NULL |

Các timestamps ở đây là UTC. Ví dụ 2026-11-02 02:00:00 UTC tương ứng 09:00 ngày 02/11/2026 theo Asia/Ho_Chi_Minh (UTC+07). Không được so timestamp UTC với local timestamp như thể chúng cùng timezone.

### 3.3. Phạm vi và maturity giả định

- Reporting window local: **02/11/2026 00:00 đến trước 09/11/2026 00:00**, timezone Asia/Ho_Chi_Minh.
- Conversion window: **7 ngày kể từ session start**.
- Ingestion buffer: **24 giờ** sau khi conversion window đóng.
- Snapshot as-of: **18/11/2026 09:00 UTC+07**.
- Event watermark: **17/11/2026 00:00 UTC+07**.

Với quy tắc này, kỳ đã đủ thời gian theo dõi và buffer theo giả định của fixture. Đây là **maturity policy minh họa**, không phải SLA thật. Trong production phải xác minh watermark của từng nguồn, late events và correction policy trước khi gắn nhãn complete.

### 3.4. Điều có thể kiểm tra từ fixture

- Có 6 sessions, trong đó 5 eligible.
- Có 3 booking records.
- Session IDs và booking IDs không trùng.
- Mọi booking tham chiếu tới session tồn tại.
- Mọi booking khớp converting_booking_id của session.
- Booking time không trước session start và nằm trong cửa sổ 7 ngày.
- Amount là số dương, đơn vị VND.
- Status nằm trong domain cho phép.
- Mỗi converting booking thuộc một eligible session.

Không suy diễn rằng sáu dòng này là mẫu đại diện của khách hàng thật. Fixture chỉ giúp minh họa kiểm tra cấu trúc và quy tắc.

## 4. Các lớp kiểm tra dữ liệu đầu vào

### 4.1. File, nguồn và schema

Trước khi đọc toàn bộ dữ liệu, kiểm tra:

- File/path tồn tại và người chạy có quyền đọc.
- Định dạng thực tế khớp khai báo (CSV, Parquet, JSON, database extract).
- Encoding, delimiter, quote/escape và header đúng.
- Cột bắt buộc tồn tại; không thiếu hoặc thừa cột ngoài policy.
- Tên cột không trùng, không có khoảng trắng/ký tự lạ gây mapping sai.
- Data type parse được; không âm thầm ép chuỗi lỗi thành missing.
- Schema version và source version nằm trong danh sách chấp nhận.

**Không tự động bỏ cột mới** nếu cột đó có thể chứa thông tin nghiệp vụ quan trọng. Có thể cho phép extra columns ở tầng ingest, nhưng cần log schema drift và xác định chúng có ảnh hưởng analysis contract không.

### 4.2. Completeness và missingness

Phân biệt:

- **Required field missing:** thiếu session_id hoặc event timestamp thường là lỗi nghiêm trọng.
- **Optional field missing:** cancelled_at có thể NULL khi booking chưa hủy.
- **Not applicable:** field không áp dụng theo business state.
- **Not yet observed:** outcome chưa đến thời điểm mature.
- **Unknown:** nguồn không biết giá trị; không đồng nghĩa với zero hoặc false.

Không chỉ tính tổng số NULL. Hãy tính missingness theo kỳ, nguồn, channel, device, status và phiên bản. Tỷ lệ thiếu 1% toàn bảng có thể tập trung 100% ở một market hoặc treatment arm.

### 4.3. Uniqueness và grain

Kiểm tra:

- Primary key không NULL và unique.
- Composite key đúng grain (ví dụ user_id + event_time + event_type nếu contract quy định).
- Có dòng trùng hoàn toàn hay chỉ cùng business key nhưng khác attributes?
- Duplicate do replay/idempotency hay do hai giao dịch thực sự?
- Có thể deduplicate theo event_id và source version không?

**Không drop_duplicates() mặc định.** Trước khi loại bản ghi, cần biết duplicate definition, canonical record rule, audit trail và tác động lên metric.

### 4.4. Referential integrity và join cardinality

Với bookings:

- Mọi booking.session_id phải tồn tại trong sessions.
- Mọi converting_booking_id ở sessions phải trỏ tới booking có thật.
- Booking và session phải cùng cặp ID.
- Cardinality phải khớp contract: one-to-one trong fixture, có thể one-to-many trong hệ thống khác.
- Orphan rate cần báo cả count và tỷ lệ.

Một foreign key không khớp có thể do late-arriving parent, retention, source mismatch hoặc lỗi ID. Đừng tự xóa orphan; quarantine và xác định nguyên nhân.

### 4.5. Domain, range và business invariants

| Field | Check | Vì sao |
| --- | --- | --- |
| eligible | Boolean, không phải chuỗi "yes"/"no" chưa chuẩn hóa | Denominator đúng |
| channel_at_start | Organic/Paid/Unknown theo contract | Không làm mất nhóm mới |
| amount_vnd | Số dương, đúng đơn vị | Không lẫn currency/scale |
| status | Domain có version | Status mới cần policy |
| booking_created_utc | Không trước session start | Kiểm tra thứ tự sự kiện |
| cancelled_at_utc | Có nếu status=cancelled | State consistency |
| conversion link | Booking thuộc đúng session | Không gán nhầm conversion |

Business invariants có thể gồm:

\[
0\leq\mathrm{converting\ sessions}\leq\mathrm{eligible\ sessions}
\]

\[
\mathrm{CR}=\frac{\mathrm{unique\ converting\ sessions}}
{\mathrm{unique\ eligible\ sessions}}.
\]

Nếu metric tính trên cùng population và grain, CR không nên vượt 100%. Nếu kết quả vượt, hãy kiểm tra join, numerator/denominator hoặc contract; không clamp về 100% để che lỗi.

### 4.6. Timestamp, timezone và thứ tự sự kiện

Kiểm tra:

- Timestamp parse được và có timezone rõ.
- Quy tắc daylight saving nếu thị trường có DST.
- Reporting timezone và week-start policy nhất quán.
- Booking không xảy ra trước session start (trừ trường hợp định nghĩa event khác).
- Cancellation không trước booking creation.
- Event ordering và late arrivals có policy.
- Timestamp sentinel (1970, 9999), tương lai bất thường hoặc epoch sai đơn vị được phát hiện.

Không so sánh string timestamp theo lexical order nếu format/timezone không đồng nhất. Chuẩn hóa về UTC để lưu/truy vấn, rồi chuyển sang business timezone khi gán reporting period.

### 4.7. Freshness, coverage và maturity

Ba khái niệm khác nhau:

- **Freshness:** dữ liệu mới đến đâu (ví dụ watermark cách hiện tại 2 giờ).
- **Coverage/completeness:** nguồn đã gửi đủ partitions, ngày và records cần thiết chưa?
- **Maturity:** outcome đã có đủ thời gian để quan sát chưa (ví dụ cancellation trong 7 ngày).

Một bảng có thể fresh nhưng thiếu một partition; coverage đủ nhưng conversion window chưa mature; mature nhưng ingestion bị chậm. Dashboard/pipeline phải hiển thị ba trạng thái riêng.

### 4.8. Distribution và drift

So sánh với baseline đã được phê duyệt:

- Row count, unique users, sessions/ngày.
- Channel/device/market proportions.
- Missingness rates.
- Min/max, quantiles và zero rates.
- Categorical domain frequencies.
- Amount/value distributions.
- Event delay, retry và duplicate rates.

Một distribution đổi không nhất thiết là lỗi: campaign hoặc mùa vụ có thể làm mix thay đổi thật. Drift là **tín hiệu cần điều tra**, không tự động chứng minh data corruption hoặc business anomaly.

## 5. Quy tắc pass, warn, fail và quarantine

### 5.1. Chọn severity theo tác động

| Mức | Ý nghĩa | Ví dụ | Hành động |
| --- | --- | --- | --- |
| **PASS** | Tất cả hard checks đạt | Key unique, schema đúng | Cho phép bước tiếp |
| **WARN** | Có thay đổi/ngoại lệ nhưng có thể tiếp tục theo policy | Channel Unknown tăng nhẹ | Log, notify owner, giới hạn diễn giải |
| **FAIL** | Không thể tin cậy metric hoặc method | Denominator thiếu partition, key duplicate ngoài policy | Dừng pipeline, không publish |
| **QUARANTINE** | Một phần record không hợp lệ, phần còn lại có thể xử lý theo policy | Một số dòng timestamp lỗi | Cách ly, đếm và lưu nguyên nhân; không lặng lẽ drop |

Không có ngưỡng cảnh báo phổ quát. Ví dụ missingness 2% có thể chấp nhận với field phụ, nhưng không chấp nhận với outcome chính nếu thiếu tập trung ở treatment. Threshold cần được chốt theo metric, risk và quyết định.

### 5.2. Hard fail hay warn?

**Thường phải fail:**

- Thiếu key hoặc duplicate primary key không giải thích được.
- Thiếu partition bắt buộc hoặc watermark chưa đạt maturity gate.
- Sai schema/units làm metric không thể diễn giải.
- Foreign key mismatch vượt policy.
- Timestamp sai timezone khiến period assignment không đáng tin.
- Outcome hoặc denominator chính bị missing không có xử lý hợp lệ.

**Có thể warn:**

- Cột không dùng trong phân tích xuất hiện thêm.
- Unknown channel tăng nhưng vẫn được giữ thành nhóm riêng.
- Distribution thay đổi có thể là hành vi thật, cần review.
- Một field optional thiếu ở một số trạng thái hợp lệ.
- Có late events nhưng nằm trong SLA và snapshot được gắn provisional.

Quyết định severity phải theo **contract và risk**; không dùng ví dụ này như luật cứng cho mọi dự án.

### 5.3. Quarantine không phải xóa dữ liệu

Một quy trình tốt lưu:

- Record ID/source file/partition.
- Lỗi cụ thể và validation rule ID.
- Thời điểm phát hiện và pipeline run ID.
- Raw value (theo quyền truy cập và retention policy).
- Cách xử lý/owner/tình trạng sửa.
- Số record hợp lệ và bị quarantine trước/sau.

Nếu loại 200 dòng lỗi, báo cáo cần nêu 200 dòng là bao nhiêu phần trăm, thuộc nguồn/segment nào và liệu exclusion có thể bias kết quả hay không. Nếu lỗi có tính hệ thống, phần còn lại cũng có thể không đáng tin.

### 5.4. Fail fast nhưng lưu diagnostics

Khi một hard gate thất bại:

1. Ghi rõ run_id, source, rule và số dòng ảnh hưởng.
2. Không chạy downstream model/report trên dữ liệu không đạt.
3. Giữ snapshot đầu vào bất biến nếu policy cho phép.
4. Tạo issue/notify owner theo quy trình.
5. Sửa upstream hoặc thay đổi contract có version.
6. Chạy lại từ cùng snapshot hoặc snapshot mới có manifest mới.

Fail fast không có nghĩa dừng ở lỗi đầu tiên mà không cung cấp thông tin. Có thể thu thập nhiều diagnostics độc lập trong cùng một preflight rồi dừng trước bước phân tích.

## 6. Kiểm tra các giả định trước phương pháp phân tích

### 6.1. Descriptive analysis

Kiểm tra:

- Population và period có đúng câu hỏi?
- Denominator có cùng eligibility và grain?
- Dữ liệu có complete/mature?
- Missing và Unknown được xử lý ra sao?
- Có duplicate, weighting hoặc sampling design không?
- Comparisons có seasonality hoặc composition shifts?

Không nhất thiết cần giả định normality để tính mean/count/rate mô tả. Đừng chạy normality test theo thói quen nếu nó không liên quan estimand.

### 6.2. Hypothesis testing

Trước khi chạy:

- Xác định estimand, null/alternative và direction.
- Đơn vị lấy mẫu/phân tích có độc lập không?
- Có repeated measures, cluster hoặc paired observations?
- Outcome continuous, binary, count hay time-to-event?
- Distribution, variance và outliers có phù hợp test?
- Có nhiều comparisons/peeking không?
- Missing outcomes có liên quan treatment/response?
- Sample size/power có đủ cho effect cần phát hiện?

Welch two-sample t-test không yêu cầu equal variances như pooled t-test; paired test cần cặp được xác định đúng. Với binary outcome, có thể dùng two-proportion methods/logistic model, nhưng phải cân nhắc clustering và design.

### 6.3. A/B testing

Preflight riêng cho experiment:

1. Assignment log tồn tại, user/unit randomization đúng.
2. Sample Ratio Mismatch (SRM) không bị bỏ qua.
3. Exposure/eligibility được định nghĩa trước và ghi nhận.
4. Control/treatment contamination và cross-device identity được đánh giá.
5. Outcome window và cohort maturity giống nhau.
6. Primary metric, guardrails và stopping rule đã chốt.
7. Attrition, missing events và repeated assignment được kiểm tra.
8. Analysis ưu tiên ITT; mọi per-protocol/treated analysis nêu assumptions.

SRM có thể do randomization bug, logging loss hoặc eligibility mismatch; không chỉ là một p-value để bỏ qua.

### 6.4. Regression và predictive modeling

Kiểm tra:

- Outcome/predictors đúng type và thời điểm.
- Không có target leakage hoặc post-outcome features.
- Missingness/outliers và encoding có policy.
- Multicollinearity, functional form, influential observations.
- Residual patterns/heteroskedasticity/autocorrelation theo model.
- Train/validation split phản ánh cách model được dùng.
- Với time series, split theo thời gian; không shuffle tương lai vào train.
- Baseline model, metric đánh giá và calibration được định trước.

Không chỉ kiểm tra dữ liệu train. Validation/test phải cùng schema nhưng không được dùng để tune quá mức nếu muốn báo unbiased performance.

### 6.5. Forecasting và time series

Trước khi fit:

- Frequency/timezone và calendar alignment nhất quán.
- Missing periods được xác định; không tự fill zero.
- Duplicate timestamps được giải thích.
- Có trend, seasonality, structural breaks hoặc event effects?
- Forecast origin và horizon rõ.
- Exogenous variables có sẵn tại thời điểm forecast không?
- Backtest dùng rolling/expanding origin phù hợp.
- Prediction intervals và forecast error được theo dõi.

**Stationarity không phải gate duy nhất cho mọi mô hình**; lựa chọn transformation/model tùy phương pháp. Điều quan trọng là kiểm tra giả định của model cụ thể và tránh leakage thời gian.

### 6.6. Segmentation và clustering

Kiểm tra:

- Features có đo trước thời điểm segmentation/decision không?
- Units có cùng scale/meaning?
- Missingness và outliers ảnh hưởng distance ra sao?
- Có duplicate user/session làm nhóm bị overweight?
- Segment stability theo kỳ và sample size?
- Nhãn segment có diễn giải được và có thể hành động?
- Có vô tình sử dụng sensitive attributes hoặc proxy không phù hợp?

Clustering tìm cấu trúc trong dữ liệu, không chứng minh mỗi cluster là một nhóm khách hàng tự nhiên, ổn định hoặc có causal response khác nhau.

## 7. Thực hành Python: đọc, kiểm tra và dừng đúng lúc

Các ví dụ dùng **Python 3, pandas và NumPy**. Dữ liệu được tạo ngay trong bài, không cần file bên ngoài. Chạy lần lượt trong cùng một session Python. Đây là mã minh họa; quy trình soạn bài không thực thi mã.

### 7.1. Tạo DataFrames

~~~python
import pandas as pd
import numpy as np

sessions = pd.DataFrame([
    ("s-001", "u-01", "2026-11-02 02:00:00", "Organic", True, "b-001"),
    ("s-002", "u-02", "2026-11-02 02:10:00", "Paid", True, None),
    ("s-003", "u-03", "2026-11-03 03:00:00", "Paid", True, "b-002"),
    ("s-004", "u-04", "2026-11-04 01:00:00", "Organic", True, None),
    ("s-005", "u-05", "2026-11-05 02:00:00", "Paid", True, "b-003"),
    ("s-006", "u-06", "2026-11-06 02:00:00", "Organic", False, None),
], columns=[
    "session_id", "user_id", "session_start_utc",
    "channel_at_start", "eligible", "converting_booking_id"
])

bookings = pd.DataFrame([
    ("b-001", "s-001", "2026-11-02 02:20:00", 1200000, "confirmed", None),
    ("b-002", "s-003", "2026-11-03 03:30:00", 850000, "confirmed", None),
    ("b-003", "s-005", "2026-11-05 02:25:00", 2000000, "confirmed", None),
], columns=[
    "booking_id", "session_id", "booking_created_utc",
    "amount_vnd", "status", "cancelled_at_utc"
])

sessions["session_start_utc"] = pd.to_datetime(
    sessions["session_start_utc"], utc=True, errors="raise"
)
bookings["booking_created_utc"] = pd.to_datetime(
    bookings["booking_created_utc"], utc=True, errors="raise"
)
bookings["cancelled_at_utc"] = pd.to_datetime(
    bookings["cancelled_at_utc"], utc=True, errors="raise"
)

print(sessions.dtypes)
print(bookings.dtypes)
~~~

### 7.2. Kiểm tra schema, required fields và primary keys

~~~python
def require(condition, message):
    if not bool(condition):
        raise ValueError(message)

session_required = [
    "session_id", "user_id", "session_start_utc",
    "channel_at_start", "eligible"
]
booking_required = [
    "booking_id", "session_id", "booking_created_utc",
    "amount_vnd", "status"
]

require(
    set(session_required).issubset(sessions.columns),
    "sessions: missing required columns"
)
require(
    set(booking_required).issubset(bookings.columns),
    "bookings: missing required columns"
)
require(
    not sessions[session_required].isna().any().any(),
    "sessions: null in required fields"
)
require(
    not bookings[booking_required].isna().any().any(),
    "bookings: null in required fields"
)
require(
    sessions["session_id"].is_unique,
    "sessions: session_id is not unique"
)
require(
    bookings["booking_id"].is_unique,
    "bookings: booking_id is not unique"
)
require(
    bookings["session_id"].is_unique,
    "fixture contract: more than one booking per session"
)
require(
    sessions["converting_booking_id"].dropna().is_unique,
    "one booking ID is linked from multiple sessions"
)
require(
    pd.api.types.is_bool_dtype(sessions["eligible"]),
    "sessions: eligible must be boolean"
)
require(
    pd.api.types.is_numeric_dtype(bookings["amount_vnd"]),
    "bookings: amount_vnd must be numeric"
)
print("Schema, required fields and key checks: PASS")
~~~

**Lưu ý:** bookings.session_id chỉ unique vì fixture giả định tối đa một booking/session. Nếu contract thật cho phép nhiều booking/session, bỏ kiểm tra này và thay bằng cardinality đúng; không được sửa code chỉ để làm dữ liệu thật “pass”.

### 7.3. Domain, range và business rules

~~~python
allowed_channels = {"Organic", "Paid"}
allowed_statuses = {"confirmed", "cancelled"}

require(
    set(sessions["channel_at_start"].unique()).issubset(allowed_channels),
    "sessions: unknown channel; review taxonomy"
)
require(
    set(bookings["status"].unique()).issubset(allowed_statuses),
    "bookings: unknown status; review status contract"
)
require(
    bookings["amount_vnd"].gt(0).all(),
    "bookings: amount_vnd must be positive"
)
require(
    bookings["cancelled_at_utc"].notna().eq(
        bookings["status"].eq("cancelled")
    ).all(),
    "bookings: status and cancelled_at_utc disagree"
)
require(
    sessions["eligible"].isin([True, False]).all(),
    "sessions: invalid eligibility values"
)
require(
    sessions.loc[
        sessions["converting_booking_id"].notna(), "eligible"
    ].all(),
    "ineligible session is linked to a converting booking"
)
print("Domain, range and business rules: PASS")
~~~

### 7.4. Referential integrity và join cardinality

~~~python
session_ids = set(sessions["session_id"])
booking_ids = set(bookings["booking_id"])
linked_booking_ids = set(
    sessions["converting_booking_id"].dropna()
)

require(
    set(bookings["session_id"]).issubset(session_ids),
    "bookings: orphan session_id"
)
require(
    linked_booking_ids == booking_ids,
    "session conversion links and booking IDs do not reconcile"
)
require(
    sessions["converting_booking_id"].dropna().is_unique,
    "one booking ID is linked from multiple sessions"
)

joined = bookings.merge(
    sessions[[
        "session_id", "user_id", "session_start_utc",
        "eligible", "converting_booking_id"
    ]],
    on="session_id",
    how="left",
    validate="one_to_one",
    indicator=True
)
require(
    joined["_merge"].eq("both").all(),
    "booking join contains unmatched sessions"
)
require(
    joined["booking_id"].eq(
        joined["converting_booking_id"]
    ).all(),
    "booking does not match session conversion link"
)
require(
    joined["eligible"].all(),
    "booking is linked to an ineligible session"
)
print("Referential integrity and one-to-one join: PASS")
~~~

Tham số validate="one_to_one" khiến pandas dừng nếu cardinality vi phạm fixture contract. Với production one-to-many, cần aggregate hoặc chọn join type có chủ đích; đừng bỏ validate để query chạy qua.

### 7.5. Kiểm tra event order và conversion window

~~~python
require(
    joined["booking_created_utc"].ge(
        joined["session_start_utc"]
    ).all(),
    "booking timestamp precedes session start"
)
require(
    joined["booking_created_utc"].le(
        joined["session_start_utc"] + pd.Timedelta(days=7)
    ).all(),
    "booking falls outside the 7-day conversion window"
)
require(
    bookings["amount_vnd"].notna().all(),
    "booking amount is missing"
)
print("Event order and conversion window: PASS")
~~~

### 7.6. Kiểm tra reporting period và maturity gate

~~~python
period_start_local = pd.Timestamp(
    "2026-11-02 00:00:00", tz="Asia/Ho_Chi_Minh"
)
period_end_local = pd.Timestamp(
    "2026-11-09 00:00:00", tz="Asia/Ho_Chi_Minh"
)
period_start_utc = period_start_local.tz_convert("UTC")
period_end_utc = period_end_local.tz_convert("UTC")

require(
    sessions["session_start_utc"].ge(period_start_utc).all(),
    "session before reporting window"
)
require(
    sessions["session_start_utc"].lt(period_end_utc).all(),
    "session outside reporting window"
)

conversion_days = 7
ingestion_buffer = pd.Timedelta(hours=24)
required_watermark_utc = (
    period_end_utc
    + pd.Timedelta(days=conversion_days)
    + ingestion_buffer
)
watermark_utc = pd.Timestamp(
    "2026-11-17 00:00:00", tz="Asia/Ho_Chi_Minh"
).tz_convert("UTC")
as_of_utc = pd.Timestamp(
    "2026-11-18 09:00:00", tz="Asia/Ho_Chi_Minh"
).tz_convert("UTC")

require(
    watermark_utc >= required_watermark_utc,
    "conversion cohort is not mature"
)
require(
    as_of_utc >= watermark_utc,
    "as_of precedes source watermark"
)
print({
    "period_start_utc": period_start_utc,
    "period_end_utc_exclusive": period_end_utc,
    "required_watermark_utc": required_watermark_utc,
    "observed_watermark_utc": watermark_utc,
    "as_of_utc": as_of_utc,
    "maturity": "PASS",
})
~~~

**Maturity caveat:** Công thức dùng period end + 7 ngày + 24 giờ là gate đơn giản, bảo thủ cho fixture. Pipeline thật nên tính theo từng cohort/session, late-event SLA, source watermark và outcome lifecycle; một watermark tổng không bảo đảm mọi partition đều đầy đủ.

### 7.7. Kiểm tra completeness và đối soát trước khi tính metric

~~~python
eligible_sessions = sessions.loc[sessions["eligible"]].copy()
converting_sessions = eligible_sessions.loc[
    eligible_sessions["converting_booking_id"].notna()
].copy()

cr = len(converting_sessions) / len(eligible_sessions)
booking_count = bookings["booking_id"].nunique()
gbv_vnd = bookings.loc[
    bookings["status"].eq("confirmed"), "amount_vnd"
].sum()

require(len(eligible_sessions) == 5, "fixture eligible session count changed")
require(len(converting_sessions) == 3, "fixture converting session count changed")
require(booking_count == 3, "fixture booking count does not reconcile")
require(np.isclose(cr, 3/5), "fixture CR does not reconcile")
require(gbv_vnd == 4_050_000, "fixture confirmed GBV does not reconcile")
print({
    "eligible_sessions": len(eligible_sessions),
    "converting_sessions": len(converting_sessions),
    "conversion_rate": cr,
    "qualified_bookings": booking_count,
    "confirmed_GBV_VND": int(gbv_vnd),
})
~~~

Đây là đối soát fixture nhỏ, không phải production completeness check. Với production, phải có expected partition/calendar, control totals từ source of truth, row-count thresholds và quy tắc late data.

## 8. Thiết kế validation có thể tự động hóa

### 8.1. Validation function nên có kết quả có cấu trúc

Một hàm kiểm tra nên trả:

- **rule_id:** tên quy tắc ổn định.
- **severity:** PASS/WARN/FAIL/QUARANTINE.
- **table/field:** nơi phát hiện.
- **observed:** giá trị/count/tỷ lệ thực tế.
- **expected:** điều kiện trong contract.
- **message:** mô tả dễ hiểu.
- **run_id/source_version:** lần chạy và nguồn.
- **action/owner:** bước cần thực hiện.

Không chỉ trả True/False hoặc in “data okay”. Người vận hành cần biết lỗi ở đâu, mức ảnh hưởng và phải làm gì.

### 8.2. Kiểm tra tất cả lỗi độc lập trước khi dừng

~~~python
def collect_key_issues(frame, table_name, key):
    issues = []
    if key not in frame.columns:
        return [{
            "rule_id": "SCHEMA_KEY_MISSING",
            "severity": "FAIL",
            "table": table_name,
            "field": key,
            "observed": None,
            "expected": "column exists",
        }]

    null_count = int(frame[key].isna().sum())
    duplicate_count = int(frame[key].duplicated(keep=False).sum())
    if null_count:
        issues.append({
            "rule_id": "PRIMARY_KEY_NULL",
            "severity": "FAIL",
            "table": table_name,
            "field": key,
            "observed": null_count,
            "expected": 0,
        })
    if duplicate_count:
        issues.append({
            "rule_id": "PRIMARY_KEY_DUPLICATE",
            "severity": "FAIL",
            "table": table_name,
            "field": key,
            "observed": duplicate_count,
            "expected": 0,
        })
    return issues

issues = []
issues += collect_key_issues(sessions, "sessions", "session_id")
issues += collect_key_issues(bookings, "bookings", "booking_id")
assert len(issues) == 0

# Deliberately create a bad copy to see the validator report a duplicate.
bad_sessions = pd.concat(
    [sessions, sessions.iloc[[0]]],
    ignore_index=True
)
bad_issues = collect_key_issues(
    bad_sessions, "sessions", "session_id"
)
assert any(
    item["rule_id"] == "PRIMARY_KEY_DUPLICATE"
    for item in bad_issues
)
print("Valid fixture:", issues)
print("Deliberately invalid fixture:", bad_issues)
~~~

Trong production, có thể dùng schema/validation libraries hoặc data observability platform, nhưng nguyên tắc vẫn là **contract rõ, rule có ID, diagnostics có thể lưu và policy có thể audit**. Không nên giấu lỗi trong log không có run ID.

### 8.3. Tách lỗi khỏi cảnh báo

Ví dụ:

~~~python
def summarize_validation(issues):
    counts = {
        "FAIL": 0,
        "WARN": 0,
        "QUARANTINE": 0,
    }
    for issue in issues:
        severity = issue["severity"]
        if severity in counts:
            counts[severity] += 1
    if counts["FAIL"] > 0:
        status = "BLOCKED"
    elif counts["QUARANTINE"] > 0:
        status = "REVIEW_QUARANTINE"
    elif counts["WARN"] > 0:
        status = "PASS_WITH_WARNINGS"
    else:
        status = "PASS"
    return {"status": status, "counts": counts}

assert summarize_validation([])["status"] == "PASS"
assert summarize_validation([
    {"severity": "WARN"}
])["status"] == "PASS_WITH_WARNINGS"
assert summarize_validation([
    {"severity": "FAIL"}
])["status"] == "BLOCKED"
print(summarize_validation(bad_issues))
~~~

Một hệ thống có thể định nghĩa QUARANTINE là không publish toàn bộ nếu tỷ lệ record cách ly vượt ngưỡng; nếu không, chỉ tiếp tục phần hợp lệ khi **estimand và selection bias** vẫn chấp nhận được. Quy tắc phải được định trước, không chọn sau khi nhìn kết quả.

### 8.4. Không dùng assert làm production gate duy nhất

Trong ví dụ học tập, assert giúp người học đối soát nhanh. Tuy nhiên Python có thể chạy với optimization flag khiến assert bị loại bỏ. Production nên dùng:

- Explicit validation function và raise exception.
- Framework test/validation chạy trong CI hoặc orchestration.
- Exit code khác 0 khi hard gate thất bại.
- Alert có rule ID và owner.
- Log kết quả và lưu artifact/report.

**Không bắt pipeline tiếp tục chỉ vì người viết notebook đã chạy qua một cell.**

## 9. Thực hành base R: kiểm tra cùng contract

Phần này dùng **base R**, không cần package ngoài. Timestamp được lưu UTC để so sánh; reporting window được khai báo theo Asia/Ho_Chi_Minh.

### 9.1. Tạo fixture

~~~r
sessions <- data.frame(
  session_id=c("s-001","s-002","s-003","s-004","s-005","s-006"),
  user_id=c("u-01","u-02","u-03","u-04","u-05","u-06"),
  session_start_utc=c(
    "2026-11-02 02:00:00",
    "2026-11-02 02:10:00",
    "2026-11-03 03:00:00",
    "2026-11-04 01:00:00",
    "2026-11-05 02:00:00",
    "2026-11-06 02:00:00"
  ),
  channel_at_start=c(
    "Organic","Paid","Paid","Organic","Paid","Organic"
  ),
  eligible=c(TRUE,TRUE,TRUE,TRUE,TRUE,FALSE),
  converting_booking_id=c(
    "b-001",NA,"b-002",NA,"b-003",NA
  ),
  stringsAsFactors=FALSE
)

bookings <- data.frame(
  booking_id=c("b-001","b-002","b-003"),
  session_id=c("s-001","s-003","s-005"),
  booking_created_utc=c(
    "2026-11-02 02:20:00",
    "2026-11-03 03:30:00",
    "2026-11-05 02:25:00"
  ),
  amount_vnd=c(1200000,850000,2000000),
  status=c("confirmed","confirmed","confirmed"),
  cancelled_at_utc=as.POSIXct(
    rep(NA_real_,3), origin="1970-01-01", tz="UTC"
  ),
  stringsAsFactors=FALSE
)

sessions$session_start_utc <- as.POSIXct(
  sessions$session_start_utc,
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
bookings$booking_created_utc <- as.POSIXct(
  bookings$booking_created_utc,
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)

stopifnot(
  nrow(sessions)==6L,
  nrow(bookings)==3L,
  !anyNA(sessions[,c(
    "session_id","user_id","session_start_utc",
    "channel_at_start","eligible"
  )]),
  !anyNA(bookings[,c(
    "booking_id","session_id","booking_created_utc",
    "amount_vnd","status"
  )]),
  !anyDuplicated(sessions$session_id),
  !anyDuplicated(bookings$booking_id),
  all(sessions$eligible %in% c(TRUE,FALSE))
)
print(sessions)
print(bookings)
~~~

### 9.2. Domain, keys và referential integrity

~~~r
allowed_channels <- c("Organic","Paid")
allowed_statuses <- c("confirmed","cancelled")

stopifnot(
  all(sessions$channel_at_start %in% allowed_channels),
  all(bookings$status %in% allowed_statuses),
  all(bookings$amount_vnd>0),
  all(sessions$eligible[
    !is.na(sessions$converting_booking_id)
  ])
)

stopifnot(
  all(bookings$session_id %in% sessions$session_id),
  !anyDuplicated(bookings$session_id)
)

idx <- match(bookings$session_id,sessions$session_id)
stopifnot(
  !anyNA(idx),
  all(bookings$booking_id==
      sessions$converting_booking_id[idx])
)
stopifnot(
  setequal(
    na.omit(sessions$converting_booking_id),
    bookings$booking_id
  ),
  !anyDuplicated(na.omit(sessions$converting_booking_id))
)
stopifnot(
  all(
    is.na(bookings$cancelled_at_utc) ==
    (bookings$status!="cancelled")
  )
)
cat("Keys, domains and references: PASS\n")
~~~

### 9.3. Event order, conversion window và reporting period

~~~r
session_time <- sessions$session_start_utc[idx]
stopifnot(
  all(bookings$booking_created_utc>=session_time),
  all(bookings$booking_created_utc<=session_time+7*24*60*60)
)

period_start <- as.POSIXct(
  "2026-11-02 00:00:00",
  format="%Y-%m-%d %H:%M:%S",
  tz="Asia/Ho_Chi_Minh"
)
period_end <- as.POSIXct(
  "2026-11-09 00:00:00",
  format="%Y-%m-%d %H:%M:%S",
  tz="Asia/Ho_Chi_Minh"
)
stopifnot(
  all(sessions$session_start_utc>=period_start),
  all(sessions$session_start_utc<period_end)
)

required_watermark <- period_end+8*24*60*60
observed_watermark <- as.POSIXct(
  "2026-11-17 00:00:00",
  format="%Y-%m-%d %H:%M:%S",
  tz="Asia/Ho_Chi_Minh"
)
as_of <- as.POSIXct(
  "2026-11-18 09:00:00",
  format="%Y-%m-%d %H:%M:%S",
  tz="Asia/Ho_Chi_Minh"
)
stopifnot(
  observed_watermark>=required_watermark,
  as_of>=observed_watermark
)
cat("Timestamps, period and maturity: PASS\n")
~~~

### 9.4. Đối soát metric trước khi phân tích

~~~r
eligible_sessions <- sessions[sessions$eligible, ]
converting_sessions <- eligible_sessions[
  !is.na(eligible_sessions$converting_booking_id), ]

cr <- nrow(converting_sessions)/nrow(eligible_sessions)
booking_count <- length(unique(bookings$booking_id))
gbv_vnd <- sum(
  bookings$amount_vnd[bookings$status=="confirmed"]
)

stopifnot(
  nrow(eligible_sessions)==5L,
  nrow(converting_sessions)==3L,
  booking_count==3L,
  abs(cr-.6)<1e-12,
  gbv_vnd==4050000
)
print(c(
  eligible_sessions=nrow(eligible_sessions),
  converting_sessions=nrow(converting_sessions),
  CR=cr,
  booking_count=booking_count,
  confirmed_GBV_VND=gbv_vnd
))
~~~

### 9.5. Phát hiện duplicate thay vì tự xóa

~~~r
bad_sessions <- rbind(sessions,sessions[1, ])
duplicate_ids <- unique(
  bad_sessions$session_id[
    duplicated(bad_sessions$session_id) |
    duplicated(bad_sessions$session_id, fromLast=TRUE)
  ]
)
stopifnot(
  length(duplicate_ids)==1L,
  duplicate_ids=="s-001"
)
cat("Quarantine candidates:",duplicate_ids,"\n")
~~~

Trong R production, nên tạo một bảng diagnostics có rule ID, record key và reason; không chỉ in ra console. Dữ liệu gốc cần được giữ để audit và sửa upstream.

## 10. Làm cho lần chạy có thể tái lập

### 10.1. Reproducibility cần những gì?

Một người khác cần có đủ thông tin để tái tạo kết quả:

1. **Input snapshot:** file/table/partition cụ thể, snapshot time và checksum khi phù hợp.
2. **Data contract:** schema version, grain, business rules, units, timezone.
3. **Code version:** commit/release/tag hoặc version của script/notebook.
4. **Environment:** Python/R, packages, system libraries, database engine.
5. **Configuration:** reporting window, filters, thresholds, metric versions.
6. **Randomness:** random seed và randomization metadata nếu có.
7. **External dependencies:** API response, FX rate, calendar hoặc lookup table được snapshot.
8. **Execution metadata:** run ID, start/end, operator/service account, exit status.
9. **Outputs:** validated datasets, metrics, figures, logs và report.
10. **Correction history:** record nào được restate, tại sao và từ phiên bản nào.

Chỉ lưu notebook là chưa đủ nếu notebook đọc bảng live có thể thay đổi, dùng package không pin version hoặc gọi API trả dữ liệu khác mỗi lần.

### 10.2. Manifest cho một lần chạy

Một manifest tối thiểu có thể chứa:

| Field | Ví dụ/ý nghĩa |
| --- | --- |
| run_id | ID duy nhất của lần chạy |
| input_snapshot | Tên/version snapshot, không chỉ tên bảng live |
| input_checksum | SHA-256 của file extract nếu có file |
| source_watermark | Event time đã được xử lý đến đâu |
| schema_version | Phiên bản contract |
| metric_version | Định nghĩa KPI |
| code_version | Commit/tag của source |
| config | Kỳ, timezone, filters, thresholds |
| runtime | Python/R và package versions |
| random_seed | Seed cho sampling/model stochastic |
| started_at/finished_at | Timestamp có timezone |
| validation_status | PASS/WARN/FAIL |
| output_locations | Artifact IDs/paths |

### 10.3. Tạo manifest trong Python

~~~python
import json
import platform
import random
import hashlib
import numpy as np
import pandas as pd
from datetime import datetime, timezone

SEED = 20261118
random.seed(SEED)
np.random.seed(SEED)

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

manifest = {
    "run_id": "analytics-preflight-demo-001",
    "input_snapshot": "illustrative-fixture-v1",
    "input_checksum": None,
    "schema_version": "sessions-bookings-v1",
    "metric_version": "eligible-session-booking-v1",
    "code_version": "replace-with-commit-or-release-id",
    "config": {
        "period_start_local": "2026-11-02T00:00:00+07:00",
        "period_end_local_exclusive": "2026-11-09T00:00:00+07:00",
        "timezone": "Asia/Ho_Chi_Minh",
        "conversion_window_days": 7,
        "ingestion_buffer_hours": 24,
    },
    "runtime": {
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "platform": platform.platform(),
    },
    "random_seed": SEED,
    "started_at_utc": datetime.now(timezone.utc).isoformat(),
    "validation_status": "PASS",
}

manifest_json = json.dumps(
    manifest, ensure_ascii=False, sort_keys=True, indent=2
)
print(manifest_json)
~~~

Trong production, checksum phải được tính từ **input snapshot thực tế** và code_version phải là commit/tag thực; ví dụ placeholder ở trên không phải checksum hoặc commit đã xác minh. Không ghi credential, access token hoặc dữ liệu cá nhân nhạy cảm vào manifest/log.

### 10.4. Seed không đảm bảo mọi thứ deterministic

Random seed giúp tái lập một số thao tác stochastic, ví dụ sampling, bootstrap hoặc initialization. Nhưng kết quả vẫn có thể đổi nếu:

- Package/library version khác.
- Algorithm dùng parallel execution không deterministic.
- BLAS/GPU/kernel hoặc hardware khác.
- Row order thay đổi và thuật toán phụ thuộc thứ tự.
- External source/API thay đổi.
- Timezone database hoặc locale thay đổi.

Do đó hãy **pin environment**, snapshot input, sort khi thứ tự có ý nghĩa, lưu seed và kiểm tra output tolerance. Đừng hứa bit-for-bit reproducibility nếu runtime không đảm bảo.

### 10.5. Pin dependencies và lưu environment

Ví dụ Python:

~~~text
python==<approved-version>
pandas==<approved-version>
numpy==<approved-version>
scipy==<approved-version>
statsmodels==<approved-version>
~~~

Đây là **mẫu placeholder**, không phải khuyến nghị version cụ thể. Chọn version đã được kiểm thử trong môi trường dự án, lock dependencies và lưu file lock/environment cùng code. R có thể lưu sessionInfo() và lockfile của package manager.

Ví dụ R:

~~~r
sessionInfo()
R.version.string
Sys.timezone()
~~~

Không cập nhật package ngẫu nhiên giữa hai lần chạy cùng báo cáo. Một thay đổi package có thể đổi default, parser, statistical method hoặc numerical behavior; cần version change và regression checks.

## 11. Tự động hóa pipeline với các gate rõ ràng

### 11.1. Pipeline tham khảo

~~~mermaid
flowchart TD
    A[Nhận input snapshot] --> B[Tạo run manifest]
    B --> C[Kiểm tra schema và contract]
    C --> D{Hard checks PASS?}
    D -- Không --> E[Log lỗi, quarantine, dừng]
    D -- Có --> F[Kiểm tra completeness và maturity]
    F --> G{Data ready?}
    G -- Không --> H[Đánh dấu provisional hoặc dừng]
    G -- Có --> I[Kiểm tra analysis assumptions]
    I --> J{Method phù hợp?}
    J -- Không --> K[Điều chỉnh design hoặc yêu cầu làm rõ]
    J -- Có --> L[Chạy phân tích]
    L --> M[Kiểm tra output và reconciliation]
    M --> N{Output valid?}
    N -- Không --> E
    N -- Có --> O[Lưu artifact, log và manifest]
    O --> P[Review và phát hành theo quyền]
~~~

### 11.2. Gate không được nhập làm một

| Gate | Cho phép làm gì khi PASS? | Khi FAIL |
| --- | --- | --- |
| **Schema/contract** | Parse và chuẩn hóa | Dừng ingest/analysis |
| **Record quality** | Dùng records theo policy | Quarantine hoặc dừng |
| **Completeness/maturity** | So sánh kỳ đúng trạng thái | Chờ, provisional hoặc dừng |
| **Analysis assumptions** | Chọn method phù hợp | Đổi design/model hoặc giới hạn claim |
| **Output validation** | Tạo artifact/review | Dừng publish, điều tra logic |
| **Access/privacy** | Cho đúng audience sử dụng | Chặn export/access |

Một warning về distribution drift có thể cho phép exploratory analysis nhưng không cho phép phát hành KPI chính thức. Hãy ghi rõ trạng thái output và giới hạn sử dụng.

### 11.3. Idempotency và retry

Pipeline tự động thường chạy lại vì network timeout, worker restart hoặc source retry. Để tránh nhân bản:

- Dùng run_id và source snapshot version.
- Dùng idempotent write hoặc staging rồi atomic publish.
- Upsert theo stable business key với rule rõ.
- Không append lại cùng partition nếu chưa kiểm tra đã xử lý.
- Lưu trạng thái từng stage.
- Retry chỉ với lỗi transient; không retry vô hạn lỗi schema/business.

Một pipeline chạy hai lần trên cùng snapshot/config nên tạo kết quả tương đương và không double-count. Nếu output khác, phải tìm nguyên nhân như non-determinism, source mutation hoặc code/environment change.

### 11.4. Logging và error messages

Log tối thiểu:

- run_id, job/stage, source/version.
- rule_id, severity, table/partition/field.
- rows_checked, rows_failed, fail_rate.
- expected/observed, watermark, as-of.
- error type, stack trace có kiểm soát.
- owner/action và retry status.
- output version và exit code.

Không log raw PII, password, token hoặc toàn bộ row nhạy cảm. Với diagnostics theo record, dùng protected quarantine location và record ID phù hợp policy.

### 11.5. Khi dữ liệu được restate

Nếu source backfill hoặc sửa booking status:

1. Lưu snapshot mới và source correction version.
2. Chạy lại validation.
3. Xác định metric/period/segment bị ảnh hưởng.
4. Recompute downstream outputs theo dependency graph.
5. So sánh old/new và tạo restatement note.
6. Lưu cả output cũ và mới theo retention policy.
7. Gắn nhãn report đã restated và timestamp.

Không âm thầm ghi đè số liệu mà người dùng đã dùng để ra quyết định.

## 12. Xử lý missing values, outliers và corrections có trách nhiệm

### 12.1. Missing không có một cách xử lý chung

Ba cơ chế missingness thường được phân biệt:

- **MCAR (Missing Completely At Random):** xác suất thiếu không phụ thuộc biến quan sát hay không quan sát. Đây là giả định mạnh.
- **MAR (Missing At Random):** sau khi điều kiện hóa trên biến quan sát được, xác suất thiếu không còn phụ thuộc giá trị bị thiếu.
- **MNAR (Missing Not At Random):** việc thiếu còn phụ thuộc chính giá trị không quan sát hoặc một yếu tố không đo được.

Ví dụ:

- Một lỗi ingest ngẫu nhiên làm mất vài dòng không theo nhóm: có thể gần MCAR, cần xác minh.
- Một thiết bị cũ thường không gửi field device_model: missingness có thể liên quan device/app version, có thể giải thích khi đã quan sát các biến đó.
- Khách không hài lòng ít trả lời survey hơn: missingness của satisfaction có thể phụ thuộc chính satisfaction, có nguy cơ MNAR.

Không thể xác định MCAR/MAR/MNAR chỉ bằng nhìn tỷ lệ NULL. Hãy phân tích missingness theo nhóm, thời gian, outcome và quy trình thu thập; với MNAR cần sensitivity analysis hoặc thiết kế thu thập bổ sung.

### 12.2. Phân biệt NULL, zero, false và not applicable

| Giá trị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| NULL/missing | Không biết/không ghi nhận | Chưa nhận event cancellation |
| 0 | Đã đo và kết quả bằng zero | Số booking hủy đã xác nhận bằng0 trong cohort mature |
| FALSE | Boolean đã đo và là sai | eligible=false |
| N/A | Field không áp dụng | cancelled_at không áp dụng cho booking chưa hủy |
| Pending/not mature | Chưa đủ thời gian quan sát | Booking chưa qua 7-day cancellation window |
| Unknown | Không phân loại được | Channel attribution không xác định |

Thay NULL bằng0 có thể làm giảm giả tạo average, cancellation rate hoặc failure rate. Thay NULL bằng FALSE có thể biến "không biết eligibility" thành "không đủ điều kiện". Chỉ recode khi contract và estimand cho phép.

### 12.3. Chọn phương pháp xử lý missingness

| Phương pháp | Khi có thể cân nhắc | Điều cần nêu |
| --- | --- | --- |
| Complete-case analysis | Missing ít, cơ chế và estimand cho phép | Population còn lại có thể khác population ban đầu |
| Explicit missing category | Categorical feature, missing itself có ý nghĩa vận hành | Không tự giải quyết MNAR |
| Imputation | Có model/assumptions hợp lý và mục tiêu phù hợp | Phương pháp, uncertainty, leakage và sensitivity |
| Weighting | Có thể mô hình hóa response/selection probability | Positivity, model specification, extreme weights |
| Bounds/sensitivity | Missingness có thể ảnh hưởng kết luận | Kết quả thay đổi dưới các assumptions nào |
| Collect more data | Missingness do quy trình đo lường có thể sửa | Cost, timeline, privacy |

**Không impute outcome trước khi xác định câu hỏi.** Một median imputation đơn giản có thể làm variance nhỏ giả tạo; một missing category có thể hữu ích cho prediction nhưng không có nghĩa missingness là một phân khúc khách hàng thật.

### 12.4. Outlier: lỗi hay quan sát thật?

Một amount lớn bất thường có thể là:

- Sai đơn vị/currency (VND thành USD hoặc cents thành VND).
- Duplicate transaction hoặc refund sign ngược.
- Giá trị nhập sai hoặc timestamp lỗi.
- Booking thật có giá trị cao.
- Fraud hoặc test record cần policy riêng.

Quy trình:

1. Kiểm tra raw record và source.
2. Đối chiếu unit, currency, decimal scale và business range.
3. So với phân phối theo đúng segment/time.
4. Xác minh domain owner.
5. Ghi rule xử lý và sensitivity nếu loại/transform.

Không xóa outlier chỉ vì nó làm kết quả không còn significant. Không winsorize hoặc cap value mà không nêu ngưỡng, lý do và ảnh hưởng.

### 12.5. Recode và cleaning phải có lineage

Với mỗi transform, lưu:

- Input field và output field.
- Quy tắc và version.
- Số dòng bị thay đổi.
- Ví dụ/summary trước-sau.
- Lý do nghiệp vụ.
- Người phê duyệt nếu thay đổi định nghĩa.

Giữ raw immutable theo policy; tạo cleaned/curated layer mới. Không ghi đè raw source bằng một file đã làm sạch.

## 13. Kiểm tra giả định theo phương pháp: ví dụ và cách phản ứng

### 13.1. Independence và repeated observations

**Tình huống:** 10.000 sessions đến từ 3.000 users. Nếu cùng user có nhiều sessions, 10.000 rows không tương đương 10.000 independent people.

Cần hỏi:

- Unit của outcome là session hay user?
- User có xuất hiện nhiều lần/ở cả treatment và control không?
- Có cluster theo store, market, household hoặc campaign?
- Standard errors/uncertainty có cần cluster-robust, paired hoặc multilevel methods?

Nếu không xử lý dependence, standard error có thể quá nhỏ và interval quá hẹp. Deduplicate user chỉ để làm rows độc lập cũng có thể đổi estimand; phải xác định đơn vị trước.

### 13.2. Randomization và sample ratio

Trong A/B:

- Đối chiếu số assigned theo arm với expected allocation.
- Kiểm tra randomization trước exposure và outcome.
- Kiểm tra treatment contamination/cross-over.
- Đảm bảo cả hai arm có cùng eligibility, measurement và maturity.
- Kiểm tra missing events có khác giữa arms.

SRM là cảnh báo cần điều tra. Không tự sửa bằng cách reweight arms hoặc xóa records đến khi tỷ lệ "đẹp".

### 13.3. Missingness của outcome và predictor

Nếu treatment làm thay đổi khả năng gửi event, conversion có thể bị đo thiếu khác nhau giữa hai arm. Nếu khách có booking nhưng tracking event bị mất, outcome missing không còn là noise vô hại.

Trước khi chạy:

- So tỷ lệ missing theo arm/segment/time.
- Reconcile event log với booking/payment source.
- Xác định missing outcome được coi là failure, unknown hay censored theo protocol.
- Sensitivity analysis cho các cách xử lý hợp lý.

Không mặc định missing outcome = no conversion nếu source không xác nhận.

### 13.4. Regression assumptions và diagnostics

| Vấn đề | Kiểm tra | Phản ứng |
| --- | --- | --- |
| Functional form | Residual vs fitted, partial relationship | Transform, nonlinear terms hoặc model khác |
| Heteroskedasticity | Residual spread/diagnostics | Robust SE, weighted model khi phù hợp |
| Autocorrelation | Residual theo time/order | Time-series errors, cluster/serial correlation handling |
| Multicollinearity | Correlation/VIF và stability | Re-specify, combine hoặc regularize |
| Influential points | Leverage, influence diagnostics | Audit record, sensitivity, không tự xóa |
| Leakage | Feature timestamps so với prediction time | Loại feature tương lai, rebuild split |

Không phải mô hình nào cũng cần residual normality. Với OLS, normality không phải điều kiện để coefficient OLS tồn tại; nó liên quan một số suy luận finite-sample cổ điển. Chọn diagnostics theo mục tiêu prediction hay inference.

### 13.5. Sampling và representativeness

Một dataset có hàng triệu dòng vẫn có thể không đại diện nếu chỉ lấy:

- Khách đã hoàn tất checkout.
- Người phản hồi survey.
- Một thị trường/app version.
- Những users có event tracking đầy đủ.
- Các khách hàng còn active vào cuối kỳ.

So sánh sample với target population theo dimensions có ý nghĩa; ghi selection rules và nonresponse. Weighting không tự sửa được biến selection không quan sát.

### 13.6. Temporal leakage và look-ahead

Nếu dự báo churn tại ngày 1/11, không được dùng:

- Trạng thái cancellation xảy ra ngày 10/11.
- Tổng chi tiêu cả tháng khi tháng chưa kết thúc.
- Segment được tạo từ hành vi tương lai.
- Feature backfilled sau prediction timestamp nhưng không có trong production lúc đó.

Tạo feature theo **as-of time** và kiểm tra timestamp của từng nguồn. Random train/test split có thể leak tương lai khi dữ liệu time series hoặc user lặp.

### 13.7. Sensitivity analysis như một pre-run plan

Trước khi chạy, chọn một số quyết định có thể ảnh hưởng kết luận:

- Denominator theo session hay unique user?
- Conversion window 1 ngày hay 7 ngày?
- Có giữ Unknown channel?
- Outlier amount được audit/transform thế nào?
- Có dùng complete cases hay imputation?
- Segment grouping theo event time hay latest profile?

Ghi kết quả nào sẽ được xem là **robust**, kết quả nào chỉ xuất hiện dưới một assumption hẹp. Không thử hàng trăm lựa chọn rồi chỉ báo lựa chọn cho kết quả đẹp nhất.

## 14. Checklist preflight và báo cáo trước khi chạy

### 14.1. Checklist ngắn

- [ ] Business question, population và decision owner đã rõ.
- [ ] Grain và metric contract đã được phê duyệt.
- [ ] Source, snapshot, schema version và code version được ghi.
- [ ] Required columns/types/units/timezone đúng.
- [ ] Primary keys, duplicate rules và foreign keys đạt.
- [ ] Domain/range/business invariants đạt hoặc có exception đã duyệt.
- [ ] Missingness được mô tả theo field, group và time.
- [ ] Late events, watermark, period coverage và maturity đạt.
- [ ] Join cardinality và aggregate reconciliation đạt.
- [ ] Sampling/randomization/repeated observations được kiểm tra.
- [ ] Outcome maturity, leakage và measurement consistency đạt.
- [ ] Method-specific assumptions và diagnostics plan được xác định.
- [ ] Seed, package versions, configuration và run manifest được lưu.
- [ ] Fail/warn/quarantine policy và owner đã rõ.
- [ ] Output checks, access/privacy và publish gate được định nghĩa.

### 14.2. Mẫu preflight report

| Trường | Giá trị mẫu |
| --- | --- |
| Run ID | analytics-preflight-demo-001 |
| Dataset | sessions + bookings, fixture v1 |
| Grain | Một session / một booking theo fixture contract |
| Reporting window | 02–08/11/2026, local Asia/Ho_Chi_Minh |
| As-of | 18/11/2026 09:00 UTC+07 |
| Watermark | 17/11/2026 00:00 UTC+07 |
| Required columns | PASS |
| Primary keys | PASS |
| Foreign keys | PASS |
| Domain/range | PASS |
| Event ordering/window | PASS |
| Maturity | PASS theo fixture policy |
| Statistical assumptions | Chưa áp dụng — chưa chọn phương pháp suy luận |
| Validation outcome | PASS (fixture) |
| Limitations | Dataset nhỏ giả định; không đại diện production |

**Không đánh dấu “statistical assumptions PASS” chỉ vì data checks pass.** Nếu chưa xác định phương pháp hoặc chưa kiểm tra assumptions, trạng thái nên là **NOT_ASSESSED**.

### 14.3. Mẫu issue khi preflight thất bại

> **Rule:** FK_BOOKING_SESSION  
> **Severity:** FAIL  
> **Source:** bookings snapshot v12  
> **Observed:** 18 booking rows tham chiếu session_id không tồn tại trong sessions snapshot  
> **Expected:** 0 orphan rows theo contract  
> **Impact:** Không thể xác minh attribution/denominator cho các booking liên quan  
> **Action:** Kiểm tra snapshot alignment và late-arriving sessions; quarantine các rows bị ảnh hưởng; không phát hành conversion metric cho kỳ cho đến khi reconciliation đạt  
> **Owner:** Data Engineering  
> **Run:** gắn run_id, source version, timestamp và log location

Con số 18 ở đây chỉ là **ví dụ minh họa cách viết issue**, không phải kết quả của fixture.

## 15. Bài tập thực hành

**Bài A–C** dùng fixture sessions/bookings ở mục 3. **Bài D–H** là tình huống độc lập về missingness, thử nghiệm, pipeline và reproducibility. Không cộng dữ liệu tình huống phụ vào fixture chính. Khi trả lời, hãy nêu **contract, rule, severity, bằng chứng và hành động**.

### Bài A — Viết data contract

Một nhóm muốn tính session-to-qualified-booking conversion theo tuần, phân tích Organic/Paid và tổng hợp GBV.

1. Nêu grain của bảng sessions và bookings.
2. Chọn primary keys và foreign key.
3. Ghi required và optional fields tối thiểu.
4. Định nghĩa eligible session, converting session, qualified booking và GBV.
5. Nêu một assumption riêng của fixture mà production không được tự áp dụng.
6. Viết ba business invariants.
7. Nêu hai trường hợp join fanout có thể làm sai metric.
8. Kể các metadata cần lưu để tái lập báo cáo.

### Bài B — Kiểm tra fixture

Dùng các bảng sessions/bookings ở mục 3:

1. Có bao nhiêu sessions, eligible sessions và converting sessions?
2. Có bao nhiêu booking records?
3. Các primary keys có unique không?
4. Có booking nào tham chiếu session không tồn tại không?
5. Các booking IDs có khớp conversion links trong sessions không?
6. Có booking nào xảy ra trước session start hoặc ngoài conversion window 7 ngày không?
7. Tổng GBV của các booking confirmed là bao nhiêu VND?
8. CR trên eligible sessions của fixture là bao nhiêu?
9. Kết quả PASS của fixture có cho phép khẳng định dữ liệu production đầy đủ và đại diện không? Vì sao?

### Bài C — Maturity và timezone

Reporting window local **02/11/2026 00:00 đến trước 09/11/2026 00:00**, conversion window 7 ngày, ingestion buffer 24 giờ. Event watermark là **17/11/2026 00:00 UTC+07**, as-of là **18/11/2026 09:00 UTC+07**.

1. Đổi period start và period end sang UTC.
2. Tính watermark tối thiểu theo policy.
3. Watermark đã đạt maturity gate chưa?
4. Nếu watermark chỉ đến **16/11/2026 18:00 UTC+07**, kỳ có được gắn mature không?
5. Vì sao watermark tổng vẫn chưa đủ chứng minh mọi partition đầy đủ?
6. Vì sao không so sánh timestamp UTC với local string mà không chuẩn hóa?
7. Nêu cách xử lý một event đến trễ sau khi report đã được phát hành.
8. Nếu outcome là cancellation trong 30 ngày thay vì conversion 7 ngày, maturity policy thay đổi ra sao?

### Bài D — Phân loại missingness

Các tình huống độc lập:

- **D1:** Một lỗi mạng ngẫu nhiên làm mất một số event không phụ thuộc user, channel hay outcome.
- **D2:** App version cũ không gửi device_model; app version có sẵn trong log.
- **D3:** Khách không hài lòng ít trả lời survey satisfaction hơn khách hài lòng.
- **D4:** Booking chưa qua 7 ngày follow-up nên cancelled_at chưa thể xác định.

1. Tình huống nào có thể gần MCAR, MAR, MNAR?
2. Vì sao không thể kết luận cơ chế chỉ từ tỷ lệ NULL?
3. D4 thuộc missingness thông thường hay outcome chưa mature?
4. Với D2, có thể phân tích missingness theo app version thế nào?
5. Với D3, vì sao complete-case survey có thể bias?
6. Đề xuất một xử lý và một sensitivity check cho D3.
7. Vì sao không thay D4 thành cancelled=FALSE?
8. Nêu một trường hợp missing category có ích cho prediction nhưng không giải thích được nguyên nhân thiếu.

### Bài E — Giả định theo phương pháp

Một A/B test randomize user nhưng phân tích trên session rows. Một user có thể có nhiều sessions và có thể xuất hiện ở cả hai arm do lỗi identity mapping.

1. Nêu ít nhất bốn vấn đề cần kiểm tra trước khi chạy test.
2. Vì sao 10.000 session rows không nhất thiết là 10.000 independent units?
3. SRM là gì và cần điều tra điều gì khi xuất hiện?
4. Primary analysis nên ưu tiên ITT hay chỉ các users đã expose treatment?
5. Nếu treatment làm event logging tốt hơn, outcome measurement có thể bị lệch thế nào?
6. Với regression churn, feature được cập nhật sau ngày dự báo có vấn đề gì?
7. Với forecasting, vì sao random train/test split có thể leak tương lai?
8. Nêu một diagnostics/check cho từng loại: A/B, regression, forecast và segmentation.

### Bài F — Chọn PASS, WARN, FAIL hoặc QUARANTINE

Các tình huống độc lập:

1. Một cột mới không nằm trong contract xuất hiện, pipeline không sử dụng cột đó.
2. Primary key bị duplicate 4 lần, chưa rõ replay hay giao dịch thật.
3. Unknown channel tăng từ 1% lên 12%, source vẫn đầy đủ.
4. Watermark chưa đủ conversion window nhưng người dùng muốn so sánh cancellation 7 ngày.
5. 12 rows có timestamp parse lỗi, các rows còn lại hợp lệ.
6. Schema amount đổi từ VND integer sang USD decimal nhưng contract chưa được version.
7. Một partition ngày bị thiếu hoàn toàn.
8. Nêu policy nào cho phép tiếp tục exploratory analysis nhưng chặn publish KPI chính thức.

### Bài G — Reproducibility manifest và retry

Một notebook chạy trên bảng live, package tự cập nhật, không lưu seed, không lưu config và mỗi lần chạy ghi output vào cùng một file append.

1. Nêu ít nhất sáu lý do kết quả khó tái lập.
2. Đề xuất các field tối thiểu của manifest.
3. Giải thích vì sao seed không đủ.
4. Đề xuất cách snapshot input và ghi checksum.
5. Thiết kế cách tránh duplicate output khi retry.
6. Nếu source được backfill sau lần chạy đầu, nên làm gì với báo cáo cũ?
7. Nêu ba thông tin không nên ghi vào log.
8. Khi nào cần restatement thay vì chỉ ghi warning?

### Bài H — Thiết kế preflight report

Bạn chuẩn bị chạy regression để ước lượng mối liên hệ giữa marketing spend và bookings theo market-week.

1. Xác định grain và required fields.
2. Nêu ít nhất sáu data-quality checks.
3. Nêu ít nhất năm analysis assumptions/design checks.
4. Phân biệt biến có thể đo tại thời điểm dự báo và biến được cập nhật sau outcome.
5. Nêu cách kiểm tra missingness theo market/time.
6. Nêu cách kiểm tra multicollinearity, residual patterns và autocorrelation.
7. Viết một hard-fail rule và một warning rule.
8. Tạo một preflight report ngắn có run ID, source version, status, limitations và owner.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Grain: sessions một dòng/session; bookings một dòng/booking. Keys: sessions.session_id và bookings.booking_id là primary keys; bookings.session_id là foreign key tới sessions.session_id. Required fields: session_id, user_id, session_start_utc, channel_at_start, eligible; booking_id, session_id, booking_created_utc, amount_vnd, status. Optional: converting_booking_id, cancelled_at_utc theo state. Eligible = đủ điều kiện denominator; converting = eligible có link booking qualified hợp lệ; GBV = tổng amount VND của bookings đúng scope/status. Assumption fixture: tối đa một booking/session; production có thể one-to-many. Invariants: keys unique; booking FK tồn tại; booking time≥session start; amount>0; conversion links reconcile; 0≤converting sessions≤eligible sessions. Fanout: session join nhiều page views; booking join nhiều payment/refund events. Metadata: input snapshot/checksum, schema/metric version, source watermark, reporting period/timezone, code commit, environment, config, seed, run ID, validation results.

**Bài B.** Có **6 sessions**, **5 eligible**, **3 converting**, **3 booking records**. session_id và booking_id unique. Không orphan session. Booking IDs b-001/b-002/b-003 khớp converting links. Booking times đều sau session start và trong 7 ngày. Confirmed GBV \(1.200.000+850.000+2.000.000=\boxed{4.050.000\text{ VND}}\). CR \(3/5=\boxed{60\%}\). Đây là fixture rất nhỏ, không đại diện production; PASS chỉ nói các rules đã kiểm tra đạt trên dữ liệu fixture.

**Bài C.** Period start local 02/11 00:00 UTC+07 = **01/11 17:00 UTC**. Period end exclusive local 09/11 00:00 = **08/11 17:00 UTC**. Required watermark = period end +7 ngày +24 giờ = **16/11 17:00 UTC**, tương đương **17/11 00:00 UTC+07**. Watermark đã đạt đúng ngưỡng; theo fixture policy maturity PASS. Nếu watermark 16/11 18:00 local, còn thiếu 6 giờ so ngưỡng, nên **chưa mature**. Watermark tổng không bảo đảm mỗi partition/booking source đầy đủ; cần per-source/per-partition coverage và reconciliation. Chuẩn hóa UTC rồi chuyển business timezone để gán period. Late event sau publish: ghi correction, snapshot/version mới, xác định kỳ/metric bị ảnh hưởng, recompute, lưu old/new và restatement note. Với cancellation30d, required watermark cần ít nhất period end+30 ngày+ingestion buffer, cộng thêm late event SLA theo contract.

**Bài D.** D1 có thể gần **MCAR** nếu thực sự ngẫu nhiên và độc lập với quan sát/không quan sát. D2 có thể là **MAR** sau khi điều kiện hóa app version; missingness có thể được giải thích bằng version. D3 có nguy cơ **MNAR** vì xác suất trả lời phụ thuộc satisfaction không quan sát. D4 là **not yet observed/not mature**, không phải một giá trị missing ngẫu nhiên đã kết thúc. Không thể kết luận cơ chế chỉ từ tỷ lệ NULL; cần hiểu quy trình thu thập và so theo variables/outcomes. D2: bảng missing indicator theo app version, platform và time. D3: complete-case có thể giữ lại nhóm hài lòng quá mức, làm mean satisfaction cao giả tạo; cân nhắc response weighting/auxiliary variables và sensitivity bounds. D4 không được thay cancelled=FALSE vì chưa biết outcome. Missing category có thể giúp model dự báo nhận diện nhóm app thiếu field, nhưng không chứng minh missingness là thuộc tính khách hàng ổn định hoặc cơ chế nhân quả.

**Bài E.** Vấn đề: randomization unit user nhưng analysis unit session; repeated sessions; identity mapping khiến một user ở hai arms; interference/contamination; session-level SE bị đánh giá thấp; maturity/missing event khác arms; SRM. 10.000 sessions có thể thuộc ít user và phụ thuộc trong user. SRM là allocation ratio lệch đáng kể so expected; điều tra assignment, eligibility, logging, exposure và identity joins, không reweight tự động. Primary analysis **ITT theo randomized user** nếu assignment unit user; exposed-only là per-protocol/treated analysis có selection bias nếu không xử lý. Logging tốt hơn trong treatment có thể tạo conversion events được ghi nhận nhiều hơn mà hành vi thật không đổi; reconcile với booking/payment source. Post-prediction feature là leakage. Random split có thể train trên tương lai/test quá khứ; dùng time-based backtest. Checks: A/B SRM+randomization/maturity; regression residuals/collinearity/leakage; forecast rolling-origin/seasonality; segmentation stability/scale/small groups.

**Bài F.** (1) WARN hoặc schema review; có thể tiếp tục nếu cột không ảnh hưởng contract, nhưng log drift. (2) FAIL hoặc QUARANTINE các duplicate cho đến khi xác định replay hay giao dịch thật; không tự drop. (3) WARN và điều tra taxonomy/source, giữ Unknown group. (4) FAIL maturity gate cho cancellation KPI; có thể chạy exploratory metrics đã mature nhưng không publish cancel7d. (5) QUARANTINE 12 rows nếu contract cho phép phần còn lại và selection impact được đánh giá; nếu tập trung theo segment/outcome thì có thể FAIL toàn phân tích. (6) FAIL vì unit change làm metric không so sánh được, cần version/conversion. (7) FAIL completeness nếu partition bắt buộc. (8) Chỉ cho exploratory nếu output gắn provisional, scope/limits rõ và hard metric không bị ảnh hưởng; official publish bị chặn cho tới khi gate đạt.

**Bài G.** Lý do không tái lập: live source thay đổi, package trôi version, thiếu seed, config không lưu, output append gây double count, code version không biết, không có run ID, timezone/locale có thể khác, external API thay đổi. Manifest: snapshot/checksum, schema/metric version, code commit, config, timezone, runtime/dependencies, seed, source watermark, run timestamps, validation status, output IDs. Seed không khóa input/library/platform hoặc parallel nondeterminism. Snapshot immutable và hash SHA-256. Retry dùng run ID/idempotent write, staging+atomic publish/upsert stable key. Backfill: snapshot mới, revalidate/recompute, giữ output cũ, tạo restatement version/note. Không log passwords, tokens, PII/raw sensitive records. Restatement cần khi corrected source làm thay đổi metric/report đã phát hành hoặc quyết định đã dùng; warning chỉ đủ khi thay đổi không ảnh hưởng output/contract và policy cho phép.

**Bài H.** Grain: market-week (một dòng/market/tuần); required market_id, week_start, spend, bookings, currency, source version, market/timezone, exposure/availability covariates nếu cần. Data checks: unique market-week key, missingness, nonnegative spend/bookings, currency/unit, date alignment, market FK, expected weeks/partitions, duplicate, source reconciliation. Design checks: temporal ordering, no post-outcome leakage, autocorrelation/cluster by market, market composition, confounding, model form, multicollinearity, outliers, train/test split by time, enough periods/markets. Predictor phải có sẵn tại forecast/prediction timestamp; spend và booking aggregate cùng tuần có thể đồng thời, không tự xác định chiều causal. Missingness table theo market/week/source. Collinearity: correlation/VIF; residual vs fitted, QQ/hist as diagnostic not absolute gate; residual ACF/autocorrelation. Hard fail: duplicate market-week key hoặc missing required partition. Warning: spend distribution shift vượt baseline nhưng source complete. Preflight report mẫu: “run_id=market-week-reg-001; input_snapshot=finance-marketing-v4; schema=v2; period=2026-W40..W48; timezone=market-local; validation=PASS_WITH_WARNINGS; warnings=spend mix shift in 2 markets; assumptions=NOT_ASSESSED pending residual/time checks; owner=Analytics; limitations=observational data, no causal interpretation.”

</details>

## 16. Ghi nhớ

- **Kiểm tra đầu vào trước khi chạy** giúp tránh phân tích chạy thành công nhưng sai vì schema, grain, duplicate, join, units, timezone, missingness hoặc incomplete periods.
- **Data contract** phải mô tả nguồn, grain, schema, keys, domain, business rules, timezone, freshness, maturity, version và owner.
- Kiểm tra riêng **schema/record quality**, **analysis design** và **method/model assumptions**; một tầng PASS không thay thế tầng khác.
- Không tự drop duplicate, thay NULL bằng0, clamp rate hoặc loại outlier để làm kết quả đẹp. Mọi cleaning cần rule, version, diagnostics và lineage.
- **Freshness, coverage và maturity** là ba điều khác nhau. Watermark phải phù hợp source, partition và outcome window.
- Dùng hard-fail cho lỗi làm mất ý nghĩa metric; warn cho drift cần review; quarantine cho records cần cách ly có audit.
- A/B cần kiểm tra randomization, SRM, exposure, interference, maturity, missingness và analysis unit. Repeated sessions không tự là independent users.
- Regression/forecast cần kiểm tra leakage, residuals, collinearity, temporal split, seasonality và assumptions phù hợp model.
- Reproducibility cần **input snapshot, checksum, contract/code/environment version, config, seed, manifest, logs và output lineage**.
- Retry phải idempotent; source restatement phải giữ version cũ/mới và nêu ảnh hưởng.
- Một preflight report nên cho biết **PASS/WARN/FAIL/NOT_ASSESSED**, limitation và owner; không gắn PASS cho giả định chưa được đánh giá.

Trước khi bấm chạy, hãy tự hỏi: **“Tôi có biết mỗi dòng đại diện cho điều gì, dữ liệu được chốt đến đâu, các khóa và đơn vị có đúng, cách đo có khớp câu hỏi, giả định nào cần được kiểm tra, và một người khác có thể tái tạo đúng đầu vào cùng kết quả này không?”**






