# Phân biệt kênh debug, nội bộ, beta và cửa hàng

Một bản FieldNotes chạy được khi Android Studio bấm **Run** chưa chắc đã cài được lên máy khách hàng từ Google Play. Một bản iOS chạy được trên thiết bị của lập trình viên nhờ **Apple Development** certificate không đồng nghĩa có thể gửi cho 500 khách hàng TestFlight. Một bản được phát đến 80 người qua Play Internal App Sharing chưa chắc sau đó cập nhật trực tiếp bằng APK phát hành trên Play. Những khác biệt này không chủ yếu nằm ở mã giao diện: **build configuration, signing identity, entitlement/provisioning, kênh phân phối, quyền tải và chính sách của cửa hàng** có tác dụng độc lập.

Bài **“Phân biệt kênh debug, nội bộ, beta và cửa hàng”** thuộc chương **Ký và phân phối**, trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS bằng SDK gốc, hiểu vòng đời, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Mục tiêu là **chọn kênh đúng người, đúng rủi ro, đúng danh tính ứng dụng và đúng bằng chứng**; không đồng nhất việc build thành công với quyền phân phối hay ứng dụng đã qua review.

Tình huống xuyên suốt **FieldNotes** là ứng dụng khảo sát giả định, lưu ghi chú và ảnh offline, đồng bộ khi có mạng. Các định danh `com.example.fieldnotes`, `com.example.fieldnotes.qa`, `FN-REL-205`, `A-01`, `B-02`, version codes, phần trăm rollout, ngày và số lượng tester nếu không dẫn quy định chính thức đều là **dữ liệu học tập tự đặt**. Không có `PRACTICE_CONTEXT` thực tế và `SPECIAL_NOTE` được gửi rỗng; các nhánh bài tập độc lập trừ khi đề nói rõ.

> **Nguyên tắc cốt lõi:** “Debug”, “nội bộ”, “beta” và “cửa hàng” là các **mục đích tiếp cận khác nhau**, không phải bốn giá trị cố định của một cờ `debuggable`. **Một kênh phân phối** quyết định ai có thể nhận bản build và theo quy trình nào; **cấu hình build** quyết định hành vi binary; **chữ ký/entitlements** quyết định danh tính và quyền cài/cập nhật; **backend environment** quyết định dữ liệu nào có thể bị thao tác.

### Lưu ý cập nhật chính sách

Các giới hạn như **Google Play internal test tối đa 100 người**, **TestFlight tối đa 100 internal/10.000 external testers và build thử nghiệm tối đa 90 ngày**, cùng yêu cầu **12 người liên tục 14 ngày** đối với nhóm tài khoản Play cá nhân nhất định đã được đối chiếu tài liệu nhà cung cấp vào **15/12/2026**. Đây là các quy tắc có thể thay đổi: khi vận hành thật, xác minh lại Play Console, App Store Connect và phạm vi áp dụng cho **tài khoản/app cụ thể**, không áp con số cơ học lên mọi trường hợp.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **build type**, **product flavor/scheme**, **release channel**, **signing identity**, **tester eligibility** và **backend environment**.
2. Chọn kênh Android Studio/debug trực tiếp, Play Internal testing, Closed testing, Open testing, Production, Internal App Sharing hoặc APK cài trực tiếp theo mục tiêu.
3. Chọn kênh Xcode development, Ad Hoc, TestFlight internal, TestFlight external, App Store public, Custom Apps/private, Unlisted và Enterprise theo điều kiện Apple.
4. Giải thích vì sao `debuggable=true` không phải đặc tính vốn có của mọi internal/beta build.
5. Nhận diện APK/AAB, Google Play app signing key vs upload key và hạn chế của link Internal App Sharing.
6. Hiểu Android `applicationId`, `versionCode`, signing certificate và rủi ro khi update giữa các kênh.
7. Hiểu iOS Bundle ID, Team ID, development/distribution certificate, provisioning profile, entitlements, version/build number.
8. Phân biệt Android internal test track với Internal App Sharing, cũng như TestFlight internal testers với TestFlight Internal Only builds.
9. Xác định review, eligibility, opt-in, thời hạn test và quyền truy cập khác nhau giữa các kênh.
10. Cảnh báo việc bản nội bộ trỏ production backend hoặc chứa debug logging/cơ chế vượt quyền.
11. Thiết kế CI/CD với PR không tin cậy, internal QA, external beta, protected release và kênh store.
12. Tính và diễn giải staged/phased rollout trên Android/iOS mà không suy rằng tất cả người dùng đều được chọn ngẫu nhiên giống nhau.
13. Lập ma trận Android/iOS testing gồm offline, permissions, payments, deep links, push, signing/upgrade, tài khoản và rollback.
14. Phân loại các lỗi “không cài được”, “không thấy bản test”, “bản cũ hơn”, “khác signing”, “hết hạn TestFlight”.
15. Chọn một kế hoạch phân phối cho FieldNotes có những điều kiện chặn phát hành, test oracle, provenance và owner.
16. Giải bài tập A–Z, đối chiếu đáp án và dùng checklist trước khi mở nhóm người dùng.

## 2. Sáu trục phải được đánh giá riêng

| Trục | Trả lời câu hỏi nào? | Android | iOS |
| --- | --- | --- | --- |
| **Build configuration** | Binary được compile thế nào? | `debug`/`release`, flavors, R8, `debuggable` | Debug/Release, scheme, configuration, optimization |
| **Signing identity** | Ai ký và update trust dựa vào đâu? | Debug certificate, upload key, app signing key | Development/Distribution certificate, Team ID, profile |
| **Distribution channel** | Binary đến tay ai bằng cách nào? | adb, Internal App Sharing, testing tracks, Production | Xcode install, Ad Hoc, TestFlight, App Store, enterprise |
| **Eligibility** | Ai thực sự cài/nhận update? | Play opt-in/groups, country, device, versionCode | Registered UDID, ASC internal roles, TestFlight groups, storefront |
| **Backend environment** | App có thể gọi hệ thống dữ liệu nào? | Mock/staging/prod API | Mock/staging/prod API |
| **Release gate** | Cần chứng minh/phê duyệt điều gì? | Unit/device/Play policy/signing/rollout | XCTest/device/TestFlight review/App Review/signing |

**Cùng một kênh có thể nhận nhiều cấu hình**, nếu store/profile policy cho phép. Một Release-optimized binary có thể đi qua **internal, beta và production**. Một binary **debuggable** có thể cài trong môi trường QA trực tiếp, nhưng không được giả dùng khóa debug để publish lên Play Production hoặc dùng TestFlight như đường tự động nhận bất cứ development-signed binary nào.

### 2.1. Cách đọc đúng một nhãn “QA”

`qa` có thể là tên product flavor, Bundle ID suffix, backend URL, CI environment, Play closed track, TestFlight group hoặc cả sáu. Viết “đã chuyển QA” là không đủ để điều tra; cần một record cụ thể:

~~~yaml
# Synthetic deployment record — not a real pipeline output.
release_id: "FN-REL-205"
platform: "android"
application_id: "com.example.fieldnotes.qa"
build_variant: "qaRelease"
distribution_channel: "Play internal testing track"
debuggable: false
signing_identity: "Play App Signing certificate fingerprint (observed)"
backend_environment: "staging"
tester_group: "QA-approved-accounts"
artifact_sha256: "computed-by-CI-not-placeholder"
release_status: "NOT_PUBLISHED_IN_EXAMPLE"
~~~

Trường `signing_identity` là mô tả thứ cần thu, không phải fingerprint; `artifact_sha256` phải được tính từ binary thực tại CI. Không ghi signing private keys, keystore password, access token, device identifiers hay dữ liệu người dùng vào provenance.

## 3. Sơ đồ hành trình từ mã nguồn tới người dùng

~~~mermaid
flowchart TD
    SRC["Reviewed source commit + locked deps"] --> BUILD["Build variant & selected Xcode/AGP"]
    BUILD --> TEST["Unit + integration + policy gates"]
    TEST --> SIGN["Signing/provisioning for intended route"]
    SIGN --> ART["Immutable artifact + hash + provenance"]
    ART --> DECIDE{"Who should receive this build?"}
    DECIDE --> DEV["Developer debug install"]
    DECIDE --> INT["Small trusted internal QA"]
    DECIDE --> BETA["External beta cohort"]
    DECIDE --> STORE["Store review and release"]
    DEV --> OS["Real OS permissions and runtime"]
    INT --> OS
    BETA --> OS
    STORE --> OS
    OS --> BACKEND["Environment + account isolation + telemetry"]
~~~

Sơ đồ là quy trình **logic**, không khẳng định một file APK/IPA ký cho development có thể nộp thẳng lên store. Trước mỗi nhánh cần đúng format, signing/provisioning, role, policy và review. Mọi nhánh dùng dữ liệu thật cần bảo vệ quyền riêng tư và app backend authorization.

## 4. Ma trận nhanh giữa các kênh Android và iOS

| Mục đích | Android thường dùng | iOS thường dùng | Ai nhận? | Chú ý |
| --- | --- | --- | --- | --- |
| Debug tương tác | Android Studio/`adb install` | Xcode Run on Simulator/device | Developer/device được phép | Debugging, instrumentation; không giả production-equivalent |
| QA trong đội rất nhỏ | Play Internal track hoặc Internal App Sharing, APK qua quản lý thiết bị | Xcode development/Ad Hoc hoặc TestFlight internal | Nhân viên/testers được chỉ định | Khác signing và update paths |
| QA nội bộ liên tục như người dùng | Play Internal testing track | TestFlight internal groups | Nhóm tin cậy có tài khoản hợp lệ | Nên dùng release-like build |
| Beta khách mời | Play Closed testing | TestFlight external groups | Cohort được mời/opt-in | Review/eligibility không giống nhau |
| Beta quy mô mở | Play Open testing nếu tài khoản đủ điều kiện | TestFlight external public invitation link nếu hợp lệ | Người đăng ký thử nghiệm | Không phải public store release |
| Production public | Play Production | App Store Public Distribution | Người dùng theo quốc gia/device | Store policy/review/release management |
| App doanh nghiệp | Managed Google Play private app hoặc MDM theo policy | Apple Business Manager Custom App, Enterprise khi đủ điều kiện | Tổ chức/người được quản lý | Không đồng nghĩa TestFlight nội bộ |
| Ứng dụng khó tìm nhưng đã review | Tùy tính năng Play và listing policy | App Store Unlisted khi được duyệt | Ai có link (và có quyền store) | **Link không phải kiểm soát xác thực** |

Tên cột là **lựa chọn phổ biến**, không phải ánh xạ 1–1 giữa hai store. Đặc biệt **Internal App Sharing trên Play ≠ Internal Testing track**; **TestFlight internal testers ≠ Ad Hoc ≠ Enterprise in-house**.

## 5. Hợp đồng cài đặt/cập nhật cần thỏa trước khi so tính năng

### 5.1. Android: danh tính ứng dụng và signing certificate

Một APK đã cài và APK cập nhật phải phù hợp ít nhất:

- **`applicationId`/package name** hợp lệ và tương ứng app đã cài.
- **Signing certificate** tương thích với chính sách package manager/update; signing lineage nếu dùng rotation được platform hỗ trợ, không suy bất kỳ hai certificates đều tương đương.
- **`versionCode`** đáp ứng quy tắc upgrade/version ordering; thông thường update qua store có versionCode mới lớn hơn bản đang cài.
- **Thiết bị/OS** hỗ trợ minSdk, ABI, feature declarations, splits.
- Nếu từ **Play App Signing**, APK người dùng nhận được do Google Play ký bằng **app signing key**, không chỉ bởi upload key của developer.

Nếu cài `com.example.fieldnotes` đã ký bằng debug certificate rồi tải bản Play cùng package nhưng signing key khác, hệ điều hành có thể từ chối update; thường phải gỡ bản cũ, nhưng **gỡ app có thể xóa dữ liệu offline**. Không biến thao tác uninstall thành hướng dẫn mặc định cho tester còn draft chưa sync.

### 5.2. iOS: bundle identity, provisioning, signing và install eligibility

iOS dev install phải có development signing/provisioning phù hợp thiết bị và capabilities. Ad Hoc cần distribution certificate, provisioning profile và **thiết bị được đăng ký**. TestFlight/App Store dùng App Store Connect distribution flow; tester cần đúng lời mời/eligibility. Binary với Bundle ID khác thường được xem là **ứng dụng khác**, với container/Keychain entitlement và update semantics riêng.

Một `.xcarchive` là **đầu ra archive trung gian**, không đồng nghĩa file `.ipa` đã xuất và đủ điều kiện cho bất kỳ kênh phân phối nào. Quy trình export/upload có thể gắn distribution method, profiles, symbols và signatures khác nhau.

### 5.3. Cảnh báo quan trọng với dữ liệu offline

Chuyển giữa debug/QA/production có thể yêu cầu đổi applicationId/Bundle ID hoặc chữ ký, dẫn tới app được cài như bản khác hoặc không thể cập nhật. Nếu người dùng có draft/ảnh trong app-private storage, việc gỡ hoặc cài khác không tự migrate dữ liệu. **Đồng bộ/backup/export hợp lệ theo privacy policy, test migration và hướng dẫn tester** phải có trước đổi identity.

## 6. Android Debug: công cụ phát triển, không phải một testing track

