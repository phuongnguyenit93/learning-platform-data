# Đánh giá quyền và dữ liệu do SDK bên thứ ba sử dụng

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định các **SDK trực tiếp và phụ thuộc bắc cầu** đi vào ứng dụng Android/iOS, phân biệt tên thư viện, module, SDK, phiên bản, mục đích và chủ sở hữu.
- Phân biệt **quyền được hệ điều hành cấp**, **quyền SDK có thể sử dụng**, **dữ liệu SDK thực sự đọc**, **dữ liệu truyền khỏi thiết bị** và **dữ liệu được bên nhận sử dụng/chia sẻ**.
- Kiểm tra **Android merged manifest, runtime permissions, dependency graph**, các thành phần do thư viện thêm, và lựa chọn API ít quyền hơn như **Photo Picker**.
- Kiểm tra **iOS Info.plist purpose strings, PrivacyInfo.xcprivacy, privacy report, required-reason APIs, SDK signatures và App Tracking Transparency (ATT)** theo đúng phạm vi.
- Lập bảng **data flow** từ nguồn dữ liệu đến SDK, endpoint, mục đích, thời hạn lưu và cơ chế xóa; không dựa hoàn toàn vào lời quảng cáo của nhà cung cấp.
- Đánh giá khả năng đáp ứng yêu cầu khai báo **Google Play Data safety** và **App Store App Privacy**, đồng thời nhận ra đây không phải một cuộc kiểm tra pháp lý tự động.
- Đề xuất thiết kế **data minimization, permission gating, consent gating, SDK isolation, logging redaction** và phương án khi người dùng từ chối quyền.
- Xây dựng **quy trình review trước khi thêm/nâng phiên bản SDK**, bộ kiểm thử runtime và checklist phát hành có bằng chứng.

## 1. Tình huống xuyên suốt: ứng dụng kiểm tra hiện trường

Trong học phần **MOBILE_APPLICATION_DEVELOPMENT**, một đội phát triển xây ứng dụng **Field Inspection** chạy native trên Android và iOS. Kỹ thuật viên có thể mở phiếu kiểm tra thiết bị, chụp ảnh, quét mã QR, xem địa điểm, ghi chú ngoại tuyến và gửi báo cáo khi có mạng.

Ứng dụng cần các tính năng sau:

1. Đính kèm tối đa 5 ảnh vào phiếu.
2. Quét QR để nhận diện thiết bị.
3. Tùy chọn hiển thị vị trí tương đối trên bản đồ.
4. Ghi crash report phục vụ sửa lỗi.
5. Đo lường số lần hoàn tất phiếu, **không cần biết danh tính từng người**.
6. Có thể bổ sung một bộ SDK attribution/marketing trong bản phát hành sau.

Đội dự kiến dùng các **SDK giả định** dưới đây để thực hành đánh giá. Tên A/B/C/D không đại diện cho hành vi của bất kỳ nhà cung cấp thật nào.

| SDK giả định | Tính năng mong muốn | Câu hỏi cần kiểm chứng |
| --- | --- | --- |
| **SDK-A ScanKit** | Đọc QR bằng camera | Có đọc toàn bộ khung ảnh? Có gửi khung ảnh/ID thiết bị ra ngoài? |
| **SDK-B CrashMetric** | Crash report | Có ghi log chứa nội dung phiếu, email, token, vị trí hoặc user ID? |
| **SDK-C MapView** | Hiển thị bản đồ tùy chọn | Có truy cập GPS chính xác, IP hoặc ID ổn định? Có telemetry tự động? |
| **SDK-D Attribution** | Đo hiệu quả chiến dịch | Có kết hợp dữ liệu để theo dõi xuyên ứng dụng không? Có khởi tạo trước consent? |

Điểm quan trọng: **thư viện hữu ích không tự đồng nghĩa thư viện cần thiết, an toàn hoặc chỉ thu thập đúng dữ liệu ta tưởng**.

### 1.1. Câu hỏi trung tâm của bài

> Khi thêm một SDK vào ứng dụng, chúng ta có thể chứng minh được SDK đó **cần quyền gì**, **nhận dữ liệu gì**, **gửi dữ liệu đi đâu**, **dùng vào mục đích nào**, **có thể tắt/xóa hay không**, và **người dùng đã được giải thích, có lựa chọn phù hợp** hay chưa?

Để trả lời, cần phối hợp **mã nguồn, dependency/manifest, cấu hình, tài liệu nhà cung cấp, runtime network observation, hợp đồng và chính sách nền tảng**. Không có một nút hoặc một file duy nhất chứng minh mọi yếu tố này.

### 1.2. Bốn lớp thường bị nhầm

| Lớp | Ví dụ | Điều nó chứng minh | Điều nó không tự chứng minh |
| --- | --- | --- | --- |
| **Declared permission** | Android CAMERA trong merged manifest | App khai báo khả năng xin quyền | SDK đã thực sự mở camera hoặc gửi ảnh |
| **Runtime access** | Camera được mở khi quét QR | Có thao tác truy cập tại runtime | Ảnh đã được gửi lên server |
| **Network transmission** | SDK gửi payload đến một domain | Có dữ liệu rời thiết bị, cần phân tích payload/context | Bên nhận lưu bao lâu hoặc bán/chia sẻ cho ai |
| **Contract/disclosure** | SDK privacy documentation và App Store/Play form | Mô tả thực hành và trách nhiệm đã khai báo | Hành vi thực tế luôn đúng ở mọi build/version |

**Kết luận sơ bộ:** kiểm toán SDK là bài toán **data-flow + platform permissions + vendor governance**, không chỉ là tìm chuỗi `CAMERA` hoặc `PrivacyInfo.xcprivacy`.

## 2. SDK bên thứ ba là gì?

### 2.1. Phân biệt thư viện, SDK, dịch vụ và thành phần nhúng

- **Library** có thể chỉ thực hiện một thuật toán trong process, không hề gọi mạng.
- **SDK** thường cung cấp APIs, binary, cấu hình, hooks lifecycle, endpoint và logic thu thập/đồng bộ.
- **Transitive dependency** là thư viện được SDK khác kéo vào, có thể mang mã và tài nguyên riêng.
- **Native binary/framework** có thể chạy code và truy cập APIs nền tảng khi được app tích hợp.
- **Web SDK trong WebView** cũng có thể xử lý dữ liệu người dùng; không được bỏ qua vì nó không nằm trong Gradle hoặc Swift Package Manager graph.
- **Server-to-server integration** không phải SDK nhúng trên thiết bị, nhưng vẫn cần quản trị luồng dữ liệu nếu dữ liệu người dùng chuyển sang đối tác.

Một công cụ UI thuần offline và một SDK quảng cáo đều có thể được gọi là “dependency”; **rủi ro quyền và dữ liệu của chúng rất khác nhau**.

### 2.2. Cần xem cả dependency bắc cầu

~~~mermaid
flowchart TD
    APP["Field Inspection App"] --> QR["SDK-A ScanKit"]
    APP --> CRASH["SDK-B CrashMetric"]
    APP --> MAP["SDK-C MapView"]
    APP --> ADS["SDK-D Attribution (optional)"]
    CRASH --> NET["Network transport library"]
    ADS --> ID["Identity/measurement module"]
    MAP --> LOC["Location helper"]
    QR --> IMAGE["Image processing library"]
    ID --> END["Third-party endpoint"]
    NET --> END
~~~

Nếu nhóm chỉ review **SDK-D** mà bỏ qua identity module bên trong, hoặc chỉ review SDK-B public API mà không xem phần network transport, bản kiểm kê chưa đầy đủ.

### 2.3. SDK không cần runtime permission vẫn có thể xử lý dữ liệu

Một SDK có thể lấy **app version, OS version, crash stack trace, event name, thời điểm, locale, dữ liệu truyền vào API, IP quan sát ở server** mà không cần hiển thị hệ thống xin camera/location permission. Một số trường vẫn có thể liên quan tới cá nhân hoặc thiết bị tùy cách sử dụng và khả năng liên kết.

Ngược lại, một thư viện xử lý ảnh hoàn toàn on-device có thể cần quyền truy cập nội dung do người dùng chọn, nhưng **không gửi dữ liệu khỏi thiết bị**. Không đánh giá chỉ dựa vào từ “camera”, “analytics” hay “local”.

## 3. Mô hình đe dọa và trách nhiệm của đội phát triển

### 3.1. Tài sản cần bảo vệ

- **Thông tin phiếu:** mô tả thiết bị, ghi chú kỹ thuật, mã khách hàng, ảnh hiện trường.
- **Định danh:** user ID, account ID, tenant ID, installation identifier, advertising ID.
- **Dữ liệu nhạy cảm theo hoàn cảnh:** vị trí chính xác, ảnh có người, thông tin sức khỏe nếu xuất hiện trong ghi chú.
- **Bí mật:** access/refresh tokens, API credentials, private keys.
- **Dữ liệu vận hành:** crash logs, stack traces, breadcrumbs, network URLs, performance metrics.
- **Quyền người dùng:** lựa chọn tracking, giới hạn vị trí, quyền ảnh, quyền thông báo và quyết định xóa dữ liệu.

### 3.2. Những chủ thể có thể nhận dữ liệu

~~~mermaid
flowchart LR
    U["Kỹ thuật viên"] --> APP["Android/iOS app"]
    APP --> DB[("Local DB/files")]
    APP --> BACK["Backend của sản phẩm"]
    APP --> SDKA["Third-party SDK A"]
    APP --> SDKB["Third-party SDK B"]
    SDKA --> V1["Vendor endpoint / subprocessors"]
    SDKB --> V2["Vendor endpoint / subprocessors"]
    BACK --> PART["Đối tác xử lý được ủy quyền"]
~~~

**Bất kỳ cạnh nào mang dữ liệu khỏi thiết bị** cần được xác định theo dữ liệu, mục đích, quyền và chính sách. Không mặc định mọi endpoint nhà cung cấp được dùng cho một mục đích duy nhất; vendor có thể sử dụng subprocessor khác theo hợp đồng.

### 3.3. Phân biệt ba kiểu rủi ro

1. **Quyền quá rộng:** app yêu cầu vị trí chính xác dù chỉ cần chọn thành phố, hoặc quyền đọc toàn bộ ảnh thay vì Photo Picker.
2. **Dữ liệu quá rộng:** chỉ cần biết “hoàn thành phiếu” nhưng gửi cả note body, account ID và GPS.
3. **Mục đích bị mở rộng:** SDK dùng event ban đầu cho chất lượng ứng dụng, nhưng cấu hình/version mới kích hoạt tracking hoặc chia sẻ ngoài mục đích người dùng được thông báo.

### 3.4. Không dùng tên SDK để suy ra thực hành dữ liệu

Ví dụ một SDK gọi là “CrashMetric” không chứng minh payload không chứa PII. Nếu app gắn custom keys như `email`, `access_token`, `note_text` vào crash reporter, **đội phát triển tự mở rộng dữ liệu SDK nhận**, bất kể mặc định của nhà cung cấp.

Ngược lại, nếu SDK có khả năng gửi vị trí nhưng tính năng đó hoàn toàn bị tắt, kết luận phải dựa vào **cấu hình và thử nghiệm build cụ thể**, không khẳng định mọi lần tích hợp đều thu thập GPS.

## 4. Lập danh mục SDK (SDK inventory)

Một danh mục có giá trị phải **gắn với build/release cụ thể**, không chỉ một file Excel lập một lần rồi bỏ quên.

### 4.1. Các trường tối thiểu của inventory

| Trường | Mô tả |
| --- | --- |
| SDK name / package | Tên kỹ thuật cùng group/artifact hoặc bundle |
| Version / hash | Phiên bản, checksum khi phù hợp, nguồn tải |
| Direct/transitive | App thêm trực tiếp hay do SDK khác kéo vào |
| Platform / target | Android, iOS, flavor, extension, app clip |
| Feature owner | Nhóm/người chịu trách nhiệm quyết định dùng |
| Business purpose | Chức năng cần giải quyết và phương án thay thế |
| Permissions / capabilities | Quyền/entitlements/purpose strings liên quan |
| Data categories | Loại dữ liệu có thể truy cập, thu thập, truyền |
| Recipients / domains | Nơi nhận theo tài liệu và quan sát |
| Init conditions | Khởi tạo lúc nào, trước/sau consent/auth/permission |
| Config / opt-out | Có tắt telemetry/identifiers và xóa dữ liệu không |
| Privacy evidence | Vendor docs, hợp đồng, app privacy manifest, test |
| Decision / review date | Approved, Conditional, Blocked, Remove cùng owner |

### 4.2. Danh mục mẫu ban đầu

| SDK | Vai trò | Giả thuyết cần thử | Quyết định hiện tại |
| --- | --- | --- | --- |
| SDK-A | Quét QR | Camera chỉ mở sau user action; ảnh xử lý local | **Conditional** cho tới khi đo network |
| SDK-B | Crash report | Gửi stack trace, version, thiết bị; không có token/note body | **Conditional** cho tới khi kiểm tra custom keys |
| SDK-C | Bản đồ | Có thể cần location khi user nhấn “Định vị tôi” | **Conditional** vì cần kiểm tra quyền và telemetry |
| SDK-D | Attribution | Có thể nhận identifier và tracking events | **Blocked** cho tới khi có quyết định privacy/ATT/consent |

Đây là **trạng thái kiểm toán giả định**, không phải kết luận về SDK thật. Một SDK chỉ được Approved sau khi có **bằng chứng và người phê duyệt** theo policy dự án.

### 4.3. Định nghĩa nguồn sự thật cho inventory

Nên tạo quy tắc:

- Mỗi PR thêm/nâng SDK phải cập nhật inventory và tài liệu dữ liệu.
- CI lưu **dependency graph và artifact metadata** tương ứng bản build.
- Build review so sánh graph, merged manifest, linked frameworks và privacy reports với baseline.
- Các SDK bị bỏ vẫn cần xác minh **code, resources, manifests và telemetry endpoint** không còn trong bản build cuối.

**Không xóa tên dependency khỏi Gradle/Package.swift rồi tự kết luận nhị phân không còn:** một binary/framework khác có thể vẫn đóng gói lại cùng mã.

## 5. Phân loại dữ liệu: cái gì đang được truy cập, thu thập, chia sẻ?

### 5.1. Dữ liệu tại chỗ và dữ liệu rời thiết bị

| Hành vi | Ví dụ | Câu hỏi tiếp theo |
| --- | --- | --- |
| **Local access** | QR SDK xử lý frame camera trên thiết bị | SDK có lưu frame/cache? Có log? |
| **Collection/transmission** | Crash SDK gửi stack trace tới cloud | Payload có PII/identifiers? |
| **Sharing** | SDK chuyển dữ liệu cho một đối tác khác | Hợp đồng/định nghĩa sharing của từng store và luật áp dụng là gì? |
| **Local storage by SDK** | SDK tạo ID cài đặt hoặc cache lâu dài | Người dùng có xóa/reset được không? |
| **Derived/inferred data** | Suy đoán vị trí từ IP hoặc tọa độ | Có cần khai báo theo chính sách không? |
| **Cross-app tracking** | Kết hợp dữ liệu từ app với dữ liệu của ứng dụng/công ty khác cho quảng cáo | ATT/consent/policy hạn chế điều gì? |

**Không dùng “SDK không yêu cầu quyền nhạy cảm” để kết luận “SDK không thu thập dữ liệu”.** Data safety và App Privacy xem xét các dữ liệu và mục đích khác với runtime permission prompt.

### 5.2. Data minimization theo mục đích

Ví dụ muốn đo sự kiện người dùng hoàn tất phiếu:

~~~json
{
  "event": "inspection_completed",
  "feature": "inspection",
  "durationBucket": "1-5min",
  "appVersion": "2.3.0"
}
~~~

Không tự ý gửi:

~~~json
{
  "event": "inspection_completed",
  "noteBody": "Khách hàng ...",
  "exactGps": "10.x,106.x",
  "accountEmail": "person@example.invalid",
  "refreshToken": "REDACTED"
}
~~~

