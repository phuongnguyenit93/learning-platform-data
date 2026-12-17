# Chọn kênh nội bộ hoặc đóng theo mục đích kiểm thử

## Mục tiêu học tập và bối cảnh

Phát hành một **Android App Bundle (AAB)** lên Google Play không đồng nghĩa lập tức đưa app ra công chúng. Google Play Console có các **testing tracks** để một nhóm tài khoản thử nghiệm cài ứng dụng qua Play, nhận bản cập nhật và kiểm tra các đường đi gần với phát hành thực tế trước khi mở production. Hai lựa chọn phổ biến là **internal testing (kiểm thử nội bộ)** và **closed testing (kiểm thử đóng)**.

Bài nằm trong chương **Phát hành Google Play**, có chủ đề chính xác **“Chọn kênh nội bộ hoặc đóng theo mục đích kiểm thử”**, thuộc dịch vụ học **ANDROID_APPLICATION_DEVELOPMENT**. Bối cảnh xuyên suốt là ứng dụng **Notes** bằng **Kotlin + Jetpack Compose**: ViewModel/StateFlow tổ chức trạng thái, Room lưu dữ liệu offline-first, WorkManager đồng bộ nền, và nhóm cần kiểm thử thiết bị, hiệu năng, tính ổn định trước khi phát hành Google Play.

Sau bài, người học có thể:

1. Phân biệt **internal, closed, open, production** và **internal app sharing** theo quyền truy cập và loại bằng chứng.
2. Chọn track dựa trên mục đích: **smoke và sửa lỗi nhanh** hay **beta nhiều ngày với người dùng được mời**.
3. Hiểu vai trò của **Play Console, danh sách tester, opt-in link, release, AAB, Play App Signing, versionCode và review**.
4. Thiết kế nhóm tester, phân quyền, tài khoản dữ liệu giả và quy trình phản hồi an toàn.
5. Tạo bản **release-like** cho kiểm thử mà không vô hiệu hóa bảo mật hoặc ghi log nhạy cảm.
6. Dùng internal để xác minh cài đặt, startup, Compose navigation, Room và WorkManager ở phạm vi hẹp.
7. Dùng closed để kiểm nghiệm nhiều chu kỳ sử dụng, ngoại tuyến, nâng version, migrations và các thiết bị khác nhau.
8. Phân biệt tester **được mời**, **đã opt-in**, **đã cài**, **đã mở app** và **đã hoàn thành ca test**.
9. Kiểm versionCode, signing, track eligibility và các xung đột phân phối khi một tài khoản tham gia nhiều track.
10. Đặt **quality gates**, theo dõi crash/ANR, kết quả beta, phản hồi và chuẩn bị promotion/rollout.
11. Tự quyết định track theo ma trận tình huống độc lập và đối chiếu bài tập có đáp án.

> **Phạm vi thời gian:** Giao diện Play Console, quota tester, quy định xét duyệt, yêu cầu tài khoản developer và điều kiện mở quyền production **có thể thay đổi**. Nội dung mô tả nguyên tắc và quy trình kiểm chứng; trước mỗi đợt phát hành phải xác nhận **Play Console của chính app** và tài liệu Google Play Help Center hiện hành. Một số tài khoản cá nhân mới có thể phải đáp ứng **điều kiện closed testing riêng** để được xem xét mở quyền production. **Không dùng số tester/ngày trong ví dụ bài tập làm số tối thiểu theo chính sách.** Bài không thực thi upload hoặc phát hành thật; số liệu thực hành là giả định, không dùng người dùng, ghi chú hay token thực.

## 1. Các hình thức phân phối cần phân biệt

| Hình thức | Ai thường dùng? | Mục đích chính | Không tự chứng minh |
|---|---|---|---|
| **Internal testing** | Developer, QA, PM nội bộ được cấp quyền | Smoke nhanh, thử build và đường Play install/update | Usability nhiều ngày, điều kiện closed testing của tài khoản |
| **Closed testing** | Nhóm beta được mời, đủ điều kiện/đã opt-in | Hành vi nhiều ngày, feedback từ người dùng đại diện, mức ổn định | Đã sẵn sàng production hoặc tự được chấp thuận chính sách |
| **Open testing** | Người dùng beta rộng hơn theo chính sách hiện hành | Beta công khai hơn, tăng độ đa dạng người dùng | Bản production chính thức |
| **Production** | Người dùng đủ điều kiện cài bản phát hành chính thức | Phân phối sản phẩm hoàn chỉnh | Không cần tiếp tục giám sát hoặc khắc phục lỗi |

**Internal app sharing (chia sẻ ứng dụng nội bộ)** là một cơ chế riêng giúp chia sẻ bản build nhanh qua liên kết cho một số nhu cầu kỹ thuật. **Nó không đồng nhất với internal testing track** trong Play Console: không tự chứng minh cùng quy trình quản lý audience/opt-in/release/update và phân phối production-like. Nếu cần kiểm **pipeline phát hành qua track Play**, hãy dùng đúng track.

Một APK cài bằng **adb install** cũng không tự chứng minh Play App Signing, split APKs, opt-in hoặc cập nhật qua Play hoạt động. Nó có ích cho phát triển và debug, nhưng không thay một ca testing track.

### Cây chọn kênh

~~~mermaid
flowchart TD
    A["Có một Android build cần kiểm"] --> B{"Mục tiêu của lần kiểm?"}
    B -->|"Kiểm cài đặt, smoke, bug fix nhanh"| I["Internal testing"]
    B -->|"Beta nhiều ngày, nhóm được mời"| C["Closed testing"]
    B -->|"Beta rộng, chấp nhận công khai hơn"| O["Open testing"]
    B -->|"Đủ gate, chính sách sản xuất"| P["Production"]
    I --> E["Thu evidence, xử lý lỗi"]
    C --> E
    O --> E
    E --> D{"Đạt quality gate?"}
    D -->|"Chưa"| A
    D -->|"Đạt"| R["Promotion và rollout có chủ đích"]
~~~

Sơ đồ là **quy tắc quyết định của đội**, không phải một tiến trình tự động Google Play. Internal và closed có thể cùng tồn tại với bản khác nhau; không bắt buộc có một thứ tự duy nhất cho mọi app.

## 2. Hành vi người dùng phải giữ giữa các track

Ứng dụng Notes có luồng: **tạo ghi chú → lưu vào Room → đóng app → mở lại còn nội dung → mất mạng vẫn sửa được → WorkManager đồng bộ khi mạng trở lại**. Dù cài từ internal, closed hay production, các bất biến sau không được thay đổi ngầm:

- **Room** giữ ghi chú và outbox bền vững, đúng account/workspace, không tự xóa khi upgrade.
- **ViewModel/StateFlow** hiển thị Loading, Saving, SavedLocal, PendingSync, Synced và Error dựa dữ liệu thật.
- **WorkManager** retry/backoff hợp lý, không nhân đôi operation hoặc áp dụng ACK sai tài khoản.
- **Quyền notification** nếu bị từ chối không cản chức năng lưu offline.
- **Compose UI** vẫn dùng được với TalkBack, font lớn, ngôn ngữ và bố cục thích ứng trong phạm vi hỗ trợ.
- **API contract** và xác thực không bị nới rộng chỉ vì bản dành cho tester.
- **Signing + package name + versionCode** đủ cho cài đặt và cập nhật của một app duy nhất.
- **Logs/crash reports** không chứa note thực, access token hay thông tin có thể nhận diện người dùng.

Track là **kênh phân phối**, không tự tạo backend staging. Nếu bản closed dùng sandbox API, giả lập tính năng hoặc flags khác production, phải **ghi rõ kịch bản và giới hạn kết luận**. Đừng nói “đã kiểm luồng thanh toán production” khi thực tế chỉ gọi một mock API trả thành công.

## 3. Khi nào chọn internal testing?

**Internal** phù hợp cho một nhóm nhỏ, tin cậy, cần thử nhanh và báo lỗi trực tiếp:

- Một PR vừa sửa crash Compose navigation và đội muốn cài build qua Play để smoke.
- Một nhánh release candidate cần kiểm AAB, signing, version và khả năng launch.
- QA muốn xác nhận upgrade từ bản internal trước mà không mất Room data.
- Kỹ sư muốn tái hiện lỗi ở Android API khác trên máy thật và lấy diagnostics.
- Nhóm cần thử denied notification, offline save và một số đường WorkManager trước khi mời tester ngoài nhóm.

### Kịch bản mẫu I1 — smoke kỹ thuật

~~~text
Build: Notes 1.4.0-internal, versionCode=140031
Tester: 6 tài khoản developer/QA giả định
Thiết bị: Android API 26, 33, 35
Đầu ra:
  1. Cài qua Play testing link đúng tài khoản.
  2. Xác nhận applicationId, versionName và versionCode.
  3. Mở Notes không crash.
  4. Đăng nhập tài khoản thử nghiệm A.
  5. Tạo một note trong trạng thái offline.
  6. Đóng/mở lại, note vẫn còn trong Room.
  7. Mở mạng, kiểm WorkManager chỉ ACK đúng operation.
  8. Ghi Pass/Fail và bằng chứng từng thiết bị.
~~~

Số **6 tester** chỉ là giả định cho kế hoạch, không phải quy định Play. Internal thường cho tốc độ phản hồi tốt hơn nhưng **không có nghĩa không có xử lý/phê duyệt nào của Play hoặc luôn xuất hiện ngay lập tức**. Cần xem release status và quyền truy cập thực tế trong Console.

**Không suy từ internal:** đã có người dùng đại diện, đã kiểm xong liên tục nhiều ngày, đã đáp ứng closed-testing requirement của tài khoản hoặc đã đủ điều kiện public release.

## 4. Khi nào chọn closed testing?

**Closed** phù hợp cho nhóm tester được mời rõ ràng và kế hoạch **beta có thời gian quan sát**:

- Kiểm **sử dụng thật nhiều ngày**, nhiều bản cập nhật và nhiều thiết bị/phiên bản Android.
- Thu phản hồi về **onboarding, ngữ nghĩa sync, khôi phục lỗi, tốc độ và khả năng tiếp cận**.
- Theo dõi crash/ANR trong thời gian dài và tác động network/doze/battery optimization.
- Kiểm **migrations** khi user có Room database đang tồn tại, không chỉ fresh install.
- Quan sát WorkManager/outbox với tài khoản test và điều kiện mạng thực tế có kiểm soát.
- Cần chứng cứ closed-testing hoặc quy trình production access khi chính sách Play áp dụng cho loại tài khoản phát triển đó.

### Kịch bản mẫu C1 — beta theo chu kỳ sử dụng

~~~text
Build: Notes 1.4.0-beta.2, versionCode=140042
Tester: 40 tài khoản giả định đã được mời
Thời lượng kế hoạch QA: 14 ngày giả định
Phạm vi:
  - Phone/tablet, API 26/29/33/35
  - Tài khoản với 0, 500 và 10.000 ghi chú giả
  - Lưu offline, retry, conflict, account switch
  - Nhận bản cập nhật mới, test Room migration
  - Font lớn, TalkBack, các ngôn ngữ hỗ trợ
  - Cung cấp feedback và xác nhận ca đã chạy
~~~

**40 người và 14 ngày không phải lời khẳng định điều kiện Google Play hiện tại.** Tài khoản mới có thể có điều kiện riêng với số tester **đã opted-in đủ điều kiện trong thời gian tối thiểu**; kiểm quy định đúng trong **Dashboard / Production access** của app. “Đã mời 40” không bằng “40 đã opt-in”, càng không bằng “40 đã sử dụng và hoàn thành ca test”.

### Khác biệt ở mức bằng chứng

Internal cho phép khẳng định: “Bản 140031 đã cài và chạy xong 8 ca smoke trên những máy cụ thể.” Closed có thể cho phép khẳng định: “Nhóm beta đã sử dụng phiên bản 140042 trong khoảng được ghi, xác nhận dữ liệu được giữ qua upgrade và cung cấp chỉ số/crash/feedback theo quy trình.” Cả hai **chỉ khẳng định điều đã đo**, không gắn nhãn PASS cho thiết bị chưa chạy.

## 5. Bảng so sánh để ra quyết định

