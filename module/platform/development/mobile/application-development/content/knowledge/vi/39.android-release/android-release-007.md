# Thu phản hồi bản thử và kiểm tra dữ liệu crash

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **phản hồi từ bản thử** và **dữ liệu crash/ANR** là hai nguồn bổ sung cho nhau trong chu kỳ phát hành Android, không thể dùng nguồn này thay nguồn kia.
2. Thiết kế kế hoạch tuyển tester, phân nhóm thiết bị/phiên bản Android, lập nhiệm vụ thử nghiệm và thu phản hồi có cấu trúc cho **internal, closed hoặc open testing** khi kênh phân phối phù hợp.
3. Phân biệt **Google Play Console testing tracks**, **Pre-launch report**, **Android vitals**, một dịch vụ crash reporting như **Firebase Crashlytics**, log thiết bị và báo cáo support; hiểu phạm vi và độ trễ của từng nguồn.
4. Mô tả đúng **fatal crash, ANR, non-fatal exception, lỗi logic không crash, lỗi mạng, regression UX và mất dữ liệu**, bao gồm trường hợp ứng dụng “không crash” nhưng người dùng vẫn bị chặn.
5. Thiết kế một **phiếu phản hồi chuẩn hóa** với mức độ nghiêm trọng, cách tái hiện, expected/actual, app versionCode, OS/API level, device class, trạng thái mạng, quyền truy cập và dữ liệu/sandbox giả lập.
6. Xây quy trình **nhận → loại trùng → phân nhóm → tái hiện → phân loại mức độ → giao owner → sửa → kiểm lại → quyết định phát hành** có SLA/owner rõ ràng.
7. Hiểu cách tích hợp crash reporting ở mức phù hợp vào Android app, ghi **custom keys/breadcrumbs có kiểm soát** nhưng không đưa token, email, nội dung biên bản hoặc ảnh người dùng vào logs.
8. Biết vì sao **R8/ProGuard mapping**, native NDK symbols, source commit và artifact hash phải khớp **đúng versionCode/variant** để deobfuscate stack trace đáng tin cậy.
9. Đọc và đối chiếu **Android vitals user-perceived crash/ANR metrics**, crash-free users/sessions của SDK và số incident support; không trộn những mẫu số, phạm vi đo và độ trễ khác nhau.
10. Tính các tỷ lệ ví dụ theo **users/sessions/exposures** bằng công thức chính xác, phân biệt chênh lệch do mix thiết bị/kênh và ý nghĩa thống kê khi số mẫu nhỏ.
11. Xác định regression theo **build, ABI, API level, OEM, locale, network, lifecycle, target SDK, battery saver, background state** thay vì kết luận từ tỷ lệ toàn app.
12. Kết hợp feedback định tính với traces/logs định lượng để **tái hiện sự cố khó**: cold start, process death, Android background restrictions, offline queue, permissions, push/deep link và chuyển tài khoản.
13. Thiết kế kiểm thử **trước thử nghiệm, trong thử nghiệm và sau khi sửa**, bao gồm test crash reporting/symbolication trong môi trường nội bộ được kiểm soát, không cố gây crash trên máy production.
14. Xây **release gate** cho bản Android candidate với điều kiện **NO GO** đối với data loss, security bypass, lỗi thanh toán/đăng nhập nghiêm trọng, crash blocker hoặc chứng cứ crash còn thiếu ở phần bắt buộc.
15. Phân biệt **phát hiện trên một thiết bị** với lỗi ảnh hưởng mọi người dùng; thiết lập mức độ ưu tiên dựa trên tác động, tần suất, khả năng tái hiện, số người bị ảnh hưởng và rủi ro dữ liệu.
16. Thiết kế rollout có giới hạn, monitoring, điều kiện pause, roll-forward hotfix và quy trình giao tiếp tester; hiểu vì sao dừng rollout không tự gỡ build đã cài.
17. Thực hành ma trận **64 ca thử nghiệm**, 16 tiêu chí nghiệm thu, 24 phản mẫu; biết ghi **PASS/FAIL/BLOCKED/NOT_RUN** theo bằng chứng thực thay vì tô xanh khi chưa có dữ liệu.
18. Giải tình huống tổng hợp có số liệu tester/crash và bài tập độc lập; đưa ra quyết định phát hành dựa trên **dữ liệu đúng mẫu số và hậu quả của lỗi**, không chỉ tỷ lệ crash đẹp.

Bài thuộc chương **Phát hành Android** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Trọng tâm ở đây là **đường phản hồi và chẩn đoán Android trước khi mở rộng phân phối**, không phải chỉ cách bật một màn dashboard. Phản hồi thiếu versionCode có thể gắn nhầm lỗi cho build cũ; crash rate tốt không chứng minh pending upload không bị xóa; một stack trace chưa deobfuscate có thể dẫn tới sửa nhầm code.

> **Nguyên tắc:** “Không thấy crash” không đồng nghĩa “không có lỗi”. Muốn quyết định phát hành, phải biết **ai được tiếp xúc với build nào, trong hoàn cảnh nào, báo lỗi gì, dữ liệu quan sát đến từ đâu, đã sửa và kiểm lại trên artifact nào**.

## 1. Tình huống xuyên suốt: FieldInspection Android thử bản 2.7.0

### 1.1. Nhu cầu nghiệp vụ

**FieldInspection Android** là ứng dụng Kotlin dành cho kỹ thuật viên: đăng nhập, nhận việc, chụp ảnh hiện trường, lưu biên bản offline và đồng bộ khi có mạng. Nhóm chuẩn bị phát hành tính năng nén ảnh và xử lý background upload trong bản **2.7.0**. Một số tester báo app “tắt đột ngột” sau khi mở ảnh, số khác nói app vẫn chạy nhưng bản nháp không còn trong danh sách. Release manager cần quyết định có mở rộng rollout hay dừng để điều tra.

Trong tình huống này có ba loại tín hiệu khác nhau:

- **Tester nói “bấm ảnh là app thoát”:** tín hiệu định tính, cần build/steps/context và crash event tương ứng.
- **Crash SDK ghi fatal exception ở image decoder:** tín hiệu kỹ thuật có stack trace, cần mapping/symbol.
- **Biên bản offline biến mất sau đổi tài khoản:** có thể không có crash nào, nhưng là lỗi dữ liệu/phân quyền phải ưu tiên nghiêm trọng hơn tỷ lệ crash.

### 1.2. Bộ dữ liệu giảng dạy (toàn bộ synthetic)

| Thuộc tính | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Run | `run-beta-feedback-270` | Namespace riêng của bài, không phải phép đo thật |
| Production cũ | `2.6.4` / `versionCode=560044` | Mốc so sánh |
| Internal test | `2.7.0` / `versionCode=570009` | Test sớm |
| Closed beta RC1 | `2.7.0` / `versionCode=570010` | Ứng viên đầu |
| Closed beta RC2 | `2.7.0` / `versionCode=570011` | Sau sửa lỗi crash |
| Android applicationId | `com.example.fieldinspection` | Chuỗi minh họa, không phải app đã đăng ký |
| Nhóm tester beta | **240 tài khoản synthetic được mời** | Mời ≠ cài ≠ hoạt động |
| RC1 có mở app | **180 người dùng hoạt động**, **360 sessions** | Mẫu số metric RC1 |
| RC1 crash | **9 người dùng có crash**, **16 sessions có crash** | Mẫu tử khác nhau |
| RC2 có mở app | **200 người dùng hoạt động**, **480 sessions** | Mẫu số RC2 |
| RC2 crash | **2 người dùng có crash**, **3 sessions có crash** | Không tự xác nhận đã hết lỗi |
| Offline fixture | **64 biên bản**, **12 ảnh gốc pending** | Đo data integrity |
| Biên bản chính | `INSP-270`, revision 4 | Dữ liệu test |
| Operation ID | `OP-270-1` | Stable qua retry |
| Tài khoản/tenant | `INSPECTOR-A/TENANT-NORTH` | Chủ biên bản |
| Tài khoản khác | `INSPECTOR-B/TENANT-SOUTH` | Negative authorization |
| Backend | `api-v1 + api-v2` | Cửa sổ tương thích giả định |
| Ngày script | **15/12/2026 (UTC)** | Mốc cố định giả, không phải log thực |

**Dữ liệu này được tự xây cho bài học, vì Prime không cung cấp `PRACTICE_CONTEXT`.** Tất cả version, thời điểm, tỷ lệ, số người, lỗi và kết quả đều **giả định**. Không được đưa chúng vào dashboard hoặc release record thật, và không dùng tài khoản/hồ sơ của người dùng thật để chạy bài tập.

### 1.3. Các câu hỏi trước khi xem dashboard

1. “240 tester” có nghĩa **240 người đã chạy RC1** hay chỉ **240 người được mời**?
2. **16 sessions crash** và **9 users bị crash** cho hai tỷ lệ nào, và có thể cộng trực tiếp không?
3. Nếu Crashlytics báo **3 non-fatal exceptions** ở background worker, có phải **3 app crashes** không?
4. Tỷ lệ RC2 tốt hơn RC1 có đủ để chứng minh đã sửa mọi lỗi không, khi tester/device/OS mix khác nhau?
5. Nếu một tester mất ảnh gốc pending sau bản cập nhật, có nên **NO GO** ngay dù crash rate thấp?
6. Một trace bị obfuscate chỉ ghi class `a.b.c` có thể sửa code đúng ngay không nếu thiếu mapping của RC1?
7. Có quyền lưu ảnh chụp màn hình lỗi nếu chứa họ tên, GPS và dữ liệu khách không?
8. Khi có ẩn danh hoặc consent gate, phải làm gì với crash dữ liệu chưa được thu?

### 1.4. Quy tắc ra quyết định của case

Giả định đội đặt **data integrity, cross-tenant authorization, production signing và critical login/upload** là các **mandatory release gates**. Crash metrics là tín hiệu định lượng quan trọng nhưng **không lấn át gate dữ liệu/bảo mật**. Một RC chỉ được xét `CONDITIONAL_GO` nếu evidence trên **đúng signed artifact**, số người/phiên được định nghĩa, lỗi mức nghiêm trọng cao được xử lý và còn đủ thời gian/coverage quan sát.

## 2. Định nghĩa chính xác: phản hồi, crash, ANR và lỗi không crash

### 2.1. Phản hồi bản thử là gì?

**Beta feedback** là thông tin do tester, QA, product, support hoặc chương trình thử nghiệm thu thập về hành vi ứng dụng: lỗi, khó sử dụng, thiếu chức năng, chất lượng ảnh, tốc độ, permission UX, dữ liệu sai, điều hướng khó hiểu, thông báo không đến. Một feedback có thể có **bằng chứng** (steps, timestamp, screenshot đã redact, event ID) hoặc chỉ là mô tả cảm nhận.

Feedback không được coi mọi phát biểu đều chính xác tuyệt đối; cần **tái hiện/đối chiếu telemetry**, nhưng cũng không được bác bỏ chỉ vì crash dashboard không thấy record.

### 2.2. Fatal crash

**Fatal crash** thường là tiến trình ứng dụng bị kết thúc do lỗi không xử lý (ví dụ uncaught exception trong app code, native signal, framework error). Các báo cáo có thể đến từ Android vitals, crash SDK hoặc logcat/test device. Một crash có thể tạo:

- Một **crash event**.
- Một **session có crash** theo định nghĩa của SDK/ứng dụng.
- Một **người dùng bị crash** trong khoảng đo.
- Một **issue group** gom nhiều events cùng nguyên nhân.

Các khái niệm này **không tương đương**; một user có thể gặp nhiều crash events, nhiều sessions, hoặc event không được SDK upload ngay khi offline.

### 2.3. ANR (Application Not Responding)

ANR là tình trạng app không phản hồi theo cơ chế timeout/detection của Android cho những tác vụ như main-thread input hoặc các trường hợp khác do hệ điều hành xét. Một ANR **không nhất thiết là fatal Java/Kotlin exception**. Người dùng có thể thấy UI treo, system dialog hoặc app bị kết thúc, tùy loại/hệ điều hành. Dữ liệu có thể gồm **ANR traces và Android vitals metrics**; cần điều tra block main thread, I/O, locks, binder, GC, rendering hoặc deadlock.

**Không** lấy con số ANR cộng vào fatal crash rồi gọi đó là “crash-free sessions” nếu metric definition không quy định như vậy.

### 2.4. Non-fatal exception

App có thể `catch` lỗi rồi ghi `recordException` để phân tích. **Non-fatal** là ngoại lệ được báo cáo nhưng không làm ứng dụng crash trong ngữ cảnh đó. Ví dụ refresh API bị timeout có thể là lỗi retry bình thường chứ không phải incident P0; nếu lặp vô hạn và mất ảnh thì vẫn có thể là lỗi nghiêm trọng **không fatal**.

### 2.5. Silent business/data failure

Ví dụ:

- Ảnh đã chụp nhưng file gốc bị dọn trước server ACK.
- Offline draft không hiện sau process death.
- User A logout, callback cũ hiển thị biên bản A trong phiên B.
- Payment/entitlement cấp sai quyền.
- Bấm Upload không có phản hồi do worker giữ trạng thái `ENQUEUED` mãi.

Đây có thể là **blocker** dù crash/ANR counters bằng không. Phải dùng feature-level assertions, data reconciliation, logs có scope và tester feedback.

### 2.6. Một bảng phân loại để không đếm sai

| Sự kiện | Có cần crash process? | Nguồn bằng chứng thích hợp | Nhóm triage |
| --- | --- | --- | --- |
| `NullPointerException` không bắt | Thường có | Fatal stack + version/build | Crash |
| Native `SIGSEGV` trong image decoder | Có thể fatal | Native trace, symbols/ABI | Crash/native |
| UI main thread bị block | Không nhất thiết | ANR traces, vitals, StrictMode/profiler | ANR/perf |
| HTTP 503 được catch | Không | Nonfatal sampling, request ID, retry state | Network/retry |
| Không mở được Photo Picker do permission/URI | Không nhất thiết | Tester steps, OS logs, permission state | Functional |
| Mất staged original photo | Không | DB/files/ACK state, data fixtures | Data integrity |
| User B xem được A data | Không | Authz API negative test, sanitized logs | Security/privacy |
| UI chữ bị cắt do font scale | Không | Screenshot đã redact, accessibility checks | UX/accessibility |

### 2.7. Sự thật ở đâu?

Không có “một dashboard đúng cho mọi thứ”. Android vitals đo trên tập và định nghĩa của Play/Android; Crashlytics đo khi SDK hoạt động theo chính sách thu thập; telemetry nội bộ có scope khác; feedback phản ánh người chịu ảnh hưởng nói được hay không. **Chỉ đối chiếu các metrics khi biết định nghĩa, khoảng thời gian, số build, kênh và mẫu số**.

## 3. Mở chương trình thử nghiệm có mục tiêu thay vì phát build đại trà

### 3.1. Chọn mục tiêu test trước khi mời người dùng

Kế hoạch bản **2.7.0** xác định rủi ro cao:

1. Image capture → compression → staging file → upload worker.
2. Runtime permissions/Photo Picker và URI lifecycle.
3. Offline/online switch và process death.
4. Foreground/background app lifecycle, battery saver/Doze.
5. Account switch khi upload đang chờ.
6. Android phiên bản tối thiểu/được hỗ trợ, nhiều OEM/ABI/RAM.

Đây là **test charter** dẫn dắt việc chọn tester; nếu chỉ mời người thử có cùng một máy flagship/Wi‑Fi, crash rate có thể thấp mà lỗi trên máy RAM ít/Android đời khác không lộ ra.

### 3.2. Chọn tester theo ma trận rủi ro

| Trục | Nhóm gợi ý | Điều muốn phát hiện |
| --- | --- | --- |
| OS/API | Lowest supported, 1–2 nhóm phổ biến, bản mới hơn đã kiểm | Permission/storage/target SDK behavior |
| Thiết bị | RAM thấp/trung bình/cao, 32/64-bit khi liên quan | OOM/native image decoding |
| OEM | Ít nhất vài biến thể hãng phổ biến trong population | Background restrictions/camera |
| Mạng | Wi‑Fi, cellular, mất mạng, mạng chập chờn | Retry/idempotency/timeout |
| Dữ liệu | Fresh install, update từ production cũ, pending queue | Migration và file persistence |
| Tài khoản | Tester A/B và role/tenant khác | Session leakage |
| Trạng thái app | Foreground/background/cold start/killed | Lifecycle/tác vụ nền |
| Giao diện | Font scale lớn, TalkBack, locale dài | Layout/accessibility |

Đặt **quota thử** theo rủi ro và audience thực, không giả người dùng được mời sẽ làm đủ các bước. Cần ghi **exposure**: ai thực sự cài/mở app và thực hiện feature, không chỉ nằm trên danh sách email mời.

### 3.3. Test charter gửi cho người thử

Một nhiệm vụ tốt:

> Trên build 570010 trong môi trường thử, tạo biên bản giả, chụp 3 ảnh, chuyển Offline, đóng/mở app, bật mạng và kiểm upload. Nếu phát hiện lỗi, ghi app build, Android version, bước thao tác, expected/actual và thời điểm. **Không dùng thông tin hoặc ảnh khách hàng thật**.

Đây là script thử, không bắt tester tự bật debug tools nhạy cảm. Cung cấp cách **dừng bài test, báo mất dữ liệu và liên hệ hỗ trợ** khi sự cố xảy ra.

### 3.4. Phân tầng người thử

- **Nhóm QA/engineer:** có thể chạy instrumented test và gửi logcat đã sanitise.
- **Tester nội bộ nghiệp vụ:** kiểm end-to-end workflow và usability.
- **Nhóm beta được mời:** đại diện các điều kiện sử dụng; cần consent/feedback UX dễ hiểu.
- **Người dùng mở qua open testing nếu dùng:** scope/expectations rộng hơn, phải có quy trình hỗ trợ và privacy rõ.

Tránh đưa bản có nguy cơ **mất dữ liệu chưa được kiểm** vào beta rộng chỉ để có nhiều crash events. Test data synthetic và internal devices trước.

## 4. Kênh thử nghiệm Google Play và nguồn crash liên quan

### 4.1. Các kênh có mục đích khác nhau

Google Play Console hỗ trợ các hình thức phân phối thử như **internal testing, closed testing và open testing** theo điều kiện tài khoản/app hiện hành. Chúng khác nhau ở nhóm tester được tiếp cận, quy trình tham gia và mức độ exposure. **Không** coi những kênh này là ứng dụng khác nếu cùng Play app package; phải kiểm versionCode, eligibility, signing và track state.

Một dịch vụ khác như **Firebase App Distribution** có thể được đội dùng cho test builds, nhưng danh sách testers, signing/distribution flow và telemetry scope có thể khác với Play. **Không gộp một bản Firebase-only vào tỷ lệ Android vitals của Play** rồi so như cùng một mẫu.

### 4.2. So sánh nguồn

| Nguồn/kênh | Đóng góp chính | Giới hạn cần nhớ |
| --- | --- | --- |
| Play internal testing | Phân phối nhanh cho nhóm được phép | Nhóm nhỏ, không chứng minh production mix |
| Play closed testing | Nhóm tester xác định, thử workflow thực | Opt-in/install/usage khác số mời |
| Play open testing | Tiếp xúc rộng hơn theo điều kiện hiện hành | Data/privacy/support risk cao hơn |
| Play Pre-launch report | Tự động thử một số thiết bị/flows trước release | Không thay user-specific offline flows/QA |
| Play Android vitals | Chỉ số chất lượng kỹ thuật theo population/definition của Play | Độ trễ/mẫu số/coverage khác SDK |
| Firebase Crashlytics | Fatal/non-fatal/ANR và context theo SDK/config | Phụ thuộc instrumentation, consent, upload |
| In-app feedback/helpdesk | Steps, UX và business data failures | Thiếu tính đầy đủ, duplicate, bias |
| Test device logcat/profiler | Stack/traces/OS state chi tiết khi tái hiện | Có thể chứa dữ liệu nhạy cảm, không tự đại diện tổng population |

Các tính năng, ngưỡng quality và quy định phát hành của Play **có thể thay đổi**; cần đối chiếu tài liệu chính thức tại thời điểm làm dự án thực, không suy từ số ví dụ ở đây.

### 4.3. Pre-launch report hữu ích nhưng không phải “đã kiểm tất cả”

Pre-launch report có thể phát hiện một số crash, ANR, rendering/accessibility/security hoặc vấn đề thiết bị khi tự động chạy trên môi trường của provider. Tuy vậy:

- Có thể không đăng nhập qua toàn bộ account flows nếu thiếu test credentials được cung cấp an toàn.
- Không chắc thấy dữ liệu offline đã được seed/migrate.
- Có thể không tái hiện background timing/OS kill trên máy người dùng.
- Không thay manual testing với camera, Photo Picker và device OEM.
- Có thể thay đổi phạm vi report giữa các phiên bản dịch vụ.

