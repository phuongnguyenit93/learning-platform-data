# Xử lý chuỗi có lịch không đầy đủ hoặc tần suất khác nhau

> **Chương:** Phân tích chuỗi thời gian  
> **Ngữ cảnh dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Một tuần tăng gần 20% hay chỉ là vấn đề dữ liệu?

Trong sản phẩm kết nối khách thuê với đối tác cho thuê tài sản, nhóm phân tích nhận ba nguồn dữ liệu:

- **Số yêu cầu đặt thuê (booking requests):** theo ngày lịch, hệ thống hoạt động **24/7**; có hai ngày không nhận được log vì gián đoạn telemetry.
- **Hoạt động giao tài sản:** có **lịch phục vụ thứ Hai đến thứ Sáu**; cuối tuần không mở ca giao hàng trong hợp đồng minh họa.
- **Chi phí quảng cáo:** từ báo cáo nhà cung cấp chỉ có **tổng tiền theo tuần**, không có dữ liệu chi tiêu từng ngày đáng tin.

Một bản báo cáo nhanh nói: “Tuần thứ hai có **695** booking requests, tuần thứ nhất **580**, vậy demand tăng **19,83%**.”

Phép chia không sai:

\[
\frac{695}{580}-1\approx 19,83\%.
\]

Nhưng **cả hai tổng tuần đều chưa đầy đủ**: tuần 1 mất dữ liệu ngày thứ Năm, tuần 2 mất dữ liệu thứ Tư. **Không được gọi 19,83% là tăng trưởng tuần-over-tuần đã xác nhận**, vì mẫu so sánh có lỗ ở những ngày khác nhau. Nếu lặng lẽ điền 0, bức tranh còn méo hơn.

Bài học tập trung vào quy trình bảo toàn ý nghĩa của dữ liệu thời gian:

**xác định lịch kỳ vọng → phát hiện thiếu/lệch tần suất → phân loại khoảng trống → chuẩn hóa và tổng hợp theo ngữ nghĩa metric → quản lý phương án thay thế → kiểm chứng → báo cáo giới hạn**.

**Toàn bộ tên, ngày, số booking, chi phí, hình thức vận hành, chính sách và kịch bản trong bài là dữ liệu giả định để học, không phải dữ liệu thực tế của Rental App hay một doanh nghiệp cụ thể.**

## 2. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **irregular timestamps** với **calendar gaps**, **không có hoạt động thật**, **không phục vụ theo lịch**, **chưa đủ thời gian trưởng thành** và **mất nguồn dữ liệu**.
2. Xác định **entity, metric, thời gian sự kiện, timezone, lịch kỳ vọng, frequency và grain** trước khi resample.
3. Xây lịch đầy đủ bằng `date_range`/`reindex`, `complete`/date sequence trong R hoặc `generate_series` trong PostgreSQL.
4. Chọn phép tổng hợp đúng cho **flow count, stock/snapshot, rate, duration, monetary flow**.
5. Đọc kết quả resample với **coverage, numerator/denominator và flags**, không tạo 0 giả.
6. Tính weekly count, trung bình ngày, tuần-over-tuần theo điều kiện đủ quan sát; nhận ra bias do thiếu các thứ trong tuần khác nhau.
7. Gắn lịch làm việc cho delivery **Mon–Fri** khác lịch booking **Mon–Sun** và tránh chia tỷ lệ cho ngày không có opportunity.
8. Hòa giải **ad spend tuần** với **bookings ngày** mà không biến khoản tổng tuần thành đo lường chi tiêu hằng ngày được quan sát.
9. Xử lý nguồn timestamp UTC, giờ Việt Nam và thảo luận DST ở các timezone khác.
10. So sánh **interpolation, forward fill, same-weekday proxy, bounds, model-based imputation**, giữ missingness mask và tránh leakage.
11. Xử lý snapshot đo **không đều** bằng **time-weighted average** với thời gian hiệu lực/TTL hợp lý.
12. Thiết kế kiểm định chất lượng, dữ liệu đến muộn, backtest không nhìn tương lai, memo và bài tập có đáp án.

## 3. Hợp đồng đo lường và thời gian của ví dụ

| Trường | Định nghĩa cố định |
| --- | --- |
| Sản phẩm | Nền tảng đặt thuê tài sản; ví dụ chỉ đếm **booking request được xác minh là hợp lệ** |
| `request_id` | Một mã duy nhất cho một yêu cầu; một user có thể nhiều requests |
| Đơn vị booking flow | **Số requests phát sinh trong ngày lịch địa phương** (count/day), không phải số users hoặc GBV |
| Thời gian nghiên cứu | **2026-11-02 00:00+07** đến trước **2026-11-16 00:00+07** |
| Timezone nghiệp vụ | `Asia/Ho_Chi_Minh` |
| Lịch booking kỳ vọng | **14/14 ngày lịch**, kể cả thứ Bảy/Chủ nhật |
| Lịch giao nhận kỳ vọng | **10 ngày làm việc**, thứ Hai–thứ Sáu; **4 ngày cuối tuần không mở ca** |
| Chi phí quảng cáo | Báo cáo ở grain **tuần thứ Hai–Chủ nhật**, đơn vị VND/tuần |
| Trạng thái dữ liệu booking | **12 ngày có chứng cứ đầy đủ**, trong đó **một ngày có số 0 thật**; **2 ngày thiếu do nguồn** |
| Ngày thiếu booking | **05/11/2026 (Thứ Năm)**, **11/11/2026 (Thứ Tư)** |
| Ngày booking bằng 0 được xác minh | **08/11/2026 (Chủ nhật)**, do bảng authoritative thứ hai xác nhận không có yêu cầu |
| Date-as-of báo cáo | **2026-12-01 00:00+07**, giả định đã qua horizon của các nguồn cần đối soát nhưng sự cố telemetry 2 ngày **chưa được khôi phục** |
| Phạm vi ví dụ | Đếm booking flow, giao hàng lịch business, tỷ lệ on-time/đã giao và ad spend theo tuần; không suy CAC, causal uplift hay lãi từ những con số này |

**Lưu ý về thời gian:** ví dụ nằm trong quá khứ so với ngày tạo bài, nhưng dữ liệu ở đây hoàn toàn tự dựng. `data_as_of` là **mốc giả định để đóng snapshot**, không phải xác nhận rằng pipeline thật đã đầy đủ.

### Hai cấp “đầy đủ” khác nhau

- **Timeline complete:** lịch có đủ 14 dòng, mỗi dòng đại diện một ngày.
- **Measurement complete:** biết đúng số booking của 14/14 ngày.

Trong ca, có thể **dựng đủ 14 dòng timeline** nhưng chỉ **12/14 ngày có số liệu thực**. Chỉ `reindex` thành đủ ngày **không sửa được việc mất log**.

## 4. Bảng dữ kiện nguồn: 14 ngày với ba tần suất khác nhau

Bảng sử dụng ký hiệu:

- **“Không rõ”**: ngày phải được quan sát nhưng dữ liệu booking bị mất; giữ **NA**, không gán 0.
- **“0 xác minh”**: dữ liệu booking vẫn đầy đủ và authoritative ledger xác nhận không có booking.
- **“Đóng lịch”**: ca giao hàng không hoạt động theo hợp đồng, không phải lỗi nguồn.
- `scheduled/delivered/on_time` chỉ ghi cho **ngày có ca giao hàng**.

| Ngày Việt Nam | Thứ | Booking requests | Giao dự kiến | Giao thực tế | Giao đúng hạn | Lịch giao |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **02/11/2026** | Hai | **100** | 60 | 54 | 50 | Mở |
| **03/11/2026** | Ba | **120** | 70 | 61 | 56 | Mở |
| **04/11/2026** | Tư | **130** | 75 | 64 | 60 | Mở |
| **05/11/2026** | Năm | **Không rõ (NA)** | 78 | 66 | 63 | Mở |
| **06/11/2026** | Sáu | **150** | 80 | 72 | 68 | Mở |
| **07/11/2026** | Bảy | **80** | — | — | — | Đóng lịch |
| **08/11/2026** | CN | **0 xác minh** | — | — | — | Đóng lịch |
| **09/11/2026** | Hai | **110** | 65 | 58 | 55 | Mở |
| **10/11/2026** | Ba | **125** | 72 | 65 | 60 | Mở |
| **11/11/2026** | Tư | **Không rõ (NA)** | 78 | 70 | 66 | Mở |
| **12/11/2026** | Năm | **140** | 80 | 71 | 68 | Mở |
| **13/11/2026** | Sáu | **160** | 84 | 74 | 70 | Mở |
| **14/11/2026** | Bảy | **90** | — | — | — | Đóng lịch |
| **15/11/2026** | CN | **70** | — | — | — | Đóng lịch |

**Hai nguồn tuần độc lập:**

| Tuần nghiệp vụ | Cửa sổ nửa mở +07 | Chi phí ads (VND) | Tần suất nguồn |
| --- | --- | ---: | --- |
| **W1** | [02/11 00:00, 09/11 00:00) | **7.000.000** | Theo **tuần** |
| **W2** | [09/11 00:00, 16/11 00:00) | **9.000.000** | Theo **tuần** |
| **Tổng** | 14 ngày | **16.000.000** | Tổng hai tuần |

Chi phí quảng cáo theo tuần được đo đầy đủ trong ví dụ; **không** vì booking ngày 05/11 bị missing mà chi phí ads tuần 1 trở thành missing. Ngược lại, không dùng báo cáo ads để tự phỏng đoán số bookings mất.

**Đếm giao hàng giữa hai tuần không nhất thiết đi kèm requests tạo trong cùng ngày.** Một đơn đặt hôm trước có thể giao hôm sau. Vì vậy không tính “booking-to-delivery conversion” bằng cách lấy `delivered_today/bookings_created_today` mà chưa có join cohort/order-level đúng lifecycle.

## 5. Bốn loại khoảng trống bắt buộc phân biệt

| Nhãn chất lượng | Mô tả | Ví dụ | Xử lý thường phù hợp |
| --- | --- | --- | --- |
| **OBSERVED_VALUE** | Có bằng chứng thực đo và dữ liệu đúng ngày | Booking ngày 02/11 = 100 | Giữ giá trị |
| **CONFIRMED_ZERO** | Nguồn đủ dữ liệu và sự kiện thật bằng 0 | Booking ngày 08/11 = 0 | Giữ **0**, không thành NA |
| **SOURCE_GAP / UNKNOWN** | Ngày cần đo nhưng mất log/ETL | Booking 05/11, 11/11 | Giữ **NA**, báo thiếu; backfill từ nguồn |
| **STRUCTURAL_NOT_APPLICABLE** | Theo lịch, phép đo **không áp dụng** | Ca giao cuối tuần đóng, không có scheduled opportunities | Giữ trạng thái không áp dụng; tính tổng 0 **chỉ nếu metric flow phù hợp** |
| **NOT_MATURE_YET** | Đơn/chu kỳ chưa đủ thời gian hoàn thành | Tỷ lệ hoàn tiền 14 ngày của booking vừa tạo | Loại khỏi phân tích final hoặc báo provisional |
| **NOT_COLLECTED_BY_DESIGN** | Nguồn chỉ báo theo tuần, không tồn tại ngày thực | Ads weekly 7m/9m | Giữ tuần; daily allocation phải gắn nhãn mô hình |
| **DATA_ERROR / QUARANTINED** | Timestamp sai, negative count, trùng key | Một request có 2 bản ghi canonical | Sửa nguồn trước tổng hợp |

“**Không có hàng trong bảng**” **chưa cho biết** thuộc trạng thái nào. Nếu mỗi ngày hệ thống luôn ghi một row kể cả 0, thiếu row đáng nghi là gap. Nếu nguồn là **sparse event log hoàn chỉnh**, không có event trong ngày đôi khi có nghĩa **0 thật** — nhưng chỉ sau khi xác nhận log ingestion và window của ngày ấy đã đủ.

### Cách biểu diễn chuẩn trong curated table

Nên có cả:

`date_local, value, expected_to_observe, observed, data_status, source_watermark, is_mature, metric_definition_version`.

**Không dùng duy nhất một cột `value` với NA và 0** để suy ra tại sao thiếu. Đồng thời đừng tạo `is_missing = (value==0)`: 0 có thể là **quan sát thật có ý nghĩa kinh doanh**.

## 6. “Không thấy ngày” khác “ngày có số 0”: tác động định lượng

Trong 14 ngày, giá trị booking được quan sát:

\[
100+120+130+150+80+0+110+125+140+160+90+70
=\boxed{1.275\ \mathrm{requests}}.
\]

**1.275 là tổng quan sát của 12 ngày**, **không phải tổng đầy đủ của 14 ngày**.

- Có **12** ngày booking có giá trị thật.
- Có **2** ngày mất nguồn: 05/11 và 11/11.
- Một trong 12 ngày là **0 có chứng cứ**.

Tỷ lệ coverage theo ngày:

\[
\boxed{\mathrm{Coverage}=\frac{12}{14}\approx85,71\%.}
\]

Missing rate:

\[
\boxed{\mathrm{MissingRate}=\frac{2}{14}\approx14,29\%.}
\]

Vì vậy, **14,29%** số ngày lịch kỳ vọng đang thiếu booking count; đây là lỗi đo lường cần xử lý, không phải tỷ lệ ngày hoạt động có demand bằng 0.

Trung bình trên **ngày quan sát**:

\[
\bar y_{\mathrm{observed}}=\frac{1.275}{12}
=\boxed{106,25\ \mathrm{requests/observed\ day}}.
\]

Nếu sai lầm điền 0 cho hai ngày không biết:

\[
\bar y_{\mathrm{fill0}}=\frac{1.275}{14}
\approx\boxed{91,07\ \mathrm{requests/calendar\ day}}.
\]

Hai kết quả khác nhau **15,18 requests/ngày**. **91,07 không thể coi là mức trung bình thật trên 14 ngày**, vì hai ngày bị mất không có bằng chứng là 0.

**106,25 cũng không tự là ước lượng không thiên lệch của trung bình 14 ngày.** Nếu telemetry mất vào ngày lưu lượng cao, trung bình trên ngày quan sát bị lệch thấp; nếu mất vào ngày lưu lượng thấp, bị lệch cao.

## 7. Một lịch đầy đủ không phải dữ liệu đã được khôi phục

Dựng đủ 14 ngày từ 02 đến 15/11 giúp phát hiện chính xác hai khoảng không có quan sát, nhưng **không xác định số bookings thực** của hai ngày. Trình tự đúng:

1. Tạo index ngày **theo timezone nghiệp vụ**.
2. Tổng hợp events thành một row/ngày tại grain chuẩn trước.
3. `LEFT JOIN`/reindex số liệu vào lịch.
4. Phân loại row theo **lịch nguồn** và **data completeness watermark**.
5. Giữ `NaN` cho ngày missing chưa recover.
6. Nếu dashboard cần chỉ số final, **không chốt tổng tuần đầy đủ** khi thiếu daily observations.
7. Nếu forecast hoặc thử sensitivity, tạo **cột ước lượng riêng** và lưu `imputation_method`, không ghi đè actual.

Sơ đồ quyết định:

