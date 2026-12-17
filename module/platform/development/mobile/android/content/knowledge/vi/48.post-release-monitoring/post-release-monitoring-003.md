# Phân biệt lỗi theo thiết bị, API level và bản ứng dụng

## Mục tiêu học tập và bối cảnh

Sau khi đưa ứng dụng Android lên Google Play, đội phát triển nhận được tín hiệu như **crash**, **ANR (Application Not Responding)**, báo lỗi của người dùng, thất bại đồng bộ, hoặc tốc độ khởi động giảm. Nhìn một con số tổng, ví dụ “tỷ lệ crash tăng 1%”, **chưa đủ** để biết cần sửa chỗ nào: lỗi có thể chỉ xuất hiện trên một **dòng thiết bị**, một **phiên bản Android**, một **versionCode mới**, hoặc chỉ xảy ra khi **hai, ba chiều đó giao nhau**.

Bài nằm trong chương **Theo dõi sau phát hành**, có chủ đề trực tiếp **“Phân biệt lỗi theo thiết bị, API level và bản ứng dụng”** thuộc dịch vụ **ANDROID_APPLICATION_DEVELOPMENT**. Ngữ cảnh xuyên suốt là ứng dụng ghi chú **Notes** viết bằng **Kotlin và Jetpack Compose**, ViewModel/StateFlow quản lý UI state, **Room** lưu ghi chú cục bộ, **WorkManager** đồng bộ ngoại tuyến, được kiểm thử, đo hiệu năng rồi phát hành qua Google Play.

Sau bài này, người học có thể:

1. Phân biệt **crash, user-perceived crash, ANR, non-fatal exception, lỗi nghiệp vụ và lỗi hiệu năng**.
2. Chọn nguồn đo đúng: **Android vitals/Play Console**, **Crashlytics nếu tích hợp**, server/backend metrics và feedback người dùng.
3. Hiểu **device model, manufacturer/OEM, Android API level, targetSdk, build fingerprint, versionCode và release track** là những chiều khác nhau.
4. Tính đúng **tỷ lệ người dùng bị ảnh hưởng** theo mẫu số tương ứng, tránh dùng số event thay số user.
5. Lọc lỗi theo **bản ứng dụng → API level → thiết bị** và đảo thứ tự khi cần kiểm tương tác giữa các chiều.
6. Phân biệt **lỗi xuất hiện từ bản mới** với lỗi cũ được quan sát nhiều hơn do rollout hoặc thay đổi tỷ lệ thiết bị.
7. Phát hiện **Simpson's paradox / cơ cấu người dùng thay đổi** khi tỷ lệ toàn bộ cải thiện nhưng từng nhóm lại xấu hơn.
8. Dùng **stack trace, ANR trace, mapping R8, logs đã loại PII** để xác lập giả thuyết gốc.
9. Liên hệ lỗi với **Room migration, WorkManager retries, Jetpack Compose, thay đổi targetSdk và API runtime**.
10. Xác định khi nào **dừng mở rộng rollout**, **fix-forward** hoặc cần điều tra tiếp, không vội loại cả một thiết bị khỏi phân phối.
11. Viết mô hình dữ liệu/report tối thiểu, query tổng hợp có định nghĩa denominator, triển khai instrumentation an toàn.
12. Giải **48 ca độc lập** và **30 câu thực hành có đáp án**, kiểm bằng checklist vận hành sau phát hành.

> **Giả định của bài:** App minh họa là **com.example.notes**, có các bản giả định **versionCode 210** (trước thay đổi) và **211** (ứng viên sau thay đổi). Thiết bị/API, số người dùng và số crash trong ví dụ chỉ là **dữ liệu học tập tạo ra để tính toán**, không đại diện số thực của một ứng dụng. Mọi tài khoản/note ID là giả. Các chính sách, ngưỡng bad behavior và giao diện báo cáo của Google Play có thể thay đổi; hãy kiểm Play Console và tài liệu Android vitals hiện hành trước khi ra quyết định sản phẩm. Bài này không truy cập Play Console riêng của bất kỳ app nào hoặc thực thi release thật.

## 1. Một tỷ lệ crash tổng thể có thể che giấu nhiều câu chuyện

Giả sử sau khi release bản 211, đội thấy:

~~~text
Phiên bản 210: 45 người bị crash / 1.000 active user-device = 4,5%
Phiên bản 211: 15 người bị crash / 1.000 active user-device = 1,5%
~~~

Dễ nói “bản 211 đã giảm lỗi”, nhưng đó **chưa phải kết luận có quan hệ nhân quả**. Nếu bản 211 đến nhiều thiết bị mạnh hơn, còn bản 210 tập trung thiết bị yếu, chênh lệch tổng thể phần lớn có thể do **thành phần tập người dùng**, không phải code nhanh/chắc chắn hơn.

Để tìm nguyên nhân, hỏi liên tiếp:

1. **Lỗi nào?** Crash/ANR cluster, stack trace, exception và giai đoạn app?
2. **Ai bị?** Số người dùng/thiết bị bị ảnh hưởng, mức độ lặp?
3. **Ở bản nào?** versionCode, versionName, artifact, track, rollout cohort?
4. **Trên Android nào?** API 26/29/33/35..., targetSdk app là bao nhiêu?
5. **Trên máy nào?** Manufacturer/model/OEM build, chipset/ABI/RAM/renderer?
6. **Khi nào?** Ngày phát hành, tốc độ phân phối, thời điểm dữ liệu đã hoàn chỉnh?
7. **Tác vụ gì?** Startup, Room migration, mở editor, import ảnh, WorkManager sync?
8. **Bản trước có cùng người dùng/thiết bị không?** Nếu khác, so sánh phải có điều chỉnh.
9. **Có hậu quả dữ liệu/bảo mật không?** Một lỗi 0,1% rò account nghiêm trọng hơn nhiều lỗi UI nhỏ.
10. **Có đủ mẫu để tin không?** Một người trên ba user là 33,3%, không đủ để kết luận toàn bộ dòng máy lỗi.

**Nhóm lỗi đúng là bước đầu của chẩn đoán**, không phải tự động tìm ra root cause.

## 2. Phân biệt các loại tín hiệu sau phát hành

| Tín hiệu | Ý nghĩa | Ví dụ trong Notes | Không nên suy ra |
|---|---|---|---|
| **Fatal crash** | Process dừng vì exception/signal chưa xử lý | Room IllegalStateException khi startup | Tất cả người dùng đều gặp |
| **User-perceived crash** | Crash xảy ra khi người dùng đang tương tác theo định nghĩa vitals | Editor crash trong foreground | Bằng mọi crash ở background |
| **ANR** | App không đáp ứng kịp do thread/scheduling/blocking | Query/IO lâu trên main thread | Bằng crash exception Java |
| **Non-fatal exception** | App ghi nhận lỗi nhưng không làm process crash | File import thất bại đã catch | Nhất thiết là lỗi nghiêm trọng |
| **Lỗi nghiệp vụ** | Kết quả sai nhưng app không crash | WorkManager ACK sai account | Vitals crash tăng mới phát hiện |
| **Lỗi mạng/backend** | Request thất bại hoặc timeout | Sync 429/503, queue pending | Do Android API gây ra |
| **Lỗi performance** | Startup, jank, memory/battery không đạt | Mở danh sách 5 giây trên RAM thấp | Đã ANR theo mọi trường hợp |
| **Feedback/UX** | Khó hiểu/không hoàn thành tác vụ | User không thấy Save khi bàn phím mở | Có stack trace |

**Android vitals** chủ yếu giúp theo dõi chất lượng kỹ thuật được hệ thống ghi nhận trong phạm vi thu thập của Play. Với **lỗi không crash** như đồng bộ trùng ghi chú, bạn cần thêm **instrumentation nghiệp vụ, backend reconciliation và kiểm thử**. Không có crash là điều kiện cần cho độ ổn định, không phải chứng nhận dữ liệu đúng.

### Sơ đồ luồng phân tích

~~~mermaid
flowchart TD
    A["User feedback / Android vitals / Crashlytics / backend"] --> B["Chuẩn hoá time window, version, metric"]
    B --> C["Lọc theo versionCode/track"]
    C --> D["Tách Android API level"]
    D --> E["Tách device model / OEM / ABI"]
    E --> F["So crash/ANR cluster và affected users"]
    F --> G{"Cùng nguyên nhân và đủ bằng chứng?"}
    G -->|Chưa| H["Thu trace, thêm mẫu, kiểm rollout mix"]
    G -->|Có| I["Reproduce trên đúng API + model + build"]
    I --> J["Fix / kiểm hồi quy / rollout decision"]
~~~

Không phải luôn phải lọc theo một thứ tự cứng. Nếu dashboard báo **per-device bad behavior**, bắt đầu từ model đó có thể nhanh hơn; sau đó **cắt theo version/API** để kiểm có phải bug chỉ ở bản mới.

## 3. Nguồn dữ liệu không có cùng phạm vi và mẫu số

### Android vitals trong Play Console

Android vitals lấy dữ liệu từ thiết bị đáp ứng các điều kiện thu thập của Google Play, theo **đồng ý chia sẻ usage/diagnostics**, có thể có giới hạn mẫu và dữ liệu đến chậm. Các breakdown thông dụng bao gồm **artifact (phiên bản app), Android version/SDK, form factor, device model, quốc gia/vùng**; với ANR có thể có **ANR type/activity** tùy metric. Đây là nguồn quan trọng để theo dõi **user-perceived crash rate/ANR rate**, cùng cảnh báo kỹ thuật có thể ảnh hưởng khả năng hiển thị trên Play.

**Daily active user trong các tỷ lệ vitals** gắn với hoạt động của người dùng trên **một thiết bị trong một ngày** theo định nghĩa của Play; một người có hai thiết bị trong cùng ngày có thể đóng góp hai đơn vị active user-device. Một thiết bị có nhiều crash trong ngày không tăng số **người dùng bị ảnh hưởng** theo cùng công thức. Kiểm mẫu số chính thức khi lấy số từ Console/API; không thay bằng installs.

### Firebase Crashlytics (nếu đội đã tích hợp)

Crashlytics có thể cung cấp **issues được gom nhóm, stack traces, số user/session, app version, OS và thiết bị**, cùng alerts cho issue mới, regression hoặc tốc độ tăng nhanh theo cấu hình. Số liệu Crashlytics phụ thuộc SDK đã khởi tạo, cách instrument, coverage consent và định nghĩa dashboard; **không mặc định trùng Android vitals**. App crash trước khi Crashlytics SDK khởi tạo có thể xuất hiện ở vitals nhưng thiếu trong Crashlytics.

### Backend / server telemetry

Có giá trị cho:

- HTTP error/retries và latency của endpoint sync.
- Idempotency key được ACK/lặp/sai phiên bản.
- Lỗi authorization/account workspace trên server.
- Conflict resolution, tombstone/delta cursor và Room/outbox reconciliation.
- Các operation logic sai nhưng **process Android vẫn sống**.

Số request thất bại **không bằng số user bị crash**. Một Worker có thể retry 50 lần và tạo 50 request error ở cùng một device, nhưng Android vitals user-perceived crash rate của ngày đó vẫn có thể là 0%.

### Feedback/support và in-app diagnostic

User có thể báo “ghi chú biến mất” mà không có crash/ANR. Cần **time window, versionCode, Android API, model, loại hành động và mã incident không chứa PII**. Không yêu cầu người dùng công khai nội dung ghi chú, token, database đầy đủ hoặc đường dẫn nhạy cảm.

## 4. Bốn câu hỏi bắt buộc trước khi so hai dashboard

1. **Cùng loại số liệu không?** Crash events, affected active users, crash-free sessions và user-perceived crash rate không tương đương.
2. **Cùng thời gian chưa?** UTC/local date, rolling 7/28 ngày, ngày cuối có thể chưa hoàn chỉnh, chậm đồng bộ giữa nền tảng.
3. **Cùng tập người dùng không?** Android vitals thường chỉ phản ánh thiết bị/bản cài thuộc phạm vi thu thập Play; Crashlytics SDK có tập khác.
4. **Cùng cách lọc không?** versionCode, API, device model, country, track/rollout, online/offline, first launch hoặc upgrade.

Ví dụ: Crashlytics hiển thị **3 crash events trong 100 sessions** thì **event-per-session = 3%** theo phép tính riêng, **không phải** khẳng định 3% active users bị crash theo định nghĩa Play. Có thể cả 3 crashes xảy ra trên **một user**, hoặc app có 100 sessions từ 10 users, khi ấy tỷ lệ user bị ảnh hưởng khác.

**Không cố “làm cho hai công cụ bằng nhau” bằng cách cộng/trừ một hệ số tùy tiện.** Hãy đối chiếu định nghĩa và dùng chúng bổ sung cho nhau.

## 5. Các chiều phân nhóm cần ghi đúng tên

