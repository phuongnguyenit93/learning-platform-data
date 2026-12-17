# Phân biệt giá trị thiếu, ngày không hoạt động và số không thực

Một báo cáo cho biết nền tảng cho thuê không có yêu cầu đặt tài sản vào ngày 02/11. Cùng biểu đồ, ngày 04/11 cũng không có bản ghi yêu cầu. Hai ngày nhìn giống nhau nếu chỉ xem bảng sự kiện, nhưng mang ý nghĩa hoàn toàn khác: ngày 02/11 **hệ thống ghi nhận đầy đủ và thực sự không có yêu cầu**; ngày 04/11 **pipeline sự kiện chưa hoàn chỉnh nên không biết có bao nhiêu yêu cầu**. Nếu cả hai đều được điền thành số 0, báo cáo sẽ tạo ra một mức sụt giảm hoạt động **không có bằng chứng**. Còn ngày 03/11, thị trường trong ví dụ **đóng theo lịch**, nên không có cơ hội phát sinh yêu cầu trong phạm vi đo; đây là **ngày không đủ điều kiện hoạt động**, không được lén trộn vào mẫu số “ngày vận hành”.

Cốt lõi của bài không phải chọn một hàm `fillna(0)` cho nhanh, mà là trả lời:

> **Với ngày, địa bàn và chỉ số đang xét, liệu số 0 đã được chứng minh là sự kiện không xảy ra, hay ta chỉ chưa quan sát được dữ liệu, hoặc hoạt động đó không áp dụng vào ngày ấy?**

Bài **“Phân biệt giá trị thiếu, ngày không hoạt động và số không thực”** thuộc chương **Phân tích chuỗi thời gian** của module **DATA_ANALYTICS**. Module hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài xây một **hợp đồng đo lường theo lịch**, phân loại trạng thái quan sát, phân tích ví dụ thị trường cho thuê 14 ngày, chỉ ra ảnh hưởng tới thống kê và dự báo, rồi thực hành bằng **SQL, Python và R** với bài tập tự đối chiếu.

*Toàn bộ số liệu, lịch mở/đóng, trạng thái pipeline và ngày giờ bên dưới là **tình huống giả định phục vụ học tập**; không phải dữ liệu sản phẩm hoặc công ty thực. Các bộ ví dụ độc lập được đánh dấu, không được cộng dữ liệu của chúng vào nhau.*

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **ngày thiếu bản ghi**, **số không thực đã xác minh**, **ngày đóng/không đủ điều kiện hoạt động**, **dữ liệu chưa trưởng thành** và **bản ghi quan sát dương**.
2. Phân biệt hai nghĩa của “ngày không hoạt động”: **đơn vị vẫn mở nhưng không có sự kiện** và **đơn vị không được phép/không thể hoạt động**.
3. Nêu tại sao **không có row** trong event table **không đủ** để kết luận số 0.
4. Thiết kế **time spine/calendar**, bảng khả dụng dịch vụ và bảng **data completeness** độc lập với sự kiện kinh doanh.
5. Viết metric contract với **timezone, grain, cửa sổ sự kiện, điều kiện đủ, as-of và quy tắc xác minh zero**.
6. Tính coverage, tổng đã biết, bình quân theo ngày quan sát hợp lệ, tỷ lệ ngày zero và **khoảng giá trị khả dĩ** khi còn ngày missing.
7. Chọn mẫu số đúng cho **ngày lịch, ngày đủ điều kiện, ngày có dữ liệu và ngày có hoạt động**.
8. Giải thích vì sao không tự nội suy/forward-fill hoặc thay NA bằng 0 khi phân tích xu hướng, seasonality, moving average và forecasting.
9. Chỉ ra sai lệch do **missing không ngẫu nhiên**, sự cố ghi nhận, late-arriving events, lịch đóng theo mùa và cấu trúc phụ thuộc theo thời gian.
10. Phân biệt **flow metrics** như requests/orders với **stock metrics** như inventory hoặc MRR khi xác định zero/missing.
11. Dùng **PostgreSQL, Python pandas và R base** để dựng chuỗi ngày đầy đủ, phân loại status và đối soát số học.
12. Viết khuyến nghị có nêu rõ phần **đã biết, chưa biết, không áp dụng và cần xác minh**.

## 1. Ba trạng thái dễ bị trộn — nhưng không được coi là một

### 1.1. Giá trị thiếu (missing value)

**Missing** nghĩa là **đại lượng có ý nghĩa để đo, nhưng chưa có giá trị quan sát đáng tin** trong phạm vi phân tích. Ví dụ:
- Ngày 04/11, thị trường hoạt động nhưng partition event log không nạp xong.
- Ứng dụng gửi events nhưng collector gặp sự cố.
- Bảng giao dịch cuối kỳ chưa được đối soát refunds.
- Một nguồn dữ liệu không có key cần nối hoặc chưa cập nhật.
- Bản ghi có value `NULL`, nhưng không có nguồn nào xác nhận ngày ấy thật sự 0.

Missing là **“không biết”**, không phải “bằng 0”.

Một dữ liệu hoàn toàn không có row và một row có `NULL` đều **có thể** là missing; nhưng đôi khi absence trong một event log đầy đủ là bằng chứng không xảy ra sự kiện. Muốn quyết định phải đọc **ngữ nghĩa nguồn và chứng nhận completeness**, không chỉ nhìn SQL null.

### 1.2. Số không thực (verified true zero)

**True zero** nghĩa là **đại lượng áp dụng và hệ thống đã quan sát đủ để xác nhận giá trị bằng 0**. Ví dụ:
- Ngày 02/11, thị trường mở, collector chạy đầy đủ, không có qualified rental requests.
- Một tài sản vẫn được đăng và tracking hiển thị đầy đủ nhưng nhận 0 tin nhắn hợp lệ.
- Doanh nghiệp chốt ngày và xác nhận không có giao dịch hoàn tất hợp lệ.
- Một số lượng hàng tồn kho thực sự bằng 0 sau một snapshot kiểm kê đáng tin.

Số 0 **có ý nghĩa nghiệp vụ**, phải được **giữ trong dữ liệu** để không làm bình quân cao giả. Xóa những ngày zero cũng sai như biến missing thành zero.

### 1.3. Ngày không hoạt động hoặc không đủ điều kiện (structural not applicable)

Một ngày có thể **không thuộc tập các ngày mà chỉ số được định nghĩa**:
- Điểm dịch vụ đóng theo lịch.
- Một thị trường chưa ra mắt.
- Sản phẩm đã ngừng cung cấp ở địa bàn ấy.
- Gói thuê bao chưa có hiệu lực; không có exposure đối với câu hỏi churn/usage đang xét.
- Listing tạm ngừng nhận yêu cầu theo chính sách vận hành.

Với câu hỏi **“số yêu cầu trên mỗi ngày thị trường mở”**, ngày thị trường đóng là **N/A** và **không vào mẫu số**, dù theo nghĩa khác có thể xem số giao dịch thực xảy ra ngày ấy là 0.

**N/A không phải missing vì pipeline**, cũng không phải một quan sát bằng 0 trong tập ngày vận hành.

### 1.4. Chưa đến hạn chốt dữ liệu (pending/unmatured)

Ngày 14/11 vừa kết thúc, hệ thống chỉ chốt completed rentals sau 7 ngày để xử lý refund. Vào 15/11, không thấy số completed finalized của ngày 14/11 **chưa đồng nghĩa thiếu pipeline** và càng chưa thể kết luận 0: **cửa sổ chưa trưởng thành**.

Cần trạng thái `PENDING` hoặc `NOT_MATURE` riêng. Khi qua cutoff:
- Có thể xác minh `COMPLETE` rồi tính 0/dương.
- Có thể xác nhận `INCOMPLETE` nếu sự cố tồn tại.
- Không tự thay pending bằng 0 vì dashboard yêu cầu đủ ngày.

### 1.5. Có quan sát dương (observed positive)

Ngày có sự kiện hợp lệ và nguồn đầy đủ được đo **đúng số lượng**. Ví dụ 12 requests có thể là giá trị dương tin cậy **nếu source đã đủ**. Nếu collector chỉ nhận 12 trong số events chưa biết vì một shard lỗi, **12 chỉ là lower bound**, không phải complete observed count; trạng thái ngày ấy vẫn cần ghi **PARTIAL/UNKNOWN** để tránh báo tổng hoàn chỉnh.

## 2. “Không hoạt động” có ít nhất hai nghĩa cần phân biệt

| Tình huống | Dịch vụ đủ điều kiện hoạt động? | Dữ liệu đầy đủ? | Không có event row | Diễn giải cho *qualified requests/ngày mở* |
| --- | --- | --- | --- | --- |
| Mở, khách không tạo request | **Có** | **Có** | Có thể | **True zero = 0** |
| Mở, event pipeline lỗi | **Có** | **Không** | Có thể | **Missing/unknown** |
| Đóng theo lịch | **Không** | Lịch đóng được xác minh | Có thể | **N/A, không tính ngày mở** |
| Chưa mở thị trường | **Không** | Lifecycle được xác minh | Có thể | **N/A trước launch** |
| Mở, collector đầy đủ, 7 events | **Có** | **Có** | Không | **Observed 7** |
| Mở, ngày chưa qua kỳ chốt | **Có** | **Chưa biết** | Có thể | **Pending** |

Một dashboard có thể dán nhãn “inactive day” cho ngày **không có event**. Nhưng trong phân tích, cần phân biệt:
- **Inactive despite opportunity:** Có cơ hội hoạt động, quan sát đầy đủ, **0 sự kiện** → **verified zero**.
- **Not eligible to be active:** Không thuộc phạm vi/không có cơ hội hoạt động → **structural N/A**.

Nếu gộp cả hai làm “ngày không hoạt động”, tính conversion, rate và xu hướng sẽ sai mẫu số.

### 2.1. Với một số chỉ số, ngày đóng có thể là 0 hợp lệ

Ví dụ câu hỏi **“Tổng số bookings trên tất cả 14 ngày lịch”**: nếu thị trường thật sự đóng, không có giao dịch ngoài hệ thống và accounting xác nhận không có booking, ta **có thể** gán 0 vào daily-booking calendar total cho ngày đóng, vì outcome “booking trên mọi ngày lịch” vẫn xác định.

Nhưng câu hỏi **“Requests trung bình trên mỗi ngày thị trường nhận đặt thuê”** không được tính ngày đóng vào mẫu số. Có nghĩa rằng **cùng một ngày có thể được biểu diễn 0 trong metric toàn lịch và N/A trong metric theo ngày đủ điều kiện**, miễn contract nêu rõ. Không có một quy tắc `fillna` áp dụng cho mọi metric.

### 2.2. Không kết luận số 0 từ lịch đóng nếu còn kênh khác

Nếu storefront đóng nhưng khách vẫn đặt qua app/API, hoặc một thị trường không có nhân viên trực nhưng self-service vẫn mở, ngày “đóng cửa văn phòng” **không chứng minh** qualified requests bằng 0. Phải định nghĩa **đơn vị dịch vụ và kênh đo**, không chỉ dùng một cờ holiday từ lịch chung.

### 2.3. Ví dụ về inventory

- Listing vẫn active và inventory=0 sau sync đầy đủ: **true zero inventory**.
- Listing đã delist, không còn thuộc tập active-listing occupancy: **N/A**.
- Inventory API timeout: **unknown**, không mặc định hết hàng.
- Listing có 0 giao dịch nhưng vẫn còn inventory: activity zero **khác stock zero**.

Bài học: **eligibility và measurement completeness là hai chiều riêng** trước khi nói về zero.

## 3. Metric contract trước khi dựng time series

Ví dụ chính sử dụng metric **“số qualified rental requests được tạo theo ngày vận hành của một thị trường”**. Đơn vị dữ liệu là một **thị trường × ngày địa phương**, không phải số bookings, số users hoặc GMV.

| Trường | Định nghĩa áp dụng |
| --- | --- |
| **Metric** | Qualified rental requests/day theo `request_created_at` |
| **Đơn vị đếm** | Unique canonical `request_id` thỏa tiêu chí qualified |
| **Đơn vị báo cáo** | Một thị trường giả định × **ngày địa phương** |
| **Timezone** | `Asia/Ho_Chi_Minh` (UTC+07:00 trong khoảng ví dụ) |
| **Khoảng phân tích** | Từ **01/11/2026** đến hết **14/11/2026**, 14 ngày |
| **Mốc truy vấn dữ liệu** | `data_as_of = 20/11/2026 00:00 +07:00` |
| **Eligible operating days** | Market-open calendar đã QA, không dựa vào sự hiện diện của requests |
| **Closed/structural N/A** | Ngày thị trường không nhận yêu cầu theo chính sách, được xác minh |
| **Complete-day criterion** | Mọi source partition/shard, collector health và ingestion watermark đã đầy đủ cho cửa sổ sự kiện |
| **Pending criterion** | Date chưa qua lateness/finality cutoff tương ứng outcome |
| **Zero criterion** | Ngày eligible, mature và complete, đếm canonical qualified requests =0 |
| **Positive criterion** | Ngày eligible, mature và complete, đếm canonical qualified requests >0 |
| **Unknown criterion** | Ngày eligible nhưng source chưa hoàn chỉnh/lỗi; không xem absence là 0 |
| **Metric exclusions** | Bot/test, rejected invalid requests, duplicates, events ngoài cửa sổ, ID không hợp lệ |
| **Nguồn tin cậy** | Service calendar độc lập, event log canonical, pipeline-health watermark và source QA |
| **Owner/version** | Metric owner và query/source version phải ghi trước khi báo thực tế |

Cần có **cửa sổ nửa mở**:

\[
[t_0,t_1)
=
[\text{01/11 00:00 địa phương},\text{15/11 00:00 địa phương}).
\]

Nửa mở tránh đếm trùng request ở đúng 00:00 ngày kế tiếp. Sự kiện nguồn nên được lưu bằng UTC rồi chuyển sang timezone báo cáo **trước khi lấy date**; tránh cắt ngày bằng UTC rồi gắn nhãn Việt Nam sai.

### 3.1. Chốt grain cho metric

Một request có thể có:
- `request_id`.
- `user_id`.
- `listing_id`.
- `market_id`.
- `request_created_at_utc`.
- `ingested_at_utc`.
- `status`.
- `is_test` hoặc `is_bot`.
- `event_version`.

Count unique `request_id` chứ không count raw webhook retries. Không dùng `COUNT(DISTINCT user_id)` nếu metric đang yêu cầu số **requests**; một người có thể tạo nhiều yêu cầu. Nếu chuyển sang **daily active requesters**, phải đổi metric contract và grain người.

### 3.2. Độ trễ ghi nhận khác ngày không có hoạt động

Một event có `request_created_at` ngày 09/11 nhưng `ingested_at` ngày 11/11:
- Theo **event date**, request thuộc **09/11**.
- Theo **ingestion date**, hệ thống mới nhận vào **11/11**.
- Nếu báo activity theo ingestion date, chuỗi có thể tạo false zero ở ngày 09 rồi spike ngày 11.

Sửa bằng event-time attribution, watermark và chính sách late-arrival/restate; không sửa bằng forward-fill.

### 3.3. Ngày địa phương và DST

Trong khoảng ví dụ, `Asia/Ho_Chi_Minh` không có đổi giờ DST; nhưng các thị trường ở quốc gia khác có thể có ngày 23 hoặc 25 giờ khi chuyển DST. Với count per calendar day, ngày vẫn là một bucket ngày địa phương; với **requests/hour exposed** cần tính số giờ thực có cơ hội và dữ liệu đầy đủ, không mặc định mọi ngày luôn 24 giờ.

## 4. Bộ dữ liệu chính: 14 ngày với đủ bốn loại trạng thái

Trong bảng này:
- **Market open** được xác nhận từ lịch vận hành, không suy từ event count.
- **Pipeline complete** được xác nhận từ bảng health độc lập.
- Dấu **“—”** trong cột raw nghĩa là *không có dòng ngày trong bảng aggregate event*, **không tự có nghĩa số 0**.
- `request_count` cuối cùng chỉ được ghi số khi **market mở và nguồn complete**.
- Hai ngày đóng được xem **N/A cho metric trên ngày vận hành**.

