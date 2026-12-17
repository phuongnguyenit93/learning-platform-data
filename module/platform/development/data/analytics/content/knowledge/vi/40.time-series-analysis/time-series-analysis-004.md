# Nhận diện ngày lễ, chiến dịch và biến cố tác động đến chuỗi

Một dashboard ghi nhận số yêu cầu dịch vụ mỗi ngày: hai tuần đầu gần như ổn định, tuần thứ ba bỗng tăng mạnh rồi tuần thứ tư giảm. Một người xem có thể kết luận “sản phẩm vừa tăng trưởng, sau đó mất đà”. Nhưng trong lịch vận hành có **một ngày hoạt động đặc biệt**, **chiến dịch thu hút khách kéo dài bốn ngày** và **sự cố nhận yêu cầu**. Nếu không gắn ba sự kiện ấy vào trục thời gian, nhà phân tích dễ coi biến động nhất thời là xu hướng dài hạn, dự báo sai năng lực phục vụ hoặc gán toàn bộ mức tăng cho chiến dịch.

Trong chương **Phân tích chuỗi thời gian** của module **DATA_ANALYTICS**, bài này hướng dẫn chuyển câu hỏi kinh doanh thành một phân tích có thể tái lập: **khóa chỉ số và lịch → chuẩn hóa thời gian → xây event calendar có bằng chứng → tách mức nền, xu hướng, mùa vụ, biến cố → tính chênh quan sát–kỳ vọng → đánh giá giới hạn suy luận nhân quả → đưa biến lịch vào dự báo đúng thời điểm có thông tin → kiểm tra kết quả ngoài mẫu → khuyến nghị có điều kiện**. Python/pandas và SQL được dùng để khám phá chuỗi, lập bảng sự kiện, kiểm tra độ nhạy và phát hiện lỗi dữ liệu.

Bộ dữ liệu giả định xuyên suốt gồm **28 ngày từ thứ Hai 05/10/2026 đến Chủ nhật 01/11/2026** của một sản phẩm tiếp nhận yêu cầu dịch vụ, đo **số yêu cầu gửi thành công/ngày**. Trong mô hình tạo dữ liệu học tập, tổng số ở trạng thái **không có các biến cố đang nghiên cứu** là **2.930**, tổng quan sát là **3.070**; có ba nhóm biến động được cài có chủ đích: **ngày hoạt động đặc biệt 20/10 (−35)**, **chiến dịch 22–25/10 (+230 cộng dồn)** và **sự cố tiếp nhận 29/10 (−55)**, tác động ròng **+140 yêu cầu**. Mọi số liệu đều **do bài học tự tạo**, không phải sự kiện hoặc số liệu thật của doanh nghiệp.

> **Điều bắt buộc phân biệt:** những “tác động” ±35, +230 và −55 là **tham số biết trước khi xây dữ liệu mô phỏng**, giúp người học kiểm tra phép tính. Với dữ liệu kinh doanh thật, **kỳ vọng không có sự kiện không quan sát trực tiếp được**; chênh với baseline chỉ là **association/anomaly** nếu chưa có thiết kế nhận dạng nhân quả. Riêng sự cố làm giảm **yêu cầu gửi thành công** chưa chứng minh **nhu cầu thật của khách** cũng giảm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nêu sự khác biệt giữa **xu hướng (trend)**, **mùa vụ (seasonality)**, **ngày lễ/lịch đặc biệt**, **chiến dịch có kế hoạch** và **biến cố bất ngờ**.
2. Khóa grain, timezone, kỳ quan sát, thời điểm dữ liệu xuất hiện (`as_of`) và định nghĩa **đơn vị đo** trước khi so chuỗi.
3. Lập **event calendar** với loại sự kiện, cửa sổ hiệu lực, đối tượng chịu tác động, nguồn xác nhận, ngày công bố và version.
4. Phân biệt **ngày nghỉ theo pháp luật**, **ngày kỷ niệm**, **lịch nghỉ nội bộ** và ngày cao điểm bán hàng, không tự coi chúng là một.
5. Xây **baseline không sự kiện** có weekday pattern, thay đổi mức theo tuần và nhiễu ngày; hiểu vì sao baseline thực không biết chắc.
6. Gắn đúng ngày của **sự kiện một ngày**, **chiến dịch nhiều ngày** và **sự cố gián đoạn**, bao gồm event lead/lag nếu có bằng chứng.
7. Đối soát chuỗi giả định **2.930 + (−35 + 230 −55) = 3.070** và bảng từng tuần.
8. Tính mức chênh tuyệt đối/tương đối có **mẫu số rõ** thay vì lấy một ngày trước so một ngày sau tùy tiện.
9. Phát hiện các bẫy **weekday confounding, trend confounding, overlapping events, anticipatory effects, reporting delay**.
10. Phân biệt **request attempts**, **accepted requests**, **completed requests**, doanh số và tỷ lệ chuyển đổi khi gặp outage.
11. Thiết kế mô hình có **holiday/event regressors**, lead/lag và sai số tự tương quan, hiểu vấn đề cộng tuyến.
12. Phân biệt **ước lượng mô tả**, **forecast** và **đánh giá nhân quả**; biết khi nào cần control group, DiD hoặc experiment.
13. Dùng lịch sự kiện **biết tại forecast origin** để tránh đưa thông tin outage tương lai vào backtest.
14. Tạo bảng ngày và feature calendar bằng **Python/pandas**, thực hành event join không nhân số dòng.
15. Dùng **SQL** tổng hợp daily requests độc lập với event table; gắn nhiều event bằng flag ở grain ngày.
16. Đánh giá kết quả bằng **time-based backtesting**, kiểm tra residual theo event window và viết khuyến nghị có giới hạn.

## 2. Đầu tiên phải phân biệt những gì đang biến động

Một chuỗi \(y_t\) có thể thay đổi vì nhiều cơ chế:

| Thành phần | Ý nghĩa | Dấu hiệu thường gặp | Rủi ro diễn giải |
| --- | --- | --- | --- |
| **Level** | Mức bình thường của chỉ số. | Xấp xỉ 100 yêu cầu/ngày giữa các kỳ giống nhau. | Dùng một ngày bất thường làm “mức bình thường”. |
| **Trend** | Thay đổi dài hạn của mức trung bình. | Tăng đều theo nhiều tuần/tháng. | Dùng hai điểm để kết luận tăng trưởng bền vững. |
| **Weekly seasonality** | Quy luật lặp theo thứ/ca. | Thứ Sáu nhiều hơn Chủ nhật. | So thứ Sáu với Chủ nhật rồi gọi là hiệu ứng quảng cáo. |
| **Calendar/holiday** | Ngày lễ quốc gia, lịch nghỉ, ngày kỷ niệm, ngày nghỉ bù. | Nhu cầu hoặc công suất khác một ngày thường. | Gọi một ngày kỷ niệm là ngày nghỉ pháp định. |
| **Campaign** | Chương trình chủ động với lịch, đối tượng, ngân sách, thông điệp. | Traffic/request tăng quanh launch. | Lấy toàn bộ phần tăng làm incremental uplift. |
| **Incident** | Outage, lỗi tracking, hết hàng, thay đổi chính sách bất ngờ. | Chỉ số tụt mạnh, spike retry. | Coi dữ liệu mất là nhu cầu khách biến mất. |
| **Random variation** | Dao động không giải thích bởi feature đã có. | Tăng giảm nhỏ giữa ngày tương tự. | Gán từng chênh nhỏ cho một nguyên nhân. |

Một cách nhìn khái niệm:

\[
y_t=\underbrace{b_t}_{\text{mức nền}}
    +\underbrace{s_t}_{\text{mùa vụ}}
    +\underbrace{\theta_t}_{\text{lịch/biến cố}}
    +\underbrace{\varepsilon_t}_{\text{nhiễu}}.
\]

Đây **không phải công thức nhân quả tự động**. Những thành phần có thể tương tác và không nhận diện được nếu dữ liệu quá ít hoặc sự kiện trùng với xu hướng/khác biệt khác.

## 3. Đặt câu hỏi kinh doanh có thể kiểm chứng

Thay vì “chiến dịch có tốt không?”, hỏi:

> “Đối với **số yêu cầu gửi thành công** của dịch vụ S, ngày địa phương `Asia/Ho_Chi_Minh`, trong **28 ngày 05/10–01/11/2026**, có những lịch hoạt động đặc biệt, chiến dịch và sự cố nào trùng thời điểm biến động? Khi so với baseline điều chỉnh weekday và xu hướng, chênh lệch bao nhiêu? Những chênh lệch nào chỉ là **mô tả**, và bằng chứng nào cần có trước khi kết luận **tác động nhân quả**?”

Câu hỏi đó có ba lớp:

1. **Mô tả:** ngày nào khác thường, độ lớn và direction ra sao?
2. **Giải thích bằng dữ liệu:** có event record, log outage, nguồn chiến dịch, thay đổi tracking nào khớp ngày?
3. **Suy luận:** có đủ đối chứng/thiết kế để ước lượng kết quả **nếu sự kiện không xảy ra** không?

Không vượt từ lớp 1/2 sang lớp 3 mà không nêu giả định nhận dạng.

## 4. Hợp đồng dữ liệu về grain, thời gian và nguồn

| Trường/quy ước | Trong fixture | Vì sao cần |
| --- | --- | --- |
| `metric` | **Số yêu cầu gửi thành công** (`accepted_requests`). | Không thay bằng impressions, attempts hoặc completed tickets. |
| `grain` | Một **ngày địa phương × sản phẩm S × market đã khóa**. | Không tính một yêu cầu ở hai product/market. |
| `request_id` | Đã dedup trên một sự kiện gửi thành công duy nhất. | Retry/client-server events không thành hai yêu cầu. |
| `observed_at` | Thời điểm request được server chấp nhận. | Khác thời điểm người dùng mở trang hoặc bắt đầu thử. |
| `timezone` | `Asia/Ho_Chi_Minh` (UTC+07:00). | Ngày/weekday đúng theo trải nghiệm khách và lịch vận hành. |
| `date range` | `[2026-10-05 00:00+07, 2026-11-02 00:00+07)`. | Bao trọn 28 ngày, không đếm ngày 02/11. |
| `as_of` | Snapshot giả định **05/11/2026 12:00+07**. | Bản ghi nạp muộn sau cutoff không dùng trong bản chốt này. |
| `event_calendar` | Một record/event, kèm ngày tác động và type. | Truy nguyên quyết định phân loại. |
| `data quality` | Có xác nhận đủ requests mỗi ngày; log sự cố riêng. | Không coi ETL thiếu dữ liệu là demand giảm. |
| `currency/revenue` | **Không áp dụng** cho đếm request. | Không trộn các chỉ số kinh doanh có unit khác. |
| `counterfactual` | Chỉ **biết chính xác vì fixture được dựng**. | Với dữ liệu thật phải ước lượng. |

