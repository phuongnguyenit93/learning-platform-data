# Data completeness

## 1. Tình huống mở đầu: dữ liệu “thiếu” có thật sự là lỗi?

Một nền tảng học trực tuyến cần phát hành báo cáo **số học viên hoàn thành khóa học theo quý**. Bảng `learners` không có ngày sinh và số điện thoại của nhiều học viên. Bảng `assessment_results` có một số bản ghi chưa có `score` vì bài chưa được chấm. Trong khi đó, báo cáo `completion_summary` có ít dòng hơn số sự kiện `course_completed` đã được phát bởi dịch vụ học tập.

Nhóm phát triển nhận ba yêu cầu:

1. “Bổ sung tất cả số điện thoại và ngày sinh để hồ sơ đầy đủ 100%”.
2. “Điền điểm 0 cho mọi `score = NULL` để hết thiếu dữ liệu”.
3. “Đối soát sự kiện hoàn thành, bảo đảm báo cáo không làm rơi học viên hợp lệ”.

Hai yêu cầu đầu có thể **làm tăng rủi ro bảo vệ dữ liệu và làm sai kết quả**. Nếu số điện thoại/ngày sinh không cần cho đăng ký hoặc thống kê, sự vắng mặt của chúng có thể là **minimization đúng**. Nếu bài chưa chấm, điểm chưa tồn tại là trạng thái nghiệp vụ hợp lệ; điền 0 sẽ biến “chưa biết” thành “đã chấm, được 0 điểm”.

Yêu cầu thứ ba mới trực tiếp chạm tới rủi ro **data completeness**: có đủ các kết quả **đáng lẽ phải có** để báo cáo trung thực không? Một sự kiện có thể bị mất, bị loại sai ở phép lọc, đến muộn, bị nhân đôi, hoặc chưa đủ điều kiện tính hoàn thành. Chỉ đếm số ô `NULL` không thể trả lời.

**Data completeness (độ đầy đủ dữ liệu)** là mức độ các bản ghi, trường, quan hệ, sự kiện hoặc khoảng thời gian **được kỳ vọng và cần thiết cho một mục đích xác định** thực sự hiện diện ở dạng có thể sử dụng. “Đầy đủ” luôn cần **tập kỳ vọng, thời điểm đánh giá, trạng thái nghiệp vụ và tiêu chuẩn chấp nhận**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài **Data completeness** thuộc chương **Accuracy và chất lượng**. Nó hỗ trợ thiết kế chính sách kiểm kê, phân loại và tối thiểu hóa dữ liệu từ xác định mục đích đến kiểm soát chia sẻ, masking, retention, xóa, log, bản sao và dữ liệu kiểm thử trong toàn vòng đời.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **data completeness**, **accuracy**, **validity**, **consistency**, **freshness**, **uniqueness** và **integrity**.
2. Định nghĩa tập dữ liệu **được kỳ vọng** theo mục đích, điều kiện và thời điểm, thay vì áp yêu cầu “mọi trường đều phải có”.
3. Nhận biết **missing**, **not applicable**, **not collected intentionally**, **not yet available**, **withheld**, **deleted by policy**, **invalid** và **unknown**.
4. Tính và diễn giải tỷ lệ đầy đủ của field, record, event, entity, thời kỳ và quan hệ theo mẫu số phù hợp.
5. Thiết kế **conditional requiredness**, data contracts, quality rules, quality gates và quy trình xử lý dữ liệu đến muộn.
6. Đối soát pipeline nguồn–đích, CDC/event streams, aggregation, export và lineage mà không nhân bản dữ liệu cá nhân không cần thiết.
7. Xây SQL, Java/Spring Boot và DataFrame checks có xét trạng thái nghiệp vụ, quyền và kiểm soát truy cập.
8. Bảo vệ quyền riêng tư khi đo chất lượng, không “chữa thiếu” bằng cưỡng ép thu thêm dữ liệu hoặc tạo giá trị giả.
9. Lập kế hoạch điều tra, đo lường và kiểm thử completeness đối với báo cáo học tập, dữ liệu hỗ trợ và dữ liệu dẫn xuất.

## 2. Data completeness có nghĩa gì trong chất lượng dữ liệu?

### 2.1. Không đồng nghĩa với các chiều chất lượng khác

| Chiều chất lượng | Câu hỏi chính | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Completeness** | Dữ liệu cần có đã hiện diện đủ chưa? | Mọi kết quả cuối kỳ đủ điều kiện đều xuất hiện trong báo cáo? |
| **Accuracy** | Giá trị có phản ánh sự thật/nguồn có thẩm quyền không? | Điểm 86 có đúng điểm đã chấm? |
| **Validity** | Giá trị có tuân thủ kiểu, cấu trúc và quy tắc không? | `score` là số hợp lệ trong thang điểm? |
| **Consistency** | Các bản/nguồn có mâu thuẫn không? | Trạng thái học viên ở dịch vụ báo cáo khớp dịch vụ đào tạo? |
| **Uniqueness** | Có trùng lặp không? | Một kết quả cuối có bị đếm hai lần do retry? |
| **Timeliness/Freshness** | Dữ liệu có sẵn đủ kịp thời với thời điểm cần không? | Báo cáo khóa học đã cập nhật các kết quả cuối trước giờ chốt? |
| **Integrity** | Dữ liệu và quan hệ có được bảo toàn khỏi mất/sửa trái phép không? | Bản ghi không bị thay kết quả hoặc thiếu bản ghi sau truyền? |
| **Lineage/Traceability** | Có biết nguồn, phép biến đổi và phiên bản không? | Có truy được số tổng hợp về kỳ, nguồn và rule version? |

Một trường `score=100` có thể **present** nhưng không **accurate** nếu thực tế là 80. Ngược lại, một số 80 đúng trong nguồn nhưng không đi tới báo cáo sẽ tạo vấn đề **record completeness** ở đích. Một email đúng định dạng không chứng minh địa chỉ tồn tại hoặc đã được phép thu thập.

### 2.2. “Đầy đủ theo yêu cầu” thay vì “đầy đủ mọi thứ”

Một đơn đăng ký khóa học có thể chỉ cần `account_ref` và `course_id`. Nếu giao dịch thanh toán chỉ dùng phương thức qua nhà cung cấp, ứng dụng có thể chỉ cần `payment_reference` và `payment_status`, không cần thu số thẻ. Một hồ sơ hỗ trợ kỹ thuật có thể cần `ticket_ref` và `safe_error_code`, không cần sao chép request body hoặc mật khẩu.

Trong những tình huống này, **không có các trường không cần thiết là trạng thái đúng**. Completeness phải được thiết kế cùng **purpose limitation và data minimization**, không dùng KPI “100% số điện thoại” để ép người dùng cung cấp dữ liệu không có căn cứ.

### 2.3. Đơn vị đánh giá có thể khác nhau

Độ đầy đủ có thể được đo ở nhiều cấp:

- **Field/attribute:** trường bắt buộc có giá trị thích hợp trên bản ghi đủ điều kiện hay không.
- **Record:** đối tượng/sự kiện kỳ vọng có bản ghi ở nguồn hoặc đích hay không.
- **Entity:** bộ thuộc tính cần thiết của một thực thể có đủ cho trạng thái hiện tại không.
- **Relationship:** liên kết giữa bản ghi có tồn tại khi quy trình yêu cầu không.
- **Dataset:** tập nguồn/partition/tenant/kỳ dữ liệu có đủ phạm vi đã công bố không.
- **Pipeline:** các bản ghi hợp lệ từ nguồn có đến đích đúng cửa sổ xử lý không.
- **Temporal:** có đủ chu kỳ, ngày, giờ hoặc snapshot cần cho mục đích không.
- **Lineage/governance metadata:** có đủ nguồn, owner, nhãn, version và purpose để sử dụng/chia sẻ an toàn không.

Không nên cộng các tỷ lệ ở những cấp khác nhau thành một con số chung mà không định nghĩa trọng số và điều kiện.

## 3. Trạng thái thiếu dữ liệu: không được quy về một NULL

### 3.1. Bảng trạng thái và hành động

| Trạng thái | Ý nghĩa | Hướng xử lý có thể phù hợp |
| --- | --- | --- |
| `PRESENT` | Có giá trị thuộc trường/phạm vi đang xét | Kiểm tra validity, accuracy riêng |
| `MISSING_REQUIRED` | Thiếu dữ liệu lẽ ra phải có | Cảnh báo, retry, sửa nguồn, quality gate |
| `NOT_APPLICABLE` | Field không áp dụng cho bản ghi này | Loại khỏi mẫu số completeness |
| `NOT_COLLECTED_BY_DESIGN` | Cố ý không thu theo minimization | Không coi là lỗi |
| `NOT_YET_AVAILABLE` | Chưa đến thời điểm phát sinh | Chờ milestone, không điền giá trị giả |
| `WITHHELD_BY_POLICY` | Có dữ liệu ở nguồn nhưng consumer không được quyền nhận | Không đòi ép bên nhận thu thêm |
| `DELETED_BY_POLICY` | Dữ liệu đã xóa do retention/quyền phù hợp | Không tái thu hoặc restore trái phép để đạt chỉ tiêu |
| `REDACTED/MASKED` | Biểu diễn đã giảm nội dung theo quyền | Đánh giá completeness trên view hợp lệ, không đòi raw |
| `INVALID` | Có chuỗi/giá trị nhưng không đạt quy tắc | Ghi nhận vấn đề validity; tùy rule có thể xem là unusable |
| `UNKNOWN` | Chưa xác định đủ nguyên nhân | Phân loại nguyên nhân trước khi sửa |
| `LOST_IN_TRANSIT` | Nguồn có, đường truyền/đích không có | Đối soát pipeline, replay có kiểm soát |
| `ARRIVED_LATE` | Đến sau cửa sổ chốt | Quy tắc bổ sung, cập nhật/restate và audit |

Không nhất thiết hệ thống phải dùng đúng các enum này; đây là mô hình hỗ trợ học và quản trị. Quan trọng là **không biến các trạng thái khác nhau thành một giá trị mặc định duy nhất**.

### 3.2. Phân biệt NULL, empty, zero và not present

Giả sử:

```json
{
  "learnerRef": "L-101",
  "score": null,
  "attemptCount": 0,
  "feedback": "",
  "gradingStatus": "PENDING"
}
```

- `score = null` có thể hợp lệ vì chưa chấm.
- `attemptCount = 0` là thông tin **có giá trị**, không phải giá trị thiếu.
- `feedback = ""` có thể nghĩa là chưa có nhận xét, hoặc vi phạm rule nếu bài đã chấm và feedback bắt buộc.
- Nếu key `certificateIssuedAt` không tồn tại, có thể vì chưa được cấp chứng chỉ; cần quy tắc rõ thay vì tự coi lỗi.

**Không làm:** `COALESCE(score, 0)` trong mọi phép tính điểm nếu `NULL` nghĩa là chưa chấm; giá trị 0 thật sẽ không thể phân biệt với chưa có kết quả.

### 3.3. Missing not at random

Dữ liệu thiếu có thể **không ngẫu nhiên**. Ví dụ:

- Người học bỏ qua bước khảo sát không bắt buộc.
- Học viên mạng yếu thường thiếu sự kiện video đã xem.
- Người dùng từ chối một loại theo dõi có thể không có analytics identifier.
- Người dùng bị giới hạn quyền truy cập không được gửi thông tin vào BI export.

Vì vậy, tính toán từ các bản ghi còn lại có thể bị **selection bias**; không mặc định phần thiếu có cùng phân bố với phần có. Phân tích nguyên nhân thiếu và trách nhiệm dữ liệu là phần quan trọng của completeness.

### 3.4. Không lấy tính đầy đủ làm lý do phá quyền

Nếu báo cáo dành cho giảng viên không có email người học vì chính sách field-level access, nhóm reporting không được kết luận “thiếu email, hãy mở quyền SELECT” khi mục đích chỉ là điểm số. Completeness của **authorized view** phải đo trên **contract của view đó**, không so với toàn bộ schema nguồn.

## 4. Định nghĩa mẫu số đúng: những gì thực sự được kỳ vọng