| Chiều | Giá trị ví dụ | Vì sao cần? |
|---|---|---|
| **appVersionCode** | 210, 211 | Xác định binary/upgrade path |
| **appVersionName** | 1.8.0, 1.8.1 | Nhãn dễ đọc; không thay versionCode |
| **artifact/build hash** | AAB build ID/test commit | Tránh gán issue nhầm source revision |
| **track/cohort** | production, closed, internal | Nhóm phân phối và điều kiện dùng có thể khác |
| **Android SDK_INT** | 26, 29, 33, 35 | Framework behavior, permission, lifecycle khác |
| **targetSdkVersion** | 34, 35 | Hành vi OS/policy chịu tác động của bản app |
| **device model** | OEM-A/M1, OEM-B/M2 | Định vị nhóm máy cụ thể |
| **manufacturer/OEM** | OEM-A, OEM-B | Gợi ý custom Android/driver |
| **form factor** | phone, tablet, foldable | Compose/adaptive/insets |
| **ABI/SoC/GPU** | arm64-v8a, chipset X | Native crash/render differences |
| **RAM/memory class** | 3 GB, 8 GB | OOM/background pressure, paging |
| **build fingerprint** | string đặc trưng ROM/build | Phân biệt cập nhật OEM cùng model/API |
| **country/locale/network** | vi-VN, offline, Wi-Fi | Hỗ trợ phân tích khi hợp lệ và có privacy |
| **event time** | UTC timestamp | Ghép với rollout, server incident |
| **issue signature/cluster** | IllegalStateException in DatabaseOpen | Gom triệu chứng, không gộp mọi exception |

**Một device model có nhiều cấu hình** RAM, SoC, ROM, khu vực và phiên bản Android. Vì vậy không thấy “OEM-A/M1” là được kết luận **100% tất cả máy M1 lỗi phần cứng**; cần xem mẫu và tương quan với các chiều khác.

### Device model không phải tên marketing duy nhất

Hai thiết bị cùng tên thương mại có thể là các model identifiers khác nhau; một model identifier cũng có thể có biến thể phần cứng. Khi dùng filter của Play Console, hãy giữ **đúng key/model được báo**, không đổi thành một tên tưởng tượng trong báo cáo kỹ thuật. Nếu phân tích sâu, lưu thêm OEM/SoC/ABI chỉ khi công cụ và chính sách thu thập cho phép.

## 6. Chọn mẫu số đúng: event count, affected users và rate

Giả sử trong **một ngày cụ thể**, trên một model và một version:

~~~text
Active user-device:        2.000
User-device có >=1 crash:    40
Số crash events:            155
Trong đó một user có 50 crashes.
~~~

Tỷ lệ **người dùng bị ảnh hưởng bởi ít nhất một crash**:

~~~text
affected_user_rate
= 40 / 2.000 x 100%
= 2%
~~~

Số sự kiện trên active user-device là:

~~~text
crash_events_per_active_user_device
= 155 / 2.000
= 0,0775 sự kiện/user-device
~~~

Nếu viết 155 / 2.000 = 7,75% rồi gọi đó là **“7,75% user bị crash”** là sai: người dùng có thể tạo nhiều event.

**Hai mẫu số quan trọng:**

- **Tỷ lệ người dùng chịu ảnh hưởng:** unique affected user-device / unique active user-device trong một nhóm/thời gian (theo đúng định nghĩa nguồn).
- **Tỷ lệ sự kiện:** số event / sessions, device-days hoặc exposure đã định nghĩa; không thay cho tỷ lệ người dùng.

**Điều kiện dữ liệu hợp lệ:** affected user-device phải là **tập con của active user-device cùng cohort**, có version/API/device và ngày rõ. Không chia 40 affected trên bản 211 cho 2.000 active của tất cả bản 210+211.

### Những công thức không được áp dụng máy móc

- **Crash-free sessions** có mẫu số session, khác user-perceived crash rate theo device-day.
- **ANR rate** không đồng nghĩa crashed users; user có thể gặp cả crash và ANR.
- **Tổng affected users của nhiều ngày** không nhất thiết bằng distinct users trong cả kỳ: cùng người có thể được tính vào nhiều ngày.
- **Tỷ lệ tổng** phải tính lại từ **tử số và mẫu số** khi phân nhóm không trùng, không lấy trung bình các phần trăm nhóm nếu không tính trọng số.
- **Lỗi non-fatal** được app ghi qua SDK riêng không đồng nghĩa user-perceived crash trong vitals.
- **Không có số vì privacy threshold** là trạng thái thiếu dữ liệu, không phải tỷ lệ 0%.

## 7. Cửa sổ quan sát và tiến độ rollout làm đổi mẫu số

Giả sử app 211 được rollout theo giai đoạn:

~~~text
Ngày D0: 5% người dùng đủ điều kiện
Ngày D1: 10%
Ngày D2: 25%
Ngày D4: 50%
Ngày D7: 100% khi được duyệt tiếp
~~~

Đây là **kế hoạch học tập**, không phải bản rollout đã thực thi. Cơ chế chọn người nhận và tốc độ cài/update thực tế của Play có thể không khớp hoàn toàn phần trăm được cấu hình. **Cohort nhận bản 211 không nhất thiết cùng tỷ lệ API/model với cohort còn ở 210**.

Khi so trước/sau:

1. Ghi **release start time** và các lần tăng/giảm rollout.
2. Xác minh ngày được dùng trong báo cáo **đã có dữ liệu đầy đủ**; Android vitals thường không theo thời gian thực.
3. So tỷ lệ **theo version** và **trong từng nhóm device/API tương đương**.
4. Nếu lấy cùng một ngày, phiên bản cũ và mới có thể phân phối cho nhóm người dùng khác nhau; tránh suy nhân quả.
5. Không tự thay mẫu số cohort bằng **số lượt tải AAB** hoặc “50% rollout” khi không có active user count.
6. Đánh dấu các mốc thay đổi backend/feature flag để không gán toàn bộ spike cho binary.
7. Xem cả **tác động tuyệt đối (affected users)** và **tỷ lệ**, không chỉ percentage đẹp.

**Mốc theo ngày rất quan trọng:** một cảnh báo Crashlytics trong 30 phút và một trung bình Android vitals 28 ngày trả lời **hai câu hỏi khác nhau**. Không so trực tiếp như thể cả hai đo cùng cửa sổ.

## 8. Phân biệt versionCode, versionName, artifact và release track

Một issue xuất hiện trên **versionName=1.8.1** không đủ để định vị nếu nhiều build internal/closed/production dùng nhãn giống nhau. **versionCode** xác định thứ tự gói Android, còn **artifact/build ID** giúp nối binary được cài về commit/dependencies đã build.

Ví dụ:

| Track | versionName | versionCode | Source revision | Room schema |
|---|---|---:|---|---:|
| Production cũ | 1.8.0 | 210 | commit-A | 12 |
| Closed beta | 1.8.1-beta | 211 | commit-B | 13 |
| Production rollout | 1.8.1 | 211 | commit-B | 13 |
| Internal sửa nóng | 1.8.2-i1 | 212 | commit-C | 13 |

Các giá trị là **giả định**; hai track có thể dùng cùng artifact/versionCode theo cơ chế Play và lịch sử phân phối, nhưng không mặc định mọi tester nhận đúng bản mà người phân tích nghĩ.

### Luồng kiểm đúng bản

1. Trong Play Console, xác định **artifact và release status** thực tế.
2. Xác định **versionCode và thời điểm rollout** khi issue phát sinh.
3. Khi có Crashlytics, filter theo **app version/build number**, rồi so issue signature.
4. Đối chiếu App Info/About trong ứng dụng hoặc build metadata an toàn; không dùng tên màn hình để đoán version.
5. Nếu issue chỉ xuất hiện trên 211, kiểm **commit-B**, manifest/targetSdk, Room migration, R8/minify và dependencies so với 210.
6. Nếu issue cũng xuất hiện trên 210, không vội gọi đây là regression 211; có thể là bug tồn tại lâu hoặc rollout mới làm **thành phần user thay đổi**.
7. Nếu bug chỉ ở nhóm **upgrade từ schema 12 → 13**, fresh install 211 có thể PASS; phân chia **upgrade cohort** là chiều bổ sung có ý nghĩa.

**Không tự gán versionCode của một event theo thời điểm báo cáo được nhận**, vì crash có thể phát từ app bản cũ và đến muộn. Dùng metadata gắn với chính event, kiểm ingest delay/clock.

### Rollout cohort và app version khác nhau

Một user nằm trong cohort rollout 25% **chưa chắc đã cập nhật và mở 211 ngay hôm đó**. Các chỉ số cần dựa trên bản **thực sự chạy tại thời điểm lỗi**, không dựa trên “người được gán vào rollout”.

## 9. API level và targetSdk: hai trục dễ quy nhầm

Android **SDK_INT** mô tả OS đang chạy; **targetSdkVersion** là cấu hình ứng dụng nhắm tới hành vi/chính sách nền tảng. **compileSdk** chỉ là API dùng để build. Một bản app mới vừa nâng targetSdk vừa nâng Room/AndroidX có thể khiến bug xuất hiện **chỉ trên API 35**, nhưng cần thiết kế test để biết đó là:

- Chính sách hệ thống mới **khi targetSdk tăng**.
- API framework được gọi **không guard** trên phiên bản cũ.
- Hành vi OEM/driver ở API cụ thể.
- Mới thay **dependency** hoặc logic Kotlin chung cho mọi API.
- Dữ liệu user ở API ấy có lịch sử cài đặt/migration khác.
- Khác biệt **permission** hoặc runtime behavior do user setting.

| Triệu chứng | API ảnh hưởng thường cần kiểm | Giả thuyết cần test |
|---|---|---|
| Notification không hiển thị | API 26+ | Channel ID/importance/app settings |
| Notification bị chặn sau upgrade | API 33+ | POST_NOTIFICATIONS, targetSdk, user choice |
| Save bị navigation bar che | API mới/target mới | Edge-to-edge/window insets |
| App crash gọi API mới | Trên API thấp | Thiếu SDK guard/AndroidX compat |
| Photo Picker URI không đọc được | API/extension/provider | Uri grant/lifecycle, không suy chỉ từ API |
| WorkManager chạy nền chậm | Nhiều API/OEM | Constraints, Doze, battery policy, quota |
| Room migration fail | Bất kỳ API | Schema/path cũ → mới, có thể tập trung ở nhóm upgrade |
| Crash native bitmap/codec | Device+API/ABI | Driver/codec capability, file format/size |

**Bằng chứng API-level:** cùng **versionCode** và **device model** có đủ người ở API X/Y; hoặc cùng **API** có nhiều models; sau đó tái hiện trên thiết bị. Nếu tất cả API 26 đều đến từ một model cũ, **không thể khẳng định nguyên nhân là Android 26 thay vì model ấy** chỉ từ một bảng tổng.

### Phân biệt API với bản vá hệ thống

Hai thiết bị cùng Android API 33 có thể chạy **security patch khác nhau, build fingerprint khác nhau, Google Play system update khác nhau**. Những chênh lệch ấy có thể ảnh hưởng provider, codec, services hoặc background behavior. Khi issue hẹp nhưng API aggregate không giải thích, đối chiếu **OS build/OEM firmware** nếu công cụ có dữ liệu và quyền thu thập.

## 10. Device model, ABI, SoC và form factor

Một lỗi gắn với một **device model** không nhất thiết là “lỗi phần cứng”. Model có thể là biến đại diện cho:

- Chip/GPU/driver khác.
- RAM ít dẫn tới memory pressure, OOM, process recreation.
- OEM ROM giới hạn background Worker hoặc provider permissions.
- Chỉ một model còn chạy Android API cũ.
- Người dùng trên model ấy dùng **app version cũ nhiều hơn** do rollout.
- Dung lượng dữ liệu Room lớn, hệ thống tệp chậm.
- Màn hình foldable/tablet/độ phân giải khác làm Compose layout lỗi.

Thứ tự câu hỏi thường hữu ích:

1. Một model hay nhiều model cùng OEM bị?
2. Một API hay nhiều API **trên chính model đó**?
3. Tất cả app versions hay chỉ 211?
4. Có cùng **ABI/GPU/firmware** không?
5. Issue có liên quan feature dùng hardware (camera/video/biometric) hay chỉ Room/Coroutine?
6. Có mẫu nhỏ/điều kiện phân phối khiến model có 1–2 affected users nhưng tỷ lệ cao không?
7. Có cách repro trên **thiết bị vật lý** giống model/OS/firmware không?

**Emulator API 35** có thể chứng minh một nhánh SDK chạy được, nhưng **không tái tạo cùng OEM battery policy, GPU driver hoặc storage pressure** của một thiết bị thực. Nếu nghi firmware, thu evidence từ máy tương ứng hoặc device lab phù hợp.

