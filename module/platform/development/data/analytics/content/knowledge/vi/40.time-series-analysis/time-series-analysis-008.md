# Phát hiện structural break và thay đổi cách ghi nhận dữ liệu

## Mục tiêu học tập

Một dashboard báo “số booking xác nhận tăng hơn 55% chỉ sau một tuần triển khai phiên bản mới”. Đội sản phẩm muốn tăng ngân sách quảng bá; đội vận hành lại thấy số hợp đồng và dòng tiền không tăng tương ứng. Khi nhìn vào chuỗi thời gian, analyst có thể phát hiện **structural break** rõ ràng, nhưng câu hỏi quyết định là: **hành vi khách hàng đã thay đổi, hay cách ghi nhận dữ liệu đã thay đổi?**

Bài học thuộc chương **Phân tích chuỗi thời gian** của **DATA_ANALYTICS**. Phạm vi kỹ năng là chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng SQL/Python/R khám phá và kiểm định giả thuyết, phân tích thay đổi chế độ, kiểm tra nguồn dữ liệu và đưa ra khuyến nghị có căn cứ. Trọng tâm trực tiếp là **phát hiện structural break và thay đổi cách ghi nhận dữ liệu**, không chỉ tìm một đường thẳng dọc trên biểu đồ rồi gán nguyên nhân.

Sau bài này, người học có thể:

1. Phân biệt **structural break của quá trình thực** với **measurement break**, **population/mix break**, và sự kiện mùa vụ/khuyến mại.
2. Xác định chính xác **grain**, timezone, thời điểm sự kiện, cohort, mẫu số, trạng thái booking hợp lệ, coverage và ngày đổi instrumentation.
3. Tái tạo một ca giả định **16 tuần**: số event `booking_confirmed` trước/sau có trung bình **102 → 159/tuần** (**+55,88%**), trong khi booking hợp lệ theo nguồn đối soát là **102 → 106/tuần** (**+3,92%**).
4. Chứng minh ở ca này rằng **số event tăng thêm do ghi trùng là 424 trong tám tuần sau**, và **53 trên 57 event tăng bình quân/tuần** được giải thích bằng sai lệch measurement, không phải tăng số booking thật.
5. Khảo sát **level shift**, **slope shift**, độ biến động, cấu trúc mùa vụ, thiếu dữ liệu và tác động backfill qua biểu đồ, kiểm tra chênh, thuật toán tìm điểm gãy và kiểm định phù hợp.
6. Dùng **đối soát event → booking ID → ledger**, chỉ tiêu negative control, dual-run và kiểm tra release timeline để phân biệt tín hiệu kinh doanh với thay đổi nguồn đo.
7. Hiểu giới hạn của **CUSUM, Chow/segmented regression, change-point scan, STL, bootstrap và p-value** khi dữ liệu có trend, seasonality, autocorrelation, censoring và chọn điểm gãy sau khi nhìn dữ liệu.
8. Viết SQL PostgreSQL, Python/pandas/NumPy và R có **kiểm tra kết quả**, mô phỏng sai số và quy trình phát hiện–điều tra–sửa metric mà không bịa quan sát thực tế.
9. Lập kế hoạch sửa và **backfill metric có phiên bản**; không “chỉnh đường biểu đồ cho đẹp” hoặc silently overwrite số liệu cũ.
10. Viết báo cáo rõ **phần nào là biến động quan sát, phần nào do ghi nhận, phần nào còn chưa thể giải thích**, và đề xuất bước xác minh tiếp theo.

**Tất cả số liệu, ngày release, IDs và dữ liệu vận hành trong bài đều là giả định để học, không phải số liệu công ty hay bằng chứng một hệ thống thật đã xảy ra lỗi.** Không có `PRACTICE_CONTEXT` riêng được giao; ví dụ được dựng trọn vẹn trong tài liệu. Các quyết định về kế toán hoặc nguồn authoritative trong production phải do data owner và Finance/Product thống nhất.

## 1. Structural break là gì trong phân tích chuỗi thời gian?

### 1.1. Một chuỗi không nhất thiết có cùng cơ chế tạo dữ liệu qua mọi thời điểm

Một chuỗi thời gian là các quan sát sắp theo thời gian:

\[
y_t,\quad t=1,\ldots,T.
\]

Trong phân tích dự báo đơn giản, ta thường kỳ vọng quan hệ giữa `y_t` với quá khứ, mùa vụ, xu hướng và các biến giải thích **đủ ổn định** trong phạm vi mô hình. **Structural break** là thời điểm hoặc khoảng mà một đặc tính hoặc **tham số của cơ chế tạo quan sát** thay đổi đáng kể:

- **Level/intercept break:** mức trung bình hoặc baseline nhảy lên/xuống.
- **Slope/trend break:** tốc độ tăng/giảm theo thời gian đổi.
- **Variance break:** độ biến động hoặc tần suất outlier đổi.
- **Seasonal break:** biên độ/pha mùa vụ đổi.
- **Relationship break:** hệ số giữa mục tiêu và biến giải thích đổi, ví dụ traffic → booking.
- **Data-generating/measurement break:** quy trình thu, lọc, định nghĩa hoặc hợp nhất quan sát đổi.

**“Phát hiện một điểm gãy trong số liệu quan sát” không đồng nghĩa “phát hiện một thay đổi thật của nhu cầu thị trường”.** Cùng một biểu đồ bậc thang có thể do chính sách phí, lỗi tracking, đợt nhập dữ liệu muộn hoặc cách tính denominator.

### 1.2. Phân rã khái niệm quan sát và đại lượng kinh doanh

Đặt:

- `X_t`: đại lượng kinh doanh muốn đo, ví dụ **số booking hợp lệ duy nhất**.
- `Y_t`: số đếm sự kiện trên hệ thống tracking được dashboard sử dụng.
- `m_t`: **hệ số ghi nhận** tùy thời điểm; có thể gồm lặp sự kiện, loss, sampling.
- `e_t`: nhiễu/điều chỉnh không biểu diễn bởi hệ số nhân.

Mô hình diễn giải giản lược:

\[
\boxed{Y_t=m_tX_t+e_t}.
\]

Nếu `X_t` ổn định nhưng `m_t` nhảy từ 1 lên 1,5, dashboard raw có thể nhảy **50%** dù booking thực không đổi. Nếu cả `X_t` và `m_t` cùng đổi, observed break có thể là tổng hợp của **hai cơ chế**.

Đây là **mô hình tư duy**, không phải công thức luôn đúng trong production. Một thay đổi taxonomy, join, filter, currency, timestamp attribution hoặc delayed ingestion có thể tạo sai lệch cộng, phi tuyến hoặc phụ thuộc nhóm. **Không tự sửa mọi dữ liệu bằng cách chia cho một hệ số cố định.**

### 1.3. Bốn nguồn tạo “điểm gãy” thường gặp

| Nguồn | Ví dụ | Cần xác minh |
|---|---|---|
| **Thực tế vận hành** | Thêm nhân lực khiến thời gian chờ giảm, chiến dịch khiến booking tăng | Cohort, control group, capacity, đối thủ, mùa vụ và quality metrics |
| **Ghi nhận/tracking** | App gửi `booking_confirmed` hai lần cho một booking, đổi event name | Event lineage, `event_id`, `booking_id`, release, retry/webhook |
| **Định nghĩa metric** | Trước chỉ đếm đơn đã thanh toán, sau đếm cả đơn mới tạo | Metric contract, status mapping, denominator, policy_version |
| **Độ phủ/độ trễ dữ liệu** | Backfill 14 ngày, tạm mất log iOS, ingest delay | `event_at`, `ingested_at`, watermarks, lateness, missing segments |

Tất cả đều có thể làm **mean, P95, variance hoặc forecast error** đổi. Analyst cần trả lời lần lượt **có break? ở đâu? trong chỉ tiêu nào? vì sao? tác động tới quyết định nào?**

### 1.4. Structural break, anomaly và seasonality khác nhau

**Anomaly** là một hoặc vài điểm bất thường so với kỳ vọng. **Structural break** thường là thay đổi kéo dài hoặc thay đổi chế độ trong một quãng sau đó. **Seasonality** là mẫu lặp theo lịch (ngày trong tuần, mùa du lịch, kỳ nghỉ), không nhất thiết là break.

Ví dụ:

- Một ngày payment service downtime → **outlier/event shock**, có thể phục hồi hôm sau.
- Từ tuần 9 một event luôn bị log 1,5 lần → **measurement level shift kéo dài**.
- Số booking tăng vào mọi cuối tuần → **weekly seasonality**, không gọi structural break mỗi thứ Bảy.
- Chính sách mới tăng phí từ tuần 9 nhưng chỉ làm churn tăng sau bốn tuần → **thay đổi có độ trễ**, cần thiết kế thích hợp hơn một level-shift tức thời.

**Một phương pháp change point có thể gắn nhầm holiday spike thành break** nếu mô hình không mô tả ngày lễ và seasonality.

### 1.5. Biểu diễn break bằng hồi quy phân đoạn

Với thời điểm giả định `\tau`, một mô hình interrupted time series cơ bản:

\[
\boxed{
y_t=\beta_0+\beta_1t+\beta_2I(t\ge\tau)
+\beta_3(t-\tau)I(t\ge\tau)+\varepsilon_t.
}
\]

Ý nghĩa:

- `\beta_0`: mức gốc tại quy ước `t=0`.
- `\beta_1`: slope trước điểm gãy.
- `\beta_2`: **level shift tại break**, sau khi trừ trend mô hình.
- `\beta_3`: thay đổi slope sau break.
- `\varepsilon_t`: residual, có thể tự tương quan và không phân phối chuẩn.

**Hệ số `\beta_2` không tự là causal effect** nếu tại `\tau` có đồng thời migration tracking, chiến dịch, thay đổi sản phẩm, ngày lễ hoặc đổi mẫu số. Nếu `y_t` là event count bị ghi trùng, mô hình có thể ước lượng một **break tracking rất “significant”** nhưng điều đó không chứng minh booking thật tăng.

## 2. Chốt data contract trước khi phát hiện break

### 2.1. Đặt đúng câu hỏi và grain

Câu hỏi của ca minh họa:

> “Từ tuần 9, **số booking hợp lệ duy nhất theo thời điểm booking được xác nhận** có tăng bất thường không, hay chỉ **số dòng `booking_confirmed` trong event log** tăng vì thay đổi tracking?”

Định nghĩa cần giữ:

| Trường/đặc tính | Quy ước trong ca |
|---|---|
| **Đơn vị thời gian** | Tuần `[Monday 00:00, next Monday 00:00)` |
| **Múi giờ nghiệp vụ** | `Asia/Ho_Chi_Minh`, UTC+07 |
| **Tuần đầu** | W01 bắt đầu **06/07/2026** |
| **Điểm thay đổi instrumentation** | W09 bắt đầu **31/08/2026 00:00+07** |
| **Tuần cuối** | W16 bắt đầu **19/10/2026** |
| **Target business metric** | `COUNT(DISTINCT canonical_booking_id)` hợp lệ theo nguồn ledger tại cùng as-of |
| **Metric tracking raw** | `COUNT(*)` của event `booking_confirmed` |
| **Event timestamps** | `occurred_at` để gán tuần, `ingested_at` để QA độ trễ |
| **Reconciliation key** | `tenant_id, canonical_booking_id` và hiệu lực status |
| **Snapshot** | Cùng chính sách maturity/as-of cho cả 16 tuần |
| **Event release** | Giả định producer bổ sung webhook ở W09 |

Đối với sản phẩm thực, **`COUNT(DISTINCT booking_id)` trong event log không mặc nhiên là ground truth**: cần xác minh hủy/hoàn tiền, identity merge, events thiếu hoặc duplicate booking IDs. Ở ca toy ta **chủ động quy định** ledger hợp lệ và unique IDs khớp để phân rã sai lệch được kiểm tra trọn vẹn.

### 2.2. Ba loại thời gian đặc biệt quan trọng

- **`occurred_at`:** sự kiện/booking xảy ra theo nguồn.
- **`ingested_at`:** warehouse nhận dòng sự kiện.
- **`as_of_at`:** mốc báo cáo và phiên bản ledger/metric sử dụng.

Nếu dữ liệu ngày 30/08 được backfill vào 01/09, `ingested_at` thuộc sau migration nhưng `occurred_at` thuộc trước migration. **Không dùng một timestamp cho mọi câu hỏi** hoặc tạo break giả tại ngày dữ liệu được ingest lại.

Ví dụ:

```text
booking_id   occurred_at (+07)       ingested_at (+07)
B-001        2026-08-30 22:00        2026-09-01 01:00
B-002        2026-08-31 02:00        2026-08-31 02:01
```

Với cohort theo booking event time, `B-001` thuộc **W08**, `B-002` thuộc **W09**. Nếu nhóm theo ingestion week, cả hai có thể bị gán W09 và làm biến động quanh ngày migration.

### 2.3. Khóa denominator và event semantics

Một event name không phải lúc nào cũng định danh một kết quả kinh doanh:

- `booking_created`: một draft, chưa chắc hợp lệ.
- `booking_confirmed`: tracking event, có thể retry hoặc client/server cùng gửi.
- `booking_paid`: payment state, có thể nhiều payment attempts cho một booking.
- `booking_valid`: định nghĩa canonical sau status reconciliation.

**Không so raw event count của `booking_confirmed` trước migration với canonical valid-booking count sau migration rồi gọi là tăng trưởng cùng metric.**

Nếu hợp đồng phân tích định nghĩa booking “valid” là `status='CONFIRMED'` tại as-of cụ thể, phải giữ đúng định nghĩa ấy qua toàn chuỗi. Việc đổi sang “created and not canceled” là **metric definition break**, không tự là thay đổi hành vi khách.

### 2.4. Một workflow phát hiện thay đổi phải bảo toàn data lineage

```mermaid
flowchart TD
    A["Business question: bookings tăng thật?"] --> B["Khóa metric, grain, timezone, as-of"]
    B --> C["Chuỗi event count và canonical booking ledger"]
    C --> D["QA: duplicates, missing IDs, lag, schema, event time"]
    D --> E["Plot raw/unique/ledger, ratio và coverage"]
    E --> F["Đánh dấu release W09; kiểm tra break đã biết"]
    F --> G["Scan candidate breaks, trend/seasonality và residual"]
    G --> H{"Break ở raw nhưng có ở ledger?"}
    H -->|Chỉ raw| I["Điều tra tracking/definition change"]
    H -->|Cả hai| J["Điều tra demand/process/mix và các measurement issues"]
    I --> K["Version metric, dedup/backfill, dual-run"]
    J --> L["Thiết kế kiểm tra causality/forecast phù hợp"]
    K --> M["Report raw/corrected, uncertainty, guardrails"]
    L --> M
```

**Không dừng ở bước phát hiện một break bằng thuật toán**. Dữ liệu chuẩn hóa và bằng chứng đối soát quyết định có được gọi là tăng trưởng thật hay không.

## 3. Bộ số liệu 16 tuần: booking thực và sự kiện raw

### 3.1. Giả định tạo dữ liệu

Để cô lập lỗi instrumentation mà vẫn có chút biến động kinh doanh:

1. Trong **W01–W08**, mỗi booking hợp lệ sinh **đúng một** `booking_confirmed` event.
2. Từ **W09**, producer của đối tác bắt đầu gửi thêm một event cho **một nửa số booking ID**, làm **50% booking bị log hai lần**; nửa còn lại vẫn một lần.
3. `canonical_booking_id` trong bản ghi vẫn đầy đủ và nhất quán; một lượt log trùng có **event ID riêng**, nên `COUNT(DISTINCT event_id)` không xử lý được lỗi.
4. Ledger canonical được giả định là nguồn authoritative, đã có **cùng tình trạng status/as-of**, không mất bản ghi.
5. Số booking hợp lệ thực sự ở W09–W16 cao hơn **4 booking/tuần** so với các vị trí tương ứng W01–W08. Phần +4 này chỉ là **biến động quan sát trong ca toy**, không được gán cho release.
6. Không có ngày thiếu, refund backfill, holiday factor hoặc currency conversion trong bảng nhỏ; thực tế phải kiểm tra chúng riêng.

**Quan trọng về ngôn ngữ “50% duplicate”:** đây là **50% số booking ID có thêm một event**, tương đương số event trùng là **50% số booking**, nhưng event trùng chỉ chiếm **1/3 tổng số dòng event** ở hậu kỳ (`0,5X/1,5X=1/3`). Không gọi “50% dòng post là duplicate”.

### 3.2. Bảng dữ liệu tuần có thể kiểm toán

Đơn vị của ba cột count là **booking hoặc dòng event mỗi tuần**, không phải doanh thu VND.

