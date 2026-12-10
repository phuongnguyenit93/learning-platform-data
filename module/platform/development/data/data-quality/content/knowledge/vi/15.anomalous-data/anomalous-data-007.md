# Xử lý mùa vụ, xu hướng và nhóm dữ liệu có ít quan sát

**Chương:** Dữ liệu bất thường  
**Module:** `DATA_QUALITY`

Vào thứ Hai, một cửa hàng thường nhận 100 đơn hàng; chủ nhật chỉ khoảng 30 đơn. Nếu cảnh báo được tạo khi số đơn thấp hơn trung bình toàn tuần 40%, gần như chủ nhật nào cũng bị gắn nhãn “bất thường”. Nhưng nếu **thứ Hai chỉ có 40 đơn**, đó có thể là tín hiệu một sự cố thật. Ngược lại, lượng đơn tăng gấp đôi trong dịp khuyến mãi có thể là **biến động hợp lệ** chứ không phải hệ thống ghi trùng dữ liệu.

Một vấn đề khác: nhóm khách hàng lớn có 20 lỗi trên 200 giao dịch (10%); nhóm rất nhỏ có 1 lỗi trên 2 giao dịch (50%). Nhìn tỷ lệ thô, nhóm nhỏ có vẻ đáng báo động hơn, nhưng **hai lần quan sát không đủ** để suy ra tỷ lệ lỗi dài hạn. Nếu một nhóm không phát sinh sự kiện nào, cần phân biệt **thực sự bằng 0**, **không có dữ liệu nhận được**, **chưa đến hạn nạp** và **nhóm không còn hoạt động**.

Phát hiện dữ liệu bất thường (*anomaly detection*) trong `DATA_QUALITY` không phải chỉ tìm con số lớn hoặc nhỏ. Người học cần xác định **mẫu hình kỳ vọng theo thời gian và nhóm**, đo độ lệch trên tập so sánh phù hợp, lượng hóa độ tin cậy rồi **điều tra nguyên nhân**. Bài này tập trung vào ba thách thức thường đi cùng nhau: **mùa vụ (seasonality), xu hướng (trend) và nhóm có ít quan sát (sparse/low-support groups)**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mức nền, mùa vụ, xu hướng, thay đổi cấu trúc, lịch sự kiện đặc biệt** và dao động ngẫu nhiên.
2. Thiết kế **grain, business date, lịch kỳ vọng, snapshot/as-of và mẫu số** trước khi tính ngưỡng.
3. Xây dựng baseline theo **cùng ngày trong tuần/giờ/kỳ**, dùng median/MAD và nhận ra giới hạn của từng phương pháp.
4. Không để **dữ liệu cần kiểm tra lọt vào tập tạo baseline**, không biến ngày thiếu thành 0, không coi ngày khuyến mãi/lễ là ngày thường.
5. Chọn cách xử lý cho nhóm ít mẫu: **không kết luận, mượn thông tin có kiểm soát từ nhóm tương đồng, làm trơn tỷ lệ**, hoặc yêu cầu thêm quan sát.
6. Viết PostgreSQL để dựng lịch kỳ vọng, profiling thiếu dữ liệu, phân loại bất thường mùa vụ, kiểm tra xu hướng và tỷ lệ lỗi theo exposure.
7. Viết Java 17+ để tính robust seasonal score và làm trơn tỷ lệ mà không đánh đồng điểm bất thường với xác suất lỗi.
8. Thiết kế chỉ số, cảnh báo, đánh giá sai báo động, giám sát drift và quy trình điều tra/quarantine/backfill.

## 1. “Bất thường” phải được định nghĩa theo ngữ cảnh

### 1.1. Các kiểu thay đổi khác nhau

| Hiện tượng | Ví dụ | Có chắc là lỗi dữ liệu? | Cách kiểm tra |
| --- | --- | --- | --- |
| **Mùa vụ lặp lại** | Mỗi chủ nhật số đơn giảm. | Không. | So với **những chủ nhật tương đương**. |
| **Xu hướng dài hạn** | Đơn tăng khoảng 5% mỗi tuần do mở rộng kinh doanh. | Không. | Dự báo có xét **trend**, không so cố định với tháng đầu. |
| **Lễ, Tết, khuyến mãi** | Doanh số tăng trong dịp sự kiện. | Không nhất thiết. | Sử dụng lịch nghiệp vụ, phân nhóm **SPECIAL_DAY**. |
| **Đột biến đơn lẻ** | Một ngày tỷ lệ dữ liệu sai format tăng gấp 8. | Nghi vấn. | Xem deploy, nguồn, sự kiện, số mẫu. |
| **Dịch chuyển mức nền** | Từ ngày đổi API, tỷ lệ NULL tăng từ 1% lên 8% kéo dài. | Rất đáng điều tra. | Theo dõi change point, schema/pipeline. |
| **Thiếu dữ liệu** | Ngày đã đến hạn nhưng không có bản ghi từ POS. | Có thể là gián đoạn nguồn. | Đối chiếu manifest, heartbeat, expected cadence. |
| **Nhóm ít quan sát** | Một cửa hàng mới có 2 giao dịch, 1 lỗi. | Chưa đủ chứng cứ về tỷ lệ dài hạn. | Trạng thái LOW_SUPPORT, exposure, hỗ trợ từ cấp cha. |
| **Dữ liệu phát lại/trùng** | Broker replay làm tăng gấp đôi bản ghi. | Có thể lỗi uniqueness. | Phân biệt **lần nhận vật lý** và **sự kiện logic**. |

**Giá trị khác thường không tự chứng minh giá trị sai.** Điểm anomaly là **tín hiệu ưu tiên điều tra**. Một lượng giao dịch tăng thật có thể là kết quả kinh doanh tốt; một chỉ số sai format tăng do triển khai code có thể là lỗi dữ liệu.

### 1.2. Các chiều chất lượng liên quan

| Chiều `DATA_QUALITY` | Khi phát hiện bất thường cần phân biệt |
| --- | --- |
| **Đầy đủ** | Số bản ghi thấp vì nguồn thiếu, hay số giao dịch thật giảm? |
| **Hợp lệ** | Tỷ lệ sai schema/enum/format thay đổi, có đổi phiên bản hợp đồng không? |
| **Chính xác** | Giá trị đúng cú pháp nhưng sai so với nguồn đối chiếu có thẩm quyền? |
| **Nhất quán** | Hai hệ thống bắt đầu lệch nhau sau deploy hay vì dữ liệu đến ở hai thời điểm khác nhau? |
| **Duy nhất** | Số lần tiếp nhận tăng do retry/replay hay số event logic thật tăng? |
| **Kịp thời** | Số bản ghi hôm nay thấp do batch chưa hoàn tất, watermark trễ hay do thiếu thật? |

Một rule “COUNT hôm nay nhỏ hơn trung bình” không chỉ ra chiều nào bị lỗi. Cần gắn **metric definition, source, ngày nghiệp vụ, điểm đo, as-of và evidence**.

## 2. Chốt grain, mẫu số và lịch kỳ vọng trước khi lập baseline

### 2.1. Mỗi metric phải có một định nghĩa

| Metric | Grain | Tử số | Mẫu số/exposure | Những bẫy thường gặp |
| --- | --- | --- | --- | --- |
| Số đơn trong ngày | Tenant × nguồn × khu vực × **business day** | Số đơn logic, đã dedupe theo khóa. | Thường không có mẫu số; cần kỳ vọng lịch/hoạt động. | Retry làm tăng số đơn nếu đếm raw receipts. |
| Tỷ lệ bản ghi invalid | Tenant × nguồn × ngày × rule version | Số bản ghi được kiểm **vi phạm**. | Số bản ghi **đã kiểm đủ điều kiện**. | Nhóm có 1/2 bị so ngang nhóm 100/1.000. |
| Tỷ lệ trùng | Tenant × nguồn × ngày/đợt ingest | Số duplicate groups hoặc số lần nhận dư (phải chọn). | Số event groups/lần nhận tương ứng. | Mẫu số lệch grain. |
| Độ trễ p95 | Tenant × pipeline × cửa sổ | Phân vị lag **hợp lệ**. | Số event so được, kèm backlog chưa ready. | Chỉ đo event đã ready sẽ che sự kiện quá hạn. |
| Tỷ lệ tham chiếu thiếu | Tenant × nguồn × ngày × snapshot parent | Số fact không tìm được parent theo policy. | Số fact bắt buộc tham chiếu, đủ ngữ cảnh. | Parent đến muộn gây kết luận khác theo as-of. |

**Không thể phát hiện bất thường trên số không có mẫu số rõ**. Đặc biệt, một tỷ lệ 50% trên 2 giao dịch không tương đương 50% trên 20.000 giao dịch.

### 2.2. Mốc thời gian nào được dùng?

| Mốc | Công dụng | Rủi ro |
| --- | --- | --- |
| `event_at` | Phân ngày sự kiện thật theo hợp đồng. | Nguồn có thể gắn sai zone/clock; late arrival. |
| `gateway_received_at` | Phân cửa sổ tiếp nhận. | Có thể đo khác số giao dịch của ngày nghiệp vụ. |
| `ready_at` | Đo khi dữ liệu đã sẵn sàng. | Chưa ready không được coi là lag = 0. |
| `business_date` | Ngày báo cáo theo tenant/store/zone. | Cần chuyển instant theo **zone nghiệp vụ được duyệt**. |
| `as_of` | Mốc chốt snapshot và điều kiện “đã đủ dữ liệu chưa?”. | Dùng dữ liệu sau as-of gây **rò rỉ tương lai**. |

Trong các ví dụ, `business_date` đã được chuẩn hóa về **ngày nghiệp vụ** đúng hợp đồng. Không so chuỗi ngày theo UTC với ngày địa phương; những ngày đổi DST có thể dài **23 hoặc 25 giờ**. Nếu so số lượng theo giờ, phải xác định **giờ local không tồn tại hoặc xuất hiện hai lần** để không báo giả.

### 2.3. “Không có dòng” khác “giá trị bằng 0”

| Tình trạng nguồn | Dòng trong metric table | Ý nghĩa và hành động |
| --- | --- | --- |
| **COMPLETE, count = 0** | Có bản ghi đối soát, manifest xác nhận kỳ đã hoàn tất. | Số 0 thật, có thể là anomaly nếu nguồn **được kỳ vọng hoạt động**. |
| **NO_ROW** | Không có dòng/manifest metric ngày đó. | Chưa biết số liệu; **không** `COALESCE(NULL,0)`. |
| **PENDING** | Batch chưa chốt hoặc đang trong thời gian cho phép. | Không kết luận PASS/FAIL, theo dõi deadline. |
| **CHECK_ERROR** | Query, source hoặc snapshot lỗi. | Không biến lỗi kiểm tra thành 0 hay PASS. |
| **NOT_EXPECTED** | Nguồn nghỉ, ngừng hoạt động hoặc kỳ không có lịch gửi. | Không báo “mất dữ liệu” khi nguồn **không phải** gửi. |
| **LATE_CORRECTION** | Số liệu kỳ cũ được cập nhật sau khi chốt. | Giữ kết quả as-of cũ và một bản restatement/version mới. |