### Đừng loại model khỏi Play Device catalog quá sớm

Device exclusion có thể giảm phạm vi ảnh hưởng của **bản cài mới**, nhưng chưa xử lý máy đã cài và có thể gây bất lợi cho người dùng. Quyết định chỉ nên đưa ra khi có bằng chứng lỗi thực sự không khắc phục kịp, đánh giá trade-off/phạm vi, chính sách hỗ trợ và kế hoạch xử lý người đã cài. Nên ưu tiên tìm root cause, patch, fallback hoặc kiểm version-specific fix.

## 11. Quy trình đọc Android vitals: từ tổng quan tới cluster

Tên menu Play Console có thể đổi theo giao diện và tài khoản. Luồng phổ biến hiện nay là:

**Play Console → chọn ứng dụng → Monitor and improve → Android vitals → Crashes and ANRs**.

Một quy trình phân tích thực tế:

1. Chọn **time window** liên quan release, kiểm ngày dữ liệu cuối đã đầy đủ chưa.
2. Ghi **metric** đang xem: user-perceived crash rate, ANR, all crash events hay issue cluster.
3. Xem **overall** để nhận biết mức ảnh hưởng, không kết luận root cause.
4. Filter **artifact/app version 211**; so baseline version 210 trong thời gian/thiết bị phù hợp.
5. Phân theo **Android SDK**. Ghi cả affected users và active users, không chỉ tỷ lệ.
6. Trong SDK nổi bật, phân **device model / form factor**.
7. Mở **Crashes and ANRs issue details/cluster**: exception, stack, ANR type, hoạt động nếu có.
8. Kiểm model đó ở **version 210** hoặc trên API khác để tìm yếu tố khác biệt.
9. Phối hợp **Crashlytics nếu có và backend logs** để tìm evidence chưa thấy từ vitals.
10. Tạo **reproduction matrix** và giao việc với owner, mức nghiêm trọng, build fix.
11. Theo dõi sau khi phát bản sửa đúng **versionCode, API/model cohort**.
12. Nếu người bị ảnh hưởng có nguy cơ mất dữ liệu hoặc rò tài khoản, **ưu tiên xử lý incident** thay vì đợi đủ mẫu thống kê.

Android vitals có những breakdown như **artifact, SDK, form factor, device model, quốc gia**; không phải mọi màn hình hỗ trợ **lọc chéo tự do tất cả trường** hoặc xuất row-level dataset. Nếu UI không cho một giao điểm cần thiết, có thể dựa vào issue details, Reporting API theo quyền sử dụng, Crashlytics hoặc telemetry có consent để bổ sung; **không tự giả Console có một bộ lọc mà nó không hỗ trợ**.

### Ngưỡng bad behavior là tham chiếu, không phải ngưỡng xử lý dữ liệu

Google Play có các **core vitals** và ngưỡng cảnh báo về crash/ANR, có thể ảnh hưởng khả năng hiển thị trên Store. Tài liệu chính thức khi biên soạn bài này nêu các mức cho **user-perceived crash rate** và **ANR rate**, bao gồm ngưỡng tổng và theo model; **hãy kiểm số đang áp dụng ở thời điểm phát hành**, nhất là khi thay đổi loại thiết bị (phone/watch) hoặc Play cập nhật policy.

**Không đợi đến khi vượt ngưỡng Play mới sửa một lỗi P0:** một vụ mất Room database hoặc rò note A→B ở rất ít người vẫn có thể yêu cầu chặn rollout.

## 12. Crashlytics: gom cluster và lọc theo build/device/OS

Khi đã tích hợp Firebase Crashlytics đúng chính sách consent, công cụ hỗ trợ:

- **Issue grouping**: các exception/crash có stack tương đồng được gom lại (không phải một cause chắc chắn).
- **Issue variants**: cùng nhóm issue nhưng stack/context biến đổi, cần xem signature.
- **App version/build**: khoanh vùng regression theo release.
- **OS version/device**: xem phân bố affected users/sessions và clusters nổi bật.
- **Alerts**: issue mới, issue quay lại, tăng nhanh theo version nếu cấu hình phù hợp.
- **Custom keys** nếu cài đặt: trạng thái màn hình/phase/sync và **không chứa PII**.
- **Non-fatal exceptions**: ghi nhận lỗi đã xử lý cho app logic, không biến chúng thành fatal crash.

### Vì sao một issue cluster chưa hẳn là một bug?

Hai lỗi có thể cùng stack entry point (ví dụ repository.loadNotes) nhưng nguyên nhân khác nhau: migration fail ở API thấp, permission error trên provider, database locked do concurrent Worker. Cần xem **caused-by chain, thread, key state, app version, exact exception message đã được sanitise**.

Ngược lại, một bug có thể tạo nhiều cluster vì cùng lỗi dữ liệu dẫn tới crash trong các màn khác nhau. Cần **gom theo root cause sau điều tra**, không xóa grouping kỹ thuật trước khi hiểu.

### Dữ liệu Crashlytics và vitals có thể khác nhau mà không công cụ nào “sai”

- **Crashlytics SDK chưa init** khi app crash ở startup.
- Android vitals có **phạm vi thiết bị được chứng nhận, bản cài qua Play và users cho phép chia sẻ diagnostics**.
- Crashlytics có tập user/session/consent riêng, theo cấu hình app.
- **User-perceived** foreground crash khác total crash và non-fatal của SDK.
- Khác **thời gian báo cáo, timezone, sampling/privacy thresholds**.
- Crashlytics có thể đưa **cảnh báo gần thời gian thực** khi vitals báo theo ngày.

**Tương quan nhiều nguồn hữu ích hơn ép hai số phải bằng nhau.** Dùng cùng issue signature và version/device để kiểm, nhưng khi công bố tỷ lệ phải giữ **định nghĩa của nguồn**.

## 13. Tạo issue fingerprint để không gộp nhầm nhiều lỗi

Một bản ghi lỗi phân tích có thể gồm:

~~~text
Issue fingerprint:
  app: com.example.notes
  versionCode: 211
  type: FATAL_CRASH
  exception: IllegalStateException
  topFrame: NoteDatabase.open
  causeChainSignature: migration-12-to-13
  phase: FIRST_LAUNCH_AFTER_UPGRADE
  apiLevel: 26
  deviceModel: OEM-A/M1
  sampleDateUtc: 2026-12-15
  affectedUserDevices: ... (lấy từ nguồn thật)
  activeUserDevices: ... (cùng filter)
~~~

**Fingerprint là công cụ hỗ trợ phân nhóm, không phải ID người dùng.** Trong production cần tránh include exception message chứa SQL arguments/user title/access token, URI ảnh riêng, user ID hoặc note title. Nếu chọn key **session phase**, giới hạn vào enum hữu hạn thay vì log hàng nghìn tên note/màn hình động.

Một lỗi có cùng topFrame ở bản 210 và 211 có thể vẫn là **regression trong 211** nếu tác động nặng hơn. Phải so **rate trong cohort tương đương**, không chỉ kiểm “có issue mới không”.

### Crash không phải cứ do code chính của app

Stack trace có thể dừng ở Android framework, OEM library, graphics driver hoặc thư viện third-party. Điều đó **không có nghĩa đội app vô can**: một cách gọi API sai có thể kích hoạt lỗi sâu trong platform. Xem call site, thread, thứ tự lifecycle, phiên bản dependency và reproduction trước khi phân trách nhiệm.

## 14. Bảo vệ dữ liệu khi thêm instrumentation

Lỗi hậu phát hành rất dễ khiến team bật logging chi tiết trong lúc áp lực. Với Notes có nội dung cá nhân, **không xuất nội dung ghi chú, token, refresh token, URL bí mật, raw database rows hoặc đường dẫn file cá nhân vào crash keys/logs**.

Gợi ý dữ liệu kỹ thuật có thể thu **khi đúng consent và chính sách**:

| Dữ liệu | Thường hữu ích | Cách hạn chế |
|---|---|---|
| versionCode/build | Bắt buộc phân bản | Số build, không chứa PII |
| Android API/target | Phân nhánh runtime | Integers/labels |
| Device model/ABI | Phân nhóm phần cứng | Dùng SDK/platform aggregates khi có |
| Phase | MIGRATION, EDITOR_SAVE, SYNC_UPLOAD | Enum hữu hạn |
| Room schema version | Biết đường migration | Số version |
| WorkManager retry count | Phân tích retries | Integer đã giới hạn |
| Network state | OFFLINE, METERED, WIFI | Class coarse, không log SSID |
| Error category | SQLITE_BUSY, HTTP_429, PERMISSION_DENIED | Loại lỗi, không log request body |
| Session/account | Cần account scope khi debug | Không đưa raw account ID vào crash keys; dùng trace ID được quản lý quyền |
| Note/attachment | Nhạy cảm | Không log nội dung, raw note ID nếu không cần |

### Play Console và Crashlytics không phải một kho thu dữ liệu tự do

Các SDK analytics/crash reporting, tùy dữ liệu, có yêu cầu consent, quyền riêng tư, truyền tải và Data safety disclosures. Khi thêm event metadata ở phiên bản 211, cần kiểm chính sách và giới hạn retention trước khi bật. **Đừng cố truy danh tính cụ thể của một người dùng từ breakdown aggregate** khi chỉ cần sửa lỗi chung.

### Một bảng tóm tắt incident không chứa PII

~~~text
INC-2026-042 (mã giả)
Status: INVESTIGATING
Metric source: Android vitals + sanitized Crashlytics
Version: 211
Cohort: API 26, OEM-A/M1
Issue: crash on Room migration path
Impact: 20 affected user-devices / 200 active user-devices
Owner: Android data team
Action: pause rollout 211, reproduce and fix-forward
Evidence: anonymized cluster stack + device test
~~~

Đây là **mẫu tình huống học tập**, không phải một sự cố có thật. Khi dữ liệu lộ một model nhỏ, áp dụng chính sách quyền truy cập/ẩn danh thích hợp khi chia sẻ report.

## 15. Ví dụ quan trọng: tổng thể đẹp hơn nhưng từng nhóm đều xấu hơn

Giả sử đây là dữ liệu **giả định trong cùng một ngày, cùng định nghĩa user-device, cùng cách thu thập**. Mỗi bản có tổng 1.000 user-device hoạt động, nhưng cơ cấu thiết bị khác nhau:

| Version | Nhóm thiết bị | Active user-device | Affected user-device | Tỷ lệ |
|---|---|---:|---:|---:|
| **210** | Máy RAM thấp, nhóm L | 900 | 45 | **5,00%** |
| **210** | Máy mạnh, nhóm H | 100 | 0 | **0,00%** |
| **211** | Máy RAM thấp, nhóm L | 100 | 6 | **6,00%** |
| **211** | Máy mạnh, nhóm H | 900 | 9 | **1,00%** |

### Tính tỷ lệ đúng theo version

~~~text
v210:
  Affected = 45 + 0 = 45
  Active = 900 + 100 = 1.000
  Rate = 45 / 1.000 = 4,50%

v211:
  Affected = 6 + 9 = 15
  Active = 100 + 900 = 1.000
  Rate = 15 / 1.000 = 1,50%
~~~

**Nhìn tổng:** bản 211 dường như giảm crash rate **4,50% → 1,50%**, tức giảm **3 điểm phần trăm** và giảm tương đối **(4,50−1,50)/4,50 = 66,67%**.

**Nhìn từng nhóm:**

- Nhóm L: **5,00% → 6,00%**, *tăng 1 điểm phần trăm*.
- Nhóm H: **0,00% → 1,00%**, *tăng 1 điểm phần trăm*.

Tức **từng nhóm đều xấu hơn** nhưng tổng thể lại trông tốt hơn vì bản 211 chủ yếu đến nhóm H vốn có tỷ lệ nền thấp. Đây là ví dụ minh họa **Simpson's paradox** do thay đổi trọng số nhóm.

### Không được rút ra hai kết luận cực đoan

- **Sai A:** “211 tốt hơn 66,67%, promote ngay.” Sai vì từng nhóm tương đương đều tăng.
- **Sai B:** “Code 211 chắc chắn gây tăng crash 1 điểm phần trăm.” Cũng chưa đủ: có thể khác lịch sử dùng/rollout, Android API, ngày, feature flags, user behavior. Quan sát cho thấy **tương quan cần điều tra**, không tự chứng minh nhân quả.

### Cách chuẩn hoá cơ cấu (standardization) để tham khảo

Giả sử chọn cơ cấu cố định **50% L + 50% H** cho cả hai bản. Tỷ lệ điều chỉnh theo trọng số giả định:

~~~text
v210 standardized rate
= 0,5 * 5,00% + 0,5 * 0,00%
= 2,50%

v211 standardized rate
= 0,5 * 6,00% + 0,5 * 1,00%
= 3,50%
~~~

