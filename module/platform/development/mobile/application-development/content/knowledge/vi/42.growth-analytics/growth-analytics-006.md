# Kiểm chứng sự kiện bằng log thử nghiệm và dữ liệu máy chủ để phát hiện thiếu, trùng hoặc sai nguồn chuyển đổi

> **Chương:** Đo tăng trưởng di động  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử, phát hành ứng dụng Android/iOS bằng SDK gốc hoặc giải pháp đa nền tảng phù hợp; tính đúng trong vòng đời ứng dụng, quyền truy cập, offline storage và background work.  
> **Mục tiêu:** Thiết kế và tự kiểm chứng luồng `UI action → mobile telemetry → collector → warehouse → conversion reporting` bằng log thử nghiệm và dữ liệu máy chủ có quyền, phát hiện **sự kiện thiếu**, **gửi/đếm trùng**, **sai thời điểm**, **sai account/tenant** và **sai nguồn chuyển đổi**; phân biệt hành vi quan sát được với kết quả nghiệp vụ đã được server xác nhận.  
> **Phạm vi:** Android Kotlin/Jetpack Compose/View, iOS SwiftUI/UIKit, ứng dụng đa nền tảng khi có bridge native, sự kiện tăng trưởng/attribution, signup/activation/report upload/purchase khi có, offline retry, consent, pipelines và QA. Đoạn code, SQL, môi trường và dữ liệu trong bài là **minh họa chưa chạy**; phải kiểm schema/SDK/version và privacy policy trước triển khai. Không có tài khoản backend, kho dữ liệu hoặc analytics thực nào được truy cập trong bước soạn bài.

**Tình huống khởi động.** Ứng dụng giả **FieldNotes** cho nhân viên hiện trường lưu nháp, đính ảnh và đồng bộ báo cáo lên workspace. Một đợt tăng trưởng cho thấy dashboard có **120 sự kiện `report_submitted`**, nhưng ledger server chỉ có **100 báo cáo đã commit**. Marketing quy tất cả 120 chuyển đổi cho chiến dịch `spring_email`, trong khi có người chỉ mở một deep link sau khi đã được mời từ `partner_referral`, có retry khi offline, có nhiều lần render màn hình và một tài khoản chuyển từ workspace A sang B. Nếu nhóm dựa vào 120 để tính activation hoặc chi ngân sách, kết luận có thể sai dù app không crash.

Điểm mấu chốt: **event trong SDK là một lời ghi nhận rằng có hành động/quan sát xảy ra**, còn **chuyển đổi nghiệp vụ** phải có định nghĩa, danh tính, quy tắc dedup, cửa sổ và bằng chứng. Log thử nghiệm chứng minh *instrumentation có phát đúng khi thao tác*; dữ liệu máy chủ chứng minh *kết quả mà hệ thống có thẩm quyền đã chấp nhận*; phép đối soát chứng minh *pipeline không đánh rơi/nhân đôi/gán sai*. Không có một dashboard “màu xanh” nào tự thay được ba phần đó.

## 1. Tại sao kiểm chứng event quan trọng hơn chỉ đếm event?

### 1.1. Năm lớp cần phân biệt

~~~mermaid
flowchart LR
    UI["Android/iOS UI action"] --> SDK["Event creation + local queue"]
    SDK --> INGEST["Collection/ingestion"]
    INGEST --> WH["Clean events + attribution"]
    WH --> DASH["Funnel / conversion dashboard"]
    UI --> API["Backend business command"]
    API --> LEDGER["Transactional source of truth"]
    LEDGER --> RECON["Reconciliation"]
    WH --> RECON
    RECON --> DASH
~~~

1. **UI action:** người dùng bấm Lưu, Đăng ký, Đặt mua, nhưng action có thể bị hủy hoặc validation fail.
2. **SDK event:** code tạo event; có thể bị gọi hai lần do lifecycle, listener hoặc retry.
3. **Collection:** sự kiện được queue/gửi/batch, có thể đến muộn, lọc bởi consent hoặc bị drop.
4. **Warehouse:** chuẩn hóa, dedup, join identity/attribution theo rule được phê duyệt.
5. **Business ledger:** server chấp nhận tài khoản, giao dịch hoặc báo cáo; là nguồn đáng tin cho conversion có effect.

Không gộp `button_tapped` với `report_confirmed`. Hai counters có thể khác nhau hợp lệ: bấm nút rồi hủy, mất mạng, validation fail, duplicate tap hoặc backend reject.

### 1.2. Định nghĩa “thiếu”, “trùng”, “sai nguồn”

| Loại sai | Điều quan sát | Kiểm bằng |
| --- | --- | --- |
| **Thiếu ở client** | User hoàn thành thao tác nhưng app không tạo event mong đợi | Test log gắn `event_id`, UI action ID, state |
| **Thiếu trên pipeline** | Local log có event nhưng collector/warehouse không có | Trace `event_id` qua send/ack/ingest, window/consent |
| **Trùng delivery** | Cùng event gửi nhiều lần vì timeout/retry | `event_id`, transport attempt, ingest dedup |
| **Trùng business conversion** | Nhiều conversion rows cho cùng kết quả đã commit | Server `conversion_id`, `operation_id`, unique constraints |
| **Sai nguồn** | Revenue/signup gán cho campaign/deep link không hợp lệ | Attribution rule/version, valid touchpoint, server authority |
| **Sai người/tenant** | Event của A ghi dưới account B sau chuyển phiên | Owner-bound queue/session generation, join history |
| **Sai thời gian** | Event phát offline hôm trước được coi xảy ra hôm nay | `occurred_at` vs `received_at`, clock confidence |

**Duplicate delivery** không nhất thiết là bug nếu transport bảo đảm at-least-once; **duplicate count** mới là bug khi báo cáo đếm cả hai như hai thao tác độc lập. Một event thiếu trong analytics cũng không tự chứng minh mất kết quả nghiệp vụ; kiểm server ledger.

### 1.3. Ba loại chỉ số tăng trưởng không được đổi tên

| Nhóm | Ví dụ | Source ưu tiên |
| --- | --- | --- |
| **Intent/engagement** | `signup_tapped`, `report_opened`, `paywall_viewed` | Client event được dedup, consent phù hợp |
| **Activation/outcome** | `account_created`, `first_report_confirmed` | Server identity/report receipt |
| **Financial/entitlement** | Paid invoice, store-verified purchase, refund, subscription active | Store/server verified transactions + ledger |

Một CTA tap chỉ cho biết **ý định**, không nên ghi “khách trả tiền mới”. Một `purchase_started` khác `purchase_verified`, `trial_started` khác `renewed`, `gross revenue` khác `net revenue`. Nếu sản phẩm không bán IAP, bài toán purchase được ghi `N/A`.

### 1.4. Định nghĩa conversion phải ghi bằng câu kiểm chứng được

Ví dụ FieldNotes:

> **First verified report conversion:** Lần đầu một tài khoản đã xác thực trong workspace được backend chấp nhận thành công một report hợp lệ, sau đó ghi receipt bất biến cho `operation_id`, trong cửa sổ quy định; mỗi `account × workspace × goal` chỉ một lần được tính chuyển đổi đầu tiên.

Một local draft offline chỉ là `first_draft_saved_locally`, **chưa** là `first_report_confirmed`. Nếu growth muốn đo mức trải nghiệm sản phẩm trước online, hãy tạo **hai goals riêng** thay vì lén đổi ý nghĩa conversion khi số liệu giảm.

### 1.5. Khi nào lệch số là hợp lệ?

- Local event đúng nhưng chưa upload vì thiết bị offline/consent không phù hợp.
- Server conversion commit nhưng client mất mạng trước khi nhận response, dẫn tới client event `success` thiếu.
- Một user có nhiều taps và retries nhưng server chỉ một business effect.
- Analytics attribution không đủ dữ kiện hoặc bị privacy restrictions nên phân vào `UNKNOWN/UNATTRIBUTED`.
- Event mới đến sau reporting cutoff hoặc xử lý lô trễ.

**Phải phân loại lý do sai lệch** trước khi tự gọi bug. QA cần chỉ ra expected relationship và lag window, không yêu cầu client event count **bằng tuyệt đối** server count trong mọi thời điểm.

### 1.6. Vai trò của “source of truth”

**Source of truth** là nguồn có thẩm quyền cho **một câu hỏi cụ thể**, không phải một database duy nhất cho mọi metric. Backend account ledger chứng minh account created; report ledger chứng minh report committed; store server verification/entitlement ledger chứng minh purchase được chấp nhận; client telemetry chứng minh màn hình đã xuất hiện trên thiết bị. Chuyển đổi marketing có thể cần attribution rule được phê duyệt kết hợp touchpoints và server outcome; **không lấy campaign string do client gửi làm bằng chứng quyền sở hữu conversion**.

### 1.7. Phân biệt validation, reconciliation và attribution

**Validation**: một event có đúng schema/semantics và chỉ bắn khi expected? **Reconciliation**: số lượng định danh liên kết giữa nguồn client–collector–server có khác không, tại sao? **Attribution**: trong những chuyển đổi đã được xác minh, source/campaign nào được ghi nhận theo rule/cửa sổ? Ba bước không thể thay nhau; muốn truy nguyên sai nguồn phải có lịch sử touchpoints đúng chứ không chỉ so total conversion.

### 1.8. Kết quả cần bàn giao sau điều tra

Một báo cáo QA tối thiểu gồm: `event contract version`, `release/build + platform`, `goal source of truth`, `test actions`, `event IDs`, `server operation/receipt IDs`, `join/reconciliation query`, `counts by status`, `allowed delay/consent`, `attribution decision + rule version`, `privacy redaction`, owner và **PASS/FAIL/NOT RUN**. Không gửi raw access token hay full report body trong bằng chứng.

## 2. Thiết kế event contract trước khi mở SDK analytics

### 2.1. Đặt tên theo sự kiện bất biến

`signup_started`, `signup_completed`, `draft_saved_locally`, `report_sync_attempted`, `report_confirmed`, `purchase_verified`. Tên event nên ở **thì quá khứ** cho kết quả đã xảy ra, không dùng `report_success` mơ hồ. Mỗi tên có một trigger có thể tái hiện; không bắn `signup_completed` trong `onClick` nếu backend chưa tạo tài khoản.

### 2.2. Contract card cho từng event

| Thuộc tính | Ví dụ `draft_saved_locally` |
| --- | --- |
| Tình huống | User chủ động lưu nháp thành công vào storage durable |
| Chủ thể phát | Android/iOS data layer sau transaction commit |
| Event ID | UUID ngẫu nhiên tạo **một lần cho occurrence** |
| Thời điểm | Sau local DB transaction; UTC occurrence |
| Identity | Pseudonymous account ref được scope theo consent/tenant |
| Conversion? | **Không** phải remote report conversion |
| Dedup | Same `event_id` retry = một occurrence |
| Required fields | `schema_version, event_id, event_name, app_build, platform, occurred_at, operation_ref` theo policy |
| Optional fields | `network_bucket, screen` — bounded vocabulary |
| Không được gửi | Report content, ảnh, GPS chính xác, auth token, raw email |

Đối với `report_confirmed`, nên có **server-generated canonical outcome** và `conversion_id`/receipt; một event client `sync_ui_confirmed` có thể bổ sung UX telemetry nhưng không tự thay source of truth.

### 2.3. Schema ví dụ cho client observation

~~~json
{
  "schema_version": 3,
  "event_id": "evt-demo-1001",
  "event_name": "draft_saved_locally",
  "platform": "android",
  "app_build": "270101",
  "app_locale": "vi",
  "event_time_utc": "2030-03-01T09:00:00Z",
  "session_ref": "s-demo-21",
  "actor_ref": "actor-pseudonym-A",
  "operation_ref": "OP-17",
  "workspace_tier": "team",
  "network_bucket": "offline",
  "consent_state": "allowed"
}
~~~

Giá trị `evt-demo-1001`, `actor-pseudonym-A` chỉ là placeholder test. Contract production phải xác minh danh tính user/tenant theo policy; `operation_ref` không được dùng làm public metric label (cardinality, liên kết dữ liệu). Trường `consent_state` phản ánh chính sách/thiết lập có hiệu lực, **không tự chứng minh** mọi data type đã được phép gửi.

### 2.4. Ba khóa khác nhau

- `event_id`: định danh **lần phát sinh event**; giữ nguyên qua các lần **gửi lại cùng event**.
- `operation_id`: định danh **business command** có thể retry nhiều HTTP attempts; một operation có thể tạo nhiều event `sync_attempted` nếu đo từng attempt.
- `conversion_id`: định danh **canonical accepted business outcome** do server/ledger phát, chỉ tính conversion theo business uniqueness rule.

Không dùng `event_id` làm `operation_id` mặc định: một business operation có thể sinh `sync_attempted`, `sync_queued`, `sync_failed`, `receipt_seen` ở nhiều thời điểm. Ngược lại một `event_id` không nên được tái sử dụng cho **hai occurrence thực sự khác nhau**.

### 2.5. Schema version và backward compatibility

Thêm một `required field` vào SDK chỉ có trên app mới sẽ làm event từ bản cũ bị drop nếu collector quá nghiêm. Version event schema, dùng server normalization cho fields cũ hoặc `UNKNOWN` được định nghĩa; kiểm migration trong pipeline. `event_name` bị đổi tên phải có mapping và date cutover, không gộp bừa `submit_clicked` với `report_confirmed`.

### 2.6. Bắt buộc ghi firing source và trigger ownership

Ví dụ `screen_viewed` chỉ được emit từ **one designated navigation observer** chứ không cả `Fragment.onResume`, `Activity.onStart` và `Compose LaunchedEffect`. `purchase_verified` đến từ backend/store verification chứ không đồng thời từ UI paywall, Billing callback và webhook mà cùng tên. Gắn event-owner vào contract: team nào chịu trách nhiệm khi event thiếu/trùng.

### 2.7. Event properties cần cardinality và provenance

`platform, build, os_major, feature_bucket, screen_id, funnel_step` là labels tương đối thấp; `user_id, email, report_title, timestamp, URL query` có cardinality cao hoặc nhạy cảm. Dùng controlled vocabularies, không thu bất kỳ string từ input. Nếu có attribution touch ID, tách vào restricted event store và chỉ report coarse source/campaign hợp pháp.

### 2.8. Data dictionary đủ dùng cho QA

~~~text
EVENT: report_confirmed
Meaning: server committed report and recorded immutable receipt.
Emitter: backend post-commit/outbox publisher, not client button.
Business uniqueness: account_scope + operation_id or ledger receipt.
Required: conversion_id, operation_id, accepted_at_utc,
          goal_version, app_build_at_command, first_source_rule_id.
May lag: message queue / warehouse ingestion.
Failure mode: webhook/event delivery at-least-once, dedup required.
Disallowed: client-supplied paid amount as authoritative revenue.
Test: one operation with 3 retries => one conversion row.
~~~

Nếu backend có transaction commit nhưng event publisher fail, dùng **transactional outbox/change data capture** hoặc audit reconciliation thay vì ghi DB và fire event độc lập không có recovery; server-source event cũng có thể thiếu/trùng do kiến trúc.

### 2.9. Không hứa chính xác tuyệt đối chỉ bằng SDK

Phần lớn đường network và mobile lifecycle không thể bảo đảm “exactly once end-to-end” khi crash/offline/timeouts. Thiết kế thực tiễn: **at-least-once delivery where safe**, immutable IDs, **idempotent receiver**, business ledger constraints và reconciliation. Hệ thống có thể đạt **exactly-once business effect** trong phạm vi commit key, không đồng nghĩa mọi network packet/event chỉ được gửi một lần.

## 3. Danh tính, phiên và điều kiện đo chuyển đổi

### 3.1. Anonymous installation không tự là người dùng

Một app install có thể có nhiều tài khoản đăng nhập, người dùng có thể đổi thiết bị, xóa cài đặt hoặc dùng guest mode. `installation_ref` giúp chẩn đoán client lifecycle nhưng không nên là **business account identity**. `distinct installations`, `distinct pseudonymous actors` và `distinct verified accounts` là các mẫu số khác nhau.

### 3.2. Mapping anonymous → logged-in không được gây double count

Một người dùng mở app guest rồi đăng ký: có `anonymous_ref=g-1` và `account_ref=a-1`. Attribution/analytics có thể có cơ chế identity stitching theo consent; phải ghi **thời điểm link**, scope, mapping và rule. Không lấy `COUNT(DISTINCT anonymous_ref)+COUNT(DISTINCT account_ref)` rồi gọi users. Không merge hai guest profiles chỉ vì cùng device nếu họ là hai người khác nhau.

### 3.3. Chuyển tài khoản trên cùng thiết bị

~~~text
09:00  User A signs in; actor_ref A owns local OP-17.
09:02  A goes offline; analytics event evt-A queued under A.
09:10  A logs out; user B signs in, actor_ref B.
09:12  Old evt-A is uploaded through transport queue.
Correct: keep A owner binding or suppress under privacy/retention policy.
Wrong: rewrite evt-A actor_ref to current B at send time.
~~~

**Queue event context phải được snapshot ở event-time**, không đọc `currentUser` khi flush. Khi logout, áp dụng policy xóa hoặc giữ event pending đúng consent, bảo đảm không đẩy dữ liệu account A vào session/tenant B.

### 3.4. Định nghĩa session dựa trên event contract

`app_opened`, `session_started`, `foregrounded` có thể khác tùy SDK và nền tảng. iOS scene và Android multi-window/Activity recreation tạo nhiều callbacks mà user vẫn một session. Chọn **one sessionization rule**, idle timeout, foreground/background và multi-scene handling; ghi version. Đừng so `sessions` giữa hai SDK có idle timeout khác mà bỏ qua.

### 3.5. Attribution user-level hay conversion-level?

**User acquisition source** (người dùng đến từ chiến dịch nào) khác **touchpoint influencing a specific conversion** (hành động nào được credit theo attribution model). Một người có thể có lần truy cập đầu từ referral, sau đó từ email; nếu conversion sau đó là paid upgrade, source được gán theo last-eligible-touch không nhất thiết là first install source. Trong reporting phải ghi `attribution_model, lookback_window, eligible_touch_types, conversion_goal, version`.

### 3.6. Tenant/workspace role là phân vùng nghiệp vụ

Một user A có thể thuộc nhiều workspace. Nếu goal là “workspace activated”, uniqueness có thể là `workspace_id × goal` thay vì `user_id × goal`; nếu goal là “first report by member”, có thể là `user_id × workspace_id`. Contract định nghĩa **ai được tính một lần**; không thay theo dashboard filter sau khi thấy conversion count.

### 3.7. Consent thay đổi theo thời gian

Nếu người dùng từ chối một loại analytics rồi đổi ý, event collection chỉ diễn ra theo policy/consent có hiệu lực từng thời điểm; không tự gửi toàn bộ historical events khi được phép ở tương lai trừ khi chính sách và consent thật cho phép. Test `no-consent`, `granted`, `revoked`, `logout`, `delete account` và late queued delivery. Privacy rules là một phần **expected count**, không phải “thất thoát event” để workaround.