Muốn phân biệt các trạng thái phải có **lịch nguồn kỳ vọng, trạng thái hoàn tất/heartbeat, source manifest và giờ chốt**. Đếm trên bảng hiện có sẽ không nhìn thấy **toàn bộ nguồn đã biến mất**.

### 2.4. Cửa sổ so sánh không chứa điểm cần kiểm tra

Với ngày cần đánh giá \(t\), dữ liệu tạo baseline phải là những ngày **đã hoàn tất và đã được ghi nhận tại as-of** **trước** \(t\), hoặc một bộ baseline đã đóng băng có version:

\[
\operatorname{Baseline}(t)
=f(y_{t-1},y_{t-2},\dots;\text{calendar},\text{snapshot})
\]

Tuyệt đối không đưa \(y_t\) vào mẫu tính median/trung bình rồi đem \(y_t\) so với chính baseline ấy; việc này làm giảm tín hiệu bất thường. Khi backtest, phải mô phỏng đúng **thông tin đã biết ở từng as-of**, tránh dùng correction/nhãn sự kiện ở tương lai.

## 3. Mùa vụ: so cùng loại thời điểm trước khi so giá trị

### 3.1. Những mùa vụ thường có trong dữ liệu

- **Trong ngày:** giờ cao điểm POS, chu kỳ job đêm, lịch máy chủ chạy batch.
- **Trong tuần:** ngày làm việc so với cuối tuần; khác nhau theo quốc gia/đơn vị.
- **Theo tháng/quý:** cuối kỳ kế toán, chu kỳ chốt hóa đơn.
- **Theo năm:** mùa du lịch, kỳ nghỉ, ngày lễ và Tết.
- **Lịch thay đổi:** Tết âm lịch, ngày sự kiện không cố định, lịch nghỉ theo thị trường.
- **Theo nhóm:** cùng thứ Hai nhưng cửa hàng trong trung tâm thương mại và điểm bán văn phòng có chu kỳ khác nhau.

Một ngưỡng cố định cho mọi ngày có thể báo sai ở cả ngày bình thường lẫn ngày đặc biệt.

### 3.2. Lịch đặc biệt không phải chỉ là một biến Boolean “holiday”

Một ngày có thể thuộc:

~~~text
NORMAL_WORKDAY
WEEKEND
PUBLIC_HOLIDAY
TET_PERIOD
PROMOTION
PLANNED_SHUTDOWN
UNEXPECTED_OUTAGE
DATA_BACKFILL_WINDOW
~~~

Các nhãn này **không nhất thiết loại trừ nhau**. Ví dụ khuyến mãi có thể rơi vào cuối tuần. Nên lưu **calendar version** và nhiều cờ phù hợp, thay vì chỉ dùng `is_holiday` khi dữ liệu phụ thuộc nhiều loại ngày.

Chỉ đưa ngày khuyến mãi ra khỏi baseline “ngày thường” khi có căn cứ business calendar; nhưng **không được bỏ tất cả các đợt tăng đột ngột không rõ nguyên nhân** khỏi baseline hoặc dữ liệu đánh giá, vì sẽ che gian lận/lỗi xử lý.

### 3.3. Chọn baseline theo tuần: ví dụ số

Sáu ngày thứ Hai gần nhất của một nguồn, **đều COMPLETE và không có sự kiện đặc biệt**, có số đơn:

| Tuần trước ngày mục tiêu | Số đơn |
| --- | ---: |
| 6 tuần | 80 |
| 5 tuần | 90 |
| 4 tuần | 95 |
| 3 tuần | 100 |
| 2 tuần | 105 |
| 1 tuần | 110 |

Median thứ Hai:

\[
\operatorname{median}(80,90,95,100,105,110)
=\frac{95+100}{2}=97{,}5.
\]

Nếu thứ Hai mục tiêu chỉ **40 đơn**, độ lệch có dấu là \(40-97{,}5=-57{,}5\) đơn. Không nên so với trung bình **toàn bộ thứ trong tuần** vì ngày thường và cuối tuần có mức nền khác.

Ví dụ các ngày thứ Ba trước đó là 28, 29, 30, 30, 31, 32: median **30**. Với giá trị mục tiêu **40** vào thứ Ba, đó là **tăng** chứ không phải **giảm**. Cùng một con số 40 có ý nghĩa khác khi đặt trong mùa vụ khác nhau.

### 3.4. Mùa vụ của count và của tỷ lệ có thể khác nhau

Số bản ghi invalid trong ngày có thể tăng chỉ vì **tổng số bản ghi tăng**. Để biết lỗi format có tệ đi, nên theo dõi:

\[
\operatorname{InvalidRate}_{g,t}
=\frac{\operatorname{InvalidCount}_{g,t}}
{\operatorname{InspectedCount}_{g,t}}
\quad\text{khi mẫu số}>0.
\]

Theo dõi song song **khối lượng** (count) và **tỷ lệ** (rate); một spike invalid_count không nhất thiết là spike invalid_rate. Nếu mẫu số = 0 vì không có bản ghi, tỷ lệ là **không xác định**, không phải 0%.

## 4. Xu hướng: mức nền có thể thay đổi có quy luật

### 4.1. Mô hình khái niệm

Một quan sát có thể được xem như:

\[
y_{g,t}
=\underbrace{\ell_{g,t}}_{\text{mức nền}}
+\underbrace{s_{g,t}}_{\text{mùa vụ}}
+\underbrace{\beta_{g,t}}_{\text{xu hướng}}
+\underbrace{\varepsilon_{g,t}}_{\text{dao động/ngoại lệ}}.
\]

Đây là mô hình **cộng** mang tính giải thích, không phải giả định đúng cho mọi metric. Với lượng truy cập có độ biến động tỷ lệ thuận với mức nền, mô hình nhân hoặc phép biến đổi `log1p` có thể phù hợp hơn **khi giá trị không âm**, nhưng phải ghi rõ khi chuyển đổi và diễn giải ngược.

Ví dụ số đơn thứ Hai tăng 100 → 110 → 120 → 130 → 140 → 150 trong sáu tuần, có thể là xu hướng tăng ổn định. Thứ Hai sau được kỳ vọng gần **160**, không phải trung bình lịch sử **125**. Báo “160 quá cao” chỉ vì khác 125 là bỏ qua trend.

### 4.2. Trend estimation không được nuốt sự cố thật

Nếu đột nhiên mọi ngày tăng gấp đôi do broker replay, một baseline thích nghi quá nhanh có thể **học chính lỗi đó** làm “bình thường mới”. Cần:

- **Baseline đã được phê duyệt/đóng băng** trong lúc điều tra một thay đổi lớn.
- Theo dõi **change point** và mức dịch chuyển có kéo dài.
- So song song với metric độc lập: số event logic, raw receipts, số bản ghi unique, nguồn đối soát.
- Phân biệt **business growth** với **schema/replay/backfill** bằng evidence.
- Lưu phiên bản model/baseline, cửa sổ huấn luyện và các ngày bị loại.

### 4.3. Các phương pháp và giới hạn

| Phương pháp | Khi phù hợp | Hạn chế |
| --- | --- | --- |
| Median các kỳ cùng mùa vụ | Baseline đơn giản, bền vững trước một số outlier. | Không mô hình hóa trend; cần đủ chu kỳ. |
| Rolling mean/std | Dữ liệu tương đối ổn định và ít ngoại lệ. | Outlier dễ kéo cả trung bình và độ lệch chuẩn. |
| Rolling median/MAD | Muốn robust với vài giá trị dị thường. | MAD có thể bằng 0; không thay thế kiểm soát support. |
| Hồi quy xu hướng theo tuần | Có tăng/giảm gần tuyến tính và đủ kỳ. | OLS nhạy với outlier, shift và ngày đặc biệt. |
| Seasonal decomposition / ETS / STL | Có đủ nhiều chu kỳ, cấu trúc thời gian ổn định. | Nhóm mới/thiếu điểm làm mô hình kém tin cậy; phải tránh leakage. |
| Forecast distribution / quantile | Cần khoảng dự đoán, khác nhau theo group/exposure. | Phải hiệu chuẩn và backtest; điểm ngoài khoảng không tự là lỗi. |
| Hierarchical/partial pooling | Nhiều nhóm ít mẫu có parent thực sự tương đồng. | Parent không phù hợp sẽ che outlier hoặc đưa thiên lệch. |

Không ép mọi metric vào một mô hình. Một tỷ lệ lỗi trên mẫu số khác nhau mỗi ngày nên dùng mô hình phù hợp với **binomial/opportunities**; count theo exposure có thể cần mô hình Poisson/negative binomial; lag p95 cần phân tích phân phối/không chỉ count.

## 5. Baseline robust bằng median và MAD

### 5.1. Từ median đến robust z-score

Với \(n\) kỳ lịch sử **cùng loại ngày** đã xác thực \(x_1,\dots,x_n\), đặt:

\[
m=\operatorname{median}(x_1,\dots,x_n),
\]

\[
\mathrm{MAD}
=\operatorname{median}(|x_i-m|),
\]

\[
z_{\mathrm{robust}}
=\frac{y_t-m}{1{,}4826\times\mathrm{MAD}}
\quad\text{khi MAD}>0.
\]

Hệ số **1,4826** là một cách hiệu chỉnh MAD thành ước lượng scale tương thích độ lệch chuẩn **khi phân phối gần chuẩn**. Với count nhỏ, phân phối lệch hoặc dữ liệu nhiều số 0, cách chuẩn hóa này **không tạo ra p-value chuẩn**. Điểm `z_robust=3.5` không có nghĩa “xác suất lỗi 99,95%”.

### 5.2. Tính tay cho ví dụ thứ Hai

Lịch sử: 80, 90, 95, 100, 105, 110; median \(m=97{,}5\).

Các độ lệch tuyệt đối:

~~~text
| 80 - 97.5 | = 17.5
| 90 - 97.5 | =  7.5
| 95 - 97.5 | =  2.5
|100 - 97.5 | =  2.5
|105 - 97.5 | =  7.5
|110 - 97.5 | = 12.5
~~~

Sắp xếp: 2,5; 2,5; 7,5; 7,5; 12,5; 17,5 ⇒ **MAD = 7,5**.

Nếu \(y_t=40\):

\[
z_{\mathrm{robust}}
=\frac{40-97{,}5}{1{,}4826\times7{,}5}
\approx-5{,}17.
\]

Nếu dùng chính sách minh họa `|z| ≥ 3,5`, đây là **ANOMALY_CANDIDATE**, không phải kết luận dữ liệu đã sai. Cần kiểm tra liệu ngày mục tiêu có chiến dịch, nghỉ lễ, ngừng kinh doanh hoặc nguồn nạp chưa hoàn tất.

### 5.3. MAD = 0 không được đem chia 0

Ví dụ 7 kỳ trước đều có **10 đơn**:

~~~text
10, 10, 10, 10, 10, 10, 10
~~~

Median = 10 và MAD = 0. Ngày mục tiêu có 11 đơn **khác median** nhưng không thể dùng công thức z-score để tạo vô cực rồi báo “bất thường nghiêm trọng”.

Các cách có chính sách:

1. Trả `ZERO_MAD_REVIEW`, không tính z.
2. Dùng **scale floor** có căn cứ từ đặc tính đo, ví dụ độ phân giải thiết bị/độ biến thiên tối thiểu; phải ghi rõ và hiệu chuẩn.
3. Dùng mô hình count/discrete phù hợp, so với phân phối kỳ vọng đã kiểm chứng.
4. Với metric near-constant có yêu cầu tuyệt đối, áp **quy tắc nghiệp vụ** (ví dụ số bản ghi duplicate bắt buộc bằng 0).

**Không được tự dùng `NULLIF(MAD,0)` rồi `COALESCE(score,0)` và đánh dấu PASS**: đó là che trạng thái chưa thể đo theo cách này.

### 5.4. Các ngưỡng trong bài chỉ là ví dụ

`n ≥ 6` kỳ cùng loại và `|z| ≥ 3,5` là **ngưỡng giảng dạy**, cần được hiệu chuẩn trên dữ liệu thật. Khi kiểm hàng nghìn nhóm/ngày, một số outlier xảy ra tự nhiên; nên kiểm soát **false-alert budget**, độ nhạy mong muốn, tác động downstream và phương pháp đánh giá **multiple testing** phù hợp.

## 6. Nhóm ít quan sát: không ép kết luận chắc chắn

### 6.1. Phân biệt “ít dữ liệu” theo hai nghĩa

- **Ít kỳ lịch sử**: cửa hàng mới có 2 ngày thứ Hai để xây dựng baseline theo tuần.
- **Ít cơ hội quan sát**: có đủ 10 tuần, nhưng mỗi tuần chỉ có 1–2 giao dịch được kiểm (mẫu số defect rate nhỏ).

Hai vấn đề cần xử lý khác nhau. Quy tắc `n ≥ 6 Mondays` có thể đủ về **số kỳ** nhưng không đủ về **số giao dịch** để ước lượng tỷ lệ lỗi; ngược lại 10.000 giao dịch trong **một ngày** không tự cho phép ước lượng mùa vụ theo tuần.

### 6.2. Quy tắc phân loại minh họa

| Tình huống | Trạng thái đề xuất | Hành động |
| --- | --- | --- |
| Chỉ 1–2 kỳ cùng mùa vụ | `INSUFFICIENT_SEASONAL_HISTORY` | Chưa tính robust z cho group; dùng giám sát cấp cha nếu hợp đồng phù hợp. |
| Nhóm có đủ lịch sử nhưng nhiều ngày `NO_ROW` | `INCOMPLETE_HISTORY` | Khôi phục dữ liệu/manifest trước; không coi ngày thiếu là 0. |
| Có 2 giao dịch, 1 invalid | `LOW_EXPOSURE` | Báo 1/2, không kết luận tỷ lệ dài hạn 50% bất thường. |
| Không có giao dịch nhưng cửa hàng được kỳ vọng mở | `NO_DATA/EXPECTED_ACTIVITY_MISSING` | Kiểm tra nguồn và heartbeat; có thể là sự cố nghiêm trọng. |
| Cửa hàng nghỉ theo lịch được phê duyệt | `NOT_EXPECTED` | Không tạo outage alert. |
| Một vùng có nhiều cửa hàng tương đồng | `HIERARCHICAL_BASELINE` nếu đủ bằng chứng | Dùng parent baseline có kiểm soát, giữ cờ nguồn mượn. |
| Parent và nhóm con khác bản chất (vùng/giờ/chiến dịch) | `NO_VALID_PARENT_BASELINE` | Không pooling tùy ý chỉ để có một score. |

**LOW_SUPPORT không có nghĩa bỏ qua mọi rủi ro.** Một giao dịch sai số tiền lớn hoặc tiết lộ dữ liệu riêng tư cần xử lý theo **quy tắc tuyệt đối/high-severity**, kể cả khi chỉ có một quan sát.

### 6.3. Làm trơn tỷ lệ với thông tin tiên nghiệm

Giả sử đang đo tỷ lệ lỗi nhị phân trên \(n\) giao dịch đã kiểm, có \(k\) lỗi. Tỷ lệ thô:

\[
\hat p=\frac{k}{n}\quad(n>0).
\]

Với một prior Beta \(\operatorname{Beta}(\alpha,\beta)\), posterior mean là:

\[
\hat p_{\mathrm{smoothed}}
=\frac{k+\alpha}{n+\alpha+\beta}.
\]

Ví dụ **minh họa rất mạnh**: prior mean 2% với \(\alpha=2,\beta=98\), tương ứng **100 pseudo-observations**:

| Nhóm | Lỗi/giao dịch | Tỷ lệ thô | Posterior mean với Beta(2,98) |
| --- | ---: | ---: | ---: |
| Nhóm nhỏ A | 1/2 | 50% | \((1+2)/(2+100)\approx2{,}94\%\) |
| Nhóm B | 10/100 | 10% | \((10+2)/(100+100)=6{,}00\%\) |
| Chưa có giao dịch | 0/0 | **Không xác định** | Giá trị posterior bằng 2% chỉ phản ánh **prior**, không phải tỷ lệ đã quan sát. |

**Không được tự lấy 2% và 100 pseudo-observations làm chuẩn cho mọi nguồn.** Prior phải được suy/được duyệt từ nhóm cha **tương đồng**, đúng thời kỳ, định nghĩa lỗi và policy; cần backtest độ hiệu chuẩn. Posterior mean giúp giảm biến động của điểm ước lượng, **không thay thế độ bất định** hay xác suất vi phạm ngưỡng.

### 6.4. Kết hợp nhóm cha theo mức hỗ trợ

Một cách đơn giản để biểu diễn **partial pooling** của mean theo nhóm:

\[
\tilde\mu_g
=w_g\bar x_g+(1-w_g)\mu_{\mathrm{parent}},
\qquad
w_g=\frac{n_g}{n_g+\kappa}.
\]

- \(n_g\): **số quan sát có thể so** cho phép đo đang xét (không phải số dòng raw bất kỳ).
- \(\kappa>0\): **cường độ pooling** phải được hiệu chuẩn.
- \(\mu_{\mathrm{parent}}\): mức nền của nhóm cha đã lọc cùng mùa vụ/lịch/exposure.

Ví dụ \(\mu_{\mathrm{parent}}=10\) đơn/kỳ và \(\kappa=4\):

| Nhóm | Các kỳ lịch sử có thể so | Mean nhóm | Trọng số \(w\) | Mean có pooling |
| --- | ---: | ---: | ---: | ---: |
| Cửa hàng mới | 1 kỳ có 12 đơn | 12 | \(1/(1+4)=0{,}2\) | \(0{,}2×12+0{,}8×10=10{,}4\) |
| Cửa hàng lâu năm | 12 kỳ, mean 12 | 12 | \(12/(12+4)=0{,}75\) | \(0{,}75×12+0{,}25×10=11{,}5\) |

Đây là **minh họa cách giảm ảnh hưởng của mẫu ít**, không phải một kiểm định thống kê hoàn chỉnh. Nếu cửa hàng mới có quy mô bằng 1/10 cửa hàng cha, pooling trực tiếp **số đơn tuyệt đối** là sai: phải chuẩn hóa theo **exposure/quy mô/lịch hoạt động** hoặc chọn cấp cha thực sự tương đồng.

**Không dùng posterior mean/pooled mean để “chứng minh” một cảnh báo đã đúng**; cần đánh giá khoảng bất định, tình trạng nguồn và tác động.

### 6.5. Confidence interval và các trường hợp extreme

Với tỷ lệ nhị phân, có thể dùng **Wilson interval** hoặc mô hình beta-binomial có hiệu chuẩn thay vì xấp xỉ chuẩn đơn giản khi \(n\) nhỏ. Trường hợp \(1/2=50\%\) có khoảng bất định rất rộng; không so trực tiếp với 10% của nhóm có 100 giao dịch như hai ước lượng có độ chính xác ngang nhau.

Với \(n=0\), không tính interval dựa trên dữ liệu. Nếu nguồn **được kỳ vọng có giao dịch** mà \(n=0\), ưu tiên điều tra **completeness/timeliness**, không đưa nhóm vào tập “0% lỗi”.

## 7. Thiết kế bảng dữ liệu cho SQL

Để ví dụ rõ ràng, dùng PostgreSQL với bảng lưu **một dòng cho một tenant × nguồn × vùng × ngày nghiệp vụ × snapshot**:

~~~sql
CREATE TABLE dq_daily_counts (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_region TEXT NOT NULL,
    business_date DATE NOT NULL,
    snapshot_id TEXT NOT NULL,
    received_count BIGINT,
    expected_count BIGINT,
    defect_count BIGINT,
    inspected_count BIGINT,
    period_state TEXT NOT NULL CHECK (
        period_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR', 'NOT_EXPECTED'
        )
    ),
    calendar_class TEXT NOT NULL CHECK (
        calendar_class IN (
            'NORMAL', 'HOLIDAY', 'PROMOTION', 'SHUTDOWN'
        )
    ),
    CONSTRAINT chk_dq_counts_nonnegative CHECK (
        (received_count IS NULL OR received_count >= 0)
        AND (expected_count IS NULL OR expected_count >= 0)
        AND (defect_count IS NULL OR defect_count >= 0)
        AND (inspected_count IS NULL OR inspected_count >= 0)
        AND (defect_count IS NULL OR inspected_count IS NULL
             OR defect_count <= inspected_count)
    ),
    PRIMARY KEY (
        tenant_id, source_system, source_region,
        business_date, snapshot_id
    )
);
~~~

**Các giả định phải tôn trọng:**

1. `received_count` đo số **sự kiện logic** sau khi đã kiểm soát retry/dedupe; nếu là physical receipts thì tên metric cần khác.
2. `defect_count`/`inspected_count` đo **cùng grain và rule version**. Trong thực tế cần thêm `rule_id/rule_version` nếu theo dõi nhiều quy tắc; bảng trên giả định một loại defect đã được định nghĩa trong pipeline đó.
3. `business_date` được chuẩn hóa từ timezone nghiệp vụ có căn cứ, không dùng session timezone ngầm.
4. `snapshot_id` gắn với dữ liệu đã chốt; các số ở snapshot mới có thể khác do late events/backfill. Báo cáo tại snapshot cũ phải tái lập được.
5. `period_state='COMPLETE'` chỉ khi nguồn/manifest xác nhận ngày đã hoàn tất; NULL hoặc không có dòng **không** tự bằng 0.
6. `calendar_class` là mô hình đơn giản trong bài. Production nên dùng **lịch nguồn/tenant có version và nhiều nhãn đồng thời** nếu cần.
7. Kiểm tra `expected_count` theo hợp đồng; kỳ nghỉ có `NOT_EXPECTED` không nên tự có baseline như ngày thường.

Không mặc định rằng một bảng ngày có dòng là đã đầy đủ; cần **đối soát registry nguồn kỳ vọng**, manifest, heartbeat và trạng thái pipeline.

## 8. PostgreSQL: dựng lịch kỳ vọng, không lấp NULL bằng 0

Ví dụ lấy 7 ngày đầu tháng 11/2026 của **hai nhóm do registry đã phê duyệt**. Trong production, CTE `expected_groups` cần được tạo từ **lịch nguồn có hiệu lực**, không lấy `DISTINCT` từ dữ liệu nhận được vì nguồn mất hoàn toàn sẽ biến mất.