| Tuần | Tuần bắt đầu (+07) | Ledger booking hợp lệ `X_t` | Raw `booking_confirmed` `Y_t` | Dòng event thừa `Y_t−X_t` | Ratio `Y_t/X_t` |
|---|---|---:|---:|---:|---:|
| **W01** | 06/07/2026 | **100** | **100** | **0** | **1,00** |
| **W02** | 13/07/2026 | **104** | **104** | **0** | **1,00** |
| **W03** | 20/07/2026 | **98** | **98** | **0** | **1,00** |
| **W04** | 27/07/2026 | **102** | **102** | **0** | **1,00** |
| **W05** | 03/08/2026 | **106** | **106** | **0** | **1,00** |
| **W06** | 10/08/2026 | **100** | **100** | **0** | **1,00** |
| **W07** | 17/08/2026 | **104** | **104** | **0** | **1,00** |
| **W08** | 24/08/2026 | **102** | **102** | **0** | **1,00** |
| **W09** | 31/08/2026 | **104** | **156** | **52** | **1,50** |
| **W10** | 07/09/2026 | **108** | **162** | **54** | **1,50** |
| **W11** | 14/09/2026 | **102** | **153** | **51** | **1,50** |
| **W12** | 21/09/2026 | **106** | **159** | **53** | **1,50** |
| **W13** | 28/09/2026 | **110** | **165** | **55** | **1,50** |
| **W14** | 05/10/2026 | **104** | **156** | **52** | **1,50** |
| **W15** | 12/10/2026 | **108** | **162** | **54** | **1,50** |
| **W16** | 19/10/2026 | **106** | **159** | **53** | **1,50** |

**W09 là tuần đầu áp instrumentation mới.** Việc W09 bắt đầu 31/08 không có nghĩa toàn bộ tháng 8 bị đo sai; phải cắt theo **event-time intervals** khi báo cáo tháng.

### 3.3. Tính trung bình trước và sau

Trước migration, tám tuần W01–W08:

\[
\sum_{t=1}^{8} X_t
=100+104+98+102+106+100+104+102
=\boxed{816}.
\]

Vì raw event khớp ledger:

\[
\sum_{t=1}^{8}Y_t=816,
\qquad
\bar X_{\mathrm{pre}}=\bar Y_{\mathrm{pre}}
=816/8=\boxed{102}.
\]

Sau migration W09–W16, ledger:

\[
\sum_{t=9}^{16}X_t
=104+108+102+106+110+104+108+106
=\boxed{848},
\]

\[
\bar X_{\mathrm{post}}
=848/8=\boxed{106}.
\]

Raw tracking hậu kỳ:

\[
\sum_{t=9}^{16}Y_t
=156+162+153+159+165+156+162+159
=\boxed{1.272},
\]

\[
\bar Y_{\mathrm{post}}
=1.272/8=\boxed{159}.
\]

**Quan sát “raw booking events tăng”:**

\[
\Delta \bar Y=159-102=\boxed{57\text{ events/tuần}},
\]

\[
\frac{159-102}{102}
\approx\boxed{+55{,}88\%}.
\]

**Booking hợp lệ canonical thay đổi:**

\[
\Delta \bar X=106-102=\boxed{4\text{ bookings/tuần}},
\]

\[
\frac{106-102}{102}
\approx\boxed{+3{,}92\%}.
\]

**Không cộng +55,88% với +3,92%**: đó là tăng trưởng hai phép đo khác nhau trên cùng các kỳ.

### 3.4. Đối soát phần event thừa

Trong W09–W16, số dòng event thừa so với unique booking:

\[
\begin{aligned}
D_{\mathrm{post}}
&=\sum_{t=9}^{16}(Y_t-X_t)\\
&=1.272-848\\
&=\boxed{424\text{ dòng event}}.
\end{aligned}
\]

Theo mỗi tuần bình quân:

\[
\bar D_{\mathrm{post}}
=424/8=\boxed{53\text{ events/tuần}}.
\]

Tổng biến động raw giữa hai giai đoạn tám tuần:

\[
1.272-816=\boxed{456\text{ events}}.
\]

Tổng biến động ledger:

\[
848-816=\boxed{32\text{ bookings}}.
\]

Phân rã số học rõ ràng:

\[
\boxed{456=32+424},
\]

hay theo tuần:

\[
\boxed{57=4+53}.
\]

Với các **giả định nguồn chính xác của ca toy**, khoảng:

\[
\frac{424}{456}\times100\%
=\boxed{92{,}98\%}
\]

phần **tăng tuyệt đối của event count qua hai giai đoạn** là **số dòng ghi nhận thừa theo ledger**, còn:

\[
\frac{32}{456}\times100\%
\approx\boxed{7{,}02\%}
\]

là phần chênh do **số booking hợp lệ quan sát được**.

**Không diễn giải “tracking gây ra 92,98% mức tăng của thị trường”**. Đây là **phân rã chênh lệch của số đếm raw**, không phải causal contribution đối với nhu cầu. Nếu một kỳ gốc có mức tăng âm hoặc các định nghĩa nguồn khác nhau, tỷ trọng này có thể không ổn định hoặc không có nghĩa.

### 3.5. Hệ số đo lường và duplicate rate

Ở W01–W08:

\[
\frac{\sum Y_t}{\sum X_t}
=\frac{816}{816}=\boxed{1}.
\]

Ở W09–W16:

\[
\frac{\sum Y_t}{\sum X_t}
=\frac{1.272}{848}=\boxed{1{,}5}.
\]

Với toy, mỗi booking hậu kỳ có **trung bình 1,5 event**. Nhưng:

- **Overcount rate so với unique bookings:** `424/848=50\%`.
- **Phần trăm raw event rows là extra:** `424/1.272≈33,33\%`.
- **Phần trăm booking IDs có event count=2:** `424/848=50\%`.

**Ba mẫu số khác nhau**. Khi xây dashboard data quality, ghi rõ metric `extra_events_per_unique`, `extra_event_share_of_raw` hay `duplicated_booking_id_rate`.

### 3.6. Chênh lệch tại đúng tuần W09

Nếu chỉ nhìn hai tuần liền nhau:

\[
Y_{\mathrm{W08}}=102,
\quad
Y_{\mathrm{W09}}=156,
\]

\[
156-102=\boxed{+54\text{ events}},
\]

trong khi:

\[
X_{\mathrm{W08}}=102,
\quad
X_{\mathrm{W09}}=104,
\]

\[
104-102=\boxed{+2\text{ bookings}}.
\]

Trong W09, riêng sự kiện ghi trùng có **52 dòng extra**:

\[
54=2+52.
\]

**Một cú nhảy tuần liền nhau không đại diện cho toàn bộ giai đoạn**, vì có noise/seasonality. Cần xem cả tỷ số theo tuần, đối soát ở cấp booking và xu hướng đủ dài.

## 4. Kiểm tra dấu hiệu measurement break trước khi dùng mô hình thống kê

### 4.1. Đồ thị nên hiển thị nhiều hơn một đường

Trong cùng biểu đồ theo 16 tuần, vẽ:

1. **Raw events `Y_t`**.
2. **Unique valid bookings `X_t`**.
3. **Event-to-ledger ratio `Y_t/X_t`**, tốt nhất thành panel riêng.
4. Vạch release **W09 — 31/08/2026**.
5. Gắn cờ nguồn/dữ liệu chưa mature nếu có.

Ở toy, `Y_t` có cú nhảy mức rõ, `X_t` chỉ nhích nhẹ; còn `Y_t/X_t` đổi **chính xác 1 → 1,5 từ W09**. Đây là bằng chứng **mạnh về sự thay đổi phép đo trong dữ liệu giả định**, nhất là khi khớp với release timeline.

### 4.2. Bộ câu hỏi đối soát

| Câu hỏi | Đáp án toy | Hàm ý |
|---|---|---|
| Một canonical booking có mấy event? | Trước 1, sau trung bình 1,5 | Có thêm event sau migration |
| `COUNT(DISTINCT booking_id)` có tăng tương ứng raw? | Không, chỉ 102→106 bình quân | Raw không là booking duy nhất |
| Ledger canonical có nhảy giống raw? | Không, +3,92% so với raw +55,88% | Nguồn đo khác nhau |
| Release instrumentation diễn ra khi nào? | W09, **31/08** | Có mốc giải thích về thay đổi nguồn |
| Event-to-ledger ratio có thay đổi tại mốc ấy? | **1→1,5** | Tín hiệu measurement break |
| Duplicate event có `event_id` riêng không? | Có | Dedup theo event ID **không đủ** |
| `booking_id` và status có bị đổi định nghĩa? | Không, theo giả định | Có thể dedup theo canonical booking ID ở toy |
| Có lỗi missing ingestion/late backfill? | Không, theo giả định | Giúp cô lập lỗi log trùng |

**Trong production cần thực sự xác minh từng dòng**; không dùng một bảng giả định để kết luận doanh nghiệp đã có lỗi tracking.

### 4.3. Trình tự điều tra lineage thực tế

1. Tìm **release window** và schema event versions (client/server/webhook).
2. Đối chiếu các bản ghi với cùng `tenant_id,booking_id` và status transition.
3. Xác định **nguyên nhân tạo log trùng**: retry, idempotency, producer mới, replay, ETL/CDC merge hay JOIN fan-out.
4. Kiểm tra số **booking IDs thiếu hoặc không map được ledger**, tránh chỉ nhìn duplicate rate.
5. So `event_at` với `ingested_at` và watermark, đặc biệt các dữ liệu được backfill.
6. Đối chiếu với **nguồn có cơ chế ghi nhận độc lập**: booking ledger, settled payment, contract fulfillment, nếu metric semantics phù hợp.
7. Xem break có tồn tại **trong cả mọi nguồn và mọi phân khúc** hay chỉ trong một producer/app version.
8. Lưu bằng chứng bằng **các số tổng, sample IDs đã ẩn danh, metric version và snapshot timestamps**.

**Một event ratio thay đổi sau release là dấu hiệu, chưa phải bằng chứng đủ nếu canonical ledger cũng đang bị lỗi.** Phải xác minh nguồn authoritative và coverage.

## 5. Phát hiện điểm gãy với một mốc đã biết

### 5.1. Mốc ngoại sinh do lịch phát hành là thông tin mạnh

Trong toy, release producer bắt đầu đúng:

\[
\tau=\text{W09 (31/08/2026 00:00+07)}.
\]

Ta **không cần thử hàng chục điểm cắt rồi chọn điểm thuận lợi nhất để so pre/post** khi timeline release đã được chứng minh. Cần dùng mốc `\tau` như một giả thuyết investigation, nhưng vẫn kiểm tra liệu chuỗi có break **trước/sau ở thời điểm khác** và liệu có đồng thời campaign/holiday/backfill không.

Một kiểm tra mô tả level:

\[
\boxed{
\widehat\Delta_\tau
=\bar y_{\mathrm{post}}-\bar y_{\mathrm{pre}}
}.
\]

Với raw:

\[
\widehat\Delta_{\tau,\mathrm{raw}}
=159-102=\boxed{57\text{ events/tuần}}.
\]

Với ledger:

\[
\widehat\Delta_{\tau,\mathrm{ledger}}
=106-102=\boxed{4\text{ bookings/tuần}}.
\]

Với chuỗi **ratio event/ledger**:

\[
\widehat\Delta_{\tau,\mathrm{ratio}}
=1{,}5-1{,}0=\boxed{0{,}5}.
\]

**Đây là chênh trung bình có điều kiện theo kỳ đã định nghĩa, không tự là hệ số nhân quả.** Nếu có weekly trend hoặc mùa vụ, `\widehat\Delta_\tau` chứa cả các yếu tố ấy. Trong toy, 16 tuần chỉ đủ để **minh họa**, không đánh giá mọi pattern dài hạn.

### 5.2. Ratio là một biến chẩn đoán trực tiếp

Định nghĩa:

\[
\operatorname{LoggingRatio}_t
=\frac{Y_t}{X_t},\quad X_t>0.
\]

Trong 16 tuần:

\[
\operatorname{LoggingRatio}_t=
\begin{cases}
1,&t=1,\ldots,8,\\
1{,}5,&t=9,\ldots,16.
\end{cases}
\]

Hàm khác biệt log:

\[
Z_t=\log Y_t-\log X_t
=\log(Y_t/X_t)
\]

cho **0 trước** và **`\log 1{,}5≈0{,}405465` sau**. Nếu `Y_t/X_t` tăng trong khi ledger business metric không tăng tương ứng, nên điều tra **measurement system trước khi điều chỉnh forecast**.

**Giới hạn:** Nếu `X_t=0`, ratio và log ratio **không xác định**, không thay số 0 bằng 1 mà không có lý do. Nếu ledger bị chậm hoặc event thiếu coverage, ratio đo cả nhiều loại sai lệch; không suy một cách máy móc là duplicate.

### 5.3. Interrupted time series không phải cứ có `post` là xong

Mô hình theo phần 1.5:

\[
y_t=\beta_0+\beta_1t+\beta_2 post_t
+\beta_3 time\_after_t+\varepsilon_t,
\]

\[
post_t=I(t\ge9),\quad
time\_after_t=(t-9)I(t\ge9).
\]

Chạy riêng trên `Y_t`, `X_t` và `Z_t` có thể cho các thông điệp khác nhau. Nếu cả **observed level** và **ratio** đổi ở W09 nhưng canonical ledger tăng rất nhẹ, dữ liệu gợi ý **measurement break**.

**Không lấy `\beta_2` của mô hình `Y_t` và gọi là “lượt đặt thuê tăng do product release”.** Break tại thời gian phát hành có thể là **artifact của release instrumentation**.

### 5.4. Tự tương quan làm standard errors dễ sai

Chuỗi hàng tuần có thể có:

- **Autocorrelation:** tuần cao thường kéo theo tuần cao.
- **Heteroskedasticity:** độ biến động tăng khi traffic tăng.
- **Seasonality:** các tuần lễ/khuyến mại có nhịp lặp.
- **Common shocks:** thay đổi chính sách, giờ hoạt động hoặc supply.

OLS có thể ước lượng trend/step nhưng **standard error thông thường** có thể sai. Cần kiểm tra residual, cân nhắc **HAC/Newey–West**, GLS, ARIMA with intervention hoặc block bootstrap nếu mẫu và thiết kế cho phép. Với **chỉ 16 điểm tuần**, không nên xem CI “rất hẹp” như bằng chứng chắc chắn chỉ vì mô hình được fitted.

### 5.5. So level shift với trend shift

Hai mô hình đơn giản có ý nghĩa khác nhau:

**Level only:**

\[
y_t=\alpha+\delta I(t\ge\tau)+\varepsilon_t.
\]

**Level + slope:**

\[
y_t=\alpha+\beta t+\delta I(t\ge\tau)
+\gamma(t-\tau)I(t\ge\tau)+\varepsilon_t.
\]

Một level shift cố định là một bậc thang. Slope shift là xu hướng đổi độ dốc. Migration event log ở toy sinh **tỷ số ghi nhận đổi từ 1 sang 1,5**, nhưng bản thân raw level tăng còn chịu mức booking thực. Khi mô hình linear không mô tả đúng **multiplicative change**, có thể xuất hiện slope/intercept ước lượng không trực quan.

**Không đặt slope=0 vì đồ thị có vẻ ngang** mà không kiểm tra dữ liệu/mùa vụ. Mô hình ở đây minh họa chứ không xác định causal process.

## 6. Phát hiện điểm gãy khi chưa biết ngày

### 6.1. Search một split tối thiểu hóa tổng sai số

Với candidate split `k`, phân nhóm **`1,\ldots,k`** và **`k+1,\ldots,T`**:

\[
\operatorname{SSE}(k)
=\sum_{t=1}^{k}(y_t-\bar y_{1:k})^2
+\sum_{t=k+1}^{T}(y_t-\bar y_{k+1:T})^2.
\]

Chọn:

\[
\widehat k
=\arg\min_{k\in \mathcal K}\operatorname{SSE}(k),
\]

với `\mathcal K` không gồm các split có **ít hơn số điểm tối thiểu** ở một phía. Quy ước `k=8` nghĩa W01–W08 là pre, W09–W16 là post.

**Đây là change-point scan của hai đoạn có mean hằng**, không giải quyết seasonality, trend, outlier, số break tối ưu hay tính hợp lệ của kiểm định thống kê.

### 6.2. Tính SSE của toy tại đúng k=8

Trước migration, raw và ledger có tám điểm quanh mean **102**:

\[
[100,104,98,102,106,100,104,102].
\]

Các residual quanh mean `102`:

\[
[-2,2,-4,0,4,-2,2,0].
\]

Tổng bình phương:

\[
4+4+16+0+16+4+4+0
=\boxed{48}.
\]

Sau migration, raw quanh mean `159` có residual:

\[
[-3,3,-6,0,6,-3,3,0].
\]

Tổng bình phương:

\[
9+9+36+0+36+9+9+0
=\boxed{108}.
\]

Do đó:

\[
\boxed{
\operatorname{SSE}_{\mathrm{raw}}(8)=48+108=156.
}
\]

