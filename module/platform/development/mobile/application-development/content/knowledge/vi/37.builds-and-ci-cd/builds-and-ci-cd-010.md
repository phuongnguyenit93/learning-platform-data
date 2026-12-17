# Tự động phân phối bản nội bộ theo phạm vi đã chọn

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **biên dịch**, **ký**, **tải artifact lên**, **gán bản build cho nhóm**, **mời tester**, **thiết bị cài được** và **tính năng/dữ liệu mà tester được truy cập**.
2. Chuyển một yêu cầu "phát bản nội bộ cho nhóm đã chọn" thành **distribution contract** gồm môi trường, app identity, phiên bản, nền tảng, kênh, allowlist đối tượng nhận, người duyệt và bằng chứng.
3. Chọn đúng giữa **Google Play internal testing track**, **Play Internal App Sharing**, **Firebase App Distribution Android**, và hình thức cài qua MDM/enterprise phù hợp.
4. Chọn đúng giữa **TestFlight internal**, **TestFlight external**, **Ad Hoc**, **Firebase App Distribution iOS** và giải pháp phân phối thiết bị doanh nghiệp được Apple cho phép.
5. Giải thích rằng **TestFlight internal testers phải là App Store Connect users có quyền phù hợp**, còn "người trong công ty" nhưng không có quyền App Store Connect có thể thuộc TestFlight external group.
6. Thiết kế **Android Gradle flavor/build type/app ID/signing** và **iOS scheme/xcconfig/bundle ID/provisioning/entitlements** phù hợp môi trường và kênh.
7. Dựng pipeline CI/CD có trigger an toàn, test gates, production secrets isolation, artifact digest, allowlisted tester groups, approval và audit.
8. Tự động hóa phát hành Android qua Firebase App Distribution/Play testing và iOS qua App Store Connect/TestFlight hoặc Firebase App Distribution với các giới hạn từng kênh.
9. Không nhầm **hạn download một bản build** với **khả năng thu hồi binary đã cài**, và không nhầm thu hồi invitation với vô hiệu hóa credential/backend access.
10. Bảo vệ **signing keys, Google/Apple publishing credentials, service accounts, tester email/UDID**, tránh lộ qua workflow logs, artifacts và third-party systems.
11. Thiết kế **idempotent distribution requests**, chống một job rerun hoặc concurrent release mở rộng nhóm nhận ngoài ý muốn.
12. Dùng kiểm thử contract/config, UI/device smoke, staged rollout và **read-after-write audience verification** để chứng minh đúng người nhận được bản nội bộ.
13. Tổ chức feedback, crash diagnostics, release notes, build expiry, lịch phân phối và xử lý sự cố gửi nhầm nhóm.
14. Biết điều gì có thể tự động hóa hoàn toàn và điều gì phụ thuộc Apple review, store processing, signing entitlement, quyền quản trị, thiết bị hoặc hành động của tester.
15. Viết bộ tiêu chí nghiệm thu và báo cáo được bằng chứng thay vì kết luận thành công chỉ từ HTTP 200 hay một email được gửi.

**Bối cảnh:** Đây là một bài thuộc chương **Build và CI/CD** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, về thiết kế, kiểm thử và phát hành ứng dụng native Android/iOS, làm việc với SDK, vòng đời, quyền truy cập, offline storage và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Bài tập trung vào một thao tác vận hành có rủi ro: **tự động phân phối bản nội bộ theo đúng phạm vi đã chọn**. Không có SPECIAL_NOTE bổ sung.

**Tình huống FieldReports (giả định):** Nhóm phát triển có ứng dụng hiện trường với Android và iOS. Một bản staging kiểm thử quy trình báo cáo offline: tài khoản **A/X** tạo báo cáo **R-104**, đính kèm ba ảnh **synthetic** và xếp operation **P-104** để upload; tài khoản **B/Y** không được đọc R-104. Release coordinator muốn phát **Android stagingRelease** cho nhóm **qa-android** và **iOS staging** cho nhóm **qa-ios-internal**; sau đó có thể mở rộng tới **pilot-field-ops** khi được duyệt. Các tên nhóm, IDs, dữ liệu, version và địa chỉ ví dụ trong bài chỉ là fixtures, **không phải hệ thống thật**.

**Giới hạn hướng dẫn:** Code, YAML và lệnh là **mẫu minh họa**, cần điều chỉnh project/toolchain/version/permissions trước khi dùng. Không chạy build, upload hoặc phân phối thật trong quá trình soạn tài liệu này; bản được phát cho tester không có nghĩa mọi tester đã cài. Khi đề cập hạn ngạch/thời hạn/khả năng kênh, đối chiếu tài liệu chính thức tại thời điểm triển khai vì chính sách nhà cung cấp có thể thay đổi.

## 1. "Phân phối nội bộ" gồm nhiều thao tác khác nhau

"Đã upload binary" là một sự kiện kỹ thuật; "nhóm QA được phép tải" là **quyết định cấp quyền**; "QA đã cài và test" là **hành vi phía thiết bị**. Cần tách chúng:

~~~text
Source commit -> Build -> Sign -> Verify -> Upload
       -> Assign approved tester group -> Provider processes build
       -> Eligible tester receives invitation/link -> Tester accepts/installs
       -> App authenticates to staging backend -> QA test evidence
~~~

Một workflow có thể báo **upload success** nhưng chưa có audience binding, bản chưa qua processing/review, iOS provisioning không chứa UDID, hoặc invitation chưa được tester chấp nhận. Các trạng thái này không nên đều được ghi "DELIVERED".

### 1.1. Năm loại phạm vi

| Loại | Ví dụ | Câu hỏi bắt buộc |
| --- | --- | --- |
| **App** | com.example.fieldreports.staging | Đúng ứng dụng/bundle/package chưa? |
| **Environment** | STAGING | App có gọi đúng API, IdP, Firebase và dữ liệu thử không? |
| **Channel** | Play internal track, Firebase, TestFlight internal | Provider cho phép ai tham gia và yêu cầu gì? |
| **Audience** | qa-android, qa-ios-internal, pilot-field-ops | Thành viên hiện tại của nhóm là ai, có được duyệt không? |
| **Permission/lifetime** | Invite, install, device registration, 90/150-day build expiry | Người nhận có thể cài không, quyền bị thu hồi thế nào? |

**Không có một nhãn "internal" chung được mọi nhà cung cấp hiểu giống nhau.** Play internal track khác Play Internal App Sharing, cũng khác TestFlight internal.

## 2. Từ vựng thống nhất trong pipeline

| Thuật ngữ | Định nghĩa | Tránh nhầm với |
| --- | --- | --- |
| Artifact | APK/AAB/IPA đã package, có digest/signature | Source commit |
| Build identity | App ID, build number, signing cert, commit | App display name |
| Distribution channel | Dịch vụ/kênh phát bản test | Backend environment |
| Authorized audience | Danh tính/nhóm được chính sách cho phép nhận bản | Người đã nhận link |
| Eligible tester | Người thỏa điều kiện provider/account/device | Tester đã hoàn tất cài đặt |
| Beta group | Tập tester mà provider gán build | Branch Git hoặc Slack channel |
| Release record | Artifact+version+audience+provider result | Bản thân binary |
| Invitation | Lời mời vào ứng dụng/tester program | Bằng chứng đã cài |
| Installation | Binary chạy trên thiết bị | Quyền truy cập dữ liệu backend |
| Revocation | Rút quyền tham gia/tải/truy cập sau này | Uninstall mọi app đã cài |
| Approval | Quyết định cho phép mở một audience/channel | HTTP upload succeeded |
| Blast radius | Nhóm user/device có thể bị ảnh hưởng | Tổng số email trong công ty |

**Ví dụ:** QA thuộc Google/Firebase tester group không tự động được cấp quyền tenant X trên server. Backend vẫn phải xác thực tài khoản và kiểm ACL với R-104.

## 3. Ma trận chọn kênh theo nhu cầu

| Nhu cầu | Android — phương án phù hợp | iOS — phương án phù hợp |
| --- | --- | --- |
| 10–30 QA thường xuyên, muốn store-like cập nhật | Play internal testing track hoặc Firebase App Distribution | TestFlight internal nếu là App Store Connect team users |
| QA không có App Store Connect role | Play/Firebase theo allowlist | TestFlight **external** group hoặc Ad Hoc/Firebase nếu phù hợp |
| Chia một APK nhanh cho người thử hạn chế | Play Internal App Sharing có tester restrictions phù hợp; Firebase | Firebase App Distribution/Ad Hoc với signing, UDID |
| Tester số lượng lớn bên ngoài công ty | Closed/open Play testing phù hợp policy | TestFlight external, beta review/eligible criteria |
| Thiết bị doanh nghiệp được quản lý | Android enterprise/managed Play/MDM theo policy | Apple Business Manager/custom apps/MDM theo eligibility |
| Cần kiểm IAP/play billing | Play testing + license testers đúng setup | TestFlight/StoreKit sandbox theo contract |
| Cần iOS app install không đi TestFlight | Không áp dụng | Ad Hoc trên registered devices hoặc kênh doanh nghiệp hợp lệ |
| Muốn thu feedback và phân biệt từng cohort | Firebase groups, Play track metrics | TestFlight beta groups/feedback, Firebase groups |

**Hãy chọn kênh trước khi viết workflow.** Không chọn dựa vào việc CLI nào dễ gọi nhất nếu nó buộc mở link công khai hoặc cài app ngoài chính sách công ty.

## 4. Kiến trúc tham chiếu cho phân phối có phạm vi

~~~mermaid
flowchart TD
    PR["Reviewed commit / protected release trigger"] --> BUILD["Android Gradle / Xcode on trusted runners"]
    BUILD --> CHECK["Tests + identity, signing, backend env checks"]
    CHECK --> ART["Immutable artifact and SHA-256 provenance"]
    REQUEST["Release request: channel + group aliases"] --> POLICY{"Validate static audience allowlist and approval"}
    ART --> POLICY
    POLICY -- denied --> STOP["No upload/assignment; audit deny"]
    POLICY -- approved --> UP["Provider upload and processing"]
    UP --> VERIFY["Read back build ID, app ID, groups / tester eligibility"]
    VERIFY --> NOTIFY["Notify only approved testers with safe release notes"]
    NOTIFY --> DEVICES["Eligible testers choose to install"]
    DEVICES --> STAGING["App authenticates to isolated staging backend"]
    VERIFY --> AUDIT["Audit release manifest, approver, expiry and results"]
~~~

**Ba ranh giới tin cậy chính:**

1. **Source/CI → signing/distribution credentials**: PR hoặc script không đáng tin không được đọc private keys hay tự quyết định recipients.
2. **CI → provider group membership**: Tên nhóm/email do người gửi request nhập phải được kiểm với **authorized policy**, không đẩy thẳng vào CLI.
3. **Tester installation → backend**: Được cài bản beta không có nghĩa được xem dữ liệu tenant khác hay dùng production service.

Provider chỉ quyết định cài đặt/bản build, **server** quyết định quyền với API/data.

## 5. Phạm vi đã chọn phải là một hợp đồng có thể kiểm chứng

Một **distribution request** nên có ID, provenance, app/environment/channel, **audience chính xác**, quyền yêu cầu, loại người nhận, expiry, reason và approvals:

~~~yaml
requestId: DIST-104
app: fieldreports-mobile
sourceRef: refs/tags/qa-1.4.0-rc.2
sourceCommit: "synthetic-commit-hash"
environment: STAGING
platforms:
  android:
    variant: stagingRelease
    applicationId: com.example.fieldreports.staging
    channel: FIREBASE_APP_DISTRIBUTION
    allowedGroupAliases: [qa-android]
  ios:
    scheme: FieldReports-Staging
    bundleId: com.example.fieldreports.staging
    channel: TESTFLIGHT_INTERNAL
    allowedGroupAliases: [qa-ios-internal]
releaseNotesClass: INTERNAL
approvalPolicy: QA_LEAD
expiresPerProviderPolicy: true
containsRealCustomerData: false
~~~

Dữ liệu YAML là **ví dụ**; request ID chỉ thuộc quy trình nội bộ. Không đưa private key, Apple API token, Google service account JSON hay personal email list thô vào bản manifest lưu công khai. **Nhóm pilot-field-ops không có trong yêu cầu** nên pipeline **không được tự thêm** dù nhóm đã tồn tại trên provider.

### 5.1. Các điều kiện phải khớp trước khi phát

- Audience group thuộc allowlist theo app, environment, platform và channel.
- Artifact chứa **đúng applicationId/bundleId, backend host, entitlement, signing**.
- Approval thực sự dành cho **đúng artifact digest và đúng set nhóm**, không chỉ “QA ok cho branch”.
- Không có fallback đổi Firebase project hoặc TestFlight app record vì credential thiếu quyền.
- Nếu group chưa tồn tại, mặc định **fail closed**; việc tạo group mới đòi quyền/approval riêng.
- Nếu nhóm do nhà cung cấp có member thay đổi, cần policy về **snapshot membership**, recheck và audit.
- Rerun cùng request **không tự mở rộng** audience.

## 6. Group alias không phải số lượng người thực

Một group **qa-ios-internal** là tên do hệ thống hoặc tổ chức đặt. Nó có thể gồm nhiều người hơn dự kiến sau khi admin thêm thành viên. Chọn group cần gắn với **membership governance**:

- Ai có quyền thêm/xóa tester?
- Có cần chỉ người thuộc tổ chức, MFA/SSO hoặc role App Store Connect?
- Nhóm nào có tối đa bao nhiêu người theo business policy?
- Người thuộc nhiều nhóm có thể nhận nhiều builds/versions không?
- Khi tester nghỉ việc, việc xóa khỏi group có thu hồi quyền cài không? App đã cài và backend session xử lý thế nào?
- Có cho public invitation link hay bắt buộc email allowlist?
- Tester email và device UDID có retention/privacy policy riêng không?
- Read-after-write xác nhận **group/build association**, không chỉ API upload status.

### 6.1. Mô hình hai lớp đối tượng nhận

**Requested audience** là nhóm mà coordinator muốn phát. **Effective audience** là tập người **thực sự có thể truy cập** dựa trên group membership, provider restrictions, app access và link policy. Hai tập có thể khác nhau. Pipeline nên cảnh báo/chặn khi effective audience rộng hơn allowance, đặc biệt nhóm có public invite links.