Đối với log nhiều múi giờ, chuyển `created_at_utc` tới timezone **trước khi lấy `.date()`**. Khoảng nửa mở tránh đếm một request đúng 00:00 ngày 02/11 vào cả hai kỳ.

## 5. Lập taxonomy cho lịch và biến cố

| Loại | Ví dụ tổng quát | Cửa sổ hợp lý | Feature thường có |
| --- | --- | --- | --- |
| **Public holiday** | Tết, ngày nghỉ theo lịch pháp lý áp dụng. | Ngày chính, ngày nghỉ bù, ngày cận kề nếu có bằng chứng. | `holiday_official`, `is_day_off`. |
| **Commemoration/special day** | Ngày kỷ niệm, sự kiện văn hóa, ngày đặc biệt của khách mục tiêu. | Ngày hoặc tuần liên quan. | `special_day`, `market_relevance`. |
| **Company closure** | Công ty hoặc đối tác ngừng phục vụ theo lịch. | Thời gian đóng/mở thực tế. | `supply_closure_hours`. |
| **Campaign** | Flash sale, miễn phí dịch vụ, CRM push, paid media. | Ngày thực chạy, cường độ, trước/sau. | `campaign_active`, `spend`, `exposure`. |
| **Product release** | Thay UI đăng ký, sửa lỗi, bật feature. | Ngày deploy và rollout %. | `release_exposure_share`. |
| **Outage/incident** | API không nhận yêu cầu, mất tracking. | Start/end thực tế, thời gian ảnh hưởng, mức severity. | `outage_minutes`, `affected_scope`. |
| **External shock** | Biến động thị trường, thời tiết, đối thủ. | Theo nguồn ngoài và địa bàn. | `shock_indicator`, `region`. |

**Không tự suy một ngày nghỉ theo pháp luật từ tên một ngày kỷ niệm.** Cần kiểm tra **lịch nghỉ chính thức theo năm/địa bàn**, lịch doanh nghiệp, nghỉ bù và đối tượng thực sự được nghỉ. Trong fixture, **20/10** chỉ là **ngày hoạt động đặc biệt/nghỉ nội bộ giả định của đơn vị**, **không khẳng định đó là ngày nghỉ lễ pháp định tại Việt Nam**.

## 6. Event calendar cần có gì để tái lập?

Một bảng sự kiện tốt không chỉ có `date,event_name`:

| Thuộc tính | Giải thích |
| --- | --- |
| `event_id`, `event_type` | Khóa và taxonomy thống nhất, tránh cùng một chiến dịch bị nhập 4 lần như 4 chiến dịch khác nhau. |
| `start_at`, `end_at` | Khoảng hiệu lực **nửa mở**; nhiều ngày/giờ hoặc chỉ một giờ đều phải thể hiện được. |
| `market`, `product`, `channel` | **Scope** thực sự chịu tác động; không gắn campaign ở Hà Nội vào toàn cầu nếu không có cơ sở. |
| `planned_at`, `announced_at` | Khi nào thông tin kế hoạch đã có thể dùng cho **forecast**. |
| `occurred_at`, `detected_at` | Khi sự cố thật xảy ra/được phát hiện; outage tương lai không có trong lịch dự báo. |
| `posted_at`, `source_version` | Khi data warehouse biết và phiên bản nào. |
| `status` | Planned, confirmed, canceled, actual, corrected; không xem planned như actual nếu đã hủy. |
| `intensity` | Budget, reach, số giờ outage, % thị trường được rollout — chỉ khi đo được. |
| `source`, `owner` | Nguồn lịch, marketer, SRE, operations reviewer, evidence URL/ID. |
| `hypothesis` | Kỳ vọng hướng tăng/giảm được ghi **trước khi xem outcome**, tránh kể chuyện hậu nghiệm. |

**Cùng một ngày có thể có nhiều events.** Bảng day×event có thể có nhiều dòng/ngày; cần tổng hợp thành **flags hoặc features tại grain ngày** trước khi JOIN với daily metric, nếu không request count sẽ bị nhân.

## 7. Event calendar của bộ ví dụ

Fixture này có ba nhóm, **6 ngày có shock trực tiếp**:

| Sự kiện | Ngày hiệu lực (giờ Việt Nam) | Loại | Mức thêm vào chuỗi đã dựng |
| --- | --- | --- | ---: |
| **Ngày hoạt động đặc biệt nội bộ** | **20/10/2026 (Thứ Ba)** | `special_day` | **−35** |
| **Chiến dịch S – ngày 1** | **22/10 (Thứ Năm)** | `campaign` | **+60** |
| **Chiến dịch S – ngày 2** | **23/10 (Thứ Sáu)** | `campaign` | **+80** |
| **Chiến dịch S – ngày 3** | **24/10 (Thứ Bảy)** | `campaign` | **+50** |
| **Chiến dịch S – ngày 4** | **25/10 (Chủ nhật)** | `campaign` | **+40** |
| **Sự cố nhận yêu cầu** | **29/10 (Thứ Năm)** | `outage` | **−55** |

Trong bài, chiến dịch giả định được lập kế hoạch **10/10**, trước khi chạy 22/10; lịch hoạt động đặc biệt đã được biết trước kỳ; còn outage ngày 29/10 **không thể được biết tại thời điểm forecast 18/10**. `impact` trong bảng này chỉ là **phần đóng góp cài sẵn trong bộ dữ liệu mô phỏng** để ta kiểm toán, không phải trường nên có sẵn trong dữ liệu sản xuất.

### 7.1. Không có sự kiện vẫn cần ngày trong bảng

Tạo calendar **đủ 28 ngày** kể cả ngày không event. Nếu chỉ JOIN metric với bảng event bằng **INNER JOIN**, phân tích sẽ loại bỏ phần lớn ngày bình thường, khiến “trung bình quanh event” và mô hình weekday bị sai.

## 8. Tạo mức nền có weekday và trend

Giả định số yêu cầu trung bình **không có sự kiện** theo từng thứ:

| Thứ | Mức gốc không sự kiện (job/ngày) |
| --- | ---: |
| Hai | 100 |
| Ba | 105 |
| Tư | 110 |
| Năm | 100 |
| Sáu | 115 |
| Bảy | 80 |
| Chủ nhật | 70 |
| **Tổng mức gốc một tuần** | **680** |

Thêm mức tăng **+5 requests/ngày cho mỗi tuần kế tiếp** (tuần 1 = +0; tuần 2 = +5; tuần 3 = +10; tuần 4 = +15), và một dao động nhỏ \(\epsilon_t\) có tổng **0 trong mỗi tuần** để đơn giản đối soát:

\[
\boxed{
y_t^{(0)}
=b_{\mathrm{weekday}(t)}
+5(\mathrm{week}(t)-1)+\epsilon_t.
}
\]

\(y_t^{(0)}\) là **số counterfactual do người viết tự tạo**; trong dữ liệu thực ta chỉ quan sát \(y_t\), không thấy trực tiếp \(y_t^{(0)}\).

| Tuần | Weekday base | Trend 7 ngày | Tổng nhiễu | Tổng baseline \(Y_w^{(0)}\) |
| --- | ---: | ---: | ---: | ---: |
| **W1: 05–11/10** | 680 | +0 | 0 | **680** |
| **W2: 12–18/10** | 680 | +35 | 0 | **715** |
| **W3: 19–25/10** | 680 | +70 | 0 | **750** |
| **W4: 26/10–01/11** | 680 | +105 | 0 | **785** |
| **Tổng 28 ngày** | **2.720** | **+210** | **0** | **2.930** |

**Cần nhớ:** fixture đã cài trend rõ ràng; ở chuỗi thực, trend, weekday và holiday effect **phải được ước lượng** và có thể không tách được sạch khi dữ liệu ít.

## 9. Bảng 28 ngày để tự tính và vẽ

Đơn vị: **yêu cầu gửi thành công/ngày**. `No-event` là mức biết được **chỉ vì dữ liệu được mô phỏng**, `Delta` là shock cài sẵn, `Observed` là chuỗi người phân tích sẽ thấy.

| Ngày | Thứ | Tuần | No-event | Delta | Observed | Ghi chú |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 05/10 | Hai | 1 | 100 | 0 | **100** | Bình thường |
| 06/10 | Ba | 1 | 101 | 0 | **101** | Bình thường |
| 07/10 | Tư | 1 | 115 | 0 | **115** | Bình thường |
| 08/10 | Năm | 1 | 97 | 0 | **97** | Bình thường |
| 09/10 | Sáu | 1 | 117 | 0 | **117** | Bình thường |
| 10/10 | Bảy | 1 | 83 | 0 | **83** | Bình thường |
| 11/10 | CN | 1 | 67 | 0 | **67** | Bình thường |
| 12/10 | Hai | 2 | 109 | 0 | **109** | Bình thường |
| 13/10 | Ba | 2 | 111 | 0 | **111** | Bình thường |
| 14/10 | Tư | 2 | 113 | 0 | **113** | Bình thường |
| 15/10 | Năm | 2 | 108 | 0 | **108** | Bình thường |
| 16/10 | Sáu | 2 | 119 | 0 | **119** | Bình thường |
| 17/10 | Bảy | 2 | 82 | 0 | **82** | Bình thường |
| 18/10 | CN | 2 | 73 | 0 | **73** | Bình thường |
| 19/10 | Hai | 3 | 112 | 0 | **112** | Bình thường |
| 20/10 | Ba | 3 | **112** | **−35** | **77** | Ngày đặc biệt |
| 21/10 | Tư | 3 | 121 | 0 | **121** | Bình thường |
| 22/10 | Năm | 3 | **106** | **+60** | **166** | Campaign ngày 1 |
| 23/10 | Sáu | 3 | **130** | **+80** | **210** | Campaign ngày 2 |
| 24/10 | Bảy | 3 | **89** | **+50** | **139** | Campaign ngày 3 |
| 25/10 | CN | 3 | **80** | **+40** | **120** | Campaign ngày 4 |
| 26/10 | Hai | 4 | 112 | 0 | **112** | Bình thường |
| 27/10 | Ba | 4 | 123 | 0 | **123** | Bình thường |
| 28/10 | Tư | 4 | 124 | 0 | **124** | Bình thường |
| 29/10 | Năm | 4 | **117** | **−55** | **62** | Outage |
| 30/10 | Sáu | 4 | 126 | 0 | **126** | Bình thường |
| 31/10 | Bảy | 4 | 100 | 0 | **100** | Bình thường |
| 01/11 | CN | 4 | 83 | 0 | **83** | Bình thường |
| **Tổng** | | | **2.930** | **+140** | **3.070** | Toàn kỳ |

