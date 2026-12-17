# Đóng gói Android App Bundle hoặc định dạng phù hợp kênh phân phối

> **Chương:** Phát hành Android  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — phát triển, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc; quản lý quyền, vòng đời, dữ liệu offline và tác vụ nền; đánh giá giải pháp đa nền tảng khi có yêu cầu.  
> **Trọng tâm bài này:** lựa chọn **AAB, APK hoặc tập APKs đúng kênh**, tạo và xác minh artifact release, hiểu khóa ký và hành trình cập nhật, kiểm đặc tính giao hàng trên thiết bị, quản lý bảo mật CI và bảo toàn dữ liệu người dùng. Các tên app, kích thước và log trong bài thực hành là **dữ liệu giả định**, không phải số liệu đã đo trên repository.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Giải thích sự khác nhau giữa **Android App Bundle `.aab`**, **APK `.apk`**, **APK Set `.apks`** và các **split APK**; phân biệt upload artifact với installable artifacts.
2. Chọn định dạng phát hành theo **Google Play, cửa hàng khác, tải trực tiếp, MDM/enterprise, lab QA** mà không giả định tất cả kênh hỗ trợ cùng format.
3. Mô tả cách Google Play tạo và ký APK tối ưu cho ABI, mật độ màn hình và ngôn ngữ từ AAB; không coi AAB là tệp cài trực tiếp.
4. Hiểu **base module, configuration APK, dynamic feature module**, tính tương thích cài đặt và điều kiện delivery.
5. Phân biệt **upload key** và **app-signing key** của Play App Signing, giải thích vì sao fingerprint ký APK trên máy có thể khác fingerprint AAB upload.
6. Lựa chọn chiến lược khóa khi cần cập nhật cùng một `applicationId` qua nhiều kênh; thấy rủi ro của việc để Google tạo khóa ký mà doanh nghiệp không nắm khóa private.
7. Thiết lập `applicationId`, `versionCode`, `versionName`, `minSdk`, `targetSdk`, ABI và release variant phù hợp với kênh.
8. Sử dụng Gradle/Android Studio để tạo AAB hoặc APK, cùng các lệnh `bundletool`, `apksigner`, `zipalign`, `adb` để kiểm chứng với **khóa và thiết bị thử nghiệm đúng thẩm quyền**.
9. Phân biệt Gradle-generated signing, ký AAB bằng JAR signature và ký APK bằng APK Signature Scheme; kiểm thứ tự align trước khi ký APK thủ công.
10. Tính download size của **mỗi cấu hình thiết bị** và tổng byte tiết kiệm trên một cohort giả định, không lấy kích thước `.aab` thay download size.
11. Kiểm tra các trường hợp dynamic feature, tải thêm ngôn ngữ, Play Asset Delivery và vì sao một universal APK không tự chứa tất cả on-demand modules.
12. Test nâng cấp phiên bản đã cài, sự liên tục chứng chỉ ký, offline drafts/outbox, background sync và account isolation trước khi phân phối.
13. Đọc báo lỗi package install/signature/version mismatch để phân biệt format lỗi, chính sách kênh và lỗi ứng dụng.
14. Thiết kế release CI tránh để lộ keystore/password/tokens và ngăn untrusted pull request đi qua privileged signing job.
15. Xây bộ **quality gates** cho artifact, certificate, package identity, cỡ tải, quyền, tính tương thích, dữ liệu và tình trạng rollout.
16. Đưa ra quyết định release khi có chứng cứ **AAB built ≠ APK delivered ≠ installed ≠ published**.
17. Giải tình huống cùng mã nguồn đóng gói Play AAB/MDM APK với một số mẫu thiết bị, tính download savings và đánh giá các phiên bản/certificates hợp lệ.
18. Lập ma trận test theo đường cài, nâng cấp, kênh, ABI, ngôn ngữ, Android API và trạng thái online/offline.

## 1. Tình huống: một app, ba kênh, nhiều loại gói

Nhóm xây dựng ứng dụng **Phiếu hiện trường**, dùng Kotlin và Android SDK. Một công ty sử dụng Google Play cho nhân viên phổ thông, MDM để quản lý thiết bị nội bộ và một nhóm QA thử tính năng trên nhiều ABI/màn hình.

Nhóm build được `field-release.aab`, nhưng nhân viên IT thử gửi tệp này qua công cụ MDM như APK và việc cài đặt thất bại. Người khác chuyển sang `field-release-universal.apk` nhưng đã ký bằng **upload key**, không trùng chứng chỉ ký của bản đã cài từ Play. Một nhóm khác tăng `versionName` mà không tăng `versionCode`, rồi thắc mắc vì sao store từ chối bản cập nhật.

Đây là ba vấn đề **khác nhau**:
- AAB không phải tệp APK mà Android Package Manager có thể cài trực tiếp.
- Đường cập nhật của cùng package ID phụ thuộc **chứng chỉ ký tương thích** và versionCode.
- Mỗi kênh có yêu cầu về format, khóa ký, delivery và workflow riêng.

Bài học xây một quyết định phát hành **theo kênh**, không tìm một “file release tốt nhất cho mọi trường hợp”.

## 2. Định nghĩa và mối quan hệ giữa các định dạng

| Artifact | Dùng để làm gì | Cài trực tiếp bằng Package Manager? | Ai sử dụng |
|---|---|---|---|
| **`.aab` Android App Bundle** | Chứa code/resources/assets để công cụ phân phối tạo APK theo thiết bị | **Không** | Play Console, hệ thống nhận AAB có hỗ trợ |
| **`.apk` Android Package** | Đơn vị package cài/kiểm chứng chữ ký bởi Android | **Có**, khi phù hợp OS, chữ ký và package | OS, enterprise/MDM, store nhận APK, QA |
| **`.apks` APK Set archive** | Container do `bundletool` tạo chứa một hoặc nhiều APKs/configurations | **Không**, không đưa nguyên `.apks` cho Package Manager | `bundletool install-apks`, QA/automation |
| **Split APK(s)** | Base APK + configuration/dynamic feature APKs tương thích | **Có theo tập đồng bộ**, không chỉ cài random split | Play delivery, `bundletool`, PackageInstaller session |
| **Universal APK** | APK đơn chứa tài nguyên/cấu hình rộng hơn để cài dễ | **Có** nếu ký/ABI/feature tương thích | QA, sideload, một số kênh doanh nghiệp |
| **Asset pack** | Nội dung kích thước lớn được vận chuyển theo cơ chế asset delivery | Không đồng nghĩa APK truyền thống | Play Asset Delivery / content pipeline tương thích |

**Không đổi tên `.aab` thành `.apk`**: ZIP internals/schema, manifest encoding và split generation khác nhau. Một AAB phải đi qua **công cụ build/distribution phù hợp** trước khi thiết bị có APK cài.

## 3. AAB là format xuất bản, APK mới là format thực thi được cài

~~~mermaid
flowchart TD
    S["Source + assets + Gradle release variant"] --> A["Signed Android App Bundle .aab"]
    A --> P["Google Play + Play App Signing"]
    P --> D["Device-specific signed APKs"]
    D --> X["Android Package Manager"]
    A --> B["bundletool local QA"]
    B --> C["APK Set .apks"]
    C --> T["bundletool install-apks"]
    T --> X
    S --> K["Signed release APK"]
    K --> M["MDM / alternative store / managed sideload"]
    M --> X
~~~

Dòng bên trái Play có **hai tầng ký**: nhóm ký bundle upload, Play xác minh upload identity và dùng app-signing key để ký APK cho người dùng. Dòng MDM/alternative APK nhóm tự quản ký APK (trừ khi nhà phân phối mô tả rõ cơ chế ký khác).

**AAB nhỏ hơn APK trên máy không phải quan hệ bắt buộc**: `.aab` là artifact chứa nhiều cấu hình, có thể lớn hơn hoặc nhỏ hơn một APK cụ thể tùy compression/modules; **đơn vị so cho người dùng** là download bytes/installed size từ chính đường delivery.

## 4. Vì sao Google Play ưu tiên Android App Bundle?

Google Play dùng AAB để tạo **APK tối ưu theo cấu hình** thay vì tải toàn bộ ABI/density/languages cho mọi thiết bị. Những lợi ích thường thấy:
- Giảm dữ liệu tải thừa nếu app có nhiều native ABI và tài nguyên density/locales.
- Quản lý một artifact đầu vào cho nhiều thiết bị, tránh tự chia nhiều APK theo quy tắc phức tạp.
- Hỗ trợ delivery của **dynamic features** và assets theo những chế độ Google Play hỗ trợ.
- Play App Signing quản lý app-signing key, giúp dùng upload key tách biệt.
- Một phần tương thích/device targeting có thể được Play Console phân tích trước rollout.

Theo tài liệu Android hiện hành, ứng dụng mới phân phối qua Google Play dùng AAB/Play App Signing theo yêu cầu áp dụng từ năm 2021; **ứng dụng cũ có trường hợp chuyển tiếp**. Cần kiểm chính sách Play Console và nhóm ứng dụng cụ thể thay vì khẳng định mọi APK lịch sử đã bị loại bỏ.

**Điều Play tối ưu không phải** “mọi máy chỉ tải một APK”. Một thiết bị thường cài **base APK và các configuration APK** tương ứng; dynamic feature modules có thể xuất hiện theo điều kiện delivery.

## 5. Chọn định dạng theo kênh trước khi chạy Gradle

| Kênh/nhu cầu | Artifact ưu tiên | Ai ký bản cài | Cần xác minh |
|---|---|---|---|
| **Google Play** cho app mới / cập nhật chuẩn | **Signed `.aab`** | Play App Signing ký APK; app upload bundle dùng upload key | App ID, versionCode, Play eligibility, device delivery |
| **Alternative app store** chấp nhận AAB | AAB nếu **họ xác nhận** hỗ trợ và cơ chế key/delivery | Theo hợp đồng store | Signing continuity, policy, split/features |
| **Alternative app store** nhận APK | **Signed `.apk`** hoặc multiple APKs nếu store hỗ trợ | Theo store policy; nhóm thường tự ký | Chứng chỉ update, min/target SDK, ABI, size |
| **MDM/enterprise** yêu cầu tệp cài đơn | **Signed universal/compatible APK** | Khóa ký nhóm quản lý | Install/update, device fleet, certificate |
| **QA local của AAB** | `.aab` → `.apks` qua bundletool | Test signing theo quy trình được chấp thuận | Base/config splits, devices/simulated specs |
| **Sideload trực tiếp** | **Signed `.apk`**, không phải AAB | App producer | User consent/OS restrictions, provenance, update |
| **Kênh desktop trình mô phỏng/thiết bị giả** | Theo trình cài của kênh, thường APK sets/APK | Test key nếu chỉ lab | Architecture, package identity, protected data |

**Không giả định “mọi cửa hàng Android hỗ trợ AAB”**. Cần xem documentation của từng kênh về format, signing, giới hạn size, versionCode, review và cập nhật. Nếu kênh chỉ nhận APK, chọn đúng APK; nếu không rõ, **HOLD** quyết định upload thay vì tự phát hành.

## 6. Trục quyết định: khả năng cập nhật quan trọng hơn tiện chuyển file

Mẫu câu hỏi trước khi chọn artifact:

1. **Đang tạo app mới hay cập nhật app đã cài?**
2. Người dùng hiện có `applicationId`, `versionCode` và **app-signing certificate** nào?
3. Kênh hiện tại và kênh mới có dùng được **cùng certificate lineage** không?
4. Kênh mới nhận AAB hay APK? Có split support/dynamic feature service không?
5. Có thiết bị không có Google Play services, network ổn định hay Play Store không?
6. Có yêu cầu offline install, managed update, asset pack, bản đa ngôn ngữ không?
7. Có bắt buộc giữ bản nháp offline, session, media và outbox qua update không?
8. Có chứng cứ QA trên ABI, density, Android version và rollout policy không?

Một tệp APK ký hợp lệ có thể **cài mới thành công** nhưng **không cập nhật được ứng dụng cùng package ID** nếu certificate khác. Với thiết bị có dữ liệu nghiệp vụ, lỗi này là vấn đề dữ liệu và quyền truy cập, không chỉ “cài một file khác”.

## 7. Base module, cấu hình thiết bị và dynamic features

Một AAB có **base module** và có thể có feature modules. Toolchain chia delivery theo:
- **ABI**: native libraries `arm64-v8a`, `armeabi-v7a`, `x86_64`… nếu đóng gói.
- **Screen density**: tài nguyên raster cho density phù hợp.
- **Language**: tập resources theo locale của thiết bị, tùy app configuration.
- **Dynamic feature modules**: được thiết kế với chế độ install-time/on-demand/conditional theo runtime và kênh tương thích.
- **Assets**: Play Asset Delivery hỗ trợ một số chế độ phân phối gói tài nguyên; phải kiểm SDK/play policy thực tế.

**Không phải mọi loại file đều bị split**. Một file business JSON nằm trong `assets/` của base không tự chia theo ngôn ngữ như Android localized resources, trừ khi app/cấu hình tự xử lý. Nếu có native SDK bên thứ ba, kiểm **thực tế những ABI** có trong bundle.

## 8. Điều gì được và không được bảo đảm khi tải APK tối ưu?

| Trường hợp | Hành vi mong đợi | Rủi ro cần kiểm |
|---|---|---|
| Thiết bị arm64, locale vi, density cao | Base + arm64 resources/libraries + vi/density phù hợp | Native `.so` có đúng ABI |
| Người dùng đổi locale sau khi cài | Play có thể phân phối thêm language splits | Dynamic locale picker không thấy resources |
| Device mới có density khác | Package phù hợp cấu hình | Không hardcode resource filename |
| Feature on-demand chưa được tải | UI nên hiển thị install/loading/error flow | Crash khi truy cập feature chưa cài |
| Device không có Play Store | Không thể mặc định Play Feature Delivery hoạt động | Có fallback kênh khác hoặc gói phù hợp |
| Universal APK | Một APK dễ chia sẻ | Có thể lớn hơn; một số dynamic modules không fused |
| Release có asset packs | Phân phối qua dịch vụ hỗ trợ | App offline khi asset chưa tải, quota/space |

Đặc biệt, **universal APK từ bundletool chỉ bao gồm dynamic feature modules được cấu hình fused** (`dist:fusing`). Không nên coi một universal APK đã chứa mọi module cài theo nhu cầu nếu chưa test.

## 9. Các thuộc tính Android release phải nhất quán

Ví dụ Gradle Kotlin DSL, **chỉ để minh họa**:

~~~kotlin
android {
    namespace = "com.example.field"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.field"
        minSdk = 26
        targetSdk = 35
        versionCode = 380105
        versionName = "3.8.1"
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            // Signing config được inject qua protected build
            // không hardcode key/password trong repo.
        }
    }
}
~~~

`namespace` dùng cho code/generated R, **không thay** `applicationId` là định danh package của app khi cài. `versionName` là chuỗi hiển thị; **`versionCode` phải tăng** để hệ thống và kênh nhận bản cập nhật mới. `minSdk` quy định thiết bị tối thiểu; `targetSdk` ảnh hưởng hành vi và chính sách phân phối; `compileSdk` quy định API dùng khi build.

Theo Play Console Help, giá trị `versionCode` để upload lên Google Play không được vượt **2.100.000.000**. Đây là **giới hạn của Play**, không nên đồng nhất với maximum integer Android nói chung. Đối với release thực tế, luôn kiểm lại điều kiện Play Console trước khi upload.

## 10. Nâng phiên bản: versionCode, package ID và chữ ký

Android kiểm tính hợp lệ update dựa trên **cùng package identity** và các yêu cầu như **chữ ký tương thích** và **version**. Ví dụ:

| Bản đang cài | Bản muốn cài | Kết quả kỳ vọng |
|---|---|---|
| `com.example.field` code `380100`, cert `K_APP` | Same ID, code `380105`, cert `K_APP` | Có thể update nếu các điều kiện khác phù hợp |
| `com.example.field` code `380100`, cert `K_APP` | Same ID, code `380105`, cert `K_UPLOAD` | **Không update do certificate mismatch** |
| `com.example.field` code `380105`, cert `K_APP` | Same ID, code `380100`, cert `K_APP` | Downgrade thường bị ngăn bởi OS/policy |
| `com.example.field` code `380100`, cert `K_APP` | `com.example.field.enterprise`, code `380105`, cert `K_ENT` | App **khác**, cài song song nếu OS/policy cho |
| `com.example.field` code `380105`, cert `K_APP` | Same ID, code `380105`, cert `K_APP` | Không phải bản **cập nhật có versionCode mới**; hành vi reinstall không thay version |