### 3.8. Chuyển đổi đặc biệt với business account

FieldNotes là app B2B: một signup có thể chỉ là request invitation chứ chưa tạo account. `invitation_requested` đo intent; `membership_accepted` và `first_report_confirmed` là các goals khác. Một marketer không được cộng cả ba làm ba “new customers” nếu định nghĩa customer là **workspace đã trả phí**. Dùng taxonomy rõ và source-of-truth cho từng outcome.

## 4. Android: chứng minh mỗi sự kiện phát tại đúng lớp và đúng lúc

### 4.1. Android Activity/Fragment/Compose có thể làm event phát lặp

`Activity.onStart`, `Fragment.onResume`, `LifecycleObserver` và `Composable` có lifecycle khác nhau. Device rotation, process recreation, tab switching, navigation pop và recomposition có thể tạo callbacks lại. Một `screen_viewed` nên phản ánh **screen navigation exposure theo định nghĩa**, không bắn trong thân `@Composable` mỗi lần recompose. Đặt owner tại navigation/lifecycle observer phù hợp và test actual transitions; không dùng biến global `hasTracked = true` suốt app vì sẽ làm thiếu các lần xem hợp lệ.

### 4.2. Kotlin data model và sink thu log thử nghiệm

~~~kotlin
import java.time.Clock
import java.util.UUID

data class AnalyticsEvent(
    val id: String,
    val name: String,
    val occurredAtUtc: String,
    val appBuild: String,
    val actorRef: String?,
    val operationRef: String?,
    val properties: Map<String, String>
)

fun interface EventSink {
    fun emit(event: AnalyticsEvent)
}

class EventRecorder(
    private val clock: Clock,
    private val sink: EventSink,
    private val build: String,
    private val actorAtOccurrence: () -> String?
) {
    fun record(
        name: String,
        operationRef: String? = null,
        safeProperties: Map<String, String> = emptyMap()
    ) {
        val event = AnalyticsEvent(
            id = UUID.randomUUID().toString(),
            name = name,
            occurredAtUtc = clock.instant().toString(),
            appBuild = build,
            actorRef = actorAtOccurrence(),
            operationRef = operationRef,
            properties = safeProperties
        )
        sink.emit(event)
    }
}
~~~

Đây là **skeleton cấu trúc**, chưa tích hợp SDK. `safeProperties` **phải được validate theo whitelist** và `actorAtOccurrence` thực tế phải snapshot identity/consent theo transaction/context an toàn, không có race khi account switch. `UUID.randomUUID()` tạo ID cho **occurrence mới**; hàng đợi bền phải serialize **cả object** rồi retry giữ nguyên `event.id`, không gọi lại `record()` cho cùng sự kiện vì lỗi gửi.

### 4.3. Trigger sau local transaction commit

~~~kotlin
// Pseudocode: assume repository returns an operation ID on durable commit.
suspend fun saveDraftAndTrack(
    repository: DraftRepository,
    tracker: EventRecorder,
    draft: DraftInput
) {
    val saved = repository.saveDraftDurably(draft) // May throw.
    tracker.record(
        name = "draft_saved_locally",
        operationRef = saved.operationId,
        safeProperties = mapOf("network_bucket" to "offline")
    )
}
~~~

`DraftRepository`, `DraftInput` chỉ là abstraction học tập, không phải code biên dịch độc lập. Code cho thấy đúng thời điểm phát event **sau** local success; tuy nhiên nếu app chết **giữa DB commit và tracker.record**, event có thể **thiếu dù draft có thật**. Để bảo đảm audit đủ mạnh, cân nhắc lưu **business data và local tracking outbox trong cùng DB transaction**, rồi worker publish event at-least-once; với analytics không thiết yếu, có thể chấp nhận mất event nếu đã công bố reliability class và có reconciliation từ server.

### 4.4. Không phát conversion từ nút Submit

~~~kotlin
fun onSubmitTap(tracker: EventRecorder) {
    tracker.record(name = "report_submit_tapped")
    // Send command using stable operation ID; this is NOT verified conversion.
}
~~~

Nút submit có thể bấm hai lần thực sự; nếu goal đo số lần bấm, hai `tap` hợp lệ. Nếu goal đo **unique submissions** thì filter by operation ID/server receipt, không xóa tap event tùy ý. Backend phải idempotent, UI có thể disable double-submit để cải thiện UX nhưng không thay unique constraints.

### 4.5. Compose screen visibility và navigation

~~~kotlin
// Giản lược: called from a navigation-aware screen entry owner.
@Composable
fun ReportScreen(
    routeInstanceId: String,
    onScreenEntered: (String) -> Unit
) {
    LaunchedEffect(routeInstanceId) {
        onScreenEntered(routeInstanceId)
    }
    // ... render UI
}
~~~

`LaunchedEffect` chạy khi composable enters composition/keys đổi và có thể chạy lại khi nó rời rồi vào lại; **không bảo đảm globally exactly once**. `routeInstanceId` nên lấy từ navigation destination entry tương ứng, không tạo UUID mới mỗi recomposition. Nếu rule chỉ đo màn thực sự visible, còn phải xét lifecycle active/focus và navigation transitions; chọn một owner, chạy rotation/back stack tests.

### 4.6. Test unit với clock và sink giả

~~~kotlin
import java.time.Clock
import java.time.Instant
import java.time.ZoneOffset
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotEquals

class EventRecorderTest {
    @Test fun recordsTwoDistinctOccurrences() {
        val captured = mutableListOf<AnalyticsEvent>()
        val clock = Clock.fixed(
            Instant.parse("2030-03-01T09:00:00Z"), ZoneOffset.UTC
        )
        val tracker = EventRecorder(clock, EventSink(captured::add), "270101") {
            "actor-demo-A"
        }
        tracker.record("report_submit_tapped", "OP-17")
        tracker.record("report_submit_tapped", "OP-17")
        assertEquals(2, captured.size)
        assertNotEquals(captured[0].id, captured[1].id)
        assertEquals("actor-demo-A", captured[0].actorRef)
    }
}
~~~

Hai taps có hai event IDs mới dù cùng operation; muốn tính conversion thì dedup theo **server `OP-17`/receipt**, không theo `tap`. Ví dụ chỉ chứng minh logic local đơn giản, không test coroutine, SDK upload, consent, navigation hay backend. Cần thêm tests từ app thật và collector.

### 4.7. Debug logging và cách tránh PII

~~~text
analytics-debug:
 event=report_submit_tapped id=evt-demo-201 build=270101
 actor_scope=demo-A op_ref=OP-17 network=offline
 queued_at=2030-03-01T09:00:00Z

analytics-debug:
 event=report_submit_tapped id=evt-demo-202 build=270101
 actor_scope=demo-A op_ref=OP-17 network=offline
 queued_at=2030-03-01T09:00:02Z
~~~

Log trên **chỉ cho môi trường QA** với nhãn ID giả; không đưa raw operations/customer names vào production logs. `Logcat` có thể được thu bởi hệ thống/thiết bị phát triển; không ghi password, token, email, vị trí chính xác hay nội dung báo cáo. Bản release nên có quyền và sampling hợp lệ, không bật debug vô hạn.

### 4.8. WorkManager không bảo đảm gửi ngay

Analytics outbox có thể dùng WorkManager với network constraints/OS scheduling; worker **không bảo đảm chạy vào chính xác một phút** và process có thể chết giữa send/ack. Event persistence, attempt counters, retry backoff, duplicate handling ở server và bounded queue mới quan trọng. Không đánh fail chỉ vì app offline; kiểm flush sau khi network trở lại và cả trạng thái queue dropped do consent/retention.

### 4.9. Android deep links và attribution

App Links/intent có thể kích hoạt khi app cold-start, warm-start hoặc user mở lại link nhiều lần; cùng click ID được deliver hai lần không nhất thiết là hai acquisition touchpoints mới. Giữ source/intent evidence với timestamp và dedup rules; **không tin `utm_source` trong URL là bằng chứng campaign đã trả tiền**. App Links verification và SDK attribution có thể yêu cầu signed package/cert đúng, test trên Play-installed build chứ không chỉ debug APK.

### 4.10. Test app background/kill và session restoration

Chạy ma trận: rotate, chuyển tab, back/forward, restore state sau process death, OS reclaim background, login A→B, offline→online, reinstall. Đối với mỗi scenario, ghi **client events local, queued, collector-accepted, server ledger outcomes**; đừng chỉ chụp UI. Android multi-window và lifecycle observers có thể làm `app_opened` trùng nếu SDK auto-track và code manual cùng emit.

### 4.11. SDK tự động + instrumentation thủ công

Nhiều SDK có automatic screen tracking/session events; trước khi thêm manual `screen_viewed`, kiểm dashboard schema và enablement. Nếu cả hai bắn cùng tên nhưng khác IDs, dedup bằng ID sẽ **không** loại được hai occurrences giả; phải chọn một authoritative trigger hoặc map rõ hai event types khác nhau. Ghi source `auto/manual` trong QA logs để truy nguyên.

## 5. iOS: SwiftUI/UIKit, scene lifecycle và chứng cứ sự kiện

### 5.1. SwiftUI `onAppear` không tự là mỗi lần người dùng xem

`onAppear` có thể chạy khi view hierarchy thay đổi, tab được đưa lại vào màn, navigation push/pop và nhiều scene. Nếu gọi `track("report_viewed")` ở cả parent và child, sẽ tạo duplicates. Chọn **navigation/route visibility owner** với quy tắc `actual visible entry`, không “exactly once per object lifetime” mà bỏ mất lần xem hợp lệ.

### 5.2. UIKit lifecycle cũng có lặp

`viewDidLoad` một lần cho view controller instance nhưng không nhất thiết tương ứng mỗi lần xem; `viewWillAppear`/ `viewDidAppear` có thể gọi nhiều lần. Đo `screen_viewed` khi screen thực sự entered theo contract, có rule cho modal, scene inactive, external link; route instance/session identity có thể giúp dedup navigation retries. Test iPhone và iPad multi-scene khi app hỗ trợ.

### 5.3. Swift event model và sink tách riêng

~~~swift
import Foundation

struct TrackedEvent: Codable {
    let id: UUID
    let name: String
    let occurredAt: Date
    let appBuild: String
    let actorRef: String?
    let operationRef: String?
    let safeProperties: [String: String]
}

protocol EventSink {
    func record(_ event: TrackedEvent)
}

final class EventRecorder {
    private let sink: EventSink
    private let build: String
    private let actorAtOccurrence: () -> String?
    private let now: () -> Date

    init(sink: EventSink, build: String,
         actorAtOccurrence: @escaping () -> String?,
         now: @escaping () -> Date = Date.init) {
        self.sink = sink
        self.build = build
        self.actorAtOccurrence = actorAtOccurrence
        self.now = now
    }

    func track(_ name: String, operationRef: String? = nil,
               properties: [String: String] = [:]) {
        sink.record(TrackedEvent(
            id: UUID(), name: name, occurredAt: now(),
            appBuild: build, actorRef: actorAtOccurrence(),
            operationRef: operationRef, safeProperties: properties
        ))
    }
}
~~~

Đây là skeleton **chưa biên dịch/test ở project thật**; khi dùng Swift Concurrency phải định nghĩa isolation/`Sendable` và actor ownership cho sink/identity để tránh data race. Storage/consent/whitelist không được bỏ qua; nếu dùng `Task` cho upload, cancellation không được làm mất event đang lưu bền hoặc gán sang account mới.

### 5.4. Unit test Swift với sink giả

~~~swift
import XCTest

final class CaptureSink: EventSink {
    var events: [TrackedEvent] = []
    func record(_ event: TrackedEvent) { events.append(event) }
}

final class EventRecorderTests: XCTestCase {
    func testTwoTapsAreTwoObservations() {
        let sink = CaptureSink()
        let recorder = EventRecorder(
            sink: sink, build: "127", actorAtOccurrence: { "demo-A" },
            now: { Date(timeIntervalSince1970: 1_899_999_000) }
        )
        recorder.track("report_submit_tapped", operationRef: "OP-17")
        recorder.track("report_submit_tapped", operationRef: "OP-17")
        XCTAssertEqual(sink.events.count, 2)
        XCTAssertNotEqual(sink.events[0].id, sink.events[1].id)
        XCTAssertEqual(sink.events[0].actorRef, "demo-A")
    }
}
~~~

Test giả sử access sink trên cùng thread và isolation đúng; cần điều chỉnh XCTest target/Swift 6 concurrency nếu app bật strict checking. Unit test không chứng minh App Store Connect analytics hoặc server conversion.

### 5.5. Tránh `scenePhase` bắn `app_opened` trùng

App có thể có nhiều WindowGroup/scenes, scene active/inactive/foreground transitions; một user mở lại app nhiều lần có thể tạo new session hợp lệ tùy idle timeout. Ghi `session_id` + `scene_id` nơi cần, define `app_foregrounded` vs `session_started`. Một setting `@SceneStorage` hay state restored không phải bằng chứng user mới cài; `install` không được suy chỉ từ scene creation.

### 5.6. iOS background upload và analytics loss

iOS có thể suspend/terminate process; BGTaskScheduler và background URLSession có scope/constraints riêng. Đối với analytics không thiết yếu, app có thể trì hoãn upload theo consent/battery; **đừng ép background task chạy chỉ để tăng dashboard count**. Đảm bảo pending events được lưu trong durable queue, lặp không tạo event mới, flush theo system policy và giới hạn retention. Quan sát `queued/send_attempt/accepted` từ log thử thay vì hứa exact timing.

### 5.7. Universal Links và marketing attribution

User mở Universal Link khi app đã cài: đó là **deep-link open**, chưa chứng minh **fresh install** hoặc **first-touch acquisition**. Nhiều lần mở cùng link có thể hợp lệ là engagements, nhưng không tự thành nhiều `paid_acquisition` conversions. Link/SDK attribution signals trên iOS chịu privacy/availability restrictions; `ATT, SKAdNetwork/AdAttributionKit` (khi app có campaign đo lường phù hợp) có aggregate/delayed/coarse outputs, không biến thành per-user certainty.

### 5.8. TestFlight/sandbox không phải production users

Instrumentation trong TestFlight thường cần test với backend/analytics environment được đánh dấu; có thể gửi events thực nhưng phải filter khỏi growth reporting production bằng `channel, environment` và authoritative store context. Không coi sandbox IAP purchase là revenue. Đừng chỉ dùng `isDebugBuild` để nhận biết TestFlight vì build phân phối còn có signing/config riêng.

### 5.9. App switching: Keychain và analytics identities

Khi logout A rồi login B, `UserDefaults`/Keychain/session và pending analytics queue cần được phân chia đúng ownership. Identity mapping sau reinstall/restore cũng phức tạp (Keychain persistence không luôn tương đương app data): **không dùng device fingerprinting để cưỡng ép nối mọi phiên** nếu privacy policy không cho phép. Test late callbacks, old queued events và account deletion/consent revoke.

### 5.10. SwiftUI/UI test xác minh số lần tạo event

~~~text
Given: Clean app install and a fake EventSink.
When: Launch, open Reports once, rotate/recompose UI as applicable,
      leave and re-enter Reports, then switch accounts.
Then: Event sequence matches explicit navigation/session rules;
      no extra screen_view caused by unrelated state recomposition;
      A's queued event is never relabeled as B.
~~~

Đây là **spec**, không phải XCTest UI code hoàn chỉnh. Chạy trên thiết bị và iPad scene configurations phù hợp để bắt lỗi chỉ xuất hiện với lifecycle thật.

## 6. Offline queue, retry và kiểm chứng đường vận chuyển

### 6.1. Trạng thái outbox event tách khỏi outbox nghiệp vụ

~~~mermaid
stateDiagram-v2
    [*] --> Created: event occurrence
    Created --> Queued: durable allowed queue
    Queued --> Sending: network and policy eligible
    Sending --> Accepted: collector acknowledgment
    Sending --> Queued: timeout or retryable error
    Queued --> Suppressed: consent/revocation/retention rule
    Accepted --> [*]
    Suppressed --> [*]
~~~

Analytics queue chứa **log quan sát**, business outbox chứa **lệnh gửi report**. Một `send_attempted` analytics event không có nghĩa outbox business đã commit; và consent analytics có thể bị từ chối trong khi business sync vẫn phải hoạt động theo chức năng được phép.

### 6.2. Timeout sau khi collector nhận

`evt-1001` được gửi attempt #1; collector commit nhưng response ACK mất; app retry attempt #2 **cùng event ID**. Collector ghi **một canonical event** nhờ unique dedup, nhưng transport logs có hai attempts. Nếu SDK tạo `evt-1002` ở retry, collector khó biết đây chỉ là duplicate transport khi hai IDs khác nhau. Đây là lý do **tạo event một lần rồi persist immutable payload**.

### 6.3. Partial batch failure

Giả sử batch chứa `e1,e2,e3`, collector nhận `e1,e2` nhưng `e3` validation fail. Client phải có acknowledgement semantics rõ: `accepted`, `permanently rejected`, `retryable`; không xóa cả batch chỉ vì HTTP 200 nếu protocol trả partial outcomes. Tách lỗi schema/consent (không retry mù) với timeout/5xx (backoff). Test restart giữa ghi queue, gửi batch, nhận response, xóa queue.

### 6.4. Mẫu log QA xuyên các tầng

~~~text
09:00:00 client event CREATED  e=evt-1001 actor=A action=draft_saved
09:00:01 local queue PERSISTED  e=evt-1001 queueSeq=41
09:01:00 transport SENT       e=evt-1001 attempt=1
09:01:01 collector ACCEPTED   e=evt-1001 ingestSeq=5001
09:01:01 client TIMEOUT       e=evt-1001 attempt=1 ack_unknown
09:02:00 transport SENT       e=evt-1001 attempt=2
09:02:01 collector DUPLICATE  e=evt-1001 ingestSeq=5001
09:02:02 client ACKED         e=evt-1001 attempt=2
Expected clean warehouse: one row evt-1001, no double count.
~~~

Đây là log **giả**; nếu test thật, dùng opaque IDs và redaction. Collector `DUPLICATE` có thể là kết quả dedup mong muốn, không tự là bug. Phân biệt ack network với **business receipt** của server.

### 6.5. Local queue capacity, retention và sampling

Thiết bị có thể offline nhiều ngày; queue vô hạn làm đầy storage/ảnh hưởng pin, còn drop silently làm hụt event. Định nghĩa max size, TTL, priority, batching, bounded retry, sampling policy và **explicit drop reason** aggregate có quyền. Không dùng analytics retention để xóa nháp nghiệp vụ; nếu cần xóa vì consent, chỉ xử lý event theo policy, không tác động business data trái quyền.

### 6.6. Process death/rotation/force-quit

