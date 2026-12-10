# Bổ sung giá trị thiếu và đánh giá rủi ro sai lệch

Một báo cáo đơn hàng có 20 dòng, trong đó 4 dòng không có `amount_kvnd` (số tiền tính bằng **nghìn VND**). Người làm báo cáo quyết định thay `NULL` bằng **giá trị trung bình của các dòng còn lại** để không làm mất bản ghi. Kết quả là toàn bộ 20 dòng đều có số tiền, nhưng điều đó **không đồng nghĩa dữ liệu nguồn đầy đủ hoặc chính xác hơn**: nếu các dòng thiếu tập trung ở nhóm đơn có giá trị thấp, trung bình toàn bộ dữ liệu sau khi điền có thể bị lệch lên.

**Bổ sung giá trị thiếu (imputation)** là kỹ thuật tạo **giá trị ước lượng** tại những vị trí chưa quan sát được nhằm phục vụ một mục đích phân tích, mô hình hoặc tính toán đã được phê duyệt. Nó **không khôi phục sự thật** bằng phép màu. Một số trường thiếu có thể lấy lại từ nguồn thẩm quyền; một số không nên điền vì liên quan định danh, thanh toán hoặc tuân thủ; một số chỉ nên biểu diễn bằng `UNKNOWN`, `NOT_APPLICABLE` hoặc để chờ bổ sung dữ liệu.

Bài **“Bổ sung giá trị thiếu và đánh giá rủi ro sai lệch”** thuộc chương **Xử lý dữ liệu lỗi** trong module **DATA_QUALITY**. Người học sẽ phân biệt các cơ chế gây thiếu dữ liệu (**MCAR/MAR/MNAR**), các chiến lược xử lý khác nhau, rủi ro **selection bias, giảm giả tạo phương sai, data leakage và sai lệch theo nhóm**, thực hành **PostgreSQL/Java 17**, rồi thiết kế quy trình giám sát, đối soát và phát hành dữ liệu dẫn xuất có provenance.

Bài bám mục tiêu của **DATA_QUALITY**: đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** thay vì chỉ kiểm tra định dạng. **Tỷ lệ ô không NULL sau imputation tuyệt đối không được dùng thay tỷ lệ đầy đủ gốc**, và giá trị được điền không được giả dạng là giá trị đã xác minh từ chứng từ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giá trị thiếu thật**, **giá trị chưa đến**, **không áp dụng**, **bị che theo quyền riêng tư**, **sentinel** và **giá trị không hợp lệ**.
2. Giải thích giả định **MCAR, MAR, MNAR**; hiểu vì sao không thể chứng minh cơ chế thiếu chỉ từ phần dữ liệu đã quan sát.
3. Quyết định khi nào cần **khôi phục từ nguồn có thẩm quyền**, khi nào **giữ NULL/quarantine**, và khi nào được tạo **giá trị ước lượng** ở lớp dẫn xuất.
4. So sánh **constant/default, mean/median/mode, group-wise, forward-fill, nội suy theo thời gian, mô hình và multiple imputation** với điều kiện áp dụng.
5. Tính đúng **raw missing rate**, **available-case mean**, **group-imputed mean**, **imputation coverage** và thay đổi phân phối khi điền.
6. Phân tích bộ dữ liệu **20 đơn hàng**, trong đó WEB thiếu **4/10**, STORE không thiếu; chỉ ra vì sao điền bằng trung bình toàn tập có thể tạo lệch khi missingness không cân bằng.
7. Thực hiện và giải thích **hai kịch bản giá trị thật chưa biết**, trong đó một phương pháp tốt ở kịch bản này nhưng có thể kém ở kịch bản khác.
8. Viết SQL **PostgreSQL** tạo bảng thử, đo thiếu theo nhóm, tính baseline, xuất cột `imputed` và metadata nhưng **giữ nguyên raw**.
9. Viết **Java 17** tính các thống kê tương ứng và xử lý nhóm thiếu baseline mà không tự lấy default vô căn cứ.
10. Thiết kế **validation theo nhãn độc lập, masking có kiểm soát, phân tích độ nhạy, đánh giá tác động downstream, phiên bản hóa và rollback**.

## 2. Không phải mọi NULL đều là lỗi cần điền

Trong hệ thống dữ liệu, `NULL` có thể có nhiều ngữ nghĩa khác nhau:

| Tình huống | Ví dụ | Xử lý nên xem xét |
|---|---|---|
| **Truly missing** | Nhân viên quên ghi số lượng hàng phải có | Tìm lại nguồn gốc/chứng từ; có thể review |
| **Late arrival** | Dữ liệu thanh toán chưa đổ vào partition hiện tại | Chờ SLA/watermark, đánh dấu provisional |
| **Not applicable** | `refund_reason` của đơn chưa hề hoàn tiền | Giữ không áp dụng; **không** điền lý do giả |
| **Unknown by design** | Người dùng không khai thông tin tùy chọn | Giữ `UNKNOWN` hoặc NULL theo hợp đồng |
| **Redacted/withheld** | Địa chỉ bị che theo chính sách riêng tư | Không “suy đoán” giá trị đã bị che |
| **Failed parse** | Chuỗi `"1,2O0"` có chữ O thay số 0 | Lưu raw; xử lý **invalid format** riêng |
| **Sentinel** | `-999`, `1900-01-01`, `"N/A"` | Chỉ quy đổi thành missing khi có catalog nguồn |
| **Not yet calculated** | Một chỉ số phát sinh sau khi đơn hoàn tất | Thể hiện trạng thái quy trình, không bịa giá trị |
| **Parent value absent** | Không tìm được khách hàng của hóa đơn | Kiểm tra integrity, không tự tạo customer ID |
| **Deleted/tombstone** | CDC đánh dấu bản ghi đã xóa | Xử lý theo CDC contract; không impute thành đối tượng tồn tại |

**Giá trị 0 không đương nhiên là missing.** Số lượng 0, số dư 0 hay mức giảm giá 0 có thể hoàn toàn hợp lệ. Ngược lại, một nguồn có thể quy định `0` là sentinel không hợp lệ cho một thuộc tính cụ thể. Phải đọc **business/data contract**, không dựa vào cảm giác.

Tương tự, **không phải NULL nào cũng được tính vào “tỷ lệ lỗi completeness”**. Nếu thuộc tính không áp dụng cho một loại record, mẫu số cần loại nhóm `NOT_APPLICABLE` theo hợp đồng. Nếu thiếu vì quyền riêng tư, việc phỏng đoán để làm đủ dữ liệu có thể vi phạm mục đích sử dụng.

### 2.1. Một trường thiếu có thể gây hệ quả đa chiều

Ví dụ `customer_id` trên một hóa đơn bị thiếu:

- **Completeness:** thiếu khóa cần thiết.
- **Referential integrity:** không thể xác minh khóa cha khi ID không tồn tại.
- **Accuracy:** không có căn cứ để xác định đúng khách hàng.
- **Consistency:** các bảng downstream có thể mâu thuẫn.
- **Uniqueness:** chưa biết hóa đơn thuộc thực thể nào để kiểm tra trùng.
- **Timeliness:** dữ liệu từ một nguồn tra cứu có thể đến muộn.

Điền `customer_id` bằng giá trị phổ biến nhất có thể làm cột không còn NULL nhưng **phá hỏng các chiều còn lại**. Đây là ví dụ điển hình vì sao data quality **không tối ưu từng tỷ lệ một cách mù quáng**.

## 3. Phân biệt repair từ nguồn thật và statistical imputation

| Cách làm | Bản chất | Mức tin cậy và giới hạn |
|---|---|---|
| **Source recovery / reconciliation** | Lấy lại giá trị thực từ chứng từ, CDC hoặc hệ thống có thẩm quyền | Có thể là một **correction có chứng cứ**, không phải imputation thống kê |
| **Deterministic derivation** | Tính từ các trường đã xác minh theo quy tắc bảo toàn nghiệp vụ | Có thể sử dụng nếu quy tắc có tính xác định và không phụ thuộc giá trị thiếu |
| **Statistical imputation** | Dự đoán/ước lượng từ các quan sát khác hoặc mô hình | **Giá trị dẫn xuất không chắc chắn**, không được coi là sự thật |
| **Leave missing / quarantine** | Giữ NULL hoặc cô lập record khỏi quyết định nhạy cảm | Bảo toàn tính trung thực, có thể giảm số dòng sử dụng được |
| **Drop rows / complete-case analysis** | Chỉ phân tích các dòng không thiếu trường yêu cầu | Đơn giản nhưng có thể gây selection bias lớn |
| **Missingness indicator** | Thêm cờ `was_missing`, `missing_reason` | Giữ dấu vết; không tự cung cấp giá trị thực |

Một phép tính xác định phải thật sự có **đủ đầu vào đã xác minh**. Ví dụ `subtotal = qty × unit_price` có thể tính nếu hai thành phần và chính sách làm tròn đáng tin; nhưng không thể suy một đơn có `amount` đúng từ giá trung bình của đơn khác rồi gọi đó là **khôi phục invoice**.

**Phân biệt rõ lớp dữ liệu:**

~~~text
Raw/source            : amount_kvnd = NULL
Validated/canonical   : amount_kvnd = NULL, missing_reason = SOURCE_ABSENT
Derived_for_analytics : amount_kvnd_imputed = 150,
                        imputation_method = CHANNEL_MEAN_V1
Scoring/review         : source_completeness = FAIL,
                        derived_availability = AVAILABLE_ESTIMATE
Authoritative correction: chỉ thay raw-like canonical khi có evidence
                          và quy trình correction được phê duyệt
~~~

Không được ghi đè nguồn gốc bằng `UPDATE orders SET amount=mean` chỉ để dashboard đủ 100% giá trị.

## 4. MCAR, MAR và MNAR: giả định ảnh hưởng trực tiếp đến độ lệch

Ký hiệu \(X\) là giá trị cần quan sát và \(M=1\) khi \(X\) bị thiếu, \(M=0\) khi có giá trị.

### 4.1. MCAR — Missing Completely At Random

Theo giả định **MCAR**, xác suất thiếu **không phụ thuộc** vào giá trị X hay những biến liên quan đến X:

\[
P(M=1\mid X,Z)=P(M=1).
\]

Ví dụ giả định một lỗi truyền tải hoàn toàn ngẫu nhiên làm rơi một số dòng, độc lập với kênh và giá trị giao dịch. Nếu giả định đúng và có đủ mẫu, phân phối của các dòng còn được quan sát có thể đại diện cho phân phối ban đầu.

**Nhưng MCAR là giả định mạnh** và không thể tự khẳng định chỉ vì biểu đồ tỷ lệ thiếu trông ổn định.

### 4.2. MAR — Missing At Random (có điều kiện trên biến đã quan sát)

Theo **MAR**, sự thiếu phụ thuộc vào **các biến quan sát được** như `channel` hoặc `source_system`, nhưng không phụ thuộc thêm vào giá trị còn thiếu **sau khi đã điều kiện hóa theo các biến đó**.

Ví dụ WEB thiếu amount nhiều hơn STORE, nhưng **bên trong từng kênh**, mẫu amount có giá trị đại diện cho các amount không được ghi. Khi đó imputation hoặc mô hình có điều kiện theo kênh có thể giảm bias so với trung bình chung.

Cách nói **“MAR nghĩa là missing hoàn toàn ngẫu nhiên” là sai**. MAR chỉ nói sự thiếu có thể được giải thích bởi thông tin **đã quan sát**, với những giả định phù hợp.

### 4.3. MNAR — Missing Not At Random

Theo **MNAR**, xác suất thiếu phụ thuộc vào **chính giá trị không quan sát được** hoặc các yếu tố chưa được quan sát, ngay cả sau khi điều kiện hóa theo những trường sẵn có.

