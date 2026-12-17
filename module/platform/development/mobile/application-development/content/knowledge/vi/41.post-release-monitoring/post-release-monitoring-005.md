# Liên kết sự cố với release, thay đổi cấu hình và SDK

## Mục tiêu học tập

Trong chương **Giám sát sau phát hành** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, một ứng dụng Android/iOS không kết thúc vòng đời khi có mặt trên Google Play hoặc App Store. Đội phát triển vẫn phải quan sát chất lượng, truy nguyên các sự cố, xử lý dữ liệu ngoại tuyến, nhận biết tác động của SDK nền tảng, kiểm soát phát hành và bảo vệ quyền riêng tư. Một lỗi chỉ xuất hiện **sau** khi phát hành chưa chắc **do binary mới**; nó cũng có thể bắt nguồn từ remote configuration, backend API, thư viện SDK, hành vi của hệ điều hành, dữ liệu đã tồn tại hoặc điều kiện mạng của một nhóm thiết bị.

Chủ đề của bài: **Liên kết sự cố với release, thay đổi cấu hình và SDK**. Sau khi học, bạn có thể:

1. Phân biệt **tương quan theo thời gian**, **giả thuyết nguyên nhân** và **quan hệ nhân quả đã được củng cố bằng chứng**.
2. Xây dựng hồ sơ thay đổi có định danh ổn định cho **Android versionCode**, **iOS version/build**, bản backend, **remote config template/effective value**, feature flags, SDK dependency versions và OS/device cohorts.
3. Dựng dòng thời gian sự cố thống nhất với thời gian UTC, sự kiện triển khai, thời điểm client fetch/activate cấu hình, session start, crash/ANR/hang và telemetry arrival.
4. Phân nhóm người dùng theo **release + cấu hình thực sự áp dụng + SDK/OS/device + account/network/cohort** để so sánh có mẫu số đúng, tránh kết luận sai do tỷ lệ rollout khác nhau.
5. Sử dụng Android vitals, Firebase Crashlytics, log có cấu trúc, Apple Xcode Organizer/MetricKit và backend telemetry, biết giới hạn thu thập/chậm trễ/thiếu symbol files.
6. Truy nguyên sự cố đa thành phần từ app mobile tới backend với trace/correlation IDs an toàn và **không đưa token, vị trí, ảnh, dữ liệu người dùng vào logs**.
7. Đánh giá thay đổi SDK (Firebase, camera, Maps, auth, database, WorkManager/BackgroundTasks, push) và phân biệt lỗi SDK với lỗi cấu hình tích hợp.
8. Thiết kế **release/change ledger**, dashboards, guardrails, alert routing, incident roles, mitigation, rollout pause, config rollback và **roll-forward hotfix**.
9. Kiểm chứng bảo toàn dữ liệu khi app được nâng cấp, gồm local database/attachments/outbox, quá trình đăng nhập, phiên SDK và đồng bộ ngoại tuyến.
10. Viết postmortem có thể kiểm chứng, đề xuất hành động phòng ngừa với chủ sở hữu, bằng chứng và kết quả đo được.

**Phạm vi:** Bài là tài liệu tự chứa cho đúng chủ đề `menuLevel2`, không phải hướng dẫn tổng quát về mọi công cụ observability. Bao gồm Android/iOS native SDK, backend và các điểm tích hợp bên thứ ba; so sánh đa nền tảng khi cần. `SPECIAL_NOTE` rỗng, không có bộ bài tập do Prime cung cấp. Mọi tên ứng dụng, thời điểm, người dùng, release IDs, số lượng sự cố và bản SDK trong tình huống đều **giả định để học**; không được coi là số liệu production hoặc kết quả thử nghiệm thật.

## 1. Câu hỏi gốc: Điều gì đã thay đổi trước khi sự cố tăng?

### 1.1. Một cảnh báo có nhiều nguyên nhân khả dĩ

Giả sử lúc 10:15 UTC, dashboard thấy tỷ lệ crash Android tăng ở một nhóm thiết bị. Cùng sáng đó đội đã:

- Đẩy Android app 1.9.0 lên rollout 10%.
- Bật feature flag `photo_upload_v2` cho 20% sessions.
- Thay Firebase SDK cùng lúc nâng camera SDK.
- Backend deploy API v2 và tăng timeout từ 8s lên 15s.
- Một số người dùng nâng Android OS hoặc mất mạng trong ca làm việc.

Viết “release 1.9.0 gây crash” **chỉ vì bản mới được phát cùng ngày** là kết luận thiếu kiểm chứng. Cần biết **những session nào thực sự chạy binary mới, nhận config mới và đi qua chức năng nào**, trên OS/SDK/device/network nào.

### 1.2. Tương quan, thời gian và nhân quả

| Mức khẳng định | Ví dụ | Chứng cứ cần |
| --- | --- | --- |
| **Quan sát** | Crash-rate tăng sau 10:15 UTC | Metric có mẫu số/khung thời gian |
| **Tương quan** | Nhóm app 1900 có rate cao hơn 1800 | So cohorts và độ tin cậy |
| **Giả thuyết** | Camera SDK mới gây lỗi khi lưu ảnh offline | Stack/feature path/SDK diff |
| **Củng cố nguyên nhân** | Tái hiện trên 1900 + SDK mới; revert SDK bằng build test làm lỗi hết | Thí nghiệm/triage có đối chứng |
| **Chứng minh phạm vi** | Chỉ Android API 26–28 + flag on bị ảnh hưởng | Phân tầng + reproducible evidence |

Thậm chí khi rollback một flag làm tỷ lệ lỗi giảm, phải kiểm **mức tiếp xúc thực**, thời gian cache, yếu tố đồng thời và các thay đổi khác. Rollback là chứng cứ hữu ích nhưng không luôn đủ để quy mọi lỗi cho đúng một thay đổi.

### 1.3. Sự cố không chỉ là crash

Một incident sau release có thể là **ANR, UI hang, startup slowdown, OOM, lỗi login, timeouts, đồng bộ lặp, outbox mất bản ghi, API 401/409/5xx, ảnh không mở được, vị trí sai, pin tụt, push không đến hoặc người dùng không thể truy cập dữ liệu tài khoản**. Một số lỗi không phát sinh exception: ví dụ app hiển thị “Đã đồng bộ” trước server acknowledgement.

### 1.4. Mục tiêu giám sát là quyết định đúng

Monitoring trả lời ba câu hỏi khác nhau:

1. **Phát hiện:** Ai đang bị ảnh hưởng, mức độ khẩn cấp và liệu người dùng có bị mất dữ liệu/bảo mật hay không?
2. **Chẩn đoán:** Những thay đổi release/config/SDK/backend nào có thể liên quan, giả thuyết nào đã được kiểm hoặc bị loại?
3. **Ứng phó:** Pause rollout, vô hiệu hóa tính năng, revert config, giảm áp backend hay phát hotfix? Tác động và hạn chế của từng lựa chọn là gì?

### 1.5. Điểm quan trọng

**Sự kiện cùng xảy ra không đồng nghĩa cùng nguyên nhân.** Cần chuẩn hóa thông tin ngay trong pipeline trước khi có sự cố; nếu tới lúc crash mới đi tìm phiên bản SDK, remote-config revision và build artifact của mỗi thiết bị, team có thể không còn đủ dấu vết.

## 2. Case xuyên suốt: Field Inspection sau ngày phát hành

### 2.1. Ứng dụng synthetic

**Field Inspection** là ứng dụng kiểm tra thiết bị hiện trường, có bản Android Kotlin + Room/WorkManager và iOS Swift + SwiftData/Core Data/BackgroundTasks, gọi HTTPS backend, dùng Camera/Photo Picker, location khi được cấp quyền, đăng nhập và đẩy dữ liệu ngoại tuyến qua outbox bền vững.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Android app ID | `com.example.fieldinspection` |
| iOS Bundle ID | `com.example.fieldinspection.ios` |
| Bản cũ Android | `1.8.0` / `versionCode=1800` |
| Bản mới Android | `1.9.0` / `versionCode=1900` |
| Bản iOS cũ/mới | `1.8.0(18009)` → `1.9.0(19003)` |
| Backend | `api-2026.12.15.1` → `api-2026.12.15.2` |
| Remote Config | `rc-rev-211` → `rc-rev-212` |
| Feature flag | `photo_upload_v2`, tắt → bật theo cohort |
| SDK suspect | Camera library `cam-a` → `cam-b` (ký hiệu) |
| User synthetic | U7/U8, hai account tách biệt |
| Dữ liệu local U7 | 1.000 inspection rows, 200 pending operations |
| Phiếu golden | INSP-0204, revision 7, 120 kPa |
| Incident | `INC-2415`, crash khi đính ảnh sau khi lưu offline |

Các tên `cam-a/cam-b` chỉ đánh dấu **hai phiên SDK giả định**, không khẳng định một SDK/vendor phiên bản thật đang có lỗi.

### 2.2. Mốc giả định được dùng trong cùng case

| UTC | Sự kiện synthetic | Phạm vi có thể ảnh hưởng |
| --- | --- | --- |
| 08:00 | Backend `api-...1` đang chạy | Cả app 1.8/1.9 |
| 08:30 | Phát Android 1.9.0, 10% rollout | Một phần thiết bị đủ điều kiện |
| 09:10 | Phát iOS 1.9.0, phased release | Tập auto-updates + manual updates |
| 09:20 | Backend deploy `api-...2` | Requests sau deploy |
| 09:45 | Publish remote config `rc-rev-212` | Thiết bị fetch/activate thành công |
| 10:15 | Crash/failed sync tăng | Các sessions quan sát được |
| 10:22 | Incident `INC-2415` được mở | Đội Mobile + Backend + SRE |
| 10:35 | Pause một rollout, chưa kết luận nguyên nhân | Chỉ ngăn tăng exposure tương ứng |

Không cộng dồn những mốc của các bài tập độc lập vào case này; chúng chỉ là **dòng thời gian chung** cho ví dụ phân tích.

### 2.3. Không có nghĩa “cả 10% đã cài”

Android rollout 10% là tỷ lệ phân phối/eligibility theo store policy, **không chắc 10% sessions đã chạy binary mới**. iOS phased release chủ yếu điều phối automatic updates, nhưng người dùng có thể cập nhật thủ công. Ngoài ra, một session 1.9.0 có thể vẫn dùng config `rc-rev-211` nếu chưa fetch hoặc chưa activate revision mới.

### 2.4. Bất biến dữ liệu và bảo mật

~~~text
DATA-01: 1000 U7 inspection records stay intact after update.
DATA-02: 200 pending operations remain durable while offline.
DATA-03: INSP-0204 rev=7 and pressure=120 kPa stay unchanged.
DATA-04: No duplicate upload after network reconnect/retry.
AUTH-01: U8 never receives U7's records, logs or callbacks.
OBS-01: No tokens, GPS coordinates, photos or raw payloads logged.
CHANGE-01: Each event links to exact binary, config and SDK facts.
INC-01: Mitigation does not silently delete unsynchronized work.
~~~

### 2.5. Hai báo cáo phải tách

**Báo cáo ổn định:** crash-free users, ANR/hang, error rates theo build/cohort/OS. **Báo cáo tính đúng đắn:** lost pending, duplicate operations, account isolation, data integrity và backend reconciliation. Một bản 1.9.0 crash-rate giảm nhưng xóa 200 pending là **release không an toàn**.

### 2.6. Sơ đồ quan hệ thay đổi

~~~mermaid
flowchart LR
    R["App binary release"] --> S["Device sessions"]
    C["Remote config publish"] --> A["Fetch / activate locally"]
    A --> S
    D["SDK dependency set"] --> R
    B["Backend deployment"] --> API["API requests"]
    S --> API
    S --> T["Client telemetry"]
    API --> U["Server telemetry"]
    T --> I["Incident timeline"]
    U --> I
    R --> L["Change ledger"]
    C --> L
    B --> L
    L --> I
~~~

**Liên kết incident với cả change ledger và telemetry runtime** mới cho phép phân biệt “đã publish config” với “thiết bị này đã dùng config”.

## 3. Bốn loại thay đổi phải xem tách biệt

### 3.1. Binary release

Binary có source revision, build ID/hash, versionCode/buildString, app ID/Bundle ID, signing/distribution, build flavor và các dependencies đã đóng gói. Người dùng không nhất thiết nhận ngay trong ngày publish; cohort adoption tăng dần và còn phụ thuộc OS/region/network.

### 3.2. Remote configuration

Remote config/feature flags có thể thay behavior **mà không phát binary mới**. Thiết bị có thể giữ cached values, nhận bản mới nhưng chưa activate hoặc đang offline. Bởi vậy timestamp publish ≠ timestamp bắt đầu tiếp xúc với giá trị mới. Một change có thể chỉ nhắm tới app 1900, API 26, quốc gia hoặc experiment group.

### 3.3. SDK, dependency và toolchain

SDK version có thể đổi giữa hai binaries, ảnh hưởng background work, memory, network, permission, database, protobuf/json serializer, Auth, Camera, Maps hoặc telemetry chính nó. Cần lockfile/dependency resolution, SBOM hoặc release dependency manifest để thấy **phiên bản thực sự được đóng gói**, không chỉ version declaration trong file build.

### 3.4. Backend, dịch vụ và hạ tầng

Backend deployment thay response schema, timeout, TLS, rate limit, auth, database/index, queue consumers và feature toggles phía server. Nhiều client versions cùng gọi một backend; thay backend có thể gây lỗi **đồng loạt trên 1.8.0 và 1.9.0**, hoặc chỉ trên một API contract bị client mới gọi.

### 3.5. Phụ thuộc chéo

| Thay đổi | Thực sự có thể ảnh hưởng | Ví dụ |
| --- | --- | --- |
| Android 1900 | Thiết bị đã cài/launch 1900 | Camera API call mới |
| iOS 1.9(19003) | TestFlight/App Store cohort tương ứng | SwiftData migration |
| Config rev 212 | Sessions đã activate rev 212 | Bật uploader V2 |
| Camera SDK cam-b | Binaries đã đóng gói cam-b | Crash JNI/AVFoundation wrapper |
| Backend api.2 | Requests đi vào phiên triển khai mới | HTTP 409 contract |
| OS update | Cohorts trên OS mới | Permission/background policy |
| Vendor outage | SDK network calls | Timeout/login/Maps |

### 3.6. Một incident có thể là tương tác của hai thay đổi

Camera SDK cam-b chỉ crash khi feature flag `photo_upload_v2=true`. Phát hiện “SDK mới là nguyên nhân” và “config mới là nguyên nhân” đều **chưa đủ**: interaction term là tổ hợp **binary/SDK × effective flag × OS path**. Sửa an toàn có thể tắt flag ngay trước rồi phát hotfix SDK; postmortem phải ghi cả hai điều kiện.

### 3.7. Ba kiểu không có tác động tức thời

1. **Binary published** nhưng user chưa install/update.
2. **Config published** nhưng client chưa fetch/activate.
3. **Backend deployed** nhưng request qua caching/CDN/traffic splitting chưa vào phiên mới.

Nếu chỉ lấy publish timestamp làm điểm bắt đầu exposure, analysis sẽ phân loại sai người dùng và tăng noise.

### 3.8. Kết luận của phần

Mỗi thay đổi cần **identity, scope, timeline, owner, rollback capability và evidence of actual exposure**. Một nhãn tổng quát `latest` hoặc `new-config` không đủ để làm khóa nối giữa các nguồn dữ liệu.

## 4. Release/change ledger: nguồn sự thật cho điều tra

### 4.1. Ledger là gì?

**Change ledger** là hồ sơ bất biến/có lịch sử cho mọi change có thể ảnh hưởng runtime: mobile release, rollout percentage/track, config template publish, flag targeting, SDK/BOM/lockfile, backend deploy và thay đổi service/OS compatibility. Có thể dùng CI/CD system, issue tracker và kho metadata thống nhất; không cần một sản phẩm duy nhất, nhưng mọi bản ghi phải có ID và người sở hữu.

### 4.2. Cột tối thiểu

| Cột | Mục đích |
| --- | --- |
| `change_id` | Khóa duy nhất, dùng trong incident |
| `change_type` | Binary/config/SDK/backend/infra/policy |
| `environment` | Prod/staging, region |
| `service/app_id` | Đối tượng tác động |
| `version/build` | Android/iOS/backend identity |
| `source_revision` | Commit/tag được review |
| `artifact_hash` | Artifact cụ thể |
| `config_revision/hash` | Template và giá trị publish |
| `sdk_inventory_hash` | Dependency graph cụ thể |
| `targeting_scope` | Cohorts/OS/locale/percent/flag |
| `published_at_utc` | Thời gian publish |
| `effective_from` | Ước tính/actual exposure nếu biết |
| `rollback_plan` | Phương án và giới hạn |
| `owner/approval` | Truy trách nhiệm |

### 4.3. Mẫu YAML minh họa

~~~yaml
# Synthetic change event, not a file created by this article.
change_id: "CHG-2415-RC"
change_type: "remote_config"
environment: "production"
app_id: "com.example.fieldinspection"
platforms: ["android", "ios"]
config_revision: "rc-rev-212"
config_content_sha256: "HASH_TO_COMPUTE"
changed_parameters:
  - "photo_upload_v2"
  - "sync_batch_size"
targeting: "Android code>=1900, eligible rollout cohort"
published_at_utc: "2026-12-15T09:45:00Z"
activation: "PER_DEVICE_ASYNCHRONOUS"
approved_by: "Release + SRE roles"
rollback_target: "rc-rev-211"
owner: "Remote Config operator"
status: "PUBLISHED_NOT_ALL_ACTIVATED"
~~~

### 4.4. Không lưu bí mật trong ledger

Không commit private keys, API tokens, user IDs dạng trực tiếp, GPS, device advertising IDs, experiment assignments có thể tái nhận dạng hoặc raw config chứa secrets. Config parameters cũng có thể mang endpoint internal/keys; lưu **hash/revision** và bản snapshot có quyền truy cập phù hợp.

### 4.5. SDK BOM/dependency lock

Nếu app dùng Firebase BoM hoặc Swift Package Manager, lockfile/resolved dependencies cần được chụp theo **release artifact**, bao gồm transitive dependencies. Version declaration `Firebase-BoM-XYZ` một mình không đủ nếu CI dùng repo override hoặc dependency substitution. Với iOS còn cần Xcode/Swift compiler/SDK version, CocoaPods/SwiftPM resolved graph.

### 4.6. Chuyển từ change sang incident

~~~text
INC-2415
  related_change_candidates:
    CHG-2415-ANDROID1900
    CHG-2415-IOS19003
    CHG-2415-API2
    CHG-2415-RC
  validated_cause:
    UNKNOWN until evidence supports it.
  false_leads:
    Record experiments that ruled out other changes.
~~~

**Danh sách candidate không phải danh sách nguyên nhân đã được kết luận.** Chỉ đánh confirmed sau khi qua quy trình chứng minh đủ tin cậy.

### 4.7. Audit và bất biến

Change đã publish không nên bị sửa lại timestamp/owner cho khớp incident narrative; muốn hiệu chỉnh dùng **correction event** có lịch sử. Nếu người vận hành rollback một config, ghi change mới `CHG-...-ROLLBACK` với trước/sau và thời điểm; không xóa dấu vết bản cũ từng được dùng.

### 4.8. Data pipeline freshness

Ledger thường ghi gần thời gian thực, crash reports có thể trễ giờ/ngày, MetricKit daily và Play vitals cập nhật theo chu kỳ. Dashboard cần **ingested_at** và **event_at** riêng; đừng chỉnh incident start time theo thời điểm metric vừa được ingest.