~~~sql
WITH expected_groups AS (
    SELECT *
    FROM (VALUES
        ('A', 'APP', 'NORTH'),
        ('A', 'POS', 'SOUTH')
    ) AS g(tenant_id, source_system, source_region)
),
calendar AS (
    SELECT
        generate_series(
            DATE '2026-11-01',
            DATE '2026-11-07',
            INTERVAL '1 day'
        )::date AS business_date
),
expected_grid AS (
    SELECT g.*, c.business_date
    FROM expected_groups AS g
    CROSS JOIN calendar AS c
)
SELECT
    x.tenant_id,
    x.source_system,
    x.source_region,
    x.business_date,
    d.received_count,
    d.expected_count,
    CASE
        WHEN d.business_date IS NULL THEN 'NO_ROW'
        WHEN d.period_state = 'CHECK_ERROR' THEN 'CHECK_ERROR'
        WHEN d.period_state = 'PENDING' THEN 'PENDING'
        WHEN d.period_state = 'NOT_EXPECTED'
          OR d.calendar_class = 'SHUTDOWN'
            THEN 'NOT_EXPECTED'
        WHEN d.period_state = 'COMPLETE'
         AND d.received_count IS NULL
            THEN 'COMPLETE_BUT_COUNT_MISSING'
        WHEN d.period_state = 'COMPLETE'
         AND d.received_count = 0
            THEN 'CONFIRMED_ZERO'
        WHEN d.period_state = 'COMPLETE'
            THEN 'COMPLETE_WITH_DATA'
        ELSE 'CHECK_ERROR'
    END AS observation_state
FROM expected_grid AS x
LEFT JOIN dq_daily_counts AS d
  ON d.tenant_id = x.tenant_id
 AND d.source_system = x.source_system
 AND d.source_region = x.source_region
 AND d.business_date = x.business_date
 AND d.snapshot_id = 'DQ-SNAP-20261201'
ORDER BY x.source_system, x.source_region, x.business_date;
~~~

**Cách đọc:**

- `NO_ROW` là **không quan sát được trạng thái**; muốn biết đã quá hạn cần kiểm tra nguồn và deadline.
- `CONFIRMED_ZERO` là **0 thực tế theo đối soát**, có thể là lỗi nếu nguồn được kỳ vọng có hoạt động.
- `NOT_EXPECTED` do lịch phê duyệt quyết định, không phải bằng chứng nguồn ngừng gửi bị coi là “kỳ nghỉ”.
- Không đưa `PENDING`, `CHECK_ERROR` và `NO_ROW` vào baseline như giá trị 0.
- Ở phạm vi nhiều tenant, phải đưa **từng dimension thực sự có trong identity của nhóm** vào JOIN; không ghép chéo vùng/nguồn.

## 9. PostgreSQL: baseline ngày trong tuần bằng median/MAD

Truy vấn minh họa chọn **ngày mục tiêu 30/11/2026**, dùng **8 lần cùng thứ trước đó** cho mỗi nhóm; chỉ nhận lịch sử đã COMPLETE, loại ngày khác `NORMAL` và kỳ không kỳ vọng hoạt động. Dữ liệu đã được chốt tại snapshot `DQ-SNAP-20261201`.

### 9.1. Quy tắc kết luận

- Target thiếu/chưa complete → `NO_TARGET_OBSERVATION` hoặc `TARGET_NOT_FINAL`.
- Target là HOLIDAY/PROMOTION → `SPECIAL_CALENDAR_REVIEW`, không so baseline NORMAL một cách mù quáng.
- Có dưới **6** kỳ lịch sử hợp lệ → `INSUFFICIENT_SEASONAL_HISTORY`.
- MAD = 0 → `ZERO_MAD_REVIEW` (không chia 0).
- Còn lại, `|robust_z| ≥ 3.5` → `ANOMALY_CANDIDATE`; ngoài ra `IN_RANGE`.

### 9.2. SQL chi tiết

~~~sql
WITH target_groups AS (
    SELECT *
    FROM (VALUES
        ('A', 'APP', 'NORTH'),
        ('A', 'POS', 'SOUTH')
    ) AS g(tenant_id, source_system, source_region)
),
history AS (
    SELECT
        g.tenant_id, g.source_system, g.source_region,
        n.weeks_back,
        d.received_count::double precision AS y
    FROM target_groups AS g
    CROSS JOIN generate_series(1, 8) AS n(weeks_back)
    LEFT JOIN dq_daily_counts AS d
      ON d.tenant_id = g.tenant_id
     AND d.source_system = g.source_system
     AND d.source_region = g.source_region
     AND d.snapshot_id = 'DQ-SNAP-20261201'
     AND d.business_date =
         DATE '2026-11-30' - (n.weeks_back * 7)
     AND d.period_state = 'COMPLETE'
     AND d.calendar_class = 'NORMAL'
     AND d.received_count IS NOT NULL
     AND d.expected_count > 0
),
medians AS (
    SELECT
        tenant_id, source_system, source_region,
        COUNT(y) AS comparable_history_days,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY y)
            AS seasonal_median
    FROM history
    GROUP BY tenant_id, source_system, source_region
),
scales AS (
    SELECT
        m.tenant_id, m.source_system, m.source_region,
        m.comparable_history_days,
        m.seasonal_median,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY ABS(h.y - m.seasonal_median)
        ) AS seasonal_mad
    FROM medians AS m
    LEFT JOIN history AS h
      ON h.tenant_id = m.tenant_id
     AND h.source_system = m.source_system
     AND h.source_region = m.source_region
     AND h.y IS NOT NULL
    GROUP BY
        m.tenant_id, m.source_system, m.source_region,
        m.comparable_history_days, m.seasonal_median
),
target AS (
    SELECT
        g.tenant_id, g.source_system, g.source_region,
        d.business_date, d.period_state,
        d.calendar_class, d.received_count,
        d.expected_count
    FROM target_groups AS g
    LEFT JOIN dq_daily_counts AS d
      ON d.tenant_id = g.tenant_id
     AND d.source_system = g.source_system
     AND d.source_region = g.source_region
     AND d.business_date = DATE '2026-11-30'
     AND d.snapshot_id = 'DQ-SNAP-20261201'
)
SELECT
    t.tenant_id, t.source_system, t.source_region,
    t.received_count AS target_count,
    s.comparable_history_days,
    ROUND(s.seasonal_median::numeric, 2)
        AS seasonal_median,
    ROUND(s.seasonal_mad::numeric, 2)
        AS seasonal_mad,
    CASE
        WHEN t.business_date IS NULL
            THEN 'NO_TARGET_OBSERVATION'
        WHEN t.period_state <> 'COMPLETE'
          OR t.received_count IS NULL
            THEN 'TARGET_NOT_FINAL'
        WHEN t.calendar_class <> 'NORMAL'
          OR t.expected_count IS NULL
          OR t.expected_count = 0
            THEN 'SPECIAL_CALENDAR_REVIEW'
        WHEN s.comparable_history_days < 6
            THEN 'INSUFFICIENT_SEASONAL_HISTORY'
        WHEN s.seasonal_mad IS NULL OR s.seasonal_mad = 0
            THEN 'ZERO_MAD_REVIEW'
        WHEN ABS(
            (t.received_count - s.seasonal_median)
            / (1.4826 * s.seasonal_mad)
        ) >= 3.5
            THEN 'ANOMALY_CANDIDATE'
        ELSE 'IN_RANGE'
    END AS anomaly_state,
    CASE
        WHEN t.period_state = 'COMPLETE'
         AND t.calendar_class = 'NORMAL'
         AND t.expected_count > 0
         AND s.comparable_history_days >= 6
         AND s.seasonal_mad > 0
        THEN ROUND((
            (t.received_count - s.seasonal_median)
            / (1.4826 * s.seasonal_mad)
        )::numeric, 3)
        ELSE NULL
    END AS robust_z
FROM target AS t
JOIN scales AS s
  ON s.tenant_id = t.tenant_id
 AND s.source_system = t.source_system
 AND s.source_region = t.source_region
ORDER BY t.source_system, t.source_region;
~~~

**Điểm kỹ thuật:**

1. `generate_series(1,8)` tạo đúng **8 lần cùng thứ** trước target, không tự chèn target vào lịch sử.
2. `LEFT JOIN` giữ cả những nhóm thiếu lịch sử; `COUNT(y)` chỉ đếm ngày có dữ liệu đạt điều kiện, không đếm các giá trị NULL do không có bản ghi.
3. `PERCENTILE_CONT(0.5)` tính median; MAD được tính từ **độ lệch tuyệt đối quanh median**, không phải `AVG(ABS(y-mean))`.
4. `target` giữ dòng `NULL` nếu không có metric; kết quả **không** mặc định zero.
5. `expected_count > 0` là giả định của **metric số đơn trong ngày có kỳ vọng hoạt động**. Nếu một nguồn có lịch gửi nhưng hợp đồng không dự báo trước số giao dịch, cần dùng **manifest/active flag** phù hợp thay vì buộc expected_count > 0.
6. Nếu `calendar_class` của target là ngày đặc biệt, truy vấn **không chấm bằng baseline NORMAL**. Cần baseline riêng đủ lịch sử cho holiday/promotion hoặc điều tra thủ công.
7. `3.5` và `6 kỳ` là **tham số minh họa**; phải đặt trong policy/version và hiệu chuẩn theo mục đích sử dụng.
8. `snapshot_id` phải cố định khi backtest; chạy lại với snapshot mới mà âm thầm dùng correction tương lai sẽ tạo kết quả khác.

### 9.3. Khi MAD bằng 0, SQL không được tạo PASS giả

Đoạn `CASE` trả `ZERO_MAD_REVIEW` và `robust_z=NULL`. Không nên sửa thành:

~~~sql
-- PHẢN VÍ DỤ: che trường hợp không tính được score.
COALESCE(
    (target_count - baseline_median)
    / NULLIF(1.4826 * baseline_mad, 0),
    0
)
~~~

Trị 0 được bịa trong phản ví dụ sẽ làm dashboard hiểu “không bất thường” dù công thức **không được xác định**.

## 10. PostgreSQL: phát hiện xu hướng nhưng không làm mất bằng chứng

Giả sử số đơn thứ Hai của sáu tuần tăng đều. Một cách khảo sát xu hướng là ước lượng hệ số góc số đơn theo **chỉ số tuần**, sau khi **lọc kỳ COMPLETE và ngày NORMAL**, trên tập trước target:

~~~sql
WITH weeks AS (
    SELECT
        n.weeks_back,
        (9 - n.weeks_back)::double precision AS week_index,
        d.received_count::double precision AS y
    FROM generate_series(1, 8) AS n(weeks_back)
    LEFT JOIN dq_daily_counts AS d
      ON d.tenant_id = 'A'
     AND d.source_system = 'APP'
     AND d.source_region = 'NORTH'
     AND d.snapshot_id = 'DQ-SNAP-20261201'
     AND d.business_date =
         DATE '2026-11-30' - (n.weeks_back * 7)
     AND d.period_state = 'COMPLETE'
     AND d.calendar_class = 'NORMAL'
     AND d.expected_count > 0
),
fit AS (
    SELECT
        COUNT(y) AS n,
        REGR_SLOPE(y, week_index) AS slope_per_week,
        REGR_INTERCEPT(y, week_index) AS intercept
    FROM weeks
)
SELECT
    n,
    ROUND(slope_per_week::numeric, 2) AS slope_per_week,
    CASE
        WHEN n >= 6 AND slope_per_week IS NOT NULL
        THEN ROUND(
            (intercept + slope_per_week * 9)::numeric, 2
        )
        ELSE NULL
    END AS predicted_next_monday,
    CASE
        WHEN n < 6 THEN 'INSUFFICIENT_TREND_HISTORY'
        WHEN slope_per_week IS NULL THEN 'TREND_UNDEFINED'
        ELSE 'TREND_ESTIMATE_AVAILABLE'
    END AS trend_state
