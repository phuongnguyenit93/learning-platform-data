# Nhận diện bất thường từ tổ hợp nhiều thuộc tính

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một bản ghi có **từng thuộc tính hợp lệ** vẫn có thể **bất thường khi xét đồng thời nhiều thuộc tính**; phân biệt bất thường đơn biến, đa biến, có điều kiện và theo chuỗi thời gian.
2. Xác định **grain, tập so sánh (cohort), bối cảnh nghiệp vụ, thời điểm hiệu lực và nguồn dữ liệu chuẩn** trước khi gọi một tổ hợp là bất thường.
3. Phân biệt **tổ hợp bị cấm theo quy tắc có thẩm quyền** với **tổ hợp hiếm theo dữ liệu quan sát**, **mức độ rủi ro** và **lỗi chất lượng đã xác minh**.
4. Thực hiện **data profiling đa thuộc tính**: đếm tần suất tổ hợp, tỷ lệ có điều kiện, phân phối số tiền theo cohort, hiệu ứng tương tác và biến động theo thời gian.
5. Áp dụng **PostgreSQL** để phát hiện tổ hợp không được phép, tổ hợp hiếm có đủ mẫu và giá trị số lệch phân phối theo phân khúc; hiểu giới hạn của ngưỡng thống kê, thiếu dữ liệu và data leakage.
6. Xây dựng ví dụ **Java 17+** có policy version, baseline bất biến, chỉ số bất thường, outcome giải thích được, bằng chứng và kiểm tra khi so nhiều thuộc tính cùng lúc.
7. Thiết kế **đánh giá/giám sát pipeline** với mẫu số rõ ràng, false positive, concept drift, quarantine, manual review, bảo vệ quyền riêng tư và khả năng chạy lại kết quả.

**Phạm vi:** Bài thuộc chương **Dữ liệu bất thường** của module **DATA_QUALITY**. Module đánh giá chất lượng theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ kiểm tra định dạng. Ta dùng **data profiling**, quy tắc và chỉ số, SQL/Java, điều tra bất thường và kiểm soát pipeline để phát hiện dữ liệu có dấu hiệu sai — **không** tự thay thế quá trình xác minh nghiệp vụ.

## 1. Vì sao nhìn từng cột là chưa đủ?

Một doanh nghiệp bán hàng đa quốc gia ghi nhận các giao dịch ở grain **một đơn thanh toán đã xác nhận**. Mỗi dòng có:

```text
payment_id, merchant_id, country, currency,
channel, payment_method, amount, event_at,
device_region, delivery_country, source_system
```

Ví dụ giả lập:

| Giao dịch | Quốc gia cửa hàng | Tiền tệ | Kênh | Phương thức | Số tiền | Thời điểm địa phương | Dấu hiệu |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| P-01 | VN | VND | WEB | CARD | 780.000 | 10:30 | Phổ biến theo nhóm |
| P-02 | VN | VND | STORE | CASH | 125.000 | 14:20 | Phổ biến theo nhóm |
| P-03 | VN | VND | WEB | CARD | 95.000.000 | 03:15 | Số tiền rất cao đối với nhóm này |
| P-04 | VN | EUR | STORE | CASH | 150 | 11:00 | Tổ hợp tiền tệ–kênh đáng xác minh |
| P-05 | DE | EUR | WEB | CARD | 150 | 11:00 | Có thể bình thường với cửa hàng Đức |
| P-06 | VN | VND | WEB | CASH | 200.000 | 09:10 | Kênh web, thanh toán tiền mặt: có thể là COD hoặc sai mã |

Ở đây `VN`, `DE`, `VND`, `EUR`, `WEB`, `STORE`, `CARD`, `CASH` và các số tiền đều có thể là **giá trị hợp lệ riêng lẻ**. Nhưng:

- `P-03` có số tiền cao **trong phân khúc VN–VND–WEB–CARD**, dù 95 triệu VND không nhất thiết là bất thường ở phân khúc bán sỉ.
- `P-04` cần kiểm tra **hợp đồng cửa hàng/kênh/tiền tệ**. Nếu cửa hàng có thể xử lý tiền mặt EUR theo một chương trình được duyệt, nó có thể hợp lệ; nếu policy cấm, đó là **vi phạm ràng buộc xác định**, không chỉ hiếm.
- `P-06` không được tự gắn lỗi: kênh đặt đơn `WEB` có thể cho phép **thanh toán khi nhận hàng (COD)** và mã `CASH` có thể đại diện quy trình đó. Nếu `payment_method` là cách thu tiền **tại thời điểm thanh toán**, ngữ nghĩa lại khác.

**Kết luận:** Không dùng “thấy lạ” để kết luận dữ liệu sai. Đầu tiên cần làm rõ **thực thể, độ hạt, định nghĩa thuộc tính và bằng chứng so sánh**.

### 1.1. Ba bản ghi khác nhau dù cùng mức số tiền

Giả sử `amount=20.000.000` VND:

- Đơn hàng **khách lẻ, web, giao trong ngày** có thể nằm ở đuôi rất xa của phân phối.
- Đơn **B2B, hợp đồng bán sỉ** có thể bình thường.
- Bản ghi **refund** có dấu âm hay ký hiệu hoàn trả có thể cần rule và cohort riêng; nếu trộn refund vào tập đơn bán, baseline sẽ sai.

Đây là **contextual anomaly**: giá trị khác thường **chỉ khi đặt vào ngữ cảnh của các trường khác**.

### 1.2. Tổ hợp bất thường không nhất thiết là “tổ hợp bị cấm”

Ví dụ một giao dịch `VN + EUR + STORE + CASH` chỉ xuất hiện 3 lần trong 100.000 đơn. Có ba khả năng:

1. **Đúng nhưng hiếm:** sự kiện triển lãm cho khách quốc tế có ngoại lệ được duyệt.
2. **Dữ liệu lỗi:** ứng dụng cập nhật sai mã tiền tệ.
3. **Thiếu ngữ cảnh:** giao dịch thuộc merchant khác, nhưng ta đã gộp mọi merchant vào một cohort.

Phương pháp thống kê chỉ có thể trả lời “**hiếm dưới mô hình/baseline hiện tại**”. Muốn nói “**sai**”, cần rule miền nghiệp vụ, nguồn chuẩn hoặc kết quả điều tra.

## 2. Thuật ngữ cần phân biệt

| Loại | Dấu hiệu | Ví dụ | Cách đo thường dùng |
| --- | --- | --- | --- |
| **Đơn biến** | Một trường khác thường trong toàn tập | `amount` rất lớn | Quantile, IQR, robust z-score |
| **Đa biến** | Quan hệ giữa nhiều trường khác thường | `amount` thường nhưng `amount + category + country` lạ | Multivariate distance, model score |
| **Có điều kiện** | Khác thường trong một cohort/điều kiện | 5 triệu VND cao với bán lẻ nhỏ nhưng bình thường với B2B | Conditional frequency, cohort quantile |
| **Tổ hợp hiếm** | Một bộ nhãn xuất hiện ít so với nền | `(country,channel,method,currency)` hiếm | `COUNT(*)`, conditional rate, smoothing |
| **Vi phạm quy tắc cứng** | Bộ giá trị không thuộc hợp đồng được phê duyệt | `method=PREPAID` với `settled_at` null khi policy yêu cầu | Policy join / cross-field invariant |
| **Bất thường tập thể** | Nhiều dòng cùng có mẫu biến động đáng ngờ | Tỷ lệ đơn `WEB+CASH` đột ngột tăng theo giờ | Time-window aggregation, change detection |
| **Chuỗi thời gian / mùa vụ** | Tần suất theo thời gian khác dự kiến | Mỗi đêm lượng đơn tăng 10 lần | Seasonal baseline, drift alarms |

**Tổ hợp thuộc tính** có thể gồm:

- **Nhãn–nhãn:** `(country, currency, channel, method)`.
- **Nhãn–số:** `(merchant segment, channel)` so với phân phối `amount`.
- **Số–số:** `(quantity, unit_price, discount, total_amount)` phải tuân quan hệ có căn cứ.
- **Nhãn–thời gian–số:** lượng giao dịch đêm theo merchant và ngày trong tuần.
- **Thực thể–sự kiện:** cùng device, delivery country, payment method và dãy lần thử trong một cửa sổ.

### 2.1. Phân biệt anomaly detection và kiểm tra tính hợp lệ

Một tổ hợp được phép theo **policy hiện hành** nhưng chưa từng thấy trong dữ liệu huấn luyện có thể **`NOVEL_BUT_ALLOWED`**. Một tổ hợp bị cấm theo policy không cần đợi thống kê đủ mẫu mới gắn **`RULE_VIOLATION`**, nhưng phải kiểm tra policy đang có hiệu lực và nguồn tham chiếu sẵn sàng.

Ngược lại, **không** dựng allowlist từ chính những cặp đã thấy trong bảng rồi gọi mọi cặp mới là sai: như vậy dữ liệu lịch sử chứa lỗi được “hợp thức hóa”, còn thay đổi nghiệp vụ hợp lệ bị chặn.

### 2.2. Bất thường không đồng nghĩa gian lận

Nếu dùng ví dụ thanh toán, một bản ghi có điểm bất thường cao **không đủ để kết luận hành vi gian lận**. Cần đánh giá độc lập, quyền hạn của bộ phận nghiệp vụ, các tiêu chí bổ sung và biện pháp bảo vệ người dùng khỏi quyết định sai. Trong bài học này, nhãn **ANOMALOUS** chỉ có nghĩa **cần kiểm tra** hoặc **khác mô hình đã định nghĩa**.

## 3. Chọn đúng grain, scope và thời gian

Trước khi lập SQL, hỏi:

1. **Một hàng đại diện cái gì?** Một dòng thanh toán, một lần thử, một đơn hay một cập nhật trạng thái? Nếu một payment retry 5 lần, không được đếm 5 đơn thanh toán độc lập khi baseline là theo đơn.
2. **Thuộc tính có chung ý nghĩa không?** `country` là địa chỉ đăng ký merchant, quốc gia giao hàng hay vị trí thiết bị? Trộn ba khái niệm gây điều kiện giả.
3. **Có loại trừ giao dịch hoàn/hủy và các giá trị ngoại lệ đã được phê duyệt không?**
4. **Chia cohort theo những chiều nào?** Merchant segment, country, currency, channel, product type, weekday, source/version.
5. **Tập lịch sử có đáng tin không?** Có lỗi nguồn/seasonality/bản ghi bị backfill trong baseline không?
6. **Tại cutoff đã biết thông tin nào?** Không dùng kết quả điều tra hoặc thuộc tính phát sinh trong tương lai để chấm một giao dịch quá khứ.

### 3.1. Hai đồng hồ cần tách

`event_at` là lúc giao dịch xảy ra theo nghiệp vụ; `available_at` là lúc kho dữ liệu sẵn sàng; `as_of` là cutoff đánh giá. Ví dụ:

```text
event_at       = 2026-12-09T22:40:00+07:00
available_at   = 2026-12-10T08:30:00+07:00
as_of          = 2026-12-10T12:00:00+07:00
```

Muốn tính baseline theo **event date 09/12**, phải nhóm theo `event_at` và timezone nghiệp vụ (ví dụ `Asia/Ho_Chi_Minh`), không theo ngày ingest. Muốn tái hiện alert lúc 08:00 ngày 10/12, bản ghi có `available_at=08:30` **chưa tồn tại trong quan sát lúc 08:00**.

Với các vùng có DST, không mặc định một ngày lịch luôn dài 24 giờ. Dùng **instant** để so thời gian, **IANA timezone** để định nghĩa ngày, giờ địa phương; khoảng kỳ nên là `[start,end)`.

### 3.2. Không được dùng dữ liệu tương lai để dạy mô hình hiện tại

Một pipeline dễ tạo **temporal leakage**:

```text
train baseline = tất cả giao dịch 01–10/12
evaluate giao dịch 09/12 tại cutoff 09/12 12:00
```

Baseline đã bao gồm dữ liệu 10/12 mà hệ thống chưa thể biết tại cutoff 09/12. Nếu có refund/chargeback xác nhận sau ngày 09/12, dùng chúng như feature đầu vào của mô hình tại 09/12 cũng là leakage.

Cần lưu:

- `training_window_start`, `training_window_end` theo **event time**.
- `training_data_as_of` theo **availability/recorded time**.
- `baseline_version`, `feature_version`, `source_snapshot_id`.
- `evaluation_as_of` và trạng thái dữ liệu tại thời điểm đo.

Nếu dựa vào nhãn hậu kiểm để đánh giá precision, hãy tách **thời điểm nhãn được biết** khỏi thời điểm giao dịch, và tránh lấy nhãn hậu kiểm làm feature tại lúc dự đoán.

### 3.3. Bất thường khi hồ sơ nguồn chưa đủ

Nếu thiếu `country` hoặc `currency`, không coi `(NULL,VND,WEB)` là một cohort thông thường rồi tính xác suất như dữ liệu đầy đủ. Phân loại `INCOMPLETE_CONTEXT`, chuyển rule completeness hoặc đánh giá bằng mô hình có khả năng xử lý missingness **với chính sách rõ ràng**.

