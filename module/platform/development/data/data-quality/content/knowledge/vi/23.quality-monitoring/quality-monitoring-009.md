# Điều chỉnh cảnh báo theo mùa vụ và lịch cập nhật

Một nguồn dữ liệu gửi snapshot lúc **09:00** và **17:00** vào các ngày làm việc. Lúc 16:30, snapshot mới nhất là bản 09:00: nhìn bằng phép tính `NOW()−MAX(event_at)`, độ cũ đã hơn bảy giờ, nhưng **nguồn vẫn đúng lịch**. Ngược lại, lúc 17:25, nguồn chưa gửi bản 17:00 dù hạn nhận là 17:20: hệ thống phải cảnh báo **thiếu một chu kỳ cập nhật**, kể cả khi một heartbeat vẫn chạy và thời điểm event gần nhất thuộc buổi sáng. Một ngày nghỉ đã được phê duyệt cũng không được tạo báo động giả; nhưng một thông báo nghỉ không có người duyệt không thể tự xóa nghĩa vụ gửi dữ liệu.

Bài **“Điều chỉnh cảnh báo theo mùa vụ và lịch cập nhật”** thuộc chương **Giám sát chất lượng**, mô-đun **DATA_QUALITY**. Định hướng của mô-đun là đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thực hành profiling, thiết lập quy tắc/chỉ số, phát hiện bất thường, cách ly bản ghi lỗi, giám sát pipeline bằng **SQL/Java**. Bài này giải quyết một câu hỏi rất thực tế: **khi nào một tín hiệu bất thường thực sự đáng cảnh báo, và khi nào nó chỉ phản ánh chu kỳ kinh doanh bình thường?**

Ta sẽ thiết kế **lịch dự kiến có phiên bản**, **baseline theo mùa vụ**, **chính sách phát hiện chu kỳ thiếu**, **hạn hoàn tất**, **ngoại lệ có phê duyệt**, **cảnh báo có trạng thái** và **kiểm thử chống bỏ sót hard failures**. Các ngày nghỉ, ngưỡng và số liệu trong ví dụ chỉ là **fixture giả định**, không phải công bố lịch nghỉ lễ chính thức hay SLA của một hệ thống thật.

> **Nguyên tắc:** Điều chỉnh cảnh báo theo mùa vụ **không phải nới lỏng để biểu đồ luôn xanh**. Chỉ giảm false positives khi có **bằng chứng về lịch nguồn, cohort so sánh phù hợp, điều kiện áp dụng và quyền phê duyệt**. Một chu kỳ đã đến hạn nhưng không có bằng chứng hoàn tất vẫn là **MISSING/UNKNOWN/BLOCK** theo chính sách, dù hôm trước hoặc cùng giờ tuần trước có lưu lượng thấp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **event freshness**, **arrival freshness**, **last successful update**, **deadline của chu kỳ**, **pipeline lag** và **SLA của consumer**.
2. Thiết lập lịch cập nhật theo **múi giờ IANA, ngày trong tuần, giờ cắt, độ trễ cho phép, kỳ nghỉ và ngoại lệ được duyệt**.
3. Tạo danh sách **expected cycles** độc lập với việc dữ liệu có đến hay không; phát hiện **missing update** thay vì chỉ đếm các job có mặt.
4. Xây baseline theo **giờ, ngày trong tuần, tháng, mùa cao điểm, sự kiện nghiệp vụ và nhóm nguồn**, tránh so các cohort khác nghĩa.
5. Tính ví dụ **median/MAD**, quantile và dải số lượng mùa vụ; biết lúc nào baseline không đủ mẫu, bị nhiễm sự cố hoặc không so sánh được.
6. Phân biệt **lịch tạm dừng hợp lệ**, **lịch chờ đến hạn**, **giao trễ**, **dữ liệu đã nhận nhưng không đủ**, **monitor chưa đo** và **source outage**.
7. Viết SQL PostgreSQL 15+ để sinh lịch dự kiến, đối soát observation, đánh giá hạn nhận và dải số lượng.
8. Viết Java 17+ để tính lịch theo `ZoneId`, kiểm as-of, nguồn thiếu, volume/error và trạng thái alert.
9. Thiết kế severity, chống alert storm, hysteresis, ownership, approval, audit và consumer-specific hard gates.
10. Giải các bài tập có số liệu cụ thể và lập kế hoạch triển khai/rollback một thay đổi policy cảnh báo.

## 2. Vì sao một ngưỡng tĩnh dễ sai?

Một quy tắc đơn giản:

```text
alert if now - max(event_at) > 30 minutes
```

có thể hợp lý với nguồn streaming liên tục nhưng gây báo động sai cho nguồn gửi dữ liệu **hai lần/ngày**. Ở chiều ngược lại, một nguồn streaming có heartbeat mới mỗi phút nhưng sự kiện kinh doanh đã ngừng xuất hiện có thể vượt qua phép đo `last_ingest_at`.

| Tình huống | Ngưỡng tĩnh dễ kết luận | Kết luận theo hợp đồng nguồn |
|---|---|---|
| 16:30, nguồn scheduled 17:00 | “Cũ hơn 7 giờ, nguồn hỏng” | **NOT_DUE**; chưa đến hạn nhận bản chiều |
| 17:15, bản 17:00 chưa đến | “Chưa có event 15 phút” | **WAITING_IN_GRACE** nếu hạn 17:20 |
| 17:25, bản 17:00 vẫn chưa đến | Có thể “job sống” vì heartbeat | **BLOCK_MISSED_CYCLE** |
| Ngày nghỉ đã được owner phê duyệt | “Không có bản ghi, nguồn lỗi” | **SKIPPED_APPROVED** đúng phạm vi |
| Hôm nay giao 100 dòng, baseline chung 200 | “Giảm 50%” | Buổi sáng thường khoảng 100, có thể bình thường |
| Hôm nay giao 300 dòng, baseline chung 200 | “Tăng 50%” | Buổi chiều thường khoảng 300, có thể bình thường |
| Một record mới nhưng 99% partition thiếu | “Độ mới đạt” | Cần **volume/partition coverage gate** |
| Monitor không chạy | “Không có lỗi nào được ghi” | **MISSING_MEASUREMENT**, không PASS |

**Lịch cập nhật** và **mùa vụ của lượng dữ liệu** là hai lớp chính sách khác nhau. Cần kết hợp, nhưng không được thay lịch bắt buộc bằng một mô hình dự báo volume có độ bất định cao.

## 3. Bốn loại “thời gian” và hai loại kỳ vọng

Đối với một nguồn gửi snapshot theo lịch, cần tách:

- `scheduled_at`: thời điểm nguồn dự kiến tạo/gửi kỳ mới.
- `due_at`: deadline nguồn phải hoàn tất, ví dụ `scheduled_at+20 phút`.
- `completed_at`: thời điểm đã xác minh snapshot/manifest được ghi hoàn tất.
- `as_of`: thời điểm giám sát nhìn thấy bằng chứng; không dùng thông tin phát sinh **sau** `as_of`.
- `event_at` hoặc `business_cutoff_at`: mốc nghiệp vụ của các bản ghi trong snapshot.
- `published_at`: thời điểm consumer có thể xem kết quả sau validation và release.

Một snapshot có thể `completed_at=17:08` nhưng `published_at=17:35` vì 27 phút validation; **source đúng hạn** không chứng minh **consumer đúng hạn**. Ngược lại, heartbeat của connector mới lúc 17:25 không chứng minh snapshot 17:00 đã được chốt.

### 3.1. Kỳ vọng lịch khác kỳ vọng số lượng

| Kỳ vọng | Đến từ đâu? | Nếu thiếu |
|---|---|---|
| **Expected scheduled cycle** | Source contract, calendar + approval | Tại deadline, có thể cảnh báo **missing update** |
| **Expected unique count có thẩm quyền** | Verified manifest/key inventory cho kỳ đó | Tính **receipt coverage** chính xác |
| **Expected volume band** | Baseline mùa vụ và risk policy | Phát hiện spike/drop **ước lượng**, không chứng minh mất chính xác N records |
| **Expected partition set** | Inventory/contract đã duyệt | Phát hiện một phân vùng không gửi |
| **Expected metric measurement** | Lịch collector/monitor | Phát hiện monitor không chạy |

Nếu bản 17:00 **chưa xuất hiện**, baseline dự đoán khoảng 300 sự kiện **không chứng minh đã mất đúng 300 sự kiện**. Kết luận có căn cứ là **một chu kỳ dự kiến chưa có observation**, còn số bản ghi kỳ vọng chỉ là **ước lượng** cho đến khi có manifest/key list xác minh.

## 4. Fixture xuyên suốt: hai lượt cập nhật mỗi ngày

Giả sử nguồn `ORDER_SNAPSHOT` cho tenant `T1` hoạt động theo **Asia/Ho_Chi_Minh (ICT, UTC+07)**. Policy `schedule-v1` quy định ngày làm việc **thứ Hai đến thứ Sáu**, hai lượt:

| Slot | Giờ local | Hạn hoàn tất | Dải unique events tham khảo |
|---|---|---|---|
| **AM** | 09:00 | 09:20 | 80–120 |
| **PM** | 17:00 | 17:20 | 240–360 |

Các dải 80–120 và 240–360 là **baseline policy giả định đã được duyệt**, không phải kết quả tự suy diễn từ một tuần dữ liệu. Chúng dùng cho **volume anomaly warning**, trong khi **missing cycle ở deadline** là một hard gate riêng.

Policy còn ghi một ngoại lệ thử nghiệm: **thứ Sáu 11/12/2026 tạm dừng cả hai lượt** theo yêu cầu bảo trì, được owner phê duyệt trước kỳ. Đây **không phải khẳng định 11/12/2026 là ngày nghỉ lễ Việt Nam**. **Thứ Bảy 12/12/2026** không có lịch chạy theo rule làm việc; không cần tạo “cảnh báo không có dữ liệu” vào ngày đó.

### 4.1. Bảy chu kỳ đã hoàn tất

Dữ liệu thu được từ thứ Hai 07/12 đến sáng thứ Năm 10/12/2026:

| Ngày ICT | Slot | Hoàn tất | Raw unique | Manifest expected | Quarantined |
|---|---|---|---:|---:|---:|
| 07/12 (Mon) | AM | 09:08 | 105 | 105 | 1 |
| 07/12 (Mon) | PM | 17:10 | 310 | 310 | 2 |
| 08/12 (Tue) | AM | 09:06 | 98 | 98 | 0 |
| 08/12 (Tue) | PM | 17:17 | 300 | 300 | 3 |
| 09/12 (Wed) | AM | 09:09 | 110 | 110 | 2 |
| 09/12 (Wed) | PM | 17:13 | 325 | 325 | 4 |
| 10/12 (Thu) | AM | 09:07 | 95 | 95 | 1 |

**Tổng đã hoàn tất:** `1.343 raw unique`, `13 quarantined`, `1.330 accepted`; mọi manifest của **bảy** chu kỳ có mặt đều được đánh dấu closed/verified, và observed unique bằng expected của từng manifest. Tỷ lệ lỗi quan sát trên tập đã đánh giá:

\[
\frac{13}{1343}\approx0.00968=0.968\%.
\]

**Không được dùng `1.343` làm bằng chứng nguồn đã giao đủ cả tám chu kỳ đến hạn**, bởi bản PM ngày 10/12 có thể chưa xuất hiện trong dữ liệu.

### 4.2. Một chu kỳ chưa có observation