Test trước/sau app bị OS kill: một occurrence đã persist có thể được retry nhưng phải giữ same event ID/owner; occurrence **chưa commit vào queue** có thể mất và được ghi như reliability limitation. Trên iOS force-quit và Android background restrictions khác nhau; không hứa mọi events được gửi trước app đóng. Nếu goal cần guaranteed audit, đưa vào server transactional ledger thay vì dựa solely client analytics.

### 6.7. Reinstall và clock skew

Event cũ nằm trong queue có thể bị xóa khi uninstall; đồng hồ thiết bị bị chỉnh có thể đưa `occurred_at` sai tương lai. Collector ghi `received_at`, `event_time_confidence`, `client_clock_offset` nếu phép đo phù hợp; không tin mọi thiết bị có thời gian NTP chính xác. Khi reinstalled, identity/queue lineage có thể đứt, phải báo attribution limitation chứ không dùng fingerprinting bí mật.

### 6.8. Vì sao queue log không phải bằng chứng conversion?

Một event `report_submit_tapped` gửi thành công chỉ chứng minh log được nhận. Một business operation `OP-17` đã được server commit nhưng app chưa nhận `REC-17` có thể vẫn chờ; server ledger authoritative cho conversion sau commit. Đối soát phải chứa **hai đường dẫn độc lập**: client transport receipt và backend business receipt.

### 6.9. Tính tỷ lệ mất/đến trễ theo ID, không theo tổng

Nếu client tạo 100 IDs, collector đã nhận 95 trong window, 3 đang pending hợp lệ và 2 bị reject vĩnh viễn, không gọi “5% network loss”: `95% received`, `3% pending`, `2% rejected` trong snapshot. Sau maturity window, 3 pending có thể trở thành accepted. Bảng này yêu cầu consent/eligibility đầy đủ và unique IDs; nếu chưa có đó, chỉ báo coverage tương đối.

## 7. Server-side source of truth cho chuyển đổi được xác nhận

### 7.1. Định nghĩa server conversion ledger

~~~text
conversion_id (server-generated immutable)
goal_name + goal_version
account_scope + workspace_scope (restricted)
business_operation_id / order_id (unique according to goal)
accepted_at_utc (server time)
app_build_at_request (reported + validated context)
status (COMMITTED / REVERSED / ...)
attribution_rule_version + attribution_decision_id
source_event_refs (approved & privacy-scoped)
~~~

Một event SDK được đổi tên `purchase` hoặc `report_success` **không** tự trở thành ledger record. Server phải verify permission, transaction/receipt và goal uniqueness; ledger changes/reversals có log lịch sử, không chỉ overwrite last status khiến reporting không truy được.

### 7.2. Transactional outbox tránh mất event khi DB commit

~~~text
BEGIN TRANSACTION
  validate authenticated account and workspace authorization
  INSERT report if operation_id not previously committed
  INSERT receipt (operation_id, canonical_report_id, accepted_at)
  INSERT outbox_event (stable_id, "report_confirmed", receipt_ref)
COMMIT

Later publisher:
  sends outbox_event at least once
  consumer deduplicates by stable_id / conversion_id
~~~

Đây là **pseudocode**; transaction isolation, unique constraints, outbox locking/leases và retries phải được thiết kế thật. Nếu app/client retry `OP-17`, server phải trả **same business result/receipt** cho request hợp lệ, không tạo report mới. Không mở API báo cáo để bất kỳ client tự khai “conversion paid”.

### 7.3. Một conversion goal cần uniqueness rule

| Goal | Canonical uniqueness | Vì sao |
| --- | --- | --- |
| First account created | Verified account ID × goal version | Email signup tap/retry không tạo nhiều users |
| First report confirmed | Account × workspace × goal version hoặc rule kinh doanh duyệt | Retry OP không tạo nhiều activation conversions |
| Report submitted (volume) | Canonical report/operation commit ID | Mỗi report thật được tính một lần |
| Verified store purchase | Store transaction identity + entitlement/product semantics | Callbacks/webhooks có thể đến lặp |
| Subscription renewal | Renewal transaction/period identity | Không gộp renewal với trial, refund |

Không áp một uniqueness rule cho mọi goal. Với “first report by workspace”, một account có thể tạo report cho nhiều workspace; nếu goal là **workspace-level activation**, phải dùng workspace-level uniqueness.

### 7.4. Status và corrections

Business outcomes có thể được **reversed/refunded/revoked**. Reporting cần định nghĩa có điều chỉnh conversion khi account deleted, order canceled, refund và chargeback không, và cách ghi `gross/net` theo event time. Không tự xóa ledger cũ làm mất audit trail; dùng event/reversal có quyền, metric versioning và as-of snapshots.

### 7.5. Mobile session và server time

Backend có authoritative `accepted_at_utc` cho conversion; client có `event_time_utc` cho tap/UX. Conversion window nên dựa server acceptance hoặc rule công bố; attribution touchpoint times có thể từ signed provider/collector với độ tin cậy khác nhau. Không so giờ máy user với server time mà chưa xử lý skew; một conversion tưởng “xảy ra trước click” có thể chỉ do client clock lệch.

### 7.6. Xác thực account và scope

Nếu A offline queue `OP-17`, B đăng nhập rồi worker gửi A operation bằng B token, server phải chặn; analytics count không được coi successful conversion. `operation_id` phải được scope/owner-bind, tokens xác thực, backend check ACL độc lập. Một `event.actor_ref=A` từ client **không** đủ quyền viết report A nếu request token thuộc B.

### 7.7. Backend import/counter không tự bảo đảm “exactly once”

Kafka/pubsub/outbox/CDC có thể redeliver một message; warehouse INSERT không unique làm đếm trùng. Có thể xây fact table với `MERGE`/unique key và deterministic tie-breaking. Cần alert `duplicates_rejected`, dead-letter, schema incompatibility và lag; chỉ xem total server events không bảo đảm các conversions đúng.

### 7.8. Khi nào cần hai phép đối soát?

**Transport reconciliation**: `client event_ids` → `collector accepted IDs` → `warehouse canonical IDs`. **Business reconciliation**: `eligible operations` → `server committed receipts` → `canonical conversions` → `attributed conversions`. Hai đường có thể lệch vì lý do khác nhau; không ghép raw event count với receipt count mà tuyên bố tất cả chênh là analytics loss.

## 8. Xác minh nguồn chuyển đổi: organic, referral, paid và deep link

### 8.1. `source` là kết quả của quy tắc, không phải nhãn tự khai

`utm_source=spring_email` có thể nằm trong deep link do bất kỳ ai chia sẻ; một client không có thẩm quyền tự quyết doanh thu thuộc campaign đó. Cần lưu **raw eligible touchpoint**, provenance, timestamps, consent constraints và **model attribution version**; sau khi backend xác nhận conversion mới gán credit theo quy tắc đã duyệt. Unknown source là trạng thái hợp lệ, không nên lấp bằng “organic” cho đẹp.

### 8.2. Phân biệt năm nguồn bằng chứng

| Tín hiệu | Điều có thể nói | Điều **không** tự chứng minh |
| --- | --- | --- |
| UTM trong deep link | Người dùng mở URL mang tham số campaign | Một paid click thật, first install, payment |
| Signed referral/invite token | Referral hợp lệ theo backend token rules | Người được mời đã trở thành paying customer |
| Android Play Install Referrer (khi tích hợp đúng) | Referrer/install-related signal trong phạm vi API có thể dùng | Identity/campaign credit tuyệt đối hoặc mọi reinstall |
| iOS SKAdNetwork/AdAttributionKit/reporting API | Aggregate/coarse/delayed attribution trong phạm vi privacy | Per-user click history chắc chắn trong mọi trường hợp |
| Verified server receipt | Outcome nghiệp vụ đã commit | Touchpoint marketing nào đã gây outcome |

Kết hợp nguồn cần đánh giá fraud/spoofing, signal loss và consent; **không chuyển một signal marketing thành backend authorization**.

### 8.3. Rule-first attribution

Ví dụ định nghĩa học tập **không phải mặc định industry**:

~~~yaml
attributionModel: last_eligible_touch
ruleVersion: "attr-v4"
conversionGoal: "first_report_confirmed"
lookbackDays: 7
eligibleTouchTypes: ["verified_referral", "campaign_click"]
dedupTouchKey: "provider_touch_id_or_approved_fallback"
precedenceOnEqualTime: "verified_referral_then_campaign_click"
futureClockTolerance: "defined by trust policy"
unattributedLabel: "UNKNOWN"
conversionTimestamp: "server_accepted_at_utc"
~~~

Điều kiện hiệu lực: chỉ touchpoints **trước conversion**, trong 7 ngày theo server/trusted timestamps, đúng account/scope và user consent; bỏ fraudulent/canceled/synthetic touches; khi hòa timestamps dùng precedence được phê duyệt. Nếu chỉ có `utm` không verified paid click, có thể phân vào `UNVERIFIED` thay vì source trả tiền. Việc 7 ngày là **giả định bài học**, phải do doanh nghiệp/measurement provider quyết định phù hợp chính sách.

### 8.4. Referral trước, email sau: source nào nhận credit?

~~~text
Day 1: A accepts verified invite REF-7 from partner_referral.
Day 4: A opens campaign link spring_email (valid campaign click).
Day 5: A creates first verified report REC-17.

Model FIRST eligible touch  -> partner_referral.
Model LAST eligible touch   -> spring_email.
Model DIRECT/LAST NONDIRECT -> requires its own exact rules.
~~~

Cả hai kết quả có thể đúng **theo model khác nhau**; QA phải ghi `model_version`, không báo email attribution sai chỉ vì có referral trước nếu rule đã công bố là last touch. Nếu campaign link là UTM **không xác minh**, không tự gắn “paid”; `source=unknown/unverified` có thể đúng.

### 8.5. Missing hoặc conflict touchpoints

Touchpoint có thể mất vì link bị cắt, API unavailable, iOS consent, user chuyển thiết bị, reinstall, privacy restrictions hoặc ingestion lag. **Không** gán mọi conversion thiếu touchpoint thành `organic` nếu định nghĩa organic yêu cầu bằng chứng; dùng `UNKNOWN` với `missing_reason` khi xác định được. Nếu hai providers tuyên claim cho cùng conversion, không cộng đôi; arbitration policy quyết định một primary attribution hoặc fractional credit **có công thức**.

### 8.6. First-touch, last-touch và multi-touch

First/last-touch thường cho **một conversion tối đa một full credit** theo goal; multi-touch có thể chia fractional weights sao cho tổng của cùng conversion bằng 1. Nếu `0,6 paid + 0,4 referral`, đừng cộng hai credits như **hai verified conversions**. Bảng reporting cần lưu `credit_weight`, `conversion_id`, `source`, `rule_version`, và kiểm `SUM(weight)=1` theo policy, kể cả unknown bucket.

### 8.7. App install không đồng nghĩa paid acquisition

Một người cài bằng Store search, mở email link sau khi đã cài; event `deep_link_opened` không làm `install_source=email`. Android install referrer và iOS attribution mechanisms khác nhau, có giới hạn privacy/timing. Nếu product cần `acquisition_source`, thiết kế touch verification theo platform và đặt `UNKNOWN` thay vì lấy **last URL open** làm nguồn cài đặt.

### 8.8. Account/tenant boundary trong attribution

Invitation dành cho workspace A không được tự ghi credit cho conversion ở workspace B nếu business rule định nghĩa per-workspace; chuyển account sau khi click cần owner mapping được xác thực. Một `campaign_id` trong local storage không thể “đi theo thiết bị” sang người dùng khác mà không kiểm consent và session owner. Test guest→signup, account switch, invitation link share, reinstall và user xóa tài khoản.

### 8.9. Paid purchase và nguồn attribution

Với IAP/subscription, server cần xác minh transaction/entitlement (Android Play Billing/Apple StoreKit + server API nơi phù hợp) rồi mới ghi `purchase_verified`. Sandbox/license test transactions phải được phân biệt, refunds/renewals theo mục tiêu. Mục tiêu attribution “new paying subscriber” khác “payment attempt” và “renewal revenue”; số liệu chi phí/campaign không được tính từ một `purchase_clicked` client event.

### 8.10. Kênh TestFlight/internal không mặc định là organic

Nếu tester cài qua TestFlight/internal Play và app gửi events vào production dataset, source sẽ bị nhiễu. Ghi `environment/channel/test_account` theo **trusted provision/distribution context** khi có, lọc synthetic events theo quy tắc được ghi, không hardcode `isDebug` là đủ. Không giả mọi TestFlight tester nằm trong nhóm production App Store acquisitions.

## 9. Thời điểm sự kiện, delivery trễ và cửa sổ đối soát

### 9.1. Ba mốc thời gian

~~~text
client_occurred_at: device reports user action at time T1
collector_received_at: ingest system accepts event at T2
server_accepted_at: backend commits business outcome at T3
~~~

Ở điều kiện bình thường `T1 <= T2`, nhưng device clock skew có thể khiến điều đó không đúng. `T3` có thể trước client nhận receipt hoặc khác timezone. Không dùng `collector_received_at` làm ngày conversion nếu business goal quy định theo **server acceptance**, và không tự sắp xếp journey chỉ từ client timestamps không đáng tin.

### 9.2. Ví dụ offline crossing midnight

~~~text
2030-03-01 23:58 UTC   D-17 saved on device, evt-draft created.
2030-03-02 00:20 UTC   User comes online, evt-draft arrives collector.
2030-03-02 00:21 UTC   OP-17 reaches server, REC-17 committed.
2030-03-02 00:22 UTC   Client receives and shows "Synced".
~~~

Nếu báo local draft activities theo occurred time, event thuộc **ngày 01/03**; nếu báo server conversion, **ngày 02/03**. Hai ngày khác nhau là đúng theo hai definitions; không “sửa” bằng dịch toàn bộ events sang ngày ingest. Dữ liệu bài tập là giả.

### 9.3. Lookback và cutoff

Attribution cần `touch_time <= conversion_time` và `conversion_time-touch_time <= window`. Nếu một touch đến muộn sau reporting snapshot nhưng occurred trước conversion, hệ thống có thể **restatement** kết quả theo policy. Báo `as_of`, `data_maturity_window`, `revision/version`; dashboard hôm qua và hôm nay có thể khác do backfill, không nhất thiết vì “conversion mới”.

### 9.4. Time zones và DST

Warehouse lưu UTC; khi dashboard hiển thị ngày theo locale/market, nêu timezone. Không dùng local midnight mặc định trên điện thoại để đối soát server UTC, đặc biệt người dùng đi công tác, chỉnh zone hoặc daylight saving. Trên Android/iOS APIs ngày/timezone có thể thay đổi; device time nên được coi tín hiệu with confidence.

### 9.5. Ingestion delay không bằng event missing

Lúc 10:00 app offline có 20 queued events; warehouse 10:05 chưa có các IDs. Đó là **pending**, không phải lost. Sau SLA/horizon đo (ví dụ một ngày giả), phân loại `received late`, `rejected`, `suppressed by policy`, `still pending`, `unknown`. Không mặc định mọi pending phải gửi dù consent đã revoked.

### 9.6. Clock rollback/replay attack

Client có thể gửi timestamp trong quá khứ xa hoặc tương lai để gian lận conversion windows. Collector kiểm plausibility, server trusted times/provider signatures; không dùng `event_time` tự khai làm bằng chứng paid touch hợp lệ nếu không có signed timestamp/clock confidence. Log `clock_anomaly` theo bucket, không thu thêm dữ liệu định danh ngoài nhu cầu.

### 9.7. Version và configuration tại thời điểm hành động

Event được tạo trên build 101 và gửi sau khi app cập nhật build 102: `app_build_at_event=101`, không tự join `currentInstalledBuild=102`. Tương tự attribution rule `attr-v4` có thể đổi `attr-v5`; báo cáo lịch sử phải ghi rule được dùng hoặc restatement có chủ đích. Một conversion count thay vì đổi rule không nên được quảng cáo là app tăng trưởng đột ngột.

### 9.8. Session-order vs wall-clock-order

Để kiểm sequence events của cùng app session có thể dùng `monotonic sequence` được persist **trong phạm vi session**; monotonic clock không có chung epoch giữa thiết bị/process nên không dùng để sắp xếp events xuyên users. Khi app bị process death, session strategy phải chọn tạo session mới hoặc resume theo rule; đừng giả `seq=1` trên hai process là cùng event.

## 10. Đối soát bằng SQL: missing, duplicate, unknown và sai nguồn

### 10.1. Các bảng giả và khóa liên kết

~~~text
qa_client_expected(
  fixture_run_id, event_id, event_name, actor_ref,
  operation_ref, occurred_at_utc, source_hint
)
collector_raw(
  event_id, event_name, actor_ref, operation_ref,
  received_at_utc, ingest_attempt_id, schema_valid
)
analytics_clean(
  event_id, event_name, actor_ref, operation_ref, occurred_at_utc
)
server_receipts(
  conversion_id, operation_ref, account_scope, goal_name,
  accepted_at_utc, outcome_status
)
attribution_decisions(
  conversion_id, model_version, source, credit_weight, decision_reason
)
~~~

Đây là **schema minh họa** với opaque test refs; không đọc production user IDs. Cần unique key `event_id` với namespace đủ toàn cục, `conversion_id` riêng cho outcome; `operation_ref` phải scope theo account/tenant để tránh trùng giữa tổ chức. `qa_client_expected` chỉ có ở **đợt test đã instrument**; production không thể biết mọi event client không bao giờ được tạo.

### 10.2. Đếm raw deliveries và distinct event IDs

~~~sql
-- Generic SQL; DATE/TIMESTAMP semantics may differ by warehouse.
SELECT event_name,
       COUNT(*) AS raw_delivery_rows,
       COUNT(DISTINCT event_id) AS distinct_event_ids,
       COUNT(*) - COUNT(DISTINCT event_id) AS repeated_delivery_rows
FROM collector_raw
WHERE received_at_utc >= TIMESTAMP '2030-03-01 00:00:00'
  AND received_at_utc <  TIMESTAMP '2030-03-02 00:00:00'
GROUP BY event_name;
~~~

**Không** suy từ `repeated_delivery_rows` rằng tất cả là bug; nếu at-least-once delivery có duplicate transport thì **clean table** phải dedup. Nếu `event_id` NULL, `COUNT(DISTINCT)` bỏ NULL và phép trừ có thể gây sai lệch; trước khi dùng production cần quarantine invalid/null IDs và tách counts.

### 10.3. Bắt nguyên nhân event biến mất giữa QA log và collector

~~~sql
-- One QA fixture run and matching maturity cutoff required.
SELECT e.fixture_run_id, e.event_id, e.event_name, e.operation_ref
FROM qa_client_expected e
LEFT JOIN (
  SELECT DISTINCT event_id FROM collector_raw
  WHERE event_id IS NOT NULL
) c ON c.event_id = e.event_id
WHERE e.fixture_run_id = 'RUN-DEMO-42'
  AND c.event_id IS NULL;
~~~