Payload thứ hai chỉ minh họa **điều phải tránh**; không dùng trong production, test logs, monitoring hoặc analytics. Ngay cả khi không có tên/email, event + ID ổn định + timestamp chi tiết cũng có thể cho phép liên kết hành vi theo thời gian.

### 5.3. Tạo ma trận dòng dữ liệu

| Dữ liệu | Nguồn | SDK nhận | Gửi ra ngoài? | Mục đích | Thời hạn/xóa | Bằng chứng |
| --- | --- | --- | --- | --- | --- | --- |
| QR nội dung thiết bị | Camera frame | SDK-A | **Chưa xác minh** | Nhận diện thiết bị | Cần hỏi nhà cung cấp | Binary/network test |
| Stack trace | Runtime exception | SDK-B | **Dự kiến có** | Chẩn đoán lỗi | Vendor retention policy | SDK docs/payload trace |
| Vị trí chính xác | OS location API | SDK-C | **Chưa xác minh** | Định vị trên bản đồ | Chưa quyết định | Permission + network test |
| Event hoàn tất phiếu | Event adapter | SDK-D | **Chưa phê duyệt** | Đo lường | Chưa quyết định | Consent config + network test |

**“Chưa xác minh” là kết quả hợp lệ của một giai đoạn điều tra**, không được chuyển thành “Không thu thập” khi điền privacy label.

## 6. Thiết kế luồng đánh giá trước khi tích hợp

~~~mermaid
flowchart TD
    REQ["Feature yêu cầu SDK"] --> NEED{"Có thể dùng API nền tảng / thư viện ít dữ liệu hơn?"}
    NEED -->|Có| ALT["Thử phương án ít quyền hơn"]
    NEED -->|Không hoặc chưa đủ| INV["Inventory dependency + vendor"]
    ALT --> INV
    INV --> EVID["Docs + manifest + binary + network test"]
    EVID --> PURPOSE["Data categories, purposes, recipients, retention"]
    PURPOSE --> PERM["Android/iOS permission + policy assessment"]
    PERM --> RISK{"Rủi ro/thiếu bằng chứng được giải quyết?"}
    RISK -->|Không| HOLD["Block / remove / vendor clarification"]
    RISK -->|Có điều kiện| GATE["Consent/permission gates + minimization"]
    GATE --> TEST["Test deny/allow/revoke/process restart"]
    TEST --> PASS{"Acceptance + sign-off?"}
    PASS -->|Không| HOLD
    PASS -->|Có| RELEASE["Approve release + ongoing review"]
~~~

Quy trình này không thay thế tư vấn pháp lý về luật áp dụng, nhưng tạo **dữ kiện kỹ thuật có thể kiểm tra được** để đội sản phẩm, bảo mật và pháp chế ra quyết định.

## 7. Android: tìm SDK trong dependency graph và bản build cuối

### 7.1. Đừng chỉ xem khai báo implementation

Một module Gradle có thể khai báo:

~~~kotlin
dependencies {
    implementation(libs.example.qr.sdk)
    implementation(libs.example.crash.sdk)
    implementation(libs.example.map.sdk)
}
~~~

Đây là **bí danh giả định** để minh họa. Một SDK có thể kéo theo thư viện network, measurement hoặc AndroidX; bản debug/release và flavor có thể khác nhau.

### 7.2. Lệnh kiểm tra dependency khi có project thật

~~~bash
# Ví dụ chạy tại root của dự án Android, thay tên module/configuration
./gradlew :app:dependencies --configuration releaseRuntimeClasspath

# Tìm đường dẫn mà một thư viện xuất hiện trong dependency graph
./gradlew :app:dependencyInsight \
  --configuration releaseRuntimeClasspath \
  --dependency example-sdk
~~~

Gradle wrapper trên Windows có thể là `gradlew.bat`. Một cấu hình có tên khác theo variant/AGP; nếu báo không tồn tại, tra tên configuration thực thay vì đoán dựa vào demo.

Hãy ghi lại:

- Dependency **direct** và **transitive**.
- Phiên bản resolved thực tế, không chỉ version requested.
- Những artifact đổi sau nâng cấp và những module chỉ có trong release.
- Thành phần do build plugin, manifest placeholder, AAR resources hoặc code generation đưa vào.
- SDK bị đóng gói lại trong AAR/binary khác nếu có bằng chứng.

### 7.3. Bản build phát hành mới là đối tượng kiểm toán

Chỉ nhìn một cấu hình debug có thể bỏ sót:

- Measurement code chỉ bật trong release.
- Different endpoint hoặc feature flag theo product flavor.
- Permission/component được thêm bởi manifest placeholder.
- Native library và code/resources đóng gói từ một AAR.
- R8/ProGuard biến đổi code paths, nhưng không mặc nhiên làm mất mọi hoạt động SDK.

Nên lưu **artifact hash, dependency report và merged manifest** cho bản candidate thực tế. Không gửi toàn bộ APK/AAB chứa secrets đến dịch vụ phân tích không được phép chỉ vì muốn “scan nhanh”.

## 8. Android: kiểm tra merged manifest, quyền và component

Android build tools **merge AndroidManifest.xml** của ứng dụng và các thư viện. Vì vậy permission có thể xuất hiện trong bản cài dù người viết app không tự thêm trực tiếp.

### 8.1. Khác biệt source manifest và merged manifest

Giả sử mã ứng dụng không khai báo GPS, nhưng SDK-C có:

~~~xml
<uses-permission
    android:name="android.permission.ACCESS_FINE_LOCATION" />
~~~

Khi merge, final manifest có thể chứa quyền này. Điều đó **không tự khẳng định app đã xin runtime GPS hoặc SDK đã đọc vị trí**, nhưng là một dấu hiệu quan trọng phải giải thích.

### 8.2. Các điểm cần xem trong Android Studio

1. Mở **AndroidManifest.xml** của variant được kiểm toán.
2. Dùng chế độ **Merged Manifest** và xem **nguồn đến từ app/library nào**.
3. So sánh manifest giữa các variant, build debug/release và các SDK versions.
4. Kiểm tra **uses-permission**, **uses-feature**, **service**, **receiver**, **provider**, **activity**, intent filters và metadata SDK.
5. Đối chiếu những component có thể **tự chạy khi app khởi tạo**, content provider initializer và công việc nền.
6. Kiểm tra lại manifest trong artifact cuối cùng, không tin mỗi source file.

### 8.3. Ma trận quyền thường gặp

| Quyền/API | Khả năng liên quan | Điều cần đánh giá |
| --- | --- | --- |
| `android.permission.CAMERA` | QR, chụp ảnh trực tiếp | Có thể dùng system picker/camera intent không cần SDK trực tiếp camera? |
| `ACCESS_COARSE_LOCATION` | Vị trí tương đối | Có đủ cho tính năng thay vì vị trí chính xác? |
| `ACCESS_FINE_LOCATION` | Vị trí chính xác | Có thật sự cần? Người dùng có thể chọn approximate? |
| `ACCESS_BACKGROUND_LOCATION` | Theo dõi vị trí nền | Có chức năng nền cần thiết, disclosure và policy riêng không? |
| `RECORD_AUDIO` | Ghi âm/voice notes | SDK có thật sự cần micro, có fallback không? |
| `READ_MEDIA_IMAGES` / quyền ảnh tương ứng | Duyệt media rộng | Có thể dùng Photo Picker thay thế? |
| `POST_NOTIFICATIONS` | Thông báo trên Android phiên bản yêu cầu runtime | SDK push không nên tự xin quyền khi chưa có ngữ cảnh |
| `com.google.android.gms.permission.AD_ID` | Advertising ID trên những cấu hình liên quan | App có thực sự cần quảng cáo/measurement và đã khai báo đúng? |
| `INTERNET` | Kết nối mạng | Không chứng minh dữ liệu nào được truyền, nhưng cần audit network |

Danh sách này **không phải tập mọi quyền hay quy định cố định cho mọi target SDK**. Android thay đổi cách cấp quyền theo API level, targetSdk, hardware/feature và trường hợp sử dụng; phải thử đúng ma trận thiết bị được hỗ trợ.

### 8.4. Loại bỏ permission không cần thiết từ thư viện

Ví dụ app chỉ cần người dùng chọn địa điểm bằng tay, **không sử dụng vị trí chính xác** và đã xác minh SDK map hoạt động khi không có quyền:

~~~xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION"
        tools:node="remove" />

</manifest>
~~~

`tools:node="remove"` là công cụ manifest merger để loại một phần tử từ manifest ưu tiên thấp hơn. **Chỉ dùng sau khi chứng minh ứng dụng không cần quyền này** và thử SDK ở nhánh tương ứng. Xóa quyền mà một tính năng thật cần có thể làm SDK lỗi hoặc khiến nhà phát triển cố dùng workaround kém an toàn.

Đừng chỉ viết rule remove rồi kết luận đã xong: **build lại, đọc merged manifest, chạy runtime deny/allow tests**. Với những quyền xuất phát từ nhiều sources, cần xác định chính xác rule merge và source.

### 8.5. Manifest permission không đồng nghĩa đã được người dùng cấp

Android phân biệt:

- **Normal permissions**: nhiều quyền được cấp khi cài đặt theo cơ chế của OS.
- **Dangerous/runtime permissions**: cần kiểm tra/quy trình request tại thời điểm sử dụng trên các API levels áp dụng.
- **Special permissions/app operations**: có luồng riêng; không tự dùng launcher runtime thông thường cho mọi trường hợp.
- **System-granted scoped access**: như một số picker APIs, cho app tiếp cận dữ liệu được chọn mà không yêu cầu quyền đọc toàn thư viện.

Một SDK có thể khai báo CAMERA nhưng app không được grant. SDK vẫn có thể hoạt động một phần khác **không cần camera**; đừng tắt cả ứng dụng khi user từ chối chức năng tùy chọn.

## 9. Android: ưu tiên API ít quyền hơn

Nguyên tắc **least privilege** không chỉ là xin ít quyền trong manifest; còn là thiết kế luồng để **không cần xin quyền ngay từ đầu**.

### 9.1. Photo Picker thay cho đọc toàn bộ thư viện

Nếu người dùng chỉ muốn đính kèm 1–5 ảnh:

~~~text
User nhấn "Thêm ảnh"
  -> Android Photo Picker
  -> User chọn ảnh cụ thể
  -> App nhận URI với quyền truy cập theo hợp đồng picker
  -> App xử lý đúng ảnh được chọn
~~~

Không cần yêu cầu truy cập toàn bộ media library chỉ để chọn vài ảnh. Với Android Photo Picker, ứng dụng thường **không cần runtime storage/media permission** cho luồng chọn ảnh; quyền URI thường có lifetime hạn chế, nên nếu tác vụ nền cần file sau process death có thể cần copy vào vùng app quản lý hoặc xử lý quyền theo API thích hợp.

### 9.2. Vị trí gần đúng và chọn địa điểm thủ công

Một bản đồ “xem trạm sửa chữa gần tôi” có thể không cần latitude/longitude đến mức chính xác vài mét. Hãy hỏi:

- Người dùng có thể **chọn tỉnh/thành hoặc nhập địa chỉ** không?
- Nếu dùng vị trí, **approximate/coarse** có đủ không?
- Chỉ cần vị trí khi người dùng mở bản đồ, hay cần theo dõi cả ngày?
- Sau khi rời màn hình, SDK có tiếp tục truy cập vị trí không?

Không yêu cầu background location nếu chỉ cần vẽ một marker khi người dùng bấm nút định vị.

### 9.3. Camera QR có thể được thay bằng nhập mã

Nếu user từ chối camera:

~~~text
Quét QR -> xin camera khi bấm vào tính năng
       -> Allow: mở scanner
       -> Deny: cho nhập mã thiết bị thủ công
~~~

Không dùng hệ thống xin quyền lúc splash screen chỉ vì SDK-A có khả năng quét QR. Ngữ cảnh rõ giúp người dùng hiểu tại sao cần quyền, và giảm nguy cơ cản trở chức năng khác.

### 9.4. Ví dụ runtime permission trong Compose

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun QrScanEntry(
    startScanner: () -> Unit,
    enterCodeManually: () -> Unit
) {
    val context = LocalContext.current

    val permissionLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted) startScanner()
            else enterCodeManually()
        }

    Button(onClick = {
        val granted = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

        if (granted) {
            startScanner()
        } else {
            permissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }) {
        Text("Quét mã QR")
    }
}
~~~

Ví dụ cần dependency Activity Compose, Compose Material và AndroidX Core tương ứng. Trong app thật cần **rationale theo UX**, trường hợp từ chối nhiều lần/cần vào Settings và kiểm tra quyền lại sau app resume. Không tự động mở Settings hoặc lặp prompt liên tục.

**Điều kiện bổ sung với SDK:** nếu SDK-A khởi tạo từ `Application.onCreate()` và gửi telemetry ngay, đặt permission launcher ở màn QR **không tự chặn được hoạt động nền đó**. Cần đánh giá **thời điểm khởi tạo SDK** tách biệt với thời điểm xin CAMERA.

## 10. Android: Google Play Data safety và trách nhiệm với SDK

Google Play yêu cầu nhà phát triển khai báo dữ liệu app **thu thập và chia sẻ** theo những định nghĩa/hướng dẫn của Data safety, bao gồm hoạt động qua **thư viện và SDK bên thứ ba** trong app.

### 10.1. Collection khác với quyền hệ điều hành

Ví dụ:

- SDK-B gửi crash logs khỏi thiết bị: dù không dùng CAMERA/GPS, **đây vẫn là luồng dữ liệu cần xem xét cho Data safety**.
- SDK-A xử lý QR frame hoàn toàn local: quyền camera có thể được dùng, nhưng **việc xử lý tại chỗ không tự tương đương collection off-device**.
- SDK-C nhận location qua API rồi gửi tới server: cần xem cả **loại dữ liệu, mục đích, người nhận, khả năng linked to user** và những lựa chọn có liên quan.

Google Play có định nghĩa/ngoại lệ chi tiết cho **collection, sharing, ephemeral processing, encryption in transit và data deletion**. Không tự điền một mục là “No” chỉ vì kỹ sư không thấy màn hình xin quyền.

### 10.2. Ai chịu trách nhiệm khai báo?

**Chủ ứng dụng chịu trách nhiệm về thông tin Data safety của app**, kể cả dữ liệu do SDK nhúng trong app xử lý; tài liệu nhà cung cấp là một **nguồn bằng chứng**, không tự chuyển trách nhiệm từ chủ ứng dụng sang vendor.

Khi SDK được nâng version hoặc bật feature flag mới, cần đánh giá lại form cùng privacy policy và UX disclosure.

### 10.3. Bảng mapping phục vụ khai báo

| Câu hỏi trong đánh giá | Bằng chứng |
| --- | --- |
| Có dữ liệu nào rời thiết bị? | Network/payload trace, SDK docs, cấu hình |
| Dữ liệu đó thuộc category nào? | Data dictionary và definitions hiện hành của Play |
| Thu thập bắt buộc hay tùy chọn? | Runtime feature/consent gate tests |
| Dùng cho chức năng nào? | Business requirement + vendor purpose/contract |
| Có truyền cho bên khác không? | Vendor recipients/subprocessors, định nghĩa sharing |
| Có mã hóa khi truyền không? | Protocol/TLS implementation và vendor docs |
| Có cách yêu cầu xóa dữ liệu không? | Product/vendor deletion workflow |

**Không chỉ dựa vào một HTTP proxy** để quyết định bên nhận có chia sẻ tiếp hay thời gian retention; những thông tin đó cần bằng chứng vendor/hợp đồng và kiểm soát vận hành.

### 10.4. Cẩn thận với thuật ngữ “ephemeral”

Một SDK có thể gửi dữ liệu khỏi thiết bị để xử lý **tạm thời**. Google Play có điều kiện cụ thể về việc khai báo và hiển thị cho ephemeral processing. Không tự tuyên bố “xử lý trong RAM của server vài giây thì không cần khai báo”; cần áp **định nghĩa hiện hành** và chứng cứ thời gian lưu/xử lý thực tế.