## 5. Định danh runtime: nối đúng session với đúng bản phát hành

### 5.1. Không chỉ ghi versionName

`versionName="1.9.0"` có thể giống giữa nhiều builds/hotfixes, đặc biệt iOS có `CFBundleVersion` độc lập. Android cần `applicationId + versionCode + signing/distribution channel`; iOS cần `Bundle ID + CFBundleShortVersionString + CFBundleVersion + channel`. Thêm source commit/build artifact hash khi có và phân biệt debug/staging/prod.

### 5.2. Bộ khóa đề xuất

| Field telemetry | Ví dụ | Vai trò |
| --- | --- | --- |
| `platform` | android/ios | Phân tích riêng OS |
| `app_id` | com.example.fieldinspection | Danh tính cài đặt |
| `app_version` | 1.9.0 | Bản sản phẩm |
| `app_build` | 1900 / 19003 | Binary cụ thể |
| `release_id` | FI-AND-1900 | Ledger reference |
| `distribution` | Play / App Store / TestFlight / MDM | Nguồn cài |
| `sdk_bundle_id` | sdkset-91 | Graph dependencies |
| `config_revision_active` | rc-rev-212 | Cấu hình **đã activate** |
| `config_digest` | hash của allowlisted keys | Giá trị hiệu lực không chứa secret |
| `feature_bucket` | on / off / unknown | Exposure |
| `backend_deployment_id` | api-...2 (server-side) | Request vào backend |
| `os_api_or_version` | Android API 26 / iOS 26 | Segmentation |
| `device_class` | tablet/phone + safe model code | Repro |
| `incident_correlation_id` | random opaque | Link events có phạm vi |

Không đưa `sdk_bundle_id` vào cùng một string dài thay thế actual version graph khi điều tra; có thể lấy manifest từ ledger theo hash.

### 5.3. Session ID phải có phạm vi ngắn

Session ID ngẫu nhiên không chứa email/số điện thoại, có thể quay vòng theo app launch hoặc analytics session; không dùng device serial/advertising ID làm khóa mặc định. Khi logout/account switch, xóa user context phù hợp và tạo scope mới để **không nối telemetry U7 sang U8**.

### 5.4. Thời điểm lấy identity

Lúc khởi chạy, lấy build/OS từ runtime, cùng **local config snapshot đã active**. Khi config được activate giữa session, ghi một `CONFIG_ACTIVATED` event riêng và cập nhật context cho **sự kiện phát sinh sau đó**. Không gán ngược giá trị mới cho crash xảy ra trước lúc activate.

### 5.5. Ghi metadata Android Kotlin

~~~kotlin
import android.content.Context
import android.content.pm.PackageInfo
import android.os.Build

@Suppress("DEPRECATION")
fun versionCodeCompat(info: PackageInfo): Long =
    if (Build.VERSION.SDK_INT >= 28) info.longVersionCode
    else info.versionCode.toLong()

@Suppress("DEPRECATION")
fun appBuildIdentity(context: Context): Pair<String, Long> {
    val name = context.packageName
    val pm = context.packageManager
    val info = if (Build.VERSION.SDK_INT >= 33) {
        pm.getPackageInfo(
            name, android.content.pm.PackageManager.PackageInfoFlags.of(0)
        )
    } else {
        pm.getPackageInfo(name, 0)
    }
    return name to versionCodeCompat(info)
}
~~~

Đoạn code là **ví dụ API metadata**, cần tích hợp với dependency/build system thực, không tự upload telemetry; `versionCode` runtime không xác minh config/SDK/Play installed signer. Tránh log tên người dùng hoặc token bên cạnh app ID.

### 5.6. Ghi metadata iOS Swift

~~~swift
import Foundation

struct AppIdentity {
    let bundleID: String
    let appVersion: String
    let build: String

    static func current() -> AppIdentity {
        let b = Bundle.main
        return AppIdentity(
            bundleID: b.bundleIdentifier ?? "unknown",
            appVersion: b.object(
                forInfoDictionaryKey: "CFBundleShortVersionString"
            ) as? String ?? "unknown",
            build: b.object(
                forInfoDictionaryKey: "CFBundleVersion"
            ) as? String ?? "unknown"
        )
    }
}
~~~

Không nhầm build này với App Store Connect Apple ID của app record; TestFlight có thể mang cùng version string với App Store build khác.

### 5.7. Trạng thái “unknown” là dữ liệu có ý nghĩa

Nếu client 1.8.0 chưa hỗ trợ config revision telemetry, hãy ghi `unknown` thay vì suy rằng mọi client cũ dùng config rev 211. Nếu metadata chưa đến vì crash xảy ra trước initialization, cần nhóm `unattributed`, không âm thầm xóa khỏi mẫu số.

### 5.8. Ràng buộc schema

Schema sự kiện nên versioned, có allowlist fields, đơn vị/kiểu rõ và giá trị cardinality kiểm soát. Không thêm raw URL chứa query token, nguyên JSON người dùng, stack traces có secrets hoặc user-provided strings làm dimension vô giới hạn. IDs build/release/config là finite categories phù hợp cho analytics; request ID nhiều giá trị phải ở trace/log theo retention riêng.

## 6. Dòng thời gian thống nhất: event time khác ingest time

### 6.1. Bốn mốc thường bị gộp

**Publish:** developer phát binary/config. **Receive:** thiết bị nhận bản update/fetch config. **Activate/use:** code mới thực thi hoặc config được bật. **Report/ingest:** lỗi gửi thành công đến telemetry provider và xuất hiện trên dashboard. Bốn timestamp có thể cách nhau ngày.

### 6.2. Định dạng chuẩn

Lưu time **UTC ISO 8601 có offset/Z** cho events và time-zone interpretation ở presentation. Trên mobile có device clock skew, time zone user thay đổi hoặc offline; không tin tuyệt đối wall-clock client. Dùng server ingestion timestamp, monotonic elapsed time trong cùng process khi có thể để tính duration.

### 6.3. Timeline mẫu

~~~text
09:45Z  Config rc-rev-212 published at server.
09:57Z  Device D7 (app 1900) fetches rc-rev-212.
10:02Z  D7 activates config after opening inspection screen.
10:03Z  D7 enters photo flow; process crashes.
10:22Z  User reopens app; queued crash report can be sent.
10:26Z  Crashlytics ingests report, dashboard groups issue.
10:30Z  Incident responder notices a new cluster.
~~~

Nếu xếp theo `ingested_at=10:26`, có thể sai rằng lỗi bắt đầu sau backend deploy 10:20; thực tế crash ở 10:03. Điểm gốc cần **event time và exposure details**.

### 6.4. Dữ liệu thu từ Android vitals

Google Play Android vitals lấy từ tập thiết bị/người dùng **đã opt-in chia sẻ usage/diagnostic**, có sampling và độ trễ, cập nhật theo chu kỳ; Play vitals không bao phủ mọi sideload/MDM/dev build. Vì vậy timestamp xuất hiện metric là dấu hiệu quan sát chứ không phải chính xác thời điểm user đầu tiên bị ảnh hưởng.

### 6.5. Dữ liệu thu từ Firebase Crashlytics

Các non-fatal events/ANR có thể được upload khi app khởi chạy tiếp hoặc có điều kiện theo SDK/platform; một thiết bị offline có thể báo lỗi sau khi đã đổi cấu hình vài ngày. Firebase docs cho phép custom keys, logs và breadcrumbs giúp khớp trạng thái trước crash; việc thấy `config=rev212` hiện tại không chứng minh **crash cũ** đã xảy ra với rev212 nếu implementation cập nhật key thiếu snapshot/breadcrumb.

### 6.6. Dữ liệu iOS MetricKit

MetricKit hỗ trợ performance/diagnostics trên device; các **metric reports** thường tổng hợp trong khoảng 24 giờ và delivered không quá một lần mỗi ngày, trong khi một số **diagnostic reports** có hành vi gửi nhanh hơn theo OS/API. Payload có thể chứa thông tin báo cáo bao phủ **nhiều app versions** trong một khoảng thời gian. Đừng tách metric daily thành per-build con số chính xác nếu payload không có breakdown.

### 6.7. Time windows phù hợp

| Loại tín hiệu | Window thường phù hợp | Lưu ý |
| --- | --- | --- |
| Server HTTP 5xx | 1–5 phút khi traffic lớn | Server clock chuẩn |
| Client non-fatal sync failures | 15–60 phút hoặc theo sessions | Offline upload lag |
| Crash/ANR per new build | 1h/24h + longer | Mẫu đủ lớn |
| Battery/MetricKit | Daily/multi-day | Daily aggregate lag |
| Rare device-specific crash | 7–30 ngày tùy exposure | Low sample |
| Data loss/security | Không đợi đủ sample | Hard severity escalation |

### 6.8. Event reconstruction khi offline

Thiết bị mất mạng từ 09:00 tới 13:00 có thể crash lúc 10:03 và gửi lúc 13:10. Cần phân biệt timestamp do app ghi (có thể skew) với receipt của server. Không mặc định “sự cố phát sinh lúc 13:10 nên config publish 12:50 gây lỗi”.

### 6.9. Chốt logic thời gian

Một change có thể liên quan chỉ nếu phiên client đã **được tiếp xúc với change** tại thời điểm xảy ra lỗi và hành vi bị ảnh hưởng được thực thi. Chứng cứ negative mạnh: error xảy ra **trước khi** client activate flag mới, dù server đã publish.

## 7. Remote configuration: giá trị publish, fetch, activate và sử dụng

### 7.1. Cấu hình từ xa tạo nhiều trạng thái cùng tồn tại

Firebase Remote Config hoặc hệ thống flag khác thường cung cấp default in-app values, fetched values trong cache và active values. Fetch thành công không nhất thiết làm feature bật ngay: app có thể chỉ activate ở launch mới, trong màn hình an toàn hoặc sau consent. Một client offline có thể dùng default cũ nhiều ngày.

### 7.2. Thông tin cần ghi

~~~json
{
  "event": "CONFIG_ACTIVATED",
  "app_build": "1900",
  "config_revision": "rc-rev-212",
  "effective_flags": {
    "photo_upload_v2": true,
    "sync_batch_size_bucket": "21-50"
  },
  "applied_at_utc": "2026-12-15T10:02:00Z",
  "session_id": "OPAQUE_EPHEMERAL",
  "source": "REMOTE_CACHE",
  "reason": "APP_RESUME_SAFE_POINT"
}
~~~

JSON là **schema minh họa nội bộ**, không phải wire format cố định của Firebase. Không log toàn bộ raw config vì có thể chứa secrets, endpoint nội bộ hoặc unbounded personal data; dùng allowlisted keys/buckets/digest.

### 7.3. Cần lưu template ID và evaluated values

Một config revision có conditional targeting theo app version, OS, locale, user group. **Hai thiết bị cùng rev212 có thể có effective values khác nhau**. Muốn so crash nhóm exposed/unexposed, cần flag value thực tại thời điểm sử dụng; revision chỉ là khóa giúp truy nguyên logic template.

### 7.4. Rollout control group

Firebase Remote Config rollouts/A/B Testing có thể chia nhóm bật và control để đo stability và business metrics. Khi dùng control, lưu assignment/eligibility an toàn; so trong cùng build/OS/feature path và kiểm randomization/balance. Không so người dùng nhận flag với “toàn bộ users” có demographics/OS khác mà gọi là causal experiment.

### 7.5. Cache và thời gian rollback

Rollback rev212→rev211 trên console chỉ thay server config **được cung cấp cho các fetch mới**; app offline/đã activate rev212 có thể tiếp tục dùng giá trị cũ cho tới lần fetch/activate hợp lệ. Real-time Remote Config có thể giảm độ trễ, **không** có nghĩa mọi client lập tức đồng bộ nếu offline, không chạy listener hoặc OS hạn chế.

### 7.6. Kill switch phải có safe defaults

Nếu app crash trước khi fetch config hoặc startup hardcoded flag on, kill switch từ xa không cứu được. Thiết kế default safe/off cho high-risk feature, không đọc config theo cách block main thread và có fallback khi backend/SDK unavailable. Với data migrations đã chạy, tắt flag **không tự đảo schema/khôi phục dữ liệu**.

### 7.7. Config có thể thay server và client cùng lúc

Server có thể áp cùng feature flag nhưng thời điểm bật trên backend và client lệch nhau: client cũ gửi payload v1, server bật v2-only rồi trả 400. Ghi server config revision/deploy ID vào request logs, client effective flag vào safe trace; so compatibility matrix thay vì quy cho một phía.

### 7.8. Lập rollback table

| Flag change | Có thể rollback tức thời? | Điều kiện |
| --- | --- | --- |
| Ẩn UI mới | Thường có sau activation | UI code có safe fallback |
| Chuyển API endpoint | Có điều kiện | Server cũ vẫn sẵn |
| Camera SDK native path | Tắt entry path được | SDK code vẫn có thể initialize/crash |
| Room/SwiftData migration | Không rollback bằng flag | Data model đã biến đổi |
| Permission/OS behavior | Không qua config | Phải sửa binary hoặc UX |
| Background queue side effects | Có điều kiện | Idempotent, pending safe |

### 7.9. Không dùng flag làm hệ thống authorization

`enable_admin_panel=true` trên client không chứng minh U7 có quyền admin; server phải xác minh scopes/ownership. Trong triage, tắt flag có thể giảm rủi ro nhưng không thay fix backend authorization.

### 7.10. Tham chiếu triển khai

Firebase docs về Remote Config rollouts mô tả dùng Crashlytics/Google Analytics để so rollout và control; kiểm API/SDK versions/quotas hiện hành trước triển khai. Bài này không khẳng định tổ chức đã bật Firebase hoặc experiment thực.

## 8. SDK change inventory: khi dependency là biến số chính

### 8.1. Vì sao chỉ ghi “đã nâng SDK” là thiếu?

Một dòng PR “update dependencies” có thể kéo phiên bản transitive của Firebase Auth, Crashlytics, OkHttp, CameraX, Room, WorkManager, Google Maps, Swift package và Apple SDK. Thực tế build có ABI/resource/manifest entitlements khác. Phải chụp **resolved dependency set và toolchain** theo release.

### 8.2. Mẫu SDK manifest

~~~yaml
# Synthetic build provenance.
binary_release_id: "FI-AND-1900"
source_revision: "RECORD_COMMIT"
artifact_sha256: "COMPUTE_BINARY_HASH"
build_toolchain:
  java: "PIN_ACTUAL_JDK"
  agp: "PIN_ACTUAL_AGP"
  kotlin: "PIN_ACTUAL_KOTLIN"
resolved_dependencies:
  camera_sdk: "cam-b"
  networking: "net-lib-actual-version"
  crash_reporting: "crash-sdk-actual-version"
  database: "room-actual-version"
  background: "workmanager-actual-version"
dependency_graph_hash: "COMPUTE_RESOLVED_LOCK_HASH"
~~~

Với iOS ghi Xcode/Swift version, iOS SDK deployment target và resolved SwiftPM/CocoaPods dependencies. Không thay `actual-version` bằng số đoán rồi báo metadata complete.

### 8.3. SDK có thể đổi telemetry chứ không đổi lỗi thật

Crashlytics SDK mới có thể đổi cách nhóm issues, ANR collection hoặc gửi non-fatal. Tỷ lệ errors được report tăng có thể đến từ **instrumentation coverage thay đổi**, trong khi user impact chưa tăng tương ứng. So cả Android vitals/Xcode/server/business outcomes và enrollment/sampling.

### 8.4. SDK làm thay manifest và permissions

Một camera/location SDK update có thể đưa manifest merges/required features mới, ảnh hưởng Play targeting hoặc OS permission prompts. Bản mới ít devices sử dụng hơn có thể làm raw crash count giảm nhưng **rate của thiết bị eligible** tăng. Kiểm final Android manifest, iOS entitlements/Info.plist và device catalog.

### 8.5. Symbolication/deobfuscation là prerequisite

Android R8 cần mapping file tương ứng **đúng release variant/artifact** để đọc stack obfuscated, iOS cần **dSYM UUIDs đúng archive/build** để symbolicate frames. Thiếu symbols có thể làm hai lỗi giống nhau trông thành nhiều clusters hoặc ngược lại, khiến suy luận “SDK cam-b gây crash” sai.

### 8.6. Phân loại thay đổi SDK theo rủi ro

| SDK | Nguy cơ sau upgrade | Tín hiệu liên kết |
| --- | --- | --- |
| Auth/OAuth | Login loop, refresh callback race | 401, auth completion |
| HTTP client | Retry storms, timeouts, TLS | Request latency/error |
| Camera/media | Crash/OOM, file URI, permission | Capture/reopen flow |
| Database | Migration/data loss/locks | Schema version, counts |
| Background scheduler | Duplicate/delayed jobs | Outbox age, job events |
| Analytics/Crash | Telemetry drift/privacy | Cross-provider comparison |
| Maps/location | Battery, stale location, SDK init | Permission/device/region |
| Push/notifications | Duplicate taps, missing delivery | APNs/FCM/notification events |

### 8.7. Cách kiểm tương tác SDK × config

So bốn tổ hợp: `old SDK + flag off`, `old SDK + flag on` (nếu branch hỗ trợ), `new SDK + flag off`, `new SDK + flag on`. Nếu chỉ **new+on** lỗi, có interaction; không thể kết luận SDK độc lập gây lỗi. Nếu branch cũ không hiểu flag mới, ghi **not applicable**, không ép config chưa có vào artifact cũ.

### 8.8. Revert SDK không luôn là fix đủ

Đổi dependency có thể kéo schema migrations, security fixes, permission behavior và transitive vulnerabilities. Quay lại SDK cũ có thể xóa lỗi nhưng tái mở lỗ hổng hoặc không tương thích binary. Incident mitigation cần risk review; thường tốt hơn phát **hotfix giữ DB/data compatible** và kiểm cung cấp đường nâng hợp lệ.

### 8.9. Cần phân biệt vendor outage

Auth/Maps/analytics vendor có outage độc lập với phiên SDK; nếu cả app 1.8.0 và 1.9.0 cùng báo 5xx tới vendor trong cùng region, hypothesis “SDK 1.9.0” yếu đi. Nhưng client mới có thể retry quá mạnh và khuếch đại lỗi vendor; phân tích theo layers.

### 8.10. SDK upgrade checklist

~~~text
Resolved old/new dependency graph captured.
Release note / breaking changes reviewed.
Min OS/ABI, permissions, manifest, entitlement diffs checked.
Privacy data-collection and consent changes reviewed.
Telemetry schema and sampling impact reviewed.
Symbol files/map linked to the actual artifact.
Repro tests: old/new SDK x safe flag combinations.
Backend contracts and data migrations verified.
Go/No-Go owner and rollback/hotfix strategy recorded.
~~~

## 9. Chọn SLI, tỷ lệ và mẫu số đúng

### 9.1. Không so số crash thô

Một app 1800 có 20.000 daily users và 200 users gặp crash; app 1900 mới rollout có 1.000 daily users và 25 users gặp crash. Raw incidents 25 < 200, nhưng:

\[
\text{Affected-user crash rate}_{1800}=200/20{,}000=1.00\%.
\]

\[
\text{Affected-user crash rate}_{1900}=25/1{,}000=2.50\%.
\]