**Thứ Năm 10/12 lúc 17:00** có slot PM được lên lịch, nhưng trong fixture **không có bản ghi hoàn tất**. Xét ba thời điểm:

| As-of ICT | Deadline PM | Tình huống | Expected |
|---|---|---|---|
| **16:30** | 17:20 | Chưa đến giờ scheduled | `NOT_DUE` |
| **17:15** | 17:20 | Đang trong grace, chưa nhận | `WAITING_IN_GRACE` |
| **17:25** | 17:20 | Quá deadline, không có bản hoàn tất | **`BLOCK_MISSED_CYCLE`** |

Ở as-of 17:25 ngày 10/12:

```text
Scheduled cycles in scope through 17:25 = 8
Completed and verified cycles          = 7
Missing due cycles                     = 1 (Thu PM)
Approved skipped future cycles         = 2 (Fri AM, Fri PM)
No scheduled cycles on Saturday        = 0

Completed unique events                = 1343
Completed accepted                     = 1330
Completed quarantined                  = 13
Expected unique events for Thu PM      = UNKNOWN authoritative
Seasonal volume expectation Thu PM     ≈ 300, estimated only
Overall critical calendar gate         = BLOCK_MISSED_CYCLE
```

Một dashboard chỉ vẽ các lần chạy đã xảy ra sẽ có **bảy dấu xanh và không có điểm cho PM ngày 10/12**. Vì thế nó không thể phát hiện thiếu chu kỳ. Phải **tự sinh các expected cycles từ lịch đã được phê duyệt** rồi `LEFT JOIN` observations.

## 5. Kế hoạch dự kiến: nguồn dữ liệu độc lập với quan sát

Một mô hình lịch chất lượng cần có:

```text
schedule_policy:
  source_system: ORDER_SNAPSHOT
  tenant: T1
  time_zone: Asia/Ho_Chi_Minh
  active_weekdays: [MON,TUE,WED,THU,FRI]
  slots:
    - {name: AM, local_time: '09:00', grace_minutes: 20}
    - {name: PM, local_time: '17:00', grace_minutes: 20}
  effective_from: 2026-12-01
  effective_to: null
  version: schedule-v1
  approved_by: source-data-owner

calendar_override:
  local_date: 2026-12-11
  slots: [AM, PM]
  action: SKIP
  reason: simulated-planned-maintenance
  approval_ref: approval-demo-001
  approved_at: 2026-12-01T00:00:00+07:00
  version: calendar-v1

volume_policy:
  AM: {lower: 80, upper: 120}
  PM: {lower: 240, upper: 360}
  seasonality_version: volume-slot-v1
  severity: WARN
```

Cần **version/owner/effective range** cho từng chính sách vì nguồn có thể đổi lịch từ 17:00 sang 17:30, thêm slot cuối tháng, hoặc thay ngày làm việc. Không được **chỉnh hồi tố lịch cũ** chỉ để mất đi cảnh báo đã xảy ra; nếu sửa, phải ghi revision và giải thích tác động lên incidents.

### 5.1. Hợp đồng là “có chu kỳ” hay “phải có dữ liệu”?

Có những nguồn tạo **snapshot rỗng hợp lệ**. Với một slot đã scheduled:

- Snapshot đến và manifest verified `expected_unique=0,observed=0`: có thể **EMPTY_VALID** nếu policy cho phép.
- Snapshot không đến, chỉ nhìn thấy `COUNT(raw)=0`: **MISSING_CYCLE** khi quá deadline.
- Snapshot đến nhưng manifest chưa closed/verified: **UNKNOWN_MANIFEST**.
- Snapshot có 0 events nhưng baseline kỳ vọng 300: vẫn cần **volume anomaly**/business review, không kết luận nguồn giao thiếu 300 theo bằng chứng thực.

**Bằng chứng hoàn tất có thể là manifest có chữ ký, commit marker, batch ID final hoặc transaction/outbox ACK** theo hợp đồng nguồn; không nên chỉ dựa trên file tạm hoặc heartbeat.

## 6. Múi giờ, lịch nghỉ và biên thời gian

Lịch nghiệp vụ được viết dưới dạng **local time** nhưng phép so deadline nên dùng **Instant/UTC**. Quy tắc:

```text
local scheduled datetime
+ IANA time zone
→ unambiguous scheduled_at Instant
+ approved grace duration
→ due_at Instant
```

Với `Asia/Ho_Chi_Minh`, ngày 10/12/2026:

```text
Thu PM scheduled 17:00 ICT = 10:00 UTC
Thu PM due       17:20 ICT = 10:20 UTC
Monitor as_of    17:25 ICT = 10:25 UTC
```

Dùng **tên IANA zone** như `Asia/Ho_Chi_Minh`, không chỉ chuỗi `+07` nếu hệ thống có nhiều quốc gia. Tại các múi giờ có **DST**, một thời điểm local có thể **không tồn tại** hoặc **xuất hiện hai lần**: cần policy chọn offset/skip/shift có version và regression test. Không để hàm chuyển đổi tự điều chỉnh âm thầm rồi thay deadline nghiệp vụ.

### 6.1. Kỳ nghỉ khác với “tắt cảnh báo”

Có ít nhất bốn trường hợp:

1. **Lịch không bao gồm ngày nghỉ**: không sinh expected cycle ngay từ đầu.
2. **Ngoại lệ SKIP được duyệt trước hạn**: sinh cycle có status `SKIPPED_APPROVED` để giữ audit.
3. **Maintenance làm trễ deadline**: dùng `SHIFT` có slot mới/due_at mới và owner; không xóa cycle.
4. **Một người tắt alert thủ công**: chỉ làm **mute delivery**, không tự đổi quality state thành PASS.

**Silencing thông báo không phải waiver của data-quality gate.** Kể cả khi một on-call mute alert trong maintenance, consumer chính thức vẫn phải kiểm xem dữ liệu có đủ và được phép sử dụng không.

### 6.2. Ngày nghỉ có điều kiện chứng cứ

Ngày `2026-12-11` trong fixture là một ngoại lệ **giả định đã có phê duyệt**, không phải sự kiện lịch quốc gia. Nếu approval bị thu hồi hoặc không chứng minh được:

- Không áp `SKIPPED_APPROVED` tự động.
- Trạng thái nên là `UNKNOWN_CALENDAR_APPROVAL`/`BLOCK_UNAUTHORIZED_OVERRIDE`.
- Giữ kế hoạch trước đó để đối chiếu và gửi tới owner.

Bảng calendar phải hỗ trợ **source/tenant/slot scope, version, approved_by, approved_at, effective interval và expiry**. Một override không có hạn có thể che missing updates trong nhiều tháng.

## 7. Mùa vụ là tập những nhóm so sánh được

Thay vì lấy trung bình của mọi snapshot, một baseline có thể điều kiện theo:

| Yếu tố | Tại sao cần |
|---|---|
| **Slot 09:00 vs 17:00** | Buổi chiều có lượng đơn gấp khoảng ba buổi sáng |
| **Day of week** | Thứ Hai có thể có backlog cuối tuần, thứ Sáu có thể chốt sớm |
| **Business calendar** | Ngày nghỉ, sát kỳ thanh toán, cuối tháng, khai trương |
| **Source/tenant/region** | Các nguồn có quy mô và lịch khác nhau |
| **Schema/reference version** | Đổi chuẩn hóa có thể làm count/category đổi |
| **Producer release/campaign** | Thay đổi lượng thật, không nhất thiết lỗi pipeline |
| **Finality status** | Kỳ đã chốt khác kỳ còn cho late arrivals |
| **DST/time zone** | Cùng local hour không phải luôn cùng elapsed UTC duration |
| **Allowed zero-volume** | Một số slot hợp lệ không có sự kiện |
| **Consumer SLA** | Finance có cutoff khác dashboard hoạt động sơ bộ |

Một quy tắc duy nhất “baseline trung bình 200, cảnh báo ngoài ±20%” sẽ **sai ở cả hai slot**:

- AM bình thường quanh 100 → bị báo **giảm 50%**.
- PM bình thường quanh 300 → bị báo **tăng 50%**.

Tách baseline theo slot cho ra AM `[80,120]` và PM `[240,360]`: cả hai trở về hợp lý. Tuy nhiên **nếu Thu PM không có observation sau 17:20**, không được lấy “volume=0 vì kỳ nghỉ” trừ khi lịch đã được duyệt xác nhận skip; **MISSING_CYCLE vẫn BLOCK**.

### 7.1. Kỳ so sánh phải có cùng nghĩa

Sai: so thứ Hai 09:00 của tenant lớn với Chủ nhật 17:00 của tenant nhỏ. Sai: so số raw unique hiện tại với **accepted events** của baseline. Sai: đổi unit của amount từ VND minor sang USD major rồi coi distribution drift là hoạt động thật.

Đúng: gắn cho baseline `metric_definition_version,cohort_key,sample_size,time_range,calendar_version,source_snapshot,rule_version,approval`; kiểm compatibility trước khi báo bất thường.

## 8. Các phương pháp tạo dải cảnh báo mùa vụ

### 8.1. Dải cố định theo slot được domain owner duyệt

Fixture dùng:

```text
AM  normal unique count:  80..120
PM  normal unique count: 240..360
```

Ưu điểm: giải thích đơn giản, ít phụ thuộc model, thích hợp khi dữ liệu lịch sử chưa đủ. Hạn chế: cần owner review khi nguồn tăng trưởng/campaign thay đổi; không đại diện tự động cho phân bố dài hạn.

### 8.2. Median và median absolute deviation

Với các lần cập nhật **AM cùng cohort**, lịch sử minh họa:

```text
AM: 92, 94, 96, 98, 102, 104, 106, 108
```

Median `m=(98+102)/2=100`. Độ lệch tuyệt đối so với 100, sau khi sắp xếp:

```text
2, 2, 4, 4, 6, 6, 8, 8
```

nên `MAD=(4+6)/2=5`. Nếu sử dụng `scaled_MAD=1.4826×MAD` làm ước lượng độ phân tán cho dữ liệu có điều kiện thích hợp:

\[
\widehat{\sigma}=1.4826\times5\approx7.413.
\]

Dải minh họa `median±3×scaled_MAD`:

\[
100\pm22.239 \Rightarrow [77.761,\ 122.239].
\]

Với **PM**:

```text
PM: 270, 280, 290, 295, 305, 310, 320, 330
```

Median `300`, MAD `15`, dải `300±66.717≈[233.283,366.717]`.

Dải được duyệt của fixture `[80,120]` và `[240,360]` **không phải chính xác cùng số** với dải MAD; chúng là **giới hạn nghiệp vụ được chốt riêng**. Việc triển khai phải ghi lựa chọn phương pháp và phiên bản để không vô tình thay threshold giữa chừng.

### 8.3. Quantile/percentile theo cohort

Có thể dùng `P05..P95` hoặc `P01..P99` trên volume lịch sử đã chốt. Chú ý:

- Cần đủ **n**; một hai ngày không chứng minh phần đuôi distribution.
- Quantile sample quá thấp có thể tạo biên không ổn định.
- Phải loại/đánh dấu **sự cố lịch sử** khi owner xác nhận, không tự làm sạch để biểu đồ đẹp.
- Mùa vụ nhiều chiều chia sample thành quá ít records → phải có **cohort fallback** và trạng thái confidence.
- Không chọn ngưỡng quá rộng khiến missing source luôn nằm “trong vùng bình thường”.

### 8.4. Forecast có uncertainty

