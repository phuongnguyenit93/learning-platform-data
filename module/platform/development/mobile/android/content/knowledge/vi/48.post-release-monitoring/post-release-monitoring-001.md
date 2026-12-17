# Đọc crash, ANR và chỉ số trải nghiệm trong Android vitals

Một ứng dụng Android ghi chú offline-first vừa phát hành bản 2.4 lên Google Play. Trước phát hành, nhóm đã chạy unit test cho Kotlin, Compose UI tests, Room migration tests và kiểm WorkManager khi mất mạng. Sau khi mở rộng rollout, nhóm nhìn thấy trong **Android vitals** một biểu đồ user-perceived ANR tăng, một cluster crash liên quan khởi tạo Room, và một số thiết bị có tốc độ mở màn hình Notes chậm. Trong khi đó dashboard crash của một SDK khác không tăng tương ứng. Có nên dừng rollout ngay, kiểm lỗi nào trước, và số liệu nào thật sự phản ánh người dùng bị ảnh hưởng?

Bài học thuộc chương **Theo dõi sau phát hành** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, quản lý màn hình với **ViewModel/StateFlow**, dữ liệu với **Room**, tác vụ đồng bộ offline bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phân phối qua **Google Play**.

**Luận điểm trung tâm:** crash/ANR là tín hiệu về *người dùng bị ảnh hưởng*, không chỉ là số stack traces. Muốn sửa đúng và kiểm chứng hiệu quả, cần đọc **định nghĩa metric và mẫu số**, so **versionCode / thiết bị / API / thời gian**, xác định **root cause** từ bằng chứng stack/timeline, rồi đánh giá lại sau khi phát hành bản sửa.

> **Thời điểm và giới hạn:** Các số liệu về ngưỡng Android vitals được đối chiếu với tài liệu Google Play công khai vào **15/12/2026**; chính sách và cách bố trí Play Console có thể thay đổi. Các bảng giá trị, tên phiên bản 2.4, cluster và ca lỗi trong bài đều **giả định để học**, không phải số liệu được đọc từ Play Console của một sản phẩm thật. Không có quyền truy cập dữ liệu người dùng/production trong bước soạn bài này.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Tìm đúng màn **Android vitals** và **Crashes and ANRs** trong Play Console.
2. Phân biệt `crash rate`, `user-perceived crash rate`, `multiple-crash rate` và số sự kiện crash.
3. Phân biệt `ANR rate`, `user-perceived ANR rate`, `multiple-ANR rate` và các loại ANR.
4. Tính tỷ lệ **người dùng bị ảnh hưởng trên daily active users** thay vì đếm lỗi chia số phiên.
5. Đọc ngưỡng **overall** và **per-device model**, và hiểu ý nghĩa đối với hiển thị trên Google Play.
6. Hiểu dữ liệu Android vitals thu qua thiết bị đủ điều kiện, người dùng đồng ý chia sẻ và bản cài từ Google Play; biết các giới hạn không có trong mẫu.
7. So phiên bản cũ/mới theo **versionCode**, ngày, mức độ rollout, số người dùng và tập thiết bị.
8. Phân biệt vấn đề mới, vấn đề đã biết và cụm lỗi lặp lại.
9. Đọc stack trace **Java/Kotlin, native crashes** và dấu vết **ANR** mà không kết luận vội từ một frame.
10. Kết hợp Play vitals với Logcat, bugreport, Perfetto, tests, build symbols và context có quyền riêng tư.
11. Xử lý lỗi minh họa liên quan Room migration, Compose/ViewModel, coroutine, WorkManager/outbox và JNI.
12. Phân biệt crash, ANR, frozen frame, slow rendering, startup chậm và low-memory kill.
13. Đề xuất ưu tiên điều tra theo **affected users, severity, regression và khả năng sửa**, không theo stack count đơn lẻ.
14. Thiết lập nhịp kiểm tra sau staged rollout và tiêu chí dừng rollout có thể vận hành.
15. Diễn giải chỉ số thấp do lượng mẫu nhỏ và tác động của dữ liệu về trễ.
16. Đánh giá một bản hotfix bằng cùng metric/cohort trước–sau, có điều kiện đủ dữ liệu.
17. Dùng Google Play Developer Reporting API để xây theo dõi có kiểm soát mà không nhầm định dạng metric.
18. Bảo vệ dữ liệu cá nhân khi thu telemetry, stack traces, device logs và crash breadcrumbs.
19. Viết báo cáo sự cố có **quan sát, giả thuyết, xác nhận, quyết định, kiểm hồi quy và kết quả**.
20. Áp dụng checklist tiếp nhận một release Android có tính quan sát và khả năng rollback/mitigation.

## 2. Kịch bản xuyên suốt: sổ tay 2.4.0

Giả định ứng dụng `com.example.notebook` có:

- Màn `NotesList` bằng Compose, đọc `Flow<List<Note>>` từ Room qua ViewModel.
- Editor lưu `note + outbox command` bằng một Room transaction.
- `SyncWorker` đẩy lệnh offline lên server, retry khi network mất.
- Hai tài khoản A và B với noteId có thể trùng; không được gửi lệnh của A bằng token B.
- Thư viện xử lý thumbnail ảnh trong một số ghi chú.
- Phân phối bản 2.4.0 (giả định `versionCode=2400`) bằng staged rollout.

Sau rollout giả định:

```text
Day D+1:
  Play Console Android vitals:
    User-perceived crash rate ↑
    User-perceived ANR rate ↑
    New cluster: Room Migration/SQLite exception
    ANR cluster: input dispatch timeout, main waiting on notesLock
    Slow rendering elevated on low-RAM devices

Release:
  2.3.9 (versionCode 2390) still installed on many devices
  2.4.0 (versionCode 2400) rolling out gradually
```

**Đây không phải một lỗi duy nhất.** Room migration có thể gây crash khi mở app; tranh khóa với Worker có thể gây ANR khi Save; ảnh quá lớn có thể làm chậm render. Phải kiểm **cluster và cơ chế riêng**, dù tất cả xuất hiện sau cùng một release.

## 3. Android vitals trả lời câu hỏi nào?

**Android vitals** tổng hợp các tín hiệu kỹ thuật từ thiết bị Android đủ điều kiện cho ứng dụng phân phối qua Google Play, hiển thị trong **Google Play Console**.

Các nhóm quan trọng:

| Nhóm | Ví dụ | Câu hỏi |
| --- | --- | --- |
| **Stability** | Crash, user-perceived crash, ANR, multiple crash/ANR | Có bao nhiêu người dùng bị gián đoạn? |
| **Rendering** | Slow rendering, frozen frames | Màn có giật/đứng khung hình? |
| **Startup** | Slow start, cold/warm/hot launch | Người dùng chờ vào app lâu? |
| **Memory** | Low-memory kills, RAM/bitmap-related vitals theo công cụ và chính sách | App gặp áp lực bộ nhớ ở đâu? |
| **Battery/background** | Excessive partial wake locks, wakeups, background work | App gây tiêu hao năng lượng hoặc thức máy bất thường? |
| **Device breakdown** | Model, Android API, RAM tier, phiên bản | Lỗi tập trung ở cấu hình nào? |

**Không phải mọi chỉ số đều là “core vital” với cùng ngưỡng.** Các chính sách chất lượng Play thay đổi theo thời điểm; ngay trước release phải xem ngưỡng hiện hành trong dashboard/tài liệu.

