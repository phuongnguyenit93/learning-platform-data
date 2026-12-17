# Đọc pre-launch report và xử lý lỗi cần sửa trước phát hành

**Chương:** Phát hành Google Play  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose. Tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền với WorkManager. Kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
**Phạm vi bài:** Đọc báo cáo **Pre-launch report** trong Google Play Console, xác định mức độ nghiêm trọng của bằng chứng, tái hiện lỗi trên Android, sửa đúng tầng và quyết định **GO / NO-GO / cần thêm kiểm thử** trước khi tăng mức phát hành.

> **Nguyên tắc then chốt:** Pre-launch report là **tín hiệu kiểm thử tự động của một artifact đã tải lên Google Play**, không phải giấy chứng nhận ứng dụng hoàn toàn không có lỗi. Đọc cùng lúc **build/version**, **thiết bị/API**, **đường đi crawler đã thực sự chạm tới**, **stack trace / hình / video**, **khả năng tái hiện** và **mức độ ảnh hưởng**. Một crash trên đường mở ghi chú ngoại tuyến có thể chặn phát hành, dù những mục khác đều màu xanh. Ngược lại, một báo cáo thiếu coverage vì không vào được màn đăng nhập không được gắn nhãn “mọi tính năng đã qua kiểm thử”.

Ví dụ xuyên suốt là ứng dụng **Sổ tay học Android**, có Jetpack Compose, ViewModel/StateFlow, Room lưu ghi chú, WorkManager đồng bộ outbox và hỗ trợ hai tài khoản. Các version, ID, số liệu, crash logs và quyết định trong bài là **tình huống giả lập để thực hành**, không phải dữ liệu từ Play Console hay bằng chứng một release thật đã được kiểm thử. `SPECIAL_NOTE` được cung cấp rỗng nên bài không tự bổ sung ràng buộc riêng.

## 1. Sau bài này bạn làm được gì?

1. Phân biệt **pre-launch report**, **Android vitals**, **CI instrumented tests** và **Google Play review**.
2. Biết nơi tìm **Overview / Details / Settings** của pre-launch report trong Play Console.
3. Nhận biết các trạng thái `Testing in progress`, `Test failed`, báo cáo có kết quả và **báo cáo không được sinh**.
4. Ghi đúng artifact identity: `applicationId`, `versionCode`, `versionName`, track, build configuration, thời gian upload.
5. Đọc số lỗi **error / warning / minor issue**, số thiết bị phát hiện và test coverage, không biến tỷ lệ trên lab devices thành tỷ lệ người dùng.
6. Dùng tab **Stability** để điều tra crash, ANR, OS compatibility và non-SDK API warnings.
7. Mở **stack trace, screenshot, video, device metadata** để tái hiện lỗi trên API/ABI/locale tương ứng.
8. Hiểu vì sao code R8/ProGuard bị rút gọn tên làm stack khó đọc và cần **mapping/symbols đúng phiên bản**.
9. Phân biệt crash, ANR, slow startup, high memory/CPU/network và cảnh báo accessibility.
10. Đọc **Performance** như tín hiệu chẩn đoán theo thiết bị và thời gian, không coi đồ thị crawler là benchmark p95 của tất cả người dùng.
11. Đọc lỗi accessibility về **content labels, touch targets, contrast, implementation** và đề xuất cách sửa Jetpack Compose.
12. Đọc screenshots/video để tìm **màn không tới được**, đăng nhập thất bại, permission dialog, màn trắng và locale bị lỗi.
13. Cấu hình **test credentials riêng**, Robo script, deep links và languages để crawler khám phá đúng luồng.
14. Không nhập tài khoản production, token cá nhân, note thật hay secrets nhạy cảm vào môi trường tự động kiểm thử.
15. Phân loại `P0/P1/P2/P3` hoặc một rubric nhất quán theo **ảnh hưởng + khả năng tái hiện + độ tin cậy bằng chứng**, không xếp hạng chỉ theo màu.
16. Biết quy trình tái hiện qua ADB/emulator/physical device và dùng crash logs đã lọc thông tin.
17. Sửa lỗi Room migration, main-thread I/O, Compose click targets, WorkManager/outbox bằng test phù hợp.
18. Tạo hồi quy test cho từng phát hiện, bảo đảm không cần crawler mới thấy được lỗi cũ.
19. Biết rằng sửa code ở local **không làm báo cáo artifact cũ tự đổi**; cần build/version mới và kiểm lại kết quả.
20. Xác định **release gate** và owner cho mỗi finding, kể cả `cannot reproduce`/`not covered`.
21. Phân biệt **halt staged rollout** với gỡ version đã tới người dùng; staged rollout áp dụng cho **cập nhật**, không phải lần phát hành đầu.
22. Biết khi nào cần kiểm thử thêm bằng Firebase Test Lab, instrumentation, Macrobenchmark, thiết bị thấp cấp hay kiểm thử thủ công.
23. Ghi biên bản quyết định và bằng chứng đủ để người khác audit được.

**Kiến thức trước:** Kotlin, Compose, ViewModel, Room, WorkManager, Android App Bundle (AAB), build types, Firebase/ADB cơ bản và thao tác với Google Play Console. Chỉ đọc bài này **không** cấp quyền Play Console hoặc kích hoạt phát hành thật.

## 2. Pre-launch report thực chất kiểm tra điều gì?

### 2.1. Crawler và phạm vi quan sát

Theo tài liệu Play Console, khi đủ điều kiện tài nguyên device lab, Google tạo **pre-launch report** cho app bundle/APK mới hoặc release được lưu ở quy trình tương ứng. Google cài artifact lên một số thiết bị Android, mở app và dùng crawler thực hiện thao tác như chạm, nhập, vuốt trong vài phút. Có thể cung cấp **test account, Robo script, deep link** hoặc cấu hình languages để mở rộng vùng khám phá.

Điều này giúp phát hiện lỗi **trước khi phần lớn người dùng cập nhật**, nhưng crawler có thể **không**:
- đăng nhập khi UI auth không phù hợp hoặc cần OTP;
- tìm đúng luồng offline với Room đã seed;
- kích hoạt WorkManager vào một thời điểm hệ điều hành không định trước;
- chạm đến mọi Navigation route, Deep Link và intent từ bên ngoài;
- dùng đúng thiết bị BLE/NFC/camera phụ kiện;
- tái hiện dữ liệu lớn, conflict sync hay mạng 503 kéo dài.

**Không đồng nhất “có PLR” với “mọi use case đã được kiểm”.** Báo cáo cho thấy điều gì **đã quan sát**, và chỉ ở những thiết bị/trình tự mà report ghi.

### 2.2. Bốn khái niệm dễ nhầm

| Nguồn | Dữ liệu đến từ | Dùng để quyết định | Không thay thế |
| --- | --- | --- | --- |
| **Pre-launch report (PLR)** | Crawler tự động trên thiết bị lab cho artifact | Lỗi trước phát hành và phạm vi crawler | Các kiểm thử tùy biến/real user statistics |
| **Android vitals** | Telemetry từ thiết bị người dùng đủ điều kiện của app đã phân phối | Crash/ANR/battery metrics sau phát hành | PLR của artifact chưa tới user |
| **CI instrumented tests** | Test JUnit/Espresso/Compose/Room do đội viết, chạy ADB/device | Contract cụ thể và regression logic | Tự động khám phá trên device lab Google Play |
| **Google Play review** | Quy trình đánh giá chính sách/metadata/app access | Điều kiện chính sách và xét duyệt phát hành | Bảo đảm không có crash, ANR, data-loss |

**Crash trong pre-launch report không được cộng vào crash rate Android vitals của người dùng thực.** Tài liệu Play Console xác nhận crashes từ test lab không làm tăng user crash statistics.

### 2.3. Các mục thực sự hiển thị trong giao diện

Trên Play Console, phần overview thường dẫn đến:
- **Stability**: crashes, ANRs, Android compatibility và non-SDK interfaces.
- **Performance**: CPU, memory, network, đồ thị theo thiết bị và thời gian; một số chỉ số thay đổi theo loại ứng dụng/thiết bị.
- **Accessibility**: labels, touch targets, contrast, implementation.
- **Screenshots**: ảnh màn hình, screen clusters, device specifications, ngôn ngữ và mức độ crawler tiếp cận.

Lưu ý quan trọng: Một số tài liệu tổng quan Android cũ/khác mô tả cả các phân tích bảo mật, nhưng **không mặc định Play Console hiện có một tab “Security” độc lập trong pre-launch report**. Kiểm đúng UI của tài khoản và phiên bản sản phẩm hiện hành; luôn dùng bộ kiểm thử security của đội để kiểm rủi ro bảo mật, không dựa vào việc một tab không xuất hiện.

### 2.4. Báo cáo không phải công cụ profiling tuyệt đối

- **Không thấy ANR**: crawler có thể chưa đi đúng đường gây ANR.
- **Không có screenshot màn ghi chú**: có thể chỉ mới đến Login.
- **Chậm trên một device**: cần kiểm load path và đo lặp lại trên máy tương ứng.
- **Một cảnh báo a11y**: không nên bỏ qua vì người dùng screen reader có thể bị chặn thao tác thiết yếu.
- **Màu xanh toàn bộ**: là “test này không phát hiện vấn đề” trong phạm vi coverage, **không phải chứng nhận release an toàn tuyệt đối**.

## 3. Chuẩn bị artifact trước khi yêu cầu đọc báo cáo

### 3.1. Biết chính xác bản build mà Google đã thử

Trước khi mở issue, ghi:

| Trường | Ví dụ minh họa |
| --- | --- |
| Package | `com.example.studybook` |
| Version name | `2.6.0-rc1` |
| Version code | `206` |
| Git SHA | `abc2060` (giả lập) |
| Artifact | `studybook-206.aab` (tên giả lập) |
| Track | Closed testing |
| Build variant | Release-like signed AAB |
| Min/target SDK | Đọc từ AAB/build thật |
| Obfuscation | R8 enabled, mapping của **206** |
| Thời gian upload | Điền theo lịch sử bản thật |
| Report status | `Testing in progress / Available / Test failed / Not generated` |
| Test credentials | Tài khoản **dành riêng** đã khai, không ghi mật khẩu trong issue |
| Deep links | Các URL test hợp lệ, không mang token |
| Localization | `vi`/`en` nếu được cấu hình |

`versionCode` và SHA trong bảng là **dữ liệu tự đặt**. Không coi versionName alone là khóa duy nhất: hai artifacts có thể có tên giống nhau nhưng code/binary khác nhau. Triage luôn gắn phát hiện với **artifact/track/version** cụ thể.

### 3.2. Không đưa nhầm debug behavior vào release bundle

Một build `debug` có:
- StrictMode/logging khác;
- fake network/DI modules;
- khác R8 shrinking/obfuscation;
- khác app signing certificate;
- khác `android:debuggable`;
- không cùng behavior của Play App Signing/distributed splits.

PLR sẽ kiểm artifact bạn upload, **không** kiểm local build khác tên. Khi tái hiện, dùng **release-like build được phép debug**, hoặc thiết bị test cài APKs sinh từ AAB theo `bundletool`/Play App Bundle Explorer; nếu cần debug-only logs, ghi rõ khác biệt.

### 3.3. Chuẩn bị dữ liệu an toàn để crawler đi tới chức năng thật

Ứng dụng Sổ tay học giả định có:
- tài khoản test A có N01/N02/N03; A/N01 và A/N03 chưa đọc, N02 đã đọc;
- tài khoản B có B/N01 nhưng không có quyền đọc note của A;
- Room dữ liệu local và outbox không chứa PII;
- backend sandbox hoặc account thử nghiệm;
- endpoint/service có quota phù hợp; không gửi SMS/OTP/mua hàng thật;
- chức năng “xóa tất cả” trên tài khoản thử nghiệm phải bị kiểm soát.

**Không chèn mật khẩu hoặc token vào URL deep link, code bài học, CI logs hay screenshot report.** Dùng account được tạo riêng cho reviewer/crawler, quyền tối thiểu, có thể reset và không có note người dùng thật.

### 3.4. Test trục trặc khi đăng nhập là vấn đề coverage

Nếu crawler chỉ thấy Login/Onboarding, báo cáo có thể vẫn **không có crash** nhưng app đã bỏ sót gần như toàn bộ Room/Compose routes. Đặt mục tiêu coverage cụ thể: màn danh sách, tìm note, chi tiết, edit draft, offline indicator, settings, accessibility. Khi không đạt, **sửa test setup** trước khi kết luận không có lỗi.

## 4. Mở báo cáo trên Google Play Console

### 4.1. Điều hướng theo tài liệu hiện hành

1. Mở Play Console bằng tài khoản có quyền với ứng dụng.
2. Chọn đúng app/package.
3. Truy cập **Test and release → Testing → Pre-launch report → Overview**.
4. Xem tổng số **errors, warnings, minor issues**, số thiết bị chạy và launch recommendation.
5. Chọn **View details** hoặc mục **Details** bên trái.
6. Lần lượt mở **Stability, Performance, Accessibility, Screenshots**.
7. Chọn thiết bị/issue cụ thể để xem Android API, màn hình, locale, ABI, stack trace, screenshot/video khi có.
8. Ở bảng **Report details**, xem các report cũ để so artifact/phiên bản.
9. Vào **Settings** để kiểm credentials, Robo script, deep links, languages.

Tên menu có thể được Google đổi theo thời gian/quyền truy cập. Nếu không thấy PLR, kiểm app, track, artifact status và quyền, **không tự suy rằng report xanh hay rằng test chắc đã chạy**.

### 4.2. Bốn trạng thái phải xử lý khác nhau

| Trạng thái | Có thể kết luận | Việc cần làm |
| --- | --- | --- |
| `Testing in progress` | Google chưa hoàn tất crawl/report | Ghi `PENDING`, chưa có kết quả để xác nhận chất lượng |
| `Test failed` | Crawler/test infrastructure không hoàn thành đáng tin | Đọc lý do, login/install/device, thử chỉnh cấu hình/re-upload theo hướng dẫn |
| Report có chi tiết | Có findings trong phạm vi test đã chạy | Triage từng nhóm, xác minh coverage và artifact |
| Không thấy report | Chưa có bằng chứng PLR cho artifact đang xét | Kiểm capacity/track/timing/quyền, không báo `PASS` |

Theo hướng dẫn Google, report thường có sau upload nhưng **phụ thuộc năng lực device lab**; không đưa ra SLA cứng rằng report chắc xuất hiện đúng một giờ hoặc mọi upload đều chạy.

### 4.3. Không trộn report của hai version

Ví dụ:
```text
Artifact A: versionCode=206, PLR: CRASH on API 34
Artifact B: versionCode=207, PLR: Testing in progress

SAI:
  "207 đã hết crash" chỉ vì Overview đang hiển thị 206
  hoặc vì 207 chưa có lỗi khi report còn pending.

ĐÚNG:
  206 = finding còn hiệu lực của 206
  207 = CHƯA CÓ KẾT QUẢ; phải đợi/kiểm evidence cho 207.
```