## 7. Android: Play internal testing track

Google Play **internal testing** là một testing track trong Play Console, phân phối tới một tập tester được cấu hình; theo tài liệu Play hiện hành, **tối đa 100 testers cho một app** ở internal testing. Tester cần đủ điều kiện về tài khoản, opt-in và khả dụng app, không chỉ được gửi đường link.

Những điểm chính:

- Thường upload App Bundle phù hợp Play policy, package name và signing identity.
- Nhóm/tester emails được cấu hình trong Play Console; tester thực hiện opt-in.
- Internal testing không đồng nghĩa ứng dụng gọi staging API: **artifact quyết định backend environment**.
- Một app trên Play có thể có tracks khác nhau; **nhầm track** có thể mở bản thử cho phạm vi rộng hơn.
- Tester đang tham gia internal testing có quy tắc khác đối với open/closed testing; cần xác nhận channel membership hiện tại khi hỗ trợ.
- **In-app purchases trên internal testing không mặc nhiên miễn phí:** Play nêu testers vẫn có thể phải thanh toán IAP nếu không thêm vào **license testers** theo setup phù hợp.
- Internal testing không là thay thế server authorization; tài khoản tester không được xem production data chỉ vì cài app thành công.

### 7.1. Khi chọn Play internal track

Thích hợp để kiểm behavior update/install gần kênh Google Play và quản lý tối đa ~100 người nội bộ. Không phù hợp nếu người nhận không có quyền Play/thiết bị bị quản lý khác, hoặc muốn phát một snapshot cực ngắn cho team nhỏ nhưng tránh track management. Khi đã đạt giới hạn, cân nhắc closed testing hoặc kênh khác **có kiểm soát**, không tìm cách lách quy tắc provider.

## 8. Android: Internal App Sharing khác internal testing

**Internal App Sharing (IAS)** là cơ chế chia sẻ APK/AAB bằng link qua Play Console, **không phải internal testing track**. Play cho phép quản lý authorized uploaders/testers hoặc tùy chọn **anyone with the link** — tùy cấu hình. Vì vậy một link IAS có thể không phù hợp dữ liệu/nhóm nhạy cảm nếu chính sách yêu cầu đúng người trong allowlist.

Điểm cần hiểu:

1. IAS là **đường chia sẻ artifact có thời hạn/giới hạn riêng**, khác track distribution.
2. Testers có thể phải bật Internal App Sharing trong Google Play theo hướng dẫn provider.
3. Mỗi unique IAS link theo tài liệu Play hiện hành cho phép **tối đa 100 downloads**, không đồng nghĩa 100 tester accounts của internal testing track.
4. Link có thể expire; tải từ link phụ thuộc access conditions và settings.
5. "Có URL" **không đồng nghĩa chỉ đúng người được mời có URL**; link có thể được forward.
6. Không suy rằng một link hết hạn sẽ tự uninstall app đã cài.
7. Không dùng link public cho artifact chứa test backdoor, private SDK secret hoặc truy cập data production.

### 8.1. Quyết định dùng IAS

Chỉ dùng nếu policy cho phép loại link này và các restrictions có thể đáp ứng. Với “đúng nhóm QA đã chọn”, **email allowlist hoặc provider group có verified membership** thường dễ audit hơn một bearer-style link có thể forward. Khi tổ chức yêu cầu tester count và audit chặt, chọn Play testing/Firebase group tùy use case.

## 9. Android: Firebase App Distribution và group aliases

Firebase App Distribution hỗ trợ upload test Android APK/AAB, phân phối tới **testers/groups**, release notes và tracking invitations. Với Gradle plugin có các tham số **artifactPath/artifactType**, `testers`, `groups`, `releaseNotes` và task `appDistributionUpload<Variant>`.

~~~text
Gradle variant:
  stagingRelease

Firebase App ID:
  A registered Firebase app for com.example.fieldreports.staging

Authorized groups:
  qa-android

Illustrative Gradle task:
  ./gradlew :app:assembleStagingRelease
  ./gradlew :app:appDistributionUploadStagingRelease
~~~

**Task có tên theo variant và plugin version**, cần cấu hình Firebase App Distribution Gradle plugin, Google Services metadata, Firebase project, auth và app registration. Đây không phải pipeline đã chạy. Plugin Kotlin DSL có phiên bản tối thiểu khác nhau; kiểm tài liệu plugin/AGP phù hợp project.

### 9.1. Mẫu Gradle Kotlin DSL rút gọn

~~~kotlin
// Excerpt inside a configured Android application module.
// Install the Firebase App Distribution Gradle plugin separately.
import com.google.firebase.appdistribution.gradle.firebaseAppDistribution

android {
    flavorDimensions += "environment"
    productFlavors {
        create("staging") {
            dimension = "environment"
            applicationIdSuffix = ".staging"
        }
    }
    buildTypes {
        getByName("release") {
            firebaseAppDistribution {
                artifactType = "APK"
                groups = "qa-android"
                releaseNotes = "Staging QA: offline R-104/P-104"
            }
        }
    }
}
~~~

**Không copy như build.gradle.kts hoàn chỉnh**: Mẫu bỏ qua nhiều sections, cần đúng app-level plugin, group alias thật, đúng artifact, Firebase app ID và secrets. Đặc biệt, cấu hình ở **release build type** có thể áp dụng cả **prodRelease** nếu project có flavors khác! Trong production, cần **variant-specific configuration và CI allowlist/guard**, không để `assembleProdRelease` tự chạy upload tới qa-android vì một snippet demo.

### 9.2. Kênh Firebase không quyết định signing

Firebase upload một artifact đã được ký thích hợp; việc tester cài được còn phụ thuộc signature/package/OS/enterprise restrictions. Một staging app ID có thể cài cạnh app production nếu package khác, nhưng phải kiểm backend/tenant và permission names. Không dùng Firebase project production để phân phối bản staging chỉ vì App ID đã đăng ký sẵn.

## 10. Firebase App Distribution CLI và tuổi thọ artifact

Đối với pipeline khác Gradle, Firebase CLI hỗ trợ `appdistribution:distribute` với `--app`, `--groups`, `--testers`, `--release-notes` hoặc các biến thể `--*-file` theo tài liệu.

~~~bash
# Documentation example, not executed here.
# Expects approved staging Firebase App ID and authenticated CI.
firebase appdistribution:distribute path/to/staging.apk \
  --app "FIREBASE_STAGING_ANDROID_APP_ID" \
  --groups "qa-android" \
  --release-notes "FieldReports QA: R-104 offline upload"
~~~

**Không coi `FIREBASE_STAGING_ANDROID_APP_ID` là một ID thật;** thay bằng ID từ trusted protected configuration, không lấy từ PR hay user input không kiểm. Auth CI ưu tiên credentials ngắn hạn/least privilege theo khả năng provider, không log Firebase service-account JSON.

### 10.1. Các đồng hồ thời gian khác nhau

Theo hướng dẫn Firebase App Distribution hiện có:

- Một test build hiển thị trong App Distribution **150 ngày**.
- Lời mời chưa được chấp nhận có thời hạn **30 ngày**.
- Một **binary_download_uri** do Gradle plugin trả về là signed direct download link, có thời hạn **1 giờ**.
- Người có quyền có thể nhận link và install, nhưng **không phải download link tồn tại mãi**.

**Mốc này thuộc Firebase App Distribution**, không áp dụng cho TestFlight hay Play internal testing. Hệ thống nội bộ nên lưu **providerReleaseId, release create time, install/invitation status** theo dữ liệu provider, không khẳng định một email đã được cài.

### 10.2. Gỡ tester không xóa ứng dụng đã cài

Firebase lưu ý người bị remove có thể còn truy cập releases trong một khoảng thời gian; việc revoke quyền download không tự xóa APK đã cài hoặc thu hồi token/backend session. Khi cần ngăn truy cập dữ liệu nhạy cảm, thực hiện **server-side auth/session revocation** và kiểm device account binding, không chỉ xóa email khỏi tester list.

## 11. Android enterprise/MDM: "nội bộ" không đồng nghĩa public link

Các tổ chức có thiết bị được quản lý bằng **Android Enterprise/EMM/MDM** có thể dùng **managed Google Play/private apps** hoặc quy trình phân phối ứng dụng nội bộ theo chính sách. Đây là use case khác với mời vài QA dùng Play internal testing:

- Thiết bị có thể thuộc công ty, bị giới hạn nguồn cài và managed configurations.
- Quản trị viên kiểm device groups, organizational units, app allowlists và update windows.
- Private apps dành cho enterprise có quy trình owner/organization và publishing riêng; không dùng như cách phát công khai một APK cho mọi người.
- Bản QA có thể cần **applicationId** riêng để tồn tại song song với production app, nhưng MDM có thể cài/update dựa trên package identity và signing continuity.
- Người dùng managed device có thể cần SSO, certificate policy, VPN/proxy và restrictions.
- Một app được cài bằng MDM vẫn phải AuthN/AuthZ với backend theo user/tenant/feature.

**Cần kiểm rõ vendor MDM**: cách đưa APK/AAB lên, cấp app tới nhóm thiết bị, thu hồi, báo cáo cài đặt và các yêu cầu pháp lý thay đổi theo hệ thống. Không dựng "đường sideload nội bộ" bằng URL không xác thực chỉ vì các thiết bị thuộc công ty.

### 11.1. Nếu QA chỉ có APK trực tiếp?

Phát APK trực tiếp có thể giúp test nhanh, nhưng phải xét Play Protect, chính sách cài ứng dụng ngoài store, tính toàn vẹn SHA-256/signature, HTTPS download, xác thực người nhận, thời hạn link và quản lý devices. **Sideload không phải tự động phân phối theo đúng nhóm** nếu link có thể forward. Tách binary-only download khỏi quyền API bằng backend access policy.

## 12. Android variant, signing và quyền update

Một artifact phải được build từ **đúng variant**: `devDebug`, `stagingRelease`, `prodRelease` là các tổ hợp **flavor × build type**, không phải ba từ đồng nghĩa. Ví dụ:

| Thuộc tính | QA Android | Production Android |
| --- | --- | --- |
| Variant | `stagingRelease` | `prodRelease` |
| Application ID | `com.example.fieldreports.staging` | `com.example.fieldreports` |
| API host | `api.staging.example.invalid` | `api.example.invalid` |
| Firebase project | `fieldreports-staging` | `fieldreports-prod` |
| Debuggable | false | false |
| Signing | Approved internal test signer | Production upload/app signing scheme |
| Audience | qa-android | App store customers |

**Giá trị ví dụ:** Host `.invalid` không phải endpoint thật. Không lấy kết quả của `assembleStagingRelease` rồi **đổi tên artifact thành production**; package ID, signature, backend URL và resources nằm trong binary.

### 12.1. Signing liên quan trực tiếp khả năng update

Android không cho một app tùy ý cập nhật lên package có signing certificate không tương thích. **Google Play App Signing** có khác biệt giữa **upload key** dùng tải bundle lên và **app signing key** ký APK phân phối. APK local/Firebase có thể được ký bằng key khác với bản Play-distributed, nên update-in-place có thể thất bại dù versionCode cao hơn.

Không khắc phục lỗi bằng uninstall app nếu đang có **draft offline**; uninstall có thể xóa local data. Thiết kế test package/song song, key continuity hoặc data export/recovery trước.

### 12.2. Build-time guard minh họa Kotlin

~~~kotlin
data class DistributionIdentity(
    val channel: String,
    val environment: String,
    val packageName: String
)

fun validateInternalAndroidRelease(
    identity: DistributionIdentity
): Boolean =
    identity.channel == "FIREBASE_APP_DISTRIBUTION" &&
    identity.environment == "STAGING" &&
    identity.packageName ==
        "com.example.fieldreports.staging"
~~~

**Chỉ là helper validation**, không là security control đủ dùng: client dễ bị sửa; CI phải kiểm **artifact cuối cùng**, build metadata và distribution request do hệ thống tin cậy xác lập. Chỉ cho phép publishing credentials đối với app mục tiêu và tester groups đã duyệt.

## 13. iOS TestFlight internal: đúng người mới thuộc nhóm nội bộ

Theo Apple App Store Connect, **TestFlight internal testers** là những người dùng **App Store Connect** có quyền phù hợp đối với app. Số lượng được giới hạn **tối đa 100 internal testers cho mỗi app** theo tài liệu hiện hành.

Quy trình chính:

1. Có app record/bundle identifier và build đã được **upload** lên App Store Connect.
2. Apple xử lý build; cần thông tin hợp lệ và các điều kiện export/encryption compliance khi áp dụng.
3. Xác định group **Internal Testing**, cho phép tester là App Store Connect users có quyền app.
4. Chọn build đủ điều kiện, assign group hoặc bật **automatic distribution** cho nhóm nội bộ khi chính sách cho phép.
5. Tester nhận invitation/test app, chấp nhận rồi cài bằng **TestFlight**.
6. Kiểm build status và nhóm thực sự được gán; không suy từ upload success.
7. TestFlight builds dùng để test trong **90 ngày**, sau đó phải đưa build mới.

**Quan trọng:** Internal là **role/account relationship với App Store Connect**, không đồng nghĩa “người làm việc cùng công ty”. Nhân viên hiện trường, nhà thầu hoặc QA không có App Store Connect access **không thuộc internal TestFlight** chỉ vì email kết thúc bằng domain công ty.

### 13.1. Automatic internal distribution có giới hạn

Apple cho phép chọn **automatically distribute builds to internal groups** hoặc gán thủ công; tuy nhiên theo hướng dẫn hiện tại, **builds created by Xcode Cloud must be manually added** vào groups. Pipeline không nên coi `autoDistribute=true` là bằng chứng mọi nguồn build tự assign; hãy kiểm sau processing. Builds đánh dấu **TestFlight Internal Only** chỉ được cho internal groups, không cho external testers hay customers.

### 13.2. Build upload chưa là beta live

Status có thể gồm uploading/processing/ready/review issues/expired (tên cụ thể theo App Store Connect API/UI). CI phải chờ/quan sát provider readiness qua API và có timeout/failure policy; **không** tự thêm một arbitrary sleep 15 giây rồi khẳng định ready. Nếu Apple yêu cầu manual action hoặc compliance, record **AWAITING_PROVIDER** thay vì release completed.

## 14. TestFlight external: nhóm ngoài nội bộ nhưng vẫn có thể là nhân viên

