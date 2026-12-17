# Quản lý feature flag và giảm tác động khi tính năng gặp lỗi

## Bối cảnh, phạm vi và mục tiêu

Ứng dụng giả định **Kho Di Động** được phát hành trên **Android (Kotlin, Jetpack Compose, Room, WorkManager)** và **iOS (Swift, SwiftUI, Core Data/SQLite, BackgroundTasks)**. Nhân viên tạo phiếu giao nhận, chụp chứng từ, làm việc ngoại tuyến và đồng bộ về backend. Phiên bản **5.2** bổ sung ba tính năng: nhận diện chứng từ bằng camera, đồng bộ ảnh dung lượng lớn và giao diện quản lý phiếu mới. Nhóm muốn phát hành dần từng tính năng thay vì bật tất cả cho mọi người dùng ngay lập tức.

Trong canary, tính năng đồng bộ ảnh mới làm tăng lỗi HTTP 503 và đẩy hàng đợi `PENDING` quá lâu; một lỗi thứ hai khiến bản xem trước ảnh bị crash trên một số thiết bị ARM64; còn một tính năng thanh toán tùy chọn có nguy cơ hiển thị nhầm quyền truy cập. Kỹ sư trực sự cố cần **giảm tác động ngay ở những nơi kiểm soát được**, **không làm mất phiếu đã lưu**, và xác định **tính năng nào gây lỗi**, dù một phần người dùng đang offline và không nhận được cấu hình mới.

Chủ đề **Giám sát sau phát hành** trong module **MOBILE_APPLICATION_DEVELOPMENT** tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK gốc, vòng đời, quyền, offline storage và background tasks. Bài này dùng cả hai nền tảng để trình bày cơ chế feature flag, operational kill switch, staged rollout, đo lường, giảm tác động sự cố và kiểm soát lâu dài. Không có ghi chú đặc biệt bổ sung. Tất cả số liệu, sản phẩm, threshold, tên cờ, API endpoint và release incidents bên dưới là **dữ kiện minh họa để học**, không phải trạng thái thật của hệ thống.

### Sau bài, học viên có thể

1. Phân biệt **release toggle, operational kill switch, experiment flag, entitlement/permission gate, remote configuration** và server-side enforcement.
2. Thiết kế flag có **owner, intent, safe default, expiry, target conditions, evaluation precedence, telemetry và rollback plan**.
3. Xác định tại sao remote config **không phải cơ chế tắt tức thời được bảo đảm** cho mọi thiết bị; thiết kế fallback cho network loss, OS background restrictions và cache cũ.
4. Sử dụng **cohort bucketing ổn định**, progressive rollout, holdback, blast-radius budget và phased ramp với mẫu số/guardrails rõ ràng.
5. Phân tách **quyết định hiển thị UI** khỏi **authorization, thanh toán, dữ liệu riêng tư, quota và idempotency phía backend**.
6. Viết chính sách Kotlin/Swift thuần để xử lý **global kill, account isolation, phiên bản tương thích, quyền người dùng và snapshot cấu hình**.
7. Vận hành feature flag cùng **Room/Core Data, WorkManager/BackgroundTasks, notification, camera/permissions và offline outbox** mà không xóa dữ liệu khi flag tắt.
8. Đọc dashboard theo **release, flag variant, OS, cohort, account, exposure**; tránh so raw event counts và phân tích nhầm nhân quả.
9. Thiết lập **incident runbook, quyền thay đổi, audit log, security/privacy protections, CI tests và quy trình thu hồi cờ**.
10. Giải sáu bài thực hành có dữ liệu độc lập: bucket/ramp, blast radius, cache staleness, metric guardrails, pipeline critical path và recovery sau lost ACK.

**Giới hạn quan trọng:** Những công cụ như Firebase Remote Config hoặc dịch vụ feature flag chuyên dụng cung cấp cơ chế tải/evaluate giá trị, nhưng **không tự làm business action an toàn, không bảo đảm mọi app đang offline nhận “OFF” tức thì, và không thay server authorization**. Cờ chỉ trở thành công cụ giảm tác động khi phần mềm đã được thiết kế **đường OFF an toàn ngay từ trước**.

## 1. Feature flag là gì và khi nào nên dùng?

### 1.1. Một quyết định điều khiển hành vi tại runtime

Một **feature flag** (feature toggle) là giá trị/cấu hình mà ứng dụng hoặc backend **đánh giá ở thời điểm sử dụng** để chọn một trong các hành vi đã tồn tại trong mã hiện đang chạy. Ví dụ:

```text
Flag: photo_upload_v2
OFF:
  dùng đường upload an toàn cũ nếu còn được hỗ trợ,
  hoặc tạm dừng upload ảnh mới với trạng thái PENDING rõ ràng.
ON:
  dùng upload v2 với resumable transfer.

Không thể:
  "bật" một implementation không có trong binary đã cài;
  khôi phục ảnh đã bị xóa bằng cách đổi flag;
  buộc OS chạy background job ngay lập tức.
```

**Remote configuration** là nguồn giá trị có thể thay từ xa, còn **feature flag** là quyết định tại runtime. Flag có thể được đánh giá tại **server, app, hoặc cả hai**. Hai tầng này không tự có cùng mức tin cậy hoặc cùng thời điểm cập nhật.

### 1.2. Các loại cờ không thể dùng lẫn

| Loại | Mục đích | Tuổi thọ mong muốn | Ví dụ | Rủi ro nếu dùng sai |
|---|---|---|---|---|
| **Release flag** | Bật dần tính năng mới | Ngắn, cần cleanup | `receipt_ui_v2` | Tồn tại nhiều nhánh code mãi mãi |
| **Operational kill switch** | Dừng luồng lỗi/hệ thống quá tải | Có thể lâu hơn nhưng phải drill | `photo_upload_v2_enabled` | Tắt nhầm làm mất dữ liệu |
| **Experiment flag** | So sánh hành vi/giá trị sản phẩm | Theo thí nghiệm | `search_ranking_b` | Bucketing lệch, phân tích sai |
| **Permission/eligibility flag** | Điều kiện sử dụng theo nhóm | Theo business policy | `nfc_devices_eligible` | Nhầm flag thành quyền pháp lý |
| **Entitlement gate** | Quyền tính năng từ mua hàng/subscription | Phải server/store-authoritative | `premium_export_visible` | Bị sửa client thành quyền giả |
| **Remote tuning parameter** | Điều chỉnh ngưỡng, backoff, timeout | Duy trì có chủ đích | `photo_chunk_bytes` | Config sai gây crash/overload |
| **Maintenance mode** | Tạm hạn chế thao tác khi backend sự cố | Theo incident | `new_uploads_paused` | User hiểu nhầm phiếu đã gửi |

**Operational flag** cần đường OFF được kiểm thử thường xuyên. **Experiment flag** cần assignment/exposure logging đúng khi người dùng thực sự tiếp xúc treatment. **Entitlement và security permissions** không thể chỉ dựa vào boolean gửi tới máy khách.

### 1.3. Release flag không thay deployment

Đưa code v2 vào binary 5.2 rồi để OFF trước khi bật là cách **decouple deploy khỏi release**, nhưng vẫn phải phát hành 5.2 qua App Store/Google Play. Remote config không được dùng để lén tải mã thực thi trái chính sách nền tảng hoặc bật functionality chưa từng được review theo App Store/Play policy. Cấu hình được phép nên chọn **những nhánh có sẵn, được kiểm thử và phù hợp disclosure**.

### 1.4. Những việc không nên làm bằng flag

- Lưu **secrets, bearer tokens, private API keys**, danh sách email/PII trong cấu hình client.
- Thay backend authorization, tenant scope hoặc subscription validation bằng `premium=true` trên client.
- Phục hồi migration phá dữ liệu hoặc ký lại app sau phát hành.
- Sửa hợp đồng API/phương pháp mã hóa mà không có tương thích dữ liệu.
- Quản trị cấu hình tĩnh như database hostname chỉ vì muốn “mọi thứ đều remotely configurable”.
- Tạo mọi thay đổi nhỏ thành cờ không có người chịu trách nhiệm hay ngày gỡ.
- Thay một hệ thống cảnh báo/sự cố bằng việc tắt một tính năng mà không tìm nguyên nhân.

