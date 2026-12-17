# Rà soát quyền, SDK bên thứ ba và khai báo dữ liệu theo yêu cầu hiện hành

## 1. Một bản Android chạy tốt vẫn có thể không được phát hành

Ứng dụng Android có thể mở nhanh, lưu dữ liệu offline chính xác và đã tạo **Android App Bundle (AAB)** nhưng vẫn bị Google Play chặn hoặc yêu cầu giải trình vì:

- **Quyền truy cập quá rộng** xuất hiện trong manifest cuối, đôi khi do thư viện bên thứ ba tự khai báo.
- **SDK analytics/ads/crash reporting** truyền dữ liệu người dùng khỏi thiết bị mà nhóm phát triển chưa lập bản đồ, xin phép hoặc công bố.
- **Data safety form** ghi “không thu thập/chia sẻ” nhưng traffic thực tế của bản phát hành lại có dữ liệu định danh, thông tin ứng dụng hoặc bản nháp được tải lên.
- **Privacy policy, quyền xóa tài khoản và dữ liệu, disclosure/consent** không khớp hành vi app.
- **Permission Declaration Form, target API level hoặc chính sách Google Play** có điều kiện/kỳ hạn mới mà pipeline chưa đối chiếu.

**Thông điệp cốt lõi:** kiểm tra bản phát hành Android phải kết nối **tệp AAB thực tế → manifest đã merge → SDK/dependency graph → đường đi dữ liệu → khai báo Google Play → bằng chứng kiểm thử**. Một dấu kiểm trên Play Console không thay thế audit kỹ thuật; một bản build xanh cũng không xác nhận các khai báo quyền và dữ liệu là đúng.

Bài thuộc chương **Phát hành Android** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, về thiết kế, kiểm thử và phát hành ứng dụng native Android/iOS, SDK, vòng đời, quyền truy cập, offline storage, background work và đánh giá giải pháp đa nền tảng. Phạm vi bài này tập trung **Android và Google Play**, không áp chính sách Google Play như thể là biểu mẫu của App Store iOS. **SPECIAL_NOTE được giao rỗng; không có PRACTICE_CONTEXT bổ sung.** Tất cả ví dụ **FieldNotes**, SDKs, số liệu release gate và báo cáo mạng bên dưới đều là **dữ liệu tổng hợp để thực hành**, không phải kiểm tra đã chạy trên sản phẩm.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **Android platform permission**, **Google Play restricted-permission declaration**, **Data safety disclosure**, **privacy policy** và **runtime consent**.
2. Đọc **merged AndroidManifest** từ đúng release variant/AAB; truy nguồn permission được thêm bởi app/SDK và loại bỏ quyền không cần.
3. Chọn API **minimum-scope** như Android Photo Picker, Contacts Picker, Storage Access Framework hoặc system intent khi phù hợp.
4. Tạo **SBOM/SDK inventory** gồm direct, transitive, native và runtime-delivered dependencies; xét cấu hình SDK thực.
5. Phân loại **data collected, data shared, service-provider exception, optional/required, ephemeral, E2EE, encryption in transit**, theo định nghĩa Google Play.
6. Ánh xạ flow thành các **Data safety data types và purposes**, xác minh privacy policy, disclosure/consent, account/data deletion.
7. Theo dõi **yêu cầu đang có hiệu lực ngày 15/12/2026** và **thay đổi công bố nhưng chưa hiệu lực**, không áp nhầm quy định của tháng 1/2027.
8. Thiết kế **release gates, test matrix, negative tests, evidence manifest và incident remediation**.
9. Tính đúng bộ **smoke tests và kết luận GO/NO-GO** trong fixture độc lập.

## 2. Năm tầng kiểm soát, năm loại bằng chứng khác nhau

| Tầng | Câu hỏi | Evidence phù hợp | Điều nó không chứng minh |
|---|---|---|---|
| **Android OS permissions** | App yêu cầu quyền gì? Có được OS cấp không? | Final merged manifest, permission grant states, device tests | Dữ liệu có được gửi cho SDK/third party hay không. |
| **SDK and dependencies** | Code nào chạy trong app, dùng API/gửi mạng nào? | Locked dependency graph, AAB/SBOM, vendor docs, runtime traces | Vendor docs luôn khớp bản cấu hình/app version cụ thể. |
| **Data processing** | Dữ liệu nào ra khỏi thiết bị, đi đâu, ai dùng, giữ bao lâu? | Data-flow register, endpoints/logs được redacted, agreements | Permission dialog là disclosure đầy đủ về data sharing. |
| **Google Play declarations** | Quyền hạn chế và Data safety được khai đúng? | Play Console App content/permissions form/data safety form snapshots | Google đã chứng nhận mọi data flow là an toàn. |
| **Privacy & release governance** | User có quyền kiểm soát? Store text và app behavior nhất quán? | Privacy policy, consent/deletion tests, approvals, RC run IDs | Một checkbox Data safety thay thế các nghĩa vụ pháp lý khác. |

### 2.1. Tại sao permission và Data safety không thể suy ra nhau?

App có **INTERNET** nhưng chưa chắc truyền dữ liệu cá nhân; ngược lại SDK có thể gửi **installation ID/usage events** qua mạng dù không xin quyền nguy hiểm khi chạy. Dữ liệu được người dùng chọn bằng **Photo Picker** không đòi **READ_MEDIA_IMAGES**, nhưng ảnh vẫn là **Photos được collected** nếu app tải nó lên server. Mỗi tầng phải kiểm độc lập.

### 2.2. Một permission được khai báo nhưng không dùng vẫn là vấn đề

Play có thể kiểm restricted permissions từ artifact/manifest; Android OS biết app có khả năng yêu cầu quyền đó. Việc nhóm nói “source app không gọi API này” **không tự bỏ quyền do SDK merge vào**. Cần kiểm owner permission, sửa dependency/manifest và đánh giá policy.

### 2.3. Một SDK không khai permission vẫn có thể thu dữ liệu

SDK analytics có thể dùng **INTERNET** sẵn có của app, thu event và pseudonymous ID qua HTTPS. Không có popup runtime permission nào không có nghĩa SDK không “collect” theo định nghĩa Data safety.

## 3. Ranh giới nguồn chính sách: tính tới 15/12/2026

Google Play công bố **các yêu cầu thay đổi theo thời gian, category và form factor**. Một lesson viết ngày 15/12/2026 phải chỉ rõ **đang áp dụng** khác **announced but future**. Trước mỗi release về sau, xác minh lại tài liệu Google chính thức vì ngưỡng và ngày hiệu lực có thể đổi.

| Trường hợp | Trạng thái tham chiếu ngày 15/12/2026 | Ý nghĩa |
|---|---|---|
| **Target API cho new apps/updates thông thường** | Từ **31/08/2026**, ít nhất **Android 16 / API 36** | Review targetSdk trong artifact AAB; khác compileSdk/minSdk. |
| **Target API với Wear/Automotive/TV/XR** | Có **ngoại lệ theo form factor** (Wear/Automotive API 35; TV/XR API 34 cho new/update) | Không áp API 36 chung lên mọi thiết bị. |
| **Existing app availability** | Có ngưỡng riêng để duy trì khả năng tiếp cận người dùng mới trên OS mới | Không trộn submission rule với existing-app availability rule. |
| **Photo/Video broad-access declarations** | Play đang áp chính sách **READ_MEDIA_IMAGES/VIDEO** theo core functionality và Photo Picker alternative | Kiểm target 33+, exception và biểu mẫu thích hợp. |
| **Data safety & account deletion** | Đang là yêu cầu công bố trên Play theo scope | SDKs và các phiên bản/track phân phối phải được tính. |
| **Location policy update / SMS Call Log change** | Đã công bố, **dự kiến hiệu lực 27/01/2027** | Chuẩn bị migration; không mô tả future policy là đã có hiệu lực ngày 15/12/2026. |
| **Android 17 API 37 location button/nhóm quyền mới** | Có điều kiện **target Android 17+** trong chính sách công bố | Không áp không điều kiện cho app target 36. |

Các mốc/ngoại lệ dựa vào [Android Developers — Target API requirements](https://developer.android.com/google/play/requirements/target-sdk), [Play Policy Deadlines](https://support.google.com/googleplay/android-developer/table/12921780) và [Google Play policy announcement 29/10/2026](https://support.google.com/googleplay/android-developer/answer/18100766).

### 3.1. Kiểm đúng trang có hiệu lực

Nếu trang **Preview: Permissions and APIs that Access Sensitive Information** nêu thay đổi sắp tới, nó là **nguồn planning**, không tự là luật đang enforce mọi target. Đọc **active policy + policy announcement + deadlines + Play Console cụ thể**, lưu snapshot ngày review.

### 3.2. Google Play và Android OS là hai người kiểm khác nhau

Android có thể cho cấp runtime permission, nhưng Play **không chấp thuận quyền đó cho use case của app**. Ngược lại, Play chấp thuận declaration không làm người dùng bắt buộc grant quyền trên thiết bị. Cần **cả platform compliance và store policy**.

### 3.3. Lớp pháp lý/phân phối khác vẫn tồn tại

Ngoài Google Play Developer Program Policies, nhà phát triển vẫn chịu nghĩa vụ **quyền riêng tư, bảo vệ trẻ em, quy định dữ liệu địa phương, thỏa thuận xử lý dữ liệu và sector-specific laws** khi áp dụng. Một bài kỹ thuật không thay tư vấn pháp lý; không tự khai phạm vi lưu trữ/consent mà không có dữ liệu từ product/privacy owner.

## 4. Quy trình audit từ bản build đến quyết định phát hành

~~~mermaid
flowchart TD
    A["Pin source commit, AAB, variant, targetSDK, SDK versions"] --> B["Inspect merged manifest: permissions, components, features"]
    B --> C["Inventory direct/transitive SDKs & enabled modules"]
    C --> D["Trace collection, transfers, recipients, purposes"]
    D --> E["Classify Play Data safety data types & sharing exceptions"]
    E --> F["Review sensitive permissions & permission declarations"]
    F --> G["Review privacy policy, consent, deletion, target API"]
    G --> H["Run OS permission/SDK/network/security tests"]
    H --> I{"Evidence + mandatory release gates PASS?"}
    I -- "No" --> J["Remove excessive permission/SDK or fix declaration/flow"]
    J --> A
    I -- "Yes" --> K["Submit Play Console changes + staged rollout"]
    K --> L["Monitor by build/OS/track + preserve audit history"]
~~~

### 4.1. Mỗi phát hiện cần có owner và phạm vi

Một ticket nên có **issue ID, app build/variant, SDK/permission/data type, source/version, expected vs actual, policy URL/date, affected user flow, fix owner, deadline và evidence**. Không viết “Privacy broken” rồi để team đoán một permission của app hay của SDK.

### 4.2. Thứ tự tối ưu: loại bỏ quyền không cần trước khi khai bổ sung

Nếu ứng dụng ghi chú chỉ cần chọn **một ảnh do người dùng chỉ định**, thường phù hợp **Photo Picker** hơn **broad READ_MEDIA_IMAGES**. Đừng chọn “submit declaration để giữ mọi quyền” khi chức năng lõi không cần quyền rộng. Chỉ xin và sử dụng đúng **minimum necessary access**.

### 4.3. Không tự đổi form để che dữ liệu đã gửi

Nếu SDK đang truyền user ID cho bên thứ ba độc lập, một chỉnh sửa Data safety form có thể cần thiết nhưng **không làm việc truyền dữ liệu trở nên hợp lệ** nếu thiếu consent, mục đích phù hợp hoặc bị cấm bởi policy. Ưu tiên **dừng/điều chỉnh hành vi vi phạm**, sau đó cập nhật khai báo theo thực tế.

## 5. Audit artifact thực: source manifest chưa phải manifest cuối

Android Gradle Plugin hợp nhất **manifest của source sets, variants, flavors và imported libraries**. Tệp release được đóng gói có thể chứa permission **không xuất hiện trong app/src/main/AndroidManifest.xml**, chẳng hạn do một analytics hoặc media SDK khai báo. <https://developer.android.com/build/manage-manifests>

### 5.1. Những phiên bản cần ghi lại

| Trường | Lý do |
|---|---|
| **Application ID/package name** | Data safety form tính theo app/package trên Play. |
| **versionCode/versionName** | Có thể còn versions khác đang phân phối. |
| **variant/flavor/build type** | Debug dùng SDK khác production. |
| **targetSdkVersion/compileSdk/minSdk** | Target-gated platform behavior và Play submission requirement. |
| **AAB SHA-256 / source commit** | Buộc evidence đi với đúng artifact bytes. |
| **dependency lock/SBOM** | Xác định exact SDK versions đang đóng gói. |
| **Play track/rollout state** | Một closed-track version có dữ liệu khác production. |

### 5.2. Đọc cả permission và component

Ngoài **uses-permission**, kiểm **uses-feature, exported activities/services/receivers, providers, permissions trên components, FGS service types và metadata**. Một SDK có thể thêm **ContentProvider tự khởi tạo** trước khi người dùng bấm tính năng, từ đó thu dữ liệu trước consent.

### 5.3. Không coi tên APK/AAB là bằng chứng

File **app-release.aab** có thể là bundle của variant không dùng để upload, hoặc được xây sau khi dependency lock thay đổi. Luôn đối chiếu **hash, merged manifest, build IDs và Play artifact metadata**. Một bản local Debug manifest “sạch” không chứng minh Release AAB “sạch”.

## 6. Ví dụ manifest và quyền bị SDK thêm vào

Một app ghi chú **chỉ cho người dùng chọn ảnh riêng lẻ** có thể dự kiến manifest đơn giản:

~~~xml
<!-- Minh họa target app; bản cuối phụ thuộc manifest merger. -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <application android:label="FieldNotes">
        <!-- App entrypoints của dự án thật -->
    </application>
</manifest>
~~~

**POST_NOTIFICATIONS** chỉ hợp lý khi ứng dụng có tính năng thông báo cần quyền runtime trên Android 13+ (ví dụ nhắc ghi chú do người dùng bật). Không xin quyền ngay lúc khởi chạy chỉ vì app có permission trong manifest; hướng dẫn permission timing ở mục 9.

### 6.1. Manifest sau merge có thể khác dự kiến

Giả định SDK **MediaShelf** tự thêm **READ_MEDIA_IMAGES/READ_MEDIA_VIDEO**, SDK **PulseMetrics** thêm **com.google.android.gms.permission.AD_ID**. Nếu app không cần broad photo access hoặc advertising ID, các mục này cần được **trace và loại bỏ/đổi SDK config**; không tự khai broad media permission chỉ vì SDK dự định dùng.

### 6.2. tools:node remove cần đi kèm lý do và test

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
          xmlns:tools="http://schemas.android.com/tools">
    <!-- Chỉ dùng khi xác nhận feature/SDK không cần quyền rộng. -->
    <uses-permission
        android:name="android.permission.READ_MEDIA_IMAGES"
        tools:node="remove" />
    <uses-permission
        android:name="android.permission.READ_MEDIA_VIDEO"
        tools:node="remove" />
</manifest>
~~~

**Đây là minh họa manifest merge rule**, không phải giải pháp universal. Nếu code/SDK còn gọi MediaStore APIs đòi quyền bị xóa, một số tính năng sẽ fail trên thiết bị thật; cần **di trú qua Photo Picker hoặc thay SDK** rồi test **granted/denied/limited/photo cancellation**. Dùng merge report để biết **library/source nào** thêm quyền, không xóa bừa.

### 6.3. Một permission bị loại ở source chưa chắc bị loại khỏi final AAB

Kiểm lại **merged manifest đúng release variant sau Gradle build**. Nếu SDK khác vẫn thêm cùng permission, hoặc flavor override, quyền có thể trở lại. Dùng **Android Studio Merged Manifest view / manifest merger report / AAB inspection** cho đúng artifact.

## 7. Android permission model khác Google Play Permissions Declaration

Android phân biệt **normal permissions, dangerous/runtime permissions, special app access, signature/privileged permissions** và nhiều điều kiện API riêng. Play có **chính sách restricted permissions** bổ sung; **Play Console form** không đồng nhất với runtime permission dialog.

| Ví dụ | Android platform | Google Play review/audit |
|---|---|---|
| **INTERNET** | Normal, không hiện runtime prompt | Vẫn phải audit dữ liệu nào được gửi đi; không tự chứng minh không collect. |
| **POST_NOTIFICATIONS** | Android 13+ có runtime permission trong các điều kiện áp dụng | Xác minh dùng hợp lý/UX và việc gửi dữ liệu liên quan. |
| **ACCESS_FINE_LOCATION** | Dangerous; user có thể chọn approximate trên Android 12+ | Purpose, minimum scope, background location và chính sách hiện hành/sắp tới. |
| **READ_MEDIA_IMAGES/VIDEO** | Quyền media theo OS/target | Play Photo/Video Permissions policy khi app target 33+ muốn broad access. |
| **MANAGE_EXTERNAL_STORAGE** | Special app access trên Android 11+ | Chỉ khi core functionality không thể làm bằng SAF/scoped alternatives; khai trong Play Console. |
| **READ_SMS/READ_CALL_LOG** | Dangerous/restricted, OS grant có điều kiện | Google Play hạn chế use cases/roles và yêu cầu declaration. |
| **SCHEDULE_EXACT_ALARM/USE_EXACT_ALARM** | API, quyền/trạng thái có khác nhau theo OS/target | Play policy/use-case eligibility riêng; không áp một rule cho mọi alarms. |
| **FGS types/permissions** | Target 34+ phải khai type và các quyền phù hợp theo use case | Play FGS declaration/use-case policy khi áp; không dùng FGS để lách background limits. |

### 7.1. Runtime permission accepted không bằng Play approval

Một thiết bị có thể cho user grant **READ_MEDIA_IMAGES** nhưng app ghi chú không chứng minh được **broad photo library access là core feature** theo chính sách Play. Khi đó Play có thể yêu cầu loại permission hoặc declaration có lý do hợp lệ.

### 7.2. Play declaration approved không bằng user consent

Nếu app được Play chấp thuận một quyền hạn chế, user vẫn có thể **deny/revoke**. Thiết kế alternative flow và test denied path; không ép user phải cấp quyền ngoài nhu cầu tính năng.

### 7.3. Quyền trong manifest không tự tạo authorization khi runtime

**ACCESS_FINE_LOCATION** trong manifest chỉ cho phép app xin quyền theo Android permission model. Nó không cho app đọc vị trí trước khi user đồng ý và cũng không miễn trừ **prominent disclosure/consent** nếu hành vi dữ liệu vượt kỳ vọng người dùng.

## 8. Photo Picker, ảnh và quyền READ_MEDIA

Theo chính sách Play được tham chiếu ngày 15/12/2026, ứng dụng target Android 13+ chỉ được dùng **READ_MEDIA_IMAGES và READ_MEDIA_VIDEO** cho **core functionality cần broad access** khi các system pickers như **Android Photo Picker** không đủ. Google Play yêu cầu declaration và lý do nếu vẫn dùng quyền rộng. Xem [Play — Restricted permissions with minimum scope alternatives](https://support.google.com/googleplay/android-developer/answer/16935362).

### 8.1. Một note có một ảnh đính kèm không cần truy cập toàn thư viện

FieldNotes cho phép user chạm **Đính kèm ảnh**, chọn đúng một ảnh và lưu bản copy được phép trong private app storage. Luồng này phù hợp **Photo Picker** vì app không cần quét toàn bộ album ở background. Không xin broad media permission chỉ để chọn một ảnh.

### 8.2. Kotlin Activity Result API

~~~kotlin
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

class PhotoNoteActivity : ComponentActivity() {
    private val pickImage = registerForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri == null) {
            // User hủy; không có quyền hay ảnh nào cần lưu.
            return@registerForActivityResult
        }
        // Trên app thật: mở stream từ content URI khi còn grant,
        // copy an toàn tới app-owned storage, giữ owner/checksum.
        // Không giả định URI còn truy cập vĩnh viễn sau reboot.
    }

    fun onAddPhotoClicked() {
        pickImage.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }
}
~~~