Theo Apple, **external TestFlight** dành cho người không thuộc App Store Connect internal tester group; giới hạn **tối đa 10.000 external testers/app** theo tài liệu hiện hành. Có thể mời bằng email hoặc public link theo criteria được cấu hình. **External builds có thể cần Beta App Review**, đặc biệt build đầu tiên trong nhóm theo điều kiện provider.

Các yếu tố vận hành:

- Tạo **external group**, gán build và testers; App Store Connect có yêu cầu nhóm internal có trước để tạo external group.
- Khi dùng public link, biết nó mở enrollment rộng hơn email allowlist; có thể đặt tester criteria/cap khi nhà cung cấp hỗ trợ.
- Group membership thay đổi theo thời gian; một link được chia ra nhiều nơi có thể vượt kỳ vọng.
- Builds **Internal Only** không thể được tái sử dụng cho external review/distribution.
- Tester có thể ở ngoài tổ chức nhưng được cấp **beta download**; backend vẫn phải ràng buộc auth/session/data.
- Nếu nhóm chỉ có 15 nhà thầu, **external email group với allowlist** có thể hợp lý hơn public link.

### 14.1. Không nhầm external TestFlight với public App Store release

TestFlight external vẫn là phân phối beta qua chương trình tester. Nó không làm bản trở thành App Store production release và không tự cấp tài khoản production backend. Tuy vậy, mời công khai có thể khiến audience vượt dự kiến, nên production-grade hardening và privacy vẫn áp dụng cho beta binaries.

## 15. App Store Connect API: gán build với beta group

Có thể tự động hóa việc nối một **build ID** với một **beta group ID** bằng App Store Connect API, với role/key có quyền và app/build đã đạt điều kiện. Apple có endpoint liên kết:

~~~http
POST /v1/builds/{id}/relationships/betaGroups
Content-Type: application/json
Authorization: Bearer <APP_STORE_CONNECT_JWT>
~~~

**Đây là tên endpoint chính thức theo tài liệu Apple**, nhưng đoạn trên chỉ là request-line/header minh họa, chưa phải toàn bộ HTTP body. API dùng **opaque resource IDs**, không dùng tên group như identifier được server bảo đảm; trong pipeline cần tìm/verify group ID theo app/channel và allowlist.

### 15.1. JSON:API relationship payload minh họa

~~~json
{
  "data": [
    {
      "type": "betaGroups",
      "id": "APPROVED_GROUP_ID"
    }
  ]
}
~~~

**Không chạy nguyên văn ví dụ**: Cần xác minh body schema của phiên bản App Store Connect API hiện tại, user roles, build eligibility và API token. Không đưa private .p8 key/JWT vào log. Apple có thể trả **204 No Content** nếu thành công theo endpoint; một HTTP 204 không chứng minh members đã cài.

### 15.2. Quy trình chính xác hơn chỉ "POST thành công"

- Truy vấn app record theo **đúng bundle ID**.
- Truy vấn build theo expected version/build number và xác minh app association.
- Truy vấn group ID thuộc **đúng app** và **đúng internal/external type**.
- Kiểm build không bị đánh dấu **Internal Only** nếu nhóm external.
- Với external group, ghi provider review/processing state.
- Gửi association request theo allowlist; xử lý 4xx/409/422/429 có phân loại.
- **Read back** build→betaGroups mapping.
- Nếu nhóm không như dự kiến, **không** mở link rộng; report failure và remediation.

**Không cấp quyền tạo/xóa testers hoặc mở public link** cho mọi release job nếu chỉ cần gán một build vào hai nhóm đã có.

## 16. iOS Ad Hoc: UDID là điều kiện cài

**Ad Hoc distribution** cho phép cài iOS app trực tiếp trên **registered devices** mà provisioning profile cho phép. Theo Apple Developer, có hạn ngạch đăng ký **tối đa 100 devices cho mỗi product family trong mỗi membership year**; disable một device trong năm không tự phục hồi slot. Chi tiết hạn ngạch, resets và eligibility phải kiểm theo Apple Developer account.

Để phân phối cho QA qua Ad Hoc:

1. Tester được mời/đồng ý gửi **UDID** theo quy trình.
2. Thiết bị được đăng ký trong Apple Developer team.
3. Ad Hoc provisioning profile có device UDID đó.
4. IPA được ký phù hợp với bundle ID, profile, certificate và entitlements.
5. Tester nhận link có access control hoặc cài qua MDM/hệ thống được phép.
6. Nếu thêm thiết bị mới, cần cập nhật profile và **phân phối lại** build phù hợp.
7. Nếu không có UDID trong signed profile, tester **không thể cài** chỉ vì email nằm trong Firebase tester group.

### 16.1. Trường hợp thích dùng Ad Hoc

Thiết bị QA đã đăng ký, số lượng nhỏ, cần build không qua TestFlight review/processing, có lý do test capability phù hợp. Không phù hợp phát cho hàng nghìn người hoặc tự tạo public IPA link. Apple có các loại provisioning khác nhau; không dùng App Store/TestFlight-signed IPA như một Ad Hoc IPA khi provider/signing scheme không cho phép.

## 17. Firebase App Distribution iOS không vượt qua Apple signing

Firebase App Distribution có thể phân phối **IPA** tới testers/groups và ghi release notes, nhưng nó **không biến một IPA ký sai thành ứng dụng cài được**.

Với iOS Ad Hoc qua Firebase:

- Tester đăng ký thiết bị, Firebase có quy trình thu UDID khi được tester cho phép.
- Đăng ký UDID trong Apple Developer account và thêm vào provisioning profile.
- Rebuild/resign bằng profile được cập nhật, upload bản tương ứng.
- Nếu rebuild chỉ để thêm UDID, Firebase có behavior riêng đối với cùng version/build number và notification; không tự suy mọi tester nhận email mới.
- Đảm bảo bundle ID, App Groups, Keychain entitlements, Associated Domains và APNs policy vẫn đúng với staging application.

### 17.1. Firebase CLI iOS minh họa

~~~bash
# Example only: IPA already signed and provisioning valid.
firebase appdistribution:distribute path/to/staging.ipa \
  --app "FIREBASE_STAGING_IOS_APP_ID" \
  --groups "qa-ios-ad-hoc" \
  --release-notes "FieldReports staging iOS internal QA"
~~~

**Phân biệt:** Nhóm **qa-ios-ad-hoc** trong Firebase là nhóm tester của Firebase, **không phải TestFlight internal group**. Firebase group membership không thay thế Apple registered-device list. Nếu pipeline chọn kênh TESTFLIGHT_INTERNAL thì phải dùng App Store Connect flow, không gọi Firebase CLI và coi là cùng kết quả.

## 18. iOS Enterprise/MDM: đúng điều kiện sử dụng

Apple Developer Enterprise Program có quy tắc eligibility, certificates và internal-use restrictions riêng. Không phải mọi Apple Developer Program account đều được ký enterprise IPA; không phát app cho customers/nhà thầu ngoài phạm vi được phép chỉ vì muốn tránh App Review/TestFlight.

Trong tổ chức có **Apple Business Manager/MDM** hoặc custom apps, cần chọn kênh phù hợp, quản lý distribution identities, thiết bị/user assignments, updates và revocation theo chính sách Apple/MDM. Không mặc định "in-house signing" sẵn có cho mọi doanh nghiệp; chỉ người quản trị được phê duyệt mới vận hành.

### 18.1. Quy tắc chọn kênh iOS

| Tester và nhu cầu | Cân nhắc trước |
| --- | --- |
| App Store Connect team member có app access | TestFlight Internal |
| Nhân viên ngoài ASC team, đủ điều kiện beta | TestFlight External (email group) |
| QA device đã registered, cần IPA trực tiếp | Ad Hoc / Firebase Ad Hoc |
| Managed employee devices, deployment lâu dài | Authorized enterprise/MDM/custom app |
| Người dùng ngoài công ty/khách hàng | App Store/TestFlight External theo chương trình, không enterprise leak |

Một tester có thể đủ điều kiện nhiều kênh, nhưng pipeline chỉ gửi theo **channel đã được duyệt**, tránh tự chọn "fallback" rộng hơn khi một channel bị lỗi.

## 19. APNs và StoreKit của TestFlight: hai hệ tọa độ khác nhau

**TestFlight distribution-signed iOS app dùng APNs production environment**, dù artifact có bundle ID staging và kết nối staging backend. Đồng thời **In-App Purchase từ TestFlight dùng StoreKit sandbox** cho kiểm thử. Không thể dùng một Boolean `isStaging=true` để chọn mọi Apple service endpoint.

~~~text
Staging TestFlight:
  APP_ENV = STAGING
  bundle ID = com.example.fieldreports.staging
  backend = staging API
  aps-environment = production (from signed entitlement)
  APNs provider endpoint = production
  apns-topic = com.example.fieldreports.staging
  StoreKit transactions = sandbox
~~~

Giá trị `aps-environment` phải được kiểm trên **effective signed entitlements**; không suy từ scheme name hoặc icon màu vàng. Provider push cần lưu app topic, token và APNs environment đúng. Backend billing cần xác minh store-signed transaction **environment** trước khi cấp entitlement, không suy theo APNs environment.

### 19.1. Sai thường gặp

- Gửi APNs sandbox vì thấy `APP_ENV=STAGING` → TestFlight push fail.
- Gửi APNs production tới topic bundle ID production → token của staging app không hợp lệ.
- Dùng production backend để “sửa” APNs push → nguy cơ real data leak.
- Coi TestFlight IAP như real production charge/entitlement → sai.
- Dùng một APNs token như OAuth user token → sai trust model.

## 20. Xcode schemes, build configurations, signing và bản lưu trong CI

iOS build có **scheme** chọn Run/Test/Archive action, **build configuration** chọn settings, **target** và **bundle identifier**, signing profile/cert. Một scheme tên `FieldReports-Staging` **không bảo đảm** Archive action thực tế dùng StagingRelease — cần kiểm effective settings và artifact.

Ví dụ layout dự kiến:

~~~text
Xcode project FieldReports
  Shared scheme: FieldReports-Staging
    Run: StagingDebug
    Test: StagingDebug
    Archive: StagingRelease
  Target: FieldReportsApp
    Bundle ID: com.example.fieldreports.staging
    API host: api.staging.example.invalid
    Firebase project: fieldreports-staging
  Distribution:
    TestFlight Internal Only, or Ad Hoc
    as selected by approved release contract
~~~

**Không dùng cùng một export method cho cả hai kênh.** TestFlight upload cho App Store Connect và Ad Hoc export để Firebase/registered device có điều kiện signing khác nhau. Dùng `xcodebuild archive/exportArchive` trên macOS runner được kiểm soát, giữ symbols/dSYMs để debug và lưu manifest release không chứa private cert/key.

### 20.1. Tách app nội bộ và production

Bundle IDs khác nhau cho phép cài song song nếu signing/entitlements hợp lệ. App Groups, Keychain sharing, Associated Domains, Apple push topic phải scoped đúng môi trường, không để QA IPA đọc dữ liệu local của production app. Nếu app đang có R-104 offline, **uninstall để sửa signing** có thể làm mất draft; có migration/export/recovery policy thay vì coi test data tồn tại mãi.

## 21. Thiết kế request phân phối và chính sách allowlist

Mục tiêu của automation là nhận một **ý định được duyệt**, không để script tùy ý chọn recipient. Ví dụ coordinator gửi:

~~~json
{
  "requestId": "DIST-104",
  "sourceCommit": "reviewed-sha-example",
  "environment": "STAGING",
  "targets": [
    {
      "platform": "ANDROID",
      "channel": "FIREBASE_APP_DISTRIBUTION",
      "groups": ["qa-android"]
    },
    {
      "platform": "IOS",
      "channel": "TESTFLIGHT_INTERNAL",
      "groups": ["qa-ios-internal"]
    }
  ]
}
~~~

Tập nhóm được **người đề nghị** cung cấp không mặc nhiên đáng tin. Định nghĩa allowlist do release engineering/security sở hữu, riêng theo platform/app/environment/channel.

### 21.1. Policy validation trong domain layer

~~~kotlin
enum class Platform { ANDROID, IOS }
enum class Channel {
    FIREBASE_APP_DISTRIBUTION,
    PLAY_INTERNAL,
    PLAY_INTERNAL_SHARING,
    TESTFLIGHT_INTERNAL,
    TESTFLIGHT_EXTERNAL,
    IOS_AD_HOC
}

data class Target(
    val platform: Platform,
    val channel: Channel,
    val groups: Set<String>
)

fun isAllowedInternalTarget(target: Target): Boolean {
    val expected = when (target.platform to target.channel) {
        Platform.ANDROID to Channel.FIREBASE_APP_DISTRIBUTION ->
            setOf("qa-android")
        Platform.IOS to Channel.TESTFLIGHT_INTERNAL ->
            setOf("qa-ios-internal")
        else -> return false
    }
    return target.groups.isNotEmpty() &&
        target.groups.all(expected::contains)
}
~~~

**Chỉ là ví dụ pure policy function**, không phải release service hoàn chỉnh. Cần xác định **environment, application ID, request approver, artifact SHA**, group membership snapshot, stale policy, provider group ID và version. Dùng exact-set equality khi policy yêu cầu **đúng nhóm duy nhất**, không chỉ subset.

### 21.2. Những phép thay đổi cần approval mới

- Thêm **pilot-field-ops** vào audience.
- Chuyển từ TestFlight internal sang external.
- Bật **public link** trên bất kỳ provider nào.
- Chuyển staging artifact sang production API hoặc app record.
- Thay applicationId/bundleId, signing cert, Firebase project.
- Thay source commit/digest, thay release notes chứa thông tin nhạy cảm.
- Thay nhóm qua một PR/config change chưa được review.
- Bật auto-distribution khi trước đó manual approval.

Quyền upload binary và quyền **mở nhóm** nên tách khi provider/API hỗ trợ. Nếu provider không có phân quyền chi tiết, pipeline role có thể quá rộng: thêm kiểm soát approvals và audit.

## 22. Trusted CI trigger, provenance và branch protection

Không chạy deploy internal thật chỉ vì một pull request lạ đề xuất thay `groups: all-users`. Cấu trúc:

1. **CI build/test** trên PR có thể chạy với credentials tối thiểu/không có distribution secrets.
2. **Protected release trigger** từ reviewed commit/tag hoặc thủ công theo workflow_dispatch với fixed choices.
3. **Policy job** tính intended platform/channel/group từ trusted configuration và signed request.
4. **Artifact build** dùng pinned toolchain/dependencies, Gradle wrapper, macOS Xcode version, lockfiles.
5. **Artifacts frozen** và SHA-256, signature verification.
6. **Approval** gắn với digest, group set và environment, không chỉ branch name.
7. **Upload/assign** với scoped credential.
8. **Read back** provider state và effective audience; phát báo cáo.
9. **Monitor** installation, crash/feedback và incidents.

### 22.1. GitHub Actions sketch có lựa chọn tĩnh

~~~yaml
name: Internal QA distribution example

on:
  workflow_dispatch:
    inputs:
      target:
        description: Approved test audience
        required: true
        type: choice
        options:
          - android-qa
          - ios-internal-qa

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Verify fixed release policy
        run: echo "Replace with audited artifact/audience checks"

  distribute:
    needs: verify
    environment: staging-distribution
    runs-on: ubuntu-latest
    steps:
      - name: Distribute approved signed artifact
        run: echo "Placeholder; no real publishing here"
~~~

**Không sử dụng workflow này để phân phối thật:** Lệnh `echo` chỉ minh họa các bước. Cần workflow đã review với Android/macOS runners phù hợp, platform-specific jobs, pin third-party actions, required branch/tag restrictions, artifact digest validation, provider API, fail-closed routing và notifications. Github `environment` **không tự bật approval** nếu repo/settings/plan không cấu hình protection rules. Verify permissions and reviewers trong Settings theo plan thực tế.

### 22.2. Không cho workflow job tự mở phạm vi vì thiếu quyền

~~~text
BAD:
  If qa-ios-internal group assignment fails:
      retry using external-public-link

SAFE:
  Fail with PERMISSION_OR_PROVIDER_ERROR
  Keep requestId and artifact digest unchanged
  Alert approver; do not alter channel/audience
~~~

Fallback kiểu "anyone with link" biến một lỗi cấu hình thành **sự cố bảo mật**. Retry chỉ được dùng cho lỗi transient với **cùng intended audience**.

## 23. Artifact provenance: cái gì đang được phân phối?

Một artifact có thể được upload thành công nhưng chứa API host production thay vì staging, hoặc được ký sai. Release manifest cần được tính/kiểm **từ binary cuối**, không chỉ dựa vào file YAML source.

~~~yaml
releaseRecord:
  requestId: DIST-104
  sourceCommit: "reviewed-sample-commit"
  platform: ANDROID
  variantOrScheme: stagingRelease
  appIdentity: com.example.fieldreports.staging
  environment: STAGING
  apiHost: api.staging.example.invalid
  signingCertificateFingerprint: "sample-sha256"
  artifactDigestSha256: "synthetic-artifact-digest"
  firebaseProject: fieldreports-staging
  channel: FIREBASE_APP_DISTRIBUTION
  allowedGroupIds: [qa-android]
  approvalId: "approval-synthetic-17"
  state: READY_TO_UPLOAD
~~~

Đây là **mẫu YAML record**, không tạo tệp ngoài phạm vi. `signingCertificateFingerprint` và artifact digest phải được trích từ artifact/certificate thật, không copy chuỗi tùy ý. Không lưu private key/certificate secrets trong record.

### 23.1. Android artifact checks

- APK/AAB package/applicationId, versionCode/versionName, signing certificate/hash.
- Build variant/environment host đúng từ packaged resources/BuildConfig.
- Merged manifest không có `android:debuggable=true` không chủ đích.
- Network security config, provider authorities, App Links, Firebase/FCM project identity.
- Không chứa API service secrets, test backdoors hoặc production data.
- Artifact SHA-256 sau build bằng công cụ của runner; verify lại trước upload.

### 23.2. iOS artifact checks

- `.xcarchive`/IPA có đúng CFBundleIdentifier, CFBundleVersion, build configuration.
- Signed entitlements, **aps-environment**, App Groups, Keychain access groups và Associated Domains.
- Signing identity/provisioning method phù hợp TestFlight vs Ad Hoc.
- Mọi extensions/widgets có bundle IDs và profiles hợp lệ.
- GoogleService-Info.plist/Firebase app config theo staging.
- dSYM/symbols được lưu riêng với access policy; không mở download public.

### 23.3. Một build digest, nhiều audience?

Có thể gán **cùng một TestFlight build** vào nhiều beta groups theo điều kiện Apple, hoặc một Firebase release tới nhiều groups. Tuy nhiên **mở rộng audience là thay đổi quyền**, phải có approval mới dù artifact bytes không đổi. Lưu **distribution assignment revision** riêng với binary artifact digest.

## 24. Bảo vệ signing, publishing secrets và CI credentials

Các secrets khác nhau cần được scope theo **platform, app, environment và hành động**:

| Bí mật/identity | Nơi sử dụng | Quyền tối thiểu |
| --- | --- | --- |
| Firebase distribution service identity | Upload Android/iOS beta to approved Firebase project | Chỉ dự án/app staging cần thiết |
| Google Play API credential | Upload/assign testing track nếu tự động | Chỉ app và track/role được phép |
| Apple App Store Connect API key/JWT signing key | Upload/query/link TestFlight build/groups | Role và app access tối thiểu, audit |
| Android upload/signing key | Ký nội bộ/Play bundle | Protected signing step, không lộ PR |
| Apple distribution private key/cert | Ký IPA/archive | Protected macOS runner/keychain |
| Ad Hoc provisioning profile | iOS registered devices | Cấp theo bundle ID/devices |
| Backend user credentials | **Không được dùng như CI publishing key** | Tách auth/data access khỏi distribution |
| Firebase Admin/FCM/APNs provider keys | Backend push | Không nhúng vào APK/IPA/CI release notes |

**Tránh `FIREBASE_TOKEN` dài hạn khi có cơ chế workload identity/short-lived credentials được hỗ trợ và phù hợp**, nhưng không khẳng định mọi phiên bản CLI/provider đều hoạt động giống nhau. Dùng secret manager/identity federation và kiểm thực tế. Với Apple JWT, tạo token ngắn hạn từ private key trên protected runner; tuyệt đối không in token vào logs.

### 24.1. Khả năng CI bị lợi dụng qua untrusted input

- Pull request chỉnh scripts/Gradle/Xcode project có thể chạy code trên runner.
- Fork PR không được nhận signing/private publishing secrets.
- Không cấp `pull_request_target` quyền nhạy cảm rồi checkout/chạy untrusted code.
- Pin action/plugin versions, review provenance, hạn chế artifact tampering.
- Release job có protected environment reviewers theo khả năng gói GitHub.
- Lock concurrency để không có hai jobs cùng modify one release group/beta assignment trái policy.
- Audit ai đã approve, identity CI nào gọi provider API và kết quả exact group.

## 25. Idempotent distribution: retry không tự cấp quyền mới

Network có timeout sau khi provider **đã nhận binary hoặc gán group**. CI không thể giả "timeout = upload thất bại". Cần một **release operation ID** và logic reconciliation:

~~~mermaid
sequenceDiagram
    participant R as Release coordinator
    participant CI as Trusted CI
    participant P as Provider
    participant A as Audit ledger

    R->>CI: Approve DIST-104, group qa-android
    CI->>A: Record intent+digest+audience
    CI->>P: Upload signed artifact
    P--xCI: ACK lost/timeout
    CI->>P: Query by app/build/version/digest/provider ID
    P-->>CI: Existing candidate or processing status
    CI->>P: Associate only approved group
    P-->>CI: Association result
    CI->>P: Read back assigned groups
    CI->>A: Record exact observed audience and status
~~~

### 25.1. Cần tách operation và attempts

- **requestId DIST-104**: một quyết định phân phối có provenance và audience.
- **uploadAttemptId**: có thể thay khi retry, không làm thay group list.
- **providerBuildId/providerReleaseId**: khóa do provider cấp; cần reconcile sau timeout.
- **assignmentRevision**: phiên bản quyền phát, đổi khi thêm/bớt groups có approval.
- **artifactDigest**: bất biến; không đổi binary dưới cùng approval.
- **app identity/channel**: không thay khi retry.

Không khẳng định mọi provider hỗ trợ một HTTP idempotency key chung. Cần **provider-specific query/readback/dedup strategy**, xử lý trạng thái processing và consistency delay, không tạo hai bản giả trùng version nếu upload đã thành công.

### 25.2. Rerun không được mở rộng recipients

Nếu DIST-104 cho nhóm qa-android, một rerun phải **giữ exact target**. Nếu tester-group membership thay đổi giữa thời điểm approve và assign, chính sách có thể yêu cầu snapshot/chặn hoặc reapproval; chỉ dựa alias string không đáp ứng strict audience governance. Nếu tổ chức cố tình dùng **membership động**, ghi rõ nguy cơ đó trong approval.

## 26. Bảo đảm phạm vi sau provider write: read-after-write

Một provider API trả `200` hay `204` chỉ cho biết request hoàn tất theo contract. Pipeline phải kiểm đúng **app/build/group association** và nếu API hỗ trợ, member/eligibility state:

~~~text
Approved:
  app = com.example.fieldreports.staging
  channel = TESTFLIGHT_INTERNAL
  artifact = digest-abc
  allowedGroups = {qa-ios-internal}

Observed:
  provider app record = same bundle ID
  processed build = requested version/build
  associatedGroups = {qa-ios-internal}
  external/public link disabled

Result:
  AUDIENCE_VERIFIED
~~~

Nếu observedGroups = `{qa-ios-internal, pilot-field-ops}`, đây **không phải** thành công của request chỉ chọn QA, dù cả hai nhóm đều là "internal" theo tên. Phải phân biệt groups do bản build kế thừa từ **automatic distribution** và groups do release job thêm; remediation theo provider khả năng.

### 26.1. Eventual consistency và quyền thay đổi

Provider có thể xử lý upload/assignment không đồng bộ. Query ngay sau POST có thể tạm chưa phản ánh thay đổi. Dùng **bounded polling + backoff**, timeout rõ và trạng thái `AWAITING_PROVIDER_CONFIRMATION`; không cho một timeout biến thành `PUBLISHED_TO_ALL`. Một số audience/access control khác biệt giữa group membership và public links, phải audit cả hai.

### 26.2. Không nên tự xóa nhóm khác ngay lập tức

Nếu pipeline phát hiện một group ngoài allowance, cần **stop notifications, flag incident và áp dụng quy trình revoke**. Việc xóa assignment của build có thể làm gián đoạn một release hợp lệ của nhóm khác trong một hệ thống đa owner. Thao tác destructive/group revocation cần quyền/approval riêng và evidence.

## 27. Lên lịch, concurrency và các đợt phát bản

Khi tự động phân phối theo nhóm, người dùng thường muốn **đợt QA nhỏ rồi mới mở rộng pilot**.

~~~text
Wave 0: App QA/CI smoke on signed build
Wave 1: qa-android and qa-ios-internal
  -> Collect crash/login/offline sync evidence
  -> QA lead approves expansion request
Wave 2: pilot-field-ops
  -> Separate provider group assignment and notifications
  -> Observe install/support metrics
~~~

Các đợt dùng **cùng commit/artifact nếu platform/provider cho phép**, nhưng wave 2 phải có request/approval mới và kiểm artifact vẫn đúng/app still available. **Không tự động mở rộng theo số install thấp**: thiếu installs có thể do invitation expiry, UDID/signing, review chưa xong, không phải vì nhóm nhỏ.

### 27.1. Concurrency guard

- Một release request chỉ được apply một lần về mặt logic.
- Lock theo `(app, channel, artifact digest, assignment revision)` để tránh hai jobs trùng.
- Cạnh tranh giữa "revoke group" và "add group" cần ordering/owner policy.
- Không mutate approval sau khi signed; tạo request phiên bản mới.
- Group membership changes bởi admins ngoài pipeline cần re-check.
- Nếu build expired, không retry assignment vô hạn; tạo build mới theo policy.

## 28. Phân phối build không tự thay đổi môi trường dịch vụ

Một bản **staging** có thể được upload qua tài khoản App Store Connect/Firebase project đang có khả năng phân phối, nhưng vẫn phải kiểm:

| Thành phần | Android staging | iOS staging |
| --- | --- | --- |
| App identity | `com.example.fieldreports.staging` | `com.example.fieldreports.staging` |
| Backend URL | Staging API | Staging API |
| OAuth client/redirect | Staging registration | Staging registration |
| Push | FCM project / app ID staging | APNs topic staging + correct entitlement |
| Analytics | Staging stream/project | Staging stream/project |
| Local DB | Scoped staging package/tenant | Scoped staging bundle/account |
| Binary distribution | Firebase/Play testing | TestFlight or Ad Hoc/Firebase |
| Authorization | Backend owner/tenant ACL | Backend owner/tenant ACL |

**Không tự động chọn production backend** khi `TestFlight` có chữ "production" trong APNs entitlement, hoặc khi Play internal track dùng package ID production. Nếu muốn test prod API, cần mục đích/fixtures và approval riêng; không phát tình cờ cho nhiều testers.

### 28.1. Lưu offline qua updates

FieldReports tester có P-104 chưa đồng bộ. Khi update build trong cùng app identity, dữ liệu local cần được migrate an toàn; nếu đổi signing cert/package/bundle ID hoặc uninstall, có thể mất draft. QA release note nên yêu cầu backup/export staging draft nếu phù hợp; không khuyên uninstall vô điều kiện chỉ để cài nhanh.

## 29. Release notes, lời mời và truyền thông nội bộ

Một bản phân phối tốt nêu **ai được mời, điều gì cần kiểm và giới hạn** mà không gửi confidential data:

~~~text
Title: FieldReports QA build 1.4.0-rc.2
Audience: qa-android or qa-ios-internal (as approved)
Environment: STAGING; synthetic accounts only
Focus: create offline report, attach three synthetic images,
       reconnect and verify one P-104 server effect
Known issue: first iOS notification may need permission prompt
Feedback: approved internal issue tracker
Expiry: per provider TestFlight/Firebase policy
Safety: do not sign in with production customer accounts
~~~