| Tiêu chí | Internal | Closed |
|---|---|---|
| Người dùng chính | Nhóm kỹ thuật/QA/PM | Tester được mời, có thể là người dùng đại diện |
| Thời gian phản hồi mong muốn | Nhanh, nhiều vòng ngắn | Dài hơn để quan sát usage/updates |
| Quy mô tổ chức | Thường ít người, hỗ trợ trực tiếp | Quản lý nhóm, kênh feedback và consent rõ |
| Chất lượng build tối thiểu | Cài được và không nguy hiểm cho dữ liệu | Ổn định để nhóm sử dụng nhiều ngày |
| Trọng tâm | Build/install/startup/smoke/regression | Behavior, retention, usability, migration, device diversity |
| Enrollment | Cần tester access đúng track | Cần audience/opt-in đúng closed track |
| Quản lý version | versionCode hợp lệ và test update | versionCode hợp lệ, test nhiều chu kỳ update |
| Tác động bug | Nhỏ hơn, dễ điều tra trực tiếp | Có thể ảnh hưởng nhiều người và dữ liệu bền vững |
| Chính sách/duyệt | Theo quy tắc internal hiện hành | Theo quy tắc closed hiện hành; có thể thêm review |
| Không thay thế | Closed eligibility/production readiness | Production review/rollout và monitoring |

## 6. Trường hợp phải chặn trước khi lên bất kỳ testing track nào

Dù audience nhỏ, hãy sửa trước những lỗi sau:

- **Crash startup chắc chắn**, cài không được AAB hoặc signer/configuration sai.
- **Room data loss, migration destructive ngoài ý muốn**, logout A/login B làm lộ ghi chú chéo.
- **Access token/secret/PII** nằm trong log, screenshot thử nghiệm hoặc artifacts chia sẻ.
- **Upload WorkManager không idempotent** khiến ghi chú/attachment bị nhân bản hay hỏng.
- **Thiếu chính sách dữ liệu, khai báo permission, app access, Data safety** quan trọng đối với review.
- **Sai backend environment**: tester có thể xóa/chỉnh dữ liệu production thật.
- Không có một **người chịu trách nhiệm rollback/hỗ trợ tester** hoặc không có cách ghi lỗi và xác nhận version đã cài.

Internal là testing, **không phải ngoại lệ cho bảo mật hoặc quyền riêng tư**. Một bản test có thể vẫn được Play kiểm tra chính sách và bị chặn phân phối nếu chưa đạt điều kiện cần thiết.

## 7. Chuẩn bị trước khi mở Play Console

Một bản có thể tải qua Play cần nhiều thứ hơn nút **Create release**. Tùy trạng thái app, Console có thể yêu cầu các mục thiết lập khác nhau trước khi release được submit hoặc có thể phát cho tester.

| Thành phần | Kiểm tra thực tế | Lỗi thường thấy |
|---|---|---|
| **Developer account** | Quyền truy cập Console, trạng thái xác minh và chính sách | Tài khoản chưa đủ quyền hoặc yêu cầu xác minh |
| **Ứng dụng trên Console** | Đúng package name và app listing | Tạo nhầm app/package khiến tester nhận gói khác |
| **Play App Signing** | App signing key/upload key theo quy trình Play | Mất upload key, lỗi ký, nhầm chứng chỉ |
| **AAB** | Artifact release-like hợp lệ, build được | Upload APK/variant không đúng quy trình app |
| **versionCode** | Tăng hợp lệ theo luồng cập nhật | Người dùng không thể update do versionCode cũ |
| **Permissions/policy** | Khai báo dữ liệu, quyền, quảng cáo/nội dung phù hợp | Review bị chặn hoặc gây rủi ro privacy |
| **App access** | Hướng dẫn test login hợp lệ cho reviewer nếu cần | Reviewer không vượt được màn đăng nhập |
| **Store metadata** | Tên, icon, ảnh chụp, listing và khai báo bắt buộc theo trạng thái app | Console báo còn task chưa hoàn thành |
| **Tester accounts** | Google account hợp lệ, audience/opt-in phù hợp | Tester cài không được dù AAB đã upload |
| **Backend test** | Môi trường/credentials và dữ liệu giả | Lẫn dữ liệu production, beta đụng khách hàng thật |
| **Support/feedback** | Cách gửi issue, owner, mã build trong báo lỗi | Có lỗi nhưng không tái hiện được |

**Không tự kết luận mọi mục bắt buộc y hệt cho tất cả track.** Console hiện các bước phụ thuộc loại app, tài khoản, chính sách và tình trạng phát hành. Muốn biết còn thiếu gì, xem **Publishing overview/Dashboard** và thông báo của app, không đoán từ một video hướng dẫn cũ.

### Quyền của thành viên dự án

Phân biệt tài khoản **người có quyền upload/quản trị release trên Console** với tài khoản **tester được mời cài app**. Người có quyền Console không tự được coi là tester đã opt-in; tester không cần và không nên được cấp quyền chỉnh sửa Play release. Áp dụng **least privilege**: chỉ người phụ trách phát hành được rollout/promote/halt.

## 8. Tạo AAB gần production, không mang debug behavior

App Notes build bằng Gradle có thể dùng **release build type** với minify/shrinking theo cấu hình sản phẩm. Tên variant và cách ký phụ thuộc project.

~~~kotlin
android {
    defaultConfig {
        applicationId = "com.example.notes"
        versionCode = 140042
        versionName = "1.4.0-beta.2"
    }

    buildTypes {
        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = true
            isShrinkResources = true

            // Chỉ thêm proguardFiles, signingConfig
            // và release settings thật của dự án.
        }
    }
}
~~~

Các số trong ví dụ chỉ để giải thích. Khi phát hành thật phải giữ **cùng applicationId** và **signature/update compatibility** của app, dùng upload key đúng quy trình Play App Signing. Không nhét **password, API token hay keystore credentials** vào build.gradle.kts, Git hoặc tài liệu phát hành. Dùng kho bí mật bảo mật của CI.

Lệnh tạo bundle (thường dùng khi module tên app):

~~~bash
./gradlew :app:bundleRelease
~~~

Trên Windows PowerShell sử dụng wrapper **gradlew.bat**. Đầu ra thường là một file **.aab** trong build/outputs/bundle của module/variant; đường dẫn thực phụ thuộc Gradle và flavors. **Lệnh trên là minh họa, không được chạy trong tác vụ viết bài.**

### Release-like khác debug như thế nào?

- **debuggable=false**.
- R8/ProGuard/resources theo chính sách release thực.
- Không có debug network override, debug shortcuts hay fake authorization lộ dữ liệu.
- Cùng Room schema/migrations/WorkManager code mà ứng dụng định phát hành.
- Có cấu hình analytics/crash logging phù hợp consent và Data safety.
- Feature flags/remote config test được **ghi rõ** nếu khác production.
- Signing/upload pipeline và manifest thực được kiểm lại từ artifact, không suy từ tên variant.

Một bản closed chứa flag “skip login=true” có thể giúp test screenshot, nhưng **không chứng minh luồng authentication thật**. Nếu dùng flag để cô lập biến, ghi nó là một **kịch bản khác** và có bản test tương đương production để nghiệm thu.

## 9. VersionCode, versionName và đường cập nhật

**versionName** là nhãn hiển thị (ví dụ 1.4.0-beta.2), còn **versionCode** là giá trị Android/Play dùng để xác định thứ tự phiên bản và đủ điều kiện cập nhật. Người dùng đã có bản với versionCode cao hơn thường **không thể cập nhật ngược** xuống bản code thấp hơn qua đường cập nhật thông thường.

Ví dụ một kế hoạch phiên bản giả định:

| Track/build | versionName | versionCode | Ghi chú |
|---|---|---:|---|
| Production hiện tại | 1.3.0 | 130000 | Người dùng phổ thông |
| Internal smoke | 1.4.0-i1 | 140031 | Kiểm cài/launch |
| Closed beta 1 | 1.4.0-b1 | 140040 | Beta lần đầu |
| Closed beta 2 | 1.4.0-b2 | 140042 | Cần nâng từ beta 1 |
| Candidate promote | 1.4.0-rc1 | 140050 | Chỉ khi đạt gate |
| Candidate sửa lỗi | 1.4.0-rc2 | 140051 | Có sửa code mới |

**Quy ước mã trên chỉ mang tính minh họa**; không áp đặt cố định các dải cho mọi dự án. Trước khi upload, kiểm versionCode chưa bị sử dụng theo điều kiện Play và đủ cao cho nhóm tester cần cập nhật. **Đừng tái dùng versionCode cho một AAB đã phát hành trên một track** rồi hy vọng Play thay binary âm thầm.

### Một tester tham gia nhiều track

Nếu tester vừa đủ điều kiện internal vừa closed/production, **đừng giả họ luôn nhận đúng build chỉ vì bấm closed opt-in link**. Cơ chế ưu tiên/eligibility phụ thuộc track membership, versionCode và trạng thái phân phối. Ở một số tình huống, việc tham gia internal có thể khiến tester không nhận được build closed như người quản lý mong đợi.

Phương pháp thực hành đáng tin cậy:

1. **Dùng tài khoản Google thử nghiệm riêng cho từng nhóm** khi cần xác minh track isolation.
2. Trước test, kiểm **release nào đang Available** và versionCode của chúng.
3. Kiểm tester đã **đúng opt-in/audience**.
4. Cài hoặc cập nhật **qua Play** bằng đúng tài khoản và đúng thiết bị.
5. Mở màn Diagnostics nội bộ của app để ghi **versionName/versionCode/build commit**, không để lộ thông tin nhạy cảm.
6. Khi cần đổi track, kiểm cách **rời track trước** và tác động của versionCode. Đừng yêu cầu downgrade nếu không có kế hoạch xóa dữ liệu/app hoặc migration phù hợp.
7. Chỉ đánh PASS khi **gói trên thiết bị đúng** phiên bản mà ca kiểm yêu cầu.

### Không xem việc gỡ app cài lại là phép thử upgrade

Gỡ app thường xóa dữ liệu app-private; một ca “gỡ rồi cài beta 2” **không chứng minh migration từ beta 1 sang beta 2**. Để kiểm Room migration và giữ outbox, phải:

- Cài bản cũ đúng signing lineage.
- Seed ghi chú, attachment, outbox trên bản cũ.
- Cập nhật **in place qua đường tương ứng** khi bản mới có versionCode phù hợp.
- Kiểm dữ liệu sau upgrade, không clear storage.
- Chỉ khi có lỗi và chủ đích test recovery mới gỡ app, nhưng **đổi tên ca** thành reinstall.

## 10. Quản lý tester: mời, opt-in, cài và chứng minh đã thử

Một nhóm kiểm thử đóng thành công không được đo bằng số email đã nhập vào Console.

~~~mermaid
flowchart LR
    I["Được mời vào danh sách"] --> O["Nhận liên kết và opt-in"]
    O --> E["Đủ điều kiện, thấy bản trên Play"]
    E --> D["Cài/cập nhật đúng versionCode"]
    D --> A["Mở và chạy kịch bản"]
    A --> F["Gửi feedback + evidence"]
~~~

Năm mốc này có thể lệch nhau. Một người **được mời** chưa chắc opt-in; người opt-in chưa chắc cài; người cài chưa chắc chạy hết ca; người chạy hết ca có thể chưa gửi feedback. Nếu tài khoản developer có yêu cầu cụ thể về **tester đủ điều kiện và thời gian tham gia closed testing**, phải tuân thủ **cách Play Console định nghĩa** chứ không tự dùng một bảng tính email làm bằng chứng thay thế.

### Danh sách và cách liên lạc

Tùy track/Console, nhóm tester có thể được quản lý bằng **email lists hoặc Google Groups** và link để tham gia. Phải dùng chính Google account mà tester đăng nhập vào Google Play trên thiết bị. Một email công việc có thể không trùng Google account trên điện thoại; kiểm trước khi gọi “không cài được”.

- Chỉ cấp quyền tham gia cho nhóm đã đồng ý điều khoản thử nghiệm.
- Không công khai opt-in link cho người ngoài khi nội dung beta nhạy cảm.
- Truyền thông rõ **mục tiêu, thời gian dự kiến, dữ liệu test, cách báo lỗi và đường rút khỏi beta**.
- Hướng dẫn tester **không nhập bí mật, hình ảnh cá nhân hoặc ghi chú nhạy cảm** nếu chưa có chính sách xử lý.
- Khi kết thúc, thu hồi/bảo trì danh sách theo chính sách và cho họ biết cách rời testing track.
- Không xuất danh sách tài khoản thật vào log/PR/repo có quyền xem rộng.

### Mẫu thư mời làm rõ hành động

~~~text
Chủ đề: Mời tham gia kiểm thử đóng Notes 1.4