FROM fit;
~~~

**Giải thích:**

- `week_index` tăng cùng thời gian: tuần xa nhất là 1, tuần gần nhất là 8, target là 9.
- `REGR_SLOPE/REGR_INTERCEPT` là hồi quy tuyến tính **OLS**, không robust. Một outlier lớn có thể kéo dự báo.
- Cần **residual distribution/forecast interval** để quyết định anomaly, không dùng mỗi predicted mean và một ngưỡng tùy ý.
- Với growth theo tỷ lệ, cấu trúc phi tuyến hoặc thay đổi chu kỳ, cân nhắc mô hình khác đã backtest.
- Nếu một tuần có `NO_ROW`, query không dùng nó như số 0; số kỳ giảm và có thể ra `INSUFFICIENT_TREND_HISTORY`.
- Nếu target là ngày khuyến mãi, trend dựa trên ngày NORMAL chưa đủ để suy “đáng lẽ bằng bao nhiêu”.

Khi có thay đổi cấu trúc kéo dài, hãy **đánh giá change point** và điều tra business/system events trước khi cho model thích nghi mức nền mới. Không để model học lại ngay sau khi dữ liệu bị nhân bản do replay.

## 11. PostgreSQL: tỷ lệ lỗi trên nhóm có ít giao dịch

### 11.1. Đếm numerator, denominator, nhóm không đủ điều kiện

~~~sql
SELECT
    tenant_id, source_system, source_region,
    business_date,
    defect_count,
    inspected_count,
    CASE
        WHEN period_state <> 'COMPLETE'
            THEN 'PERIOD_NOT_FINAL'
        WHEN inspected_count IS NULL
          OR defect_count IS NULL
            THEN 'MISSING_EXPOSURE_OR_DEFECT'
        WHEN inspected_count = 0
            THEN 'ZERO_EXPOSURE'
        WHEN inspected_count < 30
            THEN 'LOW_EXPOSURE'
        ELSE 'RATE_COMPARABLE'
    END AS rate_support_state,
    CASE
        WHEN period_state = 'COMPLETE'
         AND inspected_count > 0
         AND defect_count IS NOT NULL
        THEN ROUND(
            100.0 * defect_count / inspected_count, 2
        )
        ELSE NULL
    END AS observed_defect_rate_pct
FROM dq_daily_counts
WHERE snapshot_id = 'DQ-SNAP-20261201'
  AND business_date = DATE '2026-11-30'
ORDER BY tenant_id, source_system, source_region;
~~~

**Mẫu số 30 chỉ là chính sách minh họa.** Cần quyết định ngưỡng dựa trên biến động mong đợi, mức độ rủi ro, false alert rate và loại metric. Nhóm `LOW_EXPOSURE` vẫn hiển thị **tử số, mẫu số và tỷ lệ quan sát**, nhưng **không tự được kết luận “50% lỗi là anomaly đáng tin”**.

**Quan trọng:** `inspected_count=0` trả `observed_defect_rate_pct=NULL`. Không có phép đo về tỷ lệ lỗi khi không có cơ hội kiểm tra; nếu nguồn cần gửi dữ liệu mà 0 record đến, chuyển qua rule completeness/timeliness.

### 11.2. Làm trơn bằng prior có version

Ví dụ minh họa prior Beta(2,98) cho **tỷ lệ lỗi nhị phân**, chỉ tính posterior mean khi có ít nhất một giao dịch đã kiểm:

~~~sql
SELECT
    tenant_id, source_system, source_region,
    defect_count, inspected_count,
    CASE
        WHEN period_state = 'COMPLETE'
         AND inspected_count > 0
         AND defect_count IS NOT NULL
        THEN ROUND(
            100.0 * defect_count / inspected_count, 2
        )
        ELSE NULL
    END AS raw_defect_rate_pct,
    CASE
        WHEN inspected_count > 0
         AND defect_count IS NOT NULL
         AND period_state = 'COMPLETE'
        THEN ROUND(
            100.0 * (defect_count + 2.0)
            / (inspected_count + 100.0), 2
        )
        ELSE NULL
    END AS smoothed_posterior_mean_pct,
    CASE
        WHEN period_state <> 'COMPLETE'
            THEN 'PERIOD_NOT_FINAL'
        WHEN inspected_count IS NULL OR defect_count IS NULL
            THEN 'MISSING_EXPOSURE_OR_DEFECT'
        WHEN inspected_count = 0 THEN 'NO_OBSERVED_RATE'
        WHEN inspected_count < 30 THEN 'LOW_EXPOSURE'
        ELSE 'EXPOSURE_SUFFICIENT_FOR_POLICY_REVIEW'
    END AS support_state
FROM dq_daily_counts
WHERE snapshot_id = 'DQ-SNAP-20261201'
  AND business_date = DATE '2026-11-30';
~~~

**Hạn chế:** đây là **posterior mean có prior cố định mang tính giảng dạy**, không phải xác suất một sự cố đã xảy ra. Không áp thông số Beta(2,98) cho dữ liệu khác doanh nghiệp/ngữ cảnh mà chưa hiệu chuẩn; với dữ liệu count có overdispersion có thể cần mô hình khác. Không lấy posterior mean làm tỷ lệ **đã quan sát** và không gắn nhãn PASS chỉ vì shrinkage kéo tỷ lệ xuống.

### 11.3. Một cách xử lý hỗ trợ theo tầng

Khi nhóm riêng lẻ thiếu lịch sử:

1. Kiểm tra **ngữ nghĩa tương đồng** của nhóm cha: cùng loại nguồn, vùng, loại ngày, metric và thời kỳ.
2. Tính baseline nhóm cha **không chứa chính điểm mục tiêu**; lý tưởng không để lượng dữ liệu nhóm đang kiểm tra chi phối mạnh parent.
3. Chọn phương pháp pooling có thể giải thích, ghi `baseline_level='REGION'`, `group_support`, `parent_support`, policy version.
4. Nếu nhóm cha không đủ hoặc khác mục đích, trả `NO_VALID_PARENT_BASELINE`.
5. Giám sát **sai lệch có hệ thống** của nhóm nhỏ so với parent; nếu liên tục khác, cần baseline nhóm riêng khi đủ dữ liệu.

Tuyệt đối không lấy **trung bình count tuyệt đối** của cửa hàng lớn áp cho cửa hàng nhỏ nếu chưa chuẩn hóa theo **exposure/quy mô/giờ mở cửa**.

## 12. Java 17+: detector mùa vụ không chia 0, không coi thiếu là 0

Ví dụ Java dùng tám tuần gần nhất **cùng thứ**, với ít nhất sáu kỳ lịch sử `COMPLETE` và `NORMAL`. Trạng thái khác được giữ riêng; thuật toán không tự gán một số bất thường thành lỗi dữ liệu đã xác nhận.

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

enum SeasonalState {
    ANOMALY_CANDIDATE,
    IN_RANGE,
    TARGET_NOT_FINAL,
    SPECIAL_CALENDAR_REVIEW,
    INSUFFICIENT_SEASONAL_HISTORY,
    ZERO_MAD_REVIEW
}

record DailyObservation(
        LocalDate businessDate,
        Long observedCount,
        boolean complete,
        boolean normalCalendar) {}

record SeasonalDecision(
        SeasonalState state,
        int comparableHistoryDays,
        Double baselineMedian,
        Double mad,
        Double robustZ,
        String reasonCode) {}

final class RobustSeasonalDetector {
    private static final int LOOKBACK_WEEKS = 8;
    private static final int MIN_HISTORY_DAYS = 6;
    private static final double Z_THRESHOLD = 3.5;
    private static final double MAD_SCALE = 1.4826;

    private static double median(double[] input) {
        if (input.length == 0) {
            throw new IllegalArgumentException("Empty sample");
        }
        double[] v = input.clone();
        Arrays.sort(v);
        int middle = v.length / 2;
        return v.length % 2 == 1
                ? v[middle]
                : (v[middle - 1] + v[middle]) / 2.0;
    }

    static SeasonalDecision evaluate(
            DailyObservation target,
            List<DailyObservation> historical) {
        if (target == null || target.businessDate() == null
                || historical == null) {
            throw new IllegalArgumentException(
                    "Target date and history are required");
        }
        if (target.observedCount() != null
                && target.observedCount() < 0) {
            throw new IllegalArgumentException("Negative count");
        }

        if (!target.complete()
                || target.observedCount() == null) {
            return new SeasonalDecision(
                    SeasonalState.TARGET_NOT_FINAL, 0,
                    null, null, null, "TARGET_NOT_COMPLETE");
        }
        if (!target.normalCalendar()) {
            return new SeasonalDecision(
                    SeasonalState.SPECIAL_CALENDAR_REVIEW, 0,
                    null, null, null, "SPECIAL_DAY_NEEDS_OWN_BASELINE");
        }

        LocalDate t = target.businessDate();
        Set<LocalDate> seenDays = new HashSet<>();
        List<Double> values = new ArrayList<>();

        for (DailyObservation p : historical) {
            if (p == null || p.businessDate() == null) {
                continue;
            }
            // Cùng thứ, chỉ những tuần TRƯỚC mục tiêu.
            if (!p.businessDate().isBefore(t)
                    || p.businessDate().isBefore(
                            t.minusWeeks(LOOKBACK_WEEKS))
                    || p.businessDate().getDayOfWeek()
                        != t.getDayOfWeek()) {
                continue;
            }
            if (!seenDays.add(p.businessDate())) {
                throw new IllegalArgumentException(
                        "Duplicate historical day in snapshot");
            }
            if (!p.complete() || !p.normalCalendar()
                    || p.observedCount() == null) {
                // Không chuyển mất dữ liệu thành 0.
                continue;
            }
            if (p.observedCount() < 0) {
                throw new IllegalArgumentException(
                        "Negative historical count");
            }
            values.add(p.observedCount().doubleValue());
        }

        int n = values.size();
        if (n < MIN_HISTORY_DAYS) {
            return new SeasonalDecision(
                    SeasonalState.INSUFFICIENT_SEASONAL_HISTORY,
                    n, null, null, null, "NEEDS_MORE_SAME_WEEKDAY_DAYS");
        }

        double[] x = values.stream()
                .mapToDouble(Double::doubleValue).toArray();
        double center = median(x);
        double[] deviations = Arrays.stream(x)
                .map(v -> Math.abs(v - center)).toArray();
        double mad = median(deviations);

        if (mad == 0.0) {
            return new SeasonalDecision(
                    SeasonalState.ZERO_MAD_REVIEW,
                    n, center, mad, null,
                    "NO_VARIATION_TO_ESTIMATE_ROBUST_SCALE");
        }

        double z = (target.observedCount() - center)
                / (MAD_SCALE * mad);
        SeasonalState state = Math.abs(z) >= Z_THRESHOLD
                ? SeasonalState.ANOMALY_CANDIDATE
                : SeasonalState.IN_RANGE;
        return new SeasonalDecision(
                state, n, center, mad, z,
                state == SeasonalState.ANOMALY_CANDIDATE
                    ? "SCORE_EXCEEDS_REVIEW_THRESHOLD"
                    : "SCORE_WITHIN_POLICY_THRESHOLD");
    }
}
~~~