### 10.5. Play SDK Index, policy alerts và vendor docs

Google Play cung cấp **SDK Index** và thông tin/chỉ báo liên quan một số SDK phổ biến. Chúng giúp tìm:

- SDK có vấn đề policy/compatibility được biết đến.
- Phiên bản đã lỗi thời hoặc được vendor ngừng duy trì.
- Đường dẫn tới tài liệu quyền/data handling.

**Không xem một SDK không xuất hiện trong cảnh báo là mặc nhiên đạt chuẩn**: hoạt động dữ liệu thực tế còn tùy **cách app cấu hình, fields đưa vào SDK, endpoint và version**.

## 11. iOS: kiểm kê Swift Packages, frameworks và App extensions

Trên iOS, SDK có thể vào app qua **Swift Package Manager, CocoaPods, XCFramework, static/dynamic framework**, một plugin native hoặc extension target.

### 11.1. Những vị trí cần kiểm tra

- **Package Dependencies** trong Xcode và file `Package.resolved` đối với Swift Package Manager.
- `Podfile.lock` nếu dự án sử dụng CocoaPods.
- Frameworks/Libraries được link ở các targets.
- **Embed Frameworks** và danh sách resources thực sự được copy vào app bundle.
- **App extensions**, notification extensions, widgets, share extensions; chúng có lifecycle và dữ liệu riêng.
- **Third-party binary frameworks** có chứa thêm SDK hoặc resources.
- **PrivacyInfo.xcprivacy** trong app và từng SDK liên quan.
- Code khởi tạo SDK trong `App`, `AppDelegate`, `SceneDelegate`, initializer hoặc plugin bridge.

**Một target extension có thể gọi network mà màn hình app chính không sử dụng.** Đánh giá SDK phải theo từng target và artifact cuối cùng.

### 11.2. Tại sao Package.resolved chưa đủ?

File lock có thể cho biết phiên bản resolved, nhưng **không tự chứng minh mọi binary được đóng gói** hoặc không có SDK nằm trong một XCFramework đã prebuild. Vì vậy cần đối chiếu:

~~~text
Dependency declaration + lockfile
         +
Xcode build settings / linked binaries / embedded frameworks
         +
Archive app bundle & extensions
         +
Runtime feature/network evidence
~~~

### 11.3. SwiftData/SwiftUI cũng không miễn trừ kiểm toán SDK

App có thể dùng API native cho persistence và UI, nhưng vẫn nhúng SDK crash/map/attribution. Những SDK đó có thể hoạt động ngay khi app mở, kể cả nếu người dùng chưa tạo một ghi chú hay chưa nhấn nút bản đồ.

Phải phân biệt **mã của hệ điều hành/Apple APIs** với **mã và dữ liệu xử lý bởi một đối tác thứ ba**; nghĩa vụ khai báo phụ thuộc chính sách cụ thể, không phụ thuộc số lượng màn hình sử dụng SDK.

## 12. iOS: quyền hệ điều hành và chuỗi giải thích mục đích

### 12.1. Info.plist purpose strings

Khi app truy cập các APIs bảo vệ dữ liệu, iOS thường yêu cầu **purpose string tương ứng trong Info.plist**. Ví dụ tùy tính năng:

| Dữ liệu/tính năng | Key/khả năng thường cần đánh giá | Ngữ cảnh |
| --- | --- | --- |
| Camera trực tiếp | `NSCameraUsageDescription` | Quét QR hoặc chụp ảnh bằng camera |
| Microphone trực tiếp | `NSMicrophoneUsageDescription` | Ghi âm voice notes |
| Location khi dùng app | `NSLocationWhenInUseUsageDescription` | Định vị người dùng trên bản đồ |
| Photo library truy cập rộng/chỉnh sửa | Usage descriptions tương ứng với API Photos | Kiểm tra khi nào cần quyền và khi nào picker đủ |
| Tracking xuyên app | `NSUserTrackingUsageDescription` + ATT | Chỉ khi thực sự tracking theo định nghĩa Apple |

Không copy một purpose string chung như **“Ứng dụng cần quyền để hoạt động”**. Chuỗi cần giải thích **tính năng và lợi ích thực** phù hợp với hành vi SDK. Không khai báo quyền không dùng chỉ để “phòng sau này”.

### 12.2. PHPicker/PhotosPicker có thể giảm quyền

Nếu user tự chọn ảnh để đính kèm báo cáo:

~~~text
Nhấn "Chọn ảnh"
  -> PhotosPicker / PHPicker
  -> User chọn đúng ảnh
  -> App nhận nội dung theo cơ chế được cấp
~~~

Nhiều trường hợp có thể dùng **system picker** mà không xin quyền đọc toàn bộ thư viện ảnh. Nếu SDK yêu cầu full photo-library permission chỉ để làm việc này, hãy đánh giá **phương án dùng picker trực tiếp rồi truyền đúng ảnh được chọn**.

### 12.3. Không khởi tạo vị trí trước user action

Ví dụ bản đồ:

~~~text
User mở map -> app hiển thị bản đồ không có GPS
User nhấn "Vị trí của tôi"
  -> app giải thích nhu cầu
  -> iOS system prompt đúng API
  -> Allow: yêu cầu vị trí theo mức được phép
  -> Deny: cho tìm bằng tên địa điểm/địa chỉ
~~~

Đừng bắt buộc xin vị trí khi splash screen nếu tính năng map chỉ là tùy chọn. Nếu SDK-C tự kích hoạt location khi initialize, phải kiểm tra xem **có thể lazy initialize/tắt location collection** trước khi người dùng yêu cầu không.

### 12.4. Permission approval không phải consent cho mọi mục đích

Người dùng đồng ý **vị trí để xem bản đồ** không tự đồng nghĩa đồng ý **chia sẻ GPS với SDK-D cho quảng cáo**. Một lần cấp quyền hệ điều hành không thay thế việc giải thích mục đích, chính sách dữ liệu hoặc những lựa chọn/đồng ý khác khi cần.

## 13. iOS: PrivacyInfo.xcprivacy và privacy reports

Apple dùng **privacy manifests** để mô tả hoạt động dữ liệu của app/SDK cùng việc sử dụng những API cần khai báo lý do (*required-reason APIs*).

### 13.1. Tệp PrivacyInfo.xcprivacy nói về điều gì?

Các nhóm thông tin quan trọng:

| Key/nhóm | Ý nghĩa | Câu hỏi kiểm toán |
| --- | --- | --- |
| `NSPrivacyCollectedDataTypes` | Nhóm dữ liệu thu thập, mức liên kết với người dùng, tracking, mục đích | Có khớp network/SDK docs không? |
| `NSPrivacyTracking` | Khai báo tracking theo định nghĩa Apple | SDK có tracking trong bất kỳ mode nào không? |
| `NSPrivacyTrackingDomains` | Domain liên quan tracking | SDK có liên lạc với endpoint nằm ngoài khai báo không? |
| `NSPrivacyAccessedAPITypes` | Những nhóm required-reason APIs và approved reasons | Có lý do thực sự phù hợp hành vi không? |

Apple yêu cầu dùng đúng **tên key, giá trị enum và reason codes trong tài liệu chính thức**. Không đặt một lý do tùy ý rồi nghĩ Xcode sẽ chấp nhận.

### 13.2. Mẫu cấu trúc để đọc, không phải manifest đã phê duyệt

~~~text
PrivacyInfo.xcprivacy
  NSPrivacyTracking: true | false
  NSPrivacyTrackingDomains: [validated domain names]
  NSPrivacyCollectedDataTypes:
    - NSPrivacyCollectedDataType: documented category
      NSPrivacyCollectedDataTypeLinked: boolean
      NSPrivacyCollectedDataTypeTracking: boolean
      NSPrivacyCollectedDataTypePurposes: [documented purpose values]
  NSPrivacyAccessedAPITypes:
    - NSPrivacyAccessedAPIType: documented API category
      NSPrivacyAccessedAPITypeReasons: [approved reason codes]
~~~

**Đây là outline để người học hiểu cấu trúc, không phải một tệp plist hợp lệ có thể copy/paste**. Tệp thật phải được tạo trong Xcode hoặc theo định dạng property list chính xác, với các giá trị phản ánh hoạt động thật. Không được đặt tất cả là false/empty chỉ để vượt bước phát hành.

### 13.3. Xcode privacy report giúp gì?

Khi archive, Xcode có thể tổng hợp privacy manifests của app và các SDK để hỗ trợ **privacy report**. Nhóm phát triển đối chiếu báo cáo này với:

- Danh mục SDK/phiên bản thực trong archive.
- Định nghĩa data collected/linked/tracking.
- Chính sách **App Privacy details** trong App Store Connect.
- Runtime network evidence và cấu hình SDK.

**Privacy report không tự kiểm chứng độ trung thực** của vendor. SDK có thể khai báo thiếu hoặc hoạt động khác tùy mode; vẫn cần review kỹ thuật.

### 13.4. SDK nào bắt buộc có manifest và signature?

Apple có **danh sách những SDK phổ biến** phải đáp ứng yêu cầu về privacy manifest và, với các **binary dependencies** thuộc diện áp dụng, signature. Điều kiện còn phụ thuộc trường hợp submit app mới hoặc bản cập nhật **thêm một SDK nằm trong danh sách**.

Các yêu cầu về manifest, required-reason APIs và SDK signature bắt đầu được Apple thực thi cho những trường hợp áp dụng từ **1/5/2024**. Danh sách/điều kiện có thể thay đổi; **không chép một danh sách tĩnh từ năm trước rồi coi nó bao trùm bản nộp hiện tại**.

Ví dụ các họ SDK thường thấy trong tài liệu Apple gồm một số thành phần **Firebase, Flutter, React Native ecosystem, mạng/thư viện tiện ích và SDK bên thứ ba khác**. **Đây không phải lời khẳng định mọi phiên bản/kiểu đóng gói đều có điều kiện giống nhau**; luôn kiểm tra danh sách chính thức.

### 13.5. Signature không phải privacy approval

Một SDK binary có signature hợp lệ cung cấp bằng chứng **nguồn gốc/tính toàn vẹn chuỗi cung ứng theo cơ chế Apple**, ví dụ so sánh chữ ký nhà phát triển giữa những phiên bản. Điều đó **không chứng minh SDK thu thập ít dữ liệu, không theo dõi hay luôn bảo mật**.

Phải đánh giá **hai mặt riêng**:

- **Supply-chain integrity:** phiên bản, nguồn tải, signature, hash, vendor maintenance.
- **Privacy behavior:** permissions, data categories, endpoints, purposes, consent và deletion.

### 13.6. Không dùng manifest của app để khai thay required-reason API trong SDK

Theo hướng dẫn Apple, SDK bên thứ ba sử dụng một required-reason API cần khai báo **trong privacy manifest của chính SDK theo quy tắc đóng gói liên quan**; không mặc định manifest app có thể che thiếu sót của SDK.

Khi vendor binary thiếu hoặc invalid `PrivacyInfo.xcprivacy`, cách xử lý tốt là:

1. Liên hệ vendor/đọc release notes.
2. Nâng đúng phiên bản SDK đã hỗ trợ requirements.
3. Xác minh tệp nằm trong bundle/target thực.
4. Kiểm tra Xcode archive/App Store Connect validation.
5. Nếu vendor không đáp ứng, **tạm chặn hoặc thay thế SDK** thay vì thêm reason giả.

## 14. iOS: required-reason APIs, fingerprinting và ATT

### 14.1. Required-reason API là gì?

Một số APIs có thể bị lạm dụng để suy ra dấu vết thiết bị (*fingerprinting*). Apple yêu cầu app/SDK khai báo **lý do được phê duyệt** khi dùng các nhóm API này.

Ví dụ, không phải mọi truy cập thông tin thiết bị đều cùng mục đích: một app có thể cần một thông tin cho **quản lý tệp của chính app**, nhưng không được biến nó thành dữ liệu fingerprint dùng để theo dõi trái chính sách.

**Không bịa reason code** chỉ vì compiler hoặc App Store Connect báo lỗi; phải tra **danh sách API categories và approved reasons hiện hành** trong tài liệu Apple.

### 14.2. Required-reason APIs khác ATT

| Cơ chế | Trả lời câu hỏi | Không thay thế |
| --- | --- | --- |
| **Usage description** | Vì sao app xin camera/micro/location? | Privacy label, tracking consent |
| **Privacy manifest** | App/SDK khai báo dữ liệu, tracking và API reasons nào? | Runtime denial, hành vi đã được xác minh |
| **Required-reason API declaration** | API nhạy cảm với fingerprinting được dùng cho approved reason nào? | Permission để theo dõi |
| **ATT** | Người dùng cho phép tracking xuyên app/website theo định nghĩa Apple không? | Quyền camera/location hay lý do của required-reason API |
| **App Store App Privacy** | Thông tin minh bạch về dữ liệu app/SDK thu thập/sử dụng | Sự tuân thủ kỹ thuật thực tế |

### 14.3. Khi nào ATT liên quan?

Apple định nghĩa tracking bằng những trường hợp liên kết dữ liệu người dùng/thiết bị từ app với dữ liệu ở **ứng dụng, website hoặc nguồn khác do công ty khác sở hữu** cho mục đích quảng cáo/đo lường, hoặc chia sẻ dữ liệu trong những trường hợp được định nghĩa.

Nếu SDK-D thực hiện hành vi thuộc phạm vi tracking đó, cần xem xét **ATT permission** và chính sách tương ứng, ngay cả khi SDK không yêu cầu camera/micro/location. Một SDK analytics chỉ dùng những dữ liệu phù hợp **không tracking** không tự động phải hiện ATT chỉ vì tên “analytics”.

### 14.4. ATT bị từ chối không thể bị lách

- Nếu người dùng không cho phép tracking, không được chuyển sang **hashed email, số điện thoại, IP/device fingerprint** để đạt cùng mục đích tracking bị từ chối.
- Không được cố ép người dùng đồng ý tracking bằng cách chặn chức năng không liên quan trái với App Review policy.
- **Consent banner của website** hoặc lựa chọn trong app không tự thay ATT khi Apple yêu cầu hệ thống permission này.
- Fingerprinting bị cấm theo chính sách Apple **không trở nên hợp lệ chỉ vì người dùng cho phép ATT**.

### 14.5. Ví dụ kiểm tra ATT authorization status

~~~swift
import AppTrackingTransparency

func trackingAuthorized() -> Bool {
    ATTrackingManager.trackingAuthorizationStatus
        == .authorized
}
~~~

Đoạn code chỉ **đọc trạng thái hệ thống**, không tự xin permission hoặc chứng minh SDK đang tuân thủ. Khi thật sự cần request, app phải dùng API `requestTrackingAuthorization` với `NSUserTrackingUsageDescription`, điều phối prompt phù hợp lifecycle và tôn trọng trạng thái từ chối/hạn chế.

**Không khởi tạo SDK tracking trước rồi mới đọc trạng thái** nếu SDK đã có thể gửi dữ liệu trong initializer. Nếu SDK cần cho một tính năng không tracking, xem nó có **chế độ privacy-safe** và khả năng disable hoàn toàn đường tracking trước initialization hay không.

### 14.6. Không chỉ xét IDFA

ATT và chính sách tracking không thể bị rút gọn thành “SDK có gọi IDFA không?”. Nếu SDK dùng **identifier khác để liên kết dữ liệu xuyên app/company cho mục đích thuộc định nghĩa tracking**, vẫn có thể nằm trong phạm vi chính sách. Cần xem **mục đích và đường liên kết**, không chỉ một API getter.

### 14.7. App Privacy labels vẫn cần dữ liệu từ SDK

Chủ ứng dụng cần biết dữ liệu các SDK thu thập, dữ liệu liên kết với người dùng, dữ liệu dùng để tracking và mục đích tương ứng, để khai báo App Store App Privacy chính xác. **Privacy manifest giúp tổng hợp thông tin, nhưng không miễn trách nhiệm xác minh và duy trì label** khi thêm SDK/version/config mới.