| Ngày 2026 | Market open? | Trạng thái pipeline | Raw event aggregate | Phân loại cuối | Qualified requests tin cậy |
| --- | --- | --- | ---: | --- | ---: |
| **01/11** | Có | Complete | **12** | Observed positive | **12** |
| **02/11** | Có | Complete | **—** | **Verified zero** | **0** |
| **03/11** | **Không** | Calendar-closed | **—** | **Structural N/A** | **N/A** |
| **04/11** | Có | **Incomplete** | **—** | **Unknown/missing** | **NA** |
| **05/11** | Có | Complete | **10** | Observed positive | **10** |
| **06/11** | Có | Complete | **—** | **Verified zero** | **0** |
| **07/11** | Có | Complete | **8** | Observed positive | **8** |
| **08/11** | Có | Complete | **14** | Observed positive | **14** |
| **09/11** | Có | **Incomplete** | **—** | **Unknown/missing** | **NA** |
| **10/11** | **Không** | Calendar-closed | **—** | **Structural N/A** | **N/A** |
| **11/11** | Có | Complete | **9** | Observed positive | **9** |
| **12/11** | Có | Complete | **6** | Observed positive | **6** |
| **13/11** | Có | Complete | **—** | **Verified zero** | **0** |
| **14/11** | Có | Complete | **11** | Observed positive | **11** |

*Lưu ý: Lịch đóng 03/11 và 10/11 chỉ là giả định về thị trường của case, không đại diện ngày lễ hoặc giờ mở của một doanh nghiệp có thật.*

### 4.1. Đếm trạng thái

Có **14 ngày lịch**:

\[
N_{calendar}=14.
\]

- **2 ngày không vận hành/N/A:** 03/11, 10/11.
- **12 ngày vận hành đủ điều kiện:** \(14-2=12\).
- **2 ngày missing/incomplete:** 04/11, 09/11.
- **10 ngày vận hành quan sát đủ:** \(12-2=10\).
- **3 ngày true zero:** 02/11, 06/11, 13/11.
- **7 ngày observed positive:** 01, 05, 07, 08, 11, 12, 14/11.

Kiểm tra đếm:

\[
14=2_{\mathrm{N/A}}+2_{\mathrm{unknown}}+
3_{\mathrm{zero}}+7_{\mathrm{positive}}.
\]

### 4.2. Tổng requests đã quan sát hoàn chỉnh

\[
S_{observed}
=12+10+8+14+9+6+11
=\boxed{70\text{ qualified requests}}.
\]

Các ngày complete có zero đóng góp 0 thật. **Không thể gọi 70 là tổng đúng của cả 12 ngày vận hành**, vì 04/11 và 09/11 chưa biết có bao nhiêu events. Nó chỉ là **tổng trên 10 ngày complete** và **giới hạn dưới của tổng 12 ngày** nếu count không âm và không có vấn đề sự kiện bị gán nhầm ngày.

### 4.3. Nguồn health cần độc lập với activity

Nếu chỉ đọc events:
- 02, 03, 04, 06, 09, 10, 13 đều có thể không có row.
- Không thể phân biệt **3 verified zero**, **2 calendar-closed** và **2 unknown**.
- Dựa vào “có event mới coi pipeline khỏe” sẽ tạo vòng lập luận: ngày zero thật bị gọi outage, ngày outage lại bị gọi zero.

Cần **heartbeat, ingestion watermark, source manifest hoặc kiểm đếm completeness độc lập**. Event volume có thể là **tín hiệu cảnh báo bất thường**, nhưng không đủ làm chứng nhận complete/zero một mình.

## 5. Tính coverage, bình quân và tỷ lệ zero đúng mẫu số

### 5.1. Data coverage trên những ngày đáng lẽ quan sát được

\[
DataCoverage
=
\frac{N_{complete\ operating}}{N_{eligible\ operating}}
=
\frac{10}{12}
=\boxed{83{,}33\%}.
\]

Đây là **coverage trên ngày đủ điều kiện hoạt động**, không phải \(10/14=71,43\%\) nếu mục tiêu là completeness của dịch vụ trong những ngày mở. Hai ngày đóng không phải lỗi pipeline cần tính vào mẫu số completeness ấy.

### 5.2. Bình quân theo ngày đã quan sát đủ

\[
\overline{Requests}_{observed\ open}
=
\frac{70}{10}
=\boxed{7\text{ requests/complete operating day}}.
\]

Đây là **bình quân mô tả trên 10 ngày complete**, không tự là bình quân thật của cả 12 ngày open. Nếu missing xảy ra ngẫu nhiên và các ngày quan sát đại diện, 7 có thể được cân nhắc như estimate; nhưng **assumption đó chưa được chứng minh**.

### 5.3. Nếu sai lầm gán hai ngày missing thành 0

\[
\overline{Requests}_{zero\ filled,\ open}
=
\frac{70}{12}
\approx\boxed{5{,}83}.
\]

Tỷ lệ thấp hơn 7 không chứng minh nhu cầu giảm; nó đến từ việc giả định **hai unknown là true zero**. Khi dữ liệu thiếu vì collector lỗi, không có bằng chứng cho phép suy zero.

### 5.4. Nếu tính cả 14 ngày lịch

\[
\frac{70}{14}=\boxed{5\text{ requests/calendar day}}.
\]

Phép chia này mô tả một chỉ số **khác** với requests per operating day, đồng thời **vẫn thiếu 2 ngày open**. Nó không thể cứu lỗi missing bằng cách đổi mẫu số. Nếu metric thực sự là volume trên mọi ngày lịch và hai ngày đóng là zero đã xác minh, ta vẫn phải giải quyết missing ở 04 và 09 trước khi tuyên bố tổng/average đầy đủ.

### 5.5. Tỷ lệ true zero trong 10 ngày complete

\[
ObservedZeroDayRate
=
\frac{3}{10}
=\boxed{30\%}.
\]

Đây là tỷ lệ **trong ngày operating có dữ liệu đầy đủ**. Không nói “30% của mọi ngày vận hành thật sự không có hoạt động” vì trạng thái hai ngày missing chưa biết.

### 5.6. Khoảng có thể của tỷ lệ ngày zero trên cả 12 ngày mở

Nếu 04 và 09 có thể là zero hoặc positive:

\[
N_{true\ zero,\ open}\in[3,5].
\]

\[
ZeroDayRate_{all\ open}
\in
\left[\frac{3}{12},\frac{5}{12}\right]
=
\boxed{[25\%;41{,}67\%]}.
\]

Tương tự, số ngày có positive activity trong 12 ngày open:

\[
N_{positive,\ open}\in[7,9],
\]

\[
ActiveDayRate_{all\ open}
\in
\left[\frac{7}{12},\frac{9}{12}\right]
=\boxed{[58{,}33\%;75\%]}.
\]

Đây là **giới hạn logic**, không phải confidence interval lấy mẫu. Chúng xuất phát từ **hai ngày chưa biết**, chưa dùng mô hình xác suất.

### 5.7. Có thể biết chính xác tổng 12 ngày không?

Nếu chỉ biết hai unknown có event count **không âm**:

\[
TotalRequests_{12\ open}\ge70.
\]

Không có **upper bound hữu hạn** nếu chưa có giới hạn operational đáng tin về số requests/ngày. Nếu Operations xác nhận trên mỗi ngày missing **không thể vượt 20 qualified requests** theo một nguồn kiểm toán độc lập, ta có sensitivity:

\[
Total_{12\ open}\in[70,70+2(20)]
=\boxed{[70;110]}.
\]

\[
Mean_{12\ open}\in
\left[\frac{70}{12},\frac{110}{12}\right]
\approx\boxed{[5{,}83;9{,}17]}.
\]

Giới hạn **20/ngày là điều kiện giả định**, không tự rút ra từ 12 ngày hoạt động khác. Không trình bày \([5,83;9,17]\) như khoảng chắc chắn nếu cap không có căn cứ. Nếu partial log ở ngày incomplete đã quan sát 4 events tin cậy, lower bound nên tính ít nhất 4 chứ không phải 0; nhưng **chưa thể gọi 4 là final count**.

## 6. Quy tắc phân loại trước khi tính giá trị

Một quy trình phân loại nên đưa ra **status** trước, rồi mới chọn **giá trị**. Đừng dùng `COALESCE(count,0)` ngay sau một LEFT JOIN rồi mới hỏi liệu source complete hay không.

### 6.1. Thứ tự quyết định

1. **Đơn vị/ngày có thuộc metric population không?** Nếu không, gắn `STRUCTURAL_NA` và policy reporting tương ứng.
2. **Ngày đã đủ thời gian chốt (mature)?** Nếu chưa, `PENDING`.
3. **Dữ liệu các nguồn cần thiết có hoàn chỉnh?** Nếu chưa, `UNKNOWN` hoặc `PARTIAL`.
4. **Có event hợp lệ đã dedup trong cửa sổ không?** Nếu không, `VERIFIED_ZERO` và value=0.
5. **Nếu có event hợp lệ**, `OBSERVED_POSITIVE` và value=count.
6. **Gắn bằng chứng**: source health, lịch open, watermark, as-of, query version và lý do status.

### 6.2. Pseudocode

~~~text
classify(market, day, metric, as_of):
    if eligibility_is_verified_false(market, day, metric):
        return (STRUCTURAL_NA, NA)

    if not has_reached_maturity_cutoff(day, metric, as_of):
        return (PENDING, NA)

    if not all_required_sources_complete(market, day, metric):
        return (UNKNOWN, NA)

    count = count_distinct_qualified_events(market, day, metric)
    if count == 0:
        return (VERIFIED_ZERO, 0)

    return (OBSERVED_POSITIVE, count)
~~~

Đây là **logic khái niệm**; trong thực tế cần thêm trạng thái **eligibility unknown**, out-of-scope, pause, partial source, restatement và source version. Khi **eligibility unknown**, không tự chọn `STRUCTURAL_NA` hay 0.

### 6.3. Một bảng daily fact nên có nhiều cột, không chỉ value

| Cột | Ý nghĩa |
| --- | --- |
| `market_id`, `local_date` | Grain market × local day |
| `is_eligible_open` | True/false/unknown từ lịch đáng tin |
| `data_mature` | True/false từ chính sách latency |
| `source_complete` | True/false/unknown độc lập với volume |
| `raw_record_count` | Dòng raw events nếu có, chưa nhất thiết là số requests |
| `canonical_event_count` | Count dedup khi đủ nguồn |
| `metric_value` | Số dương/zero, hoặc NULL khi không xác định |
| `value_status` | POSITIVE, VERIFIED_ZERO, UNKNOWN, PENDING, STRUCTURAL_NA |
| `status_reason` | CLOSED, INGESTION_GAP, FUTURE_WINDOW, NO_VALID_EVENTS... |
| `event_watermark_at` | Event-time completeness boundary |
| `source_as_of` | Mốc chốt dữ liệu |
| `metric_version` | Định nghĩa metric/filters |
| `timezone_id` | Timezone trước khi group ngày |
| `qa_owner` | Đơn vị chịu trách nhiệm xác nhận data quality |

Không bao giờ dùng duy nhất `metric_value=0` để suy “ngày đó đóng cửa” hay “pipeline hoàn chỉnh”: phải có **status và nguồn**.


## 7. Dựng trục ngày đầy đủ trước khi JOIN sự kiện

Một event table thường chỉ có row ở **những ngày có events**. Từ bảng ấy không thể biết ngày nào:
- Thật sự 0.
- Không có dữ liệu vì sự cố.
- Đóng theo lịch.
- Chưa ra mắt.
- Chưa đủ kỳ chốt.
- Có hoạt động nhưng sự kiện đến muộn.

Bước quan trọng là tạo **date spine** (lịch ngày liên tục) cho từng unit, rồi nối các trạng thái độc lập.

### 7.1. Cấu trúc nguồn tối thiểu

Giả sử có ba nguồn đã QA:

1. `service_calendar`: `market_id`, `local_date`, `is_open`, `reason`; lịch không dựa trên request events.
2. `source_health_daily`: `market_id`, `local_date`, `pipeline_status`, `watermark`, `checked_as_of`; có thể là COMPLETE, INCOMPLETE, PENDING.
3. `canonical_qualified_requests`: `request_id`, `market_id`, `request_created_at_utc`, `ingested_at_utc`, `is_qualified`.

Một ngày không có events trong nguồn thứ ba chỉ có thể gán zero **khi nguồn thứ nhất xác nhận open, nguồn thứ hai xác nhận COMPLETE và ngày đã mature**.

### 7.2. JOIN đúng grain

Một khung logic:

~~~sql
-- Pseudocode PostgreSQL; thay source table theo data contract.
WITH date_spine AS (
    SELECT d::date AS local_date
    FROM generate_series(
        DATE '2026-11-01',
        DATE '2026-11-14',
        INTERVAL '1 day'
    ) AS g(d)
),
event_daily AS (
    SELECT
        market_id,
        (request_created_at_utc AT TIME ZONE
         'Asia/Ho_Chi_Minh')::date AS local_date,
        COUNT(DISTINCT request_id) AS request_count
    FROM canonical_qualified_requests
    WHERE is_qualified = TRUE
    GROUP BY market_id, local_date
)
SELECT
    c.market_id,
    d.local_date,
    c.is_open,
    h.pipeline_status,
    CASE
        WHEN c.is_open = FALSE THEN 'STRUCTURAL_NA'
        WHEN h.pipeline_status = 'PENDING' THEN 'PENDING'
        WHEN h.pipeline_status IS DISTINCT FROM 'COMPLETE'
            THEN 'UNKNOWN'
        WHEN COALESCE(e.request_count, 0) = 0
            THEN 'VERIFIED_ZERO'
        ELSE 'OBSERVED_POSITIVE'
    END AS value_status,
    CASE
        WHEN c.is_open = FALSE
            THEN NULL::bigint
        WHEN h.pipeline_status IS DISTINCT FROM 'COMPLETE'
            THEN NULL::bigint
        ELSE COALESCE(e.request_count, 0)
    END AS qualified_requests
FROM date_spine d
JOIN service_calendar c
  ON c.local_date = d.local_date
 AND c.market_id = 'MARKET_EXAMPLE'
LEFT JOIN source_health_daily h
  ON h.market_id = c.market_id
 AND h.local_date = d.local_date
LEFT JOIN event_daily e
  ON e.market_id = c.market_id
 AND e.local_date = d.local_date
ORDER BY d.local_date;
~~~

Đây là **minh họa khung truy vấn**, chưa chạy được nếu không có các bảng nguồn và ràng buộc input. Trong bảng `service_calendar` thực tế, một thị trường phải có calendar row cho từng ngày được phân tích. Nếu không, `JOIN` có thể làm **mất ngày**; dùng cách QA phát hiện missing calendar dates và dừng xuất metrics thay vì im lặng bỏ.

**Ghi chú:** Ngày `PENDING` trong ví dụ SQL được ghi đúng status. Cột value vẫn NULL vì mọi status khác COMPLETE đều không cho phép báo giá trị. Với pipeline chứa dữ liệu một phần, giữ `partial_observed_count` riêng nếu có, không gán nó thành final value.

### 7.3. Tại sao cần calendar không phụ thuộc traffic?

Nếu một hệ thống xem “ngày nào không có requests thì không tồn tại”, ta không thể tính:
- Tỷ lệ ngày có requests.
- Trung bình requests trên ngày open.
- Khoảng thời gian không hoạt động.
- Coverage theo ngày.
- Chuỗi có zero đích thực.
- Chất lượng ingestion.

Date spine là **tập opportunities để quan sát**, không phải tập events đã xuất hiện.

### 7.4. Không dựng spine vô hạn trước khi launch

Một sản phẩm launch ngày 01/11 không nên có “0 requests” cho tất cả ngày từ 01/01 đến 31/10 rồi kết luận nhu cầu nền thấp. Những ngày trước launch **không đủ điều kiện**, không phải zeros. Start/end effective của market/listing/feature cần xuất phát từ **lifecycle data**.

### 7.5. Grain nhiều thị trường

Nếu báo nhiều thị trường:
- Dựng market × local-day grid theo **từng market timezone**.
- Nối service calendar của từng market.
- Nối health theo market/shard/source tương ứng.
- Chỉ sau đó aggregate region/country.

Không tính ngày không có events ở thị trường A là zero chỉ vì shard của thị trường B vẫn hoạt động.

## 8. Bằng chứng nào đủ để xác nhận một ngày là zero?

Một quy trình “zero verification” mạnh dựa trên **nhiều tín hiệu ngoài event count**.

### 8.1. Trạng thái collector và upstream

Kiểm tra:
- Collector/stream consumer đang chạy.
- Không có known outage, retry backlog hoặc dead-letter queue chưa xử lý.
- Mọi partition/shard cần thiết có watermark vượt **cuối ngày địa phương**.
- Schema và business-event name không đổi bất thường.
- Event dedup/identity đã hoàn thành.
- Tỷ lệ invalid/bot filtration không tăng vô lý.
- Downstream materialization và backfill hoàn chỉnh.

