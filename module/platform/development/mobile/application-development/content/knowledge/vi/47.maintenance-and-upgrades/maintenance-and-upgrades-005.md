# Đánh giá thay đổi quyền, chạy nền và riêng tư theo từng đợt nâng cấp

## Bối cảnh, phạm vi và mục tiêu

Ứng dụng giả định **Kho Di Động** phục vụ nhân viên kho và giao nhận trên **Android/iOS**. Người dùng có thể quét mã, chụp ảnh chứng từ, lấy vị trí khi xác nhận giao hàng, lưu phiếu ngoại tuyến và đồng bộ bản nháp khi thiết bị kết nối lại. App dùng các API native, quyền truy cập hệ điều hành, cơ sở dữ liệu cục bộ, SDK đo lỗi/hiệu năng và công việc nền.

Nhóm chuẩn bị phát hành **v5.2** theo nhiều đợt. Phiên bản trước là **v5.1**:

- Một số người dùng đang bật **quyền vị trí gần đúng**, số khác đã tắt vị trí hoặc camera từ Settings.
- Có phiếu chưa gửi đang nằm trong **outbox**; một số upload ảnh đang chờ kết nối Wi-Fi.
- Đợt nâng cấp đồng thời cập nhật **target SDK Android**, bản thư viện nền, cấu hình **iOS BackgroundTasks**, và phiên bản **SDK phân tích lỗi**.
- Nhóm định bổ sung thông tin vị trí vào báo cáo sự cố, nhưng chưa xác nhận **cơ sở dữ liệu được thu thập, mục đích, retention và disclosures**.
- Có thiết bị cập nhật **hệ điều hành** nhưng chưa cập nhật app; có thiết bị cập nhật app trước khi cập nhật OS.

Nếu chỉ kiểm “v5.2 cài được, đăng nhập được”, nhóm có thể bỏ qua ba loại lỗi nghiêm trọng: **màn hình đòi quyền sai thời điểm**, **công việc nền bị ngừng hoặc nhân bản**, và **dữ liệu riêng tư bị thu thập ngoài dự kiến**. Bài học hướng dẫn cách **đánh giá *delta* của quyền, chạy nền và riêng tư theo từng đợt nâng cấp** rồi đưa bằng chứng vào quyết định rollout.

Chủ đề thuộc chương **Bảo trì và nâng cấp** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK native, lifecycle, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào dùng giải pháp đa nền tảng. Không có ghi chú đặc biệt bổ sung. Mọi tên app, version, ngày, đường dẫn, ngân sách và phép đo trong ví dụ là **dữ liệu minh họa**, không phải kết quả đo trên ứng dụng thật hoặc ngưỡng do Android/Apple ấn định.

Sau bài, học viên có thể:

1. Lập **ma trận nâng cấp** kết hợp *old app → new app*, *old OS → new OS*, *old target SDK → new target SDK*, trạng thái quyền và dữ liệu đang chờ.
2. Ghi rõ **permission contract** cho Android và iOS, phân biệt install-time, runtime, denied, limited/approximate, revoked, Settings changes và trạng thái người dùng đã cấp từ bản cũ.
3. Đánh giá các thay đổi **Android WorkManager/JobScheduler/foreground service** và **iOS BGTaskScheduler/background URLSession**, không giả định lịch chạy nền được hệ điều hành bảo đảm tuyệt đối.
4. Kiểm **local DB/outbox/idempotency/retention/account scope** trước/sau update và khi process bị OS kill.
5. So sánh **Android Data safety**, **Apple App Privacy disclosures**, privacy manifests, các quyền và luồng dữ liệu của SDK bên thứ ba.
6. Tạo **upgrade risk register**, quality gates, cohort rollout, metrics, rollback/hotfix và checklist audit có owner.
7. Viết một số **unit, integration, upgrade-path, physical-device tests** cho các trạng thái quyền và tác vụ nền khác nhau.
8. Đọc các tình huống thực hành và tính kết quả theo **mẫu số, điều kiện độc lập, ranh giới hệ thống và chính sách được nêu rõ**.

**Nguyên tắc nền tảng:** cập nhật app không đồng nghĩa người dùng đã **đồng ý lại** mọi quyền, cho phép chạy nền hoặc chấp nhận mục đích sử dụng dữ liệu mới. Hệ điều hành quản lý trạng thái cấp quyền; app phải đọc **trạng thái hiện tại**, giữ đúng dữ liệu nghiệp vụ và tôn trọng lựa chọn của người dùng.

## 1. “Nâng cấp” là một tập hợp thay đổi, không chỉ tăng version

### 1.1. Bốn trục kỹ thuật và một trục người dùng

| Trục | Ví dụ | Vì sao phải test riêng? |
|---|---|---|
| **App binary** | v5.1 → v5.2 | Code, cấu trúc lưu trữ, workflow thay đổi |
| **OS runtime** | Thiết bị nâng Android/iOS | Permission dialogs, process lifecycle, background policy thay đổi |
| **Build target / SDK** | `targetSdkVersion` hoặc Xcode/iOS SDK mới | Compatibility behavior hoặc validation requirements có thể đổi |
| **Third-party dependencies** | WorkManager/analytics/camera SDK mới | Thêm quyền, component, collection, initialization hoặc background work |
| **User + device state** | Quyền bị từ chối, Wi-Fi yếu, battery restriction, dữ liệu pending | Hai thiết bị cùng app/OS có thể có outcome khác nhau |

**Không cộng tất cả thành một biến “version mới”.** Ví dụ Android OS đã lên phiên bản mới nhưng app vẫn target SDK cũ có thể mang compatibility behaviors khác một app đã cập nhật target SDK. Trên iOS, SDK/build, deployment target, entitlements và các chính sách quyền chịu ảnh hưởng theo kiểu riêng; không suy các rules Android sang iOS.

### 1.2. Hình dung một đợt phát hành

```mermaid
flowchart TD
    BASE["Baseline: app v5.1 + OS/SDK + permissions + pending data"] --> DIFF["Diff: code, manifests, entitlements, dependencies, data flows"]
    DIFF --> RISK["Risk register: permission, background, privacy, data correctness"]
    RISK --> MATRIX["Upgrade-path matrix on representative devices"]
    MATRIX --> GATE{"Release gates all pass?"}
    GATE -->|"No"| FIX["Fix / limit rollout / retest"]
    FIX --> MATRIX
    GATE -->|"Yes"| COHORT["Staged rollout by app/OS/device/account cohort"]
    COHORT --> MON["Monitor consent, pending age, background outcome, privacy"]
    MON --> DEC{"Regression or unexpected data collection?"}
    DEC -->|"Yes"| MIT["Pause, disable unsafe feature, hotfix/reconcile"]
    DEC -->|"No"| NEXT["Expand rollout after evidence review"]
```

Mỗi **đợt rollout** có thể chứa các cohort khác nhau; cần lưu **build number, channel, feature flags, signing identity, target SDK, OS, device profile** và test coverage. Một tỷ lệ lỗi chung ở toàn bộ users có thể che vấn đề chỉ xuất hiện khi **Android mới + approximate location + outbox cũ**.

### 1.3. Những câu hỏi phải trả lời trước khi viết code

1. Bản mới **xin thêm quyền gì** hoặc đổi mục đích sử dụng quyền cũ?
2. Trạng thái đã cấp từ bản cũ được OS giữ hay có thể thay đổi? App có đọc lại mỗi lần cần dùng?
3. Có tác vụ đang pending khi **package update, app restart, device reboot hoặc logout**?
4. Nếu background execution bị hoãn, dữ liệu có còn **durable và retry được**?
5. SDK mới đọc/gửi thêm trường nào? Đường gửi có **nội dung PII, vị trí, hình ảnh, diagnostic metadata**?
6. Privacy disclosures, Info.plist, privacy manifests, Android manifest và server retention có còn khớp thực tế?
7. Có kịch bản nào “build mới chạy được nhưng **không upgrade được**” vì DB schema, Bundle ID, App Groups hoặc signing thay đổi?
8. Nếu rollback client không khả thi hoặc đã migration, có cách **giảm tác động** bằng feature flag/server compatibility/hotfix không?

### 1.4. Phân biệt bốn loại kết quả

| Kết quả | Khẳng định được | Chưa khẳng định |
|---|---|---|
| **Fresh install PASS** | Cài app mới trên sandbox trống | Upgrade giữ dữ liệu, grants, outbox |
| **In-place upgrade PASS** | Một đường old app → new app đạt | OS upgrade, permission revoke, nhiều phiên bản cũ |
| **CI unit/UI tests PASS** | Các trường hợp đã assert theo fixture | OS scheduling/restrictions và privacy thực trên mọi thiết bị |
| **Small cohort rollout PASS** | Chưa phát hiện lỗi nghiêm trọng theo tiêu chí quan sát | Mọi device/account/locale đều an toàn |

Việc kiểm **cài mới** và **nâng cấp tại chỗ** phải là hai test case khác nhau. Test bằng cách xóa app rồi cài lại sẽ phá dữ liệu cũ, bỏ qua migration/outbox và có thể đặt lại quyền; không dùng nó để tuyên bố upgrade thành công.

### 1.5. Ma trận tác động thường gặp

| Thay đổi | Quyền | Background | Privacy | Dữ liệu cần kiểm |
|---|---|---|---|---|
| Thêm ảnh chứng từ | Camera/Photos | Upload lớn, có thể gián đoạn | Metadata ảnh/retention | File tạm + outbox |
| Đổi cách lấy vị trí | Precise/approximate/when-in-use | Location khi app nền có giới hạn | Vị trí nhạy cảm | Timestamp/provenance |
| Đổi SDK gửi telemetry | Có thể không đổi OS permission | Flush/retry khi nền | Thêm identifiers/fields, disclosure | Queue SDK/opt-out |
| Update WorkManager/BGTasks | Có thể không đổi permission | Scheduling/timeout/constraints | Log/background metadata | Work IDs/idempotency |
| Thêm Share Extension | Document access, App Groups | Extension lifecycle riêng | Tệp chia sẻ/recipient | Staging/account isolation |
| Thay DB schema | Không trực tiếp | Worker có thể đọc schema cũ | Retention/encryption | Migration/rollback |

### 1.6. Không giả quyền thuộc về phiên bản app

Permission là **quyết định do OS quản lý** và có thể thay đổi khi:

- Người dùng chọn “không cho phép”, “chỉ lần này”, “chỉ ảnh được chọn” hoặc **độ chính xác giảm** nếu OS/API hỗ trợ.
- Người dùng thu hồi trong Settings hoặc hệ thống thu hồi quyền của app không sử dụng theo chính sách/version.
- OS update, target SDK change, app update hoặc thiết bị áp dụng chính sách doanh nghiệp.
- Tính năng hoặc account đổi nhưng app vẫn giữ UI state cũ.

**Không lưu một boolean `hasLocationPermission=true` từ bản cũ làm sự thật vĩnh viễn.** Cache có thể hỗ trợ UI trong một phiên ngắn, nhưng phải đối chiếu **API authorization state hiện tại** tại điểm sử dụng và khi app resume.

## 2. Lập baseline và diff trước khi cập nhật

### 2.1. Baseline manifest trước thay đổi

Một bản ghi tối thiểu:

```text
Release source:      commit C51
Installed app:       v5.1 (build 510)
Planned app:         v5.2 (build 520)
Android targets:     old target SDK -> new target SDK (record actual values)
iOS toolchain:       Xcode version/build and minimum deployment target
Android signing:     package + signing lineage
iOS signing:         bundle ID, Team, app/extension entitlements
Dependencies:        locked versions + SDK data-use inventory
Local data:          DB schema v14, pending outbox count (synthetic fixture)
Remote contract:     endpoint, auth, idempotency semantics
Rollout policy:      gates and cohorts are explicitly specified
```

**Không đoán số target SDK/OS chỉ từ version của ứng dụng.** Cần thu từ build artifacts/configuration và ghi vào release note kỹ thuật. Bài học dùng chuỗi “old → new” khi không có dữ kiện SDK thực.

### 2.2. Permission diff phải là dữ liệu có cấu trúc

| Field | Cần ghi | Ví dụ |
|---|---|---|
| Permission/capability | OS identifier/entitlement thực tế | Android `POST_NOTIFICATIONS` / iOS Photos read-write |
| Feature owner | Màn/use case sử dụng | Nhắc phiếu đang pending |
| Trigger | Chỉ xin khi người dùng làm gì | Bật nhắc việc |
| Scope | Foreground, background, limited, precise | Chỉ vị trí khi app đang dùng |
| Behavior nếu denied | Luồng thay thế có ích | Người dùng vẫn nhập phiếu offline |
| User communication | Lý do và quyền có thể thay đổi | Rationale/permission explainer |
| Data flow | Đọc, lưu, upload gì? | ID phiếu + timestamp, không raw GPS log |
| Platform/version note | API/OS/target SDK có tác động | Kiểm theo docs phiên bản build |
| Tests | ID, thiết bị, expected result | Android revoked-after-update |
| Approval | Owner security/privacy/product | Đã duyệt hay chặn |

Một permission không xuất hiện trong manifest mới **không chứng minh tính năng không thu thập dữ liệu nhạy cảm**: SDK có thể truy cập metadata qua API khác, backend có thể suy luận vị trí từ dữ liệu khác, hoặc server pipeline đổi mục đích sử dụng.

### 2.3. Diff bằng chứng xuyên nhiều nguồn

- **Android:** merged manifest của đúng release variant, runtime permission API behavior, target SDK, foreground-service types, packages/third-party manifests, Data safety inventory.
- **iOS:** Info.plist usage descriptions, entitlements, PrivacyInfo.xcprivacy và dependencies, Associated Domains/App Groups, permissions/capabilities theo OS, App Privacy disclosures.
- **Nghiệp vụ:** database migrations, local encryption/key storage, API/data retention, outbox worker contracts, telemetry schema.
- **CI/release:** build number, signing, channel, feature flags, staged cohort assignment, rollout kill-switch.

Không được đánh giá chỉ bằng diff source code: **Android manifest merging** có thể thêm quyền/component; **iOS embedded frameworks/extensions** có privacy manifests hoặc entitlements khác app container.

## 3. Android: kiểm thay đổi quyền khi app/OS/target SDK được nâng cấp

### 3.1. Một quyền có nhiều trạng thái hơn true/false

Ví dụ với vị trí:

```text
PERMISSION NOT REQUESTED
   -> user sees permission request
      -> granted precise or approximate (where supported)
      -> denied
      -> policy/OS-dependent temporary or one-time grant
   -> app leaves foreground or process restarts
      -> grant may persist, expire or be revoked depending on OS/policy
   -> user changes Settings
      -> app must re-evaluate before using protected API
```

**Mỗi permission có semantics riêng.** Không coi `CAMERA`, `ACCESS_FINE_LOCATION`, `READ_MEDIA_IMAGES`, `POST_NOTIFICATIONS` và `SCHEDULE_EXACT_ALARM` là năm cờ Boolean tương đương. Một số là runtime dangerous permissions, một số là special app access, một số được thay bằng **system picker** không cần truy cập rộng vào thư viện.

### 3.2. Inventory Android: quyền và thay đổi có thể ảnh hưởng

| Nhu cầu của Kho Di Động | API/quyền liên quan | Rủi ro khi nâng cấp | Thiết kế ưu tiên |
|---|---|---|---|
| Chụp ảnh chứng từ | `CAMERA` khi dùng camera trực tiếp | Quyền bị từ chối/thu hồi, callback cũ | Xin theo thao tác, đóng camera đúng lifecycle |
| Chọn ảnh có sẵn | Android Photo Picker hoặc media permissions theo use case | Photo access bị giới hạn; chỉ ảnh được chọn | Ưu tiên picker thay quyền đọc toàn thư viện khi phù hợp |
| Vị trí khi check-in | `ACCESS_COARSE_LOCATION`, `ACCESS_FINE_LOCATION` | Approximate vs precise, services disabled | Feature policy theo accuracy, fallback |
| Vị trí khi app nền | `ACCESS_BACKGROUND_LOCATION` nếu use case thật cần và đáp ứng yêu cầu OS/store | Yêu cầu/quy trình xin quyền phức tạp, hạn chế background | Giảm thu thập, xin riêng, user-visible purpose |
| Thông báo | `POST_NOTIFICATIONS` từ Android 13 cho nhiều trường hợp | Khác biệt với app upgrade/previous notification settings | Permission-gated, trạng thái PENDING vẫn trong app |
| Tác vụ nền dài | FGS permissions/types, scheduling API | Start restrictions, time limits, runtime requirements | WorkManager/JobScheduler hoặc transfer API phù hợp |
| Báo thức chính xác | Exact alarm special access/API theo chức năng và phiên bản | Không được giả luôn có quyền | Chỉ dùng nếu thật cần deadline chính xác |
| Đồng bộ mạng | Android networking APIs | Doze, data saver, roaming, constraints | Queue durable, idempotent retry |

**Lưu ý phiên bản:** nhiều hành vi phụ thuộc **OS hiện tại, targetSdkVersion, install history, user choice và thiết bị**. Cần kiểm tài liệu Android của bản đang hỗ trợ, không suy rằng “Android N+ luôn” có cùng cơ chế trong mọi đợt.

### 3.3. Android 13: notification permission và đường nâng cấp

Android 13 (API 33) đưa vào runtime permission `POST_NOTIFICATIONS` cho các thông báo không thuộc ngoại lệ. Trên đường upgrade, **một số app đủ điều kiện có thể được pre-grant** khi thiết bị nâng OS; app mới cài hoặc app từng bị người dùng tắt thông báo có thể có trạng thái khác. Không biến quy tắc pre-grant thành khẳng định mọi ứng dụng nâng cấp sẽ được cấp.

Đánh giá:

1. Manifest và target SDK của bản mới có khai đúng permission khi cần?
2. Thiết bị **fresh install** hay **OS upgrade**?
3. Người dùng đã bật/tắt thông báo trước update?
4. Có channel/app-level notification settings đang bị tắt?
5. UX còn thấy **pending outbox, reminder và error** khi permission denied?
6. App có tuân thủ quy tắc về notification/foreground service riêng, không nhầm việc cần FGS với được phép hiển thị mọi notification?

**Tuyệt đối không lấy “không nhận push notification” làm bằng chứng sync chưa chạy**: notification delivery/visibility và trạng thái công việc nền là **hai hệ thống khác**.

### 3.4. Android 14: ảnh được chọn và giới hạn quyền thư viện

Trên Android có **Selected Photos Access**, người dùng có thể cấp quyền với **chỉ một tập ảnh/video** thay vì toàn thư viện cho các flow yêu cầu media access, tùy OS và cách ứng dụng khai báo/xử lý quyền. Nếu app dùng media permissions, cần xử lý **partial access, reselection và access thay đổi** theo tài liệu phiên bản.

Với tính năng **đính kèm đúng một ảnh chứng từ**, **Android Photo Picker** thường là lựa chọn giảm quyền: hệ thống đưa người dùng chọn tệp/ảnh cụ thể, app nhận URI/grant theo contract. Không xin `READ_MEDIA_IMAGES` chỉ vì nhóm từng làm vậy ở bản cũ.

