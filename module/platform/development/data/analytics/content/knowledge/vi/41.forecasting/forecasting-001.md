# Xác định đối tượng, chân trời và tần suất cập nhật dự báo

“Tháng tới nhu cầu sẽ là bao nhiêu?” nghe giống một câu hỏi dự báo, nhưng chưa đủ để xây mô hình. **Nhu cầu của sản phẩm nào, ở đâu, tại bước nào của hành trình, đo bằng đơn vị gì?** “Tháng tới” là **28 ngày tiếp theo**, **tháng lịch** hay **bốn tuần làm việc**? Đội vận hành cần biết số yêu cầu **từng ngày** để bố trí ca hay phòng tài chính cần **tổng theo tháng** để lập ngân sách? Dự báo được **phát hành khi nào**, cập nhật hằng ngày hay chỉ khi có biến cố, và tới lúc cần quyết định thì dữ liệu mới nhất có thực sự sẵn chưa?

Nếu không khóa các câu trả lời ấy, một mô hình có điểm sai số thấp vẫn có thể **không giúp ra quyết định**. Ví dụ dự báo chính xác tổng **1.078 yêu cầu trong bảy ngày** nhưng không biết thứ Bảy có thể tới **194 yêu cầu**, doanh nghiệp có thể xếp quá ít người vào ngày cao điểm. Hoặc một dự báo “28 ngày tiếp theo” thay đổi cửa sổ sau mỗi lần chạy, nhưng người đọc lại so các tổng ấy như thể cùng kỳ cố định và kết luận nhu cầu đang tăng/giảm.

Trong chương **Dự báo** của module **DATA_ANALYTICS**, bài này hướng dẫn cách chuyển câu hỏi kinh doanh thành **forecast specification**: xác định **đối tượng được dự báo (target)**, **mức chi tiết (grain)**, **chân trời (horizon)**, **độ dài bước dự báo**, **tần suất phát hành/cập nhật**, **lúc dữ liệu có sẵn**, **quy tắc đánh giá**, **đầu ra phục vụ quyết định** và **ngưỡng hành động**. Python/pandas và SQL là công cụ khám phá, kiểm tra khả năng tái lập và lưu các phiên bản dự báo; **chọn đúng câu hỏi và hợp đồng dữ liệu** quan trọng hơn chọn thuật toán phức tạp.

Ví dụ xuyên suốt hoàn toàn **giả định**, gồm số **yêu cầu dịch vụ S được hệ thống chấp nhận thành công** ở hai vùng **Bắc và Nam** trong **28 ngày 02–29/11/2026**, đo theo **ngày địa phương Việt Nam**. Bốn tuần quan sát có tổng lần lượt **910, 952, 994, 1.036**, cộng **3.892 yêu cầu**. Tại mốc giả định **30/11/2026 00:00+07**, một quy tắc dự báo minh họa đưa ra **124 yêu cầu cho 30/11**, **1.078 cho 30/11–06/12** và **4.564 cho 30/11–27/12**. Đó là **đầu ra kịch bản theo quy tắc đơn giản**, **chưa phải dự báo đã được thẩm định trong hệ thống thật**.

> **Nguyên tắc:** đối tượng dự báo phải phù hợp **đơn vị quyết định**; horizon phải phù hợp **thời gian cần để hành động**; cadence phải phù hợp **tốc độ xuất hiện thông tin mới và chi phí đổi kế hoạch**. Tần suất lấy mẫu dữ liệu, tần suất tái huấn luyện, tần suất phát hành và tần suất chốt quyết định là **bốn khái niệm khác nhau**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển câu hỏi rộng thành **bản đặc tả dự báo** có target, grain, horizon, forecast origin, update cadence, đơn vị, đối tượng sử dụng và quyết định.
2. Phân biệt **nhu cầu tiềm ẩn**, yêu cầu được tiếp nhận, đơn hoàn thành, khách duy nhất, doanh thu và lợi nhuận để không dự báo nhầm outcome.
3. Chọn mức chi tiết **ngày × vùng × sản phẩm** thay vì tổng công ty khi cần phân ca theo khu vực.
4. Phân biệt **data sampling frequency**, **forecast step**, **forecast horizon**, **retraining cadence** và **decision cadence**.
5. Xác định **forecast origin**, **as-of**, thời gian trễ dữ liệu, cửa sổ lịch nửa mở và version.
6. Diễn giải chân trời **1 ngày, 7 ngày, 28 ngày**, phân biệt dự báo **tổng kỳ** với **chuỗi từng bước trong kỳ**.
7. Nắm sự khác nhau giữa **rolling horizon** và **fixed calendar period**, tránh so hai tổng trên hai cửa sổ khác nhau.
8. Tính một bộ số mô phỏng nhất quán **hai vùng × bốn tuần × bảy ngày** và kiểm tra cấp bậc region→total, day→week→28 ngày.
9. Dùng mức nền theo weekday và xu hướng đơn giản để minh họa dự báo cho tuần 5 và 28 ngày kế tiếp, không tuyên bố độ chính xác ngoài mẫu khi chưa đánh giá.
10. Phân biệt **point forecast** với **prediction interval/scenarios**; không tự gọi dải ±10% là CI 95%.
11. Hiểu cách horizon dài hơn làm tăng bất định và làm yếu khả năng dự báo sự kiện đột xuất.
12. Lựa chọn cadence theo **thời hạn mua nhân sự, thời gian tái bố trí ca, ngân sách và tính ổn định của kế hoạch**.
13. Nhận diện tác hại của **quá nhiều lần cập nhật**, drift do chỉnh số liệu và các bản dự báo không nhất quán.
14. Thiết kế **rolling-origin backtest** không sử dụng dữ liệu tương lai hoặc nhầm vintage đã sửa với dữ liệu có tại thời điểm dự báo.
15. Chọn đánh giá **MAE, WAPE, bias và interval coverage** theo horizon, vùng, ngày cao điểm và mục tiêu kinh doanh.
16. Thiết kế dữ liệu forecast output với khóa **model/version, origin, target date, region, horizon và quality status**.
17. Sử dụng **pandas, NumPy và SQL** để tạo chuỗi, tính baseline, sinh forecast, đối soát và lưu vintage.
18. Viết đề xuất dự báo phù hợp cho quản lý vận hành, marketing và tài chính, nêu **điều kiện chấp nhận và giới hạn**.

## 2. Bắt đầu từ quyết định, không phải mô hình

Một yêu cầu đúng nên trả lời: **Ai sẽ làm gì khác đi nếu biết con số dự báo?**

| Người ra quyết định | Việc phải làm | Thông tin cần biết | Forecast phù hợp |
| --- | --- | --- | --- |
| **Trưởng ca** | Bố trí người ngày mai và xử lý backlog. | Nhu cầu theo ngày/ca/vùng, công suất khả dụng, peak. | **1–7 ngày**, thường làm mới hằng ngày hoặc khi có sự cố. |
| **Quản lý nhân sự** | Sắp lịch tuần, đào tạo, thuê thời vụ. | Nhu cầu từng ngày trong 2–4 tuần, lead time đổi ca. | **7–28 ngày**, chốt lịch theo tuần, có thể phát hành bản cập nhật hằng ngày. |
| **Tài chính** | Lập ngân sách, chuẩn bị hạn mức. | Tổng khối lượng và chi phí theo tháng lịch/quý, các kịch bản. | **1–3 tháng hoặc dài hơn**, cập nhật theo chu kỳ ngân sách. |
| **Marketing** | Quyết định ngân sách/kênh chiến dịch. | Nhu cầu cơ sở chưa chiến dịch và cầu dự kiến có chương trình, theo kênh. | Theo lịch campaign, cần giả định/đo incremental effects riêng. |
| **Sản phẩm** | Điều chỉnh năng lực backend. | RPS, peak theo giờ, giới hạn tải, p95/p99 nếu có dữ liệu. | **Phút/giờ**, không đủ nếu chỉ lấy tổng yêu cầu/ngày. |

Một model dự báo đúng **tổng 28 ngày** có thể đủ cho ngân sách nhưng **không đủ** để bố trí ca thứ Bảy. Ngược lại forecast theo từng phút có thể đắt, nhiễu và không đáng cho quyết định thuê nhân sự có lead time một tháng.

### 2.1. Viết câu hỏi theo một cấu trúc

> “Tại forecast origin **T**, dự báo **metric M** ở grain **G**, cho các bước **T+1 đến T+H**, phát hành **cadence C**, phục vụ **quyết định D**, với dữ liệu chỉ có đến **as-of A** và chất lượng được xác minh theo **policy Q**.”

Ở bài:

> “Tại **30/11/2026 00:00+07**, dự báo **số yêu cầu dịch vụ S được tiếp nhận thành công**, cho **vùng Bắc và Nam, từng ngày**, trong **7 ngày 30/11–06/12**, tổng hợp thành tổng tuần; bản điều hành **phát hành hằng ngày**, lịch nhân sự **chốt theo tuần**, dùng dữ liệu đã xác minh đến **29/11**, phục vụ bố trí công suất.”

## 3. Xác định đối tượng dự báo: target là gì?

Trong một sản phẩm đặt dịch vụ có thể có:

~~~text
Nhu cầu tiềm ẩn (không quan sát hết)
       ↓
Mở trang / tìm kiếm / thử gửi
       ↓
Submit attempts (có thể thử nhiều lần)
       ↓
Accepted requests  ← TARGET của fixture
       ↓
Fulfilled jobs
       ↓
Completed & paid orders
       ↓
Recognized revenue / contribution
~~~

**Không thay một metric bằng metric khác chỉ vì dữ liệu dễ lấy:**

- `accepted_requests`: số yêu cầu **được server chấp nhận**, mỗi `request_id` duy nhất, theo `accepted_at`.
- `request_attempts`: số lần submit, **không nhất thiết** là số khách hay request distinct.
- `unique_requesting_accounts`: số account duy nhất có ít nhất một request; **không bằng số yêu cầu**.
- `completed_jobs`: phụ thuộc công suất và backlog, **không trực tiếp là demand**.
- `paid_orders`: phụ thuộc conversion/cancel/refund, khác accepted requests.
- `revenue`: phụ thuộc giá, hoàn/hủy và kỳ ghi nhận.

Nếu mục tiêu là **xếp lịch phục vụ**, accepted requests chỉ phù hợp khi một request tương ứng một workload unit. Nếu có request cần 15 phút và request khác cần 3 giờ, nên dự báo **workload-hours theo skill** hoặc dự báo số request **kèm phân phối thời gian xử lý**, không lấy job count làm công suất vô điều kiện.

### 3.1. Nhu cầu bị hạn chế tiếp nhận