Nếu ép **một mean duy nhất** trên 16 tuần raw:

\[
\bar Y_{\mathrm{all}}
=\frac{816+1.272}{16}
=\boxed{130{,}5}.
\]

SSE không break:

\[
\begin{aligned}
\operatorname{SSE}_{\mathrm{raw,one\ mean}}
&=156
+8(102-130{,}5)^2\\
&\quad+8(159-130{,}5)^2\\
&=156+12.996\\
&=\boxed{13.152}.
\end{aligned}
\]

Mô hình hai mean tại k=8 giảm SSE:

\[
\boxed{13.152-156=12.996}.
\]

Phần giảm tương đối:

\[
\frac{12.996}{13.152}\times100\%
\approx\boxed{98{,}81\%}.
\]

**Một fit tốt như vậy chỉ chứng minh hai mean mô tả raw data tốt hơn một mean.** Nó **không phân biệt** xem gãy là do thị trường hay log trùng; chính **đối soát nguồn** mới giải quyết nguyên nhân trong toy.

### 6.3. Lặp lại SSE trên canonical ledger

Trước ledger:

\[
\bar X_{\mathrm{pre}}=102,\quad SSE_{\mathrm{pre}}=48.
\]

Sau ledger có tám điểm:

\[
[104,108,102,106,110,104,108,106],
\]

mean **106**, residual cũng:

\[
[-2,2,-4,0,4,-2,2,0],
\]

nên `SSE_{\mathrm{post}}=48`.

\[
\boxed{
SSE_{\mathrm{ledger}}(8)=96.
}
\]

Toàn bộ ledger có mean:

\[
\bar X_{\mathrm{all}}
=\frac{816+848}{16}
=\boxed{104}.
\]

SSE một mean:

\[
96+8(102-104)^2+8(106-104)^2
=96+32+32
=\boxed{160}.
\]

Giảm SSE ở k=8:

\[
\boxed{160-96=64},
\]

tương đương **40% SSE một mean**. Đây là thay đổi **nhỏ về quy mô tuyệt đối** (4 booking/tuần) so với raw (57 events/tuần). Tuy nhiên, **“64 SSE” là một đơn vị bình phương**, không thể so thẳng với “12.996 SSE” để suy xác suất causal. Hai series còn khác scale/phương sai.

**Bài cố ý để ledger vẫn có mức trung bình cao hơn 4 booking ở hậu kỳ**. Không kết luận “không có bất kỳ biến động kinh doanh nào”; kết luận có cơ sở là **phần lớn cú nhảy raw không phản ánh tăng booking hợp lệ**. Muốn giải thích 4 booking/tuần vẫn cần kiểm tra seasonality/marketing/supply và bất định.

### 6.4. Tại sao không lấy p-value sau khi tự chọn break?

Nếu người phân tích thử **k=4,5,…,12** rồi chỉ báo split có p-value thấp nhất:

- Đây là **multiple testing/model selection**.
- p-value của một phép kiểm định với **k cố định trước** không còn được diễn giải nguyên vẹn khi `k` được chọn dựa trên chính dữ liệu.
- Nếu chuỗi tự tương quan, các giả định độc lập của kiểm định hai mẫu càng sai.
- Nếu series có trend hay holiday spike, scan hai mean có thể chọn break sai ý nghĩa.

Các hướng phù hợp:

- Nếu **ngày migration đã biết**, khai báo trước và kiểm tra release timeline, dùng regression phù hợp với autocorrelation và các covariates liên quan.
- Nếu **ngày chưa biết**, dùng thuật toán change-point có penalty/chính sách tối thiểu độ dài đoạn và cơ chế hiệu chỉnh suy luận sau lựa chọn.
- Nếu **nhiều break**, cân nhắc binary segmentation, dynamic programming/PELT hoặc mô hình multiple-break, kèm kiểm tra độ bền và domain evidence.
- Với time series, dùng **time-aware/block bootstrap** khi phù hợp thay vì tráo ngẫu nhiên các tuần như dữ liệu i.i.d.

**Không mô tả thuật toán quét điểm gãy là “thử nghiệm A/B”**. Nó chỉ tìm vị trí mà một mô hình phân đoạn phù hợp hơn.

### 6.5. Outlier, mất dữ liệu và seasonality có thể tạo split giả

Một điểm 0 do ingest outage, một mức 250 do replay tất cả event cũ hoặc một holiday tuần dài đều có thể khiến scan chọn split ở gần đó, nhất là với **16 tuần**. Cần đối chiếu:

- Số nguồn/thiết bị gửi event mỗi tuần.
- Số bản ghi thiếu `booking_id`.
- Tỷ lệ event nhận trễ.
- Thay đổi weekday/holiday mix.
- Biểu đồ của **metric độc lập**.
- Tỷ lệ case có status hợp lệ và dữ liệu ledger mature.

Nếu những biến này đồng thời đổi mạnh, **đừng vội fit trend forecast lên raw series**.

## 7. Các loại measurement break cần nhận biết

### 7.1. Ghi trùng do client/server/webhook

Toy có:

- Một event gốc cho mọi booking.
- Thêm một event thứ hai cho một nửa `booking_id` từ W09.
- Hai event có `event_id` khác nhau, cùng `booking_id`.

**Dedup theo `event_id` không giúp** nếu cả hai event ID khác nhau. Cần chọn canonical business key, kiểm tra retry semantics, hợp lệ trạng thái và policy event hierarchy. Nếu `booking_id` có thể thay theo client/server, cần mapping identity trước khi dedup.

### 7.2. Đổi event name hoặc schema

Trước release:

```text
event_name = booking_confirmed
booking_id = 123
status = paid_confirmed
```

Sau release:

```text
event_name = order_finalized
reservation_id = 123
stage = confirmation_completed
```

Nếu pipeline vẫn chỉ lọc `event_name='booking_confirmed'`, count giảm về 0 dù booking thực không đổi. Nếu pipeline lấy cả tên cũ/mới khi chúng cùng được phát trong giai đoạn dual-run, count lại có thể **gấp đôi**. **Cần contract event-version và mapping một trạng thái kinh doanh sang một business fact**.

### 7.3. Đổi định nghĩa trạng thái hợp lệ

Giả sử trước chỉ tính `status='PAID'`; sau dùng `status IN ('PAID','PENDING_PAYMENT')`. Count tăng nhưng mẫu số/định nghĩa không còn giống.

Giải pháp:

- Chọn `metric_version` và văn bản định nghĩa.
- Xây lại chuỗi lịch sử **trên một định nghĩa chung** nếu đủ raw/source data.
- Nếu không thể backfill, tách series và đánh dấu **non-comparable period**; không nối hai đoạn bằng một đường rồi báo tốc độ tăng tổng hợp.

### 7.4. Event time vs ingestion time

Một batch retry đưa về 1.000 sự kiện cũ trong tuần W09. Nếu biểu đồ gộp theo `ingested_at`, W09 tăng dù các booking thuộc nhiều tuần trước. Cần định nghĩa:

- **Business event series:** group theo `occurred_at` hoặc thời điểm hiệu lực do owner công nhận.
- **Ingestion health series:** group theo `ingested_at` để theo dõi độ trễ.
- **Freshness/lag:** `ingested_at−occurred_at`; kiểm tra phân vị lag và watermark.

**Không dùng ingestion series để kết luận hành vi tuần đó tăng.** Cũng không backfill vô hạn nếu reporting contract chỉ cho restatement trong một cửa sổ cố định mà chưa được duyệt.

### 7.5. Thay đổi identity, sampling, coverage

Các tình huống ngược với log trùng:

- Consent policy khiến tracking iOS mất 20% events.
- Sampling 1:10 được bật nhưng pipeline quên nhân trọng số (hoặc nhân trọng số sai).
- `booking_id` chỉ xuất hiện ở backend, còn client event thiếu key.
- Một khu vực/đối tác không còn gửi events.
- Tên sản phẩm bị đổi taxonomy và hàng loạt booking bị loại khỏi filter.

**Nếu tracking count giảm 20% nhưng ledger không đổi, đó có thể là measurement loss**, không tự là sụt nhu cầu. Ngược lại, nếu ledger cũng giảm, vẫn cần kiểm tra **ledger coverage**, không lấy một hệ thống khác cùng lỗi làm bằng chứng độc lập.

### 7.6. Biến động mẫu số là measurement break dạng tỷ lệ

Với funnel conversion:

\[
\operatorname{CVR}_t
=\frac{\operatorname{valid\_bookings}_t}
{\operatorname{eligible\_visitors}_t}.
\]

Nếu visitor denominator sau release **bị loại bot tốt hơn**, CVR có thể tăng dù số booking không đổi. Nếu chỉ nhìn CVR:

- numerator không đổi,
- denominator giảm,
- tỷ lệ tăng.

Đây là **definition/denominator break**, không đủ chứng minh sản phẩm chuyển đổi tốt hơn. Phải báo cả **numerator, denominator, coverage, bot policy và event lineage**.

### 7.7. Thay đổi timezone, lịch hoặc hạt thời gian

Một report dùng ISO week Monday trong `Asia/Ho_Chi_Minh`, report khác dùng Sunday UTC. Tổng ngày sát ranh giới sẽ chuyển tuần.

Các câu hỏi bắt buộc:

- Tuần bắt đầu Monday hay Sunday?
- Chốt ngày theo UTC hay timezone người dùng/thị trường?
- Có daylight saving time ở quốc gia đang phân tích?
- Có phải `created_at`, `confirmed_at` hoặc `paid_at` là event time?
- Dữ liệu tuần hiện tại đã hoàn chỉnh hay mới đến thứ Tư?

**Một tuần chưa đủ 7 ngày không so ngang với tuần hoàn chỉnh.** Nên loại tuần chưa hoàn chỉnh khỏi so level hoặc normalize exposure theo một phương pháp được chốt trước.

## 8. SQL PostgreSQL: tái tạo 16 tuần và đối soát ở cấp booking ID

### 8.1. Nguyên tắc mã thực hành

Các truy vấn dưới chỉ tạo **TEMP VIEW** trong một phiên PostgreSQL và sinh dữ liệu giả định; **không truy cập bảng production**. Chạy các mục **8.2 → 8.3 → 8.4 → 8.5** trong cùng một session. Nếu mở session mới, phải tạo lại các view trước khi chạy truy vấn tham chiếu.

Một đặc điểm quan trọng: để mô phỏng đúng nguyên nhân, ta sinh **một dòng trên mỗi booking hợp lệ**, sau đó sinh **một event gốc cho từng booking** và **một event bổ sung cho nửa số booking sau W09**. Khi đó:

- `COUNT(*)` trên event rows là raw.
- `COUNT(DISTINCT booking_id)` trên events là unique observed bookings.
- `COUNT(*)` trên canonical ledger là số booking hợp lệ authoritative **theo giả định toy**.
- `COUNT(DISTINCT event_id)` **vẫn bằng raw rows** vì event bổ sung có ID khác.

**Đây là dữ liệu toy có nguồn truth được tạo sẵn**, không phải lời khuyên lấy `COUNT(DISTINCT booking_id)` từ mọi event log làm truth trong production.

### 8.2. Tạo series 16 tuần canonical

```sql
CREATE TEMP VIEW toy_week_source AS
SELECT
    week_n,
    week_start,
    valid_booking_count
FROM (VALUES
    (1,  DATE '2026-07-06',100),
    (2,  DATE '2026-07-13',104),
    (3,  DATE '2026-07-20', 98),
    (4,  DATE '2026-07-27',102),
    (5,  DATE '2026-08-03',106),
    (6,  DATE '2026-08-10',100),
    (7,  DATE '2026-08-17',104),
    (8,  DATE '2026-08-24',102),
    (9,  DATE '2026-08-31',104),
    (10, DATE '2026-09-07',108),
    (11, DATE '2026-09-14',102),
    (12, DATE '2026-09-21',106),
    (13, DATE '2026-09-28',110),
    (14, DATE '2026-10-05',104),
    (15, DATE '2026-10-12',108),
    (16, DATE '2026-10-19',106)
) AS src(week_n,week_start,valid_booking_count);

SELECT
    COUNT(*) AS n_weeks,
    SUM(valid_booking_count) AS total_bookings
FROM toy_week_source;
-- Kỳ vọng: n_weeks=16, total_bookings=1664.
```

Tạo ledger booking ID canonical:

```sql
CREATE TEMP VIEW toy_booking_ledger AS
SELECT
    s.week_n,
    s.week_start,
    g.booking_ordinal,
    ('W' || LPAD(s.week_n::text,2,'0')
      || '-B' ||
      LPAD(g.booking_ordinal::text,4,'0'))
        AS canonical_booking_id
FROM toy_week_source s
CROSS JOIN LATERAL generate_series(
    1,s.valid_booking_count
) AS g(booking_ordinal);

SELECT
    COUNT(*) AS ledger_rows,
    COUNT(DISTINCT canonical_booking_id)
        AS unique_booking_ids
FROM toy_booking_ledger;
-- Kỳ vọng: 1664 rows, 1664 unique booking IDs.
```

**Ở hệ thống thật**, ledger cần định nghĩa `valid_booking_status` và as-of maturity rõ ràng. CTE synthetic ở đây **đã giả định mọi booking sinh ra đều hợp lệ và unique**; đó là điều kiện học tập, không phải logic nghiệp vụ toàn quát.

### 8.3. Sinh event producer cũ và event bổ sung từ W09

```sql
CREATE TEMP VIEW toy_booking_events AS
-- Mỗi booking có đúng một event gốc.
SELECT
    l.week_n,
    l.week_start,
    l.canonical_booking_id,
    ('ev1-' || l.canonical_booking_id) AS event_id,
    'booking_confirmed'::text AS event_name,
    'core_producer'::text AS event_source
FROM toy_booking_ledger l

UNION ALL

-- Sau migration, nửa số booking được gửi thêm
-- một event từ partner webhook; booking_id giữ nguyên
-- nhưng event_id KHÁC event gốc.
SELECT
    l.week_n,
    l.week_start,
    l.canonical_booking_id,
    ('ev2-' || l.canonical_booking_id) AS event_id,
    'booking_confirmed'::text AS event_name,
    'partner_webhook'::text AS event_source
FROM toy_booking_ledger l
JOIN toy_week_source s
  ON l.week_n=s.week_n
WHERE l.week_n>=9
  AND l.booking_ordinal <= s.valid_booking_count/2;

SELECT
    COUNT(*) AS raw_event_rows,
    COUNT(DISTINCT event_id) AS unique_event_ids,
    COUNT(DISTINCT canonical_booking_id)
        AS distinct_booking_ids,
    COUNT(*) FILTER (
      WHERE event_source='partner_webhook'
    ) AS extra_webhook_events
FROM toy_booking_events;
-- Kỳ vọng:
-- raw_event_rows=2088
-- unique_event_ids=2088
-- distinct_booking_ids=1664
-- extra_webhook_events=424.
```

**Tại sao `DISTINCT event_id` không sửa được?** Mỗi event bổ sung có `ev2-...` riêng, nên toàn bộ **2.088 event IDs là duy nhất**, dù **424 dòng** là event business-level trùng theo `canonical_booking_id`. Trong sản xuất phải bảo đảm cùng `booking_id` không đại diện hai lần xác nhận hợp lệ riêng biệt theo policy; không xóa nhầm các event nghiệp vụ khác nhau.

### 8.4. Tạo một bảng đối soát tuần

```sql
CREATE TEMP VIEW toy_weekly_reconciliation AS
WITH event_summary AS (
    SELECT
        week_n,
        COUNT(*) AS raw_events,
        COUNT(DISTINCT canonical_booking_id)
            AS observed_unique_booking_ids,
        COUNT(*) FILTER (
          WHERE event_source='partner_webhook'
        ) AS webhook_event_rows
    FROM toy_booking_events
    GROUP BY week_n
),
ledger_summary AS (
    SELECT
        week_n,
        COUNT(*) AS ledger_valid_bookings
    FROM toy_booking_ledger
    GROUP BY week_n
)
SELECT
    s.week_n,
    s.week_start,
    l.ledger_valid_bookings,
    e.raw_events,
    e.observed_unique_booking_ids,
    e.webhook_event_rows,
    e.raw_events-l.ledger_valid_bookings
        AS excess_events_vs_ledger,
    e.raw_events::numeric/
      NULLIF(l.ledger_valid_bookings,0)
        AS event_per_ledger_booking,
    e.observed_unique_booking_ids
      -l.ledger_valid_bookings
        AS unique_vs_ledger_gap
FROM toy_week_source s
JOIN ledger_summary l USING (week_n)
JOIN event_summary e USING (week_n);

SELECT *
FROM toy_weekly_reconciliation
ORDER BY week_n;
```

**Kỳ vọng:**