Kết quả là **expected-but-not-received** *trong dữ liệu collector đang có*. Phải kiểm client `QUEUED`, consent suppression, transport reject, ingest delay và cutoff trước khi gọi mất vĩnh viễn. SQL không thể phát hiện một event **không từng được ghi ở cả fixture log lẫn collector**; cần UI action log/test assertions từ nguồn độc lập.

### 10.4. Kiểm clean canonical event IDs

~~~sql
SELECT event_id, COUNT(*) AS row_count
FROM analytics_clean
WHERE event_id IS NOT NULL
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

Nếu một `event_id` có hơn một clean row, dedup pipeline FAIL hoặc join fan-out. Nhưng `COUNT(*)=1` không chứng minh **không có double fire**: hai manual/auto calls khác nhau có thể tạo hai **IDs mới cho cùng một screen entry**. Cần invariant theo `route_instance/interaction_id/trigger owner` trong QA.

### 10.5. Đối soát client callback với server receipt

~~~sql
-- Scope operation IDs by account/tenant in real schema.
WITH c AS (
  SELECT DISTINCT operation_ref
  FROM analytics_clean
  WHERE event_name = 'report_ui_confirmed'
),
s AS (
  SELECT DISTINCT operation_ref
  FROM server_receipts
  WHERE goal_name = 'report_confirmed'
    AND outcome_status = 'COMMITTED'
)
SELECT
  COALESCE(c.operation_ref, s.operation_ref) AS operation_ref,
  CASE
    WHEN c.operation_ref IS NULL THEN 'SERVER_ONLY'
    WHEN s.operation_ref IS NULL THEN 'CLIENT_ONLY'
    ELSE 'MATCHED'
  END AS reconciliation_status
FROM c FULL OUTER JOIN s ON s.operation_ref = c.operation_ref;
~~~

**Điều kiện quan trọng:** query dùng `operation_ref` globally unique trong fixture; production phải join `account_scope + operation_ref`, cùng `goal_version`, outcome/window/authorization và data maturity. `CLIENT_ONLY` có thể là false success, timeout/processing lag, wrong-event semantics hoặc invalid reference; `SERVER_ONLY` có thể do crash/offline/consent sau commit. Không auto xóa server receipts để ép counts bằng nhau.

### 10.6. Kiểm server conversion uniqueness

~~~sql
SELECT account_scope, goal_name, operation_ref,
       COUNT(DISTINCT conversion_id) AS conversions
FROM server_receipts
WHERE outcome_status = 'COMMITTED'
GROUP BY account_scope, goal_name, operation_ref
HAVING COUNT(DISTINCT conversion_id) > 1;
~~~

Với goal `report_confirmed`, hơn một conversion ID cho same authorized op có thể là bug ledger/producer. Với goal `first_account_created`, uniqueness khác, cần query theo `account_scope` và `goal_version`. Nếu joins làm clone rows của **same conversion ID**, đó là warehouse duplication chứ không phải server tạo nhiều business effects; phân biệt hai hiện tượng.

### 10.7. Kiểm attribution weights trên conversion hợp lệ

~~~sql
SELECT conversion_id, model_version,
       SUM(credit_weight) AS total_credit,
       COUNT(*) AS attribution_rows
FROM attribution_decisions
GROUP BY conversion_id, model_version
HAVING ABS(SUM(credit_weight) - 1.0) > 0.000001;
~~~

Nếu rule single-touch yêu cầu một row, thêm assertion `COUNT(*)=1`; multi-touch được phép nhiều rows nhưng tổng credit theo conversion=1. Nếu unknown source vẫn phải được phân loại, có thể có row `UNKNOWN` với weight 1 thay vì **bỏ conversion khỏi denominator**. SQL này chưa kiểm source hợp lệ trước conversion/window; cần join touchpoint record và rule version.

### 10.8. Tránh join fan-out làm doanh thu tăng gấp đôi

~~~text
Conversion C-17: one server ledger row.
Touchpoints: 3 eligible interactions.
Raw JOIN without aggregation: C-17 appears 3 rows.
Wrong: SUM(conversion_amount) over JOIN = 3 * actual revenue.
Correct: aggregate/allocate attribution first per conversion_id,
         then SUM(weight * verified_amount) as specified.
~~~

Nếu conversion có nhiều products/line items, cần định nghĩa uniqueness và grain thêm; **one fact row per conversion** hoặc allocated amount ở correct grain. Join raw server receipts với raw client events trên `user_id` không chỉ gây fan-out mà còn dễ gán wrong source vì user có nhiều sessions/campaigns.

### 10.9. Bảng minh họa reconciliation đầy đủ

Giả lập một cửa sổ dữ liệu đã đủ maturity, cùng goal và contract:

~~~text
Raw client callback delivery rows:              120
Distinct event_id after transport dedup:         108
Schema/owner-invalid distinct events:              6
Clean eligible client callbacks:                 102
  Matched valid server receipts by scoped op:      98
  Client-only, no verified server receipt:          4

Server committed distinct conversion receipts:  100
  Matched to clean client callbacks:               98
  Server-only, no clean client callback:            2

Raw duplicate delivery rows: 120 - 108 = 12
Count gap clean callbacks - receipts = 102 - 100 = 2
But 4 client-only and 2 server-only must be investigated separately.
~~~

**Quan trọng:** bảng này giả mỗi clean client callback tương ứng một scoped operation và join one-to-one sau dedup theo operation; production có thể nhiều client events cho một conversion và cần normalization khác. Sai nếu chỉ lấy `120 - 100 = 20` rồi kết luận “20 conversion ảo”. **12 duplicate deliveries**, **6 invalid events**, **4 client-only**, **2 server-only** là các hiện tượng khác nhau, cần evidence/owner riêng. Đừng cộng bốn bucket như các tập rời của cùng universe nếu chúng ở các tầng khác nhau.

### 10.10. Báo cáo sai nguồn theo conversion_id

~~~text
For each committed conversion:
  1. Identify eligible verified touches within configured window.
  2. Apply explicit attribution rule_version.
  3. Compare stored decision source/weights with recomputed result.
  4. Mark WRONG_SOURCE, MISSING_TOUCH, CONFLICT or MATCHED.
  5. Preserve audit log and report restatements when rule changes.
~~~

Không “sửa” wrong source bằng `UPDATE source='organic'` hàng loạt. Quản lý claim/provider/source và rule updates có thể ảnh hưởng ngân sách; cần cho biết **những conversion IDs nào** bị thay attribution, lý do và tỷ lệ unknown.

### 10.11. Một report cần provenance và hạn chế sai lệch

Mỗi kết quả SQL phải ghi `run_id`, schema/rule versions, UTC window, ingestion cutoff, consent-eligible populations, join keys/scopes, dedup logic, sources và số `UNKNOWN`. Không công bố conversion rate từ một query mà numerator dùng all users còn denominator chỉ opted-in users. Đặc biệt raw client event logs và server receipts có thể chứa liên kết nhạy cảm, nên chia sẻ **aggregate sanitized output** ngoài nhóm được cấp quyền.

## 11. Thiết kế test harness: fixture, capture log và assert qua các lớp

### 11.1. Một QA run phải tái hiện được

~~~text
Run ID: RUN-DEMO-42
Platform/device: Android A1/API 35 or iOS I1/OS 18 (one at a time)
App build: exact signed test artifact
Backend: isolated test tenant + deterministic server receipts
Clock: controlled where possible; UTC window recorded
Consent: explicit, approved test state
Actors: A/W-1, B/W-2; separate token scopes
Network: controlled online/offline/timeout/resume scenarios
Collector: debug/QA project or authorized event export
Expected: event sequence, IDs, server commits and attribution
Actual: sanitized logs from each layer
~~~

Không dùng production payment/customer data chỉ để test analytics. `Run ID` giúp cách ly các ca chạy đồng thời, không để events từ lần trước trộn vào lần sau. Nếu SDK không hỗ trợ test/debug project, có thể dùng fake sink/mocked collector trong integration tests và riêng một e2e có quyền theo policy.

### 11.2. Ghi “hành động thật” độc lập với logger

Nếu kiểm event thiếu chỉ bằng event logger, event không được tạo sẽ không để lại dấu nào. QA cần một **nguồn expected action riêng**: UI automation step log, test driver hành động hoặc business repository hook; ví dụ `ACTION-07: user tapped Save`, `DB-DRAFT-COMMIT-07`, `EVENT-ID e07`. Chỉ khi có independent action evidence mới phân biệt “user không làm” với “app quên bắn event”.

### 11.3. Harness theo từng tầng

~~~text
Action log  --assert trigger-->  Local event object
Local event --assert persistence--> Durable analytics queue
Queue       --assert send ID--> Collector raw
Collector   --assert dedup--> Clean analytics events
Business op --assert commit--> Server receipt ledger
Receipt     --assert 1 goal--> Canonical conversion
Conversion  --assert rule--> Attribution decision
~~~

Mỗi assertion có thể PASS/FAIL/NOT RUN riêng. **Một e2e test thành công không thay** unit test queue idempotency hay backend transaction uniqueness, nhưng có thể bắt cấu hình môi trường không giống giả định.

### 11.4. Đặt các test invariants bằng ngôn ngữ chặt chẽ

- **E1:** Mỗi eligible logical local save commit tạo **một** `draft_saved_locally` occurrence trong contract đã chọn; event retry giữ ID.
- **E2:** App `onClick Submit` tạo intent observation, không tạo `report_confirmed` khi thiếu verified server receipt.
- **E3:** Một `OP-17` commit chỉ sinh **một canonical server conversion** theo uniqueness rule.
- **E4:** Mọi `report_confirmed` canonical gắn đúng account/workspace/accepted timestamp.
- **E5:** A logout→B login không khiến event/operation A đổi actor thành B.
- **E6:** Consent denied/revoked không tạo delivery ngoài phạm vi được phép.
- **E7:** Attribution credit cho một conversion theo single-touch model bằng 1 hoặc source UNKNOWN theo rule; không tạo hai full credits.
- **E8:** TestFlight/internal test không được cộng vào báo cáo production nếu scope định nghĩa loại trừ.

E1 cần diễn giải theo reliability class: nếu event và DB commit không atomic, test có thể tìm khoảng crash làm thiếu event; muốn E1 là hard invariant phải có transactional local outbox hoặc server-derived log.

### 11.5. Unit → integration → device → warehouse

| Tầng | Công cụ/fixture phù hợp | Bắt lỗi gì |
| --- | --- | --- |
| Unit (Kotlin/Swift) | Fake clock, EventSink, repo stub | Wrong trigger/name, duplicate call, missing actor snapshot |
| Repository transaction | Test DB, forced crash between commit/events | Missing durable event / draft mismatch |
| Collector API integration | Synthetic IDs, timeout, schema negative cases | Duplicate delivery, partial reject, bad validation |
| Backend contract | Test tenant, idempotent OP and receipt | Wrong account, duplicate conversion |
| Android/iOS UI test | Espresso/Compose UI test, XCTest UI test | Lifecycle/recomposition/re-entry/loss of consent |
| Warehouse QA | SQL assertions/snapshot/reconciliation | Join fan-out, missing source, wrong denominator |
| Controlled end-to-end | Test builds + isolated backend + analytics project | Configuration drift, SDK delivery/lateness |

Đề cập tool không đồng nghĩa đã chạy tool; sau build/test thật phải lưu actual logs, thời điểm và kết quả.

### 11.6. Khớp expected sequence không đồng nghĩa cứng mọi thứ tự network

App offline có thể batch nhiều event và collector nhận khác thứ tự tạo. Test quan hệ nhân quả: `draft_saved` phải xảy ra sau durable commit theo application clock/hook; server conversion phải sau server commit; **không** require collector ingests A trước B nếu retry/batch đảo thứ tự. Dùng event timestamps có confidence, local seq/causal references và test policy để định nghĩa partial order.

### 11.7. Kiểm negative paths

~~~text
Given: signup input invalid.
When: user taps Submit.
Expected: signup_tapped and validation_failed may be emitted,
          but NO account_created server conversion.

Given: offline report pending with no server receipt.
When: app restarts.
Expected: draft preserved; NO report_confirmed canonical conversion.

Given: duplicate webhook for one verified purchase transaction.
When: collector receives both.
Expected: one transaction/entitlement effect, one canonical goal.
~~~

Nhiều lỗi đếm trùng phát sinh từ **nhánh không thành công**, không chỉ happy path.

### 11.8. Log test mà không tạo cửa sau cho production

Tắt hoặc giới hạn QA screen/log sink bằng **build/environment config có kiểm soát**, không mở debug endpoint cho user production, không dùng public deep link `?debug_analytics=true` để bypass consent. Server test environment có token scope riêng; mọi exported artifacts nên được scrub và áp retention. Khi cần kiểm production incident, dùng aggregate hoặc restricted trace có approval.

## 12. Phát hiện lỗi instrumentation từ lifecycle, retries, webhook và import

### 12.1. Dấu hiệu double fire trên Android

~~~text
User opens Reports once:
  Activity.onStart       -> screen_viewed (evt-301)
  Compose LaunchedEffect -> screen_viewed (evt-302)
Both have different IDs, same navigation exposure.
~~~

Dedup by `event_id` sẽ **không** sửa lỗi này. Chọn một owner; hoặc tạo `visibility_instance_ref` và assert mỗi instance có một screen view theo contract. Nếu user rời màn và quay lại, hai visits có thể hợp lệ tùy rule; không xóa tất cả second visits.

### 12.2. Dấu hiệu double fire trên iOS

`SwiftUI.onAppear` của container và detail cùng bắn `report_opened`; iPad split view làm cả hai active. Ghi `screen_id`/route, event owner và test size-class. Nếu iOS SDK auto screen measurement đồng thời manual, tách event sources hoặc disable duplicate path. Một người dùng mở lại app sau sleep có thể là session mới hợp lệ, cần dùng session contract thay vì hardcoded `once`.

### 12.3. SDK collector “at least once”

Network timeout sau ACK tạo duplicate raw rows cùng ID; raw count tăng, clean distinct count không tăng. Đây là **delivery semantics** có thể chấp nhận. Nếu cùng ID có two conflicting payloads (actor/source/time khác), collector phải quarantine/log integrity issue, không tùy tiện chọn bản mới nhất để đổi owner.

### 12.4. Business command retry và duplicate server effect

`POST /reports` timeout rồi client gửi lại với **same `OP-17`**; backend unique ledger trả same `REC-17`. Nếu code tạo `OP-18` cho retry, hai business reports có thể xuất hiện; chỉ dedup analytics sẽ che conversion inflation mà **không sửa duplicate data**. Ưu tiên business operation idempotency, QA `reports committed per logical command`.

### 12.5. Webhook redelivery

Store billing/webhook providers có thể gửi event nhiều lần hoặc out-of-order. Dedup bằng provider event ID cho delivery **và** unique transaction identity cho business effect; kiểm signature/authorization, lifecycle status (pending, purchased, refunded, renewed). Không dùng webhook event count trực tiếp là số khách hàng mới.

### 12.6. CRM/import backfill và đối số marketing

Một account được import lại từ CRM có thể bị tính như signup mới nếu job bắn `account_created` cho mọi row `UPSERT`. Thêm `origin=import`/server transaction semantics, idempotency key, `created_at` ban đầu và goal eligibility; không tự biến row được cập nhật thành new account. Khi import backfill, ghi `as_of/source`, không đẩy events cũ vào conversion hôm nay.

### 12.7. Screen view vs component impression

UI có bottom sheet/modal/banner được mount nhiều lần; nếu metric cần **impression khi đủ điều kiện visible**, phải define visibility threshold/dwell time hoặc platform observer. Một `Composable recomposed` không có nghĩa quảng cáo được user nhìn, và một `onAppear` từ offscreen view không bảo đảm exposure. Không bịa một tiêu chuẩn impression toàn ngành; contract của tính năng quyết định.

### 12.8. Kỹ thuật root-cause khi counts tăng bất ngờ

1. So raw deliveries/distinct event IDs để phát hiện **transport retries**.
2. So distinct IDs với **logical action/route/operation IDs** để phát hiện double fire.
3. So server receipts/canonical conversion IDs để phát hiện business duplication.
4. So attribution decisions với verified touches/rules để phát hiện **source inflation**.
5. Tách build/platform/flag/SDK upgrade/timeline, không suy “marketing campaign hiệu quả” từ total tăng.

### 12.9. Khi thiếu event

Đặt câu hỏi event chưa tạo, queue chưa persist, bị policy suppress, queue TTL/full, crash, collector reject, schema rename, ingest lag hay warehouse join filter. Từng nguyên nhân có owner sửa khác nhau. Không bật toàn bộ SDK debug production hoặc gửi PII để “tìm event mất”.

### 12.10. Tối ưu event count không phải tối ưu sản phẩm

Nếu team sửa analytics để có nhiều `report_confirmed` mà backend vẫn 100 receipts, activation thật **không tăng**. Đo success của instrumentation bằng coverage/consistency, không tăng count vô hạn. Một sản phẩm có giảm `screen_viewed` do người dùng thao tác ít bước hơn có thể **tốt hơn**, không nhất thiết engagement xấu.

## 13. Funnel, tỷ lệ chuyển đổi và đối chiếu nguồn theo population

### 13.1. Định nghĩa funnel đúng thứ tự và đúng cohort

~~~text
Eligible visitors
    -> Signup started
    -> Verified account created (server)
    -> First draft saved locally (client)
    -> First report confirmed (server)
~~~

Mỗi tầng có **đơn vị đếm/nguồn** có thể khác; khi tính user conversion funnel, nên chuyển các events thành **distinct eligible actor cohorts**, một account unique theo mapping hợp lệ, chứ không chia raw `report_confirmed events` cho raw `signup taps`. Client events chỉ hiện ở người consent phù hợp; nếu coverage khác, phải ghi hạn chế so sánh.

### 13.2. Một cohort giả đầy đủ

Giả định `200` người quan sát đủ điều kiện, consent/identity coverage đầy đủ cho bài học, mọi người thuộc một cohort và không có duplicate:

| Bước | Distinct eligible actors |
| --- | ---: |
| Landing/opened app | 200 |
| Started signup | 120 |
| Server verified account created | 100 |
| Durable first draft saved | 80 |
| First server-confirmed report | 60 |

Tính `signup-start/view = 120/200 = 60%`, `account-created/signup-start = 100/120 ≈ 83,33%`, `draft/account = 80/100=80%`, `confirmed/draft=60/80=75%`, `confirmed/entry=60/200=30%`. **Nếu những người ở mỗi hàng không thực sự lồng nhau**, phép chia chỉ là tỷ lệ counts chứ không phải transition conversion; phải join individual cohort journey và ordering.

### 13.3. Conversion rate nên gắn user hoặc operation

`first_report_confirmed_users / signed_up_users` trả lời tỷ lệ users activate; `confirmed_report_operations / eligible_submit_operations` trả lời reliability của sync. Một user gửi 10 reports có thể tạo 10 operations nhưng vẫn **một activated user**. Nếu dùng raw event rows, người hoạt động nhiều sẽ được weighting khác.