Nếu khách không thể gửi khi lịch đầy, `accepted_requests` có thể bị **censored**; dự báo metric này có thể học **giới hạn công suất** thay vì nhu cầu thực. Trong fixture giả định mọi nhu cầu đủ điều kiện đều có thể gửi và được ghi. Khi triển khai cần đo `attempts`, “no slot available”, bỏ cuộc, lỗi API và retry để ước lượng latent demand nếu mục tiêu là cấp công suất.

## 4. Grain: cùng tổng số nhưng quyết định khác nhau

Tưởng tượng hôm nay có 200 yêu cầu, **vùng Bắc 140, vùng Nam 60**. Nếu nhân viên không thể di chuyển giữa vùng, dự báo duy nhất “200 toàn quốc” là **không hành động được**.

**Hợp đồng grain của fixture:** một dòng trên **`local_date × region × service_id=S`**; hai vùng Bắc/Nam, một loại dịch vụ S, đơn vị **distinct accepted request**.

| Grain | Khi nào phù hợp? | Cái gì có thể mất? |
| --- | --- | --- |
| **Công ty × tháng** | Ngân sách cấp cao. | Ngày cao điểm, vùng thiếu công suất. |
| **Công ty × tuần** | Báo cáo xu hướng và tổng tuần. | Phân bổ ngày/ca. |
| **Vùng × ngày** | Lịch nhân sự địa phương. | Peak theo giờ, skill. |
| **Vùng × giờ × skill** | Điều phối realtime. | Nhiễu, thiếu mẫu và chi phí dự báo tăng. |
| **Tài khoản cá nhân × ngày** | Cá thể hóa nếu thật sự cần và có quyền dùng dữ liệu. | Nhiều chuỗi thưa, vấn đề privacy và accuracy. |

**Không có quy tắc “grain càng nhỏ càng tốt”.** Càng nhỏ, dữ liệu có thể càng thưa/biến động; dự báo sum lại có thể không nhất quán. Chọn grain **thấp nhất cần cho quyết định**, kiểm tra sample support, rồi aggregate/reconcile.

## 5. Phân biệt bốn loại tần suất thường bị trộn

| Khái niệm | Ví dụ | Không đồng nghĩa |
| --- | --- | --- |
| **Data sampling frequency** | Quan sát metric **theo ngày**. | Không buộc model phải chạy mỗi ngày. |
| **Forecast step/frequency** | Dự báo **mỗi ngày tương lai**. | Không nhất thiết cập nhật mỗi ngày. |
| **Forecast issue/update cadence** | Phát hành dự báo **09:00 mỗi ngày**. | Không nhất thiết tái huấn luyện model mỗi ngày. |
| **Retraining cadence** | Fit tham số **mỗi tuần** hoặc khi drift. | Không nhất thiết thay quyết định đã chốt. |
| **Decision/planning cadence** | Chốt lịch người **chiều thứ Năm**, ngân sách **đầu tháng**. | Dự báo có thể đổi sau khi kế hoạch đã khóa. |

Một quy trình hợp lý có thể **tính dự báo mới mỗi sáng**, **retrain mỗi tuần**, nhưng **chốt lịch nhân sự một lần/tuần**; các cảnh báo đột xuất chỉ làm mở lại lịch khi vượt ngưỡng đã thỏa thuận.

### 5.1. Cập nhật liên tục có thể phản tác dụng

Nếu mỗi giờ lại đổi số lượng người theo forecast mới, chi phí thay ca/nhầm lịch và bất ổn nhân sự có thể lớn hơn lợi ích từ thông tin mới. Cần đo cả **forecast error** lẫn **cost of rescheduling** và **số lần đổi quyết định**.

## 6. Forecast origin, target date và as-of

**Forecast origin** là thời điểm dự báo được phát hành/khóa. **Target date** là ngày mà dự báo nhắm tới. **As-of** là thời điểm xác định dữ liệu nào đã được biết và đủ điều kiện sử dụng.

Fixture đặt:

- **Origin** \(T\): `2026-11-30T00:00:00+07:00`.
- **Historical window**: từ 02/11 tới hết 29/11, **28 ngày đầy đủ**.
- **Forecast day 1**: 30/11, theo ngày địa phương `[30/11 00:00, 01/12 00:00)`.
- **Horizon 7 ngày**: 30/11–06/12, nửa mở `[30/11, 07/12)`.
- **Horizon 28 ngày**: 30/11–27/12, nửa mở `[30/11, 28/12)`.
- **As-of** bằng origin với **giả định đặc biệt của fixture**: pipeline số accepted requests đã có thông tin đầy đủ cho ngày 29/11 ngay lúc 00:00, không có độ trễ nạp/revision.

**Giả định dữ liệu ngay tại 00:00 chỉ để làm phép tính rõ.** Trong production, nếu dữ liệu ngày trước chỉ hoàn tất lúc **04:00**, forecast lúc **00:00 không được dùng dữ liệu cuối ngày hôm trước**. Có thể chuyển origin sang sau 04:00 và dự báo **ngày kế tiếp đầy đủ**, hoặc tạo **nowcast** phần còn lại của ngày hiện tại sau khi trừ phần đã quan sát. Không dùng full-day future outcome như thể đã biết ở origin.

### 6.1. Phân biệt ngày target và ngày tạo bản ghi

Bản forecast phát hành 30/11 có thể dự báo 06/12; đến 01/12 lại phát hành bản mới **cũng dự báo 06/12**. Hai số không nhất thiết bằng nhau. Để đo update có ích hay gây nhiễu, phải lưu **cả hai vintages**, không overwrite số cũ.

## 7. Chân trời (horizon) là khoảng cách tới kết quả cần dự báo

Với origin \(T\), **lead \(h\)** (còn gọi là forecast step) là số kỳ từ origin tới target; **horizon \(H\)** là phạm vi các leads cần dự báo.

\[
\widehat y_{T+h\mid T},\qquad h=1,\dots,H.
\]

Với forecast theo **ngày**, \(h=1\) tương ứng **ngày 30/11** nếu origin là đầu ngày 30/11 và quy ước day-1 là ngày chưa xảy ra; \(h=7\) là **06/12**. Định nghĩa này phải ghi trong tài liệu để tránh nơi khác gọi day-0/day-1 khác nhau.

### 7.1. Forecast vector và forecast total

**Vector bảy ngày**:

\[
(\widehat y_{T+1\mid T},\ldots,\widehat y_{T+7\mid T}).
\]

**Tổng dự báo bảy ngày**:

\[
\boxed{\widehat Y_{7\mid T}=\sum_{h=1}^{7}\widehat y_{T+h\mid T}.}
\]

Hai sản phẩm dự báo khác nhau: tổng 1.078 có ích cho ngân sách, nhưng lịch nhân sự cần biết **mỗi ngày riêng**. Không tự chia 1.078/7 rồi cấp cùng công suất mỗi ngày nếu có weekday seasonality.

## 8. Chân trời nào phục vụ hành động nào?

| Chân trời | Câu hỏi | Đầu ra cần bàn giao | Rủi ro chính |
| --- | --- | --- | --- |
| **1 ngày** | Ngày mai (hoặc ngày còn lại) cần bao nhiêu capacity? | Daily total, split region/skill, peak band. | Data latency và biến cố intraday. |
| **7 ngày** | Tuần tới phân ca theo từng ngày ra sao? | Daily vector + tổng tuần + kịch bản. | Cuối tuần/weekday mix và lịch ca. |
| **28 ngày** | Cần nhân sự thời vụ/ngân sách bao nhiêu? | Tổng 4 tuần + daily/weekly profile + uncertainty. | Trend ngoại suy, lễ/chiến dịch chưa biết, drift. |
| **90 ngày** | Cần tuyển, mua thiết bị hay mở chi nhánh? | Scenario planning, dài hạn kèm giả định. | Regime changes, chiến lược mới. |

Độ chính xác **không nhất thiết giảm đều theo h** với mọi metric; ví dụ một ngày có sự kiện bất ngờ có thể rất khó, nhưng **tổng tuần** ít nhiễu hơn nhờ bù trừ. Tuy vậy, khi ngoại suy xa, **uncertainty về mức và cấu trúc nhu cầu thường tăng**, cần kiểm tra theo horizon cụ thể thay vì áp một con số accuracy chung.

## 9. Rolling horizon và fixed calendar horizon

**Rolling 7-day forecast**:

- Bản issue **30/11** dự báo **30/11–06/12**.
- Bản issue **01/12** dự báo **01/12–07/12**.
- Hai tổng thay đổi do **dữ liệu/ước lượng mới** *và* do **một ngày ra khỏi cửa sổ, một ngày bước vào**.

Nếu muốn đo **revision của dự báo cho cùng kỳ**, phải chọn **fixed target window** như `week_start=2026-11-30`, `week_end=2026-12-07` rồi so các vintage khác nhau của **cùng** tuần đó.

Ví dụ khác:

| Nhãn | Cửa sổ target | Có thể so trực tiếp hai total? |
| --- | --- | --- |
| Rolling H7 issue 30/11 | 30/11–06/12 | Chỉ so với total cùng cửa sổ. |
| Rolling H7 issue 01/12 | 01/12–07/12 | **Không** diễn giải chênh như model revision thuần túy. |
| Weekly forecast W5 issue 30/11 | 30/11–06/12 | Có, nếu forecast vintage sau vẫn hướng tới W5. |
| Weekly forecast W5 issue 02/12 | 30/11–06/12 | So được, nhưng là **nowcast phần đã qua + forecast phần còn lại**; phải ghi rõ. |

Đối với **tháng lịch 12/2026**, target là `[01/12/2026, 01/01/2027)`, **31 ngày**, không đồng nhất với **28 ngày 30/11–27/12** của fixture. Không ghi 28-day total là “dự báo doanh thu/tháng 12”.

## 10. Hợp đồng dữ liệu minh họa

| Trường | Giá trị/định nghĩa |
| --- | --- |
| **Service** | Dịch vụ S, một loại yêu cầu nhất quán. |
| **Regions** | Hai nhóm giả định **Bắc/Nam**, phân loại theo nơi **được phục vụ**, không đổi giữa kỳ. |
| **Target** | `accepted_requests` = số `request_id` duy nhất có server acceptance hợp lệ. |
| **Time grain** | Một hàng/`local_date × region × service_id`. |
| **Timezone** | `Asia/Ho_Chi_Minh`, UTC+07:00. |
| **History** | 28 ngày `[2026-11-02,2026-11-30)`, 4 tuần Mon–Sun. |
| **Opening forecast origin** | `2026-11-30 00:00+07`. |
| **Historical data availability** | Fixture giả định **zero-lag**, mọi ngày lịch sử `FINAL` ngay khi đóng. |
| **No future information** | Không sử dụng observed 30/11 trở đi làm input cho bản issue 30/11. |
| **Unit** | Yêu cầu/ngày; tổng tuần/tổng 28 ngày là **số yêu cầu**, không phải request/day. |
| **Canceled/completed** | Không trộn vào target; có thể là mục tiêu khác với mature window riêng. |
| **External events** | Không có campaign/holiday/outage nào được cài vào 4 tuần dữ liệu; sản phẩm thực cần lịch sự kiện. |
| **Forecast model** | Quy tắc weekday + mức tăng theo tuần, **dạy học**, không kiểm định production. |
| **Output level** | Daily × region → sum daily total → sum 7/28-day totals. |