Nếu Play Console chỉ hiển thị report mới nhất ở Overview, dùng lịch sử Report details để xác minh gắn đúng bản; ảnh/video cũ không được coi là ảnh của artifact mới.

## 5. Đọc Overview: tín hiệu ưu tiên, không phải verdict tự động

### 5.1. Error, warning và minor issue

Tài liệu Google liệt kê ví dụ:
- **Errors**: crash, ANR, thư viện lỗi, non-SDK interfaces bị hạn chế.
- **Warnings**: startup/loading chậm, login/crawl coverage, memory hoặc API sắp bị hạn chế.
- **Minor issues**: thiếu labels, contrast, touch target nhỏ và vấn đề triển khai hỗ trợ tiếp cận.

Các mức này là **nhãn của tool**. Quyết định phát hành phải cân nhắc user journey, dữ liệu, account và pháp lý của sản phẩm, không theo màu duy nhất.

### 5.2. Tự đặt release-gate, không gọi là yêu cầu Google

Một rubric **đề xuất của đội**, cần tùy chỉnh:

| Mức nội bộ | Điều kiện | Quyết định sơ bộ |
| --- | --- | --- |
| **P0 — Blocker** | Crash/ANR lặp lại ở launch hoặc tính năng cốt lõi; mất note/outbox, lộ dữ liệu A/B; lỗi bảo mật nghiêm trọng | **NO-GO**, sửa và kiểm lại |
| **P1 — High** | Login không dùng được, edit/save thất bại, lỗi trên thiết bị phổ biến, API bị restricted có nguy cơ crash | **NO-GO** đến khi có bằng chứng khắc phục/mitigation |
| **P2 — Medium** | Accessibility cản trở thao tác đáng kể, performance đáng lo hoặc chỉ xảy ra ở nhánh hiếm | Triage owner/deadline, có thể **NO-GO** tùy ảnh hưởng |
| **P3 — Minor** | Lỗi cosmetic nhỏ, không ảnh hưởng nhiệm vụ chính | Có thể chấp nhận rủi ro có tài liệu và kế hoạch sửa |
| **UNKNOWN** | Crawler không vào được route, không tái hiện, thiếu trace hoặc report chưa xong | **NEEDS_EVIDENCE**, không tự hạ mức |

Ví dụ: lỗi contrast của nút **Xác nhận xóa** là ảnh hưởng nghiêm trọng hơn text trang giới thiệu dù cả hai cùng “minor”. Lỗi “không có contentDescription” trên nút **Lưu ghi chú** có thể chặn TalkBack và cần sửa trước release.

### 5.3. Số thiết bị bị ảnh hưởng khác tỷ lệ người dùng

Nếu report chạy **8 thiết bị lab**, crash trên **2 thiết bị**:

```text
2 / 8 = 25% số thiết bị lab của report đã quan sát crash

KHÔNG ĐƯỢC ghi:
"25% người dùng chắc chắn crash."

Cần thêm:
- device models/OS API/ABI/locale;
- trigger action;
- số lần xảy ra / số sessions;
- thị phần thiết bị hoặc user impact ước lượng có nguồn;
- số device unavailable/incompatible.
```

Hai thiết bị cùng model hoặc API không phải một mẫu đại diện thống kê cho toàn Android ecosystem. Một lần crash dù chỉ trên một máy vẫn có thể là P0 nếu nó làm mất note trên startup/upgrade.

### 5.4. Gom finding theo nguyên nhân thay vì đếm đỏ

Một crash stack `IllegalStateException` có thể xuất hiện trên ba thiết bị, tạo nhiều “occurrences” nhưng cùng root cause. Một thiết bị cũng có thể phát hiện **hai lỗi khác nhau**. Triage theo **signature/root-cause**, lập quan hệ issue→devices→test route, tránh tạo ba PR sửa một lỗi hoặc gộp hai lỗi không liên quan.

## 6. Đọc tab Stability: crash và tín hiệu nền tảng

### 6.1. Từ một crash tới một giả thuyết có thể kiểm

Với mỗi issue:
1. Mở **Stability** và chọn issue crash.
2. Ghi exception class/message, stack trace thread chính/background.
3. Xem **Android version, ABI, RAM, locale, resolution, model** và số thiết bị bị ảnh hưởng.
4. Mở screenshot/video trước thời điểm lỗi, ghi thao tác crawler (launch, tap, scroll...).
5. Đối chiếu git revision và versionCode đã ghi.
6. Nếu stack obfuscated, tìm `mapping.txt` đúng artifact.
7. Chọn tái hiện trên API/device gần nhất với data **không nhạy cảm**.
8. Tìm root cause ở code/Room/Compose/WorkManager/third-party SDK, không sửa dựa vào tên exception đơn thuần.
9. Thêm regression test cho điều kiện gây lỗi.
10. Tạo candidate AAB mới rồi xác minh issue trên candidate và lại trên PLR/report mới.

### 6.2. Ví dụ crash giả lập: Room migration trên nâng cấp

```text
Build under test: versionCode=206
Device: Android API 34, x86_64
Action: launch app after existing data present

java.lang.IllegalStateException:
  A migration from 4 to 5 was required
  but not found.
at androidx.room.RoomOpenHelper...
at com.example.studybook.data.NotesDatabase...
at com.example.studybook.MainActivity...

Status: CRASH (synthetic example)
```

Đây là **stack trace rút gọn minh họa**, không phải output Google. Root cause candidate là app nâng Room schema version nhưng thiếu đường migration từ DB v4 trên device hiện tại; cần xem actual code, DB schema export và migration registered. **Không** giả mọi `IllegalStateException` ở Room đều do thiếu migration.

### 6.3. Hướng sửa đúng khi đã xác minh thiếu migration

- Xác minh DB version trước và sau, lịch sử upgrade paths (v3→v4→v5).
- Viết `Migration(4,5)` hoặc auto migration phù hợp với Room version và thay đổi schema.
- Đăng ký đường migration trên builder và test bằng `MigrationTestHelper`.
- Seed DB v4 có account A/N01 và B/N01 **trùng noteId**, outbox R1=PENDING, attachments metadata.
- Sau migration kiểm **số rows, owner, body, isRead, tombstone, outbox state** không thay đổi nếu migration chỉ thêm index/column.
- Không dùng `fallbackToDestructiveMigration` cho dữ liệu ghi chú offline để chỉ làm test/PLR hết crash.
- Chạy upgrade path trên thiết bị thấp cấp/DB lớn để phát hiện ANR hoặc thiếu disk space.

### 6.4. Mapping file phải khớp versionCode/artifact

Khi bật R8 shrinking/obfuscation, stack có thể hiện `a.b.c` thay vì tên Kotlin. Google Play Console hỗ trợ deobfuscation bằng **ProGuard/R8 mapping** cho code Java/Kotlin, hoặc **native symbols** cho C/C++.

Phải lấy file **đúng build, đúng version và đúng binary**. Nếu upload mapping của 207 cho stack 206, kết quả phân tích có thể sai. Với AAB/AGP tương thích, một số symbol artifacts có thể được đóng gói/chuyển tự động; với APK hoặc cấu hình đặc biệt có thể cần upload thủ công qua **App bundle explorer → Downloads → Assets**. Luôn xác minh bản thực tế theo docs hiện hành.

Không lưu mapping file cùng public debug artifacts không kiểm soát: nó có thể phơi bày cấu trúc code cần giới hạn quyền truy cập. Đăng ký mapping cùng release archive và versionCode.

### 6.5. Crash trước/ sau login cần tách

- **Trước login:** nguy cơ chặn toàn bộ người dùng trên device.
- **Sau login:** crawler có thể chưa tới nếu test credentials sai.
- **Trên detail route:** cần note fixture đúng account + ID, không dùng note thật.
- **Trong background Worker:** có thể không hiện crash UI, cần xét logs/vitals/test integration.
- **Sau upgrade**: cold fresh-install test có thể không tái hiện migration path.
- **R8-only crash**: debug test pass không thay kết quả release-like.

**Không sửa crash chỉ bằng catch(Throwable) rồi bỏ qua dữ liệu sai**: điều đó có thể che mất data corruption và khiến người dùng không thể phục hồi note.

## 7. ANR khác crash và cần cách điều tra riêng

### 7.1. ANR không nhất thiết đi cùng exception

ANR là ứng dụng không đáp ứng kịp ở những đường hệ thống theo dõi, thường do:
- main thread thực hiện I/O hoặc tính toán nặng;
- đồng bộ lock/deadlock hoặc chờ Binder;
- database open/migration thực hiện trong đường UI startup;
- synchronous network/file decoding trên Main;
- code callback broadcast/service/job không trả kết quả đúng thời gian hệ thống;
- GC/CPU contention lớn ở thiết bị yếu.

ANR không thể “được sửa” bằng đổi chữ error message. Cần xem main-thread stack/trace, thời điểm freeze và phần công việc đang chạy.

### 7.2. Ví dụ cấu trúc dễ gây đóng băng

```kotlin
// KHÔNG LÀM TRONG production: illustrative anti-pattern.
class NotesActivity : androidx.activity.ComponentActivity() {
    override fun onCreate(savedInstanceState: android.os.Bundle?) {
        super.onCreate(savedInstanceState)

        // Tùy DB API, đoạn blocking trên main có thể
        // kéo dài startup hoặc gây ANR khi dữ liệu lớn.
        val database = openLargeLegacyDatabaseSynchronously()
        val notes = database.readAndDecodeAllNotes()

        // ...
    }
}

// openLargeLegacyDatabaseSynchronously() và
// readAndDecodeAllNotes() là pseudocode, không có
// implementation trong bài.
```

Giải pháp không chỉ “thêm một coroutine launch” nếu body vẫn block main thread. Cần đưa I/O sang Repository/Room asynchronous query thích hợp, tránh load 60.000 rows khi màn list chỉ cần 50 preview rows; tách DB migration cost khỏi paint first frame khi có thể mà vẫn bảo toàn contract schema.

### 7.3. Một pattern tốt hơn: ViewModel và trạng thái tải

```kotlin
data class NotesUiState(
    val loading: Boolean = true,
    val notes: List<NotePreview> = emptyList(),
    val error: String? = null
)

data class NotePreview(
    val noteId: String,
    val title: String
)

// Sketch trách nhiệm:
// ViewModel gọi repository.observePreviews(accountId)
// qua coroutine/Flow, UI Compose hiển thị Loading,
// Ready hoặc Error mà không block main thread.
```

Đây là **sketch**, không phải app build đủ DI/DAO. Room Flow hoạt động asynchronous ở mức tương thích query; ứng dụng vẫn cần quản dispatcher cho xử lý nặng/mapping và không tự gọi blocking `runBlocking` trên main.

### 7.4. Điều tra ANR theo lớp

| Bằng chứng | Câu hỏi |
| --- | --- |
| Main-thread trace | Có bị kẹt ở Room open/migration/IO/lock? |
| Crawler video | Đang splash, list, detail hay quay về foreground? |
| Device RAM/API | Chỉ xảy ra trên model cũ hoặc dữ liệu lớn? |
| Background work | WorkManager đang sync, tranh chấp DB/I/O? |
| Build condition | Release R8 có khác debug? |
| Input event | ANR khi tap hay lúc resume? |
| Migration history | Có đường v4→v5 trên device update không? |

Nếu chưa đủ thông tin, ghi `NEEDS_EVIDENCE` và thử Perfetto/System Trace/StrictMode/ANR diagnostics trên thiết bị tương đương. Không trộn một ANR trong PLR với tỷ lệ user-perceived ANR của Android vitals.

## 8. Android compatibility: non-SDK API và khác biệt OS

### 8.1. Stability còn có cảnh báo tương thích

Một finding loại **Android compatibility** có thể chỉ ra:
- gọi interface không nằm trong Android public SDK (**non-SDK/hidden API**);
- sử dụng API đã bị hạn chế trên phiên bản Android mới;
- lệ thuộc behavior trước khi targetSdk thay đổi;
- thư viện bên thứ ba dùng reflection vào class/field không bảo đảm tương thích.

Trong Pre-launch report, những lỗi này có thể nằm trong **Stability → OS compatibility**, không phải tab riêng tên “OS”. Khi mở issue, ghi tên interface, stack call site và Android version thiết bị.

### 8.2. Không chỉ bắt exception để giữ non-SDK call

Các API không được công bố có thể thay đổi/bị chặn theo version. Nếu PLR báo **restricted non-SDK interface**, hướng sửa ưu tiên:
1. Tìm **public SDK/AndroidX API** tương đương.
2. Nếu call nằm trong dependency, nâng cấp phiên bản thư viện đã sửa.
3. Loại bỏ reflection hack không cần thiết.
4. Test API cũ và mới, đặc biệt targetSdk behavior changes.
5. Đánh giá feature fallback khi capability không có.
6. Tránh cố “bypass hidden API enforcement” vì sẽ lại lỗi ở OS tương lai.

**Không** bỏ qua chỉ vì crash chưa xuất hiện trong 3 phút crawler: API bị hạn chế có thể gây hỏng một nhánh hiếm hoặc trên thiết bị khác.

### 8.3. Phân biệt binary ABI, minSdk và test device incompatible

- **Incompatible device**: AAB của bạn không tương thích với device/lĩnh vực Google xác định (API/ABI/feature), nên không thể test tại đó; khác với app crash.
- **Unavailable device**: thiết bị hợp lệ nhưng lab không thực hiện được test trong phiên.
- **Run failed**: có lý do boot/install/crawler/credential khác.

Không xem device “không có issue” khi thực tế nó **không chạy test**. Tỷ lệ coverage phải có mẫu số là **devices tested successfully**, không tự cộng unavailable/incompatible vào mẫu số pass.

### 8.4. Cách xử lý một warning chỉ xuất hiện trên Android mới

| Bước | Bằng chứng cần có |
| --- | --- |
| Reproduce | Android API/version và build đã upload |
| Inspect | API call stack, library/module owner |
| Compare | Cùng route trên API thấp hơn |
| Fix | Public SDK/AndroidX hoặc dependency update |
| Regression | Instrumented test/compat test trên API liên quan |
| Verify | PLR/report mới + thiết bị test, không chỉ local JVM pass |

Nếu warning thuộc OS behavior **chưa restricted**, không có nghĩa được xem nhẹ mãi; ưu tiên theo mốc Android compatibility và phạm vi thiết bị dự kiến hỗ trợ. Kiểm tài liệu Android behavior changes theo targetSdk thực chứ không đoán.

## 9. Performance: nhìn biểu đồ để tìm điểm bất thường, không kết luận vội

### 9.1. Các metric có thể xuất hiện