**Đây là code skeleton**, chưa có layout/DB/repository/storage policy; nó không chứng minh đã test trên mọi Android version. Activity Result library/Photo Picker có **availability và fallback contracts**; kiểm phiên bản AndroidX và dùng URI grant đúng lifecycle khi lưu vào outbox.

### 8.3. Tại sao Photo Picker vẫn cần Data safety?

**Không yêu cầu READ_MEDIA_IMAGES** không có nghĩa app không có dữ liệu Photos. Nếu user bật Cloud Sync và FieldNotes tải ảnh đính kèm lên server, **Photos là data type collected** (trừ trường hợp ngoại lệ có điều kiện được Google mô tả), với mục đích App functionality. Permission inventory và Data safety form phải trả lời **hai câu hỏi khác nhau**.

### 8.4. Android 14 partial photo/video access

Android 14 có luồng **selected photos access**, trong đó app yêu cầu broad media permissions có thể gặp lựa chọn **limited access** và các APIs/permission behaviors liên quan. Nếu dùng Photo Picker, tránh tự xây custom media picker chỉ để xin rộng; nếu use case thực sự cần MediaStore, phải test **all/selected/denied/revoked** và kiểm Play policy.

### 8.5. Không khai broad access chỉ để tiện xây custom UI

Một UI chọn ảnh tự viết không tự đủ điều kiện **READ_MEDIA_IMAGES**. Play yêu cầu chứng minh **system picker không đáp ứng core functionality**; nếu không chứng minh, đổi thiết kế API hoặc loại quyền.

## 9. Notification permission, background jobs và FGS

Android 13 (API 33) có **POST_NOTIFICATIONS runtime permission** cho nhiều app notification use cases, với các ngoại lệ theo hệ thống và khác biệt về target/upgrade path. App có thể thông báo hẹn nhắc ghi chú khi user bật tính năng; không nên hiển thị prompt không có ngữ cảnh trong onboarding nếu chưa có nhu cầu. <https://developer.android.com/develop/ui/views/notifications/notification-permission>

### 9.1. Test tối thiểu cho reminder

**Fresh install, granted, denied, user revoked in Settings, upgrade from older app, scheduling while offline, tap/deep link**. Nếu user từ chối notifications, local reminder state vẫn được lưu trung thực; app không báo “đã hiển thị notification” chỉ vì WorkManager đã enqueue.

### 9.2. WorkManager không biến sync thành foreground service hợp lệ

Các tác vụ **đồng bộ ghi chú khi có mạng** thường là **deferrable background work**. Với Android 14+, Foreground Services có **types/permission requirements** theo use case; Play chỉ cho dùng trong các điều kiện user-visible/core và không thể hoãn phù hợp. Không thêm **FOREGROUND_SERVICE_LOCATION** hoặc type mới chỉ để làm sync chạy thường xuyên hơn. <https://support.google.com/googleplay/android-developer/answer/16558241>

### 9.3. Scheduled work không được đảm bảo chính xác giờ

Background sync chịu **Doze, quotas, battery/standby, constraints và OS scheduling policies**. “Pending note vẫn ở local DB, sẽ retry” phù hợp hơn “mỗi 15 phút chắc chắn gửi 1 lần”. Permission/FGS audit phải đánh giá cả **data integrity** và battery/privacy.

### 9.4. Exact alarms và special access

Đừng xin **USE_EXACT_ALARM/SCHEDULE_EXACT_ALARM** chỉ vì sản phẩm có từ “reminder”. Xem OS/target conditions và Play use cases được phép; reminder không đòi chính xác tới một giây thường có các lựa chọn scheduling khác. Play Console có thể yêu cầu kiểm eligibility của **exact alarm** khi app khai quyền.

## 10. Location: foreground, background và quyền tối thiểu

App ghi chú có thể lưu địa điểm khi user bấm **Gắn vị trí**, nhưng không tự cần **ACCESS_BACKGROUND_LOCATION** để theo dõi mọi nơi người dùng đi. Với Android 12+, user có thể chọn **approximate** dù app xin precise; code phải xử lý chất lượng vị trí thực và quyền bị thu hồi.

### 10.1. Câu hỏi trước khi yêu cầu location

1. User **thao tác lúc nào**? Gắn một vị trí cho một note hay theo dõi liên tục?
2. **Approximate** có đáp ứng không? Precise chỉ khi chức năng lõi thực sự cần.
3. Có thể dùng **system UI/location button** hoặc một lựa chọn nhập địa điểm thay vì xin foreground/background rộng không?
4. Dữ liệu vị trí có **ở local**, gửi first-party cloud, hay truyền tới SDK analytics/ads?
5. Có disclosure/consent riêng cho background/sensitive access khi cần không?

### 10.2. Background location là một policy gate độc lập

Play hạn chế **ACCESS_BACKGROUND_LOCATION**, yêu cầu core functionality hợp lệ, prominent disclosure và declaration theo quy định. App chỉ gắn vị trí một lần thường không có lý do theo dõi background. Không lấy một quyền location được SDK tự chèn và nói “để dành cho tính năng sau” khi tính năng hiện tại không cần. <https://support.google.com/googleplay/android-developer/answer/9799150>

### 10.3. Quy định công bố cho tháng 1/2027

Google công bố cập nhật **Location Permissions** có hiệu lực **27/01/2027**, gồm nguyên tắc minimum scope. Với app target **Android 17/API 37+**, policy công bố nói dùng **Android location button** cho yêu cầu chính xác một lần/không thường xuyên và yêu cầu declaration khi dùng **ACCESS_FINE_LOCATION** với lý do coarse/button không đủ. **Ở ngày 15/12/2026, đây là future policy để chuẩn bị**, không áp cùng một yêu cầu cho mọi app đang target 36. <https://support.google.com/googleplay/android-developer/answer/18100766>

### 10.4. Location suy ra từ IP cũng là dữ liệu cần đánh giá

Không có **ACCESS_COARSE_LOCATION** trong manifest không chứng minh app/SDK không có dữ liệu approximate location. Theo Google Data safety, **vị trí suy ra từ IP** có thể thuộc Location type nếu nó được SDK suy ra/sử dụng. Cần hỏi vendor về IP handling, data retention và purpose thay vì chỉ tìm permission location.

## 11. Các quyền nhạy cảm cần review riêng

| Nhóm quyền | Rủi ro/policy | Giải pháp tối thiểu nếu phù hợp |
|---|---|---|
| **MANAGE_EXTERNAL_STORAGE** | Broad all-files access, chỉ cho core app function có justification | SAF/Photo Picker/scoped storage. |
| **READ_SMS/READ_CALL_LOG** | Play yêu cầu role/use-case hợp lệ và declaration; thay đổi account verification sắp tới 2027 | SMS Retriever / SMS User Consent / Digital Credentials APIs tùy flow. |
| **QUERY_ALL_PACKAGES** | Truy cập inventory các app khác trên thiết bị, hạn chế theo core use case | Package visibility queries giới hạn thay vì mọi apps. |
| **AccessibilityService** | API nhạy cảm, declaration/disclosure và không lạm dụng để điều khiển thao tác ngoài ý muốn | API được thiết kế cho chức năng gốc, permission đúng, user control. |
| **Health Connect permissions** | Health/fitness data nhạy cảm, purpose/data-type limitations | Chỉ lấy record types cần thiết, user permissions và data policy. |
| **Contacts** | Broad contacts access cần kiểm policy, alternatives và dữ liệu người khác | System Contacts Picker/intents theo use case. |
| **Camera/Microphone** | Runtime permission, usage explanation, data retention | User-initiated capture, narrow input; không ghi ngầm. |
| **AD_ID** | Advertising ID là Device/other IDs khi transmitted, có privacy controls | Chỉ dùng khi use case hợp lệ, SDK settings đúng, bảo vệ consent. |

### 11.1. SMS/Call Log có thay đổi được công bố

Google đã công bố **từ 27/01/2027** không còn cho account verification qua cuộc gọi với **READ_CALL_LOG** như use case được phép; tại ngày 15/12/2026 đây là thay đổi chuẩn bị áp dụng. Không áp “đã cấm” trước ngày hiệu lực; dù trước ngày đó, những use cases khác vẫn phải đáp ứng **existing restricted permission policy**. <https://support.google.com/googleplay/android-developer/answer/10208820>

### 11.2. Contacts/Local Network của Android 17

Google có thông báo **Manage Contacts** và **Local Network Permission** cùng các minimum-scope alternatives/Play declarations cho điều kiện quy định, đặc biệt **target API 37+** đối với Local Network. Không mặc định app target36 đã xin **ACCESS_LOCAL_NETWORK**, cũng không dùng tên quyền tương lai để tạo manifest thiếu SDK support. Tra trang policy và Developer Android17 docs khi nâng target.

### 11.3. Các nhóm quyền không được hợp nhất thành một “sensitive permission”

Quyền camera, SMS, location và photo/video có **API, user choices và Google Play forms khác nhau**. Một permission thuộc category nhạy cảm không tự có declaration cùng tên; kiểm **policy page riêng, App content alerts và artifact** trước khi kết luận.

## 12. Request-time UX, least privilege và phản hồi khi bị từ chối

Khi app yêu cầu permission, nên gắn **lý do đúng thao tác user vừa chọn**. Ví dụ người dùng bấm “Nhắc tôi” → giải thích notifications; bấm “Gắn vị trí” → yêu cầu location tối thiểu khi cần. Đừng xin camera/location/contacts ngay khi mở app chỉ vì manifest cho phép.

### 12.1. Permission grant không phải sự đồng ý cho marketing

User cho phép vị trí để **gắn vào note** không có nghĩa đã đồng ý gửi location cho ad SDK. Nếu dữ liệu dùng vượt kỳ vọng user, Google Play **User Data policy** yêu cầu prominent disclosure và consent riêng theo điều kiện. Không lạm dụng một permission dialog làm hợp đồng marketing tổng quát.

### 12.2. Khi người dùng Denied hoặc Revoke

Giữ local state, cung cấp phương án nhập thủ công/không đính kèm nếu sản phẩm cho phép, **không lặp prompt cưỡng ép**, không crash khi permission bị thu hồi trong background. Negative tests quan trọng như granted path.

### 12.3. Không buộc xin dữ liệu thừa để dùng chức năng lõi

Một app ghi chú có thể chạy **offline**, thì việc ép user grant Contacts/Fine Location/Ad ID cho tính năng nhập text là red flag. Phân biệt data required for core service và data optional feature; hãy đảm bảo lựa chọn opt-out thật sự chặn collection khi có.

## 13. Kiểm kê SDK: dependency đã khai báo chưa đủ

**SDK inventory** cần bao gồm code có thể chạy trong app artifact: direct dependencies, transitive artifacts, modules từ AAR/JAR/native .so, embedded SDKs, build flavors và cơ chế plugin/runtime delivery nếu có. Một file build.gradle không liệt kê đầy đủ **mọi version transitive resolved**.

### 13.1. Mẫu bảng inventory

| Thuộc tính | Ví dụ dữ liệu cần lưu |
|---|---|
| SDK/component + owner | PulseMetrics (ví dụ giả), product analytics team. |
| Maven/Gradle coordinate/version/hash | Artifact group:name:version cụ thể; resolved dependency. |
| Direct vs transitive | Trực tiếp thêm vào app hoặc do SDK khác kéo theo. |
| Affected variants/tracks | Release/Debug/free/paid/closed track/production. |
| Manifest contributions | Permissions, components, providers, FGS types. |
| Data accessed/transmitted | User ID, app interactions, crash logs, device IDs. |
| Recipient/data processor | Developer server, service provider, independent vendor. |
| Purposes/retention/consent | App functionality, analytics, ads; retention được vendor xác nhận. |
| Initialization/time | App startup, post-consent, user-initiated action. |
| Privacy/security evidence | SDK vendor Data safety guidance, DPA, privacy docs, observed traffic. |
| Risk and exit option | Remove/replace/disable, deadline, migration plan. |

### 13.2. Chỉ disable UI không có nghĩa SDK ngừng gửi dữ liệu

Một SDK có **ContentProvider/AndroidX Startup initializer** có thể chạy trước khi Activity mở hoặc trước consent. Khi tắt nút Analytics mà dependency vẫn auto-init, traffic có thể vẫn tiếp tục. Cần kiểm **SDK init flags, manifest components, runtime tracing và privacy configuration** của đúng version.

### 13.3. Trực tiếp/gián tiếp đều thuộc trách nhiệm của app publisher

Nếu SDK A import SDK B và B gửi Device ID về vendor, publisher vẫn phải xem xét **SDK B**; không thể nói “nhóm không viết code gọi B”. Theo [Google Play User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311), trách nhiệm cũng áp dụng với **third-party SDKs, AI integrations và việc xử lý sau khi dữ liệu đến server**.

### 13.4. Native libraries và WebView

Một .so có thể thu telemetry hoặc dùng networking; một WebView **mở nội dung do app kiểm soát** có thể thu dữ liệu. Không suy “chỉ Java/Kotlin code có network calls”. Ngược lại, webview mà user tự điều hướng trên open web có ngoại lệ định nghĩa Data safety cần xét theo Google, không đánh đồng mọi WebView.

## 14. Google Play SDK Index: đầu mối để hỏi, không phải chứng chỉ

