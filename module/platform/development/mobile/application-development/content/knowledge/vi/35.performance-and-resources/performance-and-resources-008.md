# Đo CPU, pin và tác động của tác vụ nền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **CPU time**, wall-clock time, CPU utilization, CPU frequency, mức tiêu thụ công suất (**power**), năng lượng (**energy**) và phần trăm pin; dùng đúng đơn vị cho từng đại lượng.
2. Giải thích tại sao CPU sử dụng thấp không tự chứng minh ứng dụng tiết kiệm pin, và tại sao task chạy nhanh hơn chưa chắc dùng ít năng lượng hơn.
3. Xây một thí nghiệm **trước–sau có đối chứng**, kiểm soát thiết bị/OS/độ sáng/mạng/nhiệt độ/battery state/bản build và tải của ứng dụng khác.
4. Dùng Android Studio CPU Profiler/System Trace/Perfetto, **Power Profiler/power rails**, Batterystats, Background Task Inspector, WorkManager diagnostics và Macrobenchmark có điều kiện.
5. Dùng Xcode Instruments **Time Profiler, Power Profiler, Network, OSLog**, XCTest `XCTCPUMetric`/`XCTClockMetric`, MetricKit và các quan sát thermal/Low Power Mode khi phù hợp.
6. Nhận biết giới hạn thiết bị: Android On-Device Power Rails Monitor (ODPM), iOS 26+ Instruments Power Profiler, emulator/simulator, đo trong lúc sạc, nhiễu hệ thống và sai khác giữa model.
7. Phân tích CPU spikes theo thread/call stack, foreground/background intervals, periodic jobs, wakelocks, GPS, camera, CPU/GPU, radio wakeups và I/O.
8. Đánh giá **WorkManager/JobScheduler, foreground service, expedited work, push/silent push, iOS BGTaskScheduler, background URLSession** theo năng lượng và chính sách OS, không chỉ theo độ trễ.
9. Thiết kế giới hạn **concurrency, batch size, retry/backoff, network constraints, lifecycle** mà vẫn bảo đảm dữ liệu bền vững và quyền truy cập.
10. Tính toán năng lượng và so sánh theo **mỗi operation xác nhận thành công**; đọc median, p95, variance, CI/noise và xác định thí nghiệm chưa đủ bằng chứng.
11. Tách tác động của thay đổi code khỏi hiệu ứng sạc, độ sáng, dữ liệu ấm/cache, nhiệt, Doze/App Standby và khác biệt cellular/Wi‑Fi.
12. Lập quy trình chẩn đoán, ma trận kiểm thử, bài thực hành, checklists và release gates cho hiệu năng **và** tính đúng của đồng bộ offline.

**Phạm vi:** Chương **Hiệu năng và tài nguyên** thuộc mô-đun **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử, phát hành app Android và iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền, offline storage, background work và đánh giá khi nào chọn đa nền tảng. Không có SPECIAL_NOTE bổ sung. Mọi con số trong ví dụ là **dữ kiện giả định để luyện phân tích**, không phải số đo thực tế trên thiết bị người học.

**Tình huống xuyên suốt — FieldReports:** An dùng tài khoản thử nghiệm **A**, tenant **X**, chỉnh báo cáo hiện trường **R-104**, đính kèm ba ảnh và yêu cầu đồng bộ bằng logical operation **P-104**. App lưu nháp trên thiết bị và có outbox cho việc upload. Một bản triển khai thử nghiệm **V1** kiểm tra hàng đợi quá thường xuyên, gửi nhiều HTTP requests nhỏ và decode ảnh cùng lúc; một phương án **V2** gộp xử lý theo đợt, áp network constraints khi phù hợp và hạn chế concurrency. Khi Bình đăng nhập **B**, tenant **Y**, trên cùng thiết bị, không được nhìn thấy hay dùng lại dữ liệu của A/X. Tối ưu hiệu năng **không** được phá bỏ các bất biến bảo mật hoặc báo upload thành công giả.

**Bất biến:** R-104 chỉ được báo **Đã lưu trên thiết bị** sau durable local commit; P-104 chỉ được báo **Đã đồng bộ** khi backend xác nhận canonical outcome. Retry không đổi logical operation ID, không dùng token B cho operation của A. Một optimization giảm mWh nhưng làm mất dữ liệu/treo UI/bỏ lỡ tác vụ hợp lệ là không đạt.

## 1. Tại sao đo CPU và pin là hai bài toán khác nhau?

CPU profiler trả lời: *ứng dụng tốn thời gian xử lý ở đâu?* Power profiler hoặc phép đo pin trả lời: *thiết bị/ứng dụng tạo ra tác động năng lượng gì trong điều kiện đo?* Hai nhóm số liệu liên quan nhưng không tương đương.

Một process Android có thể dùng CPU ít trong 30 phút nhưng vẫn hao pin do:

- GPS giữ hoạt động ở độ chính xác cao;
- modem di động liên tục wake để gửi request rất nhỏ;
- Wi‑Fi/cellular tiếp tục hoạt động sau HTTP response;
- partial wakelock giữ CPU awake khi màn hình tắt;
- camera/sensor và GPU chạy dù app không render nhiều;
- disk write hoặc polling tạo wakeups liên tục;
- foreground service/notification kéo dài execution ngoài nhu cầu.

Ngược lại, xử lý nén ảnh ở CPU cao trong một thời gian ngắn, rồi để thiết bị idle lâu có thể dùng **ít năng lượng tổng** hơn một thuật toán chậm chiếm ít CPU hơn nhưng kéo dài radio/display wake window.

**Câu hỏi cần đo đúng:** “Một người dùng hoàn tất đồng bộ 1 báo cáo trong cùng điều kiện thì tiêu tốn năng lượng và thời gian bao nhiêu, có mất dữ liệu hay không?” Không chỉ “CPU% thấp hơn được mấy điểm?”.

### 1.1. Phân biệt hiệu năng và hiệu quả

- **Latency:** Sau khi user bấm Lưu, bao lâu UI hiện LOCAL_SAVED?
- **Throughput:** Bao nhiêu ảnh/MB/báo cáo được xử lý trong một phút?
- **CPU usage:** Tổng CPU time, phân bố threads và CPU frequencies?
- **Energy efficiency:** mWh/operation **được xác nhận**; năng lượng nền khi không có việc.
- **Responsiveness:** Input latency, frozen frames, jank, dropped frames.
- **Reliability:** Không mất outbox khi OS kill, không duplicate effects.
- **OS compliance:** Tác vụ nền được lên lịch theo API hợp lệ, tôn trọng network/battery constraints và session owner.
- **Privacy:** Không giữ GPS/camera hoạt động hoặc gửi dữ liệu khi người dùng không cho phép.

Tối ưu một chỉ số có thể làm xấu chỉ số khác. Cần xác định **đường biên chấp nhận** trước khi đổi code.

## 2. Định nghĩa và công thức các đại lượng

| Đại lượng | Ký hiệu và đơn vị | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- | --- |
| Wall time | t, giây (s) | Thời gian trôi qua | Nhầm với thời gian CPU làm việc |
| Process CPU time | Tcpu, CPU‑seconds | Tổng thời gian CPU chạy các threads của process | Cho rằng luôn nhỏ hơn wall time |
| CPU utilization | %, theo mẫu số định nghĩa | Mức hoạt động CPU | Bỏ qua số cores/hệ số scale |
| CPU frequency | Hz, GHz | Tốc độ của CPU cores theo DVFS | Cao không luôn tiết kiệm/hao pin như nhau |
| Power | P, watt (W) hoặc mW | Năng lượng tiêu thụ trên mỗi đơn vị thời gian | Gọi watt là “dung lượng pin” |
| Energy | E, joule (J), Wh, mWh | Tổng năng lượng | So tổng mWh khi workload khác nhau |
| Battery capacity | mAh và điện áp danh định | Dung lượng điện tích; quy ra Wh xấp xỉ | So % pin trực tiếp giữa máy khác model |
| Wakeup count | lần theo khoảng thời gian | Số lần scheduler/timer/interrupt wake | Xem bằng 0 là bảo đảm tiết kiệm |
| Wakelock duration | giây | Thời gian app/API giữ wake-lock attribution | Không xem lock do thư viện tạo |
| Radio bytes/requests | byte/lần | Lưu lượng, request count | Giả số bytes là đủ mô tả radio energy |
| Thermal state | theo hệ thống | Mức hạn chế do nhiệt | So benchmark chạy lúc máy rất nóng |
| Energy/confirmed op | mWh/operation | Hiệu quả với cùng kết quả nghiệp vụ | Bỏ các operation bị lỗi khỏi mẫu số một cách tuỳ tiện |

Công suất trung bình:

\[
\overline P = \frac{E}{t},\qquad E=\int_{0}^{t}P(\tau)\,d\tau.
\]

Đổi đơn vị:

\[
1\,\mathrm{Wh}=3600\,\mathrm{J};\quad
1\,\mathrm{mWh}=3.6\,\mathrm{J};\quad
1\,\mathrm{\mu Wh}=0.0036\,\mathrm{J}.
\]

Với năng lượng đo bằng microWatt-seconds:

\[
E_{\mathrm{mWh}}=\frac{E_{\mathrm{\mu W\cdot s}}}{3{,}600{,}000}.
\]

**Ví dụ:** Một segment tăng trung bình 350 mW trong 600 giây tiêu tốn \(0.35\times600=210\) J, bằng \(210/3.6\approx58.33\) mWh. Đây có thể là **năng lượng của segment thiết bị** hoặc **delta so baseline**, tuỳ cách đo; không tự gán là năng lượng riêng của app.

### 2.1. CPU time có thể lớn hơn wall time

Nếu 4 threads chạy song song, mỗi thread dùng CPU trong 5 giây, wall time có thể gần 5 giây nhưng tổng process CPU time gần **20 CPU-seconds**. Một công cụ có thể hiển thị 400% trên máy 4 logical cores, công cụ khác chuẩn hoá về 100%; phải đọc **định nghĩa mẫu số** trước khi so.

Ví dụ 30 CPU-s trong 10 giây wall trên 8 cores nghĩa là trung bình sử dụng khoảng 3 cores tương đương, hoặc **37.5% năng lực của 8 cores** nếu scale lý tưởng. Không suy thời gian CPU cao nhất từ một ảnh screenshot “CPU 35%” nếu chưa biết sampling và denominator.

## 3. CPU% không đồng nghĩa battery%

Ví dụ giả định có hai giải pháp đồng bộ một report:

| Chỉ số | V1 | V2 |
| --- | ---: | ---: |
| CPU time cho một operation | 24 CPU-s | 17 CPU-s |
| Wall time upload | 85 s | 62 s |
| Số request HTTP | 24 | 4 |
| Bytes thành công | 12 MiB | 12 MiB |
| Wakeups trong cửa sổ quan sát | 55 | 16 |
| Năng lượng tăng so idle | 18 mWh | 12 mWh |
| Server-confirmed operations | 1 | 1 |

Khi cùng môi trường và workload thực sự tương đương, V2 giảm CPU time \( (24-17)/24 \approx29.2\% \), wall time \( (85-62)/85\approx27.1\% \), năng lượng \( (18-12)/18=33.3\% \). **Ba tỷ lệ khác nhau.** Trong thí nghiệm thật, cần lặp nhiều lần và tính độ nhiễu trước khi khẳng định V2 tốt hơn.

Nhưng nếu V2 dùng request gộp không thể resume khi mạng rớt, dẫn tới retry 12 MiB nhiều lần, năng lượng và tính đúng có thể tệ hơn. Hãy đo **trên cùng tập successful/retriable outcomes** và kiểm server effect count.

### 3.1. Tại sao “pin giảm 1% trong 5 phút” không là phép đo đáng tin?

- Đồng hồ phần trăm pin bị làm tròn/ước lượng, không phản ánh mWh tức thời.
- Pin khác tuổi, health, nhiệt và dung lượng.
- Android/iOS có thể hiệu chỉnh gauge theo trạng thái pin và thời gian.
- Screen brightness/cellular signal có thể chiếm phần lớn năng lượng.
- Kết nối USB/charging làm thay đổi công suất đo.
- Một lần test thời gian ngắn có thể nhỏ hơn độ phân giải gauge.
- Device farm có thể vừa sạc vừa chạy, không đại diện battery discharge ngoài thực tế.

Có thể dùng battery% làm tín hiệu hỗ trợ trong **thử nghiệm dài, lặp lại**, không thay đo công suất/trace chuyên dụng.

## 4. Đo CPU trước, sau đó tìm nguồn tiêu hao năng lượng

~~~mermaid
flowchart TD
    A["Feature goal: Sync report R-104"] --> B["Define correctness + energy metrics"]
    B --> C["Control device, OS, build, thermal, network"]
    C --> D["Measure idle baseline + repeated V1"]
    D --> E["Instrument CPU, power rails, wakeups, network"]
    E --> F{"Source of cost?"}
    F --> G["CPU work: decoding/compressing/serialization"]
    F --> H["Radio/network: many small requests/retries"]
    F --> I["Wake locks, alarms, GPS, camera, background loops"]
    F --> J["Display/GPU/other apps/thermal confound"]
    G --> K["Change one mechanism; V2"]
    H --> K
    I --> K
    J --> C
    K --> L["Repeat controlled paired measurement"]
    L --> M["Compare energy/confirmed operation + latency + correctness"]
    M --> N["Release or rollback with evidence"]
~~~

**Quy tắc:** Không xem một stack trace CPU lớn là bằng chứng chắc chắn nguyên nhân hao pin, và không xem power rail tăng là proof app đã gây ra toàn bộ mức tăng. Cần tương quan trên timeline, lặp phép đo và phân tích baseline/noise.

## 5. Thiết kế baseline và treatment: V1/V2

Thay đổi đề xuất cho FieldReports:

- **V1:** App kiểm outbox định kỳ mỗi 15 giây khi background bằng timer trong process, gửi từng ảnh/request nhỏ, retry tức thì khi lỗi, có thể decode 3 ảnh full-res song song.
- **V2:** App ghi bền outbox, **enqueue một đơn vị công việc có constraints phù hợp**, batch các metadata/requests khi backend cho phép, giới hạn số upload đồng thời, retry exponential backoff có jitter và không dựa timer khi process bị suspend/kill.

**Không khẳng định V1 khả thi hoặc đúng chính sách OS**: Timer background 15 giây có thể bị suspend hoặc OS kill; đó chính là lý do không được dùng nó như scheduler tin cậy. V2 không có nghĩa background job sẽ chạy ngay; user-initiated immediate work có các API/ưu tiên khác và phải phân loại riêng.

### 5.1. Định nghĩa workloads tương đương