Tương tự, nếu `amount` là chuỗi chưa parse được, không ép `0` vì điều đó làm phát sinh bất thường số tiền thấp giả. Tách `INVALID_AMOUNT` trước khi đo độ lệch.

## 4. Bắt đầu bằng profiling đa thuộc tính

Profiling một cột không đủ. Để kiểm tra tổ hợp, cần:

| Phép đo | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| `COUNT(*)` theo `country,currency` | VN/VND, VN/EUR, DE/EUR | Những cặp nào phổ biến? |
| `COUNT(*)` theo `channel,method` | WEB/CARD, WEB/CASH, STORE/CASH | Kênh nào thường đi với phương thức nào? |
| `COUNT(DISTINCT merchant_id)` trong tổ hợp | 5 merchant có VN/EUR | Tổ hợp hiếm toàn hệ thống hay chỉ một merchant? |
| Tần suất có điều kiện | `P(method=CASH \| channel=WEB,country=VN)` | Cùng method nhưng trong từng điều kiện hiếm thế nào? |
| Phân phối số theo cohort | p50/p95/p99 amount theo segment | Số tiền có là outlier trong nhóm thích hợp? |
| Tỷ lệ thay đổi theo kỳ | WEB/CASH theo giờ trong 30 ngày | Có drift/đột biến sau rollout không? |
| Coverage/NULL | Tỷ lệ thiếu country, amount, timestamp | Có đủ điều kiện để đánh giá không? |
| Uniqueness/grain | Một payment ID xuất hiện bao nhiêu lần? | Baseline có bị retry/duplicate làm méo không? |

Ví dụ dữ liệu quan sát được ở một cửa hàng:

| Kênh | Phương thức | Số dòng | Tỷ trọng trong kênh |
| --- | --- | ---: | ---: |
| WEB | CARD | 9.200 | 92,0% |
| WEB | BANK_TRANSFER | 700 | 7,0% |
| WEB | CASH | 100 | 1,0% |
| STORE | CARD | 1.600 | 40,0% |
| STORE | CASH | 2.400 | 60,0% |

Một phương thức `CASH` rất bình thường ở `STORE` nhưng khá hiếm ở `WEB`. Nếu chỉ tính `COUNT(*)` của CASH trên toàn tập (2.500), sẽ bỏ qua tính điều kiện. Tuy nhiên `WEB+CASH` có thể là COD hợp lệ: **1% chỉ là tín hiệu thống kê**, không tự là lỗi.

### 4.1. Định nghĩa tỷ lệ có điều kiện

Với điều kiện `G` (ví dụ `country=VN, channel=WEB`) và tổ hợp `C` (ví dụ `method=CASH, currency=VND`):

\[
\hat p(C\mid G)=
\frac{\#\{\text{records có }G\land C\}}
{\#\{\text{records có }G\}}.
\]

Mẫu số là toàn bộ **dòng hợp lệ thuộc cohort G** theo grain, không chỉ các dòng đã có `C`. Nếu `G` có 10 bản ghi, một tổ hợp xuất hiện 1 lần cho tỷ lệ 10%, nhưng ước lượng này **rất không ổn định**; nên có `min_segment_count`, khoảng tin cậy hoặc smoothing có giả định rõ.

### 4.2. Vì sao chỉ nhìn “hiếm” là dễ sai?

Trong 1 triệu giao dịch:

- Một tổ hợp xuất hiện **3 lần** có thể rất hiếm nhưng là luồng hợp lệ vừa ra mắt.
- Một tổ hợp xuất hiện **10.000 lần** (1%) có thể là dấu hiệu sai nếu policy kỳ vọng gần 0 và rollout vừa làm tăng đột biến.
- Một tổ hợp mới chưa từng thấy **không có nghĩa xác suất thật bằng 0**.
- Với nhiều trường có độ phân biệt cao, hầu như **mọi tổ hợp đầy đủ đều hiếm** vì curse of dimensionality.

Do đó không dùng quy tắc “`COUNT(*) = 1` thì bất thường” trên tổ hợp có `payment_id` hoặc timestamp mili giây: mỗi dòng tự nhiên là duy nhất. Chọn các thuộc tính có ý nghĩa dự đoán và mức độ phân nhóm phù hợp.

## 5. Bốn tầng kiểm tra trước khi chấm điểm

Một hệ thống thực tế nên dùng thứ tự từ **điều kiện căn bản** tới **suy luận thống kê**:

```mermaid
flowchart TD
    A["Raw/source snapshot + event time"] --> B["Grain, keys, dedup, timestamp validity"]
    B --> C{"Đầu vào có đủ dữ kiện?"}
    C -->|Không| D["INCOMPLETE_CONTEXT / INVALID_INPUT"]
    C -->|Có| E{"Policy/manifest có thẩm quyền?"}
    E -->|Không| F["REFERENCE_NOT_READY"]
    E -->|Có| G["Hard business constraints"]
    G -->|Vi phạm| H["RULE_VIOLATION + evidence"]
    G -->|Không vi phạm| I["Cohort baseline + statistical score"]
    I --> J{"Baseline đủ coverage?"}
    J -->|Không| K["LOW_SUPPORT / NO_BASELINE"]
    J -->|Có| L["NORMAL / ANOMALY_CANDIDATE"]
    L --> M["Review, feedback, monitoring"]
    H --> M
    D --> M
    F --> M
```

**Bước 1 — đủ dữ liệu:** field bắt buộc có `NULL`, ID trùng hoặc timestamp sai phải được phát hiện bằng rule phù hợp; nếu dữ liệu chưa parse được thì điểm số thống kê không đáng tin.

**Bước 2 — chính sách cứng:** kiểm tra các quan hệ xác định như loại tiền được phép theo merchant, tổng tiền bằng số lượng nhân đơn giá trừ chiết khấu theo chính sách làm tròn, trạng thái và mốc thời gian. Những rule này phải có **nguồn có thẩm quyền và phiên bản**.

**Bước 3 — mức độ hiếm/lệch:** khi rule cứng qua, mới so cohort tương thích, tính score và gắn `ANOMALY_CANDIDATE`.

**Bước 4 — điều tra:** đối chiếu nguồn, phân loại true/false positive, policy exceptions, drift, cảnh báo và xử lý có audit; không xóa raw để làm dashboard “sạch”.

## 6. Tổ hợp bị cấm, tổ hợp hiếm và “chưa có dữ liệu”

| Outcome | Khi nào dùng? | Ý nghĩa khi vận hành |
| --- | --- | --- |
| `RULE_VIOLATION` | Có policy được duyệt và tổ hợp vi phạm điều kiện | Bằng chứng lỗi/không tuân hợp đồng; xử lý theo mức độ |
| `ANOMALY_CANDIDATE` | Tổ hợp đủ dữ kiện, có baseline phù hợp, điểm vượt ngưỡng | Cần xác minh; **chưa kết luận dữ liệu sai** |
| `OBSERVED_NORMAL` | Đủ ngữ cảnh, rule đạt, thống kê trong ngưỡng | Không phát hiện bất thường theo rule hiện hành |
| `NOVEL_BUT_ALLOWED` | Tổ hợp mới hoặc rất hiếm nhưng policy cho phép | Có thể theo dõi rollout, không tự chặn |
| `LOW_SUPPORT` | Baseline của cohort quá ít mẫu để suy luận đáng tin | Dùng fallback có phê duyệt hoặc chờ mẫu |
| `NO_BASELINE` | Chưa có snapshot/model dùng được | Không tự xem là PASS |
| `INCOMPLETE_CONTEXT` | Thiếu một/những field bắt buộc | Rule completeness/validity xử lý trước |
| `REFERENCE_NOT_READY` | Bảng rule/ngoại lệ chưa được duyệt hoặc chưa sẵn sàng | Không gắn lỗi theo chính sách chưa có |
| `NOT_APPLICABLE` | Bản ghi ngoài scope rule | Không tính vào mẫu số được đánh giá |
| `EVALUATION_ERROR` | Truy vấn/hạ tầng tính toán lỗi | Không trộn với bất thường nghiệp vụ |

### 6.1. Điểm và severity là hai việc khác nhau

Một tổ hợp `WEB+CASH` có xác suất thực nghiệm 0,01 có thể được gắn **hiếm**, nhưng mức độ xử lý phụ thuộc:

- Hệ thống là dashboard thương mại, đối soát kế toán hay luồng cấp quyền?
- Tổ hợp đã có ngoại lệ COD/đơn đặc biệt được duyệt chưa?
- Amount/merchant/source/version nào bị ảnh hưởng?
- Chỉ một bản ghi hay cả batch sau release có cùng lỗi?
- Cần cách ly record, trì hoãn publish hay chỉ mở ticket theo dõi?

Không ánh xạ cứng “`score > 0.9` ⇒ lỗi nghiêm trọng” mà chưa có **calibration, harm assessment và policy**.

## 7. Chọn tập so sánh và baseline đúng cách

### 7.1. Chia cohort đủ cụ thể nhưng không quá nhỏ

Một baseline **toàn quốc** có thể đánh dấu tất cả giao dịch bán sỉ là bất thường. Baseline **từng merchant × từng giờ × từng sản phẩm** có thể chỉ có vài dòng và tạo hàng loạt false positive.

Một thiết kế tầng:

1. **Ưu tiên** `(country, currency, merchant_segment, channel)` nếu đủ `n≥N_min`.
2. Nếu thiếu mẫu, fallback sang `(country, currency, merchant_segment)` nếu có chính sách.
3. Nếu vẫn thiếu, trả `LOW_SUPPORT`; **không tự so với baseline không liên quan**.

`N_min` là ngưỡng **được chọn dựa trên độ ổn định, tail risk và yêu cầu nghiệp vụ**, không có con số chung đúng mọi tổ hợp. Fallback phải ghi rõ trong evidence để biết bản ghi đang được so với nhóm nào.

### 7.2. Baseline có tính phiên bản và cửa sổ

```text
baseline_id               = order-risk-v3
training_event_window     = [2026-10-01, 2026-12-01)
training_data_as_of       = 2026-12-05T00:00:00Z
source_snapshot_id        = payments-final-20261205
cohort_definition_version = channel-segment-v2
amount_unit               = minor_units_of_currency
feature_version           = features-v5
policy_version            = anomaly-policy-v3
```

Đây là metadata minh họa. Nếu baseline đã được train trên các giao dịch **chưa được xác minh trùng lặp**, hoặc trong đó có sự cố lớn chưa loại, nó có thể học cả hành vi lỗi thành “bình thường”. Cần xác nhận chất lượng source và tách các kỳ bất thường có lý do khỏi tập lịch sử theo chính sách rõ ràng.

### 7.3. Tính mùa vụ và sự kiện đặc biệt

Một ngày lễ, đợt sale hoặc kỳ chốt sổ có thể làm phân phối khác biệt mạnh. Tùy bài toán:

- Có baseline **theo giờ trong tuần** hoặc **theo mùa**.
- Ghi **event calendar** có chủ sở hữu, tránh tự loại mọi peak vì “chắc do chiến dịch”.
- So cùng **vùng giờ và cửa sổ có ý nghĩa**.
- Sau khi phát hiện anomaly, phải xem liệu thay đổi kéo dài là **concept drift** hợp lệ hay lỗi nguồn.

Không “cập nhật baseline ngay lập tức với mọi điểm mới” trong lúc pipeline lỗi: điều đó có thể khiến anomaly tự biến mất vì mô hình đã học lỗi.

## 8. PostgreSQL: mô hình dữ liệu cho bài thực hành

Giả sử dữ liệu đã qua kiểm tra encoding, kiểu, ngày giờ, uniqueness ở grain **một thanh toán cuối cùng**. Các bảng **minh họa**:

```text
payments_finalized(
    payment_id TEXT,
    merchant_id TEXT,
    merchant_segment TEXT,    -- RETAIL / WHOLESALE / ...
    country TEXT,             -- mã quốc gia của merchant
    currency TEXT,            -- mã tiền tệ thật sự giao dịch
    channel TEXT,             -- WEB / STORE / ...
    payment_method TEXT,      -- CARD / CASH / BANK_TRANSFER / ...
    amount_minor NUMERIC(20,0),
    discount_rate NUMERIC(12,6),
    event_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ,
    state TEXT,               -- FINALIZED / REVERSED / ...
    source_system TEXT,
    source_snapshot_id TEXT
)

payment_combination_policy(
    policy_version TEXT,
    country TEXT,
    currency TEXT,
    channel TEXT,
    payment_method TEXT,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    approved_at TIMESTAMPTZ
)

payment_policy_coverage(
    policy_version TEXT,
    country TEXT,
    channel TEXT,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    status TEXT,             -- FINALIZED / DRAFT / REVOKED
    is_complete BOOLEAN      -- đã duyệt tập cho phép trong scope
)
```

**Tiền đề không được bỏ qua:**

- `payment_id` cần duy nhất trong **namespace/grain được công bố** (có thể cần `merchant_id` và `source_system`). Retry/duplicate phải có rule riêng để không làm baseline sai.
- `amount_minor` là số đơn vị nhỏ nhất của **đồng tiền đang ghi**. VND thường không có phần thập phân cho mục đích minh họa; các đồng tiền khác có số chữ số thập phân khác. Không so `150 EUR` trực tiếp với `150 VND`. Nếu đổi sang đồng tiền chung, cần tỷ giá có nguồn, thời điểm, version và cách làm tròn được duyệt.
- `state='FINALIZED'` là giao dịch đã hoàn tất theo **cùng một định nghĩa**. Reversal/refund cần cohort/rule riêng theo nghiệp vụ, không giấu bằng việc loại trừ không giải thích.
- `available_at` là thời điểm dòng thực sự khả dụng trong dữ liệu đánh giá. Nếu cần tái hiện cutoff, phải có snapshot/history để không đọc dữ liệu được ghi sau cutoff.
- `source_snapshot_id` và baseline version phải đủ để biết chính xác dữ liệu train/evaluate. Các query dưới đây dùng các cửa sổ thời gian và cutoff cố định, **không dùng `now()` ngầm**.
- Bảng policy là **nguồn có thẩm quyền** và có coverage được duyệt. Nếu policy chưa sẵn sàng, không tự gọi những cặp vắng mặt là bị cấm.

### 8.1. Cửa sổ train và đánh giá minh họa

```text
training_event_window = [2026-10-01T00:00+07, 2026-12-01T00:00+07)
training_data_as_of   = 2026-12-05T12:00+07
evaluation_event_window = [2026-12-09T00:00+07, 2026-12-10T00:00+07)
evaluation_as_of      = 2026-12-10T12:00+07
```

Khoảng huấn luyện **kết thúc trước** khoảng đánh giá theo event time. `training_data_as_of` cho phép ghi nhận nạp muộn tới mốc đã chốt. Khi tính lại kết quả, phải dùng đúng snapshot train có thể tái hiện, không lấy toàn bộ bảng hiện tại nếu nó chứa correction/backfill về sau.

## 9. SQL: profiling tổ hợp nhiều trường

Đầu tiên thống kê số giao dịch và số merchant cho mỗi bộ `(country,currency,channel,method)` trong cùng cửa sổ train:

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS train_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS train_end,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS training_as_of
),
train AS (
    SELECT p.*
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.train_start
      AND p.event_at < v.train_end
      AND p.available_at <= v.training_as_of
      AND p.state = 'FINALIZED'
      AND p.country IS NOT NULL
      AND p.currency IS NOT NULL
      AND p.channel IS NOT NULL
      AND p.payment_method IS NOT NULL
)
SELECT
    country, currency, channel, payment_method,
    COUNT(*) AS combination_count,
    COUNT(DISTINCT merchant_id) AS merchant_count,
    MIN(event_at) AS first_observed_at,
    MAX(event_at) AS last_observed_at
FROM train
GROUP BY country, currency, channel, payment_method
ORDER BY combination_count, country, currency,
         channel, payment_method;
```

**Giới hạn:** Câu SQL trả **các tổ hợp đã xuất hiện**, không liệt kê tổ hợp chưa bao giờ xuất hiện. Nếu cần kiểm tra một tập policy đầy đủ, phải **join với bảng tổ hợp được phép** hoặc tạo domain có giới hạn/hiệu lực; không thể suy ra tất cả những gì vắng mặt là lỗi.

`COUNT(DISTINCT merchant_id)` giúp nhìn xem tổ hợp hiếm tập trung một merchant hay xuất hiện rộng khắp, nhưng không chứng minh merchant đó có quyền dùng tổ hợp. Với merchant ID rỗng, `COUNT(DISTINCT)` bỏ qua null; cần báo thiếu ID riêng.

### 9.1. Tần suất có điều kiện thay vì số đếm thô

Với group `G=(country, merchant_segment, channel)` và tổ hợp con `C=(currency, payment_method)`, tính:

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS train_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS train_end,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS training_as_of
),
train AS (
    SELECT
        p.country, p.merchant_segment, p.channel,
        p.currency, p.payment_method, p.merchant_id
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.train_start
      AND p.event_at < v.train_end
      AND p.available_at <= v.training_as_of
      AND p.state = 'FINALIZED'
      AND p.country IS NOT NULL
      AND p.merchant_segment IS NOT NULL
      AND p.channel IS NOT NULL
      AND p.currency IS NOT NULL
      AND p.payment_method IS NOT NULL
),
joint AS (
    SELECT
        country, merchant_segment, channel,
        currency, payment_method,
        COUNT(*) AS combination_count
    FROM train
    GROUP BY country, merchant_segment, channel,
             currency, payment_method
),
totals AS (
    SELECT country, merchant_segment, channel,
           COUNT(*) AS cohort_count
    FROM train
    GROUP BY country, merchant_segment, channel
)
SELECT
    j.*, t.cohort_count,
    ROUND(
        100.0 * j.combination_count
        / NULLIF(t.cohort_count, 0), 4
    ) AS conditional_frequency_pct
FROM joint AS j
JOIN totals AS t
  ON t.country = j.country
 AND t.merchant_segment = j.merchant_segment
 AND t.channel = j.channel
ORDER BY t.country, t.merchant_segment, t.channel,
         conditional_frequency_pct, j.currency, j.payment_method;
```

**Ví dụ:** Một phân khúc `VN–RETAIL–WEB` có 10.000 đơn; `VND+CASH` xuất hiện 50 lần ⇒ `50/10000=0,5%`. Phân khúc `VN–RETAIL–STORE` có 2.000 đơn; `VND+CASH` xuất hiện 1.000 lần ⇒ `50%`. Cùng cặp tiền tệ–phương thức nhưng **ngữ cảnh thay đổi cách đánh giá**.

**Không tự cộng phần trăm trên nhiều cohort** rồi gọi tỷ lệ toàn bộ dữ liệu; mỗi cohort có mẫu số khác nhau. Khi so theo nguồn hoặc thời gian, giữ nguyên định nghĩa cohort, grain và trạng thái finalization.

## 10. SQL: kiểm tra tổ hợp bị cấm theo policy có hiệu lực

Trước khi gắn `RULE_VIOLATION`, xác định rằng scope chính sách `(country,channel)` **đã được chốt và bao phủ**, phiên bản đúng tại `event_at`, thông tin được công bố trước cutoff.

Đoạn SQL dùng `policy_version='payments-v3'` làm cấu hình của ví dụ:

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of,
        'payments-v3'::text AS policy_version
),
scoped AS (
    SELECT p.*
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
      AND p.event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND p.available_at <= v.as_of
      AND p.state = 'FINALIZED'
),
checked AS (
    SELECT
        p.payment_id, p.country, p.currency, p.channel,
        p.payment_method, p.event_at,
        m.manifest_count,
        a.allowed_count,
        CASE
            WHEN p.country IS NULL OR p.currency IS NULL
              OR p.channel IS NULL OR p.payment_method IS NULL
              OR p.event_at IS NULL
                THEN 'INCOMPLETE_CONTEXT'
            WHEN m.manifest_count = 0
                THEN 'REFERENCE_NOT_READY'
            WHEN m.manifest_count > 1
                THEN 'AMBIGUOUS_POLICY'
            WHEN a.allowed_count > 1
                THEN 'AMBIGUOUS_POLICY'
            WHEN a.allowed_count = 0
                THEN 'RULE_VIOLATION'
            ELSE 'ALLOWED_BY_POLICY'
        END AS policy_outcome
    FROM scoped AS p
    CROSS JOIN params AS v
    LEFT JOIN LATERAL (
        SELECT COUNT(*) AS manifest_count
        FROM payment_policy_coverage AS c
        WHERE c.policy_version = v.policy_version
          AND c.country = p.country
          AND c.channel = p.channel
          AND c.status = 'FINALIZED'
          AND c.is_complete = TRUE
          AND c.published_at <= v.as_of
          AND c.valid_from <= p.event_at
          AND (c.valid_to IS NULL OR p.event_at < c.valid_to)
    ) AS m ON TRUE
    LEFT JOIN LATERAL (
        SELECT COUNT(*) AS allowed_count
        FROM payment_combination_policy AS a
        WHERE a.policy_version = v.policy_version
          AND a.country = p.country
          AND a.currency = p.currency
          AND a.channel = p.channel
          AND a.payment_method = p.payment_method
          AND a.approved_at <= v.as_of
          AND a.valid_from <= p.event_at
          AND (a.valid_to IS NULL OR p.event_at < a.valid_to)
    ) AS a ON TRUE
)
SELECT payment_id, country, currency, channel,
       payment_method, manifest_count, allowed_count,
       policy_outcome