Kết quả pre-launch **PASS** là một bằng chứng, không là giấy chứng nhận “không crash ở production”.

### 4.4. Android vitals và dữ liệu SDK không chung population

Android vitals gắn với chất lượng ứng dụng được phân phối trong hệ Play, có tập thiết bị/phiên, consent và metric definitions riêng. Crashlytics có thể thu trên builds ngoài Play, internal/staging hoặc những thiết bị SDK được cấu hình (và privacy policy cho phép), nên **tỷ lệ và số event có thể khác**. Khi hai nguồn lệch:

1. So **đúng applicationId, versionCode, channel**.
2. So **đúng khoảng UTC/ngày địa phương và thời gian ingest**.
3. So **định nghĩa user/session/exposure**, active installs hay DAU.
4. Kiểm SDK init, collection opt-in, offline upload, Play coverage/filters.
5. Kiểm app crash ở startup **trước khi crash SDK init** hoặc native/process behavior.

Đừng cộng Android vitals crash count với Crashlytics crash count; một sự cố có thể được cả hai thấy và **bị đếm hai lần**.

### 4.5. Bản beta có thể dùng cùng versionName nhưng phải biết build

RC1 `2.7.0 (570010)` và RC2 `2.7.0 (570011)` đều hiển thị `2.7.0` nhưng có bytes/stack mappings khác. Feedback phải chứa **versionCode** và nếu có `release_id/source_sha`; không gộp chỉ theo marketing version `2.7.0`.

### 4.6. Tester được mời không bằng tester đã tiếp xúc

Ví dụ **240 invited**, **180 active users RC1**, **360 app sessions**:

- Không dùng 240 làm mẫu số **crash-free active users** khi 60 người chưa chạy RC1.
- Không dùng 360 sessions làm mẫu số **tỷ lệ người dùng gặp crash**.
- Không suy 180 người đã dùng **tính năng nén ảnh**, vì có thể họ chỉ mở màn login.

Với feature-level bug, cần **exposure count** cho flow nén ảnh, trong phạm vi privacy/telemetry cho phép.

### 4.7. Quy trình phiên bản đi từ test đến release

~~~mermaid
flowchart TD
    INTERNAL["Internal: smoke, device, data fixtures"] --> CLOSED["Closed beta: defined cohorts"]
    CLOSED --> FEEDBACK["Feedback + crash/ANR data + support"]
    FEEDBACK --> TRIAGE{"Mandatory release gates pass?"}
    TRIAGE -->|No| FIX["Fix, new signed build, retest"]
    FIX --> INTERNAL
    TRIAGE -->|Yes| RC["Release candidate approved"]
    RC --> ROLLOUT["Controlled production rollout"]
    ROLLOUT --> MONITOR["Monitor by versionCode/cohort"]
    MONITOR --> STOP{"Serious regression?"}
    STOP -->|Yes| PAUSE["Pause rollout, mitigate, roll forward"]
    STOP -->|No| EXPAND["Expand per release policy"]
~~~

Các nhánh này là mô hình vận hành, không phải lịch bắt buộc hay cam kết store processing tức thì. Mỗi lần tạo RC mới phải liên kết **versionCode, source commit, artifact hash, track và QA evidence**.

## 5. Thiết kế kênh nhận phản hồi từ tester

### 5.1. Một đường phản hồi rõ ràng

Tổ chức cần công bố **một hoặc vài kênh được kiểm soát** cho người thử: mục “Gửi phản hồi” trong app, biểu mẫu nội bộ, hệ thống issue tracker/test management, email hỗ trợ riêng cho beta hoặc tính năng feedback của công cụ phân phối. **Không** giả mọi tester có tài khoản trong issue tracker của kỹ sư; form cần dùng được khi app hoạt động bình thường và có đường dự phòng khi app crash ngay lúc khởi động.

Mỗi feedback phải có ID, timestamp, versionCode và owner xử lý; không dùng hộp chat tự phát làm nguồn duy nhất khiến lỗi bị trôi.

### 5.2. Phiếu phản hồi tối thiểu

| Trường | Ví dụ synthetic | Mục đích |
| --- | --- | --- |
| `feedback_id` | `FDB-270-014` | Dedupe/theo dõi |
| `release_id` | `fieldinspection-2.7.0-rc1` | Trỏ đúng candidate |
| `versionName/versionCode` | `2.7.0 / 570010` | Phân biệt RC1/RC2 |
| `platform/os_api` | `Android / API 34` (ví dụ) | Phân tích OS behavior |
| `device_class` | `mid-RAM / arm64` | Khác biệt bộ nhớ/ABI |
| `test_scenario_id` | `PHOTO-OFFLINE-03` | Gắn vào test charter |
| `steps_to_reproduce` | Mở ảnh, quay lại, chuyển offline, tiếp tục upload | Tái hiện |
| `expected` | Ảnh pending vẫn có trước ACK | Oracle |
| `actual` | Ảnh biến mất; app không crash | Triệu chứng |
| `network/lifecycle` | OFFLINE → ONLINE, process relaunch | Điều kiện |
| `severity_hint` | “Không còn ảnh gốc” | Gợi ý, triage xác định mức |
| `diagnostic_ref` | `report-session-270-14` | Mã tham chiếu không chứa PII |
| `consent_and_attachment` | Đã đồng ý gửi log đã ẩn danh, không gửi ảnh | Privacy evidence |

**Tránh thu thập mặc định** họ tên thật, địa chỉ, số điện thoại, GPS, raw access token, full request/response hoặc ảnh hiện trường. Nếu cần dữ liệu nhạy cảm để điều tra, phải có cơ sở xử lý, quyền truy cập, retention và cơ chế redaction riêng; ưu tiên fixture synthetic.

### 5.3. Mẫu JSON phản hồi gửi từ bản thử

~~~json
{
  "feedbackId": "FDB-270-014",
  "releaseId": "fieldinspection-2.7.0-rc1",
  "appVersion": "2.7.0",
  "versionCode": 570010,
  "channel": "closed-test",
  "androidApiLevel": 34,
  "deviceClass": "mid-memory",
  "scenario": "PHOTO-OFFLINE-03",
  "networkState": "offline-to-online",
  "lifecycleState": "relaunch-after-process-death",
  "expected": "pending photo stays until server ACK",
  "observed": "one pending photo missing",
  "diagnosticCorrelationId": "qa-corr-270-14",
  "attachments": [],
  "containsPersonalData": false
}
~~~

Đây là **schema minh họa**, không là API tiêu chuẩn của Google Play/Crashlytics. Định dạng production cần xác thực input, giới hạn độ dài, chống spam, retention, consent, access control và rate limit. Đừng tin trường `containsPersonalData=false` do client gửi là chứng cứ payload không có dữ liệu cá nhân; server vẫn cần kiểm policy và kiểm attachments.

### 5.4. Phân biệt nguồn feedback

Một phản hồi qua Play testing channel có thể gắn với account/track, một email có thể chỉ ghi “bản mới lỗi”, một Crashlytics issue có stack. Khi đưa vào backlog chung, thêm `source=play-feedback / in-app / helpdesk / qa / crash-sdk / android-vitals`. **Không tự coi cùng số event là cùng người** nếu data source không cho phép join danh tính hợp lệ.

Phân tích có thể liên kết bằng **release ID và correlation ID ngẫu nhiên đủ scope**, không cần raw tester email. Nếu nền tảng không cho xuất chi tiết tương ứng vì privacy thì ghi **không liên kết được**, không tự suy.

### 5.5. Thời điểm và múi giờ

Một báo cáo “khoảng 9 giờ tối” khó so crash events nếu tester ở nhiều múi giờ. Yêu cầu thời điểm ISO 8601 có offset hoặc lưu UTC và local display riêng:

~~~text
event_occurred_at_utc: 2026-12-15T12:45:00Z
tester_local_offset: +07:00
received_at_utc: 2026-12-15T13:05:00Z
ingested_by_crash_service_at: unknown until observed
~~~

Giá trị này là ví dụ, **không phản ánh timestamp thực**. Phân biệt **thời điểm lỗi xảy ra, gửi feedback và ingestion của crash SDK**; khi máy offline, độ trễ có thể lớn.

### 5.6. Thu feedback khi app không mở được

Nếu crash xảy ra **trước khi màn feedback render**, cần một đường ngoài app: đường dẫn help center, kênh email hỗ trợ beta, form của nhóm phát hành hoặc tính năng thu feedback của dịch vụ phân phối theo khả năng được cấu hình. Hướng dẫn tester chỉ gửi **build number, thiết bị, thời điểm, bước gần nhất**, không yêu cầu root máy hay gửi full logcat chứa token.

### 5.7. Đề nghị bằng chứng vừa đủ

Cho lỗi giao diện, screenshot/video đã che dữ liệu có ích. Cho lỗi upload, cần **operation state/timestamp/correlation ID** hơn là ảnh gốc khách. Cho lỗi crash native, cần **symbolicated stack, ABI và build**. Cho lỗi ANR, cần thread traces/perf capture được phép. Hãy **thu loại bằng chứng phù hợp nguyên nhân nghi ngờ**, không “xin tất cả logs và database” theo mặc định.

### 5.8. Feedback về khả năng sử dụng cũng cần được xử lý

Một tester nói “nút Sync khó tìm” không có stack trace. Nó vẫn là tín hiệu UX được kiểm bằng usability script, accessibility, task completion rate và design review. Trong release gate, có thể là P2/known limitation tùy tác động; không xóa khỏi backlog vì crash dashboard trống.

## 6. Biến phản hồi thô thành issue có thể sửa

### 6.1. Quy trình triage bảy bước

~~~mermaid
flowchart TD
    IN["Feedback / crash / vitals event"] --> VALID["Validate source, build, privacy scope"]
    VALID --> DUP["Deduplicate and group by symptom/root cause"]
    DUP --> SEV["Assess severity + impact + affected cohorts"]
    SEV --> REPRO["Reproduce using safe test fixture"]
    REPRO --> LINK["Link traces, logs, tests, source SHA"]
    LINK --> OWNER["Assign owner / fix / verify"]
    OWNER --> DEC{"Release gate impacted?"}
    DEC -->|Yes| BLOCK["Block/pause candidate"]
    DEC -->|No| PLAN["Prioritize with rationale and retest plan"]
~~~

Một feedback có thể chứa **nhiều lỗi**: app crash khi nén ảnh, rồi sau relaunch mất pending file. Nên tạo issues liên kết thay vì gộp mất dữ liệu thành “một crash”, vì owner/test oracle và severity khác nhau.

### 6.2. Loại trùng có mục tiêu

Hai báo cáo giống “mở màn ảnh thì crash” có thể cùng stack fingerprint; nhưng cùng screen không đảm bảo cùng root cause. Gom theo:

- Exception type/native signal.
- Normalized stack frames (đã deobfuscate).
- VersionCode, ABI, OS/API, device/OEM.
- Feature action và lifecycle/network state.
- Correlation IDs được phép.
- Thời điểm bắt đầu sau một release/config change.

Nếu gom quá rộng, có thể che lỗi hiếm nhưng critical. Nếu chia quá vụn theo mỗi line number/obfuscated symbol, issue counts tăng mà không có ý nghĩa. Cần **human review** cho P0/P1.

### 6.3. Severity khác priority

| Mức gợi ý | Ý nghĩa | Ví dụ | Release response |
| --- | --- | --- | --- |
| P0 / Critical | Mất dữ liệu, lộ thông tin, quyền sai hoặc quy trình cốt lõi bị phá nghiêm trọng | A thấy biên bản B; mất 12 pending originals | **NO GO/incident**, dù crash rate thấp |
| P1 / High | Crash/ANR rộng, blocker đăng nhập/upload hoặc nhóm thiết bị quan trọng | Crash ở 30% devices hỗ trợ khi mở ảnh | Block hoặc pause, fix trước mở rộng |
| P2 / Medium | Hành vi bị hỏng nhưng có workaround an toàn, phạm vi hạn chế | Chậm 2 giây trên một OEM | Quyết định dựa impact/owner/plan |
| P3 / Low | Cosmetic/đề xuất, không phá chức năng cơ bản | Text alignment | Có thể defer với release note |

Đây là **thang severity minh họa**, không phải luật toàn cầu. Một lỗi hiếm có rò token có thể P0; một crash trên màn rất ít dùng có thể vẫn P1 vì khối khách đặc biệt bị ảnh hưởng. Phân biệt **severity của hậu quả** với **priority/thời gian sửa** theo business policy.

### 6.4. Ticket tốt phải nói rõ expected/actual

~~~text
Issue: AND-BETA-027
Release: fieldinspection-2.7.0-rc1 (570010)
Origin: tester FDB-270-014 + sanitized local DB fixture
Severity: P0 (pending original lost)
Repro: update 2.6.4 -> 2.7.0, offline photo, process kill,
       relaunch, switch network online
Expected: 12 staged photos, same OP-270-1 before ACK
Actual: 11 staged photos; file removed before ACK
Crash match: no correlated fatal event found
Evidence: synthetic fixture checksums + outbox state
Owner: Offline data team
Release decision: NO GO until fixed and retested
~~~

Không tạo các IDs/“crash match” như bằng chứng thật. Trong bài, ticket này là **tình huống giả** để thấy vì sao feedback không crash vẫn chặn release.

### 6.5. Khả năng tái hiện không quyết định tính có thật

Lỗi xảy ra 1/100 lần do race có thể khó tái hiện. Nếu có báo cáo mất dữ liệu với dấu vết đáng tin, không đánh dấu `INVALID` chỉ vì developer chạy một lần không thấy. Dùng **fault injection, deterministic scheduler/fake clock, network proxy, kill/relaunch, DB fixture** để tăng khả năng tái hiện trong môi trường an toàn.

### 6.6. Mỗi issue cần owners và status

Một state machine khả dụng:

~~~text
NEW
 -> NEEDS_TRIAGE
 -> CONFIRMED | NEEDS_MORE_EVIDENCE
 -> IN_PROGRESS
 -> FIXED_IN_BUILD
 -> VERIFIED_ON_BUILD
 -> CLOSED | REOPENED
~~~

`FIXED_IN_BUILD` **không bằng** `VERIFIED_ON_BUILD`: merged code chưa chắc đã nằm trong AAB được tester cài. QA phải ghi source SHA, versionCode, artifact hash và test evidence của RC sửa.

### 6.7. Feedback backlog và known issues

Một P2/P3 chưa sửa có thể được chấp nhận có điều kiện khi tác động hạn chế, workaround an toàn, có owner/ETA review và release notes phù hợp. Nhưng **không đánh dấu P0 data-loss là known issue chấp nhận được** chỉ để giữ lịch phát hành.

### 6.8. Phản hồi kết quả cho tester

Tester hợp tác tốt hơn nếu biết ticket đã được nhận, build sửa nào cần cài, cần chạy lại bước nào và dữ liệu thử có phải được xóa không. Tránh yêu cầu gửi thêm log vô hạn; nói rõ **thông tin cần thiết, cách thu an toàn và cách xóa dữ liệu thử**. Không công khai tên tester/thiết bị hoặc nội dung báo cáo nhạy cảm trong release notes.

## 7. Thu thập crash bằng SDK: ví dụ Crashlytics có giới hạn

### 7.1. Crash reporting bắt đầu từ chính sách dữ liệu

Trước tích hợp:

1. Quyết định có dùng Crashlytics/SDK tương đương không, kiểm **privacy disclosure, consent/data collection** theo product và vùng pháp lý.
2. Tách Firebase/Crashlytics production và staging đúng applicationId/project.
3. Xác định retention, quyền truy cập dashboard, người được xem stack/correlation.
4. Xác định **custom keys allowlist**; không log tài khoản/tenant/biên bản thật.
5. Kiểm build variants/SDK init, và cách người dùng tắt collection nếu chính sách yêu cầu.

**Đoạn code sau là minh họa**; cần dependencies, google-services configuration, plugin/SDK versions và setup chính thức phù hợp, không được coi là app đầy đủ chạy ngay.

### 7.2. Ví dụ gắn context ít nhạy cảm

~~~kotlin
import com.google.firebase.crashlytics.FirebaseCrashlytics

class CrashReporter(
    private val crashlytics: FirebaseCrashlytics
) {
    fun setSafeContext(
        screen: String,
        workflow: String,
        network: String,
        pendingCount: Int
    ) {
        val knownScreens = setOf("Home", "Capture", "Sync", "Login")
        val knownWorkflows = setOf("Idle", "PhotoStage", "UploadRetry")
        val knownNetworks = setOf("Online", "Offline", "Unknown")

        crashlytics.setCustomKey(
            "screen",
            screen.takeIf { it in knownScreens } ?: "Other"
        )
        crashlytics.setCustomKey(
            "workflow",
            workflow.takeIf { it in knownWorkflows } ?: "Other"
        )
        crashlytics.setCustomKey(
            "network",
            network.takeIf { it in knownNetworks } ?: "Unknown"
        )
        crashlytics.setCustomKey("pending_count_bucket", when {
            pendingCount <= 0 -> "zero"
            pendingCount <= 5 -> "one_to_five"
            else -> "six_plus"
        })
    }

    fun recordHandledFailure(cause: Exception) {
        crashlytics.recordException(cause)
    }
}
~~~

**Cảnh báo:** `setCustomKey` và `recordException` gửi dữ liệu đến dịch vụ theo SDK/collection policy. Không gọi `recordException` cho mỗi HTTP 503 dự kiến; nó có thể tạo noise và vượt limits/quota. Chỉ ghi nonfatal **có ý nghĩa chẩn đoán** theo sampling/rate limit, và không đưa exception message thô nếu có URL/token/PII. Khi cần, hãy tạo lỗi ứng dụng riêng với **safe error code** và sanitize stack/message.

### 7.3. Breadcrumbs không phải “dump mọi thao tác”

Một breadcrumb hữu ích:

~~~text
12:40:11 screen=Capture
12:40:18 media_staged=true
12:40:20 network_state=offline
12:40:27 app_backgrounded=true
12:41:05 worker_retry_state=scheduled
~~~

Không ghi `photo_uri=file:///private/...`, token, email, GPS, raw request payload hoặc nội dung form. Breadcrumb có thể có timestamps/user sequences; vẫn cần privacy review, sampling và retention. Một trace liên tục được gửi sau crash có thể thiếu các event gần nhất do buffering/lifecycle, nên không dùng nó làm transaction log tin cậy.

### 7.4. Tạo crash thử trong môi trường nội bộ

Có thể kiểm SDK với **crash chủ đích trên QA sandbox device** và build kiểm thử được bảo vệ, nhưng:

- Không đưa nút “Test Crash” vào production distribution UI.
- Không thử trên thiết bị có drafts/ảnh thật chưa đồng bộ.
- Không chạy crash vô hạn hay tạo nhiều events gây nhiễu metric.
- Sau test phải xác minh event lên dashboard **đúng app, build, device** và có thể deobfuscate.
- SDK có thể upload reports sau lần mở app kế tiếp hoặc khi có mạng, nên không đặt kỳ vọng mọi event xuất hiện ngay tức thì.

Ví dụ logic QA-only:

~~~kotlin
// Test-only pseudocode; never enable via untrusted remote flag.
fun triggerControlledCrashForQa(isAuthorizedQaBuild: Boolean): Nothing {
    require(isAuthorizedQaBuild) { "Not a QA build" }
    error("SYNTHETIC_QA_CRASH_DO_NOT_SHIP")
}
~~~

Đây là ví dụ giải thích **guard**, không đủ để xác thực security của build: `isAuthorizedQaBuild` không được lấy trực tiếp từ một user-controlled parameter. Production cần loại hẳn test trigger qua source set/variant/build pipeline và verify artifact.

### 7.5. SDK initialization và startup crashes

App có thể crash **trước SDK init** do ContentProvider startup, class loading, native library hoặc splash/DI. Vì vậy số crash SDK có thể thấp hơn thực tế. Android vitals và test device logs là những nguồn bổ sung, không được kết luận “không fatal” chỉ từ dashboard Crashlytics trống.

### 7.6. ANR có thể cần tooling khác

Để điều tra ANR, dùng Android vitals traces, Android Studio profiler, Perfetto, StrictMode ở môi trường kiểm thử và logs có scope, tùy tình huống. **Không** giả mọi SDK crash tool nhận đủ ANR trace trên mọi Android version, device hoặc collection mode. Cần biết **UI main thread làm gì** tại thời điểm bị block.

### 7.7. SDK chỉ thấy điều được phép thu

Khi người dùng không đồng ý collection hoặc thiết bị offline, service có thể không nhận report; một crash trước khi SDK ghi xong cũng có thể thiếu trace. Đây là **missingness**, không phải bằng chứng không có lỗi. Release metrics phải ghi rõ nguồn/coverage và **không ép bật telemetry trái chính sách** chỉ để đạt chỉ số.

### 7.8. Không biến Crashlytics thành bộ nhớ dữ liệu nghiệp vụ