Ví dụ hệ thống WEB đặc biệt hay thiếu amount của **đơn có giá trị cao** vì một luồng xử lý ưu đãi khác. Nếu các dòng thiếu có giá trị thật cao hơn dòng còn lại, điền theo trung bình WEB sẽ **đánh giá thấp** doanh thu WEB.

**Không thể nhận dạng chắc chắn cơ chế MNAR chỉ từ phần dữ liệu đã quan sát.** Cần đối soát nguồn gốc, khảo sát luồng xử lý, nhãn bổ sung hoặc **phân tích độ nhạy (sensitivity analysis)** dưới nhiều giả định.

### 4.4. Bảng so sánh cơ chế thiếu

| Cơ chế | Sự phụ thuộc của missingness | Chiến lược đánh giá |
|---|---|---|
| MCAR | Không phụ thuộc giá trị/biến liên quan | So sánh mẫu quan sát, kiểm tra độc lập với biến đã thấy |
| MAR | Phụ thuộc biến đã quan sát | Phân tầng/mô hình có điều kiện, đánh giá theo nhóm |
| MNAR | Còn phụ thuộc giá trị thiếu/biến ẩn | Bằng chứng ngoài mẫu, mô hình nhạy cảm, phân tích bounds |
| **Unknown** | Chưa đủ thông tin | Không gắn nhãn MCAR/MAR một cách chắc chắn |

Các phép kiểm tra thiếu theo nguồn/cohort giúp **bác bỏ những giả định đơn giản** hoặc xác định nơi cần điều tra, nhưng **không chứng minh MAR hay MCAR tuyệt đối**.

## 5. Hợp đồng xử lý trước khi điền một ô

Một chính sách imputation cần chốt **mục đích sử dụng** trước khi chốt thuật toán.

| Thành phần | Hợp đồng minh họa |
|---|---|
| `field` | `order_amount_kvnd` |
| `entity_grain` | Một đơn hàng theo `source,tenant,order_id` |
| `purpose` | **Phân tích mô tả nội bộ**, không thay số tiền quyết toán |
| `missing_semantics` | NULL thật sự thiếu sau khi loại NOT_APPLICABLE |
| `validity_gate` | Dữ liệu amount quan sát phải là số và > 0 |
| `unit/currency` | Nghìn VND, canonical đơn vị |
| `cohort` | `channel=WEB/STORE` |
| `method` | Trung bình toàn tập hoặc theo kênh **để so sánh** |
| `baseline` | Snapshot đã phê duyệt, tách fit/application |
| `min_support` | Ít nhất 5 giá trị quan sát mỗi nhóm **trong ví dụ** |
| `maximum_missing_share` | Ví dụ 25% mỗi cohort để xét auto-release |
| `forbidden_fields` | Account ID, tax ID, beneficiary, legal identity, authoritative payment |
| `status` | OBSERVED / IMPUTED_ESTIMATE / NO_BASELINE / INVALID |
| `provenance` | Raw, method/version, n, baseline_id, source, as-of |
| `review_owner` | Chủ dữ liệu và chủ quy tắc báo cáo |
| `post-check` | KPI bias, impact, nhãn kiểm chứng, rollback |

**Ngưỡng 5 quan sát và 25% thiếu là quy ước minh họa**, không phải chuẩn thống kê chung. Thực tế phải xét độ bất định, phân bố theo nhóm, hậu quả nghiệp vụ và mức độ tin cậy của nguồn.

Trong bộ dữ liệu bài, WEB thiếu **40%**, vượt ngưỡng 25% minh họa. Do đó các phép điền được trình bày **để học và so rủi ro**, không nên tự động phê duyệt cho báo cáo tài chính hoặc công bố là dữ liệu đã hoàn chỉnh.

### 5.1. Một số trường tuyệt đối không tự điền theo thống kê

- **Định danh cá nhân, mã số thuế, số tài khoản thanh toán, người hưởng tiền.**
- **Khóa tham chiếu** cần xác minh từ hệ thống thẩm quyền.
- **Giá trị pháp lý** trong hợp đồng, invoice, giao dịch ghi sổ.
- **Trạng thái nghiệp vụ xác định quyền lợi** nếu thiếu chứng cứ.
- **Mốc sự kiện có ý nghĩa pháp lý**, như thời điểm ký duyệt hoặc thanh toán thực.

Khi thiếu, thường cần **quarantine, retry nguồn, manual review hoặc trạng thái UNKNOWN**. Việc thêm trung bình, mode hay last known value vào những trường này có thể tạo một dữ kiện **không từng tồn tại**.

## 6. Lựa chọn phương pháp bổ sung giá trị thiếu

| Phương pháp | Cách làm | Thích hợp khi | Rủi ro chính |
|---|---|---|---|
| **Constant/default** | Điền một giá trị cố định | Contract nói default thật sự có nghĩa | Sentinel bị nhầm thành dữ liệu thật; bias lớn |
| **Mean** | Điền trung bình các quan sát có sẵn | Phân phối khá ổn, thiếu ít, không dùng cho quyết định nhạy cảm | Co phương sai, dịch mean theo nhóm, nhạy outlier |
| **Median** | Điền trung vị | Numeric lệch hoặc có outlier | Tạo khối giá trị ở median, vẫn không phục hồi correlation |
| **Mode** | Điền giá trị phổ biến nhất | Category có mode thực sự có nghĩa | Che category hiếm, làm giả tỷ trọng |
| **Group-wise** | Mean/median theo kênh, vùng, SKU,... | Những nhóm khác phân phối và có đủ mẫu | Cohort nhỏ, overfitting, MNAR trong nhóm |
| **Forward-fill (LOCF)** | Lấy giá trị có hiệu lực gần nhất trong quá khứ | Trạng thái/sensor **được phép giữ nguyên** trong thời gian giới hạn | Stale value, look-ahead nếu sắp sai, không phù hợp event |
| **Interpolation** | Nội suy giữa hai điểm có thời gian liên tục | Sensor hoặc tín hiệu có quy luật phù hợp | Dựng giá trị chưa từng xảy ra, dùng dữ liệu tương lai |
| **KNN / regression / ML model** | Dự đoán từ nhiều biến đã quan sát | Có tập train đáng tin và đánh giá được | Leakage, bias, sai miền, mất tính giải thích |
| **Multiple imputation** | Tạo nhiều bộ giá trị khả dĩ, gộp kết quả thống kê | Phân tích cần thể hiện **độ bất định** | Cần giả định và phương pháp suy luận phù hợp |
| **Leave NULL + flag** | Không ước lượng, ghi trạng thái thiếu | Khóa quan trọng, tính đúng đắn ưu tiên | Một số phép phân tích không chạy trực tiếp |
| **Source reconciliation** | Nạp lại giá trị từ nguồn có thẩm quyền | Tồn tại nguồn thật và quyền truy cập | Cần đối soát version, event time, quyền riêng tư |

**Một phương pháp không đủ cho tất cả cột.** Một giá trị missing về **thu nhập** khác với missing về **địa chỉ**, **thời gian thanh toán**, **trạng thái hàng tồn**, hoặc **giá trị sensor**.

### 6.1. Mean/median không bảo toàn phân phối

Điền tất cả ô thiếu bằng cùng mean/median làm tăng khối lượng xác suất tại một điểm. Dù mean của một cohort có thể giữ nguyên, **phương sai, phân vị, tương quan và shape** của dữ liệu dẫn xuất thường thay đổi. Không dùng biểu đồ “đẹp sau điền” làm bằng chứng dữ liệu tốt hơn.

### 6.2. Không hiểu nhầm forward fill

Nếu một thiết bị gửi trạng thái **ON** lúc 09:00 và trạng thái thiếu lúc 09:05, chính sách nghiệp vụ có thể cho phép suy ON trong một khoảng ngắn. Nhưng không thể lấy giá trị đơn hàng trước đó để lấp amount của đơn hàng mới chỉ vì cùng khách hàng.

Forward fill phải có:

- **Khóa thực thể** và thứ tự **event time** đáng tin.
- **Giới hạn thời gian** (time-to-live/max gap) và chính sách reset.
- Phân biệt trạng thái **giữ nguyên** với đại lượng **cần đo mới**.
- Không dùng sự kiện **tương lai** trong kết quả phát hành tại thời điểm cũ.
- Giữ `source_event_id`, `source_event_time` của giá trị được mang sang.

## 7. Ví dụ chính: 20 đơn hàng, missing tập trung ở WEB

Dữ liệu minh họa gồm **10 đơn WEB và 10 đơn STORE** cùng ngày nghiệp vụ, giá trị `amount_kvnd` tính bằng **nghìn VND**. Không có giá trị không hợp lệ khác; bốn giá trị NULL đều thuộc WEB.

### 7.1. Kênh WEB

| Order | amount_kvnd | Trạng thái |
|---|---:|---|
| W01 | 100 | OBSERVED |
| W02 | 120 | OBSERVED |
| W03 | 140 | OBSERVED |
| W04 | 160 | OBSERVED |
| W05 | 180 | OBSERVED |
| W06 | 200 | OBSERVED |
| **W07** | **NULL** | MISSING |
| **W08** | **NULL** | MISSING |
| **W09** | **NULL** | MISSING |
| **W10** | **NULL** | MISSING |

Có 6 giá trị quan sát của WEB:

\[
100,\ 120,\ 140,\ 160,\ 180,\ 200.
\]

Tổng **900** (nghìn VND), trung bình quan sát:

\[
\overline x_{\mathrm{WEB,obs}}
=\frac{900}{6}=\boxed{150}.
\]

Tỷ lệ missing của WEB:

\[
\frac4{10}\times100=\boxed{40\%}.
\]

### 7.2. Kênh STORE

| Order | amount_kvnd | Trạng thái |
|---|---:|---|
| S01 | 300 | OBSERVED |
| S02 | 320 | OBSERVED |
| S03 | 340 | OBSERVED |
| S04 | 360 | OBSERVED |
| S05 | 380 | OBSERVED |
| S06 | 400 | OBSERVED |
| S07 | 420 | OBSERVED |
| S08 | 440 | OBSERVED |
| S09 | 460 | OBSERVED |
| S10 | 480 | OBSERVED |

Tổng giá trị STORE:

\[
300+320+\cdots+480=\boxed{3900}
\]

(nghìn VND), trung bình:

\[
\overline x_{\mathrm{STORE,obs}}
=\frac{3900}{10}=\boxed{390}.
\]

Không có giá trị thiếu trong STORE.

### 7.3. Profiling trước khi impute

| Chỉ số | WEB | STORE | ALL |
|---|---:|---:|---:|
| Tổng dòng | 10 | 10 | **20** |
| Có amount quan sát hợp lệ | 6 | 10 | **16** |
| Missing | **4** | 0 | **4** |
| Missing rate | **40,00%** | **0,00%** | **20,00%** |
| Tổng tiền **đã quan sát**, nghìn VND | 900 | 3900 | **4800** |
| Mean **trên dòng quan sát** | 150 | 390 | **300** |
| Tỷ lệ record quan sát | 60% | 100% | **80%** |

Mean toàn tập trên các giá trị hiện có:

\[
\overline x_{\mathrm{obs}}
=\frac{900+3900}{6+10}
=\frac{4800}{16}
=\boxed{300}.
\]

Lưu ý quan trọng: mỗi kênh có **10/20 = 50% tổng số đơn**, nhưng trong **16 đơn đã quan sát amount**, STORE chiếm **10/16 = 62,5%**. Vì STORE có amount lớn hơn WEB, mean trên các giá trị quan sát **bị nghiêng về kênh STORE**. Không cần biết giá trị thật của bốn ô NULL vẫn có thể nhận ra nguy cơ **selection bias theo cohort**.

## 8. Chiến lược A: điền toàn bộ NULL bằng mean chung

Chọn:

\[
\widehat x_{\mathrm{global}}
=\overline x_{\mathrm{obs}}=\boxed{300}.
\]

Điền W07, W08, W09 và W10 đều bằng **300 nghìn VND**.

Tổng WEB sau điền:

\[
900+4\times300=\boxed{2100}.
\]

Mean WEB sau điền:

\[
2100/10=\boxed{210}.
\]

Mean ALL sau điền:

\[
\frac{4800+4\times300}{20}
=\boxed{300}.
\]

| Chỉ số sau global mean imputation | WEB | STORE | ALL |
|---|---:|---:|---:|
| Số dòng có giá trị dẫn xuất | 10 | 10 | 20 |
| Mean dẫn xuất (nghìn VND) | **210** | **390** | **300** |
| Tổng dẫn xuất (nghìn VND) | **2100** | **3900** | **6000** |
| Số giá trị được điền | **4** | 0 | **4** |

Cách này giữ nguyên **mean của toàn bộ các giá trị quan sát** ở mức 300 vì mọi ô NULL được thay đúng mean chung. Nhưng điều đó **không chứng minh mean thật của đủ 20 đơn bằng 300**. Mean WEB bị tăng từ mức 150 trong các đơn quan sát lên 210 chỉ vì dùng thống kê của một quần thể khác.

**Cảnh báo nghiệp vụ:** tổng `6000` là **tổng dẫn xuất chứa ước lượng**, không được ghi thành doanh thu ghi sổ hoặc số tiền thanh toán đã xác minh.

## 9. Chiến lược B: điền theo mean của từng kênh

Với `channel` đã biết và có ý nghĩa nghiệp vụ, chọn:

\[
\widehat x_g
=\mathrm{AVG}(X\mid M=0,\ channel=g).
\]

Ở dữ liệu mẫu:

- WEB: mean quan sát **150**.
- STORE: mean quan sát **390**, nhưng không có NULL để điền.

Điền W07–W10 bằng **150**.

Tổng WEB:

\[
900+4\times150=\boxed{1500}.
\]

Mean WEB sau điền:

\[
1500/10=\boxed{150}.
\]

Mean ALL:

\[
\frac{1500+3900}{20}
=\boxed{270}.
\]

| Chỉ số | Raw observed-case | Global mean | Mean theo kênh |
|---|---:|---:|---:|
| Mean trên các giá trị được sử dụng | **300** (16 dòng) | **300** (20 dòng) | **270** (20 dòng) |
| Mean WEB | 150 (6 dòng) | **210** (10 dòng) | **150** (10 dòng) |
| Mean STORE | 390 (10 dòng) | 390 (10 dòng) | 390 (10 dòng) |
| Tổng amount (nghìn VND) | **4800 đã quan sát** | **6000 ước lượng** | **5400 ước lượng** |
| Số ô NULL nguồn | **4** | **4** | **4** |
| Số ô đã được tạo giá trị dẫn xuất | 0 | **4** | **4** |

Giả định **missingness có thể giải thích bằng `channel` và các giá trị quan sát trong mỗi kênh đại diện cho những giá trị thiếu cùng kênh**, cách điền theo kênh có cơ sở tốt hơn global mean. Nhưng điều kiện in đậm chính là **giả định**, không phải điều được xác minh từ dữ liệu đã quan sát.

### 9.1. Phân rã bias do cơ cấu nhóm

Mean trên các đơn **có amount** là trung bình có trọng số theo **cỡ mẫu quan sát**:

\[
\overline x_{\mathrm{observed}}
=\frac6{16}\times150+\frac{10}{16}\times390
=\boxed{300}.
\]

Mean nếu dùng **mỗi kênh chiếm một nửa dân số đơn** và giả định mean nhóm đã quan sát là đại diện:

\[
\widehat\mu_{\mathrm{stratified}}
=0{,}5\times150+0{,}5\times390
=\boxed{270}.
\]

Chênh **30 nghìn VND/đơn** đến từ việc **cỡ mẫu đã quan sát không phản ánh đúng tỷ trọng cohort**. Đây là một tình huống lựa chọn mẫu không cân bằng, rất thường thấy khi một luồng nguồn thiếu trường nhiều hơn luồng khác.

**Không kết luận rằng stratified mean = 270 là “đáp án sự thật”.** Nếu các đơn WEB bị thiếu có giá trị khác phân phối WEB đã quan sát, estimate vẫn lệch.

## 10. Hai kịch bản sự thật ẩn: vì sao không thể chứng minh bằng phép điền

Để minh họa **rủi ro sai lệch**, giả định một cuộc kiểm toán có thể khôi phục giá trị thật của W07–W10 sau này. Lúc tính imputation, **các giá trị này hoàn toàn không được biết** và **không được dùng để fit baseline**.

### 10.1. Kịch bản A: thiếu khá đại diện trong WEB

Giả sử bốn giá trị thật là:

\[
W07..W10=(120,\ 140,\ 160,\ 180).
\]

Tổng bốn giá trị: **600**. Mean thật của 20 đơn:

\[
\mu_{\mathrm{true,A}}
=\frac{4800+600}{20}
=\boxed{270}.
\]

| Ước lượng | Mean toàn tập | Sai lệch so với 270 |
|---|---:|---:|
| Available-case mean | 300 | **+30** |
| Global mean imputation | 300 | **+30** |
| Group mean imputation | **270** | **0** |

Trong kịch bản A, bốn amount thiếu có mean **150** giống các amount quan sát trong WEB. Đây là tình huống phù hợp với giả định missingness **không gây lệch thêm bên trong WEB**. Điền theo kênh phục hồi mean toàn tập **đúng trong ví dụ**, dù vẫn không khôi phục từng số tiền thực.

### 10.2. Kịch bản B: amount cao trong WEB dễ bị thiếu hơn

Giả sử giá trị thật là:

\[
W07..W10=(220,\ 240,\ 260,\ 280).
\]

Tổng bốn giá trị: **1000**. Mean thật:

\[
\mu_{\mathrm{true,B}}
=\frac{4800+1000}{20}
=\boxed{290}.
\]

| Ước lượng | Mean toàn tập | Sai lệch so với 290 |
|---|---:|---:|
| Available-case mean | 300 | **+10** |
| Global mean imputation | 300 | **+10** |
| Group mean imputation | 270 | **−20** |

Trong **kịch bản B**, global mean tình cờ **gần sự thật hơn** theo sai lệch mean toàn tập, dù nó không giải quyết được nguyên nhân cơ chế thiếu. Mean theo nhóm **đánh giá thấp** các amount WEB bị thiếu vì missingness vẫn phụ thuộc giá trị ngay bên trong WEB.

**Điều rút ra:**

1. Không có phương pháp nào được **bảo đảm luôn chính xác** từ thông tin hiện có.
2. Việc chia nhóm có thể giảm bias do **cohort mix**, nhưng không xử lý mọi dạng MNAR.
3. Nếu missingness không thể kiểm chứng, cần **sensitivity analysis** hoặc **khoảng giá trị hợp lý**, không chỉ một điểm ước lượng.
4. Một mean toàn tập trùng đúng trong một kịch bản **không làm cho từng giá trị điền trở thành sự thật**.

### 10.3. Độ nhạy theo mean của các ô thiếu

Gọi \(m\) là **trung bình thật nhưng chưa biết của bốn ô thiếu**. Mean toàn bộ 20 đơn là:

\[
\mu_{\mathrm{all}}(m)
=\frac{4800+4m}{20}
=\boxed{240+0{,}2m}.
\]

Nếu theo hiểu biết nghiệp vụ, \(m\) có thể nằm từ **100 đến 300** (giả định minh họa, phải có cơ sở khi dùng thật), thì:

\[
\mu_{\mathrm{all}}\in
[240+0{,}2\times100,\ 240+0{,}2\times300]
=\boxed{[260,300]}.
\]

Nếu cho phép \(m\) cao hơn, khoảng ước lượng sẽ khác. **Không tự coi [100,300] là một giới hạn dữ liệu thật**; nó phải được xác định từ hợp đồng, dữ liệu lịch sử hoặc điều tra nguồn.

Đối với báo cáo rủi ro, một **range có giả định công khai** thường trung thực hơn một số duy nhất được trình bày như kết quả đo chính xác.

## 11. Dữ liệu được “điền đủ” có thể biến dạng phân phối

Một hậu quả ít được nhận thấy là **mean imputation làm giảm độ phân tán**.

Sáu giá trị WEB quan sát được:

\[
100,120,140,160,180,200
\]

có mean **150**. Tổng bình phương độ lệch quanh mean:

\[
(100-150)^2+(120-150)^2+\cdots+(200-150)^2
=\boxed{7000}.
\]

Phương sai mẫu trên sáu giá trị quan sát:

\[
s^2_{\mathrm{WEB,observed}}
=7000/(6-1)=\boxed{1400}.
\]

Nếu điền bốn ô NULL bằng đúng **150**, ta có 10 giá trị nhưng bốn giá trị mới đều đóng góp **0** vào bình phương độ lệch. Phương sai mẫu trở thành:

\[
s^2_{\mathrm{WEB,imputed}}
=7000/(10-1)
\approx\boxed{777{,}78}.
\]

**Phương sai giảm từ 1400 xuống 777,78** dù không có bằng chứng nào cho thấy hành vi mua sắm thực sự ít biến động hơn. Hơn nữa, median, quantiles và hình dạng histogram sẽ có một **cụm giả tạo ở 150**.

Tác động downstream có thể gồm:

- Khoảng tin cậy **hẹp giả tạo** nếu bỏ qua bất định của imputation.
- Mô hình dự báo **học quá nhiều giá trị mean**.
- Tương quan giữa amount với các biến khác bị suy giảm hoặc méo.
- Drift detector nhìn thấy một đỉnh mới vì cùng một giá trị được điền nhiều lần.
- Tỷ lệ đơn vượt ngưỡng kinh doanh bị giảm giả tạo.
- Số lượng giao dịch, tổng tiền và phân bố theo nhóm không còn cùng nghĩa giữa **raw** và **derived**.

### 11.1. Nhãn “đã điền” là một phần dữ liệu

Luôn giữ ít nhất:

~~~text
record_id
amount_raw
amount_imputed
was_imputed
imputation_method
imputation_rule_version
baseline_id
baseline_group
baseline_sample_n
source_snapshot_id
evaluated_at
imputed_at
imputation_status
missing_reason
~~~

Một downstream consumer phải có khả năng yêu cầu **“chỉ lấy amount thật đã quan sát”**, **“lấy cả amount dẫn xuất với cờ phân biệt”** hoặc **“không chấp nhận giá trị ước lượng”**.

## 12. Chọn baseline và phòng tránh data leakage

Imputation dùng trung bình/mô hình cần được **fit** trên tập đã phê duyệt, rồi **apply** cho tập mới. Nếu công cụ tính cả các dòng thuộc tương lai hoặc test set rồi dùng kết quả dự đoán, nó có thể tạo **data leakage**.

### 12.1. Trình tự đúng cho mô hình dự đoán

~~~mermaid
flowchart TD
    A["Raw + source contract + snapshot"] --> B["Phân loại missing, invalid, not-applicable"]
    B --> C["Chia train/validation/test theo thời gian/thực thể"]
    C --> D["Fit imputer CHỈ trên train được phép"]
    D --> E["Đóng băng baseline, group stats, encoder, version"]
    E --> F["Apply với validation/test/production"]
    F --> G["Giữ imputed flag + provenance + uncertainty"]
    G --> H["Đánh giá downstream và bias theo cohort"]
    H --> I["Review/phê duyệt hoặc rollback"]
~~~

**Không fit trên test** rồi đánh giá performance của model trên chính test như thể chưa từng thấy dữ liệu ấy. Với time series, không lấy observation ở **sau event time** để fill ngược một record rồi công bố dự đoán real-time tại mốc trước đó.