## 15. Chặn luồng dữ liệu trước khi SDK được khởi tạo

Một lỗi rất dễ gặp:

~~~text
App start
  -> initialize analytics/attribution SDK
  -> SDK gửi installation ID / startup event
  -> 2 giây sau app hiển thị màn consent
~~~

Nếu sản phẩm yêu cầu **chỉ được thu thập sau khi người dùng cho phép**, chuỗi trên đã vi phạm contract kỹ thuật vì **dữ liệu có thể rời thiết bị trước khi người dùng chọn**.

### 15.1. Sơ đồ khởi tạo theo quyền và mục đích

~~~mermaid
flowchart TD
    START["App start"] --> BASE["Khởi tạo thành phần thiết yếu ít dữ liệu"]
    BASE --> PREF["Đọc lựa chọn privacy / feature flags"]
    PREF --> GATE{"Tính năng SDK có hợp lệ trong context hiện tại?"}
    GATE -->|Không| OFF["SDK chưa khởi tạo / disabled; dùng fallback"]
    GATE -->|Có| PERM{"Có cần OS permission?"}
    PERM -->|Có, chưa được cấp| ASK["Giải thích khi user chọn tính năng"]
    ASK --> RESP{"Allow?"}
    RESP -->|Không| OFF
    RESP -->|Có| INIT["Khởi tạo SDK mode đã duyệt"]
    PERM -->|Không| INIT
    INIT --> SEND["Chỉ gửi payload thuộc allowlist"]
    SEND --> OBS["Audit network / telemetry"]
    PREF --> CHANGE["User thay đổi lựa chọn"]
    CHANGE --> PREF
~~~

“Có hợp lệ” ở đây là kết quả kết hợp **mục đích nghiệp vụ, cấu hình privacy, consent/other lawful basis khi áp dụng, ATT, SDK capability và điều kiện OS**, không phải chỉ một Boolean cameraGranted.

### 15.2. Phân biệt ba cổng kiểm soát

| Gate | Ví dụ | Nếu không qua |
| --- | --- | --- |
| **Feature gate** | App bản cho kỹ thuật viên không có quảng cáo | SDK quảng cáo không được đưa vào build hoặc không chạy |
| **OS permission gate** | CAMERA cho QR hoặc LOCATION cho định vị | Không gọi APIs cần quyền; có fallback |
| **Privacy purpose/consent gate** | Analytics tùy chọn, tracking cần ATT nếu thuộc phạm vi | Không thu thập/truyền dữ liệu cho mục đích bị từ chối |

Ba gate **không thay thế nhau**. Cấp CAMERA không hợp pháp hóa tracking; ATT được cấp cũng không làm SDK tự có quyền truy cập vị trí chính xác.

### 15.3. Wrapper giảm truy cập SDK trực tiếp từ toàn bộ app

Ví dụ Kotlin dùng một interface thay vì cho mọi màn hình gọi một SDK bên thứ ba:

~~~kotlin
sealed interface TelemetryEvent {
    data object InspectionCompleted : TelemetryEvent
    data object OpenedHelp : TelemetryEvent
}

interface OptionalTelemetry {
    suspend fun configure(enabled: Boolean)
    fun track(event: TelemetryEvent)
}

interface VendorTelemetryPort {
    fun startWithoutPersonalIdentifiers()
    fun submit(name: String)
    fun stopCollection()
}

class GatedTelemetry(
    private val vendorFactory: () -> VendorTelemetryPort
) : OptionalTelemetry {
    private var vendor: VendorTelemetryPort? = null
    private var approved = false

    override suspend fun configure(enabled: Boolean) {
        approved = enabled
        if (!enabled) {
            vendor?.stopCollection()
            return
        }
        if (vendor == null) {
            vendor = vendorFactory().also {
                it.startWithoutPersonalIdentifiers()
            }
        }
    }

    override fun track(event: TelemetryEvent) {
        if (!approved) return
        val allowedName = when (event) {
            TelemetryEvent.InspectionCompleted ->
                "inspection_completed"
            TelemetryEvent.OpenedHelp ->
                "help_opened"
        }
        vendor?.submit(allowedName)
    }
}
~~~

Đây là **mẫu kiến trúc có chủ đích**, không phải implementation đầy đủ cho production:

- Chưa xử lý **thread safety** nếu configure/track có thể gọi từ nhiều threads. Cần bảo vệ state bằng mutex/actor hoặc dispatcher confinement thích hợp.
- `startWithoutPersonalIdentifiers()` và `stopCollection()` là **contract do đội viết**, **không khẳng định SDK thật có APIs như vậy**.
- Phải kiểm tra liệu SDK có gửi gì **ngay trong constructor/static initialization** trước khi port kiểm soát được hay không.
- Khi user rút consent, cần xem **SDK có flush queue cũ, dừng network và xóa server-side data hay không**, không tự tin chỉ vì gọi stopCollection.
- Nếu app cần nhận analytics event offline, không tự lưu hàng đợi tracking vượt consent.

### 15.4. Tương đương trên iOS

Trên iOS, có thể bọc SDK vào một **service/coordinator** với API tối giản, quyết định cho phép trước khi tạo SDK client hoặc trước khi gọi activate. Một Swift actor có thể giúp quản lý truy cập đồng thời tới state **trong process**, nhưng không thay cách lưu user preference có bảo vệ, không tự chặn được static initializer của framework và không bảo đảm xử lý preference change khi process đã chết.

### 15.5. Khi SDK tự chạy từ initializer

Một số SDK có thể khởi tạo bằng:

- Android `ContentProvider` / initializer do thư viện thêm.
- Android `Application.onCreate()` integration.
- iOS startup hooks, Objective-C loading, framework/plugin initialization.
- JavaScript được WebView tải tự động.

Nếu SDK có hành vi đó, **đọc consent trong Activity hoặc SwiftUI View có thể là quá muộn**. Cần:

1. Xem tài liệu disable auto-initialization của nhà cung cấp.
2. Kiểm tra merged manifest/binary/framework.
3. Dùng cách tích hợp lazy phù hợp hoặc loại bỏ SDK.
4. Chạy **cold-start test trước mọi user interaction**.
5. Nếu không thể kiểm soát collection theo yêu cầu, **không phê duyệt tích hợp**.

### 15.6. Opt-out và rút lựa chọn

“Đã tắt SDK” cần kiểm chứng ba tầng:

| Tầng | Kiểm tra |
| --- | --- |
| Tại client | Không khởi tạo mới; không gọi track; không lưu event sai policy |
| Trong SDK | Bộ đệm/queue cũ có bị flush? SDK có ID hoặc cache cần reset? |
| Tại vendor | Có cơ chế xóa dữ liệu đã thu thập, thời gian xử lý, subprocessor và log retention? |

Tắt collection trong tương lai **không tự động xóa mọi dữ liệu đã gửi**. Quy trình xóa phải được thiết kế qua các nguồn lưu, tuân thủ luật, policy và những ngoại lệ retention hợp lệ khi áp dụng.

## 16. Data minimization trong API gọi SDK

### 16.1. Tạo allowlist cho event schema

Thay vì truyền một object domain thô:

~~~kotlin
// Tránh lạm dụng:
// sdk.track("inspection_completed", inspection.toMap())
~~~

hãy dùng **event contract chỉ chứa những trường đã duyệt**:

~~~kotlin
data class InspectionCompletedMetric(
    val formType: String,
    val durationBucket: String,
    val appVersion: String
)

fun toApprovedProperties(
    metric: InspectionCompletedMetric
): Map<String, String> = mapOf(
    "form_type" to metric.formType,
    "duration_bucket" to metric.durationBucket,
    "app_version" to metric.appVersion
)
~~~

Ngay cả ba trường này cũng phải kiểm soát giá trị:

- `formType` nên thuộc danh sách loại phiếu chung, không phải tên khách hàng.
- `durationBucket` là một khoảng, không phải timestamp chính xác.
- `appVersion` là thông tin kỹ thuật cần thiết, không kết hợp với ID ổn định để theo dõi ngoài mục đích.

### 16.2. Không đính kèm dữ liệu nhạy cảm vào crash report

Tránh custom keys/breadcrumbs chứa:

- Authorization header, access/refresh tokens.
- Toàn bộ URL có query chứa token hoặc email.
- Nội dung ghi chú, ảnh, form fields, GPS chính xác.
- ID tenant/account dạng thô nếu không cần.
- Session state hoặc secret trong exception message.

Crash stack và log có thể vô tình chứa đường dẫn, chuỗi từ exception hoặc network payload. Cần **redaction trước khi SDK nhận**, thay vì nghĩ vendor sẽ tự lọc chính xác dữ liệu tùy biến của app.

### 16.3. Minimize ở nguồn tốt hơn sửa sau khi gửi

~~~text
Domain data -> Event allowlist -> SDK adapter -> Vendor
               [minimize]
~~~

tốt hơn:

~~~text
Domain data -> Vendor -> hy vọng vendor xóa field nhạy cảm
~~~

Khi dữ liệu đã ra khỏi thiết bị, app thường không thể tự rút lại ngay. **Không thu thập ngay từ đầu** là biện pháp mạnh nhất cho dữ liệu không cần thiết.

### 16.4. Hạn chế định danh bền vững

Nếu chỉ đo số lần hoàn tất, một identifier theo người dùng có thể không cần thiết. Nếu SDK sinh **installation ID** hoặc dùng device fingerprint:

- Hỏi có chế độ **anonymous/aggregate** không.
- Xác định ID sống qua reinstall/account switch hay không.
- Xem ID có được dùng liên kết xuyên app/vendor hay không.
- Kiểm tra cách reset/xóa ID và ảnh hưởng tới khai báo tracking.

Đặt tên biến `anonymousId` không tự làm nó vô danh; khả năng **liên kết trở lại một người/thiết bị** mới là yếu tố cần xem.

## 17. Quan sát network và hành vi SDK khi chạy

Static review giúp phát hiện khả năng; **dynamic review** giúp kiểm tra phần hành vi thực tế của một build/cấu hình.

### 17.1. Chuẩn bị môi trường kiểm thử riêng tư

- Sử dụng tài khoản **synthetic/test**, không dùng tài khoản khách hàng thật.
- Ảnh, ghi chú, vị trí và email trong test đều là dữ liệu giả.
- Chỉ dùng proxy/network instrumentation **được tổ chức cho phép**, không vượt các cơ chế bảo vệ TLS/certificate pinning một cách tùy tiện.
- Log được giữ trong phạm vi test, có retention và quyền truy cập rõ.
- Đánh dấu variant, SDK version, device/OS version và feature flag khi ghi kết quả.

Không tải trace chứa token/PII thật lên công cụ công cộng chỉ để cho người khác phân tích.

### 17.2. Test theo mốc thời gian

| Mốc | Hoạt động | Điều cần quan sát |
| --- | --- | --- |
| **T0 — Cold start** | App mở, chưa tương tác | SDK nào gọi network trước consent? |
| **T1 — Chưa cấp quyền** | Không dùng camera/location | Có unexpected sensor access/traffic không? |
| **T2 — Deny permission** | Từ chối camera/location | Có fallback, không crash, không retry prompt vô hạn? |
| **T3 — Allow feature** | Dùng QR/map | Payload nào rời thiết bị, tới endpoint nào? |
| **T4 — Opt out telemetry** | Tắt analytics/tracking theo UX | Có tiếp tục gửi event hoặc flush queue cũ? |
| **T5 — Background** | App chuyển nền, process bị dừng | SDK có tự mở vị trí/gửi dữ liệu ngoài policy? |
| **T6 — Logout** | Đổi account A sang B | SDK có giữ ID/session data A trong event B? |
| **T7 — Restart** | Mở lại app sau process death | Consent/permission choice được thực thi trước init? |

### 17.3. Một phép đo có hai loại bằng chứng

**Static evidence:**

~~~text
Merged manifest:
  ACCESS_FINE_LOCATION xuất phát từ SDK-C

Vendor docs:
  SDK-C có optional telemetry và location module
~~~

**Runtime evidence:**

~~~text
Cold start, map disabled:
  Không thấy location permission prompt
  Không thấy location API call trong test setup

Map enabled:
  User bấm định vị -> hệ thống xin quyền
  SDK-C giao tiếp với endpoint X (cần phân loại payload)
~~~

Đừng từ **“không thấy network trong một test”** suy ra **“SDK không bao giờ truyền dữ liệu”**. Có thể SDK đợi thời gian, chỉ gửi khi batch đầy, chỉ chạy trong release, chỉ bật theo remote config hoặc có logic ở background.

### 17.4. Quan sát metadata khác với đọc payload

Một network capture có thể cho:

- Domain/IP, thời điểm, số request, TLS details.
- Kích thước và tần suất gửi.
- Payload nếu có instrumentation hợp lệ và cấu hình kiểm thử được cho phép.

Nhưng domain/IP **không tự cho biết chính xác loại dữ liệu trong payload**. TLS và encryption không nên bị vô hiệu hóa trên bản release để tiện kiểm toán. Nếu payload không xem được, kết hợp **test SDK APIs, debug hooks được hỗ trợ, vendor documentation/contract, server logs synthetic và source review**.

### 17.5. Thiết kế bảng bằng chứng có thể kiểm tra lại

| Assertion | Bằng chứng | Phạm vi | Độ tin cậy |
| --- | --- | --- | --- |
| SDK-A không gửi QR frame | Source/vendor doc + runtime test | Android release 2.3, SDK-A vX | Có điều kiện theo version |
| SDK-B không nhận token | Event allowlist + sanitizer test | Android/iOS | Có thể kiểm tự động |
| SDK-C chỉ xin GPS khi bấm định vị | UI permission test + OS logs | iOS/Android mục tiêu | Phụ thuộc OS |
| SDK-D không chạy trước consent | Cold-start traces + init review | Release build | Cần regression test mỗi upgrade |

**Một assertion thiếu version, build và test condition không phải bằng chứng mạnh** cho quyết định release.

## 18. Đánh giá nhà cung cấp SDK và hợp đồng dữ liệu

### 18.1. Bộ câu hỏi tối thiểu gửi vendor

**Về dữ liệu:**

1. SDK tự động thu thập những trường nào khi vừa khởi tạo?
2. Những trường nào chỉ được thu thập khi app gọi một API cụ thể?
3. Có identifiers ổn định không? Chúng sống qua reinstall, reset hoặc chuyển account như thế nào?
4. SDK có xử lý **email, GPS, contact, content, image, crash logs, metadata network, IP** không?
5. Có dùng dữ liệu cho mục đích ngoài chức năng mà app tích hợp không?
6. Có chia sẻ cho subprocessor hoặc affiliate nào không?
7. Tên những network domains/regions thực tế là gì?
8. Dữ liệu được lưu bao lâu, sao lưu/logging thế nào và xóa ra sao?

**Về quyền và cấu hình:**

1. Quyền OS/capability nào SDK thêm vào app?
2. Có thể chạy **không có permission** hoặc trong chế độ limited không?
3. Có thể chặn initialization **trước consent**?
4. Khi người dùng opt out, **network requests, buffered events, installation ID** được xử lý thế nào?
5. Có thể vô hiệu hóa quảng cáo/tracking nhưng vẫn sử dụng chức năng thiết yếu không?
6. Có runtime configuration khác nhau giữa debug và release không?
7. Có tính năng dynamic/remote config có thể bật collection mà app không phát hành lại không?

**Về chuỗi cung ứng và vận hành:**

1. SDK hiện còn được bảo trì? Có release notes và security fixes?
2. Artifact đến từ nguồn nào, checksum/signature nào có thể kiểm tra?
3. Có SBOM, dependency list, danh sách native binaries?
4. Có tài liệu Google Play data handling và Apple privacy manifest đáp ứng yêu cầu?
5. Có quy trình thông báo thay đổi data practices và security incidents?
6. Có kênh hỗ trợ để xác minh câu hỏi hay lỗi của chính phiên bản app đang dùng?

### 18.2. Lập chứng cứ, không chỉ ghi “Vendor xác nhận”

Một xác nhận nên có:

~~~text
Assertion:
  SDK-B không nhận email, token hay note body.