Trạng thái pending outbox, operation ID và remote ACK cần được lưu tại **database/ledger đúng thiết kế**. Crash custom keys chỉ để chẩn đoán, không là source of truth cho việc đã upload hay chưa. Nếu dashboard cho thấy `pending_count_bucket=six_plus`, không suy chính xác có 12 ảnh và không dùng log để tự động xóa file.

## 8. Bảo mật và quyền riêng tư khi thu phản hồi/crash

### 8.1. Phân loại dữ liệu trước khi thu

| Dữ liệu | Nhu cầu chẩn đoán | Rủi ro/cách xử lý |
| --- | --- | --- |
| app versionCode/release ID | Cao | Thường có thể thu theo policy, không là chứng thực |
| Android API level/device class | Cao | Có thể tăng khả năng liên kết thiết bị, cần giới hạn |
| Safe error code | Cao | Chuẩn hóa, không chứa raw URL |
| Stack trace | Cao với crash | Có thể chứa string/path/user data, cần kiểm/redact |
| Breadcrumb screen/action enum | Có ích | Allowlist, giới hạn tần suất |
| Account/tenant IDs | Thường không cần dạng thô | Dùng synthetic/correlation tạm thời nếu được phép |
| Full HTTP headers/tokens | Không | **Không thu** |
| Ảnh hiện trường/EXIF GPS | Không theo mặc định | Chỉ theo quy trình đặc biệt có consent/quyền |
| Password/OTP/session cookie | Không | **Tuyệt đối không log** |
| Email và full device identifier | Không theo mặc định | Data minimization/retention/consent |

**Hash của user ID chưa chắc ẩn danh**: một định danh bền có thể cho phép tái nhận diện/liên kết hoạt động, vẫn cần chính sách dữ liệu cá nhân. Ưu tiên correlation IDs ngắn hạn, ngẫu nhiên, scoped và có TTL thay vì hash email cố định.

### 8.2. Retention, RBAC và audit

Xác định ai được truy cập crash console, attachments và logs, thời hạn giữ, cách xóa theo yêu cầu, hỗ trợ quyền truy cập/khôi phục dữ liệu và cách xuất báo cáo đã ẩn danh. Đội release chỉ cần **đủ evidence cho quyết định**, không nhất thiết có quyền xem toàn bộ dữ liệu cá nhân trong crash reports.

### 8.3. Sự cố dữ liệu ở kênh báo lỗi

Nếu tester gửi screenshot có tên khách hoặc signed photo URL, pipeline ingest nên:

1. Hạn chế/quarantine attachment theo policy.
2. Kiểm và redact trước khi chia sẻ rộng.
3. Chỉ cấp quyền cho owner cần thiết.
4. Đặt retention/deletion phù hợp.
5. Nếu có rò rỉ, theo incident process, không chỉ sửa format ticket.

Không copy đính kèm đó sang các hệ issue tracker hoặc chat khác một cách tự động.

### 8.4. Không dùng client-reported metadata làm authorization

Một request gửi `X-App-Version: 2.7.0` và `X-Beta-Tester: true` có thể được giả mạo. Backend phải xác thực session, tenant, role và object; các header version chỉ hỗ trợ routing/diagnostics theo protocol. Nếu cần bảo đảm app authenticity/integrity, phải thiết kế attestation hoặc signed protocol riêng với server validation, không tin marketing version.

### 8.5. Crash analytics và trẻ vị thành niên/nhóm nhạy cảm

Tùy sản phẩm, quốc gia và đối tượng, việc thu crash/usage metadata có thể cần disclosure, consent, giới hạn collection hoặc biện pháp đặc biệt. Bài không đưa ra pháp lý áp dụng cho mọi trường hợp. Kiểm **privacy policy, data safety declarations, SDK disclosure và retention** hiện hành trước khi triển khai.

### 8.6. Tester có quyền ngừng tham gia

Quy trình thử nghiệm nên có hướng dẫn opt-out, dừng gửi feedback và xử lý dữ liệu đã thu theo policy. Không thiết kế “bạn phải cho phép gửi toàn bộ logs và ảnh thật mới được dùng app” nếu điều đó không phù hợp quyền người dùng/product/legal requirements.

### 8.7. Telemetry cost và giới hạn event

Ghi mỗi vòng retry vào nonfatal như một exception có thể tạo hàng nghìn events và che vấn đề thật. Dùng **counters/sampled summaries**, safe error codes và structured metrics cho hành vi dự kiến; để crash SDK ghi **exceptions bất thường**. Quản quota, sampling và CI kiểm không phát sinh event storm.

### 8.8. Phân biệt điều tra lỗi với giám sát hành vi cá nhân

Mục tiêu beta feedback là **cải thiện chất lượng ứng dụng**, không giám sát nhân viên/người thử vượt scope. Không dùng breadcrumb để suy năng suất cá nhân hoặc tracking location ngoài mục đích đã công bố. Trong báo cáo phát hành, công bố số liệu **tổng hợp** theo build/cohort thay vì hồ sơ cá nhân.

## 9. Đọc crash report và tái hiện lỗi đúng build

### 9.1. Bộ thông tin tối thiểu của một crash event

~~~text
crash_event_id: evt-270-rc1-018 (synthetic)
app_identity: com.example.fieldinspection
release_id: fieldinspection-2.7.0-rc1
versionName: 2.7.0
versionCode: 570010
source_sha: source-rc1-synthetic
build_variant: release
artifact_sha256: must be measured on actual build
android_api: 34
abi: arm64-v8a
device_memory_class: mid
foreground_screen: Capture
stack_symbolication_state: NEEDS_MAPPING
occurred_at: 2026-12-15T12:45:00Z
ingestion_at: UNKNOWN
~~~

**Những ID, hash placeholder và event đều giả định.** Trong dự án thật, đừng tự điền `source_sha` từ tên branch mà không có build provenance, hoặc mặc định versionName đủ để chọn mapping.

### 9.2. Đọc stack từ trên xuống nhưng đừng kết luận quá sớm

Một stack trace giả lập:

~~~text
java.lang.IllegalStateException: image reference is no longer valid
  at com.example.fieldinspection.media.ImageLoader.decode(ImageLoader.kt:87)
  at com.example.fieldinspection.media.ImagePreviewViewModel.open(ImagePreviewViewModel.kt:132)
  at ...
~~~

Đây là chuỗi **giảng dạy**, không chứng minh ImageLoader là root cause. Lỗi có thể xuất phát từ Photo Picker URI permission, lifecycle cancellation, staged file bị cleanup sớm hoặc race khi app background. Cần:

1. Trace và causality chain (từ nguyên nhân sâu, thread, suppressed exceptions nếu có).
2. State tại lỗi: file còn? URI grant còn? app foreground? user đã logout?
3. Thứ tự sự kiện và source code của **đúng versionCode**.
4. Tái hiện bằng QA fixture, không sửa ngay dòng đầu tiên của stack.

### 9.3. Bắt đúng issue group

Một issue trong crash SDK có thể chứa **nhiều events**. Người dùng nói “app crash 3 lần” không nhất thiết thành 3 issues. Khi báo cáo:

- `issue_groups`: số nhóm trace.
- `fatal_events`: số sự kiện được báo cáo.
- `affected_users`: users có ít nhất một sự kiện theo định nghĩa SDK.
- `crashed_sessions`: sessions được đánh dấu crash theo SDK.

Trường hợp privacy cho phép, một event có thể có user pseudonym nhưng **không cần định danh cá nhân bền**. Nếu không thể tính unique users đáng tin cậy, báo số **known sessions/events** và giới hạn, không giả có tỷ lệ crash-free users.

### 9.4. Device/OS segmentation

Ví dụ RC1 có **9 users bị crash**, trong đó 7 thuộc nhóm **30 active users RAM thấp** và 2 thuộc **150 active users còn lại**. Trong fixture:

\[
\mathrm{AffectedUserRate}_{\mathrm{lowRAM}}=\frac{7}{30}=23.33\%.
\]

\[
\mathrm{AffectedUserRate}_{\mathrm{other}}=\frac{2}{150}=1.33\%.
\]

Kết quả này gợi ý **image memory pressure/OOM hoặc behavior theo device class**, nhưng không chứng minh nguyên nhân. Cần xem số lần mở tính năng ảnh, OEM/OS/ABI, runtime memory traces và vòng đời URI. Không ngoại suy từ 30 testers thành mọi máy RAM thấp ngoài thị trường.

### 9.5. Một crash trên một phiên bản OS

Nếu fatal chỉ xuất hiện trên Android API level mới khi target SDK thay đổi, kiểm behavior changes, quyền Photo Picker, foreground service, notification restrictions hoặc file protection. Nhưng **không** kết luận OS là nguyên nhân chỉ vì các máy đó chạy phiên bản mới: chúng có thể cũng là một OEM/CPU khác, có dữ liệu nhiều hơn hoặc chiếm phần lớn feature exposure.

### 9.6. Crash sau account switch

Một callback background gửi response sau khi A logout/B login có thể:

- Crash vì UI state đã bị dispose.
- Không crash nhưng ghi A data vào B cache.
- Retry upload với B token cho operation của A.

Tại đây cần **traces và authorization/data tests**, không chỉ một fix `try/catch`. Cần cancellation, owner binding, session revision và server authz. Một crash được sửa bằng cách nuốt exception mà vẫn rò data **không phải fix hợp lệ**.

### 9.7. Crash early startup

App có thể crash trước login, SplashScreen/DI SDK init hoặc class loading. Khi SDK không kịp báo cáo, xem Play Android vitals/Pre-launch report, `logcat` trên thiết bị QA, startup traces và app bundle split/native library dependencies. Đừng yêu cầu user production bật developer options rồi gửi toàn bộ log nếu có cách tái hiện an toàn hơn.

### 9.8. Chốt root cause bằng test

Một root-cause note có thể là:

~~~text
Hypothesis: photo staged-file cleanup runs before remote ACK.
Evidence: synthetic test sees delete at t1, ACK at t3.
Expected invariant: staged original exists for every PENDING operation.
Fix: separate evictable preview cache from durable upload staging.
Regression test: process kill + offline -> online + retry.
Affected versions: 570010; fixed candidate: 570011 after verification.
~~~

Không dùng câu “sửa vì không crash nữa” làm root cause. **Data invariant** phải được test trước ACK và sau retry; nếu chỉ giảm fatal events mà file vẫn mất, issue chưa được đóng.

## 10. R8/ProGuard mapping và native symbols: đúng build mới đọc đúng stack

### 10.1. Vì sao release stack thường khó đọc?

Android release variants có thể dùng **R8/minification/obfuscation**, làm class/method names chuyển thành ký hiệu ngắn. Crash trace sẽ khó map sang source. Để deobfuscate cần **mapping file của chính artifact/variant/code**. Native crash cần **debug symbols** cho các native libraries ABI tương ứng. Đây là **release artifact provenance**, không phải việc bổ sung một dòng log.

### 10.2. Kotlin/Java R8 mapping

Một release build minh họa có:

~~~kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            // R8 rules depend on the actual project and AGP version.
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
}
~~~

Đây là **excerpt**, không phải lệnh bắt buộc bật minification cho mọi project. Khi build tạo mapping, phải lưu nó **theo versionCode và artifact hash** trong kho có access control. Tên/thư mục output phụ thuộc Gradle/plugin, không hardcode một đường cho mọi AGP version rồi giả file luôn tồn tại.

### 10.3. Nguyên tắc mapping

~~~text
App: com.example.fieldinspection
Version: 2.7.0
Code: 570010
Variant: closedBetaRelease
Source SHA: X
Signed artifact SHA: H-X
R8 mapping SHA: M-X

Deobfuscation must use M-X for stack from H-X.
Mapping from code 570011 / artifact H-Y is NOT interchangeable.
~~~

Nếu không có mapping đúng, trạng thái sự cố là **NEEDS_SYMBOLS**. Không dùng mapping của RC2 chỉ vì cả hai có `versionName=2.7.0`; có thể tạo stack sai và gửi kỹ sư sửa nhầm.

### 10.4. Upload mapping tới nơi nhận crash

Khi dùng **Firebase Crashlytics Gradle integration** (đúng SDK/plugin version và permissions), pipeline có thể tự upload R8 mapping cho các builds được cấu hình. Google Play cũng có các quy trình cung cấp deobfuscation files cho Play reporting, tùy artifact/app bundle/console hiện hành. **Hai nơi nhận có ingestion/state khác nhau**.

Một check release cần xác minh **mapping được tạo, gắn với build và đã upload/được chấp nhận khi cần**; không coi việc đã bật `minifyEnabled` là đủ.

### 10.5. NDK symbols và ABI

Nếu app dùng C/C++/JNI hoặc SDK có native components, native crashes thường có PC/address và library names. Muốn symbolicate, cần **debug symbols phù hợp với đúng .so build, ABI và binary identity**. Android Gradle Plugin có thể hỗ trợ cấu hình debug symbol levels cho native libraries.

Ví dụ cấu hình minh họa:

~~~kotlin
android {
    buildTypes {
        getByName("release") {
            ndk {
                debugSymbolLevel = "SYMBOL_TABLE"
            }
        }
    }
}
~~~

Tùy nhu cầu và kích thước symbols, level như `FULL` có thể bổ sung thông tin; **kiểm plugin/documentation hiện hành** và yêu cầu privacy/storage. Nếu native SDK bên thứ ba không cung cấp symbol đầy đủ, cần ghi giới hạn trong incident report, không đoán được tên hàm từ địa chỉ hex.

### 10.6. Crash-free metric không xác nhận symbolication

Một dashboard có thể tính tỷ lệ crash trong khi traces toàn `a.b.c` hoặc `libfoo.so + 0x...`. Vì vậy nên có quality gate riêng:

- Fatal test crash được ghi đúng build.
- Có **deobfuscated stack** cho code minified.
- Có native symbol handling cho phần native có rủi ro.
- Mapping files/dSYMs (trong Android chỉ cần Android mapping/native symbols; dSYM là iOS) lưu đúng release manifest.

Không nhầm **Android R8 mapping** với **iOS dSYM**: hai cơ chế ký hiệu của hai nền tảng khác nhau.

### 10.7. Không phát tán mapping không kiểm soát

Mapping files tiết lộ cấu trúc class/method nội bộ; có thể không phải bí mật cấp cao nhưng vẫn là artifact cần quyền truy cập, retention và integrity. Không để file tự động được tải công khai qua đường crash ticket. Quan trọng hơn: **không nhét signing private keys và service-account JSON vào cùng artifact bundle**.

### 10.8. Khi mapping upload thất bại

Trình tự:

1. Kiểm file mapping/NDK symbols có được tạo không.
2. Kiểm đúng source/versionCode/variant/artifact.
3. Kiểm plugin task/credentials/network upload với permission an toàn.
4. Query trạng thái nhận symbols trên dịch vụ crash nếu hỗ trợ.
5. Giữ build trong testing hoặc xử lý gate theo risk policy cho đến khi quan sát được stack đủ chẩn đoán.
6. Nếu không thể upload ngay, **lưu mapping an toàn** và có procedure upload lại đúng file, không rebuild giả tạo một mapping khác.

Đừng gọi một trace chưa deobfuscate là “bug thư viện chung” chỉ vì top frame là tên một ký tự.

## 11. Android vitals và Crashlytics: mẫu số phải đúng

### 11.1. Nhiều metrics trông giống nhau nhưng không cùng định nghĩa

**Android vitals** có thể thể hiện các metrics như **user-perceived crash rate** hoặc **user-perceived ANR rate** theo definitions/eligibility của Google Play, bao gồm khái niệm người dùng hoạt động và tương tác trong kỳ đo. **Crashlytics** có các chỉ số như crash-free users/crash-free sessions theo SDK. **Internal analytics** có sessions/events theo app. Các metrics này **không được giả cùng population, khoảng thời gian hoặc phiên bản công thức**.

Khi báo cáo phải ghi **tên metric đúng theo nguồn**, không đổi tất cả thành “crash rate”.

### 11.2. Crash-free users trong fixture

Với kỳ đo của **RC1**:

- Active users: `180`.
- Users có ít nhất một crash trong kỳ: `9`.

\[
\mathrm{CrashFreeUsers}=
\frac{\mathrm{ActiveUsers}-\mathrm{UsersWithCrash}}
{\mathrm{ActiveUsers}}\times100\%.
\]

Do đó:

\[
\mathrm{RC1}=\frac{180-9}{180}\times100\%=95.00\%.
\]

Đây là **phép tính trên fixture** nếu 180 và 9 dùng cùng định nghĩa user/kỳ thu. Không mặc định khớp chính xác số do Crashlytics hoặc Play tính, vì filtering/collection khác.

### 11.3. Crash-free sessions trong fixture

RC1 có `360 sessions`, trong đó `16 sessions có crash`. Tính:

\[
\mathrm{CrashFreeSessions}=
\frac{\mathrm{Sessions}-\mathrm{CrashedSessions}}
{\mathrm{Sessions}}\times100\%.
\]

\[
\mathrm{RC1}=\frac{360-16}{360}\times100\%
\approx95.56\%.
\]

**Crash-free sessions 95,56% khác crash-free users 95,00%.** Không báo một số mà quên ghi mẫu số.

### 11.4. RC2 và chênh lệch

RC2 có `200 active users`, `2 users gặp crash`, `480 sessions`, `3 crashed sessions`. Theo cùng cách:

\[
\mathrm{RC2Users}=\frac{200-2}{200}\times100\%=99.00\%.
\]

\[
\mathrm{RC2Sessions}=\frac{480-3}{480}\times100\%=99.375\%.
\]

Chênh lệch **crash-free sessions** giữa RC2 và RC1:

\[
99.375\%-95.555\ldots\%
\approx3.82\text{ điểm phần trăm}.
\]

Chênh lệch **crash-free users** là **4,00 điểm phần trăm**. Tuy nhiên số liệu tổng hợp **không chứng minh nhân quả**: cohort, exposure, OS mix, thời lượng dùng, collection và kỳ quan sát có thể khác. Cần matched cohorts/feature-level regression và severity review.

### 11.5. Tỷ lệ người dùng gặp crash không bằng tỷ lệ sessions crash

\[
\mathrm{AffectedUserRate}=\frac{9}{180}=5\%,
\quad
\mathrm{CrashedSessionRate}=\frac{16}{360}\approx4.44\%.
\]

Đây là complements trong cùng fixture của **crash-free users/sessions** tương ứng; không nói “RC1 có 5% Android vitals user-perceived crash rate” nếu **Android vitals population/definition chưa được chứng minh tương đương**.

### 11.6. Đừng dùng tổng tester được mời

Nếu lấy `9/240=3.75\%` rồi gọi đó là tỷ lệ affected active users thì sai mẫu số: 60 người mời **chưa chạy app**. Tỷ lệ người mời phản hồi hoặc tỉ lệ participation có thể dùng denominator invites, nhưng **không phải crash rate**. Cần định nghĩa metric trước khi tính.

### 11.7. Tính crash rate theo feature exposure

Một số tester chỉ đăng nhập; crash khi mở ảnh phải xét **số người/phiên thực sự mở ảnh**. Giả sử synthetic **80 user** mở tính năng preview trong RC1 và **8 user** gặp crash ở đó:

\[
\mathrm{FeatureAffectedRate}=\frac{8}{80}\times100\%=10\%.
\]

Đây là tỷ lệ có điều kiện theo **feature exposure**, không phải overall crash rate. Nếu cùng một user bị crash nhiều lần, đếm theo unique users khác với events. Khi event tracking chưa được phép hoặc không đáng tin cậy, ghi “exposure UNKNOWN” thay vì bịa 80.

### 11.8. Ngưỡng, khoảng tin cậy và sample size

Một cohort 20 devices không gặp crash không chứng minh crash probability bằng 0. Có thể dùng **khoảng tin cậy/ước lượng Bayesian hoặc kiểm định phù hợp** cho quyết định rủi ro, nhưng phải xét sample independence và heterogeneity; sessions từ cùng một user **không độc lập hoàn toàn**. Không áp một công thức tỷ lệ binomial đơn giản rồi mặc định 480 sessions là 480 người độc lập.

Một rule of thumb: số sự kiện rất ít có thể biến động mạnh; yêu cầu **thời gian thử đủ, thiết bị/OS mix đủ, regression cases được chạy**, không chỉ thấy dashboard xanh vài giờ.

### 11.9. Mẫu thiết bị có thể làm sai kết luận

Nếu RC1 có nhiều máy RAM thấp nhưng RC2 phần lớn là flagship, crash rate RC2 giảm có thể do **selection bias**. Nên lập bảng so theo subgroup:

| Subgroup | RC1 active/crashed users | RC2 active/crashed users | Có thể kết luận? |
| --- | --- | --- | --- |
| Low RAM | 30 / 7 | 20 / 0 (synthetic) | Không đủ chứng minh fix vì mẫu/usage khác |
| Other | 150 / 2 | 180 / 2 (synthetic) | Cần xem feature exposure |
| Tổng | 180 / 9 | 200 / 2 | Chỉ là mô tả tổng |