**Ví dụ trong bài** fit trên những amount quan sát **trong cùng snapshot** để minh họa về phép đo thống kê và selection bias, **không phải pipeline predictive production**. Khi triển khai thực, cần quyết định rõ có được phép dùng batch hiện tại cho **retrospective descriptive analytics** hay phải dùng **baseline lịch sử đã chốt**.

### 12.2. Baseline theo nhóm và fallback

Một chính sách:

1. Chọn baseline **đúng metric, currency/unit, source/cohort, thời gian hiệu lực**.
2. Nếu cohort có đủ `sample_n`, dùng estimator đã duyệt.
3. Nếu thiếu mẫu, **không tự động dùng global mean** vì global có thể sai phân phối.
4. Có thể dùng **parent cohort đã kiểm định tương đồng** hoặc baseline lịch sử nếu có quyền phê duyệt.
5. Nếu vẫn không có baseline đủ tin cậy, giữ NULL và `NO_BASELINE/NEEDS_REVIEW`.
6. Báo **tỷ lệ không thể impute**, `fallback_level` và **số lần lỗi nguồn lặp lại**.

Một số trường hợp không thể impute vì **không có logic nghiệp vụ hợp lệ**, chứ không phải do thiếu thuật toán tốt.

## 13. PostgreSQL: tạo dữ liệu ví dụ tái lập

Các câu lệnh dưới đây dùng **TEMP TABLE** trong một session PostgreSQL; không sửa dữ liệu sản xuất.

Giả định `business_date=2026-12-09`, `loaded_at` cố định để minh họa snapshot có thể tái lập. `amount_kvnd` là **nghìn VND**, không phải VND. Mọi giá trị hiện diện đều >0 theo contract.

~~~sql
CREATE TEMP TABLE dq_demo_orders_missing (
    order_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL CHECK (
        channel IN ('WEB','STORE')
    ),
    amount_kvnd NUMERIC(12,2),
    business_date DATE NOT NULL,
    loaded_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_demo_orders_missing
    (order_id,channel,amount_kvnd,business_date,loaded_at)
VALUES
('W01','WEB',100,'2026-12-09','2026-12-10 08:00+07'),
('W02','WEB',120,'2026-12-09','2026-12-10 08:00+07'),
('W03','WEB',140,'2026-12-09','2026-12-10 08:00+07'),
('W04','WEB',160,'2026-12-09','2026-12-10 08:00+07'),
('W05','WEB',180,'2026-12-09','2026-12-10 08:00+07'),
('W06','WEB',200,'2026-12-09','2026-12-10 08:00+07'),
('W07','WEB',NULL,'2026-12-09','2026-12-10 08:00+07'),
('W08','WEB',NULL,'2026-12-09','2026-12-10 08:00+07'),
('W09','WEB',NULL,'2026-12-09','2026-12-10 08:00+07'),
('W10','WEB',NULL,'2026-12-09','2026-12-10 08:00+07'),

('S01','STORE',300,'2026-12-09','2026-12-10 08:00+07'),
('S02','STORE',320,'2026-12-09','2026-12-10 08:00+07'),
('S03','STORE',340,'2026-12-09','2026-12-10 08:00+07'),
('S04','STORE',360,'2026-12-09','2026-12-10 08:00+07'),
('S05','STORE',380,'2026-12-09','2026-12-10 08:00+07'),
('S06','STORE',400,'2026-12-09','2026-12-10 08:00+07'),
('S07','STORE',420,'2026-12-09','2026-12-10 08:00+07'),
('S08','STORE',440,'2026-12-09','2026-12-10 08:00+07'),
('S09','STORE',460,'2026-12-09','2026-12-10 08:00+07'),
('S10','STORE',480,'2026-12-09','2026-12-10 08:00+07');

CREATE TEMP VIEW dq_demo_orders_scoped AS
SELECT *
FROM dq_demo_orders_missing
WHERE business_date = DATE '2026-12-09'
  AND loaded_at <= TIMESTAMPTZ
      '2026-12-10 12:00+07';
~~~

**Tính cùng snapshot:** bài dùng một thời điểm as-of duy nhất. Trong hệ thống thật, khi source cập nhật một order sau thời điểm này, cần có snapshot hoặc CDC state bền vững; chỉ lọc `loaded_at <= as_of` trên bảng hiện tại **không đủ** để tái lập lịch sử nếu dòng đã bị UPDATE tại chỗ.

### 13.1. Đo missingness trước khi điền

~~~sql
SELECT
    channel,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd IS NULL
    ) AS missing_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd IS NOT NULL
          AND amount_kvnd <= 0
    ) AS invalid_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd > 0
    ) AS observed_valid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE amount_kvnd IS NULL
        ) / NULLIF(COUNT(*),0), 2
    ) AS raw_missing_pct,
    SUM(amount_kvnd) FILTER (
        WHERE amount_kvnd > 0
    ) AS observed_sum_kvnd,
    ROUND(
        AVG(amount_kvnd) FILTER (
            WHERE amount_kvnd > 0
        ), 2
    ) AS observed_mean_kvnd
FROM dq_demo_orders_scoped
GROUP BY channel
ORDER BY channel;
~~~

Kết quả:

| channel | total_rows | missing_rows | invalid_rows | observed_valid_rows | raw_missing_pct | observed_sum_kvnd | observed_mean_kvnd |
|---|---:|---:|---:|---:|---:|---:|---:|
| STORE | 10 | 0 | 0 | 10 | **0,00** | **3900** | **390,00** |
| WEB | 10 | 4 | 0 | 6 | **40,00** | **900** | **150,00** |

**Không dùng `COUNT(amount_kvnd)` làm tổng số record** vì `COUNT(col)` bỏ NULL. Dùng `COUNT(*)` làm mẫu số raw missing rate, sau khi đã lọc đúng những record **được kỳ vọng phải có amount**.

## 14. PostgreSQL: baseline global và baseline theo kênh

Trong một phép so sánh **minh họa trên cùng batch**, ta tính mean từ **chỉ các giá trị hiện diện và hợp lệ**. Nếu real pipeline phải fit từ lịch sử, thay CTE `eligible` bằng bảng baseline được phê duyệt và có phiên bản.

~~~sql
WITH eligible AS (
    SELECT channel, amount_kvnd
    FROM dq_demo_orders_scoped
    WHERE amount_kvnd > 0
),
global_stats AS (
    SELECT
        COUNT(*) AS n,
        AVG(amount_kvnd) AS mean_kvnd,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS median_kvnd
    FROM eligible
),
channel_stats AS (
    SELECT
        channel,
        COUNT(*) AS n,
        AVG(amount_kvnd) AS mean_kvnd,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS median_kvnd
    FROM eligible
    GROUP BY channel
)
SELECT
    c.channel,
    c.n AS channel_support_n,
    ROUND(c.mean_kvnd,2) AS channel_mean,
    ROUND(c.median_kvnd::NUMERIC,2) AS channel_median,
    g.n AS global_support_n,
    ROUND(g.mean_kvnd,2) AS global_mean
FROM channel_stats AS c
CROSS JOIN global_stats AS g
ORDER BY c.channel;
~~~

Kết quả:

| channel | channel_support_n | channel_mean | channel_median | global_support_n | global_mean |
|---|---:|---:|---:|---:|---:|
| STORE | 10 | **390,00** | **390,00** | 16 | **300,00** |
| WEB | 6 | **150,00** | **150,00** | 16 | **300,00** |

**Median tình cờ bằng mean trong bộ ví dụ vì mỗi nhóm có dãy số đối xứng**. Điều đó không có nghĩa hai phương pháp tương đương trên dữ liệu thực hoặc có phân phối lệch.

### 14.1. Cách dùng baseline lịch sử trong production

Một bảng tham khảo có thể lưu:

~~~text
baseline_id
field_name
unit
currency
source_system
cohort_key
train_window_start
train_window_end
fitted_at
fit_snapshot_id
sample_n
missing_n
mean_value
median_value
method_version
eligibility_rule_version
approved_at
valid_from
valid_to
baseline_status
~~~

Khi áp dụng, chọn **đúng baseline có hiệu lực tại thời điểm cần chấm**, không tự tính mean lại mỗi lần tải một phần dữ liệu. Nếu chạy trên dữ liệu streaming, tránh để **mean thay đổi theo thời điểm nạp** làm hai record cùng ngày nhưng được điền bằng hai mức khác nhau mà không được giải thích.

## 15. PostgreSQL: xuất hai phương án điền mà không ghi đè raw

Tạo một `TEMP VIEW` để **so sánh** global mean và channel mean. Những giá trị hiện diện, hợp lệ được **giữ nguyên**. Với group không đủ **5 mẫu quan sát**, giữ NULL và ghi `NO_BASELINE`; không mặc nhiên fallback về global mean.

~~~sql
CREATE TEMP VIEW dq_demo_imputation_results AS
WITH scoped AS (
    SELECT *
    FROM dq_demo_orders_scoped
),
eligible AS (
    SELECT *
    FROM scoped
    WHERE amount_kvnd > 0
),
global_baseline AS (
    SELECT
        COUNT(*) AS support_n,
        AVG(amount_kvnd) AS mean_kvnd
    FROM eligible
),
group_baseline AS (
    SELECT
        channel,
        COUNT(*) AS support_n,
        AVG(amount_kvnd) AS mean_kvnd
    FROM eligible
    GROUP BY channel
)
SELECT
    s.order_id, s.channel, s.business_date,
    s.amount_kvnd AS amount_raw_kvnd,
    (s.amount_kvnd IS NULL) AS was_missing,
    gb.support_n AS channel_support_n,
    gb.mean_kvnd AS channel_baseline_mean,
    all_b.support_n AS global_support_n,
    all_b.mean_kvnd AS global_baseline_mean,

    CASE
        WHEN s.amount_kvnd > 0
            THEN s.amount_kvnd
        WHEN s.amount_kvnd IS NULL
          AND all_b.support_n >= 5
            THEN all_b.mean_kvnd
        ELSE NULL
    END AS amount_after_global,

    CASE
        WHEN s.amount_kvnd > 0
            THEN s.amount_kvnd
        WHEN s.amount_kvnd IS NULL
          AND gb.support_n >= 5
            THEN gb.mean_kvnd
        ELSE NULL
    END AS amount_after_channel,

    CASE
        WHEN s.amount_kvnd IS NOT NULL
         AND s.amount_kvnd <= 0 THEN 'INVALID_VALUE'
        WHEN s.amount_kvnd IS NOT NULL
            THEN 'OBSERVED_VALID'
        WHEN gb.support_n >= 5
            THEN 'IMPUTED_ESTIMATE'
        ELSE 'NO_BASELINE'
    END AS channel_imputation_status,

    CASE
        WHEN s.amount_kvnd IS NULL
          AND gb.support_n >= 5
            THEN 'CHANNEL_MEAN_DEMO_V1'
        WHEN s.amount_kvnd IS NOT NULL
            THEN 'NONE'
        ELSE 'NOT_APPLIED'
    END AS channel_method,

    'dq-demo-20261210T1200'::TEXT
        AS source_snapshot_id,
    'in-batch-demo-v1'::TEXT
        AS baseline_id,
    TIMESTAMPTZ '2026-12-10 12:00+07'
        AS evaluated_at

FROM scoped AS s
LEFT JOIN group_baseline AS gb
  ON gb.channel = s.channel
CROSS JOIN global_baseline AS all_b;
~~~

Kiểm tra các dòng gốc thiếu:

~~~sql
SELECT
    order_id, channel, amount_raw_kvnd,
    ROUND(amount_after_global,2) AS global_imputed,
    ROUND(amount_after_channel,2) AS channel_imputed,
    channel_support_n,
    channel_method, channel_imputation_status
FROM dq_demo_imputation_results
WHERE was_missing
ORDER BY order_id;
~~~

Kết quả:

| order_id | raw | global_imputed | channel_imputed | channel_support_n | channel_method | status |
|---|---|---:|---:|---:|---|---|
| W07 | NULL | **300** | **150** | 6 | CHANNEL_MEAN_DEMO_V1 | IMPUTED_ESTIMATE |
| W08 | NULL | **300** | **150** | 6 | CHANNEL_MEAN_DEMO_V1 | IMPUTED_ESTIMATE |
| W09 | NULL | **300** | **150** | 6 | CHANNEL_MEAN_DEMO_V1 | IMPUTED_ESTIMATE |
| W10 | NULL | **300** | **150** | 6 | CHANNEL_MEAN_DEMO_V1 | IMPUTED_ESTIMATE |

**Kết quả là derived estimate, không phải correction.** Bốn amount gốc vẫn NULL trong bảng nguồn.

### 15.1. Tính các tổng/mean sau điền

~~~sql
SELECT
    channel,
    COUNT(*) AS record_n,
    COUNT(*) FILTER (
        WHERE was_missing
    ) AS source_missing_n,
    ROUND(AVG(amount_raw_kvnd),2) AS observed_mean,
    ROUND(AVG(amount_after_global),2) AS global_mean,
    ROUND(AVG(amount_after_channel),2) AS channel_mean,
    ROUND(SUM(amount_raw_kvnd),2) AS observed_sum,
    ROUND(SUM(amount_after_global),2) AS global_sum,
    ROUND(SUM(amount_after_channel),2) AS channel_sum
FROM dq_demo_imputation_results
GROUP BY channel
ORDER BY channel;
~~~

Kết quả:

| channel | record_n | source_missing_n | observed_mean | global_mean | channel_mean | observed_sum | global_sum | channel_sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| STORE | 10 | 0 | 390 | 390 | 390 | 3900 | 3900 | 3900 |
| WEB | 10 | 4 | 150 | 210 | 150 | 900 | 2100 | 1500 |

Tổng hợp toàn bộ population:

~~~sql
SELECT
    COUNT(*) AS total_records,
    COUNT(amount_raw_kvnd) AS observed_count,
    COUNT(*) FILTER (
        WHERE was_missing
    ) AS missing_count,
    COUNT(amount_after_global) AS usable_global_count,
    COUNT(amount_after_channel) AS usable_channel_count,
    ROUND(AVG(amount_raw_kvnd),2) AS observed_mean,
    ROUND(AVG(amount_after_global),2) AS global_mean,
    ROUND(AVG(amount_after_channel),2) AS channel_mean,
    ROUND(SUM(amount_raw_kvnd),2) AS observed_sum,
    ROUND(SUM(amount_after_global),2) AS global_sum,
    ROUND(SUM(amount_after_channel),2) AS channel_sum
FROM dq_demo_imputation_results;
~~~

Kết quả:

| total_records | observed_count | missing_count | usable_global_count | usable_channel_count | observed_mean | global_mean | channel_mean | observed_sum | global_sum | channel_sum |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **20** | **16** | **4** | **20** | **20** | **300** | **300** | **270** | **4800** | **6000** | **5400** |

**Không diễn giải `usable_channel_count=20` là raw completeness = 100%.** Đó là **số giá trị dẫn xuất có thể dùng theo phương pháp minh họa**; raw completeness vẫn là **16/20=80%**.

### 15.2. KPI sau điền phải giữ mẫu số ban đầu

~~~sql
SELECT
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
        WHERE amount_raw_kvnd IS NULL
    ) AS source_missing_rows,
    COUNT(*) FILTER (
        WHERE channel_imputation_status = 'IMPUTED_ESTIMATE'
    ) AS imputed_rows,
    COUNT(*) FILTER (
        WHERE channel_imputation_status = 'NO_BASELINE'
    ) AS no_baseline_rows,
    COUNT(*) FILTER (
        WHERE channel_imputation_status = 'OBSERVED_VALID'
    ) AS observed_valid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE amount_raw_kvnd IS NULL
        ) / NULLIF(COUNT(*),0),2
    ) AS raw_missing_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE channel_imputation_status = 'IMPUTED_ESTIMATE'
        ) / NULLIF(COUNT(*),0),2
    ) AS population_imputation_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE channel_imputation_status = 'IMPUTED_ESTIMATE'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE amount_raw_kvnd IS NULL
        ),0),2
    ) AS missing_cells_imputed_pct
FROM dq_demo_imputation_results;
~~~

Kết quả:

| input_rows | source_missing_rows | imputed_rows | no_baseline_rows | observed_valid_rows | raw_missing_pct | population_imputation_pct | missing_cells_imputed_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **20** | **4** | **4** | **0** | **16** | **20,00** | **20,00** | **100,00** |

**100% ô thiếu đã có estimate** không đồng nghĩa dữ liệu nguồn được khôi phục 100% hoặc mô hình đạt accuracy 100%. Nó chỉ nói **4/4 ô thiếu được phương pháp này tạo ra một giá trị dẫn xuất**.

## 16. Khi group quá nhỏ: không tự fallback sang mean chung

Giả sử có kênh `PARTNER` mới với 3 đơn quan sát và 12 đơn thiếu. Chạy mean trong nhóm có rủi ro lớn vì **độ bất định cao**. Nhưng lấy mean toàn bộ WEB/STORE có thể còn sai hơn vì source mới khác nghiệp vụ.

Một policy minh bạch:

| Điều kiện | Outcome | Hành động |
|---|---|---|
| Raw có giá trị hợp lệ | OBSERVED_VALID | Giữ nguyên |
| Raw missing, group đủ n và policy cho phép | IMPUTED_ESTIMATE | Tạo derived value, lưu baseline/method |
| Group thiếu mẫu | NO_BASELINE | Giữ NULL; xem xét baseline lịch sử hoặc parent cohort đã duyệt |
| Raw sai miền/parse lỗi | INVALID_VALUE | Không gọi là MISSING; sửa/đối soát riêng |
| Thiếu do `NOT_APPLICABLE` | NOT_APPLICABLE | Không điền |
| Thiếu trên trường cấm impute | BLOCKED_BY_POLICY | Quarantine/review, không tạo giá trị giả |
| Snapshot chưa chốt | PROVISIONAL_WAIT_SOURCE | Chờ dữ liệu có thẩm quyền hoặc watermark |
| Chưa biết missing mechanism | UNKNOWN_BIAS_RISK | Phân tích độ nhạy và giới hạn sử dụng |

Trong ví dụ, dù WEB có **6 mẫu** nên vượt `min_support=5`, **40% missing** có thể khiến policy auto-release chặn. **Đủ n cho phép tính số ≠ đủ bằng chứng để phát hành kết quả nhạy cảm**.

## 17. Forward fill có thời hạn: một ví dụ khác với order amount

**Không áp dụng forward fill cho `amount` của đơn hàng** trong ví dụ vì mỗi đơn là một giao dịch độc lập. Nhưng một chỉ số cảm biến kiểu **trạng thái giữ nguyên tạm thời** có thể có quy tắc khác.

Giả sử thiết bị D1 đo `temperature_c`:

| Device | Time | Giá trị raw |
|---|---|---:|
| D1 | 09:00 | 21,0 |
| D1 | 09:15 | NULL |
| D1 | 10:00 | NULL |
| D1 | 12:30 | NULL |
| D2 | 09:00 | 30,0 |
| D2 | 10:00 | NULL |

Theo một hợp đồng **chỉ phục vụ monitoring**:

- Cho phép carry-forward trong **tối đa 30 phút**.
- Chỉ từ **cùng thiết bị**, cùng đơn vị và cấu hình đã xác minh.
- Dùng nguồn **quá khứ** `source_time < target_time`.
- Không dùng sample invalid hoặc đã bị reset.
- Quá 30 phút thì giữ NULL và `STALE_NO_FILL`.

~~~sql
CREATE TEMP TABLE dq_demo_sensor (
    device_id TEXT NOT NULL,
    measured_at TIMESTAMPTZ NOT NULL,
    temperature_c NUMERIC(6,2),
    PRIMARY KEY (device_id,measured_at)
);

INSERT INTO dq_demo_sensor VALUES
('D1','2026-12-09 09:00+07',21.0),
('D1','2026-12-09 09:15+07',NULL),
('D1','2026-12-09 10:00+07',NULL),
('D1','2026-12-09 12:30+07',NULL),
('D2','2026-12-09 09:00+07',30.0),
('D2','2026-12-09 10:00+07',NULL);

SELECT
    s.device_id, s.measured_at,
    s.temperature_c AS raw_temperature,
    prev.temperature_c AS previous_valid,
    prev.measured_at AS previous_time,
    CASE
        WHEN s.temperature_c IS NOT NULL THEN s.temperature_c
        ELSE prev.temperature_c
    END AS derived_temperature,
    CASE
        WHEN s.temperature_c IS NOT NULL THEN 'OBSERVED'
        WHEN prev.measured_at IS NOT NULL THEN 'FORWARD_FILLED'
        ELSE 'STALE_NO_FILL'
    END AS result_code
FROM dq_demo_sensor AS s
LEFT JOIN LATERAL (
    SELECT
        p.temperature_c, p.measured_at
    FROM dq_demo_sensor AS p
    WHERE p.device_id = s.device_id
      AND p.measured_at < s.measured_at
      AND p.measured_at >=
          s.measured_at - INTERVAL '30 minutes'
      AND p.temperature_c IS NOT NULL
    ORDER BY p.measured_at DESC
    LIMIT 1
) AS prev ON TRUE
ORDER BY s.device_id,s.measured_at;
~~~

Kết quả:

- D1/09:15 được điền **21,0** từ D1/09:00 (cách 15 phút).
- D1/10:00 **không** được điền vì lần đo hợp lệ 09:00 đã cách 60 phút.
- D1/12:30 **không** được điền.
- D2/10:00 **không** được điền vì 09:00 đã cách 60 phút.

**Không dùng hàng đã forward fill làm nguồn mới để kéo dài thời gian hiệu lực**. Query chỉ lấy `temperature_c` thực sự quan sát, tránh biến một sample lúc 09:00 thành “nguồn mới” tại 09:15 rồi kéo vô hạn bằng nhiều điểm NULL liên tiếp.

Nếu đo nhiệt độ môi trường thay đổi rất nhanh hoặc có yêu cầu an toàn, **30 phút cũng có thể quá lâu**. Hợp đồng TTL/điều kiện biến động phải do domain owner duyệt.

## 18. Java 17: giữ raw và so sánh hai phương pháp

Chương trình Java 17 dưới đây tái lập 20 dòng. Nó:

1. Đếm raw missing theo channel.
2. Tính **global mean** trên các giá trị đã quan sát.
3. Tính **channel mean** trên các giá trị đã quan sát trong từng group.
4. Không sửa đối tượng `Order` gốc.
5. Với group chưa có đủ `minSupport=5`, **không tạo imputation**.
6. Ghi kết quả dẫn xuất có `status`, `method`, `supportN` và cờ `wasMissing`.
7. Tính tổng/mean theo từng cách và báo raw completeness riêng.