Với chuỗi volume dài có thể dùng dự báo theo lịch, xu hướng và dịp đặc biệt. Một mô hình forecast không phải lời chứng bảo đảm của source; output nên có:

```text
predicted_count, lower_bound, upper_bound,
cohort_features, forecast_model_version,
training_window, holdout_error,
minimum_sample_size, confidence_status,
calendar_version, data_quality_exclusions
```

Dù predicted count ≈300 và actual=0, nếu **source manifest chưa đến** thì hard failure là **MISSING_CYCLE**, không chỉ là forecast anomaly. Không “học” trên các kỳ lỗi mất dữ liệu rồi làm cho model coi thiếu nguồn là mùa vụ bình thường.

### 8.5. Khi MAD bằng 0 hoặc chưa đủ mẫu

Nếu 8 lần gần nhất đều đúng 100, MAD=0 không có nghĩa mọi lệch 1 đều là incident. Cần policy cho:

- minimum absolute tolerance;
- minimum relative tolerance;
- small-sample fallback;
- cadence/source-specific business bound;
- explicit uncertainty/`BASELINE_NOT_READY`;
- phê duyệt chỉnh sửa, tránh cho model tự nới vô hạn.

Ngưỡng `k=3`, `1.4826` và minimum sample không phải “quy tắc chất lượng” mặc định; phải hiệu chỉnh theo false-positive/false-negative cost và use case.

## 9. Quyết định theo deadline: NOT_DUE không phải PASS

Một state machine hợp lý:

```text
SCHEDULED
    │
    ├── approved SKIP ───────────────► SKIPPED_APPROVED
    ├── no observation, before due ──► NOT_DUE / WAITING_IN_GRACE
    ├── no observation, at/after due ► BLOCK_MISSED_CYCLE
    │
    └── observation received
          ├── manifest absent/unverified ─► UNKNOWN_MANIFEST
          ├── observed != verified manifest ► BLOCK_SOURCE_COVERAGE
          ├── decisions incomplete ───────► UNKNOWN_EVALUATION
          ├── completed_at > due ─────────► LATE_DELIVERY
          ├── critical DQ rule violation ─► BLOCK_DATA_QUALITY
          ├── volume outside seasonal band ► WARN_VOLUME_ANOMALY
          └── enough evidence/constraints ► PASS
```

**NOT_DUE** nghĩa là chưa phải lúc xác nhận tuân thủ chu kỳ; **không** được đưa vào tử số `cycles_passed`. **SKIPPED_APPROVED** cũng không phải một lần delivery thành công; cần đếm riêng các chu kỳ được miễn theo calendar contract.

### 9.1. Khi giao đến muộn, trạng thái không được sửa lịch sử tùy tiện

Giả sử bản Thu PM hoàn tất lúc **17:27**, sau deadline 17:20:

- Tại `as_of=17:25`: **BLOCK_MISSED_CYCLE** vì chưa có observation.
- Tại `as_of=17:30`: observation đã đến; có thể là **RECOVERED_LATE** hoặc **BLOCK_LATE_DELIVERY** tùy policy.
- Không xóa lịch sử incident và viết lại rằng nguồn luôn đúng hạn.
- Nếu consumer đã bỏ deadline, cần đánh giá **republication/restate** và as-of mới.
- Incident có thể chuyển sang `RECOVERED` với recovery evidence nhưng vẫn giữ **SLA breach**.

### 9.2. Ưu tiên reason, không xóa lỗi đã biết

Một slot vừa đến muộn vừa thiếu 10% manifest và có lỗi tiền không thể chỉ báo một nhãn `WARN_VOLUME`. Lưu **danh sách reason**:

```text
BLOCK_LATE_DELIVERY
BLOCK_SOURCE_COVERAGE
BLOCK_CRITICAL_AMOUNT_RULE
WARN_SEASONAL_VOLUME_DROP
```

Status tổng có thể là `BLOCK`, nhưng tất cả reasons giúp phân công đúng owner. **Hard failure thắng warning**, còn **UNKNOWN evidence** phải được giữ lại dù đã có BLOCK khác.

## 10. Cửa sổ và lịch theo nguồn: tránh “số liệu tương lai”

Monitoring là phép nhìn **tại một thời điểm `as_of`**. Nếu query lúc 17:25 dùng observation được ghi 17:27, nó tạo kết luận “bản đã đến” sai trong lịch sử. Vì vậy:

```text
observations eligible at as_of
    = rows whose commit/completed evidence time <= as_of
      and whose source snapshot/version is visible at as_of
```

Nếu snapshot database đã bị ghi đè, chỉ lọc `completed_at<=as_of` là **không đủ** để tái hiện lịch sử; production cần **append-only observation versions, transaction commit time hoặc snapshot ID**.

Không sử dụng `NOW()` không kiểm soát trong test. Dùng `as_of` cố định để kiểm boundary:

- `as_of=17:19:59.999`: chưa quá hạn.
- `as_of=17:20:00.000`: deadline đã đến, **MISSING** nếu vẫn không có observation.
- `as_of=17:20:00.001`: tiếp tục missing.
- `completed_at=17:20:00.000`: đúng hạn theo quy tắc `completed_at≤due_at`.

**Không nhầm thời điểm tạo báo cáo 17:25 với deadline 17:20 hoặc event time của dữ liệu 09:00.**

## 11. PostgreSQL 15+: các bảng thử có phiên bản

Các đoạn SQL sau dành cho **database/schema kiểm thử cô lập**, không chạy seed trên production. Chúng mô tả mô hình tương thích PostgreSQL 15+ và các phép kiểm; production cần bổ sung raw fingerprint, outbox/ingest identity, authoritative source inventory, RBAC, row-level tenant isolation và transaction snapshot.

### 11.1. Schedule rule theo local time

```sql
CREATE TABLE dq_sched_rule (
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    slot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    time_zone TEXT NOT NULL,
    slot_local_time TIME NOT NULL,
    active_isodow INT[] NOT NULL,
    grace_minutes INT NOT NULL,
    seasonal_low BIGINT NOT NULL,
    seasonal_high BIGINT NOT NULL,
    effective_from DATE NOT NULL,
    effective_to DATE,
    approved_by TEXT NOT NULL,
    PRIMARY KEY (
        source_system,tenant_id,slot_id,policy_version
    ),
    CHECK (grace_minutes >= 0),
    CHECK (
        seasonal_low >= 0
        AND seasonal_high >= seasonal_low
    ),
    CHECK (
        effective_to IS NULL
        OR effective_to > effective_from
    )
);
```

`active_isodow` dùng mã ISO: Monday=1, …, Sunday=7. Trong production phải kiểm phần tử thuộc 1–7, không rỗng và không có rule phiên bản chồng hiệu lực; table này là DDL tối thiểu.

### 11.2. Ngoại lệ calendar có phê duyệt

```sql
CREATE TABLE dq_sched_override (
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    local_date DATE NOT NULL,
    slot_id TEXT NOT NULL,
    action TEXT NOT NULL,
    approval_status TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    approval_ref TEXT NOT NULL,
    calendar_version TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    PRIMARY KEY (
        source_system,tenant_id,local_date,
        slot_id,calendar_version
    ),
    CHECK (action IN ('SKIP')),
    CHECK (approval_status IN (
        'APPROVED','REVOKED','PENDING'
    ))
);
```

Với `slot_id='ALL'`, override áp cho cả AM và PM của ngày đó. Ví dụ chỉ triển khai **SKIP**, không tự coi `SHIFT` là SKIP; trường hợp dời lịch thực tế phải có **ngày/giờ và deadline thay thế** cùng rule/approval riêng.

### 11.3. Observation cho từng chu kỳ

```sql
CREATE TABLE dq_sched_observation (
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    local_date DATE NOT NULL,
    slot_id TEXT NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    observed_unique BIGINT NOT NULL,
    manifest_expected_unique BIGINT,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    assessed_unique BIGINT NOT NULL,
    accepted_unique BIGINT NOT NULL,
    quarantined_unique BIGINT NOT NULL,
    rule_version TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    PRIMARY KEY (
        source_system,tenant_id,local_date,slot_id
    ),
    CHECK (
      observed_unique >= 0
      AND assessed_unique >= 0
      AND accepted_unique >= 0
      AND quarantined_unique >= 0
    ),
    CHECK (
      manifest_expected_unique IS NULL
      OR manifest_expected_unique >= 0
    ),
    CHECK (assessed_unique <= observed_unique),
    CHECK (
      accepted_unique+quarantined_unique
      = assessed_unique
    )
);
```

**Lưu ý:** một observation row đã hoàn tất **không chứng minh** nó đã được consumer công bố; cần bảng publication riêng và accepted→fact/outbox parity. Bảng tối thiểu lưu **current observation**; production nên có **observation history append-only** để replay as-of và tránh retroactive overwrite.

### 11.4. Metric/incident evidence

```sql
CREATE TABLE dq_sched_incident (
    incident_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    local_date DATE NOT NULL,
    slot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    state TEXT NOT NULL,
    owner TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    UNIQUE (
      source_system,tenant_id,local_date,
      slot_id,policy_version,reason_code
    ),
    CHECK (state IN (
      'OPEN','ACKNOWLEDGED','RECOVERING','RECOVERED'
    ))
);
```

**Incident key** giúp dedup việc collector chạy lại. Không xóa incident cũ nếu schedule policy mới làm status thay đổi; lưu lịch sử state transitions, approval và `supersedes` ở triển khai thật.

## 12. SQL: seed lịch và đúng bảy observations

### 12.1. Quy tắc AM/PM

```sql
INSERT INTO dq_sched_rule (
    source_system,tenant_id,slot_id,policy_version,
    time_zone,slot_local_time,active_isodow,
    grace_minutes,seasonal_low,seasonal_high,
    effective_from,effective_to,approved_by
)
VALUES
(
  'ORDER_SNAPSHOT','T1','AM','schedule-v1',
  'Asia/Ho_Chi_Minh','09:00:00',ARRAY[1,2,3,4,5],
  20,80,120,'2026-12-01',NULL,'data-owner'
),
(
  'ORDER_SNAPSHOT','T1','PM','schedule-v1',
  'Asia/Ho_Chi_Minh','17:00:00',ARRAY[1,2,3,4,5],
  20,240,360,'2026-12-01',NULL,'data-owner'
);
```

### 12.2. Ngày tạm dừng giả định, đã duyệt

```sql
INSERT INTO dq_sched_override VALUES (
    'ORDER_SNAPSHOT','T1','2026-12-11','ALL',
    'SKIP','APPROVED','data-owner',
    '2026-12-01T09:00:00+07:00',
    'approval-demo-001','calendar-v1',
    'PLANNED_TEST_MAINTENANCE'
);
```

Đây là dữ liệu **tình huống học tập**. Không diễn giải nó thành lịch nghỉ quốc gia hoặc quyền tự ý skip nguồn thật.

### 12.3. Bảy observations có manifest closed/verified

