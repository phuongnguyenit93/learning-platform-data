# Di trú từng feature giữa native và giải pháp dùng chung

## Bối cảnh, phạm vi và mục tiêu

Ứng dụng giả định **Kho Di Động** đã phát hành trên Android và iOS bằng hai codebase native. Android dùng Kotlin/Jetpack Compose, Room và Navigation; iOS dùng Swift/SwiftUI, Core Data và navigation coordinator. Nhóm kỹ thuật muốn chia sẻ dần một số feature như tra cứu sản phẩm, lịch sử phiếu, xác thực dữ liệu và hàng đợi đồng bộ. Nhóm khác đề xuất chuyển màn hình quét thiết bị, camera capture và một luồng xử lý ảnh trở lại native vì yêu cầu tích hợp phần cứng, độ trễ và vòng đời hệ điều hành.

Không thể dừng phát hành ứng dụng để viết lại toàn bộ bằng Flutter, React Native hoặc Kotlin Multiplatform. Trong một khoảng thời gian, sản phẩm phải vận hành **native screens, shared screens, native services và shared domain code cùng lúc**. Một feature đang dùng native có thể được thay bằng shared implementation; feature khác đang dùng shared UI có thể được đưa về native mà không cần viết lại toàn bộ domain. Thách thức không chỉ là chuyển code: phải giữ đúng điều hướng, session, quyền truy cập, dữ liệu offline, background tasks, analytics, accessibility, deep links, signing và quy trình phát hành.

Bài **“Di trú từng feature giữa native và giải pháp dùng chung”** thuộc chương **Chia sẻ mã và tích hợp**, trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Bài tập trung vào **incremental migration/brownfield integration**, không hướng dẫn viết lại một ứng dụng mới từ đầu. Không có ghi chú đặc biệt bổ sung. Tên ứng dụng, dữ liệu, con số, tỷ lệ và tình huống trong bài là **giả định giáo dục**.

### Kết quả học tập

Sau bài, học viên có thể:

1. Giải thích vì sao nên di trú theo feature slice thay vì rewrite toàn ứng dụng.
2. Kiểm kê feature, dependency, owner, data flow, lifecycle, platform API và rủi ro trước khi chuyển.
3. Chọn ranh giới giữa host app, shared runtime, domain logic, persistence và native adapter.
4. Tích hợp Flutter module, React Native surface/module hoặc Kotlin Multiplatform shared library vào ứng dụng native hiện hữu.
5. Đưa shared feature vào navigation native và mở native screen/service từ shared feature.
6. Di trú cả hai chiều: native → shared và shared → native.
7. Giữ một nguồn sự thật cho account/session, local database, outbox, operation ID và business rules.
8. Lập kế hoạch schema compatibility, storage migration, API contract, event/analytics và rollback.
9. Thiết kế feature flags, canary rollout, observability và kill switch.
10. Xây test strategy cho native/shared boundary, process death, offline, permission, accessibility và signed release.
11. Ước lượng chi phí migration, maintenance và mức code sharing thực tế.
12. Đưa ra quyết định bằng evidence/ADR thay vì theo tỷ lệ code được chia sẻ.

**Nguyên tắc trung tâm:** **Di trú implementation, không di trú sự thật nghiệp vụ.** Trong suốt quá trình, một feature phải có một chủ sở hữu rõ ràng cho state có thể thay đổi, side effects và dữ liệu được commit. Shared code không tự động trở thành nguồn dữ liệu thứ hai; native code cũng không được giữ quyền ghi ngầm sau khi đã chuyển trách nhiệm.

## 1. Vì sao di trú từng feature?

### 1.1. Rewrite toàn ứng dụng tạo ra rủi ro tập trung

Một rewrite lớn thường đồng thời thay đổi:

- Navigation, app lifecycle và process startup.
- Authentication/session, account switching và deep links.
- Database schema, offline queue và synchronization.
- Permission prompts, native capabilities và background execution.
- UI components, accessibility, localization và design system.
- Analytics, crash reporting, release pipeline, signing và store configuration.
- Build tools, framework runtime, plugin/vendor SDK và dependency tree.

Nếu tất cả cùng thay đổi trong một release, khi có regression sẽ khó xác định nguyên nhân và khó rollback riêng một capability. Việc rewrite còn có thể kéo dài trong khi hai app hiện tại vẫn cần phát hành tính năng và vá bảo mật.

**Incremental migration** giới hạn phạm vi thay đổi: mỗi lần chuyển một vertical slice có contract và acceptance criteria riêng. Các phần chưa di trú tiếp tục hoạt động trong host native.

### 1.2. Feature slice thay vì chuyển file theo layer

Một feature slice đi từ user intent đến side effects:

```text
User intent
  -> route / screen entry
  -> presentation state
  -> use case / domain rules
  -> repository / API contract
  -> persistence / native capability
  -> observable outcome
```

Ví dụ **Tra cứu sản phẩm** có thể gồm:

- Route `product/detail/{id}`.
- UI hiển thị thông tin, trạng thái tồn kho và thao tác thêm vào phiếu.
- Use case kiểm tra quyền xem kho, validate mã hàng.
- Repository đọc API và cache offline.
- Analytics event `product_detail_viewed`.
- Loading/error/empty states và accessibility semantics.

Nếu chỉ chuyển một view nhưng giữ business rules ở cả hai codebase, đội có thể tạo ra hai cách tính tồn kho. Nếu chỉ chuyển repository mà không xác định ai sở hữu cache, có thể có hai local stores và hai nguồn truth. Feature slice yêu cầu xác định **toàn bộ dependency và ownership**, không chỉ UI.

### 1.3. Native và shared có thể cùng tồn tại

Trong một giai đoạn chuyển tiếp, kiến trúc có thể như sau:

```mermaid
flowchart TB
    H["Native host app<br/>Android Activity / iOS App"]
    H --> N["Native navigation / shell"]
    N --> NS["Native feature A"]
    N --> SF["Shared feature B"]
    N --> NF["Native feature C"]
    SF --> D["Shared domain / use cases"]
    NS --> D
    NF --> NA["Native platform services"]
    D --> API["Shared repository/API contracts"]
    D --> DB["Single data owner / persistence boundary"]
    SF --> BR["Native bridge / platform adapter"]
    BR --> NA
```

Sơ đồ chỉ mô tả khả năng tổ chức; không có nghĩa mọi feature phải dùng chung domain hoặc mọi native feature đều gọi shared code. Host có thể tiếp tục sở hữu app startup, global navigation, account/session, deep links và platform services; feature team sở hữu một slice cụ thể theo ADR.

### 1.4. Hai hướng di trú

| Hướng | Trạng thái ban đầu | Đích đến | Lý do thường gặp |
|---|---|---|---|
| Native → shared | Android/iOS có implementation riêng | Shared UI, domain hoặc module | Tránh duplicate business rules, tăng consistency, chia sẻ release effort |
| Shared → native | Feature đang chạy qua Flutter/RN/shared UI | Native screen/service/adapter | API mới, lifecycle, hardware, latency, security, platform UX |
| Native UI → shared domain | UI vẫn native, business logic chuyển common | Shared use cases/repository contract | Chia sẻ logic mà không thay navigation |
| Shared UI → native edge | UI chung nhưng camera/BLE/AR chuyển native | Shared presentation + native capability | Platform-specific behavior cần native control |

Không bắt buộc chuyển cả UI, domain, storage và background task cùng lúc. Có thể giữ native screen nhưng dùng shared domain; hoặc giữ shared screen nhưng gọi native module cho một capability. **Đơn vị migration là ranh giới có thể kiểm soát và rollback**, không nhất thiết là toàn bộ màn hình.

## 2. Chọn feature phù hợp để di trú

### 2.1. Kiểm kê feature inventory

Trước khi chọn, lập danh mục:

| Trường | Cần ghi |
|---|---|
| Feature ID/name | Tên ổn định và owner |
| Business criticality | P0/P1/P2, số người dùng và quy trình bị ảnh hưởng |
| Platform parity | Android/iOS behavior, ngoại lệ và giới hạn |
| Entry points | Route, deep link, notification, widget, background event |
| Dependencies | Auth, API, storage, native SDK, plugin, other feature |
| State ownership | UI state, domain state, persisted state, server state |
| Side effects | Payment/receipt/write, camera, BLE, notification, upload |
| Lifecycle | Foreground/background/suspend/process death |
| Permissions | Camera/location/Bluetooth/health/files/notifications |
| Data migration | Schema, cache, outbox, encryption, retention |
| Quality baseline | Crash, latency, completion rate, support incidents |
| Migration risk | Rollback, compatibility, data loss, user disruption |
| Test evidence | Unit, integration, E2E, physical device, release |

Không chọn feature chỉ vì có ít file hoặc màn hình nhỏ. Một màn hình đơn giản có thể phụ thuộc sâu vào shared session, offline outbox hoặc native permission workflow.

### 2.2. Feature dễ di trú và feature cần thận trọng

| Loại feature | Khả năng di trú thường thấy | Lý do |
|---|---|---|
| Settings, help, static content | Tương đối dễ | Ít side effects và ít native dependencies |
| Product lookup, list/detail | Khá phù hợp | API/data contracts rõ, có thể giữ cache owner |
| Validation/domain rules | Phù hợp để chia sẻ | Có thể test bằng pure unit tests |
| Offline sync policy | Có thể chia sẻ nhưng rủi ro cao | Phải giữ outbox/idempotency và scheduler ownership |
| Camera capture, BLE, NFC | Cần native adapter/PoC | Hardware, permission và lifecycle khác |
| Biometrics, secure storage | Cần security review/native edge | Security boundary và platform policy |
| Background location/continuous work | Rất thận trọng | OS execution policies không đồng nhất |
| AR/video real-time | Cần benchmark thực | Latency, rendering, memory, thermal |

Đây không phải luật tuyệt đối. Feature camera có thể dùng shared UI với native camera module; một màn hình Settings có thể phức tạp nếu thay đổi nhiều entitlements. Phải xét **behavior và dependency**, không chỉ category.

### 2.3. Scorecard ưu tiên migration

Chấm mỗi tiêu chí từ **0–5**; điểm cao nghĩa là thuận lợi hơn hoặc rủi ro được kiểm soát tốt hơn:

| Tiêu chí | Trọng số gợi ý | Điểm cao khi |
|---|---:|---|
| Business isolation | 3 | Có route/use case/API boundary độc lập |
| Platform parity | 2 | Hai nền tảng có behavior gần tương đương |
| Data ownership clarity | 3 | Một repository/store owner, không dual-write |
| Native dependency simplicity | 2 | Ít hardware/entitlement/background dependencies |
| Testability | 2 | Có baseline và deterministic fixtures |
| Rollback safety | 3 | Có thể route về implementation cũ mà không mất data |
| User impact containment | 2 | Có cohort/feature flag, blast radius nhỏ |
| Team readiness | 2 | Có owner hiểu host và target framework |

Tổng điểm có trọng số:

\[
S=\frac{\sum_i w_i s_i}{5\sum_i w_i}\times100\%
\]

Score là công cụ sắp xếp, **không thay hard blockers**. Data migration không reversible, feature P0 không có fallback, security/permission chưa review hoặc thiếu owner là blocker dù điểm cao.

### 2.4. Phân loại dependency theo khả năng di trú

1. **Shared-ready:** domain rules, pure validation, format-independent calculations.
2. **Contract-ready:** API repository, analytics events, navigation requests, state DTOs.
3. **Native-boundary:** camera, BLE, biometric, location, file picker, notifications.
4. **Host-owned:** app lifecycle, account switching, top-level routing, app startup, signing.
5. **Stateful/high-risk:** database, offline queue, scheduler, cryptographic keys, upload operations.

Dependency map cần ghi cả chiều gọi và chiều event:

```text
Native Host -> Shared Feature:
  route parameters, account/session context, lifecycle signals

Shared Feature -> Native Host:
  navigation request, permission/capability request,
  close/result, analytics context

Shared Feature -> Data Contract:
  read/write use cases, repository result, stable IDs

Native Platform Adapter -> Shared Feature:
  capability state, typed events, normalized errors
```

### 2.5. Xác định migration boundary bằng câu hỏi ownership

Với mỗi dependency, trả lời:

- Ai tạo và hủy resource?
- Ai là source of truth?
- Ai quyết định retry và idempotency?
- Ai kiểm authorization trước side effect?
- Ai nhận lifecycle callback?
- Ai sở hữu navigation/back behavior?
- Ai ghi analytics event và đảm bảo không double count?
- Ai hỗ trợ incident sau release?

Nếu hai implementation cùng trả lời “tôi sở hữu”, ranh giới chưa rõ. Không bắt đầu chuyển cho đến khi chọn một owner hoặc thiết kế contract phân chia trách nhiệm.

## 3. Kiến trúc coexistence: host, feature và shared boundary

### 3.1. Host app là composition root

Trong giai đoạn migration, host native thường giữ:

- Process/application startup và app lifecycle integration.
- Global navigation, app links/universal links, notification routing.
- Authentication/session và account switching.
- Permission orchestration ở cấp app khi cần.
- Database migration coordinator hoặc single persistence owner.
- Native capabilities và background scheduling nếu chưa chuyển.
- Analytics identity, crash reporting và release configuration.

Shared feature được khởi tạo từ host với dependency rõ ràng. Không để feature tự tạo một auth singleton, database singleton hoặc background scheduler thứ hai chỉ vì framework có cơ chế global service.

### 3.2. Feature contract

Một contract nên mô tả public inputs, outputs, lifecycle và ownership:

```kotlin
data class FeatureLaunchRequest(
    val featureId: String,
    val route: String,
    val arguments: Map<String, String>,
    val accountId: String,
    val correlationId: String
)

sealed interface FeatureExit {
    data object Completed : FeatureExit
    data object Cancelled : FeatureExit
    data class Failed(val code: String) : FeatureExit
}

interface FeatureEntry {
    suspend fun launch(
        request: FeatureLaunchRequest
    ): FeatureExit
}
```

Đây là **contract minh họa**, không phải API chung của Flutter/RN/KMP. Không đưa access token, password, private key hoặc raw native object vào map arguments. `accountId`/`correlationId` phải được host xác nhận; không tin giá trị do deep link/user input tùy ý truyền vào.