**Phạm vi và giới hạn:**

- `target` và lịch sử phải thuộc **cùng tenant × nguồn × vùng × metric**, cùng snapshot/rule version. Các trường này không có trong `DailyObservation` để ví dụ gọn, nhưng tầng tích hợp phải kiểm tra. Nếu lịch sử đến từ nhóm khác mà không ghi pooling level, kết quả không đáng tin.
- Chỉ chọn ngày **cùng thứ và trước target**, tối đa 8 tuần. Không chứa target và không dùng dữ liệu tương lai.
- Dòng `observedCount=null` không là số 0. Dòng count 0 mà nguồn xác nhận COMPLETE có thể là số 0 hợp lệ.
- Các ngày `HOLIDAY/PROMOTION` không dùng baseline NORMAL; detector trả trạng thái review với target đặc biệt.
- `ZERO_MAD_REVIEW` không trả `z=0` hoặc vô cực; cần quy tắc nghiệp vụ hay mô hình khác.
- Detector dùng **count**; đối với tỷ lệ lỗi phải dùng numerator/denominator và uncertainty phù hợp, không lấy median của phần trăm từ ngày chỉ có 1 giao dịch như thể có trọng số ngang ngày 1.000 giao dịch.
- Trước khi xác nhận alert, kiểm tra completeness, timeliness, duplicate và business calendar. Java chỉ tạo **candidate**.
- `double` đủ minh họa count thông thường; với số lớn vượt khả năng biểu diễn chính xác, kiểm tra giới hạn và kiểu số thích hợp.

### 12.1. Ví dụ gọi Java

~~~java
import java.time.LocalDate;
import java.util.List;

DailyObservation target = new DailyObservation(
        LocalDate.of(2026, 11, 30), 40L, true, true);

List<DailyObservation> mondays = List.of(
        new DailyObservation(
                LocalDate.of(2026, 10, 19), 80L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 10, 26), 90L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 11, 2), 95L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 11, 9), 100L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 11, 16), 105L, true, true),
        new DailyObservation(
                LocalDate.of(2026, 11, 23), 110L, true, true)
);

SeasonalDecision decision =
        RobustSeasonalDetector.evaluate(target, mondays);

// decision.state() = ANOMALY_CANDIDATE
// decision.comparableHistoryDays() = 6
// decision.baselineMedian() = 97.5
// decision.mad() = 7.5
// decision.robustZ() xấp xỉ -5.17
~~~

Không bao gồm hai ngày thứ Hai còn lại trong tám tuần là **không có dữ liệu**. Ví dụ truyền sáu kỳ đã hoàn tất; detector đúng khi báo `n=6`, không thêm hai số 0 vào lịch sử.

## 13. Java 17+: ước lượng tỷ lệ lỗi ít quan sát

Ví dụ thứ hai phân biệt **tỷ lệ quan sát**, **posterior mean sau smoothing** và **trạng thái mức hỗ trợ**.

~~~java
enum RateSupportState {
    ZERO_EXPOSURE,
    LOW_EXPOSURE,
    REVIEW_WITH_SUFFICIENT_EXPOSURE
}

record SmoothedRate(
        RateSupportState supportState,
        long defects,
        long inspected,
        Double observedRate,
        Double posteriorMean,
        double priorMean,
        double priorStrength) {}

final class SparseRateEstimator {
    static SmoothedRate estimate(
            long defects,
            long inspected,
            double priorMean,
            double priorStrength,
            long minExposureForReview) {

        if (inspected < 0 || defects < 0
                || defects > inspected
                || !Double.isFinite(priorMean)
                || priorMean < 0.0 || priorMean > 1.0
                || !Double.isFinite(priorStrength)
                || priorStrength <= 0.0
                || minExposureForReview < 1) {
            throw new IllegalArgumentException(
                    "Invalid counts or approved prior policy");
        }

        // Không có giao dịch: không có tỷ lệ lỗi quan sát.
        if (inspected == 0) {
            return new SmoothedRate(
                    RateSupportState.ZERO_EXPOSURE,
                    defects, inspected, null, null,
                    priorMean, priorStrength);
        }

        double raw = (double) defects / inspected;
        double posterior = (defects + priorMean * priorStrength)
                / (inspected + priorStrength);

        return new SmoothedRate(
                inspected < minExposureForReview
                    ? RateSupportState.LOW_EXPOSURE
                    : RateSupportState.REVIEW_WITH_SUFFICIENT_EXPOSURE,
                defects, inspected, raw, posterior,
                priorMean, priorStrength);
    }
}
~~~

Ví dụ:

~~~java
SmoothedRate tiny = SparseRateEstimator.estimate(
        1, 2, 0.02, 100.0, 30);
// tiny.observedRate() = 0.5 (50%)
// tiny.posteriorMean() ~ 0.02941 (2.94%)
// tiny.supportState() = LOW_EXPOSURE

SmoothedRate large = SparseRateEstimator.estimate(
        10, 100, 0.02, 100.0, 30);
// large.observedRate() = 0.1 (10%)
// large.posteriorMean() = 0.06 (6%)

SmoothedRate empty = SparseRateEstimator.estimate(
        0, 0, 0.02, 100.0, 30);
// empty.observedRate() = null, posteriorMean() = null
// empty.supportState() = ZERO_EXPOSURE
~~~

**Chú ý:**

- `priorMean=0.02`, `priorStrength=100` và `minExposure=30` là **ví dụ**, không phải hằng số dùng chung. Chúng phải có owner, source, thời kỳ và rule version.
- Một posterior mean **2,94%** không có nghĩa nhóm có **2,94% lỗi quan sát**; thực tế vẫn là **1 trên 2**.
- Mô hình không tính interval hoặc probability vượt SLA. Cần bước hiệu chuẩn riêng trước khi dùng làm **auto-action**.
- Nếu source không có expected data, `ZERO_EXPOSURE` có thể là sự cố nguồn; không tự hiểu là nhóm “rất chất lượng”.

## 14. Quy trình quyết định: từ độ lệch đến sự cố

~~~mermaid
flowchart TD
    A[Chốt metric, grain, business date, snapshot/as-of] --> B[Đối chiếu lịch kỳ vọng và completeness]
    B --> C{Dữ liệu kỳ đã sẵn sàng?}
    C -->|NO_ROW / CHECK_ERROR| D[UNKNOWN / DATA_GAP: xử lý nguồn]
    C -->|PENDING| E[Chờ deadline, không gán PASS]
    C -->|NOT_EXPECTED| F[Đánh dấu lịch nghỉ theo hợp đồng]
    C -->|COMPLETE| G[Kiểm tra calendar, trend, exposure]
    G --> H{Ngày đặc biệt?}
    H -->|Có| I[Baseline riêng / business review]
    H -->|Không| J[Chọn lịch sử cùng mùa vụ, trước target]
    J --> K{Đủ kỳ và mẫu số?}
    K -->|Không| L[LOW_SUPPORT: parent phù hợp hoặc chưa kết luận]
    K -->|Có| M[Robust score / forecast interval]
    M --> N{Vượt ngưỡng đã hiệu chuẩn?}
    N -->|Không| O[IN_RANGE + tiếp tục giám sát]
    N -->|Có| P[ANOMALY_CANDIDATE, không tự kết luận lỗi]
    P --> Q[Kiểm tra duplicate, deploy, holiday, source lag]
    Q --> R{Có bằng chứng lỗi DQ?}
    R -->|Có| S[INCIDENT: cách ly, sửa nguồn, backfill]
    R -->|Chưa rõ| T[HUMAN_REVIEW / tăng quan sát]
    S --> U[Đối soát trước/sau, lưu run và rule version]
    T --> U
    L --> U
    D --> U
~~~

**Tách rõ trạng thái:**

| `detection_state` | Có thể làm gì? | Không được làm gì? |
| --- | --- | --- |
| `IN_RANGE` | Giám sát tiếp; lưu baseline/score. | Không tuyên bố dữ liệu đúng mọi chiều. |
| `ANOMALY_CANDIDATE` | Điều tra business/system, ưu tiên theo tác động. | Không tự xóa/đổi bản ghi vì score cao. |
| `CONFIRMED_DQ_INCIDENT` | Cách ly/sửa nguồn/reprocess theo phê duyệt. | Không xóa bằng chứng lịch sử. |
| `INSUFFICIENT_SEASONAL_HISTORY` | Dùng parent phù hợp nếu đủ, hoặc thu thêm dữ liệu. | Không lấy z-score từ 1–2 kỳ rồi báo chắc chắn. |
| `LOW_EXPOSURE` | Báo numerator/denominator và uncertainty. | Không coi 1/2 là tỷ lệ dài hạn xác định. |
| `ZERO_MAD_REVIEW` | Dùng quy tắc tuyệt đối hoặc mô hình khác. | Không `COALESCE(z,0)` để báo bình thường. |
| `SPECIAL_CALENDAR_REVIEW` | So với loại ngày phù hợp/đánh giá nghiệp vụ. | Không bắt buộc holiday theo baseline weekday thường. |
| `NO_ROW/PENDING/CHECK_ERROR` | Điều tra độ đầy đủ/kịp thời hoặc chờ SLA. | Không gán 0, PASS hoặc FAIL khi chưa biết. |

## 15. Đánh giá detector và tránh báo động giả hàng loạt

### 15.1. Tách chất lượng phát hiện với chất lượng dữ liệu

Một ngày bị detector flag có thể là:

- **True positive cho sự cố DQ**: pipeline nhân đôi bản ghi do replay, field NULL tăng vì schema đổi.
- **False positive**: ngày nghỉ có lý do hợp lệ, khuyến mãi làm tăng số đơn.
- **False negative**: nguồn âm thầm giảm 5% suốt nhiều tuần; mô hình tự thích nghi và không báo.
- **Unverifiable**: thiếu manifest, lịch sử quá ít hoặc as-of không tái lập.

**Nhãn sự cố** cần nguồn có thẩm quyền, audit hoặc điều tra được phê duyệt, không lấy chính điểm anomaly làm ground truth.

### 15.2. Các metric giám sát detector