### 13.4. Conversion source aggregation phải giữ unknown

Ví dụ **100 distinct server conversions** sau attribution:

| Nguồn kết quả theo `attr-v4` | Verified conversions |
| --- | ---: |
| Partner referral | 50 |
| Campaign email | 30 |
| Organic (đủ định nghĩa) | 15 |
| Unknown/unattributed | 5 |
| **Tổng** | **100** |

Không xóa 5 unknown rồi công bố partner referral chiếm `50/95=52,63%` như tỷ trọng **trên toàn bộ conversions**; tỷ trọng trên tổng phải là `50/100=50%`. Có thể báo **50/95≈52,63% of attributed conversions**, nhưng phải ghi rõ denominator và missingness.

### 13.5. Một conversion có thể có nhiều touchpoints

Nếu `C-17` có 3 touchpoints hợp lệ, single-touch model chọn một source hoặc unknown; multi-touch phân 1 credit. **Không** `COUNT(*)` sau join touches như ba paying customers. Hai báo cáo “raw touches by campaign” và “converted credits by campaign” phải có tên khác nhau.

### 13.6. Cohort theo acquisition source so với recent campaign

Growth team có thể hỏi “người có first-source referral giữ chân bao lâu?” khác “campaign email vừa tạo bao nhiêu last-touch conversions?”. Cần lưu `first_known_source`, `conversion_attributed_source`, `model_version` như các trường khác nghĩa. Một last-touch change không làm thay đổi lịch sử acquisition first touch nếu policy định nghĩa immutable.

### 13.7. Mobile attribution và backend authorization độc lập

Một referral token có thể chứng minh invite attribution nhưng không cho phép account B xem report A. Store referrer/campaign click không phải user authentication, không được dùng để cấp quyền workspace hoặc entitlement. Chuyển đổi server phải được xác thực bằng session/tenant/transaction phù hợp.

### 13.8. Biến động do đổi instrumentation

Nếu ngày 01/03 chuyển `screen_viewed` từ `onStart` sang navigation observer, số views giảm dù users giữ nguyên. Báo **metric-definition change**, tạo overlap validation window, so server conversions và affected client funnel stages; đừng gọi ngay là conversion rate tăng do UX vì denominator bị sửa.

### 13.9. Tránh so Android với iOS khi coverage khác

Android logging mặc định on (trong phạm vi consent), iOS nhiều users không cho measurement per-user, hoặc TestFlight lẫn production — tổng event counts không tương thích. Chỉ so matched populations và metric definition, hoặc trình bày riêng coverage và server outcomes. Một “iOS conversion tốt hơn 2x” chỉ đáng tin khi identity stitching, eligibility, attribution và data privacy constraints được xét.

### 13.10. Tóm tắt funnel report QA

~~~text
Funnel definition version: funnel-v2
Window and timezone: UTC [start, end)
Population/eligibility: observed consent-eligible actors
Identity mapping and multi-account rules:
Events per step and actual distinct-actor counts:
Server-source conversion totals and late-arrival cutoff:
Client missing/duplicate event IDs:
Attribution rule and unknown/unverified touchpoint share:
Actual vs expected, severity and remediation owner:
~~~

## 14. Quyền riêng tư và bảo vệ dữ liệu khi xác minh tăng trưởng

### 14.1. QA log vẫn là hoạt động xử lý dữ liệu

Event logs có thể lộ account IDs, URL campaign chứa token, vị trí, report title, purchase metadata hoặc cross-device identifiers. Trước khi bật instrumentation hoặc xuất events từ collector, kiểm chính sách quyền riêng tư, Apple App Privacy, Google Play Data safety, ATT nếu tracking thuộc phạm vi, SDK vendor processing/retention và consent áp dụng. Không vì “chỉ QA” mà đưa dữ liệu người dùng thật lên một log công khai.

### 14.2. Thiết kế theo data minimization

| Câu hỏi QA | Trường thường đủ | Không cần/không được log mặc định |
| --- | --- | --- |
| Event bị double fire? | `event_id, route_instance_ref, trigger_source` | Email, tên người, nội dung report |
| Queue offline có gửi lại? | `event_id, attempt_no, queue_status` | Access token, raw request body |
| Conversion server có thật? | Restricted `conversion_ref, op_ref, outcome` | Payment credentials, ảnh khách hàng |
| Attribution sai campaign? | `rule_version, approved_source, touch_ref` | Full redirect URL chứa secrets |
| A/B bị lẫn account? | Synthetic actor A/B, ownership assertion | Production account emails |
| Fallback khi không consent? | `consent_bucket` aggregate trong khuôn khổ được phép | Device fingerprint cưỡng ép đo |

Ngay cả `pseudonymous actor_ref` nếu join được với backend account có thể vẫn là personal data. Ở dashboard chia sẻ rộng nên dùng totals/buckets với ngưỡng privacy-safe, lưu mapping chi tiết chỉ trong hệ thống có quyền.

### 14.3. Consent denial không phải instrumentation defect

Nếu event tracking của một user bị tắt hợp lệ, **expected client analytics events = 0** trong phạm vi đó; server vẫn có thể xử lý business account/report vì chức năng cần thiết theo policy. Không làm “QA pass” bằng cách vô hiệu consent gate hoặc giữ pending analytics sau revoke trái phạm vi. Khi báo conversion growth, phải nêu consent coverage và source limitations, không âm thầm điền dữ liệu người từ chối.

### 14.4. iOS ATT và Apple attribution signals

ATT áp dụng theo định nghĩa tracking của Apple; không phải mọi first-party analytics event đều tự là tracking, và có analytics không đồng nghĩa có quyền tạo per-user cross-app attribution. SKAdNetwork/AdAttributionKit và reporting có thể có aggregate/delayed/privacy-preserving outputs. Không xây bộ test đòi IDFA từ người không cấp quyền hoặc ép nối conversions per-user khi platform không cung cấp. Kiểm requirements SDK/OS hiện hành cho ứng dụng thật.

### 14.5. Android install referrer và campaign fraud

Referrer/campaign params phải qua validation và trust classification; source string do URL/client tự gửi có thể spoof. Không coi Play Install Referrer hoặc một referrer callback là quyền truy cập account; chỉ dùng theo source/data policy. Với campaign paid acquisition, kiểm signed provider/ad network signals hoặc evidence phù hợp, không fake paid source bằng query `utm_medium=cpc` tự tạo.

### 14.6. Account deletion/identity unlink

Khi user yêu cầu xóa account hoặc consent revocation theo policy, xử lý joinable logs, identifier mapping, vendors và retention appropriately; không giữ “anonymous tracking identity” gắn vĩnh viễn với người để duy trì funnel. Aggregates được giữ hay xóa phụ thuộc loại dữ liệu/chính sách/pháp luật, không suy mặc định. Tests phải bao gồm `pending queue + logout/deletion`.

### 14.7. Secure debug mode

`DebugView`/SDK debugging tools có thể hiển thị event details theo quy tắc SDK. Trước khi chụp ảnh gửi ticket, scrub IDs/names và use test tenant. Không bật log level verbose trong app production vô thời hạn; đánh dấu test events `environment=test` và hạn chế quyền đọc. Không tạo public endpoint cho phép bật debug và đọc raw analytics theo user ID.

### 14.8. Retention và anti-fraud cần cân bằng

Fraud investigations có thể cần giữ evidence lịch sử, nhưng không có nghĩa thu mọi raw device signals mãi. Đặt retention/access purpose, approved fraud signals và escalation process. **Không reverse engineer user identity** từ rare-device + region + time chỉ để “chốt attribution” khi không có quyền.

### 14.9. Privacy-safe attribution và unknown bucket

Một conversion xác minh từ server nhưng không có touchpoint hợp lệ vì privacy restrictions vẫn được đếm trong **server conversions**, với `attribution=UNKNOWN`. Không bỏ khỏi mẫu số để có tỷ trọng campaign đẹp. Nếu campaign reporting có modeled/aggregated estimates, phân biệt `OBSERVED`, `MODELED` và `VERIFIED_SERVER`; không hòa tất cả vào một integer count rồi giả là từng người được kiểm chứng.

### 14.10. Sự cố rò dữ liệu trong analytics

Nếu `event.properties` chứa token, full UTM URL với signed auth code, precise GPS hoặc email, dừng export/chia sẻ, điều tra scope, revoke credentials nếu cần, sửa whitelist/redaction, xử lý vendor retention theo policy. **Không xóa log bất chấp quy trình forensic** khi đã có incident; bảo tồn tối thiểu có kiểm soát rồi remediation. Event count tăng không được ưu tiên hơn dữ liệu người dùng.

## 15. Monitoring chất lượng sự kiện và release gate

### 15.1. Theo dõi event quality, không chỉ conversion volume

| SLI nội bộ | Tử số / mẫu số | Điều kiện diễn giải |
| --- | --- | --- |
| Valid schema rate | Distinct valid event IDs / distinct eligible observed event IDs | Cùng collector/time window |
| Event delivery completeness (QA) | Expected eligible IDs accepted within horizon / QA expected IDs | Có independent QA fixture log |
| Duplicate raw delivery share | Repeated transport rows / raw delivery rows | Không tự là duplicate conversion |
| Wrong-owner rate | Owner violations / owner-bound test events | P0 nếu tạo rò dữ liệu thực |
| Server conversion uniqueness | Unique committed goal IDs vs duplicate records/effects | Tùy goal key và ledger |
| Attribution coverage | Conversions có verified eligible source / all relevant verified conversions | UNKNOWN phải còn trong mẫu số |
| Attribution accuracy (audit) | Decisions khớp rule khi replay / decisions reviewed | Cần stable touchpoints/rule versions |
| Pipeline latency | Received/cleaned/attributed lag quantiles | Event vs ingestion time |

Mọi SLI cần window, sampling, trust boundary và error status. Không có một “event health score” làm bằng chứng mọi loại sự kiện đúng.

### 15.2. Ngưỡng cảnh báo minh họa, không phải policy nền tảng

Ví dụ nhóm FieldNotes có thể chọn ngưỡng nội bộ: `duplicate clean IDs > 0`, `wrong-owner verified > 0`, `server conversion duplicates > 0`, `schema invalid share > 0.5%` với sample đủ và `ingestion p95 lag > 20m` theo pipeline SLO. Đây là **ví dụ policy** không phải ngưỡng Apple/Google. Data/privacy breach một người cũng phải xử lý nghiêm trọng; sample thấp ở một lỗi nhẹ cần confidence và tái hiện trước khi dừng tất cả production.

### 15.3. Khi analytics reporting rơi về zero

Nếu user activities và backend conversions vẫn có nhưng clean events về 0, đừng lập tức tuyên bố “không còn active users”; có thể SDK init fail, consent config thay, ingest schema reject, batch stuck hoặc dashboard filter sai. Tạo **data-pipeline incident**, so server ledgers và app health, đánh dashboard `DATA_DEGRADED` thay vì coi 0 là kết quả thực.

### 15.4. Lỗi conversion inflation quan trọng hơn raw event volume

Một server report ledger có 100 unique receipts, marketing dashboard báo 120 `verified reports` từ raw client callbacks: đây là **metric integrity incident** cho quyết định tăng trưởng, phải ngừng quyết định ngân sách dựa dashboard cho tới khi phân loại. Không tự xóa 20 rows nếu chúng bao gồm 12 transport retries, 6 invalid và các mismatches khác; điều tra theo keyed reconciliation.

### 15.5. Release gate đo lường

~~~text
GATE 1: event contracts reviewed and versioned.
GATE 2: Android/iOS trigger/lifecycle tests have actual logs.
GATE 3: offline/retry/account/consent tests meet safety invariants.
GATE 4: server outcome ledger is idempotent and queryable.
GATE 5: reconciliation run identifies explained mismatches.
GATE 6: attribution rules/sources audited, UNKNOWN handled.
GATE 7: privacy/security approval and data retention in place.
GATE 8: monitoring owner, alert/runbook and release decision recorded.
~~~

Nếu backend ACL fail hoặc analytics leaks token, **NO-GO/contain** bất kể conversion dashboard đẹp. Nếu event `screen_viewed` thiếu trên một rare navigation path, severity có thể thấp hơn, nhưng phải có owner và data quality caveat. Một metadata-only analytics fix đôi khi không cần app release, nhưng trigger/binary code change cần Android/iOS testing.

### 15.6. Khi nào hotfix analytics và khi nào sửa server?

- **Client double fire:** sửa event owner/lifecycle, cập nhật app; có thể warehouse dedup/backfill **có audit** tạm thời.
- **Collector retries:** sửa idempotent ingestion/schema/ack protocol; app không nên tạo event ID mới khi retry.
- **Conversion duplicated in server ledger:** sửa unique constraints/transaction/idempotency, hỗ trợ dữ liệu đã tạo, không chỉ query.
- **Wrong attribution:** sửa touch validation/rule version/replay và công bố restatement; không cần sửa UI nếu nguồn campaign ở backend.
- **Client account ownership violation:** sửa app queue snapshot/identity và backend ACL, privacy incident nếu đã lộ.

Không đồng nhất mọi bất thường analytics với “SDK bug”.

### 15.7. Bản tin data-quality theo release

~~~text
Release ID/platform/build/environment:
Event contract/schema version:
UTC event window, ingestion cutoff, as-of:
Independent QA expected actions and event IDs:
Raw deliveries / distinct IDs / invalid / clean:
Server committed receipts and unmatched client/server keys:
Attribution model version and source split including UNKNOWN:
Consent/identity/coverage limitations:
Issue severity, root-cause confidence, remediation owner:
Status: GO / LIMITED GO / NO-GO / DATA_DEGRADED:
~~~

Đây là bản tin **đủ chứng cứ**; một câu “analytics integration đã pass” không có log IDs/source reconciliation chưa thể chứng minh thiếu/trùng/sai nguồn đã được kiểm.

## 16. Ma trận 80 ca GQ01–GQ80: bắt event thiếu, đếm trùng và gán sai nguồn

**GQ01–GQ80 là các ca kiểm thử dự kiến, chưa được chạy.** Từng ca độc lập với fixtures được reset; khi kiểm thật, ghi `run_id, platform/build, actor/consent, event contract, triggered action, local/collector event IDs, server receipt, attribution rule, UTC window, Expected, Actual, status`. `PASS` chỉ sau có evidence; `NOT RUN` nếu mới viết kịch bản, `N/A` với lý do cho feature không có.

### 16.1. GQ01–GQ10 — trigger và event contract

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **GQ01** | Bấm Lưu nháp, local DB transaction commit. | Một `draft_saved_locally` occurrence theo contract. |
| **GQ02** | Bấm Lưu nhưng local DB rollback. | Không phát event “đã lưu thành công”; có thể log failed attempt khác tên. |
| **GQ03** | Bấm Submit nhưng validation fail. | Intent/validation failure đúng loại; không có server conversion. |
| **GQ04** | Bấm Submit rồi server timeout không biết commit. | Không tự phát canonical `report_confirmed`. |
| **GQ05** | Cùng event retry network hai lần. | Giữ same `event_id`; clean warehouse một row. |
| **GQ06** | Hai taps thật khác nhau trong một giây. | Hai intent occurrences, có thể một unique business operation. |
| **GQ07** | Event thiếu `schema_version` required. | Quarantine/reject có lý do, không im lặng thành valid. |
| **GQ08** | Old app build gửi event schema v2 khi collector v3. | Backward mapping hoặc explicit compatibility handling. |
| **GQ09** | Manual và auto screen tracking cùng bắn. | Detect double fire qua route/trigger owner, không chỉ event ID. |
| **GQ10** | Event properties chứa raw report title. | Privacy lint/rejection, không gửi nội dung khách hàng. |

### 16.2. GQ11–GQ20 — Android/iOS lifecycle và UI

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **GQ11** | Android rotate khiến Activity recreation. | Không count thêm screen visit nếu contract không xem đó là exposure mới. |
| **GQ12** | Compose recompose vì state update. | Không sinh `screen_viewed` mỗi recomposition. |
| **GQ13** | Android back stack quay lại màn sau user navigation. | Screen view đúng rule re-entry, không global once flag. |
| **GQ14** | Fragment và navigation observer cùng track Reports. | Một designated owner; không double fire. |
| **GQ15** | iOS SwiftUI `onAppear` chạy khi tab active lại. | Phân biệt exposure thực theo session/route rules. |
| **GQ16** | iPad có hai scene/windows active. | Session/scene semantics rõ, không cộng tùy tiện. |
| **GQ17** | UIKit parent và detail đều log cùng business event. | Event owner/route ID tách chính xác. |
| **GQ18** | iOS app background rồi foreground. | `foregrounded` không tự bằng `new_install`. |
| **GQ19** | SDK auto-track `app_opened` và app code manual. | Phát hiện duplicate instrumentation, chọn một source. |
| **GQ20** | App switch từ A sang B khi UI observer đang giữ A state. | Snapshot actor và kiểm callback lifecycle, không gán event A cho B. |

### 16.3. GQ21–GQ30 — offline queue, batch và ingestion

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **GQ21** | Device offline, event được tạo. | Persist allowed event, status QUEUED, không báo received. |
| **GQ22** | App bị OS kill trước lần flush. | Durable event còn theo design/consent, ID không đổi. |
| **GQ23** | Collector commit nhưng ACK mất. | Retry same ID, raw may duplicate, clean dedup. |
| **GQ24** | Batch 3 events, chỉ 2 accepted. | Theo dõi partial result, retry/reject item thứ ba đúng category. |
| **GQ25** | Collector trả reject vĩnh viễn vì invalid schema. | Quarantine/alert, không retry vô hạn. |
| **GQ26** | Queue đạt retention TTL. | Policy-defined purge + aggregate drop reason, không xóa nháp. |
| **GQ27** | Consent bị thu hồi khi event đang pending. | Suppress/delete theo policy, không upload trái quyền. |
| **GQ28** | Event occurred trước nửa đêm, ingest sau nửa đêm. | Gắn event-time đúng, report lag/window rõ. |
| **GQ29** | Client clock chạy nhanh hơn server một ngày. | Clock confidence/anomaly, không tin paid touch time. |
| **GQ30** | Event gửi từ build cũ sau khi app đã update. | Giữ build-at-event, không gán current build mới. |