FROM checked
ORDER BY policy_outcome, payment_id;
```

**Các điều kiện cần kiểm thêm trước khi dùng production:**

1. `payment_policy_coverage` phải cam kết rằng `is_complete=true` thực sự là **tập tổ hợp cho phép đầy đủ trong phạm vi**, không chỉ có một manifest “FINALIZED” chung. Nếu có merchant-specific exceptions, schema và join phải gồm merchant/segment/valid time.
2. Nếu một scope có **hai bản manifest cùng hiệu lực**, outcome phải `AMBIGUOUS_POLICY`; không dùng `LIMIT 1` âm thầm chọn một bản.
3. Nếu cặp xuất hiện hai lần trong policy cùng thời hiệu lực, `allowed_count>1` được gắn `AMBIGUOUS_POLICY`. Khuyến nghị có kiểm tra độc lập ngăn khoảng hiệu lực chồng lấn.
4. `allowed_count=0` chỉ là lỗi khi manifest đã **chốt tập cho phép**, mã thuộc domain được công bố và không có ngoại lệ áp dụng. Domain validity (mã `XXX` chưa được duyệt) nên kiểm tra bằng **rule riêng** thay vì coi nó là một cặp bị cấm đã xác minh.
5. Nếu policy có hiệu lực lịch sử nhưng được công bố **sau cutoff**, nó chưa đủ điều kiện dùng trong kết quả tại cutoff cũ.
6. Truy vấn giả định một `policy_version` được chọn cho toàn scope đánh giá. Khi có phiên bản policy khác nhau theo thời gian hoặc merchant, phải có **bản đồ phân giải phiên bản có thẩm quyền** trước khi đối chiếu.
7. `LEFT JOIN LATERAL COUNT(*)` trả một hàng số lượng mỗi bản ghi đầu vào, tránh nhân đôi bản ghi khi bảng policy có nhiều dòng. Nó **không thay thế** kiểm tra tính duy nhất của bảng policy.

**Chú ý về phạm vi SQL:** Filter trên `event_at` sẽ không lấy được dòng có `event_at=NULL`, dù `CASE` có nhánh kiểm tra. Hệ thống cần rule timestamp completeness/validity **trước bước phân kỳ** để không đánh mất các dòng không thể xác định cửa sổ. Tương tự, nguồn có dữ liệu `available_at=NULL` cần hệ thống theo dõi pending riêng; chỉ query bảng đã công bố không chứng minh toàn bộ đầu vào đã tới.

## 11. SQL: phát hiện tổ hợp hiếm với baseline và mẫu số có điều kiện

Sau khi tách **policy hard violations**, ta muốn hỏi “trong cohort này, cặp tiền tệ–phương thức hiếm thế nào?”. Query dưới dùng:

- Cohort `G=(country,merchant_segment,channel)`.
- Combo `C=(currency,payment_method)`.
- `min_baseline_n=200` và `rare_rate_threshold=0.005` (**ngưỡng minh họa**, không phải chuẩn).
- Đếm tổ hợp đã thấy; tổ hợp chưa thấy có `combo_n=0` nhưng **không gán xác suất thật bằng 0**.
- Hai cửa sổ event time không giao nhau, các cutoff được cố định.

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS train_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS train_end,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS train_as_of,
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS eval_start,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS eval_end,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS eval_as_of,
        200::bigint AS min_baseline_n,
        0.005::numeric AS rare_rate_threshold
),
train AS (
    SELECT p.country, p.merchant_segment, p.channel,
           p.currency, p.payment_method
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.train_start
      AND p.event_at < v.train_end
      AND p.available_at <= v.train_as_of
      AND p.state = 'FINALIZED'
      AND p.country IS NOT NULL
      AND p.merchant_segment IS NOT NULL
      AND p.channel IS NOT NULL
      AND p.currency IS NOT NULL
      AND p.payment_method IS NOT NULL
),
cohort_totals AS (
    SELECT country, merchant_segment, channel,
           COUNT(*) AS cohort_n
    FROM train
    GROUP BY country, merchant_segment, channel
),
combo_counts AS (
    SELECT country, merchant_segment, channel,
           currency, payment_method, COUNT(*) AS combo_n
    FROM train
    GROUP BY country, merchant_segment, channel,
             currency, payment_method
),
evaluation AS (
    SELECT p.payment_id, p.country, p.merchant_segment,
           p.channel, p.currency, p.payment_method,
           p.source_snapshot_id
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.eval_start
      AND p.event_at < v.eval_end
      AND p.available_at <= v.eval_as_of
      AND p.state = 'FINALIZED'
),
scored AS (
    SELECT
        e.*,
        t.cohort_n,
        COALESCE(c.combo_n, 0::bigint) AS combo_n,
        CASE
            WHEN t.cohort_n > 0
            THEN COALESCE(c.combo_n, 0)::numeric / t.cohort_n
        END AS conditional_rate
    FROM evaluation AS e
    LEFT JOIN cohort_totals AS t
      ON t.country = e.country
     AND t.merchant_segment = e.merchant_segment
     AND t.channel = e.channel
    LEFT JOIN combo_counts AS c
      ON c.country = e.country
     AND c.merchant_segment = e.merchant_segment
     AND c.channel = e.channel
     AND c.currency = e.currency
     AND c.payment_method = e.payment_method
)
SELECT
    s.payment_id, s.country, s.merchant_segment,
    s.channel, s.currency, s.payment_method,
    s.cohort_n, s.combo_n,
    ROUND(100 * s.conditional_rate, 4)
        AS conditional_frequency_pct,
    CASE
        WHEN s.country IS NULL OR s.merchant_segment IS NULL
          OR s.channel IS NULL OR s.currency IS NULL
          OR s.payment_method IS NULL
            THEN 'INCOMPLETE_CONTEXT'
        WHEN s.cohort_n IS NULL
            THEN 'NO_BASELINE'
        WHEN s.cohort_n < v.min_baseline_n
            THEN 'LOW_SUPPORT'
        WHEN s.combo_n = 0
            THEN 'NOVEL_COMBINATION_REVIEW'
        WHEN s.conditional_rate < v.rare_rate_threshold
            THEN 'RARE_COMBINATION_CANDIDATE'
        ELSE 'OBSERVED_NORMAL'
    END AS frequency_outcome
FROM scored AS s
CROSS JOIN params AS v
ORDER BY frequency_outcome, s.payment_id;
```