Test đường nâng cấp: user đã từng cấp thư viện rộng; bản mới chuyển sang picker; user chọn một ảnh rồi app bị kill; khi mở lại app phải quyết định **sao chép hợp lệ vào sandbox/outbox** khi grant còn hiệu lực hoặc yêu cầu chọn lại, **không âm thầm truy cập mọi ảnh**.

### 3.5. Vị trí gần đúng và độ chính xác nghiệp vụ

Một app có thể đã có quyền vị trí nhưng chỉ nhận **approximate/coarse**. Android 12+ cho phép người dùng chọn độ chính xác trong các luồng liên quan, theo OS/target rules; không mặc định khai `ACCESS_FINE_LOCATION` khiến OS phải cấp dữ liệu chính xác.

Ví dụ chính sách sản phẩm *giả định*:

| Tính năng | Tuổi location tối đa | Accuracy mong muốn | Fallback |
|---|---:|---:|---|
| Hiển thị kho gần đây | 5 phút | 500 m | Cho tìm kho thủ công |
| Đối chiếu vị trí giao hàng | 30 giây | 25 m | Cho user xác nhận và ghi chú |
| Xem bản đồ tham khảo | 10 phút | 1.000 m | Hiển thị last-known với timestamp |

Các con số là **ngưỡng nghiệp vụ ví dụ**. Nếu user cấp vị trí gần đúng, không hiển thị “đã xác minh chính xác 25 m” khi OS không cung cấp độ chính xác phù hợp. Nếu location service bị tắt, phản hồi khác **permission denied**; nếu dữ liệu stale, không lẫn với GPS/network yếu. Đặc biệt, location alone **không là bằng chứng chống gian lận tuyệt đối**.

### 3.6. Foreground services và quyền kiểu tác vụ

Các Android versions hiện đại siết **foreground service launch restrictions, service types, permissions, timeouts và background behavior**. Trên các mốc target SDK, app có thể phải khai đúng **foreground service type** cùng permission liên quan và đáp ứng điều kiện khi bắt đầu (ví dụ API cần *while-in-use permission* đối với vị trí/camera/microphone).

Một số điểm phân biệt:

- Một FGS có notification không đồng nghĩa **quyền bắt đầu FGS từ mọi background state**.
- Permission camera/location “khi dùng app” không tự cho phép khởi tạo FGS liên quan từ background trái quy tắc.
- WorkManager long-running worker/FGS behavior có thể chịu quy tắc FGS/JobScheduler tương ứng; không dùng WorkManager như cách né OS policy.
- Tác vụ **upload vài ảnh bền vững** không nhất thiết cần FGS; đánh giá kích thước, user initiation, tiến độ, constraints, background transfer API và giới hạn từng OS.
- Các quy tắc exact alarm, FGS types và timeouts có thể thay đổi theo SDK/version: **tra compatibility documentation tại thời điểm tăng target SDK**, test trên thiết bị thật.

**Không bật service type rộng hơn cần thiết** chỉ để build qua manifest validation. Type và permission phải phản ánh use case thực, privacy notice và runtime behavior.

### 3.7. Package update không làm mất tính chính xác của outbox

Giả sử người dùng có 12 phiếu `PENDING`. Trước update, một worker đã gửi phiếu số 9 và server commit nhưng ACK chưa về. Sau update, app chạy lại worker.

Thứ cần giữ:

1. **Stable operation ID** của phiếu 9, không tạo ID mới khi retry.
2. Transaction local/outbox không bị xóa bởi migration.
3. Backend thực hiện **idempotent processing**/reconciliation theo account.
4. App chỉ chuyển `PENDING → SYNCED` sau ACK/verified server state.
5. Khi user đã logout hoặc đổi account, worker cũ **không dùng token mới để gửi phiếu của account cũ**.
6. Nếu OS hoãn job, UI vẫn hiển thị trạng thái pending rõ; không tuyên bố mất dữ liệu vì chưa đồng bộ ngay.

Không thiết kế SLA dựa trên “WorkManager chắc chắn chạy trong đúng 30 giây sau update”. Scheduler dựa trên constraints/system state và không bảo đảm exact start time.

## 4. Android: code mẫu kiểm trạng thái quyền thay vì tin cache cũ

### 4.1. Manifest minh họa theo tính năng

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.CAMERA" />
    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />

    <!-- Chỉ cần cho build/feature hỗ trợ notification tương ứng. -->
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <!-- Không thêm BACKGROUND_LOCATION / FGS type hoặc media permissions
         nếu không có use case, disclosure và kiểm thử tương ứng. -->
    <application android:label="Kho Di Động">
        ...
    </application>
</manifest>
```

Đây là **fragment giải thích policy**, không phải manifest hoàn chỉnh. Manifest cuối cùng phải được **merged và audit trên release variant**, vì thư viện có thể tự thêm quyền/component; đối chiếu `minSdk/targetSdk`, Play requirements và target API trong build đã ký.

### 4.2. Kotlin: snapshot không suy từ version app

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

data class AndroidAccessSnapshot(
    val cameraGranted: Boolean,
    val coarseGranted: Boolean,
    val fineGranted: Boolean,
    val locationServicesEnabled: Boolean,
    val notificationsEnabled: Boolean
)

private fun Context.granted(permission: String): Boolean =
    ContextCompat.checkSelfPermission(
        this, permission
    ) == PackageManager.PERMISSION_GRANTED

fun readAndroidAccessSnapshot(context: Context): AndroidAccessSnapshot {
    val location = context.getSystemService(
        Context.LOCATION_SERVICE
    ) as LocationManager
    val servicesEnabled = if (Build.VERSION.SDK_INT >= 28) {
        location.isLocationEnabled
    } else {
        // Compatibility fallback phải được triển khai/kiểm theo minSdk;
        // code bài học dùng false bảo thủ để không suy "enabled".
        false
    }

    val canNotify = NotificationManagerCompat.from(
        context
    ).areNotificationsEnabled()
    val notificationPermission = if (Build.VERSION.SDK_INT >= 33) {
        context.granted(Manifest.permission.POST_NOTIFICATIONS)
    } else true

    return AndroidAccessSnapshot(
        cameraGranted = context.granted(Manifest.permission.CAMERA),
        coarseGranted = context.granted(
            Manifest.permission.ACCESS_COARSE_LOCATION
        ),
        fineGranted = context.granted(
            Manifest.permission.ACCESS_FINE_LOCATION
        ),
        locationServicesEnabled = servicesEnabled,
        notificationsEnabled = canNotify && notificationPermission
    )
}
```

**Phạm vi mã:** ví dụ dùng compile SDK có `POST_NOTIFICATIONS` và `LocationManager.isLocationEnabled`. Nhánh Android dưới API 28 chỉ minh họa **fallback bảo thủ**, không phải implementation đầy đủ cho app hỗ trợ OS cũ; production dùng API compat phù hợp, chẳng hạn AndroidX `LocationManagerCompat` theo dependency của nhóm. `notificationsEnabled` là đánh giá app-level/permission, **không bảo đảm mỗi notification channel được bật, DND không chặn, push được phân phối hay thông báo sẽ hiển thị**.

Trạng thái này là **snapshot tại một thời điểm**; trước khi thực thi camera/location/notification, hãy kiểm điều kiện tại điểm dùng, xử lý `SecurityException`/revocation và không giữ tài nguyên sau lifecycle.

### 4.3. Request permissions theo hành động

Một Android Activity có thể dùng `ActivityResultContracts.RequestPermission` thay vì tự điều khiển request code. Ví dụ rút gọn:

```kotlin
import android.Manifest
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class PhotoReceiptActivity : ComponentActivity() {
    private val cameraPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            // Recheck application state, rồi mới mở camera.
        } else {
            // Cho nhập phiếu không có ảnh hoặc chọn file theo policy.
        }
    }

    fun onCaptureRequested() {
        cameraPermission.launch(Manifest.permission.CAMERA)
    }
}
```

**Không mở permission dialog mỗi lần app launch** nếu người dùng chưa chọn tính năng. UI phải giải thích use case, cho phép từ chối và chỉ hướng dẫn vào Settings khi thích hợp (không spam). Khi process bị kill trong lúc request, callback/lifecycle phải phục hồi state an toàn.

### 4.4. Khởi động lại màn không đồng nghĩa quyền được giữ

Khi Activity được resume:

1. Đọc **snapshot mới** từ OS.
2. So với tính năng đang hiển thị (đặc biệt camera và location).
3. Nếu permission bị thu hồi, **dừng API/listener, xóa UI state nhạy cảm**, hiển thị fallback.
4. Nếu user chỉ cấp approximate, cập nhật **accuracy policy**, không nhầm thành precise.
5. Không tự tạo background location requests chỉ vì app resumed.

Một đơn kiểm thử v5.1 → v5.2 cần kiểm: đang mở camera → vào Settings từ chối camera → quay lại app → camera session không còn sử dụng quyền sai; phiếu offline đã nhập trước đó vẫn tồn tại.

### 4.5. Android 13 notification pre-grant không phải kết quả deterministic

Thay vì test “mọi user upgrade đều granted”, tổ chức **fixtures riêng**:

| Cohort thử nghiệm | Trước upgrade | Sau upgrade phải kiểm |
|---|---|---|
| Install mới | Chưa có app state | App hiển thị rationale/request đúng timing |
| OS upgrade, notifications enabled trước đó | App đủ/không đủ điều kiện pre-grant | Snapshot thực, channel states, UX fallback |
| OS upgrade, notifications disabled trước đó | Người dùng đã từ chối/tắt | Không tự bật lại trái quyết định |
| App update nhưng OS không đổi | Existing permission state | Không spam request, vẫn có in-app pending |
| Settings revoke sau update | User tắt khi app ở background | Recheck khi quay lại |

Tài liệu và test device phải ghi **API level, targetSdk, install/update history** vì cùng version app có thể ra trạng thái khác.

## 5. Android: kiểm WorkManager, JobScheduler, foreground service sau upgrade

### 5.1. Background contract là *durability + eligibility*, không phải đồng hồ hẹn giờ

Một bản nháp được tạo offline cần bảo đảm:

- **Durability:** trạng thái nghiệp vụ và operation ID nằm trên lưu trữ bền vững trước khi báo “Đã lưu cục bộ”.
- **Eligibility:** chỉ đồng bộ khi account/permission/network/battery constraints cho phép.
- **Idempotency:** retry sau mất ACK không tạo hai phiếu.
- **Observability:** UI/telemetry phân biệt `PENDING`, `IN_FLIGHT`, `SYNCED`, `RETRYABLE_FAILURE`, `BLOCKED`, `CONFLICT`.
- **Cancellation/ownership:** logout/revoke không cho job của account A chạy dưới B.
- **Eventual recovery:** sau restart/update/OS scheduling delay, worker có thể tiếp tục khi điều kiện cho phép.

Một job không được OS thực thi ngay **không tự là bug scheduler**; có thể do network, Doze, power policy, quotas, battery saver, standby bucket, device manufacturer restrictions hoặc OS lifecycle. App phải hiển thị trung thực tình trạng chờ, retry khi hợp lệ và có hướng thao tác thủ công khi cần.

### 5.2. WorkManager: vai trò và giới hạn

**WorkManager** thích hợp cho công việc nền trì hoãn được nhưng cần giữ lại qua process death theo contract của AndroidX; nó quản lý scheduling thông qua hệ thống phù hợp với OS/constraints. Tuy nhiên:

- Không đảm bảo **chạy tại một giây tuyệt đối** sau enqueuing.
- Một Worker có thể bị dừng và **chạy lại**, do đó side effects phải idempotent.
- Work IDs/unique names không thay **business operation IDs** của backend.
- Constraints như network yêu cầu, battery/storage conditions có thể thay đổi sau khi enqueue.
- Nâng version WorkManager có thể thay database/config/worker instantiation; phải test đường **pending work được tạo bởi app cũ → app mới**.
- Không dùng WorkManager để vượt giới hạn FGS, permissions hoặc background-start của OS.

### 5.3. Quy ước unique work để tránh hai bộ lập lịch cùng upload

Giả định mỗi account có một luồng đồng bộ nối tiếp. Thiết kế ví dụ:

```kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun schedulePendingSync(
    context: Context,
    accountOpaqueKey: String
) {
    // accountOpaqueKey phải là opaque, không chứa email/token/PII.
    val request = OneTimeWorkRequestBuilder<OutboxSyncWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "outbox-sync-$accountOpaqueKey",
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

**Ví dụ phụ thuộc lớp `OutboxSyncWorker` do app định nghĩa**; không phải mã hoàn chỉnh có thể build ngay. `KEEP` ngăn thay thế một unique work đã được duy trì ở trạng thái phù hợp, **không bảo đảm idempotency nghiệp vụ**. Nếu worker đang chạy mà một phiếu mới được thêm, phải bảo đảm **recheck outbox/drain policy hoặc enqueue lượt kế tiếp**; không suy mỗi lần gọi `enqueueUniqueWork` chắc chắn thêm một lịch mới.

Tên unique work/metadata có thể xuất hiện trong diagnostics, nên không nhúng email/account ID thật hoặc secret; dùng opaque key hoặc HMAC theo policy. Khi logout, thực hiện account-specific cancellation/disable và giữ pending records theo retention; không xóa dữ liệu đang chờ chỉ để tránh job chạy.

### 5.4. Worker phải chốt danh tính và trạng thái tại điểm gửi

Luồng khái niệm:

```text
Read row PENDING from database, bound to Account A.
    -> Verify row owner and current valid session for Account A.
    -> Verify retry allowance and network constraints.
    -> Send request with stable operation ID and A-scoped auth.
    -> If ACK:
         atomically mark A's row SYNCED (server revision recorded).
    -> If retryable failure:
         keep row PENDING, record backoff safely.
    -> If token revoked/logout:
         BLOCK/SUSPEND that account's work, never use B's token.
    -> If process dies after server commit:
         retry same operation ID; server reconciles idempotently.
```

**Không duyệt toàn bộ phiếu pending rồi gọi API bằng “current global token” đọc sau khi user đổi account**. Cần dùng account-scoped storage/credential resolver và kiểm session generation/cancellation; backend vẫn phải authorize theo token thực, không tin account ID client gửi.

### 5.5. Kotlin worker skeleton chú trọng status và cancellation

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class OutboxSyncWorker(
    appContext: Context,
    parameters: WorkerParameters
) : CoroutineWorker(appContext, parameters) {

    override suspend fun doWork(): Result {
        // SKELETON: lấy account scope và repository qua injection
        // an toàn. Không gắn session token vào WorkManager inputData.
        // 1. Lấy pending rows atomically từ DB theo account.
        // 2. Dùng stable operation ID và backend idempotency.
        // 3. Kiểm cancellation/owner/session trước mỗi side effect.
        // 4. 4xx denial cần phân loại, không retry vô hạn.
        // 5. Khi không có rows: success; lỗi tạm thời: retry.
        return Result.success()
    }
}
```

**Đây không phải worker production**: trả success ngay chỉ làm ví dụ khung, không thực hiện upload. Khi triển khai phải phân loại **permanent failure** khác **temporary retry**, quản lý backoff, rate limits, idempotency và tránh job báo success khi còn pending rows chưa được xử lý theo hợp đồng.

### 5.6. App upgrade có thể thay Worker class name

Một thay đổi ít để ý: app cũ đã enqueue work tham chiếu tên Worker class, app mới **đổi tên/xóa class** hoặc thay `WorkerFactory`. Pending work có thể không được khởi tạo nữa. Khi refactor:

- Liệt kê **worker class identifiers/unique names/input schema** đang persisted.
- Giữ compatibility adapter hoặc migration kế hoạch khi thay class.
- Dùng tests **enqueue dưới v5.1 → update package v5.2 → resume**.
- Không xóa WorkManager database để “chữa lỗi” nếu pending business actions còn cần thực hiện.
- Giữ **outbox DB là nguồn sự thật nghiệp vụ**, worker chỉ là scheduler/executor.

### 5.7. Thay target SDK là một thay đổi tương thích độc lập

Khi tăng target SDK, đánh giá:

1. Các **foreground service types/permissions** mới yêu cầu.
2. Background-start restrictions và while-in-use permission conditions.
3. Notification permission UI và FGS notification behavior.
4. Exact alarm eligibility/special access nếu có.
5. WorkManager/JobScheduler quota, network constraints, expedited work theo OS.
6. PendingIntent mutability/receiver exported rules nếu manifest đổi.
7. Ứng dụng đang có **old scheduled work**, chưa phải fresh install.

Đừng gộp mười thay đổi SDK/target/OS/permissions trong một PR mà không có **compatibility matrix và fallback**; khó xác định root cause nếu background sync giảm sau rollout.

### 5.8. Reboot, force-stop, package update, process kill khác nhau

| Sự kiện | Ý nghĩa test | Không được giả |
|---|---|---|
| Process bị OS kill | Process memory mất; DB/outbox phải sống | UI in-memory queue tự tồn tại |
| Người dùng force-stop app | OS có cơ chế hạn chế launch/scheduler riêng | Job vẫn tự chạy ngay |
| Reboot thiết bị | Scheduler/app startup chịu OS rules | Mọi worker chạy đúng một phút |
| Package update | Code/DB/worker identifiers thay | Mọi pending worker class cũ vẫn resolve |
| Account logout | Token/session đổi | Job của A dùng token của B |
| Battery/network restriction | Constraints tác động | `NetworkType.CONNECTED` = API reachable |

Một test đáng tin phải ghi **event được tạo ra thế nào** và kết quả quan sát; không gọi cả sáu hiện tượng là “app restart”.

### 5.9. Kiểm lỗi logic khi giảm quyền

Một bản nâng cấp có thể **không còn sử dụng background location**. Đó có thể là cải thiện riêng tư nhưng:

- Manifest/runtime logic phải bỏ request không cần thiết.
- Đừng để background worker vẫn cố truy cập location và crash/throw.
- DB cần xử lý bản ghi vị trí cũ đúng retention; không mặc định tất cả được phép giữ vô thời hạn.
- Nếu lịch sử hoạt động đã dựa trên GPS, UX/report phải gắn **nguồn và độ mới dữ liệu** thay vì diễn giải như vị trí hiện tại.
- Cập nhật Data safety/disclosures và kiểm server không còn yêu cầu vị trí để chấp nhận phiếu.

**Giảm một permission không chỉ là xóa một dòng manifest**: đó là thay đổi toàn bộ contract giữa UI, worker, API và dữ liệu.

## 6. iOS: đánh giá quyền truy cập, limited access và entitlement

### 6.1. iOS có nhiều cơ chế cho từng loại dữ liệu