Version/scope:
  Android SDK-B 4.x + iOS SDK-B 7.x, release candidate.

Evidence:
  - Vendor data handling documentation revision R.
  - App SDK adapter allowlist review.
  - Runtime network test với synthetic account.
  - Unit test redaction cho crash custom keys.

Owner/date:
  Mobile lead + privacy owner, ngày review.

Follow-up:
  Revalidate khi upgrade, bật logs mới hoặc đổi config.
~~~

Không sử dụng từ “certified” nếu bản chất chỉ là review nội bộ hoặc vendor tự khẳng định.

### 18.3. Hợp đồng và bảo vệ dữ liệu

Tùy loại dữ liệu, đối tượng, mục đích và **pháp luật áp dụng**, các chủ thể có thể cần thỏa thuận xử lý dữ liệu, điều khoản bảo mật, xử lý subprocessor, kiểm soát chuyển dữ liệu, yêu cầu xóa và thông báo sự cố.

Vai trò “controller/processor” hoặc thuật ngữ tương đương **không chỉ suy ra từ việc SDK là bên thứ ba**. Cần đánh giá thực chất mục đích và quyền quyết định xử lý của mỗi bên, cùng tư vấn pháp lý khi cần.

### 18.4. Chính sách dành cho trẻ em hoặc nhóm dữ liệu nhạy cảm

Nếu app hướng tới trẻ em, y tế, tài chính hoặc xử lý các loại dữ liệu đặc biệt:

- Có thể có **hạn chế khác, nghiêm ngặt hơn** về quảng cáo/SDK/consent.
- Không mặc định một SDK marketing được phép chạy vì các ứng dụng khác vẫn dùng.
- Chỉ thu thập dữ liệu cần thiết cho chức năng và chính sách đã phê duyệt.
- Phải đánh giá riêng Google Play/Apple rules cũng như luật áp dụng cho thị trường phân phối.

Không dùng một checklist chung của app bình thường để phê duyệt tự động mọi use case nhạy cảm.

### 18.5. Khi vendor không cung cấp câu trả lời

Một kết quả kỹ thuật trung thực:

~~~text
Data recipients: UNKNOWN
Retention: UNKNOWN
Startup behavior: UNVERIFIED
Permission changes: OBSERVED
Decision: BLOCKED UNTIL EVIDENCE
~~~

**Không biến UNKNOWN thành NO** trong privacy form hay đánh giá rủi ro. Có thể thay SDK bằng API nền tảng/giải pháp in-house ít quyền hơn hoặc bỏ tính năng không thiết yếu.

## 19. Consent, transparency và các loại quyết định privacy

### 19.1. Một UI consent không thay thế toàn bộ trách nhiệm

Một banner “Bằng cách sử dụng app, bạn đồng ý mọi thứ” không làm hợp lệ dữ liệu SDK thu thập trước khi người dùng được chọn, không thay hệ thống permission của OS, và không thay được yêu cầu từ Apple/Google Play hoặc pháp luật áp dụng.

Cần phân biệt:

1. **OS permission:** khả năng truy cập camera, location, microphone...
2. **In-app choice/consent:** lựa chọn cho một mục đích cụ thể như analytics tùy chọn.
3. **ATT authorization:** cơ chế Apple cho tracking thuộc phạm vi quy định.
4. **Disclosures/labels/privacy policy:** minh bạch về thực hành dữ liệu, không phải một tín hiệu runtime để tự bật SDK.
5. **Legal basis và nghĩa vụ luật:** phụ thuộc khu vực, mục đích và dữ liệu, không luôn tương đương consent.

### 19.2. Thiết kế trạng thái lựa chọn rõ ràng

~~~text
Preference for optional analytics:
  UNKNOWN       - user chưa chọn
  ALLOWED       - user chọn bật trong phạm vi hợp lệ
  DENIED        - user từ chối
  REVOKED       - user đã rút lựa chọn trước đó
~~~

Không nên tự map UNKNOWN → ALLOWED vì “chưa ai bấm từ chối”. Với SDK thiết yếu phục vụ app functionality, cơ sở xử lý có thể khác; cần **phân loại mục đích**, không biến mọi telemetry thành một checkbox marketing duy nhất.

### 19.3. Rút consent không phải chỉ xóa checkbox

Khi user thay đổi từ ALLOWED sang REVOKED:

- Dừng collection tương ứng theo phạm vi lựa chọn.
- Xử lý các SDK buffered events đang chờ.
- Đánh giá có cần reset identifier hay xóa cache local.
- Nếu áp dụng, cung cấp yêu cầu **xóa dữ liệu đã gửi tới vendor**.
- Tôn trọng quyết định sau process restart và account switch.
- Xác minh App Privacy/Data safety vẫn phản ánh thực hành có thể xảy ra trong app theo định nghĩa từng nền tảng.

Không dùng preference của account A cho account B khi lựa chọn mang tính per-account; ngược lại, một permission OS cấp per-app cần được kiểm tra theo phạm vi của OS. **Các scope này có thể khác nhau**.

### 19.4. Privacy by design không chỉ ở màn onboarding

Người dùng có thể thay đổi lựa chọn trong Settings sau 3 tháng. SDK có thể thêm hành vi do update app sau 6 tháng. Vì vậy:

- Có **nguồn sự thật** cho privacy configuration.
- Cho user xem/điều chỉnh khi chính sách và tính năng cho phép.
- Có đường khởi tạo SDK phù hợp ở cold start.
- Kiểm tra khi feature flag và user choice thay đổi.
- Ghi nhận audit không chứa secrets/PII không cần thiết.

## 20. Đánh giá rủi ro và quyết định dùng SDK

### 20.1. Định nghĩa mức độ rủi ro

Để sắp thứ tự review, có thể dùng một **mô hình chấm điểm giả định**:

\[
R = I \times P \times E
\]

Trong đó:

- **I – Impact (1–5):** tác động nếu dữ liệu sai phạm/rò rỉ/bị sử dụng sai.
- **P – Probability (1–5):** xác suất xảy ra theo bằng chứng, cấu hình và lịch sử.
- **E – Exposure (1–5):** phạm vi dữ liệu, số người dùng, thời gian và đường thu thập.

Điểm \(R\) từ **1 đến 125** chỉ để **ưu tiên phân tích**, **không phải thước đo pháp lý hay xác nhận compliance**. Một SDK thiếu minh bạch dữ liệu có thể bị **Blocked** bất kể điểm số ước lượng.

### 20.2. Chấm điểm giả định cho Field Inspection

| SDK giả định | I | P | E | R | Hướng xử lý |
| --- | ---: | ---: | ---: | ---: | --- |
| SDK-A ScanKit | 3 | 2 | 2 | **12** | Kiểm tra ảnh/frame có ra network không |
| SDK-B CrashMetric | 4 | 3 | 3 | **36** | Bắt buộc test redaction và vendor retention |
| SDK-C MapView | 4 | 3 | 4 | **48** | Minimize GPS, delayed init, optional telemetry |
| SDK-D Attribution | 5 | 4 | 5 | **100** | Block cho tới khi tracking/consent/policy được giải quyết |

Đây là **dữ kiện minh họa** để người học tập đánh giá, không phải điểm rủi ro được xác minh của sản phẩm/SDK có thật.

### 20.3. Quyết định nên có nhiều trạng thái

| Trạng thái review | Điều kiện | Có phát hành? |
| --- | --- | --- |
| **Approved** | Bằng chứng đầy đủ, quyền tối thiểu, data flow/UX/labels phù hợp | Có, theo scope đã duyệt |
| **Conditional** | Cần chứng minh một số điều trước release | Chỉ khi conditions được hoàn tất hoặc scope giảm |
| **Blocked** | Thiếu bằng chứng nghiêm trọng, hành vi không cho phép hoặc vendor không đáp ứng | Không |
| **Remove/Replace** | SDK không còn cần hoặc có phương án ít rủi ro hơn | Gỡ và xác minh artifact cuối |
| **Review again** | SDK đổi phiên bản/cấu hình/thực hành dữ liệu | Chưa kế thừa tự động phê duyệt cũ |

### 20.4. Chọn không dùng SDK cũng là quyết định kỹ thuật

Ví dụ, thay SDK-C chỉ để **hiển thị bản đồ tĩnh** bằng một tính năng khác ít dữ liệu hơn có thể loại nhu cầu GPS. Hoặc chỉ đo **số lượt mở màn hình** bằng logging aggregate trên backend của sản phẩm thay vì một SDK attribution đầy đủ.

Phương án thay thế cũng phải được đánh giá quyền/dữ liệu; **“in-house” không tự đồng nghĩa an toàn**.

## 21. Kiểm soát thay đổi SDK qua code review và CI

### 21.1. Những thay đổi phải kích hoạt review

Một PR cần review privacy nếu:

- Thêm hoặc nâng/giảm version của SDK.
- Thay đổi dependency transitive.
- Thay đổi Android merged permissions, services, providers.
- Thay đổi iOS frameworks, `PrivacyInfo.xcprivacy` hoặc purpose strings.
- Bật tính năng SDK trước đây tắt qua remote config.
- Bổ sung event properties, custom crash keys, user identifiers.
- Thay đổi endpoint, vendor, data retention, tracking behavior.
- Thêm account switching, background location, image/contacts access.

**Không chỉ review khi thêm dòng implementation/Package dependency.** Một dòng code bật “collect user profile” trong SDK hiện có cũng có thể thay đổi đáng kể thực hành dữ liệu.

### 21.2. Các artifact có thể đưa vào CI

~~~text
Android release candidate:
  resolved-dependencies-report
  merged-manifest-report
  permission baseline diff
  manifest component diff
  privacy event-schema allowlist test

iOS release candidate:
  resolved package/framework inventory
  archive linked/embedded binaries report
  PrivacyInfo.xcprivacy presence/validity check
  privacy report review
  required-reason / SDK signature validation

Cross-platform:
  vendor inventory version
  consent gate test results
  network evidence with synthetic data
  Google Play/App Store disclosure review record
~~~

Không cần tạo tất cả bằng tay mỗi release; nhiều bước có thể script. Tuy nhiên **CI không tự suy ra mục đích pháp lý của việc xử lý dữ liệu** từ bytecode. Review của con người vẫn quan trọng.

### 21.3. Một policy CI có thể kiểm thử

~~~text
IF a new Android dangerous permission appears:
    FAIL privacy review gate until owner and purpose approved.

IF an SDK dependency or linked binary changes:
    REQUIRE inventory diff and data-practice review.

IF a new analytics field appears:
    REQUIRE allowlist/schema test and privacy approval.

IF an iOS listed SDK lacks required manifest/signature:
    BLOCK release and investigate.

IF SDK sends optional telemetry before the required gate:
    BLOCK release even if privacy form is filled.
~~~

Đây là **pseudocode của quy tắc tổ chức**, không phải policy file của Gradle/Xcode. Một mức quyền mới trong merged manifest là **điểm cần điều tra**, không tự động chứng minh có hành vi sai phạm; CI yêu cầu có **quyết định và bằng chứng** trước khi cho phép.

### 21.4. Lưu quyết định theo phiên bản

~~~text
SDK-B CrashMetric
  reviewed-version: 4.x / 7.x
  platform-targets: Android release, iOS main app
  allowed-fields: stack class, app version, crash time bucket
  forbidden-fields: token, note content, precise GPS
  initialization: after approved configuration
  pending-tests: 0
  review-owner: privacy + mobile lead
  effective-build: release candidate hash
~~~

**Không coi kết quả Approved của SDK v4 áp dụng vô điều kiện cho v5.** Bản update có thể thêm quyền, modules hoặc network destinations mà tên SDK vẫn giữ nguyên.

## 22. Ứng phó khi phát hiện SDK thu thập sai phạm vi

### 22.1. Tình huống mẫu

Sau khi bật crash SDK, test phát hiện một breadcrumb chứa **access token trong URL**. SDK có thể đã gửi thông tin đó tới endpoint của vendor.

Quy trình phản ứng:

1. **Khoanh vùng:** build nào, SDK version nào, nền tảng nào, điều kiện kích hoạt nào.
2. **Chặn phát sinh thêm:** loại log URL, tắt SDK/mode liên quan hoặc rollback feature flag nếu đủ an toàn.
3. **Bảo vệ bí mật:** đánh giá token còn hiệu lực, có cần revoke/rotate.
4. **Xác định dữ liệu đã gửi:** phạm vi, thời gian, vendor/project/tenant liên quan.
5. **Liên hệ vendor và nhóm bảo mật/pháp chế** để xử lý retention, xóa, sự cố và nghĩa vụ thông báo khi áp dụng.
6. **Sửa gốc:** sanitizer/allowlist; không chỉ xóa bản ghi test.
7. **Thêm regression test:** token marker giả không xuất hiện trong payload/log.
8. **Rà soát khai báo và tài liệu người dùng** nếu hành vi thực tế khác thông tin đã công bố.

### 22.2. Không làm những điều này

- Không paste token thật vào issue tracker hoặc chat public.
- Không tải raw crash dump có PII lên những công cụ không được phê duyệt.
- Không giả định vendor có thể xóa dữ liệu ngay chỉ vì client gọi “disable”.
- Không gỡ SDK rồi bỏ qua dữ liệu đã gửi và quy trình xử lý sự cố.
- Không thay disclosure thành thông tin sai để khớp UI thay vì sửa code/đường dữ liệu.

### 22.3. Incident review phải dẫn tới một guard lâu dài

Ví dụ lỗi lộ token qua URL:

~~~text
Root cause:
  Network logging middleware ghi nguyên query parameter.

Fix:
  Redact headers/query allowlist trước crash breadcrumb.

Prevention:
  Test log filter với synthetic-secret markers;
  không gửi full URL ngoài nhu cầu;
  review mỗi lần nâng SDK.
~~~

Không tuyên bố công cụ quan sát mạng đã khắc phục lỗi; nó chỉ giúp **phát hiện**, còn code và chính sách vận hành mới thay đổi hành vi.

## 23. Ca thực hành: ra quyết định cho bốn SDK trong Field Inspection

Đây là một **bộ dữ kiện giả định** sau đợt thử nghiệm với tài khoản synthetic. Không được dùng kết quả này để suy ra thực hành của bất kỳ SDK thương mại nào có tên gần giống.

### 23.1. Bằng chứng thu thập được

| SDK | Kiểm tra static | Kiểm tra runtime giả định | Vấn đề |
| --- | --- | --- | --- |
| **A ScanKit** | Android CAMERA; iOS camera purpose string | Chỉ camera khi bấm quét; không thấy request từ scanner trong 8 kịch bản test; vendor xác nhận xử lý frame local | Cần kiểm thử lại khi nâng SDK |
| **B CrashMetric** | Không yêu cầu sensor; có INTERNET | Gửi crash report và **breadcrumb chứa URL có access token giả** | Payload bị lộ thông tin không cần thiết |
| **C MapView** | Android thêm FINE_LOCATION; iOS location usage string | Tính năng chỉ dùng map tĩnh nhưng SDK khởi tạo location helper khi mở app | Quyền quá rộng và init quá sớm |
| **D Attribution** | Không cần CAMERA/GPS; có identifier module | Gửi một ID ổn định ngay sau cold start trước khi privacy choice | Thiếu kiểm soát pre-consent |

### 23.2. Phân tích SDK-A

**Giá trị:** đọc QR, phù hợp nghiệp vụ kiểm tra thiết bị.

**Rủi ro còn lại:** code mới/version mới có thể bật telemetry. Camera frame có thể chứa khuôn mặt, bảng tên hoặc dữ liệu nhạy cảm ngoài nội dung QR.

**Điều kiện phê duyệt:**

- Chỉ xin CAMERA lúc user bấm quét.
- Fallback cho nhập mã thủ công.
- Hạn chế lưu frame; không truyền ảnh nếu không cần.
- Verify runtime network + vendor data policy ở build cuối.
- Kiểm thử Android/iOS khi deny permission và khi app background.

**Quyết định minh họa:** **Conditional → Approved** sau khi tất cả conditions có evidence. Không kết luận “không thu thập dữ liệu” chỉ vì một lần test không thấy request.