Nguồn: [Android vitals — Android Developers](https://developer.android.com/google/play/vitals), [Play Console Help — Monitor your app's technical quality](https://support.google.com/googleplay/android-developer/answer/9844486).

## 4. Ba câu hỏi trước khi nhìn một đường biểu đồ

1. **Population:** những thiết bị/người dùng nào đóng góp vào mẫu? Chỉ Play-installed certified devices và người đồng ý chia sẻ, hay thêm telemetry tự thu?
2. **Denominator:** tỷ lệ tính trên **daily active users**, sessions, lỗi hay thời gian chạy?
3. **Time:** dữ liệu ngày nào, timezone nào, đã cập nhật đủ chưa, và ngày đó bản release được cài trên bao nhiêu máy?

Thiếu một trong ba, có thể hiểu sai cả chiều hướng lẫn mức độ nghiêm trọng.

### Ví dụ

Một cluster có 75 crash events trên 5 người dùng bị crash nhiều lần có thể **ít người bị ảnh hưởng hơn** một cluster 50 events trên 50 người dùng. Cả hai vẫn có thể nghiêm trọng về nghiệp vụ, nhưng ưu tiên không nên dựa duy nhất vào raw event count.

## 5. Android vitals lấy dữ liệu từ đâu?

Theo Play Console Help, dữ liệu chủ yếu đến từ **những thiết bị/phiên Android đủ điều kiện có người dùng tự nguyện chia sẻ chẩn đoán và sử dụng**. Dữ liệu trình bày là tổng hợp, có cơ chế bảo vệ riêng tư. Android vitals không phải bộ log đầy đủ cho 100% thiết bị.

### Các giới hạn cần nhớ

- Chỉ áp dụng cho những trường hợp từ **Google Play installs** và thiết bị được chứng nhận theo điều kiện Play.
- Bản **sideload APK**, internal build không qua Play hoặc thiết bị không đủ điều kiện có thể không được tính vào vitals.
- Một số nhóm dữ liệu có thể bị ẩn/tổng hợp khi số người dùng quá ít để giữ ẩn danh.
- Dữ liệu được **cập nhật hằng ngày** nhưng có thể trễ hoặc backfill; dữ liệu mới nhất không phải luôn là mẫu hoàn chỉnh.
- Thời gian và quy tắc thống kê khác với SDK crash reporting bên thứ ba.
- Android vitals có thể nhận sự kiện **trước khi SDK app khởi tạo**, hoặc ANR mà SDK bên trong app khó nhận diện.

**Không thấy lỗi trong Play vitals không có nghĩa app chưa từng crash trên thiết bị test**. Và SDK riêng đếm nhiều lỗi hơn Play vitals chưa tự chứng minh một bên sai.

## 6. Định nghĩa daily active user trong tỷ lệ stability

Trong ngữ cảnh Android vitals, daily active user được tính theo **người dùng/thiết bị trong một ngày**. Một người trên hai thiết bị có thể đóng góp hai đơn vị active-user ngày; nhiều người dùng cùng một thiết bị trong một ngày vẫn có thể được tính là một active user.

```text
Day D:
  Device P: user uses app 5 times, 1 crash → 1 affected daily user
  Device Q: user uses app 2 times, 3 crashes → 1 affected daily user
  Device R: user uses app 1 time, no crash → 0 affected daily users

  Active device-users = 3
  Affected device-users = 2
  Crash events = 4

  Crash rate for Day D = 2 / 3 × 100% = 66.7%
  NOT 4 / 8 sessions and NOT 4 / 3 users.
```

Ba thiết bị là ví dụ quá nhỏ, tỷ lệ 66,7% chỉ giúp thấy **cách tính**, không phải số liệu đủ để quyết định release.

## 7. Tỷ lệ khác số lần sự kiện và số lần bị ảnh hưởng lặp

Các định nghĩa:

- **Crash event count:** tổng sự kiện crash ghi nhận trong dữ liệu hiện có.
- **Users with ≥1 crash:** số active users bị crash ít nhất một lần trong khoảng tính.
- **Users with ≥2 crashes:** người dùng bị crash lặp, đóng góp vào `multiple-crash rate`.
- **Crash rate:** tỷ lệ active users có ít nhất một crash thuộc mọi loại được tính.
- **User-perceived crash rate:** tỷ lệ active users có ít nhất một crash khi app đang được sử dụng theo định nghĩa Play.
- **Multiple-crash rate:** tỷ lệ active users có ít nhất hai crashes.

### Ví dụ số liệu giả định

```text
DAU ngày D: 20,000
Users with >=1 crash: 120
Users with >=2 crashes: 36
Users with >=1 user-perceived crash: 70
Total crash events: 310
```

Kết quả:

- Crash rate = `120 / 20,000 × 100% = 0.60%`.
- Multiple-crash rate = `36 / 20,000 × 100% = 0.18%`.
- User-perceived crash rate = `70 / 20,000 × 100% = 0.35%`.
- `310 / 20,000 = 1.55%` là **events per active user theo cách tự tính**, không phải crash rate chính thức.

Tỷ lệ người dùng chịu ảnh hưởng thường hữu ích hơn raw events để đánh giá phạm vi sản phẩm, còn multiple-crash rate giúp tìm **crash loop**.

## 8. “User-perceived crash” không đồng nghĩa mọi crash

Theo Google, một crash được xem là **user-perceived** khi app đang **hiển thị Activity** hoặc đang chạy **foreground service** theo ngữ cảnh metric. Crash ở process nền có thể góp vào crash rate tổng nhưng không nhất thiết vào user-perceived crash rate.

### Ví dụ

- Bấm Save, `RoomMigrationException` không bắt dẫn tới đóng app đang mở: có thể là user-perceived crash.
- Một `SyncWorker` chạy khi người dùng không nhìn app và process bị crash: có thể vào crash rate chung, nhưng chưa chắc user-perceived.
- Foreground service xử lý upload ảnh bị crash: có thể là user-perceived theo định nghĩa metric.
- Native `SIGSEGV` khi màn ảnh đang mở: là crash dù không có Kotlin exception.

**Chú ý:** user-perceived là phân loại metric của Play, không phải “người dùng có bấm gửi báo lỗi hay không”.

Nguồn: [Android Developers — Crashes](https://developer.android.com/google/play/vitals/crash).

## 9. Ngưỡng “bad behavior” đối với crash và ANR

Theo Google Play tài liệu công khai tại thời điểm **15/12/2026**:

| Core vital (điện thoại Android) | Overall bad-behavior threshold | Per-phone-model threshold |
| --- | ---: | ---: |
| **User-perceived crash rate** | **≥ 1,09%** | **≥ 8%** |
| **User-perceived ANR rate** | **≥ 0,47%** | **≥ 8%** |

### Cách hiểu ngưỡng

- **Overall:** tỷ lệ trên tập thiết bị đủ điều kiện được tổng hợp theo chính sách Play.
- **Per-device model:** một model cụ thể có tỷ lệ bị ảnh hưởng cao, kể cả khi overall thấp.
- Vượt ngưỡng có thể **ảnh hưởng khả năng hiển thị trên Google Play**, kể cả cảnh báo trên trang ứng dụng trong những trường hợp thích hợp.
- Không nên chờ đến khi vượt ngưỡng mới xử lý regression; chúng là **ngưỡng chất lượng xấu**, không phải mục tiêu cho phép dùng hết.
- Với Wear OS hoặc sản phẩm đặc thù, có ngưỡng riêng; **không áp dụng bảng điện thoại cho watch model**.

Google Play thường xét dữ liệu **28 ngày gần nhất** để đánh giá, đôi khi có thể phản ứng sớm hơn khi có spike. Các mốc cụ thể phải kiểm lại trước khi đưa vào báo cáo tuân thủ.

Nguồn: [Crashes](https://developer.android.com/google/play/vitals/crash), [ANRs](https://developer.android.com/google/play/vitals/anr), [Play Console Help](https://support.google.com/googleplay/android-developer/answer/9844486).

## 10. Ngưỡng overall thấp không loại trừ sự cố theo thiết bị

Giả định app có:

| Cohort | Daily active users | Users bị user-perceived ANR | Rate |
| --- | ---: | ---: | ---: |
| Model P | 18.000 | 18 | 0,10% |
| Model Q | 1.000 | 90 | 9,00% |
| Model R | 1.000 | 2 | 0,20% |
| **Tổng** | **20.000** | **110** | **0,55%** |

- `110 / 20,000 × 100% = 0.55%`, vượt ngưỡng overall 0,47% của ANR.
- Model Q có `90 / 1,000 × 100% = 9%`, vượt ngưỡng per-device 8%.
- Tính lại nếu phân bố model khác, có thể overall dưới 0,47% **nhưng model Q vẫn vượt 8%**.

Các số liệu chỉ là phép tính một ngày **từ ví dụ**, không phải thuật toán chính xác cho mọi đường trung bình 28 ngày của Play. **Không cộng tỷ lệ** các model rồi chia đều số model; phải dùng mẫu số phù hợp.

## 11. ANR là gì và khác crash ra sao?

**Application Not Responding (ANR)** là trạng thái hệ thống đánh giá ứng dụng không đáp ứng yêu cầu theo khoảng thời gian giới hạn. Ví dụ thường gặp: **input dispatching timeout** khi main thread không xử lý input kịp; những loại ANR khác có thể liên quan broadcast, service hoặc component.

### Khác biệt quan trọng

| Crash | ANR |
| --- | --- |
| App/process kết thúc bất ngờ do unhandled exception/signal | App/process không đáp ứng callback/input theo deadline |
| Kotlin exception stack thường có `FATAL EXCEPTION` | Thread dumps, ANR reason và wait states |
| Có thể phát sinh từ background thread | Thường cần tìm main/owner thread hoặc component callback bị chậm |
| Lỗi như `IllegalStateException`, `SIGSEGV` | Main bị block I/O/monitor, CPU loop, Binder wait hoặc deadlock |
| Fix tập trung logic không xử lý exception, lifecycle, native memory | Fix tập trung không block đường phản hồi, giảm wait cycle hoặc công việc dài |

**ANR có thể kết thúc bằng kill process nhưng không nên gọi mặc định là “crash exception”**. Và một app có crash rate thấp vẫn có thể có ANR rate đáng lo.

## 12. User-perceived ANR rate có phạm vi riêng

Theo định nghĩa Android vitals hiện hành, **user-perceived ANR rate** tính phần trăm daily active users có ít nhất một **ANR loại `Input dispatching timed out`**. Các ANR khác vẫn quan trọng trong **ANR rate tổng**, dù không phải user-perceived theo phân loại của Play tại thời điểm này.

### Ví dụ minh họa

```text
10,000 DAU:
  100 users had any ANR
  40 users had Input dispatching timed out
  15 users had >=2 ANRs

Any ANR rate = 100 / 10,000 = 1.00%
User-perceived ANR rate = 40 / 10,000 = 0.40%
Multiple-ANR rate = 15 / 10,000 = 0.15%
```

Ở đây `0.40%` nhỏ hơn ngưỡng overall 0,47%, nhưng tỷ lệ ANR tổng `1%` vẫn có thể chỉ ra vấn đề khác, ví dụ broadcast/service chậm. **Đừng bỏ qua những ANR không được tính user-perceived.**

Nguồn: [Android Developers — ANRs](https://developer.android.com/google/play/vitals/anr).

## 13. 28 ngày và “weighted average” không phải trung bình ngày tùy ý

Play theo dõi các đường rolling time windows; Google Play Developer Reporting API cung cấp cả các metric như `userPerceivedAnrRate28dUserWeighted`. **Weighted** nghĩa tỷ lệ mỗi ngày được cân theo số users đủ điều kiện của ngày đó, không phải cộng 28 phần trăm rồi chia 28 trong mọi trường hợp.

### Phép tính giản lược hai ngày

```text
Day 1: 100 DAU, 5 affected → 5.00%
Day 2: 9,900 DAU, 10 affected → 0.1010%

Arithmetic mean of daily percentages:
  (5.00 + 0.1010) / 2 = 2.5505%

User-weighted rate for these 2 days:
  (5 + 10) / (100 + 9,900) × 100 = 0.15%
```

**Hai kết quả rất khác** vì một ngày mẫu nhỏ. Ví dụ hai ngày chỉ minh họa ý tưởng weighting, không tái tạo chính sách tính toán nội bộ của mọi biểu đồ Play.

### Khi báo cáo

- Ghi thời gian, timezone/ngày hiển thị, granularity và endpoint/metric ID.
- Ghi `daily rate` hay `7d/28d user-weighted rate` rõ ràng.
- Không ghép raw numerators từ cohort khác nhau nếu chưa xác minh trùng người dùng/mẫu.
- Thường cần **nhiều ngày sau rollout** để đánh giá xu hướng, chứ không chỉ snapshot vài giờ.

## 14. Mẫu nhỏ: 1/10 không bằng bằng chứng cho cả thị trường

Một model chỉ có 10 active users/ngày, một người gặp ANR tạo tỷ lệ quan sát `10%`. Mức này **vượt ngưỡng 8% nếu coi đó là số đủ điều kiện**, nhưng:

- Mẫu có thể quá nhỏ để Play hiển thị đầy đủ vì bảo vệ riêng tư.
- Độ bất định lớn.
- Một người bị lỗi hay nhiều người có triệu chứng giống nhau là hai tín hiệu khác.
- Cần xem rollup theo nhiều ngày/thiết bị cùng class và stack cluster.

**Không được bỏ qua lỗi** vì mẫu nhỏ; nhưng cũng không ra quyết định ngừng hỗ trợ cả model chỉ từ một sự kiện đơn lẻ chưa xác nhận.

### Cách ưu tiên

Đánh dấu **investigate**: xem cluster, release change, version/API/ABI, user reports, khả năng tái hiện. Nếu đó là crash khi mở app trên một model quan trọng, mức độ nghiêm trọng nghiệp vụ vẫn có thể buộc dừng rollout dù số liệu ít.

## 15. Mở đúng trang Crashes and ANRs

Đường điều hướng Play Console theo hướng dẫn Google hiện hành:

```text
Play Console
  → chọn ứng dụng
  → Monitor and improve
  → Android vitals
  → Crashes and ANRs
```

Tại đây có thể:

- Chọn **crash** hoặc **ANR**, khoảng thời gian.
- Lọc **user-perceived issues** nếu được hỗ trợ.
- Sắp theo số người dùng bị ảnh hưởng/impact và xem trend.
- Lọc theo `versionCode`, Android version, device model, quốc gia và các chiều dữ liệu mà giao diện hiện có cho phép.
- Mở issue detail/stack trace.
- Xem additional insights khi Play có đủ dữ liệu và quyền.

Tên menu và vị trí UI có thể thay đổi; mục tiêu là tìm **đúng metric và cluster details**, không phụ thuộc một screenshot của phiên Play Console cũ.

Nguồn: [Play Console Help — View crashes and ANRs](https://support.google.com/googleplay/android-developer/answer/9859174).

## 16. Quy trình đọc một cluster thay vì nhìn top-line rate

Mỗi cluster nên được mô tả bằng:

```text
Issue identifier: cluster-xxx (fictional)
Type: Crash / ANR
First seen / last seen:
Affected active users:
Total events (if available):
User-perceived classification:
App versionCode(s):
Android API/model/ABI distribution:
Release track / rollout timing:
Top Java/native frames / ANR reason:
Suspected feature path:
Reproduction status:
Confirmed cause or hypothesis:
Assigned owner / severity:
```

### Hai bẫy

1. Cùng tên Exception, ví dụ `IllegalStateException`, có thể phát sinh từ **nhiều root causes**.
2. Hai clusters khác stack top frame có thể cùng một nguồn lỗi, ví dụ Room schema mismatch gây crash cả trong app start và background worker.

**Phân cụm giúp triage**, không phải một hệ thống tự chứng minh nguyên nhân.

## 17. “New issue” không nhất thiết là hồi quy mới của code

Một cluster bắt đầu xuất hiện sau release 2.4 có thể là:

- Bug thật vừa được giới thiệu.
- Bug cũ chỉ xuất hiện khi người dùng đạt đến một path ít gặp.
- Crash cũ bị nhóm khác đi do R8/stack trace signature đổi.
- Dữ liệu về muộn làm `first seen` trông mới.
- Lượng người dùng tăng làm một lỗi hiếm trở nên quan sát được.
- OS/device update cùng thời điểm rollout.
- Tính năng được bật bởi remote config, không nhất thiết do code 2.4.

### Kiểm hồi quy

- Version 2.3.9 có cluster tương tự không?
- Tỷ lệ bị ảnh hưởng **trong cohort của từng version** thay vì nhìn tổng app?
- Có feature flag/remote config bật đúng lúc?
- Có đổi device/Android API composition hoặc tỷ lệ ARM32/low RAM?
- Mã nguồn phiên bản 2.4 thay đổi đúng vùng stack không?
- Test tái hiện có chỉ fail trên 2.4 mà pass 2.3.9 không?

**Tương quan thời gian không đủ để kết luận code change là nguyên nhân**, nhưng là hướng điều tra rất hữu ích.

## 18. Lập bảng triage ban đầu

Ví dụ **giả định** trong buổi trực sau phát hành:

| Issue | Loại | Affected users | Triệu chứng | Severity sơ bộ |
| --- | --- | ---: | --- | --- |
| C-01 | Crash | 180 | App crash khi mở DB sau update | Cao: cản mở ghi chú |
| A-02 | User-perceived ANR | 90 | Save không phản hồi khi Worker sync | Cao: chặn thao tác chính |
| C-03 | Native crash | 12 | Mở ảnh trên một ABI/OEM | Điều tra gấp theo nhóm máy |
| P-04 | Slow render | Nhiều frame, số user chưa rõ | Cuộn danh sách ảnh giật | Performance regression |
| B-05 | Background crash | 40 | Worker fail lúc retry offline | Cao nếu làm mất sync; cần kiểm ảnh hưởng |

### Cách ưu tiên đúng

- Xem **tác động đến tính năng cốt lõi** (mở/lưu/dữ liệu) trước.
- Số người dùng bị ảnh hưởng và mức độ lan rộng.
- Crash/ANR loops lặp lại làm app không thể dùng.
- Per-device threshold/sự cố trên model quan trọng.
- Nguy cơ **mất bản nháp, rò dữ liệu tài khoản A/B hoặc mất đồng bộ** có thể ưu tiên hơn một chỉ số tổng thấp.
- Khả năng mitigation nhanh: dừng rollout, tắt feature flag, giảm background concurrency.

Không so trực tiếp `180 crash users` với `90 ANR users` mà giả định các tập không giao nhau và đây là thứ tự ưu tiên cuối cùng.

## 19. Cách đọc một stack trace crash Kotlin/Java

Ví dụ giả định cluster C-01:

```text
FATAL EXCEPTION: main
Process: com.example.notebook, PID: 12345
java.lang.IllegalStateException:
  Migration didn't properly handle NoteEntity
    at androidx.room.RoomOpenHelper.onUpgrade(...)
    at androidx.sqlite.db.framework.FrameworkSQLiteOpenHelper...
    at com.example.notebook.data.NotesDatabase.getInstance(...)
    at com.example.notebook.ui.NotesActivity.onCreate(...)
```

### Đọc theo thứ tự

1. **Exception type/message:** `IllegalStateException` và mô tả migration.
2. **Thread:** `main`, app đang mở database trên đường khởi tạo UI.
3. **First app-owned frame:** `NotesDatabase.getInstance`/`NotesActivity.onCreate`.
4. **Framework frames:** Room/SQLite cho biết lớp đang xử lý lỗi, không tự chứng minh Room library có bug.
5. **Phiên app và thiết bị:** lỗi xảy ra trên update từ schema nào, build nào?
6. **Timeline:** lần đầu sau phiên 2.4 hay có từ trước?
7. **Bằng chứng cần:** DB schema exported, migration path, data cũ, exception đầy đủ.

### Không làm

- Không thêm `catch (Exception) { }` để giấu crash rồi tiếp tục với database sai.
- Không dùng `fallbackToDestructiveMigration()` như fix mặc định: có thể xóa ghi chú offline chưa sync.
- Không “hạ crash rate” bằng cách tắt reporting hay bỏ startup path.
- Không gán nguyên nhân là “Room lỗi” nếu migration của app chưa được kiểm chứng.

## 20. Room migration: test đúng database có dữ liệu cũ

Một migration thêm cột `syncRevision` cần giữ dữ liệu note và outbox.

### SQL minh họa

```kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_7_8 = object : Migration(7, 8) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes " +
                "ADD COLUMN syncRevision INTEGER NOT NULL DEFAULT 0"
        )
    }
}
```

**Đây là skeleton dạy học.** Schema thực có thể yêu cầu tên bảng/cột khác, Room AutoMigration, DEFAULT cho dữ liệu cũ và indexes phù hợp. Không copy nếu schema không khớp.

### Test regression phải giữ

- Mở DB schema 7 có **note A/n-42, outbox PENDING**.
- Nâng schema 8, mở DB thành công.
- Note title/body/account/revision cũ còn.
- Outbox command và idempotency key còn.
- Không tự coi các command cũ đã SYNCED.
- Có đường nâng nếu người dùng bỏ qua vài phiên (ví dụ 6→8).
- Mở trên **release variant** sau R8 nếu codegen/proguard rules có thể ảnh hưởng.
- Test cả DB trống và DB lớn với tiếng Việt.

Crash biến mất sau fix chỉ có ý nghĩa nếu **không đánh đổi dữ liệu**.

## 21. Crash trong Compose/ViewModel: nhìn lifecycle và state

Một crash minh họa khác:

```text
java.lang.IndexOutOfBoundsException: Index: 12, Size: 7
    at com.example.notebook.ui.NotesScreenKt.NoteList(...)
    at com.example.notebook.ui.NotesScreenKt.NotesRoute(...)
    at androidx.compose.runtime.Recomposer...
```

### Giả thuyết

- UI giữ selected index cũ trong lúc list thay đổi vì Room emission.
- Một note bị archive nên danh sách ngắn lại.
- Navigation/deep link đưa index không hợp lệ.
- State list bị mutate tại chỗ, không đi qua immutable snapshot.
- LazyColumn dùng `key=index` nên state item gắn nhầm sau reorder.

### Cách sửa

- Dùng stable note identity: `accountId + noteId` thay vì index của list đang thay.
- Kiểm index trước truy cập; không dùng ! hoặc get cứng ở dữ liệu bất đồng bộ.
- ViewModel phát UI state rõ `Loading/Empty/Ready/Failed`.
- Collect state theo lifecycle, ví dụ `collectAsStateWithLifecycle`.
- Khi A logout/B login, hủy collection cũ và không render note A dưới B.
- Test thay list trong khi scroll, archive và back.

**Không kết luận Compose runtime có lỗi** chỉ vì stack đi qua `Recomposer`; đọc app-owned call site và dữ liệu kích hoạt.

## 22. Coroutine exception: xử lý lỗi ở đúng ranh giới

`viewModelScope.launch` hoặc `CoroutineWorker` có thể làm lộ exception không được bắt. Ví dụ anti-pattern:

```kotlin
// SAI: suspend repository API có thể throw, app không phân loại lỗi.
fun saveNote(title: String) {
    viewModelScope.launch {
        repository.save(title)
        _uiState.value = UiState.Saved
    }
}
```

### Mẫu có phân loại

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

fun onSaveNote(title: String) {
    viewModelScope.launch {
        _uiState.value = UiState.Saving
        try {
            repository.saveLocally(title)
            _uiState.value = UiState.SavedLocally
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            _uiState.value =
                UiState.SaveFailed("Không lưu được ghi chú trên máy")
            reportSafeErrorCategory(error)
        }
    }
}
```

`UiState`, `repository` và `reportSafeErrorCategory` là các thành phần minh họa, phải được định nghĩa theo dự án. Đừng gọi hàm report có thể block main trong real app.

### Bất biến

- `SavedLocally` chỉ khi transaction Room **note + outbox** commit.
- `Synced` chỉ khi server ACK đúng revision.
- `CancellationException` được truyền tiếp.
- Không log raw title/body hoặc token.
- Không nuốt lỗi mà chỉ đổi UI sang Saved giả.

## 23. WorkManager: crash của Worker có thể gây mất trải nghiệm dù không foreground

Giả sử:

```text
Fatal exception in WorkManager processor
  at SyncWorker.doWork(...)
  at NotesRepository.claimNextCommand(...)
  at OutboxDao ...
```

Crash xảy ra nền nên có thể **không được tính user-perceived crash** theo phân loại hiện hành, nhưng hậu quả có thể là:

- Lệnh offline tồn đọng nhiều ngày.
- Người dùng thấy icon PendingSync mãi không đổi.
- Sau restart, Worker crash loop trên một command lỗi.
- Outbox gửi lại trùng, server tạo nhiều note.
- Còn nguy hiểm hơn: command của account A được gửi bằng token B sau đổi account.

### Hướng điều tra

- Crash cluster theo `versionCode`, model, API và worker step.
- WorkInfo state, retry/backoff (từ logs/instrumentation có kiểm soát).
- Command ID dạng pseudonymous, account scope và revision (không log credential).
- Lỗi network tạm thời, 401/403 permanent auth failure, schema/JSON parse failure.
- Claim/idempotency và retry policy.
- Dữ liệu đã commit local có an toàn khi process chết?

Không xem “crash nền không tăng user-perceived rate” là lý do bỏ qua **data integrity**.

## 24. WorkManager xử lý lỗi có thể phục hồi vs không thể phục hồi

Skeleton `CoroutineWorker`:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.ListenableWorker.Result
import kotlinx.coroutines.CancellationException
import java.io.IOException

class OutboxSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val sync: OutboxSynchronizer
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return try {
            sync.flushPendingForAccount(inputData.getString("accountId"))
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (temporary: IOException) {
            Result.retry()
        } catch (invalid: IllegalArgumentException) {
            Result.failure()
        }
    }
}
```

Đoạn này là **phác thảo chính sách**, chưa phải class Worker có thể khởi tạo trực tiếp với WorkManager mặc định vì constructor chứa dependency `OutboxSynchronizer`; production cần `WorkerFactory`/Hilt hoặc cơ chế DI phù hợp. `Result.failure()` phải có **status nghiệp vụ/telemetry bảo vệ dữ liệu** để phát hiện permanent failure. `accountId` null phải được xử lý theo policy, không âm thầm sync current account.

### Điều không được làm

- `catch (Throwable) { Result.retry() }` vô hạn cho lỗi lập trình.
- Retry HTTP 401 bằng token của account hiện đang login nếu command thuộc account khác.
- Biến DB corrupt thành success.
- Giữ Room transaction trong toàn bộ network call.
- Gửi user-provided note content vào exception message trên dashboard.

## 25. Java/Kotlin vs native crashes

Một crash native có thể hiện:

```text
Fatal signal 11 (SIGSEGV), code 1 (SEGV_MAPERR)
  #00 pc ... libphoto_codec.so (decode_frame+...)
  #01 pc ... libphoto_codec.so (make_thumbnail+...)
  #02 pc ... libart.so ...
```

### Cách đọc

- `SIGSEGV` là lỗi truy cập bộ nhớ từ native execution, không phải unhandled Kotlin `Exception`.
- Symbol `decode_frame` có thể không hiện đầy đủ nếu binary bị strip.
- ABI/mẫu thiết bị, phiên thư viện native, hình ảnh đầu vào, memory pressure và JNI ownership quan trọng.
- Một SDK bên thứ ba có thể là nơi crash, nhưng app vẫn phải cung cấp input đúng/không chạy với cấu hình unsupported.
- Release mới có thể chỉ gây crash trên ARMv7 hoặc một OEM.

### Hành động

- Dùng native debug symbols/tombstone và mapping đúng release.
- So ABI/NDK version và dependency update.
- Tái hiện với **ảnh fixture không nhạy cảm**, kích thước biên, format hỏng.
- Test codec fallback và giới hạn thumbnail dimensions.
- Không xóa toàn bộ native library để “khỏi crash” nếu tính năng còn cần; cần thay thế có kiểm chứng.

## 26. Deobfuscation: R8 mapping và native symbols phải khớp build

Khi release dùng **R8**, stack có thể là:

```text
java.lang.NullPointerException
    at a.b.c(Unknown Source:21)
    at a.b.d(Unknown Source:4)
```

Bạn cần mapping file **đúng `versionCode`/variant/build SHA** mới khôi phục tên method/class chính xác. Với native crashes, dùng native debug symbols/tombstones phù hợp ABI/build ID.

### Checklist build artifacts

- Mapping R8/ProGuard được tạo, lưu/upload đúng pipeline Play Console/diagnostics.
- Native symbols được lưu riêng đúng ABI và build.
- Không dùng mapping của bản hotfix 2401 cho cluster versionCode 2400.
- Không coi stack obfuscated là root cause đã biết.
- Không upload private signing key cùng symbols.
- Khi chức năng report hiện deobfuscated, vẫn phải kiểm frame lỗi đầu tiên thuộc app hay library.

### Tại sao quan trọng?

Nếu không có symbols, hai lỗi khác nhau có thể trông giống nhau hoặc một lỗi có thể bị chia thành nhiều clusters, dẫn tới ưu tiên sai.

## 27. ANR trace: bắt đầu từ reason, main và owner

Một ANR nên được đọc theo thứ tự:

```text
ANR reason / subject:
  e.g. Input dispatching timed out

Process/PID, app version, device API/OEM:
  confirm this trace belongs to the reported incident

Main thread:
  state, top stack and suspected blocking operation

Other relevant threads:
  lock owner, executor, Binder threads, SyncWorker, DB threads

Timeline:
  when input event happened vs when trace captured
```

### Không chỉ xem từ khóa `ANR`

Một stack dump có thể được chụp **muộn sau khi main đã hồi phục**. Một main đang ở `MessageQueue.nativePollOnce` lúc chụp không tự bác bỏ input timeout trước đó. Muốn kết luận phải ghép ANR reason/timestamps và Perfetto/bugreport khi có.

## 28. Main `BLOCKED` chờ monitor: tìm chủ khóa

Trace giả định:

```text
"main" tid=1 BLOCKED
  - waiting to lock <0xA42> held by thread 22
  at NotesCache.snapshot(...)
  at NotesViewModel.onSave(...)

"SyncWorker" tid=22 WAITING
  - locked <0xA42>
  at java.util.concurrent.CountDownLatch.await(...)
  at SyncCoordinator.publishAndWait(...)
```

### Đồ thị chờ có thể hình thành

```mermaid
flowchart LR
    MAIN["Main thread"] --> LOCK["Monitor A42"]
    LOCK --> WORKER["SyncWorker thread 22"]
    WORKER --> LATCH["Latch"]
    LATCH --> CALLBACK["Main callback"]
    CALLBACK --> MAIN
```

Nếu code xác nhận latch chỉ được giải qua callback main thì có **deadlock vòng**. Nếu không, mới có bằng chứng **lock contention**, chưa chứng minh deadlock.

### Fix gốc

- Không giữ cache monitor khi gọi network hoặc chờ callback.
- Không chờ main từ Worker trong khi main cần cùng khóa.
- Dùng Room transaction ngắn cho note+outbox.
- Phát UI state bất đồng bộ bằng Room Flow/StateFlow.
- Test Save/Back ngay khi fake Worker đang chờ network.

Không “fix ANR” bằng cách tăng timeout/Worker count mà không cắt cạnh chờ.

## 29. Main `RUNNABLE` không chắc đang dùng CPU

Trace có:

```text
"main" RUNNABLE
  at android.os.BinderProxy.transactNative(Native Method)
  at android.content.ContentResolver.openInputStream(...)
  at com.example.notebook.ui.AttachmentPreview.load(...)
```

`RUNNABLE` trong Java thread dump có thể là trạng thái kỹ thuật của native call; main có thể đang chờ phản hồi **Binder IPC** chứ không chạy CPU nặng.

### Cần điều tra

- Main gọi API synchronous Binder nào?
- Remote provider/system service có bị chậm không?
- Upload/preview file URI có network-backed provider không?
- Có lock/DB contention ở tiến trình khác không?
- Perfetto CPU scheduler và Binder tracks có gì?
- Vấn đề tập trung ở một OS/OEM hay không?

### Fix

Đưa việc mở file/thumbnail blocking khỏi input/main path theo lifecycle, kiểm cancellation và giới hạn IO; tránh giữ khóa UI qua IPC. Không kết luận lỗi “Android OS” chỉ từ `BinderProxy.transactNative`.

## 30. Main `WAITING`/`TIMED_WAITING` có nhiều nguyên nhân

Các frames phổ biến:

| Frame | Có thể biểu thị | Cần theo tiếp |
| --- | --- | --- |
| `CountDownLatch.await` | Chờ signal từ thread khác | Ai `countDown`, có cần main không? |
| `Future.get` | Chờ task executor | Task có bị starvation không? |
| `runBlocking` | Caller thread bị block | Coroutine có cần resume trên main? |
| `LockSupport.park` + `ReentrantLock` | Chờ AQS lock | Owner giữ lock bao lâu? |
| `Thread.sleep` | Thread ngủ nhưng vẫn không dispatch input | Vì sao sleep trên main? |
| `MessageQueue.nativePollOnce` | Looper chờ message/idle ở thời điểm snapshot | Dump có trễ so ANR không? |

**Chỉ có `Thread.State` không đủ** để kết luận. Chờ thông thường khi app idle khác hẳn chờ vòng không tiến triển.

## 31. Coroutine `Mutex` deadlock có thể không hiện thread `BLOCKED`

Ví dụ dependency:

```text
Coroutine A owns Mutex M.
A awaits Deferred completed by B.
B awaits acquiring Mutex M before completing Deferred.
→ A waits B; B waits M; A never releases M.
```

Vì `Mutex` có thể **suspend coroutine**, các thread trong pool có thể trông rảnh, khiến Java thread dump không hiện một main `BLOCKED` như `synchronized`.

### Cách chẩn đoán

- Đọc coroutine debugging information và dependency graph.
- Kiểm transaction/Mutex lock scope, đặc biệt có `await` bên trong không.
- Đừng dùng `runBlocking` trên main để đợi một coroutine cần main dispatcher.
- Thiết kế worker/repository với một thứ tự lock nhất quán.
- Có test coordination bằng fake backend/barrier, timeout an toàn, không tạo deadlock vô hạn trong test runner.

## 32. ANR của service/broadcast không hoàn toàn giống input ANR

Không phải mọi ANR được tính **user-perceived** bởi Android vitals, nhưng service và receiver ANR vẫn cần theo dõi:

- `BroadcastReceiver.onReceive` xử lý I/O dài trên main.
- `goAsync` nhưng công việc không hoàn tất/pending result không được finish đúng hạn.
- `Service.onCreate/onStartCommand/onBind` chặn callback theo deadline.
- Foreground service initialization hoặc WorkManager interactions làm đường main bị block.
- Startup logic giữ monitor/DB trước khi Activity sẵn sàng nhận input.

### Hướng sửa

- Chuyển công việc trì hoãn phù hợp sang WorkManager.
- Hoàn tất receiver callback đúng ràng buộc của Android, không coi `goAsync` như cho phép xử lý vô hạn.
- Không block main chờ Worker.
- Giữ DB transaction ngắn, không gọi network trong Room transaction.
- Test API/targetSdk mới theo đúng component timeouts, permissions và background execution policy.

## 33. Crash, ANR và low-memory kill (LMK) khác nhau

| Tín hiệu | Cơ chế chính | Cần kiểm |
| --- | --- | --- |
| Java/Kotlin crash | Exception không được xử lý | Stack và code path |
| Native crash | Unhandled signal, memory corruption | Tombstone/native symbols |
| ANR | Không đáp ứng input/component callback | Wait-for graph, main/owner, timeline |
| LMK | Hệ thống kết thúc process dưới áp lực RAM | Memory footprint, lifecycle/recovery |
| User force-stop | Người dùng/hệ thống theo thao tác buộc dừng | Không tự quy crash hoặc LMK |
| Process death thông thường | OS quản lý vòng đời | SavedState/Room/WorkManager recovery |

### Với ứng dụng offline-first

Một LMK trong lúc user đang viết có thể **không phải crash** nhưng vẫn gây mất bản nháp nếu app chỉ giữ title trong RAM. Vì vậy theo dõi stability phải kết hợp **khả năng phục hồi**: dữ liệu Room đã commit hay chưa, outbox pending có còn không?

Trên Android 11+, `ApplicationExitInfo` có thể giúp chẩn đoán một số lý do process exit, nhưng dữ liệu/trace có thể không đầy đủ và không thay Android vitals hay Perfetto.

## 34. Chỉ số trải nghiệm: startup và render không phải cùng crash

Một app có crash/ANR thấp vẫn có thể bị chê vì:

- Cold start lâu do Room migration/quét tất cả note.
- Search list recompose/tính toán nặng mỗi phím.
- Scroll danh sách ảnh giật do bitmap decode.
- Chuyển màn chi tiết bị frozen frame.
- Worker sync làm áp lực I/O và main thread cạnh tranh.
- Thiết bị RAM thấp phải GC thường xuyên.

### Theo dõi thành nhóm riêng

| Metric | Hành vi người dùng | Điều tra |
| --- | --- | --- |
| Startup time | Bấm icon rồi chờ màn đầu | TTID/TTFD, Application/Activity init |
| Slow rendering | Cuộn/animation mất frame | Layout/Draw/Compose, Perfetto |
| Frozen frames | UI đứng gần cả giây | Main/I/O/GC, image decode |
| ANR | App không nhận input đúng hạn | Main thread, monitor/Binder |
| Crash | App đóng đột ngột | Java/native stack |
| LMK/Memory | App bị hệ thống dừng/khởi tạo lại | RAM/bitmap, persistence |

**Chỉ giảm crash rate không đồng nghĩa đã cải thiện trải nghiệm tổng thể**.

## 35. Startup time: phân biệt TTID và TTFD

- **TTID (Time to Initial Display):** thời gian để có frame đầu tiên được hiển thị theo định nghĩa Android.
- **TTFD (Time to Full Display):** thời gian cho đến khi app báo phần quan trọng của màn đầu hoàn tất; cần instrumentation đúng để phản ánh trải nghiệm.
- **Cold/warm/hot start:** các đường khởi chạy khác nhau, có chi phí và hạn chế khác nhau.

### Trường hợp Notes

```text
Bad:
  Application.onCreate
    → open DB
    → migrate 120,000 notes on main
    → load all attachments
    → request network
    → display first frame

Better:
  display usable shell promptly
  → Room access/migration on correct path
  → show Loading/Recovering UI
  → present notes when data available
  → enqueue sync independently
```

Không được chỉ hiển thị splash giả rồi báo Full Display sớm trong khi người dùng chưa thể xem hoặc chỉnh note. TTID/TTFD và người dùng *thực sự sử dụng được* là các khái niệm cần đo đúng.

Nguồn: [App startup time — Android Developers](https://developer.android.com/topic/performance/vitals/launch-time).

## 36. Slow frames, frozen frames và tần số màn hình

Android Developers mô tả **frozen frame** là khung hình có thời gian render **trên 700 ms**. Slow rendering thường liên quan các khung vượt budget, trong tài liệu cổ điển có mốc khoảng 16 ms cho màn 60 Hz.

### Phân biệt

| Tình huống | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Frame ~12 ms trên 60 Hz | Có thể đáp ứng budget lý tưởng | Bình thường, cần xem scheduling |
| Frame ~28 ms | Cuộn Notes có frame trễ | Jank/slow rendering |
| Frame ~900 ms | Preview ảnh khiến UI dừng gần 1 s | Frozen frame |
| Input timeout vài giây | Save không phản hồi | ANR theo loại sự kiện |

Mốc 16,67 ms cho 60 Hz là khoảng thời gian lý tưởng giữa frames; **màn 90/120 Hz có ngân sách chặt hơn**. Để kết luận, dùng metric của Android/FrameTimeline thay vì tự gán một ngưỡng cứng cho mọi thiết bị.

### Compose-specific

- Composition/recomposition tốn CPU có thể là nguồn frame trễ.
- Đọc state trong Composition thay vì Layout/Draw có thể tăng work.
- `LazyColumn` keys sai gây item identity churn.
- Đọc Room/query/filter lớn trong UI path gây giật.
- Nhưng **recomposition count cao không tự chứng minh jank**; cần đo frame time và CPU/Draw/GC.

Nguồn: [Slow rendering — Android Developers](https://developer.android.com/topic/performance/issues/render).

## 37. Memory và bitmap usage là chỉ số chất lượng đáng theo dõi

Trong Android vitals hiện hành, Google đang mở rộng khả năng quan sát **memory usage (Anonymous RSS + swap)**, **bitmap memory usage** và **code optimization**. Theo thông báo Google công bố trong năm 2026, tác động liên quan ngưỡng memory/bitmap/code optimization đối với khả năng hiển thị/phát hành có mốc dự kiến **từ tháng 02/2027**.

### Tại sao bài crash/ANR phải quan tâm?

- App ghi chú có ảnh thumbnail lớn có thể tiêu thụ bitmap heap/native memory.
- GC thường xuyên làm frame pacing xấu, trong một số tình huống dẫn tới LMK.
- Worker chạy song song nhiều upload/decode có thể làm tăng peak RAM.
- App có thể không crash Java nhưng vẫn bị hệ thống hủy do memory pressure.
- Native image codec leak có thể ảnh hưởng nhóm thiết bị RAM thấp.

### Hành động

- Tách nhóm thiết bị theo RAM tier khi công cụ hỗ trợ.
- Đo bitmap decode allocation/peak, cache eviction và tốc độ scroll.
- Không tải ảnh gốc 108 MP cho thumbnail 80dp.
- Giới hạn số Worker/codecs đồng thời.
- Kiểm app phục hồi đúng sau process death, bản nháp Room không mất.
- Đọc **ngưỡng mới nhất của Play** trước release tháng 02/2027; không sao chép mốc của stability vào memory metrics.

Nguồn: [Android vitals](https://developer.android.com/google/play/vitals), [Google Android Developers — Memory quality and migration](https://developer.android.com/blog/posts/elevating-app-quality-reducing-memory-usage-and-improving-device-migration).

## 38. Battery/background vital có thể liên quan WorkManager

Một app đồng bộ offline-first dễ gặp vấn đề nếu:

- Worker retry liên tục không backoff hợp lý.
- Network polling đánh thức app quá nhiều.
- Partial wake lock bị giữ sau khi upload thất bại.
- Foreground service bị duy trì lâu dù không còn công việc.
- Đồng bộ ảnh tiêu tốn năng lượng dưới mạng yếu.

**Excessive partial wake locks** thuộc nhóm core vitals theo tài liệu mới; ngưỡng/điều kiện áp dụng có thể thay đổi hoặc thuộc giai đoạn beta tùy metric, vì vậy tra dashboard chính thức thay vì sao chép một con số từ blog cũ.

### Kiểm kiến trúc

- WorkManager constraints khi network cần.
- Exponential backoff phù hợp.
- Không tự giữ wake lock nếu WorkManager/AndroidX xử lý lifecycle theo thiết kế.
- Bảo đảm `doWork` kết thúc/cancel đúng.
- Không log user content trong telemetry lỗi.
- Tỷ lệ battery issue tăng sau release có thể cùng nguồn với ANR (ví dụ Worker loop), nhưng cần bằng chứng.

## 39. Lọc cohort để tìm nguyên nhân: version trước, device sau

Một cách phân tích có thứ tự:

1. **Filter theo versionCode** có sự cố, không chỉ versionName.
2. Chọn time window có dữ liệu tương đối hoàn chỉnh.
3. So `2.3.9/2390` với `2.4.0/2400`.
4. Lọc Android API/OS build để xem có thay đổi behavior theo phiên OS.
5. Lọc model, ABI/RAM tier/country nếu công cụ hỗ trợ.
6. Chỉ sau đó xem cluster/stack và đường mã.
7. Khi cần, so với telemetry in-app của **cùng cohort và định nghĩa**.

### Ví dụ

```text
Overall user-perceived ANR = 0.39%
  versionCode 2390 = 0.18%
  versionCode 2400 = 0.92%

Within versionCode 2400:
  API 29–32 = 0.30%
  API 33–36 = 1.30%
  Model Q = 8.6%
```

Các số này là **minh họa**, không tính overall trực tiếp bằng trung bình hai tỷ lệ release. Cần số daily active users của mỗi cohort, vì mẫu số và mức độ cài đặt version khác nhau.

**Chú ý:** so cohort phải cùng cửa sổ thời gian/conditions; bản mới có thể được cài trước tiên bởi tập người dùng/thiết bị khác, gây selection bias.

## 40. Phân biệt regression do code và thay đổi thành phần người dùng

Giả sử tổng crash rate tăng từ 0,25% lên 0,35% sau release. Có thể do:

- Code mới tăng crash trong mọi device cohorts.
- Một device model lỗi cao tăng tỷ trọng hoạt động đúng đợt đó.
- Mùa/chiến dịch làm traffic vào tính năng ít được test tăng.
- Android OS update diễn ra cùng lúc.
- Một nguồn dữ liệu báo về trễ làm biểu đồ ngắn hạn méo.
- Rollout 2.4 mở cho nhóm user có nhiều ảnh đính kèm hơn.

### Cách kiểm

Tạo bảng version × model/API × active users × affected users trong cùng thời gian. Nếu model Q có tỷ lệ lỗi cao cả ở 2390 lẫn 2400, **version** có thể không phải nguyên nhân duy nhất. Nếu 2400 tăng rõ trên model P/Q với cùng flow sau thay đổi repository, giả thuyết regression mạnh hơn.

Đừng quy trách nhiệm từ đường biểu đồ toàn app nếu chưa **chuẩn hóa cohort và sample**.

## 41. Đọc mức độ rollout cùng với Android vitals

Một staged rollout giả định:

```text
D0: Rollout 5%
D1: Observe
D2: Rollout 20%
D3: Observe
D4: Rollout 50%
D5: 100% only if gates pass
```

**Đây không phải lịch bắt buộc hay khuyến nghị “5 ngày cho mọi app”**. Tốc độ phải dựa vào sản phẩm, rủi ro, lượng users, data lag và khả năng sửa sự cố.

### Báo cáo mỗi checkpoint

- Release track/`versionCode`, rollout percentage, build hash.
- Tổng daily active users trên 2400 trong window hiện có.
- User-perceived crash/ANR rates và xu hướng.
- Crash/ANR clusters mới và affected users.
- Per-model spikes, API distribution.
- App startup/rendering/battery nếu tính năng chạm những phần đó.
- Customer support severity: mất note, không mở app, không sync.
- Quyết định **advance, hold, investigate, hotfix hoặc stop rollout** với lý do.

Đừng xem rollout 5% là “có 5% DAU đúng ngay lúc này” — rollout percentage và số active installs thực tế khác nhau.

## 42. Đặt nhãn release rõ để truy stack và mapping

Một sơ đồ tên dễ kiểm:

```text
Play track: production
versionName: 2.4.0
versionCode: 2400
Git commit SHA: abc123... (fictional)
CI run ID: 9912 (fictional)
R8 mapping: mapping-prod-2400.txt
Native symbols: symbols-prod-2400-<ABI>.zip
Feature flags: sync_v2=enabled for controlled cohort
Release date: D0
```

### Vì sao cần?

- Cluster có thể tồn tại ở nhiều versions; **versionName có thể không duy nhất** giữa rebuilds trong những hệ thống khác nhau.
- R8 mapping đúng version mới deobfuscate hợp lệ.
- Các feature flags/experiments có thể thay behavior không đổi binary.
- Hotfix 2401 không nhất thiết giải mọi cluster xuất hiện trên 2400.
- Cần phân biệt **khi phát hành** với **khi thiết bị thật cập nhật**.

### Không lưu trong báo cáo

Private signing keys, bearer tokens, body ghi chú, account secrets hoặc file bugreport không được redacted.

## 43. Dữ liệu về trễ: đừng “bác bỏ” một spike chỉ vì chưa thấy dashboard

Android vitals tổng hợp và cập nhật theo chu kỳ; trong một số ngày, phần dữ liệu Android 10+ có thể xuất hiện trước phiên bản cũ. Số liệu mới nhất có thể còn thiếu.

### Timeline giả định

```text
D0 10:00 release begins
D0 14:00 customer support reports Save freeze
D0 18:00 in-app logging has 12 user reports
D1 08:00 Play vitals partially populated
D1 20:00 more device cohorts arrive
D2      ANR rate trend stabilizes somewhat
```

Đây là timeline mô phỏng, không phải cam kết Play luôn trễ bao nhiêu giờ.

### Phán đoán đúng

- Không dùng việc chưa thấy spike trong Play vitals như giấy phép mở rollout ngay khi người dùng báo mất dữ liệu.
- Ngược lại, không cộng số báo cáo support với số Android vitals rồi tuyên bố tổng user affected.
- Ghi thời điểm **event happened**, **observed in Console**, **dashboard freshness** và **decision made** riêng.
- Với metric set API, có thể đọc **freshness timestamp** trước khi truy vấn.

## 44. Xác định mức ưu tiên: user impact, data integrity và confidence

Một scorecard phân loại thực hành:

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **User impact** | Bao nhiêu người dùng không làm được việc chính? | Crash khi mở Notes |
| **Data safety** | Có mất/rò ghi chú, outbox, quyền tài khoản không? | A command gửi bằng token B |
| **Severity** | Lặp vô hạn, unlaunchable, mất thao tác Save? | Crash loop sau migration |
| **Regression** | Có gắn release/feature flag mới? | Chỉ version 2400 |
| **Device spread** | Overall hay một model/API/ABI? | Model Q 9% ANR |
| **Signal quality** | Mẫu đủ, trace đúng build, dashboard cập nhật đủ? | Mới một ngày nhỏ |
| **Mitigation** | Có thể dừng rollout/disable feature/đẩy hotfix? | Tắt sync_v2 an toàn |
| **Observability** | Có đủ logs/test để xác nhận fix không? | Stack deobfuscated |

### Quy tắc

Một lỗi **rò dữ liệu A/B** phải được xử lý như security incident dù tỷ lệ crash bằng 0. Một lỗi migration làm mất ghi chú offline có thể ưu tiên cao hơn một cluster crash ảnh hưởng nhiều nhưng chỉ xảy ra ở màn phụ có recovery.

## 45. Khi nào hold/dừng rollout?

**Một quyết định dừng/giữ rollout cần trigger có thể kiểm**, nhưng không dùng duy nhất ngưỡng Play.

### Ví dụ decision policy (tùy sản phẩm)

- **STOP/HOLD ngay:** phát hiện mất dữ liệu, cross-account leak, crash loop trên luồng mở app/Save, hoặc security issue có chứng cứ.
- **HOLD và điều tra gấp:** user-perceived crash/ANR tăng đáng kể trên bản mới, kể cả chưa vượt overall threshold; model riêng tăng tới mức ảnh hưởng lớn.
- **HOLD theo dõi:** mẫu quá nhỏ/noisy nhưng trend xấu và có support reports.
- **CONTINUE có giám sát:** không có regression có ý nghĩa, coverage đủ, regression tests và telemetry không báo vấn đề.

### Những gì không nên làm

- Dùng `1.09%` crash như “ngưỡng nội bộ cho phép”, rồi mặc kệ 1.00% crash trên màn Save.
- Đợi đúng 28 ngày nếu user mất dữ liệu ngay.
- Nới threshold sau khi số liệu xấu để báo xanh.
- Hạ severity bằng cách đổi định nghĩa metric giữa hai checkpoint.

## 46. Halt rollout không tự rollback bản đã cài

Nếu Google Play staged rollout bị **halt**, điều đó thường ngăn **tiếp tục phân phối bản release tới các đối tượng mới** theo cấu hình, nhưng **không tự động hạ phiên bản app của các thiết bị đã nâng cấp**.

### Hệ quả thực tế

- Người dùng trên 2400 vẫn có thể tiếp tục gặp lỗi tới khi có mitigation/hotfix.
- Không thể giả định versionCode thấp hơn sẽ được Play cài đè thay thế như rollback server.
- Nếu lỗi từ remote feature flag, có thể tắt đường nguy hiểm cho 2400 **nếu tắt không làm mất dữ liệu**.
- Nếu fix cần binary, tạo 2401 với versionCode cao hơn, test rồi phát hành.
- Nếu lỗi là Room migration, phải đặc biệt cẩn trọng với dữ liệu đã được migrate; không downgrade schema/destructive reset tùy tiện.
- Sau halt, vẫn tiếp tục theo dõi **active installs bị ảnh hưởng**, support và crash/ANR rates theo version.

**Dừng rollout là biện pháp hạn chế lan rộng, không phải bản vá tự động cho người đã cài.**

## 47. Hotfix cần phục hồi nghiệp vụ, không chỉ ẩn crash

Giả sử crash khi Room nâng schema 7→8.

### Hotfix sai

```kotlin
// SAI: có thể xóa dữ liệu người dùng khi đường migration thiếu.
fallbackToDestructiveMigration()
```

### Hotfix có trách nhiệm

- Viết migration/path đúng, test trên fixtures DB cũ có outbox pending.
- Không thay schema theo cách gây mất note A/B.
- Nếu DB bị partially migrated, xử lý migration atomicity theo API/transaction và thiết kế recovery.
- Test từ các phiên được hỗ trợ, không chỉ upgrade liền kề.
- Kiểm worker không upload lệnh trùng sau upgrade/retry.
- Chạy release-minified instrumentation trên device/API đại diện.
- Ghi versionCode hotfix và symbol files riêng.
- Theo dõi crash cluster C-01 và dữ liệu bị ảnh hưởng sau phát hành.

**Tỷ lệ crash giảm nhưng note bị xóa là regression tệ hơn lỗi ban đầu.**

## 48. Google Play Developer Reporting API hỗ trợ giám sát tự động

Nếu team có quyền, **Google Play Developer Reporting API** cung cấp dữ liệu Android vitals qua API để xây dashboard/báo cáo/cảnh báo nội bộ.

### Các metric sets liên quan

- `vitals.crashrate`: crash rate và user-perceived variants/rolling averages.
- `vitals.anrrate`: ANR rate, user-perceived ANR variants/rolling averages.
- `vitals.errors.counts` và `vitals.errors.issues/reports`: số lỗi/issue stack khi quyền và API hỗ trợ.
- Các metric sets về slow rendering, startup, memory/battery theo resource definitions hiện hành.

### Chiều phân tích có thể có

`versionCode`, `apiLevel`, `deviceModel`, `countryCode` và các device dimensions, tùy **metric set/granularity**. Không giả định mọi endpoint đều hỗ trợ mọi dimension/filter.

### Yêu cầu vận hành

- Tài khoản/service account được cấp quyền **read-only phù hợp cho app**.
- API access/OAuth scope theo tài liệu hiện hành.
- Tuân quotas, pagination, data retention và privacy.
- Ghi freshness/cửa sổ thời gian/timezone.
- Không xuất tài liệu có stack traces chứa PII ra Slack/email công khai.

Nguồn: [Play Developer Reporting API](https://developers.google.com/play/developer/reporting), [Metric sets](https://developers.google.com/play/developer/reporting/metricset-intro).

## 49. Pseudocode đọc dữ liệu theo version và kiểm freshness

Hợp đồng minh họa:

```text
Input:
  packageName = com.example.notebook
  metricSet = user-perceived crash rate
  versions = [2390, 2400]
  window = last 7 completed DAILY periods
  time zone = API-defined daily calendar
  auth = read-only reporting account

Workflow:
  1. Query freshness for crashRateMetricSet.
  2. Choose only completed periods up to freshness.
  3. Query userPerceivedCrashRate / 7d user-weighted metric
     sliced by versionCode (subject to API capabilities).
  4. Paginate until no nextPageToken.
  5. Store rates with version, date, metric ID, sample context.
  6. Compare with baseline and approved alert policy.
  7. Render a warning with direct Play Console issue link.
  8. Mark missing/suppressed data as UNKNOWN, not zero.
```

**Đây là pseudocode, không phải REST request có thể copy-run**: endpoint, metric name, dimension syntax và OAuth schema phải lấy từ tài liệu của version API đang sử dụng.

### Lưu ý đặc biệt

Daily API aggregation có timezone `America/Los_Angeles` theo tài liệu; hourly sử dụng UTC. Không tự gán ngày theo timezone máy phát hành ở Việt Nam rồi so sai các tập ngày. Metric response có thể biểu diễn tỉ lệ dưới dạng decimal theo định nghĩa API; đừng nhân 100 hai lần.

## 50. Alert có ích cần nói rõ trigger, owner và hành động

Một alert tốt:

```text
Alert: ANDROID-USER-PERCEIVED-ANR-2400
Metric: userPerceivedAnrRate
Cohort: production versionCode 2400
Window: completed DAILY data, user-weighted where applicable
Condition: deviation from approved baseline for >= selected samples
Also flag: per-device model high rate
Owner: Android on-call
Severity: S1/S2 according to user/data impact
Action: open Play vitals cluster, compare 2390/2400,
        consider hold rollout per policy
Evidence: links to metrics, build SHA, symbol bundle
```

### Tránh alert nhiễu

- Không gửi cảnh báo mỗi lần rate từ 0 lên 1% ở cohort 1 active user.
- Không chờ 28 ngày khi biết crash loop trên Save.
- Không chỉ dựa tỷ lệ, cần **affected users, mẫu, severity, trend**.
- Đặt cooldown/dedup và owner; không để mọi ngày một ticket giống nhau.
- Nếu metric thiếu data do privacy, hiển thị **insufficient data**, không là 0%.

### Nhịp vận hành

Play Console có **email notifications** và critical issue/anomaly signals. Với ứng dụng có quy mô/rủi ro phù hợp, bổ sung alert automation từ Reporting API với quyền và policy nội bộ.

## 51. Vì sao Android vitals khác Firebase Crashlytics hoặc telemetry riêng?

Một ví dụ để hiểu mẫu số:

```text
Một người dùng mở app 3 sessions trong một ngày,
bị crash một lần trên 1 thiết bị.

Android vitals daily-user metric:
  affected daily users = 1 / active daily users = 1 → 100%

Một SDK session-based rate giả định:
  crash sessions = 1 / 3 sessions → 33.3%
```

Hai con số này **không trực tiếp mâu thuẫn** vì định nghĩa khác nhau. Ngoài ra:

- Play thu tín hiệu hệ thống, có thể thấy lỗi trước khi SDK startup.
- SDK có thể thu crash từ builds ngoài Play nếu app cài.
- Sampling/opt-in/thiết bị được chứng nhận khác.
- Backend SDK có thể đếm error events, affected users hoặc sessions khác nhau.
- Native reports và ANR capture support có thể khác theo Android version.

### Cách so đúng

Cùng versionCode, cùng period và cùng user/device population nếu có thể, hiểu denominator trước. **Không lấy Play 0.3% trừ SDK 0.2% rồi kết luận “Play phát hiện thêm 0.1% crashes”** nếu 0.2% là event/session.

Nguồn: [Android vitals FAQ](https://developer.android.com/google/play/vitals).

## 52. Telemetry phải bảo vệ quyền riêng tư

Một crash stack hoặc bugreport có thể chứa:

- Package/class/method/line names.
- URI/file paths có tên ghi chú hoặc email.
- Query string chứa `Authorization` nếu logging sai.
- Database key/row IDs, device identifiers.
- User input trong exception message.
- Account A/B IDs, nội dung ghi chú, địa điểm hoặc hình ảnh liên quan.

### Giảm dữ liệu thu thập

- Log **event code** (ví dụ `ROOM_MIGRATION_FAILED`), build version và step, không raw note.
- Dùng IDs ngẫu nhiên/pseudonymous có thời hạn khi cần correlation; không log token.
- Sử dụng sampling/retention theo policy, phân quyền truy cập diagnostic reports.
- Redact exception messages và URL query params nếu dữ liệu có thể nhạy cảm.
- Không gửi raw bugreport vào ticket công khai.
- Chỉ bật breadcrumbs/workflow context cần để debug và có thông báo/consent phù hợp.
- Với server-side logging, không upload body/outbox raw vào analytics vì “dễ tái hiện”.

**Ứng dụng phải chịu được việc mất telemetry**: logging lỗi không được làm crash thêm hoặc block main thread.

## 53. Từ cluster tới reproduction có thể lặp lại

Một quy trình thực hành:

1. Chọn **cluster một lần**, khóa versionCode và device/API nghi ngờ.
2. Lưu exception stack/ANR reason và symbol mapping đúng.
3. Chọn fixture không nhạy cảm nhưng phản ánh dữ liệu biên: note dài, trùng IDs, offline outbox.
4. Tạo emulator/API hoặc device lab phù hợp, kiểm OS build và ABI.
5. Dựng state trước lỗi: database schema 7, Worker pending, config flag.
6. Tái hiện thao tác: update app→open Notes→Save offline→network restore.
7. Thu Logcat/bugreport/Perfetto với timestamps; không dùng một screenshot làm bằng chứng toàn timeline.
8. Xác định cơ chế nguyên nhân, viết test trước khi sửa.
9. Sửa nhỏ và chạy lại đúng fixture.
10. Test release variant, không chỉ debug.
11. Kiểm data integrity/UX và low-memory/slow device nếu liên quan.
12. Triển khai hotfix có giám sát, so Play vitals theo cohort/timestamp sau khi dữ liệu đủ.

### Nếu không tái hiện?

Đánh dấu **INCONCLUSIVE** và bổ sung instrumentation đã redact; không kết luận “lỗi hệ thống” chỉ vì một emulator không lỗi.

## 54. Test hồi quy bao phủ 5 trục trải nghiệm

| Nhóm | Kịch bản | Bất biến |
| --- | --- | --- |
| **Crash** | Update schema 7→8, mở ghi chú | Không crash, dữ liệu cũ còn |
| **ANR** | Save khi Worker đang upload | Main tiếp nhận input/Back, không chờ lock lâu |
| **Rendering** | Scroll 2.000 ghi chú có ảnh | Frame pacing tốt hơn, nội dung đúng |
| **Startup** | Cold/warm start với Room cũ/lớn | App sẵn sàng đúng, không fake full display |
| **Recovery** | Offline→process death→online, A logout/B login | Outbox chính xác, không rò dữ liệu |

### Test có thể gồm

- JVM unit tests cho repository, ViewModel state.
- Room migration/instrumentation tests với schema fixtures.
- Compose UI tests với Save/Back/IME/font scale/locale.
- WorkManager tests dùng test driver/fake backend/constraints.
- Macrobenchmark/Perfetto trên máy đại diện.
- Manual sanity check trên OEM/model được vitals báo.
- Release-minified build test để phát hiện R8/manifest/native issues.

**Metric giảm không thay được regression tests**. Nếu crash C-01 biến mất do app không còn mở Notes DB được nhưng UI chỉ hiển thị trắng, bạn chưa sửa đúng.

## 55. Đừng gộp mọi tín hiệu thành một “app health score” tự tạo

Một dashboard nội bộ có thể hiển thị “App health 92/100”, nhưng số này **không thay thế định nghĩa Android vitals** nếu cách tính không công khai.

### Vì sao?

- User-perceived crash/ANR là **tỷ lệ daily active users**.
- Slow frames là tín hiệu ở **mức khung hình**.
- Startup time có đơn vị **thời gian**.
- Battery/memory metrics có mẫu số khác tùy chỉ số.
- Support tickets là **đơn vị báo cáo**, không trực tiếp là affected users.
- Security/data-loss incidents có thể rất nghiêm trọng dù không sinh crash.

### Gợi ý dashboard vận hành

| Ô quan sát | Hiển thị | Quyết định có thể hỗ trợ |
| --- | --- | --- |
| Core vitals | Crash/ANR theo version/model, 7d/28d | Chất lượng và threshold risks |
| Issue trends | New/regressed clusters, affected users | Ưu tiên điều tra |
| Experience | Startup/rendering/LMK | Performance engineering |
| Data reliability | Room migration/outbox age/sync failed | Chống mất dữ liệu |
| Release | Rollout %/versionCode, feature flags | Hold/advance/hotfix |
| Monitoring quality | Data freshness/coverage/missing metrics | Độ chắc của kết luận |
| Customer impact | Support complaints có phân loại | Hậu quả không hiện trong crash rate |

**Dashboard tốt giữ từng metric và định nghĩa riêng**, không cộng các giá trị khác đơn vị theo trọng số tùy tiện rồi xóa dấu hiệu nguy hiểm.

## 56. Case study đầy đủ: 2.4.0 có ANR trên một model

### Dữ kiện giả định trong cùng một ngày hoàn chỉnh

| Phiên bản | Active users trong cohort | User-perceived crash users | User-perceived ANR users |
| --- | ---: | ---: | ---: |
| 2390 | 15.000 | 18 | 15 |
| 2400 | 6.000 | 48 | 36 |

Riêng model Q chạy version 2400 có:

```text
DAU of model Q & 2400: 300
Users with user-perceived ANR: 27
ANR rate within this cohort: 27 / 300 × 100 = 9.00%
```

### Bước 1 — Tính tỷ lệ từng version

- Version 2390 crash rate: `18 / 15,000 × 100 = 0.12%`.
- Version 2390 ANR rate: `15 / 15,000 × 100 = 0.10%`.
- Version 2400 crash rate: `48 / 6,000 × 100 = 0.80%`.
- Version 2400 ANR rate: `36 / 6,000 × 100 = 0.60%`.
- Model Q/2400 ANR rate: `27 / 300 × 100 = 9.00%`.

Các cột này là **user-perceived metrics** và dữ liệu bài tập; không lẫn với mọi crash/ANR. 2400 có ANR rate trên ngưỡng overall 0,47% **nếu coi cohort ấy như một tập riêng để tham chiếu**, còn ngưỡng overall Play chính thức được đánh giá trên tập đủ điều kiện của app và rolling window theo chính sách. **Không phát biểu rằng riêng 2400 đã tự động kích hoạt chính sách overall**.

### Bước 2 — Nhìn cụm lỗi

```text
C-01: Room migration exception
  42 affected users, version 2400, first seen D+1
A-02: Input dispatching timed out
  30 affected users, mostly model Q, Save + SyncWorker
P-03: Frozen frames when preview large attachments
  device RAM tier: low
```

Không được cộng `42 + 30 + ...` thành tổng người dùng duy nhất vì **có thể giao nhau**.

### Bước 3 — Ra quyết định

- **Hold staged rollout 2400** theo incident policy do crash migration và ANR trên thao tác Save, không chờ 28 ngày.
- Khẩn cấp test migration từ schema cũ với outbox pending.
- Tái hiện ANR bằng fake Worker giữ lock, ghi wait-for graph; không chỉ tăng retry.
- Kiểm app 2390 có cùng lỗi trên model Q không.
- Tạo hotfix 2401 với tests và mapping mới; không xóa Room DB.
- Sau rollout hotfix, so cùng cohorts và chờ data freshness phù hợp.

### Bước 4 — Viết kết luận đúng

> “Số liệu ngày D+1 chỉ ra regression đáng nghi trên 2400, nhất là model Q. Hai clusters cần xử lý độc lập. Bản sửa chỉ được công nhận sau khi tests bảo toàn dữ liệu và tỷ lệ user-perceived crash/ANR của 2401 giảm theo dữ liệu đủ tin cậy.”

Không ghi “đã chứng minh root cause” trước khi xem code/trace/fixture, và không tuyên bố hotfix thành công ngay lúc upload AAB.

## 57. Khi nào có thể đánh dấu một incident đã được sửa?

Có ít nhất ba mức:

- **Code fix merged:** thay đổi được review và tests chạy, nhưng chưa phân phối.
- **Fix deployed:** bản hotfix đã đến một phần/tất cả thiết bị đích, nhưng chưa có đủ dữ liệu hậu kiểm.
- **Fix verified in field:** cluster/affected-user rate giảm trong cohort nhận hotfix, không có data regression mới, và monitoring đủ thời gian/mẫu.

### Checklist chứng minh

1. Reproduction trước sửa fail, sau sửa pass.
2. Code review lý giải vì sao dependency/lock/exception path đã đổi.
3. Release-minified tests pass và data safety giữ nguyên.
4. Crash/ANR issue signature được theo dõi **đúng version**.
5. Affected-user rate cải thiện, không chỉ giảm raw events do DAU giảm.
6. Ngày đo đủ freshness/sample; so với baseline hợp lý.
7. Các vấn đề khác không tăng (LMK, rendering, outbox retry).
8. User support reports giảm nếu kênh đủ độ phủ.
9. Không còn crash loop trên model/API trọng tâm.
10. Owner cập nhật incident status và follow-up preventive action.

**Một cluster không có event trong 24 giờ** không tự chứng minh bản sửa thành công nếu số máy nhận hotfix còn rất ít.

## 58. Bảng quyết định cho on-call sau phát hành

| Quan sát | Giả thuyết/ưu tiên | Hành động ngắn hạn |
| --- | --- | --- |
| Crash mở app sau nâng Room | Schema/migration regression | Hold rollout, test DB cũ, hotfix an toàn |
| Input ANR khi Save+Sync | Main lock contention | Lấy main+owner traces, kiểm Worker |
| Crash nền Worker nhiều lần | Retry/serialization/account bugs | Kiểm outbox state, backoff, token owner |
| Native crash chỉ ARM32 | ABI/codec/memory | Kiểm symbols/ABI và ảnh fixture |
| Slow startup nhưng crash rate thấp | Startup work/Room I/O | TTID/TTFD/profile, không bỏ dữ liệu |
| Frozen frames khi cuộn ảnh | Bitmap decode/GC/Draw | Profiler/Perfetto, thumbnail bounds |
| Vitals tăng ở một OEM | Compatibility/regression theo model | So version/OS, device lab |
| Overall flat, model Q 9% ANR | Per-device bad behavior | Ưu tiên model Q và policy impact |
| Vitals thiếu dữ liệu ngày mới | Freshness/suppression | Không đặt missing=0, đợi thêm nguồn |
| Play khác SDK | Population/denominator khác | Chuẩn hóa rate trước khi so |
| Security hoặc mất note dù crash thấp | Incident nghiêm trọng | Stop/mitigate theo data-security policy |

### Không dùng bảng như bộ phân loại tự động

Mỗi hàng mô tả hướng điều tra, **không thay bằng chứng**. Ví dụ `SIGSEGV` ở codec chưa chứng minh bug chỉ của OEM; cần stack/symbols/input conditions.

## 59. Nhịp kiểm tra sau rollout và trách nhiệm

Một runbook đề xuất cho nhóm Android:

| Giai đoạn | Mục tiêu | Bằng chứng |
| --- | --- | --- |
| Trước release | Baseline 7/28d và expected changes | QA sign-off, version/hash |
| Ngay sau bắt đầu rollout | Kiểm Play release status, support, telemetry nhanh | Play track, CI provenance |
| Sau các mốc dữ liệu cập nhật | Đọc user-perceived crash/ANR, top clusters | Vitals freshness, cohort sample |
| Mỗi lần mở rộng rollout | So 2400 với 2390 trên thiết bị/API tương đương | Rate, affected users, clusters |
| Khi có anomaly | Incident review, hold/mitigation | Timeline, owner, action |
| Sau hotfix | Kiểm 2401 với reproduction và field data | Tests + trends + support |
| Theo tuần | Tổng hợp technical debt/per-device issues | Priority backlog |
| Sau 28 ngày phù hợp | Đánh giá rolling-window quality và learnings | Play core vitals/history |

### Trách nhiệm minh bạch

- **On-call:** đọc anomaly, phân loại và hành động kịp thời.
- **Android feature owner:** tái hiện, sửa và test.
- **Backend owner:** nếu API/revision/auth ảnh hưởng offline sync.
- **Release owner:** điều phối staged rollout/hotfix, quyền Play Console.
- **Security/privacy:** khi có cross-account leak, token exposure hoặc raw logs nhạy cảm.
- **QA/performance:** kiểm thiết bị, migration, startup/rendering regression.

Đừng để một alert không có người sở hữu rồi tồn tại nhiều ngày chỉ vì chưa vượt bad behavior threshold.

## 60. Phép tính cảnh báo: tỷ lệ phải đi kèm số lượng người dùng

Giả định có hai tập:

```text
Cohort A:
  2 / 20 affected users = 10.0% (sample nhỏ)

Cohort B:
  200 / 20,000 affected users = 1.0% (sample lớn)
```

Cả hai cần xem xét nhưng khác cách hành động:

- A có thể cần **tái hiện/thu thập thêm** vì sample nhỏ, hoặc chặn ngay nếu lỗi nghiêm trọng.
- B có 200 users affected và là tín hiệu rộng; cần triage khẩn.
- Với threshold của Google Play, cần xem tập dữ liệu và cách tính chính thức; không tự quyết định chỉ bằng 10% ở mẫu 20.
- Tỷ lệ của nhóm A không phải bằng chứng rằng app trên tất cả model có 10% ANR.
- **Events** có thể lớn hơn **affected users** khi một người bị lỗi lặp.

### Không để alert biến thành phép tính gây hiểu sai

Một user gặp 20 crashes trong 1 ngày được tính là **một affected daily user** cho `crash rate`, dù multiple-crash rate có thể tăng. Nếu team ghi “20 crash events / 1 DAU = 2.000% crash rate”, đó là dùng sai mẫu số/metric.

## 61. Mẫu báo cáo sự cố Android vitals

```text
INCIDENT ID: ANDROID-VITALS-2400-C01 (fictional)
Status: Investigating / Mitigated / Fixed / Field-verified
First observed: D+1 (UTC/Play calendar identified)
App: com.example.notebook
Release: versionCode=2400, production staged rollout
Baseline: versionCode=2390
Coverage: Play-installed certified devices, opted-in diagnostics
Metric: userPerceivedCrashRate + userPerceivedAnrRate
Window: daily/7d/28d (label exact metric & timezone)
Freshness: latest complete day = ...
Affected users: ...; DAU: ...; events: ... (do not mix)
Overall vs per-device: ... (model Q, API ...)

Issues:
  C-01: Room migration, deobfuscated stack link
  A-02: Input dispatch timeout, main/owner trace
  P-03: slow rendering/bitmap pressure

Observed:
  Facts verified in Play/trace, no guesses.

Hypotheses:
  Claimed causes and missing evidence.

User/data impact:
  Can app open/read/edit/save notes? Any outbox risks?
  Any account A/B isolation failures?

Mitigation:
  Hold staged rollout? Safe feature flag? Other actions?

Fix:
  Code change, tests, mapping/ABI artifacts.

Validation:
  Room migration and offline data recovery,
  Worker/idempotency, UI tests, Perfetto/Macrobenchmark.

Field verification:
  Same cohort, sufficient sample, freshness, trend.
  No new data-loss/LMK/render regression.

Decision/Owner:
  Next action, owner, due gate, reference to issue.
```

### Privacy

Chỉ ghi technical IDs và phân loại lỗi phù hợp. Không dán raw note title/body, bearer token, customer email, password, unredacted bugreport hoặc signing secrets vào báo cáo gửi rộng rãi.

## 62. Bảng tự kiểm trước khi giải bài tập

Tự trả lời những câu sau, không cần công cụ:

1. Số `500` được ghi là **events, affected users hay DAU**?
2. Tỷ lệ có nhãn `user-perceived` hay `all crashes/ANRs`?
3. Dữ liệu thuộc **bản nào, ngày nào, thiết bị nào**?
4. Đây là **snapshot một ngày** hay rolling average có trọng số?
5. Một user có thể có **nhiều lỗi trong cùng ngày** không?
6. Nếu chỉ có `input dispatching timed out` mới được tính user-perceived ANR, lỗi service không được tính ở đâu?
7. Đường Play Console “new issue” có chứng minh là bug code mới không?
8. Một main `WAITING at nativePollOnce` có đủ bằng chứng không có ANR không?
9. Dừng rollout có sửa bản đã nằm trên máy người dùng không?
10. Thay đổi làm crash rate giảm có còn giữ **note + outbox + account scope** đúng không?

Các câu là checklist kiến thức; phần bài tập tiếp theo có **dữ kiện độc lập và đáp án kiểm được bằng phép tính**.

## 63. Bài thực hành: đọc đúng Android vitals

**Hướng dẫn:** Mỗi bài sau là **một ca độc lập**, số liệu không được cộng giữa các bài. Hãy viết ngắn theo mẫu **Metric → Denominator → Observed → Hypothesis → Next evidence/action → Test**. Các số liệu được tạo ra chỉ để học; không có dữ liệu Play Console thật.

### Bài 1 — Số sự kiện không bằng crash rate

Một ngày có 4.000 DAU. 12 người dùng gặp ít nhất một crash, trong đó 3 người gặp thêm nhiều crash; tổng cộng 36 crash events.

**Yêu cầu:** Tính crash rate theo DAU; giải thích vì sao `36 / 4.000` không phải crash rate chính thức.

### Bài 2 — Ngưỡng user-perceived crash

Một ngày hoàn chỉnh có 5.000 DAU và 60 users gặp ít nhất một **user-perceived crash**.

**Yêu cầu:** Tính rate; đối chiếu với ngưỡng overall 1,09% để xác định có đáng cảnh báo không. Có được khẳng định đã vi phạm chính sách 28 ngày chưa?

### Bài 3 — Per-device ANR

Model Q có 1.000 active users/ngày; 90 users gặp input dispatch ANR. Toàn app ở mức user-perceived ANR 0,30% trong cùng giai đoạn.

**Yêu cầu:** Rate model Q? Có thể bỏ qua vì overall dưới 0,47% không?

### Bài 4 — Rolling weighted vs trung bình số phần trăm

Ngày 1: 100 DAU, 5 users gặp crash. Ngày 2: 9.900 DAU, 10 users gặp crash.

**Yêu cầu:** Tính % mỗi ngày, arithmetic mean của hai phần trăm và user-weighted rate hai ngày. Kết luận phép tính nào thích hợp hơn để phản ánh mẫu số không cân bằng.

### Bài 5 — Play vs session-based SDK

Một người dùng trên một thiết bị mở app 3 sessions trong ngày, crash một lần, không có người dùng khác.

**Yêu cầu:** Tỷ lệ daily-user crash theo ví dụ Play? Tỷ lệ crash-session nếu một SDK dùng session denominator? Hai số có mâu thuẫn không?

### Bài 6 — ANR tổng, user-perceived và multiple

Ngày D có 10.000 DAU: 80 users gặp bất kỳ ANR, 34 users gặp ít nhất một input-dispatch ANR, 12 users gặp ít nhất hai ANRs.

**Yêu cầu:** Tính ba rate tương ứng; phân biệt ý nghĩa và có nên bỏ qua service ANR không.

### Bài 7 — So versionCode có mẫu số khác nhau

Trong cùng ngày hoàn chỉnh: versionCode 2390 có 15.000 DAU/18 user-perceived crash users; 2400 có 6.000 DAU/48 user-perceived crash users.

**Yêu cầu:** Tính crash rate từng cohort; có regression đáng điều tra không? Vì sao không so riêng raw counts 18 và 48?

### Bài 8 — Dashboard chưa có dữ liệu hôm nay

Dữ liệu Play Console cho nhóm API thấp của ngày D mới chưa xuất hiện; các nhóm API mới đã hiện.

**Yêu cầu:** Có nên ghi `ANR rate=0%` ở nhóm đang thiếu không? Phải mô tả freshness và hành động gì?

### Bài 9 — Cluster có nhãn “new”

Issue `NullPointerException` first seen ngay sau 2400 rollout. Team kết luận “chắc 100% do code 2400”.

**Yêu cầu:** Nêu ba nguyên nhân khác có thể làm first seen mới và cách kiểm hồi quy thật.

### Bài 10 — Room migration crash

Sau cập nhật app, stack có `RoomOpenHelper.onUpgrade`, `IllegalStateException`; crash xảy ra khi mở Notes. Có note và outbox pending từ schema cũ.

**Yêu cầu:** Tạo giả thuyết có thể kiểm và hướng hotfix an toàn. Có được dùng destructive migration để tránh crash không?

### Bài 11 — Crash Compose khi archive

Stack app-owned frame báo `IndexOutOfBoundsException` ở `NoteRow` sau thao tác Archive. LazyColumn dùng `key=index`, ViewModel lưu selectedIndex.

**Yêu cầu:** Đề xuất cách sửa dựa trên identity, và test nào phải giữ.

### Bài 12 — Worker crash nền nhưng user-perceived crash thấp

`SyncWorker.doWork` crash khi xử lý một outbox command lỗi. Play user-perceived crash gần như không đổi, nhưng trạng thái PendingSync đứng yên.

**Yêu cầu:** Có nên ưu tiên không? Kiểm các bất biến nào về data integrity và retry?

### Bài 13 — Native crash thiếu symbols

Một cluster `SIGSEGV` trong `libphoto_codec.so` chỉ xảy ra trên ARM32. Stack chỉ có offsets, app R8 minified.

**Yêu cầu:** Cần artifact nào để symbolicate và tái hiện? Có được kết luận native codec luôn lỗi cho mọi ABI không?

### Bài 14 — Main chờ monitor

ANR trace có:

```text
main BLOCKED waiting <L>, owner tid=22
worker tid=22 WAITING latch, locked <L>
Code: latch is released only in Handler.post(main)
```

**Yêu cầu:** Dựng wait-for graph, nêu root cause và một cách cắt vòng không làm mất Room/outbox.

### Bài 15 — Main RUNNABLE trong Binder

Stack main:

```text
RUNNABLE
  BinderProxy.transactNative(...)
  ContentResolver.openInputStream(...)
```

**Yêu cầu:** Tại sao không đủ chứng minh main CPU loop? Chọn công cụ và data cần xem.

### Bài 16 — ANR nhưng main ở nativePollOnce

Crash/ANR detail ghi `Input dispatching timed out` lúc 12:00:05; stack được chụp lúc 12:00:10 thấy `MessageQueue.nativePollOnce`.

**Yêu cầu:** Có được loại lỗi vì main trông rảnh không? Nêu các cách giải thích hợp lý.

### Bài 17 — Frozen frame so với ANR

Cuộn danh sách ảnh tạo frame mất 830 ms, không có input timeout và không ghi crash.

**Yêu cầu:** Phân loại vấn đề, chọn phép đo và sửa phù hợp; có nên ghi là ANR không?

### Bài 18 — Dừng staged rollout

Rollout 2400 mới mở 20%; phát hiện crash loop trên một số user có DB schema 6. Team nhấn **Halt rollout** và ghi “tất cả người dùng sẽ tự quay về 2390”.

**Yêu cầu:** Phát biểu sai ở đâu, bước tiếp theo cho người đã cài 2400 là gì?

### Bài 19 — Play khác telemetry riêng

Play báo user-perceived crash 0,4% theo daily users, SDK báo 0,3% theo crash sessions. Team định lấy chênh lệch `0,1 điểm %` làm “lỗi bị Play phát hiện thêm”.

**Yêu cầu:** Vì sao phép trừ này không có ý nghĩa nguyên nhân? Những biến nào phải chuẩn hóa?

### Bài 20 — Đề xuất kế hoạch theo dõi 2.4

Giả định version 2400 có 6.000 DAU, 48 user-perceived crash users, 36 user-perceived ANR users. Riêng model Q/2400 có 300 DAU và 27 ANR users. Có cluster Room migration khi mở app và lock contention khi Save/Sync, trên thiết bị RAM thấp còn frozen frames.

**Yêu cầu:** Tính ba rate; đề xuất ít nhất **10 bước** gồm triage, thiết bị, R8 mapping/ANR trace, Room/WorkManager regression, security/data integrity, rollout decision, hotfix và xác nhận sau phát hành. Không nhầm mẫu số 2400 với overall Play 28 ngày.

## 64. Đáp án và tự đối chiếu

**Bài 1:** Crash rate = `12 / 4.000 × 100 = 0,30%`. Số 36 là **events**; một user có thể crash nhiều lần nhưng chỉ tính một affected daily user trong tỷ lệ ≥1 crash. `36 / 4.000 = 0,90%` không phải crash rate Play. Nếu muốn phân tích crash loop, xem multiple-crash rate/issue events riêng.

**Bài 2:** `60 / 5.000 × 100 = 1,20%`; cao hơn ngưỡng overall tham chiếu 1,09%. Đây là **tín hiệu cảnh báo mạnh** cho ngày/cohort giả định, nhưng một snapshot một ngày không đủ khẳng định Play đã áp chính sách theo **28-day rolling evaluation**. Điều tra cluster, kiểm version/device/denominator và cân nhắc hold ngay nếu data impact nghiêm trọng.

**Bài 3:** `90 / 1.000 × 100 = 9,00%`. Mức này cao hơn per-device model threshold 8% cho user-perceived ANR trên điện thoại, dù overall 0,30% nhỏ hơn 0,47%. Cần triage model Q, so version/OS, điều tra ANR stack và test thiết bị đích.

**Bài 4:** Ngày 1: `5/100=5,00%`. Ngày 2: `10/9.900≈0,1010%`. Arithmetic mean ≈`(5+0,1010)/2=2,5505%`. User-weighted rate hai ngày: `15 / 10.000 ×100=0,15%`. Khi DAU khác nhau lớn, arithmetic mean phần trăm đánh trọng số sai; metric rolling user-weighted của API có semantics riêng và phải đọc đúng ID.

**Bài 5:** Theo mẫu daily-user rate Play giả định: `1/1 = 100%`. Với session denominator: `1/3≈33,3%`. Không mâu thuẫn; đây là **khác mẫu số** và có thể khác population/capture policy. Một ngày/một user không đại diện thị trường.

**Bài 6:** Any ANR rate: `80/10.000×100=0,80%`. User-perceived ANR: `34/10.000×100=0,34%`. Multiple-ANR: `12/10.000×100=0,12%`. ANR service/broadcast không được tính user-perceived theo định nghĩa hiện hành vẫn cần xử lý nếu gây hỏng nghiệp vụ hoặc tăng ANR rate chung.

**Bài 7:** Version 2390: `18/15.000×100=0,12%`. Version 2400: `48/6.000×100=0,80%`. Tỷ lệ 2400 cao hơn đáng kể, là regression **đáng điều tra**; raw 48 vs 18 không normalize theo mức độ sử dụng. Kiểm cùng time window, thiết bị, app feature flags và clusters trước khi tuyên bố root cause.

**Bài 8:** Không gán missing thành 0%. Đánh dấu `UNKNOWN / DATA NOT YET AVAILABLE`, ghi freshness theo API/Play Console, xem còn thiếu cohort nào và tham khảo support/telemetry khác có đúng denominator. Không mở rộng rollout chỉ vì dữ liệu chưa đến.

**Bài 9:** Có thể do bug cũ hiếm mới có users gặp, stack signature thay vì mapping/R8, feature flag bật, thiết bị/OS update, sample vừa đủ để Play hiển thị hoặc data backfill. So 2390/2400 và các cohort, xác định app-owned stack/path, tái hiện cùng fixture.

**Bài 10:** Giả thuyết: migration schema cũ→mới không khai báo/đưa ra default phù hợp cho `syncRevision`. Dựng DB schema cũ có note + outbox, test migration nâng 2400 và xác minh rows/keys/revisions giữ nguyên. **Không** dùng destructive migration để làm crash biến mất; hotfix phải bảo toàn dữ liệu.

**Bài 11:** Dùng identity `(accountId,noteId)`, không giữ `selectedIndex` qua reorder/archive nếu index không còn hợp lệ. Key trong LazyColumn phải ổn định; ViewModel lưu selected note ID và xử lý item không còn tồn tại. Test archive khi scroll, title trùng, A/B cùng noteId, Back/recreation.

**Bài 12:** Có: dữ liệu có thể không sync dù user không thấy crash dialog. Kiểm WorkInfo/queue status, retry/backoff, permanent vs transient errors, claim/idempotency, pending commands và account-scoped token; đảm bảo note local đã commit còn sau process death. Không tự retry lỗi lập trình vô hạn.

**Bài 13:** Cần native symbols/tombstone với **build ID/ABI và version** đúng, R8 mapping tương ứng nếu Java frames bị obfuscate, ảnh fixture an toàn và mẫu thiết bị ARM32. Chưa đủ chứng minh codec lỗi cho ARM64/OEM khác; so input/ABI/SDK version và memory pressure.

**Bài 14:** Wait graph: `main → L → worker22 → latch → main callback → main`; khi code xác nhận callback main là nguồn signal duy nhất, đây là deadlock. Thả L trước khi chờ network/callback, bỏ waiting-for-UI ACK từ Worker, dùng Room transaction note+outbox ngắn và phát StateFlow không block main. Test Save/Back khi Worker bị fake delay.

**Bài 15:** `BinderProxy.transactNative` có thể là synchronous IPC wait dù Java state `RUNNABLE`. Cần Perfetto CPU scheduler/Binder transactions, remote provider/process state, Content URI/network, duration và version/API. Không chỉ tối ưu CPU loop dựa trên tên state.

**Bài 16:** Không. Trace có thể bị chụp muộn sau khi main hồi phục, sai PID/khung thời gian, hoặc dữ liệu không đầy đủ. Cần ANR reason/timestamp, window/input events, main history, logcat/bugreport/Perfetto, nhiều snapshots nếu có. `nativePollOnce` ở một thời điểm không phủ nhận timeout trước đó.

**Bài 17:** `830 ms` lớn hơn 700 ms nên là **frozen frame** theo tài liệu rendering; không tự gọi là ANR nếu không có callback/input deadline bị vượt. Dùng FrameTimeline/Perfetto/profiler, kiểm bitmap decode/resize, GC, Compose Draw; tối ưu thumbnails và test render/scroll.

**Bài 18:** Halt rollout thường ngăn lan rộng nhưng **không downgrade tự động** app 2400 đã cài. Cần mitigation an toàn (nếu có remote flag), viết hotfix versionCode mới, migration từ schema 6 đúng, test nâng cấp và phát hành có kiểm soát; tiếp tục theo dõi user đang ở 2400.

**Bài 19:** `0,4% daily-user` và `0,3% sessions` không cùng đơn vị/mẫu số nên chênh lệch không định lượng lỗi bị Play phát hiện thêm. Cần chuẩn hóa versionCode, ngày/timezone, certified Play installs, opt-in, sessions vs device-day users, foreground definition và SDK coverage. Báo sự khác biệt là “not directly comparable” cho tới khi có cùng population.

**Bài 20:** Crash rate 2400: `48/6.000×100=0,80%`; user-perceived ANR 2400: `36/6.000×100=0,60%`; model Q/2400: `27/300×100=9,00%`. Kế hoạch: (1) khóa SHA/track/version; (2) kiểm freshness và DAU; (3) xem top crash/ANR clusters; (4) so 2390/2400 cùng cohort; (5) lấy R8 mapping cho Room stack và native symbols khi cần; (6) phân tích main+owner/ANR wait graph, Perfetto; (7) test schema cũ→mới giữ note+outbox; (8) test Save khi Worker upload, Back/IME/Compose không block; (9) test account A/B, token ownership, retry/idempotency; (10) phân tích frozen frames/bitmap ở máy RAM thấp; (11) hold rollout theo policy do dữ liệu và input impact; (12) tạo hotfix versionCode mới không destructive; (13) chạy release-minified/device regression; (14) so tỷ lệ sau hotfix khi dữ liệu đủ, không coi số release cohort là overall Play rolling 28 ngày; (15) ghi incident report, owner và kết luận theo bằng chứng.

## 65. Checklist giám sát và sửa lỗi sau phát hành

| Kiểm tra | Điều kiện PASS |
| --- | --- |
| Play app | Đúng package/production track |
| Build | Ghi versionCode, commit SHA, R8/native mapping |
| Metric | Phân biệt crash, ANR, user-perceived và multiple rates |
| Denominator | Dùng DAU/device-day users, không events/sessions |
| Source | Hiểu Play-certified/opt-in/Play-install coverage |
| Freshness | Cửa sổ ngày/thời gian và dữ liệu về trễ được ghi |
| Overall threshold | Đối chiếu đúng loại metric, chính sách mới nhất |
| Per-device | Kiểm model/Q/API có spike dù overall bình thường |
| Rolling window | Không lấy arithmetic mean tùy ý cho weighted rates |
| Issue clusters | Xem affected users, trends, stack và version |
| Native crash | Symbols/ABI/build ID phù hợp |
| Kotlin crash | App-owned frame, coroutine/cancellation rõ |
| Room | Migration giữ DB note/outbox pending |
| Compose | State identity, lifecycle, Save/Back và IME đúng |
| ANR | Có reason, main stack, lock owner/dependency graph |
| Render | Đo frame time/Perfetto, không suy từ recomposition count |
| Startup | TTID/TTFD phản ánh màn thực dùng được |
| LMK/memory | Kiểm RAM tier, bitmap pressure và restoration |
| WorkManager | Retry/backoff/constraints/idempotency đúng |
| Account isolation | Worker A không dùng token B; UI B không hiện note A |
| Rollout | Có owner, hold/advance triggers và incident policy |
| Halt | Không giả định đã downgrade người dùng |
| Hotfix | Bản mới versionCode cao hơn, regression tests pass |
| API/alerts | Có quyền read-only, tôn trọng quota/freshness |
| Telemetry privacy | Không log token/note data hoặc raw bugreport |
| Field verification | So cohorts có mẫu đủ, không chỉ số event |
| Report | Observed/Hypothesis/Confirmed tách bạch |
| Follow-up | Preventive tests và owner được ghi nhận |

## 66. Tài liệu chính thức và nguồn đối chiếu

Các nguồn sau giúp cập nhật đúng dashboard, metric definitions, ngưỡng và API tùy phiên Google Play/Android:

1. [Android Developers — Android vitals](https://developer.android.com/google/play/vitals): tổng quan core vitals, chính sách và chỉ số theo thiết bị.
2. [Android Developers — Crashes](https://developer.android.com/google/play/vitals/crash): crash/user-perceived/multiple crash rates, ngưỡng overall và per-device.
3. [Android Developers — ANRs](https://developer.android.com/google/play/vitals/anr): ANR/user-perceived/multiple ANR rates và cách xác định input dispatch timeout.
4. [Google Play Console Help — Monitor technical quality](https://support.google.com/googleplay/android-developer/answer/9844486): data coverage, freshness, 90-day UI window, 28-day policy evaluation, alerts và metric glossary.
5. [Play Console Help — View crashes and ANRs](https://support.google.com/googleplay/android-developer/answer/9859174): đường điều hướng và cách xem issue details.
6. [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/issues/anr): main thread I/O, lock contention, Binder và thread traces.
7. [Android Developers — Crashes](https://developer.android.com/topic/performance/vitals/crash): đọc Java/Kotlin/native crash patterns.
8. [Android Developers — Slow rendering](https://developer.android.com/topic/performance/issues/render): dropped/frozen frames và profiling.
9. [Android Developers — App startup time](https://developer.android.com/topic/performance/vitals/launch-time): cold/warm/hot startup và thời điểm display.
10. [Google Play Developer Reporting API](https://developers.google.com/play/developer/reporting): automation, crash/ANR metrics và issue reporting.
11. [Reporting API — Metric sets](https://developers.google.com/play/developer/reporting/metricset-intro): freshness, timelines, dimensions, metric values.
12. [Reporting API — CrashRateMetricSet](https://developers.google.com/play/developer/reporting/reference/rest/v1beta1/vitals.crashrate): supported metrics và dimensions.
13. [Reporting API — AnrRateMetricSet](https://developers.google.com/play/developer/reporting/reference/rest/v1beta1/vitals.anrrate): ANR rates và rolling windows.
14. [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): bảo toàn dữ liệu qua cập nhật.
15. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền, constraints và retries.
16. [Android Developers — Android vitals memory quality update](https://developer.android.com/blog/posts/elevating-app-quality-reducing-memory-usage-and-improving-device-migration): những thay đổi memory/bitmap/code optimization hướng tới tháng 02/2027.

> **Giới hạn ví dụ:** `com.example.notebook`, `2.4.0/versionCode=2400`, model Q, note A/n-42, các số liệu DAU, các cluster `C-01/A-02`, thời điểm D+1 và pseudo metrics đều là dữ liệu học tập. Chúng **không xuất phát từ một Play Console tài khoản thật**. Code Kotlin trong bài là skeleton cần kết nối schema, DI, dependencies và tests thực tế; không có Gradle, emulator, release, backend hoặc reporting API nào được thực thi trong STEP 4 này. Các ngưỡng/định nghĩa tính tới ngày **15/12/2026** cần kiểm lại ở thời điểm ra quyết định sản phẩm; STEP 6 NEW sẽ thực hiện Content QA học thuật sau khi bộ bài học được biên soạn.

## 67. Ghi nhớ

**Android vitals phải được đọc theo mẫu số và ngữ cảnh.** `User-perceived crash rate` và `user-perceived ANR rate` là tỷ lệ **daily active users bị ảnh hưởng**, không phải tổng crash events chia sessions. Các ngưỡng công khai dành cho điện thoại tại thời điểm tham chiếu là **1,09% user-perceived crash** và **0,47% user-perceived ANR** ở mức overall, cùng **8% mỗi model**. Ngưỡng Play là cảnh báo chất lượng, **không phải mức lỗi được phép**; một bug làm mất bản nháp vẫn phải xử lý dù tỷ lệ thấp.

Để điều tra, bắt đầu từ **versionCode, cohort, thời gian và data freshness**, sau đó mở **cluster/stack trace**. Với Kotlin/Compose, kiểm app-owned frame và state/lifecycle; với Room, kiểm migration bảo toàn note và outbox; với WorkManager, kiểm retry và account token ownership; với native crash, dùng symbols đúng build. Với ANR, đọc **reason, main, owner và timeline**: `BLOCKED` có thể là monitor contention, `RUNNABLE` có thể đang ở Binder IPC, `WAITING` có thể là latch/`runBlocking` hoặc Looper đang rảnh sau một delayed snapshot. Đừng suy từ một frame rằng đã biết root cause.

**Trải nghiệm sau phát hành còn gồm startup, rendering, frozen frames, memory và battery.** Một app có crash rate thấp vẫn có thể không sử dụng được vì nút Save chậm, ảnh 108 MP làm UI đứng hoặc Worker sync quá nhiều. Chọn sửa theo **tác động thực và bằng chứng**, đo lại trên thiết bị/API đại diện; không tối ưu theo một biểu đồ riêng lẻ.

**Rollout là quy trình giám sát và giảm rủi ro, không phải một nút bảo đảm an toàn.** Halt staged rollout không tự hạ bản đã cài; một hotfix chỉ “đã triển khai” khi mới phát hành, và chỉ “đã được kiểm chứng thực tế” khi cohort nhận fix có số liệu đủ đáng tin, dữ liệu ghi chú vẫn đúng và không có regression mới. Mọi dashboard/alert/report phải bảo vệ quyền riêng tư, minh bạch về thiếu dữ liệu và giữ nguyên các bất biến **Room note+outbox, WorkManager retry/idempotency và account A/B isolation**.

**Bất biến cuối cùng:** chỉ kết luận một bản phát hành Android ổn định khi *crash, ANR và chỉ số trải nghiệm thực sự được quan sát đúng định nghĩa*, nguyên nhân được xác minh bằng code/trace/test, và tác động của bản sửa được kiểm chứng qua dữ liệu thực sau rollout mà **không đánh đổi an toàn dữ liệu người dùng**.