| Phần thiết lập | V1 | V2 |
| --- | --- | --- |
| Input | R-104, 3 ảnh synthetic tổng 12 MiB | **Giống hệt** |
| Server | Staging endpoint với idempotency | **Giống hệt** |
| Network | Wi‑Fi controlled profile N1 | **Cùng profile N1** |
| Account/tenant | A/X | **A/X** |
| Operation logic | P-104 logical command | **P-104**, mỗi run reset namespace |
| Cache | COLD hoặc WARM đã khai báo | **Cùng trạng thái** |
| Device | Model M, OS build O | **Cùng M/O** |
| App binary | Release-like V1 | Release-like V2, chỉ đổi mechanism cần đo |
| End condition | SERVER_CONFIRMED + durable revision | **Giống nhau** |
| Background | OS app background/screen off | **Giống state** |
| Timeout/failure handling | Bị đo như thực | **Cùng fault injection** |

Giữ nguyên payload bytes/hash và backend response khi so energy. Nếu V2 nén ảnh mạnh hơn nên gửi ít MB hơn, đo riêng **chất lượng ảnh, bytes và energy tradeoff**; không ghi “chỉ do batching”.

## 6. Biến gây nhiễu cần kiểm soát

| Yếu tố | Cách kiểm soát |
| --- | --- |
| Device model/OS build | A/B trên cùng physical device; ghi version/firmware |
| Pin ban đầu | Khoảng SOC ổn định do nhóm chọn, không so rất thấp với rất cao |
| Sạc/USB | Theo mode yêu cầu của profiler; tránh đo discharge trong lúc sạc |
| Nhiệt | Cho ổn định trước run, đọc thermal state, ngừng nếu throttling ngoài kịch bản |
| Độ sáng | Cố định brightness, orientation, auto-brightness, screen state |
| Radio | Cùng Wi‑Fi/AP/signal, LTE profile, DNS, background traffic |
| User accounts | Synthetic data, cùng permissions và state |
| Cache/DB | COLD/WARM cố định; clear caches đúng fixture, không xoá outbox sai |
| Bản build | Release-like, cùng compiler flags/minification; profiler overhead riêng |
| Foreground/background | Ghi thời điểm Home/lock, OS scheduler constraints |
| App khác | Hạn chế unnecessary background services theo test policy |
| Dung lượng máy | Storage free space đủ, không test một máy sắp đầy ngoài chủ đích |
| Time/updates | Không chạy sau OS update/Google Play auto-update mà không ghi version |
| Battery-saving modes | Giữ cố định Low Power Mode/Battery Saver hoặc test như biến độc lập |
| Network cost | Wi‑Fi và cellular đo riêng, không gộp averages |
| Repeat order | Xen kẽ ABBA/BAAB hoặc randomized pairs, không chạy toàn V1 trước |

**Không tắt một hạn chế OS trên V2 nhưng giữ trên V1** rồi kết luận V2 ít tốn pin hơn. Mode tiết kiệm pin/throttling là biến cần kiểm soát hoặc chủ đích đưa vào thí nghiệm.

## 7. Quy trình đo có khả năng tái hiện

1. **Chọn mục tiêu:** “Giảm năng lượng tăng thêm khi xác nhận upload 1 báo cáo mà không tăng p95 latency quá mức policy.”
2. **Chọn thiết bị hỗ trợ metric:** Pixel có ODPM hoặc iPhone iOS 26+ Power Profiler; nếu không hỗ trợ, dùng CPU/system trace/batterystats/energy diagnostics và ghi giới hạn.
3. **Tạo fixture:** 3 ảnh có checksum cố định, R-104/P-104, backend staging reset theo run ID.
4. **Ổn định điều kiện:** firmware, nhiệt, Wi‑Fi, trạng thái pin, brightness, account, OS background settings.
5. **Idle baseline:** Mở app và không upload trong khoảng quan sát cùng screen/network state.
6. **Warm-up có kiểm soát:** Mỗi variant warm-up không đưa vào sample, hoặc làm cold-start nếu đúng requirement.
7. **Chạy V1/V2:** Xen kẽ thứ tự, lặp ít nhất một số lượt đã xác định trước; dừng nếu hệ thống bị nhiễu/overheat.
8. **Thu trace:** CPU sample/call stack, power rails/mWh, wakeups, JobScheduler/WorkManager, HTTP bytes/request count, UI latency.
9. **Xác nhận business outcome:** Mỗi P-104 có đúng một server effect, không false SYNCED, 3 file staging có checksum đúng.
10. **Chuẩn hoá:** mWh/confirmed report, CPU-s/report, J/MiB, wakeups/15min, p50/p95 upload latency.
11. **Phân tích:** Median, dispersion, paired differences; kiểm phân phối, outliers và confounding.
12. **Giữ artifacts:** Trace + manifest (device/OS/build/thermal/network) với PII redaction.
13. **Xác nhận trên thiết bị khác:** Kiểm behavior correctness và performance trend theo tier, không so absolute power metrics xuyên models.
14. **Release gate:** Chỉ cho qua nếu mục tiêu energy, reliability, latency và data security đồng thời đạt.

### 7.1. Cold vs warm run

- Cold: process/cache/database có thể chưa warm; đo startup, cold image decode, key init.
- Warm: app sẵn trong RAM, cache ảnh và connection pools đã tồn tại.
- Background resume: process có thể sống hoặc bị OS reclaim.
- Force-stop/force quit: OS scheduling behavior khác background reclaim; test riêng.

**So sánh cold V1 với warm V2 là sai.** Nếu device farm reset app giữa runs, ghi chính xác reset/upgrade/caching scheme.

## 8. Dùng baseline theo công suất/năng lượng tăng thêm

Giả sử trên **cùng một Pixel vật lý** và cùng trạng thái màn hình/mạng:

| Kịch bản 10 phút | Energy toàn thiết bị (giả định) |
| --- | ---: |
| Idle app, không upload | 145 mWh |
| Upload V1 | 190 mWh |
| Upload V2 | 173 mWh |

Nếu giả định idle consumption tương đương và không có nhiễu lớn:

\[
E_{\mathrm{incremental,V1}}=190-145=45\mathrm{\,mWh},
\]

\[
E_{\mathrm{incremental,V2}}=173-145=28\mathrm{\,mWh},
\]

\[
\mathrm{relative\ reduction}=(45-28)/45\approx37.78\%.
\]

**Đây là phép tính năng lượng tăng thêm so idle theo điều kiện**, không khẳng định “ứng dụng V1 tự dùng đúng 45 mWh”. Android ODPM ghi hệ thống, nên app/system services cùng bị kéo vào bởi hành vi upload. Khi không có idle baseline tương xứng, không thể tách được năng lượng của feature từ tổng device energy một cách đáng tin cậy.

### 8.1. So với thời gian khác nhau

Nếu V1 upload mất 4 phút, V2 mất 2 phút mà cùng test window 10 phút, việc V2 idle lâu hơn trong window là một phần của cải thiện hiệu quả khi user hoàn tất cùng công việc. Nhưng **đồng thời** cần báo latency, số bytes, số completed operations. Nếu chỉ đo đến khi request hoàn tất, bỏ phần radio tail energy sau request, có thể bỏ sót tác động lớn; nên định nghĩa post-task observation window.

## 9. Mỗi phép đo cần metadata

~~~yaml
experimentId: "fieldreports-energy-v1-v2"
runId: "e10-v2-deviceA-04"
platform: "ANDROID"
hardwareClass: "PHYSICAL"
deviceCatalogId: "resolved-at-runtime"
osBuild: "record-exact-build"
appVariant: "releaseLike"
gitCommit: "<COMMIT_SHA>"
variant: "V2"
deviceState:
  charging: false
  thermalState: "stable"
  batterySaver: false
  screenBrightness: "fixed-value-with-units"
  wifiProfile: "N1"
  screenMode: "off-during-background-window"
workload:
  reportId: "R-104-test-fixture"
  operationId: "P-104-test-fixture"
  syntheticImageCount: 3
  payloadMiB: 12
  expectedServerEffects: 1
evidence:
  cpuTrace: "restricted-reference"
  powerTrace: "restricted-reference"
  jobTrace: "restricted-reference"
  backendAck: "restricted-reference"
outcome: "SERVER_CONFIRMED"
~~~

Đây là **run manifest minh họa**, không là cấu hình mặc định của Android/Apple hay file yêu cầu ghi trong repository. Các trường có thể khác theo provider; không ghi access tokens, ảnh người dùng, email, GPS, số điện thoại. Nếu dùng real user telemetry trong production, cần tổng hợp, kiểm quyền riêng tư và retention theo chính sách.

## 10. Các tầng đo: unit → OS trace → người dùng thật

| Tầng | Công cụ | Câu trả lời | Giới hạn |
| --- | --- | --- | --- |
| Pure algorithm | Kotlin/Swift unit bench, CPU test | Hàm encode/compress nhanh bao nhiêu, CPU-s? | Không có radio/display/OS scheduling |
| Android in-app trace | `Trace`, CPU Profiler, method sampling | Thread/call tree chạy ở đâu | Profiling overhead, không tự có mWh |
| Android OS trace | System Trace/Perfetto/power rails | Scheduling, wakeups, rail signature | Power rails đo device-level, hardware support |
| Android benchmark | Macrobenchmark PowerMetric **experimental** | Power/energy trong benchmark scenario | Pixel 6+ physical, background/system noise |
| Android legacy diagnostics | `dumpsys batterystats` | Job, wake locks, UID attribution estimates | Battery Historian không còn actively maintained |
| iOS Instruments | Time Profiler/Power Profiler/Network | CPU stacks + subsystem power impact | iOS26+ Power Profiler; phải chọn đúng device/mode |
| iOS XCTest | `XCTCPUMetric`, `XCTClockMetric` | Regression CPU time và wall time trong test | Không là trực tiếp mWh |
| iOS MetricKit | On-device aggregated reports | Trend energy/CPU metrics ở user base | Bất đồng bộ, aggregate, versioned APIs |
| Physical external meter | External power rig, dedicated test hardware | Device power/electrical readings | Setup/calibration, không nhất thiết riêng app |
| Production signals | Android vitals, Xcode Organizer, privacy-safe telemetry | User-visible impact trên distribution | Attribution, sampling/consent/selection bias |

**Phép đo nào là nguồn sự thật?** Đối với CPU bottleneck, call tree/CPU time hữu ích; với energy, power trace hoặc rig thiết bị có điều kiện chuẩn; với business correctness, durable outbox và backend ACK. Không một dashboard duy nhất thay mọi tầng.

## 11. Android Studio CPU Profiler: xác định hàm nào đang tốn CPU

Trước khi điều chỉnh WorkManager, cần tìm xem CPU time tăng do **chính thuật toán** hay do các bộ phận nền không mong đợi.

Quy trình với bản test có dữ liệu synthetic:

1. Chọn thiết bị/profile build đại diện; ghi API, ABI và build hash.
2. Mở Android Studio Profiler, chọn đúng app process; tránh nhầm remote process.
3. Bắt đầu CPU capture trước action R-104, có khoảng pre-action idle.
4. Bấm Lưu, chuẩn bị payload, sync P-104, chờ server-confirmed theo test harness.
5. Đánh dấu các giai đoạn chuẩn bị ảnh, encode, DB commit, upload, reconcile.
6. Dừng trace và đọc **main thread**, WorkManager/worker threads, coroutine dispatchers.
7. So với một run idle không có hoạt động upload.
8. Xem call stack và hot methods: JPEG decode, image transform, encryption, JSON serialization, SQLite queries, retry loop.
9. Tách CPU time **user-visible interaction** khỏi CPU time **background task**.
10. Kiểm rò rỉ vòng đời: một observer/multiple collector có làm task bị chạy hai lần sau Activity recreation không?

### 11.1. Sampling vs tracing/instrumentation

| Phương pháp | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Sample CPU stacks | Tương đối nhẹ, tìm hot paths | Ngắn quá có thể không được sample |
| Method tracing/instrumentation | Thấy call count và khoảng thời gian nhiều method | Overhead có thể làm thay đổi timing/race |
| System Trace/Perfetto | Kernel scheduling, thread states, system activity | Cần biết app trace events để đọc rõ nghiệp vụ |
| Custom region timer | Rõ action/outbox phase | Một timer không chỉ ra hàm nóng bên trong |
| Macrobenchmark | Chạy nhiều lượt, đo system behavior ổn định hơn | Setup/permissions/device constraints |

**Đừng chỉ chọn method có tổng thời gian lớn nhất** mà chưa xét inclusive vs self time: một method gọi HTTP chờ 30 giây có elapsed duration dài nhưng CPU time thấp. Tìm call stack của thread đang runnable thực sự.

### 11.2. UI thread vẫn là gate riêng

Đổi từ 24 sang 4 requests có thể giảm radio wakeups nhưng một lần serialize 12 MiB JSON trên main thread có thể gây jank/ANR. Android main thread không nên thực hiện network/blocking disk lớn; profiling cần xem frame timing và background dispatcher phù hợp.

## 12. Android: gắn trace sections và process CPU time một cách an toàn

Một synchronous section (không suspend qua threads) có thể gắn tag:

~~~kotlin
import android.os.Debug
import android.os.Process
import android.os.SystemClock
import android.os.Trace

data class CpuSample(
    val wallMillis: Double,
    val processCpuMillis: Long,
    val currentThreadCpuMillis: Double
)

fun <T> measureSynchronousPhase(
    sectionName: String,
    block: () -> T
): Pair<T, CpuSample> {
    val startWallNs = SystemClock.elapsedRealtimeNanos()
    val startProcessCpuMs = Process.getElapsedCpuTime()
    val startThreadCpuNs = Debug.threadCpuTimeNanos()

    Trace.beginSection(sectionName)
    try {
        val result = block()
        val endWallNs = SystemClock.elapsedRealtimeNanos()
        val endProcessCpuMs = Process.getElapsedCpuTime()
        val endThreadCpuNs = Debug.threadCpuTimeNanos()

        return Pair(
            result,
            CpuSample(
                wallMillis = (endWallNs - startWallNs) / 1e6,
                processCpuMillis = endProcessCpuMs - startProcessCpuMs,
                currentThreadCpuMillis =
                    (endThreadCpuNs - startThreadCpuNs) / 1e6
            )
        )
    } finally {
        Trace.endSection()
    }
}
~~~

**Giới hạn:** `Trace.beginSection/endSection` phải ghép trên **cùng thread**; không giữ section synchronous qua suspension `suspend`/dispatcher hop. Process CPU time bao gồm work của các threads khác đang chạy đồng thời, nên delta không phải CPU time “thuần” của chỉ một thao tác khi app có tải song song. `Debug.threadCpuTimeNanos()` đo **thread hiện tại**. Trace cũng không cung cấp mWh; dùng Power Profiler và network/system events để xác định năng lượng.