Với **cùng cơ cấu**, tỷ lệ **tăng 1 điểm phần trăm**. Điều này cho thấy cần phân rã trước khi quyết định. **Trọng số 50/50 chỉ là lựa chọn học tập**; với production nên chọn cohort/device distribution có lý do nghiệp vụ, đảm bảo đủ sample và báo phương pháp.

**Không áp dụng standardization để che mẫu nhỏ**: nhóm H ở 210 có 100 active và 0 affected không chứng minh tỷ lệ thực của mọi máy H là 0; cần khoảng tin cậy, nhiều ngày và dữ liệu bổ sung.

## 16. Ví dụ tương tác: API 26 hay chỉ model OEM-A/M1?

Giả sử **chỉ xét version 211**, cùng khoảng quan sát và cùng metric, có dữ liệu giả định:

| API | Device model | Active user-device | Affected user-device | Tỷ lệ |
|---|---|---:|---:|---:|
| 26 | **OEM-A/M1** | 200 | 20 | **10,00%** |
| 26 | **OEM-B/M2** | 200 | 2 | **1,00%** |
| 35 | **OEM-A/M1** | 300 | 3 | **1,00%** |
| 35 | **OEM-B/M2** | 300 | 3 | **1,00%** |

Theo API:

~~~text
API 26 = (20 + 2) / (200 + 200)
       = 22 / 400 = 5,50%

API 35 = (3 + 3) / (300 + 300)
       = 6 / 600 = 1,00%
~~~

Theo model:

~~~text
OEM-A/M1 = (20 + 3) / (200 + 300)
         = 23 / 500 = 4,60%

OEM-B/M2 = (2 + 3) / (200 + 300)
         = 5 / 500 = 1,00%
~~~

**Quan sát nổi bật:** chỉ ô **API 26 × OEM-A/M1** ở mức **10,00%**, trong khi **API 26 × OEM-B/M2 = 1,00%** và **API 35 × OEM-A/M1 = 1,00%**. Tỷ lệ API 26 gộp 5,50% có thể khiến đội sửa nhầm mọi API 26, nhưng dữ liệu cho giả thuyết **tương tác giữa model và API** mạnh hơn.

### Giả thuyết cần kiểm

1. Có phải bug chỉ trên **ROM API 26 của OEM-A/M1**?
2. Phiên bản firmware/security patch/driver nào?
3. Cả bốn ô có **cùng versionCode và cùng user journey** không?
4. Crash cluster ở ô 10% có signature khác ba ô còn lại không?
5. Model M1 trên API 35 có phải cùng biến thể SoC/RAM không?
6. Có khác rollout/độ dài sử dụng hay account state không?
7. Khi chạy bản 210 trên cùng API 26 × M1, tỷ lệ/cluster ra sao?

### Không tự cộng nhầm các tỷ lệ

Tỷ lệ OEM-A/M1 **không** bằng (10%+1%)/2 = 5,5% vì số active ở hai API là 200 và 300. Phải tính **(20+3)/(200+300)=4,6%**. Đây là lỗi phân tích phổ biến khi pivot nhanh bằng spreadsheet mà không giữ numerator/denominator.

### Ma trận cần kiểm lại

~~~text
                       OEM-A/M1      OEM-B/M2
API 26                    10%            1%
API 35                     1%            1%

=> Ưu tiên repro: v211 + API 26 + M1,
   không kết luận toàn bộ API 26 đều lỗi.
~~~

Bảng này **không chứng minh nguyên nhân là driver hay Room**, chỉ xác định cohort cần ưu tiên thu trace.

## 17. Dữ liệu phiên bản có thể thay đổi do người dùng cập nhật không đồng đều

Một bản mới thường đến trước ở nhóm người dùng có update tự động, nhiều bộ nhớ trống, mạng ổn định hoặc device đủ điều kiện, trong khi nhóm khác còn ở bản cũ. Nếu “v211 ít crash” nhưng “v211 chưa tới máy RAM thấp”, đó là **rollout mix**, không tự là fix.

Một phép kiểm:

| Câu hỏi | Hành động |
|---|---|
| v211 có mặt trên model bị lỗi trong v210 chưa? | Filter active users theo version + model |
| Cohort v211 có đủ API cũ không? | Filter version + SDK |
| Có người dùng đã chạy **cùng hành vi** chưa? | So feature usage/cohort nếu có consent |
| Tỷ lệ giảm vì thay server config? | Đối chiếu backend deploy/remote flag timeline |
| Dữ liệu ngày mới nhất có đến đủ? | Kiểm data freshness |
| Lỗi chỉ sau upgrade schema? | Tách first install và update from prior schema |
| v211 có ít session vì user mới cập nhật? | So exposure/time spent, không chỉ DAU |
| Event log trên thiết bị có đúng version? | Dùng versionCode gắn vào event |

**Không so 28 ngày v210 với 2 giờ v211** rồi tự xưng “đã giảm 80%” nếu mẫu/time window khác nhau.

Nếu cần một kết luận đáng tin về thay đổi code, có thể dùng **staged rollout với đối chiếu nhóm tương đương** hoặc controlled experiment khi sản phẩm/hệ thống cho phép, kèm biện pháp giảm nhiễu. Không nhất thiết triển khai A/B experiment phức tạp để xử lý một lỗi crash dữ liệu nghiêm trọng; incident ưu tiên bảo vệ user.

## 18. Phân tích crash cluster đến tận đường gây lỗi

Một stack trace Kotlin giả định:

~~~text
java.lang.IllegalStateException:
  Migration did not properly handle: Notes
at androidx.room.RoomOpenHelper.onUpgrade(...)
at android.database.sqlite.SQLiteOpenHelper.getDatabaseLocked(...)
at com.example.notes.data.NoteDatabaseProvider.open(...)
at com.example.notes.ui.MainActivity.onCreate(...)
~~~

**Đây là stack minh họa**, không phải stack trace thực của một bản AndroidX cụ thể. Nếu cluster tập trung v211, API 26, OEM-A/M1:

1. Kiểm **Room schema version** của v210 và v211.
2. Kiểm **migration path** thực đã cài, không chỉ fresh-install DB.
3. Lấy **schema/DDL** và lỗi cụ thể sau khi đã loại thông tin nhạy cảm.
4. Kiểm migration trên thiết bị phù hợp hoặc thiết bị đại diện.
5. Kiểm user với DB từ version cũ/đường update nhiều bước.
6. Kiểm code làm thay đổi table/index/column semantics.
7. Không dùng **fallbackToDestructiveMigration** tùy tiện cho dữ liệu ghi chú quan trọng để “hết crash”.
8. Dùng migration tests với schema export và fixtures giả.
9. Fix, tăng versionCode và test **upgrade in-place**.
10. So tỷ lệ và signature **sau fix**, đúng nhóm API/model/v211→v212.

### R8/ProGuard và stack trace không đọc được

Release app thường **minified/obfuscated**. Để Crashlytics hoặc Play Console cho stack hữu ích, cần cấu hình **R8 mapping/symbols upload theo công cụ và variant**. Nếu mapping sai version, stack có thể trông mơ hồ hoặc dẫn tới method không khớp. Khi app có mã native, xử lý **native debug symbols** riêng theo NDK/Crashlytics/Play.

**Không tắt minification của production làm “cách sửa lỗi monitoring”** khi vấn đề là thiếu mapping. Điều cần là **mapping đúng artifact và release**, không một bản build khác.

### Lỗi chéo Java/native

Nếu crash do SIGSEGV trong decoder/driver trên một ABI, Java top stack không đủ. Xem native tombstone/symbolication, ABI, model, GPU/codec và input format (đã sanitize), rồi xác minh fallback hoặc bản cập nhật library. Không tự kết luận “cần sửa Room” chỉ vì crash xảy ra sau khi bấm mở note có ảnh.

## 19. ANR: không chẩn đoán như Java exception

ANR thường liên quan **main thread/blocking/scheduling**, đôi khi do Binder, IO, tranh chấp lock hoặc quá tải process. Nó không nhất thiết cung cấp stack exception giống crash. Cần đọc **ANR trace/thread state**, lý do/type, thời gian và các thread liên quan.

Trong Notes:

| ANR symptom | Giả thuyết | Cách xác minh |
|---|---|---|
| Khi bấm Save | Room query/write đồng bộ trên main | Trace main thread, DAO/call path |
| Lúc mở app | SDK/ContentProvider init chặn | Startup trace, profiler, workload |
| Khi load ảnh lớn | Decode bitmap trên main | Frame/CPU trace, image decoder |
| Khi sync bắt đầu | Worker tranh chấp DB lock/CPU | Thread states, Room transaction timing |
| Sau wake từ background | Main thread chờ Binder/service | System trace và lifecycle |
| Sau nâng version | Migration nặng trên startup critical path | Database size/schema, migration test |

**Không tự quy một ANR xuất hiện khi WorkManager chạy là do WorkManager**: có thể UI thread đang chờ một lock mà job nền giữ, nhưng cần trace chứng minh quan hệ blocking.

### User-perceived ANR khác mọi ANR

Core vital **user-perceived ANR rate** theo tài liệu Android hiện hành chủ yếu xét trường hợp ảnh hưởng trực tiếp khả năng tương tác, ví dụ **input dispatch timeout**. Không trộn tổng ANR events của Crashlytics/backend với vitals user-perceived ANR như cùng metric.

### Theo model/API cũng phải kiểm source và cỡ mẫu

Nếu một model có 4 ANRs trên 10 sessions còn model khác 40 ANRs trên 10.000 sessions, hãy kiểm **user affected/session counts, severity và exposure** thay vì chỉ nhìn “model nào có nhiều event nhất”. Một ANR lặp lại trên đúng user có thể tạo nhiều reports, không tương đương nhiều user độc lập.

## 20. WorkManager: rất nhiều lỗi đồng bộ không xuất hiện trong vitals

Ứng dụng offline-first có thể **không crash/ANR**, nhưng ghi chú vẫn không đồng bộ do scheduler, network, account state hoặc server. Những tín hiệu phải phân biệt:

| Signal | Ý nghĩa | Nguồn thích hợp |
|---|---|---|
| WorkInfo.State.ENQUEUED | Work đang chờ chạy theo constraints | WorkManager local/diagnostics |
| RUNNING | Worker đang thực thi | WorkInfo/metrics |
| RETRY | DoResult.retry() + backoff theo policy | Log kỹ thuật đã hạn dữ liệu |
| SUCCEEDED | Worker hoàn thành hợp đồng local | WorkInfo; chưa chắc toàn bộ server business effect |
| FAILED | Work không thành công theo phân loại | WorkInfo/repository |
| HTTP 429 | Backend rate limit | Request telemetry/server |
| HTTP 401/403 | Authn/authz issue | Server + account scope |
| Outbox operation ACK | Server xác nhận idempotency key | Room/server reconciliation |
| Pending queue age | Thời gian operation chưa ACK | Repository aggregate |
| Double application | Một operation được áp dụng nhiều lần | Server idempotency audits |

**Không dùng WorkInfo.SUCCEEDED thay cho “mọi ghi chú đã đồng bộ”.** Worker có thể chỉ xử lý một batch, còn operation khác pending, hoặc lỗi logic đánh dấu success quá sớm. Với mỗi operation cần trạng thái theo **Room outbox + server ACK**.

### Phân nhóm thất bại sync theo API/model/version

- **Chỉ một OEM:** kiểm background restrictions, Doze, battery optimization, WorkManager scheduler/constraints.
- **Chỉ API 33+:** kiểm notification/foreground-service policies nếu Worker thực sự dùng foreground service; đừng giả mọi sync cần POST_NOTIFICATIONS.
- **Chỉ v211:** kiểm worker code, account scope, DI, DataStore flags, Room migration/outbox schema.
- **Một server region:** kiểm backend rollout/network, không quy về Android API.
- **Sau logout/login:** kiểm stale WorkInfo result, sessionGeneration, account/workspace fencing.
- **Chỉ khi DB có 20.000 notes:** kiểm batching, query performance, lock contention.

**Trạng thái UI phải đúng:** SavedLocal/PendingSync có thể hiện dù không có mạng; chỉ nói Synced khi server ACK contract được đáp ứng. Một bug báo Synced sai là **lỗi nghiệp vụ P1/P0 tùy hậu quả**, dù Android vitals crash rate bằng 0%.

### Vòng sự cố WorkManager theo cohort

~~~mermaid
flowchart TD
    A["Pending outbox tăng ở v211"] --> B["Lọc version, API, model, account scope"]
    B --> C{"Có server ACK thật?"}
    C -->|Không| D["Kiểm WorkInfo, constraints, HTTP, retries"]
    C -->|Có| E["Kiểm Room marking/Flow/UI mapping"]
    D --> F["Thu diagnostics không PII, reproduce"]
    E --> F
    F --> G["Fix, test idempotency và account A/B"]
    G --> H["Rollout có kiểm soát và đo lại pending age"]