Một bảng khác trong thực tế có thể chỉ có `date`, `observed_requests`, `event flags`; **không có cột `No-event` và `Delta` thật**. Các cột đó ở đây là **ground truth giả định** để kiểm tra liệu phương pháp ước lượng có hợp lý không.

## 10. Đối soát tổng theo tuần và theo sự kiện

| Tuần | Baseline no-event | Special day | Campaign | Outage | Observed |
| --- | ---: | ---: | ---: | ---: | ---: |
| W1 | **680** | 0 | 0 | 0 | **680** |
| W2 | **715** | 0 | 0 | 0 | **715** |
| W3 | **750** | **−35** | **+230** | 0 | **945** |
| W4 | **785** | 0 | 0 | **−55** | **730** |
| **Tổng** | **2.930** | **−35** | **+230** | **−55** | **3.070** |

Đẳng thức toàn kỳ:

\[
\boxed{
2930-35+(60+80+50+40)-55
=2930+140
=3070.
}
\]

Trong W3:

\[
750-35+230=\boxed{945}.
\]

Trong W4:

\[
785-55=\boxed{730}.
\]

Nếu dữ liệu phân tích có `date` chỉ một ngày thiếu hoặc do timezone lệch, những tổng này có thể không còn khớp. Bắt đầu từ **đối soát hàng ngày** rồi mới phát biểu về tác động lớn.

## 11. Bẫy thứ nhất: so tuần 3 với tuần 2 và gọi toàn bộ là hiệu quả campaign

Giữa W2 và W3, observed requests tăng:

\[
945-715=\boxed{230}.
\]

Tỷ lệ:

\[
\frac{945-715}{715}
\approx\boxed{32{,}17\%}.
\]

**230 ở đây vô tình đúng bằng tổng shock campaign +230**, nhưng đó là **trùng số**, không phải cách đo đáng tin. Chênh W3−W2 còn trộn:

- Baseline theo trend: **750−715=+35**.
- Ngày hoạt động đặc biệt: **−35**.
- Campaign: **+230**.

Nên:

\[
\mathrm{W3-W2}
=35-35+230=\boxed{230}.
\]

Nếu ngày đặc biệt khác hoặc trend mạnh hơn, before/after tuần này sẽ **không** bằng campaign delta. Do đó **khớp số không chứng minh nhận dạng đúng**.

### 11.1. W4 giảm mạnh cũng không đủ để tuyên bố campaign “hết tác dụng”

\[
730-945=\boxed{-215}.
\]

Chênh này trộn **campaign dừng**, **sự cố 29/10**, **baseline W4 cao hơn W3** và nhiễu. Không gán cả −215 cho “khách rời đi sau chương trình”, và không dùng một cú giảm đột ngột để suy retention nếu chưa có cohort/long-term outcomes.

## 12. Bẫy thứ hai: so hai ngày cùng thứ cũng chưa đủ

**Thứ Năm 22/10:** observed 166, trong đó campaign thêm +60 so no-event 106. **Thứ Năm 29/10:** observed 62, trong đó outage −55 so no-event 117.

So hai ngày liên tiếp cùng thứ:

\[
62-166=\boxed{-104}.
\]

Nhưng phần này được phân rã trong fixture:

\[
\underbrace{117-106}_{\text{baseline tăng 11}}
\underbrace{-60}_{\text{campaign ở 22/10}}
\underbrace{-55}_{\text{outage ở 29/10}}
=\boxed{-104}.
\]

Vậy **−104 không phải “mức thiệt hại do outage”**. Để nghiên cứu outage, cần baseline ngày 29/10, log sự cố và các tín hiệu nhu cầu không bị mất. Trong fixture, shock được dựng **−55** so no-event 117, tức observed còn 62.

### 12.1. Cùng thứ nhưng không cùng bối cảnh

Một phép so cùng thứ loại được một phần weekly seasonality, nhưng không tự loại **trend**, **lịch sự kiện khác**, **thay đổi tracking**, **ngày nghỉ bù** hay **giờ hoạt động**. Cần ghi lịch feature, không chỉ ghép ngày có cùng tên thứ.

## 13. Counterfactual: mức không sự kiện lấy từ đâu?

Một event effect dạng chênh:

\[
\Delta_t=y_t-y_t^{(0)}.
\]

Trong fixture, cả \(y_t\) và \(y_t^{(0)}\) **được tạo sẵn**, nên:

\[
\sum_{t\in\mathrm{event\ window}}\Delta_t
\]

đúng bằng giá trị shock đã cài. Nhưng trong kinh doanh thật chỉ thấy **\(y_t\)**; \(y_t^{(0)}\) là **kết quả giả định nếu cùng ngày không có sự kiện**. Nó phải được **ước lượng**, chẳng hạn:

- Baseline theo weekday/trend học từ giai đoạn không event.
- Mô hình time series có biến calendar và kiểm soát các đợt khác.
- Nhóm thị trường/kênh **không chịu sự kiện** và kiểm tra xu hướng song song.
- Thử nghiệm có randomization khi chiến dịch và điều kiện vận hành cho phép.
- Synthetic control hoặc interrupted time series với giả định nhận dạng rõ.

Một fitted baseline có thể sai vì biến không quan sát được; **event residual ≠ causal effect** nếu chưa kiểm tra counterfactual đáng tin.

## 14. Phân tích ngày đặc biệt 20/10

Ở 20/10/2026 (thứ Ba), fixture:

\[
y^{(0)}=112,\qquad y=77,\qquad
\Delta=77-112=\boxed{-35}.
\]

Mức chênh trên baseline:

\[
\frac{-35}{112}
=\boxed{-31{,}25\%}.
\]

**Nội dung đúng:** observed accepted requests trong mô hình thấp hơn mức không sự kiện **35 việc**. Không suy rằng nhu cầu khách trong mọi khu vực thấp hơn 31,25%, hoặc mọi ngày 20/10 ở các năm sau cũng sẽ giảm tương tự.

### 14.1. “Ngày lễ” có nhiều cơ chế

- **Demand-side:** khách không làm việc/đi mua sắm nhiều hơn/ít hơn, hành vi theo nhóm và địa phương.
- **Supply-side:** dịch vụ rút ngắn giờ mở, khách không thể gửi thành công.
- **Measurement-side:** log không chạy trong ca nghỉ, nạp dữ liệu muộn.
- **Campaign-side:** thương hiệu có quảng cáo nhân ngày lễ, không thể tách holiday khỏi campaign nếu chồng lấn mà không có thiết kế phù hợp.

Với ngày nghỉ chính thức, cần dùng **lịch theo năm, quốc gia/địa phương và nghỉ bù**; với ngày đặc biệt của doanh nghiệp, dùng **lịch nội bộ và affected scope**. Không gán một `is_holiday=1` chung cho mọi thị trường nếu quy định/ngữ cảnh khác nhau.

## 15. Phân tích chiến dịch 22–25/10

| Ngày campaign | Baseline no-event | Observed | Delta trong fixture |
| --- | ---: | ---: | ---: |
| 22/10 (Năm) | 106 | 166 | **+60** |
| 23/10 (Sáu) | 130 | 210 | **+80** |
| 24/10 (Bảy) | 89 | 139 | **+50** |
| 25/10 (CN) | 80 | 120 | **+40** |
| **Cả chiến dịch** | **405** | **635** | **+230** |

Mức tương đối với baseline cửa sổ:

\[
\frac{230}{405}\approx\boxed{56{,}79\%}.
\]

**Trong bộ dữ liệu do bài tự tạo**, mức tăng 230 là shock được cài, còn 56,79% là tỷ lệ trên 405 counterfactual requests. **Trong báo cáo thật** một chênh quan sát–forecast kiểu này không tự là **incremental lift**: khách có thể đã gửi yêu cầu dù không có campaign, hoặc campaign trùng trend/holiday/đổi channel.

### 15.1. Cửa sổ tác động không nhất thiết bằng ngày chạy

Một campaign có thể gây:

- **Anticipation:** khách chờ ngày giảm giá nên giảm mua vài ngày trước.
- **Immediate lift:** tăng conversion/requests khi push tới.
- **Pull-forward:** khách mua trước, các ngày sau thấp hơn vì nhu cầu đã được dời thời điểm.
- **Lag:** tác động phản hồi sau vài ngày vì khách cần thời gian cân nhắc.
- **Cannibalization:** tăng sản phẩm S nhưng giảm yêu cầu của sản phẩm khác.

Nếu chỉ đo bốn ngày chạy rồi gọi mọi tăng trưởng là incremental value, có thể bỏ mất **pre/post substitution** và tác động dài hạn.

## 16. Outage ngày 29/10 và hiện tượng demand bị che khuất

Fixture có no-event **117** nhưng quan sát chỉ **62 accepted requests**, shock **−55**:

\[
\frac{-55}{117}\approx\boxed{-47{,}01\%}.
\]

Chỉ số giảm gần một nửa có thể do API nhận request lỗi, client không submit được, timeout hoặc một bộ phận tracking không ghi nhận. Nó **không chứng minh** 55 khách đã thôi có nhu cầu, cũng không chứng minh 55 yêu cầu là **doanh thu đã mất**.

Nên xem riêng:

| Chỉ số | Câu hỏi |
| --- | --- |
| **Page visits / form starts** | Có người định gửi yêu cầu nhưng không thể hoàn tất không? |
| **Submit attempts** | Có bao nhiêu lần thử (cần dedup retry)? |
| **Accepted requests** | Bao nhiêu request có server acknowledgment hợp lệ? |
| **Timeout/errors** | Hệ thống bị lỗi trong giờ nào, trên route/API nào? |
| **Retry/recovery** | Khách thử lại sau sự cố? Có delayed catch-up không? |
| **Completed jobs** | Những request được nhận có được xử lý kịp? |
| **Support tickets** | Khách có thông báo sự cố hoặc phàn nàn? |

**Ví dụ chẩn đoán độc lập:** nếu submit attempts vẫn ở mức cao nhưng accepted requests giảm, rất có thể **capacity hoặc data instrumentation** chứ không phải nhu cầu giảm. Không cộng bất kỳ số attempts giả định nào vào tổng **3.070 accepted requests** của fixture.

