# Đối chiếu hành vi dữ liệu của ứng dụng và SDK với khai báo riêng tư

> **Chương:** Bảo vệ dữ liệu  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình bằng ViewModel/Flow, lưu dữ liệu qua Room, đồng bộ ngoại tuyến qua WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play.

Một ứng dụng sổ tay Android có thể hoạt động hoàn toàn ngoại tuyến, nhưng khi người dùng đăng nhập, nội dung ghi chú bắt đầu được đồng bộ lên server. Ứng dụng còn có thể tích hợp SDK đo crash, SDK phân tích sử dụng hoặc SDK quảng cáo. Các SDK này có thể gửi **thông tin thiết bị, mã định danh, sự kiện sử dụng hoặc dữ liệu chẩn đoán** ra khỏi thiết bị — thậm chí người lập trình tính năng ghi chú không trực tiếp gọi HTTP.

Trên Google Play, nhà phát triển chịu trách nhiệm về **toàn bộ hành vi xử lý dữ liệu của ứng dụng đã phát hành**, bao gồm thư viện và SDK được nhúng. Không thể kết luận “ứng dụng không thu thập dữ liệu” chỉ vì mã ViewModel/Room không có một lệnh POST rõ ràng. Đồng thời, cũng không nên kết luận một SDK đang lấy vị trí chỉ vì nó có tài liệu mô tả một khả năng tùy chọn chưa được bật. Điều cần làm là **kiểm kê, kiểm chứng và đối chiếu** hành vi thực tế với phần **Data safety**, **chính sách quyền riêng tư**, **đồng ý trong ứng dụng** và các yêu cầu bảo vệ dữ liệu khác. Xem [hướng dẫn điền Data safety của Google Play](https://support.google.com/googleplay/android-developer/answer/10787469) và [User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311).

Bài này xây dựng một quy trình kiểm toán có bằng chứng cho ứng dụng ghi chú mẫu, đi từ **data flow → SDK inventory → thử nghiệm network → phân loại dữ liệu → so khớp khai báo → sửa sai → kiểm tra trước release**. Các ví dụ Kotlin/Jetpack Compose, DataStore, Room, WorkManager và biểu mẫu chỉ là **mẫu thực hành**, không phải khai báo chính thức cho một sản phẩm chưa được kiểm tra.

> **Phạm vi và giới hạn:** Các endpoint, SDK “TelemetryX/CrashY”, tài khoản và số liệu trong bài là giả định; không khẳng định một SDK hoặc app cụ thể đang thu thập dữ liệu nào. Chính sách Google Play có thể thay đổi và có ngoại lệ phụ thuộc trường hợp. Đối với mỗi bản phát hành thực tế, phải đối chiếu bản gốc của quy định tại thời điểm gửi Play Console; quyết định pháp lý về GDPR, pháp luật Việt Nam hay khu vực khác cần được đánh giá riêng, không suy ra chỉ từ các ô trong Data safety.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích đúng nghĩa **“thu thập” (collection)**, **“chia sẻ” (sharing)**, dữ liệu xử lý **chỉ trên thiết bị**, và các ngoại lệ có điều kiện trong hướng dẫn Data safety.
2. Lập **data inventory/data flow map** cho ghi chú, tài khoản, Room, mạng, WorkManager, log, dữ liệu thiết bị và từng SDK.
3. Kiểm tra **dependencies thực tế**, transitive SDK, Android **merged manifest**, quyền và cấu hình runtime, thay vì chỉ đọc `AndroidManifest.xml` tự viết.
4. Thu thập bằng chứng từ code path, SDK documentation, thử nghiệm network và backend để xác định **loại dữ liệu, đích nhận, mục đích, lưu giữ, quyền và thời điểm gửi**.
5. Chuyển bảng hành vi thành quyết định Data safety: nhóm dữ liệu, collection/sharing, mục đích, bắt buộc/tùy chọn, mã hóa khi truyền và cơ chế yêu cầu xóa.
6. Đối chiếu Data safety với **privacy policy**, thông báo trong ứng dụng, thiết kế đồng ý và việc xóa tài khoản/dữ liệu.
7. Bảo đảm SDK tùy chọn **không truyền dữ liệu trước khi có đồng ý hợp lệ**, kể cả khả năng tự khởi tạo qua ContentProvider.
8. Viết code Kotlin hạn chế gửi dữ liệu nhạy cảm trong event analytics, log lỗi hoặc WorkManager.
9. Thiết kế kiểm thử lặp lại được: phiên bản SDK, cold start, đăng nhập/đăng xuất, offline/online, đồng ý/từ chối, tài khoản B và các biến thể release.
10. Tạo checklist trước khi phát hành Google Play và tự xử lý một tình huống phát hiện SDK gửi dữ liệu chưa khai báo.

## 1. Tư duy nền: “khai báo” phải mô tả hành vi, không mô tả ý định

Hãy so sánh ba lớp thông tin của ứng dụng:

| Lớp | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Hành vi kỹ thuật** | `NotesSyncWorker` gửi `title/content` tới API; một SDK gửi `installationId` và crash stack trace. | Thực tế dữ liệu gì được truy cập, gửi tới đâu, khi nào, bởi ai và để làm gì? |
| **Khai báo người dùng nhìn thấy** | Data safety trên Google Play, privacy policy trong ứng dụng, thông báo đồng ý trước thu thập khi bắt buộc. | Người dùng được thông báo đúng và đầy đủ về hành vi đó chưa? |
| **Biện pháp và quy trình thực thi** | HTTPS, tắt SDK theo lựa chọn, phân quyền account, API xóa dữ liệu, lịch lưu giữ, kiểm thử SDK. | Ứng dụng có thực hiện đúng điều đã hứa hay không? |

Nếu một app hứa “chúng tôi không chia sẻ dữ liệu” nhưng SDK phân tích tự gửi event và mã thiết bị tới một bên thứ ba để bên đó sử dụng cho mục đích riêng, khai báo có nguy cơ sai. Ngược lại, nếu ghi chú chỉ được lưu trong Room nội bộ và chưa bao giờ rời thiết bị, **Data safety không tự động coi đó là “collection”** theo định nghĩa truyền dữ liệu ra khỏi thiết bị. Tuy nhiên, chính sách quyền riêng tư vẫn cần nói trung thực về quyền truy cập/xử lý dữ liệu của app và những chức năng liên quan.

### Không bắt đầu bằng cách điền “Không” cho mọi ô

Quy trình thiếu bằng chứng:

```text
Mở Play Console → chọn "Không thu thập dữ liệu"
       ↓
Phát hành app → thêm SDK crash/analytics
       ↓
Không cập nhật Data safety / privacy policy
       ↓
SDK truyền dữ liệu mà khai báo vẫn "Không"
```

Quy trình có thể kiểm chứng:

```text
Xác định build phát hành và dependency lock
       ↓
Kiểm kê từng nguồn + đích + trường dữ liệu
       ↓
Đối chiếu mã nguồn, SDK docs và thử nghiệm mạng
       ↓
Phân loại collect/share/mục đích/optional/retention
       ↓
So với Data safety + privacy policy + consent UI
       ↓
Sửa hành vi hoặc sửa khai báo hợp lệ
       ↓
Lưu bằng chứng, review và kiểm tra mỗi release
```

Google Play nhấn mạnh nhà phát triển là bên chịu trách nhiệm về tính đầy đủ/chính xác của Data safety ngay cả khi Google kiểm duyệt ứng dụng; SDK có hướng dẫn khai báo vẫn **không thay người phát hành app xác nhận cách tích hợp SDK của mình**. Xem [hướng dẫn Google Play đối với SDK](https://support.google.com/googleplay/android-developer/answer/13326895).

## 2. Định nghĩa Data safety phải hiểu đúng trước khi phân loại

### 2.1. “Thu thập” là dữ liệu từ app được gửi ra khỏi thiết bị

Theo hướng dẫn Data safety, **collection** nhìn chung là **truyền dữ liệu người dùng từ ứng dụng ra khỏi thiết bị** — bao gồm dữ liệu gửi bởi **SDK**, thư viện hoặc WebView dưới quyền kiểm soát của app.

Ví dụ với sổ tay:

- Ghi chú chỉ lưu trong `Room`, không có đồng bộ, không gửi nội dung đi đâu: **không phải collection của nội dung ghi chú theo nghĩa truyền off-device trong Data safety**.
- `WorkManager` POST ghi chú lên backend của app để đồng bộ: **có collection đối với nội dung gửi**.
- SDK crash gửi stack trace và mã phiên cài đặt tới backend của nhà cung cấp: **có collection đối với những dữ liệu phù hợp thực tế được gửi**.
- SDK phân tích chỉ đếm sự kiện **trong RAM** rồi không gửi gì: không coi một cách máy móc là collection off-device; phải xác minh có gửi khi app bật lại hoặc theo batch không.
- SDK giữ `installationId` trên máy và gửi sau khi có mạng: dù lúc đang offline chưa phát request, tính năng gửi bền vững khi online vẫn phải được xét cho **hành vi phát hành tổng thể**.

Dữ liệu **giả danh (pseudonymous)** vẫn phải được đánh giá/khai báo nếu có thể liên kết hợp lý với người dùng hoặc thiết bị; một chuỗi ID không có tên thật không mặc nhiên là “ẩn danh hoàn toàn”.

### 2.2. “Chia sẻ” phụ thuộc bên nhận và mục đích, không chỉ domain

Trong Data safety, sharing là việc chuyển dữ liệu người dùng tới **third party**, có thể qua SDK, server-to-server hoặc trường hợp chuyển qua một ứng dụng khác trên cùng thiết bị. Những ngoại lệ có điều kiện được hướng dẫn nêu gồm: **service provider** xử lý theo chỉ dẫn của nhà phát triển, một số chuyển giao vì yêu cầu pháp lý, hành động do người dùng chủ động hoặc disclosure/consent phù hợp, và dữ liệu đã ẩn danh thực sự.

**Không được kết luận “không share” chỉ vì:**

- Dữ liệu gửi qua HTTPS;
- Nhà cung cấp SDK là tên quen thuộc;
- Đích gửi là `api.example.com` thuộc cùng công ty nhưng sau đó backend chuyển tiếp sang bên khác;
- Có privacy policy của nhà cung cấp;
- Người dùng đã cho phép một permission Android;
- Có hợp đồng gọi đối tác là “processor” nhưng thực tế đối tác dùng dữ liệu cho marketing của chính họ.

Nếu bên nhận chỉ xử lý theo yêu cầu/chỉ dẫn của nhà phát triển và đáp ứng định nghĩa service provider, chuyển giao ấy có thể thuộc ngoại lệ **không phải sharing trong biểu mẫu Data safety**, nhưng việc **collection** off-device và trách nhiệm cung cấp thông tin vẫn phải được đánh giá. Đừng biến ngoại lệ này thành một câu hứa “không dữ liệu nào ra khỏi thiết bị”.

### 2.3. Các ngoại lệ cần áp dụng rất thận trọng

| Trường hợp | Cách hiểu | Cách kiểm chứng |
| --- | --- | --- |
| **Chỉ xử lý trên thiết bị** | Không khai collection nếu dữ liệu thực sự không rời thiết bị. | Kiểm tra network và cả hàng đợi gửi sau offline. |
| **Ephemeral processing** | Dữ liệu gửi ra chỉ được xử lý tạm thời trong RAM đủ phục vụ request real-time, theo điều kiện cụ thể. | Kiểm tra hợp đồng backend, retention/log/analytics; **vẫn khai trong câu trả lời biểu mẫu khi được hỏi**, dù loại xử lý đạt điều kiện có thể không hiển thị là collection trong listing. |
| **Mã hóa đầu-cuối thật sự (E2EE)** | Theo hướng dẫn, một số dữ liệu mà cả nhà phát triển và trung gian không thể đọc, chỉ đầu cuối giữ khóa, có ngoại lệ. | Xem thiết kế quản lý khóa và điều kiện của chính sách; **TLS/HTTPS thông thường không phải E2EE**. |
| **Service provider** | Bên nhận chỉ xử lý thay nhà phát triển theo chỉ dẫn và điều kiện phù hợp. | Xem DPA/hợp đồng, mục đích sử dụng thực, subprocessors, quyền sử dụng lại. |
| **Người dùng chủ động chia sẻ** | Một số chuyển giao được người dùng chủ động mong đợi, ví dụ chọn xuất tài liệu sang ứng dụng khác, có thể không cần khai là sharing theo ngoại lệ. | Xem thao tác cụ thể và phạm vi dữ liệu, không suy diễn cho SDK tự gửi nền. |
| **Dữ liệu ẩn danh thật sự** | Không thể liên kết ngược tới cá nhân theo tiêu chuẩn áp dụng. | Kiểm tra khả năng tái nhận dạng từ mã ID, fingerprint và dữ liệu kết hợp. |

**Hai lưu ý:** (1) “Không hiển thị như sharing trong Data safety do ngoại lệ” không có nghĩa privacy policy được phép giấu toàn bộ bên xử lý; (2) “đã mã hóa trên đường truyền” là câu hỏi về **biện pháp bảo vệ dữ liệu được thu thập/chia sẻ**, không phải lý do xóa mọi data type khỏi biểu mẫu. Tham khảo chi tiết [Google Play — Data collection, sharing và data handling](https://support.google.com/googleplay/android-developer/answer/10787469).

### 2.4. Tùy chọn hay bắt buộc là thuộc tính của hành vi thực tế

Một trường data type chỉ nên được đánh dấu **optional** khi theo tiêu chí Google Play, **mọi người dùng ở mọi vùng/thiết bị liên quan** đều có khả năng không cung cấp hoặc không cho thu thập loại dữ liệu đó mà vẫn được sử dụng app theo điều kiện được nêu. Tùy chọn có thể đến từ opt-in/opt-out hợp lệ hoặc việc người dùng chủ động chọn cung cấp.

Ví dụ:

- App dùng offline được, chỉ thu thập email **nếu người dùng tự đăng nhập để sync**: có thể là optional nếu đúng ở mọi vùng/thiết bị.
- SDK analytics tự bật khi mở app, không có opt-out hoạt động thực tế: **không được khai optional** chỉ vì bạn đặt một checkbox chưa nối vào SDK.
- Dữ liệu cần thiết để cung cấp tính năng chính cho tất cả người dùng: thường là **required**.
- Nếu tắt tính năng analytics trong debug nhưng bật mặc định trong release, khai báo phải dựa trên **build được phân phối**, không chỉ debug.

## 3. Bản đồ luồng dữ liệu của ứng dụng ghi chú mẫu

Ứng dụng có các thành phần: Compose + ViewModel, Room notes/outbox, Preferences DataStore lưu lựa chọn UI, WorkManager đồng bộ, backend tài khoản, một SDK crash và một SDK analytics giả định.

```mermaid
flowchart LR
    U["Người dùng"] --> UI["Compose / ViewModel"]
    UI --> R["Room: notes + outbox"]
    UI --> P["DataStore: tùy chọn"]
    R --> W["WorkManager: đồng bộ pending"]
    W --> API["Backend của ứng dụng"]
    API --> DB["Server storage/backup"]
    UI -. "Sự kiện dùng ứng dụng" .-> A["SDK analytics giả định"]
    A --> ACloud["Backend SDK / đối tác"]
    UI -. "Crash, chẩn đoán" .-> C["SDK crash giả định"]
    C --> CCloud["Backend crash provider"]
    UI --> EX["SAF export do người dùng chọn"]
```

Mỗi mũi tên có thể chứa các **data type** khác nhau và mục đích khác nhau. Một domain có thể nhận nhiều loại dữ liệu; một data type có thể được truyền tới nhiều nơi. Do đó bảng kiểm kê phải có **một dòng cho mỗi luồng dữ liệu đủ phân biệt** thay vì một dòng chung “Ứng dụng kết nối mạng”.

### 3.1. Bảng inventory minh họa — chưa phải dữ liệu thực tế của app nào

| Mã | Nguồn → đích | Loại dữ liệu có thể xuất hiện | Trigger/mục đích | Rời thiết bị? | Bằng chứng cần kiểm |
| --- | --- | --- | --- | --- | --- |
| `F01` | UI → Room | Tiêu đề/nội dung ghi chú, cờ ghim | Người dùng lưu, chức năng sổ tay | Không, nếu chỉ lưu local | DAO/query, DB, network test offline |
| `F02` | UI → DataStore | Bộ lọc ghim, theme | Ghi tùy chọn | Không, nếu chỉ local | DataStore keys, backup/restore policy |
| `F03` | Room outbox → API app | Nội dung note, tài khoản/ID đồng bộ, revision | Đồng bộ khi có mạng | Có | Worker, HTTP contract, request capture |
| `F04` | API app → server storage/backup | Nội dung note, account ID, timestamp | Lưu và khôi phục giữa thiết bị | Đã rời thiết bị | Backend data flow, retention/backup |
| `F05` | SDK CrashY giả định → nhà cung cấp | Stack trace, diagnostic, installation ID nếu cấu hình gửi | Chẩn đoán crash | Chưa kết luận, cần test | SDK docs, config, traffic, sample report |
| `F06` | SDK TelemetryX giả định → nhà cung cấp | Event `screen_open`, thiết bị/installation ID nếu có | Phân tích sử dụng | Chưa kết luận, cần test | SDK init, event schema, traffic |
| `F07` | User chọn export → SAF document | Nội dung note trong JSON | Sao lưu do người dùng yêu cầu | Tùy vị trí/provider; có thể sang ứng dụng/cloud khác | ActivityResult, content URI, UX, provider |
| `F08` | App/SDK → log/crash metadata | Message, exception, extras | Debug/giám sát | Tùy log chỉ local hay được SDK upload | Log statements, crash SDK capture, release builds |

**“Có thể” không phải “đã xảy ra”.** Với `F05/F06`, bài yêu cầu kiểm tra SDK thực tế rồi mới điền Data safety. Với `F07`, cần đánh giá ngoại lệ user-initiated sharing; không gán mọi file người dùng tự xuất là “chia sẻ cho đối tác để quảng cáo”.

### 3.2. Bảng kiểm kê tối thiểu có thể đưa vào ticket release

```text
data_flow_id:
component_and_version:
build_variant_and_version_code:
trigger_and_default_enabled:
data_type_and_fields:
source:
destination_and_controller:
first_party_or_third_party_or_service_provider:
purpose:
off_device_yes_no_unknown:
sharing_yes_no_exception_unknown:
required_or_optional:
consent_or_permission_needed:
retention_and_deletion:
encryption_in_transit:
sdk_guidance_link_and_date:
code_location_and_test_evidence:
owner:
verification_status:
```

Không đưa email thật, access token, ghi chú thật hay định danh thiết bị thật vào ticket public chỉ để chứng minh data flow. Dùng dữ liệu test, ID giả, ảnh network đã che thông tin nhạy cảm và link bằng chứng được kiểm soát quyền.

## 4. Kiểm kê SDK và permission đúng với bản phát hành

Một SDK có thể được thêm trực tiếp trong `build.gradle.kts` hoặc đến gián tiếp từ một dependency khác. Cũng có SDK được đưa vào qua thư viện AAR hoặc tính năng dynamic feature. Do đó không thể chỉ nhìn hai dependency mà lập kết luận “không có third-party SDK”.

### 4.1. Danh sách phải ghi được version, vai trò và khả năng tự chạy

| Hạng mục | Cần tìm | Lý do |
| --- | --- | --- |
| Direct dependencies | Những `implementation(...)` và plugin dùng ở app/build variants. | Biết SDK nào được thêm chủ đích. |
| Transitive dependencies | Dependency graph và các AAR/SDK đi kèm. | Một thư viện có thể kéo theo SDK network/crash khác. |
| **Release runtime classpath** | Dependency thực tế của bản release định phát hành. | Debug và release có thể khác nhau về SDK/hành vi. |
| Merged Android Manifest | `uses-permission`, `provider`, `service`, `receiver`, metadata. | SDK có thể tự thêm permission hoặc `ContentProvider` để khởi tạo. |
| SDK initialization | `Application.onCreate`, startup provider, auto-init, remote config. | SDK có thể truyền dữ liệu **trước** lần người dùng nhấn đồng ý. |
| Build flavors/regions | `free/pro`, debug/release, remote flags, tài khoản test. | Data safety là khai báo cho **hành vi phân phối của app**, phải xét khác biệt tùy loại build/đối tượng. |
| SDK data safety guidance | Data types/purposes/retention, phiên bản áp dụng, tính năng tùy chọn. | SDK docs là bằng chứng gợi ý, **không phải tự động đúng với app**. |
| Vendor server/subprocessors | Đích nhận và mục đích xử lý thực tế. | Phân biệt first party, service provider và third-party sharing. |

Trong Android Studio, có thể dùng công cụ xem **Merged Manifest**, APK/App Bundle Analyzer, dependency graph và [Google Play SDK Index](https://developer.android.com/distribute/sdk-index). SDK Index hiển thị tín hiệu về SDK và có thể liên kết hướng dẫn khai báo dữ liệu của nhà cung cấp; **không bảo đảm mọi SDK đều có trong Index**, cũng không thay thế việc tự kiểm chứng gói app thực sự cài. Xem thêm [Google Play — Using SDKs safely and securely](https://support.google.com/googleplay/android-developer/answer/13326895).

### 4.2. Các lệnh kiểm tra cho dự án mẫu

Các lệnh dưới đây là **ví dụ để người học chạy trên dự án của chính họ**, không phải lệnh đã chạy trên workspace bài học:

```powershell
# Trong thư mục gốc dự án có Gradle Wrapper.
.\gradlew.bat :app:dependencies --configuration releaseRuntimeClasspath

# Tìm lý do một SDK cụ thể xuất hiện trong release:
.\gradlew.bat :app:dependencyInsight --configuration releaseRuntimeClasspath --dependency ten-thu-vien

# Build để Android Studio/AGP sinh merged manifest phù hợp variant:
.\gradlew.bat :app:assembleRelease
```

Các tên module, variant và `--configuration` thay đổi theo project. Không chạy `assembleRelease` để suy rằng upload Play đã xảy ra; đây chỉ là bước build cục bộ. Không dùng Gradle output như bằng chứng **duy nhất** về hành vi SDK: phải kiểm tra runtime và cấu hình chức năng.

Ví dụ một dòng trong merged manifest đáng xem:

```xml
<!-- Mẫu minh họa: xem nguồn khai báo thực tế khi merged. -->
<uses-permission android:name="android.permission.INTERNET" />
<provider
    android:name="com.example.sdk.AutoInitProvider"
    android:authorities="com.example.app.sdk-init"
    android:exported="false" />
```

`com.example.sdk.AutoInitProvider` là **tên giả định**, không phải class có thật. Nó cho thấy lý do phải kiểm tra auto-initialization; không được chỉ đặt `analyticsEnabled=false` trong màn Settings rồi tuyên bố SDK chưa gửi gì. Mặt khác, **permission INTERNET không chứng minh một loại dữ liệu cụ thể đã được gửi**; nó chỉ cho biết app có đường thực hiện request mạng.

## 5. Thu thập bằng chứng hành vi thay vì chỉ tin tài liệu SDK

Một bản audit đáng tin không dựa vào một nguồn duy nhất. Tài liệu nhà cung cấp có thể mô tả **mọi tính năng có thể thu thập**, nhưng app chỉ bật một phần. Ngược lại, một SDK có thể **auto-initialize hoặc upload theo lô** mà người tích hợp không thấy trực tiếp trong ViewModel.

### 5.1. Bốn nguồn bằng chứng nên ghép lại

| Nguồn | Có thể chứng minh gì? | Chưa chứng minh gì? |
| --- | --- | --- |
| Mã nguồn/configuration | Có đường gửi event, bật SDK, gán custom keys, mở permission, gọi HTTP. | SDK có thể tự chạy ở code thư viện hoặc nhánh remote config khác. |
| Dependency + merged manifest | SDK/version nào và component/quyền nào nằm trong build. | Có chắc một loại dữ liệu đã được truyền hay không. |
| SDK Index/vendor disclosure/DPA | Nhà cung cấp công bố kiểu dữ liệu, mục đích, cách lưu và vai trò xử lý. | Cách SDK đó được cấu hình **trong phiên bản app của bạn**. |
| Runtime network/backend evidence | Request thực tế khi chạy kịch bản test, destination, thời điểm, loại payload nếu quan sát được. | Toàn bộ nhánh/chức năng/thiết bị/quốc gia tương lai nếu test chưa bao phủ. |

Tài liệu SDK phải ghi **link, thời điểm kiểm tra và phạm vi phiên bản**. Nếu bản build dùng SDK 4.x nhưng hướng dẫn chỉ mô tả 3.x hoặc bản beta, cần kiểm chứng thêm. Không lấy một screenshot quảng cáo SDK thay cho data disclosure chính thức.

### 5.2. Kịch bản thử nghiệm mạng cần bao gồm “trước khi người dùng làm gì”

Với mỗi build/variant cần kiểm tra, tạo một bộ kịch bản tối thiểu:

1. **Fresh install/cold start:** không đăng nhập, không cấp permission, không đồng ý analytics.
2. **Từ chối analytics:** mở app, điều hướng vài màn và đóng/mở lại; có request analytics ngoài ý muốn không?
3. **Bật analytics hợp lệ:** kiểm tra type/purpose/destination khớp mô tả, không gửi nội dung note ngoài yêu cầu.
4. **Tắt analytics sau khi bật:** đảm bảo SDK dừng gửi các event mới theo chính sách; làm rõ dữ liệu đã thu thập trước đó và cơ chế xóa nếu có.
5. **Đăng nhập và tạo ghi chú:** note được lưu Room; kiểm tra liệu đã upload ngay hay chờ `WorkManager` theo chính sách.
6. **Offline rồi online:** tạo note trong lúc offline, tắt/mở mạng; quan sát cả **outbox retry lẫn SDK buffer flush**.
7. **Trigger crash giả trong bản kiểm thử riêng:** xem báo cáo có chứa title/content, URL query, token hoặc installation ID không.
8. **Chuyển tài khoản A→B/đăng xuất:** request SDK và Worker có tự gắn ID/tài khoản cũ vào phiên mới không?
9. **App background / process restart:** SDK có gửi batch khi ứng dụng không hiển thị hoặc sau lần mở sau không?
10. **Phiên bản phát hành thực tế:** cấu hình manifest, minify, init và feature flags có khác bản debug không?

Dùng tài khoản, ghi chú và máy test. Nếu test bắt request HTTPS thông qua proxy, chỉ cài CA test vào **cấu hình debug/QA phù hợp** và được phép; **không bỏ TLS validation, certificate pinning hoặc kiểm tra chứng chỉ trong bản release để audit**. Một SDK có certificate pinning có thể cần tooling hoặc log chính thức của vendor để chứng minh payload; không kết luận “không gửi gì” khi công cụ bắt gói không giải mã được nội dung.

### 5.3. Kiểm tra request theo cả ứng dụng lẫn server

Một bản ghi bằng chứng ví dụ:

```text
FLOW_ID: F06
BUILD: release candidate 1.8.0 / variant freeRelease
SDK: TelemetryX 4.2 (giả định)
SCENARIO: fresh install, chưa có đồng ý analytics
OBSERVED: POST đến metrics.vendor.example (domain giả định)
PAYLOAD_CATEGORY: installation ID + screen_open
CONFIDENCE: high (đã kiểm tra test payload / SDK logs)
EXPECTED_POLICY: analytics chỉ sau opt-in
RESULT: FAIL — gửi trước khi có consent
REMEDIATION: tắt auto-init, chặn collection trước opt-in
RETEST: chưa chạy
```

Bằng chứng tốt trả lời được: **trường nào, bên nhận nào, mục đích nào, trước/sau sự kiện nào, phiên bản SDK nào, người dùng có lựa chọn gì**. Cần thêm server-side log/retention/DPA vì việc một gói mạng đi qua HTTPS không cho biết nó được lưu 7 ngày hay 3 năm hoặc dùng lại cho quảng cáo.

**Không gửi raw PCAP/payload chứa dữ liệu cá nhân thực** vào ticket truy cập rộng. Dùng dữ liệu giả, che token/cookie/ID và quản lý quyền truy cập trace. Nếu kết quả **chưa chắc chắn**, để trạng thái `UNKNOWN / NEEDS_VENDOR_CONFIRMATION`, không mặc định “No”.

### 5.4. Kiểm tra những đường dữ liệu bị bỏ quên

- **Android Auto Backup:** database/SharedPreferences có thể được sao lưu/khôi phục theo cấu hình hệ thống; nếu sản phẩm hứa “chỉ trên thiết bị”, kiểm tra backup rules và hành vi thực, không chỉ network Retrofit.
- **Push/notification:** token push, notification payload và SDK gửi thông tin đăng ký thiết bị; cần xem type/recipient/purpose.
- **Crash breadcrumbs/custom keys:** một tên màn hình có thể vô hại; đưa tiêu đề ghi chú, email, account ID vào breadcrumb làm thay đổi dữ liệu SDK thực tế nhận.
- **Logging HTTP:** interceptor log request/response body khi debug và SDK crash thu Logcat có thể mang note/token vào báo cáo.
- **WebView:** nếu app kiểm soát nội dung web được tải, data flow của WebView có thể nằm trong phạm vi Data safety.
- **Deep link/share sheet/SAF export:** người dùng chủ động chuyển tài liệu khác với một SDK tự gửi note trong nền; cần đánh giá theo từng use case.
- **Remote config/A-B test:** tính năng mới bật từ server có thể thay đổi hành vi thu thập **mà không phát hành APK mới**; audit cũng phải bao trùm cấu hình có thể được bật.

## 6. Ánh xạ data flow sang Data safety của Google Play

Data safety không yêu cầu “liệt kê mọi database column”, mà yêu cầu **loại dữ liệu và thực hành xử lý**, ví dụ các nhóm trong [danh mục chính thức](https://support.google.com/googleplay/android-developer/answer/10787469): Personal info (email/user IDs), App activity (app interactions, other user-generated content), Files and docs, App info and performance (crash logs/diagnostics), Device or other IDs, Location, v.v.

Không được ép mọi cột vào một nhóm chỉ vì tên cột. Phải xét bản chất dữ liệu, nội dung thực gửi và định nghĩa chi tiết của Google Play. Một ghi chú dạng text tự do thường phù hợp **Other user-generated content**, còn tệp tài liệu/người dùng gửi có thể liên quan nhóm **Files and docs**; app thực tế cần xem đặc điểm dữ liệu và danh mục mới nhất trước khi chốt.

### 6.1. Ma trận quyết định minh họa — cần dữ liệu kiểm chứng trước khi dùng thật

| Luồng | Data type có thể cần khai | “Collected”? | “Shared”? | Mục đích ví dụ | Kết luận |
| --- | --- | --- | --- | --- | --- |
| `F01` note chỉ ở Room | Other user-generated content (nếu có truyền) | **Không** khi chỉ local | Không nếu không chuyển giao | App functionality | Không đánh dấu “collected” cho bản note **chưa rời thiết bị**; vẫn giải thích lưu local trong privacy policy khi cần. |
| `F03` đồng bộ note lên server app | Other user-generated content, User IDs (nếu gửi) | **Có** | Phụ thuộc có chuyển cho bên thứ ba không | App functionality / Account management | Phải khai data type thực gửi, kể cả khi WorkManager chỉ upload lúc online. |
| `F05` SDK crash gửi stack trace | Crash logs; Diagnostics; Device or other IDs nếu thực tế có | **Có** theo trường gửi | Phụ thuộc vai trò provider và bên nhận | Analytics / App functionality, tùy định nghĩa | Cần SDK docs, sample payload và hợp đồng; không mặc định mọi crash SDK đều gửi cùng trường. |
| `F06` SDK event + installation ID | App interactions; Device or other IDs | **Có** nếu truyền | Có thể có third-party sharing; xét service provider/ngoại lệ | Analytics | Nếu mặc định bật, không tự gắn optional khi không có opt-out thực. |
| `F07` tệp JSON do user chọn xuất | Files and docs / Other user-generated content theo loại thực tế | Xét kênh/đích và định nghĩa collection | Có thể áp ngoại lệ hành động user-initiated | User action / App functionality | Không nhập nhằng “người dùng tự xuất” với SDK tự upload dữ liệu. |
| `F08` nội dung note lọt vào SDK crash custom key | Other user-generated content + crash-related data | **Có**, nếu SDK upload | Phụ thuộc nhận dữ liệu | Diagnostics | Phải bỏ dữ liệu nhạy cảm khỏi custom key và điều chỉnh khai báo nếu đã thu thập. |

**Không đồng nhất mục đích “Crash logs” với data type “Crash logs”.** Data type là **cái gì được gửi**, purpose là **vì sao gửi**. Nếu stack trace chứa email/ghi chú vì ứng dụng cố tình gắn chúng vào custom keys, cần đánh giá thêm các data type đó; không che tất cả dưới một lựa chọn `Crash logs`.

### 6.2. Một data type có thể có nhiều mục đích và nhiều bên nhận

Ví dụ installation ID có thể vừa dùng để chẩn đoán crash vừa phân tích số phiên sử dụng. Trong biểu mẫu phải khai phù hợp theo **tất cả hành vi thực** được cung cấp bởi build phân phối. Tương tự, email dùng để đăng nhập và cũng gửi đến một nền tảng marketing (nếu có) không thể chỉ ghi mục đích `Account management`.

Không lấy mục đích của **một hàm Kotlin** để quyết định mục đích của **toàn bộ SDK/backend**. Có thể một vendor nhận event analytics cho developer rồi sử dụng lại theo chính sách riêng. Khi chưa biết rõ, cần hỏi vendor và kiểm tra hợp đồng trước khi điền sharing.

### 6.3. Những câu hỏi cần trả lời trong form

Tùy loại dữ liệu và màn hình Play Console tại thời điểm khai, cần xét:

1. App có **collect** và/hoặc **share** loại dữ liệu này không?
2. Dữ liệu được thu thập để phục vụ **mục đích nào**: app functionality, analytics, account management, personalization, advertising/marketing, security/fraud, developer communications...?
3. Đây là dữ liệu người dùng có thể **không cung cấp/không cho thu** hay là bắt buộc đối với app theo tiêu chí biểu mẫu?
4. Dữ liệu có được **xử lý tạm thời (ephemeral)** theo định nghĩa hẹp không?
5. Dữ liệu truyền từ thiết bị tới server có được **mã hóa khi truyền** theo tiêu chuẩn/khả năng thực tế của tất cả đường gửi liên quan không?
6. Người dùng có thể **yêu cầu xóa dữ liệu** bằng cơ chế được mô tả và thực thi không?
7. Data safety và privacy policy có nhất quán về **loại dữ liệu, bên nhận và mục đích** không?
8. Có SDK/feature flag nào khiến câu trả lời thay đổi ở một region, flavor, phiên bản SDK hoặc tài khoản không?

Biểu mẫu được khai cho app theo package/release scope của Google Play; **không được lấy cấu hình của một thiết bị test làm đại diện cho tất cả người dùng**. Nếu một data type chỉ xuất hiện ở một cohort/phân vùng và vẫn thuộc app được phân phối, phải đánh giá theo hướng dẫn để không vô tình khai thiếu.

### 6.4. Một số kết luận sai thường gặp

| Phát biểu | Vì sao có vấn đề |
| --- | --- |
| “Room là database nên phải khai toàn bộ trường như đã collect.” | Collection trong Data safety tập trung vào dữ liệu gửi **off-device**; local-only không tự thành collected. |
| “SDK chỉ gửi mã thiết bị, không phải dữ liệu cá nhân.” | Device IDs và pseudonymous IDs vẫn có thể thuộc data type phải khai. |
| “App gửi note tới server của chính mình nên không thu thập.” | Gửi tới server **của mình** vẫn là collection off-device. |
| “Mọi request tới vendor đều là shared.” | Cần xét định nghĩa service provider và ngoại lệ áp dụng; không được đoán. |
| “SDK dùng TLS nên không cần khai dữ liệu nó gửi.” | TLS chỉ bảo vệ **đường truyền**, không phải E2EE hay ngoại lệ collection. |
| “Bật một checkbox trong Settings là tự động optional.” | Tùy chọn phải hoạt động thực tế cho người dùng, ở mọi phạm vi cần xét; SDK tự gửi trước consent vẫn có thể là bắt buộc/không phù hợp policy. |
| “Không thấy request trong 30 giây là SDK không collect.” | Có thể bị batch, offline queue, delayed startup, background flush hoặc SDK dùng kênh không được proxy quan sát. |
| “Đã nộp form năm trước nên không cần rà khi nâng SDK.” | SDK version, feature flags và backend purpose/retention có thể thay đổi. |

## 7. Đồng ý trong ứng dụng, quyền Android và Privacy Policy không thay thế nhau

Có ít nhất **ba lớp** mà nhà phát triển phải kiểm tra độc lập:

| Lớp | Vai trò | Ví dụ |
| --- | --- | --- |
| Android runtime permission | Hệ thống cấp quyền truy cập API/tài nguyên được bảo vệ. | Xin camera/location nếu app thực sự cần tính năng đó. |
| Prominent in-app disclosure / consent (khi policy yêu cầu) | Người dùng biết loại dữ liệu, mục đích và bên nhận, đồng ý bằng hành động rõ ràng trước thu thập. | Thông báo trước một hành vi xử lý dữ liệu nhạy cảm vượt kỳ vọng thông thường. |
| Privacy policy + Data safety | Thông tin công khai, có thể truy cập về dữ liệu và chính sách xử lý, phù hợp biểu mẫu Play. | Link privacy policy trong app và Play Console, khai loại dữ liệu theo hành vi. |

**Runtime permission không đồng nghĩa người dùng đã đồng ý cho mọi mục đích xử lý**, đặc biệt SDK phục vụ quảng cáo hay thu thập không nằm trong kỳ vọng tính năng. Ngược lại, văn bản privacy policy **không thay thế** dialog disclosure/consent trong ứng dụng khi Google Play yêu cầu nó.

Theo [User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311), nếu việc truy cập/thu thập/sử dụng/chia sẻ dữ liệu cá nhân và nhạy cảm **không nằm trong kỳ vọng hợp lý** của người dùng, có thể cần **prominent disclosure trong luồng sử dụng thông thường** và **affirmative consent** trước khi bắt đầu truy cập/thu thập. Người dùng bấm Back, để dialog tự đóng hoặc tiếp tục dùng app **không phải sự đồng ý khẳng định**. Đồng thời phải tuân thủ các quy tắc pháp lý về cơ sở xử lý và consent nơi phát hành.

### 7.1. Privacy policy phải chính xác và dễ tìm

Một privacy policy đáp ứng hướng dẫn Google Play cần đề cập rõ, phù hợp app:

- Ai là đơn vị phát hành/đơn vị chịu trách nhiệm, tên ứng dụng và kênh liên hệ về dữ liệu;
- Những nhóm dữ liệu app **truy cập, thu thập, dùng và chia sẻ**, bao gồm cả SDK, server xử lý và mục đích;
- Các biện pháp bảo vệ dữ liệu cá nhân/nhạy cảm và xử lý khi truyền;
- Cách dữ liệu được **giữ lại, xóa và yêu cầu xóa**;
- Những quyền/lựa chọn/đồng ý có liên quan và cách thay đổi chúng;
- Các dịch vụ/đối tác xử lý dữ liệu và link chính sách bổ sung khi cần.

Google Play yêu cầu mọi app có đường dẫn privacy policy **trong Play Console** và **trong app**; ngay cả app không thu thập dữ liệu vẫn cần chính sách phù hợp. Trang phải có URL công khai đang hoạt động, không bị khóa theo địa lý/đăng nhập và **không phải tệp PDF** theo yêu cầu nêu trong chính sách.

Với ứng dụng ghi chú, một mô tả dễ hiểu nên phân biệt:

> “Ghi chú được lưu trên thiết bị để sử dụng ngoại tuyến. Khi bạn bật đồng bộ, ứng dụng truyền nội dung ghi chú và thông tin tài khoản cần thiết tới hệ thống máy chủ để đồng bộ giữa thiết bị. Nếu bật phân tích sử dụng (nếu có), ứng dụng có thể gửi các sự kiện sử dụng theo mô tả riêng. Báo cáo lỗi có thể chứa dữ liệu chẩn đoán và định danh cài đặt tùy SDK/cấu hình.”

Đây chỉ là **cấu trúc ví dụ**, không thể sao chép vào privacy policy của app thật trước khi kiểm chứng. Nếu SDK gửi dữ liệu theo mặc định, không được viết “nếu bật” cho hành vi vốn xảy ra trước khi người dùng lựa chọn.

### 7.2. Sự nhất quán quan trọng hơn câu chữ đẹp

Ví dụ một mâu thuẫn cần sửa:

```text
Data safety: "Không thu thập Device or other IDs".
Privacy policy: "SDK phân tích gửi installation ID".
Network test: POST installation ID tới vendor endpoint.

Kết quả audit: FAIL — hành vi và các khai báo không khớp.
```

Chỉ sửa privacy policy nhưng giữ Data safety sai thì vẫn chưa đủ. Chỉ chọn thêm checkbox trong form trong khi SDK thu thập dữ liệu nhạy cảm trước khi disclosure/consent bắt buộc thì cũng chưa giải quyết **hành vi vi phạm**. Phải điều chỉnh **cả code/configuration, quyền, lựa chọn người dùng và khai báo**.

## 8. Thiết kế SDK tùy chọn: không gửi trước đồng ý và không làm lộ nội dung ghi chú

Giả sử sản phẩm có một SDK analytics **tùy chọn**. Người dùng có thể dùng toàn bộ chức năng ghi chú cục bộ mà không bật analytics. Yêu cầu của thiết kế này là **mặc định không thu thập analytics cho đến khi lựa chọn hợp lệ được biết**. Nếu có một hành vi xử lý dữ liệu mà policy yêu cầu disclosure/consent trước khi bắt đầu, màn UI cần đáp ứng yêu cầu đó; một toggle chung trong Settings **không thay thế** mọi yêu cầu consent.

### 8.1. Lưu lựa chọn nhỏ trong Preferences DataStore

```kotlin
// data/privacy/PrivacyPreferences.kt
import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

// Khai báo delegate một lần cho mỗi file DataStore trong process.
private val Context.privacyDataStore by preferencesDataStore(
    name = "privacy_preferences"
)

private val ANALYTICS_ALLOWED =
    booleanPreferencesKey("analytics_allowed")

class PrivacyPreferences(context: Context) {
    private val appContext = context.applicationContext

    // Chưa có giá trị nghĩa là chưa opt-in, mặc định false.
    val analyticsAllowed: Flow<Boolean> =
        appContext.privacyDataStore.data.map { preferences ->
            preferences[ANALYTICS_ALLOWED] ?: false
        }

    suspend fun setAnalyticsAllowed(allow: Boolean) {
        appContext.privacyDataStore.edit { preferences ->
            preferences[ANALYTICS_ALLOWED] = allow
        }
    }
}
```

Lựa chọn này là **dữ liệu cấu hình nhỏ**, đúng loại công việc của DataStore. Không lưu access token, toàn bộ ghi chú hoặc lịch sử network trong cùng một key string. Nếu người dùng cần thực hiện quyền xóa dữ liệu analytics **đã gửi lên vendor**, việc đổi flag DataStore **không đồng nghĩa đã xóa dữ liệu phía vendor**.

Nếu DataStore không đọc được hoặc dữ liệu chưa sẵn sàng, SDK tùy chọn phải ở trạng thái **disabled mặc định** theo chính sách thiết kế, không suy `null` là đã đồng ý.

### 8.2. Rào chắn cho event analytics có dữ liệu tối thiểu

```kotlin
// data/privacy/PrivacyAwareAnalytics.kt
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

interface AnalyticsAdapter {
    // Phải được SDK vendor hỗ trợ và có ngữ nghĩa rõ ràng.
    fun setCollectionEnabled(enabled: Boolean)
    fun logEvent(name: String)
}

class PrivacyAwareAnalytics(
    private val sdk: AnalyticsAdapter
) {
    private val mutex = Mutex()
    private var allowed = false

    suspend fun applyConsent(allow: Boolean) {
        mutex.withLock {
            // Không đẩy event trong khoảng chuyển trạng thái.
            allowed = false
            sdk.setCollectionEnabled(false)

            if (allow) {
                sdk.setCollectionEnabled(true)
                allowed = true
            }
        }
    }

    suspend fun logNotesListOpened() {
        mutex.withLock {
            if (allowed) {
                // Chỉ tên event tĩnh, không gửi note title/email.
                sdk.logEvent("notes_list_opened")
            }
        }
    }
}
```

Ở đây `PrivacyAwareAnalytics` chỉ cho gửi một tên event **cố định**, không tự chuyển `NoteEntity`, nội dung ghi chú, search query hoặc access token thành thuộc tính event. `Mutex` tuần tự hóa lựa chọn và lệnh log trong phần code này. Nhưng một SDK có thể tự phát **installation event, ID hoặc session event** ngoài `logEvent`; wrapper **không tự chặn** những đường do SDK tự khởi tạo.

**Điều kiện triển khai bắt buộc trước khi coi “mặc định tắt” là thật:**

1. Kiểm tra SDK có tự khởi tạo qua `ContentProvider`/AndroidX Startup hoặc manifest metadata trước `Application.onCreate()` hay không.
2. Nếu có, đặt cấu hình **disable auto collection ở thời điểm sớm nhất theo tài liệu SDK**, chứ không chỉ gọi `setCollectionEnabled(false)` sau khi SDK đã gửi request.
3. Chỉ bật collection sau khi người dùng thực hiện lựa chọn hợp lệ và trạng thái được áp dụng; trên cold start phải tiếp tục tắt cho đến khi biết preference.
4. Khi người dùng rút đồng ý, chặn event mới **ngay**, đồng thời dùng API vendor để xử lý batch đã queue, user identifiers và yêu cầu xóa dữ liệu nếu chính sách yêu cầu/SDK hỗ trợ.
5. Thử cả offline→online: SDK có thể tích event trước đó rồi gửi muộn dù toggle đã tắt, tùy ngữ nghĩa API vendor.
6. Không bật một bản SDK không thể tuân theo hành vi đồng ý/opt-out mà sản phẩm đã cam kết; thay phiên bản/nhà cung cấp hoặc loại SDK đó.
7. Cập nhật Privacy Policy/Data safety dựa trên **hành vi đã kiểm thử**, không dựa trên dự kiến `allow = false`.

### 8.3. Kết nối ViewModel và Compose: toggle không được chỉ thay chữ

```kotlin
// ui/PrivacySettingsViewModel.kt — minh họa wiring.
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

class PrivacySettingsViewModel(
    private val preferences: PrivacyPreferences,
    private val analytics: PrivacyAwareAnalytics
) : ViewModel() {

    val analyticsAllowed = preferences.analyticsAllowed

    fun onAnalyticsChoiceChanged(allow: Boolean) {
        viewModelScope.launch {
            try {
                if (!allow) {
                    // Chặn event mới trước khi ghi trạng thái từ chối.
                    analytics.applyConsent(false)
                    preferences.setAnalyticsAllowed(false)
                } else {
                    // Lựa chọn chỉ có hiệu lực khi đã đáp ứng
                    // disclosure/consent theo quy định áp dụng.
                    preferences.setAnalyticsAllowed(true)
                    analytics.applyConsent(true)
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                // Cần state lỗi và cho thử lại; không tự
                // coi lựa chọn đã được áp dụng khi ghi thất bại.
                analytics.applyConsent(false)
            }
        }
    }
}
```

Đây là **đoạn minh họa khung ViewModel**, không phải bản production hoàn thiện cho state giao diện và recovery. Vòng `catch` cần xử lý riêng lỗi I/O/DataStore/SDK và đưa ra trạng thái lỗi nhất quán; không hiển thị thành công nếu preference hoặc SDK apply bị lỗi. Ứng dụng thực phải dùng một coordinator ở application scope để **áp dụng preference khi khởi động**, và kiểm soát SDK trước khi màn Settings được mở. Nếu chỉ gọi phương thức trên khi người dùng bấm toggle, giá trị đã lưu từ lần chạy trước chưa được áp dụng khi app khởi động.

Ví dụ composable thu nhận trạng thái đã được ViewModel cung cấp:

```kotlin
// Phần thân @Composable, dùng Material 3.
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun AnalyticsPreferenceRow(
    enabled: Boolean,
    onEnabledChange: (Boolean) -> Unit
) {
    Text("Cho phép phân tích sử dụng tùy chọn")
    Switch(
        checked = enabled,
        onCheckedChange = onEnabledChange
    )
}
```

Nếu policy yêu cầu **prominent disclosure + affirmative consent**, UI bật tính năng phải có disclosure rõ ràng trước khi áp dụng consent, không được mặc định coi việc chạm vào một toggle thiếu thông tin là đủ. `onEnabledChange` cũng cần phân biệt trạng thái “đang lưu lựa chọn” với “đã áp dụng” trong sản phẩm hoàn chỉnh.

### 8.4. Gửi ít dữ liệu còn quan trọng hơn một công tắc

Không nên gắn những thông tin dưới đây vào event analytics trừ khi thực sự cần, hợp lệ, được thông báo/đồng ý đúng phạm vi và được bảo vệ:

```kotlin
// SAI cho analytics dùng để đếm lượt mở màn.
analytics.logEvent("note_opened", mapOf(
    "title" to note.title,
    "content" to note.content,
    "access_token" to token
))

// Tối thiểu hơn: một event đã kiểm tra không có dữ liệu note.
privacyAwareAnalytics.logNotesListOpened()
```

Đoạn “sai” dùng chữ ký `logEvent(name, params)` giả định, chỉ là phản mẫu minh họa chứ không thuộc `AnalyticsAdapter` ở trên. Lời gọi thứ hai là API có thật của wrapper ví dụ. **Ngay cả event chỉ có tên cũng có thể được SDK gắn thêm ID/timestamp/thiết bị tự động**, nên vẫn phải kiểm tra SDK payload và data type được gửi.

## 9. Room, WorkManager và tình huống “offline” dễ gây khai báo sai

Ứng dụng đã dùng Room cho ghi chú và outbox. Khi mất mạng, dữ liệu vẫn ở Room; khi mạng trở lại, `WorkManager` có thể tự upload.

### 9.1. Local-first không có nghĩa local-only

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant DB as Room + Outbox
    participant W as WorkManager
    participant S as Server
    U->>DB: Lưu note A lúc offline
    DB-->>U: Đã lưu trên thiết bị
    Note over W,S: Không có mạng, chưa upload
    W->>DB: Đọc operation chờ
    W->>S: POST note A khi có kết nối
    S-->>W: ACK theo operation ID
    W->>DB: Xóa đúng pending operation
```

Đối với **Data safety của app có tính năng sync**, việc note **cuối cùng rời thiết bị** là hành vi cần xét, dù thời điểm người dùng đang ở chế độ máy bay thì không có packet. Không đánh dấu “không thu thập ghi chú” chỉ vì lúc đo với mạng tắt, `Room` đang chứa mọi bản nháp.

### 9.2. WorkManager input/log có thể tạo một luồng dữ liệu khác

Một Worker tốt thường đọc note từ Room khi cần, chỉ nhận metadata nhỏ (ví dụ operation ID). Nếu tác giả đưa `note.content` vào WorkManager `Data`, đó là một nơi lưu bổ sung trong DB nội bộ của WorkManager; bản thân việc lưu đó **chưa nhất thiết là collection off-device**, nhưng làm tăng diện tích dữ liệu nhạy cảm, nguy cơ logging/backup và khó xóa. Cần đánh giá cả tiến trình xóa dữ liệu và các hệ thống sao lưu liên quan.

```kotlin
// Phản mẫu: nhét nội dung nhạy cảm vào metadata/log.
workDataOf(
    "noteBody" to note.content,
    "userEmail" to user.email
)

// Hướng tốt hơn: Worker đọc dữ liệu từ Room đã phân vùng.
workDataOf("pendingOperationId" to operationId)
```

`operationId` cũng có thể là mã định danh có thể liên kết, nên không tự coi nó vô hại trong mọi log. Và dù Worker chỉ gửi một ID, backend/SDK vẫn có thể nhận `User ID` hoặc dữ liệu khác từ HTTP headers, request metadata, telemetry.

### 9.3. Phân vùng account và xử lý lỗi không được tạo rò rỉ thứ cấp

Khi người dùng đổi tài khoản A→B, không được để outbox/Worker A tự lấy token B, gửi note A lên tài khoản B rồi tiếp tục tuyên bố “chỉ dùng dữ liệu cho đồng bộ đúng chủ sở hữu”. Đây là lỗi **cả an toàn dữ liệu lẫn tính toàn vẹn**, không chỉ lỗi UI.

Cũng không nên đưa message lỗi chứa `title`, `email` hay access token vào crash SDK chỉ để dễ debug. Có thể log các nhãn kỹ thuật đã kiểm soát như `operationStatus = "RETRY_WAIT"` và `httpStatus = 503`, đồng thời kiểm tra vendor có tự bổ sung installation ID.

### 9.4. Một hàm kiểm tra event để tránh đưa ghi chú vào log

```kotlin
// data/diagnostics/PrivacySafeLog.kt
import android.util.Log

enum class SyncEventCode {
    ENQUEUED,
    RETRY_WAIT,
    ACKED,
    REQUIRES_LOGIN
}

fun logSyncState(
    event: SyncEventCode,
    pendingCount: Int
) {
    Log.i(
        "NotesSync",
        "event=${event.name} pending_count=$pendingCount"
    )
}
```

Hàm này cố ý **không nhận `NoteEntity`, email hoặc exception body**. Nó vẫn cần xem chính sách log release và có nên log hay không. Nếu SDK báo crash tự động thu Logcat, cần đánh giá nơi dữ liệu log có thể chuyển tiếp. Giới hạn tham số ở tầng API giúp hạn chế việc lập trình viên vô tình log nội dung note.

## 10. Lưu giữ, quyền xóa và quyền riêng tư khi đăng xuất

Một khai báo chỉ nói **“chúng tôi thu thập crash logs”** chưa đủ để biết thông tin đó tồn tại bao lâu hoặc có được xóa khi người dùng yêu cầu không. Một bản kiểm kê dữ liệu cần theo dõi **toàn bộ vòng đời**: tạo → lưu local → truyền → xử lý → sao lưu → hết hạn/xóa → xác nhận thực thi.

### 10.1. Bảng retention minh họa

| Dữ liệu | Nơi lưu | Khi nào sinh | Điều kiện xóa cần kiểm chứng | Rủi ro bỏ sót |
| --- | --- | --- | --- | --- |
| Ghi chú Room | Database local theo account | Tạo/sửa note | Xóa note hoặc xóa dữ liệu account theo chính sách | Outbox, cache, tệp đính kèm còn bản sao |
| Ghi chú server | Database/backup của backend | Bật sync và upload thành công | Yêu cầu xóa account/note, thời hạn lưu và backup policy | DB chính xóa nhưng backup/subprocessor vẫn lưu |
| Outbox Room | Pending sync | Lưu note khi offline | ACK hợp lệ hoặc chính sách xử lý tài khoản/xóa dữ liệu | Worker retry lại note đã yêu cầu xóa |
| Analytics events | SDK buffer/server vendor | Khi bật analytics theo lựa chọn | Vendor retention, reset ID, delete API nếu có | Tắt toggle chỉ ngừng **event mới**, dữ liệu cũ vẫn còn |
| Crash reports | SDK/server vendor | Có crash hoặc event chẩn đoán | Thời hạn mặc định, quy trình xóa, ID scope | Stack trace chứa dữ liệu note/email |
| Export JSON | URI do người dùng chọn | Người dùng chủ động xuất | App có thể không kiểm soát tài liệu sau khi xuất | Xóa tài khoản app không xóa file trên Drive/USB do user tạo |
| Dữ liệu DataStore | File prefs của app | Người dùng chọn cấu hình | Theo chính sách reset/logout/clear data | Preference phục hồi qua backup khác mong đợi |

Đây là danh sách **câu hỏi audit**, không phải một lịch xóa hợp pháp mặc định. Thời gian lưu cụ thể, các ngoại lệ pháp lý và điều khoản đối tác phải được xác minh theo sản phẩm và nơi hoạt động.

### 10.2. Tài khoản được tạo trong app: xóa tài khoản phải là luồng thật

Theo [User Data policy của Google Play](https://support.google.com/googleplay/android-developer/answer/10144311), những app cho phép tạo tài khoản thuộc phạm vi yêu cầu phải có cách **yêu cầu xóa tài khoản trong app** và **trên một tài nguyên web bên ngoài**, đồng thời xử lý dữ liệu liên quan, với những ngoại lệ lưu giữ hợp pháp được giải thích đúng phạm vi. Chỉ làm nút “Đăng xuất” hoặc khóa tài khoản không thay thế việc xóa.

Kịch bản của app ghi chú:

1. Người dùng mở “Tài khoản → Xóa tài khoản” hoặc trang web yêu cầu xóa có thể truy cập.
2. UI thông báo những dữ liệu nào sẽ bị xóa, ảnh hưởng tới ghi chú đồng bộ và dữ liệu offline/thiết bị.
3. Backend xác thực người yêu cầu, bắt đầu xóa dữ liệu chính và thông báo cho các hệ thống phụ liên quan.
4. Các SDK/vendor có lưu dữ liệu theo định danh liên quan cần được xử lý theo hợp đồng/xóa phù hợp.
5. Các outbox operation chưa gửi cần được dừng/đánh dấu theo chính sách để không **tái tạo dữ liệu đã xóa** khi WorkManager hoạt động.
6. Ứng dụng cập nhật session/UI/Room local theo policy, bảo vệ dữ liệu chưa được đồng bộ nếu người dùng chưa xác nhận hủy vĩnh viễn.
7. Hệ thống cung cấp trạng thái xác nhận/yêu cầu hỗ trợ, thời gian retention hoặc ngoại lệ hợp lệ nếu có.

**Phân biệt:** yêu cầu **xóa dữ liệu người dùng trên server** và **xóa một tài liệu JSON do người dùng chủ động xuất ra SAF/Drive** có thể thuộc những phạm vi kiểm soát khác nhau. Không hứa “xóa mọi bản sao ở mọi nơi” nếu app không thể xóa tệp người dùng đã chia sẻ/đã chuyển cho nơi khác; phải công khai ranh giới đó.

### 10.3. Đăng xuất không phải xóa dữ liệu

Khi người dùng A đăng xuất và B đăng nhập trên cùng thiết bị:

- UI không được để lộ cache hoặc bản nháp A dưới tài khoản B.
- Room note/outbox có thể phải được phân vùng theo `ownerAccountId`.
- WorkManager của A không được gửi payload A bằng token B.
- SDK analytics/crash phải reset hoặc đổi user scope theo policy, tránh gán event B vào định danh A.
- Không tự xóa ghi chú offline chưa đồng bộ của A nếu việc xóa đó đi ngược cam kết/thiếu xác nhận.

Quy trình logout là **kiểm soát phiên và quyền truy cập**, không tự đồng nghĩa dữ liệu server/SDK đã được xóa. Nếu privacy policy nói “sau logout dữ liệu A được xóa khỏi thiết bị”, cần test Room, DataStore, cache và backup path để xác nhận.

## 11. Đối chiếu bảo vệ kỹ thuật với lời hứa “an toàn”

Data safety còn hỏi về **encryption in transit** và cơ chế xóa. Có HTTPS ở API ứng dụng là một phần của bằng chứng, nhưng **một SDK bên thứ ba gửi HTTP không được mã hóa** có thể làm thay đổi câu trả lời và vi phạm yêu cầu xử lý an toàn.

### 11.1. Audit mọi đường truyền, không chỉ Retrofit chính

```text
Android app
   ├── Retrofit/OkHttp → api.notes.example (HTTPS)
   ├── Crash SDK → crash.vendor.example (kiểm tra TLS thật)
   ├── Analytics SDK → metrics.vendor.example (kiểm tra TLS thật)
   ├── WebView / remote content (kiểm tra chính sách và domain)
   ├── Share/SAF do người dùng chọn (đường/provider khác)
   └── WorkManager sync (có thể chạy sau khi app background)
```

Tên domain là giả định, không biểu thị dịch vụ thật. Đối với mỗi kênh cần xem:

- App có cho phép **cleartext traffic** ở build release không, ví dụ `android:usesCleartextTraffic` hoặc network security configuration?
- SDK có sử dụng TLS phù hợp, kiểm tra certificate/hostname đúng không?
- Có request phụ/tracking pixel/CDN hoặc WebView nào gửi dữ liệu nhạy cảm ngoài luồng chính không?
- HTTP headers/query string/error logs có vô tình chứa access token, email hoặc nội dung ghi chú không?
- Có dữ liệu thiết bị/ID được SDK tự đính kèm, kể cả khi application payload rỗng?
- Nếu app quảng bá **end-to-end encryption**, nhà phát triển/server/vendor có thực sự không thể đọc nội dung không? Nếu server giải mã để index/tìm kiếm note, **đừng gọi đó là E2EE**.

### 11.2. Data minimization là biện pháp bảo vệ thiết thực

Trước khi dùng SDK, hỏi có thật cần gửi trường đó không:

| Trường | Đường xử lý được đề xuất | Lý do |
| --- | --- | --- |
| `note.title` và `note.content` | Chỉ gửi tới API sync khi tính năng cần; không vào analytics/crash custom fields | Nội dung có thể chứa dữ liệu riêng tư bất kỳ |
| `accountId` | Dùng cho routing/auth ở backend; hạn chế gửi vendor khác | ID có thể liên kết hoạt động với người dùng |
| `accessToken` | Chỉ trong kênh xác thực cần thiết, bảo vệ lưu trữ/truyền | Token là credential, không dùng làm event field |
| `installationId` | Chỉ nếu thật sự cần và được khai/điều khiển theo SDK/policy | Pseudonymous không đồng nghĩa ẩn danh |
| `httpStatus`, `durationBucket` | Có thể phù hợp để đo hiệu năng sau khi kiểm soát dữ liệu gắn kèm | Ít tiết lộ nội dung hơn body và full URL |
| `screenName` dạng hằng số | Có thể là event analytics phù hợp mục đích đã thông báo | Không gắn text người dùng như title/search query vào tên màn |

**Các lớp dữ liệu nội bộ cũng cần bảo vệ.** Room, DataStore, cache, hệ thống backup, WorkManager Data và file export đều có các rủi ro riêng. Nhưng “đã bảo vệ storage” không phải bằng chứng rằng SDK không gửi dữ liệu; mỗi khía cạnh cần audit riêng.

### 11.3. Kiểm tra các lời hứa thường xuất hiện trong privacy policy

| Lời hứa | Bằng chứng tối thiểu |
| --- | --- |
| “Mã hóa trong quá trình truyền” | TLS/network config, các SDK/endpoint, kiểm thử và phạm vi áp dụng. |
| “Chỉ thu thập khi bạn bật phân tích” | Disabled-by-default thật sự, cold start, consent UI, retry/SDK buffer/auto-init. |
| “Không chia sẻ với bên thứ ba” | Danh sách vendor/roles/DPA, server-to-server transfer, SDK network, ngoại lệ áp dụng. |
| “Xóa tài khoản sẽ xóa dữ liệu liên quan” | API/workflow xóa, backend/backup/vendor retention và outbox stop, bằng chứng thực thi. |
| “Nội dung ghi chú chỉ lưu trên thiết bị” | Không có sync/cloud backup/SDK export nội dung, kiểm tra Auto Backup và feature flags. |
| “Dữ liệu không dùng cho quảng cáo” | SDK config/contract và mục đích vendor, không chỉ tên event. |

**Đừng chọn lời hứa mạnh hơn bằng chứng hiện có.** Khi phát hiện data flow không mong muốn, ưu tiên **dừng hoặc loại bỏ việc thu thập không cần thiết** thay vì chỉ mở rộng văn bản khai báo để hợp thức hóa một SDK chưa đáp ứng yêu cầu.

## 12. Kiểm thử tự động hỗ trợ audit, nhưng không tự quyết định biểu mẫu

Ta có thể viết một hàm Kotlin thuần phát hiện **candidate data type đã được xác minh là truyền đi** nhưng chưa có trong danh sách Data safety nội bộ. Đây là bước **triage**, không phải công cụ ra quyết định chính sách vì còn các ngoại lệ E2EE/ephemeral/service-provider và đánh giá mục đích.

### 12.1. Định nghĩa bằng chứng đã kiểm tra

```kotlin
// privacy/audit/DataFlowEvidence.kt
enum class Verification {
    CONFIRMED_OFF_DEVICE,
    CONFIRMED_LOCAL_ONLY,
    UNKNOWN
}

data class DataFlowEvidence(
    val flowId: String,
    val component: String,
    val verification: Verification,
    val candidateDataTypes: Set<String>,
    val evidenceLink: String?
)

data class AuditGaps(
    val missingCandidateTypes: Set<String>,
    val unresolvedFlowIds: List<String>
)

fun findCandidateGaps(
    flows: List<DataFlowEvidence>,
    declaredTypes: Set<String>
): AuditGaps {
    val confirmedOffDevice = flows.filter {
        it.verification == Verification.CONFIRMED_OFF_DEVICE
    }

    val candidates = confirmedOffDevice
        .flatMap { it.candidateDataTypes }
        .toSet()

    val missing = candidates - declaredTypes
    val unknown = flows.filter {
        it.verification == Verification.UNKNOWN
    }.map { it.flowId }

    return AuditGaps(
        missingCandidateTypes = missing,
        unresolvedFlowIds = unknown
    )
}
```

`candidateDataTypes` là các tên nhóm **được người audit gán** cho dữ liệu đã gửi, ví dụ `"Device or other IDs"` hay `"App interactions"`; không phải API chính thức của Google Play và không tự động cập nhật khi danh mục thay đổi.

### 12.2. Unit test phát hiện SDK mới và unknown

```kotlin
// test/DataFlowAuditTest.kt
import org.junit.Assert.assertEquals
import org.junit.Test

class DataFlowAuditTest {
    @Test
    fun detectsUndeclaredSdkDeviceId() {
        val flows = listOf(
            DataFlowEvidence(
                flowId = "F01",
                component = "Room",
                verification = Verification.CONFIRMED_LOCAL_ONLY,
                candidateDataTypes = setOf(
                    "Other user-generated content"
                ),
                evidenceLink = "test://room-only"
            ),
            DataFlowEvidence(
                flowId = "F06",
                component = "TelemetryX",
                verification = Verification.CONFIRMED_OFF_DEVICE,
                candidateDataTypes = setOf(
                    "App interactions",
                    "Device or other IDs"
                ),
                evidenceLink = "test://sdk-request"
            ),
            DataFlowEvidence(
                flowId = "F09",
                component = "UnknownSDK",
                verification = Verification.UNKNOWN,
                candidateDataTypes = emptySet(),
                evidenceLink = null
            )
        )

        val gaps = findCandidateGaps(
            flows = flows,
            declaredTypes = setOf("App interactions")
        )

        assertEquals(
            setOf("Device or other IDs"),
            gaps.missingCandidateTypes
        )
        assertEquals(
            listOf("F09"),
            gaps.unresolvedFlowIds
        )
    }
}
```

Unit test chứng minh hai điều: (1) một luồng `Room` chỉ local không bị ép thành `collected`; (2) một SDK đã quan sát gửi Device ID sẽ tạo **cờ cần rà soát** khi khai báo nội bộ chưa có nhóm đó. Trường `UNKNOWN` không được coi là “đã xác minh không gửi”.

**Đừng tự đưa `findCandidateGaps` thành luật quyết định cuối cùng:** Data safety còn collection/sharing exceptions, purpose, option/required, retention và encryption. Các mục ấy cần người hiểu sản phẩm đối chiếu chính sách và bằng chứng.

### 12.3. Unit test lựa chọn analytics không tự mở lại qua wrapper

Giả lập SDK có trạng thái gửi sự kiện:

```kotlin
// test/PrivacyAwareAnalyticsTest.kt
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class RecordingAnalytics : AnalyticsAdapter {
    private var enabled = false
    val emitted = mutableListOf<String>()

    override fun setCollectionEnabled(enabled: Boolean) {
        this.enabled = enabled
    }

    override fun logEvent(name: String) {
        if (enabled) emitted += name
    }
}

class PrivacyAwareAnalyticsTest {
    @Test
    fun noEventUntilOptIn_andStopsAfterOptOut() = runTest {
        val sdk = RecordingAnalytics()
        val adapter = PrivacyAwareAnalytics(sdk)

        adapter.logNotesListOpened()
        assertEquals(emptyList<String>(), sdk.emitted)

        adapter.applyConsent(true)
        adapter.logNotesListOpened()
        assertEquals(
            listOf("notes_list_opened"),
            sdk.emitted
        )

        adapter.applyConsent(false)
        adapter.logNotesListOpened()
        assertEquals(
            listOf("notes_list_opened"),
            sdk.emitted
        )
    }
}
```

Test trên chỉ chứng minh logic **wrapper do app kiểm soát**. Nó **không thể chứng minh** vendor không gửi installation ping bằng auto-init, không lưu batch sau opt-out, hoặc không thu thêm thông tin thiết bị. Những hành vi đó phải được test **trong app Android tích hợp SDK thật**.

### 12.4. Ma trận test runtime/SDK

| Trường hợp | Thiết lập | Bằng chứng pass cần có |
| --- | --- | --- |
| Clean install | Xóa test app data, cài đúng release candidate | SDK/network khớp trạng thái mặc định đã công bố. |
| Analytics không đồng ý | Không opt-in, mở màn ghi chú và app restart | Không có hành vi thu tùy chọn trái thiết kế, kể cả SDK init/flush. |
| Analytics opt-in | Người dùng đồng ý hợp lệ sau disclosure nếu cần | Chỉ event/type/purpose đã kiểm tra được gửi. |
| Rút lựa chọn | Đã opt-in rồi tắt | Chặn event mới và xử lý batch/vấn đề dữ liệu cũ theo policy. |
| Offline → online | Tạo note, kích hoạt sự kiện khi offline rồi nối mạng | WorkManager và SDK upload đúng data type/owner; không gửi dữ liệu “đã từ chối”. |
| Logout A → login B | Có outbox A và SDK user ID A | SDK/Worker không dùng token/ID A cho B hoặc ngược lại. |
| Crash test | Trigger crash trong bản QA có dữ liệu giả | Không có nội dung note/token trong báo cáo và custom keys. |
| Runtime permission deny | Từ chối permission liên quan feature | Không có đường đọc/gửi dữ liệu vượt quyền hoặc thu “ngoài kỳ vọng”. |
| Feature flag bật/tắt | Bật tính năng sync hoặc analytics qua remote flag | Kiểm kê cập nhật cho mọi cohort có thể nhận feature. |
| SDK auto-start | Cold start trước `Application.onCreate` nếu provider khởi tạo | Tắt collection sớm nếu thiết kế yêu cầu opt-in. |
| Build variant | So sánh freeRelease/proRelease và debug (nếu có) | Khai báo phủ đúng các bản người dùng thực được phân phối. |
| SDK nâng phiên bản | Nâng minor/major, kiểm tra config/docs/network | Các loại dữ liệu mới được xét và cập nhật khai báo trước release. |
| Tài khoản được yêu cầu xóa | Có note server, outbox, vendor data | Luồng xóa hoạt động theo chính sách, không được Worker upload lại. |
| Backup/restore | Thiết bị khôi phục dữ liệu khi được bật | Các tuyên bố local-only/retention không bị sao lưu ngoài phạm vi kỳ vọng. |

Một bản QA tốt không dừng ở “không phát hiện request” trong một lần mở app. Nếu không quan sát được payload vì TLS/pinning hoặc không có môi trường server vendor, ghi **UNKNOWN** và tìm kênh bằng chứng khác. Việc không có bằng chứng **không phải** bằng chứng không có hoạt động.

## 13. Quy trình review Data safety khi thêm hoặc nâng SDK

Khi lập một Pull Request thêm SDK mới, yêu cầu tác giả cung cấp ít nhất:

```text
CHANGE_ID: privacy-review-045
APP_VARIANT: freeRelease
SDK_NAME_AND_VERSION: TelemetryX 4.2 (giả định)
SDK_PURPOSE: đo màn hình được mở
AUTO_INIT: có/không/chưa rõ
USER_CONSENT_MODEL: opt-in
DATA_TYPES: App interactions, Device or other IDs (nếu thật sự gửi)
DESTINATIONS: vendor endpoint + server-side subprocessors
FIRST_PARTY_OR_SERVICE_PROVIDER_OR_THIRD_PARTY: cần xác minh
COLLECTION_AND_SHARING_DECISION: có lý do và policy reference
OPTIONAL_OR_REQUIRED_DECISION: có kiểm thử
RETENTION_AND_DELETION: vendor doc/contract
ENCRYPTION_IN_TRANSIT: bằng chứng
ANDROID_MANIFEST_DIFF: permissions/providers/services
NETWORK_CAPTURE: bằng chứng dữ liệu giả
DATA_SAFETY_FIELDS_TO_UPDATE: ...
PRIVACY_POLICY_CHANGES: ...
CONSENT_UI_OR_CONFIG_CHANGES: ...
RELEASE_APPROVER: ...
OPEN_QUESTIONS: ...
```

### 13.1. Quy trình review từng bước

1. **Xác định biến thể release** và SDK/dependency graph thực tế, kể cả transitive dependencies.
2. **Hỏi vendor** về dữ liệu gửi, mặc định collection, config opt-out, retention, subprocessors và mục đích; lưu đúng link/version.
3. **Kiểm tra merged manifest** và đường khởi tạo, đặc biệt permission/provider và early startup.
4. **Chạy matrix test** với dữ liệu giả, các trạng thái consent và nền/offline.
5. **Cập nhật data flow inventory**: loại dữ liệu, nguồn/đích, owner, trạng thái có/không/unknown và bằng chứng.
6. **Đánh giá Data safety** với những ngoại lệ và mục đích phù hợp; nếu thiếu dữ liệu không được tự đánh dấu No.
7. **So với privacy policy, disclosure/consent và retention/delete flow**; xử lý mâu thuẫn bằng thay code, config hoặc khai báo.
8. **Review bảo mật**: mã hóa khi truyền, dữ liệu trong log, SDK auto-upload, quyền, chứng chỉ và phân vùng tài khoản.
9. **Rà scope Google Play**: build variants, nhóm người dùng, khu vực, tính năng bật từ server; update các khai báo liên quan trước rollout.
10. **Ghi người phê duyệt và lịch rà lại**, đặc biệt sau khi đổi SDK, backend hoặc mục đích dữ liệu; kiểm thử bản cuối cùng được ký phát hành.

### 13.2. Cách xử lý một phát hiện lệch khai báo

Nếu `F06` cho thấy SDK analytics tự gửi installation ID trước opt-in, trong khi privacy policy nói “không gửi analytics nếu chưa đồng ý”, thứ tự xử lý nên là:

1. Đánh dấu **BLOCKED FOR RELEASE** cho thay đổi liên quan nếu thu thập trái chính sách/lời hứa hoặc chưa đủ bằng chứng xác nhận.
2. Tìm chính xác phiên bản SDK, nơi auto-init, loại event, endpoint, config và consent path.
3. **Tắt/đổi cấu hình/loại SDK không phù hợp**; không mặc định chỉ thêm một câu vào privacy policy là đủ.
4. Đối chiếu cả Data safety, disclosure và quy trình yêu cầu xóa đối với dữ liệu **đã được gửi** nếu cần.
5. Kiểm thử cold start/reinstall/offline→online/opt-out với bản release candidate thật.
6. Chỉ mở khóa release khi kết quả kỹ thuật và khai báo đã nhất quán, có bằng chứng và chủ sở hữu phê duyệt.

Với app đã phát hành, có thể cần tạm dừng rollout, gửi bản sửa, cập nhật khai báo đúng phạm vi và thực hiện các bước xử lý dữ liệu đã thu theo chính sách/pháp luật áp dụng. Tránh mô tả phát hiện như “chỉ là metadata” khi installation ID có thể liên kết người dùng/thiết bị.

## 14. Các sai lầm khiến Data safety không khớp thực tế

| Sai lầm hoặc triệu chứng | Vì sao nguy hiểm | Hành động đúng |
| --- | --- | --- |
| Chỉ kiểm tra code Kotlin tự viết, không xem SDK | SDK có thể tự gửi data và thêm provider/permissions. | Rà direct/transitive SDK, merged manifest, docs và network. |
| Chỉ nhìn `uses-permission` | Permission không chứng minh đã gửi loại dữ liệu cụ thể. | Theo dấu data flow và payload. |
| Chỉ đo app khi offline rồi kết luận không gửi | `WorkManager`/SDK sẽ flush khi online. | Test offline→online, nền và restart. |
| Debug không gửi nhưng release tự thu analytics | Build variants/auto-init khác nhau. | Test bản release candidate cùng config phân phối. |
| Coi một SDK có privacy policy là không cần khai | Developer vẫn chịu trách nhiệm code của SDK. | Xác minh dữ liệu/đích/mục đích và phản ánh Data safety. |
| Coi mọi vendor đều là service provider | Vendor có thể dùng dữ liệu cho mục đích riêng. | Kiểm tra hợp đồng/vai trò, không áp ngoại lệ mù quáng. |
| Coi mọi request vendor đều là sharing | Có các ngoại lệ điều kiện của Data safety. | Đánh giá recipient và cách sử dụng theo định nghĩa chính thức. |
| Coi HTTPS là E2EE nên không có collection | Server có thể giải mã dữ liệu; E2EE có điều kiện hẹp. | Phân biệt TLS, E2EE và xử lý off-device. |
| Coi installation ID là dữ liệu ẩn danh | Có thể liên kết lại với người dùng/thiết bị. | Xét nhóm Device or other IDs và dữ liệu giả danh. |
| Chỉ khai crash logs khi event SDK còn có user ID | Thiếu nhóm dữ liệu và mục đích khác. | Audit custom keys, user identifier và payload mặc định SDK. |
| Gán `optional` dù SDK chạy trước khi người dùng chọn | Lựa chọn không thực tế và có thể vi phạm yêu cầu consent. | Disable-by-default thật, kiểm tra cold start, opt-out ở mọi phạm vi. |
| Dùng dialog tự biến mất để lấy đồng ý | Không phải affirmative action khi cần theo policy. | Disclosure rõ trước thu thập và hành động chấp thuận hợp lệ. |
| Dùng runtime permission thay cho thông báo dữ liệu | Quyền Android không giải thích mọi mục đích/chia sẻ. | Rà cả permission, disclosure và Data safety. |
| Cập nhật privacy policy nhưng không sửa khai báo Play | Hai bề mặt thông tin mâu thuẫn. | Update cả policy, biểu mẫu và hành vi app. |
| Tắt SDK rồi cho rằng dữ liệu vendor đã xóa | Dữ liệu đã gửi có thể được giữ lại. | Xác minh retention/delete request vendor. |
| Gọi logout là “xóa tài khoản” | Account và dữ liệu server vẫn có thể tồn tại. | Xây luồng account deletion đúng yêu cầu trong app và web. |
| Xóa Room nhưng WorkManager gửi lại outbox | Dữ liệu có thể bị tái tạo trên server sau yêu cầu xóa. | Điều phối xóa/outbox/worker và API backend. |
| Log request body để chẩn đoán | Có thể làm lộ note, email, token qua SDK crash. | Redact, hạn chế log, dùng mã lỗi kỹ thuật. |
| Chỉ xem domain app, bỏ qua server-to-server | Backend có thể chuyển dữ liệu cho bên thứ ba. | Rà vendor/subprocessor/data flow trên server. |
| Chỉ thử SDK một lần và ghi “No” khi không thấy packet | Có batch, feature flags, region, pinning, server-trigger. | Giữ UNKNOWN cho trường hợp chưa đủ bằng chứng. |
| Copy Data safety của một app khác | SDK version, mục đích và build không giống nhau. | Lập inventory và quyết định theo app hiện tại. |
| Không rà sau nâng version SDK | Default/collection mới có thể thay đổi. | Rà release diff và chạy lại test matrix. |
| Đánh dấu “all data encrypted in transit” mà chưa test SDK | Một SDK/endpoint còn gửi cleartext có thể làm khai báo sai. | Verify tất cả đường truyền có dữ liệu liên quan. |
| Công bố note “chỉ trên thiết bị” khi app có sync tùy chọn | Khi bật sync, nội dung đi tới server. | Mô tả rõ local mode và điều kiện truyền. |
| Không lưu nguồn quyết định Data safety | Không biết ai chịu trách nhiệm cập nhật khi SDK đổi. | Lưu inventory, evidence, owner, review date, release scope. |

## 15. Bài thực hành: phát hiện SDK tự gửi trước khi người dùng đồng ý

**Bối cảnh:** Bạn đang chuẩn bị phát hành ứng dụng sổ tay Android **NotePocket 1.4** (tên giả định), dùng Kotlin/Jetpack Compose, ViewModel, Room, Preferences DataStore, WorkManager và Retrofit. Ứng dụng cho phép dùng **offline không cần đăng nhập**. Khi người dùng tự đăng nhập để đồng bộ, ứng dụng gửi email/account ID cần thiết và ghi chú lên backend của ứng dụng. Có hai SDK giả định:

- **CrashY 2.1:** khi có crash, gửi `crash stack trace` và `installationId` qua HTTPS. Trong giả định bài tập, nhà cung cấp chỉ xử lý theo chỉ dẫn của developer như **service provider**, không tự dùng cho quảng cáo. Không giả định rằng mọi crash report của mọi app có cùng payload.
- **TelemetryX 4.2:** tự khởi tạo qua `ContentProvider`, gửi sự kiện `screen_open` và `installationId` tới server bên thứ ba **ngay khi app mở**, kể cả người dùng **chưa opt-in**. Trong giả định bài tập, bên thứ ba dùng dữ liệu này để xây hồ sơ phục vụ mục đích quảng cáo **riêng của họ**, không phải service provider. Không có cơ sở để áp ngoại lệ user-initiated sharing.

Những hành vi đã được đội QA quan sát bằng dữ liệu giả và xác minh với backend/vendor. Cả hai SDK truyền qua HTTPS có xác thực chứng chỉ phù hợp trong các kịch bản đã đo; **chưa có kết luận rằng tất cả đường truyền của app đã mã hóa**, vì vẫn còn những kênh khác cần kiểm tra.

Dữ liệu cụ thể:

| Luồng | Hành vi giả định đã kiểm chứng | Khi nào |
| --- | --- | --- |
| `P01` | Người dùng tạo note “Ôn Kotlin” lưu trong Room, **chưa đăng nhập** | Ở chế độ offline |
| `P02` | Người dùng chọn đăng nhập bằng email và bật sync; Worker gửi note cùng account ID lên backend **của ứng dụng** | Khi có mạng trở lại |
| `P03` | CrashY gửi stack trace + installation ID đến vendor service provider | Khi test crash |
| `P04` | TelemetryX gửi app interaction `screen_open` + installation ID cho third party dùng quảng cáo riêng | Ngay cold start, chưa opt-in |
| `P05` | User tự chọn “Xuất ghi chú” qua SAF sang tài liệu do họ chọn | Theo thao tác của user |
| `P06` | WorkManager giữ pending operation ở Room trong lúc offline | Trước khi đồng bộ |

**Khai báo hiện tại trong Play Console:** app đánh dấu chỉ thu thập **Other user-generated content** và **Crash logs**; không khai **App interactions**, **Device or other IDs** hoặc **User IDs/Email**. Khai **“Analytics: optional, không gửi nếu chưa đồng ý”**. Privacy policy viết: *“Dữ liệu phân tích chỉ được truyền khi bạn bật tùy chọn. Dữ liệu ghi chú chỉ ở trên thiết bị nếu bạn không dùng đồng bộ.”* Ứng dụng có màn “Đăng xuất”, nhưng **không có** cách yêu cầu xóa tài khoản từ app hoặc website. Chưa có thông tin rõ về retention của vendor.

Mỗi câu hỏi phụ có ghi “ca độc lập” phải được xử lý **từ trạng thái nêu riêng**; không cộng dồn những thay đổi không được mô tả.

### Đề bài

1. Với `P01` và `P06`, ghi chú đang ở Room/outbox trước khi có mạng có bị coi là “collected” do tính năng lưu local không? Phân biệt trạng thái tức thời với tính năng sync toàn app.
2. Khi `P02` upload, cần xét ít nhất những data type nào để điền Data safety? Vì sao backend của chính ứng dụng vẫn là collection?
3. Với `P03`, xác định collection và những data type cần xét. Có phải “sharing” theo giả định service provider của đề không? Nêu điều kiện bắt buộc.
4. Với `P04`, xác định collection, sharing và mục đích đã quan sát. Vì sao khai `Analytics optional` hiện tại sai?
5. Kết hợp các luồng, chỉ ra những **nhóm data type đang thiếu** trong khai báo hiện tại. Vì sao không thể chỉ dùng danh sách loại dữ liệu của `P01`?
6. Phân biệt HTTPS với E2EE. Với dữ kiện hiện có, đội phát hành được phép khẳng định “mọi đường truyền đều mã hóa” chưa?
7. Với `P05`, vì sao tài liệu người dùng chủ động xuất qua SAF cần đánh giá khác với SDK tự gửi? Có thể kết luận không cần quan tâm quyền riêng tư của file xuất không?
8. Hãy đề xuất **ba nguồn bằng chứng** để xác nhận SDK TelemetryX chạy trước consent, bao gồm auto-init, network và hướng dẫn vendor.
9. Thiết kế một thay đổi **kỹ thuật** để SDK analytics chỉ được phép thu thập sau khi có lựa chọn hợp lệ; nêu ca cold start và offline→online cần thử.
10. Sau khi tắt SDK trên thiết bị, dữ liệu TelemetryX đã gửi lên server có tự biến mất không? Cần xác minh những yếu tố nào?
11. Trong bản phát hành này, privacy policy và Data safety đang mâu thuẫn ở những điểm nào? Cần sửa code, disclosure, form và policy theo thứ tự nào?
12. Với app cho phép tạo tài khoản, “Đăng xuất” có đủ đáp ứng yêu cầu xóa tài khoản của Google Play không? Đề xuất luồng tối thiểu.
13. Đội QA không giải mã được một request phụ của một SDK khác vì pinning. Nên đánh dấu luồng đó là `NO_COLLECTION` hay `UNKNOWN`? Vì sao?
14. Nêu **tám ca kiểm thử** trước release để bảo đảm khai báo đúng với SDK/app, có build release, offline, opt-out và account switch.
15. **Ca độc lập:** thay TelemetryX bằng một SDK có thể chạy thật sự offline, không gửi dữ liệu hoặc giữ hàng đợi gửi sau này. Điều gì trong Data safety có thể thay đổi? Tại sao vẫn phải kiểm tra SDK khác, WorkManager và backup?
16. **Ca độc lập:** SDK CrashY thêm `note.title` làm custom key trong crash report; dữ liệu người dùng có thể gửi thêm loại gì và nên sửa như thế nào?

### Tự đối chiếu

**1. Local vs off-device:** `P01` lưu note trong Room và `P06` giữ operation local **chưa phải transmission off-device ở thời điểm đó**. Nhưng ứng dụng có `P02`: khi đồng bộ, nội dung **sẽ rời thiết bị**, nên Data safety phải bao quát tính năng sync, không khai “không thu thập note” dựa trên một khoảnh khắc offline.

**2. P02:** nội dung note là ứng viên `Other user-generated content`, còn email/account ID dùng cho đăng nhập/sync có thể thuộc `Personal info → Email address` và `User IDs` theo dữ liệu thực gửi. Gửi tới server của developer vẫn là **collection**; việc có chia sẻ tiếp cho third party còn phụ thuộc backend/vendor khác.

**3. P03:** `Crash logs` và `Device or other IDs` là hai nhóm cần xét khi stack trace và installation ID thực được gửi. Có collection. Theo giả định vendor là **service provider đúng định nghĩa**, việc chuyển giao có thể thuộc ngoại lệ không cần khai là sharing; phải kiểm chứng hợp đồng và hành vi bên nhận. Không được dùng ngoại lệ để phủ nhận collection.

**4. P04:** `App interactions` và `Device or other IDs` được truyền off-device: **có collection**. Vendor là third party và dùng cho quảng cáo riêng: **có sharing** theo giả định, cần xét `Advertising or marketing` và mục đích thực tế khác nếu có. Toggle trong app không điều khiển auto-init, dữ liệu đi trước consent nên khai “chỉ khi opt-in” **sai** và có thể không tuân thủ yêu cầu disclosure/consent.

**5. Thiếu data type:** tối thiểu cần rà `App interactions`, `Device or other IDs`, `Email address` và `User IDs` theo các payload đã cho. `Other user-generated content` và `Crash logs` hiện có **chưa đủ**. Phải xét từng luồng và bên nhận; P01 đơn thuần không đại diện cho P02/P03/P04.

**6. Mã hóa:** HTTPS/TLS bảo vệ đường truyền giữa endpoint phù hợp, **không đồng nghĩa** E2EE mà server/vendor không thể đọc. Dữ kiện chỉ xác nhận HTTPS của hai SDK trong một số test, nên **chưa đủ** để nói mọi luồng đều mã hóa; phải kiểm tra sync API, WebView, mọi SDK, phân phối khác và nhánh lỗi.

**7. P05:** hành động **user-initiated** có thể thuộc ngoại lệ sharing khi người dùng chủ động chuyển tài liệu đến nơi họ mong đợi, tùy điều kiện cụ thể của Google Play. Tuy nhiên file có dữ liệu riêng tư, cần UX rõ, quyền URI phù hợp và cân nhắc mã hóa/bảo vệ file; không phải “không còn nghĩa vụ nào”.

**8. Bằng chứng:** SDK version/dependency + merged manifest có `ContentProvider` tự init; trace test fresh install trước consent cho thấy POST; SDK disclosure/docs/vendor config xác định default, loại dữ liệu, retention và opt-out. Gắn bằng chứng với build và thời gian kiểm tra.

**9. Sửa kỹ thuật:** tắt auto collection **trước lúc SDK auto-init** theo API/manifest config vendor, để mặc định disabled; chỉ cho phép sau disclosure và affirmative consent khi yêu cầu, DataStore lưu lựa chọn, application scope áp dụng trên startup. Test không có POST trước opt-in ở cold start, restart, offline→online; sau opt-out không flush batch trái policy. Nếu vendor không hỗ trợ, thay/loại SDK.

**10. Dữ liệu đã gửi:** tắt collection thường **không tự xóa** dữ liệu đã ở server vendor. Cần kiểm tra retention, cách reset định danh, vendor deletion API/quyền yêu cầu xóa, hợp đồng và các bản sao/subprocessors phù hợp.

**11. Mâu thuẫn:** Data safety thiếu types và sharing, `optional` không đúng hành vi auto-send, privacy policy “chỉ truyền sau khi bật” trái `P04`. Không chỉ sửa lời hứa để hợp thức một hành vi chưa phù hợp; trước hết chặn/loại thu thập không mong muốn, rà yêu cầu consent, sau đó cập nhật Data safety/privacy policy và kiểm thử bản cuối. Nếu có dữ liệu đã thu, đánh giá hành động khắc phục thêm.

**12. Xóa tài khoản:** logout không đủ khi app thuộc phạm vi account creation. Cần cách yêu cầu xóa trong app và tài nguyên web bên ngoài, xác thực người yêu cầu, xóa dữ liệu liên quan theo policy và công khai retention/ngoại lệ hợp lệ, xử lý Room/outbox/backend/vendor/backup phù hợp. Không coi “khóa” account là xóa.

**13. Unknown:** đánh dấu `UNKNOWN`, chưa có bằng chứng để kết luận No; tìm SDK/vendor docs, test hook hoặc server logs, dữ liệu giả và phương thức quan sát phù hợp. Không làm yếu TLS/pinning trong release để test.

**14. Test:** clean install release candidate; merged manifest và dependencies; chưa đồng ý; đã opt-in; opt-out; offline→online; crash report payload; đăng nhập/sync note; đổi A→B/logout; background/restart; SDK upgrade; account deletion; kiểm tra network endpoints/TLS; so khớp form/policy sau cùng. Chọn ít nhất tám và lưu bằng chứng.

**15. Ca local-only:** nếu TelemetryX được thay và app thật sự không còn upload analytics/ID, Data safety có thể không cần những loại dữ liệu **chỉ phát sinh từ TelemetryX**; nhưng còn CrashY `installationId`, sync, WebView, backup, WorkManager và SDK khác. Không xóa `Device or other IDs` chỉ vì thay **một** SDK khi `P03` vẫn gửi ID.

**16. Crash custom key:** nội dung `note.title` là user-generated content có thể nhạy cảm; ngoài Crash logs, cần đánh giá nhóm `Other user-generated content` tùy cách gửi và SDK. Nên **loại title khỏi custom key**, dùng mã lỗi/loại màn không chứa dữ liệu người dùng, test payload và xử lý retention/xóa nếu đã gửi.

## 16. Checklist phát hành Google Play và điều kiện kết thúc audit

Trước mỗi bản phát hành Android, đặt trạng thái **PASS** cho các nhóm sau:

- **Bản build:** xác định package/variant/version/SDK thực được phân phối; kiểm tra direct/transitive dependencies và merged manifest.
- **Inventory:** tất cả luồng liên quan dữ liệu người dùng từ Compose/Room/DataStore/WorkManager/network/SDK/WebView/server-to-server được liệt kê, có owner.
- **Bằng chứng:** mỗi mục có code location, SDK version, network/backend/vendor evidence, không để `UNKNOWN` quan trọng bị hiểu thành `NO`.
- **Data types:** đúng các nhóm thu thập thực tế, cả device IDs, app interactions, crash logs, diagnostics, user-generated content, account identifiers.
- **Collection/sharing:** phân loại đúng off-device, third party, service provider và các ngoại lệ **có căn cứ**; không suy từ HTTPS/domain/tên SDK.
- **Purposes:** mô tả mọi mục đích xử lý thật, bao gồm analytics, app functionality, account management, quảng cáo nếu có.
- **Optional/required:** chứng minh người dùng có lựa chọn hợp lệ cho dữ liệu được đánh dấu optional; test từng cohort khi cần.
- **Consent:** nếu policy yêu cầu, prominent disclosure và hành động đồng ý trước thu thập; SDK auto-init/buffer không vượt qua lựa chọn.
- **Security:** truyền dữ liệu được bảo vệ, log có redaction, Room/backup/outbox được đánh giá, app không quảng bá E2EE nếu chỉ dùng TLS.
- **Privacy policy:** link công khai đúng yêu cầu trong app/Play Console, mô tả đủ dữ liệu, bên nhận, mục đích, bảo mật, retention/deletion.
- **Account deletion:** nếu app có tạo tài khoản và thuộc yêu cầu, có luồng xóa trong app và website, xử lý backend/SDK/outbox/backup theo chính sách.
- **Testing:** đã test cold start, offline→online, optional opt-out/opt-in, account switch, crash, bản release và SDK update.
- **Change management:** có người chịu trách nhiệm xác minh/duyệt, lập lịch rà lại khi SDK/feature flags/backend đổi; lưu quyết định và bằng chứng an toàn.
- **Publish:** mọi sự khác biệt giữa app, SDK, Data safety và privacy policy đã được giải quyết trước khi gửi Play Console; không coi Google review là bên xác minh thay mình.

## Ghi nhớ

**Đối chiếu khai báo quyền riêng tư là một bài kiểm toán data flow có bằng chứng, không phải điền biểu mẫu theo tên thư viện.** Trong ứng dụng Android, dữ liệu có thể chỉ nằm ở Room, có thể được WorkManager gửi muộn, hoặc được SDK tự truyền trước khi một màn hình hiển thị. Data safety phải phản ánh **toàn bộ hành vi phù hợp của bản ứng dụng phát hành**, bao gồm third-party SDK; privacy policy và disclosure/consent phải nhất quán với thực tế.

Cần phân biệt đúng **collection**, **sharing** và các ngoại lệ hẹp; coi **unknown là cần điều tra**, không biến thành “không thu thập”. Khi nhận thấy SDK gửi dữ liệu ngoài kỳ vọng, sửa cấu hình/loại SDK và xử lý dữ liệu đã thu nếu cần trước khi chỉ sửa văn bản. Luôn kiểm tra quyền người dùng, vòng đời xóa, dữ liệu tài khoản, backup và việc retry trong WorkManager.

### Nguồn tham khảo chính thức (kiểm tra lại bản hiện hành khi phát hành)

- [Google Play Console Help — Provide information for Google's Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469): định nghĩa collection, sharing, data types, purposes, optional/required, encryption và dữ liệu ephemeral.
- [Google Play Console Help — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): quyền riêng tư, SDK, disclosure/consent, privacy policy, xóa tài khoản và xử lý bảo mật.
- [Google Play Console Help — Using SDKs safely and securely](https://support.google.com/googleplay/android-developer/answer/13326895): trách nhiệm của app developer và kiểm tra SDK bên thứ ba.
- [Google Play Console Help — SDK Requirements](https://support.google.com/googleplay/android-developer/answer/13323374): yêu cầu SDK liên quan đến dữ liệu, quyền và chính sách Google Play.
- [Android Developers — Google Play SDK Index](https://developer.android.com/distribute/sdk-index): thông tin SDK, quyền, liên kết tài liệu hướng dẫn Data safety.
- [Android Developers — Privacy best practices](https://developer.android.com/privacy-and-security/about): hướng dẫn quyền riêng tư, tối thiểu hóa quyền và dữ liệu.
- [Android Developers — Permissions overview](https://developer.android.com/guide/topics/permissions/overview): nguyên tắc quyền truy cập API và runtime permission.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): Preferences DataStore và Flow.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu trữ local, transaction và nguồn dữ liệu ứng dụng.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững và constraints.
- [Android Developers — Network security configuration](https://developer.android.com/privacy-and-security/security-config): TLS/cấu hình an toàn mạng và ngăn cleartext ngoài ý muốn.
- [OWASP — Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/): kiểm tra thực hành bảo mật và dữ liệu ứng dụng di động.