### 10.1. Cẩn trọng với việc “đủ 28 ngày”

Một bảng có 28 dòng tổng company nhưng bị **thiếu 3 ngày cho vùng Nam** không phải lịch sử hoàn chỉnh để học region pattern. `COALESCE(missing_region,0)` có thể khiến forecast thấp giả. Cần tạo đủ **calendar × region** và đánh dấu `MISSING`, `TRUE_ZERO` hoặc `FINAL`, rồi chỉ tính khi data quality đạt ngưỡng.

## 11. Tạo bộ lịch sử: weekday profile và xu hướng

Fixture đặt mức nền mỗi thứ cho hai vùng:

| Thứ | Bắc (request/ngày) | Nam (request/ngày) | Tổng |
| --- | ---: | ---: | ---: |
| Hai | 60 | 40 | **100** |
| Ba | 65 | 45 | **110** |
| Tư | 70 | 50 | **120** |
| Năm | 75 | 55 | **130** |
| Sáu | 90 | 60 | **150** |
| Bảy | 100 | 70 | **170** |
| Chủ nhật | 80 | 50 | **130** |
| **Tổng một tuần mức gốc** | **540** | **370** | **910** |

Trong mô hình giả định, **mỗi tuần kế tiếp**:

- Mức Bắc trên **từng thứ tăng 4** requests/ngày.
- Mức Nam trên **từng thứ tăng 2** requests/ngày.
- Có nhiễu nhỏ theo ngày; **tổng nhiễu ở mỗi vùng trong mỗi tuần bằng 0** để dễ kiểm tra.

Với \(w=0,1,2,3\), \(j=0,\dots,6\) tương ứng Hai→CN:

\[
\begin{aligned}
y_{\mathrm{Bắc},w,j}&=b_{\mathrm{Bắc},j}+4w+\epsilon_{\mathrm{Bắc},w,j},\\
y_{\mathrm{Nam},w,j}&=b_{\mathrm{Nam},j}+2w+\epsilon_{\mathrm{Nam},w,j}.
\end{aligned}
\]

Vì tổng nhiễu theo tuần bằng 0:

\[
\mathrm{WeeklyTotal}(w)=910+7(4+2)w
=\boxed{910+42w}.
\]

**Không coi +42/tuần là quy luật kinh doanh đã được chứng minh.** Đây là trend **được tác giả cài vào dữ liệu giả định**; trong tình huống thật cần ước lượng, backtest, xem ngày lễ và giới hạn ngoại suy.

## 12. Bảng đủ 28 ngày: hai vùng và tổng

Đơn vị: **distinct accepted requests/ngày**. Các số được tạo bằng weekday base, weekly trend và nhiễu nhỏ có tổng 0 mỗi vùng/tuần.

| Ngày | Thứ | Tuần | Bắc | Nam | Tổng |
| --- | --- | ---: | ---: | ---: | ---: |
| **02/11** | Hai | 1 | 60 | 40 | **100** |
| **03/11** | Ba | 1 | 67 | 44 | **111** |
| **04/11** | Tư | 1 | 68 | 52 | **120** |
| **05/11** | Năm | 1 | 76 | 53 | **129** |
| **06/11** | Sáu | 1 | 89 | 61 | **150** |
| **07/11** | Bảy | 1 | 103 | 71 | **174** |
| **08/11** | CN | 1 | 77 | 49 | **126** |
| **09/11** | Hai | 2 | 66 | 40 | **106** |
| **10/11** | Ba | 2 | 68 | 49 | **117** |
| **11/11** | Tư | 2 | 75 | 51 | **126** |
| **12/11** | Năm | 2 | 77 | 58 | **135** |
| **13/11** | Sáu | 2 | 96 | 60 | **156** |
| **14/11** | Bảy | 2 | 101 | 72 | **173** |
| **15/11** | CN | 2 | 85 | 54 | **139** |
| **16/11** | Hai | 3 | 67 | 45 | **112** |
| **17/11** | Ba | 3 | 76 | 49 | **125** |
| **18/11** | Tư | 3 | 78 | 52 | **130** |
| **19/11** | Năm | 3 | 81 | 61 | **142** |
| **20/11** | Sáu | 3 | 97 | 63 | **160** |
| **21/11** | Bảy | 3 | 110 | 75 | **185** |
| **22/11** | CN | 3 | 87 | 53 | **140** |
| **23/11** | Hai | 4 | 73 | 48 | **121** |
| **24/11** | Ba | 4 | 75 | 49 | **124** |
| **25/11** | Tư | 4 | 84 | 57 | **141** |
| **26/11** | Năm | 4 | 87 | 60 | **147** |
| **27/11** | Sáu | 4 | 99 | 66 | **165** |
| **28/11** | Bảy | 4 | 113 | 75 | **188** |
| **29/11** | CN | 4 | 93 | 57 | **150** |

### 12.1. Tổng tuần và tổng 28 ngày

| Tuần | Cửa sổ | Bắc | Nam | Tổng |
| --- | --- | ---: | ---: | ---: |
| **W1** | 02–08/11 | **540** | **370** | **910** |
| **W2** | 09–15/11 | **568** | **384** | **952** |
| **W3** | 16–22/11 | **596** | **398** | **994** |
| **W4** | 23–29/11 | **624** | **412** | **1.036** |
| **Cả 28 ngày** | 02–29/11 | **2.328** | **1.564** | **3.892** |

Hai phép đối soát:

\[
2328+1564=\boxed{3892}
\]

và

\[
910+952+994+1036=\boxed{3892}.
\]

Nếu hai tổng không khớp, kiểm tra `region_id` bị thiếu/duplicate, timezone, ngày trong lịch, join nhiều sự kiện và quy tắc distinct requests.

## 13. Đừng suy chân trời bằng cách nhân trung bình toàn kỳ

Mean 28 ngày:

\[
\bar y_{\mathrm{28d}}=\frac{3892}{28}
=\boxed{139\text{ requests/ngày}}.
\]

Nếu lấy \(139\times7=\boxed{973}\) để dự báo tuần 5, sẽ **bỏ xu hướng tăng theo tuần**; quy tắc minh họa có weekday/trend cho **1.078**, cao hơn naive mean 105 requests.

Mean của W4:

\[
1036/7=\boxed{148\text{ requests/ngày}}.
\]

Lấy 148×7 = **1.036** bằng việc giả định **tuần sau lặp y nguyên tổng tuần 4**. Đây là một **seasonal-naive tổng tuần** hợp lệ để làm benchmark, nhưng khác với kịch bản +42/tuần. Sự khác nhau của forecast **không phải phép tính sai** mà là khác **giả định về xu hướng**.

## 14. Quy tắc dự báo minh họa: tuần 5 và các tuần tiếp

Để minh họa một **forecast specification** nhất quán, giả định cho mỗi ngày tương lai:

\[
\begin{aligned}
\widehat y_{\mathrm{Bắc},w,j}&=b_{\mathrm{Bắc},j}+4w,\\
\widehat y_{\mathrm{Nam},w,j}&=b_{\mathrm{Nam},j}+2w,
\end{aligned}
\qquad w=4,5,6,7.
\]

Ở tương lai đặt nhiễu kỳ vọng bằng **0**. Đây là **quy tắc kịch bản** theo mô hình tạo fixture, không phải công thức đã ước lượng/được xác thực bằng thử nghiệm thật.

**Tuần 5**: 30/11–06/12/2026, \(w=4\):

| Ngày | Thứ | Dự báo Bắc | Dự báo Nam | Dự báo tổng |
| --- | --- | ---: | ---: | ---: |
| **30/11** | Hai | 76 | 48 | **124** |
| **01/12** | Ba | 81 | 53 | **134** |
| **02/12** | Tư | 86 | 58 | **144** |
| **03/12** | Năm | 91 | 63 | **154** |
| **04/12** | Sáu | 106 | 68 | **174** |
| **05/12** | Bảy | 116 | 78 | **194** |
| **06/12** | CN | 96 | 58 | **154** |
| **Tổng H7** | | **652** | **426** | **1.078** |

Từ đó:

\[
\boxed{\widehat y_{h=1}=124}
\]

và

\[
\boxed{\widehat Y_{H=7}=124+134+144+154+174+194+154=1078}.
\]

Về weekly planning:

\[
\frac{1078-1036}{1036}\approx\boxed{+4{,}05\%}
\]

so với **tuần 4 đã quan sát**. Đây là **mức chênh point scenario**, không phải tăng trưởng sẽ chắc chắn xảy ra.

## 15. H7 total không đủ cho phân ca

Dự báo **trung bình ngày tuần 5**:

\[
1078/7=\boxed{154\text{ requests/ngày}}.
\]

Nhưng **thứ Bảy 05/12** là đỉnh **194 requests**, cao hơn trung bình 40.

Giả sử mỗi nhân viên-ca có **25 slots xử lý hiệu dụng/ngày**, một accepted request cần một slot, tất cả các slot có thể dùng chung trong pool và muốn giữ **buffer năng lực 15%**:

\[
\mathrm{RequiredCapacity}_{\mathrm{Sat}}
=194(1+0{,}15)=\boxed{223{,}1\text{ slots}}.
\]

Số nhân viên-ca nguyên tối thiểu:

\[
\left\lceil223{,}1/25\right\rceil
=\boxed{9\text{ nhân viên-ca}}.
\]

Nếu chỉ lấy mean 154×1,15/25 rồi làm tròn lên sẽ được **8 nhân viên-ca**, **không đủ** đáp ứng kịch bản peak 194 với cùng buffer. Tất cả chi phí và yêu cầu buffer trong đoạn này là **giả định minh họa**, không phải chính sách chuẩn cho mọi doanh nghiệp.

### 15.1. Không gộp pool không thể thay thế

Ngày thứ Bảy dự báo **Bắc 116, Nam 78**. Nếu nhân sự **không thể chuyển giữa vùng**, sau buffer 15%:

- Bắc: \(\lceil116(1,15)/25\rceil=\boxed{6}\) người.
- Nam: \(\lceil78(1,15)/25\rceil=\boxed{4}\) người.
- **Tổng hai pool không thay thế được = 10 người**, khác 9 người nếu mọi capacity thực sự dùng chung.