Để code dễ kiểm tra, `amountKvnd` là `Long` với giá trị nguyên nghìn VND, mean là `double`. **Đây là mô phỏng phân tích**, không phải cách ghi sổ tiền; tiền tệ thực nên dùng `NUMERIC`/`BigDecimal` và quy tắc rounding rõ ràng.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class MissingValueImputation {
    record Order(String id, String channel, Long amountKvnd) {}

    record Baseline(int sampleN, double meanKvnd) {}

    record Derived(
        String orderId,
        String channel,
        Long raw,
        Double globalAmount,
        Double channelAmount,
        boolean wasMissing,
        String status,
        String method,
        int baselineSampleN
    ) {}

    static Baseline fit(List<Long> observed) {
        if (observed.isEmpty()) {
            throw new IllegalArgumentException("No observed amounts");
        }
        double mean = observed.stream()
            .mapToLong(Long::longValue)
            .average()
            .orElseThrow();
        return new Baseline(observed.size(), mean);
    }

    static List<Order> input() {
        return List.of(
            new Order("W01","WEB",100L),
            new Order("W02","WEB",120L),
            new Order("W03","WEB",140L),
            new Order("W04","WEB",160L),
            new Order("W05","WEB",180L),
            new Order("W06","WEB",200L),
            new Order("W07","WEB",null),
            new Order("W08","WEB",null),
            new Order("W09","WEB",null),
            new Order("W10","WEB",null),

            new Order("S01","STORE",300L),
            new Order("S02","STORE",320L),
            new Order("S03","STORE",340L),
            new Order("S04","STORE",360L),
            new Order("S05","STORE",380L),
            new Order("S06","STORE",400L),
            new Order("S07","STORE",420L),
            new Order("S08","STORE",440L),
            new Order("S09","STORE",460L),
            new Order("S10","STORE",480L)
        );
    }

    static void summary(
        String name, List<Derived> output,
        String channel
    ) {
        int count = 0, rawObserved = 0, imputed = 0;
        double globalSum = 0, channelSum = 0;

        for (Derived d : output) {
            if (!"ALL".equals(channel)
                    && !channel.equals(d.channel())) {
                continue;
            }
            count++;
            if (d.raw() != null) rawObserved++;
            if (d.wasMissing()
                    && "IMPUTED_ESTIMATE".equals(d.status())) {
                imputed++;
            }
            if (d.globalAmount() != null) {
                globalSum += d.globalAmount();
            }
            if (d.channelAmount() != null) {
                channelSum += d.channelAmount();
            }
        }

        // Dữ liệu mẫu có đủ baseline nên hai mẫu số đều = count.
        System.out.printf(Locale.ROOT,
            "%s n=%d raw_observed=%d raw_missing=%d "
            + "imputed=%d global_sum=%.2f global_mean=%.2f "
            + "channel_sum=%.2f channel_mean=%.2f%n",
            name, count, rawObserved, count-rawObserved,
            imputed, globalSum, globalSum/count,
            channelSum, channelSum/count);
    }

    public static void main(String[] args) {
        List<Order> records = input();
        final int minSupport = 5;

        List<Long> globalObserved = new ArrayList<>();
        Map<String, List<Long>> observedByChannel =
            new TreeMap<>();

        for (Order row : records) {
            Long amount = row.amountKvnd();
            if (amount != null && amount > 0) {
                globalObserved.add(amount);
                observedByChannel.computeIfAbsent(
                    row.channel(), ignored -> new ArrayList<>()
                ).add(amount);
            }
        }

        Baseline global = fit(globalObserved);
        Map<String, Baseline> groupBaselines = new HashMap<>();
        for (var e : observedByChannel.entrySet()) {
            groupBaselines.put(e.getKey(), fit(e.getValue()));
        }

        List<Derived> results = new ArrayList<>();
        for (Order row : records) {
            Long raw = row.amountKvnd();
            Baseline local = groupBaselines.get(row.channel());

            boolean missing = raw == null;
            boolean invalid = raw != null && raw <= 0;

            Double globalAmount = null;
            Double channelAmount = null;
            String status;
            String method;

            if (invalid) {
                status = "INVALID_VALUE";
                method = "NOT_APPLIED";
            } else if (!missing) {
                globalAmount = raw.doubleValue();
                channelAmount = raw.doubleValue();
                status = "OBSERVED_VALID";
                method = "NONE";
            } else {
                if (global.sampleN() >= minSupport) {
                    globalAmount = global.meanKvnd();
                }
                if (local != null
                        && local.sampleN() >= minSupport) {
                    channelAmount = local.meanKvnd();
                    status = "IMPUTED_ESTIMATE";
                    method = "CHANNEL_MEAN_DEMO_V1";
                } else {
                    status = "NO_BASELINE";
                    method = "NOT_APPLIED";
                }
            }

            results.add(new Derived(
                row.id(), row.channel(), raw,
                globalAmount, channelAmount, missing,
                status, method,
                local == null ? 0 : local.sampleN()
            ));
        }

        System.out.printf(Locale.ROOT,
            "global observed_n=%d mean=%.2f%n",
            global.sampleN(), global.meanKvnd());
        for (var entry : new TreeMap<>(groupBaselines).entrySet()) {
            System.out.printf(Locale.ROOT,
                "%s observed_n=%d mean=%.2f%n",
                entry.getKey(), entry.getValue().sampleN(),
                entry.getValue().meanKvnd());
        }

        for (Derived d : results) {
            if (d.wasMissing()) {
                System.out.printf(Locale.ROOT,
                    "%s status=%s raw=null global=%.2f "
                    + "by_channel=%.2f support_n=%d%n",
                    d.orderId(), d.status(), d.globalAmount(),
                    d.channelAmount(), d.baselineSampleN());
            }
        }

        summary("WEB", results, "WEB");
        summary("STORE", results, "STORE");
        summary("ALL", results, "ALL");
    }
}
~~~

Đầu ra kỳ vọng:

~~~text
global observed_n=16 mean=300.00
STORE observed_n=10 mean=390.00
WEB observed_n=6 mean=150.00
W07 status=IMPUTED_ESTIMATE raw=null global=300.00 by_channel=150.00 support_n=6
W08 status=IMPUTED_ESTIMATE raw=null global=300.00 by_channel=150.00 support_n=6
W09 status=IMPUTED_ESTIMATE raw=null global=300.00 by_channel=150.00 support_n=6
W10 status=IMPUTED_ESTIMATE raw=null global=300.00 by_channel=150.00 support_n=6
WEB n=10 raw_observed=6 raw_missing=4 imputed=4 global_sum=2100.00 global_mean=210.00 channel_sum=1500.00 channel_mean=150.00
STORE n=10 raw_observed=10 raw_missing=0 imputed=0 global_sum=3900.00 global_mean=390.00 channel_sum=3900.00 channel_mean=390.00
ALL n=20 raw_observed=16 raw_missing=4 imputed=4 global_sum=6000.00 global_mean=300.00 channel_sum=5400.00 channel_mean=270.00
~~~

### 18.1. Ranh giới an toàn của mã ví dụ

- `globalAmount` và `channelAmount` là **giá trị ước lượng**, không phải authoritative `amount`.
- Chương trình có dòng `status=NO_BASELINE` cho cohort thiếu mẫu; phần `summary` của ví dụ chia cho `count` vì **chính bộ mẫu này mọi ô đều có estimate**. Với dữ liệu thực, cần **COUNT của các giá trị derived không NULL** và báo **coverage** riêng, không mặc định denominator luôn bằng input count.
- Không dùng `double` như số tiền quyết toán; `BigDecimal`/`NUMERIC` và chính sách làm tròn phù hợp hơn.
- Các quan sát cùng batch được dùng để fit chỉ để **minh họa phép toán**; production predictive cần tách training, validation, test và baseline có hiệu lực theo thời gian.
- Không xử lý `NOT_APPLICABLE` bằng logic NULL chung; cần thêm `missing_reason`, quyền sử dụng và eligibility theo hợp đồng.
- Nếu raw có `amount <=0`, code đánh `INVALID_VALUE` và không impute; nguyên nhân invalid cần được xử lý riêng.
- Cần pin **source snapshot**, **model/baseline version**, **method policy**, `evaluated_at` và rule-owner approval.

## 19. Đánh giá chất lượng imputation: điều gì đo được, điều gì không?

Không thể tính \(\mathrm{MAE}\) trên các giá trị **thực sự chưa biết**. Để đánh giá, phải có **một số giá trị đúng đã được xác minh** hoặc thiết kế thử nghiệm có kiểm soát.

### 19.1. Artificial masking trên dữ liệu đã quan sát

Cách làm:

1. Chọn các dòng **có giá trị thực đã xác minh** làm holdout.
2. **Ẩn** giá trị của một phần dòng theo **thiết kế masking đã ghi lại**, chỉ để phép imputer dự đoán.
3. Fit trên phần **không bị mask**, tuyệt đối không sử dụng giá trị holdout trong baseline.
4. So giá trị dự đoán với giá trị thực của holdout.
5. Lặp qua nhiều fold/time/source để đánh giá ổn định.
6. Công bố **sai số theo nhóm**, raw missingness profile, confidence interval và phạm vi đại diện.

Ví dụ kiểm tra **leave-one-out** trên sáu dòng WEB đã quan sát. Nếu ẩn W02=120, năm giá trị còn lại có mean:

\[
(100+140+160+180+200)/5=\boxed{156}.
\]

Sai số tuyệt đối trên W02:

\[
|156-120|=\boxed{36}.
\]

Nếu ẩn W05=180, mean của năm dòng còn lại:

\[
(100+120+140+160+200)/5=\boxed{144},
\]

và sai số tuyệt đối:

\[
|144-180|=\boxed{36}.
\]

Hai phép thử này cho thấy **impute mean không phục hồi chính xác từng đơn**, ngay cả khi mean của nhóm được ước lượng tốt. Chúng **không chứng minh** mức sai số trên W07–W10 vì cơ chế missing thật có thể khác cơ chế **mask ngẫu nhiên giả lập**.

### 19.2. Các chỉ số đánh giá

| KPI | Công thức/cách đo | Mẫu số và giới hạn |
|---|---|---|
| **MAE** | \(\frac1n\sum|\hat x_i-x_i|\) | Chỉ trên dữ liệu có ground truth để chấm |
| **RMSE** | \(\sqrt{\frac1n\sum(\hat x_i-x_i)^2}\) | Nhạy với lỗi lớn; đơn vị như dữ liệu |
| **Median absolute error** | Trung vị \(|\hat x_i-x_i|\) | Ít bị outlier hơn RMSE |
| **Group bias** | Trung bình \(\hat x-x\) theo kênh/cohort | Dấu cho biết ước lượng cao/thấp |
| **Distribution distance** | Chênh quantile/PSI/KS/JSD giữa dữ liệu tham chiếu và dữ liệu dẫn xuất | Cần cùng scope và cách tính; không tự đo accuracy |
| **Downstream metric change** | Doanh thu dự báo, conversion, score mô hình khi thay imputer | Cần đánh giá thực nghiệm, tránh leakage |
| **Imputation coverage** | Số missing được ước lượng / số missing đủ điều kiện | Đo khả năng tạo giá trị, **không đo đúng/sai** |
| **No-baseline rate** | Missing không đủ căn cứ điền / missing đủ điều kiện | Cần báo lý do và cohort |
| **Source raw completeness** | Số raw quan sát hợp lệ / số record cần có trường | **Không đổi** sau imputation |
| **Provenance completeness** | Derived records có đủ method/version/source/time / derived records | Bảo vệ audit và rollback |

### 19.3. Sai lệch đánh giá do masking không đại diện

Nếu các giá trị thiếu thật là **những đơn có số tiền cao**, trong khi artificial masking được chọn ngẫu nhiên từ những đơn đang quan sát, imputer có thể cho MAE tốt trên masked test nhưng **bias lớn trên missing thực**.

Nên:

- Xem missing rate theo **source, channel, device, time, value proxies**.
- Thiết kế stress scenarios, ví dụ giả định ô thiếu cao hơn mean nhóm **20%, 50%, 100%**.
- Đối soát một mẫu từ **nguồn thứ hai có thẩm quyền** nếu hợp pháp và khả thi.
- Dùng trọng số sampling khi lấy mẫu đã xác minh không đại diện cho population.
- Công bố **uncertainty/assumptions** thay vì một điểm accuracy chắc chắn.

**Missingness mechanism không thể được “sửa” chỉ bằng đổi thuật toán.** Nếu dữ liệu thiếu có hệ thống, sửa nguyên nhân ở nguồn thường có giá trị cao hơn chọn mô hình impute phức tạp hơn.