Theo phần **Performance** của Play Console, tùy device/test type, có thể có:
- CPU usage trung bình và theo thời gian.
- Memory usage trung bình và đồ thị.
- Network bytes sent/received theo giây.
- Average FPS **chủ yếu cho test game loops**; không giả mọi app Compose đều có FPS metric này.
- Cảnh báo về slow startup/loading/memory theo kết quả kiểm thử.

Một số OS/device cũ không hỗ trợ đầy đủ metric. “Không có chart” không đồng nghĩa app tiêu thụ 0 CPU hoặc không có lỗi hiệu năng.

### 9.2. Đọc chart cùng hành động crawler

Giả sử memory spike xảy ra lúc screenshot/video đang mở detail note có attachment 20 MiB. Câu hỏi:
- đang decode bitmap kích cỡ gốc vào RAM thay vì sample/thumbnail?
- có giữ nhiều bitmap trong ViewModel/Compose state?
- có mở nhiều Room cursors hoặc collect Flow trùng?
- profiler có cho thấy leak sau khi Back về list?
- device có bao nhiêu RAM và API nào?

Không suy rằng “memory spike = Room leak” khi chưa có heap analysis/stack evidence.

### 9.3. Startup chậm: tách first frame và nội dung dùng được

Một PLR warning “slow startup” cần được bổ sung bằng:
- cold/warm/hot launch definition;
- `TTID` (time to initial display) và `TTFD` (time to fully drawn) khi đo bằng công cụ tương ứng;
- startup tracing/Perfetto, `StartupTimingMetric` trong Macrobenchmark;
- đường init Application/Room/DI/WorkManager;
- thời gian query đầu tiên và Compose first render.

Ví dụ một app offline-first:
```text
Launcher tap
  -> Application.onCreate
  -> DI container init
  -> Room open/check schema
  -> ViewModel observes notes
  -> Compose renders first screen
  -> async worker/network checks
```

**Không ép một Worker đồng bộ toàn bộ outbox trước khi hiển thị Notes** nếu UX chỉ cần Room local data. Nhưng nếu app phải migrate schema trước khi đọc Room, không thể tùy ý bỏ qua migration; cần tối ưu chính đường upgrade an toàn.

### 9.4. Network chart: dữ liệu đi đâu?

Nếu report thấy network sent tăng mạnh sau khi crawler vào màn danh sách:
- app có đang gửi mọi note body qua analytics không?
- WorkManager có lặp retry HTTP không giới hạn?
- prefetch attachments có tải không đúng budget?
- request có xuất hiện do test sandbox, download image, auth SDK?
- traffic có chứa thông tin tài khoản/nội dung riêng tư?

**Không** log raw request bodies/headers chứa token để chẩn đoán trong release. Dùng network inspection trên môi trường test, redaction/hostname allowlist và sampling hợp pháp. Một cảnh báo Network không chứng minh rò dữ liệu; cần phân tích endpoint/contract và quyền truy cập.

### 9.5. Mốc hiệu năng là ngân sách nội bộ, không phải PLR hard requirement

Nếu đội đặt:
- warm list open p95 ≤ 350 ms trên TEST_DEVICE_A;
- cold startup p95 ≤ 1.500 ms;
- không có crash/OOM khi cuộn 1.000 notes;

đó là **ngân sách minh họa do nhóm tự chọn**. Không quảng bá như ngưỡng bắt buộc của Google Play. Một CPU peak không thể quy thành p95 startup nếu chưa có repeated trials. Dùng Macrobenchmark/Perfetto trên device tương đương để kiểm.

### 9.6. Không đổi Room schema chỉ vì chart CPU cao

CPU cao có thể do:
- animation/recomposition không cần;
- parse JSON lớn;
- bitmap/image decode;
- Room query scan/cursor mapping;
- WorkManager retries;
- startup deserialization;
- SDK analytics khởi tạo sớm.

Hãy dùng trace để chia thời gian theo tầng. Nếu query scan chậm, thử projection/index trước migration; nếu UI recompose liên tục, sửa state/keys/cachedIn. Lỗi chủ thể không đúng sẽ làm performance không cải thiện mà thêm rủi ro dữ liệu.

## 10. Accessibility: đọc warning và sửa trong Jetpack Compose

### 10.1. Các loại finding phổ biến

| Nhóm PLR | Ví dụ ở Sổ tay học | Ảnh hưởng |
| --- | --- | --- |
| **Content labeling** | Nút chỉ có icon xoá không có nhãn | TalkBack không nói được hành động |
| **Touch target size** | Nút “Lưu” hoặc chip filter có vùng chạm nhỏ | Người dùng khó thao tác |
| **Low contrast** | Text placeholder màu xám quá nhạt | Khó nhìn ở điều kiện ánh sáng khác nhau |
| **Implementation** | Nhóm semantics/navigation focus chưa hợp lý | Người dùng trợ năng khó điều hướng |

Màu của label “minor” không thay khả năng tính năng cốt lõi bị chặn. Nếu nút xóa/lưu chỉ là icon không có nhãn, đó có thể là **release blocker theo tiêu chí đội**, dù PLR tự xếp mức thấp.

### 10.2. Compose IconButton với nhãn rõ ràng

```kotlin
package com.example.studybook.ui

import androidx.compose.foundation.layout.sizeIn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun DeleteNoteButton(
    onDeleteRequested: () -> Unit
) {
    IconButton(
        onClick = onDeleteRequested,
        modifier = Modifier.sizeIn(
            minWidth = 48.dp,
            minHeight = 48.dp
        )
    ) {
        Icon(
            imageVector = Icons.Default.Delete,
            contentDescription = "Xóa ghi chú"
        )
    }
}
```

**Tại sao ví dụ này có ích?**
- `IconButton` của Material hỗ trợ hành vi semantics/click phù hợp.
- `contentDescription` mô tả chức năng cho người dùng screen reader.
- `sizeIn` cho lower bound touch target; nhiều Material components đã có min tap target, nhưng custom components phải kiểm.
- Không thực sự xóa dữ liệu ngay khi nhấn nếu UX cần confirmation; callback chỉ phát yêu cầu xóa.
- Chuỗi “Xóa ghi chú” phải đưa vào `strings.xml`/`stringResource` khi phát hành đa ngôn ngữ.

### 10.3. Không gán cùng contentDescription cho cả hàng và các nút con

Nếu một row có title, unread badge và nút xóa:
- dùng semantics merge có chủ đích, đảm bảo TalkBack focus trật tự;
- không đặt `contentDescription = ""` để tắt đọc tất cả;
- icon mang tính trang trí có thể có `contentDescription=null` khi parent đã mô tả chức năng;
- icon là **tác vụ độc lập** thì phải có accessible name.

Hãy kiểm trực tiếp TalkBack, Accessibility Scanner và Compose UI tests; không chỉ assert warning đã biến mất trên một screenshot.

### 10.4. Touch target ≥ 48dp theo hướng dẫn Compose/Material

Ví dụ chip tự dựng:
```kotlin
package com.example.studybook.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun UnreadFilterChip(
    selected: Boolean,
    onClick: () -> Unit
) {
    Box(
        modifier = Modifier
            .sizeIn(minWidth = 48.dp, minHeight = 48.dp)
            .clickable(onClick = onClick)
    ) {
        Text(
            text = if (selected) "Chưa đọc (đang chọn)"
                   else "Chưa đọc"
        )
    }
}
```

Đây là ví dụ nguyên tắc chứ chưa đầy đủ role/state semantics/styling; production nên dùng `FilterChip` Material 3 khi phù hợp để được hỗ trợ selection semantics/touch target tốt hơn. **Không làm mục tiêu kiểm thử bằng cách tăng icon size lên 48dp** nhưng click area vẫn chỉ 20dp; phải đo **vùng chạm thực** và layout.

### 10.5. Contrast và dynamic type

Nếu warning Low contrast:
1. Mở screenshot/detail device locale/dark mode.
2. Xác định foreground/background theo trạng thái actual; đừng so trên ảnh nén mờ để suy số chính xác.
3. Kiểm WCAG/Material recommendations với tool đo màu phù hợp.
4. Dùng MaterialTheme color roles và check dark/light + dynamic color.
5. Test font scale 1.3x, 2.0x theo phạm vi thiết bị hỗ trợ để phát hiện text clipping/overlap.
6. Giữ ý nghĩa bằng text/semantics, không chỉ màu (ví dụ N01 unread có label hoặc selected state).

Một PLR screenshot không đủ test toàn bộ accessibility. Kết hợp Compose semantics test và TalkBack/manual exploration.

### 10.6. Test hồi quy semantics đơn giản

```kotlin
package com.example.studybook.ui

import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNode
import org.junit.Rule
import org.junit.Test

class DeleteNoteAccessibilityTest {

    @get:Rule val rule = createComposeRule()

    @Test
    fun deleteActionHasAccessibleName() {
        rule.setContent {
            DeleteNoteButton(onDeleteRequested = {})
        }

        rule.onNode(
            hasContentDescription("Xóa ghi chú")
        )
            .assertIsDisplayed()
            .assertHasClickAction()
    }
}
```

**Đây là test component fixture**, không chứng minh color contrast hay touch-target hit rectangle trên mọi device. Vì `Icon` semantics có thể được merge vào `IconButton`, test node selection phải được kiểm trên Compose version thực; nếu có conflict, dùng `printToLog`/semantics tree để chọn node merged đúng.

## 11. Screenshots và video: kiểm mức độ crawler đã tới đâu

### 11.1. Không xem screenshots như ảnh marketing

Tab **Screenshots** chứa ảnh các màn hình crawler quan sát trên những devices/locale nhất định, có thể nhóm theo **Screen clusters** hoặc **Devices**. Tài liệu Google cũng mô tả thiết bị **unavailable** và **incompatible**. Video/crawl steps có thể sẵn trong Stability/Performance details tùy issue/device.

Dùng ảnh để hỏi:
- crawler có qua Login không?
- đang đứng ở onboarding/permission sheet?
- danh sách Notes có nội dung thật từ test account không?
- filter unread hiển thị đúng 2 note hay trống?
- layout vỡ trên điện thoại nhỏ/locale `vi`?
- có IME che nút xác nhận, dialog chồng hay infinite Loading?
- screenshot thuộc device/locale/API nào?

### 11.2. Empty screen chưa phải crash

Nếu screenshot trắng:
- Có thể app đang loading mà crawler chụp quá sớm.
- Có thể backend trả 401/403 vì credentials test sai.
- Có thể Room DB mới trên thiết bị lab trống.
- Có thể Compose xử lý state Error nhưng render blank.
- Có thể app đòi location/country validation ở lab không đáp ứng.
- Có thể lỗi startup thật.

Cần xem **timeline/video/logcat/stack** trước khi gán nhãn. Trường hợp “test account A có hai note unread nhưng screenshot nói không có note” là issue cần kiểm data provisioning/async/DAO, không đoán ngẫu nhiên.

### 11.3. Không suy thiết bị tương thích từ screenshot tồn tại

Nếu 8 devices được chọn:
- 6 tested successfully;
- 1 unavailable;
- 1 incompatible;

thì “không có crash trong 6 thiết bị” **không** có nghĩa 8/8 tested. Kết quả unavailable có thể thử lại; incompatible cần kiểm minSdk/ABI/features của AAB. Mẫu số của tỷ lệ lỗi cần viết rõ.

### 11.4. Video cũng là dữ liệu nhạy cảm

Nội dung report có thể xuất hiện:
- tên/nội dung note test;
- credential được điền vào form;
- đường dẫn riêng hoặc thông báo app;
- email/username test.

Chỉ dùng synthetic fixtures; khi export videos/screenshots cho issue tracker hãy kiểm lại và giới hạn người xem. Không lấy tài khoản thật của nhân viên làm “test account dùng lâu dài”.

## 12. Tùy chỉnh crawler để giảm vùng mù

### 12.1. Test account credentials

Trong Play Console:
**Test and release → Testing → Pre-launch report → Settings → Test-account credentials**.

- Tạo account dùng riêng cho crawler, không có dữ liệu production.
- Duy trì account hợp lệ, có dataset đủ demo chức năng.
- Không yêu cầu MFA/OTP tương tác thủ công khi crawler không thể hoàn thành.
- Ghi username vào Play Console theo cơ chế quản lý; không copy password vào issue/log.
- Nếu app dùng custom-auth trong `WebView` hoặc OpenGL controls, Google nêu crawler **không thể tự nhập credentials như widget Android chuẩn**; cần Robo script/test configuration phù hợp hoặc kiểm thủ công.
- Cấu hình **App content → App access** dành cho người đánh giá app là yêu cầu liên quan nhưng **không đồng nhất** với thiết lập crawler PLR; kiểm cả hai theo chức năng/thực tế Play Console.

**Phân biệt:** “Crawler đăng nhập được” không đảm bảo quyền Play review đã đủ; “Reviewer có thông tin đăng nhập” không đảm bảo crawler tự động đi tới Notes.

### 12.2. Robo script cho hành trình quan trọng

Nếu crawler ngẫu nhiên không chạm tới luồng:
```text
Launch app
  -> sign in with dedicated test A
  -> navigate Notes
  -> tap filter "Chưa đọc"
  -> open N01
  -> press Back
  -> edit draft N03
  -> return Home
```

Đây là **storyboard để ghi Robo script**, không phải cú pháp JSON Robo script sẵn sàng upload. Công cụ và định dạng Robo script phải theo Firebase Test Lab/Android Studio version; Google mô tả script được chạy **trước** phần crawler tự khám phá thông thường. Tránh script bấm “Xóa tất cả” nếu data test không có cleanup/restore.

### 12.3. Deep links để khám phá điểm vào phụ

Google cho phép cấu hình tối đa **ba deep links** trong pre-launch report để crawler thăm thêm điểm vào; theo tài liệu, crawler thăm mỗi deep link trong khoảng thời gian bổ sung sau crawl chính.

Ví dụ URL **giả định**:
```text
https://notes.example.test/notes?filter=unread
https://notes.example.test/notes?filter=all
https://notes.example.test/settings
```

Đây **không** là host được verified thật. Muốn dùng cho sản phẩm, phải thay bằng domain được tổ chức sở hữu, khai đúng manifest/digital asset links và bảo đảm route/login state hợp lệ. **Không** đưa access token, note body hoặc ID private trong query. Link vào detail chỉ được render note nếu session có quyền.

### 12.4. Language preferences

Tài liệu Play Console cho phép chọn tối đa **năm languages** cho các lần kiểm thử trong setting. Với app Việt/Anh:
- cấu hình `vi` và `en` nếu có hỗ trợ;
- kiểm screenshot/contrast/truncation/IME tương ứng;
- tránh hardcode `"Delete"` khi app đang ở Vietnamese locale;
- chạy UI tests với `stringResource`, không chỉ so chữ tiếng Anh của debug build.

Lưu ý setting language có thể áp dụng từ các **lần test tương lai**, không thay ngay screenshot của report đã hoàn tất.

### 12.5. Một report không đi được qua Login cần làm gì?

