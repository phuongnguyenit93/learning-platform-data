# Thiết lập các kênh kiểm thử phù hợp trong Google Play

> **Chương:** Phát hành Android  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá lựa chọn đa nền tảng.  
> **Mục tiêu:** Chọn đúng **internal testing, closed testing, open testing** và đường chuyển sang **production** trong Google Play; thiết lập nhóm người thử, phát hành Android App Bundle (AAB), bảo vệ signing identity, kiểm bản nâng cấp trên thiết bị, đọc kết quả thử nghiệm và quyết định mở rộng phát hành theo bằng chứng.  
> **Phạm vi:** Chương này tập trung **Google Play Console và ứng dụng Android**. Màn hình Console, điều kiện cấp quyền production, thời gian review và quy định policy thay đổi theo tài khoản/thời điểm/khu vực; mọi bước giao diện là **quy trình khái niệm cần đối chiếu Console chính thức của app thật**. Không có thao tác trực tiếp Play Console, Gradle, APK signing, thiết bị hay backend được thực thi khi soạn bài. Các ca test trong tài liệu là **kế hoạch/expected**, không phải PASS thực tế.

**Tình huống mở đầu.** Nhóm FieldNotes chuẩn bị phát hành ứng dụng ghi biên bản hiện trường `com.example.fieldnotes`. Bản cũ đã có nháp lưu ngoại tuyến, outbox đồng bộ khi có mạng, đăng nhập bằng tài khoản nhân viên và thông báo đẩy. Nhóm muốn đưa một bản AAB mới cho kỹ sư nội bộ kiểm nhanh; sau đó cho khách hàng thử trên nhiều loại thiết bị; cuối cùng mở thử nghiệm tự nguyện để thu phản hồi trước production. Một nhân viên tải được app từ đường dẫn nhưng người khác báo “không tìm thấy”; một máy bị giữ phiên bản cũ dù đã thấy email mời; sau nâng cấp có người mất nháp do migration; còn một tester lại vô tình dùng tài khoản backend production có dữ liệu thật. Nếu chỉ “tạo một track rồi gửi link”, dự án không kiểm soát được **người đủ điều kiện**, **bản nào được phân phối**, **môi trường nào được kết nối**, và **bằng chứng nào đủ để mở rộng**.

Bài này xây quy trình đầy đủ từ việc phân loại người thử đến release gate. **Kênh thử nghiệm không thay thế unit/instrumentation tests, bảo mật backend, quyền riêng tư và quy trình signing.** Cần chứng minh từng lớp riêng: artifact đúng → user đủ điều kiện → Play chấp nhận release → thiết bị nhận đúng version → app giữ dữ liệu và hoạt động → kết quả được phân tích → đội phát hành phê duyệt.

## 1. Google Play testing tracks nằm ở đâu trong vòng đời phát hành?

### 1.1. Một track là gì?

**Track** là đường phân phối bản phát hành tới một nhóm thiết bị/người dùng đủ điều kiện theo cơ chế của Google Play. Các track kiểm thử giúp kiểm soát **ai có thể tham gia nhận build** và mức độ lộ bản thử. Chúng không phải `buildType` của Gradle, không mặc định chọn backend staging, cũng không tự đồng nghĩa có quyền đọc dữ liệu production.

~~~mermaid
flowchart LR
    SRC["Reviewed source + CI tests"] --> AAB["Versioned, signed AAB"]
    AAB --> CONSOLE["Play Console: artifact + release"]
    CONSOLE --> INT["Internal testing"]
    CONSOLE --> CLOSED["Closed testing"]
    CONSOLE --> OPEN["Open testing"]
    CONSOLE --> PROD["Production"]
    INT --> EVID["Install, device, UX, privacy, offline evidence"]
    CLOSED --> EVID
    OPEN --> EVID
    EVID --> GATE["GO / NO-GO decision"]
    GATE --> PROD
~~~

Sơ đồ là **luồng tổ chức**, không có nghĩa cùng một AAB được tự động sao chép qua mọi track hay production tự chạy khi gate đạt. Mỗi thao tác tạo/promote/publish phụ thuộc Console, quyền tài khoản và trạng thái review.

### 1.2. Bốn trạng thái phân phối cần phân biệt

| Kênh | Đối tượng điển hình | Giá trị chính | Không đảm bảo |
| --- | --- | --- | --- |
| **Internal testing** | Nhóm nội bộ nhỏ, kiểm smoke/hotfix | Feedback nhanh, quyền truy cập giới hạn | Không chứng minh đủ đa dạng thiết bị hoặc điều kiện production. |
| **Closed testing** | Nhóm tester được mời/kiểm soát (ví dụ khách hàng thí điểm) | Regression thực tế, phản hồi có chủ đích, phù hợp một số điều kiện qualification | Không tự công khai cho mọi người hoặc hoàn thành mọi yêu cầu mở production. |
| **Open testing** | Người dùng bên ngoài tự nguyện tham gia trong phạm vi khả dụng | Phản hồi rộng hơn, nhiều thiết bị/điều kiện sử dụng | Không đại diện hoàn hảo cho production, không thay kiểm privacy/compliance. |
| **Production** | Người dùng đủ điều kiện của bản chính thức | Phân phối rộng, có thể theo giai đoạn phù hợp | Không có cơ chế tự quay lại bản cũ cho tất cả máy sau cài đặt. |

Việc app có quyền tạo/hiển thị track nào, số lượng tester, quy trình xét duyệt và điều kiện mở production **tùy tài khoản, thiết lập app và chính sách hiện hành**.

### 1.3. Internal App Sharing là đường **khác** track

**Internal App Sharing (IAS)** cung cấp cách chia sẻ artifact thử qua đường dẫn trong điều kiện hỗ trợ. Nó hữu ích khi kiểm nhanh gói, nhưng **không tương đương một release trên internal/closed/open track**: cơ chế tham gia, signing, phân phối, review, thông tin phiên bản và các điều kiện qualifying testing có thể khác. Đừng dùng một lượt cài qua IAS để kết luận người dùng Play track sẽ nhận AAB mới hoặc thời gian tham gia closed testing đã được ghi nhận.

### 1.4. Track không phải Gradle product flavor

~~~text
Gradle build variant: release, stagingRelease, debug
Google Play track: internal, closed, open, production
Backend environment: test, staging, production
Feature flag cohort: enabled, disabled
Google account eligibility: allowed, not allowed
Installed artifact: package + versionCode + signing identity
~~~

Năm trục này **độc lập về khái niệm**. Một `release` AAB có thể được phân phối trên internal track; một bản `stagingRelease` nếu đổi `applicationIdSuffix` thành package khác thường là **ứng dụng khác**, không nâng cấp in-place production app. Không suy rằng track “closed” tự chuyển URL API hoặc bật test mode.

### 1.5. “Đã upload” khác “tester đã cài”

Các mốc:

~~~text
Build successful
  -> AAB signed with authorized upload key
  -> Play Console upload accepted
  -> Release configuration saved
  -> Review/approval/publishing requirements satisfied
  -> Release actually available to eligible tester accounts
  -> Tester opts in when required and installs/updates
  -> App starts, migrates data, signs in, completes business flow
  -> Evidence captured and release owner decides
~~~

Một lỗi ở bước sau **không tự nói bước trước sai**. Nếu Play đã nhận AAB nhưng tester chưa thấy, kiểm publishing state và eligibility trước khi đổi signing key hay tăng versionCode không có căn cứ.

### 1.6. Mục tiêu học tập

Học xong, người học phải giải thích được: khi nào dùng internal/closed/open; vì sao IAS không thay closed track; cách chọn và quản lý tester list/Google Groups; vì sao Google account phải đúng; quản lý AAB, versionCode, Play App Signing, release review/publish; cách bảo vệ dữ liệu offline và account; cách triage “không thấy app”, “không nhận bản mới”, “đã cài nhưng bị crash”; thiết kế đo lường đủ để chuyển track hoặc NO-GO.

## 2. Chọn track theo giả thuyết kiểm thử, không theo tên gọi

### 2.1. Câu hỏi đầu tiên: đang giảm rủi ro nào?

| Rủi ro cần giảm | Kênh/kỹ thuật ưu tiên | Bằng chứng cần có |
| --- | --- | --- |
| AAB cài/chạy được và smoke flow không lỗi | Internal track + pre-launch/lab tests | Actual install, crash/smoke, signing/permissions. |
| Offline migration từ bản đang dùng | Internal rồi closed trên installed baselines thật | Same package update, `D-17` và outbox giữ nguyên. |
| Quyền và UX trên nhiều OEM/Android API | Closed có tester đa dạng | Device matrix, denied/approximate/background flows. |
| Phản hồi khách hàng B2B theo workflow | Closed nhóm mời | Có consent/test brief và kênh feedback có owner. |
| Khả dụng khi tăng quy mô, onboarding rộng | Open khi đáp ứng điều kiện/UX/privacy | Cohort metrics, crash/ANR/performance, support tickets. |
| Rủi ro production rollout | Staged production rollout + monitoring nếu được hỗ trợ | Gates, rollout fraction/denominator, halt/forward-fix. |
| APK chia nhanh để kiểm giao diện với tester được cấp phép | Internal App Sharing | Không tự suy store-track/qualification equivalence. |

**Không đẩy app open testing chỉ vì muốn nhiều lượt tải** khi hệ thống chứa dữ liệu nhạy cảm, onboarding chưa rõ hoặc backend chưa cô lập test users.

### 2.2. Internal testing: nhóm nội bộ nhỏ

Phù hợp cho verification lặp thường xuyên: install, launch, login test, upgrade, permissions, UI smoke, basic billing sandbox khi được cấu hình. Có thể có giới hạn số người thử và quy tắc account/opt-in; người phụ trách phải xác minh **giới hạn, chính sách review và khả năng phát hành thực của app** trong Console, không sao chép một con số cũ từ blog. Cần ít nhất một Android device thật, một thiết bị OS thấp còn hỗ trợ và một máy có dữ liệu từ version trước nếu đánh giá update.

### 2.3. Closed testing: nhóm có mục tiêu và owner

Closed track phù hợp thử nghiệm với đối tác, QA theo nhóm chức năng, vùng địa lý/thiết bị hoặc người dùng thí điểm theo điều kiện Console. Có thể cấu hình **danh sách email hoặc Google Groups** theo chức năng được hỗ trợ; người kiểm thử thường phải tham gia bằng đúng tài khoản Google có quyền và đúng opt-in flow. Có thể sử dụng nhiều nhóm/track closed khác nhau để tổ chức một cách có chủ đích nhưng **version precedence/eligibility phải được xác minh**, không giả hai track luôn tách hoàn toàn trên máy cùng account.

### 2.4. Open testing: tăng đa dạng nhưng tăng chi phí phản hồi

Open testing giúp mời người dùng bên ngoài tham gia trong phạm vi chính sách và tính khả dụng của app. Nó không phải một release production. Cần privacy notice, mô tả rõ bản thử, cơ chế feedback, support, xử lý dữ liệu test và tiêu chí stop. Trạng thái public listing/search và liên kết truy cập có thể phụ thuộc setup/region/policy; không khẳng định mọi app sẽ được tìm thấy bằng từ khóa ngay lập tức.

### 2.5. Production có thể phát theo giai đoạn

**Staged rollout** dùng để giới hạn phạm vi production ban đầu khi Console hỗ trợ, theo dõi metric trước khi mở rộng. Nó khác closed testing: production cohort có thể gồm người dùng thật và dữ liệu thật, nên tiêu chí rollback/forward-fix và support nghiêm hơn. “Halt rollout” có thể ngăn mở rộng phân phối nhưng **không tự gỡ bản đã cài**; nếu lỗi nặng đã tới thiết bị, phải chuẩn bị hotfix/mitigation và data recovery.

### 2.6. Ví dụ lộ trình FieldNotes

~~~text
R100 | Internal:
  8 named developers/QA, local upgrade and basic smoke.

R101 | Closed:
  30 invited pilot testers across several Android API/OEM cohorts.
  Offline drafting, account switch, permissions and push.

R102 | Open (if eligible and privacy gate passed):
  voluntary testers with explicit test instructions.
  Monitor crash/ANR, onboarding, sync latency and support.

R103 | Production decision:
  only after explicit GO; staged rollout according to current Console.
~~~

Các con số **8/30** là mục tiêu nhóm giả định, **không phải giới hạn chính thức**. `R100–R103` là nhãn release học tập, **không phải** tự động ánh xạ tới `versionCode`.

### 2.7. Chi phí của track sai

Internal test có thể bỏ sót network yếu/OEM tùy biến; closed test quá hẹp có thể bỏ qua onboarding; open test quá sớm làm tăng phản hồi khó xử lý và lộ luồng lỗi cho người ngoài; production quá sớm có thể tạo mất dữ liệu cho installed base. **Nhu cầu feedback không xóa trách nhiệm bảo vệ dữ liệu và account**.

### 2.8. Không dùng bản thử để né chính sách

Testing tracks vẫn thuộc hệ sinh thái phân phối có quy tắc nội dung, dữ liệu cá nhân, quyền truy cập và review theo account/app. Không đẩy chức năng vi phạm chính sách qua closed/internal với suy nghĩ “không public thì miễn yêu cầu”. Tách eligibility gate khỏi QA gate; cả hai đều phải đáp ứng khi áp dụng.

## 3. Điều kiện ban đầu trước khi mở Play Console

### 3.1. Trách nhiệm và quyền truy cập

Cần app chủ sở hữu hợp pháp trong Play Console, user roles phù hợp cho tạo release/quản lý tester/phê duyệt/publish, và đường khôi phục tài khoản. Người được phép upload artifact không nhất thiết có quyền quản lý signing keys hoặc mở production. Tách **build → upload → review → publish** khi tổ chức cho phép; dùng tài khoản cá nhân chia sẻ mật khẩu là chống mẫu.

### 3.2. Định danh package là hợp đồng cập nhật

Android `applicationId` là package identity của app trên thiết bị và Store. Cùng `applicationId`, update eligibility còn phụ thuộc signing identity, version code và policy. Nếu app cũ `com.example.fieldnotes`, AAB mới `com.example.fieldnotes.test` sẽ cài như **ứng dụng khác**, không phải update của bản cũ. Dùng backend test credentials/remote config phân quyền thay vì thay package ID nếu mục tiêu là kiểm in-place upgrade trên đúng app.

### 3.3. Play App Signing và upload key

Khi app dùng **Play App Signing**, build artifact upload được ký bởi upload key do team/CI quản lý, còn APK cuối Play phân phối được ký bằng app signing key theo dịch vụ Play. Cần ghi **hai fingerprint** riêng theo cấu hình app. Đổi upload key reset không tự thay device app signer; đừng upload bằng debug key khi production pipeline đòi release upload identity. Kế hoạch non-Play APK/MDM phải được test theo signer riêng, không suy kết quả từ Play track.

### 3.4. App Bundle và giới hạn công cụ

AAB thường là artifact dành cho Play app distribution. Android Gradle Plugin có thể tạo `bundleRelease` theo dự án; Play xử lý device-specific APKs và signing. `apksigner verify` áp dụng cho **APK**, không chứng minh chữ ký phân phối của AAB chỉ bằng việc gọi trên `.aab`. Muốn chứng minh update phải cài bản phát qua track trên máy có baseline thực.

### 3.5. `versionCode` và `versionName`