**Giải thích kết quả:** Một tổ hợp chưa từng thấy trong train nhưng có cohort đủ mẫu được gắn `NOVEL_COMBINATION_REVIEW`, không mặc định `RULE_VIOLATION`. Một tổ hợp đã thấy với tần suất dưới 0,5% được gắn `RARE_COMBINATION_CANDIDATE`. Nếu chỉ có 20 dòng huấn luyện trong cohort, trả `LOW_SUPPORT` chứ không tự chia `1/20` và xem đó là kết luận đáng tin.

**Điều kiện phụ thuộc vào policy:** Query này **không kiểm tra rằng tổ hợp được phép**. Tại tầng đánh giá cuối, kết hợp outcome với kết quả rule của mục 10. Nếu policy chặn, kết quả chính phải `RULE_VIOLATION`; nếu policy chưa sẵn sàng, không báo `OBSERVED_NORMAL` như một kết quả đã kiểm chứng đầy đủ.

### 11.1. Nếu không thấy trong train, phải làm gì?

`combo_n=0` thường được gọi là **unseen combination**. Đừng để công thức `-ln(0)` tạo vô cực rồi tự chặn mọi ca:

- Có thể dùng **Laplace/Dirichlet smoothing** nếu **tập trạng thái hữu hạn và được định nghĩa rõ**.
- Có thể dùng **backoff/hierarchical cohort** đã được duyệt.
- Có thể yêu cầu review khi nhóm mới chưa có đủ lịch sử.
- Có thể dùng mô hình học mối quan hệ phức tạp, nhưng phải có đánh giá out-of-sample.

Với `K` tổ hợp có thể theo domain đóng, hệ số `α>0`:

\[
\hat p_\alpha(C\mid G)=
\frac{n_{G,C}+\alpha}{n_G+\alpha K}.
\]

Đây là **ước lượng có giả định**, không phải xác suất chắc chắn “hợp lệ”. Nếu `K` thay đổi theo tenant/time, phải version domain. Nếu một tổ hợp **bị policy cấm**, smoothing không biến nó thành hợp lệ. Với hàng nghìn trường có độ phân biệt cao, `K` có thể cực lớn; cách smoothing đơn giản trở nên không phù hợp.

### 11.2. Tránh tự coi số đếm “rare” là lỗi

Một tổ hợp đã xuất hiện 3/1.000 đơn có `0,3%`. Ngưỡng minh họa `0,5%` đánh dấu hiếm, nhưng độ tin cậy của ước lượng phụ thuộc 1.000 đơn có độc lập/gần ổn định hay không. Nếu 1.000 đơn đều từ **một merchant duy nhất trong cùng giờ sự cố**, số mẫu độc lập hiệu quả có thể thấp hơn nhiều. Cần xem source-level bias, sự kiện theo lô, seasonality và cách lấy mẫu.

## 12. SQL: số tiền khác thường *trong cohort*, không trong toàn bảng

Quy tắc thống kê **đơn biến có điều kiện** là bước nền hữu ích trước khi dùng mô hình đa biến phức tạp. Ta so `amount_minor` theo:

```text
(country, currency, merchant_segment, channel)
```

Sử dụng **median**, **MAD** (median absolute deviation) và **p99** trong mỗi cohort:

\[
\mathrm{MAD}(G)=
\operatorname{median}_{i\in G}|x_i-\operatorname{median}_G(x)|.
\]

\[
z_{\mathrm{robust}}(x\mid G)=
\frac{|x-\operatorname{median}_G(x)|}
{1.4826\times\mathrm{MAD}(G)}.
\]

Hệ số 1,4826 thường dùng để hiệu chỉnh MAD khi dữ liệu có phân phối gần chuẩn; giao dịch bán hàng thường **lệch phải và nhiều đỉnh**, nên đây **không** phải điểm chuẩn hóa có phân phối chuẩn được bảo đảm. Nó là chỉ báo để xếp trường hợp cần kiểm tra.

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS train_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS train_end,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS train_as_of,
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS eval_start,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS eval_end,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS eval_as_of,
        200::bigint AS min_cohort_n,
        5.0::double precision AS robust_z_threshold
),
train AS (
    SELECT p.country, p.currency, p.merchant_segment,
           p.channel, p.amount_minor::double precision AS x
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.train_start
      AND p.event_at < v.train_end
      AND p.available_at <= v.train_as_of
      AND p.state = 'FINALIZED'
      AND p.amount_minor IS NOT NULL
      AND p.amount_minor >= 0
      AND p.country IS NOT NULL
      AND p.currency IS NOT NULL
      AND p.merchant_segment IS NOT NULL
      AND p.channel IS NOT NULL
),
medians AS (
    SELECT
        country, currency, merchant_segment, channel,
        COUNT(*) AS n,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY x
        ) AS median_x,
        PERCENTILE_CONT(0.99) WITHIN GROUP (
            ORDER BY x
        ) AS p99_x
    FROM train
    GROUP BY country, currency, merchant_segment, channel
),
deviations AS (
    SELECT
        t.country, t.currency, t.merchant_segment,
        t.channel, ABS(t.x - m.median_x) AS abs_dev
    FROM train AS t
    JOIN medians AS m
      ON m.country = t.country
     AND m.currency = t.currency
     AND m.merchant_segment = t.merchant_segment
     AND m.channel = t.channel
),
mads AS (
    SELECT
        country, currency, merchant_segment, channel,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY abs_dev
        ) AS mad_x
    FROM deviations
    GROUP BY country, currency, merchant_segment, channel
),
eval AS (
    SELECT p.payment_id, p.country, p.currency,
           p.merchant_segment, p.channel, p.amount_minor
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.eval_start
      AND p.event_at < v.eval_end
      AND p.available_at <= v.eval_as_of
      AND p.state = 'FINALIZED'
),
scored AS (
    SELECT
        e.*,
        m.n, m.median_x, m.p99_x, d.mad_x,
        CASE
            WHEN d.mad_x > 0
            THEN ABS(e.amount_minor::double precision - m.median_x)
                 / (1.4826 * d.mad_x)
        END AS robust_z
    FROM eval AS e
    LEFT JOIN medians AS m
      ON m.country = e.country
     AND m.currency = e.currency
     AND m.merchant_segment = e.merchant_segment
     AND m.channel = e.channel
    LEFT JOIN mads AS d
      ON d.country = e.country
     AND d.currency = e.currency
     AND d.merchant_segment = e.merchant_segment
     AND d.channel = e.channel
)
SELECT
    s.payment_id, s.country, s.currency,
    s.merchant_segment, s.channel,
    s.amount_minor, s.n AS baseline_n,
    ROUND(s.median_x::numeric, 2) AS baseline_median_minor,
    ROUND(s.p99_x::numeric, 2) AS baseline_p99_minor,
    ROUND(s.mad_x::numeric, 2) AS baseline_mad_minor,
    ROUND(s.robust_z::numeric, 3) AS robust_z,
    CASE
        WHEN s.country IS NULL OR s.currency IS NULL
          OR s.merchant_segment IS NULL OR s.channel IS NULL
          OR s.amount_minor IS NULL OR s.amount_minor < 0
            THEN 'INCOMPLETE_OR_INVALID_INPUT'
        WHEN s.n IS NULL
            THEN 'NO_BASELINE'
        WHEN s.n < v.min_cohort_n
            THEN 'LOW_SUPPORT'
        WHEN s.mad_x IS NULL OR s.mad_x = 0
            THEN 'DEGENERATE_BASELINE_REVIEW'
        WHEN s.robust_z > v.robust_z_threshold
            THEN 'AMOUNT_OUTLIER_CANDIDATE'
        ELSE 'OBSERVED_NORMAL'
    END AS amount_outcome
FROM scored AS s
CROSS JOIN params AS v
ORDER BY amount_outcome, s.payment_id;
```

**Cách đọc:**

- Nếu một cohort có median `800.000` và MAD `200.000` đơn vị nhỏ nhất, giao dịch `10.000.000` có:

\[
z_{\mathrm{robust}}
=\frac{10.000.000-800.000}{1,4826\times200.000}
\approx31,02.
\]

Điểm rất lớn ⇒ **ứng viên cần điều tra**. Nhưng nếu đây là bán sỉ hay do tiền tệ bị mã hóa sai, phải xem **ngữ nghĩa giao dịch** trước khi sửa.

- Với `MAD=0` (nhiều giá trị giống hệt nhau), không chia 0 hoặc gán outlier vô hạn. `DEGENERATE_BASELINE_REVIEW` cần chính sách riêng: dùng percentile/IQR, mô hình khác hoặc đánh giá nguồn.
- `PERCENTILE_CONT` ước lượng percentile bằng nội suy, không phải cam kết 99% giao dịch tương lai có số tiền thấp hơn. `p99` ở output là **bằng chứng tham chiếu**, query minh họa quyết định dựa trên `robust_z`.
- Dùng `double precision` cho thống kê để minh họa. Nếu số tiền cực lớn (lớn hơn độ chính xác nguyên của `double`), cần xử lý số học/quantile phù hợp với miền `NUMERIC` để tránh mất độ chính xác. Không dùng `double` cho **quyết toán số tiền cuối cùng**.
- Query tách riêng số tiền âm; nếu refund là một loại dữ liệu hợp lệ, hãy chia thành **cohort refund**, không gắn `INVALID` cho mọi giao dịch âm ở toàn hệ thống.
- Cohort chưa đủ `min_cohort_n` trả `LOW_SUPPORT`, không tự lấy baseline toàn bộ tiền tệ/country khác làm thay thế.

## 13. Bất thường do **quan hệ** giữa hai số: vượt xa outlier đơn biến

Giả sử một bảng chi tiết bán hàng có:

```text
quantity, unit_price_minor, discount_minor, gross_minor, net_minor
```

Một bản ghi có từng giá trị thuộc miền hợp lệ:

```text
quantity = 3
unit_price_minor = 100000
discount_minor = 10000
net_minor = 500000
```

Từng số riêng lẻ có thể không quá lớn. Nhưng nếu contract là:

\[
\text{expected\_net}
=\text{quantity}\times\text{unit\_price}
-\text{discount},
\]

thì số đúng theo các thành phần hiện có là `290.000`, khác `500.000`. Đây là **cross-field invariant / consistency rule**, không phải anomaly thống kê. Nếu có thuế, phí vận chuyển, phí dịch vụ hoặc cách làm tròn khác, contract phải đưa các thành phần đó vào trước khi kết luận.

SQL minh họa:

```sql
WITH scoped AS (
    SELECT
        line_id,
        quantity, unit_price_minor,
        discount_minor, net_minor
    FROM order_lines_finalized
    WHERE snapshot_id = 'order-lines-20261210-v1'
),
checked AS (
    SELECT *,
        quantity * unit_price_minor - discount_minor
            AS expected_net_minor
    FROM scoped
)
SELECT
    line_id,
    quantity, unit_price_minor, discount_minor,
    net_minor, expected_net_minor,
    net_minor - expected_net_minor AS delta_minor
FROM checked
WHERE quantity IS NOT NULL
  AND unit_price_minor IS NOT NULL
  AND discount_minor IS NOT NULL
  AND net_minor IS NOT NULL
  AND net_minor <> expected_net_minor;