Trong thực tế còn **signing certificate lineage/key rotation** mà Android và Play hỗ trợ theo điều kiện; không giản lược “mọi key rotation đều bất khả thi”. Tuy nhiên key rotation phải tuân giao thức nền tảng, test trên OS min/target và kênh thật; không tự đổi keystore rồi hy vọng update được.

## 11. Những gì `versionCode` không làm thay bạn

Tăng versionCode **không**:
- Tự sửa chứng chỉ không khớp.
- Migrate Room/SQLite database hoặc giữ media files.
- Đảm bảo app có offline sync đúng sau update.
- Tự đáp ứng target API policies của Google Play.
- Tự đồng bộ Play/MDM/alternative store thành một lịch phát hành.
- Giúp update từ app có `applicationId` khác.
- Bảo đảm users nhận update ngay: rollout, store, device policy và network là các biến riêng.

**Khả năng nâng cấp thật phải kiểm trên thiết bị với dữ liệu trước update**, không chỉ cài mới release APK trên emulator rỗng.

## 12. Quyết định AAB hay APK dưới góc độ rủi ro

~~~mermaid
flowchart TD
    A["Chọn kênh và target cohort"] --> B{"Store hỗ trợ AAB?"}
    B -->|"Có: Google Play"| C["Build signed AAB với upload key"]
    C --> D["Play App Signing + device targeting"]
    B -->|"Có: provider khác"| E["Kiểm contract AAB, signing, delivery của provider"]
    B -->|"Không / MDM / sideload"| F["Build signed installable APK"]
    F --> G{"Có app cùng package đã cài?"}
    G -->|"Có"| H["Check app-signing cert + versionCode"]
    G -->|"Không"| I["Check installer/device policy"]
    H --> I
    D --> J["Kiểm trên Play track / device"]
    E --> J
    I --> J
    J --> K["Upgrade/offline/auth/permissions regression"]
    K --> L{"Gates + evidence PASS?"}
    L -->|"Không"| M["BLOCK hoặc HOLD"]
    L -->|"Có"| N["Release approval/rollout có kiểm"]
~~~

**Thứ tự an toàn:** xác định channel/identity → packaging/signing → delivery test → update/data tests → release approval. Tránh quyết định format chỉ dựa trên việc file nào “dễ gửi qua chat”.

## 13. Play App Signing: upload key và app-signing key không phải một

Theo tài liệu Android, với **Play App Signing** có hai vai trò:

| Khóa/chứng chỉ | Ai giữ/use | Dùng cho bước nào | Điều **không** được suy |
|---|---|---|---|
| **Upload key** (`K_UPLOAD`) | Nhà phát triển bảo vệ private key; Play giữ upload certificate | Ký `.aab` trước upload; Play kiểm tính hợp lệ nguồn upload | Không phải mặc định cert APK cài trên thiết bị |
| **App-signing key** (`K_APP`) | Google Play quản lý để ký APK phát cho users; có thể là khóa do Google tạo hoặc developer cung cấp theo enrolment | Ký APK thực tế mà thiết bị cài/cập nhật qua Play | Không nhất thiết developer có private key để ký APK ngoài Play |
| **Public certificate fingerprint** | Có thể chia sẻ khi đăng ký API/provider | Dùng nhận diện chữ ký, OAuth/API restriction, xác minh update lineage | Không phải private signing key hoặc password |

~~~mermaid
sequenceDiagram
    participant CI as Protected build CI
    participant PLAY as Google Play
    participant DEVICE as Android device
    CI->>CI: Build AAB, sign with K_UPLOAD
    CI->>PLAY: Upload signed AAB
    PLAY->>PLAY: Validate upload certificate & release policy
    PLAY->>PLAY: Generate targeted APKs; sign with K_APP
    PLAY->>DEVICE: Deliver signed APK set
    DEVICE->>DEVICE: Verify K_APP + version/package constraints
~~~

**Hệ quả thiết thực:** Nếu lấy `app-release.aab` ký với upload key rồi tạo universal APK ở lab ký bằng chính upload key, APK lab có thể **không cập nhật** được ứng dụng Play đã cài mang chứng chỉ app-signing key. Đây là sai ranh giới ký, không thể sửa bằng versionCode.

## 14. Khi doanh nghiệp cần cập nhật cùng package từ Play và MDM

Có hai thiết kế hợp lệ nhưng **khác nhau**:

**Phương án A — cùng app ID, tiếp tục update xuyên kênh:**
- Developer có/chọn **app-signing key dùng chung**, cung cấp qua cơ chế enrollment được Play hỗ trợ (nếu là app mới và policy cho phép).
- Play ký APK bằng `K_APP`, còn MDM APK **cũng** được ký bằng `K_APP` do developer giữ theo quy trình protected signing.
- AAB tải lên Play **vẫn** có thể ký bằng upload key riêng `K_UPLOAD`.
- Các update phải có cùng package, certificate identity/lineage hợp lệ và versionCode tăng trên mỗi update được người dùng dự kiến nhận.
- Trade-off: developer phải bảo vệ `K_APP` private key và không phát tán sang CI/MDM client; mất/lộ khóa làm tăng rủi ro cho nhiều kênh.

**Phương án B — Play dùng khóa do Google tạo, doanh nghiệp không có private `K_APP`:**
- Đừng giả có thể lấy `K_APP` private từ Play.
- Một APK MDM ký bằng `K_MDM` không thể **tự động trở thành update** cho cùng package của bản Play ký `K_APP`.
- Chọn luồng Play managed distribution nếu phù hợp, hoặc build app riêng `applicationId` (coi là **một app khác**, sandbox/data khác), hoặc nghiên cứu cơ chế chuyển khóa/chuyển kênh **được nhà phân phối và Android hỗ trợ**.
- **Không** hướng dẫn người dùng gỡ bản Play để cài MDM như workaround mặc định: uninstall có thể làm mất local drafts/attachments nếu không có migration/export phù hợp.

### Ràng buộc cập nhật và version codes

Nếu người dùng đã có bản MDM code `380105`, Play chỉ có code `380105` thì **không phải update versionCode cao hơn**; release tiếp theo phải được hoạch định với mã tăng. Không tự biến mọi khác biệt channel thành “force install downgrade”. Lập một **global versionCode allocator** chung khi cùng `applicationId` xuất hiện qua nhiều kênh.

## 15. Android Studio: tạo signed Bundle hoặc APK ở đâu?

Lộ trình thao tác UI thông thường: **Build → Generate Signed Bundle / APK**, chọn `Android App Bundle` hoặc `APK`, module/flavor/build type `release`, signing keystore/alias được phép và output location.

Trước khi nhấn Generate:
- Xác định kênh theo mục 5, không tạo hai file “để dự phòng” rồi quên certificate.
- Chọn **release** thay vì debug, kiểm `isDebuggable` và minification/resource shrinking.
- Dùng signing material đúng **vai trò** (upload key cho AAB Play, app-signing key phù hợp cho APK trực tiếp).
- Không dùng keystore debug, keystore từ nhân viên rời công ty hoặc alias không được quản lý.
- Kiểm `versionCode`, `versionName`, `applicationId`, `minSdk`, `targetSdk`, `compileSdk`.
- Không upload artifact chỉ vì Android Studio hiện thông báo “success”.

Android Studio hữu ích khi tạo bản thủ công, nhưng với release thường xuyên nên duy trì **Gradle Wrapper/CI signing configuration rõ ràng**, reproducible inputs và stored artifact checksums.

## 16. Gradle CLI: các task build phải đúng định dạng

Ví dụ POSIX shell ở root dự án:

~~~bash
# Local diagnosis: Gradle version, JVM, wrapper
./gradlew --version

# Debug APK, không phải signed production release
./gradlew :app:assembleDebug --stacktrace

# Release APK nếu module/variant hỗ trợ
./gradlew :app:assembleRelease --stacktrace

# Release Android App Bundle (.aab)
./gradlew :app:bundleRelease --stacktrace

# Nếu có flavor, tên task có thể là:
# :app:bundlePlayRelease
# :app:assembleEnterpriseRelease
~~~

Các lệnh minh họa **không được chạy trong bước tạo bài**. Với module khác `app`, flavor khác hay custom build plugin, cần xem actual Gradle task list và CI contract trước khi chạy.

**`assembleRelease` không tương đương `bundleRelease`:** một bên tạo `.apk`, bên kia `.aab`. Cả hai có thể phụ thuộc signing setup; không suy Gradle tự ký release bằng một khóa đúng chỉ vì task exit code 0. Hãy kiểm output file, signer và version của **chính artifact**.

## 17. Định nghĩa release variants riêng theo kênh

Ví dụ Kotlin DSL **skeleton**, không chứa credentials:

~~~kotlin
android {
    namespace = "com.example.field"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.field"
        minSdk = 26
        targetSdk = 35
        versionCode = 380105
        versionName = "3.8.1"
    }

    flavorDimensions += "distribution"

    productFlavors {
        create("play") {
            dimension = "distribution"
            // Cùng applicationId để update cùng app.
        }
        create("enterprise") {
            dimension = "distribution"
            // Không đặt applicationIdSuffix nếu
            // doanh nghiệp thực sự cần same-app update.
        }
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            // Signing configs được CI inject qua
            // protected credentials, không commit private key.
        }
    }
}
~~~

Đây là **mẫu cấu trúc**: signing khác nhau theo variants thường cần cấu hình variant API/Gradle DSL cụ thể và review để gắn đúng keystore; không để `playRelease`/`enterpriseRelease` vô tình chia sẻ `K_UPLOAD` ở đường APK MDM. Không chỉ dựa `flavor` để bảo đảm secret isolation. `applicationIdSuffix` có thể thích hợp cho app doanh nghiệp độc lập, nhưng khi đó app mới **không phải update của app cũ**.

### Đồng nhất payload nghiệp vụ

Hai variants có thể dùng cùng domain/source code và repository nhưng khác distribution-only config. Nếu MDM build bật backend khác/Firebase config khác, nó đã là **sản phẩm hành vi khác** cần test auth/privacy/data compatibility riêng; không suy “cùng versionName” đồng nghĩa cùng dữ liệu.

## 18. Vị trí output: đừng hardcode khi chưa xác minh

Thông thường:
- AAB: `app/build/outputs/bundle/<variant>/... .aab`
- APK: `app/build/outputs/apk/<variant>/... .apk`

Tên, path, output metadata phụ thuộc module/flavor/AGP version và configuration. CI nên **lấy đúng output artifact theo variant**, kiểm file type, package ID, version, signer và checksum, không chọn tệp đầu tiên khớp `*.apk` trong thư mục `build` (rất dễ nhặt nhầm debug APK).

Một `app-debug.apk` có thể cài được cho QA nhưng **không phải** artifact có thể cập nhật bản Play của người dùng.

## 19. `bundletool`: tạo APK Set để kiểm một AAB

`bundletool` là công cụ Android dùng để tạo APKs từ bundle và mô phỏng phần logic phân phối. Một luồng lab với **debug/test signing**:

~~~bash
# BUNDLETOOL_JAR: đường dẫn tới bundletool JAR
# đã tải và verify checksum từ nguồn tin cậy.
# AAB là artifact vừa được build, không chứa secret.
java -jar "$BUNDLETOOL_JAR" build-apks \
  --bundle="app/build/outputs/bundle/playRelease/app-play-release.aab" \
  --output="artifacts/field-all.apks"

# Cài các APK phù hợp với thiết bị đã kết nối:
java -jar "$BUNDLETOOL_JAR" install-apks \
  --apks="artifacts/field-all.apks"
~~~

Khi không cung cấp signing options, bundletool có thể dùng **debug key** cho local APK generation; kết quả này chỉ phục vụ **lab**, **không được chuyển thành APK production** và **không được suy cập nhật từ bản Play sẽ thành công**.

Dùng `--ks`, `--ks-key-alias` và password file/secret handling được công cụ hỗ trợ khi phải test signer cụ thể trong protected environment; không đưa password vào command-line args/public build logs. Trong CI, nên cấp tối thiểu một key test riêng để tách khỏi private production app-signing key.

**Lưu ý:** `bundletool install-apks` chọn tổ hợp APK phù hợp cấu hình; lệnh `adb install artifacts/field-all.apks` **không đúng** vì `.apks` là archive.

## 20. `bundletool`: mô phỏng device spec và universal APK

~~~bash
# Lấy spec từ thiết bị thật/lab đã kết nối
java -jar "$BUNDLETOOL_JAR" get-device-spec \
  --output="artifacts/device-A.json"

# Dùng spec đã kiểm để tạo gói đúng thiết bị:
java -jar "$BUNDLETOOL_JAR" build-apks \
  --bundle="artifacts/field-release.aab" \
  --device-spec="artifacts/device-A.json" \
  --output="artifacts/field-device-A.apks"

# Chế độ universal cho QA/đường cài đơn APK:
java -jar "$BUNDLETOOL_JAR" build-apks \
  --bundle="artifacts/field-release.aab" \
  --mode=universal \
  --output="artifacts/field-universal.apks"
~~~

**`--mode=universal` vẫn tạo `.apks` archive**, bên trong có APK `universal.apk`. Phải extract/verify/sign theo phương án lab hoặc release phù hợp; không đổi phần mở rộng archive thành `.apk`.

**Giới hạn thực tế:** chỉ những dynamic feature modules có `dist:fusing` phù hợp mới được đưa vào universal APK. Các feature delivered on-demand và asset packs có thể cần cơ chế riêng. Universal không tự giải quyết mọi dependency của app ngoài Play.

### Đo ước lượng kích thước tải với bundletool

~~~bash
java -jar "$BUNDLETOOL_JAR" get-size total \
  --apks="artifacts/field-all.apks" \
  --device-spec="artifacts/device-A.json"
~~~

`get-size total` là **ước lượng compressed download** từ APK Set cho cấu hình tương ứng, không phải installed disk footprint hay byte patch update của Play. So hai thiết bị cần dùng device specs riêng, số liệu từ cùng bản build và cùng đơn vị; con số 39/35MiB ở fixture vẫn là **dữ kiện giả định**, không phải output lệnh trên.

### Mô phỏng device spec

Một JSON spec ví dụ (do tool tạo hoặc fixture được đối chiếu):

~~~json
{
  "supportedAbis": ["arm64-v8a"],
  "supportedLocales": ["vi"],
  "screenDensity": 560,
  "sdkVersion": 34
}
~~~

Các trường `supportedAbis`, `supportedLocales`, `screenDensity`, `sdkVersion` có ý nghĩa **chọn tổ hợp split**, không là dữ liệu phân tích cá nhân cần upload lên server. Không dùng một spec duy nhất thay QA matrix nhiều ABI/API/languages.

## 21. Cài split APK đúng cách

Base/config APKs phải là **cùng package/version/signing context**, và thiết bị cần đủ những split mà ứng dụng yêu cầu. Với `bundletool`:
- `build-apks` tạo `.apks`.
- `install-apks` chọn và cài APKs phù hợp.
- `extract-apks` có thể tạo bộ APKs cho device spec; nếu tự cài bằng `adb install-multiple`, phải chọn **đúng tập**, không lắp random split từ phiên bản khác.

Ví dụ `adb` phục vụ QA khi đã giải nén **đúng bộ cài đã ký**:

~~~bash
adb install-multiple \
  extracted/base-master.apk \
  extracted/config.arm64_v8a.apk \
  extracted/config.vi.apk \
  extracted/config.xxxhdpi.apk
~~~

Tên split APK trong ví dụ là **minh họa**, không bảo đảm bundletool thực tế sinh chính xác các tên này. Không giả mọi AAB luôn sinh bốn split hay mọi app có native libraries. Nếu cài thiếu split, app có thể báo missing splits/resource crash ngay cả khi từng file APK đều là ZIP hợp lệ.

## 22. Ngôn ngữ, density và ABI khi phát hành

Mặc định AAB hỗ trợ tối ưu theo ABI, density, language. Trong `android { bundle { ... } }` có các tùy chọn cấu hình split:

~~~kotlin
android {
    bundle {
        language {
            enableSplit = true
        }
        density {
            enableSplit = true
        }
        abi {
            enableSplit = true
        }
    }
}
~~~

**Phân biệt với `splits {}` khi build APK theo ABI/density**: cấu hình `splits` cho multiple APKs không tự điều khiển AAB; dùng `bundle` block để kiểm nhóm configuration APK. Tùy AGP version, DSL support/defaults có thể khác; đối chiếu docs tại thời điểm build.