- 16 hàng, đúng W01–W16.
- W01–W08 ratio **1,0**, excess events **0**.
- W09–W16 ratio **1,5**, excess events bằng **52,54,51,53,55,52,54,53**.
- `unique_vs_ledger_gap=0` ở **tất cả tuần**.

**Không chỉ đo `raw−ledger` rồi gán mọi phần chênh cho duplicate nếu hai nguồn có định nghĩa khác nhau.** Ở toy chính các nguồn dùng cùng canonical IDs và status nên phép phân rã hợp lệ.

### 8.5. Tổng hợp pre/post và residual

```sql
WITH period_totals AS (
    SELECT
        CASE WHEN week_n<=8
             THEN 'pre' ELSE 'post'
        END AS period,
        COUNT(*) AS weeks,
        SUM(raw_events) AS total_raw,
        SUM(ledger_valid_bookings) AS total_ledger,
        SUM(excess_events_vs_ledger) AS total_extra,
        AVG(raw_events::numeric) AS avg_raw,
        AVG(ledger_valid_bookings::numeric)
            AS avg_ledger,
        SUM(raw_events)::numeric/
          NULLIF(SUM(ledger_valid_bookings),0)
            AS ratio_raw_to_ledger
    FROM toy_weekly_reconciliation
    GROUP BY 1
)
SELECT *
FROM period_totals
ORDER BY CASE period
  WHEN 'pre' THEN 1 ELSE 2 END;
```

Kết quả:

| Period | Weeks | Raw total | Ledger total | Extra | Raw avg | Ledger avg | Ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| **pre** | 8 | **816** | **816** | **0** | **102** | **102** | **1,00** |
| **post** | 8 | **1.272** | **848** | **424** | **159** | **106** | **1,50** |

Hàm kiểm tra cấp kế toán:

\[
\boxed{
(\operatorname{RawPost}-\operatorname{RawPre})
-(\operatorname{LedgerPost}-\operatorname{LedgerPre})
-(\operatorname{ExtraPost}-\operatorname{ExtraPre})
=0.
}
\]

Trong toy:

\[
(1.272-816)-(848-816)-(424-0)
=456-32-424=\boxed{0}.
\]

Nếu residual khác 0, phải điều tra định nghĩa, missing ID, cohort/event time, segment filters và các hiệu chỉnh, **không tự ghi “other” để ép số đối soát**.

### 8.6. Truy vấn kiểm tra duplicate booking IDs ở event-level

```sql
SELECT
    week_n,
    canonical_booking_id,
    COUNT(*) AS event_rows_per_booking,
    COUNT(DISTINCT event_id) AS unique_event_ids
FROM toy_booking_events
GROUP BY week_n,canonical_booking_id
HAVING COUNT(*)>1
ORDER BY week_n,canonical_booking_id;
```

Kỳ vọng có **424 hàng**, mỗi hàng:

- `event_rows_per_booking=2`.
- `unique_event_ids=2`.
- `week_n>=9`.

**Không dùng `SELECT DISTINCT *`** để xóa trùng, vì `event_id` và `event_source` khác nhau nên hai dòng vẫn khác. Nếu nguồn có **business event sequence**, cần chọn canonical confirmation theo logic hợp lệ, không đơn thuần giữ event có timestamp nhỏ nhất khi event đầu chưa thực sự xác nhận.

### 8.7. Giám sát theo producer/source

```sql
SELECT
    week_n,
    event_source,
    COUNT(*) AS event_rows,
    COUNT(DISTINCT canonical_booking_id)
        AS affected_booking_ids
FROM toy_booking_events
GROUP BY week_n,event_source
ORDER BY week_n,event_source;
```

Trước W09 chỉ có `core_producer`. Từ W09 có thêm `partner_webhook` với số dòng bằng một nửa số booking. **Một chuỗi raw nhảy đồng thời với việc một producer mới xuất hiện** là tín hiệu nghiệp vụ cần kiểm toán mạnh hơn một biểu đồ chung.

### 8.8. Quét điểm gãy bằng SSE trong SQL

Quy ước `k` là **tuần cuối của đoạn pre**. Cho ít nhất **bốn tuần mỗi phía**, thử `k=4,\ldots,12`:

```sql
WITH candidates AS (
    SELECT generate_series(4,12) AS k
),
segmented AS (
    SELECT
        c.k,
        r.week_n,
        CASE WHEN r.week_n<=c.k
             THEN 0 ELSE 1 END AS segment,
        r.raw_events::double precision AS y
    FROM candidates c
    CROSS JOIN toy_weekly_reconciliation r
),
with_means AS (
    SELECT
        *,
        AVG(y) OVER (
            PARTITION BY k,segment
        ) AS segment_mean
    FROM segmented
)
SELECT
    k,
    SUM(POWER(y-segment_mean,2))
        AS two_segment_sse
FROM with_means
GROUP BY k
ORDER BY two_segment_sse,k;
```

**Kỳ vọng:** `k=8` là điểm tách tốt nhất của mô hình hai mean trên chuỗi raw toy, với SSE **156**. Nhưng giải thích của điểm gãy chỉ có được khi đối soát ratio, producer và ledger.

### 8.9. Kiểm toán bảng production bằng SQL theo đúng grain

Ví dụ dưới là **khung logic**, không chạy được nếu chưa có schema curated thực tế. Hai bảng minh họa là `booking_event_log` và `canonical_booking_ledger_snapshot`; chúng **không được xác nhận tồn tại** trong hệ thống nào.

```sql
-- LOGIC MINH HỌA: thay schema, status, timezone và policy.
WITH event_week AS (
    SELECT
        DATE_TRUNC(
          'week',
          occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS week_start,
        COUNT(*) AS raw_events,
        COUNT(DISTINCT canonical_booking_id)
          AS observed_unique_bookings,
        COUNT(*) FILTER (
          WHERE canonical_booking_id IS NULL
        ) AS events_without_booking_id,
        COUNT(*) FILTER (
          WHERE ingested_at >
            occurred_at + INTERVAL '48 hours'
        ) AS events_ingested_late
    FROM booking_event_log
    WHERE tenant_id=:tenant_id
      AND event_name='booking_confirmed'
      AND occurred_at>=:start_at
      AND occurred_at<:end_at
    GROUP BY 1
),
ledger_week AS (
    SELECT
        DATE_TRUNC(
          'week',
          confirmed_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS week_start,
        COUNT(DISTINCT canonical_booking_id)
          AS ledger_valid_bookings
    FROM canonical_booking_ledger_snapshot
    WHERE tenant_id=:tenant_id
      AND as_of_at=:ledger_as_of
      AND status='VALID'
      AND confirmed_at>=:start_at
      AND confirmed_at<:end_at
    GROUP BY 1
)
SELECT
    COALESCE(e.week_start,l.week_start) AS week_start,
    e.raw_events,
    e.observed_unique_bookings,
    l.ledger_valid_bookings,
    e.events_without_booking_id,
    e.events_ingested_late,
    e.raw_events::numeric/
      NULLIF(l.ledger_valid_bookings,0)
        AS logging_ratio
FROM event_week e
FULL OUTER JOIN ledger_week l USING (week_start)
ORDER BY 1;
```

**Chỉ so khi `occurred_at` và `confirmed_at` đại diện cùng một mốc business**. Nếu log `booking_confirmed` phát lúc UI hiện confirmation còn ledger dùng **payment-settled time**, các booking gần ranh giới có thể chuyển tuần. Cần **mapping event-to-ledger theo ID** và xử lý trạng thái/độ trễ trước khi chốt metric.

### 8.10. Kiểm tra coverage và sample IDs không khớp

Trong production, nên đối soát cả:

- `event_booking_id NOT IN ledger`: event không có booking hợp lệ tương ứng.
- `ledger_booking_id NOT IN events`: booking hợp lệ không thấy event (missing tracking).
- `multiple_events_per_booking_id`: raw duplication.
- `event_time_mismatch`: timestamp không khớp source of truth.
- `status_mismatch`: event confirmed nhưng ledger hủy/void theo as-of.
- `producer_breakdown`: source nào bắt đầu tạo extra.

Không dừng ở `COUNT(DISTINCT)`: **nếu đồng thời có missing và duplicates, một tổng số bằng nhau vẫn che lỗi bù trừ**. Ở toy tất cả ID đối soát được; với dữ liệu thật cần coverage ở cả hai chiều.

## 9. Python/pandas/NumPy: đo mức gãy và dựng lại event-level

Các đoạn mã Python **tự tạo dữ liệu, không cần file ngoài**, yêu cầu `pandas` và `numpy`; phần hình vẽ dùng `matplotlib`. Chạy các đoạn theo thứ tự trong môi trường thực hành để xem asserts và bảng kết quả. **Đây là mã minh họa trong tài liệu; Worker không thực thi Python trong bước viết bài.**

### 9.1. Khởi tạo 16 tuần và hai series

```python
import numpy as np
import pandas as pd

weeks = np.arange(1,17)
week_start = pd.date_range(
    start="2026-07-06",
    periods=16,
    freq="W-MON",
    tz="Asia/Ho_Chi_Minh",
)

ledger = np.array([
    100,104,98,102,106,100,104,102,
    104,108,102,106,110,104,108,106
],dtype=int)

raw = ledger.copy()
raw[8:] = (3*ledger[8:])//2

weekly = pd.DataFrame({
    "week_n":weeks,
    "week_start":week_start,
    "ledger_bookings":ledger,
    "raw_events":raw,
})
weekly["extra_events"] = (
    weekly["raw_events"]
    -weekly["ledger_bookings"]
)
weekly["event_per_ledger"] = (
    weekly["raw_events"]
    /weekly["ledger_bookings"]
)
weekly["period"] = np.where(
    weekly["week_n"].le(8),"pre","post"
)

assert len(weekly)==16
assert np.all(weekly["ledger_bookings"]>0)
assert weekly["week_start"].is_unique
assert np.array_equal(
    raw[:8],ledger[:8]
)
assert np.array_equal(
    raw[8:],
    [156,162,153,159,165,156,162,159]
)
assert weekly["extra_events"].sum()==424
assert weekly.loc[
    weekly["week_n"].le(8),"extra_events"
].eq(0).all()

print(weekly)
```

**Trong toy, tất cả booking hậu kỳ đều có count chẵn**, nên phép `3*ledger/2` cho raw integer đúng mô hình “một nửa booking IDs bị log thêm một event”. Không dùng phép nhân **1,5x** để sửa raw khi chưa xác minh duplication trong hệ thống thật.

### 9.2. Tính pre/post, thay đổi tuyệt đối và tỷ lệ

```python
summary = (
    weekly.groupby("period")
    .agg(
        weeks=("week_n","size"),
        raw_total=("raw_events","sum"),
        ledger_total=("ledger_bookings","sum"),
        extra_total=("extra_events","sum"),
        raw_mean=("raw_events","mean"),
        ledger_mean=("ledger_bookings","mean"),
    )
)

assert summary.loc["pre","weeks"]==8
assert summary.loc["post","weeks"]==8
assert summary.loc["pre","raw_total"]==816
assert summary.loc["post","raw_total"]==1272
assert summary.loc["pre","ledger_total"]==816
assert summary.loc["post","ledger_total"]==848
assert summary.loc["post","extra_total"]==424
assert np.isclose(summary.loc["pre","raw_mean"],102)
assert np.isclose(summary.loc["post","raw_mean"],159)
assert np.isclose(summary.loc["post","ledger_mean"],106)

delta_raw = (
    summary.loc["post","raw_mean"]
    -summary.loc["pre","raw_mean"]
)
delta_ledger = (
    summary.loc["post","ledger_mean"]
    -summary.loc["pre","ledger_mean"]
)
delta_extra = (
    summary.loc["post","extra_total"]
    -summary.loc["pre","extra_total"]
)/8

assert np.isclose(delta_raw,57)
assert np.isclose(delta_ledger,4)
assert np.isclose(delta_extra,53)
assert np.isclose(
    delta_raw,delta_ledger+delta_extra
)

raw_growth_pct = 100*delta_raw/102
ledger_growth_pct = 100*delta_ledger/102
extra_share_of_increase_pct = 100*53/57

assert np.isclose(raw_growth_pct,55.88235294)
assert np.isclose(ledger_growth_pct,3.92156863)
assert np.isclose(
    extra_share_of_increase_pct,92.98245614
)

print(summary)
print({
    "raw_change_per_week":delta_raw,
    "ledger_change_per_week":delta_ledger,
    "measurement_extra_per_week":delta_extra,
    "raw_growth_pct":raw_growth_pct,
    "ledger_growth_pct":ledger_growth_pct,
    "extra_share_of_raw_increase_pct":
        extra_share_of_increase_pct,
})
```

**Chú ý đơn vị:** `delta_raw` là **dòng event/tuần**, `delta_ledger` là **booking/tuần**. Chúng có thể đối soát số học trong toy vì mỗi canonical booking pre có một raw event và dữ kiện thống nhất; không mặc nhiên quy đổi 1 event thành 1 booking trong production.

### 9.3. Tính logging ratio và phép chẩn đoán log ratio

```python
ratio = weekly["event_per_ledger"].to_numpy()
assert np.allclose(ratio[:8],1)
assert np.allclose(ratio[8:],1.5)

log_ratio = np.log(
    weekly["raw_events"].to_numpy()
    /weekly["ledger_bookings"].to_numpy()
)
assert np.allclose(log_ratio[:8],0)
assert np.allclose(log_ratio[8:],np.log(1.5))

ratio_change = ratio[8:].mean()-ratio[:8].mean()
assert np.isclose(ratio_change,0.5)

print({
    "ratio_before":ratio[:8].mean(),
    "ratio_after":ratio[8:].mean(),
    "log_ratio_after":log_ratio[8:].mean(),
})
```

**Không tính log ratio nếu có raw=0 hoặc ledger=0**; nên nêu zero-denominator policy, thời gian mất nguồn và missing status. Ở toy không có số 0 nên phép log hữu hạn.

### 9.4. Kiểm tra SSE tại k=8 và tìm split

```python
def sse_one_mean(a):
    values=np.asarray(a,dtype=float)
    return float(((values-values.mean())**2).sum())

def sse_two_means(a,k):
    values=np.asarray(a,dtype=float)
    if not 1<=k<len(values):
        raise ValueError("split outside data")
    return (
        sse_one_mean(values[:k])
        +sse_one_mean(values[k:])
    )

assert np.isclose(sse_one_mean(raw),13152)
assert np.isclose(sse_two_means(raw,8),156)
assert np.isclose(
    sse_one_mean(raw)-sse_two_means(raw,8),
    12996,
)
assert np.isclose(sse_one_mean(ledger),160)
assert np.isclose(sse_two_means(ledger,8),96)
assert np.isclose(
    sse_one_mean(ledger)
    -sse_two_means(ledger,8),
    64,
)

candidates=range(4,13)
scan_raw = {
    k:sse_two_means(raw,k)
    for k in candidates
}
best_k=min(scan_raw,key=scan_raw.get)

assert best_k==8
assert np.isclose(scan_raw[best_k],156)

print("Best split after week",best_k)
print(pd.Series(scan_raw,name="SSE").sort_values())
```

**`best_k=8` nghĩa break bắt đầu ở W09**. SSE scan tối ưu trên raw data theo hai mean, không tự suy release gây tăng business. Trong thực tế phải có minimum segment length, penalty, seasonality/trend và cơ chế tính bất định khi `k` không biết trước.

### 9.5. Tạo dữ liệu event-level có ID khác nhưng booking trùng

Từ chính `ledger` và `weeks`, sinh mỗi booking một dòng event gốc và thêm một dòng webhook cho **nửa số booking ID** từ W09:

```python
event_rows=[]
for week_n,n_bookings in zip(weeks,ledger):
    for ix in range(1,int(n_bookings)+1):
        booking_id=f"W{week_n:02d}-B{ix:04d}"
        event_rows.append({
            "week_n":int(week_n),
            "booking_id":booking_id,
            "event_id":f"ev1-{booking_id}",
            "producer":"core",
        })
        if week_n>=9 and ix <= n_bookings//2:
            event_rows.append({
                "week_n":int(week_n),
                "booking_id":booking_id,
                "event_id":f"ev2-{booking_id}",
                "producer":"partner_webhook",
            })

events=pd.DataFrame(event_rows)
assert len(events)==2088
assert events["event_id"].is_unique
assert events["booking_id"].nunique()==1664
assert events["producer"].eq(
    "partner_webhook"
).sum()==424

event_counts=events.groupby("week_n").agg(
    raw=("event_id","size"),
    unique_events=("event_id","nunique"),
    unique_bookings=("booking_id","nunique"),
)
event_counts["extra"]=(
    event_counts["raw"]-event_counts["unique_bookings"]
)

assert np.array_equal(
    event_counts["raw"].to_numpy(),raw
)
assert np.array_equal(
    event_counts["unique_bookings"].to_numpy(),
    ledger
)
assert event_counts["extra"].sum()==424

print(event_counts)
```