`versionCode` là số phiên bản dùng để so sánh thứ tự cập nhật; với cùng app trên Play cần **code phù hợp, không xung đột với bản đã dùng và tuân quy tắc/giới hạn hiện hành**. `versionName` là chuỗi thân thiện cho người dùng, không là tiêu chí duy nhất quyết định cập nhật. Nâng `versionName` trong khi giữ `versionCode` cũ có thể khiến upload/release không đạt mong muốn.

### 3.6. Các yêu cầu chính sách ngoài artifact

Tùy app và account: khai báo Data safety, privacy policy, danh mục nội dung, tuổi mục tiêu, ads, quyền nhạy cảm, thử đăng nhập cho reviewer, phương thức xóa dữ liệu, phát hành theo khu vực, target API requirement và các điều kiện production access. **Không có checklist cố định bảo đảm Console sẽ duyệt**. Phải kiểm các trang cảnh báo/thông báo của app và tài liệu Google Play hiện hành khi triển khai.

### 3.7. Tài khoản nhà phát triển cá nhân mới và điều kiện closed testing

Một số **tài khoản nhà phát triển cá nhân được tạo trong các giai đoạn chính sách nhất định** có yêu cầu **closed testing/engagement đủ điều kiện trước khi xin production access**; số người và thời lượng được Google quy định và có thể thay đổi. Không áp một bộ số cố định cho mọi tài khoản. Vào Console kiểm eligibility/requirement **đúng loại tài khoản và ngày đăng ký**; chỉ những tester đủ điều kiện và hoạt động tham gia theo quy định mới nên được xem là evidence tương ứng. Internal App Sharing hoặc chỉ upload AAB **không tự thay** yêu cầu closed testing.

### 3.8. Chuẩn bị thông tin cho người thử

Cần briefing bằng tiếng dễ hiểu: mục đích thử, chức năng có thể lỗi, thiết bị/OS, sử dụng dữ liệu giả, cách tham gia/thoát test, cách gửi lỗi và chính sách dữ liệu. Nếu bản thử làm việc với vị trí/ảnh/biên bản thật, thông báo và consent đúng mục đích là bắt buộc theo policy; tốt nhất dùng **tenant/test accounts riêng** và test data không chứa thông tin cá nhân thực.

## 4. Chuẩn bị bản AAB để phân phối thử

### 4.1. Build variant phù hợp

~~~kotlin
// app/build.gradle.kts — minh họa, không phải bản dự án chạy được.
android {
    namespace = "com.example.fieldnotes"
    defaultConfig {
        applicationId = "com.example.fieldnotes"
        minSdk = 26               // giả định sản phẩm
        targetSdk = 35            // chỉ là giá trị minh họa, kiểm policy thật
        versionCode = 260601      // mã phiên bản giả
        versionName = "2.6.1-rc1"
    }
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            // Signing config inject từ protected CI, không hardcode password.
        }
    }
}
~~~

`targetSdk=35`, `minSdk=26` và `versionCode=260601` là **dữ liệu ví dụ**, không khẳng định target API bắt buộc tại ngày hiện tại. Gradle DSL thực tế phụ thuộc phiên bản Android Gradle Plugin và cấu hình dự án; phải kiểm trực tiếp với build thực.

### 4.2. Thứ tự dựng bản thử

~~~text
CI checks source/commit and dependency locks.
-> unit/instrumentation/contract tests (as available)
-> bundleRelease (signed through protected upload-key workflow)
-> verify artifact digest, manifest, versionCode, applicationId
-> retain mapping/native symbols for crash diagnosis securely
-> upload artifact to intended Play track
-> publish after applicable checks/review
-> eligible tester installs/updates from Play
~~~

Không để CI nhận secret release trong PR không tin cậy. Signing keystore/private bytes không được nằm trong Git, logs, public artifact hay email gửi tester.

### 4.3. Ví dụ lệnh build

~~~bash
# Minh họa từ project Gradle đã cấu hình và được ủy quyền.
./gradlew :app:bundleRelease
~~~

Lệnh không được chạy trong bài này. File AAB nằm ở output tương ứng của module/variant khi build thực; không dùng đường dẫn output dự đoán làm evidence. Kiểm task exit code, manifest/merged permissions, `versionCode`, fingerprint upload và artifact hash qua tooling chính thức.

### 4.4. Test data và backend không tự chọn theo track

Một binary gửi lên internal track có thể chứa URL production. Nếu tenant test cần tách, dùng cấu hình **được thiết kế và kiểm an toàn**: protected staging backend, account test roles, feature flags được backend xác thực hoặc các môi trường/variants được xác định rõ. Đối với app cùng package/signature dùng để test update, không tự bật “allow all requests” vì nghĩ nó chỉ đến internal testers.

### 4.5. Một AAB cho nhiều đối tượng hay nhiều AAB?

Tái sử dụng AAB giữa tracks có lợi khi muốn so cùng bytecode/signing/config và giảm confounder. Nhưng build mới cho hotfix/flag hoặc backend contract có thể cần versionCode mới. Không giả mọi track cùng lúc luôn nhận cùng AAB; xác minh release assignment và precedence trên Console. Để so sánh kỹ thuật, ghi **artifact SHA-256**, app version và backend config có hiệu lực với tester.

### 4.6. Shrinking/obfuscation phải được thử như production

Release build có R8/minification, resource shrinking hoặc native ABI splits có thể khác debug. Kiểm crash, reflection/serialization, deep links, WebView, notifications, Room migrations và native libraries trong **bản thực Play phân phối**. Debug APK smoke PASS không chứng minh bản AAB release được Play generate APK đúng trên mọi thiết bị.

### 4.7. Mapping/symbols là dữ liệu bảo mật cần quản lý

R8 mapping và native debug symbols giúp giải mã stack trace; upload/retain theo luồng bảo mật được phê duyệt. Không phát internal source paths, symbols hoặc private keys công khai cho tester. Kiểm Play Console/Crash reporting hỗ trợ mapping của release tương ứng, tránh map stack của `versionCode 260601` bằng mapping phiên bản khác.

### 4.8. Build thành công chưa chứng minh tính sẵn sàng

Artifact còn phải cài được, permissions đúng, API backend tương thích, không mất dữ liệu offline khi nâng cấp và không gây regressions. **Release candidate gate không chỉ là Gradle exit code 0**.

## 5. Thiết lập internal testing: từ quyền Console đến máy của tester

### 5.1. Chọn một ứng dụng đúng package

Trong Play Console, truy cập ứng dụng `com.example.fieldnotes` do tổ chức quản lý. Xác minh tên package, chủ tài khoản, quyền release, Play App Signing, mọi cảnh báo chính sách và môi trường hiện tại trước thao tác. **Không chọn app khác có display name giống nhau** hoặc package hậu tố staging nếu đang cần kiểm đường nâng cấp của app thật.

### 5.2. Tạo release trong đường Internal testing

Quy trình khái niệm:

1. Mở khu vực testing, chọn **Internal testing** của đúng app.
2. Kiểm trạng thái track và phần testers/điều kiện truy cập.
3. Tạo bản release mới hoặc sử dụng cách promote/attach artifact có hỗ trợ.
4. Upload **AAB được ký bằng authorized upload identity**.
5. Kiểm `versionCode`, `versionName`, cảnh báo artifact/manifest/target API và available devices.
6. Nhập release notes có ý nghĩa cho người thử; không chứa token, credentials hay thông tin nhân viên.
7. Xem lại, gửi review/publish theo **workflow thực của tài khoản**, kể cả managed publishing nếu bật.
8. Kiểm trạng thái **actually available**, không dừng ở “saved draft”.

Tên mục và thứ tự nút Console có thể đổi. Hãy tìm state đúng trên giao diện thay vì chỉ học thuộc các label.

### 5.3. Quản lý tester access

Chọn cơ chế danh sách **email hoặc Google Group** nếu track/app hỗ trợ. Với danh sách email, tester cần đăng nhập **tài khoản Google đúng địa chỉ được cấp quyền**, không chỉ email công ty khác danh tính Google. Với Group, cần xác minh membership, owner và đồng bộ tư cách thành viên. Có thể phát sinh giới hạn số người và thời gian phản ánh thay đổi — quản lý danh sách có audit, đừng public danh sách test addresses trong release notes.

### 5.4. Tester opt-in và đường cài đặt

Gửi **đúng opt-in/tester link do Console cung cấp** theo hướng dẫn app, tránh dự đoán URL hoặc share internal-only link công khai. Tester:

~~~text
Receive authorized opt-in instructions
  -> sign into eligible Google account
  -> accept participation when required
  -> open Play listing/link for corresponding app
  -> install or update from Play
  -> verify package/versionCode and account/session
  -> execute smoke checklist and submit feedback
~~~

Một email được thêm vào list chưa đồng nghĩa đã opt-in, đã cài, hoặc đã chạy app. **Ba trạng thái eligibility → enrollment → observed install** phải được ghi riêng.

### 5.5. Vì sao tester không thấy bản ngay?

Có thể vì bản release mới vẫn chờ review/publish, tester chưa opt-in, đang dùng Google account sai, group chưa cập nhật, package/region/device không đủ điều kiện, cache phân phối chưa đồng bộ, đã tham gia track khác hoặc bản đủ điều kiện khác có `versionCode` cao hơn. Đừng tự khuyên “cài lại APK từ mạng” làm workaround trước khi xác minh identity và bảo toàn offline data.

### 5.6. Kiểm bản đang nhận bằng chứng thực

Test form:

~~~text
Test ID: INT-INSTALL-01
Track intended: internal
Google account eligibility: verified / not verified
Opt-in status: yes / no / unknown
Console release status: available / pending
Expected applicationId: com.example.fieldnotes
Expected versionCode: 260601 (example)
Observed installed package and versionCode:
Device Android API/OEM:
Existing app baseline or fresh install:
Result: PASS / FAIL / NOT RUN
Evidence: redacted device/app diagnostics
~~~

Một screenshot Play listing chỉ chứng minh trang hiển thị tại thời điểm đó, **không bảo đảm binary đã cập nhật**. App có thể hiển thị versionCode trong trang chẩn đoán của chính mình (không in token), đối chiếu với package manager/build metadata khi được phép.

### 5.7. Internal testing không loại bỏ review hoặc chính sách

Các release thử nghiệm có thể trải qua các kiểm tra tự động/chính sách và các yêu cầu review tùy app/account. Đặc biệt quyền nhạy cảm, tính năng cần login, data declarations và policy warnings cần xử lý ở đúng thời điểm. Không dùng giả định “internal luôn không review” để hứa giờ phát hành; kiểm trạng thái Console.

### 5.8. Kết thúc internal smoke: quyết định gì?

Internal pass tối thiểu gồm install/launch, login tài khoản test, permission grant/deny, tạo nháp, đóng mở lại, thử offline, upgrade từ A0 nếu cần, check crash/ANR và reporter acknowledgment. Nếu thiếu device/OS cohort cần cho closed testing, coi là **scope limitation**; không ký tên vào phiếu “production-ready”.

## 6. Thiết lập closed testing: nhóm người mời và điều kiện tham gia

### 6.1. Thiết kế cohort trước khi nhập email

Closed test phải trả lời “những ai, để kiểm điều gì, trên điều kiện nào”. Ví dụ:

| Cohort giả | Thành phần | Mục tiêu |
| --- | --- | --- |
| CT-A | Nhân viên hiện trường, Android API thấp còn hỗ trợ | Offline storage, permission và migration. |
| CT-B | Thiết bị tầm trung, nhiều nhà sản xuất | Performance/ANR/background constraints. |
| CT-C | Người dùng mới, chưa biết sản phẩm | Onboarding và hiểu trạng thái sync. |
| CT-D | QA security, hai account A/B độc lập | Authorization/session cross-account. |

Không dùng real PII để minh họa trong test case; phân nhóm theo nhu cầu kỹ thuật, xin đồng ý và giới hạn thu thập metadata.

### 6.2. Tạo closed track, gắn tester lists/groups

Quy trình:

1. Mở **Closed testing** cho đúng app.
2. Tạo/chọn track phù hợp mục đích; đặt tên mô tả không tiết lộ khách hàng hoặc bí mật.
3. Cấu hình tester eligibility qua email list/Google Groups theo khả năng Console.
4. Kiểm mời, Google account và quyền group membership với ít nhất một **tester mới thực**.
5. Upload/promote release candidate đã kiểm; theo dõi warnings và review/publishing state.
6. Lấy **đường opt-in của đúng track**, chỉ gửi tới người được phép.
7. Kiểm tester install/upgrade trên device mục tiêu, thu evidence và feedback.

**Không giả** việc tạo group/track tự cho tester quyền ngay trên toàn khu vực; thiết lập app-level availability và account-specific requirements vẫn phải thỏa.

### 6.3. Chọn email list hay Google Group?

| Cách | Ưu điểm | Rủi ro/cách phòng |
| --- | --- | --- |
| Email list trong Console | Dễ kiểm tên người và tập nhỏ | Dễ stale khi nhân sự đổi; audit add/remove. |
| Google Group | Quản lý membership qua nhóm, scale theo tổ chức | Thành viên phải thực sự đủ tư cách; kiểm nested membership/Google account và chia sẻ link đúng. |
| Kết hợp nhiều cohort | Rõ tester purpose, phân tích feedback | Không đồng nhất cohort với một “track” nếu user join nhiều track. |

**Phần quyền tester trên Play không thay quyền truy cập API backend**. Nếu employee tester rời nhóm, gỡ khỏi group/track chưa tự revoke token hoặc dữ liệu đã download; cần xử lý identity/session và data retention riêng.

### 6.4. Closed testing và production access criteria

Với một số tài khoản mới thuộc diện chính sách yêu cầu testing trước production, Console có thể chỉ cho phép xin production sau khi closed testing đáp ứng **số người, số ngày tham gia hoặc chất lượng thử nghiệm** theo quy định hiện hành. Cần kiểm **app-specific qualification dashboard** và yêu cầu thực tại thời điểm xin, không tự báo PASS vì Excel có nhiều email hơn mức tham chiếu. **Email được nhập ≠ tester đã opt-in ≠ tester còn hoạt động đủ thời gian**.

### 6.5. Một tester đã nhận build từ track khác

Cùng một Google account và package có thể có quyền với nhiều track. Cách Google Play lựa chọn bản phù hợp có quy tắc về **eligibility, track priority, versionCode và app/device compatibility**; không đủ để nói “tester ở CT-A luôn thấy CT-A version”. Test thêm account chỉ được mời đúng track; khi điều tra, ghi active enrollments, phiên bản đang cài và release states thay vì tăng versionCode bừa bãi.

### 6.6. Có thể nhiều nhóm cùng một closed track?

Có thể cấu hình theo khả năng Console; vẫn nên giữ mapping **test goal → tester groups → installed release → feedback**. Nếu không thể tách release assignment theo đúng mong muốn, dùng hai closed tracks có cấu hình rõ hoặc app variant riêng **khi thật sự cần**, nhưng phải kiểm hậu quả version selection và continuity. Đừng xem hai Google Groups trong cùng track là hai binary riêng.

### 6.7. Quy trình onboarding closed tester

~~~text
1. Verify participant consent and project-appropriate identity.
2. Add eligible Google account or verified group membership.
3. Send track-specific opt-in instructions privately.
4. Confirm tester has actually accepted participation.
5. Confirm installation through Google Play, correct package/version.
6. Give synthetic test credentials/data and instructions.
7. Run test journey and collect minimal sanitized evidence.
8. Record whether participant remains eligible and active.
9. At exit, opt out/remove group membership and apply data policy.
~~~