```sql
INSERT INTO dq_sched_observation (
    source_system,tenant_id,local_date,slot_id,
    completed_at,source_snapshot_id,
    observed_unique,manifest_expected_unique,
    manifest_closed,manifest_verified,
    assessed_unique,accepted_unique,quarantined_unique,
    rule_version,evidence_ref
)
VALUES
('ORDER_SNAPSHOT','T1','2026-12-07','AM',
 '2026-12-07T09:08:00+07:00','snap-1207-AM',
 105,105,TRUE,TRUE,105,104,1,'dq-order-v4','ref-01'),
('ORDER_SNAPSHOT','T1','2026-12-07','PM',
 '2026-12-07T17:10:00+07:00','snap-1207-PM',
 310,310,TRUE,TRUE,310,308,2,'dq-order-v4','ref-02'),
('ORDER_SNAPSHOT','T1','2026-12-08','AM',
 '2026-12-08T09:06:00+07:00','snap-1208-AM',
 98,98,TRUE,TRUE,98,98,0,'dq-order-v4','ref-03'),
('ORDER_SNAPSHOT','T1','2026-12-08','PM',
 '2026-12-08T17:17:00+07:00','snap-1208-PM',
 300,300,TRUE,TRUE,300,297,3,'dq-order-v4','ref-04'),
('ORDER_SNAPSHOT','T1','2026-12-09','AM',
 '2026-12-09T09:09:00+07:00','snap-1209-AM',
 110,110,TRUE,TRUE,110,108,2,'dq-order-v4','ref-05'),
('ORDER_SNAPSHOT','T1','2026-12-09','PM',
 '2026-12-09T17:13:00+07:00','snap-1209-PM',
 325,325,TRUE,TRUE,325,321,4,'dq-order-v4','ref-06'),
('ORDER_SNAPSHOT','T1','2026-12-10','AM',
 '2026-12-10T09:07:00+07:00','snap-1210-AM',
 95,95,TRUE,TRUE,95,94,1,'dq-order-v4','ref-07');
```

**Không có observation 10/12 PM**. Đây là ý đồ để kiểm **missing cycle**; không thêm row `observed_unique=0` chỉ để ép SQL thấy một chu kỳ tồn tại.

## 13. SQL: sinh expected cycles từ rule và calendar

Đây là phép kiểm lõi. Tạo danh sách ngày **07–12/12/2026**, áp lịch thứ Hai–Sáu, tính deadline theo local time + IANA zone và `LEFT JOIN` observations **chỉ có sẵn trước as-of**.

```sql
WITH params AS (
    SELECT
      TIMESTAMPTZ '2026-12-10T17:25:00+07:00'
          AS as_of,
      'schedule-v1'::TEXT AS policy_version
),
days AS (
    SELECT
      DATE '2026-12-07' + g.n AS local_date
    FROM GENERATE_SERIES(0,5) AS g(n)
),
planned AS (
    SELECT
      r.source_system,r.tenant_id,r.slot_id,
      r.policy_version,r.seasonal_low,r.seasonal_high,
      d.local_date,
      ((d.local_date + r.slot_local_time)
        AT TIME ZONE r.time_zone) AS scheduled_at,
      r.grace_minutes
    FROM days d
    JOIN dq_sched_rule r
      ON EXTRACT(ISODOW FROM d.local_date)::INT
         = ANY(r.active_isodow)
     AND d.local_date>=r.effective_from
     AND (
        r.effective_to IS NULL
        OR d.local_date<r.effective_to
     )
    WHERE r.source_system='ORDER_SNAPSHOT'
      AND r.tenant_id='T1'
      AND r.policy_version='schedule-v1'
),
assessed AS (
    SELECT
      p.*,
      p.scheduled_at
        + p.grace_minutes*INTERVAL '1 minute'
          AS due_at,
      x.action AS override_action,
      o.completed_at,
      o.observed_unique,
      o.manifest_expected_unique,
      o.manifest_closed,
      o.manifest_verified,
      o.assessed_unique,
      o.accepted_unique,
      o.quarantined_unique,
      a.as_of
    FROM planned p
    CROSS JOIN params a
    LEFT JOIN dq_sched_override x
      ON x.source_system=p.source_system
     AND x.tenant_id=p.tenant_id
     AND x.local_date=p.local_date
     AND x.slot_id='ALL'
     AND x.calendar_version='calendar-v1'
     AND x.action='SKIP'
     AND x.approval_status='APPROVED'
     AND x.approved_at<=a.as_of
    LEFT JOIN dq_sched_observation o
      ON o.source_system=p.source_system
     AND o.tenant_id=p.tenant_id
     AND o.local_date=p.local_date
     AND o.slot_id=p.slot_id
     AND o.completed_at<=a.as_of
)
SELECT
    local_date,slot_id,scheduled_at,due_at,
    completed_at,observed_unique,
    CASE
      WHEN override_action='SKIP'
        THEN 'SKIPPED_APPROVED'
      WHEN completed_at IS NULL
       AND as_of<scheduled_at
        THEN 'NOT_DUE'
      WHEN completed_at IS NULL
       AND as_of<
         scheduled_at+grace_minutes*INTERVAL '1 minute'
        THEN 'WAITING_IN_GRACE'
      WHEN completed_at IS NULL
        THEN 'BLOCK_MISSED_CYCLE'
      WHEN manifest_closed IS DISTINCT FROM TRUE
        OR manifest_verified IS DISTINCT FROM TRUE
        OR manifest_expected_unique IS NULL
        THEN 'UNKNOWN_MANIFEST'
      WHEN observed_unique IS DISTINCT FROM
           manifest_expected_unique
        THEN 'BLOCK_SOURCE_COVERAGE'
      WHEN assessed_unique IS DISTINCT FROM
           observed_unique
        THEN 'UNKNOWN_EVALUATION'
      WHEN assessed_unique>0
       AND quarantined_unique::NUMERIC
         / assessed_unique > 0.02
        THEN 'BLOCK_ERROR_RATE'
      WHEN completed_at>scheduled_at
           +grace_minutes*INTERVAL '1 minute'
        THEN 'BLOCK_LATE_DELIVERY'
      WHEN observed_unique<seasonal_low
        OR observed_unique>seasonal_high
        THEN 'WARN_VOLUME_ANOMALY'
      ELSE 'PASS'
    END AS schedule_quality_status
FROM assessed
ORDER BY local_date,slot_id;
```

### 13.1. Kết quả expected khi as-of=17:25 ngày 10/12

```text
2026-12-07 AM  PASS
2026-12-07 PM  PASS
2026-12-08 AM  PASS
2026-12-08 PM  PASS
2026-12-09 AM  PASS
2026-12-09 PM  PASS
2026-12-10 AM  PASS
2026-12-10 PM  BLOCK_MISSED_CYCLE
2026-12-11 AM  SKIPPED_APPROVED
2026-12-11 PM  SKIPPED_APPROVED
[2026-12-12: no scheduled cycle]
```

Với as-of `16:30`, Thu PM là `NOT_DUE`; với `17:15` là `WAITING_IN_GRACE`; đúng `17:20` thì chuyển thành `BLOCK_MISSED_CYCLE` nếu vẫn chưa có observation. Friday chỉ được skip vì có **explicit approved override**.

### 13.2. Những giới hạn phải bổ sung khi triển khai thật

- SQL minh họa **chỉ áp override `ALL`** của fixture; nếu có override theo slot/cấp tenant, cần quy tắc ưu tiên, chống cùng ngày có hai overrides mâu thuẫn.
- Đoạn query chỉ kiểm `APPROVED` và `approved_at≤as_of`; production phải kiểm **approval chưa bị thu hồi, thời hạn áp dụng/expiry và phiên bản calendar bất biến**.
- PostgreSQL tự chuyển local time với `AT TIME ZONE`; với vùng DST, cần kiểm **nonexistent/ambiguous local times** trước hoặc theo policy rõ, không mặc định kết quả là hợp đồng nghiệp vụ.
- Nếu observation đã hoàn tất vào thời gian tương lai so với as-of, `LEFT JOIN` không thấy nó, đúng cho báo cáo **as-of**; production cần append-only historical observations để re-run tương đương.
- Bảng hiện hành không đủ chống concurrent events, conflicting source hashes và source snapshots được đổi hồi tố; phải có dữ liệu identity/raw/lineage riêng.
- `CASE` trả một status nổi bật, **không chứa mọi reason** của một cycle; production nên tính **reason array** rồi áp priority, không để `WARN` che `BLOCK`.
- Không có bảng accepted→fact reconciliation; phải kiểm riêng consumer publication quality.
- Dải seasonal_low/high là warning, trong khi **manifest completeness và deadline** là hard gates. Không hạ một hard gate vì model forecast cho kết quả thuận lợi.

## 14. SQL: đối soát tình trạng quan sát và bảo vệ mẫu số

### 14.1. Tổng unique và lỗi trên bảy kỳ đã có

```sql
SELECT
    COUNT(*) AS completed_cycles,
    SUM(observed_unique) AS observed_unique,
    SUM(assessed_unique) AS assessed_unique,
    SUM(accepted_unique) AS accepted_unique,
    SUM(quarantined_unique) AS quarantined_unique,
    ROUND(
      SUM(quarantined_unique)::NUMERIC
      / NULLIF(SUM(assessed_unique),0),6
    ) AS observed_error_rate
FROM dq_sched_observation
WHERE source_system='ORDER_SNAPSHOT'
  AND tenant_id='T1'
  AND completed_at<=TIMESTAMPTZ
    '2026-12-10T17:25:00+07:00';
```

Kết quả:

```text
completed_cycles    = 7
observed_unique     = 1343
assessed_unique     = 1343
accepted_unique     = 1330
quarantined_unique  = 13
observed_error_rate ≈ 0.00968 (0.968%)
```

**Không kết luận đã đủ tám chu kỳ** chỉ từ truy vấn trên. Nó được nhóm từ những observation **có mặt**, không có khả năng hiện ra Thu PM đang thiếu. Cần kết hợp output của expected-cycle planner ở mục 13.

### 14.2. Tỷ lệ lỗi: cần kiểm từng slot và global

```sql
SELECT
    local_date,slot_id,
    assessed_unique,quarantined_unique,
    ROUND(
      quarantined_unique::NUMERIC
      / NULLIF(assessed_unique,0),4
    ) AS quarantined_rate
FROM dq_sched_observation
WHERE source_system='ORDER_SNAPSHOT'
  AND tenant_id='T1'
ORDER BY local_date,slot_id;
```

Lớn nhất trong fixture là **2/110≈1,818%** ở Wed AM; nếu ngưỡng critical `>2%` trên mỗi slot thì bảy slot đều không vi phạm, nhưng vẫn phải có **hard gate độc lập cho missing Thu PM**. Nếu một slot chỉ nhận 2 records và có 1 lỗi, tỷ lệ 50% có độ nhiễu lớn; dù vậy, một **lỗi quyền truy cập/tiền critical** phải BLOCK theo severity riêng, không phụ thuộc min sample.

### 14.3. Baseline warning không đo source completeness

```sql
SELECT
    local_date,slot_id,
    observed_unique,manifest_expected_unique,
    CASE
      WHEN NOT manifest_closed OR NOT manifest_verified
        OR manifest_expected_unique IS NULL
        THEN 'UNKNOWN_MANIFEST'
      WHEN observed_unique<>manifest_expected_unique
        THEN 'BLOCK_SOURCE_COVERAGE'
      ELSE 'PASS_SOURCE_COVERAGE'
    END AS source_completeness
FROM dq_sched_observation
WHERE source_system='ORDER_SNAPSHOT'
  AND tenant_id='T1'
ORDER BY local_date,slot_id;
```

Fixture bảy cycles cho `PASS_SOURCE_COVERAGE`. **Ngày Thu PM không có dòng nào** — đó là missing schedule, phải do planner chỉ ra. Một nguồn không có manifest nhưng quan sát ít hơn baseline không cho phép nói “thiếu đúng 50 events”; phải báo **estimated volume drop** và **unknown authoritative source count**.

## 15. SQL: học median/MAD trên các cohort đủ bằng chứng