Risk ratio theo synthetic fixture là \(2.5\), dù số crash tổng ít hơn. Tuy nhiên muốn so có ý nghĩa phải kiểm cohorts (OS/device/feature use) và uncertainty; những user update sớm có thể khác nhóm cũ.

### 9.2. Sự khác nhau giữa user, session và event

| Chỉ số | Tử số | Mẫu số | Diễn giải |
| --- | --- | --- | --- |
| Crashed users rate | Users có ≥1 crash | Users quan sát được | Rủi ro theo người |
| Crashed sessions rate | Sessions có crash | Sessions quan sát được | Rủi ro theo phiên |
| Crashes per 1k sessions | Tổng số crash events | Sessions / 1000 | Độ lặp |
| ANR affected users | Users có ANR | Active users theo provider | Android responsiveness |
| Failed uploads % | Failed upload attempts | Eligible upload attempts | Sync path |
| Lost outbox operations | Operations mất không reconcile | Operations created | **Integrity** |
| p95 sync latency | Distribution của duration | Successful + failed policy rõ | Performance |

Một user crash 20 lần ảnh hưởng raw crash count nhiều, nhưng chỉ là **một affected user**; không trộn các tỷ lệ khi vẽ chart.

### 9.3. Business invariants khác metrics tối ưu

Mất 1 pending operation chứa dữ liệu hiện trường có thể là **SEV cao** dù crash-rate không đổi. Cần hard alerts cho integrity/authorization (duplicate server write, cross-account data leak, outbox purged before acknowledgement) không bị averaging với user engagement.

### 9.4. Alert theo cohort

Không chỉ có một global dashboard. Chia theo `platform → app_build → effective_flag → os_family/api → device_class → region/network`, có controls để tránh số groups bùng nổ. Khi ít traffic, dùng high-level severity/absolute count và confidence intervals; không báo 100% crash rate khi sample chỉ có một user mà không nêu sample size.

### 9.5. Tỷ lệ phải nhất quán theo thời gian

Nếu tuần trước metric dùng daily active users và tuần này dùng sessions, thay đổi đường biểu diễn có thể là **definition change**. Version metric schema và provider settings, giữ migration note trong change ledger. Không gắn mọi spike sau nâng SDK telemetry cho binary logic.

### 9.6. Ví dụ ngưỡng cảnh báo synthetic

~~~yaml
# Illustrative SLO policy; NOT configured in any monitoring system.
service: fieldinspection-mobile
rule_id: SLO-CRASH-CANDIDATE
window: "rolling_1h"
condition: "candidate_crashed_users_rate > 2x baseline"
min_candidate_users: 200
confirm_with: ["crash clusters", "install/build exposure"]
severity: "SEV2 unless data/security impact elevates"
oncall: "Mobile Incident Commander"
action: "investigate + consider pause"
~~~

Không áp 2×/200 users máy móc cho mọi app; threshold phải dựa traffic, seasonality, criticality, confidence và on-call burden.

### 9.7. Crash-free không đo đầy đủ tác vụ

Một upload queue bị treo 24 giờ nhưng không crash có thể không xuất hiện ở Android vitals/Crashlytics. Instrument **oldest pending age, pending operations, successful reconciliations, duplicate IDs, wrong-account sends** bằng telemetry an toàn, kết hợp server counters.

### 9.8. Sampling và missingness

Android vitals chỉ có subset devices đã opt-in; iOS App Store/Xcode reports cần đủ người chia sẻ diagnostics; SDK khác có opt-in/quy định riêng, network offline cũng làm mất/trễ báo cáo. Một sự thay đổi consent/SDK sampling có thể làm numerator/denominator chênh trước/sau release. Luôn ghi coverage/eligibility.

### 9.9. Không lấy hệ thống này làm “ground truth” của hệ thống khác

Firebase Crashlytics ANR và Android vitals ANR **có cơ chế thu/phát khác nhau**, không được yêu cầu số liệu phải bằng nhau từng ngày. So xu hướng, instrument coverage và definitional alignment; điều tra discrepancy trước khi tự sửa log để ép đồng nhất.

### 9.10. Tóm tắt

**Metric tốt cần mẫu số, cửa sổ thời gian, phiên bản định nghĩa, mức phủ, độ tin cậy và phân nhóm exposure thực**. Tỷ lệ tăng sau release là tín hiệu điều tra, không tự là phán quyết nguyên nhân.

## 10. Android: Android vitals, Crashlytics và runtime diagnostics

### 10.1. Android vitals phản ánh một phần người dùng Play

Google Play Console **Android vitals** theo dõi user-perceived crash/ANR và nhiều tín hiệu chất lượng khác trên thiết bị đủ điều kiện, users opt-in chia sẻ usage/diagnostics. Nó **không bao phủ** mọi APK sideload/MDM, emulator và mọi build không được cài qua Play. Google có thresholds ảnh hưởng discoverability; tra docs hiện hành trước khi chọn target.

### 10.2. Nhóm phân tích

Các biểu đồ có thể phân tách theo app version/versionCode, Android version, device model, region và crash/ANR cluster khi đủ dữ liệu. Theo dõi **candidate 1900** riêng với **baseline 1800**, rồi tiếp tục theo API 26/28/34 và ABI/device cohort. Một OS-specific ANR nên ưu tiên test đúng OS, không chỉ Android latest.

### 10.3. Firebase Crashlytics bổ sung breadcrumbs

Crashlytics cho phép **custom keys** (build/config/feature bucket), **custom logs/breadcrumbs** và **non-fatal exceptions**, hỗ trợ lọc một issue theo context. Nhưng custom keys có limits và state semantics; **không dùng** làm kho telemetry high-cardinality hay lưu raw requests/PII. Các non-fatal logged trên device không nhất thiết xuất hiện ngay nếu offline.

### 10.4. Mẫu Kotlin Crashlytics keys an toàn

~~~kotlin
// Requires Firebase Crashlytics Android SDK configured in the app.
import com.google.firebase.crashlytics.Firebase.crashlytics

fun setSafeReleaseDiagnostics(
    buildCode: Long,
    configRevision: String,
    photoUploaderV2: Boolean
) {
    Firebase.crashlytics.setCustomKey("app_build", buildCode)
    Firebase.crashlytics.setCustomKey(
        "config_revision",
        configRevision.take(48)
    )
    Firebase.crashlytics.setCustomKey(
        "photo_upload_v2",
        photoUploaderV2
    )
    Firebase.crashlytics.log("photo_flow_started")
}
~~~

Mẫu này minh họa **allowlisted state**; `configRevision` phải được lấy từ cấu hình **đã activate**, không từ server revision “dự định”. Đừng set `userId` bằng email, token, vị trí GPS hoặc raw inspection ID. Với lỗi xảy ra giữa hai lần activate, dùng breadcrumbs ghi thời điểm transition và snapshot context cho event.

### 10.5. Non-fatal chỉ cho lỗi có ý nghĩa

~~~kotlin
fun reportSyncInvariantFailure(
    cause: Throwable,
    pendingBucket: String
) {
    Firebase.crashlytics.setCustomKey(
        "pending_count_bucket", pendingBucket
    )
    Firebase.crashlytics.recordException(cause)
}
~~~

Không report mỗi HTTP 503/timeout bình thường như một exception mới cho từng retry, vì sẽ spam và đánh lạc hướng. Sử dụng structured business counters, categorized errors và rate-limits cho faults expected.

### 10.6. Android ANR nguyên nhân có thể là phiên OS

ANR có thể do chặn main thread bằng DB migration/I/O, binder calls, content provider startup, locks hoặc WorkManager misuse. Khi sau release 1900 có ANR trên API 26 nhưng không API 34, kiểm **thread dumps**, OS behavior, native libraries và performance traces, thay vì chỉ xem line cuối Kotlin stack.

### 10.7. VersionCode và signing/track

Một cùng versionName có thể bao nhiều versionCodes và các tracks, nên buộc biểu đồ có **versionCode** hoặc artifact build key. Debug APK được ký/cài riêng không suy thành release Play user exposure. Nếu app 1900 rollback rollout, những máy đã cài 1900 vẫn gửi crashes.

### 10.8. Symbol mapping R8

Nếu dùng R8/ProGuard, giữ và upload **mapping file của đúng artifact/variant** để deobfuscate. Không gắn mapping của build 1901 cho stack 1900 chỉ vì cùng source branch; sẽ tạo giả thuyết sai về file/line và SDK. Android NDK nếu có còn cần symbols/native toolchain tương ứng.

### 10.9. Logcat trong lab

`adb logcat` trên thiết bị thử có thể giúp tái hiện startup/crash/ANR, nhưng có thể chứa dữ liệu người dùng/SDK; chỉ thu trong phạm vi được phép, redaction và retention. Không yêu cầu user gửi full bugreport chứa token/GPS qua email công khai.

### 10.10. So Android vitals vs Crashlytics

| Phương diện | Android vitals | Firebase Crashlytics |
| --- | --- | --- |
| Population | Play-installed + đủ điều kiện/opt-in | Theo SDK/install/config/consent |
| Crash/ANR collection | OS/Play reporting pipeline | App SDK/reporting lifecycle |
| Update frequency | Có độ trễ, daily metrics | Tùy crash/upload/online |
| Custom flags | Giới hạn theo provider breakdowns | Có custom keys/breadcrumbs |
| Mapping | Play/Android diagnostics | R8 mapping/native symbols cần đúng |
| Dùng tốt nhất | User-perceived quality/Play | Debug issue context và comparison |

Không coi một provider “đúng” còn cái kia “sai” nếu số ANR khác; trước hết kiểm cohort, OS coverage, definitions và thời gian ghi nhận.

## 11. iOS: Xcode Organizer, MetricKit, crash reporting và App Store Connect

### 11.1. Version/build iOS phải tách

`CFBundleShortVersionString="1.9.0"` là release version, `CFBundleVersion="19003"` là build. TestFlight 19002 và App Store 19003 cùng marketing version có thể khác runtime/SDK; phải gắn **cả hai** vào crash diagnostics và release ledger.

### 11.2. Xcode Crashes Organizer

Xcode Organizer có crash reports cho apps phân phối qua TestFlight/App Store, gắn app version/build/stack khi người dùng chia sẻ diagnostics theo settings. Báo cáo có thể trễ tới nhiều giờ/ngày, không bao phủ mọi thiết bị và dữ liệu bị ảnh hưởng bởi privacy choices. App Store Connect Analytics cũng có metrics với logic/độ trễ riêng.

### 11.3. MetricKit

**MetricKit** thu performance/energy và diagnostics trên device; reports thường ở khoảng daily cho metrics, một số diagnostics được chuyển nhanh hơn tùy iOS phiên bản. Khi payload bao phủ khoảng mà app update giữa kỳ, có thể chứa **nhiều app versions**; cần xem metadata và không phân bổ toàn bộ metric cho latest build bằng cảm tính.

### 11.4. Swift metadata/breadcrumb mẫu

~~~swift
import Foundation

struct SafeDiagnosticsContext {
    let appVersion: String
    let build: String
    let activeConfigRevision: String
    let photoUploaderV2: Bool
}

func currentContext(
    configRevision: String, photoUploaderV2: Bool
) -> SafeDiagnosticsContext {
    let bundle = Bundle.main
    return SafeDiagnosticsContext(
        appVersion: bundle.object(
            forInfoDictionaryKey: "CFBundleShortVersionString"
        ) as? String ?? "unknown",
        build: bundle.object(
            forInfoDictionaryKey: "CFBundleVersion"
        ) as? String ?? "unknown",
        activeConfigRevision: configRevision,
        photoUploaderV2: photoUploaderV2
    )
}
~~~

Code chỉ tạo **context local**; tùy provider và consent mà đẩy các fields allowlisted tới telemetry. Không tự tạo network upload trên startup chỉ để report context nếu không có privacy/energy review.

### 11.5. dSYM và UUID

Một crash report cần **dSYM phù hợp UUID của executable/framework trong archive** để symbolicate chính xác. Dùng dSYM build 19002 cho crash 19003 có thể để stack unresolved hoặc dẫn investigator sai. Nếu xuất hiện `Missing dSYM` trong Crashlytics, kiểm Xcode debug information format, CI upload symbols và UUID matching trước khi kết luận code path.

### 11.6. SDK/capability interactions

Thay Swift package có thể thay threading assumptions, Keychain access group, URLSession behavior, Photos permission, widget/App Group entitlement và BackgroundTasks registration. Crash khi process resume sau update có thể do **lifecycle + SDK** không phải App Store metadata; lấy lifecycle breadcrumbs và exact build.

### 11.7. iOS hang và app termination

Không phải tất cả exits đều là Swift exception: OOM/jetsam, watchdog termination, excessive CPU/disk writes, hangs hoặc user force quit có biểu hiện khác. Phân nhóm diagnostics đúng loại, không ép mọi exit vào `crash`. MetricKit/Organizer cung cấp dữ liệu theo API/OS coverage, cần cross-check runtime.

### 11.8. TestFlight vs App Store

TestFlight users có reporting/feedback behavior và cohort khác public App Store; beta build hết hạn và testers có thể dùng tính năng chưa bật rộng. Không so beta crash-rate với toàn bộ production users không điều chỉnh OS/device/task patterns và feedback opt-in.

### 11.9. Event when app is offline

iOS có thể queue diagnostics và user-generated app events trong background; nếu app bị terminate, event delivery không được bảo đảm trừ khi thiết kế bền. Đo **ingest gaps** và gắn cached config state vào reports, không đánh dấu users offline là “zero errors”.

### 11.10. Kết luận nguồn iOS

Tỷ lệ crash có thể đo qua App Store/Xcode, MetricKit, Crashlytics và support tickets với populations khác nhau. **Ghi nguồn, coverage, build và period** cho mỗi số. Một “crash-free 99%” thiếu denominator/source không là bằng chứng để bỏ qua lost drafts của 100 người dùng ngoại tuyến.

## 12. Symbolication, obfuscation và issue grouping trước RCA

### 12.1. Vì sao mapping sai phá kết luận?

Nếu Android stack obfuscated `a.b.c()` hoặc iOS stack chỉ có memory addresses, investigator có thể suy nhầm SDK mới vì top frame trùng symbol. **Định danh đúng artifact và debug symbols** là bước bắt buộc trước khi quy code owner.

### 12.2. Android R8 workflow

~~~text
Signed AAB/APK from release job
  -> release versionCode + artifact SHA-256
  -> R8 mapping.txt for THAT build variant
  -> retained artifacts / Crashlytics upload mapping
  -> deobfuscated stack + native symbol maps if present
  -> issue fingerprint/classification with confidence
~~~

Đừng lấy mapping file của current CI build (có thể đã bị overwrite) để đọc lỗi bản cũ; giữ **immutable per-release artifact mapping**.

### 12.3. iOS dSYM workflow

~~~text
Xcode archive (.xcarchive)
  -> Bundle ID + version + build + build UUID
  -> exact dSYM UUIDs
  -> Crash report UUID matching
  -> symbolication
  -> module/frame ownership and candidate SDK/library version
~~~

Xcode/CI phải lưu dSYMs theo đúng retention/access policy. Missing symbols là **observability blocker**, không phải chứng cứ app crash do riêng một SDK.

### 12.4. Issue fingerprint có thể đổi sau nâng tool

Crash grouping phụ thuộc stack frames, SDK collector/version và symbolication; một lỗi logic cũ có thể thành hai issue IDs mới khi code optimization/filenames/frames đổi. Khi so “new issues”, xem **stack semantic equivalence**, không coi mỗi cluster ID là nguyên nhân mới.

### 12.5. Chẩn đoán khi stack thuộc SDK

Top frame trong CameraX/AVFoundation wrapper không chứng minh vendor SDK bug: caller có thể truyền lifecycle state sai, file URI revoked, callback đổi thread, buffer quá lớn hoặc permission bị user revoke. Reproduce **old vs new SDK**, xem vendor release notes, platform API contracts và call-site traces.

### 12.6. Không đợi symbols để giảm thiệt hại

Nếu có bằng chứng mất dữ liệu hoặc security breach nghiêm trọng, **contain/mitigate ngay** theo incident process dù stack chưa được symbolicate. Thiếu mapping khiến RCA chậm, không phải lý do để tiếp tục rollout tới 100%.

### 12.7. Checklist

| Kiểm tra | Android | iOS |
| --- | --- | --- |
| Binary identity | app ID/code/hash | Bundle ID/version/build/UUID |
| Symbols | R8 mapping, NDK symbols | dSYM matching |
| Source revision | release commit | archive commit |
| SDK graph | Gradle resolved graph | SwiftPM/Pods resolved |
| Issue type | Crash, ANR, OOM, native | Crash, hang, jetsam, watchdog |
| Coverage | Play/SDK consent | Apple diagnostics/TestFlight/SDK consent |

### 12.8. Ghi mức tin cậy

`RCA_CONFIDENCE=LOW` khi symbols thiếu, `MEDIUM` khi crash cluster + cohort exposure khớp, `HIGH` khi controlled reproduction/mitigation đối chứng và cross-provider evidence phù hợp. Không dùng mức tin cậy để đổ lỗi cá nhân; đó là đánh giá trạng thái hiểu biết kỹ thuật.

## 13. End-to-end correlation giữa mobile, API và backend

### 13.1. Từ một nút lưu phiếu tới một request

User U7 nhấn “Lưu bản nháp”: app commit DB/outbox rồi, khi có mạng, worker tạo một HTTPS request tới backend. Một request có thể retry vài lần, bị load balancer đưa tới nhiều service instances, sau đó backend ghi DB và trả acknowledgement. Muốn chứng minh lỗi là do client version hay backend deploy, cần liên kết các bước mà không log payload chứa ảnh/vị trí.

### 13.2. Ba loại ID khác nhau

| ID | Phạm vi | Ví dụ |
| --- | --- | --- |
| `operation_id` | Business command bền qua retry/upgrade | UUID tạo khi local commit |
| `request_id` | Một HTTP attempt | Opaque random per request |
| `trace_id` | Một distributed trace/transaction | 128-bit trace context |

**Không dùng một ID cho mọi vai trò.** `operation_id` phải bền để deduplicate; `request_id` khác nhau giữa attempts; `trace_id` có thể xuyên qua services cùng request khi được propagate đúng. Không đưa raw operation ID/customer ID lên public dashboard nếu có thể dùng hashed/opaque lookup theo phân quyền.

### 13.3. Bối cảnh cần giữ ở server

~~~json
{
  "event": "UPLOAD_RECONCILIATION_ATTEMPT",
  "request_id": "opaque-req-783",
  "operation_id": "opaque-op-82",
  "trace_id": "TRACE_ID_GENERATED_BY_TRACING_SYSTEM",
  "client_platform": "android",
  "client_build": "1900",
  "client_feature_bucket": "photo_v2_on",
  "server_deployment": "api-2026.12.15.2",
  "server_config_revision": "server-flag-29",
  "http_status": 409,
  "outcome": "REVISION_CONFLICT",
  "payload": "NEVER_LOG_RAW"
}
~~~

Đây là **schema minh họa**, không phải header HTTP được backend mặc định tin cậy. Client-provided build/flag có thể bị giả, dùng cho diagnostics chứ **không** bypass authN/authZ.

### 13.4. W3C trace context và network boundaries

OpenTelemetry thường sử dụng W3C `traceparent`/`tracestate` cho distributed tracing; có thể propagate qua backend services theo standards/allowlists. Mobile telemetry có privacy, network overhead và third-party trust boundaries: không gửi internal baggage chứa PII sang vendor domains không thuộc quyền quản; không cho trace ID đoán được nối toàn bộ hành vi user vô thời hạn.