Khi app có **language picker riêng** khác system locale, việc Play chỉ cấp ngôn ngữ phù hợp lúc cài có thể làm thiếu resource tại runtime. Có thể cân nhắc tắt language split hoặc **on-demand language API** theo Android/Play docs, rồi đo lại download size. Không coi `enableSplit=false` là “miễn phí”: kích thước tải có thể tăng.

## 23. Dynamic feature và Play Asset Delivery: không phụ thuộc âm thầm vào Play

Một nhóm chức năng như “Bản đồ ngoại tuyến” có thể được tách thành dynamic feature hoặc asset pack. Tuy nhiên:
- **Install-time**: dự kiến có ngay sau install theo điều kiện/phân phối.
- **On-demand**: code/asset chưa có tới khi app yêu cầu và service cấp.
- **Conditional**: delivery phụ thuộc device/API/region/config khi Play hỗ trợ.
- **Fast-follow/asset pack**: đường tải assets có lifecycle/size/cancellation riêng.
- **Alternative store/MDM**: có thể **không cung cấp Play Feature Delivery/Asset Delivery backend**; phải test đường thay thế hoặc đóng gói nội dung phù hợp.

Ví dụ UI khi chưa có asset:
1. Kiểm asset availability từ **API tương ứng**.
2. Nếu chưa có, thông báo trạng thái và xin quyền/điều kiện mạng phù hợp.
3. Thực hiện download có progress/cancellation/retry.
4. Đảm bảo app hoạt động offline nếu asset đã có, và có màn fallback nếu chưa có.
5. Test uninstall/update và cache lifecycle của asset.

**Không nhầm on-demand module với các tài nguyên cục bộ vốn phải có khi app offline**. Chuyển map asset bắt buộc sang Play-only service có thể phá kênh enterprise.

## 24. APK release: ký và kiểm tra chữ ký

Android **yêu cầu APK được ký** trước khi cài. AGP/Android Studio thường làm signing/alignment khi signing config đúng. Khi có custom pipeline thủ công, **thứ tự** rất quan trọng:

~~~bash
# Custom APK pipeline minh họa. Chỉ dùng trusted
# signing environment, đúng Build Tools version.
zipalign -P 16 -v 4 \
  unsigned-release.apk \
  aligned-release.apk

# apksigner có thể hỏi password tương tác hoặc đọc
# từ file/secret manager. KHÔNG hardcode password.
apksigner sign \
  --ks "protected/release-keystore.jks" \
  --ks-key-alias "release-signing-alias" \
  --out signed-release.apk \
  aligned-release.apk

# Chỉ in metadata cert nếu ACL logs cho phép:
apksigner verify --verbose --print-certs \
  signed-release.apk

zipalign -c -P 16 -v 4 \
  signed-release.apk
~~~

`zipalign -P 16` dùng khi cần kiểm căn chỉnh uncompressed shared libraries cho 16-KB page devices; còn `4` là alignment cho dữ liệu ZIP thông thường. **Zipalign phải chạy trước `apksigner`**: sửa APK sau ký thường làm chữ ký không hợp lệ. Nếu AGP đã thực hiện alignment/signing, **không cần** thao tác thay đổi artifact một lần nữa; chỉ verify.

`apksigner` dùng để ký/kiểm **APK**; AAB sử dụng ký JAR-compatible upload signing hoặc AGP build support, **không** lấy `apksigner sign` ký thẳng `.aab`.

## 25. Ký AAB upload và xác minh package/certificate

Ví dụ khi build tool đã tạo **AAB được ký đúng với upload key**:

~~~bash
./gradlew :app:bundlePlayRelease

# Kiểm JAR signature của AAB (không kiểm thay
# cho toàn bộ release policy):
jarsigner -verify -verbose -certs \
  app/build/outputs/bundle/playRelease/app-play-release.aab

# Kiểm manifest bundle và module base:
java -jar "$BUNDLETOOL_JAR" dump manifest \
  --bundle="artifacts/field-release.aab" \
  --module=base
~~~

Các đường dẫn chỉ minh họa; file Gradle tạo thực tế có thể khác. `jarsigner -verify` cho biết trạng thái chữ ký JAR/AAB nhưng **không chứng minh** rằng Play đang chấp nhận upload certificate, app ID/versionCode hoặc target API; phải kiểm trong Play Console protected/test track.

**Không trộn fingerprint**:
- AAB upload certificate có thể là `K_UPLOAD`.
- APK người dùng nhận qua Play có fingerprint `K_APP`.
- APK MDM phải ký bằng chứng chỉ **hợp lệ cho thiết bị đang cập nhật**.

Vì vậy so fingerprint APK Play với AAB mà thấy khác **không tự là lỗi**. Điều quan trọng là kiểm đúng certificate cho **đúng vai trò**.

## 26. Nhận diện artifact bằng công cụ, không chỉ tên file

Trước khi đưa bất kỳ artifact nào vào kênh:

~~~bash
# Đọc package ID và version từ APK cụ thể:
apkanalyzer manifest application-id signed-release.apk
apkanalyzer manifest version-code signed-release.apk
apkanalyzer manifest version-name signed-release.apk

# Kiểm cert APK (metadata, không in private key):
apksigner verify --verbose --print-certs \
  signed-release.apk

# Kiểm file hashes; SHA-256 chứng minh tính nguyên vẹn
# của một file cụ thể khi đối chiếu với giá trị đã lưu:
sha256sum signed-release.apk

# AAB cần kiểm module/base manifest bằng bundletool;
# file AAB không thể được 'adb install' trực tiếp.
~~~

Các công cụ `apkanalyzer`, `apksigner` và `sha256sum` cần được resolve từ SDK/OS đúng phiên bản. Ở Windows/PowerShell, dùng công cụ checksum tương ứng (`Get-FileHash`) thay vì giả mọi runner có GNU utilities.

`sha256sum` cho một file không chứng minh có **chứng chỉ ký hợp lệ** hay app đã được Store chấp nhận; nó xác định **đúng file** dùng trong release approval. Khi so Play APK, MDM APK và AAB, hashes **phải khác nhau trong nhiều trường hợp hợp lệ** vì các formats/signers/contents khác.

## 27. Kiểm cập nhật APK trên thiết bị có sẵn dữ liệu

Một bài test QA cần làm **hai hướng**:
- **Fresh install:** thiết bị mới chưa có package; mở app, quyền, login, startup.
- **In-place update:** thiết bị đã có **đúng package và certificate** của release cũ, local DB/outbox và session; cài bản mới **mà không uninstall**.

Ví dụ QA trên thiết bị được phép:

~~~bash
adb devices -l
adb install -r signed-release.apk

# Kiểm bản đang cài sau update; output cần redact khi share:
adb shell dumpsys package com.example.field
~~~

`adb install -r` có thể update nếu package/signature/version tương thích; **không** được dùng lệnh đó như cách bỏ qua signature verification. Không dùng `adb uninstall` trước khi test update: uninstall xóa app data theo hành vi thông thường, làm mất cơ hội phát hiện migration/data-loss.

**Không nhập `-d` để ép downgrade trên thiết bị có bản nháp thật.** Downgrade có thể không được OS cho phép, và DB schema mới có thể không đọc được bởi binary cũ.

## 28. Lỗi cài đặt: nguyên nhân có thể nằm ở định dạng, chữ ký hoặc ABI

| Triệu chứng/nhóm lỗi | Giả thuyết đầu tiên | Cách kiểm an toàn |
|---|---|---|
| `adb install file.aab` báo không phải APK | Sai artifact type | Dùng AAB qua Play/bundletool |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Same package nhưng chữ ký không tương thích | So app signing cert và APK cert |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | code mới thấp hơn bản đã cài | So versionCode, phát hành mã cao hơn |
| `INSTALL_FAILED_NO_MATCHING_ABIS` | Không có native ABI phù hợp | Kiểm `.so`, ABI thiết bị, generated splits |
| `INSTALL_FAILED_MISSING_SPLIT`/startup thiếu class/resource | Cài thiếu split hoặc feature | Cài đúng APK Set, kiểm manifest |
| APK `INSTALL_PARSE_FAILED_NO_CERTIFICATES` | Signing absent/corrupt | `apksigner verify` |
| `INSTALL_FAILED_INSUFFICIENT_STORAGE` | Thiếu dung lượng | Test disk/installed size, đừng xóa user data tùy ý |
| `INSTALL_FAILED_OLDER_SDK` | `minSdk` vượt OS | Kiểm device API và Gradle config |
| App cài được nhưng mở crash | Runtime/resource/ABI/permission/feature | Logcat, stack trace, test release build |
| Play reject upload | Chính sách/track/signing/version/target/API | Kiểm Play Console reason, không suy từ adb |
| MDM không cài được AAB | MDM chỉ nhận APK | Chọn artifact đúng channel contract |

**Tên lỗi cụ thể phụ thuộc Android version/installer/API**; đừng xây monitor chỉ match duy nhất một chuỗi. Một APK có thể vượt `apksigner verify` nhưng vẫn không hợp lệ để update package đang cài do cert khác.

## 29. Đa APK (multi-APK) không phải cùng nghĩa với App Bundle

Một số kênh có thể nhận **nhiều APK** cho các nhóm ABI/density/API theo quy tắc riêng. Lựa chọn này cần:
- Version codes khác biệt/quy tắc ưu tiên tương thích để kênh chọn đúng artifact.
- Device coverage không có “lỗ hổng” ABI/API/density.
- Certificate signing giống/lineage hợp lệ giữa mọi APK của cùng package.
- Review policy của kênh về overlapping variants và migration sang AAB.
- Nhiều gói để upload/test/rollback tăng chi phí vận hành.

**AAB với Google Play** giảm việc quản lý thủ công nhiều APK, nhưng không biến mọi kênh APK-only thành AAB-capable. Với MDM muốn một file, universal APK có thể thích hợp nếu kích thước hợp lệ và mọi feature cần thiết đều có.

## 30. Android 15+ và yêu cầu bộ nhớ trang 16 KB

Packaging không chỉ là file extension. App sử dụng thư viện native `.so` có thể gặp lỗi cài/chạy trên thiết bị dùng **16 KiB page size** nếu ELF segment hoặc ZIP alignment chưa phù hợp.