**Lưu ý:** RC2 20 low-RAM testers không crash có thể chưa chạy flow ảnh; phải xác nhận test charter và observation window.

### 11.10. Tập dữ liệu crash có thể đến muộn

Một user gặp crash lúc offline và mở app hôm sau mới upload event; dashboard lọc “hôm nay” có thể thiếu dữ liệu chưa ingest. Với Play Android vitals, có aggregation/processing windows theo provider. Release dashboard nên có:

- `occurred_at` vs `received_at`.
- Build cohort and versionCode.
- Data freshness/last successful sync.
- Numerator/denominator source.
- Unknown/missing coverage.

Đừng đưa kết luận “0 crash trong 30 phút” khi chỉ có 3 tester active hoặc SDK collection chưa được kiểm.

### 11.11. Tránh Simpson's paradox trong rollout

Nếu RC2 có nhiều users trên thiết bị ít crash và ít users trên devices có vấn đề, overall metric có thể tốt lên **dù cùng subgroup không cải thiện**. Phải xem **theo API level/OEM/memory class và feature exposure**, không ra quyết định chỉ bằng tổng. Có thể tạo weighted comparison theo population mục tiêu nếu dữ liệu cho phép; ghi giả định rõ và không dùng weights tự chọn để tô đẹp kết quả.

### 11.12. Không cộng dữ liệu các nguồn khác nhau

Crashlytics có 5 fatal events, Android vitals có 4 user-perceived crashes, support có 3 tickets: **không được cộng thành 12 crashes**. Có thể là overlapping events/populations, khác time windows và unit. Tạo bảng đối chiếu bằng **source + metric definition + build + period + denominator**.

## 12. Dashboard triage: từ crash clusters đến quyết định

### 12.1. Một dashboard beta phải trả lời được gì?

1. Build/candidate nào đang được tester chạy?
2. Bao nhiêu người **được mời / đã cài / hoạt động / thực hiện feature**?
3. Fatal crashes, ANRs, nonfatals và business failures nào đang mở?
4. Những OS/device groups nào chịu ảnh hưởng?
5. Issues có bắt đầu sau build mới không?
6. Có issue nào là P0/P1, có data-loss/authorization impact không?
7. Có symbolication/QA evidence đủ cho root cause không?
8. Owner và trạng thái fix/retest hiện tại là gì?
9. Kỳ quan sát/ingestion đã đủ tin cậy chưa?
10. Điều kiện để mở rộng rollout là gì và ai phê duyệt?

### 12.2. Bảng điều hành synthetic

| Chỉ số | RC1 (570010) | RC2 (570011) | Chú thích |
| --- | ---: | ---: | --- |
| Invited tester pool | 240 | 240 | Cùng danh sách mời, không là active denominator |
| Active users | 180 | 200 | Có mở app trong kỳ riêng |
| Sessions | 360 | 480 | Định nghĩa sessions nội bộ nhất quán giả định |
| Users có crash | 9 | 2 | Không đồng nghĩa fatal events |
| Crashed sessions | 16 | 3 | Có thể nhiều events trong một session |
| Crash-free users | 95,00% | 99,00% | Tính từ fixture |
| Crash-free sessions | 95,56% | 99,375% | Tính từ fixture |
| P0 data incidents | 1 | Chưa xác nhận đã hết | Chặn release khi còn mở |
| R8 mapping uploaded | MISSING ở RC1 (synthetic) | VERIFIED ở RC2 (giả định cần kiểm) | Không được tự gán PASS ngoài hệ thực |
| Current release gate | **NO GO** | **BLOCKED/REVIEW** | Chưa đủ evidence data gate |

Không dùng hàng “R8 verified” như chứng cứ có thật; toàn bộ là mô phỏng. **RC2 có crash-free rate cao hơn nhưng vẫn chưa release-ready** khi đường offline file persistence còn chưa được retest.

### 12.3. Một incident có thể giảm crash nhưng tăng mất dữ liệu

Ví dụ developer thêm `catch(Exception)` quanh image upload rồi bỏ qua. Crash event giảm, nhưng task coi upload thành công và xóa staged file. Đây là **metric gaming vô tình** nếu đội chỉ nhìn crash-free rate. QA phải kiểm:

~~~text
if (server ACK not confirmed):
    original staged file MUST remain durable
    outbox operation MUST remain pending/retryable

if (server ACK confirmed for same operation and owner):
    transition to ACKED according to idempotency policy
    cleanup only per safe retention policy
~~~

Đây là **logic invariant minh họa**, không là code Kotlin. Những giá trị backend/trạng thái phải được xác thực, không coi “HTTP request không ném exception” là ACK.

### 12.4. Chuẩn hóa issue board

Một board có các cột:

~~~text
P0 Data/Security
P1 Fatal crash/ANR core flow
P2 Functional/Performance
P3 UX/cosmetic

Within each:
  issue_id | affected_builds | cohort | severity
  observed_count + metric definition
  root_cause_state | owner | fix_build
  verify_evidence | release_gate_state
~~~

Không xếp priority chỉ theo issue count. Một P0 với 1 tester có bằng chứng rõ **quan trọng hơn 100 complaints trùng về màu nút** nếu tác động đến dữ liệu/riêng tư.

### 12.5. Số liệu theo từng bản sau hotfix

Không vẽ một đường “2.7.0” gộp 570010/570011 khi hotfix đã thay image decoder. Dashboard cần segmentation versionCode và marker của deployment. Nếu store staged rollout đưa hai builds hoạt động song song, hãy theo dõi **install base của từng code**, không gán mọi crash sau giờ release cho build mới.

### 12.6. Bộ ba evidence cho quyết định

- **Crash/ANR evidence:** traces đã symbolicate, version/build/source và mức độ.
- **Feature/data evidence:** regression tests, old DB fixture/outbox checks, network/OS lifecycle.
- **Tester feedback:** hành vi/UX được quan sát ngoài logs, device/context/steps.

Chỉ khi ba nhóm được xem xét trong phạm vi bắt buộc mới có cơ sở cân nhắc **GO/CONDITIONAL GO/NO GO**. Kênh không có dữ liệu phải được ghi là **UNKNOWN/BLOCKED** khi là mandatory, không tự suy PASS.

### 12.7. Xuất báo cáo mà không nhân đôi thông tin

Báo cáo release nên dùng bảng tổng hợp **metric name/source/unit/period/cohort/value/owner/evidence URL**. Có thể đính kèm số issue IDs và release hash; không cần chụp màn dashboard đầy token/PII. Nếu muốn lưu CSV trong dự án, đó phải là file báo cáo nằm trong quy trình được phép; **bài học này không tạo dữ liệu telemetry thật**.

### 12.8. Thời gian hồi đáp feedback

Với P0/P1, cần escalation/incident response theo chính sách sản phẩm; với P2/P3, có thể triage theo cadence của beta. Đặt **owner, review date và trạng thái**, không hứa thời gian phản hồi cố định mà hạ tầng/team chưa cam kết. Một feedback lặp lại chưa được xử lý làm mất niềm tin tester và tăng rủi ro ship lỗi.

## 13. Chẩn đoán ANR, treo UI và hiệu năng từ bản thử

### 13.1. Vì sao tester báo “crash” nhưng thực ra là ANR?

Người dùng nói “app đứng hình rồi tôi đóng” có thể mô tả **ANR**, main-thread jank, mạng chậm, activity bị OS hủy, hoặc một crash thật. Trước tiên hỏi **dấu hiệu**:

- Có hộp thoại “App isn't responding” không?
- UI có không nhận chạm trong vài giây không?
- App tự thoát về Home hay user bấm Back/force stop?
- Sau relaunch có state/draft còn không?
- Có trace fatal, ANR hoặc chỉ slow frame metric tương ứng?

**Không gắn nhãn “fatal” khi chưa có bằng chứng**; ưu tiên giảm sai lệch mô tả, không đòi tester biết thuật ngữ kỹ thuật.

### 13.2. Những nguồn gây ANR thường gặp

| Bề mặt | Anti-pattern | Kiểm nghiệm |
| --- | --- | --- |
| Main thread | Đọc ảnh lớn, decode bitmap đồng bộ | Main thread trace, profiler |
| SQLite/Room | Query/migration lớn trên main thread | StrictMode/instrumentation, DB timings |
| Binder/API | Gọi đồng bộ blocking, lock contention | Thread dump/binder traces |
| Synchronization | Deadlock giữa UI và worker | Thread dump, lock graph |
| Rendering | Layout/recomposition quá nặng | Frame timeline/profiler |
| Startup | SDK init blocking trước first frame | Startup profile, startup traces |
| Broadcast/service | Công việc vượt execution constraints | ANR type, OS callback deadlines |
| GC/memory pressure | Allocation/Bitmap churn | Heap/time profiling và device class |

Không phải mọi slow frame đều thành ANR; Android có detector/timeout conditions riêng. Cần phân biệt **jank**, **long startup**, **ANR**, **OOM fatal** và **process killed by OS for resource pressure**.

### 13.3. StrictMode/Perfetto trong QA

StrictMode có thể phát hiện disk/network access trên main thread khi cấu hình phù hợp, nhưng không phải công cụ chứng minh không có ANR. Perfetto/Android Studio Profiler cung cấp traces/perf insight; cần dùng trên **thiết bị/OS/phiên bản thật tương ứng lỗi**. Các logs/traces có thể lớn và nhạy cảm; thu theo quyền/test fixture và retention.

Ví dụ bật StrictMode **chỉ trong test/debug build được phép**:

~~~kotlin
import android.os.StrictMode

fun enableStrictModeForQa() {
    StrictMode.setThreadPolicy(
        StrictMode.ThreadPolicy.Builder()
            .detectAll()
            .penaltyLog()
            .build()
    )
}
~~~

Không giả `detectAll()` bắt mọi loại ANR; và không tự bật `penaltyDeath()` trên production vì nó có thể tạo crash có chủ đích. Với CI, định nghĩa source-set/variant guard thay vì user toggle không kiểm soát.

### 13.4. ANR gắn với tác vụ nền

Một WorkManager job nên chạy ngoài main thread và có constraints/retry hợp lý, nhưng vẫn có thể gây ANR gián tiếp qua UI thread, DB lock hoặc callback blocking. Kiểm:

- Worker type và dispatcher/executor.
- DB transactions kéo dài và contention.
- Foreground service/notification rules nếu task cần.
- Backoff/retry không bận chạy liên tục.
- App bị process kill rồi worker khởi động lại.

Đừng fix bằng việc “vô hạn hóa timeout” hoặc disable ANR detection; cần loại bỏ blocking/cancellation lỗi.

### 13.5. Crash vs ANR vs business failure trong quyết định

Một ANR xuất hiện khi kỹ thuật viên bấm **Lưu biên bản** có thể nghiêm trọng hơn một fatal chỉ xảy ra trong màn thí nghiệm không dùng. Release gate nên xét **flow, khả năng phục hồi và tác động dữ liệu**. Android vitals có thể có quality thresholds/treatment theo chính sách hiện hành, nhưng team không nên dùng một ngưỡng tuyệt đối lấy từ ví dụ học thuật thay cho SLO của sản phẩm.

### 13.6. Theo dõi before/after có controls

Giả sử RC1 p95 time-to-first-frame cao trên thiết bị RAM thấp, RC2 giảm. Cần cùng feature workload, device cohort, battery/thermal state và nguồn đo đáng tin. Không so cold-start có cache trống ở RC1 với warm-start có cache ở RC2 rồi tuyên bố performance fix. Crash/ANR metrics phải kèm **tập điều kiện** khi đánh giá.

### 13.7. ANR report có thể đến chậm và thiếu stack

Android vitals và SDK reporting không luôn có trace chi tiết cho mọi issue; **không thấy ANR trace** không chứng minh tester bịa. Giữ issue `NEEDS_EVIDENCE`, thử thêm repro trên QA devices và dùng tool hợp lệ. Không yêu cầu tester root máy hoặc gửi toàn bộ /data của ứng dụng.

### 13.8. Khi fix ANR làm tăng lỗi khác

Di chuyển decoding sang background có thể giảm main-thread blocking nhưng tạo **race account switch, leaked bitmap references, stale UI updates**. Sau fix, ngoài retest ANR, kiểm process death/cancellation/owner binding. Performance optimization phải giữ **data/authorization invariants**.

## 14. Tình huống crash Android đặc thù vòng đời và quyền

### 14.1. Foreground/background/cold start

Trong Android, Activity có thể bị dừng/hủy, tiến trình có thể bị OS kết thúc, và app quay lại bằng cold start. Một callback lâu có thể trỏ tới Activity đã bị destroy; một saved-state restore có thể chứa URI/file reference không còn hợp lệ. Beta test phải bao gồm:

1. Mở feature trong foreground.
2. Đưa app background khi đang capture/upload.
3. Đợi/giả lập process kill trong QA.
4. Relaunch qua launcher, notification hoặc deep link.
5. Kiểm state/worker resumes và không hiển thị nội dung user cũ.

**Không đặt lịch chính xác** cho job background theo giờ kịch bản rồi cho rằng Android OS bắt buộc chạy đúng mốc; dùng controlled scheduler/test hooks để kiểm.

### 14.2. Camera/Photo Picker và URI permissions

Một URI được trả từ Photo Picker hoặc content provider có quyền truy cập theo policy khác với file do app sở hữu. Nếu app chỉ lưu URI tạm rồi worker đọc sau process death, có thể gặp `SecurityException`, file unavailable hoặc lỗi feature. Cần quản **lifecycle quyền truy cập phù hợp, copy vào durable staging được phép hoặc lưu reference đúng semantics**, test trên OS versions hỗ trợ.

Không yêu cầu quyền storage rộng chỉ để workaround một lỗi grant; dùng APIs phù hợp và kiểm chính sách target SDK.

### 14.3. Low memory/OOM và bitmap

Ảnh độ phân giải lớn có thể gây allocation churn và crash/OOM trên máy RAM ít, nhất là khi decode nhiều bitmap cùng lúc. Kiểm:

- Decode bounds/sample size, thumbnail vs original.
- Streaming/compression và bộ nhớ theo feature.
- Image cache eviction vs durable pending original.
- App background bị reclaimed và file reopening.
- NDK/native decoder nếu có.

**Không** xóa original pending-upload file để giảm RAM: original cần tồn tại đến khi server ACK hoặc theo retention có xác minh.

### 14.4. Permission denial là test path thường bị bỏ qua

Tester có thể từ chối camera/notifications/microphone; app phải hiển thị UX thay thế, không crash hoặc deadlock. Nếu quyền chỉ được cấp một lần/thu hồi qua Settings, test permissions after relaunch. Không giả một permission model giống trên mọi Android API. **versionCode cao hơn không đồng nghĩa quyền được cấp.**

### 14.5. Doze và battery optimizations

Tác vụ nền có thể bị trì hoãn bởi hệ điều hành, constraints mạng/charging và battery optimizations theo OEM. Một tester báo “tôi tắt màn 5 phút chưa thấy upload” không tự chứng minh crash hoặc WorkManager lỗi; cần biết expected scheduling/SLA và trạng thái task. Tuy nhiên nếu UI **nói Upload complete trước server ACK** thì là logic bug nghiêm trọng.

### 14.6. Push/deep link vào app đã chết

Thông báo có thể đưa người dùng vào cold start mà session đã hết hạn hoặc tenant đã thay đổi. Nếu deep link chứa ID biên bản A, backend phải kiểm user hiện tại có quyền. Crash analytics có thể ghi navigation stack nhưng **không được log raw deep link có token/PII**. Regression test cho **deny access** cần tồn tại dù crash rate bằng không.

### 14.7. Multi-window, rotation, font scale

Rotation/recreation, foldable/multi-window và font scale lớn có thể làm app crash do state serialization hoặc phát sinh UI overlap. Ma trận beta nên lấy các nhóm phù hợp population, không chỉ portrait flagship. Hạn chế screenshot chứa thông tin nhạy cảm; dùng fixture synthetic.

### 14.8. Native libraries/ABI

Một native codec chỉ có `arm64-v8a` symbol issue, trong khi một số máy khác chạy `armeabi-v7a` hoặc x86 emulators. Segmentation **ABI + library build ID** giúp tránh áp fix một code path không xảy ra trên device. AAB splits/delivery và packaged native libraries phải được kiểm trên artifact release.

## 15. Tập dữ liệu offline và account switch: không thể thay bằng crash metric

### 15.1. Invariant của ảnh pending

Một ảnh original được chụp cho `OP-270-1` cần:

~~~text
CAPTURED
  -> STAGED_DURABLY
  -> PENDING_UPLOAD
  -> RETRYABLE_ON_NETWORK_FAILURE
  -> ACKED_BY_BACKEND_FOR_SAME_OPERATION_AND_OWNER
  -> CLEANUP_ELIGIBLE_BY_RETENTION_POLICY
~~~

**Không được** chuyển trực tiếp `PENDING_UPLOAD → CLEANUP` chỉ vì HTTP request kết thúc mà không throwing exception. Mất ảnh không có crash report vẫn là P0 nếu ảnh chưa thể khôi phục và người dùng nghĩ đã được lưu.

### 15.2. Dữ liệu fixture trước khi nâng

~~~text
App: FieldInspection Android 2.6.4 (560044)
Account: INSPECTOR-A / TENANT-NORTH
Records: 64
Staged original photos pending: 12
Outbox:
  operationId: OP-270-1
  recordId: INSP-270
  revision: 4
  state: PENDING
Network: OFFLINE
~~~

Sau cài RC1/RC2 có cùng applicationId/signing lineage, test cần so **64 records, 12 originals và OP-270-1** trước ACK. Tất cả là fixture giả; không đọc dữ liệu ứng dụng khách hàng để làm bài.

### 15.3. Quy trình test hỏng mạng có kiểm soát

1. Seed R1 data/ảnh bằng app cũ và xác minh checksums.
2. Update bằng release-like signed AAB/APK qua kênh được phép.
3. Mở app khi OFFLINE; kiểm DB, files và outbox.
4. Cho worker chạy khi ONLINE, inject HTTP 503/timeout.
5. Giả lập server commit nhưng ACK bị mất ở subtest khác.
6. Retry với **same stable operation ID**, không gửi duplicate effect.
7. Nhận canonical ACK, cleanup theo policy (không xóa trước).
8. Process kill/relaunch khi cần, xác minh state bền.

**Background work không hứa giờ chạy chính xác**; dùng fake backend/test scheduler để kiểm transitions thay vì cố đợi một OS timing.

### 15.4. A→B account switch

Khi A logout/B login:

- A outbox operations phải giữ owner/tenant A và không dùng B token.
- B không được xem A ảnh/drafts trong UI/cache.
- A callback đến muộn bị hủy/loại bỏ theo session revision.
- Backend kiểm object/tenant authorization độc lập client build.
- Nếu A data chưa thể sync, app có UX rõ để quay lại tài khoản đúng và tiếp tục, không âm thầm xóa.

Một SDK crash có thể báo exception khi callback đến UI bị disposed; nhưng **fix đúng** vẫn phải bảo vệ state và authz, không chỉ catch.

### 15.5. Data integrity telemetry

Có thể theo dõi **đếm/tổng hợp** như:

~~~text
pending_count_bucket = six_plus
outbox_oldest_age_bucket = day_or_more
last_sync_state = retrying
server_ack_received = false
schema_version = 7
~~~

Không lưu raw photo content, tenant IDs hoặc access tokens trong crash keys. Nếu cần điều tra một operation cụ thể, dùng **correlation ID có TTL và quyền truy cập kiểm soát** trong backend/test artifacts, không public crash dashboard.

### 15.6. Không dùng crash SDK làm bằng chứng ACK

Crashlytics custom key `server_ack_received=true` là **client-reported telemetry**, không có tính toàn vẹn nghiệp vụ. Server ledger + DB state mới là oracle cho idempotent upload; crash report chỉ giúp tìm thời điểm nghi ngờ. Đặc biệt khi một app bị sửa/instrument, các keys có thể sai.

### 15.7. Chặn release theo dữ liệu thay vì tỷ lệ crash

Giả sử RC2 có **99,375% crash-free sessions** nhưng test offline chỉ còn **11/12 original photos**. Đây là **NO GO**, bởi mất một file pending là lỗi dữ liệu. Công thức:

\[
\mathrm{PendingOriginalRetention}=\frac{11}{12}\times100\%
\approx91.67\%.
\]

Với invariant **12/12 phải còn trước ACK**, 91,67% là FAIL. Không dùng tỷ lệ “trên 90%” để chấp nhận mất dữ liệu.

### 15.8. Test old-client backend compatibility

Ngay cả khi app mới không crash, backend update có thể trả response/enum mà app cũ không parse. Beta cần chạy **2.6.4 + backend dual** và **2.7.0 + backend dual** theo support policy. Nếu old-client auth/upload fail sau server deploy, đây có thể là release blocker độc lập với fatal metrics app mới.

## 16. Tái kiểm sau khi sửa: new artifact, new evidence