Đây là ví dụ vì sao phải dự báo **đúng đối tượng/vùng** trước khi tổng hợp; sự thay thế tài nguyên là **ràng buộc vận hành**, không chỉ là phép cộng số học.

## 16. Dự báo 28 ngày: tổng và cấu trúc bên trong

Quy tắc ngoại suy mỗi tuần tăng **+28 Bắc và +14 Nam**, tức **+42 toàn bộ**:

| Tuần tương lai | Cửa sổ | Dự báo Bắc | Dự báo Nam | Tổng tuần |
| --- | --- | ---: | ---: | ---: |
| **W5** | 30/11–06/12 | **652** | **426** | **1.078** |
| **W6** | 07–13/12 | **680** | **440** | **1.120** |
| **W7** | 14–20/12 | **708** | **454** | **1.162** |
| **W8** | 21–27/12 | **736** | **468** | **1.204** |
| **Tổng H28** | **30/11–27/12** | **2.776** | **1.788** | **4.564** |

Đối soát:

\[
1078+1120+1162+1204=\boxed{4564},
\]

\[
2776+1788=\boxed{4564}.
\]

Và ngày **30/11–06/12** của H28 **phải trùng** H7 được phát hành **cùng origin và cùng model version**; nếu hai file dự báo dùng các quy tắc/vintage khác nhau, cần hiển thị source/version, không âm thầm tuyên bố nhất quán.

### 16.1. Không gọi 4.564 là “tháng 12”

H28 có **ngày 30/11**, không có 28–31/12. Tài chính muốn cả **tháng 12 lịch** phải có một forecast riêng `[01/12/2026, 01/01/2027)`, gồm 31 ngày, rồi có thể đối chiếu với ngân sách kế toán. Dự báo nhu cầu theo 28 ngày **không tự đổi thành doanh thu tháng** bằng cách nhân AOV.

## 17. Bản đặc tả tối thiểu nên chốt trước mô hình

Một bản Forecast Spec có thể lưu dưới dạng bảng:

| Thuộc tính | Ví dụ cho dự báo vận hành |
| --- | --- |
| **Business owner** | Trưởng vận hành hai vùng. |
| **Forecast target** | Số `accepted_requests` sau dedup. |
| **Scope** | S, Bắc/Nam; loại trừ thử nghiệm nội bộ và invalid requests. |
| **Observation unit** | `request_id`; theo `accepted_at`. |
| **Aggregation grain** | `local_date × region`. |
| **Timezone** | `Asia/Ho_Chi_Minh`, date bucket nửa mở. |
| **Issue origin** | 00:00 mỗi ngày trong fixture zero-lag; production theo SLA nạp dữ liệu. |
| **Primary horizon** | 7 ngày, daily vector và total. |
| **Secondary horizons** | H1 theo daily; H28 cho nhân sự/ngân sách. |
| **Refresh cadence** | Daily publish; retrain weekly nếu đủ dữ liệu và kiểm định. |
| **Decision cutoff** | Chốt lịch theo tuần; chỉ mở lại nếu breach guardrail. |
| **Forecast output** | Point, prediction quantiles nếu hiệu chỉnh hợp lệ, scenarios, owner/version. |
| **Evaluation** | Rolling-origin WAPE/MAE/bias, peak-day error, by-region, stability. |
| **Fallback** | Seasonal-naive theo thứ hoặc tuần gần nhất khi nguồn/model lỗi. |
| **Quality gate** | Dữ liệu đủ, không duplicate, không future leakage, reconcile totals. |

Spec là **hợp đồng giữa analyst và người ra quyết định**. Nếu marketing muốn forecast chiến dịch nhưng vận hành cần base demand không có campaign, phải **phân biệt hai target/scenario** thay vì đưa một số vào cả hai bảng.

## 18. Lead time hành động quyết định horizon hiệu quả

Một dự báo 1 ngày có thể rất chính xác nhưng **vô ích** nếu doanh nghiệp cần **14 ngày để thuê người**. Ngược lại một dự báo 90 ngày có thể không đủ chi tiết để đổi lịch ngày mai.

Ví dụ:

- **Mua thêm máy/thiết bị**: cần đặt hàng trước 60 ngày → nên dự báo và kiểm tra rủi ro **horizon ≥60 ngày**.
- **Đổi ca nội bộ**: cần báo trước 3 ngày → forecast có tác dụng nếu target còn cách **ít nhất 3 ngày** hoặc có sẵn buffer.
- **Mở ca overtime**: thông báo trước 8 giờ → forecast hourly có thể hữu ích nếu liên tục cập nhật.
- **Chi tiền marketing**: cần phê duyệt ngân sách trước 4 tuần → H28 là cơ sở, nhưng cần tách campaign demand khỏi base.

**Không phải horizon càng dài càng hay.** Chọn horizon từ **lead time và độ linh hoạt của quyết định**, sau đó chọn granularity phù hợp.

## 19. Tần suất update: chọn theo giá trị thông tin mới

Một lịch vận hành có thể như sau:

| Hoạt động | Cadence minh họa | Dữ liệu mới cần thiết |
| --- | --- | --- |
| **Data QA** | Hằng ngày sau data-close. | Request completeness, dedup, timezone, outage logs. |
| **Publish H1/H7/H28** | Một lần/ngày khi đủ dữ liệu. | Actuals mới, event calendar được biết ở origin. |
| **Re-estimate parameters** | Một lần/tuần nếu mẫu đủ. | Ảnh hưởng seasonality/trend, out-of-sample error. |
| **Staffing lock** | Hằng tuần trước ngày đổi ca. | Bản forecast đã duyệt + constraints. |
| **Event-driven refresh** | Chỉ khi campaign lớn, sự cố, thay đổi capacity hoặc drift được xác minh. | Quy tắc escalations và source evidence. |
| **Business review** | Hằng tháng. | Bias theo horizon, chi phí kế hoạch, cải tiến. |

Đây là **đề xuất thiết kế**, không phải luật phải chạy mô hình hằng ngày. Một dự báo sản lượng ổn định theo tháng có thể chỉ cần cập nhật hằng tuần, trong khi traffic online cần intraday nowcasting. Tần suất tối ưu nên được chọn bằng **backtest gắn chi phí quyết định**, không chỉ bằng cảm giác “càng mới càng tốt”.

## 20. Update forecast khác retraining model

Ở ngày \(T\), có thể:

1. **Inference/refresh:** giữ model parameters, đưa actual gần nhất và lịch mới vào để tạo forecast.
2. **Retrain:** ước lượng lại parameters từ dữ liệu đã mature (có thể thay seasonal patterns).
3. **Recalibrate intervals:** cập nhật ước lượng phân phối sai số theo horizon/segment.
4. **Republish:** xuất bản lại report từ dữ liệu/forecast **không đổi**, nhưng thay giao diện; cần phân biệt với actual revision.

**Không** gọi mọi lần ấn “Refresh dashboard” là mô hình vừa học thêm dữ liệu. Nên log `model_version`, `training_cutoff`, `data_vintage`, `forecast_origin` và `issued_at`. Khi audit số dự báo sai, mới biết **do mô hình đổi, input sửa hay thông tin mới**.

### 20.1. Vấn đề update liên tục

Nếu forecast nhu cầu thứ Sáu là 200, rồi 198, 203, 195 trong bốn lần chạy, lịch nhân sự đổi theo mỗi lần có thể tăng overtime/cost. Đặt **hysteresis**: chỉ mở lại kế hoạch nếu thay đổi forecast vượt ngưỡng **và** giá trị kinh tế đủ lớn; các ngưỡng phải được business owner phê duyệt.

## 21. Quy tắc phát hành khi dữ liệu trễ hoặc bị chỉnh sửa

Trong production, một request gửi ngày 29/11 có thể xuất hiện trong warehouse ngày 30/11 hoặc bị dedup lại ngày 02/12. **Actual của một ngày** có thể có nhiều **vintage**.

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `event_time` | 29/11 22:15+07 | Khi request thật được chấp nhận. |
| `ingested_at` | 30/11 01:30+07 | Khi pipeline biết đến bản ghi. |
| `local_date` | 29/11 | Ngày outcome thuộc về. |
| `as_of` | 30/11 00:00+07 | Snapshot lúc model dự báo. |
| `maturity_status` | `PROVISIONAL` hoặc `FINAL` | Có đủ dữ liệu để làm actual target chưa? |
| `revision_id` | v1/v2 | Bản đối soát mới thay số đã công bố. |

Với ví dụ trên, bản ghi ingested 01:30 **không được đưa vào forecast phát hành 00:00**. Nếu pipeline còn late data, phải đặt:

- **Training cutoff** lùi theo watermark, hoặc
- **Nowcasting adjustment** cho dữ liệu chưa đủ và gắn nhãn provisional, hoặc
- Chuyển **issue time** đến sau khi hoàn tất, hoặc
- Dùng dữ liệu gần realtime từ nguồn đủ tin cậy khác.

Không dùng bản final sửa sau 2 ngày để tái chạy backtest cho origin trước đó rồi tự báo forecast accuracy tốt hơn thực tế.

## 22. Forecast vintage: không overwrite bản cũ

Một bản ghi forecast nên có khóa:

\[
(\text{forecast\_origin},\ \text{target\_date},\
\text{service},\ \text{region},\ \text{model\_version},\
\text{scenario},\ \text{quantile}).
\]

Còn `issued_at`, `training_cutoff`, `data_as_of`, `quality_status` là thuộc tính audit. Nếu cùng khóa được phát lại theo cùng origin/model do correction, cần **`revision_id` hoặc `issue_id`** để không ghi đè lịch sử.

Một bảng minh họa **độc lập, chỉ diễn giải version**, không phải số quan sát mới của fixture:

| Issue time | Target cố định 05/12 | Forecast | Điều biết tại issue |
| --- | --- | ---: | --- |
| 30/11 | 05/12 | 194 | Dựa trên dữ liệu qua 29/11 và giả định không biến cố. |
| 02/12 | 05/12 | 208 | Có thêm thông tin chương trình cuối tuần được công bố. |
| 04/12 | 05/12 | 202 | Có thông tin đăng ký đầu tuần và capacity thực. |

Đây là **ba forecast vintages** cùng target date, **không phải ba actuals**. Nếu không lưu bản 194, người quản lý không thể phân tích khả năng dự báo lead dài so với lead ngắn và mức độ ổn định.

## 23. Forecast reconciliation: từ vùng tới tổng

Với forecast có **hai vùng không giao nhau**, yêu cầu:

\[
\boxed{
\widehat y_{\text{Total},t}
=\widehat y_{\text{Bắc},t}+\widehat y_{\text{Nam},t}.
}
\]

Và:

\[
\boxed{
\widehat Y_{\mathrm{H7}}
=\sum_{t=1}^{7}\widehat y_{\text{Total},t}.
}
\]

Trong tuần 5: Bắc **652** + Nam **426** = **1.078**. Tổng 28 ngày: Bắc **2.776** + Nam **1.788** = **4.564**.

### 23.1. Khi dùng forecast độc lập ở nhiều cấp

Model top-level có thể cho total **1.090**, hai model region cho **652+426=1.078**. Không âm thầm dùng 1.090 trong báo cáo CFO và 1.078 trong lịch nhân sự như thể cùng một forecast. Có ba cách:

- **Bottom-up:** dự báo region rồi sum lên.
- **Top-down:** dự báo tổng rồi phân bổ theo tỷ trọng được ước lượng.
- **Reconciliation** (ví dụ constrained/MinT khi đủ dữ liệu): điều chỉnh cùng lúc để forecast coherent.

Cần xem **accuracy sau reconciliation** chứ không mặc định cộng chi tiết luôn tốt hơn. Với target là **count**, point forecasts có thể là số thập phân và tổng sau rounding dễ lệch; chọn quy tắc phân bổ integer hợp lệ.

## 24. Horizon dài làm thay đổi mức bất định và cách báo cáo

Không chỉ báo một point:

| Horizon | Point scenario | Điều cần thêm trước quyết định |
| --- | ---: | --- |
| **H1 (30/11)** | **124** | Prediction interval 1d đã calibration, lỗi peak. |
| **H7 (30/11–06/12)** | **1.078** | Phân phối tổng tuần, uncertainty ngày peak, by-region. |
| **H28 (30/11–27/12)** | **4.564** | Scenario về trend, calendar, capacity, lead time và khoảng dự báo. |

**Prediction interval** trả lời vùng mà **giá trị thật** có thể rơi vào dưới một mô hình xác suất đã kiểm tra. **Confidence interval** cho một tham số hoặc kỳ vọng thống kê là câu hỏi khác; **scenario ±10%** chỉ là kịch bản, **không có coverage 80/95%** nếu chưa ước lượng phân phối.

### 24.1. Ví dụ stress test không mang xác suất

Với point H7 1.078:

\[
\mathrm{LowScenario}=1078(1-10\%)=\boxed{970{,}2},
\]

\[
\mathrm{HighScenario}=1078(1+10\%)=\boxed{1185{,}8}.
\]

Các tổng thập phân là **expected counts theo giả định tỷ lệ**; khi cấp lịch người nên làm tròn theo policy, rồi kiểm lại công suất/chi phí. **Không được** ghi “[970,1186] là CI 95%”.

## 25. Đánh giá theo horizon thay vì một điểm accuracy duy nhất

Một mô hình có thể tốt ở **H1** nhưng bias mạnh ở **H28** do trend ngoại suy. Một mô hình khác có thể dự báo **tổng tuần** khá tốt vì sai số ngày bù trừ, nhưng thường **dự báo thấp ngày peak** khiến SLA thất bại.

Nên báo riêng:

| Chiều | Metric | Câu hỏi |
| --- | --- | --- |
| **Lead day h** | MAE/bias theo h=1…28 | Mất chính xác nhanh ở bước xa nào? |
| **Horizon total** | Error của tổng H7/H28 | Tổng ngân sách có lệch không? |
| **Region** | WAPE/MAE Bắc, Nam | Có bias ở một vùng? |
| **Day of week** | Peak-day absolute error, weekend WAPE | Dự báo thiếu người thứ Bảy? |
| **Quantile** | Coverage và width | Dải dự báo có đúng mức rủi ro? |
| **Forecast stability** | Revision size, số lần đổi kế hoạch | Refresh có gây “forecast churn”? |
| **Decision outcome** | Overtime, backlog, SLA, cost | Forecast tốt có giúp hành động tốt hơn? |

### 25.1. Công thức đánh giá

\[
\mathrm{MAE}=\frac{1}{n}\sum_i|y_i-\widehat y_i|,
\]

\[
\mathrm{WAPE}=\frac{\sum_i|y_i-\widehat y_i|}
{\sum_i y_i},\quad\sum_i y_i>0,
\]

\[
\mathrm{Bias}=\frac{1}{n}\sum_i(\widehat y_i-y_i).
\]

Trong bài chọn **bias forecast−actual**: âm là mô hình **dự báo thấp**. Mọi nhóm báo cáo phải ghi rõ quy ước dấu. WAPE toàn công ty có thể bị vùng lớn chi phối; tránh báo một con số đẹp rồi giấu lỗi của vùng nhỏ nhưng quan trọng.

## 26. Rolling-origin backtest và vấn đề “mô hình biết tương lai”

**Không random shuffle ngày** cho time-series validation. Với mỗi origin \(T_k\), chỉ fit và tạo features từ dữ liệu biết **tại \(T_k\)**; dự báo các target sau đó; chờ actual trưởng thành rồi đánh giá.

Quy trình:

1. Chọn origins trên lịch sử đủ dài, ví dụ mỗi tuần vào thứ Hai trước khi vận hành.
2. Tại mỗi origin, đóng băng **training snapshot**, event calendar version, model version.
3. Tạo forecast **H1/H7/H28** từ cùng policy.
4. Đảm bảo actual của target lúc đánh giá **đã mature** và cùng định nghĩa metric.
5. Tính errors theo lead, horizon, region, peak/nonpeak.
6. So với **naive, seasonal-naive** và current production model.
7. Kiểm tra business effect của quyết định dựa trên forecast, không chỉ error metric.
8. Không đổi tập origins sau khi xem kết quả để làm score đẹp.

### 26.1. Một phép backtest nhỏ chỉ để kiểm số, không chứng minh hiệu quả

Weekly totals fixture: **910, 952, 994, 1.036**.

- Khi chỉ có W1 và W2, extrapolate **mức tăng +42** ⇒ forecast W3 = **994**, trùng actual fixture W3.
- Khi chỉ có W1–W3, extrapolate **mức tăng +42** ⇒ forecast W4 = **1.036**, trùng actual fixture W4.

Nhưng dữ liệu này được tạo với **mức tăng đúng +42 mỗi tuần**, nên một backtest zero-error trên **hai origins** là hệ quả của fixture, **không chứng minh model sẽ chính xác trong production**. Một tháng dữ liệu cũng chưa đủ cho mùa vụ tháng/năm hay giá trị prediction intervals đáng tin.

## 27. Không sử dụng outcome chưa trưởng thành trong backtest

Nếu target là accepted requests thì tính đầy đủ có thể đạt sớm. Nhưng nếu quyết định muốn dùng **completed jobs**, **đơn paid**, **refund-adjusted revenue** hoặc **retention**, thực tế có thể cần 7/14/30 ngày để chốt kết quả.

Ví dụ: forecast **paid orders trong 14 ngày tới** dựa trên request funnel. Nếu paid status của request được hoàn tất trong **7 ngày** sau request, backtest của target ngày 29/11 tại `as_of=30/11` **chưa mature**. Cần:

- Chờ đủ outcome window, hoặc gắn `PROVISIONAL`.
- Dùng mô hình nowcasting phần chưa ghi nhận, có bias/uncertainty riêng.
- Không trộn point target accepted requests với actual paid orders rồi tính WAPE.
- Theo dõi **revision distribution** của actual, có audit.

**Horizon và maturation lag là hai thời gian khác nhau:** horizon là tương lai muốn dự báo; maturity lag là thời gian quá khứ cần chờ để biết outcome thật. Một bản forecast có thể dùng H7 nhưng mất 30 ngày mới đánh giá chính xác vì refund.

## 28. Sự kiện đã biết và sự kiện chưa biết

Forecast dài dễ sai khi lịch đổi:

- Ngày lễ theo địa bàn/năm và lịch nghỉ bù: chỉ dùng **lịch đã xác nhận**.
- Campaign đã công bố từ trước origin: có thể đưa **planned spend/exposure**, không dùng actual sau chiến dịch.
- Outage chưa xảy ra: không đưa event flag “biết trước” vào backtest.
- Thiếu công suất: accepted requests có thể bị giới hạn; cần scenario capacity.
- Giá thay đổi: demand có thể đổi cơ chế; trend lịch sử không còn giữ nguyên.

Đặc biệt, **W5–W8 của fixture không cài holiday/campaign**; với ngày thực 12/2026, muốn đưa quyết định áp dụng phải kiểm tra **lịch thị trường thật** và các biến cố có thông tin tại origin. Số 4.564 chỉ là **forecast baseline giả định trong một mô hình không có tác động lịch bổ sung**.

## 29. Phát hành bao nhiêu lần là đủ? Góc nhìn giá trị thông tin

Một cadence có giá trị khi:

\[
\mathrm{ValueOfNewInformation}
>\mathrm{CostOfUpdatingAndActing}.
\]

Vế trái có thể là giảm thiếu nhân sự/overtime/stockout, vế phải gồm tính toán, kiểm duyệt, thay lịch, chi phí liên lạc và rủi ro chất lượng. Không cần định lượng chính xác ngay từ đầu nhưng phải **nêu ai quyết định, khi nào và ngưỡng thay đổi**.

Ví dụ policy minh họa:

- **Daily issue:** công bố H7 mỗi sáng sau data-close.
- **Weekly decision lock:** thứ Năm trước khi chốt lịch tuần sau.
- **Escalation:** mở lại lịch nếu **peak daily demand tăng trên 10% so bản đã duyệt** *và* có khả năng thay ca hợp lệ.
- **Model retrain:** sau mỗi tuần, nếu đủ dữ liệu và không có `QUALITY_HOLD`.
- **Incident:** khi outage hoặc thay đổi sản phẩm được xác nhận, tạo **scenario mới có version**, không ghi đè forecast cũ.

Ngưỡng 10% ở đây **chỉ minh họa**; doanh nghiệp phải điều chỉnh theo SLA, lead time, chi phí và tolerance.

## 30. Khi nào phải tạm dừng phát hành?

Đặt `QUALITY_HOLD` thay vì xuất forecast final nếu:

1. Một vùng **thiếu ngày** nhưng pipeline ghi 0 mà không có bằng chứng true zero.
2. Event acceptance đổi schema khiến `request_id` bị đếm trùng.
3. Timezone bị đổi từ UTC sang local rồi group by không chuẩn.
4. `source_watermark < forecast_origin − expected_lag`; dữ liệu cuối kỳ chưa đủ.
5. Target đã đổi định nghĩa từ accepted sang completed nhưng version chưa tăng.
6. Calendar campaign bị chỉnh sửa hồi tố và backtest đang dùng bản mới cho origin cũ.
7. Forecast region không cộng ra tổng mà chưa có reconciliation policy.
8. Model cho forecast âm trên target count mà không có transform/postprocess.
9. Interval trông quá hẹp do training residual bị leakage.
10. Staffing calendar có pool/skill không thể thay thế nhưng forecast chỉ có công ty total.

