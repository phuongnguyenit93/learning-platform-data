# Theo dõi crash, lỗi không phản hồi và lỗi nghiêm trọng theo phiên bản

Khi ứng dụng khảo sát **FieldNotes** phát hành Android `versionCode=460` và iOS `CFBundleVersion=460`, hai đội đều thấy một dòng “crash rate 1,5%”. Con số trông giống nhau nhưng có thể nói về **tỷ lệ người dùng Android gặp crash khi app đang được dùng**, **số lần crash trên tổng phiên do SDK ghi**, hoặc **số sự kiện crash được Apple ghi nhận theo thiết bị**. Ba cách đo đó khác mẫu số, điều kiện thu thập và độ trễ. Nếu lấy sai mẫu số, đội phát hành có thể mở rộng một bản lỗi hoặc dừng cả sản phẩm vì một hiện tượng không đại diện.

Ngược lại, có những lỗi **không sinh crash** nhưng nghiêm trọng hơn nhiều: ghi chú offline của tài khoản A bị ghi vào cơ sở dữ liệu của tài khoản B; một ảnh chụp được đẩy đến sai tenant; hoặc giao diện hiển thị “Đã đồng bộ” dù server chưa nhận thao tác. Vì vậy giám sát sau phát hành phải nhìn **crash, ANR/hang, lỗi nghiệp vụ có tác động lớn, dữ liệu đã được lưu bền và phạm vi theo bản phát hành** cùng lúc.

Bài **“Theo dõi crash, lỗi không phản hồi và lỗi nghiêm trọng theo phiên bản”** thuộc chương **Giám sát sau phát hành**, dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử, phát hành ứng dụng Android/iOS, làm việc với SDK gốc, lifecycle, quyền OS, lưu trữ ngoại tuyến và tác vụ nền, và biết khi nào phương án đa nền tảng là phù hợp. Bài này tập trung vào **đo lường, suy luận, ưu tiên, cảnh báo và xác nhận sửa lỗi sau khi app đã tới người dùng**.

Toàn bộ **FieldNotes**, `FN-MON-460`, `FN-204`, `A-01`, `B-02`, `OP-460`, Android versions `459/460/461`, iOS builds `459/460/461`, cohort sizes, incident timestamps, SLO/gates tự đặt và dữ liệu thống kê trong các bài tính là **fixture sư phạm**; không mô tả app, người hoặc dashboard thật. `SPECIAL_NOTE` được cung cấp rỗng; không có `PRACTICE_CONTEXT`. Các nhánh tình huống độc lập và được reset về fixture chung, trừ khi đề nói khác.

> **Nguyên tắc:** Một chỉ số phải đi cùng **tên provider, định nghĩa tử số, định nghĩa mẫu số, time window, app identity, version/build, nền tảng/OS, cohort và thời điểm dữ liệu được cập nhật**. Không tự suy một metric từ Android tương đương metric cùng tên của Firebase hoặc Apple. **Rò dữ liệu, mất dữ liệu và vi phạm quyền** là hard blockers dù crash rate bằng 0%.

Các chính sách và API dưới đây được đối chiếu theo tài liệu chính thức vào **15/12/2026**. Thresholds Google Play, SDK và API Apple có thể thay đổi. Các ví dụ mã chưa được build/chạy; khi dùng thực tế cần review versions, consent, quyền dữ liệu và tính tương thích từng target.

## 1. Mục tiêu học tập

Sau bài, học viên có thể:

1. Giải thích crash fatal, nonfatal handled error, Android ANR, iOS hang/watchdog/jetsam và lỗi nghiệp vụ nghiêm trọng.
2. Xác định release identity từ package/bundle ID, versionCode/build number, channel, signing/dSYM/R8 mapping, server deployment và feature flags.
3. Phân biệt **events, sessions, active users/devices, daily active users, crash-free users/sessions** và tính tỉ lệ theo đúng provider.
4. Hiểu **Android vitals** user-perceived crash/ANR rates, các ngưỡng overall/per-device model và giới hạn dữ liệu.
5. Dùng **Crashlytics** (nếu tích hợp) đúng cách: fatal vs nonfatal, crash-free users/sessions, ANR Android 11+, custom keys, consent và symbolication.
6. Đọc **App Store Connect Analytics, Xcode Organizer**, crash reports, hang diagnostics, dSYM và MetricKit trên iOS.
7. Biết MetricKit iOS 27 có API `MetricManager` mới, trong khi nhóm `MXMetricManager`/`MX*Payload` cũ bị deprecated nhưng vẫn liên quan legacy OS.
8. Thiết kế giám sát kết hợp OS/store crash, SDK telemetry và backend business correctness mà không xâm phạm quyền riêng tư.
9. Lập SLI, SLO và release gates nội bộ với thời gian cửa sổ, baseline, samples nhỏ và dữ liệu đến trễ.
10. Nhóm issue theo fingerprint/root cause nhưng vẫn phân biệt các versions, OS, ABI, thiết bị, account cohorts và mạng.
11. Tính crash rate, ANR rate, crash-free, phần trăm thay đổi và mức ảnh hưởng với công thức kiểm tra được.
12. Triage crash startup, release-only obfuscation, main-thread blocking, iOS watchdog, OOM/jetsam và mất ACK trong offline sync.
13. Xử lý rollout khi số liệu xấu: hold/halt staged, pause phased, backend kill switch và phát fix-forward có test migration.
14. Mô tả cách giữ **outbox, attachments, versioned DB** khi bản đã cài bị lỗi; không coi gỡ app là phương án mặc định.
15. Biết ghi alert/incident với đủ provenance, bằng chứng đã ẩn danh, owner, severity và tiêu chí đóng sự cố.
16. Thiết kế ma trận hồi quy Android/iOS, phân biệt PASS/FAIL/NOT_RUN và xác minh tính hiệu quả sau hotfix.
17. Giải các tình huống FieldNotes, 26 bài tập A–Z và áp checklist/runbook vào quy trình phát hành thực tế.

## 2. Trước khi đọc bảng số liệu: bốn lớp tín hiệu

| Tầng | Nguồn phổ biến | Quan sát được | Không khẳng định được |
| --- | --- | --- | --- |
| **OS/store** | Android vitals, Xcode Organizer, App Store Connect, MetricKit | Crash, ANR/hang, OS/process diagnostics; theo version/device trong phạm vi dữ liệu | Trạng thái commit/ACK backend, mọi sự kiện khi user không cho chia sẻ |
| **Crash SDK** | Firebase Crashlytics hoặc công cụ đã chọn | Fatal/nonfatal issues, crash-free users/sessions, metadata có kiểm soát | Tương đương chính xác với Android vitals/Apple analytics |
| **App business** | Domain event/state transitions, local DB invariants | Draft lưu được chưa, outbox pending, account scope, UX error | Server đã nhận nếu chưa verify ACK |
| **Backend/operations** | Request/response aggregates, auth/audit, idempotency, deploy logs | Số mutation lỗi, ACK, 401/403/409/429/5xx, owner checks | Mọi crash/ANR trên thiết bị hoặc mất dữ liệu chưa upload |

**Quan trọng:** không có SDK đơn lẻ nào “thấy hết” sự cố mobile. Crash report có thể không tới server nếu thiết bị offline, app bị OS kill, user chưa consent, app không khởi động lại hoặc báo cáo bị sampling/delay. Với lỗi nghiêm trọng, cần **nhiều tín hiệu độc lập** chứ không đợi một biểu đồ duy nhất.

### 2.1. Luồng giám sát từ thiết bị tới quyết định phát hành

~~~mermaid
flowchart TD
    DEV["Android/iOS installed builds"] --> OS["OS/store crash & hang diagnostics"]
    DEV --> SDK["Consented crash SDK + safe metadata"]
    DEV --> DOM["Local durable state + domain status"]
    DOM --> API["Backend auth, idempotency, ACK & audit"]
    OS --> NORMAL["Normalized release-aware telemetry"]
    SDK --> NORMAL
    API --> NORMAL
    NORMAL --> TRIAGE{"Severity and sample quality?"}
    TRIAGE -->|"Critical data/privacy"| INCIDENT["Immediate containment + incident response"]
    TRIAGE -->|"Stability regression"| HOLD["Pause rollout + diagnose"]
    TRIAGE -->|"Within gates"| OBS["Keep monitored; verify confidence"]
    INCIDENT --> FIX["Fix-forward + migration/contract tests"]
    HOLD --> FIX
    FIX --> RELEASE["Reviewed controlled rollout"]
    RELEASE --> NORMAL
~~~

Sơ đồ chỉ mô tả kiến trúc quan sát, **không** tự triển khai backend/SDK, không thực hiện lệnh publish/halt. Nếu app phải hoạt động offline hoặc người dùng từ chối telemetry, data-safety rules và on-device error UX vẫn có hiệu lực.

## 3. Phân biệt crash, ANR, hang, kill và lỗi không fatal

| Hiện tượng | Mô tả kỹ thuật | Hành vi người dùng | Cách đo điển hình |
| --- | --- | --- | --- |
| **Android Java/Kotlin crash** | Unhandled `Throwable` khiến process/thread chết theo runtime | App đóng/bật lại hoặc chức năng dừng | Android vitals, Crashlytics, tombstone/logcat |
| **Android native crash** | Unhandled native signal như `SIGSEGV`/`SIGABRT` | App đột ngột thoát | OS/native symbols, Crashlytics NDK nếu có |
| **Android ANR** | App không đáp ứng trong loại timeout Android xác định; có thể main thread đang block | UI “đơ”, hệ thống có thể báo app không phản hồi | Android vitals ANR traces, `ApplicationExitInfo` ở OS hỗ trợ, Perfetto |
| **iOS crash** | Unhandled exception/signal hoặc runtime termination thuộc crash diagnostics | App thoát bất ngờ | Xcode Organizer, `.ips`, Crashlytics nếu tích hợp |
| **iOS hang** | Main thread quá bận để đáp ứng thao tác | Cuộn/chạm phản hồi chậm, chưa chắc thoát app | Xcode Organizer Hangs, MetricKit |
| **iOS watchdog termination** | OS kết thúc app do vi phạm thời gian responsiveness/lifecycle | App đóng, có thể không được Crash organizer nhóm như crash thông thường | Device logs, OS diagnostics; phải xem loại termination |
| **iOS jetsam** | OS chấm dứt process vì memory pressure | App bị đóng/khi mở lại bị khởi chạy mới | Jetsam event/device logs, memory profiling |
| **Handled nonfatal** | Exception được xử lý, có thể app vẫn chạy | Toast/retry/error state | App telemetry, Crashlytics `recordException` |
| **Business critical error** | Sai quyền sở hữu, mất draft, duplicate payment, server ACK giả | Có thể app vẫn “êm” nhưng hậu quả lớn | Repository/backend invariants và audit |

Không gọi mọi process exit trên iOS là crash do code: jetsam, watchdog, user force quit, OS background termination và crash có nguyên nhân khác nhau. Android app bị force-stop/killed cũng không tự là ANR. Khi thấy “lỗi không phản hồi”, cần nói rõ **Android ANR, iOS hang hay request API chậm/timeout**.

## 4. Danh tính phiên bản: tại sao “bản 4.6.0” chưa đủ

| Trường | Android | iOS | Vì sao quan trọng |
| --- | --- | --- | --- |
| App identity | `applicationId/package` | Bundle ID/Team | Nhiều flavor/test app có thể dùng cùng tên |
| Public version | `versionName=4.6.0` | `CFBundleShortVersionString=4.6.0` | Người dùng nhìn thấy; có thể trùng qua nhiều builds |
| Build identity | `versionCode=460` | `CFBundleVersion=460` | Lọc lỗi đúng binary trong store/provider |
| Distribution | Play Production/Internal/Closed hoặc side-load | App Store/TestFlight/Ad Hoc | Sample, signing, instrumentation có khác |
| Artifact | AAB/APK splits, upload/app-signing certificate | IPA/.xcarchive, entitlements, dSYM UUID | Reproduce/symbolicate đúng |
| Environment | Prod/staging API, SDK config | Prod/staging API, entitlements | Bug có thể chỉ xuất hiện ở production |
| Backend | API deploy ID/schema rev | API deploy ID/schema rev | App cũ và server mới chạy đồng thời |
| Rollout cohort | 5%, 20%, 100%, flag exposure | Phased update, manual installs, flag exposure | Không lẫn target cohort với đã cài |

Một `release_name` ở CI không bảo đảm app đã được cài: phải có **observed app build + installed version** và provider release status. Android Play App Signing có thể ký delivered APK bằng **app signing key** khác upload key; iOS `.ipa` và Xcode archive có hashes khác. Với crash, giữ đúng **R8 mapping/native symbols/dSYM UUID** để symbolicate.

### 4.1. Release manifest tổng hợp (dữ liệu giả)

~~~yaml
release_id: "FN-MON-460"
source_commit: "<CI-computed-sha>"
android:
  package: "com.example.fieldnotes"
  version_code: 460
  version_name: "4.6.0"
  play_track: "production"
  installed_app_signing_cert: "<Play-public-fingerprint>"
  aab_sha256: "<real-hash-from-trusted-CI>"
  r8_mapping_id: "<immutable-mapping-artifact>"
ios:
  bundle_id: "com.example.fieldnotes"
  marketing_version: "4.6.0"
  build_number: "460"
  channel: "app-store"
  archive_id: "<retained-archive-id>"
  dsym_uuids: ["<actual-binary-uuid>"]
backend_deploy: "api-r46"
feature_flags_version: "flags-460"
telemetry_collection: "consent-dependent"
status: "EXAMPLE_ONLY_NOT_PUBLISHED"
~~~

Không đưa private signing keys, raw user IDs, photo/GPS/note body, refresh tokens hay actual patient/customer records vào manifest/issue. Placeholder phải được thay bằng dữ liệu **được CI/provider kiểm chứng**, không dùng làm bằng chứng thật.

## 5. Mẫu số quan trọng hơn màu đỏ/xanh trên biểu đồ

| Khái niệm | Đơn vị | Một user dùng hai thiết bị? | Một user mở nhiều lần? |
| --- | --- | --- | --- |
| **Crash events** | Số event crash | Có thể nhiều event từ một người | Có thể nhiều crash/event |
| **Affected users** | Người/installation unique theo provider | Tùy SDK và identity model | Thường đếm một lần trong window |
| **Sessions** | Phiên sử dụng theo SDK định nghĩa | Tùy instrumentation | Nhiều sessions |
| **Crash-free sessions** | % sessions không fatal crash | Không phải DAU | Trọng số theo phiên |
| **Crash-free users** | % active installations/users không fatal crash | Một người hai máy có thể đếm hai installations | Một user ít nhất một crash bị tính impacted |
| **Android vitals DAU** | Device-user-day độc lập với session count | Một người hai thiết bị tính hai; hai người một máy tính một | Nhiều sessions cùng máy/ngày vẫn là một |
| **App Store Active Devices** | Số thiết bị có ≥1 session theo Apple definition | Hai thiết bị tính hai | Nhiều sessions cùng máy vẫn một |
| **Apple Crashes** | Số event crash trong dữ liệu Apple thu | Có thể > unique devices | Multiple crashes/device |

Không thể tính “crash rate 2%” có ý nghĩa nếu không biết mẫu số. Công thức luôn có **time window**; tỷ lệ lấy cùng cửa sổ (không chia crash 7 ngày cho active users 1 ngày).

### 5.1. Hai tỷ lệ khác nhau từ cùng số liệu

Giả sử trong 24 giờ có **10.000 installations hoạt động**, **80 installations** gặp ít nhất một fatal crash và **40.000 sessions**, **160 sessions** có fatal crash:

\[
\text{Crash-free users} = (1 - 80/10000)\times100\%=99{,}20\%.
\]

\[
\text{Crash-free sessions} = (1 - 160/40000)\times100\%=99{,}60\%.
\]

Hai kết quả **đều có thể đúng**, nhưng không đo cùng đại lượng. Một người crash nhiều sessions tạo khác biệt. Không lấy `99,60%` để nói “chỉ 0,4% người dùng gặp crash”, và không khẳng định hai mẫu đếm từ cùng provider nếu instrumentation thực tế không cho phép.

## 6. Tư duy so sánh phiên bản: new, old, canary và device cohorts

Khi version `460` tăng crash, so sánh **v459** làm baseline nhưng phải chuẩn hóa:

1. **Cùng platform:** Android vs Android, iOS vs iOS; không dùng Android vitals làm rate của iOS.
2. **Cùng loại metric:** user-perceived crash DAU vs cùng metric; tránh đổi thành Crashlytics sessions.
3. **Cùng time window/timezone:** ví dụ 24h sau activation đối chiếu 24h tương ứng, biết report delay.
4. **Cùng thiết bị/OS/ABI/locale/network classes:** v460 chỉ phát đến máy mới có thể làm aggregate lệch dù per-model ổn (Simpson's paradox).
5. **Cùng backend contract/feature exposure:** v459 + API-r46 khác v460 + API-r45, có thể là server bug.
6. **Cùng risk cohort:** paid vs free, first install vs upgrade, low storage/offline users.
7. **Đủ mẫu và confidence:** 1 crash trên 10 DAU = 10% nhưng chưa chắc lỗi diện rộng; một security leak trên 1 user vẫn block.
8. **Đúng bản thực cài:** Play staged target 5% khác actual installed share; iOS phased auto updates khác manual update.

### 6.1. Sai lầm “bản mới 2% còn bản cũ 1%, nên bản mới tệ gấp đôi”

Đó là giả thuyết đáng kiểm, chưa là causal proof. Nếu bản mới được phát đầu tiên cho máy RAM thấp/OS cũ, version có thể chỉ là **proxy của thiết bị**. Phân nhóm theo device/OS và so per-cohort rates; tái hiện trên exact binary/config/backend, kiểm sampling/consent.

## 7. Lỗi nghiêm trọng không cần crash để được giám sát

| Business SLI | Định nghĩa quan sát | Hậu quả nếu hỏng | Severity gợi ý |
| --- | --- | --- | --- |
| Offline draft durability | Tỷ lệ thao tác local save còn sau restart/process death | Mất note/ảnh của user | Critical |
| Sync ACK correctness | `ACKED` chỉ sau valid server ACK cho đúng operation/owner/revision | Báo đồng bộ giả, mất data | Critical |
| Account isolation | Không có commit/cache/outbox của A dưới scope B | Rò dữ liệu, vi phạm tenant | Critical |
| Purchase/entitlement integrity | Entitlement chỉ cấp từ validated đúng environment | Charge/cấp quyền sai | Critical |
| Photo/location consent | File/location chỉ đọc khi user đã cấp quyền theo OS và nghiệp vụ | Privacy/sensor misuse | Critical |
| Auth failure | 401/403 do token/owner semantics, login failure rate | User không vào app/không sync | High/Critical |
| API error budget | 5xx/429/timeouts theo endpoint, version, retry budget | Tính năng cốt lõi gián đoạn | High |
| Outbox backlog age | Age P95 của pending operation, không tính PAUSED như ACKED | Không nhận kết quả khảo sát | High |
| Background success | Completion theo OS constraints và cửa sổ kỳ vọng **không hứa chạy đúng giờ** | Độ trễ offline sync | Medium/High |
| Fatal crash/ANR/hang | User/device/session rates theo provider | Không thể dùng app | High nếu rộng/critical path |

Một release **crash-free 100%** vẫn có thể ghi note A vào account B hoặc bỏ mất mọi thay đổi khi offline. Vì vậy dashboard ổn định không thay thế **data integrity monitoring** và server authorization.

## 8. Android vitals: crash rate và user-perceived crash rate

Theo [Android Developers — Crashes](https://developer.android.com/google/play/vitals/crash), Android vitals tách:

- **Crash rate:** % daily active users có ít nhất một crash bất kỳ trong ngày.
- **User-perceived crash rate:** % daily active users có ít nhất một crash khi app đang **active use**, tức hiển thị Activity hoặc đang chạy foreground service theo định nghĩa hiện hành.
- **Multiple crash rate:** % daily active users gặp ít nhất hai crashes.

Mỗi “daily active user” ở Android vitals được định nghĩa trên **một thiết bị trong một ngày**; cùng người dùng trên hai thiết bị có thể tính hai, hai người dùng trên một máy tính một. Không thay bằng Firebase installation UUID, auth account ID hay số sessions.

### 8.1. Ngưỡng bad behavior của Google Play

Theo tài liệu Google Play tại thời điểm viết:

| Core vital | Ngưỡng toàn app | Ngưỡng theo **một phone model** | Phạm vi |
| --- | ---: | ---: | --- |
| User-perceived crash rate | **≥ 1,09% DAU** | **≥ 8% DAU** | Ngưỡng bad behavior có thể ảnh hưởng discoverability |
| User-perceived ANR rate | **≥ 0,47% DAU** | **≥ 8% DAU** | Ngưỡng bad behavior có thể ảnh hưởng discoverability |

Google còn có các thresholds riêng cho thiết bị Wear OS; **không** áp ngưỡng phone model 8% cho mọi watch/device form factor. Đây là **bad behavior thresholds của Play**, không phải “ngưỡng cho phép mất dữ liệu” hay release SLO bắt buộc của doanh nghiệp. Đội có thể đặt release gate thấp hơn; một critical security incident buộc xử lý dù chưa chạm bất cứ tỷ lệ nào.

### 8.2. Ví dụ tính DAU đúng

FieldNotes Android `v460` trong một cửa sổ **một ngày** (fixture):

- 12.000 daily active devices/users của v460;
- 180 DAU có ít nhất một user-perceived crash;
- 72 DAU có ít nhất một user-perceived ANR;
- trên một phone model M: 250 DAU, 30 DAU có crash.

\[
\text{Crash}_{460} = 180/12000 \times 100\% = 1{,}50\%.
\]

\[
\text{ANR}_{460} = 72/12000 \times 100\% = 0{,}60\%.
\]

\[
\text{Crash}_{M} = 30/250 \times 100\% = 12{,}0\%.
\]

Với thresholds trên: **cả crash overall 1,50%, ANR overall 0,60% và crash model M 12,0% đều xấu**. Dù người dùng report “chỉ có 2 exceptions” trên crash SDK, vẫn phải xem vì sao Android vitals khác về population, sampling/SDK instrumentation, thời gian thu và định nghĩa.

### 8.3. Mẫu số nhỏ và cảnh báo sai hướng

Một model N có 5 DAU, một người gặp crash → `20%`; đây là tín hiệu để tái hiện, **không** tự suy lỗi ảnh hưởng 20% toàn bộ users của model ngoài mẫu. Cần số DAU, độ tin cậy, trend, reproduction và severity; với data/security breach thì một ca vẫn phải được kiểm nghiêm túc.

## 9. Android vitals: user-perceived ANR khác “mỗi lần chờ mạng”

[Android Developers — ANRs](https://developer.android.com/topic/performance/vitals/anr) mô tả:

- **ANR rate:** % DAU có ít nhất một ANR bất kỳ.
- **User-perceived ANR rate:** % DAU có ít nhất một ANR thuộc loại Google coi là user-perceived; tài liệu hiện hành nêu **`Input dispatching timed out`**.
- **Multiple ANR rate:** % DAU có ít nhất hai ANRs.

Một API request mất 4 giây nhưng UI còn phản hồi có thể là vấn đề UX/performance **không phải ANR theo OS**. Ngược lại, một main-thread database lock dài có thể gây `Input dispatching timed out`. Cần lấy traces/stack, không chỉ đếm warning trong app logs.

### 9.1. Các nguyên nhân Android thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm chứng |
| --- | --- | --- |
| UI treo khi mở 10.000 notes | Room query/file decode trên main thread | Main-thread trace, DB query plan, Perfetto |
| UI không phản hồi khi login | Blocking network/token refresh hoặc lock | Thread stacks, coroutine dispatchers |
| Chọn ảnh treo | Decode ảnh lớn/EXIF/file I/O đồng bộ | Memory/CPU/bitmap traces |
| Nhiều workers cùng đồng bộ | DB transaction contention, locks | WorkManager timing, DB transaction logs |
| Startup spinner quá lâu | SDK init, disk I/O, binder calls | Startup profiles, ANR report |
| Chỉ Android 12/OS cũ gặp | Lifecycle/permission/SDK behavior khác | Segmentation by OS/API |
| Background service kéo dài | Foreground-service policy/CPU pressure | FGS traces + state, OS restrictions |

**Không** kết luận ANR đều do logic trên main thread: có thể do lock, system service, content provider, IPC hoặc framework behavior. **Không** bắt `Throwable` để “ngăn ANR”; đó là vấn đề responsiveness/timing.

### 9.2. OS/SDK coverage khác nhau

Android vitals có phạm vi thu thập của Google Play/Android OS. **Firebase Crashlytics báo ANR trên Android 11+** theo API `getHistoricalProcessExitReasons`; Android vitals có thể hiển thị ANRs trên các phiên bản thiết bị mà bên thứ ba không thu được. Một dashboard “không có ANR” trong Crashlytics trên Android 10 **không chứng minh** Android 10 không treo. Nguồn: [Firebase Crashlytics troubleshooting](https://firebase.google.com/docs/crashlytics/troubleshooting).

## 10. Firebase Crashlytics: fatal, nonfatal, ANR là ba luồng

Nếu dự án chọn Crashlytics:

- **Fatal:** crash không được xử lý, SDK thu báo cáo khi điều kiện cho phép và gửi theo lifecycle/collection policy.
- **Nonfatal:** handled exception được developer ghi có chủ đích bằng `recordException`; không tự kết luận người dùng đã thấy crash.
- **ANR (Android):** luồng chẩn đoán theo OS/API hỗ trợ; không nhất thiết được tính vào biểu đồ `crash-free`.
- **Custom keys/breadcrumbs:** release ID, feature name, operation phase, sync state và OS/device model; phải **redact/allowlist**.
- **Issue grouping:** SDK nhóm lỗi theo signatures/stack, nhưng nhiều nguyên nhân khác nhau có thể chung một frame; một root cause có thể hiện thành nhiều issues.
- **Release velocity alerts:** cảnh báo tăng issue theo build và người dùng; phụ thuộc SDK/config/traffic.
- **Symbolication:** Android Java/Kotlin release có R8/ProGuard mapping, Android NDK dùng native debug symbols; iOS dùng dSYM; mỗi artifact phải khớp.

### 10.1. Crash-free metrics theo định nghĩa Firebase

[Firebase — Understand crash-free metrics](https://firebase.google.com/docs/crashlytics/crash-free-metrics) giải thích:

\[
\text{Crash-free users} =
(1-\frac{\text{unique crash-affected app installations}}
{\text{active app installations}})\times100\%.
\]

\[
\text{Crash-free sessions} =
(1-\frac{\text{sessions with crash}}
{\text{all sessions}})\times100\%.
\]

Ở Firebase, `user` theo metric có thể là **app installation/device instance**, không đồng nhất business auth account; phiên được SDK định nghĩa theo vòng lifecycle, không phải API session. **Crash-free chỉ tính fatal events** theo tài liệu, nên một biểu đồ crash-free **không phản ánh** nonfatals và ANRs. Nếu filter Event type chỉ nonfatal/ANR, crash-free charts có thể trống. Không so trực tiếp với Android vitals user-perceived crash DAU.

### 10.2. Dữ liệu có thể thiếu hoặc thiên lệch

- Người dùng tắt/không cho phép crash collection theo cấu hình/consent.
- SDK version không hỗ trợ đầy đủ sessions/users metadata.
- Báo cáo chỉ upload khi app khởi chạy lại/network sẵn sàng.
- Một lệnh chỉ gửi cached crash reports có thể thiếu session events, khiến crash-free users/sessions khó diễn giải.
- Người dùng force-stop hoặc thiết bị offline lâu làm dữ liệu đến trễ.
- SDK sampling, privacy controls, Google Play sources và app build installation base khác nhau.

Không “bật collection ngầm” để tăng số lượng telemetry mà vi phạm quyền riêng tư, Data safety/Apple privacy manifests hoặc lựa chọn của người dùng.

### 10.3. Phân nhóm issue theo build

Trong Crashlytics, lọc theo **app/platform, app version/build, time window, fatal/nonfatal/ANR, device/OS** và Google Play track nếu SDK/provider có thông tin. Một issue “First seen 4.5.9” nhưng tăng 20 lần trên 4.6.0 có thể là **regression of existing issue**, không phải bug hoàn toàn mới; so event rate affected users chứ không chỉ số lượng events.

## 11. Xcode Organizer, TestFlight và App Store Connect: cách đọc crash iOS

Theo [Apple — Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs):

1. **Xcode Organizer → Crashes** dùng các báo cáo từ App Store/TestFlight và user/device chia sẻ diagnostics; cần lưu đúng Xcode archive/dSYM để symbolicate.
2. **App Store Connect Analytics → Crashes** cho số lượng crashes và breakdown app version/device theo phạm vi Apple thu; có report definitions riêng.
3. **Xcode Organizer → Hangs** xem responsiveness issues/main-thread backtrace và hang-time contribution; không giả hang này là Android ANR.
4. **MetricKit** có on-device performance metrics/diagnostics, giúp kiểm crash/hangs, CPU/memory; delivery là bất đồng bộ.
5. **Device logs** hỗ trợ các dạng termination không nằm trong Crashes organizer: watchdog, jetsam, thermal hoặc code signing scenarios.

Apple cho biết TestFlight testers tự động chia sẻ crash reports cho developer theo TestFlight flow, còn App Store diagnostics chịu sharing settings/telemetry availability. Do đó số crashes trên App Store Connect **không nhất thiết bao quát mọi user** và không nên chia thẳng cho tổng lượt tải rồi gọi đó là user-perceived crash rate.

### 11.1. Không nhầm event count với unique devices

App Store Connect **App Crashes report** chứa các fields như `Crashes` (số sự kiện) và `Unique Devices` (số thiết bị có crash), phân theo app version/device/platform. Báo cáo này bao gồm dữ liệu từ thiết bị người dùng **đồng ý chia sẻ**, có giới hạn riêng tư: Apple nêu report được cung cấp khi sự kiện có tối thiểu **5 users** tương ứng; **daily reports có thể mất tới 5 ngày để đầy đủ**. Không diễn giải “chưa thấy report mới” là “không có lỗi”. Nguồn: [Apple — App Crashes analytics report](https://developer.apple.com/documentation/analytics-reports/app-crashes).

### 11.2. Lọc đúng app version/build khi điều tra iOS

- Bundle ID + Team, marketing version + **build number**; version `4.6.0` có thể chứa build `460` và `461`.
- Channel **App Store vs TestFlight**; TestFlight beta có composition/telemetry khác production.
- iOS release/OS/device model, memory pressure và feature flags.
- Main app vs extension (share extension/widget), dSYM UUID tương ứng, frameworks/Swift Packages.
- **Đúng archive** để xác thực dSYM; không lấy symbols của build 459 gán cho 460.

## 12. iOS: phân biệt hang, watchdog, jetsam với crash code

| Hiện tượng | Bằng chứng nên lấy | Không được kết luận |
| --- | --- | --- |
| Unhandled Swift/Obj-C/native crash | `.ips` report, exception/signal, crashing thread | Mọi app disappearance đều là crash |
| Hang khi main thread bận | Xcode Organizer Hangs, sampled main-thread backtrace | Có Android ANR dialog trên iOS |
| Watchdog termination | OS/device diagnostic với termination reason | Chắc chắn có trong Crashes organizer |
| Jetsam/memory pressure | Jetsam event, memory profiler, footprint changes | Chỉ từ một missing crash issue là OOM |
| User force quit | Lifecycle/restart correlation, OS restrictions | Tự suy SDK bug |
| Background task expiration | BGTaskScheduler expiration state, durable outbox | “Nền không chạy đúng giờ” là hang |
| App extension crash | Extension-specific binary/symbols | Lỗi main app UI |
| Network request timeout | URLSession metrics, backend span/error | Tự là process crash/hang |

Apple hướng dẫn **Xcode Organizer Hangs** phân tích các trường hợp **main thread không đáp ứng khoảng ≥1 giây** bằng sampled backtraces, tùy OS/device và mức chia sẻ diagnostics. Không áp 1 giây thành threshold Android ANR hoặc thành mọi iOS app bị Watchdog kill. Nguồn: [Apple — Analyzing responsiveness issues in your shipping app](https://developer.apple.com/documentation/xcode/analyzing-responsiveness-issues-in-your-shipping-app).

## 13. MetricKit iOS: dữ liệu 24 giờ và thay đổi API trên iOS 27

**MetricKit** ghi metrics/diagnostics về app trong OS, nhưng **không** là hệ thống tự động realtime cho mọi sự cố. Theo [Apple — MetricKit](https://developer.apple.com/documentation/metrickit):

- Metric reports mô tả khoảng **24 giờ trước đó** và thường đến app **tối đa một lần mỗi ngày mỗi nguồn**.
- Các **diagnostic reports** có thể đến ngay khi sẵn sàng ở iOS 15+ (phụ thuộc phiên bản OS/availability).
- Trên **iOS 27+**, Apple giới thiệu **`MetricManager`** mới với async sequences `MetricReport`/`DiagnosticReport`.
- Những API cũ `MXMetricManager`, `MXMetricManagerSubscriber`, `MXMetricPayload`, `MXDiagnosticPayload` và các lớp diagnostic cũ như `MXCrashDiagnostic`/`MXHangDiagnostic` được Apple đánh dấu **deprecated** với hướng chuyển sang API mới.
- Với apps hỗ trợ iOS cũ, cần strategy theo deployment target, feature availability và SDK; không giới thiệu API iOS 27 như chạy sẵn trên iOS 16 mà không có availability checks.

Nguồn: [Apple — iOS 27 release notes](https://developer.apple.com/documentation/ios-ipados-release-notes/ios-ipados-27-release-notes), [Apple — Track performance by app state using MetricKit](https://developer.apple.com/documentation/metrickit/track-performance-by-app-state-using-metrickit).

### 13.1. Mô hình xử lý, không giả mã SDK chạy mọi iOS

~~~text
App startup:
  if MetricManager is available for current SDK/OS:
    subscribe to async MetricReport / DiagnosticReport streams
  else if legacy MetricKit API is supported:
    register long-lived MXMetricManagerSubscriber
  else:
    use Xcode Organizer / app's chosen crash SDK where applicable

On metric/diagnostic:
  filter to own app's version/build and allowed data
  classify crash/hang/CPU/disk-write/app-launch, etc.
  redact before optional transport under user privacy choices
  persist minimal metadata only if product policy permits
  DO NOT treat absence of payload as success
~~~

Đây là **pseudocode kiến trúc**, không là Swift snippet đã biên dịch trên iOS 27. Mỗi API mới cần chọn SDK/Xcode tương thích, compile availability guards và test thật với OS versions được hỗ trợ.

## 14. Apple không có “ngưỡng 1,09%/0,47%” áp cho crash/hang iOS

Ngưỡng `1,09%` crash và `0,47%` ANR là **Google Play bad behavior thresholds dành cho Android vitals**, không phải Apple App Store policy. Đối với iOS, đội nên:

1. Dùng **Apple-native crash/hang reports** để tìm issue root cause và affected device/version.
2. Dùng **crash SDK** (nếu có/được consent) để tính crash-free users/sessions theo provider và version.
3. Kết hợp active devices/sessions nếu time window, sampling và identity thực sự tương thích; không lấy Apple crash events / tổng downloads để đặt nhãn crash-free.
4. Đặt **internal SLO** theo sản phẩm, bảo vệ flows quan trọng và sample quality; ghi nó là tiêu chí nội bộ, không tự gán cho Apple.
5. Theo dõi **critical data/privacy/business** độc lập với crashes/hangs.
6. Chỉ tuyên một bản iOS `461` cải thiện khi symbolicated diagnostics và cohorts/behavior sau fix được quan sát đủ.

Tỉ lệ ổn định cross-platform nên được so **dựa cùng telemetry schema tự quản** hoặc normalized SLI có caveat, không đối chiếu hai con số vendor không cùng định nghĩa.

## 15. SLI, SLO và release gate: đặt chuẩn trước khi nhìn biểu đồ

- **SLI (Service Level Indicator):** giá trị đo, có tử/mẫu, unit, window, version/channel/source. Ví dụ `Android v460 user-perceived crash users / Android v460 DAU` trong ngày.
- **SLO (Service Level Objective):** mục tiêu chất lượng nội bộ, ví dụ crash-free users ≥99,5% trong cohort release-like, đủ số mẫu; **không phải mặc định quy định Apple/Google**.
- **Release gate:** điều kiện để tiếp tục, giữ hoặc dừng rollout. Có thể gồm SLO + security hard blockers + sample confidence + owner signoff.
- **Error budget:** phần sai số được sản phẩm chấp nhận trong một window; không áp dụng để hợp lý hóa cross-account leak/data loss.
- **Alert:** tín hiệu cần người xử lý, có owner/level/dedup/routing; không nên chỉ gửi email vô hạn khi thêm 1 event.

### 15.1. Ví dụ gate cho FieldNotes (giả định nội bộ)

| Gate | Mục tiêu minh họa | Mức action |
| --- | --- | --- |
| Android user-perceived crash | Dưới **0,80%** v460 DAU, kết hợp baseline/cohort | Hold/halt nếu vượt và đủ evidence |
| Android user-perceived ANR | Dưới **0,30%** v460 DAU | Hold/triage nếu vượt |
| iOS crash-free users (Crashlytics nếu có) | ≥**99,5%** active installations in window | Hold/triage nếu thấp hơn |
| iOS hangs | Không có regression nghiêm trọng ở core flows, có traces | Triage theo affected cohort |
| Per-device regression | Không chạm Google Play core bad behavior thresholds | Chặn mở rộng model có lỗi |
| Login/sync correctness | Lỗi critical ≤ mức internal service target | Có thể hold/halt dù crash xanh |
| Account isolation/mất draft | **0 known confirmed incidents** | Security/data incident ngay; không đợi mẫu |
| Sample freshness | Có số DAU/sessions/effective exposure và observation lag | `INCONCLUSIVE` nếu chưa đủ để kết luận |
| Reviewer/store state | Release thực sự available/eligible | Không đánh dấu Published chỉ nhờ CI |

`0,80%`/`0,30%`/`99,5%` là **bài tập policy nội bộ**; không tuyên là ngưỡng Google/Apple. Với release nhỏ, sample không đủ, chọn giữ rollout/hỗ trợ quan sát thay vì khẳng định “PASS”.

### 15.2. Một cửa sổ phải có đồng hồ và quyền sở hữu rõ ràng

Ví dụ KPI record:

~~~yaml
# Synthetic SLI record — values/thresholds are not vendor claims.
metric_id: "android.vitals.user_perceived_crash_rate"
platform: "android"
package: "com.example.fieldnotes"
version_code: "460"
play_track: "production"
window_start_utc: "2026-12-14T00:00:00Z"
window_end_utc: "2026-12-15T00:00:00Z"
provider: "google-play-android-vitals"
numerator_crash_affected_dau: 180
denominator_dau: 12000
calculated_rate_percent: 1.50
bad_behavior_threshold_percent: 1.09
internal_release_gate_percent: 0.80
reported_at_utc: "2026-12-15T06:00:00Z"
collection_notes: "Synthetic; not actual Play Console data"
status: "TRAINING_EXAMPLE_ONLY"
~~~

Dữ liệu đầu vào cùng cửa sổ, cùng identity và cùng unit mới cho phép tính rate. `reported_at` khác `window_end` để biết **độ trễ**. Không giả mọi SDK hoặc Apple sẽ có hai trường DAU như Android vitals.

## 16. Thiết kế telemetry privacy-first: lỗi có thể debug mà không cần PII

Nên thống nhất một tập fields **allowlist** nhỏ:

| Field | Ví dụ | Rủi ro/cách dùng |
| --- | --- | --- |
| `release_build` | `android:460` | Gắn đúng artifact; không chứa customer ID |
| `platform` | `android`/`ios` | Hợp lệ |
| `feature` | `offline_sync`/`note_editor` | Hữu ích, enumerable |
| `error_code` | `SYNC_ACK_INVALID` | Stable semantic code, không raw HTTP body |
| `sync_phase` | `LOCAL_SAVED`/`SENDING` | Không là server ACK |
| `network_class` | `offline`/`metered` | Coarse, tránh logging IP |
| `permission_state` | `denied`/`granted` | Consent metadata theo privacy policy |
| `app_process_state` | `foreground`/`background` | OS lifecycle |
| `device_ram_tier` | `low`/`medium`/`high` | Dạng nhóm nếu cần |
| `backend_contract_rev` | `r46` | Gắn app↔server compatibility |
| `flag_snapshot_id` | `flags-460` | Không ghi secret flag payload |
| `operation_id` | Không gửi raw nếu có thể link cá nhân | Nếu cần chỉ lấy nonreversible scoped correlation trong hệ thống có phép |

**Không ghi** raw GPS, camera file path, ảnh/bodies, email, refresh tokens, authentication headers, payment receipts, App Store transaction IDs, tenant resource IDs hoặc nội dung exception động có thể chứa PII. **Hash một định danh không mặc nhiên ẩn danh**; hash có thể trở thành pseudonymous identifier liên kết user theo thời gian. Cần minimization, legal basis, consent/opt-out/retention/access control.

### 16.1. SDK crash collection là quyết định quyền riêng tư

- Kiểm Firebase/Apple/Play SDK collection policies và trạng thái đồng ý của user khi áp dụng.
- Không tự bật crash SDK trong mọi environment nếu Data safety/App Privacy declarations chưa phản ánh đúng.
- Không cố gửi buffered reports từ user đã từ chối theo policy áp dụng.
- Giới hạn retention/roles của crash logs, production admin và export access.
- Dùng **synthetic examples** khi gửi crash reproduction cho vendor/support.
- Khi logout, xóa/pseudonymize user identity in crash SDK theo policy; nhớ rằng thao tác xóa local user ID không xóa các report đã gửi trước đó.

## 17. Kotlin mẫu: phân loại lỗi nghiệp vụ theo **mã an toàn**

Ví dụ tách **hành vi ứng dụng** khỏi **adapter Crashlytics**. Chỉ phát nonfatal khi exception đã được xử lý; không catch mọi `Throwable` hoặc ép lỗi fatal thành success.

~~~kotlin
package fieldnotes.monitoring

enum class FailureCode {
    SYNC_ACK_INVALID,
    ACCOUNT_OWNER_MISMATCH,
    DRAFT_PERSISTENCE_FAILED,
    NETWORK_RETRYABLE,
    UNKNOWN_FAILURE
}

enum class Severity {
    INFO, WARNING, HIGH, CRITICAL
}

data class SafeFailure(
    val code: FailureCode,
    val severity: Severity,
    val releaseBuild: String,
    val feature: String
)

fun classifyFailure(code: FailureCode): Severity = when (code) {
    FailureCode.ACCOUNT_OWNER_MISMATCH,
    FailureCode.DRAFT_PERSISTENCE_FAILED,
    FailureCode.SYNC_ACK_INVALID -> Severity.CRITICAL
    FailureCode.NETWORK_RETRYABLE -> Severity.WARNING
    FailureCode.UNKNOWN_FAILURE -> Severity.HIGH
}

interface SafeTelemetry {
    fun recordHandledFailure(event: SafeFailure)
}

fun reportHandledFailure(
    code: FailureCode,
    releaseBuild: String,
    feature: String,
    telemetry: SafeTelemetry
) {
    val allowed = setOf("offline_sync", "note_editor", "auth")
    telemetry.recordHandledFailure(
        SafeFailure(
            code = code,
            severity = classifyFailure(code),
            releaseBuild = releaseBuild,
            feature = if (feature in allowed) feature else "unknown"
        )
    )
}
~~~

**Giới hạn:** `classifyFailure` là policy minh họa, không định nghĩa Severity của Play/Apple. Logging an toàn chỉ tốt nếu **adapter tuân privacy consent** và loại bỏ input tùy ý. Mã trên không thay việc server chặn user B ghi note A và không tự gửi crash report khi app đã chết.

### 17.1. Android Crashlytics adapter có kiểm soát (nếu SDK được chọn)

~~~kotlin
// Illustrative adapter for an app with the Firebase Android SDK.
// Requires configured SDK, reviewed consent/data collection and versions.
import com.google.firebase.crashlytics.FirebaseCrashlytics

class CrashlyticsSafeAdapter(
    private val crashlytics: FirebaseCrashlytics,
    private val canCollect: () -> Boolean
) : SafeTelemetry {
    override fun recordHandledFailure(event: SafeFailure) {
        if (!canCollect()) return

        crashlytics.setCustomKey("release_build", event.releaseBuild)
        crashlytics.setCustomKey("feature", event.feature)
        crashlytics.setCustomKey("error_code", event.code.name)
        crashlytics.setCustomKey("severity", event.severity.name)

        // A stable synthetic exception has no PII in its message.
        crashlytics.recordException(
            IllegalStateException("handled-domain-failure")
        )
    }
}
~~~

**Lưu ý kỹ thuật:** `recordException` tạo **nonfatal event**, không fatal crash. Mẫu setCustomKey ở instance có thể giữ keys cho các events sau, nên trong dự án có nhiều phiên/tài khoản, review key lifetime/cross-account contamination và thiết kế per-event keys theo phiên bản SDK phù hợp; không gửi raw user identity. Việc gọi adapter không có nghĩa đã gửi report ngay: SDK có batching/network/lifecycle. Nguồn: [Firebase — Customize Android crash reports](https://firebase.google.com/docs/crashlytics/android/customize-crash-reports).

### 17.2. Unit test cho policy không đòi Crashlytics

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals

class MonitoringPolicyTest {
    @Test fun ownerMismatchIsAlwaysCritical() {
        assertEquals(
            Severity.CRITICAL,
            classifyFailure(FailureCode.ACCOUNT_OWNER_MISMATCH)
        )
    }

    @Test fun networkRetryableIsNotDataLoss() {
        assertEquals(
            Severity.WARNING,
            classifyFailure(FailureCode.NETWORK_RETRYABLE)
        )
    }
}
~~~

Các tests trên không xác nhận APK Release, Android vitals, privacy compliance hay actual SDK integration. Cần instrumented tests/real device + privacy-safe SDK pipeline validation.

## 18. Swift mẫu: ghi phase/error code, không ghi nội dung người dùng

Dùng Apple Unified Logging `Logger` (Foundation/OSLog) với field values không có PII, và **không tự gọi đây là crash event**:

~~~swift
import Foundation
import OSLog

enum ReleaseHealthCode: String {
    case syncAckInvalid = "SYNC_ACK_INVALID"
    case ownerMismatch = "ACCOUNT_OWNER_MISMATCH"
    case draftPersistenceFailed = "DRAFT_PERSISTENCE_FAILED"
    case retryableNetwork = "NETWORK_RETRYABLE"
}

struct ReleaseHealthEvent {
    let code: ReleaseHealthCode
    let build: String
    let feature: String
}

final class ReleaseHealthLogger {
    private let logger = Logger(
        subsystem: "com.example.fieldnotes",
        category: "release-health"
    )

    func report(_ event: ReleaseHealthEvent) {
        let safeFeature = ["offline_sync", "note_editor", "auth"]
            .contains(event.feature) ? event.feature : "unknown"
        logger.error("handled_error code=\(event.code.rawValue, privacy: .public) build=\(event.build, privacy: .public) feature=\(safeFeature, privacy: .public)")
    }
}
~~~

**Cảnh báo:** Ở Swift, privacy annotation trong `Logger` sử dụng message interpolation compile-time. Ví dụ giữ **một literal message duy nhất**, tránh nối thành chuỗi động, nhưng vẫn cần kiểm compiler/API khi triển khai; chỉ dùng allowlisted values, không log full notes/URLs/tokens. Đoạn mã **chưa build/test**. Logger logs trong thiết bị không tự trở thành MetricKit crash diagnostics/Crashlytics issues.

## 19. Error taxonomy: tránh biến HTTP lỗi thông thường thành “crash”

Một app offline-first phải phân biệt:

| Code | Tình huống | Có thể retry? | Hành động app/alert |
| --- | --- | --- | --- |
| `NETWORK_TIMEOUT` | Không nhận ACK kịp, server có thể đã xử lý | Có, cùng operation ID nếu backend idempotent | Queue/pending, không báo ACK |
| `HTTP_401` | Session bị thu hồi/expired | Không retry vô hạn với token cũ | Reauth/stop worker an toàn |
| `HTTP_403` | Không được phép theo account/tenant | Không tự sửa bằng token B | Security/auth audit |
| `HTTP_409_412` | Revision conflict | Theo resolution contract, không blind overwrite | Conflict UX + durable local |
| `HTTP_429` | Rate limit | Sau server Retry-After/backoff theo policy | Giữ queue, giới hạn retry |
| `HTTP_5XX` | Backend lỗi | Backoff/circuit breaker nếu idempotent | Release/backend correlation |
| `STORAGE_LOW` | Không ghi local được | Kiểm dung lượng, hỗ trợ user | Critical nếu note chưa được lưu |
| `SYNC_ACK_INVALID` | ACK sai owner/opID/revision | Không coi thành công | Critical; investigate data integrity |
| `CROSS_ACCOUNT_COMMIT` | Note A ghi vào scope B | **Không retry** sang B | Security incident ngay |
| `SDK_CRASH` | Unhandled fatal | N/A | OS/crash provider report + release gate |
| `ANDROID_ANR` | OS không nhận input đúng hạn | N/A | Android vitals traces |
| `IOS_HANG` | Main thread unresponsive | N/A | Xcode Hangs/MetricKit |

**Không** log raw response bodies như lỗi nếu có PII; server có thể trả error message chứa customer data. Chỉ map code/endpoint class/operation phase và redacted context. Không phát nonfatal exception mỗi lần offline: nếu đó là expected state, dùng **aggregate counters** và status, tránh alert fatigue/SDK quotas.

## 20. Thiết kế cảnh báo: vừa nhanh vừa không nhiễu

Một alert tốt nêu **đối tượng**, **metric**, **sự khác biệt so baseline**, **window/số mẫu**, **severity**, **owner**, **runbook** và hành động được phép:

~~~yaml
alert_rule: "FN-ANDROID-V460-STABILITY"
source: "google-play-android-vitals"
release: "android:460"
metric: "user_perceived_crash_rate"
window: "one_day"
observed_dau: 12000
affected_dau: 180
observed_percent: 1.50
provider_bad_behavior_threshold_percent: 1.09
internal_gate_percent: 0.80
baseline_release: "android:459"
sample_quality: "synthetic-only"
severity: "HIGH"
action_suggested: "HOLD_OR_HALT_ROLLOUT_AFTER_OWNER_REVIEW"
alert_status: "NOT_SENT_EXAMPLE"
~~~

### 20.1. Các nhóm rule cần khác nhau

- **Immediate critical:** xác nhận cross-account leak, data-loss, private key leak, unauthorized sensor read. Không chờ 30 phút hoặc đủ 1.000 crashes.
- **Stability regression:** release-level crashed users/DAU, device model, fatal startup path, Android ANR, iOS hangs; cân nhắc quality of samples.
- **Dependency/backend:** tăng HTTP 5xx, revoked sessions, queue age, duplicate idempotency, API schema mismatch.
- **Coverage gap:** telemetry suddenly zero after SDK upgrade, missing dSYM/R8 mapping, consent changed; **zero reports** chưa phải zero crashes.
- **Recovery progress:** users còn v460, crash/ANR trên v461, outbox backlog và migration errors sau hotfix.

### 20.2. Hạn chế alert storms

- Dedupe theo `platform+build+error_signature+device_cohort+window`, không gắn user email vào khóa alert.
- Một người phụ trách incident nhận ownership; không 20 kênh ping cùng một số.
- Có `acknowledged`/`investigating`/`mitigating`/`resolved`, escalation nếu quá policy nội bộ.
- Mỗi cảnh báo link tới version-aware dashboard, runbook, provider report và privacy-safe evidence.
- Nếu một issue có 10.000 events từ 1 device, không nên khiến nó che bug ảnh hưởng 3.000 unique users.
- Alert nguồn SDK theo sampling/consent cần caveat, không so trực tiếp với provider store.
- Không tự động halt/publish store chỉ từ một event chưa đủ evidence nếu sản phẩm yêu cầu approval; **critical security policy** có thể định nghĩa containment tự động ở backend với kiểm soát riêng.

## 21. Nhóm lỗi, fingerprint và regression attribution

Một fingerprint có thể gồm:

~~~text
platform + binary_build + error_type +
normalized_top_frames + affected_feature +
device_os_family + optional_backend_contract
~~~

Nhưng **không** bao gồm raw `noteId`, email, GPS, URL chứa token hay timestamp nanoseconds như khóa issue. Nếu grouping có quá nhiều chiều, mỗi event thành một issue riêng; quá ít chiều thì nhiều root causes bị gộp.

### 21.1. Mẫu triage một issue trên hai versions

| Biểu hiện | v459 | v460 | Câu hỏi |
| --- | ---: | ---: | --- |
| Crash users | 80 / 20.000 DAU = 0,40% | 180 / 12.000 DAU = 1,50% | Có regression thật theo cohort tương tự? |
| ANR users | 40 / 20.000 DAU = 0,20% | 72 / 12.000 DAU = 0,60% | Main-thread blocker mới? |
| Backend 5xx | 0,3% requests | 3,2% requests | Có deploy API-r46 cùng lúc? |
| Offline outbox P95 age | 15 phút | 3 giờ | WorkManager/sync changed? |
| Critical owner mismatch reports | 0 confirmed | 1 confirmed | Security incident không cần rate |

Mẫu số **20.000** và **12.000** là **riêng theo version** trong cùng ngày; không cộng để tính “v460 crash rate toàn app”. Tăng crash rate `1,50−0,40=1,10 percentage points`, tương đối `1,50/0,40=3,75 lần`. Đây là **correlation theo version**, chưa đủ kết luận causal; kiểm backend deployment, model/OS distributions, SDK behavior và release flags.

### 21.2. Trường hợp một stack giống nhau nhưng hai nguyên nhân

Cả v459 và v460 có `IllegalStateException` ở `NoteRepository.save`. Ở v459 là DB đầy nhưng đã thông báo user; ở v460 là owner mismatch không được chặn. Nhóm issue **không được gộp hai severity** chỉ vì stack tương tự. Cần domain error code + account/session invariant, không log raw note IDs.

## 22. Thu thập artifact và symbolication đúng bản

### 22.1. Android R8, native symbols và Play-delivered APK

Một stack trace bị minify có thể chỉ hiện `a.b.c`. Nếu v460 dùng R8, cần **mapping file khớp chính xác v460**, không dùng mapping v459 hoặc v461. Nếu ứng dụng dùng NDK/JNI/third-party native libraries, cần **native debug symbols đúng build và ABI**. Việc crash SDK tự động hoặc Play Console có symbolicated stack phụ thuộc cấu hình upload artifacts.

~~~text
Safe build provenance (illustrative):
  source_commit: "reviewed-git-sha"
  gradle_and_agp: "versions-locked"
  app_id: "com.example.fieldnotes"
  version_code: 460
  aab_sha256: "computed-from-real-bundle"
  r8_mapping_sha256: "computed-from-real-mapping"
  native_symbols_id: "matching-build-abi"
  play_release_id: "real-provider-id"
  backend_deploy: "api-r46"
~~~

**Play App Signing** có thể ký APK trên device bằng app signing certificate khác CI upload certificate; so file hash của AAB upload với APK đã được Play tạo là không cùng artifact. Luôn kiểm versionCode, actual installed package/signing, split APK delivery và server config khi reproduce.

### 22.2. iOS dSYM UUID và crash report

Theo [Apple — Adding identifiable symbol names to a crash report](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report/):

1. Giữ **Xcode archive, dSYM, build settings/Swift compiler, Bundle ID/Team, CFBundleVersion**.
2. Lấy crash report từ Xcode Organizer/App Store/TestFlight hoặc thiết bị theo quyền thu thập.
3. Xác minh **dSYM UUID khớp binary UUID** của crash report. Chỉ marketing version 4.6.0 không đủ.
4. Symbolicate để có function/line phù hợp, xem crashing thread, exception/signal, launch time, device/OS.
5. Nếu crash đến từ extension/framework/Kotlin Native/Flutter/RN bridge, cần **symbols tương ứng**, không chỉ main app dSYM.
6. Giữ mapping/dSYM theo retention/secret policy; tệp symbols có thể nhạy cảm, không đẩy lên public issue.
7. Tái hiện trên đúng arch/OS/release config, thêm XCTest regression và quan sát build mới.

**Không** coi missing symbols là lý do crash xảy ra; nó làm ta không đọc được stack chính xác. Cần sửa pipeline symbols **cùng lúc** điều tra app.

## 23. Android crash triage: từ stack trace đến root cause

Một quy trình theo phiên bản, phù hợp đội Android native:

1. Chọn **v460, Production, affected time window**, không trộn Closed QA hoặc APK debug có code khác.
2. Lọc Android vitals theo crash issue, **user-perceived vs any**, DAU và device/OS.
3. Chọn một issue có impact cao (startup, login, save draft) và lấy stack/tombstone đã redact.
4. Kiểm **R8 mapping/native symbols** đúng v460; đọc suspected failing thread.
5. So v459 vs v460: code diff/SDK upgrade, manifest merge, targetSdk/lifecycle/permission, backend API-r46.
6. Tạo **synthetic reproducer**: 10.000 notes giả, low storage, offline, camera permission denied hoặc device RAM thấp.
7. Tái hiện trên Release-like install (Play-delivered nếu lỗi App Links/Billing/splits); debug build có thể khác R8/signing.
8. Viết test âm để bug xuất hiện trên v460 và dương kiểm flow hợp lệ.
9. Sửa root cause, build v461, chạy **v459→461 và v460→461** để kiểm data migrations.
10. Phát rollout có kiểm soát theo provider/release owner và **so metrics thực** của affected cohort; không đóng incident chỉ nhờ CI pass.

### 23.1. Startup crash vs recoverable exception

Nếu `RoomMigrationException` làm app chết ngay khi mở và note offline không còn truy cập được, severity cao hơn một nonfatal `HTTP_429` retryable. Nếu app tự thử lại request quá dày và ghi nonfatal mỗi lần, số events có thể tăng mạnh nhưng không nhất thiết là crash. Severity phải xét **user impact, data safety và reproducibility**, không chỉ event count.

## 24. Android ANR triage: main thread, lock và system traces

- Android vitals ANR trace: xem **`Input dispatching timed out`**, blocking stack/main thread, locked threads và CPU/I/O.
- Với process còn sống trong dev/test, dùng `adb logcat`, Android Studio profiler hoặc Perfetto trace theo quyền.
- StrictMode có thể phát hiện disk/network trên main thread ở dev; không giả nó tìm được mọi ANR.
- Kiểm Room transactions/outbox conflict; một worker đang ở `Dispatchers.IO` vẫn có thể gây contention tới main-thread query.
- Điều tra scheduling/thread pool saturation, binder calls, View draw/layout, large image decode, SDK startup.
- Phân theo API level, model, CPU/RAM tier, OS restrictions và build version; “chỉ Android 11” là giả thuyết cần xác minh.
- Hồi quy với slow storage/network, process death/offline, >10.000 note rows và denied permissions.
- Đo **user-perceived ANR rate** sau fix qua đủ window, không chỉ xem số ANR logs.

Nguồn: [Android ANRs](https://developer.android.com/topic/performance/vitals/anr), [Android Perfetto](https://developer.android.com/tools/perfetto), [Android StrictMode](https://developer.android.com/reference/android/os/StrictMode).

### 24.1. Ví dụ `Mutex`/Room contention

~~~text
Time       Thread A (UI)              Thread B (Worker)
t0         Needs DB query             Holds long transaction
t1         Waits for lock             Uploads photo while lock held
t2         Input event queued         Awaits network
t3         Android sees input timeout Transaction finally released

Problem:
  Long blocking transaction crossing network await/lock scope.
Correct approach:
  Keep DB transaction short; never hold DB lock during slow network.
  Persist intent/outbox, then perform network outside DB transaction.
  Verify owner/session in commit transaction after await.
  Measure on affected device; do not claim merely moving to IO solves it.
~~~

Đây là **timeline khái niệm**; real Room suspending transaction boundaries và lock semantics tùy implementation. Không dùng timeline làm mô hình API contract của Room.

## 25. iOS hang/crash triage: main thread, lifecycle và memory pressure

1. Xác định **Bundle ID + build number 460**, App Store hay TestFlight và time window.
2. Mở Xcode Organizer **Crashes** hoặc **Hangs**, App Store Connect Analytics/MetricKit và device diagnostics theo nguồn.
3. Crash: lấy exception/signal, crashing thread, dSYM UUID, app vs extension, device/OS.
4. Hang: lấy main-thread sampled backtrace/time contribution; xem SwiftUI layout, synchronous I/O, locks, Core Data/SwiftData/SQLite, image decode, MainActor blockage.
5. Jetsam/watchdog: đọc **device reports/termination reasons**; Crashes organizer không bao phủ mọi dạng.
6. So build 459 vs 460 về feature flags, URLSession settings, Swift concurrency cancellation, BGTask expiration, SDKs.
7. Reproduce bằng sample notes + offline sync, photo attachment lớn, background/foreground, locked device, low memory và account switching.
8. Xử lý UI responsiveness, memory ownership hoặc data transaction; không catch NSError để “ngăn hang”.
9. Dùng XCTest/performance/device testing với đúng release config và build 461; verify app extension nếu liên quan.
10. So diagnostics theo thời gian với **report delay/opt-in population**; không khẳng định v461 không hang chỉ vì 1 giờ không có Apple report.

### 25.1. iOS crash “mất” sau TestFlight là tín hiệu sampling

App Store Connect/Organizer có các điều kiện chia sẻ/processing khác nhau. Nếu một nhóm TestFlight 20 người thấy crash nhưng App Store dashboard 0, xem **TestFlight build, report availability, dSYM, OS logs và SDK coverage**, không tự kết luận “QA tưởng tượng”. Nếu version marketing giống nhưng build khác, đang lọc nhầm dữ liệu.

## 26. Tương quan với backend: mobile app version không chạy độc lập

Một app build 460 có thể hoạt động bình thường với `api-r45` nhưng crash/hang hoặc mất sync với `api-r46`:

~~~mermaid
flowchart LR
    V459["Android/iOS build 459"] --> API45["API contract r45/r46"]
    V460["Android/iOS build 460"] --> API45
    V460 --> FLAG["Feature flags: note-sync-v2"]
    FLAG --> MUT["Outbox mutation + server ACK"]
    MUT --> AUDIT["Authorization & data integrity audit"]
    V459 --> TELE["Crash/ANR/Hang and business telemetry"]
    V460 --> TELE
    API45 --> TELE
    AUDIT --> TELE
~~~

Khi số lỗi tăng ngay sau mobile rollout, **đừng mặc định bản 460 gây ra**: cũng kiểm backend deploy time, API-schema compatibility, OAuth provider, CDN, feature flags, payment server, storage migration. Nếu cùng 500 errors xuất hiện trên v459/v460 cùng lúc, nguyên nhân backend cần điều tra trước hoặc song song.

### 26.1. Correlation ID không được lộ PII

Server nên nhận operationId có scope và kiểm idempotency; logs phân tách account scopes nhưng chỉ xuất **opaque short-lived correlation** khi an toàn. Không đưa note body, GPS, media URL, account token/Keychain secrets vào crash SDK. Nếu cần audit pháp lý/bảo mật, dùng hệ thống quyền riêng, không gửi raw PII vào dashboard chung.

### 26.2. Analytics events không là ACK

Một client ghi `sync_completed` trong SDK telemetry chỉ là **client event**, có thể sai nếu callback race. Chỉ đánh dấu durable `ACKED` khi repository verify **server ACK đúng operationId/owner/revision** và commit state. Backend còn phải xác minh authorization; “Crash-free 100%” không nói gì về điều này.

## 27. Rollout khi lỗi phát hiện: Android và iOS không giống nhau

| Tình huống | Android Google Play | iOS App Store/TestFlight |
| --- | --- | --- |
| Bản update đang phát dần | **Halt staged rollout** nếu đủ điều kiện | **Pause phased release** bản cập nhật nếu đang dùng |
| Bản đã 100% | Google Play có **fully rolled-out halt** trong trường hợp đủ điều kiện/prior release | Không giả App Store có cùng nút/semantics như Play |
| First-ever release | Cơ chế dùng previous version không có fallback | Không giả có prior build để downgrade |
| Đã cài bản lỗi | Halt **không xóa hoặc rollback** bản đã cài | Pause không xóa bản đã cài |
| User không cập nhật | Có thể tiếp tục chạy bản trước; backend phải hỗ trợ | Có thể tiếp tục app version cũ |
| Backend feature bug | Safe server flag/rollout controls | Safe server flag/rollout controls |
| Local DB bị migrate sai | Fix-forward + recovery, test upgrade | Fix-forward + recovery, test upgrade |
| Security leak | Incident response và server containment | Incident response và server containment |

Nguồn: [Google Play — Staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149), [Google Play — Halt fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429), [Apple — Phased release](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases).

### 27.1. Không đưa “halt” thành kỹ thuật sửa lỗi

Halt/pause **giảm số người nhận mới**, còn người đã cài v460 vẫn có thể crash/hang/mất note. Cần server-side guard, bảo toàn drafts/outbox, incident communications và **v461 fix-forward** đã test. Các policy có khác biệt về quyền, track, eligibility, first release, review/processing. Không hứa 100% user sẽ bị downgrade hoặc app đã cài được thu hồi tức thì.

### 27.2. Tránh tự động bấm pause chỉ vì một event

Nếu một model có một crash trên năm daily active devices, cần sample qualification/traces; nhưng nếu event là **cross-account leak được xác nhận**, phải bảo vệ ngay **dù chỉ một user**. Release-control automation nên tách **safety hard-stop** khỏi **statistical alert** và có owner/quyền phê duyệt.

## 28. Hotfix theo phiên bản: 459→461 và 460→461 là hai đường khác

Giả sử build **460** đã migrate local database từ schema `8` sang `9`, trong khi người chưa update còn ở build **459**, schema `8`. Hotfix **461** phải:

- Từ **459→461**: migrate 8→10 an toàn (trực tiếp hoặc qua kế hoạch Room/SwiftData tương thích).
- Từ **460→461**: migrate 9→10, bảo tồn note/attachments/outbox dù bản 460 đã bị lỗi.
- **Fresh install 461**: app boot/login/save/sync hoạt động trên schema mới.
- **Backend r45/r46/r47**: các phiên bản cũ vẫn đọc/ghi được theo support contract hoặc fail có UX rõ.
- **Account switch A→B**: stale worker/Swift Task không ghi note A dưới B, kể cả sau process death.
- **Idempotency:** retry giữ cùng logical operation ID khi ACK có thể bị mất, không tạo duplicate mutations.
- **Rollback flag:** tắt feature không được tự undo schema migration đã commit hoặc clear pending queue.
- **Security incident recovery:** sửa code không tự khôi phục dữ liệu bị sai trước đó; cần audit/repair policy.

### 28.1. Cảnh báo “cài lại cho hết lỗi”

Uninstall có thể xóa app-private storage gồm ghi chú/ảnh chưa sync; Bundle ID/applicationId khác cũng có data containers khác. Không yêu cầu user gỡ app như phương án mặc định nếu chưa có backup/sync/recovery đã được kiểm. Trên iOS, TestFlight build hết hạn không được coi là lí do xóa local drafts; trên Android, đổi signing identity có thể ngăn update same-package.

## 29. Tính toán nâng cao: baseline, tỷ số, percentage points và mẫu theo phiên bản

Cho cùng một ngày và cùng metric Android vitals user-perceived crash:

| Version | DAU | Users có crash | Crash rate |
| --- | ---: | ---: | ---: |
| v459 | 20.000 | 80 | **0,40%** |
| v460 | 12.000 | 180 | **1,50%** |
| Tổng theo đúng hai nhóm trong bảng | 32.000 | 260 | **0,8125%** (weighted aggregate) |

Vì:

\[
\text{Rate}_{459}=80/20000\times100=0{,}40\%.
\]

\[
\text{Rate}_{460}=180/12000\times100=1{,}50\%.
\]

\[
\Delta_{\text{pp}}=1{,}50-0{,}40=1{,}10\text{ percentage points}.
\]

\[
\text{Relative increase}=(1{,}50-0{,}40)/0{,}40=275\%.
\]

\[
\text{Ratio}=1{,}50/0{,}40=3{,}75\times.
\]

\[
\text{Weighted aggregate}=260/32000\times100=0{,}8125\%.
\]

**Cạm bẫy:** bình quân đơn giản `(0,40+1,50)/2 = 0,95%` **khác** weighted aggregate `0,8125%` vì DAU v459 và v460 không bằng nhau. Tỷ lệ tổng 0,8125% có thể **đẹp** dù cohort mới v460 xấu; không dùng aggregate để bỏ qua regression.

### 29.1. Một ví dụ iOS không thể copy công thức Android

Apple báo **90 crash events**, **60 unique devices** có crash trong một khoảng, và Analytics dashboard ghi **10.000 active devices** ở một phạm vi. `90/10000=0,90%` là **events per active device ratio** (có thể >100% nếu nhiều events), **không** phải “0,9% users crashed”. `60/10000=0,60%` chỉ là **ước lượng affected-device fraction** nếu thật sự khớp sampling, version, time window, eligible population, consent và report definitions; nếu không, **không hợp lệ để diễn giải**. Số Apple reports có delay và privacy threshold, do đó không tự so với Google user-perceived crash 1,09%.

### 29.2. Phân biệt không có báo cáo và không có lỗi

Có 0 crash reports từ build 461 sau 2 giờ, nhưng:
- build mới có 40 active installations;
- SDK collection bị disabled ở QA;
- Apple crash reports chưa đủ thời gian;
- Android vitals daily aggregation chưa cập nhật.

=> Trạng thái đúng là **INSUFFICIENT_EVIDENCE**, không phải `PASS` hay “crash-free 100% production”.

## 30. Thống kê với mẫu nhỏ: rate đẹp không phải chứng cứ chắc chắn

Khi phiên bản mới chỉ có 100 DAU và 0 crashes, kết luận “0% sample observed” đúng, nhưng nói “xác suất crash của toàn bộ user bằng 0%” thì sai. Quy tắc xấp xỉ **rule of three** cho một binomial proportion với 0 observed failures:

\[
p_{\text{upper, approx 95\%}}\approx 3/n.
\]

Nếu `n=100`, cận trên xấp xỉ **3%**; nếu muốn cận trên xấp xỉ **0,3%**, cần khoảng `n=1000` lần thử **độc lập, cùng điều kiện**, giả định mô hình phù hợp. Với crash có clustering theo người dùng/thiết bị và sampling không ngẫu nhiên, **không** được xem đây là khoảng tin cậy chính xác cho Android vitals/Apple reporting.

### 30.1. Số mẫu đủ theo thiết bị

Một issue có **8/40 users (20%)** trên một model hiếm đáng ưu tiên điều tra, nhưng không suy 20% tất cả devices. Với lỗi fatal startup của một model được bán rộng, dù sample nhỏ, nên giữ rollout cho model đó khi dữ liệu cho thấy tác động và test được. Với **privacy/data-loss**, chỉ một incident confirmed vẫn là hard blocker không yêu cầu CI.

### 30.2. Bias từ rollout cohorts

- Early adopters có thể có devices/network/locale khác toàn bộ user base.
- Android staged rollout targets không bằng actual installations hoặc DAU.
- Apple phased release auto updates vẫn cho manual updates; cohort không giống một randomized experiment chuẩn.
- Crash SDK reporting bị opt-out/offline; Apple crash report cần privacy sharing.
- Usage intensity khác nhau: power users mở app nhiều sessions có thể tạo nhiều events nhưng vẫn một crash-affected user.

Không dùng `p-value` hoặc confidence interval để hợp thức hóa việc lộ dữ liệu khi đã có bằng chứng.

## 31. Phân loại mức nghiêm trọng: dữ liệu, tính năng cốt lõi và ổn định

Quy ước **nội bộ giả định**, không phải mức Google/Apple:

| Severity | Ví dụ | Tốc độ phản ứng mong muốn | Phạm vi xử lý |
| --- | --- | --- | --- |
| `SEV0` | Cross-account leak, raw credential/PII leak, irreversible data loss, unauthorized payment | Containment ngay theo policy đội | Security/privacy lead + backend + release |
| `SEV1` | App startup crash rộng, ANR core workflow, 100% login/sync outage, IAP charge lỗi | Halt/hold và triage khẩn | Incident commander + platform teams |
| `SEV2` | Regression theo một model/version, hang feature phụ, backlog tăng | Không tăng rollout, reproduce/fix | Platform owner + QA |
| `SEV3` | Nonfatal warning không ảnh hưởng UX, cosmetic issue | Lập kế hoạch sửa theo impact | Feature owner |

**Phân loại theo impact, không theo count.** Một `HTTP_429` expected từ retry policy có thể là warning; cùng endpoint trả 429 liên tục mọi user khiến sync backlog vượt giới hạn thì severity có thể thành SEV1. Một crash ở startup nhiều users không được xem nhẹ chỉ vì không có người gửi ticket.

### 31.1. Incident lead phải có quyền nhưng không quá quyền

Người dẫn incident có thể đề nghị freeze rollout/disable flag, nhưng quyền Play Console/App Store Connect và backend admin phải theo IAM/protected approvals. Không gửi private signing key hoặc production token vào chat để ai cũng có thể “sửa cho nhanh”.

## 32. Triage trong 15 phút đầu (*quy trình nội bộ mẫu, không phải SLA*)

1. Ghi **timestamp UTC**, source signal, package/bundle, installed version/build, channel/track và cohort.
2. Xác minh **đã có user thực sự cài?** Provider upload/approved/available khác installed device evidence.
3. Đọc crash/ANR/hang definition và **số mẫu**: DAU, sessions, affected devices, report delay.
4. Kiểm privacy/security/data integrity alerts song song với stability.
5. Phân nhóm affected OS/device/ABI/locale/network, app version và backend deployment.
6. Thu redacted stack/traces và symbol mappings/dSYM đúng binary; không lấy customer notes.
7. Đánh giá severity, **có cần halt/hold/mitigate backend ngay không**; nếu critical, ưu tiên containment.
8. Xác định users đã cài bản lỗi cần bảo vệ ra sao (outbox, auth, communications).
9. Có một owner, status updates và runbook, không spam nhiều điều chỉnh chưa kiểm.
10. Mở ticket có **observed facts vs hypotheses vs actions**, không ghi kết luận nguyên nhân khi mới thấy correlation.
11. Phân công reproduction/QA và backend auth/data owner độc lập.
12. Thiết lập điều kiện verify: test negative/positive, v459→461/v460→461 migration, metrics và support signals.

“15 phút” là mốc tổ chức giả lập cho giai đoạn phát hiện/triage, **không** phải thời gian các vendor luôn trả dữ liệu hay đảm bảo người dùng được phục hồi.

## 33. Dashboard theo phiên bản: một màn hình trả lời được điều gì?

Một **release dashboard** hiệu quả nên có:

| Khu vực | Filters/breakdowns | Câu hỏi |
| --- | --- | --- |
| Release selector | Android package/versionCode/track; iOS Bundle ID/build/channel | Có đúng binary đang đo không? |
| Exposure | Eligible rollout target, actual installs, active devices, feature exposure | Bao nhiêu user thực sự chạy v460? |
| Stability | Android vitals user-perceived crash/ANR; provider DAU; SDK crash-free | App crash/hang theo đúng metric? |
| Device-specific | Model/OS/ABI/RAM tier/locale | Có một cohort bị che bởi aggregate? |
| Issue waterfall | Fatal/nonfatal/ANR/hang, fingerprint, first/last seen, owners | Issue nào cần xử lý? |
| iOS diagnostics | App Store crash events/unique devices, Organizer Hangs, MetricKit | Có đủ symbols/consented reports? |
| Business invariants | Local saved, outbox age, server ACK, auth failures, data loss | Crash-free nhưng dữ liệu đúng không? |
| Backend changes | Deploy ID, feature flag, rate limit, HTTP errors | Mobile rollout hay server change? |
| Privacy/telemetry | Collection enabled rate, sampling/opt-out, last ingest | “Không có data” là do đâu? |
| Release controls | Play staged/full halt eligibility, iOS phased pause, rollback flags | Làm sao ngăn ảnh hưởng thêm? |
| Verification | v461 adoption, migration tests, remaining v460 users | Đã khắc phục thật chưa? |

### 33.1. “Dashboard xanh” nhưng customer ticket đỏ

Nếu crash-free user chart 99,9% nhưng customer hỗ trợ gửi tình huống `FN-204` của A xuất hiện trong B, cần incident ngay. Kiểm backend audit/local DB với quy trình bảo mật; **không** dùng việc thiếu dashboard event để phủ nhận report.

## 34. Sau hotfix: theo dõi burn-down của phiên bản lỗi

Giả sử v460 đã tới 4.000 installations, v461 hotfix phát hành:

~~~text
Day 0: v460 active users = 3,200; v461 = 0
Day 1: v460 = 2,200; v461 = 900
Day 2: v460 = 1,200; v461 = 2,100
Day 3: v460 = 400;   v461 = 3,000
(All numbers are synthetic and not additive install accounting.)
~~~

Không cộng dồn số active users qua nhiều ngày để suy installed base; một device có thể active trên nhiều ngày, v460 và v461 active populations thay theo availability/use. Cần **remaining affected users**, support contact, clients offline lâu và backend compatibility policy.

### 34.1. Closure criteria rõ hơn “v461 Published”

- Affected critical crash/ANR issue đã giảm theo cohort/version đúng metric, đủ dữ liệu sau reporting delay.
- v460 remaining devices có mitigation/communication/upgrade path, không bị bỏ mặc.
- v459 clients còn tương thích backend hoặc có UX upgrade phù hợp.
- No confirmed ongoing data/permission violations; audit/repair completed theo security/privacy process.
- Tests v459→461, v460→461 và fresh 461 pass cho offline drafts/attachments.
- No release signing/symbol pipeline regression; dSYM/R8 mapping của 461 đã đúng.
- Backend flags không bỏ trạng thái pending/đánh dấu ACK giả; service health đạt SLO nội bộ.
- Ticket có timeline, owners, postmortem/root cause và preventive actions, không chỉ screenshot Published.

## 35. FieldNotes case study: tám nhánh độc lập cần quyết định

### 35.1. Fixture chung

~~~yaml
scenario: "FN-MON-460"
note_id: "FN-204"
owner_account: "A-01"
other_account: "B-02"
operation_id: "OP-460"
note_state: "LOCAL_SAVED"
server_acknowledged: false
release_android:
  previous_version_code: 459
  candidate_version_code: 460
  fix_version_code: 461
  channel: "Play Production staged update"
  daily_active_users_v460: 12000
  user_perceived_crash_users_v460: 180
  user_perceived_anr_users_v460: 72
release_ios:
  previous_build: "459"
  candidate_build: "460"
  fix_build: "461"
  channel: "App Store phased update"
  app_store_crash_events: 90
  app_store_crash_unique_devices: 60
backend_deploy: "api-r46"
telemetry_data: "synthetic_only"
~~~

**Mỗi nhánh A–H reset về fixture chung**. Nếu một nhánh cung cấp 20.000 DAU hay một số user khác thì **chỉ áp dụng trong nhánh đó**. Không cộng crash events, account states, thời điểm hoặc baseline từ các nhánh khác. Không có kết quả chạy thật.

### 35.2. Nhánh A — Android v460 crash rate tăng

- **Biến thể:** v459 có 80 crash users / 20.000 DAU, v460 có 180 / 12.000 DAU; cùng metric và ngày. Model M v460 có 30 / 250 DAU.
- **Tính:** v459 `0,40%`, v460 `1,50%`, tăng `1,10 percentage points`, gấp `3,75×`; model M `12%`.
- **Quyết định:** Hold/halt rollout khi đủ điều kiện, thu R8 mapping v460/device/OS, làm root-cause analysis.
- **Oracle:** Hotfix v461 trên model M không còn crash theo regression test, metrics còn phải được quan sát sau release.
- **Không làm:** tăng 5%→20% để có thêm crash data.

### 35.3. Nhánh B — Android v460 ANR sau đồng bộ ảnh

- **Biến thể:** 72 user-perceived ANR / 12.000 DAU; trace chỉ ra main-thread Room query chờ transaction upload ảnh.
- **Tính:** `0,60%`, vượt Google overall bad behavior threshold `0,47%`.
- **Quyết định:** Giảm ảnh hưởng rollout, rút gọn transaction, tránh blocking main thread, test network slow/large attachments.
- **Oracle:** ANR path không còn trên affected Android devices; queued drafts không mất khi worker bị cancel.
- **Không làm:** gọi mọi HTTP timeout là ANR; chỉ bọc `try/catch` để che symptom.

### 35.4. Nhánh C — iOS 90 crash events nhưng có 60 unique devices

- **Biến thể:** App Store Connect report v460 có 90 crash events, 60 unique devices; Analytics cũng có 10.000 active devices nhưng hai báo cáo không chứng minh cùng privacy/collection population.
- **Quyết định:** **Không** tuyên “iOS crash rate chính xác 0,9% hoặc 0,6%”; trước hết kiểm cohorts/period/privacy/metric definitions.
- **Hành động:** Dùng Xcode Organizer crash groups/dSYM UUID, lọc build/OS/device và TestFlight/App Store exposure.
- **Oracle:** Symbolicated stack xác định issue, v461 giảm occurrences trong reporting windows tương ứng.
- **Không làm:** gán Android 1,09% bad behavior threshold cho iOS.

### 35.5. Nhánh D — iOS hang khi chọn ảnh

- **Biến thể:** Xcode Organizer Hangs có main-thread stack ở image decode, nhưng Crashlytics chỉ ghi crash-free users 99,9%.
- **Quyết định:** Không coi 99,9% crash-free là hang-free; đây là responsiveness regression.
- **Hành động:** Profile PhotosPicker/file decoding, giảm synchronous processing/lock, test memory pressure/VoiceOver/small devices.
- **Oracle:** UI tương tác không bị block trên affected OS/device, Hangs diagnostics cải thiện sau thời gian thu.
- **Không làm:** chờ app crash mới tạo ticket.

### 35.6. Nhánh E — Crashlytics nonfatal tăng 100 lần khi offline

- **Biến thể:** Mỗi retry network `HTTP_429` được ghi `recordException`, 10.000 nonfatals từ 50 devices; crash-free chart vẫn 99,9%.
- **Phân loại:** Telemetry cardinality/alert-noise + retry policy bug có thể xảy ra, chưa phải 10.000 crashes.
- **Hành động:** Group/coalesce expected retryable errors, đo outbox age/429 rate, backoff/idempotency; giữ user data.
- **Oracle:** Không còn event storm, retry tuân Retry-After và server ACK đúng owner/opID; không xóa note.
- **Không làm:** dùng event count làm affected users count.

### 35.7. Nhánh F — Bản v460 rò note A sang B

- **Biến thể:** Một xác nhận `FN-204` của A ghi vào local B database sau logout/login với stale callback; không có crash.
- **Phân loại:** **SECURITY/PRIVACY HARD BLOCKER** dù metrics fatal/ANR xanh.
- **Hành động:** Hạn chế rollout, backend owner enforcement, freeze unsafe mutation/flag có bảo toàn outbox; incident audit/recovery.
- **Oracle:** Không có A data trong B local DB/UI/backend, user A vẫn giữ draft và legitimate B actions vẫn được phép.
- **Không làm:** chỉ filter UI, đếm một leak là “0,01% được phép” hoặc gỡ app làm mất drafts.

### 35.8. Nhánh G — iOS v461 0 reports sau 1 giờ

- **Biến thể:** v461 lên App Store, Apple reports chưa có crash/hang; 40 active installations tự ghi trên telemetry app. Team muốn đóng incident.
- **Phân loại:** **INSUFFICIENT_EVIDENCE** vì dữ liệu Apple/MetricKit trễ, sample ít và cohort chưa tương đương v460.
- **Hành động:** Giữ monitoring/incident communication, tests, xem Xcode Organizer/Crashlytics/privacy scopes và backend outcomes.
- **Oracle:** Sau reporting window thích hợp và sample đủ, không còn regression core flow/hang/data loss.
- **Không làm:** kết luận 0 events = 0% crash toàn population.

### 35.9. Nhánh H — Hotfix v461 làm mất local outbox của v460

- **Biến thể:** v460 đã migrate schema 8→9; v461 giả sử chỉ test fresh install, khi v460→461 lại drop bảng pending queue.
- **Phân loại:** Data-loss regression do migration, dù startup crash có thể giảm.
- **Hành động:** Block expansion, khôi phục theo data retention/backup policy, viết migration 9→10 an toàn, test v459→461 và v460→461.
- **Oracle:** `OP-460` vẫn pending đến khi server ACK đúng; ảnh/note owner A còn durable, account B không thấy dữ liệu A.
- **Không làm:** xóa outbox để crash-free metric đẹp hơn.

### 35.10. Tóm tắt tám nhánh

| Nhánh | Tín hiệu chính | Phân loại | Quyết định |
| --- | --- | --- | --- |
| A | Android vitals crash 1,50%, model 12% | Stability regression | Hold/halt + symbolicate/test |
| B | Android vitals ANR 0,60% | Responsiveness | Main-thread/DB fix |
| C | Apple crash events 90 vs 60 devices | Metric ambiguity | Verify denominator, dSYM |
| D | iOS Hangs, crash-free 99,9% | Responsiveness | Hang-specific triage |
| E | 10.000 nonfatals, 50 devices | Telemetry storm/retry | Coalesce, business SLI |
| F | One A→B cross-account write | Security hard blocker | Immediate containment |
| G | Zero reports 1h after hotfix | Coverage/sample gap | Do not close incident |
| H | Pending outbox lost on upgrade | Data-loss hard blocker | Migration/recovery |

## 36. Ma trận hồi quy 60 ca cho giám sát theo phiên bản

Tầng: **M** = metric/mẫu số, **A** = Android, **I** = iOS, **S** = security/offline/backend, **C** = CI/rollout/provenance. Bảng là **kế hoạch kiểm thử**, không có test nào được chạy tự động khi viết bài này.

| ID | Test case | Tầng | Oracle/expected |
| --- | --- | --- | --- |
| TC01 | Android crash rate dùng DAU đúng version | M+A | No sessions denominator |
| TC02 | Android user-perceived vs any crash | M+A | Distinct metrics |
| TC03 | Android multiple crash rate | M+A | Users ≥2 crashes, not event count |
| TC04 | Android v459 80/20.000 crash DAU | M | 0,40% |
| TC05 | Android v460 180/12.000 crash DAU | M | 1,50% |
| TC06 | Android v460 ANR 72/12.000 DAU | M | 0,60% |
| TC07 | Per-phone-model 30/250 crash DAU | M+A | 12,0%, flag cohort |
| TC08 | Overall bad behavior crash threshold | M+A | ≥1,09% as documented |
| TC09 | Overall bad behavior ANR threshold | M+A | ≥0,47% as documented |
| TC10 | Wear OS thresholds vs phone model | M+A | Do not reuse 8% blindly |
| TC11 | DAU users vs events vs sessions | M | Explicit units |
| TC12 | Different 24h time windows | M | Reject invalid comparison |
| TC13 | Arithmetic percentage points vs relative | M | 1,10 pp; 3,75× |
| TC14 | Weighted aggregate 260/32.000 | M | 0,8125%; not mean-of-rates |
| TC15 | One crash among five DAU | M | Small sample caveat |
| TC16 | Zero crashes in 100 observations | M | Not guaranteed 0% risk |
| TC17 | Crash-free users 80/10.000 | M | 99,20% if fatal |
| TC18 | Crash-free sessions 160/40.000 | M | 99,60% if fatal |
| TC19 | Crashlytics nonfatal-only filter | M+A+I | Crash-free graph not nonfatal metric |
| TC20 | Crashlytics reporting disabled/opt-out | M+S | Missing data, not PASS |
| TC21 | Android 10 with no Crashlytics ANR | A+M | SDK coverage limitation |
| TC22 | Android vitals ANR `Input dispatching timed out` | A | User-perceived definition |
| TC23 | Large image decode on main thread | A | Trace + regression |
| TC24 | Long Room transaction blocks UI | A+S | No main-thread contention |
| TC25 | Play crash mapping from exact v460 | A+C | Symbolicated correct |
| TC26 | Native NDK symbols ABI mismatch | A+C | Detect wrong symbols |
| TC27 | Release-only R8 crash | A+C | Reproduce release-like |
| TC28 | Android staged halt when v460 critical | A+C | No new cohort, existing remain |
| TC29 | Fully rolled-out halt with eligible prior | A+C | Correct feature conditions |
| TC30 | Android Play first release lacks prior | A+C | No fictional rollback |
| TC31 | iOS App Store crashes event vs unique devices | I+M | Do not equate |
| TC32 | Apple opt-in / privacy threshold | I+M | Population caveat |
| TC33 | Apple reports not complete after 1h | I+M | INCONCLUSIVE |
| TC34 | Xcode Organizer Crashes v460 correct dSYM | I+C | UUID matches binary |
| TC35 | TestFlight vs App Store crash cohort | I+M | Channel-specific |
| TC36 | iOS extension crash vs app crash | I | Right process/symbols |
| TC37 | iOS main-thread hang no fatal crash | I+M | Track Hangs separately |
| TC38 | iOS jetsam vs crash code | I | Check device reports |
| TC39 | iOS watchdog termination | I | Do not assume Organizer Crashes |
| TC40 | MetricKit iOS 27 new API vs legacy | I+C | Availability/deprecation handled |
| TC41 | iOS debug logs vs crash diagnostics | I+M | Not equivalent |
| TC42 | Swift Logger static safe fields | I+S | No PII leakage |
| TC43 | Crash SDK custom key includes note body | S | Block/remove |
| TC44 | User logout clears mutable SDK identity | S | No next-user contamination |
| TC45 | Offline error recorded as 10.000 nonfatals | S+M | Dedupe/aggregate, no 10k users claim |
| TC46 | HTTP 429 backoff and retry | S | No retry storm |
| TC47 | Lost ACK retry same OP-460 | S | Idempotent logical effect |
| TC48 | Server ACK wrong owner/opId | S | Never mark ACKED |
| TC49 | Kill switch stops sync while outbox pending | S | Keep durable draft and queue |
| TC50 | WorkManager continues after Play halt | A+S | Client/backend mitigation |
| TC51 | Swift Task callback after account switch | I+S | No A write under B |
| TC52 | Android worker callback after account switch | A+S | DB+backend isolation |
| TC53 | Confirmed one cross-account leak | S | Hard security blocker |
| TC54 | v459→461 offline DB upgrade | A+I+S | Draft/attachments preserved |
| TC55 | v460→461 offline DB upgrade | A+I+S | Outbox/revision preserved |
| TC56 | Fresh install v461 | A+I | App starts; not migration evidence |
| TC57 | Backend deploy r46 affects both app versions | S+C | Correlation correctly classified |
| TC58 | v461 reports zero after one hour, 40 installs | M+C | INSUFFICIENT_EVIDENCE |
| TC59 | 59 tests pass, TC53 leaks account data | S+C | Block release |
| TC60 | 60 tests defined, 20 NOT_RUN | C | Do not report 60/60 PASS |

### 36.1. Phân loại test execution status

| Status | Khi nào sử dụng? |
| --- | --- |
| `PASS` | Đã chạy, observed oracle đạt trên build và môi trường được chỉ rõ |
| `FAIL_APP` | App/runtime/data/SDK logic sai |
| `FAIL_POLICY` | Privacy/data processing/consent requirement chưa đạt |
| `FAIL_INFRA` | Runner/provider/test setup hỏng, kết quả không kết luận |
| `INCONCLUSIVE` | Metric thiếu mẫu số/đến trễ/sampling không đại diện |
| `NOT_RUN` | Chỉ có test case, chưa thực thi |
| `BLOCKED_ACCESS` | Chưa có device/account/permission hợp lệ để chạy |
| `SECURITY_BLOCKER` | Rò dữ liệu, sai owner, credential leak, data loss |
| `WAITING_FOR_PROVIDER` | Chờ Play/Apple report windows/status, không phải PASS |

Mỗi result lưu `app identity + build + OS/device + timestamp + backend deploy + fixture + oracle + evidence`. Không công bố raw note/GPS/user token để chứng minh test.

### 36.2. Tầng kiểm thử bổ sung nhau

- **M:** pure arithmetic, time windows, samples/units, provider scope, dashboard queries.
- **A:** Android Release build, WorkManager, Room, R8/NDK symbols, Android vitals, device OS/ABI.
- **I:** SwiftUI/Xcode Organizer, dSYM, MetricKit availability, OS jetsam/hang, app extensions, TestFlight/App Store.
- **S:** server authorization/idempotency/account isolation, local outbox durability, privacy/consent, IAP.
- **C:** CI provenance/immutable artifacts, release owner gates, rollout settings, post-hotfix verification.

Một bài unit test `classifyFailure` có thể PASS nhưng Play data còn trễ, Xcode dSYM sai và backend vẫn lộ note; những tầng khác **không** được tự đánh dấu đạt.

## 37. Anti-patterns khi theo dõi crash, ANR và lỗi nghiêm trọng

| Anti-pattern | Vì sao sai | Cách thay thế |
| --- | --- | --- |
| Gọi mọi exception là crash | Handled nonfatal không làm process chết | Tách fatal/nonfatal |
| Gọi mọi request timeout là ANR | OS ANR có cơ chế riêng | Trace main thread/OS |
| Gọi iOS hang là Android ANR | Platform signal khác | Xcode Hangs/MetricKit |
| Gọi mọi iOS process exit là crash | Jetsam/watchdog/force quit khác | Device diagnostics |
| Lấy số event làm số người | One device can crash many times | Unique DAU/installations |
| Lấy sessions làm Android vitals DAU | Mẫu số không cùng định nghĩa | Provider-specific rate |
| So crash-free Crashlytics với user-perceived Play | Fatal vs foreground DAU khác | Label metrics riêng |
| So iOS crash events / downloads với Android rate | Sampling/mẫu số sai | Qualified population |
| Đặt Google 1,09% cho iOS | Không là Apple policy | Internal iOS SLO |
| Lấy ngưỡng bad behavior làm data-loss allowance | Security không có safe threshold | Hard incident gate |
| Đọc 0 reports là 0 crashes | Opt-out/offline/lag/SDK issues | Coverage monitor |
| Không ghi metric time window | Không so được trends | Include UTC start/end |
| Tính % qua các mẫu số khác windows | Sai toán | Match windows/cohorts |
| Cộng 5%+20% rollout thành 25% | Rollout rates thường cumulative | Compare target exposure |
| Dùng average 2 version rates làm global rate | Unequal DAU -> bias | Weighted aggregate |
| So v459/v460 mà không segment devices | Sample mix khác | Cohort/model/OS breakdown |
| Chỉ nhìn all-device aggregate | Model 12% crash bị che | Per-model gate |
| Suy causation từ cùng thời điểm rollout | Backend/config cũng thay | Compare deploy IDs |
| Đợi SDK gửi nonfatal sau app crash trước khi xử lý | Reports batch/network delayed | OS/provider + backend |
| Crashlytics ANR Android 10 = 0 | SDK ANR OS coverage hạn chế | Android vitals/device traces |
| Crash-free graph phản ánh nonfatal/ANR | Crash-free tính fatal | Separate charts |
| Log mỗi expected offline retry như exception | Alert storm, phí và noise | Aggregate error codes |
| Exception message chứa email/note ID | PII leak | Allowlisted constant code |
| Hash raw user ID tưởng anonymous | Linkability/re-identification | Minimize/pseudonymize with policy |
| SDK keys giữ account A khi B login | Cross-account telemetry | Identity lifecycle controls |
| Đưa token/GPS/ảnh vào crash report | Privacy/security violation | Redact/remove |
| Thu thêm user data để “đủ mẫu” không consent | Vi phạm quyền người dùng | Respect consent & privacy |
| Tắt app telemetry trong release nhưng quên báo | Dashboard trống giả “xanh” | Instrumentation QA gate |
| Dùng dSYM 459 symbolicate 460 | Stack/function sai | Match UUID and archive |
| Dùng R8 mapping 459 cho 460 | Obfuscation mapping không khớp | Artifacts per build |
| Dùng Debug build để test crash Release | Optimization/signature khác | Release-like reproduction |
| Không test binary Play-delivered | Splits/keys/track khác | Device install verification |
| Group all errors by top stack line | Different causes/severity | Domain code plus frames |
| Mỗi timestamp thành issue fingerprint | Cardinality explosion | Normalize grouping |
| UI filter data A ở B rồi gọi fixed | DB/backend vẫn sai | DB + server oracle |
| Worker success = server ACK | Worker success có thể là queued | Verify server response |
| Cancel worker nghĩ đã rollback network | Server có thể đã commit | Stable idempotency key |
| Halt rollout nghĩ gỡ app đã cài | Installed version không đổi | Mitigate existing users |
| Pause iOS phased nghĩ không có manual updates | Manual download vẫn được | Control real exposure |
| V460→461 chỉ test fresh install | Migration path chưa test | Two upgrade paths |
| Xóa outbox để hết nonfatal | Mất dữ liệu | Backoff + durable queue |
| Không test app cũ với backend mới | Offline users bị hỏng | Compatibility matrix |
| Chọn tool theo % crash-free dashboard đẹp nhất | Không cùng denominator | Define SLIs first |
| Coi một hour no Apple reports = resolved | Apple privacy/lag | Wait qualified evidence |
| Trích report raw user logs gửi external support | Confidentiality risk | Minimized redacted evidence |
| Chỉ có webhook, không incident owner | Alert không được xử lý | Ownership and runbook |
| Gọi mọi rollout issue “cần rebuild” | Server/flag có thể gây lỗi | Root-cause triage |
| Đóng incident sau Published | Data/caches remain affected | Business recovery evidence |
| Không giữ symbols/versions | Không reproduce được | Provenance retention |
| Đếm 60 definitions = 60 PASS | Không có execution evidence | Distinct NOT_RUN/PASS |
| Không review Apple API iOS 27 | MX legacy deprecated | MetricManager availability plan |
| Phân tích crash nhưng không kiểm ANR/hang | Responsiveness bị bỏ | Separate observability lanes |
| Chỉ theo dõi app trung bình, bỏ account isolation | Data leak không fatal | Security/data SLI |
| Không kiểm dashboard ingest gaps | Coverage blindness | Telemetry health alert |
| Bắt người dùng uninstall để sửa | Xóa drafts/media offline | Safe upgrade/recovery |

### 37.1. Anti-pattern nguy hiểm nhất

Một đội có thể báo app `99,9% crash-free`, trong khi **có một note bị ghi nhầm owner** hoặc `ACKED` trước server ACK. Cả hai là lỗi **nghiêm trọng về tính đúng đắn**, cần owner và runbook riêng, không được gộp vào chỉ số stability.

## 38. Bài tập thực hành A–Z: tính đúng, phân loại và quyết định

**Quy ước:** Các bài độc lập theo FieldNotes fixture, trừ khi có dữ liệu riêng. Không có báo cáo thật từ Google/Apple/Firebase. Trả lời mỗi bài tối thiểu: **định nghĩa metric/vấn đề, phép tính hoặc bằng chứng, phân loại, hành động và oracle**.

### Bài A — Crash rate theo phiên bản Android

Android vitals v459 có 80 crashed DAU/20.000 DAU; v460 có 180/12.000 cùng ngày. Tính hai tỷ lệ, chênh lệch percentage points và hệ số tăng. Có thể nói v460 chắc chắn là root cause không?

### Bài B — Weighted aggregate

Từ dữ liệu bài A, tính overall crash rate cho hai version cohorts cộng lại. Vì sao trung bình cộng hai rate không ra kết quả đó? Có được lấy aggregate để mở rộng rollout v460 không?

### Bài C — Android bad behavior thresholds

V460 user-perceived crash rate 1,50% và ANR 0,60%. So với ngưỡng overall Google Play hiện hành 1,09% và 0,47%. Đây có phải hai SLO do team bắt buộc tự chọn không?

### Bài D — Phone model M

Một model M có 250 DAU v460 và 30 user-perceived crashes. Tính rate và so với ngưỡng 8% per-phone model. Có thể bỏ qua nếu aggregate toàn app chỉ 0,81% không?

### Bài E — Android vitals DAU vs sessions

Một user mở app 12 lần/ngày trên một thiết bị rồi crash 3 lần; một user khác mở trên 2 thiết bị. Mô tả cách Android vitals DAU khác số sessions và crash events.

### Bài F — Crash-free users vs sessions

Crashlytics theo giả định có 10.000 active installations, 80 bị fatal crash; 40.000 sessions, 160 sessions bị fatal. Tính crash-free users và crash-free sessions. Có thể lấy một số thay số kia không?

### Bài G — Nonfatal storm

Android version v460 báo 10.000 `recordException` nonfatals từ 50 devices, chủ yếu `HTTP_429` khi offline. Có phải 10.000 crashes/10.000 users không? Làm sao giảm noise mà giữ real error monitoring?

### Bài H — Android 10 không có ANR trong Crashlytics

Crashlytics dashboard Android 10 báo 0 ANR, nhưng Play Console Android vitals có ANR. Có phải một nguồn sai không? Kiểm SDK/OS coverage như thế nào?

### Bài I — ANR vs network timeout

Một API request kéo dài 5 giây, nhưng người dùng vẫn cuộn/chạm bình thường. Có gọi đó là ANR? Nếu UI bị block do Room transaction, cần trace gì?

### Bài J — iOS hang khi chọn ảnh

Xcode Organizer Hangs có nhiều main-thread stacks ở decode image, nhưng crash-free users (Crashlytics) là 99,9%. Hệ thống có ổn không? Vì sao?

### Bài K — App Store Connect crashes

Report iOS v460 có 90 crash events và 60 unique devices; Analytics báo 10.000 active devices nhưng chưa chứng minh cùng sampling/cohort. Có được tuyên Apple crash rate chính xác 0,90% không? Làm gì trước?

### Bài L — Apple MetricKit trên iOS 27

Dự án mới target iOS 27 đồng thời hỗ trợ các bản iOS cũ, code hiện dùng `MXMetricManagerSubscriber`. Tài liệu Apple hiện hành khuyên gì và chọn strategy thế nào?

### Bài M — Missing iOS dSYM

App iOS v460 crash, stack chỉ có hex addresses. Team có dSYM của build 459 và muốn dùng tạm. Điều gì sai? Cách xác định file đúng?

### Bài N — Android R8 mapping

VersionCode 460 chỉ crash sau khi minify; QA dùng mapping v459. Phân tích nguy cơ và workflow phù hợp để tái hiện.

### Bài O — Baseline backend confounding

V460 crash tăng ngay khi backend từ API-r45 lên API-r46, nhưng cả v459 cũng bắt đầu có HTTP 500 tăng. Có thể kết luận chỉ mobile code v460 gây lỗi không? Cần segmentation/experiments nào?

### Bài P — Sample nhỏ 0 crashes

Một canary iOS có 100 active users, 0 fatal reports trong 2 giờ. Có thể tuyên 0% rủi ro và rollout 100%? Nêu rule-of-three xấp xỉ nếu 100 independent observations và caveat Apple reporting.

### Bài Q — Per-device sample nhỏ

Một model Android có 5 DAU, 1 user crash. Tỷ lệ là bao nhiêu và ra quyết định thế nào khi chưa có thêm evidence? Nếu có data leak confirmed thì khác không?

### Bài R — Consent và SDK coverage

Sau bản v460, Crashlytics crash-free graph trống do data collection không được bật cho nhiều testers. Có được kết luận app 100% crash-free? Những tín hiệu thay thế hợp lệ là gì?

### Bài S — Security critical không crash

Một note `FN-204` của A bị ghi vào B local DB do callback cũ. Crash-free 100%. Phân loại severity, cần kiểm những nơi nào và có chờ ngưỡng Google không?

### Bài T — Kill switch và ACK

Khi rollout lỗi, backend tắt `sync_enabled`; app cho rằng mọi operation đang QUEUED đã thành ACKED vì worker return success. Đúng hay sai? Thiết kế state nào?

### Bài U — Lost ACK và idempotency

App gửi operation `OP-460`, server ghi thành công nhưng response timeout. Có nên sinh `OP-461` cho cùng logical action để retry? Vì sao?

### Bài V — Chọn rollout mitigation

Android v460 staged 5%, iOS v460 phased update ngày đầu; phát hiện startup crash. Hành động trên hai store giống và khác ở đâu? Người đã cài được rollback không?

### Bài W — 459→461 vs 460→461

V460 đã migrate DB 8→9, v461 sang schema 10. QA chỉ test fresh install v461. Còn thiếu hai đường test và những dữ liệu nào phải giữ?

### Bài X — Độ trễ báo cáo Apple

Một giờ sau v461, App Store Connect/Xcode chưa có crash reports; 40 users mới cài. Giải thích vì sao không thể tuyên incident resolved, đặc biệt với App Crashes Analytics report.

### Bài Y — Kết quả QA và hard blocker

Có 60 test definitions, 40 PASS, 20 NOT_RUN; TC53 (cross-account leak) chưa chạy. Tính execution coverage, pass rate trong số đã chạy và quyết định release đúng.

### Bài Z — Kế hoạch giám sát sau phát hành

Lập **ít nhất 12 bước** để phát hành v461 Android/iOS sau khi v460 có crash/ANR/hang, nonfatal storm và một report data leak. Bao gồm release ID, metrics/source/denominators, privacy controls, rollout halt, backend safe mode, symbols, migrations, cohort segmentation, tester/device tests, SLO/gates, incident communication và closure criteria.

## 39. Đáp án A–Z và cách diễn giải

<details>
<summary>Mở đáp án tham khảo, phép tính và điều kiện kiểm chứng</summary>

- **A:** v459 `80/20.000=0,40%`; v460 `180/12.000=1,50%`. Chênh `1,10 percentage points`, tỉ số `3,75×`. Chỉ là version-associated regression, chưa chứng minh causal; cần cùng time window, device/OS mix, backend deploy và flags.
- **B:** `(80+180)/(20.000+12.000)×100=0,8125%`. Bình quân rates `(0,4+1,5)/2=0,95%` sai cho population unequal. Aggregate đẹp không bù cohort v460 xấu; không tự expand rollout.
- **C:** Cả `1,50%≥1,09%` crash và `0,60%≥0,47%` ANR vượt Play overall bad behavior thresholds. Đây là thresholds **Google Play**; team cần tự định release gates/SLO theo rủi ro, có thể nghiêm hơn, không lẫn với data-loss allowance.
- **D:** `30/250×100=12%`, vượt ngưỡng per-phone-model `8%`. Aggregate chỉ có thể che cohort; phải triage theo affected model, thận trọng với sample và reproduction.
- **E:** Android vitals DAU tính một device-day cho mỗi thiết bị có sử dụng app, không đếm mỗi launch; user một máy mở 12 lần vẫn một device-day. User dùng hai máy cùng ngày tính hai device-days; 3 crash events vẫn có thể chỉ một crash-affected DAU trên thiết bị đó. Sessions tùy SDK.
- **F:** Crash-free users `(1−80/10.000)×100=99,20%`; crash-free sessions `(1−160/40.000)×100=99,60%`. Cả hai có thể đúng và **không hoán đổi**. Firebase metric fatal-only và installation scope không tự tương đương Play user-perceived crash rate.
- **G:** 10.000 là **nonfatal reports**, không phải 10.000 fatal crashes/unique users; thực tế chỉ 50 devices. Aggregate `HTTP_429`, fix backoff/Retry-After, monitor queue age/ACK và preserve drafts. Không report expected offline retry như fatal.
- **H:** Không nhất thiết nguồn nào sai. Crashlytics ANR detection theo tài liệu hỗ trợ Android 11+; Android vitals OS/store coverage khác. Kiểm version, Play vitals ANR traces, SDK build/install base và log/device reproduction trên Android 10.
- **I:** API 5 giây nhưng UI vẫn phản hồi không tự là Android ANR. Nếu Room lock block UI, xem `Input dispatching timed out`/main-thread stack/DB transaction timeline/Perfetto/StrictMode.
- **J:** Không. Crash-free chỉ tính fatal theo Crashlytics, **hang không fatal** có thể ảnh hưởng trải nghiệm nghiêm trọng. Xcode Organizer Hangs/MetricKit main-thread diagnostics và physical-device tests cần độc lập.
- **K:** Không. `90/10.000` là events per active device ratio, không là user crash rate; `60/10.000` cũng chỉ diễn giải khi cohort, privacy opt-in, version, time window khớp. Kiểm Apple report definitions, dSYM, data completeness/delays trước.
- **L:** Trên iOS 27, Apple khuyên dùng **`MetricManager` async sequence API**; `MXMetricManager`/`MXMetricManagerSubscriber` là legacy deprecated. Với iOS cũ, dùng availability/SDK checks và đường legacy hỗ trợ, kiểm compile/runtime từng deployment target.
- **M:** Không dùng dSYM 459 để symbolicate build 460 trừ khi UUID khớp binary — thường không. Lấy đúng Xcode archive/dSYM, so UUID/Bundle ID/build/extension, symbolicate report phù hợp.
- **N:** R8 mapping của mỗi build/variant phải khớp. Dùng CI mapping v460, provider stack trace, build SHA/versionCode, Android device/OS/ABI, reproduce Release-like. Mapping sai có thể đánh lạc hướng root cause.
- **O:** Không. Cả v459 và v460 có `HTTP_500` tăng gợi ý backend API-r46 hoặc flag/config change. So deployment timeline, cohorts/requests, cùng endpoint, thử controlled rollback/flag trong test environment, không suy causation một chiều.
- **P:** Không. `0/100` observed không chứng minh true risk 0; rule-of-three xấp xỉ cận trên 95% khoảng `3/100=3%` **nếu** mẫu độc lập và cùng điều kiện. Trong 2h Apple reports còn trễ/opt-in nên không dùng cận trên này như thực chứng v461 quality.
- **Q:** `1/5=20%` trên mẫu rất nhỏ, ưu tiên reproduce/collect qualified evidence, không suy 20% toàn model. Với confirmed data leak, **hard blocker ngay** bất kể mẫu số.
- **R:** Không. Missing Crashlytics reports do consent/SDK config phải ghi `TELEMETRY_GAP/INCONCLUSIVE`. Kiểm Play vitals/Apple native logs, safe app/backend business metrics, instrumentation controls và device tests; tôn trọng user privacy.
- **S:** `SECURITY/PRIVACY CRITICAL`. Kiểm UI, local DB files/keys/outbox, backend resource authorization, session generation/callback, audit impacted users. Contain/halt theo provider eligibility, không chờ Google crash threshold.
- **T:** Sai. `worker success` hoặc flag pause **không** là server ACK. Phải giữ `LOCAL_SAVED/QUEUED/PAUSED` cho đến verified server ACK (opID/owner/revision) rồi transaction commit; không xóa queue/attachments.
- **U:** Retry cùng **`OP-460`** cho cùng logical action khi backend hỗ trợ idempotency, vì server có thể đã ghi dù response timeout. Sinh ID mới có thể tạo duplicate mutation; xác minh account/session/revision.
- **V:** Android dùng **halt staged rollout** theo Play điều kiện; iOS dùng **pause phased release** nếu active. iOS manual updates vẫn có thể diễn ra, Android fully rolled-out halt có chức năng/ngoại lệ riêng; cả hai **không tự downgrade** users đã update. Dùng backend containment/fix-forward.
- **W:** Test `459→461` (schema 8→10), `460→461` (9→10), và fresh install. Giữ note body/attachments/outbox/server ACK state/account partitions/revision, process death/offline và backend compatibility.
- **X:** Apple daily reports có lag/completeness days, MetricKit daily metrics ~24h và sharing restrictions; 40 active installations ít. Phải chờ window/cohort đủ, kiểm Xcode Organizer/dSYM/consent, vẫn theo dõi security/business; chưa resolved.
- **Y:** Execution coverage `40/60=66,67%`; among executed tests `40/40=100% PASS`; tổng không phải 60/60. TC53 security gate chưa chạy → **BLOCK/NOT_READY** cho rollout, không lấy pass rate bù.
- **Z:** Đáp án mẫu: (1) Incident lead/security owner; (2) record source/installed version/build/track/backend/flag; (3) triage PII/data-loss trước metrics; (4) hold/halt eligible Android and pause iOS phased; (5) backend account isolation & safe sync kill switch preserving queue; (6) redact evidence and respect consent; (7) compare Android vitals DAU vs Crashlytics fatal/nonfatal vs Apple Organizer/Metrics, record windows; (8) segment device/OS/ABI/cohorts; (9) fetch correct R8 mapping/native symbols/dSYM; (10) reproduce crash/ANR/hang and data race using synthetic fixtures; (11) patch root cause and test account/owner/ACK; (12) build signed v461 release artifacts and provenance; (13) test 459→461 and 460→461 plus fresh/low-memory/offline; (14) approve with privacy/security/QA/release owners; (15) provider review + controlled rollout; (16) monitor crash/hang and business SLIs, remaining v460 installs; (17) customer communication and recovery; (18) close only after qualified metrics/evidence/postmortem. Không coi 0 reports giờ đầu là PASS.

</details>

### 39.1. Rubric chấm

Một câu trả lời tốt phải:

1. **Gọi tên source metric** (Android vitals, Firebase, Apple, backend), định nghĩa tử số/mẫu số/window và cohort.
2. Không đổi lẫn DAU, sessions, crash events, installations, active devices hoặc iOS hang với Android ANR.
3. Tính đúng **percentage points, relative increase, weighted aggregate** và tình trạng thiếu sample.
4. Xem data-loss/privacy/account isolation là **hard blocker**, không cần threshold.
5. Có artifact/version/build/OS/backend provenance, symbolication đúng và reproduction bằng synthetic fixtures.
6. Tách **gated store rollout** với **user đã cài**, có mitigation/fix-forward và update compatibility.
7. Nêu negative và positive controls ở **UI, local DB/outbox, server** với account A/B.
8. Phân biệt đã chạy `PASS`, chưa chạy `NOT_RUN`, báo cáo trễ `INCONCLUSIVE` và errors.
9. Tôn trọng consent/privacy và không thêm secrets/PII để tăng telemetry.
10. Không tự gọi STEP 4 writing là Android/iOS production QA hay actual release.

## 40. Checklist trước/sau khi mở rộng một bản phát hành

**A. Release identity, xuất xứ và dữ liệu đo**

- [ ] Có đúng app identity: Android `applicationId`, iOS Bundle ID/Team.
- [ ] Có Android `versionCode/versionName` và iOS marketing version/build number.
- [ ] Có actual installed build, không chỉ tên Git tag hoặc upload status.
- [ ] Ghi track/channel: Play Internal/Closed/Open/Production, iOS TestFlight/App Store.
- [ ] Có source commit SHA, dependency lock, AGP/Kotlin/Xcode/SDK versions, backend deploy.
- [ ] Lưu AAB/APK split provenance, Play public signing certificate, iOS archive/dSYM UUID.
- [ ] R8 mapping/native symbols/dSYM đúng **cùng binary đang crash**.
- [ ] Data source và time window UTC được ghi cùng giá trị KPI.
- [ ] Phân biệt observed install, actual DAU/sessions và rollout eligible target.
- [ ] Không gọi 0 data là 0 errors khi SDK/consent/ingest chưa được xác minh.
- [ ] Có monitoring coverage và delayed-reporting caveats.
- [ ] Có version/OS/device/ABI/locale/feature/backend filters.
- [ ] Không so rate hai versions nếu population/time windows không tương thích.
- [ ] Có baseline v459/affected cohort, không chỉ mức trung bình toàn app.
- [ ] Có source-specific metric definitions trong dashboard/runbook.

**B. Android crash và ANR**

- [ ] Android vitals **crash**, **user-perceived crash**, **multiple crash** được phân biệt.
- [ ] Android vitals **ANR**, **user-perceived ANR** và **multiple ANR** được phân biệt.
- [ ] Mẫu số Android vitals dùng DAU theo **thiết bị/ngày**, không dùng sessions.
- [ ] Ngưỡng bad behavior Play crash **1,09% overall / 8% phone-model** được hiểu đúng tại thời điểm áp dụng.
- [ ] Ngưỡng bad behavior Play ANR **0,47% overall / 8% phone-model** được hiểu đúng.
- [ ] Không áp thresholds phone model cho mọi Wear OS case.
- [ ] Android 10 thiếu Crashlytics ANR không tự đồng nghĩa không có ANR thực.
- [ ] Crash Java/Kotlin vs native `SIGSEGV`/`SIGABRT` được phân biệt.
- [ ] R8/ProGuard mapping theo versionCode/variant được lưu.
- [ ] NDK native symbols theo build/ABI được lưu nếu có native code.
- [ ] ANR traces xét UI thread/lock/I/O/binder/network đúng context.
- [ ] Reproduce bằng release-like/Play-delivered artifact nếu signing/splits liên quan.
- [ ] Kiểm startup crash, foreground service, camera/location permission và outbox.
- [ ] Android vitals analytics có thời gian báo cáo/độ phủ và sample size rõ.

**C. iOS crash, hang và MetricKit**

- [ ] App Store Connect crashes count khác unique devices và active devices.
- [ ] App Store diagnostics cần chú ý user sharing/privacy thresholds.
- [ ] Không lấy iOS crash events chia downloads để tạo crash-free rate.
- [ ] Xcode Organizer **Crashes** và **Hangs** được theo dõi riêng.
- [ ] Watchdog/jetsam/thermal/app extension termination được phân biệt với crash code.
- [ ] Xcode archive/dSYM UUID khớp iOS build và framework/extension.
- [ ] Đã kiểm TestFlight vs App Store reports, OS/device/version.
- [ ] Đã hiểu MetricKit daily metric reports ~24h và diagnostic availability.
- [ ] API iOS 27 **`MetricManager`** mới được xem xét khi target phù hợp.
- [ ] Legacy `MXMetricManager`/`MX*Payload` deprecated được quản lý bằng availability/migration plan.
- [ ] Không copy ngưỡng Google Play 1,09%/0,47% thành Apple policy.
- [ ] SwiftUI/MainActor blocking, image decode, URLSession/DB và memory pressure được test.
- [ ] Dữ liệu không xuất hiện sau 1 giờ được ghi `INCONCLUSIVE` nếu sample/delay chưa đủ.

**D. Crash SDK, app telemetry, privacy và business SLIs**

- [ ] SDK Crashlytics hoặc công cụ được chọn có version/collection policy phù hợp.
- [ ] Fatal crashes tách nonfatal exceptions và ANR; crash-free charts không được dùng như nonfatal metric.
- [ ] Crash-free **users** và **sessions** cùng provider được tính đúng mẫu.
- [ ] Nonfatal expected network retry không spam exception/event limits.
- [ ] Custom keys chỉ có error codes/feature/version/phase allowlisted.
- [ ] Không log raw email, GPS, note body, media URL, payment token hoặc credentials.
- [ ] Identifier hashing không tự được xem là ẩn danh.
- [ ] Consent/opt-out/Data safety/App Privacy declarations và retention được kiểm.
- [ ] SDK user identity/correlation được clear/reset an toàn khi logout theo policy.
- [ ] Có monitoring coverage counter để nhận biết ingest pipeline chết.
- [ ] Local note/draft được kiểm giữ sau process death/restart/offline.
- [ ] Outbox `QUEUED` không được đánh dấu `ACKED` trước valid server ACK.
- [ ] Idempotent operation IDs được giữ khi retry lost ACK.
- [ ] Logout A/login B không ghi A data sang B ở UI, DB, backend.
- [ ] Backend authorization và tenant boundaries được kiểm độc lập client.
- [ ] Lỗi IAP/entitlements hoặc permission/sensor misuse được theo dõi ngoài crash charts.
- [ ] API request rates/5xx/401/403/409/429/timeout được segment theo mobile version.
- [ ] Server deploy ID/feature flag snapshots được ghi để phân biệt regression nguyên nhân.

**E. Alerts, response và rollout controls**

- [ ] SLO release nội bộ có name, numerator/denominator, window/sample confidence.
- [ ] Threshold Google Play và internal stop gates được ghi tách biệt.
- [ ] Có immediate hard gate cho security/privacy/data loss (không dựa %).
- [ ] Có per-device/OS cohort alerts, không chỉ aggregate.
- [ ] Có data freshness/coverage alerts khi SDK/Apple/Play reports trễ/mất.
- [ ] Alerts được dedupe, có owner/escalation/severity và link runbook.
- [ ] Biết khi nào **halt staged** hoặc **fully rolled-out** trên Play theo eligibility.
- [ ] Biết iOS phased release pause không ngăn mọi manual downloads.
- [ ] Không coi halt/pause là gỡ binary đã cài.
- [ ] Có backend safe kill switch và offline behavior không xóa draft.
- [ ] Có incident communication plan cho người bị ảnh hưởng và support.
- [ ] Có versioned hotfix v461, test migrations `459→461` và `460→461`.
- [ ] Có negative/positive device tests về account/session/permissions/offline.
- [ ] Có reviewer/QA/privacy/security release owner approvals phù hợp.
- [ ] Đã xác minh bản mới được cài trên device và provider status thực.

**F. Verification, closure và tính trung thực**

- [ ] Sau v461, theo dõi cả số active users còn v460 và incident impact tồn đọng.
- [ ] Đánh giá metric cùng version/cohort/window/reporting lag, không chỉ “1h 0 report”.
- [ ] Có evidence issue count, affected users, backend correctness và data recovery.
- [ ] Đã kiểm local DB/attachment/outbox preservation trong quá trình cập nhật.
- [ ] Không tuyên “resolved” chỉ vì app store báo Published.
- [ ] `NOT_RUN`/`BLOCKED_ACCESS`/`INCONCLUSIVE`/`WAITING_FOR_PROVIDER` tách khỏi PASS.
- [ ] Có source SHA, artifact IDs, telemetry definitions và changelog trong incident record.
- [ ] Root cause, contributing factors, prevention actions, owners và thời hạn postmortem được ghi.
- [ ] Bản STEP 4 này chưa được coi là STEP 6 Content QA hoặc real Android/iOS build/device/provider test.

## 41. Runbook giám sát và xử lý sau phát hành

### 41.1. Android user-perceived crash tăng bất thường trên v460

1. Kiểm nguồn **Android vitals** đang hiển thị user-perceived crash rate hay any crash rate.
2. Ghi package/versionCode/Play track, cửa sổ UTC, DAU, crashed DAU, affected device/OS cohort.
3. So với baseline v459 cùng định nghĩa và window, tính pp và relative increase.
4. Kiểm bad behavior thresholds current, nhưng cũng xét **internal gate** và startup critical flows.
5. Nếu ảnh hưởng đáng kể, giữ/halt staged rollout theo provider eligibility và owner; không ép update đã cài quay lại v459.
6. Thu stack trace đúng version và R8 mapping/native symbols; so app code/SDK/flag/backend changes.
7. Reproduce bằng release-like build trên affected device, dùng synthetic data.
8. Fix-forward v461, test v459→461/v460→461, login/permissions/offline.
9. Quan sát crash rate v461 theo report freshness và remaining users v460; chỉ đóng khi issue có outcome evidence.

### 41.2. Android ANR tăng nhưng Crashlytics không có issue

1. Kiểm **Android vitals ANR**, user-perceived type `Input dispatching timed out` và affected OS.
2. Nếu Android 10 trở xuống, nhớ Crashlytics ANR reporting có hạn chế coverage theo docs; không suy 0.
3. Thu OS traces/main thread/lock stacks/Perfetto/Room profiling trong điều kiện được phép.
4. Tìm DB lock, synchronous file/image decode, network on main, SDK startup hoặc binder calls.
5. Kiểm WorkManager transaction/CPU contention, không tự kết luận worker đúng vì dùng `Dispatchers.IO`.
6. Sửa short-transaction/async policy, tránh giữ lock qua network await; không đổi UI để che freeze.
7. Test release-like low-RAM/slow-storage/large-draft/offline scenarios, đọc ANR traces.
8. So user-perceived ANR DAU v461 sau report window và user feedback; không chỉ xem thread test PASS.

### 41.3. Android và iOS crash-free metrics mâu thuẫn

1. Ghi hai metric sources đúng tên: Play user-perceived DAU vs Firebase crash-free users/sessions.
2. So **version/build, package, time window, platform, install base, crash type**.
3. Kiểm Firebase SDK/version, fatal-only definition, collection/consent/batching và platform OS coverage.
4. Kiểm provider store reports có opt-in/privacy/data latency và device model differences.
5. Không lấy inverse một rate thay rate kia nếu numerator/denominator không tương thích.
6. Tạo dashboard hiển thị các metric cạnh nhau với **metadata/definitions** chứ không hòa vào một số.
7. Dùng reproducible crash trên **test build/consented test device** để kiểm pipeline, không gây crash trên user thật.
8. Nếu coverage gap chưa được giải thích, báo `INCONCLUSIVE` và giữ release decision cẩn thận.

### 41.4. iOS App Store báo ít crash nhưng người dùng phàn nàn hang

1. Xác định Bundle ID, build number, App Store vs TestFlight và affected device/OS.
2. Mở **Xcode Organizer Hangs**, không chỉ Crashes; kiểm sampled main-thread backtraces.
3. Kiểm MetricKit payload/reporting, API legacy vs iOS 27 availability và user sharing.
4. Xác định vấn đề image decode, MainActor blocking, SwiftUI layout, database transaction, locks.
5. Phân biệt watchdog/jetsam với normal crash; cần thêm device logs nếu Organizer không có.
6. Reproduce cùng attachments, low-memory, permission/foreground/background và OS conditions.
7. Fix/tối ưu trên build 461; giữ exact archive/dSYM UUID và XCTest/performance regression.
8. So hang diagnostics/UX sau reporting window; crash-free 99,9% không chứng minh app responsive.

### 41.5. Crash report iOS chỉ hiện địa chỉ hex

1. Thu crash report `.ips` và header: Bundle ID, OS, device, build, crashing thread.
2. Kiểm Xcode archive/dSYM cho **đúng build 460**, không dùng 459 chỉ vì marketing version giống.
3. So UUID từ binary report và dSYM; nếu app extensions/frameworks, lấy symbols của chúng.
4. Xác định App Store/TestFlight distribution path và retained build artifacts.
5. Symbolicate qua Xcode supported tools hoặc Organizer; dùng read-only report data an toàn.
6. Kiểm root cause signal/exception/termination, không coi hex frames là bằng chứng lỗi Apple.
7. Bổ sung CI lưu/upload symbols theo chính sách bảo mật.
8. Tạo test sau fix và xác minh build 461 symbolication ngay trong release QA.

### 41.6. Nonfatal storm khi mạng kém

1. Lọc Crashlytics `nonfatal`, không cộng vào fatal crash count.
2. Tính distinct installations/users, events, error codes và time window, không suy 10.000 = 10.000 users.
3. Xác định `HTTP_429`/timeouts có expected retry behavior không.
4. Kiểm Retry-After, exponential backoff, unique WorkManager queues và iOS background scheduling.
5. Giữ local draft/outbox và stable operation ID; không đánh dấu ACK vì worker success.
6. Giảm telemetry cardinality: aggregate/coalesce expected retryables, record meaningful errors.
7. Kiểm backend auth/session/owner và idempotency với lost ACK/duplicate request.
8. Theo dõi P95 outbox age, server ACK correctness và noise cost trên build tiếp theo.

### 41.7. User A thấy dữ liệu A trong tài khoản B sau logout/login

1. Xếp **SECURITY/PRIVACY incident**, bất kể crash/ANR rates; hạn chế rollout theo quyền.
2. Ngăn unsafe backend mutations, cân nhắc safe kill switch giữ pending outbox và xác thực.
3. Dùng synthetic reproduction A→B; kiểm local DB, cache, attachments, outbox, UI.
4. Kiểm repository transaction owner/session-generation tại **commit**, không chỉ check trước `await`.
5. Backend phải từ chối token B ghi resource A; audit affected scope với quyền bảo mật.
6. Thu evidence đã redact, không ghi raw notes/GPS/refresh tokens vào Crashlytics/issue.
7. Sửa code/migration trên build 461, có negative A→B và positive legitimate B tests.
8. Theo quy trình privacy/security, hỗ trợ/communication/recovery các users affected; không đóng khi chỉ UI filter đúng.

### 41.8. V460 đã rollout, hotfix v461 gây mất pending operation

1. Freeze expansion và xác định affected installs/backend deploy.
2. Reproduce trên DB fixture có build 460 schema 9, `OP-460` queued và ảnh offline.
3. Xác định migration code 9→10 xóa/đổi ownership/outbox schema ra sao.
4. Không uninstall, clear data, rollback DB schema hoặc “ACK” operations chưa được server xác nhận.
5. Lập backup/recovery theo product data retention và user consent; preserve durable files.
6. Sửa migration và transaction boundaries, test 459→461, 460→461, fresh 461.
7. Kiểm server idempotency/revision, owner A/B và process death/restart.
8. Theo dõi backlog recovery và affected users; data integrity gate độc lập crash-free SLO.

### 41.9. Báo cáo bỗng bằng 0 sau SDK update

1. Kiểm release identity/build/SDK version, recent config changes, collection enablement/consent.
2. Kiểm SDK init và test pipeline bằng synthetic controlled nonfatal/crash trong **test environment**, không production devices.
3. Kiểm network/offline/restart upload behavior và dashboard filter/permissions.
4. Kiểm Android 11+ ANR support và Apple metrics/reporting lag/privacy threshold.
5. Xác định tỉ lệ crash collection coverage và data freshness, không thay thế quyền user bằng auto force-enable.
6. Đối chiếu store-native metrics, backend business SLI và support/customer tickets.
7. Gắn trạng thái `TELEMETRY_GAP`/`INCONCLUSIVE` cho release window chưa đo được.
8. Fix instrumentation qua reviewed build/config, test lại và có monitoring alert cho future ingestion gaps.

### 41.10. Người dùng nói crash chỉ ở một dòng máy

1. Filter version/channel/OS/device model/ABI/RAM tier, xác định số DAU/affected users.
2. Kiểm Google per-model thresholds (với phone), tránh áp chung cho watches/Apple.
3. Compare baseline trên cùng model/OS, not aggregate; sample size và confidence.
4. Lấy stack/native trace đúng symbols và reproducible affected device.
5. Kiểm memory pressure, ABI native libraries, GPU/driver, camera/location/OEM differences.
6. Cân nhắc hold/targeted mitigation/device availability theo supported provider policy.
7. Fix và test trên affected/neighbor models, old OS và low-memory device.
8. Monitor model-specific metric, không đóng chỉ vì overall crash rate đã giảm.

### 41.11. Một lỗi chỉ xuất hiện sau background/foreground

1. Xác định app/platform lifecycle: Android activities/process/WorkManager, iOS scenes/Swift Task/BGTask.
2. Ghi event phase/OS state/version nhưng không log raw photos/credentials.
3. Reproduce background→foreground, offline→online, screen lock và delayed callback.
4. Kiểm stale session/account state, duplicate worker queue, DB migrations, file handle lifetime.
5. Kiểm Android foreground-service/ANR traces hoặc iOS watchdog/hang/cancellation theo OS.
6. Đảm bảo owner guard tại commit và server auth, chứ không chỉ cancel UI callbacks.
7. Test process death and pending outbox restoration; verify no false ACK.
8. Theo dõi per-version lifecycle cohort metrics và user reports, có positive control.

### 41.12. Kết thúc incident sau phát hành v461

1. Xác minh v461 đã được provider publish/eligible và users thực sự cài trên device.
2. Kiểm crash/ANR/hang metrics v461 cùng time window, platform, sample/coverage; chờ data completeness phù hợp.
3. Kiểm outbox age, server ACK integrity, account isolation, privacy and payment critical SLIs.
4. Xác định còn bao nhiêu users ở v460 và họ có backend mitigation/support không.
5. Kiểm 459/460 migration data recovery, server compatibility/feature flags.
6. Đảm bảo R8 mapping/native symbols/dSYM cho v461 đã upload/retained.
7. Hợp nhất support feedback, security audit, incident comms và actual affected user impact.
8. Hoàn thành postmortem: timeline, detection gaps, root cause, contributing factors, owners/prevention tests.
9. Đóng incident khi **business + telemetry + user recovery oracles** đạt, không chỉ khi thấy “Published”.
10. Chưa đủ provider reports/sample thì ghi `MONITORING`/`INCONCLUSIVE`, không viết `RESOLVED`.

## 42. Tổng kết: theo dõi phiên bản phải nối **triệu chứng → dữ liệu đúng → hành động → phục hồi**

- **Crash, ANR và hang khác nhau:** Android fatal Java/Kotlin/native crash, OS ANR, iOS crash/hang/watchdog/jetsam và handled business error phải có đường chẩn đoán riêng.
- **Một “crash rate” không đủ:** ghi **provider, numerator, denominator, window, build/version, cohort, collection policy, sample size và reporting delay**.
- **Android vitals** sử dụng **daily active users trên thiết bị/ngày** cho user-perceived crash/ANR, không phải sessions hay events.
- **Google Play stability bad behavior thresholds hiện hành** là crash **1,09% overall/8% phone model** và ANR **0,47% overall/8% phone model**. Đây không là quy định Apple hoặc giới hạn chấp nhận data loss.
- **Firebase Crashlytics crash-free users và crash-free sessions** đo fatal events theo metric/sdk; nonfatal và ANR là luồng riêng, không thể thay Android vitals.
- **Crashlytics ANR Android 11+** có giới hạn OS detection; không thấy ANR của Android 10 trong SDK không chứng minh Android 10 không treo.
- **iOS App Store Connect crashes** có event count, unique devices, opt-in/data-completeness/privacy constraints; không chia events cho downloads rồi gọi user crash rate.
- **Xcode Organizer Hangs** nêu vấn đề main-thread responsiveness, khác crash fatal; jetsam/watchdog có thể cần reports từ device.
- **MetricKit** hỗ trợ daily metrics và diagnostics; trên **iOS 27+**, Apple khuyên API `MetricManager` mới, legacy `MXMetricManager` được đánh dấu deprecated.
- **Symbolication đúng build là bắt buộc:** Android R8/native debug symbols, iOS archive/dSYM UUID, third-party frameworks/NDK/extension nếu có.
- **Lọc theo version/build thực cài**, OS/device model/ABI, channel, account cohorts và backend deployment; chỉ nhìn marketing version có thể lẫn binary.
- **So baseline có kiểm soát:** cùng metric/window/cohort; percentage points khác relative increase, weighted aggregate khác mean of rates.
- **Không thấy events chưa phải không có lỗi:** SDK opt-out, offline, app chưa restart, Apple reports đến trễ, symbols thiếu, sampling thay đổi đều tạo coverage gaps.
- **Release gates là quyết định sản phẩm** có owners/scope/confidence; hard blockers privacy/data corruption phải được xử lý dù crash-free 100%.
- **Nonfatal retry có thể tạo bão logs** mà không có 10.000 affected users; đo retry/backoff/outbox age và dedupe expected errors.
- **App offline-first cần business oracles:** local drafts/attachments durable, pending queue không bị xóa, server ACK đúng owner/operation/revision, account A không rò sang B.
- **Không log PII để debug:** raw note/media/GPS/user identity/tokens không được đẩy vào crash SDK; dùng safe error codes và controlled audit.
- **Halt staged / fully rolled-out Play và pause phased App Store** là containment theo provider/eligibility, không gỡ/downgrade app đã cài.
- **Hotfix fix-forward v461 phải kiểm cả 459→461 lẫn 460→461**, vì người dùng đã qua bản lỗi có schema/outbox state khác.
- **Đóng incident bằng kết quả:** provider build state + crash/ANR/hang qualified trends + backend data integrity + remaining impacted users + support/recovery và postmortem.
- **Bài học này là STEP 4 tài liệu, không phải test execution:** FieldNotes/số liệu/60 ca/26 bài tập/đoạn mã chưa build hoặc triển khai trên Google Play/App Store.

Câu hỏi cuối cho release owner: **“Chúng ta đang thấy lỗi trên đúng binary nào, ở những người/thiết bị nào, có đủ dữ liệu cùng định nghĩa để ra quyết định chưa, đã giữ được dữ liệu của user đã cài bản lỗi chưa, và hotfix mới có bằng chứng bảo toàn state không?”** Nếu thiếu một phần, không được thay bằng lời khẳng định “dashboard đang xanh”.

### 42.1. Tài liệu Android: crash, ANR, chất lượng và bản phát hành

- Android Developers — [Android vitals overview](https://developer.android.com/google/play/vitals).
- Android Developers — [Android vitals: Crashes](https://developer.android.com/google/play/vitals/crash).
- Android Developers — [Android vitals: ANRs](https://developer.android.com/topic/performance/vitals/anr).
- Android Developers — [Android vitals: User-perceived crash rate](https://developer.android.com/games/optimize/vitals/crash).
- Android Developers — [Android vitals: User-perceived ANR](https://developer.android.com/games/optimize/vitals/anr).
- Android Developers — [Diagnose crashes](https://developer.android.com/topic/performance/vitals/crash).
- Android Developers — [Diagnose ANRs](https://developer.android.com/topic/performance/vitals/anr).
- Android Developers — [Perfetto performance tracing](https://developer.android.com/tools/perfetto).
- Android Developers — [StrictMode](https://developer.android.com/reference/android/os/StrictMode).
- Android Developers — [ApplicationExitInfo](https://developer.android.com/reference/android/app/ApplicationExitInfo).
- Android Developers — [Shrink, obfuscate, and optimize your app](https://developer.android.com/build/shrink-code).
- Android Developers — [Sign your app](https://developer.android.com/studio/publish/app-signing).
- Android Developers — [Version your app](https://developer.android.com/studio/publish/versioning).
- Android Developers — [Android App Bundle](https://developer.android.com/guide/app-bundle).
- Android Developers — [Build variants](https://developer.android.com/build/build-variants).
- Android Developers — [Android Studio logcat](https://developer.android.com/studio/debug/logcat).
- Android Developers — [Room persistence library](https://developer.android.com/training/data-storage/room).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- Android Developers — [Runtime permissions](https://developer.android.com/training/permissions/requesting).
- Android Developers — [Android privacy and security](https://developer.android.com/privacy-and-security).
- Android Open Source Project — [Diagnose native crashes](https://source.android.com/docs/core/tests/debug/native-crash).
- Google Play Console Help — [Release updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149).
- Google Play Console Help — [Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429).
- Google Play Console Help — [Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348).

### 42.2. Firebase Crashlytics: metrics, nonfatal và ANRs

- Firebase — [Understand Crashlytics crash-free metrics](https://firebase.google.com/docs/crashlytics/crash-free-metrics).
- Firebase — [Crashlytics troubleshooting and FAQ](https://firebase.google.com/docs/crashlytics/troubleshooting).
- Firebase — [Customize Android crash reports](https://firebase.google.com/docs/crashlytics/android/customize-crash-reports).
- Firebase — [FirebaseCrashlytics Android SDK reference](https://firebase.google.com/docs/reference/android/com/google/firebase/crashlytics/FirebaseCrashlytics).
- Firebase — [Get started with Crashlytics for Android](https://firebase.google.com/docs/crashlytics/get-started?platform=android).
- Firebase — [Get started with Crashlytics for Apple](https://firebase.google.com/docs/crashlytics/get-started?platform=ios).
- Firebase — [Understand issues and trends in Crashlytics](https://firebase.google.com/docs/crashlytics/understand-issues).
- Firebase — [Customize Crashlytics reports on Apple platforms](https://firebase.google.com/docs/crashlytics/ios/customize-crash-reports).

### 42.3. Apple: App Store Connect, Xcode, MetricKit và privacy

- Apple Developer — [MetricKit](https://developer.apple.com/documentation/metrickit).
- Apple Developer — [Track performance by app state using MetricKit](https://developer.apple.com/documentation/metrickit/track-performance-by-app-state-using-metrickit).
- Apple Developer — [iOS & iPadOS 27 release notes](https://developer.apple.com/documentation/ios-ipados-release-notes/ios-ipados-27-release-notes).
- Apple Developer — [Legacy MXMetricManager (deprecated)](https://developer.apple.com/documentation/metrickit/mxmetricmanager).
- Apple Developer — [Legacy MXMetricManagerSubscriber (deprecated)](https://developer.apple.com/documentation/metrickit/mxmetricmanagersubscriber).
- Apple Developer — [Legacy MXCrashDiagnostic (deprecated)](https://developer.apple.com/documentation/metrickit/mxcrashdiagnostic).
- Apple Developer — [Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs).
- Apple Developer — [Analyzing a crash report](https://developer.apple.com/documentation/xcode/analyzing-a-crash-report).
- Apple Developer — [Adding identifiable symbol names to a crash report](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report).
- Apple Developer — [Analyzing responsiveness issues in your shipping app](https://developer.apple.com/documentation/xcode/analyzing-responsiveness-issues-in-your-shipping-app).
- Apple Developer — [App Store Connect Analytics metric definitions](https://developer.apple.com/help/app-store-connect-analytics/reference/metrics-definitions).
- Apple Developer — [App Crashes analytics report](https://developer.apple.com/documentation/analytics-reports/app-crashes).
- Apple Developer — [App Store Connect Analytics](https://developer.apple.com/app-store-connect/analytics/).
- Apple Developer — [Xcode](https://developer.apple.com/xcode/).
- Apple Developer — [Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases).
- Apple Developer — [Swift Unified Logging](https://developer.apple.com/documentation/os/logger).
- Apple Developer — [User privacy and data use](https://developer.apple.com/app-store/user-privacy-and-data-use/).
- Apple Developer — [App Privacy details](https://developer.apple.com/app-store/app-privacy-details/).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [Swift concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/).

### 42.4. Standards and security verification

- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
- OWASP — [Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
- OWASP — [MASVS storage](https://mas.owasp.org/MASVS/controls/MASVS-STORAGE/).
- OWASP — [MASVS authentication/authorization](https://mas.owasp.org/MASVS/controls/MASVS-AUTH/).
- IETF RFC Editor — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