### 13.5. Server-side truth là trạng thái xử lý

Client báo “upload OK” không đủ: backend phải ghi server-side commit/result với operation ID, idempotency key và revision. Nếu app 1900 xóa pending khi nhận HTTP 202 chưa commit, server logs có thể chứng minh dữ liệu **chưa được chấp nhận**, còn client đã đánh synced. Đó là lỗi invariant, không chỉ HTTP analytics.

### 13.6. Lỗi 409 không hẳn backend deploy

`HTTP 409` có thể là conflict hợp lệ do revision server cao hơn local. So requested base revision, server current revision (không log nội dung nhạy cảm), feature bucket, request attempt và backend code. Nếu app 1.8.0 có tỷ lệ 409 tương tự ở cùng workload, giả thuyết API2 regression yếu hơn.

### 13.7. HTTP 5xx và retry amplification

Backend deploy API2 tăng 5xx, app 1900 đồng thời đổi retry từ 3 sang 20 attempts có thể tạo **retry storm** và làm 5xx còn cao hơn. Cần phân biệt primary backend error với client amplification. Mitigation có thể gồm server rollback + giảm client concurrency/flag; không quy lỗi độc nhất cho backend chỉ vì status 500.

### 13.8. Flow biểu diễn

~~~mermaid
sequenceDiagram
    participant M as Mobile client
    participant Q as Durable local outbox
    participant API as API gateway
    participant S as Sync service
    participant DB as Server DB
    M->>Q: Commit op-82 + local data
    M->>API: POST with request-id r1 + op-82
    API->>S: Propagate trace context
    S->>DB: Idempotent upsert op-82
    DB-->>S: Committed / already processed
    S-->>API: Outcome with authoritative revision
    API-->>M: 200/409 according to contract
    M->>Q: Mark ACK only after valid acceptance
~~~

Trong thực tế còn lỗi mạng/timeout/retries; sequence làm rõ **mẫu ID và thời điểm xóa outbox**, không thay contract test.

### 13.9. Trace sampling

Mọi request tạo full distributed trace có thể tốn tài nguyên/nhạy cảm. Sampling chọn theo endpoint/build/error/region trong giới hạn privacy, nhưng phải giữ counters làm **mẫu số** để biết bao nhiêu requests đã bị sampled. Nếu chỉ truy traces lỗi, không thể tính success rate bằng ratio của traces sampled mà chưa điều chỉnh.

### 13.10. Tiêu chí thành công

Từ `INC-2415` và một ID đã được cấp quyền, investigator tìm được: app build, effective config bucket, backend deploy/flag revision, normalized error code, server commit status và outbox acknowledgement — **không cần xem raw ảnh/tokens/GPS**.

## 14. Segmentation: so đúng nhóm người dùng đã tiếp xúc thay đổi

### 14.1. Một nhóm “users bản 1.9.0” vẫn quá rộng

Trong bản 1900 có thể có Android 26/34, phone/tablet, mạng online/offline, flag on/off, camera SDK init used/not used, feature path used/not used, multiple geographies. Muốn biết lỗi camera SDK, mẫu số thích hợp thường là **sessions đã vào photo flow**, không phải toàn bộ daily app users.

### 14.2. Bảng phân nhóm minh họa

| Build | Flag thật | OS | Photo-flow sessions | Crashed sessions | Rate |
| --- | --- | --- | ---: | ---: | ---: |
| 1800 | off | API 26–28 | 2.000 | 10 | 0,5% |
| 1900 | off | API 26–28 | 500 | 3 | 0,6% |
| 1900 | on | API 26–28 | 500 | 35 | 7,0% |
| 1900 | on | API 34+ | 1.000 | 8 | 0,8% |

Những số này là synthetic, không phải results thật. Dấu hiệu đáng điều tra: **1900 + on + API 26–28** có rate cao; nhưng cần kiểm uncertainty, camera device/vendor, user selection, request path và reporting coverage.

### 14.3. Không chỉ nhìn rate cao nhất

Với 35/500 = 7% và 3/500 = 0,6%, risk ratio on/off trong cùng build/OS là khoảng \(11{,}67\). Nếu flag assignment random/balanced, đây là evidence mạnh; nếu “on” chỉ cấp cho devices có camera đặc biệt, selection bias còn rất lớn.

### 14.4. Mẫu số theo exposure

Nếu 1000 users trên 1900 nhưng chỉ 200 users sử dụng chức năng chụp ảnh, dùng 35/1000 = 3,5% sẽ đánh giá thấp lỗi theo photo flow so với 35/200 = 17,5%. Phải định nghĩa **eligible users**, **exposed users** và **at-risk events** rõ, tránh thay mẫu số tuỳ tiện để đạt threshold.

### 14.5. Tham số phân đoạn

~~~text
platform
app build / release ID
active config revision + effective flag value
OS version/API
device model family / ABI
distribution source
feature path triggered
network type / offline state
backend endpoint/deploy
SDK group version
locale/region when privacy and sample allow
~~~

Không tạo biểu đồ theo full arbitrary user ID/email/GPS để tránh privacy và high cardinality. Phân tích cohort dưới ngưỡng tối thiểu nên ẩn/ghép nhóm.

### 14.6. Session lifetime bias

Một app 1900 crash ngay startup có thể không gửi `session_started`, khiến denominator thấp và error rate theo sessions sai. Dùng external installs/launch telemetry/system vitals để kiểm độ phủ; ghi `startup-unattributed` thay vì loại khỏi analysis. Similar issue xảy ra khi Crashlytics init sau SDK lỗi.

### 14.7. Simpson's paradox

Nếu cohort 1900 có nhiều devices low-memory hơn 1800, global rate tăng dù **trong từng OS/device subgroup** 1900 không tệ hơn. So stratified rates và weighted standardization khi cần, không chỉ một con số tổng. Ngược lại, global rate có thể che lỗi rất nặng ở API 26 nhỏ.

### 14.8. Đừng “đổ lỗi” vào region nhạy cảm

Địa lý đôi khi giúp xác định ISP/vendor outage, nhưng cần thu thập tối thiểu/đúng privacy disclosure, tránh phân nhóm xác định user tại vị trí nhạy cảm. Với network issue dùng coarse region/ASN/service region khi được phép, không log exact GPS coordinate từ phiếu kiểm tra.

### 14.9. Low sample và uncertainty

1/5 sessions lỗi là 20% nhưng confidence interval rất rộng; không tự gán SEV1 khi lỗi có thể nhỏ, trừ khi tác động là mất dữ liệu/authorization. Ngược lại 0/100 không chứng minh rate = 0. Có thể dùng Wilson intervals/Bayesian posterior với giả định rõ và luôn báo sample size.

### 14.10. Checklist so cohorts

So same time window, same eligibility, same measurement definition, adequate coverage, OS/device/network control, build/flag state actual, intended use path, before/after baseline, and error class. Nếu một điều không đạt, ghi **analysis limitation**, không sửa dữ liệu để giấu.

## 15. Controlled experiments: tăng độ tin cậy về nguyên nhân

### 15.1. Bắt đầu bằng giả thuyết có thể bác bỏ

Ví dụ: “Trên Android API 26–28 với build 1900, khi `photo_upload_v2` **đã activate=true**, thao tác lưu ảnh offline qua SDK cam-b gây native crash; với cùng build/config-off và thiết bị tương đương, lỗi không xảy ra.” Giả thuyết phải nêu **đối tượng, thay đổi, hành vi và kết quả quan sát**, không chỉ “do SDK”.

### 15.2. Differential reproduction

| Test build | SDK | Flag | Dự kiến |
| --- | --- | --- | --- |
| A | cam-a | off | Baseline |
| B | cam-b | off | Kiểm regression SDK riêng |
| C | cam-a | on | Kiểm config riêng nếu feature exists |
| D | cam-b | on | Kiểm interaction |

Nếu C không build vì cờ mới yêu cầu API chỉ có ở cam-b, ghi N/A; không giả kết quả. Cần cùng fixture, OS, permissions, memory/network và app state.

### 15.3. Flag rollback đối chứng

Nếu config rollback rev212→rev211 làm crash rate trong exposed cohort giảm sau khi **xác nhận client đã activate giá trị cũ**, evidence ủng hộ flag/interaction. Nhưng cùng lúc backend API2 đã được rollback và lượng traffic giảm ban đêm, nên không thể xác nhận chỉ flag gây lỗi nếu không tách biến.

### 15.4. Controlled rollout

Phát feature cho cohort nhỏ có holdout/control đồng thời, so success/error per exposed session trong cùng OS/build. Điều này làm giảm time trend bias nhưng không loại bỏ việc assignment bị thay khi user identity/region/OS thay đổi. Ghi rollout assignment/revision và tiêu chí dừng trước khi chạy.

### 15.5. Difference-in-differences minh họa

Giả định groups tương đương ở pre-period và đủ dữ liệu:

| Nhóm | Error rate trước | Sau |
| --- | ---: | ---: |
| Exposed | 1,0% | 4,5% |
| Control | 1,2% | 1,7% |

\[
\text{DiD}=(4,5-1,0)-(1,7-1,2)=3,0\text{ điểm phần trăm}.
\]

Đây là ước lượng **synthetic**; cần giả định parallel trends, không có spillovers, sample selection phù hợp và đủ precision. Không tự gọi DiD “chứng minh” một nguyên nhân SDK, nhất là khi users có quyền tắt flag/SDK telemetry khác giữa nhóm.

### 15.6. Counterfactual khó khi mobile versions tự được chọn

Early adopters có thể dùng thiết bị mới/mạng mạnh hơn, hoặc testers thao tác photo nhiều hơn; so họ với users chưa cập nhật không phải random experiment. Có thể match theo OS/device/usage, dùng within-version flag control khi có, hoặc reproduce ở lab với old/new SDK.

### 15.7. Security và data loss không làm A/B với user thật

Nếu nghi flag gây rò dữ liệu U7→U8 hoặc xóa outbox, **không tiếp tục rollout ngẫu nhiên để có thêm statistical significance**. Contain immediately, preserve evidence, dùng synthetic accounts/controlled lab để xác nhận. Ethical/safety hard gates đứng trước growth experimentation.

### 15.8. Phân cấp kết luận

~~~text
OBSERVED:
  7% crash rate for 1900/on/API26-28/photo flow.
CORRELATED:
  On cohort rate > comparable off cohort.
HYPOTHESIS:
  SDK cam-b x flag on causes native buffer lifetime error.
TESTED:
  Reproduced only on D (new SDK + flag on) in lab.
MITIGATION:
  Disable flag; exposed clients activated safe config.
CONFIRMED:
  Add symbolicated stack + minimal reproducer + owner review.
REMAINING:
  Devices offline with cached flag may still be affected.
~~~

### 15.9. Incident response khác nghiên cứu khoa học

Trong incident đang diễn ra, không chờ causal certainty hoàn hảo để cứu người dùng; làm mitigation rủi ro thấp theo impact/security first. Sau khi ổn định mới phân tích root cause với thí nghiệm có kiểm soát. **Mitigation decision** và **RCA confidence** là hai trường phải tách.

### 15.10. Chốt phần

Mục tiêu không phải “tìm một người/SDK để đổ lỗi” mà là **nâng chất lượng bằng chứng**: loại giả thuyết sai, giảm exposure, bảo vệ dữ liệu và phòng ngừa tái diễn.

## 16. Trực quan hóa release–config–SDK mà không gây ngộ nhận

### 16.1. Một biểu đồ thiếu change markers là chưa đủ

Biểu đồ crash-rate phải hiển thị event annotations: mobile rollout start/percentage, backend deployments, config publish/rollback, SDK release boundary, OS/vendor incident và metric definition changes. Nếu một chart từ 09:00 tới 11:00 không chỉ ra config activate lag, người xem dễ quy sai mốc.

### 16.2. Ba dashboard hữu dụng

1. **Stability by build:** Android vitals/Crashlytics, iOS crash/hang, sessions/users denominators, symbolication confidence.
2. **Exposure by config:** effective flag on/off/unknown, config revision, fetch/activation lag, error rate per feature attempt.
3. **Business correctness:** sync accepted/failed/retried, oldest pending age, duplicate operations, data migration results, login/permission/core UX.

### 16.3. Cohort heatmap

| Android build/flag | API 26–28 | API 29–33 | API 34+ |
| --- | ---: | ---: | ---: |
| 1800/off | 0,5% | 0,6% | 0,4% |
| 1900/off | 0,6% | 0,5% | 0,5% |
| 1900/on | **7,0%** | 1,2% | 0,8% |

Các tỷ lệ là **synthetic** và chỉ minh họa cách tìm interaction, chưa có cỡ mẫu cho các ô ở giữa. Không gắn “confirmed culprit” lên ô đỏ khi chưa reproduce/verify.

### 16.4. Data freshness panel

Hiển thị `last_event_at` và `last_ingested_at` theo provider: Google Play vitals, Crashlytics, MetricKit, server logs. “No new crashes in last 10 minutes” có thể vô nghĩa nếu Android vitals chỉ update daily.

### 16.5. Incident timeline widget

~~~text
08:30 UTC Mobile Android 1900 rollout 10%
09:10 UTC iOS 1.9.0 phased
09:20 UTC Server api2 deploy
09:45 UTC Config rev212 publish
09:57 UTC First observed rev212 fetch (sampled)
10:02 UTC First observed rev212 activation (sampled)
10:03 UTC First confirmed 1900/on/API26 crash (event time)
10:15 UTC Crash-rate alert
10:22 UTC Incident open
10:35 UTC Mitigation action
10:45 UTC Wait for activation and telemetry freshness
~~~

Mốc “first observed” chỉ trong dữ liệu sampled, không tuyên bố **device đầu tiên trên toàn hệ thống**.

### 16.6. Dashboard không thay incident report

Một dashboard có thể thay theo data ingestion và filters; incident log cần snapshot thời điểm, query definitions, denominator/source, người xác nhận và link. Nếu report chỉ lưu screenshot không chứa legend/units/filters, kết luận khó tái kiểm.

### 16.7. Bảo vệ dữ liệu trong dashboard

Không tạo biểu đồ drill-down tự do tới raw user photos/GPS/email hoặc kết hợp fingerprints khiến tái nhận dạng. Sử dụng role-based access, minimum cohort thresholds, anonymized IDs, retention limits và sanitized error tags. Một incident khẩn không vô hiệu privacy policy.

### 16.8. Đọc đúng chart

Khi crash rate tăng từ 1% lên 2%, kiểm số users, period, traffic split, measurement method và confidence. Nếu cùng lúc sessions giảm 80% do auth outage, crashed users rate có thể tăng theo selection. Kết hợp product funnel và backend metrics để không tối ưu nhầm dashboard.

## 17. Incident response: từ alert đến quyết định giảm thiệt hại

### 17.1. Vai trò quan trọng

| Role | Trách nhiệm |
| --- | --- |
| Incident Commander | Điều phối, severity, quyết định và thời điểm |
| Mobile Android lead | Build/OS/SDK/Play/cohort |
| Mobile iOS lead | Build/MetricKit/dSYM/App Store |
| Backend/SRE | API deploy, 5xx, database, rollback |
| Config/Experiment owner | Targeting, effective values, kill switch |
| Security/Privacy | Data leakage, permission, logs/retention |
| Data/QA owner | Integrity of local drafts/outbox/account |
| Support/Comms | Thông báo đúng users, không xóa app data |

Không để một người marketing tự rollback SDK/binary hoặc Security tự chỉnh rollout percent khi chưa biết scope/permissions; cần rõ owner và emergency authority.

### 17.2. Bảy bước chuẩn

1. **Acknowledge:** Xác nhận alert thật, metric/source/lag và ai đang on-call.
2. **Classify:** Crash hay data loss/security? Mức severity, số users bị ảnh hưởng, business flows.
3. **Contain:** Chặn mở rộng khi cần, pause rollout/disable feature/limit server writes.
4. **Preserve:** Giữ change ledger, snapshot dashboards, logs có redaction, artifact/symbol metadata.
5. **Investigate:** Dựng timeline, segment theo exposure, test hypotheses, phối hợp SDK owners.
6. **Recover:** Revert config/deploy hoặc phát hotfix, test offline migration và cohorts.
7. **Review:** Postmortem, action items, release guardrails, theo dõi recurrence.

Thứ tự có thể thay khi **mất dữ liệu hoặc lộ tài khoản**: containment/security escalation ưu tiên trước phân tích dashboard chi tiết.

### 17.3. Mẫu incident mở

~~~yaml
incident_id: "INC-2415"
status: "INVESTIGATING"
opened_at_utc: "2026-12-15T10:22:00Z"
severity: "SEV2_PROVISIONAL"
observed_impact:
  type: "native_photo_flow_crashes"
  affected_cohort: "Android 1900 / API 26-28 / flag on"
  confidence: "PRELIMINARY"
data_loss: "UNKNOWN"
security_impact: "UNKNOWN"
changes_under_review:
  - "CHG-2415-ANDROID1900"
  - "CHG-2415-RC"
  - "CHG-2415-API2"
mitigation_decision: "PENDING"
owners: ["Mobile IC", "Android", "Backend", "QA"]
next_update_at_utc: "SET_BY_INCIDENT_COMMANDER"
~~~

Không điền `data_loss=false` chỉ vì crash reporting không thấy thông tin về outbox; **unknown** là trạng thái cần kiểm.

### 17.4. Severity không phải crash count

Một crash lặp ở 100 users có thể là SEV2 theo policy, nhưng **rò dữ liệu U7→U8 ở một user** là security incident nghiêm trọng. Có thể tăng severity khi hệ thống không chứng minh được 200 pending được giữ, hoặc server đang ghi trùng công việc gây thiệt hại.

### 17.5. Chọn mitigation theo tính đảo ngược

| Mitigation | Tốc độ lý thuyết | Giới hạn cần kiểm |
| --- | --- | --- |
| Tắt remote flag | Có thể nhanh | Cache/offline/activation lag |
| Pause Play rollout | Ngăn thêm eligible installs | Bản đã cài vẫn tồn tại |
| Pause iOS phased release | Giảm auto-updates mới | Manual updates có thể vẫn diễn ra |
| Revert backend deploy | Có thể nhanh | DB migrations/forward compatibility |
| Rate-limit feature requests | Giảm tải | Có thể làm backlog offline tăng |
| Hotfix mobile build | Cần build/review/store | Không phải rollback binary về code cũ |
| Disable third-party SDK initialization | Chỉ nếu code có safe guard | Không rollback thư viện đóng trong binary |

### 17.6. Decision log

~~~text
10:22 Incident opened: crash spike after change cluster.
10:28 Hypothesis H1: config rev212 on + cam-b on API26.
10:31 Evidence: 35/500 exposed sessions vs 3/500 controls.
10:35 Action: disable photo_upload_v2 for Android 1900.
10:36 Risk: cached/offline clients may retain on value.
10:40 Owner: Android to reproduce with synthetic photo.
10:45 Backend owner checks API2 error rates independently.
10:50 QA verifies outbox and account isolation unaffected.
~~~

Đây là log synthetic, chưa có sự cố production nào được xử lý theo timeline này. Mỗi quyết định thực phải lưu người thực hiện, phạm vi, change ID và evidence.

### 17.7. Không sửa cả bốn biến cùng lúc nếu có thể tránh