~~~

## 21. Jetpack Compose: lỗi UI có thể lệch theo thiết bị nhưng không crash

**Crash-free không đồng nghĩa UI usable**. Ví dụ:

- API 35/targetSdk 35: **edge-to-edge** làm Save bị navigation bar che trên một form factor.
- Font scale 200%: nút Save nằm ngoài viewport và không cuộn đến được.
- Tablet/foldable: sau thay posture, selectedNote không còn hoặc content bị hinge che.
- Android thấp: một API framework được gọi trong Composable mà không có guard dẫn tới crash.
- RTL: icon/traversal sai hướng, người dùng bấm nhầm Xóa/Quay lại.
- Một số model: IME/resizing làm mất focus hoặc draft.
- GPU/driver: custom blur/animation gây jank/OOM trên RAM thấp.
- ViewModel collect Flow sai lifecycle làm state cập nhật không hợp lý sau quay nền/foreground.

### Đặt metric và bằng chứng phù hợp

| Loại vấn đề | Đo bằng | Test xác minh |
|---|---|---|
| Crash trong composition | Vitals/Crashlytics stack, version/model/API | Compose instrumented + đúng OS |
| Bị che Save | User feedback, screenshots đã an toàn, UI instrumentation | Window insets/IME trên API/model |
| Font lớn/TalkBack không dùng được | Accessibility test và feedback | TalkBack manual + Compose semantics |
| Scroll jank | Frame metrics/Macrobenchmark/trace | Thiết bị vật lý theo tier |
| State sai sau process death | Manual/instrumented state restoration | ViewModel/SavedState/Room |
| Note sai sau account switch | Business telemetry/integration tests | Repository/WorkManager authorization |

Đừng “sửa” lỗi UI bằng việc **ẩn button trên thiết bị bị lỗi** nếu như vậy khiến người dùng không thể lưu ghi chú. Cần giữ **hành vi cốt lõi** và chọn layout/compat fallback phù hợp.

### Khi một issue vừa có crash vừa có UI regression

Ví dụ thay Compose navigation làm crash trong một số API thấp, trong khi API cao không crash nhưng mất draft khi Back. Đây là **hai biểu hiện có thể cùng vùng code**. Phải có test riêng cho **crash** và **data/UX correctness**, không coi crash rate giảm là đã giải quyết mọi hành vi.

## 22. Ưu tiên incident theo hậu quả, không chỉ theo phần trăm

Khi có 5 issue cùng lúc, đội không thể sửa tất cả ngay. Xếp hạng nên kết hợp **mức nghiêm trọng**, **số người bị ảnh hưởng**, **tỷ lệ trong cohort**, **khả năng tái hiện**, **xu hướng theo thời gian** và **khả năng chặn rollout**.

| Issue (giả định) | Cohort | Dấu hiệu | Quyết định ban đầu |
|---|---|---|---|
| I-A | 211, API 26, M1 | 20/200 user-device crash sau migration | Chặn tăng rollout 211, điều tra migration |
| I-B | 211, API 35, M2 | 3/300 user-device crash trong editor | Lấy stack, theo dõi và repro |
| I-C | 211, mọi API | 2 user báo note A hiện dưới B | **Incident bảo mật**, ưu tiên tối đa |
| I-D | 211, RAM thấp | Startup TTID tăng 120 ms | Chẩn đoán, budget/perf regression |
| I-E | 210, M3 | 1/3 user-device crash | Cỡ mẫu nhỏ, điều tra nhưng không suy toàn model |
| I-F | 211, một locale | Text không đọc được với TalkBack | Bug accessibility, đánh giá task bị chặn |

**I-C có thể cần xử lý khẩn hơn I-A** dù chỉ có hai người báo, vì rủi ro rò dữ liệu tài khoản khác. Không đợi ngưỡng bad behavior của Play để ngăn một vụ rò dữ liệu.

### Một sơ đồ triage

~~~mermaid
flowchart TD
    A["Alert/feedback sau release"] --> B{"Data loss / authz / privacy / critical crash?"}
    B -->|Có| P["Bảo vệ user, cân nhắc dừng rollout/incident"]
    B -->|Không| C["Xác định metric, time window, version"]
    C --> D["Breakdown API x model, numerator/denominator"]
    D --> E{"Có đủ evidence và lỗi tái hiện?"}
    E -->|Không| F["Thu trace/samples, ghi uncertainty"]
    E -->|Có| G["Fix một nguyên nhân, viết regression test"]
    F --> H["Giám sát thêm, có owner và trigger"]
    G --> I["Release code mới, đối chiếu đúng cohort"]
    P --> G
    I --> J["Xác nhận crash/ANR/business state phục hồi"]
~~~

**P0/P1/P2 là nhãn quy trình nội bộ minh họa**, không phải tên mức severity bắt buộc của Google Play. Đội cần định nghĩa P0 theo hậu quả (mất dữ liệu, privacy, không vào app), không theo một ngưỡng tỷ lệ máy móc.

## 23. Rollout: dừng mở rộng không phải rollback dữ liệu

Khi bản 211 gây crash trên một số device/model, Play Console có thể hỗ trợ quản lý **staged rollout** và khả năng **halt/điều chỉnh phát hành** tùy tình trạng release. Điều đó có thể hạn chế **người nhận mới**, nhưng **không tự đưa tất cả máy đã cài 211 về bản 210**.

Một quyết định phù hợp cần:

1. Ghi hiện trạng: **versionCode 211**, rollout percentage, thời gian, nhóm ảnh hưởng, stack và dữ liệu đã bị tác động.
2. Nếu có data loss/security: **kích hoạt incident**, bảo vệ backend và tài khoản trước, không chờ metric hằng ngày.
3. Nếu rollout chưa hoàn tất, xem xét **tạm dừng mở rộng** qua Console phù hợp chính sách.
4. **Không hứa rollback versionCode** cho thiết bị đã nâng; Android package update thường yêu cầu versionCode tăng và Room schema có thể không hỗ trợ downgrade.
5. Chuẩn bị **fix-forward 212** với migration/recovery/idempotency giữ dữ liệu.
6. Test 212 trên **đúng API/model/version upgrade path** và các thiết bị đại diện.
7. Phân phối 212 có kiểm soát, theo dõi số affected **trên bản 212**, không nhầm giảm tỷ lệ do 211 ít active.
8. Giữ incident open cho tới khi đã xử lý **data recovery** nếu có, không chỉ khi crash cluster giảm.
9. Nếu phải loại device model, làm theo đánh giá hỗ trợ/chính sách với kế hoạch cho người đã cài và nêu giới hạn.

### Phân biệt giảm số crash do fix và giảm exposure

Nếu 211 có 20 affected/200 active trên model M1, sau dừng rollout còn 1 affected/10 active, **số affected giảm từ 20 xuống 1** nhưng rate vẫn **10%**. Không gọi đó là fix thành công. Chỉ bản sửa có cohort tương đương và tỷ lệ cải thiện cùng regression tests mới cho bằng chứng.

Nếu một issue trên 211 không còn events sau khi đã dừng mọi người dùng mở bản ấy, có thể chỉ vì **không còn exposure**, không phải root cause biến mất.

## 24. Instrumentation Kotlin: phân loại lỗi có kiểm soát

Ứng dụng cần một hệ thống các **mã lỗi hữu hạn** để phân biệt **Crash, Room migration, WorkManager, Compose UI, Network**. Tránh ghi exception message/raw request body khi có thể chứa dữ liệu ghi chú cá nhân.

~~~kotlin
enum class NotesOperationPhase {
    STARTUP,
    ROOM_MIGRATION,
    EDITOR_SAVE,
    PHOTO_IMPORT,
    SYNC_UPLOAD,
    SYNC_DOWNLOAD,
    VIEW_NOTE,
    NAVIGATION
}

enum class NotesErrorCategory {
    SQLITE_MIGRATION,
    SQLITE_LOCKED,
    LOCAL_IO,
    NETWORK_UNAVAILABLE,
    HTTP_RATE_LIMIT,
    AUTH_DENIED,
    SERVER_CONFLICT,
    UI_STATE,
    UNKNOWN
}

data class SafeDiagnostic(
    val versionCode: Long,
    val apiLevel: Int,
    val phase: NotesOperationPhase,
    val category: NotesErrorCategory
)

fun describeDiagnostic(
    item: SafeDiagnostic
): Map<String, String> =
    mapOf(
        "version_code" to item.versionCode.toString(),
        "android_api" to item.apiLevel.toString(),
        "phase" to item.phase.name,
        "error_category" to item.category.name
    )
~~~

**Đây là mô hình phân loại dữ liệu, không phải plugin telemetry đã hoàn chỉnh**. Khi đưa vào production:

- **versionCode** cần lấy từ artifact/runtime thật hoặc SDK crash reporter, không gắn số 211 thủ công.
- **apiLevel** lấy qua Build.VERSION.SDK_INT.
- **device model** có thể được báo bởi Android vitals/Crashlytics; chỉ bổ sung khi cần và chính sách cho phép.
- **phase/category** chỉ là enum không chứa note title, email hoặc token.
- **Không tự gửi từng request/event tới một máy chủ tùy ý** mà chưa có consent, bảo mật truyền tải, retention, sampling và Data safety phù hợp.
- Một lỗi unknown không có nghĩa người dùng không bị ảnh hưởng; giữ exception trace đã sanitize theo quy trình phù hợp.

### Adapter để phát dữ liệu tổng hợp

~~~kotlin
interface DiagnosticSink {
    fun record(
        value: SafeDiagnostic
    )
}

class NoOpDiagnosticSink : DiagnosticSink {
    override fun record(
        value: SafeDiagnostic
    ) = Unit
}

class NotesErrorReporter(
    private val sink: DiagnosticSink
) {
    fun recordHandledSyncFailure(
        versionCode: Long,
        apiLevel: Int,
        category: NotesErrorCategory
    ) {
        sink.record(
            SafeDiagnostic(
                versionCode = versionCode,
                apiLevel = apiLevel,
                phase = NotesOperationPhase.SYNC_UPLOAD,
                category = category
            )
        )
    }
}
~~~

Ví dụ tạo **interface** để test, không ngầm đòi Firebase. Với Crashlytics, cần chọn SDK/plugin đúng phiên bản, chính sách collection và cách ghi lỗi phù hợp. **Crashlytics custom keys có thể là trạng thái trên instance của SDK, không phải luôn gắn riêng với một sự kiện đồng thời**: không liên tục overwrite một key "phase" dùng chung từ nhiều Worker rồi suy nó là thuộc tính của riêng crash đó. Đối với app có background concurrency, cân nhắc tạo issue/event context theo API được công cụ hỗ trợ, không cố lắp một event-scoped key lên một global state.

### Unit test classifier

~~~kotlin
class NotesErrorReporterTest {

    @Test
    fun syncRateLimitUsesStableCategory() {
        val seen = mutableListOf<SafeDiagnostic>()

        val fake = object : DiagnosticSink {
            override fun record(
                value: SafeDiagnostic
            ) {
                seen += value
            }
        }

        val reporter = NotesErrorReporter(fake)
        reporter.recordHandledSyncFailure(
            versionCode = 211,
            apiLevel = 26,
            category =
                NotesErrorCategory.HTTP_RATE_LIMIT
        )

        assertEquals(1, seen.size)
        assertEquals(
            NotesOperationPhase.SYNC_UPLOAD,
            seen.single().phase
        )
        assertEquals(
            NotesErrorCategory.HTTP_RATE_LIMIT,
            seen.single().category
        )
    }
}
~~~

**Unit test chỉ kiểm phân loại**, không thể chứng minh event đã được gửi thành công, mẫu số của vitals chính xác, hay một crash thật xảy ra ở API 26. Điều đó cần integration/device tests và chính dữ liệu từ nguồn ngoài.

### Khi nào không nên ghi non-fatal cho mỗi retry?

Worker có thể gặp 429 và retry 50 lần. Nếu mỗi lần đều ghi non-fatal exception, Crashlytics sẽ có nhiều events nhưng người dùng có thể không gặp một lỗi cần tương tác. Nên dùng **counter/tổng hợp có sampling, rate limit, chỉ báo state transitions** và **không mở rộng lỗi thông thường thành spam crash dashboard**. Khi Outbox vượt tuổi tối đa hoặc người dùng cần xử lý, nâng severity theo contract.

## 25. Tạo báo cáo cohort bằng aggregate, không trộn denominator

Một mô hình kho dữ liệu đã **tổng hợp và ẩn danh**, được xây từ nguồn có quyền sử dụng:

~~~text
daily_cohort_metrics
  day_utc
  metric_name
  version_code
  api_level
  device_model
  track
  active_user_device_count
  affected_user_device_count
  event_count
~~~