Bảng giả lập dưới gồm **8 điểm lịch sử độc lập** mỗi slot để minh họa phép tính. Nó **không dùng bảy observations của một tuần để tự suy baseline đáng tin**.

```sql
WITH history(slot_id,n) AS (
    VALUES
     ('AM', 92),('AM', 94),('AM', 96),('AM', 98),
     ('AM',102),('AM',104),('AM',106),('AM',108),
     ('PM',270),('PM',280),('PM',290),('PM',295),
     ('PM',305),('PM',310),('PM',320),('PM',330)
),
medians AS (
    SELECT
      slot_id,COUNT(*) AS sample_size,
      PERCENTILE_CONT(0.5)
        WITHIN GROUP(ORDER BY n) AS median_n
    FROM history
    GROUP BY slot_id
),
deviations AS (
    SELECT
      h.slot_id,
      ABS(h.n-m.median_n) AS abs_deviation
    FROM history h
    JOIN medians m ON m.slot_id=h.slot_id
),
mads AS (
    SELECT
      slot_id,
      PERCENTILE_CONT(0.5)
        WITHIN GROUP(ORDER BY abs_deviation) AS mad
    FROM deviations
    GROUP BY slot_id
)
SELECT
    m.slot_id,m.sample_size,
    m.median_n,d.mad,
    1.4826*d.mad AS scaled_mad,
    m.median_n-3*1.4826*d.mad AS low_raw,
    m.median_n+3*1.4826*d.mad AS high_raw
FROM medians m
JOIN mads d USING (slot_id)
ORDER BY m.slot_id;
```

Kết quả mong đợi:

| Slot | Sample | Median | MAD | Dải thô `median±3×1.4826×MAD` |
|---|---:|---:|---:|---|
| AM | 8 | 100 | 5 | ~[77,761; 122,239] |
| PM | 8 | 300 | 15 | ~[233,283; 366,717] |

Trong production, `sample_size=8` có thể **chưa đủ** để phê duyệt ước lượng phần đuôi; cần cohort phù hợp, confidence và quy tắc fallback. Dải thô này **không tự động thay** policy `80..120` / `240..360` đang có hiệu lực. Đổi threshold phải qua review/canary và lưu version.

## 16. Một phép đo khác: expected update coverage

Định nghĩa:

\[
update\_coverage=
\frac{\text{scheduled cycles đã hoàn tất theo hợp đồng}}
     {\text{scheduled cycles đến hạn, không được miễn}}.
\]

Tại 17:25, có 8 cycles **đến hạn**, 7 đã hoàn tất đúng hạn, 1 thiếu:

\[
update\_coverage = 7/8 = 87.5\%.
\]

**Không** đưa 2 cycles thứ Sáu đã được SKIP vào numerator của successful deliveries; chúng phải được đếm riêng và chưa đến hạn tại as-of 17:25 ngày thứ Năm. Nếu hệ thống cho phép một slot đến muộn và quyết định vẫn dùng nó, cần phân biệt:

- `on_time_cycle_rate`: completed_at≤due_at / due cycles.
- `eventually_delivered_rate`: completed đã được xác minh / due cycles tại một as-of mới.
- `missing_at_deadline_count`: số chu kỳ không có observation khi deadline vừa qua.
- `late_recovery_count`: số chu kỳ được hoàn tất sau deadline.
- `approved_skipped_count`: số chu kỳ miễn được duyệt.
- `unknown_measurement_count`: collector/source evidence chưa biết.

Một nguồn có eventually_delivered_rate 100% vào cuối ngày **vẫn có thể vi phạm SLA lúc 17:20**. Đừng sửa lịch sử on-time thành PASS sau khi chạy lại.

### 16.1. Chu kỳ dự kiến bằng 0 phải có bằng chứng

Nếu một ngày không có slot do weekday policy hoặc approved skip, **expected_due=0**. Không tự ghi `0/0=100%`; hiển thị `NOT_APPLICABLE / NO_SCHEDULED_CYCLE` kèm calendar/version. Nếu thiếu calendar hoặc zone conversion lỗi, đây là **UNKNOWN_SCHEDULE**, không phải “không có việc gì cần chạy”.

## 17. Alerts theo nhiều cổng và độ ưu tiên

| Điều kiện | Mức gợi ý | Tại sao |
|---|---|---|
| Missing scheduled slot sau due, không có override | **BLOCK** cho consumer phụ thuộc | Không có bằng chứng nguồn cập nhật |
| Manifest chưa final/verified | **UNKNOWN / BLOCK publish** | Chưa thể xác nhận completeness |
| Observed unique khác manifest expected | **BLOCK** | Source receipt không đủ/khác |
| Critical rule sai amount/PII/tenant | **BLOCK** | Không được dùng threshold tỷ lệ để che |
| Event freshness quá hạn trong slot đã giao | Theo freshness SLA | Có thể snapshot mới nhưng payload cũ |
| Volume ngoài dải mùa vụ nhưng manifest đủ | **WARN** trước điều tra | Volume có thể phản ánh nhu cầu thật |
| PSI/distribution drift trên baseline tương thích | **WARN/REVIEW** | Drift không tự chứng minh lỗi |
| Kỳ maintenance skip có approval đúng hạn | **SKIPPED_APPROVED** | Không có nghĩa một delivery đã thành công |
| Lịch chưa tới deadline | **NOT_DUE** | Không đưa vào pass rate |
| Monitor không tạo measurement đúng lịch | **UNKNOWN / MONITOR_FAILURE** | Không biến im lặng thành xanh |
| Baseline quá ít mẫu hoặc không tương thích | **NOT_COMPARABLE** | Không đánh giá chắc chắn seasonal anomaly |

**Priority gợi ý:** known critical BLOCK → UNKNOWN required evidence → WARN → PASS; **nhưng luôn giữ đủ reason codes**. Một quality engine nên tách `measurement_status`, `test_execution_status` và `consumer_readiness`; không lấy một metric `PASS` gắn cho cả dataset.

### 17.1. Finance và dashboard không cần cùng quyết định

Nếu Finance cần bản 17:00 trước 17:20 để quyết toán, **Thu PM missing lúc 17:25** phải **NOT_READY/BLOCK**, bất kể những slot trước đều pass và volume baseline bình thường. Một Ops dashboard có thể dùng **snapshot sáng** trong mode `READY_WITH_LIMITATIONS` nếu owner cho phép và **hiển thị as-of, thiếu snapshot chiều, expiry, không dùng cho quyết toán**. Đây là **policy theo use case**, không phải “miễn SLA” trên toàn dữ liệu.

## 18. Cảnh báo không phải cứ query lại là gửi lại

Một monitor chạy mỗi 1 phút có thể gặp `BLOCK_MISSED_CYCLE` liên tiếp 15 lần sau 17:20. Nếu mỗi lần đều page on-call, hệ thống tạo **alert storm** mà không bổ sung chứng cứ mới.

Dùng **incident identity** theo:

```text
(source, tenant, local_date, slot_id,
 schedule_policy_version, reason_code)
```

và các trường:

```text
first_seen_at, last_seen_at,
current_state, last_evidence_ref,
acknowledged_by, ticket_id,
escalation_level, recovery_confirmed_at
```

### 18.1. Dedup, cooldown, hysteresis

- **Dedup:** nhiều lần query cùng incident cập nhật `last_seen`, không tạo ticket mới.
- **Cooldown:** hạn chế tần suất notify lại, nhưng **không trì hoãn critical first alert**.
- **Hysteresis:** dùng ngưỡng mở/đóng khác nhau cho metric dao động như volume/lag; không biến mất hard missing condition.
- **Sustained breach:** cho warning nhiễu, ví dụ 3 lần đo liên tiếp; **không áp** cho privacy hoặc hard-deadline nếu policy yêu cầu tức thì.
- **Escalation:** nếu owner chưa ACK trước thời hạn, chuyển on-call/incident commander.
- **Recovery:** cần manifest/source version đúng, accepted→published reconciliation và acknowledgment nếu consumer đã dùng data cũ.
- **Silence/mute:** thay routing thông báo, **không** đổi trạng thái dữ liệu.

Khi bản 17:00 tới lúc 17:27, incident có thể **RECOVERING** sau khi có observation nhưng chỉ **RECOVERED** khi validation/publication và consumer checks đạt. SLA breach gốc vẫn nằm trong audit.

### 18.2. Cảnh báo không có “số liệu” cũng là cảnh báo

Nếu monitor chỉ tạo alert khi query trả row, việc source **không gửi gì** sẽ không tạo row và thường không có alert. Hãy điều phối monitoring từ **expected schedule** (scheduler hoặc calendar materialization), không từ ingestion callbacks. Đồng thời kiểm `expected metric observations per hour/day` để phát hiện **monitor mất nhịp**.

## 19. Java 17+: bộ đánh giá lịch và trạng thái

Ví dụ Java 17 dưới dùng `java.time`, `ZoneId` và kiểm time-zone ambiguity trước khi chuyển local datetime thành Instant. Đây là **logic kiểm thử/đánh giá trong bộ nhớ**; production phải lấy rule/approval/observations từ các kho đã phê duyệt và lưu kết quả bằng transaction/audit.

Bộ ví dụ có:

- Lịch AM/PM thứ Hai–Sáu, mỗi slot grace 20 phút.
- Ngày 11/12 skip **vì có approved exception trong fixture**.
- Bảy observations của bảng trên.
- As-of 16:30, 17:15, 17:25.
- Chặn source count/decision mismatch, rate lỗi vượt 2%, slot trễ và volume warning.
- Không xóa reason của các hard errors khác nếu phát hiện nhiều dấu hiệu.
- Kiểm kết quả `7 PASS, 1 missing` tại 17:25; accepted=1.330, errors=13.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.*;
import java.time.zone.ZoneRules;
import java.util.*;

public final class SeasonalScheduleAlertGate {
    private static final ZoneId ICT =
        ZoneId.of("Asia/Ho_Chi_Minh");
    private static final BigDecimal MAX_ERROR_RATE =
        new BigDecimal("0.02");

    record SlotRule(
        String id, LocalTime localTime,
        Set<DayOfWeek> activeDays,
        Duration grace,
        long volumeLow, long volumeHigh,
        String policyVersion
    ) {}

    record CycleKey(LocalDate date, String slot) {}

    record Observation(
        Instant completedAt, long rawUnique,
        Long verifiedManifestExpected,
        boolean manifestClosed, boolean manifestVerified,
        long assessed, long accepted, long quarantined
    ) {}

    record Result(
        CycleKey key, String status,
        Instant scheduledAt, Instant dueAt,
        List<String> reasons
    ) {}

    private static Instant strictInstant(
        LocalDate date, LocalTime time, ZoneId zone
    ) {
        LocalDateTime local = LocalDateTime.of(date,time);
        ZoneRules rules=zone.getRules();
        List<ZoneOffset> offsets=rules.getValidOffsets(local);
        if (offsets.size()!=1) {
            throw new IllegalStateException(
                "DST ambiguous/nonexistent local schedule: "
                + date + " " + time + " " + zone
            );
        }
        return OffsetDateTime.of(
            local,offsets.get(0)
        ).toInstant();
    }