1. Dùng tài khoản Google đã đăng ký cho chương trình thử.
2. Mở liên kết tham gia được cung cấp riêng.
3. Xác nhận tham gia, sau đó cài/cập nhật trên Google Play.
4. Vào Settings → About trong Notes, ghi versionCode.
5. Dùng tài khoản thử nghiệm A (thông tin cấp qua kênh an toàn).
6. Thực hiện các ca offline/upgrade được phân công.
7. Gửi issue gồm Android API, model, steps, expected/actual.
8. Không gửi token, mật khẩu hay nội dung ghi chú cá nhân.
9. Khi kết thúc, có thể rời chương trình theo hướng dẫn.
~~~

**Không phát minh liên kết opt-in hoặc email**. Play Console cung cấp URL cụ thể cho app/track sau khi cấu hình; chỉ chia sẻ link đó khi release và audience đã sẵn sàng theo đúng trạng thái.

## 11. Trình tự đưa bản lên internal testing

Tên tab/nhãn có thể khác theo phiên bản Console; nguyên tắc là vào **Testing → Internal testing** của ứng dụng đúng package và cấu hình audience/release.

1. **Kiểm prerequisites:** ứng dụng đúng package, quyền Console, compliance và AAB release-like.
2. **Tạo/chọn nhóm tester:** email list/Group hợp lệ theo UI Console, không cấp quyền quản trị cho tester.
3. **Tạo release internal:** upload AAB có versionCode mới, kiểm artifact processing, release name và notes.
4. **Xem warnings/errors:** Play App Signing, policy, permission declarations, target API, device support. Không bỏ qua lỗi blocking.
5. **Submit và đưa release vào trạng thái đủ điều kiện phân phối:** các bước review/publishing tùy app; kiểm status chứ không suy đã live ngay sau upload.
6. **Lấy opt-in/testing link do Play cấp**, gửi riêng cho testers đã chọn.
7. **Tester dùng đúng Google account** để tham gia, cài và xác nhận bản trên thiết bị.
8. **Chạy smoke:** cold startup, login test, Compose navigation, Room save/offline, WorkManager pending/ACK.
9. **Ghi evidence** theo build/versionCode, thiết bị, ca kiểm và actual result.
10. **Quyết định sửa/tiếp tục:** nếu có lỗi chặn, tạo build mới, không đổi binary của versionCode đã có.

### Tiêu chí “internal đã chạy được”

Không chỉ vì release status ở Console là Available. Đội nên xác minh:

- Có ít nhất một thiết bị **đã cài qua Play** đúng build.
- App startup và permission prompts hoạt động theo API được kiểm.
- Ghi chú local lưu và đọc lại được, không mất do lifecycle.
- Đồng bộ không phá dữ liệu/account scope.
- Không có crash nghiêm trọng trong tập ca được chạy.
- Tester đã ghi bằng chứng, không chỉ nhắn “mình thấy app lên”.

### Khi cần vòng sửa nhanh

Lặp **build → AAB → internal release mới → tester update → rerun ca fail và smoke**. Đảm bảo người thử đang nhìn bản mới (versionCode), tránh báo “fix chưa có tác dụng” khi máy vẫn cài bản cũ hoặc Play chưa phân phối bản mới.

## 12. Trình tự đưa bản lên closed testing

Cũng từ ứng dụng đúng package, vào **Testing → Closed testing**, tạo/chọn track phù hợp nếu Console cho phép nhiều track closed.

1. **Chốt mục tiêu và cửa sổ quan sát:** ví dụ hai tuần sử dụng offline với nhóm khách hàng thử; không chọn closed chỉ vì nội bộ quá tải.
2. **Lập audience và consent:** email list/Google Group, phân vai người kiểm, quy định dữ liệu và feedback.
3. **Xác nhận trạng thái quyền/production access** của tài khoản developer, các điều kiện closed testing riêng nếu hiện có.
4. **Chuẩn bị AAB ổn định hơn internal**, kiểm signing/versionCode/policy declarations/backend/test accounts.
5. **Tạo release closed** đúng track, ghi release notes rõ những chức năng cần thử và known issues không nguy hiểm.
6. **Submit review/publishing theo Console**, theo dõi status In review/Available và khả năng phân phối; không hứa ngày xuất hiện chính xác.
7. **Cung cấp opt-in URL chính xác**, hướng dẫn tester tham gia bằng tài khoản Play trùng audience.
8. **Kiểm version của tester** sau khi cài; giải quyết xung đột internal/closed nếu tester thuộc nhiều nhóm.
9. **Giao kịch bản nhiều ngày** với dữ liệu giả và các điều kiện mạng/API.
10. **Theo dõi crash/ANR, feedback, completion và opt-in eligibility** theo chính sách/định nghĩa đang áp dụng.
11. **Tạo release closed mới** khi fix bug, kiểm upgrade giữ Room state, không ép tester clear data mỗi lần.
12. **Kết thúc có chủ đích:** tổng hợp kết quả, quyết định sửa/giữ closed/chuẩn bị production. Không tự động promote chỉ vì đủ thời gian theo lịch QA.

### Điều không nên làm

**Không cho một bản closed kém ổn định tới hàng trăm người** chỉ vì kênh “chưa public”. Số liệu Closed có thể từ người thật đang dùng mỗi ngày; nếu migration xóa note hoặc backend đồng bộ sai tài khoản, thiệt hại có thể nghiêm trọng hơn một buổi smoke của nhóm dev.

## 13. Release notes và mã hóa kịch bản kiểm thử

Một release note có ích cho tester cho biết **thay đổi, mục tiêu kiểm, giới hạn và cách phản hồi**; không chỉ ghi “Bug fixes”.

~~~text
Notes 1.4.0-beta.2 — closed testing
Build: versionCode 140042

Thay đổi:
- Sửa lưu offline khi Activity bị tạo lại.
- Giảm retry trùng của WorkManager outbox.
- Sửa bàn phím che nút Lưu ở font lớn.

Cần thử:
1. Tạo note offline, force-stop/mở lại, kiểm dữ liệu.
2. Chuyển mạng offline → online, kiểm operation không lặp.
3. Từ beta.1 cập nhật lên beta.2 mà không gỡ app.
4. Android 13+: từ chối thông báo, chức năng ghi chú vẫn chạy.

Giới hạn đã biết:
- Chỉ test với tài khoản thử; không nhập dữ liệu cá nhân.

Báo lỗi:
- Ghi Android API/model, build code, bước và actual result.
- Không gửi token, ảnh/ghi chú thật.
~~~

**versionCode và tên bản chỉ là ví dụ.** Người phụ trách phát hành phải đảm bảo release notes trên Play không tiết lộ chi tiết backend bí mật và không hứa chức năng chưa có. Một closed release có thể dùng nhiều vùng ngôn ngữ của Play Console nếu product hỗ trợ localization; giữ thông tin tester dễ hiểu.

## 14. Những trạng thái tester và release dễ bị hiểu nhầm

Một tester nhắn “Tôi không thấy app trong Play Store” **không luôn có nghĩa AAB lỗi**. Cần kiểm nhiều điều kiện độc lập:

| Trạng thái thực | Câu hỏi cần xác minh | Hướng xử lý |
|---|---|---|
| **Invited** | Email/Group đúng tài khoản Google trên thiết bị? | Kiểm audience, cách đăng nhập Play |
| **Opted-in** | Tester đã bấm tham gia qua URL đúng track? | Hướng dẫn opt-in, kiểm link |
| **Eligible** | Quốc gia, device/API, cấu hình track và release phù hợp? | Kiểm device catalog/eligibility, release status |
| **Release available** | Upload đã xử lý, review/publish xong theo Console? | Đọc trạng thái Console, không đoán thời gian |
| **Installed** | Tên app/package/versionCode trong About đúng? | Kiểm Play listing, bản đang cài |
| **Updated** | VersionCode mới đủ điều kiện thay bản cũ? | Kiểm mã phiên bản và tài khoản/track |
| **Executed** | Đã chạy ca theo fixture thực? | Thu test log, feedback, crash |
| **Evidence received** | Có steps, expected/actual, môi trường? | Không thay bằng “đã bấm thử” |
| **Production eligible** | Tài khoản/app có đáp ứng điều kiện production access? | Xem Console và yêu cầu chính thức của account |

**Một link opt-in không tự vượt qua policy review, restricted countries, signing hoặc device compatibility.** Khi bản test chưa Available, gửi link cho hàng trăm người chỉ tạo thêm support requests.

### Tester chuyển từ internal sang closed

Trước khi đổi nhóm, cần kiểm bản đang cài thuộc **mã version nào**. Nếu internal build có versionCode cao hơn closed build, user có thể không nâng/cài đúng bản closed theo đường update bình thường. Có thể dùng tài khoản riêng cho mỗi track hoặc lập kế hoạch versionCode và chuyển nhóm rõ ràng; **không bắt người kiểm xóa Room** để vượt lỗi versionCode rồi vẫn gọi đó là regression migration.

**Cơ chế ưu tiên khi cùng tài khoản có nhiều quyền track** phải kiểm bằng trạng thái Console/thiết bị và hướng dẫn hiện hành của Google Play, không tự xây quy tắc “beta luôn ưu tiên” trong tài liệu hoặc code app.

## 15. Quality gate cho internal: nhanh nhưng có tiêu chí

Vì mục đích internal là phản hồi sớm, không cần một tuần quan sát cho mọi bug fix. Nhưng ít nhất nên có **điều kiện rõ** để chuyển sang closed.

### Gate mẫu I-GATE

| Kiểm tra | Điều kiện PASS | Bằng chứng |
|---|---|---|
| Bundle | AAB cài thành công qua Play, versionCode đúng | App About + Console release |
| Khởi động | Không crash trên thiết bị được phân công | Launch smoke + crash reporting |
| Điều hướng | Danh sách → editor → Back đúng, không mất nháp | Test steps + screenshot giả |
| Room | Tạo note offline, process restart còn note | DB assertion/UI sau relaunch |
| WorkManager | Outbox pending và ACK đúng khi có mạng | Work state + server/test data |
| Permission | Từ chối POST_NOTIFICATIONS không chặn Save | Android 13+ test |
| Authz | User B không đọc/sửa note A | Client+backend integration evidence |
| Data safety | Không xuất token/note thật trong logs | Log review |
| Review | Không có blocking policy/release error | Console status |
| Blocking bugs | Không có P0/P1 chưa xử lý theo policy đội | Defect tracker |

Các ngưỡng P0/P1 là **quy tắc quản trị của đội**, không phải thuật ngữ bắt buộc Play. Internal gate có thể **FAIL** dù app cài được, ví dụ sau khi bật mạng WorkManager upload trùng operation hoặc ghi chú của A xuất hiện dưới B.

### Ghi nhận bằng chứng theo trường hợp

~~~text
Run: I1-2026-12-15-A
Track: internal
Build: Notes 1.4.0-i1 / 140031
Device: Pixel giả định, Android API 33
Tester: qa-device-03 (tài khoản giả)
Network: offline → online
Case: I-ROOM-04
Expected: note-42 giữ sau relaunch, một ACK
Actual: note giữ, một ACK
Evidence: log đã làm sạch dữ liệu + note ID giả
Status: PASS
~~~

Dữ liệu này là **mẫu báo cáo**, không phải một lần chạy thực. Log chỉ ghi ID giả/trạng thái, không in content ghi chú hoặc auth token.

## 16. Quality gate cho closed: nhiều chu kỳ, nhiều góc nhìn

Closed cần một cổng chất lượng riêng, bởi lỗi không xuất hiện trong 5 phút đầu có thể xuất hiện khi người dùng làm việc vài ngày.

| Rủi ro | Kiểm theo closed | Tiêu chí lựa chọn |
|---|---|---|
| **Data loss** | Upgrade, process death, app offline nhiều ngày | Không mất note/outbox hợp lệ |
| **Sync correctness** | Nhiều lần retry/worker restart/conflict | Idempotent và phân quyền đúng |
| **Crash/ANR** | Theo dõi theo thiết bị/version và nhiều ngày | Đạt ngưỡng đã định trước |
| **Performance** | Startup và scrolling theo device tiers | Không regression vượt budget đã đo |
| **Usability** | Nút Lưu, loading/error, onboarding, permission denied | Người dùng hiểu kết quả và hoàn thành flow |
| **Accessibility** | TalkBack, font lớn, keyboard | Các thao tác quan trọng vẫn dùng được |
| **Compatibility** | API thấp nhất/higher API, tablet | Các đường chính không bị gãy |
| **Privacy** | Consent, log, account isolation, data deletion | Không rò dữ liệu thật; tuân chính sách |
| **Updates** | Beta1 → Beta2 không clear data | Version update/migration đúng |
| **Opt-in/eligibility** | Đúng nhóm tester và điều kiện Console | Bằng chứng theo quy tắc áp dụng |
| **Feedback** | Có kênh xử lý issue, tái hiện và release notes | P0/P1 được giải quyết |