1. Xem **login/crawl warnings** ở Overview.
2. Mở video/screenshots để xem UI có nhập được credential không.
3. Kiểm account test có password hết hạn, OTP, captcha, rate-limit hay network restriction.
4. Nếu auth WebView/custom UI, thử Robo script hoặc testing method được hỗ trợ.
5. Khởi tạo dữ liệu test A đủ cho list/Detail.
6. Đánh `COVERAGE_GAP`, không coi Stability “green” là pass toàn chức năng.
7. Re-upload artifact mới/đi theo cơ chế re-test hiện hành sau khi chỉnh settings và báo cáo mới được tạo.
8. Nếu vẫn không cover, chạy instrumentation/device tests có assertions riêng.

## 13. Security, privacy và giới hạn của PLR

### 13.1. Không nhận “không có cảnh báo” là security review

Pre-launch report chủ yếu khám phá runtime behavior; một số tài liệu Android nêu có thể phát hiện điểm liên quan bảo mật, nhưng không bảo đảm tất cả vấn đề security được scan/hiển thị. Với Sổ tay học:
- account A không được lấy B/N01;
- App Links không được cho phép URL bypass auth;
- database/attachments không được xuất ra logs/screenshot ngoài policy;
- WorkManager không được dùng token account cũ sau logout;
- data sent over HTTPS/secure storage theo thiết kế;
- exported Activity/Receiver không bị intent injection.

Những việc này cần static review, threat modeling, unit/integration/E2E access-control tests, không chỉ dựa vào PLR.

### 13.2. Dữ liệu nào có thể được ghi lại trong quá trình crawl?

Google lab có thể thu stack traces, screenshot, video, CPU/memory/network metrics và thao tác UI. Vì thế:
- tài khoản crawler chỉ nên có synthetic records;
- không dùng production credentials;
- không hiển thị secrets/OTP/refreshtoken trong view;
- không gửi note riêng tư từ prod vào test account;
- không copy nguyên console screenshots vào public issue mà chưa kiểm;
- hạn chế người có quyền đọc report và artifact exports.

### 13.3. Phân biệt warning thật, false positive và chưa kiểm được

| Nhãn triage nội bộ | Ý nghĩa | Bằng chứng tối thiểu |
| --- | --- | --- |
| `CONFIRMED` | Lỗi tái hiện, có root cause đủ rõ | Device/API, steps, stack/test |
| `SUSPECTED` | Finding có căn cứ nhưng chưa tái hiện ổn định | PLR evidence, investigation owner |
| `FALSE_POSITIVE` | Đã điều tra và có bằng chứng không phải bug/relevant policy | Lập luận tái hiện/semantics, reviewer |
| `COVERAGE_GAP` | Crawler không tới use case | Screenshots/login warning, planned test |
| `UNAVAILABLE` | Lab không chạy test trên device | Device status, không ghi pass |
| `FIXED_NOT_VERIFIED` | Đã sửa code nhưng chưa thấy report/test mới | PR/test evidence, pending new report |

**Không được gắn `FALSE_POSITIVE` chỉ vì “trên máy em không bị”.** Phải tái hiện trên API/device tương đương, kiểm input/data/locale và xác định tại sao tool ghi nhận.

## 14. Tổ chức triage và lưu bằng chứng để sửa đúng

### 14.1. Một issue cần những trường gì?

```text
Issue ID: PLR-206-CR01           (giả định)
Artifact: com.example.studybook / versionCode 206
Track: closed
Reported at: <timestamp from Play Console>
Category: Stability / Crash
Severity from PLR: Error
Priority internal: P0
Affected lab devices: 2 / 8 tested (illustrative)
Device model/API/ABI/locale: exact per report
Entry route: app launch with existing Room schema
Stacktrace: sanitized, mapping for v206
Screenshot/video: internal evidence ref
Reproduction: fresh install vs upgrade explicitly stated
Root cause: pending investigation
Owner: Android data team
Fix PR: <identifier>
Regression tests: migration, UI launch
Verification: local / CI / PLR v207
Release gate: NO-GO until verified
```

`<timestamp ...>` và `<identifier>` là placeholders. Không đưa những dòng này vào Play Console như câu lệnh; chúng là mẫu issue tracker.

### 14.2. Tìm nguyên nhân thay vì sửa triệu chứng

Một screenshot N01 không xuất hiện có thể đến từ:
- Room query `isRead` không đúng;
- account đang là B, không phải A;
- network auth chưa vào được;
- ViewModel subscribed sai Flow;
- search/filter route bị reset;
- crawler chụp khi chưa load;
- dữ liệu test chưa được seed.

Không “sửa” bằng cách hardcode N01 vào Compose. Phải có **reproduction step + test tầng phù hợp** trước khi xác định commit.

### 14.3. Một finding nên có tối thiểu hai bằng chứng

- **PLR evidence**: Google phát hiện gì, trên build/device nào?
- **Development evidence**: local device log/trace/CI test cho cùng tình huống.
- **Fix evidence**: thay đổi code/schema/logic có lý do.
- **Regression evidence**: test đỏ trước, xanh sau nếu có thể.
- **New-build evidence**: candidate build/version mới và report/test tương ứng.

Không phải lúc nào đều đủ tất cả, nhưng thiếu phần nào phải ghi `NOT_AVAILABLE`, không phát minh evidence.

### 14.4. Quy tắc owner và deadline

Mỗi issue cần:
- một người/nhóm chịu trách nhiệm;
- mức ưu tiên nội bộ;
- phạm vi bị ảnh hưởng;
- hướng sửa/giải pháp tạm nếu có;
- số version target;
- tiêu chí đóng issue;
- ngày quyết định lại release gate.

Nếu phát hiện crash liên quan bên thứ ba, owner app vẫn có trách nhiệm triage, cập nhật thư viện hoặc giảm tính năng; không chuyển hết trách nhiệm cho Google Play crawler.

## 15. Tình huống tổng hợp: ứng dụng Sổ tay học trước release

### 15.1. Dữ kiện cố định, mọi số liệu chỉ để học

Nhóm chuẩn bị update **2.6.0 (versionCode 206)** trên **closed testing** trước khi quyết định production. Nhánh `release/2.6.0` đã build AAB release-like, R8 bật. App dùng Room schema v5, Compose màn Notes và WorkManager outbox.

**Một báo cáo PLR giả lập**:

| Thuộc tính | Giá trị |
| --- | --- |
| Artifact | `com.example.studybook`, versionCode=206 |
| Test track | Closed testing |
| Devices selected | 10 |
| Tested successfully | 8 |
| Unavailable | 1 |
| Incompatible | 1 |
| Test account | `A-test`, dữ liệu synthetic |
| Report status | Available |
| Crawler coverage | Đạt list/detail trên một số thiết bị; 3/8 dừng ở Login |
| Stack mapping | Mapping v206 đã lưu, chưa xác nhận upload |
| Android vitals của v206 | **Chưa có**, vì đây là test artifact |
| Quyết định ban đầu | Cần triage từng finding |

**Các lỗi quan sát (giả định):**

| Issue ID | Tab / Loại | Thiết bị đã thấy | Mô tả |
| --- | --- | ---: | --- |
| **CR01** | Stability / Crash | 2/8 tested | App launch trên bản update từ DB v4 lên v5 crash vì thiếu migration |
| **AN01** | Stability / ANR | 1/8 tested | UI treo lúc tải toàn bộ body note ở màn list |
| **CO01** | Stability / OS compatibility | 1/8 tested | Thư viện cũ gọi non-SDK API bị hạn chế trên API mới |
| **AC01** | Accessibility / Touch target | 4/8 tested | Nút Lưu nháp có vùng chạm nhỏ |
| **PF01** | Performance / Memory | 1/8 tested | Memory spike khi mở attachment preview |
| **CV01** | Crawl / Login coverage | 3/8 tested | Crawler dừng ở màn Login, chưa kiểm note routes |

Các tập thiết bị **có thể chồng nhau**: một máy có thể crash và có accessibility warning từ màn trước đó. **Không cộng 2+1+1+4+1+3** thành “12 thiết bị lỗi”; chỉ có 8 thiết bị chạy thành công trong fixture. Không suy ra CR01 ảnh hưởng 25% người dùng thật: `2/8 = 25% thiết bị lab đã thử`.

### 15.2. Ưu tiên theo chức năng trước theo màu

Ví dụ quyết định nội bộ:
- `CR01 = P0` vì chặn mở app của người đang có dữ liệu cũ; dữ liệu offline là tài sản cốt lõi.
- `AN01 = P0/P1` tùy khả năng tái hiện và đường màn hình chính; mặc định **NO-GO** khi còn ANR ở mở list.
- `CO01 = P1` nếu API đã bị restricted và có thể crash ở thiết bị mới; upgrade dependency/public API.
- `AC01 = P2/P1` theo tác động thao tác Lưu của người dùng trợ năng; thường phải sửa vì là tác vụ trọng yếu.
- `PF01 = P2` cần đo memory/bitmap và quyết sau khi có trace/repeat.
- `CV01 = COVERAGE_GAP`; không phải app tự động pass, cần sửa test account/flow và bổ sung instrumentation.

**Kết luận tại thời điểm PLR 206:** **NO-GO** cho production vì còn crash migration và ANR trên hành trình cốt lõi. Đây là **quyết định theo rubric của tình huống**, không phải lời khẳng định Play Console luôn tự chặn upload có warning.

### 15.3. Dữ liệu ghi chú để kiểm sai account và migration

Dùng hai tài khoản giả:

| Account | Note | Unread? | Dự kiến sau upgrade |
| --- | --- | --- | --- |
| A | N01 | Có | Còn nội dung A/N01 |
| A | N02 | Không | Còn nội dung A/N02 |
| A | N03 | Có | Còn nội dung A/N03 |
| B | N01 | Có | Còn nội dung B/N01, tách biệt A |
| A | outbox R1 | PENDING | Vẫn PENDING cho đến server ACK |

Nếu migration làm mất `accountId` trong composite key, A/N01 có thể bị ghi đè bởi B/N01. Nếu v5 mở được nhưng R1 biến mất, **vẫn không được gọi là sửa CR01 thành công**. Tiêu chuẩn bắt buộc là integrity, không chỉ hết crash.

### 15.4. Kế hoạch hành động giả lập theo thứ tự

```text
PLR 206 available
   |
   +--> CR01 crash update-path -> Owner Data
   |      reproduce v4 -> v5 with seeded data
   |      implement migration / test integrity
   |
   +--> AN01 UI freeze -> Owner Android UI
   |      capture ANR/perf trace on same API
   |      remove blocking full-body list load
   |
   +--> CO01 restricted API -> Owner Platform
   |      remove unsupported call / update SDK
   |
   +--> AC01 inaccessible Save -> Owner Compose
   |      fix semantics and touch target
   |
   +--> PF01 memory spike -> Owner Media
   |      inspect bitmap decoding and memory
   |
   +--> CV01 login unreachable -> Owner QA/Release
          fix test credentials/Robo path
   |
   v
CI regression + device smoke + AAB 207
   |
   v
PLR for versionCode 207 (when available)
   |
   v
Release gate review and decision
```

Một owner có thể phụ trách nhiều việc; sơ đồ chỉ cho biết **quy trình**, không thay việc xác thực root cause.

## 16. Sửa CR01: Room migration có bằng chứng bảo toàn dữ liệu

### 16.1. Giả thuyết kỹ thuật

App version 205 dùng DB schema v4; artifact 206 đã tăng version Room lên v5 nhưng không có migration path hợp lệ. Khi user nâng cấp, Room kiểm schema và báo exception ngay khi mở DB. **Fresh install** có thể hoạt động bình thường, khiến nhiều test debug chỉ chạy với database mới không tìm ra lỗi.

### 16.2. Một migration index-only minh họa

Giả sử v5 **chỉ thêm index** mà vẫn giữ nguyên bảng và cột `notes`; khi đó có thể dùng Room 2.x `Migration` với `SupportSQLiteDatabase`:

```kotlin
package com.example.studybook.data

import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_4_5 = object : Migration(4, 5) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            CREATE INDEX IF NOT EXISTS
                index_notes_accountId_isRead
            ON notes(accountId, isRead)
            """.trimIndent()
        )
    }
}
```

**Ràng buộc quan trọng:** Đây chỉ là mẫu nếu schema thật của v5 yêu cầu đúng index này, không đổi columns/table. Nếu có rename/drop column hay đổi primary key, migration phải viết theo schema thật và Room expected schema JSON. Room mới với `SQLiteDriver` có API migration khác; **không trộn chữ ký** và không copy mẫu này khi chưa kiểm phiên bản.

Đăng ký vào `Room.databaseBuilder(...).addMigrations(MIGRATION_4_5)` của DB thật. Không thêm `fallbackToDestructiveMigration` chỉ để dập crash.

### 16.3. Regression test cần kiểm upgrade path, không chỉ fresh DB

**Kịch bản v4→v5:**

1. Tạo database **v4** bằng `MigrationTestHelper`/exported schema thật.
2. Seed A/N01, A/N02, A/N03, B/N01 và R1=PENDING.
3. Chạy `MIGRATION_4_5` theo DB/test driver đúng.
4. Mở lại bằng Room v5 để schema validation.
5. Kiểm có **4 notes**, account A/B vẫn tách.
6. Kiểm A/unread = N01, N03.
7. Kiểm R1 vẫn PENDING, không tự coi là ACK.
8. Kiểm text/body tiếng Việt, timestamp, deletion/tombstone nếu có.
9. Test thêm fixture lớn và thiếu storage theo môi trường kiểm soát.
10. Đóng DB, khởi chạy app và đảm bảo không crash.

### 16.4. Bảng invariant cho migration

| Kiểm tra | Trước v4 | Sau v5 mong đợi |
| --- | --- | --- |
| A/N01 | Có, unread | Có, unread, body giữ |
| A/N02 | Có, read | Có, read |
| A/N03 | Có, unread | Có, unread |
| B/N01 | Có, unread | Có, unread, nội dung B không lẫn A |
| R1/A | PENDING | PENDING |
| Tổng notes | 4 | 4 |
| Tổng unread A | 2 | 2 |
| Index mới | Không có | Có, đúng tên/cột |
| Room schema validation | v4 | v5 pass |
| Crash trên upgrade | PLR 206 có | Candidate 207 không tái hiện trên test setup |

**Không đủ để pass nếu chỉ kiểm “database mở được”.** Điều kiện mất dữ liệu là blocker dù report sau này không còn crash.

### 16.5. Khi lỗi thuộc third-party library

Nếu trace chỉ ra library gọi API cũ hoặc mở DB trái lifecycle:
- xác minh phiên bản dependency trong 206;
- đọc release notes/issue upstream;
- cập nhật library tương thích Android API đang hỗ trợ;
- kiểm regression trên API cũ/mới;
- nếu chưa có bản sửa, đánh giá tạm disable một tính năng không thiết yếu một cách có chủ đích;
- không “mute” crash logger rồi tuyên bố đã sửa.