## 17. Sự kiện chồng lấn và quy tắc phân loại

Trong fixture chính **không có hai shock trên cùng một ngày**. Nhưng thực tế có thể:

- Ngày nghỉ lễ trùng campaign.
- Campaign chạy đúng hôm hệ thống lỗi.
- Product release trùng chiến dịch influencer.
- Phí dịch vụ đổi cùng ngày giá niêm yết đổi.
- Nhiều chiến dịch bao phủ cùng customer segment.

Nếu một ngày có hai event, có thể đặt **hai flags bằng 1**, nhưng không được tự gán \(+100\) là 50 do holiday và 50 do campaign. Muốn nhận diện **hiệu ứng riêng và interaction**, cần **quan sát đủ các tổ hợp** hoặc thiết kế so sánh; nếu hai event **luôn xuất hiện cùng nhau**, hệ số riêng thường **không thể xác định**.

### 17.1. Cộng tuyến hoàn hảo

Nếu `holiday_flag == campaign_flag` trong **mọi ngày** của dữ liệu huấn luyện, mô hình:

\[
y_t=\beta_0+\beta_H H_t+\beta_C C_t+\epsilon_t
\]

không thể tách riêng \(\beta_H\) và \(\beta_C\) từ dữ liệu; chỉ biết tổng \(\beta_H+\beta_C\) (dưới giả định khác). Một phần mềm có thể âm thầm bỏ cột hoặc trả hệ số không ổn định. Cần kiểm tra **rank của design matrix**, lịch chồng lấn và độ bất định, không ép mô hình trả “tác động” riêng.

## 18. Event-time: quan sát trước, trong và sau

Đặt \(t=0\) là ngày **bắt đầu campaign 22/10**. Hãy nhìn:

| Event time so 22/10 | Ngày | Observed | Ghi chú |
| ---: | --- | ---: | --- |
| **−3** | 19/10 | 112 | Không event |
| **−2** | 20/10 | **77** | Có **ngày đặc biệt**, không phải bằng chứng campaign làm giảm sớm. |
| **−1** | 21/10 | 121 | Không event |
| **0** | 22/10 | **166** | Campaign bắt đầu |
| **+1** | 23/10 | **210** | Campaign |
| **+2** | 24/10 | **139** | Campaign |
| **+3** | 25/10 | **120** | Campaign kết thúc |
| **+4** | 26/10 | 112 | Không event |
| **+7** | 29/10 | **62** | Có **outage**, không tự là tác động trễ của campaign. |

Trong đồ thị event study, một **dip tại lead −2** có thể trông như anticipation, nhưng ở fixture chính là **event khác**. Một **dip tại +7** cũng có thể trông như post-campaign cannibalization, nhưng trùng outage. **Event calendar đầy đủ** giúp tránh diễn giải nhầm, song chưa tự loại hết confounding.

### 18.1. Một chương trình duy nhất không đủ để ước lượng event-study ổn định

Với chỉ **một campaign bốn ngày và 28 điểm**, các hệ số lead/lag có thể trùng weekday, trend, holiday hoặc outage. Một event-study nhân quả đáng tin thường cần nhiều đợt/đối tượng so sánh, khoảng pretrends đủ dài và nhận dạng rõ. Không vẽ một đường residual quanh ngày chạy rồi gọi đó là **causal response function**.

## 19. Độ trễ và biến “cường độ” của sự kiện

Indicator \(I_t=1\) chỉ trả lời **sự kiện đang hoạt động hay không**. Nếu campaign trải bốn ngày khác ngân sách, mức ảnh hưởng có thể liên quan đến:

- `spend_t` hoặc impressions **được gán theo đúng ngày tiếp xúc**.
- Số khách eligible hoặc tỷ lệ rollout.
- Số thông điệp CRM được gửi thành công.
- Mức giảm giá hoặc lợi ích trung bình, **không gộp các offer khác nhau**.
- Chỉ số **lead/lag** theo thời gian cần khách cân nhắc.

Một mô hình distributed lag khái niệm:

\[
y_t=\alpha+s_{\mathrm{weekday}(t)}
     +\gamma t+\sum_{\ell=0}^{L}\beta_{\ell}I_{t-\ell}
     +\varepsilon_t.
\]

Tổng \(\sum_{\ell=0}^{L}\beta_\ell\) **chỉ có ý nghĩa rõ** khi đơn vị biến, thiết kế và giả định phù hợp; nếu \(I_t\) là 1 liên tục trong bốn ngày, các biến trễ trùng nhau rất mạnh. Trong bài này, shock campaign ngày 1/2/3/4 không được coi là estimates của \(\beta_\ell\).

### 19.1. Thông tin tương lai không được đưa vào dự báo

`outage_flag` của 29/10 chỉ biết sau khi sự cố xuất hiện; nếu huấn luyện/backtest dự báo ngày 18/10 và cung cấp flag 29/10 = 1 thì mô hình **nhìn thấy tương lai**. Có thể dùng holiday/chiến dịch **đã được công bố** trước forecast origin, còn sự cố chỉ được mô hình hóa bằng **rủi ro/xác suất** hoặc scenario, không bằng actual incident flags chưa biết.

## 20. Mô hình regression với biến calendar

Một mô hình khởi đầu:

\[
\boxed{
y_t=\alpha+\gamma\,\mathrm{weekIndex}_t
    +\sum_{d=1}^{6}\eta_d\,\mathbf1(\mathrm{weekday}=d)
    +\beta_HH_t+\beta_CC_t+\beta_OO_t+\varepsilon_t.
}
\]

Trong đó `H` đánh dấu ngày đặc biệt, `C` chiến dịch, `O` outage; một thứ được chọn làm baseline để tránh dummy trap. Hệ số \(\beta_C\) là **chênh conditional trung bình theo mô hình** nếu tất cả giả định đúng; **không tự là causal incremental impact**.

Khi mô hình áp dụng vào nhiều nguồn/time buckets:

1. Kiểm tra **weekday seasonality**, xu hướng và độ dài dữ liệu.
2. Chọn dạng **additive vs multiplicative**, cân nhắc count models như Poisson/negative binomial khi phù hợp.
3. Xem phần dư có **autocorrelation** và thay đổi phương sai theo thời gian không.
4. Kiểm tra đủ support cho mỗi event type và tương quan giữa các regressors.
5. Kiểm tra tác động trễ/lead **đã đăng ký trước**, không dò hàng trăm cửa sổ rồi chọn p-value đẹp.
6. Với regression suy luận, dùng **standard error phù hợp tự tương quan/cluster** và thừa nhận mẫu 28 ngày quá ngắn.
7. Đo **forecast performance ngoài mẫu** trước khi tin mô hình về năng lực dự báo.

### 20.1. Hệ số trung bình không phản ánh hiệu ứng từng ngày

Trong fixture, campaign có shock **+60, +80, +50, +40** (khác nhau theo ngày). Một `campaign_flag` duy nhất buộc mô hình ước lượng **một tác động chung**, nên có thể bỏ sót cường độ, ngày cao điểm và hành vi đổi kênh. Điều đó chưa chắc xấu nếu mục tiêu là forecast ngắn hạn, nhưng không nên trình bày kết quả như một bảng causal uplift theo ngày.

## 21. Outlier detection: phát hiện chứ chưa giải thích

Một quy trình phát hiện bất thường:

1. **Fit baseline** từ giai đoạn bình thường hoặc mô hình tính được nhiều mùa vụ.
2. Tính `residual = observed − predicted_no_event`.
3. Kiểm tra **magnitude** và độ bất định (rolling prediction error).
4. Đánh dấu ngày vượt ngưỡng có policy, ví dụ \(|r_t|>3\sigma_{\text{historical}}\), với cảnh báo khi residual distribution không ổn định.
5. Join lịch event và log nguyên nhân.
6. Phân loại **confirmed event, suspected anomaly, data-quality issue, unexplained**.
7. Không tự sửa dữ liệu gốc bằng giá trị forecast; giữ **raw outcome** và **annotated outcome**.

Một spike trên metric chuyển đổi có thể do **mẫu số traffic bị mất**; một dip accepted requests có thể do **server rejection**. **Anomaly ≠ event**, và **event timing ≠ proof of cause**.

## 22. Thiết kế đối chứng cho câu hỏi “campaign có gây tăng không?”

Nếu mục tiêu là **incremental impact**, nên ưu tiên một thiết kế khả thi:

- **Randomized holdout** theo khách/geo/account, nếu can thiệp phân nhóm được và không vi phạm quyền lợi/hợp đồng.
- **Geo experiment** với nhóm vùng nhận chiến dịch và vùng không nhận, kiểm tra spillover.
- **Difference-in-Differences (DiD)** có nhóm so sánh và lịch sử pretrends.
- **Interrupted time series** với đủ chu kỳ trước/sau và kiểm soát thay đổi đồng thời.
- **Synthetic control** nếu có nhiều đối tượng không chịu can thiệp và thiết kế phù hợp.

Cần nêu trước **treatment assignment, eligibility, outcome, thời gian ghi nhận trễ, tác động chéo** và guardrails. Không chọn nhóm “không thấy quảng cáo” trong số người tự quyết không tương tác làm đối chứng mà bỏ selection bias.

## 23. Ví dụ DiD độc lập: tại sao before/after là chưa đủ

**Tình huống khác, không cộng vào dữ liệu 28 ngày:**

| Nhóm | Trung bình trước chiến dịch | Trung bình sau chiến dịch | Thay đổi |
| --- | ---: | ---: | ---: |
| **Treatment** | 200 requests/ngày | 260 | **+60** |
| **Control** | 160 requests/ngày | 180 | **+20** |

Ước lượng DiD:

\[
\widehat{\tau}_{\mathrm{DiD}}
=(260-200)-(180-160)
=\boxed{+40\text{ requests/ngày}}.
\]

Trong mô hình này, before/after của treatment là +60, nhưng control cũng tăng +20; DiD tách phần thay đổi chung **nếu** giả định **parallel trends trong kịch bản không treatment** và các điều kiện khác phù hợp.

**Không** tự kết luận hiệu ứng thật là +40 chỉ vì hai phép trừ. Cần xem nhiều điểm trước can thiệp, thay đổi chính sách khác, mix khách, spillover giữa nhóm, thời điểm rollout và uncertainty. Nếu control bị chiến dịch tác động gián tiếp, giả định có thể hỏng.

## 24. Interrupted time series: level shift và slope shift

Khi chỉ có một chuỗi dài, có thể cân nhắc dạng:

\[
y_t=\beta_0+\beta_1t+\beta_2 I(t\ge t_0)
    +\beta_3(t-t_0)_+
    +s_{\mathrm{calendar}(t)}+\varepsilon_t.
\]

Trong đó:

- \(\beta_1\): slope trước biến cố.
- \(\beta_2\): thay đổi mức tại \(t_0\) theo mô hình.
- \(\beta_3\): thay đổi slope sau \(t_0\).

Nhưng **chiến dịch có thời hạn 4 ngày không tự là permanent step change**. Dùng `active window`/pulse indicator và nếu cần lag thay vì ép biến `post=1` mãi mãi. Với outage vài giờ, dùng minute-level/affected hours hoặc tổng ảnh hưởng theo ngày, không giả định đổi trend vĩnh viễn.

### 24.1. Khi không thể nhận dạng riêng các biến cố

Nếu cùng ngày có **campaign, thay giá, release ứng dụng và policy xác nhận request**, mà chỉ có một nhóm và một lần thay đổi, ITS có thể đo **gói can thiệp chung** chứ không tách từng yếu tố. Nên ghi rõ đó là **combined intervention**, thay vì phát minh tỷ trọng đóng góp.

## 25. Ngày lễ có thể dịch chuyển giữa các năm

Một số dịp có ngày **cố định theo dương lịch**, một số gắn **âm lịch**, ngày nghỉ có thể có **lịch bù/nghỉ kéo dài**, và các thị trường khác nhau có lịch khác nhau. Khi tạo feature:

1. Sử dụng **lịch được xác thực cho từng năm và địa bàn**.
2. Lưu `official_holiday` khác `company_day_off`, `school_break`, `commemoration`.
3. Tạo `days_before`, `days_after`, `bridge_day` **nếu giả thuyết có cơ sở**.
4. Xét business days/operating hours; **ngày cuối tuần không đồng nghĩa ngày lễ**.
5. Khi forecast năm sau, phải biết lịch đã được công bố tại forecast origin; các ngày chưa xác nhận dùng provisional flag.
6. Giữ `calendar_version`, `valid_from`, `published_at` để tái tạo quá khứ.

**Không dùng ngày lễ năm trước dịch đúng 365 ngày** cho lịch âm hoặc ngày nghỉ bù. Nếu đồng bộ một feature theo tháng âm lịch cần thư viện/lịch đã xác minh, không tự suy ngày từ dữ liệu hành vi.

## 26. Forecast ex-ante và phân tích hậu kiểm phải tách

Hai bài toán khác nhau:

| Mục tiêu | Feature được phép dùng | Không được làm |
| --- | --- | --- |
| **Forecast tại 18/10** | Weekday tương lai, lịch nghỉ đã biết, chiến dịch đã công bố 10/10, seasonality/trend học tới 18/10. | Cho mô hình biết **outage 29/10** hoặc outcome 22–29/10. |
| **Báo cáo hậu kiểm tại 05/11** | Event logs đã xác nhận cho cả kỳ, request data đủ theo SLA, ngày đóng/mở thực. | Gọi observed–fitted residual là causal lift nếu chưa nhận dạng. |
| **Scenario planning** | Giả định “nếu có outage 2h” hoặc “nếu campaign +X%” được gắn nhãn giả định. | Trình bày scenario như event thật đã xảy ra. |
| **Tái dự báo sau 29/10** | Outage vừa xảy ra và backlog đã quan sát, các ngày tương lai chưa biết. | Sử dụng tín hiệu sau forecast origin khác nhưng gắn nhãn như báo cáo trước đó. |

### 26.1. Vì sao event flag giúp dự báo nhưng chưa chứng minh tác động?

Nếu ngày lễ/chiến dịch có tính lặp và được biết trước, feature lịch có thể giúp giảm forecast error. Nhưng **forecast accuracy ≠ causal identification**. Mô hình có thể khai thác tương quan giữa campaign và mùa peak mà không biết campaign tạo thêm khách hay marketer chọn ngày peak.

## 27. Rolling-origin backtesting có lịch as-of

Để đánh giá mô hình có event features:

1. Chọn nhiều `forecast_origin` theo ngày/tuần.
2. Với mỗi origin, dùng **observed data và event calendar mà hệ thống đã biết tới origin**.
3. Fit model trên train trước origin, forecast 1/7/14 ngày.
4. Các calendar features tương lai **chỉ được cho vào nếu đã public/approved** tại origin.
5. Tính **MAE, WAPE, bias** chung và theo **holiday/campaign/incident/normal days**.
6. Kiểm tra interval coverage, đặc biệt ngày peak/outage.
7. So với baseline naive có weekday để biết event features thực sự cải thiện gì.
8. Ghi data vintage, model version, source freeze và quyết định downstream.

WAPE:

\[
\mathrm{WAPE}=\frac{\sum_t|y_t-\widehat y_t|}{\sum_ty_t},
\]

với tổng observed lớn hơn 0. Với request count thấp, WAPE có thể che lỗi của một nhóm nhỏ nhưng có SLA quan trọng; báo thêm lỗi theo phân khúc và tail.

### 27.1. Backtest có khả năng bị “look-ahead”

Ví dụ dữ liệu chiến dịch chỉ được xác nhận thực chạy sau khi kết thúc; nếu pipeline train một hồi quy trên **actual spend** và dùng `actual_spend` trong backtest từ trước khi chiến dịch diễn ra, forecast sẽ được cung cấp thông tin mà **quá khứ chưa có**. Cần lưu **planned spend phiên bản khi forecast**, không dùng bảng actual được chỉnh sửa sau đó.

## 28. Heterogeneity: event có tác động khác nhau theo nhóm

Một sự kiện có thể:

- Tăng traffic của khách mới nhưng giảm completion của khách hiện hữu.
- Chỉ ảnh hưởng **mobile app**, không ảnh hưởng call center.
- Tác động nhóm B2B vào ngày làm việc khác nhóm B2C.
- Trùng kỳ nghỉ theo khu vực A nhưng không phải khu vực B.
- Tăng accepted requests nhưng tăng hủy do capacity không đáp ứng.
- Đưa người dùng từ web sang app, khiến web requests giảm nhưng tổng không đổi.

Nên lập bảng **segment × event-window × metric** có mẫu số/độ tin cậy, rồi kiểm tra **mix shift**. Không dựa vào một phân khúc có ít quan sát để tuyên bố hiệu ứng chung.

**Chống Simpson:** tổng accepted requests có thể tăng vì tỷ trọng traffic từ kênh vốn có conversion cao tăng, dù conversion ở mỗi kênh không đổi hoặc giảm. Đối với **conversion rate**, hãy xem cả **tử số accepted** và **mẫu số eligible attempts/visitors**.

## 29. Khuyến nghị cần xem nhiều metrics và guardrails

| Metric | Vai trò | Dấu hiệu cần kiểm tra |
| --- | --- | --- |
| **Accepted requests** | Outcome chính của fixture. | Ghi thiếu do incident/duplicate do retry. |
| **Submit attempts** | Tín hiệu demand gần hơn, chưa phải distinct demand tuyệt đối. | Attempts tăng khi request bị timeout. |
| **Eligible visitors** | Mẫu số conversion. | Campaign có đổi mix traffic? |
| **Request completion & SLA** | Công suất đáp ứng sau khi nhận yêu cầu. | Spike request làm tăng backlog, giảm chất lượng? |
| **Refund/cancellation** | Chất lượng của lượng yêu cầu mới. | Đơn tăng nhưng khách hủy nhiều? |
| **Net contribution** | Giá trị kinh tế sau biến phí. | Chi phí campaign và phục vụ có vượt lợi ích? |
| **Revenue recognized/cash** | Chỉ số tài chính khác accepted requests. | Không lấy +230 requests nhân AOV rồi gọi doanh thu chắc chắn. |
| **Support/errors/outage minutes** | Điều tra biến cố. | Có lỗi instrument thay vì lỗi kinh doanh? |

Đặc biệt, **+230 accepted requests cài trong fixture không phải +230 khách trả tiền**. Phải theo funnel request→completed→paid và chi phí, có thể kết hợp causal lift theo người được gán nếu muốn kết luận ROI campaign.

## 30. Checklist chất lượng dữ liệu cho phân tích event

| Kiểm tra | PASS khi | Lỗi nếu không đạt |
| --- | --- | --- |
| **Distinct request** | Một ID chuẩn chỉ được đếm một lần. | Retry làm spike giả trong/outage. |
| **Timezone** | Lấy ngày địa phương sau chuẩn hóa timezone. | Campaign rơi sai ngày. |
| **Calendar completeness** | Có đủ 28 ngày, kể cả ngày ghi nhận 0 hợp lệ. | Mất một ngày bình thường làm méo baseline. |
| **Data watermark** | Chỉ số đủ nạp trước cutoff, missing khác actual zero. | Outage ingestion bị coi là demand giảm. |
| **Metric contract** | Accepted requests, không trộn submitted attempts/completed. | So khác đối tượng qua ngày. |
| **Event provenance** | Có event_id, source, scope, valid times, owner. | Không xác minh event. |
| **Day-event uniqueness** | Một `event_id` một ngày/market, overlap flags có kiểm soát. | JOIN làm nhân số observed. |
| **Planned vs actual** | Campaign planned/actual tách, outage actual không dùng trong dự báo quá khứ. | Leakage. |
| **Counterfactual label** | Fitted baseline là estimate, không phải truth. | Gọi association thành causal effect. |
| **Trend/weekday** | Có kiểm tra ngày trong tuần và trend. | Naive before/after sai. |
| **Overlapping events** | Kiểm tra đồng thời, collinearity và interaction. | Tác động giả do feature thiếu. |
| **Residual structure** | Autocorrelation, variance, regime shift và anomaly. | Khoảng tin cậy quá hẹp. |
| **Experiment validity** | Eligibility, assignment, control, spillover và power. | Không nhận dạng incrementality. |
| **Reproducibility** | Code, snapshot, as-of, calendar version, model version. | Không tái tạo kết quả. |

## 31. Python: dựng chuỗi 28 ngày và baseline giả định

Các khối Python dùng **pandas/NumPy**, chỉ tạo fixture trong bộ nhớ; có thể chạy **tuần tự cùng một notebook**. Trong quy trình biên soạn Knowledge, **chưa thực thi code minh họa**. Vì baseline là thành phần được cài trước trong mô hình giả định, đoạn mã biết chính xác \(y_t^{(0)}\); trong dữ liệu thật không có cột như vậy.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
AS_OF = pd.Timestamp("2026-11-05T12:00:00+07:00")
days = pd.date_range(
    "2026-10-05", periods=28, freq="D", tz=TZ
)
weekday_base = np.array([100, 105, 110, 100, 115, 80, 70])