### 12.1. Span cho coroutine và công việc bất đồng bộ

Có thể ghi hai sự kiện `phaseStarted(phase, operationId, monotonicTimestamp)` và `phaseFinished(...)` thay vì mở một synchronous trace section qua `withContext(Dispatchers.IO)`. Với Android API/SDK hỗ trợ, async trace sections có cookie tương quan, nhưng cần gọi đúng paired API/cookie và tránh collision; kiểm docs theo `Trace.beginAsyncSection` khi implement.

~~~kotlin
suspend fun syncMeasured(
    operationId: String,
    logger: DiagnosticEventLogger,
    repository: SyncRepository
) {
    val startedNs = SystemClock.elapsedRealtimeNanos()
    logger.phaseStarted(operationId, "sync")
    try {
        repository.syncById(operationId)
    } finally {
        logger.phaseEnded(
            operationId,
            "sync",
            (SystemClock.elapsedRealtimeNanos() - startedNs) / 1e6
        )
    }
}
~~~

**Interfaces giả định:** `DiagnosticEventLogger` và `SyncRepository` không có sẵn trong Android SDK; production cần logging asynchronous có redaction, bounded queues và xử lý cancellation. Một event `phaseEnded` ở `finally` sau coroutine cancellation **không có nghĩa server confirmed** hoặc task completed; ghi explicit `outcome` và lấy trạng thái outbox/backend làm nguồn kết luận.

## 13. Android System Trace/Perfetto: đọc CPU cores và scheduling

System Trace có timeline của:

- CPU cores: thread nào chạy, độ ưu tiên/scheduling context;
- process/thread: runnable/running/sleeping/waiting, binder, wakeups;
- frames: UI/render thread, jank vs normal frames;
- disk/network events khi được cấu hình hỗ trợ;
- power rails/battery counters khi thiết bị hỗ trợ;
- Android framework/JobScheduler/WorkManager events khi trace categories phù hợp.

Một luồng điều tra:

~~~text
CPU profile reports "SyncWorker" hot
     |
Open Perfetto trace with app phase markers
     |
Find interval P-104 preparation and sync
     |
Are CPU cores busy continuously?
     |        |
     |        +-- Yes: compression/serialization/image decode
     |
     +-- No: worker often waits? Look at network,
           binder, locking, disk I/O, scheduler delays
     |
Correlate WLAN/Cellular rail, wakeups, screen state
     |
Compare against same device idle and V1/V2
~~~

Không lấy một đường CPU frequency cao làm bằng chứng chính xác về tổng energy. DVFS, big.LITTLE cores, GPU, radio/display và thermal throttling đồng thời ảnh hưởng mức tiêu thụ.

### 13.1. Trace overhead và privacy

Profiling có thể tạo file lớn, ảnh hưởng disk/network latency hoặc thermal. Thu dưới một cấu hình nhất quán, ghi profiler version và sample duration. Không chia sẻ raw Perfetto trace chứa URL/token/user-generated text; dùng synthetic test data, loại các trace events có PII và hạn chế quyền truy cập.

## 14. Android Power Profiler và On-Device Power Rails Monitor