    static Result evaluate(
        CycleKey key,
        SlotRule rule,
        Set<LocalDate> approvedSkipDays,
        Observation candidate,
        Instant asOf
    ) {
        Instant scheduled=strictInstant(
            key.date(),rule.localTime(),ICT
        );
        Instant due=scheduled.plus(rule.grace());
        List<String> reasons=new ArrayList<>();

        if (!rule.activeDays().contains(
                key.date().getDayOfWeek())) {
            return new Result(
                key,"NOT_SCHEDULED",scheduled,due,
                List.of("OUTSIDE_APPROVED_WEEKDAYS")
            );
        }

        if (approvedSkipDays.contains(key.date())) {
            // Fixture simplifies a real approved/versioned calendar.
            return new Result(
                key,"SKIPPED_APPROVED",scheduled,due,
                List.of("APPROVED_CALENDAR_SKIP")
            );
        }

        // The as-of view cannot see an observation completed later.
        Observation o=(candidate!=null
                && !candidate.completedAt().isAfter(asOf))
                ? candidate : null;

        if (o==null) {
            if (asOf.isBefore(scheduled))
                return new Result(
                    key,"NOT_DUE",scheduled,due,
                    List.of("FUTURE_SCHEDULED_SLOT")
                );
            if (asOf.isBefore(due))
                return new Result(
                    key,"WAITING_IN_GRACE",scheduled,due,
                    List.of("DEADLINE_NOT_REACHED")
                );
            return new Result(
                key,"BLOCK_MISSED_CYCLE",scheduled,due,
                List.of("NO_COMPLETED_OBSERVATION")
            );
        }

        boolean blocked=false,unknown=false,warning=false;

        if (!o.manifestClosed()
                || !o.manifestVerified()
                || o.verifiedManifestExpected()==null) {
            unknown=true;
            reasons.add("UNKNOWN_MANIFEST");
        } else if (o.rawUnique()!=
                o.verifiedManifestExpected()) {
            blocked=true;
            reasons.add("BLOCK_SOURCE_COVERAGE");
        }

        if (o.rawUnique()<0 || o.assessed()<0
                || o.accepted()<0 || o.quarantined()<0
                || o.assessed()>o.rawUnique()
                || o.accepted()+o.quarantined()
                   !=o.assessed()) {
            unknown=true;
            reasons.add("INVALID_DECISION_COUNTS");
        } else if (o.assessed()!=o.rawUnique()) {
            unknown=true;
            reasons.add("UNKNOWN_EVALUATION_COVERAGE");
        }

        if (o.completedAt().isAfter(due)) {
            blocked=true;
            reasons.add("BLOCK_LATE_DELIVERY");
        }

        if (o.rawUnique()<rule.volumeLow()
                || o.rawUnique()>rule.volumeHigh()) {
            warning=true;
            reasons.add("WARN_SEASONAL_VOLUME");
        }

        if (o.assessed()>0 && o.quarantined()>=0) {
            BigDecimal errorRate=
                BigDecimal.valueOf(o.quarantined())
                .divide(
                    BigDecimal.valueOf(o.assessed()),
                    MathContext.DECIMAL64
                );
            if (errorRate.compareTo(MAX_ERROR_RATE)>0) {
                blocked=true;
                reasons.add("BLOCK_ERROR_RATE");
            }
        } else if (o.assessed()==0) {
            unknown=true;
            reasons.add("UNMEASURABLE_EMPTY_DECISION_RATE");
        }

        String state=blocked ? "BLOCK"
            : unknown ? "UNKNOWN"
            : warning ? "WARN"
            : "PASS";
        return new Result(
            key,state,scheduled,due,List.copyOf(reasons)
        );
    }

    private static void put(
        Map<CycleKey,Observation> observations,
        String localDate,String slot,
        String localCompletedTime,
        long observed,long errors
    ) {
        LocalDate date=LocalDate.parse(localDate);
        Instant completed=OffsetDateTime.parse(
            localDate+"T"+localCompletedTime+"+07:00"
        ).toInstant();
        observations.put(
            new CycleKey(date,slot),
            new Observation(
                completed,observed,observed,true,true,
                observed,observed-errors,errors
            )
        );
    }

    private static Instant asOf(
        String localDateTime
    ) {
        return OffsetDateTime.parse(
            localDateTime+"+07:00"
        ).toInstant();
    }

    static Map<CycleKey,Result> evaluateWeek(
        Map<String,SlotRule> rules,
        Set<LocalDate> approvedSkips,
        Map<CycleKey,Observation> observations,
        Instant asOf
    ) {
        Map<CycleKey,Result> results=new LinkedHashMap<>();
        LocalDate date=LocalDate.of(2026,12,7);
        LocalDate through=LocalDate.of(2026,12,12);

        while (!date.isAfter(through)) {
            for (SlotRule rule : rules.values()) {
                if (!rule.activeDays().contains(
                        date.getDayOfWeek()))
                    continue;
                CycleKey key=new CycleKey(date,rule.id());
                results.put(
                    key,evaluate(
                        key,rule,approvedSkips,
                        observations.get(key),asOf
                    )
                );
            }
            date=date.plusDays(1);
        }
        return results;
    }

    private static long count(
        Map<CycleKey,Result> results,String status
    ) {
        return results.values().stream()
            .filter(r -> r.status().equals(status))
            .count();
    }