Bảng này giả định **một hàng cho từng cohort rời nhau** theo ngày/metric/version/API/model/track. Bộ xử lý upstream phải xác định affected user-device theo quy tắc của nguồn, không lấy event_count làm affected. Các trường/độ chi tiết được lưu chỉ khi đáp ứng **privacy and retention policy**. Nếu một model nhỏ dưới privacy threshold, giữ trạng thái **SUPPRESSED/NO_DATA**, không biến số thiếu thành 0.

### SQL minh hoạ: tỷ lệ theo version × API × model

~~~sql
SELECT
    version_code,
    api_level,
    device_model,
    SUM(affected_user_device_count) AS affected,
    SUM(active_user_device_count) AS active,
    100.0 * SUM(affected_user_device_count)
        / NULLIF(SUM(active_user_device_count), 0)
        AS affected_rate_percent,
    SUM(event_count) AS events
FROM daily_cohort_metrics
WHERE metric_name = 'user_perceived_crash'
  AND day_utc BETWEEN DATE '2026-12-08'
                  AND DATE '2026-12-14'
GROUP BY
    version_code,
    api_level,
    device_model
ORDER BY affected_rate_percent DESC;
~~~

**Đây là SQL minh hoạ trên bảng aggregate được định nghĩa trong bài**, không phải SQL chạy trực tiếp vào Play Console. Lưu ý:

- **SUM across days** tạo tỷ lệ trên **user-device-days**, không phải distinct users trong cả tuần. Một thiết bị hoạt động 7 ngày được tính bảy lần theo exposure device-day, phù hợp với một số phân tích weighted daily-rate nhưng **khác** distinct 7-day user count.
- Nếu data source cho daily rates nhưng không cho numerator/denominator raw, **không tự dựng ngược affected từ một tỷ lệ đã làm tròn**.
- Nếu cùng user-day bị đếm nhiều lần ở các row track/version do event attribution, cohort không còn rời nhau; phải xác định rule attribution trước khi SUM.
- Nếu suppressed rows bị bỏ, bảng chỉ phản ánh **cohort có đủ dữ liệu**, không phải toàn bộ người dùng. Không nói “0 lỗi ở thiết bị ẩn”.
- Sort theo rate có thể đẩy **1/1=100%** lên đầu; kèm cỡ mẫu/ngưỡng tối thiểu để ưu tiên.
- Không lấy trung bình đơn giản của tỷ lệ các model nếu mục tiêu là overall rate.

### SQL: ưu tiên số affected với guard mẫu nhỏ

~~~sql
SELECT
    version_code,
    api_level,
    device_model,
    SUM(affected_user_device_count) AS affected,
    SUM(active_user_device_count) AS active,
    100.0 * SUM(affected_user_device_count)
        / NULLIF(SUM(active_user_device_count), 0)
        AS rate_percent
FROM daily_cohort_metrics
WHERE metric_name = 'user_perceived_crash'
GROUP BY version_code, api_level, device_model
HAVING SUM(active_user_device_count) >= 100
ORDER BY affected DESC;
~~~

**100 active user-device-days là ngưỡng hiển thị giả định của đội**, không phải privacy threshold chính thức của Play hoặc bằng chứng thống kê hoàn chỉnh. Không bỏ qua cohort nhỏ khi có lỗi privacy/data loss nghiêm trọng; khi ấy quản lý incident theo **evidence khác** với quyền truy cập phù hợp.

### Giữ cả snapshot và source provenance

Trong report cần ghi: metric definition, source, date range/timezone, ingestion timestamp, filters, suppressed/missing cohorts, build/app version, numerator/denominator, công thức tỷ lệ và người tạo report. Một số liệu không có provenance khó tái lập và có thể bị hiểu sai trong quyết định halt release.

## 26. Kiểm chứng giả thuyết bằng test matrix đúng giao điểm

Sau khi khoanh vùng **v211 × API 26 × OEM-A/M1**, đừng chỉ chạy lại trên emulator API 35. Kế hoạch test nên có:

| Môi trường | Vai trò |
|---|---|
| v211 + API 26 + M1 | **Reproduce chính** |
| v210 + API 26 + M1 | Phân biệt lỗi mới/cũ |
| v211 + API 26 + M2 | Kiểm có phải mọi API 26 |
| v211 + API 35 + M1 | Kiểm có phải mọi model M1 |
| v211 + API 35 + M2 | Control |
| v212 fix + API 26 + M1 | Verify sửa đúng cohort |
| v212 fix + API cao/thấp khác | Regression |
| Upgrade 210 → 211/212 trên M1 | Kiểm đường Room migration |
| Fresh install 211 trên M1 | Đối chứng với upgrade |
| Offline/online WorkManager | Kiểm idempotency và account scope |

**Trong mỗi ca phải giữ độc lập**: account/test note, Room schema, backend fixtures, network/permissions và version cài đặt. Không lấy database đã upgrade của ca này làm đầu vào “fresh install” của ca khác. Đặc biệt test migration **cần dữ liệu từ bản cũ**, không thể thay bằng xóa app cài mới rồi nói test nâng cấp đã PASS.

### Bằng chứng của một ca test lỗi

~~~text
Case: REPRO-211-API26-M1-01
Old version (if upgrade): 210
Target version: 211
Device: OEM-A/M1, Android API 26
Firmware: recorded in secure test report
Account: test-user-A (synthetic)
Room: 500 synthetic notes; schema 12 -> 13
Action: update in-place, open Notes Home
Expected: migration succeeds, 500 notes intact
Actual: app crashes with migration issue fingerprint
Status: FAIL
Evidence: sanitized stack + test log + build hash
~~~

Bản fix phải được kiểm bằng một case có điều kiện tương đương trên **versionCode mới**, không tự nâng một lỗi “không xảy ra trên API 35” thành “đã sửa mọi máy”.

### Tests theo tầng

- **Local JVM:** mapper code, DTO/error classifier, logic tính tỷ lệ, policy fallback, dedup.
- **Room migration/instrumented:** schema 12→13, database thật, fixtures note/outbox và rollback.
- **Compose UI:** state SavedLocal/PendingSync/Synced và semantic labels, font/insets.
- **WorkManager integration:** Worker + repository/server fake có kiểm chứng idempotency/owner.
- **Physical device:** API/model/firmware/SoC/driver khi nghi tương thích thiết bị.
- **Post-release monitoring:** theo dõi cohort thật sau fix và quality gate.

**Một unit test tạo input apiLevel=26 không chứng minh thiết bị Android 8 thật có lỗi hoặc đã hết lỗi.** Cần integration/device evidence cho phần platform.

## 27. Ma trận 48 tình huống độc lập

Mỗi mã là **một ca độc lập** với tập dữ liệu, bản cài, API, model, ngày và nguồn telemetry riêng được giả định trong hàng đó. Không cộng dồn quyền truy cập, account, Room state, WorkManager retries, rollout percentage hoặc số người bị ảnh hưởng từ ca trước. Nếu một hàng nêu các thời điểm T0/T1 thì chúng chỉ nằm trong ca ấy.

| Mã | Dữ kiện tình huống | Kết luận/kiểm cần có |
|---|---|---|
| **M01** | 50 crash events từ đúng 1 device-day | Không gọi là 50 users bị crash |
| **M02** | 40 affected trong 2.000 active device-days | Affected rate **2%** |
| **M03** | 155 crash events trên 2.000 active | 0,0775 events/active, không là 7,75% affected |
| **M04** | Một user dùng hai máy trong một ngày | Vitals active có thể tính hai user-devices |
| **M05** | Cùng user có 3 crash trong ngày trên 1 máy | Affected numerator thường chỉ tính một device-day |
| **M06** | Vitals không hiển thị model mẫu nhỏ | Missing/suppressed, không suy ra 0 crash |
| **M07** | Crashlytics hiện 4 events/100 sessions | Không đổi trực tiếp thành user-perceived rate vitals |
| **M08** | App crash trước khi Crashlytics SDK init | Vitals có thể thấy, SDK có thể không thấy |
| **M09** | App cài qua adb, không có dữ liệu vitals | Không kết luận app không crash |
| **M10** | Vitals báo tỷ lệ cho ngày D0 chưa đủ data | Chờ completeness/ghi uncertainty, không tuyên fix |
| **M11** | v210 có 45/1000 active, v211 có 15/1000 active | Tổng v211 1,5%, v210 4,5% nhưng chưa có causal proof |
| **M12** | v210 nhóm L 45/900, v211 nhóm L 6/100 | Nhóm L xấu hơn **5%→6%** |
| **M13** | v210 H 0/100, v211 H 9/900 | Nhóm H xấu hơn **0%→1%** |
| **M14** | Gộp L/H khiến overall giảm dù hai nhóm tăng | Cảnh báo Simpson's paradox/mix shift |
| **M15** | Cơ cấu chuẩn hóa 50/50 với dữ liệu trên | v210 **2,5%**, v211 **3,5%** |
| **M16** | Dữ liệu API 26 có 22/400 affected | Rate **5,5%** trong ví dụ thứ hai |
| **M17** | API26×M1 là 20/200; API26×M2 2/200 | Điều tra giao điểm M1/API26, không đổ mọi API26 |
| **M18** | API35×M1 có 3/300 affected | Rate 1%; M1 không lỗi ở mọi API |
| **M19** | Tổng model M1 có 23/500 | Rate **4,6%**, không lấy trung bình (10%+1%)/2 |
| **M20** | 1 affected/1 active trên model lạ | 100% trong mẫu cực nhỏ, ưu tiên evidence thêm |
| **M21** | Issue chỉ ở v211, cùng API/model | Xem commit/migration/flags và so v210 |
| **M22** | Issue có cả v210 và v211 nhưng v211 rate cao hơn | Có thể regression mức độ, không chỉ “issue cũ” |
| **M23** | Release 211 mới tới 5% users | Không lấy 5% rollout làm active denominator |
| **M24** | Closed 211 và production 210 cùng tên app | Phân biệt versionCode/track/artifact |
| **M25** | v211 targetSdk35, v210 targetSdk34, chỉ API35 bị | Xem policy targetSdk/edge-to-edge và dependency |
| **M26** | API26 chỉ xuất hiện trên duy nhất M1 | Không phân biệt nguyên nhân API vs model nếu thiếu nhóm đối chứng |
| **M27** | Cùng model/API nhưng firmware khác | Kiểm build fingerprint/security patch |
| **M28** | Crash SIGSEGV trên một ABI | Cần native symbols/driver/codec, không chỉ Java stack |
| **M29** | Stack R8 bị obfuscate, mapping bản khác | Đúng mapping của artifact rồi mới phân tích |
| **M30** | ANR main thread chờ Room DB lock | Đọc ANR trace/lock contention, không tìm Java uncaught exception |
| **M31** | Worker ghi HTTP429 50 lần, app không crash | Không nói 50 affected crashed users |
| **M32** | Worker success một batch, outbox khác pending | Không nói toàn bộ Notes đã Synced |
| **M33** | Room commit success nhưng UI báo server Synced | Lỗi nghiệp vụ dù vitals 0% |
| **M34** | A logout, ACK A về khi B login | Kiểm account scope và stale response, P0 nếu lộ note |
| **M35** | Room migration lỗi chỉ sau upgrade v210→211 | Fresh install PASS không bác bỏ migration bug |
| **M36** | Crash lúc nhập ảnh lớn trên một model RAM thấp | Kiểm decode/memory/bitmap và thiết bị thật |
| **M37** | Save bị che trên API35 nhưng không crash | UI/edge-to-edge regression, không đợi vitals |
| **M38** | TalkBack không đọc nút Xóa trên model/API nhất định | Cần test accessibility, không kết luận crash-free |
| **M39** | App thu note title làm Crashlytics key | Vi phạm giới hạn dữ liệu, phải xóa/sửa instrumentation |
| **M40** | Crashlytics global phase key bị Worker khác overwrite | Không quy event theo key concurrency sai |
| **M41** | User-perceived rate tăng dưới ngưỡng Play nhưng có data loss | Ưu tiên bảo vệ dữ liệu, không chờ vượt ngưỡng |
| **M42** | Dừng rollout khiến affected count 20→1, rate vẫn 10% | Exposure giảm, chưa chứng minh fix |
| **M43** | Fix version 212 hết crash trên API35, API26 chưa test | Không báo đã sửa cohort API26 |
| **M44** | Một user mới report P0 trên model có 3 active | Điều tra privacy/data loss dù mẫu rất nhỏ |
| **M45** | SQL cộng daily affected trong tuần | Kết quả là user-device-days, không distinct week users |
| **M46** | Bảng aggregate thiếu các cohort vì privacy | Báo coverage/missing, không tính overall như đầy đủ |
| **M47** | Có code fix nhưng không test Room/outbox correctness | Không promote chỉ vì crash giảm |
| **M48** | Bản 212 đã phát, vitals giảm nhưng Crashlytics còn issue cũ | Kiểm data latency/version/SDK/scope trước khi kết luận |