Không gửi mật khẩu production chung qua email test invitation. Nếu backend có environment riêng, dùng identity provider với test accounts và domain-level authorization; tester trên Play vẫn là một người cài app có thể truy cập network.

### 6.8. Nếu closed testing đủ người nhưng không đủ chất lượng

Xem coverage: tất cả dùng cùng model flagship? Có Android API thấp không? Người thử có thực sự thử offline/battery saver/migration/account switch không? Có support feedback channel không? **Không chỉ tối ưu đạt qualification**; phải đánh giá rủi ro sản phẩm theo release criteria nội bộ. Play granting production access không phải chứng nhận app không có bug.

## 7. Thiết lập open testing và chuyển sang phân phối rộng

### 7.1. Kiểm eligibility và mức công khai

Trước open testing, xem app có đủ điều kiện theo Play Console không, release/policy/metadata đã được duyệt và phạm vi listing/region/device. Open testing cho nhiều người có thể phát sinh nhiều support cases; tên app, mô tả, screenshot và privacy policy phải không gây hiểu nhầm đây là sản phẩm ổn định. Không tự cho rằng chỉ có “link bí mật” là kiểm soát bảo mật khi kênh công khai mở.

### 7.2. Tạo/open release với briefing phù hợp

Quy trình khái niệm:

1. Mở **Open testing** khi app/account cho phép.
2. Chuẩn bị release candidate đã kiểm trên internal/closed.
3. Tạo/phát hành release và hoàn thành review/publishing.
4. Kiểm người dùng ngoài nhóm nội bộ có thể tìm/tham gia theo điều kiện.
5. Cung cấp release notes, bug report channel, opt-out guidance và cách gửi logs đã scrub.
6. Theo dõi installation cohorts, crash/ANR/slow startup/sync issues.
7. Dừng/mở rộng theo gate do nhóm phê duyệt.

Không đưa feature chưa đáp ứng privacy/permission policy vào open chỉ vì “testers chấp nhận rủi ro”.

### 7.3. Open test vẫn cần server controls

Rate limits, abuse prevention, per-report authorization, trial accounts, upload quota, data deletion, secure notification routing và secret management phải hoạt động trước khi test mở. Không để free-text issue reports tự động log tọa độ, access token hoặc ảnh chứng cứ thật.

### 7.4. Closed và open khác “production staged rollout”

Closed/Open thường nhắm tester đã tham gia thử, còn **production rollout** mở cho người dùng đủ điều kiện phát hành chính thức. Một người đang ở open test có thể tiếp tục nhận bản test theo quy tắc enrollment/phiên bản; trước khi đánh giá production cohort phải xem active tester states. Không đo crash rate production bằng cách âm thầm trộn tất cả open testers vào mẫu mà không phân tầng.

### 7.5. Thu hồi hoặc dừng open test

Việc pause/stop testing track, giới hạn availability, thay release và xử lý tester opt-out tùy Console. **Không tự gỡ version đang cài**, cũng không thu hồi dữ liệu trên backend chỉ bằng một thao tác Play. Nếu có lỗi nghiêm trọng, dùng kill switch an toàn/hotfix, hướng dẫn người thử, audit logs và data retention, không đẩy một versionCode thấp hơn rồi mong mọi máy rollback.

### 7.6. Điều kiện quyết định chuyển production

Đội phát hành cần sign-off: policy/account eligibility, artifact signing/versionCode, supported device tests, offline migration, permissions, backend auth, billing/push/deep link nếu áp dụng, crash/ANR và critical issue list, UX/accessibility, privacy, store listing và hỗ trợ người dùng. Một bản open test có nhiều downloads nhưng thiếu test account switching vẫn có thể **NO-GO**.

### 7.7. Khi app chỉ dành cho tổ chức

Nếu FieldNotes là app nội bộ B2B, open testing có thể **không phù hợp** dù Console hỗ trợ; closed testing với đối tác/môi trường được phép đôi khi đủ trước production/managed distribution theo policy. “Tạo đủ tất cả tracks” không phải mục tiêu; **chọn ít kênh nhất để có bằng chứng đúng**.

### 7.8. Thu thập phản hồi không được tự biến thành public support

Open testers có thể gửi feedback qua kênh Google Play/Console hoặc ứng dụng theo workflow hiện hành. Cần phân quyền nhân viên xử lý, SLA phù hợp, không xuất tester emails/bug attachments cho người ngoài, và xóa/ẩn thông tin cá nhân theo policy. Đừng dán screenshot chứa token hoặc nháp thật lên issue công khai.

## 8. Quản lý release/version giữa các track

### 8.1. Release là tập hợp những gì?

Một bản ghi release nên lưu **app identifier, track, artifact hash, versionCode, versionName, upload signer fingerprint, Play app signing cert (khi có), manifest/target API, release notes, reviewer/publish state, timestamps, tester cohort và backend config**. Không ghi private key/password vào release metadata.

### 8.2. VersionCode cần quy hoạch trước

~~~text
Example:
versionCode 260601 -> internal candidate A0
versionCode 260602 -> closed candidate A1
versionCode 260603 -> open candidate A2
versionCode 260604 -> production candidate A3
~~~

Đây là một **chiến lược ví dụ**, không bắt buộc mỗi track có code khác. Có thể promote cùng artifact nếu feature/state giống và Console cho phép, tránh rebuild không cần thiết. **Không cố tái sử dụng versionCode đã chiếm hoặc upload một version không được Play chấp nhận** chỉ để giữ số đẹp.

### 8.3. Nhiều track không tạo máy ảo độc lập

Một máy cài cùng `applicationId` chỉ có **một** package cài đặt theo profile/user Android, không có một bản internal và một bản closed chạy song song trong cùng context bình thường. Nếu muốn thử hai binary cạnh nhau, có thể dùng package khác qua `applicationIdSuffix`, nhưng lúc đó **không** kiểm đúng đường update của same package. Dùng nhiều thiết bị/test user hoặc chuyển track theo quy trình kiểm soát.

### 8.4. Bản nào đến một tester?

Play quyết định bản phân phối dựa trên trạng thái tham gia track, phiên bản đủ điều kiện, thiết bị, region và chính sách precedence; không gán công thức “versionCode lớn nhất luôn thắng” mà bỏ qua eligibility/track rules. Khi xảy ra tranh chấp, xác minh bằng **Play Console release state + account/opt-in + observed installed version**, và dùng tester riêng cho từng track.

### 8.5. VersionCode tăng không làm đồng bộ ngay

Sau release mới còn có processing/review/publish/cache/propagation. Một người không thấy update ngay không chứng minh build signed sai. Không khuyên xóa app để “ép update” nếu có dữ liệu chưa sync; thử Play store refresh/đúng account/wait according to observed state và thu evidence.

### 8.6. Promotion thay vì rebuild khi nào?

Nếu một artifact đã vượt internal, closed, open với cùng code/config và dữ liệu release evidence đầy đủ, promote **cùng artifact** thường giảm thay đổi ngoài ý muốn. Nếu cần hotfix, target SDK update hoặc thay backend contract, build/version mới với regression tương ứng. Ghi rõ **promoted artifact digest**; không viết release notes nói “same build” trong khi bytecode mới.

### 8.7. Review/publish và managed publishing

Console có thể tách **submission for review** và **publication** tùy trạng thái/app và tùy chọn managed publishing. “Ready to publish” không nhất thiết đã xuất hiện cho testers; “in review” không phải “rejected”; “live” không có nghĩa mọi account/device nhận tức thì. Phải ghi actual publishing state và track.

### 8.8. Track và backend kill switch

Nếu phát hiện sync tạo duplicate, có thể tạm dừng mở rộng track, tắt feature rủi ro bằng remote config được bảo vệ **nếu đã thiết kế** hoặc ra hotfix, nhưng kill switch không được xóa nháp/outbox hay bypass authorization. Một flag đổi trạng thái trên server phải có owner, expiry, audit và rollback test. Không giả Google Play có quyền dừng một API của backend.

## 9. Xác minh tester eligibility và xử lý khi không nhận bản

### 9.1. Năm tầng kiểm tra

~~~mermaid
flowchart TD
    A["1. Console release available?"] --> B{"Yes"}
    B --> C["2. Correct Google account eligible?"]
    C --> D["3. Track enrollment / opt-in active?"]
    D --> E["4. App/package/device/region compatible?"]
    E --> F["5. Play distributed artifact/version observed?"]
    F --> G["Test business flows and collect evidence"]
~~~

Đây là **thứ tự triage**, không phải bảng nội bộ thuật toán Google Play. Khi thiếu thông tin ở một tầng, giải quyết tầng đó trước thay key hoặc thay versionCode.

### 9.2. “Bạn không được phép tham gia test”

Kiểm địa chỉ email được thêm vào tester list, **đó có phải Google account đã đăng nhập Play Store hay không**, group membership đã phản ánh, tester có thể thuộc hạn chế domain/policy, và link có đúng track không. Trong tổ chức dùng nhiều Google accounts trên cùng điện thoại, app install account có thể khác account đang mở Gmail. Không yêu cầu tester gửi mật khẩu/OTP hay screenshot chứa thông tin riêng tư.

### 9.3. “Link đúng nhưng trang không có app”

Kiểm release chưa được publish, app availability, eligible region/device, account/test participation và store processing. Một link có thể bị copy sai hoặc đã đổi do config. **Không lấy deep-link trôi nổi trên mạng làm link thay thế**; lấy opt-in URL từ đúng app/track của Console.

### 9.4. “Không có nút Update”

Tester có thể đã cài cùng hoặc cao hơn `versionCode` của release đủ điều kiện, đang ở track khác, device không nhận artifact mới, Play chưa phân phối xong hoặc installed app từ kênh khác có signing identity mismatch. Ghi `installed package + versionCode + signer (khi có quyền kiểm)` và Play store account; **không xóa app ngay** khi còn nháp ngoại tuyến.

### 9.5. Người thử rời cohort

Khi opt-out hoặc bị gỡ nhóm, hệ thống phân phối bản cập nhật theo chính sách Play/track mà không tự xóa nội dung địa phương hoặc thu hồi API session của app. Nếu cần offboard do dữ liệu nhạy cảm, backend phải revoke/expire credentials, ngừng cấp quyền tenant và xử lý retention theo policy; không coi việc gỡ tester khỏi Google Group là một operation xóa dữ liệu.

### 9.6. Play country/device compatibility

Android target device catalogs, `minSdk`, ABI, hardware/feature requirements, manifest permissions, screen/device configuration và geographical availability có thể ảnh hưởng eligibility. Nếu app khai báo camera required khi nghiệp vụ chỉ cần chọn ảnh tùy chọn, một số thiết bị không camera có thể bị lọc khỏi listing. Cần review **merged manifest và device compatibility** trước khi kết luận tester account sai.

### 9.7. Nên lập tracker trạng thái

| Trường theo tester synthetic | Giá trị |
| --- | --- |
| `testerAlias` | T-01, không lưu email trong báo cáo public |
| `intendedTrack` | closed |
| `eligibility` | authorized / not authorized / unknown |
| `optIn` | yes / no / unknown |
| `releasePublished` | yes / pending / unknown |
| `installedVersionCode` | observed value |
| `baselineVersionCode` | nếu là upgrade |
| `osAndDevice` | model class/API build |
| `testOutcome` | PASS / FAIL / NOT RUN |

Tách bản log nội bộ có email thật khỏi bảng công khai; lấy consent theo policy và chỉ lưu tối thiểu.

### 9.8. Test cá nhân với nhiều account dễ sai

Nếu cùng tester được thêm vào internal, closed và open đồng thời, khó biết release/eligibility nào tác động. Dành **account riêng cho mỗi track khi có thể**, hoặc ghi rõ opt-out/opt-in sequence, phiên bản đang cài và Store state. Không đổi `applicationId` chỉ để giải quyết danh sách tester nếu mục tiêu là kiểm update production app.

## 10. Ma trận thiết bị, hệ điều hành và phiên bản đã cài

### 10.1. Fresh install khác upgrade

| Tình huống | Điều được kiểm |
| --- | --- |
| Fresh install bản thử | App package, signing, first-run setup, consent, login. |
| Update từ production baseline | In-place update, DB migration, outbox, sessions, local files. |
| Update từ internal baseline | Version progression, features và data migration. |
| User đã opt-in closed rồi nhận release mới | Eligibility, precedence và installed version thực. |
| App uninstall/reinstall | Mất dữ liệu local/backup behavior theo policy, **không** thay test upgrade. |

Test chỉ fresh install có thể bỏ sót lỗi schema migration, saved state restore hoặc pending WorkManager jobs.

### 10.2. Chọn device matrix theo rủi ro

~~~text
Android OS:
  minSdk cohort still supported
  current mainstream API cohort
  newer OS/beta only if in support scope

Hardware and vendor:
  flagship + low-memory midrange
  device with Google Play services
  different OEM background policies

User states:
  new install
  old version with D-17 and pending outbox
  account A -> logout -> B
  location/photo permissions grant/deny/revoke

Network:
  offline first launch
  flaky/wifi->cellular
  HTTP timeout after server commit
~~~

Không chọn “một emulator mới nhất” rồi suy đủ độ bao phủ. Device matrix nên có **mỗi cohort một lý do rủi ro**, tester owner và expected evidence.

### 10.3. Play Pre-launch report hỗ trợ chứ không thay kiểm người dùng

Play có thể cung cấp automated pre-launch testing/report insights trên môi trường do Google quản lý tùy app/trạng thái; hữu ích phát hiện crash, compatibility, accessibility hoặc UI issues theo khả năng hiện hành. Nhưng robot không nhất thiết đăng nhập được flow có MFA, tạo nháp đủ điều kiện, mô phỏng backend commit-after-timeout hoặc kiểm Apple/MDM. Dùng **test credentials có scope hạn chế** nếu kênh/hướng dẫn hỗ trợ, không cấp account production chứa PII.

### 10.4. Release-like build và R8

Nếu R8 đổi tên class được reflection/serialization dùng, bản debug có thể chạy còn release crash khi deserialize database/network payload. Test bản **Play-generated install** hoặc release-like artifact với cùng minification/ABI, không lấy screenshot debug làm dấu hiệu hoàn thành.

### 10.5. Permissions và behavior theo target SDK

`targetSdk` không chỉ là số đáp ứng policy; nó có thể ảnh hưởng runtime permission behavior, background limitations, media access và notification prompts theo OS. Khi nâng target, cần test permission denial/revoke, Photo Picker, deep links và WorkManager trong release candidate. Không xin quyền rộng hơn chỉ để làm automation pass.

### 10.6. Tính liên tục account/session

Cập nhật app không được ghi đè token của account A bằng thông tin B hoặc bỏ qua device credential lifecycle. Test login sau upgrade, token refresh, logout, switch account, callback muộn và backend per-report ACL. Nếu local secure key unavailable sau restore, cần reauth an toàn, không fallback plaintext.

### 10.7. Test backup/restore khác update

Android backup/restore sau đổi máy, uninstall/reinstall hoặc thay OS có điều kiện dữ liệu và key invalidation riêng; test tách khỏi in-place app update. Với FieldNotes, nếu local nháp chưa đồng bộ và bị uninstall, data recovery có thể không thể; **không hướng dẫn uninstall** như bước chuẩn khắc phục cập nhật lỗi.