| Nhu cầu | Framework/cấu hình | Điều thay đổi khi nâng cấp |
|---|---|---|
| Camera | AVFoundation, usage description, authorization | Trạng thái denied/restricted, lifecycle, device capability |
| Microphone | AVAudioSession/AVFAudio, privacy usage description | Microphone access/config và background behavior theo OS |
| Photos | Photos framework, PHPicker/PhotosPicker, limited access | Có thể chỉ xem ảnh được chọn; không tự suy full library |
| Vị trí | Core Location, when-in-use/always, reduced accuracy | Quyền và accuracy authorization có thể khác |
| Thông báo | UserNotifications authorization, provisional/time-sensitive theo use case | Permission/notification settings có thể bị user thay đổi |
| Tracking | App Tracking Transparency khi thực sự áp dụng | Tracking authorization riêng OS/store policy |
| Background execution | BackgroundTasks, background URLSession, background modes | OS scheduling/entitlement/capability constraints |
| Share extension | App Groups, NSItemProvider/file access | Extension sandbox, targets, provisioning, staged data |

**Usage description trong Info.plist** giải thích mục đích quyền theo API và OS rules. **Entitlement** cấp capability cho binary theo signing. **App Privacy disclosure** mô tả dữ liệu thu thập/sử dụng cho store/privacy. **PrivacyInfo.xcprivacy** khai loại dữ liệu/API/SDK ở phạm vi Apple yêu cầu. Bốn cơ chế có mục đích khác nhau; không thay thế lẫn nhau.

### 6.2. Photos limited access và photo picker

Người dùng có thể cấp ứng dụng quyền truy cập **một tập ảnh được chọn**, không phải toàn bộ thư viện, khi ứng dụng yêu cầu Photos library access. Nếu app chỉ muốn người dùng **chọn một ảnh chứng từ** thì **PHPicker/PhotosPicker** có thể cung cấp giao diện system picker thích hợp mà không cần quyền đọc toàn thư viện cho flow đó.

Khi update từ dùng Photos library sang picker:

- Không giữ logic cũ giả định mọi album/asset đều truy cập được.
- URI/file representation hoặc item provider từ picker có **lifetime/permission contract** riêng.
- Copy/transform ảnh cần **giới hạn kích thước, metadata/EXIF privacy và cleanup**.
- Nếu user thay đổi selected photos, app phải cập nhật library state, không dùng cache `authorized=true`.
- Nếu cần cập nhật ảnh trong thư viện, kiểm rõ **add-only vs read-write** authorization theo use case và OS.

Không dùng “limited → full” như điều kiện bắt buộc cho một tính năng vốn chỉ cần user chọn một tệp.

### 6.3. Core Location: always, when-in-use, reduced accuracy

Core Location có các trạng thái như `notDetermined`, `restricted`, `denied`, `authorizedWhenInUse`, `authorizedAlways`; độ chính xác có thể được người dùng giảm theo phiên bản hỗ trợ. Để đánh giá nâng cấp:

1. Đọc trạng thái **authorizationStatus** tại runtime; `restricted` khác user `denied`.
2. Kiểm **accuracyAuthorization** (full vs reduced) nơi API hỗ trợ.
3. Phân biệt location services toàn thiết bị bị tắt với quyền riêng của app.
4. Không tự yêu cầu **Always Authorization** chỉ vì “bản mới thêm background task”.
5. Ghi rõ feature/UX fallback cho approximate location; không giả có accuracy 25 m.
6. Không tiếp tục location updates ngoài policy khi view/scene/feature kết thúc.
7. Khi chỉ cần check-in lúc foreground, ưu tiên **When In Use** và yêu cầu tại thời điểm người dùng thao tác.

Một quyền `authorizedAlways` **không bảo đảm** GPS luôn sẵn, OS sẽ đánh thức app đúng giờ, hay background location phù hợp với chính sách của tổ chức/App Store.

### 6.4. Thông báo iOS

`UNUserNotificationCenter` quản lý notification authorization/settings. Các trạng thái và khả năng như **provisional, denied, authorized, ephemeral** hoặc các notification options có semantics theo nền tảng/OS và app type. Tại upgrade, cần:

- Kiểm settings hiện tại thay vì dựa trên cờ `askedOnce` cũ.
- Tách **đã xin quyền** với **có thể hiển thị loại notification cụ thể**.
- Không phụ thuộc vào notification để chứng minh outbox đồng bộ xong.
- Khi người dùng tắt thông báo, vẫn hiển thị **in-app pending/retry/error**.
- Tránh tạo notification “đã đồng bộ” trước server ACK.
- Không đưa nội dung chứng từ nhạy cảm vào lock-screen notification ngoài chính sách quyền riêng tư.

### 6.5. Swift: một permission snapshot không tự request quyền

```swift
import Foundation
import CoreLocation
import Photos
import UserNotifications

struct IOSAccessSnapshot {
    let locationStatus: CLAuthorizationStatus
    let locationPrecision: CLAccuracyAuthorization
    let photoLibraryStatus: PHAuthorizationStatus
    let notificationsStatus: UNAuthorizationStatus
}

@MainActor
final class IOSAccessObserver: NSObject {
    private let locationManager = CLLocationManager()

    func collect(
        completion: @escaping @MainActor (IOSAccessSnapshot) -> Void
    ) {
        let locationStatus = locationManager.authorizationStatus
        let precision = locationManager.accuracyAuthorization
        let photos = PHPhotoLibrary.authorizationStatus(
            for: .readWrite
        )

        UNUserNotificationCenter.current().getNotificationSettings {
            settings in
            Task { @MainActor in
                completion(
                    IOSAccessSnapshot(
                        locationStatus: locationStatus,
                        locationPrecision: precision,
                        photoLibraryStatus: photos,
                        notificationsStatus: settings.authorizationStatus
                    )
                )
            }
        }
    }
}
```

Ví dụ cần **iOS SDK và deployment target hỗ trợ các properties dùng trong mã** (với version thấp hơn cần availability checks) và Swift concurrency toolchain tương ứng. Với các thiết lập Swift strict concurrency mới, chuyển values qua closure/Task cần kiểm **Sendable/actor isolation** theo compiler; có thể đặt toàn bộ refresh trong một actor/coordinator với API async thay vì copy đoạn này nguyên xi. **Không thực thi API request permission** trong hàm collect; nó chỉ đọc snapshot để UI quyết định.

**Caveat:** Core Location accuracy status có ý nghĩa khi quyền location phù hợp; với notDetermined/denied không dùng precision để khẳng định người dùng đã cấp precise. `getNotificationSettings` là async callback và kết quả có thể đổi trước khi UI sử dụng; phải refresh khi app foreground và xử lý state changes.

### 6.6. SwiftUI scenePhase và quyền thay đổi qua Settings

```swift
import SwiftUI

struct PermissionAwareHome: View {
    @Environment(\.scenePhase) private var scenePhase
    let refreshAuthorization: () -> Void

    var body: some View {
        Text("Kho Di Động")
            .onChange(of: scenePhase) { _, newPhase in
                if newPhase == .active {
                    refreshAuthorization()
                }
            }
    }
}
```

Đây là **mẫu cho SwiftUI/iOS versions có overload `onChange(of:)` hai tham số**, không phải code áp dụng nguyên xi cho mọi deployment target. Phiên bản cũ có API closure khác. Khi scene active, **đọc lại** quyền; không tự động mở permission prompts mỗi lần user quay lại app. Nếu quyền bị thu hồi, dừng sensor/camera/location subscriptions và giữ nguyên các bản nháp không cần quyền đó.

### 6.7. APP Tracking Transparency khác quyền vị trí/ảnh

Nếu app hoặc SDK mới thực sự thực hiện **tracking** theo định nghĩa của Apple, phải đánh giá **ATT prompt/authorization và App Privacy disclosure** đúng chính sách. Không suy rằng `NSLocationWhenInUseUsageDescription` hoặc Photos permission đã bao phủ tracking. Ngược lại, không mặc định mọi SDK analytics đồng nghĩa ATT là bắt buộc; cần phân tích **dữ liệu được dùng để liên kết xuyên app/site, mục đích và platform policies**.

Khi người dùng từ chối tracking, app phải không dùng những phương pháp tương đương để vượt lựa chọn. Thu thập telemetry thiết yếu cho crash/debug có thể có cơ sở/policy khác, nhưng vẫn cần **minimization, disclosure và suppression/consent logic phù hợp**.

### 6.8. Info.plist và entitlements phải nhất quán với sản phẩm

| Đối tượng | Gì cần so trong upgrade | Ví dụ rủi ro |
|---|---|---|
| Camera usage text | Mục đích có đúng tính năng mới? | Text nói “quét mã” nhưng app chụp/đăng tải mọi ảnh |
| Location usage descriptions | When In Use/Always và purpose | User bị xin Always không có background use case |
| Background modes | Có đúng mode app thật cần? | Bật location mode nhưng không cleanup |
| BGTask identifiers | Entitlement/Info.plist/config và registration | App mới không nhận/cấu hình job đúng |
| App Group entitlement | App và Share Extension có cùng nhóm cần thiết? | Import staging không truy cập được |
| Associated Domains | Release links đúng domain? | Nhận nhầm staging URLs |
| Privacy manifest | Data types/reasons/SDK manifests | Bản phân phối có khai thiếu required reason |

**Không bật thêm background mode hoặc capability chỉ vì Xcode cho phép**. Mọi capability mở một trách nhiệm kiểm thử, privacy và signing riêng; audit cả embedded extension targets.

### 6.9. App upgrade không đổi quyền user thành quyết định của app

Giả sử v5.1 hiển thị bản đồ khi location `authorizedWhenInUse`. v5.2 muốn tính khoảng cách khi đang chạy nền. **Không được mặc định** nâng cấp đồng nghĩa user chấp nhận location always. Cần yêu cầu use case rõ, user-initiated permission flow, foreground fallback, lifecycle cleanup, privacy disclosure và phù hợp OS/store review. Nếu use case không thực sự cần Always, thiết kế lại để tính khi app mở hoặc khi user xác nhận.

## 7. iOS: BGTaskScheduler, background URLSession và dữ liệu bền vững

### 7.1. BGTaskScheduler không phải cron job

iOS có nhiều hình thức công việc nền: **BGAppRefreshTask**, **BGProcessingTask**, **background URLSession** cho truyền dữ liệu được hỗ trợ, push/background notifications có điều kiện, hoặc background modes chuyên biệt theo khả năng/nhiệm vụ hợp lệ. Hệ thống quyết định thời điểm và thời lượng chạy dựa trên điều kiện thiết bị, mức sử dụng app, power/network, policy và OS version.

**Không hứa** “BGTaskScheduler gọi chính xác vào 2:00” hoặc “silent push luôn đánh thức app”. Các request thường biểu đạt **earliest eligibility**, không phải lịch hẹn chắc chắn. App phải phục hồi nếu công việc chưa chạy, đã hết hạn hoặc bị kết thúc.

### 7.2. Khi nào dùng cơ chế nào?

| Nhu cầu | Phương án xem xét | Không nên giả định |
|---|---|---|
| Refresh nhẹ dữ liệu có thể hoãn | BGAppRefreshTask/đồng bộ khi foreground | Chạy theo phút chính xác |
| Bảo trì dài hơn khi OS cho phép | BGProcessingTask | Luôn có thời lượng lớn hoặc network |
| Upload/download file lớn | Background URLSession | Upload mọi in-memory stream đều sống qua termination |
| Notification từ server | APNs/user notification policies | Push nhận được tức worker đã chạy |
| Theo dõi vị trí liên tục theo chức năng hợp lệ | Core Location background modes khi thật cần | Always authorization bảo đảm mọi callback |
| Import file từ Share Extension | App Group staging + host import | Extension được chạy background vô hạn |

API/capabilities cụ thể, required Background Modes, `BGTaskSchedulerPermittedIdentifiers` và hỗ trợ theo iOS version cần kiểm với **Xcode/iOS SDK thực tế**. Chọn theo **durable business contract** và quyền user, không theo mẹo giữ app sống mãi.

### 7.3. Xin BGProcessingTaskRequest: earliest không phải deadline

Ví dụ cấu hình phần đăng ký tác vụ là **trách nhiệm startup app**. Dưới đây là phần schedule minh họa:

```swift
import BackgroundTasks
import Foundation

func submitOutboxProcessingRequest() throws {
    let request = BGProcessingTaskRequest(
        identifier: "com.example.warehouse.outbox"
    )
    request.requiresNetworkConnectivity = true
    request.requiresExternalPower = false
    request.earliestBeginDate = Date(
        timeIntervalSinceNow: 15 * 60
    )
    try BGTaskScheduler.shared.submit(request)
}
```

**15 phút là thời điểm sớm nhất được đề nghị**, không phải cam kết chạy sau 15 phút. Khi triển khai thực tế, phải:

- Khai đúng permitted identifier/capability/background mode nếu OS yêu cầu.
- Đăng ký handler phù hợp **trước khi OS gọi task**, theo app lifecycle.
- Xử lý `expirationHandler`, cancellation, `setTaskCompleted(success:)` và reschedule khi cần.
- Không báo thành công cho business record khi chưa có ACK.
- Không gọi scheduling liên tục vô hạn khi OS không cấp.
- Kiểm số lượng pending task requests và restrictions theo phiên bản iOS.

### 7.4. Vòng đời một processing task

```mermaid
sequenceDiagram
    participant OS as iOS BGTaskScheduler
    participant App as Kho Di Động
    participant DB as Local outbox
    participant API as Authorized backend
    App->>OS: Submit eligible processing request
    Note over OS: OS may defer, throttle or not launch at expected time
    OS->>App: Launch task handler when eligible
    App->>DB: Read account-scoped pending operations
    App->>API: Retry stable operation ID
    alt ACK received and session valid
        API-->>App: Confirm server revision
        App->>DB: Mark corresponding row SYNCED
    else Network/auth temporary failure
        App->>DB: Keep PENDING or BLOCKED
    end
    alt Time/energy budget expires
        OS->>App: Expiration handler
        App->>App: Cancel cooperative work; persist safe state
    end
    App->>OS: setTaskCompleted according to actual task outcome
    App->>OS: Reschedule if outstanding eligible work
```

Không đánh dấu business task `SYNCED` chỉ vì `BGTaskScheduler` handler gọi `setTaskCompleted(success: true)`: API này báo **trạng thái xử lý BG task cho OS**, không phải xác nhận giao dịch backend. Hai miền trạng thái phải tách biệt.

### 7.5. Background URLSession và file-based transfers

Với upload/download được hỗ trợ trong background session, iOS có thể quản lý transfer tách khỏi thời gian sống của process ứng dụng. **Upload từ một file** thường phù hợp hơn in-memory body cho background transfer; app phải giữ file nguồn còn hợp lệ và xử lý completion/error, auth, account scope, retry ở delegate/relaunch.

Ví dụ cấu hình cơ bản (chưa thực hiện transfer):

```swift
import Foundation

func makeBackgroundTransferConfiguration() -> URLSessionConfiguration {
    let configuration = URLSessionConfiguration.background(
        withIdentifier: "com.example.warehouse.transfer"
    )
    configuration.sessionSendsLaunchEvents = true
    configuration.isDiscretionary = true
    return configuration
}
```

Khi tạo `URLSession` background cần **delegate/queue phù hợp** và xử lý app relaunch/completion events theo OS API. `isDiscretionary = true` cho phép hệ thống tối ưu thời điểm trên network/power; không phù hợp nếu product contract yêu cầu hoàn tất ngay. Với export/file cache cũ sau update, kiểm **đường file còn tồn tại, sandbox scope, upload ID, quyền account** và cleanup. Không giả mọi tác vụ mạng được phép chạy vô hạn hoặc được OS giữ khi người dùng force-quit app.

### 7.6. Thời gian quan sát có ba mốc

```text
ObservedAt: user creates offline receipt at 09:00
LocalCommittedAt: database transaction commits at 09:00:02
ServerAcknowledgedAt: server accepts upload at 10:48:13
```

Đây là **ví dụ thời gian**, không phải kết quả thực. Báo cáo phải phân biệt **thời điểm nghiệp vụ quan sát**, **thời điểm lưu cục bộ** và **thời điểm server xác nhận**. Nếu app được OS hoãn chạy nền một giờ, không sửa `ObservedAt` thành thời điểm upload để báo sync “nhanh hơn”; làm vậy thay đổi ý nghĩa dữ liệu.

### 7.7. BGTask registration/identifier thay đổi qua upgrade

Nếu bản cũ dùng identifier `com.example.warehouse.sync.v1` và bản mới đổi sang `com.example.warehouse.sync.v2`:

- Kiểm các requests đã submit trong môi trường cũ; không giả OS tự migrate identifier.
- Có thể cần **cancel/reschedule** theo API được phép; business outbox vẫn là nguồn sự thật.
- Không để hai handlers vừa upload cùng một phiếu với operation IDs khác nhau.
- App Group/DB schema/URLSession identifiers cần được xem là **persisted integration contracts** khi refactor.
- Test upgrade khi device đang offline, app chưa chạy lại ngay, hoặc handler cũ hoàn tất sau khi app đã thay logic.

Kết luận tương tự Android: scheduler records là **cơ chế thực thi**, không thay dữ liệu nghiệp vụ bền vững.

### 7.8. Background work không được dùng để thu thập quyền trái mục đích

Nếu user cấp camera/microphone/location để thao tác foreground, đợt nâng cấp không được lợi dụng background execution để âm thầm thu dữ liệu ngoài feature/policy. Một số background modes yêu cầu entitlement/capability và được App Store review; quyền foreground không tự chuyển thành Always. Cần:

1. Feature owner chứng minh **mục đích và necessity**.
2. Privacy owner duyệt dữ liệu và disclosure.
3. Platform engineer xác minh OS/entitlement restrictions.
4. QA kiểm revoke, app background/foreground, process termination.
5. Product cung cấp user controls và fallback.

### 7.9. Kiểm một flow iOS sau upgrade

```text
Old app:
  One receipt saved locally, photo upload PENDING.
  User denied Photos Library full access but chose one photo via picker.

Upgrade:
  Install new app build in-place; do not uninstall first.
  Migrate DB; retain authorized staging file and operation ID.

New app:
  On active scene, read current permission state.
  Background transfer may remain deferred.
  UI displays PENDING with observed timestamp.
  When network + OS allow, retry same operation ID.
  On ACK, show SYNCED and cleanup safe temporary copy.

Expected:
  no automatic full library access request,
  no cross-account upload,
  no duplicate server receipt,
  no missing local draft.
```

### 7.10. iOS force-quit và user intent

Một thao tác force-quit của user, background app refresh settings, low power mode, hệ thống giới hạn resources hoặc chính sách thông báo có thể ảnh hưởng background opportunities. Không thiết kế SLA quan trọng **chỉ dựa vào một silent push hoặc BGTask**. Khi user mở lại app, cần **resume queue chủ động**, kiểm auth/permission và hiện trạng thái pending để họ có khả năng tiếp tục công việc.

## 8. Privacy impact assessment: app code, SDK, server và hồ sơ cửa hàng

### 8.1. “Có permission” và “thu thập dữ liệu” không đồng nghĩa