Nếu không có request row nhưng health chưa complete, **không thể dùng absence làm zero**.

### 8.2. Tín hiệu phụ để điều tra, không tự thay source of truth

Các nguồn phụ có thể hữu ích:
- API gateway access logs.
- Page/session starts.
- Order/booking ledger.
- Payment attempts.
- Support tickets.
- Kết quả đối soát CRM.
- Heartbeat synthetic test.

Ví dụ trong ngày 04/11 raw qualified requests bằng 0, nhưng API access log có nhiều lượt gọi endpoint đặt thuê và ingestion shard báo lỗi. Đây là dấu hiệu **số 0 đáng ngờ**, không tự cho biết chính xác có bao nhiêu qualified requests. Cần sửa pipeline hoặc dùng nguồn được định nghĩa là thay thế hợp lệ.

### 8.3. “Ngày không phát sinh giao dịch” có thể đúng cho một metric, sai cho metric khác

Nếu payment ledger complete báo **0 completed rentals** trong ngày 04/11, trong khi request events missing:
- **Completed rentals** có thể có **true zero** nếu status/finality và source của metric này đã chốt.
- **Qualified requests** vẫn là **unknown**.
- Không được dùng bookings=0 để suy requests=0.

Mỗi metric cần **bảng chứng cứ completeness riêng**, kể cả cùng ngày và cùng thị trường.

### 8.4. Số 0 từ xuất dữ liệu có thể là sentinel

Một hệ thống cũ có thể gửi:
- `0` cho **chưa có dữ liệu**.
- `-1` cho lỗi thu thập.
- `999999` cho timeout.
- Chuỗi rỗng thay cho NULL.
- `1970-01-01` làm default timestamp.

Nếu nguồn dùng 0 như **sentinel missing**, không được coi đó là true zero. Data contract phải giải mã sentinel **trước khi** phân loại trạng thái. Ngược lại, không được tùy tiện sửa mọi số 0 thành NA nếu đó là quan sát thật.

### 8.5. Từng cột có thể có trạng thái khác nhau

Trong một daily row:
- Requests có thể UNKNOWN.
- Completed bookings từ ledger có thể KNOWN.
- Revenue từ Finance có thể PENDING.
- Inventory availability có thể VERIFIED_ZERO.
- Marketing spend có thể KNOWN dù không có events.

Đừng tạo một cờ `day_complete=true/false` chung cho mọi thước đo khi các source có finality khác nhau.

## 9. Thống kê bị lệch như thế nào khi điền giá trị sai?

### 9.1. Điền missing thành 0 làm giảm mean và tạo fake inactivity

Với dữ liệu chính:
- Mean trên 10 complete open days: **7**.
- Mean khi điền 2 unknown bằng 0, chia 12 open days: **5,83**.
- Tỷ lệ ngày zero từ **3/10=30% quan sát được** sẽ thành \((3+2)/12=5/12=41,67\%\) nếu sai lầm gán unknown=zero.

Tỷ lệ 41,67% ở đây **không phải quan sát**, nó là một **kịch bản cực đoan** giả sử cả hai ngày unknown thật sự 0. Nếu báo như factual inactivity sẽ gây sai quyết định.

### 9.2. Xóa true zeros làm tăng mean và che rủi ro không có nhu cầu

Nếu chỉ giữ **7 ngày có positive requests** rồi tính bình quân:

\[
Mean_{positive\ days}
=
\frac{70}{7}
=\boxed{10\text{ requests/positive day}}.
\]

Số 10 là **conditional mean trên ngày có hoạt động**, hoàn toàn khác 7 requests/complete operating day. Nếu gọi 10 là “nhu cầu trung bình hằng ngày”, báo cáo đã loại 3 true zero khỏi denominator, gây **survivorship/activity selection bias**.

### 9.3. Ngày đóng có thể làm seasonal pattern trông giả

Giả sử thị trường đóng một ngày cố định mỗi tuần. Nếu ghi N/A thành 0 rồi vẽ average requests theo weekday mà không nói về eligibility:
- Ngày đóng có trung bình thấp/0.
- Người đọc có thể kết luận “khách không muốn thuê vào weekday ấy”.
- Thực tế **không có cơ hội đặt** do chính sách vận hành.

Nếu mục tiêu là **calendar demand realized**, những ngày đóng với 0 giao dịch có thể vẫn quan trọng; nếu mục tiêu là **demand conditional on availability**, phải loại ngày đóng khỏi exposure hoặc dùng mô hình có lịch hoạt động làm feature. **Đừng nhầm hiệu ứng supply/closure với demand preference.**

### 9.4. Mất dữ liệu đúng lúc chạy khuyến mại

Một chiến dịch lớn làm số requests và event throughput tăng; collector bị quá tải chính vào giờ đỉnh. Đây là **missingness phụ thuộc activity**. Nếu fill missing=0, mô hình có thể báo “campaign làm giảm nhu cầu” dù thực tế traffic cao. Ngược lại, nếu tự nội suy từ những ngày có traffic cao, có thể thổi phồng effect mà không có chứng cứ.

Cần điều tra causal/data-quality mechanism, backfill rồi so với nhóm đối chứng nếu muốn kết luận impact. Không thể sửa một vấn đề nhân quả chỉ bằng interpolation.

### 9.5. Zero contamination trong thuật toán anomaly detection

Một sequence true zero xen kẽ ngày dương có thể là đặc điểm bình thường của **intermittent demand**. Nhưng một chuỗi missing được fill zero tạo:
- False drop alerts.
- False rebound spikes khi dữ liệu được backfill.
- Sai volatility/autocorrelation.
- Seasonal coefficients méo.
- Forecast thấp giả.
- Những ngày có ingestion incidents bị gắn là “business outage”.

Model anomaly cần kết hợp **data-health signal** và **business activity signal**, không để metric value đơn lẻ quyết định nguyên nhân.

## 10. So sánh tuần 1 với tuần 2: xu hướng có thể đổi chiều

Tách bộ số chính thành:
- **Tuần 1:** 01–07/11.
- **Tuần 2:** 08–14/11.

Cả hai tuần đều có **7 ngày lịch**, trong đó **1 đóng, 1 unknown và 5 complete operating days**.

### 10.1. Số đã quan sát ở các ngày complete

Tuần 1:
- Complete operating days: 01 (12), 02 (0), 05 (10), 06 (0), 07 (8).
- Tổng complete: \(12+0+10+0+8=\boxed{30}\).
- Mean complete: \(30/5=\boxed{6}\).

Tuần 2:
- Complete operating days: 08 (14), 11 (9), 12 (6), 13 (0), 14 (11).
- Tổng complete: \(14+9+6+0+11=\boxed{40}\).
- Mean complete: \(40/5=\boxed{8}\).

Nếu chỉ nhìn means của complete days, tuần 2 cao hơn 2 requests/day. **Đây chỉ là so sánh mô tả các ngày quan sát**, chưa chứng minh tổng nhu cầu/ngày mở tăng vì mỗi tuần vẫn thiếu một ngày.

### 10.2. Ví dụ phản chứng có điều kiện

Giả sử **chỉ để kiểm tra độ nhạy**, sau điều tra phát hiện:
- Ngày 04/11 có **15 requests** thật.
- Ngày 09/11 có **0 requests** thật.

Đây là **tình huống giả định khác với trạng thái unknown ban đầu**, không phải kết quả quan sát đã có.

Khi đó:

\[
Mean_{W1,\ all\ open}
=
\frac{30+15}{6}
=\boxed{7{,}5}.
\]

\[
Mean_{W2,\ all\ open}
=
\frac{40+0}{6}
\approx\boxed{6{,}67}.
\]

Xu hướng sẽ **đảo chiều**: tuần 1 cao hơn tuần 2, dù complete-only means nói 6 so 8. Ví dụ minh họa tại sao **chọn các ngày có dữ liệu** có thể tạo selection bias nếu completeness không ngẫu nhiên.

### 10.3. Không tự xem hai tuần khác nhau do hành vi khách

Ngay cả khi cả hai tuần complete, có thể có:
- Ngày trong tuần và giờ hoạt động khác.
- Khuyến mại khác nhau.
- Đổi số lượng listings khả dụng.
- Giá/điều kiện thuê khác.
- Nghỉ lễ hoặc thời tiết.
- Mẫu khách/địa bàn khác nhau.
- Tracking definition thay đổi.

Phân tích xu hướng cần chuẩn hóa **exposure, calendar seasonality, product availability và metric version**; nếu muốn kết luận tác động của chiến dịch phải có thiết kế nhân quả.

## 11. Phân biệt flow metrics và stock metrics

Không phải mọi chuỗi thời gian đều nên được gán zero hoặc được nội suy theo cùng cách.

### 11.1. Flow: số sự kiện trong một khoảng

Ví dụ:
- Qualified requests/day.
- Completed rentals/day.
- Support tickets/day.
- Payment failures/day.
- New signup count/day.

Khi đủ data và có opportunity:
- Không có events → **0 flow thật**.
- Thiếu event source → **unknown**.
- Không eligible → có thể N/A theo rate/business question.
- Chưa mature → pending.

Flow thường **không được forward-fill**: nếu hôm qua có 12 requests, hôm nay không vì missing, không có nghĩa hôm nay cũng 12.

### 11.2. Stock: giá trị tại một thời điểm

Ví dụ:
- Số listings active vào cuối ngày.
- Inventory available lúc 23:59.
- Số subscription accounts đang active.
- MRR run-rate tại ngày cuối tháng.
- Account balance.

Nếu ngày 04 không có snapshot inventory:
- Không tự ghi inventory 0.
- Không lấy số 100 của ngày 03 làm “đã quan sát ngày 04” nếu chưa xác minh không có thay đổi.
- Có thể dùng **last observation carried forward** trong mô hình nếu hệ thống state-change-only và log đã đầy đủ từ snapshot trước, hoặc business assumption được công bố; nhưng phải phân biệt **estimated** với **observed**.

Stock zero (inventory hết) không có cùng nghĩa với flow zero (không có yêu cầu đặt).

### 11.3. Giá trị tích lũy (cumulative) và counter reset

Một API trả tổng lượt sử dụng từ đầu tháng, có thể có số bằng 0 vì:
- Thật sự chưa có giao dịch.
- Đồng hồ đếm bị reset.
- Dữ liệu chuyển shard.
- Tình trạng source unknown.

Nếu tính daily increments bằng hiệu của counter liên tiếp, missing stock readings có thể gây spikes giả khi nguồn trở lại. Phải xử lý **counter resets, gaps, overflow và backfill**; không trừ hai bản ghi tùy tiện.

### 11.4. Rate và tỷ lệ: zero của tử số khác zero của mẫu số

Giả sử conversion rate:

\[
ConversionRate
=
\frac{\text{Completed bookings trong cohort yêu cầu đủ chín}}
{\text{Qualified requests trong cohort đủ điều kiện}}.
\]

- 100 requests, 0 completed bookings → conversion rate **0%**, nếu dữ liệu đủ chín.
- 0 requests, 0 completed bookings → \(0/0\) **không xác định**, không báo 0% để tránh hiểu rằng có mẫu chuyển đổi và không thành công.
- Requests source missing, completed bookings=0 → **unknown** rate.
- Thị trường closed không có request cohort → N/A cho rate trên ngày mở.
- Nhân dữ liệu numerator và denominator từ hai nguồn/finality khác nhau sẽ tạo tỷ lệ sai.

Một metric khác như **Average Order Value = GMV/orders** cũng không có nghĩa khi orders=0, dù GMV chắc chắn bằng 0. Cần dùng `NULLIF(denominator,0)` trong SQL và flag status/denominator.

### 11.5. MRR và subscription churn cần mốc hiệu lực

Không có invoice tháng này **không mặc nhiên MRR=0** nếu khách đã thanh toán annual plan; subscription vẫn active. Ngược lại, account đã cancel có MRR=0 theo contract effective date dù invoice refund chưa phát sinh. Chuỗi MRR là **normalized recurring state**, không phải count invoices. Định nghĩa zero/missing phải theo **loại biến và nguồn**.

## 12. Missingness không ngẫu nhiên: khi nào được ước lượng?

Trong thống kê, thiếu dữ liệu có thể xảy ra theo các cơ chế khác nhau. Chúng hữu ích để hiểu **mức độ tin cậy của ước lượng**, không phải nhãn được biết chắc chỉ từ 14 ngày.

### 12.1. MCAR — Missing Completely At Random

Khả năng missing **không phụ thuộc** giá trị thật của ngày hoặc các biến liên quan đang xét. Ví dụ một lỗi ghi nhận ngẫu nhiên hoàn toàn độc lập traffic (nếu giả định này được hỗ trợ).

Khi MCAR và điều kiện lấy mẫu phù hợp, complete-case mean có thể là estimate không lệch theo nhiều thiết lập, nhưng **số quan sát ít làm uncertainty cao hơn**. Không mặc định sự cố hệ thống là MCAR.

### 12.2. MAR — Missing At Random *conditional on observed variables*

Khả năng missing phụ thuộc **các biến đã quan sát** như market, weekday, source version, nhưng sau khi điều kiện trên chúng thì không còn phụ thuộc giá trị chưa thấy. Khi đó có thể dùng mô hình theo biến quan sát, weighting hoặc imputation **với giả định và diagnostics rõ**, nếu dữ liệu đủ và positivity hợp lý.

Ví dụ nếu weekend có nhiều nguồn mất nhưng ta biết weekend/weekday của mọi ngày, mô hình theo weekday có thể có căn cứ hơn việc dùng mean chung. Tuy nhiên calendar effects và correlation không tự chứng minh MAR.

### 12.3. MNAR — Missing Not At Random

Khả năng missing còn phụ thuộc vào **giá trị chưa quan sát** ngay cả sau khi xét covariates. Ví dụ traffic càng cao collector càng dễ quá tải, làm ngày nhu cầu cao mất events. Khi đó complete-case mean có thể thấp giả. Thông thường **không thể nhận diện đầy đủ MNAR chỉ từ các row còn lại**; cần nguồn phụ, backfill, audit và sensitivity analysis.

### 12.4. Thiếu do thiết kế khác thiếu do lỗi

Ngày market đóng theo lịch là **structural lack of exposure**, không tự nên đưa vào bộ phân loại MCAR/MAR/MNAR của **giá trị đáng lẽ phải quan sát trên ngày mở**. Trước hết phải chốt population và eligibility; sau đó mới hỏi cơ chế thiếu **trong phần dân số có outcome được định nghĩa**.

### 12.5. Thứ tự xử lý thực tế

1. **Chữa lỗi đo lường** và backfill nếu có thể.
2. **Xác minh eligible calendar** và tất cả source completeness.
3. **Đánh dấu missingness** và báo coverage.
4. Phân tích xem missing tập trung vào weekday, traffic, rollout, region, schema version hoặc peak periods.
5. Đưa ra **bounds/scenarios** có căn cứ nếu chưa sửa được.
6. Chỉ cân nhắc imputation/model nếu quyết định yêu cầu ước lượng và assumptions có thể được công bố.
7. Không dùng một giá trị dự đoán rồi gọi nó là “verified zero” hay “actual”.
8. Duy trì cột `observed_vs_imputed` và method/version để audit.

**Không bao giờ ẩn nhãn imputation khỏi dashboard** nếu quyết định kinh doanh dựa vào tổng/mean được dự báo một phần.

## 13. Nội suy, forward-fill và smoothing có thể phá ý nghĩa nghiệp vụ

### 13.1. Điền 0: chỉ sau khi đã chứng minh hoàn chỉnh

`fillna(0)` có thể đúng khi:
- Đã LEFT JOIN event counts lên calendar eligible.
- Market open, source complete, maturity đạt.
- Mỗi event hợp lệ đều đã dedup.
- Null ở bảng aggregate events lúc ấy chỉ có nghĩa **không có event**, không phải missing pipeline.

Ngược lại, dùng `fillna(0)` trực tiếp cho mọi date spine row sẽ đánh đồng unknown, structural N/A và zero thật.

### 13.2. Forward-fill: đôi lúc phù hợp với state, không với flow

Với subscription plan state, khi mọi state-change events đã được đảm bảo complete, có thể reconstruct state giữa các thay đổi. Đó là **state reconstruction** theo contract, không phải tùy tiện điền giá trị flow.

Với qualified requests/day:
- 01/11=12 không cho phép điền 02/11=12 (thực tế zero).
- 08/11=14 không cho phép điền 09/11=14 (unknown).
- 09/11 unknown không thể nhận giá trị 14 chỉ vì ngày trước nhiều traffic.