Android Studio mặc định tạo build type `debug` với `debuggable=true` và cấu hình debug signing certificate tự tạo. `./gradlew assembleDebug` cho ra APK phát triển theo cấu hình project; có thể dùng IDE/`adb` để cài trên máy phù hợp. Debug keystore thường ở `~/.android/debug.keystore`, nhưng phải kiểm `signingReport` nếu muốn biết thực tế. Nguồn: [Android signing](https://developer.android.com/studio/publish/app-signing), [Build variants](https://developer.android.com/build/build-variants).

### 6.1. Khi nào dùng kênh Debug?

- Reproduce bug trên emulator/thiết bị dev, gắn debugger/breakpoints.
- Chạy instrumented tests, kiểm lifecycle/process death, Android permissions và log diagnostics với data giả.
- Dùng mock/staging backend, chú ý TLS/network security config dành cho test.
- Thử fast feedback khi chưa cần Play tester opt-in/store processing.

### 6.2. Những điều Debug **không** chứng minh

- R8/shrinking/obfuscation, release optimization và app startup thực tế tương đương.
- Google Play App Signing/update delivery và Google Play Billing hoạt động đúng.
- iOS TestFlight/App Store review liên quan gì đến APK debug.
- Có thể đăng APK debug lên Google Play Production hoặc coi debug certificate là production identity.
- Release app không có `debuggable`, unrestricted WebView debugging, logging PII hoặc development API endpoint.

### 6.3. Lệnh minh họa

~~~bash
# Only in an authorized Android project with adb/Gradle installed.
./gradlew :app:assembleDebug
adb devices
# Replace the path with the real generated debug APK:
adb install -r app/build/outputs/apk/debug/app-debug.apk
~~~

Lệnh `adb install -r` có thể thay một bản cài trên thiết bị và ảnh hưởng dữ liệu nếu identity/signature không hợp; đây là ví dụ để đọc, **không thực thi trong nhiệm vụ viết bài**. Không dùng `adb uninstall` như biện pháp mặc định cho tester có dữ liệu ngoại tuyến.

## 7. Google Play Internal Testing: kênh cửa hàng cho QA nhỏ

Play Console có **Internal testing track** dành cho tối đa **100 tester** được chọn cho mỗi app. Tester nhận build qua **Google Play**, theo opt-in/access requirements; đây là đường kiểm phân phối và upgrade giống store hơn so với `adb install`. Google lưu ý phiên bản mới có thể xuất hiện nhanh hơn các track khác, nhưng đừng hứa thời gian tuyệt đối cho mọi người hoặc bỏ qua bước xử lý/sẵn sàng của app. Nguồn: [Play Console — Setup testing](https://support.google.com/googleplay/android-developer/answer/9845334).

### 7.1. Điều kiện thường gặp

1. Developer có app record/Play Console và quyền thao tác internal release phù hợp.
2. Tester được thêm qua email/nhóm theo cơ chế Play, dùng tài khoản Google đủ điều kiện và chấp nhận opt-in.
3. Artifacts được upload theo release flow, với App Bundle và signing policy phù hợp app; không trộn `Internal app sharing`.
4. Tester có Play Store khả dụng trên thiết bị, versionCode đủ cao và cấu hình thiết bị được hỗ trợ.
5. App backend/data safety/permission policy vẫn phải kiểm, dù internal track có một số khác biệt về review/metadata.

### 7.2. Internal track không đồng nghĩa miễn mọi quy định

- Không mặc nhiên free đối với **in-app purchases**. Google ghi rõ người thử app trả phí trên internal track có thể cài app miễn phí, nhưng **IAP vẫn có thể bị tính tiền** nếu không được thêm vào danh sách license testers và dùng cơ chế test purchases phù hợp.
- Không phải test thay cho mọi yêu cầu production eligibility của tài khoản cá nhân mới.
- Cũng không chứng minh release signing/private API/backend môi trường đã đúng nếu bản upload đi qua QA flavor hoặc dữ liệu staging.
- Testers internal có thể cần opt out khỏi internal trước khi chuyển sang closed/open tracks của cùng app, theo Play rules.

### 7.3. Khi nên chọn internal track

FieldNotes muốn 20 QA nhân viên dùng **cùng cơ chế update qua Play**, có release-like build, không muốn quản lý APK thủ công. Hãy dùng internal testing track với controlled testers, build metadata và staging backend. Nếu tester cần gắn debugger hoặc binary chưa tuân Store flow, cân nhắc debug install hoặc Internal App Sharing nhưng hiểu sự khác biệt về signing.

## 8. Google Play Internal App Sharing: **khác** Internal Testing

Play Console có **Internal app sharing** để tạo link tải nhanh cho APK/AAB trong nhóm. Theo tài liệu Play Console hiện hành:

- Có thể upload **debuggable** APK/AAB và không yêu cầu `versionCode` mới/duy nhất như thông thường.
- File có thể được ký bằng bất kỳ key phù hợp quy trình upload nội bộ; Google **ký lại** bằng **Internal App Sharing key** của app.
- Bản upload internal app sharing **không hiển thị trong App Bundle Explorer như track releases** và **không thể promote trực tiếp** thành bản testing/production.
- **Một link** cho phép tối đa **100 người dùng tải ứng dụng**, và **hết hạn 60 ngày** kể từ upload; Google tính giới hạn theo người dùng tải được qua link, không chỉ theo số lần bấm tải.
- Cần đúng thiết lập authorized uploaders/testers hoặc "anyone with link" theo policy, và tester phải bật tính năng internal app sharing theo hướng dẫn Google.
- Link không nên được coi như token đăng nhập/authorization vào backend. Nguồn: [Play Console — Internal App Sharing](https://support.google.com/googleplay/android-developer/answer/9844679).

### 8.1. Bảng không thể đánh đồng

| Trục | Internal Testing Track | Internal App Sharing |
| --- | --- | --- |
| Mục đích | QA thông qua Play test release | Chia sẻ binary tức thời qua link |
| Tester scope | Tối đa 100 tester trong track | Tối đa 100 **người dùng có thể tải qua mỗi link** |
| Version code | Theo quy tắc Play track/release | Không cần mới/duy nhất |
| Signing | Play App Signing/release setup | Google ký lại bằng Internal App Sharing key |
| Artifact | AAB release track | APK hoặc AAB theo tool |
| Có thể promote cùng release record? | Theo store track promotion flow | Không, phải upload release riêng |
| Cho debuggable artifact? | Không mặc định như kênh chia sẻ dev | Có theo hướng dẫn |
| Thời hạn link | Tester access/track release policy | 60 ngày mỗi link |
| Upgrade sang Play production | Phải kiểm app ID/signing/version | **Không giả cập nhật liền mạch** do signing identity khác |
| Review/policy | Quy định track tương ứng | Công cụ chia sẻ, không phải production review |

### 8.2. Vì sao tester bị “App not installed”?

Nếu QA cài file qua Internal App Sharing được ký bằng `sharing key` rồi nhận binary Play Production ký bằng `app signing key` khác, package manager có thể coi không hợp lệ cho update. **Đừng chỉ yêu cầu “uninstall rồi cài lại”** khi FieldNotes còn draft offline. Chọn đường thử update đúng từ đầu, hoặc backup/sync/controlled migration theo dữ liệu riêng.

### 8.3. Khi nào chọn link này?

Chọn khi cần chia sẻ bản build ngắn hạn đến vài người, chưa cần quản lý store track/continuous update, đã thống nhất **không đòi nâng lên production mà không đụng dữ liệu**. Nếu cần thử upgrade path gần production, **internal testing track** thường sát mục tiêu hơn.

## 9. Google Play Closed Testing: beta có danh sách kiểm soát

**Closed testing** cho phép phát app đến những nhóm tester được xác định theo danh sách/email/Google Groups hoặc cơ chế Play đang hỗ trợ, nhận phản hồi riêng tư trước production. Có thể có nhiều closed tracks theo policy. Đây là kênh hữu ích khi FieldNotes cần 300 khách hàng thử nghiệm thuộc ba tổ chức nhưng không muốn người dùng bất kỳ tham gia.

### 9.1. Điều kiện và chức năng

- Hoàn tất các bước app setup cần thiết trước khi mở closed testing.
- Quy định rõ người/nhóm được nhận, opt-in, quốc gia/device eligibility và sử dụng store account.
- Thu crash, ANR, usability, offline, accessibility và consent/privacy defects qua kênh phản hồi được kiểm soát.
- Sử dụng release-like binary, kiểm ảnh, background sync, entitlement/device policy trước khi mở rộng.
- Nếu tài khoản Play cá nhân thuộc nhóm chịu quy định thử nghiệm trước production, closed test có thể là **đường bắt buộc để xin quyền Production**, nhưng không phải mọi closed test bất kỳ tự đáp ứng điều kiện.
- Không tự gắn “closed = miễn review” hoặc “closed = hoàn toàn bí mật”; tester có thể chia sẻ ảnh/log, còn backend phải có auth.

### 9.2. Gợi ý cấu trúc groups

~~~yaml
# A fictional plan, not Play Console API input.
closed_track: "fieldnotes-partner-pilot"
group_1: "field-team-android-older-devices"
group_2: "field-team-low-bandwidth"
group_3: "accessibility-qa"
environment: "pilot"
build_variant: "release-like/non-debuggable"
rollout_gate: "No data loss; no cross-account leak"
feedback: "private issue tracker, redacted logs"
~~~

Nếu sản phẩm chạy tài khoản khách hàng thật, cần **data processing agreement/consent** và đặc tả migration/retention. Kênh đóng không tự biến mọi dữ liệu người dùng thành dữ liệu thử nghiệm.

## 10. Google Play Open Testing: công khai lời mời thử, chưa phải Production

**Open testing** cho phép nhiều người dùng Google Play chủ động tham gia beta. Phiên bản thử nghiệm có thể xuất hiện qua store listing/theo Play flow và feedback được gửi riêng theo test program; **không tương đương phát hành production tới tất cả người dùng**.

### 10.1. Yêu cầu mà đội phát hành hay quên

- App/store listing gần trạng thái sẵn sàng cho cộng đồng: screenshots, mô tả, privacy/data safety, support channel và chính sách phù hợp.
- Lường trước tester ở quốc gia, network, thiết bị, accessibility và account state đa dạng hơn closed.
- Không giả open testers mặc nhiên nhận mọi bản production mới; track opt-in, versionCode và fallback rules ảnh hưởng eligibility.
- Tài liệu Play cho các **tài khoản cá nhân mới bị ràng buộc** ghi open testing chỉ có sau khi nhận production access; không áp kết luận này cho mọi tài khoản cũ hoặc tổ chức khi chưa kiểm Play Console.
- Phải có cơ chế tắt tính năng qua backend/feature flag khi beta lỗi, không tin “beta” là giấy phép lộ private data.

### 10.2. Chiến lược app lâu năm

Với một app đang phát hành production, open beta có thể kiểm một tính năng trên nhóm tình nguyện trước khi phát bản mới. Nhưng khi tăng `versionCode` ở Production, beta track có thể bị **shadowed/superseded** nếu Play chọn binary có code cao hơn cho thiết bị tương ứng. Không đọc track label như bằng chứng tester thực sự chạy binary nào; kiểm trên device và Play Console track status.

## 11. Google Play Production: đưa tới người dùng thật có kiểm soát

**Production** là kênh phát hành thông qua Google Play cho người dùng theo quốc gia/thiết bị/loại app. Chuẩn bị gồm signing, app listing, declarations, policy compliance, Data safety/privacy, testers, accessibility, release notes, crash monitoring và hỗ trợ khách hàng. "Release uploaded" không bằng "đã lên store cho người dùng".

### 11.1. Staged rollout trên Play

Google cho phép **staged rollout cho các bản cập nhật app**, không dùng cơ chế này như “first launch cho 5% người dùng” theo tài liệu Play. Có thể phân phối tăng dần đến một tỷ lệ người dùng mục tiêu, theo dõi crash/ANR/error và **halt/resume**. Điều này không thu hồi binary đã cài hoặc bảo đảm rollout dừng tức thì ở mọi thiết bị. Nguồn: [Play — Staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149).

~~~text
Synthetic controlled rollout:
  existing production population = 10,000 eligible users
  first stage = 5%
  approximate initial sample size = 500 eligible users
  gate = no data loss/credential leak, error budget satisfied
  next stage = 20% after owner approval
  full = 100% only after evidence
~~~

Đây là **phép ước lượng đơn giản** trên tổng giả định, không phải lời bảo đảm 500 người sẽ cài bản mới ngay: Play chọn người dùng theo eligibility, staged rollout algorithm, availability và lịch update.

### 11.2. Rollback production không phải downgrade tùy ý

Halt rollout chỉ hạn chế **người chưa nhận update**. Những người đã cài vẫn giữ binary mới trừ khi có đường cập nhật/khôi phục hợp lệ. Android thông thường không cập nhật bằng `versionCode` thấp hơn; nếu bản `205` đã gây lỗi, phát một bản sửa `206` được ký hợp lệ, hoặc dùng server-side rollback/kill switch phù hợp mà **không làm mất dữ liệu**. Không tự xóa app data hay gỡ update cho user.

### 11.3. Không nhầm “quay lại API cũ” với rollback binary

Một feature flag có thể tắt tính năng server-side, nhưng nếu app đã migrate DB schema từ v4 lên v5 và bản cũ không đọc được v5, downgrade binary có thể gây mất dữ liệu. Release plan cần **forward-compatible migration/controlled recovery** riêng cho dữ liệu offline/outbox.

## 12. Quy định Closed Test cho một số tài khoản Play cá nhân mới

Google nêu rõ: **tài khoản Play Console cá nhân được tạo sau ngày 13/11/2023** muốn xin production access phải có **ít nhất 12 tester đã opt-in liên tục 14 ngày** trên closed test, rồi nộp đơn xin quyền và trả lời về thử nghiệm/app readiness. Đây là điều kiện áp dụng cho **nhóm tài khoản xác định**, không phải mọi app hay mọi loại nhà phát triển. Nguồn: [Google Play — New personal accounts testing requirements](https://support.google.com/googleplay/android-developer/answer/14151465).

### 12.1. Các hiểu lầm cần sửa

- **12 người được mời** chưa phải 12 người **opted in continuously**.
- **14 ngày kể từ upload** chưa chắc bằng 14 ngày đủ 12 testers ở trạng thái opt-in.
- **Internal testing 100 người** không tự thỏa nghĩa vụ closed test.
- Điều kiện được đáp ứng không có nghĩa **tự động** được publish production; còn bước **apply for production access**, review/questions và setup requirements.
- Không cố “lách” bằng đổi tài khoản hoặc tuyển người chỉ nhận lời mời không tương tác; mục tiêu là thu được tín hiệu testing đủ hữu ích và đáp ứng Play policies.

### 12.2. Bài toán trạng thái tester

Giả sử ngày 1 có 12 tester opt-in; ngày 8 có một người opt-out rồi quay lại ngày 10, trong khi không có tester thay thế. **Tại ngày 15 không đủ chứng cứ 12 người liên tục 14 ngày**, vì người đó bị gián đoạn. Không cộng riêng thời gian của các tester rồi chia trung bình. Cần xem **trạng thái thực trong Console** và chính sách hiện hành cho chính tài khoản/app.

## 13. Google Play App Signing: **app signing key** khác **upload key**

Một lỗi phổ biến là coi file `upload-keystore.jks` mà CI dùng ký bản upload là khóa ký APK người dùng nhận trên Play. Theo [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing), với **Play App Signing**:

~~~mermaid
flowchart LR
    SRC["Reviewed source"] --> BUNDLE["AAB built by CI"]
    UP["Developer upload private key"] --> SIG["Sign upload AAB"]
    BUNDLE --> SIG
    SIG --> CONSOLE["Google Play validates upload"]
    CONSOLE --> GEN["Play generates device APKs"]
    APPKEY["App signing key managed by Play"] --> GEN
    GEN --> USERS["Devices receive Play-signed APKs"]
~~~

### 13.1. Ba identity không được trộn

| Loại | Mục đích | Người giữ private key | Nếu bị mất/lộ |
| --- | --- | --- | --- |
| Debug key | Build dev/adb test | Máy dev/SDK | Có thể tạo lại cho dev nhưng update dev apps có thể bị ảnh hưởng |
| Upload key | Xác thực AAB/APK upload tới Play Console | Developer/CI theo secret policy | Cần quy trình **reset upload key** được Play hỗ trợ |
| App signing key | Ký APK được phân phối qua Google Play | Google Play theo Play App Signing | Ảnh hưởng identity/update trust; rotation có điều kiện riêng |

Đối với app mới được publish trên Google Play sau tháng 8/2021, Play App Signing là yêu cầu trong luồng phân phối thông thường; các app lâu đời có ngoại lệ/di sản tùy trạng thái.

### 13.2. Fingerprint có thể ảnh hưởng integrations

OAuth client, Google APIs, App Links hoặc SDK vendor có thể xác minh Android package + signing certificate fingerprint. **Upload certificate SHA-256** và **Play app signing certificate SHA-256** có thể khác; debug là giá trị thứ ba. Cần đăng ký fingerprint cho từng luồng/phân phối ở dịch vụ tương ứng, không copy duy nhất một chuỗi SHA vào mọi environment.

### 13.3. Lộ upload key không phải trường hợp được “re-sign APK cũ”

Nếu nghi upload key lộ: ngừng phát hành, hạn chế credential access, báo owner Play Console và theo **quy trình đặt lại upload key** chính thức; review releases gần đây. Không upload AAB ký bằng key bất kỳ rồi kỳ vọng Play tự chấp nhận. Nếu app signing key cần upgrade/rotation, xem chính sách Play và phạm vi Android versions; không suy điều này đồng nghĩa thay upload key.

### 13.4. Bảo mật CI/CD

- Private upload key lưu ở vault/secret manager có access controls, không commit `.jks` hoặc password vào Git.
- Giới hạn người/runner có quyền ký và upload; tách PR khỏi production signing.
- Không in `storePassword`, `keyPassword`, base64 keystore hoặc toàn bộ Gradle environment.
- Log **public certificate fingerprints** và release artifact hashes, không log private key material.
- Kiểm `signingReport` trên local/QA và fingerprint của **Play-signed installed APK** trên thiết bị khi test OAuth/App Links.

## 14. APK, AAB, bundletool và ý nghĩa “cùng một bản”

| Artifact | Tạo bằng | Dùng để | Không nên giả |
| --- | --- | --- | --- |
| `debug.apk` | `assembleDebug` | Cài debug/ADB | Có thể nộp Production |
| `release.apk` | `assembleRelease` khi có signing | Sideload/enterprise/test theo policy | Tự là Play-distributed APK |
| `release.aab` | `bundleRelease` | Upload tới Play Console và tool khác | Cài trực tiếp bằng `adb install` như APK |
| Split APK set | Google Play/bundletool từ AAB | Device-optimized delivery | Devices nhận cùng một APK |
| Mapping file | R8/ProGuard | Symbolicate obfuscated crashes | Cache throwaway |
| Native symbols | NDK/AGP | Native crash diagnostics | Cùng hash với AAB |
| SBOM/provenance | CI tooling | Trace dependencies/build/signing | Thay APK/AAB |

Google Play thường nhận **AAB** cho app mới; Google tạo APK phù hợp device từ bundle. Vì vậy:

- Hash `release.aab` của CI khác hash APK cài trên thiết bị, không tự chỉ ra tampering.
- AAB upload signed bằng upload key và APK Play delivery signed bằng app signing key (khi dùng Play App Signing).
- QA qua Internal App Sharing có thể thấy binary được ký lại bằng certificate khác track build.
- Test install/upgrade/device compatibility phải lấy đúng artifact từ kênh định phát hành, không chỉ check source SHA.

Nguồn: [Android App Bundle](https://developer.android.com/guide/app-bundle), [Google Play release flow](https://support.google.com/googleplay/android-developer/answer/9859348).

### 14.1. Cài đặt từ AAB thế nào?

`adb install path/to/app.aab` không phải workflow cài App Bundle trực tiếp. Dùng bundletool hoặc đường phân phối cửa hàng tạo/cài APKs tương ứng theo device/signing requirements. Nếu app có dynamic features, kiểm delivery/installation khác nhau theo device; debug APK không chứng minh bundle delivery.

## 15. Android Gradle: build type **khác** release track

Ví dụ Kotlin DSL:

~~~kotlin
// app/build.gradle.kts — illustrative; requires a real AGP project.
android {
    namespace = "com.example.fieldnotes"

    defaultConfig {
        applicationId = "com.example.fieldnotes"
        minSdk = 26
        targetSdk = 35
        versionCode = 205
        versionName = "2.5.0"
    }

    buildTypes {
        getByName("debug") {
            isDebuggable = true
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-dev"
        }
        getByName("release") {
            isDebuggable = false
            // Signing and R8 rules belong to reviewed config.
            // Never hardcode passwords or private key data.
        }
        create("qa") {
            initWith(getByName("release"))
            applicationIdSuffix = ".qa"
            versionNameSuffix = "-qa"
            matchingFallbacks += listOf("release")
        }
    }
}
~~~

**Ví dụ để đọc**, không phải đã build; `targetSdk`/`minSdk`/AGP/version numbers là fixtures, không phải khuyến nghị về Play target API policy mới nhất. Trong dự án thực cần plugin compatibility, signing, dependencies, Kotlin DSL version và target API requirements riêng.

### 15.1. Các hệ quả chính

- `debug` có applicationId `com.example.fieldnotes.debug`, thường có thể cài cùng production.
- `qa` có applicationId `com.example.fieldnotes.qa`, là **app identity khác**; không upload QA AAB để update Play listing `com.example.fieldnotes`.
- `release` giữ `com.example.fieldnotes`, có thể đi qua **internal/closed/open/production tracks** của cùng app nếu signing, versionCode và policy hợp lệ.
- `matchingFallbacks` hỗ trợ Gradle variant dependency matching, **không** định nghĩa store track fallback.
- `isDebuggable=false` không tự bảo vệ secrets nếu vẫn chứa test admin endpoint hoặc log PII.

### 15.2. Khi nào nên có QA flavor ID riêng?

Nếu QA cần cài **song song** với production và dùng database, push, OAuth clients, App Links, API URLs khác, `.qa` hợp lý; nhưng phải provision services cho app identity mới và biết rõ **QA khác ID không kiểm update same-ID/same-key lên production**. Nếu mục tiêu là kiểm upgrade production, nên dùng release-like track **cùng applicationId/signing identity** với test account và backend policy được quản lý.

### 15.3. Không sửa identity chỉ để đổi icon

Đổi `applicationId` sau khi app đã có user tạo **app mới**, không đơn thuần đổi nhãn. Khi demo/QA có offline drafts, cần plan export/import/sync an toàn, không tự chuyển data của account khác.

## 16. VersionCode, track eligibility và shadowing

Android `versionCode` giúp sắp xếp update, `versionName` là nhãn hiển thị. Khi user đủ điều kiện nhiều tracks, Play chọn binary phù hợp theo enrollment/device/version availability; các bản thấp có thể bị **shadowed** bởi version cao hơn trên fallback track. Nguồn: [Play testing track statuses](https://support.google.com/googleplay/android-developer/answer/9845334).

### 16.1. Ví dụ 205 và 206

~~~text
Same applicationId: com.example.fieldnotes
Production: versionCode = 205
Closed beta: versionCode = 206

Tester opted into closed beta:
  Usually eligible for higher beta 206,
  subject to Play/device/track eligibility.

Then Production publishes versionCode 207:
  A beta tester may now receive 207
  if higher Production shadows beta on that device.
~~~

Không kết luận user “đang ở Beta” chỉ từ `email thuộc beta group`. Kiểm installed versionCode/certificate, Play Console track status và device eligibility. User không tự downgrade chỉ vì opt-out khỏi beta.

### 16.2. Checklist trước khi tăng phiên bản

1. `applicationId` và signing certificate khớp current app.
2. `versionCode` đủ điều kiện cao hơn bản đang cài; không dùng lại versionCode đã publish trái policy.
3. `minSdk`/ABI/device catalog phù hợp.
4. Backend schema/offline DB migration không mất dữ liệu.
5. App Links/OAuth fingerprint và push config đúng signing identity.
6. Track tester/country/opt-in không bị nhầm.
7. Beta→production, production→beta và beta opt-out được test.
8. Release notes, mapping/native symbols và provenance khớp artifact.
9. Có server kill switch và kế hoạch update **forward** nếu lỗi.
10. Không đề nghị uninstall/downgrade khi user còn note offline chưa sync.

## 17. Android ngoài Play testing tracks: sideload, MDM, private app

### 17.1. Sideload APK

APK có thể cài trực tiếp theo OS/device policy. Khác Play track về review, update delivery, integrity, device configuration và credential trust. Người dùng có thể cần cấp quyền cài ứng dụng từ nguồn khác; không hướng dẫn vượt chính sách an toàn/thiết bị công ty. Một file APK gửi qua chat/email **không** tự đáng tin chỉ vì có chữ ký.

### 17.2. Managed Google Play private apps

Doanh nghiệp có thể dùng **Managed Google Play** để triển khai app riêng cho organization thông qua EMM/MDM. Đây là kênh production riêng dành cho organizational use, **khác** internal tester cohort. Cần đúng organization enrollment, policy và managed devices, kiểm với IT owner theo hệ thống đang dùng.

### 17.3. Chọn cho FieldNotes

- 20 QA thử tính năng trong 2 tuần → Play Internal/Closed tùy mục đích.
- 500 nhân viên trên managed devices sử dụng hằng ngày → cân nhắc Managed Google Play private app/enterprise deployment theo chính sách IT.
- 30 đối tác bên ngoài dùng thử 4 tuần → Closed test với privacy/consent rõ.
- Bắt buộc sideload vì Play unavailable → signed APK, verified distribution, secure update policy và durable offline data plan.

Không xem link download “không public” là authentication: người nhận có thể chuyển tiếp. Backend phải kiểm account/tenant cho mọi dữ liệu.

## 18. iOS Debug/Development: Xcode Run và thiết bị được phép

Trong Xcode, Debug configuration và Run scheme thường phục vụ phát triển/breakpoints. Trên Simulator, ứng dụng chạy trong môi trường giả lập có những khác biệt về hardware/capabilities. Trên thiết bị iPhone/iPad thực, Xcode cần **development signing identity**, App ID và provisioning phù hợp thiết bị/capabilities; Automatic Signing có thể quản lý profile/cert theo quyền team.

### 18.1. Development provisioning profile không phải App Store profile

Apple phân biệt certificate **Apple Development** cho chạy app trong phát triển với **Apple Distribution** cho phân phối và upload App Store Connect. Manual development provisioning profile cần App ID, development certificate và registered devices; automatic signing qua Xcode có thể xử lý nhiều bước. Nguồn: [Apple — Development provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-a-development-provisioning-profile/), [Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview).

### 18.2. Khi nào dùng Development?

- Debug Swift/SwiftUI/URLSession/Keychain với test accounts, network link conditioner và developer logs.
- Kiểm user permission camera/location/notifications, process/background behavior có giới hạn tương ứng OS.
- Chạy XCTest/UI tests trên Simulator hoặc registered device.
- Xác minh localization/VoiceOver/dynamic type trong quá trình sửa lỗi.

**Không** coi Development-signed binary là TestFlight build có thể gửi công khai. Không nói "đã chạy qua Xcode" là đủ để xác nhận production signing, App Review và in-app purchase production environment.

### 18.3. Debug config có thể gây khác biệt

Debug Swift compilation có khác optimization/assertion, logging, scheme environment variables. Một app iOS chạy tốt trong Xcode không đảm bảo archive Release không gặp lỗi stripping, Swift optimization, missing entitlements hoặc frameworks. Beta/Store nên kiểm **release-like archive** với đúng capabilities.

## 19. iOS Ad Hoc: phân phối tới thiết bị đã đăng ký

**Ad Hoc** là cơ chế phân phối build iOS tới một số thiết bị cụ thể mà **không bắt người nhận dùng Xcode**, dựa trên **distribution certificate + Ad Hoc provisioning profile + danh sách registered device IDs**. Nó không đòi người nhận là App Store Connect TestFlight tester, nhưng có giới hạn device registration/eligibility theo Apple Developer account. Nguồn: [Apple — Ad Hoc provisioning](https://developer.apple.com/help/account/provisioning-profiles/create-an-ad-hoc-provisioning-profile).

### 19.1. Phù hợp khi nào?

FieldNotes có 8 iPhone đã đăng ký thuộc phòng kiểm thử, cần test build trên hardware/MDM không dùng TestFlight. QA có thể cài build Ad Hoc theo phương án được phép; việc thêm thiết bị mới cần cập nhật profile và phân phối lại khi cần.

### 19.2. Không nên dùng Ad Hoc để “beta 10.000 người”

- Profile Ad Hoc chỉ bao gồm các devices được đăng ký, có registration/account limits.
- Người dùng mới không nằm trong danh sách thiết bị **không tự cài được** bằng cách chuyển tiếp IPA.
- Distribution certificate/profile có hiệu lực và entitlement cụ thể.
- Việc theo dõi build installs/feedback/update không giống TestFlight.
- Khi tester đổi thiết bị hoặc profile hết hạn, cần bảo trì device/provisioning; không cho rằng ipa sẽ cài vô hạn.
- Ad Hoc **khác Enterprise**: không phải giấy phép phát iOS app cho mọi thành viên doanh nghiệp không cần device registration.

## 20. TestFlight Internal: beta cho người có quyền App Store Connect

TestFlight **internal testers** là người dùng App Store Connect với role/access phù hợp app, tối đa **100 người mỗi app** theo Apple. Nhóm internal có thể nhận build do bạn upload/assign khi đã xử lý xong, không cần gửi IPA riêng hoặc đăng ký UDID từng thiết bị qua Ad Hoc.

### 20.1. Tính chất kênh

- Dùng TestFlight app để nhận invitation/install/test build.
- Tài khoản tester phải là người có role/phạm vi truy cập hợp lệ trong App Store Connect; **100** không phải bất kỳ 100 địa chỉ email bên ngoài.
- Có thể tạo internal groups và tự động hoặc thủ công gán build; riêng build từ Xcode Cloud có chi tiết gán nhóm theo Apple policy.
- Build TestFlight **chỉ dùng thử trong thời gian hữu hạn**, tối đa **90 ngày từ khi build được upload** theo tài liệu Apple.
- Các TestFlight subscriptions/IAP dùng **sandbox** theo Apple; không đánh đồng beta purchase với thanh toán thật.
- TestFlight internal thường phục vụ smoke/QA sớm cho release-like archive, không phải thay cho unit/UI tests.

Nguồn: [Apple — Add internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/), [TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/).

### 20.2. “Internal tester” ≠ “người trong công ty có email”

Một cộng tác viên QA dùng email công ty nhưng **không có App Store Connect account/role phù hợp** chưa chắc đủ điều kiện internal TestFlight. Với tester đối tác, khách hàng hoặc nhân viên không cần ASC roles, dùng **TestFlight external** thay vì cấp Developer/Admin access chỉ để họ cài app thử. Nguyên tắc **least privilege** quan trọng hơn tiện nhập email.

### 20.3. Có cần App Review?

Apple phân biệt luồng internal và external TestFlight. **External testing** thường có TestFlight App Review cho build đầu được thêm vào nhóm, còn internal distribution được thiết kế cho đội có quyền App Store Connect. Không suy internal TestFlight đã pass App Store review hoặc public app đã sẵn sàng.

## 21. TestFlight External: beta được mời, có thể dùng public link

TestFlight hỗ trợ tối đa **10.000 external testers mỗi app** theo Apple. External testers **không cần** là App Store Connect users: có thể nhận thư mời email hoặc public invitation link theo tiêu chí/giới hạn nhóm. Để bắt đầu external testing, Apple yêu cầu tạo external testing group và quản lý build/test information; **build đầu tiên của app thêm vào external group cần TestFlight App Review**, các build sau có thể không cần full review theo chính sách hiện hành. Nguồn: [Apple — Invite external testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/invite-external-testers), [TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/).

### 21.1. Luồng của một đợt beta FieldNotes

1. Archive Release-like build và upload App Store Connect từ trusted macOS/Xcode.
2. Chờ processing và xử lý các yêu cầu test information/export compliance nếu có.
3. Tạo external group, gán build và cung cấp mô tả tính năng cần thử, feedback contact.
4. Chờ TestFlight App Review khi build/group thuộc trường hợp phải review.
5. Mời tester qua email hoặc public link có criteria/limits, không dùng link như backend auth.
6. Tester nhận build bằng TestFlight, thử camera/offline/sync và gửi feedback/diagnostics.
7. Theo dõi crashes, user sessions, feedback, backend errors và thời hạn build.
8. Dừng beta build/hướng dẫn migration nếu phát hiện data-loss/privacy bug.

### 21.2. 10.000 external testers không có nghĩa 10.000 khách production

Số external là **khả năng quản lý beta testers**, không bảo đảm mọi người đều nhận đúng build, ở cùng quốc gia, có tương tác hoặc đã test. Build chỉ có thể dùng thử trong giới hạn **90 ngày**, và tester cần được chuyển sang build mới hoặc App Store release theo luồng hợp lệ. Dữ liệu offline phải được giữ khi build hết hạn; không coi TestFlight là kho lưu trữ dữ liệu dài hạn.

### 21.3. External beta có bao gồm production commerce?

**Không.** Apple StoreKit TestFlight dùng sandbox cho IAP/subscriptions; sandbox transactions không tính phí thật. Backend phải phân biệt signed test environment và production transaction source theo StoreKit/App Store Server API, **không cấp entitlement production vĩnh viễn từ transaction thử nghiệm**. Nguồn: [Apple — Testing IAP in TestFlight](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight/).

## 22. TestFlight **Internal Only** build: tên giống nhưng quyền khác

Xcode và Xcode Cloud có tùy chọn **TestFlight Internal Only** khi phân phối. Apple ghi các build được đánh dấu internal-only **chỉ** được thêm vào internal tester groups, **không** thể gửi cho external testers hoặc khách hàng. Đây là **đặc tính của build/upload route**, khác với việc “chọn một nhóm internal trước” trên một build TestFlight thông thường. Nguồn: [Apple — Add internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/), [Xcode distribution methods](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).

### 22.1. Ma trận quyết định

| Build upload route | Internal testers | External testers | App Store customers |
| --- | --- | --- | --- |
| TestFlight Internal Only | **Có** theo quyền | **Không** | **Không** |
| TestFlight & App Store eligible build | Có khi assigned/ready | Có nếu beta review/requirements pass | Có sau App Review và release setup |
| Development-signed Xcode build | Không theo TestFlight upload flow | Không | Không |
| Ad Hoc export | Registered devices theo profile | Chỉ nếu có thiết bị được đăng ký, **không qua TestFlight** | Không |

### 22.2. Lỗi quy trình hay gặp

QA cài bản internal-only 205, sau đó marketing muốn chuyển **chính build 205** cho 3.000 external testers: Apple không cho dùng internal-only build theo đường đó. Cần tạo/upload build phù hợp external distribution, kiểm build number/version/App Store Connect rules và provenance; **không** tự thay metadata trong IPA rồi giả đó là cùng artifact.

## 23. App Store Public Production: App Review và release availability

Một build upload thành công lên **App Store Connect** chưa phải được publish. Sau processing, app record/bundle ID/version, metadata, privacy policy, age rating, export compliance/IAP và App Review cần đáp ứng trạng thái phù hợp; developer chọn hoặc quản lý thời điểm release theo App Store Connect. Nguồn: [Apple — Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds), [App Store Review Guidelines](https://developer.apple.com/app-store/review/guidelines/).

### 23.1. Các trạng thái không được gộp

| Trạng thái | Ý nghĩa |
| --- | --- |
| Archived | Xcode đã tạo archive, chưa chắc export/upload |
| Uploaded | Binary đã gửi, có thể chưa processed |
| Processing | Apple xử lý binary/metadata, chưa nhất thiết TestFlight-ready |
| Ready to Submit | Có thể dùng cho review/test theo đủ điều kiện |
| Waiting/In Review | Đã được gửi xét duyệt; chưa public release |
| Approved/Ready for Distribution | Đã qua điều kiện phát hành theo release settings |
| Available | Người dùng ở thị trường/thiết bị tương ứng có thể download |
| Phased Release | Bản update dần tới nhóm **automatic updates**, manual download vẫn khả dụng |
| Removed from Sale | Không còn bán/tải theo phạm vi, **không tự gỡ app đang cài** |

Tên trạng thái cụ thể thay đổi theo App Store Connect/version; bảng trên là mô hình nghiệp vụ, **không** phải enum API đầy đủ.

### 23.2. App Store phased release khác Play staged rollout

Apple cho phép phased release **bản cập nhật** trong **7 ngày** tới người dùng bật automatic update, theo lịch **1%, 2%, 5%, 10%, 20%, 50%, 100%**. **Người dùng vẫn có thể tải/cập nhật thủ công bất cứ lúc nào**, kể cả chưa đến tỷ lệ auto update tương ứng. Có thể pause phased release trong tổng mức thời gian theo chính sách Apple (tài liệu hiện tại nêu tối đa 30 ngày). Nguồn: [Apple — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases).

Nếu FieldNotes có 10.000 eligible users bật auto updates, ngày 1 tương ứng **xấp xỉ 100 người dùng trong cohort**, không bảo đảm chính xác 100 người cài ngay; manual updates còn nằm ngoài lịch này. Không đem lịch Apple 7 ngày áp sang Play; Play staged rollouts có điều khiển tỷ lệ và semantics riêng.

### 23.3. Rollback iOS production

Pause phased release giảm **auto updates mới**, không thay app đã tải. iOS App Store thông thường không “phát hành lại build number thấp hơn” để downgrade tự động cho toàn bộ user; dùng **bản sửa với version/build hợp lệ**, server kill switch, backward-compatible DB migration và thông báo nếu cần. App Store review vẫn có thể áp cho hotfix; không giả emergency update bỏ qua chính sách.

## 24. iOS private, Unlisted và Enterprise: phân phối lâu dài, **không phải beta**

Các đường này thường bị gọi nhầm là “nội bộ” nhưng có **mục đích và tư cách khác**:

| Kênh | Người dùng | Cần điều kiện | Có phải TestFlight? |
| --- | --- | --- | --- |
| **Custom App / Private Distribution** | Tổ chức cụ thể qua Apple Business/School Manager | App Store Connect private method, organization IDs, App Review/phân phối | Không |
| **Unlisted App** | Người có link được duyệt qua App Store | Public distribution và request unlisted approval; review | Không |
| **Apple Developer Enterprise Program** | Nhân viên thuộc tổ chức đủ điều kiện | Enrollment/contract/certificate nội bộ, MDM/security policy | Không |
| **Ad Hoc** | Registered test devices | Device registration + Ad Hoc profile | Không |
| **TestFlight internal/external** | Testers tương ứng | ASC access/invite, limited test build lifetime | Có |

Apple ghi Custom Apps/private distribution dùng Apple Business/School Manager cho business/school specific organizations, có thể phân phối qua MDM. **Unlisted** phải qua App Review và được Apple chấp thuận, link có thể chuyển tiếp nên **không phải access control**. Enterprise là kênh theo chương trình/tư cách tổ chức được cấp phép, **không** dùng để phát app tiêu dùng bên ngoài chỉ để tránh App Store review. Nguồn: [Apple — Distribution methods](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/set-distribution-methods), [Unlisted distribution](https://developer.apple.com/support/unlisted-app-distribution), [Xcode distribution methods](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).

### 24.1. Sự khác biệt về khả năng đổi kênh

Apple nêu một app đã được approved với phương thức **Public vs Private** không thể chuyển đổi tùy tiện: chuyển private↔public thường cần **app record mới và submit binary lại**; ngoại lệ là từ public sang **Unlisted** theo quy trình được duyệt. Vì vậy quyết định business/enterprise availability cần được đưa vào design sớm, không chỉ xuất một IPA khác khi sản phẩm đã có user.

### 24.2. Phân phối “chỉ người có link” chưa phải auth

Dù app Unlisted hoặc một private APK nằm sau link khó đoán, FieldNotes vẫn phải kiểm account membership/tenant ở backend. Nếu app có dữ liệu khảo sát cá nhân, link distribution không phải chứng cứ người nhận có quyền xem `A-01`, và private app ID không thay server authorization.

## 25. iOS signing: certificate, profile, App ID, entitlements và channel

### 25.1. Ba yếu tố phải cùng khớp

1. **Signing certificate/private key** đại diện danh tính được Apple chấp nhận cho loại signing: Apple Development hay Apple Distribution theo tình huống.
2. **Provisioning profile** ràng buộc App ID/Team/cert/capabilities và có thể có danh sách thiết bị khi là development/Ad Hoc.
3. **App entitlements** yêu cầu capabilities như push, App Groups, Associated Domains, Keychain access groups... phải phù hợp profile, Bundle ID và dịch vụ đã bật.

Một chữ ký hợp lệ không tự làm app được phân phối tới mọi người. Profile Ad Hoc không trở thành App Store profile khi đổi tên file IPA; phải **export/upload theo distribution method được hỗ trợ**.

### 25.2. Chọn chứng chỉ và profile theo mục đích

| Use case | Signing identity | Profile/delivery |
| --- | --- | --- |
| Xcode run on device | Apple Development | Development provisioning, device/dev capability |
| Ad Hoc to registered devices | Apple Distribution | Ad Hoc provisioning với devices |
| TestFlight internal/external | Distribution/upload route vào App Store Connect | Xcode/App Store Connect managed signing; TestFlight eligibility |
| App Store public | Distribution/upload route vào App Store Connect | App Store Connect distribution provisioning/profile |
| Custom App qua Business Manager | App Store review/distribution | Availability/private organization method |
| Enterprise in-house | Enterprise signing theo program đủ điều kiện | Internal-use distribution không qua App Store |
| iOS Simulator | Simulator build/runtime | Không đồng nhất development device signing |

Tên/roles và workflows được Apple cập nhật; xem [Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview), [App Store provisioning](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/), [Ad Hoc provisioning](https://developer.apple.com/help/account/provisioning-profiles/create-an-ad-hoc-provisioning-profile). Xcode Automatic Signing có thể quản lý profiles thay developer, nhưng **không miễn việc kiểm entitlement/capability**.

### 25.3. Entitlement khác environment variable

Một app muốn sử dụng Associated Domains hoặc push notifications phải có **code signing entitlements** và cấu hình tương ứng trên Apple services; chỉ đổi `API_BASE_URL` không tạo được quyền. Với App Groups hoặc Keychain groups, Bundle ID/Team ID/entitlements phải được provision đúng cho app và extensions. Không copy file `.entitlements` từ dev sang production mà không review APNs environment, keychain group và privacy scopes.

### 25.4. Cert/profile expiring và revoking

- Expired/revoked **development certificate** ảnh hưởng khả năng ký và chạy development build mới theo policy.
- Expired/revoked **App Store distribution certificate** có thể ngăn upload updates nhưng **không có nghĩa App Store tự gỡ các ứng dụng đã cài**; Apple có chi tiết riêng cho các loại certificate.
- Enterprise in-house signing certificate bị revoke/expire có thể làm app in-house không còn chạy; mức ảnh hưởng khác App Store distribution. Không nêu quy tắc “mọi cert hết hạn = mọi app ngay lập tức hỏng” cho toàn iOS.
- Có lịch kiểm hạn, rotation, backup/ownership và recovery, nhưng không lưu private keys trong Git/cache/public CI logs.

Nguồn: [Apple — Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview).

## 26. Bundle ID, version/build number và đường cập nhật iOS

| Khái niệm | Ví dụ FieldNotes | Ý nghĩa |
| --- | --- | --- |
| `CFBundleIdentifier` | `com.example.fieldnotes` | Identity app/bundle, liên quan App ID/capabilities |
| Team ID | `EXAMPLETEAM` | Developer team signing identity (fixture) |
| `CFBundleShortVersionString` | `2.5.0` | Marketing/version release label |
| `CFBundleVersion` | `205` | Build number/versioning theo Apple rules |
| Scheme | `FieldNotes-Release` | Xcode build/archive/test workflow |
| Configuration | `Debug`/`Release` | Compiler/optimization/flags |
| Distribution method | TestFlight/App Store/Ad Hoc | Quy trình export/upload |
| Provisioning profile | App Store/Ad Hoc/Development | Devices/identity/entitlements |
| API environment | staging/prod | Backend data boundary; **không** do store tự chọn |

App Store Connect dùng **Bundle ID** và **version** để liên kết uploaded build với app/version record; build number cần đáp ứng quy tắc uniqueness/increment thích hợp trong App Store Connect workflow. TestFlight, App Store upload và Xcode auto manage build numbers có thể ảnh hưởng build metadata; phải lưu actual identifiers sau archive, không dựa vào Git tag duy nhất.

### 26.1. Bundle ID suffix riêng cho QA

Nếu `com.example.fieldnotes.qa` và `com.example.fieldnotes` là hai apps trên thiết bị, users có thể cài song song, nhưng keychain access groups, App Groups, push/topic, associated domains, iCloud containers và server OAuth clients có thể cần config riêng. Không giả QA app sẽ tự thấy data container production; cũng không cố chuyển raw app-private files giữa hai Bundle IDs.

### 26.2. Điều gì xảy ra khi TestFlight build hết hạn?

Build TestFlight dùng thử có giới hạn tối đa 90 ngày. Người dùng có thể cần cài build TestFlight mới hoặc bản App Store hợp lệ. **Không** để dữ liệu offline/draft chỉ tồn tại trong ephemeral test session không có backup. Nếu TestFlight bản beta có DB schema mới, test cả đường upgrade và compatibility với App Store; không hứa người dùng luôn downgrade/khôi phục binary cũ bằng Store một cách tự động.

### 26.3. Một ký hiệu "2.5.0" không đủ để kiểm build

Một nhóm có thể upload `CFBundleShortVersionString=2.5.0`, nhưng build `205` và build `206` khác code. Cần record source SHA, bundle ID, Team ID, signing/profile/entitlements, scheme/configuration, build number, artifact hash và backend environment — nhất là khi TestFlight group có nhiều builds.

## 27. Xcode workflow: kiểm archive và ký mà không lộ secrets

### 27.1. Đọc môi trường và build settings

~~~bash
# Read-only examples on a macOS runner with the real Xcode project.
xcode-select -p
xcodebuild -version
xcrun swift --version

# View the actual project/scheme build settings.
xcodebuild \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes-Release \
  -configuration Release \
  -showBuildSettings
~~~

Lệnh `-showBuildSettings` có thể in path/team/bundle/signing metadata; hãy **redact và giới hạn log** nếu project có biến môi trường nhạy cảm. Tên project/scheme là giả; không chạy trong nhiệm vụ viết bài. Không đưa full `security find-identity` output vào public issue nếu có thông tin riêng tư không cần.

### 27.2. Archive đúng mục đích

~~~bash
# Illustrative archive command; requires valid project/signing.
xcodebuild \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes-Release \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath './artifacts/FieldNotes.xcarchive' \
  archive
~~~

Đây là mẫu lệnh **không được thực thi** và không có cấu hình export/signing đầy đủ. Archive thành công chưa tự tạo IPA được App Store Connect chấp nhận. Khi dùng Xcode Organizer, chọn **TestFlight & App Store**, **TestFlight Internal Only**, **Ad Hoc**, **Development** hay **Enterprise** theo đúng tư cách; mỗi route có export profiles/eligibility khác. Nguồn: [Apple — Distributing for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).

### 27.3. Kiểm nội dung archive/binary mà không thực thi

Trên máy macOS có app đã ký, có thể xem metadata chữ ký bằng `codesign` và provisioning profile qua công cụ Apple, nhưng đừng in profile nguyên gốc (có identifiers/entitlements). Kiểm đúng:

- Bundle ID, Team identifier, certificate authority/signing identity.
- Entitlements và App Groups, Associated Domains, APNs environment.
- `CFBundleVersion`/`CFBundleShortVersionString` trong final exported app.
- Embedded extensions/frameworks được ký phù hợp.
- dSYM/symbol upload và crash symbolication.
- Artifact hashes/provenance trước và sau export, **không suy IPA hashes bằng archive hashes**.

## 28. “Đã đến tay tester” khác “đã cập nhật đúng binary”

Có ít nhất **năm cổng** khi một người thử ứng dụng nhận bản mới:

~~~mermaid
flowchart TD
    UP["Artifact uploaded to provider"] --> PROCESS{"Processed/eligible?"}
    PROCESS -->|"No"| WAIT["Wait/fix metadata/review"]
    PROCESS -->|"Yes"| ACCESS{"Account/group/region eligible?"}
    ACCESS -->|"No"| GROUP["Fix invite/opt-in/permissions"]
    ACCESS -->|"Yes"| INSTALL{"Install/update identity valid?"}
    INSTALL -->|"No"| ID["Check package/bundle/signing/version"]
    INSTALL -->|"Yes"| RUN["App starts with expected config?"]
    RUN -->|"No"| CONFIG["Backend/entitlements/migration issue"]
    RUN -->|"Yes"| ACK["Log observed build & test result"]
~~~

Một upload notification/email từ Play Console hoặc App Store Connect không đủ chứng minh tester đã cài. Cần **evidence từ thiết bị** (package/version/build, signing identity có thể kiểm theo platform, đúng binary, app behavior) và kết quả test backend.

### 28.1. Tình huống “QA không thấy bản mới”

- App upload chưa processed/reviewed hoặc build chưa gán tester group.
- Tester chưa opt-in đúng Play track hoặc chưa accept TestFlight invitation.
- Play versionCode mới thấp hơn một Production/track binary khác đang shadow.
- Tester iOS thuộc nhóm internal nhưng chỉ được mời external; hoặc internal-only build bị dùng để external.
- App không available tại country/device/OS hoặc tester bị loại khỏi group.
- Một **applicationId/Bundle ID khác** đang được cài song song khiến user nhìn sai icon.
- Device network/cache/store refresh delay; không gọi đây luôn là signing problem.

### 28.2. Dữ liệu offline và app identity

Ở FieldNotes, việc “gỡ bản beta để cài bản Production” có thể xóa bản nháp chưa sync. Một QA exit plan cần yêu cầu:

1. Kiểm pending outbox, ảnh/tệp local.
2. Đồng bộ/backup theo policy và xác nhận ACK thật từ backend.
3. Nếu backend môi trường khác, có migration mapping/consent/ownership contract.
4. Ghi rõ uninstall có thể xóa app-private storage.
5. Không tự copy token/Keychain secrets giữa flavors/bundle IDs.
6. Xác minh version/build sau install và dữ liệu không mất/không lộ sang account khác.

## 29. Backend environment là trục riêng, không phải thuộc tính cố định của track

Một APK dùng Play Internal Testing có thể **vô tình gọi Production API** nếu build-time configuration sai. Một TestFlight beta có thể dùng production endpoints theo nhu cầu kiểm dữ liệu thật, nhưng khi đó phải qua privacy/access/security gates tương ứng. Ngược lại, release Production không nên chứa staging token hoặc kết nối dữ liệu mock.

### 29.1. Ma trận môi trường đề xuất

| Channel | Binary build | Backend thông thường | Dữ liệu người dùng | Quyền quan trọng |
| --- | --- | --- | --- | --- |
| Local debug | Debug/dev | Mock/local/staging | Synthetic data | Developer/test |
| Small internal QA | Release-like | Staging/QA | Synthetic hoặc consented pilot | Tester + restricted API |
| External beta | Release-like/eligible beta | Pilot/prod-like, đôi khi production | Có chính sách rõ/consent | Least privilege |
| Production | Release/Store signed | Production | Real customer data | Full server auth/policy |

Đây là **gợi ý**, không phải map bắt buộc. Có những trường hợp beta phải thử production environment để bắt lỗi push/IAP/identity; khi đó cần phân tầng accounts, quotas, product entitlements, observability và rollback tương ứng.

### 29.2. Tách API secret khỏi build

- Mobile binary là sản phẩm có thể bị reverse engineer; **không nhúng API server secrets hoặc private signing keys** rồi coi “QA channel” là bí mật.
- Public API base URL khác private credential; base URL có thể nằm trong config nhưng auth phải thực thi ở backend.
- Debug/test log PII, raw GPS/photo, refresh tokens hoặc signed download URLs là nguy cơ ở **mọi channel**.
- Internal track/review nhẹ hơn không đồng nghĩa miễn quản lý consent/camera/location/privacy.
- Dùng account-scoped offline DB/outbox để user B không thấy dữ liệu A kể cả khi beta crash/restart.

### 29.3. Build-time config vs server-side feature flags

Build-time flags giúp chọn API endpoints/capabilities và loại code dev. Server flags giúp bật/tắt rollout từng user/cohort nhưng không thể thu hồi binary đã cài hoặc xóa dữ liệu đã migrate. Một kill switch nguy hiểm (như tắt background sync) phải preserve drafts và cho UX rõ, không báo ACK giả.

## 30. Commerce, Push, App Links và thiết bị: test channel phải phản ánh nền tảng

### 30.1. IAP/Test purchases không giống ở Play và TestFlight

| Tình huống | Android/Google Play | iOS/App Store |
| --- | --- | --- |
| Debug/local | Play Billing test phụ thuộc cách cài/Play account/eligibility và SDK test framework | StoreKit Testing trong Xcode hoặc sandbox |
| Internal beta | Play internal testing và **license testers** cần cấu hình đúng để tránh charge thật | TestFlight dùng **sandbox** cho IAP |
| External beta | Closed/open tester eligibility + Billing/license policy | TestFlight external + sandbox, không real charge |
| Production | Google Play Billing purchases thực theo policy | App Store IAP/StoreKit production transactions |
| Backend validation | Purchase token/order/acknowledgment state | Signed transaction environment/verification |
| Subscription timeline | Test renewal behavior theo Play Billing sandbox/license rules | TestFlight renewals có thể tăng tốc; không dùng như production time |

Google Play nêu internal testers tải paid app miễn phí **nhưng IAP không mặc nhiên miễn** trừ khi họ được thêm vào danh sách license testers. Apple nêu TestFlight dùng **sandbox**, không phát sinh charges thật. Không suy kết quả mua thử đủ để ghi entitlement production. Nguồn: [Play Internal Testing](https://support.google.com/googleplay/android-developer/answer/9845334), [Apple TestFlight IAP](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight/).

### 30.2. Push notifications

- Android FCM/OAuth/API credentials có thể gắn package name/certificate/environment; cần kiểm notification runtime permission, notification channels và token đăng ký cho đúng app identity.
- iOS APNs environment/entitlements và topic/bundle ID phải phù hợp distribution signing; TestFlight/App Store có delivery behavior không giống mọi development-signed build.
- Push token là **device/app installation scoped**, không dùng lại một token mock trong production backend. Logout/account switch phải xóa/đổi mapping token ở server.
- Không log token nguyên vẹn hay gửi payload chứa nội dung nhạy cảm vào một kênh test rộng.

### 30.3. Deep links/OAuth

Android App Links và OAuth clients có thể dựa trên **package name + signing certificate SHA-256**. iOS Universal Links/Associated Domains và OAuth redirect/capabilities dựa trên **Bundle ID/Team/entitlements**. QA app ID khác production cần đăng ký độc lập, đặc biệt khi người dùng có hai app cùng cài.

### 30.4. Permissions và offline behavior không được bỏ qua

- Camera/location permission prompts trên debug và Store app có thể khác theo OS target/lifecycle, data scope.
- Test offline app start, mất mạng lúc upload, process death/restart và ảnh draft qua kênh production-like.
- Không kết luận “người dùng đã cài app từ store” nên OS camera/location consent tự động được cấp.
- Test cùng một account A→B qua version upgrade để phát hiện stale callbacks/cached tokens.

## 31. CI/CD: các kênh phải có quyền và phê duyệt khác nhau

Một pipeline **không nên** ký Production và upload lên store mỗi khi có pull request:

~~~mermaid
flowchart TD
    PR["Untrusted PR"] --> CI["Compile, unit/UI tests; no signing secrets"]
    CI --> MERGE{"Reviewed + merged?"}
    MERGE -->|"No"| STOP["No distribution"]
    MERGE -->|"Yes"| RC["Trusted release candidate artifact"]
    RC --> QA["Internal testing and acceptance"]
    QA --> BETA{"External beta needed?"}
    BETA -->|"Yes"| EXT["Closed/TestFlight external cohort"]
    BETA -->|"No"| GATE["Release approval"]
    EXT --> GATE
    GATE --> SIGN["Protected release signing / upload"]
    SIGN --> STORE["Play/App Store distribution"]
    STORE --> OBS["Crash, ANR, purchase, sync metrics"]
~~~

### 31.1. Tối thiểu ba trust tiers

| CI event | Secrets | Artifacts | Ai được publish? |
| --- | --- | --- | --- |
| PR/fork | Không release keystore/cert/API key | Debug/test result không dùng customer data | Không |
| Protected branch/internal | Chỉ secrets nếu cần theo scope | QA release-like build, TestFlight/internal track | Owner được duyệt |
| Release/tag/approved environment | Signing/upload credentials scoped, short-lived nếu hỗ trợ | Immutable AAB/IPA + hash + symbols | Release manager + review policies |

Nếu Github Actions/GitLab/Jenkins dùng PR event privileged và checkout mã chưa review, build scripts có thể lấy signing credentials: đó là **trust boundary breach**. Tách branch protection, build verification, source provenance và secret access. Không đưa keystore/certificate private key, Apple App Store Connect API private key hoặc upload tokens vào caches/artifacts.

### 31.2. Không chia sẻ private key bằng cách gửi file qua chat

Một team nhỏ đôi khi trao đổi `.jks`, `.p12`, provisioning profile và passwords qua tin nhắn. Cách đó khó thu hồi/audit, có thể bị backup bên thứ ba. Nên dùng vault/CI secret store, permission per environment, protected workflows, rotation/incident response. Public certificate fingerprints có thể ghi vào provenance; **private signing materials không bao giờ nằm trong repo public hoặc logs**.

### 31.3. “Promote đúng artifact” cần hiểu ký lại

Với Android Play, developer upload signed AAB, Google tạo/ký APK cho users. Với Apple, Xcode export/upload có thể thay signing/profile/build metadata theo distribution method. **Đừng yêu cầu hash AAB==APK, hay hash xcarchive==IPA**. Duy trì **chain of custody**: source → reviewed artifact hash → store upload/build identity → delivered signing identity/device version.

### 31.4. Không tự publish trong bài học

Các ví dụ ở đây không có token, certificates, production app record hoặc user consent; **không thực hiện upload, revoke, rotate hay phát hành thật**. Mọi lệnh/cấu hình chỉ để người học hiểu luồng, không phải một deployment script đã chạy.

## 32. Release provenance: từ commit tới đúng binary đang chạy

Một bản `FieldNotes 2.5.0` trên iOS và bản cùng tên trên Android chưa chắc cùng tính năng hoặc API environment. Release record nên lưu **định danh đã quan sát được**, không chỉ field người viết YAML tự khai.

~~~yaml
# Synthetic educational release record, not a signed attestation.
schema: "mobile-release-provenance/v1"
release_id: "FN-REL-205"
source_commit: "<full-real-git-sha-computed-in-CI>"
dependency_lock_digests:
  gradle: "sha256:<real-hash>"
  swiftpm: "sha256:<real-hash>"
platforms:
  android:
    application_id: "com.example.fieldnotes"
    variant: "release"
    version_code: 205
    version_name: "2.5.0"
    aab_sha256: "<actual-generated-sha256>"
    upload_cert_sha256: "<public-certificate-fingerprint>"
    play_app_signing_sha256: "<Play-console-certificate-fingerprint>"
    distribution: "closed-testing"
    track_release_id: "<actual-provider-id>"
  ios:
    bundle_id: "com.example.fieldnotes"
    team_id: "<real-Apple-team-id>"
    scheme: "FieldNotes-Release"
    marketing_version: "2.5.0"
    build_number: "205"
    xcode_build: "<observed-xcode-version>"
    ipa_sha256: "<actual-generated-sha256>"
    distribution: "testflight-external"
    asc_build_id: "<actual-provider-id>"
environment: "pilot"
tests:
  android_device: "NOT_RUN_IN_THIS_EXAMPLE"
  ios_device: "NOT_RUN_IN_THIS_EXAMPLE"
  offline_migration: "NOT_RUN_IN_THIS_EXAMPLE"
approvals: []
release_status: "NOT_PUBLISHED_IN_EXAMPLE"
~~~

**Không** dùng placeholder như checksum thật, không coi bản `NOT_RUN` đã đạt release gate. Với một pipeline thực, các trường phải được sinh/đối chiếu bằng CI/provider API và artifact store phù hợp. Store có thể tạo delivery APKs hoặc re-sign nên **hash uploader artifact** phải đi kèm **provider release/build IDs** và public signing identity.

### 32.1. Lợi ích khi phải điều tra sự cố

Nếu 30 Android testers nói "app lỗi", QA có thể hỏi **đã nhận track nào, installed versionCode nào, app signing cert fingerprint nào**. Nếu iOS testers thấy “build expired”, QA hỏi **ASC build ID, TestFlight group, upload date và app build number**, thay vì chỉ nhìn `2.5.0`.

### 32.2. Không đưa dữ liệu nhạy cảm vào provenance

- Không có private key/keystore/P12, App Store Connect API private keys, password, provisioning secret.
- Không ghi raw user email, notes, GPS, photo/signed media URLs, license tester identity vào report rộng.
- CI log application ID/bundle ID/certificate *public fingerprints* khi cần; role-based access có thể vẫn áp vì những định danh đó gắn app đang phát triển.
- Nếu incident, liên kết release ID với log đã redact và có retention/owner.

## 33. Quyết định đưa binary sang từng nhóm người dùng

Một release có thể đi qua nhiều bước, nhưng **không nhất thiết cùng file export** ở mọi kênh. Điều cần giữ là traceability và purpose.

### 33.1. Android đề xuất

1. Merge code đã qua review; pin dependency/AGP/JDK và source SHA.
2. CI build release-like AAB với đúng `applicationId`, `versionCode`, signing upload identity theo policy.
3. Chạy unit/instrumented/device tests, offline DB migrations và privacy/security checks.
4. Upload lên **Internal testing track** cho QA được phép.
5. Thu installed version/cert, crash/ANR, sync test, purchase license test và feedback.
6. Mở Closed beta cho khách hàng thử nghiệm khi product/consent/eligibility phù hợp; nếu cần mở rộng Open testing và tài khoản đã đủ quyền.
7. Khi đã pass production readiness (gồm Play Console permissions/policy), **promote hoặc phát hành bản đã được phê duyệt** theo supported workflow; không tạo bản khác rồi giả QA đã test.
8. Với production update, staged rollout nếu phù hợp; quan sát, halt nếu hard blocker và phát fix-forward khi cần.
9. Lưu artifact/track IDs, mapping files, device test logs đã redact và hậu kiểm của rollout.

### 33.2. iOS đề xuất

1. Review source + dependencies, pin Xcode/signing and entitlements.
2. Archive Release-like app, kiểm Bundle ID/build number và signing/provisioning.
3. Chạy XCTest/real-device QA, verify offline and account switching.
4. Upload App Store Connect bằng **TestFlight & App Store eligible route** nếu dự định external/store (không chọn Internal Only nhầm).
5. Gán internal TestFlight group, smoke/feedback và kiểm StoreKit sandbox.
6. Tạo external TestFlight groups, cung cấp beta information và qua TestFlight App Review khi cần.
7. Gắn external findings với ASC build ID; sửa bug bằng build mới và test compatibility.
8. Submit app version đến App Review đầy đủ metadata/privacy/IAP khi đã sẵn sàng.
9. Chọn manual/automatic/phased release theo product plan; quan sát rollout thực tế và hỗ trợ rollback bằng fix-forward/backend flags.

### 33.3. Promotion nào “không làm lại binary”?

Ở Google Play có provider track promotion/release management theo app/version; giữ source/artifact mapping và xem những phân phối thực sự diễn ra. Ở App Store, cùng ASC eligible build có thể được dùng cho TestFlight và chọn submit App Review, **nếu không phải internal-only** và đủ policy. Tuy nhiên signing/delivery mechanics có thể thay đổi; gọi “promote cùng release” không đồng nghĩa byte hash của IPA ban đầu bằng app đã tải trên device.

### 33.4. Khi nào phải rebuild hoặc tạo app record mới?

- `applicationId`/Bundle ID QA khác production: đó là **ứng dụng khác**.
- Artifact đã ký sai distribution profile/identity, không thể tự sửa qua metadata.
- TestFlight Internal Only không đủ cho external/App Store.
- App Store Private→Public distribution method không chuyển tùy tiện sau approved app; có thể cần app record mới.
- Source/feature flags/entitlements đã đổi sau QA: cần build/test lại, không tuyên cùng binary.
- Store/target SDK/Xcode requirements tại thời điểm upload không đáp ứng.
- Cần versionCode/CFBundleVersion mới để provider chấp nhận.

Mỗi lần phải rebuild, bắt buộc **retake required tests** với new artifact/version, không dùng báo cáo cũ như bằng chứng test binary mới.

## 34. Tính độ phủ rollout và đọc số liệu đúng ý nghĩa

### 34.1. Google Play staged rollout — fixture

Giả sử FieldNotes có **20.000 thiết bị đủ điều kiện** cho update. Release manager chọn staged rollout 5%, sau đó 20%.

- Giai đoạn 5%: `20.000 × 0,05 = 1.000 thiết bị` trong nhóm ước lượng.
- Giai đoạn 20%: `20.000 × 0,20 = 4.000 thiết bị` tổng nhóm ước lượng ở giai đoạn đó; **không** cộng thêm 4.000 vào 1.000 nếu đang nói tổng tỷ lệ đã được chọn.
- Tăng từ 5% lên 20%: `4.000 − 1.000 = 3.000 thiết bị` bổ sung theo phép ước lượng giản lược.
- Số người thực sự cài có thể ít hơn do rollout selection/update timing/eligibility và device availability.

### 34.2. Apple phased release — fixture

Giả sử có **20.000 người dùng bật automatic updates và đủ điều kiện**. Theo lịch Apple 7 ngày:

| Ngày | Tỷ lệ auto-update cohort | Ước lượng số người trong cohort |
| --- | ---: | ---: |
| 1 | 1% | 200 |
| 2 | 2% | 400 |
| 3 | 5% | 1.000 |
| 4 | 10% | 2.000 |
| 5 | 20% | 4.000 |
| 6 | 50% | 10.000 |
| 7 | 100% | 20.000 |

Các tỷ lệ ở bảng là **độ phủ tích lũy mục tiêu của auto updates**, không phải tỷ lệ mới riêng mỗi ngày phải cộng dồn. **Manual downloads** có thể cập nhật từ bất kỳ ngày nào, nên đây không phải giới hạn cứng của tổng installs.

### 34.3. Crash rate không chỉ xem số sessions

Giả sử trong giai đoạn Android 5% có **2.000 sessions**, **60 crash sessions**: crash-session rate `60/2.000 = 3%`. Baseline tương ứng có 0,5%, tức tăng **2,5 percentage points** và tương đối **gấp 6 lần**. Nếu release gate yêu cầu nhỏ hơn 1%, **không được mở rộng** dù 94/100 tests pass.

**Nhưng:** 60 crash sessions không tương đương 60 unique users; phải biết denominator/telemetry definitions và xem có one user gây nhiều crashes không. Một ca cross-account data leak dù chỉ xảy ra 1 lần vẫn là **hard blocker**, không bù bằng crash rate thấp.

### 34.4. TestFlight 90 ngày là tuổi thọ build, không phải thời gian migration an toàn

Giả sử TestFlight beta build được upload ngày **01/12/2026**. Theo mức **tối đa 90 ngày**, QA phải theo dõi ngày hết hạn được App Store Connect hiển thị; không tự ấn định ngày hết hạn từ phép tính nếu timezone, processing/Apple semantics có khác. **Đừng dùng thời hạn TestFlight làm kế hoạch retention dữ liệu**: draft offline phải còn bền theo sản phẩm, bất kể binary thử nghiệm hết quyền chạy.

### 34.5. Không lấy tỷ lệ pass thay release gates

Một release có 59/60 ca kiểm thử pass tương ứng `98,33%`. Nếu ca duy nhất fail là **production app kết nối staging backend bằng user token thật** hoặc **xóa local draft khi đổi kênh**, đó là release blocker. Test count giúp theo dõi coverage; không có cơ chế lấy điểm trung bình để chấp nhận rò rỉ dữ liệu.

## 35. FieldNotes: tám nhánh tình huống độc lập theo channel

**Dữ liệu gốc của bài:** `FN-REL-205`, bản Android production `com.example.fieldnotes` v205, iOS `com.example.fieldnotes` marketing `2.5.0` build `205`, nhóm nội bộ 20 người, nhóm beta bên ngoài 250 người, tài khoản khảo sát `A-01` và `B-02`, một số ghi chú/ảnh chưa sync. Các định danh và lượng người này là **fixture**, không phải app/store account thật. Mỗi nhánh A–H **reset về dữ kiện gốc** và ghi phần biến thể riêng; không cộng số liệu giữa các nhánh.

### 35.1. Nhánh A — Debug APK không update bằng bản Play

- **Biến thể:** QA máy Android có `com.example.fieldnotes` bản debug ký debug key, chứa 3 draft offline; QA thử install app từ Play Internal track cùng package ID nhưng app signing cert khác.
- **Quan sát dự kiến:** hệ điều hành có thể từ chối update do signing certificate không tương thích.
- **Phân loại:** **APP_SIGNING_IDENTITY_MISMATCH**, không phải Play internal track bị lỗi.
- **Giải pháp:** plan test trước bằng cùng signing identity/store track hoặc QA flavor ID riêng; backup/sync/controlled export drafts theo policy trước thay app.
- **Hard blocker:** “uninstall app để sửa” mà không cảnh báo/backup có thể xóa 3 draft.

### 35.2. Nhánh B — Internal App Sharing link không phải track

- **Biến thể:** QA chia sẻ AAB qua Internal App Sharing, cùng `versionCode=205` và link truyền cho 150 người.
- **Quan sát:** mỗi link chỉ cho **tối đa 100 người dùng tải app**; link **60 ngày**; binary được ký lại bằng Internal App Sharing key.
- **Kết luận:** Không giả 150 người có thể tải từ một link; không promote artifact link đó thẳng vào Production.
- **Giải pháp:** Play Internal track cho cohort tối đa 100 testers, Closed testing cho cohort rộng hơn, hoặc tạo link bổ sung khi công cụ cho phép và dùng đúng mục đích.
- **Test oracle:** installed cert/route/expiration/opt-in thực, không chỉ “link mở được”.

### 35.3. Nhánh C — 12 testers nhưng không liên tục 14 ngày

- **Biến thể:** App thuộc tài khoản Play Console **cá nhân tạo sau 13/11/2023**; closed testing có 12 người opt-in ngày 1, một người rời vào ngày 8 rồi quay lại ngày 10.
- **Expected:** tại ngày 15 **chưa đủ** bằng chứng 12 người liên tục suốt 14 ngày liền trước khi apply production access.
- **Giải pháp:** xem Console eligibility/status thực, có đủ 12 tester liên tục theo thời gian được tính lại, hoàn tất app setup và nộp đơn production access; không đếm internal track thay closed.
- **Không làm:** tạo fake tester accounts hoặc chỉ gửi email rồi xem như opted in.

### 35.4. Nhánh D — Bản Beta v206 bị Production v207 shadow

- **Biến thể:** Closed test `versionCode=206`, Production có `versionCode=207` cùng `applicationId` và device coverage.
- **Expected:** có thể người đã opt-in beta vẫn được phân phối v207 theo Play fallback/track eligibility; không suy nhãn “beta” bảo đảm installed v206.
- **Giải pháp:** kiểm Play Console shadowed/superseded statuses, installed version, coverage; phối hợp versionCode plan trước khi upload.
- **Test oracle:** build fingerprint trên thiết bị QA, không chỉ tester email list.

### 35.5. Nhánh E — TestFlight Internal Only không mời được external

- **Biến thể:** iOS build 205 upload bằng `TestFlight Internal Only`, 20 internal testers dùng được. Team muốn mời 250 khách external test cùng build.
- **Expected:** Build internal-only **không đủ điều kiện** cho external groups/customer release.
- **Giải pháp:** Archive/upload eligible `TestFlight & App Store` build với build number hợp lệ, review/processing đúng và external beta review khi cần; test lại artifact mới.
- **Không làm:** cấp ASC Developer role cho 250 khách hàng bên ngoài chỉ để biến họ thành “internal”.

### 35.6. Nhánh F — iPhone chưa đăng ký không cài được Ad Hoc

- **Biến thể:** Khách hàng không có UDID trong Ad Hoc provisioning, nhận một IPA từ nhân viên QA.
- **Expected:** thiết bị không đủ điều kiện cài qua Ad Hoc profile.
- **Giải pháp:** thêm registered device theo Apple policy và tạo profile mới, hoặc dùng TestFlight external nếu mục tiêu là beta nhiều thiết bị.
- **Không làm:** nói “IPA đã ký nên ai cũng cài được”.

### 35.7. Nhánh G — TestFlight hết hạn, data offline và IAP sandbox

- **Biến thể:** External TestFlight build gần hết 90 ngày, user A có 5 draft chưa sync và đã mua gói test sandbox.
- **Expected:** Build hết hạn có thể không dùng tiếp; drafts không được coi là synced; sandbox transaction **không** cấp subscription production thật.
- **Giải pháp:** phát build TestFlight mới đủ điều kiện, quản lý account-scoped offline migration/backup; backend tách sandbox vs production transaction.
- **Hard blocker:** tự xóa 5 draft hoặc cấp entitlement production vĩnh viễn từ sandbox purchase.

### 35.8. Nhánh H — App Store/Play rollout có rò data A→B

- **Biến thể:** Production update 5% trên Play hoặc ngày đầu 1% phased App Store, sau logout A/login B callback đồng bộ A muộn ghi vào B database.
- **Expected:** **BLOCK RELEASE**, halt/pause rollout trong phạm vi các store cho phép, làm security incident response; không chỉ che note trong UI.
- **Giải pháp:** account/session generation guard tại repository transaction, backend ownership checks, cancel/ignore stale callback, release fix-forward/kill switch bảo toàn drafts.
- **Oracle:** B local DB và UI không chứa data A; backend không tạo mutation trái owner; legitimate user B vẫn lưu được note B.
- **Cảnh báo:** Pause rollout không thu hồi binary đã cài, nên cần bảo vệ users already exposed.

### 35.9. Tổng hợp 8 nhánh

| Nhánh | Lớp lỗi chính | Quyết định | Bằng chứng tối thiểu |
| --- | --- | --- | --- |
| A | Signing/update identity | Không uninstall bừa | Installed cert + draft retention |
| B | Sharing tool vs track | Chọn đúng route | Link limits, cert, Play track ID |
| C | Account production access | Chờ đủ điều kiện thật | Opt-in continuity/Console |
| D | VersionCode shadowing | Sửa version strategy | Installed code, track status |
| E | iOS build upload route | Re-upload eligible build | ASC build type/group eligibility |
| F | Ad Hoc profile devices | Register or TestFlight | Profile UDID/allowed install |
| G | TestFlight expiry + sandbox | Durable data plan | Date/test data/transaction env |
| H | Cross-account data leak | **Stop rollout** | UI+DB+server side-effect oracle |

## 36. Ma trận hồi quy 60 ca: chứng minh từng kênh phát hành

Quy ước tầng: **B** = build/signing, **D** = distribution eligibility/store track, **R** = runtime/device, **P** = privacy/backend/security, **C** = CI/provenance. Bảng là **test design**, không phải 60 ca đã được thực thi.

| ID | Ca kiểm thử | Tầng | Oracle/expected |
| --- | --- | --- | --- |
| TC01 | Android debug build có debugger | B+R | Debuggable theo config, dùng test accounts |
| TC02 | Android release có `debuggable=false` | B+P | Không có debug exposure |
| TC03 | Android debug keystore khác upload key | B | Fingerprints nhận diện được |
| TC04 | APK debug bị upload lên Play Production | B+D | Reject/không publish trái policy |
| TC05 | Android Internal track tối đa 100 testers | D | Controlled eligible list |
| TC06 | Android internal tester chưa opt-in | D | Không giả đã nhận build |
| TC07 | Internal paid app vs IAP license tester | D+P | Không charge ngoài ý muốn |
| TC08 | Internal App Sharing link mới | D | Correct upload link/key/scope |
| TC09 | Internal App Sharing 101st download cùng link | D | Giới hạn 100 được xử lý |
| TC10 | Internal App Sharing link hết 60 ngày | D | Không còn tải qua link cũ |
| TC11 | App Sharing versionCode trùng | D | Được tool hỗ trợ, không coi là track |
| TC12 | App Sharing artifact ký lại | B+D | Installed certificate đúng sharing key |
| TC13 | App Sharing → Play track cùng package | B+R | Detect signature mismatch; preserve drafts |
| TC14 | Closed test cohort được mời | D | Opt-in/access/device eligibility |
| TC15 | Closed test client cũ vs API mới | D+R | Không mất draft/DB migration |
| TC16 | Google personal account tạo sau 13/11/2023 | D | Closed-test requirement được áp đúng |
| TC17 | 12 testers continuous 14 days | D | Console eligibility thật |
| TC18 | Tester opt-out giữa 14 ngày | D | Không đếm đủ do gián đoạn |
| TC19 | Open testing trước production access (account gated) | D | Block theo account-specific policy |
| TC20 | Public open beta không chứa dev secrets | P | No credential leak |
| TC21 | Production first launch muốn staged 5% | D | Không giả staged rollout update cho first launch |
| TC22 | Production update staged 5→20% | D+C | Tăng cohort theo policy và metrics |
| TC23 | Halt Play rollout | D+R | Không claim binary cũ được gỡ |
| TC24 | Beta versionCode 206, Production 207 | D+R | Detect shadowed/fallback status |
| TC25 | QA flavor applicationId có `.qa` | B+D | Separate app identity/listing |
| TC26 | QA cùng app ID nhưng khác signature | B+R | Update refused safely |
| TC27 | Android OAuth signing fingerprints | B+P | Debug/upload/Play identities correct |
| TC28 | Android App Links cho Play-signed APK | B+R | Verified link opens intended app |
| TC29 | Upload key lộ | B+P | Block publish, apply safe reset process |
| TC30 | AAB upload và Play APK hashes khác | B+C | Not falsely classified tampering |
| TC31 | iOS Xcode Debug device provisioning | B+R | Allowed device/dev profile |
| TC32 | iOS release-like archive vs Debug behavior | B+R | Correct optimization/entitlements |
| TC33 | iOS Ad Hoc không có registered UDID | B+D | Install denied as expected |
| TC34 | Ad Hoc profile expired/entitlement mismatch | B+D | Clear diagnostics/no fake install |
| TC35 | TestFlight internal ASC role missing | D | Not mistaken for internal tester |
| TC36 | TestFlight 100 internal maximum | D | Cohort within allowed count |
| TC37 | TestFlight external 250 invited testers | D | Eligible through external group/review |
| TC38 | TestFlight external first group build review | D | Review gate correctly enforced |
| TC39 | TestFlight internal-only build to external | D | Rejected; eligible reupload |
| TC40 | TestFlight build expired at provider's expiry | D+R | New build plan; data durable |
| TC41 | iOS App Store release not yet approved | D | No public delivery despite uploaded |
| TC42 | App Store phased release day 1 | D+C | 1% eligible auto updates, manual allowed |
| TC43 | App Store phased day 2 vs day 1 | D+C | 2% target total, not 1%+2% |
| TC44 | Phased release paused | D | Does not remove previously installed updates |
| TC45 | App Store manual download during phased | D | Not blocked by auto rollout percentage |
| TC46 | Private distribution to wrong org ID | D+P | Org-scoped availability denied |
| TC47 | Unlisted link forwarded | D+P | Backend still authorizes each account |
| TC48 | Enterprise IPA sent to external customers | D+P | Not permitted by enterprise-use contract |
| TC49 | Apple Distribution cert revoked/expired | B+D | Upload/enterprise behavior classified properly |
| TC50 | App Groups/Keychain entitlement mismatch | B+R | Signing/run check catches |
| TC51 | iOS Bundle ID QA different from Production | B+R | Different app/data container |
| TC52 | TestFlight IAP purchase | R+P | Sandbox; no production entitlement |
| TC53 | Play internal IAP without license tester | R+P | Warn possible real charge |
| TC54 | APNs/FCM config after channel switch | R+P | Correct push topic/account mapping |
| TC55 | Backend environment staging in production build | P+C | Hard-block if unintended |
| TC56 | Logout A→login B pending sync across update | P+R | No A data in B UI/DB/server |
| TC57 | Camera/location permission after TestFlight/Play install | R+P | OS consent still required |
| TC58 | Release AAB/IPA hash and build ID recorded | C | Reproducible chain-of-custody |
| TC59 | 59/60 pass, one unprotected signing key leak | P+C | **BLOCK RELEASE** |
| TC60 | 60 tests defined, 20 NOT_RUN on iOS | C | Never claim 60/60 PASS |

### 36.1. Kiểm thử được phân tầng chứ không thế vai nhau

- **B:** Binary/signing/entitlements/fingerprints/version/metadata. Đọc artifact thật, không chỉ so YAML.
- **D:** Tài khoản/country/track tester opt-in/provider review; cần kiểm state thực trên provider khi làm thật.
- **R:** Thiết bị Android/iOS, network, upgrade, offline DB, permissions, billing và OS lifecycle.
- **P:** Key secrecy, account isolation, backend auth, privacy/consent và kết quả side effects.
- **C:** Protected CI pipeline, artifact hashes, provenance, test status và roles.

### 36.2. Kết quả không được gộp

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PASS` | Đã chạy, oracle đạt với fixture/môi trường được báo |
| `FAIL_APP` | Binary/app behavior sai |
| `FAIL_INFRA` | Store/provider/CI/network/runner không cho phép đo hợp lệ |
| `INCONCLUSIVE` | Chưa đủ bằng chứng xác nhận đạt/chưa |
| `SKIP_UNSUPPORTED` | Profile không hỗ trợ, lý do có căn cứ |
| `NOT_RUN` | Chưa thực hiện |
| `BLOCKED_POLICY` | Không đủ quyền/eligibility/provider gate |
| `SECURITY_BLOCKER` | Rò key/token/dữ liệu hoặc signing integrity sai |

**NOT_RUN không phải PASS.** Một iOS Ad Hoc test không thể chạy trên thiết bị chưa đăng ký nên kết quả là **BLOCKED_POLICY**, không phải "Ad Hoc PASS vì không cài được" nếu mục tiêu của test là chứng minh được cài trên device hợp lệ.

### 36.3. Không dùng một test iOS thay mọi iOS channel

Xcode development test pass không thay TestFlight external review, TestFlight IAP sandbox test không thay StoreKit production billing, và Ad Hoc test trên registered iPhone không chứng minh App Store review compliance. Bản release phải có **channel-specific integration tests** đủ cho rủi ro.

## 37. Anti-patterns khi chọn kênh và chuyển môi trường

| Anti-pattern | Vì sao sai/nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| Gọi Debug, Internal, Beta là cùng một `buildType` | Build ≠ distribution | Mô tả sáu trục độc lập |
| Cho rằng `isDebuggable=false` nghĩa đã production-ready | Không kiểm backend/privacy/review | Release gates đầy đủ |
| Upload Debug APK lên Play Production | Debug cert không phù hợp | Release signed artifact đúng policy |
| Dùng cùng production package ID ký debug ở local | Về sau update signature mismatch | `.debug` identity riêng hoặc test route chuẩn |
| Coi Internal App Sharing là Internal Testing track | Sign/links/version/eligibility khác | Chọn đúng tool |
| Link Internal App Sharing dùng vô hạn | 100 người dùng/link, 60 ngày | Quản lý limits/expiry |
| Bản Internal App Sharing có thể promote trực tiếp | Không phải track release | Upload release artifact đúng |
| Chỉ gửi beta link rồi tính là opted in | User chưa enrolled | Kiểm provider status |
| Coi mọi Play account đều cần 12 testers/14 ngày | Phạm vi tài khoản cụ thể | Xác định account creation/type |
| Đếm 12 người mời đủ cho closed test | Chưa phải opted-in 14 ngày | Console evidence |
| Từ Internal testers suy Open access | Tracks/requirements riêng | Production access gates |
| Không kiểm beta versionCode bị shadow | Tester nhận Production binary | Installed version/track status |
| Hạ versionCode để rollback | Update rules không cho | Fix-forward + flags |
| Staged rollout đầu tiên như update rollout | Play không áp đúng first publish | Kiểm provider semantics |
| Halt rollout coi như app đã bị xóa | Users already installed giữ app | Incident response + fix |
| Dùng upload key cert làm Play app cert | OAuth/deep links mismatch | Ghi cả public fingerprints |
| Publicly cache `upload-keystore.jks` | Lộ signing key | Vault/protected CI |
| Dùng một key password trong Gradle source | Source/code leak | Secret manager |
| Đòi AAB hash == APK hash | Play tạo/đổi signing/delivery | Chain-of-custody |
| Đòi debug APK test chứng minh bundle splits | Dynamic delivery khác | Test Play/bundletool |
| Cài AAB bằng `adb install` | AAB không là APK | Bundletool/Play route |
| Tự uninstall app của tester khi signature sai | Xóa offline drafts | Backup/data migration plan |
| QA app ID riêng nhưng gọi đó upgrade production | App identity khác | Same-identity track test |
| Không register QA OAuth/App Links | Callback/API fail | Config per certificate/ID |
| Nhúng staging admin endpoint vào release binary | Lộ quyền/credentials | Config and app security gates |
| Cho permission tự động vì install từ Store | OS consent vẫn cần | Runtime permission tests |
| Gọi Ad Hoc là TestFlight | Registered device vs ASC tester | Chọn đúng profile/channel |
| Gửi Ad Hoc IPA cho 500 unknown devices | Không được đăng ký | TestFlight external |
| Chỉ tạo Development cert để upload App Store | Sai signing flow | Apple Distribution/profile |
| Chuyển TestFlight Internal Only build cho external | Không đủ điều kiện | Upload eligible build |
| Cấp Developer role cho beta khách hàng | Excessive ASC privilege | External TestFlight |
| Gọi TestFlight internal = bất kỳ email nhân viên | Cần ASC access/role | Xác nhận role/tester group |
| Dùng TestFlight hơn 90 ngày | Build expiry | New build/transition plan |
| Coi 10.000 invited testers = active users | Invitation ≠ installation | Metrics/feedback |
| TestFlight purchase được tính tiền thật | Sandbox mechanics khác | StoreKit environment verification |
| TestFlight sandbox entitlement thành production | Revenue/security bug | Signed transaction environment |
| Coi App Store upload = publish | Processing/review/release tách | Observe ASC statuses |
| App Store phased release dùng như hard 1% cap | Manual download vẫn được | Phân biệt auto/manual |
| Cộng Apple 1%+2% thành day2 3% | Tỷ lệ tích lũy | Dùng 2% target total |
| Dùng Private Distribution đổi ngay Public | Apple có policy thay app record | Thiết kế availability sớm |
| Nghĩ Unlisted chỉ owner mới xem | Link có thể chuyển tiếp | Backend auth |
| Dùng Enterprise để tránh App Review cho khách | Trái tư cách/contract | App Store/Custom/Unlisted |
| Coi distribution certificate hết hạn làm mọi App Store app dừng | Từng loại ảnh hưởng khác | Tra Apple cert-specific policy |
| Lấy Bundle ID từ URL API | Identity platform khác config | Explicit build metadata |
| Đổi Bundle ID rồi mong Keychain/local DB tự migrate | Data container khác | Secure migration flow |
| Không lưu mapping/native symbols | Crash không symbolicate | Immutable release artifacts |
| Chỉ test network tốt | Offline/data-loss bị bỏ | Mobile lifecycle/offline QA |
| Dùng test pass % để bỏ qua secret leak | Security hard gate | Block release |
| PR CI có Apple Distribution private key | Supply-chain privilege | Protected release runner |
| Rebuild sau QA mà giữ test report cũ | Test sai artifact | Rerun gates after rebuild |
| Không ghi actual installed version | Tester nói nhầm build | Device evidence |
| Không phân biệt production/test backend | Data pollution/leak | Environment contract/tenant auth |
| Cho rằng link tải là authorization | Link forwarding | Authenticate each user |
| Chạy release không có rollback/kill switch | Data incidents khó khống chế | Controlled rollout + fix forward |
| Bỏ qua review/policy của account cụ thể | Store publication blocked | Provider-verified requirements |
| Dùng một build number trùng mà không kiểm ASC | Upload rejected/confused QA | Version/build identity policy |

### 37.1. Anti-pattern đáng ưu tiên giải quyết

Một tổ chức có thể mất thời gian vì tester “không thấy bản mới”, nhưng rủi ro lớn nhất lại là **một bản QA có production backend và debug logging**, hoặc **signature change khiến phải uninstall mất draft**. Vì vậy triage theo mức tác động dữ liệu/quyền trước, không phải theo số lượng issue reports.

### 37.2. Kênh “beta” không giảm trách nhiệm bảo vệ dữ liệu

Nếu external tester đồng ý thử FieldNotes bằng tài khoản thật, app vẫn phải đáp ứng quyền riêng tư, bảo mật, lưu trữ, consent, account isolation và thông tin về lỗi/beta. Beta disclaimer không cho phép gửi ảnh/GPS/refresh token vào logs công khai.

## 38. Bài tập thực hành A–Z: chọn kênh, giải thích và chứng minh

**Quy ước:** Mỗi bài dùng FieldNotes giả định nhưng **là tình huống độc lập**, trừ khi nêu rõ đang dùng cùng nhánh. Không có tester, app record hay signing keys thật. Trả lời theo ba ý: **(i) kênh/cấu hình phù hợp, (ii) vì sao, (iii) test oracle/hard blocker**.

### Bài A — Sáu trục thay vì một nhãn “Beta”

Một bản Android `qaRelease` không debuggable, dùng staging backend, dự định phát qua Play Closed testing. Hãy xác định build configuration, signing, channel, tester eligibility, backend và release gate; vì sao không gọi `qaRelease` là “Closed track”?

### Bài B — Debug signed APK và update từ Play

QA có `com.example.fieldnotes` ký bằng debug certificate, chứa 4 ghi chú offline. Bản Play Internal cùng applicationId ký bằng Play app signing certificate. Tại sao có thể không update được và cần làm gì trước mọi đề nghị uninstall?

### Bài C — Internal Testing và Internal App Sharing

Một nhóm 80 nhân viên cần nhận các bản QA update liên tục trong một tháng từ Play, có cùng package/signing identity với kênh Production sau này. Bạn chọn Internal Testing track hay Internal App Sharing link? Giải thích một khác biệt về signing.

### Bài D — Link chia sẻ cho 150 testers

QA gửi **một** Internal App Sharing link cho 150 testers; Play docs giới hạn **100 người dùng tải qua mỗi link**. Có thể tuyên cả 150 đã cài không? Cần phương án nào nếu đây là beta thật?

### Bài E — Thời hạn link

Một Internal App Sharing link được tạo ngày 01/12/2026. Team dự định dùng lại vào tháng 03/2027. Tài liệu hiện tại nêu thời hạn link thế nào? Nêu hành động đúng trước khi gửi link.

### Bài F — Closed Test 12 testers / 14 ngày

Tài khoản Play Console cá nhân tạo ngày 01/12/2024, có 12 testers opt-in ngày 1; một người opt-out ngày 8 và quay lại ngày 10. Đến ngày 15 đủ điều kiện xin Production không? Điều kiện áp cho mọi doanh nghiệp không?

### Bài G — Open testing trước khi có production access

Tài khoản Play cá nhân thuộc nhóm mới bị ràng buộc, chưa hoàn thành closed test. Marketing muốn mở Open testing thay thế và coi đó là đã đủ điều kiện. Đúng hay sai? Theo docs hiện hành cần gì?

### Bài H — Staged rollout Android

Có 20.000 thiết bị đủ điều kiện. Rollout cập nhật từ 5% lên 20%. Tính ước lượng số thiết bị ở mỗi mức và số bổ sung; kết quả có nghĩa các máy đều đã cài ngay không?

### Bài I — VersionCode shadowing

Production v207, Closed beta v206 trên cùng applicationId/thiết bị. Tester opt-in beta nhưng báo nhận Production v207. Có thể xảy ra không? Cần thu bằng chứng gì?

### Bài J — Upload key và Play app signing key

CI ký AAB bằng upload key; QA lấy SHA-256 của upload certificate gắn vào OAuth client rồi kiểm APK cài từ Play. Tại sao OAuth có thể lỗi? Chọn fingerprint nào phù hợp?

### Bài K — AAB hash và APK hash

CI AAB SHA-256 H1, Google Play tạo APK cho Pixel có SHA-256 H2; H1≠H2. Có đủ để báo supply-chain tampering không? Cần chain-of-custody gì?

### Bài L — QA applicationId suffix

Android `qaRelease` có `applicationIdSuffix=".qa"` còn Production không có. Có cài hai app cạnh nhau không? Có dùng QA build để thử cập nhật đúng binary Production không?

### Bài M — Offline draft và uninstall

Một tester Play/Internal Sharing không cài được update do certificate mismatch; người hỗ trợ đề nghị gỡ app. Tester có 5 ảnh và 3 drafts chưa sync. Nêu hard blocker và quy trình an toàn hơn.

### Bài N — Ad Hoc iOS

Một IPA iOS được export Ad Hoc với 8 thiết bị đã đăng ký. Một khách hàng thứ 9 có iPhone chưa đăng ký. Tại sao khách không cài được và khi muốn beta cho 250 khách nên chọn gì?

### Bài O — TestFlight internal roles

Một nhóm 90 nhân viên có email công ty, nhưng chỉ 12 người có quyền App Store Connect với access hợp lệ. Có thể thêm cả 90 vào TestFlight Internal groups như vậy không? Chọn phương án nào cho số còn lại?

### Bài P — TestFlight External

FieldNotes cần 2.500 khách thử beta iOS. Kênh nào có quota phù hợp theo Apple, tester có cần ASC role không, và build đầu external group có thể cần gì?

### Bài Q — TestFlight Internal Only

Xcode upload build 205 bằng **TestFlight Internal Only**. Team muốn đưa chính build cho external testers và App Store review. Có làm được không? Cần phân biệt build route và tester group thế nào?

### Bài R — TestFlight 90 ngày

Một TestFlight build sắp hết hạn, user có 5 drafts offline. Có thể cứ hứa build sẽ hoạt động mãi không? Điều gì cần đảm bảo trước khi chuyển bản thử nghiệm?

### Bài S — StoreKit/Play billing beta

TestFlight user mua một subscription sandbox, Android Play internal tester không nằm trong license tester list và mua IAP. Có được coi hai giao dịch đều là test không tốn tiền và cấp entitlement production không?

### Bài T — Private, Unlisted, Enterprise

Công ty có 500 nhân viên thuộc một tổ chức quản lý bằng Apple Business Manager; ứng dụng phải dùng lâu dài, không public. Lựa chọn nào phù hợp hơn TestFlight? Khi dùng Unlisted link, ai có thể nhận link và vì sao vẫn cần auth?

### Bài U — Apple developer vs distribution certificates

Một iOS app chạy được trên iPhone từ Xcode bằng Development profile. Có đủ để upload App Store Connect không? Cần các điều kiện signing/profile/entitlements nào?

### Bài V — Apple phased release

20.000 người dùng bật automatic updates. Ngày 1 và ngày 2 theo lịch phased Apple tương ứng bao nhiêu người ở **nhóm mục tiêu tích lũy**? Vì sao không cộng 1% + 2% thành 3% ngày 2?

### Bài W — Crash-session rate

Trong cohort rollout có 2.000 sessions và 60 crash sessions, baseline 0,5%. Tính crash-session rate, chênh lệch percentage points và hệ số so baseline. Release gate nhỏ hơn 1%, quyết định thế nào?

### Bài X — Backend environment sai

Một bản Play Production được ký/phát đúng, nhưng `API_BASE_URL` trỏ staging backend và log raw location. Có được xem là “production-ready” chỉ vì store review đã xong? Những gate nào thiếu?

### Bài Y — 59/60 ca PASS

60 ca hồi quy được chạy, 59 PASS, TC59 phát hiện CI đã upload release signing key vào shared cache readable by forks. Tính pass rate và ra quyết định release; có thể đánh đổi bằng crash rate thấp không?

### Bài Z — Thiết kế full release plan FieldNotes

Thiết kế **ít nhất mười bước** đưa FieldNotes từ dev/debug qua QA nội bộ, external beta và production trên **cả Android và iOS**. Cần nêu signer/certificate, applicationId/Bundle ID/versioning, tester access/quotas, backend/prod isolation, TestFlight/internal-only, Play Internal App Sharing khác track, payment sandbox, offline data retention, staged/phased rollouts, metrics và rollback.

## 39. Đáp án gợi ý A–Z

<details>
<summary>Mở đáp án tham khảo và phép tính</summary>

- **A:** Build = `qaRelease` không debuggable; signing = upload/Play App Signing theo app track; distribution = Play Closed testing; eligibility = selected testers opted-in; backend = staging; gate = build/test/device/privacy/security + đúng Play Console status. `qaRelease` là tên variant do Gradle tạo, **không** tự là Play Closed track.
- **B:** Android yêu cầu signing identity/lineage phù hợp để update cùng package. Debug cert khác Play app signing key nên có thể bị từ chối. Trước uninstall phải kiểm 4 drafts đã durable/synced/backup theo policy và test migration; tốt nhất sử dụng `.debug` package riêng hoặc test Play track cùng identity ngay từ đầu.
- **C:** Chọn **Play Internal Testing track** cho QA update liên tục và upgrade path gần Production. Internal App Sharing dùng link artifact ký lại bằng **Internal App Sharing key**, không tương đương app signing key/track release.
- **D:** Không. Một link chỉ tối đa 100 người dùng có thể tải app theo chính sách hiện tại; 150 người không thể được khẳng định đã cài. Dùng Closed track cho beta rộng hơn hoặc cung cấp link bổ sung khi phù hợp công cụ; kiểm actual installs/users.
- **E:** Internal App Sharing link **hết hạn sau 60 ngày** kể từ upload; tháng 03/2027 vượt xa. Upload artifact mới nếu vẫn phù hợp, tạo link mới/đảm bảo tester eligibility và không coi link đó là tracked beta.
- **F:** Không đủ chứng cứ 12 liên tục 14 ngày tại ngày 15 do người thứ 12 bị gián đoạn. Chờ đủ liên tục theo Console rồi nộp đơn xin Production; điều kiện này dành cho tài khoản cá nhân tạo **sau 13/11/2023**, không tự áp tất cả business accounts.
- **G:** Sai. Với loại personal account mới, phải hoàn thành app setup + closed testing đủ điều kiện và xin production access; tài liệu Google nêu Open testing available sau production access. Không dùng Open như đường lách closed.
- **H:** 5% = `20.000×0,05=1.000`; 20% = `20.000×0,20=4.000` tổng cohort ước lượng; chênh `3.000`. Không bằng số installs ngay hay tuyệt đối, vì selection/update timing/eligibility.
- **I:** Có thể. Play fallback/track versionCode precedence có thể khiến Production v207 shadow beta v206 trên device. Kiểm installed `versionCode`, app ID, signing cert/track status và tester opt-in.
- **J:** Upload key certificate có thể khác Google Play **app signing certificate** của delivered APK. Đăng ký fingerprint thích hợp cho **Play-signed app** và theo dịch vụ OAuth/App Links yêu cầu; nếu còn debug/QA flavors thì giữ certificate IDs riêng.
- **K:** Không. AAB upload và APK delivery là artifacts khác (Google tạo splits và ký), hash khác là expected. Ghi source/lock/AAB hash, upload cert, Play app signing cert, provider track/version/build IDs và installed package evidence.
- **L:** Có thể cài song song nếu app IDs khác và permissions cho phép. Nhưng `.qa` là **app khác**, không test upgrade update của production `com.example.fieldnotes`. Chọn same-ID signing-compatible track nếu cần test upgrade.
- **M:** **BLOCK** thao tác uninstall khi còn 5 ảnh + 3 drafts chưa sync. Kiểm outbox, ACK/backup/export có consent, migration plan, account ownership và installed cert. Dùng signing-compatible update route; nếu buộc cài lại, hỗ trợ recovery không mất dữ liệu.
- **N:** Không cài vì Ad Hoc provisioning không chứa device đó. Register device và tạo profile hợp lệ nếu trong limits, hoặc dùng **TestFlight external** cho beta nhiều thiết bị (250 nhỏ hơn quota 10.000), theo beta review rules.
- **O:** Không thể coi email công ty = ASC internal role. Chỉ người có App Store Connect access phù hợp là internal testers; 78 người còn lại nên dùng **TestFlight external** (nếu phù hợp policy), không cấp Developer/Admin privilege vô cớ.
- **P:** TestFlight external cho tối đa **10.000 testers** theo Apple, 2.500 phù hợp hạn mức. External testers không cần ASC role; cần external group/invitation và **TestFlight App Review** với build đầu theo chính sách.
- **Q:** Không. **TestFlight Internal Only** là thuộc tính upload/build, chỉ internal groups. Muốn external/App Store phải upload build eligible route, phiên bản/build number hợp lệ, review và retest artifact.
- **R:** Build TestFlight tối đa **90 ngày** theo docs, không hứa hoạt động mãi. Phát new eligible TestFlight build hoặc App Store release, giữ 5 drafts qua migration/backup/controlled sync; không xóa dữ liệu do test build hết hạn.
- **S:** Không. TestFlight StoreKit dùng **sandbox không charge**, nhưng Android internal tester có thể bị tính tiền IAP nếu **không** là Play license tester. Backend phải kiểm transaction environment và auth, không cấp entitlement production từ sandbox.
- **T:** Với tổ chức quản lý 500 nhân viên, **Custom App/Private Distribution qua Apple Business Manager** là lựa chọn phù hợp để đánh giá; Enterprise chỉ khi đủ tư cách/contract in-house. Unlisted link ai có thể nhận đều có thể chuyển tiếp; cần backend auth.
- **U:** Chưa đủ. App Store Connect cần đúng Apple Distribution/upload route, explicit App ID/Bundle ID, distribution provisioning, entitlements/capabilities, ASC app record, privacy/policy/review. Development cert/profile dành cho development device installs.
- **V:** Apple day1 `1%×20.000=200`, day2 `2%×20.000=400` trong tổng nhóm mục tiêu. 2% đã là percentage **tích lũy**, không cộng thành 3%; manual updates có thể diễn ra ngoài lịch.
- **W:** `60/2.000=3%`; tăng `3%-0,5%=2,5 percentage points`, tỷ lệ `3/0,5=6×` baseline. Với gate nhỏ hơn 1%, **block rollout**; cần xem sessions vs unique users và root cause.
- **X:** Không. Cần đúng backend production, không chứa dev logging/PII/GPS/tokens, server auth/session, offline migration, device/runtime/security tests, signing/entitlements và release provenance. Store review không chứng minh mọi business/data condition.
- **Y:** `59/60×100≈98,33%` nhưng **BLOCK RELEASE** và incident response vì signing key lộ qua readable cache. Rotate/revoke/replace theo provider policy, kiểm logs/scope/audit; crash rate thấp không bù integrity/secrecy failure.
- **Z:** Kế hoạch gợi ý: (1) inventory app identities/target users; (2) configure Android Debug ID và iOS Development devices; (3) pin toolchain/dependencies, source/release record; (4) tách staging/prod backend và test accounts; (5) build release-like Android AAB upload signing / iOS distribution archive with correct entitlements; (6) run unit/device/offline/account isolation; (7) Play Internal track và TestFlight internal (không internal-only nếu dự định external), collect feedback; (8) mở Closed Android/TestFlight external groups theo opt-in/ASC roles/review; (9) riêng Google personal account mới đáp ứng closed-test eligibility; (10) test billing sandbox/license testers, push/deep links, OAuth sign fingerprints; (11) approve protected CI release signing and store metadata/App Review; (12) Play staged updates/Apple phased update nếu phù hợp, metrics gates/halt; (13) backup/restore offline data, fix-forward/kill-switch, retain symbols/provenance; (14) kiểm production installed build IDs/versions/certs/backend. **Hard blockers:** data loss/cross-account leak, wrong backend/PII log, signing key exposure, invalid tester eligibility hoặc required platform review chưa hoàn thành.

</details>

### 39.1. Rubric chấm

Lời giải tốt phải nhận diện đúng **artifact identity, signing identity, kênh, tester eligibility, backend** và **điều kiện cập nhật**. Cần ít nhất một **observable oracle** từ store/provider hoặc máy thật, không chỉ nhìn file YAML; các bài số học phải có công thức/đơn vị và phân biệt **tỷ lệ cohort** với **installed users**.

Không đạt nếu chỉ trả lời “đưa lên beta cho an toàn”, “Internal App Sharing chính là Play Internal”, “TestFlight internal = mọi người có email công ty”, “debug app cài được thì lên store được”, hoặc “uninstall là cách giải quyết chuẩn cho mọi lỗi signature”.

## 40. Checklist trước khi cho thêm một người dùng nhận app

**A. Mục tiêu và phân loại**

- [ ] Đã xác định khách hàng mục tiêu: developer, QA nội bộ, đối tác beta, public user hay tổ chức quản lý.
- [ ] Đã phân biệt build type, product flavor/scheme, signing, channel, eligibility và backend environment.
- [ ] Có record đúng `applicationId`/Bundle ID, versionCode/build number và intended track.
- [ ] Không suy kênh từ tên variant như `qaRelease`/`internalDebug`.
- [ ] Có lý do chọn Android debug/Play internal/closed/open/production/IAS hoặc iOS development/Ad Hoc/TestFlight/Store.
- [ ] Đã xem chính sách theo **tài khoản cụ thể** và quốc gia/device compatibility.
- [ ] Có owner và người có quyền tạo release, mời testers, phát hành, pause/halt.
- [ ] Không tự chuyển phương thức Private/Public App Store sau approved app trái policy.
- [ ] Có written acceptance criteria và đúng thời gian trial/feedback.

**B. Android packaging/signing và Play tracks**

- [ ] Android package/applicationId đúng identity của intended Play app.
- [ ] Debug build có suffix/keystore/test data riêng khi muốn cài cùng production.
- [ ] Release không `debuggable` ngoài ý muốn, không có test admin endpoint/logger nhạy cảm.
- [ ] CI dùng trusted upload key; private key/password ở vault.
- [ ] Ghi đúng Google Play **app signing certificate fingerprint**, khác upload key nếu áp dụng.
- [ ] Xác nhận OAuth/App Links/third-party SDK fingerprints cho debug/QA/Play.
- [ ] AAB đúng flavor/variant, source SHA, `versionCode`, `versionName`.
- [ ] ABI/minSdk/targetSdk/dynamic features và device catalog được kiểm.
- [ ] Mapping/native symbols và provenance được giữ như artifacts.
- [ ] Testers Play Internal được opt-in đúng, không vượt quota 100.
- [ ] Không nhầm Play Internal Testing với Internal App Sharing.
- [ ] Nếu dùng IAS: biết **re-signing key, 100 người dùng/link, 60-day expiry**, không promote trực tiếp.
- [ ] Closed testers được chọn/opt-in, privacy/consent và feedback channel đủ.
- [ ] Account cá nhân Play tạo sau 13/11/2023 đã kiểm 12 tester/14 ngày và apply production access khi áp dụng.
- [ ] Open testing chỉ bật khi account/app đủ quyền và listing sẵn sàng.
- [ ] Track fallback/shadowed/superseded và installed versionCode đã được kiểm.
- [ ] Staged rollout dành cho **bản update** phù hợp, không nhầm first publish.
- [ ] Halt không được hiểu là thu hồi APK đã cài; có fix-forward và backend kill switch.
- [ ] Có phương án Managed Google Play/MDM khi đây là app vận hành nội bộ lâu dài.

**C. iOS signing/provisioning/TestFlight/App Store**

- [ ] Xcode version, scheme, configuration và selected SDK rõ trong release record.
- [ ] Bundle ID, Team ID, marketing version, build number đúng App Store Connect app.
- [ ] Development vs Apple Distribution cert được chọn đúng route.
- [ ] Provisioning profile khớp Bundle ID/App ID/cert/entitlements.
- [ ] Ad Hoc devices registered/eligible, không dùng để phát beta cho thiết bị không đăng ký.
- [ ] TestFlight internal tester là user ASC có quyền phù hợp, không chỉ email công ty.
- [ ] Tổng internal TestFlight testers không vượt **100**, external không vượt **10.000** theo docs hiện tại.
- [ ] Đã xác định build upload là **TestFlight Internal Only** hay **TestFlight & App Store** eligible.
- [ ] Không chuyển internal-only build sang external/App Store release.
- [ ] External group, build assignment, invite/public link, TestFlight App Review đáp ứng policy.
- [ ] Theo dõi TestFlight build expiry tối đa 90 ngày và replacement/migration plan.
- [ ] App Store processing/review/metadata/privacy/IAP/export compliance/release status đủ.
- [ ] App Store Public/Private/Unlisted method đúng audience, không giả Unlisted link là auth.
- [ ] Apple Business/School Manager organizational IDs đã xác minh nếu Custom App.
- [ ] Apple Enterprise in-house chỉ khi tổ chức đủ tư cách/contract.
- [ ] App Store phased updates lịch 7 ngày được hiểu đúng **auto update** vs **manual download**.
- [ ] Certificate/profile expiries/revocations được quản lý theo loại, không áp một luật cho mọi chứng chỉ.
- [ ] Entitlements cho APNs, Keychain, App Groups, Associated Domains đúng bản ký cuối.
- [ ] Symbolication dSYM, crash reporting và actual installed version/build được kiểm.

**D. Backend, thanh toán, dữ liệu offline và quyền riêng tư**

- [ ] Channel/app variant trỏ **backend môi trường đã phê duyệt**, không sai staging/prod.
- [ ] Server auth/account/tenant được kiểm độc lập với tester groups/store links.
- [ ] Không có production tokens/private keys/hidden admin endpoints trong binary, logs hoặc cache.
- [ ] Không log raw notes, photo/GPS, refresh token, signed media URLs, device IDs.
- [ ] Test camera/location/notification permissions trên OS target thật, không giả store install đã cấp quyền.
- [ ] APK/IPA switching/Bundle ID suffix không làm tự mất data cần giữ.
- [ ] Test Local Saved ≠ Server ACK, outbox idempotency và backend revision/conflicts.
- [ ] Test process death/offline/reconnect và schema migration nhiều versions.
- [ ] Test logout A/login B với late callbacks, **cả UI và DB/backend** không lẫn account.
- [ ] Android Play license testers được cấu hình khi test IAP, không mặc nhiên free.
- [ ] TestFlight StoreKit sandbox được phân biệt khỏi production transactions.
- [ ] Payment entitlements chỉ cấp từ signed/server-verified receipts/tokens đúng environment.
- [ ] Push tokens/topic, App/Universal Links và OAuth callbacks đúng identity/signer.
- [ ] Có UX khi TestFlight build hết hạn hoặc beta opt-out mà còn drafts chưa sync.
- [ ] Backend rate limits/data retention/privacy consent áp cho beta có users thật.
- [ ] Unlisted/IAS/public invitation links không là cơ chế xác thực data.

**E. CI/CD và quality gates**

- [ ] PR/fork không có Play/Apple signing/upload credentials và token ghi production.
- [ ] Protected branch/tag/environment approvals cho phát hành.
- [ ] Artifact provenance từ source/deps → signed upload → provider release ID → installed binary.
- [ ] Hash được tính từ **file thật**, không là placeholder ghi bằng tay.
- [ ] Không so AAB hash và delivered APK hash như hai file cùng loại.
- [ ] R8 mapping/dSYM/native symbols được giữ theo release identity, retention policy rõ.
- [ ] Không rebuild sau QA mà dùng lại test report của artifact cũ.
- [ ] Có Android emulator/physical + iOS Simulator/physical integration tests.
- [ ] Có test install/upgrade cùng signing identity, versionCode/build number và data migration.
- [ ] Có test reviewer/tester eligibility trên chính provider account, khi cần.
- [ ] Có runtime smoke test cho đúng installed track/build/backend.
- [ ] Có positive controls: legitimate tester cài/update được, user đúng tài khoản đồng bộ được.
- [ ] Có negative controls: sai signer/role/country/entitlement/account bị chặn.
- [ ] Các ca `NOT_RUN`, `FAIL_INFRA`, `BLOCKED_POLICY`, `INCONCLUSIVE` không đếm thành PASS.
- [ ] Crash/ANR, billing, offline sync, security/privacy metrics có SLO/error budget.
- [ ] Có staged/phased rollout gate, owner, rollback/halt procedure và customer communication.
- [ ] Hard blocker: lost data, cross-account leak, leaked signing key, wrong backend, unapproved review/policy.
- [ ] Release note, tester instructions, known limitations và support email/channels sẵn sàng.
- [ ] Không coi bài STEP 4 viết xong là đã chạy STEP 6 Content QA hoặc đã publish thật.

## 41. Runbook khắc phục sự cố theo kênh phân phối

### 41.1. Play tester không nhận bản beta mới

1. Xác nhận Play app ID, package/applicationId, versionCode và release track đã upload.
2. Kiểm release đang Processing, Ready, Under Review, rolled out hay lỗi policy trong Play Console.
3. Kiểm tài khoản Google tester đúng email/Google Group, opt-in và country/device eligibility.
4. Nếu tester đang Internal track, kiểm có cần opt-out trước khi vào Closed/Open theo Play guidance.
5. Xem Play track statuses **shadowed/superseded/partially shadowed** bởi higher versionCode.
6. Thu installed versionCode/certificate từ device tester (không hỏi private token) và compare expected.
7. Kiểm signed AAB upload và Play App Signing identity/fingerprint khi app links/OAuth fail.
8. Test với một account/device positive control rồi cập nhật tester guide; không “sửa” bằng xóa dữ liệu local trước khi biết root cause.

### 41.2. Android báo “App not installed” khi đổi giữa bản debug và store

1. Xác định APK cũ/new cùng `applicationId` không.
2. Kiểm public signing certificate fingerprints của **hai installed/target binaries** theo công cụ được phép.
3. Kiểm versionCode, minSdk/ABI, split APK requirements và device OS.
4. Nếu mismatch do debug key/Play app signing key hoặc Internal App Sharing key, phân loại đúng **IDENTITY_MISMATCH**.
5. Kiểm pending offline drafts/attachments/outbox và hỏi product data retention/backup policy.
6. Không đề nghị uninstall trước khi có cách bảo toàn dữ liệu hợp lệ và user consent.
7. Chọn lại con đường test same-key Play Internal track hoặc separate-ID debug QA; build/test migration nếu cần.
8. Ghi root cause và regression scenario cho beta→production upgrade.

### 41.3. Internal App Sharing link không tải được

1. Kiểm đây thực sự là **Internal App Sharing**, không phải Play Internal Testing opt-in link.
2. Kiểm link đã hơn 60 ngày kể từ upload hay chưa.
3. Kiểm giới hạn 100 người dùng có thể tải qua link đã tới hạn chưa.
4. Kiểm user được cấp quyền theo uploader/tester email lists hoặc “anyone with link” setting.
5. Kiểm tester đã bật Internal App Sharing theo Google instructions và Play account/device đủ điều kiện.
6. Không copy artifact đó thành release track bằng cách đổi tên file/metadata.
7. Nếu cần thử continuous upgrades, chuyển sang testing track mới với signed release hợp lệ.
8. Đối với người đã cài bản được ký lại, chuẩn bị signing/data migration plan trước thay kênh.

### 41.4. Tài khoản Play cá nhân chưa xin được Production

1. Kiểm **account type** và **creation date**; chỉ áp chính sách 12/14 cho đúng nhóm Google mô tả.
2. Xác nhận app setup completed và closed testing available.
3. Thu eligible tester opt-in history từ Console, không suy từ email invite.
4. Kiểm ít nhất 12 testers còn opt-in liên tục 14 ngày ngay trước application window.
5. Nếu có opt-out interruption, không cộng dồn thời gian tester đã rời.
6. Thu feedback/testing evidence và app readiness documentation, hoàn thành các câu hỏi apply for production.
7. Không chuyển internal/open để né một requirement Play không cho phép; không đưa user production vào release chưa duyệt.
8. Chỉ publish khi Console thông báo account/app access và release requirements đã được đáp ứng.

### 41.5. TestFlight build 205 không gửi external được

1. Mở ASC build metadata: có nhãn **TestFlight Internal Only** không?
2. Nếu có, chấp nhận đây là route/build restriction, không phải do thiếu external email list.
3. Xác định đúng Xcode Organizer upload/export path cho TestFlight & App Store.
4. Tạo eligible new build/upload với version/build number tuân ASC rules.
5. Gán internal/external groups, cung cấp beta information/export compliance và TestFlight App Review khi cần.
6. Kiểm ASC processing/build status và testers đủ điều kiện, không cấp role ASC trái nhu cầu.
7. Compare source SHA, framework signing, entitlements, backend, local data migration giữa hai builds; retest changed artifact.
8. Đóng issue khi một external tester positive control nhận được build và feedback hoạt động.

### 41.6. Ad Hoc IPA cài thất bại trên iPhone

1. Xác định device identifier đã đăng ký trong Apple Developer account hay chưa.
2. Kiểm provisioning profile loại **Ad Hoc**, App ID/Bundle ID, signing certificate và expiry.
3. Kiểm device model/iOS version/architecture và entitlements đúng.
4. Nếu device không có trong profile, giải quyết theo Apple device registration policy và xuất lại bản đúng.
5. Không đổi App Store distribution profile thành Ad Hoc bằng chỉnh file metadata thô.
6. Với tester cohort lớn/không quản lý UDID, đánh giá TestFlight external thay cho Ad Hoc.
7. Kiểm dữ liệu offline của version đã cài trước mọi thao tác uninstall/reinstall.
8. Ghi kết quả install/device profile, không suy “IPA đã ký = universal install”.

### 41.7. TestFlight hết hạn và người thử còn offline drafts

1. Xác nhận ASC build ID, date uploaded và **expiry date** của TestFlight build.
2. Thu tồn đọng outbox/drafts/files theo privacy-safe summary; không lấy raw user notes.
3. Có new eligible build hoặc App Store approved version và migration strategy.
4. Kiểm Bundle ID/Team/Keychain access groups/local schema compatibility; không chỉ nhìn marketing version.
5. Nếu dữ liệu cần sync trước khi chuyển, dùng flow user consent/offline fallback và xác nhận server ACK.
6. Test app upgrade với data fixtures có ảnh/tokens/account scopes, không đòi người dùng uninstall.
7. Test StoreKit transactions sandbox không bị map thành entitlement production.
8. Thông báo người thử rõ thời hạn/limitations; support recovery khi chưa thể sync.

### 41.8. Production rollout phát hiện sai backend hoặc data leak

1. **Dừng/halt/pause rollout** theo khả năng Google Play/App Store ngay khi xác định data-loss/privacy/security blocker.
2. Hiểu thao tác này **không tự gỡ binary đã đến user**; điều tra impacted cohorts/build IDs.
3. Bật server-side kill switch hoặc giới hạn endpoint theo incident policy mà không làm mất drafts.
4. Cô lập evidence: source SHA, version, signed cert/entitlements, backend config, actual installed build, redacted logs.
5. Kiểm backend auth, tenant isolation, token/session generation và DB/outbox transaction boundaries.
6. Sửa lỗi bằng reviewed patch, tăng versionCode/build number hợp lệ, chạy full release gates.
7. Dùng controlled rollback/fix-forward và customer communication theo mức độ ảnh hưởng.
8. Chỉ resume rollout sau QA trên both platforms, privacy/data oracles, updated provider status và owner approval.

### 41.9. CI nói đã upload app nhưng App Store/Play chưa public

1. Ghi CI uploaded artifact hash, upload timestamp, provider app/version/build/release ID.
2. Kiểm upload processing/review/metadata errors và account permission; phân biệt App Review/TestFlight beta review.
3. Kiểm tester assignment/opt-in hay availability countries/devices.
4. Với Store Production, kiểm App Store release option hoặc Play rollout state đúng.
5. Không ghi “Published” chỉ từ exit code của upload command.
6. Kiểm tài khoản, agreements, App Privacy/Data Safety, export compliance và IAP metadata khi liên quan.
7. Chờ provider status có bằng chứng và kiểm binary trên thiết bị positive control.
8. Nếu không có quyền/eligibility, báo `BLOCKED_POLICY` hoặc `INCONCLUSIVE` thay vì fake PASS.

### 41.10. Cùng source nhưng QA và Production hành vi khác

1. So **actual binary config**: Android flavor/build type/source sets; iOS scheme/config/entitlements.
2. So signing identities, release track, OS runtime, backend URL, feature flag snapshots.
3. Kiểm R8/Swift compiler optimizations, privacy permissions và SDK certificate fingerprints.
4. Kiểm IAP test vs production, APNs/FCM token scopes, deep-link verification.
5. Kiểm DB migrations, offline queue và account-scoped storage khi app upgraded.
6. Run A/B on same device/data fixture với release-like builds, không dùng debug as only baseline.
7. Fix layer gây khác biệt, tăng regression coverage và protect relevant configuration.
8. Log outcome kèm source SHA, installed version/build and provider evidence, không dump PII.

## 42. Tổng kết

- **Debug, nội bộ, beta và cửa hàng là mục tiêu phân phối, không phải build type.** Android `debug`/`release`, iOS `Debug`/`Release`, signing, eligibility và backend là các trục độc lập.
- **Upload không bằng install:** bản build phải processing/review, được gán cho tester group, hợp thiết bị/identity và có bằng chứng installed version.
- **Play Internal Testing khác Internal App Sharing:** Internal track phục vụ tối đa 100 tester theo test release; Internal App Sharing tạo link APK/AAB, **ký lại bằng key riêng**, giới hạn **100 người dùng/link, 60 ngày**, không promote trực tiếp lên Production.
- **Closed/Open testing là beta có điều kiện opt-in:** một số tài khoản Play cá nhân tạo sau 13/11/2023 phải có **12 tester opt-in liên tục 14 ngày** ở closed test trước khi xin production access; không áp quy định này cho mọi tài khoản.
- **Play Production staged rollout dành cho updates**, halt không thu hồi APK đã cài và rollback thường cần bản sửa versionCode cao hơn/kill switch bảo toàn dữ liệu.
- **Upload key khác app signing key** của Google Play; debug/IAS signing certificates lại khác. OAuth/App Links và Android update identity phụ thuộc đúng cert/package.
- **AAB khác APK:** Google Play tạo/signs device APKs nên upload bundle hash và delivered APK hash có thể khác mà không có tampering. Gắn provider release/build IDs vào provenance.
- **Android app ID suffix tạo app riêng**, giúp QA chạy cạnh Production nhưng không test same-ID upgrade.
- **iOS Development và Ad Hoc khác TestFlight:** development dùng Xcode/dev provisioning, Ad Hoc dùng registered devices/distribution profile, TestFlight dùng ASC tester groups.
- **TestFlight internal tester** phải có App Store Connect access phù hợp (tối đa 100); **external testers** tối đa 10.000, builds thử nghiệm tối đa 90 ngày theo Apple.
- **TestFlight Internal Only là thuộc tính của build upload route**, không thể dùng cùng build đó để external test/submit khách hàng.
- **App Store public cần processing, metadata, App Review và release settings**; upload thành công chưa phải available.
- **Apple phased release là 7 ngày cho auto updates** theo tỷ lệ 1/2/5/10/20/50/100%; manual download vẫn được phép. Nó không có đúng semantics như Play staged rollout.
- **Custom Apps/Private/Unlisted/Enterprise là đường sử dụng lâu dài khác beta:** Unlisted link không phải authentication; Enterprise yêu cầu đúng tư cách/contract.
- **Apple signing certificate/profile/entitlements phải khớp** Bundle ID/Team/capabilities/channel. Không mặc định development-signed IPA hợp App Store Connect.
- **Backend là trục độc lập:** QA có thể vô tình gọi Production, ghi data thật hoặc log GPS/ảnh; review store không thay server auth và privacy gates.
- **Giao dịch test không luôn giống nhau:** TestFlight StoreKit dùng sandbox; Play Internal IAP có thể bị tính tiền nếu tester chưa được cấu hình license testing.
- **Offline data phải được bảo toàn:** đổi app ID/signature/channel, uninstall hoặc hết hạn TestFlight không được khiến draft mất mà không có recovery plan.
- **CI phải giới hạn quyền:** fork PR không có private signing keys, protected release có approvals; artifacts/mapping/dSYM/provenance phải được giữ.
- **Rollout rate không bằng install rate**, crash sessions không bằng unique users; test pass count không bù cho một lỗi rò dữ liệu hoặc ký sai.
- **Rollback phải tính user đã nhận update:** halt/pause chỉ giảm lượt mới, cần fix-forward, hỗ trợ data migration và incident response.

Với FieldNotes, người chịu trách nhiệm phát hành cần trả lời bằng bằng chứng: **binary nào, ký bởi ai, ở kênh nào, ai đủ điều kiện nhận, app kết nối backend nào, update có giữ draft không, và khi cần dừng lại thì người dùng đã cài được bảo vệ thế nào?**

Các lệnh, YAML, release IDs và số liệu học tập không đại diện app/store account thật. **Không có app nào được ký, upload hay publish thật khi viết bài này.** Hoàn thành STEP 4 cũng chưa phải vòng Content QA/refactor STEP 6.

## Tài liệu tham khảo chính thức

- Android Developers — [Sign your app](https://developer.android.com/studio/publish/app-signing).
- Android Developers — [Prepare your app for release](https://developer.android.com/studio/publish/preparing).
- Android Developers — [Configure build variants](https://developer.android.com/build/build-variants).
- Android Developers — [Version your app](https://developer.android.com/studio/publish/versioning).
- Android Developers — [Android App Bundle](https://developer.android.com/guide/app-bundle).
- Android Developers — [Bundletool](https://developer.android.com/tools/bundletool).
- Android Developers — [Build your app from the command line](https://developer.android.com/build/building-cmdline).
- Android Developers — [Android Debug Bridge](https://developer.android.com/tools/adb).
- Android Developers — [Verify Android App Links](https://developer.android.com/training/app-links/verify-android-applinks).
- Android Developers — [Test Google Play Billing](https://developer.android.com/google/play/billing/test).
- Android Developers — [Request app permissions](https://developer.android.com/training/permissions/requesting).
- Android Developers — [App data backup](https://developer.android.com/identity/data/autobackup).
- Android Developers — [Android app security](https://developer.android.com/privacy-and-security).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- Google Play Console Help — [Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348).
- Google Play Console Help — [Set up open, closed or internal testing](https://support.google.com/googleplay/android-developer/answer/9845334).
- Google Play Console Help — [Internal app sharing](https://support.google.com/googleplay/android-developer/answer/9844679).
- Google Play Console Help — [Testing requirements for new personal accounts](https://support.google.com/googleplay/android-developer/answer/14151465).
- Google Play Console Help — [Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149).
- Google Play Console Help — [Data safety requirements](https://support.google.com/googleplay/android-developer/answer/10787469).
- Apple Developer — [Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).
- Apple Developer — [Certificates overview](https://developer.apple.com/help/account/certificates/certificates-overview).
- Apple Developer — [Create a development provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-a-development-provisioning-profile/).
- Apple Developer — [Create an Ad Hoc provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-ad-hoc-provisioning-profile).
- Apple Developer — [Create an App Store provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/).
- Apple Developer — [Device registration updates](https://developer.apple.com/help/account/reference/device-registration-updates).
- Apple Developer — [TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/).
- Apple Developer — [Add internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/).
- Apple Developer — [Invite external testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/invite-external-testers).
- Apple Developer — [TestFlight beta testing](https://developer.apple.com/testflight/).
- Apple Developer — [Testing subscriptions and In-App Purchases in TestFlight](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight/).
- Apple Developer — [Overview of testing in sandbox](https://developer.apple.com/help/app-store-connect/test-in-app-purchases/overview-of-testing-in-sandbox).
- Apple Developer — [StoreKit testing at all stages](https://developer.apple.com/documentation/storekit/testing-at-all-stages-of-development-with-xcode-and-the-sandbox).
- Apple Developer — [Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds).
- Apple Developer — [App build statuses](https://developer.apple.com/help/app-store-connect/reference/app-uploads/app-build-statuses).
- Apple Developer — [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/).
- Apple Developer — [Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases).
- Apple Developer — [Phased release state](https://developer.apple.com/documentation/appstoreconnectapi/phasedreleasestate).
- Apple Developer — [Set distribution methods](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/set-distribution-methods).
- Apple Developer — [Unlisted app distribution](https://developer.apple.com/support/unlisted-app-distribution).
- Apple Developer — [App Store Connect](https://developer.apple.com/app-store-connect/).
- Apple Developer — [App Privacy details](https://developer.apple.com/app-store/app-privacy-details/).
- Apple Developer — [Apple Developer Enterprise Program](https://developer.apple.com/programs/enterprise/).
- Apple Developer — [Xcode](https://developer.apple.com/xcode/).
- Apple Developer — [Code signing](https://developer.apple.com/documentation/xcode/code-signing).
- Apple Developer — [Keychain Services](https://developer.apple.com/documentation/security/keychain_services).
- Apple Developer — [UserNotifications](https://developer.apple.com/documentation/usernotifications).
- Apple Developer — [Testing on devices for App Review](https://developer.apple.com/help/app-review/before-submitting-for-review/test-compatible-devices).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
- OWASP — [Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