### 16.1. Một fix chỉ có ý nghĩa nếu đã nằm trong build tester chạy

Quy trình:

~~~text
Issue found in RC1 versionCode 570010
  -> fix source + tests
  -> create RC2 with code 570011
  -> build, sign, inspect, hash
  -> verify crash mapping/native symbols for RC2
  -> run targeted reproduction and old-data regression
  -> invite relevant testers to RC2
  -> observe metrics by 570011 cohort
  -> release gate decision
~~~

Không dùng test report `FIXED_IN_MAIN` để đóng issue `VERIFIED_ON_RC2` nếu QA chưa chạy đúng AAB/code. **Một lần rebuild từ cùng Git SHA cũng có thể khác bytes**, vì dependencies/toolchain/config/signing; cần provenance.

### 16.2. Retest đúng đường sinh lỗi

Nếu RC1 crash khi mở ảnh trên RAM thấp:

- Chạy trên **device class/API/ABI** từng có crash.
- Dùng ảnh synthetic cùng kích thước/format.
- Lặp thao tác theo kịch bản có process recreation.
- Theo dõi memory/trace và crash SDK test report.
- Kiểm ảnh original vẫn tồn tại, không đổi thành cache eviction sai.

Chạy riêng trên flagship rồi không crash không chứng minh fix với RAM thấp.

### 16.3. Negative tests

Một bản fix cần test những gì **không được xảy ra**:

- Không xoá pending original khi HTTP 503.
- Không dùng B token cho A operation.
- Không gửi PII/signed URL trong crash keys.
- Không tạo duplicate server side effects khi lost ACK.
- Không chặn UI thread khi decode ảnh ở background.
- Không bật QA crash trigger trong production build.

**Negative oracle** là thứ dễ bỏ sót nếu chỉ nhìn UI thành công.

### 16.4. Tái lập release environment

Sử dụng đúng signed release-like build, R8 enabled nếu production dùng, correct applicationId, Firebase project/test channel, OS/SDK và backend API mode. Một debug build không minified có thể không tái hiện bug release-only. Nếu không đủ thiết bị hoặc signing, ghi **BLOCKED**, không coi test debug là tương đương production.

### 16.5. So event/stack tương ứng

Khi dùng SDK crash:

1. Xác minh fatal/nonfatal được ghi ở RC2 với tag **versionCode 570011**.
2. Kiểm R8 mapping RC2 deobfuscate đúng.
3. Nếu có native stack, kiểm symbols ABI/build.
4. Tạo test crash **trên internal QA device** có guard và làm sạch metrics test.
5. Kiểm real issue RC1 không tiếp tục xuất hiện trên RC2 cohort theo thời gian quan sát phù hợp.

**Không loại bỏ event cũ RC1 khỏi dashboard để làm RC2 nhìn sạch**; giữ historical trend và đánh dấu fix-version rõ.

### 16.6. Triangulation sau fix

Một lỗi coi là verified khi:

- Test tái hiện trước fix **FAIL** và sau fix **PASS** trên đúng scenario.
- Stack/perf evidence hoặc root-cause assertion phù hợp.
- Không có regression mới về data/security.
- Cohort rollout feedback không chỉ ra vấn đề còn mở nghiêm trọng.
- Artifact/source/version mapping có thể truy vết.

Crash-free percentage tốt lên **là tín hiệu hỗ trợ**, không tự thay tất cả các điều kiện.

### 16.7. Không “phát bản sửa” nếu crash mapping không còn

Một RC2 có R8 mapping thất lạc có thể vẫn chạy đúng, nhưng khó chẩn đoán regression mới. Tùy policy, đây là BLOCKED cho bước mở rộng rollout vì **không thể quan sát fatal issues đầy đủ**. Cần lưu/upload đúng mapping và QA symbolication; không lấy RC1 mapping dùng tạm.

### 16.8. Retest khác với giữ chỗ phiên bản

Build versionCode mới phải là build thật được ký/phân phối qua kênh đúng; không báo tester “đã có RC2” chỉ vì Git branch đã merge. Tester cần versionCode để kiểm About/test artifact. Nếu tester vẫn ở 570010, feedback gửi sau giờ release RC2 **không tự thuộc RC2**.

## 17. Chuẩn bị release decision từ feedback và crash evidence

### 17.1. Release readiness không phải một con số

Trước khi quyết định, lập hồ sơ theo **build cụ thể**:

~~~text
Candidate: FieldInspection Android 2.7.0 (570011)
Source SHA: pinned CI revision
ApplicationId / Play track: independently verified
Signed AAB SHA-256: measured from final artifact
R8 mapping and NDK symbols: verified or documented limits
Feedback period: explicit UTC start/end
Active users / sessions / feature exposures: source-defined
Fatal/ANR/nonfatal issues: open and triaged
P0/P1 findings: none allowed as unresolved mandatory blockers
Offline data + authz regression: documented PASS on same candidate
Privacy consent and data collection: reviewed
Rollout cohort / threshold / incident owner: approved
~~~

Một hồ sơ chỉ có “crash-free users 99%” thiếu release identity, data tests và crash symbols **không phải release-ready**.

### 17.2. Các mức quyết định

| Kết quả | Điều kiện | Việc phải làm |
| --- | --- | --- |
| **NO GO** | Confirmed P0 data loss/cross-tenant leak, fatal blocker, sai signing/identity | Không mở rộng/publish, fix + retest |
| **BLOCKED** | Chưa có mandatory data/SDK symbols/store/device evidence | Thu bằng chứng, không suy PASS |
| **CONDITIONAL GO** | Mandatory gates PASS, rủi ro còn lại được policy/owner phê duyệt và giới hạn exposure | Staged rollout + monitoring |
| **GO** | Đủ coverage/evidence, không còn blockers và approval hợp lệ | Phân phối theo kế hoạch |

**CONDITIONAL GO** không có nghĩa chấp nhận P0 đã xác minh; đó là quyết định đối với rủi ro còn lại **không chạm mandatory gate** và có điều kiện theo dõi/hạn xử lý.

### 17.3. Giai đoạn thử nghiệm có exit criteria

Internal test: smoke trên thiết bị QA, permission denial, force kill, data fixture; bảo đảm crash SDK/mapping chạy. Closed beta: đủ cohort ở OS/OEM/RAM/network quan trọng, thu feedback chủ động và metrics có observation window. Staged production: chỉ sau approval, monitor thực tế theo build, có pause/hotfix owner.

Không đặt một **số tester mời** làm bằng chứng exit: phải xem **active installs, sessions và feature exposures**. Một feature chỉ có 3 người chạy dù mời 240 người **chưa đủ căn cứ** khẳng định ổn định.

### 17.4. Test coverage và risk-based exceptions

Không phải mọi nhóm device đều cần số mẫu bằng nhau, nhưng mọi **critical flow** phải có test trên ít nhất các lớp OS/device có rủi ro đã biết. Nếu không có một OEM mà production population quan trọng sử dụng, ghi risk exception và owner; không che bằng tổng crash rate.

### 17.5. Chất lượng nguồn crash

Đặt các cổng:

- Crash SDK initialization/collection hoạt động theo privacy policy.
- R8 mapping của release variant được giữ và kiểm deobfuscation.
- Native symbols được quản khi app có native components liên quan.
- VersionCode/track/source SHA mapping đúng.
- Không trộn debug/staging crashes vào production release dashboard.
- Vitals và SDK metrics có metadata freshness/definitions.

Nếu mapping bị thiếu, dashboard có thể vẫn có số liệu nhưng **root cause khó xác nhận**; tình trạng cần được báo rõ cho release owner.

### 17.6. Feedback triage trước quyết định

Với mọi P0/P1, có **owner + repro/evidence + fix strategy + retest build**. Với P2/P3 còn mở, có impact/rationale/workaround (nếu an toàn)/review date. Không dùng số ticket đóng làm thước đo duy nhất; một ticket đóng sai hoặc được chuyển `WONT_FIX` không biến lỗi mất dữ liệu thành an toàn.

### 17.7. Staged rollout và điều kiện pause

Release plan có thể định nghĩa cohorts tăng dần theo khả năng của Play và product policy, nhưng **không lấy một tỷ lệ rollout cố định làm chuẩn toàn cầu**. Monitoring theo từng `versionCode`, app startup/crashes/ANRs, upload ACK rate, authz events và phản hồi support.

Khi phát hiện **confirmed data loss, PII leak, cross-account exposure**: pause distribution/feature nếu có thể và kích hoạt incident response; không chờ metric crash vượt threshold. Nếu chỉ thấy sample nhỏ hơn kỳ vọng, giữ rollout hạn chế và điều tra ingestion/coverage.

### 17.8. Dừng rollout không rollback thiết bị đã cài

Pause staged rollout có thể giảm số thiết bị nhận bản mới, **không hạ cấp tự động** app đã cập nhật. Nếu phiên bản mới đã migrate DB, cố cài bản cũ có thể không đọc schema mới. Hướng khắc phục thường là **server-side mitigation/feature flag an toàn hoặc roll-forward hotfix có versionCode mới**; phải QA dữ liệu offline của nhóm đã nâng.

## 18. Kế hoạch QA theo mốc trước, trong và sau beta

### 18.1. Trước khi mời testers

1. Chốt release ID/source SHA/versionCode/applicationId và ký đúng testing track.
2. Smoke tests camera, upload, offline, login, notifications, crash-only QA.
3. Seed old app DB/outbox synthetic, test over-install, process death.
4. Kiểm Crashlytics/Android vitals setup và R8/NDK symbols.
5. Gắn release notes/known issues/test charter/feedback link.
6. Kiểm consent và data collection của app/SDK.
7. Cấu hình triage board, owners và response process.
8. Chỉ mở beta khi không còn **known P0 chưa giải quyết**.

### 18.2. Trong thời gian beta

- Ghi daily build distribution/active cohorts, không chỉ invites.
- Tổng hợp feedback theo source và severity.
- Query crash/ANR events theo versionCode/OS/device.
- Xác nhận ingestion delay và SDK collection coverage.
- Tái hiện top crashes/P0 một cách có kiểm soát.
- Retest old-client/update path khi backend/flags đổi.
- Gửi hướng dẫn tester nếu có build sửa/không nên dùng dữ liệu thật.
- Lưu incident records theo thời điểm, không xóa anomalies khỏi báo cáo.

### 18.3. Khi có bản sửa

Build RC mới có identity/provenance riêng; chạy targeted regression, verify mapping/symbols, phân phối tới **nhóm đã gặp lỗi** cùng device class và thêm nhóm kiểm cross-feature. Khi RC2 chưa có đủ time/exposure, dashboard không thể chứng minh issue hết. Kết quả “repro failed once” cần được ghi đúng là **tái hiện chưa thành công trong N lần**, không “fixed verified”.

### 18.4. Sau khi quyết định publish

Staged rollout theo phê duyệt, theo dõi các metric quan trọng như active users, app crashes, ANRs, login failures, upload retries, DB migration errors, permission denial spikes và support feedback. Có cơ chế **pause**, server-side compatibility/kill switch nếu đã thiết kế, và hotfix/roll-forward. Ghi **store state thực**, không gọi uploaded/processing là published.

### 18.5. Ngày đo so với ngày phát hành

Một bản candidate có thể được testers cài dần, crash reports gửi muộn, backend policy thay đổi sau khi app đã cài. Báo cáo nên ghi:

~~~text
build_uploaded_at
tester_eligible_at
first_install_observed_at
first_session_observed_at
first_fatal_occurred_at
crash_event_ingested_at
backend_deployment_at
last_metric_refresh_at
~~~

Đừng quy mọi lỗi phát sinh sau `build_uploaded_at` cho binary mới; nhiều users vẫn ở build cũ.

### 18.6. QA-only controls và release leak prevention

Các flags dùng để tạo crash/test network fault/test bad response cần bị khóa vào **debug/internal signed builds**, server sandbox hoặc test-only automation. CI kiểm production AAB **không chứa action crash test hoặc endpoint staging**. Không dựa vào một menu ẩn bằng cách gõ nhiều lần để giữ test crash trigger trong binary production nếu risk policy yêu cầu loại bỏ hoàn toàn.

### 18.7. Mỗi fix có một test chống hồi quy

| Lỗi đã tìm | Regression test sau fix |
| --- | --- |
| Image decoder OOM low RAM | Bounded decode synthetic large image trên device class |
| URI mất quyền sau process kill | Process death + durable photo stage |
| WorkManager duplicate retry | HTTP lost ACK + same operation ID/ledger |
| Main-thread DB read ANR | StrictMode/ANR repro + dispatch verification |
| A callback hiện dữ liệu ở B | Account switch + delayed callback |
| R8 mapping không deobfuscate | Controlled QA fatal + correct mapping |
| SDK log lộ token | Redaction/allowlist review + negative log assertion |
| Update xóa pending assets | R1 over-install + count/checksum before ACK |

### 18.8. Tiêu chuẩn đóng beta

Một beta “hoàn tất” phải có:

- Test charter/các flows chủ chốt thực sự được thực thi.
- Status của P0/P1 và xử lý P2/P3.
- Crash/ANR data đủ freshness/denominator.
- Mapping/symbols usable.
- Không còn mandatory privacy/security/data blockers.
- Tester feedback được phản hồi/quy tụ thành issues.
- Signed RC đã được QA và đủ tài liệu để approve.

**Không** dùng `all testers invited` hoặc `no new ticket for 24h` làm tiêu chuẩn duy nhất.

## 19. Hai mươi bốn phản mẫu làm sai lệch quyết định phát hành

### 19.1. Gộp mọi lỗi thành “crash”

**Sai:** ANR, nonfatal, timeout, data loss và fatal có oracle khác nhau. **Sửa:** phân loại event và metric definitions độc lập.

### 19.2. Lấy danh sách tester được mời làm mẫu số crash-free users

**Sai:** người không chạy app không thể nằm trong active-user denominator. **Sửa:** dùng chính tập active users theo kỳ đo/SDK.

### 19.3. Gộp RC1 và RC2 vì cùng versionName

**Sai:** versionCode/bytes/mapping khác; regression bị che. **Sửa:** phân nhóm theo versionCode, release ID, artifact hash.

### 19.4. Cộng Android vitals, Crashlytics và support tickets

**Sai:** các nguồn overlap, unit khác, sẽ double-count. **Sửa:** trình bày riêng, đối chiếu bằng metadata.

### 19.5. Xem nonfatal 503 retry là fatal crash

**Sai:** lỗi được xử lý không làm process crash; event storm. **Sửa:** rate-limited structured metrics và severity theo hậu quả.

### 19.6. Xem 0 fatal event là app không có lỗi

**Sai:** collection missing, startup crash, silent data loss. **Sửa:** vitals + functional/data regression + QA feedback.

### 19.7. Dùng raw tester email/token trong custom crash keys

**Sai:** rủi ro PII/privacy/security. **Sửa:** allowlist enums/counters, correlation ngắn hạn, no secrets.

### 19.8. Xin full logcat và ảnh khách không có lý do

**Sai:** vượt data minimization, có thể chứa credentials/GPS. **Sửa:** fixture synthetic, redaction, scoped evidence.

### 19.9. Sửa code khi crash stack còn obfuscate sai build

**Sai:** mapping RC2 dùng cho RC1 có thể chỉ sai methods. **Sửa:** versionCode/artifact/mapping chính xác.

### 19.10. Bỏ native symbols khi native SDK bị SIGSEGV

**Sai:** không phân tích đúng ABI/library. **Sửa:** giữ/upload NDK symbols đúng .so/build.

### 19.11. Chỉ test trên flagship Wi‑Fi

**Sai:** bỏ qua low RAM, OEM background limits và cellular. **Sửa:** chọn cohort theo rủi ro/market.

### 19.12. Đánh dấu “fix verified” khi PR vừa merge

**Sai:** source không phải signed RC. **Sửa:** QA trên versionCode/artifact sửa, kiểm root-cause test.

### 19.13. Dùng crash rate đẹp để chấp nhận mất ảnh

**Sai:** data integrity là gate bắt buộc độc lập. **Sửa:** 12/12 pending originals trước ACK; nếu mất một, NO GO.

### 19.14. Nuốt exception mà không sửa logic

**Sai:** app ít crash hơn nhưng worker có thể đánh dấu success sai. **Sửa:** giữ invariant, server ACK và tests.

### 19.15. Dùng account B token gửi pending operation A

**Sai:** lỗi owner/authorization và có thể rò dữ liệu. **Sửa:** bind operation owner/session, server authz.

### 19.16. Gọi “0 crash trong một giờ” là đã an toàn

**Sai:** mẫu nhỏ/ingest muộn/offline. **Sửa:** đủ exposure, observation window, tests và uncertainty.

### 19.17. Chỉ nhìn overall rate mà bỏ subgroup

**Sai:** low RAM/OEM/API có thể có regression lớn. **Sửa:** break down theo subgroup/feature exposure.

### 19.18. Xóa dữ liệu regression để “làm sạch” dashboard

**Sai:** che lịch sử, làm sai xu hướng. **Sửa:** giữ RC1 metrics, annotate fix RC2 và state.

### 19.19. Cho QA test crash trigger tồn tại trong production

**Sai:** có thể tạo crash có chủ ý trên người dùng. **Sửa:** loại qua source sets/build controls, verify release AAB.

### 19.20. Hiểu pause rollout là rollback app đã cài

**Sai:** user đã nâng vẫn chạy build lỗi. **Sửa:** mitigation/roll-forward hotfix/incident.

### 19.21. Dùng Play Pre-launch report thay người thử thật

**Sai:** report không bao trùm login/offline/permission/camera scenarios. **Sửa:** bổ sung charter và manual/integration tests.

### 19.22. So crash users với crash sessions rồi tính tăng trưởng

**Sai:** khác unit/mẫu số. **Sửa:** so cùng metric, same source/period/cohort.

### 19.23. Cho feedback đóng mà không có reproducible fix evidence

**Sai:** ticket “cannot reproduce” có thể là race/data loss thật. **Sửa:** giữ NEEDS_EVIDENCE và fault-injection tests.

### 19.24. Coi tất cả issues P2/P3 đều phải sửa trước beta

**Sai:** làm mất tính risk-based release và che P0 quan trọng. **Sửa:** có criteria, owner/exception cho nonmandatory; không bỏ qua mandatory gates.

## 20. Ma trận 64 ca kiểm thử feedback, crash và release

### 20.1. Bản ghi test phải có cả expected và observed

Mỗi test `BETA-01` đến `BETA-64` có:

~~~text
test_id:
release_id:
versionCode:
signed_artifact_sha256:
device / OS API / ABI / network:
fixture and steps:
expected:
observed:
status: PASS | FAIL | BLOCKED | NOT_RUN | N/A
privacy/evidence_reference:
owner / retest_build:
~~~

Một testcase mô tả “expected PASS” **không phải đã PASS**. Kết quả chỉ được xác nhận sau khi thực thi trên đúng build/thiết bị hoặc nguồn dữ liệu có thẩm quyền và lưu evidence đủ kiểm toán.

### 20.2. Nhóm A — phân phối bản thử và nhận feedback

| ID | Fixture/thao tác | Expected và bằng chứng cần có | Loại |
| --- | --- | --- | --- |
| BETA-01 | RC1 upload vào Play closed track | Đúng app identity/versionCode/track; store state ghi thật | Distribution |
| BETA-02 | Tester mời nhưng chưa cài | Không tính vào active-user crash denominator | Cohort |
| BETA-03 | Tester cài nhưng chưa mở app | Không tự coi feature exposed | Cohort |
| BETA-04 | RC1/RC2 cùng versionName khác versionCode | Feedback gắn đúng code/ID | Metadata |
| BETA-05 | Tester gửi form có app build | Version, OS, expected/actual/steps đủ | Feedback |
| BETA-06 | Form thiếu steps và versionCode | NEEDS_INFO, không gán bừa RC2 | Feedback |
| BETA-07 | Feedback app không mở được | Có đường báo lỗi ngoài app | Accessibility |
| BETA-08 | Tester gửi screenshot có PII | Quarantine/redact, giới hạn quyền | Privacy |
| BETA-09 | Hai feedback cùng crash stack | Dedupe group nhưng giữ event evidence | Triage |
| BETA-10 | Hai lỗi cùng screen nhưng stack khác | Không gộp sai root cause | Triage |
| BETA-11 | User nói app “treo” | Phân biệt ANR/jank/crash bằng evidence | Classification |
| BETA-12 | Tester báo dữ liệu mất không có crash | Mở P0 investigation, không dismiss | Data |
| BETA-13 | Feedback thời điểm địa phương | Chuẩn hóa UTC/timezone, giữ occurred/received | Timestamp |
| BETA-14 | Device/OS mix lệch nhóm mục tiêu | Coverage gap được ghi/điều chỉnh | Sampling |
| BETA-15 | Known P2 UX issue còn mở | Owner/rationale/workaround/next review rõ | Governance |
| BETA-16 | P0 nghi mất original file chưa xử lý | NO GO, không mở beta rộng | Release |