Theo [Android Studio Power Profiler](https://developer.android.com/studio/profile/power-profiler), Power Profiler hiển thị năng lượng qua **On-Device Power Rails Monitor (ODPM)**. Tài liệu nêu ODPM khả dụng trên **Pixel 6 trở lên** với Android 10/API 29+ theo điều kiện nền tảng và thiết bị; từng rail có thể không được expose trên từng model.

Ví dụ các rail:

| Power rail | Nguồn chi phí tiềm năng |
| --- | --- |
| CPU Big/Mid/Little | Decode/compress/encrypt/serialization |
| GPU | Compose/render/image preview, GPU filters |
| WLAN | HTTP uploads trên Wi‑Fi, connection activity |
| Cellular | Modem/network wakeups, retries |
| Camera | Capture/preview/sensor |
| GPS | Vị trí và location updates |
| Display | Độ sáng và thời gian màn hình bật |
| Memory | DRAM accesses/buffers |
| UFS | Storage reads/writes |
| Sensors | Sensor hub/other sensor workloads |

**Caveat không được bỏ qua:** ODPM **đo năng lượng/công suất ở mức thiết bị** chứ không phải đo riêng ứng dụng. Android Power Profiler cho phép tương quan rail với app timeline, nhưng vẫn có noise từ hệ thống/apps khác. Nếu một app tạo HTTP request, rail WLAN tăng là evidence tương quan, **chưa** xác nhận toàn bộ rail energy thuộc app.

### 14.1. ODPM không có trên máy đang thử

Một số máy có Coulomb counters/battery gauge hiển thị điện tích còn lại hoặc dòng tức thời. Nếu không có rails:

- Không báo “power rails = 0” như thể app không dùng năng lượng;
- Dùng `dumpsys batterystats`, system trace, CPU time, network bytes/request/wakeups và real-device long-run comparison;
- Cân nhắc external power rig khi cần năng lượng định lượng;
- Gắn `UNSUPPORTED_METRIC` vào report thay vì chế ra số đo;
- Không so Pixel rails với gauge của OEM khác rồi tính phần trăm cải thiện chung.

### 14.2. Conversion và đơn vị trace

Power rail output có thể hiển thị µW, energy µW·s, W hoặc các presentation units theo công cụ. Nếu một interval cộng 21.6 triệu µW·s:

\[
E=\frac{21{,}600{,}000}{3{,}600{,}000}=6\mathrm{\,mWh}.
\]

Đây là **một rail/interval có đơn vị được xác minh**. Không cộng số power (µW) và energy (µW·s). Khi rail chỉ hiện power samples, tích phân/sum theo thời gian sample mới cho energy. Nếu sampling không đều, lấy average power đơn giản bằng mean các samples mà không trọng số thời gian có thể sai.

## 15. Android Macrobenchmark PowerMetric: đo có điều kiện

Theo [Android Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics), `PowerMetric` đang **experimental**, hỗ trợ thu power/energy theo hardware categories như CPU, DISPLAY, GPU, NETWORK, MEMORY, GPS... trên **thiết bị Pixel 6/Pixel 6 Pro trở lên**, là số **system-wide**, không mặc định per-app.

Công cụ báo mẫu số dạng:

- `power<category>Uw` — công suất µW;
- `energy<category>Uws` — năng lượng µW·s.

Một kịch bản Macrobenchmark có thể đo thao tác đồng bộ giả định, nhưng trong Android background timing có các ràng buộc:

1. Phải thiết lập target build/test module theo docs và version AndroidX Benchmark.
2. **Không** đo một Worker phụ thuộc OS giao đúng lúc nếu test cần deterministic window; nên test giai đoạn xử lý có thể điều khiển, còn OS dispatch riêng.
3. Nhiều app/OS services cùng gây rails; kiểm idle baseline và nhiễu.
4. Chạy nhiều iteration; không so exact µW giữa các models khác nhau.
5. Experimental API/permissions có thể thay đổi; pin dependency và xác nhận tests trên device thật.

### 15.1. Macrobenchmark không thay business assertion

Một run có lower energy nhưng server chưa nhận báo cáo R-104 hoặc file ảnh bị corrupt thì metric “mWh per success” không tồn tại cho run đó. Kết quả báo performance phải giữ **functional outcome** độc lập. Jank/cold-start metrics không thể dùng làm proxy chính xác cho pin.

## 16. Batterystats và Battery Historian: dùng đúng vị trí hiện nay

`Batterystats` là công cụ Android hệ thống theo dõi power-related events và UID attribution. Có thể xem jobs, wake locks, screen state, radio activity và lịch sử:

~~~sh
# Chỉ trên thiết bị/emulator test được phép và riêng biệt:
adb shell dumpsys batterystats

# Trong một thí nghiệm riêng có kiểm soát:
adb shell dumpsys batterystats --reset

# Tập hợp thêm thông tin scheduler:
adb shell dumpsys jobscheduler
adb shell dumpsys deviceidle
~~~

**Reset** batterystats làm mất lịch sử thống kê trước đó của thiết bị. Không thực hiện trên điện thoại cá nhân/production hoặc farm shared devices chưa được cấp quyền; không chạy reset giữa hai run nếu chính dữ liệu quá khứ là điều cần nghiên cứu.

Android Docs hiện **cảnh báo Battery Historian không còn được duy trì tích cực**. Ưu tiên **system tracing/Perfetto, Macrobenchmark PowerMetric hoặc Power Profiler** khi có điều kiện; Battery Historian có thể hỗ trợ đọc dữ liệu cũ/traces đã có nhưng không chọn làm nền tảng mới không có kế hoạch bảo trì.

### 16.1. Batterystats không đo riêng app từ mọi rail

UID attribution/wakelock time là các tín hiệu hữu ích nhưng có thể mang mô hình ước lượng và attribution riêng; không coi nó bằng đồng hồ đo điện độc lập. Một wakelock dài là clue; cần xem có work hữu ích, CPU active, screen/radio state và các apps cạnh tranh không.

### 16.2. Cẩn thận với việc cắm USB/sạc

Google hướng dẫn đo battery drain bằng Batterystats khi device **ngắt sạc**, chạy workload, rồi kết nối lại để lấy report. Nếu cả hai variants cắm sạc khi làm việc, battery discharge data không còn so sánh tương đương. Power rail measurements có thể vẫn có ích tuỳ công cụ/hardware, nhưng ghi `charging=true` và tránh dùng battery% drop làm outcome.

## 17. WorkManager, Background Task Inspector và JobScheduler

Android Studio **Background Task Inspector** hiển thị WorkManager jobs, task state, chain và một số thông tin wake locks/alarms. Kết hợp:

~~~sh
adb shell dumpsys jobscheduler
adb shell dumpsys batterystats
~~~

Đọc lần lượt:

1. Worker P-104 có thật sự được enqueue chưa?
2. `WorkInfo` là ENQUEUED/RUNNING/SUCCEEDED/FAILED/CANCELLED gì?
3. Có constraints chưa đáp ứng: network, battery-not-low, charging, storage?
4. Có OS restrictions: device idle, standby bucket, quota?
5. Worker chạy bao lâu và dừng do lý do nào (`WorkInfo.stopReason` khi API/library hỗ trợ)?
6. Worker bị enqueue nhiều lần do `onResume`/listener duplication không?
7. Worker claim same P-104 hay tạo operation mới sau timeout?
8. Có wakelock attribution hoặc foreground service kéo dài không?
9. Năng lượng của retry/network là bao nhiêu trên mỗi **confirmed** report?
10. Khi Worker bị stop, checkpoint/outbox có thể resume an toàn không?

### 17.1. ENQUEUED không phải thất bại về hiệu năng

OS có quyền trì hoãn background work vì device idle, app standby, power policy hoặc không có network. Một Worker ENQUEUED lâu không tự chứng minh CPU yếu. Phân tích **schedule latency** tách khỏi **CPU processing time** và **network transfer time**.

### 17.2. Tránh dùng `Result.success()` làm ACK

WorkManager SUCCEEDED có thể có nghĩa đơn vị công việc hoàn thành theo implementation, **không bảo đảm server confirmed** nếu Worker chỉ enqueue/ghi checkpoint. UI phải đọc outbox domain status; nếu HTTP timeout xảy ra sau backend commit, cần REMOTE_UNKNOWN và reconciliation.

## 18. Wake locks, alarm, polling: tìm “wake tax”

Một app có thể đánh thức CPU mỗi 15 giây chỉ để kiểm outbox rỗng. Trong 15 phút:

\[
15\,\mathrm{min}\times60\,\mathrm{s/min}/15\,\mathrm{s}=60
\]

tức **60 lần** timer dự kiến, chưa kể OS batching/suspension. Nếu chuyển sang một trigger theo event/WorkManager, app có thể giảm wakeups — nhưng **không** mặc định thành 0 vì OS và libraries cũng giữ wakelocks.

### 18.1. Những loại wake lock

- **Partial wakelock:** giữ CPU awake khi màn hình có thể tắt; cần acquire/release/timeout đúng policy.
- **WorkManager/JobScheduler/library-owned locks:** một số API tạo wakelock được attribution về app dù app không trực tiếp gọi `PowerManager.WakeLock.acquire`.
- **Network/sensor activity:** có thể làm device awake ngay cả khi app không giữ lock rõ ràng.
- **OS scheduling:** Doze/standby/low power có thể gộp hoặc trì hoãn jobs, không cho poll đúng chu kỳ.

Khi trace thấy một lock lạ, dùng docs [Identify and optimize wake locks](https://developer.android.com/develop/background-work/background-tasks/awake/wakelock/identify-wls) để tìm API/Library tạo lock; đừng xoá WorkManager/cancel everything vì tưởng một lock tên lạ là bug framework.

### 18.2. Tối ưu polling hợp lệ

| Cách cũ | Cách thay thế | Đánh đổi cần test |
| --- | --- | --- |
| Poll DB mỗi 15 giây khi không có việc | Enqueue khi outbox được commit | Race lúc enqueue vs transaction, relaunch recovery |
| Request mạng nhỏ liên tục | Batch khi payload và UX cho phép | Batching latency/retry size |
| Retry ngay không giới hạn | Exponential backoff + jitter | User-visible wait, retry budget |
| Giữ wakelock suốt upload | Để OS job/foreground API quản lý | Constraints, cancellation, recovery |
| Luôn request precise GPS | Request theo use case và permission | Accuracy/functional policy |
| Poll server liên tục | Push hint + server reconciliation khi thích hợp | Push không guaranteed delivery |
| Duy trì kết nối không cần thiết | Kết nối khi có operation, reuse hợp lý | Radio tail/connection overhead |

**Thay polling bằng silent push không đảm bảo tiết kiệm trong mọi điều kiện**, vì push delivery có thể bị giới hạn, phải reconcile, và burst updates có thể tự tăng wakeups. Đo cả network messages và job executions.

## 19. Tránh thiết kế “CPU rảnh nhưng pin vẫn tụt”

Một vài anti-pattern:

- Coroutine `while (true) { delay(1000); fetchStatus() }` trong app foreground/background để giả scheduler;
- Poll mỗi khi Activity `onResume` cùng một operation đang RUNNING;
- Lên 3 Workers độc lập cho cùng báo cáo khiến 3 threads decode/upload trùng;
- Bật high-accuracy location polling sau khi người dùng đã rời màn hình cần vị trí;
- Thực hiện preview frame processing khi camera không visible;
- Dùng timer để chờ retry thay vì durable scheduler có constraints;
- Log file lớn mỗi giây và flush/fsync vô ích trong background;
- Duy trì `PARTIAL_WAKE_LOCK` qua lỗi/cancellation không release;
- Start foreground service chỉ để vượt background restrictions mà không phù hợp user-visible use case;
- Bỏ qua low-battery/thermal state khi tác vụ có thể hoãn;
- Dùng background silent push làm “cron mỗi phút”.

### 19.1. Tìm nguồn chi phí trước khi cắt bỏ tính năng

Nếu FieldReports cần ghi GPS mỗi 2 giây để bảo vệ người lao động theo yêu cầu thực, không được tự tắt GPS vì phát hiện drain; phải thảo luận UX/safety/privacy/battery budget và tìm cấu hình đạt requirement. Performance optimization là **bài toán với constraints**, không chỉ giảm số lần gọi API.

## 20. Ví dụ cấu hình WorkManager tiết kiệm khi có thể trì hoãn

Trong trường hợp user đã lưu nháp bền, không yêu cầu upload tức thời và backend cho phép upload khi Wi‑Fi:

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun enqueueDeferredUpload(
    workManager: WorkManager,
    operationId: String
) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.UNMETERED)
        .setRequiresBatteryNotLow(true)
        .build()

    val request = OneTimeWorkRequestBuilder<ReportSyncWorker>()
        .setConstraints(constraints)
        .setInputData(workDataOf("operationId" to operationId))
        .setBackoffCriteria(
            androidx.work.BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .build()

    workManager.enqueueUniqueWork(
        "report-sync-" + operationId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

**Đây là code cần các thành phần project cụ thể:** `ReportSyncWorker` phải là một `Worker`/`CoroutineWorker` thực; `operationId` phải được lưu bền cùng outbox/owner trước enqueue. NetworkType.UNMETERED là **policy ví dụ**, có thể trì hoãn vô thời hạn khi user chỉ có mạng đo phí; **không** chọn nếu nghiệp vụ yêu cầu gửi khẩn cấp. `setRequiresBatteryNotLow` cũng có thể kéo dài pending. Tham số backoff thuộc giới hạn của WorkManager; không phụ thuộc 30 giây như thời điểm OS dispatch chính xác.

### 20.1. Khi người dùng yêu cầu “Đồng bộ ngay”

Không được áp mặc định chính sách Wi‑Fi-only cho yêu cầu user-initiated cần feedback tức thời nếu trái contract. Android có các cơ chế khác tuỳ loại việc (regular work/expedited job/long-running worker hoặc foreground service phù hợp và quyền liên quan); **chọn theo khả năng hoàn thành và quy định nền tảng hiện hành**, không dùng một API làm bypass background limits. Có thể cho người dùng chọn “Chỉ dùng Wi‑Fi” hoặc “Đồng bộ ngay qua mạng hiện tại” theo chính sách và cảnh báo chi phí phù hợp.

### 20.2. Tối ưu batching không làm mất idempotency

Batch nhiều reports nếu backend hỗ trợ, nhưng mỗi logical operation phải có durable identity. Nếu request batch timeout, server có thể đã commit một phần; cần endpoint trạng thái/ACK theo operation ID. Đừng retry toàn batch với IDs mới rồi sinh duplicate reports.

## 21. iOS Instruments Time Profiler và CPU call tree

Apple Instruments **Time Profiler** thu CPU call stacks, giúp xác định thread/hàm nóng khi xử lý ảnh và upload R-104. Không đồng nhất một phương thức tồn tại 10 giây với 10 giây CPU active: phần lớn thời gian của một HTTP request có thể là chờ mạng.

Quy trình:

1. Chạy profile/release-like build, giữ app binary hash và debug symbols/dSYM tương ứng.
2. Chọn iPhone/iPad vật lý khi quan tâm hardware và thermal; dùng simulator cho điều tra logic sơ bộ.
3. Xcode → Product → Profile → Instruments → Time Profiler.
4. Ghi baseline idle trước thao tác, rồi bắt đầu encode ảnh, commit DB và upload P-104.
5. Dùng signposts để đánh dấu từng giai đoạn, không chỉ một timer khổng lồ.
6. Đọc main thread, Swift concurrency executors, URLSession callback queues và image processing.
7. Phân biệt **self weight** và **inclusive weight** trong call trees; xem trạng thái waiting/blocking.
8. Tương quan thời gian CPU với power/network trace và thermal conditions.
9. Lặp V1/V2 xen kẽ trên cùng thiết bị, với payload/checksum và server state giống nhau.
10. Nếu Time Profiler không có symbols, kiểm build/dSYM UUID trước khi quy lỗi cho OS.

CPU Counters và Processor Trace của Apple có thể giúp xác định cache stalls và bottlenecks sâu hơn khi chip/Xcode hỗ trợ. Chúng **không phải** đồng hồ pin; xem tài liệu availability cho thiết bị cụ thể.

## 22. iOS/iPadOS 26+: đo bằng Instruments Power Profiler

Theo [Apple — Measuring your app's power use with Power Profiler](https://developer.apple.com/documentation/xcode/measuring-your-app-s-power-use-with-power-profiler), Power Profiler mới hỗ trợ iPhone/iPad chạy **iOS 26/iPadOS 26 trở lên**. Nó hiển thị các power impact signals liên quan CPU, GPU, display, networking, cùng thermal/charging và dữ liệu hệ thống theo chế độ được hỗ trợ.

### 22.1. Các bước đo

1. Dùng iPhone/iPad thật trên OS hỗ trợ, ghi model/OS build, app hash.
2. Xcode Product → Profile; thêm **Power Profiler** vào Instruments.
3. Chọn app/process, không để All Processes nếu cần app-level impact breakdown.
4. Ghi đoạn idle với cùng brightness/network/screen conditions.
5. Bắt đầu R-104/P-104 workload, giữ ba ảnh synthetic và backend state ổn định.
6. Có post-task observation window để bắt radio tail sau request.
7. Ghi thermal state, charging mode và screen brightness ở từng sample.
8. Dừng, lưu traces, so V1/V2 trên cùng model, không so scores xuyên iPhone khác đời.
9. Kết hợp Time Profiler và Network Connections/HTTP Traffic để truy hot code và request bursts.
10. Kiểm reported operation là SERVER_CONFIRMED, không dùng trace energy thay bằng chứng backend.

### 22.2. Hai giới hạn đặc biệt quan trọng

**Đang sạc:** Apple nêu khi iPhone/iPad đang sạc qua cáp hoặc MagSafe, **overall system power usage hiển thị 0** trong Power Profiler. Điều đó **không** có nghĩa máy dùng 0 W. Để đo overall usage, kết nối debug wireless và không sạc khi điều kiện đo cho phép.

**Khác model:** Apple cảnh báo values của power impact giữa các model không thể so trực tiếp. Hãy so nhiều traces của V1/V2 **trên cùng model/OS**, rồi kiểm xu hướng trên các device classes riêng. Không cộng một điểm “power impact 50” của iPhone này với “power impact 30” của iPad khác để tính trung bình ứng dụng.

### 22.3. Thu trace ngay trên thiết bị

Ở thiết bị hỗ trợ, Settings → Developer → Performance Trace có thể bật Power Profiler, dùng control trong Control Center ghi trace, sau đó chuyển tập tin về Instruments. Điều này hữu ích cho trường hợp app nền/khóa màn khi debug wired giữ silicon awake hoặc làm thay đổi điều kiện charging. Chỉ dùng với thiết bị test được cấp quyền; traces có thể chứa metadata nhạy cảm.

## 23. Các công cụ iOS trước iOS 26 và giới hạn đo pin

| Công cụ | Đo/quan sát | Không thể khẳng định |
| --- | --- | --- |
| Xcode Energy Impact gauge | Tác động năng lượng tương đối khi app chạy | Chính xác mWh/operation |
| Instruments Time Profiler | CPU stacks và hot methods | Overall battery drain |
| Instruments Energy Log/Energy Diagnostics kiểu cũ | Energy-related activity trong các phiên bản hỗ trợ | Cùng giao diện/API trên mọi Xcode mới |
| Instruments Network/HTTP Traffic | Requests, bytes, connection activity | Radio energy tỷ lệ tuyến tính với bytes |
| XCTest CPU/clock metrics | CPU work và elapsed time có baseline | Điện năng bằng mWh |
| MetricKit | Aggregated field power/performance signals | Immediate per-user P-104 trace |
| External calibrated power equipment | Power device-level khi setup chuẩn | Attribution riêng app không cần baseline |

**Khả năng xuất hiện của template Energy Log/Energy Diagnostics phụ thuộc Xcode và hệ điều hành**; tài liệu cũ đã được lưu trữ. Không buộc người học tìm chính xác một menu cũ trên Xcode mới. Trên iOS26+, Power Profiler là lựa chọn ưu tiên cho power impact; trên OS thấp hơn, cần công cụ còn hỗ trợ và nói rõ hạn chế.

Xcode Organizer có performance/energy reports từ app được phân phối theo điều kiện Apple, hữu ích để tìm cohorts nhiều hao năng lượng sau release. Những báo cáo đó không tự chứng minh một lần upload P-104 đã tiêu bao nhiêu mWh.

## 24. XCTest đo CPU và wall time cho tác vụ xử lý

XCTest có **XCTCPUMetric** đo CPU time/cycles/instructions và **XCTClockMetric** đo elapsed duration; đây là phép đo regression performance, không phải energy meter.

Ví dụ với các domain types **do dự án cung cấp**:

~~~swift
import XCTest

final class ReportEncoderPerformanceTests: XCTestCase {
    func testEncodeSyntheticReport() {
        let fixture = SyntheticReport.make(
            photoCount: 3,
            payloadMiB: 12
        )

        measure(metrics: [XCTCPUMetric(), XCTClockMetric()]) {
            let encoded = ReportEncoder.encode(fixture)
            XCTAssertGreaterThan(encoded.count, 0)
        }
    }
}
~~~

**Code minh hoạ:** SyntheticReport và ReportEncoder không tồn tại trong XCTest SDK; ví dụ chỉ compile khi dự án định nghĩa. Với app nằm ngoài UI test runner, có overload **XCTCPUMetric(application: XCUIApplication)** để chỉ định process cần đo theo API Apple. Một CPU performance test không đo network/GPS/display power hoặc tác dụng của background session do OS quản lý.

Để có số ổn định: input/checksum cố định, chạy lặp, giữ compiler optimization settings và tránh compiler loại bỏ work vì không sử dụng kết quả. Nếu lần chạy thứ hai có cache nóng mà lần đầu cold, không báo một median chung không giải thích.

## 25. iOS MetricKit: phân tích xu hướng ở thiết bị người dùng

MetricKit cung cấp metrics/diagnostics aggregate từ thiết bị theo phiên bản nền tảng, thường không phải tín hiệu realtime ngay sau một report upload. Apple mô tả việc gửi metric reports theo chu kỳ và diagnostics theo các điều kiện hỗ trợ.

Theo tài liệu Apple cập nhật, **MXCPUMetric đã được đánh dấu deprecated** và có hướng thay bằng MetricResult/CPUTimeMetric trong các SDK mới hơn. **Các API MetricManager/MetricReport asynchronous sequences thuộc iOS 27+**, vì vậy code có min target iOS26 phải có availability gating và không được copy API tương lai một cách mù quáng.

Thực hành:

- Gắn app version/OS/model cohorts ở dạng tổng hợp.
- Xem CPU time, wakeups, network/location usage và background failure signals khi metric có sẵn.
- Không dùng cumulative CPU time để suy mWh của riêng một report.
- Correlate **aggregated** P-104 completion counts và retry bytes với power-related trends.
- Không cố thu operation ID/nguyên ảnh/GPS/token cá nhân vào MetricKit logs.
- Không coi thiếu metrics là “không hao pin”: có sampling/delivery/OS limitations.
- Lab traces và production cohort metrics bổ sung nhau, không bên nào thay hoàn toàn bên kia.

## 26. iOS OSLog signposts: đánh dấu CPU/energy phases

Có thể dùng **OSSignposter** để đánh dấu các khoảng thực hiện encode, local commit, upload preparation và những sự kiện bắt đầu/kết thúc, giúp đọc timeline trong Instruments.

~~~swift
import Foundation
import OSLog

final class PayloadPreparer {
    private let signposter = OSSignposter(
        subsystem: "com.example.fieldreports",
        category: "payload-preparation"
    )

    func prepare(_ report: SyntheticReport) throws -> Data {
        let signpostId = signposter.makeSignpostID()
        let interval = signposter.beginInterval(
            "PreparePayload",
            id: signpostId
        )
        defer {
            signposter.endInterval(
                "PreparePayload",
                interval
            )
        }

        return try ReportEncoder.encode(report)
    }
}
~~~

Đây là **mã minh họa**: SyntheticReport/ReportEncoder phải được triển khai trong project. Với một task bất đồng bộ chuyển actor/thread hoặc URLSession, dùng event begin/end có correlation ID, không suy “interval 30 giây = 30 CPU-s”. Theo docs, signposter interval state phải được ghép với đúng begin/end; signposts cũng có thể chứa dữ liệu nên không đính kèm mô tả báo cáo, token, ảnh hay tọa độ thật.

### 26.1. Thermal và Low Power Mode

Đọc điều kiện OS có thể giúp loại các runs không tương đương:

~~~swift
import Foundation

struct EnergyTestConditions {
    let lowPowerMode: Bool
    let thermalState: ProcessInfo.ThermalState
}

func currentEnergyConditions() -> EnergyTestConditions {
    let info = ProcessInfo.processInfo
    return EnergyTestConditions(
        lowPowerMode: info.isLowPowerModeEnabled,
        thermalState: info.thermalState
    )
}
~~~

**Lưu ý:** Thermal/Low Power Mode là **điều kiện hệ thống**, không phải phép đo mWh. Khi nhiệt tăng, CPU có thể bị throttling, ảnh hưởng latency và power. Một run V1 lúc mát, V2 lúc nóng **không** cho phép kết luận code V2 tốt/xấu dựa trên CPU alone.

## 27. iOS background work: chọn đúng cơ chế trước khi tối ưu

| Nhu cầu | Cơ chế iOS phù hợp | Hệ quả CPU/pin cần quan sát |
| --- | --- | --- |
| Hoàn tất đoạn ngắn sau khi app rời foreground | UIApplication.beginBackgroundTask | Bounded execution/expiration, không phải scheduler định kỳ |
| OS refresh nhẹ có thể hoãn | BGAppRefreshTaskRequest | OS decides when, wake frequency |
| Công việc nền kéo dài hơn khi đủ điều kiện | BGProcessingTaskRequest | Network/power constraints, bounded deadline/expiration |
| Tiếp tục tác vụ do user khởi xướng (iOS 26+ và capability đúng) | BGContinuedProcessingTask | Progress/cancel/user expectations, tài nguyên tác vụ |
| Upload/download file-backed | URLSessionConfiguration.background | Radio bytes/retries/OS-owned transfer |
| Audio/location/BLE đúng use case | Respective background modes | CPU/sensor/radio/permission, hạn chế OS |
| Cron cần đúng giờ | Server-side scheduled task + push hint khi phù hợp | Push không guaranteed, app background execution vẫn discretionary |

Một ứng dụng không được dùng một vòng polling mỗi 15 giây trong background và coi là API hợp lệ thay BGTaskScheduler. BGTaskScheduler earliestBeginDate không phải SLA chạy đúng phút. Khi tác vụ bị hết hạn, phải checkpoint và báo completion theo API; không giữ wakelock/CPU hoặc retry vô hạn.

### 27.1. Background URLSession: CPU app gần 0 nhưng radio vẫn tiêu năng lượng

Nếu OS-owned background URLSession tiếp tục upload khi app process bị suspend, CPU time **của process app** có thể rất thấp, trong khi modem/WLAN và OS transfer components vẫn dùng điện. Do đó CPU process riêng có thể **đánh giá thấp tác động energy** của tác vụ do app yêu cầu. Dùng Power Profiler/network trace để theo dõi device/app impact, backend canonical ACK để xác nhận hoàn tất.

### 27.2. System termination và user force quit khác nhau

Background URLSession có thể tiếp tục qua OS termination trong phạm vi chính sách, nhưng **user swipe-force-quit** làm hành vi chuyển nền/OS relaunch khác và có thể hủy transfers. Không lấy một lần gọi app.terminate trong XCTest rồi tuyên bố đã kiểm mọi điều kiện background scheduling. Nêu rõ loại termination và hệ thống có thực sự giao task hay không.

## 28. Radio tail, batching và network efficiency

Việc mở liên tục các network connections/requests nhỏ có thể giữ Wi-Fi hoặc cellular radio ở power state cao, kể cả sau thời điểm data đã truyền. “Radio tail” **không có một giá trị thời gian cố định** dùng cho mọi modem, OS, AP hoặc mạng di động.

~~~text
V1: request nhỏ, cách nhau, nhiều trạng thái radio active/tail
   |--HTTP1--|    |--HTTP2--|    |--HTTP3--|
   [active/tail]  [active/tail]  [active/tail]

V2: gom các requests hợp lệ thành một đợt
   |-----------------HTTP burst------------------|
   [active/tail]
~~~

### 28.1. Batching có điều kiện

- Gom metadata và uploads nếu backend hỗ trợ và user không cần update tức thời.
- Giữ resumability/chunking cho tệp lớn; đừng biến một lỗi 1 ảnh thành resend 12 MiB toàn bộ.
- Reuse connections khi hợp lý, nhưng không giữ kết nối sống vô thời hạn chỉ vì tưởng tiết kiệm.
- Đảm bảo idempotency key **P-104** ổn định qua timeout, retry và process death.
- Test mạng yếu/high latency/cellular/metered riêng với Wi-Fi.
- Đo request count, transfer bytes, retry bytes, wakeups, network rail và total energy.
- Server có thể commit nhưng ACK bị mất: cần REMOTE_UNKNOWN, không retry với logical ID mới.
- Giữ local/outbox state khi OS trì hoãn network hoặc Low Power Mode được bật.

### 28.2. Bảng đo minh họa cùng workload 12 MiB

| Thông số | V1 | V2 |
| --- | ---: | ---: |
| Tổng bytes upload thành công | 12 MiB | 12 MiB |
| HTTP requests | 24 | 4 |
| Bytes retry | 0 MiB | 0 MiB |
| Network energy tăng thêm so idle (giả định) | 8 mWh | 5 mWh |
| Confirmed reports | 1 | 1 |
| Khoảng quan sát | 10 phút | 10 phút |

Trong dữ kiện giả định, chênh **3 mWh**, giảm \(3/8=37.5\%\) đối với **network cost tăng thêm**. Đây **không** là tỷ lệ giảm toàn bộ pin/app energy: có thể V2 tiêu CPU nén ảnh nhiều hơn hoặc tạo peak memory/GPU mới.

## 29. Camera, location, BLE và image pipeline: phần dễ bị quên

| Thành phần | Tác nhân năng lượng | Điều cần đo/kiểm |
| --- | --- | --- |
| Capture ảnh | Sensor, ISP, GPU và display | Camera preview có dừng khi không visible? |
| JPEG/HEIC decoding | CPU/codec/GPU, memory bandwidth | Downsampling, memory peaks, completion time |
| Video record/export | Codec, GPU/CPU, file I/O | Throughput, thermal, foreground user intent |
| GPS | High-accuracy location updates | Interval, accuracy, permission, background mode |
| BLE scanning | Radio scanning/advertisement | Scan duty cycle; cancel khi session kết thúc |
| Audio | Background audio/codec hardware | Chỉ chạy khi use case đúng |
| Encryption | Crypto CPU/memory | Không bỏ bảo mật để tiết kiệm |
| File-backed transfer | Storage I/O và radio | Chunk/retry/idempotency/correct file |
| Animation & bright display | GPU/pixel luminance | Dark mode/animation savings có đạt UX? |
| Frequent DB fsync | UFS/disk, CPU wake | Batch khi không làm mất durability |

**Tối ưu không được làm sai nghiệp vụ:** Không tự hạ GPS accuracy trong một luồng an toàn quan trọng; không bỏ local transaction/chữ ký/idempotency; không giữ camera hoạt động sau khi user rời màn. Hãy xác định constraint với product/security trước.

### 29.1. Ảnh nén nhỏ không bảo đảm RAM/CPU nhỏ

Một ảnh 4.000 × 3.000 px có 12 triệu pixels. RGBA 4 bytes/pixel xấp xỉ **48 triệu bytes ≈45.8 MiB** trước copies/decoder buffers/GPU textures. Ba decoded frames trong RAM có thể tạo peak >137 MiB chỉ riêng raw buffers. Thử nghiệm nên ghi image dimensions, downsample resolution, decoded memory, process RSS và CPU encode time; không dùng file JPEG 8 MiB như đại diện cho decoded memory 8 MiB.

## 30. Phân tích thống kê: paired delta, median và độ tin cậy

Giả định sáu cặp **V1/V2 trên cùng thiết bị, điều kiện giống nhau**, idle-subtracted energy tính bằng mWh:

| Pair | V1 | V2 | V1 − V2 |
| --- | ---: | ---: | ---: |
| 1 | 45 | 28 | 17 |
| 2 | 42 | 29 | 13 |
| 3 | 48 | 30 | 18 |
| 4 | 44 | 27 | 17 |
| 5 | 47 | 31 | 16 |
| 6 | 43 | 28 | 15 |

Median V1: \(44.5\) mWh; median V2: \(28.5\) mWh; **median của paired deltas = 16.5 mWh**. Chênh hai medians là **16 mWh**, không tự đồng nhất nó với median paired delta. Tỷ lệ tính trên hai medians:

\[
\frac{44.5-28.5}{44.5}\times100\%\approx35.96\%.
\]

Sáu pairs chỉ là minh họa, **không đủ để khẳng định cải thiện có ý nghĩa thống kê** trong mọi điều kiện, nhất là p95 tail. Trên thiết bị thật cần đặt trước số lần đo, randomized/interleaved ABBA/BAAB, cooldown khi thermal drift, báo confidence interval khi hợp lệ.

### 30.1. Metrics song song không được lược bỏ

- N, số runs lỗi, precondition failures và lý do loại sample.
- Median/IQR/paired delta của mWh/confirmed operation.
- CPU-s/operation và CPU hot-path changes.
- p50/p95 upload latency; p95 với n=6 **không ổn định**.
- Requests/bytes/retry bytes, wakeups, wakelock seconds.
- Background completion/pending counts theo OS constraints.
- UI jank/ANR/crash/data integrity errors.
- Correct account/tenant, same operation ID và one server effect.
- Model/OS/thermal/battery/charging/network/screen state.

### 30.2. Những mục tiêu sau là policy giả định, không phải chuẩn Google/Apple

Ví dụ product owner đặt gate: giảm incremental energy **ít nhất 15%**, p95 latency không tăng quá **10%**, test server-confirmed success **≥99.5%** trong một dataset đủ lớn, không có data loss/cross-account leak. Đây là các ngưỡng **do nhóm quyết định**, cần xem uncertainty, business criticality và hạn chế mẫu, không phải SLA OS hoặc lời hứa trên mọi phone.

## 31. Thiết kế energy budget theo người dùng và kết quả nghiệp vụ

Một sản phẩm không nên chỉ có mục tiêu “CPU dưới 20%” vì workload và phần mềm hệ thống khác nhau. Với FieldReports, yêu cầu có thể viết:

- **Một lần Save:** hoàn tất durable local commit nhanh và không giữ display/CPU bận sau khi UI báo LOCAL_SAVED.
- **Một lần Upload:** có đúng một logical server effect, báo trạng thái chính xác, không tạo retry không giới hạn.
- **Không có outbox:** app không poll network mỗi vài giây trong background.
- **Người dùng chọn Wi-Fi only:** không dùng cellular để upload bulk data khi không có consent/policy.
- **Ở Battery Saver/Low Power Mode:** tác vụ được hoãn hoặc chạy với hạn chế theo requirement, không mất dữ liệu.
- **Khi người dùng bấm Sync now:** không dùng defer policy khiến chức năng không đáp ứng mà không giải thích.
- **Khi A logout/B login:** không dùng token B để hoàn tất P-104, không hiển thị data A cho B.

### 31.1. Đổi mAh sang Wh: có ích nhưng dễ bị lạm dụng

Giả sử một pin **4.500 mAh**, điện áp danh định **3.85 V**:

\[
E_{\mathrm{nominal}} = 4.5\,\mathrm{Ah}\times3.85\,\mathrm{V}
=17.325\,\mathrm{Wh}.
\]

Một phép đo incremental **28 mWh = 0.028 Wh** bằng khoảng:

\[
0.028/17.325\times100\%\approx0.162\%
\]

so với năng lượng **danh định** của pin ví dụ. **Không** nói “mỗi báo cáo làm pin giảm chính xác 0.162%” vì pin ageing, voltage curve, SOC, nhiệt, battery management và baseline screen/radio đều làm kết quả thật khác. Phép đổi này chỉ giúp người học nhìn quy mô đơn vị.

### 31.2. Energy per useful operation, không per HTTP attempt

Nếu V1 dùng 20 mWh cho một attempt nhưng phải retry trung bình 2 lần để thành công, còn V2 dùng 28 mWh một lần nhưng thành công ổn định, không được so 20 < 28 rồi kết luận V1 tốt. Measure:

~~~text
total incremental energy across attempts / confirmed operations
total bytes including retries / confirmed operations
wall latency to confirmation / user-visible request
number of duplicate business effects / logical operation
~~~

Trong các fault-injection scenarios, báo cả **success probability** và pending/failed cases. Một variant không hoàn tất trong window không được che dưới mẫu số chỉ chứa những runs đã thành công, vì đó là survivorship bias.

## 32. Ma trận OS/device/thermal và mạng cho bài toán nền

| Điều kiện | Android cần quan sát | iOS cần quan sát | Cảnh báo |
| --- | --- | --- | --- |
| Screen on, app foreground | CPU/UI frames, battery/Power Profiler | Instruments CPU + Power Profiler | Display energy là yếu tố lớn |
| Screen off, app background | JobScheduler/WorkManager/Doze | BGTaskScheduler/URLSession background | Không chờ task đúng giờ |
| Low battery | Battery Saver, requiresBatteryNotLow | Low Power Mode | Delay có thể đúng policy |
| Device charging | Charging constraints/ODPM availability | Power Profiler overall usage có thể 0 khi sạc | Không so discharge số đo |
| Thermal hot | DVFS/throttling, CPU pressure | ProcessInfo thermalState | Cần cooldown hoặc phân tầng |
| Wi-Fi tốt | WLAN rail, throughput/requests | Network + power impact | Cùng AP/signal |
| Cellular yếu | Modem tail/retries | Cellular power + network stats | Farm có thể không có SIM |
| Airplane/offline | Durable queue, no polling loop | Offline outbox, deferred transfer | Không báo SYNCED giả |
| OEM Android limits | Standby bucket/battery restrictions | Không suy tương đương Android | Chạy physical OEM |
| iPhone iOS cũ | Không áp dụng | Time Profiler/Energy diagnostics, MetricKit có điều kiện | Không gọi Power Profiler iOS 26 |
| iPhone iOS 26+ | Không áp dụng | On-device/Instruments Power Profiler | Same-model comparisons |
| App process death | Durable outbox/worker recovery | Background session and file protection | Không giả force-quit là LMK |

### 32.1. Device class và điều kiện đo phải đi cùng

Nếu V2 chỉ đo trên Pixel flagship còn V1 đo trên Android low-RAM, không có so sánh nhân quả. Hãy tạo **paired runs theo từng model**. Sau khi thấy kết quả nhất quán trên Pixel có ODPM, kiểm lại bằng coarse CPU/wakeup/throughput metrics trên OEM khác; không tự kết luận absolute mWh giống nhau.

### 32.2. Screen-off/idle cần một cửa sổ đo riêng

Khi user khóa màn hình, OS có thể áp Doze/idle và suspend app. Một lần chạy nền không có background job trong 15 phút có thể dùng ít pin **vì hệ thống chưa cho phép chạy**, chứ không phải code V2 tốt hơn. Báo riêng:

- Năng lượng trong thời gian chờ;
- Work dispatched count và scheduled-to-start latency;
- Số confirmed reports trong deadline;
- Năng lượng cho những reports đã thực sự hoàn tất;
- Các job pending/cancelled và reason.

Không thể chỉ so mWh rồi khen một variant không làm gì cả.

## 33. Quy trình truy nguyên một hồi quy CPU/pin

Giả định sau bản cập nhật, feedback nói điện thoại nóng và pin tụt khi bật “đồng bộ tự động”.

**Bước 1 — Chứng thực hiện tượng:** Thu model/OS/app build, workload số reports/ảnh, foreground/background, network state, thermal, thời gian, session state. Không dựa vào một ảnh battery screenshot.

**Bước 2 — Kiểm business telemetry:** Có bao nhiêu P-104 attempts cho một operation, duplicate work enqueues, requests/minute, bytes retries, server outcomes.

**Bước 3 — Thu Android trace/iOS trace phù hợp:** CPU Profiler/Time Profiler, power rails/Power Profiler, wake locks/jobs/network. Chọn physical device có metric support; xem idle baseline.

**Bước 4 — Đặt giả thuyết có thể bác bỏ:**

| Giả thuyết | Dấu hiệu dự kiến | Thử nghiệm |
| --- | --- | --- |
| H1: Duplicate sync Worker | Nhiều worker IDs cho cùng P-104 | Trace/scheduler + outbox claims |
| H2: Image decoding quá nặng | CPU big rail/call stacks image decode, memory peaks | Downsample variant |
| H3: Busy polling | Wakeups đều mỗi 15s, network calls khi outbox rỗng | Event-triggered variant |
| H4: Radio tail do requests nhỏ | WLAN/cellular rail nhiều bursts | Batch requests được backend hỗ trợ |
| H5: OS idle delay | ENQUEUED lâu, CPU gần 0 | Check constraints/standby/Doze, không sửa CPU |
| H6: Debug/sạc tạo số đo sai | V1/V2 khác charging/thermal/profiler settings | Repeat controlled ABBA |
| H7: Retry logic tạo ID mới | P-105 thay P-104, duplicated server effects | Fault-inject lost ACK |
| H8: Account B tiếp tục job A | Actor/tenant mismatch logs | User switch fencing test |

**Bước 5 — Đổi một cơ chế:** Ví dụ giới hạn upload parallelism từ 3 xuống 1, rồi đo CPU/energy/latency. Nếu cùng lúc đổi ảnh nén, network batching và caching, không thể quy tác động cho một thay đổi cụ thể.

**Bước 6 — Đánh giá tradeoff:** Có thể giảm energy nhưng latency tăng 40%, P-104 pending quá lâu khi dùng cellular. Cần review requirement.

**Bước 7 — Xác nhận regression và chống tái phát:** Thêm unit/domain test, performance benchmark, OS device smoke và server contract assertions.

### 33.1. Lưu artifacts để tái hiện

Một bug report đúng có source commit, app/test binary digest, model/OS, API level, brightness/charging/thermal/network, trace references, payload checksum/bytes, count HTTP requests, OS job state, confirmed server effect và expected/actual. Logs/trace có thể chứa identifiers nên **redact**, áp retention và access policy.

## 34. Release gates cân bằng năng lượng, CPU, latency và đúng đắn

Không có một ngưỡng CPU%/mWh chung cho mọi app. Các ví dụ sau là **policy nội bộ minh họa**, không phải yêu cầu của Android hay Apple:

| Điều kiện | Gate được đề xuất |
| --- | --- |
| A/X report R-104 mất sau local commit | **BLOCK** |
| B/Y thấy dữ liệu/ảnh A/X | **BLOCK** |
| Worker của A dùng B token | **BLOCK** |
| UI báo SERVER_CONFIRMED trước backend ACK | **BLOCK** |
| Duplicate server effects cho cùng operation ID | **BLOCK** |
| Upload success giảm đáng kể do batching/constraints | **BLOCK/REVIEW theo SLA** |
| Energy regression vượt budget với paired proof | **REVIEW/BLOCK theo product severity** |
| CPU time tăng nhưng energy/latency không đổi | Điều tra, không auto BLOCK bằng một metric |
| High energy chỉ do màn hình sáng khác baseline | **INVALID_EXPERIMENT**, đo lại |
| Power rails unsupported trên required OEM | Chỉ report metric gap; dùng alternative evidence |
| BGTask/WorkManager chưa được OS giao trong window | PENDING/INCONCLUSIVE, không tự PASS/FAIL CPU |
| Thermal throttling xảy ra một nửa runs | Loại/stratify theo policy có ghi nhận |
| Test lặp không ổn định hoặc n quá nhỏ | INSUFFICIENT_EVIDENCE, không tuyên bố cải thiện |
| Battery optimization vi phạm quyền/location | **BLOCK** |
| mWh giảm nhưng p95 latency tăng quá yêu cầu | **BLOCK/REVIEW** |

### 34.1. Pseudocode có thứ tự ưu tiên

~~~text
function decideEnergyRelease(run):
    if run.hasSecurityOrDataLossOrFalseAckOrDuplicateEffects:
        return BLOCK
    if run.didNotCompleteRequiredOperations:
        return INSUFFICIENT_EVIDENCE
    if run.missingRequiredDeviceOrEnergyMetric:
        return INSUFFICIENT_EVIDENCE
    if run.conditionsDifferOrThermalConfounded:
        return INVALID_EXPERIMENT
    if run.energyRegressionSignificantAndOverBudget:
        return REVIEW_OR_BLOCK
    if run.latencyOrAccessibilityRegression:
        return REVIEW_OR_BLOCK
    return PASS
~~~

**Lưu ý:** Pseudocode không là chính sách CI mặc định; phải dùng ngưỡng, interval và thiết bị hỗ trợ do team phê duyệt. Một test energy không thay thế integration test kiểm server idempotency.

### 34.2. Chênh lệch nhỏ hơn nhiễu phép đo

Khi per-run variance lớn, một con số giảm 2% có thể nhỏ hơn sai số do modem/thermal. Không làm tròn một cải thiện 2.1% thành “tiết kiệm 20% pin”; nếu chưa đủ power statistical, ghi **INCONCLUSIVE** và tập trung các bottlenecks có evidence rõ.

## 35. Postmortem minh họa: vì sao FieldReports nóng và hao pin?

### 35.1. Phát hiện

Trên một Pixel vật lý có ODPM, build V1 cho thấy CPU spikes và WLAN rail bursts khi app nền. QA nhận thấy mỗi lần Save enqueue nhiều workers; sau khi mạng mất ACK, retry tạo P-105 thay vì P-104. Đây là **tình huống giả định**.

### 35.2. Bằng chứng mẫu

| Evidence | V1 | V2 | Diễn giải |
| --- | --- | --- | --- |
| Reports input | R-104 + 3 ảnh, 12 MiB | Như V1 | Workload tương đương |
| Operation identity | P-104 nhưng retries tạo P-105 | Giữ P-104 | V1 sai idempotency |
| HTTP requests/success | 24 | 4 | V2 batch |
| CPU time/operation | 24 CPU-s | 17 CPU-s | Tối ưu encode/wakeup |
| Median incremental energy | 44.5 mWh | 28.5 mWh | Chỉ là dữ kiện giả |
| Idle timer wakeups/15 phút | 60 nếu OS cho timer chạy đều | Event-triggered, phụ thuộc OS | Không cam kết zero |
| Server effects | Có nguy cơ duplicate | 1/canonical P-104 | Correctness gate |
| Offline pending | Retry loop không backoff | Durable outbox/backoff | V2 có khả năng recover |
| Cross-account | Worker có thể đọc global user | Worker đọc owner từ outbox | Cần security test |

### 35.3. Kết luận nguyên nhân và giới hạn

- Polling và các requests nhỏ làm tăng wakeups/radio activity trong thí nghiệm.
- Decode/encode ảnh đồng thời làm tăng CPU và memory.
- Retry với new operation ID vừa tốn tài nguyên vừa có thể gây **trùng business effects**.
- WorkManager scheduling chưa chắc chạy đúng giờ; cải thiện median energy không chứng minh scheduler latency.
- ODPM đo rails ở cấp thiết bị; cần paired baseline và xác nhận trên OEM khác.
- Sáu pairs là dữ kiện minh họa, không có bằng chứng significance hay fleet-wide savings.

### 35.4. Hành động khắc phục

1. Ghi P-104 bền trước network, đọc lại same ID trong Worker.
2. Unique work + atomic claim để chặn duplicate processing, owner check trước sử dụng token.
3. Dùng file-backed staging để tránh giữ cả ba ảnh full-res trong RAM.
4. Batch/reuse requests khi backend contract cho phép, có resumable upload.
5. Thay 15s timer bằng event-driven outbox scheduling/OS background APIs.
6. Dùng exponential backoff/jitter và tôn trọng metered/battery constraints theo user intent.
7. Chỉ báo SYNCED khi nhận server canonical ACK/reconciliation.
8. Chạy lại V1/V2 xen kẽ trên cùng thiết bị, báo CPU/energy/latency/data correctness.
9. Kiểm Android low-RAM/OEM và iPhone iOS26+ physical, phân tầng theo platform.
10. Thêm regression tests cho duplicate worker, account switch, retry lost ACK và performance metrics.

**Kết luận postmortem:** Process CPU, radio rail và battery drain có liên hệ nhưng không thể suy từ một con số. Quyết định tối ưu phải dựa vào **năng lượng trên một tác vụ hữu ích thực sự hoàn tất**, môi trường đo phù hợp, và các bất biến dữ liệu/bảo mật.

## 36. Ma trận 100 ca kiểm thử CPU, năng lượng và tác vụ nền

Các ca **PWR001–PWR100** dưới đây là **test plan gợi ý**, chưa phải kết quả đã chạy. Mỗi ca cần gắn: device/OS/build, foreground/background, nhiệt/độ sáng/trạng thái sạc, network profile, fixture, metric units, expected outcome, raw trace reference và kết luận business. Một ca đo chưa có thiết bị hỗ trợ metric phải ghi **UNSUPPORTED/INCONCLUSIVE**, không coi giá trị 0 là PASS.

### 36.1. Nguyên lý phép đo và kiểm soát nhiễu — PWR001–PWR020

| Mã | Tình huống đo | Kỳ vọng |
| --- | --- | --- |
| **PWR001** | Phân biệt CPU time với wall time | Có đơn vị và định nghĩa riêng |
| **PWR002** | CPU time tổng của 4 threads song song | Không ép dưới wall duration |
| **PWR003** | CPU utilization hiển thị khác cách scale | Ghi core count/denominator |
| **PWR004** | Công suất 350mW trong 600s | Energy 210J = 58.33mWh |
| **PWR005** | 21.6 triệu µW·s | Đổi đúng 6mWh |
| **PWR006** | Đo battery percentage trong 5 phút | Không dùng làm proof chính |
| **PWR007** | Baseline và treatment khác brightness | INVALID_EXPERIMENT |
| **PWR008** | V1 không sạc, V2 cắm sạc | Không so battery drain trực tiếp |
| **PWR009** | V1 mát, V2 thermal throttling | Cooldown/stratify rồi đo lại |
| **PWR010** | Cùng device nhưng OS update giữa hai runs | Ghi version và invalidate unpaired comparison |
| **PWR011** | V1 cold cache, V2 warm cache | Reset/recreate comparable state |
| **PWR012** | V1 Wi‑Fi, V2 cellular | Tách network profiles |
| **PWR013** | V1/V2 cùng 12MiB synthetic ảnh | Fixture bytes/hash tương đương |
| **PWR014** | Mẫu thử có background app khác gây radio load | Ghi nhiễu, không gán toàn bộ cho app |
| **PWR015** | Một lần chạy giảm energy 5% | Không kết luận significance |
| **PWR016** | Chạy ABBA/BAAB nhiều lượt | Reduced temporal/thermal drift bias |
| **PWR017** | V1/V2 có window duration khác nhau | Chuẩn hóa energy/confirmed operation và báo latency |
| **PWR018** | V2 ít pin vì không chạy job | Không coi là optimization thành công |
| **PWR019** | 4.500mAh × 3.85V | 17.325Wh nominal, không suy pin% chính xác |
| **PWR020** | Có energy trace nhưng không có server outcome | INSUFFICIENT_EVIDENCE |

### 36.2. Android CPU, power rails và scheduler — PWR021–PWR040

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **PWR021** | Profile synchronous encode trên Android | Process/thread CPU delta với đúng đơn vị |
| **PWR022** | CPU trace cho WorkManager Worker | Có tên thread/trace phase và call stack |
| **PWR023** | Trace.beginSection với synchronous block | begin/end ghép cùng thread |
| **PWR024** | Coroutine suspend qua dispatcher | Không giữ synchronous trace section qua thread hop |
| **PWR025** | Perfetto main thread bị block vì encode | Xác định jank/UI issue đúng |
| **PWR026** | HTTP call 10s chờ mạng, CPU time thấp | Không suy 10 CPU-seconds |
| **PWR027** | Pixel ODPM hỗ trợ Power Profiler | Có rail power/energy data |
| **PWR028** | Device không hỗ trợ ODPM | UNSUPPORTED_METRIC, không fake zero |
| **PWR029** | ODPM WLAN rail tăng khi upload | Correlate, không quy toàn bộ cho app |
| **PWR030** | Compare rails giữa Pixel và OEM khác | Không coi score absolute tương đương |
| **PWR031** | Macrobenchmark PowerMetric trên Pixel vật lý phù hợp | Energy/Power unit rõ, API experimental |
| **PWR032** | Macrobenchmark PowerMetric trên emulator | Không báo real rail metric supported |
| **PWR033** | Batterystats khi test offline | Quan sát system wakeups/wakelocks |
| **PWR034** | Battery Historian mới trong CI | Ghi không còn actively maintained; dùng alternative |
| **PWR035** | Reset batterystats trên test device | Chỉ khi được phép và không cần lịch sử cũ |
| **PWR036** | Background Task Inspector có 2 jobs trùng P-104 | Detect duplicate enqueue/claim |
| **PWR037** | JobScheduler job ENQUEUED do constraint | Phân biệt delay với CPU overload |
| **PWR038** | WorkInfo stopReason có trên library/API | Phân loại reason, không đoán |
| **PWR039** | Partial wakelock giữ 15 phút ngoài nhu cầu | Tìm owner và release/cancel đúng |
| **PWR040** | Wakelock thư viện attribution vào app | Không giả app tự acquire mà bỏ qua library |

### 36.3. iOS CPU, power impact, MetricKit — PWR041–PWR060

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **PWR041** | Time Profiler trên iPhone thật | CPU call stacks và app build được ghi |
| **PWR042** | Symbolication dSYM không khớp | Không kết luận hot method sai |
| **PWR043** | CPU Counters không hỗ trợ chip | UNSUPPORTED, dùng Time Profiler thay thế |
| **PWR044** | iPhone iOS 26+ Power Profiler | Đúng công cụ/OS/device |
| **PWR045** | iPhone iOS 25, tìm Power Profiler mới | Ghi unavailable, chọn older tool phù hợp |
| **PWR046** | Power Profiler với device đang cắm sạc | Overall system power 0 không phải zero consumption |
| **PWR047** | Thu power trace bằng wireless debug không sạc | Ghi charging=false và conditions |
| **PWR048** | App chọn All Processes | Không giả có app-specific subsystem impact |
| **PWR049** | App impact score của hai iPhone khác models | Không so trực tiếp |
| **PWR050** | On-device Power Trace gửi về Instruments | Giữ source metadata, redaction |
| **PWR051** | XCTest XCTCPUMetric synchronous encoding | CPU metric, không gọi mWh |
| **PWR052** | XCTest XCTClockMetric cùng block | Wall time riêng CPU time |
| **PWR053** | UI tests đo app process khác runner | Cân nhắc XCTCPUMetric(application:) |
| **PWR054** | OSSignposter begin/end intervals | Cùng interval state, Instruments tương quan |
| **PWR055** | OSLog signpost chứa token/report description | Privacy FAIL |
| **PWR056** | Low Power Mode toggled giữa paired runs | Invalid comparison hoặc stratified experiments |
| **PWR057** | Thermal state thay vì code xấu | Cooldown/report thermal drift |
| **PWR058** | MetricKit report chưa được delivery | Không kết luận app energy=0 |
| **PWR059** | MXCPUMetric đã deprecated | Versioned API path, không auto import future SDK |
| **PWR060** | iOS27-only MetricReport API trên target iOS26 | Availability gate / compile-safe alternative |

### 36.4. Background work, networking, file và reliability — PWR061–PWR080

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **PWR061** | V1 poll outbox mỗi 15s trong 15min | 60 expected opportunities nếu OS cho, đo actual wakeups |
| **PWR062** | V2 event-driven enqueue khi commit | Không bỏ sót P-104 khi process death |
| **PWR063** | WorkManager unique work cho P-104 | Không enqueue hai logical operations |
| **PWR064** | RequiresBatteryNotLow khi pin thấp | Pending hợp lệ, UI không false SYNCED |
| **PWR065** | NetworkType.UNMETERED nhưng user chỉ có metered | Không giả upload đã chạy |
| **PWR066** | User yêu cầu Sync now qua cellular | Chính sách/consent đúng, không defer vô điều kiện |
| **PWR067** | Expedited work hết quota | Fallback/phân loại theo OS policy |
| **PWR068** | Foreground worker/service user-visible | API/permission/notification đúng, release energy |
| **PWR069** | Wakelock không release sau exception | Leak test FAIL, cleanup finally |
| **PWR070** | Background URLSession app process suspended | Đo radio/OS transfer, không chỉ app CPU |
| **PWR071** | BGAppRefreshTask OS trì hoãn | Không đặt kỳ hạn 1 phút |
| **PWR072** | BGProcessingTask yêu cầu sạc/mạng | Test constraints, dữ liệu vẫn durable |
| **PWR073** | iOS26 Continued Processing do user bắt đầu | API/capability, cancel/progress hợp lệ |
| **PWR074** | iOS user force quit giữa transfer | Không mong auto relaunch như system termination |
| **PWR075** | HTTP timeout sau backend commit | REMOTE_UNKNOWN, same P-104 reconcile |
| **PWR076** | Retry mới tạo P-105 | FAIL idempotency, tốn năng lượng trùng |
| **PWR077** | Batch nhiều requests nhỏ | Đo network rail + end-to-end effects |
| **PWR078** | Batch lớn khiến resend 12MiB | Đo retry bytes/chunkability |
| **PWR079** | Camera preview vẫn mở sau leave screen | Sensor/CPU energy regression |
| **PWR080** | GPS/BLE scanning tiếp tục không có user need | Stop theo permissions/lifecycle |

### 36.5. Thống kê, bảo mật, CI và release gates — PWR081–PWR100

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **PWR081** | Idle 145mWh, V1 total 190mWh | Incremental V1=45mWh |
| **PWR082** | Idle 145mWh, V2 total 173mWh | Incremental V2=28mWh |
| **PWR083** | Giảm 45→28 mWh | Reduction≈37.78% cho một dữ kiện, không statistical conclusion |
| **PWR084** | Paired samples V1 median 44.5 | Đúng median mWh |
| **PWR085** | Paired samples V2 median 28.5 | Đúng median mWh |
| **PWR086** | Paired differences 17,13,18,17,16,15 | Median delta 16.5mWh |
| **PWR087** | Chênh hai medians 16mWh | Không đồng nhất median paired delta |
| **PWR088** | Tỷ lệ hai medians 44.5→28.5 | ≈35.96%, n=6 giả định |
| **PWR089** | Tính p95 latency chỉ với n=6 | Không claim stable tail |
| **PWR090** | Energy tiết kiệm nhưng server success giảm | Release gate FAIL/REVIEW |
| **PWR091** | UI báo Synced khi Worker mới enqueue | BLOCK false success |
| **PWR092** | A logout, B login, Worker dùng token B cho P-104 | BLOCK security |
| **PWR093** | Lỗi mất nháp sau BG cancellation | BLOCK data loss |
| **PWR094** | Trace/upload logs chứa PII/token/GPS | BLOCK artifact privacy |
| **PWR095** | CI emulator không có power rail | Metric unsupported, không fabricate |
| **PWR096** | Device farm khác charging/thermal | Không gộp paired effect |
| **PWR097** | OS chưa dispatch BGTask trong window | Pending/INCONCLUSIVE, không energy PASS |
| **PWR098** | Retry test FAIL rồi PASS | Đánh flaky, giữ attempt history |
| **PWR099** | MWh giảm 2% trong noise lớn | Không tuyên bố cải thiện đã được chứng minh |
| **PWR100** | Energy/latency/reliability/privacy đồng đạt trên required devices | Gate PASS có evidence |

### 36.6. Trạng thái và evidence cho một ca

~~~text
Case ID: PWRxxx
Requirement: useful operation + battery/latency constraint
Platform, device/model, OS/build:
App/worker build SHA, test runner version:
Foreground/background and screen state:
Charging, SOC, temperature/thermal mode:
Network, permission, battery saver/Low Power Mode:
Fixture, report R-104 and operation P-104:
Idle baseline energy:
Observed energy metric and its unit:
CPU time and elapsed time:
Network requests/bytes/retry bytes:
Job/wakelock/wakeup evidence:
UI status and canonical backend outcome:
Repeat index / ABBA order:
Expected/actual comparison:
Result: PASS / PRODUCT_FAILURE / TEST_FAILURE /
        INFRA_FAILURE / UNSUPPORTED_METRIC /
        INCONCLUSIVE / FLAKY
Artifacts: restricted CPU/power trace, JUnit/XCTest, OS logs:
Owner and next action:
~~~

**Quy tắc:** Nếu OS chưa dispatch worker thì test CPU/energy của Worker không đạt precondition; nếu rail không được hardware expose, không ghi “0 mWh”; nếu backend chưa xác nhận thì không có completed business operation cho phép tính mWh/confirmed operation.

## 37. Bài tập thực hành — đo CPU, pin và tác vụ nền của FieldReports

### 37.1. Đề bài

An (**tài khoản A**, **tenant X**) dùng FieldReports tạo báo cáo **R-104** và ba ảnh synthetic tổng **12 MiB**, bấm Lưu rồi đồng bộ qua logical operation **P-104**. Bình (**B/Y**) không có quyền xem hoặc gửi dữ liệu A/X.

Phương án **V1** kiểm outbox mỗi 15 giây khi app được chạy, gửi **24 HTTP requests** và retry nhanh khi có lỗi. Phương án **V2** có durable outbox, event-driven scheduling, batch hợp lệ còn **4 requests**, bounded concurrency và exponential backoff. Không được hy sinh độ tin cậy hoặc báo SYNCED trước canonical backend acknowledgement.

Giả định tất cả lần đo trên **cùng physical device/OS**, cùng brightness/network/thermal/screen state:

| Dữ kiện | Giá trị |
| --- | --- |
| Idle 10 phút | 145 mWh, toàn thiết bị |
| 10 phút có V1 | 190 mWh, toàn thiết bị |
| 10 phút có V2 | 173 mWh, toàn thiết bị |
| CPU time/confirmed report V1 → V2 | 24 → 17 CPU-s |
| Wall upload time V1 → V2 | 85 → 62 giây |
| HTTP requests V1 → V2 | 24 → 4 |
| Confirmed bytes | 12 MiB, cả hai |
| Expected timer interval | 15 giây trong 15 phút, nếu OS cho phép |
| Power segment | 350 mW trong 600 giây |
| Energy counter | 21.600.000 µW·s |
| Pin danh định | 4.500 mAh × 3.85 V |

Sáu cặp phép đo incremental energy (mWh):

~~~text
Pair:    1   2   3   4   5   6
V1:     45  42  48  44  47  43
V2:     28  29  30  27  31  28
~~~

Đây là **số liệu giả định**, chưa có bản trace thực và chưa có kết quả đo thật trong lần soạn tài liệu.

### 37.2. Một thiết kế test sai

~~~text
Run V1 while screen on and charging.
Run V2 with screen off and not charging.
Open CPU gauge: V1 60%, V2 20% -> V2 saves 40% battery.
Sleep 10 seconds after posting R-104, declare job success.
If backend response is lost, retry with new operation ID.
When user B logs in, worker can use B's token for A's report.
Power rail unavailable -> record 0 mWh.
Six observations are proof that battery savings apply to all phones.
~~~

### 37.3. Nhiệm vụ

1. Chỉ ra ít nhất **12 sai lầm** của thiết kế test trên, nêu phương án thay thế.
2. Định nghĩa CPU time, wall time, CPU utilization, power và energy.
3. Giải thích vì sao tổng CPU time có thể lớn hơn wall time khi đa lõi.
4. Tính Joules và mWh cho 350 mW trong 600 giây.
5. Đổi 21.600.000 µW·s sang mWh.
6. Tính Wh danh định của pin 4.500 mAh và 3.85 V; giải thích vì sao không tương đương battery percentage chính xác.
7. Tính incremental energy V1 và V2 từ idle baseline.
8. Tính tỷ lệ giảm incremental energy và tỷ lệ giảm **total device energy**, giải thích mẫu số khác nhau.
9. Tính giảm CPU time 24→17 và wall time 85→62.
10. Tính số cơ hội chạy timer 15 giây trong 15 phút; giải thích Doze/iOS suspension làm actual count khác.
11. Tính median V1, median V2 và median của sáu paired differences.
12. Phân biệt **chênh hai medians** với **median paired difference**.
13. Thiết kế thử nghiệm ABBA/BAAB có cooldown, warm-up và đủ repetitions.
14. Định nghĩa thermal/network/charging/brightness/OS/model baseline cố định.
15. Viết Kotlin helper đo process/thread CPU time và SystemClock elapsed time của khối synchronous.
16. Thiết kế Android Perfetto timeline cho PreparePayload, LocalCommit, Transfer và Reconcile.
17. Chọn Android Power Profiler/ODPM, Macrobenchmark PowerMetric, Batterystats và Background Task Inspector theo hardware support.
18. Soạn ADB runbook **chỉ cho test device** để xem jobs/batterystats, không xóa dữ liệu ngoài phạm vi.
19. Thiết kế WorkManager constraints cho background work có thể trì hoãn; chỉ ra khi không dùng UNMETERED.
20. Viết XCTest performance test dùng XCTCPUMetric và XCTClockMetric cho encoder synthetic.
21. Thiết kế Instruments Power Profiler iOS 26+ run; giải thích caveat device đang sạc.
22. Dùng OSLog signposts và ProcessInfo thermal/Low Power Mode để phân vùng trace.
23. Giả lập backend commit P-104 nhưng mất ACK; kiểm REMOTE_UNKNOWN và cùng operation ID khi retry.
24. Test A logout rồi B login trong lúc P-104 đang chờ; kiểm worker không dùng token B và UI không lộ R-104.
25. Chọn ít nhất **50 ca PWR001–PWR100**, lập bảng PASS/FAIL/INCONCLUSIVE và đề xuất release gates.

### 37.4. Mẫu báo cáo bài làm

~~~text
A. Baseline and conditions
   Device/model, OS/build, app SHA, charging/thermal/network
   Workload: A/X, R-104, P-104, 3 synthetic images 12 MiB

B. Measurement plan
   Android CPU/System Trace/ODPM/WorkManager
   iOS Time/Power Profiler, XCTest/OSLog, MetricKit
   Idle baseline, paired ABBA runs, sample count, units

C. Calculation and uncertainty
   CPU-s vs wall s, W/J/mWh, median, paired differences
   Device energy vs incremental energy
   Sample dispersion and limits of inference

D. Correctness and privacy
   Durable local commit/outbox, correct ACK state
   Stable P-104, no A/X → B/Y leak
   Synthetic data, sanitized performance artifacts

E. Test evidence
   Case PWRxxx, actual result, preconditions, trace references

F. Release verdict
   PASS / BLOCK / INVALID_EXPERIMENT / INCONCLUSIVE
~~~

### 37.5. Gợi ý tự đối chiếu sau khi làm

- \(0.35\,W\times600\,s=210\,J=58.33\,mWh\) (làm tròn).
- \(21{,}600{,}000\,\mu W\cdot s / 3{,}600{,}000=6\,mWh\).
- Pin danh định: \(4.5\,Ah\times3.85\,V=17.325\,Wh\); không suy battery% chính xác khi health/SOC/nhiệt thay đổi.
- Incremental V1: \(190-145=45\) mWh. Incremental V2: \(173-145=28\) mWh.
- Giảm incremental: \(17/45\approx37.78\%\). Giảm total: \(17/190\approx8.95\%\); **mẫu số khác nhau**.
- CPU time giảm \(7/24\approx29.17\%\); wall time giảm \(23/85\approx27.06\%\).
- 15 phút = 900 giây; chia cho 15 = **60 cơ hội**, không phải 60 wakes được bảo đảm.
- Median V1: **44.5 mWh**; median V2: **28.5 mWh**.
- Các paired deltas là 17, 13, 18, 17, 16, 15 mWh; median paired delta = **16.5 mWh**.
- Chênh hai medians bằng **16 mWh**, không được gọi là median paired delta.
- Tỷ lệ từ hai medians bằng \(16/44.5\approx35.96\%\); sáu pairs chưa đủ kết luận trên toàn bộ thiết bị.
- ODPM/PowerMetric dùng device-level values; iOS Power Profiler yêu cầu iOS/iPadOS 26+ và bị ảnh hưởng bởi charging; CPU test không tự đo điện.
- WorkManager/BGTaskScheduler không chạy đúng chu kỳ tuỳ ý. R-104 phải được lưu bền, P-104 không đổi qua retry, A/X không được lẫn B/Y.

## 38. Checklist trước khi nghiệm thu tối ưu CPU/pin

### 38.1. Đơn vị và phương pháp

- [ ] Công suất và năng lượng được phân biệt: W/mW, J, Wh/mWh.
- [ ] CPU time và elapsed/wall time được trình bày tách biệt.
- [ ] CPU utilization có ghi mẫu số, số cores và profiler/tool version.
- [ ] Có **idle baseline** trong cùng screen/network conditions.
- [ ] Đo **mWh/confirmed operation** hoặc per-workload với outcome tương đương.
- [ ] Không dùng battery percentage một lần làm tiêu chí thắng/thua.
- [ ] Đo post-operation observation window khi cần kiểm network radio tail.
- [ ] Giữ constant image count, payload bytes, fixture, backend response.
- [ ] Có cold/warm cache policy được khai báo.
- [ ] Có paired measurements và thứ tự chạy xen kẽ, tránh thermal drift.
- [ ] Ghi số mẫu, outliers, dispersion và nguyên nhân invalid runs.
- [ ] Không tuyên bố p95 đáng tin từ 6 samples.
- [ ] Báo total energy và incremental energy với mẫu số rõ.
- [ ] Có kiểm uncertainty/noise trước khi tuyên bố savings.
- [ ] Không dùng CPU% để tự suy tỷ lệ pin.

### 38.2. Thiết bị và môi trường

- [ ] Ghi app/test binary SHA, OS build, device model/OEM/hardware.
- [ ] Phân biệt physical device và emulator/simulator.
- [ ] Ghi charging status, SOC, brightness, screen state.
- [ ] Ghi thermal/Low Power Mode/Battery Saver state.
- [ ] Wi‑Fi/cellular signal và test network profile là tương đương.
- [ ] Không chạy V1 lúc mát và V2 lúc nóng rồi gộp kết quả.
- [ ] Không so absolute power impact scores giữa các iPhone khác model.
- [ ] Pixel ODPM hardware availability được xác minh.
- [ ] Android Macrobenchmark PowerMetric được đánh dấu experimental.
- [ ] Device không có power rail thì UNSUPPORTED, không phải 0 mWh.
- [ ] iOS Power Profiler chỉ dùng trên iOS/iPadOS 26+ hỗ trợ.
- [ ] Đang sạc trong Power Profiler không bị hiểu “overall usage=0 thật”.
- [ ] Có method thích hợp cho older iOS khi Power Profiler mới không có.
- [ ] Có device RAM thấp/OEM representative để kiểm performance ngoài flagship.
- [ ] Các tests camera/GPS/BLE chuyên sâu dùng hardware/field môi trường phù hợp.

### 38.3. Android CPU/background diagnostics

- [ ] Có CPU Profiler/System Trace/Perfetto với phase markers.
- [ ] Đọc main thread, worker threads và synchronous vs waiting durations.
- [ ] Không giữ Trace synchronous section qua coroutine suspension.
- [ ] Process/thread CPU time đo đúng API và đơn vị.
- [ ] Có power rails/network/CPU correlation nhưng không giả rail thuộc riêng app.
- [ ] Batterystats reset chỉ trên test device với quyền phù hợp.
- [ ] Battery Historian không còn actively maintained đã được ghi chú.
- [ ] Background Task Inspector/JobScheduler chỉ rõ ENQUEUED/RUNNING/STOP.
- [ ] Job constraints/app standby/Doze không bị hiểu nhầm CPU bug.
- [ ] WorkInfo stopReason được đọc khi dependency hỗ trợ.
- [ ] Wake locks/library-owned wakeups được truy nguyên bằng logs/traces.
- [ ] Không dùng timer polling khi background process bị OS suspend.
- [ ] Unique work/idempotency không tạo trùng P-104.
- [ ] Worker Result.success không tự map sang server canonical ACK.
- [ ] Không giữ CPU/GPS/camera hoạt động khi không có business need.

### 38.4. iOS CPU/energy/background diagnostics

- [ ] Time Profiler có symbols/dSYM đúng binary.
- [ ] XCTest CPU và Clock metrics dùng đúng measured target.
- [ ] OSLog signposts có interval pairs và không lộ dữ liệu nhạy cảm.
- [ ] Power Profiler app vs All Processes được chọn theo câu hỏi đo.
- [ ] Power Profiler on-device/wireless recording không bị cable/charging gây sai.
- [ ] MetricKit cumulative trends không tự suy ra mWh từng operation.
- [ ] iOS 27+ MetricKit APIs được availability gated khi target cũ.
- [ ] Thermal/Low Power Mode được quan sát theo từng run.
- [ ] BGAppRefreshTask/BGProcessingTask không có cron SLA tự đặt.
- [ ] BGContinuedProcessingTask iOS26+ chỉ dùng khi user intent/capability phù hợp.
- [ ] URLSession background transfer được đo cả network/OS-owned cost.
- [ ] User force quit khác system termination và được kiểm theo use case.
- [ ] File-backed staging/cancellation/restart không làm mất local draft.

### 38.5. Năng lượng, dữ liệu và release gates

- [ ] Batching không mất khả năng retry/chunk upload.
- [ ] Giảm requests được đánh giá cùng bytes retransmitted và server effects.
- [ ] Giới hạn concurrency không làm p95 latency vượt yêu cầu.
- [ ] Backoff/jitter tránh busy looping và retry storms.
- [ ] Network constraints đúng user consent/độ khẩn cấp.
- [ ] Khi offline/battery-low, outbox vẫn durable và trạng thái UI trung thực.
- [ ] Local Saved chỉ sau durable commit, không sau nút click.
- [ ] P-104 giữ stable logical ID qua process death và retry.
- [ ] Timeout ACK -> REMOTE_UNKNOWN, phải reconcile canonical result.
- [ ] A/X operation không bị chạy với B/Y token sau account switch.
- [ ] Không leak ảnh, report description, GPS hoặc tokens trong traces/logs.
- [ ] Performance artifacts có access control, encryption và retention.
- [ ] Release gate đặt **security/data loss/false SYNCED** trên energy improvements.
- [ ] Có regression cases từ PWR001–PWR100 trên required devices.
- [ ] Test không tạo được OS background dispatch thì INCONCLUSIVE/PENDING.
- [ ] Build mới không tự nhận pass nếu provider thiếu metric hỗ trợ.
- [ ] Có owner cho energy regression, triage plan và rollback policy.
- [ ] Chưa chạy code/benchmark thật thì không ghi đã tối ưu thực tế.
- [ ] QA học thuật STEP 6 được làm ở bước riêng theo quy trình Prime.

## 39. Tài liệu tham khảo chính thức

Các profiler, API, metrics và eligibility thay đổi theo SDK/OS/thiết bị. Kiểm tra tài liệu chính thức và version đã cài trước khi triển khai, đặc biệt các công cụ **experimental**, API iOS 26/27, hệ thống giới hạn tác vụ nền và điều kiện power rails. Code và số liệu FieldReports trong bài là **minh họa**, chưa được biên dịch hoặc đo thật trong bước viết tài liệu này.

### 39.1. Android CPU, pin, profiling và WorkManager

1. [Android — Power Profiler](https://developer.android.com/studio/profile/power-profiler).
2. [Android — Record a system trace](https://developer.android.com/studio/profile/cpu-profiler).
3. [Android — Macrobenchmark metrics và PowerMetric](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics).
4. [Android — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).
5. [Android — Profile battery usage with Batterystats](https://developer.android.com/topic/performance/power/setup-battery-historian).
6. [Android — Analyze power use with Battery Historian](https://developer.android.com/topic/performance/power/battery-historian).
7. [Android — Debug wake locks locally](https://developer.android.com/develop/background-work/background-tasks/awake/wakelock/debug-locally).
8. [Android — Identify wake locks from APIs/libraries](https://developer.android.com/develop/background-work/background-tasks/awake/wakelock/identify-wls).
9. [Android — Debug WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/debug).
10. [Android — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
11. [Android — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work).
12. [Android — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
13. [Android — Test persistent background work](https://developer.android.com/develop/background-work/background-tasks/testing/persistent).
14. [Android — Foreground services](https://developer.android.com/develop/background-work/services/fgs).
15. [Android — Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby).
16. [Android API — PowerManager](https://developer.android.com/reference/android/os/PowerManager).
17. [Android API — BatteryManager](https://developer.android.com/reference/android/os/BatteryManager).
18. [Android API — Trace](https://developer.android.com/reference/android/os/Trace).
19. [Android API — Debug](https://developer.android.com/reference/android/os/Debug).
20. [Android API — Process](https://developer.android.com/reference/android/os/Process).
21. [Android API — SystemClock](https://developer.android.com/reference/android/os/SystemClock).
22. [Android — JankStats](https://developer.android.com/topic/libraries/architecture/jankstats).
23. [Android — Memory Profiler](https://developer.android.com/studio/profile/memory-profiler).
24. [Android — Power and battery performance](https://developer.android.com/topic/performance/power).
25. [Android — Android Debug Bridge](https://developer.android.com/tools/adb).
26. [Android — Android vitals](https://developer.android.com/topic/performance/vitals).
27. [Android API — WorkInfo](https://developer.android.com/reference/androidx/work/WorkInfo).
28. [Android — Network Profiler](https://developer.android.com/studio/profile/network-profiler).
29. [Android — Monitoring device state](https://developer.android.com/training/monitoring-device-state).
30. [Android — Runtime permissions](https://developer.android.com/training/permissions/requesting).

### 39.2. Apple/Xcode CPU, energy, MetricKit và background tasks

31. [Apple — Measuring power use with Power Profiler](https://developer.apple.com/documentation/xcode/measuring-your-app-s-power-use-with-power-profiler).
32. [Apple — Analyzing your app's battery use](https://developer.apple.com/documentation/xcode/analyzing-your-app-s-battery-use).
33. [Apple — Addressing CPU bottlenecks](https://developer.apple.com/documentation/xcode/addressing-cpu-bottlenecks).
34. [Apple — Performance and metrics](https://developer.apple.com/documentation/xcode/performance-and-metrics).
35. [Apple — XCTCPUMetric](https://developer.apple.com/documentation/xctest/xctcpumetric).
36. [Apple — XCTest Performance Tests](https://developer.apple.com/documentation/xctest/performance-tests).
37. [Apple — XCTClockMetric](https://developer.apple.com/documentation/xctest/xctclockmetric).
38. [Apple — OSSignposter](https://developer.apple.com/documentation/os/ossignposter).
39. [Apple — Recording Performance Data](https://developer.apple.com/documentation/os/recording-performance-data).
40. [Apple — MetricKit](https://developer.apple.com/documentation/metrickit).
41. [Apple — MXCPUMetric (deprecated)](https://developer.apple.com/documentation/metrickit/mxcpumetric).
42. [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
43. [Apple — BGAppRefreshTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgapprefreshtaskrequest).
44. [Apple — BGProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtaskrequest).
45. [Apple — BGContinuedProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgcontinuedprocessingtaskrequest).
46. [Apple — URLSessionConfiguration.background(withIdentifier:)](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)).
47. [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
48. [Apple — Energy Efficiency Guide: Measure with Instruments](https://developer.apple.com/library/archive/documentation/Performance/Conceptual/EnergyGuide-iOS/MonitorEnergyWithInstruments.html).
49. [Apple — ProcessInfo thermalState](https://developer.apple.com/documentation/foundation/processinfo/thermalstate).
50. [Apple — ProcessInfo isLowPowerModeEnabled](https://developer.apple.com/documentation/foundation/processinfo/islowpowermodeenabled).
51. [Apple — Logging](https://developer.apple.com/documentation/os/logging).
52. [Apple — Improving your app's performance](https://developer.apple.com/documentation/xcode/improving-your-app-s-performance).

### 39.3. Độ tin cậy, quyền riêng tư và mạng

53. [OWASP MASVS — Platform Interaction](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).
54. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
55. [OWASP MASVS — Network Communication](https://mas.owasp.org/MASVS/05-MASVS-NETWORK/).
56. [OWASP MASTG — Mobile Application Security Testing](https://mas.owasp.org/MASTG/).
57. [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
58. [SQLite — Atomic Commit](https://www.sqlite.org/atomiccommit.html).
59. [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html).
60. [JUnit 4 — Test framework](https://junit.org/junit4/).

## 40. Mười hai bất biến và kết luận

**I01 — CPU không phải energy.** CPU%, CPU-seconds, watt, joule, mWh và battery percentage là những đại lượng khác nhau; phải ghi đúng đơn vị.

**I02 — Chuẩn hóa theo công việc hữu ích.** So mWh/confirmed report hoặc cùng business outcome, không chỉ mWh/HTTP request hay số jobs đã enqueue.

**I03 — Power rails không riêng một ứng dụng.** Android ODPM/PowerMetric phản ánh các phần của thiết bị; trace markers giúp tương quan nhưng không tự biến tổng rail thành app-only energy.

**I04 — Điều kiện hardware/OS là bắt buộc.** Pixel ODPM, PowerMetric experimental và Apple Power Profiler iOS26+ có giới hạn; thiếu metric không có nghĩa dùng 0 điện.

**I05 — Kiểm biến gây nhiễu.** Thermal, screen brightness, charging, Wi-Fi/cellular, device/OS, cache và profile state phải tương đương giữa V1/V2.

**I06 — CPU time khác waiting time.** Worker có thể dùng ít CPU nhưng chờ network/OS schedule rất lâu; phải đo wall latency và user outcome.

**I07 — OS background tasks có chính sách riêng.** WorkManager/BGTaskScheduler không là cron chính xác; background URLSession có thể tiêu network energy khi app CPU gần 0.

**I08 — Batching phải bảo toàn reliability.** Gộp requests, bounded concurrency, retry/backoff không được làm mất resumability, durable outbox hoặc tạo trùng P-104.

**I09 — Owner isolation không được hy sinh.** Worker A/X không được dùng token B/Y hoặc đưa báo cáo/ảnh của A vào UI của B.

**I10 — Chỉ báo thành công khi có bằng chứng.** Local Saved sau local commit; Server Confirmed sau canonical ACK/reconciliation; timeout không được báo SYNCED giả.

**I11 — Số liệu cần uncertainty.** Một lần đo, n=6, battery% screenshot và p95 từ mẫu nhỏ không đủ chứng minh hiệu quả trên mọi thiết bị.

**I12 — Quyết định phát hành dựa trên nhiều lớp bằng chứng.** Energy, CPU, latency, background completion, crash/ANR, permissions, security và data integrity cùng quyết định; tối ưu tiết kiệm điện nhưng phá chức năng phải bị loại.

**Kết luận:** Đo CPU, pin và tác động của tác vụ nền là một **thí nghiệm hệ thống**. Cần xác định khối xử lý đang dùng CPU hay chờ, cấu phần thiết bị nào đang tiêu năng lượng, hệ thống có thực sự cho phép chạy công việc nền hay không, và operation nào **đã hoàn tất đúng nghiệp vụ**. Android System Trace/ODPM/Power Profiler/WorkManager Inspector và iOS Instruments/Power Profiler/XCTest/MetricKit là những công cụ bổ sung, không phải các đồng hồ đo có thể hoán đổi.

Với FieldReports, V2 chỉ đáng triển khai khi R-104 đã lưu bền vẫn còn an toàn, P-104 không bị nhân đôi, backend thật sự xác nhận kết quả, và B/Y không thể thấy dữ liệu A/X; đồng thời paired measurements trên thiết bị hợp lệ cho thấy thay đổi CPU/năng lượng/độ trễ theo mục tiêu. Khi những điều kiện ấy cùng được chứng minh, tiết kiệm pin mới là một kết quả kỹ thuật đáng tin thay vì một con số đẹp trên dashboard.