## 17. Sửa AN01: ngăn I/O nặng khi mở Compose list

### 17.1. Không tải toàn body khi list chỉ cần preview

Một DAO dạng:

```kotlin
@Query(
    """
    SELECT *
    FROM notes
    WHERE accountId = :accountId
      AND isRead = 0
    ORDER BY updatedAtMs DESC
    """
)
fun observeUnreadAllEntities(
    accountId: String
): kotlinx.coroutines.flow.Flow<List<NoteEntity>>
```

có nguy cơ tải body dài, hàng chục nghìn rows và sort không ổn định. Đây là **đoạn minh họa** yêu cầu `NoteEntity`/DAO class định nghĩa ở app thật.

Cách thử tối ưu:
- projection chỉ `noteId,title,updatedAtMs`;
- predicate `accountId` và `isRead` ở SQL;
- order `updatedAtMs DESC,noteId DESC` có tie-breaker;
- `LIMIT`/Paging cho list lớn;
- Room `Flow`/Repository chạy I/O đúng scope;
- `LazyColumn` với keys ổn định để render viewport;
- trace main thread/coroutine scheduling;
- giữ background sync WorkManager **không chặn UI**.

### 17.2. Projection và DAO minh họa

```kotlin
package com.example.studybook.data

import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

data class NotePreview(
    val noteId: String,
    val title: String,
    val updatedAtMs: Long
)

@Dao
interface NotesPreviewDao {
    @Query(
        """
        SELECT noteId, title, updatedAtMs
        FROM notes
        WHERE accountId = :accountId AND isRead = 0
        ORDER BY updatedAtMs DESC, noteId DESC
        LIMIT :limit
        """
    )
    fun observeFirstUnread(
        accountId: String,
        limit: Int
    ): Flow<List<NotePreview>>
}
```

**Lưu ý:** Đây là **alternative DAO** cho prototype, không khẳng định schema thật có các cột trên. Không hardcode account A trong production. Nếu có soft delete, cần `deletedAtMs IS NULL` và kiểm index/SQL tương ứng. `Flow<List<...>>` vẫn có thể re-query sau invalidation; test contention với WorkManager.

### 17.3. Test đo timing phải là trial đúng

```kotlin
val startNanos = android.os.SystemClock.elapsedRealtimeNanos()

// Trong suspend instrumentation test, dùng DAO ở mục 17.2.
// Cần import kotlinx.coroutines.flow.first ở đầu file test.
val page = notesPreviewDao.observeFirstUnread(
    accountId = "A",
    limit = 50
).first()

val durationMs =
    (android.os.SystemClock.elapsedRealtimeNanos() - startNanos) /
        1_000_000.0

check(page.size <= 50)
```

Đoạn trên là **sketch** đặt trong coroutine/test scope đã có `notesPreviewDao` được khởi tạo; nó sử dụng đúng DAO của mục 17.2 và đo đến **emission đầu tiên** của Room Flow, không đo thời gian Compose render. Vì projection không trả `accountId`, phép kiểm `page.size <= 50` không chứng minh account isolation: cần test SQL/DAO bằng fixture A/B và query trả `accountId` khi xác minh owner. Không dùng một sample để kết luận p95; dùng **AndroidX Benchmark/Macrobenchmark** và số lần lặp/thiết bị nhất quán khi quyết định release.

### 17.4. Sửa ANR nhưng vẫn phải giữ offline behavior

Khi chuyển code sang background:
- UI nên hiển thị dữ liệu Room local có sẵn dù network offline.
- User edit draft vẫn commit Room transaction.
- WorkManager chỉ đồng bộ outbox khi constraints phù hợp.
- Lỗi HTTP 503 phải giữ operation PENDING và retry đúng policy.
- Không dùng `runBlocking` ở `onCreate` để đợi Worker “sync xong”.
- Trên Back/Logout cần cancel observation account cũ để không render note A cho B.

Regression tests phải bao gồm **offline launch, list, edit, Back, account switch**, không chỉ timing.

## 18. Sửa AC01/PF01: accessibility và memory theo chứng cứ

### 18.1. AC01: nút Save phải có accessible target

Lựa chọn sửa:
- thay icon tự dựng bằng `IconButton` có `contentDescription`;
- dùng kích thước vùng chạm phù hợp (thường ≥48dp theo Material guidance);
- đưa label vào resources cho `vi`/`en`;
- test TalkBack focus/clickability và Compose semantics;
- xem contrast trong light/dark theme.

Không chỉ tô background đỏ hoặc tăng icon image size; vùng chạm và semantics mới là điều người dùng cần.

### 18.2. PF01: memory spike khi xem attachment

Giả thuyết: app decode full-resolution bitmap trước khi scale. Checklist:
- đo kích thước ảnh, RAM thiết bị, peak allocations;
- dùng image loader hỗ trợ resize/downsampling và lifecycle;
- hiển thị thumbnail trong list, load ảnh lớn chỉ ở Detail khi cần;
- loại bỏ giữ Bitmap trong `SavedStateHandle`;
- đóng input streams và giải phóng cache theo thư viện;
- kiểm không lưu ảnh thật vào logs;
- chạy memory profiler trên máy giống thiết bị PLR;
- thêm test cuộn 100 items/Back nhiều lần để xem retained memory.

Bất kỳ patch “giải phóng” nào cũng phải kiểm ảnh vẫn hiển thị đúng và không mất dữ liệu attachment.

### 18.3. Đánh giá warning performance trước khi quyết định

Nếu PF01 chỉ một máy RAM thấp có spike nhưng không crash, vẫn cần:
- repeat on same API/device class;
- traces trước/sau;
- màn/sự kiện khớp video PLR;
- ngưỡng memory theo policy nội bộ;
- user impact và OOM risk;
- tương quan với ANR01 hoặc đây là issue riêng?

Không giả PF01 đã được giải quyết chỉ vì CR01 không còn.

## 19. Regression tests và evidence trước khi upload candidate mới

### 19.1. Một issue → tối thiểu một test có mục tiêu

| Issue | Regression test tốt | Chưa được test này chứng minh |
| --- | --- | --- |
| CR01 | Room MigrationTestHelper v4→v5 + fixture có outbox | App launch trên mọi device |
| AN01 | Android instrumentation/Macrobenchmark list startup, no main-thread blocking | Bảo đảm không có ANR mọi điều kiện |
| CO01 | Compat test trên Android API bị ảnh hưởng, kiểm dependency | OS version tương lai |
| AC01 | Compose semantics + TalkBack/manual contrast | Mọi impairment/device |
| PF01 | Attachment scrolling/heap trace/repeated open-close | Không có mọi memory leak |
| CV01 | Robo script/test login + screenshot coverage | UI chức năng sau login tự động đúng |

### 19.2. Không trộn test sạch với dữ liệu cũ

Đối với CR01, test **fresh install** DB v5 sẽ dễ pass trong khi người dùng nâng từ v4 crash. Phải có v4 seeded upgrade path. Đối với CV01, chỉ tạo fake UI login cho instrumented tests không đảm bảo crawler của Play Console tự login; cần cấu hình crawler và xem PLR mới.

### 19.3. Kiểm artifact và mapping trước upload

```text
Candidate v207 checklist:
[ ] VersionCode tăng (206 -> 207, ví dụ).
[ ] Build từ đúng commit đã review.
[ ] AAB ký theo release policy.
[ ] R8 mapping/symbols v207 được lưu cùng artifact.
[ ] Migration paths 4->5 và các đường upgrade hợp lệ pass.
[ ] Main-thread ANR scenario đã test.
[ ] Compose Save a11y đã test.
[ ] Restricted non-SDK API được thay.
[ ] Offline/online outbox + account isolation pass.
[ ] Play content/login test data an toàn.
[ ] CI unit/instrumentation/macrobenchmark logs lưu.
[ ] Release notes, privacy/data safety/store metadata review khi liên quan.
[ ] Đã gắn owner cho warning chưa giải quyết.
```

Checklist này là **kế hoạch review**, chưa có bằng chứng đã chạy.

### 19.4. Một bảng retest có đủ trạng thái

| Finding | v206 PLR | Local fix v207 | CI/device | v207 PLR | Quyết định |
| --- | --- | --- | --- | --- | --- |
| CR01 | Crash | Migration PR xong | PASS/NOT_RUN | PENDING | Chưa đóng nếu policy đòi PLR |
| AN01 | ANR | Projection/Paging PR xong | PASS/NOT_RUN | PENDING | Cần report/cross-device |
| CO01 | Restricted API warning | Dependency updated | PASS/NOT_RUN | PENDING | Cần xác minh API |
| AC01 | Touch target | UI fixed | PASS/NOT_RUN | PENDING | Check TalkBack/PLR |
| PF01 | Memory spike | Traces pending | NOT_RUN | PENDING | Chưa kết luận |
| CV01 | Login coverage gap | Credentials/Robo updated | NOT_RUN | PENDING | Chưa biết crawler đi được |

**Không ghi `FIXED` chỉ vì merge PR** nếu chưa có regression test hoặc build Play tương ứng. Có thể dùng trạng thái `FIXED_IN_CODE` và `VERIFICATION_PENDING` để minh bạch.

## 20. Quy trình retest: từ issue đến pre-launch report mới

### 20.1. Dòng kiểm chứng chuẩn

```text
Read PLR for versionCode 206
   |
   v
Classify issues + assign owners
   |
   v
Reproduce on lab-like emulator/device
   |
   v
Fix code/migration/crawler settings
   |
   v
Unit + instrumented tests + manual checks
   |
   v
Build signed candidate versionCode 207
   |
   v
Upload to intended Play test track
   |
   v
Check 207 Pre-launch report status
   |
   +--> Testing in progress -> PENDING
   |
   +--> Test failed -> INVESTIGATE_INFRA/CRAWL
   |
   +--> Report available -> Compare SAME issue paths
   |
   v
Review GO / NO-GO / NEEDS_EVIDENCE
```

Trình tự đúng không thể bỏ qua “candidate report” nếu policy của đội đòi kiểm bằng Google. Nếu tool chưa tạo report vì năng lực lab, đánh `NOT_AVAILABLE` và cân nhắc test chứng cứ bổ sung theo policy, **không mạo nhận PLR pass**.

### 20.2. Tại sao không sửa report cũ?

Một finding thuộc binary `versionCode=206`. Code sửa ở local/commit khác không thay chương trình mà Google đã chạy cho 206. Muốn xác nhận hết lỗi cần build mới, kiểm đúng version và run mới. Nếu report mới không hiện lỗi nhưng crawler không đi đến route đó, **chưa chứng minh root cause đã hết**.

### 20.3. Cách so sánh mà không bị lừa bởi coverage

Ví dụ:
- PLR 206: crawler vào Notes, crash.
- PLR 207: crawler chỉ ở Login, không crash.

**Sai:** “Đã sửa CR01 vì 207 không có crash.”

**Đúng:** “207 chưa chạm Notes/upgrade path nên coverage thấp; dùng Room migration regression + device upgrade test để chứng minh phần đã sửa, và khắc phục crawler credentials/Robo path để PLR có giá trị hơn.”

So cùng **route, data state, device API/ABI, startup mode** càng gần càng tốt. Không cần mọi thiết bị giống hệt nếu lab chọn khác, nhưng ghi khác biệt trước khi so sánh.

### 20.4. Có thể kiểm bằng Firebase Test Lab bổ sung

Khi Play crawler không tái hiện:
- dùng Firebase Test Lab instrumentation run với app/test APKs;
- chọn device model/OS cụ thể từ catalog (không giả mọi model có sẵn);
- gửi test session data synthetic;
- xuất test results/stack/log/traces theo quyền;
- chạy API-matrix cho compat/migration/WorkManager;
- nhớ đây là **custom test result**, không tự biến thành PLR của AAB 207.

## 21. Release gate và staged rollout khi còn findings

### 21.1. Quyết định ba trạng thái

- **GO:** không còn P0/P1 thuộc phạm vi bắt buộc; các test/coverage release gate đủ; open issues thấp có owner và acceptance rõ.
- **NO-GO:** crash/ANR/data-loss/access-control issue chưa sửa hoặc không đủ bằng chứng khắc phục; dừng tiến trình phát hành.
- **NEEDS_EVIDENCE:** report pending, failed, không vào được core route hoặc kết quả test chưa đủ; chưa xác nhận điều kiện GO.

Đây là **chính sách release của đội** trong bài, không phải enum/automatic rule do Google Play áp dụng.

### 21.2. Ví dụ biên bản quyết định cho v206

```text
Release: com.example.studybook / 2.6.0 / versionCode 206
Evidence: PLR 206, 8 successfully tested devices
Decision: NO-GO (internal release gate)

Blocking:
  CR01 = Room upgrade crash on 2 lab devices
  AN01 = list-open ANR on 1 lab device
  CO01 = restricted API compatibility risk pending

Needs investigation:
  PF01 = memory spike during attachment preview
  CV01 = crawler blocked at Login on 3 tested devices

Accessibility:
  AC01 = Save button touch target; fix and verify

Next artifact:
  v207 after migration + ANR + dependency fixes,
  test data setup and retests.
No production rollout authorized by this decision.
```

“Không cho production rollout” là **quyết định giả định của tình huống**. Không có lệnh phát hành nào được thực hiện.

### 21.3. Staged rollout là công cụ giảm phạm vi, không phải thay test

Theo Google Play Help:
- staged rollout phát hành **một bản cập nhật** cho một tỷ lệ người dùng, rồi có thể tăng dần;
- không dùng cho **lần publish app đầu tiên**;
- tỷ lệ **không tự tăng** nếu đội không điều chỉnh;
- có thể halt/resume theo cơ chế Play;
- halt **không thu hồi phiên bản khỏi thiết bị người dùng đã nhận update**.

Vì thế **không đưa bản có P0 migration crash lên 1% chỉ để “thử xem sao”**. Những người nằm trong 1% vẫn có dữ liệu thật và có thể bị chặn mở app. Hãy xử lý P0 trước khi bắt đầu.

### 21.4. Monitoring sau khi một bản đạt GO

Với update đã đạt QA/PLR gate:
1. Bắt đầu staged rollout theo mức được phê duyệt.
2. Theo dõi **Android vitals**, crash/ANR và support tickets sau khi users nhận update.
3. Theo dõi outbox pending age/data integrity/failed sync theo telemetry **không có PII**.
4. Tăng tỷ lệ theo quyết định có người chịu trách nhiệm, không tự tăng chỉ vì PLR xanh.
5. Nếu có crash/data-loss, halt rollout và phân tích; xử lý người dùng đã cập nhật bằng bản vá/version mới hoặc phương án phục hồi.
6. Ghi các mốc version, %/thời gian/địa điểm và quyết định.

**Phân biệt:** Android vitals là tín hiệu từ người dùng thực **sau phát hành**, không là báo cáo của crawler pre-launch. Một bản PLR tốt vẫn cần monitoring.

### 21.5. Managed publishing và review khác report