```

**Giới hạn:** `order_lines_finalized` là một **bảng minh họa khác**, không có sẵn trong schema mục 8. Truy vấn chỉ đúng với công thức giả định và dữ liệu đã thống nhất **đơn vị tiền tệ và quy tắc làm tròn**. Nếu số lượng hay đơn giá âm có trường hợp nghiệp vụ hợp lệ, rule validity phải được định nghĩa riêng.

### 13.1. Tương quan số–số: không chỉ nhìn từng trục

Ví dụ một thiết bị công nghiệp có `temperature` và `pressure`. Mỗi giá trị có thể nằm trong giới hạn đơn biến, nhưng một **cặp nhiệt độ–áp suất** nằm rất xa đám mây dữ liệu lịch sử có thể là bất thường đa biến.

Với vector `x=(x_1,\dots,x_d)`, trung bình `\mu` và ma trận hiệp phương sai `\Sigma`:

\[
D_M^2(x)=(x-\mu)^T\Sigma^{-1}(x-\mu).
\]

**Mahalanobis distance** đo mức độ lệch có xét **tương quan và thang đo**. Nhưng:

- Phải có các thuộc tính số phù hợp, tập train đủ lớn và phân phối ổn định.
- `\Sigma` có thể suy biến khi hai trường trùng/chồng chéo tuyến tính hoặc số chiều quá lớn; cần regularization/robust covariance.
- Phân phối phi chuẩn, nhiều mode và nonlinearity có thể khiến threshold kiểu chi-square không phù hợp.
- Dữ liệu theo mùa/thiết bị/điều kiện vận hành cần cohort và feature engineering đúng.
- Nếu chỉ có 10 quan sát với 20 thuộc tính, ước lượng covariance thường không đáng tin.

Các phương pháp khác như **Isolation Forest**, Local Outlier Factor, autoencoder hoặc mô hình supervised cũng cần **validation, baseline version, drift monitoring và khả năng giải thích**, không phải “bật mô hình là tự biết giá trị sai”. Đây là các kỹ thuật mở rộng, không phải bằng chứng chính xác tuyệt đối.

## 14. Bất thường tập thể: một tổ hợp tăng bất ngờ theo thời gian

Một tổ hợp không nhất thiết hiếm trong toàn lịch sử nhưng có thể **tăng đột ngột** ở một kỳ:

```text
Ngày trước rollout:
    VN + WEB + CASH = 0,7% giao dịch WEB

Ngày sau rollout:
    VN + WEB + CASH = 22% giao dịch WEB