**Ngưỡng minh họa của đội**: không có P0/P1 chưa xử lý; các ca bắt buộc về offline, migration, account isolation đạt; crash/ANR và startup được so với baseline theo đúng thiết bị/dữ liệu; đủ feedback từ nhóm đại diện. Không có một tỷ lệ duy nhất phù hợp mọi app và mọi thiết bị.

**Không dùng số người opt-in thay chất lượng chức năng**. Nếu một chương trình beta đủ điều kiện account nhưng Room migration làm mất dữ liệu, **production vẫn không nên được mở**. Ngược lại nếu mọi test kỹ thuật PASS nhưng Console còn yêu cầu chính sách/tài khoản chưa hoàn thành, **không tự cho phép public release**.

## 17. Kịch bản closed quan trọng: offline-first Notes

Đây là nhóm test riêng cho stack **Room + WorkManager** thay vì chỉ xem nút hoạt động trên bản beta.

### Chuỗi C-OFFLINE-01: lưu offline rồi đồng bộ

~~~mermaid
sequenceDiagram
    actor T as Tester
    participant U as Compose UI
    participant V as ViewModel
    participant D as Room
    participant W as WorkManager
    participant S as Test server
    T->>U: Bật airplane mode và tạo note-42
    U->>V: Save
    V->>D: Transaction note + outbox
    D-->>U: SavedLocal / PendingSync
    T->>U: Đóng/mở lại
    D-->>U: Note còn trên thiết bị
    T->>U: Bật mạng
    W->>D: Đọc outbox pending
    W->>S: Gửi operationId cố định
    S-->>W: ACK
    W->>D: Mark ACK đúng account
    D-->>U: Synced
~~~

**Điều cần kiểm:**

1. Trong lúc offline, ghi chú không mất và UI nói **Đã lưu trên thiết bị / Chờ đồng bộ**, không nói đã ACK server.
2. Process restart không làm mất note/outbox.
3. Khi có mạng, **mỗi operation có idempotency key ổn định**, không tăng số note trên server do retry.
4. Nếu server từ chối 401/403, worker không áp dụng ACK cho sai tài khoản và app có đường phục hồi hợp lý.
5. User A logout/login B trước khi response A về thì UI/Room của B không được nhận note hoặc ACK của A.
6. Nếu notification bị deny, việc ghi note và sync **vẫn đúng**, chỉ thiếu alert hệ thống tùy chọn.
7. Bằng chứng backend phải từ server/test environment, không suy từ Fake API trả 200.

### Vì sao closed tốt cho kịch bản này?

Nhiều lỗi WorkManager xuất hiện khi máy bị giới hạn nền, app đóng nhiều giờ, network chập chờn hoặc user đổi tài khoản sau một ngày. Internal smoke rất cần nhưng **không thay tất cả những trạng thái đó**. Closed có nhóm thiết bị và thời gian để quan sát, vẫn phải dùng **server test** và dữ liệu giả an toàn.

### Kịch bản C-CONFLICT-02: hai thiết bị sửa một note

- Thiết bị A offline sửa note-42.
- Thiết bị B online sửa cùng note-42 ở tài khoản test được phép.
- A lên mạng; server báo xung đột theo contract.
- App áp đúng chính sách conflict resolution, không im lặng ghi đè hoặc mất dữ liệu.
- UI thông báo rõ **cần user xử lý** nếu nghiệp vụ yêu cầu.

**Không gắn cho closed một khả năng “tự giải quyết conflict” chỉ vì track beta**; đó là logic ứng dụng phải có và cần backend integration tests.

## 18. Kịch bản nâng phiên bản và Room migration

Một trong những bằng chứng giá trị của closed là cập nhật **in place** khi dữ liệu đã có:

~~~text
T0: Cài Notes beta.1, versionCode=140040
T1: Tạo 500 note giả, 12 pending outbox operations
T2: Đóng app, không xóa storage
T3: Phân phối beta.2, versionCode=140042 qua closed track
T4: Người dùng update qua Play, không uninstall
T5: App mở và chạy Room migration nếu schema thay đổi
T6: Cùng 500 note còn đọc được, không mất data
T7: Khi mạng có, 12 operations được xử lý không duplicate
~~~

Nếu beta.2 không chứa migration path hợp lệ hoặc destructive migration làm mất data, **FAIL**. Nếu tester đã gỡ app ở T3, ca này **không còn đo update/migration**, phải chạy lại. Nếu tester đổi track và không nhận beta.2 vì versionCode/app eligibility, đó là **lỗi setup phân phối**, chưa chứng minh migration PASS hay FAIL.

### Kiểm thêm theo phiên bản Android

| Thiết bị | Đường cần kiểm |
|---|---|
| API thấp nhất app hỗ trợ | Install/update, storage, permissions cũ |
| API 26+ | NotificationChannel và background behavior |
| API 33+ | POST_NOTIFICATIONS deny/grant; Save không bị chặn |
| API 35+ khi target mới | Edge-to-edge/insets/Back/permission tương ứng |
| Tablet/foldable theo phạm vi | Compose adaptive và draft giữ khi resize |
| Thiết bị RAM thấp | Startup, paging/danh sách, memory pressure |

Đây là **mốc kỹ thuật gợi ý** cho app minh họa, không thay ma trận dựa trên minSdk/targetSdk thực và yêu cầu SDK tại thời điểm phát hành. Một ca “API 33 PASS” không tự xác nhận API 26 hoặc 35 PASS.

## 19. Chính sách dùng tài khoản và dữ liệu thử nghiệm

Tester thuộc chương trình đóng **không tự đồng nghĩa là nhân viên**, vì vậy phải xử lý dữ liệu và quyền như người dùng thực.

### Cách cấp dữ liệu test

- Tạo **tài khoản sandbox** không có quyền truy cập dữ liệu khách hàng thật.
- Nếu có nhiều tài khoản A/B, tạo **workspace và note IDs giả** để kiểm phân quyền.
- Không gắn một tài khoản chung có quyền admin production cho hàng chục tester.
- Không gửi mật khẩu/refresh token qua release notes, Issues công khai hoặc log.
- Có chính sách **reset và hủy dữ liệu** sau beta, không xóa nhầm dữ liệu thật.
- Cho tester biết thông tin nào được thu: crash logs, diagnostic IDs, thiết bị, thông tin phản hồi; thực hiện theo Data safety/consent liên quan.
- Kết hợp **Test account + backend environment** trong định nghĩa kịch bản; track riêng không tự tách dữ liệu server.
- Với ứng dụng xử lý ảnh/tệp, dùng fixture giả không chứa vị trí EXIF thực hoặc nhận dạng người thật.

### Có nên cho tester dùng tài khoản cá nhân của họ?

Nếu sản phẩm và chính sách đã được thiết kế cho closed beta thực tế, có thể cần thử trải nghiệm tài khoản cá nhân với consent phù hợp. Nhưng với bài học và các ca có xóa/migration/rollback, dùng **dữ liệu giả** là lựa chọn an toàn. **Không yêu cầu tester đưa ảnh, ghi chú hoặc mật khẩu thật chỉ để kiểm hành vi bản phát hành.**

## 20. Kiểm thử tính năng Play-specific: không chỉ cài APK là xong

Một số tính năng phụ thuộc Google Play distribution hoặc quyền account Play:

| Tính năng | Cần kiểm gì | Ranh giới bằng chứng |
|---|---|---|
| **Play App Signing** | Install/update package và signing lineage | Cài adb với debug key không tương đương |
| **In-app updates** nếu app dùng | Track eligibility, version availability, user flow | Fake response chỉ chứng minh UI |
| **In-app review** nếu dùng | API không làm crash, prompt theo chính sách platform | Không ép hiển thị prompt mọi lần |
| **Play Billing** nếu có | Product/test purchase/license testers và trạng thái mua | Không dùng tiền/đơn thật ngoài kế hoạch; track test và license testing khác nhau |
| **Deep links/app links** | Verified links, navigation, authz theo release build | Một Intent debug không chứng minh verification thực |
| **Push/notifications** | Quyền Android, token, backend environment, channel | Không dùng thông báo thật có PII |
| **Device catalog** | Thiết bị đủ điều kiện thực theo manifest/features/ABI | Không kết luận từ một emulator |
| **Pre-launch report** | Lỗi thiết bị/khả năng tiếp cận/performance được công cụ phát hiện | Không thay test nghiệp vụ/authorization |

**Testing track và license testing có thể là hai cấu hình khác nhau**. Nếu Notes về sau có Billing, đừng giả “đã vào closed” sẽ tự khiến mọi mua hàng trở thành test transaction; phải xác nhận tài khoản test, sản phẩm và trạng thái theo tài liệu Play Billing.

### Play review và app access

Khi app cần login để vào Notes, nên cung cấp **hướng dẫn truy cập app cho reviewer** nếu Console yêu cầu, bằng tài khoản thử nghiệm hợp lệ không chứa dữ liệu thật. Không tạo cổng backdoor cho review và không nhét mật khẩu production trong mô tả công khai. Các quy trình review/policy có thể áp dụng cho bản testing, tùy trạng thái app và chính sách.

**Không hứa thời gian review cố định**. Một release có thể bị yêu cầu bổ sung thông tin hoặc khai báo; chỉ khi Console thể hiện trạng thái đủ phân phối và tester kiểm cài được mới coi đường phát hành hoàn tất.

## 21. Đo chất lượng beta: định nghĩa chỉ số trước khi đếm

Một nhóm có 40 người được mời nhưng chỉ 8 người cài app sẽ mang ý nghĩa khác một nhóm 40 người sử dụng thường xuyên. Trước khi lập dashboard, hãy định nghĩa **mẫu số** cho từng chỉ số.

| Chỉ số | Định nghĩa minh họa | Cạm bẫy |
|---|---|---|
| **Invited** | Số account có trong audience list tại thời điểm xét | Không phải số người đã tham gia |
| **Opted-in** | Số tài khoản đủ điều kiện đã xác nhận tham gia theo Play | Không phải người đã cài |
| **Installed/eligible** | Thiết bị/tài khoản nhìn thấy và cài đúng build | Có thể có nhiều thiết bị/account |
| **Activation** | User chạy app và hoàn thành một hành động xác định | Cần consent và định nghĩa event rõ |
| **Scenario completion** | Tester thực hiện đầy đủ bước và có evidence | Không đo chỉ bằng nút mở app |
| **Crash-free** | Theo cách tổng hợp của nguồn crash reporting | Chỉ số trên số user/session khác nhau |
| **ANR** | Theo Play/analytics và phạm vi phiên bản/device | Không đồng nghĩa số crash |
| **Feedback resolved** | Issue đã tái hiện, fix, xác minh ở build mới | Không phải mọi issue được đóng đều đã sửa |
| **Upgrade success** | Cập nhật giữ dữ liệu qua versionCode tăng hợp lệ | Không đo bằng uninstall/reinstall |
| **Retention/daily use** | Theo thời gian, chỉ khi sản phẩm và consent cho phép | Nhóm beta nhỏ dễ thiên lệch |

### Bảng dữ kiện giả định

~~~text
Closed group được mời:            40 tài khoản
Đã bấm opt-in hợp lệ:             32 tài khoản
Đã cài đúng beta.2:               28 tài khoản
Đã làm xong bài offline C1:       21 tài khoản
Có feedback tái hiện được:        16 tài khoản
~~~

Các tỷ lệ trên **không cùng mẫu số**:

- Opt-in rate trong nhóm mời = **32/40 = 80%**.
- Install rate trong nhóm đã opt-in = **28/32 = 87,5%**.
- Hoàn thành C1 trong nhóm đã cài = **21/28 = 75%**.
- Hoàn thành C1 trên toàn nhóm được mời = **21/40 = 52,5%**.

**Không ghi “75% testers tham gia closed đã hoàn thành”** nếu định nghĩa “tham gia” là opted-in; khi đó số đúng là 21/32 ≈ **65,625%**. Ghi tỷ lệ theo mẫu số cụ thể.

Các số là ví dụ học thuật, **không phải dữ liệu thực từ Google Play Console** và không chứng minh đủ điều kiện production access. Nếu Play tính eligibility theo account opt-in liên tục, đó là một **quy tắc khác** so với số sự kiện cài app hay 21 người làm xong C1.

## 22. Pre-launch report và quan sát lỗi sau phân phối

Google Play có công cụ **pre-launch report** hoặc các báo cáo tự động tương ứng theo cấu hình app; kết quả có thể hỗ trợ phát hiện crash, vấn đề hiệu năng hoặc khả năng tiếp cận trên những thiết bị mà hệ thống thử được.