Google Play có cơ chế **Managed publishing** giúp kiểm soát thời điểm một số thay đổi đã qua review được xuất bản (tùy điều kiện/tính năng); theo tài liệu, không sẵn cho lần xuất bản app đầu. **Nó không tự động sửa PLR issue**, không thay policy approval và không đảm bảo mọi thay đổi đều chờ vì có ngoại lệ.

Việc một release được Google phê duyệt theo chính sách **không chứng minh app không crash**; việc pre-launch report sạch **không thay yêu cầu App content, Data safety, target API và Google Play review**. Tách các cổng kiểm duyệt này trong release checklist.

## 22. Các sai lầm thường gặp khi đọc pre-launch report

### 22.1. Triệu chứng, cách hiểu sai và bước chẩn đoán

| Triệu chứng | Kết luận sai thường gặp | Cách làm đúng |
| --- | --- | --- |
| Overview không thấy error | “Mọi chức năng đã được kiểm và pass” | Xem Screenshots/coverage và test routes đã tới |
| `Testing in progress` | “Report đang xanh” | Đánh `PENDING`, chưa có kết quả |
| `Test failed` | “App chắc chắn crash” | Tách crawler/installer/credential/infra failure khỏi app defect |
| Report không được sinh | “Không có issue nên GO” | Kiểm track, lab capacity và test thay thế |
| Two crash occurrences | “Có hai root causes” | Nhóm theo stack signature, device và trigger |
| Crash 2/8 lab devices | “25% users crash” | Chỉ là 25% thiết bị lab tested, không phải user population |
| Crash trace bị `a.b.c` | “Không debug được” | Dùng mapping R8 đúng artifact |
| Không có stack cho ANR | “Không có ANR” | Lấy device/trace khác, ANR có thể thiếu stack |
| Non-SDK warning | “Chỉ cảnh báo, không cần sửa” | Kiểm API có restricted và dependency |
| Memory spike | “Chắc Room memory leak” | Xem video/action, image decode, heap, Flow |
| FPS metric trống | “App jank bằng 0” | FPS có thể chỉ cho game loop/thiết bị hỗ trợ |
| Screenshot chỉ có Login | “Notes không có bug” | Crawler chưa vào được Notes |
| Blank screenshot | “Ứng dụng crash” | Xem Loading, auth, timeline, logs/stack |
| Missing screenshot device | “Máy đã pass” | Xem unavailable/incompatible |
| Save icon thiếu label | “Minor, luôn có thể ship” | Kiểm tác động TalkBack lên tác vụ cốt lõi |
| Icon to 48dp nhưng click area 20dp | “Đã sửa touch target” | Đo vùng chạm thực + semantics |
| UI hiển thị A/N01 từ cache | “Backend access-control ổn” | Test authorization server/Room account |
| Test credentials tự động không vào | “Login production lỗi” | Xem WebView/OTP/captcha/credential setup |
| Credentials ở App access | “PLR chắc vào được” | Kiểm PLR Settings và crawler coverage |
| `-p PACKAGE` App Link hoạt động | “Domain đã verified” | Test resolver từ browser không ép package |
| Chỉ sửa local code | “PLR 206 đã khỏi lỗi” | Upload candidate 207 và xác nhận |
| PLR 207 không crash nhưng chỉ thấy Login | “CR01 đã được Google chứng minh hết” | Upgrade regression và fix crawler coverage |
| Unit tests xanh | “Room migration và Compose UI chắc tốt” | Instrumented/test device/API |
| Fresh install pass | “User upgrade v4→v5 sẽ pass” | Seed v4 migration test và run upgrade |
| R1 vẫn PENDING sau retry 503 | “Worker đã fail vĩnh viễn” | Theo outbox policy, retry là đúng nếu không có ACK |
| R1 thành ACK khi server chưa xác nhận | “Đồng bộ nhanh hơn” | Đây là nguy cơ mất/sai dữ liệu, chặn phát hành |
| Staged rollout 1% | “Không có rủi ro data-loss đáng kể” | 1% vẫn là người dùng thật; sửa P0 trước |
| Halt rollout | “Đã gỡ phiên bản khỏi máy users” | Halt không tự downgrade người đã cập nhật |
| Play review approved | “PLR đã pass mọi vấn đề” | Policy review và quality testing là hai trục khác nhau |
| Screenshot/video có nội dung riêng tư | “Có thể upload công khai vì từ lab” | Sanitize, test account và quyền xem artifacts |
| Cảnh báo trên một OEM | “Không đáng sửa” | Kiểm tác vụ, số lượng user dự kiến và root cause |
| Lỗi không reproduce trên máy dev | “False positive” | Tái hiện cùng API/ABI/locale/build và investigate |
| Issue được mark fixed trong tracker | “Report mới đã xác nhận” | Ghi `FIXED_IN_CODE` khác `VERIFIED_ON_ARTIFACT` |

### 22.2. Thứ tự điều tra thực tế

1. **Đúng artifact chưa?** Package, versionCode, track, SHA, upload time.
2. **Report thực sự hoàn tất chưa?** Available, in progress, failed hay không có.
3. **Những device nào đã test thành công?** Mẫu số, unavailable/incompatible.
4. **Crawler đã vào màn có rủi ro chưa?** Login, Notes, Detail, Settings, deep link.
5. **Lỗi thuộc Stability, Performance, Accessibility hay coverage?**
6. **Có stack/screenshot/video/trace không?** Dữ liệu đủ để tái hiện?
7. **Lỗi xảy ra khi fresh install hay upgrade có DB cũ?**
8. **Phiên Android/API/ABI và locale có ảnh hưởng không?**
9. **Mapping/symbols của version đó có đúng không?**
10. **Tính năng bị ảnh hưởng có cốt lõi/dữ liệu offline/quyền truy cập không?**
11. **Có regression test phù hợp ở tầng Room/Compose/Worker/OS không?**
12. **Có cần thay developer test account/Robo script để tăng coverage không?**
13. **Fix có làm mất ghi chú, outbox, attachment hoặc kéo theo bug mới không?**
14. **Đã thử trên binary release-like/build mới chưa?**
15. **New PLR đã chạy đúng route chưa?**
16. **Có đủ dữ liệu cho GO, NO-GO hay NEEDS_EVIDENCE?**
17. **Nếu GO, có plan staged rollout + Android vitals monitoring không?**

### 22.3. Đừng tối ưu số “issue count” bằng cách làm crawler mù

Một anti-pattern nguy hiểm là:
- ẩn nút Edit/Delete chỉ khi nhận ra Test Lab;
- không cho crawler mở màn đang crash;
- bỏ login credentials cho khỏi phát hiện lỗi sau login;
- chuyển startup sang màn trắng mà crawler không đi tiếp;
- tắt toàn bộ chức năng online bằng device-detection để làm report “đẹp”.

Điều đó không làm ứng dụng tốt hơn và có thể làm sai tín hiệu đánh giá. Nếu cần **test-specific configuration** (server sandbox, demo account), phải minh bạch, không che chức năng/rủi ro của production build. Mục tiêu là tăng coverage và sửa lỗi, không qua mặt crawler.

### 22.4. Vì sao một số warning cần chủ sở hữu chuyên môn khác nhau?

- Crash migration: Android data engineer + QA.
- ANR: Android UI/performance + data if Room involved.
- Non-SDK: Android platform/dependency owner.
- Compose accessibility: UI/a11y specialist.
- Memory media: image/loading/performance owner.
- Login crawl: QA/release engineer và auth team.
- Privacy/security: security/privacy reviewer.
- Production rollout: release manager/product owner.

Người quản lý phát hành cần nhìn tổng thể, không tự thay kết luận chuyên môn nếu root cause chưa có bằng chứng.

## 23. Ma trận hồi quy trước khi phát hành

### 23.1. Bốn nhóm kiểm thử

| Nhóm | Mục tiêu | Nguồn kiểm chứng |
| --- | --- | --- |
| **PLR** | Thấy lỗi phát sinh khi crawler chạy artifact trên device lab | Play Console Overview/Details/screenshots |
| **Instrumented tests** | Test logic thực hiện bằng Android runtime | Room/Compose/Navigation/WorkManager |
| **Manual/device** | Các tình huống UX/permission/hardware khó tự động | Emulator/physical device, log/trace |
| **Release readiness** | Điều kiện publish, monitoring, rollback response | CI gate, tracker, Play track và owner |

Không lấy một test duy nhất thay mọi nhóm; có thể chạy song song để giảm thời gian nhưng evidence phải gắn nguồn.

### 23.2. Ma trận 45 tình huống đề xuất

| ID | Đầu vào/thiết bị | Phép kiểm | Kỳ vọng |
| --- | --- | --- | --- |
| PL01 | 206/closed | PLR available | Có report gắn đúng version |
| PL02 | 207/closed pending | Overview | Ghi PENDING, không PASS |
| PL03 | 207/closed test failed | Error | Triage vì test chưa hoàn tất |
| PL04 | Không report | Track/lab capacity | NOT_AVAILABLE, không GO giả |
| PL05 | Lab 10 selected | Coverage | 8 tested, 1 unavailable, 1 incompatible |
| PL06 | Lab 8 tested | Crash devices | 2/8 = 25% **lab**, không user |
| PL07 | CR01 API 34 | Upgrade DB v4→v5 | Reproduce crash trước fix |
| PL08 | CR01 fix | MigrationTestHelper | Data preserved, schema validated |
| PL09 | CR01 fresh install | Room v5 | Hoạt động nhưng không thay upgrade test |
| PL10 | CR01 account IDs | A/N01 và B/N01 | Không ghi đè giữa accounts |
| PL11 | CR01 outbox | R1=PENDING | Không mất/ACK giả |
| PL12 | CR01 mapped stack | R8 mapping 206 | Stack đọc được đúng version |
| PL13 | AN01 device API | Mở unread list | Không block main thread |
| PL14 | AN01 high data | 12.000 unread A | Paging/projection và UX mượt |
| PL15 | AN01 mixed workload | Room read + Worker write | Không deadlock/ANR |
| PL16 | CO01 new API | Restricted non-SDK call | Không dùng hidden API |
| PL17 | CO01 old API | Fallback | Không regress OS cũ |
| PL18 | AC01 icon Save | Compose semantics | Nhãn rõ, click action |
| PL19 | AC01 touch | Device + scanner | Vùng chạm đủ lớn |
| PL20 | AC01 localization vi | Screenshot/Compose | Labels/truncation hợp lệ |
| PL21 | AC01 dark theme | Contrast | Khả dụng theo guideline |
| PL22 | PF01 attachment preview | Memory trace | Không OOM/retained bitmap sai |
| PL23 | PF01 list 100 attachments | UI scroll | Không preload full-resolution |
| PL24 | CV01 credentials | PLR Settings | Test account hợp lệ, không PII |
| PL25 | CV01 WebView auth | Robo script | Crawler tới Notes hoặc ghi gap |
| PL26 | CV01 screenshot | Device clusters | Notes/Detail thực sự có |
| PL27 | Deep link test 1 | `notes?filter=unread` | Auth gate và route đúng |
| PL28 | Deep link security | Crafted URL | Không bypass account |
| PL29 | Offline user | Room notes local | Vẫn đọc/viết draft |
| PL30 | HTTP 503 | WorkManager outbox | R1 vẫn pending, retry |
| PL31 | Server ACK R1 | Room transaction | Mark ACKED đúng operation |
| PL32 | Logout A→B | Late Worker | Không gửi R1 bằng token B |
| PL33 | Android API matrix | 30/34/35 | Crash/compat consistency |
| PL34 | Old device upgrade | DB v4 large | Không mất data, upgrade acceptable |
| PL35 | Low storage upgrade | DB migration | Error/recovery không corrupt |
| PL36 | PLR 207 no crash | Crawler paths | Confirm covered route trước khi close |
| PL37 | PLR screenshots | Privacy | Chỉ test data, không secret |
| PL38 | Closed track v207 | AAB identity | Đúng code/signing/commit |
| PL39 | CI unit tests | Kotlin logic | PASS với report |
| PL40 | CI Android tests | Room/Compose | PASS trên device |
| PL41 | Perf trials | Startup/list p95 | Theo budget đội tự chọn |
| PL42 | Release decision | P0/P1 unresolved | NO-GO |
| PL43 | Report not finished | Pending | NEEDS_EVIDENCE |
| PL44 | Staged update | Small % rollout | Theo dõi Android vitals |
| PL45 | Production serious crash | Halt/patch | Bảo vệ users đã cập nhật |

**Đây là ma trận đề xuất, chưa có ca nào chạy trong dự án thật.** Ghi `PASS/FAIL/NOT_RUN`, commit, versionCode, Android API/ABI, timestamp, source evidence và người duyệt. Mỗi case có thể thuộc test job riêng; không cộng các lỗi của ba bản build khác nhau thành một release.

### 23.3. Bảng bằng chứng tối thiểu để kết luận

| Trường | Ví dụ cần điền sau khi kiểm |
| --- | --- |
| App/package | `com.example.studybook` |
| Candidate version | `207` |
| PLR report state | Available/Pending/Failed |
| Lab tested count | Số thành công, unavailable, incompatible |
| Blocking issues | IDs và severity nội bộ |
| Affected routes | Login, Home, Notes, Detail, Settings |
| Crash stack mapping | Mapping đúng version hay không |
| Regression | Test names, commit SHA, reports |
| Device test | Model/API/ABI/locale, logs/trace |
| Crawl coverage | Screen clusters/video/credentials |
| Open risks | P2/P3 và lý do chấp nhận/không |
| Owner | Release engineer + reviewer |
| Decision | GO / NO-GO / NEEDS_EVIDENCE |
| Re-evaluation | Mốc khi candidate/report có dữ liệu |

Không để cột evidence chỉ chứa “ok em check rồi”. Một người không tham gia sửa lỗi phải có thể truy lại build, báo cáo và test nào hỗ trợ quyết định.

### 23.4. Mẫu checklist phát hành gắn PLR

```text
[ ] AAB đúng applicationId/versionCode/track.
[ ] Build/revision và mapping/symbols được lưu.
[ ] Report cho candidate đúng version có trạng thái rõ.
[ ] Có danh sách devices tested/unavailable/incompatible.
[ ] Stability errors được triage/resolve theo gate.
[ ] Crash/ANR đường cốt lõi có regression test.
[ ] OS compatibility và restricted API được kiểm.
[ ] Performance warnings có traces khi cần.
[ ] Accessibility (Save/Delete/filter) dùng được.
[ ] Screenshots/video cho thấy core routes được crawl.
[ ] Test account/sandbox không có dữ liệu thật.
[ ] CI unit + instrumented tests đủ và pass.
[ ] Room schema migration + outbox integrity pass.
[ ] WorkManager offline/ACK contract được kiểm.
[ ] Security/App Links/account isolation không regress.
[ ] P0/P1 còn lại = 0 theo release policy.
[ ] Findings chưa xác minh được ghi trạng thái chính xác.
[ ] Android vitals/support monitoring plan tồn tại.
[ ] Staged rollout/halt decision owner được chỉ định.
[ ] GO/NO-GO đã được người có thẩm quyền duyệt.
```