# Nhiễu giả định nhỏ, tổng = 0 ở mỗi tuần để dễ kiểm tra.
noise_by_week = np.array([
    [0, -4, 5, -3, 2, 3, -3],
    [4, 1, -2, 3, -1, -3, -2],
    [2, -3, 1, -4, 5, -1, 0],
    [-3, 3, -1, 2, -4, 5, -2],
])
assert np.all(noise_by_week.sum(axis=1) == 0)

daily = pd.DataFrame({
    "date": days,
    "week_idx": np.repeat(np.arange(4), 7),
    "weekday": [d.weekday() for d in days],
    "noise": noise_by_week.flatten(),
})
daily["weekday_level"] = weekday_base[
    daily["weekday"].to_numpy()
]
daily["no_event_fixture"] = (
    daily["weekday_level"]
    + 5 * daily["week_idx"]
    + daily["noise"]
)
assert len(daily) == 28
assert daily["date"].is_unique
assert daily["date"].iloc[0].day_name() == "Monday"
assert daily["date"].iloc[-1].date().isoformat() == "2026-11-01"
assert int(daily["no_event_fixture"].sum()) == 2_930
assert daily.groupby("week_idx")["no_event_fixture"].sum().tolist() == [
    680, 715, 750, 785
]
~~~

Nếu dữ liệu thật không có các nhiễu đã biết, hãy bắt đầu từ `date` và `observed_requests` rồi **ước lượng baseline**, không được tái dùng `no_event_fixture` như thể hệ thống sản xuất biết “kết quả không sự kiện”.

## 32. Python: tạo lịch sự kiện và gắn vào chuỗi

~~~python
event_rows = [
    ("special_20261020", "2026-10-20", "special_day", -35),
    ("campaign_20261022", "2026-10-22", "campaign", +60),
    ("campaign_20261023", "2026-10-23", "campaign", +80),
    ("campaign_20261024", "2026-10-24", "campaign", +50),
    ("campaign_20261025", "2026-10-25", "campaign", +40),
    ("outage_20261029", "2026-10-29", "outage", -55),
]
events = pd.DataFrame(
    event_rows, columns=["event_day_id", "date_str",
                         "event_type", "planted_impact"],
)
events["date"] = pd.to_datetime(
    events["date_str"]
).dt.tz_localize(TZ)

assert events["event_day_id"].is_unique
assert events["date"].is_unique  # Riêng fixture này không trùng ngày.
assert set(events["event_type"]) == {
    "special_day", "campaign", "outage"
}
daily = daily.merge(
    events[["date", "event_type", "planted_impact"]],
    on="date", how="left", validate="one_to_one"
)
daily["event_type"] = daily["event_type"].fillna("none")
daily["planted_impact"] = daily["planted_impact"].fillna(0).astype(int)
daily["observed_requests"] = (
    daily["no_event_fixture"] + daily["planted_impact"]
)
assert len(daily) == 28
assert (daily["observed_requests"] >= 0).all()
assert int(daily["planted_impact"].sum()) == 140
assert int(daily["observed_requests"].sum()) == 3_070
~~~

**Trong dữ liệu thật không có `planted_impact`.** Event calendar chỉ chứa thông tin event và scope; **độ lớn hiệu ứng phải được suy luận** từ dữ liệu với giả định phù hợp. Trường này ở fixture chỉ giúp người học xác minh từng con số và phát hiện sai trong code.

## 33. Python: đối soát theo tuần và ngày event

~~~python
by_week = daily.groupby("week_idx", as_index=False).agg(
    baseline=("no_event_fixture", "sum"),
    delta=("planted_impact", "sum"),
    observed=("observed_requests", "sum"),
)
assert by_week["baseline"].tolist() == [680, 715, 750, 785]
assert by_week["delta"].tolist() == [0, 0, 195, -55]
assert by_week["observed"].tolist() == [680, 715, 945, 730]
assert (by_week["baseline"] + by_week["delta"]
        == by_week["observed"]).all()

by_type = daily.groupby("event_type").agg(
    days=("date", "count"),
    baseline=("no_event_fixture", "sum"),
    observed=("observed_requests", "sum"),
    planted_impact=("planted_impact", "sum"),
)
assert int(by_type.loc["campaign", "planted_impact"]) == 230
assert int(by_type.loc["special_day", "planted_impact"]) == -35
assert int(by_type.loc["outage", "planted_impact"]) == -55
assert int(by_type.loc["campaign", "baseline"]) == 405
assert int(by_type.loc["campaign", "observed"]) == 635

campaign_ratio = 230 / 405
assert np.isclose(campaign_ratio, 0.5679012345679012)
assert np.isclose(
    945 / 715 - 1, 0.3216783216783217
)
assert np.isclose(62 - 166, -104)
print(by_week)
print(by_type)
~~~

Chỉ số `campaign_ratio` ở đây được tính từ **fixture ground truth**. Nếu đổi `baseline` thành fitted forecast, hiệu số sẽ chịu sai số mô hình; cần CI/uncertainty hợp lệ và không tự gọi fitted lift là causal.

## 34. Python: tập huấn luyện không event và baseline dự báo

Ví dụ này **không sử dụng cột `no_event_fixture` để huấn luyện**. Chỉ dùng **hai tuần trước các event** (05–18/10, W1 và W2) và biến `weekday`, `week_idx`. Mô hình là hồi quy least squares đơn giản để dạy nguyên tắc **train-before-event**, không đủ mẫu để suy luận độ bất định đáng tin.

~~~python
def make_design(df):
    weekday_flags = pd.get_dummies(
        df["weekday"].astype(int),
        prefix="dow",
        dtype=float,
    )
    # Đủ 7 mức thứ, bỏ Monday làm mốc.
    for k in range(7):
        col = f"dow_{k}"
        if col not in weekday_flags.columns:
            weekday_flags[col] = 0.0
    weekday_flags = weekday_flags[
        [f"dow_{k}" for k in range(1, 7)]
    ]
    out = pd.concat([
        pd.Series(1.0, index=df.index, name="intercept"),
        df["week_idx"].astype(float).rename("week_idx"),
        weekday_flags,
    ], axis=1)
    return out

design = make_design(daily)
train_mask = daily["date"] < pd.Timestamp(
    "2026-10-19T00:00:00+07:00"
)
assert int(train_mask.sum()) == 14
assert daily.loc[train_mask, "event_type"].eq("none").all()

X_train = design.loc[train_mask].to_numpy(dtype=float)
y_train = daily.loc[
    train_mask, "observed_requests"
].to_numpy(dtype=float)
beta, *_ = np.linalg.lstsq(X_train, y_train, rcond=None)

daily["estimated_no_event"] = (
    design.to_numpy(dtype=float) @ beta
)
daily["estimated_anomaly"] = (
    daily["observed_requests"] - daily["estimated_no_event"]
)
assert np.isfinite(daily["estimated_no_event"]).all()
assert np.isclose(daily.loc[train_mask, "estimated_anomaly"].mean(), 0)
print(daily[[
    "date", "observed_requests", "event_type",
    "estimated_no_event", "estimated_anomaly"
]].tail(14))
~~~

Vì train chỉ có **14 ngày** và gồm **8 tham số** (intercept, trend, 6 weekday flags), dự báo rất **không chắc chắn**. Dùng fitted event residual để xem **điểm nào bất thường**, không báo chính xác “campaign đã gây +X” từ một fitted model thiếu đối chứng. Với dữ liệu thực cần nhiều tuần, kiểm tra residual, autocorrelation, structural break và chuẩn hóa calendar as-of.

## 35. Python: phát hiện leakage trong event calendar

Ví dụ calendar có **mốc công bố** và **mốc thực xảy ra**. Khi lập forecast tại `2026-10-18T23:00+07`, chiến dịch đã được công bố; outage 29/10 chưa xảy ra, do đó **không được** cho mô hình biết:

~~~python
forecast_origin = pd.Timestamp(
    "2026-10-18T23:00:00+07:00"
)
scheduled_events = pd.DataFrame([
    ("special_day", "2026-10-20",
     "2026-09-20T09:00:00+07:00"),
    ("campaign", "2026-10-22",
     "2026-10-10T09:00:00+07:00"),
    ("outage", "2026-10-29",
     "2026-10-29T14:00:00+07:00"),
], columns=["event_type", "effective_day", "known_at"])
scheduled_events["known_at"] = pd.to_datetime(
    scheduled_events["known_at"], utc=True
)
known_by_origin = scheduled_events.loc[
    scheduled_events["known_at"] <= forecast_origin,
    ["event_type", "effective_day"]
]

assert set(known_by_origin["event_type"]) == {
    "special_day", "campaign"
}
assert "outage" not in set(known_by_origin["event_type"])
print(known_by_origin)
~~~

Lịch thực tế nên lưu cả **`effective_start/end`**, các ngày campaign, trạng thái planned/canceled và scope, không chỉ một ngày đại diện như snippet minh họa. Nếu chiến dịch bị dời sau forecast, cần dùng **phiên bản kế hoạch tại origin**, và lưu lỗi forecast do kế hoạch không thực hiện, thay vì chỉnh quá khứ thành biết trước lịch mới.

## 36. Python: kiểm tra tính nhất quán và trực quan hóa

~~~python
# Những ràng buộc phục vụ technical readback và QA dữ liệu.
assert daily.groupby("date").size().eq(1).all()
assert int(daily["observed_requests"].sum()) == 3_070
assert int(daily["no_event_fixture"].sum()) == 2_930
assert int(daily["planted_impact"].sum()) == 140
assert daily.loc[
    daily["date"] == pd.Timestamp("2026-10-20T00:00:00+07:00"),
    "observed_requests",
].iloc[0] == 77
assert daily.loc[
    daily["date"] == pd.Timestamp("2026-10-23T00:00:00+07:00"),
    "observed_requests",
].iloc[0] == 210
assert daily.loc[
    daily["date"] == pd.Timestamp("2026-10-29T00:00:00+07:00"),
    "observed_requests",
].iloc[0] == 62

import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(12, 4))
ax.plot(
    daily["date"], daily["observed_requests"],
    marker="o", label="Accepted requests (observed)"
)
ax.plot(
    daily["date"], daily["estimated_no_event"],
    linestyle="--", label="Fitted baseline (estimated)"
)
for row in daily.loc[
    daily["event_type"] != "none"
].itertuples():
    ax.axvline(row.date, alpha=0.15)