Theo trang Android Developers [Support 16 KB page sizes](https://developer.android.com/guide/practices/page-sizes), được đối chiếu ngày **15/12/2026**:
- Google Play yêu cầu các app target **Android 15 / API 35 trở lên** hỗ trợ 16-KB page sizes trên thiết bị 64-bit.
- Trang policy hiện nêu **từ 01/02/2027** các bản cập nhật không hỗ trợ 16 KB page sizes sẽ không được phát hành theo điều kiện trang đó.
- Đây là **chính sách có ngày áp dụng có thể thay đổi**; trước release thật phải kiểm lại Play Console và tài liệu mới nhất, không chỉ nhớ ngày từ bài học.
- Apps chỉ dùng Java/Kotlin và SDKs không chứa native code thường sẵn tương thích hơn; dù vậy vẫn phải test hành vi.
- Apps có NDK/third-party `.so` cần kiểm **ELF segment alignment và packaged library alignment**, không chỉ zipalign APK.

### Quy trình kiểm

~~~bash
# Trên thiết bị lab/AVD 16-KB page size:
adb shell getconf PAGE_SIZE
# Expected: 16384 (bytes).

# Xác minh ZIP alignment của APK đã tạo:
zipalign -c -P 16 -v 4 \
  signed-release.apk
~~~

**Không coi một kiểm tra `zipalign` PASS là đủ**: shared libraries còn phải được link/build hỗ trợ 16 KB (NDK/toolchain/prebuilt SDKs). Kiểm APK Analyzer/ELF alignment, chạy startup, camera/media/map SDK và background flows trên device/AVD 16 KB. Khi dùng Unity/Flutter/KMP/native plugins, vẫn phải kiểm các `.so` thực tế.

## 31. Thư viện native, ABI và kênh MDM

Nếu kênh enterprise có thiết bị arm64 lẫn 32-bit:
- APK release phải chứa `.so` cho ABI được hỗ trợ, nếu app phụ thuộc native code; hoặc có nhiều APKs có rules rõ.
- Không lầm `minSdk` với ABI support: máy API34 vẫn có thể thiếu thư viện ABI đúng.
- Cần kiểm SDK camera/maps/media và cross-platform runtimes có bao gồm `.so` cần thiết.
- Kiểm 16 KB page-size khi áp dụng và native dependencies đủ toolchain support.
- Đặt threshold installed disk/first start: universal APK lớn hơn optimized delivery, máy low storage có thể cài thất bại.
- `splitApks` của Play có thể không tương ứng tệp cài MDM đơn; MDM fleet cần universal/fused/asset policy riêng.

**Cùng app logic không đảm bảo cùng behavior** nếu kênh thiếu Play services, dynamic-feature installer hoặc asset provider. Kênh là một phần của compatibility matrix.

## 32. Giữ local database/outbox qua thay APK

App Phiếu hiện trường có bản nháp offline. Một phát hành an toàn phải giữ các bất biến:
1. `applicationId` không bị đổi khi muốn in-place update cùng app.
2. Signing cert/lineage tương thích với bản đang cài.
3. DB schema migration hỗ trợ đường nâng từ **mọi phiên bản còn hoạt động**.
4. Bản nháp/outbox, `opId`, `accountScope`, attachments và revisions không bị mất sau update.
5. Retry không tạo hai effects trên server; mất HTTP ACK không là operation thất bại.
6. App không đọc cache user A vào session B sau update.
7. WorkManager/background sync khôi phục đúng trạng thái, không enqueue trùng do boot/update.
8. Không tự tuyên draft `SYNCED` khi chỉ local transaction thành công.

**APK được cài thành công ≠ dữ liệu đã migrate thành công.** Với local data quan trọng, kiểm migration fixtures có offline pending items, disk-space low, process death và recovery.

## 33. Hành trình cập nhật offline: receipt và idempotency

~~~mermaid
sequenceDiagram
    participant U as User
    participant OS as Android Package Manager
    participant DB as Local DB/outbox
    participant APP as Updated app
    participant SV as Backend
    U->>DB: Save draft opId=op-42-A1 while offline
    OS->>OS: Verify same package/certificate/version
    OS->>APP: Launch newer package
    APP->>DB: Open/migrate DB; keep PENDING opId
    APP-->>U: Draft saved locally, not synced
    APP->>SV: Sync opId, account, expectedRevision
    SV->>SV: Authz + idempotency + revision
    SV--xAPP: Commit succeeded, ACK lost
    APP->>SV: Retry SAME opId/body
    SV-->>APP: Return prior receipt (no new effect)
    APP->>DB: Mark matching op ACKED
~~~

Một bản cập nhật không được tự đổi `opId` của operation đang PENDING. Nếu Play và MDM đổi installer nhưng package/signature compatible, **repository/outbox semantics vẫn phải giữ**.

Đây là logic sản phẩm, không được “bỏ qua vì bài học chỉ nói AAB”.

## 34. R8, resource shrinking và artifact release thực

Một gói APK/AAB được release build có thể khác debug:
- R8 minify/optimize loại/chuyển đổi code, ảnh hưởng reflection/serialization.
- Resource shrinking loại assets/resources coi là không dùng.
- Native library stripping và packaged ABI, debug symbols khác.
- Manifest placeholders, endpoint config, permissions, `debuggable` khác.
- App Links/OAuth/API key restriction có thể phụ thuộc **package + signing certificate**.

**Cần test với release-like artifact** đã qua cùng minification/resource config, không chỉ `assembleDebug`.

### Signing fingerprints và services

Google Maps, OAuth, Firebase/App Links hoặc các API bên ngoài có thể đăng ký **SHA-1/SHA-256 của app-signing certificate**. Với Play App Signing, phải dùng fingerprint **của APK Play phân phối**, không mặc nhiên upload certificate. Với MDM dùng cert khác, cần đăng ký/kiểm theo policy provider, không đưa private key vào app hoặc remote config.

Nếu login/maps chỉ lỗi sau cài từ Play nhưng debug/MDM hoạt động, **certificate fingerprint mismatch** là một giả thuyết mạnh cần kiểm.

## 35. Ký release trong CI theo quyền tối thiểu

Một pipeline phù hợp nên:
- Checkout source SHA sạch, Gradle Wrapper/AGP/JDK/SDK pinned/reviewed.
- Xác định target channel `play`/`enterprise` ở job metadata.
- Kéo credentials từ **protected secret store** chỉ trong approved signing job.
- Tách `K_UPLOAD` dùng ký AAB Play và `K_APP` dùng ký APK trực tiếp; có audit riêng.
- Không chạy untrusted PR scripts trong job giữ signing private keys.
- Không ghi `.jks`, passwords, base64 keys, signing config secrets vào Git/CI logs/artifacts.
- Kiểm output cert fingerprint, applicationId, versionCode, release type và artifact digest.
- Chỉ promote **artifact đã kiểm** sang upload/MDM, không rebuild khác từ source sau approval nếu không có provenance mới.
- Có rotation/recovery playbook cho upload key (theo Play support), và incident response riêng nếu app-signing key bị lộ.
- Phân quyền upload Play Console/MDM riêng, không gộp vào một developer account cá nhân.

**Không có lý do gửi keystore production qua email/chat** chỉ vì tester cần một universal APK. Dùng QA key/build; nếu kiểm update release thật phải chạy trong protected lab với policy rõ.

## 36. Đầu ra release: manifest/digest/provenance, không chỉ file `.aab`

Mỗi release có thể ghi một record (đây là **YAML minh họa**, không tạo file riêng):

~~~yaml
release_id: "field-3.8.1-rc05"
commit: "4f2ac19"
application_id: "com.example.field"
version_code: 380105
version_name: "3.8.1"
channel: "google-play-internal"
variant: "playRelease"
artifact_type: "AAB"
artifact_path: "artifacts/field-play-380105.aab"
artifact_sha256: "<sha256-from-real-build>"
signing_role: "UPLOAD_KEY"
signing_cert_id: "K_UPLOAD"
expected_delivered_signer_id: "K_APP"
android_toolchain:
  gradle_wrapper: "<verified-version>"
  agp: "<verified-version>"
  jdk: "<verified-version>"
  android_sdk: "<verified-version>"
qa:
  status: "NOT_RUN"
  reference: ""
distribution:
  status: "NOT_UPLOADED"
~~~

`<sha256-from-real-build>` là **placeholder**, không được thay bằng giá trị ngẫu nhiên rồi tuyên artifact verified. Nếu có build thật, tạo digest bằng tool và gắn vào record đã kiểm quyền.

Cần tách **artifact provenance** khỏi **Play Console state** và **device install state**. Một tệp tồn tại trong output directory **không** chứng minh đã được Google Play hoặc MDM tiếp nhận.

## 37. Play Console: từ upload đến người dùng cài là nhiều giai đoạn

Tùy quyền tài khoản và chính sách kênh:
1. Tạo app/release track phù hợp (internal/closed/open/production theo tính năng Play Console hiện hành).
2. Đăng ký/cấu hình Play App Signing, xác minh upload certificate và app-signing certificate.
3. Upload AAB có đúng package ID/versionCode; để Play validate format/signing/target API/native compatibility.
4. Kiểm warnings, unsupported devices, requested permissions, app content/Privacy/Safety forms theo policy.
5. Phát hành thử trong **internal testing/closed testing** và cài từ Play để kiểm đúng **APK delivery và signer**.
6. Đo crash/ANR, network, download/install size, deep links, login và offline upgrade.
7. Approve production/staged rollout theo quy trình, quan sát telemetry và có rollback/hotfix plan.

**Pause rollout không tự downgrade APK đã cài**, và một AAB được Play Console chấp nhận không chứng minh mọi thiết bị đã nhận. Khi thay native libraries hoặc dynamic features, phải QA trực tiếp trên Play-delivered install chứ không chỉ bundletool debug-signed lab.

## 38. Enterprise/MDM: bản phát hành không dùng Play phải được thiết kế riêng

Khi MDM phân phối APK, cần biết **có hay không Android Enterprise/Managed Google Play** trong môi trường khách hàng. Nếu Managed Google Play được sử dụng, cơ chế phân phối có thể quay về Play, phù hợp AAB; nếu MDM cài trực tiếp, thường cần APK.

Checklist thương lượng kênh:
- Chấp nhận `.aab`/`.apk`/multiple APKs hay link package nào?
- Ai là người ký APK mà OS thực sự cài? Có re-signing bởi distributor không?
- Có hỗ trợ Play Dynamic Features/Asset Delivery hoặc bản thay thế?
- Yêu cầu thiết bị offline không có Play Store/Google services?
- ABI/Android min/target support của fleet và 16KB page size?
- Có app cùng ID từ Play đã cài không? Cert có tương thích không?
- VersionCode policy trên một hoặc nhiều kênh có xung đột?
- Installer permissions/device owner restrictions, required managed configurations?
- Báo lỗi/telemetry/update timing/rollbacks thế nào?
- Dữ liệu local, account/logout, backup/attachments và wipe policy có được giữ?

**Không tự coi MDM “nhận APK” nghĩa mọi ứng dụng Android cài được**. Device-owner/managed profiles, keystore, ABI, storage và OS restrictions vẫn áp dụng.

## 39. Các số đo cần dùng khi so AAB và APK

| Metric | Định nghĩa cần ghi | Nhầm lẫn cần tránh |
|---|---|---|
| **AAB upload size** | Byte của `.aab` upload | Không phải byte mỗi người dùng tải |
| **Universal APK bytes** | Byte của một `.apk` cài rộng | Không phải “tổng dung lượng AAB” |
| **Optimized delivered bytes** | Tổng byte APKs/configs mà device nhận | Có thể nhiều files; gồm base+split |
| **Installed footprint** | Disk sử dụng sau cài (extract/code/data) | Không bằng compressed download bytes |
| **Update download bytes** | Bytes tải khi nâng bản cụ thể | Không giả bằng full-install size; patch/delta delivery tùy kênh |
| **Startup time/crash** | App launch/runtime metrics trên device | Build PASS không chứng minh |
| **Feature availability** | Install-time/on-demand assets/modules hoạt động | Universal không bảo đảm fused |
| **Upgrade integrity** | Preserved drafts/outbox/owner/revisions | Install success không đủ |
| **Signature continuity** | Đúng app signer/lineage/versionCode | Upload key không bằng delivered key |
| **Channel acceptance** | Play/MDM/store status rõ | Artifact local không bằng published |

**Đo download bytes theo cùng loại lượt cài** (fresh install với fresh install, update với update), cùng device/network/config và cùng variant. Không suy “AAB upload 72 MiB, vậy user tải 72 MiB”.

## 40. Đánh giá bằng hard gates trước khi tối ưu kích thước

Một release gate thiết thực gồm:

~~~mermaid
flowchart TD
    A["Signed artifact từ approved build"] --> B{"App ID/versionCode/format đúng?"}
    B -->|"Không"| X["BLOCK"]
    B -->|"Có"| C{"Signing/provenance đúng kênh?"}
    C -->|"Không"| X
    C -->|"Có"| D{"ABI/API/feature/delivery test đủ?"}
    D -->|"Thiếu"| H["INSUFFICIENT_EVIDENCE"]
    D -->|"Có"| E{"In-place upgrade + offline data PASS?"}
    E -->|"Fail"| X
    E -->|"Có"| F{"Auth, permissions, A11Y, crash gates PASS?"}
    F -->|"Fail"| X
    F -->|"Thiếu"| H
    F -->|"Có"| G["Release-track review / limited rollout"]
    G --> I["Monitor real devices and store status"]
~~~

Không nên tính điểm trung bình giữa “download nhỏ hơn 40%” và “mất 2 draft”. **Data loss, cross-account leak và signature update incompatibility là blockers**, không phải một trade-off có thể bù bằng file size nhỏ hơn.

Một release cũng cần tách:
- **NOT_RUN**: test chưa chạy.
- **INSUFFICIENT_EVIDENCE**: test/measurement chưa đủ coverage.
- **BLOCKED**: yêu cầu bắt buộc fail.
- **ELIGIBLE_FOR_TEST_TRACK**: gates lab đã có evidence, có thể đề xuất internal track.
- **UPLOADED/UNDER_REVIEW/ROLLED_OUT**: trạng thái chỉ xác nhận từ provider và telemetry, không tự suy.

## 41. Ma trận 80 ca kiểm thử đóng gói và phân phối Android

Các mã **PK-01 đến PK-80** là **kế hoạch QA**, mặc định `NOT RUN` cho tới khi có build/device/run ID và bằng chứng. Những test liên quan Play Console, MDM và upload key cần **tài khoản, khóa và môi trường được cấp phép**; không đưa production keystore ra public lab.

| ID | Điều kiện/kiểm chứng | Oracle mong đợi |
|---|---|---|
| PK-01 | Play new release chọn `.aab` | Đúng upload artifact và policy |
| PK-02 | MDM chỉ nhận `.apk` nhưng gửi AAB | Reject format, không gọi app crash |
| PK-03 | `adb install` nguyên `.apks` | Reject; dùng bundletool |
| PK-04 | Build `assembleDebug` rồi gửi Play release | Block: variant/signing không hợp |
| PK-05 | Build `bundleRelease` nhưng đường dẫn nhặt APK cũ | Artifact provenance mismatch |
| PK-06 | AAB có base module đúng package ID | Dump manifest match expected |
| PK-07 | AAB ký upload `K_UP` hợp lệ | Upload certificate verified |
| PK-08 | APK Play delivered ký `K_APP` | Fingerprint app signer đúng |
| PK-09 | So `K_UP` với `K_APP` thấy khác | Không tự coi error |
| PK-10 | MDM APK ký `K_UP` để update Play app ký `K_APP` | Signature update reject |
| PK-11 | MDM APK ký `K_APP` và versionCode tăng | Eligible in-place update |
| PK-12 | MDM ký cert khác lineage | Update blocked |
| PK-13 | App cũ dùng Google-generated K_APP không có private | Không tự giả MDM seamless update |
| PK-14 | App ID thêm `.enterprise` | App mới/sandbox riêng, không update |
| PK-15 | versionCode mới thấp hơn installed | Downgrade blocked |
| PK-16 | versionName đổi nhưng versionCode giữ cũ | Không xem là bản cập nhật tăng code |
| PK-17 | Play upload versionCode vượt 2.1B | Block theo Play limit |
| PK-18 | Một `applicationId` phát hành hai kênh | Global versionCode plan |
| PK-19 | Play/MDM có same versionCode nhưng payload khác | Không giả future upgrade |
| PK-20 | Key rotation không có lineage/OS support tests | Hold |
| PK-21 | AAB chứa ABI arm64 library | Correct arm64 split delivered |
| PK-22 | Device armeabi-v7a không có supported native lib | No matching ABI/feature fail |
| PK-23 | Density xxxhdpi | Correct density resources |
| PK-24 | Language vi | Correct split, string resources load |
| PK-25 | Language en | Correct split, fallback |
| PK-26 | User đổi locale sau Play install | Additional language resource flow |
| PK-27 | App language picker khác system locale | Không missing translations |
| PK-28 | Universal APK 66MiB | QA size budget dùng đúng unit |
| PK-29 | Play device A 39MiB | Base+ABI+locale+density đúng |
| PK-30 | Play device B 35MiB | Base+ABI+locale+density đúng |
| PK-31 | So AAB upload 72MiB với optimized download | Không coi cùng metric |
| PK-32 | MDM universal quá lớn cho low-storage | Disk/install tests |
| PK-33 | Config splits cài thiếu base | Reject |
| PK-34 | Config splits từ build/version khác | Reject/integrity error |
| PK-35 | `bundletool install-apks` trên thiết bị QA | Correct set installed |
| PK-36 | `adb install-multiple` với missing split | Fails/does not work, fix set |
| PK-37 | `--mode=universal` với unfused feature | Test feature missing/fallback |
| PK-38 | Feature on-demand chưa tải nhưng UI mở ngay | Loading/error, no crash |
| PK-39 | MDM không hỗ trợ Play Feature Delivery | Alternative/fused behavior documented |
| PK-40 | Play Asset Delivery assets chưa sẵn offline | Recovery/fallback |
| PK-41 | AAB build output signed nhưng package ID sai | Block promotion |
| PK-42 | `apksigner verify` APK bị sửa sau ký | Fail |
| PK-43 | `zipalign` chạy sau `apksigner` làm đổi APK | Signature invalid, correct order |
| PK-44 | APK release chưa ký | Installer reject |
| PK-45 | APK chứa `android:debuggable=true` | Release BLOCK |
| PK-46 | Release R8 strip class dùng reflection | Release regression test fail |
| PK-47 | SHA-256 artifact bị thay sau approval | Block promotion |
| PK-48 | CI copy keystore vào artifact/cache | Secret leak BLOCK |
| PK-49 | Fork PR được cấp K_APP | Security BLOCK |
| PK-50 | Keystore alias/password sai trong protected CI | Controlled signing FAIL |
| PK-51 | K_UPLOAD mất/compromised | Upload key reset runbook |
| PK-52 | K_APP compromised | Incident, no automatic harmless reset |
| PK-53 | Public signing certificate dùng đăng ký OAuth/Maps | Đúng fingerprint của installed APK |
| PK-54 | Maps hoạt động debug nhưng Play APK báo denied | Check Play app cert + package |
| PK-55 | Device API dưới `minSdk` | Incompatible |
| PK-56 | Device Android14 arm64 | Install/run compatibility |
| PK-57 | Device Android13 armeabi | Install/run compatibility |
| PK-58 | 16-KB page-size device với prebuilt `.so` | ELF + ZIP + runtime checks |
| PK-59 | NDK lib chỉ 4-KB aligned | Compatibility BLOCK khi áp dụng |
| PK-60 | `zipalign -c` pass nhưng ELF sai | Không kết luận 16-KB support |
| PK-61 | Fresh Play install user A | App starts, rights/login correct |
| PK-62 | Play update từ code380100 lên380105 | Same package/cert, draft survives |
| PK-63 | MDM in-place update same cert | 150/150 drafts survive |
| PK-64 | Uninstall rồi cài mới trong upgrade test | Test INVALID cho data preservation |
| PK-65 | Process death sau upgrade | DB/outbox intact |
| PK-66 | Offline draft PENDING trong update | Không tự ACK |
| PK-67 | 2 HTTP attempts cùng opId sau lost ACK | Exactly 1 server effect |
| PK-68 | OpId/body conflict | Reject, không duplicate |
| PK-69 | A logout→B login | Cache/outbox scoped |
| PK-70 | User B mở ticket A | Server 403 |
| PK-71 | WorkManager sync sau app update | Không double worker/command |
| PK-72 | Backend API contract old/new clients | Supported compatibility |
| PK-73 | Alternative store format chưa được xác nhận | HOLD, provider documentation |
| PK-74 | Alternative store tự re-sign APK | Verify update/identity rules |
| PK-75 | MDM managed config/installer policy | Correct enrollment/permissions |
| PK-76 | Play track upload accepted nhưng chưa rollout | Không báo published |
| PK-77 | Play rollout bị pause sau user đã update | Không hứa tự downgrade |
| PK-78 | Artifact digest không khớp approval | Reject |
| PK-79 | Không có đủ device/ABI tests | `INSUFFICIENT_EVIDENCE` |
| PK-80 | 80 ca chưa chạy mà báo PASS | Quality reporting FAIL |

### Cách dùng ma trận

- **Hard blockers:** PK-10–20, PK-41–54, PK-58–70, PK-78; với mỗi kênh chỉ giữ các ca thực sự áp dụng và nêu lý do `N/A`.
- **Device delivery:** PK-21–40, PK-55–60, PK-72–75.
- **Operational readiness:** PK-01–09, PK-71–80.
- Ghi `platform=Android`, `build SHA`, `release variant`, `channel`, `device/API/ABI/locale/density`, `oldVersionCode`, `installed cert`, `expected`, `actual` và `testRunId`.
- **Không đếm `N/A` là PASS**. `NOT RUN` hay thiếu signer/target policy evidence → `INSUFFICIENT_EVIDENCE`, không tự cấp phép phát hành.

## 42. Tình huống thực hành RC-05: cùng Android app, Play AAB và MDM APK

### 42.1. Phạm vi dữ liệu và giả định

Đây là **fixture giả định tự chứa** của ứng dụng **Phiếu hiện trường**, đánh giá ngày **15/12/2026 (UTC+7)**. Không có artifact được build, Play Console được truy cập hay thiết bị thật được cài trong lượt soạn bài.

**Source:** commit rút gọn giả định `4f2ac19`; Gradle/AGP/JDK/Android SDK/NDK đã được CI pin và kiểm theo release policy nội bộ (không giả định version thực từ repo). Không có code changes giữa artifacts tốt và xấu trong fixture; **chỉ thay output format/signing/version/channel** như bảng.

**Identity phát hành:**
- Package `com.example.field`.
- Bản cũ **đang cài**: `versionCode=380100`, `versionName=3.8.0`, cert **`K_APP`**.
- RC mới: `versionCode=380105`, `versionName=3.8.1`, `minSdk=26`, `targetSdk=35`.
- Developer **có và giữ an toàn private `K_APP`**; đã chọn **developer-supplied app-signing key** khi enroll Play App Signing và Play ký APK bằng chính key đó.
- Developer giữ **upload key khác** là `K_UP`, Play kiểm AAB upload với public certificate `K_UP`.
- `K_APP` và `K_UP` là **hai danh tính chứng chỉ khác nhau**; các tên này là nhãn fixture, **không phải actual SHA-256 fingerprints**.
- `K_ENT` là key riêng cho một app doanh nghiệp **khác package ID**.
- Không có key rotation/lineage mới trong fixture; mọi cert match được hiểu là identity bằng nhau theo test environment.

**Bản nháp và server:**
- User A sở hữu phiếu #42 revision **7**, user B sở hữu #77 revision **4**.
- Database trên mỗi **bản sao fixture** có **150 drafts/outbox records của user A**, tất cả `PENDING`; một trong số đó là `op-42-A1`.
- Play upgrade test và MDM upgrade test dùng **hai bản sao seed độc lập**, không được cộng thành 300 người dùng/300 bản nháp độc lập.
- Chỉ luồng **Play upgrade test** thực hiện sync `op-42-A1` trong timeline. MDM test chỉ kiểm in-place update và 150/150 drafts, **không gửi HTTP**.
- Backend bảo vệ owner/account, idempotency `(account,opId,bodyHash)`, expectedRevision và receipt; một retry đúng opId/bodyHash không commit hai lần. Không có hidden requests/mutations.
- Sau khi B login, không dùng outbox/cache A như dữ liệu của B; A pending drafts vẫn được bảo vệ theo account scope, không tự xóa.
- `PENDING` nghĩa **đã lưu ở thiết bị, chưa được server ACK**.

### 42.2. Bốn artifacts/case phân phối

| Case | Format/target | Package/code | Signing role | Outcome kỳ vọng |
|---|---|---|---|---|
| **P1** | AAB **72 MiB** → Play internal test track | `com.example.field` / `380105` | AAB ký `K_UP`; Play delivered APKs ký **`K_APP`** | **Hợp lệ theo fixture**, chờ test track/release approval |
| **M1** | Universal APK **66 MiB** → MDM direct install | Same ID / `380105` | APK ký **`K_APP`** | **Update được** app cũ `K_APP` code380100 |
| **M_BAD** | Universal APK 66 MiB → MDM | Same ID / `380105` | APK ký sai **`K_UP`** | **Reject UPDATE_INCOMPATIBLE**, không xóa dữ liệu |
| **E1** | Enterprise APK separate app | `com.example.field.enterprise` / `380105` | APK ký `K_ENT` | **App mới**, không phải update app `com.example.field` |
| **D_BAD** | APK cùng ID, signed correct `K_APP` | Same ID / **`380099`** | APK ký `K_APP` | **Reject VERSION_DOWNGRADE** từ380100 |
| **X0** | Alternative store, format contract chưa biết | Chưa chọn | Chưa chọn | **HOLD**: không tự khẳng định hỗ trợ AAB |

**Các artifacts là outcomes mô phỏng theo rule**, không phải tệp do Gradle tạo thật. Trong fixture:
- P1 AAB 72MiB là **byte tổng hợp của artifact upload**, **không** phải số byte thiết bị tải.
- M1 66MiB là **một APK universal có đủ code/asset cần thiết**; fixture không dùng dynamic feature on-demand hay asset pack riêng.
- Kích thước P1 optimized splits tại từng device được cho ở bảng 42.3.
- M_BAD và D_BAD chạy trên bản sao test riêng; **không** làm thay đổi Play/MDM valid upgrades hay server revisions.
- E1 không có dữ liệu A trong sandbox khác. Điều đó **không đồng nghĩa MDM làm mất 150 drafts**: E1 là **app khác**, không tham gia bài kiểm *in-place update* của same ID.

### 42.3. Device specs và kích thước (MiB)

Các thành phần được cho ở đây là **download compressed sizes giả định**, đã bao gồm logic tổng như bảng; không phải `get-size` output thực tế của Play, và **không bao gồm delta/patch updates**.

| Thành phần | **D-A** (Android14/API34, arm64, vi, xxxhdpi) | **D-B** (Android13/API33, armeabi-v7a, en, xxhdpi) |
|---|---:|---:|
| Base APK | **23 MiB** | **23 MiB** |
| ABI configuration | **10 MiB** | **8 MiB** |
| Language configuration | **2 MiB** | **1 MiB** |
| Density configuration | **4 MiB** | **3 MiB** |
| **Tổng delivered optimized APKs** | **39 MiB** | **35 MiB** |
| Universal APK M1 | **66 MiB** | **66 MiB** |
| AAB upload (không giao trực tiếp) | **72 MiB** | **72 MiB** |

**Tất cả kích thước là MiB (2²⁰ bytes), không phải MB (10⁶ bytes).** Trong bảng mô phỏng, phần overhead/delta ngoài bốn thành phần là 0 theo giả định. Người học chỉ cộng các con số cho đúng từng thiết bị, không lấy 72−39 làm savings *so với APK*.

**Hai cohort giả định chỉ để tính lưu lượng full fresh install:**
- 120 lượt cài mới trên D-A.
- 80 lượt cài mới trên D-B.
- Tổng **200 lượt cài**; không phải 200 users production hay 200 bản cập nhật.
- So phương án **phân phối universal APK 66MiB cho tất cả** với **Play optimized delivery 39/35MiB** theo đúng device mix.
- Các lượt cài này **độc lập hoàn toàn với hai bài kiểm 150 offline drafts**.

### 42.4. Hard gates cố định của fixture

| Gate | Điều kiện PASS | Mặc định khi thiếu evidence |
|---|---|---|
| `FORMAT` | Play P1 dùng signed AAB, MDM M1 dùng signed APK | HOLD |
| `CERT` | Play AAB upload `K_UP`; APK installed `K_APP`; MDM in-place APK `K_APP` | BLOCK khi sai signer |
| `IDENTITY` | Same app `com.example.field`, new code380105 >380100 | BLOCK khi mismatch/downgrade |
| `DELIVERY` | Device A 39MiB, B 35MiB, đúng base/configs | HOLD nếu chưa test |
| `COMPAT` | API33/34 & 16KB/API35 lab profile có app/runtime support | HOLD hoặc BLOCK theo failure |
| `DRAFT` | **150/150** pending drafts survive trên từng upgrade seed Play/MDM | BLOCK nếu mất dù 1 |
| `AUTH` | B mở #42 phải 403, không lộ cache A | BLOCK nếu fail |
| `SYNC` | `op-42-A1` 2 attempts → **1 effect**; remaining 149 PENDING | BLOCK nếu duplicate |
| `PROVENANCE` | Artifact source/variant/signing role/digest/approval đúng | HOLD nếu thiếu |
| `RELEASE` | QA/signing/track status rõ, **không** ghi production published | HOLD nếu chỉ local success |

Các gates này là **giả định nội bộ cho bài tập**. Với build thật phải có raw evidence: bundle analyzer output, APK fingerprint, Play/MDM test install, DB snapshot, receipts, ABI/page-size test và CI artifact SHA; không lấy bảng mô phỏng làm “QA đã chạy”.

### 42.5. Tính năng/OS trong fixture

- App không có on-demand dynamic feature hoặc Play Asset Delivery riêng, nên việc so kích thước universal vs optimized ở bảng 42.3 **không bị confound do tải asset sau**.
- Native photo SDK đã được **giả định** xây tương thích 16-KB page size; có một thiết bị/AVD D-C API35 16KB page test riêng với `PAGE_SIZE=16384`, ELF/ZIP alignment và startup PASS **trong kịch bản**. D-C **không nằm trong cohort 200 installs** hoặc công thức savings.
- Test UI offline và WorkManager replay **theo domain logic**, không có thời gian thực người dùng.
- P1 chỉ đến **Play internal test acceptance** giả định, M1 chỉ đến **MDM staging install/update**. **Không có Google Play production rollout hoặc MDM mass push**.
- X0 chưa có acceptance contract, vì vậy **không tự chọn** format/signature cho alternative store.

### 42.6. Công thức để tự giải

\[
\text{Saving per device} = \text{Universal MiB} - \text{Optimized MiB}.
\]

\[
\text{Saving percent} = 100\times
\frac{\text{Universal}-\text{Optimized}}{\text{Universal}}.
\]

\[
\text{Total universal} =
n_A \times 66 + n_B \times 66.
\]

\[
\text{Total optimized} =
n_A \times 39 + n_B \times 35.
\]

\[
\text{Saved GiB} = 
\frac{\text{Total universal}-\text{Total optimized}}{1024}.
\]

**Không** nhân AAB upload size 72MiB với 200 rồi coi là byte người dùng tải. **Không** so fresh install với incremental update delta; fixture chỉ cung cấp thông tin để tính full fresh installs.

## 43. Timeline T0–T23: phát hành thử đúng kênh và giữ dữ liệu

Tất cả mốc xảy ra **15/12/2026, UTC+7**, theo **fixture giả định** ở mục 42. Đây không phải lịch build/release thật; không có hidden requests, hidden store actions hoặc thêm accounts ngoài A/B.

| Mốc | Giờ | Sự kiện và expected effect |
|---|---|---|
| T0 | 08:00 | Release owner ký package `com.example.field`, old code380100 cert `K_APP`, new code380105 name3.8.1; xác nhận hai kênh Play AAB và MDM APK. |
| T1 | 08:05 | Developer xác nhận đã enroll Play với **developer-supplied `K_APP`** và tách upload `K_UP`; các private keys chỉ ở protected build/signing. |
| T2 | 08:10 | From source `4f2ac19`: P1 AAB72MiB ký `K_UP`, M1 universal APK66MiB ký `K_APP`; provenance/checksum được xem là PASS **theo fixture**, không có real hashes. |
| T3 | 08:15 | Play internal test channel giả định **accept P1**; đây là upload acceptance, chưa production rollout. |
| T4 | 08:18 | Play xác minh `K_UP`, tạo device-targeted APK sets và ký **`K_APP`**; không chuyển AAB 72MiB thẳng cho thiết bị. |
| T5 | 08:22 | D-A Android14 arm64 vi xxxhdpi: base23+ABI10+lang2+density4 = **39 MiB** delivered. |
| T6 | 08:25 | D-B Android13 armeabi-v7a en xxhdpi: base23+ABI8+lang1+density3 = **35 MiB** delivered. |
| T7 | 08:30 | D-C Android15/API35 16KB page (`PAGE_SIZE=16384`), ELF/ZIP/startup checks **PASS theo fixture**; không tính D-C vào 200 installs. |
| T8 | 08:35 | MDM staging nhận M1 **APK66MiB ký `K_APP`** để update bản cũ cùng ID/code380100. |
| T9 | 08:40 | M_BAD ký `K_UP` thử update same ID/code380105 từ cert `K_APP`; installer **reject signature mismatch**, không uninstall. |
| T10 | 08:45 | D_BAD ký đúng `K_APP` nhưng code380099 so installed380100; installer **reject downgrade**. |
| T11 | 08:50 | E1 `com.example.field.enterprise` ký `K_ENT`: fresh install như **app mới**, sandbox riêng; không nhận dữ liệu app ID cũ. |
| T12 | 08:55 | X0 alternative store chưa xác nhận AAB/APK support và signer; release owner giữ **HOLD**, không upload đoán. |
| T13 | 09:00 | Tạo **hai bản sao fixture độc lập** Play/MDM, mỗi bản 150 drafts A/PENDING, phiếu #42 rev7, B phiếu #77 rev4. |
| T14 | 09:05 | Trên Play clone, cài P1 update code380100→380105 cert `K_APP`, giữ **150/150 drafts**, chưa thực hiện sync; outbox vẫn PENDING. |
| T15 | 09:10 | Trên MDM clone khác, cài M1 update same ID/cert/code, giữ **150/150 drafts**, không gửi bất kỳ HTTP trong nhánh MDM. |
| T16 | 09:15 | Trên Play clone, A offline mở lại phiếu #42, thấy `op-42-A1` vẫn PENDING; UI hiển thị “Đã lưu trên thiết bị, chưa đồng bộ”. |
| T17 | 09:20:00 | Network/server sync được phép: Play clone gửi HTTP mutating **attempt 1** cho `op-42-A1` expectedRev7; server authz/idempotency hợp lệ, **commit #42 rev8**, **ACK response bị mất**. |
| T18 | 09:20:02 | Client retry **cùng account/opId/bodyHash**, backend trả receipt rev8 từ ledger, **không tạo rev9**. Outbox Play clone còn **149 PENDING + 1 ACKED**. |
| T19 | 09:25 | A logout, B login trên Play clone; B GET ticket #42 bị **403**, không thấy cache A; ticket #77 của B giữ rev4. MDM clone chưa sync. |
| T20 | 09:30 | Tính hypothetical 120 D-A +80 D-B installs: universal `13.200 MiB`, optimized `7.480 MiB`, savings `5.720 MiB`. |
| T21 | 09:35 | QA chấm gates: P1/M1 đúng format/cert/identity, device/splits/native/upgrade/auth/sync theo fixture; M_BAD/D_BAD **BLOCK**, X0 **HOLD**, E1 separate app. |
| T22 | 09:40 | Release review: P1 chỉ **Play internal test acceptance**, M1 chỉ **MDM staging acceptance**, test rollout/production vẫn **NOT DONE**. |
| T23 | 09:45 | Kết thúc: Play clone #42 **rev8**, #77 **rev4**, 1 mutating logical op/2 HTTP attempts/1 server effect; MDM clone 150 drafts PENDING, **không có server effect**. |

### Phân biệt counts

- **200** là tổng các **lượt cài mới mô phỏng dùng cho phép tính kích thước**, không phải users thực hoặc số records trong DB.
- **150 + 150** là hai seed datasets **độc lập** dùng để kiểm đường update Play/MDM. Chúng không đại diện “300 drafts của một người”.
- **Play upgrade clone:** 150 record tồn tại sau update; tại T18, đúng **1 `ACKED` +149 `PENDING`**.
- **MDM upgrade clone:** 150 record tồn tại sau update, **cả 150 vẫn PENDING** vì không có HTTP send.
- **`op-42-A1`:** 1 logical operation, 2 HTTP mutating attempts, **1 server effect** (#42 revision7→8). T19 có **một HTTP GET bị 403**, không tính là mutating attempt.
- **E1:** app ID khác nên không “mất 150 drafts” do in-place migration; nó có **sandbox riêng**.
- **M_BAD/D_BAD:** cài bị từ chối, không có downgrade, uninstall hoặc server write.
- **P1/M1 accepted** trong fixture không có nghĩa đã phát hành production.

## 44. Bài thực hành 40 câu: format, signing, download và update

Chỉ sử dụng dữ kiện mục **42–43** cho các phép tính/số liệu. Khi cần kiến thức kỹ thuật, dùng mục 1–41. **Không thêm artifact, user, device, HTTP attempt hoặc store status** không được nêu trong fixture.

### A. Khái niệm định dạng và kênh (câu 1–10)

1. AAB, APK và `.apks` khác nhau thế nào về vai trò và khả năng cài trực tiếp?
2. Vì sao không thể gửi nguyên P1 `.aab` cho Android Package Manager/MDM APK-only?
3. Play phân phối một APK universal duy nhất cho mọi thiết bị hay một tập APK phù hợp, và lợi ích chính là gì?
4. `base APK`, `configuration APK` và dynamic feature khác nhau ở đâu? Universal APK có luôn chứa mọi dynamic feature không?
5. Khi app có language picker trong app khác system locale, language splits gây rủi ro gì?
6. Khi chọn kênh thay thế X0 chưa có format contract, status đúng là gì và vì sao?
7. Một tệp AAB được build và ký thành công đã chứng minh Play production publish chưa?
8. Vì sao một APK chạy trên D-A không đủ kết luận tương thích D-B hay D-C?
9. Nêu thứ tự thủ công của `zipalign` và `apksigner` khi ký APK, và công cụ nào thường ký AAB upload.
10. Giải thích vì sao cài `universal.apk` từ bundletool local có thể thiếu on-demand feature; fixture có on-demand features không?

### B. Package identity, version và key (câu 11–20)

11. Bản cũ có package ID, versionCode và signer nào? Bản mới tương ứng là gì?
12. `K_UP` và `K_APP` dùng ở những bước nào trong P1? Play-delivered APK ký khóa nào?
13. Vì sao M1 update được app cũ? Ba điều kiện trọng yếu phải giữ là gì?
14. Vì sao M_BAD fail dù package ID và versionCode đúng?
15. Vì sao D_BAD fail dù ký đúng `K_APP`?
16. E1 có thể lấy trực tiếp 150 drafts của `com.example.field` như một in-place update không? Vì sao?
17. Nếu Play enrollment dùng Google-generated K_APP mà developer không giữ private key, rủi ro gì khi muốn ký MDM APK cùng package?
18. Sau khi một số máy đã có M1 code380105, có thể gọi Play candidate P1 code380105 là bản **update cao hơn** trên chính máy đó không?
19. Vì sao SHA của AAB và APK Play khác nhau là bình thường? Certificate fingerprint nào thường cần đăng ký với OAuth/Maps của bản Play?
20. Nếu phải đổi signing key, tại sao không được đơn giản tạo keystore mới rồi ký bản update cùng ID?

### C. Tính toán kích thước, cohort và policy (câu 21–30)

21. Tính tổng optimized delivered bytes cho D-A từ bốn phần.
22. Tính tổng optimized delivered bytes cho D-B từ bốn phần.
23. Trên D-A, universal APK66MiB lớn hơn optimized bao nhiêu MiB và bao nhiêu % theo baseline universal?
24. Trên D-B, tương tự MiB và %.
25. 120 D-A và 80 D-B: tổng hypothetical bytes nếu tất cả nhận universal APK là bao nhiêu MiB?
26. Tổng hypothetical bytes nếu nhận optimized Play APK sets là bao nhiêu MiB?
27. Cohort tiết kiệm bao nhiêu MiB và GiB (1GiB=1024MiB)? Trung bình tiết kiệm bao nhiêu MiB/lượt cài?
28. Tỷ lệ tổng bytes giảm theo baseline universal là bao nhiêu phần trăm?
29. Có thể lấy 72MiB AAB upload làm “download của mọi user” hoặc dùng kết quả này dự báo patch update download không? Giải thích.
30. D-C API35 page size 16KB có nằm trong 200 installs không? `zipalign -c` PASS có chứng minh ELF alignment và runtime đủ chưa?

### D. Data/update/rollout và test plan (câu 31–40)

31. Trên Play clone và MDM clone, bao nhiêu drafts còn lại sau in-place update T14/T15? Có được cộng hai seed thành 300 người dùng không?
32. T16 Play clone offline nhìn `op-42-A1` PENDING: UI đúng phải thông báo gì? Có server commit chưa?
33. T17 HTTP attempt 1 server đã commit revision nào? Vì sao client chưa được ghi ACKED ngay khi response mất?
34. T18 retry tạo thêm effect không? Có bao nhiêu HTTP mutating attempts, logical operations, server effects cho `op-42-A1`?
35. Sau T18, Play clone còn bao nhiêu PENDING/ACKED, ticket #42 rev cuối bao nhiêu? MDM clone thế nào?
36. T19 B yêu cầu #42: outcome và nguyên nhân? Có làm ticket #77 của B thay revision không?
37. Chọn ít nhất **16 ca PK-xx** cần test thật để bao phủ format, signer, version, splits, 16KB, offline, auth, channel acceptance và security.
38. Viết ngắn release gating policy để không nhầm `artifact built` với `uploaded`, `installed` hoặc `published`.
39. Nếu M1 đang được quản lý bởi MDM mà team muốn phát hành cho cùng thiết bị qua Play, cần chú ý những gì về signing/versionCode/installer/asset delivery?
40. Kết luận tại T23: P1/M1/M_BAD/D_BAD/E1/X0 ở trạng thái nào, có production rollout chưa và thiếu bằng chứng gì để phát hành thật?

### Bài nộp

- Sơ đồ đường **AAB upload key → Play app-signing key → APK cài**, đối chiếu với APK MDM ký trực tiếp.
- Bảng từng case P1/M1/M_BAD/E1/D_BAD/X0: format, package, code, signer, có cập nhật app cũ không, outcome.
- Bảng cộng 23+ABI+language+density trên D-A/D-B, tính tổng cohort và tiết kiệm **MiB/GiB**.
- Bảng T0–T23 với trạng thái 150 drafts của **hai seed độc lập**, HTTP attempts và revision của ticket #42.
- Tối thiểu 16 ca PK-xx có `expected/actual/testRunId`, **`NOT RUN` nếu không chạy thực tế**.
- Release memo phân biệt internal test/MDM staging và production store publish.

## 45. Đáp án tự đối chiếu: quyết định theo kênh, không chỉ file size

<details>
<summary>Mở lời giải sau khi tự tính dung lượng, chữ ký và dữ liệu update</summary>

### 45.1. Format/delivery/feature (câu 1–10)

**1.** AAB là **publishing artifact** gồm modules/resources; APK là **installable package**; `.apks` là APK Set archive của bundletool (không cài nguyên archive), chứa APKs/base/configs cần chọn. Split APKs phải cài theo bộ phù hợp; không đổi extension để chuyển format.

**2.** Android Package Manager/MDM APK-only hiểu APK, không parse AAB thành installable app. P1 phải được Play/bundletool phân giải và ký APK đúng rồi mới cài; MDM trực tiếp dùng M1 APK nếu signing/identity phù hợp.

**3.** Google Play sinh **targeted APK set**, có thể nhiều splits, giúp thiết bị không tải ABI/density/language thừa. Trong fixture D-A nhận 39MiB, D-B 35MiB, khác universal66MiB.

**4.** Base APK chứa code/resources nền tảng; configuration APK theo ABI/density/language; dynamic feature có delivery conditions. Universal APK chỉ gồm feature modules có `dist:fusing` phù hợp; **không** tự bảo đảm mọi on-demand module. Fixture **không có** on-demand/asset packs riêng.

**5.** User đổi ngôn ngữ trong app trong khi Play chưa cấp language resources có thể gây missing translations/resources. Cần cấu hình `bundle.language.enableSplit=false` hoặc on-demand language delivery phù hợp và test cả offline/locale.

**6.** X0 là **HOLD** vì chưa biết provider nhận AAB/APK, signing và delivery rules; không tự upload đoán hoặc tự hứa seamless updates.

**7.** Không. AAB built/signed chỉ là artifact; phải qua Play acceptance/track approval, device install, QA và production rollout riêng. P1 chỉ **internal test acceptance giả định**, không published.

**8.** D-A arm64/API34/vi/xxxhdpi khác D-B armeabi/API33/en/xxhdpi; D-C API35/16KB cần ELF/ZIP/native verification. Một APK chạy trên D-A không chứng minh tương thích các device classes khác.

**9.** Với custom APK pipeline dùng `zipalign` **trước** `apksigner`, rồi verify. AAB signed upload thường qua Gradle/Android Studio hoặc `jarsigner`; `apksigner` dùng APK, không dùng AAB.

**10.** Universal APK chỉ fuse một số feature modules; on-demand content có thể cần delivery service. Fixture không có dynamic feature on-demand, nên size math không phụ thuộc feature downloads.

### 45.2. App ID, versionCode và signing (câu 11–20)

| Case | Package ID | Code | Ký artifact gửi đi | Ký APK cài thật | Update `com.example.field` code380100 certK_APP? |
|---|---|---:|---|---|---|
| **P1 Play** | `com.example.field` | 380105 | AAB `K_UP` | **`K_APP`** do Play | **Có**, khi Play/OS rules khác phù hợp |
| **M1 MDM** | `com.example.field` | 380105 | APK `K_APP` | **`K_APP`** | **Có** qua MDM staging |
| **M_BAD** | `com.example.field` | 380105 | APK `K_UP` | `K_UP` | **Không**, cert mismatch |
| **D_BAD** | `com.example.field` | 380099 | APK `K_APP` | `K_APP` | **Không**, downgrade |
| **E1** | `com.example.field.enterprise` | 380105 | APK `K_ENT` | `K_ENT` | **Không**, app khác |
| **X0** | Chưa xác nhận | — | Chưa chọn | Chưa biết | **HOLD** |

**11.** Bản cũ: `com.example.field`, code**380100**, cert**K_APP**, name3.8.0. RC: **same ID**, code**380105**, name3.8.1, Play-delivered APK **K_APP**; P1 upload AAB **K_UP**.

**12.** `K_UP` ký/Play xác minh **AAB upload**; Play **ký APK phát cho user bằng K_APP**. Hai chứng chỉ khác nhau là **đúng** theo thiết kế.

**13.** M1 có cùng **applicationId** `com.example.field`, **certificate K_APP** tương thích và **versionCode380105>380100**. Còn phải qua các điều kiện installer/OS/device/asset/data ngoài ba điều này.

**14.** M_BAD ký APK bằng **K_UP**; bản đang cài do Play ký `K_APP`. Upload key không phải app signer; Android reject update do signature mismatch.

**15.** D_BAD dùng **K_APP** nhưng code**380099<380100**, nên bị chặn downgrade trong đường update thông thường; không “fix” bằng ép -d/xóa app data.

**16.** E1 có `applicationId` khác, **sandbox/app khác**, không tự truy cập 150 drafts của `com.example.field`. Nó là fresh install, không phải case mất dữ liệu do in-place update. Nếu business muốn chuyển data, cần flow migration/export được phép và có auth/privacy review.

**17.** Nếu Google tạo `K_APP` và developer không giữ private key, developer **không thể tự ký APK MDM bằng K_APP**. Phải dùng managed Play channel hoặc thiết kế app khác/khả năng chuyển khóa theo support policy; không lấy upload key thay thế.

**18.** Không. Cùng code**380105** không là bản update có **versionCode cao hơn**. Cần release tiếp theo có mã tăng phù hợp global version allocation khi chuyển kênh.

**19.** AAB và APK Play có format/contents và signer khác nên hashes có thể khác bình thường. Đối với API restrictions gắn với **app được cài qua Play**, thường đăng ký certificate fingerprint **K_APP** (cùng package), không mặc định K_UP.

**20.** Android có update signing trust/lineage; đổi key tự phát phá đường cập nhật. Cần Play App Signing/key upgrade policy, Android OS/version compatibility và kiểm các kênh khác; không tự gen keystore mới và bỏ qua cert cũ.

### 45.3. Tính MiB, GiB và tỷ lệ tiết kiệm (câu 21–30)

**21. D-A:**

\[
23+10+2+4=\mathbf{39\ MiB}.
\]

**22. D-B:**

\[
23+8+1+3=\mathbf{35\ MiB}.
\]

**23. D-A universal vs optimized:**

\[
66-39=\mathbf{27\ MiB},
\quad
\frac{27}{66}\times100=\mathbf{40,91\%}.
\]

**24. D-B universal vs optimized:**

\[
66-35=\mathbf{31\ MiB},
\quad
\frac{31}{66}\times100=\mathbf{46,97\%}.
\]

**25. Tổng universal 200 lượt cài mới:**

\[
(120+80)\times66=200\times66=\mathbf{13.200\ MiB}.
\]

**26. Tổng optimized:**

\[
120\times39+80\times35
=4.680+2.800
=\mathbf{7.480\ MiB}.
\]

**27. Tổng tiết kiệm:**

\[
13.200-7.480=\mathbf{5.720\ MiB}
=\frac{5.720}{1024}
=\mathbf{5,5859375\ GiB}.
\]

Bình quân mỗi lượt cài: `5720/200 = 28,6 MiB` tiết kiệm. Bình quân optimized `7480/200 = 37,4 MiB`/lượt, universal 66MiB/lượt.

**28. Tổng tỷ lệ bytes giảm:**

\[
\frac{5.720}{13.200}\times100
=\mathbf{43,33\%}.
\]

Đó là tỷ lệ có **trọng số 120 D-A và 80 D-B**, không phải trung bình đơn giản của 40,91% và 46,97%.

| Phép tính | Kết quả |
|---|---:|
| D-A optimized | **39 MiB** |
| D-B optimized | **35 MiB** |
| D-A savings | **27 MiB / 40,91%** |
| D-B savings | **31 MiB / 46,97%** |
| Universal total | **13.200 MiB** |
| Optimized total | **7.480 MiB** |
| Saved total | **5.720 MiB = 5,5859375 GiB** |
| Saved average | **28,6 MiB/installation** |
| Saved total relative | **43,33%** |

**29.** Không lấy AAB72MiB thay delivered bytes: Play sinh APKs theo device. Cũng không suy update patch download từ fresh-install sizes, vì patch/delta delivery và cached installed state khác. Fixture chỉ cho **fresh full installs**.

**30.** D-C API35/16KB **không thuộc cohort 200**. Zip alignment là một phần; cần kiểm ELF segments và native SDK/NDK, runtime trên device PAGE_SIZE16384. Fixture D-C PASS **theo giả định**, không chứng minh production compatibility nếu chưa test thật.

### 45.4. Upgrade/offline/server và release (câu 31–40)

**31.** Play clone T14 giữ **150/150 drafts**, MDM clone T15 giữ **150/150 drafts**. Đó là **hai bản seed được reset**, không phải 300 người dùng thật; không cộng vào cohort 200 downloads.

**32.** T16 `op-42-A1` vẫn **PENDING** và chưa có server commit/receipt trong Play clone; UI ghi “Đã lưu trên thiết bị, chưa đồng bộ”, không viết `SYNCED`.

**33.** T17 attempt1: backend commit #42 rev**7→8** rồi ACK mất; client có trạng thái **unknown outcome**, phải reconcile/retry với cùng opId. Không tự nói server rollback vì timeout.

**34.** T18 retry đúng `(A,op-42-A1,bodyHash)` trả receipt cũ rev8, **không commit lại**. Tổng **1 logical operation, 2 HTTP mutating attempts, 1 server effect**.

**35.** Play clone sau T18: **149 PENDING, 1 ACKED**, server ticket #42 **rev8**, ticket #77 **rev4**. MDM clone vẫn **150 PENDING**, không gửi HTTP/không có effect.

**36.** User B không có quyền ticket #42 thuộc A, server trả **403**; cache A không được render cho B. Ticket #77 của B giữ rev4, không có mutation. T19 là một read GET bị từ chối, không cộng vào 2 mutating attempts.

**37.** Ví dụ 23 ca ưu tiên thực tế: `PK-01`, `PK-02`, `PK-07`, `PK-08`, `PK-10`, `PK-11`, `PK-14`, `PK-15`, `PK-21`, `PK-24`, `PK-27`, `PK-35`, `PK-37`, `PK-42`, `PK-48`, `PK-58`, `PK-62`, `PK-63`, `PK-67`, `PK-69`, `PK-70`, `PK-76`, `PK-79`. Đây là **23 ca đề xuất**; chưa chạy thật, status phải `NOT RUN`. Khi chấm nên kiểm cả Play-delivered APK cert và MDM staging update đúng key.

**38.** Ví dụ release policy:

> `SOURCE_VERIFIED` → `ARTIFACT_BUILT` → `SIGNATURE_VERIFIED` → `DEVICE_TESTED` → `CHANNEL_ACCEPTED` → `TRACK_TESTED` → `PRODUCTION_APPROVED` → `ROLLED_OUT`.  
> Không bỏ qua `DEVICE_TESTED/UPGRADE_DATA_TESTED`. Mỗi trạng thái có runId/artifact SHA/owner. Một file AAB trên CI không đủ để tuyên `ROLLED_OUT`.

**39.** Khi thiết bị MDM code380105 chuyển nhận Play: cần **same app-signing cert K_APP**, bảo đảm **future Play versionCode cao hơn** (trừ trường hợp không tạo update), đúng installer/device management rules, Play feature/asset availability và API compatibility. Cần test account/drafts và không tạo cùng operation hai lần. Không suy Play tự tiếp quản update ngay khi AAB cũng mang code380105.

**40.** T23:
- **P1:** AAB upload K_UP, Play internal test accepted, Play APK K_APP; **chưa production rollout**.
- **M1:** APK K_APP, MDM staging update cùng app ID/code; **chưa mass push**.
- **M_BAD:** BLOCK signature mismatch.
- **D_BAD:** BLOCK version downgrade.
- **E1:** separate package/app, không in-place update.
- **X0:** HOLD tới khi biết alternative store contract.
- Để phát hành thật cần **artifact thực**, protected signing verification, test devices/16KB, offline upgrade, Play/MDM provider states, security/privacy review và staged rollout monitoring. Fixture không chứng minh những bước đã chạy.

### 45.5. Bốn câu kết thúc tự đối chiếu

1. **AAB và APK là hai vai trò**, không chỉ hai file extensions.
2. **App signer khác upload signer** khi Play App Signing sử dụng hai keys; phải kiểm key trên thiết bị.
3. **Tối ưu download không thể bù data loss hoặc signature mismatch**.
4. **Chỉ báo release completed khi có evidence theo kênh và thiết bị**, không vì Gradle exit code 0.

</details>

## 46. Kotlin: chính sách chọn artifact theo kênh và chứng cứ ký

Một hàm **pure policy** có thể giúp CI/release dashboard tránh nhầm giữa **format**, **ký để upload** và **ký APK cài trên máy**. Đây là mã đào tạo; các field `certId`/`qaPassed` **phải đến từ trusted signing/QA tools**, không nhận nguyên JSON do app/client tự gửi.

~~~kotlin
enum class TargetChannel {
    GOOGLE_PLAY, DIRECT_MDM, UNKNOWN_PROVIDER
}

enum class PackagingFormat {
    AAB, APK, APK_SET
}

enum class PackagingDecision {
    ELIGIBLE_FOR_CHANNEL_TEST,
    BLOCK,
    INSUFFICIENT_EVIDENCE
}

data class VerifiedReleaseEvidence(
    val channel: TargetChannel,
    val format: PackagingFormat,
    val oldApplicationId: String,
    val newApplicationId: String,
    val oldVersionCode: Long,
    val newVersionCode: Long,
    val oldAppSignerCertId: String,
    val uploadArtifactSignerCertId: String?,
    val deliveredApkSignerCertId: String?,
    val expectedUploadCertId: String?,
    val verifiedArtifactDigest: Boolean?,
    val channelSupportsFormat: Boolean?,
    val upgradeDraftsTotal: Int?,
    val upgradeDraftsRetained: Int?,
    val deviceCompatibilityPassed: Boolean?
)

fun evaluatePackaging(
    e: VerifiedReleaseEvidence
): PackagingDecision {
    // Thiếu provider contract không đồng nghĩa release hợp lệ.
    if (e.channel == TargetChannel.UNKNOWN_PROVIDER ||
        e.channelSupportsFormat != true
    ) {
        return PackagingDecision.INSUFFICIENT_EVIDENCE
    }

    if (e.oldApplicationId.isBlank() ||
        e.newApplicationId.isBlank() ||
        e.oldAppSignerCertId.isBlank() ||
        e.oldApplicationId != e.newApplicationId ||
        e.newVersionCode <= e.oldVersionCode
    ) {
        return PackagingDecision.BLOCK
    }

    if (e.verifiedArtifactDigest != true ||
        e.deviceCompatibilityPassed != true ||
        e.deliveredApkSignerCertId == null ||
        e.upgradeDraftsTotal == null ||
        e.upgradeDraftsRetained == null
    ) {
        return PackagingDecision.INSUFFICIENT_EVIDENCE
    }

    // Đây là policy in-place update cho fixture không rotate key.
    if (e.deliveredApkSignerCertId != e.oldAppSignerCertId) {
        return PackagingDecision.BLOCK
    }

    if (e.upgradeDraftsTotal < 0 ||
        e.upgradeDraftsRetained < 0 ||
        e.upgradeDraftsRetained > e.upgradeDraftsTotal
    ) {
        return PackagingDecision.INSUFFICIENT_EVIDENCE
    }

    if (e.upgradeDraftsTotal != 150 ||
        e.upgradeDraftsRetained != 150
    ) {
        return PackagingDecision.BLOCK
    }

    val formatAndSignerPass = when (e.channel) {
        TargetChannel.GOOGLE_PLAY -> {
            e.format == PackagingFormat.AAB &&
            !e.expectedUploadCertId.isNullOrBlank() &&
            e.uploadArtifactSignerCertId ==
                e.expectedUploadCertId
        }
        TargetChannel.DIRECT_MDM -> {
            e.format == PackagingFormat.APK &&
            e.uploadArtifactSignerCertId ==
                e.oldAppSignerCertId
        }
        TargetChannel.UNKNOWN_PROVIDER -> false
    }

    return if (formatAndSignerPass) {
        PackagingDecision.ELIGIBLE_FOR_CHANNEL_TEST
    } else {
        PackagingDecision.BLOCK
    }
}
~~~

**Giới hạn:** Điều kiện `deliveredApkSignerCertId == oldAppSignerCertId` chỉ là cách đối chiếu **không có key rotation** của fixture. Android có signing lineage/rotation theo OS/policy; production phải dùng verifier/platform signing compatibility thay vì so hai chuỗi bất kỳ. `upgradeDraftsTotal==150` chỉ là threshold của bài tập. `ELIGIBLE_FOR_CHANNEL_TEST` **không phải** production approved hoặc artifact published.

### Vì sao đây không phải verifier bảo mật?

- `uploadArtifactSignerCertId` phải được derive từ **chữ ký file AAB/APK thật**, không từ tên key file.
- `deliveredApkSignerCertId` với Play phải đến từ Play-installed APK/test channel hoặc trusted Play signing metadata; CI không được giả Play ký bằng upload key.
- SHA-256 và provenance phải được tool thực tế kiểm; `verifiedArtifactDigest=true` không có ý nghĩa nếu user có thể tự khai.
- `deviceCompatibilityPassed` cần kết quả install/run trên đúng ABI/OS/page size.
- `upgradeDraftsRetained` phải đếm snapshot DB/attachments/outbox sau update; không lấy UI label.
- Cần checks độc lập cho backend authz, idempotency, Play Console acceptance, approvals, runtime crash và privacy.

## 47. Kotlin/JUnit: phân loại Play AAB, MDM APK và bản ký sai

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class PackagingPolicyTest {
    private fun baseline(
        channel: TargetChannel,
        format: PackagingFormat,
        artifactSigner: String,
        installedSigner: String = "K_APP",
        newCode: Long = 380105
    ) = VerifiedReleaseEvidence(
        channel = channel,
        format = format,
        oldApplicationId = "com.example.field",
        newApplicationId = "com.example.field",
        oldVersionCode = 380100,
        newVersionCode = newCode,
        oldAppSignerCertId = "K_APP",
        uploadArtifactSignerCertId = artifactSigner,
        deliveredApkSignerCertId = installedSigner,
        expectedUploadCertId = "K_UP",
        verifiedArtifactDigest = true,
        channelSupportsFormat = true,
        upgradeDraftsTotal = 150,
        upgradeDraftsRetained = 150,
        deviceCompatibilityPassed = true
    )

    @Test
    fun playBundleUsesUploadKeyAndDeliversAppSigner() {
        assertEquals(
            PackagingDecision.ELIGIBLE_FOR_CHANNEL_TEST,
            evaluatePackaging(
                baseline(
                    TargetChannel.GOOGLE_PLAY,
                    PackagingFormat.AAB,
                    artifactSigner = "K_UP"
                )
            )
        )
    }

    @Test
    fun directMdmApkMustUseInstalledAppSigner() {
        assertEquals(
            PackagingDecision.ELIGIBLE_FOR_CHANNEL_TEST,
            evaluatePackaging(
                baseline(
                    TargetChannel.DIRECT_MDM,
                    PackagingFormat.APK,
                    artifactSigner = "K_APP"
                )
            )
        )
    }

    @Test
    fun uploadKeySignedMdmApkDoesNotUpdate() {
        assertEquals(
            PackagingDecision.BLOCK,
            evaluatePackaging(
                baseline(
                    TargetChannel.DIRECT_MDM,
                    PackagingFormat.APK,
                    artifactSigner = "K_UP",
                    installedSigner = "K_UP"
                )
            )
        )
    }

    @Test
    fun lowerVersionCodeIsBlockedEvenWithCorrectSigner() {
        assertEquals(
            PackagingDecision.BLOCK,
            evaluatePackaging(
                baseline(
                    TargetChannel.DIRECT_MDM,
                    PackagingFormat.APK,
                    artifactSigner = "K_APP",
                    newCode = 380099
                )
            )
        )
    }

    @Test
    fun noChannelContractMeansEvidenceMissing() {
        assertEquals(
            PackagingDecision.INSUFFICIENT_EVIDENCE,
            evaluatePackaging(
                baseline(
                    TargetChannel.UNKNOWN_PROVIDER,
                    PackagingFormat.AAB,
                    artifactSigner = "K_UP"
                )
            )
        )
    }

    @Test
    fun losingOneDraftBlocksPromotion() {
        val original = baseline(
            TargetChannel.GOOGLE_PLAY,
            PackagingFormat.AAB,
            artifactSigner = "K_UP"
        )
        assertEquals(
            PackagingDecision.BLOCK,
            evaluatePackaging(
                original.copy(upgradeDraftsRetained = 149)
            )
        )
    }
}
~~~

**Các tests này chưa chạy JUnit/Gradle**, chỉ là minh họa **policy từ dữ kiện đã được chứng thực**. Thực tế còn phải test Play/App Signing certificate management, MDM install transaction, app data migration và artifact signatures bằng công cụ có quyền.

## 48. CI pipeline: tạo đúng artifact mà không làm lộ private keys

Một cấu trúc logic nên gồm:

~~~mermaid
flowchart TD
    A["Protected branch/reviewed source SHA"] --> B["Reproducible build inputs"]
    B --> C["Compile+unit/UI contract tests"]
    C --> D["Assemble release variant"]
    D --> E{"Channel?"}
    E -->|"Play"| F["Sign AAB using K_UPLOAD"]
    E -->|"MDM"| G["Sign APK using K_APP in protected job"]
    F --> H["Verify AAB, manifest, upload cert, digest"]
    G --> I["Verify APK, app cert, version, alignment"]
    H --> J["bundletool/Play internal test delivery QA"]
    I --> K["MDM staging update with old installed app"]
    J --> L["Data/ABI/16KB/auth/offline/feature gates"]
    K --> L
    L --> M{"All required evidence passes?"}
    M -->|"No"| N["BLOCK or HOLD"]
    M -->|"Yes"| O["Promotion/release approval"]
    O --> P["Provider rollout + monitoring"]
~~~

### Ví dụ shell xác minh file output (không ký trong script công khai)

~~~bash
#!/usr/bin/env bash
set -euo pipefail

: "${ARTIFACT:?must provide artifact file path}"
: "${CHANNEL:?must select play or mdm}"

test -f "$ARTIFACT"
test -s "$ARTIFACT"

case "$CHANNEL" in
  play)
    case "$ARTIFACT" in
      *.aab) ;;
      *) echo "ERROR: Play artifact must be AAB" >&2; exit 2 ;;
    esac
    jarsigner -verify "$ARTIFACT"
    ;;
  mdm)
    case "$ARTIFACT" in
      *.apk) ;;
      *) echo "ERROR: MDM artifact must be APK" >&2; exit 2 ;;
    esac
    apksigner verify "$ARTIFACT"
    ;;
  *)
    echo "ERROR: unknown channel" >&2
    exit 2
    ;;