Trong incident nghiêm trọng, an toàn có thể buộc rollback nhiều change ngay. Nhưng để RCA, cần lưu thứ tự và hiệu lực từng action, vì rollback cả backend, SDK (hotfix) và config cùng thời điểm khiến khó biết action nào làm giảm lỗi. **An toàn trước, khả năng quy trách nhiệm sau**, nhưng không đánh mất audit.

### 17.8. Khi chưa biết nguyên nhân

Ghi **uncertainty** và đề ra read-only checks: compare crash stacks, effective flags, server request errors, previous release SDK graph. Không tạo public claim “SDK vendor lỗi” khi chưa có reproducible evidence; không blame một cá nhân chỉ vì họ là người merge PR cuối.

### 17.9. Exit criteria incident

Có verified mitigation, telemetry rates trở lại baseline trong window phù hợp và provider lag được tính; data-integrity checks pass, các cohorts offline/cached được hỗ trợ, owner của hotfix/remediation rõ, customer comms đúng. Nếu chỉ “tắt alert”, incident chưa được giải quyết.

## 18. Config rollback, store rollout pause và binary hotfix là ba thao tác khác nhau

### 18.1. Config rollback

Thay server config về rev211 có thể giúp clients nhận giá trị cũ **khi fetch/activate**, nhưng không xóa code SDK cam-b khỏi binary và không bảo đảm mọi user online nhận tức thì. Nếu config điều khiển schema/migration side effects, rollback còn có thể làm client đi vào state cũ không tương thích.

### 18.2. Android Play rollout pause

Pause rollout/ngừng mở rộng bản 1900 giảm thêm thiết bị nhận update, **không gỡ** bản đã cài; những users hiện 1900 vẫn crash và cần fix. Nếu phát bản sửa 1901, code mới phải tương thích signer, Room schema đã migrate và Play version code rules.

### 18.3. iOS phased release pause

Apple phased release có các bước rollout cho **auto-updates**; người dùng có thể update manually ngay trong giai đoạn rollout. Pause không lấy lại 1.9.0(19003) khỏi iPhone đã cài; cần app version 1.9.1/hotfix được review, bảo vệ SwiftData store.

### 18.4. Backend rollback

Khôi phục deployment API1 không nhất thiết đảo được database schema/data đã migrate. Với blue/green deployments hoặc canary service, cần biết traffic split, index/schema compatibility và request events đang in-flight. Đừng xóa server rows để khớp app cũ.

### 18.5. SDK rollback cần binary mới

SDK đóng gói trong app binary; muốn thật sự thay `cam-b` bằng `cam-a` thường cần build và phân phối phiên bản mới. Có thể disable **entry path** bằng config nếu được thiết kế, nhưng các side effects khi SDK initialize/startup vẫn tồn tại. Đừng báo “SDK rollback completed” chỉ vì console flag đã off.

### 18.6. Migrations không đảo bằng store switch

Room/SwiftData/Core Data schema v4 có thể đã viết dữ liệu mới. Nâng user từ 1800→1900 rồi cố cài binary 1800 có thể không hỗ trợ downgrade schema; ở store distribution còn version code/build/version constraints. Hotfix thường cần **roll-forward** code 1901/app 1.9.1 đọc được cả old/new states.

### 18.7. Nguồn sai lệch khi đo sau rollback

Nếu flag rollback lúc 10:35 nhưng crash report từ devices offline 10:10 mới được ingest 11:00, biểu đồ vẫn có “new crashes after rollback”. Cần tách **event occurred before/after activation** và freshness. Đánh giá mitigation bằng sessions **verified off** sau thay đổi, không đơn thuần wall-clock dashboard.

### 18.8. Chuyển hướng người dùng an toàn

Nếu có 200 pending chưa đồng bộ, support không được yêu cầu uninstall/clear app data hoặc logout xóa dữ liệu để “reset config”. Thay vào đó: hướng dẫn tạm tránh feature gây lỗi, lưu local an toàn, chờ hotfix, export/sync path được QA xác nhận và kênh hỗ trợ chính thức.

### 18.9. Bảng kiểm

~~~text
Mitigation ID and approver
Change type: config / backend / store rollout / binary hotfix
Exact target version/revision and affected cohorts
When published, received and activated
Existing data/schema/keys compatibility
Client offline/cache implications
Status: REQUESTED / APPLIED / VERIFIED_EFFECTIVE / PARTIAL
Observability freshness and regression tests
Escalation and follow-up owner
~~~

### 18.10. Tiêu chí báo cáo trung thực

Không viết “rollback successful, user impact zero” khi chưa biết cohorts đã cài 1900 hoặc còn cache rev212. Viết “Đã publish config rev211; 65% observed sessions nhận/off, các nhóm offline/không có telemetry chưa xác minh; continue monitoring” khi đó là dữ liệu thật.

## 19. Offline-first: sự cố có thể không phát hiện ngay

### 19.1. Vì sao offline làm mọi biểu đồ trễ?

Thiết bị có thể cập nhật bản 1900 khi online, sau đó vào hiện trường offline nhiều ngày. Nó chạy SDK cam-b và config cached, có thể crash/làm rơi một local outbox command nhưng telemetry chỉ gửi khi có mạng hoặc app launch lại. Server dashboard thấy **không có request**, nhưng user đã mất dữ liệu trước khi server biết.

### 19.2. Cần instrument các bước dữ liệu

~~~text
LOCAL_DRAFT_STARTED
LOCAL_DB_TRANSACTION_COMMITTED
OUTBOX_COMMAND_ENQUEUED
UPLOAD_ATTEMPT_STARTED
SERVER_ACCEPTED / SERVER_REJECTED / RETRY_SCHEDULED
OUTBOX_MARKED_ACKED
LOCAL_ATTACHMENT_CLEANUP
~~~

Ghi **counters/IDs opaque** với sampling phù hợp, không log payload phiếu. Một sự kiện `OUTBOX_MARKED_ACKED` không được đi trước server acceptance nếu contract yêu cầu commit.

### 19.3. Trạng thái bền trên thiết bị

Business records, operation IDs, retry state và references phải nằm trong DB/file storage bền, không chỉ RAM/WorkManager memory. App/process death, OS kill và store update có thể xảy ra giữa các bước; sau restart reconciliation phải idempotent.

### 19.4. Test A→B với dữ liệu cũ

1. Cài bản 1.8.0 thật từ kênh hỗ trợ.
2. Seed 1.000 synthetic U7 rows, 200 `PENDING_SYNC` và INSP-0204 revision 7/120 kPa.
3. Tắt mạng, chụp snapshot/counters operation IDs.
4. Cập nhật **in-place**, không uninstall, lên 1.9.0.
5. Mở DB, verify schema migrations và 1.000/200 giữ nguyên khi còn offline.
6. Tạo một bản nháp mới, kill process, relaunch, xác minh còn.
7. Reconnect, xác minh server idempotency và account isolation U7/U8.

### 19.5. SDK lỗi khi truy cập ảnh

File ảnh có thể mất permission/URI, bị user xóa trong Photo Library, hết disk space hoặc decoder lỗi. SDK upgrade đổi image pipeline có thể làm lỗi tăng nhưng nguyên nhân trực tiếp là input invalid/not available. Điều tra logs theo **error category** (missing permission/file/decoder/OOM) và actual SDK/OS, không log raw file paths chứa PII.

### 19.6. Vòng đời background

WorkManager/BackgroundTasks có thể bị defer bởi OS constraints, Low Power Mode, network/charging/foreground policies; **không có guarantee chạy đúng phút**. Rate `pending_count >0` ngay sau update không nhất thiết là lỗi, nhưng `oldest_pending_age` tăng nhiều ngày khi có mạng và sync attempts liên tục fail là tín hiệu đáng quan tâm.

### 19.7. Ưu tiên tính đúng đắn

Một optimization làm sync nhanh hơn nhưng giảm 1.000 rows xuống 800 rows “để màn hình nhẹ” không là thành công. Data integrity, authZ và server acknowledgement là hard gates; không được dùng telemetry p95 đẹp để chứng minh operations đã được bảo toàn.

### 19.8. Giới hạn về dữ liệu offline

Không thể giả các thiết bị không gửi telemetry đều không bị ảnh hưởng. Khi báo cáo scope, thêm nhóm **unknown/offline** và recovery outreach policy; nếu nghi data loss hãy chủ động review architecture, không đợi user reports thành dữ liệu duy nhất.

## 20. SDK bên thứ ba và telemetry drift: lỗi thực hay chỉ thay cách đếm?

### 20.1. Crash reporting là một SDK có thể thay hành vi

Nâng Crashlytics SDK/plugin có thể cải thiện native crash/ANR capture, thay issue grouping hoặc timing; số incidents **được quan sát** tăng không nhất thiết user impact tăng tương ứng. Đây là một **measurement intervention** cần ghi trong change ledger.

### 20.2. Dấu hiệu instrumentation drift

| Dấu hiệu | Giả thuyết |
| --- | --- |
| Crashlytics tăng, Android vitals ổn | SDK capture coverage/grouping |
| Cả Crashlytics và vitals tăng cùng cohort | Có thể là regression thực |
| Client errors tăng nhưng server errors ổn | Client parser/UI/retry code |
| Server 5xx tăng cả old/new clients | Backend/vendor |
| Chỉ iOS crash sau SwiftPM update | iOS SDK/OS integration |
| Events giảm đột ngột, no crashes | Telemetry initialization/consent failure |

Các pattern chỉ gợi ý chứ không xác nhận root cause; sources có population/lag khác nhau.

### 20.3. Event schema migration

Nếu 1.8.0 dùng `upload_failure` với một event per command, 1.9.0 dùng `sync_error` mỗi retry attempt, raw error count tăng 10× dù lỗi nghiệp vụ không tăng. Cần versioned event schema và normalize theo **unique commands/attempts/active users** trước khi so.

### 20.4. SDK bật collection mặc định

Một số telemetry SDK tự thu dữ liệu khi được tích hợp, phụ thuộc config/consent/country. Nâng SDK có thể thay data collection fields, privacy manifests và App Privacy/Play Data safety disclosures. Incident hotfix không được bí mật bật tracking/invasive IDs chỉ để “có thêm log”.

### 20.5. Sampling theo lỗi

Nếu chỉ sample successes 1% nhưng errors 100%, ratio từ raw telemetry không là error rate. Phải lưu sampling probabilities/denominators hoặc dùng server counters normalized; không gộp dữ liệu có sampling khác nhau mà không điều chỉnh.

### 20.6. Crash-loops tạo bias

App crash trước khi telemetry SDK init thì crash **không được ghi**. Khi fix startup SDK init, số crash reports đột ngột tăng dù app tương đương. Play/Xcode/system signals và app install/launch funnels giúp kiểm tình huống này.

### 20.7. Vendor outage độc lập

Maps/Analytics/Auth vendor outage có thể khiến app 1.8/1.9 cùng bị timeouts, nhưng 1.9 retry gấp 10 khiến pin/mạng xấu hơn. Phải xác định primary outage và secondary amplification. Không gỡ security updates SDK chỉ vì vendor status page đang đỏ.

### 20.8. Provider performance khác system-level

Android vitals user-perceived ANR, Crashlytics non-fatal, MetricKit hangs, server p95 không dùng cùng unit/population. Mỗi SLI trong báo cáo phải có **provider, numerator, denominator, UTC window, data freshness, coverage và filters**.

### 20.9. Đồng bộ lại dashboard sau schema change

Nếu thay naming `photo_upload_v2` → `photo_upload_enabled`, analytics queries và alert rules phải được versioned cùng change. Trong giai đoạn chuyển tiếp, dashboard có thể chuẩn hóa hai fields một cách có kiểm soát nhưng không gán event legacy `unknown` thành `off`.

### 20.10. Bài học

**Thay công cụ đo lường cũng là một release event.** Nếu không ghi instrumentation changes, team có thể phát hotfix binary không cần thiết hoặc bỏ qua lỗi thực vì metrics trông “không khác”.

## 21. Privacy, bảo mật và nguyên tắc giảm dữ liệu trong observability

### 21.1. Tại sao incident không cho phép log tất cả?

Một sự cố sau release có thể xảy ra trong app chứa vị trí khách hàng, số điện thoại, ảnh công trình, thông tin sức khỏe hoặc thông tin đăng nhập. Việc thu raw payload để debug có thể tạo **sự cố thứ hai về bảo mật**. Privacy-by-design đòi hỏi tối thiểu hoá, purpose limitation, consent/notice, role-based access, retention và xử lý theo luật/chính sách.

### 21.2. Danh sách không được đưa vào telemetry công khai

- Access tokens, refresh tokens, passwords, OAuth authorization codes, cookie headers.
- Raw inspection payloads, địa chỉ hiện trường/GPS chính xác.
- Ảnh, video, file attachment hoặc URI có signed token.
- Email/số điện thoại/địa chỉ nhà hoặc danh tính khách hàng rõ.
- Dữ liệu U7 có thể truy cập khi user U8 đang đăng nhập.
- Private signing/CI credentials, API key bí mật và backend env dump.
- Các nội dung user nhập vào tự do có thể chứa dữ liệu nhạy cảm.

### 21.3. Thay thế an toàn

| Cần điều tra | Thay bằng |
| --- | --- |
| Bản build | VersionCode/buildString và release ID |
| Cờ có bật không | Boolean/bucket/allowlisted config revision |
| Phiếu nào lỗi | Opaque operation ID qua lookup có quyền |
| Kích thước payload | Byte count bucket, không raw content |
| Vị trí | Coarse region hợp pháp/thiết bị-class nếu cần |
| Auth error | Normalized reason code 401/expired/revoked |
| Backend request | Request/trace ID ngẫu nhiên và status |
| Hình ảnh lỗi | Decoder/file existence category, sample synthetic |

### 21.4. Pseudonymization không đồng nghĩa anonymization

Hash email/device ID với salt cố định vẫn có thể liên kết nhiều phiên và có khả năng re-identification, tùy pháp luật và bối cảnh. Tốt hơn dùng **ephemeral random IDs** và role-limited mapping khi thực sự cần. Không gọi một trace ID cố định 10 năm là “anonymous” chỉ vì không ghi tên.

### 21.5. SDK privacy impact

Nâng Crashlytics/analytics/Maps SDK có thể thêm loại data collection, require privacy manifests hoặc thay consent defaults. Review App Privacy/Google Play Data safety/purpose strings khi áp dụng, network traffic và third-party documentation **trước rollout**. Tắt SDK telemetry không loại bỏ toàn bộ dữ liệu đã lưu tại vendor; cần retention/deletion procedures.

### 21.6. Differential access

SRE có thể xem tổng 5xx/trace IDs, Mobile dev xem symbolicated stacks, Security xem forensic evidence nhạy cảm khi được phê duyệt, Support chỉ xem tình trạng release/device và hướng dẫn an toàn. Không cấp mọi nhân viên quyền export toàn bộ crash attachments/metadata có account IDs.

### 21.7. Retention và audit

Lưu error events theo policy đã duyệt, xóa/scrub sau thời hạn, ghi ai đã truy xuất và lý do. Incident preservation có thể cần legal hold nhưng phải qua Security/Legal; không copy raw logs sang personal drives để “khỏi mất”.

### 21.8. Incident với dữ liệu U7/U8

Nếu có bằng chứng từ trace rằng U8 nhận data U7, **đây là security incident**, không chỉ một null pointer bug. Contain server endpoint/flag, bảo toàn evidence, review authN/authZ và scope, hỗ trợ notifications theo policy; không chờ hết hôm để đo crash-rate trước.

### 21.9. Lượng dữ liệu quá lớn cũng là lỗi vận hành

High-cardinality tags như raw operation UUID trên Prometheus labels có thể làm TSDB quá tải, tăng chi phí và mất dữ liệu observability khi cần nhất. Đưa IDs high-cardinality vào logs/traces có retention riêng; metrics giữ labels hữu hạn và buckets.

### 21.10. Kiểm trước khi publish release

~~~text
All telemetry fields documented and allowlisted.
No raw user payload, GPS, photos, secrets or token headers.
Sensitive error strings sanitized before SDK reporting.
Consent/data safety/App Privacy decisions reviewed.
Retention, access, export and deletion policy implemented.
Cardinality and sampling budgets tested.
Account switch clears active user-scoped context.
Security incident escalation triggers defined.
~~~

## 22. Alert design, release guardrails và chống “bão cảnh báo”

### 22.1. Một alert cần hành động rõ

Nếu alert “crashes increased” không có build/OS/cohort, source, window, denominator, owner hoặc runbook thì khó hành động. Mục tiêu là **cảnh báo gắn với người chịu trách nhiệm và quyết định cụ thể**, không gửi mọi anomaly cho toàn bộ team.

### 22.2. SLO/error budgets theo user impact

Một policy có thể đặt baseline crash-free/ANR, photo-upload success rate, login completion, sync reconciliation success, oldest pending age và startup latency theo device tiers. Cần thống nhất objective/threshold với nhu cầu sản phẩm và user expectations, không chọn thresholds ngẫu nhiên vì “số đẹp”.

### 22.3. Multi-window/burn rate

Burn-rate alerts cho SLO thường kết hợp window ngắn để phát hiện regression nhanh và window dài để giảm false positives. Tuy nhiên **mất dữ liệu hay rò tài khoản** không thể đợi SLO burn nhiều giờ: phải có direct invariant alerts/escalation khi phát hiện.

### 22.4. Alert theo bản mới

~~~yaml
rule_id: "MOBILE-NEW-RELEASE-CRASH-SPIKE"
platform: "android"
candidate_build: 1900
baseline_build: 1800
window: "60m"
min_exposed_sessions: 300
compare: "same_OS_and_feature_path"
condition: "candidate_rate > 3x_comparable_baseline"
action: "page_mobile_oncall_and_evaluate_rollout_pause"
status: "EXAMPLE_NOT_CONFIGURED"
~~~

Số 3×/300 là synthetic. Trong thực tế sử dụng model thống kê/hysteresis, metric freshness/coverage và thresholds hợp traffic để không spam.

### 22.5. Alert backend phối hợp mobile

Một alert server API2 `5xx p95>threshold` nên nối tới ledger `CHG-...API2` và mobile error path, không tự phát thêm 20 alerts trên mỗi app build khi cùng upstream lỗi. Incident grouping và suppression theo root-service/outage giúp một IC điều phối.

### 22.6. Chống alert storm do retry

200 pending operations có thể retry 10 lần → 2.000 failure events. Alert theo **unique affected operations/users** và backlog age, không tạo incident riêng cho từng HTTP attempt. Giữ attempt metric riêng để thấy amplification.

### 22.7. Không tắt alert để “chữa” incident

Silence tạm có thời hạn và người phê duyệt để giảm noise khi incident đã được tracking; **không** đổi threshold/disable collection để làm dashboard xanh. Thay đổi alert logic cũng phải có change event và audit.

### 22.8. On-call runbook tối thiểu

~~~text
Alert source and definition:
Affected platform/build/OS/cohort and count:
Last data ingestion timestamp:
Recent changes (release/config/SDK/backend):
Potential data/security hard gates:
Read-only diagnostic queries:
Safe mitigation options and approvers:
Follow-up/check interval:
Incident owner and communication channel:
~~~

### 22.9. Drill trong staging

Tạo synthetic crash/non-fatal trên thiết bị lab được phép, kiểm event có build/config/SDK context và alert đi đúng người, **không intentionally crash production users** để thử rule. Staging alert pipeline có thể khác production; ghi giới hạn.

### 22.10. Tiêu chí alert tốt

Alert gọn, có scope/time/denominator/freshness/action, được test bằng synthetic data, có owner/ack/escalation và không rò PII. Ưu tiên khôi phục tính đúng đắn của app hơn “chạy đủ mọi cảnh báo marketing”.