## 20. Multiple imputation và độ bất định

Single imputation (điền một giá trị duy nhất) dễ khiến downstream xử lý \(\hat x\) như quan sát thật. **Multiple imputation** là một hướng khác cho phân tích thống kê:

1. Tạo **nhiều bản dữ liệu điền** theo mô hình và giả định thiếu đã công bố.
2. Chạy **cùng phép phân tích** trên từng bản.
3. Kết hợp kết quả để phản ánh cả biến thiên trong từng bản lẫn biến thiên giữa các bản imputation.

Đây là một hướng **quản lý bất định** cho ước lượng thống kê, **không chứng minh dữ liệu điền đúng từng ô**. Kết quả phụ thuộc mô hình, giả định MAR/MNAR, nguồn dự báo và quy trình kết hợp. Với yêu cầu chứng từ/ID thật, multiple imputation cũng không biến các giá trị giả định thành sự thật.

Khi trình bày báo cáo, có thể đưa **ước lượng trung tâm + khoảng bất định** thay vì một con số “đã đầy đủ”. Nhưng các KPI hoàn toàn xác định như **số hóa đơn đã phát hành thực tế** vẫn phải dựa vào **nguồn đã xác minh**, không phải kỳ vọng từ mẫu mô phỏng.

### 20.1. Missingness indicator cũng có thể chứa thông tin

Một cờ `was_missing` có thể là tín hiệu hữu ích cho mô hình: ví dụ thiếu `address` liên quan một kiểu onboarding khác. Tuy nhiên:

- Đưa indicator vào model cần đánh giá xem có **leakage từ quá trình vận hành** không.
- Indicator có thể là proxy cho nhóm khách hàng hoặc nguồn dữ liệu; cần giám sát sai lệch theo nhóm được phép.
- Đừng làm mất indicator sau imputation vì như vậy mô hình và reviewer không phân biệt giá trị thật với estimate.
- Không sử dụng cờ thiếu để đưa ra quyết định phân biệt đối xử hoặc truy xuất thông tin bị cố tình che.

## 21. Quy trình xử lý dữ liệu thiếu theo mức độ rủi ro

~~~mermaid
flowchart TD
    A["Raw record + source snapshot"] --> B["Kiểm tra grain, schema, time, missing semantics"]
    B --> C{"Giá trị có thực sự thiếu?"}
    C -- "Không" --> D["OBSERVED / INVALID / NOT_APPLICABLE theo contract"]
    C -- "Có" --> E{"Có thể khôi phục từ nguồn thẩm quyền?"}
    E -- "Có" --> F["SOURCE_RECOVERY + evidence + correction version"]
    E -- "Không" --> G{"Trường/đầu ra có cho phép estimate?"}
    G -- "Không" --> H["NO_IMPUTATION + quarantine/review"]
    G -- "Có" --> I["Chọn baseline đúng as-of/cohort + fit version"]
    I --> J{"Đủ support và policy?"}
    J -- "Không" --> K["NO_BASELINE / PROVISIONAL"]
    J -- "Có" --> L["Derived imputation + was_missing + provenance"]
    L --> M["Validation: bias, MAE/holdout, distribution, downstream"]
    M --> N{"Được duyệt cho mục đích này?"}
    N -- "Có" --> O["Publish derived view + risk labeling"]
    N -- "Không" --> H
    F --> P["Re-evaluate quality + source lineage"]
    O --> P
    K --> P
    H --> P
~~~

**Ưu tiên thứ tự hành động:**

1. Xác định **vì sao thiếu**: trường không áp dụng, nguồn trễ, lỗi parse, chưa có chứng từ, xóa có chủ đích?
2. Kiểm tra **có thể lấy lại dữ liệu thật** không.
3. Với trường nghiêm trọng, cân nhắc **chặn, quarantine, review hoặc trạng thái unknown**.
4. Với mục đích cho phép estimate, chọn phương pháp và cohort có căn cứ.
5. Giữ **raw và imputed ở hai cột/lớp phân biệt**.
6. Đo **coverage, bias, imputation uncertainty, downstream impact**.
7. Chốt **owner, version, SLA, rollback và cách tái đánh giá khi nguồn đến muộn**.

## 22. Dữ liệu đến muộn, backfill và giữ lịch sử

Một giá trị thiếu ở 10:00 có thể có bản ghi thật từ hệ thống nguồn đến lúc 15:00. Nếu pipeline đã impute lúc 10:30 thì cần:

- Giữ `raw_as_of_10_30=NULL`, `imputed_as_of_10_30=...`, `method_version`.
- Khi chứng từ/source value đến, ghi `observed_at=15:00` hoặc CDC event time tương ứng.
- Tạo **phiên bản kết quả mới**, ưu tiên giá trị có bằng chứng cho mục đích được phép.
- Đánh dấu estimate trước đó **SUPERSEDED**, không xóa dấu vết.
- Recompute các aggregate/model/downstream report đã sử dụng estimate nếu cần.
- Nếu báo cáo đã công bố bị ảnh hưởng, áp dụng quy trình **restatement** phù hợp.

**Không dùng giá trị thật đến lúc 15:00 để giả vờ pipeline 10:30 đã biết giá trị ấy.** Đánh giá retrospective được phép dùng nhãn xuất hiện sau này để **kiểm tra sai số của estimate quá khứ**, nhưng phải lưu cả **prediction as-of** và **label as-of**.

### 22.1. Snapshot của mô hình imputation

Một record kết quả có thể gồm:

~~~text
imputation_event_id: imp-20261210-0007
source_record_id: W07
source_snapshot_id: orders-asof-20261210T1200
field_name: amount_kvnd
raw_value: null
derived_value: 150.00
derived_value_unit: thousand_VND
was_missing: true
missing_reason: SOURCE_ABSENT
imputation_method: CHANNEL_MEAN
imputation_method_version: v1
cohort_key: WEB
baseline_snapshot_id: demo-same-batch-v1
baseline_support_n: 6
evaluated_at: 2026-12-10T12:00:00+07:00
result_status: IMPUTED_ESTIMATE
allowed_purpose: internal_analytics_demo
approved_for_financial_ledger: false
result_version: 1
superseded_by: null
~~~

Đây là ví dụ **metadata của bản ghi dẫn xuất**, không phải chỉ dẫn sửa YAML của bài. Khi có giá trị nguồn thật, liên kết `superseded_by` và phát hành một result version mới.

## 23. Giám sát sau khi áp dụng imputation

Một dashboard nên báo **raw quality và derived usability song song**:

| KPI | Công thức hoặc cách đo | Điều cần chú ý |
|---|---|---|
| **Raw missing rate** | Số thiếu / số record thuộc scope yêu cầu | **Không được giảm giả vì imputation** |
| **Missing by cohort** | Raw missing theo channel/source/time | Phát hiện nguồn hỏng có hệ thống |
| **Imputation coverage** | Missing được tạo estimate / missing đủ điều kiện | Không phải accuracy |
| **Derived availability** | Số usable observed+imputed / tổng required | Chỉ là khả dụng dẫn xuất |
| **No-baseline rate** | Missing không có baseline đủ tin cậy / missing eligible | Cold start, cohort nhỏ |
| **Invalid-rate** | Raw sai domain/parse / tổng input phù hợp | Không impute lẫn với missing |
| **Imputed share by feature** | Số estimate / tổng record | Chặn phụ thuộc quá nhiều vào giá trị giả |
| **Baseline support n** | Số mẫu quan sát dùng fit | Độ ổn định của mean/median |
| **Source-vs-derived drift** | Chênh mean/quantile/variance trước/sau fill | Phát hiện phân phối bị làm phẳng |
| **MAE/RMSE trên kiểm chứng** | So estimate với chứng cứ/holdout | Phụ thuộc cơ chế lấy mẫu/nhãn |
| **Bias by cohort** | Trung bình sai lệch theo nhóm khi có nhãn | Không che nhóm bị lệch |
| **Downstream KPI sensitivity** | Metric khi dùng observed-only, global, group, scenarios | Phơi bày phụ thuộc vào giả định |
| **Estimate supersession rate** | Estimate bị thay bởi raw thật sau khi đến muộn | Đo khả năng phục hồi nguồn |
| **Correction latency** | Thời gian từ missing phát hiện đến có dữ liệu thật | Timeliness của xử lý |
| **Version mismatch** | Derived dùng baseline/rule sai hiệu lực | Ngăn so dữ liệu không tương đương |

**Cảnh báo theo rủi ro minh họa:**

- **CRITICAL:** imputed amount được sử dụng để ghi sổ/thanh toán mặc dù policy cấm.
- **HIGH:** missing rate của một nguồn vượt ngưỡng phê duyệt hoặc có lỗi hệ thống.
- **HIGH:** mô hình sử dụng dữ liệu sau as-of hoặc toàn bộ validation/test để fit.
- **WARNING:** tỉ lệ imputed trong một cohort tăng mạnh, model baseline sắp hết hiệu lực.
- **UNKNOWN:** không đủ nhãn để ước lượng bias, cơ chế thiếu có dấu hiệu MNAR.

**Không đánh “tốt” chỉ vì số NULL của bảng dẫn xuất giảm.** Chất lượng xử lý được đo bằng **tính minh bạch, khả năng truy nguyên, mức sai lệch sau review và tính thích hợp với quyết định nghiệp vụ**.

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Thay mọi NULL bằng 0 | Tạo giá trị không có thật, làm lệch mean/tổng | Phân loại missing, xem domain |
| Điền mean chung khi cohort khác phân phối | Selection bias, WEB bị đẩy mean lên | Profiling thiếu theo nhóm, group baseline có kiểm định |
| Coi group mean luôn tốt hơn | Vẫn sai khi MNAR trong nhóm | Sensitivity analysis, nguồn kiểm chứng |
| Lấy mean/median rồi ghi đè raw | Mất bằng chứng và tính chính xác | Derived column + provenance |
| Điền customer_id bằng mode | Gán sai thực thể, rủi ro privacy/financial | No-impute, truy nguồn hoặc review |
| Điền amount để chốt sổ | Biến estimate thành giao dịch thật | Hard gate/hạn chế purpose |
| Dùng dữ liệu tương lai để fill quá khứ | Look-ahead/data leakage | Temporal split và as-of |
| Fit imputer trên cả test | Đánh giá downstream quá lạc quan | Fit train-only |
| Ffill vô hạn hoặc qua nhiều entity | Stale value, phá temporal consistency | Same entity + TTL + reset policy |
| Dùng row imputed làm source ffill mới | Kéo dài giá trị cũ quá TTL | Chỉ carry observed source |
| Chọn cohort quá nhỏ | Mean dao động mạnh | Min n, baseline fallback/NO_BASELINE |
| Tự fallback sang global khi group không đủ | Che khác biệt phân phối | Fallback cần chứng cứ và phê duyệt |
| Xem derived non-null là raw completeness | Báo cáo chất lượng 100% giả | Báo raw missing rate riêng |
| Dùng MAE trên random masking để kết luận MNAR ổn | Evaluation sample không đại diện | Stress test, kiểm chứng nguồn khác |
| Bỏ `was_missing` sau fill | Không thể audit, model không biết nguồn ước lượng | Lưu indicator và method |
| Không lưu mean/baseline version | Không tái lập kết quả lịch sử | Snapshot, fit version, result version |
| Điền trường không áp dụng | Tạo sự kiện giả, tăng sai lệch | NOT_APPLICABLE không impute |
| Gộp invalid parse với NULL | Không biết vấn đề do đâu | Validity gate riêng |
| Không xét variance/correlation | Dữ liệu bị làm phẳng mà dashboard không báo | Kiểm tra phân phối và downstream sensitivity |
| Chỉ kiểm tra mean tổng | Bias ở nhóm nhỏ bị che | Group-level metrics |
| Xóa finding missing sau khi điền | Hệ thống tưởng nguồn đã sửa | Giữ raw finding và lineage |
| Cộng giá trị imputed vào báo cáo authoritative | Phóng đại/ước lượng nhầm thành doanh thu | Dùng dữ liệu thật đã đối soát |