Một app có thể xin quyền camera nhưng chỉ xử lý ảnh trên máy và **không upload**; một SDK analytics có thể không cần quyền mới mà vẫn gửi **identifiers/diagnostics** ra mạng. Vì vậy đánh giá privacy phải dựa vào **luồng dữ liệu thực**, không chỉ vào danh sách OS permissions.

| Câu hỏi | Ví dụ có kiểm soát | Ví dụ rủi ro |
|---|---|---|
| **Thu gì?** | Số lần retry aggregate, không có thông tin phiếu | Raw ảnh, GPS, email trong crash log |
| **Từ đâu?** | User chọn một tệp trong picker | Quét toàn thư viện sau khi update |
| **Dùng để làm gì?** | Hoàn tất upload phiếu | Dùng cùng dữ liệu để profiling quảng cáo |
| **Gửi cho ai?** | Backend được công ty kiểm soát | SDK mới thêm third-party destination |
| **Lưu bao lâu?** | Có retention/deletion policy | Event logs vô hạn, không có owner |
| **Có liên kết với user?** | Mã lỗi aggregate | Device ID gắn email/account |
| **User kiểm soát được không?** | Không cấp vị trí vẫn nhập phiếu được | Feature tự âm thầm bật location collection |
| **Cơ sở/notice nào?** | Privacy notice/consent theo policy | Thay đổi mục đích mà không cập nhật disclosure |

**Không suy từ các ví dụ rằng một loại thu thập luôn hợp pháp hoặc luôn cần cùng loại đồng ý.** Quy định pháp luật, cơ sở pháp lý, Apple/Google policies, loại dữ liệu và bối cảnh tổ chức khác nhau. Bài dạy cách xác minh và ghi nhận, không là tư vấn pháp lý.

### 8.2. Inventory dữ liệu ở mức field, không chỉ “analytics: yes”

Ví dụ một bảng đánh giá SDK v2 → v3:

| Data field / event | v5.1 | Dự kiến v5.2 | Hành động |
|---|---|---|---|
| App crash stack | Đã thu | Giữ, giảm nội dung nhạy cảm | Kiểm symbol/retention |
| OS version, app build | Đã thu | Giữ | Document necessary scope |
| Safe event correlation ID | Đã thu | Giữ | Ensure không là tracking identifier |
| Precise GPS | **Không thu trong crash** | SDK mới đề nghị thêm | **Block** cho đến khi có purpose/approval |
| Email của nhân viên | Không thu | SDK plugin tự đề nghị | Reject/default-off, tránh PII |
| Document filenames | Không thu | SDK file uploader có thể log | Sanitize, test error paths |
| Retention 30 ngày | Ví dụ policy hiện tại | SDK default 90 ngày | Review/override/contract |
| New network endpoint | Không có | Third-party mới | Vendor/data transfer/security review |

Với dữ liệu như GPS, ảnh chứng từ, mã phiếu có PII, bước review nên kiểm **bản payload thật trên môi trường test đã được phép**, không upload dữ liệu sản xuất vào công cụ kiểm thử. Chọn **synthetic fixtures**, log request metadata không nhạy cảm và giữ bằng chứng đã redacted.

### 8.3. Android Data safety và permission declarations

Trên Google Play, **Data safety section/declarations** và các biểu mẫu permission/capability liên quan phải phản ánh cách ứng dụng và SDK xử lý dữ liệu theo **chính sách Play tại thời điểm phát hành**. Khi thêm SDK hoặc background location use case:

1. Kiểm quyền/manifest trên **artifact phân phối cuối**, không chỉ source.
2. Liệt kê field/data types thật sự collected/shared và mục đích.
3. Kiểm SDK bên thứ ba và SDK-initiated network traffic.
4. Phân biệt **processing trên thiết bị** với dữ liệu được truyền đi theo definitions của Play.
5. Xác định các disclosures, prominent disclosure/consent flows, data deletion controls và retention requirements nếu áp dụng.
6. Cập nhật store listing, privacy policy và review artifacts theo đúng quy định hiện hành.
7. Chỉ phát hành khi người chịu trách nhiệm privacy/security đã xác nhận.

Một quyền được hệ điều hành cấp **không đồng nghĩa chính sách Play cho phép mọi mục đích thu thập dữ liệu**. Không dựa vào “Play Console không báo lỗi tự động” như bằng chứng disclosure đúng.

### 8.4. Apple App Privacy disclosures và privacy manifests

Apple có **App Privacy details** trên App Store và cơ chế **privacy manifests** cho app/SDK theo chính sách hiện hành. Các khai báo có phạm vi và định nghĩa riêng:

- **App Privacy details:** mô tả data types thu thập, liên kết và sử dụng theo các câu hỏi và policies của Apple.
- **PrivacyInfo.xcprivacy:** manifest về các loại data/tracking/required-reason API categories trong phạm vi Apple quy định.
- **Third-party SDK privacy manifests/signatures:** đối chiếu thư viện được Apple áp dụng yêu cầu với version/packaging thực.
- **Usage descriptions & entitlements:** là điều kiện truy cập API/capability, không phải privacy questionnaire.

Nếu một SDK analytics mới thay data collection, việc chỉ cập nhật `PrivacyInfo.xcprivacy` **chưa bảo đảm App Privacy details hoặc privacy policy đúng**. Ngược lại, chỉ sửa App Privacy details không thay khả năng OS từ chối API vì usage description/entitlement sai.

**Các danh sách “required reason API” và “SDK yêu cầu privacy manifest/signature” có thể thay đổi**; luôn kiểm tài liệu Apple và validation của đúng Xcode/App Store Connect lúc release.

### 8.5. Third-party SDK diff là yêu cầu phát hành

Một dependency update phải có bảng:

```text
SDK: AnalyticsHelper 2.x -> 3.x (fictional)
Reason: crash diagnostics upgrade
New Android manifest permissions?    [inspect merged release manifest]
New exported components/receivers?   [inspect merged manifest]
New iOS PrivacyInfo.xcprivacy?       [inspect actual SDK package]
New Apple required-reason API usage? [check current policy]
New data fields / network endpoint?  [observe test traffic]
New background jobs/flush behavior?  [test lifecycle]
Default retention / opt-out changes? [review vendor contract]
Risk owner / approval:               [security/privacy]
```

**Không chỉ xem changelog vendor**. SDK có thể khởi tạo ở app startup, thay default flags hoặc thêm dependencies phụ. Build ra cuối cùng mới phản ánh các permissions/privacy manifests/entitlements thực có; test runtime cho biết **đã thực gửi gì**. Khi SDK thay đổi mục đích xử lý dữ liệu, cần review trước khi phát hành, kể cả khi UI không đổi.

### 8.6. Privacy-by-design trong telemetry nâng cấp

Telemetry phục vụ rollout là cần thiết, nhưng phải **tối thiểu hóa**:

```json
{
  "event": "upgrade_background_sync_outcome",
  "appVersion": "5.2",
  "osFamily": "android",
  "osMajor": "example",
  "permissionCategory": "location_approximate",
  "syncOutcome": "deferred_network_constraint",
  "pendingAgeBucket": "1h-6h",
  "traceId": "nonsecret-correlation-id",
  "rawLocation": null,
  "documentBody": null,
  "accountEmail": null
}
```

Đây là schema minh họa; dùng version/bucket/categories có **kích thước nhóm đủ**, tránh biến trace ID thành persistent cross-app tracking ID. Ngay cả metadata aggregate cũng có thể mang rủi ro nhận dạng nếu quá chi tiết hoặc kết hợp giữa nhiều nguồn; cân nhắc sampling, retention, access control, privacy review và policy của người dùng.

### 8.7. Quyền riêng tư của dữ liệu ngoại tuyến

Sau upgrade, DB migration không được:

- Copy access token/ảnh gốc vào analytics log.
- Tạo bản backup **không mã hóa** chứa thông tin nhạy cảm ngoài storage policy.
- Trộn namespace account A/B trong cache migration.
- Giữ file staging sau khi user xóa phiếu nếu retention/deletion policy yêu cầu xóa.
- Tự upload dữ liệu chỉ được user chọn lưu cục bộ khi mục đích chưa cho phép.
- Lưu vị trí/ảnh ở phiên bản mới lâu hơn mà không có quyền/mục đích và disclosure tương ứng.

Nếu mục tiêu là giảm thu thập, phải kiểm **server payload + storage + vendor SDK** thực sự thay đổi, không chỉ tắt một nút UI.

### 8.8. Privacy regression gate

| Phát hiện | Xử lý theo chính sách nhóm ví dụ |
|---|---|
| SDK mới gửi raw GPS không có mục đích được duyệt | **Block rollout**, tắt data path |
| Data safety/App Privacy chưa khớp data collection thực | **Block release**, cập nhật chính xác |
| Crash logs chứa ảnh/phiếu/tokens | **Incident/security triage**, stop collection/rotate if needed |
| User đã từ chối location nhưng background worker vẫn truy cập | **Block**, sửa permission gate/cancellation |
| Lỗi typo ở text mô tả không ảnh hưởng policy | Review theo quy trình, sửa trước/phù hợp release gate |
| Có thay đổi third-party retention | Vendor/privacy review; không mặc định acceptable |

Những tiêu chí “block” trên là **khuyến nghị quản trị rủi ro cho app giả định**, không phải một phân loại pháp lý chung cho mọi nước. Với sự cố đang xảy ra, cần cân nhắc phạm vi ảnh hưởng, thông báo theo chính sách/pháp luật và kiểm soát việc lưu giữ chứng cứ.

## 9. Thiết kế upgrade-path tests theo cohort và đường trạng thái

### 9.1. Đừng xây một ma trận đầy đủ rồi bỏ dở

Nếu có 4 app versions, 5 OS profiles, 5 permission states, 4 network modes, 3 account states và 3 data states, toàn bộ kết hợp là:

```text
4 × 5 × 5 × 4 × 3 × 3 = 3,600 combinations.
```

Không nhất thiết chạy 3.600 E2E tests. Thay vào đó:

1. **Liệt kê tất cả trục và định nghĩa rõ từng trạng thái**.
2. Chọn **high-risk combinations** theo thay đổi: Android target SDK mới + background location denied; iOS limited photos + Share Extension import; app update + pending outbox; SDK mới + telemetry opt-out.
3. Dùng **pairwise hoặc risk-based sampling** cho phần còn lại, với owner đánh giá coverage.
4. Phân biệt **simulator/emulator tests** và **physical-device/Store-channel tests**.
5. Đo kết quả trên bản build đã ký đúng, dữ liệu fixture đúng và OS/device đúng.
6. Bảo đảm **mọi hard invariant** (không mất phiếu, không lộ data A→B, không gửi secret, không duplicate server records) có **ít nhất một test cưỡng bức lỗi/race**.

Một ma trận ít dòng nhưng có lý do chọn rủi ro thường tốt hơn 3.600 dòng checklist “chưa chạy”.

### 9.2. Bốn nhóm đường nâng cấp khác nhau

| Nhóm | Trình tự | Điều cần kiểm |
|---|---|---|
| **App only** | Cài v5.1 → tạo state → update v5.2, giữ OS | DB, pending work, permissions và UI |
| **OS only** | Giữ v5.1 → update OS | Permission/FGS/background compatibility của app cũ |
| **Both, app first** | v5.1 → v5.2 → OS mới | Chính sách target SDK và OS sau update |
| **Both, OS first** | OS cũ → OS mới trên v5.1 → v5.2 | Pre-grant/revoke và migration khi app update sau |

Thứ tự khác nhau có thể có **khác biệt về grants, process state và package manager behavior**; không gộp hai đường “app first” và “OS first”. Nếu nhóm chỉ hỗ trợ một phần paths, cần nêu rõ lý do coverage và giới hạn kết luận.

### 9.3. Test in-place update theo chuỗi sự kiện

```mermaid
sequenceDiagram
    actor User
    participant Old as App v5.1
    participant Local as Local DB / outbox
    participant OS as OS package update
    participant New as App v5.2
    participant Server as Backend
    User->>Old: Create receipt PENDING with optional photo
    Old->>Local: Commit record + stable operation ID
    OS->>OS: Replace app package preserving app data
    User->>New: Reopen upgraded app
    New->>Local: Migrate schema and reconcile pending work
    New->>OS: Read CURRENT permissions and service settings
    New-->>User: Show truthful PENDING / fallback state
    OS->>New: Permit eligible background work at an unspecified time
    New->>Server: Retry same operation ID with account-scoped auth
    Server-->>New: ACK or retryable/denied response
    New->>Local: Atomic state transition / preserve pending
    New-->>User: SYNCED only on authorized ACK
```

Để kiểm đúng, **không uninstall v5.1 trước khi cài v5.2**. Package/bundle identity phải đủ điều kiện upgrade hợp lệ; với Android signing lineage và iOS signing/bundle ID, test cần chính danh tính được phân phối. Dùng test tenant/synthetic data, không sửa dữ liệu nhân viên thật.

### 9.4. Android upgrade cases tối thiểu

| Case | Trạng thái trước nâng cấp | Tác vụ | Kỳ vọng sau |
|---|---|---|---|
| A-UP-01 | Camera denied | Mở form nhập phiếu | Không crash; có nhập không ảnh |
| A-UP-02 | Location approximate | Check-in cần 25 m | Không giả precise; fallback |
| A-UP-03 | Location service off | Mở map | Giải thích service off khác permission |
| A-UP-04 | Notifications off | Outbox pending | In-app status không phụ thuộc notification |
| A-UP-05 | Photo library limited | Đính kèm ảnh mới | Chỉ dùng ảnh được chọn/picker |
| A-UP-06 | WorkManager pending | Update app rồi network bật lại | Worker resolve, không duplicate |
| A-UP-07 | Account A logout, B login | Worker A tiếp tục | B không dùng token để gửi A |
| A-UP-08 | Device restricted battery | Chờ background sync | Dữ liệu bền vững, UX truthful |
| A-UP-09 | New target SDK + FGS | Bắt đầu service dưới background state | Không crash/vi phạm policy |
| A-UP-10 | Raw GPS removed from telemetry | Gây lỗi synthetic | Payload không còn GPS |

### 9.5. iOS upgrade cases tối thiểu

| Case | Trạng thái trước nâng cấp | Tác vụ | Kỳ vọng sau |
|---|---|---|---|
| I-UP-01 | Photos limited | Chọn chứng từ | Không đòi full library vô cớ |
| I-UP-02 | Location reduced accuracy | Check-in | Fallback chính xác trung thực |
| I-UP-03 | Notification denied | Upload deferred | Pending vẫn hiển thị trong app |
| I-UP-04 | BGProcessing request pending | App update | Outbox khôi phục/reschedule được |
| I-UP-05 | Background URLSession upload | App bị OS terminate/relaunch | Completion/reconciliation đúng |
| I-UP-06 | Share Extension staging | App cập nhật, import sau login | App Group entitlement + account checks |
| I-UP-07 | Usage description changed | Bật camera/loc | Prompt đúng mục đích nếu cần |
| I-UP-08 | SDK privacy manifest new | Archive/export | Disclosures/required-reason validation |
| I-UP-09 | Account switch during async task | Server response cũ | No cross-account cache/UI leak |
| I-UP-10 | User force-quits | Outbox deferred | Không giả exact background delivery |

### 9.6. Các thao tác phải được kiểm trên máy thật

Simulator/emulator hữu ích cho domain logic, database migration, nhiều permission paths; nhưng hardware/OS policy của **camera, background, notification, low-memory, thermal, battery restriction** không hoàn toàn đại diện thiết bị thật. Cần chọn **minimum-supported, phổ biến và một nhóm thiết bị bị giới hạn tài nguyên**; ghi app/OS/build/targetSDK/network/permission history.

### 9.7. Không điều khiển OS bằng cách thay lịch mong muốn

Để test scheduler, tránh các assertion:

```text
FAIL if BGTask has not run at exactly T+15 minutes.
FAIL if WorkManager has not synchronized at exactly T+30 seconds.
```

Thay bằng:

- **Unit test** eligibility/backoff/retry logic với fake clock/scheduler.
- **Integration test** khi job được gọi: state transitions/idempotency/cancellation.
- **Device smoke** dưới điều kiện thực: pending tồn tại, eventual opportunity/foreground recovery, UI status truthful.
- **Operational metric** phân phối pending age theo OS/battery/network cohorts.
- Chỉ thiết lập deadline cứng nếu **platform thực hỗ trợ contract deadline** cho use case và đã kiểm đủ điều kiện.

### 9.8. DB migrations và quyền riêng tư cùng một giao dịch

Một migration từ schema 14 sang 15 có thể thêm `photoSource`, `locationAccuracy` và `retentionCategory`. Cần:

1. Bảo đảm **schema upgrade không xóa pending rows**.
2. Có default cho record cũ không có trường mới và không suy `precise`.
3. Không tạo dữ liệu mà trước đó app **không thực thu**.
4. Mỗi bản ghi giữ account/tenant scope, operation ID và observed timestamp.
5. Chia giai đoạn migration nếu lượng dữ liệu lớn, tránh block main/UI.
6. Chạy **backup/recovery/integrity tests** theo công nghệ lưu trữ.
7. Khi có deletion/retention requirement, migration phải giữ/áp dụng chính sách đó.

Migrations có thể **không đảo ngược** hoàn toàn. Phát hành “rollback binary cũ” sau khi DB đã nâng schema không tự an toàn; thiết kế **forward-compatible DB/API** hoặc quy trình hotfix/recovery thực tế.

## 10. Đưa đánh giá vào release gate và staged rollout

### 10.1. Risk register có owner và kiểm soát

| Risk ID | Delta | Impact | Likelihood/evidence | Detection | Giải pháp/gate |
|---|---|---|---|---|---|
| R-01 | Thay permission location flow | Trung/cao | Tests approximate/denied | Permission outcome telemetry | Fallback, no precise claim |
| R-02 | Tăng target SDK, FGS restrictions | Cao | OS/target device tests | Worker failure & pending age | Adjust type/scheduling |
| R-03 | Đổi WorkManager/BGTask identifier | Cao | In-place pending upgrade tests | Outbox gap/duplicate rate | Compatibility/reconciliation |
| R-04 | SDK analytics gửi data field mới | Rất cao | Vendor diff + observed payload | Synthetic traffic audit | Block until privacy approval |
| R-05 | Schema migration account scope sai | Rất cao | Upgrade-path account tests | Unauthorized result | Block, fix and reconcile |
| R-06 | Store disclosures chưa cập nhật | Cao | Store/privacy review | Release checklist | Block publication |
| R-07 | Notification revoked | Thấp/trung theo use case | OS/settings matrix | Support/notification metrics | In-app pending UX |

**Rủi ro không là một tích số magic**: một leak raw GPS/PII có xác suất thấp vẫn có thể là **hard blocker**. Nhóm có thể dùng impact×likelihood×detectability để sắp ưu tiên, nhưng **không được dùng điểm thấp để override security/privacy/data integrity gates**.

### 10.2. Staged rollout phải có cohort và khả năng tạm dừng

Một kế hoạch ví dụ:

```text
Gate 0: internal + QA, upgrade paths pass.
Gate 1: canary 1% eligible devices/accounts.
Gate 2: expand to 5% after minimum observation criteria met.
Gate 3: expand to 25% with OS/permission cohort review.
Gate 4: full rollout after release owner approval.
```

Các tỷ lệ chỉ là **mốc minh họa do nhóm chọn**; kênh phân phối có thể có cơ chế/quy tắc staged rollout riêng. Khi chọn cohort, bảo đảm đủ đại diện **device/OS, app history, permission state, pending work**, tránh chỉ chọn các máy mạnh/có Wi-Fi ổn định.

### 10.3. Metrics có tử số, mẫu số và điều kiện quan sát

| Metric | Tử số / đo lường | Mẫu số/bối cảnh | Không diễn giải sai |
|---|---|---|---|
| Permission-denied rate | Số yêu cầu bị từ chối | Số prompt thực sự hiển thị, theo loại quyền | Không dùng tổng users làm mẫu số nếu không có prompt |
| Background sync success | Số eligible operations có ACK | Các operations đến hạn đủ điều kiện | “Không chạy ngay” không tự là thất bại |
| Pending-age p95 | P95 tuổi pending records | Distribution theo cohort/period | Không dùng mean để bỏ tail |
| Duplicate server receipt | Duplicate logical operations | Số unique operation IDs/attempts theo định nghĩa | Không chỉ đếm HTTP retries |
| Crash/ANR/hang | Affected sessions/devices theo nguồn | Matched app/OS/device cohort | Raw events ≠ users affected |
| Privacy leakage | Bất kỳ payload sai policy | Audit fixture/traffic scope | **Zero tolerance** nếu chứa secret có trọng yếu |
| App update adoption | Thiết bị đang chạy new build | Eligible installed base | Không nhầm với cumulative downloads |

**Định nghĩa chính xác** cần được ghi trước rollout. Nếu app v5.2 có nhiều người dùng Android phiên bản cũ hơn v5.1, so tỷ lệ tổng thể có thể tạo *cohort mix bias*. So nhóm **tương đương** theo OS, thiết bị, quyền, network và workload khi có thể.

### 10.4. Một stop condition ví dụ

Nhóm minh họa đặt:

```text
Critical hard blockers:
  - any confirmed cross-account data leakage
  - any unapproved GPS/token/personal-document upload
  - confirmed local outbox data loss or duplicate business operation
  - signed artifact/OS permission workflow violates required policy

Operational watch thresholds (illustrative, not OS standards):
  - pending-age p95 over 6 hours on otherwise eligible network cohort
  - repeated background scheduling failures tied to new build
  - large step change in permission request abandonment

Decision:
  pause rollout, isolate cohort and verify before expansion.
```

Một stop condition khác nhau có thể cần theo **mức nghiêm trọng**. Không coi “rollout paused” là việc đã khắc phục user đang dùng bản mới; cần **feature kill-switch, backend mitigation, hotfix, data reconciliation và user communication** tùy impact.

### 10.5. Không mặc định có thể rollback binary

Trên mobile, app đã cập nhật có thể không thể tự hạ xuống binary trước theo kênh phân phối thông thường. Nếu phiên bản mới đã nâng DB schema hoặc thay encryption key/namespace, downgrade có thể làm mất dữ liệu hoặc không đọc được. Cần thiết kế:

- **Server-side backward compatibility** trong giai đoạn song song version.
- Feature flags dừng phần mới có rủi ro (không được che migration lỗi âm thầm).
- Schema migration có kế hoạch recovery và verified backup.
- Tác vụ pending đủ idempotent/recoverable để **hotfix tiếp theo** xử lý.
- Chặn thay đổi API có thể khiến app cũ không đồng bộ được ngay sau rollout.

### 10.6. Một artifact “pass build” chưa là “pass upgrade”

Release candidate v5.2 chỉ đủ điều kiện khi có:

1. Source commit và signed artifacts đúng.
2. **Migration from supported old versions** trên test fixtures.
3. Permission/limited/revoked states trên OS cohorts.
4. Background pending jobs được khôi phục đúng.
5. Privacy payload/disclosure diff được duyệt.
6. Backend compatibility + account isolation.
7. Observability + stop/mitigation plan.
8. Release approval với phạm vi cohort ban đầu.

## 11. Tách quyết định nghiệp vụ khỏi quyền OS bằng policy evaluator

### 11.1. Cùng một chức năng có thể không cần một quyền đã bị thu hồi

Giả sử user tạo phiếu có ảnh **khi camera còn được cấp quyền**. Sau đó user thu hồi camera, và một worker cần upload **file snapshot đã lưu hợp lệ**. Việc upload file đã được tạo, đã được user đồng ý theo policy, **không nhất thiết cần xin lại quyền camera**. Nếu logic viết “camera denied → không upload mọi phiếu cũ”, app có thể làm kẹt outbox không cần thiết.

Quyết định đúng cần tách:

- **Quyền thu thập mới:** mở camera, chụp vị trí, chọn ảnh.
- **Quyền xử lý/lưu/truyền dữ liệu đã có:** theo consent, account, retention và product contract.
- **Eligibility của background work:** network, account token, OS scheduling, cancellation/constraints.
- **Backend authorization:** server xác thực user/session và quyền với phiếu.

Không có nghĩa app được tiếp tục upload mọi ảnh cũ sau khi user thu hồi một quyền: nếu **user cũng thu hồi consent upload, xóa dữ liệu hoặc privacy policy hạn chế việc tiếp tục xử lý**, phải tôn trọng policy đó. Sự khác nhau nằm ở **API permission** và **mục đích sử dụng dữ liệu**.

### 11.2. Kotlin: quyết định eligibility thuần có thể unit test

```kotlin
data class PendingUpload(
    val operationId: String,
    val ownerAccount: String,
    val userApprovedUpload: Boolean
)

data class ActiveSession(
    val accountId: String,
    val generation: Long,
    val uploadCredentialUsable: Boolean
)

enum class UploadBlockReason {
    NO_SESSION,
    WRONG_ACCOUNT,
    NO_USER_APPROVAL,
    INVALID_CREDENTIAL,
    NETWORK_UNAVAILABLE
}

sealed interface UploadEligibility {
    data object Eligible : UploadEligibility
    data class Blocked(val reason: UploadBlockReason) : UploadEligibility
}

fun decideUploadEligibility(
    row: PendingUpload,
    session: ActiveSession?,
    networkUsable: Boolean
): UploadEligibility {
    if (session == null) {
        return UploadEligibility.Blocked(UploadBlockReason.NO_SESSION)
    }
    if (row.ownerAccount != session.accountId) {
        return UploadEligibility.Blocked(UploadBlockReason.WRONG_ACCOUNT)
    }
    if (!row.userApprovedUpload) {
        return UploadEligibility.Blocked(UploadBlockReason.NO_USER_APPROVAL)
    }
    if (!session.uploadCredentialUsable) {
        return UploadEligibility.Blocked(UploadBlockReason.INVALID_CREDENTIAL)
    }
    if (!networkUsable) {
        return UploadEligibility.Blocked(UploadBlockReason.NETWORK_UNAVAILABLE)
    }
    return UploadEligibility.Eligible
}
```

Đây là **domain decision** chứ không thay WorkManager, runtime permission checks hay backend authorization. `networkUsable=true` chỉ là tín hiệu eligibility ở tầng app, **không bảo đảm API server reachable**; tiếp tục xử lý retryable network failures. `operationId` phải ổn định và liên kết idempotency backend. Nếu session generation đổi trong một `suspend` phía sau, cần **kiểm lại trước side effect**; evaluator này chỉ là một snapshot.

### 11.3. Unit tests cho các điều kiện bị chặn

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class UpgradeUploadPolicyTest {
    private val row = PendingUpload(
        operationId = "op-synthetic-42",
        ownerAccount = "A",
        userApprovedUpload = true
    )

    @Test
    fun doesNotSendAccountARecordWithAccountBCredential() {
        val session = ActiveSession(
            accountId = "B",
            generation = 12,
            uploadCredentialUsable = true
        )
        assertEquals(
            UploadEligibility.Blocked(
                UploadBlockReason.WRONG_ACCOUNT
            ),
            decideUploadEligibility(row, session, true)
        )
    }

    @Test
    fun keepsPendingWhenNetworkUnavailable() {
        val session = ActiveSession("A", 11, true)
        assertEquals(
            UploadEligibility.Blocked(
                UploadBlockReason.NETWORK_UNAVAILABLE
            ),
            decideUploadEligibility(row, session, false)
        )
    }
}
```

Hai tests này không đụng OS, nên chạy nhanh trên JVM. **Chúng không chứng minh backend có idempotency, WorkManager tự khôi phục hay user consent hợp pháp**; cần thêm integration và device upgrade tests.

### 11.4. Swift: cùng policy nhưng OS scheduling riêng

```swift
import Foundation

struct PendingUploadRecord: Sendable {
    let operationID: String
    let ownerAccount: String
    let approvedForUpload: Bool
}

struct CurrentAuthSession: Sendable {
    let accountID: String
    let generation: Int
    let credentialUsable: Bool
}

enum UploadGate: Equatable {
    case eligible
    case noSession
    case wrongAccount
    case consentMissing
    case credentialInvalid
    case networkUnavailable
}

func evaluateUpload(
    record: PendingUploadRecord,
    session: CurrentAuthSession?,
    networkUsable: Bool
) -> UploadGate {
    guard let session else { return .noSession }
    guard record.ownerAccount == session.accountID
    else { return .wrongAccount }
    guard record.approvedForUpload else { return .consentMissing }
    guard session.credentialUsable else { return .credentialInvalid }
    guard networkUsable else { return .networkUnavailable }
    return .eligible
}
```

Kotlin và Swift dùng **cùng domain invariants**, nhưng **WorkManager/JobScheduler và BGTaskScheduler/URLSession** không có semantics hoàn toàn tương đương. Trong dự án đa nền tảng, có thể dùng shared domain policy khi hợp lý nhưng **permission APIs, lifecycle, entitlements và background scheduling vẫn cần implementation/test native riêng**.

### 11.5. Chống thời điểm kiểm tra khác thời điểm dùng (TOCTOU)

Giả sử policy cho phép upload ở T0, sau đó await network và account logout ở T1. Không được dùng token B hay đánh dấu bản ghi của A SYNCED chỉ vì kết quả T0 là eligible.

```text
T0: eligible(A, generation=11)
T1: async work suspends
T2: user A logout, B login (generation=12)
T3: async work resumes

Before sending or applying ACK:
    re-read current account/session generation;
    use credential scoped to A if authorized and still valid;
    never substitute B's credential;
    revalidate row ownership and cancellation.
```

Trên backend, kiểm token thực và resource owner; client `ownerAccount` do app lưu không phải chứng cứ xác thực độc lập. Dùng transaction/version checks khi cập nhật local DB để callback cũ không ghi đè state mới.

### 11.6. Quyền OS nên là input cho feature, không là toàn bộ workflow

Ví dụ chính sách UI:

```text
Camera denied:
    disable "Chụp ảnh mới"; allow manual entry if policy permits.

Location approximate:
    show location as approximate; allow manual check-in evidence.

Photos limited:
    offer picker/reselection rather than demanding full access.

Notification denied:
    show pending sync in-app; never mark sync failure solely due to no alert.

Background delayed:
    preserve outbox and offer foreground resume; no false SYNCED.
```

Một đợt update tốt **giảm quyền không cần thiết** mà vẫn giữ tác vụ nghiệp vụ có thể hoàn thành bằng đường an toàn.

## 12. Ma trận 100 tình huống xác minh mỗi đợt nâng cấp

Các mã `UPG-001` đến `UPG-100` là **mục tiêu kiểm thử/kiểm toán**. Chúng không có nghĩa phải viết 100 E2E tests trong mọi pull request. Mỗi mục được chọn cần có **old/new app, old/new OS hoặc target SDK, permission history, background/data state, account context, expected oracle, evidence và owner**. Một số chỉ hợp lý dưới dạng **static manifest audit, privacy review, backend integration hoặc real-device soak test**.

### 12.1. Delta, cấu hình và đường cài đặt

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-001 | Cài mới v5.2 trên sandbox trống | Fresh install pass, không suy in-place pass |
| UPG-002 | Upgrade v5.1 → v5.2 giữ app data | DB/outbox/grants đúng |
| UPG-003 | OS update trước app update | Permission/scheduler outcomes được kiểm riêng |
| UPG-004 | App update trước OS update | Kết quả paths không trộn |
| UPG-005 | Target SDK đổi, app code hầu như giữ | Compatibility audit đầy đủ |
| UPG-006 | Xcode/SDK iOS đổi, app build cấu hình cũ | API/entitlement/Info.plist review |
| UPG-007 | Library thêm Android permission | Merged manifest diff phát hiện |
| UPG-008 | iOS extension thêm entitlement | Signed product config được audit |
| UPG-009 | App signing/bundle ID khác | Kiểm khả năng in-place upgrade |
| UPG-010 | Rollback binary có schema mới | Không mặc định downgrade an toàn |

### 12.2. Android runtime permissions

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-011 | Camera đã denied trước update | Không tự mở camera, có fallback |
| UPG-012 | Camera bị revoke trong Settings khi app background | Refresh on resume, release resources |
| UPG-013 | Camera permission one-time/temporary theo OS | Không dựa vào cached granted flag |
| UPG-014 | Location coarse-only | Không claim precise, business fallback |
| UPG-015 | Location service disabled | Phân biệt service off và denied |
| UPG-016 | Background location mới được thêm | Purpose/permission/Play review |
| UPG-017 | Android 13 fresh install notification request | Correct request timing |
| UPG-018 | OS upgrade với prior notification enabled | Read actual grant/pre-grant outcome |
| UPG-019 | Prior notification disabled | Không bật lại trái lựa chọn user |
| UPG-020 | Notification permission revoked | In-app status độc lập |

### 12.3. Android media, FGS và scheduling

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-021 | Partial/selected photos access | Only selected media accessed |
| UPG-022 | Chuyển toàn thư viện sang Android Photo Picker | Không xin broad permission vô cớ |
| UPG-023 | URI grant picker hết hiệu lực | Safe reselect/copy policy |
| UPG-024 | FGS bắt đầu từ background không đủ điều kiện | Không crash/lặp spawn vô hạn |
| UPG-025 | FGS type không khớp use case | Manifest/runtime policy gate |
| UPG-026 | While-in-use permission không active | Không dùng protected API trái policy |
| UPG-027 | WorkManager constraint network unmet | Pending durable; no false ACK |
| UPG-028 | Worker class bị rename qua app update | Old pending work vẫn được xử lý/migrate |
| UPG-029 | Job bị stop rồi retry | Stable operation ID, no duplicates |
| UPG-030 | Force-stop/reboot/battery saver | State preserved, realistic scheduling |

### 12.4. iOS permission/notification/Photos

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-031 | Photos limited permission | Không đòi full access khi không cần |
| UPG-032 | Picker returns NSItemProvider | Validate/copy while access available |
| UPG-033 | Location when-in-use | Không tự bật Always |
| UPG-034 | Reduced location accuracy | Không hiển thị fake precise |
| UPG-035 | Core Location services disabled | Fallback theo lý do |
| UPG-036 | Notification denied before update | Không spam re-request, pending visible |
| UPG-037 | Notification provisional/ephemeral theo feature | Xử lý đúng trạng thái API |
| UPG-038 | ATT consent denied | Không lách user choice qua SDK |
| UPG-039 | Usage description/entitlement mismatch | Block/correct before release |
| UPG-040 | SwiftUI scene active sau Settings revoke | Re-read grants and stop sensors |

### 12.5. iOS background/extension lifecycle

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-041 | BGProcessing earliestBeginDate | Không kiểm exact execution minute |
| UPG-042 | BGTask expiration handler | Cancel safely, persist state |
| UPG-043 | BGTask old identifier sau app update | Compatibility/reschedule plan |
| UPG-044 | Background URLSession file upload | Account/file/transfer reconciliation |
| UPG-045 | App bị OS terminate giữa transfer | No false SYNCED; recovery |
| UPG-046 | User force-quits app | Honest pending state/foreground path |
| UPG-047 | Silent push không tới | Không mất durable business work |
| UPG-048 | App Group ID đổi qua upgrade | Staged files migration/entitlement verified |
| UPG-049 | Share Extension bị kill giữa staging | Cleanup/retry, no partial commit |
| UPG-050 | iOS background location feature mới | Permissions, purpose, OS/store review |

### 12.6. SDK và privacy/data disclosures

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-051 | Analytics SDK mới gửi precise GPS | Block unapproved collection |
| UPG-052 | SDK thêm network destination | Vendor/data-use review |
| UPG-053 | SDK đổi default data retention | Review policy, configure |
| UPG-054 | SDK thêm Android permission/component | Merged manifest detected |
| UPG-055 | SDK thêm iOS PrivacyInfo.xcprivacy | Inspect actual packaged manifest |
| UPG-056 | Apple required reason API usage change | Check current rules/disclosure |
| UPG-057 | Google Play Data safety chưa cập nhật | Publication blocked until correct |
| UPG-058 | Apple App Privacy details không khớp payload | Publication blocked |
| UPG-059 | Crash log chứa token/filename/ảnh | Security incident, redaction |
| UPG-060 | Analytics opt-out trước update | Không reset opt-out qua migration |

### 12.7. Offline storage, migration và tài khoản

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-061 | 12 pending receipts trước update | Giữ đủ records/IDs qua migration |
| UPG-062 | Server commit nhưng ACK mất | Retry same ID, no duplicate |
| UPG-063 | DB schema thêm accuracy field | Old records default unknown |
| UPG-064 | Camera revoke sau lưu ảnh cục bộ | Không xóa phiếu ngoài policy |
| UPG-065 | Logout A, login B khi worker A chạy | B token không gửi A data |
| UPG-066 | App update trong lúc DB transaction | Crash/recovery/atomicity verified |
| UPG-067 | File staging thiếu sau upgrade | Safe error/reselect, no fake upload |
| UPG-068 | User yêu cầu xóa document | Retention/deletion policies applied |
| UPG-069 | DB migration không hỗ trợ downgrade | Hotfix/compatibility plan |
| UPG-070 | Thiết bị offline nhiều ngày | Pending age truthful, no data loss |

### 12.8. Test harness và bằng chứng

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-071 | Upgrade test vô tình uninstall app | Invalid test; data/grants reset |
| UPG-072 | Emulator-only background assurance | Physical device validation required |
| UPG-073 | Worker test dùng real-time sleep | Fake clock/deterministic trigger |
| UPG-074 | OS/device/targetSDK không ghi | Reject irreproducible evidence |
| UPG-075 | App version metric chỉ ghi marketing version | Include build number/cohort |
| UPG-076 | Test permission chỉ happy path | Denied/revoked/limited matrix |
| UPG-077 | Test gửi dữ liệu người dùng thật lên vendor | Privacy violation |
| UPG-078 | Test account switching dùng global token | Fail session/ownership guard |
| UPG-079 | CI green nhưng migration test bị skip | Required suite gate fails |
| UPG-080 | Test result không có assert state PENDING/SYNCED | Missing business oracle |

### 12.9. Phân tích rollout và stop conditions

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-081 | 1% canary chưa gồm thiết bị thấp cấp | Không kết luận mọi cohort an toàn |
| UPG-082 | Pending-age p95 tăng trên một OS cohort | Investigate OS/permission constraints |
| UPG-083 | Denial rate tính với tổng users | Sửa mẫu số request prompts |
| UPG-084 | Ảnh xuất hiện trong log third-party | Stop leakage path |
| UPG-085 | API response lỗi do backend outage | Phân biệt app regression |
| UPG-086 | Crash rate tăng khi target SDK mới | Correlate build/OS/feature |
| UPG-087 | Background retry tăng nhưng không duplicate | Check backoff/network cost |
| UPG-088 | Canary sạch nhưng rollout 25% gặp lỗi | Pause/segment investigation |
| UPG-089 | Rollout paused nhưng app lỗi đã cài | Hotfix/feature-flag mitigation |
| UPG-090 | Privacy owner chưa phê duyệt field mới | Do not expand |

### 12.10. Vận hành, incident và release governance

| ID | Tình huống | Oracle |
|---|---|---|
| UPG-091 | Release notes ghi “permission changed” không có lý do | Update user-facing explanation |
| UPG-092 | Signing identity khác làm không upgrade app | Identity continuity gate |
| UPG-093 | SDK data-use contract chưa ký/duyệt | Block risky dependency rollout |
| UPG-094 | Background migration rollback bằng xóa DB | Reject destructive fix |
| UPG-095 | Notification denial bị báo “đồng bộ lỗi” | UX/telemetry contract correction |
| UPG-096 | Consent/retention state bị reset khi update | Preserve/revalidate preferences |
| UPG-097 | Kill-switch tắt upload nhưng xóa pending | Preserve and reconcile |
| UPG-098 | Incident evidence chứa PII chưa redacted | Restrict/sanitize and follow response plan |
| UPG-099 | Bản hotfix chưa test old→hotfix path | Upgrade gate needed |
| UPG-100 | Đợt nâng cấp được đóng | Delta, tests, privacy approval, monitoring, owner documented |

### 12.11. Cách triển khai ma trận theo bước

Một nhóm có thể ánh xạ:

- **Pull request:** manifest/entitlement/SDK diffs, pure permission policy tests, input/consent gates.
- **Merge/integration:** in-place app upgrade fixture, DB/outbox/idempotency, worker class/identifier compatibility.
- **Nightly/device lab:** Android OS/target changes, battery restrictions, iOS background/Photos/notification behaviors và extension staging.
- **Pre-release:** signed upgrade artifact, privacy disclosures, third-party traffic audits, cross-account security, canary monitoring readiness.
- **Rollout:** cohort metrics, stop conditions, approval, hotfix/mitigation drills.

Đừng dùng **100 mã** như lời cam kết mọi tổ hợp hệ điều hành đã được kiểm. Ghi coverage thật và các giả định chưa được xác minh; bài được viết ở **STEP 4 Knowledge**, không tự chạy tests hay audit một app thực tế.

## 13. Thực hành: sáu nhánh nâng cấp độc lập

### 13.1. Quy ước chung

Sáu nhánh **A–F là các kịch bản độc lập**, không ghép thiết bị, bản ghi, tỷ lệ, khoảng thời gian hoặc quyết định giữa chúng. Dữ liệu giả lập chỉ để luyện tư duy; không đại diện kết quả thử nghiệm thật và **không phải ngưỡng do Android, Apple hay một cơ quan pháp luật ấn định**.

Quy ước toán khi dùng:

```text
Rate (%) = Numerator / Named denominator × 100
Absolute percentage-point change = new% - old%
Relative multiplier = new rate / old rate
Absolute improvement = baseline - candidate
MiB = bytes / 1,048,576