### 23.3. Phân tích SDK-B

**Giá trị:** phát hiện crash từ thiết bị người dùng.

**Vấn đề:** breadcrumb chứa access token giả chứng minh app đã đưa một trường không cần thiết tới đường crash logging. Nếu dữ liệu thật đã gửi, phải theo incident process.

**Khắc phục:**

1. Redact URL query/Authorization trước khi tạo breadcrumb.
2. Test với synthetic token marker.
3. Kiểm tra custom keys, exception messages, user identifiers.
4. Kiểm chứng cấu hình retention/delete với vendor.
5. Rà soát release đã bị ảnh hưởng và xử lý sự cố theo policy.

**Quyết định minh họa:** **Blocked cho tới khi lỗi được sửa và test PASS**. Không nên chấp nhận chỉ bằng một privacy form đúng chữ.

### 23.4. Phân tích SDK-C

**Giá trị:** hiển thị bản đồ và gợi ý địa điểm.

**Vấn đề:** app chỉ cần map tĩnh nhưng FINE_LOCATION xuất hiện trong merged manifest và helper khởi tạo quá sớm.

**Các lựa chọn:**

- Loại permission không cần thiết **sau khi xác minh map vẫn hoạt động**.
- Dùng API bản đồ không cần định vị.
- Chỉ khởi tạo location module sau user action.
- Nếu user muốn “vị trí của tôi”, hỏi **coarse/approximate** khi đủ và có fallback.
- Đo network telemetry trước/sau mở bản đồ.

**Quyết định minh họa:** **Conditional**. Nếu vendor không hỗ trợ không-location mode theo yêu cầu, **Replace/Remove**.

### 23.5. Phân tích SDK-D

**Giá trị:** marketing attribution, không phải chức năng cốt lõi của ứng dụng kỹ thuật viên.

**Vấn đề:** gửi identifier trước khi privacy choice; mục đích xử lý và tracking chưa được chứng minh.

**Điều kiện trước khi xem xét:**

- Chứng minh có business need thật sự; nếu không, bỏ SDK.
- Phân tích tracking theo **định nghĩa Apple/Google Play**, không chỉ IDFA.
- Thiết kế ATT và các lựa chọn/điều kiện phù hợp khi cần.
- Chứng minh không có network collection trước gate.
- Xác minh opt-out, deletion, data retention, subprocessor và release manifest.

**Quyết định minh họa:** **Blocked/Remove** trước phiên bản phát hành này. Không dùng một modal consent sau startup để biện hộ cho dữ liệu đã được gửi sớm hơn.

### 23.6. Decision record cuối đợt review

~~~text
Product: Field Inspection
Build: 2.3.0-rc1 (hypothetical)
Scope: Android release + iOS production target

SDK-A:
  CONDITIONAL -> APPROVED only after QA evidence

SDK-B:
  BLOCKED: breadcrumb token marker found

SDK-C:
  CONDITIONAL: remove unnecessary location access
               and gate initialization

SDK-D:
  BLOCKED/REMOVE: pre-choice stable identifier request

Release decision:
  NOT APPROVED until SDK-B issue resolved and
  required SDK-C conditions demonstrated.
~~~

**Một kết quả không phát hành là kết quả đánh giá kỹ thuật hợp lệ**, không phải thất bại của quy trình review.

## 24. Kiểm thử quyền và luồng dữ liệu của SDK

### 24.1. Chiến lược kiểm thử ba lớp

1. **Static/build tests:** dependency graph, merged manifest, linked frameworks, plist privacy information, release artifacts.
2. **Dynamic/behavior tests:** startup, allow/deny/revoke, background, feature flag, network requests, payload allowlist.
3. **Governance/contract tests:** vendor commitments, Play/App Store disclosure consistency, permission/data scope, retention/deletion.

Không thể dùng một loại test thay thế hai loại còn lại. Binary scan có thể thấy permission nhưng không biết dữ liệu truyền gì; network trace có thể thấy request nhưng không biết vendor giữ dữ liệu bao lâu.

### 24.2. Test dữ liệu bằng marker giả

Để chắc crash/analytics SDK không nhận một giá trị không được phép, có thể tạo **synthetic marker duy nhất**:

~~~text
Test note body:   QA_NOTE_BODY_NEVER_EXPORT_7A2F
Test fake token:  QA_TOKEN_NEVER_EXPORT_C9D3
Test fake email:  qa-privacy@example.invalid
~~~

Cho code chạy qua những đường liên quan rồi xác minh marker **không xuất hiện trong SDK adapter payload, crash breadcrumbs, test logs hoặc authorized network traces**.

**Không dùng token thật**, không cố phá TLS/certificate pinning trên build production. Kết quả “không thấy marker” là **bằng chứng cho case/build đã thử**, không phải chứng minh tuyệt đối mọi code path.

### 24.3. Test trước initialization

~~~text
Given:
  App cài mới, chưa có privacy choice,
  không có permission đã cấp.

When:
  Cold start và không bấm gì.

Expect:
  SDK tracking/optional telemetry chưa gửi dữ liệu
  nếu policy yêu cầu gate;
  không tự bật GPS/mic/camera;
  app thiết yếu vẫn mở được.
~~~

Nếu test chỉ bắt đầu capture **sau màn consent**, sẽ bỏ sót chính giai đoạn có rủi ro cao nhất.

### 24.4. Test sau từ chối và rút lựa chọn

~~~text
Given:
  User đã DENIED optional analytics.

When:
  Mở tính năng không liên quan, restart app,
  bật/tắt mạng, chuyển background.

Expect:
  Không có event nào bị gửi cho mục đích đã từ chối;
  app chức năng chính vẫn vận hành.
~~~

Với **REVOKED**:

~~~text
Given:
  Trước đó user đã ALLOWED và có pending SDK events.

When:
  User đổi sang REVOKED.

Expect:
  Dừng collection/flush theo contract đã phê duyệt,
  xử lý queued events và yêu cầu xóa khi áp dụng,
  không gửi lại dữ liệu cho mục đích bị rút khi app mở lại.
~~~

### 24.5. Ma trận 64 tình huống hồi quy

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| SDK-01 | Inventory SDK trực tiếp | Có tên, version, owner, purpose và evidence |
| SDK-02 | SDK bắc cầu | Dependency graph cho thấy nguồn xuất hiện |
| SDK-03 | SDK bị đóng gói trong binary khác | Artifact review xác định hoặc ghi Unknown có kế hoạch |
| SDK-04 | Thêm một phiên bản SDK mới | Kích hoạt privacy review, không dùng approval cũ tự động |
| SDK-05 | Khác nhau giữa debug và release | Review đúng release variant |
| SDK-06 | Feature flag bật telemetry trong runtime | Review data flow dù dependency không đổi |
| SDK-07 | Android merged manifest có CAMERA mới | Nguồn và purpose được giải thích |
| SDK-08 | Android SDK tự thêm FINE_LOCATION | Chỉ giữ nếu cần và đã duyệt |
| SDK-09 | Manifest tools:node remove permission | Build lại, final merged manifest đúng và SDK hoạt động |
| SDK-10 | Android library thêm provider initializer | Xác định startup behavior trước consent |
| SDK-11 | Android INTERNET permission | Không coi INTERNET là bằng chứng duy nhất về payload |
| SDK-12 | Android QR scanner chưa xin CAMERA | Không mở sensor trái quyền |
| SDK-13 | User chấp thuận CAMERA khi quét | Chỉ scanner hoạt động, không gửi ảnh ngoài policy |
| SDK-14 | User từ chối CAMERA | Cho nhập mã thủ công, không crash |
| SDK-15 | User thu hồi CAMERA trong Settings | Lần dùng sau kiểm tra lại và fallback |
| SDK-16 | Photo Picker được chọn thay read-all images | Chỉ ảnh được user chọn là đầu vào |
| SDK-17 | URI picker hết quyền sau process death | Không truy cập sai, recovery đúng |
| SDK-18 | Location approximate | Tính năng hoạt động khi coarse đủ hoặc giải thích giới hạn |
| SDK-19 | User từ chối FINE_LOCATION | Không xin background/precise thay thế âm thầm |
| SDK-20 | POST_NOTIFICATIONS chưa được cấp | SDK push không spam prompt, app chính dùng được |
| SDK-21 | AD_ID xuất hiện sau dependency upgrade | Review purpose, declaration và need |
| SDK-22 | Android Data safety mapping | Thu thập/chia sẻ của tất cả SDK được xem xét |
| SDK-23 | SDK collection không cần runtime permission | Vẫn được đưa vào data inventory/label |
| SDK-24 | SDK dùng ephemeral server processing | Áp định nghĩa khai báo hiện hành, có evidence |
| SDK-25 | iOS Package.resolved thay đổi | Inventory ghi version/source mới |
| SDK-26 | iOS embedded framework mới | Review archive/target/resources |
| SDK-27 | iOS extension dùng SDK riêng | Data flow/purpose của extension được kiểm tra |
| SDK-28 | iOS Info.plist có camera purpose string | Chuỗi phản ánh chức năng dùng thật |
| SDK-29 | iOS không dùng GPS nhưng location key tồn tại | Review và loại bỏ nếu không cần |
| SDK-30 | iOS PhotosPicker chọn ảnh | Không xin full-library permission vô ích |
| SDK-31 | PrivacyInfo.xcprivacy thiếu trong SDK thuộc diện yêu cầu | Không submit thiếu manifest; vendor fix |
| SDK-32 | iOS binary SDK thiếu signature cần thiết | Block release và xác minh artifact |
| SDK-33 | Privacy manifest có key/value sai | Xcode/App Store validation bị phát hiện trước release |
| SDK-34 | Required-reason API thiếu approved reason | Block và sửa đúng theo docs |
| SDK-35 | SDK dùng required-reason API | Chính SDK khai báo ở bundle phù hợp |
| SDK-36 | Xcode privacy report thiếu dữ liệu vendor nói có | Điều tra, không điền label giả |
| SDK-37 | SDK tracking khởi tạo trước ATT | Gate bị phát hiện và ngăn release |
| SDK-38 | ATT denied | Không tracking, không thay bằng hashed email/fingerprint |
| SDK-39 | ATT authorized | Vẫn tuân thủ scope/manifest/usage declarations |
| SDK-40 | Không sử dụng tracking | Không hiện ATT prompt chỉ vì analytics name |
| SDK-41 | iOS App Privacy label | Khớp app + third-party SDK practices |
| SDK-42 | Cold start trước privacy choice | Không gửi optional telemetry nếu gate yêu cầu |
| SDK-43 | In-app analytics DENIED | Không phát event/payload cho mục đích đó |
| SDK-44 | Analytics ALLOWED | Chỉ gửi event thuộc allowlist đúng mục đích |
| SDK-45 | Analytics REVOKED | Stop/buffer/delete policy được kiểm chứng |
| SDK-46 | SDK auto initialization | Bị chặn/giải thích đúng khi chưa có lựa chọn |
| SDK-47 | App restart sau DENIED | Lựa chọn được khôi phục trước SDK init |
| SDK-48 | Chuyển account A → B | Không dùng ID/session A trong event B |
| SDK-49 | Crash report có fake token marker | Marker không lọt vào payload/log |
| SDK-50 | URL có query chứa email | Redact hoặc không gửi ngoài mục đích |
| SDK-51 | Event có note body giả | Schema allowlist chặn |
| SDK-52 | Map SDK ở background | Không lấy vị trí ngoài scope/permission |
| SDK-53 | SDK tự gửi sau khi reconnect | Chỉ flush dữ liệu được phép, đúng consent hiện hành |
| SDK-54 | Vendor endpoint mới sau upgrade | Re-review data recipient và disclosure |
| SDK-55 | Network trace chỉ thấy domain | Không kết luận loại payload khi chưa có bằng chứng |
| SDK-56 | App data deletion | Vendor-side deletion/retention policy có owner |
| SDK-57 | Vendor không nói rõ subprocessor | Trạng thái Unknown/Blocked, không tự phê duyệt |
| SDK-58 | SDK update kéo theo CVE/obsolete component | Supply-chain/security review và xử lý |
| SDK-59 | Android release permission diff | CI báo và yêu cầu owner review |
| SDK-60 | iOS privacy manifest diff | CI/Archive validation và owner review |
| SDK-61 | Thử trên nhiều API levels/OS versions | Kết quả theo ma trận thiết bị hỗ trợ |
| SDK-62 | App offline trong 3 ngày rồi online | Không phát dữ liệu từ giai đoạn bị từ chối trái policy |
| SDK-63 | Dữ liệu nhạy cảm trong crash dump | Được redaction trước vendor, theo audit policy |
| SDK-64 | SDK bị gỡ bỏ khỏi sản phẩm | Không còn code/resources/endpoint trái dự kiến trong release |

### 24.6. Chọn đúng loại test

| Loại | Kiểm chứng tốt | Không tự kiểm chứng |
| --- | --- | --- |
| **Gradle/Xcode build inspection** | Dependency, manifest, plist, linked binaries | Vendor xử lý payload sau khi nhận |
| **Unit test SDK adapter** | Allowlist, consent gating, redaction | Static initializer trong binary vendor |
| **Device/integration test** | Permission prompt, background/lifecycle, network pattern | Retention thật trên server vendor |
| **Vendor/contract review** | Mục đích, subprocessor, deletion, retention đã cam kết | Hành vi mọi code path trong bản build |
| **Store submission validation** | Manifest/reason/label requirements được kiểm theo cửa hàng | Tuân thủ tuyệt đối mọi nghĩa vụ pháp lý |

### 24.7. Tiêu chí PASS không phải “không thấy crash”

Một test privacy tốt phải có:

- **Build/version/OS/feature flag** đã thử.
- **Choice/permission state** ban đầu.
- **Hành động** đã thực hiện.
- **Data flow/SDK calls/endpoints** mong đợi và không mong đợi.
- **Kết quả thực tế** kèm evidence đã được xử lý an toàn.
- **Owner** và hướng xử lý nếu còn Unknown/Failed.

Không chấp nhận một test nói “SDK chạy bình thường” làm bằng chứng rằng SDK **không thu thập dữ liệu ngoài mục đích**.

## 25. Những hiểu lầm thường gặp khi kiểm toán SDK

**“Thư viện nằm trong Maven Central/Swift Package Manager là đã được thẩm định riêng tư.”** Sai. Nguồn phân phối không tự xác nhận data practices hay mức độ cần thiết.

**“Chúng tôi chỉ thêm SDK trực tiếp, không có SDK bắc cầu.”** Không được giả định. Dependency resolution có thể kéo theo nhiều module khác.

**“Manifest nguồn của app không có GPS nên build cuối không có GPS.”** Sai. Android merged manifest có thể nhận permission từ thư viện.

**“SDK khai báo CAMERA tức là đang bí mật gửi ảnh.”** Chưa đủ bằng chứng. Manifest chỉ thể hiện quyền được khai báo; phải kiểm tra runtime/data flow.

**“SDK không xin camera/location nên không có dữ liệu cá nhân.”** Sai. Crash logs, event properties, identifiers và dữ liệu truyền vào API vẫn có thể liên quan đến người dùng.

**“Có INTERNET là đồng nghĩa ứng dụng chia sẻ mọi dữ liệu.”** Sai. Cần xác minh payload và bên nhận; INTERNET chỉ là khả năng mạng.

**“Chỉ cần người dùng cấp camera là có thể gửi ảnh cho quảng cáo.”** Sai. Permission camera có mục đích và phạm vi khác với tracking/consent.

**“Privacy policy của vendor đủ thay mọi kiểm tra.”** Sai. Cần xem SDK version, config, data input và runtime evidence.

**“Không tìm thấy request trong 30 giây là bằng chứng SDK không thu thập gì.”** Sai. SDK có thể batch, hẹn giờ, đợi network, remote config hoặc trigger khác.

**“Có TLS nên dữ liệu gửi ra không còn là collection.”** Sai. TLS bảo vệ đường truyền, không xóa trách nhiệm về dữ liệu được chuyển.