~~~mermaid
flowchart TD
    A["Một ô thời gian không có bản ghi"] --> B{"Nguồn có bắt buộc ghi nhận kỳ này?"}
    B -->|Không| C["STRUCTURAL / NOT COLLECTED BY DESIGN"]
    B -->|Có| D{"Nguồn hoàn chỉnh tới sau cuối kỳ?"}
    D -->|Chưa| E["NOT MATURE hoặc INGESTION PENDING"]
    D -->|Rồi| F{"Có bằng chứng không phát sinh?"}
    F -->|Có| G["CONFIRMED ZERO = 0"]
    F -->|Không| H["SOURCE GAP = NA; điều tra/backfill"]
    H --> I["Không tự điền 0 vào actual"]
~~~

**Cảnh báo:** nguồn có watermark chạy qua thời điểm kết thúc ngày **không đủ chứng minh mọi partition/job đều hoàn thành**; cần SLA ingestion, reconcile event counts, schema validation và audit trail.

## 8. Ngày làm việc của fulfillment không giống lịch booking 24/7

Theo hợp đồng giả định, booking có thể được tạo **7 ngày/tuần**, còn ca giao hàng chỉ mở **thứ Hai–thứ Sáu**. Trên mỗi ngày:

\[
\mathrm{BusinessDay}(d)=
\begin{cases}
1,& d\text{ là thứ Hai đến thứ Sáu theo lịch phục vụ};\\
0,& d\text{ là cuối tuần trong ca.}
\end{cases}
\]

Nếu thứ Bảy/Chủ nhật không có ca giao, có thể tính **tổng số deliveries thực sự xảy ra = 0** *nếu* quy trình xác nhận hoàn toàn không giao vào ngày đó. Tuy nhiên, tỷ lệ “đúng hạn trên số ca scheduled” lúc cuối tuần có mẫu số **0**, nên phải ghi **N/A**, không là 0% hoặc 100%.

Ngược lại, ngày 08/11 là Chủ nhật nhưng **booking 0 được xác minh**; ngày 15/11 cũng Chủ nhật nhưng **booking 70**. **Không được đổi ngày cuối tuần của booking thành structural closed** chỉ vì fulfillment đóng lịch.

Lịch phục vụ thực tế còn có thể chịu:

- Ngày lễ tại từng địa phương.
- Ca đặc biệt, mở rộng cuối tuần hoặc lịch riêng theo đối tác.
- Thay đổi giờ mùa vụ, blackout và cutoff booking.
- Đơn giao ngoài lịch theo điều kiện ngoại lệ.
- Cơ hội giao chỉ tồn tại sau khi khách đã xác nhận và thanh toán.

Trong sản phẩm thật, lưu lịch từ **service calendar có version, vùng địa lý và partner**, không dựa duy nhất vào `weekday<5`.

## 9. Tổng hợp fulfillment theo **ngày hoạt động** và tỷ lệ on-time

Từ đúng **10 ngày có ca giao**, bảng nguồn cho hai tuần:

| Tuần | Scheduled | Delivered | On-time delivered | Tỷ lệ on-time / delivered |
| --- | ---: | ---: | ---: | ---: |
| **W1** | **363** | **317** | **297** | **93,69%** |
| **W2** | **379** | **338** | **319** | **94,38%** |
| **Tổng** | **742** | **655** | **616** | **94,05%** |

Tính:

\[
\mathrm{OnTimeRate}_{W1}=\frac{297}{317}
\approx\boxed{93,69\%}.
\]

\[
\mathrm{OnTimeRate}_{W2}=\frac{319}{338}
\approx\boxed{94,38\%}.
\]

\[
\boxed{\mathrm{OnTimeRate}_{2weeks}=\frac{616}{655}\approx94,05\%.}
\]

**Không lấy trung bình đơn giản của 10 tỷ lệ on-time theo ngày** nếu muốn tỷ lệ của toàn bộ deliveries, vì số deliveries mỗi ngày khác nhau. Cần cộng numerator/denominator trước.

**Không tính 616/742 rồi gọi là on-time rate trên delivered**. \(\frac{616}{742}\approx83,02\%\) là một metric khác: số giao đúng hạn chia **số lịch giao đã được lên lịch**. Cả hai có thể hợp lệ nhưng cần **đặt tên và giải thích mẫu số** riêng.

## 10. Tổng ads theo tuần không tự sinh dữ liệu ads theo ngày

Báo cáo nguồn:

\[
\mathrm{Spend}_{W1}=\boxed{7.000.000\ \mathrm{VND}},
\quad
\mathrm{Spend}_{W2}=\boxed{9.000.000\ \mathrm{VND}}.
\]

\[
\mathrm{Spend}_{2weeks}=16.000.000.
\]

Vì nguồn **chỉ có cấp tuần**, không thể biết chính xác advertiser đã chi bao nhiêu vào 05/11 hoặc 11/11. Có thể giả định phân bổ đều **để lập forecast hoặc phân bổ chi phí**, nhưng cần gắn nhãn:

\[
\mathrm{ModeledDailySpend}_{W1}
=\frac{7.000.000}{7}
=\boxed{1.000.000\ \mathrm{VND/ngày}}.
\]

\[
\mathrm{ModeledDailySpend}_{W2}
=\frac{9.000.000}{7}
\approx\boxed{1.285.714,29\ \mathrm{VND/ngày}}.
\]

Đây là **allocation**, không phải số ads thực mỗi ngày. Tổng allocation phải khớp nguồn tuần; nếu chia tiền nguyên đồng, cần phân bổ phần dư bằng quy tắc rõ ràng.

Không dùng daily allocation này cộng với booking count để chứng minh “chi ads ngày nào tạo bookings ngày đó”: ad exposures, chuyển đổi trễ và causal attribution chưa được đo.

### Một tỷ lệ chỉ nên báo kèm caveat

Với **kịch bản điền bookings theo cùng thứ** (sẽ trình bày sau), ta có weekly bookings mô phỏng W1 **720**, W2 **825**. Khi đó có thể tính:

\[
\frac{7.000.000}{720}\approx\boxed{9.722,22\ \text{VND/booking request}},
\]

\[
\frac{9.000.000}{825}\approx\boxed{10.909,09\ \text{VND/booking request}}.
\]

Nhưng đây **không phải CAC**: booking request có thể do organic, paid, returning users và một user có thể tạo nhiều requests. Đồng thời denominator 720/825 là **kết quả kịch bản**, không actual đủ dữ liệu.

## 11. Chuỗi count, stock, rate, snapshot: chọn phép tổng hợp nào?

| Loại metric | Ví dụ | Daily → weekly | Lỗi hay gặp |
| --- | --- | --- | --- |
| **Flow/count** | Booking requests mới, deliveries hoàn tất | **SUM**, nhưng yêu cầu các ngày cần đo đã đủ | `sum(skipna=True)` trên tuần thiếu rồi gọi final |
| **Money flow** | Phí phát sinh/ngày, refunds/ngày | **SUM** theo service/posted definition được chốt | Cộng tiền thu hộ như revenue, cộng trùng reversal |
| **Stock/level** | Active listings tại một thời điểm, tồn kho cuối ngày | **Giá trị snapshot cuối kỳ/điểm thời gian**, có freshness check | Cộng 7 snapshot thành weekly “listings” |
| **Rate** | On-time share, conversion | **SUM numerator / SUM denominator** | Trung bình các rate khi mẫu số khác |
| **Average duration** | Phút chờ giao | Tổng thời lượng / số lượt đúng population; hoặc weighted mean | Trung bình các nhóm không cân theo lượt |
| **Irregularly sampled level** | Queue length/latency sensor | **Time-weighted average** với khoảng hiệu lực hợp lệ | `mean` trên samples không đều thời gian |
| **Unique entities** | Unique active users | **COUNT DISTINCT** trên union IDs, không cộng unique daily | SUM daily uniques thành weekly uniques |
| **Percentile** | p95 giao trễ | Ghép event-level samples rồi tính p95, hoặc dùng sketch mergeable | Trung bình daily p95 |
| **Weekly-only source** | Ads weekly total | Giữ weekly; nếu cần daily phải allocate có provenance | Coi allocation như actual |

**Không có một lệnh `resample().sum()` đúng cho mọi chuỗi thời gian.** Phải chốt metric algebra và source completeness trước khi dùng code.

## 12. Resampling và upsampling khác nhau về tính nhận dạng

- **Downsample**: từ ngày lên tuần/tháng, giảm tần suất. Với booking flow, có thể tổng hợp nếu **đủ ngày**; với stock, cần snapshot cuối và freshness.
- **Upsample**: từ tuần lên ngày/giờ, tăng số điểm theo thời gian. Chỉ từ total tuần **không xác định được phân phối từng ngày**. Muốn daily estimate phải thêm giả định hoặc nguồn dữ liệu bổ sung.
- **Align multiple frequencies**: thường ưu tiên **tần suất thô nhất phù hợp câu hỏi** (ở đây tuần) để đối chiếu booking và ads, hoặc mô hình phân bổ daily có gắn tag modeled.
- **Irregularize**: không phải lỗi nếu bản chất nguồn là event stream không đều; chỉ cần tạo buckets theo nhu cầu đo và biết ingestion hoàn chỉnh.
- **As-of join**: gắn snapshot/điều kiện gần nhất **trước** event, nhưng cần `max_age` và cấm vô tình lấy thông tin tương lai.

**Nguyên tắc:** từ dữ liệu weekly spend, không thể suy exact daily spend nếu không có quy tắc phân bổ hoặc quan sát khác. Việc có 7 dòng daily sau `ffill` không chứng minh nguồn thật đã có 7 measurements.
## 13. Tính đúng hai tổng tuần: **cả hai đều chưa hoàn chỉnh**

Đặt tuần nghiệp vụ:

- W1: thứ Hai **02/11** đến hết Chủ nhật **08/11**.
- W2: thứ Hai **09/11** đến hết Chủ nhật **15/11**.

Tổng số booking được quan sát, tức **partial observed sums**:

\[
\begin{aligned}
\mathrm{ObservedSum}_{W1}
&=100+120+130+\mathrm{NA}+150+80+0\\
&=\boxed{580\ \mathrm{known\ requests}},
\end{aligned}
\]

\[
\begin{aligned}
\mathrm{ObservedSum}_{W2}
&=110+125+\mathrm{NA}+140+160+90+70\\
&=\boxed{695\ \mathrm{known\ requests}}.
\end{aligned}
\]

Ở đây **NA không tham gia phép cộng các giá trị đã biết**, nhưng kết quả **không phải weekly complete total**.

| Chỉ số | W1 | W2 | Có thể kết luận? |
| --- | ---: | ---: | --- |
| Số ngày theo lịch | **7** | **7** | Cửa sổ so sánh cùng dài |
| Số ngày booking đã quan sát | **6** | **6** | Đã đủ **85,71%** mỗi tuần |
| Ngày missing | **05/11 (Năm)** | **11/11 (Tư)** | Day-of-week missing khác nhau |
| Tổng các ngày đã biết | **580** | **695** | **Chỉ partial observed sums** |
| Trung bình trên ngày **đã quan sát** | **96,67** | **115,83** | Có thể ghi nhãn observed-day only |
| Tổng tuần chính thức từ daily feed | **NA / provisional** | **NA / provisional** | **Chưa đủ 7/7 ngày** |
| Weekly bookings đã được Finance/Ops xác nhận độc lập | **Không có trong dữ kiện** | **Không có trong dữ kiện** | Không thể thay thế dữ liệu thiếu |

Tỷ số hai partial sums:

\[
\frac{695}{580}-1=\boxed{+19,83\%}
\]

chỉ là **chênh lệch giữa những phần đã quan sát**, **không phải WoW demand đã được xác minh**. W1 mất thứ Năm, W2 mất thứ Tư; nếu hành vi đặt thuê khác nhau theo thứ, việc “mỗi tuần đều thiếu đúng một ngày” **không bảo đảm bias triệt tiêu**.

### Một quy tắc công bố có trách nhiệm

**Không công bố con số WoW final** nếu:

\[
\mathrm{ValidDailyObservations}<\mathrm{ExpectedDailyObservations}
\]

cho bất kỳ tuần nào, trừ khi có **nguồn tổng tuần authoritative độc lập** hoặc một **ước lượng có phương pháp** được ghi rõ. Nên báo **coverage 6/7 mỗi tuần**, unknown dates và kế hoạch backfill.

## 14. Điền 0 không phải cách giải quyết missingness

Hai ngày bị mất source log có thể đã có booking; việc điền 0 sẽ dẫn đến:

- **W1=580, W2=695** được hiển thị như full-week totals dù không đúng.
- Tổng 14 ngày = **1.275** bị hiểu là số booking đầy đủ, thay vì **lower bound biết được** nếu bookings không âm.
- Daily average = **91,07** trên 14 ngày, giảm so với **106,25** trên 12 ngày có quan sát.
- Những ngày mất nguồn trở thành “sụt giảm demand” giả, có thể gây cảnh báo anomaly.
- Các mô hình có thể học **ngày hệ thống lỗi** như ngày khách ngừng đặt hàng.

Nếu source bị mất vào ngày lượng booking **cao hơn thường lệ**, điền 0 gây thiên lệch thấp đặc biệt nghiêm trọng.

**Điền 0 chỉ hợp lệ khi có bằng chứng 0 thật và metric phù hợp**. Ngày 08/11 là 0 thật được xác minh; không được đổi thành NA hoặc tự “smooth” bỏ 0 này nếu đang báo actual.

### Nguyên tắc thiếu trước, dự đoán sau

- Cột `bookings_actual` chứa **NA** ở 05/11 và 11/11.
- Cột `bookings_estimated` chứa giá trị mô hình nếu được dùng.
- Cột `is_imputed` và `imputation_method` cho biết trạng thái.
- Cột `source_quality` xác nhận đủ hay chưa.
- Dashboard **final reported count** chỉ dùng actual hoặc nguồn authoritative recovered; KPI forecast có thể dùng estimated nhưng **không ghi đè actual**.

## 15. Sensitivity: dùng cùng thứ trong tuần làm **kịch bản**, không gọi actual

Một ví dụ đơn giản để **minh họa độ nhạy**, không phải khuyến nghị imputation chuẩn:

- 05/11 (thứ Năm tuần 1) không có booking count; lấy **140** từ thứ Năm **12/11** của tuần 2 làm **proxy**.
- 11/11 (thứ Tư tuần 2) không có count; lấy **130** từ thứ Tư **04/11** của tuần 1 làm **proxy**.

Đây là **hai số được giả định để phân tích độ nhạy**. Chúng không được khôi phục từ backend.

Khi đó:

\[
\mathrm{ScenarioTotal}_{W1}=580+140=\boxed{720}.
\]

\[
\mathrm{ScenarioTotal}_{W2}=695+130=\boxed{825}.
\]

\[
\mathrm{ScenarioWoW}
=\frac{825}{720}-1
=\boxed{14,58\%}.
\]

Tổng 14 ngày trong kịch bản:

\[
720+825=\boxed{1.545}.
\]

Trung bình ngày lịch trong kịch bản:

\[
\frac{1.545}{14}\approx\boxed{110,36\ \mathrm{requests/day}}.
\]

So sánh:

| Cách xử lý | W1 | W2 | Chênh W2/W1 |
| --- | ---: | ---: | --- |
| **Chỉ cộng ngày có số (partial)** | **580** | **695** | **+19,83%** trên partial sums, không dùng làm WoW final |
| **Ngây thơ fill missing=0** | **580** | **695** | **+19,83%** bị gắn nhãn final sai |
| **Kịch bản same-weekday proxy** | **720** | **825** | **+14,58%**, *ước lượng giả định* |
| **Backfill authoritative thực tế** | **Chưa biết** | **Chưa biết** | **Chưa xác định** |

**Cảnh báo leakage:** proxy 05/11 dùng dữ liệu từ **12/11**, tức **tương lai** so với thời điểm cần ước lượng 05/11. Kịch bản này được dùng để **nhìn lại và mô phỏng**, **không** được dùng trong dự báo online hay đánh giá backtest tại 05/11 nếu khi đó chưa biết 12/11. Nếu huấn luyện mô hình, chọn kỹ thuật imputation chỉ dựa trên thông tin có sẵn **tại forecast origin**, hoặc mô phỏng đúng information set.

**Giới hạn thống kê:** chỉ có hai tuần nên same-weekday proxy cực yếu; 0 thật vào Chủ nhật tuần 1 và 70 vào Chủ nhật tuần 2 cho thấy demand có thể đổi đáng kể ngay ở cùng một thứ.

## 16. Bounds với một giả định rõ: booking missing từ 0 đến 200/ngày

Nếu **giả định mô hình** rằng từng ngày mất nguồn có số booking trong đoạn \([0,200]\) — không phải bound được chứng minh từ dữ liệu — ta có:

\[
580\le T_{W1}\le 780,\qquad
695\le T_{W2}\le 895.
\]

WoW nhỏ nhất khi W2 ở lower bound và W1 ở upper bound:

\[
\mathrm{WoW}_{min}
=\frac{695}{780}-1
\approx\boxed{-10,90\%}.
\]

WoW lớn nhất khi W2 ở upper bound và W1 ở lower bound:

\[
\mathrm{WoW}_{max}
=\frac{895}{580}-1
\approx\boxed{+54,31\%}.
\]

Do đó với bound giả định:

\[
\boxed{\mathrm{WoW}\in[-10,90\%;+54,31\%].}
\]

**Đây không phải CI 95%, không phải prediction interval được ước lượng và không có xác suất cho mỗi điểm.** Đây là **vùng giá trị có thể xảy ra theo giới hạn 0–200 do người phân tích áp đặt**.

Nếu backend không có upper bound đáng tin, việc dùng “200” có thể quá chặt hoặc quá rộng. Hãy nói rõ **không xác định** thay vì giả vờ có độ chính xác.

### Vì sao lower bound theo count vẫn có nghĩa?

Với booking count không âm, observed W1=580 và W2=695 là **lower bounds** của weekly totals nếu không có invalid/duplicate values. Nhưng **tỷ lệ tăng trưởng không có lower bound đơn giản 19,83%**, vì denominator tuần 1 chưa biết.

## 17. Chọn phương pháp xử lý missing theo cơ chế thiếu

Có ba kiểu suy nghĩ phổ biến:

- **MCAR (Missing Completely At Random)**: thiếu độc lập với giá trị và các yếu tố khác. Rất mạnh, hiếm khi được chứng minh từ telemetry production.
- **MAR (Missing At Random, có điều kiện)**: thiếu có thể phụ thuộc biến quan sát như ngày, app version, khu vực, loại sự kiện, nhưng sau điều kiện hóa không còn phụ thuộc giá trị thực chưa thấy.
- **MNAR (Missing Not At Random)**: xác suất thiếu vẫn liên quan đến giá trị không quan sát, ví dụ peak traffic làm hệ thống log quá tải và mất nhiều events đúng lúc bookings tăng.

Đây là **khung đánh giá giả định**, không có công cụ nào nhìn vào hai ô NA rồi khẳng định chúng MCAR hay MAR. Cần log ETL, watermark, gateway request counters, ingestion traces, traffic proxy và điều tra root cause.

| Phương pháp | Phù hợp khi | Rủi ro |
| --- | --- | --- |
| **Backfill từ nguồn authoritative** | Có ledger/replay event đủ quyền và stable IDs | Ưu tiên; vẫn phải reconcile duplicate và late events |
| **Không điền, báo coverage và partial/bound** | Báo cáo cần chính xác, thiếu ít nhưng quan trọng | Không có full-week trend final; phản ánh đúng bất định |
| **Confirmed zero fill** | Có bằng chứng từ hệ thống khỏe mạnh rằng đúng 0 | Không dùng cho source outages |
| **Same-weekday proxy** | Phân tích sensitivity hoặc baseline seasonality đủ lịch sử | Hai tuần là quá ít; trend/holiday khác; có thể nhìn tương lai |
| **Linear/time interpolation** | Biến liên tục thay đổi trơn, nội suy bên trong khoảng biết | Booking counts có spikes và weekly seasonality, không phù hợp mặc định |
| **Forward fill (ffill)** | Stock/stepwise state không đổi cho tới event mới, với TTL | Có thể kéo dài giá trị đã hết hiệu lực; không dành cho flow count |
| **Regression/state-space/seasonal model** | Có đủ lịch sử, covariates và validation | Model risk, interval uncertainty, leakage và MNAR |
| **Multiple imputation** | Cần truyền bất định downstream, giả định thiếu phù hợp | Không phải thay thế dữ liệu thật; cần sensitivity và pool đúng |

**Nguyên tắc chọn kỹ thuật:** trước hết có thể **khôi phục từ nguồn thật không?** Nếu có, đó là lựa chọn mạnh nhất. Nếu không, xử lý thiếu phải theo mục đích: dashboard actual, exploratory segmentation, forecasting hay experiment inference.

## 18. Khi nào `ffill` hợp lý và khi nào nguy hiểm?

**Hợp lý có điều kiện:** chuỗi `active_listing_count` là một stock được đo lúc 00:00, nguồn phát thay đổi khi listing được bật/tắt; có thể **giữ trạng thái gần nhất** trong một khoảng ngắn **nếu** event stream đầy đủ và chưa quá TTL.

**Sai:** booking count ngày 05/11 bị missing, rồi `ffill` từ 04/11=130, như thể số booking một ngày độc lập vẫn giữ nguyên ngày sau. Booking là **flow**, không phải trạng thái.

**Sai khác:** kéo `weekly_ads_spend=7m` vào từng ngày bằng `ffill`, rồi cộng 7 ngày để thành **49 triệu**. Weekly total **7 triệu** đại diện toàn tuần; dùng `ffill` có thể hữu ích để gắn **ngữ cảnh week-level** vào mỗi row daily, nhưng tuyệt đối không **SUM** các giá trị lặp ấy như daily spend.

### Quy tắc TTL khi giữ snapshot

Một snapshot ngày 01 có thể được dùng đến ngày 02 nếu policy cho phép **tuổi tối đa 24h**, nhưng đến ngày 07 vẫn dùng y nguyên sẽ tạo false stability. Tạo `source_timestamp`, `age_seconds` và `is_stale` để chặn look-through quá lâu.

## 19. Interpolation không phải phép đo và có thể bẻ cong peak

Ví dụ nhiệt độ môi trường từ sensor đo ở 09:00 và 09:10 thường có thể nội suy để ước lượng 09:05 dưới giả định trơn trong khoảng. Nhưng lượng booking requests lúc 09:05 có thể bất ngờ tăng do campaign, sự kiện app, outage hoặc bot traffic; phép nội suy tuyến tính không bảo đảm đúng.

Với count:

- Nếu dùng **interpolation** chỉ để phục vụ mô hình trend dài hạn, lưu riêng `estimated_count` và kiểm sensitivity.
- **Không** phân phối lại một ngày count thiếu bằng trung bình hai ngày kề như thể đó là actual.
- Không dùng dữ liệu ở **sau forecast origin** khi tạo features/training/test ở quá khứ.
- Không tự làm tròn số dự báo xuống 0 vì count không thể âm mà bỏ đánh giá distribution/uncertainty.
- Nếu biết missingness trùng downtime tại peak demand, phải đánh giá **MNAR** hoặc sensitivity đặc biệt.

Để phát hiện anomaly ngày 08/11=0, giữ nó là **0 thật** và kiểm business context, **không tự xóa** vì zero làm biểu đồ kém mượt.

## 20. Chuỗi đo không đều theo giờ: trung bình samples có thể sai

Không phải tất cả time series có timestamps cách đều nhau. Ví dụ một sensor hàng đợi xử lý rental requests chỉ phát đo khi có event/thay đổi:

| Timestamp +07 | Độ dài hàng đợi quan sát |
| --- | ---: |
| **02/11 09:00** | **8** |
| **02/11 09:10** | **20** |
| **02/11 10:00** | **4** |

Mục tiêu: thống kê **thời gian từ 09:00 đến 11:30**, dài **150 phút**. Trung bình sample đơn thuần:

\[
\bar q_{\mathrm{sample}}=\frac{8+20+4}{3}
=\boxed{10,67}.
\]

Nhưng samples không đều. Nếu dùng mô hình **giá trị giữ từ phép đo cuối tới phép đo tiếp theo**, và cứ giữ cả khi sensor im lặng:

- 09:00–09:10: 10 phút ở 8.
- 09:10–10:00: 50 phút ở 20.
- 10:00–11:30: 90 phút ở 4.

\[
\bar q_{\mathrm{unboundedHold}}
=\frac{8(10)+20(50)+4(90)}{150}
=\boxed{9,60}.
\]

Con số **9,60** khác **10,67**, nhưng yêu cầu giả định rằng mẫu lúc 10:00 vẫn hợp lệ tới 11:30 dù không có lần cập nhật nào. Trong monitoring production, giả định này dễ nguy hiểm.

### Đặt TTL tối đa **30 phút/mẫu**

Giả sử mỗi measurement được phép đại diện tối đa **30 phút** sau timestamp, hoặc tới measurement kế tiếp nếu đến sớm hơn:

| Khoảng | Trạng thái | Phút đủ tin cậy | Weighted queue-minutes |
| --- | --- | ---: | ---: |
| 09:00–09:10 | 8 (bị thay khi sample mới) | **10** | **80** |
| 09:10–09:40 | 20 (hết TTL 30 phút) | **30** | **600** |
| 09:40–10:00 | **Unknown** | **0** | **0** |
| 10:00–10:30 | 4 (hết TTL 30 phút) | **30** | **120** |
| 10:30–11:30 | **Unknown** | **0** | **0** |
| **Tổng** | | **70 phút** | **800 queue-minutes** |

Time-weighted mean **chỉ trên khoảng đủ tin cậy**:

\[
\boxed{\bar q_{\mathrm{valid}}=\frac{800}{70}\approx11,43.}
\]

Coverage thời gian:

\[
\boxed{\mathrm{TimeCoverage}=\frac{70}{150}\approx46,67\%.}
\]

**Không báo 11,43 là trung bình toàn bộ 150 phút.** Nó là **time-weighted mean trong 70 phút có dữ liệu đáng tin**, với **80 phút unknown**. Với coverage chỉ 46,67%, báo cáo nên gắn provisional/insufficient coverage và điều tra sensor.

**Bài học:** với irregular samples, metric mức độ liên tục cần trọng số theo **thời lượng đại diện**, không chỉ trung bình mỗi sample; đồng thời phải có TTL và coverage. Nếu hàng đợi được cập nhật theo event-time liên tục và đầy đủ, chính sách giữ trạng thái có thể khác sensor telemetry.

## 21. Event time, processing time và “dữ liệu đến muộn”

Trong hệ thống booking:

- **`event_at`**: thời điểm khách thực sự tạo booking, theo clock đã chuẩn hóa.
- **`received_at`**: lúc gateway/app collector nhận event.
- **`ingested_at`**: khi dữ liệu vào warehouse.
- **`processed_at`**: lúc pipeline tính aggregate.
- **`data_as_of`**: snapshot các events/corrections đã biết.
- **`source_watermark`**: mức event-time mà pipeline xem là đã xử lý theo policy, không bảo đảm tuyệt đối mọi bản ghi đã có.

Một request xảy ra **11/11 23:58+07** có thể được ingest **12/11 00:10+07**. Nếu group theo `ingested_at`, nó bị cộng vào ngày 12 thay vì ngày 11; khi log trễ hàng giờ, ngày đầu có count thấp giả và ngày sau cao giả.

Quy tắc báo cáo booking theo event-time:

\[
\mathrm{Bookings}(d)
=\#\{\mathrm{unique\ request\_id}:event\_at\in[d,d+1)\}.
\]

Dữ liệu late hoặc correction cần **restate ngày phát sinh thật**, ghi version và độ trễ, không coi đó là booking mới của ngày load.

### “Đã chạy job” khác “đã có dữ liệu ngày”

Một ETL job có thể thành công nhưng thiếu partition của một ứng dụng, khu vực hoặc nguồn thanh toán. Kiểm **expected partitions, record counts, watermark, ledger reconciliation** thay vì gắn `status=COMPLETE` chỉ dựa vào trạng thái scheduling.

## 22. Timezone: đổi UTC sang ngày Việt Nam **trước khi bucket**

Ví dụ timestamp UTC:

| Sự kiện UTC | Giờ Việt Nam (+07) | Ngày booking đúng |
| --- | --- | --- |
| `2026-11-02T16:59:00Z` | **02/11 23:59** | **02/11** |
| `2026-11-02T17:01:00Z` | **03/11 00:01** | **03/11** |

Nếu cắt `DATE(event_utc)` trước khi chuyển timezone, **hai events đều bị gán 02/11**, làm sai chuỗi ngày địa phương và tổng theo tuần ở ranh giới kỳ.

Quy trình an toàn:

1. Lưu **UTC instant** có timezone hoặc offset rõ.
2. Chuyển sang **`Asia/Ho_Chi_Minh`** khi xác định local date business.
3. Tạo `date_local` và bucket calendar theo policy.
4. Dùng cửa sổ nửa mở `[start_local,end_local)`, tránh đếm 00:00 hai lần.
5. Có contract riêng cho subscription/ads nếu provider chỉ trả ngày theo timezone khác.

**Việt Nam không áp dụng DST trong giai đoạn ca này**, nhưng công ty có thể đo thị trường theo timezone có DST. Khi localize dữ liệu địa phương ở nơi đổi giờ, có thời điểm **mơ hồ** hoặc **không tồn tại**. Không giả rằng một ngày luôn dài 24 giờ trong mọi timezone: với rate/duration theo giờ, nên tính elapsed time bằng UTC instants.

## 23. Chuẩn tuần: week ending Sunday không đồng nghĩa ISO week number tự động

Trong ca:

- **W1 = Mon 02/11 → Sun 08/11**.
- **W2 = Mon 09/11 → Sun 15/11**.

Một thư viện có thể mặc định **tuần bắt đầu Chủ nhật**, **tuần kết thúc Chủ nhật**, hoặc ISO week (thứ Hai bắt đầu). Nếu một nguồn gọi 08/11 là “week start” còn nguồn kia gọi 08/11 là “week end”, join sẽ lệch một tuần.

Tốt nhất lưu:

`week_start_local` và `week_end_exclusive_local`

thay vì chỉ lưu `week=45`. Số tuần **45** có thể khác định nghĩa giữa năm hoặc hệ thống; để so tháng có tuần cắt ngang, cũng phải chốt quy tắc phân bổ cross-period.