### 20.3. Nhóm B — Crashlytics, vitals, symbols và metric definitions

| ID | Fixture/thao tác | Expected và bằng chứng cần có | Loại |
| --- | --- | --- | --- |
| BETA-17 | QA-only fatal trên internal build | Event về đúng app/versionCode sau upload/relaunch | Crash SDK |
| BETA-18 | Trigger crash test trong production artifact | Build gate FAIL; test hook không được ship | Security |
| BETA-19 | Handled exception được `recordException` | Ghi nonfatal, không cộng vào fatal crashes | SDK semantics |
| BETA-20 | Expected HTTP 503 retry lặp nhiều lần | Sampling/rate-limit, không event storm | Telemetry |
| BETA-21 | Crash trước SDK init | Kiểm vitals/logcat, không tự suy zero crash | Coverage |
| BETA-22 | SDK collection không có consent hợp lệ | Không bypass policy; báo coverage hạn chế | Privacy |
| BETA-23 | Fatal RC1 bị R8 obfuscate | Dùng đúng mapping của 570010 | Symbolication |
| BETA-24 | Dùng RC2 mapping cho RC1 stack | Reject mismatch, không diễn giải sai | Provenance |
| BETA-25 | Native crash ở arm64-v8a | Symbols đúng native build/ABI, giới hạn ghi rõ | NDK |
| BETA-26 | Native symbols không sẵn | NEEDS_SYMBOLS, không gán root cause bừa | Diagnostics |
| BETA-27 | App has debug and release SDK configs | Không trộn staging/test metrics vào release | Environment |
| BETA-28 | Play vitals count vs Crashlytics count lệch | Ghi nguồn/định nghĩa/freshness/cohort, không cộng | Analytics |
| BETA-29 | RC1 180 users, 9 affected | Crash-free users **95.00%** theo fixture | Math |
| BETA-30 | RC1 360 sessions, 16 crashed | Crash-free sessions **≈95.56%** | Math |
| BETA-31 | RC2 200 users, 2 affected | Crash-free users **99.00%** | Math |
| BETA-32 | RC2 480 sessions, 3 crashed | Crash-free sessions **99.375%** | Math |

### 20.4. Nhóm C — Android lifecycle, ANR và offline data

| ID | Fixture/thao tác | Expected và bằng chứng cần có | Loại |
| --- | --- | --- | --- |
| BETA-33 | Image decode ảnh lớn low RAM | Không fatal/OOM, bounded memory và output đúng | Media/perf |
| BETA-34 | Kill process khi ảnh vừa staged | Original bền qua relaunch, URI handling đúng | Lifecycle |
| BETA-35 | Photo Picker permission/grant hết hạn | Graceful recovery hoặc durable staging; không mất data | Permissions |
| BETA-36 | User từ chối camera/notification | UX rõ, không crash, không ép quyền thừa | Permissions |
| BETA-37 | Main thread DB/migration workload | Không ANR, có trace/StrictMode regression | ANR |
| BETA-38 | WorkManager retry dưới network unavailable | Không busy-loop, state retryable | Background |
| BETA-39 | Process death khi worker pending | State/operation IDs giữ bền | Background |
| BETA-40 | HTTP 503 trước server commit | Retry stable op ID, ảnh gốc còn | Sync |
| BETA-41 | Server commit nhưng ACK bị mất | Query/retry idempotently, một side effect | Sync |
| BETA-42 | Trước ACK sau app upgrade | Đủ **64 records/12 staged originals** | Integrity |
| BETA-43 | Cleanup chạy trước server ACK | FAIL/NO GO nếu original mất | Integrity |
| BETA-44 | A logout, B login, A callback đến muộn | B UI/cache không hiển thị A data | Privacy |
| BETA-45 | Worker của A chạy khi B login | Không dùng B token cho A operation | Authz |
| BETA-46 | Deep link vào biên bản A dưới user B | Backend DENY, không leak qua UI | Authz |
| BETA-47 | App bị OS delay background work | UX đúng pending state, không claim ACK | Scheduling |
| BETA-48 | R1 Android 2.6.4 dùng backend dual | Old client auth/upload vẫn hỗ trợ theo policy | Compatibility |

### 20.5. Nhóm D — QA gate, hồi quy, giám sát và phát hành

| ID | Fixture/thao tác | Expected và bằng chứng cần có | Loại |
| --- | --- | --- | --- |
| BETA-49 | RC1 issue fix merged vào source | Không đóng verified trước khi RC2 QA | QA lifecycle |
| BETA-50 | RC2 signed artifact hash khác RC1 | Mapping/test evidence gắn riêng | Provenance |
| BETA-51 | Crash-free sessions cải thiện, low RAM exposure ít | Không suy causal fix chỉ từ overall rate | Statistics |
| BETA-52 | 240 invites, 180 actives | Không lấy 240 làm denominator users with crash | Metric |
| BETA-53 | 16 crashed sessions vs 9 crashed users | Không cộng/so sai unit | Metric |
| BETA-54 | Play Pre-launch report PASS | Vẫn chạy manual offline/camera tests | Coverage |
| BETA-55 | Feedback P0 chưa được reproduce | Giữ NEEDS_EVIDENCE, fault-injection | Triage |
| BETA-56 | QA logs chứa access token | Redaction/security gate FAIL | Privacy |
| BETA-57 | R8 mapping upload thất bại | Block/escalate theo mandatory diagnostics policy | Observability |
| BETA-58 | SDK ingest trễ do offline tester | Freshness/unknown coverage được ghi | Observability |
| BETA-59 | RC2 rollout một nhóm nhỏ | Metrics theo versionCode/cohort, monitor | Rollout |
| BETA-60 | P0 data loss phát hiện trong canary | Pause/incident/roll forward, không đợi crash threshold | Incident |
| BETA-61 | Dừng Play rollout | Không giả thiết bị đã cài bị downgrade | Recovery |
| BETA-62 | Store state còn processing | Không báo published/complete | Distribution |
| BETA-63 | Required test không chạy vì thiếu device | BLOCKED/NOT_RUN, không đổi thành PASS | Governance |
| BETA-64 | Release decision cuối RC2 | Đủ crash/feedback/data/security/symbol/owner evidence | Release gate |

### 20.6. Phân biệt PASS, FAIL, BLOCKED, NOT_RUN

| Status | Diễn giải | Có cho qua mandatory gate? |
| --- | --- | --- |
| **PASS** | Đã thực thi, expected=observed trên đúng candidate | Có, trong phạm vi test |
| **FAIL** | Có bằng chứng vi phạm oracle | Không |
| **BLOCKED** | Không có device/portal/symbols/access hoặc điều kiện để kiểm | Không |
| **NOT_RUN** | Chưa chạy | Không |
| **N/A** | Không có bề mặt kỹ thuật liên quan, có rationale | Không tính là PASS |
| **ACCEPTED_RISK** | Risk exception có approval/scope/review date | Không biến P0/mandatory FAIL thành PASS |

**63/64 PASS không đủ nếu BETA-42/BETA-43 về data FAIL.** Một lỗi mất ảnh original có tác động thực, không thể bù bằng tỷ lệ tổng.

### 20.7. Unit tests kiểm số học

Ví dụ Kotlin thuần logic:

~~~kotlin
import kotlin.math.abs
import kotlin.test.Test
import kotlin.test.assertTrue

class CrashRateCalculationTest {
    private fun crashFree(total: Int, affected: Int): Double {
        require(total > 0 && affected in 0..total)
        return 100.0 * (total - affected) / total
    }

    @Test
    fun rc1_users_and_sessions_use_their_own_denominators() {
        assertTrue(abs(crashFree(180, 9) - 95.0) < 1e-9)
        assertTrue(abs(crashFree(360, 16) - 95.5555555556) < 1e-6)
    }

    @Test
    fun rc2_users_and_sessions_are_not_swapped() {
        assertTrue(abs(crashFree(200, 2) - 99.0) < 1e-9)
        assertTrue(abs(crashFree(480, 3) - 99.375) < 1e-9)
    }
}
~~~

Đây là ví dụ **bài toán số học**, không phải implementation của Android vitals hoặc Crashlytics, và chưa chạy trong tác vụ soạn bài. App/CI thật cần test framework/dependencies thích hợp, dữ liệu **cùng định nghĩa/kỳ thu** và xử lý `total=0` bằng trạng thái **undefined/no data**, không tự coi crash rate bằng 0.

### 20.8. Test chuẩn hóa feedback và privacy

Một unit test cho form phải reject payload quá dài, không cho log field chứa bearer token, không tự gửi screenshot khi user chưa cho phép và xác định releaseId/buildCode. Nhưng **regex nhận diện token không bao giờ hoàn hảo**; nên áp allowlist data fields, không thu raw payloads theo mặc định. Privacy QA cần review luồng dữ liệu **end to end**.

### 20.9. Test R8 symbolication

Một QA-only release-like build nên có:

~~~text
1. Source SHA and versionCode recorded.
2. Mapping generated and stored for that exact artifact.
3. Controlled test fatal emitted on a QA device.
4. Crash service ingests event for the correct app/build.
5. Stack deobfuscated to expected QA test location.
6. Mapping from another versionCode is rejected.
7. No QA crash trigger in production artifact.
~~~

Không tự làm `throw RuntimeException` trên người dùng production; không chụp dính token/PII khi lưu evidence.

### 20.10. Test hiệu quả khắc phục

Nếu crash xuất hiện trong image decoder khi mở ảnh lớn trên low RAM, targeted regression cần **same device class/ABI/OS** và điều kiện giống trước. Tạo negative tests cho **data/permission/cancellation** để tránh chuyển fatal thành silent failure. Một RC mới đủ điều kiện khi test trực tiếp nguyên nhân đã PASS và observations không xuất hiện P0/P1 mới theo policy.

## 21. Tình huống nghiệm thu FieldInspection: crash giảm nhưng dữ liệu vẫn mất

### 21.1. Mục tiêu của ca nghiệm thu

Trong **run-beta-feedback-270**, nhóm cần quyết định xem **2.7.0 RC1** hay **2.7.0 RC2** đã đủ điều kiện chuyển từ closed beta sang rollout production có giới hạn. Cả hai có marketing version `2.7.0` nhưng versionCode khác. Phiên bản production trước đó là **2.6.4 (560044)**. Công việc cốt lõi liên quan ảnh gốc staged, upload offline, session ownership và background worker.

**Đây là một case synthetic; không có người dùng, dashboard, upload hay chứng chỉ ký thực tế nào đã được kiểm**. Mọi kết luận chỉ diễn giải **nếu** các số và events giả định là evidence thật trong một hệ thống thích hợp.

### 21.2. Giai đoạn A — RC1 bắt đầu thử nghiệm

| Mốc UTC giả | Hoạt động | Expected |
| --- | --- | --- |
| 15/12/2026 08:00 | Build `570010` được ký, kiểm AAB nội bộ | Package/version/source đúng |
| 08:30 | Closed beta testers nhận hướng dẫn | Không dùng dữ liệu khách |
| 09:00 | 240 tài khoản đã được mời | Không coi 240 là active |
| 09:30 | QA seed fixture 64 biên bản/12 ảnh pending | Offline state bền |
| 10:00 | Một tester mở preview ảnh lớn low RAM | Crash signal nếu có |
| 10:20 | Tester khác relaunch khi network OFFLINE | Không mất staged file |
| 11:00 | Worker thử HTTP 503 rồi retry | Same operation ID |
| 12:00 | A logout/B login trong lúc upload pending | Không cross-account leak |
| 14:00 | Triage feedback và crash data | Ghi observed/source, không suy đoán |

**Mốc giờ chỉ là script**. Android WorkManager không hứa thực thi lúc chính xác 11:00 trên mọi thiết bị. Dùng controlled test backend/scheduler cho phép tái hiện các bước.

### 21.3. Số đo giả của RC1

Các giá trị:

~~~text
invited = 240
active_users = 180
sessions = 360
users_with_crash = 9
crashed_sessions = 16
low_ram_active_users = 30
low_ram_users_with_crash = 7
other_active_users = 150
other_users_with_crash = 2
feature_preview_exposed_users = 80
feature_preview_users_with_crash = 8
~~~

Kết quả:

| Metric tự tính từ fixture | Công thức | Giá trị |
| --- | --- | ---: |
| Crash-free users | 171/180×100% | **95,00%** |
| Crash-free sessions | 344/360×100% | **≈95,56%** |
| Affected active users | 9/180×100% | **5,00%** |
| Crashed sessions | 16/360×100% | **≈4,44%** |
| Low-RAM affected users | 7/30×100% | **≈23,33%** |
| Other affected users | 2/150×100% | **≈1,33%** |
| Preview-exposed affected users | 8/80×100% | **10,00%** |

**Không đặt nhãn Android vitals cho các phép tính này** khi không chứng minh population/metric definitions của Play trùng với fixture. Cũng không kết luận 7 người low RAM là tập con của 8 người preview crash nếu chưa có join hợp lệ từ test evidence.

### 21.4. Ba nguồn cùng báo hai vấn đề

1. **Feedback `FDB-270-007`:** “Mở ảnh lớn thì app thoát”, Android API 34, RAM thấp, build 570010, user synthetic.
2. **Crash event `evt-270-rc1-018`:** fatal issue trong image decoding, release R8 stack còn obfuscated vì mapping thiếu.
3. **Feedback `FDB-270-014`:** “Ảnh chưa upload biến mất sau khi app mở lại”, không có fatal event gắn được.

**Vấn đề 1** cần phân tích decoder/memory/lifecycle và mapping. **Vấn đề 2** cần data lifecycle/ACK ledger tests, không có lý do coi nó đã giải quyết nếu chỉ sửa decoder. Đây là **hai root-cause streams** có thể liên quan nhưng phải kiểm riêng.

### 21.5. Repro RC1 bằng fixture

Trước over-install:

~~~text
version: 2.6.4 (560044)
records: 64
staged original photos: 12
account: INSPECTOR-A
tenant: TENANT-NORTH
outbox OP-270-1: PENDING
network: OFFLINE
~~~

Sau cài RC1 570010 và kill/relaunch, test synthetic ghi:

~~~text
records: 64
staged original photos: 11  <-- FAIL (expected 12)
outbox OP-270-1: still PENDING
server ACK: NOT RECEIVED
crash: NONE during this particular test
~~~

**Kết luận:** RC1 **NO GO** vì mất original trước ACK, bất kể crash rate hoặc số user gặp lỗi. Stack mapping thiếu làm việc điều tra fatal cũng bị chặn. Không cho phát rộng chỉ vì 171/180 users không crash.

### 21.6. Root-cause hypotheses cần kiểm

| Triệu chứng | Giả thuyết | Bằng chứng xác nhận/bác bỏ |
| --- | --- | --- |
| Crash low RAM khi mở preview | Decode full-resolution bitmap gây OOM | Heap/native traces, bounded decoding test |
| Crash sau background | URI/file permission hết hạn | Grant state, staged file, lifecycle logs |
| Mất một original | Cleanup original bị nhầm với evictable thumbnail | File trace, DB outbox/ACK ordering |
| Upload không đến | Background restriction/network constraint | WorkManager state, backend ledger |
| Nonfatal 503 nhiều | API retry dự kiến bị log như exception | Retry policy và sampling |
| B thấy A data | Session-scoped cache/callback lỗi | Authz negative tests, cache ownership |

Không chốt root cause chỉ bằng một dòng stack. **Dùng controlled fixture và invariant** để xác minh, có source SHA và build mapping rõ.

### 21.7. RC2: metrics được cải thiện

Đội sửa image decoder và cấp **RC2 code 570011**. Dữ liệu giả:

| Metric | RC1 | RC2 |
| --- | ---: | ---: |
| Active users | 180 | 200 |
| Sessions | 360 | 480 |
| Users gặp crash | 9 | 2 |
| Sessions gặp crash | 16 | 3 |
| Crash-free users | 95,00% | 99,00% |
| Crash-free sessions | 95,56% | 99,375% |
| R8 mapping | Thiếu ở RC1 | Được tạo/đọc đúng ở RC2 (giả định) |

Chênh lệch **+3,82 điểm phần trăm crash-free sessions** và **+4,00 điểm phần trăm crash-free users** là phép tính đúng, nhưng **không chứng minh đã hết OOM ở low RAM** vì RC2 có một nhóm users khác và exposure khác. Cần retest targeted repro và quan sát đủ thời gian.

### 21.8. RC2 vẫn có thể NO GO

Giả định regression RC2 vẫn ghi **11/12 staged originals** sau over-install từ 2.6.4. Dù R8 mapping đúng và crash-free sessions 99,375%, lỗi data chưa sửa. **Kết luận RC2: NO GO**. Không đổi severity xuống P2 chỉ vì “tỷ lệ ảnh mất dưới 10%”.

### 21.9. RC3 là ứng viên sửa dữ liệu, không phải đã được phát hành

Nếu đội phát triển sửa file lifecycle, tạo RC3 **2.7.0 (570012)**:

- Pre-ACK test phải giữ **64/64 records**, **12/12 originals**, `OP-270-1` và owner.
- HTTP 503 và lost ACK phải retry idempotently.
- A logout/B login không hiển thị A data, backend deny B quyền với A record.
- Decoder crash low RAM targeted repro phải PASS.
- R8/NDK symbol handling gắn đúng RC3.
- Feedback/Android vitals/Crashlytics phải được quan sát đủ theo policy; **chưa có số liệu RC3 thật**.

**Chỉ có thể xem xét CONDITIONAL GO sau khi các bằng chứng thật và approvals tồn tại.** Việc nêu “RC3 đã sửa” trong một ví dụ không tạo ra artifact hoặc chứng minh test đã chạy.

### 21.10. Mười sáu tiêu chí nghiệm thu

| ID | Tiêu chí bắt buộc | Bằng chứng |
| --- | --- | --- |
| FBR-01 | Release/test track/versionCode/identity đúng | Signed AAB, store record, source SHA |
| FBR-02 | Mời, cài, active users và feature exposures được phân biệt | Distribution + telemetry definitions |
| FBR-03 | Tester có test charter và kênh feedback dễ dùng | Test script, feedback access, opt-out |
| FBR-04 | Feedback có versionCode/steps/expected/actual và triage owner | Issue board, sanitized event IDs |
| FBR-05 | Fatal vs ANR vs nonfatal vs silent failure được tách | Data dictionary và triage labels |
| FBR-06 | R8 mapping của đúng release artifact được xác minh | Mapping hash, deobfuscated QA stack |
| FBR-07 | Native symbols có hoặc giới hạn được công bố | ABI/library mapping evidence |
| FBR-08 | Crash/vitals metrics có source/unit/period/cohort/freshness | Dashboard metadata, raw counts |
| FBR-09 | Low-RAM/OS/OEM feature regressions được test | Device matrix + targeted repro |
| FBR-10 | Không còn P0/P1 unresolved theo policy | Incident/issue disposition, owners |
| FBR-11 | 64 records và 12 staged originals được bảo toàn trước ACK | Old-app update fixture and checksums |
| FBR-12 | Retry và account/tenant authorization đúng | Ledger, stable op ID, negative tests |
| FBR-13 | Crash SDK/feedback data privacy được review | Consent, allowlist, retention, RBAC |
| FBR-14 | Fix đã verify trên đúng signed RC | Hash/source/versionCode + regression report |
| FBR-15 | Rollout metrics, stop conditions và incident plan rõ | Release owner, on-call, pause/hotfix |
| FBR-16 | GO/NO GO có approval và evidence refs thật | Decision history, store state |

### 21.11. Bảng quyết định cho ba candidates

| Candidate | Fatal metric | Data/diagnostics | Decision trong fixture |
| --- | --- | --- | --- |
| RC1 (570010) | 95,56% crash-free sessions | **11/12** original, R8 mapping thiếu | **NO GO** |
| RC2 (570011) | 99,375% crash-free sessions | **11/12** original | **NO GO** |
| RC3 (570012) | **Chưa có số đo** | Cần 12/12 + full regression/symbol evidence | **BLOCKED** đến khi verified |

**Không gọi RC3 PASS hoặc published** chỉ vì kế hoạch viết rõ. Một build có thể đạt data/QA gates nhưng vẫn bị store reject, thiếu signing hoặc policy disclosure; những nguồn đó cũng cần kiểm.

### 21.12. Phê duyệt minh họa bằng một bản ghi

~~~yaml
release_id: fieldinspection-2.7.0-rc3
version_name: "2.7.0"
version_code: 570012
source_sha: "NOT_YET_RECORDED"
artifact_sha256: "NOT_YET_MEASURED"
feedback_window: "NOT_YET_OBSERVED"
crash_free_sessions: null
crash_free_users: null
mapping_state: "NOT_YET_VERIFIED"
offline_data_integrity: "NOT_RUN"
test_evidence: "BETA-01..BETA-64 as applicable"
release_gates: "FBR-01..FBR-16"
decision: BLOCKED_EXAMPLE
approved_by: null
~~~