### Kết quả tự động có ích cho gì?

- Phát hiện **crash startup** hoặc exception ở các API/ABI khác.
- Phát hiện màn hình không hiển thị/kẹt navigation.
- Thấy một số vấn đề UI/khả năng tiếp cận và cảnh báo cấu hình.
- Phát hiện rủi ro tương thích thiết bị mà nhóm smoke chưa có máy.
- Cung cấp dấu hiệu để ưu tiên manual reproduction.

### Không chứng minh được gì?

- Backend phân quyền đúng cho account A/B và từng note.
- Room migration giữ mọi trường dữ liệu trên mọi schema cũ.
- WorkManager retry/idempotency đúng dưới mạng thật yếu trong nhiều ngày.
- Người dùng có hiểu khác biệt “Đã lưu trên thiết bị” với “Đã đồng bộ” hay không.
- Token/test credentials không bị lộ ở mọi log/endpoint.
- Không có bất kỳ lỗi nào chỉ vì report không phát hiện.

**Tự động phát hiện lỗi là tín hiệu, không thay test có assertions nghiệp vụ.** Nếu reviewer/robot không đăng nhập được, báo cáo tự động có thể chỉ đi qua login screen và bỏ toàn bộ phần Notes. App access/test credentials phải phù hợp và an toàn, không dùng tài khoản admin production.

### Quan sát sau khi closed đã Available

Ghi rõ **build và track** khi đọc kết quả. Một lỗi ANR từ build 140031 (internal) không tự chứng minh closed 140042 cũng có lỗi ấy; ngược lại nếu cùng stack trace vẫn xuất hiện ở 140042 thì cần điều tra.

Với crash/ANR, nên ghi:

- VersionCode/versionName, app package và rollout/track.
- Android API, device model/ABI và điều kiện reproduce.
- Stack trace đã làm sạch dữ liệu nhạy cảm.
- Tỷ lệ theo nguồn thống kê và cỡ mẫu.
- Liệu issue đã tồn tại trong baseline/production hay mới từ beta.
- Owner, mức nghiêm trọng, bản sửa và verification trên build mới.

**Không trộn số mẫu rất nhỏ với tỷ lệ chính xác có vẻ quá tự tin.** Ví dụ một crash trên 4 người sử dụng beta không đủ để ước lượng tỷ lệ crash sản phẩm cho toàn thị trường.

## 23. Khi closed beta có lỗi: sửa, tạm dừng hay thay bản?

Phải có một người chịu trách nhiệm nhận sự cố và quyết định:

~~~mermaid
flowchart TD
    R["Phát hiện bug trên testing track"] --> S{"Mức độ nghiêm trọng?"}
    S -->|"Data loss / privacy / authz / crash toàn bộ"| H["Chặn promotion, xem khả năng dừng/halt phân phối"]
    S -->|"Lỗi chức năng có workaround"| F["Tạo bản fix mới, thông báo tester"]
    S -->|"Lỗi nhỏ"| B["Ghi backlog theo gate"]
    H --> X["Xử lý incident và bảo vệ dữ liệu"]
    X --> F
    F --> V["Upload AAB có versionCode mới"]
    V --> T["Tester update, rerun case + regression"]
    T --> G{"Đạt gates?"}
    G -->|Không| R
    G -->|Có| P["Xem xét promotion"]
~~~

### Phân biệt ba thao tác

- **Ngừng/điều chỉnh phân phối** của testing release tùy chức năng Console có sẵn: giúp hạn chế **cài mới** hoặc thay đổi rollout, nhưng **không tự gỡ binary** trên các máy đã cài.
- **Tạo một bản sửa có versionCode mới**: người thử cập nhật để xác nhận fix, không thay binary của versionCode cũ.
- **Xử lý dữ liệu/backend incident**: nếu lỗi rò tài khoản hoặc hỏng note, phải xử lý server/repository, dọn ảnh hưởng, cảnh báo người dùng đúng chính sách; một bản update **không tự khôi phục dữ liệu** đã mất.

Không hứa nút “rollback closed” sẽ khiến mọi tester tự trở lại bản trước. **Downgrade** Android/Play có điều kiện chặt và có thể gây không tương thích Room schema; thông thường cần **fix-forward** với versionCode mới và migration/recovery được kiểm.

### Thông báo cho tester

~~~text
Notes closed beta.2 — thông báo kiểm thử
Vấn đề: bản hiện tại có nguy cơ lưu trùng một thao tác sync.
Trạng thái: ngừng nhận ca upload mới trong nhóm test theo hướng dẫn QA.
Hành động: giữ app/data, không gỡ cài đặt khi chưa có chỉ dẫn.
Bản khắc phục: sẽ được công bố qua closed track sau khi kiểm xác nhận.
Bằng chứng cần gửi: build code, note ID giả, operation ID giả, steps.
Không gửi token, mật khẩu, nội dung ghi chú thật.
~~~

Trong trường hợp incident thật, người phụ trách cần thông tin chính xác và thời điểm theo chính sách liên lạc; đoạn trên chỉ là mẫu học tập, không ám chỉ một incident đang xảy ra.

## 24. Promotion từ internal/closed không phải bấm nút mù

Một bản đạt internal gate có thể **được sử dụng làm đầu vào** cho closed; một bản đạt closed gate **có thể được xem xét** để phát hành production. Nhưng **mỗi bước đều có quyết định, review, version eligibility và điều kiện riêng của Console**.

### Quy trình đề xuất

1. **Freeze candidate**: xác định commit, AAB hash, versionCode, Room schema, Baseline Profile, version dependencies.
2. **Xác nhận track và build**: không lấy bản production cũ hoặc internal bản khác làm bằng chứng.
3. **Tổng hợp internal gate**: install/launch/smoke, crash nghiêm trọng, authz, offline Room.
4. **Tổng hợp closed gate** nếu đây là giai đoạn cần: đủ coverage, feedback, migrations, beta usage, crash/ANR và tiêu chí tester theo Console.
5. **Kiểm compliance**: Store listing, privacy/Data safety, app access, target SDK, permissions, Play signing, billing nếu có.
6. **Kiểm production access**: quyền phát hành production trong Console đã sẵn sàng hay chưa, có yêu cầu thêm hay không.
7. **Chọn artifact**: tái sử dụng bản đã test nếu Console hỗ trợ promote đúng binary, hoặc build mới phải được kiểm soát và xác minh tương đương.
8. **Submit/review theo UI Console**, chờ trạng thái thực; không coi đã click là đã phát hành.
9. **Rollout có kiểm soát** khi phù hợp và công cụ/policy cho phép; có người theo dõi crash/ANR sau release.
10. **Hậu kiểm production**: kiểm version distribution, live metrics, user feedback, migration ở các device tiers.

### Khi tái build từ cùng commit vẫn không hẳn là cùng artifact

Nếu AAB được build lại với compiler/plugin, signing, timestamp, resource packing hoặc dependencies khác, hash có thể khác và hành vi có thể khác. Tốt nhất có quy trình **reproducible build/provenance** và sử dụng đúng artifact đã nghiệm thu khi workflow cho phép. Nếu phải tái build, **ít nhất chạy smoke và xác minh cấu hình**, không chỉ ghi “cùng commit nên giống 100%”.

### Một quyết định production phải trả lời

| Câu hỏi | Tình trạng có thể quyết định |
|---|---|
| Không có data loss/security P0? | Không thì block |
| Offline/Room/WorkManager đã test thật? | Chưa thì bổ sung |
| Cập nhật giữ dữ liệu từ bản trước? | Chưa thì test migration |
| Android target/policy/reviewer access hợp lệ? | Chưa thì sửa Console/app |
| Closed requirement áp dụng đã đạt và có bằng chứng? | Chưa thì không suy production access |
| Crash/ANR và startup trong budget? | Chưa thì chẩn đoán |
| Có owner giám sát và kế hoạch xử lý incident? | Không thì chưa nên rollout |
| Tester feedback issue nghiêm trọng đã xác minh fix? | Chưa thì không promote |

**Production không phải phần thưởng cho đủ số ngày beta**. Quy định account là điều kiện cần khi áp dụng; **quality/correctness là trách nhiệm riêng** của đội.

## 25. Quy tắc chọn kênh có thể unit test

Quyết định track nên dựa trên **mục tiêu kiểm thử**, **đối tượng**, **điều kiện an toàn**, không dựa vào việc người phụ trách bấm track nào gần nhất. Có thể diễn đạt policy trong Kotlin thuần để review trong nhóm.

~~~kotlin
enum class PlayTestingTrack {
    INTERNAL,
    CLOSED
}

enum class TestPurpose {
    QUICK_SMOKE,
    TECHNICAL_REGRESSION,
    MULTI_DAY_BETA,
    REPRESENTATIVE_USER_FEEDBACK,
    UPGRADE_AND_RETENTION
}

data class TrackDecisionInput(
    val purpose: TestPurpose,
    val requiresExternalInvitedTesters: Boolean,
    val hasSafeTestAccounts: Boolean,
    val hasBlockingDataLossOrSecurityBug: Boolean
)

sealed interface TrackDecision {
    data class Use(
        val track: PlayTestingTrack
    ) : TrackDecision

    data class Block(
        val reason: String
    ) : TrackDecision
}

fun chooseTestingTrack(
    input: TrackDecisionInput
): TrackDecision {
    if (input.hasBlockingDataLossOrSecurityBug) {
        return TrackDecision.Block(
            "Phải sửa lỗi dữ liệu/bảo mật trước khi phân phối"
        )
    }

    if (!input.hasSafeTestAccounts) {
        return TrackDecision.Block(
            "Cần tài khoản và dữ liệu thử an toàn"
        )
    }

    val needsClosed =
        input.requiresExternalInvitedTesters ||
            input.purpose == TestPurpose.MULTI_DAY_BETA ||
            input.purpose ==
                TestPurpose.REPRESENTATIVE_USER_FEEDBACK ||
            input.purpose == TestPurpose.UPGRADE_AND_RETENTION

    return TrackDecision.Use(
        if (needsClosed) {
            PlayTestingTrack.CLOSED
        } else {
            PlayTestingTrack.INTERNAL
        }
    )
}
~~~

**Đây là policy minh họa của đội, không phải một thuật toán Google Play sử dụng**. Trong thực tế còn phải kiểm điều kiện Console, quyền production, audience limits, review và thời gian tổ chức. Đặc biệt một lỗi bảo mật/data-loss có thể khiến cả internal cũng không nên được phân phối, nên policy trả Block trước khi chọn track.

### Unit tests cho quyết định

~~~kotlin
class TrackDecisionPolicyTest {

    @Test
    fun smokeGoesToInternal() {
        val input = TrackDecisionInput(
            purpose = TestPurpose.QUICK_SMOKE,
            requiresExternalInvitedTesters = false,
            hasSafeTestAccounts = true,
            hasBlockingDataLossOrSecurityBug = false
        )

        assertEquals(
            TrackDecision.Use(
                PlayTestingTrack.INTERNAL
            ),
            chooseTestingTrack(input)
        )
    }

    @Test
    fun betaWithUsersGoesToClosed() {
        val input = TrackDecisionInput(
            purpose =
                TestPurpose.REPRESENTATIVE_USER_FEEDBACK,
            requiresExternalInvitedTesters = true,
            hasSafeTestAccounts = true,
            hasBlockingDataLossOrSecurityBug = false
        )

        assertEquals(
            TrackDecision.Use(
                PlayTestingTrack.CLOSED
            ),
            chooseTestingTrack(input)
        )
    }

    @Test
    fun unsafeBuildBlocksBothTracks() {
        val input = TrackDecisionInput(
            purpose = TestPurpose.QUICK_SMOKE,
            requiresExternalInvitedTesters = false,
            hasSafeTestAccounts = true,
            hasBlockingDataLossOrSecurityBug = true
        )

        assertTrue(
            chooseTestingTrack(input)
                is TrackDecision.Block
        )
    }

    @Test
    fun missingSafeAccountsBlocksBeta() {
        val input = TrackDecisionInput(
            purpose = TestPurpose.MULTI_DAY_BETA,
            requiresExternalInvitedTesters = true,
            hasSafeTestAccounts = false,
            hasBlockingDataLossOrSecurityBug = false
        )

        assertTrue(
            chooseTestingTrack(input)
                is TrackDecision.Block
        )
    }
}
~~~