Nearest-rank percentile:
  Sort n values ascending.
  rank(pX) = ceil(n × X / 100), 1-based.
```

Khi không có dữ liệu về mẫu số hoặc OS policy, trả lời **“không đủ dữ liệu để kết luận”** thay vì tự bịa.

### 13.2. Nhánh A — Ma trận nâng cấp có bao nhiêu paths?

Một nhóm quy định phải xem xét:

- **3 đường**: app-only, OS-first, app-first.
- **4 trạng thái quyền**: granted, denied, limited/approximate, revoked-after-update.
- **3 trạng thái mạng**: online, offline, network restricted.

Để đánh giá ban đầu, nhóm chọn **8 trường hợp high-risk duy nhất** và thêm **10 tổ hợp khác không trùng** theo coverage sampling. Tất cả đều được chạy trên môi trường test; 16 case pass và 2 case fail. Hai cases fail gồm:

1. Android target SDK mới: app background nhưng vẫn khởi tạo camera-related service khi permission không còn active.
2. iOS app-first: file Share Extension staging của tài khoản A bị host gán sang account B sau khi login switch.

Câu hỏi:

1. Full Cartesian matrix có bao nhiêu tổ hợp theo ba trục được cho?
2. Nhóm đã chọn bao nhiêu tổ hợp **duy nhất**?
3. Coverage theo số tổ hợp của full matrix là bao nhiêu % (không suy chất lượng)?
4. Tỷ lệ pass trên **các case đã chạy** là bao nhiêu %?
5. Có được phát hành với lý do pass 16/18 không?
6. Cần sửa và thêm deterministic tests gì cho hai lỗi?
7. Vì sao kết luận “các tình huống còn lại chắc đều pass” là sai?

### 13.3. Nhánh B — Android notification permission sau OS upgrade

Trong **một cohort test synthetic** có đúng **300 thiết bị đã cài app trước OS upgrade**:

- **240 thiết bị** từng cho phép thông báo trước khi nâng OS.
- **60 thiết bị** từng tắt thông báo trước khi nâng OS.
- Sau upgrade, trong 240 thiết bị nhóm trước cho phép, **215 hiện có notification permission cho phép**, 25 không cho phép theo snapshot thực tế.
- Trong 60 thiết bị nhóm trước tắt, **0 được phép**, cả 60 vẫn ở trạng thái không cho phép.

Trong **một tập fresh-install độc lập 200 thiết bị**:

- Exactly **160 permission prompts** thực sự được hiển thị trong thử nghiệm.
- Trong 160 prompt: **104 accepted**, **56 denied**.
- 40 thiết bị còn lại không thấy prompt trong cửa sổ quan sát của đề.

Câu hỏi:

1. Tỷ lệ thiết bị có quyền sau OS upgrade **trong nhóm trước đã bật**?
2. Tỷ lệ có quyền sau upgrade trên **toàn bộ 300 thiết bị**?
3. Nhóm trước từng tắt có bao nhiêu granted, vì sao không tự bật?
4. Tỷ lệ acceptance của fresh-install theo **số prompt đã thực sự hiển thị**?
5. Tỷ lệ acceptance nếu dùng cả 200 fresh-install làm mẫu số là bao nhiêu và vì sao khác ý nghĩa?
6. Có đủ dữ liệu kết luận 25 thiết bị không được phép là **bug Android pre-grant** không?
7. Đối với 85 thiết bị không được phép sau upgrade, UX đồng bộ cần làm gì?

### 13.4. Nhánh C — Outbox và ACK bị mất qua app update

Trước khi cài v5.2, local DB có đúng **40 phiếu** của account A:

- **12 phiếu SYNCED** đã được server ACK và local DB đánh dấu.
- **28 phiếu PENDING**.
- Trong 28 PENDING: **5 phiếu thực tế đã được backend commit nhưng ACK về client bị mất**; 23 phiếu chưa được server commit.

Mỗi phiếu có **stable operation ID**, backend được thiết kế idempotent theo operation ID/account. Khi v5.2 có mạng trở lại, nó retry đúng **28 PENDING** bằng các ID cũ; giả định backend phản hồi thành công cho cả 28 và local DB cập nhật đúng, không có lỗi mới.

Một implementation sai để so sánh tạo **operation ID mới đúng cho 5 phiếu mất ACK** và gửi lại, khiến backend coi chúng là 5 phiếu mới; 23 phiếu còn lại giữ ID cũ. Giả định backend xử lý theo ID và không có duplicate detection khác.

Câu hỏi:

1. Local v5.1 có bao nhiêu SYNCED/PENDING?
2. Khi v5.2 retry đúng, có bao nhiêu **new commits** tại backend, bao nhiêu requests nhận “already processed”?
3. Khi mọi ACK được xử lý, local có bao nhiêu SYNCED/PENDING?
4. Backend có bao nhiêu **unique logical records** nếu retry đúng?
5. Trong implementation sai, backend cuối cùng có bao nhiêu records; phát sinh bao nhiêu duplicate?
6. Nếu account A logout, B login giữa retry, vì sao không được dùng B token?
7. Những test nào bắt buộc trước khi nâng schema/WorkManager phiên bản?

### 13.5. Nhánh D — iOS background task được chạy muộn

Một cohort thử nghiệm có đúng **24 phiếu PENDING**, cùng `ObservedAt = 08:00`. Mọi phiếu được backend ACK thành công, tại các mốc sau; không có retry trùng hoặc outliers khác ngoài bảng:

| Nhóm | Số phiếu | Thời điểm ACK | Tuổi pending khi ACK |
|---|---:|---|---:|
| D1 | 6 | 08:20 | 20 phút |
| D2 | 10 | 09:20 | 80 phút |
| D3 | 8 | 10:20 | 140 phút |

BGProcessing request của app đặt `earliestBeginDate` **sau 15 phút** kể từ khi tạo outbox. Mục tiêu **nghiệp vụ giả định** của nhóm là **p95 pending-age ≤ 120 phút** trên cohort eligible network; trong đề, tất cả có mạng khi OS cho phép tác vụ.

Câu hỏi:

1. Tất cả phiếu có được ACK không? Có bao nhiêu?
2. Mean pending age tính theo phút?
3. p50, p90, p95 theo nearest-rank?
4. Theo target nghiệp vụ p95 ≤120 phút, PASS hay FAIL?
5. Có được kết luận OS vi phạm hợp đồng “phải chạy ở T+15 phút” không?
6. Nếu 8 phiếu D3 không có ACK trước khi app bị OS terminate, UI/cơ sở dữ liệu nên giữ trạng thái gì?
7. Khi app mở foreground lần tiếp theo, hành động recovery nào hợp lệ?

### 13.6. Nhánh E — SDK update và privacy impact

Bản v5.1 có đúng **8 trường dữ liệu** được nhóm privacy duyệt để xử lý trong SDK diagnostics. SDK v3 đề xuất **3 trường mới**, không trùng nhau và không có trường cũ bị xóa:

| Trường mới | Mục đích đề xuất | Kết quả privacy review |
|---|---|---|
| E1: safe crash correlation category | Phân nhóm lỗi không chứa PII | **APPROVED** |
| E2: raw precise GPS | Phân tích lỗi camera, chưa chứng minh cần GPS | **REJECTED** |
| E3: employee email | Nối sự kiện với cá nhân, không nằm trong mục đích đã duyệt | **REJECTED** |

Giả định số trường là các field distinct; **không dùng số field làm đại diện lượng dữ liệu thực**. Để an toàn, candidate v5.2 chỉ được bật thu thập những trường **được duyệt**, tất cả endpoints, data-use disclosure, retention và SDK manifests phải được kiểm riêng.

Câu hỏi:

1. SDK đề xuất tổng cộng bao nhiêu fields sau update?
2. Bao nhiêu fields cuối cùng được phép giữ theo kết quả review?
3. Số fields mới được duyệt và bị từ chối?
4. Tỷ lệ **new fields rejected** trên ba đề xuất mới?
5. Có nên diễn giải tỷ lệ đó là “tiết kiệm 66,67% dữ liệu người dùng” không?
6. Nếu SDK vẫn gửi E2 dù cấu hình app đã tắt, có được rollout không?
7. Cần cập nhật/kiểm những hồ sơ, code path và bằng chứng nào?

### 13.7. Nhánh F — Canary rollout và ngưỡng dừng

Nhóm có **80.000 thiết bị đủ điều kiện rollout** v5.2. Canary đầu tiên là **1%** của eligible base, tức một cohort mới cài v5.2. Để so sánh, nhóm chọn cohort v5.1 gần tương đương về OS/device/workload.

| Cohort | Số sessions quan sát | Số sessions gặp sync failure |
|---|---:|---:|
| Baseline v5.1 | 4.000 | 20 |
| Canary v5.2 | 800 | 16 |

Chính sách nhóm ví dụ: **pause rollout nếu sync-failure session rate của canary > 1%**, hoặc nếu có **bất kỳ confirmed unauthorized PII/GPS upload**. Một kiểm tra payload synthetic phát hiện đúng **1 event chứa raw GPS** được SDK mới gửi ngoài policy; giả định sự kiện đã xác minh.

Câu hỏi:

1. Canary 1% của 80.000 là bao nhiêu thiết bị?
2. Tỷ lệ sync-failure baseline và canary là bao nhiêu %?
3. Canary cao hơn baseline bao nhiêu **percentage points**, gấp bao nhiêu lần tương đối?
4. Theo hai stop conditions, có nên mở rộng sang 5% không?
5. Nếu mở rộng 5% toàn eligible base, đó là bao nhiêu thiết bị? Có được làm ngay trong dữ kiện không?
6. Tại sao không so raw 16 lỗi với raw 20 rồi kết luận v5.2 tốt hơn?
7. “Pause rollout” có đủ bảo vệ những thiết bị đã cài v5.2 không? Cần các biện pháp gì?

### 13.8. Sản phẩm học viên cần nộp

1. **Upgrade delta register**: OS, app, target SDK/Xcode, permissions, jobs và third-party SDK data flow.
2. Một Android **permission-state snapshot** + UX fallback cho denied/approximate/settings revoke.
3. Một iOS **BGTask/permission review** theo entitlement/usage descriptions và user choice.
4. Một **in-place upgrade test plan** có DB/outbox/account A→B/failure injection.
5. Một **privacy inventory** gồm fields, destinations, purpose, retention, disclosure và owner.
6. Một **rollout decision note** có metrics numerator/denominator, hard blockers và mitigation.
7. Đáp án độc lập A–F, có **phép tính, đơn vị và phạm vi kết luận**.
8. Ít nhất **4 pure unit tests, 4 integration tests, 6 device upgrade-path checks và 3 privacy/release gates** từ `UPG-001`..`UPG-100`.

## 14. Đáp án và cách tự đối chiếu sáu nhánh

### 14.1. Nhánh A — 36 tổ hợp, chạy 18, pass 16 nhưng không đạt gate

```text
Full combinations:
  3 upgrade paths × 4 permission states × 3 network states
  = 36 combinations.

Selected:
  8 high-risk unique + 10 nonoverlapping sampled
  = 18 unique combinations.

Sample coverage by combination count:
  18 / 36 × 100 = 50%.

Executed:
  16 pass + 2 fail = 18.
Pass rate on executed:
  16 / 18 × 100 ≈ 88.89%.
```

**Không phát hành**, dù 88,89% tests pass: hai failures là **hard blockers**. Việc bắt đầu camera-related service khi background permission không còn active có thể vi phạm OS/permission constraints; phải xác minh Android OS/target FGS conditions và sửa scheduling/foreground gating. Trường hợp Share Extension staging A được nhập vào account B là **cross-account data leak**: chặn commit, gắn identity vào import transaction, kiểm lại session generation và backend authorization.

Để tái hiện:

1. Android: setup OS/target/permission trạng thái đã chọn, app background → invoke feature; assert không khởi tạo trái điều kiện, không crash, pending record còn an toàn.
2. iOS: stage synthetic file khi A có session → A logout, B login → host import; **gated callback** ép thứ tự; assert không ghi vào DB B trừ khi có user action/authorization hợp lệ theo policy.

**50% Cartesian combinations không đồng nghĩa 50% rủi ro được kiểm**, và 16/18 pass không cho phép suy ra 18 untested combinations pass. Cần đánh giá high-risk coverage/OS boundaries theo ảnh hưởng thực, không giả định độc lập thống kê giữa các state.

### 14.2. Nhánh B — Notification snapshot và ý nghĩa mẫu số

```text
OS upgrade cohort:
  Previously enabled: 240.
  After upgrade, granted among those: 215.

Grant rate among previously enabled:
  215 / 240 × 100 ≈ 89.58%.

Previously disabled: 60, granted after = 0.
Total granted after OS upgrade: 215 + 0 = 215.
Grant rate on all upgraded devices:
  215 / 300 × 100 ≈ 71.67%.

No grant after upgrade:
  25 + 60 = 85 devices.

Fresh-install:
  Displayed prompts = 160
  Accepted = 104
  Denied = 56
  Not prompted = 40

Acceptance among displayed prompts:
  104 / 160 × 100 = 65%.

Accepted / all fresh-install devices:
  104 / 200 × 100 = 52%.
```

**65% là prompt acceptance**; **52% là tỷ lệ thiết bị trong tập fresh-install có ghi nhận accept trong cửa sổ quan sát**. Hai số có mẫu số khác, không phải lỗi tính toán. **Không đủ dữ liệu** để kết luận 25 thiết bị không granted trong nhóm trước enabled là bug pre-grant: cần kiểm eligibility conditions, notification channel history, OS/target SDK, user changes, enterprise policy và measurement method.

Với 85 thiết bị không được phép sau upgrade, ứng dụng **không bật permission trái lựa chọn**, không spam prompt, vẫn hiển thị **PENDING/sync/error trong app**, và kiểm backend/outbox độc lập với việc có thông báo hay không.

### 14.3. Nhánh C — 40 records, retry đúng tạo 23 new commits

```text
Local before update:
  SYNCED = 12
  PENDING = 28
  TOTAL = 40.

Backend before retry:
  Confirmed synced rows = 12
  Already committed but lost ACK = 5
  Existing unique records = 12 + 5 = 17.

Correct retry of 28 PENDING:
  5 requests -> already processed, do not commit new record.
  23 requests -> new commits.

Backend after correct retry:
  17 + 23 = 40 unique logical records.

Local after all authenticated ACK:
  SYNCED = 40
  PENDING = 0.
```

Với implementation sai tạo **ID mới chỉ cho 5 operations** mất ACK:

```text
Existing backend records = 17.
23 genuinely new commits = 23.
5 duplicate commits with regenerated IDs = 5.
Backend physical records = 17 + 23 + 5 = 45.
Extra duplicates = 45 - 40 = 5.
```

**Không dùng account B token gửi records của A**, kể cả sau app update vì worker vẫn có tên/hàng đợi cũ. Bảo đảm account-scoped outbox, stable operation ID, backend idempotency và state transitions atomic. Test bắt buộc: **ack-loss retry, worker pending across package upgrade, DB schema migration, process kill, logout/login race, network/offline retry, backend duplicate detection**.

### 14.4. Nhánh D — Mean 85 phút, p95 140 phút, fail target

```text
All ACK: 6 + 10 + 8 = 24 / 24 records.