Không gửi user access tokens, VPN passwords, Apple provisioning private material, signed binary download links rộng công khai hoặc ảnh R-104 nhạy cảm trong email/Slack. Nếu dùng public link trong một trường hợp được duyệt, nhóm owner phải hiểu rằng **link forwarding** có thể mở rộng recipients; data/signer controls vẫn bắt buộc.

### 29.1. "Email sent" không phải "tester installed"

Phân biệt các events: `INVITED`, `INVITATION_ACCEPTED`, `ELIGIBLE`, `BUILD_AVAILABLE`, `DOWNLOADED`, `INSTALLED` (nếu provider/instrumentation có evidence), `APP_OPENED`, `TEST_SUBMITTED`. Nếu provider chỉ báo downloaded, đừng tự nâng thành installed hoặc tested.

## 30. QA telemetry, phản hồi và tiêu chí mở rộng audience

Metrics nên tách theo platform, provider, build, audience wave và installation environment. Ví dụ:

- Provider upload success / processing duration / group association result.
- Invitation accepted rate, tester access failures, Ad Hoc UDID mismatch.
- App startup crashes/ANR, login failures, notification delivery.
- Backend HTTP 4xx/5xx theo staging app build và source.
- **Logical P-104 sync success** và số business effects, thay vì đếm HTTP attempts.
- Report data isolation: tester B/Y không thấy R-104 của A/X.
- Feedback issues theo severity, owner và reproduction evidence.
- Group member changes trước/sau release.

### 30.1. Gates mở đợt 2 (ví dụ, không phải tiêu chuẩn chung)

- Artifact identity, signature và environment đã verified.
- Qa groups đúng tuyệt đối; không có public link không được duyệt.
- Các critical E2E như login, offline report, upload, push pass theo thiết bị supported.
- Không có known token leak, cross-tenant access, double operation effects.
- QA lead/phạm vi pilot có approval rõ.
- Release notes/feedback contact và incident runbook sẵn.
- Nếu không đủ thiết bị/acceptance evidence, ghi `INCONCLUSIVE`, không tự gửi pilot.

**Tỷ lệ accept invite thấp không phải lý do tự động thêm người ngoài nhóm.** Trước khi mở rộng, xác minh email deliverability, Apple review, provisioning/UDID hoặc tester instructions.

## 31. Threat model và quyền riêng tư khi phân phối nội bộ

Phân phối nội bộ thường có **bảo vệ yếu hơn store production** ở mặt người dùng nhưng vẫn có khả năng chạm dữ liệu/credential thật nếu thiết kế sai. Lập threat model cho các điểm vào:

| Threat ID | Mối đe dọa | Trust boundary | Control cần thiết |
| --- | --- | --- | --- |
| **DIST-T01** | CI từ untrusted PR đọc signing key | Source/PR → protected runner | Protected secrets, least privilege, no untrusted code |
| **DIST-T02** | Group bị thay bằng `all-employees` | Release request → provider audience | Static allowlist, exact-set approval |
| **DIST-T03** | Public link bị forward ngoài tổ chức | Invite link → unintended recipients | Restrict links, email allowlist, expiry |
| **DIST-T04** | iOS IPA bị ký sai profile | Signing → device installation | Bundle ID, UDID/entitlement checks |
| **DIST-T05** | Staging APK gọi production API | App binary → backend | Packaged host check, server AuthN/AuthZ |
| **DIST-T06** | CI job upload nhầm app record | CI credential → provider app | App ID/bundle ID/record ID verification |
| **DIST-T07** | App cũ chưa gỡ vẫn có backend session | Tester removal → backend | Credential/session revocation by policy |
| **DIST-T08** | Tester list/email/UDID lộ trong logs | CI → logs/vendor | Redaction, access/retention limits |
| **DIST-T09** | Rerun tạo group rộng hơn | Retry → distribution assignment | Immutable audience, idempotency/readback |
| **DIST-T10** | Beta contains debug bypass | Test build → device/users | Safe test accounts, server authorization |
| **DIST-T11** | APNs push sai topic/env, rò đến users khác | Provider → device | Topic/token/env/account binding |
| **DIST-T12** | IAP sandbox cấp production entitlement | Store transaction → backend | Server-side signed transaction validation |

**Threat model là giả thuyết**, không khẳng định hệ thống hiện có những lỗi này. Mỗi record cần owner, severity, entry point, applicable platform và test evidence.

### 31.1. Tester email và UDID là dữ liệu cần bảo vệ

- Tester email, device UDID, device model, group memberships có thể liên quan cá nhân; xác định purpose và retention.
- Không ghi danh sách email thô lên commit hoặc workflow logs, đặc biệt public repositories.
- Nếu lưu UDID trong secret manager, cấp access theo người quản trị provisioning cần dùng; không truyền qua chat không kiểm soát.
- Dùng group aliases thay vì vô số personal emails trong CI khi provider hỗ trợ; cần quản trị membership.
- Feedback screenshots/crash reports có thể chứa user data, tokens và location; yêu cầu synthetic accounts và redaction.
- Không gửi báo cáo chứa ảnh thật lên test build nếu trường hợp thử không yêu cầu.

### 31.2. Rủi ro tester nhận binary có logic đặc quyền

Một beta app có thể bật **debug menu**, proxy CA, verbose logs hoặc bypass feature flags. Không bao giờ cho phép debug flag trong client tự bỏ qua backend tenant/resource ACL. Staging R-104 chỉ được đọc khi server xác thực A/X; người B/Y không được đọc R-104 dù có "QA build". Client binary có thể bị phân tích; không nhúng Admin SDK, Apple .p8 keys hoặc production DB credentials.

## 32. Expiry, thu hồi và giới hạn năng lực của "revoke"

Bốn thao tác khác nhau cần audit:

1. **Remove assignment**: Gỡ quyền group truy cập build trên provider (nếu hỗ trợ).
2. **Expire/deactivate build**: Provider không cho cài/test build mới theo policy.
3. **Revoke tester invitation/membership**: Người dùng không được tiếp tục tải release qua group.
4. **Revoke backend credentials/feature access**: App đã cài không còn quyền đọc dữ liệu/tác động nghiệp vụ.

**Không có thao tác nào mặc nhiên uninstall mọi bản đã cài**; với một số kênh MDM, có remote uninstall capabilities theo chính sách thiết bị, nhưng không suy tính năng đó tồn tại cho TestFlight/Firebase hay device cá nhân.

| Channel | Thời hạn/thu hồi | Lưu ý |
| --- | --- | --- |
| TestFlight | Build test tối đa 90 ngày; Apple có thao tác expire/remove build | Remove group/expire không thay backend ACL |
| Firebase App Distribution | Build có thời hạn 150 ngày; invitation chờ chấp nhận 30 ngày | Remove tester có thể còn window truy cập; app đã cài vẫn tồn tại |
| Play Internal App Sharing | Link có hạn, mỗi link giới hạn downloads theo Play | Không phải cùng cơ chế opt-in của internal track |
| Play internal testing track | Eligibility theo tester list/opt-in và track | Cần kiểm app update state, không tự uninstall |
| iOS Ad Hoc | Profile UDID/cert/provisioning/device policy | Gỡ UDID khỏi profile mới không tự điều khiển binary cũ |
| MDM | Theo vendor/organization/device management | Có thể có managed app removal, không bảo đảm với device cá nhân |

### 32.1. Quy trình khẩn cấp nếu gửi nhầm group

- Tạm dừng notifications/link sharing và disable assignment khi provider hỗ trợ.
- Kiểm **effective audience**: ai đã được mời, ai accept, ai download/install nếu có evidence.
- Kiểm artifact chứa secrets, production host, logging, privacy leaks hay unsigned changes.
- Revoke affected backend tokens/test accounts hoặc server-side feature access nếu policy đòi.
- Rotate compromised signing/API credentials nếu thực sự lộ; không rotate bừa gây gián đoạn.
- Ghi incident ID, report owner, affected builds, data classification, timeline và corrective action.
- Không "xóa record" để che dấu; giữ audit theo retention/least privilege.

## 33. Troubleshooting: upload thành công nhưng tester vẫn không cài được

| Triệu chứng | Nguyên nhân có thể | Điều kiểm đầu tiên |
| --- | --- | --- |
| Android Firebase tester không thấy bản | Chưa accept invitation, sai group/app ID | Tester state, group alias, Firebase app selection |
| Firebase link hết hạn | Invitation hoặc direct URL đã expire | Provider release ID và loại link |
| Play internal track app không hiện | Tester chưa opt-in hoặc thiếu access/availability | Testing track list, account/Play store eligibility |
| IAS link không mở | Tester chưa bật sharing, link expired, giới hạn download | IAS settings và provider quota |
| Android update báo chữ ký khác | Signing key không tương thích | Package ID, actual certs, Play vs local signing |
| Android app cài rồi gọi prod | Flavor/app config sai | Packaged API host/Firebase/OAuth project |
| TestFlight internal không mời được email công ty | Không phải App Store Connect user được phép | Role/app access, chọn external nếu phù hợp |
| TestFlight internal build không gán external | Build đánh dấu Internal Only | Build eligibility; phải tạo upload phù hợp |
| TestFlight tester chưa tải được | Processing/review/invitation/OS issue | Build status, group assignment, invite acceptance |
| iOS Firebase Ad Hoc IPA không cài | UDID không nằm trong profile | Signed provisioning device list |
| iOS push TestFlight fail | Chọn APNs sandbox thay production, sai topic | Signed aps-environment/APNs response |
| IAP test bị charge | Play license tester setup hoặc flow không phải sandbox | Store account/config, dừng test và incident review |
| CI upload timeout | Provider đã nhận nhưng ACK mất | Query release/build, không reupload mù |
| App launch crash sau update | DB migrations/OS incompatibility | Crash diagnostics theo build và device |
| Nhóm QA rộng hơn dự định | Auto-distribution hoặc public link/membership drift | Readback groups, link settings, approvals |

**Đừng khuyên uninstall làm bước mặc định**: Tester có thể đang giữ R-104/P-104 local chưa sync. Nếu cần thử clean install, dùng device/test account có backup/fixture để không làm mất dữ liệu cần đối soát.

### 33.1. Đọc lỗi theo tầng

- **Build failure**: Compile/Gradle/Xcode/project settings.
- **Signing failure**: Certificate, profile, entitlements, package identity.
- **Upload failure**: CI authentication, provider app record, API rate limit.
- **Processing/review failure**: Provider readiness, TestFlight Beta Review.
- **Eligibility failure**: Wrong group, role, UDID, link or opt-in.
- **Install/update failure**: Device OS, signing continuity, storage restrictions.
- **Runtime failure**: Backend env, OAuth, push, DB migration, offline state.
- **Scope failure**: Unapproved tester group/party gained access — **security incident**, not mere QA inconvenience.

## 34. E2E kiểm chứng phân phối đúng nhóm

Một test thực sự phải đi từ trusted request tới **eligible tester** rồi xác nhận app kết nối đúng backend.

~~~mermaid
sequenceDiagram
    participant QA as Coordinator
    participant CI as Release CI
    participant PROV as Store/Firebase
    participant TEST as Approved Tester
    participant API as Staging API

    QA->>CI: Approve DIST-104 / qa-android
    CI->>CI: Build, verify SHA/signing/env
    CI->>PROV: Upload correct artifact
    PROV-->>CI: Provider build/release ID
    CI->>PROV: Assign qa-android only
    CI->>PROV: Read back groups, link access
    PROV-->>CI: Effective association
    PROV-->>TEST: Invitation/build available
    TEST->>PROV: Accept and install
    TEST->>API: Login staging test account A/X
    TEST->>API: Upload R-104 via P-104
    API-->>TEST: Canonical result / idempotent
    CI->>QA: Evidence of intended audience and QA results
~~~

### 34.1. Positive path (DIST-104)

1. Coordinator chọn **qa-android**, không chọn pilot.
2. CI build `stagingRelease` từ reviewed commit.
3. Verify app ID `com.example.fieldreports.staging`, signing, staging API host, Firebase project, manifest.
4. Firebase upload đúng app ID, assign `qa-android`.
5. Read back release group association, không public link; nếu provider chưa phản ánh, giữ trạng thái pending.
6. Tester thuộc nhóm accept invitation rồi tải/cài; có thể cần account/OS/policy tương ứng.
7. App login staging A/X, lưu R-104 và ba ảnh synthetic, tạo P-104, offline rồi resume.
8. Backend thấy đúng **một** logical business effect P-104; không có prod writes.
9. Test B/Y không xem R-104.
10. Lưu release audit và feedback; không kết luận all testers installed nếu không có evidence.

### 34.2. Negative path: recipient không được duyệt

- Request chứa `groups: ["qa-android","pilot-field-ops"]` dưới approval chỉ dành cho qa-android → **BLOCK**.
- Một thay đổi trong CI thay channel thành Play Internal App Sharing `anyone-with-link` → **BLOCK** nếu policy cấm.
- Truyền TestFlight Internal Only build vào external group → provider reject; **không fallback public**.
- Email tester thiếu App Store Connect role → xử lý eligibility, không tự thêm quyền App Store Connect để "cho chạy".
- iOS Ad Hoc tester chưa registered UDID → không thể cài; tạo device registration workflow khi được cho phép.
- GitHub Actions fork PR có secrets unavailable → fail/no distribution, không retry với developer key.
- Timeout upload/assign → reconcile provider state; giữ audience bất biến.

### 34.3. Phân biệt evidence từng bước

Một report mẫu nên giữ các mốc:

~~~text
REQUEST_APPROVED
ARTIFACT_BUILT
ARTIFACT_VERIFIED
PROVIDER_UPLOAD_ACCEPTED
BUILD_PROCESSING
BUILD_ELIGIBLE
AUDIENCE_ASSOCIATION_VERIFIED
INVITES_ISSUED
TESTER_ACCEPTED (if reported)
TESTER_DOWNLOADED (if reported)
INSTALL_VERIFIED (only with valid evidence)
QA_TEST_RESULT_PASS / FAIL / INCONCLUSIVE
~~~

**Trạng thái không phải lúc nào cũng tuyến tính**: Provider có thể xử lý/review lâu, một tester đã được mời trước đó, hoặc chỉ cung cấp event download. Không bịa state `INSTALLED` nếu provider không cho bằng chứng. Cần tạo event model phù hợp API provider.

## 35. Postmortem giả định: qa-ios-internal thành external public link