Trong lúc hold, có thể công bố **baseline fallback** được dán nhãn rõ nếu policy cho phép, chứ không tự trình bày số model hỏng như dự báo được duyệt.

## 31. Python: tạo lịch sử theo đúng grain

Các đoạn Python dùng **pandas/NumPy**, chạy **theo thứ tự trong một notebook** nếu môi trường có thư viện. Toàn bộ dữ liệu là fixture do bài tạo, không truy cập dịch vụ thật. Trong bước biên soạn bài này **không chạy các đoạn code minh họa**.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
ORIGIN = pd.Timestamp("2026-11-30T00:00:00+07:00")
dates = pd.date_range(
    "2026-11-02", periods=28, freq="D", tz=TZ
)

base_north = np.array([60, 65, 70, 75, 90, 100, 80])
base_south = np.array([40, 45, 50, 55, 60, 70, 50])
north_noise = np.array([
    [0, 2, -2, 1, -1, 3, -3],
    [2, -1, 1, -2, 2, -3, 1],
    [-1, 3, 0, -2, -1, 2, -1],
    [1, -2, 2, 0, -3, 1, 1],
])
south_noise = np.array([
    [0, -1, 2, -2, 1, 1, -1],
    [-2, 2, -1, 1, -2, 0, 2],
    [1, 0, -2, 2, -1, 1, -1],
    [2, -2, 1, -1, 0, -1, 1],
])
assert np.all(north_noise.sum(axis=1) == 0)
assert np.all(south_noise.sum(axis=1) == 0)

hist = pd.DataFrame({
    "local_date": dates,
    "weekday": [d.weekday() for d in dates],
    "week_idx": np.repeat(np.arange(4), 7),
})
hist["north"] = (
    base_north[hist["weekday"].to_numpy()]
    + 4 * hist["week_idx"].to_numpy()
    + north_noise.flatten()
)
hist["south"] = (
    base_south[hist["weekday"].to_numpy()]
    + 2 * hist["week_idx"].to_numpy()
    + south_noise.flatten()
)
hist["total"] = hist["north"] + hist["south"]

assert len(hist) == 28
assert hist["local_date"].is_unique
assert (hist[["north", "south", "total"]] >= 0).all().all()
assert int(hist["north"].sum()) == 2_328
assert int(hist["south"].sum()) == 1_564
assert int(hist["total"].sum()) == 3_892
assert hist["total"].sum() == (
    hist["north"].sum() + hist["south"].sum()
)
~~~

Trong production, data source cần có **`request_id` duy nhất**, `accepted_at` chuẩn, region mapping và service scope; code fixture tạo sẵn số đếm chỉ để người học tập trung vào thiết kế forecast. Không dùng histogram của 28 ngày để tuyên bố đã học đầy đủ seasonality hay phân phối tail.

## 32. Python: đối soát theo tuần và giữ lịch đầy đủ

~~~python
by_week = hist.groupby("week_idx").agg(
    north=("north", "sum"),
    south=("south", "sum"),
    total=("total", "sum"),
)
assert by_week["north"].tolist() == [
    540, 568, 596, 624
]
assert by_week["south"].tolist() == [
    370, 384, 398, 412
]
assert by_week["total"].tolist() == [
    910, 952, 994, 1_036
]
assert (by_week["north"] + by_week["south"]
        == by_week["total"]).all()

expected_dates = pd.date_range(
    "2026-11-02", periods=28, freq="D", tz=TZ
)
assert hist["local_date"].tolist() == list(expected_dates)
assert hist["local_date"].max() < ORIGIN
assert hist.loc[
    hist["local_date"] == pd.Timestamp(
        "2026-11-28T00:00:00+07:00"
    ), "total"
].iloc[0] == 188
print(by_week)
~~~

Nếu một ngày trong nguồn **không có event**, không thể tự kết luận zero; cần source completeness trước khi điền 0. DataFrame bài này **đủ 28 ngày/region theo thiết kế**.

## 33. Python: sinh dự báo H1, H7 và H28 cùng một origin

~~~python
target_days = pd.date_range(
    ORIGIN, periods=28, freq="D", tz=TZ
)
future = pd.DataFrame({
    "target_date": target_days,
    "weekday": [d.weekday() for d in target_days],
    "week_idx": np.repeat(np.arange(4, 8), 7),
})

# Quy tắc kịch bản được đặt trước, không lấy actual tương lai.
future["north_hat"] = (
    base_north[future["weekday"].to_numpy()]
    + 4 * future["week_idx"].to_numpy()
)
future["south_hat"] = (
    base_south[future["weekday"].to_numpy()]
    + 2 * future["week_idx"].to_numpy()
)
future["total_hat"] = (
    future["north_hat"] + future["south_hat"]
)
future["lead_day"] = np.arange(1, 29)

assert future["target_date"].min() >= ORIGIN
assert future["target_date"].is_unique
assert future["lead_day"].tolist() == list(range(1, 29))
assert int(future["total_hat"].iloc[0]) == 124
assert future["total_hat"].iloc[:7].tolist() == [
    124, 134, 144, 154, 174, 194, 154
]
assert int(future["north_hat"].iloc[:7].sum()) == 652
assert int(future["south_hat"].iloc[:7].sum()) == 426
assert int(future["total_hat"].iloc[:7].sum()) == 1_078
assert int(future["north_hat"].sum()) == 2_776
assert int(future["south_hat"].sum()) == 1_788
assert int(future["total_hat"].sum()) == 4_564

weekly_future = future.groupby("week_idx").agg(
    north=("north_hat", "sum"),
    south=("south_hat", "sum"),
    total=("total_hat", "sum"),
)
assert weekly_future["total"].tolist() == [
    1_078, 1_120, 1_162, 1_204
]
print(weekly_future)
~~~

Sự nhất quán là **đầu ra H1 = phần tử đầu tiên của H7**, **H7 = 7 phần tử đầu H28** và tổng region cộng đúng total, **khi tất cả được phát hành từ cùng origin/model/scenario**. Không áp quy tắc này cho hai origins khác nhau mà không kiểm tra revision.

## 34. Python: đóng gói forecast output với nguồn gốc và scenario

~~~python
model_version = "teaching_weekday_trend_v1"
scenario_id = "baseline_no_new_events"
forecast = pd.concat([
    future[[
        "target_date", "lead_day", "north_hat"
    ]].rename(columns={"north_hat": "point_forecast"})
      .assign(region="Bac"),
    future[[
        "target_date", "lead_day", "south_hat"
    ]].rename(columns={"south_hat": "point_forecast"})
      .assign(region="Nam"),
], ignore_index=True)

forecast["service_id"] = "S"
forecast["forecast_origin"] = ORIGIN
forecast["issued_at"] = ORIGIN
forecast["data_as_of"] = ORIGIN
forecast["training_cutoff_exclusive"] = ORIGIN
forecast["model_version"] = model_version
forecast["scenario_id"] = scenario_id
forecast["forecast_type"] = "point_mean"
forecast["quality_status"] = "SYNTHETIC_DEMO"

key = [
    "forecast_origin", "target_date", "service_id",
    "region", "model_version", "scenario_id", "forecast_type",
]
assert not forecast.duplicated(key).any()
assert len(forecast) == 56  # 28 ngày × 2 vùng
assert forecast["target_date"].ge(
    forecast["forecast_origin"]
).all()
assert int(forecast["point_forecast"].sum()) == 4_564
assert set(forecast["region"]) == {"Bac", "Nam"}
print(forecast.head())
~~~

**Cẩn thận:** `forecast_type="point_mean"` nói rõ đây là **dự báo giá trị kỳ vọng theo quy tắc mô hình**. Một mean forecast **không tự** là median khi phân phối bất đối xứng. Chỉ lưu `quantile` hoặc nhãn `p50/p90` khi mô hình thực sự xuất **quantile forecast** và đã kiểm tra calibration; không giả vờ có phân vị dự báo đã hiệu chỉnh.

## 35. Python: stress test và chuyển forecast thành kế hoạch

~~~python
week_5 = future.iloc[:7].copy()
week_5["low_scenario"] = (
    week_5["total_hat"] * 0.90
)
week_5["high_scenario"] = (
    week_5["total_hat"] * 1.10
)

assert np.isclose(
    week_5["low_scenario"].sum(), 970.2
)
assert np.isclose(
    week_5["high_scenario"].sum(), 1_185.8
)

# 25 slots/nhân viên-ngày, buffer 15%, pool có thể dùng chung.
slots_per_staff = 25
buffer_rate = 0.15
week_5["required_staff_shared_pool"] = np.ceil(
    week_5["total_hat"] * (1 + buffer_rate)
    / slots_per_staff
).astype(int)
assert week_5["total_hat"].max() == 194
assert int(
    week_5["required_staff_shared_pool"].max()
) == 9

# Nếu nhân viên của hai vùng KHÔNG thay thế được nhau.
week_5["north_staff"] = np.ceil(
    week_5["north_hat"] * (1 + buffer_rate)
    / slots_per_staff
).astype(int)
week_5["south_staff"] = np.ceil(
    week_5["south_hat"] * (1 + buffer_rate)
    / slots_per_staff
).astype(int)
sat = week_5.iloc[5]
assert (sat["north_hat"], sat["south_hat"]) == (116, 78)
assert (sat["north_staff"], sat["south_staff"]) == (6, 4)
assert sat["required_staff_shared_pool"] == 9
print(week_5[[
    "target_date", "total_hat",
    "required_staff_shared_pool", "north_staff", "south_staff"
]])
~~~

Đây chỉ là **phép đổi forecast request sang slots** khi một request thực sự tiêu tốn một slot và nhân viên có thể xử lý 25 slots hiệu dụng. Nếu workload không đồng nhất, cần dự báo service time/skill; nếu có cancellations, backlog và giới hạn ca, mô phỏng queue để quyết định staffing. Buffer 15% là **giả định kịch bản**, không phải prediction interval.

## 36. Python: backtest nhỏ và kiểm tra số liệu không bị “nhìn trước”

~~~python
historical_week_totals = by_week["total"].to_numpy()
assert historical_week_totals.tolist() == [
    910, 952, 994, 1_036
]