### 13.3. Linear interpolation: giả định trơn có thể vô lý

Nếu thiếu requests ngày 04, nội suy từ ngày 02 và 05 sẽ:
- Bỏ qua ngày 03 closed.
- Áp một mô hình liên tục lên discrete count và lịch không đồng nhất.
- Có thể tạo số lẻ cho số sự kiện.
- Không được xác thực bằng source health.

Có thể nội suy một **sensor reading liên tục** với sampling dày và assumptions phù hợp, nhưng không coi đây là phương pháp mặc định cho **intermittent event counts**.

### 13.4. Moving average: chính sách denominator phải rõ

Với rolling 7 calendar days, cần phân biệt:
- Số ngày **calendar**.
- Số ngày **operating eligible**.
- Số ngày **valid observed**.
- Số ngày **missing**.
- Số ngày **closed**.

Ví dụ `rolling(window=7).mean()` thường bỏ NaN theo những cách phụ thuộc tham số `min_periods` và thiết lập. Nếu yêu cầu “7-day operating mean có đủ 7 valid operating days”, không nên âm thầm tính mean trên 3 ngày. Nếu chấp nhận rolling partial coverage, **hiện denominator và data coverage** để người đọc hiểu.

### 13.5. Seasonal decomposition và forecasting

Chuỗi có nhiều true zeros có thể là **intermittent demand**. Chuỗi có missing là **partially observed time series**. Chuỗi có structural closure có **deterministic availability/calendar exposure**. Đây là ba vấn đề khác nhau:

- True zero: mô hình cần học **xác suất có sự kiện** và độ lớn khi có sự kiện.
- Missing: cần mô hình hóa thiếu, xử lý missing hoặc đưa confidence/availability vào training.
- Structural closure: có thể cần calendar/capacity covariate hoặc model conditional on open days.

Một mô hình ARIMA/ETS, regression, random forest hoặc sequence model có thể nhận zeros/NA theo cách khác nhau, nhưng **chất lượng input semantics quan trọng hơn lựa chọn thuật toán**. Không dùng forecasting để che thiếu dữ liệu không được báo.

### 13.6. Leakage khi backfill dùng dữ liệu tương lai

Trong retrospective reporting, backfill hoàn chỉnh có thể giúp tái tính lịch sử. Trong **đánh giá khả năng dự báo tại ngày T**, không được đưa vào feature những events chỉ được biết ở T+7 mà chưa available tại T. Cần phân biệt:
- `event_time`: khi hoạt động xảy ra.
- `knowledge_time`/`ingested_at`: khi hệ thống biết.
- `as_of`: điểm mô phỏng dự báo.

Backtesting phải dùng **as-of snapshots** như thời điểm thật, tránh **look-ahead bias**. Nếu không, forecast validation có thể lạc quan giả vì dữ liệu lịch sử đã được sửa bằng thông tin tương lai.

## 14. Định nghĩa báo cáo và guardrails khi coverage chưa đạt

Không có một ngưỡng coverage chung thích hợp cho mọi metric. Một bộ phận có thể yêu cầu 99,9% data completeness cho billing, nhưng chấp nhận tạm theo dõi trend với 95% trong dashboard khám phá. Ngưỡng phải dựa trên **mức rủi ro của quyết định**.

### 14.1. Quy tắc công bố có thể áp dụng

- **PASS:** Tất cả expected operating days mature & complete; không có unknown.
- **WARN:** Một phần days chưa đầy đủ, dashboard hiển thị coverage, unknown dates và giá trị **chỉ trên complete days**; không gọi là total thật.
- **BLOCK:** Metric ảnh hưởng quyết định tài chính/an toàn, coverage thấp hoặc missing tập trung vào nhóm quan trọng; không xuất một ước lượng thay actual.
- **PENDING:** Ngày chưa đến mốc chốt dữ liệu; không xem là outage hoặc zero.

### 14.2. Một báo cáo có trách nhiệm trên 14 ngày chính

> “Trong 01–14/11/2026, thị trường giả định mở 12 trong 14 ngày. Có 10 ngày vận hành được xác minh dữ liệu đầy đủ, tổng 70 qualified rental requests, trong đó ba ngày thực sự bằng 0 và bảy ngày dương. Hai ngày mở (04/11, 09/11) thiếu dữ liệu; hai ngày còn lại không áp dụng do thị trường đóng. Data coverage là 10/12 =83,33%. Bình quân quan sát 7 requests/ngày complete, **chưa phải bình quân của toàn bộ 12 ngày mở**. Cần khôi phục nguồn ở hai ngày thiếu, kiểm tra ingestion và đối soát trước khi dùng chuỗi này để kết luận thay đổi nhu cầu hoặc đánh giá chiến dịch.”

Báo cáo như vậy không “giấu dữ liệu xấu” dưới số 0, nhưng vẫn cung cấp **thông tin đúng mà doanh nghiệp đã có**.

### 14.3. Theo dõi hai loại bất thường riêng

**Data-quality alerts:**
- Heartbeat mất.
- Shard watermark không vượt cutoff.
- Partition missing.
- Source schema change.
- Duplicate/late events tăng.
- Calendar lifecycle không đồng nhất.
- Ratio expected/received records theo audit source thấp.

**Business-performance alerts:**
- Verified zero requests kéo dài dù đủ exposure.
- Conversion giảm khi numerator/denominator đều valid.
- Demand thấp theo seasonality có dữ liệu complete.
- Supply không còn listing, capacity giảm.
- Campaign effect giảm trong nhóm có đối chứng.

Một data-quality incident **không nên được tự động hiểu là nhu cầu giảm**. Ngược lại, ngày true zero hiếm bất thường **không tự là lỗi tracking** nếu health độc lập báo complete; nó là một **business anomaly cần điều tra**, đôi khi cả hai loại alert cùng kích hoạt.

### 14.4. Không tính chiến thắng của chiến dịch trên các ngày bị missing

Nếu ngày campaign cao điểm bị thiếu events nhưng control không bị thiếu, so sánh treatment/control có **measurement differential**. Đừng điền 0 rồi kiểm định t-test; phải điều tra source completeness theo arm, event exposure, định nghĩa metric và **censoring** trước khi suy nhân quả.

### 14.5. Bảng QA dashboard nên có

| Trường hiển thị | Đề xuất |
| --- | --- |
| Scope | Market(s), metric, timezone, period |
| Eligible open days | Đếm từ service calendar |
| Complete observed days | Đếm từ source-health, matured |
| Unknown days | Danh sách ngày và nguyên nhân |
| Pending days | Ngày chưa chốt, expected maturity |
| Structural N/A days | Ngày đóng/chưa launch/hết hoạt động |
| Verified zero days | Ngày open, complete và count=0 |
| Observed positive days | Ngày open, complete và count>0 |
| Known event total | Tổng trên valid days, không gắn nhãn full total nếu unknown |
| Valid-day mean | Tổng/complete eligible days |
| Coverage | Complete eligible / all eligible mature days |
| Status | PASS/WARN/BLOCK/PENDING theo policy |
| Source and as-of | Watermark, query version, last backfill |
| Owner | Product analytics/data engineering/metric owner |

Tách lớp **giá trị** và **bằng chứng đủ dữ liệu** là một phần của metric design, không chỉ thao tác làm sạch cuối kỳ.


## 15. SQL PostgreSQL tự chứa: ngày đầy đủ, zero và unknown

Đoạn SQL này **tự tạo 14 ngày, lịch vận hành, health statuses và số request events giả định**. Nó không cần bảng production. Trong `events`, `generate_series(1,n)` được dùng để mô phỏng đúng **số sự kiện dương đã biết**; ngày không có raw event row không tự là zero. Tất cả ngày được phân loại dựa trên **service calendar + source health**, sau đó mới lấy count.

### 15.1. Tạo daily fact và phân loại

~~~sql
-- PostgreSQL; synthetic data. Metric: qualified requests
-- per eligible operating day, local timezone Asia/Ho_Chi_Minh.
WITH
service_calendar(local_date, is_open) AS (
    VALUES
      (DATE '2026-11-01', TRUE),
      (DATE '2026-11-02', TRUE),
      (DATE '2026-11-03', FALSE),
      (DATE '2026-11-04', TRUE),
      (DATE '2026-11-05', TRUE),
      (DATE '2026-11-06', TRUE),
      (DATE '2026-11-07', TRUE),
      (DATE '2026-11-08', TRUE),
      (DATE '2026-11-09', TRUE),
      (DATE '2026-11-10', FALSE),
      (DATE '2026-11-11', TRUE),
      (DATE '2026-11-12', TRUE),
      (DATE '2026-11-13', TRUE),
      (DATE '2026-11-14', TRUE)
),
pipeline_health(local_date, source_status) AS (
    VALUES
      (DATE '2026-11-01', 'COMPLETE'),
      (DATE '2026-11-02', 'COMPLETE'),
      (DATE '2026-11-03', 'CLOSED'),
      (DATE '2026-11-04', 'INCOMPLETE'),
      (DATE '2026-11-05', 'COMPLETE'),
      (DATE '2026-11-06', 'COMPLETE'),
      (DATE '2026-11-07', 'COMPLETE'),
      (DATE '2026-11-08', 'COMPLETE'),
      (DATE '2026-11-09', 'INCOMPLETE'),
      (DATE '2026-11-10', 'CLOSED'),
      (DATE '2026-11-11', 'COMPLETE'),
      (DATE '2026-11-12', 'COMPLETE'),
      (DATE '2026-11-13', 'COMPLETE'),
      (DATE '2026-11-14', 'COMPLETE')
),
positive_counts(local_date, n) AS (
    VALUES
      (DATE '2026-11-01', 12),
      (DATE '2026-11-05', 10),
      (DATE '2026-11-07',  8),
      (DATE '2026-11-08', 14),
      (DATE '2026-11-11',  9),
      (DATE '2026-11-12',  6),
      (DATE '2026-11-14', 11)
),
events AS (
    SELECT p.local_date, seq.event_number
    FROM positive_counts p
    CROSS JOIN LATERAL generate_series(1, p.n)
      AS seq(event_number)
),
event_daily AS (
    SELECT
      local_date,
      COUNT(*)::integer AS observed_request_count
    FROM events
    GROUP BY local_date
),
date_spine AS (
    SELECT day::date AS local_date
    FROM generate_series(
      DATE '2026-11-01',
      DATE '2026-11-14',
      INTERVAL '1 day'
    ) AS gs(day)
),
classified AS (
    SELECT
      d.local_date,
      c.is_open,
      h.source_status,
      e.observed_request_count AS raw_count,

      CASE
        WHEN c.is_open = FALSE
          THEN 'STRUCTURAL_NA'
        WHEN c.is_open IS NULL
          THEN 'UNKNOWN'
        WHEN h.source_status = 'PENDING'
          THEN 'PENDING'
        WHEN h.source_status IS DISTINCT FROM 'COMPLETE'
          THEN 'UNKNOWN'
        WHEN COALESCE(e.observed_request_count, 0) = 0
          THEN 'VERIFIED_ZERO'
        ELSE 'OBSERVED_POSITIVE'
      END AS value_status,

      CASE
        WHEN c.is_open = TRUE
         AND h.source_status = 'COMPLETE'
          THEN COALESCE(e.observed_request_count, 0)
        ELSE NULL::integer
      END AS request_value

    FROM date_spine d
    LEFT JOIN service_calendar c USING (local_date)
    LEFT JOIN pipeline_health h USING (local_date)
    LEFT JOIN event_daily e USING (local_date)
)
SELECT
  local_date,
  is_open,
  source_status,
  raw_count,
  value_status,
  request_value
FROM classified
ORDER BY local_date;
~~~

**Đầu ra đúng trạng thái:**
- 02/11, 06/11, 13/11: `VERIFIED_ZERO`, `request_value=0`.
- 03/11, 10/11: `STRUCTURAL_NA`, `request_value=NULL`.
- 04/11, 09/11: `UNKNOWN`, `request_value=NULL`.
- Bảy ngày còn lại: `OBSERVED_POSITIVE` với counts **12,10,8,14,9,6,11**.
- Không có ngày `PENDING` trong fixture vì mốc as-of đã qua; branch này để minh họa quy tắc mở rộng.

`event_daily` không có row ở cả verified zeros, unknown và closures; **chỉ join với lịch + health** mới phân biệt được.

### 15.2. SQL tính quality summary từ cùng classified CTE

Khi thực hành, có thể thêm câu SELECT sau **thay cho SELECT cuối của query trên** (giữ nguyên toàn bộ CTE trước `classified`). Đây là **đoạn thay cuối**, không phải truy vấn độc lập nếu dán một mình.

~~~sql
SELECT
  COUNT(*) AS calendar_days,

  COUNT(*) FILTER (WHERE is_open = TRUE)
    AS eligible_operating_days,

  COUNT(*) FILTER (
    WHERE value_status IN ('VERIFIED_ZERO','OBSERVED_POSITIVE')
  ) AS complete_operating_days,

  COUNT(*) FILTER (WHERE value_status = 'UNKNOWN')
    AS unknown_days,

  COUNT(*) FILTER (WHERE value_status = 'STRUCTURAL_NA')
    AS not_applicable_days,

  COUNT(*) FILTER (WHERE value_status = 'VERIFIED_ZERO')
    AS verified_zero_days,

  COUNT(*) FILTER (WHERE value_status = 'OBSERVED_POSITIVE')
    AS positive_days,

  SUM(request_value) AS known_request_total,

  ROUND(
    100.0 *
    COUNT(*) FILTER (
      WHERE value_status IN ('VERIFIED_ZERO','OBSERVED_POSITIVE')
    ) /
    NULLIF(
      COUNT(*) FILTER (WHERE is_open = TRUE), 0
    ), 2
  ) AS coverage_pct,

  ROUND(
    SUM(request_value)::numeric /
    NULLIF(
      COUNT(*) FILTER (
        WHERE value_status IN ('VERIFIED_ZERO','OBSERVED_POSITIVE')
      ), 0
    ), 2
  ) AS mean_per_complete_operating_day
FROM classified;
~~~

Expected result:

| calendar_days | eligible_operating_days | complete_operating_days | unknown_days | not_applicable_days | verified_zero_days | positive_days | known_request_total | coverage_pct | mean_per_complete_operating_day |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **14** | **12** | **10** | **2** | **2** | **3** | **7** | **70** | **83,33** | **7,00** |

### 15.3. Tại sao raw `COUNT(*)` không đủ?

Nếu chỉ viết:

~~~sql
-- KHÔNG ĐỦ để biết true zero hoặc unknown:
SELECT local_date, COUNT(*)
FROM events
GROUP BY local_date;
~~~

ta chỉ nhận bảy ngày **có records**. Thiếu 02,03,04,06,09,10,13; không thể nói chúng đều zero. `COUNT(*)` khác `COUNT(column)` ở null semantics, nhưng cả hai đều **không tự xác minh ingestion health**.

### 15.4. Vì sao không dùng `COALESCE` trước khi QA?

Sai:

~~~sql
-- SAI: coi mọi ngày không có request row là zero.
SELECT
  d.local_date,
  COALESCE(e.observed_request_count,0) AS request_count
FROM date_spine d
LEFT JOIN event_daily e USING (local_date);
~~~

Đoạn này xuất **0** cho cả 04 và 09 (pipeline incomplete) và 03/10 (closed). Dùng cho “trung bình theo ngày vận hành” sẽ sai denominator, dù có vẻ đẹp vì chuỗi không còn NULL.

Đúng là chỉ `COALESCE` **trong nhánh đã xác nhận market open + source COMPLETE + date mature**. Nếu `health` không có row, cần coi nguồn health là **UNKNOWN**, không mặc định COMPLETE.

### 15.5. Một lỗi SQL khác: lọc ngày có event sau LEFT JOIN

Nếu viết:

~~~sql
SELECT d.local_date, e.observed_request_count
FROM date_spine d
LEFT JOIN event_daily e USING (local_date)
WHERE e.observed_request_count > 0;
~~~

`WHERE` biến LEFT JOIN thành tập chỉ còn **positive days**. Nếu sau đó AVG, bạn sẽ tính **70/7=10 requests/positive day**, không còn mean theo ngày đủ điều kiện. Không phải LEFT JOIN đã lỗi, mà **bộ lọc cuối** làm mất zeros/unknown/N/A.

### 15.6. Guardrails khi chuyển SQL sang production