**Tình huống giả định:** Một bản FieldReports staging intended chỉ cho 18 internal QA testers, nhưng CI job gặp lỗi gán TestFlight internal group và fallback sang TestFlight external public link. Một số người không được duyệt nhận link và tải beta. Backend test account có một debug endpoint không kiểm resource ACL đúng.

### 35.1. Kết quả cần phân loại

| Dấu hiệu | Kết luận hợp lệ |
| --- | --- |
| Upload IPA success | Binary đã được provider nhận, chưa nói phạm vi |
| App bundle ID là staging | Identity staging, nhưng chưa đảm bảo backend isolation |
| Internal group association fail | Quy trình chưa đạt yêu cầu |
| External public link được tạo | **Sai audience policy** |
| Một số người đã download | Có access ngoài dự kiến, phải xác định ảnh hưởng |
| App đã cài | Không tự biết từ link click nếu không có evidence |
| Debug endpoint thiếu AuthZ | Bảo mật backend có thể bị ảnh hưởng, cần kiểm scope |
| Không thấy record prod bị đọc | Chưa chứng minh an toàn nếu logs/telemetry thiếu |
| Xóa public link | Hạn chế tải tiếp, **không tự gỡ app đã cài** |

### 35.2. Root causes và corrective actions

1. Policy coi **"internal"** chỉ là tên nhóm, không phân biệt Apple internal vs external tester type.
2. CI có fallback **expand privileges** khi group assignment fail.
3. Không có final readback `allowedGroups == observedGroups` và public-link setting.
4. Approval không gắn vào **app/build/digest/audience**, chỉ ghi "approve beta".
5. Release job dùng App Store Connect role quá rộng, có quyền bật public link.
6. Backend staging có debug endpoint thiếu ACL, tăng tác động từ audience leak.

**Khắc phục:** Stop external link/association theo provider, chặn server unsafe access, rà log/PII theo policy, thu hồi credentials khi cần, sửa endpoint AuthZ, khóa CI allowlist và exact group verification, phân quyền upload/assignment tách biệt khi có thể. Add regression test tái hiện lỗi fallback. Báo cáo đúng ảnh hưởng thực tế, không tự suy mọi tester bị lộ dữ liệu hay không ai bị lộ.

**Bài học:** Distribution automation là **quy trình cấp quyền có thể kiểm toán**, không chỉ là CI upload. Khi kênh nội bộ thất bại, phản ứng đúng là **fail closed và yêu cầu xử lý**, không tìm con đường công khai hơn để đạt tỷ lệ cài đặt.

## 36. Ma trận 100 ca kiểm thử phân phối có kiểm soát — REL001–REL100

**REL001–REL100 là các test cases đề xuất, không phải kết quả đã thực thi.** Chỉ dùng artifact test, tester accounts/devices có quyền và backend staging/synthetic data. Mỗi test cần có channel/identity, provider app ID, requested groups, actual groups, approval, expected output, observed output và redacted evidence. Không chạy destructive hoặc phát đến nhóm thật không được phép.

### 36.1. Policy, audience và phân biệt kênh — REL001–REL020

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **REL001** | Request chỉ cho qa-android | Final audience đúng qa-android |
| **REL002** | Request chỉ cho qa-ios-internal | Final group chỉ internal QA |
| **REL003** | Request thêm pilot khi chưa duyệt | BLOCK trước provider call |
| **REL004** | Group alias không tồn tại | Fail closed, không tự tạo public link |
| **REL005** | Group alias tồn tại nhưng thuộc app khác | Reject cross-app assignment |
| **REL006** | Nhóm đổi membership sau approval | Snapshot/reapproval rule được áp |
| **REL007** | Workflow rerun cùng requestId | Không tăng audience hoặc tạo release ngoài ý |
| **REL008** | Request đổi artifact digest sau approval | Approval invalid; BLOCK |
| **REL009** | Request đổi appId/bundleId | Reapprove and verify |
| **REL010** | Request đổi STAGING thành PROD | BLOCK theo scope |
| **REL011** | Request nhóm public link thay email allowlist | BLOCK nếu policy internal-only |
| **REL012** | Alias "internal" là group external | Provider group type được verify |
| **REL013** | Coordinator không có release role | Reject request/approval |
| **REL014** | Viewer của audit cố assign group | Least privilege deny |
| **REL015** | Hai waves có group sets khác | Approval/assignment revision riêng |
| **REL016** | Nhóm đủ 20 testers nhưng capacity provider 10 | Eligibility/capacity check fail |
| **REL017** | TestFlight build Internal Only vào external group | Không được assign |
| **REL018** | Play IAS link có anyone-with-link enabled | Security policy đánh scope risk |
| **REL019** | Play internal track bị coi là IAS | Contract/channel validator fail |
| **REL020** | QA build được cài nhưng user B/Y đọc R-104 | Backend ACL deny, không cấp quyền từ tester status |

### 36.2. Android Play/Firebase/install — REL021–REL040

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **REL021** | `stagingRelease` artifact được build | applicationId staging, non-debuggable |
| **REL022** | Build `prodRelease` bị chọn trong QA request | BLOCK |
| **REL023** | BuildConfig API host là production | BLOCK dù launcher có chữ STAGING |
| **REL024** | Firebase Android project/app ID production bị chọn | BLOCK |
| **REL025** | Firebase App Distribution groups=qa-android | Upload và readback đúng group |
| **REL026** | Firebase group alias typo | Không fallback thêm every tester |
| **REL027** | Firebase direct signed download URL đã hết hạn | Link expired xử lý, không mở public bucket |
| **REL028** | Firebase invitation chưa accepted sau 30 ngày | Reinvite theo policy, không báo installed |
| **REL029** | Firebase build >150 ngày | Không coi là available; tạo bản mới |
| **REL030** | Firebase tester bị remove | No future eligibility theo provider; server access riêng |
| **REL031** | Play internal track list đủ 100 tester | Giới hạn provider được xử lý |
| **REL032** | Play internal track tester chưa opt-in | Chưa coi eligible/installed |
| **REL033** | Internal App Sharing mỗi link vượt 100 downloads | Quota link được phát hiện; không mở không kiểm soát |
| **REL034** | IAS link forward ngoài nhóm | Security alert/blocked nếu scope policy yêu cầu |
| **REL035** | Android staging APK signing key không tương thích installed app | Update failure được phân loại đúng |
| **REL036** | Android tester giữ offline draft trước update | Không tự yêu cầu uninstall mất dữ liệu |
| **REL037** | Android QA build có debug backdoor | Release policy BLOCK |
| **REL038** | Play Billing tester không thuộc license testing | Không giả IAP miễn phí; stop/handle đúng |
| **REL039** | App Links OAuth SHA không khớp signer | Detect/configure đúng certificate |
| **REL040** | MDM device không được phép cài sideload | Hướng dẫn authorized channel, không bypass policy |

### 36.3. iOS TestFlight/Ad Hoc/APNs/IAP — REL041–REL060

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **REL041** | Staging scheme Archive chọn ProdRelease | IPA inspection gate BLOCK |
| **REL042** | Staging bundle ID khác approved ID | BLOCK |
| **REL043** | Internal tester email không thuộc App Store Connect | Không tự cấp internal role |
| **REL044** | TestFlight internal group có đúng registered team users | Tester eligibility verified |
| **REL045** | Build do Xcode Cloud tạo, chỉ bật auto internal group | Detect need manual association theo provider |
| **REL046** | Internal Only build gắn external group | Provider/policy reject |
| **REL047** | External group được tạo khi thiếu internal group prerequisite | Provider workflow handled |
| **REL048** | External first build cần beta review | WAITING_REVIEW, không báo ready |
| **REL049** | TestFlight public link bật không được duyệt | BLOCK/audit incident |
| **REL050** | TestFlight internal 100 tester cap | Respect provider limit |
| **REL051** | TestFlight external 10000 tester cap | Respect provider limit |
| **REL052** | TestFlight build hết 90 ngày | Expiry tracked, need new build |
| **REL053** | Upload build nhận HTTP success nhưng đang processing | WAITING_PROVIDER, không báo installed |
| **REL054** | App Store Connect API group linkage trả 204 | Readback group IDs, không suy installed |
| **REL055** | API key app access không đúng scope | Deny/permission failure, no fallback public |
| **REL056** | Ad Hoc tester UDID không có trong provisioning | Installation expected fail |
| **REL057** | Firebase iOS nhóm có email nhưng profile thiếu device | Không coi đã đủ điều kiện cài |
| **REL058** | TestFlight app push tới APNs sandbox | Test delivery fails; correct endpoint |
| **REL059** | TestFlight IAP sandbox cấp prod entitlement | Backend policy BLOCK |
| **REL060** | iOS app share App Group/Keychain data với production sai policy | Signed entitlement gate BLOCK |

### 36.4. CI, secrets, provenance, idempotency — REL061–REL080

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **REL061** | Fork PR truy cập distribution secret | Deny |
| **REL062** | Untrusted script chạy trong protected release job | Code review/secret boundary gate |
| **REL063** | Release approval cho commit cũ, job dùng commit mới | BLOCK |
| **REL064** | Artifact SHA khác approved digest | BLOCK |
| **REL065** | Android artifact signer khác expected | BLOCK |
| **REL066** | iOS signed entitlements khác expected | BLOCK |
| **REL067** | CI public log chứa Apple .p8/JWT | Security incident; redact/revoke as appropriate |
| **REL068** | Firebase Admin service private key nhúng APK | BLOCK |
| **REL069** | Runner không có macOS/Xcode signing context | Correct infra error, no fake upload |
| **REL070** | Protected GitHub environment chưa có reviewers policy | Release gate configuration issue |
| **REL071** | Provider upload timeout sau commit | Query provider state before retry |
| **REL072** | Hai jobs cùng gán nhóm cho một build | Concurrency/idempotency protect |
| **REL073** | Retry tự chuyển TestFlight internal sang external | BLOCK |
| **REL074** | Provider returns wrong app record | BLOCK, never assign |
| **REL075** | Provider group IDs ngoài allowlist | Exact-set verification FAIL |
| **REL076** | Build processed nhưng chưa ready | Bounded polling, pending state |
| **REL077** | Provider rate limit 429 | Backoff/retry, audience unchanged |
| **REL078** | Link download copy vào public CI log | Leak detection/rotation/expiry policy |
| **REL079** | Testers list/UDID xuất hiện trong artifact public | Privacy gate fail |
| **REL080** | Rerun upload same version/digest | Provider-specific reconcile, no duplicate unintended release |

### 36.5. Vận hành, bảo mật, lỗi và khôi phục — REL081–REL100

| Mã | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **REL081** | Tester invitation sent nhưng chưa accepted | Status INVITED, không INSTALLED |
| **REL082** | Provider có download event nhưng không biết install | Không nâng cấp trạng thái giả |
| **REL083** | App đã cài sau khi tester bị remove | Backend access vẫn phải có policy revocation |
| **REL084** | Xóa group từ build khi một nhóm khác đang test hợp lệ | Incident/approval trước destructive remediation |
| **REL085** | Build expired nhưng R-104 còn local | Có data recovery/QA re-enrollment policy |
| **REL086** | QA app nhận push sai APNs topic/account | Correct binding/ACL, no cross-user |
| **REL087** | B/Y login cùng staging device sau A/X | Không xem R-104/attachment A |
| **REL088** | A/X gửi P-104 sau process death | Same logical ID, one backend effect |
| **REL089** | Backend staging mất ACK sau commit | Reconcile, không double upload |
| **REL090** | QA build gửi P-104 sang production API | BLOCK/incident, no prod write |
| **REL091** | QA report screenshot chứa token thật | Redaction/privacy failure |
| **REL092** | Wave 1 crash rates cao | Không tự mở rộng wave 2 |
| **REL093** | Pilot request chưa phê duyệt | No pilot assignment |
| **REL094** | Tester group drift tạo effective audience rộng | Detect/reapproval according to policy |
| **REL095** | Apple Beta Review bị trì hoãn | Pending, không tự chuyển public alternative |
| **REL096** | CI báo success khi provider readback thiếu group | False-positive test FAIL |
| **REL097** | 1 flaky security test fail rồi rerun pass | Giữ failure evidence/triage |
| **REL098** | Physical iOS device không có để test Ad Hoc install | INCONCLUSIVE, không PASS |
| **REL099** | Public link sai nhóm dẫn tới data leak | Incident BLOCK, server-side revoke |
| **REL100** | Correct artifact + group + eligibility + QA evidence | PASS theo release policy |

### 36.6. Khuôn mẫu báo cáo mỗi ca

~~~text
Case ID: RELxxx
Distribution request ID / approval ID:
Approved environment, app ID, channel and groups:
Source commit and artifact SHA-256:
Provider Firebase/Play/TestFlight app and release/build IDs:
Effective observed group IDs and link settings:
Tester/provider eligibility and invite status:
Device and OS, signature/provisioning when relevant:
Preconditions, synthetic QA fixture:
Expected result:
Observed provider and device behavior:
Server-side security/effect evidence:
Result: PASS | PRODUCT_FAILURE | TEST_FAILURE |
        PROVIDER_PENDING | INCONCLUSIVE | UNSUPPORTED | FLAKY
Redacted artifacts, owner, review date and release decision:
~~~

**Dựa trên bằng chứng:** Không lấy request/response mock làm proof provider đã mời người nhận. Không lấy lời mời được gửi làm evidence app đã cài. Không lấy app cài được làm evidence user có quyền với R-104. Những test phụ thuộc Apple/Google review, provisioned device hoặc CI account không sẵn phải ghi `INCONCLUSIVE` cho phần chưa thử; domain tests có thể PASS riêng.

## 37. Bài tập thực hành: tự động phân phối FieldReports đúng nhóm

### 37.1. Đề bài và dữ liệu giả định

Bạn phụ trách phát hành **FieldReports** trên Android và iOS. Nhóm vừa hoàn thành bản **1.4.0-rc.2** từ một **source commit đã được review**. Hai binaries đều kết nối **STAGING**, chỉ dùng synthetic accounts và không có quyền ghi dữ liệu production.

Thông tin đã được kiểm/định nghĩa:

| Thuộc tính | Android | iOS |
| --- | --- | --- |
| Build | `stagingRelease` | Archive scheme `FieldReports-Staging`, config `StagingRelease` |
| App ID | `com.example.fieldreports.staging` | `com.example.fieldreports.staging` |
| Artifact | Signed staging APK | TestFlight-eligible signed staging build |
| API | `api.staging.example.invalid` | `api.staging.example.invalid` |
| Release candidate | `1.4.0-rc.2` | `1.4.0-rc.2` |
| Kênh wave 1 | Firebase App Distribution | TestFlight Internal |
| Approved group | `qa-android` | `qa-ios-internal` |
| Tester count | 18 testers | 12 App Store Connect internal testers |
| Approval | QA Lead approves DIST-104 | Same approval scoped to iOS artifact/group |
| Dataset | R-104, three synthetic images, P-104 | Same synthetic scenario, riêng app/device state |

**Không có quyền tự phát wave 2**. Nhóm **pilot-field-ops** có thêm **24 người** chưa thuộc hai nhóm QA: **14 Android** và **10 iOS**. Mười người iOS pilot **không có quyền App Store Connect**, nhưng có thể đủ điều kiện TestFlight external nếu được duyệt. Nhóm pilot chỉ được phát sau khi QA pass và có **DIST-105** approval riêng.

**Giả định số người thuộc các nhóm không trùng nhau** để làm bài tính phạm vi. Số liệu là **fixture thực hành**, không phải hạn ngạch của provider hay user data thật.

### 37.2. Năm tình huống cần giải quyết

**S1 — Nhầm phạm vi:** Release coordinator yêu cầu qa-android, nhưng script đọc biến `TESTER_GROUP=all-testers` từ một pull request chưa review.

**S2 — iOS eligibility:** Script tạo TestFlight Internal Only build rồi muốn mời 10 iOS pilot chưa có App Store Connect role, vì tất cả đều là nhân viên.

**S3 — Firebase retry:** Firebase upload đã nhận APK nhưng CI timeout trước khi nhận response, job rerun với cùng artifact digest và requestId.

**S4 — Signing/UDID:** Một QA iPhone đăng ký trong Firebase App Distribution group nhưng không nằm trong Ad Hoc provisioning profile; team muốn phát IPA trực tiếp thay TestFlight.

**S5 — Retention/revocation:** Tester nghỉ việc đã bị xóa khỏi TestFlight/Firebase groups nhưng trên điện thoại còn bản staging có thể mở tài khoản cũ; app có R-104 local và một pending operation P-104.

### 37.3. Hai mươi lăm nhiệm vụ

1. Giải thích **phạm vi theo app, environment, channel, audience và quyền**, khác nhau ở chỗ nào.
2. Tính tổng tester wave 1 trên Android/iOS, theo giả định không trùng người.
3. Tính số tester thêm wave 2 và tổng sau wave 2; tách theo nền tảng.
4. So sánh Play Internal Testing, Internal App Sharing và Firebase App Distribution Android, nêu đúng một use case mỗi kênh.
5. So sánh TestFlight Internal, External, iOS Ad Hoc và Firebase App Distribution iOS; nêu điều kiện tester/device.
6. Giải thích vì sao nhân viên không có App Store Connect account không mặc nhiên là TestFlight internal tester.
7. Thiết kế release request `DIST-104` có platform, channel, app ID, groups, environment, commit và approval.
8. Viết policy validation chỉ cho Android→Firebase qa-android, iOS→TestFlight internal qa-ios-internal; chặn S1.
9. Đề xuất chiến lược tạo `DIST-105` mở pilot với approval mới, không sửa lén DIST-104.
10. Giải thích S2, chọn kênh thích hợp cho 10 iOS pilot và nêu khả năng Beta App Review/capacity.
11. Thiết kế Android packaging verification cho applicationId, signing, backend host, Firebase project và debuggable flag.
12. Thiết kế iOS archive verification cho bundle ID, signing/provisioning, entitlements, `aps-environment` và API host.
13. Giải thích sự khác nhau giữa `stagingRelease`, `prodRelease`, Xcode scheme name và Archive configuration.
14. Viết skeleton GitHub Actions hoặc CI-equivalent có trusted trigger, build/check, approved environment, upload/assign, readback.
15. Chỉ ra cách bảo vệ Firebase credentials, Play publishing API access và Apple App Store Connect .p8 private key.
16. Thiết kế idempotent retry cho S3: query provider release/build trước khi reupload; giữ same digest/audience.
17. Thiết kế App Store Connect API flow để nối một eligible build ID với **approved betaGroup IDs** và kiểm kết quả.
18. Giải thích S4: vì sao Firebase group membership không đủ để cài Ad Hoc IPA trên iPhone.
19. Phân biệt **TestFlight APNs production** và **TestFlight StoreKit sandbox**; chúng có buộc backend dùng production không?
20. Thiết kế audit record chứa expected và observed app ID/group IDs, approval, artifact hash, provider ID và install evidence nếu có.
21. Thiết kế emergency response cho S5: remove beta access, revoke backend auth, giữ policy về offline draft/retention.
22. Chọn ít nhất **40 ca REL001–REL100** thuộc đủ nhóm policy/Android/iOS/CI/operational, nêu test oracle.
23. Thiết kế workflow với `PROVIDER_PENDING`/`AUDIENCE_VERIFIED`/`INSTALLED_VERIFIED` và khi nào không được chuyển trạng thái.
24. Đề xuất gates từ wave 1 tới wave 2: QA E2E, lỗi crash/login, backend ACL, no production writes, approval.
25. Viết một postmortem ngắn cho S1 hoặc S2 với **bằng chứng có**, **bằng chứng thiếu**, cách xử lý và một regression test.

### 37.4. Khuôn mẫu bài nộp

~~~text
A. Desired audience and channel
  RequestId, owner, env, platform, app identity
  Exact approved groups and membership assumptions

B. Artifact and security checks
  Build variant/scheme, signer, bundle/package identity
  API/Firebase/entitlements, digest, data/secrets policy

C. Automation and provider operations
  Trusted CI, approval bound to digest
  Provider upload, assign, readback, retry/reconcile
  Provider-specific role/eligibility constraints

D. Test plan
  Selected RELxxx with expected/observed outcomes
  Android/iOS provider, device and server layers

E. Risk and rollback
  Wrong-audience incident, revoke memberships
  Already-installed app and backend session response

F. Final verdict
  BLOCK | READY_FOR_INTERNAL_QA | PROVIDER_PENDING |
  AUDIENCE_VERIFIED | INCONCLUSIVE
  Reviewer and redacted evidence
~~~

### 37.5. Phần tự đối chiếu — xem sau khi tự làm

**Bài tính phạm vi:** Wave 1 gồm **18 Android + 12 iOS = 30 người**. Wave 2 thêm **14 Android + 10 iOS = 24 người**. Nếu không trùng người, sau hai wave có **32 Android + 22 iOS = 54 người**, trong đó iOS là **12 internal + 10 external** theo dữ kiện. **Không** đưa cả 22 người iOS vào internal group, vì 10 pilot không có App Store Connect role.

**Giới hạn provider:** 12 internal TestFlight testers thấp hơn giới hạn **100 internal**. 10 pilot iOS external thấp hơn **10.000 external**, nhưng còn beta review/eligibility và policy. Android Firebase group có cơ chế nhóm/teser riêng; **không được lấy** giới hạn 100 của Play internal testing áp thẳng vào Firebase. Nếu chọn Play internal track với 32 testers thì vẫn thấp hơn 100 theo thông tin hiện tại, nhưng đó là **lựa chọn channel mới cần approval**.

**S1:** `TESTER_GROUP=all-testers` từ untrusted PR không được coi approved. Trusted release policy phải cố định exact group set `qa-android`; đổi group yêu cầu DIST-105 và người duyệt. Cấp secrets cho PR chỉ để thử phân phối là sai trust boundary.

**S2:** Internal Only không thể mở external. Cần chọn TestFlight external build/channel phù hợp, có App Store Connect beta group đúng app, Beta App Review khi provider yêu cầu; không cố thêm 10 pilot thành App Store Connect users chỉ để vượt restriction.

**S3:** Upload timeout không chứng minh chưa upload. CI query Firebase release tương ứng app/version/digest/provider state, chỉ upload lại nếu thật sự cần; giữ exact audience và ghi attempts riêng. Không tuyên bố Firebase có idempotency key HTTP phổ quát.

**S4:** Ad Hoc IPA chỉ cài trên registered devices được provisioning profile liệt kê. Phải thu UDID với permission, đăng ký và rebuild/resign profile tương ứng; **Firebase distribution group không thay UDID/profile**. Nếu dùng TestFlight thì làm theo TestFlight distribution scheme thay vì Ad Hoc.

**S5:** Remove tester/invite/group có thể ngăn future downloads theo provider, không tự uninstall app đã cài. Revoke server session/account/feature access theo security policy; app local draft/outbox cần có data retention/recovery/secure-deletion plan, không tùy tiện xóa trước khi xác định quyền dữ liệu.

**TestFlight environment:** TestFlight-distributed app dùng APNs **production** để gửi push, **StoreKit sandbox** cho IAP; API host vẫn có thể là STAGING. Push topic/bundle ID/token và signed entitlements phải đúng.

**Provider success không đủ:** Chỉ khi build đúng identity, provider ready, exact groups được readback, link restrictions đúng thì mới ghi `AUDIENCE_VERIFIED`. Tester nhận lời mời có thể chưa cài. `INSTALLED_VERIFIED` chỉ có khi có bằng chứng đáng tin từ device/provider instrumentation; không suy từ HTTP 204 hoặc invitation email.

**Release wave 2:** Phải qua QA/incident gates và một approval mới gắn với exact pilot group set, provider channel và artifact digest. Nếu chỉ đạt 5/18 installs ở wave 1, không tự mở rộng để bù count; kiểm mời, availability, signing, device eligibility và QA results trước.

## 38. Checklist phân phối nội bộ có phạm vi trước khi bật CI job

**Checklist là công cụ kiểm soát, không phải giấy chứng nhận.** Mỗi mục PASS cần evidence và owner. Mục `NOT_APPLICABLE` phải có lý do; thiếu provider/device test thì `INCONCLUSIVE`, không tự ghi thành PASS.

### 38.1. Yêu cầu, audience và authorization

- [ ] Có request ID, release owner, ngày, source commit và mục đích test.
- [ ] Đã chọn **platform**, **app ID**, **environment**, **channel** và **exact group set**.
- [ ] Group aliases có mapping sang provider group IDs thuộc đúng app.
- [ ] Internal và external Tester types được phân biệt, nhất là TestFlight.
- [ ] Không suy "employee email" là App Store Connect internal account.
- [ ] Có release approval gắn artifact digest, group set và channel.
- [ ] Có policy giới hạn người có quyền approve/expand/revoke audience.
- [ ] Public links tắt mặc định nếu phạm vi chỉ là selected group.
- [ ] Group membership snapshot/dynamic policy được ghi rõ.
- [ ] Có procedure cho tester rời tổ chức hoặc bị thu hồi quyền.
- [ ] Có giới hạn audience size theo product policy.
- [ ] Provider quotas/caps được kiểm theo kênh hiện tại.
- [ ] Nếu group không tồn tại, pipeline không tự tạo group rộng hơn.
- [ ] Nếu channel không khả dụng, pipeline **không tự fallback public**.
- [ ] Scope expansion tạo request/approval revision mới, không mutate approval cũ.
- [ ] Chọn **exact equality** hay subset đúng với authorization requirements.
- [ ] Tester được cài app không được coi là có backend authorization.

### 38.2. Android build/signing/provider

- [ ] Pipeline gọi đúng variant, ví dụ `assembleStagingRelease`.
- [ ] `stagingRelease` khác `prodRelease`, không chỉ đổi tên file.
- [ ] Package/applicationId đúng environment và app record.
- [ ] Signing certificate phù hợp kênh và update-in-place.
- [ ] Debuggable/test backdoors không bị đưa vào release.
- [ ] API host, OAuth client, Firebase project ID đã kiểm từ artifact.
- [ ] Google Services config đúng flavor/package.
- [ ] App Links/Play registration/cert SHA được kiểm theo signing channel.
- [ ] Play internal testing track đã có tester list/opt-in setup đúng.
- [ ] Internal testing không bị nhầm với Internal App Sharing.
- [ ] IAS nếu được dùng có giới hạn link/access/expiry phù hợp.
- [ ] IAS anyone-with-link bị cấm nếu policy chỉ selected testers.
- [ ] Firebase `appdistribution:distribute` đúng Firebase app ID.
- [ ] Firebase group aliases và tester invitations được kiểm readback.
- [ ] Firebase build/invitation expiration đã vào release calendar.
- [ ] Android tester install/update tests không làm mất offline drafts.
- [ ] Play license testers được thiết lập riêng khi cần billing sandbox.
- [ ] Không dùng một signer dễ lộ thay key production.
- [ ] Managed devices/MDM distribution theo company policy, không sideload trái phép.
- [ ] Nếu Firebase direct download URI có thời hạn, không quảng bá như permalink.

### 38.3. iOS TestFlight và eligibility

- [ ] Xcode shared scheme, Archive config, target/bundle ID đúng.
- [ ] Signed IPA/xcarchive Info.plist và entitlements được trích/verify.
- [ ] TestFlight Internal Only build chỉ gán internal groups.
- [ ] Internal testers là App Store Connect users có quyền app phù hợp.
- [ ] Đã kiểm giới hạn tối đa internal TestFlight testers hiện hành.
- [ ] External beta group được tạo với đúng app và prerequisites.
- [ ] External testers được cho phép theo email allowlist/criteria phù hợp.
- [ ] Public beta link chỉ bật khi explicitly approved.
- [ ] Beta App Review/processing được track, không tự suy ready.
- [ ] Build được gán đúng betaGroup IDs trên App Store Connect.
- [ ] Group association sau POST đã được readback.
- [ ] Xcode Cloud internal build auto-distribution assumptions được kiểm.
- [ ] TestFlight build 90-day availability được theo dõi.
- [ ] TestFlight APNs topic/entitlement/production endpoint được kiểm.
- [ ] TestFlight StoreKit transactions được xử lý sandbox phía backend.
- [ ] OAuth/Universal Links registration khớp bundle ID và associated domains.
- [ ] App Groups và Keychain access groups không chéo staging/prod.
- [ ] Build không có khách hàng production secrets/raw test PII.
- [ ] Feedback/crash reports có redaction/access policy.

### 38.4. iOS Ad Hoc, Firebase và thiết bị doanh nghiệp