**Ở cấp event**, hai dòng trùng business key có event IDs khác nhau. Vì thế:

\[
\operatorname{COUNT(DISTINCT\ event\_id)}
=2.088,
\]

nhưng:

\[
\operatorname{COUNT(DISTINCT\ booking\_id)}
=1.664.
\]

**Không xóa event webhook một cách mù quáng nếu nó mang trạng thái nghiệp vụ bổ sung**. Cần chọn **business fact canonical** và giữ raw lineage để kiểm toán.

### 9.6. Phát hiện booking IDs có hai sự kiện

```python
per_booking=events.groupby(
    ["week_n","booking_id"]
).agg(
    event_rows=("event_id","size"),
    unique_event_ids=("event_id","nunique"),
)

duplicates=per_booking.loc[
    per_booking["event_rows"].gt(1)
].reset_index()

assert len(duplicates)==424
assert duplicates["week_n"].ge(9).all()
assert duplicates["event_rows"].eq(2).all()
assert duplicates["unique_event_ids"].eq(2).all()

overcount_rate_vs_booking = (
    len(duplicates)/sum(ledger[8:])
)
extra_share_of_raw = (
    len(duplicates)/sum(raw[8:])
)

assert np.isclose(overcount_rate_vs_booking,.50)
assert np.isclose(extra_share_of_raw,1/3)

print({
    "duplicated_booking_id_count":len(duplicates),
    "duplicated_booking_share":overcount_rate_vs_booking,
    "extra_event_share_of_post_raw":extra_share_of_raw,
})
```

**Mẫu số là cốt lõi**: **50% booking IDs hậu kỳ bị log thêm một lần**, nhưng **33,33% dòng raw hậu kỳ là event extra**. Cả hai đúng trong toy; tránh gọi cả hai là “duplicate rate 50%”.

### 9.7. Vẽ chuỗi raw, ledger và ratio

```python
import matplotlib.pyplot as plt

fig,ax=plt.subplots(figsize=(10,5))
ax.plot(
    weekly["week_start"],weekly["raw_events"],
    marker="o",label="Raw booking_confirmed events",
)
ax.plot(
    weekly["week_start"],weekly["ledger_bookings"],
    marker="s",label="Canonical valid bookings",
)
ax.axvline(
    weekly.loc[weekly["week_n"].eq(9),
               "week_start"].iloc[0],
    linestyle="--",label="W09 tracking migration",
)
ax.set(
    title="Observed break vs business canonical series",
    ylabel="Số booking / dòng event mỗi tuần",
    xlabel="Tuần bắt đầu (Asia/Ho_Chi_Minh)",
)
ax.legend()
plt.xticks(rotation=30)
plt.tight_layout()
plt.show()
```

Và vẽ ratio thành biểu đồ riêng, **không ép ratio 1,0/1,5 lên cùng trục đếm 100–160**:

```python
fig,ax=plt.subplots(figsize=(10,3.5))
ax.step(
    weekly["week_start"],
    weekly["event_per_ledger"],
    where="post",label="Event rows / ledger bookings",
)
ax.axhline(1,linestyle=":",label="1 event/booking")
ax.axvline(
    weekly.loc[weekly["week_n"].eq(9),
               "week_start"].iloc[0],
    linestyle="--",label="Release W09",
)
ax.set(
    ylabel="Logging ratio",
    xlabel="Tuần bắt đầu",
    title="Measurement ratio thay 1.0 → 1.5",
)
ax.legend()
plt.xticks(rotation=30)
plt.tight_layout()
plt.show()
```

**Đừng làm biểu đồ mượt bằng smoothing đến mức che mất ngày đổi instrumentation.** Giữ raw points và release marker; nếu thêm rolling mean thì gắn nhãn rõ.

### 9.8. Hồi quy phân đoạn để kiểm tra level/slope

Không bắt buộc cài `statsmodels` để minh họa thiết kế hồi quy. Với NumPy:

```python
t=weekly["week_n"].to_numpy(dtype=float)
post=(t>=9).astype(float)
time_after=np.where(t>=9,t-9,0.0)
design=np.column_stack([
    np.ones(len(t)),
    t,
    post,
    time_after,
])

for name,series in [
    ("raw",raw),
    ("ledger",ledger),
    ("log_ratio",log_ratio),
]:
    beta,*_=np.linalg.lstsq(
        design,np.asarray(series,dtype=float),
        rcond=None,
    )
    fitted=design@beta
    residual=np.asarray(series,dtype=float)-fitted
    print(name,{
        "intercept":beta[0],
        "pre_slope":beta[1],
        "level_shift":beta[2],
        "slope_shift":beta[3],
        "residual_sse":float((residual**2).sum()),
    })
```

**Giá trị `beta` của mô hình không phải bản án causal**, và `np.linalg.lstsq` ở đây **không tự cung cấp standard errors đáng tin cho chuỗi có tự tương quan**. Muốn suy luận thống kê phải dùng phương pháp thích hợp, kiểm tra residual và đủ số điểm theo thời gian. Tỷ số tracking cố định tạo log-ratio step dễ quan sát hơn hồi quy raw event count.

### 9.9. Nếu dùng raw để dự báo booking sẽ sai thế nào?

Giả sử một baseline quá đơn giản học từ W01–W08 và dự báo **mọi tuần sau bằng mean pre=102**, rồi đo MAE trên W09–W16:

```python
train_mean=float(raw[:8].mean())
assert np.isclose(train_mean,102)

pred=np.full(8,train_mean)
mae_against_raw=float(
    np.abs(raw[8:]-pred).mean()
)
mae_against_ledger=float(
    np.abs(ledger[8:]-pred).mean()
)

assert np.isclose(mae_against_raw,57)
assert np.isclose(mae_against_ledger,4)

print({
    "baseline_forecast":train_mean,
    "MAE_if_scored_on_raw_events":mae_against_raw,
    "MAE_if_scored_on_canonical_bookings":
        mae_against_ledger,
})
```

**Đây là hai target khác nhau:** MAE **57 events/tuần** trên raw không chứng minh model dự báo booking tệ hơn, vì target thay đổi định nghĩa. Trên canonical ledger toy, MAE **4 bookings/tuần**. Không lấy model đã huấn luyện trên “booking count” v1 và tự đổi nhãn target thành v2 rồi so các model như nhau.

### 9.10. Time-aware evaluation trước và sau khi sửa metric

Một backtest đúng tối thiểu phải:

- Chỉ dùng dữ liệu **đã sẵn có tại origin thời gian**, không rò rỉ `ledger_snapshot_at` của tương lai.
- Cùng **metric version** giữa train và test, hoặc công bố rõ điểm đổi và calibration.
- Có rolling/expanding windows với nhiều origin; không dùng `train_test_split(shuffle=True)` trên time series.
- Có metric error theo tuần, theo mùa vụ, theo producer và theo data maturity.
- Giữ một bảng raw để audit và một bảng canonical đã được duyệt cho quyết định.

**Một mô hình phát hiện “drift” tại W09 có thể đang phát hiện tracking drift, không phải concept drift của khách hàng.** Có thể cần sửa dữ liệu hơn là huấn luyện lại mô hình.

## 10. R base: tái tạo chuỗi, điểm gãy và event IDs

Các đoạn R dùng **base R**, không cần đọc bảng thật hay file ngoài. Chạy theo thứ tự. Kết quả phải khớp SQL/Python. **Worker không chạy mã R trong nhiệm vụ soạn nội dung này.**

### 10.1. Khởi tạo chuỗi 16 tuần

```r
week_n <- seq_len(16)
week_start <- seq(
  from=as.Date("2026-07-06"),
  by="week",
  length.out=16
)

ledger <- c(
  100,104,98,102,106,100,104,102,
  104,108,102,106,110,104,108,106
)
raw <- ledger
raw[9:16] <- 1.5*ledger[9:16]

weekly <- data.frame(
  week_n=week_n,
  week_start=week_start,
  ledger=ledger,
  raw=raw,
  extra=raw-ledger,
  ratio=raw/ledger,
  period=ifelse(week_n<=8,"pre","post"),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(weekly)==16L,
  sum(ledger[1:8])==816,
  sum(ledger[9:16])==848,
  sum(raw[1:8])==816,
  sum(raw[9:16])==1272,
  sum(weekly$extra)==424,
  isTRUE(all.equal(
    raw[9:16],
    c(156,162,153,159,165,156,162,159)
  )),
  all(weekly$ratio[1:8]==1),
  all(weekly$ratio[9:16]==1.5)
)

print(weekly)
```

**Nếu dữ liệu thực có tuần rỗng hoặc một kỳ quá ngắn**, phải tạo calendar spine trước khi tổng hợp. Không dùng `mean` chỉ trên các tuần có dòng dữ liệu nếu “tuần không có event” lẽ ra là 0; đồng thời **không tự biến tuần mất logging thành 0 sự kiện thật** nếu nguồn bị gián đoạn.

### 10.2. Đối soát trước/sau trong R

```r
period_summary <- aggregate(
  cbind(raw,ledger,extra)~period,
  data=weekly,
  FUN=sum
)

pre <- weekly[weekly$week_n<=8,,drop=FALSE]
post <- weekly[weekly$week_n>=9,,drop=FALSE]

raw_pre_mean <- mean(pre$raw)
raw_post_mean <- mean(post$raw)
ledger_pre_mean <- mean(pre$ledger)
ledger_post_mean <- mean(post$ledger)

stopifnot(
  raw_pre_mean==102,
  raw_post_mean==159,
  ledger_pre_mean==102,
  ledger_post_mean==106
)

delta_raw <- raw_post_mean-raw_pre_mean
delta_ledger <- ledger_post_mean-ledger_pre_mean
delta_extra <- mean(post$extra)-mean(pre$extra)

stopifnot(
  delta_raw==57,
  delta_ledger==4,
  delta_extra==53,
  delta_raw==delta_ledger+delta_extra
)

growth_raw <- 100*delta_raw/raw_pre_mean
growth_ledger <- 100*delta_ledger/ledger_pre_mean

stopifnot(
  abs(growth_raw-55.88235294)<1e-5,
  abs(growth_ledger-3.92156863)<1e-5
)

print(period_summary)
print(c(
  delta_raw=delta_raw,
  delta_ledger=delta_ledger,
  delta_extra=delta_extra,
  raw_growth_pct=growth_raw,
  ledger_growth_pct=growth_ledger
))
```

**Dùng `mean` khi các tuần có exposure/cửa sổ bằng nhau** như toy. Nếu một kỳ chỉ có ba ngày quan sát hoặc tuần bị mất ingest, phải báo normalized daily rate hoặc coverage, không lấy trung bình tuần thiếu rồi gọi là tương đương.

### 10.3. SSE và quét split

```r
sse_one_mean <- function(x) {
  sum((x-mean(x))^2)
}

sse_two_means <- function(x,k) {
  stopifnot(k>=1,k<length(x))
  sse_one_mean(x[seq_len(k)]) +
    sse_one_mean(x[(k+1):length(x)])
}

stopifnot(
  isTRUE(all.equal(
    sse_one_mean(raw),13152
  )),
  isTRUE(all.equal(
    sse_two_means(raw,8),156
  )),
  isTRUE(all.equal(
    sse_one_mean(ledger),160
  )),
  isTRUE(all.equal(
    sse_two_means(ledger,8),96
  ))
)

scan <- data.frame(
  last_pre_week=4:12,
  sse=vapply(
    4:12,
    function(k) sse_two_means(raw,k),
    numeric(1)
  )
)
best_k <- scan$last_pre_week[
  which.min(scan$sse)
]

stopifnot(
  best_k==8,
  min(scan$sse)==156
)

print(scan[order(scan$sse),])
```

**Một scan khác trên `ledger` vẫn có thể nhận ra mức tăng trung bình 4/tuần của ca toy**. Điều đó không làm mất bằng chứng measurement break ở event/ledger ratio. Phải đặt mô hình phát hiện cùng với data-quality evidence, không phán đoán từ một statistic duy nhất.

### 10.4. Sinh booking IDs và event rows trong R

```r
make_week_events <- function(w,n) {
  booking_ids <- sprintf(
    "W%02d-B%04d",w,seq_len(n)
  )
  primary <- data.frame(
    week_n=rep(w,n),
    booking_id=booking_ids,
    event_id=paste0("ev1-",booking_ids),
    producer=rep("core",n),
    stringsAsFactors=FALSE
  )

  if (w<9) {
    return(primary)
  }

  n_extra <- n/2
  stopifnot(n_extra==floor(n_extra))
  extra_ids <- booking_ids[
    seq_len(n_extra)
  ]
  secondary <- data.frame(
    week_n=rep(w,n_extra),
    booking_id=extra_ids,
    event_id=paste0("ev2-",extra_ids),
    producer=rep("partner_webhook",n_extra),
    stringsAsFactors=FALSE
  )
  rbind(primary,secondary)
}

event_parts <- lapply(
  seq_along(ledger),
  function(i) make_week_events(i,ledger[i])
)
events <- do.call(rbind,event_parts)
row.names(events) <- NULL

stopifnot(
  nrow(events)==2088L,
  !anyDuplicated(events$event_id),
  length(unique(events$booking_id))==1664L,
  sum(events$producer=="partner_webhook")==424L
)

count_by_week <- vapply(
  seq_len(16),
  function(i) sum(events$week_n==i),
  integer(1)
)
unique_by_week <- vapply(
  seq_len(16),
  function(i) length(unique(
    events$booking_id[events$week_n==i]
  )),
  integer(1)
)

stopifnot(
  isTRUE(all.equal(
    unname(count_by_week),as.integer(raw)
  )),
  isTRUE(all.equal(
    unname(unique_by_week),as.integer(ledger)
  ))
)

booking_event_counts <- table(events$booking_id)
stopifnot(
  sum(booking_event_counts>1)==424L,
  all(booking_event_counts<=2)
)

print(c(
  raw_event_rows=nrow(events),
  distinct_event_ids=length(unique(events$event_id)),
  canonical_booking_ids=
    length(unique(events$booking_id)),
  duplicated_booking_ids=
    sum(booking_event_counts>1)
))
```

**Booking IDs trong toy bao gồm số tuần nên unique trên toàn 16 tuần.** Trong production, có thể cần `tenant_id` cùng booking ID để tránh collision và mapping canonical identity tại thời điểm sự kiện.

### 10.5. Vẽ raw và ledger, đánh dấu W09

```r
plot(
  week_n,raw,
  type="b",pch=16,
  ylim=range(c(raw,ledger)),
  xlab="Tuan W01-W16",
  ylab="Count moi tuan",
  main="Structural break quan sat va ledger"
)
lines(
  week_n,ledger,
  type="b",pch=1,lty=2
)
abline(v=8.5,lty=3)
legend(
  "topleft",
  legend=c(
    "Raw events","Ledger valid bookings",
    "W09 producer migration"
  ),
  lty=c(1,2,3),
  pch=c(16,1,NA)
)
```

**Đặt vạch tại 8,5** khi trục X là thứ tự tuần W01–W16: đó là **ranh giới giữa W08 và W09**, không phải giá trị tuần 8,5 thực tế. Với dữ liệu timestamp, nên vẽ vạch tại **31/08/2026 00:00+07**.

### 10.6. Hồi quy level shift trong R

```r
post_flag <- as.integer(week_n>=9)
time_after <- ifelse(
  week_n>=9,week_n-9,0
)

raw_fit <- lm(
  raw~week_n+post_flag+time_after
)
ledger_fit <- lm(
  ledger~week_n+post_flag+time_after
)
ratio_fit <- lm(
  log(raw/ledger)~post_flag
)

print(coef(raw_fit))
print(coef(ledger_fit))
print(coef(ratio_fit))

stopifnot(
  isTRUE(all.equal(
    unname(coef(ratio_fit)[1]),0,
    tolerance=1e-12
  )),
  isTRUE(all.equal(
    unname(coef(ratio_fit)[2]),log(1.5),
    tolerance=1e-12
  ))
)
```

**Do ratio chính xác bằng 1 rồi 1,5 trong toy, residual của `ratio_fit` gần như bằng 0**, nên standard error/p-value OLS trên chuỗi này **không có ý nghĩa suy luận thực tế**. Trên dữ liệu có noise và autocorrelation, phải kiểm tra giả định và uncertainty thay vì chỉ xem hệ số rất lớn/đẹp.

### 10.7. Dự báo baseline khi target bị đổi định nghĩa

```r
baseline <- mean(raw[1:8])
prediction <- rep(baseline,8)

mae_raw <- mean(abs(raw[9:16]-prediction))
mae_ledger <- mean(abs(
  ledger[9:16]-prediction
))

stopifnot(
  baseline==102,
  mae_raw==57,
  mae_ledger==4
)
print(c(
  baseline=baseline,
  mae_raw_events=mae_raw,
  mae_canonical_bookings=mae_ledger
))
```