Checklist không tự đưa ứng dụng lên Production. Chỉ người có quyền trong Play Console và policy của tổ chức mới thao tác phát hành.

## 24. Bài thực hành tổng hợp: quyết định có phát hành v206 không?

### 24.1. Đề bài

Bạn là kỹ sư Android phụ trách phát hành ứng dụng **Sổ tay học Android**. Bản cập nhật `versionName=2.6.0-rc1`, `versionCode=206`, package `com.example.studybook` đã được đưa lên closed testing, và Google Play Console sinh một pre-launch report. Ứng dụng có:
- Kotlin, Jetpack Compose, ViewModel/StateFlow;
- Room schema v5, thiết bị người dùng có thể còn DB v4;
- WorkManager outbox offline-first;
- note theo tài khoản, A/N01 và B/N01 có thể trùng `noteId`;
- login bằng tài khoản A-test riêng cho lab.

**Kết quả report giả lập và tách biệt khỏi dữ liệu thật:**
- **10 devices selected**; **8 tested successfully**, **1 unavailable**, **1 incompatible**.
- **CR01:** crash lúc mở app trên 2/8 thiết bị thành công khi database v4 được nâng lên v5.
- **AN01:** ANR trên 1/8 khi danh sách unread tải quá nhiều body.
- **CO01:** restricted non-SDK API trên 1/8.
- **AC01:** nút Lưu nháp touch target nhỏ trên 4/8.
- **PF01:** memory spike khi mở ảnh đính kèm trên 1/8.
- **CV01:** crawler dừng ở Login trên 3/8, không đi tới Notes.
- Có screenshots/video/stack trace ở một số finding, không bảo đảm tất cả.
- Nhóm có CI unit tests xanh nhưng **chưa có migration test v4→v5**.
- Team định sử dụng staged rollout production **1%** nếu được phép.

**Bộ dữ liệu kiểm upgrade v4:**

| Account | Note | isRead | Body | Expected |
| --- | --- | --- | --- | --- |
| A | N01 | false | `Kotlin` | Giữ nguyên |
| A | N02 | true | `Room` | Giữ nguyên |
| A | N03 | false | `Compose` | Giữ nguyên |
| B | N01 | false | `Private B` | Không lẫn A |
| A | R1 outbox | PENDING | Operation giả | Không biến mất/ACK giả |

**Điểm cần nhớ:** CR01/AN01/CO01/AC01/PF01/CV01 có thể xuất hiện trên **các tập thiết bị chồng nhau**. Không cộng số thiết bị phát hiện từng lỗi để tính “tổng thiết bị có bug”.

### 24.2. Phần A — đọc báo cáo đúng bối cảnh

1. Ghi `applicationId`, versionCode, versionName và track.
2. Mở đúng **Test and release → Testing → Pre-launch report → Overview**.
3. Phân biệt errors/warnings/minor và các mục chi tiết.
4. Đếm successful/unavailable/incompatible devices; xác định denominator đúng cho crash.
5. Tính `2/8` dưới dạng phần trăm **thiết bị lab**, không gọi là crash rate thực.
6. Nêu vì sao 3/8 kẹt Login là **coverage gap**, không là “test tất cả Notes pass”.
7. Viết hai nguyên nhân khả dĩ crawler không đăng nhập được và cách xác minh.
8. Nêu cần screenshot/video/stack nào cho CR01 và AN01.
9. Nêu vì sao report status `Testing in progress` ở version 207 không nghĩa là pass.
10. Tách Android vitals và Play Console policy review khỏi PLR.

### 24.3. Phần B — phân loại ưu tiên

11. Xếp CR01 theo P0/P1/P2/P3 và giải thích.
12. Xếp AN01 và đề xuất người chịu trách nhiệm.
13. Xếp CO01 nếu interface đang restricted trên API mới.
14. Xếp AC01 khi nút Lưu không có hit target tốt với người dùng trợ năng.
15. Xếp PF01 khi mới có một spike, chưa có OOM/trace lặp.
16. Đặt CV01 là `COVERAGE_GAP` hoặc trạng thái tương đương.
17. Cho biết quyết định **GO/NO-GO/NEEDS_EVIDENCE** ngay với 206.
18. Vì sao staged rollout 1% không phải giải pháp hợp lý cho crash migration?
19. Nêu bằng chứng cần có mới được chuyển quyết định sang GO.
20. Nêu cách ghi owner và due date mà không phát minh thời gian fix.

### 24.4. Phần C — tái hiện và sửa crash migration

21. Tạo database fixture v4 có A/N01/N02/N03 và B/N01.
22. Seed R1=PENDING.
23. Viết `Migration(4,5)` đúng thay đổi schema thật, đăng ký trên Room Builder.
24. Test upgrade v4→v5 với `MigrationTestHelper`.
25. Kiểm 4 notes, count unread A=2, account ownership và body.
26. Kiểm R1 vẫn PENDING, không ACK giả.
27. Giải thích vì sao fresh-install v5 test không chứng minh upgrade an toàn.
28. Giải thích vì sao không dùng destructive fallback với ghi chú offline.
29. Khi stack bị rút gọn bởi R8, cần file nào và phải khớp version nào?
30. Test API/ABI/locale theo report, không chỉ máy developer.

### 24.5. Phần D — ANR, accessibility, performance

31. Đề xuất projection/query trang đầu cho list unread A (không `SELECT *` body).
32. Đề xuất dùng Paging/LazyColumn và account-scoped query.
33. Chỉ ra đường main-thread I/O và cách dùng trace/StrictMode tìm ANR.
34. Viết Compose IconButton có contentDescription cho nút Lưu/Xóa.
35. Xác minh hit target ≥ 48dp và TalkBack behavior bằng test phù hợp.
36. Đề xuất kiểm tra contrast ở dark/light theme và `vi`/`en`.
37. Nêu cần thu heap/timeline evidence gì cho PF01.
38. Nêu vì sao p95 user-visible list latency không thể đọc trực tiếp từ một CPU chart.
39. Mô tả kiểm offline/WorkManager khi backend trả 503 và sau ACK của R1.
40. Nêu một test phát hiện lẫn A/N01 và B/N01.

### 24.6. Phần E — chuẩn bị artifact 207 và retest

41. Khi sửa xong code, tạo candidate `versionCode=207`; ghi SHA/track/artifact.
42. Chạy unit/Android instrumentation/MigrationTestHelper và các test UI/OS được chỉ định.
43. Lưu R8 mapping/symbols **v207**, không dùng mapping 206 cho 207.
44. Cập nhật test account + Robo script/deep link nếu CV01 còn.
45. Kiểm candidate report có **Available** và crawler đã đi đúng đường CR01/AN01 không.
46. Nếu PLR 207 chỉ có screenshot Login, nêu vì sao không đóng CR01 chỉ dựa vào không thấy crash.
47. Mô tả điều kiện để chấp nhận warning P2/P3 còn lại có owner.
48. Lập quyết định phát hành và monitoring Android vitals sau khi đủ evidence.

### 24.7. Bảng kiểm người học phải điền

| Hạng mục | Expected | Actual |
| --- | --- | --- |
| Artifact | 206/closed theo đề |  |
| Successful devices | 8, không phải 10 |  |
| CR01 on lab | 2/8 = 25% lab devices |  |
| CR01 priority | P0, NO-GO |  |
| AN01 priority | P0/P1, blocker theo policy |  |
| CO01 priority | Kiểm restricted API |  |
| CV01 | COVERAGE_GAP |  |
| Room migration | v4→v5, no data loss | PASS/FAIL/NOT_RUN |
| Account isolation | A/N01 không lẫn B/N01 | PASS/FAIL/NOT_RUN |
| Outbox integrity | R1 PENDING cho đến ACK | PASS/FAIL/NOT_RUN |
| Compose accessibility | Save/ Delete đúng labels/target | PASS/FAIL/NOT_RUN |
| Performance | Repeat traces/benchmark đúng workload | PASS/FAIL/NOT_RUN |
| v207 local candidate | Đã build đúng SHA/version | PASS/FAIL/NOT_RUN |
| v207 new PLR | Report mới, core route covered | PASS/FAIL/NOT_RUN |
| Release decision | GO/NO-GO/NEEDS_EVIDENCE |  |

**Quy tắc:** Số liệu đề là giả định. Người học có thể giải lý thuyết mà ghi `NOT_RUN` cho việc chưa thật sự thực thi trên thiết bị/Play Console. Không gọi kết quả từ bài là Play Console PASS thật.

### 24.8. Rubric tự đánh giá

| Tiêu chí | Tỉ trọng | Dấu hiệu đạt |
| --- | ---: | --- |
| Đọc artifact/report/coverage | 20% | Đúng version/track, mẫu số 8 |
| Phân loại lỗi và release gate | 20% | NO-GO do CR01/AN01, không 1% rollout |
| Reproduce và migration safety | 20% | DB v4→v5, A/B/R1 intact |
| Hiệu năng/Compose/a11y | 15% | ANR, memory và touch target có phương pháp |
| Retest trên artifact mới | 15% | 207, CI/device/PLR và coverage so đúng |
| Evidence, privacy, owner | 10% | Có report, không PII/secret |
| **Tổng** | **100%** | Không có blocker dữ liệu bị che |

## 25. Đáp án tự đối chiếu

### 25.1. Đúng mẫu số và phân phối

```text
Devices selected             = 10
Successfully tested          = 8
Unavailable                  = 1
Incompatible                 = 1
Check: 8 + 1 + 1             = 10

CR01 detected on lab devices = 2
Lab detection share          = 2 / 8 × 100% = 25%

Không nói 25% người dùng sẽ crash.
Không cộng các issue counts vì tập thiết bị chồng nhau.
```

Trong báo cáo thật, số selected/unavailable/incompatible phải đọc từ chính report của Google; không lấy số giả của bài thay số thật.

### 25.2. Đúng quyết định cho 206

**NO-GO** vì crash migration ngăn người dùng có DB v4 mở app và ANR khi xem Notes — đây là hai đường cốt lõi và có nguy cơ dữ liệu offline. Một staged rollout 1% vẫn phơi người dùng thật trước lỗi và không phải thay thế test.

CV01 tiếp tục là **COVERAGE_GAP**; CO01 phải được xử lý theo restriction severity; AC01 cần sửa theo tác động đến nút Lưu; PF01 cần thêm profiler/replication. Việc chúng chưa được xác nhận hết không làm CR01 mất hiệu lực.

### 25.3. Migration đúng bằng chứng

```text
Before DB v4:
  A/N01 unread, body=Kotlin
  A/N02 read,   body=Room
  A/N03 unread, body=Compose
  B/N01 unread, body=Private B
  A/R1=PENDING

After DB v5:
  Exactly same logical notes/account/body/read state
  A unread IDs = {N01, N03}
  B/N01 still isolated
  R1 still PENDING
  New schema validated by Room

Fail if any content lost, account mixed,
R1 removed or incorrectly ACKED.
```

Việc DB mở không crash **chưa đủ** nếu note/outbox sai. `MigrationTestHelper` phải dùng exported schemas/version hợp lệ; một fresh-install DB v5 không kiểm đường nâng từ v4.

### 25.4. Đáp án các cảnh báo còn lại

- **AN01**: dùng ANR trace/StrictMode/Perfetto để phát hiện main-thread blocking; thử projection/limit/Paging và UI-state Loading, đo trên device tương đương, không chỉ thay exception handler.
- **CO01**: thay non-SDK restricted call bằng public SDK/AndroidX hoặc cập nhật dependency, test API ảnh hưởng.
- **AC01**: dùng accessible controls có label, chạm ≥48dp và thử TalkBack, không chỉ tăng kích cỡ icon.
- **PF01**: xem image decode/downsampling/cache/heap trước khi quy cho Room.
- **CV01**: kiểm test credentials, OTP/WebView limitations, Robo script/deep links và screenshots trước khi coi phần sau Login đã được crawl.

### 25.5. Vì sao 207 không tự nhiên có kết quả?

Code sửa xong ở local là trạng thái `FIXED_IN_CODE`. Sau khi upload 207:
- PLR có thể còn `Testing in progress`;
- có thể `Test failed` do test infrastructure;
- có thể chạy nhưng không vào được Notes;
- có thể chọn devices khác 206;
- có thể phát hiện lỗi mới do bản sửa.

Do đó cần **đọc report của 207 đúng artifact, kiểm coverage và test evidence**. Chỉ khi xác nhận đủ release-gate và không còn blocker mới chuyển GO. Nếu PLR chưa đủ, ghi `NEEDS_EVIDENCE` và chạy test bổ sung thay vì đánh dấu pass giả.

### 25.6. Đáp án về staged rollout và monitoring

Nếu 207 đạt điều kiện GO:
- thực hiện production update theo phê duyệt;
- có thể staged rollout mức nhỏ cho **bản cập nhật**;
- theo dõi Android vitals, dữ liệu support/telemetry và số lỗi offline-sync trên user devices;
- không tự động tăng phần trăm nếu chưa có quyết định;
- nếu có dữ liệu lỗi/crash mới, **halt rollout** để giới hạn tiếp xúc, nhưng người đã update vẫn có version đang cài;
- chuẩn bị bản sửa version mới và phương án phục hồi dữ liệu thật.

Không gọi `halt rollout` là “rollback toàn bộ thiết bị”. Với lần phát hành app đầu, staged rollout không hoạt động như staged update theo tài liệu Google.

### 25.7. Một biên bản đạt yêu cầu

```text
Release under review: 2.6.0-rc1 / versionCode 206
Report: PLR 206, closed testing, available
Devices: 8 tested / 1 unavailable / 1 incompatible

Decision: NO-GO
Reason:
  CR01 P0 Room v4->v5 migration crash
  AN01 P0/P1 ANR in core unread list

Action:
  Fix migration with account/outbox integrity tests
  Fix list startup/ANR
  Triage non-SDK/a11y/memory findings
  Enable login crawler coverage
  Build candidate 207 and retest

Release manager: [role to be assigned]
Next review: after evidence for candidate 207
Production rollout: NOT AUTHORIZED
```

Giá trị trên là **đáp án của bài giả lập**, không phải thông báo một ứng dụng thực bị chặn phát hành.

## 26. Câu hỏi tự kiểm tra

**1. Pre-launch report là gì?**  
Báo cáo kiểm thử tự động của Google Play trên artifact đã upload, gồm những findings và thiết bị/đường đi được crawler quan sát, không phải chứng nhận mọi chức năng đúng.

**2. Report được tạo sau mọi upload đúng thời điểm cố định không?**  
Không. Google tạo theo điều kiện và năng lực device lab; cần kiểm trạng thái report thay vì giả luôn có.