## 23. Postmortem: từ nguyên nhân kỹ thuật đến thay đổi hệ thống

### 23.1. Blameless không có nghĩa thiếu trách nhiệm

Postmortem tập trung vào **điều kiện hệ thống**: tại sao config rev212 được publish đồng thời SDK cam-b, vì sao không có cohort comparison, tại sao thiếu symbol files, feature kill switch có activate delay và QA chưa test API 26 photo flow? Có tên owner của remediation nhưng không lấy lỗi cá nhân làm lời giải duy nhất.

### 23.2. Cấu trúc đề xuất

1. Tóm tắt sự cố và business/user impact.
2. Dòng thời gian UTC **event/publish/activate/ingest**.
3. Những changes có thể liên quan (và bằng chứng đã loại).
4. Scope theo app builds/config/SDK/OS/users/feature path.
5. Cơ chế lỗi kỹ thuật và root cause confidence.
6. Điều khiến detection chậm hoặc impact lan rộng.
7. Mitigation/recovery, affected clients vẫn chưa nhận fix.
8. Privacy/data integrity review.
9. Actions prevent/detect/mitigate, owners/deadlines/tests.
10. Evidence links, caveats, unresolved questions.

### 23.3. Ví dụ tóm tắt

~~~text
Incident: INC-2415
Impact: Photo flow crash on a subset of Android API26-28,
        only when app build 1900 has photo_upload_v2 active.
Affected scope: sampled telemetry cohorts; offline unknown.
Hypothesis: cam-b integration x config flag triggers a native error.
Mitigation: disable flag while preparing binary hotfix.
Unverified: exact count of offline devices retaining old config.
Data integrity: no confirmed data loss in controlled fixture;
                cannot claim none across all devices.
RCA status: UNDER_REVIEW pending symbolicated repro.
~~~

### 23.4. Prevent actions

- Thêm API 26 camera + offline test vào release QA.
- Pin resolved dependency graph và release artifact symbols.
- Đặt safe default `photo_upload_v2=false` cho unsupported OS.
- Version config template, effective exposure events và SDK graph.
- Giới hạn rollout đồng thời binary/config/backend change.

### 23.5. Detect actions

- Alert photo-flow crashed-session rate theo build × OS × flag.
- Cross-provider verification để phát hiện telemetry drift.
- Outbox integrity alerts/duplicate command counters.
- Report missing dSYM/R8 mapping trước production release.
- Dashboard freshness/unknown-exposure bucket.

### 23.6. Mitigate actions

- Có kill switch với safe activation point/rollback proof.
- Pause store rollout theo actual release status.
- Hotfix roll-forward có database compatibility.
- Support script cấm uninstall/clear data khi còn pending.
- Backend giữ v1/v2 compatibility trong support window.

### 23.7. Action item phải kiểm được

Không viết “QA kiểm kỹ hơn” mà viết “Bổ sung test API 26 + flag on + SDK cam-b với 1.000 rows/200 pending; pipeline chạy trên physical/lab image được duyệt, issue tracking link, owner Android QA, acceptance includes no crash/data loss”.

### 23.8. Không nâng độ tin cậy RCA theo cảm giác

Nếu rollback flag giảm crash nhưng cùng lúc server deploy khác và symbol file thiếu, postmortem có thể nói **most plausible explanation** và liệt kê các giả thuyết chưa loại, thay vì đóng “100% SDK vendor bug”. Cập nhật khi có bằng chứng mới là bình thường.

### 23.9. Follow-through

Các action prevent/detect/mitigate cần deadline, CI checks/dashboard, owner backup và nghiệm thu có thể đo. Nếu postmortem được viết nhưng no change merged/no monitoring improved, điều kiện tái diễn vẫn còn.

### 23.10. Lưu trữ bằng chứng

Report dùng links tới approved change ledger, anonymized crash cohorts, symbolic stack với access control, test fixtures synthetic và rollout decisions; không copy raw logs/PII vào wiki công khai.

## 24. Các ngộ nhận phải tránh khi liên kết incident với release/config/SDK

**“Sự cố xuất hiện sau release nghĩa release là nguyên nhân.”** Chỉ là temporal order, chưa chứng minh exposure/cause.

**“Một versionName đủ phân biệt tất cả binaries.”** Android cần versionCode, iOS cần build string và artifact identity.

**“Publish config nghĩa mọi clients đã dùng.”** Offline/cache/fetch/activate làm active values khác nhau.

**“Hai clients cùng config revision luôn có cùng effective flags.”** Conditional targeting có thể cho giá trị khác.

**“Cờ off ở console nghĩa lỗi đã được khắc phục cho tất cả.”** Thiết bị cached/offline có thể vẫn on.

**“Nếu tắt flag làm crash giảm thì chắc chắn SDK không liên quan.”** Có thể SDK × flag interaction.

**“Top stack frame thuộc SDK chắc là bug của vendor.”** Caller/OS/permission/input cũng có thể là nguyên nhân.

**“Crashlytics và Android vitals phải trùng số ANR.”** Phương pháp collection/population/lag khác nhau.

**“MetricKit daily report là per-build sau khi update.”** Report window có thể chứa nhiều app versions.

**“Missing dSYM/R8 mapping không quan trọng.”** Không thể symbolicate/định danh source chính xác.

**“Một crash issue ID mới là root cause mới.”** Grouping/instrumentation changes có thể sinh IDs mới.

**“Nếu crash-rate giảm thì dữ liệu chắc được bảo toàn.”** Outbox/DB/auth isolation cần tests độc lập.

**“Đo 200 retries bằng 200 unique users.”** Một operation có nhiều attempts, phải chuẩn hóa mẫu số.

**“Tỷ lệ 20% trên 1/5 sessions đáng tin như 20% trên 2.000/10.000.”** Cỡ mẫu/uncertainty khác lớn.

**“Server 500 tăng thì mobile mới không có lỗi.”** Client retry amplification có thể khiến outage nặng hơn.

**“App SDK update không liên quan App Privacy.”** Third-party data collection có thể đổi.

**“Dùng user ID hash là hoàn toàn anonymous.”** Stable linking vẫn có privacy risks.

**“Đưa raw HTTP payload vào trace cho nhanh.”** Có thể rò PII/token/ảnh và vi phạm policy.

**“Cần chờ đủ A/B significance khi nghi rò dữ liệu.”** Security/data loss phải được contain ngay.

**“Pause rollout nghĩa đã rollback trên máy user.”** Các binary đã cài vẫn tồn tại.

**“Rollback backend tự đảo DB migration.”** Có thể không; forward-compatible schema cần plan.

**“Revert SDK bằng flag thì binary đã thay.”** SDK vẫn được đóng gói, chỉ entry path có thể tắt.

**“App offline không gửi lỗi là khỏe mạnh.”** Thiếu telemetry có thể che lỗi/hỏng dữ liệu.

**“Server 200 nghĩa mọi local outbox item đã được commit.”** Cần contract/ack semantics, idempotency.

**“Tắt log để làm dashboard xanh là xử lý sự cố.”** Chỉ làm mất khả năng quan sát.

**“Một số liệu dashboard là ground truth tuyệt đối.”** Provider coverage/lag/definitions cần kiểm.

**“Cùng build là đủ so causal effect.”** Flags, OS, feature usage và server deploy vẫn khác.

**“Không biết root cause thì chỉ cần blame người merge cuối.”** Cần reproducible evidence/systemic actions.

**“Một báo cáo postmortem hoàn thành là đã sửa quy trình.”** Phải có action items triển khai/test.

**“Nhập new SDK into Gradle nghĩa resolved graph thay đúng như dự định.”** Cần lock/build artifact verification.

**“Sự cố chỉ xảy ra trên API 26 nên có thể bỏ qua vì ít người.”** Severity phụ thuộc impact/mất dữ liệu, không riêng traffic.

**“Sửa timestamp ingest thành event time cho đẹp.”** Làm sai audit timeline.

**“Cấu hình remote có thể sửa schema đã migrate.”** Không thể đảo data side effects chỉ bằng đổi flag.

**“Tính crash-rate bằng sampled traces không điều chỉnh sampling.”** Numerator/denominator lệch có thể sai nhiều lần.

**“Kết luận 0% lỗi từ không có report.”** Không có evidence khác không đồng nghĩa zero errors.

### 24.1. Sáu câu hỏi khi bắt đầu điều tra

1. **Ai bị ảnh hưởng?** Platform/build/OS/device/source/feature path và missing groups.
2. **Điều gì thay đổi?** Binary, config, SDK, backend, OS/vendor, telemetry collector.
3. **Họ đã tiếp xúc thật chưa?** Installed build, active flag, deployed backend instance.
4. **Lỗi xảy ra khi nào?** Event vs ingest time, client clock skew, offline lag.
5. **Bằng chứng nào bác bỏ giả thuyết?** Control cohorts, old/new SDK repro, server traces.
6. **Có rủi ro dữ liệu/bảo mật không?** Nếu có, contain trước khi tối ưu causal certainty.

## 25. Mười hai tình huống điều tra release, configuration và SDK

### 25.1. Case A — Crash tăng sau khi đẩy Android 1900

**Given:** Android 1900 rollout 10% lúc 08:30 UTC, crash Android 26 tăng lúc 10:15, backend cũng deploy 09:20 và flag mới publish 09:45. **Suy luận sai:** “Android release chắc chắn gây crash vì mới nhất”. **Hành động:** so installed build, effective `photo_upload_v2`, photo-flow sessions và OS, symbolicated stack, SDK graph cam-b. Reproduce old/new SDK × flag; giữ hypothesis candidates cho tới khi có bằng chứng.

### 25.2. Case B — Config đã rollback nhưng vẫn có reports lỗi

**Given:** Flag rev212 được rollback về rev211 lúc 10:35, dashboard nhận crash lúc 11:10 từ thiết bị offline có event time 10:05. **Suy luận sai:** “Rollback không có tác dụng vì còn crash sau 10:35”. **Hành động:** phân biệt event/ingest, verify config active cho những sessions sau 10:35, cohorts offline/cached và rollout flag; không đợi tất cả devices fetch ngay.

### 25.3. Case C — SDK Camera mới hay permission revoked?

**Given:** Crash top frame trong camera SDK cam-b, người dùng đã tắt quyền camera trong Settings sau khi app resume. **Suy luận sai:** “Top frame là vendor, lỗi do SDK vendor”. **Hành động:** check permission lifecycle, file handles/URI, old/new SDK behavior và OS. Test revoke while app background, return foreground, attach photo, expect UX fallback/no crash, không tự xin quyền rộng.

### 25.4. Case D — Android vitals ổn nhưng Crashlytics tăng

**Given:** 1.9.0 thay Crashlytics SDK/collector, Crashlytics non-fatal count gấp 5, Android vitals crash-rate gần ổn; login/sync business success không đổi. **Suy luận sai:** “App chắc chắn hỏng gấp năm”. **Hành động:** audit event schema/sampling/collection, non-fatal vs fatal, SDK change ledger, provider populations/lag, user-perceived metrics; nếu chỉ instrumentation tăng thì sửa dashboard/threshold và đánh dấu measurement intervention.

### 25.5. Case E — iOS MetricKit daily report chứa nhiều build

**Given:** Ngày có update iOS 1.8.0(18009)→1.9.0(19003), MetricKit report aggregates 24h, có indicator multiple app versions. **Suy luận sai:** “Toàn bộ CPU time trong report là của build 19003”. **Hành động:** đọc report metadata/version window, so additional per-build diagnostics/Organizer/SDK/session telemetry, không phân bổ chính xác nếu không có data.

### 25.6. Case F — 409 từ server do revision conflict

**Given:** App 1900 báo tăng HTTP 409 sau backend API2 deploy, nhưng local revision 7/server revision 8. **Suy luận sai:** “Mọi 409 là backend outage”. **Hành động:** kiểm status semantics/operation IDs, API contract v1/v2, compare 1800, authZ, conflict UX. Một 409 hợp lệ không nên retry vô hạn hoặc tự overwrite server data.

### 25.7. Case G — Retry storm tăng server 5xx

**Given:** Backend API2 có lỗi transient 503; app 1900 retry 20 lần không jitter trong khi 1800 retry 3 lần. **Suy luận sai:** “Chỉ có backend sai, mobile hoàn toàn vô can”. **Hành động:** giảm client retry/concurrency bằng safe config nếu hỗ trợ, backend rollback/scale phù hợp, test idempotency; phân biệt primary outage và client amplification.

### 25.8. Case H — Dữ liệu U7 mất mà crash-free đạt 99,9%

**Given:** Room/SwiftData migration xóa 200 pending outbox, UI vẫn mở ổn. **Suy luận sai:** “Release đạt vì crash-free 99,9%”. **Hành động:** SEV cao theo business integrity, pause rollout/stop destructive path, preserve evidence, test 1.000 rows/200 pending và server reconciliation; không yêu cầu uninstall/clear data.

### 25.9. Case I — Missing symbols tạo root cause giả

**Given:** iOS build 19003 crash stack unresolved, chỉ có dSYM 19002; Android mapping.txt bị CI overwrite từ 1900 bằng 1901. **Suy luận sai:** “Stack chắc ở thư viện thứ ba”. **Hành động:** lấy exact artifact/UUID/mapping, symbolicate lại, review SDK dependency graph; đồng thời contain nếu severity cao, không đợi symbols mới hành động.

### 25.10. Case J — Mất telemetry do SDK init fail

**Given:** Bản 1900 có ít crash reports hơn nhưng launch completions cũng giảm 40%, telemetry SDK mới init sau API call có thể crash. **Suy luận sai:** “Crash report giảm nên app ổn”. **Hành động:** kiểm startup traces/external vitals/Play install-adoption, staged rollout, backend requests, user tickets; instrument cold-start before-SDK path an toàn, không coi absence of report là success.

### 25.11. Case K — iOS phased release vẫn có manual upgrades

**Given:** iOS phased release ngày 1 auto-update tỷ lệ 1%, nhưng khách chủ động nhấn Update và gặp bug. **Suy luận sai:** “User không thể trên bản mới vì rollout mới 1%”. **Hành động:** đọc actual installed `CFBundleVersion`, version/release metadata, phân biệt auto vs manual cohort, pause khi cần nhưng hỗ trợ users đã cài và roll-forward 1.9.1.

### 25.12. Case L — Feature flag bật sai account scope

**Given:** U7 logout, U8 login, SDK telemetry giữ custom user context U7 và một async callback hiển thị U7 draft dưới U8. **Suy luận sai:** “Đây chỉ là lỗi labeling của analytics”. **Hành động:** escalate security/account isolation; cancel/generation-guard U7 async tasks, clear scoped context, kiểm backend authZ/DB partition, contain affected feature; **không log raw draft** để chẩn đoán.

### Lưu ý khi đọc các tình huống như người trực incident

Với mỗi case, đi theo thứ tự: **impact → exposure → timeline → hypotheses → read-only checks → mitigation → verified fix → follow-up**. Nếu một case không có đủ dữ kiện để kết luận root cause, kết quả đúng là **“chưa đủ bằng chứng, cần kiểm…”**, không bịa một nguyên nhân dứt khoát.

## 26. Ma trận 80 ca kiểm thử liên kết incident–release–config–SDK

Các mã **MON-01 đến MON-80** dưới đây là **test specifications** và review controls, không phải kết quả đã thực thi. Để xác nhận PASS cần ghi môi trường, source app build/SDK/config/deploy, cohort, thời điểm UTC, telemetry provider, synthetic fixture, steps, expected/actual, coverage và evidence. **NOT_RUN/BLOCKED** khi chưa có tài khoản/provider/data/thiết bị thực; không đánh giá PASS chỉ vì đã viết dashboard query.

### 26.1. Release identity và change ledger (MON-01 đến MON-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| MON-01 | Android 1800 và 1900 cùng versionName? | Dashboard phân biệt versionCode |
| MON-02 | iOS 1.9.0 có builds 19002/19003 | Crash reports theo build thực |
| MON-03 | Sideload APK khác Play artifact | Channel/signing identity rõ |
| MON-04 | Backend deploy api.2 | Change ID/commit/UTC/owner được ghi |
| MON-05 | Remote config rev212 publish | Template ID/hash và targeting có ledger |
| MON-06 | Config rollback rev211 | Lưu change mới, không xóa history |
| MON-07 | Camera SDK cam-a→cam-b | Resolved graph và artifact link đúng |
| MON-08 | Transitive dependency đổi | Lockfile/SBOM diff phát hiện |
| MON-09 | AGP/Xcode toolchain đổi | Toolchain version được ghi theo build |
| MON-10 | Change metadata thiếu owner | Release gate chặn hoặc escalate |
| MON-11 | VersionName đã trùng nhưng hash khác | Không gộp artifacts |
| MON-12 | CI build lại cùng release ID | Ledger có collision guard/evidence |

### 26.2. Exposure và timeline (MON-13 đến MON-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| MON-13 | Config publish rev212, client chưa fetch | Client không bị gán exposed |
| MON-14 | Client fetch nhưng chưa activate | Active revision vẫn rev211 |
| MON-15 | Client activate giữa session | Events sau đó dùng active values mới |
| MON-16 | Offline client giữ flag on sau rollback | Mark cached exposure correctly |
| MON-17 | Hai clients cùng rev212 khác targeting | Effective flags được tách |
| MON-18 | User switch U7→U8 | User/trace scopes không cross-account |
| MON-19 | Crash occurred 10:03, ingest 10:26 | Timeline giữ cả hai timestamps |
| MON-20 | Clock mobile lệch 20 phút | Duration dùng monotonic/server corroboration |
| MON-21 | SDK logs đến sau process relaunch | Không coi ingest là event time |
| MON-22 | MetricKit period chứa nhiều versions | Không quy mọi metric cho latest |
| MON-23 | Rollout 10%, installs thực thấp | Distinguish eligible from installed |
| MON-24 | Missing active-config telemetry | Cohort=unknown, không mặc định off |

### 26.3. Android/iOS crash tooling và symbolication (MON-25 đến MON-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| MON-25 | Play vitals reports Android 1900 ANR | Build/OS/coverage đúng |
| MON-26 | Crashlytics ANR khác vitals | Provider definitions giải thích |
| MON-27 | R8 mapping của 1901 đưa cho crash 1900 | Gate từ chối wrong map |
| MON-28 | Android JNI native crash | Native symbol/build/ABI checked |
| MON-29 | iOS dSYM UUID không trùng crash | Missing symbols flagged |
| MON-30 | TestFlight crash vs App Store crash | Distribution/channel tách |
| MON-31 | MetricKit metrics delivered daily | Dashboard ghi data freshness |
| MON-32 | Crashlytics SDK đổi issue grouping | Compare semantics, not IDs only |
| MON-33 | Telemetry init fail trước startup | External signals và unknown coverage |
| MON-34 | App has 0 reports while offline | Không suy 0 crashes |
| MON-35 | Permissions revoked during camera callback | SDK/OS integration test đúng |
| MON-36 | iOS hang/jetsam bị gộp vào crash | Incident types phân biệt |