- Mỗi unit × date phải có **một calendar row**; phát hiện thiếu và duplicate.
- `pipeline_health` cũng có unique key unit/date/source/version.
- Tính `COMPLETE` theo mọi shard/partition liên quan, không dựa trên một heartbeat của toàn cluster khi chỉ một vùng lỗi.
- Date spine giới hạn trong service lifecycle và interval phân tích.
- Event timestamp chuyển timezone **trước** khi nhóm date.
- Dùng canonical event IDs, xử lý retries, schema version và bot/test filters.
- `PENDING` được tính theo finality/watermark, không tự là `INCOMPLETE`.
- Financial metrics cần maturity riêng (refund/settlement), khác request counts.
- Số đếm bất hợp lý hoặc nguồn thiếu cần `QUARANTINE`/`UNKNOWN`, không silent clipping.
- Không xuất full total khi còn unknown nếu contract đòi actual complete.
- Đối soát với raw/source records theo cùng `data_as_of` và unit.

## 16. Python pandas: tạo time spine và phân biệt bốn trạng thái

Ví dụ Python dưới dùng **pandas** và thư viện chuẩn, hoàn toàn tự chứa. Raw event aggregate chỉ có bảy ngày positive; calendar và health được tạo độc lập. Đoạn code dùng `NaN` cho unknown/N/A để tránh vô tình tính chúng như zero, và cột `value_status` để phân biệt ý nghĩa.

~~~python
import math
import pandas as pd


# Synthetic event COUNTs, chỉ các ngày có data dương.
positive_counts = pd.DataFrame({
    "local_date": pd.to_datetime([
        "2026-11-01", "2026-11-05", "2026-11-07",
        "2026-11-08", "2026-11-11", "2026-11-12",
        "2026-11-14",
    ]),
    "raw_count": [12, 10, 8, 14, 9, 6, 11],
})

# Calendar và health KHÔNG lấy từ positive events.
days = pd.date_range("2026-11-01", "2026-11-14", freq="D")
spine = pd.DataFrame({"local_date": days})

calendar = pd.DataFrame({
    "local_date": days,
    "is_open": [
        True, True, False, True, True, True, True,
        True, True, False, True, True, True, True,
    ],
})

health = pd.DataFrame({
    "local_date": days,
    "source_status": [
        "COMPLETE", "COMPLETE", "CLOSED", "INCOMPLETE",
        "COMPLETE", "COMPLETE", "COMPLETE", "COMPLETE",
        "INCOMPLETE", "CLOSED", "COMPLETE", "COMPLETE",
        "COMPLETE", "COMPLETE",
    ],
})

df = (
    spine
    .merge(calendar, on="local_date", how="left",
           validate="one_to_one")
    .merge(health, on="local_date", how="left",
           validate="one_to_one")
    .merge(positive_counts, on="local_date", how="left",
           validate="one_to_one")
)

assert len(df) == 14
assert df["local_date"].is_unique
assert df["is_open"].notna().all()
assert df["source_status"].notna().all()

# Phân loại THEO eligibility + health, sau đó mới điền zero.
def classify(row):
    if not row["is_open"]:
        return "STRUCTURAL_NA"
    if row["source_status"] == "PENDING":
        return "PENDING"
    if row["source_status"] != "COMPLETE":
        return "UNKNOWN"
    if pd.isna(row["raw_count"]) or row["raw_count"] == 0:
        return "VERIFIED_ZERO"
    return "OBSERVED_POSITIVE"

df["value_status"] = df.apply(classify, axis=1)

valid_status = df["value_status"].isin(
    ["VERIFIED_ZERO", "OBSERVED_POSITIVE"]
)

# Chỉ null của raw event count trên ngày valid được thành zero.
df["metric_value"] = df["raw_count"].where(valid_status)
df.loc[
    valid_status & df["raw_count"].isna(), "metric_value"
] = 0.0

# Unknown, pending và structural NA vẫn là missing numeric
# NHƯNG giữ phân biệt bằng value_status riêng.
assert df.loc[~valid_status, "metric_value"].isna().all()

n_calendar = len(df)
n_open = int(df["is_open"].sum())
n_valid = int(valid_status.sum())
n_unknown = int(df["value_status"].eq("UNKNOWN").sum())
n_na = int(df["value_status"].eq("STRUCTURAL_NA").sum())
n_zero = int(df["value_status"].eq("VERIFIED_ZERO").sum())
n_positive = int(df["value_status"].eq("OBSERVED_POSITIVE").sum())
known_total = float(df["metric_value"].sum())

coverage = n_valid / n_open
observed_mean = known_total / n_valid
observed_zero_share = n_zero / n_valid
positive_only_mean = known_total / n_positive

print(
    df[["local_date", "is_open", "source_status",
        "raw_count", "value_status", "metric_value"]]
    .to_string(index=False)
)
print(
    "Days calendar/open/valid/unknown/closed/zero/positive:",
    n_calendar, n_open, n_valid, n_unknown,
    n_na, n_zero, n_positive,
)
print("Observed known total:", known_total)
print("Coverage: {:.2%}".format(coverage))
print("Mean per complete open day:", observed_mean)
print("Zero share of complete open days:",
      observed_zero_share)
print("Positive-only conditional mean:",
      positive_only_mean)

assert n_calendar == 14
assert n_open == 12
assert n_valid == 10
assert n_unknown == 2
assert n_na == 2
assert n_zero == 3
assert n_positive == 7
assert math.isclose(known_total, 70)
assert math.isclose(coverage, 10/12)
assert math.isclose(observed_mean, 7.0)
assert math.isclose(observed_zero_share, 0.30)
assert math.isclose(positive_only_mean, 10.0)

# Logical bounds: hai unknown có thể là zero hoặc positive.
zero_rate_bounds = (
    n_zero / n_open,
    (n_zero + n_unknown) / n_open,
)
active_rate_bounds = (
    n_positive / n_open,
    (n_positive + n_unknown) / n_open,
)
assert all(
    math.isclose(a,b)
    for a,b in zip(zero_rate_bounds,(3/12,5/12))
)
assert all(
    math.isclose(a,b)
    for a,b in zip(active_rate_bounds,(7/12,9/12))
)
print("Zero-rate bounds over open days:", zero_rate_bounds)
print("Positive-day bounds over open days:",
      active_rate_bounds)

# Tuần 1 vs tuần 2: complete-only mean là 6 vs 8.
df["week"] = df["local_date"].apply(
    lambda d: "W1" if d <= pd.Timestamp("2026-11-07")
    else "W2"
)
week_summary = (
    df.loc[valid_status]
    .groupby("week", as_index=True)
    .agg(
        complete_days=("metric_value", "size"),
        known_requests=("metric_value", "sum"),
        mean_complete=("metric_value", "mean")
    )
)
assert week_summary.loc["W1", "complete_days"] == 5
assert week_summary.loc["W2", "complete_days"] == 5
assert math.isclose(week_summary.loc["W1","known_requests"],30)
assert math.isclose(week_summary.loc["W2","known_requests"],40)
assert math.isclose(week_summary.loc["W1","mean_complete"],6)
assert math.isclose(week_summary.loc["W2","mean_complete"],8)
print("Weekly complete-case diagnostics:")
print(week_summary.to_string())

# SENSITIVITY HYPOTHESIS — không sửa bảng quan sát gốc!
# Giả sử sau backfill: ngày 04 có15, ngày09 có0.
scenario = df.copy()
scenario_values = {
    pd.Timestamp("2026-11-04"): 15.0,
    pd.Timestamp("2026-11-09"): 0.0,
}
for day, value in scenario_values.items():
    mask = scenario["local_date"].eq(day)
    scenario.loc[mask, "metric_value"] = value
    scenario.loc[mask, "value_status"] = (
        "VERIFIED_ZERO" if value == 0 else "OBSERVED_POSITIVE"
    )
    scenario.loc[mask, "source_status"] = "COMPLETE"

scenario_open = scenario.loc[scenario["is_open"]].copy()
scenario_week_mean = scenario_open.groupby("week")[
    "metric_value"
].mean()

assert math.isclose(scenario_week_mean.loc["W1"], 7.5)
assert math.isclose(scenario_week_mean.loc["W2"], 40/6)
assert math.isclose(scenario_open["metric_value"].sum(),85)
print("Hypothetical backfill weekly means:",
      scenario_week_mean.to_dict())
print("Original UNKNOWN days remain unchanged in df.")
~~~

### 16.1. Vì sao trong code dùng cả `metric_value` và `value_status`?

Trong pandas, numeric `NaN` có thể đại diện:
- Unknown.
- Pending.
- Structural N/A.

Nhưng **ba trạng thái đó có nguyên nhân và policy khác nhau**. Vì vậy `value_status` là biến bắt buộc để:
- Lựa chọn mẫu số.
- Báo source problems.
- Không điền một loại NA theo rule của loại khác.
- Phân biệt missing thật với không đủ điều kiện.
- Theo dõi khi dữ liệu được backfill và thay status.

### 16.2. Vì sao không dùng `df["metric_value"].fillna(0).mean()`?

Nếu dùng trên 14 ngày calendar:
- Hai ngày closed và hai ngày incomplete cùng trở thành 0.
- Mean =70/14=5.
- Người đọc không biết 5 là mean trên calendar hay operational exposure, hoặc tại sao 4 ngày được gán zero.

Nếu lọc `is_open` rồi fill:
- Mean =70/12≈5,83.
- Vẫn sai vì hai unknown bị giả là true zero.

Cách báo mô tả có trách nhiệm là **valid-day mean 7 + coverage 10/12 + unknown dates**, không biến mọi missing thành “business zero”.

### 16.3. Dữ liệu đủ sạch để dùng `fillna(0)` trong nhánh riêng

Dòng:

~~~python
df.loc[
    valid_status & df["raw_count"].isna(), "metric_value"
] = 0.0
~~~

chỉ được thực hiện sau khi `valid_status` chứng nhận:
- Market eligible.
- Pipeline complete.
- Maturity đạt theo fixture.

Vì vậy số 0 được đưa vào ở các ngày 02,06,13 là **được hỗ trợ bởi bằng chứng nguồn**. Nếu `source_status` của ngày ấy thay thành INCOMPLETE, chúng sẽ không còn là valid zero; chính logic trạng thái chứ không phải thao tác điền số quyết định ý nghĩa.


## 17. R base: phân loại ngày và kiểm tra tất cả phép tính

Đoạn R sau dùng **base R**, không cần packages ngoài và không đọc file. Nó tạo đúng 14 ngày với lịch open/closed, trạng thái source và sự kiện dương như ví dụ chính; ngày source complete nhưng không có raw row được xác nhận zero.

~~~r
# Synthetic data. Grain: market x local day.
dates <- seq.Date(
  as.Date("2026-11-01"),
  as.Date("2026-11-14"),
  by = "day"
)

stopifnot(length(dates) == 14L)

is_open <- rep(TRUE, 14)
is_open[c(3,10)] <- FALSE

source_status <- rep("COMPLETE",14)
source_status[c(3,10)] <- "CLOSED"
source_status[c(4,9)] <- "INCOMPLETE"

# Raw aggregate chỉ có rows ở bảy ngày positive.
raw_count <- rep(NA_real_,14)
raw_count[c(1,5,7,8,11,12,14)] <- c(12,10,8,14,9,6,11)

df <- data.frame(
  local_date = dates,
  is_open = is_open,
  source_status = source_status,
  raw_count = raw_count,
  stringsAsFactors = FALSE
)

# Status FIRST, numeric zero SECOND.
df$value_status <- ifelse(
  !df$is_open, "STRUCTURAL_NA",
  ifelse(
    df$source_status == "PENDING", "PENDING",
    ifelse(
      df$source_status != "COMPLETE", "UNKNOWN",
      ifelse(is.na(df$raw_count),
             "VERIFIED_ZERO", "OBSERVED_POSITIVE")
    )
  )
)

df$metric_value <- ifelse(
  df$is_open & df$source_status == "COMPLETE",
  ifelse(is.na(df$raw_count), 0, df$raw_count),
  NA_real_
)

valid <- df$value_status %in%
  c("VERIFIED_ZERO", "OBSERVED_POSITIVE")

n_calendar <- nrow(df)
n_open <- sum(df$is_open)
n_valid <- sum(valid)
n_unknown <- sum(df$value_status == "UNKNOWN")
n_na <- sum(df$value_status == "STRUCTURAL_NA")
n_zero <- sum(df$value_status == "VERIFIED_ZERO")
n_positive <- sum(df$value_status == "OBSERVED_POSITIVE")

known_total <- sum(df$metric_value, na.rm=TRUE)
coverage <- n_valid/n_open
mean_complete <- known_total/n_valid
mean_positive <- known_total/n_positive
zero_share_complete <- n_zero/n_valid

print(df)
cat(sprintf(
  "calendar=%d, open=%d, valid=%d, unknown=%d, NA=%d\n",
  n_calendar, n_open, n_valid, n_unknown, n_na
))
cat(sprintf(
  "zero=%d, positive=%d, known_total=%.1f\n",
  n_zero, n_positive, known_total
))
cat(sprintf(
  "coverage=%.2f%%, valid_mean=%.2f, positive_mean=%.2f\n",
  100*coverage, mean_complete, mean_positive
))

stopifnot(
  n_calendar == 14L,
  n_open == 12L,
  n_valid == 10L,
  n_unknown == 2L,
  n_na == 2L,
  n_zero == 3L,
  n_positive == 7L,
  abs(known_total - 70) < 1e-9,
  abs(coverage - 10/12) < 1e-9,
  abs(mean_complete - 7) < 1e-9,
  abs(mean_positive - 10) < 1e-9,
  abs(zero_share_complete - 0.3) < 1e-9
)

# Logical range trên TẤT CẢ ngày vận hành;
# không gán hai unknown thành zero thật.
zero_rate_low <- n_zero / n_open
zero_rate_high <- (n_zero+n_unknown) / n_open
positive_rate_low <- n_positive / n_open
positive_rate_high <- (n_positive+n_unknown) / n_open

stopifnot(
  abs(zero_rate_low - 3/12) < 1e-9,
  abs(zero_rate_high - 5/12) < 1e-9,
  abs(positive_rate_low - 7/12) < 1e-9,
  abs(positive_rate_high - 9/12) < 1e-9
)

cat(sprintf(
  "zero-rate bounds [%.2f%%,%.2f%%]\n",
  zero_rate_low*100, zero_rate_high*100
))
cat(sprintf(
  "positive-day bounds [%.2f%%,%.2f%%]\n",
  positive_rate_low*100, positive_rate_high*100
))

# So sánh hai tuần dựa trên complete days, không gọi
# là mean đúng của tất cả 6 ngày mở ở mỗi tuần.
df$week <- ifelse(
  df$local_date <= as.Date("2026-11-07"), "W1", "W2"
)
w1_complete <- df$metric_value[df$week == "W1"]
w2_complete <- df$metric_value[df$week == "W2"]
stopifnot(
  sum(!is.na(w1_complete)) == 5L,
  sum(!is.na(w2_complete)) == 5L,
  abs(sum(w1_complete,na.rm=TRUE) - 30) < 1e-9,
  abs(sum(w2_complete,na.rm=TRUE) - 40) < 1e-9,
  abs(mean(w1_complete,na.rm=TRUE) - 6) < 1e-9,
  abs(mean(w2_complete,na.rm=TRUE) - 8) < 1e-9
)

# HYPOTHETICAL BACKFILL SCENARIO, không sửa dữ liệu gốc.
scenario <- df
scenario$metric_value[4] <- 15
scenario$metric_value[9] <- 0
scenario$source_status[c(4,9)] <- "COMPLETE"
scenario$value_status[4] <- "OBSERVED_POSITIVE"
scenario$value_status[9] <- "VERIFIED_ZERO"

w1_new <- scenario$metric_value[scenario$week == "W1"]
w2_new <- scenario$metric_value[scenario$week == "W2"]

stopifnot(
  abs(sum(scenario$metric_value,na.rm=TRUE)-85) < 1e-9,
  abs(mean(w1_new,na.rm=TRUE)-7.5) < 1e-9,
  abs(mean(w2_new,na.rm=TRUE)-40/6) < 1e-9
)

cat(sprintf(
  "Hypothetical backfill: W1=%.2f, W2=%.2f\n",
  mean(w1_new,na.rm=TRUE),
  mean(w2_new,na.rm=TRUE)
))
~~~

### 17.1. R có `NA` cũng không có nghĩa chỉ một loại missing

Trong R, cùng một numeric `NA_real_` có thể là:
- Dịch vụ không đủ điều kiện.
- Ngày quá mới để chốt.
- Collector thiếu sự kiện.
- Event value sai schema.

Vì vậy vẫn phải có `value_status`, `source_status`, `is_open` và nguồn kiểm chứng. `na.rm=TRUE` chỉ bỏ số không có giá trị khỏi phép tính, **không quyết định** liệu mẫu số còn đại diện cho dân số ngày vận hành hay không.