Tham khảo [Firebase Remote Config — loading strategies](https://firebase.google.com/docs/remote-config/loading) và [LaunchDarkly — creating flags](https://launchdarkly.com/docs/home/flags/new) về đặc điểm và giới hạn cấu hình từ xa.

### 1.5. Ví dụ tương phản giữa ba loại “tắt”

| Thao tác | Tác dụng thực | Vẫn còn rủi ro |
|---|---|---|
| **Ẩn nút “Đồng bộ ảnh v2”** | Người dùng không khởi tạo thêm từ UI mới | Worker cũ, deep link, SDK, backend API vẫn hoạt động |
| **Disable v2 ở client flag evaluator** | Code đúng chỗ không chọn v2 khi có snapshot OFF | Offline client đang cache ON; request đang bay vẫn tiếp tục |
| **Server-side admission control** | Backend từ chối/yêu cầu trì hoãn **tác vụ mới** theo policy | Không hoàn tác transaction đã commit; dữ liệu local vẫn cần bảo toàn |

Hệ thống an toàn kết hợp cả ba khi cần, theo **business contract**. Ví dụ nếu tắt server upload, API phải trả lỗi phân loại `RETRY_LATER` hoặc 503 có chiến lược retry/Retry-After phù hợp, không báo 200 rồi âm thầm bỏ ảnh.

## 2. Thiết kế hợp đồng một cờ trước khi bật

### 2.1. Feature flag contract

Mỗi flag quan trọng cần một “hồ sơ” nhỏ:

```yaml
# Manifest minh họa phục vụ review, KHÔNG phải schema Firebase/LaunchDarkly.
key: photo_upload_v2_enabled
kind: operational_release
owner: mobile-upload-team
incidentOwner: oncall-mobile
createdAt: "2026-12-01"
reviewBy: "2027-01-31"
defaultForUnknown: false
safeOffBehavior: "Giữ phiếu/ảnh PENDING; không xóa, không báo SYNCED"
serverEnforcement: "Backend admission/authorization and idempotency remain required"
targetScope:
  minimumAppVersionCode: 520
  operatingSystems: ["android", "ios"]
  allowPercent: 5
exposureEvent: "photo_upload_v2_started"
guardrails: ["error_rate", "pending_age_p95", "duplicate_commit", "privacy_violation"]
rollback:
  client: "Set remote variation OFF for eligible cohorts"
  server: "Pause new v2 operations at endpoint"
  data: "Reconcile existing outbox; never truncate"
approvalRole: release-incident-manager
```

Đây là **policy record giả định**, không phải giá trị có sẵn trong API nhà cung cấp. Những tên team, ngày và thresholds cần được dự án chọn và phê duyệt. Field `defaultForUnknown=false` phù hợp với việc **không khởi tạo luồng upload v2**, nhưng không thể áp chung cho mọi loại cờ.

### 2.2. Quyết định “OFF” là một state machine chứ không chỉ Boolean

Với tính năng đã có dữ liệu:

```mermaid
stateDiagram-v2
    [*] --> Ineligible: App/OS/device/account không tương thích
    [*] --> Off: Default hoặc kill switch
    [*] --> Eligible: Snapshot ON và mọi guard PASS
    Eligible --> Active: User bắt đầu nghiệp vụ
    Active --> Pending: Offline/server unavailable/cancel
    Active --> Committed: Server ACK + revision đã xác thực
    Pending --> Eligible: Retry được cho phép lại
    Eligible --> Off: Global disable / ramp 0%
    Active --> Pending: Kill switch, hủy ở checkpoint an toàn
    Pending --> Off: Không lên lịch v2 mới
    Off --> Eligible: Rollout mở lại và guard PASS
    Ineligible --> Off: Có fallback phù hợp
    Committed --> [*]
```

Không có chuyển tiếp `Active -> Deleted` chỉ vì kill switch OFF. Một request có thể **đã commit ở backend nhưng mất ACK** trước lúc tắt; cần reconcile bằng **stable operation ID**. Không thể “rollback” một thanh toán/đăng ký hay việc đã gửi dữ liệu riêng tư bằng cách đổi flag.

### 2.3. Mức độ an toàn của default cần theo nghiệp vụ

| Loại cờ | Fallback thường nên cân nhắc | Vì sao không tuyệt đối |
|---|---|---|
| Thử nghiệm UI mới | OFF → giao diện cũ | Nếu đã loại code cũ thì phải có fallback khác |
| Upload protocol mới | OFF → đường cũ hoặc PENDING | Không được drop dữ liệu |
| Quảng cáo/tracking tùy chọn | OFF khi thiếu quyền/consent | Quyền riêng tư không phụ thuộc config |
| Security blocklist/quyền truy cập | **Deny by default phía server** | Client OFF không xác thực người dùng |
| Điều chỉnh retry delay | Giới hạn an toàn ở client/server | Timeout thấp quá tạo retry storm |
| Migration schema | Flag chỉ chọn UX/feature sau migration an toàn | Không undo DB migration đã commit |
| Ứng dụng đang dùng chức năng thiết yếu | Phải thiết kế degraded mode rõ ràng | “Tắt hết” có thể hại người dùng hơn |

Một “fail closed” đối với **thao tác không được phép** có nghĩa **không cho phép side effect mới**; với **dữ liệu đã lưu**, fail safe thường là **giữ nguyên và báo PENDING**, không xóa.

### 2.4. Quy tắc ưu tiên khi nhiều điều kiện đồng thời

Một evaluator đáng tin có thể kiểm theo thứ tự logic:

```text
1. Global safety/incident block trên backend (hard stop nếu applicable).
2. Authorization, tenant ownership, privacy consent, store entitlement.
3. App/OS/device/backend protocol compatibility.
4. Local operation state và business invariants.
5. Remote flag snapshot và cohort assignment.
6. User preference (khi không mâu thuẫn policy).
7. Safe degraded behavior cho OFF/UNKNOWN.
```

**Không để flag ON vượt qua các cổng 1–4.** Nếu một người dùng đủ điều kiện cohort nhưng đã đăng xuất, việc ON chỉ nói “mã v2 được phép cân nhắc”, **không làm request của account A dưới token B hợp lệ**.

### 2.5. Owner, expiry và công nợ kỹ thuật

Mỗi release flag cần:

- **Một owner hiện hành** nhận cảnh báo và chịu trách nhiệm rollback.
- **Ngày review/expiry** và issue dọn nhánh khi đã ổn định.
- **Danh sách nơi dùng** trong UI, domain, worker và backend.
- **Kế hoạch hết cờ**: bỏ nhánh OFF sau khi 100% adoption + backend migration và đủ kỳ quan sát.
- **Dependencies** giữa cờ; không cho phép hai cờ bật gây trạng thái bất khả thi.
- **Quyền thay đổi**: người trực sự cố có thể tắt an toàn, nhưng bật lại cohort lớn cần phê duyệt phù hợp.

Cờ được tạo mà không có owner/expiry làm hệ thống có nhiều nhánh khó kiểm thử; một kill switch **không được drill trước ngày xảy ra sự cố** dễ gây lỗi lớn hơn chính tính năng.

## 3. Vòng đời cấu hình: bundled default, cache, fetch, activate và expiry

### 3.1. Bốn nguồn giá trị không hoàn toàn giống nhau

| Nguồn | Khi nào có | Lợi ích | Rủi ro |
|---|---|---|---|
| **Bundled default** | Có ngay từ lần chạy đầu không cần mạng | Khởi động được, dự đoán được | Không thể hotfix nếu binary thiếu đường OFF |
| **Previously activated cache** | Có sau một lần nhận và kích hoạt thành công | Offline vẫn có quyết định | Có thể **cũ hoặc gắn sai account** |
| **Fetched-but-not-activated** | Service đã tải mới nhưng app chưa dùng | Cho phép đổi ở checkpoint ổn định | Dễ tưởng “đã tải = đã tắt” |
| **Fresh activated remote values** | Đã nhận, validate và activate | Điều khiển cohort hiện tại | Không bảo đảm tất cả thiết bị đồng thời |

Với Firebase Remote Config, tài liệu phân biệt **fetch** và **activate**, đồng thời gợi ý các loading strategies: áp dụng cache đã tải ở lần chạy trước, tải mới bất đồng bộ rồi kích hoạt ở thời điểm phù hợp, hoặc cập nhật ngay trong những use case có thể thay đổi an toàn. Nguồn: [Firebase — Remote Config loading strategies](https://firebase.google.com/docs/remote-config/loading).

### 3.2. Tại sao bật OFF ở console không có nghĩa tất cả thiết bị OFF ngay?

Giả sử lúc T0 server cấu hình mới `photo_upload_v2_enabled=false`:

```text
User A: app foreground, remote listener active -> can fetch update soon.
User B: app offline in warehouse -> keeps last activated ON or bundled fallback.
User C: app background; OS suspends app -> no guaranteed immediate refresh.
User D: app version 4.8 does not contain the new flag check at all.
User E: app fetched OFF but activates only next launch -> still uses ON snapshot.
Backend: can independently stop accepting new v2 operations if designed.
```

Vì vậy **client-side flag là biện pháp giảm tác động theo cơ hội nhận config**, không phải bảo đảm global immediate stop. Với sự cố làm mất dữ liệu, leak hoặc overcharge, cần **server-side enforcement** hoặc cơ chế mà các request không thể bypass. Nếu client vẫn offline, backend không thể xóa nhiệm vụ local trên máy, nhưng có thể **ngăn side effect trái phép khi request cuối cùng tới server**.

### 3.3. Firebase fetch intervals và cập nhật real-time

Theo tài liệu Firebase hiện hành được đối chiếu:

- Default minimum fetch interval của Remote Config **thường là 12 giờ** trên Android/iOS; có thể cấu hình theo SDK/version, không khuyến khích giảm cực thấp trên production vì throttling/cost.
- **Real-time Remote Config** có thể nhận tín hiệu cập nhật và tự fetch, **bỏ qua minimum fetch interval** cho cập nhật real-time; listener duy trì kết nối khi ứng dụng hoạt động phù hợp với OS/lifecycle.
- Có thể có **throttling**, network loss, project misconfiguration, activation delay hoặc app không hỗ trợ listener.
- Nên định nghĩa **khi nào kích hoạt** giá trị mới thay vì tự đổi luồng UI/transaction giữa chừng.

Nguồn: [Firebase Android getting started](https://firebase.google.com/docs/remote-config/android/get-started), [Firebase iOS getting started](https://firebase.google.com/docs/remote-config/ios/get-started), [Real-time Remote Config](https://firebase.google.com/docs/remote-config/real-time).

Không đặt invariant “sau khi publish OFF, mọi device trong 10 giây phải dừng” trừ khi **hệ thống riêng có bằng chứng bảo đảm**. OS background scheduling và offline làm cam kết đó không khả thi với mobile client phổ thông.

### 3.4. Snapshot nhất quán tại một nghiệp vụ

Một transaction upload ảnh có thể gồm:

1. Tạo operation ID và metadata trong local DB.
2. Chọn upload v1 hoặc v2.
3. Mã hóa/chia chunk.
4. Gửi/chờ ACK và cập nhật revision.

Nếu một cờ thay **ON→OFF giữa bước 2 và bước 4**, không nên đổi protocol format giữa chừng mà không có state migration. Có hai chiến lược:

- **Freeze per operation:** lưu `protocolVersion=2` trong outbox record và kết thúc/reconcile bằng contract server v2; dừng tạo operation v2 mới, các operation cũ có **drain/retry path** được backend hỗ trợ.
- **Checkpoint abort:** tại điểm an toàn, hủy transfer chưa commit và giữ record `PENDING_RETRY`; lần sau được chọn v1/v2 theo dữ liệu đã có và migration được kiểm.

Không được **gửi nửa dữ liệu protocol v2 theo v1** hoặc đổi operation ID khi retry, vì có thể gây duplicate/missing files. Cần thử lost ACK, app kill, account switch và config đổi trong request.

### 3.5. TTL và cấu hình đã quá hạn

Một custom flag envelope có thể chứa:

```json
{
  "schemaVersion": 3,
  "revision": 482,
  "issuedAt": "2026-12-15T08:00:00Z",
  "expiresAt": "2026-12-15T20:00:00Z",
  "audience": "prod-mobile",
  "flags": {
    "receipt_ui_v2": true,
    "photo_upload_v2_enabled": false,
    "new_uploads_paused": true
  }
}
```

Đây là **schema tự thiết kế**, không phải dữ liệu Firebase Remote Config/LaunchDarkly trả mặc định. Với envelope có chữ ký được xác minh, có thể dùng revision monotonic, TTL và policy fallback. Nhưng:

- Đồng hồ thiết bị có thể bị user thay sai, không được dùng như clock đáng tin cho **authorization/entitlement**.
- Revision cũ không nên ghi đè revision mới; nếu cần rollback đến giá trị cũ, **publish revision mới với value OFF**, không ép client chấp nhận signed rollback cũ.
- **Expiry ≠ xóa dữ liệu**: khi config quá cũ, ngừng side effects nguy hiểm, giữ outbox và thông báo trạng thái.
- Nếu provider SDK không cung cấp expiry/revision signed ở dạng trên, **đừng giả có**; cơ chế config xác thực dựa vào TLS/provider/service controls, và custom security boundary cần design riêng.

### 3.6. Ma trận cache và fallback

| Tình huống | Giá trị nên dùng cho hoạt động rủi ro | Giải thích |
|---|---|---|
| Fresh install, chưa fetch | Bundled safe default | Chưa có cohort proof |
| Cache mới, đúng account/app/version | Có thể dùng theo policy | Revalidate auth/permission |
| Cache cũ quá TTL | Safe OFF/degraded | Không tin ON vô hạn |
| Fetch lỗi network | Không crash; giữ dữ liệu và retry policy | Không tạo retry storm |
| Response sai schema | Reject giá trị, log redacted | Không parse kiểu sai thành true |
| Response nhầm environment | Reject/UNKNOWN | Không bật staging trên production |
| Revision cũ đến sau revision mới | Không ghi đè | Cần revision ordering |
| App 4.8 không có flag | Server compatibility + admission | Không có cách “remote chèn code” |
| Account A→B | Reset/reevaluate targeting | Không dùng assignment A cho B |
| 401/403 của provider | Safe degraded; incident | Không disable auth checks để lấy config |

### 3.7. Local cache phải có scope

**Cấm** cache kết quả có target cá nhân dưới một key toàn cục không phân biệt account. Ví dụ A thuộc nhóm bật `premium_export_ui=true`, B cùng thiết bị không thuộc nhóm; cache `flag_premium=true` toàn app sẽ lộ feature của A cho B. Cache key tối thiểu cần app environment, account/tenant scope và flag key/version, hoặc phải dùng SDK context scoping đúng. **Các flag kết quả không chứa credentials hoặc user data**; cache của app phải tuân theo retention/secure storage khi có targeting identifiers.

### 3.8. Một số flags phải được server-evaluated

**Khuyến nghị mạnh** backend quyết định cuối cho:

- Quyền truy cập dữ liệu A/B và tenant membership.
- Subscriptions/in-app purchase entitlements, refunds, grace period/account hold.
- Giá và logic thanh toán, tạo order, cấp quyền có giá trị.
- Chính sách quota, fraud/rate limits, feature bị cấm vì compliance.
- Data processing restrictions/consent server-side.

Client có thể **ẩn/hiện affordance** dựa trên flag để tối ưu UX; backend vẫn trả 403/permission-specific failure nếu không đủ quyền. Một người dùng có thể sửa local storage/config hoặc giả request; **tính năng không được bảo vệ chỉ vì nút UI đang ẩn**.

### 3.9. Rollout không hứa cùng giây trên hai OS

Android WorkManager và iOS BackgroundTasks cho OS quyền quyết định thời điểm cấp chạy. Push notification hoặc remote-config listener khi foreground **không bảo đảm** đánh thức được mọi app; APNs background notifications chịu OS delivery constraints, FCM cũng vậy. Với mỗi incident phải có:

- **Server hard stop** cho tác động không thể đảo ngược.
- Client OFF path an toàn để giảm các yêu cầu mới khi nhận được config.
- **Persisted outbox** giữ bản nháp khi app bị dừng.
- Quan trắc **thời gian từ publish flag tới activation/exposure** theo OS/cohort, không chỉ console timestamp.
- Kế hoạch hotfix/binary release cho client cũ hoặc logic không thể tắt bằng flag.

### 3.10. Không cấu hình qua mọi màn hình cùng lúc

Khi user đang nhập form, thay đổi UI version có thể làm mất focus, state hoặc draft. Nên:

1. Activate các flags **không phá trạng thái** ngay (ví dụ ẩn một entry point chưa mở).
2. Hoãn thay UI lớn cho tới **navigation boundary** hoặc màn hình mới.
3. Giữ thông tin operation-specific tại thời điểm submit.
4. Hiển thị banner/empty/degraded state trung thực.
5. Xác minh Compose/SwiftUI recomposition không tạo hai side effects.

## 4. Phân nhóm người dùng và staged rollout có thể kiểm chứng

### 4.1. Bucketing ổn định

Một chiến lược thông dụng là ánh xạ một **stable identity** vào số từ 0 đến 9999:

```text
bucket = deterministicHash(
  environment + flagKey + rolloutSalt + stableUserOrTenantId
) mod 10,000

For 5% rollout:
  enabled when bucket < 500.

For 20% rollout:
  enabled when bucket < 2,000.
```

Đây là **pseudo algorithm**, không phải định nghĩa chính xác của Firebase hay LaunchDarkly. Mỗi vendor có thuật toán bucketing/weights/targeting riêng; **không tự tính lại ở client và server bằng thuật toán khác rồi mong cohort giống nhau**. Nếu cần cross-platform deterministic assignment, chỉ có một bên authoritative hoặc cùng chia sẻ một thuật toán/seed đã versioned và được test bằng golden vectors.

### 4.2. Identity dùng bucket ảnh hưởng UX và quyền riêng tư

| Identity | Lợi ích | Hạn chế/rủi ro |
|---|---|---|
| Anonymous install ID | Phân phối trên thiết bị chưa login | Reinstall/reset ID có thể đổi cohort |
| Authenticated stable user ID | Đồng nhất user trên nhiều thiết bị | Phải giảm PII/định nghĩa data sharing |
| Tenant/organization ID | Cả tổ chức dùng chung variant | Blast radius tập trung theo tenant |
| Device ID/advertising ID | Không nên làm mặc định cho tracking/rollout | ATT, privacy/fingerprinting constraints |
| Session random ID | Dễ tạo | User đổi variant mỗi session, gây hại data format |

**Không gửi email, số điện thoại, GPS hoặc token** làm targeting key sang vendor flag service nếu không thật cần. Identifier được hash vẫn có thể liên kết user và không tự trở thành anonymous; cần privacy data-flow review và SDK compliance.

### 4.3. Khi 5% không có nghĩa 5% request

Nếu 5% accounts được bật nhưng nhóm này dùng nhiều gấp đôi bình quân, **tỷ lệ requests** trên backend có thể >5%; nếu phân phối theo tenant size, một tenant lớn trong cohort có thể chiếm lượng tải rất cao. Vì vậy theo dõi:

- **Eligible accounts/devices** trong scope.
- **Assigned ON** trong cohort.
- **Actually activated/observed ON**.
- **Exposed**: đã đi qua nhánh v2 thật.
- **Operations/requests** do v2 tạo.
- **Bytes/transfers và cost** theo variant.

Tỷ lệ ramp trong console là **thời gian/cách phân nhóm**, không thể thay telemetry đo tải thực.

### 4.4. Assignment và exposure khác nhau

Giả sử 10.000 accounts được gán A/B, nhưng chỉ 2.000 mở màn hình upload và 300 thật sự chạy v2. Nếu metric là “crash khi upload”, denominator tốt phải liên quan **eligible upload opportunities/actual v2 exposures**, không lấy 10.000 toàn cohort rồi kết luận feature rất an toàn. Nhưng khi đánh giá **intention-to-treat (ITT)** của thí nghiệm, dùng assignment denominator đúng để tránh bias do tự chọn exposure. **Phải ghi metric question trước**, không tùy tiện đổi denominator để có kết quả đẹp.

### 4.5. Holdback và nhóm không tham gia

Một phần cohort có thể giữ **control/holdback** để so sánh lâu dài. Nhưng khi có **privacy/security hard stop**, **không giữ 1% người dùng trong treatment bị lỗi chỉ để hoàn tất A/B experiment**. Một thử nghiệm không được ưu tiên hơn yêu cầu không làm mất dữ liệu hoặc thực hiện thanh toán sai.

### 4.6. Progressive ramp cùng guardrails

Một chiến lược ví dụ, **không phải chuẩn nền tảng**:

```text
0% (internal test) -> 1% -> 5% -> 20% -> 50% -> 100%.

Each stage requires:
  min observed exposure sample and observation window;
  crash/ANR/error/latency guardrails PASS;
  offline pending age / duplicate operation / data-loss checks PASS;
  privacy/security and entitlement hard gates PASS;
  on-call ownership and stop procedure tested;
  new scope approval if stage exceeds prior authorization.

On any hard violation:
  freeze ramp;
  stop unsafe server operations;
  disable eligible client flag where possible;
  preserve local drafts and diagnostic evidence.
```

Không nhất thiết phải dùng chính các mức 1–5–20–50–100; độ lớn phải theo blast radius budget, feature criticality, observability và lưu lượng thực. Với feature có hậu quả pháp lý/an toàn, có thể cần **no-production-experiment** cho đến khi đủ proof trong sandbox.

### 4.7. Rollout percentage increase cần hiểu khi nào giữ cohort

Nếu cùng hash/salt/identity và ngưỡng tăng từ 5% lên 20%, tập 5% cũ là **tập con** của 20% mới (khi algorithm monotonic threshold). Nếu thay salt hoặc thay key ID, các accounts có thể bị reshuffle, làm mất khả năng so trước/sau và tạo trải nghiệm bật/tắt liên tục. Trong A/B tests, muốn tránh contamination thường cần **persist assignment**, versioned experiment và không dùng cùng flag key cho experiment mới.

### 4.8. Khi cần rollout theo OS/SDK/device

Ví dụ crash chỉ xảy ra trên Android ARM64 và iOS 18.x:

1. Kiểm liệu backend/vendor có thể target đúng OS/ABI/version hay không.
2. Nếu targeting metadata thiếu tin cậy, **không dùng cho security gate**.
3. Kiểm khả năng rơi vào nhóm **unknown OS version**.
4. Dùng **server version compatibility** nếu thao tác có rủi ro dữ liệu.
5. Test rule ordering khi user vừa thuộc “allowlist internal” vừa thuộc “blocked device”.
6. Một urgent **global kill** phải thắng allowlist/experiment trong chính sách.

Không sửa điều kiện bằng cách hardcode nhiều chuỗi model dễ sai nếu SDK chuẩn đã có; nhưng **không giả provider nào cũng phân loại ABI/OS giống nhau**.

## 5. Kotlin/Android: đánh giá flag an toàn trong Compose và WorkManager

### 5.1. Phân tầng cấu trúc

```text
Compose screen / ViewModel
       |
       v
FeaturePolicy.evaluate(snapshot, user, operation)
       |
       +-- app built-in defaults / locally activated snapshot
       +-- runtime auth/permission/account checks
       +-- server-admission authoritative response
       |
       v
Domain use case -> Room outbox -> WorkManager -> authorized API

Remote config adapter
  -> validates provider/environment/typed values
  -> emits immutable snapshot
  -> does NOT write business SYNCED status itself
```

Điểm quan trọng: **SDK flag service không nên điều khiển trực tiếp DB migration hoặc transaction**. Domain use case nhận **quyết định có kiểu** và lưu những thông tin cần để retry, kiểm toán. Cả màn hình lẫn Worker nên dùng cùng chính sách business, không mỗi nơi đọc một key remote theo cách khác nhau.

### 5.2. Policy Kotlin thuần với quyết định có lý do

```kotlin
data class FlagSnapshot(
    val revision: Long,
    val enabled: Boolean,
    val globalKill: Boolean,
    val expiresAtEpochMillis: Long,
    val targetedAccountId: String?
)

data class CurrentSession(
    val accountId: String,
    val generation: Long,
    val authorized: Boolean
)

data class UploadOperation(
    val operationId: String,
    val ownerAccountId: String,
    val userApprovedUpload: Boolean,
    val appProtocolSupportsV2: Boolean
)

enum class BlockReason {
    KILLED, STALE_CONFIG, WRONG_ACCOUNT,
    NOT_AUTHORIZED, NO_CONSENT, INCOMPATIBLE, NOT_TARGETED
}

sealed interface UploadV2Decision {
    data class Allowed(
        val flagRevision: Long,
        val sessionGeneration: Long
    ) : UploadV2Decision

    data class Blocked(val reason: BlockReason) : UploadV2Decision
}

fun evaluateUploadV2(
    flag: FlagSnapshot,
    session: CurrentSession?,
    operation: UploadOperation,
    nowEpochMillis: Long
): UploadV2Decision {
    if (flag.globalKill) {
        return UploadV2Decision.Blocked(BlockReason.KILLED)
    }
    if (nowEpochMillis >= flag.expiresAtEpochMillis) {
        return UploadV2Decision.Blocked(BlockReason.STALE_CONFIG)
    }
    if (session == null ||
        session.accountId != operation.ownerAccountId
    ) {
        return UploadV2Decision.Blocked(BlockReason.WRONG_ACCOUNT)
    }
    if (!session.authorized) {
        return UploadV2Decision.Blocked(BlockReason.NOT_AUTHORIZED)
    }
    if (!operation.userApprovedUpload) {
        return UploadV2Decision.Blocked(BlockReason.NO_CONSENT)
    }
    if (!operation.appProtocolSupportsV2) {
        return UploadV2Decision.Blocked(BlockReason.INCOMPATIBLE)
    }
    if (!flag.enabled ||
        (flag.targetedAccountId != null &&
            flag.targetedAccountId != session.accountId)
    ) {
        return UploadV2Decision.Blocked(BlockReason.NOT_TARGETED)
    }
    return UploadV2Decision.Allowed(
        flagRevision = flag.revision,
        sessionGeneration = session.generation
    )
}
```

**Mã này chỉ là policy minh họa.** Nó giả sử snapshot đã được **validated/authenticated** bởi lớp adapter, giờ lấy từ clock phù hợp và trạng thái authorized phản ánh phiên hiện thời. **Không thay authorization server**; targetedAccountId chỉ là test placeholder, không phải cơ chế phân nhóm production 5/20%. Với remote flag provider, nên lấy evaluation/targeting từ provider hoặc authoritative backend, không xây lại logic khác rồi mong trùng.

### 5.3. Kiểm race sau suspend/await

Khi coroutine tạm dừng vì mạng, user A có thể logout và B login. Một đoạn code như sau **không an toàn**:

```kotlin
// Sai: global currentToken có thể đã thuộc account B khi worker A resume.
val operation = dao.nextPendingForAccount("A")
val token = globalAuth.currentToken
api.postReceipt(operation, token)
```

Hướng đúng:

1. Đọc operation owner và **current session generation**.
2. Kiểm flag/authorization/cancellation tại **checkpoint trước request**.
3. Lấy **token thuộc chính account owner**, không lấy global token thiếu scope.
4. Backend xác thực token/resource owner/operationId/idempotency.
5. Khi response về, **transactionally revalidate owner/session and operation state** trước ghi local ACK.
6. Nếu session đổi, park operation đúng account, không cập nhật UI của B.

**TOCTOU vẫn tồn tại** giữa client check và send; security boundary bắt buộc ở backend. WorkManager cancellation cũng không bảo đảm server transaction chưa commit, nên cần lost-ACK reconciliation.

### 5.4. Unit tests cho chính sách

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class UploadV2PolicyTest {
    private val snapshot = FlagSnapshot(
        revision = 12,
        enabled = true,
        globalKill = false,
        expiresAtEpochMillis = 10_000,
        targetedAccountId = "A"
    )
    private val session = CurrentSession(
        accountId = "A", generation = 5, authorized = true
    )
    private val operation = UploadOperation(
        operationId = "op-42",
        ownerAccountId = "A",
        userApprovedUpload = true,
        appProtocolSupportsV2 = true
    )

    @Test fun globalKillOverridesTargeting() {
        val result = evaluateUploadV2(
            snapshot.copy(globalKill = true), session, operation, 9000
        )
        assertEquals(
            UploadV2Decision.Blocked(BlockReason.KILLED), result
        )
    }

    @Test fun staleOnIsNotAllowedToStartNewV2() {
        val result = evaluateUploadV2(snapshot, session, operation, 10_000)
        assertEquals(
            UploadV2Decision.Blocked(BlockReason.STALE_CONFIG), result
        )
    }

    @Test fun accountSwitchBlocksOldOperation() {
        val b = session.copy(accountId = "B", generation = 6)
        val result = evaluateUploadV2(snapshot, b, operation, 9000)
        assertEquals(
            UploadV2Decision.Blocked(BlockReason.WRONG_ACCOUNT), result
        )
    }

    @Test fun eligibleOperationIncludesRevisionAndGeneration() {
        val result = evaluateUploadV2(snapshot, session, operation, 9000)
        assertTrue(result is UploadV2Decision.Allowed)
        assertEquals(
            UploadV2Decision.Allowed(12, 5), result
        )
    }
}
```

Unit tests chỉ chứng minh **hàm quyết định theo input mẫu**. Cần thêm tests Room/HTTP/WorkManager, remote adapter, invalid config, offline/OS, race và backend idempotency.

### 5.5. Compose/ViewModel không được kích hoạt nghiệp vụ trong recomposition

Một anti-pattern:

```kotlin
@Composable
fun BadUploadScreen(flagEnabled: Boolean) {
    if (flagEnabled) {
        uploadReceiptNow() // Sai: có thể gọi lại khi Compose recomposition.
    }
}
```

Phương án tốt: ViewModel/UseCase thực hiện side effect từ **user intent** hoặc explicit event, idempotent operation ID; `StateFlow`/Compose chỉ render:

```kotlin
data class UploadUiState(
    val v2Available: Boolean,
    val pendingCount: Int,
    val message: String?
)

@Composable
fun UploadScreen(
    state: UploadUiState,
    onUploadClick: () -> Unit
) {
    Column {
        Text("Đang chờ đồng bộ: " + state.pendingCount)
        if (state.v2Available) {
            Button(onClick = onUploadClick) {
                Text("Đồng bộ ảnh")
            }
        } else {
            Text(state.message ?: "Tạm dừng đồng bộ ảnh mới")
        }
    }
}
```

Ví dụ Compose đòi các import `@Composable`, `Column`, `Text`, `Button` theo dependency thực; đoạn này minh họa separation of concerns, **không phải source file đầy đủ để build**. ViewModel còn phải xử lý lifecycle/re-subscription và StateFlow distinct/atomic state.

### 5.6. WorkManager với flag OFF

Khi Worker được cấp chạy:

```text
Read durable pending operation (Room transaction).
Read current account session and valid config snapshot.
If global kill or no authorization:
    keep operation PENDING/BLOCKED, do not mark SYNCED.
    return an appropriate WorkManager Result for scheduling policy.
If config allows v2:
    perform operation with stable operation ID, backend verifies auth.
If backend ACK:
    atomically mark SYNCED with revision.
If transient network/503:
    retry/backoff according to policy; no retry storm.
If 401/403 or logout:
    wait for explicit re-auth/consent, not retry with account B.
```

**Quan trọng:** Trả `Result.success()` khi worker đã **ghi bền trạng thái BLOCKED** có thể hợp lệ về mặt scheduler nhưng không có nghĩa phiếu được đồng bộ. Tùy business, dùng `Result.retry()` hoặc enqueue lại khi config/network thay; **đừng retry vô hạn mỗi vài giây chỉ vì flag OFF**. WorkManager là công cụ lập lịch với các ràng buộc OS, không hứa worker chạy tức thì. Tham khảo [Android Developers — Persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).

### 5.7. Luồng nâng cấp và dữ liệu lưu trữ

Một app v5.1 đã lưu 100 phiếu với `protocolVersion=1`, sau update v5.2 bật v2 cho 5%:

- Không chuyển mọi phiếu v1 sang v2 chỉ vì flag mới ON.
- Nếu converter/migration có tác dụng phụ, test **từng phiên bản schema và crash boundary**.
- Nếu v2 lỗi, tắt việc **tạo operation v2 mới**; những operation đã tạo v2 phải có **drain/compatibility/abort path**.
- Không xóa attachment khi OFF; upload trạng thái pending/stale/conflict phải hiển thị rõ.
- Chỉ server-authoritative ACK được đổi trạng thái phiếu thành SYNCED.

### 5.8. Remote Config adapter riêng

Với Firebase Remote Config trên Android, một integration thật sẽ:

- Đặt default values trước khi fetch (ví dụ bằng resource XML/default map).
- Fetch/activate đúng lifecycle, handle exceptions/throttling.
- Dùng typed accessors như `getBoolean`, kiểm key environment/config schema nếu cần.
- Có optional real-time listener khi foreground; dispose listener theo lifecycle.
- Đổi thành **immutable domain snapshot** và publish tới ViewModel/worker.
- Không gọi Firebase SDK trong domain policy unit test.

Tên API/SDK task phụ thuộc phiên bản Firebase BoM/Remote Config đang dùng; áp dụng phải kiểm [Firebase Android getting started](https://firebase.google.com/docs/remote-config/android/get-started). Một `getBoolean` trả false do key missing/default không đồng nghĩa `globalKill=true`; cần **phân biệt absent/invalid/stale state** nếu nghiệp vụ cần.

## 6. Swift/iOS: actor, lifecycle và feature flag theo account

### 6.1. Vì sao actor hữu ích?

Trong Swift concurrency, UI và background tasks có thể cùng yêu cầu snapshot. Một actor cung cấp **chỗ tuần tự hóa cập nhật trạng thái nội bộ**; nó không tự giải quyết mạng, authorization hoặc vấn đề diễn ra giữa các lần `await`.

```swift
import Foundation

struct IOSFeatureSnapshot: Sendable {
    let revision: Int
    let uploadV2Enabled: Bool
    let globalKill: Bool
    let expiresAt: Date
    let accountScope: String?
}

enum IOSUploadV2Decision: Equatable {
    case allowed(revision: Int, sessionGeneration: Int)
    case killed
    case stale
    case wrongAccount
    case unauthorized
    case missingConsent
    case incompatible
    case notTargeted
}

struct IOSSession: Sendable {
    let accountId: String
    let generation: Int
    let authorized: Bool
}

struct IOSUploadOperation: Sendable {
    let id: String
    let ownerAccount: String
    let consentForUpload: Bool
    let supportsProtocolV2: Bool
}

func evaluateIOSUploadV2(
    snapshot: IOSFeatureSnapshot,
    session: IOSSession?,
    operation: IOSUploadOperation,
    now: Date
) -> IOSUploadV2Decision {
    guard !snapshot.globalKill else { return .killed }
    guard now < snapshot.expiresAt else { return .stale }
    guard let session,
          session.accountId == operation.ownerAccount else {
        return .wrongAccount
    }
    guard session.authorized else { return .unauthorized }
    guard operation.consentForUpload else { return .missingConsent }
    guard operation.supportsProtocolV2 else { return .incompatible }
    guard snapshot.uploadV2Enabled else { return .notTargeted }
    if let scope = snapshot.accountScope,
       scope != session.accountId {
        return .notTargeted
    }
    return .allowed(
        revision: snapshot.revision,
        sessionGeneration: session.generation
    )
}

actor IOSFeatureStore {
    private var current: IOSFeatureSnapshot

    init(bundledDefault: IOSFeatureSnapshot) {
        self.current = bundledDefault
    }

    func snapshot() -> IOSFeatureSnapshot {
        current
    }

    // Call only after provider/environment/schema validation upstream.
    @discardableResult
    func activateIfNewer(_ candidate: IOSFeatureSnapshot) -> Bool {
        guard candidate.revision > current.revision else {
            return false
        }
        current = candidate
        return true
    }
}
```

Hàm/actor dùng **revision và Date giả định của custom envelope**, không mặc định Apple/Firebase có monotonic signed revision theo cách này. App thật cần xác minh nguồn config, rollback strategy, account/environment scoping và policy clock. `Date` có thể sai khi user đổi giờ nên **server-side security/entitlement không được dựa vào Date thiết bị**.

### 6.2. Một test Swift xác nhận global kill

```swift
import XCTest

final class IOSUploadFlagTests: XCTestCase {
    func testKillWinsOverValidAccountAndEnabledFlag() {
        let flag = IOSFeatureSnapshot(
            revision: 42,
            uploadV2Enabled: true,
            globalKill: true,
            expiresAt: Date(timeIntervalSince1970: 5_000),
            accountScope: "A"
        )
        let session = IOSSession(
            accountId: "A", generation: 6, authorized: true
        )
        let operation = IOSUploadOperation(
            id: "op-12", ownerAccount: "A",
            consentForUpload: true,
            supportsProtocolV2: true
        )
        XCTAssertEqual(
            evaluateIOSUploadV2(
                snapshot: flag,
                session: session,
                operation: operation,
                now: Date(timeIntervalSince1970: 4_000)
            ),
            .killed
        )
    }
}
```

Đây là unit test policy, chưa dùng real `BGTaskScheduler`, `URLSession` hay user credentials; cần additional integration/device tests để chứng minh hiệu ứng đầy đủ. Nếu target Swift compiler khác, chỉnh concurrency annotations/APIs theo version thực.

### 6.3. SwiftUI updates ở ranh giới phù hợp

Trong SwiftUI, một remote flag đổi khi view đang sống có thể khiến `body` render lại. Tương tự Compose:

- **Không gửi HTTP request trong `body`**.
- ViewModel/observable state chỉ phản ánh `canStartUploadV2` và status hiện có.
- Tác vụ do user chọn dùng **explicit action** và domain use case.
- Một màn hình form đang nhập nên giữ draft và focus khi flag đổi OFF.
- Sử dụng `@MainActor`/main thread cho state thay đổi trên UI; không để network callback cập nhật actor/UI tùy tiện.
- Trạng thái **PENDING** phải hiển thị dù nút Upload V2 tạm ẩn.

### 6.4. iOS background task và cấu hình mới

Một BGProcessingTask có thể được lên lịch khi flag ON rồi **được iOS cho chạy sau khi flag OFF**. Khi handler được gọi, nó phải **re-evaluate policy/authorization** và chọn behavior an toàn; task expiration handler cần cancel/park work với persisted state. Không coi `earliestBeginDate` là deadline được OS cam kết. Xem [Apple BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) và [URLSession background transfers](https://developer.apple.com/documentation/foundation/urlsessionconfiguration).

Với background file transfer, một request có thể **hoàn tất tại server** sau khi app UI tắt flag. Khi app được đánh thức lại, phải reconcile **operation ID/server receipt** để tránh gửi trùng. Một kill switch của client **không thể thu hồi transaction đã commit**.

### 6.5. Scene/activity lifecycle

- App đi background: listener foreground có thể dừng; không phụ thuộc update ngay.
- App resume: lấy activated snapshot và re-evaluate permission/session.
- App bị kill: những flags cần dùng phải có bundled/cached fallback an toàn.
- Split screen/iPad đa cửa sổ: các scenes có thể có UI state riêng nhưng **business flags/account policy** cần cùng nguồn logic.
- Logout A rồi login B: hủy các observers hoặc thay context, revalidate worker; không hiển thị assignment A của B.
- App restored sang thiết bị khác: cache/config không được coi là credential/entitlement.

### 6.6. Firebase iOS hoặc vendor flag SDK

Một adapter production có thể:

1. Set bundled defaults.
2. Load/activate cached values theo strategy đã chọn.
3. Fetch không chặn startup; dùng real-time listener khi phù hợp.
4. Validate types/key/environment, metadata snapshot.
5. Switch SDK evaluation context khi account đổi; **không leak A IDs**.
6. Dispatch UI changes ở MainActor.
7. Hủy/đăng ký listeners theo lifecycle, tránh duplicate observers.
8. Gắn event exposure chỉ khi action v2 thực sự xảy ra và được phép gửi telemetry.

Nguồn: [Firebase iOS Remote Config](https://firebase.google.com/docs/remote-config/ios/get-started) và [LaunchDarkly iOS SDK](https://launchdarkly.github.io/ios-client-sdk/Classes/LDClient.html). Cần kiểm current SDK APIs và privacy/data collection; mẫu trên **không giả chúng có cùng loading/context APIs**.

### 6.7. Cùng flag nhưng UI và backend có thể thấy khác nhau

Android 5.2 và iOS 5.2 có thể kích hoạt remote values ở thời điểm khác nhau; một backend service có thể đã đổi flag trước. Đừng đặt invariant “mọi bên đánh giá cùng thời điểm”. Thay vào đó xác định:

- **Backend authoritative** cho quyền, protocol acceptance, quota, commit.
- **Client best effort** cho UX/side effect mới trước request.
- **Versioned operation protocol** và server compatibility.
- **Observability** ghi config revision/variant client đã thấy, không chứa raw identity.
- **Time bounds** cho sự bất đồng mà hệ thống có thể phục hồi.

## 7. Backend và offline data plane: kill switch phải có điểm chặn nghiệp vụ

### 7.1. Control plane và data plane

**Control plane** là nơi operator thay đổi flag, phân phối config và ghi audit. **Data plane** là nơi request upload, database commit, thanh toán, entitlement hoặc thông báo thực sự diễn ra. Với ứng dụng mobile, control plane có thể chậm/mất mạng nhưng data plane vẫn phải thực hiện **security checks**.

```mermaid
sequenceDiagram
    actor Oncall as On-call
    participant Console as Feature flag control plane
    participant App as Android/iOS app
    participant Outbox as Durable local outbox
    participant API as Backend admission
    participant DB as Business DB
    Oncall->>Console: Publish new revision v43: upload_v2=OFF
    Console-->>App: Best-effort update (may be delayed/offline)
    App->>Outbox: Preserve pending operations and protocol version
    App->>API: Old cached ON may still send v2 op O42
    API->>API: Authorize account; check global server kill and protocol
    alt New v2 work blocked
        API-->>App: Explicit paused/retryable response
        App->>Outbox: Keep O42 PENDING, visible to user
    else Already committed op O42
        API->>DB: Idempotent lookup by account + operationId
        DB-->>API: Existing authorized commit/revision
        API-->>App: Confirm already committed result
        App->>Outbox: SYNCED only after verified result
    end
```

**Sơ đồ mang tính khái niệm:** Khi kill ở backend, branch “already committed” cần được hỗ trợ qua **reconciliation/idempotency endpoint** ngay cả khi không chấp nhận operation mới. Nếu chặn mọi request bao gồm cả hỏi trạng thái, các app offline cũ có thể kẹt PENDING vĩnh viễn. Thiết kế admission và reconciliation là hai đường khác nhau.

### 7.2. Ba hành vi khi tắt upload

| Dòng công việc | Quy tắc khi flag OFF | Rủi ro cần phòng |
|---|---|---|
| **Operation mới chưa lưu** | UI ẩn nút hoặc offer lưu local, backend không nhận v2 mới | Không làm mất biểu mẫu |
| **PENDING chưa gửi** | Giữ local, hiển thị “chờ”, retry khi được phép | Không mark SYNCED giả |
| **IN_FLIGHT có thể đã commit** | Reconcile qua stable op ID; cân nhắc drain nếu an toàn | Duplicate/lost ACK |
| **Server đã commit** | Không hoàn tác bằng flag | Hậu quả business phải có compensating action riêng |
| **Conflict** | Hướng dẫn xử lý dữ liệu, không overwrite | Lost updates/data leakage |
| **Token hết hạn/logout** | Park theo account; yêu cầu reauth | Không mượn token account khác |

Một flag OFF **không phải lệnh xóa**, kể cả dữ liệu liên quan tính năng bị lỗi. Nếu dữ liệu nhạy cảm bị thu thập không được phép, dừng data flow và xử lý sự cố/retention theo policy; cũng không tự xóa chứng cứ cần điều tra.

### 7.3. Contract API minh họa cho paused operations

```json
{
  "error": {
    "code": "UPLOAD_V2_PAUSED",
    "retryable": true,
    "retryAfterSeconds": 900,
    "operationId": "OP_EXAMPLE_42"
  }
}
```

Body là **ví dụ ứng dụng**, không có chuẩn HTTP bắt buộc cho trường `retryable`. Server có thể dùng 503 với `Retry-After` khi phù hợp, hoặc 409/423/custom business code tùy contract, nhưng phải được thỏa thuận với Android/iOS clients. Đừng trả HTTP 200 “success” nếu chưa commit chỉ để dashboard trông xanh; cũng đừng dùng 401 cho maintenance mode vì app sẽ liên tục xin đăng nhập.

### 7.4. Lưu tính tương thích khi nâng protocol

Đường v1 và v2 có thể có định dạng khác:

```text
v1:
  POST /receipts (single attachment)
v2:
  POST /upload-sessions
  PUT /upload-sessions/<session-id>/chunks
  POST /upload-sessions/<session-id>/commit
```

Khi tắt v2:

1. Dừng **tạo v2 sessions mới** ở backend.
2. Quyết định có **cho hoàn tất/drain sessions cũ** không. Nếu lỗi là corrupting chunks, có thể phải **pause toàn bộ commit v2**.
3. Cho phép **query trạng thái/rollback checkpoint** có authorization.
4. Client giữ manifest/chunk references bền vững và operation ID.
5. Chỉ chuyển sang v1 khi có converter đã test tương thích; không gửi một chunk v2 như payload v1.
6. Giữ backend v1 đủ lâu cho user v5.1/v5.2 còn đang offline.

Không thể “turn OFF” rồi giả toàn bộ dữ liệu v2 tự trở thành dữ liệu v1. Expand/contract schema và compatibility testing phải được thực hiện trước rollout.

### 7.5. Idempotency, lost ACK và kill switch

Giả sử:

```text
T0  App A creates receipt R9, stable operation ID O9.
T1  App POST O9 to backend.
T2  Backend commits O9 once.
T3  Network drops ACK; app marks O9 PENDING.
T4  Operator disables upload v2 due to error spike.
T5  App retries O9 with same account and same operation ID.

Correct:
    server recognizes already committed O9,
    returns authorized commit result without second business transaction,
    app marks SYNCED on authenticated ACK/reconciliation.

Wrong:
    app generates O10 because flag changed,
    server treats O10 as another receipt,
    duplicate records created.
```

Một index unique local chỉ bảo vệ database local; **server cần atomic idempotency key/transaction** theo account/operation. Server phải bảo vệ tenant isolation và xử lý same-key/different-payload conflict. Không trộn flag revision vào operation ID nếu khiến retry đổi identity.

### 7.6. Circuit breaker bổ sung chứ không thay flag

Một **circuit breaker** có thể mở khi downstream lỗi tăng, dừng gọi tạm thời, rồi kiểm tra ở half-open state. Feature flag có thể **chỉ định policy/kill dài hơn**, nhưng circuit breaker phản ứng ở data plane trước cả khi console/operator nhận alert. Cần:

- Timeout/budget hợp lý.
- Per-dependency circuit, không ngắt toàn ứng dụng vì một SDK analytics lỗi.
- Bounded retries với exponential backoff/jitter.
- Backend admission/rate limiting ở đúng layer.
- Degraded UX có thông báo trung thực.
- Theo dõi **queue age/backlog** thay vì chỉ tỷ lệ HTTP success.

Nếu tắt upload và workers đồng loạt retry mỗi giây, **kill switch còn tạo retry storm**. Tính toán backlog/recovery capacity trước khi mở lại.

### 7.7. Thanh toán, quyền lợi và dữ liệu riêng tư

Các hành vi **không đảo ngược** như thu tiền, tạo đơn, gửi push tới người khác hoặc upload dữ liệu nhạy cảm không thể rollback bằng boolean. Ví dụ `premium_export_enabled=false` có thể ẩn entry point nhưng:

- Không xóa quyền đã mua/đang có hiệu lực.
- Không tự hủy subscription/refund.
- Backend vẫn xác minh purchase/receipt/store state.
- Phải phân biệt grace period, billing retry, revoked purchase theo nền tảng.
- Các request từ client cũ vẫn phải bị server authorization kiểm.
- Một privacy kill cần dừng **thực tế gửi dữ liệu**, không chỉ ẩn UI.

Không dùng remote flag để bypass App Store/Google Play review, payment policies, runtime permissions hoặc user consent.

### 7.8. Nguy cơ flag service cũng bị lỗi

Nếu hệ thống flag backend unavailable, một “emergency kill” đặt trên chính dịch vụ đó có thể **không phát được**. Cần cơ chế khôi phục:

- Bundled safe defaults cho code mới.
- Cache/TTL và last-known-good values có validation.
- **Server hard policy override** tại lớp thực thi hoặc edge khi có thể.
- Operational runbook có đường can thiệp đúng quyền nếu flag provider không hoạt động.
- Không làm dependency flag client thành yêu cầu bắt buộc để **mở app offline hoặc xem phiếu đã lưu**.
- Kiểm dự phòng/multi-region nếu business RTO yêu cầu.

Không coi Remote Config là hệ thống **chịu trách nhiệm cuối** cho fraud prevention, access control hoặc emergency data-processing ban; nó là một trong nhiều lớp.

## 8. Quan trắc feature flags: metric phải trả lời câu hỏi nhân quả

### 8.1. Telemetry căn bản

Một event privacy-safe nên có:

```json
{
  "event": "upload_v2_started",
  "platform": "android",
  "appBuild": "520",
  "osMajor": "15",
  "flagKey": "photo_upload_v2_enabled",
  "flagRevision": 482,
  "variation": "ON",
  "experimentId": "EXP_EXAMPLE_24",
  "operationType": "receipt_photo_upload",
  "outcome": "PENDING",
  "clientEvaluationSource": "activated_cache"
}
```

Không gắn raw email, access token, GPS, tên file ảnh hoặc nội dung phiếu vào event để “dễ debug”. `operationId` nếu cần correlate phải được xử lý theo privacy/account policy, có thể dùng token ngắn hạn/pseudonymous ID; **hash không tự đồng nghĩa vô danh**. Tuân theo App Privacy/Data Safety disclosures và user opt-out nếu telemetry được thu thập.

### 8.2. Sáu loại sự kiện riêng

| Event | Khi ghi | Giúp trả lời |
|---|---|---|
| `assignment` | Account được phân vào cohort | Ai thuộc rollout? |
| `evaluation` | Code kiểm một flag | Config nào đang được dùng? |
| `activation` | Snapshot được áp dụng | Khi nào thiết bị nhận OFF? |
| `exposure` | User/operation thật sự dùng treatment | Ai đã chịu tác động? |
| `operation_result` | Backend ACK/retry/conflict | Business có hoàn tất? |
| `incident_action` | On-call đổi ramp/kill | Điều gì đã được thao tác và khi nào? |

Một user có thể được assigned ON nhưng chưa bao giờ dùng feature; một lần mở app có thể evaluate cờ nhiều lần do Compose/SwiftUI rerender. **Không đếm mỗi lần evaluation thành một exposure**; thiết kế dedupe logic phù hợp thí nghiệm.

### 8.3. Metric Android/iOS nên theo dõi

| Metric | Định nghĩa thực hành | Lỗi thường gặp |
|---|---|---|
| **Crash-session rate** | Sessions có ≥1 crash / observed sessions | Lấy số raw crash events chia users |
| **Crash-free users** | Users không crash / observed users | So trực tiếp với crash-free sessions |
| **ANR rate** | ANR theo định nghĩa Play Vitals / mẫu số tương ứng | Cộng Vitals và Crashlytics như một nguồn |
| **API error rate** | Failed eligible API calls / eligible API calls | Không tách 401/409/503 |
| **p95 request latency** | Phân vị thứ 95 của tập request được xác định | Tính p95 từ trung bình các máy |
| **Pending age p95** | Phân vị 95 của tuổi outbox PENDING còn tồn tại | Chỉ nhìn số phiếu pending |
| **Lost ACK ratio** | Acknowledgements lost / committed attempts (ước lượng qua reconciliation) | Trộn retry request với logical operations |
| **Duplicate business commits** | Duplicates confirmed / unique intended operations | Dùng HTTP retry count làm duplicate |
| **Feature exposure rate** | Actual treatment exposures / eligible opportunities | Dùng rollout percentage console |
| **Flag propagation latency** | Activation time − server publish time trên thiết bị quan sát được | Gọi “toàn bộ devices” khi chỉ foreground |
| **Privacy/security incident count** | Confirmed violations | Bình quân hóa hard stop |

Đối với **App Store crashes** có thể xem Xcode Organizer và MetricKit khi được tích hợp, đối với **Android** có Play Android Vitals/Crashlytics. Mỗi nguồn có collection windows, sampling và denominator riêng, nên **không so thẳng 20 crashes của Vitals với 15 crashes của Crashlytics** mà kết luận bên nào đúng/sai.

### 8.4. Segmentation trước khi so sánh

Nên phân đoạn:

- App version/build, Android/iOS/OS version, device model/ABI.
- Experiment/flag variant, **actual exposure** và activation source.
- Network class/offline state, storage pressure, battery/foreground/background.
- Account/tenant grouping **được ẩn danh hoặc pseudonymized đúng policy**.
- New install vs in-place upgrade, persisted pending operations.
- API backend region/version và feature-specific endpoint.
- Thời gian kể từ release/flag flip, và quality-of-service cohort.

Một crash spike của 5% rollout có thể tập trung vào một phiên bản OS. Nếu tính trung bình toàn bộ users, tín hiệu bị loãng. Ngược lại, chọn đúng một nhóm phát sinh lỗi rồi suy toàn cohort chắc chắn lỗi là **selection bias**.

### 8.5. Guardrail có ngưỡng, mẫu số và cửa sổ quan sát

Ví dụ **policy giả định**, không phải ngưỡng ngành:

```yaml
metricGuardrails:
  uploadV2Http5xx:
    threshold: "> 1.0%"
    denominator: "eligible v2 HTTP requests"
    window: "rolling 30 minutes"
    minSample: 1000
  uploadV2PendingAgeP95:
    threshold: "> 90 minutes"
    denominator: "pending v2 operations observed in cohort"
    window: "rolling 2 hours"
  confirmedLostReceipt:
    threshold: "> 0 confirmed cases"
    action: "HARD STOP"
  confirmedCrossAccountLeak:
    threshold: "> 0 confirmed cases"
    action: "SECURITY INCIDENT + HARD STOP"
```

Một guardrail **có thể dùng trong cùng cohort** để so với historical baseline hoặc randomized holdback; đừng so hai nhóm khác OS/network mà không kiểm confounders. Với sample nhỏ, điểm ước lượng thiếu ổn định; cần confidence intervals/decision policy, không mở ramp chỉ vì 0/4 failures.

### 8.6. Dashboard biểu diễn decision-making

Một bảng điều hành hữu ích:

| Thông tin | Trạng thái ví dụ | Quyết định |
|---|---|---|
| Release candidate | Android 520 / iOS 520 | Đúng đối tượng |
| Flag revision | 482 | Có thể truy dấu config |
| Target rollout | 5% eligible accounts | Không bằng 5% requests |
| Activation coverage | 83% eligible observed devices đã nhận revision | 17% chưa biết trạng thái |
| HTTP 5xx v2 | 2.4% / 1.2k req / 30 phút | Vượt giả định 1% |
| Pending age p95 | 110 phút | Vượt giả định 90 phút |
| Confirmed data loss | 0 | Vẫn phải kiểm |
| Unknown/legacy versions | 900 devices | Cần server hard stop |
| Kill switch | Server OFF, client best effort OFF | Theo dõi drain/reconcile |

Không dùng dashboard này làm bằng chứng về một sự cố thực; mọi giá trị là **tình huống giả định**. Tỷ lệ 83% chỉ trên **devices đã quan sát và đủ điều kiện**, không phải toàn bộ thiết bị có thể offline chưa gửi telemetry.

### 8.7. Tránh false improvement sau khi tắt feature

Khi flag OFF, số crash do v2 có thể giảm về 0 **vì không ai còn chạy v2**, không chứng minh bug đã sửa. Báo đồng thời:

- `v2 exposure count` giảm.
- Backlog/pending age thay đổi ra sao.
- Crash/error rate của **fallback v1** có bị tăng không.
- Service có hoàn tất hoạt động thiết yếu bằng cách nào?
- Các phiếu mất/duplicate đã được reconcile chưa?
- Có users không nhận OFF do offline/SDK cũ?

Khi mở lại, cần **fresh evidence sau sửa** và ramp nhỏ, không dựa vào crash=0 khi feature bị tắt.

### 8.8. Số liệu của config plane và app data plane

Control plane cần giám sát **publish success, version propagation, fetch failures/throttling, invalid response, SDK init errors, config activation latencies**. Data plane cần giám sát **business success, latency, retries, data integrity, auth/privacy**. Hai lớp bổ sung nhau; nếu control plane báo 100% successful publish nhưng 40% thiết bị offline, **business safety không thể suy từ publish success**.

## 9. Giảm blast radius và vận hành sự cố có kiểm soát

### 9.1. Blast radius không chỉ là phần trăm devices

Một release flag 5% có thể gây lỗi nặng ở tenant doanh nghiệp lớn hoặc làm tắc backend chung. Vì thế phải phân biệt:

- **Exposure scope:** số users/accounts/devices đã nhận treatment.
- **Operations scope:** số phiếu/giao dịch thực đi qua code v2.
- **Data impact:** số records/bytes/attachments bị mất, bị duplicate hoặc leak.
- **Infrastructure impact:** backend CPU, queues, retries, storage/egress cost.
- **Temporal impact:** thời gian kể từ lúc bật đến lúc chặn được side effects.
- **Cross-feature impact:** v2 chiếm DB locks/network pool làm tính năng cũ chậm.

Chỉ số “5% users ON” không giới hạn impacts vào 5% business traffic.

### 9.2. Risk-based flag strategy

| Mức rủi ro | Ví dụ | Guardrails phù hợp | Kế hoạch tắt |
|---|---|---|---|
| Thấp | Thay icon, mô tả màn hình | Visual regression, user feedback | Đổi UI fallback |
| Trung bình | Search UI mới | Crash, latency, conversion | Disable UI entry point |
| Cao | Upload ảnh offline mới | Pending age, 503, duplicate, data loss | Client OFF + server admission + reconcile |
| Rất cao | Payments, account auth, PII processing | Zero confirmed unauthorized effects, store/security approval | Hard stop authoritative; incident response |

Khi flag phụ thuộc transaction/payment/data retention, **chi phí rollback** có thể lớn hơn chi phí rollout chậm. Dùng feature flag là một biện pháp, không phải thay kiểm thử và review trước khi bật.

### 9.3. Runbook cấp độ 0–5 khi phát hiện incident

```text
0. Detect:
   monitor alert, support ticket, privacy/security signal.
1. Confirm scope:
   app versions, flag revision, OS, cohort, backend health,
   whether this is a confirmed hard data/security incident.
2. Contain:
   stop ramp, disable unsafe client path best effort,
   enforce server admission kill at authoritative endpoint.
3. Preserve:
   keep local drafts/outbox, redact evidence, audit flag changes.
4. Recover:
   reconcile committed operations, repair backend state,
   prepare safe rollback/forward hotfix.
5. Reopen:
   only after root cause and fixes verified, new approvals,
   small ramp with guardrails and observation windows.
```

Đừng đổi ON→OFF→ON liên tục để “thử xem có hết lỗi không” khi mỗi lần chuyển có thể ảnh hưởng dữ liệu offline/thu thập riêng tư. Giữ incident commander, change freeze và single owner khi rủi ro cao.

### 9.4. Điều gì xảy ra ngay sau “stop”?

Sau khi operator chọn STOP ở control plane:

1. **Audit log** ghi actor, flag, old/new values, scope, environment, reason, timestamp.
2. Backend dừng **tạo side effects mới** theo chính sách nếu có server-side gate.
3. Config client được publish nhưng **propagation là best effort**, cần theo dõi adoption.
4. Queues đang chạy có thể phải được **drain, cancel at checkpoint hoặc park**.
5. Tính năng UI chuyển degraded state khi app nhận giá trị OFF.
6. On-call kiểm **PENDING/ACK/duplicate/error rates** ở users đã bị ảnh hưởng.
7. Support có thông điệp trung thực, không hứa “đã hủy mọi upload” khi còn in-flight.

Nếu lỗi là **privacy leak**, ngoài kill còn cần xác định data đã gửi, người nhận, thời gian, retention/deletion và nghĩa vụ incident. Không chỉ tắt console rồi đóng ticket.

### 9.5. Kill switch drill trước sự cố

Một drill kiểm:

- Flag evaluation trong **fresh install/offline/cache stale**.
- Client **hủy/park operation** tại checkpoint an toàn.
- Backend admission từ chối operation mới nhưng cho phép **idempotent reconcile**.
- On-call quyền tắt global flag mà **không có quyền cấp subscription hay đọc PII**.
- Config revision được phân phối/ghi nhận theo OS và network.
- UI thông báo “Tạm dừng, phiếu đã được lưu, sẽ đồng bộ sau”.
- Re-enable không gây **retry storm** hoặc duplicate.
- Telemetry vẫn phân biệt config activated vs operation ACK.

Nếu drill khiến user mất phiếu, phải sửa **đường OFF** trước khi cho phép ramp lớn. Một kill switch không từng được thử chính là một nhánh code hiếm chạy đúng lúc căng thẳng nhất.

### 9.6. RTO không thể hứa vượt quá kết nối thực tế

Một incident target có thể là “backend ngừng nhận **new v2 commits** trong 2 phút sau khi incident commander bấm STOP” nếu server control plane có khả năng thực hiện điều đó và đã drill. Không thể hứa “mọi thiết bị mobile offline ngừng hiển thị v2 trong 2 phút”; cần phân biệt:

| Target | Có thể bảo đảm bằng gì? |
|---|---|
| Backend admission OFF trong 2 phút | Server-side policy propagation/health checks |
| User foreground nhận OFF sớm | Real-time config listener best effort |
| User offline ngay lập tức nhận OFF | **Không thể bảo đảm qua remote fetch** |
| In-flight payment được hoàn tác | Compensating transaction/refund process riêng |
| Phiếu offline không mất | Local persistence/invariants/tested fallback |
| Client cũ không gửi data trái phép | Backend authorization/admission, server compatibility |

Service-level objectives phải được viết theo **tầng thực thi**, không theo mong muốn từ console.

### 9.7. Phân quyền thay đổi và phê duyệt ramp

Thiết kế quyền theo mức ảnh hưởng:

| Actor | Có thể làm | Không nên được mặc định phép |
|---|---|---|
| Developer | Tạo cờ/tạo draft, test staging | Bật 100% production không review |
| On-call | **Tắt khẩn cấp** theo policy, annotate incident | Tạo entitlement/giá, mở tracking |
| Release manager | Tăng ramp sau guardrails và approval | Đọc production PII không cần thiết |
| Security/privacy owner | Duyệt xử lý dữ liệu/incident và hard stop | Sửa source/production secrets tùy tiện |
| CI bot | Áp config đã được reviewed/attested | Nhận untrusted PR commands để bật prod |
| Auditor | Đọc change history và release evidence | Chỉnh flag hoặc xóa audit log |

**Tắt khẩn cấp** thường cần thao tác nhanh nhưng vẫn audit/notification; **mở lại sau sự cố** có thể yêu cầu hai người phê duyệt và evidence mới. Quy tắc cụ thể do tổ chức đặt, không phải mọi vendor tool tự có.

### 9.8. Đừng nhầm staged app rollout và feature rollout

**Google Play staged rollout/App Store phased release** phân phối binary; **feature flag rollout** điều khiển hành vi đã có trong binary. Chúng có **tốc độ, khả năng pause và dân số khác**. Ví dụ:

- App 5.2 đã đến 40% devices qua store.
- Flag v2 chỉ ON cho 5% eligible accounts trong 5.2.
- Khi ON→OFF, binary 5.2 vẫn có trên thiết bị.
- Khi pause store rollout, users đã nhận 5.2 không tự trở về 5.1.
- Hotfix mới vẫn phải qua ký/kiểm thử/distribution; không thể flag-revert bytecode đã phát hành.

Không lấy “40% devices ở store rollout” làm mẫu số chính xác cho “5% users đã exposure v2” nếu không có mapping giữa hai cohorts.

### 9.9. Re-enable sau khi khắc phục lỗi

Phục hồi không phải chỉ bật flag trở lại 100%:

1. Xác nhận root cause: source/SDK/backend/OS cohort.
2. Sửa và kiểm đường OFF/ON, data compatibility, privacy.
3. Dọn queue sai hoặc repair có kiểm chứng, **không xóa dữ liệu đại trà**.
4. Test old binary→new binary nếu hotfix có mã mới.
5. Tạo revision mới, tăng ramp **nhỏ**, kích hoạt observability.
6. Theo dõi pending age, backlog draining và capacity.
7. Chỉ tăng scope khi owner/guardrails/approval đạt.

### 9.10. Định nghĩa trạng thái incident minh bạch

| Trạng thái | Ý nghĩa |
|---|---|
| `DETECTED` | Có tín hiệu, đang xác nhận |
| `CONTAINING` | Dừng ramp/server admission, chưa rõ toàn bộ tác động |
| `MITIGATED` | Không phát sinh thêm tác động theo bằng chứng đã thu |
| `RECOVERING` | Reconcile data/backlog/hotfix |
| `MONITORING` | Feature mở lại một phần, quan sát guardrails |
| `RESOLVED` | Nguyên nhân và phục hồi được kiểm xác; postmortem có owner |

Đừng ghi `RESOLVED` chỉ vì console đang OFF. Nếu đã gửi nhầm ảnh/GPS hoặc tạo duplicate payment, phải xử lý hậu quả nghiệp vụ/riêng tư tiếp.

## 10. CI, cấu hình và quy trình phát hành feature flag

### 10.1. Thay đổi config cũng là thay đổi production

Flag server-side có thể đổi behavior hàng nghìn thiết bị **không cần App Store/Play build mới**, nên phải coi đây là **production change**:

- Version và review target rule/variation.
- Unit/contract tests cho combinational rules.
- Manifest có owner, expiry, safe OFF behavior, telemetry.
- Staging/dev/prod environments tách, không phát hành nhầm.
- Approval cho ramp cao/nhạy cảm.
- Monitoring và rollback đã thiết kế.
- Audit log có actor, old/new values, timestamps, scope.
- Kịch bản hotfix khi code ON/OFF cùng có lỗi.

Không đưa một API key cho flag control plane production vào app binary; client SDK keys/client-side IDs có trust model riêng do vendor công bố. **Admin write tokens/SDK secrets dành server** phải được giữ ở restricted environment.

### 10.2. Threat model

| Threat | Tác động | Kiểm soát |
|---|---|---|
| Attacker sửa client flag thành ON | Mở UI/attempt unauthorized API | Server-side authorization |
| SDK flag token lộ | Targeting/telemetry abuse theo scope | Client-safe IDs, secret scoping, vendor controls |
| PR script có prod admin credentials | Đổi 100% rollout hoặc exfiltrate settings | CI trust boundary/least privilege |
| Config nhầm staging trên production | Feature/endpoint sai | Environment ID/signature validation |
| Replay config revision cũ | Khôi phục ON không an toàn | Revision ordering/signed policy nếu custom |
| TTL dùng device clock bị sửa | Bypass local stale check | Backend security/time authority |
| Flag payload chứa PII | User targeting data leak | Data minimization/privacy review |
| Kill control plane unavailable | Không tắt được v2 trên client | Server emergency override |
| Không ai chịu trách nhiệm | Flags sống lâu, dead branch | Owner/expiry inventory/cleanup |

Flag trên thiết bị **không phải cơ chế anti-tamper cho quyền truy cập**. Một attacker có thể patch binary, hook function hoặc giả network; mọi việc có giá trị phải được backend kiểm.

### 10.3. Cấu hình cần schema/type/limit

Không cho arbitrary JSON payload phát hành mà không validate:

```text
photo_upload_v2_enabled: Boolean, default OFF.
photo_chunk_bytes: Integer, allowed 256 KiB..4 MiB.
retry_backoff_seconds: Integer, allowed 30..3,600.
rollout_percent: Integer, allowed 0..100.
supported_protocol: Enum {v1, v2}.
cohort_salt: Versioned opaque string, no user PII.
environment: Enum {dev, staging, prod}, must match build.
```

Một giá trị `photo_chunk_bytes=-1` hoặc chuỗi `"true"` parse sai phải bị reject/fallback, không được đi tới code native và crash. Khi kiểu/envelope thay, phải giữ backward compatibility cho clients cũ hoặc dùng **minAppVersion gate**.

### 10.4. Test ma trận của flag states

Không chỉ kiểm `ON` và `OFF`. Với mỗi feature rủi ro:

| Trục | Giá trị cần xét |
|---|---|
| Config | default, cached ON, cached OFF, fresh ON, fresh OFF, malformed, expired |
| Network | online, offline, high latency, throttled, 401, 503 |
| App state | fresh install, upgraded, background, killed/relaunched, multiwindow |
| Auth | signed out, A, A→B, expired token, revoked access |
| Operation | never started, draft, PENDING, IN_FLIGHT, ACK lost, SYNCED, CONFLICT |
| Device | Android API/ABI, iOS version, low memory/storage |
| Permission | camera denied, location reduced/revoked, ATT denied |
| Server | v1 allowed, v2 active, new v2 blocked, reconcile allowed, downstream unhealthy |

Đừng nhân toàn bộ Cartesian product rồi coi đó là số test tối thiểu; chọn **risk-based pairwise + hard invariant fault injection**. Các trường hợp **lost ACK, account switch, cache stale, kill giữa transaction, server stop và privacy leak** là bất biến trọng yếu cần test riêng.

### 10.5. Mẫu CI cố ý không publish

```yaml
name: feature-flag-release-review-example

on:
  workflow_dispatch:
    inputs:
      candidate_id:
        required: true
        type: string
      intended_rollout_percent:
        required: true
        type: number

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Refuse release until trusted verifiers are configured
        run: |
          echo "Validate approved candidate, schema, owner and expiry"
          echo "Run OFF/ON policy and backend idempotency gates"
          echo "Check production telemetry, privacy and blast radius"
          exit 1

  change-production:
    needs: verify
    environment: production
    runs-on: ubuntu-latest
    steps:
      - name: Require verified approval before changing flags
        run: |
          echo "Apply signed and reviewed config through restricted credentials"
          exit 1
```

Đây là **workflow skeleton**, không phải config chạy production. `exit 1` là cố ý để không ai copy rồi tưởng có thể tự bật cờ. Protected environment/reviewers/approval phải cấu hình tại CI provider; **tên environment trong YAML không tự bảo đảm phân quyền**. Admin flag-provider tokens tuyệt đối không có trong untrusted PR job.

### 10.6. Chuỗi bằng chứng cần cho một lần đổi cờ

```json
{
  "changeId": "FLAG-CHG-EXAMPLE-482",
  "environment": "production",
  "key": "photo_upload_v2_enabled",
  "fromPercent": 5,
  "toPercent": 0,
  "revision": 482,
  "candidateAppBuilds": ["android-520", "ios-520"],
  "incidentId": "INC-EXAMPLE-19",
  "operatorRole": "oncall-mobile",
  "approvedScope": "emergency-off",
  "serverAdmissionOffVerified": false,
  "clientActivationCoverageVerified": false,
  "outboxIntegrityVerified": false
}
```

File là **ví dụ, không phải attestation có giá trị**. Các trường false cố ý nhắc operator không được viết “mitigation complete” chỉ vì đã publish flag OFF. Audit thật cần authorized actor, immutable evidence, timestamps, before/after config digests, backend confirmation, telemetry và incident owner.

### 10.7. Feature flag cleanup là bước phát hành

Sau khi `receipt_ui_v2` ổn định và rollout 100% (với observation/approval):

1. Đánh dấu flag candidate for removal.
2. Kiểm **còn client cũ offline đang dùng branch OFF không**.
3. Loại targeting rules/experiments không còn hiệu lực.
4. Xóa dead code paths và tests tương ứng sau compatibility review.
5. Giữ operational kill switch riêng nếu tính năng còn có rủi ro vận hành thường trực.
6. Update docs/dashboard/audit inventory.
7. Regression test + phát hành binary mới theo quy trình.

Đừng xóa một flag còn cần cho **legacy clients** hoặc reset experiment key khi vẫn đang phân tích kết quả. Cũng đừng giữ mọi release flag mãi vì “sợ xóa”; cần lifecycle rõ.

## 11. Ma trận 100 mục tiêu kiểm thử feature flag và giảm tác động

Các mã `FLAG-001` đến `FLAG-100` là **mục tiêu kiểm thử, giám sát hoặc audit** cho một đợt release/incident. Không phải mọi mục là UI automated test; có mục là unit/domain, integration backend, OS device, load/reliability testing, privacy/security review và operational drill. Mỗi mục nên có **flag key/revision, app build, OS, account/context, feature/data state, expected oracle, link evidence và owner**. Ghi `N/A` chỉ khi chứng minh scope không áp dụng; thiếu chứng cứ là **UNKNOWN**, không tự PASS.

### 11.1. Định nghĩa cờ, safe defaults và lifecycle

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-001 | Flag được tạo không owner | Reject config/release review |
| FLAG-002 | Flag không có safe OFF behavior | Hard blocker cho feature rủi ro |
| FLAG-003 | Flag thiếu expiry/review-by | Governance warning/block theo policy |
| FLAG-004 | Bundled default mới cài lần đầu | App hoạt động offline/degraded an toàn |
| FLAG-005 | Default ON cho upload mới chưa test | Release risk gate FAIL |
| FLAG-006 | Flag bị rename, app cũ vẫn đọc key trước | Compatibility plan/both versions |
| FLAG-007 | Flag value type string thay Boolean | Reject malformed/fallback safe |
| FLAG-008 | Parameter vượt allowed range | Clamp/reject theo tested policy |
| FLAG-009 | Staging rule xuất hiện trong Production | Environment gate FAIL |
| FLAG-010 | Cờ release đã 100% lâu không cleanup | Owner removal plan và tests |

### 11.2. Fetch, activate, cache và offline

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-011 | Fetch thành công nhưng chưa activate | UI không tuyên bố đã dùng giá trị mới |
| FLAG-012 | Cache ON còn lại sau emergency OFF ở server | Backend admission vẫn chặn |
| FLAG-013 | Fresh install offline | Không crash hoặc xóa local data |
| FLAG-014 | Cache quá TTL | Không khởi tạo side effect v2 mới |
| FLAG-015 | Real-time listener không có khi background | Không đòi immediate update |
| FLAG-016 | Provider throttles fetch | Backoff, không retry storm |
| FLAG-017 | Config payload sai schema | Reject, flag decision UNKNOWN/OFF safe |
| FLAG-018 | Older revision đến sau newer | Không ghi đè config mới |
| FLAG-019 | App fetch OFF nhưng user đang nhập form | Activate ở checkpoint, giữ draft/focus |
| FLAG-020 | Device clock bị thay sai | Server auth/entitlement không bypass |

### 11.3. Bucketing, targeting và experiments

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-021 | User thuộc 5% ON qua stable bucket | Assignment ổn định theo test vectors |
| FLAG-022 | Ramp 5%→20% với same salt | Cohort 5% cũ vẫn included nếu monotonic |
| FLAG-023 | Thay rollout salt khi tăng ramp | Review reshuffle/contamination |
| FLAG-024 | Account A→B trên cùng thiết bị | Reevaluate context; không reuse A |
| FLAG-025 | Unauthenticated install ID reset | UX/cohort consequences documented |
| FLAG-026 | Tenant lớn thuộc 5% cohort | Request/operation blast radius measured |
| FLAG-027 | On-assignment không có exposure | Không đếm thành actual treatment use |
| FLAG-028 | Compose recomposition đánh giá flag 20 lần | Không log 20 treatment exposures giả |
| FLAG-029 | Experiment gặp privacy hard blocker | Stop experiment, không giữ holdback bị hại |
| FLAG-030 | Targeting gửi raw email/GPS sang vendor | Privacy/data minimization gate FAIL |

### 11.4. Client policy, lifecycle và UI

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-031 | Global kill ON nhưng cohort allowlisted | Kill thắng target rule |
| FLAG-032 | Account không authorized, flag ON | Side effect BLOCKED |
| FLAG-033 | Quyền camera bị revoke, flag ON | Không mở camera trái quyền |
| FLAG-034 | ATT denied, analytics rollout ON | Không tracking/fingerprinting |
| FLAG-035 | WorkManager cũ thức khi flag OFF | Reevaluate và preserve outbox |
| FLAG-036 | BGTaskScheduler trì hoãn đến ngày sau | Pending data còn, không false SYNCED |
| FLAG-037 | UI flag đổi giữa Compose recompositions | Không nhân đôi API requests |
| FLAG-038 | SwiftUI state đổi khi form chưa submit | Giữ draft, không mất focus ngoài UX policy |
| FLAG-039 | iOS multi-scene hiển thị khác nhau | Shared business policy consistent |
| FLAG-040 | App bị kill ngay sau local commit | Reopen/reconcile operation bền vững |

### 11.5. Offline outbox, background và idempotency

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-041 | Operation PENDING khi flag OFF | Không xóa hoặc mark SYNCED |
| FLAG-042 | Backend commit nhưng ACK mất, flag đổi | Retry same stable op ID |
| FLAG-043 | WorkManager trả success nhưng phiếu chưa ACK | UI vẫn pending, metrics tách |
| FLAG-044 | Swift background transfer xong sau kill | Reconcile authenticated server revision |
| FLAG-045 | A logout, B login khi callback đang suspend | Không dùng token B cho A |
| FLAG-046 | Token hết hạn trong retry queue | BLOCKED_AUTH, không brute force |
| FLAG-047 | Server v2 paused, client v1 vẫn hợp lệ | Backward compatibility PASS |
| FLAG-048 | Server paused trả retryable error | Client bounded backoff |
| FLAG-049 | Tắt v2 giữa upload nhiều chunk | Drain/checkpoint or park safely |
| FLAG-050 | Bật lại v2 với backlog lớn | No stampede, staggered/jittered recovery |

### 11.6. Server enforcement, security và privacy

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-051 | User sửa local flag thành premium ON | Backend vẫn 403 nếu unauthorized |
| FLAG-052 | Store subscription bị revoke, UI flag vẫn ON | No premium side effect |
| FLAG-053 | Privacy consent revoked khi flag still ON | No data use outside policy |
| FLAG-054 | API request đến từ app version cũ không có kill flag | Backend enforces admission |
| FLAG-055 | Idempotency key giống account + operation | One logical commit |
| FLAG-056 | Same operation key, different payload | Safe conflict, no silent overwrite |
| FLAG-057 | API pause ngắt luôn reconciliation endpoint | Incident recovery test FAIL |
| FLAG-058 | Flag admin token lộ trong client APK/IPA | Security hard blocker |
| FLAG-059 | Vendor SDK flag receives raw PII | Data protection/privacy FAIL |
| FLAG-060 | Remote config response unsigned/custom and tampered | Trust validation; no security reliance |

### 11.7. Observability và guardrail metrics

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-061 | Rollout 5% user nhưng 40% traffic | Report operational load denominator |
| FLAG-062 | Assignment được đếm thành exposure | Metric model FAIL |
| FLAG-063 | Crash-free sessions và crash-free users bị so trực tiếp | Metric metadata correction |
| FLAG-064 | 503 spike chỉ trên Android ARM64 | Platform/ABI segmentation |
| FLAG-065 | p95 pending age tăng, HTTP success vẫn tốt | Alert backlog/recovery |
| FLAG-066 | 0 crash sau khi tắt v2 | Báo exposure dropped, không claim bug fixed |
| FLAG-067 | Telemetry sampling bị đổi giữa baseline/canary | Compare normalized/source-specific rates |
| FLAG-068 | Metric cửa sổ 30 phút mới có 4 calls | Respect min sample/uncertainty |
| FLAG-069 | Confirmed duplicate payment trong 5% cohort | Hard incident stop dù tổng rate thấp |
| FLAG-070 | Config publish success, activation mới 60% observed | Không nói mọi devices đã OFF |

### 11.8. Incident, release ramp và recovery

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-071 | Canary vượt HTTP 5xx threshold | Freeze/stop theo policy |
| FLAG-072 | Privacy leak ở chỉ một account | Hard security response, not average |
| FLAG-073 | Operator tắt flag nhưng quên server admission | Mitigation incomplete |
| FLAG-074 | Backend hard stop nhưng app offline giữ ON | Safe request rejection/reconcile |
| FLAG-075 | Pause store rollout | No claim of automatic client downgrade |
| FLAG-076 | Re-enable 100% trước khi sửa root cause | Release gate FAIL |
| FLAG-077 | Flag service outage trong incident | Independent server kill path/drill |
| FLAG-078 | Incident audit thiếu actor/old/new revision | Governance FAIL |
| FLAG-079 | Status marked RESOLVED khi pending receipts mất | Data recovery still open |
| FLAG-080 | Hotfix có code khác nhưng mapping/symbols cũ | Release diagnostics mismatch |

### 11.9. CI, config provenance và cross-platform contract

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-081 | PR job có production admin key | CI security FAIL |
| FLAG-082 | Config revision chưa review được apply prod | Protected approval gate |
| FLAG-083 | Android và iOS dùng khác flag semantics | Contract tests reject discrepancy |
| FLAG-084 | Backend/client khác protocol version | Explicit compatibility fallback |
| FLAG-085 | Flag remote changes endpoint trái privacy policy | Review before activation |
| FLAG-086 | Firebase listener bị đăng ký trùng sau lifecycle | One logical update path |
| FLAG-087 | Vendor SDK không có flag key trong client context | Safe fallback/unknown |
| FLAG-088 | Production parameter integer âm hoặc quá lớn | Reject before native/worker |
| FLAG-089 | Missing flag key trả false nhưng kill default cần true | Distinguish absence from OFF |
| FLAG-090 | Audit change tự khai từ untrusted JSON | Require trusted evidence |

### 11.10. Flag retirement, maintenance và operational drills

| ID | Tình huống | Oracle |
|---|---|---|
| FLAG-091 | Flag không được test đường OFF trong sáu tháng | Drill/owner review |
| FLAG-092 | Release flag đã full rollout nhưng vẫn có legacy clients | Cleanup compatibility plan |
| FLAG-093 | Xóa config trước khi xóa code trên app cũ | Bundled safe fallback |
| FLAG-094 | Experiment reused key/salt cho test khác | Prevent contamination |
| FLAG-095 | On-call không thể tắt khi vendor outage | Emergency server path |
| FLAG-096 | Recovery replays 20k pending operations đồng thời | Backpressure and jitter |
| FLAG-097 | Customer support nói “mọi request đã được hủy” | Correct in-flight/committed caveat |
| FLAG-098 | Flag cleanup removes an entitlement guard | Backend auth remains authoritative |
| FLAG-099 | Close incident không có postmortem/evidence | Missing closure |
| FLAG-100 | Đóng đợt rollout | Record cohort, metrics, revision, data integrity, approvals and flag lifecycle |

### 11.11. Chọn tests theo giai đoạn

| Giai đoạn | Tập ưu tiên |
|---|---|
| **PR** | Pure evaluators, invalid config parsing, OFF default, account/consent/entitlement guards, schema checks |
| **Merge/nightly** | Backend admission/idempotency, lost ACK, Room/Core Data recovery, WorkManager/BGTask adapter, login/logout |
| **Pre-release** | Device offline/restart, app old→new upgrade, flags stale, real-time listener, matrix OS/device, privacy checks |
| **Canary** | Exposure-vs-assignment, crash/ANR/503, pending age p95, duplicates, config propagation |
| **Incident drill** | STOP→server hard gate→client degraded UX→reconciliation→controlled restart |
| **Long-term cleanup** | Flag owner/expiry, old clients, code removal, operational switch retention |

**100 IDs là một kho mục tiêu kiểm thử**, không phải chứng nhận đã chạy 100 checks. Một case có thể cần kiểm riêng Android và iOS hoặc nhiều OS versions. Release gate phải dựa trên **bằng chứng đúng candidate**, không chỉ số lượng checkboxes.

## 12. Bài thực hành: sáu nhánh độc lập về flag, blast radius và recovery

### 12.1. Quy ước chung

Các nhánh **A–F độc lập**, không mang devices, operations, request counts hoặc thời gian của nhánh này sang nhánh khác. Mọi ngưỡng/tỷ lệ, phiên bản, ngày, số users/sessions, xử lý của backend và công cụ ở đây là **dữ kiện giáo dục của ứng dụng giả định Kho Di Động**, không phải chính sách mặc định của Firebase, Apple, Android, Google Play hoặc nhà cung cấp feature flag.

```text
Assigned share (%) = assigned eligible identities / all eligible identities × 100
Activation share (%) = identities with activated revision / identities in observed scope × 100
Exposure share (%) = actual treatment use / correctly chosen eligible population × 100
Failure rate (%) = failing requests or sessions / same-type observed denominator × 100
Percentage-point difference = new percentage - old percentage
Relative multiplier = new rate / baseline rate
Critical path (independent lanes) = shared + max(lane times) + trailing
```

**Luôn nêu mẫu số và loại đơn vị.** Một confirmed unauthorized data upload, payment duplication hoặc lost offline receipt có thể là hard blocker dù tổng pass rate đẹp.

### 12.2. Nhánh A — Phân nhóm có giữ cohort khi ramp?

Một release có **80.000 accounts đủ điều kiện**. Backend/flag service dùng **same stable account ID, flag key, hash salt và monotonic bucket thresholds** suốt kỳ này. Nhóm phát hành đã bật **5%** và dự định tăng lên **20%**, giả định phân phối chính xác theo tỷ lệ trên tập account đã xác định, không có exclusions mới.

Trong **4.000 accounts được gán ON ở mức 5%**:

- **3.600 accounts** đã được quan sát activate snapshot ON tương ứng.
- **2.400 accounts** thực sự sử dụng tính năng v2 ít nhất một lần.
- Một account có thể tạo nhiều requests; đề bài **không cho tổng số v2 requests**.

Câu hỏi:

1. 5% và 20% tương ứng bao nhiêu accounts?
2. Khi tăng 5→20% với **same salt/identity/threshold**, có bao nhiêu accounts ON mới được thêm (giả định monotonic và không thay eligibility)?
3. Tỷ lệ activation trên cohort 5%?
4. Tỷ lệ actual exposure trên **assigned 5% cohort**?
5. Actual exposed accounts chiếm bao nhiêu % **80.000 eligible accounts**?
6. Có thể kết luận 20% requests sẽ sử dụng v2 sau ramp không? Vì sao?
7. Nếu đổi salt khi tăng ramp, tập 5% cũ có chắc được giữ không?
8. Nếu target theo tenant ID thay user ID, nên theo dõi thêm metric nào?

### 12.3. Nhánh B — 10% rollout nhưng backend traffic có thể rất lớn

Một thử nghiệm khác có **50.000 eligible accounts**. Flag ON cho **10% accounts**:

- **5.000 assigned ON**.
- **4.200 activated ON** được quan sát.
- **3.000 accounts** đã sử dụng upload v2.

Trong cùng cửa sổ đã phân loại, v2 có **12.000 HTTP requests**, trong đó **720 requests trả 5xx**. Nhóm control/v1 có **20.000 HTTP requests**, trong đó **300 trả 5xx**. Chỉ số p95 tuổi hàng đợi v2 là **110 phút**. Chính sách giả định: **PAUSE** nếu v2 5xx rate **lớn hơn 3%** hoặc pending age p95 **lớn hơn 90 phút**. Không có xác nhận data loss trong dữ kiện.

Câu hỏi:

1. Assigned rollout thực trên tập eligible là bao nhiêu %?
2. Activated fraction trên **5.000 assigned ON**?
3. Exposed account fraction trên **5.000 assigned ON**?
4. v2 request 5xx rate, control/v1 request 5xx rate?
5. Chênh lệch tuyệt đối bao nhiêu **percentage points** và gấp bao nhiêu lần?
6. Có cần PAUSE theo hai guardrails không?
7. Vì sao không lấy `720/300` làm tỷ lệ lỗi, và vì sao **10% accounts không có nghĩa 10% requests**?
8. Cần thêm segmentation/evidence gì trước khi kết luận v2 **gây** lỗi?

### 12.4. Nhánh C — Kill switch OFF nhưng nhiều thiết bị chưa nhận

Operator đã publish revision `483` đặt upload v2 OFF. Sau 30 phút, có đúng **15.000 thiết bị eligible và có telemetry được quan sát trong cửa sổ**:

- **10.500 devices** đã xác minh activate OFF revision 483.
- **4.500 devices** vẫn chỉ có revision cũ/không xác minh activation mới.
- Trong 4.500 stale/unknown: **2.700 đã offline suốt cửa sổ**, **1.800 có thể có mạng nhưng chưa kích hoạt revision mới**.
- Backend đã chuyển sang **hard admission block** đối với **new v2 commits** và nhận **600 requests mới** từ stale clients, trả lỗi pause rõ ràng, không commit những requests đó.
- Local outbox trên clients được giả định giữ nguyên PENDING, không xóa.

Câu hỏi:

1. Trong **15.000 observed devices**, tỷ lệ có OFF activated?
2. Có bao nhiêu và bao nhiêu % observed devices chưa có OFF activated?
3. Trong nhóm 4.500 stale/unknown, tỷ lệ offline?
4. Trong nhóm 4.500 stale/unknown, tỷ lệ online/chưa kích hoạt?
5. Có thể nói **100% thiết bị đã cài app** nhận OFF không?
6. Có thể nói **600 requests bị chặn = 600 phiếu mất** không?
7. Vì sao server hard admission quan trọng dù có real-time listener?
8. On-call phải theo dõi những chỉ số gì trước khi ghi incident MITIGATED?

### 12.5. Nhánh D — Lost ACK khi tắt upload v2

Một tài khoản A có **120 phiếu** với unique stable operation IDs:

- **45 phiếu** đã được client ghi SYNCED, có server ACK hợp lệ.
- **75 phiếu** client còn PENDING.
- Trong 75 PENDING, có **12 operation IDs đã commit một lần ở backend nhưng ACK mất**; **63 chưa từng được backend commit**.
- Backend thực hiện idempotency đúng theo `(accountId, operationId)`.

Khi phát hiện sự cố, operator tắt **new v2 commits**, nhưng backend vẫn cho truy vấn/reconcile kết quả của 12 operations đã commit. Sau đó nhóm sửa lỗi, mở lại theo policy; **63 operations chưa commit được gửi một lần** và đều nhận ACK. Một implementation sai khi retry **tạo 12 operation IDs mới** cho 12 phiếu mất ACK; backend sẽ xem chúng là 12 giao dịch mới và không có dedupe business khác.

Câu hỏi:

1. Trước OFF, local SYNCED/PENDING/tổng?
2. Backend đã có bao nhiêu unique committed records trước OFF?
3. Sau khi reconcile 12 lost ACK trong khi new commits vẫn paused, local SYNCED/PENDING?
4. Khi mở lại đúng và 63 operations được ACK, local có bao nhiêu SYNCED/PENDING?
5. Backend có bao nhiêu unique logical records sau recovery đúng?
6. Nếu sai và tạo 12 IDs mới khi retry, backend tổng cộng có bao nhiêu records, bao nhiêu duplicate?
7. Vì sao không xóa 75 PENDING khi flag OFF?
8. Phải test những race nào giữa worker/process death, logout và config revision?

### 12.6. Nhánh E — Critical path của release/feature-flag gate

Một đợt bật tính năng có thời gian pipeline **giả định**:

```text
Preflight candidate + config schema review:    4 phút

Three independent lanes:
    Android device/unit/worker tests:          15 phút
    iOS device/background tests:               23 phút
    Backend idempotency/admission tests:       18 phút

After all lanes:
    Telemetry/guardrail verification:           8 phút
    Scoped approval:                            7 phút
    Controlled flag publication:                4 phút
```

Giả định ba lanes có thể chạy song song với runners độc lập, không queue/transfer overhead. Nếu một runner/nhân sự khiến ba lanes phải chạy tuần tự, các giai đoạn khác không đổi. Một cải tiến giảm **iOS lane từ 23 xuống 13 phút**.

Câu hỏi:

1. Wall-clock baseline khi ba lanes song song?
2. Wall-clock khi ba lanes tuần tự?
3. Song song tiết kiệm bao nhiêu phút và bao nhiêu % so tuần tự?
4. Critical lane ban đầu là gì?
5. Sau khi iOS còn 13 phút, critical lane mới và wall-clock parallel mới?
6. Tối ưu iOS tiết kiệm bao nhiêu phút trong pipeline song song?
7. Nếu backend admission test FAIL, được publish flag vì iOS/Android PASS không?
8. Vì sao không đơn thuần bỏ 7 phút approval để rút critical path?

### 12.7. Nhánh F — Canary failure rate và một confirmed data-loss incident

Một sản phẩm khác có **70.000 eligible devices**. Canary binary/flag đã được duyệt cho **2% devices**, và team đề xuất tăng lên **10%**; 10% cần approval mới. Trong cửa sổ quan sát giả định:

| Cohort | Observed sessions | Sessions có ít nhất một lỗi đồng bộ |
|---|---:|---:|
| Baseline v5.1 | 10.000 | 20 |
| Canary v5.2 với v2 ON | 2.000 | 60 |

Chính sách:

- **PAUSE** nếu canary sync-failure session rate **lớn hơn 1%**.
- **PAUSE ngay** khi có **một confirmed lost offline receipt** sau feature rollout.
- **Không mở 10%** nếu thiếu scoped approval.

Trong canary, một phiếu offline đã **bị xóa trái ý định** sau đổi protocol; nhóm đã xác nhận data loss và chưa có approval mở rộng.

Câu hỏi:

1. 2% và 10% tương ứng bao nhiêu eligible devices?
2. Baseline và canary session failure rates?
3. Tăng bao nhiêu **percentage points**, gấp mấy lần baseline?
4. Có được tăng lên 10% theo từng gate không?
5. Vì sao không chỉ so raw 60 với 20 mà bỏ mẫu số?
6. Khi tắt flag, phiếu đã mất có tự trở lại không?
7. Pause store rollout có tự downgrade bản v5.2 không?
8. Cần những bước containment, data recovery, hotfix và monitor nào?

### 12.8. Sản phẩm học viên cần nộp

1. **Flag registry** của ba flag: release flag, emergency kill switch và experiment; có owner, expiry, safe OFF behavior.
2. **Rule precedence table** với global kill, auth/tenant, consent, compatibility, remote targeting.
3. **Android Kotlin và iOS Swift unit tests** có OFF, expired, wrong account, permitted/denied.
4. **Backend admission + idempotency contract** và câu trả lời của API khi paused.
5. **Offline/worker tests**: lost ACK, process killed, delayed BGTask/WorkManager, account switch.
6. **Rollout dashboard** với assignment/activation/exposure, errors, crash/ANR, p95 pending age và hard violations.
7. Sáu **đáp án A–F độc lập** có công thức, đơn vị, mẫu số và release decision.
8. Ít nhất **4 unit tests, 4 backend/integration tests, 4 OS/device tests, 4 observability/incident drills và 2 security/privacy gates** từ `FLAG-001`..`FLAG-100`.

## 13. Lời giải và tự đối chiếu các nhánh A–F

### 13.1. Nhánh A — 4.000→16.000 assigned, không suy request traffic

```text
Eligible accounts = 80,000.

Initial 5%:
  80,000 × 0.05 = 4,000 accounts assigned ON.

Target 20%:
  80,000 × 0.20 = 16,000 accounts assigned ON.

Newly added on monotonic ramp:
  16,000 - 4,000 = 12,000 accounts.

Activation among 5% assigned:
  3,600 / 4,000 × 100 = 90.00%.

Exposed among 5% assigned:
  2,400 / 4,000 × 100 = 60.00%.

Exposed as share of all eligible:
  2,400 / 80,000 × 100 = 3.00%.

Optional: exposed among activated:
  2,400 / 3,600 × 100 ≈ 66.67%.
```

**Không suy 20% HTTP requests là v2** sau khi ramp. Một account có thể tạo 0, 1 hoặc hàng trăm requests; traffic pattern và actual exposures không có trong dữ kiện. Việc 5% accounts được giữ trong 20% mới **chỉ đúng với giả định same stable identity/salt/hash threshold và monotonic rule**. Thay salt hoặc flag key có thể reshuffle cohort, ảnh hưởng thử nghiệm/UX.

Nếu bucketing theo **tenant**, cần thêm **request/operation/bytes per tenant**, account count và heavy-tenant load; một tenant lớn có thể vượt blast-radius budget dù chỉ 5% tenant IDs.

### 13.2. Nhánh B — v2 5xx rate 6%, gấp 4 lần control

```text
Eligible accounts = 50,000.
Assigned ON = 5,000.
Assigned percent = 5,000 / 50,000 × 100 = 10.00%.

Activated share of assigned:
  4,200 / 5,000 × 100 = 84.00%.

Exposed accounts share of assigned:
  3,000 / 5,000 × 100 = 60.00%.

v2 5xx rate:
  720 / 12,000 × 100 = 6.00%.

Control/v1 5xx rate:
  300 / 20,000 × 100 = 1.50%.

Absolute difference:
  6.00% - 1.50% = +4.50 percentage points.

Relative multiplier:
  6.00 / 1.50 = 4.00×.
```

**PAUSE theo cả hai guardrails**:

- v2 5xx **6,00% > 3%** threshold.
- Pending age p95 **110 > 90 phút**.

`720 / 300 = 2,4` chỉ là **ratio của raw error counts từ hai request populations khác nhau**; không phải ratio failure rates. Đúng là `(720/12.000)/(300/20.000)=4`. 10% eligible **accounts** không đồng nghĩa 10% HTTP **requests**.

Trước khi kết luận v2 gây lỗi, kiểm **OS/device, network, new install vs upgrade, backend region, time window, traffic intensity, assignment/exposure, error types, concurrent incidents và control comparability**. V2 có dấu hiệu xấu và đủ điều kiện pause theo policy; **quyết định tạm dừng không cần chờ chứng minh nhân quả tuyệt đối** trong khi data integrity đang rủi ro.

### 13.3. Nhánh C — 70% observed devices activated OFF, backend mới là hard stop

```text
Observed eligible devices = 15,000.
Confirmed activated OFF = 10,500.

Activation share = 10,500 / 15,000 × 100 = 70.00%.

Stale/unknown = 15,000 - 10,500 = 4,500.
Stale/unknown share = 4,500 / 15,000 × 100 = 30.00%.

Offline among stale/unknown:
  2,700 / 4,500 × 100 = 60.00%.

Potentially online but not activated among stale/unknown:
  1,800 / 4,500 × 100 = 40.00%.
```

**Không có bằng chứng 100% mọi installed devices nhận OFF.** Đề chỉ quan sát **15.000 eligible devices có telemetry**, không bao gồm mọi thiết bị đã cài, và **4.500 chưa xác nhận OFF**. Kể cả client có real-time listener, offline/OS suspension/fetch/activate delay vẫn tồn tại.

**600 requests bị backend chặn không đồng nghĩa 600 phiếu mất.** Theo dữ kiện chúng không được commit; local outbox vẫn giữ PENDING. Cần theo dõi paused request count, local pending-age, server commit/reconciliation, duplicates, data-loss/PII indicators, stale-client/legacy-version counts, activation latency và backend admission propagation. Không tuyên bố `MITIGATED` nếu một code path khác vẫn nhận v2 new commits hoặc data đã bị leak đang chưa xử lý.

### 13.4. Nhánh D — 12 lost ACK được reconcile, không thành 12 duplicates

```text
Local before OFF:
  SYNCED = 45.
  PENDING = 75.
  TOTAL = 120.

Backend already committed before OFF:
  45 acknowledged + 12 committed-but-ACK-lost
  = 57 unique records.

While new v2 commits paused:
  Reconcile 12 already committed operation IDs.
  Local SYNCED = 45 + 12 = 57.
  Local PENDING = 75 - 12 = 63.
  Backend total remains 57.

After safe reopen:
  63 genuinely new operations commit once.
  Backend total = 57 + 63 = 120.
  Local SYNCED = 120.
  Local PENDING = 0.
```

Nếu implementation sai **regenerate operation IDs cho 12 phiếu đã commit rồi gửi lại sau reopen**:

```text
Existing server records = 57.
Genuinely new pending commits = 63.
Duplicate commits with new IDs = 12.

Wrong backend total = 57 + 63 + 12 = 132.
Unintended duplicates over 120 logical receipts = 12.
```

**Không xóa 75 PENDING khi flag OFF**: trong đó có **12 server đã commit nhưng ACK mất** và 63 cần gửi lại sau khi an toàn; xóa làm mất dữ liệu, thay ID có thể tạo duplicates. Test cần cover process kill **trước/sau local commit, trước/sau backend commit, ACK lost**, flag ON→OFF giữa transfer, A logout→B login, expired credentials, versioned protocol and idempotency-key/payload hash conflicts. Backend vẫn kiểm authorization.

### 13.5. Nhánh E — Baseline parallel 46 phút, tuần tự 79 phút

```text
Shared preflight = 4 min.
Parallel lanes = max(Android 15, iOS 23, Backend 18) = 23 min.
Sequential trailing = 8 + 7 + 4 = 19 min.

Baseline parallel wall-clock:
  4 + 23 + 19 = 46 min.

One-runner sequential wall-clock:
  4 + (15 + 23 + 18) + 19
  = 4 + 56 + 19 = 79 min.

Saving by parallelizing:
  79 - 46 = 33 min.
  33 / 79 × 100 ≈ 41.77%.

Original critical lane:
  iOS = 23 min.
```

Sau tối ưu iOS:

```text
New critical lane = max(Android 15, iOS 13, Backend 18)
                  = Backend, 18 min.

New parallel wall-clock:
  4 + 18 + 19 = 41 min.

Absolute saving from optimized iOS lane:
  46 - 41 = 5 min.
```

Nếu backend admission/idempotency lane **FAIL**, không được publish flag chỉ vì Android/iOS xanh. Approval 7 phút không phải CPU bottleneck có thể bỏ, mà là **control về thẩm quyền/rủi ro release**. Số liệu chỉ đúng với giả định không có queue/network overhead.

### 13.6. Nhánh F — Canary 3,0% vs baseline 0,2%, data-loss hard stop

```text
Eligible devices = 70,000.

Canary 2%:
  70,000 × 0.02 = 1,400 devices.

Target 10%:
  70,000 × 0.10 = 7,000 devices.

Baseline sync-failure session rate:
  20 / 10,000 × 100 = 0.20%.

Canary sync-failure session rate:
  60 / 2,000 × 100 = 3.00%.

Absolute difference:
  3.00% - 0.20% = +2.80 percentage points.

Relative multiplier:
  3.00 / 0.20 = 15×.
```

**PAUSE, không tăng 10%** vì ba điều kiện:

1. Canary failure rate **3% > 1%** stop threshold.
2. Có **một confirmed lost offline receipt**; data-loss hard blocker dù lỗi hiếm.
3. Chưa có **scoped approval cho 10%**.

Nhóm canary có **2.000 observed sessions** dù 2% rollout tương ứng **1.400 devices**, vì một device có thể có nhiều sessions; không suy đây là mâu thuẫn. So raw 60 vs 20 không đủ khi mẫu số 2.000 vs 10.000. Phân tích cohorts/time/OS/backend cũng cần, nhưng hard data-loss đã đủ chặn.

Tắt flag và pause store rollout **không tự phục hồi receipt mất, không tự downgrade app 5.2 và không xóa duplicate server records**. Cần preserve evidence, pause unsafe admission, xác định migration/data-loss root cause, kiểm backend/backup recovery đúng quyền, tạo forward hotfix, test **bad build→hotfix** và **old build→hotfix**, giữ original outbox và mở rollout lại nhỏ khi đã được duyệt.

### 13.7. Mười hai câu đúng/sai

1. “Đổi flag OFF trên console đồng nghĩa mọi thiết bị đang offline đều tắt ngay.” — **Sai**.
2. “Server authorization phải kiểm quyền dù client flag ON.” — **Đúng**.
3. “Bundled default nên cho phép mọi tính năng mới để user không chờ fetch.” — **Sai**.
4. “Fetch thành công không đồng nghĩa activate ngay.” — **Đúng**.
5. “Một account trong cohort 5% tạo đúng 5% backend requests.” — **Sai**.
6. “Một flag kill có thể hoàn tác payment đã commit.” — **Sai**.
7. “WorkManager/BGTask success bằng backend ACK.” — **Sai**.
8. “Stable operation ID và backend idempotency giúp tránh duplicate lost-ACK retry.” — **Đúng**.
9. “Flag OFF có thể xóa toàn bộ PENDING vì user không còn dùng feature.” — **Sai**.
10. “Crash count giảm khi exposure giảm chứng minh root cause đã sửa.” — **Sai**.
11. “ATT denied/tenant authorization là điều kiện độc lập với rollout flag.” — **Đúng**.
12. “Khi feature full rollout, mọi release flag đều nên để tồn tại mãi.” — **Sai**.

## 14. Anti-patterns khi sử dụng feature flags trên Android/iOS

| Anti-pattern | Hậu quả | Thiết kế tốt hơn |
|---|---|---|
| Dùng flag thay mọi cấu hình tĩnh | Quản lý/rủi ro tăng vô ích | Chỉ flag khi cần điều khiển runtime |
| Không có owner hoặc review date | Cờ tồn tại vô hạn, không ai dám tắt | Registry owner/expiry |
| Tạo một cờ cho mỗi commit/UI text | Bùng nổ nhánh code | Flag ở mức feature/experiment |
| Chỉ viết đường ON, OFF là crash | Kill switch gây lỗi mới | Safe OFF tests trước rollout |
| OFF xóa dữ liệu tính năng | Mất offline drafts | Preserve/reconcile data |
| ON bỏ qua auth/tenant check | Cross-account leak | Server authorization độc lập |
| Premium/entitlement chỉ là boolean client | Bị sửa để mở quyền giả | Store/backend authoritative entitlements |
| Feature flag chứa API secret | Lộ thông tin qua client SDK | Secret manager/server-only |
| Targeting chứa raw email/GPS | Privacy risk/SDK collection | Scoped opaque IDs/assessment |
| Dùng advertising ID cho bucketing phổ thông | Privacy/ATT complications | Appropriate stable scoped ID |
| Hash user ID rồi coi hoàn toàn anonymous | Vẫn có thể linkable | Data-flow privacy review |
| Dùng session random ID cho experiment | Variant đổi liên tục | Stable/versioned assignment |
| Thay salt khi ramp rồi không ghi | Reshuffle, mất ITT validity | Preserve salt, record policy |
| Rollout 5% accounts coi là 5% traffic | Backend overload bất ngờ | Observe real request/bytes |
| Tenant 5% nhưng tập trung heavy users | Blast radius lớn | Stratify tenant size/operation volume |
| Đếm evaluation mỗi Compose recomposition là exposure | Inflated treatment population | Semantic exposure event |
| Assignment ON là mặc định feature đã sử dụng | Sai denominator | Distinguish assignment/activation/use |
| Dùng flag ON từ cache cũ vô thời hạn | OFF khẩn cấp không hiệu lực | TTL/safe fallback/backend stop |
| Thấy console OFF là coi mọi app OFF | Offline/background devices chưa nhận | Measure propagation/server enforcement |
| Gọi fetch là đã activate | App vẫn chạy giá trị cũ | Separate fetched/activated states |
| Cấu hình fetch mỗi giây trên production | Throttling/battery/network cost | Provider supported refresh strategy |
| Tin real-time listener là push luôn đến background | OS có thể đình chỉ app | Foreground best effort + server gate |
| Force-stop app sẽ nhận config tức thì | Không chạy callback | Safe bundled default/relaunch |
| Clock local làm security time authority | User chỉnh giờ bypass expiry | Server-side auth/policy |
| Missing flag key được parse thành ON | Bật nhánh nguy hiểm | Typed validation/unknown |
| Có Boolean `enabled=false` nhưng `globalKill=false` thì tự coi kill ON | Nhầm semantics | Distinct feature disable/kill states |
| Config schema đổi không backward compatible | Old clients crash | Versioned schemas/minAppVersions |
| Revision cũ ghi đè newer | Re-enable unsafe branch | Monotonic revision acceptance |
| Copy staging flag rules vào prod không review | Sai endpoint/permissions | Environment isolation |
| Client lấy toàn bộ user targeting rules | Lộ segment/PII | Server evaluation/client-safe payload |
| Allowlist internal thắng global kill | On-call không chặn được testers | Global kill highest priority |
| Native OS permission được bypass khi feature ON | Illegal resource use | Runtime grants independent |
| ATT denied nhưng flag tracking ON | Privacy violation | Consent gate above flag |
| Tắt UI mà để WorkManager cũ tự sync | Side effect vẫn xảy ra | Worker checks + server admission |
| Worker chọn v2 lúc enqueue, không check lúc run | Stale dangerous action | Reevaluate at execution |
| Worker success được dùng đánh SYNCED tất cả | Sai business status | Server ACK per operation |
| Cancel WorkRequest mà coi backend chưa commit | Lost ACK/double send | Idempotent reconciliation |
| Khi flag OFF thì retry mỗi giây | Retry storm | Bounded backoff/jitter |
| Thay operation ID khi retry sau flag flip | Duplicate records | Stable idempotency key |
| V2 upload nửa đường tự đổi payload thành v1 | Corruption | Versioned persisted protocol |
| Kích hoạt UI version mới giữa edit form | Draft/focus loss | Apply at safe navigation boundary |
| HTTP 503 maintenance được coi như user auth 401 | Re-login loop | Distinct error taxonomy |
| Server returns 200 while operation not committed | False success/data loss | Truthful response/reconciliation |
| Dừng cả reconciliation endpoint cùng new writes | Pending kẹt vô thời hạn | Separate read/reconcile capability |
| Bỏ support protocol v1 khi app cũ vẫn offline | Legacy data không sync | Backward-compatible API |
| Flag tắt payment entry point rồi coi refunds đã xử lý | Side effects không đảo ngược | Store/business compensation |
| Kill config service cũng đang outage | Không thể tắt feature | Independent backend override |
| Không có on-call access drill | Delay containment | Permissions/runbooks tested |
| Phân quyền tắt khẩn cấp tương đương quyền mở 100% | Risk of accidental launch | Separate kill vs ramp roles |
| Untrusted PR job có flag admin token | Supply-chain compromise | Protected CI environment |
| Dùng audit JSON do client tự khai | Có thể giả revision/pass | Trusted control-plane audit |
| Chạy synthetic incidents với real user receipts | Privacy/data loss risk | Synthetic scoped fixtures |
| Log raw token/ảnh/địa chỉ để xem flag | PII exposure | Redaction/opaque correlation IDs |
| Chỉ monitor crash, bỏ pending age | Data sync loss bị bỏ sót | Business SLOs |
| Metric rate thiếu denominator/time window | Kết luận sai | Explicit numerator/denominator/cohort |
| So raw 503 counts giữa control/canary | Khác traffic volume | Rates cùng định nghĩa |
| So Android Vitals và Crashlytics raw counts | Khác collection semantics | Source-specific normalized metrics |
| Khi OFF crash giảm 0, đóng bug là fixed | Exposure đã giảm, bug vẫn còn | Root-cause/fix validation |
| Skip tests bằng flag OFF | Bug tồn tại khi ON sau này | Test BOTH branches |
| Bật lại 100% ngay sau hotfix | Regression/blast radius | Small monitored ramp |
| Tắt staged store rollout coi như downgrade | Binary vẫn trên thiết bị | Forward hotfix |
| Không có kế hoạch dọn release flags | Dead code/complexity | Retirement workflow |
| Xóa flag config khi old clients còn dùng | Fallback bất ngờ | Versioned compatibility tests |

### 14.1. Bốn loại “rollback” khác nhau

| Tên dễ nhầm | Cụ thể thực hiện | Không thực hiện |
|---|---|---|
| **Feature flag OFF** | Chọn nhánh code cũ/degraded ở những clients/server đã thấy OFF | Không thu hồi app binary hoặc xử lý commit cũ |
| **Store staged rollout pause** | Dừng mở rộng phân phối binary theo store policy | Không hạ bản trên máy đã cập nhật |
| **Backend mitigation** | Ngăn request mới, dùng fallback hoặc hạn chế downstream | Không tự xóa duplicate/data leak đã xảy ra |
| **Forward hotfix** | Phát hành phiên bản sửa có version/build mới | Không giống rollback tự động tất cả state |

Trước khi nói “rollback thành công”, phải ghi **tầng nào đã được đổi, cohort nào đã nhận và nghĩa vụ phục hồi nào còn**.

### 14.2. Những tín hiệu không được trung bình hóa

Một confirmed **cross-account leak, unauthorized GPS/ảnh upload, duplicate charge, lost receipt hoặc bypass authorization** có thể đòi hard incident response dù xảy ra với một thiết bị trong 100.000. Feature flags cho phép giảm blast radius; không nên dùng để **tiếp tục cho 99% còn lại** nếu lỗi có thể ảnh hưởng dữ liệu/quyền người dùng và nguyên nhân chưa được kiểm soát.

### 14.3. Khi nào không nên tắt tính năng?

Không phải mọi alert đều nên kill toàn feature. Ví dụ một API quan trọng cho việc liên lạc khẩn cấp của người dùng cần **degraded service** thay vì blackout. Quyết định nên dựa trên:

- So sánh tác hại khi tiếp tục và khi dừng.
- Có tồn tại nhánh fallback được kiểm thử?
- Tác dụng phụ đang diễn ra có đảo ngược được không?
- Backend có thể **degrade một thành phần** thay vì cả luồng?
- Có thể target OS/version/cohort an toàn hay phải global stop?
- Quyền người dùng/retention/compliance có bị ảnh hưởng?

Một incident commander cần quyền **ngăn tác hại rõ ràng**, đồng thời không tự gây mất dữ liệu thiết yếu khi tắt.

## 15. Runbooks: xử lý sự cố feature flag sau phát hành

### 15.1. Runbook A — Upload v2 làm tăng 503 và tuổi hàng đợi

**Triệu chứng:** sau khi mở flag 5%→20%, HTTP 503 của v2 tăng và p95 pending age vượt ngưỡng.

```text
Detect:
  error rate and pending age by v2 exposure, OS, app build and region.

Verify:
  flag key/revision, actual activated/exposed cohorts,
  server v2 endpoint and old v1 compatibility.

Contain:
  stop ramp, publish client v2 OFF best effort;
  block NEW v2 work at server, preserve reconciliation endpoints.

Preserve:
  local PENDING operations, stable operation IDs, file references;
  redacted request/response logs and incident change history.

Recover:
  stop retry storm, drain/reconcile in-flight ACKs,
  repair backend bottleneck, keep safe v1 path if supported.

Reopen:
  verify fixes on canary/test track, ramp small with guardrails.
```

Nếu sau tắt v2 HTTP 503 giảm nhưng hàng đợi còn tăng, chưa thể đóng incident: **nguồn lỗi có thể đang được chặn** nhưng backlog chưa xử lý. Cần monitor **new operations blocked, pending age, retry rates, disk usage, backend idempotency and data integrity**. Không thông báo “đã đồng bộ” khi vẫn `PENDING`.

### 15.2. Runbook B — Console OFF nhưng thiết bị vẫn hiển thị ON

**Triệu chứng:** on-call đã tắt cờ nhưng Android hoặc iOS vẫn cho bắt đầu luồng v2.

1. Kiểm **flag key/environment/targeting rules/revision**; thao tác có đúng Production?
2. Trên thiết bị test ghi **bundled default, cached activated, fetched-but-not-activated và newest activated**.
3. Kiểm app foreground/background/offline, SDK initialization, listener lifecycle và fetch throttling.
4. Kiểm **wrong-account context/cross-platform**; có đang giữ cached assignment A cho B?
5. Nếu operation nguy hiểm, **backend hard stop** cần chặn request dù client chưa nhận OFF.
6. Không spam `fetchAndActivate` mỗi giây hay cố chạy background bằng cách vi phạm OS lifecycle.
7. Thêm metric **publish→activation** và support message trung thực.

**Điều không được hứa:** mọi offline device nhận cờ trong X giây. Với user hiện chưa kết nối, chỉ có **local fallback tích hợp sẵn** và backend enforcement ở lần request sau.

### 15.3. Runbook C — Duplicate receipt sau khi kill switch thay đổi

**Triệu chứng:** backend có hai phiếu với cùng chứng từ dù người dùng chỉ nhấn gửi một lần.

Kiểm:

```text
Original operation ID, account owner, client app build.
Backend commit timestamps and idempotency table.
Whether ACK was lost before flag ON->OFF.
Whether worker created a new operation ID after flag change.
Whether payload hash was stable and account-scoped.
Whether session changed A->B while retry was suspended.
```

Contain bằng cách **ngăn new v2 commits** nhưng giữ authenticated reconciliation. Không xóa trực tiếp server duplicate records khi chưa xem audit/business consequences; có thể cần compensating action theo policy. Fix:

- Stable operation ID persisted trước network.
- Atomic backend uniqueness/idempotency và check same-key/different-payload.
- Local state SYNCED **chỉ khi ACK có xác thực hoặc reconcile**.
- Worker cancel/retry không tạo IDs mới.
- Test lost ACK, process killed, reinstall/upgrade, A→B auth.

Một kill switch client không thay được **idempotent backend**.

### 15.4. Runbook D — Flag chuyển UI trong lúc người dùng nhập phiếu

**Triệu chứng:** remote update `receipt_ui_v2=false` khi nhân viên đang nhập ảnh/địa chỉ, view recomposition làm mất draft hoặc gọi submit hai lần.

1. Tái hiện trên **Android Compose** với recomposition/rotation/split screen và **iOS SwiftUI** với scene lifecycle.
2. Kiểm StateFlow/ObservableObject phát snapshot atomic; không gắn network call trực tiếp vào render.
3. Tách **rendered UI version tại screen session** khỏi operational kill tại domain checkpoint.
4. Giữ draft ở ViewModel/SavedStateHandle/Room hoặc Swift model/persistent store theo tuổi dữ liệu.
5. Nếu cần global hard stop, cho user lưu và thông báo chưa gửi, không drop form.
6. Hạn chế thay variant khi màn hình hoạt động; activate UI updates ở navigation boundary.
7. Test accessibility, keyboard focus, interrupted permissions và orientation.

**Đường OFF an toàn** là giữ kết quả người dùng đã nhập rồi chuyển trạng thái rõ ràng. “Không thấy crash” không chứng minh draft không bị mất.

### 15.5. Runbook E — Một feature flag hiển thị nhầm quyền Premium

**Triệu chứng:** user không có subscription hợp lệ thấy nút export Premium vì cache flag `premium_export_ui=true` còn từ account khác.

- **Contain:** backend authorization và store entitlement checks phải chặn xuất dữ liệu không có quyền; nếu không, hard security/business incident.
- **Inspect:** cache key scope, account A→B transition, provider identify/context, app reinstall/restore và hardcoded default.
- **Preserve:** tránh xóa legitimate purchases/entitlements; kiểm store transactions/state.
- **Fix:** tenant/account-aware evaluation, clear/rebind context khi login/logout, backend enforce authorization.
- **Validate:** account tests A/B, expired/revoked subscription, grace/billing retry, devices offline và client tampering.

**Ẩn nút không phải revoke quyền; hiện nút không phải grant quyền.** Nếu đã tính phí sai, cần quy trình refund/correction riêng theo store/backend.

### 15.6. Runbook F — SDK telemetry mới gửi dữ liệu ngoài sự đồng ý

**Triệu chứng:** một SDK bật theo flag `analytics_experiment_enabled` gửi location/user identifier khi ATT denied hoặc ngoài mục đích đã duyệt.

1. **Dừng data flow nguy hiểm tại SDK/client và receiver/backend khi có quyền**; không chỉ ẩn nút.
2. Ghi privacy-safe evidence: SDK version, flag revision, endpoint type và test consent state; không sao chép raw GPS/PII.
3. Kiểm privacy declarations và SDK tracking behavior trên **iOS/Android riêng**.
4. Kiểm account scope/logout, SDK init trước permission, background events.
5. Review vendor retention/deletion và nghĩa vụ incident theo policy.
6. Cập nhật SDK/feature/manifest/labels khi cần, không khai lại một mục đích sai để hợp thức hóa.
7. Test denied/restricted/notDetermined, Settings change, offline queued SDK events, data processor contract.
8. Chỉ re-enable sau privacy/security approval, với policy không dùng client flag để override user consent.

Một rollout 1% **không làm privacy leak trở nên chấp nhận được**; confirmed data leak là hard stop theo risk policy.

### 15.7. Runbook G — Admin flag key hoặc audit config bị chiếm quyền

**Triệu chứng:** một PR CI job có quyền gọi feature-flag admin API hoặc cờ production bị đổi ngoài quy trình.

```text
Immediate response:
  restrict affected credential and production change path;
  audit flag history, actor, API tokens and targeting rules;
  preserve incident evidence in restricted storage;
  rotate/revoke privileged credentials as appropriate;
  use independent server safety controls if risky flag was ON.

Investigate:
  exposure of secrets in client app, logs, CI env or artifacts;
  unauthorized targeting changes and data processor connections;
  whether app binary itself contains admin token.

Rebuild trust:
  protected approvals and environment segregation;
  admin write roles separate from client SDK keys;
  verified config provenance and change alerts;
  negative tests from untrusted PR context.
```

Không nhầm **client-safe SDK identifier** với production admin secret; đánh giá dựa vào khả năng thực tế và vendor docs. Không xuất mọi environment variables vào log để xác minh compromise.

### 15.8. Runbook H — Flag provider outage khi đang cần kill switch

**Triệu chứng:** console/API feature flag không phản hồi trong khi upload v2 đang làm mất dữ liệu.

1. Phân loại lỗi control plane và quan trắc data plane độc lập.
2. Dùng **server-side emergency admission policy** ở tầng request/endpoint theo quyền on-call.
3. Đảm bảo không drop **PENDING** hoặc reset ACK history.
4. Hạn chế retry storm/load shed nếu downstream lỗi lan rộng.
5. Thông báo các phần còn hoạt động và giới hạn tính năng cho support.
6. Khi vendor hồi phục, so config revisions/targeting, không activate một stale ON cũ.
7. Thực hiện post-incident drill cải thiện independence của hard safety controls.

Đừng chờ một thiết bị iOS đang background nhận remote config để ngăn backend nhận operation nguy hiểm; data plane phải có safety boundary riêng.

### 15.9. Runbook I — Re-enable sau sự cố gây backlog lớn

**Triệu chứng:** sau khi sửa lỗi, có 25.000 PENDING operations tồn đọng; nếu bật 100% ngay, backend có thể bị flood.

Một kế hoạch:

- Ước lượng **throughput**, concurrency, rate limit và retry distribution.
- Cho phép **drain theo cohort và jitter**; ưu tiên operation lâu nhưng giữ fairness.
- Giữ idempotency, ACK/reconciliation và account authorization.
- Giám sát pending-age p95, 5xx, duplicate rate, crash/ANR, storage pressure.
- Có thể chọn **0→1→5→20%** theo policy, không cho tất cả workers chạy cùng một giây.
- Tăng scope chỉ khi guardrails và privacy/data integrity PASS.
- Ghi ngày hết cờ/cleanup sau khi incident đóng hoàn toàn.

Nếu backlog có 25.000 operations, điều đó **không đồng nghĩa 25.000 users** hay 25.000 requests duy nhất. Retry attempts có thể lớn hơn số logical operations, cần capacity plan theo cả hai.

### 15.10. Mẫu incident report có thể kiểm toán

```text
Incident: INC-FLAG-EXAMPLE-19
Feature: photo_upload_v2_enabled
App builds: Android 520, iOS 520
Flag revision before: 481; after emergency change: 482
Environment: production
Business problem: 503 spike and p95 pending age regression

Timeline:
  T0 alert confirmed by v2 exposure cohort
  T1 release ramp frozen
  T2 client flag OFF published, best effort propagation
  T3 backend admission for NEW v2 operations verified OFF
  T4 in-flight commit reconciliation underway

Evidence (privacy-safe):
  request-rate denominators/time windows
  activated vs unobserved client cohorts
  outbox pending count and p95 age
  ACK/lost-ACK and duplicate operation checks
  owner and approved flag change history

Not yet concluded:
  all offline devices are OFF;
  all in-flight transactions were canceled;
  zero pending data loss without reconciliation evidence.

Status: RECOVERING, not RESOLVED.
```

Ví dụ trên **không phải sự cố có thật** và không yêu cầu gửi raw user data vào log. Nếu xảy ra confirmed data loss/security/privacy violation, runbook incident phải có các nghĩa vụ riêng và owner phù hợp; tắt flag mới chỉ là bước containment.

## 16. Checklist 80 điểm trước khi cho phép feature flag rollout

Checklist áp dụng cho **một feature flag/candidate release/app backend policy và phạm vi cohort cụ thể**. Ghi `PASS / FAIL / UNKNOWN / N/A có lý do`, owner, evidence và revision/timestamp. Một số mục là unit/integration tests, số khác là operational approval hoặc privacy/security review. **Một hard FAIL có thể chặn cả rollout**, không lấy tổng tỷ lệ checklist PASS để override.

### 16.1. Flag contract, owner và safe OFF path

1. [ ] Key và mục đích flag được đặt tên rõ, không dùng chung cho thí nghiệm khác.
2. [ ] Phân loại release/operational/experiment/entitlement/tuning đúng.
3. [ ] Có owner, on-call, backup owner và escalation path.
4. [ ] Có expiry/review-by và kế hoạch xóa nhánh code sau rollout.
5. [ ] Bundled default an toàn cho fresh install khi offline.
6. [ ] OFF behavior rõ, không xóa dữ liệu pending/committed.
7. [ ] Có sơ đồ server/client enforcement, không lẫn UI với authorization.
8. [ ] Đã kiểm precedence: global kill thắng allowlist/experiment.
9. [ ] Có flag schema, typed values, allowed ranges và backward compatibility.
10. [ ] Đã drill OFF→degraded UX→data recovery trước production.

### 16.2. Cache, provider SDK và lifecycle

11. [ ] Phân biệt bundled, activated cache, fetched và remote activated.
12. [ ] Lịch fetch/activate theo vendor docs, không fetch quá dày.
13. [ ] Real-time listener lifecycle được quản lý, không đăng ký trùng.
14. [ ] Thời điểm apply flag không phá user form/draft transaction.
15. [ ] Cache expiry/staleness có fallback cho side effects quan trọng.
16. [ ] Config invalid/missing/revision replay được reject an toàn.
17. [ ] Environment/dev/staging/prod được phân biệt và validate.
18. [ ] Config/targeting khi A logout→B login được re-evaluate.
19. [ ] Mobile offline/background được xem best effort, không giả instant kill.
20. [ ] Có server emergency path nếu provider flag unavailable.

### 16.3. Android/iOS và user experience

21. [ ] Android Compose/ViewModel không tạo side effects trong recomposition.
22. [ ] Kotlin domain evaluator có tests killed/stale/account mismatch.
23. [ ] WorkManager pending tasks re-evaluate policy trước request.
24. [ ] Android permissions/lifecycle/app update không bypass safety controls.
25. [ ] Swift policy/actor snapshots có concurrency/revision tests.
26. [ ] SwiftUI state changes không làm mất focus/draft hoặc duplicate submit.
27. [ ] BGTaskScheduler/background URLSession delayed tasks xử lý safe fallback.
28. [ ] iOS scene/background/foreground transitions không giữ stale session A cho B.
29. [ ] UI hiển thị PENDING/CONFLICT/BLOCKED trung thực khi OFF.
30. [ ] Device tests có Android và iOS OS versions/ABI/form factors rủi ro.

### 16.4. Server, nghiệp vụ và dữ liệu ngoại tuyến

31. [ ] Server authorization và tenant ownership độc lập với client flag.
32. [ ] Store purchase/subscription entitlements không dựa vào client Boolean.
33. [ ] Server admission cho new v2 operations được drill khi kill.
34. [ ] Có endpoint/idempotent path để reconcile previously committed operations.
35. [ ] Stable operation IDs được persist trước network và qua app upgrade.
36. [ ] Lost ACK và same-key/different-payload được test ở backend.
37. [ ] PENDING local records/attachments không xóa do flag OFF.
38. [ ] Existing v2 IN_FLIGHT có drain/abort/retry policy được kiểm.
39. [ ] Backoff/jitter/rate limit ngăn retry storm khi kill/re-enable.
40. [ ] Legacy client/protocol vẫn được hỗ trợ khi user offline qua release.

### 16.5. Cohort rollout và telemetry

41. [ ] Eligible population và identity bucketing được định nghĩa rõ.
42. [ ] Monotonic ramp ổn định salt/key/context hoặc có plan reshape.
43. [ ] Account/tenant grouping không vô tình lộ PII/targeting data.
44. [ ] Assignment, activation, exposure và operation_result là metrics riêng.
45. [ ] Không đếm Compose/SwiftUI re-evaluation thành multiple exposures.
46. [ ] Dashboard có app version, OS, device, flag revision và cohort.
47. [ ] Theo dõi v2 requests/bytes, không suy từ % accounts assigned.
48. [ ] Crash/ANR/5xx có tử số, mẫu số, time window, data source rõ.
49. [ ] Theo dõi pending-age p95, duplicate commits và data-loss hard incidents.
50. [ ] Có min sample/holdback/observation window và quyết định ramp trước.

### 16.6. Bảo mật, quyền riêng tư và CI

51. [ ] Không có private admin flag token trong APK/IPA hoặc PR job.
52. [ ] Provider client SDK IDs được dùng đúng trust model và permissions.
53. [ ] Privacy/ATT/permission checks được đặt trên flag logic, không bị override.
54. [ ] Analytics logs không chứa token, GPS, ảnh hoặc raw account PII.
55. [ ] Config target IDs và event collection phù hợp privacy declarations.
56. [ ] Config change có trusted provenance, review, scope và audit log.
57. [ ] Emergency OFF và Production ON/ramp có roles khác phù hợp policy.
58. [ ] CI validates correct environment, key schemas, range và dependencies.
59. [ ] Unknown/malformed config không tự đổi thành PASS/ON.
60. [ ] Có incident response khi admin credential/SDK vendor bị compromise.

### 16.7. Incident containment và phục hồi

61. [ ] Có runbook detect→contain→preserve→recover→reopen.
62. [ ] Flag OFF action ghi actor, timestamp, before/after revision và reason.
63. [ ] Backend hard stop được verify bằng requests có kiểm thử.
64. [ ] Client activation coverage được quan sát và nêu unknown devices.
65. [ ] Current in-flight operations và committed receipts được reconcile.
66. [ ] Chỉ server ACK/reconciliation mới chuyển local phiếu thành SYNCED.
67. [ ] Có cách giới hạn backlog/traffic và rate after re-enable.
68. [ ] Confirmed data loss, cross-account leak hoặc duplicate charge là hard stop.
69. [ ] Pause store rollout không bị diễn giải là auto downgrade.
70. [ ] Incident status MITIGATED/RECOVERING/RESOLVED có evidence riêng.

### 16.8. Phê duyệt mở lại, hotfix và dọn cờ

71. [ ] Root-cause hypothesis có test/reproduction hoặc đủ evidence.
72. [ ] Bản hotfix có identity/signed artifact/compatibility phù hợp OS/store.
73. [ ] Bad build→hotfix và legacy build→hotfix được test với offline data.
74. [ ] Có approval mới trước khi tăng rollout stage.
75. [ ] Re-enable có canary nhỏ và guardrails theo actual exposure.
76. [ ] Crash giảm khi OFF không bị coi là root cause đã sửa.
77. [ ] Đã có người chịu trách nhiệm data recovery và support messages.
78. [ ] Policy cleanup old flags không phá legacy clients hoặc entitlement.
79. [ ] Postmortem/incident audit có action items, owner và follow-up.
80. [ ] Release closure lưu flag key/revisions, cohort, telemetry, data integrity và approval.

### 16.9. Nếu FAIL hoặc UNKNOWN thì sao?

Một case `FLAG-042` lost ACK gây duplicate receipt, hoặc `FLAG-053` privacy consent bị bypass, **không thể dùng “79/80 PASS” để mở lại**. Ghi rõ scope, evidence thiếu, owner và containment. Với một sự cố chỉ ảnh hưởng UI thẩm mỹ, có thể cho scoped exception theo release policy; nhưng với **authorization, payment, PII hay mất dữ liệu** phải ưu tiên không gây hại và khôi phục trạng thái business đúng.

## 17. Tài liệu chính thức và cách áp dụng theo phiên bản

Các đường dẫn dưới đây giúp đối chiếu API và giới hạn **theo SDK/OS/provider versions hiện hành**. Tài liệu có thể được cập nhật sau ngày soạn; trước khi triển khai phải kiểm chính xác SDK BoM/Swift Package version, license, App Store/Play policies và backend contracts của hệ thống. Những con số/threshold trong bài là **minh họa nội bộ**, không trích làm chuẩn chung.

| Chủ đề | Tài liệu |
|---|---|
| Remote Config Android | [Firebase — Get started on Android](https://firebase.google.com/docs/remote-config/android/get-started) |
| Remote Config iOS | [Firebase — Get started on iOS](https://firebase.google.com/docs/remote-config/ios/get-started) |
| Fetch, activate, startup strategies | [Firebase — Remote Config loading strategies](https://firebase.google.com/docs/remote-config/loading) |
| Real-time Remote Config | [Firebase — Real-time Remote Config](https://firebase.google.com/docs/remote-config/real-time) |
| Fetch throttling/troubleshooting | [Firebase — FAQ and troubleshooting](https://firebase.google.com/docs/remote-config/faq-and-troubleshooting) |
| Remote Config conditions | [Firebase — Conditional values](https://firebase.google.com/docs/remote-config/parameters) |
| Remote Config staged rollouts | [Firebase — Remote Config rollouts](https://firebase.google.com/docs/remote-config/rollouts) |
| A/B tests | [Firebase — A/B Testing](https://firebase.google.com/docs/ab-testing) |
| Flag design, targeting/retirement | [LaunchDarkly — Feature flags](https://launchdarkly.com/docs/home/flags) |
| Mobile SDK offline/cache states | [LaunchDarkly — iOS client SDK](https://launchdarkly.github.io/ios-client-sdk/Classes/LDClient.html) |
| Android mobile SDK | [LaunchDarkly — Android client SDK](https://launchdarkly.github.io/android-client-sdk/com/launchdarkly/sdk/android/LDClientInterface.html) |
| WorkManager persistent work | [Android Developers — Persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent) |
| Android application lifecycle | [Android Developers — App lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle) |
| Android Vitals | [Android Developers — Android Vitals](https://developer.android.com/topic/performance/vitals) |
| iOS background work | [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) |
| iOS background transfers | [Apple — URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration) |
| iOS app performance metrics | [Apple — MetricKit](https://developer.apple.com/documentation/metrickit) |
| App Store code/remote features | [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) |
| Google Play staged rollout | [Google Play Console Help — Release to production](https://support.google.com/googleplay/android-developer/answer/9859751) |
| Firebase Analytics data collection | [Firebase — Analytics collection](https://firebase.google.com/docs/analytics/configure-data-collection) |
| Android security/privacy verification | [OWASP — MASVS](https://mas.owasp.org/MASVS/) |

### 17.1. Khi công cụ/provider khác Firebase hoặc LaunchDarkly

Các nguyên lý **default, stale, OFF safety, account scope, backend authorization, idempotency, audit, exposure/metrics** vẫn có giá trị nhưng API có thể khác. Với một provider:

1. Kiểm SDK có **evaluate client-side hay server-side** và trust model.
2. Kiểm flag values/targeting data có được gửi tới client không.
3. Kiểm SDK init/offline/cache behavior theo OS version.
4. Kiểm refresh/streaming có foreground/background guarantees gì.
5. Kiểm privacy data collection, context identifiers và retention.
6. Kiểm control-plane RBAC, audit, emergency disable, API limits.
7. Kiểm khả năng tạo **separate server data-plane kill** khi provider outage.
8. Kiểm experiment assignment/exposure semantics của vendor; không tự đổi thuật toán.
9. Kiểm retry/timeout và how to detect stale revisions.
10. Test trên app thật theo platform, không copy SDK sample từ phiên bản khác.

### 17.2. Các điều nên hiểu ở cấp sản phẩm

Tài liệu Android/iOS về background scheduling, store rollout và SDK flag **không định nghĩa chung một deadline để mọi device nhận OFF**. Tùy use case:

- UI experiment có thể chịu chậm vài session.
- Cấu hình giảm tải backend cần server rate limits và circuit breakers.
- Ngăn giao dịch sai phải dùng authoritative business gate.
- Ngăn thu thập dữ liệu trái quyền phải có privacy consent enforcement.
- Phục hồi lost ACK cần stable idempotency/reconciliation.
- Sửa source/client code cần hotfix signed app release, không chỉ đổi flag.

Không suy “remote flags hỗ trợ rollback” thành “mọi side effect đảo ngược được”.

### 17.3. Giới hạn của mã và dữ kiện học tập

Các ví dụ Kotlin/JUnit/Compose, Swift/XCTest/actor, Mermaid, YAML/JSON và GitHub Actions là **skeleton/pseudocode hoặc logic thuần**, chưa kết nối một project thật. Chúng chưa chạy:

- Gradle/Xcode build, instrumented Android/iOS device tests.
- Firebase/LaunchDarkly flag publish/change actions.
- Production API/database, WorkManager/BGTask schedules.
- Cloud dashboards, App Store/Google Play release operations.
- Security/privacy review hoặc STEP 6 Content QA chuyên môn.

Các dates, versions, flag keys, guardrail thresholds, sample sizes và incident reports là giả định. Khi áp dụng phải có **verification against actual platform contracts, authorization/consent policy, performance budgets và release governance**.

## 18. Kết luận

**Quản lý feature flag và giảm tác động khi tính năng gặp lỗi** là kỹ năng kết hợp **thiết kế phần mềm, quan sát sau phát hành và điều hành sự cố**. Một cờ hữu ích phải có **owner, ý nghĩa, safe default, đường OFF được thử, account/version targeting đúng, telemetry và kế hoạch gỡ**. Trong Android/iOS, remote config có thể đến muộn do cache, fetch interval, network và lifecycle; vì vậy client kill switch **không đủ** cho những nghiệp vụ phải ngăn tác động ngay ở backend.

Khi upload, đồng bộ offline hoặc thanh toán gặp lỗi, cần tách **dừng tạo thao tác mới** khỏi **xử lý thao tác đã commit hoặc đang chờ**. Không được xóa PENDING vì flag OFF, không tự tạo operation ID mới khi lost ACK, không gửi dữ liệu A bằng token B và không dùng client flag thay authorization. Backend cần **admission/idempotency/reconciliation**, client giữ **durable state + degraded UX**, và on-call theo dõi **actual exposures, error rates, pending-age p95, duplicates, data integrity và privacy/security hard signals**.

Một rollout tốt tăng từ ít đến nhiều theo **dữ liệu có mẫu số, observation window và approval đúng scope**; một incident tốt có thao tác **containment nhanh nhưng không phá dữ liệu**, hậu kiểm propagation, sửa nguyên nhân gốc, phục hồi hậu quả và mở lại có kiểm soát. Khi tính năng đã ổn định, dọn những release flags không cần thiết để giảm nhánh code và rủi ro duy trì.

**Điểm cần nhớ:** **Flag OFF chỉ là tín hiệu điều khiển; giảm tác động thành công phải được chứng minh ở nơi nghiệp vụ xảy ra: backend không tạo thêm giao dịch sai, client không làm mất phiếu ngoại tuyến, quyền người dùng vẫn được tôn trọng và những gì đã xảy ra được reconcile đúng.** Nếu một thiết bị còn offline hoặc một request đã commit, việc bấm OFF không thể thay bằng chứng phục hồi và trách nhiệm vận hành.