Total pending-age minutes:
  6 × 20 + 10 × 80 + 8 × 140
  = 120 + 800 + 1120
  = 2040 minutes.

Mean pending age:
  2040 / 24 = 85 minutes.

Sorted observations:
  positions  1..6  = 20 minutes
  positions  7..16 = 80 minutes
  positions 17..24 = 140 minutes.

p50 rank = ceil(0.50 × 24) = 12 ->  80 minutes.
p90 rank = ceil(0.90 × 24) = 22 -> 140 minutes.
p95 rank = ceil(0.95 × 24) = 23 -> 140 minutes.
```

Target nhóm: `p95 ≤ 120 phút`. **FAIL** vì p95 là 140 phút. Đây là **SLO/ngưỡng nghiệp vụ giả định**, không là violation tất yếu của iOS scheduler. `earliestBeginDate=15 phút` không hứa task phải chạy ở T+15; cần phân tích **network, OS eligibility, app state, background task registration, rate limits và device constraints** để biết có lỗi app hay chỉ là tính chất scheduling.

Nếu D3 chưa có ACK trước khi OS kết thúc process, giữ 8 bản ghi **PENDING/IN_FLIGHT có thể recover** theo schema an toàn, không SYNCED giả; khi app mở foreground, revalidate account/session, reconcile server ACK nếu có, retry cùng IDs và cập nhật trạng thái đúng.

### 14.5. Nhánh E — 11 proposed, 9 approved, 2 rejected

```text
Previously approved fields = 8.
New proposed fields = 3.
Total proposed after update = 8 + 3 = 11.

New approved = 1 (E1).
New rejected = 2 (E2, E3).
Total allowed under stated review = 8 + 1 = 9.

Rejected new field fraction:
  2 / 3 × 100 ≈ 66.67%.
```

**Không được gọi 66,67% là “tiết kiệm 66,67% dữ liệu người dùng”.** Mỗi field có kích thước, tần suất, sensitivity và số records khác nhau; có những field (raw GPS/email) nhạy cảm hơn nhiều so với safe crash category. Đây chỉ là **tỷ lệ đề xuất field bị bác**.

Nếu SDK vẫn gửi **E2 raw GPS** dù app đã tắt setting, **không rollout**: ngăn collection path, kiểm library initialization/defaults, vendor endpoint, user consent/purpose, privacy disclosures, Android Data safety/Apple App Privacy, privacy manifests/required reason APIs và data retention. Cần **test traffic đã redacted với synthetic data**, chứng minh cấu hình thực sự ngăn upload trước khi xét mở rộng.

### 14.6. Nhánh F — Canary tăng lỗi gấp 4 và có privacy hard blocker

```text
Eligible devices = 80,000.
1% canary = 80,000 × 0.01 = 800 devices.

Baseline v5.1:
  20 failed sessions / 4000 observed sessions
  = 0.005 = 0.50%.

Canary v5.2:
  16 failed sessions / 800 observed sessions
  = 0.02 = 2.00%.

Absolute rate increase:
  2.00% - 0.50% = 1.50 percentage points.

Relative multiplier:
  2.00 / 0.50 = 4× baseline failure rate.

Hypothetical 5% rollout:
  80,000 × 0.05 = 4,000 devices.
```

Theo cả hai stop conditions, **PAUSE**, không mở sang 5%:

1. Canary sync failure **2% > 1%** target.
2. Có **1 confirmed unauthorized raw GPS event**, là hard blocker không cần chờ tỷ lệ lớn.

Raw failure counts **16 so với 20 không thể so trực tiếp** vì mẫu số canary **800 sessions** nhỏ hơn baseline **4.000 sessions**; tính tỷ lệ đúng và ưu tiên matched cohorts, rồi đánh giá uncertainty/sample size. Dù canary ít lỗi tuyệt đối hơn, **tỷ lệ lỗi gấp bốn**.

Pause chỉ ngăn tăng số bản cài theo kênh rollout, **không thu hồi được binary đã cài**. Cần tắt SDK collection path qua feature/config/server nếu an toàn, điều tra/revoke data theo privacy incident procedure, giữ outbox durable, chuẩn bị hotfix, theo dõi v5.2 đã cài và phản hồi người dùng khi cần. Không hứa rollback app store làm máy tự downgrade.

### 14.7. Câu hỏi đúng/sai nhanh

1. “Fresh install xanh đủ chứng minh upgrade giữ pending data.” — **Sai**.
2. “Permission được OS cấp trước update chắc chắn giữ mãi.” — **Sai**.
3. “Android notification denial làm WorkManager chắc chắn không chạy.” — **Sai**.
4. “Worker bị OS stop có thể retry, cần stable operation ID.” — **Đúng**.
5. “BGTaskScheduler earliestBeginDate là deadline bắt buộc.” — **Sai**.
6. “Permission camera bị thu hồi có nghĩa mọi file ảnh đã lưu phải mất.” — **Sai**; theo retention/consent/data policy.
7. “Usage description, privacy manifest và App Privacy details là cùng một cấu hình.” — **Sai**.
8. “SDK mới không thêm permission vẫn có thể làm thay data collection.” — **Đúng**.
9. “User A logout rồi B login, job của A có thể dùng token của B.” — **Sai**.
10. “Một p95 có thể tệ dù trung bình không lớn.” — **Đúng**.
11. “Một confirmed unauthorized token/GPS upload có thể là release blocker dù tỷ lệ nhỏ.” — **Đúng**.
12. “Pause rollout tự gỡ bản đã cài khỏi thiết bị.” — **Sai**.

## 15. Anti-patterns: các lỗi bảo trì và nâng cấp phổ biến

| Anti-pattern | Vì sao nguy hiểm | Hướng đúng |
|---|---|---|
| Test v5.2 chỉ bằng fresh install | Không thử migration/outbox/permission history | In-place upgrade paths |
| Uninstall app cũ trước khi “test upgrade” | Xóa app data/grants, không còn upgrade | Cài mới đè đúng identity |
| Gộp app/OS/target SDK thành “version mới” | Không xác định trigger thay đổi | Ghi riêng từng trục |
| Chỉ test flagship device | Bỏ OS/low-memory/battery cohorts | Representative device matrix |
| Giữ cờ `hasPermission=true` từ bản cũ | Permission có thể bị revoke/giới hạn | Read OS state at use |
| Xin mọi quyền ngay launch | User không hiểu mục đích, abandonment tăng | Contextual request + fallback |
| Khi user từ chối camera thì không cho nhập phiếu nào | Không tương xứng nhu cầu | Manual entry khi policy cho phép |
| Có FINE permission trong manifest thì báo GPS precise | OS/user có thể cấp approximate | Check accuracy + capability |
| Hệ thống tắt location services vẫn báo permission denied | UX và biện pháp khác nhau | Distinguish OS service vs app grant |
| Luôn yêu cầu background location “để sync” | Sync không nhất thiết cần location | Justify actual feature/avoid |
| Thêm FGS type cho mọi Service | Vi phạm policy/khó audit | Match FGS type and purpose |
| Dùng WorkManager như cách né FGS restriction | WorkManager vẫn theo OS policy | Correct eligible scheduling |
| WorkManager chưa chạy 30 giây => xóa pending work | Có thể do constraints/Doze | Preserve outbox, report pending |
| Force-stop, process kill và reboot được test như một | Semantics khác nhau | Separate event fixtures |
| Đổi Worker class mà không xem pending jobs cũ | Work không resolve sau update | Compatible factory/adapter plan |
| Xóa WorkManager DB khi nâng cấp | Có thể mất lịch pending | Business outbox source of truth |
| Retry tạo operation ID mới | Server tạo bản ghi trùng | Stable idempotency IDs |
| Worker dùng “global current token” | Cross-account upload | Account-scoped credentials |
| Worker đánh dấu SYNCED trước ACK | UI sai, mất recovery | Atomic server-verified state |
| Không phân biệt network unavailable và auth revoked | Retry vô hạn/401 storm | Failure classification |
| Notification denied => coi sync failed | Notification không là backend ack | In-app state/worker metrics |
| Android 13 pregrant được giả định cho mọi user | Eligibility/previous settings khác | Measure actual permission state |
| Android photo access partial bị coi là full library | Truy cập vượt quyền | Picker/reselection + grant handling |
| iOS Photos limited => bắt buộc xin full | Quá mức cần thiết | PHPicker/PhotosPicker |
| iOS When In Use => tự đổi Always sau update | User chưa đồng ý | Separate authorization flow |
| iOS `onChange(scenePhase)` vừa active là xin quyền hàng loạt | Spam user, UX xấu | Refresh snapshot, prompt on intent |
| `BGTaskScheduler.earliestBeginDate` được coi deadline | OS không hứa exact start | Eventual recovery/SLO phù hợp |
| Silent push được dùng làm kênh duy nhất để cứu dữ liệu | Delivery không bảo đảm | Durable outbox + foreground resume |
| BGTask báo success => báo phiếu SYNCED | Task vs business state khác | Backend ACK/reconciliation |
| Background URLSession dùng stream/data tùy ý như luôn durable | Transfer contract/version limitations | File-based background transfer when appropriate |
| Đổi BGTask identifier không migrates/cancel old | Pending tasks không khớp handler | Compatibility/reschedule plan |
| Share Extension được giả chạy như host app | Sandbox/lifecycle khác | App Group staging, host auth |
| Đổi App Group mà không migrates data | Staged import biến mất | Entitlement + path migration |
| Mở camera/location khi không còn permission | SecurityException/OS denial | Recheck, cancel, fallback |
| Fallback được viết như màn “Không thể dùng app” | Tính năng không phụ thuộc quyền bị khóa | Feature-specific graceful degradation |
| Dùng hard-coded delay để test scheduler | Flaky/không tái hiện | Fake clock, deterministic trigger |
| Chỉ xem manifest khi thêm SDK | SDK không cần quyền vẫn gửi data | Runtime traffic + privacy inventory |
| Tin vendor SDK changelog là audit đầy đủ | Defaults/network components có thể đổi | Inspect packaged code/traffic |
| Privacy manifest được coi thay App Privacy disclosure | Khác phạm vi | Check both and data flow |
| Cập nhật Data safety nhưng không cập nhật thực tế runtime | Disclosures sai | Gate on observed payload |
| Android merged manifest không được audit | Thư viện thêm permission/component | Release variant inspection |
| Log raw URL, GPS, image vào diagnostics | Rò data/tracking | Sanitize/minimize |
| Giữ dữ liệu vô hạn vì “có ích cho debug” | Retention/privacy risk | Purpose-bound retention |
| Dùng device/account ID lâu dài làm mọi trace ID | Re-identification/tracking risk | Scoped safe correlation |
| Xóa local outbox để tránh migration conflict | Mất nghiệp vụ offline | Versioned migration/reconciliation |
| Thêm default `precise=true` cho record cũ | Bịa dữ liệu chưa thu | Default unknown/source-specific |
| Không test account A logout, B login trong async | Data contamination | Generation fence tests |
| So crash rates không theo OS/cohort | Confounding/device mix bias | Matched segmented analysis |
| Chỉ đếm số lỗi tuyệt đối khi cohort sizes khác | Sai kết luận chất lượng | Rate with denominators |
| Tính permission acceptance trên tổng users | Mẫu số sai | Number actually prompted |
| Dùng mean pending age bỏ p95 tail | User bị chờ lâu không được thấy | Tail distribution |
| Chạy canary 1% rồi tự expand theo đồng hồ | Có thể chưa đủ evidence | Time/sample/metric gates |
| Một leak PII nhỏ bị bỏ qua do p95 đẹp | Hard privacy gate bị vi phạm | Stop/incident response |
| Pause rollout nghĩa máy đã cài được rollback | Khác lifecycle phân phối | Feature mitigation/hotfix |
| Downgrade binary sau DB migration mà không kiểm | Schema unreadable/data loss | Forward-compatible recovery |
| Dùng production data làm upgrade fixture | Privacy/side effects | Synthetic test tenant |
| Chỉ kiểm UI xanh mà không đối chiếu server state | Duplicate/lost ACK lọt | Backend idempotency checks |
| Tự coi all green CI là platform policy pass | Device/OS/policy chưa được xác minh | Native device/store validation |
| Ghi có test nhưng không lưu app/OS/SDK versions | Không tái hiện được | Provenance/evidence manifest |
| Tắt collection trong UI nhưng SDK vẫn chạy mặc định | Silent privacy leak | Network verification |
| Feature flag tắt sync và xóa pending rows | Mất dữ liệu | Pause processing, preserve work |
| Thêm quyền mới nhưng không có user explanation | Consent/UX/trust failure | Purpose-specific rationale |
| Thay notification policy nhưng không test in-app UX | User không biết tình trạng | Pending/errors visible |
| Không cân nhắc server compatibility khi rollout | App cũ không hoạt động | Backward-compatible API |
| “Không phát hiện leak” từ 3 test giả lập | Không đủ coverage | Risk-based monitoring/audit |
| Cho permissions mở rộng “phòng khi cần” | Least privilege/privacy risk | Request only when feature needs |

### 15.1. Phân biệt lỗi quyền, lỗi lịch nền và lỗi nghiệp vụ

Giả sử một nhân viên báo “phiếu chưa đến server sau 30 phút”:

1. **Quyền:** camera/location đã bị từ chối có liên quan trực tiếp đến upload file đã lưu không?
2. **Network:** device có kết nối nhưng server có thực reachable/authenticated không?
3. **Scheduler:** job đã eligible hay đang chờ constraints/quota/OS policy?
4. **Nghiệp vụ:** record đã atomic commit vào outbox? Worker còn đúng class/identifier sau update?
5. **Backend:** operation ID có đã commit nhưng ACK mất? Có duplicate/retry reconciliation?
6. **UI:** có hiển thị đúng PENDING và thời gian quan sát, hay báo “đã gửi” sớm?

Không tăng quyền/background modes nếu **root cause thật** là token hết hạn hoặc server outage. Không đổ hết cho OS nếu app làm mất dữ liệu trước khi schedule.

### 15.2. Những việc không được dùng để “làm release xanh”

Không:

- Bỏ test migration vì khó tạo thiết bị có dữ liệu cũ.
- Ẩn crash/ANR hoặc background failure khỏi telemetry.
- Tắt privacy manifest validation.
- Chuyển SDK sang upload “best effort” mà bỏ confirmation/consent.
- Dùng remote config để âm thầm bật location tracking sau phát hành.
- Đổi `PENDING` thành `SYNCED` chỉ để dashboard đẹp.
- Xóa data của account trước khi user có đường backup/reconcile hợp lệ.
- Tự động ký/phân phối bản chưa được review vì một cohort nhỏ không báo lỗi.

Một upgrade tốt cần bảo toàn **correctness, quyền riêng tư, quyền người dùng và khả năng phục hồi**; speed/engagement metrics không cho phép bỏ qua các bất biến này.

### 15.3. Khi nào nên giảm scope của một đợt nâng cấp?

Nếu đợt v5.2 định cùng lúc tăng target SDK, đổi worker framework, thay DB schema và update SDK diagnostics có field GPS mới, cân nhắc tách thành:

1. **v5.2a:** chuẩn bị compatibility adapters, schema hỗ trợ chuyển tiếp, tests.
2. **v5.2b:** tăng target SDK và permission flows khi device coverage đạt.
3. **v5.2c:** background work engine migration có idempotency/rollout gate.
4. **v5.2d:** cập nhật SDK diagnostics sau privacy/vendor approval.

Các nhãn là ví dụ; số lần phát hành thực phụ thuộc rủi ro và thời gian. Mục tiêu không phải chia mọi thay đổi thành một build riêng, mà là **giảm số biến nguy hiểm cùng thay đổi và tăng khả năng chẩn đoán**.

## 16. Runbook nâng cấp: từ triệu chứng đến biện pháp khắc phục

### 16.1. Runbook A — Android background sync giảm sau target SDK update

**Triệu chứng:** sau khi cập nhật v5.2, người dùng Android trên một nhóm OS có tuổi outbox pending tăng, trong khi bản v5.1 cùng thiết bị không gặp ở mức tương đương.

```text
Incident: UPG-BG-101 (fictional)
Build: Android v5.2 build 520
Changes: target SDK bump, worker and FGS configuration changed
Symptom: pending-age p95 increases for one OS/device cohort

Evidence:
  merged release manifest, targetSdk and installed OS
  WorkManager job states, unique names, worker class identifiers
  scheduler/FGS exceptions and constraints (sanitized)
  backend ACK vs retry/duplicate operation IDs
  account/session scope and network eligibility

Hypotheses:
  wrong foreground service type/permission
  background start restrictions or while-in-use grants
  worker factory cannot instantiate persisted old work
  network constraints/backoff/Doze change
  new app mistakenly treats pending as success

Immediate containment:
  pause rollout for affected cohort
  preserve all pending business records
  avoid broadening permissions as a blind fix
```

Quy trình:

1. **Xác minh metric:** cùng định nghĩa p95, cùng network-eligible devices, so app/OS/target cohorts.
2. **Chẩn đoán nền:** xem OS logs/errors/WorkManager states, đừng giả mọi delay do FGS.
3. **Kiểm manifest và policy:** type/permission/notification/whether while-in-use authorization is active.
4. **Kiểm phiên bản cũ:** pending work có tên class/unique work ID được app mới hiểu?
5. **Sửa tối thiểu:** compatibility adapter, worker reenqueue an toàn, feature foreground recovery hoặc đúng FGS use case.
6. **Test:** v5.1 tạo pending → update v5.2 → network trở lại; assert same operation IDs/no duplicates.
7. **Verify:** device cohort + backend + app-level pending age, không chỉ test “worker chạy”.

**Không xóa WorkManager DB/outbox để có dashboard sạch**; nếu không còn scheduled work, app có thể đánh mất cơ hội gửi phiếu.

### 16.2. Runbook B — iOS bản mới không nhận background events của file upload

**Triệu chứng:** v5.2 hiển thị file ảnh PENDING nhiều giờ sau app relaunch, mặc dù v5.1 từng upload tốt trên cùng loại kết nối.

```text
Candidate causes:
  BGTask identifier renamed without compatibility plan
  background URLSession identifier/configuration changed
  old temp file path invalid after staging migration
  session/URLSession delegate re-attachment missing
  background transfer completion unhandled on relaunch
  user force-quit / OS eligibility / network constraints
  account token revoked or backend rejects request

Do not assume:
  "BGTask was requested, therefore it must run at 15 minutes."