### Nhóm ma trận theo mục tiêu

- **M01–M10:** metric, nguồn đo, privacy threshold và data freshness.
- **M11–M20:** tỷ lệ theo nhóm, Simpson's paradox, mẫu nhỏ.
- **M21–M30:** version, API/model/firmware, stack và ANR.
- **M31–M40:** WorkManager, Room, UI correctness và data protection.
- **M41–M48:** mức độ ưu tiên, rollout, fix verification và độ tin cậy báo cáo.

### Điều cần ghi khi đánh dấu một ca PASS

~~~text
Case: M35
App old versionCode: 210
App new versionCode: 211
API/device: API 26 / OEM-A M1
Migration: Room schema 12 -> 13
Fixture: 500 notes giả + 10 outbox ops
Action: update in-place, không uninstall
Expected: toàn bộ dữ liệu giữ; app mở không crash
Actual: ... (ghi từ test thật)
Status: PASS / FAIL / BLOCKED / NOT_RUN
Evidence: sanitized stack/db assertions/build ID
~~~

**NOT_RUN là chưa kiểm**, không phải “PASS vì đã chạy trên API 35 tương tự”. Nếu dữ liệu trong vitals không đủ vì privacy aggregation, đó cũng không phải kết quả runtime PASS của model.

## 28. Bài thực hành: phân biệt lỗi theo ba chiều

### Dữ kiện chung và cách đọc

Đội Android quản lý ứng dụng Notes bằng Kotlin/Compose, Room và WorkManager. Ngày đánh giá giả định **2026-12-15**; tất cả con số sau là **dữ liệu tạo để tính toán**, không phải số Play Console thật. Hai phiên bản:

- **versionCode 210:** bản cũ có Room schema 12, targetSdk giả định 34.
- **versionCode 211:** bản mới có Room schema 13, targetSdk giả định 35.
- **versionCode 212:** bản sửa đề xuất, **chưa có số liệu** nếu không nêu khác.
- Crash/ANR dữ liệu được hiểu là **affected user-device-days / active user-device-days trong cùng một cửa sổ**, không lấy events làm numerator.
- Group **L** là máy RAM thấp, group **H** là máy mạnh. Các thiết bị/model và tỷ lệ là giả định.
- Các kịch bản dùng test accounts A/B, mỗi account có **note-42 riêng**; không dùng PII thật.

**Bộ dữ liệu S1 — So sánh tổng và cơ cấu thiết bị (độc lập với S2):**

| Version | Nhóm | Active | Affected crash |
|---|---|---:|---:|
| 210 | L | 900 | 45 |
| 210 | H | 100 | 0 |
| 211 | L | 100 | 6 |
| 211 | H | 900 | 9 |

**Bộ dữ liệu S2 — Chỉ trên version 211, cắt API × model (độc lập với S1):**

| API | Model | Active | Affected crash |
|---|---|---:|---:|
| 26 | M1 | 200 | 20 |
| 26 | M2 | 200 | 2 |
| 35 | M1 | 300 | 3 |
| 35 | M2 | 300 | 3 |

**Không ghép S1 và S2 để tính một “tỷ lệ app 211 chung”** vì hai bộ dữ liệu là hai thí nghiệm độc lập, có tập user khác nhau. Các phần A–E và mỗi câu là **ca độc lập**: không mang account, network, migration, timeout hoặc fix từ câu trước sang câu sau. Nếu một câu có T0/T1/T2, chỉ tính trình tự đó.

### Phần A — Định nghĩa nguồn và tỷ lệ (6 câu)

**A1.** Android vitals báo 40 user-device bị ít nhất một crash trên 2.000 active user-devices trong một ngày. Tỷ lệ affected là bao nhiêu?

**A2.** Có 155 crash events từ cùng cohort của A1, trong đó một user phát 50 events. Vì sao 155/2.000 không phải tỷ lệ affected users?

**A3.** Crashlytics có 3 events trong 100 sessions, Android vitals có một tỷ lệ per-active-user. Có thể so trực tiếp 3% với vitals không? Cần đối chiếu điều gì?

**A4.** Issue xảy ra trước khi Crashlytics init nhưng Android vitals có cluster. Có mâu thuẫn không? Vì sao?

**A5.** Một model có tỷ lệ không xuất hiện vì mẫu bị ẩn theo privacy. Nên nhập 0% hay NOT_AVAILABLE? Có thể coi thiết bị không lỗi không?

**A6.** Đội so tỷ lệ 28 ngày của bản 210 với 2 giờ đầu của bản 211. Nêu ít nhất ba lý do vì sao kết luận code 211 nhanh/ổn định hơn chưa đáng tin.

### Phần B — Simpson's paradox trên S1 (6 câu)

**B1.** Tính tỷ lệ crash tổng của versionCode 210 với mẫu số đúng.

**B2.** Tính tỷ lệ crash tổng của versionCode 211 với mẫu số đúng.

**B3.** Tính tỷ lệ crash của nhóm L trên bản 210 và 211; nhóm L đang tốt hơn hay xấu hơn?

**B4.** Tính tỷ lệ crash của nhóm H trên bản 210 và 211; vì sao không nên chỉ nhìn overall?

**B5.** Chuẩn hóa mỗi version về cơ cấu **50% L, 50% H**. Tính standardized rate của 210 và 211.

**B6.** Dù S1 cho kết quả nào, cần thêm những kiểm tra nào trước khi tuyên bố code 211 là nguyên nhân gây tăng/giảm crash?

### Phần C — Giao điểm API và model trên S2 (6 câu)

**C1.** Tính rate API 26 gộp cả M1 và M2.

**C2.** Tính rate API 35 gộp cả M1 và M2.

**C3.** Tính rate toàn model M1 khi gộp API 26 và 35. Vì sao không lấy trung bình 10% và 1%?

**C4.** Giao điểm nào trong S2 nổi bật nhất? Có đủ chứng minh lỗi do Android API 26 nói chung không?

**C5.** Đề xuất **hai ca đối chứng** để kiểm API và model có phải biến nguyên nhân độc lập hay không, và một ca test bản cũ.

**C6.** Một model chỉ có 1 affected trong 1 active (100%). Có thể xếp model đó là nghiêm trọng hơn M1/API26 có 20/200 (10%) chỉ vì tỷ lệ không?

### Phần D — Định vị lỗi Notes thực tế (6 câu)

**D1.** v211 nâng Room schema 12→13, crash chỉ khi update in-place trên API26/M1. Fresh install v211 PASS. Nên ưu tiên giả thuyết và test gì?

**D2.** WorkManager trả Result.success sau một batch, UI báo “Đã đồng bộ toàn bộ” dù 8 operations còn pending. Đây là loại lỗi nào, Android vitals có nhất thiết tăng không?

**D3.** User A logout, callback ACK của A về sau B login và làm note A xuất hiện ở B. Dù chỉ một báo cáo, nên xử lý thế nào?

**D4.** API35/targetSdk35 có nút Save bị navigation bar che trên một phone, không crash. Chọn nguồn bằng chứng/test và giải pháp về nguyên tắc.

**D5.** ANR tăng trên model RAM thấp sau v211, trace main thread chờ Room lock khi Worker chạy. Cần xem những thành phần nào trước khi đổ lỗi hoàn toàn cho WorkManager?

**D6.** Crashlytics issue stack release bị obfuscate, đang dùng mapping v210 để giải mã v211. Có thể kết luận root cause ngay không? Cần sửa gì?

### Phần E — Quyết định vận hành và báo cáo (6 câu)

**E1.** Một thiết bị API26/M1 có 20/200 affected. Sau khi team dừng rollout 211, còn 1/10 affected. Crash rate đã giảm chưa? Số affected và exposure thay đổi thế nào?

**E2.** Bản 212 đã sửa Room migration theo giả thuyết nhưng chỉ test trên emulator API35. Có thể báo đã sửa crash API26/M1 chưa? Cần test tối thiểu gì?

**E3.** Một issue có tỷ lệ 0,1% nhưng làm rò dữ liệu note của account A sang B. Có nên đợi vượt ngưỡng Google Play mới xử lý không?

**E4.** Đội có bảng SQL cộng affected daily count trong 7 ngày. Có thể gọi tổng đó “số người dùng duy nhất trong tuần” không? Vì sao?

**E5.** Vitals và Crashlytics báo các tỷ lệ khác nhau trong cùng thời điểm. Nêu ít nhất bốn nguyên nhân hợp lý trước khi nói công cụ sai.

**E6.** Hãy soạn một báo cáo ngắn gồm ít nhất 8 trường bắt buộc giúp người khác tái tạo quyết định về v211 và API26/M1, đồng thời không chứa PII.

### Yêu cầu hoàn thành

Mỗi câu phải có **(a) điều kiện và nguồn metric**, **(b) công thức hoặc chứng cứ**, **(c) hành động nếu kết quả bất thường**. Với các câu B/C, ghi **tử số, mẫu số và %**; với D/E, phân biệt **giả thuyết**, **bằng chứng kiểm thử** và **quyết định rollout**. Không cộng dồn các bộ dữ liệu/ca độc lập.

## 29. Đáp án tự đối chiếu và cách lập luận

### Phần A — Nguồn đo và mẫu số

| Câu | Đáp án |
|---|---|
| **A1** | **40/2.000 × 100% = 2,00% affected user-device-days**. Metric/điều kiện phải cùng ngày, cùng nguồn và cùng cohort. |
| **A2** | **155 là số events**, một người có thể tạo nhiều crash. 155/2.000=0,0775 events/active user-device-day; **không phải 7,75% người dùng bị crash**. Numerator affected vẫn 40. |
| **A3** | Không. Crashlytics **3/100 sessions=3% events per session** theo định nghĩa bài, khác tỷ lệ **user-perceived crash / daily active user-device** của vitals. Phải đối chiếu loại metric, time window, users/sessions, consent/coverage và filter. |
| **A4** | Không mâu thuẫn. Vitals có thể thấy crash từ hệ thống trong khi SDK chưa init; mỗi nguồn có phạm vi thu thập khác nhau. |
| **A5** | **NOT_AVAILABLE/SUPPRESSED**, không nhập 0. Thiếu dữ liệu do privacy/coverage không chứng minh máy không lỗi; cần evidence khác hoặc mẫu đủ. |
| **A6** | So sai **time window, độ hoàn chỉnh báo cáo, rollout mix/API/model, exposure và user behavior**, có thể cả backend flags/SDK coverage khác. Chuẩn hóa cửa sổ/cohort và kiểm trace trước suy nhân quả. |

### Phần B — Dữ liệu S1

| Câu | Phép tính/đáp án |
|---|---|
| **B1** | v210 affected **45+0=45**, active **900+100=1.000** ⇒ **45/1.000=4,50%**. |
| **B2** | v211 affected **6+9=15**, active **100+900=1.000** ⇒ **15/1.000=1,50%**. Tổng giảm 3 điểm phần trăm nhưng không tự chứng minh code tốt hơn. |
| **B3** | L v210 **45/900=5,00%**; L v211 **6/100=6,00%**. Nhóm L **xấu hơn 1 điểm phần trăm**, dù tổng app giảm. |
| **B4** | H v210 **0/100=0,00%**; H v211 **9/900=1,00%**. Nhóm H cũng **xấu hơn 1 điểm phần trăm**. Tỷ lệ tổng tốt hơn vì bản 211 có 900/1.000 máy H thay vì 100/1.000 máy H. |
| **B5** | Chọn trọng số 50% mỗi nhóm: v210=**0,5×5%+0,5×0%=2,50%**; v211=**0,5×6%+0,5×1%=3,50%**. Cơ cấu chuẩn hóa cho thấy tăng **1 điểm phần trăm**. |
| **B6** | Cần so cùng **version artifact, ngày, device/API, tính đủ dữ liệu, user journey, Room data, source/metric**, nhiều phiên/cohort, rollout/flags và trace; thiết kế đối chứng hoặc thử nghiệm kiểm soát mới giúp xác định nguyên nhân hơn. |

### Phần C — Dữ liệu S2

| Câu | Phép tính/đáp án |
|---|---|
| **C1** | API26 affected **20+2=22**, active **200+200=400** ⇒ **22/400=5,50%**. |
| **C2** | API35 affected **3+3=6**, active **300+300=600** ⇒ **6/600=1,00%**. |
| **C3** | M1 affected **20+3=23**, active **200+300=500** ⇒ **23/500=4,60%**. Không trung bình (10%+1%)/2=5,5% vì **trọng số nhóm API khác**. |
| **C4** | **API26 × M1 = 20/200=10,00%** là ô cao nhất. Không đủ chứng minh lỗi chung của API26 vì API26×M2 chỉ **2/200=1%**; cần cluster/repro. |
| **C5** | Đối chứng **v211/API26/M2** (cùng API, khác model), **v211/API35/M1** (cùng model, khác API) và test **v210/API26/M1** (cùng giao điểm, bản cũ). Kiểm firmware/data/cùng source metric. |
| **C6** | Không chỉ vì 100%. **1/1** là mẫu cực nhỏ, độ bất định cao; M1/API26 có **20 affected** và 200 active nên có bằng chứng tác động rộng hơn. Vẫn điều tra model 1/1 nếu severity nghiêm trọng. |