### 17.2. Vì sao `mean(...,na.rm=TRUE)` chưa đủ để nói “đã xử lý missing”?

Trung bình bỏ NA cho 10 ngày complete là 7. Tính đúng phép toán không đồng nghĩa 7 là **unbiased estimate** cho 12 ngày open. Nếu missing tập trung vào ngày traffic cao, complete-case mean sẽ thấp. Nếu missing tập trung vào ngày ít hoạt động, complete-case mean có thể cao. Cần biết mechanism và sensitivity, không chỉ tham số `na.rm`.

### 17.3. Dữ liệu giả định đã đơn giản hóa các bước quan trọng

Bài đã gán `source_status` đáng tin trực tiếp, nhưng hệ thống thật cần kiểm tra:
- Watermark và completeness của từng shard.
- Identity và event dedup.
- Nhận trạng thái service calendar từ nguồn độc lập.
- Xác nhận finality, source date range, timezone.
- Liên kết version và as-of để không đổi lịch sử không giải thích.

Mã minh họa **logic phân loại** chứ không phải phần mềm giám sát ingestion production hoàn chỉnh.

## 18. Tổng hợp nhiều địa bàn: mẫu số cần theo cơ hội quan sát

Đây là **ví dụ độc lập** với bảng 14 ngày, dành cho hai thị trường East/West qua bốn ngày. Mỗi market-day đã được xác nhận lịch open/closed và source complete.

| Ngày | East: mở? | East requests | West: mở? | West requests theo metric ngày mở |
| --- | --- | ---: | --- | ---: |
| D1 | Có | **5** | Có | **12** |
| D2 | Có | **0** | Có | **8** |
| D3 | Có | **10** | **Không** | **N/A** |
| D4 | Có | **5** | **Không** | **N/A** |
| **Tổng mở** | **4 ngày** | **20** | **2 ngày** | **20** |

### 18.1. Trung bình mỗi thị trường

\[
MeanEast=20/4=\boxed{5\text{ requests/market-open-day}}.
\]

\[
MeanWest=20/2=\boxed{10\text{ requests/market-open-day}}.
\]

### 18.2. Trung bình gộp đúng theo market-open-days

Với hai thị trường có cùng metric và mỗi market-open-day được tính là một đơn vị exposure:

\[
PooledMean
=
\frac{20+20}{4+2}
=
\frac{40}{6}
\approx\boxed{6{,}67}.
\]

Nếu lấy trung bình không trọng số \((5+10)/2=7,5\), ta đang **trọng số mỗi thị trường bằng nhau**, không phải mỗi market-open-day bằng nhau. Điều đó có thể phù hợp cho câu hỏi **“thị trường bình quân”**, nhưng không phù hợp cho **“một market-open-day được chọn trong tất cả market-open-days”**. Phải đặt tên estimand rõ.

### 18.3. Trung bình trên mọi market-calendar-day khác

Có \(2\times4=8\) market-calendar-days. Nếu định nghĩa **realized requests trên mọi ngày lịch**, biết West thật sự không nhận bất kỳ request nào khi đóng, và coi closed day bằng 0 cho **calendar volume**:

\[
CalendarMean=\frac{40}{8}=\boxed{5}.
\]

Đây là một outcome khác, không phải phép tính lỗi nếu contract đúng. Nhưng không lấy 5 để kết luận rằng **mỗi ngày thị trường đang mở chỉ có 5 requests**.

### 18.4. Regional daily total có thể vẫn xác định khi một thị trường đóng

Ở D3, nếu East có 10 requests và West **được xác minh** không thể nhận requests vì đóng, regional realized count là **10**. Nhưng nếu West **mở và pipeline lỗi**, regional count **không biết**; chỉ có observed lower bound 10 từ East. `SUM` của database thường bỏ NULL rồi trả 10, song **10 không còn là full regional total**.

### 18.5. Coverage sau khi gộp

Nếu West D2 bị source incomplete:
- Eligible market-open-days vẫn **6**.
- Complete market-open-days thành **5**.
- Coverage \(=5/6\approx\boxed{83,33\%}\).
- Known requests from complete market-days là **5+0+10+5+12=32**, không còn 40.
- Full-market total không thể xác định nếu không biết West D2.

Không được lấy 32/6 rồi nói “requests giảm”, vì một phần là **mất khả năng quan sát**. Không được lấy 32/5 rồi gọi là bình quân thị trường toàn dải không điều kiện.

### 18.6. Trọng số exposure có thể không chỉ là số ngày

Một địa bàn có hàng trăm listings hoạt động, địa bàn khác có năm. Nếu muốn “requests trên mỗi listing-day có thể nhận đặt”, denominator nên là **verified eligible listing-days**, không phải market-open-days. Nếu muốn rate trên traffic, denominator có thể là verified eligible sessions hoặc impressions. Nhưng nếu denominator là 0, rate không xác định; không điền 0% để che no exposure.

## 19. Partial event data và late-arriving events

Trong thực tế, ngày incomplete có thể đã có **một số events**, nhưng chưa phải đầy đủ.

### 19.1. Trường hợp chỉ thấy một phần

Giả sử một ngày mở có:
- Shard A complete: 6 qualified requests.
- Shard B incomplete: chưa rõ count.
- Aggregate raw hiện có: **6**.
- Collector health: **PARTIAL**.

Khi đó:
- **Known lower bound** là 6 nếu dedup đã tin cậy và không có events cần loại sau.
- **Final metric value** vẫn **unknown**.
- Không gọi 6 là full count.
- Không gọi ngày có dương 6 là `OBSERVED_POSITIVE_COMPLETE` nếu tiêu chí chính đòi mọi shard đủ dữ liệu.

Có thể lưu `observed_partial_count=6` song song `metric_value=NULL` và `status=PARTIAL`. Bảng summary phải nêu rõ known total có tính partial hay không; trong case chính **70 chỉ gồm complete days**.

### 19.2. Late arrival theo event time

Giả sử request tạo ngày 04 lúc 23:50 địa phương nhưng collector nhận ngày 07. Dữ liệu ngày 04 có thể thay đổi khi backfill:
- `request_created_at` vẫn thuộc ngày 04.
- `ingested_at` dùng để kiểm tra as-of và watermark.
- Không đổi ngày request sang 07 chỉ vì khi ấy mới nhận.

Cần chính sách **event-time restatement** với version và cutoff. Một báo cáo chốt ngày 05 có thể là preliminary; báo cáo sau ngày 08 có thể cập nhật. Không được so preliminary 04 với finalized 07 rồi nói “nhu cầu tăng”.

### 19.3. Dữ liệu pending khác incident

Ví dụ business rule cho completed rental:
- Giao dịch được tạo ngày 04.
- Khách có 7 ngày để cancel/refund.
- Ngày 05 chưa đủ finality.
- Ngày 12 mới chốt, nếu các nguồn complete.

Giá trị chưa chốt ngày 05 là **PENDING**, không phải **outage**; cần hiển thị forecast/provisional nếu có, nhưng gắn nhãn. Sau cutoff, nếu vẫn thiếu mới điều tra như **UNKNOWN/INCOMPLETE**.

### 19.4. Bản ghi retroactive cancellation

Một completed order ngày 04 có thể bị retroactively reversed ngày 11. Nếu metric là **finalized valid orders by completion date**, số ngày 04 cần được **restate**. Nếu metric là **orders submitted by creation date**, sự kiện submit vẫn có thể tồn tại, nhưng booking completion là outcome khác.

Không chỉ chọn một cột `status` hiện tại và tự áp ngược lên mọi metric; phải ghi **event lifecycle và timestamp policy**.

### 19.5. Khi nào một ngày hoàn toàn không có row là true zero?

Cần đồng thời có:
1. Eligible/open theo service/market contract.
2. Đủ maturity/finality.
3. Nguồn events complete theo full date interval/shards.
4. Dedup/filter hợp lệ không bỏ nhầm events.
5. Không có canonical events thỏa điều kiện.
6. Metric là **flow count** có ý nghĩa zero khi không xảy ra sự kiện.

Chỉ khi sáu điều kiện được xác minh, absence trong canonical event table mới có thể được chuyển thành **0**.

## 20. Bảo vệ chuỗi lịch sử khi làm forecast hoặc kiểm định

### 20.1. Đóng dữ liệu theo từng as-of snapshot

Nếu ngày 04 được backfill sau một tuần, lịch sử trong warehouse mới nhất đã có giá trị mà dashboard tại thời điểm ngày 05 **chưa từng biết**. Để kiểm tra forecast đúng:
- Lưu data version/as-of.
- Tái tạo features **như đã có tại forecast origin**.
- Không dùng events late-arriving sau origin cho training validation ở origin đó.
- Kiểm tra walk-forward/time-series split theo thời gian, không shuffle ngẫu nhiên các daily rows.

### 20.2. Missingness indicator là một feature có thể hữu ích, nhưng nguy hiểm

Cột `source_incomplete` có thể giúp mô hình nhận biết rằng 0 chưa đáng tin. Tuy nhiên nếu nó chỉ được xác minh **sau** forecast time, đưa vào feature tạo **look-ahead leakage**. Cần biết khi nào health signal thực sự có sẵn.

Trong một số bài toán, việc model **demand latent** và **observation process** riêng là hợp lý hơn ép NULL thành số. Nhưng mô hình càng phức tạp không thể cứu thiếu identity, timezone hay metric contract sai.

### 20.3. Kiểm định giả thuyết không tự hợp lệ khi zero giả tạo

Nếu một A/B experiment chạy trên hai thị trường:
- Treatment có pipeline đầy đủ.
- Control mất 20% ngày peak nhưng được fill 0.

Chênh conversion hoặc requests không phản ánh thuần treatment effect. P-value nhỏ có thể chỉ cho thấy **measurement process khác nhau**, không phải sản phẩm tốt hơn. Cần data QA theo arm/time, unit of randomization, censoring và sample completeness trước mọi inference.

### 20.4. Khi missing có cấu trúc mùa vụ

Một hệ thống chỉ ghi events vào ngày làm việc. Nếu weekend thực sự đóng, đây là **structural exposure**, không phải random missing. Nếu weekend vẫn hoạt động nhưng collector nghỉ lịch, đây là **systematic missing**. Cả hai có thể tạo “thứ bảy/chủ nhật bằng 0” trong dữ liệu ngây thơ nhưng mang ý nghĩa hoàn toàn khác.

### 20.5. Diễn giải backfilled anomalies

Một spike sau backfill có thể do:
- Reprocessing toàn bộ sự kiện cũ.
- Đổi timestamp group.
- Sửa dedup.
- Nguồn refund finality.
- Phân phối lại events giữa các partitions.

Nên báo **change log và historical restatement**. Đừng so hai phiên bản của chuỗi mà không giải thích vì sao các điểm quá khứ thay đổi.

### 20.6. Không phải mọi tỷ lệ 0 đều là “không hoạt động”

Một metric rate có thể bằng 0 dù **nhiều cơ hội**:
- 100 requests hợp lệ nhưng 0 giao dịch từ những requests đó → conversion 0% nếu mature.
- 80 support tickets nhưng 0 giải quyết trong SLA → SLA pass 0%.
- 50 listings active nhưng 0 lượt xem → view rate 0 nếu tracking complete.

Đây là true zero **của tử số**, không phải “thị trường đóng”. Trong khi 0/0 không được đọc là 0%; **denominator exposure** là phần không thể thiếu của metric contract.

## 21. Bộ nguyên tắc đưa ra quyết định với time series không đầy đủ

### 21.1. Chọn câu hỏi trước khi xử lý NA

| Câu hỏi kinh doanh | Outcome | Cách nhìn closed/inactive/missing |
| --- | --- | --- |
| Có bao nhiêu yêu cầu hoàn tất trong 14 ngày lịch? | Tổng calendar requests | Ngày đóng có thể có zero nếu đã xác minh; ngày logging lỗi là unknown |
| Nhu cầu bình quân khi thị trường mở? | Requests/operating day | Loại structural closed khỏi mẫu; giữ true zero; unknown cần xử lý |
| Tỷ lệ ngày mở không có yêu cầu? | Zero-day rate | Denominator là open days; unknown không tự là zero |
| Bao nhiêu sessions chuyển thành yêu cầu? | Requests/eligible sessions | 0/0 undefined; thiếu numerator/denominator không tự là zero |
| Inventory còn bao nhiêu cuối ngày? | Active inventory stock | Snapshot missing không tự là 0 hay last value |
| Vì sao completed bookings giảm? | Completed bookings và funnel | Kiểm tra requests, supplier capacity, booking status và finality riêng |
| Campaign tăng yêu cầu không? | Incremental qualified requests | Cần đối chứng + đo lường đồng nhất; fill zero làm bias |
| Dự báo nhu cầu tuần sau? | Forecast conditional on availability | Calendar/health/maturity là features và gates, không thay unknown bằng 0 |

### 21.2. Khi thiếu dữ liệu, câu trả lời vẫn có thể hữu ích

Không cần từ bỏ mọi phân tích:
- Báo **observed total trên complete days**.
- Báo **coverage và unknown dates**.
- Báo **valid-day conditional mean**, không gọi thành full-period actual.
- Báo **logic bounds** hoặc sensitivity với cap có căn cứ.
- Báo diagnostic về event lag, service closure, source incident.
- Chỉ ra **dữ liệu cần backfill** và mức ưu tiên theo tác động quyết định.

Điều không nên làm là dùng một estimate tạm rồi **bỏ nhãn estimate/missing** khi gửi sang dashboard tài chính hoặc vận hành.

### 21.3. Khi nào cần dừng báo cáo?

Nên cân nhắc **BLOCK** nếu:
- Số liệu dùng cho thanh toán, compliance, KPI thưởng/phạt hoặc quyết định vốn lớn.
- Data coverage thấp và missing không ngẫu nhiên.
- Có zero được gán sai từ source outage.
- Không thống nhất metric/timezone giữa thị trường.
- Revenue source chưa chốt refund/finality.
- Ngày chưa launch bị báo như zero làm kéo tụt trend.
- Kết quả phụ thuộc mạnh vào cách điền unknown.
- Hệ thống không có evidence để phân biệt thiếu dữ liệu với không có hoạt động.

Trường hợp exploratory có thể báo **WARN** kèm coverage và giới hạn, miễn không trình bày như actual complete.

### 21.4. Mẫu báo cáo kết quả một trang

~~~text
TIME-SERIES DATA QUALITY / RENTAL REQUESTS
Period: 2026-11-01 .. 2026-11-14 inclusive
Local timezone: Asia/Ho_Chi_Minh
Unit: qualified requests per operating market-day
Data as-of: 2026-11-20 00:00 +07:00
Scope: synthetic single-market example

Calendar days:                      14
Verified non-operating (N/A):        2
Eligible operating days:           12
Complete operating days:           10
Incomplete operating days:          2
Verified zero days:                 3
Positive observed days:             7

Known valid-day requests:          70
Coverage:                       83.33%
Mean of complete open days:       7.00
Observed zero share of valid:    30.00%

Unknown dates:                Nov 04, Nov 09
Closed dates:                 Nov 03, Nov 10

Not safe to report:
  - Full-period actual request total
  - Exact mean over 12 open days
  - Exact full-period zero-day percentage
  - Causal trend / campaign impact

Next action:
  Backfill events; verify shards and watermark;
  reclassify days and restate series with version.
~~~

**Khuyến nghị có căn cứ** cần cho người đọc biết **tập dữ liệu nào đã quan sát đủ, tập nào chưa và phép tính nào chưa được phép kết luận**, thay vì chỉ cung cấp một đường biểu đồ liên tục không có khoảng trống.


## 22. Những sai lầm thường gặp khi làm sạch chuỗi thời gian