# Chỉ dự báo W3 bằng W1/W2; W4 bằng W2/W3.
forecast_w3 = (
    historical_week_totals[1]
    + (historical_week_totals[1] - historical_week_totals[0])
)
forecast_w4 = (
    historical_week_totals[2]
    + (historical_week_totals[2] - historical_week_totals[1])
)
backtest = pd.DataFrame({
    "target_week": [3, 4],
    "forecast": [forecast_w3, forecast_w4],
    "actual": [historical_week_totals[2],
               historical_week_totals[3]],
})
backtest["error_forecast_minus_actual"] = (
    backtest["forecast"] - backtest["actual"]
)
assert backtest["forecast"].tolist() == [994, 1_036]
assert backtest["error_forecast_minus_actual"].tolist() == [0, 0]

# Không kết luận model đã được kiểm định tốt chỉ từ 2 origins
# trong fixture được cài +42 đúng mỗi tuần.
print(backtest)
~~~

Một hệ thống thật cần nhiều origins và ít nhất một giai đoạn holdout chưa dùng chỉnh tham số. Gắn **data vintage đúng origin** để phân tích sai số không tốt giả nhờ dữ liệu chỉnh sửa sau.

## 37. SQL: số yêu cầu hằng ngày sau dedup và lịch đủ ngày/vùng

Ví dụ gần **PostgreSQL**. Nguồn `requests_canonical` một hàng cho mỗi request sau dedup, có `request_id`, `service_id`, `region`, `accepted_at_utc`, `posted_at`, `quality_status`. Bảng `region_catalog` có đúng hai vùng đã được duyệt **Bac/Nam**, không tự tạo vùng thứ ba.