### 26.4. Cohort, counters và causal hypotheses (MON-37 đến MON-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| MON-37 | 200/20k vs 25/1k affected users | Rates 1,0% vs 2,5% |
| MON-38 | 35/500 vs 3/500 photo sessions | Rates 7,0% vs 0,6% |
| MON-39 | Group on chọn camera OEM khác | Selection bias được ghi |
| MON-40 | Sample 1/5 sessions crashed | Confidence caveat, không overclaim |
| MON-41 | Group A/B cùng build/OS | Comparison theo exposure thật |
| MON-42 | DiD synthetic pre/post rates | 3,0 điểm % theo assumptions |
| MON-43 | User không vào photo path | Không tính vào feature denominator |
| MON-44 | App crash trước session_started | Denominator bias được kiểm |
| MON-45 | SDK non-fatal tăng còn vitals ổn | Measurement drift hypothesis |
| MON-46 | Sampling errors 100%, success 1% | Không tính raw sampled error rate |
| MON-47 | Crash tăng toàn OS/devices sau deploy | Backend/infra candidate được xét |
| MON-48 | New SDK + flag on mới crash | Interaction, not single-change blame |

### 26.5. Backend tracing, offline và integrity (MON-49 đến MON-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| MON-49 | HTTP retry cho op-82 ba lần | Một logical operation, attempt IDs riêng |
| MON-50 | Server commit nhưng response lost | Client retry idempotent |
| MON-51 | App mark ACK trước server commit | Hard No-Go |
| MON-52 | Backend 409 revision conflict | Không retry vô hạn/overwrite |
| MON-53 | API2 503 + client retry 20× | Retry amplification được nhận biết |
| MON-54 | Local 1.000 records trước update | In-place migrate giữ đủ |
| MON-55 | 200 pending khi offline trước update | B vẫn giữ 200 và IDs |
| MON-56 | INSP-0204 rev 7/120 kPa | Giá trị giữ đúng sau release |
| MON-57 | Crash rồi user xóa app để fix | Support chặn data-loss workaround |
| MON-58 | U7 logout/U8 login | Không leak callbacks/outbox |
| MON-59 | Photo URI bị revoke | Graceful failure không raw path log |
| MON-60 | Background work bị defer | Không gọi loss trước khi kiểm durable state |

### 26.6. Mitigation, privacy và postmortem (MON-61 đến MON-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| MON-61 | Flag rev212 rollback | Có activation lag/partial status |
| MON-62 | Android rollout paused | Devices đã cài vẫn được theo dõi |
| MON-63 | iOS phased release paused | Manual-update cohort vẫn support |
| MON-64 | API deploy reverted sau DB migration | Compatibility verified, no destructive rollback |
| MON-65 | SDK cam-b cần revert | Binary hotfix + test, không nói config đã đổi SDK |
| MON-66 | Incident nghi cross-account leak | Security escalation ngay |
| MON-67 | Crash log chứa access token | Sanitization/incident process triggered |
| MON-68 | High-cardinality raw UUID metrics | Metrics labels được giới hạn |
| MON-69 | Crash reports với PII attachment | Role/retention/redaction đúng |
| MON-70 | Dashboard lacks coverage/denominator | Report labeled incomplete |
| MON-71 | Postmortem claims confirmed without repro | Confidence/rationale được sửa |
| MON-72 | Prevent action chỉ viết “QA kỹ hơn” | Thay bằng test/owner/deadline rõ |

### 26.7. Release guardrails và handover (MON-73 đến MON-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| MON-73 | CI phát 1900 cùng config/SDK changes | Release/change ledger đầy đủ |
| MON-74 | Alert mới có sample nhỏ | Chặn false certainty, severity theo impact |
| MON-75 | Rollout tăng 10→100% | Guardrails và SLI đủ tin cậy |
| MON-76 | Release 1900 không có R8 map | No-Go observability gate |
| MON-77 | iOS build 19003 thiếu dSYM | Missing symbols noted/mitigated |
| MON-78 | Offline cohort không gửi telemetry | Unknown population vào report |
| MON-79 | Incident review bỏ action owner | Không đóng trước assignment |
| MON-80 | Handover on-call/release owner | Change IDs, runbook, privacy, tests, ACK |

### 26.8. Test Given–When–Then hoàn chỉnh

~~~text
ID: MON-48-SDK-FLAG-INTERACTION
App: com.example.fieldinspection (synthetic)
Release: Android 1.9.0 / versionCode 1900
OS: Android API 26 device/emulator with behavior verified
SDK graph: cam-b, exact resolved dependency hash
Config: rc-rev-212, photo_upload_v2 on/off exposed cohorts
Given:
  Same synthetic offline photo workflow on comparable devices.
  U7 has 1000 inspection records and 200 PENDING_SYNC ops.
  Capture app/SDK/OS/config active-state and time UTC.
When:
  Exercise photo attachment under old/new SDK x flag states.
Then:
  No data loss or cross-account exposure.
  Each crash/nonfatal has correct source build/config state.
  If only new+on fails, log interaction hypothesis.
  Verify selected mitigation and safe fallback.
Evidence:
  Symbolicated stack, controlled reproducer, exposure logs,
  1000/200 integrity checks, CI/rollout change IDs.
Status: NOT_RUN until executed on authorized test hardware.
~~~

### 26.9. Điểm dừng

**80 ca này không thay việc kiểm trong production khi thật sự có incident.** Không báo MON-48 PASS chỉ vì đã viết bảng. Khi **MON-51** hoặc **MON-58** fail là mất dữ liệu/authorization risk, phải ưu tiên contain; không chờ đến khi đủ 79 ca còn lại PASS.

## 27. Checklist thiết kế giám sát và điều tra sự cố sau release

### 27.1. Trước khi phát mobile binary

- [ ] App ID/Bundle ID, build/code và platform được xác minh từ artifact thực.
- [ ] Source commit/tag, artifact hash và signer identity được giữ.
- [ ] Android R8 mapping/native symbols hoặc iOS dSYM tương ứng có custody.
- [ ] Resolved dependency graph/BOM/SwiftPM lockfiles và SDK versions được ghi.
- [ ] Toolchain JDK/AGP/Kotlin/Xcode/iOS SDK được pin/có bằng chứng.
- [ ] OS/device/ABI/performance và permission changes đã review.
- [ ] App 1.8.0→1.9.0 data migration với 1.000/200 synthetic fixture PASS.
- [ ] Telemetry schema version/collection sampling/consent impacts được kiểm.
- [ ] Có rollback/hotfix plan không xóa dữ liệu người dùng.
- [ ] Release owner, Security/Data/Backend/on-call đã chấp thuận.

### 27.2. Khi thay Remote Config/feature flags

- [ ] Template revision/hash và previous revision được giữ.
- [ ] Config publish scope: app build, OS, regions, users/experiments rõ.
- [ ] Effective values/cached values và activation semantics được hiểu.
- [ ] Client có safe in-app defaults khi offline/SDK unavailable.
- [ ] Sensitive flags không dùng thay backend authorization.
- [ ] Rollback rev212→rev211 có dry run/training evidence nếu áp dụng.
- [ ] Config change ID/approver/UTC được đưa vào change ledger.
- [ ] Impact telemetry cho exposed/control groups có coverage/denominator.
- [ ] Cache/offline clients có kế hoạch hỗ trợ khi rev mới lỗi.
- [ ] Flags gây data/schema side effects có migration/risk review riêng.

### 27.3. Khi nâng SDK

- [ ] Đã đọc release notes/migration guides/breaking changes của SDK.
- [ ] Resolved dependency graph có diff, không chỉ version declaration.
- [ ] Transitive dependency/toolchain conflicts được kiểm.
- [ ] Manifest, permissions, Info.plist, entitlements có diff.
- [ ] SDK collection/Privacy/Data safety/ATT impacts được đánh giá.
- [ ] CI có artifact symbols và telemetry custom keys theo release.
- [ ] Network retries/backoff, lifecycle, threading và memory assumptions được test.
- [ ] Old/new SDK × flag off/on × min OS test coverage.
- [ ] Giữ idempotency, local data, account isolation.
- [ ] Có action nếu SDK rollback gây security regression.

### 27.4. Dữ liệu, dashboard và alerts

- [ ] Mỗi SLI có source, numerator, denominator, UTC window và freshness.
- [ ] Alert crash/ANR theo build, platform, OS, cohort và exposure.
- [ ] Server errors, auth issues, sync success và outbox age được monitor.
- [ ] Telemetry drift/missing SDK init được phát hiện.
- [ ] Metric labels có cardinality budget; high-cardinality IDs ở logs/traces riêng.
- [ ] Events có event_at và ingested_at tách biệt.
- [ ] Config publish/fetch/activate timestamps tách biệt.
- [ ] Unknown/unattributed/opt-out/offline cohorts không âm thầm bỏ.
- [ ] R8/dSYM matching được QA, không chỉ có file bất kỳ.
- [ ] Dashboard có release/config/deployment change markers.
- [ ] Tính sai khác cohorts có confidence/sample caveat.
- [ ] Không thu token/PII/raw payload/GPS/photo để gắn incident.

### 27.5. Khi nhận incident

- [ ] Có IC và mức severity provisional dựa user/data/security impact.
- [ ] Xác định affected build, effective flags, SDK graph, OS/feature path.
- [ ] Dựng timeline event/publish/activation/ingestion.
- [ ] Liệt kê changes có thể liên quan và evidence phản chứng.
- [ ] Kiểm backend request/operation IDs không chứa secrets.
- [ ] Có action giảm thiệt hại rủi ro thấp được phê duyệt.
- [ ] Không gọi rollback complete trước khi xác nhận actual client state.
- [ ] Pause store rollout không bị nhầm với uninstall/downgrade.
- [ ] Support được hướng dẫn không clear data khi có drafts offline.
- [ ] Security được escalate nếu rò data U7→U8 hoặc token.
- [ ] Decision log lưu người/time/revision/action/result.
- [ ] Telemetry observation lag được xét khi đánh mitigation hiệu quả.

### 27.6. Đóng incident và bàn giao

- [ ] Xác nhận errors/integrity quay lại baseline với đủ window.
- [ ] Affected clients đã cài bản lỗi và offline cohorts được đề cập.
- [ ] Phân biệt mitigated, fixed in binary, fully recovered.
- [ ] Hotfix app version và DB schema compatible, không destructive rollback.
- [ ] Postmortem có RCA confidence và unresolved hypotheses.
- [ ] Actions prevent/detect/mitigate có owners, deadlines và tests.
- [ ] Account/Privacy/SDK controls phù hợp các luật/Store requirements.
- [ ] Release/on-call receiver đã ACK, quyền/links được cấp phù hợp.
- [ ] Không đánh PASS các test chưa thực sự chạy.

### 27.7. Definition of Done

~~~text
IDENTITY: app binary + SDK graph + config revision are identifiable.
TIMELINE: publish/activate/event/ingest times are distinguishable.
OBSERVABILITY: metrics have correct denominators and coverage.
DIAGNOSTICS: symbolized stacks and safe request traces available.
SAFETY: no data loss/security leakage and no secret logs.
MITIGATION: impact reduction verified for observed exposures.
RECOVERY: cached/offline cohorts and installed bad builds covered.
QUALITY: reproduction and causal limits documented honestly.
OWNERSHIP: incident, change and postmortem actions have owners.
HONESTY: absent evidence is UNKNOWN/NOT_RUN, not PASS.
~~~

## 28. Hai mươi bài tập thực hành độc lập

**Quy ước:** Mỗi bài là **một tình huống độc lập**, không cộng dồn số liệu giữa các bài. Các mốc UTC, phiên bản, SDK, records và users đều là **fixtures synthetic**; không khẳng định đã triển khai trên Google Play/App Store/Firebase hoặc backend thật. Trình bày kết quả theo **quan sát → giả thuyết → kiểm chứng → mitigation an toàn → giới hạn kết luận**. Không dùng real user data, API keys hoặc private keystore.

### Bài tập 1 — Correlation không phải causation

Tại 10:15 UTC, crash-rate Android tăng. Trong 90 phút trước đó đã phát app 1900, backend API2, config rev212 và SDK cam-b nằm trong binary mới. Hãy nêu **ít nhất bốn giả thuyết** độc lập/tương tác và năm fields cần có trước khi quy nguyên nhân.

### Bài tập 2 — Release identity Android/iOS

Android có build `1.9.0/versionCode=1900` và `1.9.0/versionCode=1901`; iOS có `1.9.0(19002)` và `1.9.0(19003)`. Một dashboard chỉ ghi `app_version=1.9.0`. Chỉ ra lỗi gộp dữ liệu và thiết kế tuple identity đủ để nối crash với artifact/SDK graph.

### Bài tập 3 — Dòng thời gian config

`rc-rev-212` publish 09:45, device D7 fetch 09:57, activate 10:02, crash event 10:03, ingest 10:26. Một device D8 khác crash lúc 09:55 nhưng ingest 10:50, chưa activate rev212. D7/D8 có được coi exposed không? Vì sao không sắp xếp incident theo ingest time?

### Bài tập 4 — Config rollback và cache offline

Config rev212 bật flag `photo_upload_v2`; 10:35 team rollback về rev211. Lúc 11:00 vẫn có error reports từ devices mất mạng hoặc chưa relaunch. Viết hai phép kiểm để biết mitigation có tác dụng và một câu thông báo stakeholder không overclaim.

### Bài tập 5 — SDK × flag interaction

Test matrix synthetic trên cùng OS:

| SDK | Flag | Photo-flow crashes / sessions |
| --- | --- | --- |
| cam-a | off | 2/500 |
| cam-a | on | 3/500 |
| cam-b | off | 3/500 |
| cam-b | on | 35/500 |

Tính bốn rates, nêu giả thuyết chính và cách thiết kế controlled repro. Tại sao không kết luận `cam-b` độc lập là nguyên nhân?

### Bài tập 6 — Affected users rate

App 1800 có 20.000 active users, 200 users bị crash; app 1900 có 1.000 active users, 25 users bị crash. Tính hai crash-affected-user rates và risk ratio B/A; nêu hai nguồn bias khi dùng làm quyết định rollout.

### Bài tập 7 — Unit theo sessions hay user?

Một user gặp 10 crash trong 2 sessions, 999 users khác không crash, tổng 5.000 sessions. Tính affected user rate và crash events/1.000 sessions. Vì sao hai metrics không thay thế nhau? Nếu app startup crash trước `session_started` có bias gì?

### Bài tập 8 — Simpson's paradox

Nhóm build 1900 có nhiều thiết bị API 26 low-memory hơn build 1800. Global crash-rate 1900 cao hơn nhưng trong cùng OS/device cohort các rates gần như nhau. Hãy giải thích vì sao có thể xảy ra và đề xuất cách chuẩn hóa/stratify mà không bịa kết luận.

### Bài tập 9 — Android vitals khác Crashlytics

Sau khi nâng Crashlytics SDK, dashboard Firebase ANR tăng 2× nhưng Android vitals ANR gần như cũ. Hãy nêu các khác biệt về population, reporting timing, OS coverage và event grouping cần xem. Có đủ căn cứ để rollback app không?

### Bài tập 10 — MetricKit báo hai versions

Một MetricKit payload có reporting window từ 00:00–24:00, app update 1.8.0→1.9.0 lúc 15:00, và metadata báo nhiều app versions. Team gán toàn bộ CPU/hang metrics vào build mới. Hãy đánh giá và đề xuất nguồn chứng cứ bổ sung.

### Bài tập 11 — Sai R8 mapping và dSYM

Android crash của app 1900 dùng mapping.txt build 1901; iOS crash của 1.9.0(19003) chỉ có dSYM build 19002. Trình bày vì sao mỗi kiểu sai khiến root cause attribution không đáng tin, ba dữ kiện cần lưu từ CI và hành động trong lúc symbols chưa có nhưng mất dữ liệu đang nghiêm trọng.

### Bài tập 12 — Trace một lệnh sync offline

Client đã lưu `op-82`. Request r1 tới server commit thành công nhưng HTTP response mất, client retry bằng r2 và server trả “already processed”. Hãy thiết kế mối liên hệ giữa operation ID, request ID, trace ID, server deploy và thời điểm client mark ACK. Giải thích vì sao không tạo op ID mới trong retry.

### Bài tập 13 — Retry amplification

API2 deploy bị 503 cho 100 logical operations. Client 1800 gửi 3 attempts/operation, client 1900 gửi 20 attempts/operation. Giả sử tất cả đều retry đủ số lượt, tính số HTTP attempts từ từng client và hệ số tăng. Nêu mitigation ít rủi ro và giới hạn do offline backlog.

### Bài tập 14 — Data loss nhưng app không crash

App 1900 có crash-free 99,9%, nhưng migration xóa 200 pending operations của user U7. Còn 1.000 inspection rows nên UI vẫn hoạt động. Xác định mức quan trọng tương đối của sự cố, điều kiện No-Go và kế hoạch kiểm 1.8.0→1.9.0 bằng synthetic fixture.

### Bài tập 15 — Gắn nhầm server error cho SDK

SDK cam-b có stack trong app log lúc HTTP 409 tăng. Backend vừa deploy API2 nhưng trả 409 do server revision 8, client local revision 7. Hãy thiết kế quy trình phân loại valid conflict vs contract regression, so app 1800/1900 và xác minh idempotency. Có được retry 409 không giới hạn?

### Bài tập 16 — Sampling làm sai error-rate

Telemetry gửi 100% error events nhưng chỉ 1% success events. Dashboard có 100 error reports và 100 success reports. Có được kết luận error rate là 50% không? Nếu 1% success sample thật sự đại diện và sampling ổn định, ước tính success count và approximate error rate; nêu những giả định/giới hạn.

### Bài tập 17 — DiD và causal caveats

Exposed group tăng error từ 1,0% lên 4,5%; control tăng từ 1,2% lên 1,7%. Tính difference-in-differences và nêu ba giả định/rủi ro khi gọi đây là causal impact của config change.

### Bài tập 18 — Phased rollout và rollback

iOS 1.9.0 phased release đang ở 5% auto-updates, một số users nhấn Update thủ công và app đã migrate SwiftData schema v4. Android code 1900 rollout 10%. Team pause cả hai store rồi nói “tất cả đã trở lại bản 1.8.0”. Hãy viết status đúng, lựa chọn mitigation và phương án hotfix không mất dữ liệu.

### Bài tập 19 — Telemetry chứa dữ liệu nhạy cảm

Một engineer thêm raw `Authorization` header, user GPS và ảnh hiện trường vào Crashlytics logs để kiểm lỗi SDK. Đây là sự cố gì, cần containment/retention/SDK collection review nào, và thay bằng fields nào để còn đủ khả năng liên kết incident với release/config?

### Bài tập 20 — Runbook nghiệm thu 14 ca

Thiết kế **ít nhất 14 Given–When–Then tests** cho hệ giám sát Field Inspection: Android/iOS build identity, SDK resolved graph, config template/publish/fetch/activation, UTC event vs ingest, Play vitals/Crashlytics/MetricKit differences, R8/dSYM matching, exposed/control cohorts, HTTP tracing/idempotency, offline 1.000 records/200 pending, U7/U8 isolation, rollback propagation, rollout pause, privacy logging và postmortem action tracking.

Mỗi test phải ghi `owner, platform/build/OS, config revision/effective flags, SDK graph/deploy ID, fixture, steps, expected, actual evidence, source freshness, status`. Có ít nhất một negative test sai mapping/dSYM, một phép kiểm cached config offline, một hard No-Go do data loss, một phép kiểm **không suy causal claim** từ temporal coincidence và một test **không log tokens**. Các tests chưa chạy là `NOT_RUN`.

## 29. Gợi ý đáp án để tự đối chiếu

<details>
<summary>Mở lời giải tham khảo cho 20 bài tập độc lập</summary>