### 10.8. Kết quả phải gắn artifact cohort

`Android API 35` tự nó không đủ: record `device model/OEM`, Play version khi cần, installed versionCode, track/opt-in, artifact hash (nếu có), backend/environment và scenario ID. Một bug “máy Samsung” không tái hiện được nếu thiếu OS build, permissions và app version.

## 11. Kiểm tính bền của nháp ngoại tuyến và outbox sau bản Play update

### 11.1. Vì sao release track vẫn phải test offline?

FieldNotes cho phép tạo biên bản `R-101` khi không có mạng. AAB mới có thể thay Room schema, file location, worker scheduling, serialization hoặc permission behavior; một lần update qua Play thực chất thay binary/app data code trong khi **dữ liệu local còn tồn tại**. Đây là điểm dễ phá draft nếu code migration sai hoặc quá sớm đánh trạng thái `synced`.

### 11.2. State machine cần giữ nguyên

~~~mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> LocalSaved: Durable draft + outbox commit
    LocalSaved --> PendingSync: Queued operation persisted
    PendingSync --> Syncing: OS/network/session permits
    Syncing --> Acked: Verified server receipt
    Syncing --> PendingSync: Retry/unknown remote result
    Syncing --> Conflict: Server revision differs
    Syncing --> AuthRequired: Session no longer valid
~~~

`Play release installed` không phải transition sang `Acked`. Nếu worker chưa chạy sau update, UI vẫn phải cho biết “Đã lưu trên thiết bị, đang chờ đồng bộ”.

### 11.3. Test nâng cấp độc lập

~~~text
Precondition:
  A0 installed via intended Play track.
  Account A/W-1, draft D-17 revision 5.
  OP-17 PENDING, R-101 not ACKED on server.
  Network disabled.

Action:
  Update same package from Play to A1.
  Relaunch, still offline.

Expected:
  D-17 revision 5 with correct content.
  OP-17 still PENDING (no silent deletion).
  No network activity or false "Synced" claim.
  When authorized network returns, reconcile using SAME OP-17.
~~~

Nếu candidate nâng schema, test transaction/migration bằng data fixture thực của A0; **không tạo một DB mới theo schema A1 rồi gọi đó là migration test**.

### 11.4. Kiểm thử server commit nhưng mất HTTP response

Server đã nhận `OP-17` và commit `REC-17`, response bị drop. A1 khởi động lại sau update và thấy outbox pending. Mong đợi: retry/reconcile với **cùng operation ID**, backend idempotency ledger trả một logical effect/receipt; UI chỉ ACK sau verified receipt. Không tạo `OP-18` chỉ vì app version đã đổi.

### 11.5. Background scheduling không cam kết giờ chạy

WorkManager/OS scheduler có thể bị hoãn do pin, mạng, Doze/OEM behavior. Khi bản test cài xong, “30 giây không sync” chưa chứng minh worker mất; kiểm constraints/outbox state/worker logs redacted, thiết bị và policy. Có thể yêu cầu foreground sync hợp lệ theo user action, nhưng không đặt background polling vòng lặp để lách OS restrictions.

### 11.6. Attachment và content URI

Nếu người dùng đã chọn ảnh qua system picker, raw content URI grant có thể hết hạn tùy flow. Trước khi đưa vào outbox dài hạn, cần app-owned durable copy hoặc persisted grant hợp lệ, staging cleanup, file owner/size checks. Update Play phải giữ local file references đúng; không dùng app cache evictable làm nơi duy nhất lưu ảnh chưa gửi.

### 11.7. Kiểm A/B account sau update

~~~text
A logs in -> creates D-17/OP-17.
A logs out while device offline.
B logs in -> opens R-202.
Late callback or old worker for A arrives after update.
Expected: B sees no A draft/attachment, B token never sent for OP-17.
Backend independently denies B access to R-101.
~~~

Sự kiện này là **security/privacy gate**; không coi chỉ là UI bug dù dữ liệu hiện thoáng qua.

### 11.8. Không cleanup outbox vì user thoát beta

Tester opt-out hoặc chuyển production track không tự chứng minh local pending operations an toàn để xóa. Product cần retention/deletion policy minh bạch; nếu cần reset test tenant, phải báo và bảo toàn user data theo thỏa thuận. Track switch không phải logout và cũng không phải local DB wipe.

## 12. Quyền riêng tư, backend và tài khoản thử nghiệm

### 12.1. Play tester access khác API authorization

Người được phép cài bản thử qua Google Play **không tự có quyền** sửa `R-101` trong backend FieldNotes. Backend phải xác minh token/session, workspace, report-level ACL, upload capability và idempotency. Nếu bản closed test bị tải sang thiết bị người ngoài qua kênh không mong muốn, bảo mật backend vẫn phải ngăn truy cập trái phép.

### 12.2. Tách dữ liệu test và dữ liệu thật

Có thể dùng test tenant + identity provider roles riêng, seed synthetic reports, bucket/storage isolation và policy xóa dữ liệu thử. Nếu cùng binary dùng staging backend, bảo đảm QA không có admin bypass trong production; flag client `isBeta=true` không là chứng cứ authorization. **Đừng cấp service-account credentials cho ứng dụng Android** chỉ để tester có thể đăng nhập nhanh.

### 12.3. Data safety và privacy declarations

Google Play có các biểu mẫu chính sách về thu thập/chia sẻ dữ liệu và disclosure; app dùng location, ảnh chứng cứ, analytics, push, crash logs cần xem dữ liệu thực truyền qua network, SDKs và retention. Test track không tự miễn policy. Nếu app thay SDK analytics giữa các bản, review lại data flows/consent và khai báo hiện hành trước khi publish.

### 12.4. Logging an toàn cho tester

| Nên ghi khi được phép | Không ghi dưới dạng thô |
| --- | --- |
| versionCode, track intended/test alias, OS/API, error code | Access/refresh token, cookie và secret. |
| Operation ID ngẫu nhiên đã scrub, retry attempt count | Raw signed URL/query signatures. |
| Sync state/elapsed time, server receipt presence | Tên khách hàng, nội dung báo cáo, full địa chỉ. |
| Crash stack đã redacted theo policy | GPS precise coordinates và ảnh riêng tư. |

Thận trọng: **app không có API chuẩn đảm bảo suy ra được Play track đang phân phối từ một trường `BuildConfig`**. Nếu analytics gắn label `intendedTrack` theo config test, phải coi là thông tin vận hành có thể sai và đối chiếu với Console/account eligibility. Tránh log raw Google account email nếu không cần.

### 12.5. Phân quyền tester trong Console không thay ủy quyền dữ liệu

Google Groups dùng để cấp quyền nhận build. Nếu nhân viên rời closed group, backend cần xử lý quyền account/tenant riêng; quyền cài bản thử đã cài không bị lấy lại ngay bằng cách gỡ nhóm. Test revocation trực tiếp ở backend bằng tài khoản A/B.

### 12.6. Permissions device theo least privilege

Cho chọn ảnh nên dùng system Photo Picker khi đủ thay vì xin đọc toàn bộ thư viện. Vị trí một lần chỉ xin quyền khi user cần, có fallback chọn thủ công; notification permission cần context phù hợp với target/OS. Nếu app yêu cầu quyền mới trong update, test thông báo rõ và khi từ chối vẫn có workflow thay thế.

### 12.7. Test payment không được để phát sinh charge thật

Nếu có in-app products/subscriptions, cấu hình **Play Billing test accounts/license testers và test purchases** theo tài liệu hiện hành; chỉ tham gia test track chưa là bằng chứng mọi giao dịch sẽ là sandbox. Phải kiểm account/console settings, UI nhận biết thử nghiệm, transaction result và backend validation; không phát hành mã hardcode “purchase success” bypass server verification.

### 12.8. Retention và user exits

Khi closed/open test kết thúc, tester có thể giữ app/bản địa phương. Cần cung cấp opt-out/account deletion/data retention guidance, xử lý test records/buckets/notifications theo cam kết. Không tự xóa account production dựa trên test-cohort email và không để data thật trong công cụ crash reporting ngoài chính sách.

## 13. Kiểm thử tích hợp Google Play Billing, thông báo và liên kết ứng dụng

### 13.1. Test track không phải cờ “mọi giao dịch đều giả”

Play Billing có hệ thống sản phẩm, subscription base plan/offer, purchase flow, license testers, test purchases và xác minh server theo chính sách riêng. Track access và license testing settings là **hai trục cấu hình cần kiểm**; không giả tester đã opt-in closed đồng nghĩa có thể mua sandbox mọi sản phẩm. Một giao dịch thật ngoài ý muốn là rủi ro tiền bạc/quyền lợi; dùng tài khoản thử được ủy quyền và xác minh Play UI báo hình thức test tương ứng.

### 13.2. Bảng kiểm Billing theo business state

| Scenario | Điều cần chứng minh |
| --- | --- |
| Mua thử thành công | Purchase token được backend verify, entitlement cấp đúng user/product, acknowledge/consume theo loại sản phẩm. |
| User cancel | Không cấp entitlement, UI không báo charge/success. |
| Pending transaction | Không cấp quyền sớm; xử lý chuyển trạng thái theo contract. |
| Renewal/revocation/refund test | Entitlement server và app state cập nhật đúng; không dựa client local flag. |
| Đổi account Google Play và app login | Không cấp entitlement của A cho account B; owner mapping được chứng minh. |
| App upgrade giữa hai track | Restore/reconcile purchase qua backend, không double-grant. |

Nếu bản FieldNotes không có chức năng mua trong app, đánh ca Billing `N/A` có lý do; **đừng thêm Billing dependency chỉ để đủ checklist**.

### 13.3. Server-side purchase verification

Một app có thể gửi purchase token tới backend; server gọi API có quyền thích hợp để xác minh trạng thái và liên kết entitlement. **Không tin** `BillingClient` callback duy nhất là bằng chứng mua hợp lệ, không hardcode `isPremium=true` trong beta. Credentials của Google Play Developer API là server-side, không đóng vào AAB.

### 13.4. FCM/push trên bản thử

Kiểm app nhận/refresh device token, đăng ký với backend đúng environment và account. Payload push chỉ chứa opaque report ID/action khi phù hợp; tap notification phải recheck session/report ACL. FCM provider accepted không chứng minh Android hiển thị notification, nhất là permission/channels/OS settings khác nhau. Track không cấp runtime notification permission thay user.

### 13.5. Deep links và chữ ký Play

Android App Links, OAuth/API integrations hoặc SDKs có thể gắn package name và signing certificate fingerprint. Với Play App Signing, phải dùng **fingerprint của APK phân phối từ Play** theo integration requirements, không nhầm upload certificate của AAB. Closed/internal track nhận cùng app signer khi cấu hình tương ứng, nhưng mỗi API provider có registration rules riêng. Test tap link từ browser/email, login requirement, back navigation và account ACL.

### 13.6. App cài ngoài Play tạo lỗi so sánh

Một tester đã cài APK tự ký ngoài Play với **cùng package nhưng khác signer** có thể không update qua Play, dù AAB trong closed track hợp lệ. Hỏi origin of installed app trước khi gợi ý gỡ cài đặt; nếu có offline reports, cần export/sync hợp pháp trước mọi cách sửa xóa ứng dụng.

### 13.7. Google Play Integrity không thay server ACL

Nếu ứng dụng dùng Play Integrity API hay tín hiệu môi trường để giảm abuse, kiểm test response/quotas/availability theo hướng dẫn current provider. Một tín hiệu integrity tốt **không tự cấp quyền** đọc `R-101`; backend còn phải xác thực user, tenant và report ACL. Không chặn tất cả thiết bị hợp lệ trong closed cohort chỉ vì fake environment không giống production mà không có UX/fallback policy.

### 13.8. Tách thử OAuth và session

OAuth redirect/callback sau cài từ Play có thể bị ảnh hưởng package/certificate registration. Test sign-in, refresh, cold start, link resume, logout, account switch, lock/unlock sau update. **Không** share production passwords/OTP hay service secret trong tester instructions. Với app dùng multiple identity providers, lập coverage theo provider thay vì suy một login test đủ cho tất cả.

## 14. Thu thập phản hồi, đánh giá chất lượng và các chỉ số release

### 14.1. Đo đủ funnel tham gia

~~~text
Invited eligible accounts
   -> opted-in testers
   -> device installs/updates observed
   -> active participants
   -> completed intended scenarios
   -> feedback/issues with evidence
~~~

Đếm từng bước có định nghĩa riêng. “Đã thêm 100 email” không bằng 100 người đã opt-in; 100 lượt tải không tương đương 100 người dùng active; 100 feedback items có thể từ 3 người. Với các yêu cầu Google về qualifying testers, dùng **định nghĩa và dashboard chính thức hiện hành**, không dùng spreadsheet analytics tự xây để tuyên bố đã đạt policy.

### 14.2. Mẫu funnel giả có phép tính

Giả định một cohort đóng có `40` invitations, `32` Google accounts đủ điều kiện, `26` người xác nhận opt-in, `21` thiết bị thực cài/upgrade, `18` active participants và `14` người active có gửi feedback.

| Tỷ lệ | Phép tính | Kết quả |
| --- | --- | --- |
| Eligible / invited | 32 / 40 | **80%** |
| Opt-in / eligible | 26 / 32 | **81,25%** |
| Installed / opted-in | 21 / 26 | **≈ 80,77%** |
| Active / installed | 18 / 21 | **≈ 85,71%** |
| Feedback / active | 14 / 18 | **≈ 77,78%** |

Đây là **dữ liệu dạy học**, không phải số liệu Play Console. Một device có thể không tương đương một user; hệ thống đo phải chuẩn hóa khi so giữa cohorts.

### 14.3. Crash-free sessions và crash-free users khác nhau

Giả sử một mẫu test độc lập có **600 sessions**, trong đó **2 sessions khác nhau** có crash; số crash-free sessions = 598 và tỷ lệ = \(598/600 \times 100 \approx 99{,}67\%\). Nếu 2 crashes đều thuộc cùng một user, crash-free **users** không thể tính nếu không biết tổng users và mapping crash/user. Không gộp ANR với crash trừ khi metric định nghĩa rõ.

### 14.4. Percentile và kích thước mẫu

Một bộ 20 thời gian startup giả đã sắp xếp (ms):

~~~text
100, 110, 120, 130, 140, 150, 160, 170, 180, 190,
200, 210, 220, 230, 240, 250, 260, 270, 280, 1200
~~~

Theo **nearest-rank**: \(\text{rank}_{95}=\lceil 0{,}95\times20\rceil=19\), nên **P95 = 280 ms**; P99 có rank 20 nên **P99 = 1.200 ms**. Chỉ 20 samples là quá ít để suy phân phối production; phải ghi phương pháp percentile (tool có thể nội suy khác) và điều kiện thiết bị.

### 14.5. Crash/ANR theo Android Vitals

Google Play có các chỉ số chất lượng Android vitals và thresholds/policy thay đổi theo thời điểm; cần xem dashboard app/country/device/OS, xác định metric là user-perceived crash/ANR, session/user denominator hay threshold cụ thể. Không lấy 99,67% của dataset giả ở trên làm bằng chứng đạt ngưỡng Android Vitals hoặc chất lượng production.

### 14.6. Báo cáo lỗi phải tái hiện được

Mẫu issue:

~~~text
Issue ID: QA-142
Intended track: closed
Observed Play build: versionCode 260602
Device: Android API, OEM, model, available memory
Install path: upgrade A0 -> A1 (not fresh install)
Session state: account A test user, no raw credentials
Network and permissions: offline, location denied
Steps: create D-17 -> close -> update -> reopen
Expected: D-17 revision 5 + OP-17 pending
Actual: [fill after test]
Evidence: scrubbed event IDs, stacktrace/migration logs
Severity and owner:
~~~

Nếu thiếu actual vì case chưa chạy, ghi **NOT RUN**. Không gửi screenshot có user email, nháp thật, token hoặc precise GPS lên issue công khai.

### 14.7. Phân tầng metrics để tránh Simpson's paradox

Một bản open test có crash rate tổng thể đẹp nhưng Android API thấp bị lỗi nặng; nếu cohort API thấp nhỏ, average che dấu vấn đề. Tách theo versionCode, OS/API, OEM, install/upgrade, online/offline, test track và account group khi được phép. **Bảo vệ quyền riêng tư trong nhóm nhỏ**: không public bảng chỉ một tester có thể định danh.

### 14.8. Feedback có bias

Closed testers thường hiểu sản phẩm hơn người dùng mới; open testers tự chọn tham gia có thể khác population production; thiết bị QA hiếm có pin yếu như người dùng thật. Đừng suy tỷ lệ bug của 20 người thành universal production failure rate. Sử dụng mục tiêu coverage + severity + confidence, không chỉ một con số.

## 15. Release gates, mức độ lỗi và điều phối quyết định

### 15.1. Chính sách khác gate nội bộ

| Gate | Ai xác minh | Ví dụ |
| --- | --- | --- |
| Play Console eligibility/policy | Account/store owner | App permitted to publish, testing requirement satisfied nếu áp dụng. |
| Artifact/security | Mobile release + security | Approved AAB, upload cert, manifest/privacy declarations. |
| Functional/compatibility | QA feature owners | Migration, permissions, login/offline/sync. |
| Backend/operations | Backend/SRE | Auth, ACL, rate limits, receipt/idempotency, monitoring. |
| User experience/accessibility | Product/design/QA | Onboarding, large text, TalkBack, error fallback. |
| Business/release approval | Release manager | Severity thresholds, rollout/rollback or forward-fix plan. |

Đạt tiêu chí Google cho production access **không tự đạt** các gate chất lượng nội bộ; ngược lại QA pass không bỏ qua policy review.

### 15.2. Phân loại severity theo tác động

| Severity minh họa | Ví dụ | Quyết định |
| --- | --- | --- |
| P0 | A thấy dữ liệu B; mất nháp chưa sync; sai entitlement; token lộ | **NO-GO** và incident response. |
| P1 | Upgrade crash trên OS còn hỗ trợ; worker tạo duplicate report | Tạm dừng/NO-GO cho cohort, fix và retest. |
| P2 | UI overflow trên màn nhỏ, có workaround và không mất dữ liệu | Có thể LIMITED GO khi scope/risk được duyệt. |
| P3 | Lỗi cosmetic không chặn workflow | Có thể lên backlog nếu team chấp thuận. |

Đây là **rubric nội bộ mẫu**, không phải Google Play policy. Cần ghi owner và deadline remediation, không đổi P0 thành P3 chỉ vì gần ngày release.

### 15.3. Tiêu chí GO không thể chỉ là “không thấy crash”

Ví dụ release gate FieldNotes:

- AAB chính xác, Store available và tester enrollment verified.
- Migrated drafts/outbox preserved sau in-place upgrade.
- Backend denies cross-account report access.
- Token/PII/log security review PASS.
- Permissions grant/deny và manual fallback PASS.
- Critical device API/OEM cohorts có evidence.
- Billing/push/deep links PASS hoặc documented N/A.
- P0/P1 mở = 0 theo rubric nội bộ; P2 risks được phê duyệt.
- Có production monitoring, halt/forward-fix owner.

Không đủ dữ liệu thì **NO-GO hoặc LIMITED GO** với phạm vi ghi rõ, không đánh mọi ô PASS theo kế hoạch.

### 15.4. LIMITED GO có điều kiện

Nếu một lỗi UI chỉ xảy ra ở form factor chưa hỗ trợ được khai báo rõ hoặc một feature không critical có fallback/flag, có thể hạn chế phạm vi release **khi không vi phạm policy** và approval xác nhận. Không dùng LIMITED GO để bỏ qua mất dữ liệu, rò thông tin, backend auth hoặc lỗi signer làm installed base không update.

### 15.5. Dừng thử nghiệm khi nào?

Kích hoạt stop condition khi privacy breach, data loss, unauthorized charges, repeated crash/ANR vượt ngưỡng nội bộ, release artifact sai signer, update không thể recovery, hoặc server bị quá tải. Cần thủ tục **freeze publish, isolate backend feature, thông báo tester, bảo toàn evidence**. Không assume xóa release khỏi track sẽ xóa binary đã cài.

### 15.6. Phát hiện lỗi sau khi đã lên production

Production staged rollout có thể được **halt** để hạn chế distribution thêm, nhưng người đã update vẫn ở bản mới. App phải hỗ trợ kill switch an toàn khi có thiết kế, hotfix versionCode cao hơn và server compatibility; không ép “rollback APK” với versionCode thấp/signer khác mà không biết quy tắc Android.

### 15.7. Một release decision record

~~~text
Decision ID: PLAY-FIELDNOTES-2026-XX
Track / app / package:
Artifact hash / versionCode / upload cert fingerprint:
App signing cert and update lineage (when applicable):
Play review/publishing state:
Eligible/opted-in/installed/active tester counts:
Supported device/OS/upgrade matrix:
Offline migration and account authorization evidence:
Crash/ANR/performance cohorts and denominators:
Privacy/Billing/Push policy review:
P0/P1/P2 issues and owners:
Outcome: GO / LIMITED GO / NO-GO
Staging/production follow-up owner:
Actual evidence and remaining NOT RUN cases:
~~~

### 15.8. Quyết định khác hành động Console

Một meeting quyết định GO chưa tự tạo Production release. Người có quyền phải thực hiện và xác minh release/publish/rollout trong Play Console theo workflow. Tương tự, thấy release “live” chưa chứng minh mọi tester đã cài; mỗi mốc cần record riêng.

## 16. Ma trận 80 ca GP01–GP80 theo track, artifact và kịch bản sử dụng

**GP01–GP80 là kế hoạch kiểm thử, chưa chạy.** Mỗi hàng là **ca độc lập** với môi trường/tài khoản/phiên bản được reset theo fixture của chính nó; không cộng outbox revisions, tester counts hoặc incidents giữa các ca. Khi triển khai, điền actual Play Console state, OS/device/build, account eligibility, expected/actual, evidence đã scrub và `PASS/FAIL/NOT RUN/N/A`. Một ca test mock/fake không chứng minh Console, store delivery hoặc backend production đã PASS.

### 16.1. GP01–GP10 — chọn track và điều kiện sẵn sàng

| ID | Kịch bản | Expected |
| --- | --- | --- |
| **GP01** | Team muốn smoke một AAB mới với vài QA đã biết. | Internal testing phù hợp; còn cần Play availability/device evidence. |
| **GP02** | Pilot B2B chỉ cho danh sách khách hàng được mời. | Closed testing với group/list và consent/authorization riêng. |
| **GP03** | Product muốn người dùng bên ngoài chủ động tham gia rộng. | Open testing khi Console/policy/privacy gate cho phép. |
| **GP04** | Phát cho người dùng chính thức theo từng bước. | Production/staged rollout, không nhầm closed/open opt-in. |
| **GP05** | Dev gửi Internal App Sharing link rồi tuyên bố đạt closed-testing condition. | **Không** tương đương; kiểm qualifying requirement trong Console. |
| **GP06** | Một account cá nhân mới gặp yêu cầu production access. | Xác minh thực tế cohort/duration trong account dashboard, không dùng số universal. |
| **GP07** | Internal QA chỉ thử emulator mới. | Chưa đủ old OS/OEM/update evidence; mở rộng matrix. |
| **GP08** | Team muốn tạo tất cả tracks dù app chỉ dành nội bộ. | Chọn tối thiểu các kênh cần thiết theo risk/policy, không chạy theo số lượng track. |
| **GP09** | Test track còn thiếu Data safety/permission declarations. | Kiểm policy requirements; testing không tự miễn review. |
| **GP10** | Console access ở sole employee đã rời nhóm. | Account role/break-glass blocker; chưa đủ quyền release. |

### 16.2. GP11–GP20 — tester list, Google Group và opt-in

| ID | Kịch bản | Expected |
| --- | --- | --- |
| **GP11** | Email tester đã thêm vào list, chưa opt-in. | Không tính như installed/active, hướng dẫn flow tham gia. |
| **GP12** | Tester login Play bằng Google account khác email mời. | Kiểm đúng account, không cấp quyền chỉ nhờ link. |
| **GP13** | Group member chưa thấy quyền closed. | Kiểm membership và propagation, group/domain settings. |
| **GP14** | Tester gửi closed opt-in URL cho người ngoài nhóm. | Không tự bypass eligibility; vẫn phải có backend ACL. |
| **GP15** | Tester là thành viên đồng thời internal và closed. | Kiểm active enrollment/track precedence/actual installed version. |
| **GP16** | Người thử opt-out nhưng còn app đã cài. | Track opt-out không tự xóa data/revoke backend session. |
| **GP17** | Danh sách người mời có 100 email nhưng chỉ vài người tham gia. | Tách invited, eligible, opted-in, installed, active. |
| **GP18** | Closed tester bị loại khỏi Google Group. | Cập nhật eligibility; revoke backend role nếu cần theo policy riêng. |
| **GP19** | Tester nhận sai link của app/package khác. | Verify Console source app/package/track, không đoán link. |
| **GP20** | Một người đăng nhập nhiều Google accounts trên máy. | Xác định account Play đang nhận test, không yêu cầu OTP/password. |

### 16.3. GP21–GP30 — bản AAB, ký và versionCode

| ID | Kịch bản | Expected |
| --- | --- | --- |
| **GP21** | AAB `versionCode=260601` được build nhưng chưa upload. | Build PASS riêng; track availability NOT RUN. |
| **GP22** | AAB uploaded, release còn draft/in review. | Không tuyên bố tester đã nhận; xem publishing state. |
| **GP23** | `versionName` đổi nhưng code không đủ điều kiện release. | Điều tra versionCode uniqueness/order, không coi string là update. |
| **GP24** | AAB ký bằng wrong upload key. | Upload/signature gate FAIL; không đổi Play app signer tùy tiện. |
| **GP25** | Upload cert khác Play device app signing cert. | Đúng khi Play App Signing cấu hình như vậy; record cả hai. |
| **GP26** | Tester cài APK self-signed cùng package trước đó. | Có thể không update qua Play; kiểm installed signer và offline data. |
| **GP27** | `applicationIdSuffix=.qa` dùng để thử production upgrade. | Package khác: không chứng minh in-place update của production app. |
| **GP28** | Gradle debug chạy, minified AAB release crash. | Release-like and Play-generated install tests required. |
| **GP29** | Mapping file R8 của versionCode khác bị dùng giải mã lỗi. | Symbolication evidence không đáng tin; map đúng artifact. |
| **GP30** | CI tạo bản AAB từ unreviewed PR với release secret. | Security FAIL: bảo vệ secret/job approval. |

### 16.4. GP31–GP40 — cài đặt và compatibility

| ID | Kịch bản | Expected |
| --- | --- | --- |
| **GP31** | Tester eligible, opted-in, published, device compatible. | Thử cài Play và xác minh package/version thực. |
| **GP32** | Tester không thấy nút Update vì installed versionCode cao hơn. | Kiểm precedence/version, không xóa app ngay. |
| **GP33** | App declared camera required nhưng device không có camera. | Review manifest/device filtering và optional capability. |
| **GP34** | Candidate target SDK thay đổi permission behavior. | Test grant/deny/revoke theo OS, không assume từ debug. |
| **GP35** | A0 baseline cài từ Play, A1 trên internal track. | Verify in-place update and local data migration. |
| **GP36** | Fresh install A1 thành công nhưng upgrade A0→A1 fail. | Release gate FAIL, không lấy fresh test thay migration. |
| **GP37** | Android OS cũ còn trong supported minSdk cohort. | Phải test device hoặc giảm supported scope có review. |
| **GP38** | Máy khác OEM luôn hoãn background sync. | Kiểm OS constraints/outbox, không hứa exact schedule. |
| **GP39** | Tester chỉ có Play listing screenshot. | Chưa chứng minh installed binary; cần version evidence. |
| **GP40** | Beta app được gỡ để “cài mới sửa lỗi”. | Không dùng làm upgrade workaround nếu nháp/offline data chưa backup. |

### 16.5. GP41–GP50 — offline, data migration và session

| ID | Kịch bản | Expected |
| --- | --- | --- |
| **GP41** | A0 `D-17 rev5`, `OP-17 PENDING` offline, update A1. | Dữ liệu và owner nguyên vẹn, không false ACK. |
| **GP42** | Migration mới lỗi giữa transaction. | Rollback/recovery đúng, không mất local draft. |
| **GP43** | WorkManager chưa chạy ngay sau update. | Outbox vẫn PENDING; không coi scheduler delay là data loss. |
| **GP44** | Server commit OP-17 nhưng response drop. | Retry same OP-17, no duplicate business effect. |
| **GP45** | Attachment picker URI expired sau process death. | Durable copy/grant or typed reselect, no phantom upload. |
| **GP46** | A logout, B login, callback A tới muộn. | Không show A data trong B UI/cache, discard stale result. |
| **GP47** | Worker A thức dậy khi B đã login. | Không dùng B token gửi A's OP-17. |
| **GP48** | B biết report ID R-101 của A. | Backend denies access; Play tester eligibility không thay ACL. |
| **GP49** | Test user bị gỡ closed track nhưng còn report pending. | Retention theo explicit policy; không auto delete pending drafts. |
| **GP50** | App backup/restore từ máy khác, secure key unavailable. | Reauth/recovery, không plaintext credential fallback. |

### 16.6. GP51–GP60 — permission, purchase và liên kết

| ID | Kịch bản | Expected |
| --- | --- | --- |
| **GP51** | Android Photo Picker user cancels. | Không tạo attachment giả, không require full gallery permission. |
| **GP52** | Location permission denied hoặc approximate. | Manual pin fallback, accuracy validation, no forced Always. |
| **GP53** | Notification permission denied sau target change. | Không claim notification displayed, inbox fallback. |
| **GP54** | FCM push tới R-101 được B tap. | Auth/recheck report ACL, không lộ report A. |
| **GP55** | App Link fails do dùng upload cert fingerprint. | Registration theo actual Play app signing cert/provider rules. |
| **GP56** | Closed tester không được cấu hình license test purchase. | Không assume sandbox; kiểm account/Billing settings trước trả phí. |
| **GP57** | Billing user cancels purchase. | No entitlement, no success UI. |
| **GP58** | Purchase pending chưa verified server-side. | Không cấp quyền sớm; chờ verified state. |
| **GP59** | App purchase entitlement ở A, B login cùng device. | Không cấp A entitlement cho B sai owner. |
| **GP60** | Play Integrity verdict được xem là authorization duy nhất. | Security FAIL; backend token/tenant/report ACL vẫn cần. |

### 16.7. GP61–GP70 — metrics, policy và monitoring