| Chỉ số | Tử số/mẫu số hoặc đơn vị | Ý nghĩa |
| --- | --- | --- |
| `candidate_alert_count` | Số nhóm/kỳ bị flag. | Số cảnh báo được tạo. |
| `confirmed_incident_count` | Số alert được xác nhận là sự cố DQ. | Hiệu quả vận hành. |
| `alert_precision` | Alert DQ đã xác nhận / alert **đã adjudicate**. | Không tính alert chưa review như sai hoàn toàn; báo backlog riêng. |
| `incident_recall` | Sự cố được detector flag / tất cả sự cố được xác minh trong tập đánh giá. | Cần nhãn cả các kỳ **không** được flag. |
| `false_alert_rate` | Alert sai trên tập kỳ/ngữ cảnh đủ đánh giá. | Kiểm soát mệt mỏi cảnh báo. |
| `baseline_coverage` | Nhóm/kỳ có baseline hợp lệ / nhóm/kỳ được kỳ vọng. | Thấy nhóm ít dữ liệu bị loại. |
| `low_support_count` | Số nhóm/kỳ bị hạn chế lịch sử/exposure. | Không che coverage thấp. |
| `missing_expected_period_count` | Số ngày có kỳ vọng nhưng `NO_ROW`. | Nguồn có thể mất hoàn toàn. |
| `calendar_override_count` | Số kỳ được gắn sự kiện đặc biệt theo version. | Phát hiện lạm dụng phân loại holiday. |
| `drift_alarm_count` | Số nguồn/nhóm đổi mức nền kéo dài. | Giám sát model/data contract thay đổi. |
| `incident_time_to_detect` | Từ sự cố đến khi cảnh báo tạo. | Độ kịp thời phát hiện. |
| `review_backlog_age` | Tuổi các alert chưa được xử lý. | Không để LOW_SUPPORT/REVIEW tồn đọng vô hạn. |

Khi áp dụng detector cho **hàng nghìn nhóm × nhiều chỉ số**, một ngưỡng cố định có thể sinh hàng trăm báo động giả. Cân nhắc:

1. **Phân tầng severity theo business impact** (ví dụ lỗi định danh nhạy cảm có thể cần xử lý ngay).
2. Ngưỡng theo **phân phối và nhóm** đã hiệu chuẩn; theo dõi false-alert budget.
3. Yêu cầu **persistence** (ví dụ nhiều kỳ liên tiếp) đối với rủi ro thấp, nhưng không trì hoãn lỗi có hậu quả cao.
4. Kiểm soát multiple testing/FDR khi phù hợp về thống kê; không gọi z robust là p-value mà không có hiệu chuẩn.
5. **Cảnh báo thay đổi baseline** và số nhóm không có score, chứ không chỉ số anomaly.

### 15.3. Backtest đúng thời điểm

Muốn đánh giá model trên lịch sử:

- Tại mỗi ngày target, chỉ dùng dữ liệu/lịch sự kiện **được biết trước as-of của ngày đó**.
- Không dùng corrected values được nạp sau nhiều tuần mà không gắn restatement.
- Không bỏ ngày khó/thiếu dữ liệu để cải thiện precision giả.
- Chia tập theo **thời gian**, không ngẫu nhiên trộn ngày quá khứ/tương lai khi học baseline có trend.
- Kiểm thử **dịp lễ, Tết âm lịch, tuần có promotion, ngày đổi DST** ở source đa vùng.
- Có ground truth sự cố **ngoài những ngày detector từng báo**, để đo recall.
- Báo hiệu suất theo **nguồn/tenant/quy mô**; mô hình tốt ở nhóm lớn có thể rất kém với nhóm ít mẫu.

### 15.4. Model drift và data drift khác nhau

| Loại | Ví dụ | Hướng điều tra |
| --- | --- | --- |
| **Data distribution drift** | Giờ mua hàng chuyển sang tối do hành vi người dùng. | Cập nhật baseline có kiểm soát nếu là biến động thật. |
| **Concept/relationship change** | Tỷ lệ lỗi thay đổi theo kích thước lô do pipeline mới. | Xem lại feature, rule và ngưỡng. |
| **Schema/contract drift** | Source đổi trạng thái `SUCCESS` thành `DONE`; validity rule fail. | Sửa contract/mapping, không chỉ nới threshold. |
| **Observation drift** | Late data tăng, một số ngày chỉ được chốt 80% khi detector chạy. | Sửa completeness/watermark trước khi đánh giá anomaly. |
| **Seasonality shift** | Ngày nghỉ thay đổi, Tết theo lịch âm. | Cập nhật calendar version và backtest. |
| **Adversarial/duplicate contamination** | Replay kéo baseline count lên sau nhiều lần nạp bù. | Kiểm tra uniqueness, giữ baseline trước sự cố. |

Không coi mọi drift là sự cố và cũng không “hợp pháp hóa” drift chỉ bằng việc tự retrain. Cần bằng chứng nghiệp vụ, owner và kiểm tra trên một khoảng xác nhận độc lập.

## 16. Vận hành SQL/Java theo pipeline thực tế

### 16.1. Tại ingestion

1. Giữ **raw event ID, tenant/source, event_at, gateway_received_at, batch/run ID**.
2. Parse timestamp đúng zone, xác định **business date** theo hợp đồng.
3. Kiểm soát **uniqueness** của event logic và ghi riêng raw receipts/replays.
4. Đo **completeness, schema validity, reference integrity và ready SLA** trên dữ liệu cơ sở.
5. Không tạo metric `COMPLETE` khi batch còn mở hoặc manifest chưa chốt.

### 16.2. Tại metric aggregation

1. Chọn **metric definition và grain** có version.
2. Tổng hợp **numerator + denominator**, không chỉ tỷ lệ; lưu `eligible/inspected_count`.
3. Dựng **expected calendar** từ registry, không chỉ các ngày có dữ liệu.
4. Đóng snapshot/as-of, ghi `calendar_version`, `metric_version` và trạng thái mỗi kỳ.
5. Kiểm tra lệch số từ upstream, missing periods và kỳ có source outage.

### 16.3. Tại detector

1. Xác nhận target đủ điều kiện và loại ngày đặc biệt.
2. Chọn **đúng lịch sử cùng mùa vụ**, trước target, các kỳ COMPLETE.
3. Dùng **trend/forecast** khi mức nền tăng/giảm có bằng chứng.
4. Kiểm tra **số kỳ, exposure, robust scale**; trả trạng thái chưa đủ điều kiện thay vì score giả.
5. Với nhóm ít mẫu, xem xét **cấp cha** phù hợp hoặc posterior/interval, có ghi model support.
6. Tạo **ANOMALY_CANDIDATE** rồi kiểm tra nguồn, deploy, lịch khuyến mãi và duplicate.

### 16.4. Tại xử lý sự cố

1. **Khoanh vùng** tenant/source/region, thời gian, metric, mức độ và downstream impact.
2. **Bảo toàn bằng chứng**: raw/manifest, baseline samples, điểm số, trạng thái lịch, data snapshot, model version.
3. **Đối soát nguyên nhân**: thiếu bản ghi thật, pipeline trễ, schema, retry/replay, nguồn ngừng gửi, sự kiện kinh doanh.
4. **Cách ly có điều kiện**: chỉ cách ly bản ghi/quy trình theo rule được duyệt; không xóa dữ liệu hợp lệ chỉ vì biến động.
5. **Sửa tại nguồn và backfill idempotent**: kiểm tra khóa logic, trạng thái as-of, late-arrival, không nhân bản.
6. **Đánh giá lại và restatement**: ghi kết quả theo snapshot mới, không âm thầm sửa lịch sử đã chốt.
7. **Đo hiệu quả**: false alerts, incident recall, coverage, thời gian khôi phục và số bản ghi còn lỗi.

## 17. Bộ ca kiểm thử ranh giới

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Thứ Hai 40 đơn, median cùng thứ 97,5, MAD 7,5, đủ 6 kỳ | Robust z ≈ **−5,17**, `ANOMALY_CANDIDATE` nếu ngưỡng 3,5. |
| T02 | Thứ Ba 40 đơn, median thứ Ba 30, MAD 1 | Điểm **dương cao**, khác ý nghĩa thứ Hai 40; điều tra tăng. |
| T03 | Lịch sử 7 kỳ cùng giá trị 10 | `ZERO_MAD_REVIEW`, không chia 0. |
| T04 | Lịch sử có đúng 5 kỳ COMPLETE, policy cần ≥6 | `INSUFFICIENT_SEASONAL_HISTORY`. |
| T05 | Một ngày lịch sử không có row | Không tính là 0, số kỳ hợp lệ giảm. |
| T06 | Ngày mục tiêu `PENDING` | `TARGET_NOT_FINAL`, không báo giảm vì batch chưa xong. |
| T07 | Ngày mục tiêu `COMPLETE`, count 0, nguồn được kỳ vọng hoạt động | Có thể là sự cố lớn; được đưa vào xét count. |
| T08 | Ngày mục tiêu là `PROMOTION` | `SPECIAL_CALENDAR_REVIEW` hoặc baseline promotion riêng. |
| T09 | Tết âm lịch có ngày thay đổi theo năm | Dùng calendar có version; không so cố định cùng ngày dương lịch. |
| T10 | Count tăng đều 10 đơn/tuần | Đánh giá trend; không chỉ so với mean cũ. |
| T11 | Broker replay làm tăng raw receipts nhưng số event logic không tăng | Cảnh báo uniqueness/replay, không gọi đó là tăng nhu cầu thật. |
| T12 | Một nhóm 1 lỗi/2 giao dịch | 50% quan sát, `LOW_EXPOSURE`, không tự kết luận tỷ lệ dài hạn. |
| T13 | Một nhóm 0 lỗi/0 giao dịch | Tỷ lệ không xác định, `ZERO_EXPOSURE`; kiểm tra kỳ vọng nguồn. |
| T14 | Posterior Beta(2,98) với 1 lỗi/2 | \((1+2)/(2+100)≈2,94\%\), **không phải** tỷ lệ quan sát. |
| T15 | Parent baseline từ nguồn có quy mô gấp 100 và chưa normalize exposure | `NO_VALID_PARENT_BASELINE` hoặc chuẩn hóa quy mô trước pooling. |
| T16 | Pooled mean nhóm 1 kỳ mean 12, parent 10, κ=4 | 10,4; ghi cờ pooling support, không chứng minh giá trị thật. |
| T17 | Baseline được tính cả target | Backtest/leakage **không hợp lệ**; loại target khỏi train. |
| T18 | Baseline lấy correction sau thời điểm as-of lịch sử | Kết quả không tái lập; cần snapshot/version đúng. |
| T19 | Nhiều nghìn alert độc lập khi hạ threshold | Theo dõi false-alert budget/multiple testing; không coi mỗi outlier là incident. |
| T20 | Source mất hoàn toàn không có dòng metric | Expected grid vẫn có `NO_ROW`; không biến nguồn mất thành “0 anomaly”. |
| T21 | Ngày DST rút ngắn còn 23 giờ, metric hourly | Không mặc định 24 slot giống nhau; chuẩn hóa time windows. |
| T22 | p95 latency chỉ tính event đã ready | Cần hiển thị backlog/breach, không cho p95 đẹp giả. |
| T23 | Ngày lỗi high severity có một quan sát | Quy tắc tuyệt đối vẫn có thể kích hoạt incident; LOW_SUPPORT không che tất cả. |
| T24 | Metric count = 0 trong planned shutdown `NOT_EXPECTED` | Không báo outage trái lịch hoạt động. |

## 18. Bài tập thực hành

### Tình huống A: ngày trong tuần và MAD

Một cửa hàng A đã có sáu kỳ thứ Hai `COMPLETE`, `NORMAL`, số đơn logic lần lượt: **80, 90, 95, 100, 105, 110**. Thứ Hai mục tiêu chỉ có **40 đơn**.