**Giới hạn:** test policy trả INTERNAL/CLOSED chỉ chứng minh **quyết định nội bộ**. Nó không gọi Google Play Console, không cấp tester access, không kiểm versionCode, và không chứng minh app đã được duyệt. Dùng chúng để tránh quyết định tùy hứng; test phân phối Play vẫn cần được thực hiện trên Console và thiết bị.

### Tách điều kiện “nên chọn track” khỏi “có được phát hay không”

~~~mermaid
flowchart LR
    A["Purpose + risk + audience"] --> B["Policy: Internal / Closed / Block"]
    B --> C["Play Console prerequisites"]
    C --> D["AAB + versionCode + Signing"]
    D --> E["Review/Publishing status"]
    E --> F["Tester opted in + install"]
    F --> G["Test evidence"]
    G --> H["Promotion decision"]
~~~

Một hàm Kotlin chạy trên JVM không thể thay bằng chứng của các bước từ C đến H.

## 26. Ma trận 48 ca kiểm thử và quyết định độc lập

**Các ca dưới đây độc lập**: mỗi mã tạo môi trường, tài khoản Play, versionCode, backend fixture và trạng thái phát hành riêng. Không cộng dồn một opt-in hoặc bản đã cài từ ca trước. Với ca có T0–T3, chỉ các thời điểm đó nằm trong **một ca duy nhất**.

| Mã | Tình huống và dữ kiện riêng | Kết luận/điều cần kiểm |
|---|---|---|
| **T01** | 5 QA muốn test startup sau sửa bug | Ưu tiên **internal**, cần smoke evidence |
| **T02** | 30 người dùng được mời dùng Notes 10 ngày | Ưu tiên **closed**, cần feedback và opt-in |
| **T03** | PR nhỏ cần share APK ad-hoc ngay, không cần Play track pipeline | Internal app sharing/adb có thể phù hợp nhưng **không tương đương internal track** |
| **T04** | Muốn test audience beta mở cho mọi người đủ điều kiện | Xem xét **open**, không ép closed |
| **T05** | Bản đã đạt release gate và quyền production | Xem xét **production**, rollout có giám sát |
| **T06** | Internal build có lỗi rò token thật vào log | **Block**, không phân phối vì nhóm nhỏ |
| **T07** | Closed build chưa có test account an toàn | **Block**, chuẩn bị data/credentials giả |
| **T08** | Đã tải AAB lên nhưng Console báo review pending | Không báo Available/có thể cài ngay |
| **T09** | Tester có email trong list nhưng chưa opt-in | **Invited ≠ opted-in** |
| **T10** | Tester đã opt-in nhưng chưa cài | **Opt-in ≠ installed/used** |
| **T11** | Tester cài app nhưng chưa chạy offline flow | Không tính là **scenario completed** |
| **T12** | Google account trong Play khác email trong Group | Kiểm đúng account, audience và opt-in |
| **T13** | App closed có login, reviewer không có tài khoản test | Chuẩn bị **app access** nếu yêu cầu |
| **T14** | AAB được ký sai upload key | Khắc phục signing/Play App Signing, không đổi package tùy tiện |
| **T15** | Build mới dùng versionCode đã được upload | Tạo build code mới hợp lệ; không thay binary của version cũ |
| **T16** | Tester đang cài code 140050, closed code 140042 | Không gọi 140042 là update được qua Play mặc định |
| **T17** | Tester internal vừa được mời closed nhưng vẫn thấy internal | Kiểm track eligibility/precedence và build trên máy |
| **T18** | Beta2 versionCode cao hơn Beta1, cập nhật không gỡ app | Test **in-place upgrade** và giữ Room |
| **T19** | Tester gỡ Beta1 rồi cài Beta2 | Chỉ chứng minh reinstall, không chứng minh migration |
| **T20** | Beta1 có 500 note + 12 outbox, Beta2 nâng schema | Kiểm đủ note/outbox sau Room migration |
| **T21** | Lưu note offline trong internal, app restart | Ghi chú vẫn còn; SavedLocal không đồng nghĩa Synced |
| **T22** | Mạng trở lại, WorkManager retry một operation | Một ACK/idempotency đúng, không nhân đôi note |
| **T23** | User A logout rồi B login khi ACK A về | Không apply dữ liệu A sang phiên B |
| **T24** | Android 13 tester deny notification | Save/sync vẫn hoạt động, thiếu alert tùy chọn |
| **T25** | Closed tester dùng Android API thấp nhất | Kiểm API/permission/storage thật, không suy từ API 35 |
| **T26** | Closed tester dùng tablet/foldable | Kiểm Compose responsive, selected note và focus |
| **T27** | Font 200%, bàn phím mở, nút Save bị che | **FAIL** UI/compatibility, cần sửa |
| **T28** | TalkBack chỉ đọc “Button” cho nút Create | **FAIL** semantics; không coi là lỗi thẩm mỹ |
| **T29** | Internal test PASS trên 1 emulator API 35 | Không khẳng định mọi thiết bị/API PASS |
| **T30** | Pre-launch report không báo crash, backend authz chưa test | Không suy backend bảo mật đúng |
| **T31** | Closed beta có 1 crash trên 4 người dùng | Cỡ mẫu nhỏ, điều tra chứ không suy tỷ lệ toàn thị trường |
| **T32** | 40 invited, 32 opted-in, 28 installed | Opt-in 80% của invited; installed 87,5% của opted-in |
| **T33** | 21/28 installed hoàn thành test C1 | Completion 75% trên installed |
| **T34** | 21/32 opted-in hoàn thành test C1 | Completion ≈65,625% trên opted-in |
| **T35** | Closed testers cập nhật nhiều lần không giữ release notes | Thêm changelog/target build cho mỗi vòng |
| **T36** | Closed nhóm người thật nhưng backend trỏ production admin | Không phân phối; tách sandbox/quyền |
| **T37** | WorkManager báo “Synced” chỉ sau Room commit | **FAIL** nội dung trạng thái |
| **T38** | Fix bug chỉ sửa UI nhưng build dùng mock auth | Không dùng làm bằng chứng production authz |
| **T39** | Một tài khoản developer có yêu cầu closed eligibility | Làm theo điều kiện **Console của tài khoản**, không lấy thời lượng QA thay thế |
| **T40** | 40 người được mời nhưng chỉ 8 người opt-in | Không báo “40 người đã tham gia” |
| **T41** | Tester bị device-ineligible | Kiểm device catalog/manifest/API/country và track availability |
| **T42** | Internal release chạy xong 8 smoke cases | Chỉ kết luận đúng **8 ca/thiết bị đã chạy** |
| **T43** | Closed beta có security P0 dù đã đủ thời gian | **Block promotion**, xử lý incident |
| **T44** | Beta lỗi dữ liệu, người quản lý định rollback versionCode | Không hứa downgrade; xem halt/fix-forward và data recovery |
| **T45** | Tạo bản fix nhưng dùng lại mã bản lỗi | Phải tăng versionCode và verify update |
| **T46** | Closed đạt các gate, Console vẫn thiếu production access | Chưa thể tự phát production |
| **T47** | Có quyền production nhưng chưa có tester migration evidence | Chưa nên phát; cần quality gate |
| **T48** | Team muốn promote binary đã test sang production | Kiểm đúng artifact, version, policy, review và rollout/monitoring |

### Phân nhóm ma trận

- **T01–T07:** chọn track theo mục tiêu/rủi ro.
- **T08–T17:** Console, opt-in, signing và version/eligibility.
- **T18–T30:** upgrade, Room/WorkManager, API, UI/Accessibility.
- **T31–T40:** beta metrics, feedback và yêu cầu tài khoản.
- **T41–T48:** phân phối, sự cố, quality gate và promotion.

Không phải cả 48 ca đều cần chạy trên một thiết bị hay một bản. Chúng là **bộ tình huống để chọn bằng chứng đúng**: kiểm policy/logic bằng unit test, kiểm UI bằng instrumentation, và kiểm phân phối thực bằng Play Console + tester account/thiết bị. Ca chưa thực thi phải ghi **NOT_RUN**, không tự chuyển thành PASS vì một ca tương tự có kết quả tốt.

### Mẫu ghi test result

~~~text
Case ID: T20
Track: closed
Old build: 140040
New build: 140042
Tester account: beta-a@example.invalid (giả)
Device/API: Android API 33, device model được ghi
Setup: 500 notes + 12 outbox ops (fixture giả)
Action: Update in-place từ Google Play
Expected: Room migration giữ toàn bộ dữ liệu
Actual: ... (ghi khi thật sự test)
Status: PASS / FAIL / BLOCKED / NOT_RUN
Evidence: ... (không chứa token/note thật)
~~~

Domain **example.invalid** trong ví dụ là dữ liệu giả có chủ ý; không gửi mail tới địa chỉ ấy.

## 27. Bài thực hành: quyết định track, chứng minh đúng bản và đúng chất lượng

### Dữ kiện chung cho đề bài

Đội Android xây ứng dụng **Notes** dùng Kotlin/Compose, ViewModel/StateFlow, Room và WorkManager. Package name là **com.example.notes**, các build đều được tạo dưới một dự án hợp lệ với Google Play App Signing và metadata chính sách cần thiết theo app giả định.

| Build | Track dự kiến | versionCode | Mục đích |
|---|---|---:|---|
| **P0** | Production hiện tại | **130000** | Bản người dùng đang dùng |
| **I1** | Internal | **140031** | Smoke sau sửa lỗi Compose/Room |
| **C1** | Closed beta 1 | **140040** | Beta có kiểm soát |
| **C2** | Closed beta 2 | **140042** | Fix retry và migration |
| **I2** | Internal thử nghiệm khác | **140050** | Chỉ dùng trong câu version xung đột |

Nhóm beta giả định có **40 tài khoản được mời**, **32 opted-in**, **28 đã cài đúng C2**, **21 hoàn thành kịch bản offline**, **16 gửi feedback có thể tái hiện**. Tất cả là số liệu **học tập**, không phải điều kiện tester tối thiểu của Google Play.

Có hai tài khoản thử nghiệm **A** và **B**, mỗi người có một note-42 riêng thuộc workspace riêng; không có dữ liệu production thật. Khi kiểm upgrade, **C1 có 500 note và 12 outbox operations**, C2 phải giữ và xử lý đúng dữ liệu ấy. Các thiết bị đại diện **API 26, 33, 35** chỉ là tập dùng trong bài, không khẳng định đủ cho mọi sản phẩm.

**Quy tắc quan trọng:** Mỗi câu là **một tình huống độc lập** từ dữ kiện chung và thông tin riêng của câu; **không cộng dồn** tài khoản, permission, lỗi, bản cài hay các bước thay đổi track từ câu trước. Nếu một câu mô tả T0/T1, đó là **trình tự trong chính câu đó**.

### Phần A — Chọn đúng kênh (6 câu)

**A1.** Có bản I1 sửa một lỗi bàn phím che nút Lưu. Năm QA trong nội bộ cần cài qua Play và test ngay luồng editor trong vài giờ. Chọn internal hay closed? Nêu hai lý do và hai bằng chứng cần thu.

**A2.** Đội muốn 30 tester đại diện dùng Notes mỗi ngày trong khoảng QA giả định hai tuần, báo crash/ANR và kiểm đồng bộ khi mạng yếu. Chọn track nào, vì sao internal smoke chưa đủ?

**A3.** Kỹ sư chỉ muốn gửi nhanh một APK cho đồng nghiệp để tái hiện lỗi debug, không cần kiểm opt-in hoặc Play update. Có nhất thiết dùng internal testing track không? Phân biệt lựa chọn nhanh và bằng chứng bị thiếu.

**A4.** Bản I1 có một lỗi làm WorkManager cập nhật ACK của tài khoản A vào B. Nhóm nói “chỉ nội bộ nên vẫn đưa lên thử”. Quyết định đúng theo gate là gì?

**A5.** App đã qua QA nhưng Console thông báo một số yêu cầu production access chưa hoàn thành. Có thể bấm production chỉ vì closed beta đã chạy đủ thời gian kế hoạch không?

**A6.** Đội muốn mọi người có quyền truy cập Google Play phù hợp đều có thể tham gia beta, không giới hạn nhóm được mời. Closed có phải tên track khớp mục tiêu nhất không? Nêu lựa chọn khác có thể xem xét.

### Phần B — Tester, đăng nhập và trạng thái phát hành (6 câu)

**B1.** Email thử nghiệm của Linh nằm trong closed list, nhưng thiết bị đăng nhập Google Play bằng account khác. Linh không thấy C2. Kiểm điều gì trước khi re-upload AAB?

**B2.** Một tester đã được mời nhưng chưa nhấp link tham gia; người quản lý đưa người ấy vào cột “đã opt-in”. Sai ở đâu?