| ID | Kịch bản | Expected |
| --- | --- | --- |
| **GP61** | Team coi 40 invited = 40 active. | Báo sai denominator; tách eligible/opt-in/install/active. |
| **GP62** | Closed tester count đạt nhưng không có minSdk device. | Coverage gap; chưa tự đủ release gate. |
| **GP63** | Crash-free sessions 598/600. | Tính ~99,67% với denominator chính xác; không suy users. |
| **GP64** | P95 nearest-rank trên 20 samples của bài. | Rank19 = 280ms, P99 rank20 = 1200ms. |
| **GP65** | Open beta crash total thấp nhưng Android API thấp bị lỗi. | Segment cohort; không chỉ average tổng. |
| **GP66** | Team log tester token/ảnh chứng cứ để debug. | Privacy/security FAIL; sanitize logs/artifacts. |
| **GP67** | Internal track thiếu required policy declarations. | Test channel không miễn policy; xử lý Console warnings. |
| **GP68** | Pre-launch report automation pass nhưng MFA login chưa test. | Business end-to-end still NOT RUN. |
| **GP69** | Analytics gắn `BuildConfig.IS_CLOSED` như Play ground truth. | Sai nếu config không theo store; verify actual track/device evidence. |
| **GP70** | Tester gửi feedback từ tài khoản thử có PII thật. | Redact/access control/retention theo policy, không share public. |

### 16.8. GP71–GP80 — cổng phát hành và sự cố phân phối

| ID | Kịch bản | Expected |
| --- | --- | --- |
| **GP71** | Internal smoke PASS nhưng closed pilot chưa thử. | Không claim broad readiness; tăng scope có gate. |
| **GP72** | Closed test đủ thời gian nội bộ nhưng Play qualification chưa xác minh. | Console-specific eligibility chưa chứng minh. |
| **GP73** | Open testing chưa được app/account cho phép. | Không bypass policy; chọn kênh hợp lệ. |
| **GP74** | AAB đã upload nhưng chưa publish. | Không mời tester cài như release live. |
| **GP75** | Production release tạo nhưng staged rollout bị dừng. | Đừng assume mọi user reverted; monitor installed cohort. |
| **GP76** | Hotfix `versionCode` thấp hơn bản lỗi đã cài. | Không mặc định update; plan version progression/forward-fix. |
| **GP77** | Có P0 mất D-17 nhưng team muốn mở production. | NO-GO và recovery/incident response. |
| **GP78** | Backend BOLA/ACL test chưa chạy, mọi UI smoke pass. | Privacy/security gate NOT RUN; không full GO. |
| **GP79** | Support không có cách tái hiện app version/track. | Thiếu release diagnostics, triage blocker. |
| **GP80** | Release review chỉ có checklist expected, không Actual. | Ghi NOT RUN và owner/evidence; không tự công bố PASS. |

### 16.9. Mẫu báo cáo độc lập GP41

~~~text
Test ID: GP41
Target: closed testing on Play, same package installed A0
Fixture: A/W-1, R-101, D-17 revision 5, OP-17 PENDING
Network: offline before, during and after update
Action: update A0 -> A1 from Play, relaunch, read local state
Expected: D-17 rev5 and OP-17 PENDING, no silent sync/cleanup
Actual: [fill after authorized device execution]
Evidence: redacted DB assertions, Play/account/OS/installed build
Status: PASS / FAIL / NOT RUN
~~~

### 16.10. Tổng hợp không được tạo “80 PASS” giả

Phân các ca theo tầng: Console/eligibility, artifact/signing/version, device/OS, app offline/backend, integrations (Billing/FCM), policy/privacy, operations/metrics. **80 test cases được viết** không phải **80 test executions**; mỗi evidence phải gắn app/account/devices và thời gian. Nếu một ca N/A vì FieldNotes không có Billing, ghi N/A có lý do; nếu chưa có staging user B để test ACL, ghi NOT RUN với owner, không điền PASS theo dự đoán.

## 17. Bài thực hành FieldNotes A–L: từ release nội bộ tới quyết định mở rộng

### 17.1. Fixture chung — chỉ là giả định học tập

Ứng dụng FieldNotes `com.example.fieldnotes` sử dụng Play App Signing: cert ký APK Play giả `FP-PLAY-01`, cert upload giả `FP-UP-01`. Mọi `FP-...` là **nhãn biểu diễn**, không phải SHA-256 thực; khi triển khai cần đọc full trusted fingerprint. Có ứng dụng backend test với accounts A/B:

| Thành phần | Giá trị giả | Ý nghĩa |
| --- | --- | --- |
| `A0` | versionCode `260600` | Bản đã cài qua Play, same package/signing identity. |
| `A1` | versionCode `260601` | Internal candidate. |
| `A2` | versionCode `260602` | Closed candidate. |
| `A3` | versionCode `260603` | Open candidate nếu Console cho phép. |
| `P1` | versionCode `260604` | Production proposal, chưa xuất bản. |
| Upload cert | `FP-UP-01` | Dev/CI dùng ký AAB upload. |
| Play APK signer | `FP-PLAY-01` | Google Play dùng ký APK phân phối trong giả định này. |
| Account A | `A`, workspace `W-1` | Được sửa `R-101`. |
| Account B | `B`, workspace `W-2` | Được sửa `R-202`; **không** đọc `R-101`. |
| Offline data | `D-17` revision 5; `OP-17 PENDING` | Thuộc A/W-1/R-101, chưa server ACK. |
| Backend receipt | `REC-17` | Chỉ sau server commit OP-17. |
| Google Group | `G-CLOSED` | Nhóm được mời closed track, membership phải verify. |
| Participant labels | `T-01` đến `T-40` | Alias giả, không tương ứng email cá nhân. |

**Quy tắc quan trọng:** Các phần A–L là **kịch bản độc lập**; nếu không nêu khác, **reset** A0, D-17 rev5, OP-17 PENDING, backend trạng thái chưa ACK, account/track eligibility về fixtures của **riêng bài đó**. Không cộng `versionCode`, revisions, số người, event hoặc tác động server giữa các phần. Các tỷ lệ chỉ dùng số được cho **trong phần có phép tính**. Điều kiện production eligibility do Google quyết định không được suy từ rubric nội bộ giả.

### 17.2. Phần A — Chọn track từ ba giả thuyết

Trong ba ca độc lập, chọn phương án và giải thích:

~~~text
A1: 8 engineers/QA, need quick install + crash smoke of A1.
A2: 30 invited B2B pilots, need offline/permission/device feedback.
A3: voluntary external user pool, need onboarding/scale feedback,
    product and account are eligible and privacy gates already passed.
~~~

Yêu cầu chọn internal/closed/open phù hợp, so với Internal App Sharing và nêu điều kiện **không** nhảy thẳng production.

### 17.3. Phần B — Quyền tester không tự xuất hiện

Fixture B:

~~~text
T-07 invited as Google account T07-work.
T-07's Play Store is currently signed in as T07-personal.
G-CLOSED membership exists for T07-work, not T07-personal.
T-07 receives the correct closed opt-in link but has not opted in.
Console shows A2 release as available to eligible testers.
~~~

Yêu cầu nêu ba kiểm tra đầu tiên và vì sao gửi lại URL không sửa được sự khác nhau của Google account. Có được yêu cầu tester gửi mật khẩu Google không?

### 17.4. Phần C — Release hiện chưa published

Hai ca **độc lập**:

~~~text
C1: Internal A1 AAB upload accepted but release is still DRAFT.
C2: Closed A2 release has completed required review and is
    actually available; tester account enrolled, device compatible.
~~~

Yêu cầu giải thích mốc nào có thể mời tester cài/kiểm actual version, tại sao upload không đồng nghĩa phân phối, và nơi ghi versionCode/Store state.

### 17.5. Phần D — Update khi offline còn outbox

Fixture D reset riêng:

~~~text
Device has A0 from Play, package com.example.fieldnotes.
A/W-1: D-17 revision 5, OP-17 PENDING; no server receipt.
Network is off.
Device is eligible for A2 closed and has opted in.
Action: update from A0 versionCode 260600 -> A2 260602 via Play.
Then reopen app while still offline.
~~~

Yêu cầu dự kiến trạng thái draft/outbox và UI; nêu test thêm nếu server đã commit OP-17 nhưng ACK bị mất, và vì sao **không gỡ app** để xử lý update nếu chưa backup.

### 17.6. Phần E — Hai tài khoản và callback đến muộn

Fixture E:

~~~text
E0: A logs in and opens R-101.
E1: A starts network request; Android activity goes to background.
E2: A logs out; B logs in and opens R-202.
E3: A's HTTP response arrives after the app upgrade.
E4: old worker for A sees OP-17 PENDING.
~~~

Yêu cầu định nghĩa UI/worker outcome và server ACL; phân biệt Play tester eligibility với quyền account ở backend.

### 17.7. Phần F — Track có versionCode cao hơn

Fixture F:

~~~text
T-12 already installed A3 versionCode 260603 via an eligible test path.
The team wants T-12 to validate closed candidate A2 versionCode 260602
on the same package/device, without wiping D-17.
~~~

Yêu cầu đánh giá vì sao không nên giả Play có thể “downgrade” từ 260603 về 260602 chỉ nhờ link closed, đề xuất cách dùng thiết bị/baseline độc lập hoặc build phù hợp để kiểm và lý do không clear app storage.

### 17.8. Phần G — Funnel và denominators

Một cohort đóng độc lập:

~~~text
Invited: 40
Eligible Google accounts verified: 32
Opted in: 26
Installed/updated devices observed: 21
Active testers: 18
Active testers with usable feedback: 14
~~~

Tính eligible/invited, opted-in/eligible, installed/opted-in, active/installed, feedback/active. Phân biệt kết quả với requirement production access của Play.

### 17.9. Phần H — Crash-free sessions

Một kịch bản telemetry độc lập có **600 sessions**, trong đó **2 sessions khác nhau** ghi crash, 598 sessions còn lại không crash. Tính crash-free session rate với hai chữ số thập phân. Nếu hai sessions có crash thuộc **cùng một user**, có thể tính crash-free **user rate** không khi chưa biết số users? Trả lời có lý do và nêu cần segment theo Android API.

### 17.10. Phần I — Percentile startup gần outlier

Cho 20 mẫu startup **đã sắp xếp**:

~~~text
100, 110, 120, 130, 140, 150, 160, 170, 180, 190,
200, 210, 220, 230, 240, 250, 260, 270, 280, 1200
~~~

Dùng nearest-rank method, tính P95 và P99. Hỏi vì sao P95 với 20 samples chưa chứng minh startup đủ tốt ở production, và vì sao nên dùng P99/outlier evidence.

### 17.11. Phần J — Billing test user và App Links

Hai kịch bản **độc lập**:

~~~text
J1: Closed tester T-15 is opted in but not confirmed as
    an authorized license tester/test purchase account.
    A purchase UI is displayed.
J2: Play distributed APK signer FP-PLAY-01 but team configured
    OAuth/app link provider only with upload cert FP-UP-01.
~~~

Yêu cầu nêu các kiểm tra trước J1 để không tính tiền thật và cách phát hiện/sửa certificate mapping J2, không chia sẻ private upload key hoặc backend API credentials.

### 17.12. Phần K — Quyết định mở rộng chưa đủ coverage

**Đây là rubric nội bộ giả, không phải Google Play quota/requirement.** Closed pilot của FieldNotes:

~~~text
Internal pilot gate: at least 16 active testers AND
  at least one successful in-place upgrade on a minSdk-class device.
Actual: 18 active testers.
Upgrade on minSdk-class device: NOT RUN.
P0 count reported so far: 0, but no device evidence for that cohort.
~~~

Yêu cầu xác định gate pass hay fail/incomplete; có được đánh GO production không? Đề xuất hành động tối thiểu và vì sao “18 ≥ 16” chưa đủ.

### 17.13. Phần L — Production staged rollout phát hiện lỗi

Kịch bản giả độc lập:

~~~text
Production P1 versionCode 260604 approved for staged rollout.
Target rollout fraction: 10% of eligible population.
During monitoring, 72 distinct updated active users have evidence.
4 distinct users report crash preventing draft save.
No offline data-loss evidence yet; root cause unknown.
~~~

Tính tỷ lệ người dùng **bị ảnh hưởng trong 72 người được quan sát** (không phải Android Vitals official metric) và quyết định halt/mitigate/forward-fix. Có được suy chính xác 10% người đã cài P1 từ target fraction không? Có tự rollback người đã cài không? Đưa ra nội dung incident/GO-NO-GO report.

## 18. Đáp án tự đối chiếu A–L và rubric đánh giá

### 18.1. Đáp án A — Chọn track theo quy mô/rủi ro

**A1:** Internal testing cho nhóm QA nhỏ; IAS có thể dùng kiểm gói nhanh nhưng không thay evidence của Play internal release hay qualifying closed testing. **A2:** Closed testing để mời đúng pilot B2B và có test owner/consent. **A3:** Open testing sau khi app/account đủ điều kiện và privacy/back-end support đã đạt. Cả ba vẫn cần App Bundle chính xác, policy compliance và release/evidence gates; không tự chuyển production chỉ vì tester đã cài được.

### 18.2. Đáp án B — Google account và enrollment

T-07 được mời bằng `T07-work` nhưng Play đang dùng `T07-personal` nên không đủ tư cách theo fixture; cần **(1)** xác minh đúng Google account của Play, **(2)** xác minh G-CLOSED membership bằng account đó, **(3)** thực hiện opt-in qua đúng link. Console đã available, nên không cần upload lại A2 chỉ vì lỗi account. **Không yêu cầu password/OTP**; chỉ hướng dẫn người dùng kiểm account trên thiết bị.

### 18.3. Đáp án C — Upload chưa là publish

**C1:** `DRAFT` chưa phải release available nên chưa thể dùng nó để kiểm installed version từ Play; cần hoàn thiện review/publishing workflow. **C2:** Release đã available, tester enrolled, device compatible, có thể kiểm cài/upgrade và ghi actual `versionCode 260602`. Log release record phải có app/package, track, console publishing state, actual installed version, OS và evidence. Không suy đã cài chỉ vì eligible.

### 18.4. Đáp án D — In-place update offline

Sau A0 `260600` → A2 `260602` cùng package/Play signing identity, kỳ vọng **D-17 revision 5** và **OP-17 PENDING** được giữ qua migration; UI hiển thị **“Đã lưu trên thiết bị, chờ đồng bộ”** khi mạng chưa có. Nếu server đã commit mà ACK mất trong một ca riêng, retry/reconcile **same OP-17** và chỉ ACK sau verified `REC-17`, không tạo OP-18. Gỡ ứng dụng có thể làm mất draft/file chưa sync; test luôn trên installed baseline thật.

### 18.5. Đáp án E — Không cross-account leak

Response A tại E3 phải bị bỏ hoặc route vào owner-specific store an toàn **nếu còn được phép**; **không** hiển thị `R-101` trong B UI. Worker `OP-17` của A không dùng B token; giữ pending/AUTH_REQUIRED hoặc purge A data theo retention policy được phê duyệt. Backend độc lập từ chối B token truy cập R-101; quyền tham gia Play closed track không là ACL backend.

### 18.6. Đáp án F — Không tự downgrade