### 3.3. Dependency injection qua boundary

Host cung cấp dependency hoặc capability provider cho shared feature:

```text
Host composition root
  ├─ SessionProvider (single owner)
  ├─ NavigationPort
  ├─ AnalyticsPort
  ├─ Repository / DataPort
  ├─ CapabilityProvider
  └─ FeatureFactory
       ├─ Native feature implementation
       └─ Shared feature implementation
```

Tránh để native feature và shared feature tự khởi tạo cùng một repository với cache khác nhau. Nếu DI container của framework có scope riêng, cần chỉ rõ singleton/app scope, feature scope và screen scope. Khi account đổi, feature scope cũ phải được đóng và dữ liệu/cache nhạy cảm phải bị cô lập.

### 3.4. Navigation hai chiều

Quy ước route canonical thuộc host hoặc routing contract được thống nhất:

```text
app://products/123
app://receipts/456
app://settings/security
```

- Native host có thể mở shared route.
- Shared feature có thể yêu cầu host mở native route.
- Deep link và notification đều đi qua cùng authorization/routing policy.
- Back gesture/system back phải trả về đúng owner stack.
- Modal, tab, nested navigation và restoration cần mapping được mô tả.
- Route không được trở thành nơi truyền secret hoặc quyền truy cập.

Không để native router và shared router cùng nghĩ mình là root cho cùng một flow. Cần xác định ai xử lý back, close, result, deep link và state restoration.

### 3.5. Lifecycle handoff

Khi host mở shared feature:

1. Host gửi session/account context và route arguments đã xác thực.
2. Shared feature tạo scope, view model/state holder và subscription.
3. Host chuyển foreground/background/active/inactive signals theo integration API.
4. Shared feature pause/resume/cancel resource phù hợp.
5. Khi đóng feature, hủy subscriptions, listeners, native handles và scope.
6. Host nhận exit result và tiếp tục navigation.

**Không giả định lifecycle callback của shared framework đồng nhất với Activity/UIViewController/app process lifecycle.** Kiểm docs tích hợp đúng version và test app switch, rotation, multi-window, process death, screen lock, memory pressure.

### 3.6. Một owner cho global services

| Service | Owner gợi ý trong migration |
|---|---|
| Auth/session | Host app hoặc auth service dùng chung, không hai singleton |
| Top-level navigation | Host |
| Account selection | Host; truyền context đã xác thực |
| Database schema | Một migration coordinator |
| Offline outbox | Một writer/queue owner |
| Background scheduler | Một owner cho từng job type |
| Push notification registration | Host |
| Analytics identity | Host/central analytics adapter |
| Native hardware | Native adapter/platform layer |
| Feature presentation state | Feature implementation đang active |

Có thể thay owner sau này, nhưng phải có kế hoạch cutover và compatibility. Không để hai scheduler cùng upload một queue hoặc hai auth SDK cùng refresh token.

## 4. Thiết kế data, API và state contract trước khi chuyển

### 4.1. Phân loại state

| State | Ví dụ | Chiến lược |
|---|---|---|
| Ephemeral UI | Selected tab, open dialog | Không cần migrate nếu có thể tái tạo |
| Feature draft | Phiếu chưa lưu | Serialize/version hoặc giữ repository owner |
| Domain state | Receipt, inventory item | Stable model/API contract |
| Persisted local cache | Product details | Một store owner, schema compatibility |
| Outbox/operations | Upload pending | Stable operation ID, idempotency |
| Session/security | Auth state, key handles | Host/security owner, không copy secrets |
| Native resource state | BLE connection/camera session | Recreate/reconcile, không serialize native handles |
| Analytics state | Event IDs/attribution | Stable event contract, dedupe |

Không phải state nào cũng cần mang sang implementation mới. UI state tạm có thể khởi tạo lại; business draft và outbox thì thường không được mất. Native object như `Activity`, `UIViewController`, `CBPeripheral`, camera session không được serialize thành shared model.

### 4.2. API contract ổn định hơn implementation

Shared/native implementations nên gọi cùng use case/repository contract:

```kotlin
data class ProductSummary(
    val id: String,
    val name: String,
    val stockQuantity: Int?,
    val revision: String
)

interface ProductRepository {
    suspend fun getProduct(
        productId: String
    ): Result<ProductSummary>
}

interface AddToReceiptUseCase {
    suspend fun execute(
        productId: String,
        receiptId: String,
        operationId: String
    ): AddItemResult
}
```

Ví dụ chỉ minh họa boundary. `revision`/version giúp xác định cache freshness; `operationId` giữ idempotency. Không đưa UI-specific types hoặc platform classes vào domain contract. `Result` cần được mở rộng với typed error, retryability và authorization context nếu nghiệp vụ yêu cầu.

### 4.3. Không tạo hai nguồn truth

Rủi ro khi native và shared cùng tồn tại:

- Native Room/Core Data và shared SQLite mỗi bên cache cùng dữ liệu nhưng invalidation không đồng bộ.
- Hai outbox ghi cùng operation.
- Shared feature gọi API trực tiếp, native feature gọi API khác với validation khác.
- Hai analytics adapters cùng ghi event.
- Native auth refresh token trong khi shared SDK giữ token cũ.

Quy tắc: **một entity/write path có một owner tại một thời điểm**. Hai UI có thể đọc qua cùng repository; chỉ implementation đang active hoặc service owner được commit write. Nếu cần shadow compare, dùng read-only/non-side-effect mode và không để shadow side ghi dữ liệu thật.

### 4.4. Database/schema migration

Trước khi chuyển feature có local persistence:

1. Kiểm schema version hiện tại, index, encryption, migration history và data volume.
2. Chọn store owner sau cutover.
3. Xác định shared/native schema compatibility.
4. Viết migration forward và kiểm backup/restore.
5. Verify record counts, checksums, constraints và references.
6. Chỉ cutover khi data đã được xác minh.
7. Giữ code mới có thể đọc schema cũ hoặc migration state đã được commit.
8. Không downgrade schema nếu app version mới đã ghi format không tương thích.

Nếu Room và Core Data là store native riêng trên hai nền tảng, shared feature có thể tiếp tục gọi repository facade native thay vì ép chuyển cả storage. Nếu dùng một database engine chung, phải xác định transaction, locking, migration runner, file protection/encryption và access coordination.

### 4.5. Dual-read và dual-write

**Dual-read** có thể dùng có kiểm soát: đọc từ nguồn mới, so sánh với nguồn cũ ở chế độ read-only, log chênh lệch đã redact, không cho kết quả shadow ghi side effect.

**Dual-write** nguy hiểm hơn:

- Một side effect có thể commit ở một store nhưng fail ở store kia.
- Retry có thể tạo duplicate.
- Ordering, transaction và conflict resolution phức tạp.
- Rollback khó nếu hai schema đã diverge.

Ưu tiên một writer và một authoritative store. Nếu không tránh được dual-write, cần outbox/transactional boundary, idempotency, reconciliation và thời gian tồn tại ngắn được phê duyệt. Không bật dual-write chỉ để “đảm bảo dữ liệu có ở cả hai nơi”.

### 4.6. Offline state và operation identity

Với phiếu offline:

```text
operationId = stable UUID generated once
accountId   = authenticated owner
receiptId   = domain aggregate
payloadHash = normalized content hash
status      = PENDING | IN_FLIGHT | SYNCED | FAILED

retry:
  keep same operationId
  query/reconcile server state
  never create a new ID merely because ACK was lost
```

Shared feature phải dùng cùng operation identity với native implementation. Khi user chuyển feature giữa hai implementation, pending records vẫn thuộc cùng repository/outbox; không copy sang queue mới với ID mới.

### 4.7. Versioning của contract và persisted data

- API DTOs: additive changes ưu tiên; unknown fields được xử lý có chủ đích.
- Enum/status: có `UNKNOWN`/fallback cho giá trị mới.
- Persisted schema: version rõ, migration forward được test.
- Event/analytics: event name/property contract ổn định.
- Native bridge: schema version/handshake khi binary và shared bundle có thể lệch.
- Feature arguments: required/optional fields, default và validation.

Không tái sử dụng cùng một field với meaning khác. Không đổi units, timezone hoặc nullability mà không có migration/version. Nếu server và app update lệch nhịp, contract phải backward-compatible trong cửa sổ hỗ trợ.

## 5. Tích hợp shared feature vào ứng dụng native hiện hữu

### 5.1. Flutter add-to-app

Flutter có thể được nhúng vào ứng dụng Android/iOS hiện có theo mô hình **add-to-app**. Host native vẫn giữ app shell, có thể mở một Flutter route/screen khi cần. Các thành phần chính:

- Flutter module chứa Dart code và dependencies.
- Native host tích hợp Flutter engine/runtime theo hướng dẫn của đúng Flutter version.
- Android có thể hiển thị Flutter qua Activity/Fragment/View integration phù hợp.
- iOS có thể hiển thị Flutter qua FlutterViewController hoặc container phù hợp.
- Platform channels/Pigeon kết nối Dart feature với native services.
- Host router quyết định lúc nào mở/đóng Flutter feature.