| Sai lầm | Vì sao có hại | Cách làm đúng |
| --- | --- | --- |
| **Ngày không có event row luôn là 0.** | Không phân biệt outage, closed và real inactivity | Calendar + health + maturity |
| **`NULL` đồng nghĩa 0.** | NULL có thể là unknown/pending/N/A | Giữ status và nguồn |
| **0 trong source luôn là số không thực.** | Có thể là sentinel missing của hệ thống cũ | Kiểm tra source schema |
| **Ngày mở nhưng không có request row được bỏ khỏi thống kê.** | Mất true zeros, nâng mean | Giữ ngày complete zero |
| **Ngày đóng được tính vào trung bình ngày mở.** | Mẫu số có ngày không exposure | Lọc đúng eligible days |
| **Ngày đóng lúc nào cũng phải là NULL.** | Total calendar bookings có thể có zero có căn cứ | Đặt metric contract theo câu hỏi |
| **Mọi loại NA đều điền cùng một giá trị.** | Gộp unknown/pending/structural N/A | Gắn `value_status` |
| **Một source complete đồng nghĩa mọi metric complete.** | Booking, requests, revenue có finality khác nhau | Metric-specific health |
| **Chỉ dùng `COUNT(*)` từ event table.** | Mất các ngày không events | Dựng date spine |
| **Dùng `COUNT(DISTINCT user_id)` thay requests.** | Đổi đơn vị metric | Count canonical request_id |
| **`COUNT(*)` trên bảng từ LEFT JOIN là số events.** | Đếm cả row date spine không match | Count event key đã dedup |
| **Lấy ngày từ `ingested_at`.** | Đẩy late events sang ngày nhận | Group theo event time |
| **Cắt UTC date rồi gắn timezone Việt Nam.** | Lệch các event quanh nửa đêm | Convert timezone rồi lấy date |
| **Gộp market dates theo một timezone chung bất kể vị trí.** | Lệch day boundary | Market-local day policy |
| **Không xem DST ở thị trường nước ngoài.** | Exposure hours có 23/25 giờ | Dùng timezone-aware intervals |
| **Ngày mới chưa đủ refund window ghi 0.** | Censoring dữ liệu chưa mature | `PENDING` |
| **Đếm raw webhook retries như nhiều events.** | Tăng giả count | Canonical ID/dedup |
| **Row trống do missing partition ghi zero.** | Tạo false inactivity | Ingestion QA và backfill |
| **Một shard complete là cả thị trường complete.** | Bỏ thiếu các shard khác | Watermark/completeness per unit |
| **Heartbeat mất vì có 0 events.** | Dựa vào chính metric để xác nhận metric | Health độc lập |
| **Thấy một số events partial rồi công bố count cuối.** | Coi lower bound là full actual | Gắn PARTIAL/UNKNOWN |
| **`fillna(0)` trước khi join calendar.** | Zero vô căn cứ | Phân loại trước, điền sau |
| **`AVG` mặc định bỏ NULL nên kết quả đã sửa đúng bias.** | Selection theo ngày complete | Báo denominator và missing mechanism |
| **Mean trên ngày positive được gọi mean trên ngày mở.** | Bỏ zero thật, nâng mean | Tách conditional mean |
| **Closed ngày nào cũng nghĩa là no customer demand.** | Kênh self-service có thể vẫn hoạt động | Xác minh channel/scope |
| **Inventory missing được coi hết hàng.** | Stock missing khác 0 stock | Xác minh snapshot |
| **Forward-fill request counts.** | Flow không giữ nguyên từ ngày trước | Không forward-fill flow tùy tiện |
| **Linear interpolation trên mọi chuỗi.** | Giả định trơn sai với intermittent counts | Chỉ nội suy khi model có căn cứ |
| **Missing do cao điểm được coi MCAR.** | Có thể bias theo demand | Điều tra cơ chế, sensitivity |
| **Anomaly giảm mạnh là nhu cầu sụt.** | Có thể là source outage | Data-quality gate trước business alert |
| **Thiếu dữ liệu một thị trường mà `SUM` region vẫn là actual total.** | SQL bỏ NULL, tạo lower bound | Region completeness check |
| **Bình quân tỷ lệ các market không trọng số.** | Thay estimand khi exposure khác | Ratio of sums/weight phù hợp |
| **Đếm 0/0 conversion thành 0%.** | Không có denominator exposure | Undefined/N/A, `NULLIF` |
| **Dùng một snapshot mới nhất để backtest dự báo cũ.** | Có late events của tương lai | As-of evaluation |
| **Không báo coverage khi chỉ có complete-case mean.** | Người đọc tưởng full period | Hiển thị valid/eligible/unknown |
| **Báo ước lượng imputed như data observed.** | Che uncertainty | Gắn observed/imputed label |
| **Tự đặt cap 20/ngày rồi gọi là statistical CI.** | Bound phụ thuộc giả định, không phải CI | Công bố nguồn cap/sensitivity |
| **Một lần dữ liệu hồi phục được gọi tăng trưởng.** | Backfill/restate tạo spike giả | Versioning và change log |
| **Áp một rule cho requests, MRR, support và revenue.** | Metrics có grain và finality khác | Contract từng metric |

### 22.1. Hỏi sáu câu trước khi thay NULL

1. **Tại sao ngày này nằm trong calendar?** Đúng market, đúng lifecycle và timezone chưa?
2. **Thị trường/listing có cơ hội phát sinh metric không?** Nếu không, là structural N/A hay calendar zero theo câu hỏi?
3. **Đã đến mốc chốt outcome chưa?** Hay còn pending/late events?
4. **Collector, shard và warehouse complete thật không?** Có chứng nhận độc lập hay chỉ “không thấy events”?
5. **Đơn vị metric có đúng không?** Events, unique users, sessions, subscriptions hay stock at snapshot?
6. **Nếu thay zero, tổng/mean/alert sẽ thay đổi thế nào?** Có bản ghi evidence và audit/restate không?

Chỉ sau khi có câu trả lời mới quyết định **0, NA, estimate hay loại khỏi population**.

### 22.2. Cách giải thích với người ra quyết định

Thay vì “ngày 04 không có giao dịch”, hãy viết đúng một trong các câu:
- “Ngày 04 **có 0 giao dịch được xác minh**, vì source đã chốt và không có order hợp lệ.”
- “Ngày 04 **chưa biết số giao dịch**, vì collector thiếu partition; cần backfill.”
- “Ngày 04 **không thuộc lịch hoạt động**, nên không dùng trong chỉ số mỗi ngày mở.”
- “Ngày 04 **chưa trưởng thành theo refund window**; sẽ chốt sau cutoff.”

Những câu này giúp marketing, vận hành và Finance đưa ra quyết định khác nhau, tránh xem **sự cố quan sát** là **thay đổi thực của nhu cầu**.

## 23. Bài tập độc lập: mười ngày và một lần backfill

*Bộ bài tập này **độc lập hoàn toàn** với bộ 14 ngày ở phần 4 và ví dụ hai thị trường ở phần 18. Không cộng các counts hoặc dates giữa các case.*

Một nhóm Product Analytics theo dõi **qualified rental requests/day** ở một thị trường giả định trong **01–10/10/2026** theo ngày địa phương `Asia/Ho_Chi_Minh`. Chỉ số đếm canonical `request_id` trong những ngày thị trường **mở**, sau khi loại bot/test/duplicates. Bảng nguồn event aggregate **chỉ có row ở những ngày có count dương**; phép xác minh completeness dựa trên **một nguồn collector-health độc lập**.

Tại thời điểm **11/10/2026 00:00 +07:00**, nhóm có dữ liệu sau:

| Ngày | Thị trường mở? | Pipeline state | Raw qualified requests | Ghi chú |
| --- | --- | --- | ---: | --- |
| **01/10** | Có | COMPLETE | **4** | Bản ghi dương |
| **02/10** | Có | COMPLETE | **—** | Không có request row; collector complete |
| **03/10** | Có | **INCOMPLETE** | **—** | Partition chưa được khôi phục |
| **04/10** | **Không** | CLOSED | **—** | Đóng theo lịch |
| **05/10** | Có | COMPLETE | **7** | Bản ghi dương |
| **06/10** | Có | COMPLETE | **10** | Bản ghi dương |
| **07/10** | Có | COMPLETE | **—** | Không có request row; collector complete |
| **08/10** | **Không** | CLOSED | **—** | Đóng theo lịch |
| **09/10** | Có | COMPLETE | **6** | Bản ghi dương |
| **10/10** | Có | COMPLETE | **3** | Bản ghi dương |

Trong case này, các ngày đã qua maturity cutoff cho metric requests; `INCOMPLETE` ngày 03 là **sự cố ingestion**, không phải pending. Các ngày đóng không có traffic qua kênh khác theo giả định của case, nhưng metric primary được định nghĩa **trên ngày mở**.

### Phần A — Phân loại

1. Những ngày nào là **verified zero**? Vì sao có thể khẳng định 0 dù không có row?
2. Ngày nào là **unknown/missing**? Nó có được tính như 0 không?
3. Ngày nào là **structural N/A** khi đo requests trên ngày mở?
4. Có bao nhiêu **calendar days**, **open days**, **complete open days**, **unknown open days** và **positive complete days**?
5. Nếu dịch vụ đóng nhưng self-service vẫn nhận requests, câu trả lời câu 3 có thay đổi thế nào?

### Phần B — Thống kê

6. Tính **tổng qualified requests được xác minh trên complete open days**.
7. Tính **coverage trên những ngày mở**, theo phần trăm.
8. Tính **mean requests trên complete open days**.
9. Tính **mean chỉ trên positive days**, và giải thích vì sao khác câu 8.
10. Tính **tỷ lệ ngày zero trên complete open days**.
11. Nếu tự điền ngày 03 là 0, mean trên cả 8 ngày mở sẽ thành bao nhiêu? Vì sao kết quả chưa phải actual mean?
12. Nếu tự điền cả ngày đóng và ngày thiếu bằng 0 rồi chia 10 ngày lịch, mean bằng bao nhiêu? Nó có trả lời metric primary không?
13. Trước khi backfill, hãy đưa ra **khoảng logic** của tỷ lệ true zero trên cả 8 ngày mở.
14. Trước khi backfill, hãy đưa ra khoảng logic của **tỷ lệ ngày mở có positive activity**.
15. Có thể kết luận chính xác **tổng requests trên cả 8 ngày mở** tại thời điểm 11/10 không? Nêu lower bound và vì sao chưa có upper bound hữu hạn từ dữ liệu đã cho.

### Phần C — Backfill thay đổi điều gì?

Ngày **15/10/2026**, sau khi khôi phục partition, source owner xác nhận:
- Ngày **03/10 có đúng 3 qualified requests** đã tạo trong ngày và bị ghi nhận muộn.
- Các nguồn đã được đối soát complete; ba request IDs này hợp lệ, không duplicate.
- Không có thay đổi đối với lịch open/closed và các ngày khác.

16. Sau backfill, ngày 03 được phân loại thế nào?
17. Tổng requests thực trên 8 ngày mở sau khi khôi phục là bao nhiêu?
18. Coverage và mean requests/open day mới là bao nhiêu?
19. Tỷ lệ true zero trên 8 ngày mở giờ bằng bao nhiêu?
20. Tỷ lệ ngày positive trên 8 ngày mở bằng bao nhiêu?
21. Nếu analyst không có `data_as_of` và chỉ so hai bản export ngày 11/10 với 15/10, vì sao có thể hiểu sai là traffic tăng?

### Phần D — Metric semantics và quyết định

22. Trong ngày 02/10, requests=0 và completed bookings=0. Tỷ lệ completed bookings/requests bằng **0%** hay **không xác định**? Nếu có 100 eligible sessions và 0 requests, requests/sessions là bao nhiêu?
23. Nếu ngày 03 có inventory snapshot missing nhưng requests đã backfill thành3, có được coi inventory=0 không?
24. Nếu một request được tạo lúc 23:55 ngày 03 giờ Việt Nam nhưng đến collector lúc 02:00 ngày 04, request được phân vào ngày nào?
25. Giải thích vì sao `fillna(0)` trực tiếp trên raw daily event table không đủ để xác nhận số không.
26. Nếu một chương trình marketing chạy vào ngày 03, có thể lấy bản export 11/10 có 0 records rồi kết luận chương trình không tạo yêu cầu không?
27. Nêu ba nguồn bằng chứng để xác minh zero và ba yếu tố có thể khiến ngày source thiếu **không ngẫu nhiên**.
28. Đề xuất ít nhất một cột status mà daily fact cần thêm ngoài numeric value, và lý do.
29. Viết đoạn báo cáo 5–7 câu về **tình trạng trước backfill** và **kết quả sau backfill**, tránh biến unknown thành zero.
30. Nếu muốn dự báo nhu cầu ngày tiếp theo, nên làm gì với ngày đóng và ngày incomplete thay vì điền tất cả 0?

+

## 24. Lời giải bài tập và diễn giải có kiểm chứng

### Đáp án phần A — Nhận diện trạng thái

**1.** Ngày **02/10 và 07/10** là **verified zero**:
- Thị trường mở, có cơ hội phát sinh yêu cầu.
- Collector/source được xác nhận **COMPLETE**.
- Không có canonical qualified request rows sau dedup và lọc nghiệp vụ.
- Ngày đã mature.

Vì vậy absence của events trong **hai ngày này** được diễn giải đúng là **0 requests**.

**2.** Ngày **03/10** là **UNKNOWN/INCOMPLETE** tại bản dữ liệu 11/10. Nó có thể có 0, một hoặc nhiều requests thật; không được tự gán 0 chỉ vì raw table không có row.

**3.** Ngày **04/10 và 08/10** là **STRUCTURAL_NA** trong metric “requests trên ngày thị trường mở”. Chúng là market-closed theo service calendar. Nếu chuyển sang metric “realized requests trên mọi ngày lịch” và nguồn xác nhận không có kênh khác, có thể biểu diễn count bằng 0 theo một contract khác; trong metric đang học chúng **không vào denominator open days**.

**4. Số ngày:**

| Loại | Số ngày |
| --- | ---: |
| Calendar | **10** |
| Open eligible | **8** |
| Complete open | **7** |
| Unknown open | **1** |
| Structural N/A | **2** |
| Verified zero | **2** |
| Observed positive | **5** |

Kiểm tra:

\[
10=2_{\mathrm{closed}}+1_{\mathrm{unknown}}
+2_{\mathrm{zero}}+5_{\mathrm{positive}}.
\]

**5.** Nếu vẫn nhận requests qua self-service, cờ đóng storefront có thể **không còn đồng nghĩa market không đủ điều kiện hoạt động** cho metric requests. Cần cập nhật service eligibility theo **kênh thực sự nhận yêu cầu**, xác minh event tracking và có thể phải đưa ngày 04/08 vào scope nếu vẫn đủ opportunity. Không được tự giữ N/A chỉ vì lịch văn phòng đóng.

### Đáp án phần B — Counts và mẫu số

**6. Tổng requests quan sát đủ:**

\[
S_{valid}=4+7+10+6+3
=\boxed{30}.
\]

Hai ngày complete zero đóng đúng 0; ngày 03 incomplete **không được tính là số 0 thật** trong full total. Tên đúng của 30 là **known requests trên complete open days**.

**7. Coverage:**

\[
Coverage
=\frac{7}{8}
=\boxed{87{,}5\%}.
\]

Không dùng \(7/10=70\%\) nếu mục tiêu là coverage trong những ngày mở.

**8. Mean trên ngày complete:**

\[
Mean_{complete\ open}
=\frac{30}{7}
\approx\boxed{4{,}29\text{ requests/ngày}}.
\]

Đây là complete-case descriptive mean, **chưa là full 8-day mean**.

**9. Mean positive-only:**

\[
Mean_{positive\ only}
=\frac{30}{5}
=\boxed{6}.
\]

Nó cao hơn 4,29 vì loại hai verified zero; không thể gọi 6 là **mean requests per complete operating day**.

**10. Observed zero share:**

\[
ZeroShare_{valid}
=\frac{2}{7}
\approx\boxed{28{,}57\%}.
\]

**11. Nếu sai lầm gán ngày 03 là 0:**

\[
Mean_{zero\ filled,\ open}
=\frac{30}{8}
=\boxed{3{,}75}.
\]

Không phải actual mean vì chưa có bằng chứng ngày 03 thật sự 0.

**12. Nếu gán cả closed/missing thành zero rồi chia 10:**

\[
Mean_{wrong\ calendar}
=\frac{30}{10}
=\boxed{3}.
\]

Đó không phải outcome primary **per operating day**. Nó còn giả định sai ngày 03 bằng0 nên cũng **chưa phải full-calendar actual** đáng tin.

**13. Logical zero-rate bounds trước backfill:**

Đã biết hai true zeros; ngày 03 có thể thêm 0 hoặc một ngày zero:

\[
ZeroRate_{all\ open}
\in\left[\frac{2}{8},\frac{3}{8}\right]
=\boxed{[25\%;37{,}5\%]}.
\]

**14. Positive-day-rate bounds:**

Năm ngày dương đã xác minh, ngày 03 có thể thêm một ngày dương:

\[
PositiveRate_{all\ open}
\in\left[\frac{5}{8},\frac{6}{8}\right]
=\boxed{[62{,}5\%;75\%]}.
\]

Hai khoảng logic phản ánh **trạng thái chưa biết của một ngày**, không phải sampling confidence intervals.