[Google Play SDK Index](https://developer.android.com/distribute/sdk-index) cung cấp thông tin về các SDK phổ biến, xu hướng adoption, reliability/safety signals, permissions SDK yêu cầu, và liên kết tới **Data safety guidance** nếu provider công bố. Google Play SDK Console cho nhà cung cấp SDK chia sẻ thông tin/cảnh báo tới apps tích hợp.

### 14.1. Những việc cần làm cho từng SDK

1. Xác định **đúng tên artifact, publisher và version** đang đóng gói, không chỉ tên marketing.
2. Đọc **SDK Index/official changelog/Data safety guidance**; nếu không có hướng dẫn, liên hệ vendor.
3. Hỏi **data types, destinations, purpose, sharing/retention, opt-out, encryption in transit, account deletion requests**.
4. Kiểm **manifest permissions, auto-init, enabled features, endpoints và observed data** trên release candidate.
5. Ghi **contract/DPA/service-provider role** thực tế: vendor có dùng dữ liệu để xây hồ sơ cross-customer không?
6. Đánh dấu **verified, pending-vendor-answer, deprecated, removed hoặc blocked** với owner.

### 14.2. SDK Index có thông tin tốt không nghĩa app tự compliant

SDK được index và có version adoption cao **không phải giấy chứng nhận Google đã phê duyệt mọi cách dùng**. Developer vẫn chịu trách nhiệm về **quyền, hành vi thu thập, khai báo, consent và SDK configurations** của bản app mình.

### 14.3. Cấu hình SDK có thể làm thay đổi Data safety

Ví dụ một crash SDK có tùy chọn **send custom user identifiers/record attachments**. Hướng dẫn mặc định của vendor nói chỉ gửi Crash logs và Diagnostics; nếu app thêm **user email hoặc note body** vào custom attributes, đó là **luồng dữ liệu mới của app**, cần audit và có thể cần bỏ ngay vì rủi ro riêng tư.

### 14.4. SDK version update có thể âm thầm đổi dữ liệu

V1 chỉ gửi crash stack traces, V2 tự bật session telemetry, V3 thêm device identifier. Một bump dependency không có compile errors vẫn có thể làm **Data safety form không còn đúng**. Vì vậy **SDK/changelog review** phải là release gate, không phải audit một lần khi tích hợp ban đầu.

## 15. Lập data-flow register trước khi điền Data safety

Với mỗi luồng dữ liệu, ghi **source, data type, trigger, transformation, transmission, recipient, legal/business purpose, optionality, retention, deletion, security controls và evidence**. Tách **local only**, **first-party**, **service provider** và **independent third party**.

~~~mermaid
flowchart TD
    USER["User action: note, photo, notification"] --> LOCAL["App local database / app storage"]
    LOCAL --> Q{"User enabled Cloud Sync?"}
    Q -- "No" --> P["Remain local; no first-party note upload"]
    Q -- "Yes" --> CLOUD["First-party HTTPS Cloud Sync"]
    LOCAL --> CRASH["Crash SDK service provider: crash/device diagnostics"]
    LOCAL --> METRICS["Independent analytics/ads SDK: event/user/device IDs"]
    CLOUD --> DECL["Data safety: collected, app functionality"]
    CRASH --> DECL2["Data safety: collected; sharing depends processor role"]
    METRICS --> DECL3["Data safety: collected + shared if independent third party"]
    P --> LOCALCHK["Local handling is not collection by itself"]
~~~

### 15.1. Truyền dữ liệu khỏi thiết bị là yếu tố quyết định collection

Google định nghĩa **collect** là **transmit user data off-device**, kể cả qua SDK tới server bên thứ ba. Một app gửi email và note body về **server cùng công ty** vẫn là collection, dù chưa là third-party sharing. App chỉ lưu note local không tự là collection. <https://support.google.com/googleplay/android-developer/answer/10787469>

### 15.2. Chỉ biết địa chỉ endpoint chưa đủ

Hãy hỏi SDK **dùng dữ liệu để làm gì sau khi nhận**. Một domain vendor có thể xử lý theo hợp đồng service provider hoặc dùng dữ liệu để tạo advertising profiles cho nhiều khách hàng. Hai trường hợp có hệ quả **sharing disclosure** khác nhau; traffic TLS giống nhau không chứng minh vai trò.

### 15.3. Mỗi tính năng/tài khoản tạo path khác nhau

Trường hợp user không login và chỉ nhập note offline ≠ user bật Cloud Sync ≠ user chia sẻ note qua Android Sharesheet ≠ crash collector tự động. Không gom tất cả thành “ứng dụng có Internet”; cần mô tả per-flow để xác định **optional/required và user-initiated sharing**.

## 16. Data safety: collected vs shared là hai nhãn độc lập

Theo [Google Play Data safety guidance](https://support.google.com/googleplay/android-developer/answer/10787469):

- **Collected:** dữ liệu được app/SDK gửi **khỏi thiết bị**; không phụ thuộc nó đến server của developer hay vendor.
- **Shared:** dữ liệu được chuyển cho **third party** theo định nghĩa Google, bao gồm SDK và một số on-device transfers sang ứng dụng khác.
- **Service provider exception:** một bên xử lý **chỉ theo chỉ dẫn của developer, thay mặt developer** có thể không bị tính là sharing theo form; **collection vẫn có** khi dữ liệu truyền khỏi device.
- **Other sharing exceptions:** user-initiated transfers/consent theo đúng quy tắc, legal purposes, fully anonymized data; phải đánh giá trường hợp cụ thể, không gắn ngoại lệ đại trà.

### 16.1. Ví dụ phân loại

| Luồng | Collected? | Shared? | Lý do |
|---|---|---|---|
| Note chỉ lưu SQLite local | **Không** | **Không** | Không truyền khỏi device. |
| Note được user bật sync tới first-party server | **Có** | **Không**, nếu không có transfer independent third party | Developer nhận nội dung là collection. |
| Crash SDK service provider gửi crash logs/device ID theo hợp đồng | **Có** | **Không theo service-provider exception** nếu điều kiện đầy đủ | Data transmitted, vendor xử lý thay mặt developer. |
| Marketing SDK độc lập gửi user ID và taps để cross-client ads | **Có** | **Có** | Vendor dùng độc lập, không chỉ service provider. |
| Người dùng bấm Sharesheet gửi note tới app cụ thể | Cần xét điều kiện đường truyền | **Có thể thuộc user-initiated exception** | Không tự mặc định mọi Sharesheet transfers đều không share; kiểm kỳ vọng và consent. |
| Dữ liệu chỉ được SDK đọc tại local, tuyệt đối không gửi | **Không** | **Không** chỉ từ hành vi đó | SDK access vẫn cần permission/user-data policy nếu nhạy cảm. |

### 16.2. “Chia sẻ” không phải bất cứ việc dùng máy chủ nào

Gửi note lên first-party cloud không tự là **sharing to third party**. Nhưng nếu server của app gửi nội dung tới một vendor để tạo marketing profile, **server-to-server transfer** cũng có thể là sharing — không thể giấu vì SDK không gửi trực tiếp.

### 16.3. “Service provider” không phải nhãn tự nhận

Vendor chỉ là service provider trong phạm vi **xử lý theo chỉ dẫn của developer**, không tự dùng data để marketing hoặc profiling độc lập. Cần **hợp đồng, product settings, vendor policy và evidence**. Nếu vendor đổi purpose, classification phải đổi.

### 16.4. Anonymous khác pseudonymous

Hash account ID, random installation ID hoặc truncate identifier vẫn có thể **liên kết lại cá nhân/thiết bị**. Google yêu cầu công bố pseudonymous data thuộc type tương ứng. Chỉ dữ liệu **fully anonymized** đến mức không còn gắn với cá nhân mới có thể áp ngoại lệ; không tự gọi hashed IDs là ẩn danh.

## 17. Các Data safety data types thường gặp trong app ghi chú

Data safety có danh mục cụ thể; đừng tự thay nhãn bằng tên DB columns. Những mapping dưới đây phù hợp theo **định nghĩa dữ liệu và mục đích đã xác minh**, không phải câu trả lời bắt buộc cho mọi app.

| Dữ liệu thực tế | Data safety type cân nhắc | Ví dụ purpose |
|---|---|---|
| Email khi user tạo account | **Personal info → Email address** | Account management / app functionality. |
| Account ID, pseudonymous user ID có thể liên kết user | **Personal info → User IDs** | Account management / analytics tùy flow. |
| Nội dung ghi chú do người dùng tự viết | **App activity → Other user-generated content** | Cloud sync/app functionality. |
| Ảnh đính kèm được upload | **Photos and videos → Photos** | App functionality. |
| File PDF do user đính kèm/upload | **Files and docs → Files and docs** | App functionality. |
| User bấm màn nào/tần suất truy cập | **App activity → App interactions** | Analytics/marketing tùy flow. |
| Crash stack trace được truyền đi | **App info and performance → Crash logs** | Analytics/diagnostics. |
| Performance timings/latency | **App info and performance → Diagnostics** | Analytics/diagnostics. |
| SDK installation ID/Advertising ID | **Device or other IDs** | Analytics/advertising theo thực tế. |
| Vị trí lấy từ GPS hoặc suy ra từ IP | **Location → Precise/Approximate location** theo mức độ sử dụng | App functionality/ads nếu có. |

### 17.1. Loại ghi chú không phải lúc nào cũng “Files and docs”

Google nêu ví dụ **notes** ở **Other user-generated content**; còn tài liệu/PDF user upload thuộc **Files and docs**. Một note có kèm ảnh có thể cần khai **cả note content và Photos** nếu cả hai được truyền đi, không chọn một data type để bao trùm mọi thứ.

### 17.2. Không đồng nhất phép xin quyền với data type

Ảnh từ Photo Picker vẫn là **Photos** nếu upload; location suy từ IP có thể phải công bố Location dù không xin ACCESS_FINE_LOCATION. Một user ID được hash vẫn có thể là **User IDs**.

### 17.3. Một data type có thể có nhiều purposes

Nếu email dùng cho **account management và developer communications**, cần xác minh hai purposes. Không chọn chỉ “App functionality” để che marketing use case của SDK. Không mặc định mọi crash log chỉ có Crash logs: crash custom attributes có thể chứa **user ID/notes**, cần kiểm actual payload.

## 18. Data safety: optional/required, ephemeral và E2EE

### 18.1. Optional chỉ khi lựa chọn thật sự tồn tại

Google cho phép khai optional khi **mọi users ở mọi vùng/thiết bị** có thể chọn cung cấp hoặc opt-in/out collection. FieldNotes có chế độ offline và chỉ upload notes khi user bật Sync → có thể khai **note data upload optional**, miễn implementation đúng. Nếu SDK gửi crash logs tự động không thể tắt, phần crash collection **không phải optional**.

### 18.2. Ephemeral processing không phải “không khai gì”

Dữ liệu gửi off-device nhưng xử lý **chỉ trong memory, không giữ lâu hơn cần để đáp ứng request real-time** có thể đủ điều kiện ephemeral. Google yêu cầu **trả lời trong form**, dù phần ephemeral được xử lý khác cách hiển thị trên Play listing. Không gọi quảng cáo profiling, lưu trên disk hoặc server logs dài hạn là ephemeral.

### 18.3. HTTPS không phải end-to-end encryption theo ngoại lệ Data safety

Một server developer nhận note qua TLS và giải mã để sync nghĩa là **developer có thể đọc**, nên không tự đạt ngoại lệ **E2EE data collection**. Google chỉ nêu ngoại lệ khi **sender/recipient có keys và intermediaries (kể cả developer) không đọc được data**. Đừng gắn nhãn E2EE chỉ vì chuyển qua HTTPS.

### 18.4. Required/optional theo data type, không theo số nút

Một user có thể tắt Analytics ở Settings nhưng SDK vẫn auto-init gửi device ID trước khi tắt → collection device ID **không thật sự optional**. Test **fresh install, consent denied, settings changed, reinstall/session reset và network capture**.

### 18.5. Không tự gán tất cả collection thành marketing

Cloud Sync user request có thể dùng **App functionality**, crash telemetry có **Analytics**, account creation có **Account management**. Phải map **purpose thực**, không suy SDK là bên thứ ba thì tự động thuộc Advertising hoặc phải dùng personalization.

## 19. Encryption in transit: một câu trả lời cho toàn app

Google Data safety có câu hỏi liệu dữ liệu thu thập/chia sẻ từ app **được mã hóa khi truyền** hay không. Theo hướng dẫn của Google, chỉ tuyên bố bảo vệ toàn bộ nếu điều đó **đúng với tất cả data flows liên quan, bao gồm SDKs**. <https://support.google.com/googleplay/android-developer/answer/10787469>

### 19.1. Checklist kỹ thuật

1. Liệt kê **first-party HTTPS endpoints** và tất cả SDK domains/remote config.
2. Kiểm **TLS/HTTPS, certificate validation, redirect paths**, không dùng HTTP plaintext cho dữ liệu nhạy cảm.
3. Kiểm traffic ở **first launch/opt-out/permission denied/background/crash/marketing events**.
4. Không dùng **insecure debug network security config** làm bằng chứng Release.
5. Hỏi vendor về **transit encryption và server-to-server transfers** theo data safety scope.
6. Chỉ chọn **Yes** khi có bằng chứng đầy đủ; nếu thiếu bằng chứng đánh dấu **PENDING_SECURITY_REVIEW**, không tự chọn “Yes”.

### 19.2. Encrypted local database khác encrypted in transit

SQLCipher/Android Keystore bảo vệ **data at rest** theo phạm vi triển khai; nó không tự mã hóa SDK HTTP traffic. Ngược lại HTTPS khi sync không tự bảo vệ dữ liệu lưu trên thiết bị hay quyền truy cập của account khác.

### 19.3. Data minimization là kiểm soát riêng

Ngay cả dữ liệu gửi qua HTTPS, một SDK không cần **account email/raw note body** thì không nên nhận. **Mã hóa kênh truyền** không làm việc thu dữ liệu thừa trở nên hợp lệ.

## 20. Privacy policy và in-app disclosure không thay Data safety form

Google yêu cầu **privacy policy** có đường dẫn trên Play Console và truy cập được trong app, mô tả chính xác **access/collection/use/sharing/retention/security** trong phạm vi cần thiết. **Data safety form** là biểu mẫu/hiển thị tóm tắt ở Play; privacy policy và các **prominent disclosures/consents** bổ sung nhưng không thay cho form.

### 20.1. So sánh ba văn bản/lớp

| Lớp | Mục đích | Sai lầm thường gặp |
|---|---|---|
| **Privacy policy** | Chính sách dữ liệu/đơn vị xử lý/liên hệ/retention/deletion rõ ràng | Copy generic policy nhưng SDK thực tế có ads tracking. |
| **Data safety form** | Công bố types, collected/shared, purposes, security, deletion theo quy tắc Play | Chỉ kiểm app source, bỏ SDK tự gửi dữ liệu. |
| **Prominent in-app disclosure/consent** | Giải thích/nhận đồng ý khi dữ liệu nhạy cảm bị truy cập/sử dụng ngoài kỳ vọng reasonable | Đẩy thông tin chỉ vào privacy policy và xin quyền OS là đủ. |

### 20.2. Prominent disclosure phải rõ trước hành vi bất ngờ

Khi một app ghi chú muốn thu **location nền** hoặc SDK quảng cáo sử dụng dữ liệu nhạy cảm, phải áp **Google Play User Data policy** về prominent in-app disclosure và affirmative consent theo trường hợp. Không mặc định người dùng chấp thuận vì đã bấm “Tôi đồng ý điều khoản” từ nhiều tháng trước.

### 20.3. Consent revocation phải có hiệu lực

Nếu user rút consent analytics, SDK phải dừng collection trong phạm vi được hứa, kể cả **automatic events/network initialization**. Cần kiểm **gỡ identifying attributes, data deletion flow với vendor** theo hợp đồng/policy; không chỉ ẩn toggle UI.

## 21. Xóa tài khoản và dữ liệu: khai báo đúng phải có chức năng thật

Google Play quy định khi app hỗ trợ **account creation**, developer phải cung cấp **in-app path** để yêu cầu xóa tài khoản và dữ liệu liên quan, cùng **web link resource** để người dùng yêu cầu xóa từ ngoài app. Yêu cầu áp dụng cả khi user có thể dùng một số chức năng **không đăng nhập** nhưng app vẫn cho tạo account. Xem [Google Play — Account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111).

### 21.1. Không nhầm logout, disable với delete

**Logout** xóa/revoke session trên thiết bị, không xóa account/server data. **Disable/freeze** chặn đăng nhập nhưng không thực hiện yêu cầu xóa. **Delete account** cần xử lý account identity và dữ liệu liên quan; nếu pháp luật yêu cầu giữ một phần, phải có chính sách giải thích **purpose và retention** rõ.

### 21.2. Những bản sao cần xử lý

| Storage location | Câu hỏi khi xóa |
|---|---|
| **First-party user database** | Delete/anonymize đúng tài khoản? Không nhầm USER-A/USER-B? |
| **Offline local device** | Lộ note của tài khoản đã xóa qua shared local cache? Có pending outbox không? |
| **Service provider CrashScope** | Request xóa identifier/logs theo hợp đồng/retention? |
| **Analytics SDK độc lập** | Có luồng dữ liệu đã được gửi? Cơ chế xóa/opt-out và nghĩa vụ pháp lý gì? |
| **Backups/retained logs** | Có retention exception hợp lệ và thời điểm purge? |
| **Web deletion resource** | User đã uninstall vẫn yêu cầu xóa được không? |

### 21.3. Luồng xóa tài khoản mẫu

~~~mermaid
flowchart TD
    A["User chooses Delete Account in app or web resource"] --> B["Authenticate/verify request safely"]
    B --> C["Record deletion request and stop new data collection"]
    C --> D["Delete/anonymize first-party account data per policy"]
    D --> E["Notify service providers and reconcile downstream deletion"]
    E --> F["Invalidate sessions/keys; handle local pending outbox safely"]
    F --> G["Confirm completion or permitted retention exceptions"]
    G --> H["Update deletion evidence without logging note contents"]
~~~

**Đây là thiết kế quy trình**, không bảo đảm xóa ngay toàn bộ bản sao trên hệ thống khác. Sản phẩm thực phải xác định **time-to-delete, authentication, retention exceptions, backup expiry và privacy law**; trường hợp xóa không hoàn tất cần state/error và support escalation, không nói đã xóa khi chỉ gửi request.

### 21.4. Data safety form có câu hỏi riêng về deletion

Không đánh dấu **“data deletion available”** chỉ vì app có nút Clear Cache. Tạo **flow xóa tài khoản + web resource**, test cả account có sync, local pending changes và service-provider retention. Form nên được cập nhật **sau khi quy trình đã được kiểm chứng**.

## 22. Điền Data safety trong Play Console theo bằng chứng

Play Console đặt biểu mẫu tại **App content → Data safety** (UI có thể thay đổi). Google hướng dẫn trả lời: có thu thập/chia sẻ không, có mã hóa dữ liệu khi truyền không, có cơ chế xóa không, chọn **Data types** rồi **Data usage and handling** per type, xem **Store listing preview**, sau đó Submit. <https://support.google.com/googleplay/android-developer/answer/10787469>

### 22.1. Trước khi nhấn Submit

1. Chọn **exact package name** đang phát hành; xem hiện trạng tracks.
2. Đối chiếu **data-flow register** với các loại **Email, User IDs, Notes, Photos, Crash logs, Diagnostics, Device or other IDs** thực sự có.
3. Với từng type, đánh dấu **collected/shared/both**, purpose, optional/required, ephemeral nếu hợp lệ.
4. Trả lời **encryption in transit cho tất cả flows**, không chỉ server của công ty.
5. Kiểm **account deletion** và data-deletion mechanisms đúng phạm vi.
6. Đối chiếu **privacy policy/in-app disclosure/consent** với các dòng dữ liệu.
7. Kiểm **preview/public wording** và lưu bằng chứng review owner/date.

### 22.2. Kênh closed/open/prod cũng ảnh hưởng form

Google quy định **global Data safety form theo package**, bao gồm các phiên bản hiện **được phân phối trên Google Play**, với các data practices theo region/age/version. Apps chỉ có **internal testing track** có một ngoại lệ trong guidance; không suy bản thử trên **closed track** được miễn kê khai. Khi RC mới đã phát cho closed testers, data flows của RC đó phải được đánh giá trong form đúng scope.

### 22.3. Không điền bản cũ đã không còn được phân phối như mặc định

Nếu old artifact không còn được phân phối theo quy tắc Play, có thể không thuộc aggregation; tuy nhiên phải kiểm **actual track/artifact availability**, không chỉ codebase branch đã xóa SDK. Một số ngoại lệ với legacy artifacts có ngưỡng cụ thể; không tự giả rằng “rollout=0%” chắc chắn đồng nghĩa không còn thiết bị/users trong phạm vi form.

### 22.4. Một câu trả lời trống có thể là chưa kiểm, không phải No

Nếu SDK vendor chưa xác nhận xử lý IP/identifiers hoặc network tests chưa đủ, đánh dấu nội bộ **UNKNOWN/PENDING_VENDOR_REVIEW**, không tự ghi “No collect” hoặc “encrypted in transit Yes”. Form Play có thể cho lưu draft; câu trả lời gửi ra phải có căn cứ.

## 23. Các form khai quyền hạn chế: không phải mọi quyền cùng một biểu mẫu

[Google Play — Declare permissions for your app](https://support.google.com/googleplay/android-developer/answer/9214102) cho biết khi AAB có quyền nhạy cảm/hạn chế, Play Console có thể yêu cầu **Permissions Declaration Form** và review trước phát hành. Nếu đang có app bundles/active tracks cần declaration chưa xử lý, app có thể bị hạn chế publish các thay đổi khác.

### 23.1. Ví dụ Photo/Video

Một bản target 36 có **READ_MEDIA_IMAGES/VIDEO** mà chức năng chỉ chọn ảnh thì phải giải thích vì sao Photo Picker không đủ — trong fixture FieldNotes là **không có lý do hợp lệ**, nên gỡ quyền/SDK. Không “khai lý do là analytics” để giữ quyền rộng.

### 23.2. Ví dụ background location

**ACCESS_BACKGROUND_LOCATION** chỉ dùng cho use case đạt core functionality và điều kiện policy; Play có thể yêu cầu declaration, disclosure video/screenshot và mục đích theo quy trình hiện hành. App ghi chú không tracking route thì ưu tiên bỏ quyền.

### 23.3. Ví dụ exact alarm/FGS/SMS

Các quyền như **USE_EXACT_ALARM, FGS type permissions, SMS/Call Log** có tiêu chí riêng; cần xem **policy-specific page và Play Console alert** ở thời điểm upload. Không dùng một template declaration cho tất cả.

### 23.4. Không đọc lỗi Play chỉ qua thông báo chung “Rejected”

Lưu **policy name, AAB versionCode, manifest permission, declared use case, rejection reason, date và remediation owner**. “Data safety mismatch” khác “Sensitive permission not eligible” hay “target API too low”. Sửa đúng lớp để tránh nộp lại không giải quyết được.

## 24. Audit theo nhiều track/version là bắt buộc

Một package Android có thể phát hành **production v120**, **closed testing v121** và **internal test v122**, sử dụng các SDK khác nhau. Google Play Data safety là **một form toàn app/package**, không tự có bản riêng cho mỗi track.

| Version/track giả định | Bản nào đang được phân phối? | Data flows cần xét |
|---|---|---|
| **Production v120** | **Có** | Cloud Sync + CrashScope service provider + FlagLite đang chờ xác minh role/TLS. |
| **Closed test v121** | **Có** | Cloud Sync + CrashScope + FlagLite + PulseMetrics independent marketing. |
| **Internal-only v122** | Chỉ internal test | Kiểm quy tắc miễn trừ internal-only khi app exclusively internal; nếu cùng package còn prod/closed, không suy toàn app exempt. |
| **Local AAB chưa upload** | Chưa được phân phối trên Play | Phải audit trước release, nhưng local draft đơn thuần chưa tự làm Play listing thay đổi. |

### 24.1. Trường hợp form “No sharing” có thể sai dù production không có SDK

Nếu **v121 closed track** đang thu thập và **sharing** dữ liệu qua SDK marketing độc lập, form theo package cần phản ánh behavior còn phân phối, không chỉ logic production v120. Đừng che điều đó bằng việc ghi v121 “chỉ là thử nghiệm”.

### 24.2. Phải phối hợp rollout kỹ thuật với declaration

Trước khi kích hoạt v121 có new data flows, cập nhật **Data safety form/privacy policy/consent và restricted-permission declarations** đúng policy. Nếu SDK vi phạm minimum scope hoặc consent, **không nên release**; sửa logic trước, không chỉ cập nhật form.

### 24.3. Sau khi gỡ SDK khỏi code, form không tự sạch ngay

Kiểm các **active distributed artifacts** và thời điểm thay đổi có hiệu lực trên Play. Xóa SDK khỏi branch v122 nhưng v121 còn phân phối có thể khiến “No sharing” vẫn sai. Với incident, cần **pause/replace affected tracks** cùng sửa disclosure và downstream data handling.

## 25. Một audit không chỉ là dữ liệu: target API và release packaging

Từ **31/08/2026**, Google Play yêu cầu **new apps/updates thông thường target Android 16/API 36+** theo trang Android Developers, với ngoại lệ Wear/Automotive/TV/XR. Đây là **submission policy**, không đồng nghĩa thiết bị chạy Android 16 là yêu cầu tối thiểu, không tự buộc **minSdk=36**.

### 25.1. Tách compileSdk/targetSdk/minSdk

- **compileSdk:** SDK APIs/resources dùng lúc build.
- **targetSdk:** compatibility behavior/security policy của app trên các Android versions thích hợp và Store submission gate.
- **minSdk:** hệ điều hành thấp nhất app cho phép cài.

Ví dụ **compileSdk 36, targetSdk 36, minSdk 26** không có nghĩa app chạy API36 trên Android 8; API không có trên runtime cũ vẫn phải được guard theo **Build.VERSION.SDK_INT**.

### 25.2. Nâng target phải test lại permission

Android permission behavior như **notifications, media selection, FGS, foreground/background location** có điều kiện theo runtime OS và target. Không nâng target chỉ để qua Play form rồi bỏ qua **denied/limited/upgrade paths**.

### 25.3. Distribution requirements không thay Data safety

Một AAB target36 được Play chấp nhận về API level vẫn có thể bị chặn do **READ_MEDIA_IMAGES không đủ core justification** hoặc **third-party SDK data sharing chưa khai đúng**. Mỗi gate độc lập.

## 26. Fixture phát hành FieldNotes: phạm vi và giả định

**Tất cả dữ kiện trong phần 26–32 đều tổng hợp, tách biệt với bất kỳ bài FieldNotes nào khác.** App là **com.example.fieldnotes**, target API36, minSdk26; nhóm người dùng có thể viết ghi chú offline hoặc bật Cloud Sync để tạo account. Có nút **Đính kèm ảnh** chỉ chọn một ảnh, **Nhắc tôi** dùng notifications, và một lệnh **Chia sẻ** mở Android Sharesheet.

### 26.1. Bản phát hành/nhánh kiểm

| Build giả định | Track | Nội dung |
|---|---|---|
| **v120** | Production đang phân phối | Cloud Sync + CrashScope + FlagLite + Photo Picker. |
| **RC-121** | Closed testing đang phân phối | Thêm PulseMetrics marketing và MediaShelf library; có manifest/data mismatches. |
| **RC-122** | Candidate sau sửa, **chưa upload** | Loại PulseMetrics, thay MediaShelf bằng Photo Picker, cập nhật deletion web flow. |

**Không coi RC-122 đã phát hành**. Để khai form “không share” sau sửa phải kiểm **RC-121 không còn được phân phối** theo trạng thái Google Play/track, đồng thời xác minh không có SDK khác chia sẻ. Các bài thực hành sau nếu nói RC-122 “GO” là trường hợp giả định được phê duyệt riêng, không là kết quả thật.

### 26.2. SDK inventory tổng hợp

| Thành phần | Version fixture | Vai trò | Data flow / rủi ro |
|---|---|---|---|
| **CloudCore** (first-party backend code) | app v120+ | Account và sync | Email, account ID, note body và ảnh khi user bật Cloud Sync, HTTPS. |
| **CrashScope** (SDK giả định) | 2.4 | Crash reporting | Gửi Crash logs, Diagnostics và pseudonymous installation ID tới vendor **chỉ làm service provider** theo hợp đồng fixture. |
| **PulseMetrics** (SDK giả định) | 5.0 chỉ RC-121 | Marketing analytics | Auto-init, gửi hashed account ID, app taps, Advertising ID cho vendor **tạo cross-client marketing profiles**. |
| **MediaShelf** (SDK giả định) | 1.3 chỉ RC-121 | Custom photo library browser | Manifest tự thêm READ_MEDIA_IMAGES/VIDEO mặc dù app chỉ chọn một ảnh. |
| **FlagLite** (SDK giả định) | 3.2 | Remote configuration | Gửi app installation ID tới vendor; **service-provider relationship phải được xác minh bằng hợp đồng và logs**, nếu thiếu vẫn UNKNOWN. |

### 26.3. Điều được khẳng định và chưa được khẳng định

Trong fixture, **CrashScope** có hợp đồng service provider, không dùng dữ liệu để marketing độc lập; **PulseMetrics** chắc chắn dùng data độc lập cho cross-client advertising. **FlagLite** hiện chưa có bằng chứng đầy đủ, nên không được tự gắn sharing=No hoặc transport encryption=Yes chỉ vì nó gọi là “remote config”.

### 26.4. Data safety hiện tại giả định của team

Play form v120 đã khai **Email, User IDs, Other user-generated content, Photos collected** khi sync; team ghi **“No data shared”**, ghi **“all data encrypted in transit Yes”**, nhưng **bỏ sót Crash logs/Diagnostics/Device ID từ CrashScope** và thiếu **web account deletion resource**. Khi RC-121 closed được phân phối, form càng thiếu **PulseMetrics sharing**. Đây là **hai nhóm sai khác độc lập**, cần sửa dựa vào hành vi thực.

## 27. Dữ liệu luân chuyển trong fixture: sáu flows

| Flow ID | Trigger | Data | Destination | Tình trạng ban đầu |
|---|---|---|---|---|
| **F01** | User viết note offline, không bật sync | Note content, selected photo (nếu có) | Local DB/app storage | Local-only, không là collection từ hành vi này. |
| **F02** | User chọn bật Cloud Sync | Email, User IDs, note bodies, selected photo | First-party CloudCore server | **Collected**, optional theo user control fixture, App functionality/Account management. |
| **F03** | App crash/diagnostic auto-report | Crash logs, Diagnostics, installation ID | CrashScope service provider | **Collected**, sharing exception có điều kiện, purpose Analytics. |
| **F04** | RC-121 app cold launch | Hashed account ID, taps, Advertising ID | PulseMetrics vendor độc lập | **Collected + Shared**, không optional vì auto-init; marketing/analytics. |
| **F05** | RC-121 MediaShelf custom picker | Broad photos permission declared | Android permission layer; chưa chứng minh ảnh được truyền | Policy overreach; declaration cần justification hoặc bỏ quyền. |
| **F06** | Remote config init | Installation ID | FlagLite vendor | **Collected**; sharing và TLS vẫn **UNKNOWN** cho tới khi verify. |

### 27.1. F05 là permission finding, không tự là data collection finding

Manifest có **READ_MEDIA_IMAGES** cho biết app có khả năng xin broad media access, nhưng không tự chứng minh SDK upload photos. Nếu SDK chỉ đọc media locally, **collection=No cho chính hành vi local ấy**; tuy nhiên Play photo/video permission policy vẫn phải được giải quyết.

### 27.2. F04 có cả collected và shared

Data được SDK gửi off-device (collected) và bên nhận là **independent third party** dùng cho cross-client marketing (shared). Hash account ID vẫn có thể là **User IDs** vì vendor liên kết user, không phải anonymized. Advertising ID thuộc **Device or other IDs**; taps là **App interactions**.

### 27.3. F03 là service provider có điều kiện

Trong fixture đã xác minh CrashScope xử lý theo chỉ thị của FieldNotes; theo Google sharing exception, có thể **không khai sharing**, nhưng **Crash logs/Diagnostics/installation ID vẫn collected**. Nếu vendor thực tế dùng thông tin cho mục đích riêng, phải đánh giá lại role.

### 27.4. F06 không được mặc định không collect

Remote configuration có thể tưởng “chỉ tải JSON” nhưng nếu request truyền **installation ID**, đó là user/device identifier off-device. Nếu vendor chưa trả lời retention/role/TLS, trạng thái phải là **PENDING_VENDOR_REVIEW** và bản release không nên tự khai câu trả lời chắc chắn.

## 28. Permission manifest của RC-121 và remediation RC-122

### 28.1. Manifest giả định sau merger

| Permission/feature | Owner trong fixture | Cần cho FieldNotes? | Kết luận |
|---|---|---|---|
| **INTERNET** | App/SDKs | Có Cloud Sync/diagnostics | Giữ, audit mọi endpoints. |
| **POST_NOTIFICATIONS** | App reminders | Có khi user bật reminder | Giữ, xin đúng ngữ cảnh. |
| **READ_MEDIA_IMAGES** | MediaShelf | **Không**, Photo Picker đủ | **Remove/refactor**, không khai broad quyền cho vui. |
| **READ_MEDIA_VIDEO** | MediaShelf | **Không**, app chỉ chọn ảnh | **Remove/refactor**. |
| **com.google.android.gms.permission.AD_ID** | PulseMetrics | **Không** sau khi bỏ marketing SDK | **Remove/verify** khỏi final merged manifest. |

### 28.2. Hành động chính cho RC-122

1. **Loại PulseMetrics SDK** hoặc bảo đảm không còn hành vi independent marketing và phiên bản đã phát bị xử lý theo policy. Trong fixture chọn **remove**.
2. **Loại MediaShelf**/đổi sang **Android Photo Picker**, không còn lý do giữ broad media permissions.
3. **Audit FlagLite**: yêu cầu vendor cung cấp Data safety guidance, role/DPA, TLS và data retention; nếu không xác minh được, **remove hoặc block release**.
4. **Cập nhật Data safety** gồm Crash logs/Diagnostics/Device IDs và flows hiện có, không khai “No collect”.
5. **Hoàn thiện in-app + web account deletion**, cập nhật privacy policy, thử real deletion flow.
6. **Kiểm track distribution**: RC-121 còn active thì “No sharing” có thể chưa đúng dù RC-122 đã sạch.
7. **Build AAB mới**, kiểm final merged manifest và runtime network evidence trước khi xem xét phát hành.

### 28.3. Trạng thái nội bộ của review

| Issue ID | Vấn đề | Severity minh họa | Owner | State trước sửa |
|---|---|---|---|---|
| **R01** | PulseMetrics independent sharing chưa khai | Critical policy/data risk | Privacy + Android | **BLOCKER** |
| **R02** | Broad photo permissions không cần | High permission-policy risk | Android | **BLOCKER** |
| **R03** | CrashScope data types thiếu | High disclosure risk | Privacy | **BLOCKER** |
| **R04** | FlagLite role/TLS chưa xác minh | High unknown third-party risk | SDK vendor owner | **BLOCKER** |
| **R05** | Không có web account deletion resource | High user-data policy risk | Backend + Privacy | **BLOCKER** |

**Mức severity do fixture tự đặt**, không phải Google Play đã chấm các lỗi này. Một việc chỉ được **CLOSED_VERIFIED** khi có artifact/tests/form evidence, không chỉ có PR sửa source.

## 29. Điền Data safety cho fixture sau khi bằng chứng đầy đủ

Bảng sau là **mapping candidate để review**, không phải form đã gửi. Mọi kết luận giả định các SDK/flows có đúng hành vi và contracts như mô tả, các SDK bị loại khỏi **tất cả artifacts cần tính** và **FlagLite đã được xác minh service provider/TLS**. Nếu các điều kiện chưa đạt, giữ **UNKNOWN/BLOCKED**.

| Data safety type | Source fixture | Collected? | Shared? | Purpose | Optionality |
|---|---|---|---|---|---|
| **Email address** | F02 Cloud Sync | Có khi bật Sync | Không (first party) | Account management/App functionality | Optional nếu user luôn có offline mode và kiểm chứng được. |
| **User IDs** | F02 Cloud Sync | Có khi bật Sync | Không (first party) | Account management/App functionality | Optional theo điều kiện user control. |
| **Other user-generated content** | F02 note body | Có khi bật Sync | Không (first party) | App functionality | Optional nếu user không bật Sync thì không truyền. |
| **Photos** | F02 selected attachment | Có khi bật Sync ảnh | Không (first party) | App functionality | Optional: chọn ảnh và bật Sync là user choice. |
| **Crash logs** | F03 CrashScope | Có | Không theo service-provider exception | Analytics/diagnostics | Required nếu auto-upload, không có opt-out. |
| **Diagnostics** | F03 CrashScope | Có | Không theo service-provider exception | Analytics/diagnostics | Required nếu auto-upload. |
| **Device or other IDs** | F03 CrashScope + F06 FlagLite | Có | Không **chỉ nếu** FlagLite cũng xác minh là service provider | Analytics/App functionality | Required nếu SDK tự gửi lúc start. |

### 29.1. RC-121 vẫn làm hình thức “No sharing” không an toàn

Nếu RC-121 **closed track còn đang phân phối**, thêm **User IDs, App interactions, Device or other IDs** từ F04 với **collected + shared** và mục đích Analytics/Advertising or marketing theo use case. Không đánh dấu **No sharing** chỉ vì RC-122 đã bỏ SDK mà chưa xác minh track RC-121.

### 29.2. Approximate location từ IP phải xác minh bằng evidence

Fixture **chưa biết** PulseMetrics/FlagLite có suy ra vị trí từ IP hay không. Không tự thêm **Approximate location** khi không có căn cứ, nhưng cũng không tự khẳng định “Location=No” nếu vendor chưa trả lời. Nếu thực tế vendor suy ra khu vực từ IP, cần map đúng Location type theo Google.

### 29.3. Purpose và optionality là thuộc tính của từng flow

**Email optional cho Cloud Sync** không làm **Crash logs** trở thành optional. Một **Device ID** có thể được hai SDK gửi với mục đích khác nhau, cần khai đủ mục đích và dữ liệu; đừng ép mọi type chỉ có một purpose.

### 29.4. Global encryption question cần bằng chứng trước khi chọn Yes

Giả định first-party CloudCore và CrashScope dùng HTTPS nhưng **FlagLite chưa xác minh TLS**. Chưa thể trả lời “all data encrypted in transit Yes”. Nếu FlagLite có HTTP plaintext với installation ID, **không được claim all encrypted**, và có thể phải sửa bảo mật trước release.

## 30. Nguồn sự thật của form: các bảng dữ liệu phải liên kết với nhau

~~~mermaid
flowchart TD
    ART["AAB hash + merged manifest"] --> PERM["Permission register"]
    ART --> SDK["SDK version inventory"]
    SDK --> FLOWS["Observed + documented data flows"]
    PERM --> FORM["Play restricted permission declarations"]
    FLOWS --> TYPES["Data safety type + purpose + sharing decision"]
    TYPES --> FORM2["Data safety form"]
    FLOWS --> PP["Privacy policy + in-app consent"]
    FLOWS --> DELETE["Account/data deletion mechanism"]
    FORM --> GATE["Release gate"]
    FORM2 --> GATE
    PP --> GATE
    DELETE --> GATE
~~~

### 30.1. Change Register là nơi đánh dấu nguyên nhân

Một PR loại MediaShelf phải link tới **READ_MEDIA_IMAGES/VIDEO source**, Photo Picker replacement tests và final AAB permissions. Một PR loại PulseMetrics phải link tới **dependency graph, network traces, consent/deletion impact** và **Play track replacement plan**.

### 30.2. Theo dõi thay đổi quyền và dữ liệu riêng

Nếu permission được loại nhưng SDK vẫn gửi ID, **permission finding** có thể đóng nhưng **data collection finding** chưa. Nếu SDK được remove nhưng app code vẫn upload notes first-party, **Data safety still collects notes**. Mỗi issue cần oracle riêng.

### 30.3. Không để Play Console trở thành môi trường đo đạc

Biểu mẫu chỉ nhận lời khai; không tự phát hiện mọi data transfer, không biết đủ SDK contracts, không kiểm consent timing. Developer phải chuẩn bị **sự thật kỹ thuật** trước khi điền; Google nêu trách nhiệm khai đủ thuộc developer.

## 31. Kiểm thử dynamic data flows có tôn trọng quyền riêng tư

Với bản Release Candidate trong môi trường test có quyền, dùng **synthetic test accounts, canary endpoints và network inspection an toàn** để kiểm khi nào SDK gửi dữ liệu. Không thu traffic của users thật hoặc bypass TLS của ứng dụng khách mà không có quyền.

### 31.1. Các trạng thái khởi động cần test

| Setup | Điều cần quan sát |
|---|---|
| Fresh install, trước user consent | SDK có **auto-init** gửi ID hoặc event không? |
| Offline mode, chưa tạo account | Có SDK diagnostics/remote config gửi dữ liệu dù notes vẫn local? |
| Consent denied/analytics opt-out | SDK còn gửi marketing data/taps không? |
| Bật Cloud Sync | Chỉ fields cần thiết được gửi first-party? TLS? |
| Photo Picker canceled | Không có ảnh nào gửi/ghi sai? |
| User bật attachment + Sync | Photos upload theo đúng intent, permission/scope và type. |
| App bị crash trên test fixture | Crash reports có chứa note body/email/token trong custom keys không? |
| Revoke permission trong Settings | App dừng sensitive access và không crash? |
| Logout/account deletion | Old SDK tasks/callbacks có gửi USER-A dưới session USER-B không? |

### 31.2. Capture endpoints không chứng minh payload nếu TLS

TLS network trace có thể cho hostname/kết nối nhưng không cho payload plaintext. Dùng **approved test environment, SDK debug logs có redaction, proxy setup có authorization, server-side test capture**; không tắt certificate checks trên production build và không cho đội test xuất private tokens ra logs.

### 31.3. Không dựa vào “không thấy request trong 10 giây”

SDK có thể upload **batched events, delayed periodic tasks, only-on-crash paths, network retry hoặc remote config gating**. Test **offline→online, foreground→background, cold/warm start, account switch và minimum observation window có ghi rõ**. “NOT_OBSERVED” là bằng chứng hạn chế, không tự bằng “NEVER_SENDS”.

### 31.4. Dữ liệu và recipient là hai chiều

Nếu SDK gửi installation ID tới vendor nhưng vendor chỉ xử lý theo chỉ thị developer, **collected vẫn có**, sharing cần xác minh service provider exception. Không gắn sharing=Yes chỉ vì domain khác, cũng không gắn No chỉ vì SDK tên “Crash” thay vì “Ads”.

## 32. Một pipeline kiểm quyền/dependency cho Android Release

Lệnh bên dưới là **ví dụ cho dự án Gradle/AndroidX thực**, **không được chạy tại STEP 4**. Tên task/variant và cấu hình phụ thuộc Android Gradle Plugin, product flavors và nơi đặt dependency; thay bằng project thật và bảo vệ outputs.

~~~bash
# Xây release bundle theo dự án thật; không phải lệnh đã thực thi.
./gradlew :app:bundleRelease

# Dependency graph của release variant (tên config tùy project/AGP).
./gradlew :app:dependencies --configuration releaseRuntimeClasspath

# Chẩn đoán vì sao một SDK được kéo vào build.
./gradlew :app:dependencyInsight \
  --dependency example.media:shelf \
  --configuration releaseRuntimeClasspath

# Lint release variant, hỗ trợ finding NewApi/permission/manifest.
./gradlew :app:lintRelease
~~~

**Các lệnh chỉ minh họa**; không có mã nguồn Gradle project/actual AAB trong assignment này. Không nói “CI PASS” nếu các task chưa được chạy.

### 32.1. Android Studio Merged Manifest

Mở **AndroidManifest.xml → Merged Manifest** của đúng variant để thấy **permission/component đến từ library nào**. Bản này cần đối chiếu với **AAB upload thực**, không chỉ một phiên bản build local trước khi signing/export.

### 32.2. Kiểm manifest đóng gói bằng bundletool

~~~bash
# Ví dụ tool chuẩn bundletool, yêu cầu bundletool được cài.
bundletool dump manifest \
  --bundle=/path/to/app-release.aab \
  --module=base \
  --output=/path/to/manifest-base.xml
~~~

**AAB có thể có nhiều feature modules/manifests**, nên inspect cả modules cần thiết với App Bundle của app nếu có. **Output path phải được chọn bên ngoài các tệp bài học được giao** trong quy trình thực; ở STEP 4 không chạy. Nếu các manifest binary/merged cần decode khác, dùng Android Studio/AGP tooling đúng version thay vì tự suy permissions từ source.

### 32.3. Báo cáo permission diff theo bản phát hành

~~~text
Fixture comparison — not executed:

RC-121:
  INTERNET
  POST_NOTIFICATIONS
  READ_MEDIA_IMAGES          <- MediaShelf
  READ_MEDIA_VIDEO           <- MediaShelf
  com.google.android.gms.permission.AD_ID <- PulseMetrics

RC-122 expected after removal:
  INTERNET
  POST_NOTIFICATIONS

Release gate: verify against actual merged manifest / AAB
result: NOT_RUN
~~~

### 32.4. Đừng tin một regex grep trên repository

Permission có thể đến từ **transitive AAR**, manifest overlays và generated components. Nếu grep app/src chỉ thấy INTERNET, chưa thể nói bundle không có READ_MEDIA. Dùng **resolved variant artifact** và merger report.

## 33. Kiểm khác biệt Data safety khi update SDK

Một SDK version bump có thể đổi **data types, SDK init timing, recipients, retention và permissions**, nên cần xem như privacy-impacting change dù không có compiler warnings.

### 33.1. Quy trình vendor questionnaire

| Câu hỏi | Bằng chứng cần |
|---|---|
| Version này có tự thu ID không? | Default config + runtime test. |
| Có dùng IP để suy location không? | Vendor data handling statement + trace/contract. |
| Vendor là service provider hay có independent use? | Contract/DPA và policies hiện hành. |
| Dữ liệu đi tới bên khác nữa không? | Subprocessors, server-to-server transfers. |
| Có opt-out trước network init không? | API/docs + fresh-install test. |
| Có dùng dữ liệu để quảng cáo/profiling không? | Purpose breakdown, customer agreements. |
| Retention, deletion request và export là gì? | DPA, deletion SLA, test evidence. |
| Mọi flows có TLS không? | Vendor security docs và observed network behavior. |
| SDK tự thêm permission/provider/service nào? | Manifest merger report + AAB. |

### 33.2. Không có vendor response là một trạng thái cần quản lý

Nếu vendor không chứng minh được **purpose/retention/role** của dữ liệu nhạy cảm, nhóm không thể tự điền Data safety dựa trên suy đoán. Chọn **PENDING_VENDOR_REVIEW**, tìm SDK khác hoặc bỏ chức năng trước phát hành theo policy của team.

### 33.3. Một SDK SDK Index có dữ liệu khác config dự án

Google Play SDK Index cung cấp links/vendor guidance, không thay **custom settings** của app. Với CrashScope, nếu app gắn raw note body vào crash logs, vendor docs mặc định không còn phản ánh data type thực.

## 34. Release gates cho quyền, SDK và khai báo dữ liệu

Một candidate chỉ được đề xuất **GO** khi các điều kiện dưới đây có evidence thật:

1. **Permission scope:** final AAB không chứa quyền ngoài core functionality; restricted permissions đã được approved hoặc loại bỏ.
2. **SDK inventory:** direct/transitive SDKs được review, version pinned, high-risk vendor relationships có câu trả lời.
3. **Data-flow completeness:** every network/data path có data types, recipients, purposes, optionality, encryption và retention hợp lý.
4. **Data safety:** form/preview đúng các versions còn phân phối, không che SDK sharing.
5. **Privacy policy:** trong app + store listing và các disclosure/consents khớp hành vi.
6. **Deletion:** account deletion in-app/web resource, associated data/backend/service providers được xử lý theo policy.
7. **Runtime:** test denied/revoked permissions, photo picker, SDK opt-out, Cloud Sync, crash reporting bằng synthetic data.
8. **Distribution:** Play target API và SDK policies theo thời điểm upload, forms/track statuses đã được kiểm.
9. **Evidence:** owner approval, exact AAB hash, test results, vendor answers và immutable audit history.

### 34.1. Dừng release ngay khi vi phạm critical data/security invariant

Một SDK gửi **hashed User ID và Advertising ID để xây independent advertising profile** dù product không hề disclosure/consent phù hợp là **policy/privacy blocker**. Một AAB chứa READ_MEDIA_IMAGES do SDK không dùng là **restricted permission blocker** nếu không đủ điều kiện broad access. Không “miễn trừ” bằng cách hạ tỷ lệ pass rate.

### 34.2. Không để mỗi team chỉ review phần mình

Android dev biết manifest, privacy owner biết Data safety, backend biết data retention, product biết consent UX, SDK owner biết vendor settings, release owner biết Play track. Phải có **joint review**, tránh một nhóm ký “No sharing” khi nhóm khác đã bật SDK marketing.

### 34.3. Chưa có evidence không bằng PASS

Nếu chưa xem final AAB hoặc chưa nhận FlagLite TLS/role confirmation, kết quả là **NOT_VERIFIED/BLOCKED**, không dùng “No observed error” làm thành công. Một test infrastructure không chạy được là **INFRA_BLOCKED**, không tự trở thành product FAIL hay PASS.

## 35. Ma trận 60 ca nghiệm thu từ permission tới Data safety

**E01–E60 là test cases được thiết kế, không phải 60 tests đã chạy.** Mỗi case cần ghi **app build/variant, OS/device, Play policy snapshot date, input/steps, expected/actual, outcome và evidence** khi triển khai. Những case có kỳ vọng **REJECT/BLOCK** có thể **PASS** khi cơ chế thực sự chặn hành vi không hợp lệ.

| ID | Setup/điều cần kiểm | Expected |
|---|---|---|
| **E01** | RC Android thông thường upload 15/12/2026 target API36 | Đáp ứng target API submission threshold được tham chiếu. |
| **E02** | Wear OS build target35 | Áp ngoại lệ form factor, không gán yêu cầu API36 của phone. |
| **E03** | Target36 nhưng chạy runtime Android12 | API cần guard, target không tạo symbol trên OS cũ. |
| **E04** | Local Debug không có READ_MEDIA, Release AAB có từ SDK | Audit final variant phát hiện quyền. |
| **E05** | MediaShelf AAR thêm READ_MEDIA_IMAGES | Merger report chỉ rõ SDK owner. |
| **E06** | MediaShelf thêm READ_MEDIA_VIDEO không dùng | Reject/replace, không giữ để dự phòng. |
| **E07** | tools:node=remove nhưng SDK vẫn gọi broad access | Runtime/API test phát hiện feature fail, cần sửa SDK. |
| **E08** | AAB module khác cũng có permissions | Inspect mọi module liên quan, không chỉ base theo tên. |
| **E09** | PulseMetrics thêm AD_ID khi app không cần | Sau removal, final AAB không còn quyền không cần. |
| **E10** | App INTERNET permission | Không tự khẳng định user-data collection hay no collection. |
| **E11** | Bundle hash khác bản inspect | Evidence invalid cho artifact upload. |
| **E12** | v120 prod, v121 closed có SDK khác | Track/version inventory đầy đủ. |
| **E13** | User dùng Photo Picker chỉ chọn một ảnh | Không cần READ_MEDIA_IMAGES cho flow này. |
| **E14** | Photo Picker trả null do user Cancel | Không tự upload ảnh/trạng thái sai. |
| **E15** | Android14 limited photos access | App không giả toàn thư viện đã được grant. |
| **E16** | User chọn ảnh rồi bật Cloud Sync | Photos thuộc data type collected theo flow upload. |
| **E17** | Android13 notifications fresh install denied | Reminder graceful degradation, không crash. |
| **E18** | User revoke notifications sau khi app đã chạy | App xử lý quyền thay đổi, không giả delivered. |
| **E19** | App notes không theo dõi vị trí nhưng SDK thêm BACKGROUND_LOCATION | Remove/restrict, không khai core tracking giả. |
| **E20** | App cho gắn vị trí một lần | Foreground/minimum scope, xử lý approximate/denied. |
| **E21** | Mô tả policy Android17 location button vào ngày 15/12/2026 | Đúng là upcoming 27/01/2027 trong scope, không nói đã enforce. |
| **E22** | App notes target36 thấy permission Local Network API37 | Không tự thêm quyền/API tương lai vào artifact. |
| **E23** | App chỉ sync deferrable nhưng khai FGS type location | Reject unnecessary FGS, WorkManager phù hợp hơn. |
| **E24** | App xin MANAGE_EXTERNAL_STORAGE để chọn 1 file | Không đủ justification; SAF/Picker alternative. |
| **E25** | App xin READ_CALL_LOG để account verification trong policy mới 2027 | Lập migration sang API thay thế trước effective date. |
| **E26** | SMS/Call Log restricted permission hiện có | Kiểm default-handler/use case/declaration theo active policy. |
| **E27** | App dùng broad contacts chỉ để chọn một người | System Contacts Picker/narrow intent nếu đủ. |
| **E28** | SDK dùng Accessibility API để thao tác không minh bạch | Policy/security review và không lách user control. |
| **E29** | MediaShelf transitive dependency nhưng không có trong app direct list | SDK inventory nhận diện transitive artifact. |
| **E30** | Native .so tự gửi network events | SDK/network audit không chỉ tìm Kotlin Retrofit calls. |
| **E31** | SDK auto-init trước Activity/consent | Fresh-start test phát hiện actual transmission. |
| **E32** | SDK marketing được “disable UI” nhưng auto init còn gửi ID | Block/no optionality claim. |
| **E33** | CrashScope v2.4 vendor docs ghi Crash logs | Runtime verify thêm Device ID, custom keys. |
| **E34** | CrashScope xử lý chỉ thay mặt developer | Collection Yes, sharing exception nếu hợp đồng và behavior đúng. |
| **E35** | PulseMetrics tạo cross-client ads profiles | Collected + Shared, vendor không phải service provider cho use case ấy. |
| **E36** | PulseMetrics hashed account ID có khả năng liên kết user | User IDs vẫn là collected, không anonymous. |
| **E37** | PulseMetrics gửi Advertising ID | Device or other IDs data type, purpose cần review. |
| **E38** | FlagLite gửi installation ID nhưng vendor chưa trả role/TLS | UNKNOWN/BLOCKED, không giả no sharing/encrypted Yes. |
| **E39** | SDK Index có vendor guidance | Dùng làm input, không tự chứng nhận app compliant. |
| **E40** | SDK nâng version tự bật telemetry mới | Change Register/Data safety regression review. |
| **E41** | F01 note chỉ local, không network | Không collected từ flow đó. |
| **E42** | F02 first-party sync email/user ID | Collected, không mặc định shared third party. |
| **E43** | F02 note body sync | Other user-generated content theo type definition. |
| **E44** | F02 ảnh sync từ Photo Picker | Photos collected dù không xin READ_MEDIA. |
| **E45** | F03 crash logs+diagnostics | App info and performance types, purpose Analytics. |
| **E46** | F03 pseudonymous installation ID | Device or other IDs phải công bố khi transmitted. |
| **E47** | Vendor IP được dùng để suy location | Map Location type nếu thực sự infer; không đoán khi chưa có evidence. |
| **E48** | Data được xử lý ở server persistent logs | Không khai ephemeral chỉ vì request kết thúc nhanh. |
| **E49** | TLS tới first-party server, developer vẫn đọc note | Không tự là E2EE exception. |
| **E50** | FlagLite TLS chưa xác minh | Không khai all flows encrypted in transit Yes. |
| **E51** | Crash SDK automatically collected, user không có opt-out | Không khai Crash logs optional. |
| **E52** | Cloud Sync opt-in, mọi user đều có offline mode | User-generated content có thể optional nếu implementation đúng. |
| **E53** | v121 closed còn sharing, v120 prod không sharing | Global Data safety form phải xét v121. |
| **E54** | App chỉ nội bộ internal testing, không các track khác | Kiểm exception guidance; không áp nhầm cho closed/prod. |
| **E55** | Account creation tồn tại trong app | Có in-app path và web resource account deletion. |
| **E56** | Xóa account chỉ log out, không xóa server data | Deletion requirement chưa đáp ứng. |
| **E57** | Privacy policy thiếu CrashScope Device IDs | Update policy theo actual flow; không chỉ form. |
| **E58** | Play Console permission declaration thiếu cho quyền hạn chế | Giải trình hợp lệ hoặc gỡ quyền trước publish. |
| **E59** | RC-122 đã sửa nhưng v121 closed vẫn distributed | Không tuyên bố No sharing tới khi track status/evidence cho phép. |
| **E60** | RC-02 passes; RC-01 history có failures | Giữ separate runs/evidence, không sửa lịch sử. |

### 35.1. Phân nhóm kiểm thử

**E01–E12** kiểm artifact, target và manifest; **E13–E28** kiểm minimum scope/platform permissions; **E29–E40** kiểm SDKs; **E41–E52** kiểm Data safety semantics; **E53–E60** kiểm Play tracks, privacy và release governance.

### 35.2. Case kỹ thuật và case thủ tục đều phải có bằng chứng

E05 có thể chứng minh qua **manifest merger report**, E35 cần **SDK vendor purpose/contract + observed transfer**, E55 cần **in-app/web deletion end-to-end test**. Không đòi một screenshot manifest thay cho mọi loại bằng chứng.

### 35.3. Negative test PASS khác product compliance PASS

Một test có expected outcome là **SDK bị block trước consent** có thể PASS khi app chặn đúng; nếu app thực sự gửi user ID, case phải **FAIL**. Một test kiểm “Play form báo lỗi vì thiếu declaration” có thể PASS về khả năng phát hiện, nhưng release vẫn **NO-GO** cho đến khi form/permission được sửa.

### 35.4. Kiểm permission behavior trên đúng OS

Photo Picker, media selection, notifications và location có OS/target differences. Lên matrix **Android 12/API31, Android13/API33, Android14/API34, Android15/API35, Android16/API36** theo audience và scope; không cần ép mọi case chạy mọi OS nếu feature không tồn tại, nhưng phải ghi **NOT_APPLICABLE** có căn cứ thay vì coi PASS.

## 36. Hai mươi kịch bản Gherkin cho kiểm soát release

Các kịch bản sau là **acceptance designs**, chưa có step definitions, Play Console access hoặc Android device execution. **Then = expected**, không chứng minh app đã làm đúng. Dùng account/SDK/bundle IDs tổng hợp của FieldNotes; không lấy data từ người dùng sản xuất.

~~~gherkin
Feature: Android release permission SDK and Data safety review

  Scenario: Inspect final release manifest rather than source manifest
    Given RC-121 has a release AAB with MediaShelf dependency
    When the team inspects the merged release manifest
    Then READ_MEDIA_IMAGES and READ_MEDIA_VIDEO are found
    And the permissions are attributed to the contributing SDK

  Scenario: Photo Picker replaces broad image access
    Given FieldNotes only needs one user-selected photo for a note
    And RC-122 has replaced MediaShelf with Android Photo Picker
    When the release manifest is inspected and photo selection tested
    Then broad media permissions are absent
    And the user can select or cancel a photo without unexpected access

  Scenario: Photo Picker permission absence does not eliminate data collection
    Given a user selects a photo via Android Photo Picker
    And then enables Cloud Sync for that note
    When the photo is transmitted to a first-party server
    Then Photos is evaluated as a collected Data safety type
    And no broad library permission is required solely for that selection

  Scenario: Offline note content is not sent off device
    Given the user has disabled Cloud Sync
    And note N01 is stored only in local app storage
    When the note is saved
    Then no first-party upload of N01 occurs
    And other SDK telemetry is evaluated independently

  Scenario: First-party sync still constitutes collection
    Given the user explicitly enabled Cloud Sync
    When FieldNotes sends email account ID and note body to its server
    Then those data types are classified as collected
    And first-party receipt alone is not classified as third-party sharing

  Scenario: Crash reporting service provider is still collection
    Given CrashScope handles data only for FieldNotes under approved instructions
    When CrashScope transmits crash logs and installation ID off device
    Then Crash logs and Device or other IDs are collected
    And sharing is assessed using the verified service-provider exception

  Scenario: Independent marketing SDK data use must be disclosed
    Given PulseMetrics creates independent cross-client advertising profiles
    When it transmits a linked hashed user ID advertising ID and taps
    Then User IDs Device or other IDs and App interactions are collected
    And their independent transfer is assessed as sharing

  Scenario: An SDK must not transmit before promised consent
    Given the user has not opted into marketing analytics
    When RC-121 starts with PulseMetrics auto-initialization
    Then unexpected marketing data transmission fails the privacy gate
    And disabling the visible UI alone is not accepted as remediation

  Scenario: Pseudonymous identifiers remain in scope
    Given an SDK sends a hashed account ID that can be re-linked to a user
    When the Data safety team classifies the identifier
    Then it is not treated as fully anonymous
    And the appropriate User IDs type is considered

  Scenario: Vendor role unknown prevents No sharing claim
    Given FlagLite transmits installation ID to an external vendor
    And no verified vendor contract explains downstream use
    When the reviewer assesses sharing
    Then the result remains PENDING_VENDOR_REVIEW
    And No sharing is not asserted without evidence

  Scenario: Encryption in transit must cover every data flow
    Given first-party Cloud Sync and CrashScope are verified HTTPS
    But FlagLite transport encryption is unknown
    When the team answers the global transit encryption question
    Then the answer is blocked pending evidence
    And no unsupported all-encrypted claim is submitted

  Scenario: E2EE exception is not the same as HTTPS
    Given FieldNotes sends readable note bodies to its own HTTPS server
    When the team checks the E2EE collection exception
    Then ordinary HTTPS is not treated as end-to-end encryption
    And the note body remains a collected data type

  Scenario: Android notifications denied path remains usable
    Given Android 13 or newer grants the user a choice on notifications
    When the user denies the notification permission
    Then FieldNotes does not crash or claim the reminder was displayed
    And local note storage remains available

  Scenario: Location scope must match a user action
    Given FieldNotes only needs a one-time note location
    When a third-party library requests background location
    Then the permission is escalated for removal or redesign
    And the team does not invent a background tracking core use case

  Scenario: Future policy is not marked already enforced
    Given the audit date is 2026-12-15
    When the team reads the announced 2027-01-27 location change
    Then the record marks the requirement as upcoming
    And target Android 17 conditions are not applied unconditionally to target 36

  Scenario: Closed testing data affects the global Data safety form
    Given v120 production does not include PulseMetrics
    And v121 closed testing still distributes PulseMetrics
    When the package Data safety form is reviewed
    Then v121 data collection and sharing are included in the analysis
    And production-only declarations are not assumed complete

  Scenario: A privacy policy is not a substitute for Data safety
    Given FieldNotes links a privacy policy from inside the app
    When CrashScope transmits installation ID and crash reports
    Then Data safety still includes all applicable data types
    And in-app policy and disclosures remain consistent with behavior

  Scenario: Account deletion needs app and web request paths
    Given FieldNotes allows creating an account from the application
    When a user requests deletion after uninstalling the app
    Then a web resource permits the user to initiate the request
    And associated data and service-provider requests follow the deletion policy

  Scenario: Release gate rejects broad permissions and undisclosed sharing
    Given RC-121 contains MediaShelf broad photo permissions
    And PulseMetrics independent sharing is undeclared
    When the release owner evaluates mandatory privacy gates
    Then the release decision is NO_GO
    And passing unit tests does not override these blockers

  Scenario: A new release candidate keeps old failures immutable
    Given RC-121 has documented privacy and permission failures
    And RC-122 contains changes with new execution evidence
    When RC-122 is approved by the release owner
    Then a distinct build run and evidence record are stored
    And RC-121 failures are not overwritten as PASS
~~~

### 36.1. Gherkin có thể test tới đâu?

Pure unit tests có thể kiểm **permission-review rules, data-type mappings và release thresholds**. Nhưng SDK initialization, real network transfers, Android permission dialogs và Play Console form processing đòi **integration/device/Console checks**. Không biến mô hình Gherkin thành giấy chứng nhận Google Play đã approve.

### 36.2. Acceptance data phải nhất quán với package đang audit

Test v120 production không thay thế v121 closed; test Android API33 không thay permission behavior API36. Mỗi scenario phải gắn **build ID, track, OS/target, SDK versions và network setup** khi chạy.

### 36.3. Negative scenarios có thể PASS dù release vẫn NO-GO

Một test cố ý kiểm “báo lỗi khi media permission không hợp lệ” có thể PASS vì hệ thống phát hiện đúng; release vẫn **NO-GO** cho tới khi quyền bị loại hoặc declaration hợp lệ. Test outcome và release verdict là hai thứ khác nhau.

## 37. Bài thực hành độc lập P1–P9

### 37.1. Quy ước chung

Các bài **P1–P9 độc lập**. Chỉ sử dụng thông tin tổng hợp ở mục 26–28 cùng dữ kiện riêng mỗi bài. **Không cộng dồn số lượng test, users, request hoặc SDKs giữa những tình huống độc lập**. Ngày audit mặc định là **15/12/2026**. Khi một thông tin như vendor role/transport chưa được xác nhận, đáp án đúng là **UNKNOWN/PENDING_REVIEW**, không tự suy Yes/No. Lời giải tự đối chiếu ở mục 38.

### 37.2. P1 — Phân biệt platform, Play và Data safety

Một app ghi chú chạy Android 16, target API36, các chức năng: **chọn một ảnh qua Photo Picker, bật lời nhắc notifications, Cloud Sync tùy chọn, không đọc contacts/location**. SDK MediaShelf tự thêm **READ_MEDIA_IMAGES, READ_MEDIA_VIDEO** và SDK PulseMetrics thêm **AD_ID**.

**Yêu cầu:**

1. Lập bảng các permissions **INTERNET, POST_NOTIFICATIONS, READ_MEDIA_IMAGES, READ_MEDIA_VIDEO, AD_ID** với owner, core need, loại review.
2. Phân biệt **OS runtime grant, Play restricted permission justification và Data safety disclosure**.
3. Đề xuất cách loại media permissions an toàn, test riêng Photo Picker/selected/denied/cancel.
4. Khi người dùng bật Cloud Sync tải ảnh lên server, **Photos data type** có còn cần khai không nếu Photo Picker không xin broad permission?
5. Nêu vì sao build successful chưa đủ tuyên bố Play release eligible.

### 37.3. P2 — Phân loại sáu luồng dữ liệu

**Fixture độc lập F01–F06** như mục 27. Giả sử:

- CrashScope là service provider đúng nghĩa và chỉ xử lý theo chỉ thị developer.
- PulseMetrics sử dụng data để tạo quảng cáo cross-client, không là service provider.
- FlagLite gửi installation ID nhưng **chưa có DPA/role/TLS evidence**.
- Cloud Sync là first-party, user có thể tắt và dùng app offline.

**Yêu cầu:** với từng F01–F06, ghi **Collected/Shared/Unknown**, data types cụ thể, mục đích, optionality theo evidence; chỉ ra **F05 có quyền rộng nhưng chưa chứng minh photo bytes upload**. Nêu vì sao **hashed User ID** không mặc định là anonymous và vì sao **first-party server** vẫn là collection.

### 37.4. P3 — Kiểm tệp release AAB

**Tình huống:** app/src/main manifest chỉ khai **INTERNET, POST_NOTIFICATIONS**, nhưng merged Release manifest có thêm **READ_MEDIA_IMAGES, READ_MEDIA_VIDEO, AD_ID** do hai AAR. Developer muốn dùng grep trên source rồi viết “không có broad media permission”.

**Yêu cầu:**

1. Nêu tại sao kết luận sai.
2. Chỉ cách kiểm **manifest merger report, dependency tree và final AAB**.
3. Trình bày vì sao **tools:node=remove** phải đi cùng sửa use case/SDK.
4. Cần bằng chứng gì chứng minh **AD_ID đã không còn** sau khi gỡ PulseMetrics?
5. Nếu dynamic feature module còn permission, chỉ inspect base module có đủ không?

### 37.5. P4 — Opt-out, pseudonymous, ephemeral và E2EE

**Bốn nhánh độc lập**:

- **A:** User tắt Analytics ở màn Settings nhưng SDK gửi hashed account ID lúc cold start trước màn Settings xuất hiện.
- **B:** Một server nhận GPS location theo request, chỉ giữ trong RAM trong lúc trả lời và không log/retain sau khi request hoàn tất (giả sử đã được xác minh).
- **C:** Developer nhận note text qua HTTPS rồi giải mã/lưu trên server.
- **D:** Vendor quảng cáo nhận Advertising ID và app events, lưu profile nhiều ngày; developer gọi dữ liệu “ephemeral” vì request HTTP kết thúc sau 100ms.

**Yêu cầu:** xác định nhãn **optional/required, collected, ephemeral, E2EE, sharing**, những điều kiện cần để kết luận và các trạng thái cần khai trong form. Không áp B như ngoại lệ cho D.

### 37.6. P5 — Current vs future policy

**Ngày đánh giá 15/12/2026**, app Android thông thường target API36, chỉ dùng location một lần khi user chọn. Team nói ba câu:

1. “Mọi ứng dụng Android mới submit 2026 đều phải target API36, kể cả Android TV/Wear.”
2. “Ngày 15/12/2026 quy định Google Play location button cho app target Android17 đã có hiệu lực.”
3. “Chính sách ngừng cho dùng READ_CALL_LOG để account verification via phone call đã được công bố với ngày hiệu lực 27/01/2027.”

**Yêu cầu:** đánh giá đúng/sai/từng điều kiện, ghi dates và form-factor exceptions; nêu cách lưu **policy snapshot, deadline owner và test migration** cho các thay đổi sắp tới.

### 37.7. P6 — Xóa tài khoản khác đăng xuất

**Tình huống độc lập:** FieldNotes có thể tạo account trong app, cho phép ghi chú offline. User đã đồng bộ N01/N02 và có pending N03. App chỉ có Logout, không có web deletion resource; CrashScope nhận installation ID. Team muốn khai Data safety **“Users can request account deletion”** vì có nút Clear Cache.

**Yêu cầu:**

1. Nêu ít nhất hai yêu cầu Play account deletion chưa đạt.
2. Thiết kế **in-app/web deletion path**, xác minh user, xóa associated cloud/local data và service-provider data theo policy.
3. Xử lý **pending N03**, owner/session, backup retention và quyền legal exceptions.
4. Phân biệt Clear Cache/Logout/Deactivate/Delete.
5. Nêu evidence cần trước khi cập nhật Data safety deletion answer.

### 37.8. P7 — Risk scoring và SDK dependency upgrade

**Một fixture risk riêng**, dùng score **Severity×Likelihood** (mỗi thang 1–5, là đánh giá định tính của team, không phải xác suất hoặc mức phạt Google):

| Issue | Severity | Likelihood |
|---|---:|---:|
| **R01** Undeclared independent marketing sharing | **5** | **4** |
| **R02** Broad media permissions | **4** | **4** |
| **R03** Missing crash/device ID data types | **4** | **3** |
| **R04** Unknown FlagLite role/TLS | **5** | **2** |
| **R05** Missing web account deletion | **4** | **5** |

**Yêu cầu:** tính điểm, xếp thứ tự cùng đồng hạng, giải thích vì sao tổng điểm **không phải số lượng lỗi**, nêu dữ liệu cần thêm để review R04, và tại sao một security issue có score thấp trong matrix không tự an toàn để phát hành.

### 37.9. P8 — Tính release gate với 16 ca smoke

**RC-121 hypothetical smoke results** sau là **dữ liệu độc lập để tập tính**, chưa có CI/tests thật:

| ID | Kiểm thử | Outcome RC-121 |
|---|---|---|
| **S01** | AAB targetSdk36 đúng policy submission | **PASS** |
| **S02** | Direct/transitive SDK inventory có owner | **PASS** |
| **S03** | Final AAB không có broad photo permissions không cần | **FAIL** |
| **S04** | Photo Picker single photo/Cancel hoạt động | **PASS** |
| **S05** | Android13 notifications denied path | **PASS** |
| **S06** | Vendor/data-flow responsibility register | **PASS** |
| **S07** | Không có independent sharing chưa được khai/đồng ý | **FAIL** |
| **S08** | Cloud Sync data-type mapping kiểm | **PASS** |
| **S09** | CrashScope service-provider contract valid | **PASS** |
| **S10** | CrashScope payload Crash logs/Device ID đã inspect | **PASS** |
| **S11** | Privacy policy link có trong app/Store | **PASS** |
| **S12** | In-app account deletion request path | **PASS** |
| **S13** | FlagLite role/TLS được xác minh | **BLOCKED** (vendor chưa trả lời) |
| **S14** | Web deletion resource end-to-end | **NOT_RUN** |
| **S15** | RC-122 final AAB/Play track readback | **NOT_RUN** |
| **S16** | CloudSync owner isolation and pending note integrity | **PASS** |

**Policy PRIVACY-RELEASE-GATE-V1 đã xác định trước khi xem số liệu:** execution coverage **≥95%**; pass among executed **≥95%**; mandatory **S03/S07/S10/S13/S14/S15/S16** đều PASS; không có critical BLOCKED/NOT_RUN chưa được waiver hợp lệ; permission/SDK/Data safety/privacy policy/deletion/target API/track review có bằng chứng.

**Yêu cầu:**

1. Tính planned, executed, PASS, FAIL, BLOCKED, NOT_RUN.
2. Tính execution coverage, pass among executed, pass among planned.
3. Nếu ai đó **tính BLOCKED vào executed**, coverage sai là bao nhiêu?
4. RC-121 **GO hay NO-GO** theo policy? Nêu ít nhất bốn lý do.
5. Trong **RC-122 độc lập giả định**: S01–S16 đều được thực thi đúng app/OS/track scope, **16/16 PASS**, vendor role/TLS và privacy/data safety/account deletion đã xác minh, RC-121 không còn phân phối, không còn critical risk. Có thể **đề xuất GO** theo gate không? Có được sửa lịch sử FAIL RC-121 thành PASS không?

### 37.10. P9 — Ứng phó khi v121 closed track đã chia sẻ dữ liệu

**Tình huống độc lập:** v120 production đang có Cloud Sync/CrashScope; RC-121 đã phát tới closed testers và PulseMetrics **đã tự gửi User ID/App interactions/Advertising ID tới vendor để tạo independent profiles**. Play Data safety vẫn ghi “No sharing”, SDK chưa có consent hợp lệ theo product policy. Team định xóa SDK trong source RC-122 rồi tiếp tục rollout trong cùng buổi.

**Yêu cầu:**

1. Những vấn đề **đã xảy ra** không thể được xóa bằng việc bỏ SDK khỏi source là gì?
2. Liệt kê **incident response/track pause, vendor data use/deletion, privacy disclosure, consent, Play form và evidence** cần phối hợp.
3. Vì sao “closed test không tính Data safety” không đúng theo tài liệu Google?
4. Nêu điều kiện kiểm chứng trước khi form có thể tuyên bố **No sharing**.
5. Thiết kế một **postmortem** và preventive release gate để tránh SDK auto-init leak lần sau.

### 37.11. Hồ sơ bài làm

Đầu ra gồm **permission inventory, SDK SBOM, data-flow/register, Play form decision table, policy effective-date timeline, account-deletion plan, risk matrix, smoke gate calculation và incident runbook**. Mỗi kết luận phải ghi **evidence hoặc UNKNOWN**. Các data/SDK/vendor names trong fixture là tổng hợp, **không gửi ID/notes/thông tin nhạy cảm thật lên trình kiểm thử không được phép**.

## 38. Đáp án tự đối chiếu P1–P9

### 38.1. P1 — Permission không đồng nghĩa Data safety

| Permission | Owner | Hướng xử lý | Kiểm |
|---|---|---|---|
| **INTERNET** | App và các SDK sử dụng mạng | Giữ nếu Cloud Sync/diagnostics thực dùng | Network destinations và Data safety per flow. |
| **POST_NOTIFICATIONS** | Reminder feature | Giữ khi cần, chỉ request trên OS/điều kiện phù hợp | Fresh/granted/denied/revoked/upgrade. |
| **READ_MEDIA_IMAGES** | MediaShelf | Loại và dùng Photo Picker | Final AAB không có, single photo/cancel path vẫn đúng. |
| **READ_MEDIA_VIDEO** | MediaShelf | Loại; app không có broad video use case | Final AAB không còn quyền thừa. |
| **AD_ID** | PulseMetrics | Loại nếu SDK marketing không còn cần | Bundle manifest + no SDK sends Advertising ID. |

**OS runtime grant** xác định app có thể truy cập dữ liệu protected trên device; **Play permissions form** đánh giá use case quyền hạn chế theo core functionality; **Data safety** công bố data types/collection/sharing/security khi dữ liệu ra khỏi device. Một ảnh được chọn qua Photo Picker và **upload first-party** vẫn là Photos collected. **Build xanh** không chứng minh Play policy, data declaration hay device permission handling.

### 38.2. P2 — Sáu data flows độc lập

| Flow | Collection | Sharing | Types/decision |
|---|---|---|---|
| **F01** Local note/photo | **Không từ hành vi local-only** | Không từ hành vi đó | Local-only data; vẫn bảo vệ device storage. |
| **F02** Cloud sync first-party | **Có** nếu user bật | Không do first-party only | Email address, User IDs, Other user-generated content, Photos nếu upload; App functionality/Account management; optional theo control. |
| **F03** CrashScope | **Có** | Có thể áp **service-provider exception** đã xác minh | Crash logs, Diagnostics, Device or other IDs; Analytics; required nếu auto-report. |
| **F04** PulseMetrics | **Có** | **Có** | User IDs, App interactions, Device or other IDs; Analytics/Advertising/marketing; auto-init nên không optional. |
| **F05** MediaShelf | **Chưa chứng minh photo upload** | **Chưa chứng minh** | Manifest broad media permissions là **permission-policy issue riêng**. |
| **F06** FlagLite | **Có** vì installation ID off-device | **UNKNOWN** tới khi có vendor contract/role | Device or other IDs, purpose và TLS phải xác minh; release review BLOCKED. |

Hashed account ID có thể liên kết user nên vẫn **pseudonymous User IDs**; chỉ fully anonymous mới là ngoại lệ. Email/note gửi first-party server vẫn **collected**. Với F06, không đổi UNKNOWN thành No chỉ vì SDK có tên “remote config”.

### 38.3. P3 — Chỉ đọc source manifest là thiếu

Gradle **merges manifests của app/variants/imported AARs**; source app không liệt kê các quyền được library thêm vào. Cần **Merged Manifest view và merger report**, exact **releaseRuntimeClasspath/dependencyInsight**, **bundletool dump manifest** trên AAB đúng hash và audit các feature modules liên quan.

**tools:node remove** loại khai báo ở output nhưng không làm library API tự tương thích khi quyền mất; phải **đổi SDK hoặc Photo Picker** rồi test real device. Sau loại PulseMetrics, xác nhận **AD_ID absent trong final merged manifest và runtime traffic không còn Advertising ID**. Nếu dynamic feature module thêm quyền, chỉ kiểm base là **chưa đủ**.

### 38.4. P4 — Consent, ephemeral và E2EE

- **A:** SDK gửi ID trước opt-out → data collection **không tùy chọn thực sự**, phải sửa auto-init/consent gate; có thể là User IDs/Device IDs tùy ID và purpose; không khai optional chỉ vì có nút Settings.
- **B:** Dữ liệu off-device nhưng chỉ RAM cho request real-time, không retention → vẫn cần **trả lời trong Data safety form** và có thể được phân loại **ephemeral** nếu thật sự đáp ứng định nghĩa; location type/purpose/consent vẫn phải review.
- **C:** HTTPS tới server mà developer giải mã/đọc/lưu note → **collected**, **không** đủ điều kiện ngoại lệ E2EE; chỉ encrypted-in-transit nếu TLS đúng.
- **D:** Vendor lưu user/ad profile nhiều ngày → **không ephemeral**, và nếu independent third party thì **sharing**; request HTTP 100ms không có ý nghĩa về retention.

Không biến consent cho một hành vi thành consent cho mọi purpose khác, và không áp ngoại lệ ephemeral cho dữ liệu quảng cáo lưu nhiều ngày.

### 38.5. P5 — Ngày hiệu lực và ngoại lệ

1. **Sai do nói “mọi”**: new apps/updates **Android thông thường** từ 31/08/2026 cần target **API36+**, nhưng **Wear/Automotive** có ngưỡng **API35**, **TV/XR API34** trong quy định được dẫn, ngoài các exceptions khác khi áp dụng.
2. **Sai ở ngày audit**: quy định location update được Google công bố với **effective 27/01/2027**, và có **Android17 API37+ target conditions**; không viết đã enforce với app target36 vào ngày 15/12/2026.
3. **Đúng về sự kiện đã công bố**: READ_CALL_LOG **account verification via phone call** không còn là permitted use case từ **27/01/2027** theo thông báo; chuẩn bị **SMS Retriever/SMS User Consent/Digital Credentials API** tùy use case, trong khi tuân thủ existing policy ngay.

Record cần có **policy source URL, publication date, effective date, affected target/API, product owner, migration/test milestones, last-verified timestamp**. Không chép danh sách dates rồi quên kiểm lại khi chuẩn bị upload sau thời gian này.

### 38.6. P6 — Xóa tài khoản thật

**Chưa đạt:** (1) **Logout/Clear Cache không phải xóa tài khoản và associated server data**; (2) thiếu **web resource** cho user đã uninstall; (3) chưa có bằng chứng deletion với service providers/retention. In-app path có thể là link mở một web-based deletion resource theo hướng dẫn Play, nhưng phải là **đường yêu cầu xóa thật**, không chỉ FAQ.

Đề xuất **in-app account deletion → authenticated request → stop new collection/sync → owner-scoped delete/anonymization first-party → notify service providers → remove/invalidate local sessions/keys/caches → handle legitimate retention → confirm outcome**. Với **pending N03**, phải kiểm owner/session, không gửi tiếp sau account deletion không còn hợp lệ; nếu user cần export dữ liệu trước khi xóa, có flow/consent rõ. Snapshot/backups theo chính sách retention và legal obligations, không hứa xóa vĩnh viễn ngay khi chưa thực hiện. Evidence là **screenshots/URLs, API responses, deletion queue state, backend/vendor acknowledgement** đã redacted, test account cũ/khác, Play form updated.

### 38.7. P7 — Risk scores

| Issue | Phép tính | Điểm |
|---|---|---:|
| **R01** | 5×4 | **20** |
| **R02** | 4×4 | **16** |
| **R03** | 4×3 | **12** |
| **R04** | 5×2 | **10** |
| **R05** | 4×5 | **20** |

Thứ tự **R01 = R05 (20) → R02 (16) → R03 (12) → R04 (10)**. Tổng mẫu **78** là **tổng điểm định tính**, không phải **78 bugs/78% rủi ro**. Với R04 cần **vendor DPA/role, purposes/retention, SDK Data safety guidance, first-run network/TLS evidence và account deletion support**. Một unknown security issue có score “10” không trở nên safe vì thấp hơn broad permission “16”; nếu không thể khai Data safety trung thực, vẫn **NO-GO**.

### 38.8. P8 — Release gate toán học

| Chỉ số | Phép tính | Kết quả |
|---|---|---:|
| **Planned** | S01–S16 | **16** |
| **PASS** | S01,S02,S04,S05,S06,S08,S09,S10,S11,S12,S16 | **11** |
| **FAIL** | S03,S07 | **2** |
| **BLOCKED** | S13 | **1** |
| **NOT_RUN** | S14,S15 | **2** |
| **Executed** | PASS+FAIL = 11+2 | **13** |
| **Execution coverage** | 13/16 | **81,25%** |
| **Pass among executed** | 11/13 | **84,62%** |
| **Pass among planned** | 11/16 | **68,75%** |
| **Sai khi tính BLOCKED vào executed** | 14/16 | **87,50%** |

**RC-121 NO-GO:** S03 thừa broad media permissions, S07 independent sharing chưa khai/được đồng ý, cả hai **mandatory FAIL**; coverage **81,25%<95%**, pass rate **84,62%<95%**; **S13 BLOCKED** do FlagLite chưa xác minh; **S14/S15 NOT_RUN**, chưa có web deletion/RC-122 artifact/track evidence. Bất kỳ lý do critical data-policy nào cũng đủ giữ release.

**RC-122 độc lập giả định 16/16 executed và 16/16 PASS** → coverage **100%**, pass among executed **100%**, mandatory tests đạt và requirements/evidence theo đề hoàn tất; có thể **đề xuất GO** cho release owner/Play review, không bảo đảm Google Play approve tức thì. **Không sửa FAIL RC-121 thành PASS**: giữ immutable history với run IDs và artifact hashes.

### 38.9. P9 — Incident với bản đã phân phối

**Bỏ SDK khỏi source không thu hồi dữ liệu đã được vendor nhận**, không tự dừng RC-121 đang phân phối hoặc xóa misleading Data safety đã hiển thị. Cần:

1. **Pause/stop affected closed rollout** và kiểm những artifacts còn available theo Play.
2. **Incident triage**: xác định users/cohorts, dữ liệu/recipients/purposes/retention từ vendor và logs synthetic/redacted.
3. **Containment**: disable telemetry khi khả thi mà không vi phạm sản phẩm, remove SDK, kiểm network không gửi nữa.
4. **Vendor response**: yêu cầu stop independent use, deletion/remediation theo contract/policy và ghi acknowledgement.
5. **Privacy/legal/Google Play**: đánh giá disclosure/consent/notification/incident reporting obligations theo quy tắc áp dụng; cập nhật Data safety, privacy policy và in-app communications đúng thực tế.
6. **Rebuild/test RC-122**, xử lý Play track states, không tuyên bố No sharing khi RC-121 còn được phân phối theo scope.
7. **Postmortem**: root cause auto-init, SDK approval gap, missed global Data safety track audit; thêm **SDK intake gate, permission diff, consent-before-initialization test và owner approvals**.

Một bản chỉ ở **closed testing** vẫn thuộc Data safety scope theo Google khi app đang được phân phối trên track đó; **internal-only exemption** không được mở rộng tùy tiện cho closed/prod.

### 38.10. Rubric tự học

| Trọng số | Tiêu chí |
|---:|---|
| **20%** | Quyền Android vs restricted-permission forms vs Data safety, scope chính xác. |
| **15%** | SDK inventory/merged manifest/final AAB/traceability. |
| **20%** | Collected/shared/purpose/optionality/ephemeral/E2EE mapping. |
| **10%** | Policy dates 2026 vs future 2027, form-factor conditions. |
| **10%** | Privacy, deletion and consent flow. |
| **10%** | Risk scoring và unknown handling. |
| **10%** | Smoke gate calculations và immutable evidence. |
| **5%** | Incident response, privacy-aware logging. |

Rubric là công cụ tự học, **không phải bằng chứng app đã tuân thủ Google Play**.

## 39. Evidence manifest và quy tắc giữ lịch sử

Một release audit đáng tin phải gắn vào **artifact chính xác**, không chỉ tên branch. Nếu reviewer kiểm privacy của RC-121 nhưng team upload RC-122, nhiều kết luận phải được **re-run/đối chiếu**, không copy dấu PASS từ bundle cũ.

### 39.1. Một evidence record chưa thực thi

~~~yaml
isSynthetic: true
project: FieldNotes
packageName: com.example.fieldnotes
runId: AUDIT-RC122-001
releaseCandidate: RC-122
gitCommit: TO_BE_PROVIDED
aabPath: TO_BE_PROVIDED
aabSha256: TO_BE_COMPUTED_FROM_FINAL_BYTES
buildVariant: release
targetSdk: 36
minSdk: 26
tracksReviewed:
  - production-v120
  - closed-v121
sdkInventoryVersion: TO_BE_ATTACHED
mergedManifestReport: TO_BE_ATTACHED
dataFlowRegister: TO_BE_ATTACHED
dataSafetyFormSnapshot: TO_BE_ATTACHED
restrictedPermissionForms: TO_BE_VERIFIED
privacyPolicyReview: NOT_VERIFIED
accountDeletionWebTest: NOT_RUN
flagLiteVendorRole: UNKNOWN
flagLiteTls: UNKNOWN
testOutcome: NOT_RUN
releaseDecision: NOT_EVALUATED
privacy: SYNTHETIC_TEST_ACCOUNTS_ONLY
~~~

**Không tự điền SHA-256 giả hoặc URL chưa tồn tại.** Khi có AAB thật, ghi **checksum từ final bytes**, actual merged permissions và resolved SDK versions. Các trường như FlagLite/TLS vẫn UNKNOWN cho tới khi có contract/technical evidence.

### 39.2. Kết quả không thể được sửa hồi tố

Nếu **RC-121** có S03/S07 FAIL, **RC-122** sửa source và tests PASS, phải tạo **run ID khác** và giữ những thất bại cũ để audit. Không chỉnh failed result của RC-121 thành PASS sau khi PR được merge.

### 39.3. Evidence có thể chứa dữ liệu nhạy cảm

Manifest/SDK logs có thể tiết lộ **tester accounts, device IDs, endpoints, auth headers và nội dung ghi chú**. Dùng **synthetic fixtures, redaction, permissioned artifact storage và retention policy**; không tải raw traffic có token lên công cụ AI/public issue tracker để tiện chẩn đoán.

### 39.4. Outcome taxonomy gợi ý

| Outcome | Nghĩa |
|---|---|
| **DESIGNED** | Chỉ có test plan, chưa chạy. |
| **PASS** | Đã chạy trên scope đúng; actual thỏa expected. |
| **FAIL** | Đã chạy và actual trái expected. |
| **BLOCKED / INFRA_BLOCKED** | Không thể chạy/không có vendor evidence; không được gán PASS. |
| **NOT_RUN** | Chưa thực thi. |
| **UNKNOWN** | Bằng chứng chưa đủ để kết luận behavior/role. |
| **NOT_APPLICABLE** | Use case/API thật sự không áp, có lý do và approval. |
| **WAIVED_WITH_RISK** | Ngoại lệ được phê duyệt có thời hạn; không biến thành PASS. |

## 40. Runbook khi phát hiện quyền thừa hoặc Data safety mismatch

Giả định bản RC-121 đã ở closed track, SDK PulseMetrics gửi dữ liệu marketing độc lập và MediaShelf xin quyền rộng. Trình tự xử lý không chỉ là “cập nhật Google Play form”.

~~~mermaid
flowchart TD
    DETECT["Play warning, network finding or privacy report"] --> HOLD["Hold/pause affected release/track"]
    HOLD --> SCOPE["Identify AAB hash, versionCodes, tracks, SDK versions"]
    SCOPE --> CLASS["Classify permission issue vs data collection/sharing vs disclosure"]
    CLASS --> RISK{"Data already transmitted or restricted access used?"}
    RISK -- "Yes" --> IR["Privacy/security incident owner + vendor containment"]
    RISK -- "No" --> FIX["Remove unnecessary permission/SDK or correct use case"]
    IR --> FIX
    FIX --> TEST["Rebuild AAB and test manifest, network, consent, deletion"]
    TEST --> FORM["Review Data safety, privacy policy, Play forms and active tracks"]
    FORM --> GATE{"All mandatory gates and evidence PASS?"}
    GATE -- "No" --> HOLD
    GATE -- "Yes" --> OWNER["Release/privacy owner approval"]
    OWNER --> STAGE["Staged rollout and monitor"]
~~~

### 40.1. Pha 1 — Cô lập và giữ bằng chứng

**Pause rollout** nếu có dấu hiệu thu dữ liệu ngoài disclosure hoặc quyền hạn chế không hợp lệ; lưu **AAB hashes, manifest diff, SDK versions, policy notices và timestamp**, với access control. Đừng xóa raw evidence/hồ sơ trước khi incident owner ghi nhận.

### 40.2. Pha 2 — Phân loại đúng

- **Manifest-only overreach:** có broad media permission nhưng chưa có chứng cứ truy cập/truyền photos → sửa permission policy, kiểm thêm runtime.
- **Confirmed SDK sharing:** vendor độc lập nhận IDs/events → incident/privacy controls và Data safety updates có thể cần, không chỉ xóa dependency khỏi branch.
- **Unknown vendor treatment:** FlagLite không xác minh role/TLS → **PENDING_VENDOR_REVIEW**, escalate/remove trước publish.
- **Play form stale:** form không phản ánh actual existing tracks → update theo data-flow register và Play procedures.
- **Invalid account deletion disclosure:** app chỉ Logout/Clear Cache nhưng claim Delete → implement process và sửa form/policy.

### 40.3. Pha 3 — Sửa behavior và khai báo, không lách enforcement

Loại SDK/quyền thừa hoặc thu hẹp API và chứng minh bằng final AAB/runtime tests. Nếu một quyền thật sự core và Play policy cho phép, chuẩn bị **declaration có lý do thật và evidence**, không bịa use case. Nếu data sharing hợp lệ nhưng thiếu disclosure/consent, cần xử lý toàn bộ obligations; nếu hành vi vi phạm policy, **dừng nó**, không chỉ thêm một checkbox.

### 40.4. Pha 4 — Xử lý tác động đã xảy ra

Data đã được SDK gửi không biến mất khi release mới bỏ dependency. Kiểm **vendor retention, revocation/deletion requests, user communications, regulatory reporting, App Store/Play communications** theo quy định áp dụng. Không tự hứa “đã xóa toàn bộ” khi chưa nhận/kiểm vendor acknowledgement.

### 40.5. Pha 5 — Chặn tái phát

Thêm **SDK intake process**, bắt buộc review **new AAR/manifest diff**, config auto-init, data-flow updates, privacy owner approval, data safety per track. Khóa CI release nếu **unreviewed dependency/manifest permission** xuất hiện hoặc reviewer không xác minh được vendor role.

### 40.6. Play rejection không được xử lý bằng đổi tên package

Tạo package mới để né restricted permission/declaration có thể phá update path, local data, trust và vẫn vi phạm chính sách. Sửa chính **manifest/data flow/use case/declaration** của app gốc; nếu product thực sự tạo một app khác, phải có migration/compliance design riêng, không phải thủ thuật thoát review.

## 41. Những sai lầm dễ dẫn tới khai báo sai

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Coi build pass là Play compliant | Policy/data flows vẫn có thể sai | Final AAB + Play forms + runtime evidence. |
| Đọc chỉ app/src/main manifest | Bỏ qua AAR/variant permissions | Inspect merged manifest đúng release artifact. |
| Xóa permission với tools:node nhưng giữ SDK logic đòi nó | Feature fail trên device | Remove/refactor SDK/API rồi test. |
| Để broad READ_MEDIA_IMAGES “dự phòng” | Không đáp ứng minimum-scope Photo policy | Photo Picker hoặc justified core broad access. |
| Chọn một ảnh nhưng xin READ_MEDIA_VIDEO | Quyền thừa rõ ràng | Chỉ dùng Picker đúng media type. |
| Coi Photo Picker không xin quyền nên ảnh upload không collected | Data safety thiếu Photos | Classify theo transmission. |
| Gắn INTERNET permission = sharing | Suy sai Data safety | Kiểm recipients/actual data. |
| Không có runtime permission prompt = không collect | SDK có thể tự gửi ID | Audit SDK network and data flows. |
| Tin source dependency list bao phủ mọi SDK | Bỏ qua transitive/native code | Resolved SBOM + AAB contents. |
| SDK đã ở Google SDK Index nên compliant | Bỏ qua app config | Vendor docs + test exact version. |
| Tắt Analytics UI nhưng SDK auto-init gửi ID | False optionality/consent | Configure before init, verify cold start. |
| Hash User ID rồi gọi anonymous | Re-identifiable pseudonymous data bị bỏ sót | Map User IDs type và policy. |
| SDK external domain = luôn sharing | Bỏ qua service-provider exception | Check actual contract and independent use. |
| SDK vendor nói service provider nhưng tự tạo ad profiles | Sharing bị giấu | Classify by purpose/behavior, not label. |
| Chỉ khai Data safety first-party Cloud Sync | Bỏ qua crash SDK, analytics, identifiers | App + all SDK off-device flows. |
| Gọi first-party upload không phải collected | Data safety thiếu notes/email | Collected independent of recipient. |
| Dữ liệu chỉ local mà khai mọi ghi chú collected | Làm form inaccurate | Distinguish local-only from uploaded. |
| Gọi HTTPS là E2EE | Dùng ngoại lệ không đủ điều kiện | E2EE requires intermediaries cannot read. |
| Gọi server log lưu lâu là ephemeral | Che retained user data | Verify memory-only/real-time processing. |
| Khai encrypted-in-transit Yes vì server mình HTTPS | SDK khác có thể HTTP/unknown | Audit every data flow. |
| Nói optional vì có một Settings switch | SDK gửi trước switch/region không opt out | Verify all users have true control. |
| Chọn chỉ một purpose cho một data type có hai uses | Marketing use bị thiếu | Declare all actual applicable purposes. |
| Tự suy IP luôn precise location | Data type sai | Verify actual IP inference and precision. |
| Tự suy IP không bao giờ là location | Bỏ qua inferred approximate location | Vendor processing and policy mapping. |
| Gắn SDK crash logs có note body vào Diagnostics duy nhất | Che user-generated content leak | Inspect custom attributes/redact content. |
| Chỉ đọc production version | Bỏ qua closed/open tracks có SDK khác | Global package Data safety scope. |
| Coi closed testing miễn Data safety | Form thiếu behavior active | Phân biệt internal-only exception. |
| Remove SDK khỏi new code rồi ngay lập tức khai No sharing | Old distributed artifact có thể vẫn share | Verify active tracks/artifacts. |
| Play form approved nghĩa Google verify toàn bộ traffic | Tin không có căn cứ | Developer responsible, test network. |
| Xin READ_CALL_LOG cho đăng nhập không kiểm chính sách tương lai | 2027 compliance risk | Deadline planning và alternative APIs. |
| Áp 2027 location-button rule như đã enforce 2026 | Sai effective date/target scope | Separate announced vs active. |
| Áp API36 target rule cho mọi form factor | Kết luận compliance sai | Wear/Auto/TV/XR exceptions. |
| Tăng target mà không kiểm Android behaviors | Notifications/media/FGS regressions | OS/target device matrix. |
| Dùng FGS để chạy mọi sync jobs | Pin/policy và user perception issue | WorkManager for deferrable sync. |
| Coi permission granted là marketing consent | User không biết downstream use | Prominent disclosure/consent separately. |
| Chỉ có privacy policy không có Data safety | Store declaration thiếu | Cả hai phải đúng scope. |
| Chỉ có Data safety không có privacy policy | User Data policy fail | In-app + Play policy link đầy đủ. |
| Chỉ Logout và gọi account deletion | User vẫn còn account/data | In-app path + web resource/deletion process. |
| Bỏ service providers khi xóa data | Dữ liệu vẫn lưu vendor | Request provider deletion/reconcile. |
| Cho SDK analytics ghi token/notes vào logs | Privacy/data security incident | Remove sensitive payload/redact. |
| Test runner blocked tính vào executed | Thổi phồng coverage | Executed = PASS+FAIL. |
| Thay FAIL RC-121 thành PASS RC-122 | Mất audit trail | Immutable run artifacts. |
| Tạo AAB hash từ một bundle chưa upload | Evidence không khớp | Hash final bytes exact artifact. |

### 41.1. Sai lầm có hậu quả lớn nhất

“Dự án không có quyền location trong manifest, nên không cần khai Approximate location” có thể sai nếu SDK **suy ra vị trí từ IP** và dùng nó. Ngược lại “mọi request mang IP đều bắt buộc là Location” cũng có thể sai nếu IP không được dùng như dữ liệu vị trí theo định nghĩa. Cần **actual purpose/processing evidence** thay vì suy từ Android permission list.

### 41.2. Không sửa một khai báo sai bằng một khai báo sai khác

Nếu app hiện có độc lập sharing nhưng nhóm thêm “Data shared Yes” mà **không có consent hợp lệ hoặc SDK đang vi phạm minimum-use policy**, release chưa an toàn. **Form accuracy là điều kiện cần, không phải giấy phép thu dữ liệu tùy ý**.

## 42. Checklist rà soát trước khi gửi Android App Bundle

### 42.1. App/variant/artifact

- [ ] Đúng **package, versionCode/versionName, source commit, AAB hash, product flavor, build type**.
- [ ] Đúng **compileSdk, targetSdk, minSdk**; target API đáp ứng Google Play theo form factor và ngày upload.
- [ ] Đã đọc **merged manifest và merger report đúng release variant**, không chỉ source manifest.
- [ ] Kiểm **uses-permission, uses-feature, services/providers/receivers, exported, foreground-service types**.
- [ ] Không có permission **thừa từ transitive SDKs**; mọi restricted permission có use case core đủ điều kiện.
- [ ] Photo Picker/SAF/Contacts Picker hoặc minimum-scope alternatives được ưu tiên khi phù hợp.
- [ ] Bundletool/AAB inspection và manifest evidence gắn cùng **final artifact bytes**.

### 42.2. SDK inventory và data flows

- [ ] Liệt kê **direct/transitive/native/embedded dependencies, exact versions**, owners và variants.
- [ ] Xác định **SDK auto initialization** và privacy flags trước/ngoài consent.
- [ ] Review **Google Play SDK Index, vendor release notes, Data safety guidance, contract/DPA**.
- [ ] Mọi SDK có **data types, recipients, purposes, encryption, retention, deletion** được xác minh.
- [ ] Phân biệt **first-party, service provider, independent third party** bằng evidence.
- [ ] SDK không cần hoặc không đủ trust/approval được **remove hoặc block release**.
- [ ] Kiểm **SDK network after cold launch, opt-out, offline/online, background, crash**, bằng synthetic test data.
- [ ] Không log **raw note body, authentication token, advertising ID hoặc tester identifiers** ngoài hệ thống an toàn.

### 42.3. Data safety và Play declarations

- [ ] Chọn **Email, User IDs, Other user-generated content, Photos, Crash logs, Diagnostics, Device IDs, App interactions và Location** khi được data flows chứng minh.
- [ ] Phân biệt **collected vs shared**, dùng service-provider/user-initiated exceptions đúng định nghĩa.
- [ ] Không tự gọi **hashed IDs fully anonymous**, không gọi **HTTPS là E2EE**.
- [ ] Optionality thực sự hoạt động **ở mọi user/region** trong phạm vi công bố.
- [ ] Ephemeral được khai theo đúng **memory-only/real-time**, không dùng cho quảng cáo retained.
- [ ] **Encryption in transit** được xác minh trên **mọi SDK/first-party transfer**.
- [ ] Data safety form có cùng scope **package/production/closed/open tracks** và current distributed artifacts.
- [ ] Sensitive permissions có **Play Console declaration hoặc được loại bỏ hợp lệ**.
- [ ] Google Play **form, privacy policy và in-app disclosure** không mâu thuẫn nhau.

### 42.4. User controls và bảo mật

- [ ] Privacy policy có **Play Console link và in-app access**, ghi rõ use/sharing/retention/contact.
- [ ] Permission prompts gắn với **user action**, xử lý denied/revoked/limited.
- [ ] Prominent disclosure và affirmative consent tồn tại khi policy yêu cầu.
- [ ] Analytics consent-off chặn **SDK auto-init/network collection** như đã cam kết.
- [ ] App cho tạo account có **in-app deletion request path và web resource**.
- [ ] Backend/service provider deletion có owner, timing và exceptions minh bạch.
- [ ] Đã kiểm **cross-account data isolation, offline pending outbox, account switch và late callbacks**.
- [ ] Không dùng data safety “No sharing” để che marketing SDK đang hoạt động.

### 42.5. Release governance

- [ ] Có **policy snapshot date/source** của requirements đang áp dụng và sắp tới.
- [ ] Mọi findings critical có **owner + remediation + PASS evidence**.
- [ ] **Play permissions form, Data safety review, App content alerts** đã được kiểm theo trạng thái hiện hành.
- [ ] Test **OS/device/version/track matrix** phù hợp, không suy từ một emulator.
- [ ] Outcomes **PASS/FAIL/NOT_RUN/BLOCKED/UNKNOWN** được giữ tách biệt.
- [ ] **Mandatory security/privacy gates** PASS, không hạ threshold sau khi thấy kết quả.
- [ ] Release owner đã approve **staged rollout, monitor, incident pause/rollback/forward-fix**.
- [ ] Không chỉnh sửa lịch sử của RC đã FAIL khi RC mới PASS.

## 43. Tài liệu chính thức nên dùng khi audit

**Chú ý tính thời điểm:** Các liên kết dưới đây được dùng để xây nội dung theo policy **kiểm ngày 15/12/2026**. Trước một lần release tương lai, truy cập lại **nguồn chính thức Google Play/Android**, bởi tên form, target requirements, exceptions và enforcement dates có thể đổi.

### 43.1. Google Play Data safety và dữ liệu người dùng

- [Google Play — Provide information for Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469): collected/shared definitions, service providers, pseudonymous data, ephemeral, E2EE, data types/purposes, optionality, transit encryption, multiple versions/tracks.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): personal/sensitive data, consent, prominent disclosure, SDK responsibilities, privacy policy, encryption.
- [Google Play — Account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111): in-app path, web deletion resource, associated data/service providers.
- [Google Play SDK Index](https://developer.android.com/distribute/sdk-index): SDK versions/permissions/safety signals và vendor Data safety guidance links; không phải certification.
- [Google Play — Declare permissions for your app](https://support.google.com/googleplay/android-developer/answer/9214102): Permission Declaration Forms, App content workflow và publication blockers.

### 43.2. Restricted permissions và minimum scope

- [Google Play — Permissions and APIs that Access Sensitive Information](https://support.google.com/googleplay/android-developer/answer/16558241): active policy categories và restricted use cases.
- [Google Play — Restricted permissions with minimum-scope alternatives](https://support.google.com/googleplay/android-developer/answer/16935362): Photo/Video broad access, system pickers, SAF.
- [Google Play — Background location permission policy](https://support.google.com/googleplay/android-developer/answer/9799150): core feature, foreground vs background, disclosures/declaration.
- [Google Play — Use of SMS/Call Log permissions](https://support.google.com/googleplay/android-developer/answer/10208820): restricted roles/use cases và thay đổi có hiệu lực 27/01/2027.
- [Android — Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn media cụ thể mà không xin toàn bộ thư viện.
- [Android — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): Android 13+ permission states và upgrade paths.
- [Android — Permission best practices](https://developer.android.com/training/permissions/requesting): runtime permission flow và fallback UX.

### 43.3. Artifact, SDK/target và timeline

- [Android — Manage manifest files](https://developer.android.com/build/manage-manifests): manifest merger từ app/variant/SDKs, tools merge markers.
- [Android — Meet Google Play target API requirement](https://developer.android.com/google/play/requirements/target-sdk): 31/08/2026 API36 ordinary new/update, form-factor exceptions.
- [Google Play — Policy deadlines](https://support.google.com/googleplay/android-developer/table/12921780): enforcement dates, không nhầm với announcement.
- [Google Play — Policy announcement 29/10/2026](https://support.google.com/googleplay/android-developer/answer/18100766): các cập nhật được công bố, trong đó location 27/01/2027 và những API37 conditions.
- [Google Play — Upcoming policy preview for sensitive permissions](https://support.google.com/googleplay/android-developer/answer/16909972): dùng để **chuẩn bị**, không dùng nhầm làm evidence active enforcement ngày 15/12/2026.

### 43.4. Mười lăm câu hỏi tự kiểm cuối bài

| Câu hỏi | Đáp án chuẩn |
|---|---|
| **1.** Manifest source không có READ_MEDIA thì AAB chắc chắn không có? | **Không**, SDK manifest merge có thể thêm. |
| **2.** Photo Picker không cần READ_MEDIA mà user upload ảnh thì Photos collected? | **Có**, nếu ảnh off-device tới server. |
| **3.** INTERNET có nghĩa app chia sẻ third party? | **Không**, cần dữ liệu/recipient/purpose thật. |
| **4.** Crash SDK service provider gửi logs có phải collected? | **Có**. |
| **5.** Service provider processing only on behalf có thể thuộc sharing exception? | **Có, nếu điều kiện thực tế đúng**. |
| **6.** Vendor độc lập xây ads profiles từ dữ liệu app có sharing? | **Có** theo tình huống. |
| **7.** Hashed account ID luôn anonymous? | **Không**, có thể liên kết lại user. |
| **8.** HTTPS tới server đọc được note có E2EE exception? | **Không**. |
| **9.** SDK gửi trước consent nhưng Settings có opt-out thì collection optional? | **Không, nếu không thể chọn tránh collection trước đó**. |
| **10.** Data safety chỉ cần xét production, bỏ qua closed? | **Không**. |
| **11.** Android regular new/update từ 31/08/2026 cần target API nào? | **API36+** theo quy định tham chiếu. |
| **12.** Location button update 27/01/2027 đã enforce 15/12/2026? | **Chưa**. |
| **13.** Tạo account nhưng chỉ có logout thì đã đáp ứng deletion? | **Chưa**. |
| **14.** RC-121 smoke coverage và pass rate? | **13/16=81,25%** và **11/13=84,62%**. |
| **15.** RC-122 sau sửa có được xóa FAIL RC-121? | **Không**, giữ immutable results. |

## 44. Kết luận

**Rà soát Android Release không dừng ở một tệp AndroidManifest.xml hoặc trang Data safety.** Một app có thể không xin quyền nguy hiểm nhưng vẫn **thu dữ liệu qua SDK**, hoặc có quyền bị SDK chèn dù app không thực hiện tính năng đó. Google Play kiểm **permission eligibility, khai báo dữ liệu và user transparency** theo các quy định riêng; nhà phát triển chịu trách nhiệm nối chúng lại với hành vi thực của **bản AAB đang phân phối**.

Quy trình thực dụng gồm: **chốt artifact/version/track → kiểm merged manifest → inventory direct/transitive SDK → xác minh data flows/recipients/purposes → giảm quyền về minimum scope → điền Data safety + permission forms + privacy policy → kiểm consent/deletion/runtime states → release gate và staged rollout**. Với FieldNotes, **Photo Picker** phù hợp hơn broad media access; CrashScope service provider vẫn **collects** logs/IDs; PulseMetrics independent marketing là **collected + shared**; và FlagLite với role/TLS chưa rõ phải được xem là **UNKNOWN**, không tự ghi “No sharing/all encrypted”.

**Ngày hiệu lực cũng là một phần của tính đúng:** vào **15/12/2026**, new Android apps/updates thông thường chịu target API36 requirement với ngoại lệ form factor, trong khi một số hạn chế location/SMS công bố cho **27/01/2027** còn là việc chuẩn bị. Một policy ngày mai không được viết thành kết luận enforcement hôm nay; nhưng cũng không nên bỏ qua deadline sắp tới.

Trong fixture RC-121, **11 PASS/13 executed** vẫn là **NO-GO** do quyền ảnh quá rộng, dữ liệu bên thứ ba chưa khai, vendor chưa xác minh và các kiểm thử bắt buộc chưa chạy. Bản RC-122 chỉ có cơ sở đề xuất GO khi **tất cả mandatory findings được sửa trên AAB thật**, Google Play declarations khớp mọi bản còn phân phối, privacy/deletion flows và thiết bị được test, và **bằng chứng cũ không bị xóa**. Mục tiêu của audit là **đưa quyền, dữ liệu và hành vi SDK về đúng kỳ vọng của người dùng — rồi mới phát hành**, thay vì sửa biểu mẫu để vượt qua một lần review.