- [ ] Nếu dùng Ad Hoc, mọi tester device UDID đã đăng ký hợp lệ.
- [ ] Provisioning profile liệt kê các thiết bị được phép.
- [ ] IPA ký với profile/certificate/Bundle ID đúng.
- [ ] Firebase iOS tester group không bị coi là thay Apple device registration.
- [ ] Nếu thêm UDID, profile/build được regenerate và redistribute khi cần.
- [ ] Tài liệu giới hạn Apple developer registered devices được xem theo membership.
- [ ] Tester đã đồng ý cung cấp UDID và có retention/privacy policy.
- [ ] Apple Developer Enterprise Program không được giả là có sẵn.
- [ ] Enterprise/MDM distribution tuân provider eligibility và organization scope.
- [ ] Device removal/uninstall policy theo khả năng thực, không hứa chung.
- [ ] Có alternative TestFlight external khi người dùng không phải internal tester.
- [ ] Chọn Ad Hoc/Firebase với lý do, không dùng làm fallback công khai khi TestFlight lỗi.

### 38.5. CI triggers, supply chain và secrets

- [ ] Untrusted PR có sandbox build/test, không được publishing credentials.
- [ ] Protected release request từ reviewed commit/tag/authorized trigger.
- [ ] Toolchain, Gradle, Xcode, dependencies/actions pin theo policy.
- [ ] Artifact digest được tính sau build, verify trước provider upload.
- [ ] GitHub deployment environment rules/required reviewers **thực sự enabled** nếu dựa vào.
- [ ] CI publish identity có least privilege theo app/channel.
- [ ] Firebase/Google/Apple secrets không bị log, artifact hóa hay đưa vào mobile binary.
- [ ] App Store Connect private .p8 key không nằm trong repository.
- [ ] Dùng workload identity/short-lived credential khi provider/toolchain hỗ trợ.
- [ ] Không có CI path tự tạo external public beta link từ untrusted input.
- [ ] Concurrent jobs được serialize hoặc reconciled theo provider release ID.
- [ ] Retry giữ exact audience và artifact digest.
- [ ] Không giả provider có idempotency API giống nhau.
- [ ] Provider 429/transient errors có bounded backoff/timeout.
- [ ] Provider processing/review được mô tả bằng pending state.
- [ ] Có release provenance: commit, runner identity, signer, digest, provider record.
- [ ] Read-after-write xác nhận đúng app/build/groups/link settings.
- [ ] Unexpected group association dẫn tới incident/rollback policy, không báo success.
- [ ] Logs/test artifacts không có tester email list/UDID thô trái policy.

### 38.6. QA, telemetry và data security

- [ ] Release notes ghi staging/synthetic data và test objectives.
- [ ] Không gửi raw tokens, secrets, photos hoặc precise location trong invites.
- [ ] Tester feedback có issue tracker, owner và severity process.
- [ ] Không nhầm invitation sent với accepted, downloaded hoặc installed.
- [ ] Khi thiếu installed evidence, trạng thái được ghi INCONCLUSIVE/UNKNOWN.
- [ ] QA E2E kiểm startup/login/offline upload P-104 trên app version mới.
- [ ] Backend không ghi production effects từ staging build.
- [ ] A/X báo cáo R-104 và B/Y không có quyền cross-tenant.
- [ ] Server-side idempotency ngăn duplicate P-104 khi ACK lost.
- [ ] Push app topic/environment/token binding đúng.
- [ ] Không cho tester status tự cấp quyền API/ACL.
- [ ] Chống app-update mất local draft do đổi app ID/signature/uninstall.
- [ ] Monitoring phân biệt cohort/build/platform/channel/environment.
- [ ] Không tự mở wave 2 khi crash/login/ACL/push chưa đạt.
- [ ] Tester removal và backend session revocation được xử lý riêng.
- [ ] Incident plan có chủ xử lý wrong-audience/public-link exposure.
- [ ] Beta binary đã cài có thể tiếp tục tồn tại sau khi revoke/expire.
- [ ] Doanh nghiệp có policy lưu giữ tester/UDID/feedback.
- [ ] QA cũng cần thiết bị thật/OS support đối với signing/APNs/Ad Hoc.

### 38.7. Verdict trước phân phối

- [ ] Có test evidence cho ít nhất những critical RELxxx phù hợp kênh.
- [ ] Provider build state đã ready/eligible; không chỉ upload accepted.
- [ ] Exact effective groups và public link settings được xác minh.
- [ ] Approval đúng người, đúng nhóm, đúng artifact SHA.
- [ ] Không phát hiện release credential leak, wrong signer hoặc wrong backend.
- [ ] No cross-tenant access hoặc production data write trái phép.
- [ ] Có plan xử lý installed beta sau expire/revoke.
- [ ] Những case chưa thử có owner, trạng thái và kế hoạch.
- [ ] Không giả SUCCESS khi tester chưa accept/install.
- [ ] Không chạy STEP 6 academic Content QA/refactor ở worker STEP 4.
- [ ] Kết luận cuối cùng phản ánh trạng thái thực: BLOCK / PROVIDER_PENDING / AUDIENCE_VERIFIED / TESTED / INCONCLUSIVE.

## 39. Tài liệu tham khảo chính thức và nguồn triển khai

Các giới hạn nhóm tester, thời hạn beta build, quyền App Store Connect, điều kiện Play Console và Firebase App Distribution **có thể thay đổi theo nhà cung cấp, gói tài khoản và thời điểm**. Khi triển khai phải kiểm tài liệu chính thức hiện hành và quyền của tổ chức. Những code/CLI/JSON trong bài là ví dụ học thuật **chưa được thực thi hoặc phát hành thật**; không có bằng chứng CI, device install hoặc provider groups được xác minh từ một hệ thống thực trong bước soạn bài.

### 39.1. Android, Play và distribution policy

1. [Google Play Console — Set up an open, closed, or internal test](https://support.google.com/googleplay/android-developer/answer/9845334?hl=en).
2. [Google Play Console — Share app bundles and APKs internally](https://support.google.com/googleplay/android-developer/answer/9844679?hl=en).
3. [Android Developers — Configure build variants](https://developer.android.com/build/build-variants).
4. [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing).
5. [Android Developers — Publish your app](https://developer.android.com/studio/publish).
6. [Android Developers — Test Google Play Billing Library integration](https://developer.android.com/google/play/billing/test).
7. [Android Developers — Android App Links](https://developer.android.com/training/app-links).
8. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
9. [Android Enterprise — Developers](https://developers.google.com/android/management).
10. [Android Enterprise — Managed Google Play](https://www.android.com/enterprise/management/).
11. [Android Developers — Android App Bundles](https://developer.android.com/guide/app-bundle).
12. [Android Developers — Application ID](https://developer.android.com/build/configure-app-module#set-application-id).
13. [Android Developers — Manifest merging](https://developer.android.com/build/manage-manifests).
14. [Android Developers — Network Security Configuration](https://developer.android.com/privacy-and-security/security-config).
15. [Google Play Console — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348).

### 39.2. Firebase App Distribution, FCM và môi trường

16. [Firebase — Distribute Android apps using Gradle](https://firebase.google.com/docs/app-distribution/android/distribute-gradle).
17. [Firebase — Distribute Android apps using CLI](https://firebase.google.com/docs/app-distribution/android/distribute-cli).
18. [Firebase — Set up as Android App Distribution tester](https://firebase.google.com/docs/app-distribution/android/set-up-tester).
19. [Firebase — Distribute iOS apps using CLI](https://firebase.google.com/docs/app-distribution/ios/distribute-cli).
20. [Firebase — Distribute iOS apps using console](https://firebase.google.com/docs/app-distribution/ios/distribute-console).
21. [Firebase — Register additional iOS devices](https://firebase.google.com/docs/app-distribution/register-additional-devices).
22. [Firebase — Manage testers and groups](https://firebase.google.com/docs/app-distribution/manage-testers).
23. [Firebase — App Distribution documentation](https://firebase.google.com/docs/app-distribution).
24. [Firebase — Add Firebase to your Android project](https://firebase.google.com/docs/android/setup).
25. [Firebase — Add Firebase to your Apple project](https://firebase.google.com/docs/ios/setup).
26. [Google — Google Services Gradle plugin](https://developers.google.com/android/guides/google-services-plugin).
27. [Firebase — Configure multiple projects](https://firebase.google.com/docs/projects/multiprojects).
28. [Firebase — Cloud Messaging](https://firebase.google.com/docs/cloud-messaging).
29. [Firebase — Crashlytics](https://firebase.google.com/docs/crashlytics).
30. [Firebase — Remote Config](https://firebase.google.com/docs/remote-config).

### 39.3. Apple TestFlight, App Store Connect, UDID, APNs

31. [Apple Developer — TestFlight](https://developer.apple.com/testflight/).
32. [Apple App Store Connect — Add internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/).
33. [Apple App Store Connect — Invite external testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/invite-external-testers).
34. [Apple App Store Connect — TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/).
35. [Apple App Store Connect — Add testers to builds](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-testers-to-builds/).
36. [Apple App Store Connect — Stop testing a build](https://developer.apple.com/help/app-store-connect/test-a-beta-version/stop-testing-a-build/).
37. [Apple App Store Connect API — Beta Groups](https://developer.apple.com/documentation/appstoreconnectapi/beta-groups).
38. [Apple App Store Connect API — Add access for beta groups to a build](https://developer.apple.com/documentation/appstoreconnectapi/post-v1-builds-_id_-relationships-betagroups).
39. [Apple Xcode — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).
40. [Apple Developer Account — Devices overview](https://developer.apple.com/help/account/devices/devices-overview).
41. [Apple Xcode — Distributing your app to registered devices](https://developer.apple.com/documentation/xcode/distributing-your-app-to-registered-devices).
42. [Apple Xcode — Manage code signing](https://developer.apple.com/documentation/xcode/managing-code-signing).
43. [Apple — App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi).
44. [Apple App Store Connect — Role permissions](https://developer.apple.com/help/app-store-connect/reference/role-permissions).
45. [Apple — Establishing a connection to APNs](https://developer.apple.com/documentation/usernotifications/establishing-a-connection-to-apns).
46. [Apple — Testing In-App Purchases with sandbox](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox).
47. [Apple — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi).

### 39.4. CI/CD, credentials, audit và security

48. [GitHub Actions — Managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).
49. [GitHub Actions — Reviewing deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments).
50. [GitHub Actions — OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect).
51. [GitHub Actions — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations).
52. [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).
53. [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).
54. [Google Cloud — Service-account key management best practices](https://cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys).
55. [OWASP — Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
56. [OWASP — Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
57. [OWASP API Security — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).
58. [NIST — Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf).
59. [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/).
60. [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).

## 40. Mười bốn bất biến và kết luận

**I01 — Scope phải là dữ liệu có thể so sánh.** App, environment, channel, exact group IDs, artifact digest và approval phải nằm trong release contract.

**I02 — Upload không phải phân phối.** Provider upload accepted khác build processed, associated with groups, tester eligible, downloaded, installed và tested.

**I03 — Người nhận có quyền cài không có quyền dữ liệu mặc nhiên.** Beta access không thay server authentication/authorization hoặc giới hạn tenant với R-104.

**I04 — Android internal testing, IAS và Firebase App Distribution khác nhau.** Track có tester eligibility khác link sharing, Firebase có groups/invitations/expiry riêng.

**I05 — TestFlight internal là quan hệ App Store Connect.** Nhân viên không có ASC role có thể cần external TestFlight hoặc kênh Ad Hoc phù hợp; Internal Only build không cho external testers.

**I06 — iOS Ad Hoc cần registered UDID và provisioning hợp lệ.** Firebase group không làm iPhone tự cài được một IPA thiếu device UDID.

**I07 — APNs và StoreKit là hai môi trường độc lập.** TestFlight thường dùng APNs production và IAP sandbox; staging backend vẫn là staging.

**I08 — Signing, app identity và backend config cần verify từ binary.** Tên scheme, tên file APK hay icon STAGING không chứng minh đã chọn đúng app/Firebase/host.

**I09 — CI chỉ được dùng nhóm đã duyệt.** Untrusted PR, arbitrary group input hay automatic fallback to public link không có quyền tự mở phạm vi.

**I10 — Secrets chỉ ở protected publishing pipeline.** Apple .p8, Google service accounts, signing private keys và API tokens không thuộc app binary/logs.

**I11 — Retry phải bảo toàn ý định phân phối.** DIST-104 có một approved audience/artifact digest; provider-specific reconciliation không được thêm group mới.

**I12 — Read-after-write kiểm đúng nhóm, không suy từ HTTP success.** Một 204 từ Apple hoặc upload success Firebase chưa chứng minh tester đã cài.

**I13 — Hết hạn hoặc thu hồi không gỡ mọi binary đã cài.** Cần tách quyền tải beta khỏi backend sessions, dữ liệu local và device management policy.

**I14 — Phân phối thử nghiệm vẫn cần rollback và bằng chứng.** E2E Android/iOS, push, auth, offline idempotency, crash metrics, consent/UDID protection và incident response quyết định có mở rộng cohort hay không.

**Kết luận:** Tự động phân phối bản nội bộ có chất lượng không phải việc chạy một lệnh upload với danh sách email. Đó là một **workflow cấp quyền có bằng chứng**, bắt đầu bằng **source/CI đáng tin cậy**, kiểm artifact/signing/backend environment, chọn đúng **channel và nhóm đã được phê duyệt**, xử lý điều kiện provider/thiết bị, xác minh **effective audience** rồi mới thông báo và quan sát QA. Khi một bước thất bại, pipeline cần **fail closed**, không mở public link hoặc tự gửi cho nhóm lớn hơn để "cho xong".

Với FieldReports, DIST-104 chỉ được đưa Android `stagingRelease` đến qa-android và iOS staging TestFlight đến qa-ios-internal, không tới pilot-field-ops khi chưa có DIST-105. Tester vẫn cần đăng nhập tài khoản staging có quyền; B/Y không được đọc R-104, P-104 chỉ được commit một lần và backend production không được ghi bởi bản thử. **Bài học là tài liệu thiết kế/kiểm thử đề xuất**, không là xác nhận một bản beta đã được tải hay cài. Kết quả thực tế phải được chứng minh bằng provider IDs, exact group readback, artifact hashes, install/QA evidence và người chịu trách nhiệm release.