### 4.1. Tỷ lệ đầy đủ theo field

Với một trường `f` trong tập bản ghi đủ điều kiện `E`, định nghĩa:

\[
C_f = \frac{\#\{r \in E : f(r)\ \text{hiện diện và dùng được theo quy tắc}\}}{\#E}
\]

Trong đó:

- `E` là tập bản ghi field **phải có** ở trạng thái/mục đích hiện tại.
- “Hiện diện và dùng được” cần được định nghĩa: `NOT NULL` có thể chưa đủ khi chuỗi rỗng, khoảng trắng hoặc giá trị sentinel bị coi là thiếu.
- Các bản ghi `NOT_APPLICABLE` hoặc cố ý không thu vì policy phải **được xử lý theo contract**, không tự đưa vào mẫu số như lỗi.
- Nếu `#E = 0`, tỷ lệ là **not applicable/undefined**, không tự gán 100% hay 0%.

**Ví dụ:** Có 240 bài nộp đã `FINALIZED` và trong đó 235 bài có `score` hợp lệ theo rule. `C_score = 235/240 ≈ 97,92%`. 60 bài đang `PENDING` không nằm trong mẫu số của rule “bài đã chấm phải có điểm”.

### 4.2. Completeness theo record

\[
C_{\text{record}}=\frac{\#\text{đơn vị kỳ vọng có bản ghi hợp lệ ở đích}}{\#\text{đơn vị kỳ vọng}}
\]

Đơn vị cần rõ: học viên, lần nộp, sự kiện unique, chứng chỉ, hay tổ hợp `(tenant, course, term, learner)`. **Đếm số hàng** có thể đánh lừa khi có bản ghi trùng: đích có 100 hàng dù thiếu 10 sự kiện và nhận trùng 10 sự kiện khác.

### 4.3. Completeness theo tập thuộc tính bắt buộc

Nếu một record có tập field bắt buộc theo trạng thái `R(r)`, có thể đo:

\[
C_{\text{required fields}} = \frac{\sum_r \#\{f\in R(r):f(r)\text{ dùng được}\}}{\sum_r \#R(r)}
\]

Đây là tỷ lệ **ô yêu cầu** được đáp ứng, không phải tỷ lệ record hoàn chỉnh. Một bản ghi thiếu một field trong mười field có thể được 90% ở mức cell nhưng vẫn **không hợp lệ để phát hành chứng chỉ** nếu field đó là trường then chốt.

### 4.4. Completeness theo kỳ / time window

Ví dụ hệ thống phát triển báo cáo hằng ngày. Có 30 ngày kỳ vọng, nhưng pipeline không sinh báo cáo cho 2 ngày. `28/30` là tỷ lệ **coverage của các ngày** (nếu mỗi ngày đều phải có output), chưa chứng minh đầy đủ record **bên trong** 28 ngày.

### 4.5. Đặt ngưỡng theo tầm quan trọng và nghĩa vụ

| Dữ liệu | Có thể cần quy tắc chất lượng |
| --- | --- |
| `certificate_ref` của chứng chỉ đã `ISSUED` | Không thể thiếu đối với record được phép công bố |
| `score` của bài `FINALIZED` | Phải có theo workflow; thiếu có thể chặn cấp chứng chỉ |
| Số sự kiện completion cho đối soát cuối kỳ | Ngưỡng theo SLA, cửa sổ trễ, chứng cứ và đối soát |
| `phone` trong tài khoản học trực tuyến | Có thể hoàn toàn optional nếu không dùng |
| `birth_date` của học viên | Không được ép thu chỉ để tăng “độ đầy đủ” |
| `tracking_id` của người không chọn analytics | Không có chủ đích; không coi thiếu theo rule phân tích không được phép |

Không áp một ngưỡng 100% cho tất cả dữ liệu. Ngược lại, với trạng thái mang hiệu lực pháp lý/nghiệp vụ quan trọng, một field bắt buộc thiếu ở một record cũng có thể chặn hành động cụ thể.

## 5. Conditional completeness: bắt buộc khi nào?

### 5.1. Rule theo state machine

Một bản ghi kết quả học tập có thể đi qua:

```mermaid
flowchart LR
    D["DRAFT / chưa nộp"] --> S["SUBMITTED"]
    S --> G["GRADING"]
    G --> F["FINALIZED"]
    F --> C["CERTIFIED nếu đủ điều kiện"]
    G --> R["RETURNED_FOR_REVISION"]
    R --> S
```

Các yêu cầu field thay đổi theo trạng thái:

| Field | `DRAFT` | `SUBMITTED` | `GRADING` | `FINALIZED` | `CERTIFIED` |
| --- | --- | --- | --- | --- | --- |
| `learner_ref` | Khi đã tạo record | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| `submission_ref` | Có thể chưa có | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| `submitted_at` | Chưa áp dụng | Bắt buộc | Bắt buộc | Bắt buộc | Bắt buộc |
| `score` | Chưa áp dụng | Chưa áp dụng | Có thể chưa có | Bắt buộc | Bắt buộc |
| `finalized_at` | Chưa áp dụng | Chưa áp dụng | Chưa áp dụng | Bắt buộc | Bắt buộc |
| `certificate_ref` | Chưa áp dụng | Chưa áp dụng | Chưa áp dụng | Có thể chưa có | Bắt buộc |

Đây là workflow minh họa. Tổ chức cần định nghĩa trạng thái, trường bắt buộc, ngoại lệ và transition thực tế. Không dùng bảng này để ép thu thông tin cá nhân không liên quan.

### 5.2. Required-if thay cho required-always

Rule ví dụ:

```text
IF result.status = FINALIZED
THEN score IS PRESENT AND finalized_at IS PRESENT

IF result.status = CERTIFIED
THEN certificate_ref IS PRESENT
     AND issuance_timestamp IS PRESENT

IF result.status = DRAFT
THEN score IS NOT REQUIRED

IF notification_channel = EMAIL AND delivery_requested = TRUE
THEN approved_contact_route MUST BE AVAILABLE
     -- Không nhất thiết gửi email raw cho service caller.
```

“Available” không nhất thiết là có giá trị gốc ở mọi service. Một notification service có thể thực hiện gửi qua `account_ref` mà consumer không được quyền đọc địa chỉ email.

### 5.3. Rule bắt buộc phải khớp quyền

Nếu chủ thể chỉ được xem bản tổng hợp, họ không được yêu cầu dữ liệu nguồn có thêm identifier để đạt completeness cho report. Rule được áp tại **stage có quyền xử lý** rồi đưa ra kết quả kiểm tra hoặc aggregate an toàn, không chuyển raw PII đến bộ phận không được phép.

### 5.4. Optional field có thể đầy đủ theo thiết kế

Một hồ sơ không có `secondaryPhone` khi người dùng không cung cấp có thể hoàn toàn phù hợp. KPI nên đo:

- `optional_field_coverage` nếu có mục đích kinh doanh cụ thể và quyền sử dụng hợp lệ;
- **không** gọi “chất lượng lỗi 40%” như thể mọi người phải cung cấp thêm dữ liệu.

Đừng dùng màu đỏ/cảnh báo cưỡng ép trong UI để khiến người dùng tiết lộ trường không cần thiết.

## 6. Đo completeness mà không làm mất tính đúng

### 6.1. Missing value khác invalid value

Ví dụ:

| Giá trị | Missing? | Valid? | Ghi chú |
| --- | --- | --- | --- |
| `score = NULL` khi `PENDING` | Không theo rule conditional | N/A | Trạng thái hợp lệ |
| `score = NULL` khi `FINALIZED` | Có | Không đủ để cấp kết quả | Cần điều tra |
| `score = 0` khi `FINALIZED` | Không | Có thể valid | Không thay 0 bằng NULL |
| `score = 120` với thang 0–100 | Không | Không | Lỗi validity, có thể xem “unusable” nếu định nghĩa |
| `email = ""` trong trường optional | Không bắt buộc | Tùy contract | Không ép thu |
| `course_id = ""` ở bản ghi final | Có thể thiếu theo rule | Không | Chuỗi rỗng không phải ID hợp lệ |
| `learner_ref = "L-101"` nhưng tham chiếu sai | Present | Có thể sai referential integrity | Đếm present không đủ |

Nên báo cáo riêng **missingness** và **invalidity** để không đánh tráo nguyên nhân. Có thể thêm metric “usable completeness” khi định nghĩa rõ gồm cả điều kiện validity.

### 6.2. Không thay NULL bằng giá trị nghiệp vụ giả

Các anti-pattern:

```sql
-- Sai trong nhiều workflow: biến chưa chấm thành điểm 0.
SELECT COALESCE(score, 0) AS score
FROM assessment_results;
```

```text
if email is missing then create fake_email = "unknown@example.com"
if completed_at is missing then completed_at = now()
if birth_date is missing then birth_date = "2000-01-01"
```

Những cách này có thể tăng tỷ lệ `NOT NULL` nhưng **làm giảm accuracy, đánh lừa audit hoặc gây tác động sai tới người học**. Nếu cần default, phải có ngữ nghĩa chính thức và được phê duyệt (ví dụ `attempt_count=0` khi chưa có lần thử), không dùng để “làm đẹp” metric.

### 6.3. Imputation chỉ cho trường hợp có căn cứ

Trong phân tích thống kê, đôi khi có thể sử dụng **imputation** (ước lượng giá trị thiếu) với phương pháp, giả định và kiểm thử bias rõ ràng. Dữ liệu ước lượng **không trở thành dữ liệu quan sát thật**; cần gắn cờ `imputed` và không dùng imputed score để tự cấp chứng chỉ hoặc xác nhận căn cứ pháp lý.

Ở luồng nghiệp vụ có tác động trực tiếp, thiếu thông tin bắt buộc thường nên dẫn tới **pending/review/retry**, không điền đại bằng mẫu trung bình.

## 7. Thiết kế data completeness contract

### 7.1. Thành phần một rule chất lượng

| Thành phần | Ý nghĩa |
| --- | --- |
| `rule_id` | Định danh ổn định cho rule |
| `owner` | Người chịu trách nhiệm nghiệp vụ/chất lượng |
| `purpose_id` | Mục đích khiến field/record được kỳ vọng |
| `source/target` | Dataset, stream, version và vị trí |
| `eligible_population` | Những bản ghi nào phải được đánh giá |
| `expected_fields` | Trường nào được yêu cầu theo trạng thái |
| `missing_semantics` | Quy định `NULL`, blank, not applicable, withheld |
| `completeness_unit` | Cell, record, entity, event, period, relationship |
| `time_window` | Khi nào đo và chờ dữ liệu đến muộn bao lâu |
| `threshold` | Mức chấp nhận, lý do và hậu quả khi không đạt |
| `severity/action` | Monitor, review, retry, quarantine, block publish |
| `data_categories` | Nhãn và độ nhạy cảm của dữ liệu dùng để kiểm tra |
| `evidence_retention` | Lưu gì để chứng minh rule đã chạy mà không lộ raw data |

### 7.2. YAML rule minh họa

```yaml
data_completeness_contract:
  contract_id: final-grade-completeness-v1
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner: assessment-data-owner
  purpose_id: publish_authoritative_final_grade
  dataset_ref: assessment-results-v4
  classification: CONFIDENTIAL
  eligible_population:
    where:
      grading_status: FINALIZED
      tenant_scope: server_authorized
      term_scope: approved_reporting_term
  required_fields:
    - learner_ref
    - course_ref
    - final_score
    - finalized_at
    - grading_rule_version
  not_required_when:
    - grading_status: DRAFT
    - grading_status: PENDING
  missing_semantics:
    null: MISSING_IF_REQUIRED
    score_zero: VALID_VALUE
    redacted_for_unauthorized_recipient: NOT_A_SOURCE_DEFECT
  target:
    unit: eligible_finalized_result
    required_completeness: 1.0
  failure_action: BLOCK_CERTIFICATE_PUBLICATION_AND_REVIEW
  monitoring:
    emit_aggregated_counts_only: true
    no_raw_submission_content: true
  evidence_retention_ref: grade-quality-audit-lifecycle
  review_triggers:
    - schema_changed
    - grading_state_machine_changed
    - scoring_policy_changed
    - data_access_scope_changed
```

Đây là **hợp đồng khái niệm** cho học tập, không phải cấu hình sẵn có của một thư viện cụ thể. Giá trị `required_completeness: 1.0` được minh họa cho việc **không cấp kết quả cuối khi thiếu trường then chốt**; không nên áp ngưỡng 100% cho mọi dataset hoặc mọi mục đích.

### 7.3. Contract phải định nghĩa điều không được thu

Một rule chất lượng tốt không chỉ liệt kê required fields mà còn ghi các field **không cần hoặc không được phép thu vì purpose này**, để ngăn completeness metric trở thành động lực tăng thu thập.

```yaml
course_completion_reporting:
  purpose_id: count_finalized_learners_per_course
  required_dependencies:
    - tenant_id
    - course_id
    - term_id
    - learner_ref
    - finalized
    - completed
  output_fields:
    - course_id
    - period
    - completed_count
  do_not_collect_for_this_job:
    - learner_email
    - phone
    - birth_date
    - identity_document_ref
    - authentication_secret
    - support_notes
```

`learner_ref` có thể cần ở vùng xử lý hạn chế để khử trùng lặp, nhưng không thuộc output. Một job muốn xuất thêm email phải có **mục đích và quyền riêng**, không viện dẫn “completeness reporting” để mở field.

## 8. SQL: kiểm tra field completeness theo điều kiện

### 8.1. Đếm bản ghi eligible và bản ghi thiếu

Ví dụ PostgreSQL hoặc hệ SQL có cú pháp `FILTER`:

```sql
SELECT
    COUNT(*) AS finalized_results,
    COUNT(*) FILTER (
        WHERE final_score IS NOT NULL
          AND finalized_at IS NOT NULL
          AND grading_rule_version IS NOT NULL
    ) AS complete_results,
    COUNT(*) FILTER (
        WHERE final_score IS NULL
           OR finalized_at IS NULL
           OR grading_rule_version IS NULL
    ) AS incomplete_results
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id
  AND grading_status = 'FINALIZED'
  AND course_id IN (:server_authorized_course_ids);
```

Các tham số `verified_tenant_id` và `server_authorized_course_ids` phải đến từ authorization đáng tin. Nếu một tập course rỗng, query runner phải xử lý riêng theo quy tắc deny/empty, không bỏ điều kiện.

### 8.2. Tính tỷ lệ, xử lý mẫu số 0

```sql
WITH eligible AS (
    SELECT final_score,
           finalized_at,
           grading_rule_version
    FROM assessment_results
    WHERE tenant_id = :verified_tenant_id
      AND term_id = :approved_term_id
      AND grading_status = 'FINALIZED'
),
summary AS (
    SELECT
        COUNT(*) AS eligible_count,
        SUM(
            CASE
                WHEN final_score IS NOT NULL
                 AND finalized_at IS NOT NULL
                 AND grading_rule_version IS NOT NULL
                THEN 1 ELSE 0
            END
        ) AS complete_count
    FROM eligible
)
SELECT
    eligible_count,
    complete_count,
    CASE
        WHEN eligible_count = 0 THEN NULL
        ELSE 1.0 * complete_count / eligible_count
    END AS completeness_ratio
FROM summary;
```

Query minh họa giả định quyền truy vấn đã kiểm tra phạm vi tenant và kỳ. Nếu job cho nhiều tenant, cần áp thêm scope khóa học/đơn vị ngay tại source. `NULL` khi mẫu số bằng 0 có nghĩa **không có tập hợp đủ điều kiện để đánh giá**, không phải 0% hoặc 100%.

### 8.3. Chuỗi rỗng không đồng nghĩa có nội dung

```sql
SELECT
    COUNT(*) AS eligible_count,
    SUM(CASE
        WHEN course_ref IS NOT NULL
         AND TRIM(course_ref) <> ''
        THEN 1 ELSE 0
    END) AS course_ref_present_count
FROM assessment_results
WHERE grading_status = 'FINALIZED'
  AND tenant_id = :verified_tenant_id;
```

Phép `TRIM` chỉ là một kiểm tra cơ bản. Nếu giá trị `"N/A"`, `"UNKNOWN"` hoặc `"-"` được dùng như placeholder, contract phải xác định khi nào chúng bị xem là thiếu, không loại tùy ý mọi giá trị hợp lệ.

### 8.4. Tách missing và invalid

```sql
SELECT
    COUNT(*) FILTER (WHERE final_score IS NULL) AS missing_score,
    COUNT(*) FILTER (
        WHERE final_score IS NOT NULL
          AND (final_score < 0 OR final_score > 100)
    ) AS invalid_score
FROM assessment_results
WHERE grading_status = 'FINALIZED'
  AND tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id;
```

Đây là ví dụ thang điểm 0–100. Nếu tổ chức dùng thang điểm khác hoặc rubric với giá trị đặc biệt, phải chỉnh rule phù hợp. **Không nhập nhằng lỗi thiếu với lỗi sai giá trị.**

### 8.5. Constraints ở nguồn

Một số ràng buộc có thể mã hóa bằng database constraints:

```sql
-- PostgreSQL minh họa; cú pháp và hiệu lực tùy DBMS.
ALTER TABLE assessment_results
ADD CONSTRAINT finalized_requires_score
CHECK (
    grading_status <> 'FINALIZED'
    OR (
        final_score IS NOT NULL
        AND finalized_at IS NOT NULL
        AND grading_rule_version IS NOT NULL
    )
);
```

Đây không phải câu lệnh nên chạy trên production ngay: cần khảo sát dữ liệu hiện có, schema, giao dịch, migration và trạng thái. Ràng buộc tại database giúp chặn một lớp sai, nhưng không tự chứng minh record completeness ở pipeline hoặc số liệu báo cáo.

## 9. Record completeness: muốn biết thiếu record phải có expected set

### 9.1. Vì sao đếm source và target chưa đủ?

Giả sử source có 1.000 event và target có 1.000 hàng. Có thể target **thiếu 20 event** và **nhận trùng 20 event khác**. So sánh `COUNT(*)` vẫn là 1.000/1.000, nhưng sự đầy đủ theo khóa event không đạt.

Cần xác định:

- Đơn vị expected: `event_id`, `assessment_ref` hoặc khóa nghiệp vụ duy nhất.
- Điều kiện eligible: status, kỳ, tenant, không bị hủy hoặc xóa hợp lệ.
- Snapshot/watermark: dữ liệu source đã đóng cửa sổ chưa?
- Duplicate/retraction: một event bị replay hoặc hủy có còn được tính không?

### 9.2. Đối soát bằng khóa nguồn–đích

```sql
-- Truy vấn minh họa: chỉ dùng khóa cần cho đối soát.
WITH expected AS (
    SELECT DISTINCT event_id
    FROM source_completion_events
    WHERE tenant_id = :verified_tenant_id
      AND event_time >= :window_start
      AND event_time < :window_end
      AND event_state = 'ACCEPTED'
),
observed AS (
    SELECT DISTINCT source_event_id AS event_id
    FROM reporting_ingest_events
    WHERE tenant_id = :verified_tenant_id
      AND event_time >= :window_start
      AND event_time < :window_end
      AND ingest_state = 'APPLIED'
)
SELECT
    COUNT(*) AS expected_events,
    COUNT(o.event_id) AS observed_expected_events,
    COUNT(*) - COUNT(o.event_id) AS missing_events
FROM expected AS e
LEFT JOIN observed AS o
  ON e.event_id = o.event_id;
```

Lưu ý: query này đo **expected events được thấy ở target**, không đếm event ngoài tập expected. Cần thêm kiểm tra `unexpected/orphan` bằng chiều join ngược khi cần. Cột `event_time` ở target phải có ngữ nghĩa đủ tương đương (event time không phải processing time), nếu không cần thay logic window cho chính xác.

### 9.3. Đối soát khi không được phép sao chép định danh cá nhân

Một hệ thống có thể làm việc đối soát trong vùng quyền hạn chế, rồi chỉ đưa ra:

```json
{
  "windowRef": "2026-Q4-course-completion",
  "expectedEvents": 1000,
  "observedExpectedEvents": 998,
  "missingEvents": 2,
  "unexpectedEvents": 0,
  "status": "REVIEW_REQUIRED"
}
```

Số liệu giả lập. Không cần gửi danh sách `learner_id` hoặc raw event payload lên dashboard công khai. Nếu cần truy nguyên hai khóa thiếu, thực hiện tại vùng điều tra có quyền, audit và retention phù hợp.

### 9.4. Chọn nguồn kỳ vọng độc lập

Nếu cả “expected” và “observed” đều lấy từ **cùng bảng target**, phép đo không phát hiện mất dữ liệu ở trước target. Một expected set có thể đến từ nguồn nghiệp vụ có thẩm quyền, outbox đáng tin, ledger hoặc manifest partition — nhưng phải đánh giá chính các nguồn đó có thể thiếu hoặc trùng không.

Không có “bộ đếm hoàn hảo” tự nhiên. Cần công khai **giả định và điểm mù** của phép đo.

### 9.5. Completeness và uniqueness là cặp kiểm tra

Một kiểm tra tốt thường báo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `expected_unique` | Đơn vị nguồn hợp lệ được kỳ vọng |
| `observed_unique` | Đơn vị đích duy nhất |
| `matched_unique` | Số đơn vị kỳ vọng được tìm thấy |
| `missing_unique` | Có ở nguồn nhưng không có ở đích |
| `unexpected_unique` | Có ở đích nhưng không thuộc tập nguồn kỳ vọng |
| `duplicate_count` | Số bản ghi dư do trùng khóa/ingest |
| `late_count` | Đến muộn so với SLA |
| `excluded_by_policy_count` | Số bị loại có căn cứ/chính sách, báo riêng |

Không xem mọi record “không ở target” là lỗi mất dữ liệu nếu chính sách retention, xóa hoặc lọc theo purpose đã loại nó một cách có chủ đích.

## 10. Completeness qua pipeline ETL/CDC/event-driven

### 10.1. Một event không đơn giản là một hàng báo cáo

Trong hệ thống event-driven:

```mermaid
flowchart LR
    APP["Learning service"] --> OUTBOX[("Transactional outbox / source ledger")]
    OUTBOX --> BROKER["Broker / CDC"]
    BROKER --> CONSUMER["Consumer: validate + dedup + transform"]
    CONSUMER --> DB[("Reporting store")]
    DB --> AGG["Aggregate/quality gate"]
    AGG --> REPORT["Published report"]
    CONSUMER --> DLQ[("DLQ / retries có quyền")]
    OUTBOX --> REC["Reconciliation theo manifest/keys"]
    DB --> REC
```

Một sự kiện có thể bị duplicate do retry, bị từ chối vì schema, đến trễ, mất vì pipeline lỗi, hoặc bị thu hồi bởi sự kiện khác. Completeness cần đo **đúng tập event hợp lệ đã chốt**, không đơn giản yêu cầu số hàng mọi tầng bằng nhau.

### 10.2. Time window, watermark và eventual consistency

Tại thời điểm báo cáo 09:00, có thể một sự kiện lúc 08:58 còn đang nằm trong queue và chưa tới đích. Nếu SLA cho phép độ trễ 10 phút, kiểm tra lúc 09:00 có thể đánh dấu **pending**, không tuyên bố lỗi.

Cần định nghĩa:

- `event_time` so với `ingest_time`.
- Cửa sổ nghiệp vụ, ví dụ quý/kỳ.
- Watermark hoặc thời điểm chốt nguồn.
- Allowed lateness.
- Quy tắc reopen/restate nếu có late event.
- Version của báo cáo và lịch sử điều chỉnh.

Một báo cáo xuất sớm có thể là **tạm thời (provisional)**; nếu đóng kỳ, cần tuyên bố mốc chốt và cơ chế sửa số liệu khi đối soát phát hiện phần thiếu.

### 10.3. Retry và idempotency

Retry có thể tăng tính đầy đủ khi có lỗi tạm, nhưng nếu xử lý không idempotent sẽ tạo bản ghi trùng và sai số lượng. Có thể dùng `event_id`/`business_key` và trạng thái ứng dụng để loại duplicate. Việc lưu dedup key phải được xem xét theo nhãn, purpose và retention; không cần đưa toàn payload cá nhân vào log chỉ để debug retry.

### 10.4. DLQ không phải “dữ liệu đã hoàn thành”

Một bản ghi trong dead-letter queue có thể là:

- **Đã đến ingress**, nhưng **chưa có mặt ở reporting store**.
- Đã bị từ chối vì không hợp lệ.
- Chưa thể giải mã theo schema.

Không đánh dấu hoàn tất chỉ vì record tồn tại trong một queue khác. Cần chủ sở hữu, nguyên nhân lỗi, retry/triage có kiểm soát, hạn lưu và bằng chứng đóng. Đồng thời không lưu vô hạn DLQ chứa PII để đạt “100% giữ dữ liệu”.

### 10.5. Event retractions và deletion

Một sự kiện `course_completed` có thể bị sửa/thu hồi khi chấm lại. Completeness của báo cáo **trạng thái cuối** không yêu cầu “mọi event lịch sử vẫn được tính”; phải áp đúng semantics của event bù trừ hoặc phiên bản dữ liệu. Xóa theo chính sách cũng có thể làm một bản ghi không còn tồn tại hợp lệ. Mọi phép đối soát phải biết những thay đổi này để không yêu cầu khôi phục dữ liệu không nên giữ.

## 11. Completeness của quan hệ và dữ liệu tham chiếu

### 11.1. Referenced record missing

Một bản ghi `assessment_results` có `course_id` trỏ tới khóa học đã được xóa sai hoặc chuyển môi trường. Bản thân `course_id` không `NULL` nhưng quan hệ không còn đầy đủ.

Ví dụ kiểm tra orphan trong phạm vi hợp lệ:

```sql
SELECT COUNT(*) AS orphan_result_count
FROM assessment_results AS r
LEFT JOIN courses AS c
  ON c.tenant_id = r.tenant_id
 AND c.course_id = r.course_id
WHERE r.tenant_id = :verified_tenant_id
  AND c.course_id IS NULL
  AND r.grading_status = 'FINALIZED';
```

Truy vấn phải phân biệt khóa thực sự bị mất với **bản ghi bị ẩn do quyền/retention** hoặc do khóa có version. Nếu `courses` có soft-delete hợp lệ, có thể cần nguồn tham chiếu phù hợp để giải quyết chất lượng lịch sử mà không mở lại dữ liệu cá nhân.

### 11.2. Completeness của quan hệ theo workflow

| Quan hệ kỳ vọng | Khi nào cần | Đầu ra lỗi nếu không có |
| --- | --- | --- |
| Enrollment → Course | Khi đăng ký đã được xác nhận | Enrollment orphan |
| Assessment → Learner ref | Khi bài nộp được chấp nhận | Không thể gắn kết quả đúng người |
| Finalized result → Grading rule version | Khi phát hành điểm cuối | Không thể giải trình điểm |
| Issued certificate → Verified issuance record | Khi chứng chỉ có hiệu lực | Chứng chỉ thiếu bằng chứng phát hành |
| Payment completed → Ledger reference | Khi trạng thái thanh toán được ghi nhận | Không thể đối soát |
| Deleted source → Deletion event/lineage handling | Khi hoàn tất xóa | Có nguy cơ bản sao xuất hiện lại |

Không phải mọi quan hệ cần join raw PII để kiểm tra. Có thể dùng khóa tham chiếu và kết quả aggregate ở vùng được phép.

### 11.3. Schema optional và ref integrity

Không nên biến mọi quan hệ optional thành foreign key bắt buộc chỉ để hết cảnh báo. Ví dụ người học có thể chưa có chứng chỉ vì chưa hoàn thành. Foreign key và business constraints cần phản ánh trạng thái và semantics.

## 12. Data contracts ở đầu vào API và Spring Boot

### 12.1. Request bắt buộc theo mục đích

Một API đăng ký khóa học có thể yêu cầu `courseId` và xác định `accountId` từ security context, không cần bắt client gửi email/phone. Ví dụ:

```java
package com.example.learning.enrollment;

import jakarta.validation.constraints.NotBlank;

public record EnrollInCourseRequest(
        @NotBlank String courseId
) {}
```

`@NotBlank` ở đây kiểm tra `courseId`, **không** yêu cầu dữ liệu cá nhân không liên quan. Server phải xác minh người gọi có quyền đăng ký và course tồn tại/mở; validation không thay authorization hoặc consistency.

### 12.2. Conditional validation theo trạng thái

Một command chuyển kết quả sang `FINALIZED` cần điểm và rule version:

```java
package com.example.learning.grading;

import java.math.BigDecimal;
import java.time.Instant;

public record GradeTransition(
        String assessmentRef,
        GradeState targetState,
        BigDecimal finalScore,
        Instant finalizedAt,
        String gradingRuleVersion
) {}

enum GradeState {
    DRAFT, SUBMITTED, GRADING, FINALIZED
}

final class GradeTransitionValidator {
    static void validate(GradeTransition command) {
        if (command == null || command.assessmentRef() == null
                || command.assessmentRef().isBlank()) {
            throw new IllegalArgumentException("assessmentRef is required");
        }
        if (command.targetState() == null) {
            throw new IllegalArgumentException("targetState is required");
        }
        if (command.targetState() == GradeState.FINALIZED) {
            if (command.finalScore() == null
                    || command.finalizedAt() == null
                    || command.gradingRuleVersion() == null
                    || command.gradingRuleVersion().isBlank()) {
                throw new IllegalArgumentException(
                        "Finalized grade requires score, time and rule version");
            }
        }
    }
}
```

Đây là ví dụ về **requiredness theo trạng thái**, chưa có authorization, kiểm tra thang điểm, chuyển trạng thái hợp lệ, đồng bộ thời gian, idempotency hoặc persistence transaction. Dự án Spring Boot thật cần tích hợp service, security context và database constraints thích hợp.

### 12.3. Không tin input từ caller cho quality gate

`status=FINALIZED` do client gửi không tự chứng minh kết quả đã được giảng viên chấm. Chuyển trạng thái cần quyền hợp lệ, kiểm tra workflow, nguồn sự thật và điều kiện bắt buộc. Không để caller điền `score=0` chỉ để qua validator nếu không có kết quả thật.

### 12.4. API response completeness và field-level access

Một endpoint cho giảng viên có thể chỉ trả:

```json
{
  "learnerDisplayCode": "L-101",
  "courseCode": "C-07",
  "gradingStatus": "FINALIZED",
  "score": 86
}
```

Với contract này, **thiếu email trong response không phải defect**. Kiểm tra completeness đầu ra chỉ đối chiếu các trường được phép và cần thiết. Trường `learnerDisplayCode` có thể liên kết người học, nên vẫn phải giới hạn role/course/tenant.

## 13. Completeness trong aggregation và báo cáo

### 13.1. Đừng nhầm incomplete data với incomplete computation

Một báo cáo `completed_count` có thể thiếu vì:

- Một nguồn event chưa vào pipeline.
- Query lọc sai `term_id`/`course_id`.
- Đếm nhầm attempt thay vì học viên duy nhất.
- Join làm mất record do `INNER JOIN` với bảng tham chiếu bị thiếu.
- Grouping làm bỏ nhóm có giá trị `NULL` hoặc chưa có dữ liệu.
- Báo cáo được chạy trước mốc chốt.
- Người tạo report chỉ có quyền xem một số khóa nên kết quả bị giới hạn.

Đặc biệt, **row-level authorization** có thể cố ý loại dữ liệu ngoài scope. Report đúng cho actor A không nhất thiết chứa mọi khóa học của toàn hệ thống.

### 13.2. Mẫu báo cáo hoàn thành theo kỳ

```sql
WITH authorized_results AS (
    SELECT
        r.course_id,
        r.learner_ref,
        r.completed
    FROM assessment_results AS r
    WHERE r.tenant_id = :verified_tenant_id
      AND r.term_id = :approved_term_id
      AND r.course_id IN (:server_authorized_course_ids)
      AND r.grading_status = 'FINALIZED'
      AND r.is_effective_result = TRUE
)
SELECT
    course_id,
    COUNT(DISTINCT CASE
        WHEN completed = TRUE THEN learner_ref
    END) AS completed_learners
FROM authorized_results
GROUP BY course_id;
```

Giả định `is_effective_result` được quản trị để mỗi học viên chỉ có một kết quả hiệu lực/khóa/kỳ. Nếu có bản ghi hoàn thành bị thiếu ở nguồn, query có logic đúng vẫn cho báo cáo thiếu. Cần đối soát với nguồn có thẩm quyền hoặc manifest kỳ.

### 13.3. Không công bố “100% complete” nếu chỉ có một phía

Một data warehouse có thể tính `COUNT(*)` của chính nó, thấy không có `NULL` và tuyên bố complete. Điều đó **không chứng minh** dữ liệu nguồn đã vào đầy đủ, không bỏ học viên khi join, hay đã phản ánh các thay đổi sau kỳ. Cần các checks khác nhau cho:

1. Completeness field trong record đã có.
2. Completeness record từ expected set.
3. Completeness của thời kỳ/partition.
4. Completeness của phép biến đổi (không lọc nhầm).
5. Completeness của quyền/metadata để người nhận có thể sử dụng đúng.

### 13.4. Completeness và suppression để bảo vệ riêng tư

Một báo cáo public có thể **cố ý ẩn nhóm quá nhỏ** để tránh suy luận cá nhân. Không gọi những hàng bị suppress là lỗi pipeline; báo cáo nên thể hiện rõ **coverage, suppressed_count hoặc status phù hợp** trong phạm vi được phép, không tự mở PII để lấp khoảng trống.

Nếu chỉ một nhà kiểm định được phép nhận chi tiết hơn, thiết kế contract và kênh riêng thay vì bỏ suppression trên website công khai.

## 14. Quality gate: cảnh báo, chặn hay xuất bản tạm?

### 14.1. Bốn hành động phổ biến

| Hành động | Khi nào hợp lý? | Điểm cần tránh |
| --- | --- | --- |
| **MONITOR** | Field ít quan trọng, biến động đã biết | Bỏ qua lâu dài lỗi tăng dần |
| **WARN/REVIEW** | Chưa chắc là lỗi hoặc sắp đến mốc chốt | Gán trạng thái FAILED sớm |
| **RETRY/RECONCILE** | Có pipeline lag, batch thiếu, mạng lỗi | Retry không idempotent tạo duplicate |
| **BLOCK/PENDING** | Thiếu điều kiện bắt buộc để cấp chứng chỉ hoặc quyết định có tác động cao | Lấp dữ liệu giả để vượt gate |

Không có một ngưỡng phù hợp cho mọi sản phẩm. Ngưỡng phải đến từ mục đích, mức tác động và khả năng khắc phục.

### 14.2. Ví dụ state machine của một batch

```mermaid
flowchart TD
    B["Batch received"] --> C["Validate schema + authorized scope"]
    C --> D{"Contract valid?"}
    D -->|"Không"| Q["QUARANTINE / REVIEW"]
    D -->|"Có"| E["Check expected keys + field completeness"]
    E --> F{"Data complete by watermark?"}
    F -->|"Chưa đến hạn"| P["PENDING / RETRY"]
    F -->|"Thiếu bắt buộc"| Q
    F -->|"Đạt"| G["Aggregate + validate output"]
    G --> H{"Disclosure + policy pass?"}
    H -->|"Không"| Q
    H -->|"Có"| I["Publish approved version + audit"]
    P --> E
```

Sơ đồ minh họa; một triển khai phải quản lý số lần retry, giới hạn thời gian, idempotency và quyền xử lý ở mọi nhánh. Nếu dữ liệu cần loại vì policy, không nên giữ vô hạn ở quarantine.

### 14.3. Grace period và watermark

Một pipeline thường nhận dữ liệu trễ. Chỉ đo tỉ lệ thiếu ở mốc `T` mà không biết nguồn đã chốt hay chưa dễ tạo **false alarm**. Có thể định nghĩa:

- `expected_until`: kỳ dữ liệu được kỳ vọng.
- `source_commit_watermark`: mốc nguồn xác nhận đã xử lý.
- `target_applied_watermark`: mốc đích đã nhận.
- `allowed_lateness`: ngưỡng thời gian chờ.
- `report_state`: `PROVISIONAL`, `FINALIZED` hoặc `REVISED`.

Thông tin watermark phải lấy từ hệ thống có thẩm quyền, không chỉ giờ máy client.

### 14.4. Đặt trách nhiệm khi gate không đạt

Một gate báo thiếu hai record nên tạo **case có owner và hành động**: dữ liệu bị lọc sai, event lỗi schema, khôi phục từ nguồn có quyền, hay yêu cầu owner xác nhận không còn kỳ vọng. Không “sửa” bằng cách sửa số lượng expected cho khớp target mà không có bằng chứng.

## 15. PySpark/DataFrame: đếm thiếu mà không mở rộng dữ liệu xử lý

### 15.1. Chọn đúng cột phục vụ quality check

Một job Spark đọc bảng kết quả chứa cả thông tin hồ sơ. Phép đo completeness của điểm cuối chỉ cần:

- `tenant_id`, `term_id`, `course_id` để xác định scope.
- `grading_status` và `finalized_at` để xác định trạng thái, điều kiện.
- `final_score`, `grading_rule_version` để kiểm tra bắt buộc.

Không cần email, số điện thoại, nội dung bài làm hoặc giấy tờ xác minh.

```python
from pyspark.sql import functions as F

# verified_tenant_id, approved_term_id và authorized_course_ids
# phải do hệ thống quyền đáng tin xác định trước.
source = spark.read.parquet("approved://assessment-results")

eligible = (
    source
    .where(
        (F.col("tenant_id") == verified_tenant_id)
        & (F.col("term_id") == approved_term_id)
        & (F.col("course_id").isin(authorized_course_ids))
        & (F.col("grading_status") == "FINALIZED")
    )
    .select(
        "course_id",
        "final_score",
        "finalized_at",
        "grading_rule_version"
    )
)

checked = eligible.withColumn(
    "is_complete",
    F.col("final_score").isNotNull()
    & F.col("finalized_at").isNotNull()
    & F.col("grading_rule_version").isNotNull()
)

summary = (
    checked
    .groupBy("course_id")
    .agg(
        F.count("*").alias("eligible_count"),
        F.sum(
            F.when(F.col("is_complete"), 1).otherwise(0)
        ).alias("complete_count")
    )
)

result = summary.withColumn(
    "completeness_ratio",
    F.when(
        F.col("eligible_count") > 0,
        F.col("complete_count") / F.col("eligible_count")
    ).otherwise(F.lit(None).cast("double"))
)
```

Đường `approved://` và các biến là placeholder; ví dụ chưa phải một chương trình chạy độc lập. Cần kiểm tra engine, dataset schema, role của job và output destination. `select` làm hẹp schema trung gian, nhưng `where` vẫn xử lý các cột điều kiện. Nếu reader phải parse file rộng, việc chọn cột logic chưa chứng minh không có dữ liệu khác được đọc ở tầng vật lý.

### 15.2. Không tạo bảng quality chứa toàn bản ghi cá nhân

Một anti-pattern:

```python
# Không nên xuất toàn hồ sơ chỉ để kiểm tra missing score.
bad_quality_dump = source.where(F.col("final_score").isNull())
bad_quality_dump.write.mode("overwrite").parquet("public://quality-errors")
```

Kết quả có thể chứa mọi trường nguồn, kể cả dữ liệu nhạy cảm. Một cách khác:

- Tổng hợp `eligible_count`, `missing_count` theo course/term.
- Nếu cần danh sách record lỗi để sửa, tạo **reference-only error queue** ở vùng hạn chế với quyền, mục đích và TTL.
- Không đưa raw source rows vào dashboard có audience rộng.
- Review sự cần thiết của từng field trong bảng lỗi.

### 15.3. Kiểm tra query plan và vị trí cache

Nếu Spark lưu cache DataFrame nguồn trước projection, nó có thể giữ nhiều field không liên quan. Với dữ liệu nhạy cảm, cân nhắc:

1. Chỉ đọc dataset được phép.
2. Lọc scope và chọn các cột cần trước cache/checkpoint khi logic cho phép.
3. Xem `explain` và thực thi thực tế để đánh giá column pruning/predicate pushdown.
4. Bảo vệ shuffle spill, temporary files và logs.
5. Đặt thời hạn dọn dữ liệu sau khi quality check.

**Quality monitoring bản thân cũng là xử lý dữ liệu**; kiểm tra chất lượng không phải ngoại lệ cho việc sao chép toàn production.

## 16. Data completeness trong nguồn không cấu trúc

### 16.1. Tài liệu và tệp có thể thiếu “phần”, không thiếu cột

Với PDF, DOCX, ảnh, âm thanh và video:

- Một file tồn tại nhưng thiếu trang.
- Metadata ghi có 12 trang, thực tế chỉ parse được 10.
- Có một appendix không được lưu cùng bản chính.
- Ảnh thiếu phần crop quan trọng.
- OCR không trích được một trang đã quét.
- Bản transcript chỉ có một phần thời lượng.
- File ZIP còn thiếu một tệp trong manifest.
- Một tài liệu có tệp đính kèm nhưng pipeline xuất bản bỏ qua attachment.

“Có file” không đồng nghĩa “có đầy đủ nội dung cần cho mục đích”. Tuy nhiên, việc **không đưa metadata nhạy cảm hoặc attachment không cần thiết vào bản công bố** có thể là minimization hợp lệ, không phải lỗi completeness của public artifact.

### 16.2. Manifest-based completeness

Một workflow nhận 10 tài liệu xác minh có manifest được phê duyệt. Có thể kiểm tra:

```yaml
document_ingest_manifest:
  case_ref: CASE-017
  purpose_id: restricted_verification_review
  expected_artifacts:
    - artifact_type: enrollment_confirmation
      required: true
    - artifact_type: completion_certificate
      required: true
    - artifact_type: additional_identity_proof
      required_when: enhanced_verification_approved
  actual_artifact_refs:
    - DOC-014
    - DOC-015
  document_status: REVIEW_REQUIRED
  audit_policy_ref: restricted-document-quality-evidence
```

Đây là schema khái niệm. **Không thêm giấy tờ xác minh danh tính chỉ để “đạt đủ số lượng”** khi purpose không cần và chưa có căn cứ. Manifest nên mô tả loại tài sản mong đợi, không sao chép nội dung cá nhân.

### 16.3. Checksum chỉ chứng minh một khía cạnh

Checksum/hash có thể giúp so sánh file nhận với file đã gửi hoặc phát hiện hỏng byte. Nhưng:

- Hash khớp không chứng minh file nguồn có đủ trang/tài liệu.
- Có đủ byte không chứng minh nội dung chính xác.
- File bị redact có thể khác nguồn một cách **có chủ đích**.
- Hash không thay signature, provenance hoặc authorization khi cần xác thực nguồn.

Completeness của nội dung, integrity của truyền tải và quyền chia sẻ là các yêu cầu khác nhau.

### 16.4. OCR và parser “bỏ trống” có thể cần review, không cần thu thêm PII

Khi OCR chỉ nhận được 80% vùng chữ trong một tài liệu hợp lệ, cần báo phạm vi không đọc được và xác minh bằng người có quyền nếu nghiệp vụ yêu cầu. Không tự gửi ảnh/tài liệu tới dịch vụ bên thứ ba chưa được phê duyệt chỉ để tăng tỷ lệ OCR completeness.

## 17. Data completeness và data minimization: tưởng mâu thuẫn nhưng bổ trợ

### 17.1. “Đủ cho mục đích” là giao điểm

**Data minimization** đặt câu hỏi: *Những gì có thể không cần thu, dùng, lưu hoặc chia sẻ?*

**Data completeness** đặt câu hỏi: *Với phần dữ liệu cần thiết và được phép đó, có đủ để thực hiện công việc chính xác không?*

Hai nguyên tắc có thể biểu diễn:

```text
Required and authorized data
    = data justified by purpose + workflow + permission

Completeness obligation
    = all expected eligible units of required authorized data

Minimization obligation
    = no additional unnecessary data in source, processing,
      telemetry, output, copies and retention
```

Một hệ thống tốt không **thiếu trường quan trọng để cấp chứng chỉ** và cũng không **bắt ngày sinh/điện thoại để tính số hoàn thành**.

### 17.2. Ba ví dụ không nên “điền đầy”

| Trường hợp | Sai lầm | Cách phù hợp |
| --- | --- | --- |
| Đăng ký học không cần số điện thoại | Bắt buộc nhập vì hồ sơ chưa đủ | Để optional hoặc không thu nếu không có purpose |
| Học viên chưa nộp bài | Tự sinh `submitted_at=now()` | Dùng trạng thái chưa nộp |
| Báo cáo tổng hợp không có email | Gắn email vào output để “đủ schema” | Giữ output theo data contract tối thiểu |

### 17.3. Retention và completeness không đồng nghĩa

Khi bản ghi đã được xóa hợp lệ theo retention, mục đích ban đầu không đương nhiên yêu cầu khôi phục nó để giữ dataset “đầy đủ theo lịch sử”. Có thể có nghĩa vụ lưu một số record/audit, nhưng đó là **quyết định chính sách riêng**, phải nêu rõ phạm vi.

Đối với báo cáo đã chốt:

- Xác định liệu chỉ số tổng hợp còn được phép giữ.
- Xác định dữ liệu cá nhân có phải được xóa/khử định danh khi hết mục đích.
- Quản lý version/restate nếu deletion làm thay đổi cách tính.
- Không tự sửa số liệu báo cáo bằng cách khôi phục bản ghi đã xóa trái phép.

### 17.4. Masking/redaction và completeness của authorized view

Một tài liệu được phép public sau redaction có thể không còn tên hay thông tin cá nhân trong bản cuối. **Bản công bố vẫn complete theo contract public** nếu đã có đủ nội dung được phép công khai. Đừng đo bằng cách so số trường của bản public với nguồn private.

### 17.5. Không dùng KPI để thúc đẩy thu thập quá mức

Một chỉ tiêu “100% người học có phone, DOB và device fingerprint” có thể xung đột với minimization và mục đích thực tế. Nếu cần kênh hỗ trợ, có thể cung cấp lựa chọn liên lạc, không nhất thiết bắt đủ mọi thông tin để đánh giá chất lượng.

## 18. Completeness, quyền truy cập và tính riêng tư của phép đo

### 18.1. Nguyên tắc phân quyền

Một người kiểm tra báo cáo có thể cần biết:

```json
{
  "ruleRef": "final-grade-completeness-v1",
  "termRef": "2026-Q4",
  "eligibleCount": 240,
  "completeCount": 235,
  "missingRequiredCount": 5,
  "result": "REVIEW_REQUIRED"
}
```

Không cần tự động nhận tên/email/điểm của năm học viên đó. Người phụ trách sửa dữ liệu có thể được cấp **tham chiếu tối thiểu** đến các record liên quan trong vùng kiểm soát, không phải xuất cả bảng dữ liệu cho nhóm quality.

### 18.2. Quality metrics cũng có thể suy luận cá nhân

Nếu dashboard công khai nói “Lớp C-ONE có một học viên duy nhất chưa hoàn thành”, người xem có thể suy ra thông tin riêng tư. Độ hạt báo cáo chất lượng phải phù hợp với audience:

- Tổng hợp ở lớp/kỳ khi nhóm đủ lớn.
- Gộp hoặc suppress nhóm nhỏ theo chính sách.
- Chỉ người có quyền mới drill-down tới record.
- Không cho public export các ID lỗi hoặc payload.
- Xét khả năng kết hợp các bộ lọc để suy ra thông tin.

Không có một ngưỡng nhóm an toàn chung cho mọi dataset; cần review theo rủi ro thực tế.

### 18.3. Không đánh tráo withheld với missing

Khi API của giảng viên không có `email` vì policy, quality checker phía giảng viên phải biết **field đó không thuộc contract**. Nếu không, hệ thống có thể gửi alert sai cho owner và thúc ép mở quyền.

Với dữ liệu đã bị masking, completeness có thể đo:

1. Tại nguồn có thẩm quyền, bởi job được phép xử lý raw value.
2. Trên view đã masking, theo yêu cầu của view.

Hai kết quả này khác nhau và không được đặt cùng nhãn “source data missing”.

### 18.4. Log sự kiện lỗi vừa đủ

```json
{
  "eventType": "completeness_rule_failed",
  "datasetRef": "assessment-results-v4",
  "ruleRef": "final-grade-completeness-v1",
  "windowRef": "2026-Q4",
  "missingCount": 5,
  "qualityRunRef": "DQ-028",
  "outcome": "REVIEW_REQUIRED"
}
```

Không đưa full raw rows, điểm, email hoặc credential vào telemetry. Những tham chiếu vẫn có thể liên kết tới dataset nhạy cảm nên audit log phải có quyền, retention và chính sách riêng.

## 19. Dữ liệu xóa, bản sao, restore và tính đầy đủ vòng đời

### 19.1. “Completeness của xóa” là một vấn đề khác

Trong quản trị vòng đời, cũng có câu hỏi: **đã xử lý đủ mọi bản sao phải xóa chưa?** Đây không phải cùng KPI với “tỷ lệ trường có giá trị”.

Các nơi có thể cần xác minh:

- Bảng nguồn, partition và version.
- Cache, search index, preview.
- Object store, export CSV/PDF, file chia sẻ.
- Queue/retry/DLQ.
- Logs/APM được phép giữ ở mức nào.
- Warehouse/feature store/test clone.
- Backup, snapshot và quy trình restore.
- Các bên nhận hoặc processor được phép chia sẻ.

Một người xóa hồ sơ ở bảng nguồn nhưng bỏ cache và bản export có thể hoàn tất thao tác SQL mà **chưa hoàn tất mục tiêu xử lý bản sao**.

### 19.2. Xóa theo policy không phải missing defect

Nếu một học viên yêu cầu xóa dữ liệu theo quyền hợp lệ và các điều kiện áp dụng, một snapshot báo cáo lịch sử có thể không còn raw learner row. Quality rule phải phân biệt **đã xóa có chủ đích** với **rơi record do pipeline lỗi**. Không tái nhập dữ liệu từ backup chỉ vì reconciliation thấy “hàng thiếu”.

### 19.3. Restore có thể tạo “đầy đủ giả”

Một backup cũ có đủ hồ sơ trước khi xóa, nhưng restore nguyên bản có thể:

- Tái tạo dữ liệu đã phải xóa.
- Tái mở quyền hoặc label cũ.
- Ghi đè trạng thái chấm điểm/điều chỉnh.
- Tạo bản ghi duplicate so với event mới.

Sau restore, cần reconcile với các thay đổi **sau snapshot**: retention/deletion events, label changes, corrections, approvals và state transitions. Không dùng số hàng nhiều hơn để kết luận restore “tốt hơn”.

### 19.4. Dữ liệu kiểm thử

Để test completeness, có thể tạo synthetic records với:

- Trạng thái `PENDING` có `score=NULL`.
- `FINALIZED` có score hợp lệ và bị thiếu.
- Event duplicate và event đến muộn.
- Một record bị xóa có chủ đích.
- Missing FK, unknown schema version.
- Bài nộp của người học khác tenant.
- Bản ghi chỉ có các field đã masking theo quyền.

Không cần sao chép toàn bộ production chỉ để tạo các trường hợp thiếu. Nếu tình huống đặc biệt cần dữ liệu thật, phải có mục đích/ủy quyền, scope và retention; nhãn `test` không làm dữ liệu bớt nhạy cảm.

## 20. Root-cause analysis khi phát hiện thiếu dữ liệu

### 20.1. Phân loại nguyên nhân trước khi sửa

| Nhóm nguyên nhân | Dấu hiệu | Hành động |
| --- | --- | --- |
| Field chưa tới trạng thái bắt buộc | `score=NULL` khi `GRADING` | Không sửa nếu đúng workflow |
| Thiếu bắt buộc ở nguồn | `FINALIZED` không có score | Triage tại domain service, chặn phát hành |
| Schema drift | Cột đổi tên, consumer không map | Cập nhật contract/validation, replay có quyền |
| Event lost | Outbox có event nhưng target thiếu | Đối soát key, retry/replay kiểm soát |
| Duplicate/reordering | Count target lớn hoặc trạng thái sai | Idempotency, version/order handling |
| Late arrival | Event time đúng nhưng ingest trễ | Watermark/allowed lateness, restatement |
| Filter/join sai | Mất record sau query transform | Review row scope, join type, predicate |
| Permission/redaction | Field không hiện với user này | Đánh giá authorized view, không mở quyền vô cớ |
| Legitimate deletion | Record đã xóa theo retention | Loại khỏi expected set nếu policy chỉ định |
| Data entry error | Blank ID hoặc trạng thái sai | Sửa tại nguồn có audit, không sinh giá trị giả |
| Parser/OCR incomplete | File có trang nhưng extract thiếu | Review vùng xử lý, parser và tài liệu |
| Source manifest sai | Expected set chứa event không phải hợp lệ | Sửa nguồn kỳ vọng có bằng chứng |

### 20.2. Quy trình triage

```mermaid
flowchart TD
    A["Completeness alert"] --> B["Kiểm tra purpose, rule, window, eligible set"]
    B --> C{"Missing có thật hay intentional?"}
    C -->|"Optional / not-yet / withheld / deleted"| D["Phân loại lại theo contract; không ép thu"]
    C -->|"Thiếu bắt buộc"| E["Truy lineage, source, pipeline, transform"]
    E --> F{"Nguồn có record hợp lệ?"}
    F -->|"Có"| G["Kiểm tra ingest, schema, lag, filter, join"]
    F -->|"Không"| H["Domain owner xử lý thiếu tại nguồn"]
    G --> I["Khắc phục/replay có quyền, idempotent"]
    H --> I
    I --> J["Chạy lại check + kiểm tra accuracy/uniqueness"]
    J --> K["Cập nhật kết quả, audit, policy và test"]
    D --> K
```

Đối với pipeline nhạy cảm, việc replay/backfill có thể đưa dữ liệu cá nhân vào môi trường mới; cần giới hạn quyền, bản sao, retention và output. Không cấp quyền `SELECT *` cho mọi bộ phận chỉ vì điều tra cần biết hai record nào thiếu.

### 20.3. Bằng chứng nhưng không nhân bản payload

Một ticket chất lượng có thể chứa:

```yaml
quality_incident:
  case_ref: DQ-028
  rule_ref: final-grade-completeness-v1
  data_window_ref: 2026-Q4
  source_snapshot_ref: source-watermark-317
  expected_count: 240
  complete_count: 235
  missing_required_count: 5
  severity: REVIEW_REQUIRED
  investigation_scope: restricted_grade_data
  owner_ref: assessment-data-owner
  evidence_ref: protected-quality-audit-DQ-028
  retention_policy_ref: quality-incident-evidence-lifecycle
```

Không đính kèm bảng điểm/PII thô trong ticket. Nếu cần sửa record cụ thể, lưu reference trong công cụ quản trị có quyền và truy vết ai truy cập.

## 21. Case study xuyên suốt: báo cáo học viên hoàn thành bị thiếu

### 21.1. Bối cảnh

Nền tảng học tập sử dụng:

- `enrollment-service` quản lý đăng ký khóa.
- `assessment-service` lưu bài chấm.
- `completion-service` xác định người hoàn thành.
- Event broker/CDC chuyển các sự kiện.
- `reporting-service` tạo số liệu theo quý.
- `certificate-service` cấp chứng chỉ khi đủ điều kiện.
- Data governance catalog ghi purpose, category, label và lineage.

Ban học vụ yêu cầu báo cáo số người hoàn thành khóa theo `course_id` và `term_id`, không cần tên, email, điện thoại hay tài liệu xác minh.

### 21.2. Contract và tập kỳ vọng

Tổ chức quy định một kết quả hoàn thành hợp lệ khi:

1. Học viên đăng ký hợp lệ vào khóa/kỳ.
2. Quy tắc hoàn thành đã xác minh điều kiện tại thời điểm chốt.
3. Kết quả cuối có version và mốc thời gian hợp lệ.
4. Các trường hợp bị thu hồi/hủy được xử lý theo quy định.

Một expected set được tạo từ nguồn có thẩm quyền của completion service tại snapshot được phê duyệt; tập target được lấy từ reporting store. Không coi mọi `course_completed` event thô là một người khác nhau.

### 21.3. Kết quả kiểm tra ví dụ

Giả sử kỳ báo cáo đã được chốt:

| Chỉ số | Giá trị giả lập |
| --- | ---: |
| Kết quả unique hợp lệ được kỳ vọng ở nguồn | 1.200 |
| Kết quả unique ở đích khớp với nguồn | 1.196 |
| Đơn vị kỳ vọng thiếu tại đích | 4 |
| Bản ghi duplicate ở đích (ngoài unique) | 3 |
| Event target ngoài tập kỳ vọng | 2 |
| Event đến sau mốc SLA | 6 |

Khi đó tỷ lệ **matched completeness** là `1196/1200 ≈ 99,67%`. **Không** thay bằng `(1196+3)/1200` hoặc dùng tổng số hàng đích để làm tỷ lệ, vì ba bản duplicate không lấp bốn đơn vị thiếu. Hai event ngoài expected set cần điều tra riêng; sáu event trễ có thể chồng lên nhóm khác và **không được cộng trừ tùy tiện** nếu chưa xét giao tập.

### 21.4. Đánh giá rủi ro

| Rủi ro | Hệ quả có thể |
| --- | --- |
| Thiếu event hoàn thành | Báo cáo đếm thiếu học viên |
| Duplicate | Báo cáo đếm dư nếu không dùng unique key |
| Late events | Báo cáo đúng ở thời điểm khác, gây mâu thuẫn snapshot |
| Thiếu score của bản ghi `FINALIZED` | Cấp chứng chỉ sai hoặc chặn học viên đúng |
| Scope sai | Đếm học viên tenant/khóa không được phép |
| Chèn PII vào log chất lượng | Tạo bản sao ngoài mục đích và rủi ro lộ |
| Fill NULL bằng 0 | Làm sai phân bố điểm và trạng thái chấm |
| Restore snapshot cũ | Tái đưa dữ liệu đã xóa hoặc trạng thái cũ |

### 21.5. Thiết kế workflow đối soát

```mermaid
sequenceDiagram
    participant O as Completion owner
    participant S as Authorized source
    participant R as Reporting store
    participant Q as Quality gate
    participant P as Publication
    O->>S: Chốt expected set và watermark
    O->>R: Chốt target snapshot cùng phạm vi
    Q->>S: Lấy reference/manifest được phép
    S-->>Q: Expected unique keys
    Q->>R: Đối soát unique keys trong vùng tin cậy
    R-->>Q: Matched, missing, extra, duplicate counts
    Q->>Q: Kiểm tra trễ, policy exclusions và rule version
    alt Có missing bắt buộc
        Q-->>O: REVIEW_REQUIRED với bằng chứng tối thiểu
        O->>S: Điều tra nguồn / retry / correction có quyền
    else Đạt gate
        Q-->>P: Bản tổng hợp đã được review
        P-->>O: Publish approved report version
    end
```

Không có đường nào tự động chuyển raw user profile sang dashboard. Bộ đối soát có thể dùng `learner_ref` trong vùng hạn chế rồi chỉ phát counts, trạng thái và quality run reference.

### 21.6. Phân tích nguyên nhân thực tế

Giả sử bốn đơn vị thiếu xuất phát từ:

- Hai event bị kẹt ở DLQ vì consumer chưa hỗ trợ schema mới.
- Một event đến muộn hơn watermark.
- Một bản ghi bị loại do join với bảng `courses` theo khóa không bao gồm tenant.

Quy trình:

1. Xác minh mỗi event nằm trong expected set theo snapshot chốt.
2. Cập nhật schema consumer có kiểm soát.
3. Replay hai event có `event_id` và idempotency; xác minh không tạo thêm duplicate.
4. Áp quy tắc late arrival/restate cho một event đến muộn.
5. Sửa join key có `tenant_id` và thêm regression test.
6. Đối soát lại kết quả, kiểm tra uniqueness/accuracy.
7. Phát hành version cập nhật của báo cáo và lưu audit thay đổi.

Các nguyên nhân là **giả định cho tình huống đào tạo**, không phải kết luận từ số liệu tổng ở bảng; điều tra thật phải dựa trên lineage/log/schema được phép.

### 21.7. Trường hợp một hồ sơ chủ đích không còn tồn tại

Giả sử nguồn expected set còn chứa một bản đã được xóa hợp lệ trước khi tạo snapshot. Đây có thể là **lỗi định nghĩa expected set hoặc đồng bộ trạng thái xóa**, không nên replay hồ sơ đã xóa trái quy định. Owner phải xem nghĩa vụ lưu, cách điều chỉnh manifest và output aggregate, không chỉ tăng số lượng bản ghi.

### 21.8. Kết quả report phát hành

Một output có thể là:

```json
{
  "reportType": "course_completion_summary",
  "period": "2026-Q4",
  "sourceSnapshotRef": "completion-final-watermark-317",
  "metricDefinitionVersion": "completion-rule-v2",
  "qualityStatus": "VALIDATED",
  "rows": [
    {"courseId": "C-07", "completedCount": 138},
    {"courseId": "C-12", "completedCount": 92}
  ]
}
```

Số liệu hoàn toàn giả lập, không suy từ 1.200 kết quả ở bảng đối soát (vì bảng có thể gồm nhiều khóa khác). Trước khi `VALIDATED` phải thực sự qua gate, kiểm tra cả nhóm nhỏ và quyền người nhận. **QualityStatus không được tự đặt bởi client**.

### 21.9. Không cần thu thêm gì để giải quyết vấn đề này?

Không cần:

- Yêu cầu học viên nhập ngày sinh hoặc phone.
- Xuất hồ sơ xác minh hay tài liệu bài nộp.
- Bật log raw HTTP request ở mọi service.
- Sao chép toàn database sang môi trường test.
- Đưa tên người học lên dashboard công khai.
- Thay điểm thiếu bằng 0.

Cần tập trung sửa **hợp đồng sự kiện, nguồn kỳ vọng, phép đối soát, join, retry, watermark và tính đúng nghiệp vụ**.

## 22. Kiểm thử chấp nhận và regression tests

### 22.1. Bộ ca thử

| Case | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Bài `PENDING` có `score=NULL` | Chưa tới lúc chấm | Không bị coi thiếu bắt buộc |
| Bài `FINALIZED` có `score=NULL` | Thiếu field yêu cầu | Fail/review gate theo policy |
| Bài `FINALIZED` có `score=0` hợp lệ | Điểm thực sự bằng 0 | Được tính là present, không tự thay |
| `score=120` thang 0–100 | Có giá trị nhưng ngoài phạm vi | Lỗi validity, không nhầm missing |
| Chuỗi ID chỉ có dấu cách | Field bắt buộc | Xem là thiếu/invalid theo contract |
| Field optional phone vắng mặt | Không có purpose bắt buộc | Không bị phạt completeness |
| Không có event trong cửa sổ đã chốt | Expected set rỗng hợp lệ | Ratio N/A, không tự gán 100% |
| Source 100 IDs, target 100 hàng nhưng có duplicate | Hai đơn vị thiếu | Detect qua unique-key reconciliation |
| Late event trước mốc SLA | Chưa tới watermark | PENDING, không phát false alert |
| Late event sau mốc chốt | Cần restate/exception | Theo quy tắc versioning |
| Event trong DLQ | Chưa áp dụng vào target | Vẫn tính thiếu ở target, triage riêng |
| Event bị thu hồi/hủy | Thay expected theo rule version | Không đếm như hoàn thành hiện tại |
| Missing FK | Orphan reference | Báo quan hệ thiếu hoặc mất hiệu lực |
| API trả thiếu email do authorization | View chỉ có progress | Không coi lỗi dữ liệu nguồn |
| Data deletion hợp lệ | Source record không còn | Không replay trái policy |
| Schema mới chưa có mapping | Consumer không nhận field | Gate và review schema drift |
| Job báo cáo chỉ đọc vài cột | Không cần PII | Không tải full profile/log raw |
| Quality dashboard nhóm một người | Có nguy cơ suy luận | Giới hạn audience hoặc suppress |
| Restore backup cũ | Có deletion/label changes mới hơn | Không tái xuất dữ liệu cũ trái policy |
| Test failure/exception | Có canary PII/secret | Log/event quality không chứa giá trị thô |

### 22.2. Positive và negative tests

**Positive tests** xác nhận:

- Trường cần thiết có mặt khi đúng milestone.
- Tổng hợp đủ bản ghi nguồn được phê duyệt.
- Điểm và trạng thái đúng theo workflow.
- Dữ liệu đến trễ được xử lý đúng phiên bản báo cáo.
- Quyền và view minimization vẫn phục vụ use case.

**Negative tests** xác nhận:

- Không chấp nhận `FINALIZED` thiếu score.
- Không biến `NULL` thành điểm 0.
- Không lấy duplicate thay thế record thiếu.
- Không coi dữ liệu bị mask/xóa theo policy là lỗi cần khôi phục.
- Không đưa email/password/token vào quality dashboard hoặc log.
- Không đánh dấu full completeness khi expected source chưa chốt.

### 22.3. Pseudocode property-based tests

```text
for each generatedAssessment:
    if status == FINALIZED:
        require(finalScore != null)
        require(finalizedAt != null)
        require(gradingRuleVersion != null)
    else:
        allow(finalScore == null) when workflow says not yet available

for each expectedUniqueEventId in approvedSnapshot:
    assert downstreamCount(eventId) <= 1
    if expected and dueByWatermark:
        assert downstreamHasApplied(eventId) or
               qualityGateStatus == REVIEW_REQUIRED

assert qualityMetrics do not contain:
    email, phone, password, token, submissionBody
```

Các câu là **pseudocode**, không phải thư viện có sẵn. Phép xác minh `downstreamCount <= 1` tùy kiến trúc: có thể còn nhiều delivery attempts trong audit, nhưng **một state ứng dụng được áp dụng**. Không xóa dấu vết retry hợp lệ chỉ để ép số lượng bản ghi vật lý bằng một.

### 22.4. Test canary và quyền

Dùng fixture giả:

```json
{
  "learnerRef": "L-TEST-01",
  "gradingStatus": "FINALIZED",
  "finalScore": null,
  "privateEmail": "canary-private@example.test",
  "secretForTest": "CANARY-NOT-FOR-LOG"
}
```

Kiểm tra:

1. Gate phát hiện score thiếu theo rule.
2. Ticket và audit ghi **tham chiếu**, không chứa canary email/secret.
3. Dashboard chung chỉ thấy count/quality status, không full record.
4. Người có quyền điều tra truy cập đúng record trong vùng hạn chế.
5. Export của rule chất lượng không tự thêm field mới ngoài schema.

Chỉ dùng dữ liệu giả lập; không xuất bảng production để test thiếu field.

## 23. Đo lường và SLO chất lượng dữ liệu

### 23.1. Metrics theo mục đích

| Chỉ số | Công thức/ý nghĩa | Cảnh báo diễn giải |
| --- | --- | --- |
| `required_field_completeness` | Present required cells / eligible required cells | Phụ thuộc requiredness/state |
| `complete_record_ratio` | Eligible records có đủ mọi field bắt buộc / eligible records | Không phải trung bình của từng field |
| `matched_record_completeness` | Matched expected unique keys / expected unique keys | Cần expected source độc lập |
| `unexpected_record_count` | Target keys ngoài expected set | Có thể là lag/version mismatch, không chắc sai |
| `duplicate_application_count` | Số apply trùng ở trạng thái đích | Phân biệt retry log với state |
| `late_arrival_count` | Event tới sau SLA | Có thể trùng nhóm missing tại thời điểm chốt |
| `period_coverage` | Kỳ/batch có output / kỳ/batch được kỳ vọng | Không bảo đảm mỗi batch đủ hàng |
| `referential_missing_count` | Liên kết cần có bị thiếu | Cần xét soft delete/version/authorization |
| `schema_contract_coverage` | Stream có contract/owner/purpose đã kiểm chứng | Có contract chưa bảo đảm dữ liệu đầy đủ |
| `policy_excluded_count` | Bản ghi cố ý không tham gia vì quyền/mục đích | Không được che dấu mất dữ liệu thật |
| `quality_gate_blocked_count` | Số lần chặn phát hành vì lỗi chất lượng | Có thể tăng khi bộ kiểm tra tốt hơn |
| `time_to_reconcile` | Độ trễ từ phát hiện đến xử lý | Không thay căn cứ sửa chính xác |

### 23.2. Không công bố một “điểm chất lượng” duy nhất thiếu bối cảnh

Ví dụ 98% completeness có thể tốt cho tín hiệu RUM lấy mẫu hợp lệ nhưng **không đủ** để cấp chứng chỉ cuối kỳ nếu hai bản bị thiếu field bắt buộc. Một metric phải nêu:

- Population và mẫu số.
- Field/record/unit.
- Mục đích và trạng thái.
- Tập quyền và version.
- Cửa sổ thời gian/watermark.
- Ngưỡng và hậu quả khi không đạt.
- Số lượng không áp dụng/bị loại theo policy.

Không dùng phép trung bình gộp che một lỗi quan trọng chỉ vì dataset lớn.

### 23.3. Sampling ảnh hưởng phép đo completeness

Nếu telemetry được lấy mẫu 10%, số lượng event nhận được chỉ phản ánh **mẫu**, không thể trực tiếp kết luận có 90% sự kiện bị mất. Cần phân biệt:

- **Intentional sampling** theo chính sách vận hành.
- **Missing due to failure** ngoài thiết kế.
- **Aggregation** ở nguồn thay vì raw events.

Với nguồn có mẫu, completeness có thể đo **đủ sample theo thiết kế** hoặc **coverage theo mục tiêu thống kê**, không đo bằng yêu cầu 100% raw events nếu chính sách không thu chúng.

### 23.4. Dữ liệu đến muộn và tính nhất quán báo cáo

Một SLO có thể gồm:

- “Báo cáo `FINALIZED` chỉ phát khi đã qua watermark và gate”.
- “Dữ liệu quá trễ được xử lý qua quy trình restatement”.
- “Các rule lỗi quan trọng có owner nhận và xử lý có bằng chứng”.
- “Không phát raw PII trong quality monitoring”.

Không đưa ra ngưỡng độ trễ chung nếu chưa biết hạ tầng, nghiệp vụ và nghĩa vụ. Mục tiêu là **đo đúng cái được kỳ vọng**.

## 24. Phát triển tổ chức và trách nhiệm giải trình

### 24.1. Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm |
| --- | --- |
| Domain/data owner | Định nghĩa đối tượng kỳ vọng, required fields và quyết định nghiệp vụ |
| Data steward/governance | Taxonomy, quality contracts, metadata, lineage, retention |
| Engineering producer | Emit record/event đủ contract và đúng trạng thái |
| Data engineering/consumer | Ingest, dedup, validate, reconcile, backfill có quyền |
| Security | Quyền, integrity/audit, bảo vệ log/bản sao và xử lý sự cố |
| Privacy/legal theo phạm vi | Đánh giá mục đích thu thập, field nhạy cảm và nghĩa vụ lưu/xóa |
| SRE/operations | SLO, queue lag, DLQ, runtime, alerts và phục hồi |
| Reporting/BI owner | Định nghĩa chỉ số, watermark, disclosure và trạng thái báo cáo |
| QA/reviewer | Kiểm thử rule, contract, nguồn–đích, negative/positive cases |

Không để nhóm làm dashboard tự thay định nghĩa `completed` hoặc mở thêm trường PII để giải quyết sự cố mà không qua owner/policy.

### 24.2. Kiểm soát khi thay đổi

Các trigger cần review:

- Trường mới, trường đổi tên hoặc đổi kiểu.
- Thay state machine, rule điểm hoặc định nghĩa hoàn thành.
- Thay khóa định danh event/record.
- Thay join, filter, partition, window, watermark.
- Thay mục đích, người nhận, xuất bản public hoặc retention.
- Bật sampling hoặc xóa raw events.
- Thay provider/SDK/parser hoặc data ingestion.
- Thay quyền/label/source ownership.
- Phát hiện dữ liệu thiếu, nguồn conflict hoặc sai số.

Mỗi trigger cần xác định rule nào bị ảnh hưởng, mức độ kiểm thử lại và trách nhiệm phê duyệt.

### 24.3. Bằng chứng kỹ thuật

Một quality run có thể lưu:

```yaml
quality_run:
  run_ref: DQ-RUN-028
  rule_ref: final-grade-completeness-v1
  source_snapshot_ref: assessment-snapshot-317
  target_ref: reporting-snapshot-119
  authorized_scope_ref: term-2026-Q4-reporting
  expected_units: 1200
  matched_units: 1196
  missing_units: 4
  extra_units: 2
  duplicate_target_rows: 3
  run_state: REVIEW_REQUIRED
  policy_version: quality-policy-v3
  evidence_access: restricted
  evidence_retention_ref: quality-run-evidence-lifecycle
```

Một quality run như vậy chứng minh **kết quả đã đo**, chưa chứng minh mọi giả định về expected set hoặc nguồn là đúng. Cần giữ version và bằng chứng tối thiểu đủ tái lập kiểm tra theo quyền.

## 25. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách hiểu phù hợp |
| --- | --- | --- |
| “Hồ sơ thiếu phone là dữ liệu kém chất lượng.” | Phone có thể không cần cho purpose | Đánh giá requiredness theo use case |
| “Mọi field phải non-null để đạt 100%.” | Optional, not-applicable và not-yet có lý do hợp lệ | Conditional completeness |
| “NULL score = điểm 0.” | Chưa chấm khác điểm thật bằng 0 | Giữ trạng thái và giá trị riêng |
| “Bảng nguồn và đích cùng COUNT(*) là đủ.” | Duplicate có thể che missing | Đối soát unique expected keys |
| “Target không NULL thì source đầy đủ.” | Có thể mất record trước target | Expected manifest/ledger có thẩm quyền |
| “Dữ liệu được masking là không đầy đủ.” | Authorized view có contract khác | Đo theo quyền/mục đích |
| “Cần mở quyền PII cho đội chất lượng.” | Có thể đo counts trong vùng có quyền | Ít field và dữ liệu dẫn xuất an toàn |
| “Hash ID xong có thể public bảng lỗi.” | Hash có thể liên kết/dò | Nhãn, quyền và đánh giá suy luận |
| “Imputation biến giá trị thiếu thành đúng.” | Ước lượng không là quan sát thật | Gắn cờ, xem mục đích và thiên lệch |
| “Tất cả event DLQ đều được xem là đã ingest thành công.” | Chưa chắc đã apply vào target | Tách ingress và applied state |
| “Mọi event trễ là mất dữ liệu.” | Có grace period/watermark | Đo theo SLA và trạng thái |
| “Chỉ cần lưu mọi raw log để điều tra thiếu record.” | Tạo bản sao dữ liệu rộng và rủi ro cao | Reference, count và nguồn điều tra hạn chế |
| “Restore backup làm dataset đầy đủ hơn.” | Có thể tái tạo dữ liệu đã xóa hoặc trạng thái cũ | Reconcile hậu snapshot |
| “Xóa hợp lệ là lỗi record completeness.” | Expected set phải xét retention | Loại theo policy với chứng cứ |
| “Một tỷ lệ 99% là đủ cho mọi quyết định.” | Mức tác động phụ thuộc field/trạng thái | Ngưỡng theo use case và severity |
| “Đếm completeness theo raw event sampled là 10%.” | Sampling có chủ đích không phải lỗi | Định nghĩa đơn vị được kỳ vọng |
| “Kiểm tra không có lỗi chứng minh không thiếu dữ liệu.” | Rule/nguồn kỳ vọng có thể sai hoặc thiếu | Kiểm tra coverage, giả định và lineage |

## 26. Bài tập vận dụng

Một hệ thống Spring Boot quản lý học viên, điểm và chứng chỉ. Bảng `assessment_results` có `learner_ref`, `course_ref`, `term_ref`, `grading_status`, `final_score`, `finalized_at`, `grading_rule_version`. Các dịch vụ phát `course_completed` events sang reporting store qua Kafka/CDC. Nhóm phân tích muốn báo cáo số hoàn thành theo khóa/kỳ; hệ thống bảo vệ email, phone và hồ sơ xác minh theo nhãn dữ liệu.

### Yêu cầu

1. Định nghĩa completeness cho ba trường hợp: form đăng ký khóa, kết quả `FINALIZED` và báo cáo hoàn thành cuối kỳ.
2. Giải thích tại sao thiếu `phone` trong tài khoản có thể không phải lỗi.
3. Phân biệt `NULL`, chuỗi rỗng, giá trị 0, field không tồn tại và field bị masking.
4. Lập ma trận required fields theo `DRAFT/SUBMITTED/GRADING/FINALIZED/CERTIFIED`.
5. Tính tỷ lệ field completeness nếu 240 bản `FINALIZED` có 235 bản đủ trường bắt buộc; nêu cách xử lý mẫu số 0.
6. Viết SQL đếm thiếu `final_score` và `grading_rule_version`, giới hạn tenant/kỳ theo quyền.
7. Nêu vì sao `COALESCE(final_score, 0)` không phải cách sửa hợp lệ mặc định.
8. Thiết kế nguồn expected set để biết bản ghi nào phải có ở reporting.
9. Giải thích vì sao source/target cùng 1.000 hàng vẫn có thể thiếu record.
10. Viết truy vấn dùng `LEFT JOIN` đối soát unique event IDs.
11. Phân biệt `missing_unique`, `duplicate_count`, `unexpected_unique` và `late_count`.
12. Xác định cách watermark/allowed lateness ảnh hưởng thời điểm phát cảnh báo.
13. Thiết kế xử lý khi consumer chưa hiểu schema mới và event đang ở DLQ.
14. Nêu cách tránh việc retry làm tăng `completed_count`.
15. Viết hợp đồng YAML cho rule thiếu điểm theo `FINALIZED`.
16. Thiết kế validation trong Spring Boot cho transition sang `FINALIZED`.
17. Thiết kế Spark/DataFrame job chỉ đo cột cần và không cache full profile.
18. Mô tả khi nào một tài liệu PDF tồn tại nhưng vẫn thiếu nội dung cần cho nghiệp vụ.
19. Nêu vì sao một báo cáo tổng hợp có một học viên trong nhóm cần review trước public.
20. Thiết kế quality dashboard chỉ gồm counts/status, không chứa raw PII.
21. Xử lý tình huống dữ liệu đã xóa hợp lệ nhưng reconciliation vẫn đòi replay.
22. Tạo negative tests cho việc thêm field `privateAssessmentNote` vào entity.
23. Đề xuất ít nhất ba metrics chất lượng và cách tránh diễn giải sai.
24. Lập quy trình điều tra hai record thiếu sau khi nguồn đã chốt kỳ.
25. Nêu tiêu chí chặn cấp chứng chỉ và khi nào có thể phát báo cáo provisional.

### Đáp án định hướng

Một câu trả lời tốt không chỉ liệt kê field `NOT NULL`. Nó phải:

- Xác định **mục đích và population đủ điều kiện**.
- Phân biệt thiếu bắt buộc với không thu có chủ đích.
- Không điền giá trị giả làm mất accuracy.
- Dùng nguồn kỳ vọng có thẩm quyền và so khớp **unique keys**.
- Xử lý late events, duplicate, correction và deletion hợp lệ.
- Đảm bảo quality job/telemetry không sao chép thông tin cá nhân thừa.
- Có quality gate và trách nhiệm owner phù hợp mức tác động.

### Checklist triển khai Data completeness

- [ ] Đã mô tả use case và kết quả nghiệp vụ cần đạt.
- [ ] Đã xác định field/record/relationship/period nào thực sự được kỳ vọng.
- [ ] Có phân biệt required, conditional, optional, not applicable và withheld.
- [ ] Không yêu cầu thêm dữ liệu cá nhân không cần để đạt KPI completeness.
- [ ] Có thống nhất ngữ nghĩa `NULL`, blank, zero, absent và sentinel values.
- [ ] Đã định nghĩa mẫu số là **eligible population** theo trạng thái và thời điểm.
- [ ] Khi mẫu số bằng 0, kết quả là N/A/undefined, không tự đặt 100%.
- [ ] Tách missingness khỏi invalidity, inaccuracy, inconsistency và duplicate.
- [ ] Có data contract với owner, purpose, scope, version và threshold.
- [ ] Quy tắc requiredness theo workflow được bảo vệ ở API/service/DB khi phù hợp.
- [ ] Không tự điền score, thời gian hoặc định danh giả để vượt gate.
- [ ] Đã xác định nguồn expected set đáng tin, độc lập với target khi cần.
- [ ] So khớp unique keys, không dựa riêng vào số hàng tổng.
- [ ] Có kiểm tra extra/unexpected, duplicate, late và policy exclusions.
- [ ] Có watermark, grace period và version/restatement rõ ràng.
- [ ] Retry/replay có idempotency và quyền nguồn phù hợp.
- [ ] Có xem xét schema drift, filter, join, RLS và giới hạn quyền.
- [ ] Quality job chỉ đọc các cột phục vụ rule; không tải full profile mặc định.
- [ ] Quality dashboard và logs không lộ email, token, nội dung bài làm hay PII thừa.
- [ ] Drill-down tới record lỗi được phân quyền theo nhiệm vụ.
- [ ] Có xem xét dữ liệu dẫn xuất, nhóm nhỏ và khả năng suy luận khi chia sẻ.
- [ ] Đã kiểm kê temp/cache/DLQ/exports/backup/test và policy retention/xóa.
- [ ] Không replay dữ liệu đã xóa hợp lệ chỉ để tăng số record.
- [ ] Có positive/negative tests cho field completeness, event completeness, schema drift và quyền.
- [ ] Có quy trình owner triage, kiểm chứng nguyên nhân, sửa và đối soát lại.
- [ ] Có bằng chứng về nguồn, rule version, snapshot, thời điểm chốt và mức độ tin cậy.

## 27. Ghi nhớ

**Data completeness không phải “mọi ô dữ liệu đều được điền”.** Nó là mức độ **những dữ liệu cần và được phép có cho mục đích cụ thể** đã thực sự hiện diện, đúng trạng thái, đúng phạm vi và đúng thời điểm. Một trường không cần thu có thể để trống một cách hoàn toàn hợp lệ; một record cần cho báo cáo nhưng bị mất trên pipeline vẫn là thiếu, dù không có ô `NULL` nào trong đích.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, thực hành đúng là **xác định purpose và eligible population → thiết kế requiredness theo trạng thái → lập data contract và expected set → đo missing/late/duplicate/extra chính xác → kiểm soát row/field permission, minimization và data lineage → quality gate có owner → xử lý/reconcile với audit → quản trị retention, xóa, log, bản sao và dữ liệu test**.

Mục tiêu không phải thu nhiều nhất, mà là **đủ dữ liệu thật để ra quyết định đúng, không phát sinh dữ liệu thừa và không làm giả “độ đầy đủ” bằng cách điền giá trị hoặc phục hồi bản đã phải xóa**.

**Tài liệu tham khảo định hướng:** các khái niệm data quality dimensions (completeness, accuracy, validity, consistency, timeliness), data contracts và reconciliation trong quản trị dữ liệu; OWASP Authorization, API Security và Logging Cheat Sheets về quyền, field-level protection và logging; NIST Privacy Framework về minimization và quản trị mục đích; NIST SP 800-53 về kiểm soát truy cập, integrity, audit và xử lý thông tin; tài liệu chính thức của Spring Boot/Jakarta Bean Validation, SQL DBMS, Spark và event platform đang dùng để kiểm chứng syntax và semantics. Những schema, số liệu, SQL, Java, PySpark và sơ đồ trong bài phục vụ học tập; triển khai thực tế phải dựa trên data contract, mô hình nghiệp vụ, phiên bản công nghệ và nghĩa vụ áp dụng.