```

Nguyên nhân có thể là mã `CASH` bị mapping nhầm sau release, chương trình COD mới được phê duyệt, hoặc tỷ lệ đơn các merchant thay đổi. Phải điều tra **ngữ cảnh phát hành, nguồn và cohort**.

SQL đo tỷ lệ tổ hợp theo ngày:

```sql
WITH scoped AS (
    SELECT
        (p.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS business_date,
        p.country,
        p.channel,
        p.currency,
        p.payment_method
    FROM payments_finalized AS p
    WHERE p.event_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND p.event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND p.available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND p.state = 'FINALIZED'
      AND p.country = 'VN'
      AND p.channel = 'WEB'
      AND p.currency IS NOT NULL
      AND p.payment_method IS NOT NULL
)
SELECT
    business_date,
    COUNT(*) AS all_evaluable_web_payments,
    COUNT(*) FILTER (
        WHERE currency = 'VND' AND payment_method = 'CASH'
    ) AS vnd_cash_count,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE currency = 'VND' AND payment_method = 'CASH'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS vnd_cash_pct_of_web
FROM scoped
GROUP BY business_date
ORDER BY business_date;
```

**Giới hạn:** Query chỉ hiện **các ngày có dòng `scoped`**. Nếu cả một ngày hoàn toàn vắng dữ liệu, nó không xuất ra dòng `0/0`; muốn phát hiện kỳ ngừng cập nhật/thiếu dữ liệu phải **LEFT JOIN lịch kỳ vọng** từ module timeliness/completeness. Dữ liệu đến muộn cũng có thể khiến tỷ lệ ngày quá khứ thay đổi: để so lịch sử trung thực, cần giữ **đúng as-of/snapshot tại mỗi lần đánh giá**.

### 14.1. Drift và anomaly là hai vấn đề liên quan nhưng khác nhau

- **Data drift:** phân phối feature đầu vào đã thay đổi, ví dụ tỷ trọng `WEB+CASH` tăng.
- **Concept drift:** quan hệ giữa feature và nhãn/ý nghĩa mục tiêu thay đổi, ví dụ chương trình COD làm cặp WEB+CASH trở nên bình thường.
- **Data quality incident:** mapping lỗi, sai đơn vị, thiếu nguồn, trùng dữ liệu hoặc hệ thống ghi sai.

Một biểu đồ drift **không tự phân loại được ba nguyên nhân trên**. Cần kết hợp deployment metadata, sản phẩm/chính sách nghiệp vụ và đối soát nguồn. Không tự retrain trên dữ liệu nghi lỗi mà chưa kiểm soát.

## 15. Java 17+: đánh giá nhiều thuộc tính có bằng chứng

Ví dụ Java dưới đây đánh giá bản ghi theo **hai tín hiệu đa thuộc tính**:

1. **Tổ hợp danh mục** `(country,merchant_segment,channel)` điều kiện theo `(currency,method)`.
2. **Số tiền trong cohort** `(country,currency,merchant_segment,channel)`, sử dụng median/MAD.

Nó cũng kiểm tra **tổ hợp được phép theo policy scope** trước khi tính điểm thống kê, dùng các outcome tách biệt để không biến thiếu baseline thành PASS hoặc đếm trùng tín hiệu.

**Giả định của ví dụ:**

- Một `Payment` là một thanh toán cuối đã qua rule uniqueness/parse/time; các trường bắt buộc có dữ liệu hoặc trả `INCOMPLETE_CONTEXT`.
- Policy đã được chủ sở hữu phê duyệt, có manifest bao phủ những scope được phép; `PolicySnapshot` giữ một phần tập luật **đã được chọn đúng theo event time/as-of**. Mã minh họa **không tự phân giải** valid/recorded time.
- `CategoricalBaseline` có số mẫu `n` và counts trên **tập đào tạo cố định**. `AmountBaseline` có số mẫu, median, MAD **theo cùng currency**.
- Threshold `n≥200`, frequency `<0,5%`, robust z `>5` chỉ nhằm minh họa. Production phải chọn threshold qua đánh giá thực tế với label/owner, không dùng chúng mặc định.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class MultiAttributeAnomalyChecks {
    private static final long MIN_COHORT_N = 200;
    private static final BigDecimal RARE_LIMIT =
        new BigDecimal("0.005");
    private static final BigDecimal ROBUST_Z_LIMIT =
        new BigDecimal("5");
    private static final BigDecimal MAD_SCALE =
        new BigDecimal("1.4826");
    private static final MathContext MC = MathContext.DECIMAL64;

    record Payment(
        String paymentId,
        String country,
        String merchantSegment,
        String channel,
        String currency,
        String method,
        BigDecimal amountMinor
    ) {}

    record Scope(String country, String channel) {}

    record AllowedPair(
        String country,
        String currency,
        String channel,
        String method
    ) {}

    record PolicySnapshot(
        String policyVersion,
        Set<Scope> finalizedCompleteScopes,
        Set<AllowedPair> allowedPairs
    ) {}

    record CategoryCohort(
        String country,
        String merchantSegment,
        String channel
    ) {}

    record MoneyCohort(
        String country,
        String currency,
        String merchantSegment,
        String channel
    ) {}

    record Combo(String currency, String method) {}

    record CategoricalBaseline(
        String baselineVersion,
        long cohortN,
        Map<Combo, Long> combinationCounts
    ) {}

    record AmountBaseline(
        String baselineVersion,
        long cohortN,
        BigDecimal medianMinor,
        BigDecimal madMinor
    ) {}

    record Result(
        String paymentId,
        String finalOutcome,
        String policyOutcome,
        String comboOutcome,
        String amountOutcome,
        String policyVersion,
        String combinationBaselineVersion,
        String amountBaselineVersion,
        Long categoryCohortN,
        Long amountCohortN,
        BigDecimal conditionalRate,
        BigDecimal robustZ,
        List<String> reasonCodes
    ) {}

    static boolean missing(String s) {
        return s == null || s.isBlank();
    }

    static Result early(
        Payment p, String finalOutcome, String reason,
        String policyVersion
    ) {
        return new Result(
            p.paymentId(), finalOutcome,
            "NOT_EVALUATED", "NOT_EVALUATED", "NOT_EVALUATED",
            policyVersion, null, null,
            null, null, null, null,
            List.of(reason)
        );
    }

    static Result evaluate(
        Payment payment,
        PolicySnapshot policy,
        Map<CategoryCohort, CategoricalBaseline> categories,
        Map<MoneyCohort, AmountBaseline> amounts
    ) {
        Objects.requireNonNull(payment);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(categories);
        Objects.requireNonNull(amounts);

        if (missing(payment.paymentId())
                || missing(payment.country())
                || missing(payment.merchantSegment())
                || missing(payment.channel())
                || missing(payment.currency())
                || missing(payment.method())
                || payment.amountMinor() == null) {
            return early(
                payment, "INCOMPLETE_CONTEXT",
                "REQUIRED_ATTRIBUTE_MISSING",
                policy.policyVersion()
            );
        }
        if (payment.amountMinor().signum() < 0) {
            // Phải phân loại refund/negative-scope riêng trước.
            return early(
                payment, "INVALID_FOR_THIS_SCOPE",
                "NEGATIVE_AMOUNT_OUTSIDE_SALES_SCOPE",
                policy.policyVersion()
            );
        }

        Scope scope = new Scope(
            payment.country(), payment.channel()
        );
        if (!policy.finalizedCompleteScopes().contains(scope)) {
            return early(
                payment, "REFERENCE_NOT_READY",
                "NO_FINALIZED_COMPLETE_POLICY_SCOPE",
                policy.policyVersion()
            );
        }

        AllowedPair proposed = new AllowedPair(
            payment.country(), payment.currency(),
            payment.channel(), payment.method()
        );
        if (!policy.allowedPairs().contains(proposed)) {
            return new Result(
                payment.paymentId(), "RULE_VIOLATION",
                "DISALLOWED_COMBINATION",
                "NOT_EVALUATED", "NOT_EVALUATED",
                policy.policyVersion(), null, null,
                null, null, null, null,
                List.of("PAIR_NOT_IN_APPROVED_COMPLETE_ALLOWLIST")
            );
        }

        List<String> reasons = new ArrayList<>();
        CategoryCohort catKey = new CategoryCohort(
            payment.country(), payment.merchantSegment(),
            payment.channel()
        );
        MoneyCohort moneyKey = new MoneyCohort(
            payment.country(), payment.currency(),
            payment.merchantSegment(), payment.channel()
        );
        CategoricalBaseline cat = categories.get(catKey);
        AmountBaseline amount = amounts.get(moneyKey);

        String comboOutcome;
        BigDecimal conditionalRate = null;
        if (cat == null || cat.cohortN() == 0) {
            comboOutcome = "NO_BASELINE";
            reasons.add("CATEGORY_BASELINE_MISSING");
        } else if (cat.cohortN() < MIN_COHORT_N) {
            comboOutcome = "LOW_SUPPORT";
            reasons.add("CATEGORY_COHORT_TOO_SMALL");
        } else {
            Combo combo = new Combo(
                payment.currency(), payment.method()
            );
            long count = cat.combinationCounts().getOrDefault(
                combo, 0L
            );
            if (count < 0 || count > cat.cohortN()) {
                comboOutcome = "BASELINE_INCONSISTENT";
                reasons.add("CATEGORY_COUNT_OUTSIDE_COHORT");
            } else {
                conditionalRate = BigDecimal.valueOf(count)
                    .divide(
                        BigDecimal.valueOf(cat.cohortN()), MC
                    );
                if (count == 0) {
                    comboOutcome = "NOVEL_COMBINATION_REVIEW";
                    reasons.add("NO_TRAINING_OBSERVATION_FOR_COMBO");
                } else if (conditionalRate.compareTo(RARE_LIMIT) < 0) {
                    comboOutcome = "RARE_COMBINATION_CANDIDATE";
                    reasons.add("CONDITIONAL_FREQUENCY_BELOW_LIMIT");
                } else {
                    comboOutcome = "OBSERVED_NORMAL";
                }
            }
        }

        String amountOutcome;
        BigDecimal robustZ = null;
        if (amount == null || amount.cohortN() == 0) {
            amountOutcome = "NO_BASELINE";
            reasons.add("AMOUNT_BASELINE_MISSING");
        } else if (amount.cohortN() < MIN_COHORT_N) {
            amountOutcome = "LOW_SUPPORT";
            reasons.add("AMOUNT_COHORT_TOO_SMALL");
        } else if (amount.medianMinor() == null
                || amount.madMinor() == null
                || amount.madMinor().signum() <= 0) {
            amountOutcome = "DEGENERATE_BASELINE_REVIEW";
            reasons.add("ZERO_OR_INVALID_MAD");
        } else {
            BigDecimal numerator =
                payment.amountMinor()
                    .subtract(amount.medianMinor()).abs();
            BigDecimal denominator =
                amount.madMinor().multiply(MAD_SCALE);
            robustZ = numerator.divide(denominator, MC);
            if (robustZ.compareTo(ROBUST_Z_LIMIT) > 0) {
                amountOutcome = "AMOUNT_OUTLIER_CANDIDATE";
                reasons.add("ROBUST_Z_ABOVE_LIMIT");
            } else {
                amountOutcome = "OBSERVED_NORMAL";
            }
        }

        boolean hasCandidate =
            comboOutcome.equals("NOVEL_COMBINATION_REVIEW")
            || comboOutcome.equals("RARE_COMBINATION_CANDIDATE")
            || amountOutcome.equals("AMOUNT_OUTLIER_CANDIDATE");

        boolean hasInsufficientEvidence =
            comboOutcome.equals("NO_BASELINE")
            || comboOutcome.equals("LOW_SUPPORT")
            || comboOutcome.equals("BASELINE_INCONSISTENT")
            || amountOutcome.equals("NO_BASELINE")
            || amountOutcome.equals("LOW_SUPPORT")
            || amountOutcome.equals("DEGENERATE_BASELINE_REVIEW");

        String finalOutcome =
            hasCandidate && hasInsufficientEvidence
                ? "ANOMALY_CANDIDATE_WITH_INCOMPLETE_BASELINE"
                : hasCandidate
                ? "ANOMALY_CANDIDATE"
                : hasInsufficientEvidence
                ? "INDETERMINATE_BASELINE"
                : "OBSERVED_NORMAL";

        return new Result(
            payment.paymentId(), finalOutcome,
            "ALLOWED_BY_POLICY", comboOutcome, amountOutcome,
            policy.policyVersion(),
            cat == null ? null : cat.baselineVersion(),
            amount == null ? null : amount.baselineVersion(),
            cat == null ? null : cat.cohortN(),
            amount == null ? null : amount.cohortN(),
            conditionalRate, robustZ,
            List.copyOf(reasons)
        );
    }

    public static void main(String[] args) {
        PolicySnapshot policy = new PolicySnapshot(
            "payments-v3",
            Set.of(new Scope("VN", "WEB")),
            Set.of(
                new AllowedPair("VN", "VND", "WEB", "CARD"),
                new AllowedPair("VN", "VND", "WEB", "CASH"),
                new AllowedPair(
                    "VN", "VND", "WEB", "BANK_TRANSFER"
                )
            )
        );

        Map<CategoryCohort, CategoricalBaseline> categories =
            Map.of(
                new CategoryCohort("VN", "RETAIL", "WEB"),
                new CategoricalBaseline(
                    "categorical-v1",
                    1000,
                    Map.of(
                        new Combo("VND", "CARD"), 990L,
                        new Combo("VND", "CASH"), 10L
                    )
                )
            );

        Map<MoneyCohort, AmountBaseline> amounts =
            Map.of(
                new MoneyCohort(
                    "VN", "VND", "RETAIL", "WEB"
                ),
                new AmountBaseline(
                    "amount-v1",
                    1000,
                    new BigDecimal("800000"),
                    new BigDecimal("200000")
                )
            );

        List<Payment> examples = List.of(
            new Payment(
                "P-01", "VN", "RETAIL", "WEB",
                "VND", "CARD", new BigDecimal("780000")
            ),
            new Payment(
                "P-03", "VN", "RETAIL", "WEB",
                "VND", "CARD", new BigDecimal("95000000")
            ),
            new Payment(
                "P-04", "VN", "RETAIL", "WEB",
                "EUR", "CASH", new BigDecimal("150")
            ),
            new Payment(
                "P-07", "VN", "RETAIL", "WEB",
                "VND", "BANK_TRANSFER", new BigDecimal("800000")
            ),
            new Payment(
                "P-08", "VN", "WHOLESALE", "WEB",
                "VND", "CARD", new BigDecimal("800000")
            )
        );

        for (Payment p : examples) {
            Result result = evaluate(
                p, policy, categories, amounts
            );
            System.out.println(
                p.paymentId() + " => "
                + result.finalOutcome()
                + "; combo=" + result.comboOutcome()
                + "; amount=" + result.amountOutcome()
                + "; reasons=" + result.reasonCodes()
            );
        }

        // P-01: OBSERVED_NORMAL
        // P-03: ANOMALY_CANDIDATE (amount outlier)
        // P-04: RULE_VIOLATION (EUR+CASH không được duyệt)
        // P-07: ANOMALY_CANDIDATE (allowed but unseen in train)
        // P-08: INDETERMINATE_BASELINE (WHOLESALE thiếu baseline)
    }
}
```

### 15.1. Đọc và áp dụng mã đúng cách

1. **Policy trước thống kê:** Code chỉ đánh giá tổ hợp thống kê khi policy đã chốt scope `VN–WEB` và bộ giá trị được phép. Trong triển khai thật, cần kiểm tra **country, channel, merchant, version, event time, recorded time và các ngoại lệ**, không hard-code ví dụ.
2. **Tổ hợp mới nhưng được phép:** `BANK_TRANSFER` nằm trong allowlist nhưng chưa xuất hiện trong lịch sử của cohort. `P-07` được gắn **ứng viên mới lạ cần xem xét**, không phải `RULE_VIOLATION`.
3. **So cùng đơn vị:** `amountMinor` của `VN–VND–RETAIL–WEB` không được đem so với baseline EUR hoặc khác segment. Ngưỡng không tự áp qua currency.
4. **Mẫu số:** `CategoricalBaseline.cohortN` là số bản ghi train hợp lệ thuộc cohort; `combinationCounts` phải cùng grain, cutoff và policy feature. Nếu count lớn hơn tổng cohort, code phát hiện `BASELINE_INCONSISTENT`.
5. **Không đủ baseline:** `P-08` thuộc WHOLESALE, không có cohort baseline. Code không lấy RETAIL làm fallback ngầm, vì vậy `INDETERMINATE_BASELINE` là kết luận an toàn.
6. **Kết quả đa tín hiệu:** Có thể vừa `AMOUNT_OUTLIER_CANDIDATE` vừa `RARE_COMBINATION_CANDIDATE`. Trả riêng hai outcome và reason, không cộng 2 thành hai bản ghi lỗi.
7. **Không phá tiền tệ:** `BigDecimal` dùng cho số tiền và tỉ lệ; các lựa chọn rounding/scale phải được cố định khi lưu giá trị/score có thể tái hiện.
8. **Code chạy trên snapshot đã được chuẩn bị:** Hàm `evaluate` không kiểm chứng uniqueness, trạng thái FINALIZED, time zone, record source hoặc manifest. Những bước đó là tiền đề của pipeline DQ.
9. **Performance:** Với dữ liệu lớn, baseline được tính trước theo partition, nạp có version và truy cập thông qua lookup; không tạo `Map` chứa mọi record trong RAM hoặc load bản ghi nhạy cảm vào log.

### 15.2. Vì sao mã trả nhiều outcome thay vì một cờ lỗi?

Giả sử `P-09` hiếm theo tổ hợp, lại có số tiền không đủ baseline:

```text
policy_outcome   = ALLOWED_BY_POLICY
combo_outcome    = RARE_COMBINATION_CANDIDATE
amount_outcome   = LOW_SUPPORT
final_outcome    = ANOMALY_CANDIDATE_WITH_INCOMPLETE_BASELINE
```

Nếu chỉ trả một boolean `anomalous=true`, người vận hành sẽ không biết:

- Cần kiểm tra một quy tắc **cứng** hay chỉ thống kê hiếm?
- Cần xin thêm baseline hay kiểm tra giao dịch?
- Score nào có thể tính được, số mẫu là bao nhiêu?
- Có thể publish dữ liệu mà chỉ gắn nhãn theo dõi, hay phải cách ly?

**Đặt outcome đúng ngữ nghĩa** giúp ngăn việc sửa dữ liệu bừa bãi hoặc biến một mức hiếm thành một phán quyết nghiêm trọng.

## 16. Bằng chứng để giải thích một bản ghi bất thường

Một bản ghi kết quả chất lượng nên có thông tin tối thiểu:

```json
{
  "run_id": "dq-anomaly-20261210-1200",
  "rule_id": "DQ.PAYMENTS.MULTI_ATTRIBUTE_ANOMALY",
  "rule_version": "3.0.0",
  "dimension": "CONSISTENCY",
  "scope_type": "PAYMENT",
  "scope_key": {
    "source_system": "checkout-vn",
    "payment_id": "P-03"
  },
  "record_version_id": "payment-P-03-v1",
  "source_snapshot_id": "payments-final-20261210-v1",
  "baseline_version": "amount-v1",
  "policy_version": "payments-v3",
  "cohort": {
    "country": "VN",
    "merchant_segment": "RETAIL",
    "channel": "WEB",
    "currency": "VND"
  },
  "observed": {
    "amount_minor": "95000000",
    "payment_method": "CARD"
  },
  "baseline": {
    "cohort_n": 1000,
    "median_amount_minor": "800000",
    "mad_amount_minor": "200000",
    "robust_z": "317.69"
  },
  "policy_outcome": "ALLOWED_BY_POLICY",
  "statistical_outcome": "AMOUNT_OUTLIER_CANDIDATE",
  "final_outcome": "ANOMALY_CANDIDATE",
  "reason_codes": ["ROBUST_Z_ABOVE_LIMIT"],
  "training_event_window": {
    "start": "2026-10-01T00:00:00+07:00",
    "end_exclusive": "2026-12-01T00:00:00+07:00"
  },
  "training_data_as_of": "2026-12-05T05:00:00Z",
  "evaluation_as_of": "2026-12-10T05:00:00Z",
  "feature_version": "features-v5",
  "owner": "payment-data-steward",
  "review_status": "PENDING"
}
```

**Lưu ý các con số:** Với median `800.000`, MAD `200.000` và amount `95.000.000`, robust z được tính là:

\[
\frac{95.000.000-800.000}{1,4826\times200.000}
\approx317,69.
\]

Các con số trong JSON là **minh họa thống nhất với công thức**, không phải điểm gian lận. `training_data_as_of` tương đương **12:00 +07** ngày 05/12. Khi chạy thật, hãy ghi **giá trị và bằng chứng do engine tính**, không điền tay từ ví dụ.

### 16.1. Tách raw values, features và evidence refs

Không nhất thiết lưu toàn bộ payload hoặc dữ liệu cá nhân trong event log phổ thông. Với thông tin nhạy cảm:

```text
source_record_ref
feature_snapshot_id
feature_names + numeric evidence (đã đánh giá quyền)
restricted_raw_evidence_ref
policy_manifest_id
baseline_version
reason_codes
cohort_count + score components
```

Ghi rõ **feature nào đã chuẩn hóa, bằng quy tắc và version nào**. Nếu `country` bị suy từ IP, không gọi nó là quốc gia của merchant đã xác minh. Nếu `currency` là mã do producer phát, so với tham chiếu currency của merchant cần một rule accuracy/consistency riêng.

### 16.2. Kết quả ở cấp nhóm và cấp thời gian

Khi 5.000 giao dịch sau release cùng mang tổ hợp `WEB+CASH`, chỉ log 5.000 lỗi hàng giống nhau có thể gây **alert storm** mà không giải thích nguyên nhân.

Ngoài evidence cấp bản ghi, hãy tạo **group incident** có:

```text
incident_id
rule_id/version
source_system + producer_version
cohort + business_window
first_seen_at, last_seen_at
affected_record_count
expected_rate, observed_rate
representative_evidence_refs
suspected_release_id
owner, severity, remediation_state
```

Điều này giúp gom cảnh báo có chủ đích, nhưng **không xóa** record-level lineage cần cho đối soát và khắc phục.

## 17. Giám sát và đánh giá chất lượng phát hiện

### 17.1. Một dashboard cần tối thiểu các mẫu số

| Metric | Định nghĩa | Điều cần chú ý |
| --- | --- | --- |
| `input_rows` | Số dòng thuộc snapshot và scope gốc | Bao gồm cả dòng chưa đánh giá được |
| `eligible_rows` | Dòng đúng grain, state, đủ điều kiện rule | Không giấu dòng missing/invalid |
| `policy_evaluable_rows` | Dòng đã có policy/manifest có hiệu lực | Khác `eligible_rows` nếu nguồn rule thiếu |
| `baseline_evaluable_rows` | Dòng có cohort baseline đủ dữ kiện | Không suy từ số output đã publish |
| `hard_rule_violation_rows` | Dòng vi phạm policy có thẩm quyền | Cần evidence/source refs |
| `statistical_candidate_rows` | Dòng vượt ngưỡng thống kê | **Chưa đồng nghĩa lỗi thật** |
| `low_support_rows` | Dòng có cohort nhỏ dưới ngưỡng | Giới hạn suy luận, không coi PASS |
| `new_combination_rows` | Dòng có combo chưa thấy trong train | Có thể do rollout hợp lệ |
| `amount_outlier_rows` | Dòng ngoài cohort distribution | Cần cùng currency/segment |
| `reviewed_alerts` | Cảnh báo đã có nhãn hậu kiểm | Mẫu review có thể bị lệch |
| `confirmed_quality_incidents` | Trường hợp đã xác minh sai dữ liệu | Không trộn với gian lận hoặc “hiếm” |
| `false_positive_count` | Alert được xác minh hợp lệ | Chú thích quy trình review |
| `drift_signals` | Phân phối/tỷ lệ tổ hợp đổi | Không tự chẩn đoán root cause |
| `evaluation_error_rows` | Truy vấn/model/inference thất bại | Phải tách khỏi normal |

Ví dụ tỷ lệ coverage:

\[
\text{Policy coverage}
=\frac{\text{policy\_evaluable\_rows}}{\text{eligible\_rows}},
\]

\[
\text{Baseline coverage}
=\frac{\text{baseline\_evaluable\_rows}}{\text{eligible\_rows}},
\]

\[
\text{Statistical alert share}
=\frac{\text{statistical\_candidate\_rows}}{\text{baseline\_evaluable\_rows}}.
\]

Với mẫu số 0, tỷ lệ là **không xác định**, không gọi 0% lỗi. `statistical_candidate_rows` là số **dòng duy nhất có ít nhất một tín hiệu**, không phải tổng số lần flag theo từng feature; một dòng vừa hiếm combo vừa outlier amount chỉ đóng góp **một** vào số dòng cảnh báo.

### 17.2. Precision và recall cần nhãn đáng tin

Trên tập đã được kiểm chứng độc lập:

\[
\text{Precision}=\frac{TP}{TP+FP},
\qquad
\text{Recall}=\frac{TP}{TP+FN}.
\]

Nhưng khi chỉ gửi **những dòng bị cảnh báo** cho reviewer, ta chủ yếu có dữ liệu về `TP` và `FP`; không đủ biết `FN` trong những dòng không bị cảnh báo. **Không được tự báo recall 100%**. Nên thiết kế **review sampling** gồm một phần cảnh báo và một phần không cảnh báo, nhiều mức score, cohort/source/time khác nhau; đánh giá chi phí và quyền riêng tư của việc review.

**Precision trên tập review không tự là precision toàn hệ thống.** Cần nói rõ cách lấy mẫu, độ trễ nhãn, người gán nhãn và độ tin cậy nếu công bố kết quả.

### 17.3. Chọn threshold theo chi phí sai số

Một hệ thống kiểm tra giá trị đơn hàng có thể tối ưu cho **review workload** và tác động downstream:

| Threshold | Hành vi thường gặp | Rủi ro |
| --- | --- | --- |
| Rất thấp | Nhiều cảnh báo, dễ bắt mẫu lạ | Alert fatigue, review backlog |
| Rất cao | Ít cảnh báo, tiết kiệm review | Bỏ sót trường hợp sai có mức độ vừa |
| Chỉ đếm anomaly rate | Không xét severity | Gộp sự cố nhỏ với ảnh hưởng lớn |
| Có severity theo data product | Ưu tiên trường hợp nguy hiểm | Cần owner, policy và evidence |

Không dùng một ngưỡng score cố định cho mọi merchant, tiền tệ và giai đoạn nếu phân phối khác nhau đáng kể. Ngưỡng phải được đánh giá trên tập **out-of-time** và phân đoạn, có reviewer/owner phê duyệt.

### 17.4. Tránh vòng lặp làm sạch tự củng cố

Một vòng lặp nguy hiểm:

```text
1. Mô hình gắn 10% dòng bất thường.
2. Pipeline xóa/quarantine tất cả và chỉ train trên 90% còn lại.
3. Baseline mới coi phần đuôi phân phối là lỗi mặc định.
4. Nhiều trường hợp hợp lệ tiếp tục bị loại.
```

Nếu cần loại dữ liệu lỗi khỏi train, chỉ loại theo **label/điều tra/chính sách có căn cứ**, ghi phiên bản và tác động. Các dòng bị cách ly vẫn nằm trong **mẫu số gốc** và có trạng thái riêng; nếu không, chỉ số “dữ liệu sạch” sẽ tăng giả.

## 18. Xử lý bất thường trong pipeline mà không làm mất chứng cứ

### 18.1. Đề xuất pipeline kiểm tra theo nhiều tầng

```mermaid
flowchart TD
    A["Source snapshot + raw evidence"] --> B["Schema, grain, uniqueness, event time"]
    B --> C["Validate/standardize features có version"]
    C --> D{"Input complete?"}
    D -->|Không| E["INCOMPLETE_CONTEXT + quarantine/review"]
    D -->|Có| F["Approved policy at event/as-of"]
    F -->|Not ready| G["REFERENCE_NOT_READY + retry/escalate"]
    F -->|Vi phạm| H["RULE_VIOLATION + incident evidence"]
    F -->|Đạt| I["Select cohort + frozen baseline version"]
    I --> J{"Sample size / baseline ready?"}
    J -->|Không| K["LOW_SUPPORT / NO_BASELINE"]
    J -->|Có| L["Conditional rarity + numeric deviations"]
    L --> M{"Threshold exceeded?"}
    M -->|Có| N["ANOMALY_CANDIDATE + review queue"]
    M -->|Không| O["OBSERVED_NORMAL"]
    H --> P["Owner review / root cause / correction"]
    N --> P
    E --> P
    P --> Q["Re-evaluate with new run + history"]
    O --> R["Publish according to product risk policy"]
    K --> R
    G --> R
```

**Nhánh `LOW_SUPPORT`/`REFERENCE_NOT_READY` không tự được publish như đã PASS.** Sơ đồ chỉ cho biết chúng đi tới bước ra quyết định publish; tại đó **data product phải quy định** có cho dùng tạm kèm nhãn/giới hạn hay phải chặn. Ví dụ báo cáo tổng hợp không trọng yếu có thể chấp nhận số liệu `PROVISIONAL`, còn luồng quyết toán phải chờ đủ căn cứ.

### 18.2. Phương án xử lý theo mức độ chứng cứ

| Trường hợp | Hành động khả thi | Không nên làm |
| --- | --- | --- |
| Vi phạm policy cứng và có chứng cứ nguồn | Chặn bước sử dụng rủi ro, mở incident, xác minh chủ thể chịu trách nhiệm | Tự đổi tiền tệ/trạng thái để thành hợp lệ |
| Tổ hợp hiếm nhưng được policy cho phép | Gắn review candidate, lấy thêm evidence, theo dõi rollout | Kết luận fraud/sai giá trị chỉ từ tần suất |
| Số tiền lệch theo cohort | Đối soát hóa đơn/ledger, đơn vị và ngữ nghĩa loại giao dịch | Cắt giá trị xuống p99 hoặc thay bằng median |
| Dữ liệu thiếu country/currency | Rule completeness/validity, yêu cầu bổ sung nguồn | Đặt country mặc định theo IP hoặc gán currency=VND không có căn cứ |
| Baseline ít mẫu | Backoff theo policy, xin thêm lịch sử, review bằng người | Tự dùng baseline toàn công ty rồi báo chắc chắn |
| Drift sau release | Xem deployment/config/producer version và lịch chiến dịch | Retrain ngay để cảnh báo biến mất |
| Model/SQL timeout | `EVALUATION_ERROR`, retry idempotent, theo dõi SLA | Đếm như `OBSERVED_NORMAL` vì không có alert |
| Dữ liệu đến muộn | Cập nhật snapshot/run, giữ lịch sử kết quả tại cutoff cũ | Dùng dữ liệu sau cutoff để sửa ngầm báo cáo cũ |

### 18.3. Khi nào tạo một incident chung?

Giả sử 20.000 bản ghi sau một release bị đổi `payment_method=CARD` thành `CASH` nhưng các trường khác không đổi. Nếu chạy từng bản ghi và gửi 20.000 email, hệ thống trực dễ bị quá tải.

Một **grouped incident** nên sử dụng:

```text
incident_key = (
    rule_id,
    producer_version,
    source_system,
    cohort_id,
    business_window,
    reason_code
)

summary:
    affected_row_count
    baseline_rate
    observed_rate
    first_seen_at
    last_seen_at
    sample_evidence_refs
    source_snapshot_id
    severity
    owner
```

Tuy nhiên, nếu incident có nhiều record, cần giữ **mapping tới từng record/version** để sau này đối soát, backfill và chứng minh kết quả. Gom alert không phải xóa lineage.

### 18.4. Tránh tự động “làm sạch” bằng thống kê

Các lệnh kiểu:

```text
if amount > p99:
    amount = p99
if combination_count < 3:
    delete_row()
if currency_not_seen_before:
    currency = "VND"
```

**Không phải phương án sửa dữ liệu có căn cứ.** Chúng có thể tạo sự sai lệch nghiêm trọng, làm mất các đơn lớn hợp lệ và ảnh hưởng báo cáo tài chính. Nếu cần **winsorization/capping** cho một mô hình phân tích riêng, phải ghi đó là **biến đổi feature có version**, không ghi đè giá trị giao dịch gốc hoặc coi nó là sự thật đã sửa.

## 19. Kiểm thử và tiêu chí nghiệm thu

Hãy kiểm thử **đúng quan hệ nhiều thuộc tính**, không chỉ từng giá trị:

| ID test | Dữ liệu/điều kiện | Kỳ vọng |
| --- | --- | --- |
| T01 | `VN,VND,WEB,CARD`, số tiền gần median, đủ mẫu | `OBSERVED_NORMAL` |
| T02 | `VN,VND,WEB,CARD`, amount vượt robust z | `AMOUNT_OUTLIER_CANDIDATE` |
| T03 | `VN,EUR,WEB,CASH` bị policy đầy đủ cấm | `RULE_VIOLATION` |
| T04 | Cặp mới được phép nhưng 0 mẫu train | `NOVEL_COMBINATION_REVIEW`, không gọi sai |
| T05 | Cùng amount nhưng cohort RETAIL/WHOLESALE khác | Kết quả có thể khác, dùng đúng cohort |
| T06 | Cohort chỉ có 12 giao dịch | `LOW_SUPPORT`, không tự kết luận bình thường |
| T07 | Không có baseline cho currency mới | `NO_BASELINE` hoặc policy check riêng |
| T08 | `amount=NULL` hoặc currency thiếu | `INCOMPLETE_CONTEXT` |
| T09 | `event_at` thiếu, không xác định kỳ | Rule timestamp completeness/validity riêng |
| T10 | `MAD=0` với 500 mẫu bằng nhau | `DEGENERATE_BASELINE_REVIEW`, không chia 0 |
| T11 | Một payment bị retry 4 lần | Theo grain chỉ một payment logic nếu contract yêu cầu |
| T12 | Policy manifest chưa `FINALIZED` | `REFERENCE_NOT_READY`, không gắn cặp bị cấm |
| T13 | Hai policy versions cùng hiệu lực mâu thuẫn | `AMBIGUOUS_POLICY` hoặc block |
| T14 | Target event trước train nhưng available sau cutoff | Không được dùng ở run cutoff cũ |
| T15 | Một batch thay đổi tỷ lệ WEB+CASH sau release | Group incident/drift alert có source version |
| T16 | Cùng record vừa rare combo vừa amount outlier | Một record candidate, hai reason codes |
| T17 | Thay normalization của country/currency | Test parity, policy/baseline version đổi |
| T18 | Model có 1.000 cảnh báo, chỉ review 10 score cao | Không công bố recall trên toàn tập |
| T19 | Giao dịch âm hợp lệ là refund | Rule/cohort `REFUND` riêng, không ép scope sales |
| T20 | Dữ liệu cá nhân trong evidence | Chỉ refs/masking có quyền, không log đầy đủ |

### 19.1. Kiểm thử tính nhất quán SQL–Java

Khi triển khai cùng rule bằng hai engine:

1. Dùng **một bộ fixtures** có đầy đủ tiền tệ, phân khúc, NULL, số tiền, thời gian, policy version và baseline version.
2. So outcome theo `payment_id + record_version_id`, không theo vị trí dòng.
3. Kiểm tra cả **giá trị trung gian**: `cohort_n`, `combo_n`, `conditional_rate`, median, MAD, robust z, reason codes.
4. Công bố quy tắc làm tròn/so ngưỡng. Ví dụ `rate < 0.005` khác `rate <= 0.005`.
5. Kiểm tra timestamp và timezone thống nhất; không dùng calendar date theo server timezone ngầm.
6. Lưu evidence nếu hai engine lệch; không tự chọn bản có ít cảnh báo hơn.

**Khác biệt đáng chú ý:** Truy vấn SQL `PERCENTILE_CONT` có thể nội suy theo `double precision`, trong khi Java nhận median/MAD đã được precompute bằng `BigDecimal`. Production nên **đóng băng và dùng chung một baseline artifact** hoặc chứng minh quy tắc tính tương đương; không hy vọng hai engine tự ra số hoàn toàn giống khi cách nội suy và làm tròn khác.

### 19.2. Kiểm thử hiệu năng và khả năng vận hành

Profiling nhiều tổ hợp có thể gây **bùng nổ cardinality**. Trước khi đưa vào pipeline:

- Ước lượng số cohort và số bộ thuộc tính cần đếm theo từng nguồn.
- Tránh đưa ID duy nhất, timestamp mili giây hoặc free-text vào bộ khóa tần suất nếu không có lý do.
- Xem phân bố **hot keys**, dữ liệu lệch theo merchant, nguồn rất lớn.
- Kiểm soát bộ nhớ/truy vấn `GROUP BY` và `PERCENTILE_CONT` theo partition/độ lớn dữ liệu.
- Dùng baseline aggregate có version; không chạy lại percentile lịch sử cho từng record nếu không cần.
- Giới hạn kích thước evidence và quyền truy cập; không đính kèm payload khách hàng trong alert.
- Theo dõi thời gian tạo baseline, thời gian inference, số bản ghi chưa được đánh giá và SLA publish.
- Có đường xử lý fallback **được phê duyệt** khi baseline chưa đủ thay vì bỏ lặng giao dịch.

## 20. Bài tập thực hành

### 20.1. Dữ liệu cho bài tập

Đơn vị có hai phân khúc **RETAIL** và **WHOLESALE**. Mọi dòng trong ví dụ đều là một thanh toán logic `FINALIZED` ở cùng cutoff; policy phiên bản `payments-v3` được chốt và cho phép `VN,VND,WEB,CARD`, `VN,VND,WEB,CASH` và `VN,VND,WEB,BANK_TRANSFER`. **Không cho phép `VN,EUR,WEB,CASH` trong phạm vi đó.**

Dữ liệu baseline (snapshot train đã chốt):

| Cohort | Số mẫu train | Tổ hợp con trong cohort | Số lần | Median amount_minor | MAD |
| --- | ---: | --- | ---: | ---: | ---: |
| VN–RETAIL–WEB | 1.000 | VND + CARD | 980 | 800.000 | 200.000 |
| VN–RETAIL–WEB | 1.000 | VND + CASH | 20 | 800.000 | 200.000 |
| VN–WHOLESALE–WEB | 50 | VND + CARD | 50 | 10.000.000 | 2.000.000 |

Lưu ý: `cohort_n=1000` ở hai dòng RETAIL chỉ là **mẫu số lặp lại để dễ đọc**, không phải cộng thành 2.000. Số lượng từng tổ hợp 980+20=1000 và không có BANK_TRANSFER trong lịch sử RETAIL.

Các giao dịch cần đánh giá:

| Payment | Segment | Country | Currency | Channel | Method | amount_minor |
| --- | --- | --- | --- | --- | --- | ---: |
| X1 | RETAIL | VN | VND | WEB | CARD | 900.000 |
| X2 | RETAIL | VN | VND | WEB | CARD | 4.000.000 |
| X3 | RETAIL | VN | VND | WEB | CASH | 300.000 |
| X4 | RETAIL | VN | VND | WEB | BANK_TRANSFER | 800.000 |
| X5 | RETAIL | VN | EUR | WEB | CASH | 150 |
| X6 | WHOLESALE | VN | VND | WEB | CARD | 10.000.000 |
| X7 | RETAIL | VN | `NULL` | WEB | CARD | 900.000 |

Cho `min_cohort_n=200`, `rare_rate_threshold=0,005` (0,5%) và `robust_z_threshold=5`. Giả định baseline thống kê được áp cho những bộ giá trị đã qua policy.

### 20.2. Câu hỏi

1. Giải thích vì sao `X1` và `X2` đều qua kiểm tra miền giá trị, nhưng có thể có kết quả bất thường khác nhau.
2. Tính `P(VND+CASH | VN,RETAIL,WEB)`. `X3` có bị gắn `RARE_COMBINATION_CANDIDATE` với ngưỡng 0,5% không?
3. Vì sao `X4` là **tổ hợp mới nhưng được phép**, thay vì `RULE_VIOLATION`?
4. Với `X5`, bước nào phải được kiểm tra **trước** tần suất thống kê? Outcome chính là gì?
5. `X6` có amount 10 triệu, lớn hơn nhiều so với median RETAIL 800 nghìn. Có được so với RETAIL và báo bất thường không?
6. `X7` có currency `NULL`. Có nên gắn vào cohort `VN,RETAIL,WEB` rồi giả định currency VND không?
7. Tính robust z của `X2` khi median 800.000 và MAD 200.000. Outcome theo ngưỡng 5 là gì?
8. Nếu thêm 10.000 giao dịch RETAIL–WEB mới vào train **trước khi đánh giá lại một giao dịch cũ**, cần lưu dependency nào để tái hiện kết quả cũ?
9. Viết SQL tính `combination_count/cohort_n` theo country, segment, channel, currency, method; xác định đúng mẫu số.
10. Thiết kế evidence JSON cho `X2` gồm rule/version, amount, baseline cohort/n/median/MAD, score, cutoff, source snapshot và reason code.
11. Nếu merchant triển khai COD, số `WEB+CASH` tăng từ 2% lên 35%, đây có phải lỗi không? Liệt kê bằng chứng cần kiểm tra.
12. Một batch bị nhân đôi sau retry, khiến `COUNT(*)` của tổ hợp tăng gấp đôi. Vì sao số đếm và baseline phải kiểm tra **grain/uniqueness** trước?
13. Nếu policy manifest bị thiếu nhưng tổ hợp rất phổ biến, có được kết luận `ALLOWED_BY_POLICY` không?
14. Nếu một payment có hai reason codes `RARE_COMBO` và `AMOUNT_OUTLIER`, hãy nêu cách đếm số **record candidate** và số **signal** đúng grain.
15. Cho một source có `event_at` ngày 09/12 nhưng `available_at` ngày 11/12, report chạy với cutoff 10/12 phải làm gì?
16. Một reviewer chỉ xem 50 giao dịch score cao nhất, 40 được xác minh là dữ liệu sai. Có thể công bố precision/recall cho toàn bộ 100.000 giao dịch không?
17. Đề xuất chính sách vận hành riêng cho **báo cáo marketing** và **quyết toán tài chính** khi cùng một anomalous payment xuất hiện.
18. Nêu ba nguy cơ khi dùng `-ln(0)`, model score chưa calibration hoặc percentile trên cohort có 10 dòng.
19. Thiết kế bài test SQL/Java cho đúng ngưỡng `rate=0,005`, `robust_z=5`, `MAD=0` và đồng tiền mới chưa có baseline.
20. Sau khi điều tra thấy một giao dịch cao là hợp lệ, cách dùng feedback để cải thiện mô hình mà vẫn tránh học các giao dịch lỗi thành bình thường?

### 20.3. Đáp án định hướng

**Câu 1–7:**

- `X1`: amount gần median và tổ hợp CARD phổ biến. Không có tín hiệu hiếm hoặc số tiền lệch theo giả định ⇒ `OBSERVED_NORMAL`.
- `X2`: cùng tổ hợp CARD như X1, nhưng amount 4 triệu so median 800 nghìn/MAD 200 nghìn:

\[
\frac{4.000.000-800.000}{1,4826\times200.000}
\approx10,79,
\]

nên là `AMOUNT_OUTLIER_CANDIDATE` (không tự kết luận số tiền sai).
- `X3`: `20/1000=2%`, cao hơn ngưỡng `0,5%`. Không gắn **rare combo** theo ngưỡng này; amount cũng không lớn theo baseline.
- `X4`: policy cho phép BANK_TRANSFER, nhưng lịch sử có 0 mẫu ở cohort; `NOVEL_COMBINATION_REVIEW` là tín hiệu thống kê, không phải policy violation.
- `X5`: policy đã chốt **không cho phép** VN/EUR/WEB/CASH nên `RULE_VIOLATION` trước thống kê.
- `X6`: cohort WHOLESALE có `n=50<200`, nên `LOW_SUPPORT`, không lấy median RETAIL làm chuẩn cho WHOLESALE.
- `X7`: `INCOMPLETE_CONTEXT`, cần điều tra currency nguồn; không tự điền VND vì phổ biến.

**Câu 8–15:**

- Phải lưu `baseline_version`, training window/data as-of, training snapshot, feature/model versions, policy version và evaluation cutoff.
- SQL cần nhóm `(country,merchant_segment,channel)` làm mẫu số; tổ hợp con `(currency,method)`. Không dùng tổng giao dịch nhiều country/segment làm mẫu số của một cohort.
- Một payment có nhiều signal chỉ đóng góp **1** vào `statistical_candidate_rows`; nếu đo signal-level, hãy ghi số lần signal riêng.
- Khi rollout làm tăng WEB+CASH, phải đối chiếu **policy COD, nguồn/producer release, merchant mix, số dòng trùng, timestamp/backfill và tỷ lệ theo cohort**.
- Nếu policy không sẵn sàng, không kết luận đã kiểm tra được tổ hợp, kể cả nó rất thường gặp.
- Dữ liệu có `available_at` sau cutoff không được dùng để tính kết quả tại cutoff cũ; đánh giá lại bằng **run/snapshot mới** nếu sau đó được nạp.

**Câu 16–20:**

- 40/50 cho tỷ lệ 80% **trên tập 50 được review** nếu nhãn đáng tin, nhưng mẫu được chọn theo score cao nên không đại diện toàn tập; không tính recall nếu chưa có FN ở phần chưa cảnh báo.
- Báo cáo marketing có thể hiển thị số liệu với nhãn cảnh báo tùy risk policy; quyết toán có thể cần cách ly số liệu hoặc chặn công bố khi vi phạm policy cứng/độ chính xác chưa xác minh.
- `-ln(0)` gây score vô hạn không có cơ sở; score chưa hiệu chỉnh không phải xác suất; cohort 10 dòng khiến percentiles/tail rate rất bất ổn.
- Với biên ngưỡng, cần phân biệt `<` và `<=`, `>` và `>=`; khi `MAD=0` trả trạng thái riêng, không chia 0.
- Feedback phải có **nhãn và bằng chứng**, reviewer/owner, date và version, tách tập học/đánh giá, kiểm tra drift; không tự bỏ mọi điểm khác thường khỏi training hoặc thêm mọi alert chưa xác minh vào “normal”.

## Checklist trước khi triển khai phát hiện đa thuộc tính

- [ ] Xác định đúng **entity type/grain**, khóa, snapshot và loại giao dịch.
- [ ] Chuẩn hóa currency/amount/timezone/feature theo **policy có version**, giữ raw và lineage.
- [ ] Kiểm tra missingness, validity, uniqueness và timeliness trước khi thống kê.
- [ ] Chọn tổ hợp thuộc tính có ý nghĩa nghiệp vụ, không thêm ID duy nhất khiến mọi combo đều hiếm.
- [ ] Phân biệt tổ hợp bị **cấm theo hợp đồng** với tổ hợp **hiếm theo lịch sử**.
- [ ] Kiểm tra policy có nguồn có thẩm quyền, coverage, hiệu lực, ngoại lệ và recorded/as-of time.
- [ ] Chia cohort theo country/currency/segment/channel/time đủ cụ thể nhưng có độ hỗ trợ thống kê.
- [ ] Công bố mẫu số, `min_cohort_n`, threshold và các quy tắc fallback.
- [ ] Giữ `training_window`, `training_data_as_of`, `source_snapshot_id`, `baseline/model_version` để tránh leakage.
- [ ] Không so số tiền khác currency trực tiếp; không dùng `double` làm giá trị quyết toán cuối.
- [ ] Tách `NO_BASELINE`, `LOW_SUPPORT`, `INCOMPLETE_CONTEXT` và `REFERENCE_NOT_READY` khỏi PASS.
- [ ] Không gán xác suất thực bằng 0 khi một tổ hợp chưa từng thấy; smoothing cần domain hữu hạn/version.
- [ ] Với median/MAD, xử lý trường hợp MAD=0 và phân phối lệch/multimodal.
- [ ] Với mô hình đa biến, kiểm định covariance/nonlinearity, concept drift và khả năng giải thích.
- [ ] Đo anomaly theo **record** và theo **signal** riêng, không cộng reason counts để lấy số bản ghi.
- [ ] Kèm raw/record version, rule, cohort, score components, baseline, cutoff và evidence refs.
- [ ] Bảo vệ PII, tránh log dữ liệu nhạy cảm; không kết luận gian lận từ một điểm bất thường.
- [ ] Đặt severity/quarantine/review theo rủi ro data product, không tự sửa số tiền về median/p99.
- [ ] Giám sát alert rate theo source, producer version, cohort, business window và rollout.
- [ ] Đánh giá precision/recall bằng tập nhãn thích hợp, gồm cả mẫu không cảnh báo; chú thích selection bias.
- [ ] Không tự retrain trên dữ liệu nghi lỗi chưa có nhãn; giữ version và rollback khi thay baseline.
- [ ] Có cơ chế retry, idempotent, backfill và đánh giá lại bằng run mới, **giữ kết quả lịch sử**.
- [ ] Test parity PostgreSQL/Java cho NULL, đơn vị, ngưỡng, timezone, MAD=0 và policy mới.

## Ghi nhớ

**Bất thường từ tổ hợp nhiều thuộc tính** là dấu hiệu một bản ghi, một nhóm hoặc một khoảng thời gian **khác kỳ vọng khi xét quan hệ giữa các trường**. Từng giá trị hợp lệ không bảo đảm **bộ giá trị** phù hợp nghiệp vụ; ngược lại, một bộ hiếm không tự là lỗi. Trong **DATA_QUALITY**, nên bắt đầu bằng **grain và dữ liệu nguồn đáng tin**, kiểm tra **quy tắc cứng có thẩm quyền**, sau đó mới so với **baseline theo cohort và cutoff có phiên bản** bằng tần suất có điều kiện, quantile/MAD hay mô hình đa biến phù hợp. SQL/Java giúp phát hiện, đo điểm và lưu bằng chứng; **chủ sở hữu nghiệp vụ, đánh giá sai số, monitoring, quản trị thời gian và lịch sử xử lý** giúp phân biệt trường hợp cần sửa với biến động hợp lệ, tránh biến một cảnh báo thống kê thành một kết luận thiếu căn cứ.