**15. Tổng 8 ngày mở tại 11/10:**

\[
TotalRequests_{open}\ge\boxed{30}.
\]

Nếu không có giới hạn đáng tin về số requests tối đa ngày 03, chưa có upper bound hữu hạn. Cần khôi phục partition hoặc có nguồn proxy/cap được kiểm toán. Không gọi 30 là full-period actual.

### Đáp án phần C — Sau khi backfill

**16.** Ngày **03/10** trở thành **OBSERVED_POSITIVE=3** sau khi source complete và ba canonical requests hợp lệ được xác nhận. Nó không phải ngày zero; trạng thái cũ `UNKNOWN` được **restate** với `data_as_of` mới.

**17. Tổng mới:**

\[
S_{8\ open}=30+3=\boxed{33}.
\]

**18. Coverage và mean:**

\[
Coverage_{new}=\frac{8}{8}=\boxed{100\%}.
\]

\[
Mean_{all\ open}
=\frac{33}{8}
=\boxed{4{,}125}.
\]

Bình quân **4,125** là kết quả của full 8 open days theo fixture đã khôi phục. Trước đó mean complete-case 4,29 không phải actual full period.

**19. Tỷ lệ true zero sau backfill:**

\[
ZeroRate_{new}=\frac{2}{8}
=\boxed{25\%}.
\]

**20. Tỷ lệ ngày positive sau backfill:**

\[
PositiveRate_{new}=\frac{6}{8}
=\boxed{75\%}.
\]

**21.** Nếu hai bản xuất không có `data_as_of`/change log, analyst có thể thấy tổng **30→33** rồi gọi “nhu cầu tăng”. Thực tế đó là **cùng kỳ 01–10/10**, nhưng source ngày 03 **được khôi phục** và request events được gắn ngược về ngày tạo. Đây là **data restatement**, không phải tăng trưởng sau ngày 11/10.

### Đáp án phần D — Ý nghĩa metric và vận hành

**22.** Ngày 02 có 0 requests và 0 bookings:

\[
ConversionRate=\frac{0}{0}
\]

là **không xác định** vì không có qualified requests làm mẫu số. Nếu ngày đó có 100 eligible sessions và 0 requests:

\[
RequestRate=\frac{0}{100}
=\boxed{0\%},
\]

giả sử cả hai nguồn đã complete và cùng scope. Đó là hai metrics với denominator khác nhau, không được thay 0/0 bằng 0%.

**23.** Không. Requests được backfill thành3 **không nói gì chắc về inventory snapshot**. Inventory là **stock metric** cần source trạng thái riêng; nếu API missing, vẫn là UNKNOWN. Không suy inventory=0 từ một nguồn khác hoặc gán last value mà không có state validity rule.

**24.** Request được nhóm vào **03/10 địa phương** theo `request_created_at`, không vào 04/10 chỉ vì `ingested_at` ngày 04. Nếu timestamp gốc lưu UTC, convert `Asia/Ho_Chi_Minh` trước khi lấy date.

**25.** `fillna(0)` từ raw event table không phân biệt:
- Không có request và data complete (zero thật).
- Không có row do pipeline incomplete (unknown).
- Thị trường closed/không eligible (N/A).
- Event chưa tới cutoff (pending).

Cần **date spine + eligibility calendar + source health/maturity + event dedup** trước khi gán zero.

**26.** Không. Ngày 03 campaign trùng với pipeline incident; 0 raw rows ở bản 11/10 không phải 0 qualified requests. Sau backfill đã biết **3 requests** ngày 03, nhưng **có 3 requests cũng chưa chứng minh campaign gây ra cả ba**; muốn đo incremental impact cần đối chứng và data QA đồng nhất giữa treatment/control.

**27. Ba nguồn xác nhận zero có thể dùng:**
- **Collector health, watermark, manifest/partition completeness** độc lập.
- **Service eligibility/calendar** xác nhận mở và có cơ hội nhận yêu cầu.
- **Canonical event source/ledger** hoàn chỉnh và dedup, hoặc API log đáng tin để đối soát.

Ba nguyên nhân khiến missing không ngẫu nhiên:
- Traffic peak khiến collector/shard quá tải.
- Một region/app version cụ thể lỗi logging trong thời gian campaign.
- Một loại user/network/channel bị chặn hoặc delayed nhiều hơn những loại khác.

Còn có seasonality, deployment, retry backlog hoặc schema rollout. Không được khẳng định MCAR chỉ vì missing số ngày ít.

**28.** Ít nhất nên có `value_status` (VERIFIED_ZERO, OBSERVED_POSITIVE, UNKNOWN, STRUCTURAL_NA, PENDING) và `source_as_of`. `value_status` cho biết một giá trị có được phép dùng trong phép tính không; `source_as_of` giúp hiểu vì sao kết quả cũ và mới khác nhau. Các cột `is_open`, `source_complete`, `maturity_cutoff`, `metric_version` cũng rất hữu ích.

**29. Báo cáo mẫu:**

> “Trong giai đoạn 01–10/10/2026, thị trường giả định mở **8/10 ngày** và đóng hai ngày theo lịch. Tại bản dữ liệu chốt 11/10, **7/8 ngày mở có dữ liệu complete**, ghi nhận **30 qualified requests** và hai ngày true zero; ngày 03 thiếu dữ liệu collector nên chưa thể công bố tổng requests đủ 8 ngày. Data coverage lúc đó là **87,5%**, bình quân quan sát **4,29 requests trên mỗi ngày mở complete**, không phải full-period mean. Sau khi khôi phục partition vào 15/10, ba requests ngày 03 được xác nhận và số liệu lịch sử được restate thành **33 requests** trên cả tám ngày mở. Coverage lúc này đạt **100%**, bình quân là **4,125 requests/ngày mở** và tỷ lệ true zero là **25%**. Sự khác biệt giữa hai bản xuất là **hoàn thiện dữ liệu quá khứ**, không tự là tín hiệu nhu cầu tăng hay hiệu quả chiến dịch. Các so sánh xu hướng tiếp theo nên dùng cùng snapshot/source version và xác minh dữ liệu của các kỳ đối chiếu.”

**30.** Để dự báo:
- Giữ true zeros vì chúng là quan sát thật về intermittent demand.
- Dùng **eligibility/closed-day calendar** làm feature hoặc chỉ forecast trên ngày có exposure nếu mục tiêu conditional on open.
- Giữ `INCOMPLETE` là missing, ưu tiên backfill; nếu cần mô hình, impute có căn cứ và gắn nhãn estimated.
- Dùng time-aware validation theo `as_of`, tránh dùng dữ liệu backfilled chỉ biết trong tương lai để giả lập forecast quá khứ.
- Báo uncertainty và kiểm tra missingness có liên quan traffic hay campaign không.

### Tự đối chiếu những khác biệt quan trọng

| Chỉ số | **Bản 11/10, chưa khôi phục** | **Bản 15/10, đã khôi phục** |
| --- | ---: | ---: |
| Calendar days | **10** | **10** |
| Eligible open days | **8** | **8** |
| Complete open days | **7** | **8** |
| Unknown open days | **1** | **0** |
| Structural N/A days | **2** | **2** |
| Verified zero days | **2** | **2** |
| Observed positive days | **5** | **6** |
| Requests của complete days | **30** | **33** |
| Coverage | **87,5%** | **100%** |
| Mean trên complete open days | **4,2857** | **4,1250** |
| Zero share trên complete days | **28,57%** | **25%** |
| **Tổng thực của tất cả 8 ngày mở** | **Chưa biết** | **33** |

Nhận xét: Mean complete-case lúc đầu **4,29** còn mean hoàn chỉnh sau backfill **4,125**; khác biệt không tự cho biết nhu cầu “giảm” vì denominator/observed population đã thay đổi. **Một nhãn trạng thái đúng quan trọng hơn một phép điền số đẹp.**


## 25. Checklist trước khi phân tích, báo cáo hoặc dự báo chuỗi thời gian

### A. Xác định đúng metric và population

- [ ] Câu hỏi kinh doanh ghi rõ cần total, mean trên ngày mở, rate hay growth.
- [ ] Grain chính xác: market × day, listing × day, user × day hoặc subscription snapshot.
- [ ] Metric là **flow count, stock, rate, cumulative** hay revenue, không dùng một rule chung.
- [ ] Có canonical ID để dedup events phù hợp (request, booking, user...).
- [ ] Có định nghĩa qualified/valid, bot/test/refund exclusions.
- [ ] Event time và ingestion time được lưu và phân biệt.
- [ ] Timezone và ranh giới ngày địa phương được xác định rõ.
- [ ] Khoảng phân tích dùng cửa sổ nửa mở và không đếm trùng mốc.
- [ ] Nếu phân tích đa thị trường, mỗi market có timezone/lifecycle/calendar phù hợp.
- [ ] Chốt từ ngày launch/eligible để không tạo zeros giả trước khi có sản phẩm.
- [ ] Xác định đơn vị exposure của rate: ngày mở, listing-day, session, account hay request.
- [ ] Mẫu số 0 được gắn undefined/N/A, không tự chuyển thành 0%.

### B. Phân biệt trạng thái trước khi xử lý số

- [ ] Có date spine liên tục từ calendar, không chỉ date từ event rows.
- [ ] Có service/market/listing eligibility độc lập với event count.
- [ ] Ngày **mở, complete, không có event** được phân loại **verified zero**.
- [ ] Ngày **mở, source incomplete** là **unknown**, dù raw events=0 hay có một phần dương.
- [ ] Ngày **chưa đủ maturity/finality** được đánh dấu **pending**.
- [ ] Ngày **đóng/chưa launch/không đủ điều kiện** được đánh dấu structural N/A theo metric.
- [ ] “Inactive despite opportunity” không bị trộn với “not eligible to be active”.
- [ ] Ngày đóng chỉ được chuyển thành calendar zero khi câu hỏi và bằng chứng cho phép.
- [ ] Raw sentinel zero/null/-1 được giải mã theo source schema.
- [ ] Không có ngày nào bị mất chỉ vì một `WHERE` sau LEFT JOIN.
- [ ] Zero và missing được phân biệt ngay cả khi cùng không có event row.
- [ ] Partial observed count không bị coi là final count.
- [ ] Một source complete không tự chứng nhận tất cả metrics complete.
- [ ] Đã có status và reason columns, không chỉ numeric metric value.
- [ ] Zero assignment có evidence: open + mature + source complete + no valid event.

### C. Kiểm tra data engineering và thời gian chốt

- [ ] Heartbeat/collector health độc lập với requests/events.
- [ ] Watermark vượt đủ cuối ngày địa phương của event-time window.
- [ ] Shard/partition/source manifest completeness được kiểm tra cho đúng market.
- [ ] Không có backlog, retry/dead-letter hay lỗi schema chưa xử lý.
- [ ] Events đã được dedup theo canonical business ID và version.
- [ ] Ngày có ingested-at muộn được gán theo **event-time** đúng metric.
- [ ] Có `data_as_of` và quy tắc historical restatement.
- [ ] Maturity/late-arrival và refund/finality được tính riêng theo metric.
- [ ] Có provenance, quality owner và source-version cho từng dữ liệu tổng.
- [ ] Dữ liệu không tự chuyển từ unknown sang zero vì chưa có records sau vài giờ.
- [ ] Nếu calendar row thiếu, đó là lỗi cần QA chứ không phải tự loại ngày.
- [ ] Cross-market joins tránh nhân bản market-day hoặc xóa market mất source.
- [ ] Không lấy `COUNT(*)` của raw webhook làm count của canonical requests.
- [ ] Những tiền lệ anomalous zeros được đối chiếu với nguồn kiểm toán phù hợp.

### D. Thống kê và phép tính

- [ ] Tổng “known complete-day count” không bị gọi là full-period actual khi còn unknown.
- [ ] Coverage có denominator là **eligible mature days** phù hợp.
- [ ] Báo riêng số calendar, open, complete, unknown, pending và N/A days.
- [ ] Mean valid-day dùng đúng số ngày complete, gồm true zeros.
- [ ] Mean positive-only được đặt tên là conditional positive-day mean.
- [ ] Không cộng unknown như 0 trong numerator và denominator mà không ghi assumption.
- [ ] Không tính structural N/A trong mẫu số per-operating-day.
- [ ] Với daily-calendar metric, việc gán closed=0 có căn cứ và được ghi rõ.
- [ ] Zero-day rate trên all open days chưa được gọi là exact nếu còn unknown.
- [ ] Có logical bounds hoặc sensitivity khi chưa khôi phục source và kết quả cần dùng.
- [ ] Bounds giới hạn bởi capacity/source evidence, không tự được gọi statistical CI.
- [ ] Không lấy AVG/MEAN bỏ NA để khẳng định đã giải quyết missing bias.
- [ ] Missingness theo market/weekday/campaign/traffic được xem xét.
- [ ] Nếu group lên week/month, status incomplete vẫn được giữ, không biến mất sau `SUM`.
- [ ] Khi cộng vùng, mọi unit cần thiết đã complete hoặc regional total bị gắn partial.
- [ ] Bình quân các subgroup dùng trọng số exposure theo estimand, không mean tùy tiện.
- [ ] Có kiểm tra consistency giữa daily totals và period-level ledger khi phù hợp.

### E. Visualization, mô hình và suy luận

- [ ] Biểu đồ dùng dấu đứt/gap hoặc ký hiệu rõ cho unknown, không nối giả mượt.
- [ ] True zero được giữ lại khi biểu diễn intermittent demand.
- [ ] Structural closure được vẽ/ghi nhận như exposure calendar, không hiểu là thiếu nhu cầu tự phát.
- [ ] Nếu nội suy/impute, có nhãn **estimated**, phương pháp, giả định và sensitivity.
- [ ] Flow counts không bị forward-fill vì cùng ngày trước có nhiều events.
- [ ] Stock metrics không bị mặc định 0 khi thiếu snapshot.
- [ ] Conversion 0/0 được ghi undefined; chỉ 0/n với n>0 mới là zero rate.
- [ ] Moving average nêu rõ cửa sổ calendar hay operating days và `min_periods`.
- [ ] Seasonality/weekday effects có xét lịch mở và missingness.
- [ ] Model anomaly có **data-quality gate** tách khỏi business drop alert.
- [ ] Forecast training giữ as-of knowledge và dùng time-based validation.
- [ ] Không có backfilled future data leak vào retrospective backtest.
- [ ] Kết luận campaign/A-B không dựa vào treatment/control khác data completeness.
- [ ] Có độ bất định/giới hạn diễn giải trước khi đề xuất chi phí hoặc thay chính sách.

### F. Báo cáo và hành động

- [ ] Kết quả nêu **đã biết**, **chưa biết**, **không áp dụng** và **chưa mature**.
- [ ] Có bảng coverage và danh sách ngày/source incident cần sửa.
- [ ] Những ngày true zero được kiểm tra như business anomaly nếu bất thường, không mặc nhiên data error.
- [ ] Data anomaly và business anomaly có nhãn/trách nhiệm xử lý khác nhau.
- [ ] Sự thay đổi giữa snapshots có change log, không gọi restatement là growth.
- [ ] Các KPI quan trọng có ngưỡng PASS/WARN/BLOCK/PENDING gắn với risk của quyết định.
- [ ] Dashboard không che số ngày unknown bằng số 0 mặc định.
- [ ] Những estimates imputed không bị trộn vào actual financial statements.
- [ ] Có kế hoạch backfill, đối soát và chốt số chính thức.
- [ ] Có owner, metric version, source và lịch kiểm tra lại.
- [ ] Có kết luận đủ cụ thể để người ra quyết định không suy sai từ đường chart.

**Ghi nhớ:** **Không có bản ghi** không đồng nghĩa **giá trị bằng 0**. Một ngày **đủ điều kiện hoạt động, quan sát hoàn chỉnh và không có sự kiện hợp lệ** là **số không thực**. Một ngày **đáng lẽ được đo nhưng pipeline không đầy đủ** là **giá trị thiếu/unknown**. Một ngày **ngoài phạm vi có cơ hội hoạt động** là **structural N/A** đối với metric theo ngày mở, dù có thể là zero cho một metric lịch khác nếu được xác minh. Một ngày **chưa đến mốc chốt** là **pending**. Trong **DATA_ANALYTICS**, phải giữ các trạng thái này cùng với calendar, source-health, timezone, event-time, as-of và denominator; chỉ khi đó việc tính trung bình, tìm xu hướng, kiểm định và dự báo mới dẫn tới **khuyến nghị có căn cứ**, thay vì diễn giải sự cố dữ liệu thành hành vi kinh doanh.