**Một benchmark forecast khác target không phải cùng bài toán**. Muốn so mô hình ở W09, phải cố định business metric và backtest theo mốc dữ liệu thật sự sẵn có, không để ledger bản cuối tương lai rò rỉ vào train.

## 11. Cần làm gì khi đã xác nhận measurement break?

### 11.1. Đừng sửa bằng cách nhân/chia máy móc

Trong toy:

\[
Y_t=1{,}5X_t\quad\text{với }t\ge9.
\]

Vì vậy có thể về mặt toán học tính `X_t=Y_t/1{,}5`. **Nhưng trong production không nên mặc định “sau ngày X chia count cho 1,5”**, bởi:

- Tỷ lệ duplication có thể đổi theo tuần, producer, app version, region và status.
- Có thể đồng thời có missing events.
- Raw includes invalid bookings trong khi ledger chỉ tính valid.
- ID mapping có thể không hoàn chỉnh; tỉ lệ tổng ổn định nhưng theo phân khúc vẫn sai.
- Backfill/replay có thể tạo hệ số khác giữa dữ liệu lịch sử và realtime.

**Cách ưu tiên:** khôi phục **business event canonical** ở cấp booking, có policy event resolution, source of truth, kiểm tra coverage và lineage; dùng ratio như QA metric. Nếu không đủ dữ liệu cấp ID, cần một phương pháp ước lượng hiệu chỉnh có giả định và khoảng bất định được công bố.

### 11.2. Hai series và một bảng phiên bản

Nên giữ:

1. **Raw immutable event history:** dùng audit instrumentation, troubleshooting.
2. **Legacy reported metric v1:** những con số đã từng xuất bản, có ghi thời điểm/policy.
3. **Canonical metric v2:** định nghĩa booking hợp lệ nhất quán, có logic dedup, as-of và backfill đã được duyệt.

Đừng **silently overwrite v1** rồi làm mất khả năng giải thích vì sao dashboard cũ báo W10=162 còn báo cáo sửa lại W10=108.

Một bảng metadata tối thiểu:

| Trường | Giá trị minh họa |
|---|---|
| `metric_name` | `valid_confirmed_bookings` |
| `metric_version` | `v2_canonical_booking` |
| `aggregation_grain` | `tenant_id×canonical_booking_id` |
| `time_basis` | `confirmed_at` / event time |
| `timezone` | `Asia/Ho_Chi_Minh` |
| `event_producer_change_at` | `2026-08-31 00:00:00+07` |
| `dedup_policy` | `one valid confirmation per canonical booking` |
| `ledger_as_of_at` | Mốc snapshot được công bố |
| `ingestion_watermark_at` | Mốc độ tươi nguồn đầu vào |
| `backfill_window` | W01–W16 hoặc phạm vi được phê duyệt |
| `backfill_job_id` | ID chạy và kiểm tra kết quả |
| `approval_owner` | Data/Product/Finance owner phù hợp |
| `data_quality_status` | `PASS/INVESTIGATE/BLOCK` |

**Không gán một ngày snapshot cố định tùy tiện vào dữ liệu thực**. Owner phải xác nhận đủ maturity và chính sách restatement.

### 11.3. Chiến lược backfill an toàn

Một quy trình đề xuất:

1. **Đóng băng định nghĩa v1** và chụp snapshot của báo cáo hiện tại.
2. Xác định **thời điểm thay đổi event producer**, những app versions/regions bị ảnh hưởng.
3. Xây **mapping canonical ID** và logic hợp lệ status, xác nhận trước khi sửa lịch sử.
4. Backfill **v2** cho cả pre và post theo **một định nghĩa**, không chỉ vá sau W09 rồi bỏ qua khác biệt trước migration.
5. Đối soát **event coverage hai chiều** với ledger, không chỉ ratio tổng.
6. So raw vs v2 theo tuần và segment, kiểm tra tính nhất quán ở ranh giới và kỳ incomplete.
7. Dual-run hai metric trong khoảng thích hợp, tính `count_diff`, `relative_diff`, missing ratio và freshness.
8. Đánh dấu break release trong mọi biểu đồ lịch sử, công bố release notes và metric lineage.
9. Chỉ sau khi QA và owner chấp thuận, **chuyển dashboard/forecast target sang v2**.
10. Giữ audit log, khả năng rollback và version reference cho những quyết định trước đó.

**Nếu không thể backfill quá khứ trên cùng metric definition**, phải thông báo “series trước và sau không thể so trực tiếp” hoặc cung cấp sensitivity/bridge có nguồn đáng tin, **không tự tạo độ liên tục giả**.

### 11.4. Kiểm thử parity trong dual-run

Theo tuần và segment:

\[
\operatorname{CountGap}_t
=\operatorname{EventUniqueCount}_t
-\operatorname{LedgerCount}_t.
\]

Một số quality gates:

- Count gap bằng 0 hoặc trong tolerance đã được duyệt.
- `unmapped\_booking\_id\_rate` thấp hơn ngưỡng được định nghĩa.
- `extra\_event\_rate` được theo dõi dù canonical count đã đúng.
- `ingestion\_lag\_p95` và data freshness trong ngưỡng báo cáo.
- Cùng status policy, timezone, as-of snapshot.
- Aggregation ở cấp tuần bằng tổng chi tiết từ cùng cohort (không đếm case cross-week hai lần).

**Một tuần tổng đúng chưa đủ QA** nếu một số booking thiếu và số khác bị lặp đúng bằng số đó. Test parity cần xét **set difference của IDs**.

### 11.5. Phát hiện break trong nhiều metric sau khi backfill

Sau sửa measurement, có thể vẫn còn:

\[
\bar X_{\mathrm{post}}-\bar X_{\mathrm{pre}}
=+4\text{ bookings/tuần}.
\]

Cần trả lời nó từ đâu:

- Supply/listing availability có tăng?
- Traffic qualified tăng?
- Conversion tăng sau khi chuẩn hóa denominator?
- Mix thành phố/loại nhà/marketing channel đổi?
- Có promotion hoặc ngày lễ ở W09–W16?
- Event timestamp/status policy có thực sự giống nhau?

**Không xóa phần thay đổi business chỉ vì phát hiện một measurement break cùng ngày.** Ở toy +4 là chênh canonical đã quy định, nhưng nguyên nhân của +4 **chưa được nhận diện**.

### 11.6. Nếu dữ liệu không có canonical booking ID?

Khi event log không chứa khóa đối soát:

- Tìm nguồn upstream có key hoặc transaction reference, có quyền truy cập phù hợp.
- Xác định trường nào có thể **liên kết một cách đáng tin** và có được người dùng/owner cho phép.
- Dùng khoảng overlap dual-run để ước lượng sai lệch ở cấp cohort/segment.
- Công bố giới hạn: có thể phải dùng **partial identification, interval hoặc sensitivity scenarios** thay vì con số duy nhất.
- Đánh dấu những kỳ **không thể so trực tiếp**.

**Không ghép IDs bằng thông tin cá nhân thô hoặc xuất dữ liệu nhạy cảm ra notebook tùy tiện**. Cần bảo vệ riêng tư và tối thiểu hóa dữ liệu.

### 11.7. Một kịch bản ngược — logging bị mất 20%

**Đây là một kịch bản độc lập**, không cộng vào 16 tuần toy:

- Trước release, ledger có 100 valid bookings và log đủ **100 events**.
- Sau release, ledger vẫn có **100** nhưng chỉ ghi được **80 events**.

Khi đó:

\[
\operatorname{LoggingRatio}:
1{,}0\to0{,}8.
\]

Observed event count giảm:

\[
80-100=-20\text{ events},
\]

tức **−20% raw**, trong khi canonical count thay đổi **0%**. Nguyên nhân có thể là consent/coverage, đổi event name, lỗi ingestion hoặc sampling — **không tự nói thị trường suy giảm**.

**Một ledger count bằng nhau cũng chưa chứng minh mọi phân khúc bằng nhau**; phải kiểm tra breakdown theo app version, geography và user eligibility.

## 12. Kết hợp kiểm định, seasonality và đánh giá độ bền

### 12.1. Ba câu hỏi thống kê không được đánh đồng

**(A) Có bất thường trong chuỗi raw không?**

Ở toy, **có**: sau W09 event count tăng theo bậc, event/ledger ratio nhảy từ **1 lên 1,5**.

**(B) Có thay đổi thực trong booking canonical không?**

Theo bảng toy, **có chênh trung bình +4 bookings/tuần** giữa hai giai đoạn; nhưng bản thân chênh này **không nói mức tăng đến từ đâu** và chưa được đánh giá chắc chắn về suy rộng/quần thể.

**(C) Migration đã tạo ra thay đổi nhu cầu không?**

Không thể kết luận từ hai chuỗi. Dữ liệu toy **chỉ cho biết migration thay đổi cách ghi nhận raw events**. Muốn đánh giá hiệu quả release lên kinh doanh cần thiết kế **counterfactual** hợp lệ và đo trên booking canonical.

**Đây là ba câu hỏi khác nhau: detection, descriptive business change và causal attribution.**

### 12.2. Kết hợp domain knowledge với tests

| Tình huống | Công cụ hỗ trợ | Cảnh báo |
|---|---|---|
| Ngày release **đã biết** | Segmented regression/interrupted time series; plot before/after | Release có thể trùng campaign hoặc policy |
| Break day **chưa biết** | CUSUM, mean-shift scan, PELT/multiple changepoints | Selection bias và multiple testing |
| Chuỗi có trend và seasonality rõ | STL/seasonal decomposition, regression seasonal terms, ARIMA intervention | Cần đủ chu kỳ, có thể xảy ra break ở seasonal pattern |
| Residual có autocorrelation | HAC/GLS, mô hình thời gian hoặc block bootstrap | SE i.i.d. có thể quá lạc quan |
| Metric là count hiếm/overdispersed | Poisson/negative binomial với exposure offset | Không áp `normal` ngầm khi counts thưa |
| Metric là tỷ lệ conversion | Mô hình numerator/denominator với eligibility | Denominator đổi tạo break giả |
| Có logging duplicate/missing | ID-level reconciliation, coverage metrics, event lineage | Không thể giải quyết chỉ bằng test `p-value` |

**Một bài học thiết yếu:** mô hình thống kê mạnh đến đâu cũng không tự biết rằng `booking_confirmed` event đã đổi semantics, nếu không có metadata và nguồn đối soát.

### 12.3. Kiểm định Chow phù hợp trong điều kiện nào?

Một **Chow test** dạng cổ điển so sánh hồi quy pooled với hai hồi quy trước/sau tại **điểm gãy được xác định trước**:

\[
F=
\frac{(SSR_{\mathrm{pooled}}
-SSR_{\mathrm{split}})/p}{
SSR_{\mathrm{split}}/(n_1+n_2-2p)
},
\]

trong đó `p` là số tham số trong **mỗi hồi quy**, `SSR` là tổng bình phương residual. Công thức có các giả định về mô hình tuyến tính, độ phù hợp, lỗi độc lập/đồng phương sai theo dạng test cổ điển. **Không dùng nguyên p-value Chow nếu điểm cắt được chọn để tối đa hóa F**, nếu lỗi có autocorrelation/heteroskedasticity hoặc mô hình trend/seasonality sai.

Với toy n=16 và dữ liệu hậu kỳ **được tạo nhân 1,5 đúng quy tắc**, có thể có thống kê rất lớn. Nhưng đó là minh họa **break đo lường**, không biến nó thành “chứng cứ về tăng trưởng kinh doanh”.

### 12.4. CUSUM và phát hiện sớm

Một ý tưởng giám sát là theo dõi sai lệch tích lũy so với dự báo trước:

\[
S_t=\sum_{j=1}^{t}(y_j-\hat y_j).
\]

Nếu raw event count từ W09 liên tục vượt một baseline ~102, CUSUM đi lên. Nhưng **CUSUM trên raw và CUSUM trên canonical** sẽ có tín hiệu rất khác. Nên:

- Giám sát **data quality ratio** cùng với business KPI.
- Cảnh báo **source-specific** nếu ratio vượt tolerance.
- Gắn release timeline và kế hoạch rollback/fix tracking.
- Không tự phát chuông “tăng trưởng bất thường” khi QA ratio đang fail.

**Threshold cho CUSUM cần hiệu chỉnh theo độ biến động, seasonality và chi phí cảnh báo sai**. Chỉ xét tổng sai lệch tích lũy mà không chuẩn hóa có thể báo động giả do trend.

### 12.5. Nếu dùng STL để loại mùa vụ

STL phân rã:

\[
y_t=\operatorname{Trend}_t
+\operatorname{Seasonal}_t
+\operatorname{Remainder}_t
\]

trong mô hình cộng. Với dữ liệu có mùa vụ theo tuần/ngày, có thể phát hiện break trên trend hoặc remainder. Nhưng:

- **16 tuần toy không đủ để ước lượng mùa vụ năm**.
- Nếu cùng ngày event schema đổi, STL có thể “giải thích” một phần break vào trend, **không sửa measurement drift**.
- Seasonal pattern cũng có thể đổi sau policy, cần báo model assumptions.
- Nếu series là count và biên độ mùa vụ tỷ lệ theo mức, cân nhắc log/transform/multiplicative approaches khi hợp lý.

**Không áp decomposition rồi tự cho rằng phần trend là nhu cầu thật.** Data provenance vẫn là bước bắt buộc.

### 12.6. Event count chênh 57 nhưng độ bất định kinh doanh ra sao?

Trong toy, tám tuần mỗi phía có count 98–110, chưa có đánh dấu holiday/priority/market. Chênh average canonical +4 là **quan sát xác định trong dữ liệu dựng**, nhưng nếu muốn ước lượng **expected future weekly booking level** thì phải xét biến động tuần và sampling process.

Không dùng `SD/\sqrt n` theo i.i.d. một cách tự động nếu:

- Weekly counts có seasonality hoặc autocorrelation.
- Các sự kiện booking không độc lập giữa tuần.
- Có thay đổi thị trường/marketing.
- Có backfill làm historical counts đổi.

Với chỉ **16 điểm**, nhiều bài toán uncertainty **không đủ thông tin** để kết luận chắc chắn. Đề xuất:

- Thu thập thêm chu kỳ pre/post với metric đã chuẩn hóa.
- Kiểm tra weekly weekday mix, holidays và supply.
- Rolling-origin evaluation và block/bootstrap thích hợp.
- Nếu mục tiêu causal, so với unaffected control hoặc rollout ngẫu nhiên ở mức không spillover.

### 12.7. Falsification và negative control

Một chuỗi **negative control** tốt là metric không nên thay đổi do instrumentation mới, nhưng vẫn chịu phần lớn market shocks tương tự. Ví dụ có thể thử:

- Số booking hợp lệ trong **ledger do dịch vụ độc lập** sinh.
- Hợp đồng được kích hoạt hoặc payment settled, **chỉ nếu timing/eligibility đủ so sánh**.
- Tỷ lệ log trên booking ledger phân tách theo producer trước/sau.
- Các app versions chưa triển khai producer mới, **nếu tồn tại nhóm so sánh thực sự chưa bị ảnh hưởng**.

**Không xem payment count luôn là negative control lý tưởng** vì payment status và timing khác xác nhận booking. Cũng không dùng hai hệ thống **cùng nhận một nguồn tracking bị lỗi** như hai bằng chứng độc lập.

### 12.8. Concept drift và data drift trong mô hình dự báo

- **Data/measurement drift:** phân phối dữ liệu đầu vào đổi do source/definition/capture.
- **Concept drift:** quan hệ giữa đặc trưng và mục tiêu thật thay đổi, ví dụ conversion conditional on visitor mix.
- **Target definition drift:** chính mục tiêu dự báo được đổi từ event count sang valid-booking count.

Ở toy, biến quan sát raw có measurement drift rất mạnh; canonical ledger chỉ tăng nhẹ. Nếu lập mô hình forecast trên raw, sẽ học **1,5 event/booking** sau W09 và dễ đưa ra dự báo “bookings” sai. **Tốt nhất trước tiên sửa target definition rồi mới đánh giá model retraining**.

## 13. Báo cáo và quyết định nghiệp vụ

### 13.1. Scorecard nên trình bày song song raw và canonical

| KPI | W01–W08 | W09–W16 | Chênh | Nguồn/diễn giải |
|---|---:|---:|---:|---|
| Số tuần | 8 | 8 | — | Cùng weekly windows |
| **Raw event total** | **816** | **1.272** | **+456** | Event `booking_confirmed` |
| **Raw events/tuần** | **102** | **159** | **+57 (+55,88%)** | Dễ bị tác động tracking |
| **Valid booking total** | **816** | **848** | **+32** | Canonical ledger trong toy |
| **Valid bookings/tuần** | **102** | **106** | **+4 (+3,92%)** | Business metric cùng định nghĩa |
| **Extra event total** | **0** | **424** | **+424** | 50% bookings hậu kỳ log thêm |
| **Event/ledger ratio** | **1,00** | **1,50** | **+0,50** | Measurement QA |
| **Extra share of raw** | **0%** | **33,33%** | **+33,33 pp** | Mẫu số là raw rows |
| **Unique business IDs** | **816** | **848** | **+32** | Được xác minh bằng toy ledger |