**3. Nơi mở Overview theo tài liệu Play Console?**  
`Test and release → Testing → Pre-launch report → Overview`.

**4. Details gồm những tab chính nào?**  
`Stability`, `Performance`, `Accessibility` và `Screenshots`.

**5. Android compatibility warnings nằm ở đâu?**  
Có thể nằm trong `Stability → OS compatibility` cùng các warnings non-SDK interface.

**6. `Testing in progress` có nghĩa là PASS không?**  
Không, report chưa có kết quả hoàn chỉnh.

**7. `Test failed` có chứng minh app crash không?**  
Không nhất thiết; có thể do crawler/login/install/device infrastructure.

**8. Report hoàn tất nhưng không có lỗi có chứng minh mọi route đã được kiểm không?**  
Không. Cần xem screenshots/video/crawl coverage và test paths.

**9. PLR khác Android vitals ở đâu?**  
PLR đến từ crawler trên thiết bị lab trước phát hành; Android vitals phản ánh tín hiệu từ thiết bị người dùng sau phân phối.

**10. Crash từ lab PLR có cộng vào user crash stats không?**  
Không. Theo tài liệu Play Console, crashes của thiết bị PLR không ảnh hưởng crash statistics của người dùng.

**11. PLR có thay Google Play review về chính sách không?**  
Không; app access, Data safety, chính sách và target API cần được kiểm riêng.

**12. `versionCode` quan trọng thế nào trong triage?**  
Nó giúp gắn finding, stack/mapping và candidate binary đúng bản; versionName alone không đủ làm ID duy nhất.

**13. Vì sao mapping của 207 không nên dùng với stack 206?**  
Tên lớp/hàm sau R8 có thể thay đổi theo binary, dẫn tới deobfuscation sai.

**14. R8 mapping và native symbols có mục đích gì?**  
Giúp dịch stack traces bị obfuscate/stripped về tên có ý nghĩa khi điều tra crash/ANR.

**15. Dùng screenshot/video để làm gì ngoài xem layout?**  
Để biết crawler đi tới route nào, thao tác nào gây lỗi và có bị kẹt login/permission/Loading không.

**16. Screenshot chỉ có Login có nghĩa màn Notes pass không?**  
Không, đó thường là coverage gap.

**17. Error, warning, minor trong report có thay priority nội bộ P0/P1/P2 không?**  
Không hoàn toàn; priority cần xét user impact, khả năng tái hiện, dữ liệu và chức năng cốt lõi.

**18. Vì sao crash 2/8 không bằng 25% users?**  
Mẫu 8 là thiết bị lab được test, không phải mẫu thống kê người dùng thực.

**19. Nếu 10 selected, 8 tested, 1 unavailable, 1 incompatible thì tính mẫu số crash theo gì?**  
Theo **8 successfully tested**, đồng thời báo riêng 1 unavailable và 1 incompatible.

**20. `Unavailable` khác `incompatible` ở đâu?**  
Unavailable là device hợp lệ nhưng lab không chạy thành công; incompatible là artifact không tương thích với test device theo điều kiện của Play.

**21. Crash Room khi nâng v4→v5, fresh install pass có chứng minh đã an toàn không?**  
Không. Migration path chỉ xuất hiện khi nâng DB cũ.

**22. Fix migration còn phải kiểm gì ngoài database mở không crash?**  
Dữ liệu account/note/body/isRead/tombstone, outbox pending, attachment metadata và schema validation.

**23. Vì sao không bật destructive migration để xóa lỗi PLR?**  
Vì có thể xóa ghi chú và thao tác offline chưa đồng bộ, gây mất dữ liệu thật.

**24. A/N01 và B/N01 cùng noteId kiểm điều gì?**  
Khóa tổng hợp/DAO account isolation, tránh dữ liệu tài khoản bị trộn.

**25. R1=PENDING trước upgrade nên là gì sau upgrade nếu chưa có server ACK?**  
Vẫn PENDING.

**26. ANR có luôn kèm Java exception không?**  
Không; thường cần main-thread/ANR trace, lock/io scheduling analysis.

**27. Tại sao `runBlocking` trên Main để chờ sync có nguy cơ ANR?**  
Vì chặn thread xử lý UI và input khi network/worker chưa xong.

**28. Nếu list chỉ cần title/time, tại sao `SELECT *` có thể chậm?**  
Nó có thể tải body/metadata không cần, tăng I/O và Room mapping.

**29. WorkManager nên chặn app render list offline cho tới HTTP ACK không?**  
Không nếu Room là local source of truth và app có thể hiển thị dữ liệu local an toàn.

**30. `CPU spike` trong PLR chứng minh Room bị leak không?**  
Không; cần xem action/time/video/trace và các nguyên nhân như bitmap/recomposition/network.

**31. FPS trong Performance có luôn có cho Compose app không?**  
Không. Google mô tả FPS trung bình có thể chỉ có cho test dùng game loop.

**32. PLR performance chart có thay Macrobenchmark p95 không?**  
Không; muốn số repeated latency cần đo có workload/device/conditions rõ.

**33. Content labeling warning có thể tác động tới ai?**  
Người dùng screen reader/TalkBack khi icon hoặc control thiếu tên.

**34. Touch target thường nên tối thiểu bao nhiêu theo Compose/Material guidance?**  
Khoảng **48dp** mỗi chiều vùng tương tác cho control cần chạm, kiểm đúng hit target.

**35. Tăng kích thước icon từ 20dp lên 48dp nhưng click area vẫn 20dp có sửa touch target không?**  
Không; cần vùng chạm thực đủ lớn.

**36. Cần kiểm accessibility bằng tool nào ngoài PLR?**  
TalkBack, Accessibility Scanner, Compose semantics tests và kiểm UI trên các font scale/locale.

**37. Vì sao dùng resource string cho `contentDescription`?**  
Để hỗ trợ bản địa hóa/đọc đúng ngôn ngữ, không hardcode text một locale.

**38. Test account trong PLR có được dùng credential nhân viên thật không?**  
Không nên; dùng account riêng, ít quyền, chỉ synthetic data.

**39. Nếu app dùng WebView login và crawler không nhập được credentials, phải làm gì?**  
Xem limitation, thử Robo script/test configuration, và test theo cách khác; không coi routes sau login đã pass.

**40. Play Console cho cấu hình tối đa bao nhiêu deep links trong PLR theo tài liệu được tra?**  
Tối đa **3** deep links bổ sung.

**41. Language preferences cho PLR có thể chọn tối đa bao nhiêu?**  
Tối đa **5** languages theo tài liệu Play Console được tham khảo.

**42. Robo script chạy trước hay sau crawl ngẫu nhiên thông thường?**  
Tài liệu mô tả script được thực hiện trước phần crawler tiếp tục khám phá.

**43. Login credentials cho PLR và App content → App access có phải cùng một kiểm chứng?**  
Không; crawler và quy trình xét duyệt Play có thể cần cấu hình riêng.

**44. `COVERAGE_GAP` nghĩa là gì?**  
Crawler chưa đến được use case; không có bằng chứng test chức năng đó.

**45. Lỗi không tái hiện ở máy dev có đủ gọi `FALSE_POSITIVE` không?**  
Không; cần thiết bị/OS/ABI/locale/build tương đương và giải thích có bằng chứng.

**46. Đã merge PR sửa CR01 nhưng chưa test artifact mới, trạng thái nên là gì?**  
`FIXED_IN_CODE` hoặc `FIXED_NOT_VERIFIED`, chưa phải verified.

**47. Tại sao versionCode mới là cần thiết khi kiểm candidate sau sửa?**  
Để có artifact/release mới riêng biệt với bản cũ và liên kết đúng report/traces/test.

**48. Nếu PLR v207 không crash nhưng chỉ có screenshots Login, CR01 đã được PLR chứng minh hết chưa?**  
Chưa, crawler không đi qua đường có lỗi.

**49. Có thể dùng Test Lab tùy biến khi PLR không cover đủ không?**  
Có thể; nhưng kết quả custom instrumentation không tự biến thành report PLR của Play.

**50. Staged rollout có áp dụng cho lần xuất bản app đầu không?**  
Không theo tài liệu Play; staged rollout áp dụng cho **app updates**.

**51. Bắt đầu staged rollout 1% có an toàn khi còn data-loss P0 không?**  
Không. Đó vẫn là người dùng thật có thể mất dữ liệu.

**52. Halt staged rollout có gỡ bản lỗi khỏi tất cả máy đã update không?**  
Không, người đã nhận bản update thường vẫn giữ bản đang cài cho đến khi có cập nhật/giải pháp khác.

**53. Managed publishing có thay pre-launch report hay policy review không?**  
Không; nó là công cụ kiểm soát thời điểm xuất bản các thay đổi đủ điều kiện, không sửa bugs.

**54. PLR “green” và Android vitals “green” có đủ thay kiểm tra access control không?**  
Không. Cần backend authorization, account isolation và threat modeling/test riêng.

**55. Trong tình huống v206, quyết định ngay là gì?**  
**NO-GO** do CR01 crash migration và AN01 ANR ở hành trình cốt lõi.

**56. Để đi từ NO-GO sang GO cần bằng chứng gì?**  
Sửa root cause, migration integrity, instrumented/CI/device tests, PLR candidate mới đủ coverage, reviewer approve open risks và monitoring plan.

**57. Nếu PLR 207 vẫn `Testing in progress`?**  
`NEEDS_EVIDENCE` hoặc `PENDING`, không gọi PASS.

**58. Nếu còn một warning P3 có thể phát hành không?**  
Có thể theo policy nội bộ khi ảnh hưởng thấp, có owner/acceptance/plan; không tự bỏ qua tất cả warning.

**59. Lý do không upload screenshot report chứa note/credential vào public issue?**  
Có thể lộ dữ liệu nhạy cảm, token, đường dẫn và người dùng; cần synthetic data, scrub và access control.

**60. Câu hỏi cuối cùng trước khi bấm phát hành là gì?**  
“**Đúng version đã được kiểm, đúng hành trình đã được khám phá, mọi blocker đã sửa và dữ liệu offline vẫn an toàn, với bằng chứng/owner rõ chưa?**”

## 27. Tài liệu chính thức và nguồn đối chiếu

### Google Play Console Help — pre-launch report

- [Use a pre-launch report to identify issues](https://support.google.com/googleplay/android-developer/answer/9842757?hl=en) — điều kiện tạo report, crawler, test-account credentials, Robo script, deep links, language preferences, đường vào Overview/Details/Settings và test status.
- [Understand your pre-launch report](https://support.google.com/googleplay/android-developer/answer/9844487?hl=en) — Stability, Performance, Accessibility, Screenshots; mức error/warning/minor; device specifications, stack/video và giới hạn coverage.
- [Requirements for providing sign-in details for review](https://support.google.com/googleplay/android-developer/answer/15748846?hl=en) — thông tin App access cho xét duyệt, khác với cấu hình crawler tự động.
- [Deobfuscate or symbolicate crash stack traces](https://support.google.com/googleplay/android-developer/answer/9848633?hl=en) — mapping R8/ProGuard/native symbols đúng artifact/version.
- [Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149?hl=en) — rollout theo tỷ lệ, halt/resume và giới hạn dành cho bản cập nhật.
- [Control when app changes are reviewed and published](https://support.google.com/googleplay/android-developer/answer/9859654?hl=en) — managed publishing, review statuses và các ngoại lệ.
- [Monitor technical quality with Android vitals](https://support.google.com/googleplay/android-developer/answer/9844486?hl=en) — crash/ANR metrics từ người dùng thực sau phát hành.
- [Set up an open, closed, or internal test](https://support.google.com/googleplay/android-developer/answer/9845334?hl=en) — test tracks, testers và hoạt động phát hành thử.

### Android Developers — kỹ thuật sửa lỗi

- [Build and test Android App Bundles](https://developer.android.com/guide/app-bundle/test) — AAB/test tracks, pre-launch report và thiết bị phân phối.
- [Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions) — migration path và kiểm bảo toàn schema/data.
- [Room database testing](https://developer.android.com/training/data-storage/room/testing-db) — in-memory/SQLite tests.
- [Diagnose and fix ANRs](https://developer.android.com/topic/performance/anrs/diagnose-and-fix-anrs) — main-thread stalls, Binder/locks, tracing và context.
- [Android StrictMode](https://developer.android.com/reference/android/os/StrictMode) — phát hiện main-thread disk/network access.
- [App startup analysis and optimization](https://developer.android.com/topic/performance/appstartup/analysis-optimization) — startup traces, initialization, Macrobenchmark và Compose.
- [Accessibility in Jetpack Compose](https://developer.android.com/develop/ui/compose/accessibility) — semantics, accessible controls.
- [Compose API defaults and minimum touch target sizes](https://developer.android.com/develop/ui/compose/accessibility/api-defaults) — Material/Compose behavior và 48dp.
- [Compose UI testing](https://developer.android.com/develop/ui/compose/testing) — semantics, JUnit tests, synchronization.
- [Navigation Compose testing](https://developer.android.com/guide/navigation/testing/compose) — kiểm deep link/Back routes với TestNavHostController.
- [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room là local source of truth, sync outbox và network.
- [WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager) — background work constraints, retry và lifecycle.
- [Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview) — repeated end-to-end startup/frame performance.

### Firebase Test Lab — khi PLR chưa đủ coverage

- [Test Lab for Android](https://firebase.google.com/docs/test-lab) — custom Robo/instrumented tests và device matrix.
- [Robo test](https://firebase.google.com/docs/test-lab/android/robo-ux-test) — cách crawler khám phá ứng dụng và giới hạn.
- [Run instrumented tests](https://firebase.google.com/docs/test-lab/android/instrumentation-test) — app/test APKs, test fixtures và device results.
- [Command-line testing](https://firebase.google.com/docs/test-lab/android/command-line) — gcloud, cấu hình device/OS và result artifacts.

**Điều cần ghi nhớ:** Pre-launch report không phải một dấu tích xanh để bấm **Production**. Hãy kiểm **đúng artifact**, phân biệt **report chưa chạy** với **report không tìm thấy lỗi**, đọc **Stability/Performance/Accessibility/Screenshots** gắn với **thiết bị, API, stack trace, video và hành trình crawler thực sự đã đi**. Với app Kotlin/Jetpack Compose/Room/WorkManager, crash migration, ANR trên danh sách, mất note/outbox hoặc trộn account phải được xử lý trước khi phát hành; warnings còn lại cần chủ sở hữu và mức ảnh hưởng rõ. Sửa code xong phải **test hồi quy, build version mới và xem bằng chứng mới**, không dùng ảnh/report cũ hoặc crawler kẹt Login để tuyên bố hết lỗi. Nếu P0/P1 còn mở hoặc coverage chưa đủ thì **NO-GO/NEEDS_EVIDENCE**; chỉ khi đúng gate nội bộ mới cân nhắc staged rollout cho **bản cập nhật**, theo dõi Android vitals và sẵn sàng halt/khắc phục người dùng đã update.