Nguồn chính thức: [Flutter — Add Flutter to an existing app](https://docs.flutter.dev/add-to-app).

**Quyết định engine ownership:**

- Engine tạo mới cho mỗi lần mở giúp isolation nhưng tăng startup/memory cost.
- Engine được cache/reuse có thể giảm warm-up nhưng cần quản lý lifecycle, route state và memory.
- Một engine dùng chung không nên chứa state của account cũ khi user logout/switch account.
- Engine group/multiple engines chỉ dùng khi có nhu cầu và đã kiểm version/platform constraints.

Host phải biết ai tạo, giữ, attach, detach và destroy engine. Không tạo engine mới mỗi lần render một native view nếu không có lý do; cũng không giữ engine sống vô hạn nếu memory budget không cho phép.

### 5.2. Flutter navigation và native route handoff

Mẫu flow:

```text
Native Router
  -> opens Flutter route "product/detail"
  -> passes productId + verified session context
Flutter Feature
  -> user selects "view receipt"
  -> calls NavigationPort
Native Router
  -> opens native Receipt screen
  -> returns FeatureExit/result when appropriate
```

Route payload nên nhỏ và typed; entity lớn được đọc qua repository dùng chung. Không serialize toàn bộ object graph hoặc access token vào route. Host cần xử lý:

- Deep link vào shared route khi app cold-start/warm-start.
- Back/close gesture, Android system back và iOS navigation stack.
- Modal/child route được mở từ shared screen.
- Notification/action mở đúng feature và vẫn kiểm authorization.
- Shared feature trả result một lần, không double-complete khi activity/view controller recreate.

### 5.3. Flutter platform views và native UI

Nếu shared screen cần một native view như camera preview/map/system component:

- Dùng platform view chỉ khi native view semantics là cần thiết.
- Đo memory, compositing, scrolling và frame performance trên thiết bị thật.
- Định nghĩa create/dispose và ownership của native view.
- Tránh lồng nhiều platform views phức tạp trong list có recycle/scroll.
- Permission và hardware lifecycle vẫn do native implementation quản lý.

Không nhúng nguyên một native screen chỉ để giữ vài thao tác đặc thù nếu một native service/plugin mỏng đủ dùng; ngược lại, không viết lại native camera pipeline bằng shared widgets khi cần API chuyên sâu.

### 5.4. React Native brownfield integration

React Native có thể được tích hợp vào app native hiện hữu như một **surface/feature entry point**. Host native khởi tạo React Native runtime/host và mount React surface/view khi điều hướng tới feature. Chi tiết host APIs thay đổi theo React Native version và New Architecture; cần dùng tài liệu tích hợp đúng version, không copy ví dụ cũ sang project mới.

Các trách nhiệm:

- Native app giữ process startup, host navigation và account/session owner.
- React Native runtime được khởi tạo theo lifecycle và memory policy.
- Feature component được mount vào host container.
- Native Modules/TurboModules cung cấp services; Native Components/Fabric cung cấp native UI khi cần.
- JS bundle/Codegen/native dependencies được build và release đồng bộ.
- Khi surface unmount, event subscriptions và native resources được cleanup.

Nguồn: [React Native — Integration with Existing Apps](https://reactnative.dev/docs/integration-with-existing-apps) và [Native Platform](https://reactnative.dev/docs/native-platform).

### 5.5. React Native route and surface contract

Host không nên truyền mọi thứ qua một chuỗi JSON không version:

```typescript
type FeatureLaunch = {
  route: 'product-detail' | 'receipt-history';
  entityId: string;
  correlationId: string;
};

type HostNavigationRequest = {
  route: 'native-receipt-detail';
  entityId: string;
  requestId: string;
};
```

Đây là ví dụ TypeScript contract. Host vẫn xác minh account/session và quyền; `entityId` chỉ là định danh để feature đọc dữ liệu qua repository. Với New Architecture, event/method contract cần type spec phù hợp Codegen và native implementation tương ứng.

Khi React Native feature gọi host navigation:

1. Gửi request có `requestId`/correlation ID.
2. Host xác minh route, auth state và authorization.
3. Host mở native destination.
4. Host gửi result/cancel/error một lần.
5. React Native surface xử lý result và tiếp tục hoặc kết thúc flow.

Không để JS runtime tự tạo một navigation root cạnh tranh với native root. Có thể dùng nested navigation trong feature, nhưng top-level ownership phải được thống nhất.

### 5.6. Kotlin Multiplatform trong native host

Kotlin Multiplatform thường phù hợp để chuyển **domain/data layer** trước: Kotlin code dùng chung cho Android và iOS, trong khi UI vẫn native. iOS host có thể consume framework được build từ shared module qua Swift/Objective-C interoperability; cách đóng gói (XCFramework, CocoaPods/SPM integration hoặc project-specific setup) tùy build pipeline và Kotlin version.

Nguồn: [Kotlin Multiplatform — iOS integration](https://kotlinlang.org/docs/multiplatform-ios-integration-overview.html).

Lợi ích:

- Native Android/iOS navigation và UI không cần thay ngay.
- Use cases, validation, repositories và sync policy có thể có một implementation.
- iOS UI gọi shared API qua generated framework/interoperability.
- Platform-specific source sets giữ native APIs ở đúng target.

Rủi ro/công việc:

- Swift interop, framework export, binary compatibility và Xcode/Gradle integration.
- Coroutine/Flow callback/lifecycle integration ở Swift.
- Main-thread requirements và memory/ARC ownership.
- Build time, XCFramework slices, simulator/device architectures.
- Debug symbols, crash traces và release artifact verification.

### 5.7. Kotlin Multiplatform không bắt buộc chia sẻ UI

Có thể chọn:

| Mô hình | Android UI | iOS UI | Shared |
|---|---|---|---|
| Shared domain only | Native | Native | Domain/data |
| Shared domain + presentation | Native | Native | Use cases/state holder |
| Compose Multiplatform UI | Shared Compose UI hoặc native shell | Shared Compose UI hoặc native shell | UI + domain theo phạm vi |
| Hybrid feature | Shared phần phù hợp, native edge | Shared phần phù hợp, native edge | Contract + selective logic |

Đừng đổi UI chỉ vì đã đưa domain vào KMP. Một feature có thể dùng shared logic nhưng giữ SwiftUI/Compose để bảo toàn native UX và giảm rủi ro migration.

### 5.8. Chọn mức tích hợp tối thiểu

| Nhu cầu | Boundary nên ưu tiên |
|---|---|
| Chia sẻ validation/domain | Shared library/API, native UI giữ nguyên |
| Chia sẻ một screen/flow | Flutter/RN feature surface hoặc shared UI có host entry |
| Chia sẻ native hardware operation | Native module/plugin/platform adapter |
| Chia sẻ persistence | Repository contract và một storage owner |
| Chia sẻ background sync | Một scheduler owner + shared use case, không hai scheduler |
| Chuyển một native SDK sang common code | Adapter/expect-actual/bridge theo target |

**Chọn mức thay đổi nhỏ nhất giải quyết đúng vấn đề.** Migration không phải cuộc thi đưa càng nhiều code vào shared runtime càng tốt.

## 6. Quy trình native → shared theo từng feature

### 6.1. Stage 0 — Baseline và đóng băng behavior contract

Trước khi viết shared implementation:

1. Chọn một feature và xác định scope/platforms.
2. Ghi baseline native: business rules, UI states, API calls, persistence, analytics.
3. Thu crash-free sessions, latency, completion rate, network/error distribution.
4. Liệt kê permission, lifecycle, deep link, background và accessibility behavior.
5. Chụp test fixtures/contract cases từ native implementation.
6. Chọn owner, rollout cohort, kill switch và rollback route.

Không có baseline thì không biết migration mới tốt hơn hay chỉ khác hành vi.

### 6.2. Stage 1 — Tách interface trước khi thay implementation

Đưa native feature phía sau một abstraction/port:

```kotlin
interface ProductFeature {
    suspend fun load(productId: String): ProductState
    suspend fun addToReceipt(
        productId: String,
        receiptId: String,
        operationId: String
    ): AddItemResult
}

class NativeProductFeature(
    private val repository: ProductRepository
) : ProductFeature {
    override suspend fun load(productId: String) =
        repository.loadProductState(productId)

    override suspend fun addToReceipt(
        productId: String,
        receiptId: String,
        operationId: String
    ) = repository.addToReceipt(
        productId, receiptId, operationId
    )
}
```

Ví dụ rút gọn; native UI có thể vẫn là Compose/SwiftUI. Interface giúp test và đổi implementation mà không buộc router biết chi tiết implementation.

### 6.3. Stage 2 — Chuyển domain rules và contract dùng chung

- Tách validation/business rules khỏi view/controller.
- Chuẩn hóa typed models/errors và units/timezones.
- Tách repository interface khỏi native storage/network SDK.
- Giữ server/API contract tương thích.
- Dùng cùng test vectors cho native và shared logic.
- Đảm bảo auth/authorization vẫn được kiểm ở boundary đáng tin.

Không copy business logic sang shared rồi để native implementation cũ tiếp tục diverge. Một khi logic được chọn làm shared source of truth, native implementation phải gọi shared use case hoặc bị retire theo kế hoạch.

### 6.4. Stage 3 — Tích hợp shared implementation sau cùng interface

Tạo SharedProductFeature hoặc shared route/module. Hai implementation có thể được chọn qua factory:

```kotlin
enum class ProductImplementation {
    NATIVE,
    SHARED
}

class ProductFeatureFactory(
    private val native: ProductFeature,
    private val shared: ProductFeature,
    private val rollout: RolloutConfig
) {
    fun create(context: UserContext): ProductFeature {
        return if (rollout.useSharedProduct(context)) {
            shared
        } else {
            native
        }
    }
}
```

Đây là pseudocode. Rollout config cần được validate, có default an toàn và không được phép chọn implementation không có trong binary. Feature flag không cấp quyền truy cập hoặc thay thế runtime capability checks.

### 6.5. Stage 4 — So sánh behavior có kiểm soát

Có thể dùng:

- Shared unit tests với cùng fixtures như native.
- Contract tests cho repository/use case.
- Read-only shadow comparison cho kết quả tính toán.
- Offline fixture replay.
- Visual/UI tests cho state quan trọng.
- Canary user sessions.

Shadow execution chỉ phù hợp với operation không side effect hoặc có thể cách ly hoàn toàn. **Không chạy song song hai implementation để tạo receipt, thanh toán, upload, gửi notification hoặc ghi database thật.** Nếu cần so sánh command, dùng fake/sandbox hoặc read-only projection.

### 6.6. Stage 5 — Canary và ramp-up

Một ví dụ rollout giả định:

```text
Internal staff       1%
Pilot cohort         5%
Limited production  10%
Broader cohort      25%
Majority            50%
Default             100%
```

Các tỷ lệ chỉ là ví dụ; tăng theo volume, risk, support readiness và số liệu quan sát được. Mỗi bước có:

- Minimum sample size/observation window.
- Crash/ANR, feature failure, latency và completion thresholds.
- Data correctness/duplicate/lost-operation checks.
- Support ticket and rollback owner.
- Platform/device segmentation.

Không tăng rollout chỉ vì crash rate thấp nếu feature có thể âm thầm ghi sai dữ liệu hoặc bỏ qua event.

### 6.7. Stage 6 — Retire native implementation

Chỉ xóa native implementation khi:

- Shared implementation đạt acceptance criteria trên cả platform đã công bố.
- Cohort đủ lớn và observation window đủ dài.
- Rollback window/old app version compatibility đã được xử lý.
- Pending data/schema tương thích.
- Deep links, notifications, analytics và support docs cập nhật.
- Build size/startup/performance và crash không regression.
- Owner xác nhận native implementation không còn caller.

Không xóa code cũ ngay khi flag đạt 100%; các app version cũ vẫn có thể chạy và server/API phải tiếp tục tương thích trong thời gian hỗ trợ.

## 7. Quy trình shared → native cho feature cần platform control

### 7.1. Khi nào chuyển một feature về native?

Lý do hợp lý:

- API/hardware mới chưa được framework/plugin hỗ trợ đúng mức.
- Background/lifecycle cần behavior native có thể kiểm chứng.
- Latency/frame rate/memory/thermal không đạt target.
- Security boundary yêu cầu native SDK/secure hardware.
- Platform UX/accessibility behavior cần native control.
- Plugin/vendor dependency không được duy trì hoặc không đạt compliance.
- Feature chỉ tồn tại trên một platform và abstraction chung gây complexity không cần thiết.

Không chuyển về native chỉ vì “native luôn nhanh hơn”. Cần profile, benchmark, bug evidence hoặc security requirement; native code cũng có thể gây memory leak, lifecycle bug và performance regression.

### 7.2. Giữ domain contract, thay presentation/adapter

Ví dụ shared UI gọi use case chung nhưng native implementation đảm nhiệm capture:

```text
Shared Feature:
  CaptureDocumentUseCase
       |
       v
  DocumentCapturePort
       |
       +--> AndroidCameraCaptureAdapter
       |
       +--> IOSCameraCaptureAdapter

Result:
  DocumentDraft(uri/reference, metadata, checksum)
```

Domain không cần biết CameraX/AVFoundation class. Native adapter sở hữu camera session, permission, lifecycle và cleanup; shared feature nhận kết quả đã validate theo contract.

### 7.3. Native screen thay shared screen

Nếu toàn bộ UI/interaction cần native:

1. Giữ canonical route và repository/use case contracts.
2. Tạo native screen trên từng platform.
3. Chuyển navigation factory sang native implementation.
4. Đọc cùng domain data và persist cùng source of truth.
5. Map result/cancel/error về feature contract.
6. Giữ shared implementation trong binary tạm thời nếu cần rollback.
7. Rollout theo platform/cohort; kiểm UX parity theo business outcome, không ép pixel parity.

### 7.4. Shared domain vẫn có thể được giữ lại

Một feature trở về native UI không đồng nghĩa phải copy domain logic:

- Native UI gọi shared use case qua library.
- Shared repository contract vẫn dùng chung.
- Native platform adapter thực hiện camera/BLE/biometric.
- Domain model/error semantics vẫn nhất quán.
- Test vectors giữ nguyên để so behavior.

Đây thường là đường chuyển có ít rủi ro hơn nếu lý do di trú là UI performance hoặc native interaction, không phải business logic.

### 7.5. Khi phải chuyển domain implementation về native

Chỉ khi domain logic thật sự phụ thuộc platform-specific behavior hoặc shared library không còn đáp ứng requirement:

- Xác định logic nào là platform-specific và logic nào vẫn common.
- Tách canonical rules/specification khỏi implementation.
- Tạo contract tests trên Android/iOS để tránh drift.
- Định nghĩa version compatibility với server/persisted data.
- Chọn platform-specific owner và quy trình cập nhật rule song song.
- Đặt revisit trigger để tránh hai implementation tách biệt vĩnh viễn.

Không giữ hai business rule implementations chỉ vì migration gấp; nếu buộc phải có, phải có single spec, test vectors, owner và deadline/exit criterion.

## 8. Feature flag, canary rollout và rollback

### 8.1. Phân biệt feature flag với capability

Feature flag quyết định **implementation nào được phép chọn**. Runtime capability quyết định **thiết bị/user hiện có thể thực hiện operation không**. Authorization quyết định **user có quyền thực hiện không**.

```text
feature rollout enabled
    AND implementation included in binary
    AND host bridge initialized
    AND account/session valid
    AND required capability available
    AND authorization granted
    => feature may proceed
```

Không dùng feature flag để bỏ qua permission, entitlement, hardware check hoặc business authorization. Flag không thể thêm native module vào binary cũ.

### 8.2. Deterministic cohort assignment

Một rollout ổn định nên gắn với account/user/device cohort theo policy:

- User không đổi implementation ngẫu nhiên mỗi lần mở màn hình.
- Một flow đang chạy không đổi implementation giữa chừng.
- Cohort không làm rò rỉ account identifiers trong logs.
- Internal/test users có thể override trong môi trường kiểm thử.
- Flag có version, owner, expiry/removal date và default.
- Platform-specific rollout có thể khác nhau nếu parity chưa đạt.

Nếu dùng hash bucket, dùng stable opaque subject ID và thuật toán versioned. Không dùng raw email/phone/device serial làm key telemetry. Với app multi-account, quyết định cohort phải tránh cùng một receipt bị xử lý bởi hai implementation khác nhau sau account switch.

### 8.3. Flag evaluation và binary compatibility

Flag phải kiểm:

1. Implementation có được compile/link trong binary không?
2. Shared bundle/native module version có tương thích không?
3. Host API/bridge schema version có phù hợp?
4. User/account có nằm trong cohort?
5. Feature có được phép dùng theo policy?
6. Native capability và authorization có sẵn?

Nếu config server bật shared implementation nhưng binary cũ chưa có shared module, app phải fallback về implementation an toàn hoặc giữ feature disabled. Không crash do lookup module thiếu.

### 8.4. Canary metrics

Đo theo platform, OS, device family, app version, framework/plugin version và cohort:

| Metric | Cần theo dõi |
|---|---|
| Startup | Cold/warm start, engine/runtime initialization |
| Navigation | Open/close success, back errors, deep-link routing |
| Feature completion | Started → completed/cancelled/failed |
| Performance | P50/P95 latency, frame time, memory, battery |
| Reliability | Crash-free sessions, ANR, native exception |
| Data correctness | Duplicate, lost operation, reconciliation mismatch |
| Offline | Pending age, retry success, queue size |
| Capability | Unsupported/permission/bridge failure reason |
| User impact | Abandonment, support tickets, accessibility defects |

Không dùng một metric tổng hợp duy nhất. Crash rate tốt nhưng duplicate records tăng vẫn là regression nghiêm trọng.

### 8.5. Rollback là route switch, không phải xóa dữ liệu

Khi cần rollback:

1. Dừng tăng cohort và bật kill switch/disable rollout.
2. Ngăn tạo side effects mới bằng implementation lỗi.
3. Giữ pending drafts/outbox và operation IDs.
4. Chuyển route về implementation cũ nếu binary còn hỗ trợ.
5. Reconcile các operations đã commit hoặc đang in-flight.
6. Kiểm schema/API tương thích với implementation cũ.
7. Xác minh analytics và metrics sau rollback.
8. Chỉ xóa code/flag khi incident được đóng và compatibility window hết.

**Không xóa shared database hoặc reset app storage để rollback** trừ khi có kế hoạch khôi phục dữ liệu được kiểm chứng và được phê duyệt.

### 8.6. Schema forward/backward compatibility

Một rollback chỉ an toàn nếu implementation cũ có thể đọc trạng thái dữ liệu mà implementation mới đã ghi. Vì vậy:

- Ưu tiên additive schema changes trong giai đoạn coexistence.
- Trì hoãn drop/rename column hoặc destructive migration.
- Tách schema migration khỏi feature routing khi có thể.
- Kiểm old app version/server compatibility.
- Có backup/export/reconciliation plan cho data transformation khó đảo ngược.
- Đánh dấu migration state để không chạy lại copy/cutover hai lần.

Nếu shared implementation đã ghi format mà native implementation cũ không hiểu, remote flag về native không đủ để rollback. Cần compatibility adapter hoặc hotfix.

### 8.7. Rollback trigger

Định nghĩa trước ngưỡng:

| Trigger | Hành động |
|---|---|
| Crash/ANR vượt baseline đã phê duyệt | Stop ramp, disable cohort |
| Duplicate/lost records khác 0 ở invariant P0 | Immediate NO-GO/rollback |
| Authorization/privacy violation | Disable affected path, incident response |
| Completion rate giảm dưới threshold | Hold rollout, investigate |
| P95 latency vượt budget | Hold/reroute theo platform |
| Native/shared route loop hoặc data corruption | Kill switch + preserve state |
| Bridge version mismatch | Disable shared implementation safely |

Ngưỡng số cụ thể phải lấy từ SLO/business risk của sản phẩm, không sao chép ngưỡng minh họa một cách máy móc.

## 9. Build, packaging và release pipeline cho app hybrid

### 9.1. Native host và shared module phải phát hành đồng bộ

Một release có thể chứa:

- Android app bundle/APK và native dependencies.
- iOS app archive/IPA, framework bundles và entitlements.
- Flutter module/Dart assets hoặc React Native JS bundle.
- KMP framework/AAR/XCFramework hoặc shared library.
- Native plugins/modules và vendor SDK.
- Feature flag defaults, route registry và migration scripts.

CI cần build đúng **host + shared module + bridge + release artifact**. Build shared module riêng pass không chứng minh app host link/initialize/navigation/signing thành công.

### 9.2. Build compatibility matrix

| Layer | Android cần kiểm | iOS cần kiểm |
|---|---|---|
| Host | Gradle/AGP/Kotlin/JDK, manifest merge | Xcode/Swift, app target, build settings |
| Shared runtime | Flutter engine/plugin, RN runtime/Codegen, KMP Android target | Flutter engine/framework, RN iOS pods, KMP framework |
| Native bridge | AAR/JNI/ABI, ProGuard/R8 | XCFramework slices, Obj-C/Swift interop |
| App lifecycle | Activity/task/process, multi-window | Scene/App lifecycle, UIViewController |
| Signing | App signing, app links/intent filters | Provisioning, entitlements, capabilities |
| Assets | Dart/JS/assets/resources | Bundled resources/localizations/framework resources |
| Release | AAB/APK install/upgrade | Archive/export/install/TestFlight distribution |

Pin dependency versions và ghi build provenance. Tránh lấy một shared module artifact từ nhánh khác hoặc môi trường khác không cùng source revision.

### 9.3. Flutter add-to-app release

- Build Flutter module theo integration guide của project.
- Kiểm engine/runtime assets được đóng gói đúng vào native host.
- Kiểm plugin registration và native dependencies trên release build.
- Test cached/new engine path, warm/cold startup và memory.
- Kiểm iOS framework embedding/signing và Android Gradle integration.
- Kiểm host navigation/back/deep links và route arguments.
- Test release artifact sau minification/strip/signing.

### 9.4. React Native brownfield release

- Bundle JS và native binary phải tương thích.
- Codegen/spec/native implementation phải đồng bộ.
- Native dependencies/pods/Gradle artifacts phải được resolve đúng.
- Kiểm New Architecture/interop mode theo cấu hình sản phẩm.
- Test JS bundle load, source map/crash symbolication và runtime initialization.
- Nếu có OTA update, chỉ cập nhật JS tương thích native binary và policy/store rules; không giả OTA có thể thêm native code.

### 9.5. Kotlin Multiplatform release

- Build Android artifact và iOS framework cho đúng targets/architectures.
- Kiểm Swift API surface/export, nullability, exceptions và coroutine interop.
- Kiểm framework linking/embedding và dSYM/debug symbols.
- Đảm bảo Gradle/Xcode CI dùng cùng version catalog/toolchain đã pin.
- Test shared module khi host native build ở Debug và Release.
- Không chỉ chạy common tests; chạy iOS/Android platform integration tests.

### 9.6. Store review, app metadata và user communication

Di trú implementation có thể làm thay đổi:

- Permission prompts/usage descriptions.
- Privacy manifests/data safety declarations và vendor SDK disclosures.
- Background modes/foreground service notifications.
- App size, launch behavior và crash diagnostics.
- Accessibility behavior và localization.
- Screenshot/feature description/support docs nếu behavior thay đổi.

Không mô tả một feature “available trên mọi thiết bị” nếu native/shared implementation chỉ hỗ trợ một phần fleet. Feature flag server-side không thay store metadata hoặc disclosure cần có trong binary.

## 10. Test strategy cho coexistence và migration

### 10.1. Test ở bốn ranh giới

1. **Domain contract:** cùng input → cùng business outcome, không phụ thuộc UI framework.
2. **Host integration:** route, session, lifecycle, permission và result handoff.
3. **Persistence/API:** schema, cache, outbox, idempotency, server compatibility.
4. **User journey:** deep link → feature → native/shared navigation → process interruption → resume.

### 10.2. Contract tests cho hai implementations

Một test suite chung nên chạy trên native và shared implementations:

```text
Given:
  authenticated account A
  product P with stock revision R
  receipt Q
  operation ID O

When:
  add product P to receipt Q using O

Then:
  same validation result
  same domain error code
  same operation identity
  no duplicate after retry
  same persisted/business outcome
```

Không yêu cầu hai UI phải giống từng pixel. Contract test xác nhận business behavior, authorization, persistence và side effects. UI test riêng kiểm accessibility, navigation và platform conventions.

### 10.3. Coexistence test matrix

| Host | Feature | Kịch bản |
|---|---|---|
| Android native | Android native | Baseline regression |
| Android native | Flutter/RN shared UI | Open/close/back/deep link |
| Android native | KMP shared domain + Compose | DI, lifecycle, Flow, repository |
| iOS native | iOS native | Baseline regression |
| iOS native | Flutter/RN shared UI | View controller/surface lifecycle |
| iOS native | KMP shared domain + SwiftUI | Framework interop, coroutine, memory |
| Mixed route | Native → shared → native | Nested navigation/result exactly once |
| Mixed state | Shared → background → native resume | Draft/outbox/session preserved |

### 10.4. Test old and new app versions together

Trong migration, user không cập nhật đồng thời:

- App version cũ có thể gọi API/server cũ.
- App version mới có shared feature và native fallback.
- Backend có thể deploy trước/sau mobile app.
- Remote config có thể đến trễ hoặc app offline.
- User có thể update app khi operation đang pending.

Test version skew: old app/new backend, new app/old cached config, app upgrade khi outbox có records, rollback sau schema additive migration. Không giả định server và app phát hành cùng thời điểm.

### 10.5. Offline, process death và recovery

Kiểm:

- User nhập draft trong native, đóng app, mở lại shared feature.
- Shared feature ghi pending operation, process bị kill trước ACK.
- User chuyển implementation sau khi đã có pending data.
- Account logout/switch khi shared runtime còn sống.
- Network mất giữa local commit và server response.
- Permission revoke khi native adapter đang active.
- Feature flag đổi trong lúc screen đang mở.

Operation đang chạy nên hoàn tất trong implementation đã khởi tạo hoặc được cancel/reconcile an toàn; không chuyển nửa chừng sang implementation khác.

### 10.6. Accessibility và localization parity

Di trú UI phải kiểm:

- Screen reader labels/roles/hints và traversal order.
- Dynamic text/font scaling, contrast, touch target.
- Keyboard/focus, hardware back và switch control.
- RTL, pluralization, date/number/currency/timezone.
- Error announcements, loading state và focus restore sau dialog.
- Platform conventions (navigation bar, safe areas, gestures).

Không coi pixel parity là accessibility parity. Shared UI có thể cần native semantics hoặc platform-specific adjustments.

### 10.7. Performance và resource tests

Đo riêng:

- Cold/warm app startup và shared runtime initialization.
- Time to interactive cho feature.
- Peak memory khi native host + shared runtime cùng tồn tại.
- CPU/GPU/frame time, image decode, scroll performance.
- Battery/network usage của background sync.
- Binary size và install/update time.
- Memory leak khi open/close feature lặp nhiều lần.

Đặt budget trước khi migrate; đo cùng device/OS/build type để so sánh công bằng.

## 11. Quyết định kiến trúc, chi phí và tổ chức đội ngũ

### 11.1. So sánh các phương án migration

| Phương án | Phù hợp khi | Rủi ro/chi phí |
|---|---|---|
| Giữ native, chia sẻ domain | Muốn chia sẻ business rules, giữ native UI | Swift/Kotlin interop, shared library maintenance |
| Flutter add-to-app | Muốn chia sẻ một UI flow có boundary rõ | Runtime/engine, app size, navigation/lifecycle integration |
| React Native brownfield | Team có React/JS expertise, cần shared surface | JS runtime, Codegen/native modules, host integration |
| KMP shared library | Muốn common Kotlin logic, giữ SwiftUI/Compose | Swift interop, framework packaging, build tooling |
| Compose Multiplatform UI | Có thể chia sẻ UI và chấp nhận platform-specific edges | UX parity, native interop và lifecycle |
| Native adapter trong shared UI | UI chung nhưng hardware/platform APIs khác | Bridge complexity, testing và ownership |
| Repatriate một feature về native | Feature cần native control/performance/security | Hai native implementations và rule parity |

Không có phương án thắng tuyệt đối. Quyết định phụ thuộc feature boundary, team skill, platform parity, lifecycle, data ownership, toolchain và support horizon.

### 11.2. Tính tổng chi phí sở hữu (TCO)

Không chỉ tính số dòng code được xóa. Một ước lượng migration nên gồm:

```text
TCO over evaluation horizon =
  discovery + architecture + implementation
  + host integration + native bridge
  + data/schema migration
  + test automation + device lab
  + CI/build/signing changes
  + rollout/support/incident handling
  + framework/plugin upgrades
  + long-term maintenance
  - verified duplicate work removed
```

Chi phí tăng nếu:

- Phải duy trì native và shared implementation trong nhiều release.
- Shared runtime tăng startup/memory/app size.
- Plugin cần fork và tự maintain.
- Team cần kỹ năng mới nhưng chưa có reviewer/owner.
- Native SDK/API changes buộc bridge update.
- Rollback yêu cầu backward-compatible data format lâu hơn.

Chi phí có thể giảm nếu shared domain thay thế thật sự duplicate business rules, giảm bug parity, dùng chung test vectors và giảm số nơi cần cập nhật khi rule đổi.

### 11.3. Migration cost model cho feature

Một model ước lượng có thể dùng:

| Hạng mục | Estimate |
|---|---|
| Discovery/behavior mapping | Person-days |
| Contract/interface extraction | Person-days |
| Shared/native implementation | Person-days |
| Host routing/lifecycle integration | Person-days |
| Data/schema/outbox migration | Person-days |
| Test automation/device matrix | Person-days |
| Release/rollout/rollback | Person-days |
| Post-release observation/support | Calendar days |

Estimate phải nêu assumption, unknowns và confidence. Đừng cộng một con số “code conversion” rồi bỏ qua integration, QA, signing, support và app-store release lead time.

### 11.4. Architecture Decision Record (ADR)

Một ADR cho migration feature cần:

1. **Context:** pain point và business requirement.
2. **Current state:** native/shared implementation, owners, dependencies.
3. **Options:** keep native, shared domain, shared UI, native adapter, repatriate.
4. **Evidence:** benchmark, plugin/source review, device tests, cost estimates.
5. **Decision:** chosen boundary/owner and rejected alternatives.
6. **Data plan:** source of truth, schema compatibility, outbox/idempotency.
7. **Rollout:** flags/cohorts, metrics, stop thresholds.
8. **Rollback:** route switch, data compatibility, incident owner.
9. **Consequences:** maintenance, platform differences, known gaps.
10. **Revisit trigger:** OS/framework change, SLO miss, plugin deprecation, team change.

ADR phải ghi **tại sao** một phần tiếp tục native và một phần được shared. “Tỷ lệ code share sẽ tăng” không phải lý do đủ.

### 11.5. Ownership matrix

| Workstream | Accountable owner | Phải chịu trách nhiệm |
|---|---|---|
| Product scope/feature parity | Product owner | Behavior, platform scope, user communication |
| Host integration | Android/iOS host owner | Startup, routing, lifecycle, signing |
| Shared feature | Shared framework owner | Runtime, UI/module, dependency upgrades |
| Domain/data | Domain/data owner | Business rules, source of truth, schema, idempotency |
| Native bridge | Platform owner | Permissions, hardware, lifecycle, native errors |
| Test/release | QA/release owner | Device matrix, gates, canary, rollback |
| Security/privacy | Security/privacy owner | Threat model, disclosures, access controls |
| Support/operations | Support/on-call owner | Diagnostics, incident runbooks, compatibility matrix |

Một người có thể đảm nhiệm nhiều vai trò trong team nhỏ, nhưng **mỗi responsibility phải có một accountable owner**.

### 11.6. Tránh tạo “hai đội, hai sản phẩm”

Trong giai đoạn coexistence:

- Dùng một backlog/roadmap cho feature behavior, không tách shared/native thành hai sản phẩm.
- Review contract/API changes cùng Android/iOS/shared owners.
- Dùng cùng fixtures và acceptance criteria.
- Có platform-specific exception list được duy trì.
- Không để shared team tự đổi schema hoặc route mà host team không biết.
- Có release train/version matrix và escalation path.

### 11.7. Definition of Done cho một feature đã di trú

Feature chỉ được đánh dấu migrated khi:

- Một implementation được chọn làm active theo từng cohort/platform.
- Business contract, data ownership và permission behavior rõ.
- Old implementation không còn ghi side effect khi inactive.
- Route/deep link/back/lifecycle hoạt động.
- Offline/outbox/recovery và account switch được test.
- Rollback và schema compatibility đã được chứng minh.
- Metrics đạt baseline/SLO.
- Support docs, ownership và migration ADR cập nhật.
- Code/flag cũ chỉ bị xóa khi compatibility window kết thúc.

## 12. Observability và đo parity trong thời gian coexistence

### 12.1. Event contract ổn định qua hai implementation

Ví dụ event:

```text
feature_opened
feature_completed
feature_cancelled
feature_failed
feature_fallback_used
feature_migration_variant_selected

Common properties:
  feature_id
  implementation_variant = native | shared
  platform
  app_version
  framework_version
  route_version
  result_code
  correlation_id
```

Không gửi PII/token/raw sensor data vào analytics. User/account identifiers phải được pseudonymize theo policy. Event naming và properties không được đổi chỉ vì implementation đổi.

### 12.2. Tránh double-count analytics

Nếu native host và shared feature đều ghi event feature_opened, cùng một lần mở có thể thành hai events. Quy định:

- Một owner ghi event cho mỗi business transition.
- Correlation/operation ID để dedupe.
- Native host ghi navigation-level events; feature ghi business outcome-level events theo contract.
- Shadow implementation không phát production analytics.
- Retry/relaunch không emit completed lần hai nếu event đã commit.

### 12.3. So sánh parity bằng business outcome

So sánh native và shared theo:

- Completion rate theo cùng denominator.
- Validation/error code distribution.
- API request count và server result.
- Data consistency/duplicate/lost operations.
- Offline queue age/retry.
- Time-to-interactive và P95 task completion.
- Crash/ANR/memory/thermal.
- Accessibility defects/support contacts.

Không chỉ so UI screenshot hoặc số màn hình đã port. Một feature có thể nhìn giống nhưng validation khác hoặc bỏ qua authorization.

### 12.4. Segmentation bắt buộc

Phân tích ít nhất theo:

- Android vs iOS.
- OS version/device family.
- Native vs shared implementation variant.
- App/framework/plugin version.
- Feature flag cohort.
- Online/offline.
- New/returning session nếu phù hợp.
- Permission/capability state.

Nếu aggregate metric tốt nhưng một nhóm iOS cũ có completion thấp, không thể tuyên bố migration thành công cho toàn bộ support matrix.

### 12.5. Correlation ID và diagnostics

Một operation có thể đi qua host → shared UI → native bridge → repository → backend. Dùng correlation/operation IDs để nối log mà không ghi payload nhạy cảm. Ghi:

- Route/feature ID và implementation variant.
- Host/shared/native component version.
- Lifecycle transition timestamps.
- Typed error/reason code.
- Operation state transitions.
- Schema/bridge version.
- Redacted diagnostic reference.

Không ghi raw access token, password, biometric result details, location coordinates, health data hoặc peripheral identifiers nếu không có lý do và policy cho phép.

### 12.6. Migration dashboard

Dashboard có thể gồm:

| Nhóm | Chỉ số |
|---|---|
| Adoption | Eligible users, selected variant, fallback rate |
| Reliability | Crash-free, ANR, bridge init failures |
| User outcome | Completion, abandonment, validation failures |
| Performance | Startup, P50/P95, memory, frame time |
| Data | Pending age, duplicate count, reconciliation mismatch |
| Compatibility | Platform/OS/device/framework/plugin segments |
| Operations | Support ticket, rollback, incident count |

Một feature flag đạt 100% không đồng nghĩa feature đã migrated: cần xem app versions cũ, fallback, callers còn lại, pending data và compatibility horizon.

## 13. Thực hành: sáu tình huống di trú độc lập

### 13.1. Quy ước

Sáu nhánh **A–F độc lập hoàn toàn**. Không cộng người dùng, thời gian, record hoặc điểm giữa các nhánh. Tất cả số liệu là giả định giáo dục. Nếu dữ kiện không chứng minh một điều kiện, ghi UNKNOWN thay vì tự coi PASS.

```text
Weighted score (%) =
  sum(weight × score) / (5 × sum(weight)) × 100%.

Rate (%) = numerator / matching denominator × 100%.

Sequential path = sum of all sequential task durations.
Parallel path = longest parallel lane + shared setup/tail.

Migration correctness:
  records copied + integrity verified + ownership preserved.
```

### 13.2. Nhánh A — Chọn feature đầu tiên để native → shared

Một đội có bốn feature và chấm theo scorecard 0–5, trọng số:

| Tiêu chí | Trọng số |
|---|---:|
| Business isolation | 3 |
| Platform parity | 2 |
| Data ownership clarity | 3 |
| Native dependency simplicity | 2 |
| Testability | 2 |
| Rollback safety | 3 |
| User impact containment | 2 |
| Team readiness | 2 |

| Feature | Isolation | Parity | Data owner | Native dependency | Testability | Rollback | Containment | Team |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Product lookup | 5 | 5 | 5 | 4 | 5 | 5 | 4 | 5 |
| BLE scanner | 3 | 2 | 4 | 0 | 3 | 2 | 3 | 4 |
| Offline receipt sync | 3 | 4 | 2 | 3 | 3 | 1 | 2 | 3 |
| Help center | 5 | 5 | 5 | 5 | 4 | 5 | 5 | 5 |

Hard constraints:

- Help center có owner, nhưng đang được thay bởi hệ thống CMS trong cùng quý; chưa được phép bắt đầu migration cho đến khi API/content contract ổn định.
- Product lookup không có P0 side effects ngoài read-only API/cache và có thể route về native implementation.
- BLE scanner cần native hardware/background integration chưa có PoC.
- Offline receipt sync có 2 stores/outboxes chưa thống nhất, chưa có data owner.

Câu hỏi:

1. Tính weighted score cho từng feature.
2. Feature nào có score cao nhất?
3. Có nên chọn help center ngay không? Vì sao?
4. Feature đầu tiên hợp lý nhất là gì và tại sao?
5. Những hard blockers của BLE scanner và offline receipt sync là gì?
6. Vì sao scorecard không thể tự động quyết định migration?
7. Evidence nào cần thu trước khi duyệt ADR cho feature được chọn?
8. Nêu một boundary tối thiểu giúp native UI và shared domain cùng hoạt động.

### 13.3. Nhánh B — Ước lượng critical path cho một feature slice

Một migration giả định cần các công việc sau:

```text
Shared contract/interface extraction:       8 person-days
Native baseline tests:                      6 person-days
Shared implementation:                     14 person-days
Host navigation/lifecycle integration:      9 person-days
Persistence compatibility work:             7 person-days
End-to-end + device validation:             10 person-days
Release/rollout preparation:                 4 person-days
```

Các công việc:

- Shared contract và native baseline tests chạy song song.
- Shared implementation chỉ bắt đầu sau khi contract hoàn tất.
- Host integration chỉ bắt đầu sau contract; chạy song song với shared implementation.
- Persistence compatibility chỉ bắt đầu sau contract; chạy song song với shared implementation và host integration.
- E2E/device validation chỉ bắt đầu sau implementation, host integration và persistence compatibility.
- Release preparation bắt đầu sau E2E/device validation.

Câu hỏi:

1. Thời gian critical path nếu chạy đúng dependency graph?
2. Thời gian nếu làm tuần tự tất cả task?
3. Tiết kiệm bao nhiêu calendar days theo critical path (giả định đủ nhân lực)?
4. Bottleneck nằm ở lane nào?
5. Nếu persistence compatibility tăng từ 7 lên 12 ngày, critical path thay đổi thế nào?
6. Có thể bỏ native baseline tests để rút ngắn lịch không?
7. Những task nào có thể thực sự chạy song song mà không tạo conflict?
8. Vì sao person-days và calendar days không phải cùng một đại lượng?

### 13.4. Nhánh C — Đánh giá canary native/shared

Một rollout giả định thu được hai nhóm có cùng điều kiện device/OS:

| Nhóm | Sessions | Completed | Failed | Abandoned |
|---|---:|---:|---:|---:|
| Native baseline | 2.000 | 1.940 | 20 | 40 |
| Shared canary | 1.000 | 950 | 25 | 25 |

Các nhóm không chồng lấn; mỗi session kết thúc đúng một trạng thái. Trong shared canary, có **8 duplicate records** được phát hiện sau reconciliation; native baseline không ghi nhận duplicate trong mẫu này. P95 completion time: native **1,8 giây**, shared **2,4 giây**.

Release policy giả định:

- Failure rate không được cao hơn native quá **0,5 percentage points**.
- Duplicate record ở business operation là **hard blocker**, dù tỷ lệ completion đạt.
- P95 latency không được vượt native hơn **25%** nếu không có phê duyệt product/performance.

Câu hỏi:

1. Completion rate, failure rate và abandonment rate của mỗi nhóm?
2. Failure-rate gap tính theo percentage points?
3. Shared P95 tăng bao nhiêu phần trăm so với native?
4. Có đạt failure threshold không?
5. Có được ramp-up không khi xuất hiện 8 duplicate records?
6. Cần dừng rollout, rollback hay chỉ giảm cohort?
7. Nêu nguyên nhân cần điều tra ở bridge/outbox/analytics.
8. Những metric nào cần phân đoạn thêm theo platform/device/app version?

### 13.5. Nhánh D — Data cutover và integrity verification

Một feature lịch sử phiếu chuyển từ native store sang shared repository trong một đợt migration giả định:

| Nhóm nguồn | Records |
|---|---:|
| Valid records | 11.940 |
| Duplicate extra rows đã xác định theo business key (canonical rows đã nằm trong valid set) | 30 |
| Orphan records không có parent receipt hợp lệ | 20 |
| Malformed records không parse được | 10 |
| **Tổng nguồn** | **12.000** |

Migration policy đã được phê duyệt:

- Chỉ copy valid records.
- 30 duplicate extra rows không được copy; canonical record tương ứng nằm trong nhóm valid, lưu audit mapping theo deterministic business key.
- Orphan/malformed được quarantine để xử lý, không tự xóa.
- Sau copy, checksum verification báo **6 records mismatch** trong số records valid đã copy.
- Chưa cutover quyền write cho đến khi mọi mismatch được giải quyết.

Câu hỏi:

1. Bao nhiêu records được phép copy ở bước đầu?
2. Bao nhiêu duplicate/orphan/malformed cần audit hoặc quarantine?
3. Integrity pass rate trước khi xử lý 6 mismatches?
4. Có được cutover khi còn 6 mismatches không?
5. Nêu thứ tự xử lý và verify.
6. Vì sao không được “fix” bằng cách copy tất cả 12.000 records và dual-write?
7. Cần giữ mapping/source IDs nào để trace rollback?
8. Khi nào được chuyển ownership write sang shared repository?

### 13.6. Nhánh E — Tính parity theo trọng số và scope decision

Một feature gồm 4 capability với trọng số:

| Capability | Weight | Android shared | iOS shared |
|---|---:|---|---|
| Product detail/read-only | 35 | Full | Full |
| Add to draft receipt | 30 | Full | Full |
| Offline draft restore | 20 | Full | Partial |
| Background attachment upload | 15 | Partial | Unsupported |

Quy ước: Full = 100% trọng số; Partial = 50%; Unsupported = 0%. Product brief muốn tuyên bố “feature parity 100%” trước khi marketing ra mắt. Không có UNKNOWN trong nhánh E.

Câu hỏi:

1. Weighted coverage Android?
2. Weighted coverage iOS?
3. Gap theo percentage points?
4. Capability nào đóng góp vào gap lớn nhất?
5. Có thể phát hành iOS scope giới hạn không?
6. Cần điều chỉnh product copy/support matrix/fallback như thế nào?
7. Có nên chuyển cả feature về native hay chỉ attachment upload?
8. Nêu ADR boundary đề xuất.

### 13.7. Nhánh F — Rollback sau schema additive migration

Shared feature đã rollout cho 20% users và thêm hai cột nullable `source_variant` và `schema_revision` vào bảng receipt. Native implementation cũ:

- Đọc các cột cũ như trước.
- Không tham chiếu hai cột mới.
- Không drop/rename cột cũ.
- Cùng dùng repository facade và operation IDs.

Trong cohort, có **400 pending operations**:

- 250 đã được backend commit nhưng app chưa nhận ACK.
- 150 chưa commit ở backend.

Team phát hiện lỗi UI và muốn route về native implementation cũ. Backend idempotency sử dụng cùng stable operation ID và account scope. Schema change đã được xác minh là additive, nullable, old reader ignores unknown columns.

Câu hỏi:

1. Có thể route về native implementation cũ không? Điều kiện?
2. Có được xóa 400 pending records để rollback không?
3. Recovery cần xử lý 250 lost ACK và 150 chưa commit thế nào?
4. Nếu native implementation tạo operation ID mới cho 250 lost ACK, hậu quả?
5. Vì sao schema additive giúp rollback nhưng không tự bảo đảm rollback an toàn?
6. Những metrics/evidence nào cần kiểm sau rollback?
7. Khi nào được drop shared feature code/flag?
8. Nêu các trường hợp mà route switch không đủ và cần data migration/hotfix.

### 13.8. Hồ sơ học viên cần nộp

1. Feature inventory và dependency/ownership map.
2. Weighted scorecard có hard-blocker review.
3. ADR cho một feature slice và chiều di trú.
4. Native/shared feature contract và route/lifecycle handoff.
5. Data ownership/schema/outbox/idempotency plan.
6. Flutter add-to-app, React Native brownfield hoặc KMP host integration plan.
7. Canary/metrics/rollback plan có ngưỡng và owner.
8. Đáp án A–F với công thức, denominator, đơn vị và quyết định.

## 14. Đáp án và tự đối chiếu sáu nhánh

### 14.1. Nhánh A — Help center điểm cao nhưng Product lookup là lựa chọn khả thi

Tổng trọng số:

```text
3 + 2 + 3 + 2 + 2 + 3 + 2 + 2 = 19.
Maximum score = 5 × 19 = 95.
```

| Feature | Weighted points | Coverage |
|---|---:|---:|
| Product lookup | 91 | 91/95 = 95,79% |
| BLE scanner | 51 | 51/95 = 53,68% |
| Offline receipt sync | 48 | 48/95 = 50,53% |
| Help center | 93 | 93/95 = 97,89% |

Help center có score cao nhất nhưng **không được bắt đầu** trước khi CMS API/content contract ổn định. Trong các feature đủ điều kiện, **Product lookup** là lựa chọn đầu tiên hợp lý: read-only, boundary rõ, parity cao, data owner rõ và có rollback route.

Blockers:

- BLE scanner: native hardware/background dependency, chưa có PoC; điểm native dependency simplicity bằng 0.
- Offline receipt sync: hai stores/outboxes và chưa có data owner; rollback safety thấp. Cần giải quyết source of truth/idempotency trước.

Scorecard chỉ sắp xếp ưu tiên; hard constraint, data ownership, security và readiness vẫn có quyền phủ quyết. Trước ADR cần baseline behavior, API contract, permission/route map, cache owner, tests, SLO, rollback path và accountable owner. Boundary tối thiểu: native screen gọi shared use case/repository contract qua DI; host giữ route/session; chỉ một repository owner ghi dữ liệu.

### 14.2. Nhánh B — Critical path 36 ngày, tuần tự 58 ngày

Contract extraction 8 ngày và native baseline tests 6 ngày chạy song song:

```text
Setup/baseline parallel lane = max(8, 6) = 8 days.

After contract:
  shared implementation = 14 days
  host integration = 9 days
  persistence compatibility = 7 days
  these lanes run in parallel.

Critical lane = max(14, 9, 7) = 14 days.

E2E/device validation = 10 days.
Release preparation = 4 days.

Critical path = 8 + 14 + 10 + 4 = 36 calendar days.

Fully sequential = 8 + 6 + 14 + 9 + 7 + 10 + 4
                 = 58 calendar days.

Calendar saving = 58 - 36 = 22 days.
Total effort = 58 person-days (before coordination/rework).
```

Lane bottleneck là shared implementation 14 ngày. Nếu persistence compatibility tăng từ 7 lên 12 ngày, lane dài nhất vẫn là 14 ngày nên critical path **vẫn 36 ngày**. Không bỏ native baseline tests vì cần behavior oracle/fixtures. Contract và baseline tests có thể song song; sau contract, implementation/host/persistence lanes có thể song song nếu owners và interfaces được chốt. Person-days là tổng effort của con người; calendar days phụ thuộc dependency graph và số người/runner sẵn có.

### 14.3. Nhánh C — Không được ramp-up vì failure gap và duplicate records

```text
Native:
  completed = 1,940 / 2,000 = 97.0%
  failed    =    20 / 2,000 =  1.0%
  abandoned =    40 / 2,000 =  2.0%

Shared:
  completed = 950 / 1,000 = 95.0%
  failed    =  25 / 1,000 =  2.5%
  abandoned =  25 / 1,000 =  2.5%

Failure-rate gap = 2.5% - 1.0% = 1.5 percentage points.

P95 increase:
  (2.4 - 1.8) / 1.8 × 100 = 33.33%.
```

Shared failure gap **1,5 percentage points**, vượt ngưỡng 0,5 pp; P95 tăng **33,33%**, vượt budget 25%; đồng thời có 8 duplicate records là hard blocker. Không ramp-up. Dừng tăng cohort và rollback/disable shared path theo incident policy; giữ pending data/outbox và reconcile trước khi chuyển về native. Điều tra:

- Host/shared bridge có tạo cùng command hai lần không?
- Listener/remount có duplicate events?
- Native và shared cùng ghi outbox?
- Retry dùng operation ID mới?
- Analytics đếm event hai lần hay backend thật sự có duplicate records?
- Account/session/route transition có kích hoạt lại side effect?

Segmentation thêm theo Android/iOS, OS/device, app/framework/plugin version, cohort, online/offline, route entry và permission state. Không được gọi duplicate backend records là analytics issue nếu đã xác minh record thực.

### 14.4. Nhánh D — 11.940 records được phép copy, nhưng chưa cutover

```text
Valid canonical records eligible for copy = 11,940.
Duplicate extra rows excluded and audited = 30.
Orphan records to quarantine = 20.
Malformed records to quarantine = 10.

Checksum matches = 11,940 - 6 = 11,934.
Integrity pass rate = 11,934 / 11,940 × 100
                   ≈ 99.9497%.
Mismatch rate = 6 / 11,940 × 100
              ≈ 0.0503%.
```

Không cutover khi còn 6 mismatch vì policy yêu cầu mọi mismatch được giải quyết. Quy trình:

1. Giữ native store là authoritative writer.
2. Copy valid records theo deterministic mapping, lưu source ID/business key.
3. Dedupe theo policy và lưu audit mapping cho duplicate rows.
4. Quarantine orphan/malformed; không xóa nguồn.
5. Verify record count, checksums, references, timestamps, ownership/encryption.
6. Sửa hoặc re-copy 6 mismatches và chạy lại verification.
7. Chạy read-only comparison và backup/restore test.
8. Sau approval mới chuyển write owner; giữ rollback compatibility.

Sau khi loại 30 duplicate extra rows, có 11.940 canonical records đủ điều kiện copy; 20 orphan và 10 malformed được quarantine. Copy cả 12.000 và dual-write sẽ mang duplicate/orphan/malformed vào shared store và tạo hai writer. Mapping cần giữ source record ID, canonical business key, target ID, migration batch ID, source/target checksum và disposition/quarantine reason. Chỉ cutover khi mọi record được reconcile và owner chấp thuận.

### 14.5. Nhánh E — Android 92,5%, iOS 75%, gap 17,5 pp

```text
Android:
  Product detail          35 × 100% = 35
  Add to draft            30 × 100% = 30
  Offline restore         20 × 100% = 20
  Background upload       15 ×  50% = 7.5
                                      ----
  Total = 92.5 / 100.

iOS:
  Product detail          35 × 100% = 35
  Add to draft            30 × 100% = 30
  Offline restore         20 ×  50% = 10
  Background upload       15 ×   0% = 0
                                      ----
  Total = 75 / 100.

Gap = 92.5 - 75 = 17.5 percentage points.
```

Gap lớn nhất ở offline draft restore: chênh 10 điểm; background upload chênh 7,5 điểm. Không thể tuyên bố parity 100%. Có thể phát hành iOS scope giới hạn nếu product owner phê duyệt, ghi rõ background attachment upload chưa hỗ trợ, mô tả fallback (upload khi app foreground/online) và cập nhật support matrix. Không cần chuyển toàn bộ feature về native: có thể giữ shared detail/draft logic, sửa restore adapter và chuyển background upload sang native/scheduler phù hợp trên từng platform. ADR phải chỉ rõ host/shared/native ownership và data outbox owner.

### 14.6. Nhánh F — Route switch an toàn nếu compatibility được chứng minh

Vì schema change additive, nullable và old reader không phụ thuộc cột mới, có thể route về native implementation cũ **sau khi** xác minh native binary đọc được database hiện tại, cùng repository facade/outbox/operation IDs, không có bridge dependency bắt buộc và kill switch hoạt động.

```text
Pending operations = 250 backend-committed + 150 not committed
                  = 400.

Correct recovery:
  250: reconcile/query with same operation IDs, mark SYNCED.
  150: submit with original operation IDs, then mark SYNCED
       only after server ACK.

Final pending after successful recovery = 0.
Final backend logical operations = original unique operations,
  with no duplicate records.
```

Không xóa 400 pending records. Nếu tạo ID mới cho 250 lost ACK, backend có thể tạo thêm 250 duplicate operations. Sau rollback kiểm pending age, duplicate/lost counts, reconciliation, crash/ANR, completion, schema version, native/shared variant selection và account ownership. Chỉ drop shared code/flag khi old app compatibility window kết thúc, không còn callers, pending data đã được reconcile và release owner chấp thuận. Route switch không đủ nếu shared đã destructive schema change, thay encryption/key format, đổi API semantics, ghi dữ liệu native không đọc được hoặc có side effects chưa reconcile; khi đó cần compatibility adapter/hotfix/data migration có kiểm chứng.

### 14.7. Mười hai nhận định đúng/sai

1. “Di trú từng feature nghĩa là chỉ chuyển UI screen.” — **Sai**.
2. “Native host có thể tiếp tục sở hữu top-level navigation khi feature UI dùng chung.” — **Đúng**.
3. “Một entity có thể có hai writer nếu cả hai cùng dùng một database.” — **Sai**.
4. “Dual-read read-only có thể dùng để so kết quả nếu không tạo side effects.” — **Đúng**.
5. “Dual-write luôn an toàn nếu cả hai write đều trả success.” — **Sai**.
6. “Flutter add-to-app có thể nhúng Flutter module vào native host.” — **Đúng**.
7. “Kotlin Multiplatform buộc phải chuyển cả UI sang Compose Multiplatform.” — **Sai**.
8. “Feature flag có thể thêm native implementation vào binary cũ.” — **Sai**.
9. “Rollback route switch luôn đủ dù schema đã destructive change.” — **Sai**.
10. “Shadow run hai implementation tạo receipt thật giúp tăng độ tin cậy.” — **Sai**.
11. “App version cũ có thể còn chạy sau khi cohort mới đạt 100%.” — **Đúng**.
12. “Feature migrated chỉ khi data ownership, tests, rollback và support ownership rõ.” — **Đúng**.

## 15. Ma trận 100 mục tiêu kiểm thử migration và coexistence

Các mã MGR-001 đến MGR-100 là **mục tiêu kiểm thử/kiểm toán**, không phải khẳng định test đã chạy. Mỗi case cần ghi app build, native/shared framework versions, platform/OS/device, feature flag cohort, expected/actual, evidence, owner và PASS/FAIL/UNKNOWN/N/A có lý do. UNKNOWN không tự động chuyển thành PASS.

### 15.1. Feature inventory, boundary và architecture

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-001 | Feature thiếu business owner | Không bắt đầu migration |
| MGR-002 | Feature có route/deep link/notification entry points | Inventory bao phủ tất cả entry points |
| MGR-003 | Feature có hidden background trigger | Dependency map ghi rõ trigger và owner |
| MGR-004 | Native/shared code cùng chứa business rule | Có canonical rule/test vector |
| MGR-005 | Feature P0 không có fallback | Hard blocker/NO-GO |
| MGR-006 | Feature có hardware/permission dependency | Native boundary được mô tả |
| MGR-007 | Hai implementation cùng tuyên bố write ownership | Không cutover đến khi chỉ định một writer |
| MGR-008 | Feature phụ thuộc global auth/navigation | Host contract/owner được xác định |
| MGR-009 | Scorecard cao nhưng data ownership chưa rõ | Blocker không được bỏ qua |
| MGR-010 | ADR thiếu revisit trigger/rollback | Decision review chưa hoàn tất |

### 15.2. Host navigation, lifecycle và session

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-011 | Native host mở shared route | Route arguments được validate |
| MGR-012 | Shared feature mở native route | Host authorization và result contract đúng |
| MGR-013 | Android system back trong shared surface | Trả đúng navigation owner |
| MGR-014 | iOS interactive pop/close | Không tạo duplicate exit callback |
| MGR-015 | Deep link cold start vào shared feature | Runtime init và route restore đúng |
| MGR-016 | Notification mở feature khi signed out | Auth gate trước data access |
| MGR-017 | Activity/ViewController recreate | Feature state/resource được phục hồi hoặc cleanup |
| MGR-018 | App background/foreground trong feature | Lifecycle handoff đúng |
| MGR-019 | Account switch khi shared runtime còn sống | Feature scope cũ đóng, data cô lập |
| MGR-020 | Feature exit callback đến hai lần | Host xử lý exactly-once business completion |

### 15.3. Flutter add-to-app

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-021 | Native host khởi tạo Flutter module | Engine/runtime init thành công |
| MGR-022 | Engine cached/reused sau account logout | State/session cũ không leak |
| MGR-023 | Engine tạo mới cho feature | Startup/memory nằm trong budget |
| MGR-024 | Attach/detach Flutter view lặp nhiều lần | Không leak engine/view/listener |
| MGR-025 | Native → Flutter → native route | Back/result trả đúng một lần |
| MGR-026 | Platform channel gọi native host | Typed contract và error mapping đúng |
| MGR-027 | Pigeon schema thay đổi | Generated bindings/host implementation đồng bộ |
| MGR-028 | Flutter platform view trong scrolling list | Frame/memory và disposal đạt |
| MGR-029 | Flutter plugin chỉ đăng ký ở debug | Release smoke test phát hiện |
| MGR-030 | Flutter module binary/assets lệch host version | Compatibility check/fallback |

### 15.4. React Native brownfield

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-031 | Host native khởi tạo React runtime | Init theo đúng lifecycle/memory policy |
| MGR-032 | React surface mount/unmount lặp | Native resources/listeners được cleanup |
| MGR-033 | JS bundle không load | Feature fail gracefully, host vẫn hoạt động |
| MGR-034 | Host mở React feature bằng route args | Schema validation và authorization |
| MGR-035 | React feature yêu cầu native navigation | Host xử lý request/result một lần |
| MGR-036 | TurboModule spec/native implementation lệch | Codegen/build/contract test fail sớm |
| MGR-037 | Legacy module trong New Architecture | Interop/migration decision có evidence |
| MGR-038 | JS reload khi operation pending | Durable operation state được reconcile |
| MGR-039 | React runtime tồn tại sau logout | Session/cache cũ được clear |
| MGR-040 | React bundle OTA khác native binary | Version gate ngăn API mismatch |

### 15.5. Kotlin Multiplatform integration

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-041 | Android host inject KMP use case | DI scope và thread behavior đúng |
| MGR-042 | SwiftUI gọi shared framework | API export/nullability đúng |
| MGR-043 | Coroutine/Flow stream kết thúc | Swift subscription/cancellation cleanup |
| MGR-044 | Shared exception qua Swift boundary | Error mapping typed, không crash |
| MGR-045 | KMP framework thiếu device/simulator slice | Build packaging gate fail |
| MGR-046 | Shared module version lệch app host | Version compatibility check |
| MGR-047 | Shared UI không phải mục tiêu migration | Native UI vẫn build/test |
| MGR-048 | Platform-specific API gọi từ common code | Source-set/expect-actual boundary hợp lệ |
| MGR-049 | Xcode/Gradle toolchain upgrade | CI build/test matrix cập nhật |
| MGR-050 | KMP shared domain thay native rule | Common contract tests pass trên cả hai host |

### 15.6. Data ownership, database và offline operations

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-051 | Native/shared cùng ghi một entity | Một writer owner được enforce |
| MGR-052 | Dual-read shadow compare | Shadow path read-only, không side effect |
| MGR-053 | Dual-write được đề xuất | Transaction/idempotency/reconciliation approval |
| MGR-054 | Schema additive migration | Old/new readers tương thích |
| MGR-055 | Schema destructive migration | Rollback/hotfix plan được kiểm chứng |
| MGR-056 | Record copy count khác nguồn | Cutover bị chặn |
| MGR-057 | Checksum mismatch | Record được quarantine/repair, không cutover |
| MGR-058 | Duplicate local rows | Dedupe theo deterministic business key và audit mapping |
| MGR-059 | Orphan/malformed records | Quarantine, không tự xóa |
| MGR-060 | ACK mất sau backend commit | Retry cùng operation ID, không duplicate |

### 15.7. Feature flag, rollout và rollback

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-061 | Flag bật nhưng shared module không có trong binary | Native fallback/feature disabled an toàn |
| MGR-062 | User đang ở feature khi flag đổi | Không switch implementation giữa flow |
| MGR-063 | User/account cohort assignment | Stable, deterministic và privacy-safe |
| MGR-064 | App offline không lấy remote config | Local default an toàn |
| MGR-065 | Canary crash/ANR vượt threshold | Stop ramp/rollback |
| MGR-066 | Duplicate business records phát hiện | Immediate hard blocker/rollback |
| MGR-067 | Rollback route về native | Pending state/schema vẫn đọc được |
| MGR-068 | Kill switch disable shared feature | Outbox/draft không bị xóa |
| MGR-069 | Flag 100% nhưng app versions cũ còn chạy | Compatibility window tiếp tục |
| MGR-070 | Remove flag/native code | No remaining callers/data dependency |

### 15.8. Analytics, observability và privacy

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-071 | Native/shared cùng ghi feature-open event | Dedupe/one owner, không double count |
| MGR-072 | Shadow implementation chạy | Không gửi production analytics |
| MGR-073 | Event names/properties đổi do migration | Contract compatibility giữ nguyên |
| MGR-074 | Correlation ID nối host→bridge→backend | Trace đủ, không chứa secret |
| MGR-075 | Crash report từ shared runtime | Symbol/source map và version được resolve |
| MGR-076 | Logs có access token/location/health data | Redaction/privacy gate fail |
| MGR-077 | Metrics aggregate che lỗi platform | Segment Android/iOS/OS/device/variant |
| MGR-078 | Feature fallback được sử dụng | Reason code/analytics chính xác |
| MGR-079 | Account switch | Analytics identity và event attribution đúng |
| MGR-080 | User consent/permission thay đổi | Data collection/access theo policy |

### 15.9. UX, accessibility, performance và compatibility

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-081 | Screen reader đọc shared/native screen | Roles/labels/traversal đúng |
| MGR-082 | Dynamic type/font scaling | Layout không mất chức năng |
| MGR-083 | RTL/date/number/timezone | Localization semantics đúng |
| MGR-084 | Keyboard/focus/back gesture | Native platform convention đúng |
| MGR-085 | Shared runtime cold start | Startup budget đạt |
| MGR-086 | Native + shared runtime cùng tồn tại | Peak memory trong budget |
| MGR-087 | Open/close feature lặp | Không memory/resource leak |
| MGR-088 | Shared list/platform view scrolling | Frame time/jank đạt budget |
| MGR-089 | Background sync migration | Battery/network/task behavior đúng |
| MGR-090 | Old app version với new backend | API/schema backward compatibility |

### 15.10. Release, support và migration closure

| ID | Tình huống | Oracle mong đợi |
|---|---|---|
| MGR-091 | Debug pass nhưng signed release fail | Release artifact test bắt lỗi |
| MGR-092 | Android manifest/permissions merge đổi | Manifest audit pass |
| MGR-093 | iOS entitlement/provisioning đổi | Signed device build pass |
| MGR-094 | Shared runtime/plugin license/dependency đổi | Legal/security/dependency review |
| MGR-095 | Store privacy/background disclosure thay đổi | Metadata/review evidence cập nhật |
| MGR-096 | Support team không biết implementation variant | Diagnostics/runbook có đủ context |
| MGR-097 | Crash/performance regression sau rollout | Alert owner và rollback path |
| MGR-098 | Native implementation còn caller ẩn | Caller inventory trước khi xóa |
| MGR-099 | Pending data còn trong old app versions | Compatibility window được giữ |
| MGR-100 | Migration closure | ADR, tests, data owner, support owner, metrics và rollback evidence đầy đủ |

## 16. Anti-patterns khi di trú feature giữa native và shared

| Anti-pattern | Hậu quả | Cách xử lý |
|---|---|---|
| Rewrite toàn app cùng lúc | Blast radius lớn, rollback khó | Incremental feature slices |
| Chọn feature theo số file | Bỏ qua dependency/lifecycle | Inventory và dependency map |
| Chuyển UI nhưng giữ business rules duplicate | Behavior drift | Canonical domain contract |
| Tạo shared runtime chỉ để gọi một native method nhỏ | Startup/maintenance overhead | Native adapter mỏng nếu đủ |
| Chia sẻ code bằng mọi giá | Semantics/platform UX bị ép giống | Share domain, giữ native edges |
| Host và shared cùng làm root navigation | Back/deep-link loops | Single top-level router owner |
| Truyền access token trong route args | Secret exposure/log leakage | Host session provider/secure boundary |
| Shared feature tự tạo auth singleton | Token refresh/session split | Host-owned session |
| Native/shared mỗi bên có database cache riêng | Stale data, divergence | Single repository/store owner |
| Hai implementation cùng ghi entity | Lost update/duplicate | One writer per entity |
| Dual-write “để an toàn” | Partial commit/retry inconsistency | One writer + outbox/idempotency |
| Shadow run side effects thật | Double charge/receipt/notification | Read-only/sandbox shadow |
| Chuyển outbox sang queue mới với IDs mới | Duplicate server records | Stable operation IDs |
| Xóa pending data khi rollback | Mất operation | Preserve/reconcile outbox |
| Destructive schema migration trước rollout | Old app không đọc được | Additive compatibility window |
| Route switch mà không kiểm schema | Rollback crash/data loss | Compatibility gate |
| Shared engine reuse không clear account state | Cross-account leakage | Engine/session scope reset |
| Tạo engine/runtime mỗi lần render | Startup/memory regression | Explicit engine ownership |
| JS/native/shared versions không pin | Bridge mismatch | Version matrix/provenance |
| Feature flag bật module chưa có trong binary | Runtime crash | Binary capability negotiation |
| Flag đổi khi user đang thao tác | Flow bị split | Pin implementation per session |
| Remote config offline không có default | Feature state bất định | Safe local default |
| Ramp-up theo crash rate duy nhất | Silent data corruption | Data correctness gates |
| Chỉ so screenshot | Business behavior khác | Contract/outcome tests |
| Chỉ test common code | Host/bridge/lifecycle không được test | Native integration/E2E |
| Chỉ test simulator | Device/lifecycle regressions bị bỏ qua | Physical-device matrix |
| Không test app version skew | Old apps fail sau backend deploy | Compatibility matrix |
| Shared UI tự ghi analytics song song host | Double-count | One event owner |
| Shadow variant gửi production events | Metrics sai | Suppress shadow telemetry |
| Chỉ đo aggregate metrics | Một platform cohort bị che | Segment by OS/device/variant |
| Xóa native code ngay khi flag 100% | Old app versions mất behavior | Support window/caller inventory |
| KMP migration kéo theo UI rewrite không cần thiết | Scope/QA tăng | Share domain first |
| Chuyển shared → native vì “native nhanh hơn” | Tốn công mà không giải bottleneck | Profile/benchmark trước |
| Giữ hai rule implementations lâu dài | Drift và bug parity | Canonical spec/test vectors |
| Không có accountable owner | Incident không ai xử lý | Ownership matrix |
| Không có rollback route | Migration không thể dừng an toàn | Plan and rehearse rollback |
| Copy local records không audit mapping | Không trace/restore được | Source/target IDs/checksum |
| Quarantine records bị xóa tự động | Data loss | Explicit disposition/retention |
| DI scope không đóng khi feature exit | Listener/session leak | Scope lifecycle/cleanup |
| Native resource serialized vào shared model | Invalid handles/lifecycle bug | Recreate via adapter |
| Host lifecycle không chuyển vào shared | Work tiếp tục sai thời điểm | Explicit lifecycle handoff |
| Shared feature tự đăng ký push/background scheduler | Duplicate jobs/notifications | One scheduler owner |
| Feature migrated nhưng support docs chưa đổi | Hỗ trợ sai implementation | Update runbook/compatibility matrix |
| Không có ADR/revisit trigger | Quyết định tồn tại vô thời hạn | ADR with owner and expiry |

### 16.1. Ba invariant không được phá vỡ

1. **Data integrity:** một business operation có stable identity; retry/recovery không tạo duplicate hoặc mất dữ liệu.
2. **Security/privacy:** auth, authorization, permission, entitlement và data minimization không yếu đi khi đổi implementation.
3. **Ownership:** một owner cho mỗi write path, global service và lifecycle resource tại một thời điểm.

Migration không đạt nếu vi phạm bất kỳ invariant nào, dù UI chạy hoặc tỷ lệ code sharing tăng.

## 17. Chín runbook xử lý migration failures

### 17.1. Runbook A — Shared feature không mở từ native host

**Triệu chứng:** tap route không mở feature, host crash hoặc shared runtime initialization fail.

1. Thu app/build/framework version, platform/OS, route, feature flag và correlation ID.
2. Kiểm module/bundle có trong signed binary không.
3. Kiểm engine/runtime/React host/KMP framework đã được initialize/link chưa.
4. Kiểm plugin registration, Codegen, ABI/XCFramework slices.
5. Kiểm route args/schema và host factory có chọn implementation hợp lệ.
6. Reproduce cold/warm start và signed release build.
7. Fallback về native feature hoặc disable route an toàn.
8. Ghi lại startup/memory/bridge evidence trước khi bật rollout.

Không khắc phục bằng cách mở route khác bỏ qua authorization hoặc tạo runtime mới liên tục.

### 17.2. Runbook B — Navigation/back stack bị lặp hoặc mất result

**Triệu chứng:** native → shared → native tạo loop, back đóng cả app hoặc result callback chạy hai lần.

- Xác định top-level router owner.
- Trace route/correlation/request IDs và navigation stack.
- Kiểm shared nested router có cố xử lý root route không.
- Kiểm Android system back/iOS interactive pop/modal dismissal.
- Đảm bảo exit/result callback exactly once sau recreate/rotation.
- Kiểm deep link và notification cold-start.
- Thêm regression test route round-trip và cancel/completion.

### 17.3. Runbook C — Session/account state bị tách hoặc rò rỉ

**Triệu chứng:** shared feature dùng token cũ, account A thấy cache của B hoặc logout không đóng native/shared session.

1. Trace host SessionProvider và shared DI scope.
2. Kiểm runtime/engine có được reuse sau account switch không.
3. Kiểm token có bị copy vào route arguments/cache/log không.
4. Clear subscriptions/cache/sensitive state theo account scope.
5. Xác minh repository kiểm account ownership ở mỗi operation.
6. Reproduce logout/login nhanh khi feature đang background.
7. Nếu cross-account access xảy ra, disable feature và xử lý như security incident.

### 17.4. Runbook D — Database cutover mismatch

**Triệu chứng:** số record không khớp, checksum fail, orphan/duplicate sau chuyển store.

- Dừng cutover và giữ nguồn cũ là authoritative writer.
- Chụp migration batch ID, source/target IDs và schema versions.
- So counts, business keys, checksums, foreign keys và timestamps.
- Phân loại duplicate/orphan/malformed/mismatch.
- Quarantine thay vì xóa dữ liệu không hợp lệ.
- Repair/re-copy theo deterministic mapping và chạy verify lại.
- Chỉ đổi writer owner sau khi tất cả hard gates PASS.

Không chạy migration lần hai trên cùng dữ liệu mà không có idempotent batch marker.

### 17.5. Runbook E — Offline queue duplicate/lost operations

**Triệu chứng:** sau rollback hoặc switch native/shared, receipt/upload bị duplicate hoặc pending biến mất.

1. Đối chiếu local outbox với server commit/ACK state.
2. Giữ nguyên account scope và stable operation IDs.
3. Reconcile operations đã commit nhưng ACK mất.
4. Retry operation chưa commit với cùng ID.
5. Kiểm hai implementation/scheduler có cùng ghi queue không.
6. Kiểm analytics duplicate tách biệt với backend duplicate thật.
7. Thêm test process death, offline, account switch và feature flag change.

Không xóa outbox hoặc tạo ID mới để “làm sạch” duplicate.

### 17.6. Runbook F — Canary regression

**Triệu chứng:** shared cohort có completion giảm, latency tăng, crash/ANR hoặc support ticket tăng.

- Hold rollout ngay, không tăng cohort.
- Segment theo platform/OS/device/framework version.
- So baseline native và shared trên cùng điều kiện.
- Kiểm data correctness trước crash/performance vì silent corruption là hard blocker.
- Kiểm route, lifecycle, bridge initialization, memory và analytics.
- Disable shared path/rollback route theo plan nếu threshold vượt.
- Preserve pending data và reconcile in-flight operations.
- Chỉ resume sau khi regression test/owner sign-off.

### 17.7. Runbook G — Build/signing/dependency mismatch

**Triệu chứng:** debug build pass nhưng release artifact không mở feature hoặc linker/signing fail.

1. Ghi exact source revision, dependency lockfiles, Gradle/Xcode/Swift/framework versions.
2. Kiểm Android manifest merge, R8/ProGuard, ABI và AAR.
3. Kiểm iOS framework embedding, XCFramework slices, provisioning/entitlements.
4. Kiểm Flutter assets/plugin registration hoặc RN JS bundle/Codegen.
5. Kiểm KMP framework export, Swift API surface và dSYM.
6. Build/install signed artifact trên physical device.
7. Pin toolchain/dependencies và lưu artifact provenance.

### 17.8. Runbook H — Accessibility/UX regression sau UI migration

**Triệu chứng:** screen reader/focus/back behavior khác, localization/layout bị vỡ.

- Test screen reader traversal/labels/roles/hints.
- Kiểm dynamic type, contrast, touch target và keyboard/focus.
- Kiểm RTL, date/number/timezone/pluralization.
- Test Android back/iOS gestures/modal and safe areas.
- Reproduce trên thiết bị và font/display settings khác nhau.
- Giữ business outcome nhưng điều chỉnh platform-specific UX khi cần.
- Không đánh đổi accessibility để đạt pixel parity.

### 17.9. Runbook I — Rollback không tương thích schema hoặc feature state

**Triệu chứng:** remote flag về native nhưng old implementation không đọc được data mới hoặc feature không thể resume.

1. Kiểm schema version, migration state và data format mới.
2. Xác định old reader có đọc nullable/additive fields không.
3. Kiểm encryption/key ownership và persisted enum/status values.
4. Giữ write freeze/route disable nếu cần để tránh thêm divergence.
5. Tạo compatibility adapter/hotfix hoặc migration phục hồi đã kiểm thử.
6. Reconcile outbox/pending operations bằng stable IDs.
7. Không downgrade destructive schema bằng thao tác thủ công.
8. Ghi incident/ADR và cập nhật rollback gate.

### 17.10. Mẫu migration incident

```text
Incident: MIG-INC-EXAMPLE-010
Feature: Product lookup
Direction: Native -> shared
Platform/build: exact Android/iOS app and framework versions
Variant/cohort: record selected implementation
Symptom: completion rate fell after route cutover.

Evidence:
  route + correlation IDs
  host/shared/native versions
  lifecycle transitions
  API/data contract results
  cache/schema version
  crash/performance/data correctness metrics

Containment:
  stop rollout; preserve cache/outbox;
  route to native only if schema/contract compatible.

Resolution:
  fix boundary/contract, add regression tests,
  canary again and update ADR/runbook.

Status: INVESTIGATING until evidence gates pass.
```

Đây là mẫu giả định. Không đưa access tokens, raw personal data hoặc payload nhạy cảm vào incident ticket.

## 18. Checklist 80 điểm trước và sau migration

Checklist dùng cho **một feature slice, một build candidate và phạm vi platform/cohort cụ thể**. Mỗi mục ghi PASS/FAIL/UNKNOWN/N/A có lý do, evidence, owner và version. Không dùng tổng số PASS để che hard blocker về data integrity, privacy, authorization hoặc rollback.

### 18.1. Discovery và feature scope

1. [ ] Business outcome và user journey được mô tả.
2. [ ] Feature ID, product owner và engineering owner được chỉ định.
3. [ ] Platform/OS/device support matrix được ghi.
4. [ ] P0/P1/P2 criticality và blast radius được xác định.
5. [ ] Native/shared implementations hiện tại được inventory.
6. [ ] Route, deep link, notification và background entry points được liệt kê.
7. [ ] Dependency map bao gồm auth, data, native APIs và analytics.
8. [ ] Baseline metrics/tests được lưu trước migration.

### 18.2. Architecture boundary và ownership

9. [ ] Migration direction native→shared/shared→native được xác định.
10. [ ] Feature slice boundary và non-goals rõ ràng.
11. [ ] Host app composition root được xác định.
12. [ ] Top-level navigation owner được xác định.
13. [ ] Session/account owner là duy nhất.
14. [ ] Repository/data owner cho mỗi entity/write path là duy nhất.
15. [ ] Native resource lifecycle owner được xác định.
16. [ ] Account/feature/screen DI scopes có cleanup policy.

### 18.3. Contract, navigation và lifecycle

17. [ ] Feature launch arguments được typed/versioned/validated.
18. [ ] Feature result/cancel/error contract rõ.
19. [ ] Native→shared route được test.
20. [ ] Shared→native navigation request được test.
21. [ ] Back/system gesture/modal behavior được xác định.
22. [ ] Deep link/notification authorization được giữ.
23. [ ] Lifecycle foreground/background/recreate được handoff.
24. [ ] Feature exit cleanup subscriptions/native handles/scopes.

### 18.4. Data, schema và offline state

25. [ ] Ephemeral UI, draft, domain, cache, outbox và session state được phân loại.
26. [ ] Canonical source of truth được chỉ định.
27. [ ] Không có hai writer cùng commit một entity.
28. [ ] Dual-read shadow không có side effects.
29. [ ] Dual-write có phê duyệt/transaction/idempotency nếu thật sự cần.
30. [ ] Schema version/migration path được ghi.
31. [ ] Old/new app versions tương thích trong migration window.
32. [ ] Record counts/checksums/foreign keys được verify.

### 18.5. Offline, identity và rollback

33. [ ] Stable operation IDs được giữ qua implementation switch.
34. [ ] Lost ACK được reconcile trước retry.
35. [ ] Pending outbox/drafts không bị xóa khi rollback.
36. [ ] Account ownership được kiểm ở repository/server boundary.
37. [ ] Schema mới vẫn đọc được bởi implementation fallback.
38. [ ] Feature flag không đổi implementation giữa một flow đang chạy.
39. [ ] Kill switch/local default có hành vi an toàn khi offline.
40. [ ] Rollback đã có rehearsal/evidence và owner.

### 18.6. Framework integration

41. [ ] Flutter module/engine ownership và route lifecycle rõ (nếu dùng Flutter).
42. [ ] Flutter plugin/Pigeon/channel/assets đúng host version.
43. [ ] React Native host/runtime/surface lifecycle rõ (nếu dùng RN).
44. [ ] React Native JS bundle/Codegen/native modules đồng bộ.
45. [ ] KMP common/platform source sets và Swift interop đúng (nếu dùng KMP).
46. [ ] Framework/native dependency versions được pin.
47. [ ] ABI/XCFramework slices/Gradle/Xcode integration được kiểm.
48. [ ] Signed release artifact đã được cài và mở feature thật.

### 18.7. Test strategy và quality

49. [ ] Shared/native contract tests dùng chung fixtures.
50. [ ] Host navigation/lifecycle integration tests pass.
51. [ ] Persistence/schema/outbox tests pass.
52. [ ] Offline/process death/recovery tests pass.
53. [ ] Account switch/logout isolation tests pass.
54. [ ] Permission/accessibility/localization tests pass.
55. [ ] Physical-device tests được chạy cho hardware-sensitive paths.
56. [ ] Old app/new backend và new app/old config compatibility được test.

### 18.8. Rollout và observability

57. [ ] Cohort assignment deterministic và privacy-safe.
58. [ ] Feature flag khác runtime capability/authorization.
59. [ ] Crash/ANR/completion/latency metrics được segment.
60. [ ] Data duplicate/lost/reconciliation metrics được theo dõi.
61. [ ] Analytics events có một owner và dedupe/correlation.
62. [ ] Shadow path không gửi production events/side effects.
63. [ ] Canary sample size/observation window được xác định.
64. [ ] Stop thresholds/rollback triggers được phê duyệt.

### 18.9. UX, security và privacy

65. [ ] Screen reader/focus/keyboard/dynamic type đạt.
66. [ ] RTL/date/number/timezone/platform conventions đạt.
67. [ ] Access tokens/secrets không truyền qua route/log.
68. [ ] Permission/entitlement/background declarations tối thiểu và đúng.
69. [ ] Privacy manifests/vendor SDK data collection được review.
70. [ ] Native/shared error logs được redact.
71. [ ] Fallback giữ business invariants và authorization.
72. [ ] Support documentation nêu rõ platform/device limitations.

### 18.10. Closure và ownership dài hạn

73. [ ] ADR ghi decision, evidence, trade-offs và revisit trigger.
74. [ ] Accountable owner cho host/shared/domain/native bridge được chỉ định.
75. [ ] Support/on-call runbook và diagnostics được cập nhật.
76. [ ] Migration metrics đạt baseline/SLO.
77. [ ] Không còn active callers vào implementation cũ ngoài compatibility needs.
78. [ ] Pending data của old app versions vẫn được hỗ trợ.
79. [ ] Native/shared code và flag chỉ được retire sau compatibility window.
80. [ ] Release sign-off lưu build, framework versions, test evidence và unresolved UNKNOWN.

### 18.11. Hard blockers không được bù bằng score

- Hai implementation cùng ghi một entity/outbox hoặc tạo duplicate side effects.
- Account/session/data có thể leak qua native/shared runtime.
- Schema mới không thể đọc/rollback và chưa có recovery plan.
- Permission/authorization/privacy bị bypass khi chuyển implementation.
- P0 feature không có fallback/rollback trên platform đã công bố support.
- Signed release artifact thiếu framework/native module hoặc không thể mở feature.

Nếu có hard blocker, release phải **FAIL/NO-GO** cho phạm vi bị ảnh hưởng, dù checklist còn lại có nhiều PASS.

## 19. Tài liệu kỹ thuật chính thức

Các nguồn dưới đây là tài liệu chính thức để kiểm tra cách tích hợp theo version hiện hành. Build tools, framework host APIs, plugin behavior, store policy và lifecycle constraints có thể thay đổi; luôn pin version và đọc migration/release notes của project đang dùng.

| Chủ đề | Nguồn |
|---|---|
| Flutter add-to-app | [Flutter — Add to an existing app](https://docs.flutter.dev/add-to-app) |
| Flutter Android add-to-app | [Flutter — Android project setup](https://docs.flutter.dev/add-to-app/android/project-setup) |
| Flutter iOS add-to-app | [Flutter — iOS project setup](https://docs.flutter.dev/add-to-app/ios/project-setup) |
| Flutter platform channels | [Flutter — Platform channels](https://docs.flutter.dev/platform-integration/platform-channels) |
| Flutter native interop | [Flutter — Native interop](https://docs.flutter.dev/interop) |
| Flutter Pigeon | [Flutter — Pigeon](https://docs.flutter.dev/interop/pigeon) |
| React Native existing apps | [React Native — Integration with Existing Apps](https://reactnative.dev/docs/integration-with-existing-apps) |
| React Native native platform | [React Native — Native Platform](https://reactnative.dev/docs/native-platform) |
| React Native Turbo Native Modules | [React Native — Turbo Native Modules introduction](https://reactnative.dev/docs/turbo-native-modules-introduction) |
| React Native platform-specific code | [React Native — Platform-specific code](https://reactnative.dev/docs/platform-specific-code) |
| Kotlin Multiplatform iOS integration | [Kotlin — iOS integration overview](https://kotlinlang.org/docs/multiplatform-ios-integration-overview.html) |
| Kotlin Multiplatform platform APIs | [Kotlin — Connect to platform APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html) |
| Kotlin expect/actual | [Kotlin — Expected and actual declarations](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html) |
| Android app architecture | [Android — Guide to app architecture](https://developer.android.com/topic/architecture) |
| Android modularization | [Android — Modularization](https://developer.android.com/topic/modularization) |
| Android app startup/performance | [Android — App startup time](https://developer.android.com/topic/performance/vitals/launch-time) |
| Apple app lifecycle | [Apple — Managing your app's life cycle](https://developer.apple.com/documentation/uikit/app_and_environment/managing_your_app_s_life_cycle) |
| Apple background tasks | [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks) |
| Apple accessibility | [Apple — Accessibility](https://developer.apple.com/accessibility/) |

### 19.1. Những điểm phải kiểm tra lại khi nâng framework

1. Flutter engine/embedding/add-to-app APIs và supported embedding versions.
2. Flutter plugin registration, Pigeon generated code, platform-channel thread rules.
3. React Native host integration APIs, New Architecture, Codegen và native module lifecycle.
4. Kotlin Multiplatform Gradle plugin, iOS framework export, Swift interoperability và memory model.
5. Android Gradle Plugin, manifest merge, min/target SDK và background execution policy.
6. Xcode/Swift/deployment target, provisioning, entitlements và framework slices.
7. Server/API compatibility với app versions cũ còn được hỗ trợ.
8. Database schema, encryption/key ownership và rollback compatibility.
9. Analytics/privacy disclosures/vendor SDK data collection.
10. Store review requirements và user-facing feature limitations.

## 20. Kết luận

**Di trú từng feature giữa native và giải pháp dùng chung** là một quá trình thay implementation có kiểm soát, không phải đổi framework toàn bộ ứng dụng. Đội cần bắt đầu bằng feature inventory, dependency map, data/lifecycle ownership và baseline behavior; sau đó tách contract, tích hợp shared runtime hoặc native adapter, kiểm thử coexistence, rollout theo cohort và chỉ retire implementation cũ khi evidence đủ.

Flutter add-to-app, React Native brownfield và Kotlin Multiplatform cung cấp các cách tích hợp khác nhau. Flutter/RN có thể đưa shared UI/feature surface vào native host; KMP có thể chia sẻ domain/data trong khi giữ native UI. Chiều ngược lại, một feature shared có thể được đưa về native screen/service khi hardware, lifecycle, performance, security hoặc UX yêu cầu. **Không cần di trú cả feature stack cùng lúc**: shared domain có thể tồn tại với native UI, shared UI có thể gọi native adapter, và host native có thể tiếp tục sở hữu navigation/session.

Rủi ro lớn nhất thường không nằm ở syntax interop mà ở **ownership và state**: hai writer, hai outboxes, hai auth sessions, double analytics, schema không tương thích hoặc rollback không đọc được dữ liệu mới. Vì vậy, hãy giữ một source of truth, stable operation IDs, typed/versioned contracts, lifecycle cleanup, compatibility window và route-switch rollback có kiểm chứng. Shadow comparison chỉ được read-only hoặc sandbox; không chạy hai side effects thật.

**Điểm cần nhớ:** **Một feature chỉ được xem là di trú thành công khi behavior nghiệp vụ được giữ, data ownership không bị nhân đôi, host/shared/native boundaries rõ, metrics đạt baseline, fallback/rollback đã được kiểm chứng và có owner hỗ trợ lâu dài.** Tỷ lệ code dùng chung là một kết quả phụ; tính đúng đắn, khả năng vận hành và trải nghiệm người dùng mới là tiêu chí quyết định.