esac

sha256sum "$ARTIFACT"

# Còn cần bước có quyền để so signer fingerprint,
# package/version, device tests và provider acceptance.
# Script này KHÔNG publish và KHÔNG tạo signed files.
~~~

**Script là bộ lọc ban đầu, không đủ kiểm quyền/key lineage**. Không đưa env dump, alias/password hay keystore vào stdout. Trong môi trường khác POSIX/GNU cần thay các lệnh toolchain tương ứng.

### Workflow CI có hai trạng thái rõ

- **PR/untrusted branch:** code quality + unsigned/debug/test + static checks; release signing **`SKIPPED_BY_POLICY`**.
- **Protected release branch:** signing key đúng role, artifact verification, QA trên test device, manual approval rồi upload track. Signing riêng cho Play upload và MDM direct install; không cho Gradle variant tự dùng một file key chung nếu business yêu cầu hai vai trò.

**Không nên coi hai artifacts có cùng SHA source là byte-identical**: AAB/APK và signing/cấu hình khác nhau. Provenance nên giữ SHA source, variant, toolchain, artifact digest và signer fingerprints riêng.

## 49. Runbook khi phân phối sai artifact hoặc xảy ra sự cố

Một release team cần diễn tập xử lý các tình huống sau **trước** khi mở production rollout:

| Sự cố | Phản ứng đầu tiên | Bước điều tra/an toàn |
|---|---|---|
| Upload AAB lên MDM APK-only | Dừng thử cài | Chọn signed APK đúng channel |
| MDM APK ký upload `K_UP`, không update Play app | Không yêu cầu user uninstall hàng loạt | Dùng app-signing `K_APP` nếu quyền sở hữu/key strategy cho phép |
| VersionCode thấp hơn bản cài | Không dùng downgrade flags trên user data | Tăng versionCode theo release plan |
| Play upload reject signing | Tạm dừng promotion | So upload certificate, app ID, role, Play Console error |
| Đã lộ upload key | Khoanh vùng/tắt CI credential | Theo Play reset procedure, audit artifact upload |
| App-signing key bị lộ | Security incident mức nghiêm trọng | Review Play key upgrade/OS/store compatibility, revoke compromised access |
| AAB có native `.so` không phù hợp ABI/16KB | Halt affected rollout | Rebuild native dependencies, test devices và Play compatibility |
| Universal APK thiếu unfused feature/asset | Dừng MDM staging | Fusing/alternative delivery design, không hack APK sau ký |
| New update mất offline drafts | **Block rollout ngay** | Bảo toàn DB evidence, roll forward/hotfix/restore policy |
| OAuth/Maps chỉ fail trên APK Play | Kiểm certificate fingerprint | Đăng ký đúng K_APP/ID, không bỏ API restrictions |
| AAB upload accepted nhưng app crash trên device | Halt staged rollout | Play-delivered APK/device/stacktrace/R8 source |
| Người dùng đã update rồi mới pause | Không hứa tự downgrade | Safe fallback/hotfix, data compatible |
| Store khác re-sign APK | Hold migration | Contract/cert update test, không tự bypass signature |
| Alternative store X0 chưa có docs | HOLD | Làm rõ format/signing/delivery/support |