**Bài 1 — Không suy nhân quả từ thời gian.** Ít nhất bốn hypotheses: (a) bug mới trong Android 1900; (b) API2 contract/timeout regression; (c) config rev212 thay uploader behavior; (d) SDK cam-b regression; (e) tương tác SDK × flag; (f) OS/vendor outage. Fields: exact app build/OS, effective flag/revision at event, SDK graph hash, backend deployment ID, event time vs ingest, feature-flow denominator, symbolicated stack. Xếp chúng vào candidates, không “confirmed” trước repro/triage.

**Bài 2 — Identity tuple.** `app_version` không tách Android code 1900/1901 hoặc iOS builds 19002/19003. Dùng `platform + app_id/Bundle ID + versionName/shortVersion + versionCode/CFBundleVersion + release ID/source commit/artifact hash + SDK graph hash + distribution channel`. Config active revision/flags là runtime context riêng, không tự cố định bởi binary; nối qua session/event timestamps.

**Bài 3 — Exposure.** D7 crash 10:03 sau activate 10:02 nên có evidence dùng rev212 khi lỗi, nếu feature path thực sự đọc flag đó. D8 crash 09:55 trước activation nên **không** được gắn rev212 exposed dù ingest 10:50. Phân tích theo event/activation time, kèm client clock-skew caveat, không theo ingest-only.

**Bài 4 — Rollback lag.** Kiểm (1) sessions sau 10:35 có **effective active revision=211/flag off** hay chưa, (2) incident event_at thực và source build/OS trong các reports muộn, đối chiếu network/last fetch. Báo: “Đã publish bản config an toàn, đang xác minh tỷ lệ devices activate; một số thiết bị offline/cached có thể còn lỗi, chưa tuyên bố phục hồi toàn bộ.”

**Bài 5 — SDK × flag.** Tỷ lệ lần lượt `2/500=0,4%`, `3/500=0,6%`, `3/500=0,6%` và `35/500=7%`. Tổ hợp **cam-b + on** tăng mạnh; độc lập SDK có cùng rate 0,6% khi off, nên interaction đáng nghi. Repro trên cùng OS/device/permissions và synthetic image, random assignment nếu phù hợp, symbolicated stack. Các con số synthetic không chứng minh vendor SDK bug; có thể caller misuse API mới.

**Bài 6 — User rates.** Baseline `200/20.000=1%`, candidate `25/1.000=2,5%`, ratio `2,5×`. Cần OS/device parity, feature usage, early adopters/selection bias, telemetry coverage, equal time windows và sufficient sample. Một rollout 10% không nhất thiết tương đương 10% active sessions.

**Bài 7 — Users vs events.** Affected user rate `1/1000=0,1%`; events/1.000 sessions `10/5000×1000=2`. Một tỷ lệ đo bao nhiêu người gặp lỗi, tỷ lệ kia đo tần suất event trên sessions; crash-loop/user-specific hotspots có thể lệch. Startup crash trước session_started gây thiếu denominator/under-reporting; dùng external/store/system signals và nhóm unknown.

**Bài 8 — Simpson's paradox.** Weighted mix khác nhau giữa builds có thể làm overall rate 1900 tăng dù trong từng strata rates tương đương. So within OS/device/feature/cohort, chuẩn hóa weights hoặc fit model có assumption rõ và confidence intervals. Không tuyên bố “SDK hoàn toàn vô can” nếu một subgroup nhỏ có interaction chưa được xem.

**Bài 9 — Android vitals vs Crashlytics.** Play vitals dùng eligible/opted-in Play device population và update cadence riêng; Crashlytics dùng SDK collection/ANR timing/OS support và custom non-fatal/issue grouping. SDK mới có thể tăng capture coverage, không tăng user impact. So fatal/user-perceived metrics, app build/OS, sample/freshness, backend/QA; rollback chỉ khi evidence/impact đủ, đặc biệt data/security risk.

**Bài 10 — MetricKit multi-build.** Report 24h có 15h old build + 9h new build; không thể quy toàn bộ CPU/hangs cho 19003 nếu payload không cho per-build breakdown. Kiểm metadata `includesMultipleApplicationVersions` (khi API version tương ứng), Xcode Organizer build-specific diagnostics, Crashlytics/telemetry context, event periods; nếu không đủ, ghi attribution unknown thay vì tạo số giả.

**Bài 11 — Symbols.** Android R8 mapping 1901 có thể ánh xạ obfuscated names/line numbers khác 1900, khiến stack sai; iOS dSYM UUID của build 19002 không khớp binary 19003 nên symbolication không hợp lệ. CI cần lưu artifact hash/release build, matching R8 mapping/native symbols hoặc dSYM UUIDs, source commit/SDK resolved graph. Trong khi thiếu symbols, vẫn containment/data preservation nếu impact cao, rồi tiếp tục RCA khi có file đúng.

**Bài 12 — Idempotency/trace.** `op-82` được tạo lúc local DB/outbox commit và **giữ ổn định** cho r1/r2; `request_id` mới cho từng attempt, `trace_id` nối gateway/service logs trong một request nếu được propagate. Server ghi commit outcome/idempotency entry và deployment ID. Client chỉ mark ACK khi nhận outcome chứng minh accepted/already committed theo contract; không tạo op-83 cho retry vì server có thể tạo một bản ghi nghiệp vụ duplicate.

**Bài 13 — Retry storm.** Với 100 operations × 3 attempts = **300 requests** của client 1800; client 1900 100 × 20 = **2.000 requests**, tăng **6,67 lần** so với 300 khi cùng 100 operations. Mitigation: bounded exponential backoff + jitter, concurrency limits, server-side rate-limiting/circuit breaker, idempotency; có thể dùng safe config nếu hỗ trợ và không xóa backlog, kiểm oldest pending age/reconciliation sau phục hồi.

**Bài 14 — Data loss hard No-Go.** Crash-free 99,9% không đo durability của 200 operations chưa được server nhận. Escalate SEV theo business/security policy, pause affected rollout/stop destructive migration, preserve evidence. Test cài 1.8.0, seed 1.000/200/INSP-0204 và attachments bằng schema cũ, offline, update 1.9.0 **không uninstall**, verify rows/op IDs/migrations, process death, reconnect/idempotency/U7–U8. Không xem UI hiển thị 1.000 rows là enough.

**Bài 15 — 409 vs regression.** `HTTP 409` có thể là conflict hợp lệ do server revision 8 > client base revision 7; kiểm API contract, request/operation IDs, server deployment, accepted/current revision, client conflict UI và old/new version rates theo comparable workload. Nếu 1900 coi 409 transient và retry vô hạn, đó là client behavior bug, dù server không lỗi. Backend phải authenticate/authorize và không overwrite silently.

**Bài 16 — Sampling bias.** Không thể lấy `100/(100+100)=50%` làm thực error rate vì sampling khác nhau. Nếu 100 successes là 1% representative sample, estimate **10.000 successful events**, errors≈100, approximate error rate `100/10.100≈0,99%`. Đây chỉ là **ước tính**, đòi hỏi independent/random sampling xác suất ổn định, không duplicate/retry bias, events captured đầy đủ và matching time/cohort. Không hứa chính xác 0,99% production.

**Bài 17 — DiD.** Exposed change = 4,5−1,0 = 3,5 điểm %, control change = 1,7−1,2 = 0,5 điểm %, difference = **3,0 điểm phần trăm**. Điều kiện: parallel trends/nhóm tương đương trước change, no concurrent treatment spillover/crossovers, stable measurement/denominators, không selection bias/reporting drift; cần confidence intervals và đủ data. Đây là evidence theo giả định, không chứng minh một SDK cụ thể gây lỗi.

**Bài 18 — Paused ≠ downgraded.** iOS phased pause chỉ giảm auto-updates mới, manual installs vẫn có thể xảy ra; Android pause Play rollout không gỡ code 1900 đã cài. Report hai cohorts: installed affected build vs not-updated; xác minh feature-flag safe rollback/client activation và backend mitigation. Nếu lỗi trong binary/SwiftData schema v4, phát **iOS 1.9.1/build mới** và **Android code 1901+** theo store rules, test schema v3→v4 và v4→hotfix, giữ outbox/attachments/account isolation.

**Bài 19 — Privacy/security.** Raw Authorization, GPS và ảnh trong Crashlytics logs có thể là sensitive data incident; dừng collection/sanitize source, đánh giá quyền người đã xem/retention/vendor data deletion theo policy, rotate/revoke secrets nếu bị lộ, phối hợp Security/Legal và đánh giá disclosure/consent. Thay bằng build ID, config active revision, bounded error category, opaque request/operation ID, device/OS buckets và server commit status; không đưa raw content vào tool để root cause analysis.

**Bài 20 — Test plan mẫu.** Chọn 16 tests: (1) Android build identity, (2) iOS Bundle/version/build identity, (3) SDK resolved graph/CI symbol links, (4) config publish/fetch/activate distinct, (5) offline cached rev212 after rollback, (6) event vs ingest timestamps, (7) Android vitals/Crashlytics coverage, (8) MetricKit multi-version report, (9) negative R8/dSYM mismatch, (10) SDK × flag exposed/control reproducibility, (11) trace op/request IDs and server deployments, (12) idempotent retry, (13) offline 1.000/200 upgrade-in-place, (14) negative U7→U8 account leak hard No-Go, (15) rollout pause/hotfix propagation with offline cohorts, (16) privacy/secret redaction + postmortem owner/deadline/ACK. Mỗi case ghi exact app/platform/build/OS/config/SDK, fixtures, expected/actual, owner, data freshness và `NOT_RUN` khi chưa thực thi; không dùng dashboard hay bảng câu hỏi để thay physical/Play/App Store tests.

</details>

## 30. Tài liệu chính thức và các điểm cần cập nhật

Các tài liệu sau dùng để kiểm khái niệm và giới hạn quan sát. Các API, SDK versions, dashboards, availability và retention/OS coverage có thể thay đổi; khi triển khai production phải đối chiếu docs ở ngày áp dụng, pin provider version và ghi bằng chứng thực. **Không suy rằng vì có link tài liệu thì tổ chức đã cài Firebase/Crashlytics/MetricKit hay dữ liệu đã được xác minh.**

### 30.1. Android vitals và Play Developer Reporting

1. **Monitor your app's technical quality with Android vitals:** https://support.google.com/googleplay/android-developer/answer/9844486
2. **Crashes and ANRs in Play Console:** https://support.google.com/googleplay/android-developer/answer/9859174
3. **Google Play Developer Reporting API:** https://developers.google.com/play/developer/reporting
4. **Developer Reporting REST reference:** https://developers.google.com/play/developer/reporting/reference/rest
5. **Android app performance:** https://developer.android.com/topic/performance
6. **Debug ANRs:** https://developer.android.com/topic/performance/vitals/anr

Android vitals lấy từ tập eligible/opt-in user diagnostics, có thời gian cập nhật và loại trừ một số kênh cài không qua Google Play. Play Developer Reporting API có thể cung cấp dữ liệu programmatic để nối release/version theo quyền hợp lệ. **Không so trực tiếp với vendor SDK telemetry nếu không đối chiếu populations và definitions.**

### 30.2. Firebase Crashlytics, Remote Config và rollouts

1. **Customize Crashlytics crash reports:** https://firebase.google.com/docs/crashlytics/customize-crash-reports
2. **Android deobfuscated reports:** https://firebase.google.com/docs/crashlytics/android/get-deobfuscated-reports
3. **Apple platforms dSYM/symbolication:** https://firebase.google.com/docs/crashlytics/ios/get-deobfuscated-reports
4. **Crashlytics troubleshooting and FAQ:** https://firebase.google.com/docs/crashlytics/troubleshooting
5. **Remote Config overview:** https://firebase.google.com/docs/remote-config
6. **Remote Config rollouts:** https://firebase.google.com/docs/remote-config/rollouts
7. **About Remote Config rollouts:** https://firebase.google.com/docs/remote-config/rollouts/about
8. **Real-time Remote Config Android:** https://firebase.google.com/docs/remote-config/android/real-time
9. **Real-time Remote Config iOS:** https://firebase.google.com/docs/remote-config/ios/real-time

Firebase docs mô tả custom keys, logs, exception reports, rollout/control groups và Remote Config values được fetched/activated tùy app. **Server publish timestamp không luôn bằng client activation**, đặc biệt khi offline. SDK support/quotas có thể thay; kiểm release docs của provider.

### 30.3. Apple MetricKit, crash diagnostics và iOS build identity

1. **MetricKit overview:** https://developer.apple.com/documentation/metrickit
2. **MXMetricPayload properties:** https://developer.apple.com/documentation/metrickit/mxmetricpayload
3. **About Crashes organizer:** https://help.apple.com/xcode/mac/current/en.lproj/dev861f46ea8.html
4. **App Store Connect Help:** https://developer.apple.com/help/app-store-connect/
5. **App Review and release workflows:** https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review
6. **Privacy and security:** https://developer.apple.com/documentation/security

MetricKit là nguồn **on-device metrics/diagnostics** có reporting periods; Xcode Organizer/App Store Connect và third-party collectors có reporting populations/timing khác nhau. Với iOS cần matching dSYM UUID/build; đừng quy payload đa phiên bản cho một build duy nhất.

### 30.4. OpenTelemetry, tracing và mobile data protection

1. **OpenTelemetry service semantic conventions:** https://opentelemetry.io/docs/specs/semconv/resource/service/
2. **OpenTelemetry deployment conventions:** https://opentelemetry.io/docs/specs/semconv/registry/entities/deployment/
3. **W3C Trace Context:** https://www.w3.org/TR/trace-context/
4. **OpenTelemetry documentation:** https://opentelemetry.io/docs/
5. **OWASP Mobile Application Security Verification Standard:** https://mas.owasp.org/MASVS/
6. **OWASP Mobile Application Security Testing Guide:** https://mas.owasp.org/MASTG/

OpenTelemetry có các attributes như `service.name`, `service.version` và `deployment.environment.name` cho services, nhưng **bài này đề xuất thêm mobile app_build/config_revision/feature_bucket theo schema nội bộ**; không tự khẳng định mọi key trong ví dụ JSON đã thuộc standard semantic conventions. Telemetry xuyên hệ thống vẫn phải tuân trust boundaries/consent và không chở raw PII/secrets.

### 30.5. Verification checklist theo nguồn

| Điều cần xác minh | Owner | Bằng chứng |
| --- | --- | --- |
| App build identity | Mobile/Release | Signed artifact/version/code/build |
| SDK graph | Android/iOS dependency owner | Resolved lockfile/SBOM/artifact |
| Config targeting/activation | Config owner | Revision + active-value events |
| Backend deploy | SRE/Backend | Deploy ID/traces/DB compatibility |
| Android crash/ANR coverage | Android QA/SRE | Play vitals + Crashlytics windows |
| iOS hangs/crashes | iOS QA | Xcode Organizer/MetricKit/build/dSYM |
| Data integrity | Data/QA | 1.000/200 synthetic upgrade fixture |
| Security/privacy | Security/Legal | No raw payload/token, IAM/retention |
| Mitigation effective | Incident Commander | Exposed cohort rates after actual activation |
| Postmortem actions | Engineering management | CI checks, owner, acceptance evidence |

### 30.6. Không gọi trạng thái “đã triển khai” khi chưa chạy

~~~yaml
# Synthetic report template; never treat as an observed incident.
incident_id: "INC-2415"
observability_verified: "NOT_RUN"
android_vitals_checked: "NOT_RUN"
ios_metrickit_checked: "NOT_RUN"
crashlytics_config_keys_checked: "NOT_RUN"
config_activation_lag_measured: "NOT_RUN"
sdk_dependency_graph_verified: "NOT_RUN"
artifact_symbols_verified: "NOT_RUN"
offline_outbox_integrity: "NOT_RUN"
causal_hypothesis_status: "UNTESTED"
security_impact: "UNKNOWN"
mitigation_outcome: "NOT_VERIFIED"
release_decision: "PENDING"
~~~

Đây không phải cấu hình Firebase, Sentry, Datadog hay API endpoint được thực thi. Khi dùng thực tế, thay placeholder bằng actual evidence theo role/pháp luật/policy và ghi lịch sử chỉnh sửa.

## 31. Tổng kết

**Liên kết sự cố với release, thay đổi cấu hình và SDK là một quá trình điều tra dựa trên exposure và chứng cứ, không phải so hai mốc thời gian rồi chỉ ra “thay đổi gần nhất”.** Một crash tăng sau khi phát hành có thể liên quan binary mới, effective remote flag, SDK dependency graph, backend deploy, OS/device condition hoặc sự tương tác giữa nhiều yếu tố. Bước đầu tiên là biết **ai thật sự chạy app build nào, kích hoạt config nào và thực hiện chức năng gì tại thời điểm lỗi**.

Để làm được điều đó, hệ thống cần **release/change ledger** gắn app ID/versionCode hoặc iOS Bundle ID/version/build, source commit, artifact hash, resolved SDK graph, config revision/targeting, backend deployment, người sở hữu và UTC timestamps. Trong telemetry phải tách **publish → fetch → activate → event → ingest**, có nhóm **unknown/offline**, và không dùng versionName hoặc config publish time làm đại diện cho mọi client.

**Số liệu đúng cần mẫu số đúng.** Android vitals, Crashlytics, MetricKit và backend logs có population, lag, sampling và event definitions khác nhau. Khi so các versions/cohorts, dùng affected users/sessions/feature attempts, chia theo OS/device/build/effective flag/SDK, kiểm sample size và các nguồn bias. Một tương quan mạnh chỉ tạo **giả thuyết đáng kiểm**; root cause tốt cần symbolicated evidence, client–server traces, controlled reproductions, kiểm phản chứng và ghi mức tin cậy.

Ứng phó phải **ưu tiên bảo vệ người dùng**. Rollback remote config có cache/activation lag; pause Play/iOS phased release **không hạ binary trên thiết bị đã cập nhật**; revert backend không tự đảo database migration; đổi SDK đóng trong app thường cần **binary hotfix**. Với Field Inspection, bất kỳ release nào xóa 200 pending của U7, ghi trùng operations hoặc rò dữ liệu U7→U8 đều là hard gate, ngay cả khi dashboard crash-free đạt 99,9%. Không hướng dẫn gỡ app/clear data chỉ để vượt lỗi.

**Quan sát phải bảo vệ quyền riêng tư.** Dùng build/revision/opaque IDs/buckets/error categories thay cho access tokens, ảnh khách hàng, GPS, raw payload và identifiers ổn định không cần thiết. SDK telemetry và collection schema cũng là một loại thay đổi phải ghi ledger, rà consent/retention và kiểm ảnh hưởng trên dashboard. Thiếu log hoặc thiếu R8/dSYM không phải chứng cứ “không có lỗi”.

Một incident chỉ kết thúc có trách nhiệm khi có **mitigation đã được xác minh trên cohorts thực**, kế hoạch cho devices offline/cached/đã cài bản lỗi, regression tests giữ dữ liệu, root-cause confidence trung thực, postmortem và action items có owner/hạn/test. **80 ca MON và 20 bài tập** trong bài là đặc tả rèn luyện, chưa phải kết quả của bất kỳ sản phẩm đã phát hành.

Nguyên tắc ghi nhớ: **định danh đúng thay đổi, đo exposure thật, đồng bộ timeline, so nhóm đúng mẫu số, kiểm chứng trước khi quy nguyên nhân, giảm thiệt hại trước khi chờ chắc chắn, và luôn bảo vệ dữ liệu ngoại tuyến cùng quyền riêng tư.**