**“Xóa Android permission trong manifest là đã bảo đảm SDK không thu thập dữ liệu.”** Sai. SDK có thể thu thập dữ liệu không cần permission đó.

**“Thêm tools:node=remove không cần test lại SDK.”** Sai. Có thể làm hỏng tính năng hợp lệ hoặc ảnh hưởng manifest của nhiều thư viện.

**“Người dùng chọn một ảnh thì app phải đọc toàn bộ thư viện.”** Không cần trong nhiều trường hợp; Android Photo Picker và iOS PhotosPicker có thể hạn chế phạm vi.

**“Mọi SDK map đều cần FINE_LOCATION ngay từ splash screen.”** Sai. Có thể hiển thị map trước và xin quyền theo nhu cầu.

**“User deny camera thì app phải đóng.”** Không nhất thiết. Có thể cung cấp nhập QR bằng tay và giữ tính năng khác.

**“SDK không nằm trong Google Play SDK Index nghĩa là chắc chắn an toàn.”** Sai. Index không thể chứng minh mọi SDK không có vấn đề.

**“SDK vendor tự cập nhật Google Play Data safety cho app của mình.”** Sai. Chủ app chịu trách nhiệm khai báo app gồm cả dữ liệu qua SDK.

**“Ephemeral server processing luôn không cần khai báo.”** Không được kết luận chung; phải áp đúng định nghĩa Google Play hiện hành.

**“App Privacy là tự động chính xác nếu Xcode tạo privacy report.”** Sai. Báo cáo tổng hợp khai báo, không chứng minh khai báo đúng với hành vi thực.

**“PrivacyInfo.xcprivacy của app luôn thay được privacy manifest thiếu trong SDK.”** Sai đối với những required-reason APIs/SDK bundling phải được khai báo tại SDK tương ứng.

**“SDK signature chứng minh nhà cung cấp không dùng dữ liệu để tracking.”** Sai. Chữ ký phục vụ tính toàn vẹn/nguồn gốc, không phải chứng nhận data privacy.

**“Một reason code tự tạo cũng được nếu giải thích có vẻ hợp lý.”** Sai. Apple yêu cầu approved reason theo nhóm API cụ thể.

**“Đã được ATT authorized thì SDK có thể fingerprint thiết bị.”** Sai. Fingerprinting trái chính sách không trở nên hợp lệ vì ATT.

**“ATT chỉ liên quan IDFA; dùng hashed email thì không cần.”** Sai khi đó là cơ chế tracking thuộc phạm vi chính sách.

**“Mọi analytics đều bắt buộc hiển thị ATT prompt.”** Không đúng. Phải đánh giá có tracking theo định nghĩa Apple hay không.

**“App đã hiển thị consent modal nên SDK khởi chạy trước đó cũng được.”** Sai nếu hành vi trước đó chưa được phép theo policy.

**“Chỉ tắt track() từ UI là đủ; SDK auto init không quan trọng.”** Sai. Constructor/initializer và bộ đệm có thể thực hiện xử lý.

**“User revoke consent thì mọi dữ liệu đã gửi sẽ tự biến mất.”** Sai. Cần chính sách và quy trình xóa/retention tại vendor.

**“Crash reporter mặc định không nhận token nên mọi custom key đều an toàn.”** Sai. Code app có thể vô tình đưa secrets/PII vào breadcrumbs.

**“Đưa toàn bộ domain object vào analytics rồi lọc trên server tiện hơn.”** Sai về minimization; dữ liệu đã rời thiết bị.

**“Một UUID hoặc installation ID khó đoán là dữ liệu hoàn toàn vô danh.”** Chưa chắc. Có thể liên kết các hành vi qua thời gian và tới người dùng.

**“Chỉ có legal/privacy team mới cần review SDK.”** Sai. Dev và QA phải cung cấp evidence về code, manifest, network và quyền.

**“Privacy compliance chỉ là việc điền form khi submit.”** Sai. Phải kiểm soát hành vi trước release và suốt vòng đời SDK.

**“Đã approve SDK version cũ thì mọi version mới đều được.”** Sai. Nâng cấp có thể thay đổi quyền, payload, endpoint và tracking.

**“Thấy policy violation thì chỉ cần gỡ SDK.”** Chưa đủ. Nếu dữ liệu thật đã gửi, cần xử lý incident, retention và disclosure theo policy.

**“Dữ liệu app dùng nội bộ không cần xem third-party subprocessor.”** Sai. Nơi nhận cuối và mục đích sử dụng vẫn quan trọng.

**“Không có pháp luật cụ thể nào được nêu nghĩa là có thể bỏ qua pháp lý.”** Sai. Việc đánh giá quyền/dữ liệu phải xét thị trường, đối tượng và quy định áp dụng cho sản phẩm.

## 26. Quy trình review SDK trước mỗi release

### 26.1. Quy trình 17 bước

1. **Định nghĩa nhu cầu nghiệp vụ:** vì sao cần SDK và liệu có API native ít quyền hơn.
2. **Khóa scope:** platform, app/module, extension, build flavor, SDK version.
3. **Lập dependency inventory:** direct/transitive, binary, nguồn, signature/hash khi phù hợp.
4. **Review Android merged manifest:** permission, component, service, provider, target behavior.
5. **Review iOS archive:** linked frameworks, Info.plist, `PrivacyInfo.xcprivacy`, signatures.
6. **Liệt kê data categories và data owners:** raw data, derived IDs, crash fields, location, images.
7. **Vẽ data-flow diagram:** nguồn → SDK → endpoint → vendor/subprocessor.
8. **Xác minh vendor policy:** purposes, retention, deletion, SDK init/config, security/contact.
9. **Kiểm tra OS permissions:** hỏi lúc cần, cấp phạm vi tối thiểu và fallback.
10. **Kiểm tra consent/ATT gating** khi hành vi thuộc scope; không thu thập sớm.
11. **Tạo SDK adapter allowlist:** chỉ gửi dữ liệu cần, redaction secrets và PII.
12. **Thử runtime trên build cuối:** cold start/deny/allow/revoke/background/logout.
13. **Đối chiếu Google Play Data safety và Apple App Privacy/Privacy Manifest.**
14. **Đánh giá rủi ro, các điều kiện còn mở:** Unknown không biến thành No.
15. **Ghi quyết định Approved/Conditional/Blocked/Replace** cùng owner, evidence, date.
16. **Thiết lập CI/regression tests** cho permission, SDK version, event schema và startup gates.
17. **Theo dõi sau release:** vendor updates, network change, incident, user opt-out/deletion.

### 26.2. Checklist nguồn gốc SDK

- [ ] Biết vì sao SDK cần thiết so với giải pháp ít quyền hơn.
- [ ] Biết tất cả dependencies direct/transitive và phiên bản resolved.
- [ ] Đã review binary/source và nguồn tải hợp lệ khi khả thi.
- [ ] Có người chịu trách nhiệm SDK và lịch re-review.
- [ ] Có chính sách khi vendor ngừng bảo trì hoặc thay đổi data practices.
- [ ] Không có SDK thừa trong release variant.

### 26.3. Checklist Android

- [ ] Merged manifest đã được đối chiếu với nguồn permissions.
- [ ] Không thêm permission nhạy cảm không dùng.
- [ ] Tùy chọn dùng Photo Picker/system picker được cân nhắc.
- [ ] Camera/location/micro được xin đúng lúc, có fallback khi deny.
- [ ] Kiểm tra approximate/precise và quyền nền nếu có.
- [ ] SDK không tự khởi tạo sớm trái privacy gate.
- [ ] Có thử trên các Android API levels/target SDK cần hỗ trợ.
- [ ] Data safety gồm dữ liệu do SDK thu thập/chia sẻ.
- [ ] Có review Play policy/SDK Index cho SDK liên quan.
- [ ] CI phát hiện permission/component/dependency diff trong release.

### 26.4. Checklist iOS

- [ ] Xác định Swift Packages, frameworks, embedded binaries và extensions.
- [ ] Info.plist purpose strings có lý do đúng tính năng.
- [ ] PhotosPicker/PHPicker hoặc API ít quyền hơn được cân nhắc.
- [ ] PrivacyInfo.xcprivacy có mặt ở đúng bundles thuộc diện áp dụng.
- [ ] Required-reason APIs có lý do được phê duyệt thật.
- [ ] Signature của SDK binary thuộc diện áp dụng hợp lệ.
- [ ] Privacy report được xem cùng runtime evidence.
- [ ] ATT được áp khi có tracking theo định nghĩa; deny được tôn trọng.
- [ ] Không dùng fingerprint/hashed identifiers để lách ATT.
- [ ] App Privacy labels phản ánh data practices của cả app/SDK.

### 26.5. Checklist dữ liệu và bảo mật

- [ ] Data dictionary có categories, purposes, recipients, retention, deletion.
- [ ] Không truyền tokens/notes/location chính xác cho SDK không cần.
- [ ] Có allowlist event fields và redaction crash/network logs.
- [ ] Có tài liệu vendor về SDK init/opt-out/buffer/deletion.
- [ ] Có thử cold start trước consent và restart sau DENIED/REVOKED.
- [ ] Có quy trình account switch, background và offline reconnect.
- [ ] Có test bằng synthetic markers, không thu thập dữ liệu khách hàng thật.
- [ ] Có dấu vết bằng chứng với build, version, owner và review date.
- [ ] Khi thiếu bằng chứng quan trọng, không tự đánh dấu Approved.
- [ ] Có playbook sự cố nếu SDK xử lý sai dữ liệu.

### 26.6. Tiêu chí “xong” của một cuộc review

Không dừng ở “SDK đã chạy được”. Một review đạt có thể trả lời:

~~~text
What:
  SDK nào, phiên bản nào, xuất hiện qua dependency nào?

Why:
  Tính năng cụ thể nào cần, có phương án ít quyền hơn không?

Where:
  Có những permissions/capabilities, endpoints, recipients nào?

When:
  SDK khởi tạo/truy cập/truyền ở thời điểm nào?

Which data:
  Thu thập loại dữ liệu gì và do ai đưa vào?

Control:
  Có thể disable/revoke/delete và test được không?

Evidence:
  Vendor docs, manifest, runtime, consent tests và review record.

Decision:
  Approved/Conditional/Blocked/Replace cho build nào?
~~~

Nếu một trong những câu hỏi trọng yếu chưa có câu trả lời, hãy ghi rõ **thiếu bằng chứng** và hướng xử lý, không sử dụng ngôn ngữ khẳng định quá mức.

## 27. Bài tập thực hành và câu hỏi phản biện

Các bài dưới đây sử dụng **Field Inspection và SDK-A/B/C/D giả định** ở đầu bài. Nếu bài tập cung cấp dữ liệu riêng, hãy giải quyết đúng dữ liệu trong bài đó, không suy hành vi có thật của nhà cung cấp ngoài mô tả.

### Bài tập 1 — Quyền OS hay thu thập dữ liệu?

Phân loại những phát biểu:

~~~text
A. CAMERA xuất hiện trong merged manifest.
B. User vừa đồng ý camera runtime permission.
C. SDK xử lý QR frame trong RAM và không gọi network.
D. Crash SDK gửi stack trace tới endpoint vendor.
E. Một SDK gửi installation identifier đến endpoint trước consent.
F. Vendor tuyên bố trong policy rằng dữ liệu sẽ xóa sau 30 ngày.
~~~

Với mỗi phát biểu, nó là **bằng chứng về khả năng quyền, hành vi runtime, collection off-device, hay cam kết vendor**? Có thể kết luận “SDK không thu thập dữ liệu người dùng” chỉ từ A/B/C không?

### Bài tập 2 — Vẽ dependency graph

Giả sử:

~~~text
FieldInspection
  -> ScanKit v2
       -> QRCore v1
  -> CrashMetric v5
       -> Transport v3
       -> DeviceInfo v2
  -> MapView v4
       -> LocationHelper v1
~~~

Hãy xác định SDK trực tiếp/bắc cầu, những thành phần cần review permissions/data và cách dùng Gradle/Xcode để xác nhận phiên bản trong build cuối. Vì sao chỉ xét `implementation("CrashMetric")` chưa đủ?

### Bài tập 3 — Android manifest có quyền ngoài ý muốn

App Android chỉ cần hiển thị bản đồ tĩnh, nhưng merged manifest có:

~~~xml
<uses-permission
    android:name="android.permission.ACCESS_FINE_LOCATION" />
~~~

Nguồn trace chỉ ra `MapView v4` đã thêm quyền.

1. Hãy mô tả quy trình xác minh nguồn, mục đích và runtime.
2. Khi nào có thể dùng `tools:node="remove"`?
3. Vì sao phải test lại build?
4. Có được kết luận SDK đang gửi GPS chỉ dựa vào manifest không?

### Bài tập 4 — Đính kèm ảnh và least privilege

Kỹ thuật viên cần chọn tối đa 5 ảnh có sẵn. Một SDK muốn xin quyền đọc toàn bộ ảnh để mở thư viện riêng.

Hãy đề xuất phương án Android và iOS **ít quyền hơn**. Nếu worker cần upload ảnh sau process death, làm sao quản lý file/URI được chọn? Vì sao không coi permission “đọc toàn bộ” là giải pháp đơn giản mặc định?

### Bài tập 5 — QR scanner khi bị từ chối

Thiết kế UX:

~~~text
User bấm "Quét mã QR"
OS prompt -> Deny
~~~

App phải làm gì để người dùng vẫn có thể điền mã thiết bị? Cách kiểm tra lại permission trên resume khác gì với việc spam dialog liên tục?

### Bài tập 6 — Data safety mapping

Giả sử:

~~~text
SDK-A: xử lý QR hoàn toàn local, không network.
SDK-B: gửi crash stack, app version và device diagnostics.
SDK-C: gửi precise GPS cho bản đồ chỉ khi user chọn.
SDK-D: chưa được duyệt, đang disabled trong release.
~~~

Hãy lập bảng category/purpose/recipient/optional status và danh sách bằng chứng cần thiết để điền **Google Play Data safety**. Vì sao SDK-B vẫn cần xem xét dù không xin quyền nhạy cảm?

### Bài tập 7 — iOS purpose strings và Privacy Manifest

Một app iOS có:

~~~text
QR camera
PhotosPicker
MapView hiển thị map tĩnh, không định vị
Crash SDK
~~~

Hãy nêu những **purpose strings/capabilities cần xem xét**, những quyền **không nên xin vô ích** và các mục cần kiểm tra trong `PrivacyInfo.xcprivacy`/Xcode privacy report. Privacy manifest có tự chứng minh SDK không thu thập quá phạm vi không?

### Bài tập 8 — SDK thuộc danh sách của Apple

Đội tích hợp một **binary SDK nằm trong danh sách Apple yêu cầu manifest/signature** nhưng artifact không có `PrivacyInfo.xcprivacy`.

1. Có nên tự tạo file giả rồi bỏ vào app target không?
2. Ai phải cung cấp manifest mô tả required-reason API sử dụng trong SDK?
3. Quyết định release nên là gì?
4. Signature có chứng minh SDK không tracking không?

### Bài tập 9 — Required-reason API và ATT

Một SDK dùng API thuộc danh sách **required-reason** để quản lý storage hợp lệ nhưng **không tracking**. SDK khác không dùng required-reason API nào nhưng liên kết installation IDs với dữ liệu từ app của công ty khác cho quảng cáo.

Hãy xác định với từng SDK:

- Có cần đánh giá approved reason/API declaration không?
- Có cần đánh giá ATT không?
- Một cơ chế có thay thế cơ chế kia không?

### Bài tập 10 — ATT đã bị từ chối

Người dùng chọn **Deny** cho ATT. SDK marketing đề xuất dùng **hashed email + device signal** để nhận diện cùng user ở ứng dụng của công ty khác.

Vì sao giải pháp đó không trở thành hợp lệ chỉ bằng cách băm email? Team cần làm gì với SDK và các sự kiện đã gửi trước đó?

### Bài tập 11 — Data flow diagram

Vẽ sơ đồ:

~~~text
User nhập ghi chú
  -> local database
  -> app gửi báo cáo lên backend
  -> SDK-B nhận crash breadcrumb nếu có lỗi
  -> vendor endpoint
~~~

Tìm ít nhất ba điểm cần kiểm tra **redaction hoặc hạn chế dữ liệu**, phân biệt việc backend của app nhận ghi chú hợp lệ với việc SDK crash nhận một bản sao không cần thiết.

### Bài tập 12 — Consent race condition

~~~text
t0: App cold start
t1: SDK-D init và gửi installation ID
t2: App hiển thị privacy choice
t3: User Deny
~~~

Hãy xác định lỗi trong thiết kế, sửa thứ tự initialization/gate và liệt kê những test cần chạy để chứng minh không có request trước t2/t3. Điều gì xảy ra nếu SDK tự init qua Android ContentProvider hoặc iOS binary hook?

### Bài tập 13 — User rút lựa chọn sau ba tháng

User đã ALLOWED analytics, sau ba tháng đổi sang REVOKED. SDK có buffer 40 events offline và server lưu events cũ.

Hãy đưa ra quy trình cho:

1. Không tạo event mới cho mục đích đã rút.
2. Xử lý 40 events chưa gửi.
3. Xử lý dữ liệu đã gửi và quyền yêu cầu xóa nếu áp dụng.
4. Khởi động app lại khi vẫn offline.
5. Chuyển từ tài khoản A sang tài khoản B.

### Bài tập 14 — SDK crash làm lộ dữ liệu

QA đưa fake token `QA_TOKEN_NEVER_EXPORT_C9D3` vào một URL test. Network trace cho thấy SDK-B gửi chuỗi đó trong breadcrumb.

Hãy viết **incident response mini-plan** gồm khoanh vùng, chặn phát sinh, bảo vệ credential, điều tra vendor, sửa code, regression test và cập nhật disclosure khi cần.

### Bài tập 15 — Chấm điểm rủi ro

Dùng công thức:

\[
R=I \times P \times E
\]

và dữ kiện:

| SDK | Impact | Probability | Exposure |
| --- | ---: | ---: | ---: |
| A | 3 | 2 | 2 |
| B | 4 | 3 | 3 |
| C | 4 | 3 | 4 |
| D | 5 | 4 | 5 |

Tính \(R\) từng SDK, sắp thứ tự ưu tiên điều tra. Nếu SDK-A có điểm thấp nhưng **không có bằng chứng về vendor retention**, có được tự approve không? Tại sao?

### Bài tập 16 — Thay SDK bằng phương án ít quyền hơn

Một SDK bản đồ yêu cầu FINE_LOCATION và background polling; yêu cầu sản phẩm thực tế chỉ là **cho người dùng chọn một khu vực trên bản đồ tĩnh**.

Đề xuất một thiết kế ít quyền hơn và nêu ít nhất năm điều kiện QA để chứng minh đã giảm quyền/data flow mà không phá chức năng chính.

### Bài tập 17 — SDK version upgrade không đổi public API

Một vendor nâng SDK v3 → v4. Method `track("opened_help")` không đổi nhưng bản mới thêm:

~~~text
transitive dependency: identity-helper
new endpoint: telemetry.partner.invalid
optional startup event default: enabled
~~~

Hãy mô tả các bước kiểm tra inventory, dependency graph, manifest, network cold start, consent, privacy label và quyết định release. Vì sao “API tương thích” không đồng nghĩa “privacy behavior không đổi”?

### Bài tập 18 — Build variants và App extensions

Android release flavor có SDK-D nhưng debug không có. iOS main app không dùng SDK-D, nhưng notification extension liên kết một framework khác có network API.

Hãy xác định build targets phải review. Vì sao test debug foreground không đủ để phê duyệt cả Android release và iOS extension?

### Bài tập 19 — Soạn policy CI

Viết năm quy tắc CI/review bắt buộc khi:

- Android manifest xuất hiện một dangerous permission mới.
- SDK transitive version đổi.
- iOS privacy manifest bị thay đổi.
- Analytics event xuất hiện field mới.
- Một SDK được bật bằng remote config.

Nêu trường hợp nào máy có thể tự test và trường hợp nào cần người review mục đích/luật.

### Bài tập 20 — Quyết định release tổng hợp

Bạn là người phụ trách privacy review cho **Field Inspection 2.3.0-rc1**. Các điều kiện:

~~~text
SDK-A: QR local, đủ evidence, fallback khi Deny.
SDK-B: crash breadcrumb chứa fake token marker.
SDK-C: MapView có FINE_LOCATION dù chỉ dùng map tĩnh.
SDK-D: startup gửi stable ID trước choice, không thiết yếu.
Release date: ngày kiểm thử giả định, không có deadline pháp lý riêng.
~~~

Hãy tạo **decision record**:

1. Approved/Conditional/Blocked/Remove cho từng SDK.
2. Điều kiện phải đóng trước release.
3. Hai rủi ro cần báo cho product owner.
4. Các mục cần kiểm tra lại trong Google Play Data safety/App Store App Privacy.
5. Tiêu chí cho phép phát hành và người chịu trách nhiệm ký duyệt.

<details>
<summary>Gợi ý tự đối chiếu 20 bài tập</summary>

**Bài 1:** A là khai báo khả năng permission; B là OS runtime grant; C là xử lý local; D/E là transmission/collection off-device cần phân tích; F là vendor contract claim. Chỉ từ A/B/C không thể kết luận SDK không thu thập loại dữ liệu khác, hoặc không gửi vào thời điểm khác.

**Bài 2:** ScanKit, CrashMetric, MapView là SDK trực tiếp; QRCore, Transport, DeviceInfo, LocationHelper là bắc cầu. Mọi module có code hoặc data handling cần review tương ứng. Dùng Gradle dependencies/dependencyInsight, Xcode Package.resolved/linked binaries/archive, so sánh release artifact.

**Bài 3:** Đọc merged manifest source tracing, kiểm tra SDK config và nhu cầu map, test runtime. Chỉ dùng tools:node=remove nếu không cần GPS và vendor mode hỗ trợ; build/test lại merged result. Manifest không chứng minh việc truyền GPS.

**Bài 4:** Android Photo Picker; iOS PhotosPicker/PHPicker khi phù hợp. Chỉ xử lý ảnh user đã chọn; nếu background upload cần lưu ảnh trong vùng app được quản lý hoặc dùng quyền URI theo API hỗ trợ. Full-library permission là quyền rộng không cần thiết cho thao tác chọn vài ảnh.

**Bài 5:** Deny → cho nhập mã bằng tay, thông báo ngắn gọn vì sao scanner không chạy. Kiểm tra trạng thái permission lại khi feature được dùng/ứng dụng trở lại; không spam system prompt và không buộc quyền camera cho những chức năng khác.

**Bài 6:** SDK-B crash diagnostics và SDK-C precise GPS là những luồng off-device cần mapping theo định nghĩa Play. SDK-A QR frame local không tự là off-device collection, nhưng kiểm tra các dữ liệu khác. SDK-D disabled chỉ được mô tả là không thu thập trong build này khi đã chứng minh không init/network và áp đúng hướng dẫn form. SDK-B dù không xin sensor vẫn gửi dữ liệu.

**Bài 7:** Xem NSCameraUsageDescription cho camera trực tiếp; không tự cần full photo library permission khi chỉ dùng PhotosPicker. Không khai NSLocationWhenInUseUsageDescription nếu không dùng location API. Review SDK privacy manifests/required reasons/data categories và Xcode report, nhưng vẫn cần network/vendor evidence.

**Bài 8:** Không tạo reason/manifest giả để che thiếu sót. Vendor SDK phải cung cấp metadata đúng ở bundle/SDK khi yêu cầu. Block cho tới khi artifact hợp lệ và App Store validation pass. Signature không phải phê duyệt quyền riêng tư.

**Bài 9:** SDK thứ nhất cần xét required-reason API và approved reasons; không tracking thì ATT không tự phát sinh. SDK thứ hai tracking dù không dùng required-reason API thì phải đánh giá ATT. Hai cơ chế độc lập, không thể dùng cái này thay cái kia.

**Bài 10:** Hashed email vẫn có thể liên kết nhận diện user xuyên app và không né tracking policy. Chặn SDK behavior, không dùng fingerprint workaround; kiểm tra dữ liệu đã gửi, xóa/incident/review theo scope và chính sách.

**Bài 11:** Redact note body khỏi crash breadcrumb; loại Authorization/query chứa token; không gửi account/tenant ID thô nếu không cần. Backend nhận note theo chức năng hợp lệ không làm crash vendor tự có quyền nhận cùng nội dung đó.

**Bài 12:** SDK gửi trước user choice nên gate bị vượt. Phải chặn eager init và chỉ bật sau quyết định hợp lệ, kiểm tra cold-start network từ T0, offline/reconnect, Deny/restart và background. Nếu có provider/static hook, cần cấu hình tắt auto-init hoặc thay SDK.

**Bài 13:** Stop events theo scope bị rút, kiểm soát buffered events không flush trái policy, đánh giá deletion/retention tại vendor, persist privacy choice và thực thi trước init khi app mở lại. Scope per-account và per-app phải được phân biệt.

**Bài 14:** Tái hiện bằng marker giả, xác định builds/versions, chặn breadcrumb, rotate/revoke secrets thật nếu bị ảnh hưởng, điều tra data exposure/vendor retention, sửa redaction, thêm regression tests và xử lý disclosure/notification khi pháp luật/policy áp dụng.

**Bài 15:** A=12, B=36, C=48, D=100; ưu tiên D rồi C, B, A theo mô hình. Score không phải compliance; A thiếu bằng chứng vendor retention thì vẫn có blocker/conditional, không tự approve.

**Bài 16:** Dùng map tĩnh/chọn khu vực bằng tay, không dùng GPS. Loại FINE_LOCATION nếu được, tắt location helper, test merged manifest, cold start, deny, background, network và chức năng map. Nếu SDK không hỗ trợ, thay nó.

**Bài 17:** Re-review identity-helper, endpoint, startup event, dependency/manifest/artifact, cold-start network, user choice/opt-out và labels. Public API không phản ánh hết side effects bên trong.

**Bài 18:** Phải review Android release flavor đúng binary; trên iOS review extension target và framework, không chỉ main app. Debug foreground có thể thiếu code và điều kiện nền của release/extension.

**Bài 19:** CI có thể diff manifest/dependencies/manifests, test schema allowlist và một số startup behaviors. Người review vẫn phải xác định mục đích, tính cần thiết của quyền, data categories, hợp đồng vendor và điều kiện áp dụng chính sách/luật.

**Bài 20:** A có thể Approved sau evidence; B Blocked do token exposure; C Conditional/Remove cho tới khi không còn GPS không cần; D Blocked/Remove do pre-choice identifier. Không release khi B/C còn blocker; privacy owner + mobile lead/product/security theo quy trình ký duyệt, đối chiếu form/labels và regression evidence từ release build.

</details>

## 28. Tài liệu chính thức và cách cập nhật yêu cầu

Các yêu cầu chính sách, SDK lists và API rules **có thể thay đổi theo thời gian**. Những nguồn sau được dùng để đối chiếu bài học vào **tháng 12/2026**; khi thực hiện dự án, luôn mở phiên bản tài liệu mới nhất và đối chiếu với target/SDK version cụ thể.

### 28.1. Android và Google Play

1. **Android Developers — Manage manifest files:** https://developer.android.com/build/manage-manifests
2. **Android Developers — Minimize your permission requests:** https://developer.android.com/privacy-and-security/minimize-permission-requests
3. **Android Developers — Privacy checklist:** https://developer.android.com/privacy-and-security/about
4. **Android Developers — Declare your app's data use:** https://developer.android.com/privacy-and-security/declare-data-use
5. **Google Play Console Help — Provide information for Google Play's Data safety section:** https://support.google.com/googleplay/android-developer/answer/10787469
6. **Google Play Console Help — Using SDKs safely and securely:** https://support.google.com/googleplay/android-developer/answer/13326895

### 28.2. iOS và Apple

1. **Apple Developer — Third-party SDK requirements:** https://developer.apple.com/support/third-party-SDK-requirements/
2. **Apple Developer — Privacy manifest files:** https://developer.apple.com/documentation/bundleresources/privacy-manifest-files
3. **Apple Developer — Describing data use in privacy manifests:** https://developer.apple.com/documentation/bundleresources/describing-data-use-in-privacy-manifests
4. **Apple Developer — Describing use of required reason API:** https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api
5. **Apple Developer — User Privacy and Data Use:** https://developer.apple.com/support/user-privacy-and-data-use/
6. **Apple Developer — App Privacy Details:** https://developer.apple.com/app-store/app-privacy-details/
7. **Apple Developer — App Tracking Transparency:** https://developer.apple.com/documentation/apptrackingtransparency

### 28.3. Khi đọc tài liệu, cần xác minh điều gì?

- **Ngày và phiên bản**: một rule trong bài viết cũ không tự đại diện chính sách hiện tại.
- **Phạm vi hiệu lực**: iOS/Android version, targetSdk, App Store Connect/Play submission type, SDK nằm trong list nào.
- **Khác nhau giữa requirement và recommendation**: “must” về submit khác “best practice” về kiến trúc.
- **Điều kiện ngoại lệ**: collection vs sharing, ephemeral processing, data linked/tracking, required reason, binary signature.
- **Hợp đồng vendor**: phiên bản SDK, mode/config, data recipients, retention và deletion thực tế.

Đây là một **tài liệu đào tạo kỹ thuật**, không phải kết luận pháp lý cho mọi quốc gia hay một chứng nhận rằng app cụ thể sẽ được duyệt. Kết quả thực tế phụ thuộc bản build, mục đích, dữ liệu, người dùng và chính sách áp dụng tại thời điểm phát hành.

## Tổng kết

**Đánh giá quyền và dữ liệu do SDK bên thứ ba sử dụng** là quy trình truy vết **mã nguồn và dependency → quyền/capability → runtime access → dữ liệu rời thiết bị → mục đích/người nhận → kiểm soát của người dùng → khai báo và trách nhiệm vận hành**. Đội phát triển Android phải kiểm tra **dependency graph, merged manifest, runtime permission và Google Play Data safety**; đội iOS phải kiểm tra **linked frameworks, Info.plist, PrivacyInfo.xcprivacy, required-reason APIs, SDK signatures, ATT và App Store App Privacy** theo đúng phạm vi. **Manifest không chứng minh toàn bộ hành vi**, SDK không xin quyền nhạy cảm vẫn có thể thu thập dữ liệu, còn một form khai báo đúng định dạng không thay được bằng chứng runtime hoặc hợp đồng nhà cung cấp.

Một thiết kế đáng tin cậy bắt đầu bằng **chỉ tích hợp SDK thực sự cần**, giảm dữ liệu ngay tại **nguồn**, trì hoãn khởi tạo SDK tùy chọn cho tới khi đáp ứng **permission/privacy gates**, dùng **event allowlist và redaction**, tôn trọng lựa chọn từ chối/rút lại, kiểm tra hoạt động sau process restart và bảo vệ dữ liệu khi chuyển tài khoản. Mỗi lần thêm hoặc nâng SDK cần **review lại permissions, binaries, network flows, privacy labels và vendor policy**, vì hành vi có thể thay đổi dù API public giữ nguyên. Trong ví dụ Field Inspection, một SDK quét QR có bằng chứng xử lý local có thể được phê duyệt có điều kiện; một SDK crash đưa token vào breadcrumb phải bị chặn; một map SDK đòi GPS không cần thiết phải bị thu hẹp; một attribution SDK gửi identifier trước lựa chọn của người dùng phải được ngăn hoặc loại bỏ.

**Bằng chứng tốt nhất không phải “SDK đang chạy được”, mà là khả năng trả lời có kiểm chứng: ứng dụng đã cấp quyền gì, SDK đã nhận dữ liệu gì, gửi đi đâu, vì sao cần, ai quản lý, người dùng kiểm soát ra sao, và thay đổi nào sẽ kích hoạt đánh giá lại.**