### Phân loại severity

- **Critical:** mất bản nháp thật, rò dữ liệu A/B, private signing key exposure, unauthorized install source, duplicate business effect → **ngăn rollout/incident response**.
- **High:** APK không cập nhật được app đang cài, sai ABI/native compatibility, thiếu feature thiết yếu → **BLOCK release** cho cohort bị ảnh hưởng.
- **Medium:** AAB/size mismatch, missing metadata, test track chưa đủ coverage → **HOLD/INSUFFICIENT_EVIDENCE** cho tới khi đo/QA.
- **Operational:** download tăng trên một cohort nhưng correctness và quota còn đạt; tối ưu sau khi hiểu byte definitions và device mix.

Không dùng tên “version rollback” như đồng nghĩa có thể phục hồi local data. Khi đã migrate DB lên schema mới, binary cũ có thể không đọc được; **roll forward có kiểm soát** đôi khi an toàn hơn ép downgrade.

## 50. Checklist chuẩn bị AAB cho Google Play

### Source, variant và signing

- [ ] Chọn đúng `applicationId` và package ownership trên Play Console.
- [ ] `versionCode` tăng so release cùng package và nằm trong giới hạn Play.
- [ ] `versionName` đúng business release nhưng không dùng thay versionCode.
- [ ] `minSdk/targetSdk/compileSdk` và policy hiện hành được kiểm trước upload.
- [ ] Dùng đúng Gradle Wrapper/AGP/JDK/SDK, không lấy output debug làm release.
- [ ] `bundleRelease` hoặc `bundle<Flavor>Release` tạo đúng `.aab`.
- [ ] AAB được ký bằng **upload key** được Play đăng ký, không coi debug keystore là production.
- [ ] Xác minh AAB JAR signature, module/base manifest, expected app ID và version.
- [ ] Tách role/upload signing identity khỏi app signing identity `K_APP`.
- [ ] Play App Signing setup và certificate fingerprints được review, đặc biệt khi có MDM cùng ID.
- [ ] Release key không lưu trong Git, không xuất ra public PR/CI artifacts.
- [ ] Artifact SHA-256 và source commit/build inputs được ghi, artifact được giữ nguyên qua approval.

### Delivery/device compatibility

- [ ] Dùng bundletool sinh APK sets, test `install-apks` theo ABI/API/locale/density.
- [ ] `--mode=universal` chỉ dành cho kênh phù hợp; kiểm dynamic feature fusing.
- [ ] Base/configuration modules có đúng code/resources, không thiếu khi đổi ngôn ngữ.
- [ ] On-demand/conditional features và assets có loading/error/offline fallback.
- [ ] Native SDKs `.so` cho ABI đủ, 16-KB page support theo điều kiện Play hiện hành.
- [ ] `adb shell getconf PAGE_SIZE` + ZIP/ELF/native app runtime đã test trên 16KB test environment nếu áp dụng.
- [ ] Kích thước **AAB upload** được tách khỏi **device-delivered APK bytes**.
- [ ] Kiểm installed app-signing certificate `K_APP` trên Play test installation.
- [ ] OAuth/Maps/API key restrictions dùng đúng package + app signer fingerprint.
- [ ] Không tự suy Play sẽ gửi đúng một APK cho mọi máy.