T-12 đã cài A3 `260603`; link closed tới A2 `260602` không tự biến app thành version thấp hơn, còn phụ thuộc track eligibility/rules. Dùng **test device/account khác với baseline A0** để thử A0→A2, hoặc phát một build phù hợp/versioned candidate sau khi lên kế hoạch đúng và không phá production ordering. Không wipe `D-17` để ép phiên bản khi chưa có backup; việc cài package khác không chứng minh update path.

### 18.7. Đáp án G — Tính funnel

| Tỷ lệ | Tính | Kết quả |
| --- | --- | --- |
| Eligible/invited | 32 / 40 × 100 | **80%** |
| Opted-in/eligible | 26 / 32 × 100 | **81,25%** |
| Installed/opted-in | 21 / 26 × 100 | **≈ 80,77%** |
| Active/installed | 18 / 21 × 100 | **≈ 85,71%** |
| Feedback/active | 14 / 18 × 100 | **≈ 77,78%** |

Những con số là funnel học tập; Google có thể có định nghĩa **active/qualified participation và minimum duration riêng** cho account thuộc diện yêu cầu. Không dùng 18 active giả để claim production eligibility từ Console.

### 18.8. Đáp án H — Crash-free sessions

\(598/600 \times 100 = 99{,}666\ldots\%\), làm tròn **99,67% crash-free sessions**. Không thể tính crash-free **users** chỉ từ 600 sessions và 2 crashed sessions nếu chưa biết tổng distinct users và mapping crash/user; cùng một user có thể mở nhiều sessions. Cần phân tầng theo OS/API, device/OEM và versionCode để nhận ra lỗi tập trung vào cohort nhỏ.

### 18.9. Đáp án I — P95 và P99

Với nearest-rank và \(\lceil 0{,}95\times20\rceil=19\), **P95 = 280 ms** (giá trị thứ 19). \(\lceil0{,}99\times20\rceil=20\), **P99 = 1.200 ms** (giá trị thứ 20). Mẫu nhỏ, điều kiện thiết bị chưa rõ và một outlier lớn; P95 có thể chưa phản ánh rủi ro tail latency. Báo phương pháp percentile, thêm mẫu và phân nhóm OS/device trước khi quyết định rộng.

### 18.10. Đáp án J — Sandbox purchase và fingerprint

**J1:** Chưa có chứng cứ T-15 được cấu hình license/test purchase phù hợp, phải kiểm Play Billing settings, Google account, product/base plan, test UI/payment conditions và server verification **trước** khi chạm giao dịch có thể tính tiền; không tự gắn “sandbox” từ closed track. **J2:** Cần đăng ký/đối chiếu **Play device signer `FP-PLAY-01`** theo yêu cầu OAuth/App Links provider, không chỉ upload cert `FP-UP-01`. Không chia sẻ private key; public fingerprints đủ cho cấu hình trusted allowlists khi provider yêu cầu.

### 18.11. Đáp án K — Gate dùng toán tử AND

`18 ≥ 16` đạt điều kiện **số active testers** nội bộ, nhưng **minSdk-class in-place upgrade NOT RUN**. Vì gate là **AND**, tổng gate **chưa đạt**, không tuyên bố GO production. Việc cần làm: thiết bị Android API thấp còn được hỗ trợ, baseline A0 với D-17/OP-17, cập nhật từ Play qua A2, chạy recovery/migration/sync và lưu actual evidence; đồng thời kiểm qualification/policy thực của Play nếu áp dụng.

### 18.12. Đáp án L — Rollout crash

Tỷ lệ bị ảnh hưởng trong mẫu **72 distinct updated active users được quan sát** là \(4/72\times100\approx5{,}56\%\), tức **5,56%**. Đây **không phải** crash-free sessions hay Android Vitals chính thức; là tỷ lệ người có báo lỗi trong mẫu quan sát. Lỗi chặn lưu draft có thể là P1 hoặc P0 nếu gây mất dữ liệu; phải **halt expansion theo quyền Console, triage urgent, bảo vệ nháp, dùng flag/hotfix khi phù hợp**, thu logs scrubbed và test fix trên cohort tương tự. Target rollout **10% không chứng minh chính xác 10% đã cài** và halt không tự rollback cho 72 user đã update; cần forward-fix/support.

### 18.13. Rubric tối thiểu

| Tiêu chí | Mức đạt |
| --- | --- |
| Track reasoning | Internal/closed/open/production/IAS được phân biệt đúng. |
| Tester eligibility | Có email/Google account/group/opt-in/install stages rõ. |
| Artifact | Đúng package, versionCode, AAB, upload vs app signing identity. |
| Correctness | Update offline bảo toàn D-17/OP-17, không duplicate ACK. |
| Security | Backend ACL riêng, token/PII không log, test accounts cách ly. |
| Integrations | Billing license tester, FCM, OAuth/App Link fingerprint theo scope. |
| Quantitative | Đúng denominator, P95/99 và gate logic. |
| Release decision | Actual/NOT RUN phân biệt, no broad GO với P0/critical coverage gap. |

Một thiết kế nhiều tracks nhưng không chứng minh bảo toàn dữ liệu/không lộ giữa accounts **chưa đạt**; một funnel số đẹp nhưng không cài AAB từ Play thật cũng chưa đạt.

## 19. Runbook xử lý các lỗi phổ biến khi chạy Google Play testing tracks

### 19.1. Runbook A — Tester không thấy ứng dụng

~~~text
1. Identify correct app/package and intended track.
2. Confirm release was actually published and is available.
3. Check tester's active Google Play account, not just email alias.
4. Verify email-list or Google Group eligibility and current membership.
5. Confirm opt-in action was completed for this track.
6. Check region/device/minSdk/manifest/feature compatibility.
7. Inspect whether another active track/enrollment affects eligibility.
8. Ask for sanitized Store state and installed version evidence.
9. Record reproduction/remaining unknown, not account password/OTP.
~~~

Chưa xác minh các bước trên thì **không** đổi signing key, xóa app, đưa người thử vào production hoặc gửi đường sideload không kiểm. Nếu Console ở `DRAFT/IN_REVIEW`, giải quyết publishing workflow trước.

### 19.2. Runbook B — Có bản mới nhưng máy giữ version cũ

~~~text
1. Record current installed package/versionCode and install origin.
2. Inspect release versionCode, track, device eligibility and publish state.
3. Check tester account opt-in and other active track enrollments.
4. Confirm artifact signature corresponds to intended Play app signer.
5. Check Play propagation/processing without promising an exact ETA.
6. Distinguish same-code update from a candidate with lower versionCode.
7. If update incompatible, preserve local data and investigate signer.
8. Re-run actual Play in-place update with isolated baseline device.
~~~

Nếu tester cài APK ngoài Play với signer khác, báo identity mismatch thay vì tăng `versionName`. Nếu máy còn `D-17` chưa sync, không uninstall như bước mặc định.

### 19.3. Runbook C — Bản test cài được nhưng crash trên Android phiên bản thấp

~~~text
1. Freeze broader track promotion for affected API cohort.
2. Capture build hash/versionCode, OS API/OEM and crash signature.
3. Compare merged manifest, targetSdk, runtime permissions and R8.
4. Reproduce with release-like artifact installed via Play where possible.
5. Confirm whether fresh install and A0 -> A1 upgrade differ.
6. Audit DB migrations and restored state if crash occurs at startup.
7. Fix and upload higher authorized versionCode, test affected cohort.
8. Do not redefine minSdk support silently without product decision.
~~~

Nếu crash xảy ra sau đổi target API, test OS behavior và permissions theo version; không tắt bảo mật/thu hồi privacy notices để làm test xanh.

### 19.4. Runbook D — Mất nháp hoặc outbox sau update

~~~text
1. Stop expansion immediately; classify potential P0 data loss.
2. Preserve sanitized evidence and avoid destructive reinstall/reset.
3. Identify A0 DB schema/file state and exact A1 migration path.
4. Inspect transaction/foreign key/encryption/account partitions.
5. Compare D-17 revision and OP-17 owner/state before/after.
6. Check cleanup jobs, cache eviction, URI lifetime and key invalidation.
7. Verify backend ledger whether OP-17 may already have committed.
8. Create reversible forward-fix/migration and regression tests.
9. Notify affected cohort and support team according to policy.
~~~

Một thao tác “clear app data để test lại” có thể xóa chứng cứ và dữ liệu không thể phục hồi; chỉ được làm trên thiết bị test có fixture/recovery được duyệt.

### 19.5. Runbook E — Báo “Synced” nhưng server chưa xác nhận

Kiểm local transaction và server receipt logic. Nếu upload progress đạt 100% nhưng backend chưa finalize, UI phải còn `PENDING_SYNC/SYNCING`. Khi timeout sau server commit, retry same `OP-17` và query receipt nếu API hỗ trợ, đừng tạo operation mới. Test idempotency ledger và account ACL ở staging backend, không chỉ mock HTTP client.

### 19.6. Runbook F — Billing tester bị thu phí

Nếu xảy ra giao dịch không mong đợi, dừng luồng thử, bảo toàn bằng chứng giao dịch theo privacy, kiểm Google account dùng trong Play Store, license tester/test purchase config, product/offers, purchase type và server entitlement. Dùng quy trình hỗ trợ/refund/provider được phép; **không yêu cầu người thử gửi thông tin thẻ ngân hàng/OTP**. Sửa tài liệu tham gia test trước mở rộng cohort.

### 19.7. Runbook G — App Links/OAuth đột ngột lỗi trong closed track

Ghi Play-distributed APK signing fingerprint, package, SHA registration trong provider, redirect/assetlinks configuration và app build. Nếu chỉ đăng upload cert `FP-UP-01` nhưng device signed `FP-PLAY-01`, cập nhật đúng public fingerprint theo provider instructions và test trên thiết bị. Không export private Play app signer hoặc thay key để “sửa OAuth”.

### 19.8. Runbook H — Nhiều crashes sau mở production staged rollout

~~~text
1. Determine severity and affected versions/API/device cohorts.
2. Halt further rollout if authorized and warranted.
3. Notify on-call mobile/backend/security/product owners.
4. Check if data loss/privacy/auth risk exists; freeze harmful feature.
5. Preserve scrubbed diagnostics and installed-base exposure counts.
6. Build forward-fix with increased versionCode and regression suite.
7. Test affected production-like cohort before distributing fix.
8. Remember halt != rollback of versions already installed.
9. Track residual affected users, communications and incident closure.
~~~

Không áp một feature flag destructive lên mọi app để chữa crash; nếu backend tạm từ chối write, UI cần giữ nháp bền và báo pending.

### 19.9. Runbook I — Console nói chưa đủ điều kiện production access

Đọc điều kiện **account/app-specific** trong Play Console, kiểm loại tài khoản, ngày tạo, closed-testing participation/engagement, tester eligibility và yêu cầu khai báo/chính sách. Không cố tăng số email giả, mượn account, chuyển sang IAS/open để giả closed testing hoặc khai báo hoàn thành khi chưa đủ. Nếu có đường appeal/support, sử dụng quy trình chính thức; ghi blocking condition và owner.

### 19.10. Runbook J — Tester gửi phản hồi kèm dữ liệu nhạy cảm

Ngừng chia sẻ file/log ngoài kênh kiểm soát; phân loại PII/token/location/photo, hạn chế quyền truy cập, redaction và retention theo policy. Khi có lộ token, revoke/rotate phù hợp; điều tra vì sao crash SDK/network logs đã ghi dữ liệu. Cung cấp hướng dẫn mới cho người thử, test lại suppression trên success/error/retry paths.

### 19.11. Runbook K — Vừa đổi track vừa đổi backend config

Tách nguyên nhân: artifact hash, app config runtime, feature flags, Play track assignment và backend deployment timestamp. Nếu có thể, giữ một cohort A/B **cùng artifact khác config có kiểm soát** hoặc riêng version code có nhãn; không dùng rollout track làm bằng chứng tính năng network đã được kiểm qua backend production. Ghi confounders và cập nhật QA evidence.

### 19.12. Runbook L — Khóa upload hoặc chứng chỉ sai

Xác minh Play App Signing enrollment, actual AAB upload certificate vs expected upload key và Play Console error. Không tự xoay app signing key khi thiếu upload key; nếu lost/compromised key, dùng authorized provider reset flow. Với APK direct/MDM khác signer, đánh giá update path riêng. Private key/password không được copy vào ticket hay chuyển cho tester để debug.

### 19.13. Mẫu incident report dùng lại

~~~text
Incident ID:
Observed at (UTC), reported by:
App/package, exact track and release state:
Expected/observed versionCode and source install channel:
Affected device/OS/API and account cohort:
Synthetic fixture or authorized user scope:
Expected business behavior:
Actual behavior and severity:
Scrubbed logs, event IDs and evidence:
User data / privacy / billing impact:
Containment taken (track halt, backend gate, notice):
Forward-fix/version and device validation:
Root cause, owner and follow-up:
Status: OPEN / MITIGATED / CLOSED
~~~

### 19.14. Dấu hiệu cần dừng thay vì thử liên tục

Khi có nghi vấn mất dữ liệu, cross-account leak, giao dịch thật không mong đợi, unauthorized upload, certificate mismatch, hoặc root cause chưa rõ, **không** tăng track exposure để “lấy thêm log”. Giới hạn phạm vi, lưu bằng chứng an toàn, điều tra trong môi trường thử kiểm soát và chỉ mở lại sau retest/gate.

## 20. Checklist thực thi từ bản nội bộ đến sản phẩm chính thức

### 20.1. Checklist trước khi tạo release

- [ ] Tài khoản Play Console/app có owner, quyền cấp release, reviewer và publishing owner.
- [ ] Package/applicationId trùng bản định cập nhật; tránh nhầm staging suffix.
- [ ] Play App Signing enrollment, upload cert và app signing cert được ghi đúng vai trò.
- [ ] AAB được tạo từ reviewed commit, CI protected signing; không lộ JKS/password.
- [ ] `versionCode` có thứ tự/hợp lệ với các builds đang tồn tại trong app.
- [ ] Manifest/target SDK/minSdk, uses-feature, ABI/split compatibility và permissions đã kiểm.
- [ ] Build có R8/obfuscation tương đương bản sẽ phân phối; mapping file được lưu đúng version.
- [ ] Unit/instrumentation/API contract tests và release smoke baseline có evidence.
- [ ] App policy declarations (Data safety, privacy, target API, content/billing) phù hợp Console.
- [ ] Test tenant/accounts/feature config có bảo mật và không chứa secret production.
- [ ] Có owner ghi artifact hash và signing fingerprint của đúng kênh.

### 20.2. Checklist internal testing

- [ ] Chọn internal track của **đúng app**.
- [ ] Release notes, artifact/track status/review/publish state được kiểm.
- [ ] Danh sách tester/email/group theo policy và chính xác Google account.
- [ ] Tester opt-in theo link Console, không gửi private production secrets.
- [ ] Có ít nhất một actual Play install và một in-place update từ baseline nếu cần.
- [ ] Kiểm package/versionCode trên thiết bị, không chỉ Console upload success.
- [ ] Smoke launch/login/permission/notification/back navigation/accessibility thực hiện.
- [ ] Offline D-17/OP-17 bảo toàn, không false sync ACK hoặc mất tệp đính kèm.
- [ ] Crash/ANR/diagnostics được scrub, có người theo dõi.
- [ ] Không tự coi internal pass là chứng minh mọi OEM/OS production.

### 20.3. Checklist closed testing