**B3.** C2 đã upload lên Play Console nhưng trạng thái còn In review. Có được gửi thông báo “mọi người đã cài được C2” không?

**B4.** Beta C2 có màn login, reviewer không có thông tin truy cập. Nêu giải pháp đáp ứng app access mà không tạo backdoor hoặc phát mật khẩu production.

**B5.** Một người đã opt-in nhưng thiết bị báo “not available”; người ấy chưa kiểm build. Nêu ít nhất ba điều kiện cần xem ngoài việc AAB đã upload.

**B6.** Khi tạo nhóm closed, có nên cấp cho tất cả tester quyền quản lý Google Play Console để họ tự cài app? Giải thích hai vai trò độc lập.

### Phần C — VersionCode, track và migration (6 câu)

**C1.** Tester đã cài I2 với versionCode=140050, sau đó muốn kiểm C2=140042 trên cùng thiết bị. Vì sao không thể coi closed build là một cập nhật thông thường? Nêu hai hướng tổ chức test an toàn.

**C2.** T0 tester cài C1, tạo 500 note và 12 outbox; T1 gỡ C1; T2 cài C2; T3 thấy app mở được. Đã chứng minh Room migration thành công chưa?

**C3.** T0 tester cài C1, seed dữ liệu; T1 C2 được phân phối trên closed với versionCode lớn hơn; T2 tester cập nhật in place; T3 Room mở được nhưng chỉ còn 487/500 note. Kết quả test là gì và cần điều tra ở đâu?

**C4.** Người quản lý muốn sửa binary của C2 nhưng giữ nguyên versionCode=140042 đã upload. Đây có phải hướng phát hành chuẩn để tester nhận fix không?

**C5.** C1 và C2 cùng commit Kotlin logic nhưng build tooling/feature flags khác nhau. Có được kết luận C2 đã test hoàn toàn tương đương C1 chỉ vì code chung không đổi?

**C6.** Một tester thuộc cả internal và closed, vừa opt-in closed nhưng About vẫn hiển thị I1. Đâu là các dữ kiện cần xác minh trước khi nói “Play cập nhật sai”?

### Phần D — Android và chức năng khi chạy closed (6 câu)

**D1.** API 33, tester từ chối POST_NOTIFICATIONS. Notes vẫn lưu offline vào Room và server ACK đúng. Đây là PASS hay FAIL của chức năng lưu/đồng bộ? Phần nào có thể không hoạt động vì quyền?

**D2.** A lưu note offline, App hiển thị “Đã đồng bộ” ngay sau Room commit mặc dù WorkManager còn pending. Đó là vấn đề gì, thuộc UI hay sync contract?

**D3.** Worker A retry và trả response muộn sau khi account B đã login. Nếu Compose B hiện note A trong danh sách, đây là lỗi mức độ nào và có nên promote không?

**D4.** Trên closed beta, người dùng update từ C1 lên C2 và gặp crash do Room migration. Pre-launch report không phát hiện. Có thể kết luận crash không quan trọng vì báo cáo tự động xanh không?

**D5.** Internal đã PASS startup trên emulator API 35 nhưng closed có tester API 26 bị crash do framework API mới không guard. Bằng chứng nào thiếu trong smoke và cần thêm test gì?

**D6.** Một tester C2 bật TalkBack và font 200%, nút Save không truy cập được. Đây chỉ là nhận xét UX nhỏ hay một lỗi nghiệm thu? Nêu cách xác minh.

### Phần E — Số liệu, gate và quyết định phát hành (6 câu)

**E1.** Từ dữ liệu giả định 40 invited và 32 opted-in, tính tỷ lệ opt-in trên nhóm được mời.

**E2.** Có 28 installed trong số 32 opted-in. Tính tỷ lệ cài đặt trên nhóm opted-in. Nếu ai đó dùng mẫu số 40, tỷ lệ của họ trả lời câu hỏi khác gì?

**E3.** Có 21 hoàn thành kịch bản offline trong 28 đã cài. Tính completion trên nhóm installed và trên nhóm opted-in (32).

**E4.** 40 người đã mời nhưng chỉ 21 người hoàn thành kịch bản; team nói “đã đủ 40 testers chứng minh app đạt QA”. Phân biệt **số mời, eligibility và evidence chức năng**.

**E5.** C2 đạt tất cả chỉ số install/opt-in của kế hoạch nhưng có một P0: user B thấy note A. Quyết định promotion đúng là gì? Cần xử lý gì trước khi ra production?

**E6.** C2 không có P0/P1, migration và offline tests PASS, closed eligibility nếu áp dụng đã đạt, Console có quyền production. Liệt kê ít nhất năm việc vẫn cần kiểm trước hoặc sau promotion.

### Yêu cầu trả lời

Với mỗi câu nêu rõ **track được chọn hoặc trạng thái được xác minh**, **lý do theo mục đích test**, và **evidence hoặc hành động khi FAIL**. Với câu số liệu, ghi **công thức + mẫu số + đơn vị (%)**, không chỉ con số. Nếu chính sách Play cụ thể về số tester/thời gian không được cung cấp trong dữ kiện, **không tự bịa**; chỉ dẫn người quản lý kiểm Play Console của tài khoản.

## 28. Đáp án tự đối chiếu theo từng tình huống

### Phần A — Kênh

| Câu | Đáp án |
|---|---|
| **A1** | **Internal** vì nhóm kỹ thuật nhỏ và cần phản hồi nhanh cho một sửa lỗi; thu bằng chứng đúng versionCode/cài qua Play và Save accessible với IME, kèm Pass/Fail/thiết bị. |
| **A2** | **Closed** vì có tester đại diện, dùng nhiều ngày, network/Doze/upgrade/feedback; internal smoke ngắn không đủ chứng minh độ ổn định theo thời gian. |
| **A3** | Không nhất thiết. Có thể dùng **adb hoặc internal app sharing** khi chỉ debug ad-hoc; kết quả đó **chưa kiểm internal testing track/opt-in/Play update**. |
| **A4** | **Block cả phân phối** cho tới khi sửa lỗi account isolation, có backend/repository regression tests; kênh internal không là ngoại lệ bảo mật. |
| **A5** | Không. Phải đáp ứng **production access/policy thực** theo Console và quality gate riêng; lịch hai tuần giả định không tự mở quyền. |
| **A6** | **Open testing** có thể phù hợp nếu muốn beta rộng và chấp nhận tính công khai/chính sách. Closed phù hợp nhóm tester hạn chế được mời. |

### Phần B — Tester và Console

| Câu | Đáp án |
|---|---|
| **B1** | Kiểm **Google account đang dùng trong Play**, email list/Google Group, opt-in đúng track và trạng thái release/eligibility trước khi thay AAB. |
| **B2** | **Invited ≠ opted-in**; cần tester thực sự xác nhận tham gia qua đúng URL/quy trình Play và ghi nhận bằng chứng theo Console. |
| **B3** | Không. **Uploaded/In review ≠ Available**; theo dõi review/publishing, đợi đủ điều kiện và kiểm cài trên thiết bị. |
| **B4** | Cung cấp **app access instructions + test account giới hạn quyền** qua trường/kênh Console thích hợp nếu yêu cầu; không dùng backdoor hoặc production secret. |
| **B5** | Kiểm release status, opt-in/account, track availability, device catalog/API/ABI/manifest, region/policy, versionCode và track membership. |
| **B6** | Không. **Tester role chỉ cần quyền được cài qua track**; Play Console release/admin là quyền riêng, chỉ cấp cho người phát hành. |

### Phần C — Update

| Câu | Đáp án |
|---|---|
| **C1** | **140042 thấp hơn 140050**, nên không là bản nâng từ I2. Dùng tester/device riêng chưa cài I2 hoặc quản lý code/track theo một kế hoạch cập nhật hợp lệ; không xóa dữ liệu rồi gọi là migration. |
| **C2** | Chưa. **Uninstall thường xóa app data**, test chỉ chứng minh reinstall và launch, không chứng minh C1→C2 migration in place. |
| **C3** | **FAIL: mất 13 ghi chú**, kiểm schema/migration/WHERE account/filter và data restoration, dừng promotion trước khi có fix và test lại. |
| **C4** | Không. Dùng **AAB với versionCode mới hợp lệ** và release mới, để tester xác định bản fix đã cài. |
| **C5** | Không. Build flags/AGP/R8/dependencies có thể đổi behavior; xác minh artifact/build provenance, smoke và các tests cần thiết. |
| **C6** | Kiểm account Play/opt-in, track eligibility, trạng thái release, versionCode thực trên device và quy tắc Play phân phối với membership trùng; tránh đoán “closed luôn ưu tiên”. |

### Phần D — Hành vi app

| Câu | Đáp án |
|---|---|
| **D1** | **PASS lưu/sync** nếu Room/ACK đúng; chỉ notification hệ thống tùy chọn có thể không được gửi. UI phải hiện trạng thái sync chính xác. |
| **D2** | **FAIL status contract**: Room commit là SavedLocal, server ACK mới Synced; sửa StateFlow/mapper dựa dữ liệu thật. |
| **D3** | **Lỗi bảo mật/quyền dữ liệu nghiêm trọng (P0 theo policy bài)**; block promotion, tìm nguyên nhân async session/Room/backend và xử lý incident. |
| **D4** | Không. Test migration thật mới là bằng chứng; pre-launch automation có phạm vi, có thể không đi qua dữ liệu upgrade của user. |
| **D5** | Thiếu coverage API thấp và runtime compat; thêm device/instrumented test API 26 và kiểm SDK guards/AndroidX compat. |
| **D6** | **FAIL accessibility/usability** trong phạm vi đã cam kết; test TalkBack traversal, font lớn + IME, scroll/semantics/click, sửa layout rồi verify. |

### Phần E — Chỉ số và gate

| Câu | Đáp án |
|---|---|
| **E1** | **32/40 × 100% = 80%** opt-in trên invited. |
| **E2** | **28/32 × 100% = 87,5%** installed trên opted-in; **28/40=70%** là installed trên **invited**, câu hỏi khác. |
| **E3** | **21/28 × 100% = 75%** completion trên installed; **21/32 × 100% = 65,625%** trên opted-in. |
| **E4** | **40 invited** không chứng minh đã đủ eligible opted-in theo điều kiện Console hoặc đã dùng app. Chỉ **21 ca offline completed** có evidence chức năng theo dữ kiện, còn eligibility phải dùng định nghĩa Play. |
| **E5** | **Block promotion**, sửa account isolation, kiểm backend/Room/WorkManager race, kiểm dữ liệu ảnh hưởng và quyền riêng tư, verify fix trên build mới. |
| **E6** | Xác minh artifact/version/signing, release policy/Data safety/app access, production access, crash/ANR và startup budget, device matrix, rollout/monitoring owner, kế hoạch incident/feedback và post-release metrics. |

### Tự đánh giá kết quả

- Tổng **30 câu A1–E6**, mỗi câu 1 điểm khi đáp án nêu điều kiện, hành động và giới hạn bằng chứng.
- **26–30:** phân biệt đúng track/policy và có thể lập kế hoạch thử nghiệm.
- **20–25:** cần luyện phần tester opt-in, versionCode/upgrade hoặc analytics denominator.
- **Dưới 20:** đọc lại mục 1–5, 9–12, 14–18 và làm lại trên cùng bộ dữ kiện độc lập.

**Thang điểm là rubric học tập**, không chứng minh nhóm đã đáp ứng quy định Google Play. Một học viên trả lời đúng tất cả nhưng chưa upload app hoặc chưa kiểm Console **không được nói rằng production access đã được cấp**.