### 16.4. GQ31–GQ40 — server conversion ledger và logic

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **GQ31** | `OP-17` retry 3 HTTP attempts. | Một verified business commit/receipt và canonical conversion. |
| **GQ32** | Same `OP-17` tạo 3 reports vì thiếu unique constraint. | Business idempotency FAIL dù analytics đã dedup. |
| **GQ33** | Server commit thành công nhưng event publisher crash. | Transactional outbox/CDC recover, no silent permanent loss. |
| **GQ34** | Outbox publisher deliver same conversion twice. | Consumer dedup by conversion/stable event ID. |
| **GQ35** | Client reports `report_confirmed`, server không có receipt. | Client-only anomaly, không count verified conversion. |
| **GQ36** | Server có receipt nhưng client bị kill trước callback. | Server-only vẫn count canonical conversion; client missing điều tra. |
| **GQ37** | User B gửi operation `OP-17` thuộc A bằng B token. | Backend ACL deny; không được ghi conversion của A/B. |
| **GQ38** | `account_created` từ job import lại row cũ. | Không count signup mới khi không có actual creation. |
| **GQ39** | Store purchase sandbox webhook bị gửi lặp. | Không count revenue production hoặc double entitlement. |
| **GQ40** | Verified purchase được refund/revoked. | Outcome correction theo goal/net policy, audit history. |

### 16.5. GQ41–GQ50 — đối soát SQL và mẫu số

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **GQ41** | 120 raw deliveries, 108 unique IDs. | 12 repeated rows, chưa phải 12 fake conversions. |
| **GQ42** | 108 IDs có 6 invalid. | 102 clean eligible callbacks. |
| **GQ43** | 102 clean callbacks có 98 matched receipts. | 4 client-only cần phân loại. |
| **GQ44** | Server có 100 receipts, 98 matched callbacks. | 2 server-only, không tự hủy conversions. |
| **GQ45** | So raw 120 với server 100. | Gap 20 không được gọi “20 inflated conversions” nếu chưa decompose. |
| **GQ46** | Clean warehouse có same event ID hai rows. | Dedup/join QA FAIL. |
| **GQ47** | Two different event IDs cho cùng một route exposure. | Detect logical double fire qua action/route instance. |
| **GQ48** | Một conversion join với 3 touches rồi SUM revenue. | Fan-out; aggregate/allocate by conversion grain. |
| **GQ49** | User có nhiều sessions được cộng như nhiều unique accounts. | Distinct actors/accounts theo goal and scope. |
| **GQ50** | Anonymous + registered profile cùng user bị cộng hai. | Consent-appropriate identity stitching/known limits. |

### 16.6. GQ51–GQ60 — attribution, nguồn paid và conversion window

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **GQ51** | First verified referral day 1, valid email click day 4, conversion day 5. | First-touch referral; last-touch email theo rule; ghi version. |
| **GQ52** | UTM paid tự chèn từ URL không verified. | Không tự ghi paid conversion; unverified/UNKNOWN. |
| **GQ53** | Touchpoint xảy ra sau server conversion. | Loại khỏi lookback attribution đó. |
| **GQ54** | Touchpoint hợp lệ ngoài 7-day fixture window. | Không được credit theo `attr-v4`. |
| **GQ55** | Một conversion có 3 touchpoints và last-touch model. | Chỉ một full credit theo rule, không 3 conversions. |
| **GQ56** | Multi-touch weights 0,5 + 0,3 + 0,2. | SUM weight=1; count verified conversion=1. |
| **GQ57** | Multi-touch weights 0,6 + 0,6. | Invariant FAIL, total credit 1,2. |
| **GQ58** | Verified conversion thiếu touchpoint do privacy. | UNKNOWN, không tự gán organic hoặc xóa denominator. |
| **GQ59** | User mở deep link sau khi đã cài từ Store. | Deep-link engagement không tự đổi install source. |
| **GQ60** | Referral thuộc account A nhưng conversion thuộc B. | Owner/tenant-scope check trước source credit. |

### 16.7. GQ61–GQ70 — consent, security và môi trường

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **GQ61** | User từ chối event analytics thuộc consent gate. | Không gửi event trái policy; missing hợp lệ. |
| **GQ62** | Consent bị revoke khi batch đang gửi. | Tuân xử lý revoke/in-flight theo policy, không giữ lại tùy tiện. |
| **GQ63** | Analytics event chứa access token trong URL. | Privacy/security FAIL; redaction, containment. |
| **GQ64** | Event properties chứa precise GPS của user. | Không log mặc định; privacy review/minimization. |
| **GQ65** | TestFlight events lẫn production dashboard. | Tách environment/channels và trusted test accounts. |
| **GQ66** | Android internal license tester purchase bị tính paid revenue. | Invalid source, exclude sandbox/test transactions. |
| **GQ67** | User logout A rồi queue cũ upload dưới B. | Ownership/cross-account FAIL, giữ snapshot đúng. |
| **GQ68** | Account deleted nhưng mapping user pseudonym vẫn truy được vô hạn. | Retention/deletion/vendor review theo policy. |
| **GQ69** | Provider gửi modeled attribution nhưng dashboard gắn VERIFIED_PER_USER. | Source confidence mislabel, tách estimated/observed. |
| **GQ70** | Rare tenant/day/device slice có một user và report công khai. | Coarsen/suppress, restricted audit khi cần. |

### 16.8. GQ71–GQ80 — monitoring và release decision

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **GQ71** | Clean event stream về zero nhưng server conversions vẫn tăng. | DATA_DEGRADED, kiểm collector/SDK/consent, không suy 0 users. |
| **GQ72** | Dashboard chuyển `event_id` dedup sang raw count. | Metric definition change, annotate trend/alerts. |
| **GQ73** | Source UNKNOWN 5/100 verified conversions. | Report 5% unknown, không xóa để tô đẹp attribution. |
| **GQ74** | Referral 50/100 verified conversions. | 50% of all, không nói 52,63% unless among 95 attributed. |
| **GQ75** | Funnel 200→120→100→80→60 distinct nested actors. | Step ratios 60%, 83,33%, 80%, 75%; entry→confirmed 30%. |
| **GQ76** | Server reports only one receipt, client reports 10 taps. | Một business conversion theo goal, 10 intent events. |
| **GQ77** | New app build emits success before backend confirm. | Conversion correctness FAIL, gate NO-GO until fixed. |
| **GQ78** | Data pipeline event log retains full PII for broad access. | Privacy blocker và least privilege remediation. |
| **GQ79** | Warehouse query has `COUNT(*)` after 1-to-many touches join. | Revenue/conversion fan-out, sửa grain. |
| **GQ80** | Bảng 80 ca chỉ có Expected chưa có Actual hoặc log ID. | Status NOT RUN, không tự khẳng định analytics PASS. |

### 16.9. Template độc lập cho GQ23

~~~text
Case: GQ23
Fixture: QA run isolated, actor A, consent allowed
Action: send evt-demo-1001; collector persists; first ACK dropped
Expected:
  transport attempts = 2;
  both carry identical event_id and payload;
  raw deliveries may be 2;
  analytics_clean unique event_id count = 1;
  no server business conversion implied by this test.
Actual: [record after authorized execution]
Evidence: redacted client queue/collector/warehouse IDs
Status: PASS / FAIL / NOT RUN
~~~

### 16.10. Tại sao không tự chấm “80 PASS”?

80 mô tả expected behavior là **80 kế hoạch**, không phải 80 executions. Đối với mỗi case, backend/test analytics project/device đúng build phải cung cấp actual logs/identifiers và test timestamps. Nếu feature IAP không có, ghi N/A cho GQ39/66 với lý do; nếu deep link/attribution SDK không tích hợp, ghi N/A/NOT RUN tùy yêu cầu sản phẩm. Nếu chưa có quyền nhìn server ledger, không chép client success event thành backend PASS.

## 17. Bài thực hành FieldNotes A–M: kiểm thử dữ liệu tăng trưởng end-to-end

### 17.1. Fixture chung và nguyên tắc không cộng các ca độc lập

Ứng dụng giả **FieldNotes** có Android `com.example.fieldnotes` bản `A1 versionCode 270101` và iOS `com.example.fieldnotes.ios` bản `I1 2.7.1 (build 128)`. Người dùng tạo báo cáo, lưu nháp offline và gửi lên workspace. Analytics dùng contract `schema v3`; business backend có transaction ledger và idempotent operation IDs. **Không có ứng dụng, người dùng hoặc dữ liệu sản phẩm thật nào trong bài.**

| Thành phần | Dữ liệu giả | Ranh giới |
| --- | --- | --- |
| Account A | `A`, workspace `W-1` | Quyền tạo `R-101`, sở hữu `D-17` |
| Account B | `B`, workspace `W-2` | Quyền `R-202`, **không** đọc `R-101` |
| Local draft | `D-17 revision 5` | Local saved ≠ server confirmed |
| Business op | `OP-17` | Retry cùng ID, không tạo OP mới nếu timeout |
| Server receipt | `REC-17` | Chỉ sau backend commit/verified acceptance |
| Event ID | `evt-` + số fixture | Một event occurrence, retry ID không đổi |
| Acquisition sources | `partner_referral`, `spring_email`, `organic`, `UNKNOWN` | Theo model version và touch provenance |
| Attribution rule | `attr-v4` last eligible touch, lookback 7 ngày | **Giả định học tập**, không mặc định của mọi app |
| Consent | Allowed trừ ca nêu khác | Không cho phép by-pass privacy thực |
| Environment | Isolated QA, không phải production | Không dùng đơn hàng/ảnh/token thật |

**Các phần A–M là bài toán độc lập**, reset actor/event/receipt/consent, ngày và số đếm theo chính phần đó. Chỉ cộng dữ liệu khi một phần chỉ rõ các rows nằm trong **một universe**. Không được chuyển `REC-17` từ ca có server success sang ca khác giả định offline. Những phần yêu cầu quyết định release chỉ là diễn tập, không thực hiện thao tác trên Store/backend thật.

### 17.2. Phần A — Phân loại event nào là conversion

Các sự kiện **độc lập**:

~~~text
A1: User taps "Save", but local database write throws an error.
A2: Local draft D-17 rev5 is committed successfully.
A3: User taps "Sync", then network is unavailable.
A4: Server commits OP-17 and records verified REC-17.
A5: User opens paywall, then dismisses it without purchase.
~~~

Hãy chọn event đúng cho từng tình huống, cho biết tình huống nào được tính `first_report_confirmed` nếu chưa từng có report, tình huống nào chỉ là intent/local progress và vì sao không thể coi `paywall_viewed` là purchase.

### 17.3. Phần B — Android double screen view

Một lần điều hướng đến Reports trong app Android A1:

~~~text
Navigation entry routeInstance=nav-71.
Activity.onStart emits screen_viewed: evt-201.
Reports composable LaunchedEffect emits screen_viewed: evt-202.
Both have same screen_id=reports and routeInstance=nav-71.
No actual second visit happened.
~~~

Yêu cầu: dedup bằng `event_id` có bắt trùng không? Đề xuất chủ thể phát event duy nhất, chỉ ra khi user thật sự rời Reports rồi quay lại thì có thể tạo event mới như thế nào.

### 17.4. Phần C — iOS tab/scene và identity

Trên iPad chạy I1, một user mở Reports một lần, `onAppear` được gọi thêm hai lần khi layout/scene thay đổi; không có user-initiated navigation mới. Sau đó A logout và B login. QA đo `screen_viewed` ba lần, còn event queued của A được upload dưới B. Hãy tách **double fire** và **wrong-owner**, nêu invariant về event-time actor snapshot/consent và cách viết XCTest/UI test có fake EventSink.

### 17.5. Phần D — Queue offline gửi trùng đường vận chuyển

Trong một run QA độc lập:

~~~text
Eligible event IDs created and persisted: 8.
Raw collector delivery rows after reconnect: 11.
Distinct collector event IDs: 8.
Schema-invalid distinct IDs: 1.
Clean valid distinct IDs: 7.
All 8 expected events were eligible under the test consent fixture.
~~~

Tính repeated delivery rows, tỷ lệ unique IDs đã đến collector, tỷ lệ valid trong distinct events và số invalid. Có thể gọi 3 repeated rows là 3 business conversions trùng không?

### 17.6. Phần E — Đối soát 120 raw callbacks với 100 receipts

Fixture E là riêng biệt:

~~~text
Raw callback delivery rows: 120.
Distinct event IDs: 108.
Invalid distinct event IDs: 6.
Clean callbacks: 102.
Clean callbacks with matching server receipts: 98.
Server committed distinct receipts: 100.
Assume one clean callback per scoped business operation.
~~~

Tính **raw repeated rows**, `client-only`, `server-only`, `clean-client minus server gap`; giải thích vì sao `120-100=20` chưa phải 20 chuyển đổi giả. Nêu hành động cho từng bucket thay vì xóa ledger.

### 17.7. Phần F — Funnel đúng mẫu số

Một tập **200 distinct eligible actors**, identity mapping và measurement coverage hoàn chỉnh; các nhóm theo thứ tự **lồng nhau**:

~~~text
App opened:                  200
Signup started:              120
Account created by server:   100
First durable draft saved:    80
First report confirmed:       60
~~~

Tính bốn tỷ lệ chuyển bước, tỷ lệ entry→confirmed, và giải thích vì sao `report_submitted_tapped` thay `server_confirmed` sẽ thay mục tiêu đo. Nếu chỉ có raw event rows thay vì distinct actors thì cần gì trước phép chia?

### 17.8. Phần G — Chọn nguồn từ touchpoints

Mỗi ca độc lập:

~~~text
G1: Verified partner referral touch on day 1.
    Valid spring_email campaign click on day 4.
    Server first report conversion on day 5.

G2: Self-entered URL param utm_source=paid_social on day 4,
    not verified as a paid provider touch.
    Verified first report conversion on day 5.

G3: Verified eligible campaign click on day 1.
    Conversion on day 10. Rule lookback is 7 days.
~~~

Với `attr-v4` last eligible touch, source của G1/G2/G3 nên là gì? G1 sẽ khác thế nào với **first eligible touch**? Có được suy `G2` tạo paid install từ UTM tự khai không?

### 17.9. Phần H — Credit đa điểm chạm

Một verified conversion `C-17` có ba touches. Attribution model **multi-touch giả** cho weights:

~~~text
partner_referral: 0.50
spring_email:     0.30
organic_assist:   0.20

An invalid alternative would write:
partner_referral: 0.60
spring_email:     0.60
~~~

Tính tổng credits hợp lệ và không hợp lệ; nếu giá trị conversion được phép phân bổ là `200` đơn vị báo cáo giả (không phải tiền thật), tính credit tương ứng 3 nguồn; đếm bao nhiêu **unique conversions**?

### 17.10. Phần I — Cửa sổ ngày và sự kiện đến trễ

~~~text
2030-03-01 23:58 UTC: A saved D-17 locally; evt-801 created.
2030-03-02 00:20 UTC: evt-801 accepted at collector.
2030-03-02 00:21 UTC: server committed OP-17, REC-17 recorded.
2030-03-02 00:22 UTC: client received confirmation.
~~~

Khi báo local draft event theo `event_time` và first verified report conversion theo `server_accepted_at`, mỗi sự kiện thuộc **ngày nào**? Vì sao không dùng thời gian ingest 00:20 làm ngày tạo nháp? Nếu device clock bị sai 24 giờ thì làm gì?

### 17.11. Phần J — Chuyển tài khoản và consent bị thu hồi

Trong test riêng J:

~~~text
J0: A allowed analytics, creates evt-A for D-17 and queues it.
J1: Device goes offline.
J2: A logs out; B logs in with a different workspace and consent.
J3: Network reconnects; transport flushes stored events.
J4: B's session uses token with no access to A's R-101.
~~~

Hãy nêu cách bảo toàn owner của `evt-A`, các trường hợp giữ/suppress queue theo consent/retention, cách backend xử lý `OP-17` nếu worker cũ thức dậy. Có được “sửa lỗi lệch account” bằng cách gán mọi event queued thành B không?

### 17.12. Phần K — Số nguồn được gán và tỷ lệ UNKNOWN

Một cohort conversion **server verified độc lập**, đủ `100` unique conversions:

| Source theo `attr-v4` | Unique conversions |
| --- | ---: |
| Partner referral | 50 |
| Email campaign | 30 |
| Organic (có tiêu chí hợp lệ) | 15 |
| UNKNOWN | 5 |

Tính tỷ trọng partner trên **mọi conversions**, tỷ trọng partner trên **95 attributed conversions**, tỷ lệ UNKNOWN; giải thích cách viết kết luận không đánh tráo mẫu số.

### 17.13. Phần L — Purchase callback và nguồn revenue

Kịch bản giả **riêng** với sản phẩm có IAP (FieldNotes fixture thường không có):

~~~text
Payment button taps: 8.
Store purchase callbacks delivered: 5.
Distinct callbacks after callback-ID dedup: 3.
Server-verified distinct production purchase transactions: 1.
Additional test/sandbox purchase transaction: 1 (not revenue).
Other callback corresponds to pending/unverified transaction.
~~~

Có bao nhiêu verified production purchases trong fixture? Vì sao không ghi revenue từ 8 taps/5 callbacks/3 distinct callbacks, và nếu webhook gửi lại callback cho cùng transaction thì phải dedup bằng khóa nào?

### 17.14. Phần M — Release decision khi QA logs chưa khớp

Một **QA run độc lập** được phép tạo `100` eligible event IDs:

~~~text
Collector accepted distinct IDs:      89
Still pending in local queue:          6
Permanently rejected by schema:        3
Outcome unknown (insufficient logs):   2
Raw collector rows:                   97
Distinct accepted IDs at collector:   89

Server canonical conversions for a separate goal: 40.
Client success callbacks with server match:       37.
Client-only success callbacks:                     2.
Server-only verified conversions:                  3.
Marketing team wants to report all 39 client success callbacks
as verified conversions and attribute every one to spring_email.
~~~

Tính received share/duplicate raw rows, proportion pending/rejected/unknown, `client-success total`, `server conversion total` và mismatch counts. Phân tích vì sao marketing conclusion không hợp lệ. Viết quyết định `GO / LIMITED GO / NO-GO / DATA_DEGRADED` cho việc **dùng dashboard làm số quyết định ngân sách**, có owner và điều kiện retest; phân biệt khả năng phát hành app sản phẩm nếu lỗi chỉ ở reporting và không có security/business defect.

## 18. Đáp án tự đối chiếu A–M và cách giải thích kết quả

### 18.1. Đáp án A — Event intent, local và conversion

**A1:** `draft_save_attempted` hoặc `draft_save_failed` nếu contract có, **không** `draft_saved_locally`. **A2:** phát `draft_saved_locally` sau local transaction, **không** tính server activation. **A3:** có `report_submit_tapped`/`report_sync_queued`, backend chưa verified; không tạo `first_report_confirmed`. **A4:** server commit và `REC-17` verified cho lần đầu là **một canonical `first_report_confirmed`** theo account/workspace uniqueness. **A5:** `paywall_viewed` là exposure/intent, không có purchase hoặc entitlement. Không dùng tên `success` trừ khi đã nêu rõ success của tầng nào.

### 18.2. Đáp án B — Hai IDs khác không thể dedup bằng ID