- [ ] Đặt cohort theo rủi ro (OS/API/OEM, network, account, workflow).
- [ ] Tester list/Google Groups đủ quyền thực, đồng ý tham gia và có exit process.
- [ ] Test invite/opt-in, installed version và eligibility riêng biệt.
- [ ] Kiểm account có thuộc diện qualifying closed test trước production không.
- [ ] Theo dõi đủ chính sách/các tiêu chí active/time theo **Console hiện hành** nếu áp dụng.
- [ ] Có release version/track mapping và biết cách xử lý multi-track precedence.
- [ ] Tập baseline A0 có dữ liệu thật **giả lập** để test A0→A2; không chỉ fresh install.
- [ ] Denied/revoked permissions, OEM background constraints, low memory có coverage.
- [ ] Backend test tenant và per-object ACL được kiểm với A/B fixtures.
- [ ] Có feedback channels, issue owners, severity triage và retention.
- [ ] Không tính email mời là người thực sự đã opt-in/active.

### 20.4. Checklist open testing

- [ ] App/account eligible và privacy/policy/store listing sẵn sàng.
- [ ] Open release được review/publish theo Console, không nhầm upload draft.
- [ ] Hướng dẫn người dùng đây là test, có cách opt-out và hỗ trợ.
- [ ] Abuse controls/rate limits/storage quota/notification routing đã test.
- [ ] Từng nhánh account/billing/B2B data access không lộ bí mật.
- [ ] Crash/ANR/slow launch/sync metrics có denominators và OS cohorts.
- [ ] Team đủ capacity triage feedback lớn; không public PII/tokens.
- [ ] Có stop conditions và thông báo khi lỗi nghiêm trọng.
- [ ] Không coi open test download counts là proxy duy nhất cho readiness.

### 20.5. Checklist Billing, push, deep links

- [ ] Nếu có Billing: license/test purchase account được xác minh riêng với track eligibility.
- [ ] Product/subscription offer/test transaction verified, no accidental real charge.
- [ ] Backend verifies purchases and grants entitlements theo account.
- [ ] Nếu không có Billing, ca tương ứng được ghi N/A có lý do.
- [ ] FCM/APNs keys/provider credentials không được đóng vào Android client.
- [ ] Runtime notification permission/channels và fallback inbox đúng OS/target.
- [ ] App Links/OAuth/API integration đăng ký actual Play app signing public fingerprints.
- [ ] Deep links mở đúng route, recheck login/backend report ACL.
- [ ] Test cancel/pending/revoked purchases và account switching nếu feature có áp dụng.

### 20.6. Checklist release gate và production

- [ ] GP01–GP80 có scope/status; chưa chạy = NOT RUN, không chép Expected sang Actual.
- [ ] Các lỗi P0/P1 gây mất dữ liệu, cross-account leak, double charge hoặc broken upgrade đã xử lý.
- [ ] Device matrix có minSdk-class cohort và các OEM/API high-risk thực.
- [ ] Backend source of truth và idempotent OP-17 receipt được kiểm trên staging/authorized test server.
- [ ] App cùng package có verified update path và dữ liệu offline preserved.
- [ ] Report ghi artifact SHA-256, versionCode, track, enrollment, Android API/OS và risk owner.
- [ ] Policies/production access từ Play Console đủ điều kiện; QA không tự thay policy approval.
- [ ] GO/NO-GO có release owner, reviewer, backend/SRE và support path.
- [ ] Production staged rollout/monitoring phù hợp, có alert/stop và forward-fix.
- [ ] Không khẳng định halt rollout tự gỡ bản đã cài.
- [ ] Release notes/store listing/support/privacy changes được chuẩn bị.
- [ ] Data deletion/retention và offboarding testers được xử lý theo cam kết.

### 20.7. Checklist sau khi xuất bản bản thử

- [ ] Ghi thời điểm publish thật, không dùng thời điểm upload.
- [ ] Verify tester từ từng cohort nhận đúng versionCode, đủ conditions.
- [ ] Theo dõi lỗi cài/compatibility và support tickets theo account/OS.
- [ ] Theo dõi startup/performance/ANR/crash với sample sizes, tránh overclaim.
- [ ] Đối chiếu thông báo Play review/policy; không bỏ qua rejection/production access.
- [ ] Khi hotfix, dùng versionCode hợp lệ và thử actual installed baselines.
- [ ] Khi đóng test, hướng dẫn opt-out và xử lý dữ liệu local/backend theo policy.

### 20.8. Biểu mẫu kiểm chứng một release

~~~text
ID: FIELDNOTES-PLAY-TRACK-RELEASE
App/package and distribution account:
Artifact SHA-256 + upload signing public fingerprint:
Play app signing certificate public fingerprint:
Track: internal / closed / open / production
VersionCode, versionName and uploaded AAB build provenance:
Review/submission/publishing state at UTC:
Tester eligibility method and eligible/opted-in/installed counts:
Region/device/API/OEM matrix and baseline install sources:
Offline draft/outbox and permission/account security test evidence:
Billing/FCM/OAuth integrations with N/A rationale if absent:
Android Vitals/feedback cohort metrics with denominators:
Policy warnings/requirements checked on Console at date:
P0/P1/P2 issues and owners:
Decision GO / LIMITED GO / NO-GO:
Rollout/halt/forward-fix plan:
Actual observations, NOT RUN cases, evidence links (scrubbed):
Approver and next review:
~~~

### 20.9. Những điều **không** được làm để “đạt check”

Không mua tester giả/khai sai duration; không phát production credentials cho nhóm thử; không thay signer/package để né lỗi cài trên máy; không giảm `targetSdk` trái policy; không gỡ app trước khi cứu nháp; không hardcode entitlement success; không disable backend ACL cho beta; không công bố crash rate từ mẫu không đại diện là thống kê toàn sản phẩm.

### 20.10. Hỏi lại release owner trước khi ấn Publish

“Release nào đang publish, trên track nào, app/package nào? Ai được phép thấy? Tester đã **opt-in và cài bản thật** chưa? Nếu A0 cập nhật A2 khi offline, `D-17/OP-17` còn không? Nếu Google account đúng nhưng backend user sai, app bảo vệ được A/B không? Play App Signing signer của binary có đúng với OAuth/App Links không? Billing test có nguy cơ thanh toán thật không? Metrics nào đang thiếu evidence? Nếu lỗi tới production users, có cách hạn chế tác động và forward-fix không?” Khi chưa trả lời được, chưa nên GO chỉ vì deadline.

## 21. Tài liệu tham khảo, cây quyết định và kết luận

### 21.1. Google Play: testing tracks và production access

- [Google Play Console Help — Set up an open, closed, or internal test](https://support.google.com/googleplay/android-developer/answer/9845334): phân biệt tester access, email/Groups, opt-in và track-specific setup.
- [Google Play Console Help — Testing requirements for newly created personal developer accounts](https://support.google.com/googleplay/android-developer/answer/14151465): kiểm điều kiện account-specific, quyền xin production, số người và thời gian theo chính sách hiện hành.
- [Google Play Console Help — Use Play App Signing](https://support.google.com/googleplay/android-developer/answer/9842756): upload key, app signing key, fingerprint và các quy trình tương ứng.
- [Google Play Console Help Center](https://support.google.com/googleplay/android-developer/): điểm bắt đầu tra cứu Console screens, app review, release publishing, tester permissions và policy warnings đang áp dụng.

**Lưu ý thời điểm:** Không truy cập trực tiếp Play Console hoặc xác minh policy mới nhất trong bước viết bài. Vì vậy **không dùng một số lượng tester/số ngày cố định như quy tắc cho mọi tài khoản**. Khi triển khai, người phụ trách đăng nhập Console app thật, kiểm trạng thái eligibility và lưu ngày/nguồn chính sách đã đối chiếu.

### 21.2. Android release, ký, tương thích

- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): upload signing, Play App Signing và key custody.
- [Android Developers — Android App Bundles](https://developer.android.com/guide/app-bundle): AAB và cơ chế APKs do Play phân phối.
- [Android Developers — Android Gradle Plugin](https://developer.android.com/build): build variants, Gradle build process, signing configs và versioning.
- [Android Developers — App Quality](https://developer.android.com/quality): chất lượng ứng dụng, device/OS expectations và UX.
- [Android Developers — Android versions](https://developer.android.com/about/versions): behavior changes theo Android API/OS, target API effects.
- [Android Developers — App Links](https://developer.android.com/training/app-links): domain verification, intents và quan hệ application signing certificate.
- [Android Developers — Permissions](https://developer.android.com/guide/topics/permissions/overview): permission runtime, privacy và fallback.

### 21.3. Billing, background, storage và bảo mật

- [Google Play Billing — Test purchases](https://developer.android.com/google/play/billing/test): license testers, test purchases và các trạng thái giao dịch.
- [Google Play Integrity API](https://developer.android.com/google/play/integrity/overview): đánh giá integrity signal, không thay backend ACL.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): durable background scheduling và OS constraints.
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): cập nhật schema và preservation data khi app update.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): crash/ANR và quality metrics theo mẫu người dùng.
- [Google Play Data safety](https://support.google.com/googleplay/android-developer/answer/10787469): khai báo thu thập/chia sẻ dữ liệu theo luồng thực.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security properties như storage/network/auth/privacy.

Đối chiếu **API docs phiên bản cụ thể** khi build Android, SDK Billing/WorkManager, testing UI hoặc signing. Trang tham khảo giúp định hướng nhưng không thay account-specific policy/review warnings.

### 21.4. 14 hiểu nhầm thường gặp

~~~text
"An internal testing release is a Gradle debug build."         -> FALSE
"Internal App Sharing counts as closed-track participation."  -> FALSE
"An invited email proves the user opted in."                  -> FALSE
"Any open-test link makes a private backend safe."            -> FALSE
"AAB uploaded means testers already receive the build."      -> FALSE
"Changing versionName always causes an app update."           -> FALSE
"Closed track automatically means staging API endpoint."     -> FALSE
"The upload certificate always equals Play APK certificate." -> FALSE
"A Play tester can automatically read every backend report." -> FALSE
"Uninstall/reinstall is the default fix for update failures." -> FALSE
"Test track access guarantees sandbox Billing purchases."    -> FALSE
"Android pre-launch automation covers every account flow."   -> FALSE
"A low total crash rate proves every OEM/API cohort is safe." -> FALSE
"Halting a production rollout removes already installed APKs." -> FALSE
~~~

Mỗi câu sai do **lẫn các tầng**: build variant, store eligibility, bản đang cài, backend authorization, chính sách, hay đo lường. Phải dùng evidence đúng tầng để phân xử.

### 21.5. Cây quyết định chọn kênh

~~~text
What decision do you need evidence for?
  |
  +-- Quick reviewed release-install smoke for trusted QA?
  |      -> Internal testing; device and data smoke.
  |
  +-- Workflow/OS feedback from known invited participants?
  |      -> Closed testing with verified tester lists/groups.
  |      -> Check production access requirements if applicable.
  |
  +-- Broader voluntary beta participation?
  |      -> Open testing only if app/policy/privacy gate ready.
  |
  +-- Need a quick artifact link, not a Play track cohort?
  |      -> Evaluate Internal App Sharing, NOT equivalent to tracks.
  |
  +-- Release to actual customers?
         -> Production, possibly staged; sign-off, monitoring and halt.

At every branch:
  correct app/package + versionCode + Play signing identity
  -> release actually published/available
  -> eligible Google account opted in
  -> observed install/update on supported device
  -> privacy, backend auth and offline migration verified
  -> actual evidence and release decision
~~~

### 21.6. Phân biệt cách quản lý của Play và của nhóm phát triển

| Hạng mục | Google Play/Console quyết định theo policy | Nhóm phải tự thiết kế và kiểm |
| --- | --- | --- |
| Account/app eligibility | Quyền mở track/production, review/publishing state | Quy trình owner/role và lưu evidence. |
| Tester eligibility | Cơ chế danh sách/Group/opt-in và phân phối | Mời đúng người, consent, backend test accounts. |
| Artifact distribution | AAB processing, device APK generation, availability | Source/CI quality, upload identity, migrations. |
| Update selection | Store/device eligibility, version/signature restrictions | Baseline installed tests, no data loss, fallback. |
| Quality dashboards | Play metrics và reporting theo khả năng hiện hành | Cohort analysis, severity, release gates, support. |
| Production rollout | Cơ chế publish/halt theo Console | Forward-fix, feature safety, user communication. |

Nhóm **không kiểm soát hết** thời gian Store review/propagation; Google Play **không bảo đảm** mọi nghiệp vụ backend/nháp offline của FieldNotes đều đúng. Trách nhiệm phải phân tách.

### 21.7. Giới hạn bằng chứng của bài viết

1. Tài liệu được **soạn về mặt nội dung**; không login Play Console, không upload artifact, không thực thi Gradle, không cài APK/AAB trên máy, không chạy Billing hay backend.
2. Code `build.gradle.kts`, lệnh Gradle, mermaid và các tình huống đều là **minh họa**, phải điều chỉnh theo toolchain/Play/Android version thật.
3. Nhóm `GP01–GP80` là **80 ca planned**, không phải 80 kết quả PASS.
4. Bài thực hành A–L là các **ca độc lập**; percentages, device counts, deadlines, account IDs, package và fingerprint labels đều giả.
5. `CLOSED TESTING` và `PRODUCTION ACCESS` là trạng thái/chính sách của app/account; không suy từ checklist bài viết. Người thực hiện kiểm Console và lưu **đúng ngày đối chiếu**.
6. STEP 6 NEW học thuật và nội dung được thực hiện độc lập sau STEP 4; kết quả kỹ thuật ghi và đọc file không chứng minh học thuật đã QA hoặc ứng dụng được publish.

### 21.8. Kết luận

**Thiết lập các kênh kiểm thử phù hợp trong Google Play** là việc thiết kế **luồng bằng chứng và quyền tiếp cận bản cài**, không đơn giản là upload một AAB và gửi đường dẫn. **Internal testing** phục vụ vòng smoke nhanh cho nhóm tin cậy; **closed testing** phục vụ các tester được mời có mục tiêu và có thể liên quan điều kiện production access tùy tài khoản; **open testing** mở rộng phản hồi khi sản phẩm/chính sách cho phép; **production** yêu cầu release gate, quan sát và kế hoạch xử lý khi bản lỗi đã được cài. Internal App Sharing là một công cụ chia sẻ artifact khác, không thay thế kết quả của các tracks.

Ở mỗi kênh phải phân biệt **AAB upload đúng**, **release actually published**, **tester eligible + opt-in**, **Play-installed version thực tế** và **nghiệp vụ hoạt động sau in-place update**. App có thể cài được mà vẫn mất nháp ngoại tuyến, dùng sai credentials, gửi trùng operation, mất quyền vị trí, không nhận push hoặc cấp entitlement sai. Đó là lý do cần matrix OS/device/account/backend và evidence theo scenario, không chỉ đếm số người thử.

Ma trận **GP01–GP80**, FieldNotes A–L, bảng metrics và runbooks cung cấp phương pháp ghi nhận `Expected → Actual → Evidence → Severity → GO/NO-GO`. Khi chưa có bằng chứng từ Console, thiết bị và backend, **ghi NOT RUN** thay vì đoán PASS. Thành công của một track không phải ở việc “có link beta”, mà ở chỗ **đúng người nhận đúng bản, đúng dữ liệu còn nguyên, lỗi được phát hiện có trách nhiệm và chỉ mở rộng khi rủi ro đã được kiểm chứng**.