ax.set_ylabel("Số yêu cầu gửi thành công/ngày")
ax.set_title("Sự kiện và chênh so với mức dự báo")
ax.legend()
fig.autofmt_xdate()
plt.show()
~~~

Trên biểu đồ thật, nên có **dải prediction interval** được ước lượng/bảo đảm kiểm định (nếu có), đánh dấu **khoảng hiệu lực event** thay vì chỉ từng line, tách **observed** khỏi **fitted** và chú thích mốc data quality. **Không cần vẽ counterfactual oracle** từ fixture như thể đó là giá trị có sẵn khi vận hành.

## 37. SQL: tổng hợp request theo ngày, đủ calendar

Giả sử `requests_canonical` có **một hàng/request** đã dedup, `accepted_at_utc` là `timestamptz`, `posted_at` là thời điểm dữ liệu có trong warehouse, `quality_status` xác nhận nguồn. Cần thêm bảng completeness ngoài query để biết một ngày không có row là **0 hợp lệ** hay **missing**.

~~~sql
-- PostgreSQL: 28 ngày địa phương 05/10–01/11/2026.
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-05 12:00:00+07' AS as_of
),
calendar AS (
    SELECT g::date AS local_day
    FROM generate_series(
        DATE '2026-10-05',
        DATE '2026-11-01',
        INTERVAL '1 day'
    ) AS g
),
daily_requests AS (
    SELECT
        (r.accepted_at_utc AT TIME ZONE
            'Asia/Ho_Chi_Minh')::date AS local_day,
        COUNT(DISTINCT r.request_id) AS accepted_requests
    FROM requests_canonical r
    CROSS JOIN params p
    WHERE r.accepted_at_utc >=
          TIMESTAMPTZ '2026-10-05 00:00:00+07'
      AND r.accepted_at_utc <
          TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND r.posted_at < p.as_of
      AND r.quality_status = 'PASS'
      AND r.product_scope = 'S'
    GROUP BY 1
)
SELECT
    c.local_day,
    COALESCE(d.accepted_requests, 0) AS accepted_requests
FROM calendar c
LEFT JOIN daily_requests d
    ON c.local_day = d.local_day
ORDER BY c.local_day;
~~~

`COALESCE(...,0)` **chỉ đúng** khi source từng ngày đã được xác nhận đầy đủ; nếu log server bị mất 29/10, 0 từ SQL là **missing disguised as zero**, không phải trạng thái khách hàng thật. Cần join `source_day_completeness` hoặc đánh dấu `QUALITY_HOLD` trước khi xuất báo cáo.

## 38. SQL: JOIN event flags mà không nhân observed requests

Giả sử bảng `event_day_facts` **một hàng cho mỗi `event_id × local_day × product_scope`**, kèm `event_type`, `posted_at`, `calendar_version`, có thể có **nhiều event một ngày**. Trước khi JOIN với `daily_requests`, gom event về **một hàng/ngày**:

~~~sql
-- PostgreSQL; event flags cho báo cáo hậu kiểm as-of close.
WITH calendar AS (
    SELECT g::date AS local_day
    FROM generate_series(
        DATE '2026-10-05', DATE '2026-11-01',
        INTERVAL '1 day'
    ) AS g
),
event_flags AS (
    SELECT
        e.local_day,
        MAX(CASE WHEN e.event_type = 'special_day'
                 THEN 1 ELSE 0 END) AS special_day_flag,
        MAX(CASE WHEN e.event_type = 'campaign'
                 THEN 1 ELSE 0 END) AS campaign_flag,
        MAX(CASE WHEN e.event_type = 'outage'
                 THEN 1 ELSE 0 END) AS outage_flag,
        COUNT(DISTINCT e.event_id) AS n_events
    FROM event_day_facts e
    WHERE e.local_day BETWEEN
          DATE '2026-10-05' AND DATE '2026-11-01'
      AND e.product_scope = 'S'
      AND e.posted_at <
          TIMESTAMPTZ '2026-11-05 12:00:00+07'
      AND e.calendar_version = 'event_calendar_v1'
      AND e.status = 'CONFIRMED'
    GROUP BY e.local_day
)
SELECT
    c.local_day,
    COALESCE(f.special_day_flag, 0) AS special_day_flag,
    COALESCE(f.campaign_flag, 0) AS campaign_flag,
    COALESCE(f.outage_flag, 0) AS outage_flag,
    COALESCE(f.n_events, 0) AS n_events
FROM calendar c
LEFT JOIN event_flags f
    ON c.local_day = f.local_day
ORDER BY c.local_day;
~~~

**Không JOIN trực tiếp `daily_requests` (1 row/day) với event_day_facts (N rows/day) rồi SUM requests**: khi hai events trùng một ngày, request count bị nhân 2. Kết hợp hai kết quả đã aggregate về **one row/day** rồi mới phân tích regression.

Để phục vụ **forecast as-of**, ngoài `posted_at < close` phải lọc `announced_at <= forecast_origin` và dùng **version kế hoạch tại origin**. Câu SQL ở đây chủ yếu dành cho **hậu kiểm**, không phải backtest ex-ante.

## 39. Phân loại mức tin cậy và viết báo cáo

Một báo cáo tốt nên tách ba cột:

| Loại kết luận | Có thể nói | Chưa thể nói |
| --- | --- | --- |
| **Mô tả số thực quan sát** | “W3 có 945 accepted requests; W4 có 730”. | “W3 tăng do campaign” chỉ từ hai tổng. |
| **Gắn sự kiện** | “Chiến dịch đã chạy 22–25/10, outage có log ngày 29/10”. | “100% biến động do sự kiện” khi chưa tách calendar/confounds. |
| **Baseline/anomaly estimate** | “Observed cao hơn fitted baseline trong cửa sổ campaign”. | “Fitted residual là causal uplift chắc chắn”. |
| **Ground truth fixture** | “Shock cài sẵn +230 campaign, −35 special, −55 outage”. | “Mô hình real-world sẽ biết các số ấy trước”. |
| **Thiết kế nhân quả hợp lệ** | “Ước lượng treatment-control sau các giả định đã kiểm tra, kèm CI”. | “Kết luận khi chưa xem pretrend, spillover và bias”. |

**Ví dụ báo cáo cho quản lý:**

> “Trong 28 ngày 05/10–01/11/2026, bộ dữ liệu mô phỏng ghi nhận **3.070 yêu cầu gửi thành công**. Chuỗi nền không có các biến cố trong fixture là **2.930**, chênh ròng **+140**, gồm ngày hoạt động đặc biệt **−35**, chiến dịch 22–25/10 **+230** và sự cố tiếp nhận 29/10 **−55**. Tuần 3 đạt **945**, cao hơn tuần 2 **230**, nhưng before/after này cũng bao gồm baseline tăng **35** và ngày đặc biệt giảm **35**, nên không tự là ước lượng campaign lift. Sự cố ngày 29/10 làm accepted requests tụt so mức nền giả định **117 xuống 62**, song chưa đo được nhu cầu thực sự bị mất vì lỗi tiếp nhận. Với dữ liệu thật, cần đối soát event calendar, source completeness, attempts/errors và dùng đối chứng hoặc thiết kế thống kê phù hợp trước khi kết luận về incrementality. Đề nghị lưu calendar as-of, backtest mô hình weekday/trend và đo guardrails về SLA, conversion và net contribution.”

### 39.1. Khuyến nghị tùy mục tiêu

- **Forecast staffing:** cho mô hình biết ngày lễ đã công bố và campaign planned, dùng dải demand và buffer; không dùng outage actual tương lai.
- **Campaign ROI:** ưu tiên randomized holdout/geo test, đo incremental qualified requests và giá trị sau chi phí.
- **Incident review:** so accepted vs attempts vs error rates, loss/recovery theo giờ, không nhân requests thiếu với AOV để gọi doanh thu mất.
- **Data quality:** versioned event calendar, daily completeness, dedup và các cảnh báo bất thường để tránh “giải thích” một lỗi tracking thành xu hướng.

## 40. Các sai lầm thường gặp

1. **Gán cả tăng trưởng tuần 3 là chiến dịch**, bỏ weekday và trend.
2. **Dùng before/after W3−W2 = +230 đúng trùng shock campaign rồi tưởng phương pháp đúng**, dù chỉ là sự bù trừ +35 trend và −35 ngày đặc biệt.
3. **Gọi 20/10 là ngày nghỉ lễ pháp định** khi fixture chỉ mô tả ngày hoạt động đặc biệt nội bộ.
4. **Coi outage −55 accepted requests là giảm nhu cầu thật −55**, không xem attempts/errors.
5. **So thứ Năm 22/10 với 29/10** rồi gán toàn bộ −104 cho outage.
6. **Không chuẩn timezone trước group by date**, đặt event vào sai ngày.
7. **JOIN daily metrics với nhiều event rows**, nhân tổng requests.
8. **Xem days missing do ETL là zero requests**, tạo dip giả.
9. **Không phân biệt ngày công bố và ngày xảy ra**, để forecast biết outage tương lai.
10. **Dùng actual campaign spend đã biết sau chiến dịch làm feature tại origin trước chiến dịch**, gây leakage.
11. **Coi label event là causal cause**, khi chiến dịch được chọn đúng thời điểm nhu cầu vốn cao.
12. **Không đo pre/post lags**, bỏ pull-forward và substitution.
13. **Dùng một campaign để ước lượng event study đủ hệ số lead/lag**, quá ít support.
14. **Gán lead −2 là anticipation**, bỏ ngày đặc biệt 20/10.
15. **Gán lag +7 là campaign damage**, bỏ outage 29/10.
16. **Gắn cùng event flag cho mọi vùng/kênh**, dù chỉ vài thị trường chịu tác động.
17. **Giữ các biến holiday và campaign trùng nhau tuyệt đối rồi đọc hai hệ số riêng**, quên collinearity.
18. **Dùng dải kịch bản ±10% làm 95% confidence interval**, không có mô hình độ bất định.
19. **Fit trên đủ 28 ngày rồi đánh giá forecast trên chính 28 ngày**, báo sai accuracy.
20. **Random shuffle ngày vào train/test**, làm seasonality/trend leakage.
21. **Lấy accepted requests tăng nhân AOV rồi gọi incremental revenue**, bỏ eligibility, payment, completion và chi phí.
22. **Chỉ đo lượt gửi thành công khi outage làm khách không thể submit**, bỏ latent demand.
23. **Dùng cùng đơn vị request count, tỷ lệ conversion và doanh thu trong một trục** mà không nói rõ.
24. **Coi ngày lễ chính thức năm trước giữ nguyên ngày dương trong năm sau**, sai với lịch thay đổi/nghỉ bù.
25. **Không lưu event calendar version, source và as-of**, khiến kết quả hậu kiểm không tái lập.