Đây là **hồ sơ thận trọng đúng nghĩa**: khi chưa có artifact/test, giữ UNKNOWN/BLOCKED thay vì bịa số xanh. Các trường null/placeholder phải được lấp bằng **bằng chứng từ hệ thống thật** trước release.

### 21.13. Bài học chính của case

**Phản hồi tester giúp tìm lỗi không crash; crash data giúp điều tra fatal/performance; regression test bảo vệ data invariants; release manifest nối mọi bằng chứng với đúng versionCode.** Mọi nguồn phải được xem cùng nhau. Một bản RC có crash rate thấp chưa chắc đủ điều kiện phát hành nếu ảnh gốc chưa ACK đã bị mất.

## 22. Bài tập độc lập: WarehouseScan Android beta 3.3.0

### 22.1. Đề bài

**WarehouseScan Android** dùng camera quét mã, chụp ảnh kiện hàng, lưu phiếu nhập kho ngoại tuyến và chạy WorkManager upload khi có mạng. Nhóm muốn thử bản **3.3.0** thêm tối ưu ảnh và sửa màn sync. Tester báo app “khựng lại” sau khi nhấn chụp, một số khác báo đếm hàng giảm sau cài cập nhật. Người học đóng vai **Android release QA lead** để:

1. Thiết kế test charter và kênh feedback.
2. Phân biệt fatal crash, ANR, nonfatal và silent business failure.
3. Tính crash-free users/sessions đúng mẫu số.
4. Thiết kế R8/native symbol triage.
5. Đối chiếu old-app offline data.
6. Lập release gate và quyết định **GO/NO GO**.

**Đây là bài độc lập** với FieldInspection; không dùng versionCode 570010/570011, 64 records/12 photos hoặc user `INSPECTOR-A` trong mọi phép tính WarehouseScan.

### 22.2. Bộ dữ liệu synthetic

| Trường | Giá trị | Vai trò |
| --- | --- | --- |
| Run | `run-warehouse-beta-330` | Fixture riêng |
| App ID | `org.example.warehousescan` | Tên minh họa, không app thật |
| Production cũ | `3.2.7 / code 820027` | Baseline |
| RC1 closed beta | `3.3.0 / code 830021` | Candidate đầu |
| RC2 closed beta | `3.3.0 / code 830022` | Candidate sau image fix |
| Tester được mời | **130** | Mời không đồng nghĩa active |
| RC1 active users | **96** | Denominator users |
| RC1 sessions | **240** | Denominator sessions |
| RC1 users có crash | **5** | Affected user count |
| RC1 crashed sessions | **8** | Crashed sessions |
| RC2 active users | **110** | Khác RC1 |
| RC2 sessions | **320** | Khác RC1 |
| RC2 users có crash | **2** | Affected user count |
| RC2 crashed sessions | **3** | Crashed sessions |
| Preview users RC1 | **40** | Feature exposure |
| Preview users RC1 bị crash | **4** | Preview-specific numerator |
| Local DB records | **45 phiếu** | Fixture data |
| Pending original photos | **9** | Bắt buộc bền trước ACK |
| Record | `COUNT-330` revision 2 | Phiếu mẫu |
| Operation ID | `OP-COUNT-330-1` | Stable identity |
| Account/tenant | `AUDITOR-C/DEPOT-WEST` | Owner |
| Other account/tenant | `AUDITOR-D/DEPOT-EAST` | Negative authz |
| Ngày test | **16/12/2026 UTC** | Mốc giả của bài, không là lịch thực |

**Không có phép đo hay build thật** ở bảng này. Một số metrics theo SDK có thể dùng định nghĩa khác; các phép tính tiếp theo là số học của fixture với giả định numerator/denominator cùng kỳ.

### 22.3. Nhiệm vụ A — cấu trúc chương trình thử nghiệm

1. Phân biệt **internal Play test**, **closed testing** và **Pre-launch report**; chọn kênh để chạy phiên bản 830021.
2. Đề xuất 4 nhóm thiết bị/OS/OEM hoặc RAM có nguy cơ làm lộ lỗi camera/worker.
3. Viết test charter cho quét/chụp ảnh → offline → relaunch → online → retry.
4. Tạo form feedback có `versionCode, OS/API, expected/actual, steps, occurred_at`, nhưng **không đòi ảnh/chứng từ thật**.
5. Thiết kế kênh báo lỗi khi app crash ở startup.
6. Nêu cách đối chiếu người được mời, active users, app sessions và preview feature exposures.
7. Liệt kê 3 nhóm lỗi **không crash** vẫn phải thu từ testers.
8. Ghi privacy/consent/retention policy đối với crash SDK và screenshots.

### 22.4. Nhiệm vụ B — tính toán số liệu

Cho RC1/RC2 ở bảng 22.2:

1. Tính **RC1 crash-free users** = (active users − affected users)/active users.
2. Tính **RC1 crash-free sessions** = (total sessions − crashed sessions)/total sessions.
3. Tính hai chỉ số tương ứng cho **RC2**.
4. Tính **RC1 preview-specific affected user rate**.
5. Tính chênh lệch điểm phần trăm RC2−RC1 của crash-free sessions.
6. Giải thích vì sao **5/130** không là tỷ lệ affected active users.
7. Giải thích vì sao 8 crashed sessions không đồng nghĩa 8 users.
8. Nêu ba nguyên nhân khiến tỷ lệ cải thiện **không tự chứng minh image fix**: cohort mix, exposure, ingestion delay hoặc các confounders khác.

### 22.5. Nhiệm vụ C — phân loại 6 feedback giả định

| Mã | Lời báo / event | Phân loại dự kiến cần kiểm |
| --- | --- | --- |
| `WH-F01` | “Mở camera xong app thoát” + fatal trace trong codec | Crash |
| `WH-F02` | “Bấm Sync, màn đơ 15 giây” + ANR trace | ANR |
| `WH-F03` | HTTP 503 được catch, worker retry | Nonfatal/network expected hoặc issue nếu lặp sai |
| `WH-F04` | 1 ảnh gốc pending biến mất trước ACK | P0 data integrity |
| `WH-F05` | User D thấy draft của C sau đổi account | P0 security |
| `WH-F06` | Nút quét khó thấy khi font scale lớn | UX/accessibility |

Với mỗi mã, ghi **severity, owner, evidence đủ để xác nhận, cần crash data hay không và test tái hiện**. Không gộp `WH-F04` vào fatal count vì app không bị kill.

### 22.6. Nhiệm vụ D — data upgrade và idempotent sync

Trước cài 3.3.0 RC:

~~~text
Installed: WarehouseScan 3.2.7 code 820027
Records: 45
Staged pending originals: 9
Record: COUNT-330, revision 2
Operation: OP-COUNT-330-1
Owner: AUDITOR-C / DEPOT-WEST
Network: OFFLINE
Server ACK: NONE
~~~

Thiết kế:

1. Over-install đúng app identity/signing từ R1→RC.
2. Process kill/relaunch khi offline.
3. Chạy camera/Photo Picker permission denied/revoked cases.
4. HTTP 503 rồi retry; tách subtest server commit nhưng ACK lost.
5. Trước canonical ACK, assert **45/45 records, 9/9 original files**.
6. Retry giữ nguyên operation ID/owner/payload semantics.
7. C logout/D login; không đưa C state vào D UI/cache/token.
8. Khi backend xác nhận ACK, cleanup theo retention policy.

Nếu chỉ còn 8/9 originals, **không gọi đó là chấp nhận được vì 88,89% dữ liệu còn**; mandatory gate yêu cầu toàn bộ pending originals còn.

### 22.7. Nhiệm vụ E — symbols và release gate

1. Giải thích vì sao RC1 R8 mapping không dùng cho RC2.
2. Nêu dữ liệu cần gắn với một R8 mapping file: source SHA, versionCode, variant, artifact hash.
3. Với native codec crash arm64, nêu nhu cầu native symbols/ABI.
4. Thiết kế QA-only fatal test và xác nhận SDK ingestion đúng app/build theo quyền collection.
5. Tạo test “không có crash test trigger trong production AAB”.
6. Đề xuất tối thiểu 12 **mandatory release gates** cho signing/identity, data, authz, crash/ANR, privacy, symbols, testing, rollout.
7. Chỉ ra các trường hợp **BLOCKED** do thiếu store/device/symbol/consent evidence.
8. Viết một bản decision memo cho RC1 và RC2, không nhầm số event với số user.

### 22.8. Nhiệm vụ F — ít nhất 20 ca test

Người học phải tạo **20 ca test** từ các nhóm:

- Mời/cài/active/exposure và đúng versionCode.
- Feedback form/PII redaction/dedup.
- Fatal vs ANR/nonfatal.
- R8 mapping và native symbols.
- Camera/low RAM/permission denial.
- WorkManager offline/HTTP 503/lost ACK.
- Data upgrade/owner/tenant.
- Before/after fixes trên đúng signed RC.
- Release gating và canary monitoring.

Mỗi ca có **expected, observed, device/OS/network, artifact, owner và evidence reference**. Nếu chưa chạy, ghi NOT_RUN hoặc BLOCKED, không tự tạo screenshot/log hash.

### 22.9. Tự đối chiếu các phép tính

| Chỉ số | Phép tính fixture | Kết quả |
| --- | --- | ---: |
| RC1 crash-free users | (96−5)/96×100% | **≈94,79%** |
| RC1 crash-free sessions | (240−8)/240×100% | **≈96,67%** |
| RC1 preview affected users | 4/40×100% | **10,00%** |
| RC2 crash-free users | (110−2)/110×100% | **≈98,18%** |
| RC2 crash-free sessions | (320−3)/320×100% | **99,0625%** |
| RC2−RC1 crash-free sessions | 99,0625−96,6667 | **≈2,40 điểm phần trăm** |
| RC1 invite-based 5/130 | 5/130×100% | **≈3,85%**, không là active-user crash rate |
| Giữ staged 8/9 | 8/9×100% | **≈88,89%; FAIL** |
| Expected before ACK | 9/9×100% | **100%; bắt buộc** |

**Số làm tròn không thay quyết định**. Chênh lệch 99,0625−96,666666...=2,395833... điểm phần trăm, làm tròn **2,40**. Không lấy 96.67% và 99.06% rồi so sánh như số tuyệt đối trên toàn dân số: hai nhóm active testers/kỳ đo có thể khác nhau.

### 22.10. Tự đối chiếu release decision

Giả sử RC1:

- Fatal issue ở native image codec chưa có symbols phù hợp.
- Có feedback `WH-F04` mất một pending original khi offline.
- RC1 crash-free sessions ≈96,67%.

**Kết luận RC1: NO GO**. Mất dữ liệu độc lập với fatal rate; thiếu symbols cản chẩn đoán.

RC2:

- Tỷ lệ crash-free sessions tăng đến 99,0625%.
- Native symbols được kiểm đúng build (giả định).
- Nhưng after-update test vẫn còn **8/9 pending originals**.

**Kết luận RC2: NO GO**. Sửa crash không thay release gate dữ liệu. Nếu một **RC3 code 830023** được thiết kế để sửa file lifecycle, nó chỉ được xem xét tiếp sau khi **9/9 data PASS, authz PASS, đúng signed artifact/symbols, đủ tester exposure/feedback và approvals**. Không được viết “RC3 production ready” khi chưa có evidence.

### 22.11. Những gì cần nộp

- **Test charter** theo OS/ABI/memory/network, có phân nhóm người thử.
- **Feedback schema** và privacy handling.
- **Issue board** phân loại `WH-F01..WH-F06` theo fatal/ANR/nonfatal/data/UX.
- **Metric sheet** với các phép tính và chú thích denominator.
- **Data regression tests** cho 45/9/operation/owner.
- **Symbols/provenance plan** cho 830021/830022/830023.
- **Release decision memo** có các gates, status/evidence và owner.

### 22.12. Câu hỏi tự kiểm tra

1. Một tester được mời khác tester active ở điều gì?
2. Sessions có thể nhiều hơn unique users vì sao?
3. Nonfatal exception có phải fatal crash không?
4. ANR có nhất thiết tạo Java exception không?
5. Vì sao Pre-launch report PASS chưa đủ cho upload offline?
6. Khi nào Crashlytics và Android vitals có thể khác số event?
7. RC1/RC2 cùng versionName, vì sao cần versionCode?
8. Vì sao R8 mapping của RC1 không dùng cho RC2?
9. Native symbols cần gắn với ABI/build nào?
10. Một group crash có phải một crash event không?
11. Vì sao 0 fatal không phủ định mất data?
12. Low RAM group bị crash nhiều hơn, có tự kết luận OOM không?
13. Vì sao crash-free sessions và users khác tỷ lệ?
14. 5/130 có phải affected active-user rate không?
15. Nếu 8/9 ảnh còn trước ACK, kết luận đúng là gì?
16. Nếu QA không tái hiện race một lần, có được đóng P0 không?
17. Ghi token trong Crashlytics custom key gây rủi ro gì?
18. Khi nào cần dùng correlation ID thay raw account ID?
19. Vì sao background worker không hứa giờ upload cố định?
20. Khi A logout/D login, ownership của outbox cần giữ thế nào?
21. Sau khi pause Play rollout, những máy đã cài bản lỗi sẽ ra sao?
22. Vì sao fix đã merge chưa chứng minh RC mới có fix?
23. RC2 crash-free 99.0625% có đủ quyết định GO không?
24. Điều kiện nào để RC3 được phê duyệt bằng evidence thật?

## 23. Runbook chẩn đoán và phản ứng với phản hồi/crash từ bản thử

### 23.1. Bắt đầu từ bản build và mức độ ảnh hưởng

Đối với một phản hồi mới:

1. Ghi **releaseId, versionCode, source/track nếu biết**; không chỉ versionName.
2. Ghi **observed behavior** và kênh nhận.
3. Hỏi có **mất dữ liệu, lộ quyền, lỗi đăng nhập/upload/payment** hay không.
4. Chọn **severity** dựa vào hậu quả, không chỉ count.
5. Ghi **thời điểm xảy ra UTC** và ingestion/feedback time khác nhau nếu có.
6. Link safe evidence IDs và giữ privacy boundary.
7. Chỉ sau đó mới chọn nguồn crash/vitals/trace cần đọc.

Một issue chưa biết build không nên bị gắn mặc định cho RC mới nhất. Hãy yêu cầu tester kiểm About hoặc package metadata an toàn.

### 23.2. Runbook A — tester báo crash nhưng Crashlytics trống

| Câu hỏi | Hướng kiểm |
| --- | --- |
| Tester thật sự dùng build nào? | versionCode/release ID/track |
| SDK có được init và collection được phép không? | Config/consent/startup |
| App có mạng sau relaunch không? | Offline report delivery |
| Crash xảy ra trước SDK init không? | Play vitals, logcat QA, startup |
| Có phải ANR/process kill chứ không là fatal? | ANR/perf/OS traces |
| App staging/production dùng khác Firebase project? | applicationId/project mapping |
| Có lỗi native không? | NDK symbols/library traces |
| Dashboard lọc sai thời gian/cohort không? | UTC/freshness/filters |

**Không** ép bật data collection trái policy. Nếu crash data còn thiếu, ghi `NEEDS_EVIDENCE`, tái hiện trên thiết bị QA và bổ sung nguồn Play vitals/Pre-launch reports khi phù hợp.

### 23.3. Runbook B — Android vitals và Crashlytics có số khác nhau

1. Đọc **metric definitions** từ provider hiện tại: users, sessions, crash events hay user-perceived ANR?
2. Căn **kỳ quan sát** UTC/local và ngày event ingestion.
3. Tách **Play distribution** khỏi Firebase App Distribution/debug/staging.
4. So versionCode, package ID, track và OS/device filters.
5. Kiểm consent/SDK init và startup crash missingness.
6. Ghi numerator/denominator **của từng nguồn** và giải thích giới hạn.
7. Không cộng hai sources thành một tổng.

Một bảng đối chiếu đúng nên có:

~~~text
source=Play Android vitals
metric=user-perceived crash rate (definition from provider)
period=provider-defined window
population=eligible Play users/devices
build=570011
value=actual queried value, not this lesson's synthetic figures

source=Crashlytics
metric=crash-free sessions
period=SDK-configured comparison window
population=SDK-observed sessions under collection policy
build=570011
value=actual queried value
~~~

Nếu không có quyền xem provider console, báo **BLOCKED** ở gate bắt buộc; không bịa số từ vài support tickets.

### 23.4. Runbook C — stack trace bị obfuscate

1. Lấy versionCode/variant/source SHA/artifact hash của event.
2. Xác định R8 minification có bật trên build đó không.
3. Lấy **mapping file đúng build** từ CI artifact storage được cấp quyền.
4. Kiểm mapping hash/release manifest, upload vào dịch vụ cần dùng theo provider docs.
5. Xác minh stack deobfuscate thành classes/methods hợp lý.
6. Nếu mapping mất, ghi **NEEDS_SYMBOLS**; điều tra khi còn QA repro logs, không dùng mapping khác.
7. Sửa CI để tự giữ/upload mapping cho các release variants.

**Không** tạo mapping mới bằng cách rebuild cùng commit rồi giả nó giống file cũ; minification/obfuscation có thể khác do config/toolchain/build inputs.

### 23.5. Runbook D — native crash không có hàm nguồn

Native stack kiểu `libimage.so + 0x1a2b3c` cần:

- ABI (arm64-v8a/others), library build ID/symbols.
- Native library artifact tương ứng đúng build.
- NDK symbols mức cần thiết được lưu hoặc provider upload đúng.
- Chạy repro trên thiết bị thực với memory/ABI tương tự.
- Kiểm third-party SDK native symbols có sẵn hay không.

Không kết luận “lỗi hệ điều hành Android” chỉ vì trace chỉ thấy libc/framework; app có thể gửi con trỏ sai đến native library. Nếu không đủ symbol data, giữ status `NEEDS_SYMBOLS` và tiếp tục containment theo severity.

### 23.6. Runbook E — tester báo treo UI nhưng không có fatal

1. Hỏi có system ANR dialog, UI freeze, lag hay login spinner lâu.
2. Xem Android vitals ANR reports/traces theo versionCode.
3. Tái hiện trên QA device: same OS/RAM, workload và network.
4. Dùng StrictMode/Profiler/Perfetto phù hợp để tìm main-thread I/O/lock/binder/GC.
5. Phân biệt OS-delayed background work với main-thread blocking.
6. Sửa root cause (asynchronous I/O, bounded work, cancellation, lock ordering).
7. Test không tạo race/data loss sau khi chuyển work sang background.
8. Monitor ANR và slow frames riêng, không cộng vào fatal crash count.

Nếu ANR ảnh hưởng nút lưu biên bản, có thể là P1/P0 data integrity tùy hậu quả; đừng hạ mức chỉ vì không có exception.

### 23.7. Runbook F — feedback mất ảnh hoặc draft ngoại tuyến

**Tình huống nghiêm trọng:** tester có original pending, update app hoặc process kill, file biến mất **trước ACK**.

~~~text
1. Pause widening beta/production rollout under P0 policy.
2. Preserve authorized synthetic fixture and sanitized incident evidence.
3. Check before/after counts and content checksums.
4. Check outbox state, stable operationId, owner and session revision.
5. Check actual server ledger/ACK, not only client success callback.
6. Locate file cleanup, migration, cache eviction, URI grant lifecycle.
7. Repair so staged original remains until canonical ACK/retention policy.
8. Test offline->online, 503, lost ACK, process relaunch and account switch.
9. Create new signed RC and retest 100% pending originals.
10. Monitor affected installed build cohort and communicate safely.
~~~

Không sửa bằng “clear app data”, “reinstall” hoặc “delete cache” trên thiết bị chứa user-owned pending files. Trước hết bảo vệ dữ liệu và có recovery policy; nếu production users đã ảnh hưởng, kích hoạt incident process phù hợp.

### 23.8. Runbook G — feedback rò dữ liệu giữa account/tenant

Khi B thấy A data hoặc worker A dùng B token:

- **Dừng rollout và kích hoạt security incident path** theo policy.
- Phân tích local cache partitioning, account/session revision và stale callbacks.
- Kiểm backend object/tenant authorization **bằng negative API tests**, không chỉ UI.
- Thu logs đã redact, không chia sẻ raw records.
- Xác định có dữ liệu nào đã được gửi/nhận sai scope; containment/rotate credentials nếu cần.
- Viết regression test A→B với delayed callback, process death và worker pending.
- Phê duyệt bởi security/data owners trước khi phát hành.

Sửa một crash bằng `try/catch` không giải quyết security breach.

### 23.9. Runbook H — một nhóm thiết bị bị crash nặng

Nếu low-RAM/OEM cohort có nhiều crashes:

1. So affected group theo **active/exposed users**, không chỉ raw events.
2. Kiểm versionCode/OS/ABI/native SDK/memory class.
3. So với baseline cùng subgroup và feature exposure.
4. Tái hiện với cùng file synthetic size, network/lifecycle.
5. Tách OOM, invalid URI permission, native SIGSEGV và ANR.
6. Fix + regression trên nhóm devices đó.
7. Khi cần, **pause rollout** và chặn cohort/feature có điều kiện nếu store/product policy hỗ trợ.
8. Không tuyên bố fixed từ tổng metric nếu subgroup vẫn regress.

Số người bị ảnh hưởng ít không nhất thiết làm severity thấp: nhóm thiết bị đó có thể là thiết bị chính của nhân viên hiện trường.

### 23.10. Runbook I — crash event storm từ nonfatal logging

Nếu SDK có hàng nghìn events `HTTP_503`:

- Xác định exception được handle/retry hay thực sự phá feature.
- Tắt hoặc sampling **logging của lỗi dự kiến**, không tắt giám sát data integrity.
- Thêm structured retry counters/safe error codes theo policy.
- Kiểm SDK quotas và privacy impact.
- Giữ evidence một số sự kiện đại diện và audit change.
- Recheck crash issue board có bị noise che P0/P1 không.

Không “sửa” bằng bỏ log toàn bộ exception hoặc bỏ retry. Nếu 503 làm mất dữ liệu, phải sửa state machine và backend idempotency.

### 23.11. Runbook J — hotfix sau khi đã mở staged rollout

Khi production build 570011 có lỗi:

1. Ghi exact installed versionCode/cohort, Play rollout state và last ingestion.
2. Nếu P0, **pause rollout ngay** theo quyền/điều kiện thực tế.
3. Kích hoạt backend feature kill switch chỉ khi an toàn và đã thiết kế.
4. Không giả pause gỡ app khỏi thiết bị đã cập nhật.
5. Triển khai hotfix **versionCode mới**, signed artifact, R8 mapping và QA đúng build.
6. Kiểm DB/worker compatibility từ cả 560044 và 570011.
7. Theo dõi crash/ANR/data metrics sau hotfix bằng build/cohort.
8. Chỉ tăng rollout khi release/security owners duyệt và evidence đủ.

Nếu schema đã migrate, binary downgrade có thể không đọc store cũ; ưu tiên **roll-forward repair** thay vì phát phiên bản thấp hơn mà không có migration.

### 23.12. Runbook K — feedback “không tái hiện” kéo dài

Với race rare:

- Ghi rõ số lần tái hiện thất bại, thiết bị và điều kiện.
- Thu timeline có mã correlation, không thu thông tin nhạy cảm.
- Inject network timeout/503/lost ACK, process death/background delay bằng QA hooks.
- Thử API/OEM/device class nghi ngờ.
- Kiểm concurrency/ownership invariants bằng unit/integration tests.
- Nếu lỗi P0 có evidence đáng tin, giữ **OPEN/NEEDS_EVIDENCE** và chặn theo risk policy, không đóng vì “tôi thử ba lần không thấy”.

Khi không đủ chứng cứ do tester không thể chia sẻ logs, dùng test harness synthetic để giảm rủi ro; không ép disclosure quá phạm vi consent.

### 23.13. Mẫu ticket tổng hợp điều tra

~~~yaml
incident_id: AND-BETA-INC-EXAMPLE
release_id: fieldinspection-2.7.0-rc2
version_code: 570011
source_sha: "MUST_BE_MEASURED"
artifact_sha256: "MUST_BE_MEASURED"
event_source: "tester-feedback-or-crash-tool"
metric_definition: "explicit-fatal-or-anr-or-business-failure"
event_occurred_at: "UTC_FROM_EVIDENCE"
ingestion_at: "UNKNOWN_IF_NOT_OBSERVED"
android_api_and_device_class: "FROM_TEST_DEVICE"
privacy_review: "REQUIRED"
severity: "P0_OR_P1_WHEN_CONFIRMED"
data_integrity_impact: "CHECK_PENDING_ORIGINALS"
root_cause_state: "NOT_VERIFIED"
fix_candidate: "NOT_YET_BUILT"
retest_evidence: "NONE"
decision: "BLOCKED_EXAMPLE"
owner: "QA_AND_ANDROID_TEAM"
~~~

Các trường là placeholder minh họa; **không tạo incident giả thành log thật**. Khi triển khai, lấy evidence từ CI/store/crash services/QA được phép, đảm bảo quyền truy cập và xóa/retention theo policy.

### 23.14. Nguyên tắc khép sự cố

Issue chỉ nên đóng sau khi:

- Root cause có bằng chứng hoặc có mitigation/acceptance rationale được phê duyệt.
- Fix nằm trong **đúng signed candidate**.
- Targeted repro và negative regression tests PASS.
- Privacy/data/authorization không regress.
- Observability đủ để phát hiện tái phát.
- Tester/release owner biết build sửa và điều kiện theo dõi.

Một dấu `FIXED` trên ticket không có versionCode, artifact hash hoặc test evidence **chưa đủ làm release gate**.

## 24. Checklist triển khai, tài liệu tham khảo và kết luận

### 24.1. Trước khi đưa bản Android vào thử nghiệm

- [ ] Có **mục tiêu beta** và test charter rõ: ảnh, offline, background sync, account switch, permissions, login, notification.
- [ ] Có release ID, app identity, source commit và **versionCode** riêng cho candidate.
- [ ] Signed AAB/APK cuối cùng được xác minh, hash và gắn với QA report.
- [ ] Internal/closed/open testing track được chọn theo đối tượng/rủi ro và điều kiện Play hiện hành.
- [ ] Không dùng tài khoản/ảnh/drafts khách hàng thật cho fault-injection tests.
- [ ] Testers được hướng dẫn cách tham gia, báo lỗi, rời chương trình và hỗ trợ khi app không mở.
- [ ] Đã có **phiếu feedback chuẩn**: steps, expected/actual, versionCode, OS/device, time/network/lifecycle.
- [ ] Feedback channel ngoài app tồn tại cho lỗi startup fatal.
- [ ] Device cohort có lowest supported OS, low RAM, OEM/ABI, Wi‑Fi/cellular/offline, locale/accessibility.
- [ ] Có phân biệt **invites, installs, active users, sessions và feature exposures**.
- [ ] CI bảo đảm debug/staging crash test hook không lọt vào production candidate.
- [ ] App Beta có privacy disclosure/consent và SDK data collection được review.
- [ ] Không còn P0 known unresolved trước khi mở rộng thử nghiệm.
- [ ] Tình trạng store upload/processing/eligible được quan sát thực, không tự suy.

### 24.2. Thu phản hồi và triage

- [ ] Mỗi feedback có ID, nguồn, received time và build/versionCode được xác minh khi có thể.
- [ ] Tester được khuyến khích dùng **dữ liệu synthetic** và không gửi token/ảnh gốc thật.
- [ ] Ảnh/log attachments có privacy review, redaction, RBAC và retention.
- [ ] Các reports trùng được gom theo symptom/stack/build, không gộp mất P0 khác loại.
- [ ] Crash/ANR/nonfatal/functional/data/security/UX có nhãn và owner riêng.
- [ ] Severity xét hậu quả/tác động, không chỉ số tickets hoặc raw events.
- [ ] Tình trạng tái hiện có đủ device/OS/network/lifecycle/context.
- [ ] Một bug race khó tái hiện không bị đóng tự động chỉ vì chưa xuất hiện lần thứ hai.
- [ ] P0/P1 có escalation, fix plan và retest owner theo chính sách.
- [ ] P2/P3 còn mở có rationale/workaround nếu an toàn, review date và release note phù hợp.
- [ ] Feedback được phản hồi để tester biết build sửa nào cần cài.
- [ ] Không lấy thông tin account/tenant thật làm public issue key.
- [ ] Status `FIXED_IN_CODE` khác `VERIFIED_ON_SIGNED_BUILD`.
- [ ] Có correlation/timestamp đủ để liên kết SDK events với feedback **khi privacy cho phép**.

### 24.3. Crashlytics, Android vitals và crash symbols

- [ ] Crash reporting SDK được cấu hình cho đúng Android applicationId/Firebase project/variant.
- [ ] Collection có privacy/legal/product policy phù hợp; không bypass opt-out.
- [ ] Custom keys/breadcrumbs chỉ chứa **allowlisted low-risk values**.
- [ ] Không ghi token, OTP, email, full URL query, request body hoặc ảnh/EXIF.
- [ ] Nonfatal event logging có sampling/rate limit, không gửi 503 retry thành event storm.
- [ ] QA-only controlled fatal test ghi vào đúng build/report, không ship QA trigger.
- [ ] Crash từ startup trước SDK init được xem xét qua nguồn bổ sung khi cần.
- [ ] Fatal events, affected users, crashed sessions và issue groups không bị đồng nhất.
- [ ] Android vitals crash/ANR metric definitions được ghi **đúng tên từ provider**.
- [ ] Vitals và SDK scopes/denominators/periods/freshness được trình bày tách biệt.
- [ ] Dữ liệu Play distribution không bị cộng với Firebase-only/test builds.
- [ ] R8 mapping release được tạo/lưu/upload theo **đúng versionCode, source, variant, artifact**.
- [ ] Không dùng mapping RC2 deobfuscate stack RC1.
- [ ] NDK symbols/ABI/native library build ID được giữ khi có native crash risk.
- [ ] Stack trace từ app obfuscated có thể đọc được hoặc thiếu symbols được ghi BLOCKED/NEEDS_SYMBOLS.
- [ ] Crash metrics được phân nhóm API/OEM/RAM/ABI và feature exposures khi đủ dữ liệu.
- [ ] Đã kiểm tỷ lệ theo users/sessions với **mẫu số đúng**, không lấy invited testers.
- [ ] Đã xem tác động sample size, selection bias và ingestion delay.

### 24.4. ANR/performance và Android lifecycle

- [ ] Tester “app treo” được phân biệt ANR, slow frame, UI spinner và fatal.
- [ ] Có ANR traces/Profiler/Perfetto/StrictMode evidence trong scope QA khi cần.
- [ ] Main-thread network/disk/DB operations hoặc locks được xử lý có kiểm thử.
- [ ] Image decode/compression có bounded memory, không xóa staged original để giảm RAM.
- [ ] Photo Picker/URI grant/permission denial/revoke paths được test.
- [ ] Foreground/background/cold start/process kill/relaunch được kiểm.
- [ ] WorkManager retry/constraints/Doze được hiểu đúng, không hứa tác vụ chạy đúng giây.
- [ ] Notification/deep link cold start giữ auth/session/tenant scope.
- [ ] Rotation/multi-window/font scale/locale quan trọng đã được QA.
- [ ] Native codec crash có traces/symbols và targeted device tests.
- [ ] Sau khi chuyển work sang background, không tạo race callback/account leak mới.

### 24.5. Dữ liệu offline và quyền người dùng

- [ ] Đã seed **old app DB/outbox fixture** trước khi nâng, không chỉ fresh install.
- [ ] Record count, staged original count, file checksums và owner trước/sau được so.
- [ ] Không delete pending original trước canonical server ACK.
- [ ] HTTP 503, timeout, lost ACK có stable operation ID và backend idempotency ledger tests.
- [ ] Process death/relaunch giữ outbox state và không duplicate effect.
- [ ] A logout/B login không hiển thị A data trong B UI/cache.
- [ ] B token không được dùng gửi A pending operation.
- [ ] Backend object/tenant authorization được test độc lập app build header.
- [ ] Old mobile client vẫn được backend dual hỗ trợ theo compatibility policy.
- [ ] Permissions/OS updates không làm app mất file gốc ngoài kế hoạch.
- [ ] Forced update/roll-forward không xóa dữ liệu người dùng chưa đồng bộ.
- [ ] Mất **một** file pending hay có cross-tenant leak đều là **NO GO/incident** dù crash-free rate cao.

### 24.6. Khi phát hành RC sửa lỗi

- [ ] Fix đã merge vào đúng release branch/source SHA.
- [ ] VersionCode mới, signed AAB và artifact hash mới được ghi.
- [ ] Mapping/NDK symbols tương ứng candidate mới đã kiểm.
- [ ] Targeted regression chạy trên nhóm devices đã gặp lỗi.
- [ ] Đã kiểm negative assertions về original files, owner/session và privacy.
- [ ] Không tái sử dụng kết quả QA của RC1 cho RC2 khi binary/config thay.
- [ ] Tester được hướng dẫn cách xác nhận versionCode đã cài.
- [ ] Có quan sát đủ theo kỳ/cohort/feature exposure, không chỉ snapshot ngay sau upload.
- [ ] P0/P1 ticket được verified bằng test/hậu quả đã giải quyết, không chỉ “cannot reproduce”.
- [ ] Nếu required data symbols/store access thiếu, trạng thái **BLOCKED** được báo.
- [ ] Các rủi ro P2/P3 được quyết định có owner/scope/review date.

### 24.7. Release gate và monitoring production

- [ ] `BETA-01..BETA-64` có status/evidence theo scope, không giả mọi test là PASS.
- [ ] `FBR-01..FBR-16` có owner, artifact link và approval.
- [ ] Source SHA, versionCode, signing và hash khớp chính bản store/track được chọn.
- [ ] Crash SDK/Android vitals metrics có source/unit/period/cohort/freshness.
- [ ] Data/authorization/signing/privacy mandatory gates đều đạt.
- [ ] Có staged rollout scope và ngưỡng pause từ product SLO/incident policy, không lấy ngưỡng ví dụ làm luật.
- [ ] Có người trực support/on-call để nhận feedback mới theo versionCode.
- [ ] Có playbook backend mitigation/roll-forward, không dựa vào giả định downgrade máy đã cài.
- [ ] Store processing/review/publishing state được theo dõi, không gọi upload success là published.
- [ ] Theo dõi crash/ANR/ACK/auth errors theo device/build trong suốt rollout.
- [ ] Khi phát hiện P0, có quyền pause/escalate và bảo vệ data evidence.
- [ ] Không xóa crash history RC cũ để làm dashboard bản mới trông đẹp hơn.
- [ ] Chỉ mở rộng rollout khi **điều kiện evidence và approval thực** đã đạt.

### 24.8. Bảng quyết định nhanh

| Triệu chứng/câu hỏi | Việc làm đầu tiên |
| --- | --- |
| Tester nói “crash” nhưng SDK trống | Kiểm build/consent/init/offline/ANR và Play vitals |
| Crashlytics vs Android vitals lệch | So source/population/metric definitions/time |
| Fatal stack chỉ hiện `a.b.c` | Tìm R8 mapping đúng versionCode/artifact |
| Crash `libimage.so + offset` | Tìm native symbols đúng ABI/build |
| Crash tăng trên RAM thấp | Segment theo feature/device, targeted memory repro |
| Tester báo “app đơ” | Kiểm ANR traces, main thread, I/O/locks |
| Không có crash nhưng mất ảnh | **P0 data integrity**, kiểm original/outbox/ACK |
| UI B thấy biên bản A | **Security stop-ship**, kiểm session/backend authz |
| HTTP 503 nonfatal hàng nghìn lần | Rate-limit telemetry, kiểm retry/ACK policy |
| RC2 crash-free đẹp hơn RC1 | Kiểm mix/coverage, symbols và regression data |
| Tester được mời chưa chạy | Không dùng làm active denominator |
| Test trên debug PASS, release minified FAIL | Test signed release-like, mapping/variant |
| Store upload xong chưa có report | Kiểm processing/ingestion, không suy published |
| Rollout đã dừng nhưng users vẫn lỗi | Máy đã cài vẫn chạy, cần mitigation/hotfix |
| P0 khó tái hiện | Giữ open/needs evidence, fault injection, pause theo risk |

### 24.9. Hồ sơ release feedback/crash tối thiểu

~~~text
release_id:
app_applicationId:
versionName / versionCode:
source_commit_sha:
signed_artifact_sha256:
Play testing track and actual store state:
Android OS/device/ABI coverage:
QA charter and number of tests executed:
invited / installed / active users / sessions / feature exposures:
fatal / ANR / nonfatal metric definitions and values:
Android vitals source and data freshness:
Crashlytics source and data freshness:
R8 mapping / native symbols evidence:
open P0/P1 and P2/P3 dispositions:
offline records/staged originals/ACK regression:
account/tenant/authz negative tests:
privacy consent/redaction/retention checks:
BETA-01..BETA-64 evidence references:
FBR-01..FBR-16 statuses:
GO / CONDITIONAL GO / NO GO / BLOCKED:
release manager and risk/security approvers:
rollout scope, pause trigger and hotfix plan:
~~~

**Không điền thông số synthetic vào dossier thật.** Nếu chưa có artifact hash, Play records, actual crash values hoặc test evidence, ghi rõ `NOT_RUN/UNKNOWN/BLOCKED`; không biến placeholder thành kết quả đã kiểm.

### 24.10. Tài liệu tham khảo chính thức

Các tài liệu sau là điểm tra cứu cần đối chiếu theo **SDK, Android API level, Google Play Console và Crashlytics configuration thực tế**. Nội dung về kênh/metrics/chính sách có thể thay đổi; bài này **không thực hiện web lookup hoặc xác minh dashboard tại thời điểm soạn**.

- [Android Developers — Test your app](https://developer.android.com/studio/test)
- [Android Developers — Publish your app](https://developer.android.com/studio/publish)
- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning)
- [Android Developers — Android App Bundles](https://developer.android.com/guide/app-bundle)
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals)
- [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/vitals/anr)
- [Android Developers — Diagnose crashes](https://developer.android.com/topic/performance/vitals/crash)
- [Android Developers — Android Studio Profiler](https://developer.android.com/studio/profile)
- [Android Developers — StrictMode](https://developer.android.com/reference/android/os/StrictMode)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker)
- [Android Developers — Manage app permissions](https://developer.android.com/training/permissions/requesting)
- [Google Play Console Help — Test apps and gather feedback](https://support.google.com/googleplay/android-developer/)
- [Google Play Console Help — Pre-launch reports](https://support.google.com/googleplay/android-developer/)
- [Firebase — Crashlytics for Android](https://firebase.google.com/docs/crashlytics/get-started?platform=android)
- [Firebase — Customize Crashlytics crash reports](https://firebase.google.com/docs/crashlytics/customize-crash-reports?platform=android)
- [Firebase — Get readable crash reports on Android](https://firebase.google.com/docs/crashlytics/get-deobfuscated-reports?platform=android)
- [Firebase — Crashlytics for Android NDK](https://firebase.google.com/docs/crashlytics/ndk-reports?platform=android)
- [Firebase — App Distribution](https://firebase.google.com/docs/app-distribution)
- [Firebase — Privacy and Security](https://firebase.google.com/support/privacy)
- [Google Play Developer Publishing API](https://developers.google.com/android-publisher)

**Lưu ý về thuật ngữ:** Android vitals, Google Play testing tracks, Pre-launch report và Crashlytics có thể thay giao diện/định nghĩa metrics, SDK behavior và eligibility rules; cần xem **nguồn chính thức tại thời điểm phát hành thật**, không coi một tỷ lệ/threshold minh họa trong bài là quy định hiện hành. Một đường dẫn có thể được chuyển hướng hoặc thay tên theo sản phẩm.

### 24.11. Tóm tắt quy trình

~~~text
Plan testing charter and device/OS risk cohorts
  -> distribute correct signed Android candidate
  -> verify crash/ANR collection and symbols
  -> collect structured feedback and privacy-safe context
  -> normalize/dedupe/triage by build and severity
  -> inspect Play vitals + Crashlytics + device evidence
  -> reproduce fatal/ANR/data issues on safe fixtures
  -> fix root causes and build new signed RC
  -> retest targeted + old-data/authorization regressions
  -> apply mandatory release gates with real evidence
  -> staged rollout/monitor/pause/roll-forward as needed
~~~

### 24.12. Kết luận

**Ghi nhớ:** Thu phản hồi bản thử Android không chỉ là mở Google Play testing track, còn kiểm tra crash không chỉ là xem một con số “crash-free” trên dashboard. Hãy thiết kế **test charter và device cohort đúng rủi ro**, nhận feedback có **versionCode, steps, expected/actual và timestamp**, phân biệt **fatal crash, ANR, nonfatal, UX và silent data failures**, rồi kết hợp Android vitals, Crashlytics, Pre-launch report và QA evidence mà **không cộng nhầm mẫu số**. Khi ứng dụng dùng R8/native code, phải giữ **mapping/symbols đúng signed artifact**; thu custom keys/breadcrumbs đủ điều tra nhưng **không lộ dữ liệu người dùng**. Mọi fix phải được kiểm trên **RC mới đúng build**, bao gồm test offline original files, operation IDs, backend ACK và account/tenant authorization. Một bản có **crash-free sessions cao nhưng mất ảnh pending trước ACK vẫn là NO GO**. Chỉ quyết định GO khi các gate bắt buộc, bằng chứng kiểm thử, privacy và kế hoạch rollout/ứng phó đều thực sự sẵn sàng: **chất lượng phát hành là sự kết hợp giữa trải nghiệm người thử, tính chính xác của dữ liệu crash và an toàn dữ liệu người dùng**.