### Release/state

- [ ] Đã cài từ Play internal/closed test track để thử install/update/permissions.
- [ ] In-place update trên thiết bị có Room/SQLite drafts/outbox, media và session.
- [ ] Lost ACK retry chỉ tạo một effect, auth account A/B tách biệt.
- [ ] App Links/push/back, notifications, background jobs và offline data được test trên release.
- [ ] Data safety/content/privacy/permissions/policy metadata được chuẩn bị theo yêu cầu Play hiện hành.
- [ ] Track/changelog/release notes có người duyệt.
- [ ] Artifact accepted ≠ track approved ≠ production rollout.
- [ ] Staged rollout có monitoring/crash ANR và stop policy, không hứa auto downgrade.
- [ ] Các ca PK-xx chưa chạy được ghi `NOT RUN`.

## 51. Checklist APK cho MDM, enterprise, sideload và store khác

### Quy định kênh

- [ ] Kênh xác nhận chính thức nhận APK hay AAB; không đoán theo tên cửa hàng.
- [ ] Nếu là Managed Google Play, xem luồng Play App Signing/Play delivery thay vì giả direct APK.
- [ ] Đường cài trực tiếp yêu cầu APK đã ký (hoặc bộ splits theo installer support).
- [ ] Khi cần một file APK, kiểm universal có **đủ feature/assets** và size phù hợp fleet.
- [ ] MDM hỗ trợ nhóm Android versions, ABI và device-owner/work-profile restrictions.
- [ ] Không giả các dịch vụ Play Dynamic Feature/Asset Delivery luôn có trên thiết bị MDM.
- [ ] Có owner update/revoke/release và vị trí lưu artifacts kiểm chứng.
- [ ] Provider có tự ký lại APK không? Cần xác minh trước khi phát hành cùng package ID.

### Update/key/data

- [ ] Nếu update app từ Play cùng ID, APK có đúng **K_APP** hoặc signing lineage được OS hỗ trợ.
- [ ] Không nhầm **K_UPLOAD** với **K_APP**.
- [ ] Nếu chỉ có Google-generated K_APP mà không nắm private key, không giả có thể ký direct APK cùng cert.
- [ ] VersionCode cao hơn installed, có kế hoạch versionCode xuyên các kênh.
- [ ] Không uninstall app cũ để “sửa” signature mismatch trong test nâng cấp.
- [ ] Separate `applicationId` nghĩa app/sandbox khác, cần migration strategy riêng nếu chuyển dữ liệu.
- [ ] Trên thiết bị có offline drafts/outbox, in-place update giữ nguyên dữ liệu/owner/revision/opId.
- [ ] Test `PENDING`, `ACKED`, `CONFLICT`, network loss, process death và disk-full.
- [ ] Local keystore/private signing key được bảo vệ và có disaster recovery.
- [ ] Sửa signing key không được tự cho là update-compatible trên mọi Android versions.

### Đóng gói/QA

- [ ] `assembleRelease`/flavor đúng, `isDebuggable`/R8/resource shrink được kiểm.
- [ ] `zipalign` trước `apksigner` nếu custom sign, verify sau ký; không sửa artifact tiếp.
- [ ] `apksigner verify --print-certs` so trusted signer metadata.
- [ ] ABI/density/language và native 16KB compatibility được kiểm theo fleet.
- [ ] APK installer/network/offline enrollment, managed configuration và permissions có QA.
- [ ] Có artifact digest/changelog/owner, không gửi keystore cho tester.
- [ ] Signing/CI jobs tách protected release khỏi untrusted PR.
- [ ] Kênh production chỉ publish theo phê duyệt và có telemetry rõ.

## 52. Checklist QA nâng cấp Android và tính đúng đắn nghiệp vụ

### Tạo fixtures

- [ ] Old package/applicationId/certificate/versionCode được ghi chính xác từ artifact thật.
- [ ] Seed DB chứa offline drafts/outbox, pending media, tickets có revisions.
- [ ] Test không uninstall trước update; giữ nguyên app data.
- [ ] Tách các bản seed cho Play/MDM/stores; không cộng mutations giữa run độc lập.
- [ ] Chạy fresh install và in-place update như **hai test cases khác nhau**.
- [ ] Backend test ledger có account/authz/idempotency/409 conflict policy.
- [ ] Kết quả QA gồm test run ID, device API/ABI/locale/density/page size, build SHA/cert.

### Sau install/update

- [ ] Không có crash khi mở app, login, mở deep link, camera/maps/media.
- [ ] Database migration đúng, count/identity/revision/opId của drafts giữ nguyên.
- [ ] Không biến PENDING thành SYNCED chỉ vì app cài thành công.
- [ ] Worker jobs không bị nhân đôi sau app update.
- [ ] Retry cùng account/opId/bodyHash sau ACK loss trả receipt cũ.
- [ ] User A logout→B login không thấy/sync phiếu A; server 403 tài nguyên unauthorized.
- [ ] Permission flows/Android 13+ notifications, location, camera được kiểm.
- [ ] App offline không hỏng vì on-demand feature/asset chưa có.
- [ ] TalkBack/font size, error messages, low disk/network và accessibility vẫn dùng được.
- [ ] API restrictions OAuth/Maps dựa đúng cert APK từ từng kênh.

### Kết quả/giấy tờ

- [ ] `PASS` chỉ khi có run evidence trên đúng artifact đã approved.
- [ ] `BLOCK` khi sai cert, sai version, mất draft hoặc auth leak.
- [ ] `INSUFFICIENT_EVIDENCE` khi chưa chạy ABI/page size/feature/provider tests.
- [ ] Kích thước dùng MiB/MB và download/update/installed bytes được phân biệt.
- [ ] Play approval và MDM staging đều có owner, release track state tách riêng.
- [ ] Chưa có production status thực tế thì không viết “đã publish thành công”.

## 53. Phản mẫu: file đúng phần mở rộng vẫn có thể sai bản phát hành

| Phản mẫu | Vì sao sai | Cách đúng |
|---|---|---|
| “AAB là APK đổi đuôi” | Không phải installable package | Play/bundletool tạo APK set |
| `adb install field.aab` | Package Manager không hiểu AAB | Dùng signed APK hoặc install-apks |
| “`.apks` là một APK” | Archive chứa một/multiple APKs | `bundletool install-apks` |
| “AAB 72MiB nên 200 user tải 14.400MiB” | AAB là upload artifact | Tính delivered APK bytes per device |
| “Universal chứa tất cả on-demand features” | Chỉ fuse module đủ config | Kiểm fusing/asset delivery |
| MDM chỉ nhận APK nhưng upload AAB | Sai contract | Build APK đúng channel |
| Tạo universal APK debug để MDM release | Sai signer/may not update | Protected release signing |
| Dùng `K_UPLOAD` ký APK update từ Play | Không đúng installed cert `K_APP` | Ký K_APP khi có quyền hoặc chọn giải pháp khác |
| “Play sinh K_APP, tôi tải private key về” | Không mặc định lấy lại private key | Chọn signing strategy từ đầu |
| Dùng keystore mới để “fix” mismatch | Mất update trust | Verified rotation/lineage policy |
| Same versionName = update | versionCode phải tăng | Allocate code globally |
| “App enterprise đổi suffix vẫn giữ sandbox” | Package ID khác => app khác | Migration/export rõ |
| Test chỉ cài mới trên emulator rỗng | Không thấy data loss/update cert | In-place upgrade with pending drafts |
| Dùng `adb uninstall` trước QA update | Xóa data, che migration failure | `adb install -r` với key/version đúng |
| Chạy `zipalign` **sau** `apksigner` | Có thể invalidate signature | Align before sign |
| `apksigner` dùng trực tiếp ký `.aab` | APK signer không phải bundle signer | AGP/jarsigner AAB signing |
| Nhìn `BUILD SUCCESSFUL` gọi signing đúng | Artifact có thể unsigned/debug/wrong alias | Verify actual file signer |
| Compare AAB SHA và Play APK SHA, thấy khác là hack | Formats/signers/contents khác | Compare proper artifact provenance |
| Chỉ kiểm ZIP alignment cho native 16KB | ELF segment có thể không aligned | Native build + device test |
| Bật targetSdk35 rồi bỏ qua Play policy | API/16KB/safety requirements riêng | Verify current Play Console rules |
| Chọn APK 66MiB vì “càng đầy đủ càng tốt” | Tải thừa resources | Choose per-channel tradeoffs |
| Chỉ benchmark D-A arm64 | B/D-C coverage trống | ABI/API/page-size matrix |
| Store khác AAB support không rõ mà upload | Chưa có contract | HOLD verify provider |
| MDM không có Play nhưng bắt dynamic feature Play | Missing modules/assets | Compatible/fused/alternative delivery |
| “Upload Play accepted là published” | Track/review/rollout chưa xong | Record actual provider state |
| Staged rollout pause = user tự downgrade | Apps đã cài không auto revert | Safe hotfix/flag/incident |
| “PENDING là SYNCED vì cài update PASS” | Local transaction không là backend ACK | Receipt-based state |
| Lost ACK retry tạo opId mới | Double mutation risk | Stable opId + ledger |
| Gộp hai seed 150 thành 300 user data | Independent cloned fixtures | Separate test run counts |
| Đưa keystore qua chat để QA thử | Exposes private key | QA test key/protected environment |
| Fork PR job có signing secrets | Untrusted code có thể lấy key | Isolate protected signing |
| `NOT RUN` được báo PASS | Không có evidence | Honest gate status |
| Release AAB lên Play rồi mọi channel tự update | Installer/key/version rules khác | Cross-channel version/key plan |
| Bỏ R8/map API tests vì APK signed | Runtime regressions vẫn có thể | Release variant device QA |

**Phân biệt ba lớp tin cậy:** file có đúng extension → file có package/signature đúng → package được cài/nâng cấp và nghiệp vụ hoạt động đúng. Cả ba đều phải được kiểm; bước đầu không bảo đảm bước cuối.

## 54. Tài liệu tham khảo chính thức

Tài liệu dưới đây là nguồn kiểm chứng theo **phiên bản AGP/SDK, kênh và chính sách hiện hành**. Các Gradle, Kotlin, Shell snippets và RC-05 fixture là **nội dung giảng dạy chưa chạy build, upload, signing hoặc device QA thật** trong repository được giao.

### Android App Bundle, split delivery và kiểm package

- [Android Developers — About Android App Bundles](https://developer.android.com/guide/app-bundle): cấu trúc bundle và nguyên lý optimized APK delivery.
- [Android Developers — Configure the base module](https://developer.android.com/guide/app-bundle/configure-base): ABI/density/language configuration splits, `bundle` DSL.
- [Android Developers — bundletool](https://developer.android.com/tools/bundletool): `build-apks`, `get-device-spec`, `install-apks`, universal/fused feature behavior.
- [Android Developers — Build from command line](https://developer.android.com/build/building-cmdline): `assemble`/`bundle` tasks, signing quy trình CLI.
- [Android Developers — Analyze your build](https://developer.android.com/studio/build/apk-analyzer): kiểm native `.so`, resources, app size.
- [Android Developers — Play Feature Delivery](https://developer.android.com/guide/playcore/feature-delivery): dynamic feature delivery.
- [Android Developers — Play Asset Delivery](https://developer.android.com/guide/playcore/asset-delivery): điều kiện asset packs.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): Play App Signing, upload key vs app signing key, multi-store continuity.
- [Android Developers — apksigner](https://developer.android.com/tools/apksigner): APK signing và verify.
- [Android Developers — zipalign](https://developer.android.com/tools/zipalign): ZIP alignment trước APK signing, `-P 16`.

### Phiên bản, yêu cầu chính sách và bản phát hành

- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning): `versionCode`, `versionName`, update behavior.
- [Google Play Console Help — Create and set up your app](https://support.google.com/googleplay/android-developer/answer/9859152): versionCode maximum 2.1B và target API policy.
- [Android Developers — Prepare your app for release](https://developer.android.com/studio/publish/preparing): kiểm cấu hình và release materials.
- [Android Developers — 16 KB page-size support](https://developer.android.com/guide/practices/page-sizes): NDK ELF/ZIP alignment, emulator test và yêu cầu Play. **Tài liệu truy vấn ngày 15/12/2026 đang nêu mốc 01/02/2027 cho updates**; phải xem lại trước khi phát hành thực.
- [Google Play Console Help](https://support.google.com/googleplay/android-developer/): hiện trạng app signing, device exclusions, app content, release tracks và rollout.
- [Android Developers — Android Enterprise](https://developer.android.com/work): work profile, managed distribution và enterprise contexts.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background tasks qua update/process restart.
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): giữ dữ liệu giữa schema upgrades.

### Bảo mật và đo lường

- [Android Developers — App security](https://developer.android.com/privacy-and-security/security): dữ liệu, xác thực và platform model.
- [Android Developers — Android vitals](https://developer.android.com/google/play/vitals): crash/ANR/device stability khi rollout.
- [Google SRE Workbook — Canarying releases](https://sre.google/workbook/canarying-releases/): kiểm blast radius, rollout guardrails.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security requirements cho storage/auth/crypto.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): mobile security testing.

### Sáu câu phải trả lời trước khi upload

1. Tệp này là AAB upload, APK install hay APK Set? **Kênh có hỗ trợ không?**
2. Đúng `applicationId`, variant, `versionCode/versionName` và manifest chưa?
3. Người dùng hiện có app signer nào? Artifact mới **thực sự** được ký bằng key nào ở giai đoạn cài?
4. ABI/API/16KB, ngôn ngữ, dynamic features và asset packs được QA trên đúng devices chưa?
5. In-place update có giữ được drafts/outbox, receipts, account isolation và background sync không?
6. Có artifact digest, signer proof, track approval, release owner và status provider **tách biệt** không?

**Không coi tên file hay build exit code là bằng chứng sản phẩm đã được phát hành.** Với store/MDM chưa rõ signing/format contract, cần xác minh tài liệu của provider trước khi chọn đường cài.

## 55. Kết luận

**Đóng gói Android đúng là chọn định dạng theo kênh, giữ được niềm tin chữ ký và bảo vệ đường cập nhật trên thiết bị — không chỉ tạo ra một tệp có đuôi `.aab` hoặc `.apk`.**

Mười nguyên tắc cần nhớ:

1. **AAB là publishing artifact; APK là installable artifact.** APK Set là container để bundletool chọn/cài splits.
2. **Google Play tạo APK phù hợp thiết bị** từ AAB; lợi ích download phải đo theo ABI/locale/density, không dựa file AAB upload.
3. **Chọn format theo kênh:** Play thường dùng AAB, MDM trực tiếp thường cần APK, store khác phải xác minh điều kiện.
4. **Phân biệt upload key và app-signing key:** Play-delivered APK có thể ký khác AAB upload.
5. **Update cần cùng package, signer/lineage hợp lệ và versionCode tăng.** versionName hoặc file name không đủ.
6. **APK universal không tự chứa mọi on-demand module.** Delivery và assets phải test theo kênh/OS.
7. **Ký đúng thứ tự và verify đúng file:** APK align trước sign; AAB/JAR signing và APK signing khác nhau.
8. **Chú ý native compatibility**, ABI, API level, 16-KB page support và các yêu cầu policy có thời gian.
9. **Bảo toàn dữ liệu offline qua update:** draft/outbox/opId/owner/revision, một retry không tạo hai server effects.
10. **Kiểm từng gate có evidence:** artifact built, signed, tested, uploaded, accepted và rolled out là các trạng thái khác nhau.

Trong fixture RC-05, Google Play nhận AAB **72 MiB** ký `K_UP` rồi phân phối APKs ký `K_APP` có **39/35 MiB** cho D-A/D-B; MDM dùng universal APK **66 MiB** ký trực tiếp `K_APP`. Với 120+80 lượt cài giả định, optimized delivery tiết kiệm **5.720 MiB, khoảng 43,33%** so với universal cho tất cả. Dù vậy, đường update vẫn phải kiểm **150/150 drafts** và **một server effect từ hai HTTP attempts**. M_BAD/D_BAD bị từ chối, E1 là app khác và X0 phải HOLD; **không có production rollout thật** trong bộ dữ liệu đào tạo.

**Phát hành tốt không kết thúc khi Gradle tạo một tệp. Nó kết thúc khi đúng người dùng, đúng thiết bị và đúng kênh nhận được bản cài an toàn, có thể cập nhật, không làm mất dữ liệu và có thể truy vết toàn bộ hành trình.**