`evt-201` và `evt-202` khác nhau, nên `COUNT(DISTINCT event_id)=2` dù user chỉ một lần điều hướng tới `nav-71`. Đây là **double fire do hai observers**, không phải collector duplicate. Chọn navigation-aware owner phát `screen_viewed`, hoặc xác định contract cho một screen exposure/route instance và assert `COUNT(DISTINCT event per routeInstance)=1` khi chỉ có một exposure. Khi user thật sự rời Reports và quay lại với `nav-72`, một event mới có thể hợp lệ. Kiểm rotation, Compose recomposition và real navigation để không tự suppress lượt hợp lệ.

### 18.3. Đáp án C — Hai defect cần sửa độc lập

Số 3 `onAppear` callbacks trong một entry không tự là ba screen visits. Dùng scene/navigation visibility owner và test layout changes, fake sink để assert expected event sequence; cần định nghĩa khi iPad có hai scenes. Event A pending phải **giữ owner A** hoặc bị suppress theo policy, không được đổi thành B khi flush. Test `A sign-in → queue event A → logout → B sign-in → flush` và kiểm actor snapshot/consent; backend ACL B không truy cập dữ liệu A.

### 18.4. Đáp án D — Delivery duplicate nhưng unique events đủ

~~~text
Repeated raw delivery rows = 11 - 8 = 3.
Unique event delivery completeness = 8 / 8 = 100%
  (within the given QA fixture/window).
Valid fraction of distinct received IDs = 7 / 8 = 87.5%.
Invalid distinct IDs = 1; invalid rate = 1 / 8 = 12.5%.
~~~

Ba repeated rows chỉ là **transport duplicate deliveries**, không phải ba business conversions. Bảy clean IDs là trạng thái sau validation; có một event đã đến nhưng bị reject, không được gọi network loss. QA cần kiểm `idempotent clean store` và sửa schema/producer của invalid event.

### 18.5. Đáp án E — Tách các tầng trước khi kết luận

~~~text
Raw repeated rows: 120 - 108 = 12.
Clean callbacks: 108 - 6 = 102.
Client-only: 102 - 98 = 4.
Server-only: 100 - 98 = 2.
Clean client minus server: 102 - 100 = +2.
Raw minus server: 120 - 100 = +20 (not one defect category).
~~~

**12 transport repeats**: kiểm ack/retry và clean dedup. **6 invalid IDs**: schema/owner validation/rejection. **4 client-only**: kiểm false success, wrong owner, missing server commit, late ledger hoặc join/window; chưa được tính server conversion. **2 server-only**: kiểm client callback loss/crash/offline/consent, vẫn là verified business conversions. `+2` là net difference, không cho biết hai lỗi nào phải sửa; **không xóa server receipts** chỉ để counts bằng nhau.

### 18.6. Đáp án F — Funnel nested actors

| Bước | Tính | Kết quả |
| --- | --- | --- |
| Signup started / app opened | 120/200 | **60,00%** |
| Verified account / signup started | 100/120 | **83,33%** |
| Durable first draft / verified accounts | 80/100 | **80,00%** |
| Server-confirmed first report / durable first drafts | 60/80 | **75,00%** |
| Confirmed first report / original entry cohort | 60/200 | **30,00%** |

Vì từng nhóm lồng nhau và distinct actors với coverage đầy đủ theo đề, phép chia hợp lệ. Nếu chỉ có raw event rows thì phải dedup, map identities và join temporal journeys/eligibility; một user có nhiều taps không thành nhiều accounts. Thay `server_confirmed` bằng `submit_tapped` chuyển mục tiêu từ **outcome** thành **intent**, không chỉ đổi nhãn.

### 18.7. Đáp án G — Rule và độ tin cậy nguồn

**G1:** với `attr-v4` last eligible touch, nguồn `spring_email`; nếu first eligible touch, `partner_referral`. **G2:** chỉ có `utm_source=paid_social` tự khai, không được xem là verified paid touch; với rule yêu cầu touch hợp lệ, `UNKNOWN/UNVERIFIED` theo chính sách, **không chứng minh paid install**. **G3:** touch day 1 cách conversion day 10 là 9 ngày, vượt lookback 7 ngày → `UNKNOWN` nếu không có touch khác hợp lệ. Không gán organic tự động trừ khi định nghĩa organic thực sự đủ bằng chứng.

### 18.8. Đáp án H — Một outcome, credits phân bổ

`0,50+0,30+0,20=1,00` credit cho **một** unique conversion `C-17`. Với giá trị 200 đơn vị giả: referral `200×0,50=100`, email `200×0,30=60`, organic_assist `200×0,20=40`, tổng **200**. Alternative `0,60+0,60=1,20` invalid nếu rule yêu cầu 1; would allocate 240 units for 200 actual. **Không** có ba conversions chỉ vì ba credit rows. Cần approved goal/weight policy trước chạy SQL báo cáo.

### 18.9. Đáp án I — Một nháp ngày 1, một conversion ngày 2

`evt-801` được tạo **23:58 UTC ngày 01/03/2030**, nên local draft activity theo occurred time thuộc **01/03**; ingest 00:20 ngày 02/03 chỉ là lúc collector nhận. Server verified `REC-17` lúc **00:21 ngày 02/03** nên conversion thuộc **02/03** theo accepted time. Clock skew 24 giờ cần `clock_anomaly`, trusted server/collector timestamps, confidence flag và quarantine/uncertainty cho attribution; không tự tin rằng device time là paid touch truth.

### 18.10. Đáp án J — Không rewrite A thành B

Sự kiện `evt-A` được snapshot dưới A tại J0, nên có thể tiếp tục gửi **với context A** khi policy cho phép, hoặc suppress/delete theo consent/retention của A khi logout; B's consent không tự cấp quyền cho A events. Không sửa `actor_ref` thành B. Worker/business outbox `OP-17` phải giữ owner A, không dùng B token gửi report A; nếu không có auth A hợp lệ, giữ pending/reauth/retention theo contract. Backend ACL từ chối thao tác sai quyền độc lập với analytics identity.

### 18.11. Đáp án K — Denominator không được âm thầm thay

~~~text
Partner share among ALL conversions = 50/100 = 50.00%.
Attributed conversions = 50 + 30 + 15 = 95.
Partner share among ATTRIBUTED conversions = 50/95 ≈ 52.63%.
UNKNOWN share among ALL conversions = 5/100 = 5.00%.
~~~

Cách báo đúng: “Trong 100 conversions server verified, 50% được ghi cho referral theo attr-v4; trong 95 conversions đã xác định source, referral chiếm khoảng 52,63%; còn 5% UNKNOWN”. Không loại UNKNOWN rồi tuyên bố referral đóng góp 52,63% **tất cả**.

### 18.12. Đáp án L — Verified transaction khác callback

Chỉ **1 verified production purchase transaction** theo đề; 1 sandbox/test purchase không tính revenue thực, 1 pending/unverified không cấp entitlement/revenue sớm. 8 taps, 5 callback deliveries và 3 distinct callback IDs không phải số giao dịch được phép hạch toán. Dedup provider delivery by event ID khi có, **và** server business effect bằng **transaction identity/entitlement key** theo Store API/product semantics. Nếu một transaction có nhiều callbacks khác IDs, chỉ event-ID dedup sẽ không chặn double entitlement.

### 18.13. Đáp án M — Kết luận reporting NO-GO, chưa suy sản phẩm hỏng

~~~text
Collector accepted share = 89/100 = 89.00%.
Pending share            = 6/100  = 6.00%.
Schema-rejected share    = 3/100  = 3.00%.
Unknown outcome share    = 2/100  = 2.00%.
Repeated raw rows        = 97 - 89 = 8.
Repeated/raw share       = 8/97 ≈ 8.25%.

Client success callbacks = 37 matched + 2 client-only = 39.
Server canonical verified conversions = 37 matched + 3 server-only = 40.
Client-only = 2; server-only = 3; net callbacks-minus-server = -1.
~~~

Chỉ có **40 verified server conversions** (theo goal/ledger), không phải 39 client callbacks hay 97 raw rows. Hai client-only cần điều tra false UI success/mismatched join; ba server-only vẫn là conversions hợp lệ nếu ledger verified. **Không đủ chứng cứ attribution tất cả cho `spring_email`** vì không có approved verified touchpoints/rule decisions trong fixture. Các event pending/rejected/unknown cho thấy QA pipeline chưa ổn định; **NO-GO để dùng dashboard này làm căn cứ phân bổ ngân sách**, đồng thời đánh `DATA_DEGRADED`, giao analytics/backend/mobile owners điều tra schema rejects, pending/unknown, reconcile keys và attribution decisions. Một quyết định **phát hành binary** cần gate riêng: nếu user-facing features, privacy/ACL và business correctness được chứng minh ổn, release owner có thể đánh giá limited release theo policy, **không tự kết luận app phải halt toàn bộ chỉ từ reporting mismatch**. Nếu client-only thể hiện false business ACK thực hoặc privacy leak, đó là blocker/incident ở tầng sản phẩm.

### 18.14. Rubric tự kiểm

| Tiêu chí | Điều kiện đạt |
| --- | --- |
| Trigger | Không nhầm intent/local save với verified conversion |
| Delivery | Same event ID qua retry, tách raw duplicate với clean logical duplicate |
| Identity | Consent/actor snapshot và backend A/B ACL đúng |
| Attribution | Last vs first, trust và lookback, giữ UNKNOWN |
| SQL | Join theo scoped op/conversion grain, không fan-out revenue |
| Toán | Các mẫu số user/session/attempt, percentages và credit weights đúng |
| QA | Action log/collector/ledger có Actual và test provenance |
| Decision | Reporting integrity và product release là hai gates khác nhau |

**Không đạt** nếu chỉ nói “gửi lại event cho đủ 100”, xóa server receipts để khớp dashboard, gán tự động unknown source thành paid, hoặc sử dụng người dùng thật/test payment thật để “xác minh”.

## 19. Runbook điều tra: từ lệch event count tới sai chuyển đổi

### 19.1. Runbook A — Event không xuất hiện trong test log

~~~text
1. Reproduce the exact UI action on known build/device.
2. Confirm independent UI action/test driver evidence.
3. Check whether the event trigger owner is actually reached.
4. Verify naming/schema version and validation preconditions.
5. Inspect consent and actor/session snapshot at occurrence.
6. Check in-memory recorder and durable local queue status.
7. If absent before queue: fix app instrumentation/repository hook.
8. If present in queue: follow transport runbook, do not double-fire.
9. Repeat on Android/iOS lifecycle variants; record Actual/UTC.
~~~

Không bắt đầu bằng “reinstall SDK” khi chưa biết action đã phát event chưa. Nếu consent không cho phép và app đúng chính sách, event vắng là **expected**, không phải defect để bypass consent.

### 19.2. Runbook B — Event có trên máy nhưng không tới collector

Kiểm queue persistence, internet state, WorkManager/BGTask constraints, SDK enablement, endpoint/environment, batching, retry/backoff, response ACK và TTL. Phân loại `QUEUED`, `SENT`, `ACCEPTED`, `REJECTED`, `SUPPRESSED`, `UNKNOWN` và actual timestamps. Khi collector từ chối schema, sửa producer/migration; khi mạng timeout nhưng server đã commit, retry same event ID, không tạo ID mới.

### 19.3. Runbook C — Raw event count tăng gấp đôi sau release

~~~text
1. Inspect raw rows vs COUNT(DISTINCT event_id).
2. If same IDs repeated, inspect retries/ACK/dedup at collector.
3. If different IDs on one action, inspect trigger owners:
   manual vs SDK automatic; Activity/Compose; SwiftUI/UIKit.
4. Split by app build/SDK config and navigation instances.
5. Verify server business receipts remained unchanged or not.
6. Fix client triggers or collector dedup as appropriate.
7. Restate historical metrics only with rule-version audit.
~~~

Đừng dùng `DISTINCT event_id` chữa tất cả khi hai observers tạo hai IDs khác nhau. Không tự dán `event_id=operation_id` cho mọi event vì sẽ làm mất các occurrence hợp lệ.

### 19.4. Runbook D — UI cho rằng báo cáo đã gửi nhưng server không có receipt

Ưu tiên tính đúng nghiệp vụ: kiểm local `D-17`, `OP-17`, backend idempotency ledger, transaction commit, 401/403/timeout/409 và network unknown outcomes. Nếu app hiện `Synced` khi không có verified `REC-17`, đây không chỉ là lỗi attribution: phải sửa UI/data state, bảo toàn nháp/outbox và kiểm account ownership. Không xóa local reports hoặc ép tạo operation ID mới để counts khớp.

### 19.5. Runbook E — Có conversion ledger nhưng client event thiếu

Kiểm process death/suspend/offline, late response, consent suppression, queue TTL, SDK initialization, owner logout và ingestion delay. Nếu backend có canonical receipt, vẫn tính verified conversion theo goal; client absence có thể làm giảm khả năng đo UX pathway nhưng không xóa business outcome. Ghi bucket `SERVER_ONLY` với owner, đừng tự gửi `fake client event` có timestamp hiện tại để lấp.

### 19.6. Runbook F — Marketing campaign nhận sai nguồn

~~~text
1. Select impacted canonical conversion_id(s) and goal version.
2. Retrieve approved touchpoints and provenance with restricted access.
3. Verify account/tenant scope and touch order.
4. Apply stored attribution model/version/lookback and tie-break rules.
5. Identify UTM spoof, missing touch, delayed provider signal,
   cross-account reassignment, rule migration or join fan-out.
6. Recompute decisions deterministically and compare stored source.
7. Preserve UNKNOWN where trust/consent do not allow a firm source.
8. Record restatement, business impact, owner and communication.
~~~

Đừng mặc định source thiếu là `organic`, đừng gán paid campaign theo URL string không verified, và không dùng “last link open” làm install attribution bất chấp platform constraints.

### 19.7. Runbook G — Warehouse có nhiều conversions hơn server

Kiểm primary key `conversion_id`, join với nhiều touchpoints, product line items, multiple client events và `MERGE` idempotency. Tạo table grain rõ, mỗi conversion có một row hoặc allocated credit weight. Nếu server ledger thực sự tạo nhiều business effects, sửa **backend transaction/idempotency** và hỗ trợ affected users; không chỉ sửa COUNT query để che duplicate records.

### 19.8. Runbook H — Thiếu sự kiện sau SDK upgrade

So contract/schema mapping giữa old/new mobile builds, consent setting, auto screen tracking defaults, SDK init timing, payload size limits, collector field validation và environment keys. Chạy cùng UI fixture trên hai builds, kiểm raw/clean/ledger IDs theo run. Nêu rõ breaking change/metric-definition annotation để dashboard không gán sự kiện giảm cho sản phẩm.

### 19.9. Runbook I — User A/B bị lẫn trong conversion

Điều tra event-time actor snapshot, analytics queue persistence, app logout/login session generation, attribution touch/account mapping và backend ACL. Nếu có rò dữ liệu hoặc wrong-owner business effect, xử lý security incident/containment. Không “fix” bằng cách gán event sang currentUser lúc flush; việc này biến lỗi privacy thành attribution sai có hệ thống.

### 19.10. Runbook J — Sandbox purchases lọt vào doanh thu

Lấy production/sandbox classification và verified transactions từ Store/provider/server ledger theo API chính thức; không tin SDK purchase callback đơn thuần. Tách pending/refunded/renewal/new subscription, tránh double webhook effects và kiểm currency/tax/period theo metric contract. Nếu feature không có, đánh N/A; đừng bật thanh toán thật bằng account cá nhân để thử.

### 19.11. Runbook K — Conversion funnel thay đổi sau đổi cách đo

Kiểm event-name cutover, SDK auto tracking enablement, identity stitching, consent changes, sessionization và report denominator. Đặt timeline build/config/schema, side-by-side old/new definitions trong một overlap window nếu có. Phân biệt growth behavior thật với measurement artifact; cập nhật release notes cho metric/pipeline owners.

### 19.12. Runbook L — Một ngày conversion giảm mạnh do backend outage

Kiểm server ledger commit/receipt, API errors, consent/collector coverage và time/ingest lag; nếu server thực có ít conversions, đây là product/service outage, không chỉ analytics. Nếu server conversions ổn nhưng client event thiếu, ưu tiên fix instrumentation/reporting. Giữ pending business operations và user communication; không tự gửi lại cùng report với operation ID mới.

### 19.13. Runbook M — Attribution model đổi từ first sang last touch

Ghi thời điểm, rule version và goal cohort; không im lặng overwrite historical `source` như thể facts thay. Có thể tạo **as-reported** và **restated** views; kiểm total canonical conversions không thay nếu chỉ attribution rule đổi, trừ khi business goal cũng đổi có chủ đích. Test partner_referral→email journey và unknown bucket. Marketing nên nhận thông báo chênh source là do phương pháp, không tự coi email campaign tăng thực.

### 19.14. Runbook N — Privacy leak trong event properties

Hạn chế quyền export/debug dashboards, điều tra exposed payloads/vendor storage, revoke token có nguy cơ, sửa field whitelist và exception serializers, điều chỉnh retention/deletion/privacy declarations theo owners. Không phát tán log chứa email/token trong issue tracker để QA. Test negative-path messages và URL query redaction vì secrets có thể ẩn trong lỗi HTTP.

### 19.15. Mẫu incident report dữ liệu sự kiện

~~~text
Incident ID, discovered_at_utc, event_time_window:
Mobile platform/app_build/SDK and server/collector versions:
Affected event contracts, goal names and attribution rule:
Observed raw/unique/invalid/clean counts:
Server verified conversions, matched/client-only/server-only:
Sampling, consent, clock and ingestion maturity caveats:
Confirmed vs suspected root cause; affected segments:
User-data/privacy/financial impact:
Containment and data-preservation decisions:
Fix source (client/collector/ledger/attribution) and backfill plan:
Actual rerun evidence, owner and closure approval:
~~~

### 19.16. Không tự hành động phá dữ liệu để khớp báo cáo

Không xóa pending analytics của mọi users, không xóa server receipts, không sửa bảng conversion bằng tay cho “đúng 100”, không gán source hàng loạt khi thiếu provenance, không disable backend ACL, không reinstall app khi nháp offline chưa backup, và không chạy batch attribution restatement trên production khi chưa có review/rollback plan. **Chất lượng dữ liệu và an toàn nghiệp vụ là hai điều kiện cùng phải giữ.**

## 20. Checklist nghiệm thu instrumentation, pipeline, attribution và reporting

### 20.1. Kiểm event contract

- [ ] Mỗi event có trigger, business meaning, source owner và unique key scope.
- [ ] Intent, local durable save và server verified conversion có tên riêng.
- [ ] `schema_version`, required fields, allowed values và backward mapping được duyệt.
- [ ] Event ID tạo một lần/occurrence, persist trước retry; không tạo ID mới khi send lại.
- [ ] Business operation ID và server conversion ID được phân biệt.
- [ ] `event_time`, `received_time`, `accepted_time` có ngữ nghĩa riêng.
- [ ] Event properties là whitelist có giới hạn cardinality/privacy.
- [ ] Version/build/platform/route/actor snapshots gắn ở event-time.
- [ ] Lỗi client/collector/replay có trạng thái và drop reason.
- [ ] Tài liệu goal uniqueness không được thay ngầm giữa các đội.