**Không gọi cả 816 và 1.272 là “bookings” khi một bên là raw event rows**. Báo rõ tên đơn vị đếm để người ra quyết định không suy nhầm.

### 13.2. Ví dụ executive summary đúng mức bằng chứng

> “Trên bộ dữ liệu **giả định 16 tuần**, dashboard đếm raw `booking_confirmed` cho thấy trung bình tăng từ **102 lên 159 events/tuần** từ W09 (**+55,88%**). Tuy nhiên, nguồn booking hợp lệ duy nhất được đối soát theo cùng định nghĩa chỉ tăng từ **102 lên 106 bookings/tuần** (**+3,92%**). Từ **31/08/2026**, producer mới được thêm vào luồng tracking; một nửa booking IDs hậu kỳ có thêm một event với event ID khác. Vì vậy, **424 trên 1.272 dòng raw ở tám tuần hậu kỳ là event extra**, và trung bình 53 trên 57 events tăng thêm mỗi tuần được giải thích bằng thay đổi phép ghi nhận. Ratio raw/ledger đổi **1,00→1,50** đúng mốc release; quét SSE trên raw cũng chọn điểm gãy sau W08. **Không thể gọi mức +55,88% raw là tăng trưởng booking thực** hoặc suy release làm tăng demand. Đề nghị chuẩn hóa metric canonical, kiểm tra coverage theo ID và producer, backfill cùng định nghĩa, dual-run trước khi cập nhật dashboard/forecast. Chênh **+4 bookings/tuần** trong ledger vẫn cần điều tra riêng về mùa vụ, supply và campaign nếu muốn tìm nguyên nhân.”

**Một báo cáo đủ căn cứ cần có: nguồn, đơn vị, mốc thay đổi, observed/corrected numbers, residual, giới hạn causal và hành động kiểm chứng.**

### 13.3. Những kết luận sai thường gặp

**Sai:** “P-value của changepoint nhỏ hơn 0,01 nên demand tăng.”

**Vì sao sai:** test trên event count chỉ cho thấy raw process đổi, không xác minh business semantics. Cần nguồn canonical.

**Sai:** “Dữ liệu tracking bị nhân 1,5 nên không có chút tăng trưởng thực nào.”

**Vì sao sai:** ledger toy vẫn tăng **102→106**, nhưng nguyên nhân chưa biết. Cần tách measurement distortion khỏi business change.

**Sai:** “Dùng `COUNT(DISTINCT event_id)` là đủ sửa duplicate.”

**Vì sao sai:** `event_id` của hai producer khác nhau, không trùng. Canonical business key mới quyết định.

**Sai:** “Sau sửa dữ liệu, training lại forecast trên toàn raw history v1+v2 sẽ ổn.”

**Vì sao sai:** train set trộn hai target definitions; phải khóa definition, phục hồi historical v2 hoặc đánh dấu non-comparable periods.

### 13.4. Khuyến nghị điều tra theo mức ưu tiên

1. **Tạm dừng diễn giải growth trên raw event** cho những tuần bị ảnh hưởng, gắn data-quality flag.
2. **Đối soát IDs và producer** ở W08–W10 trước: kiểm tra release, retry và event timestamps.
3. **Đối chiếu canonical ledger** và account/status eligibility, đặc biệt ở các phân khúc có tỷ lệ extra không đồng đều.
4. **Làm lại series theo cùng định nghĩa**, trước khi áp changepoint/forecast lên target chính.
5. Báo **song song legacy vs canonical** và thời điểm chuyển đổi rõ ràng.
6. Đánh giá chênh booking thật **+4/tuần** với seasonality, marketing, supply và data maturity, không gán causal.
7. Thiết lập quality monitor ratio/coverage và phát cảnh báo khi schema/release thay đổi.

**Không khuyến nghị tăng ngân sách marketing chỉ vì raw events tăng 55,88%**. Chỉ sau khi business metric và nguồn đo đáng tin, quyết định mới nên dựa trên doanh thu, margin và chất lượng người dùng.

### 13.5. Decision gate PASS/INVESTIGATE/BLOCK

| Tình huống | Trạng thái | Quyết định gợi ý |
|---|---|---|
| Canonical IDs/ledger/event timestamps đối soát, metric version thống nhất, coverage đủ | **PASS** | Dùng canonical metric cho báo cáo/dự báo theo scope được duyệt |
| Ratio thay sau release nhưng phần lớn IDs vẫn map được; còn thiếu một số segments | **INVESTIGATE** | Dual-run, đánh dấu phân khúc cần QA; hạn chế diễn giải growth |
| Nguồn authoritative chưa rõ, log trùng/thiếu nghiêm trọng hoặc booking IDs không map | **BLOCK** | Không publish kết luận tăng trưởng dựa trên raw; xử lý data quality trước |

**Các nhãn này là quy trình đề xuất**, không phải status hay SLA nội bộ đã được xác minh. Ngưỡng PASS thực tế cần data owner phê duyệt.

### 13.6. Bản ghi kiểm toán cần lưu

Một audit record có thể gồm:

```text
metric_name: valid_confirmed_bookings
metric_version: v2_canonical
data_scope: tenant / product / region
grain: tenant_id + canonical_booking_id
timezone: Asia/Ho_Chi_Minh
event_time_field: confirmed_at
release_at: 2026-08-31 00:00:00+07
pre_window: W01-W08
post_window: W09-W16
legacy_total: pre 816, post 1272
canonical_total: pre 816, post 848
extra_post_events: 424
backfill_job_id: <assigned by system>
ledger_snapshot_at: <approved as-of timestamp>
qa_result: <PASS/INVESTIGATE/BLOCK>
approval_owner: <assigned data owner>
```

**Các giá trị trong dấu `<...>` chỉ là trường cần được điền theo quy trình thực tế**, không phải giá trị đã có. Không gửi IDs, PII hoặc keys thật vào một báo cáo học tập. Người triển khai cần sử dụng template khác cho metadata thực tế và quyền truy cập thích hợp.

### 13.7. Một workflow có thể triển khai qua các đội

```mermaid
flowchart LR
    A["Monitoring: raw spike W09"] --> B["Analyst: đối soát raw/ledger ratio"]
    B --> C["Data Eng: kiểm tra producer và schema"]
    C --> D["Metric owner: chốt v2 definition"]
    D --> E["Data Eng: backfill + dual-run"]
    E --> F["Analytics: validate 16 weeks và segments"]
    F --> G{"Coverage, parity, watermark PASS?"}
    G -->|Chưa| C
    G -->|Có| H["Product/Finance: duyệt dashboard/forecast target"]
    H --> I["Theo dõi ratio, release notes, residual"]
```

**Nên ghi rõ ai quyết định business definition**. Kỹ sư có thể sửa log trùng, nhưng chỉ Product/Finance/data owner đủ thẩm quyền mới chốt những trạng thái booking nào được coi là hợp lệ để đưa vào KPI.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Thấy một đoạn “nhảy bậc” là kết luận demand tăng | Measurement break bị gọi là business growth | Đối soát business ledger và event lineage |
| Coi raw event count luôn là số booking | Client/server/webhook có thể ghi trùng | Xác định canonical business grain |
| Dùng `COUNT(DISTINCT event_id)` để sửa duplicate business events | Event IDs khác nhau vẫn cùng một booking | Đối soát `tenant_id,canonical_booking_id` và status |
| Dùng `COUNT(DISTINCT booking_id)` từ event như ground truth bất biến | Tracking có thể thiếu IDs hoặc bao gồm invalid status | So ledger authoritative hai chiều |
| Gộp bằng `SELECT DISTINCT *` | Dòng có event ID khác vẫn giữ nguyên | Dùng business event resolution policy |
| Xóa hết event `partner_webhook` ở production mà không đọc semantics | Có thể xóa event trạng thái bổ sung hợp lệ | Hiểu nguồn, event version và một business fact |
| Coi 424 extra events là 50% tổng raw | Sai denominator: 424/1272≈33,33% | Phân biệt extra/booking với extra/raw |
| Báo raw +55,88% là booking +55,88% | Booking thật theo toy chỉ +3,92% | Báo raw events và canonical bookings riêng |
| Phát hiện duplication rồi tuyên bố không có growth | Ledger toy vẫn +4 booking/tuần | Giữ và điều tra business change còn lại |
| Gọi 92,98% là causal effect của tracking lên demand | Đó là phần của raw-count chênh lệch | Ghi là arithmetic reconciliation |
| Chỉ lấy W08→W09 đại diện toàn chuỗi | Một tuần có seasonal/noise khác | So 8 tuần mỗi phía và nhiều nguồn |
| Tính tuần theo ingestion timestamp | Backfill qua release tạo spike | Dùng đúng business event time |
| Đổi timezone hoặc tuần bắt đầu mà không version | Booking chuyển kỳ một cách giả tạo | Khóa timezone và calendar policy |
| Trộn tuần đang chạy và tuần hoàn chỉnh | Incomplete period gây điểm gãy giả | Chốt complete weeks/exposure |
| Lấy event `booking_created` thay `booking_valid` | Đổi business semantics không báo | Data contract metric và status |
| Chỉ nhìn ratio raw/ledger tổng | Missing và duplicate có thể bù trừ | Kiểm tra IDs, producer, segments |
| Lấy ledger từ cùng nguồn tracking lỗi rồi gọi độc lập | Có thể cả hai series cùng bị lỗi | Xác minh lineage/authority độc lập |
| Chia cứng tất cả raw post cho 1,5 | Sai nếu tỷ lệ duplicate phụ thuộc cohort | Dedup tại business key sau QA |
| Backfill mỗi hậu kỳ theo v2, giữ pre theo v1 khác logic | Series vẫn khó so | Cố định cùng metric definition qua hai phía |
| Overwrite báo cáo v1 mà không lưu version | Mất audit lịch sử quyết định | Version, snapshot, release note, diff |
| Fit một mean cho chuỗi có level break | Forecast bị lệch và residual lớn | Xác minh break, xử lý target trước forecast |
| Train trên v1 và test trên v2 không công bố | Model errors không còn cùng target | Backtest cùng version hoặc calibration rõ |
| Dùng random split cho dự báo theo tuần | Leakage từ tương lai | Rolling/expanding-origin split |
| Dùng `p-value` Chow sau khi quét mọi điểm cắt | Selection bias/multiple testing | Dùng test đã hiệu chỉnh hoặc mốc prespecified |
| Bỏ qua autocorrelation khi tính SE | CI/p-value có thể quá tự tin | HAC/GLS/block bootstrap phù hợp |
| Chạy STL trên 16 tuần rồi gọi seasonality năm | Không đủ chu kỳ | Cần dữ liệu dài hơn/đúng seasonal period |
| Tự coi trend từ STL là underlying demand | Measurement artifact có thể nằm trong trend | Đối soát nguồn trước decomposition |
| So SSE raw và ledger trực tiếp để suy xác suất | Khác scale/phương sai và target | So theo mục tiêu rõ; không suy causal |
| Dùng dashboard ratio khi ledger count=0 mà không policy | Chia 0, NaN hoặc infinite | Có `zero_denominator`/missing policy |
| Coi missing event như 0 booking | Lỗi độ phủ bị hiểu thành suy giảm thật | Theo dõi coverage và completeness |
| Coi tất cả duplicate là lỗi hệ thống nguồn | Có thể là JOIN fan-out ở warehouse | Kiểm tra từng tầng pipeline |
| Dùng timestamp hiện tại cho event quá khứ sau replay | Backfill tạo break ở sai tuần | Giữ `occurred_at` và `ingested_at` riêng |
| Coi W09 đồng thời có release và spike là bằng chứng nhân quả | Campaign/seasonality cũng có thể đổi | Cần control/counterfactual |
| Đổi nhãn metric từ raw events sang bookings mà không đổi query | Người đọc tưởng chỉ đổi chữ | Kiểm tra schema/query/unit và metadata |
| Tin tỷ lệ đã giảm nhưng không kiểm denominator | Conversion có thể đổi vì visitor definition | Báo numerator và denominator song song |
| Gán mọi event có `booking_id` là valid booking | Status cancellation/refund thay đổi eligibility | Theo ledger snapshot/metric policy |
| Báo số đã backfill mà không nói ngày snapshot | Người dùng không lý giải thay đổi lịch sử | Có `as_of_at`/watermark/restatement notes |
| Dùng dữ liệu ví dụ để xác nhận lỗi thực của công ty | Không có chứng cứ production | Luôn gắn nhãn synthetic và yêu cầu owner QA |

## 15. Bài tập tự luyện

**Bài 1–15 và 18–20** dùng **đúng bộ dữ liệu 16 tuần ở mục 3**, ngoại trừ khi đề ghi rõ một **kịch bản riêng**. **Bài 16–17** là tình huống độc lập, không trộn vào ca chính. Người học nên tính trên giấy hoặc chạy SQL/Python/R theo bài rồi mở đáp án.

### Bài 1 — Phân biệt hai loại series

Giải thích sự khác nhau giữa `Y_t` = raw `booking_confirmed` event count và `X_t` = canonical valid booking count. Vì sao raw event count không phải số booking, ngay cả khi `event_id` không trùng?

### Bài 2 — Xác định mốc gãy

Tuần nào bắt đầu migration trong toy? Ngày nào theo `Asia/Ho_Chi_Minh`? Từ W08 sang W09 raw và ledger tăng bao nhiêu?

### Bài 3 — Tổng và mean giai đoạn trước

Tính tổng `X_t,Y_t` của W01–W08 và mean mỗi tuần. Tỷ lệ `Y/X` trước migration là bao nhiêu?

### Bài 4 — Tổng và mean giai đoạn sau

Tính tổng và mean `X_t,Y_t` ở W09–W16. Tính tổng dòng event thêm so với ledger.

### Bài 5 — Tăng trưởng raw và canonical

So pre/post mean: raw tăng bao nhiêu event/tuần và % so với baseline? Ledger tăng bao nhiêu booking/tuần và %? Có được cộng hai % lại không?

### Bài 6 — Phân rã chênh lệch raw

Chứng minh `456=32+424` và `57=4+53`. Tính tỷ lệ **dòng event thừa trong phần tăng raw** và giải thích đây có phải “tác động của release lên demand” không.

### Bài 7 — Các loại duplicate rate

Hậu kỳ có **848** booking canonical và **1.272** event rows. Có **424** dòng extra. Tính (a) extra/unique booking, (b) extra/raw event, và (c) event-per-booking. Giải thích vì sao kết quả khác nhau.

### Bài 8 — Dedup bằng khóa nào?

Một booking có event IDs `ev1-W09-B0001` và `ev2-W09-B0001`, cùng booking ID `W09-B0001`. Tính `COUNT(*)`, `COUNT(DISTINCT event_id)` và `COUNT(DISTINCT booking_id)` cho hai dòng. Khóa nào sửa được raw booking event metric trong giả định toy?

### Bài 9 — SSE với một mean

Tính mean raw trên toàn 16 tuần và SSE khi ép một mean duy nhất; so với SSE hai mean tại `k=8`. Tính mức giảm SSE tuyệt đối và tương đối.

### Bài 10 — SSE trên ledger

Tính mean ledger toàn 16 tuần, SSE một mean, SSE hai mean tại `k=8` và phần giảm SSE. Vì sao không dùng độ lớn SSE raw so với ledger làm chứng minh causal?

### Bài 11 — Ratio và log ratio

Tính `Y_t/X_t` trước và sau W09. Log ratio `\log Y_t-\log X_t` của hai đoạn bằng bao nhiêu? Trường hợp nào phép tính không xác định?

### Bài 12 — Scan khi chưa biết break

Viết thuật toán quét `k=4,\ldots,12`, mỗi đoạn có ít nhất 4 tuần, chọn `argmin SSE(k)`. Vì sao không dùng p-value của một test với `k` được chọn sau khi scan như thể `k` đã biết từ trước?

### Bài 13 — Forecast target mismatch

Baseline dự báo tất cả W09–W16 bằng mean pre raw `102`. Tính MAE khi đánh giá trên raw events hậu kỳ và khi đánh giá trên canonical bookings hậu kỳ. Có thể so hai MAE để nói forecast “cải thiện” không?

### Bài 14 — Cùng tăng nhưng khác câu hỏi

Giả sử Product hỏi: “Release W09 có làm tăng booking thật không?” Hãy nêu ít nhất **bốn nguồn dữ kiện bổ sung** cần xem trước khi trả lời, và nêu vì sao `+4 bookings/tuần` chưa đủ để chứng minh.

### Bài 15 — Đổi mốc nhóm tuần qua ingestion