    static void check(boolean value,String message) {
        if (!value) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Set<DayOfWeek> weekdays=EnumSet.range(
            DayOfWeek.MONDAY,DayOfWeek.FRIDAY
        );
        Map<String,SlotRule> rules=new LinkedHashMap<>();
        rules.put("AM",new SlotRule(
            "AM",LocalTime.of(9,0),weekdays,
            Duration.ofMinutes(20),80,120,"schedule-v1"
        ));
        rules.put("PM",new SlotRule(
            "PM",LocalTime.of(17,0),weekdays,
            Duration.ofMinutes(20),240,360,"schedule-v1"
        ));

        Set<LocalDate> approvedSkips=Set.of(
            LocalDate.of(2026,12,11)
        );
        Map<CycleKey,Observation> observations=
            new HashMap<>();

        put(observations,"2026-12-07","AM","09:08:00",105,1);
        put(observations,"2026-12-07","PM","17:10:00",310,2);
        put(observations,"2026-12-08","AM","09:06:00", 98,0);
        put(observations,"2026-12-08","PM","17:17:00",300,3);
        put(observations,"2026-12-09","AM","09:09:00",110,2);
        put(observations,"2026-12-09","PM","17:13:00",325,4);
        put(observations,"2026-12-10","AM","09:07:00", 95,1);

        CycleKey thuPm=new CycleKey(
            LocalDate.of(2026,12,10),"PM"
        );
        Map<CycleKey,Result> before=evaluateWeek(
            rules,approvedSkips,observations,
            asOf("2026-12-10T16:30:00")
        );
        check(before.get(thuPm).status().equals(
                "NOT_DUE"),"16:30 is not due");

        Map<CycleKey,Result> inGrace=evaluateWeek(
            rules,approvedSkips,observations,
            asOf("2026-12-10T17:15:00")
        );
        check(inGrace.get(thuPm).status().equals(
                "WAITING_IN_GRACE"),"17:15 is within grace");

        Map<CycleKey,Result> late=evaluateWeek(
            rules,approvedSkips,observations,
            asOf("2026-12-10T17:25:00")
        );
        check(late.get(thuPm).status().equals(
                "BLOCK_MISSED_CYCLE"),"17:25 is missing");
        check(count(late,"PASS")==7,
              "Seven cycles should PASS");
        check(count(late,"BLOCK_MISSED_CYCLE")==1,
              "One missing due cycle");
        check(count(late,"SKIPPED_APPROVED")==2,
              "Two approved skipped slots");
        check(late.size()==10,
              "Ten weekday slots in 7..11 Dec");

        long total=0, errors=0;
        for (Observation o : observations.values()) {
            total+=o.rawUnique();
            errors+=o.quarantined();
        }
        check(total==1343,"Observed total");
        check(errors==13,"Quarantined total");
        check(total-errors==1330,"Accepted total");

        for (Result result : late.values())
            System.out.println(
                result.key()+" "+result.status()+
                " "+result.reasons()
            );
        System.out.println(
            "PASS fixture: 7 delivered, 1 missing, "
            + "2 approved skips, raw 1343, errors 13"
        );
    }
}
```

### 19.1. Giới hạn của ví dụ Java

1. Tập `approvedSkipDays` giả định approval đúng. Trong sản xuất phải kiểm **scope, approver, effective time, revocation, expiry, version và evidence**, không tự đưa ngày vào `Set` để im lặng nguồn.
2. Bộ đánh giá dùng memory map, chưa có **immutable observation history**, source manifest/key checksums, durable incident idempotency hoặc publisher.
3. `ZoneRules.getValidOffsets` kiểm được local time không tồn tại/mơ hồ; khi trả 0/2 offsets, code fail để đòi policy DST rõ, **không tự chọn**.
4. `MathContext.DECIMAL64` đủ cho demo error rate, nhưng mọi tỷ lệ production phải kiểm domain, numeric precision, overflow và sample minimum.
5. `approvedSkips` hiện áp cả ngày; production cần day+slot, ưu tiên override cụ thể và phát hiện conflict.
6. Chương trình không sinh lịch từ source inventory hay kiểm mọi tenant; đây là một fixture có lịch đã biết.
7. Một observation có `completed_at≤as_of` không tự chứng minh snapshot đã được published/consumer đọc; cần các cổng riêng.
8. Nếu raw=0 và manifest verified expected=0, code gắn `UNKNOWN` vì chưa có policy `EMPTY_VALID`; có thể bổ sung nhánh có approval.
9. Các ngưỡng 2%, 20 phút, volume bands là ví dụ, không phải chuẩn chung của lĩnh vực chất lượng dữ liệu.
10. Code báo nhiều reason codes và chọn BLOCK ưu tiên UNKNOWN/WARN, nhưng production còn phải kiểm critical errors theo business rule và per-consumer hard gates.

## 20. Giám sát monitor và kế hoạch alert cũng cần kiểm

Một hệ thống có lịch dự kiến, nhưng nếu **collector không chạy** lúc 17:25, không có row trạng thái missing; người dùng có thể thấy biểu đồ cũ 100% PASS. Vì vậy phải có hai heartbeat:

- **Source/cycle monitor:** kiểm từng expected update và evidence source.
- **Monitor-of-monitor:** kiểm rằng **mỗi expected evaluation tick** đã chạy và ghi observation, kể cả khi source không có dữ liệu.

Ví dụ metric collector chạy mỗi 5 phút trong 1 giờ: `12 expected evaluations`. Nếu chỉ có 9 evaluations đã ghi, measurement coverage:

\[
9/12=75\%.
\]

Không báo “9/9 evaluations đều PASS nên hệ thống 100% tốt” khi **3 kỳ chưa được đo**. Trạng thái đúng là `UNKNOWN_MEASUREMENT_GAP`, kèm expected tick list, collector owner và lời cảnh báo rằng data quality chưa được xác minh.

### 20.1. Chỉ số cần hiển thị

| Metric | Numerator/denominator hoặc đơn vị | Mục đích |
|---|---|---|
| `scheduled_due_cycles` | Count expected deadline≤as-of, trừ approved SKIP | Mẫu số đúng cho lịch |
| `on_time_completed_cycles` | Completed≤due | Timeliness thực tế |
| `missing_at_deadline_cycles` | Due nhưng không có completed evidence | Phát hiện vắng snapshot |
| `late_recovered_cycles` | Hoàn tất sau due | Phân biệt SLA breach và recovery |
| `approved_skipped_cycles` | Approved calendar SKIP | Audit miễn trừ |
| `unapproved_override_attempts` | Override thiếu quyền/version | Chặn policy abuse |
| `source_receipt_coverage` | Observed unique / verified manifest expected | Completeness theo slot |
| `seasonal_volume_deviation` | Actual vs approved cohort band | Spike/drop theo mùa vụ |
| `decision_coverage` | Classified unique / raw unique | Kiểm silent drops |
| `observed_error_rate` | Quarantined unique / assessed unique | Theo dõi lỗi |
| `accepted_published_key_diff` | Symmetric diff keys và value mismatches | Publication integrity |
| `monitoring_tick_coverage` | Recorded measurements / expected evaluations | Monitor the monitor |
| `alert_detection_latency` | Alert first_seen−due | Độ trễ phát hiện |
| `incident_ack_latency` | Ack−first_seen | Quy trình xử lý |
| `baseline_sample_size` | Theo cohort | Độ tin cậy của dải mùa vụ |
| `baseline_age` | As-of−last review/effective snapshot | Baseline đã cũ chưa |
| `alert_false_positive_rate` | Investigated false alarms / reviewed alarms | Hiệu chỉnh policy |
| `missed_incident_rate` | Incidents discovered independently / relevant periods | Đo false negatives |
| `waiver_coverage/age` | Skipped/shifted cycles theo owner/expiry | Phát hiện miễn trừ kéo dài |

**Nhãn bắt buộc:** `source,tenant,slot,calendar_version,policy_version,time_zone,window,as_of,manifest_status,owner`. Nếu report tổng hợp nhiều nguồn, phân nhóm trước khi lấy average, tránh Simpson’s paradox khi tỷ trọng source thay đổi.

## 21. Thử nghiệm và phát hành threshold/calendar mới

Điều chỉnh alert policy có thể làm giảm false alerts nhưng cũng tạo **false negatives nguy hiểm**. Quy trình gợi ý:

1. **Đóng băng bài toán:** source, consumer, SLA deadline, last known incidents, missed cycles và baseline cohorts.
2. **Xác định lỗi loại I/II:** false positive (báo nhầm) và false negative (bỏ sót nguồn hỏng); ưu tiên hard failures.
3. **Chọn dữ liệu lịch sử:** đủ mùa vụ/slot/weekday/campaign, có incident labels và approval.
4. **Loại/đánh dấu baseline contamination:** lịch sử sự cố không được mặc định làm “bình thường mới”.
5. **Thiết kế candidate policy version** với effective time, owner và rollback.
6. **Dry-run/backtest:** chạy old/new policy trên **cùng source snapshots và as-of points**.
7. **So alert parity:** incidents nào còn phát hiện, bị bỏ, phát hiện sớm/muộn, pages được tiết kiệm.
8. **Chạy canary/shadow:** tính candidate alerts nhưng chưa thay gating production.
9. **Kiểm các ngày nghỉ/giờ DST/biên deadline:** old/new schedules và approval scope.
10. **Duyệt risk:** source owner, consumer owner, security/Finance khi cần.
11. **Phát hành có version:** cả schedule, calendar override, baseline và alert routing.
12. **Theo dõi sau phát hành:** alert detection latency, false positives, false negatives, missing source events và consumer complaints.
13. **Rollback/restore:** khôi phục policy cũ có audit; không xóa incidents đã tạo.
14. **Cập nhật runbook:** ai được sửa lịch, ai được mute thông báo, ai được cho phép consumer dùng data chưa đầy đủ.

### 21.1. Shadow comparison không chỉ đếm “ít alert hơn”

Ví dụ candidate tăng grace từ 20 lên 40 phút:

- Trước: bản 17:00 đến 17:27 → báo muộn ở 17:20.
- Sau: vẫn coi đúng hạn nếu deadline 17:40.

Số alerts giảm, nhưng **Finance cần snapshot lúc 17:20** có thể mất dữ liệu 20 phút. Hãy so **cost của missed SLA và consumer impact**, không chỉ số pages giảm. Nếu nguồn đổi contract chính thức sang deadline 17:40, phải có consumer approval và effective date; không tự đổi silent.

## 22. Ma trận kiểm thử cho lịch và mùa vụ

| Test | Điều kiện đưa vào | Kết quả mong đợi |
|---|---|---|
| S01 | 16:30 Thu, PM chưa đến | `NOT_DUE` |
| S02 | 17:15 Thu, PM chưa đến | `WAITING_IN_GRACE` |
| S03 | 17:20 Thu, PM chưa đến | `BLOCK_MISSED_CYCLE` |
| S04 | 17:25 Thu, PM chưa đến | `BLOCK_MISSED_CYCLE` |
| S05 | PM đến đúng 17:20 | Không vi phạm deadline |
| S06 | PM đến 17:27 | `BLOCK_LATE_DELIVERY`/RECOVERED_LATE |
| S07 | Fri 11/12 approved skip both slots | 2 `SKIPPED_APPROVED` |
| S08 | Fri skip chưa approval | Không dùng SKIP; alert khi đến hạn |
| S09 | Saturday ngoài lịch | Không sinh expected cycle |
| S10 | Policy đổi giờ 17→17:30 | Version/effective transition có audit |
| S11 | Override hết hạn hoặc bị revoked | Không im lặng dùng override cũ |
| S12 | DST local hour bị lặp/không tồn tại | Explicit DST resolution/UNKNOWN |
| S13 | Snapshot đến nhưng manifest chưa chốt | `UNKNOWN_MANIFEST` |
| S14 | Manifest expected 320, observed 300 | `BLOCK_SOURCE_COVERAGE` dù seasonal band PASS |
| S15 | Manifest expected=observed=0, allowed empty | `EMPTY_VALID` theo policy, không 0/0 |
| S16 | Collector không ghi row | `MISSING_MEASUREMENT` |
| S17 | AM count 100, PM count 300 | Đều trong seasonal band, không cảnh báo giả |
| S18 | AM count 200 nhưng manifest đủ | `WARN_VOLUME_ANOMALY`, không tự gọi source thiếu |
| S19 | PM missing, baseline forecast 300 | Missing cycle hard BLOCK, không điền volume=0 rồi học baseline |
| S20 | Baseline MAD=0 | Fallback tolerance/UNKNOWN, không divide zero |
| S21 | Cohort baseline có n=2 | `BASELINE_NOT_READY`, không overconfident |
| S22 | Holiday/campaign đã duyệt | Comparable cohort/version đúng |
| S23 | Critical PII error rate 0,01% | BLOCK theo severity dù rate thấp |
| S24 | Source heartbeat mới nhưng snapshot cũ | Source schedule still BLOCK |
| S25 | Accepted→fact thiếu keys, count bằng | FULL OUTER key diff phát hiện |
| S26 | Lần collector thứ hai đánh lại same as-of | No duplicate incident/ticket |
| S27 | Alert muted, nguồn vẫn thiếu | Data gate vẫn BLOCK |
| S28 | Recovery lúc 17:27 | Incident hồi phục có chứng cứ, SLA breach giữ |
| S29 | Timestamp tương lai do lỗi clock | INVALID_CLOCK, không freshness âm PASS |
| S30 | Lịch theo Asia/Ho_Chi_Minh nhưng dùng UTC làm giờ local | Test bắt lệch deadline 7 giờ |
| S31 | Cùng tên slot ở tenant khác | Không cross-tenant counts/schedules |
| S32 | Baseline tự cập nhật qua sự cố mất dữ liệu | Backtest phát hiện suppression rủi ro |
| S33 | Source snapshot mới đến sau as-of lịch sử | Historical result không bị nhìn trước |
| S34 | Same date có override ALL và slot-specific mâu thuẫn | BLOCK_CALENDAR_CONFLICT |
| S35 | Source nghỉ do lỗi nhưng operator gắn SKIP hồi tố | Không xóa SLA breach, cần audit/approval |

**Không nhất thiết chạy đủ 35 cases trên mỗi pull request**, nhưng nên đưa các boundary cases vào unit CI, PostgreSQL schedule/manifest assertions vào integration CI, policy backtest vào release và alert-to-on-call smoke test vào staging/canary.

## 23. Runbook khi có cảnh báo mùa vụ/lịch

Với Thu PM missing lúc 17:25, người trực nên:

1. **Xác định đúng scope:** source `ORDER_SNAPSHOT`, tenant T1, local date 10/12, slot PM, policy `schedule-v1`, timezone ICT, as-of 17:25.
2. **Xác minh schedule:** slot có tồn tại trong contract? đúng effective date/weekday? Due 17:20 có chính xác không?
3. **Kiểm calendar/waiver:** có SKIP/SHIFT hợp lệ, approved trước hạn, chưa thu hồi, đúng slot/tenant không?
4. **Kiểm monitor health:** collector có đánh giá đúng tick? có stale cached observation hay không?
5. **Kiểm source và manifest:** snapshot ID, closed/verified flag, source offset/file list, partition inventory, heartbeat vs business data.
6. **Kiểm transaction/publication:** source có tạo snapshot nhưng storage commit thất bại? publication outbox pending? Consumer nhận version nào?
7. **Đánh giá baseline seasonal:** actual volume có bao nhiêu nếu snapshot có mặt; forecast chỉ là estimate, không thay manifest.
8. **Kiểm DQ hard gates:** critical errors, source receipt, accepted→fact keys/values, quyền truy cập và latency.
9. **Xác định tác động:** Finance deadline, Ops preview, affected partitions, lỗi tiền/key/PII, downstream SLA.
10. **Điều phối owner:** source on-call, platform, domain/business owner, security nếu có.
11. **Khôi phục có kiểm soát:** retry source, xử lý manifest, repair reference, backfill/replay với run/version và idempotency.
12. **Nếu giao muộn:** lưu first breach, recovered_at, on-time SLA failure và công bố revision nếu cần.
13. **Xác minh sau sửa:** complete source evidence, fact parity, no duplicate publication, calendar state, owner approval.
14. **Đóng incident:** root cause, regression test, policy/baseline review, không xóa lịch sử missed deadline.

**Không được sửa raw event time, ngày local hay thêm manifest giả** để chuyển cảnh báo thành PASS. Nếu contract thực sự cần đổi, quy trình là **policy change có phê duyệt và effective date**, không phải chỉnh data evidence.

## 24. Bài thực hành có đáp án

### 24.1. Bài tập A — Chưa đến giờ không phải sự cố

Nguồn chạy ngày làm việc lúc 09:00 và 17:00 ICT, mỗi slot grace 20 phút. Hôm nay là thứ Năm, as-of 16:30, snapshot mới nhất 09:07.

**Yêu cầu:** Phân loại slot 17:00 và đánh giá ngưỡng freshness tĩnh 30 phút.

**Đáp án A:** Slot chiều **NOT_DUE** vì thời điểm scheduled 17:00 còn ở tương lai. Độ cũ của snapshot sáng >7 giờ không phải bằng chứng missed update cho nguồn batch 2 lần/ngày. Vẫn cần kiểm publication freshness của consumer nếu SLA consumer yêu cầu dữ liệu sớm hơn.

### 24.2. Bài tập B — Đúng deadline và sau deadline

Slot PM 17:00, grace 20 phút, không có observation. Xét as-of `17:19:59`, `17:20:00`, `17:25:00`.

**Đáp án B:** Lần lượt **WAITING_IN_GRACE**, **BLOCK_MISSED_CYCLE**, **BLOCK_MISSED_CYCLE**. Quy tắc bài dùng `as_of≥due_at` để cảnh báo thiếu; snapshot hoàn tất **đúng 17:20:00** vẫn đúng hạn nếu evidence đã có tại as-of.

### 24.3. Bài tập C — Không có thông báo vì source không gửi gì

Monitor chỉ truy vấn bảng observations, dashboard trả toàn row PASS: Mon AM/PM, Tue AM/PM, Wed AM/PM và Thu AM. Thu PM không có row nên dashboard không hiển thị.

**Đáp án C:** Monitor **bỏ sót một expected cycle**, không thể kết luận tất cả đã PASS. Phải **generate expected schedule→LEFT JOIN observation** để sinh Thu PM `BLOCK_MISSED_CYCLE` sau 17:20.

### 24.4. Bài tập D — Đếm update coverage

Tính đến Thu 17:25, có 8 slot đúng lịch đã đến hạn, 7 slot hoàn tất đúng hạn và 1 slot chưa đến. Có thêm hai slot thứ Sáu được duyệt SKIP.

**Đáp án D:** `on_time_update_coverage=7/8=87.5%`. Hai SKIP không tính là completed successes và không thuộc mẫu số **đến hạn** hiện tại; báo riêng `approved_skips=2` cho phạm vi lịch đã lên kế hoạch.

### 24.5. Bài tập E — Ngày nghỉ được phê duyệt

Thứ Sáu 11/12/2026 trong fixture có approved maintenance SKIP cho AM/PM; thứ Bảy không có lịch. Một nhân viên khác tự tắt alert ở tối thứ Năm mà không tạo approval.

**Đáp án E:** Thứ Sáu: **2 SKIPPED_APPROVED** theo calendar-version fixture, thứ Bảy: **không có scheduled cycles**. Mute alert tối thứ Năm **không** xóa nghĩa vụ Thu PM hoặc biến thiếu dữ liệu thành PASS. Ngày 11/12 là **ngoại lệ mô phỏng**, không phải lịch nghỉ chính thức.

### 24.6. Bài tập F — Seasonality khiến ngưỡng chung sai

AM thường 100 events; PM thường 300 events. Một ngưỡng trung bình chung 200±20% tạo dải [160,240].

**Đáp án F:** AM=100 bị báo **low volume** dù bình thường; PM=300 bị báo **high volume** dù bình thường. Dùng cohort AM `80..120` và PM `240..360`, có evidence và owner approval. Không dùng dải volume để che hard missing cycle.

### 24.7. Bài tập G — Median và MAD

AM history `92,94,96,98,102,104,106,108`. Tính median, MAD và dải `median±3×1.4826×MAD`.

**Đáp án G:** Median `100`, absolute deviations sorted `2,2,4,4,6,6,8,8`, MAD `5`, scaled MAD `7.413`. Dải **[77.761,122.239]**. Đây là dải thống kê minh họa, không thay policy `80..120` nếu chưa qua phê duyệt. Với n=8 nên xem confidence và cohort stability.

### 24.8. Bài tập H — Volume dự báo không phải manifest

Thu PM chưa có snapshot. Baseline PM trung bình 300 và dải bình thường 240..360.

**Yêu cầu:** Có thể khẳng định chính xác “thiếu 300 events” không?

**Đáp án H:** **Không**. Có thể nói **thiếu một scheduled cycle** và **baseline volume expected khoảng 300**. Số unique events thiếu **không biết theo authoritative manifest** cho đến khi có source manifest/key inventory.

### 24.9. Bài tập I — Số lỗi không làm mất lịch

Bảy cycles hoàn tất có số raw unique `105,310,98,300,110,325,95` và quarantined `1,2,0,3,2,4,1`.

**Đáp án I:** Raw `1343`, quarantined `13`, accepted `1330`; observed error rate `13/1343≈0.968%`. Dù nhỏ hơn hard threshold minh họa 2%, **Thu PM vẫn missing** và overall schedule gate BLOCK. Không dùng lỗi thấp để tuyên bố tất cả nguồn đã đến.

### 24.10. Bài tập J — Đến muộn nhưng cuối cùng hoàn tất

Thu PM hoàn tất lúc 17:27; deadline 17:20. Monitor đã tạo incident lúc 17:21.

**Đáp án J:** Ở 17:25 **BLOCK_MISSED_CYCLE**; đến 17:30 có thể ghi **RECOVERED_LATE/BLOCK_LATE_DELIVERY** kèm snapshot/manifest, và chỉ cho consumer dùng khi các quality gates khác PASS. **SLA breach lịch sử vẫn tồn tại**; không sửa incident thành “chưa từng vi phạm”.

### 24.11. Bài tập K — Quan sát không đủ evidence

Slot 17:00 đến lúc 17:11, observed unique=300 trong dải PM, nhưng manifest chưa closed và chưa xác minh.

**Đáp án K:** **UNKNOWN_MANIFEST**, không PASS chỉ vì đúng giờ và volume bình thường. Không biết có thiếu source partitions/records hay không. Chờ manifest, kiểm source identity/receipt, rule validations và accepted→published parity.

### 24.12. Bài tập L — Critical error dù seasonal band bình thường

PM observed 300 events trong dải 240..360, nhưng 1 event bị xác nhận lộ dữ liệu cross-tenant. Observed error rate là `1/300≈0.333%`.

**Đáp án L:** **BLOCK critical security incident** dù dưới 2%. Một tỷ lệ tổng không triệt tiêu quy tắc quyền riêng tư/cross-tenant. Cách ly dữ liệu, truy vết consumer exposure, escalation phù hợp.

### 24.13. Bài tập M — Baseline bị nhiễm sự cố

Nguồn PM mất gần một nửa dữ liệu mỗi ngày trong một tuần do lỗi phân vùng. Model tự cập nhật baseline hằng ngày; sau một tuần, volume 150 được coi là “bình thường”.

**Đáp án M:** Đây là **baseline contamination** và false-negative risk. Pin approved baseline, loại/đánh dấu incident windows khỏi training, đánh giá source completeness từ manifest độc lập, review changes với owner. Không tự nâng/lùi dải cảnh báo dựa trên dữ liệu đang lỗi.

### 24.14. Bài tập N — Kiểm collector im lặng

Collector đáng lẽ chạy 12 lần trong một giờ, nhưng chỉ ghi 9 observations, cả 9 đều PASS.

**Đáp án N:** Measurement coverage **9/12=75%**. Không tuyên bố “100% hệ thống tốt”; còn **3 missed monitoring ticks** phải có `MISSING_MEASUREMENT/UNKNOWN_MONITOR_HEALTH`, owner và điều tra.

### 24.15. Bài tập O — Deadline theo múi giờ

Thu 10/12/2026 slot PM scheduled 17:00 ICT, grace 20 phút, monitor as-of 17:25 ICT.

**Đáp án O:** `scheduled_at=10:00 UTC`, `due_at=10:20 UTC`, `as_of=10:25 UTC`. Phải BLOCK nếu không có observation. Nếu nhầm 17:00 local thành 17:00 UTC, cảnh báo sẽ **trễ 7 giờ**, có thể mất SLA.

### 24.16. Bài tập P — Chọn policy cho hai consumer

Finance cần snapshot PM đúng 17:20 để chốt; dashboard Ops được phép hiển thị bản AM ở chế độ tạm. Thu 17:25 PM vẫn thiếu, nhưng tất cả bảy cycles trước đều hoàn tất.

**Đáp án P:** **Finance NOT_READY/BLOCK** vì thiếu source update bắt buộc. Ops **có thể READY_WITH_LIMITATIONS** nếu owner phê duyệt, công khai `as-of=09:07`, nêu PM missing, expiry, không sử dụng cho settlement. Một dashboard xanh cho bảy kỳ trước **không** chứng minh kỳ hiện tại đủ dùng.

## 25. Các lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Dùng `NOW()−MAX(event_at)>30m` cho mọi source | Báo giả giữa hai batch | Schedule-aware expected cycles |
| Giám sát chỉ trên observations có mặt | Không thấy chu kỳ vắng | Generate expected schedule + LEFT JOIN |
| Xem `NOT_DUE` là PASS | Thổi phồng success rate | State riêng và denominator đúng |
| Xem `SKIPPED_APPROVED` là delivered | Đếm sai SLA | Skipped riêng với approval |
| Không có policy version/effective date | Không tái hiện quyết định | Immutable/versioned calendar |
| Tự thêm holiday để dập alert | Che source outage | Owner approval và expiry |
| Mute alert và coi data PASS | Consumer dùng thiếu dữ liệu | Alert routing khác quality gate |
| Nhầm local time với UTC | Đánh sai deadline | IANA zone + boundary tests |
| Tự xử lý DST ambiguous/gap | Lệch lịch | Explicit DST policy |
| Chỉ dùng global last event | Một source/partition mới che nguồn cũ | Per-source/slot/partition evidence |
| Dùng baseline chung AM/PM | False spike/drop | Comparable seasonal cohorts |
| Coi baseline count là verified manifest | Kết luận missing event sai | Forecast anomaly vs authoritative coverage |
| Học baseline trên incident windows | Coi outage là mùa vụ | Freeze/review baseline |
| MAD=0 thì coi threshold 0 | Alert mọi biến động nhỏ | Floor/fallback/small-sample policy |
| Không kiểm sample size | Ngưỡng thiếu tin cậy | Confidence/BASELINE_NOT_READY |
| Lọc bỏ zero-volume slots | Che nguồn không giao | Expected cycle + EMPTY_VALID policy |
| Source gửi 0 nhưng không manifest | “Không có việc” giả | UNKNOWN_MANIFEST |
| Giao muộn rồi xóa breach | Sai SLO lịch sử | RECOVERED_LATE + retained incident |
| Một heartbeat mới làm update PASS | Có thể không có business snapshot | Verify complete snapshot/manifest |
| Volume trong band nên bỏ qua lỗi tiền | Lọt hard failure | Independent quality gates |
| Chỉ lưu một reason | Mất nguyên nhân đồng thời | Reason arrays + severity |
| Cooldown critical alert lần đầu | Phát hiện muộn | Priority exceptions |
| Không monitor collector | Dashboard xanh khi monitor chết | Expected measurement ticks |
| Đổi policy rồi ghi đè lịch sử | Không audit/backtest được | Revision/supersedes |
| Chỉ đếm số alert giảm sau tuning | False negative tăng | Incident recall + consumer impact |
| Dùng as-of query nhìn observation tương lai | Replay sai lịch sử | Append-only as-of evidence |

## 26. Ghi nhớ

**Điều chỉnh cảnh báo theo mùa vụ và lịch cập nhật** cần bắt đầu từ **hợp đồng chu kỳ có nguồn, tenant, IANA timezone, slot, ngày hiệu lực, deadline và calendar approval**, chứ không bắt đầu từ một ngưỡng `MAX(event_at)` toàn cục. Sinh **expected cycles độc lập với observations**, giữ `NOT_DUE / WAITING_IN_GRACE / SKIPPED_APPROVED / BLOCK_MISSED_CYCLE` tách biệt, rồi kiểm **manifest/source completeness, decision coverage, chất lượng và publication**. Dùng **baseline theo slot/weekday/seasonal cohort có version** để giảm false volume alerts, nhưng **không biến forecast thành authoritative manifest** và không nới hard deadline tùy tiện. Với fixture, **7 cycles hoàn tất (1.343 unique; 13 quarantined), 1 Thu PM thiếu sau 17:20 và 2 Fri SKIP được duyệt**: tại 17:25, **overall BLOCK** bất kể error rate ~0,968% và mọi volume nằm trong band. Chính sách alert tốt phải **bảo toàn evidence, tiêu chí consumer, lịch sử breach, quyền phê duyệt và khả năng replay/đối soát**, thay vì chỉ giảm số lần chuông reo.