~~~sql
-- PostgreSQL: chỉ quan sát 02–29/11, không lấy target future.
WITH params AS (
  SELECT
    TIMESTAMPTZ '2026-11-30 00:00:00+07' AS origin
),
calendar AS (
  SELECT gs::date AS local_day
  FROM generate_series(
    DATE '2026-11-02',
    DATE '2026-11-29',
    INTERVAL '1 day'
  ) AS gs
),
scope AS (
  SELECT 'Bac'::text AS region
  UNION ALL
  SELECT 'Nam'::text AS region
),
daily_requests AS (
  SELECT
    (r.accepted_at_utc
       AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS local_day,
    r.region,
    COUNT(DISTINCT r.request_id) AS accepted_requests
  FROM requests_canonical r
  CROSS JOIN params p
  WHERE r.accepted_at_utc >=
        TIMESTAMPTZ '2026-11-02 00:00:00+07'
    AND r.accepted_at_utc <
        TIMESTAMPTZ '2026-11-30 00:00:00+07'
    AND r.posted_at <= p.origin
    AND r.service_id = 'S'
    AND r.quality_status = 'PASS'
    AND r.region IN ('Bac', 'Nam')
  GROUP BY 1, 2
)
SELECT
  c.local_day,
  s.region,
  d.accepted_requests
FROM calendar c CROSS JOIN scope s
LEFT JOIN daily_requests d
  ON d.local_day = c.local_day
 AND d.region = s.region
ORDER BY c.local_day, s.region;
~~~

Trong query trên, **NULL có chủ ý được giữ nguyên** khi không có dữ liệu tại ngày/vùng để yêu cầu **completeness check**. Nếu nguồn đã xác nhận `TRUE_ZERO`, mới thay bằng 0 theo policy. Fixture giả định zero-lag tại origin, còn production có late ingestion; **không** dùng dữ liệu `posted_at > origin` khi backtest.

### 37.1. QA trước khi train

Kiểm tra số row kỳ vọng **28×2=56**, mỗi ngày vùng có một record hoặc trạng thái true-zero được chứng minh, `request_id` không bị tính hai lần sau retry, và tổng toàn bộ bằng tổng vùng. Nếu `SUM(daily_requests)` không khớp nguồn nghiệp vụ vì cross-channel dedup hoặc status filtering, phải điều tra trước khi dự báo.

## 38. SQL: lưu forecast vintage để đánh giá và tái lập

Ví dụ một schema gọn cho một bản forecast:

~~~sql
-- Gợi ý schema; production cần khóa/kiểu/tenant theo hệ thống thực.
CREATE TABLE IF NOT EXISTS forecast_vintages_demo (
    forecast_id text NOT NULL,
    forecast_origin timestamptz NOT NULL,
    target_local_date date NOT NULL,
    service_id text NOT NULL,
    region text NOT NULL,
    model_version text NOT NULL,
    scenario_id text NOT NULL,
    forecast_type text NOT NULL,  -- 'point_mean', 'p90', ...
    forecast_value numeric NOT NULL,
    issued_at timestamptz NOT NULL,
    training_cutoff timestamptz NOT NULL,
    data_as_of timestamptz NOT NULL,
    quality_status text NOT NULL,
    PRIMARY KEY (
        forecast_id, target_local_date, service_id,
        region, scenario_id, forecast_type
    )
);

-- KHÔNG xóa/overwrite forecast_id cũ khi phát hành bản mới.
-- Tại cùng target date, hai forecast_id khác nhau
-- có thể tương ứng hai issue origins/vintages.
~~~

Một `forecast_id` phải biểu diễn **một lần phát hành bất biến**; với corrected issue cần ID mới và liên kết `supersedes_forecast_id`. Nếu hỗ trợ `p10/p50/p90` phải xác nhận đó là **quantile đã calibration**, không gọi point mean là p50 như một tuyên bố thống kê. Khi so forecast với actual, join trên **`target_local_date × service_id × region`** và chốt actual mature version, không chỉ so theo thứ tự dòng.

## 39. Bàn giao cho lãnh đạo: không chỉ đưa một con số

Một trang executive forecast nên có:

| Mục | Bản giao nhận của fixture |
| --- | --- |
| **Quyết định** | Bố trí ca dịch vụ S ở hai vùng; xem kịch bản ngân sách 28 ngày. |
| **Target** | Accepted requests/ngày theo vùng, không phải completed jobs/revenue. |
| **Origin** | 30/11/2026 00:00+07, zero-lag giả định. |
| **H1** | 30/11 tổng **124**. |
| **H7** | 30/11–06/12 tổng **1.078**, Bắc **652**, Nam **426**. |
| **Peak H7** | Thứ Bảy 05/12 tổng **194**. |
| **H28** | 30/11–27/12 tổng **4.564**, Bắc **2.776**, Nam **1.788**. |
| **Benchmark** | Tuần 4 quan sát **1.036**; W5 point cao hơn **42 (+4,05%)**. |
| **Cadence gợi ý** | Dự báo daily, staff-lock weekly, event-driven refresh; retrain cần backtest. |
| **Uncertainty** | Chưa có PI đã calibration; có thể dùng scenario ±10% với nhãn giả định. |
| **Quality** | Dữ liệu fixture đầy đủ; khi dùng thật cần watermark, calendar và source QA. |
| **Next action** | Kiểm tra skill/slots và thí điểm lịch staffing; bổ sung lịch sự kiện và backtest dài hơn. |

**Mẫu diễn đạt có điều kiện:**

> “Ở bản dự báo minh họa phát hành **30/11/2026**, dịch vụ S có nhu cầu accepted requests dự kiến **1.078 trong bảy ngày**, gồm **652 Bắc, 426 Nam**. Tổng tuần cao hơn quan sát tuần trước **42 (+4,05%)** theo giả định trend tiếp tục. Đỉnh dự kiến là **194 yêu cầu thứ Bảy 05/12**; với 25 slots/người-ngày và buffer 15%, pool chung cần **9 người-ca**, nhưng nếu hai vùng không chia sẻ nhân sự thì cần **6 Bắc + 4 Nam**. Dự báo 28 ngày đạt **4.564**, nhưng đây là **rolling 28 ngày từ 30/11 tới 27/12**, không phải cả tháng 12. Bộ số chỉ minh họa quy tắc mô hình; chưa có prediction intervals được hiệu chỉnh và không bao gồm các biến cố mới. Đề xuất phát hành dự báo sau khi đóng dữ liệu mỗi ngày, khóa lịch nhân sự theo tuần và đánh giá forecast theo horizon/region/peak-day trước khi áp dụng thật.”

## 40. Những sai lầm thường gặp

1. **Chọn thuật toán trước khi hỏi quyết định nào cần forecast**, tạo model ít sử dụng.
2. **Dự báo completed jobs thay vì accepted demand**, học năng lực phục vụ thay cho nhu cầu.
3. **Dự báo 200 yêu cầu toàn công ty khi staffing ở hai vùng không thể chuyển người**.
4. **Dùng doanh thu thay request count** rồi quy capacity theo một AOV không ổn định.
5. **Gọi 28 ngày 30/11–27/12 là “tháng 12”**, dù tháng lịch có 31 ngày.
6. **Gọi forecast day 1 là hôm nay trong tài liệu A, ngày mai trong tài liệu B** mà không ghi origin.
7. **Đếm ngày target sai ở biên** do dùng khoảng đóng cả hai phía.
8. **Coi sampling daily đồng nghĩa cần retrain daily**, không xét đủ mẫu/chi phí.
9. **Refresh dashboard liên tục rồi cho rằng model liên tục học thêm**, không lưu version.
10. **Cập nhật staffing theo mỗi dao động nhỏ**, gây chi phí tái lập lịch.
11. **Chia 1.078/7 =154 rồi cấp 154 capacity/ngày**, bỏ peak 194.
12. **Lấy H28/28 làm forecast ngày mai**, bỏ weekly seasonality.
13. **Không lưu forecast vintage**, làm mất khả năng đo revision và accuracy theo lead.
14. **So hai rolling H7 totals với target windows khác nhau** rồi gọi revision.
15. **Cho model dùng dữ liệu cuối ngày chưa xảy ra tại origin** hoặc bản actual sửa sau.
16. **Dùng campaign actual/outage tương lai để backtest forecast trước sự kiện**, leakage.
17. **COALESCE missing region/day thành 0**, tạo nhu cầu giảm giả.
18. **Lấy tổng Bắc/Nam khác tổng company mà không reconciliation**, hai bộ phận dùng hai số.
19. **Gọi point mean là p50 đã calibration**, trong khi target count có thể lệch phân phối.
20. **Gọi scenario ±10% là PI 95%**, thiếu mô hình phân phối và coverage.
21. **Báo một WAPE chung**, che sai số vùng nhỏ/ngày peak.
22. **Chọn forecast origin sau khi nhìn outcome nhưng gắn nhãn origin cũ**, làm backtest tốt giả.
23. **Tính accuracy trên hai origins fixture có drift +42 do chính tác giả tạo**, rồi tuyên bố model đã đủ tin cậy.
24. **Gắn H28 demand dự báo với lợi nhuận tháng lịch** mà không chuyển qua funnel/cost/revenue policy.
25. **Không ghi lead time, deadline quyết định và nguồn dữ liệu**, làm forecast có vẻ đúng nhưng không hành động được.

## 41. Bài tập vận dụng

**Bài 1–17** dùng đúng fixture **02–29/11/2026**, gồm hai vùng Bắc/Nam, daily accepted requests, W1–W4 tổng **910/952/994/1.036**, origin **30/11/2026 00:00+07**, quy tắc forecast +4 Bắc và +2 Nam trên **mỗi thứ của tuần kế tiếp**. **Bài 18–20** là tình huống thiết kế hoặc độc lập, không cộng vào dữ liệu fixture. Hãy luôn ghi **mẫu số, đơn vị, target period, origin và giả định** khi giải.

1. Giải thích **forecast target**, **grain**, **horizon**, **issue cadence**, **retraining cadence** và **decision cadence** khác nhau thế nào.
2. Nêu target, observation unit, time grain, timezone, historical window và origin trong fixture.
3. Tính tổng requests 28 ngày cho Bắc, Nam và công ty; kiểm tra hai cách cộng.
4. Liệt kê weekly total W1–W4 và tính số request tăng từ tuần này sang tuần kế tiếp.
5. Tính mean requests/ngày của 28 ngày và thử forecast W5 theo mean×7. Vì sao không tương đương forecast có trend?
6. Dùng W4=1.036 và drift +42/tuần, tính total W5 và mức % chênh W4.
7. Tính forecast ngày đầu 30/11 theo Bắc/Nam và daily total.
8. Liệt kê daily total 30/11–06/12 và tính H7; ngày nào cao nhất?
9. Tính forecast H7 theo vùng và kiểm chứng tổng bằng hai cách.
10. Tính forecast W6/W7/W8 và tổng H28 theo vùng/tổng công ty.
11. Giải thích vì sao H28 30/11–27/12 **không phải** forecast tháng lịch 12/2026.
12. Với 25 slots/nhân viên-ca và buffer 15%, tính số nhân viên-ca tối thiểu cho peak thứ Bảy nếu công suất chia sẻ toàn bộ.
13. Cũng thứ Bảy, nếu không thể luân chuyển Bắc/Nam, tính nhu cầu nhân viên theo mỗi vùng; vì sao khác staffing pooled?
14. Tính scenario H7 thấp/cao ±10% và nói rõ tại sao không gọi đó là CI 95%.
15. Phân biệt **rolling H7 issue 30/11** với **rolling H7 issue 01/12**: có nên so hai totals và kết luận forecast được nâng lên không?
16. Nếu nguồn ngày 29/11 chỉ mature 04:00 ngày 30/11, model chạy 00:00 có được dùng final actual ngày 29/11 không? Nêu ít nhất hai cách xử lý.
17. Một bản forecast duy nhất có total H7 1.090 nhưng hai forecast region cộng 1.078. Đưa ra ít nhất hai cách xử lý nhất quán, và điều không nên làm.
18. **Tình huống độc lập:** trưởng nhân sự cần 14 ngày để tuyển, nhưng nhà phân tích chỉ phát hành forecast H7. Phát hành daily có khắc phục được thiếu horizon không? Nên bổ sung gì?
19. Đề xuất ít nhất **sáu QA/backtest checks** để dự báo không bị thiếu region/day, leakage, sai vintage, trùng request hoặc không phù hợp với quyết định.
20. Viết một báo cáo 5–7 câu cho trưởng vận hành nêu đúng H1/H7/H28, vùng, peak day, staffing assumption, cadence và giới hạn dự báo.

### Tự đối chiếu

1. **Target** là metric phải dự báo; **grain** là đơn vị thời gian×phân khúc; **horizon** là phạm vi thời gian tương lai; **issue cadence** là lịch phát hành số mới; **retraining cadence** là lịch fit lại model; **decision cadence** là khi business khóa/thay quyết định. Các thứ này không phải một.
2. Accepted requests distinct `request_id` của dịch vụ S, một hàng **ngày địa phương × vùng Bắc/Nam**, timezone **Asia/Ho_Chi_Minh**. History `[02/11/2026, 30/11/2026)` 28 ngày; origin `30/11/2026 00:00+07`, fixture **zero-lag** và không nhìn tương lai.
3. Bắc **2.328**, Nam **1.564**, tổng \(\boxed{3.892}\). Cộng theo tuần \(910+952+994+1036=\boxed{3892}\); theo vùng \(2328+1564=\boxed{3892}\).
4. W1 **910**, W2 **952**, W3 **994**, W4 **1.036**, các chênh đều **+42 requests/tuần** do fixture tạo, không đủ chứng minh trend tương lai.
5. \(\bar y=3892/28=\boxed{139}\) request/ngày; mean×7 = **973**, thấp hơn W5 trend scenario **1.078** vì nó gom cả tuần đầu mức thấp.
6. W5 \(1036+42=\boxed{1078}\); chênh \(42/1036\approx\boxed{4,05\%}\) so W4.
7. Thứ Hai 30/11 Bắc \(60+4\times4=\boxed{76}\); Nam \(40+2\times4=\boxed{48}\); tổng \(\boxed{124}\).
8. Các daily total **124, 134, 144, 154, 174, 194, 154**; tổng \(\boxed{1078}\); cao nhất **thứ Bảy 05/12 =194**.
9. Bắc \(540+7\times16=\boxed{652}\), Nam \(370+7\times8=\boxed{426}\). \(652+426=\boxed{1078}\), trùng tổng các ngày.
10. W6 **1.120** (Bắc 680, Nam 440), W7 **1.162** (708/454), W8 **1.204** (736/468). H28 \(1078+1120+1162+1204=\boxed{4564}\); Bắc **2.776**, Nam **1.788**.
11. H28 gồm **30/11** và chỉ tới **27/12**, còn tháng lịch 12/2026 là **01–31/12**, 31 ngày. Không dùng 4.564 làm tổng tháng 12 nếu chưa thay cửa sổ.
12. Peak total **194**; buffer 15% tạo 223,1 slots, \(223,1/25=8,924\) nên cần \(\boxed{9\text{ nhân viên-ca}}\) khi pool chia sẻ năng lực.
13. Bắc \(116(1,15)/25=5,336\rightarrow\boxed{6}\); Nam \(78(1,15)/25=3,588\rightarrow\boxed{4}\); tổng **10** vì rounding và tài nguyên không chia sẻ, không thể chỉ dùng 9 pooled.
14. Low \(1078\times0,9=\boxed{970,2}\); high \(1078\times1,1=\boxed{1185,8}\) request kỳ vọng. Đây là **stress scenarios tự chọn**, không có calibrated coverage nên **không phải CI/PI 95%**.
15. **Không so trực tiếp hai rolling totals như revision thuần** vì cửa sổ issue 30/11 là 30/11–06/12, issue 01/12 là 01/12–07/12. Muốn đo revision cần khóa **cùng target window** và lưu vintages, cân nhắc nowcast các ngày đã qua.
16. **Không.** Model 00:00 chưa thể biết các request nạp đến 04:00. Có thể **lùi training cutoff** tới ngày đã mature, hoặc **dời issue time** qua 04:00 rồi chọn target ngày đầy đủ phù hợp, hoặc dùng **nowcast provisional** có correction và label rõ.
17. Có thể **bottom-up** dùng 652+426=1.078, **top-down** phân 1.090 theo tỷ trọng hợp lệ hoặc **hierarchical reconciliation** để thống nhất. Không phát hành 1.090 trong ngân sách và 1.078 trong staffing như **cùng một forecast version không giải thích**.
18. **Không**: daily issue chỉ cập nhật nhiều hơn, không mở rộng H7 thành H14. Cần **ít nhất H14** ở grain phù hợp, đi kèm uncertainty và lịch tuyển trước hạn, ưu tiên horizon đủ lead time cộng buffer.
19. Ví dụ: **(a)** dedup `request_id`; **(b)** UTC→local day đúng trước group; **(c)** calendar×region đủ 56 row, true zero khác missing; **(d)** source watermark/maturity trước origin; **(e)** không đưa actual tương lai, calendar planned vs actual đúng phiên bản; **(f)** lưu forecast vintages/target windows; **(g)** region/day sums coherent; **(h)** kiểm tra forecast count không âm; **(i)** backtest rolling-origin theo từng lead/horizon; **(j)** WAPE/MAE/bias theo vùng/peak; **(k)** quality guardrails cho staffing; **(l)** chi phí đổi kế hoạch khi refresh.
20. Ví dụ: “Tại origin **30/11/2026 00:00+07**, bản dự báo minh họa cho dịch vụ S dự kiến **124 yêu cầu ngày 30/11**. Trong **7 ngày 30/11–06/12**, tổng là **1.078**, gồm **652 Bắc và 426 Nam**; đỉnh thứ Bảy **05/12 là 194**. Với giả định **25 slots/người-ngày, buffer 15%**, cần **9 người-ca nếu chia sẻ capacity**, hoặc **10 người-ca** nếu Bắc/Nam phải phân ca riêng. Kịch bản **28 ngày 30/11–27/12** đạt **4.564**, khác tháng lịch 12. Đề nghị phát hành forecast sau data-close mỗi ngày nhưng **khóa lịch nhân sự theo tuần**, chỉ mở lại khi biến động đáng kể và khả thi. Các số dựa trên xu hướng được cài trong fixture, chưa có calibrated prediction interval hay backtest dài; cần kiểm tra latency, calendar, costs và errors theo vùng/peak trước khi áp dụng thật.”

## Ghi nhớ

**Dự báo đúng câu hỏi quan trọng hơn một mô hình có chỉ số error đẹp nhưng không phục vụ quyết định.** Hãy xác định **target metric, đơn vị quan sát, grain địa bàn/thời gian, forecast origin/as-of, chân trời H1/H7/H28, khoảng target cố định hay rolling, tần suất phát hành, lịch retrain và thời hạn chốt quyết định**. Trong fixture, 28 ngày lịch sử có **3.892 requests** (Bắc **2.328**, Nam **1.564**); từ origin **30/11/2026 00:00+07** theo **giả định nguồn không trễ**, kịch bản dự báo cho **30/11 =124**, **H7=1.078** (Bắc 652/Nam 426, peak thứ Bảy 194), **H28=4.564** (Bắc 2.776/Nam 1.788). **H28 không phải tháng lịch 12**, H7 total không thay daily profile, và forecast issue hằng ngày không có nghĩa phải retrain hay thay lịch ca hằng ngày. Lưu **vintages** để tránh leakage và đo revision, đối soát **region→total và day→week**, dùng rolling-origin backtests/PI đúng nghĩa, và chỉ đưa khuyến nghị khi **dữ liệu, lead time, năng lực thay thế, quality guardrails và chi phí hành động** đều được xác nhận.