```

Điều tra:

- Thu **Xcode/iOS build, Background Modes, permitted task identifiers**, entitlement, App Group và file locations.
- Tạo fixture với **background upload đang pending**, update app mà không uninstall, test relaunch/resume.
- Đo riêng **OS task invocation, network transfer outcome, server ACK, local state transition**.
- Chỉ mark SYNCED khi có ACK/reconciliation; cho người dùng **manual foreground retry** nếu policy cho phép.
- Nếu cần thay identifier, lập kế hoạch **cancel/reschedule** tương thích, không xóa data.
- Test nhiều cảnh: app background bình thường, OS terminate, user force-quit, no network, Settings revoke.

Nếu background không chạy trong một khoảng quan sát, không tự kết luận Apple vi phạm cam kết. Có thể là OS policy; quyết định sản phẩm cần **UI trung thực, outbox bền vững và SLO phù hợp**.

### 16.3. Runbook C — SDK mới gửi GPS/PII ngoài mục đích được duyệt

**Triệu chứng:** test payload hoặc security telemetry xác minh analytics SDK version mới gửi precise GPS hoặc employee email khi app chỉ định thu crash category.

**Ưu tiên bảo mật:**

1. **Dừng mở rộng rollout**, không chờ đủ mẫu thống kê lớn.
2. Vô hiệu hóa **collection path** bằng config/kill-switch nếu thực sự ngăn network traffic; kiểm lại bằng synthetic test.
3. Kiểm các client versions đã cài; nếu cần, phát hành **hotfix** và ràng buộc server-side ingestion.
4. Hạn chế quyền truy cập logs/bằng chứng; không tải raw GPS/PII lên issue công khai.
5. Kiểm nhà cung cấp SDK, endpoint, retention và cách xóa/revoke dữ liệu theo hợp đồng/chính sách.
6. Đánh giá nghĩa vụ thông báo hoặc xử lý sự cố theo pháp luật/policy áp dụng cùng đội privacy/legal.
7. Cập nhật **data-use inventory, Android Data safety, Apple App Privacy, privacy manifests/SDK validation** theo dữ liệu thực.
8. Thêm test chặn raw GPS/email trong crash payload trước release kế tiếp.

**Không chỉ sửa UI permission prompt**: nếu SDK thu thập qua một nguồn dữ liệu khác mà không dùng permission đó, UI sửa đúng vẫn không ngăn leak. **Không xóa chứng cứ cần thiết** ngoài quy trình incident handling; dữ liệu nhạy cảm phải được bảo vệ, redacted và lưu đúng retention.

### 16.4. Runbook D — DB migration tạo phiếu duplicate hoặc mất account scope

**Triệu chứng:** sau v5.1 → v5.2, một số record chuyển từ PENDING sang SYNCED thiếu ACK, hoặc xuất hiện hai phiếu tương ứng một thao tác của người dùng.

```text
Investigate:
  old schema vs new migration mapping
  preserved operationId and accountId
  pending/acked state before and after upgrade
  exact backend idempotency key and authenticated subject
  worker retry history (without raw personal data)
  process termination/ack loss point

Hard invariants:
  no PENDING row lost silently
  no cross-account row migration
  no user-facing SYNCED without confirmation
  every logical receipt has stable operation ID
  retry cannot create unauthorized duplicate business transaction
```

Kế hoạch:

1. **Pause rollout**/tắt nguy cơ lặp phát sinh mới nếu có thể.
2. Chụp **synthetic reproduction** từ schema cũ với outbox state đầy đủ.
3. So IDs/row counts/foreign keys giữa old/new, xác nhận transaction atomic.
4. Truy cập backend **theo quyền hợp lệ**, reconcile operations đã ACK/mất ACK.
5. Sửa migration hoặc retry logic **forward**, tránh khuyến nghị downgrade khi schema không tương thích.
6. Test process kill đúng điểm giữa DB commit, network send, server commit, ACK và local update.
7. Monitor duplicate rate/pending age trên các bản đã cài; không chỉ dựa vào crash-free sessions.

### 16.5. Runbook E — Người dùng từ chối quyền sau update

**Triệu chứng:** sau khi bản mới xin quyền rộng hơn, nhiều người dùng từ chối và không thể hoàn tất công việc.

Phân loại:

- Quyền mới **thật sự cần cho thao tác cụ thể** hay chỉ do SDK thêm?
- App đang xin quyền **khi launch** hay đúng thời điểm user thao tác?
- Nếu denied/limited, có **system picker, nhập thủ công, lưu offline, bản đồ tham khảo** hoặc cách khác?
- Android và iOS có hiển thị **tương đương về tính năng** không dù permission API khác?
- Số prompt acceptance tính theo **prompts thật** chứ không tổng users?
- Rationale và privacy disclosure có giải thích dữ liệu thu, thời gian lưu, mục đích không?

Sửa bằng **giảm permission footprint và fallback** khi phù hợp. Không “tối ưu acceptance” bằng cách gây áp lực để user cấp quyền hoặc làm mờ nút từ chối.

### 16.6. Mẫu báo cáo sau điều tra

```text
Issue:
  Background upload pending-age p95 rose after app v5.2 rollout.

Scope:
  Android OS cohort X, target SDK Y, matched network-eligible devices.

Reproduction:
  v5.1 installs pending receipt offline; update in place to v5.2;
  re-enable network; observed old Worker class is no longer resolvable.

Evidence:
  sanitized worker-instantiation failure + local outbox counts.

Fix:
  compatibility adapter + deterministic recovery scheduler.

Safety checks:
  idempotency, account scope, retention, no broader permission.

Validation:
  successful upgrade-path test; production cohort p95 monitored
  with source commit / app build / OS recorded.

Release decision:
  approved only after migration, security and privacy gates pass.
```

Đây là **mẫu báo cáo**, không phải số liệu hoặc incident có thật. Kết luận phải nêu **bằng chứng trước/sau** và giới hạn những OS/cohorts đã thử.

## 17. Checklist 80 điểm trước mỗi đợt nâng cấp

Checklist dưới đây dùng cho **một candidate và một rollout stage cụ thể**, không phải giấy chứng nhận bảo mật/tuân thủ pháp luật. Đánh dấu **PASS / FAIL / N/A (có lý do)** và gắn link evidence/owner. Nếu ứng dụng không dùng camera hoặc không có Share Extension, không cần tự tạo tính năng đó để “đủ checklist”, nhưng vẫn phải kiểm không có SDK nào thêm capability ngoài ý định.

### 17.1. Baseline và quản lý thay đổi

1. [ ] Đã ghi **source commit, app version và build number** của bản cũ và bản mới.
2. [ ] Đã ghi **Android OS/target SDK** và **iOS/Xcode/SDK/deployment target** thực.
3. [ ] Đã phân biệt app-only, OS-only, app-first và OS-first upgrade paths có hỗ trợ.
4. [ ] Đã liệt kê permission/capability/entitlement trước và sau.
5. [ ] Đã review **Android merged release manifest**, không chỉ source manifest.
6. [ ] Đã review iOS app/extension Info.plist, entitlements và packaged manifests.
7. [ ] Đã diff dependencies/third-party SDK version và data-use contract.
8. [ ] Đã ghi local DB schema, pending worker types/identifiers và backend contract.
9. [ ] Có risk register với **severity, evidence, mitigation và owner**.
10. [ ] Không gộp nhiều thay đổi rủi ro cao mà thiếu cách cô lập/tắt từng phần.

### 17.2. Android permission và user experience

11. [ ] App không tin permission boolean lưu từ bản cũ.
12. [ ] Runtime permissions được kiểm tại điểm sử dụng và khi resume.
13. [ ] Camera denial/revoke không gây crash hoặc xóa phiếu ngoài policy.
14. [ ] Vị trí `coarse/approximate` có UX chính xác, không claim precise.
15. [ ] Location services off được phân biệt app permission denied.
16. [ ] Background location chỉ xin khi có use case/policy thực sự phù hợp.
17. [ ] Android 13 notification permission/previous settings được test theo install history.
18. [ ] Nếu thông báo bị tắt, in-app pending/error vẫn hoạt động.
19. [ ] Photo Picker/limited media access được dùng theo least-privilege design.
20. [ ] Không xin quyền mới hàng loạt khi app launch mà thiếu user intent/rationale.

### 17.3. Android background work và target SDK

21. [ ] WorkManager/JobScheduler constraints đúng với network/battery/business contract.
22. [ ] Không viết test đòi scheduler chạy đúng giây khi OS không hứa.
23. [ ] Foreground service types/permissions phù hợp OS/target rules.
24. [ ] While-in-use location/camera/microphone không bị sử dụng từ background trái quy tắc.
25. [ ] Worker class/unique work name/input schema tương thích pending work cũ.
26. [ ] Job bị stop/cancel có recovery path, không mất outbox.
27. [ ] Retry dùng stable business operation ID/backend idempotency.
28. [ ] Không gọi `SYNCED` nếu chưa có ACK/reconciliation.
29. [ ] Logout A không cho worker cũ gửi bằng credential B.
30. [ ] Đã kiểm process kill, force-stop, reboot, network restriction bằng fixtures khác nhau khi phù hợp.

### 17.4. iOS permissions, limited access và capabilities

31. [ ] Photo access limited/picker được xử lý, không đòi full library vô cớ.
32. [ ] Core Location `authorizedWhenInUse/Always/denied/restricted` được phân biệt.
33. [ ] Reduced accuracy/precise policy hiển thị trung thực.
34. [ ] Không nâng từ When In Use lên Always chỉ vì app update.
35. [ ] Camera/microphone/Photos/location usage descriptions đúng mục đích.
36. [ ] Notification authorization/settings được refresh, không suy từ cờ `askedOnce`.
37. [ ] ATT/tracking rules được đánh giá nếu SDK/app thật sự thực hiện tracking.
38. [ ] Scene active sau Settings change làm app đọc lại grants và dừng resources khi revoked.
39. [ ] App Group/Associated Domains/other entitlements đúng từng target và profile.
40. [ ] PrivacyInfo.xcprivacy và SDK manifests được review theo toolchain/store policy mới nhất.

### 17.5. iOS background và extension lifecycle

41. [ ] BGTask identifiers và registration khớp Info.plist/Background Modes.
42. [ ] `earliestBeginDate` không bị hiểu là deadline chắc chắn.
43. [ ] BGTask expiration/cancellation được xử lý và ghi business state an toàn.
44. [ ] Background URLSession dùng transfer API/nguồn file phù hợp, không phụ thuộc RAM transient.
45. [ ] Upload vẫn giữ operation ID và account scope qua app relaunch.
46. [ ] Kiểm xử lý URLSession completion/delegate events khi hệ thống gọi lại app.
47. [ ] Đổi BGTask/URLSession identifier có compatibility/reschedule plan.
48. [ ] Share Extension chỉ staging file đã validate, không tự dùng host token ngoài policy.
49. [ ] App Group staging file được cleanup/reconcile sau cancel/crash/update.
50. [ ] Có foreground resume khi OS không cho background opportunity.

### 17.6. Privacy, security và SDK provenance

51. [ ] Có field-level **data inventory** trước/sau upgrade.
52. [ ] Mỗi field có purpose, source, destination, retention, owner.
53. [ ] Đã kiểm actual third-party SDK data/network behavior trên synthetic fixtures.
54. [ ] Không có unapproved raw GPS, token, document body, email hoặc image metadata upload.
55. [ ] Android Google Play Data safety/permissions disclosures phù hợp thực tế nếu phân phối qua Play.
56. [ ] Apple App Privacy/Privacy Manifest/required reason APIs phù hợp chính sách áp dụng.
57. [ ] Consent/opt-out/limited access state không bị reset bởi migration.
58. [ ] Diagnostic logs/symbols/artifacts không rò PII hoặc secret.
59. [ ] Retention/deletion/backup policy áp dụng cho cả data cũ và mới.
60. [ ] Mọi thay đổi privacy quan trọng có owner/approval trước rollout.

### 17.7. Data correctness, upgrade testing và backend

61. [ ] Test **in-place upgrade** không uninstall bản cũ.
62. [ ] DB migration giữ đủ pending records, IDs, timestamps và account keys.
63. [ ] New fields của records cũ default `unknown` khi chưa có dữ liệu thực.
64. [ ] Có test ACK-loss retry không tạo duplicate backend records.
65. [ ] Có test logout/login A→B khi callback/background job đang chạy.
66. [ ] Có test network off/on, auth expired, server denied và retryable failure.
67. [ ] Đã kiểm upgrade với file/share staging pending nếu feature có.
68. [ ] Test harness ghi app/OS/target SDK, permission history, device và build ID.
69. [ ] Required integration/device tests không bị skip để CI xanh.
70. [ ] Có kế hoạch API/database compatibility, migration recovery và hotfix.

### 17.8. Rollout, telemetry và phản ứng sự cố

71. [ ] Rollout có canary stage và tiêu chí mở rộng tường minh.
72. [ ] Metric có tử số, mẫu số, thời gian quan sát và cohort definition.
73. [ ] Theo dõi pending-age tail, background failures, duplicates và in-app pending UX.
74. [ ] Permission requests được đo theo số prompt thực, không tổng users nếu sai bối cảnh.
75. [ ] Có hard blockers cho unauthorized data collection, cross-account leak và outbox loss.
76. [ ] Có remote mitigation/feature control an toàn mà không xóa pending data.
77. [ ] Pause rollout không bị nhầm với rollback apps đã cài.
78. [ ] Có kế hoạch xử lý app cũ/OS cũ và backend compatibility.
79. [ ] Incident evidence được redacted, access-controlled và lưu đúng policy.
80. [ ] Release owner lưu quyết định cuối với **test evidence, privacy approval, cohort metrics, mitigation và người chịu trách nhiệm**.

### 17.9. Khi checklist phát hiện FAIL

Không mặc định sửa thành N/A hoặc giảm threshold để đủ PASS. Với **mất dữ liệu, chuyển dữ liệu giữa tài khoản, upload GPS/PII ngoài mục đích được duyệt hoặc vi phạm quyền OS**, dừng rollout và khắc phục trước khi mở rộng. Với background delay, phân loại **OS scheduling bình thường, network condition, policy change hay bug** rồi quyết định severity dựa trên **SLO sản phẩm và mức ảnh hưởng thực**. Mỗi quyết định có owner và evidence, không ghi “đã kiểm” khi chưa chạy.

## 18. Tài liệu chính thức và cách xác minh theo phiên bản

Các nguồn sau là nơi đối chiếu **API, biểu mẫu và policies tại thời điểm triển khai**. Một số đường dẫn/chức năng có thể thay đổi theo phiên bản Android, AndroidX, iOS, Xcode và chính sách Play/App Store; bài này không thực hiện kiểm tra chính sách hay chạy app thực tế.

| Chủ đề | Tài liệu |
|---|---|
| Android runtime permissions | [Android Developers — Request app permissions](https://developer.android.com/training/permissions/requesting) |
| Android background location | [Android Developers — Request background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background) |
| Android notifications | [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) |
| Android Photo Picker | [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker) |
| Android selected photos | [Android Developers — Partial photo and video access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access) |
| Android foreground services | [Android Developers — Foreground services](https://developer.android.com/develop/background-work/services/fgs) |
| Android FGS types | [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types) |
| Android background-start restrictions | [Android Developers — Restrictions on starting foreground services](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start) |
| Android persistent work | [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) |
| Android background scheduling | [Android Developers — Background work](https://developer.android.com/develop/background-work) |
| Google Play Data safety | [Google Play Help — Provide information for Data safety](https://support.google.com/googleplay/android-developer/answer/10787469) |
| Apple Photos authorization | [Apple — PHPhotoLibrary](https://developer.apple.com/documentation/photos/phphotolibrary) |
| Apple Photo picker | [Apple — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker) |
| Apple location permission | [Apple — Core Location](https://developer.apple.com/documentation/corelocation) |
| Apple notifications | [Apple — UserNotifications](https://developer.apple.com/documentation/usernotifications) |
| App Tracking Transparency | [Apple — AppTrackingTransparency](https://developer.apple.com/documentation/apptrackingtransparency) |
| Apple BGTaskScheduler | [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) |
| Apple background transfers | [Apple — URLSessionConfiguration background](https://developer.apple.com/documentation/foundation/urlsessionconfiguration) |
| Apple app extensions | [Apple — App Extension Programming Guide](https://developer.apple.com/library/archive/documentation/General/Conceptual/ExtensibilityPG/) |
| Apple privacy manifests | [Apple — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy_manifest_files) |
| Apple App Privacy details | [Apple — Manage app privacy](https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy/) |
| Apple Xcode capabilities/signing | [Apple — Xcode documentation](https://developer.apple.com/documentation/xcode) |
| Mobile app security standards | [OWASP — MASVS](https://mas.owasp.org/MASVS/) |

### 18.1. Cách dùng tài liệu đúng

1. Ghi **installed OS version, target SDK hoặc Xcode build, dependency versions và store channel**.
2. Tra quyền/capability mới và **required declarations** theo chính những versions này.
3. Chạy trên **real device/runner** nơi behavior hoặc quyền thực quan trọng.
4. Lưu **merged manifest/Info.plist/entitlements, observed permission state, sanitized test traffic và CI artifacts**.
5. Không dựa vào blog cũ hoặc code sample duy nhất để kết luận quy tắc store mới.
6. Nếu policy/legal requirement chưa chắc, ghi **unverified** và chuyển owner review, không khẳng định app đã compliant.

**Cảnh báo phiên bản:** các chế độ cấp quyền thông báo/media, FGS restrictions, WorkManager APIs, BGTaskScheduler availability, Swift concurrency, Apple privacy manifest requirements và Android/Apple store disclosures có thể thay đổi. Luôn kiểm docs mới của phiên bản mục tiêu khi xây release thực.

## 19. Kết luận

Đánh giá **quyền truy cập, chạy nền và riêng tư theo từng đợt nâng cấp** là một hoạt động quản lý **hợp đồng giữa người dùng, hệ điều hành, ứng dụng, SDK và backend**. Bản app mới có thể có code đúng nhưng vẫn hỏng vì **quyền đã bị thu hồi**, **target SDK siết điều kiện foreground service**, **BGTaskScheduler không chạy ở thời điểm app mong**, **worker cũ không còn khởi tạo được**, **Share Extension/App Group thay cấu hình**, **DB migration mất outbox** hoặc **SDK tự thêm data collection chưa được duyệt**.

Quy trình bền vững gồm **baseline + diff + risk register → permission/background/privacy test matrix → in-place upgrade validation → signed release gates → staged rollout → theo dõi cohort và mitigation**. Mọi công việc offline cần stable operation ID, account-scoped state và server idempotency; mọi permission request phải phù hợp mục đích và có đường thay thế; mọi thay đổi data flow phải được xem xét cả **thực tế truyền dữ liệu lẫn hồ sơ privacy**. Một kết quả build xanh hoặc một tỷ lệ canary đẹp không bù được lỗi bảo mật và mất dữ liệu.

**Điểm cần nhớ:** **Đừng hỏi chỉ “bản mới có chạy không?”; hãy hỏi “trên thiết bị đã có dữ liệu, với quyền người dùng đang có, khi OS trì hoãn công việc và SDK thay đổi hành vi, ứng dụng còn xử lý đúng dữ liệu, đúng tài khoản, đúng mục đích và có đường phục hồi hay không?”.** Chỉ mở rộng mỗi đợt nâng cấp khi các câu hỏi đó đã có bằng chứng kiểm thử, kiểm toán riêng tư và người chịu trách nhiệm phê duyệt.