### Phần D — Điều tra theo tầng đúng

| Câu | Đáp án |
|---|---|
| **D1** | Ưu tiên **migration 12→13 trên database đã có dữ liệu**, thêm device/API hypothesis. Test update in-place v210→211 với Room fixtures/schema 12, không uninstall; so v210/control, đọc sanitized stack và sửa migration. |
| **D2** | Lỗi **business state mapping**: Worker success một batch không bằng toàn outbox ACK. Vitals **không nhất thiết tăng**; cần Room/outbox/backend assertions và StateFlow UI test. |
| **D3** | Đây là **incident quyền dữ liệu/authorization cực nghiêm trọng**; chặn mở rộng rollout, điều tra stale callback/session generation, isolate account/workspace, server enforcement, kiểm ảnh hưởng và fix-forward. |
| **D4** | Dùng UI test/device feedback về edge-to-edge/WindowInsets/IME, reproduction trên API35+target35 với đúng form factor. Sửa layout để Save **reachable**; crash dashboard không thay UI test. |
| **D5** | Đọc ANR trace main, lock owner, DB transaction scope, Room DAO, Worker concurrency/scheduler, CPU/IO pressure và device RAM; sửa đúng critical path, không tự quy lỗi cho thư viện WorkManager. |
| **D6** | Chưa thể kết luận. Cần **R8 mapping tương ứng chính xác versionCode 211/AAB artifact** (và native symbols nếu có), rồi xem deobfuscated stack/caused-by/reproduce. |

### Phần E — Incident và report

| Câu | Đáp án |
|---|---|
| **E1** | Trước **20/200=10%**; sau **1/10=10%**: tỷ lệ **không giảm**. Affected count giảm **20→1** vì active/exposure giảm **200→10**, chưa chứng minh bug được sửa. |
| **E2** | Không. Cần test **v212/API26/M1** đúng scenario/firmware, migration upgrade in-place từ schema 12, regression API/model khác và theo dõi metric cohort v212 khi có dữ liệu. |
| **E3** | Không. Privacy/data-loss severity được ưu tiên **không phụ thuộc ngưỡng Play**. Bảo vệ người dùng, xem dừng rollout và xử lý dữ liệu/incident ngay. |
| **E4** | Không. Tổng affected trong 7 ngày là **affected user-device-days**, cùng thiết bị có thể đóng góp nhiều ngày; muốn weekly distinct users cần source/identity đủ điều kiện, không suy từ SUM daily. |
| **E5** | Có thể khác **định nghĩa crash vs user-perceived, DAU device-day vs sessions, data collection consent, Play install/certified coverage, SDK chưa init, reporting latency, timezone, sampling/privacy thresholds, filters và track**. Giữ mỗi số đúng nguồn. |
| **E6** | Mẫu report tối thiểu: **issue ID, source, metric+định nghĩa, UTC window+data freshness, versionCode/build, Android API, device model/firmware, numerator, denominator, rate+phương pháp, issue signature/ANR type, affected user journey, evidence đã sanitize, severity, owner, rollout status, hypothesis và next action/verification**. Không có note title/email/token. |

### Tự kiểm tra sau khi đối chiếu

Có **30 câu độc lập**, mỗi câu một điểm cho lập luận đúng, công thức/đơn vị hợp lệ và giới hạn bằng chứng:

- **26–30 điểm:** Phân biệt được số liệu, cohort và giả thuyết; có thể lập incident report.
- **20–25 điểm:** Hiểu nền tảng, cần luyện Simpson's paradox, weighted rate và dữ liệu đến chậm.
- **Dưới 20 điểm:** Đọc lại mục 3–7, 15–16, 22–26 rồi làm lại không đổi dữ liệu.

**Đây là rubric học tập, không phải chứng chỉ phân tích lỗi sản phẩm.** Một dashboard chính xác về tỷ lệ vẫn có thể bỏ sót **data loss/privacy incident** nếu đội không đo correctness.

## 30. Checklist vận hành sau phát hành, tổng kết và nguồn tham khảo

### Xác định dữ liệu và mẫu số

- [ ] Phân biệt crash, user-perceived crash, ANR, non-fatal, lỗi nghiệp vụ và hiệu năng.
- [ ] Xác nhận số liệu từ **Play Console/Android vitals, Crashlytics, backend hay feedback**.
- [ ] Đã ghi metric definition và mẫu số (active device-day, session hoặc request).
- [ ] Không tính crash events như unique affected users.
- [ ] Không gọi SUM affected daily là distinct affected users trong cả tuần.
- [ ] Có time window UTC/timezone và thông tin ngày cuối đã đủ dữ liệu.
- [ ] Có khoảng quan sát baseline và candidate tương đương.
- [ ] Mẫu nhỏ/suppressed được ghi **NO_DATA/NOT_RUN**, không gán 0.
- [ ] Không so tỷ lệ Crashlytics/vitals trực tiếp nếu định nghĩa khác.
- [ ] Không lấy trung bình các group percentages thay weighted total.

### Phân rã ba chiều và các yếu tố gây nhiễu

- [ ] Biết **versionCode và artifact** thật sự chạy tại thời điểm lỗi.
- [ ] Đã ghi track/rollout và ngày tăng rollout.
- [ ] Lọc **versionCode → API → device model** hoặc đảo chiều theo warning nổi bật.
- [ ] Đã kiểm **targetSdk vs SDK_INT**, không trộn compileSdk vào runtime.
- [ ] Có model identifier/OEM, kiểm API/ROM variants khi lỗi hẹp.
- [ ] Nếu cần, kiểm firmware/ABI/RAM/SoC/form factor và user journey.
- [ ] Đã so version cũ trong **cùng cohort** và đối chứng model/API khác.
- [ ] Không coi model + API chỉ xuất hiện cùng nhau là bằng chứng nguyên nhân của một chiều.
- [ ] Đã kiểm khả năng **Simpson's paradox/mix shift** khi overall trend trái subgroup trend.
- [ ] Đã đối chiếu backend deploy, remote flags, session/account/upgrade cohort.
- [ ] Không coi dữ liệu giảm do rollout halt là fix nếu rate không đổi.

### Crash, ANR và instrumentation

- [ ] Có issue signature và **stack/ANR trace** đã được làm sạch PII.
- [ ] Crashlytics/R8 mapping đúng app build; native symbols đúng ABI khi có.
- [ ] Crash trước SDK init được đối chiếu với Android vitals khi có thể.
- [ ] Với ANR, kiểm main thread/blocking/lock và các thread liên quan.
- [ ] Không suy một background slice dài chắc chắn chặn first frame.
- [ ] Có error categories hữu hạn theo Room/Sync/UI để phân tích.
- [ ] Không log note title, nội dung, token, raw URI hoặc account ID nhạy cảm.
- [ ] Đã kiểm data consent, retention, collection policies và quyền xem dashboard.
- [ ] SDK crash/analytics sampling/coverage được mô tả rõ.
- [ ] Không đẩy từng retry HTTP bình thường thành vô số non-fatal events.

### Room, WorkManager và UI correctness

- [ ] Có migration tests khi version nâng Room schema.
- [ ] Test **upgrade in-place**, không thay bằng uninstall/reinstall.
- [ ] Kiểm note/outbox/attachment không mất hoặc nhân đôi sau crash/retry.
- [ ] Kiểm account A/B isolation và stale WorkManager callbacks.
- [ ] WorkInfo success không bị hiểu là mọi operation đã server ACK.
- [ ] StateFlow/UI phân biệt SavedLocal, PendingSync, Synced và NeedsAttention.
- [ ] Có thử offline/online, Doze/constraints và OEM background behavior theo risk.
- [ ] Compose UI/Back/insets, font lớn/TalkBack và adaptive không bị bỏ vì vitals 0%.
- [ ] Có test trên **đúng API/model/firmware khi có bằng chứng đặc thù**.
- [ ] Unit fake API level không được gọi là device reproduction.

### Incident, rollout và xác minh bản sửa

- [ ] Severity xét cả **data loss, authz, privacy, crash/ANR và số affected**.
- [ ] Có owner/incident ID, hypothesis, evidence và hành động tiếp theo.
- [ ] Khi cần, dừng **mở rộng rollout** theo quyền Console, hiểu rằng không tự downgrade máy đã cài.
- [ ] Không coi device exclusion là cách sửa lỗi mặc định.
- [ ] Fix-forward có versionCode mới, test migration/recovery và correctness.
- [ ] Rerun đúng cohort lỗi cùng các thiết bị/API đối chứng.
- [ ] Sau phát bản sửa, theo dõi **cùng metric, cùng subgroup, cùng định nghĩa**.
- [ ] Đã kiểm data freshness/exposure trước kết luận fix.
- [ ] Không đóng incident data loss chỉ vì crash rate về 0.
- [ ] Dashboard/report giữ nguyên numerator, denominator, source và phương pháp.
- [ ] Ma trận **M01–M48** có PASS/FAIL/BLOCKED/NOT_RUN theo bằng chứng thật.
- [ ] Không công bố dữ liệu giả lập của bài như số liệu production.

### Tổng kết

**Phân biệt lỗi theo thiết bị, API level và bản ứng dụng** là cách chuyển từ một cảnh báo tổng quát sang **một cohort đủ cụ thể để tái hiện**. Hãy đọc **nguồn metric, mẫu số và cửa sổ thời gian** trước; xác định **versionCode và rollout**, sau đó cắt theo **Android SDK, model/OEM và các yếu tố cần thiết**. Không dùng một tỷ lệ tổng để kết luận nguyên nhân khi thành phần thiết bị giữa hai bản khác nhau.

**Android vitals** cung cấp bức tranh kỹ thuật có ý nghĩa đối với Google Play nhưng không bao phủ mọi thiết bị/sự kiện. **Crashlytics** (nếu dùng) giúp cluster/alert và debug theo app version/device nhưng có mẫu số và phạm vi khác. **Room/WorkManager/Compose** còn có lỗi nghiệp vụ, dữ liệu và khả năng sử dụng mà không tạo crash. Khi xuất hiện nghi vấn, cần stack/trace/test đúng cohort; khi xác nhận fix, cần kiểm cả **chức năng** lẫn **xu hướng tỷ lệ trên cùng nhóm**.

Câu hỏi điều tra trung tâm là: **“Lỗi gì, xuất hiện trên bản nào, ở API và model nào, có bao nhiêu người bị ảnh hưởng trong đúng mẫu số — và dữ kiện nào chứng minh nguyên nhân cùng bản sửa?”**

### Tài liệu Android, Google Play và Firebase chính thức

- [Android Developers — Android vitals overview](https://developer.android.com/google/play/vitals)
- [Android Developers — Crash metrics in Android vitals](https://developer.android.com/google/play/vitals/crash)
- [Android Developers — ANR metrics in Android vitals](https://developer.android.com/topic/performance/vitals/anr)
- [Google Play Console Help — Monitor your app's technical quality with Android vitals](https://support.google.com/googleplay/android-developer/answer/9844486)
- [Google Play Console Help — View crashes and ANRs](https://support.google.com/googleplay/android-developer/answer/9859174)
- [Google Play Console Help — Technical quality requirements](https://support.google.com/googleplay/android-developer/answer/17492799)
- [Android Developers — Diagnose crashes](https://developer.android.com/topic/performance/vitals/crash)
- [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/vitals/anr)
- [Android Developers — Improve app startup](https://developer.android.com/topic/performance/issues/launch-time)
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview)
- [Android Developers — App quality](https://developer.android.com/docs/quality-guidelines)
- [Firebase Crashlytics — Get started on Android](https://firebase.google.com/docs/crashlytics/get-started?platform=android)
- [Firebase Crashlytics — Default and velocity alerts](https://firebase.google.com/docs/crashlytics/alerts-default)
- [Firebase Crashlytics — Alerts overview](https://firebase.google.com/docs/crashlytics/alerts)
- [Firebase Crashlytics — Customize crash reports](https://firebase.google.com/docs/crashlytics/customize-crash-reports?platform=android)
- [Android Developers — Shrink, obfuscate and optimize](https://developer.android.com/build/shrink-code)
- [Android Developers — Device compatibility](https://developer.android.com/guide/practices/compatibility)
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Offline-first architecture](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Compose performance](https://developer.android.com/develop/ui/compose/performance)
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Edge-to-edge](https://developer.android.com/develop/ui/compose/system/insets)
- [Google Play Developer Reporting API](https://developers.google.com/play/developer/reporting)
- [Google Play Console](https://play.google.com/console/)