Dùng `W-SUN` trong pandas để tạo **weekly bucket kết thúc Chủ nhật**; trong PostgreSQL có thể dùng `date_trunc('week', local_datetime)` theo quy tắc Mon start. Khi kết hợp với ads weekly, hãy **đối chiếu hai ranh giới chính xác**, không chỉ so nhãn chuỗi.

## 24. Resample nhiều tần suất mà không tạo nhân bản dữ liệu

Với cùng bảng phân tích:

| Chỉ số | Grain nguồn | Grain kết quả nên dùng | Công thức/điều kiện |
| --- | --- | --- | --- |
| Booking requests | Request event → **ngày** | Ngày, sau đó **tuần** | `COUNT DISTINCT` theo ngày; `SUM` tuần nếu tất cả ngày đủ |
| Delivered count | Delivery event → **ngày làm việc** | Ngày làm việc, **tuần** | `SUM` scheduled/delivered trên ngày có lịch |
| On-time share | Delivery event | **Tuần** | \(\sum ontime/\sum delivered\) |
| Weekly ads spend | **Tuần** | Giữ **tuần** | `SUM` hai tuần, không kéo xuống ngày làm actual |
| Active listings stock | Timestamp snapshot | End-of-week snapshot | `last valid as-of` nếu đủ freshness |
| Queue length telemetry | Irregular timestamps | **time window** | Time-weighted mean trên valid intervals + coverage |

Để làm một bảng W1/W2 đúng, đưa các nguồn về **weekly grain trước** rồi join theo `week_start`. Không join weekly ads vào 7 daily booking rows rồi `SUM(spend_week)` — kết quả sẽ là **49 triệu** thay vì **7 triệu** cho W1 (hoặc 63 triệu thay vì 9 triệu cho W2).

**`ffill` một cột weekly spend xuống daily có thể chỉ để hiển thị nhãn tuần**, không phải biến đổi nguồn thành 7 chi tiêu daily thực.

## 25. Rolling window và anomaly detection trên dữ liệu thiếu

Rolling 7-day sum/mean thường dùng để làm mượt nhu cầu booking:

\[
R_t=\sum_{d=t-6}^{t}y_d.
\]

Nhưng trong đúng 14 ngày ví dụ, **mọi cửa sổ liên tiếp 7 ngày đều chứa ít nhất một ngày missing** (vì 05/11 và 11/11 cách nhau 6 ngày). Vì vậy:

- **7-day strict sum** với `min_periods=7` phải là **NA trên toàn bộ các cửa sổ 7 ngày có thể tính**.
- Nếu dùng `min_periods=5`, rolling mean trở thành trung bình trên **5 hoặc 6 ngày quan sát**, có mẫu số thay đổi; **không được gọi “bình quân đủ 7 ngày”**.
- Nếu fill missing=0 trước rolling, sẽ tạo các đỉnh/đáy giả khi gần ngày outage.
- Nếu dùng imputation, giữ cờ `is_imputed` và đánh giá anomaly trên **actual-only** song song để tránh model artifacts.

Một đồ thị “mượt” không phải tiêu chuẩn chất lượng. Một đồ thị đúng có thể có **khoảng trống** và ghi rõ `incomplete`.
## 26. Python/pandas: tạo lịch 14 ngày và giữ nguyên hai khoảng thiếu

Đoạn code **tự chứa** này cần Python 3, pandas và NumPy. Không truy cập dữ liệu hệ thống thật.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
START = "2026-11-02"
END_INCLUSIVE = "2026-11-15"
calendar = pd.date_range(
    START, END_INCLUSIVE, freq="D", tz=TZ
)
assert len(calendar) == 14

# Chỉ nhập những ngày có dữ liệu thực được xác minh.
# 08/11 = 0 được giữ; 05/11 và 11/11 KHÔNG xuất hiện ở source.
raw_dates = [
    "2026-11-02", "2026-11-03", "2026-11-04",
    "2026-11-06", "2026-11-07", "2026-11-08",
    "2026-11-09", "2026-11-10",
    "2026-11-12", "2026-11-13",
    "2026-11-14", "2026-11-15",
]
raw_counts = [
    100, 120, 130, 150, 80, 0,
    110, 125, 140, 160, 90, 70
]

raw_index = pd.to_datetime(raw_dates).tz_localize(TZ)
raw = pd.Series(
    raw_counts, index=raw_index, name="bookings_actual"
).sort_index()

# asfreq/reindex tạo timeline đầy đủ, không tự tạo booking.
daily = raw.reindex(calendar).rename("bookings_actual")
quality = pd.DataFrame(index=calendar)
quality["bookings_actual"] = daily
quality["is_expected_day"] = True
quality["has_actual"] = daily.notna()
quality["quality_status"] = np.where(
    daily.isna(), "SOURCE_GAP", "OBSERVED_VALUE"
)
quality.loc[
    pd.Timestamp("2026-11-08", tz=TZ), "quality_status"
] = "CONFIRMED_ZERO"

assert len(quality) == 14
assert quality["bookings_actual"].count() == 12
assert quality["bookings_actual"].isna().sum() == 2
assert quality["bookings_actual"].sum() == 1_275
assert quality.loc[
    pd.Timestamp("2026-11-08", tz=TZ), "bookings_actual"
] == 0
assert quality.loc[
    pd.Timestamp("2026-11-05", tz=TZ), "quality_status"
] == "SOURCE_GAP"
assert quality.loc[
    pd.Timestamp("2026-11-11", tz=TZ), "quality_status"
] == "SOURCE_GAP"

coverage = quality["has_actual"].mean()
observed_day_mean = daily.mean()
wrong_zero_fill_mean = daily.fillna(0).mean()

assert np.isclose(coverage, 12/14)
assert np.isclose(observed_day_mean, 106.25)
assert np.isclose(wrong_zero_fill_mean, 1_275/14)
print(quality)
print("Coverage:", coverage)
print("Known-day mean:", observed_day_mean)
print("Wrong zero-fill mean:", wrong_zero_fill_mean)
~~~

**Lưu ý:** `raw_dates` có 12 dòng là giả định nguồn **có đủ record ngày 08/11 với count 0**. Trong event-level production log, ngày zero thường không có event row; cần thêm **bảng data completeness authoritative** để biết zero thật, như truy vấn SQL ở mục sau. Không thể suy 0 bằng cách nhìn một khoảng trống duy nhất.

## 27. Python: weekly resampling với coverage và strict total

Pandas có thể bỏ qua `NaN` khi `sum`. Vì vậy phải tính kèm **số ngày hợp lệ** và **số ngày kỳ vọng**:

~~~python
# W-SUN: nhóm Mon-Sun và gắn nhãn bằng ngày Chủ nhật cuối tuần.
weekly_partial = daily.resample("W-SUN").sum(min_count=1)
weekly_observed_days = daily.resample("W-SUN").count()
weekly_expected_days = daily.resample("W-SUN").size()

weekly_strict = daily.resample("W-SUN").sum(min_count=7)

weekly = pd.DataFrame({
    "partial_known_bookings": weekly_partial,
    "observed_days": weekly_observed_days,
    "expected_days": weekly_expected_days,
    "bookings_strict": weekly_strict,
})
weekly["coverage_pct"] = (
    100 * weekly["observed_days"] / weekly["expected_days"]
)
weekly["is_complete"] = (
    weekly["observed_days"].eq(weekly["expected_days"])
)

assert weekly["partial_known_bookings"].tolist() == [580, 695]
assert weekly["observed_days"].tolist() == [6, 6]
assert weekly["expected_days"].tolist() == [7, 7]
assert weekly["bookings_strict"].isna().all()
assert (~weekly["is_complete"]).all()
assert np.allclose(weekly["coverage_pct"].to_numpy(), [600/7, 600/7])

# Chỉ để mô tả chênh của phần đã quan sát, KHÔNG công bố WoW final.
partial_ratio = weekly["partial_known_bookings"].iloc[1] / (
    weekly["partial_known_bookings"].iloc[0]
) - 1
assert np.isclose(partial_ratio, 695/580 - 1)

print(weekly)
print("Partial observed ratio (NOT official WoW):", partial_ratio)
~~~

Cột `bookings_strict` **NA ở cả hai tuần** là **kết quả đúng** của chính sách “tuần final chỉ khi đủ 7/7 ngày”, không phải lỗi code.

Một lệnh `resample("W-SUN").sum()` **không báo lỗi**, nhưng mặc định tạo partial sum 580 và 695; nếu xuất thẳng lên dashboard mà không gắn **incomplete**, người đọc sẽ tưởng là weekly totals chính thức.

**Đặc biệt ở tuần cắt ngang đầu/cuối data extract**, `size` chỉ đếm số ngày đã xuất hiện trong index. Phải tạo **calendar kỳ vọng đầy đủ** trước; nếu tạo index chỉ từ ngày 03 tới 14 mà vẫn dùng `size`, tuần biên sẽ bị đếm thiếu mà code có thể tưởng đủ.

## 28. Python: hai kịch bản được lưu riêng, không ghi đè actual

~~~python
# Retrospective sensitivity ONLY.
# KHÔNG dùng giá trị tương lai 12/11 để dự báo tại 05/11.
proxy = daily.copy()

d05 = pd.Timestamp("2026-11-05", tz=TZ)
d12 = pd.Timestamp("2026-11-12", tz=TZ)
d11 = pd.Timestamp("2026-11-11", tz=TZ)
d04 = pd.Timestamp("2026-11-04", tz=TZ)

assert pd.isna(proxy.loc[d05])
assert pd.isna(proxy.loc[d11])

proxy.loc[d05] = daily.loc[d12]  # Same Thu: 140; future in W1.
proxy.loc[d11] = daily.loc[d04]  # Same Wed: 130; past in W2.

weekly_proxy = proxy.resample("W-SUN").sum(min_count=7)
assert weekly_proxy.tolist() == [720, 825]
assert np.isclose(
    weekly_proxy.iloc[1] / weekly_proxy.iloc[0] - 1,
    825/720 - 1
)
assert proxy.sum() == 1_545
assert np.isclose(proxy.mean(), 1_545/14)

# Actual is preserved unchanged.
assert daily.isna().sum() == 2
assert daily.sum() == 1_275

scenario_output = pd.DataFrame({
    "bookings_actual": daily,
    "bookings_same_weekday_scenario": proxy,
    "is_imputed": daily.isna(),
})
print(scenario_output)
print("Scenario WoW:", 825/720 - 1)

# Bounds, given the explicit non-validated assumption 0 <= missing <= 200.
MIN_UNKNOWN = 0
MAX_UNKNOWN = 200
w1_lower, w1_upper = 580 + MIN_UNKNOWN, 580 + MAX_UNKNOWN
w2_lower, w2_upper = 695 + MIN_UNKNOWN, 695 + MAX_UNKNOWN

wow_lower = w2_lower / w1_upper - 1
wow_upper = w2_upper / w1_lower - 1

assert np.isclose(wow_lower, 695/780 - 1)
assert np.isclose(wow_upper, 895/580 - 1)
assert wow_lower < 0 < wow_upper

print("Assumption-based bounds for WoW:", wow_lower, wow_upper)
~~~

**Không ghép `proxy` vào bảng actual rồi xóa `is_imputed`**. Độ bất định đến từ hai ngày thiếu cần được truyền tới phân tích sau. Nếu lập báo cáo tài chính final hoặc thí nghiệm, ưu tiên backfill/điều tra chứ không thay số thực bằng một kịch bản duy nhất.

## 29. Python: lịch giao Mon–Fri, tổng tuần và tỷ lệ đúng hạn

~~~python
ops_rows = [
    # date, scheduled, delivered, on-time (all counts)
    ("2026-11-02", 60, 54, 50),
    ("2026-11-03", 70, 61, 56),
    ("2026-11-04", 75, 64, 60),
    ("2026-11-05", 78, 66, 63),
    ("2026-11-06", 80, 72, 68),
    ("2026-11-09", 65, 58, 55),
    ("2026-11-10", 72, 65, 60),
    ("2026-11-11", 78, 70, 66),
    ("2026-11-12", 80, 71, 68),
    ("2026-11-13", 84, 74, 70),
]
ops = pd.DataFrame(
    ops_rows, columns=["date", "scheduled", "delivered", "on_time"]
)
ops.index = pd.to_datetime(ops["date"]).dt.tz_localize(TZ)
ops = ops.drop(columns=["date"]).sort_index()

ops_calendar = ops.reindex(calendar)
is_service_day = calendar.weekday < 5

assert is_service_day.sum() == 10
assert (~is_service_day).sum() == 4
assert ops_calendar.loc[is_service_day, "scheduled"].notna().all()
assert ops_calendar.loc[~is_service_day, "scheduled"].isna().all()

# Structural closed dates are out of scope for the service-day rate.
# Resample only the observed 10 service days.
weekly_ops = ops_calendar.loc[is_service_day].resample(
    "W-SUN"
).sum(min_count=5)

assert weekly_ops["scheduled"].tolist() == [363, 379]
assert weekly_ops["delivered"].tolist() == [317, 338]
assert weekly_ops["on_time"].tolist() == [297, 319]

weekly_ops["on_time_rate_among_delivered"] = (
    weekly_ops["on_time"] / weekly_ops["delivered"]
)
assert np.isclose(
    weekly_ops["on_time_rate_among_delivered"].iloc[0],
    297/317
)
assert np.isclose(
    weekly_ops["on_time_rate_among_delivered"].iloc[1],
    319/338
)

pooled_rate = (
    weekly_ops["on_time"].sum()
    / weekly_ops["delivered"].sum()
)
assert weekly_ops["delivered"].sum() == 655
assert weekly_ops["on_time"].sum() == 616
assert np.isclose(pooled_rate, 616/655)

# NOT equivalent to "on-time rate among scheduled".
another_metric = weekly_ops["on_time"].sum() / (
    weekly_ops["scheduled"].sum()
)
assert np.isclose(another_metric, 616/742)
print(weekly_ops)
print("Pooled delivered on-time rate:", pooled_rate)
~~~

**Cần phân biệt:** 10 ngày có ca là **expected service days**, khác 14 calendar days cho booking. Code dùng giả định không có lễ hoặc ca cuối tuần; production phải join lịch `partner/service_region/calendar_version`.

Cũng không dùng `resample().sum(min_count=5)` để che missing ngày làm việc: `min_count=5` chỉ đúng vì **mỗi tuần kỳ vọng đúng 5 ngày** trong ca. Nếu có 4 ngày làm việc do lịch lễ hoặc mở 6 ngày do cao điểm, phải lấy **expected count từ calendar nguồn**, không hard-code 5.

## 30. Python: giữ ads tuần là tuần; daily allocation chỉ là mô hình

~~~python
weekly_ad_spend = pd.Series(
    [7_000_000, 9_000_000],
    index=pd.DatetimeIndex([
        pd.Timestamp("2026-11-08", tz=TZ),
        pd.Timestamp("2026-11-15", tz=TZ),
    ]),
    name="ad_spend_actual_weekly_vnd"
)

analysis_weekly = weekly.join(weekly_ops, how="left").join(
    weekly_ad_spend, how="left"
)
assert analysis_weekly["ad_spend_actual_weekly_vnd"].tolist() == [
    7_000_000, 9_000_000
]
assert analysis_weekly["bookings_strict"].isna().all()
assert analysis_weekly["delivered"].tolist() == [317, 338]