## 29. Những sai lầm thường gặp khi chọn kênh Google Play

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Coi internal testing là internal app sharing | Bằng chứng phân phối sai | Tách rõ track Play và chia sẻ ad-hoc |
| Chọn closed chỉ vì nghĩ phát hành “chuyên nghiệp hơn” | Quản lý tester quá mức cho smoke đơn giản | Chọn theo mục tiêu |
| Chọn internal cho mọi beta dài ngày | Bỏ coverage hành vi thực tế | Kế hoạch closed theo user journey |
| Coi internal là bản không cần bảo mật | Rò token/note ngay trong beta | Giữ release security gate |
| Gắn 40 email rồi ghi 40 testers đã tham gia | Sai eligibility | Kiểm opted-in theo Console |
| Opted-in được coi là đã cài | Phóng đại coverage | Tách install/version |
| Installed được coi là hoàn thành test | Không có bằng chứng nghiệp vụ | Giao ca, nhận actual result |
| Nghe “đã cài rồi” nhưng không kiểm versionCode | Test nhầm build | Ghi versionCode/build fingerprint |
| Gửi link trước khi release Available | Tester không thấy app | Theo dõi publishing/review state |
| Dùng Google account khác tài khoản trong list | Không truy cập được track | Xác nhận account Play |
| Cấp quyền Console cho mọi beta tester | Quyền quản trị quá rộng | Audience access chỉ để cài |
| Dùng bản debug APK làm bằng chứng Play distribution | Không kiểm App Signing và AAB | Install từ testing track |
| versionCode candidate nhỏ hơn bản đang cài | Không cập nhật được | Kế hoạch version tăng hợp lệ |
| Tái sử dụng versionCode của binary cũ | Không phát bản fix đáng tin | Tạo code mới |
| Bỏ qua track membership khi tester thấy bản khác | Kết luận Play lỗi sai | Kiểm eligibility/precedence |
| Gỡ app để test Room migration | Dữ liệu gốc đã bị xóa | Update in-place |
| Dùng backend staging để tuyên bố production đã được test | Bỏ rủi ro contract ngoài lab | Ghi environment, test phù hợp |
| Dùng tài khoản production admin cho closed tester | Rủi ro xóa/lộ dữ liệu thật | Test accounts và least privilege |
| Không cấp account hợp lệ cho review | App access chặn đánh giá | Reviewer account riêng, hạn quyền |
| Hứa closed luôn được review trong một khoảng phút | Sai kỳ vọng phát hành | Xem trạng thái Console thực |
| Coi đạt số ngày QA là đạt yêu cầu Google Play | Lẫn chính sách account và kế hoạch đội | Kiểm Production access trong Console |
| Coi đạt chính sách tester là app sẵn production | Bỏ security/quality gates | Hai nhóm điều kiện độc lập |
| Chỉ xem pre-launch report không có issue | Bỏ Room/WorkManager/backend bugs | Integration/device/manual tests |
| Chỉ kiểm startup trên API cao | Bỏ lỗi minSdk và OEM | Device matrix theo risk |
| Đếm crash mà không ghi cỡ mẫu | Tỷ lệ beta gây hiểu nhầm | Mẫu số/source/time window rõ |
| Gọi Room commit là “Synced” | Phản hồi sai khi offline | Tách SavedLocal/Pending/ACK |
| Quên account scope với WorkManager | Rò ghi chú A sang B | Repository/worker/server authz tests |
| Không thử denied notification | Có thể chặn lưu note | Kiểm API 33+ và fallback UI |
| Cập nhật UI nhiều lần nhưng không lưu release notes | Tester không biết cần kiểm gì | Change log và case mapping |
| Upload bản fix mà không xác minh trên thiết bị | Tưởng lỗi đã sửa | Version/About + rerun test |
| Tin rằng halt track gỡ app khỏi tester | Người đã cài vẫn có app | Incident plan và fix-forward |
| Nghĩ rollback versionCode luôn khả thi | Downgrade data/schema khó hoặc không khả thi | New version + migration/recovery |
| Trộn feedback internal với closed không ghi track | Không biết build và người dùng nào | Tag track/build/test cohort |
| Đưa token/ghi chú thật vào crash report | Vi phạm privacy | Redact/fixture giả |
| Chỉ nhìn tỷ lệ opted-in, không nhìn ca hoàn thành | Không biết tính đúng kỹ thuật | QA evidence và issue tracker |
| Promote rebuild khác artifact đã test | Rủi ro code/build drift | Binary provenance hoặc reverify |
| Publish production ngay khi closed kết thúc lịch | Chưa có review/quality decision | Checklist gate và chủ sở hữu |
| Không có người theo dõi sau rollout | Trễ phản hồi crash/data loss | Monitoring, thresholds, incident owner |

### Cách phân loại một sự cố theo đúng tầng

| Sự cố | Tầng trước tiên cần kiểm | Không nên “chữa” bằng |
|---|---|---|
| Người trong closed list không thấy app | Tester account, opt-in, Play release, eligibility | Đổi package name ngay |
| Tester thấy phiên bản cũ | versionCode, track membership, Play availability | Xóa Room rồi gọi upgrade PASS |
| Build bị chặn review | Console policy/App access/listing | Chuyển sang internal app sharing để tự coi đạt policy |
| Lưu offline mất note | Room transaction, migration, app lifecycle | Giữ closed thêm một tuần không sửa |
| Worker retry upload trùng | Outbox/idempotency/server ACK | Tắt hoàn toàn sync ở bản beta |
| Tester A thấy note B | Authz/account scoping | Ẩn UI text nhưng server vẫn lộ |
| TalkBack không đọc nút Lưu | Compose semantics/locale | Chỉ đổi kênh testing |
| Crash sau update | Room migration/dependencies/signing path | Chạy fresh install thay migration |
| Tỷ lệ installed thấp | Opt-in, account, device catalog và thông tin mời | Suy diễn app runtime chậm |

**Nguyên tắc:** kênh phân phối chỉ định **ai có thể nhận build và trong điều kiện nào**; nó không thay thế thiết kế domain, backend hoặc bảo mật ứng dụng.

## 30. Checklist nghiệm thu, tổng kết và nguồn tham khảo

### Trước khi chọn track

- [ ] Mục tiêu kiểm thử là **smoke nhanh**, **beta nhiều ngày**, **open beta** hay **production**.
- [ ] Audience rõ: nhân sự kỹ thuật nội bộ hay nhóm beta được mời.
- [ ] Phân biệt internal testing và internal app sharing.
- [ ] Có định nghĩa **hành vi người dùng** và dữ liệu cần giữ giữa tracks.
- [ ] Có người chịu trách nhiệm phát hành, kiểm thử, support và incident.
- [ ] Có test accounts/sandbox và chính sách xử lý dữ liệu an toàn.
- [ ] Không có data-loss/security P0 chưa giải quyết.
- [ ] Điều kiện account/production access được kiểm trong Console hiện hành.

### AAB và Play Console

- [ ] App package/applicationId đúng ứng dụng trong Console.
- [ ] Bundle tạo từ release-like configuration, không phải build debug phát nhầm.
- [ ] Signing/upload key và Play App Signing được kiểm theo pipeline.
- [ ] versionCode hợp lệ, đủ cho upgrade, chưa tái sử dụng sai.
- [ ] VersionName/release notes thể hiện đúng thay đổi của bản test.
- [ ] Có compliance/listing/app access/permission/Data safety nếu Console yêu cầu.
- [ ] Internal/closed release đã được tạo đúng track, không đặt nhầm production.
- [ ] Release status đủ điều kiện phân phối, không còn blocking review/errors.
- [ ] Không hứa thời gian review hay quota tester từ tài liệu cũ chưa xác minh.
- [ ] Đã lưu artifact hash/build revision và thông tin release owner.

### Tester và opt-in

- [ ] Danh sách email/Google Group đúng với Google account dùng trên Play.
- [ ] Người được mời có opt-in link đúng track và quy trình rõ.
- [ ] Phân biệt invited, opted-in, installed, executed và feedback.
- [ ] Nếu có điều kiện tester/thời gian production access, kiểm theo **định nghĩa Play**.
- [ ] Người tham gia được thông báo mục đích, scope, dữ liệu và cách báo lỗi.
- [ ] Tester không được cấp quyền Console không cần thiết.
- [ ] Có cách liên hệ/support và hướng dẫn rời beta.
- [ ] Nếu tham gia nhiều track, đã kiểm precedence/eligibility và version trên máy.
- [ ] Test fixtures không chứa token, note, ảnh hoặc mật khẩu thật.

### Internal smoke gate

- [ ] Ít nhất một thiết bị tester cài đúng bản qua Play.
- [ ] Có build/versionCode trong báo cáo, không kiểm nhầm bản cũ.
- [ ] App startup và Compose navigation không crash ở devices đã phân công.
- [ ] Lưu Room offline, relaunch và load dữ liệu đúng account.
- [ ] WorkManager retry/ACK trong ca smoke không nhân đôi.
- [ ] Permission denied không làm hỏng Save/sync.
- [ ] Không có P0/P1 theo severity policy của đội.
- [ ] Có steps, expected/actual và PASS/FAIL/NOT_RUN rõ.
- [ ] Nếu có fix, đã tạo version mới và rerun ca cần thiết.

### Closed beta gate

- [ ] Có nhóm tester được mời và tiêu chí tham gia rõ.
- [ ] Có thời gian quan sát đủ cho **kế hoạch QA**, tách khỏi điều kiện Play.
- [ ] Test upgrade **in place** giữ Room schema/data/outbox.
- [ ] Kiểm offline-first, process death, conflict, WorkManager retries.
- [ ] Có ca A/B account isolation và backend authorization.
- [ ] Có device/API matrix đúng minSdk/targetSdk và người dùng mục tiêu.
- [ ] Có accessibility, locale, font lớn và adaptive UI khi app hỗ trợ.
- [ ] Có crash/ANR, startup và feedback theo đúng nguồn và mẫu số.
- [ ] Không dùng pre-launch report làm bằng chứng duy nhất của nghiệp vụ.
- [ ] Mọi issue nghiêm trọng đã có owner, fix và verification đúng build.
- [ ] Closed release không tự được gọi là production-ready chỉ vì đạt số người.

### Promotion và sau phát hành

- [ ] Đã xác minh quyền production access và các khai báo policy.
- [ ] Không có lỗi dữ liệu/bảo mật nghiêm trọng còn mở.
- [ ] Candidate artifact đúng bản đã kiểm hoặc đã được reverify khi rebuild.
- [ ] Upgrade path từ production/closed và Room migration tương thích.
- [ ] Có rollout/monitoring plan và người phụ trách theo dõi.
- [ ] Có cách hạn chế phân phối/ra fix-forward khi sự cố.
- [ ] Sau rollout, đối chiếu version distribution, crash/ANR và phản hồi user.
- [ ] Không công bố kết quả giả định của bài tập như số liệu thật.

### Tổng kết

**Internal testing** là lựa chọn tốt khi một nhóm kỹ thuật nhỏ cần kiểm nhanh **bản được phân phối qua Google Play**, xác minh cài đặt, startup và luồng nghiệp vụ trọng yếu. **Closed testing** thích hợp khi đã có một bản đủ ổn định để nhóm được mời sử dụng lâu hơn, kiểm **Room migration, offline-first WorkManager, đa dạng thiết bị, khả năng sử dụng và phản hồi**.

Quyết định đúng không chỉ dựa vào tên kênh: phải giữ **đúng hành vi người dùng**, dùng đúng tài khoản/opt-in, cài **đúng versionCode**, kiểm trên **đúng môi trường**, thu **bằng chứng thật**, và kiểm **yêu cầu Play Console của app** trước mỗi lần phát hành. Người được mời không đồng nghĩa đã opt-in; opt-in không đồng nghĩa đã sử dụng; có đủ testing requirement cũng không đồng nghĩa app chắc chắn an toàn và sẵn production.

Một câu hỏi hữu ích khi chọn track là: **“Ta đang cố xác minh một lỗi kỹ thuật ngay hôm nay, hay cần quan sát hành vi của người dùng được mời qua nhiều chu kỳ sử dụng — và bằng chứng nào sẽ cho phép quyết định tiếp theo?”**

### Tài liệu chính thức cần tra cứu trước khi thao tác thật

- [Google Play Console Help — Set up an open, closed or internal test](https://support.google.com/googleplay/android-developer/answer/9845334)
- [Google Play Console Help — Developer Help Center](https://support.google.com/googleplay/android-developer/)
- [Google Play Console Help — App testing requirements for new personal developer accounts](https://support.google.com/googleplay/android-developer/answer/14151465)
- [Google Play Console Help — Create and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348)
- [Google Play Console Help — Play App Signing](https://support.google.com/googleplay/android-developer/answer/9842756)
- [Google Play Console Help — Internal app sharing](https://support.google.com/googleplay/android-developer/answer/9844679)
- [Google Play Console](https://play.google.com/console/)
- [Android Developers — Publish an Android app](https://developer.android.com/studio/publish)
- [Android Developers — Prepare and roll out a release](https://developer.android.com/studio/publish/upload-bundle)
- [Android Developers — App signing](https://developer.android.com/studio/publish/app-signing)
- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning)
- [Android Developers — App quality](https://developer.android.com/docs/quality-guidelines)
- [Android Developers — Fundamentals of testing Android apps](https://developer.android.com/training/testing/fundamentals)
- [Android Developers — Testing Compose UIs](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room)
- [Android Developers — Room migration](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview)
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals)
- [Android Developers — Google Play Billing testing](https://developer.android.com/google/play/billing/test)