Một booking có `occurred_at=2026-08-30 22:00+07` nhưng `ingested_at=2026-09-01 01:00+07`. Theo tuần Monday–Sunday, booking thuộc W08 hay W09? Nếu nhóm theo `ingested_at`, sai lệch nào có thể xuất hiện?

### Bài 16 — Mất 20% log (kịch bản riêng)

Một kỳ đầu có 100 booking valid và 100 logged events. Kỳ sau có 100 booking valid nhưng chỉ 80 logged events. Tính raw change và logging ratio change. Kết luận được demand giảm không?

### Bài 17 — Cùng tổng nhưng các ID không khớp (kịch bản riêng)

Ledger có IDs `A,B,C,D`; tracking sau dedup có IDs `A,B,E,F`. Cả hai count đều 4. Hãy tính coverage two-way và giải thích tại sao ratio tổng 1,0 **không chứng minh dữ liệu đúng**.

### Bài 18 — Thiết kế backfill

Bạn cần sửa dashboard đã báo raw events trước đây. Đề xuất ít nhất **sáu bước** để backfill một metric canonical, lưu phiên bản, dual-run và kiểm tra parity mà không xóa lịch sử.

### Bài 19 — Phân biệt detection với causal effect

Một thử nghiệm change-point tìm đúng W09 và cho fit cải thiện 98,81% SSE raw. Như vậy có chứng minh nhu cầu tăng không? Có loại trừ được mọi thay đổi kinh doanh không? Hãy đưa ra kết luận đúng mức.

### Bài 20 — Viết báo cáo 8–10 câu

Viết executive summary gồm: metric và grain, timezone, mốc migration, pre/post raw và ledger, chênh trung bình, extra event count, ratio, giới hạn causal và bước tiếp theo. Không dùng “booking tăng 55,88%” khi đang nói về raw event rows.

## 16. Đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự làm</summary>

**Bài 1.** `Y_t` là **số dòng event `booking_confirmed`** ở thời điểm tuần `t`; `X_t` là **số booking hợp lệ duy nhất theo canonical business ID và ledger ở cùng metric/as-of policy**. Một booking có thể phát hai event với hai `event_id` khác nhau do hai producer, vì thế `COUNT(DISTINCT event_id)` vẫn đếm hai, không phải một. Ở toy, count distinct canonical booking ID sau status reconciliation bằng ledger, nhưng điều ấy phải **được xác minh lại** nếu dùng nguồn thật.

**Bài 2.** Migration từ **W09**, bắt đầu **31/08/2026 00:00+07**, sau W08 bắt đầu 24/08. Raw W08=102, W09=156, chênh **+54 event rows**. Ledger W08=102, W09=104, chênh **+2 bookings**. W09 có **52 extra events**, nên `54=2+52`. Không gán +54 là tăng booking thực.

**Bài 3.** `\sum X_{\mathrm{pre}}=\sum Y_{\mathrm{pre}}=816`. Mỗi kỳ tám tuần, nên mean là **816/8=102** cho cả raw và ledger. `Y/X=816/816=\boxed{1}` tổng kỳ, và **1** ở từng tuần W01–W08.

**Bài 4.** Canonical sau W09: `X=[104,108,102,106,110,104,108,106]`, tổng **848**, mean **106**. Raw `Y=[156,162,153,159,165,156,162,159]`, tổng **1.272**, mean **159**. Dòng extra `1.272-848=\boxed{424}`; mean extra **53/tuần**.

**Bài 5.** Raw mean **102→159**, chênh **+57 event rows/tuần**, relative `57/102≈\boxed{+55,88\%}`. Canonical mean **102→106**, chênh **+4 booking/tuần**, relative `4/102≈\boxed{+3,92\%}`. Không cộng hai tỷ lệ vì là **hai metric trên cùng chuỗi hoạt động**, không phải hai nguồn tăng trưởng độc lập.

**Bài 6.** Raw total change `1.272−816=456`. Canonical total change `848−816=32`. Extra change `424−0=424`. Vậy `456=32+424`. Chia 8: `57=4+53`. Tỷ trọng extra trong phần tăng raw `424/456≈\boxed{92,98\%}`. Đây chỉ là **phân bổ arithmetic change của event count**, không phải kết quả đo tác động release lên số booking thật.

**Bài 7.** (a) `extra/unique=424/848=\boxed{50\%}`, tương ứng **50% booking IDs bị log thêm một event** trong toy. (b) `extra/raw=424/1272=\boxed{33,33\%}` dòng raw là extra. (c) `raw/unique=1272/848=\boxed{1,5}` event rows/booking. Sự khác nhau là **mẫu số 848 vs 1.272** và đơn vị tỷ số.

**Bài 8.** Với hai dòng đã cho, `COUNT(*)=2`, `COUNT(DISTINCT event_id)=2`, `COUNT(DISTINCT booking_id)=1`. Trong toy có business key ổn định và cùng trạng thái nên dedup theo `tenant_id,canonical_booking_id` cho **một business booking**. Production phải phân biệt những event thực sự phản ánh trạng thái/đợt giao dịch khác nhau và kiểm tra authoritative ledger; không xóa raw lineage.

**Bài 9.** Tổng raw cả 16 tuần `816+1.272=2.088`, mean `2.088/16=\boxed{130,5}`. SSE một mean `\boxed{13.152}`. SSE hai mean tại k=8 `48+108=\boxed{156}`. Mức giảm `13.152−156=\boxed{12.996}`, tức `12.996/13.152≈\boxed{98,81\%}`. Sự cải thiện fit lớn chỉ phản ánh **raw break**, không cho biết bản chất kinh doanh.

**Bài 10.** Tổng ledger `816+848=1.664`, mean toàn kỳ `1.664/16=\boxed{104}`. SSE một mean `\boxed{160}`, SSE tách `k=8` là `48+48=\boxed{96}`, giảm `64`, tương đương **40% SSE một mean**. Không so “12.996 SSE raw” và “64 SSE ledger” như xác suất hay causal effect vì chúng đo **hai target, scale và biến thiên khác nhau**.

**Bài 11.** Ratio `Y/X` pre **1,0**, post **1,5**. `\log Y−\log X=\log(Y/X)` bằng **0** pre và `\log 1,5≈\boxed{0,405465}` post. Không xác định nếu `X=0`; log không xác định nếu `Y=0`. Phải có chính sách missing/zero và phân biệt record count 0 thật với mất tracking.

**Bài 12.** Với `k∈\{4,\ldots,12\}`, tính `mean(y_1,\ldots,y_k)` và `mean(y_{k+1},\ldots,y_{16})`, SSE hai đoạn, chọn `k` nhỏ nhất khi có cùng SSE. Toy raw đạt min **k=8**, tức break tại W09, SSE **156**. Nếu chọn `k` sau khi quét, kiểm định đơn với `k` đã biết trước không còn có p-value nguyên vẹn do **selection/multiple testing**; autocorrelation/trend làm giả định càng khó. Dùng phương pháp changepoint và uncertainty phù hợp.

**Bài 13.** Baseline `102`. Raw hậu kỳ `[156,162,153,159,165,156,162,159]`, tất cả trên 102; MAE `(1.272−8×102)/8=\boxed{57}` **events/tuần**. Canonical hậu kỳ `[104,108,102,106,110,104,108,106]`, tất cả ≥102, MAE `(848−8×102)/8=\boxed{4}` **bookings/tuần**. Không thể gọi MAE 4 là mô hình cải thiện so với MAE 57 nếu **target đổi định nghĩa**; trước khi so mô hình phải giữ cùng target và evaluation frame.

**Bài 14.** Cần ít nhất: (1) **canonical ledger booking hợp lệ** với trạng thái/as-of đúng; (2) traffic qualified/eligible visitors và conversion denominator; (3) marketing campaign/exposure và ngày chạy; (4) supply/listing availability và giá; (5) seasonality, ngày lễ và lịch tuần; (6) đối chứng/chế độ rollout của release và ảnh hưởng spillover; (7) dữ liệu missing/duplicate ở cả nguồn tracking và ledger. Chênh +4 bookings/tuần có thể do demand, mix, mùa vụ hoặc noise; **không có counterfactual** cho tác động release.

**Bài 15.** `occurred_at` ngày **30/08 Chủ nhật** thuộc W08 (tuần bắt đầu 24/08); `ingested_at` ngày **01/09 Thứ ba** thuộc W09 (tuần bắt đầu 31/08). Nếu dùng ingestion week, một booking cũ chuyển sang W09, có thể tạo **break giả do backfill hoặc độ trễ nguồn**.

**Bài 16.** Đây là ca độc lập. Raw **100→80**, giảm **20 events**, **−20%**, trong khi canonical booking **100→100**, tăng trưởng **0%**. Logging ratio `1→0,8`, giảm **0,2**. Không kết luận demand giảm từ raw; điều tra consent, sampling, event rename, producer outage, lateness và missing IDs.

**Bài 17.** Ledger `\{A,B,C,D\}`, event `\{A,B,E,F\}`. Count cả hai =4, ratio tổng=1. Nhưng giao tập chỉ có `\{A,B\}`, nghĩa là **2/4=50% ledger IDs tìm thấy trong event**; cũng chỉ **2/4=50% event IDs có trong ledger**. Ledger missing in event `\{C,D\}`; event not in ledger `\{E,F\}`. Hai lỗi bù trừ count, nên **tổng bằng nhau không chứng minh parity**. Kiểm set difference hai chiều.

**Bài 18.** Một phương án: (1) lưu snapshot v1 và metric definition; (2) xác nhận release W09 và producer; (3) kiểm kê raw events, canonical booking IDs, status, event/ingest times; (4) định nghĩa v2 được owner duyệt; (5) backfill pre+post theo v2; (6) đối soát event→ledger hai chiều theo tuần/segment; (7) dual-run, QA ratio/coverage/watermark; (8) công bố thay đổi và so lịch sử v1/v2; (9) đổi dashboard/forecast target sau khi PASS; (10) lưu `backfill_job_id`, as-of/version và rollback. **Không âm thầm sửa các số đã dùng để ra quyết định**.

**Bài 19.** Không. Fit raw SSE giảm 98,81% chứng minh **mô hình two-mean mô tả raw tốt hơn** trong toy; nó không chứng minh nhu cầu tăng. Không được phủ nhận mọi business change: ledger vẫn tăng **102→106 bookings/tuần**, chênh +4. Kết luận đúng mức là **phần lớn cú nhảy raw là measurement artifact của sự kiện ghi trùng**, còn phần chênh canonical và mọi câu hỏi causal cần điều tra riêng.

**Bài 20.** Ví dụ: “Chúng tôi rà chuỗi **16 tuần theo Monday 00:00+07**, phân biệt dòng `booking_confirmed` event với booking hợp lệ duy nhất trong ledger. Từ **W09 (31/08/2026)**, producer mới được thêm vào, và raw count tăng từ bình quân **102 lên 159 events/tuần** (**+55,88%**). Tuy nhiên, canonical valid booking count chỉ tăng từ **102 lên 106 bookings/tuần** (**+3,92%**). Tám tuần sau migration có **1.272 raw events** so với **848 canonical bookings**, chênh **424 dòng ghi nhận thừa**. Đối soát theo tuần xác nhận logging ratio tăng từ **1,00 lên 1,50**, tương đương mỗi booking hậu kỳ trung bình có thêm 0,5 event. Về trung bình, mức tăng raw **+57** gồm **+4** booking canonical và **+53** dòng extra trên một tuần, theo giả định ledger đồng nhất của bộ toy. Một thuật toán scan two-mean tìm split tốt nhất sau W08, nhưng việc phát hiện break không cho phép suy release làm nhu cầu tăng. Cần xác minh authoritative source/ID mapping, event-at vs ingestion-at, backlog/backfill và case mix trong dữ liệu thực trước khi chuyển dashboard sang metric canonical phiên bản mới. Phần tăng booking canonical +4/tuần cần phân tích riêng theo mùa vụ, supply và campaign, không gắn nguyên nhân cho release nếu chưa có đối chứng.”

</details>

## Checklist khi phát hiện structural break trong dữ liệu vận hành

- [ ] Đã phân biệt **business quantity** với **logged events** và **metric definition**.
- [ ] Đã xác định **đơn vị quan sát**: booking, event row, customer, invoice hay order.
- [ ] Đã ghi nguồn authoritative và xác nhận status eligibility/as-of.
- [ ] Đã khóa `tenant_id,canonical_booking_id`, tuần, timezone và calendar convention.
- [ ] Đã phân biệt `occurred_at`, `ingested_at`, `confirmed_at`, `as_of_at`.
- [ ] Đã kiểm tra mức độ hoàn chỉnh của tuần đầu/cuối, data freshness và late arrival.
- [ ] Đã kiểm tra duplicate IDs, missing IDs, mapping và coverage **hai chiều**.
- [ ] Đã kiểm tra client/server/webhook/ETL producer và schema versions.
- [ ] Đã đối chiếu release timeline với break, nhưng không mặc định đó là causal proof.
- [ ] Đã phân loại break có thể do **process, measurement, definition, coverage hoặc composition**.
- [ ] Đã dựng **calendar spine** và không biến missing ingestion thành zero business activity.
- [ ] Đã tính raw/ledger ratio và trường hợp mẫu số 0.
- [ ] Đã tái tạo **816/816** pre và **1.272/848** post trong toy.
- [ ] Đã kiểm tra pre/post means raw **102→159**, ledger **102→106**.
- [ ] Đã đối soát tổng extra **424**, bình quân extra **53/tuần**.
- [ ] Đã đối soát **456=32+424** và **57=4+53**, residual **0**.
- [ ] Đã phân biệt 50% booking IDs duplicated với 33,33% event rows extra.
- [ ] Đã kiểm tra `COUNT(DISTINCT event_id)` không tương đương unique business IDs.
- [ ] Đã đánh dấu W09 **31/08/2026** và kiểm tra ranh giới tuần theo event time.
- [ ] Nếu biết ngày migration, đã xét break như giả thuyết prespecified, không âm thầm scan để chọn kết quả đẹp nhất.
- [ ] Nếu scan ngày chưa biết, đã kiểm minimum segment size và multiple-testing/selection bias.
- [ ] Đã kiểm tra raw SSE **13.152→156** và ledger SSE **160→96** ở split k=8.
- [ ] Đã kiểm tra seasonality, trend, autocorrelation và outliers trước suy luận.
- [ ] Không dùng test p-value như chứng minh nguyên nhân hoặc business growth.
- [ ] Đã phân biệt structural break, data drift và concept/target-definition drift.
- [ ] Đã tránh huấn luyện và backtest dự báo trên **hai metric definitions bị trộn**.
- [ ] Đã dùng evaluation theo thời gian, không random shuffle làm rò rỉ tương lai.
- [ ] Đã công bố metric name/version, event producer change, nguồn ID và data lineage.
- [ ] Đã lưu legacy v1, canonical v2, backfill job và snapshot có thể kiểm toán.
- [ ] Đã dual-run, đối soát cả total lẫn segment và ID set difference.
- [ ] Đã gắn `PASS/INVESTIGATE/BLOCK` với tiêu chí owner phê duyệt.
- [ ] Không tự sửa production bằng hệ số 1,5 khi chưa xác minh coverage/duplicates.
- [ ] Đã xem chênh canonical còn lại **+4 booking/tuần** là câu hỏi business riêng.
- [ ] Không kết luận tác động nhân quả của release nếu thiếu counterfactual đáng tin.
- [ ] Đã phân biệt toàn bộ số liệu giả định với hệ thống thực và chưa chạy Content QA STEP 6.

## Ghi nhớ

**Phát hiện structural break là bước chẩn đoán, không phải kết luận nhân quả.** Trong ca giả định **16 tuần**, raw `booking_confirmed` event count đổi từ **102 lên 159 events/tuần** (**+55,88%**) tại **W09 — 31/08/2026**, nhưng canonical valid bookings theo ledger chỉ đổi **102→106 bookings/tuần** (**+3,92%**). Sau migration, một nửa booking IDs có thêm một event, tạo **424 dòng extra** trong tám tuần; raw/ledger ratio từ **1,0→1,5** và phần chênh raw bình quân **57=4 booking canonical +53 dòng event thừa/tuần**. Quét two-mean tại `k=8` giảm SSE raw **13.152→156**, nhưng thuật toán không biết phân biệt lỗi tracking với thay đổi thị trường: phải **đối soát event IDs, canonical booking IDs, status, ledger, producer, event time và ingestion time**. Nếu đã xác nhận measurement break, hãy tạo **metric canonical có phiên bản, backfill và dual-run có kiểm toán**, đồng thời tiếp tục điều tra phần booking thật thay đổi bằng mô hình phù hợp với seasonality, autocorrelation và dữ liệu đủ maturity. Trong **DATA_ANALYTICS**, mọi khuyến nghị về tăng trưởng hay dự báo cần bắt đầu từ **một chuỗi có định nghĩa ổn định**, không từ một biểu đồ raw trông ấn tượng.