# Một allocation cho forecast, không phải actual daily ad spend.
daily_ad_allocated = pd.Series(
    [7_000_000/7]*7 + [9_000_000/7]*7,
    index=calendar, name="ad_spend_modeled_daily_vnd"
)
assert np.isclose(daily_ad_allocated.sum(), 16_000_000)
assert np.allclose(
    daily_ad_allocated.resample("W-SUN").sum().to_numpy(),
    [7_000_000, 9_000_000]
)

# Demonstrate the wrong multiplication if weekly totals are repeated daily.
wrong_repeat_7m = 7_000_000 * 7
assert wrong_repeat_7m == 49_000_000
print(analysis_weekly)
print("Modeled daily ads (NOT observed):", daily_ad_allocated)
~~~

**Không thực hiện `analysis_weekly["ad_spend_actual_weekly_vnd"].ffill()` rồi cộng hằng ngày**. Một bản ghi 7 triệu cho cả tuần không biến thành 7 bản ghi 7 triệu.

### Một giới hạn quan trọng khi so ads và booking

Ngay cả khi booking tuần đã hoàn chỉnh, `ad_spend/week` và `bookings/week` chỉ cho **một tỷ lệ quan sát**, không phải attribution. Muốn đánh giá tác động ads lên booking cần cohort/channel matching, lag windows, baseline, seasonality và thực nghiệm/nhân quả phù hợp.

## 31. Python: chuyển UTC thành ngày địa phương trước khi group

~~~python
utc_samples = pd.to_datetime(
    ["2026-11-02T16:59:00Z", "2026-11-02T17:01:00Z"],
    utc=True
)
local_samples = utc_samples.tz_convert(TZ)

assert str(local_samples[0].date()) == "2026-11-02"
assert str(local_samples[1].date()) == "2026-11-03"

events = pd.DataFrame({
    "request_id": ["Q001", "Q002", "Q001"],  # duplicate event retry
    "event_at_utc": pd.to_datetime(
        [
            "2026-11-02T16:59:00Z",
            "2026-11-02T17:01:00Z",
            "2026-11-02T16:59:00Z",
        ], utc=True
    ),
})

events = events.drop_duplicates("request_id", keep="first")
events["date_local"] = (
    events["event_at_utc"].dt.tz_convert(TZ).dt.floor("D")
)
daily_counts_example = events.groupby("date_local")[
    "request_id"
].nunique()

assert len(events) == 2
assert daily_counts_example.sum() == 2
assert daily_counts_example.iloc[0] == 1
assert daily_counts_example.iloc[1] == 1
print(daily_counts_example)
~~~

Ở nguồn thật, việc `drop_duplicates("request_id", keep="first")` chỉ đúng nếu `request_id` đã là **stable logical key** và không có event update cần giữ/canonicalize khác. Nếu có event versions/corrections, cần chọn canonical version theo policy và audit thay vì xóa bản ghi ngẫu nhiên.

## 32. Python: rolling 7 ngày, thiếu thì không che đi

~~~python
strict_rolling_7d_sum = daily.rolling(
    window=7, min_periods=7
).sum()

# Vì 05/11 và 11/11 cách nhau 6 ngày,
# mọi cửa sổ 7 ngày của ca đều có ít nhất một NA.
assert strict_rolling_7d_sum.isna().all()

# Thử yêu cầu tối thiểu 5 giá trị:
observed_only_rolling_mean = daily.rolling(
    window=7, min_periods=5
).mean()
observed_rolling_count = daily.rolling(
    window=7, min_periods=1
).count()

# Có thể có trung bình trên 5 hoặc 6 điểm, KHÔNG phải 7 ngày đầy đủ.
window_check = pd.DataFrame({
    "strict_7d_sum": strict_rolling_7d_sum,
    "observed_only_mean": observed_only_rolling_mean,
    "observed_days_in_last7": observed_rolling_count,
})
assert window_check.loc[
    pd.Timestamp("2026-11-15", tz=TZ),
    "observed_days_in_last7"
] == 6
print(window_check.tail(8))
~~~

**Không báo `observed_only_rolling_mean` là “trung bình 7 ngày đã điều chỉnh mùa vụ”.** Nó vẫn thiếu một ngày, và missingness có thể liên quan weekday/mức demand.

## 33. Python: time-weighted mean cho sensor irregular có TTL

~~~python
sensor = pd.DataFrame({
    "timestamp": pd.to_datetime([
        "2026-11-02 09:00:00",
        "2026-11-02 09:10:00",
        "2026-11-02 10:00:00",
    ]).tz_localize(TZ),
    "queue_length": [8, 20, 4]
}).sort_values("timestamp").reset_index(drop=True)

horizon_start = pd.Timestamp("2026-11-02 09:00", tz=TZ)
horizon_end = pd.Timestamp("2026-11-02 11:30", tz=TZ)
ttl = pd.Timedelta(minutes=30)

weighted_queue_minutes = 0.0
valid_minutes = 0.0
durations = []

for i, row in sensor.iterrows():
    t = row["timestamp"]
    next_t = (
        sensor.loc[i+1, "timestamp"]
        if i+1 < len(sensor) else horizon_end
    )
    valid_stop = min(t + ttl, next_t, horizon_end)
    duration = max(
        (valid_stop - t).total_seconds() / 60, 0.0
    )
    durations.append(duration)
    weighted_queue_minutes += row["queue_length"] * duration
    valid_minutes += duration

total_horizon_minutes = (
    horizon_end - horizon_start
).total_seconds() / 60
sample_mean = sensor["queue_length"].mean()
valid_time_mean = weighted_queue_minutes / valid_minutes
time_coverage = valid_minutes / total_horizon_minutes

assert durations == [10.0, 30.0, 30.0]
assert valid_minutes == 70
assert total_horizon_minutes == 150
assert weighted_queue_minutes == 800
assert np.isclose(sample_mean, (8+20+4)/3)
assert np.isclose(valid_time_mean, 800/70)
assert np.isclose(time_coverage, 70/150)

print({
    "unweighted_sample_mean": sample_mean,
    "time_weighted_mean_valid_intervals": valid_time_mean,
    "valid_time_coverage": time_coverage,
})
~~~

Code minh họa **TTL 30 phút** và **stepwise hold**. Không khẳng định queue thật đứng yên giữa hai mẫu. Trong production, cần event/heartbeat/TTL policy từ hệ thống telemetry, xử lý timestamp trùng, out-of-order và gaps trước khi tính.
## 34. R (base R): tái lập chuỗi ngày thiếu và kết quả weekly

Đoạn R dưới đây **tự chứa**, không dùng package ngoài. R xử lý ngày bằng `Date` (không thời gian trong ngày); khi nguồn có timestamp, hãy chuẩn hóa timezone **trước khi lấy Date**.

~~~r
dates <- seq(
  from = as.Date("2026-11-02"),
  to = as.Date("2026-11-15"),
  by = "day"
)
bookings <- c(
  100, 120, 130, NA_real_, 150, 80, 0,
  110, 125, NA_real_, 140, 160, 90, 70
)
stopifnot(
  length(dates) == 14L,
  length(bookings) == 14L,
  sum(is.na(bookings)) == 2L,
  sum(!is.na(bookings)) == 12L,
  sum(bookings, na.rm = TRUE) == 1275,
  bookings[7] == 0,
  is.na(bookings[4]),
  is.na(bookings[10])
)

wk <- ifelse(
  dates < as.Date("2026-11-09"), "W1", "W2"
)
partial_sum <- tapply(
  bookings, wk, function(x) sum(x, na.rm = TRUE)
)
observed_days <- tapply(
  bookings, wk, function(x) sum(!is.na(x))
)
strict_total <- tapply(
  bookings, wk,
  function(x) if (all(!is.na(x))) sum(x) else NA_real_
)

stopifnot(
  identical(as.numeric(partial_sum), c(580, 695)),
  identical(as.numeric(observed_days), c(6, 6)),
  all(is.na(strict_total)),
  isTRUE(all.equal(mean(bookings, na.rm=TRUE), 106.25)),
  isTRUE(all.equal(mean(replace(bookings, is.na(bookings), 0)),
                   1275/14))
)

# Retrospective same-weekday scenario, NOT actual or online forecast.
scenario <- bookings
scenario[4] <- bookings[11] # Missing Thu W1 <- observed Thu W2 = 140
scenario[10] <- bookings[3] # Missing Wed W2 <- observed Wed W1 = 130
scenario_sum <- tapply(scenario, wk, sum)

stopifnot(
  identical(as.numeric(scenario_sum), c(720, 825)),
  isTRUE(all.equal(
    as.numeric(scenario_sum["W2"] /
               scenario_sum["W1"] - 1),
    825/720-1
  )),
  sum(scenario) == 1545
)

print(data.frame(date=dates, bookings=bookings,
                 scenario=scenario, week=wk))
cat("Observed partial weekly sums:", partial_sum, "\n")
cat("Strict weekly totals are missing:", strict_total, "\n")
cat("Scenario totals:", scenario_sum, "\n")
~~~

**R có `NA_real_`, không phải count 0**. Lệnh `sum(x, na.rm=TRUE)` trả **partial sum**; muốn total hoàn chỉnh phải dùng điều kiện `all(!is.na(x))` hoặc completeness source đã được xác minh.

## 35. R: lịch phục vụ, pooled rate, ads tuần và sensor

~~~r
scheduled <- c(60,70,75,78,80, 65,72,78,80,84)
delivered <- c(54,61,64,66,72, 58,65,70,71,74)
on_time <- c(50,56,60,63,68, 55,60,66,68,70)

ops_wk <- rep(c("W1","W2"), each=5)
weekly_ops <- aggregate(
  cbind(scheduled, delivered, on_time),
  by=list(week=ops_wk), FUN=sum
)

stopifnot(
  identical(weekly_ops$scheduled, c(363,379)),
  identical(weekly_ops$delivered, c(317,338)),
  identical(weekly_ops$on_time, c(297,319)),
  sum(weekly_ops$scheduled)==742,
  sum(weekly_ops$delivered)==655,
  sum(weekly_ops$on_time)==616
)
weekly_ops$on_time_rate <- (
  weekly_ops$on_time / weekly_ops$delivered
)
pooled_rate <- sum(on_time) / sum(delivered)
stopifnot(
  isTRUE(all.equal(pooled_rate,616/655)),
  isTRUE(all.equal(weekly_ops$on_time_rate[1],297/317)),
  isTRUE(all.equal(weekly_ops$on_time_rate[2],319/338))
)

# Weekly totals, NOT observed daily amounts.
ad_spend_weekly <- c(W1=7000000, W2=9000000)
stopifnot(sum(ad_spend_weekly)==16000000)
modeled_ad_daily <- c(rep(7000000/7,7),
                      rep(9000000/7,7))
stopifnot(
  isTRUE(all.equal(sum(modeled_ad_daily),16000000))
)

# Irregular sensor: 8,20,4 samples, with valid durations 10/30/30 min.
sensor_values <- c(8,20,4)
valid_minutes <- c(10,30,30)
sample_mean <- mean(sensor_values)
valid_time_weighted_mean <- weighted.mean(
  sensor_values, valid_minutes
)
coverage <- sum(valid_minutes)/150
stopifnot(
  isTRUE(all.equal(sample_mean,(8+20+4)/3)),
  isTRUE(all.equal(valid_time_weighted_mean,800/70)),
  isTRUE(all.equal(coverage,70/150))
)

# UTC event timestamps converted to local business date.
utc <- as.POSIXct(
  c("2026-11-02 16:59:00","2026-11-02 17:01:00"),
  tz="UTC"
)
local_dates <- format(
  utc, tz="Asia/Ho_Chi_Minh", format="%Y-%m-%d"
)
stopifnot(identical(
  unname(local_dates), c("2026-11-02","2026-11-03")
))

print(weekly_ops)
cat("Pooled on-time rate:", pooled_rate, "\n")
cat("Time-weighted sensor mean with TTL:", valid_time_weighted_mean,
    "coverage:",coverage,"\n")
~~~

Hai đoạn R đối soát độc lập các kết quả từ Python. Chúng **không** xác minh missingness mechanism, hiệu quả thực của quảng cáo hay tính đúng của 0 ngày 08/11 trong nguồn thực.

## 36. PostgreSQL: tạo lịch đầy đủ và phân biệt missing source với **zero thật**

Giả sử có **hai bảng chuẩn hóa minh họa, không khẳng định tồn tại trên hệ thống thật**:

- `canonical_booking_requests(snapshot_id, request_id, event_at, is_test)`: một request logic đã khử trùng trong một snapshot, `event_at` kiểu `TIMESTAMPTZ`.
- `canonical_booking_daily_completeness(snapshot_id, date_local, source_status, expected_partitions, arrived_partitions)`: một row/ngày, `source_status` có giá trị **`COMPLETE`** hoặc **`SOURCE_GAP`**, do pipeline audit xác minh độc lập. Ngày 08/11 được gắn `COMPLETE`; ngày 05/11 và 11/11 là `SOURCE_GAP`.

**Không lấy `0` từ `COUNT` trên bảng sự kiện rồi mặc định ngày đó hoàn chỉnh.** Query:

~~~sql
WITH params AS (
    SELECT
      '2026-12-01T00:00:00+07'::text AS snapshot_id,
      TIMESTAMP '2026-11-02 00:00:00' AS local_start,
      TIMESTAMP '2026-11-16 00:00:00' AS local_end
),
calendar AS (
    SELECT
      (DATE '2026-11-02' + g.day_offset)::date AS date_local
    FROM generate_series(0,13) AS g(day_offset)
),
booking_events_daily AS (
    SELECT
      (b.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
          AS date_local,
      COUNT(DISTINCT b.request_id) AS raw_known_count
    FROM canonical_booking_requests AS b
    CROSS JOIN params AS p
    WHERE b.snapshot_id = p.snapshot_id
      AND b.is_test = FALSE
      AND b.event_at >= (
        p.local_start AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND b.event_at < (
        p.local_end AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
    GROUP BY 1
),
daily AS (
    SELECT
      c.date_local,
      s.source_status,
      s.expected_partitions,
      s.arrived_partitions,
      e.raw_known_count,
      CASE
        WHEN s.source_status = 'COMPLETE'
        THEN COALESCE(e.raw_known_count,0)
        ELSE NULL
      END AS bookings_actual
    FROM calendar AS c
    CROSS JOIN params AS p
    LEFT JOIN canonical_booking_daily_completeness AS s
      ON s.snapshot_id = p.snapshot_id
     AND s.date_local = c.date_local
    LEFT JOIN booking_events_daily AS e
      ON e.date_local = c.date_local
)
SELECT *
FROM daily
ORDER BY date_local;
~~~

**Hai lớp đảm bảo:**

1. `calendar` tạo đủ **14 ngày kỳ vọng**.
2. `source_status='COMPLETE'` được cấp từ quality control **độc lập với việc có event hay không**. Chỉ khi complete thì `COALESCE(count,0)` có ý nghĩa zero thật.

Nếu thiếu hẳn row trong `canonical_booking_daily_completeness`, `source_status` là NULL, `bookings_actual` giữ NULL và row cần QA. Không được tự `COALESCE(status,'COMPLETE')`.

**Trạng thái `COMPLETE` chỉ được gán sau kiểm `expected_partitions=arrived_partitions`, các nguồn còn lại đã reconcile và window đủ mature**. Query minh họa chưa thay thế việc xác minh các điều kiện này.

### Đầu ra kỳ vọng của chính ca

| `date_local` | `source_status` | `bookings_actual` |
| --- | --- | ---: |
| 2026-11-02 | COMPLETE | **100** |
| 2026-11-05 | SOURCE_GAP | **NULL** |
| 2026-11-08 | COMPLETE | **0** |
| 2026-11-11 | SOURCE_GAP | **NULL** |
| 2026-11-15 | COMPLETE | **70** |

Những ngày COMPLETE khác lấy đúng giá trị bảng mục 4. Cần có **12 COMPLETE / 2 SOURCE_GAP**, tổng *observed* 1.275 nhưng weekly final **không xác định**.

## 37. PostgreSQL: weekly coverage và strict SUM bằng điều kiện đủ ngày

Truy vấn dưới **tự chạy với dữ liệu `VALUES` của ca giả định**, không cần bảng production; phần này minh họa cách tính strict aggregates ở PostgreSQL:

~~~sql
WITH observed (date_local, bookings_actual) AS (
    VALUES
      (DATE '2026-11-02',100),
      (DATE '2026-11-03',120),
      (DATE '2026-11-04',130),
      -- 05/11 SOURCE_GAP: intentionally missing
      (DATE '2026-11-06',150),
      (DATE '2026-11-07',80),
      (DATE '2026-11-08',0),  -- confirmed zero
      (DATE '2026-11-09',110),
      (DATE '2026-11-10',125),
      -- 11/11 SOURCE_GAP: intentionally missing
      (DATE '2026-11-12',140),
      (DATE '2026-11-13',160),
      (DATE '2026-11-14',90),
      (DATE '2026-11-15',70)
),
calendar AS (
    SELECT (DATE '2026-11-02' + n)::date AS date_local
    FROM generate_series(0,13) AS g(n)
),
daily AS (
    SELECT
      c.date_local,
      o.bookings_actual,
      date_trunc('week', c.date_local::timestamp)::date
          AS week_start_local
    FROM calendar AS c
    LEFT JOIN observed AS o
      USING (date_local)
)
SELECT
    week_start_local,
    COUNT(*) AS expected_days,
    COUNT(bookings_actual) AS observed_days,
    SUM(bookings_actual) AS partial_known_bookings,
    CASE
      WHEN COUNT(*) = 7
       AND COUNT(bookings_actual) = 7
      THEN SUM(bookings_actual)
      ELSE NULL
    END AS strict_full_week_bookings,
    ROUND(100.0 * COUNT(bookings_actual)/NULLIF(COUNT(*),0),2)
        AS coverage_pct
FROM daily
GROUP BY week_start_local
ORDER BY week_start_local;
~~~

Đầu ra kỳ vọng:

| `week_start_local` | expected_days | observed_days | partial_known_bookings | strict_full_week_bookings | coverage_pct |
| --- | ---: | ---: | ---: | --- | ---: |
| **2026-11-02** | 7 | 6 | **580** | **NULL** | **85,71** |
| **2026-11-09** | 7 | 6 | **695** | **NULL** | **85,71** |

**Cảnh báo kỹ thuật:** query này đánh dấu NA dựa trên ngày không có row trong **đầu vào giả định đã được phân loại**. Trong production, event log hoàn chỉnh có thể không có record vào ngày zero; vì vậy phải **join source completeness** như mục 36, rồi mới quyết định zero hay unknown.

## 38. PostgreSQL: kết hợp nguồn fulfillment theo lịch ngày hoạt động

Đây là truy vấn **tự chứa trên 10 business days** để kiểm tỷ lệ đúng hạn theo hai tuần. Các dòng cuối tuần không có trong dữ liệu giao hàng vì lịch theo hợp đồng giả định đóng; nếu source thật mở lịch thứ Bảy, phải cập nhật calendar.

~~~sql
WITH ops (date_local, scheduled, delivered, on_time) AS (
  VALUES
    (DATE '2026-11-02',60,54,50),
    (DATE '2026-11-03',70,61,56),
    (DATE '2026-11-04',75,64,60),
    (DATE '2026-11-05',78,66,63),
    (DATE '2026-11-06',80,72,68),
    (DATE '2026-11-09',65,58,55),
    (DATE '2026-11-10',72,65,60),
    (DATE '2026-11-11',78,70,66),
    (DATE '2026-11-12',80,71,68),
    (DATE '2026-11-13',84,74,70)
),
weekly AS (
    SELECT
      date_trunc('week',date_local::timestamp)::date
        AS week_start_local,
      COUNT(*) AS observed_service_days,
      SUM(scheduled) AS scheduled,
      SUM(delivered) AS delivered,
      SUM(on_time) AS on_time
    FROM ops
    GROUP BY 1
)
SELECT
    week_start_local,
    observed_service_days,
    scheduled, delivered, on_time,
    ROUND(100.0*on_time/NULLIF(delivered,0),2)
        AS pct_on_time_among_delivered
FROM weekly
ORDER BY week_start_local;
~~~

Đầu ra: W1 **363/317/297** với on-time **93,69%**, W2 **379/338/319** với on-time **94,38%**. Tổng hai tuần **742 scheduled, 655 delivered, 616 on-time**.

**Cần thêm lịch expected_service_days** khi dùng production. `COUNT(*)=5` có thể có 5 dòng bị trùng nhưng thiếu một ngày: trước khi tính phải kiểm **unique (date_local,region,partner)** tại đúng grain.

## 39. PostgreSQL: giữ ad spend theo tuần, không nhân qua daily join

Đầu vào ads weekly theo **`week_start_local`**:

~~~sql
WITH ads (week_start_local, ad_spend_vnd) AS (
  VALUES
    (DATE '2026-11-02',7000000::bigint),
    (DATE '2026-11-09',9000000::bigint)
)
SELECT
    week_start_local,
    ad_spend_vnd
FROM ads
ORDER BY week_start_local;
~~~

Khi cần nối với bảng weekly bookings/fulfillment:

- `ads` phải có **một row/week**.
- `bookings_weekly` có **một row/week** và **quality flags**.
- `operations_weekly` có **một row/week**.
- Join bằng `week_start_local` và calendar version.
- Tránh join weekly ads vào 7 daily rows rồi `SUM(ad_spend_vnd)`.

Nếu ads provider ghi tuần theo **UTC hoặc Sunday start**, chuẩn hóa ngữ nghĩa cửa sổ trước khi JOIN. Gắn cùng khóa `2026-11-02` nhưng phạm vi ngày thực khác nhau vẫn gây sai dù SQL chạy thành công.
## 40. Kiểm soát chất lượng theo từng tầng thời gian

Một pipeline có thể xuất đủ 14 dòng trong bảng `daily_metrics` nhưng vẫn **sai**. Đừng đánh đồng việc có đủ hàng với việc có đủ số liệu.

| Tầng kiểm | Câu hỏi bắt buộc | Nếu vi phạm |
| --- | --- | --- |
| **Time scope** | Đúng [02/11 00:00, 16/11 00:00) giờ VN và snapshot? | Chặn publish do ranh giới sai |
| **Timezone** | Timestamp có UTC/offset, đã convert trước group? | Rebucket và kiểm cross-midnight |
| **Request grain** | Một `request_id` logic duy nhất trong snapshot? | Dedup/canonicalize đúng event |
| **Source completeness** | Mỗi ngày có audit partition và watermark đủ? | `SOURCE_GAP`, không fill 0 |
| **Confirmed zeros** | 08/11 =0 có chứng cứ independent ledger? | Nếu không, đổi thành unknown |
| **Known booking days** | 12 ngày, 2 ngày 05/11 và 11/11 missing? | Tìm rớt ngày/drop duplicates |
| **Calendar completeness** | Có đủ 14 expected dates, không ngày lặp? | Sửa calendar join |
| **Availability** | Dữ liệu đủ mature ở `data_as_of`? | Provisional/restate |
| **Fulfillment calendar** | Đúng 10 business service days, cuối tuần đóng lịch? | Kiểm lịch vùng/đối tác |
| **Fulfillment ledger** | Tổng 742 scheduled, 655 delivered, 616 on-time? | Reconcile counts |
| **Ratio denominator** | On-time among delivered dùng 616/655? | Không dùng 616/742 rồi đặt sai tên |
| **Weekly aggregation** | W1/W2 đều 6/7 observed, strict total NULL? | Không publish weekly WoW final |
| **Ads weekly** | 7m và 9m VND, không bị join nhân bản? | Aggregate tại grain week |
| **Imputation** | Proxy/bounds nằm trong cột riêng, có method? | Tách khỏi actual |
| **Rolling features** | Window 7d đủ 7 actual values hay cảnh báo? | Giữ NA/quality flag |
| **Irregular telemetry** | TTL, coverage và time-weighted logic đã có? | Không publish full-window mean |
| **Semantic metric** | Flow=sum, stock=end snapshot, rate=ratio tổng, p95=raw? | Chọn đúng aggregate |
| **Unit/precision** | Count nguyên, VND đúng, ngày local đúng, tỷ lệ 0–1? | Reject implausible rows |
| **Taxonomy/version** | Metric definition, business calendar và source version? | Lưu version/recast |
| **Downstream safety** | Dashboard/forecast/decision có đọc `is_complete` không? | Gắn caveat/chặn tính tự động |

**Không “sửa” báo cáo bằng việc âm thầm bỏ hai ngày missing khỏi biểu đồ** rồi để trục X hiển thị các ngày liền kề như cách nhau một ngày. Khoảng trống phải được giữ trên timeline để hiển thị đúng thời gian.

## 41. Chính sách “báo số nào?” theo mục đích phân tích

Một tập dữ liệu có thể được sử dụng cho nhiều mục đích. Cách xử lý NA cần đi theo **yêu cầu của quyết định**:

| Mục đích | Số có thể sử dụng | Điều không được làm |
| --- | --- | --- |
| Dashboard **actual final** | 12 known days + quality flags; **weekly total = NA** nếu thiếu ngày, hoặc authoritative backfill | Công bố 580/695 như totals đủ tuần |
| Điều tra ETL | Missing dates, completeness, retries, partition lineage | Đổ lỗi cho nhu cầu người dùng |
| Thảo luận sơ bộ với Operations | Partial known sums, coverage, missing weekday | Gọi chênh partial +19,83% là tăng trưởng chính thức |
| Business scenario | Same-weekday proxy W1=720, W2=825 và bounds \([-10,90\%;+54,31\%]\) | Nói đó là số bookings đã ghi nhận |
| Dự báo có mô hình | Dữ liệu quá khứ được phép + uncertainty/imputation flags | Dùng value của 12/11 ở forecast origin 05/11 |
| Test hiệu quả sản phẩm | ITT cùng cohort/window, nguồn outcome đầy đủ hoặc xử lý missingness có sensitivity | Coi NA thành 0 có lợi cho treatment |
| Finance/ad allocation | Weekly ad spend actual, daily allocation **modeled** nếu cần | Cộng daily repeat của weekly total |
| Fulfillment | Weekly counts/weighted rate trên service days đầy đủ | Gọi weekend N/A là SLA 0% |
| Sensor monitoring | Time-weighted mean + TTL + **coverage** | Báo sample mean là time mean vô điều kiện |

**Ưu tiên dữ liệu có thật và quality flags trước khi dùng mô hình điền thiếu**. Nếu một business decision không thể chờ dữ liệu authoritative, cần báo các phương án cùng giả định và rủi ro thay vì làm như dữ liệu đã đủ.

## 42. Dữ liệu thiếu do lỗi nguồn có thể phụ thuộc lượng traffic

Ví dụ giả định hai ngày mất log xảy ra đúng lúc peak traffic làm telemetry nghẽn:

- Booking **tăng** → hệ thống log **quá tải** → nhiều events không được ghi.
- Analyst nhìn data warehouse thấy **count thấp hoặc NA** → kết luận demand giảm.
- Một mô hình học từ đó có thể dự báo thấp cho peak days về sau.

Đây là tình huống missingness **có thể MNAR**, đòi hỏi thông tin từ hệ thống khác.

Cách điều tra:

1. Kiểm access logs/API gateway counters/queue lag, không chỉ bảng phân tích.
2. Đối chiếu số `request_id` của payment, booking confirmation và event bus với warehouse.
3. Xác định sự cố mất **toàn bộ ngày hay một phần partitions**.
4. Xem missingness theo vùng, app version, device, channel và timestamp.
5. Kiểm việc retry/backfill có tạo **duplicate** khi nguồn phục hồi.
6. Khi chưa đủ căn cứ, tạo **sensitivity bounds/scenarios**, không tự suy NA là số gần trung bình.
7. Gắn dữ liệu `data_status` và `source_quality` vào downstream forecast/experiment.

Nếu outage tập trung ở treatment arm, phân khúc VIP hoặc giờ cao điểm, việc bỏ incomplete rows có thể gây **selection bias có hệ thống**. Đừng dùng sự cân bằng số lượng NA giữa các tuần/nhóm làm bằng chứng thiếu ngẫu nhiên.

## 43. Backtest đúng: tách thời điểm biết dữ liệu và thời điểm sự kiện

Một mô hình dự báo booking hằng ngày có thể dùng `lag_7`, moving average, weekday, lịch giao và ad-plan. Nhưng evaluation phải mô phỏng **thông tin thực sự có sẵn tại thời điểm dự báo**.

Giả sử chạy forecast **05/11 lúc 08:00+07**:

- Chưa biết booking cả ngày 05/11.
- Chưa biết booking ngày 12/11 (dùng proxy này là **leakage tương lai**).
- Có thể biết lịch giao dự kiến và ngân sách quảng cáo đã lên kế hoạch, nhưng **không** biết cost actual sau khi kết thúc tuần.
- Một số events ngày 04/11 có thể mới ingest sau 08:00; cần data availability cutoff.
- Không nên nhìn dữ liệu đã backfill sau ngày 05/11 rồi giả đó là information set của forecast origin 05/11.

### Quy trình rolling-origin đề xuất

1. Xác định forecast horizon: dự báo \(y_{t+1}\) hay \(y_{t+7}\).
2. Với từng origin \(t\), xây snapshot **`known_at <= t`**, business-time `event_at <= t`.
3. Tạo features lịch (weekday/holidays) đã biết trước, lagged actual đã mature, baseline đã fit trên training.
4. Nếu cần impute, **fit imputer chỉ trên training history đến \(t\)**, không trên toàn bộ data sau test.
5. Dự báo cho future horizon và lưu `origin_at`, `target_window`, `model_version`, `source_watermarks`.
6. Khi actual target đủ mature, tính MAE/WAPE/sMAPE tùy mục tiêu; đánh giá trên những target có chứng cứ hoặc theo policy handling missingness đã đăng ký.
7. Đo missingness per fold và so sai số giữa các ngày thứ/market/channel.
8. Nếu target thiếu do outage, không chấm điểm mô hình bằng một **0 giả**; báo missing target và đánh giá coverage.

**Không dùng random train/test split** khi quan sát ngày có quan hệ phụ thuộc thời gian, sự kiện mùa vụ hoặc backfills. Chia theo **các mốc thời gian** với information availability được mô phỏng đúng.

### Chọn metric dự báo có ý nghĩa

MAE (mean absolute error) theo số booking/ngày:

\[
\mathrm{MAE}=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

Chỉ tính trên **\(y_i\) có đủ dữ liệu authoritative**, và công bố `n`/coverage. Nếu 0 ngày 08/11 là thật, nó vẫn thuộc tập chấm điểm nếu policy không có lý do loại hợp lệ.

Đối với WAPE:

\[
\mathrm{WAPE}=
\frac{\sum_i|y_i-\hat y_i|}{\sum_i|y_i|},
\]

cần xử lý trường hợp mẫu số bằng 0. Không dùng target `NaN` vừa được fill bởi chính mô hình để chấm điểm forecast như thể là ground truth.

## 44. Hệ quả quản trị: dữ liệu hoàn chỉnh không đồng nghĩa suy luận nhân quả hợp lệ

Ngay cả khi khôi phục đủ bookings 05/11 và 11/11, sự tương quan giữa ads weekly spend và booking weekly total **không tự chứng minh ads tạo tăng trưởng**:

- Nhu cầu có seasonality/holiday hoặc chiến dịch khác.
- Ngân sách quảng cáo có thể tăng **vì dự báo demand tăng** (reverse causality).
- Có lag từ ad impression đến booking.
- Booking requests có thể đến từ organic, referrals, CRM và khách quay lại.
- Giá, availability, lỗi payment, mix vùng và partner có thể thay đổi.
- Một kỳ chỉ có 2 tuần không đủ nhận dạng xu hướng hay sai số thống kê.

Nếu câu hỏi là **“quảng cáo có làm tăng booking không?”**, thiết kế có thể cần holdout, geo-experiment, A/B test theo eligible users hoặc chiến lược nhân quả phù hợp. Nếu câu hỏi chỉ là **“chi phí ads tuần này bao nhiêu?”**, dùng weekly actual 7m và 9m, không cần gán chi phí mỗi ngày.

**Mất dữ liệu outcome** trong experiment có thể làm lệch ITT estimate. Phải xác minh nguồn outcome độc lập với treatment, xử lý missingness cùng ngưỡng chất lượng và báo sensitivity nếu không thể khôi phục.

## 45. Mẫu memo cho đội Product, Data, Operations và Finance

> **Câu hỏi:** Booking requests có tăng ở tuần 09–15/11/2026 không, khi nguồn booking có ngày thiếu và nguồn ads/giao hàng có lịch khác nhau?  
> **Tập dữ liệu:** 14 ngày lịch (02–15/11) của nền tảng thuê tài sản, 12 ngày booking xác minh, thiếu 05/11 và 11/11 do telemetry; 08/11 là **0 thật**. Nguồn fulfillment có 10 ngày service Mon–Fri; ads chỉ có chi phí **7m VND W1, 9m VND W2**. Các số liệu là hư cấu để huấn luyện.  
> **Kết quả đủ tin cậy:** Tổng booking **đã biết** là 1.275 từ 12/14 ngày (coverage 85,71%). W1 có 580 known requests, W2 695; **không phải full-week totals**. Mức +19,83% là chênh partial, **không phải WoW final**.  
> **Sensitivity:** giả định thay hai ô NA bằng same-weekday proxy cho W1=720, W2=825 và WoW **+14,58%**; với bound 0–200/ngày, WoW có thể từ **−10,90% tới +54,31%**. Cả hai cách đều không thay thế backfill actual; không phải confidence intervals.  
> **Nguồn khác:** Hoạt động giao có 317 delivered/297 on-time W1, 338/319 W2, tỷ lệ chung **616/655=94,05%**. Không chia rate cho cuối tuần đóng lịch. Ads weekly actual **16m VND** qua hai tuần; daily allocation nếu cần phải ghi là modeled.  
> **Khuyến nghị:** Không công bố WoW booking final; điều tra/source backfill 05/11 và 11/11, giữ zero verified, đối soát event-time/tz/watermark, gắn `is_complete` và `as_of`. Tiếp tục theo dõi fulfillment và ads ở đúng grain. Chỉ dự báo hoặc ra quyết định sau sensitivity phù hợp với rủi ro, không biến tỷ lệ quan sát thành kết luận nhân quả.  
> **Giới hạn:** Chưa có chi tiết sự cố pipeline, lịch sử đủ dài, variance hay đo lường hiệu quả can thiệp; hai tuần không đủ để kết luận seasonality/causality.

### Bốn câu viết báo cáo cần tránh

1. “Không có row booking 05/11 nên số booking bằng 0.” — **Sai:** source gap.
2. “Cả hai tuần thiếu một ngày nên tỷ lệ +19,83% vẫn đúng.” — **Không có căn cứ:** thiếu **khác weekday** và có thể không ngẫu nhiên.
3. “Ads W1 7m nên ngày nào cũng tiêu 1m thực tế.” — **Sai:** nguồn chỉ có total tuần.
4. “On-time rate là trung bình của mười phần trăm theo ngày.” — **Sai phạm vi:** tổng đúng phải là \(616/655\).

## 46. Những sai lầm thường gặp và cách sửa

| Sai lầm | Vấn đề | Cách làm đúng |
| --- | --- | --- |
| Dùng `fillna(0)` cho mọi source | Gộp nguồn mất với zero thật | Data status + independent completeness |
| Xóa ngày NA khỏi timeline | Trục ngày không đều, mô hình học khoảng sai | Reindex full expected calendar |
| Dùng `resample().sum()` rồi gọi total final | Mặc định skip NA tạo partial total | Valid day count và strict `min_count` |
| Mặc định calendar source luôn 7/7 | Fulfillment có business days, holidays | Calendar theo nguồn, vùng, partner |
| Coi cuối tuần giao không có ca là 0% on-time | Denominator 0, tỷ lệ không áp dụng | N/A rate, có thể 0 count nếu business xác nhận |
| Coi cuối tuần không có giao nên booking bằng 0 | Nguồn booking 24/7 | Lịch booking riêng |
| Tính on-time rate bằng average daily percentages | Bỏ trọng số deliveries | SUM ontime/SUM delivered |
| Lấy 616/742 mà đặt tên among delivered | Nhầm denominator | 616/655 among delivered; 616/742 among scheduled |
| Lấy 0 thật 08/11 làm missing/outlier rồi xóa | Mất tín hiệu quan sát | Giữ 0 và nêu cách xác minh |
| Lấy 1.275 là total 14 ngày | Chỉ tổng 12 ngày | Gắn partial known sum và coverage |
| Gọi 580/695 là full-week totals | Thiếu một ngày mỗi tuần | Strict weekly totals = NA |
| Gọi +19,83% là WoW demand đã được xác nhận | Missing weekdays khác nhau | Backfill hoặc báo sensitivity |
| Coi proxy 720/825 là actual | Kịch bản dùng số khác tuần | Cột estimated, không overwrite |
| Dùng dữ liệu 12/11 để forecast tại 05/11 | Tương lai bị rò vào quá khứ | Rolling origin / information cutoff |
| Coi bound ± là 95% CI | Interval giả định không có xác suất | Nhãn sensitivity bounds |
| Coi data-as-of sau ngày báo cáo là đầy đủ | Partition/source có thể thiếu | Watermark + lineage + reconcile |
| Group bằng UTC date rồi gọi local booking day | Events gần 17:00Z bị lệch ngày | `tz_convert` trước local date |
| Lấy giờ VN làm UTC khi lưu | Lệch 7 giờ, bucket sai | Store UTC aware timestamp |
| Tự áp lịch 24h tại timezone có DST | Có ngày 23h/25h | Tính elapsed time bằng UTC |
| Join ads weekly vào 7 daily rows rồi SUM | Ads bị nhân 7 | Join weekly-weekly hoặc allocation tagged |
| Daily ad spend bằng weekly/7 gọi actual | Không có bằng chứng phân phối daily | Modeled allocation only |
| Coi ad spend / bookings = CAC | Booking != acquired customers; attribution thiếu | CAC theo paid acquired users mới |
| Cộng snapshot inventory của 7 ngày | Stock bị nhân 7 | End-of-period stock và freshness |
| Trung bình daily p95 | Percentile không tuyến tính theo bucket | Recalculate from raw distribution |
| Cộng unique daily users thành weekly uniques | Người lặp giữa ngày bị đếm lại | Distinct IDs trên union tuần |
| Ffill daily bookings | Flow không phải stock | Không ffill count |
| Ffill stock không TTL | Snapshot quá cũ | Age/freshness guard |
| Nội suy count có peak bằng tuyến tính rồi gọi observed | Sinh số không có thật | Estimate riêng + uncertainty |
| Trung bình 3 sensor samples đo irregular | Samples không đại diện thời gian bằng nhau | Time-weighted mean + TTL |
| Coi sensor TTL coverage 46,67% là đủ final | 80 phút của window 150 phút unknown | Provisional, điều tra |
| Ghép late event vào ngày ingest | Số event-day bị lệch | Rebucket theo event_at, restatement |
| Lọc incomplete rows khỏi A/B rồi đo uplift | Selection có thể phụ thuộc treatment | ITT và sensitivity missingness |
| Split random ngày train/test time series | Leakage mùa vụ và thời gian | Rolling-origin evaluation |
| Chấm forecast trên giá trị đã impute | Ground truth không còn độc lập | Score authoritative targets, report coverage |
| Dùng hai tuần để suy weekday seasonality chắc chắn | Mẫu rất ngắn và thiếu ngày | Thu thập dài hạn và validate |
| Gọi mọi chênh được tính là causal uplift | Confounding và lag | Thử nghiệm/thiết kế nhân quả |
| Sửa lịch sử không version sau backfill | Không tái lập được report cũ | Snapshot/restatement audit |
## 47. Bài tập thực hành: xử lý lịch không đầy đủ và dữ liệu lệch tần suất

**Dữ kiện duy nhất:** ca booking **02–15/11/2026** theo giờ Việt Nam tại mục 3–4: 14 ngày kỳ vọng, 12 ngày bookings có dữ liệu, missing 05/11 và 11/11, ngày 08/11 bằng 0 thật. Tuần W1 Mon 02–Sun 08 và W2 Mon 09–Sun 15. Fulfillment chỉ Mon–Fri; ads W1 7 triệu, W2 9 triệu. Các bài hỏi scenario là **giả định**, không phải số phát sinh thật. **Tự làm trước khi xem mục 48.**

### Phần A — thời gian, grain và phân loại gap

1. Cửa sổ phân tích theo thời gian địa phương là gì? Vì sao nên viết dạng nửa mở?
2. `event_at` và `ingested_at` khác nhau thế nào khi một booking tới warehouse ngày hôm sau?
3. Booking có lịch kỳ vọng bao nhiêu ngày? Giao hàng có lịch kỳ vọng bao nhiêu ngày?
4. Kể hai ngày booking có trạng thái **SOURCE_GAP**.
5. Vì sao ngày 08/11 bằng 0 có thể giữ là actual trong khi 05/11 không thể gán 0?
6. Một ngày cuối tuần fulfillment đóng lịch: count deliveries và on-time rate nên thể hiện thế nào?
7. “Lịch đã đủ 14 dòng” có đồng nghĩa “số booking đủ 14 ngày” không?
8. Khi nguồn ghi log theo event nhưng bảng không có row một ngày, cần kiểm thông tin nào trước khi suy 0?
9. `weekly_ads_spend=7.000.000` có phải số chi cho **mỗi** ngày tuần W1 không?
10. Vì sao một yêu cầu có nhiều retries/tickets không nên tạo nhiều booking requests trên báo cáo?

### Phần B — tổng theo ngày, tuần và bounds

11. Tính tổng booking được quan sát từ 12 ngày.
12. Tính số ngày thiếu và coverage phần trăm của 14 ngày.
13. Tính missing rate phần trăm.
14. Tính trung bình booking trên **12 ngày được quan sát**.
15. Nếu sai lầm điền 0 cho hai missing days, trung bình trên 14 ngày thành bao nhiêu?
16. Tính partial known sum W1 và coverage W1.
17. Tính partial known sum W2 và coverage W2.
18. Tính tỷ lệ chênh **giữa hai partial sums**; nên gắn nhãn gì?
19. Vì sao không được gọi câu 18 là WoW growth final ngay cả khi hai tuần đều thiếu một ngày?
20. Với same-weekday proxy: 05/11 nhận 140 từ 12/11, tính scenario W1.
21. Với same-weekday proxy: 11/11 nhận 130 từ 04/11, tính scenario W2.
22. Tính WoW trên hai tuần **đã điền theo kịch bản** và tổng booking 14 ngày trong kịch bản.
23. Nếu giả định mỗi ngày mất trong đoạn [0,200], tìm lower/upper bound của W1 và W2.
24. Từ câu 23, tìm bound nhỏ nhất và lớn nhất của WoW; vì sao đây **không** là CI 95%?

### Phần C — hợp nhất tần suất và chọn metric đúng

25. Tính W1/W2/tổng **scheduled, delivered, on-time** từ bảng fulfillment.
26. Tính tỷ lệ on-time **trong số delivered** W1, W2 và toàn 2 tuần.
27. Tính \(616/742\). Vì sao nó không được đặt tên “on-time rate among delivered”?
28. Ngày 08/11 không có ca giao, mẫu số scheduled bằng 0; vì sao tỷ lệ on-time trên scheduled là N/A thay vì 0%?
29. Nếu bắt buộc phân bổ đều ads **cho mục tiêu mô hình**, daily spend W1/W2 là bao nhiêu? Nó có phải actual từng ngày?
30. Tổng chi phí ads hai tuần là bao nhiêu? Nếu lặp nguyên giá trị ads W1 7 triệu vào 7 ngày rồi `SUM`, W1 bị báo sai thành bao nhiêu?
31. Với scenario W1 720 bookings, tính 7 triệu/720; vì sao đây không phải CAC?
32. Active listings cuối ngày là **stock**. Khi chuyển daily→weekly, dùng `SUM` hay snapshot cuối kỳ? Cần guardrail gì?
33. Unique active users theo từng ngày có được cộng để ra unique users theo tuần không? Vì sao?

### Phần D — irregular measurements, UTC, code và chất lượng

34. Sensor queue tại 09:00=8, 09:10=20, 10:00=4: tính arithmetic mean của ba samples.
35. Với TTL30 phút, các valid durations là 10/30/30 phút: tính valid-time weighted mean, valid-time coverage trên horizon 150 phút và số phút unknown.
36. Nếu bỏ TTL và giữ queue level tới sample tiếp theo/11:30, time-weighted mean trên 150 phút bằng bao nhiêu và giả định có đáng tin mặc định không?
37. Hai UTC timestamps `2026-11-02T16:59:00Z` và `2026-11-02T17:01:00Z` thuộc những ngày nào ở Việt Nam?
38. Trong SQL event log không có booking row 08/11; khi nào `COALESCE(count,0)` là hợp lệ, và khi nào phải giữ NULL?
39. Khi join bảng ads week vào bảng booking day, điều gì xảy ra nếu `SUM(weekly_ads_spend)` trên 7 daily rows? Nêu sửa đúng.
40. Trong 14 ngày ca này, có cửa sổ rolling 7 ngày nào **đủ 7 booking observations** không? Một rolling mean `min_periods=5` thực sự đo gì?

### Phần E — ra quyết định và giới hạn suy luận

41. Phân biệt MCAR, MAR, MNAR ở mức giả định và nêu một cơ chế outage có thể MNAR.
42. Vì sao proxy 12/11→05/11 tạo **future leakage** nếu dùng để forecast tại 05/11?
43. Mô tả backtest rolling-origin có `known_at` cutoff và nêu điều cần tránh khi chấm sai số forecast.
44. Viết memo **120–180 từ** gửi Product và Operations: có đủ bằng chứng WoW tăng không; những kết quả nào đáng tin, sensitivity nào chỉ giả định, việc gì cần làm?
45. Viết checklist 8–10 dòng cho một pipeline daily→weekly→forecast hỗn hợp bookings, deliveries, ads và irregular sensor.

## 48. Tự đối chiếu 45 bài tập

1. **[02/11/2026 00:00+07, 16/11/2026 00:00+07)**; cửa sổ nửa mở tránh đếm events đúng 00:00 của ngày biên vào hai kỳ.
2. `event_at` là lúc booking thực tế xảy ra và quyết định local day; `ingested_at` là lúc warehouse nhận nó. Event 11/11 có thể về ngày 12/11 nhưng vẫn thuộc 11/11 khi báo theo event-time.
3. Booking **14/14 ngày lịch**, fulfillment **10 ngày làm việc (Mon–Fri)**; 4 ngày cuối tuần đóng ca trong giả định.
4. **05/11/2026**, **11/11/2026**.
5. Ngày 08/11 có chứng cứ **COMPLETE và không có booking**; 05/11 bị mất nguồn nên unknown, không suy 0.
6. Nếu xác nhận không có ca và không giao, delivery count có thể là **0 theo nghĩa flow**; tỷ lệ on-time có mẫu số 0 là **N/A**, không 0% hay 100%.
7. **Không.** Timeline complete 14 rows nhưng chỉ **12/14 actual booking days**.
8. Kiểm source completeness, partitions, watermark, cohort maturity và ledger xác nhận zero; nếu nguồn chưa đủ thì NULL.
9. **Không.** 7m là tổng tuần; mỗi ngày thực không biết. Daily \(1m\) chỉ là allocation giả định.
10. Grain là một logical booking `request_id`, retries/tickets có thể nhiều hàng; phải dedup/canonicalize trước count.
11. **1.275 requests** là tổng **12 ngày đã biết**, không phải full 14-day total.
12. Thiếu **2 ngày**; coverage \(12/14=\boxed{85,71\%}\).
13. Missing rate \(2/14=\boxed{14,29\%}\).
14. \(1.275/12=\boxed{106,25\ \mathrm{requests/observed\ day}}\).
15. \(1.275/14\approx\boxed{91,07\ \mathrm{requests/calendar\ day}}\), nhưng là **kết quả sai vì fill 0 không có chứng cứ**.
16. W1 observed \(100+120+130+150+80+0=\boxed{580}\), coverage \(6/7=\boxed{85,71\%}\).
17. W2 observed \(110+125+140+160+90+70=\boxed{695}\), coverage \(6/7=\boxed{85,71\%}\).
18. \(695/580-1\approx\boxed{+19,83\%}\). Ghi **partial observed difference, not official WoW**.
19. W1 thiếu **Thứ Năm**, W2 thiếu **Thứ Tư**, day-of-week demand khác và outage có thể liên quan traffic; không chứng minh cùng missing bias.
20. \(580+140=\boxed{720}\) bookings **theo kịch bản**.
21. \(695+130=\boxed{825}\) bookings **theo kịch bản**.
22. \(825/720-1\approx\boxed{+14,58\%}\); tổng \(720+825=\boxed{1.545}\) bookings, **không phải actual đã backfill**.
23. W1 \([580,780]\), W2 \([695,895]\) nếu unknown count mỗi ngày thuộc [0,200].
24. Minimum \(695/780-1\approx\boxed{-10,90\%}\); maximum \(895/580-1\approx\boxed{+54,31\%}\). Đây là bounds do giả định 0–200, **không** có coverage probability của CI.
25. W1 **363 scheduled/317 delivered/297 on-time**; W2 **379/338/319**; total **742/655/616**.
26. W1 \(297/317\approx\boxed{93,69\%}\), W2 \(319/338\approx\boxed{94,38\%}\), total \(616/655\approx\boxed{94,05\%}\).
27. \(616/742\approx\boxed{83,02\%}\). Denominator scheduled (742) khác delivered (655); metric có thể gọi “on-time among scheduled” nếu policy phù hợp, không đổi tên tùy ý.
28. Không có opportunity scheduled; \(0/0\) không xác định. Một tỷ lệ đúng hạn **không áp dụng** không phải tỷ lệ thất bại.
29. W1 \(7m/7=\boxed{1.000.000\ \mathrm{VND/ngày}}\). W2 \(9m/7\approx\boxed{1.285.714,29\ \mathrm{VND/ngày}}\). **Model allocation**, không actual.
30. Tổng **16.000.000 VND**; lặp 7m cho 7 days rồi cộng thành **49.000.000 VND** sai.
31. \(7.000.000/720\approx\boxed{9.722,22\ \mathrm{VND/booking\ request}}\) trên **kịch bản**. CAC cần users acquired và attribution, không phải requests tổng.
32. Lấy **end-of-week snapshot**, có `observed_at`, `max_age`, `status`; không cộng stock snapshot bảy ngày thành stock tuần.
33. **Không**: cùng user có thể xuất hiện nhiều ngày; lấy `COUNT(DISTINCT user_id)` trên union event IDs cả tuần.
34. \((8+20+4)/3=\boxed{10,67}\) queue items/sample, không time-weighted.
35. Weighted queue-minutes \(8(10)+20(30)+4(30)=\boxed{800}\). Valid 70 phút; mean \(800/70\approx\boxed{11,43}\), coverage \(70/150=\boxed{46,67\%}\), unknown **80 phút**.
36. Không TTL: valid durations **10/50/90**, weighted sum \(8(10)+20(50)+4(90)=1.440\), mean \(\boxed{9,60}\) trên 150 phút. Giả định hold 90 phút sau sample cuối có thể **không đáng tin**, cần TTL/heartbeat.
37. `16:59Z` = **02/11 23:59+07**, thuộc 02/11. `17:01Z` = **03/11 00:01+07**, thuộc 03/11.
38. Chỉ khi **independent source completeness** xác nhận ngày 08 `COMPLETE`, không có events mới là zero; nếu status thiếu/SOURCE_GAP/NOT_MATURE, giữ NULL.
39. Weekly ad 7m lặp lên 7 days sẽ bị nhân thành **49m** nếu SUM; giữ grain tuần và join weekly aggregates, hoặc allocation có `is_modeled` và không cộng weekly totals nhiều lần.
40. **Không có** cửa sổ 7 calendar days nào đủ 7 actual values, vì hai missing cách 6 ngày; rolling strict NA. `min_periods=5` tính average trên **ít nhất 5 observations trong 7-day window**, có thể 5 hoặc 6 ngày, không là trung bình đủ 7 ngày.
41. MCAR thiếu độc lập với giá trị/nhân tố khác; MAR thiếu phụ thuộc covariates đã quan sát; MNAR còn phụ thuộc giá trị unobserved. Ví dụ traffic peak làm log collector quá tải, chính những ngày booking cao bị missing nhiều hơn.
42. Tại forecast origin 05/11 chưa xảy ra 12/11; dùng booking140 của 12/11 để điền 05/11 là **look-ahead leakage**, tạo backtest quá lạc quan.
43. Mỗi origin chỉ dùng records **known/ingested trước cutoff**, fitting imputer/transform trên training quá khứ; score khi target đủ authoritative và báo valid target coverage. Không random split ngày hay chấm forecast trên số target vừa được mô hình tự điền.
44. Memo đạt nếu nêu 14 calendar days, 12 known, 05/11 và 11/11 missing, 08/11 confirmed zero; known sum1.275; W1/W2 partial580/695 nhưng không WoW final; scenario720/825 → +14,58%, bounds−10,90..+54,31 giả định; delivery616/655=94,05%, ads7m/9m weekly; đề xuất backfill, nguồn completeness/UTC calendar, không suy causal impact.
45. Checklist tốt có: **cohort & timezone**, **expected calendar per source**, **source status zero/gap**, **dedup request IDs**, **event/ingestion cutoff**, **strict weekly aggregate with coverage**, **rate numerator/denominator**, **weekly ads join one-to-one**, **imputation flag/anti-leak backtest**, **TTL for irregular sensor**, **snapshot/version/QA** và **stakeholder metric signoff**.

## 49. Checklist vận hành: lịch, tần suất và thiếu dữ liệu

~~~text
PHẠM VI VÀ THỜI ĐIỂM
[ ] Metric names, entity/grain và đơn vị được ghi thành data contract.
[ ] Booking cohort [2026-11-02, 2026-11-16) Asia/Ho_Chi_Minh.
[ ] Event UTC aware -> convert local timezone BEFORE date/week grouping.
[ ] Chọn Mon-Sun weekly windows, cùng week_start/end exclusive.
[ ] Đặt riêng event_at, ingested_at, data_as_of, source_watermark.
[ ] Xác định độ trễ event/outcome và source maturity trước final.

LỊCH VÀ QUALITY
[ ] Booking expected 14/14 calendar days (24/7).
[ ] Fulfillment expected 10 Mon-Fri service days trong ví dụ.
[ ] Mở ca thực tế, lễ/vùng/partner calendar có version nếu production.
[ ] Booking ngày 05/11 SOURCE_GAP, 11/11 SOURCE_GAP.
[ ] Booking 08/11 CONFIRMED_ZERO = 0.
[ ] Số ngày booking actual 12/14, coverage 85.71%, missing 14.29%.
[ ] Không coi no-row tự động bằng 0 nếu thiếu audit completeness.
[ ] Calendar rows được tạo đủ nhưng không ghi đè source gaps bằng zero.
[ ] Có trường PENDING/UNKNOWN và cảnh báo quality cho downstream.
[ ] Timestamp trùng, timezone sai, negative count được quarantine.

BOOKING VÀ WEEKLY AGGREGATION
[ ] Known booking sum 1,275 trên 12 actual days, không phải full 14.
[ ] Observed mean 1,275/12=106.25; zero-fill wrong mean ~91.07.
[ ] W1 partial known 580 (6/7), W2 695 (6/7).
[ ] W1/W2 strict full-week totals NA do missing.
[ ] Partial ratio +19.83% KHÔNG phải official WoW.
[ ] Same-weekday scenario W1 720, W2 825, WoW +14.58%.
[ ] Proxy scenario không được coi là actual hoặc không cờ imputation.
[ ] Bound 0..200 giả định -> WoW [-10.90%,+54.31%], not CI.
[ ] Rolling 7-day sum min_periods=7 -> NA trong ca.
[ ] Không có future leakage từ 12/11 khi forecast tại 05/11.

FULFILLMENT VÀ TỶ LỆ
[ ] W1 363 scheduled, 317 delivered, 297 on-time.
[ ] W2 379 scheduled, 338 delivered, 319 on-time.
[ ] Total 742 scheduled, 655 delivered, 616 on-time.
[ ] On-time among delivered =616/655~94.05%.
[ ] On-time among scheduled =616/742~83.02%, tên khác.
[ ] Weekend closed rates N/A, không 0%.
[ ] Cộng numerator/denominator trước khi tính rate nhiều ngày.
[ ] Không lấy deliveries cùng ngày chia bookings để suy conversion.

TẦN SUẤT KHÁC VÀ GRAIN
[ ] Ads week W1=7m VND, W2=9m VND, total 16m.
[ ] Weekly ads không lặp 7 lần qua daily join.
[ ] Daily ad allocation nếu có ghi MODELLED, không là daily actual.
[ ] Flow=sum complete periods, stock=end-snapshot, rate=ratio pooled.
[ ] Unique users/week = distinct union, không cộng daily unique.
[ ] Percentile pooled phải lấy event-level hoặc mergeable distribution.

IRREGULAR SENSOR / FORECAST
[ ] Sensor 8/20/4 tại 09:00/09:10/10:00, TTL30min.
[ ] Valid durations 10+30+30=70/150min, coverage 46.67%.
[ ] Weighted valid mean 800/70~11.43, provisional do coverage thấp.
[ ] Không ffill vô hạn snapshot và không interpolate count thành actual.
[ ] Rolling-origin train/test chỉ dùng known-at-forecast information.
[ ] MAE/WAPE chỉ chấm trên target đủ chứng cứ và báo coverage.
[ ] Sensitivity/uncertainty có provenance, không gắn nhãn CI giả.

TRUY VẾT VÀ RA QUYẾT ĐỊNH
[ ] Request IDs stable và dedup; joins theo đúng grain.
[ ] Backfill events quy về event-time, không ngày ingest.
[ ] Snapshot metric_definition_version, calendar_version, source_as_of.
[ ] Chênh report sau correction được restate và ghi lý do.
[ ] Data/Operations/Finance/Product phê duyệt data contract.
[ ] Không đánh đồng tương quan ads–bookings là causal uplift.
[ ] Dashboard final khóa WoW khi không đủ completeness.
~~~

## 50. Kết luận: giữ trung thực khoảng trống trước khi tính xu hướng

Trong dữ liệu giả định 14 ngày, booking requests là **flow theo lịch 24/7**, giao tài sản chỉ theo **10 ngày phục vụ Mon–Fri** và quảng cáo được cung cấp **theo hai tuần**. Hai ngày booking mất nguồn **05/11 và 11/11** không phải hai ngày có giá trị 0; trái lại **08/11 có 0 thật đã xác minh**.

Tổng booking quan sát **1.275** từ **12/14 ngày**, nên **coverage chỉ 85,71%**. W1 có **580** và W2 có **695** requests đã biết; tỷ lệ chênh **+19,83%** không phải tăng trưởng WoW final. Kịch bản thay bằng cùng thứ cho **720/825 và +14,58%**, nhưng chỉ là sensitivity. Với giới hạn 0–200/ngày do người phân tích giả định, WoW còn có thể nằm trong \([-10,90\%;+54,31\%]\), cho thấy kết luận tăng trưởng chưa được nhận dạng từ dữ liệu thiếu.

Nguồn fulfillment hoàn chỉnh cho **742 lượt scheduled, 655 delivered, 616 on-time**, cho tỷ lệ **94,05% trên delivered**; cuối tuần đóng lịch không được gắn SLA 0%. Ads weekly **7 triệu/9 triệu VND** không xác định actual spend của từng ngày. Cảm biến queue với ba timestamp không đều cần **trọng số thời gian và TTL**, cho valid weighted mean **11,43** trên **70/150 phút có dữ liệu**, chứ không đủ để nói về toàn bộ 150 phút.

**Ghi nhớ:** Trước khi `resample`, `asfreq`, `ffill`, `interpolate` hay tính moving average, cần biết **metric là flow/stock/rate hay snapshot**, **lịch nào được kỳ vọng**, **khoảng nào là zero thật/structural gap/source gap/not mature**, **ngày nào thuộc timezone và business week**, và **dữ liệu đã sẵn tại thời điểm quyết định hay chưa**. Một giá trị `NA` được giữ và giải thích đúng đáng tin hơn một giá trị 0 được điền cho đẹp nhưng làm sai kết luận.