**Yêu cầu:**

1. Tính median lịch sử.
2. Tính sáu độ lệch tuyệt đối và MAD.
3. Tính robust z-score dùng hệ số 1,4826.
4. Với ngưỡng `|z| ≥ 3,5`, trạng thái ban đầu là gì? Có thể kết luận nguồn sai không?
5. Nếu ngày mục tiêu là ngày lễ/khuyến mãi, phải thay đổi gì?
6. Nếu sáu tuần có hai kỳ chưa hoàn tất, policy yêu cầu 6 kỳ, có được thay hai kỳ thiếu bằng 0 không?
7. Nếu trung bình số đơn tăng 10 đơn mỗi tuần, baseline median có còn đủ để dự báo mục tiêu không?

### Tình huống B: nhóm có ít quan sát

Ba nhóm sau đều `COMPLETE`:

| Nhóm | Invalid | Inspected | Tỷ lệ thô |
| --- | ---: | ---: | ---: |
| A | 1 | 2 | 50% |
| B | 10 | 100 | 10% |
| C | 0 | 0 | Không xác định |

Giả sử prior minh họa Beta(2,98), ngưỡng cần review support **30 inspected**.

**Yêu cầu:**

1. Phân loại support của A, B, C.
2. Tính posterior mean của A và B.
3. Với C, có thể báo “0% lỗi” hay “2% lỗi quan sát” không?
4. Tại sao không chọn một ngưỡng 15% tỷ lệ thô cho mọi nhóm rồi tự động phạt A?
5. Có thể dùng baseline vùng cho A khi các cửa hàng trong vùng khác quy mô 100 lần không?
6. Nếu A có một giao dịch sai tiền nghiêm trọng, có nên bỏ qua vì LOW_EXPOSURE không?
7. Nếu nguồn B bị gửi lại toàn bộ 100 bản ghi, hãy nêu kiểm tra để không đếm 20 lỗi/200 giao dịch **như dữ liệu mới**.

### Tình huống C: thiếu ngày và lịch kỳ vọng

Một nguồn POS phải gửi một batch mỗi ngày, chậm nhất **06:00 ngày kế tiếp**. Tại một as-of được chọn:

| Ngày | Metric row | Period state | Received count | Lịch hoạt động |
| --- | --- | --- | ---: | --- |
| 01/11 | Có | COMPLETE | 100 | NORMAL |
| 02/11 | Không có | — | — | NORMAL, bắt buộc gửi |
| 03/11 | Có | PENDING | NULL | NORMAL |
| 04/11 | Có | COMPLETE | 0 | NORMAL, bắt buộc hoạt động |
| 05/11 | Có | NOT_EXPECTED | 0 | SHUTDOWN được duyệt |
| 06/11 | Có | CHECK_ERROR | NULL | NORMAL |

**Yêu cầu:**

1. Vì sao ngày 02/11 khác ngày 04/11?
2. Ngày nào là **0 được xác nhận**, ngày nào **chưa có quan sát**?
3. Ngày 03/11 đã quá deadline chưa phụ thuộc dữ kiện nào?
4. Có được dùng cả sáu ngày để tính mean baseline như 100, 0, 0, 0, 0, 0 không?
5. Nếu source biến mất ngày 02/11 và không có bất kỳ dòng nào, truy vấn `GROUP BY` trực tiếp trên metric table có phát hiện được không?
6. Nếu tháng sau nguồn nạp bù ngày 02/11, có được sửa ngược kết luận SLA “đến đúng hạn” của snapshot cũ không?

### Tình huống D: thiết kế detector production

Một nền tảng đo tỷ lệ schema invalid theo **tenant × connector × ngày**, hơn 5.000 nhóm. Nhiều connector mới có rất ít dữ liệu; tháng này có khuyến mãi khiến lượng giao dịch tăng, đồng thời một thay đổi API làm tỷ lệ invalid tăng ở một số connector.

**Yêu cầu:**

1. Đề xuất tối thiểu sáu trường metadata để tái lập một quyết định anomaly.
2. Phân biệt giải pháp cho **mùa vụ**, **trend**, **LOW_EXPOSURE**, **NO_DATA** và **CONTRACT_DRIFT**.
3. Đề xuất ba metric để biết detector đang che sai do nhóm nhỏ hoặc cảnh báo quá nhiều.
4. Nêu cách chọn parent baseline mà không áp mức nền số lượng tuyệt đối của nhóm lớn cho nhóm nhỏ.
5. Vì sao cần sample nhãn gồm những kỳ detector không cảnh báo?
6. Viết luồng xử lý trước và sau khi có bằng chứng API đổi schema thật.

### Gợi ý đáp án

**Tình huống A**

1. Median = \((95+100)/2=\mathbf{97{,}5}\).
2. Độ lệch: **17,5; 7,5; 2,5; 2,5; 7,5; 12,5**; median của chúng = **7,5**.
3. \(z=(40-97{,}5)/(1{,}4826×7{,}5)\approx\mathbf{-5{,}17}\).
4. **ANOMALY_CANDIDATE**, chưa xác nhận lỗi; cần đối soát ngày đã COMPLETE, calendar, số event logic, nguồn, late data.
5. Dùng **baseline cùng loại sự kiện đặc biệt** đủ lịch sử hoặc chuyển business review; không so thẳng với NORMAL.
6. **Không.** Chỉ còn bốn kỳ hợp lệ → **INSUFFICIENT_SEASONAL_HISTORY** khi policy cần sáu; NULL không phải 0.
7. Trend tăng có thể khiến baseline median bị trễ; cân nhắc mô hình trend/seasonal forecast và backtest trước khi dùng ngưỡng.

**Tình huống B**

1. A **LOW_EXPOSURE**; B đủ 100 cơ hội để vào tầng đánh giá theo ngưỡng minh họa; C **ZERO_EXPOSURE**.
2. A: \((1+2)/(2+100)=\mathbf{2{,}94\%}\) (xấp xỉ). B: \((10+2)/(100+100)=\mathbf{6\%}\).
3. **Không.** Không có quan sát thì tỷ lệ lỗi **không xác định**; posterior prior 2% (nếu tính về mặt mô hình) không phải tỷ lệ đã quan sát.
4. 1/2 rất biến động; cần uncertainty, hỗ trợ theo số giao dịch và ngưỡng theo tác động. Một lỗi nặng vẫn xử lý bằng rule tuyệt đối.
5. Không pooling count thô khi quy mô khác 100 lần; có thể dùng **rate theo exposure**, cấp cha tương đồng và kiểm tra calibration.
6. **Không.** Quy tắc lỗi giá trị nghiêm trọng có thể cần cách ly/escalation ngay bất kể số mẫu.
7. Dùng khóa sự kiện logic/idempotency, nguồn/run ID, so received receipts với unique events và kiểm tra replay/duplicate; không tính lần gửi lại là giao dịch mới.

**Tình huống C**

1. Ngày 02 **NO_ROW**: không biết dữ liệu/đã gửi chưa; ngày 04 **CONFIRMED_ZERO** sau khi kỳ đã COMPLETE, có thể là sự cố do phải có hoạt động.
2. 04 là 0 được xác nhận; 02 là chưa quan sát; 03/06 chưa có count xác nhận ở trạng thái tương ứng; 05 `NOT_EXPECTED` nên 0 không là outage.
3. Cần **as-of theo zone**, deadline ngày kế tiếp và trạng thái manifest; nếu chưa quá 06:00 ngày sau thì vẫn PENDING, sau deadline thì theo SLA đã duyệt.
4. **Không.** Chỉ 01 và 04 có count `COMPLETE` ở ngày được kỳ vọng hoạt động. Trộn NULL, pending, shutdown thành 0 sẽ làm lệch baseline.
5. **Không nếu chỉ group trên dòng hiện có.** Cần `expected_grid` dựng từ registry các ngày/nguồn bắt buộc, rồi `LEFT JOIN`.
6. **Không.** Có thể phục hồi completeness trong snapshot mới, nhưng không biến trạng thái **đúng hạn tại as-of cũ** thành PASS hồi tố; giữ restatement.

**Tình huống D**

1. Ví dụ `tenant/source/metric/rule_version`, `business_date`, `snapshot_id/as_of`, `calendar_version`, `baseline_window/support`, `baseline_level`, `model_version`, `observed/expected numerator-denominator`, `score/state`.
2. **Mùa vụ:** so cùng thứ/giờ và holiday; **trend:** forecast/drift kiểm soát; **LOW_EXPOSURE:** uncertainty/pooled model; **NO_DATA:** expected cadence/manifest; **CONTRACT_DRIFT:** kiểm tra schema/rule mapping và đối soát deploy.
3. Ví dụ `baseline_coverage_pct`, `low_support_count`, `false_alert_rate`, `alert_precision`, `review_backlog_age` và `missing_expected_period_count`.
4. Chọn parent có cùng semantics và thời kỳ; so **rate/exposure-normalized metric** hoặc mô hình có offset theo quy mô, ghi mức hỗ trợ; không áp mean count của parent lớn cho group nhỏ.
5. Để đo **incident recall/false negatives**, cần nhìn cả những kỳ không được flag; chỉ gán nhãn alert sẽ không biết lỗi bị bỏ sót.
6. Trước xác nhận: giữ `ANOMALY_CANDIDATE`, chặn auto-delete, kiểm tra completeness/timeliness/calendar. Sau xác nhận: tạo **CONFIRMED_DQ_INCIDENT**, sửa contract hoặc source, cách ly theo policy, nạp bù idempotent, đối soát và giữ kết quả trước/sau theo version.

## Ghi nhớ

- **Giá trị lạ không tự là dữ liệu lỗi.** Mùa vụ, trend, lễ/Tết và khuyến mãi có thể tạo biến động hợp lệ; luôn xét lịch và mục đích sử dụng.
- Phải chốt **grain, event/business date, snapshot/as-of, expected cadence và numerator/denominator** trước khi đo. **NO_ROW, PENDING, CHECK_ERROR, NOT_EXPECTED và COMPLETE_ZERO** là những trạng thái khác nhau.
- Baseline theo mùa vụ nên chỉ dùng **kỳ lịch sử đã hoàn tất, cùng loại ngày và trước target**. Median/MAD giúp robust, nhưng **MAD=0 hoặc thiếu kỳ** không được gán score 0 giả.
- **Nhóm ít kỳ** khác **nhóm ít cơ hội quan sát**; tỷ lệ 1/2 cần được trình bày cùng support/uncertainty. Beta smoothing và partial pooling cần prior/parent đã kiểm chứng, không được lấy làm số lỗi quan sát.
- **Xu hướng thực** có thể làm baseline cố định sai; **drift do lỗi** cũng có thể bị model thích nghi quá nhanh. Giữ rule version, backtest theo thời gian và đối chiếu business/system events.
- `ANOMALY_CANDIDATE` chỉ là **tín hiệu điều tra**; sự cố được xác nhận phải có evidence. Theo dõi false alerts, incident recall, baseline coverage, low support và khả năng phục hồi.
- SQL/Java trong `DATA_QUALITY` phải giữ **lịch kỳ vọng, mẫu số, trạng thái kiểm tra, provenance và snapshot**, kết hợp **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** để không “làm đẹp” số liệu bằng cách bỏ những trường hợp khó.