## 25. Bài tập thực hành

Một đội dữ liệu cần bổ sung giá trị `amount` **chỉ để nghiên cứu mô phỏng**; chưa được phép dùng cho hạch toán. Có 10 đơn thuộc hai kênh A và B.

| Record | Channel | amount |
|---|---|---:|
| A1 | A | 10 |
| A2 | A | 20 |
| A3 | A | 30 |
| A4 | A | NULL |
| A5 | A | NULL |
| B1 | B | 70 |
| B2 | B | 80 |
| B3 | B | 90 |
| B4 | B | 100 |
| B5 | B | 110 |

Hai kênh có cùng số record, nhưng chỉ A có missing. Dùng **mean của giá trị hiện diện**; không có giá trị invalid.

### Câu hỏi

1. Có bao nhiêu record, bao nhiêu amount đã quan sát và bao nhiêu amount NULL? Tính raw completeness/missing rate toàn tập.
2. Tính raw missing rate theo kênh A và B.
3. Tính mean quan sát của A, B và toàn bộ những amount hiện diện.
4. Nếu điền cả A4/A5 bằng **global mean**, total và mean của A sau điền là bao nhiêu?
5. Nếu điền A4/A5 bằng **mean A**, total và mean của A sau điền là bao nhiêu?
6. Tính mean toàn bộ 10 record theo hai phương pháp; chênh bao nhiêu?
7. Nếu kiểm chứng sau này cho biết A4=15 và A5=25, mean thật toàn tập là bao nhiêu? Phương pháp nào đúng mean tổng hơn?
8. Nếu thực tế A4=45 và A5=55, mean thật toàn tập là bao nhiêu? Hai ước lượng lệch bao nhiêu?
9. Nếu group A có 80% missing và chỉ một quan sát, nên tự điền group mean không? Vì sao?
10. Vì sao mean imputation có thể giảm phương sai ngay cả khi mean nhóm đúng?
11. Tại sao `COUNT(amount)` khác `COUNT(*)` khi tính raw missing rate?
12. Khi dữ liệu mới đến sau thời điểm imputation và có giá trị thật, cần thay đổi những gì trong lineage và báo cáo?
13. Nêu ba trường **không nên tự impute bằng thống kê** và giải thích hậu quả.
14. Viết SQL PostgreSQL tính mean theo kênh và dùng `COALESCE` vào **cột dẫn xuất**, không overwrite raw; cần điều kiện an toàn nào khi dùng?
15. Đề xuất ít nhất **10 metadata** để tái lập một giá trị imputed sau một tháng.

### 25.1. Đáp án gợi ý

**Câu 1–3.**

- Tổng record: **10**.
- Raw observed: **8**, missing: **2**.
- Raw completeness \(=8/10=\boxed{80\%}\), missing rate \(=2/10=\boxed{20\%}\).
- A: **2/5 = 40% missing**, 3 quan sát có tổng 60, mean \(\boxed{20}\).
- B: **0/5 = 0% missing**, 5 quan sát có tổng 450, mean \(\boxed{90}\).
- Global observed mean:

\[
(60+450)/8=\boxed{63{,}75}.
\]

**Câu 4.** Global mean 63,75 cho A4/A5. A có tổng:

\[
60+2\times63{,}75=\boxed{187{,}50},
\]

mean A \(187{,}50/5=\boxed{37{,}50}\).

**Câu 5.** Group mean của A là 20. Tổng A:

\[
60+2\times20=\boxed{100},
\]

mean A \(100/5=\boxed{20}\).

**Câu 6.** Global-imputed total \(510+2(63{,}75)=637{,}50\), mean \(637{,}50/10=\boxed{63{,}75}\). Group-imputed total \(510+2(20)=550\), mean \(550/10=\boxed{55}\). Chênh **8,75** đơn vị/record.

**Câu 7.** Nếu hai giá trị thật là 15 và 25, tổng giá trị thật:

\[
510+15+25=\boxed{550},
\]

mean thật = **55**. Group mean imputation cho mean tổng đúng trong kịch bản này; global mean **cao hơn 8,75**.

**Câu 8.** Nếu hai giá trị thật là 45 và 55, tổng thật \(510+100=610\), mean thật \(\boxed{61}\). Global mean **63,75**, lệch **+2,75**; group mean **55**, lệch **−6**. Không có cách điền luôn thắng khi giá trị ẩn chưa biết.

**Câu 9.** Không nên mặc định. Một giá trị không đủ để kết luận mean nhóm ổn định; cần tăng thông tin/đối soát, xem baseline lịch sử, parent cohort có điều kiện hoặc để `NO_BASELINE`.

**Câu 10.** Các ô mới đều bằng mean, không đóng góp độ lệch quanh mean nhưng làm số quan sát tăng; sample variance và shape bị giảm/biến đổi một cách nhân tạo.

**Câu 11.** `COUNT(amount)` bỏ qua NULL, còn `COUNT(*)` đếm tất cả dòng trong scope; muốn missing rate dùng **số NULL / tổng expected records**, sau khi loại NOT_APPLICABLE theo contract.

**Câu 12.** Giữ giá trị raw/snapshot cũ, estimate cũ và method version; tạo record kết quả mới với observed value có chứng cứ, `observed_at`, `source_correction_id`, `result_version`, `supersedes_result_id`, đánh giá lại metrics/downstream và restatement nếu cần.

**Câu 13.** Ví dụ `customer_id`, `beneficiary_bank_account`, `invoice_total_for_ledger`. Điền bằng mode/mean có thể tạo liên kết sai, chuyển tiền sai hoặc bóp méo sổ cái. Nên đối soát nguồn/chặn/review.

**Câu 14.** Phác thảo:

~~~sql
WITH means AS (
    SELECT channel, COUNT(*) AS observed_n,
           AVG(amount) AS mean_amount
    FROM orders
    WHERE amount IS NOT NULL AND amount > 0
    GROUP BY channel
)
SELECT
    o.order_id, o.channel,
    o.amount AS amount_raw,
    CASE
        WHEN o.amount > 0 THEN o.amount
        WHEN o.amount IS NULL
         AND m.observed_n >= 5 THEN m.mean_amount
        ELSE NULL
    END AS amount_imputed,
    (o.amount IS NULL) AS was_missing
FROM orders AS o
LEFT JOIN means AS m
  ON m.channel = o.channel;
~~~

Câu SQL giả định `orders` là nguồn cùng scope có phép thống kê hợp lệ. Trong production cần **fit baseline từ training/snapshot lịch sử được phép**, cùng unit/source/cohort/time, kiểm soát sample size, missingness reason, purpose, version và không viết đè raw. `COALESCE(o.amount,m.mean_amount)` cũng có thể làm cột derived, nhưng dùng `CASE` giúp **phân biệt invalid `amount<=0` với missing** trước khi điền.

**Câu 15.** Ví dụ `record_id`, `field_name`, `raw_value`, `derived_value`, `was_missing`, `missing_reason`, `source_system`, `source_snapshot_id`, `cohort_key`, `baseline_snapshot_id`, `baseline_support_n`, `imputation_method`, `imputation_rule_version`, `fit_window_start/end`, `evaluated_at`, `result_status`, `allowed_purpose`, `approved_by`, `result_version`, `superseded_by`.

## 26. Checklist triển khai

- [ ] Đã phân biệt **MISSING / NOT_APPLICABLE / REDACTED / INVALID / LATE** theo hợp đồng.
- [ ] Đã xác định **grain, unit, source, cohort, snapshot và purpose** của thuộc tính.
- [ ] Đã ưu tiên **source recovery** trước imputation thống kê nếu có nguồn có thẩm quyền.
- [ ] Đã cấm impute tự động trên **định danh, khóa tham chiếu và số tiền authoritative** khi không có bằng chứng.
- [ ] Đã đánh giá rủi ro **MCAR/MAR/MNAR**, không mặc định missing là ngẫu nhiên.
- [ ] Đã đo **raw missing rate theo cohort** và dùng mẫu số phù hợp.
- [ ] Đã chọn phương pháp **mean/median/group/model/ffill** dựa trên quy tắc và validation.
- [ ] Đã tách **train/validation/test hoặc fixed baseline/as-of**, tránh leakage.
- [ ] Đã có **min support, max imputation share, NO_BASELINE và fallback được phê duyệt**.
- [ ] Đã lưu **raw value + derived value + was_missing + method/version + baseline provenance**.
- [ ] Đã đo **bias, MAE, distribution/variance change, downstream sensitivity**.
- [ ] Đã thử **nhiều kịch bản giá trị ẩn**, nhất là nguy cơ MNAR và khác biệt cohort.
- [ ] Đã giữ **raw completeness** riêng với **derived availability**, không báo cải thiện giả.
- [ ] Đã có **owner, review SLA, late-arrival handling, correction/backfill và rollback**.
- [ ] Đã phân biệt **PROVISIONAL/ESTIMATE** với **AUTHORITATIVE** trong báo cáo.
- [ ] Đã có chính sách **privacy, access control và retention** cho dữ liệu nguồn, mô hình và estimate.

## 27. Ghi nhớ

- **Imputation tạo giá trị ước lượng**, không tự khôi phục sự thật. **Raw completeness không đổi** sau khi thêm cột imputed.
- Phải phân biệt **thiếu thật, dữ liệu đến muộn, không áp dụng, bị che và invalid**.
- **MCAR/MAR/MNAR** là giả định quan trọng về cơ chế thiếu; không thể chứng minh MAR/MNAR chỉ từ phần dữ liệu quan sát.
- Mean chung có thể gây **selection bias theo cohort**: ví dụ 20 đơn, WEB thiếu 40%, STORE không thiếu, raw observed mean 300; điền global cho overall mean **300**, còn điền theo kênh cho **270**.
- **Không có phương pháp nào luôn đúng** nếu bốn giá trị WEB thật chưa biết. Cần sensitivity analysis và chứng cứ từ nguồn.
- Điền một giá trị trung bình nhiều lần có thể **làm co phương sai và méo tương quan**, dù mean đúng trong một kịch bản.
- **Forward fill chỉ áp dụng khi ngữ nghĩa cho phép**, đúng entity, đúng event time và có TTL; không lấy giá trị của bản ghi khác để lấp giao dịch mới.
- **Source reconciliation** có bằng chứng khác hẳn **statistical imputation**; trường quan trọng thường cần repair, quarantine hoặc review.
- SQL/Java phải giữ **giá trị gốc, method/version, baseline/as-of, cờ imputed, nhóm và status**, không sửa raw để dashboard đẹp.
- Đánh giá bằng **holdout/nhãn độc lập, chỉ số theo cohort và stress scenarios**; không dùng kết quả masking trên observed để tuyên bố không có bias ở các ô thiếu thật.

Trong **DATA_QUALITY**, bổ sung giá trị thiếu là một lựa chọn **có điều kiện theo mục đích và rủi ro**, không phải động tác làm biến mất NULL. Một pipeline đáng tin vừa nỗ lực **khôi phục dữ liệu thật khi có chứng cứ**, vừa giữ nguyên raw khi chỉ có ước lượng, theo dõi **độ đầy đủ và sai lệch theo nguồn/nhóm/thời gian**, không đánh đổi **tính hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** chỉ để tăng số ô có giá trị. Khi mọi estimate có provenance, giới hạn sử dụng và đường quay lui, dữ liệu dẫn xuất mới có thể hỗ trợ phân tích mà không làm mất khả năng kiểm chứng sự thật nghiệp vụ.