## 41. Bài tập vận dụng

**Bài 1–16** dùng đúng fixture **28 ngày 05/10–01/11/2026**, baseline được cài **2.930**, observed **3.070**, special day **−35**, campaign **+230**, outage **−55**. **Bài 17–20** là tình huống độc lập hoặc yêu cầu thiết kế, không cộng số của tình huống khác vào 28 ngày. Viết rõ **tử số/mẫu số, ngày, thời điểm biết thông tin và giới hạn kết luận**.

1. Phân biệt **trend**, **weekly seasonality**, **ngày đặc biệt**, **campaign** và **outage**. Chỉ từ một spike có biết nguyên nhân không?
2. Nêu grain, kỳ quan sát, timezone, metric và `as_of` của fixture.
3. Tính tổng weekday baseline trong một tuần từ 100/105/110/100/115/80/70.
4. Tính baseline không sự kiện của W2, W3, W4 khi mức trend +5 requests/ngày mỗi tuần và nhiễu tuần có tổng 0.
5. Tính tổng no-event baseline 28 ngày và tổng delta sự kiện; đối soát observed.
6. Tính observed W3 từ baseline W3, special day và campaign, và observed W4 từ baseline W4/outage.
7. Tính before/after W3−W2 cả tuyệt đối và tương đối. Vì sao không tự là causal campaign lift?
8. Tại 20/10, tính observed, chênh tuyệt đối và phần trăm so no-event baseline. Đó có phải con số thực của ngày nghỉ lễ Việt Nam không?
9. Tính tổng no-event, observed và planted delta của bốn ngày campaign.
10. Tính tỷ lệ delta campaign so với counterfactual của cửa sổ 22–25/10.
11. So thứ Năm 29/10 với 22/10: tính chênh −104 và phân rã baseline trend, campaign, outage.
12. Tại 29/10, mức observed thấp hơn no-event bao nhiêu và bao nhiêu phần trăm? Vì sao không được gọi lượng nhu cầu thật mất?
13. Trong event-time tính từ 22/10, các lead −2 và lag +7 trùng sự kiện nào khác? Vì sao không gán cho campaign?
14. Nếu `holiday_flag` luôn bằng `campaign_flag` trong train, có ước lượng riêng hai hệ số được không? Cần xử lý gì?
15. Nếu forecast thực hiện **18/10**, feature sự kiện nào trong fixture có thể được dùng: special day planned, campaign planned, outage 29/10 actual?
16. Nêu ba dấu hiệu của **data-quality anomaly** có thể làm accepted requests tụt nhưng không chứng minh demand thật tụt.
17. **Tình huống độc lập:** treatment pre=200, post=260; control pre=160, post=180. Tính DiD và nêu giả định quan trọng.
18. **Tình huống độc lập:** một ngày có chiến dịch và outage đồng thời, event table có 2 rows/date, daily metric có 100 requests. JOIN trực tiếp rồi SUM sẽ sai như thế nào? Thiết kế JOIN đúng.
19. Đề xuất **tối thiểu sáu QA checks** cho event-calendar time-series pipeline, gồm timezone, date completeness, as-of leakage, event overlap và request dedup.
20. Viết báo cáo 5–7 câu cho quản lý: kết quả 28 ngày, diễn giải chênh W3/W2, outage caveat, cách kiểm định hiệu quả campaign và guardrails.

### Tự đối chiếu

1. **Trend** là thay đổi nền kéo dài, **weekly seasonality** là nhịp lặp theo thứ, **special/holiday** là biến cố lịch, **campaign** là can thiệp có kế hoạch, **outage** là gián đoạn không mong muốn. Spike đơn lẻ **không tự chứng minh** nguyên nhân.
2. Một ngày địa phương × sản phẩm S/market cố định; **accepted requests/day** sau dedup; kỳ `[05/10/2026,02/11/2026)` theo **Asia/Ho_Chi_Minh**; `as_of = 05/11/2026 12:00+07`.
3. \(100+105+110+100+115+80+70=\boxed{680}\) requests/tuần.
4. W2 \(680+7\times5=\boxed{715}\); W3 \(680+7\times10=\boxed{750}\); W4 \(680+7\times15=\boxed{785}\).
5. Baseline \(680+715+750+785=\boxed{2.930}\). Delta \(−35+60+80+50+40−55=\boxed{+140}\). Observed \(\boxed{3.070}\).
6. W3 \(750−35+230=\boxed{945}\). W4 \(785−55=\boxed{730}\).
7. \(945−715=\boxed{+230}\) và \(230/715\approx\boxed{32,17\%}\). Nhưng \(+230=\text{trend }+35+\text{special }−35+\text{campaign }+230\), nên bằng planted campaign effect **do trùng số, không chứng minh nhân quả**.
8. No-event 112, observed \(112−35=\boxed{77}\). Delta \(\boxed{−35}\); tỷ lệ \(−35/112=\boxed{−31,25\%}\). **Không**, đây là **ngày hoạt động đặc biệt nội bộ của fixture**, không phát biểu về nghỉ lễ pháp định hay hiệu ứng thực.
9. Baseline \(106+130+89+80=\boxed{405}\); observed \(166+210+139+120=\boxed{635}\); planted delta \(635−405=\boxed{230}\).
10. \(230/405\approx\boxed{56,79\%}\) so synthetic no-event window. **Không** gọi tỷ lệ này là causal ROI trong dữ liệu thật.
11. \(62−166=\boxed{−104}\). Phân rã: \(117−106=\boxed{+11}\) baseline + campaign ngày 22 **−60** khi bỏ ngày đó + outage ngày 29 **−55** ⇒ \(11−60−55=\boxed{−104}\).
12. \(62−117=\boxed{−55}\); tỷ lệ \(−55/117\approx\boxed{−47,01\%}\). Vì metric là **successful submissions**, outage có thể chặn việc ghi nhận dù khách còn nhu cầu; kiểm tra attempts, errors, retries.
13. Lead **−2 = 20/10**, trùng ngày đặc biệt; lag **+7 = 29/10**, trùng outage. Không gán chênh ở hai ngày cho anticipation/long-run effect campaign khi chưa kiểm soát các event khác.
14. **Không**: hai cột giống nhau gây rank deficiency/collinearity; chỉ tổng hệ số có thể nhận dạng. Cần thêm variation không chồng lấn, thay đổi thiết kế hoặc gộp event thành combined treatment, báo giới hạn.
15. Ngày đặc biệt và campaign **được biết/planned từ trước**, có thể dùng ở trạng thái kế hoạch đúng version. Outage 29/10 **chưa xảy ra**, không được cho vào forecast 18/10 như actual fact; chỉ có thể đưa thành kịch bản rủi ro.
16. Ví dụ: log warehouse nạp trễ/mất, thay tracking SDK/server, timezone sai, retry bị dedup quá mạnh, API tiếp nhận lỗi dù attempts vẫn cao, nguồn complete flag thiếu. Phải cross-check raw attempts/error rates/availability.
17. \((260−200)−(180−160)=60−20=\boxed{+40\text{ requests/ngày}}\). Cần **parallel trends** nếu không treatment, không spillover và không biến động khác phân biệt hai nhóm, cùng metric/maturity.
18. JOIN ra **hai dòng mỗi dòng 100**; `SUM` thành **200** dù ngày chỉ có 100 request. Gộp event flags một row/day hoặc `MAX/COUNT DISTINCT event_id` tại grain ngày, rồi JOIN daily metrics one-to-one.
19. Ví dụ: **(a)** request_id dedup chuẩn; **(b)** UTC→timezone local trước lấy ngày; **(c)** calendar đủ 28 ngày và source completeness; **(d)** event start/end nửa mở + ngày nghỉ bù/calendar version; **(e)** event scope product/market; **(f)** gộp event flags trước JOIN; **(g)** planned_at/announced_at tại forecast origin, không dùng actual outage tương lai; **(h)** phân biệt accepted và attempts; **(i)** kiểm tra holiday/campaign trùng tuyệt đối; **(j)** event source và owner; **(k)** backtesting time-ordered; **(l)** residual anomalies, autocorrelation và missingness.
20. Ví dụ: “Trong 28 ngày giả định, sản phẩm S có **3.070 yêu cầu gửi thành công**; baseline dựng sẵn không event là **2.930**, chênh ròng **+140**. Event calendar ghi ngày đặc biệt **−35**, chiến dịch 22–25/10 **+230** và outage 29/10 **−55** theo tham số fixture. W3 tăng từ **715 lên 945** so W2, đúng +230, nhưng mức tăng tuần còn trộn **trend +35** và special day **−35**, nên before/after này **không chứng minh** chiến dịch gây tăng. Outage làm accepted submissions ngày 29/10 còn **62 so baseline 117**, nhưng chưa thể suy nhu cầu khách mất 55 nếu không có attempts/errors. Đối với dữ liệu thật, cần forecast weekday/trend với event calendar version, đối chứng phù hợp cho campaign và backtest đúng as-of. Guardrails gồm data completeness, request quality, completion/SLA, conversion và net contribution trước khi quyết định ngân sách hay công suất.”

## Ghi nhớ

**Ngày lễ, chiến dịch và biến cố có thể khiến chuỗi dao động mạnh nhưng không đồng nghĩa trend đổi.** Hãy khóa **metric, grain, timezone, snapshot as-of**, lập **event calendar có scope/ngày công bố/ngày hiệu lực/nguồn**, rồi phân biệt **weekday + trend + noise** với các tín hiệu quanh sự kiện. Trong fixture 28 ngày, **baseline 2.930** và **observed 3.070** chênh **+140**, gồm **special day −35**, **campaign +230**, **outage −55**. Trùng hợp **W3−W2=+230** không xác nhận hiệu ứng campaign, vì còn **trend +35 và special day −35**; tương tự **29/10 so 22/10 = −104** không phải shock outage **−55**. Với dữ liệu thật, **counterfactual không quan sát trực tiếp**: residual so forecast là gợi ý điều tra, không tự là causal lift. Đừng nhầm **outage làm request không gửi được** với khách hết nhu cầu, đừng để forecast dùng **sự cố tương lai**, và luôn kiểm tra **event overlap, lead/lag, đối chứng, completeness, SQL join grain, backtesting** trước khi khuyến nghị triển khai chiến dịch hay phân bổ năng lực.