### 20.2. Kiểm Android

- [ ] Test Activity/Fragment lifecycle và navigation back stack.
- [ ] Compose recomposition/LaunchedEffect không tạo double fire ngoài contract.
- [ ] SDK auto tracking và manual event owners không trùng.
- [ ] Rotation/process death/offline queue giữ stable event IDs.
- [ ] WorkManager network constraints/retry không bị hiểu là delivery tức thì.
- [ ] App Links/reinstall/cold/warm deep links không bị nhận sai install source.
- [ ] Android debug vs Play-distributed build có configuration được kiểm.
- [ ] Login A→B không sửa actor của events A đang pending.
- [ ] Analytics không chứa report content, token, precise location.
- [ ] Test logs có independent UI action evidence và source event IDs.

### 20.3. Kiểm iOS/iPadOS

- [ ] SwiftUI `onAppear` và UIKit `viewDidAppear` được mapping tới screen exposure rule.
- [ ] ScenePhase/window/size class và iPad multi-scene có test.
- [ ] Swift concurrency sink/actor ownership tránh race khi đổi phiên.
- [ ] Background suspension/force-quit không tạo retry ID mới.
- [ ] Universal Link open tách khỏi acquisition/install conversion.
- [ ] TestFlight/sandbox vs App Store production được phân nguồn đúng.
- [ ] Consent/ATT/attribution output limitations được tôn trọng.
- [ ] Keychain/login/logout/delete account không làm identity leakage.
- [ ] QA có fake EventSink/clock tests và device-level evidence.
- [ ] Không hứa hệ thống tự upload mọi telemetry đúng phút cụ thể.

### 20.4. Kiểm collector và outbox

- [ ] Collector có ACK/partial rejection semantics và lưu log có quyền.
- [ ] Batch retry cùng IDs/payload; conflicting payload cùng ID được quarantine.
- [ ] Durable queue/TTL/size/backoff/drop reasons được định nghĩa.
- [ ] Schema-invalid events được reject có reason, không rơi im lặng.
- [ ] `COUNT(raw)`, `COUNT(DISTINCT event_id)` và clean count được đối chiếu.
- [ ] Event time/ingest time/cutoff và late-arrival policy rõ.
- [ ] App consent revoke xử lý pending/in-flight theo policy.
- [ ] SDK/environment change có migration/validation run.
- [ ] Event lifecycle có correlation từ client tới collector được phép.
- [ ] Không coi collector ACK là backend business receipt.

### 20.5. Kiểm backend conversions

- [ ] Backend xác thực account/workspace và command permission trước commit.
- [ ] Idempotency key/operation owner được scoped, unique constraints thực thi.
- [ ] Retry cùng op ID trả same logical result/receipt.
- [ ] Transactional outbox/CDC nếu cần để event publisher có thể phục hồi.
- [ ] Outbox redelivery không tạo double canonical conversion.
- [ ] Goal uniqueness được định nghĩa (account/workspace/order/transaction).
- [ ] Server receipt authoritative, không tin client `success=true`.
- [ ] Purchase/renewal/refund/sandbox phân loại đúng nếu tính năng có.
- [ ] Client-only vs server-only mismatches được điều tra riêng.
- [ ] Business data/nháp offline không bị xóa để làm đẹp analytics.

### 20.6. Kiểm attribution

- [ ] Mỗi source có provenance/trust class; UTM không tự là paid verified.
- [ ] Model version, lookback, eligible touch types, tie-break documented.
- [ ] Touchpoint đứng trước conversion trong cùng authorized scope.
- [ ] First/last/multi-touch decisions có test synthetic journey.
- [ ] One conversion không được nhân đôi do nhiều touchpoint rows.
- [ ] Multi-touch weights sum to 1 nếu contract yêu cầu.
- [ ] `UNKNOWN` tách `ORGANIC` và vẫn nằm trong denominator all conversions.
- [ ] Account switch/tenant boundary không cross-credit.
- [ ] TestFlight/internal/sandbox events không lọt paid production metrics.
- [ ] Data restatements khi đổi rule có version/as-of/change approval.

### 20.7. Kiểm SQL và funnel

- [ ] JOIN theo business grain có khóa account/tenant scope, không chỉ user/time.
- [ ] Null IDs và duplicate rows được xử lý có chủ đích.
- [ ] COUNT DISTINCT users/sessions/operations/receipts đúng loại.
- [ ] Funnel members thực sự nested và event order hợp lệ trước phép chia transition.
- [ ] Raw callback event count không dùng thay server verified conversion.
- [ ] Sampling/consent coverage/unknown outcomes được ghi cùng metrics.
- [ ] UTC windows và reporting timezone được định nghĩa rõ.
- [ ] Same source/build/goal version trước khi so platform/runs.
- [ ] Conversion source shares có mẫu số rõ (all vs attributed only).
- [ ] Query history/fixture run ID/evidence lưu có quyền và privacy.

### 20.8. Kiểm privacy và security

- [ ] App Privacy, Data safety, provider contracts/SDK data flows đã review.
- [ ] Consent/opt-out/revoke/delete account test ở queue/collector.
- [ ] Log debug không chứa email, credentials, auth headers, PII, report/photos.
- [ ] Pseudonymous references không được tuyên bố anonymous tuyệt đối.
- [ ] Cross-user queued events không gán sang current logged-in actor.
- [ ] Campaign parameters không cấp business authorization.
- [ ] Dashboard low-cardinality aggregate; raw trace restricted/audited.
- [ ] Rare cohorts được suppress/coarsen trong report share rộng.
- [ ] Token leak có containment/revocation/retention process.
- [ ] No third-party session replay/raw payload upload ngoài phạm vi duyệt.

### 20.9. Kiểm release và báo cáo thực thi

- [ ] 80 mã GQ01–GQ80 có scope và status, chưa chạy = NOT RUN.
- [ ] Android/iOS release-like builds được dùng cho lifecycle/e2e.
- [ ] Test fixture events tách production dashboards.
- [ ] Independent UI action evidence liên kết tới client/collector IDs.
- [ ] Backend ledger receipt và attribution decision replay được kiểm.
- [ ] Mỗi known mismatch có classification, owner và remediation.
- [ ] Analytics data quality SLI/alerts có ngưỡng sample/lag.
- [ ] Reporting NO-GO khác product release NO-GO, với security gate chung.
- [ ] Tổng verified conversions không bị thay do metric rule không liên quan.
- [ ] Team support/product/marketing được thông báo restatement ảnh hưởng kết luận.

### 20.10. Mẫu xác nhận một lần kiểm

~~~text
Test run ID:
App builds/platform/channel and analytics schema version:
User/account/tenant synthetic fixture and consent state:
Action log (independent of event logger):
Expected event IDs or event-condition assertions:
Local queue snapshot, collector accepted/rejected, clean rows:
Server operation IDs and canonical receipt IDs:
Time window, clock confidence, late-data cutoff:
Attribution touchpoints and model version:
Source split, UNKNOWN/modeled proportions:
Actual results and sanitized evidence references:
Status PASS / FAIL / NOT RUN / N/A:
Owner, severity, remediation and retest date:
~~~

### 20.11. Tiêu chí dừng thử trước khi gây sự cố

Nếu phát hiện token/PII trong analytics log, business idempotency phá tạo trùng báo cáo, account A bị gán thành B, purchase sandbox lọt doanh thu, hoặc dashboard chi phối ngân sách dù chưa reconciled, **không mở rộng telemetry/rollout hay công bố metrics như đã được xác minh**. Phân loại incident, dùng test tenant/aggregate, giữ evidence an toàn và sửa đúng lớp trước khi nộp kết quả.

### 20.12. Câu hỏi đóng một báo cáo growth QA

“Một người **thực sự làm gì**? Client tạo event nào và ai sở hữu trigger? Event ID có bị gửi lại hay bị tạo lần hai? Collector có nhận và dedup đúng? Server có commit một business outcome có receipt không? Attribution rule gán credit cho nguồn nào và bằng touchpoint được tin tới đâu? UNKNOWN/consent/lateness chiếm bao nhiêu? Nếu quyết định marketing thay đổi từ con số này, đã có owner và bằng chứng chưa?” Nếu chưa trả lời, báo kết quả **chưa đủ chứng cứ** thay vì tự tạo một tỷ lệ chuyển đổi hấp dẫn.

## 21. Tài liệu tham khảo, cây quyết định và kết luận

### 21.1. Android, Firebase Analytics và Install Referrer

- [Firebase — Google Analytics for Firebase](https://firebase.google.com/docs/analytics): khái niệm events/properties và tích hợp theo môi trường/SDK cụ thể.
- [Firebase — Log events](https://firebase.google.com/docs/analytics/events): hướng dẫn API/event naming và event properties; đối chiếu hạn chế SDK hiện hành.
- [Firebase — DebugView](https://firebase.google.com/docs/analytics/debugview): quan sát event trên thiết bị thử theo điều kiện và cách SDK cung cấp.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): đặt event owner và repository/business layer đúng trách nhiệm.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background constrained work và retry, không có guarantee chính xác thời gian.
- [Android Developers — Google Play Install Referrer](https://developer.android.com/google/play/installreferrer/library): API/referrer signal trên Android với điều kiện tương thích và quyền riêng tư.
- [Google Play Billing](https://developer.android.com/google/play/billing): kiểm purchase state, acknowledgement/verification theo flow app nếu có.

Không khẳng định `Firebase/GA4` là source of truth cho verified paid purchases hoặc server report commits; SDK đo client behavior và cần kết hợp backend ledger theo goal. Một công cụ cụ thể có giới hạn event names/properties, sampling/debugging và consent — kiểm phiên bản thực khi tích hợp.

### 21.2. Apple, SwiftUI và privacy-preserving attribution

- [Apple Developer — SwiftUI](https://developer.apple.com/documentation/swiftui): state/render lifecycle và các sự kiện xuất hiện của view.
- [Apple Developer — UIKit](https://developer.apple.com/documentation/uikit): view/controller lifecycle, navigation và multi-scene.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): chính sách tác vụ nền, không bảo đảm flush tức thì.
- [Apple Developer — StoreKit](https://developer.apple.com/documentation/storekit): purchase transaction state và verification APIs theo phiên bản.
- [Apple Developer — AdAttributionKit](https://developer.apple.com/documentation/adattributionkit): cơ chế đo attribution có ràng buộc quyền riêng tư/availability.
- [Apple Developer — App Tracking Transparency](https://developer.apple.com/documentation/apptrackingtransparency): phạm vi tracking authorization khi áp dụng.
- [Apple Developer — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/): khai báo dữ liệu thu thập/theo dõi của app/SDK trên App Store.

Không tự biến attribution report tổng hợp hoặc hạn chế privacy thành danh sách per-user conversions. Khi có thử nghiệm paid campaigns, phải theo guidelines của Apple/Store/marketing provider hiện hành và được tổ chức phê duyệt.

### 21.3. Event observability, security và kiểm thử

- [OpenTelemetry — Documentation](https://opentelemetry.io/docs/): signals, traces/metrics/logs, context và instrumentation concepts.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): trace correlation, kèm yêu cầu security/privacy khi propagate.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile data protection, authentication và network security.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): cách kiểm thử các luồng mobile/permission/identity an toàn.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): cách định nghĩa metric, error budget và operational reliability.

Đây là **tài liệu định hướng chính thức/chuyên ngành**, không thay việc đọc API docs/SDK versions hiện hành, privacy policy và kết quả chạy thực của tổ chức. Worker không truy cập website, analytic projects hoặc server endpoints trong bước viết này.

### 21.4. Cây quyết định “thiếu, trùng, sai nguồn”

~~~text
Growth metric seems wrong
  |
  +-- Did independent user action actually occur?
  |      NO -> No expected UI observation.
  |      YES -> Check event contract trigger and local event object.
  |
  +-- Was event created but absent from collector?
  |      -> Queue / consent / transport / reject / late data.
  |
  +-- Were multiple rows received?
  |      Same event_id -> transport retries; clean dedup.
  |      Different IDs, one action -> lifecycle/auto/manual double fire.
  |
  +-- Is reported conversion unsupported by server receipt?
  |      -> Client-only / false success / wrong join or delayed ledger.
  |      -> Backend outcome ledger remains authoritative for goal.
  |
  +-- Is server conversion missing from client stream?
  |      -> Server-only; check process death, consent, queue, callbacks.
  |
  +-- Is source/campaign credit disputed?
         -> Validate eligible touch provenance/account/window/model.
         -> Apply rule version, UNKNOWN for unavailable evidence.

After every branch:
  record run_id, build, event_id, scoped operation_id,
  conversion_id, UTC cutoff, privacy limits, actual evidence,
  owner, severity and retest.
~~~

### 21.5. Hai hệ thống có “sự thật” khác nhau

| Câu hỏi | Bằng chứng phù hợp nhất | Bằng chứng không đủ |
| --- | --- | --- |
| User có nhấn nút? | UI action/test instrumentation | Server có một receipt |
| App có bắn event? | Local event log theo contract | Dashboard aggregate |
| Event tới collector? | Collector accepted ID | Client đã gọi `send()` |
| Có hai retries? | Transport attempt IDs + same `event_id` | Two conversion rows |
| Có report đã gửi thực? | Verified server receipt/ledger | Client “Synced” badge tự khai |
| Ai có quyền nhận conversion? | Auth/tenant/goal uniqueness của backend | UTM/referrer string |
| Campaign nào nhận credit? | Verified eligible touch + attribution rule | Chỉ số app opens |
| Có paid revenue? | Verified store/server transactions + accounting semantics | Purchase taps/sandbox callbacks |

Không áp một hệ thống làm thẩm quyền cho câu hỏi không thuộc chức năng của nó. Đây là cơ sở phân biệt **analytics data quality** với **business consistency**.

### 21.6. Mười hai ngộ nhận phổ biến

~~~text
"Button tapped means conversion completed."               -> FALSE
"Client event ACK equals backend business receipt."       -> FALSE
"A UUID automatically prevents logical double fire."      -> FALSE
"Two raw delivery rows always mean two real actions."      -> FALSE
"One server op retry must create a new operation ID."      -> FALSE
"All missing analytics events are app bugs."               -> FALSE
"A deep link with utm_source=paid proves paid install."     -> FALSE
"UNKNOWN attribution is the same as organic."             -> FALSE
"All analytics event timestamps are trustworthy UTC."     -> FALSE
"TestFlight and sandbox events are production revenue."    -> FALSE
"Joining conversions to touches preserves row counts."    -> FALSE
"More event rows necessarily means better growth."        -> FALSE
~~~

Khi những giả định này sai, marketing có thể tăng ngân sách nhầm nguồn, product tối ưu nhầm màn hình, còn engineering phá retry/consent để “sửa” biểu đồ. Một phép đối soát theo định danh và đúng thẩm quyền tránh các tác hại ấy.

### 21.7. Cách triển khai thực tế theo thứ tự rủi ro

1. Thống nhất goal/metric contract: intent, local progress, verified conversion và source rules.
2. Dựng test identities A/B, synthetic operation và event IDs cùng fixture run ID.
3. Viết unit/UI tests cho Android/iOS trigger ownership, lifecycle, login/logout/consent.
4. Thử offline/batch/retry/clock skew và kiểm exact event IDs qua collector.
5. Xác minh backend transaction ledger/idempotency/receipts trong isolated test environment.
6. Tạo clean warehouse queries với đúng keys, missing/duplicate/status buckets.
7. Replay attribution theo trusted touchpoints, model version, lookback và UNKNOWN.
8. Đặt monitors/alert/runbooks, dùng kết quả QA thực để quyết định reporting và release gates.

Làm từng lớp giúp không phải mở rộng quyền đọc dữ liệu thật để debug một lỗi đơn giản như `screen_viewed` bị gọi từ hai observers.

### 21.8. Giới hạn của bài

- **Không có thao tác thật** với GA4/Firebase, Google Play, App Store Connect, server conversion ledger, warehouse, Android/iOS device hay các SDK/tools. Kotlin/Swift/SQL/mermaid và log đều là ví dụ cần adapt/test.
- Các ID `A/B`, `W-1/W-2`, `D-17`, `OP-17`, `REC-17`, `evt-`, version/build và thời điểm `2030` là **dữ liệu học tập**, không phải người dùng hoặc các kết quả đã phát sinh.
- Ma trận **GQ01–GQ80 chỉ có expected scenarios**, chưa có 80 PASS. Các phần **FieldNotes A–M độc lập**, không cộng số qua đề khác.
- Quy tắc `attr-v4` last eligible touch 7 ngày và ngưỡng data-quality chỉ là **fixture/chính sách ví dụ**, không áp cho mọi chiến dịch, thị trường hoặc provider.
- **STEP 4** hoàn tất khi đúng file Markdown được ghi/readback và đúng field YAML được đánh WRITTEN; **STEP 6** học thuật là bước khác, không được tự tuyên bố đã thực hiện.

### 21.9. Kết luận

**Kiểm chứng sự kiện bằng log thử nghiệm và dữ liệu máy chủ để phát hiện thiếu, trùng hoặc sai nguồn chuyển đổi** đòi hỏi hiểu rõ **đơn vị sự kiện, khóa định danh, thời điểm, lớp ghi nhận và thẩm quyền kinh doanh**. Một tap, một event SDK, một transport retry, một backend receipt và một attribution credit là **năm điều khác nhau**. App Android/iOS còn có recomposition, Activity/scene lifecycle, offline queue, process death, quyền người dùng và sự chuyển account khiến events bị bắn lại, thất lạc hoặc gán nhầm khi chỉ nhìn dashboard.

Quy trình đáng tin là nối **independent QA action log → immutable event ID → collector/clean events → verified server operation/receipt → canonical conversion → attribution decision**. Ghi rõ thiếu ở bước nào; nếu cùng ID được gửi lại thì dedup transport, nếu hai IDs từ cùng UI exposure thì sửa trigger, nếu server có receipt mà client không có callback thì giữ business conversion và điều tra telemetry, nếu marketing source không có touch hợp lệ thì dùng `UNKNOWN` thay vì phỏng đoán. Mọi phép COUNT/JOIN/FUNNEL phải có **grain, denominator, UTC cutoff, owner/tenant scope và model version**.

Với **GQ01–GQ80**, FieldNotes A–M, các mẫu Kotlin/Swift/SQL, runbooks và checklist, người học có thể thiết kế một thử nghiệm tự tái hiện, tính đúng các chênh lệch và đưa ra quyết định từ bằng chứng thật. Mục tiêu không phải có **nhiều events hơn**, mà là biết **chuyển đổi nào thực sự được server xác nhận, event nào thiếu/trùng vì lý do gì, và nguồn nào có đủ chứng cứ để được ghi nhận** — đồng thời giữ nguyên quyền riêng tư, tính đúng offline và phân quyền của người dùng.
