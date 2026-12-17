# Hoàn thiện runbook bảo trì, xử lý sự cố và bàn giao

## Mục tiêu học tập

Trong học phần **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS, sử dụng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng — công việc không kết thúc khi một bản phát hành được duyệt. Ứng dụng phải tiếp tục **hoạt động, được quan sát, có người chịu trách nhiệm và có khả năng phục hồi** khi điện thoại mất mạng, backend lỗi, OS thay đổi hoặc bản cập nhật gây hồi quy.

**Runbook** là tài liệu vận hành hướng dẫn *ai* làm *gì*, *khi nào*, *dựa vào chứng cứ nào*, *giới hạn thao tác đến đâu* và *bàn giao ra sao*. Bài học giúp biến hiểu biết nằm trong đầu người phát triển thành quy trình đủ cụ thể để ca trực khác hoặc nhóm hỗ trợ làm việc an toàn.

Sau bài học, bạn có thể:

1. Phân biệt **runbook vận hành, playbook xử lý tình huống, SOP, tài liệu kiến trúc, checklist phát hành và postmortem**.
2. Thiết lập **runbook có owner, version, áp dụng cho app/build/OS nào, điều kiện kích hoạt, giới hạn và điểm dừng**.
3. Định nghĩa **SLI/SLO, cảnh báo và mức độ sự cố** cho crash, ANR/hang, đăng nhập, lưu ngoại tuyến, đồng bộ, push notification và dữ liệu.
4. Thực hiện chuỗi **phát hiện → đánh giá tác động → phân loại → giảm thiểu → xác minh phục hồi → thông báo → học từ sự cố**.
5. Phân biệt sự cố **client, OS/device, backend, network, third-party SDK, signing/distribution và dữ liệu cục bộ**.
6. Xây hướng xử lý cho **Android/iOS startup crash, migration, refresh token, permission, WorkManager/BGTask, camera/location, push và offline queue**.
7. Lập **kế hoạch rollback/roll-forward** thực tế, lưu ý binary đã cài, schema migration, server contract và store review không tự đảo ngược.
8. Thu thập **crash/ANR, dSYM/R8/native symbols, traces, logs và bằng chứng user-safe** mà không làm rò token hoặc dữ liệu riêng tư.
9. Ghi **incident timeline, tình trạng hiện tại, hành động đã thử, giới hạn trách nhiệm và hướng dẫn cho ca sau**.
10. Thiết kế **diễn tập (game day), kiểm runbook trên thiết bị, retrospective và tiêu chí hoàn tất bàn giao**.

**Phạm vi:** Đây là bài tự chứa thuộc chương **Bảo trì và nâng cấp**, phục vụ vận hành ứng dụng Android/iOS và các phần phụ trợ. Không có ghi chú đặc biệt bổ sung. Mọi hệ thống, ID, số liệu, lệnh và thời điểm nêu trong tình huống thực hành là **giả định đào tạo**, không phải dữ liệu/biên bản production đã xảy ra.

## 1. Runbook là gì và tại sao phải hoàn thiện?

### 1.1. Runbook khác một danh sách lệnh

Một đoạn “khi app crash thì restart server” không phải runbook đáng tin: không nêu triệu chứng nào thực sự do server, xác minh ở đâu, ai có quyền, restart có phá dữ liệu hay không, tiêu chí dừng hay cách chứng minh đã phục hồi.

Runbook tốt có **điều kiện áp dụng, bước kiểm tra không phá hủy, nhánh quyết định, thao tác được phép, hậu kiểm, rollback/khôi phục và escalation**. Một nhân viên không viết mã nguồn vẫn có thể thực hiện phần việc đúng quyền hạn, còn phần rủi ro cao được chuyển đúng người.

### 1.2. Các loại tài liệu vận hành

| Tài liệu | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Runbook** | Khi hệ thống gặp tình trạng X, ai làm gì an toàn? | Crash tăng sau nâng SDK |
| **Playbook** | Với nhóm kịch bản X, chiến lược phản ứng nào phù hợp? | Token leak, mất mạng diện rộng |
| **SOP** | Quy trình lặp lại tiêu chuẩn là gì? | Kiểm sức khỏe sau rollout |
| **Architecture/ADR** | Vì sao thiết kế như vậy? | Vì sao outbox bền bằng Room |
| **Release checklist** | Đủ điều kiện ship không? | AAB/IPA, ký, privacy, QA |
| **Incident record** | Chuyện gì thật sự xảy ra? | Timeline, impact, hành động |
| **Postmortem** | Học được gì để tránh lặp lại? | Root causes, actions, owners |
| **Handover note** | Ca sau cần biết gì ngay? | Alert đang mở, rollback block |

Một sự cố có thể sử dụng nhiều tài liệu, nhưng **đừng biến runbook thành bản sao không còn đồng bộ của mọi tài liệu khác**: dùng link/ID ổn định và nêu điều kiện áp dụng.

### 1.3. Runbook sống cùng sản phẩm

Mỗi khi nâng `targetSdk`, Xcode, thư viện auth/camera hoặc DB schema, các lệnh kiểm tra và nhánh khôi phục có thể thay. Runbook phải có **owner và lịch rà soát theo sự kiện** (release, incident, migration, policy change), không chỉ ngày viết ban đầu.

### 1.4. Không hứa làm được điều OS không cho

Android WorkManager và iOS BGTask chịu lịch/constraints/quota của OS; runbook không được hứa “tất cả job chạy chính xác sau 5 giây”. Tương tự, **không thể từ console server xóa ngay mọi Keychain item trên điện thoại offline**; cần hiểu phạm vi client/server trước khi hướng dẫn.

### 1.5. Ưu tiên an toàn dữ liệu

Khi gặp lỗi phiếu chưa đồng bộ, các hành động **clear storage, uninstall, destructive migration, xóa outbox hoặc đăng nhập U8 để thử sync phiếu U7** có thể làm mất dữ liệu không thể lấy lại. Runbook nên **ghi các thao tác cấm ở phần đầu**, trước khi đưa ra bất kỳ lệnh reset nào.

## 2. Tình huống xuyên suốt: Field Inspection

### 2.1. Ứng dụng và kiến trúc

Giả định **Field Inspection** là ứng dụng kỹ thuật viên thực địa:

- **Android:** Kotlin/Jetpack Compose, Room, WorkManager, Keystore, CameraX và location APIs.
- **iOS:** Swift/SwiftUI, SwiftData hoặc Core Data tùy bản, Keychain, BGTask/URLSession và camera/location.
- **Backend:** HTTPS API cho đăng nhập, dữ liệu phiếu, attachment upload và đồng bộ idempotent.
- **Offline-first:** ghi phiếu và outbox bền trước khi phát thông báo “Đã lưu trên máy”.
- **Thông báo:** Android notification channels/FCM và iOS APNs (theo hợp đồng thực tế).
- **Phiên:** access token ngắn hạn, refresh token rotation, server-side authorization theo account.

Các thành phần này là mô hình minh họa, không khẳng định mọi ứng dụng phải dùng toàn bộ các công nghệ nêu trên.

### 2.2. Fixture đào tạo

| Trường | Giá trị synthetic | Ý nghĩa kiểm thử |
| --- | --- | --- |
| App cũ | 1.8.0 | Binary trước nâng |
| App mới | 1.9.0 | Binary candidate |
| User A | U7 | Owner của dữ liệu ví dụ |
| User B | U8 | Test account isolation |
| Tổng phiếu | 1.000 | Dataset cố định |
| Outbox pending | 200 | Công việc chưa có trên server |
| Phiếu trọng yếu | INSP-0204 | Kiểm tra không mất draft |
| Local revision | 7 | Kiểm không ghi đè revision |
| Áp suất | 120 kPa | Đối chiếu trường nghiệp vụ |
| DB Android | Room v3 → v4 | Upgrade-in-place |
| Backend | API v1 + extension tương thích | Old/new client coexist |
| Host minh họa | api.example.invalid | Không phải API thực |

Mã `U7/U8`, phiếu, host và token dùng trong bài là giả; không dùng production PII hoặc token thật trong các phép thử.

### 2.3. Năm sự cố có thể chồng lên nhau

Giả sử ngay sau một bản cập nhật có các triệu chứng: Android startup crash tăng, iPhone không nhận push, 200 hàng đợi của U7 không đồng bộ, một số thiết bị hiện login loop, support nhận yêu cầu “tôi mất bản nháp”. Các triệu chứng **không mặc nhiên có cùng root cause**. Runbook phải tách tín hiệu/giả thuyết, ưu tiên bảo toàn dữ liệu và có đầu mối phối hợp.

### 2.4. Ranh giới dữ liệu

~~~mermaid
flowchart TD
    A["Người dùng U7"] --> B["Android/iOS UI"]
    B --> C["Local DB + outbox"]
    B --> D["Session manager / secure store"]
    C --> E["Background sync"]
    D --> E
    E --> F["HTTPS API"]
    F --> G["Server records + audit"]
    F --> H["Push delivery service"]
    H --> I["OS/device notification"]
    J["Telemetry redacted"] -. "client/server events" .-> B
    J -. "alerts" .-> K["On-call + runbook"]
~~~

Một lưu thành công **trên thiết bị** chưa bằng đồng bộ **lên server**; một push được backend gửi chưa chắc OS/thiết bị hiển thị. Phải đặt **điểm đo và tiêu chí xác nhận** tại từng ranh giới.

### 2.5. Bất biến không được phá khi xử lý

~~~text
INV-01: 1000 records thuộc U7 vẫn đọc được theo quyền.
INV-02: 200 pending operations không biến mất vì thao tác hỗ trợ.
INV-03: INSP-0204 revision=7, pressure=120 kPa còn nguyên nếu chưa sửa.
INV-04: Không chạy sync outbox U7 bằng credential U8.
INV-05: Không duplicate writes lên server do retry.
INV-06: Không plaintext tokens vào log, clipboard, ticket, screenshot.
INV-07: Không cho user "Đã đồng bộ" khi chỉ SavedLocal.
INV-08: Bất kỳ thao tác mất dữ liệu nào phải có authorization,
        recovery plan và chứng cứ phù hợp.
~~~

## 3. Ai sử dụng runbook và phạm vi trách nhiệm

### 3.1. Các vai trò chính

- **Incident Commander (IC):** điều phối sự cố, ưu tiên, quyết định nhánh xử lý và phân công; không nhất thiết là người debug giỏi nhất.
- **Android owner:** SDK/lifecycle/Room/WorkManager, crash/R8/native mapping, APK/AAB.
- **iOS owner:** Xcode/Swift/Keychain/BGTask, dSYM/entitlements, TestFlight/App Store.
- **Backend/Data owner:** API, token revocation, database, sync idempotency, server rollback/compatibility.
- **QA/device lab:** tái hiện trên device/OS/permissions/network, kiểm invariant.
- **Security/privacy:** điều phối nếu token/PII hoặc phân quyền bị ảnh hưởng.
- **Release/Operations:** tracks/canary/feature flags, khôi phục/phát bản hotfix.
- **Support/communications:** tiếp nhận user reports và gửi thông điệp đã duyệt, không tự can thiệp DB.

### 3.2. Quyền thao tác phải theo mức rủi ro

| Hành động | Mức | Ai thực hiện? |
| --- | --- | --- |
| Xem dashboard aggregate | Read-only | On-call được phân quyền |
| Đối chiếu app build/OS và logs redacted | Read-only | Dev/QA/Support theo scope |
| Bật flag giới hạn tính năng | Reversible | Release/IC theo chính sách |
| Pause staged rollout | Release action | Người có quyền store/release |
| Revoke token/session cụ thể | Security-sensitive | Auth/Security owner |
| Chỉnh server records/queue, xóa dữ liệu | High impact | Data owner + approval/audit |
| Đổi signing keys, xoá backup | Critical | Quản trị được ủy quyền, runbook riêng |

**Không đưa admin password, production API keys hoặc lệnh SQL destructive không có rào chắn vào runbook phát rộng.** Chỉ ghi tên vai trò, link đến vault/đường xin quyền và checkpoint phê duyệt.

### 3.3. Người trực không cần biết mọi hệ thống

Tài liệu nên chỉ rõ ở bước nào support được dừng, khi nào chuyển Android/iOS/backend/security; không buộc người nhận sự cố đoán quyền truy cập hoặc “ping tất cả nhóm” không có owner.

### 3.4. Một người làm IC, nhiều người xử lý chuyên môn

Trong sự cố lớn, tách **điều phối/thông tin liên lạc** khỏi **người sửa lỗi**, tránh người đang điều tra crash đồng thời cập nhật 5 kênh và quyết định rollout không có đối chiếu.

### 3.5. Chỉ có một nguồn sự thật cho trạng thái incident

Chọn incident ID, kênh chung và log timeline được cả đội dùng. Các chẩn đoán riêng nên dẫn link về record chung; nếu status ở support ticket nói “đã phục hồi” nhưng dashboard vẫn lỗi, phải kiểm và sửa thông tin chính thức.

## 4. Anatomy của một runbook hoàn chỉnh

### 4.1. Metadata bắt buộc

~~~yaml
# Example schema, not a file generated by this exercise.
runbookId: RB-MOB-SYNC-001
title: "Offline outbox tăng backlog sau cập nhật"
ownerTeam: "Mobile + Backend Sync"
primaryOnCall: "mobile-oncall"
escalation: ["backend-oncall", "security-if-privacy"]
reviewedAt: "YYYY-MM-DD"
revision: "v1"
appliesTo:
  platforms: ["Android", "iOS"]
  builds: "Fill actual affected builds"
  environment: "production-or-staging-as-authorized"
trigger:
  signal: "oldest_pending_age exceeds agreed SLO"
  duration: "Fill alert evaluation window"
severityGuidance: "SEV assigned from impact, not alert label alone"
lastVerifiedDrill: "NOT_RUN"
~~~

Đây là schema minh họa; thông tin người trực, số điện thoại, trang nội bộ, SLO và ngày review phải lấy từ **đội vận hành thật**, không tự suy từ tên module.

### 4.2. Phần nội dung theo thứ tự lúc đang khẩn cấp

1. **Trigger/symptom + exclusions**: điều kiện nào áp dụng, khi nào không.
2. **Safety banner**: điều không được làm; tình huống đòi approval.
3. **Immediate impact checks**: bao nhiêu user/OS/build, có data loss/security không.
4. **Read-only diagnostics**: dashboards, sanitized logs, reproducer.
5. **Decision tree**: client/back end/OS/third party/data.
6. **Mitigations**: thao tác ít rủi ro trước, có precondition/owner.
7. **Validation**: metric trở về, dữ liệu đúng, không tái phát.
8. **Rollback/roll-forward**: giới hạn binary/schema/contracts.
9. **Escalation/communication/handover**.
10. **Aftercare**: postmortem, test/drill và cập nhật runbook.

### 4.3. “Stop condition” đặt trước lệnh nguy hiểm

~~~text
STOP and escalate if:
  potential cross-account exposure or leaked credentials,
  any proposed action deletes unsynced local drafts,
  schema rollback has not been validated,
  server operation might duplicate user transactions,
  current binary/OS/tenant is not identified,
  evidence is insufficient to prove safe blast radius.
~~~

### 4.4. Mỗi thao tác cần 5 trường

**Precondition, actor/permission, exact action or reference, expected observation, abort/recovery condition.** Ví dụ “tạm dừng rollout” cần xác định track/build, người có quyền, số % cohort đã nhận, thao tác thực hiện qua kênh được duyệt và cách đo hệ quả; không chỉ ghi “Stop release”.

### 4.5. Cấu trúc ưu tiên người đang căng thẳng

Đưa **triệu chứng và đường xử lý 5 phút đầu** lên trên giải thích lý thuyết, tránh tài liệu 50 trang mà người trực phải đọc hết để tìm được “không uninstall app của user chưa sync”.

## 5. Bản runbook đầu trang cho ca trực

### 5.1. Mẫu “đọc trong phút đầu”

~~~text
RUNBOOK: RB-MOB-STARTUP-001
Applies: app 1.9.0+, Android/iOS where incident is confirmed
Owner: Mobile on-call
Risk: Startup crash; potential offline data inaccessible
DO NOT: uninstall/clear app data from affected user's device.

1. Confirm: crash-free launches and affected app build/OS/device.
2. Check: is this a client crash, login loop, or backend outage?
3. Preserve: user data and redacted crash evidence.
4. If release-correlated: inform IC and Release; evaluate pause.
5. If data loss/security possible: elevate severity immediately.
6. Reproduce on synthetic fixture; do not use customer secrets.
7. Mitigate within approved scope; measure before closing.

Escalation: release-oncall / Android or iOS owner / data owner.
Closure: metric stable, customer journey works, handover recorded.
~~~

### 5.2. Đầu vào bắt buộc khi tiếp nhận report

- **App:** app version/build number, channel/track, thời điểm cập nhật gần nhất.
- **Platform:** Android OS/API hoặc iOS version; model hoặc device class nếu được phép.
- **Scope:** một thiết bị, một app build, một OS cohort hay toàn bộ hệ thống.
- **Symptom:** thao tác người dùng, expected vs actual, mã lỗi không nhạy cảm.
- **Network:** offline/Wi-Fi/cellular, backend health và thời điểm phát sinh.
- **State:** fresh install hay upgrade-in-place; dữ liệu chưa đồng bộ, permissions và session state.
- **Evidence:** crash ID, sanitized correlation ID, timestamps kèm timezone, test fixture.

Không yêu cầu người dùng gửi token, password, toàn bộ DB, ảnh tài liệu nhạy cảm, tọa độ chính xác hoặc screenshot có PII để “debug nhanh”.

### 5.3. Một báo cáo cần phân biệt “không dùng được” và “bị mất”

Không mở được màn danh sách sau update **chưa chứng minh** dữ liệu bị xóa. Có thể lỗi migration mở DB, auth chưa sẵn sàng hoặc query không render. Ngược lại, “app mở bình thường” **không chứng minh** 200 pending records còn nguyên. Kiểm bằng dữ liệu/metadata và test có kiểm soát, tránh thông báo quá chắc chắn.

### 5.4. Quy tắc đầu tiên: làm ít thay đổi nhất đủ để giảm tác động

Pause rollout hoặc tắt feature mới có thể hạn chế tác hại nhanh và ít rủi ro hơn deploy backend hotfix chưa test. Nhưng nếu flag không được tải trước startup crash, nó không đủ; phải chọn mitigation dựa trên **failure boundary thực**.

### 5.5. Tách “sự cố đã giảm” khỏi “lỗi gốc đã sửa”

Giảm rollout từ 20% về pause có thể ngăn thêm installs nhưng những máy đã cập nhật **vẫn có thể crash**. Trạng thái thích hợp: **Mitigated / partially contained**, không tự đánh **Resolved** khi chưa chứng minh recovery cho cohort đã bị ảnh hưởng.

## 6. Khả năng quan sát: các tín hiệu cần có trước sự cố

### 6.1. Vì sao không chờ tới lúc user gửi screenshot?

Crash, ANR, memory kills, startup latency và worker backlog có thể xảy ra trên nhiều thiết bị trước khi support nhận tin. Vận hành nên có **telemetry tối thiểu, riêng tư, đủ phân tầng** để biết vấn đề phát sinh ở build/OS/cohort nào và có vượt ngưỡng phục vụ không.

### 6.2. Tín hiệu client

| Tín hiệu | Android | iOS | Lưu ý |
| --- | --- | --- | --- |
| Crash | Stack traces, Android vitals/Crash reporting | Crash reports/TestFlight/MetricKit khi có | Symbols đúng build |
| ANR/hang | Android ANR/vitals | Hang diagnostics/MetricKit | Định nghĩa/nguồn khác nhau |
| Startup | TTID/TTFD/app-ready marker | XCTest/MetricKit/custom ready marker | Không ghép metric khác nghĩa |
| Frame jank | Frame metrics/Perfetto | Instruments/hitch metrics | Refresh rate và app context |
| Memory | OOM/low memory, allocations | Jetsam/memory diagnostics | Không chỉ một peak |
| Local save | Durable commit latency/failure | DB/store commit events | Không log phiếu |
| Sync | Pending count/oldest age/retry status | Outbox + system scheduling | Không log token |
| Notification | Permission, app receipt, click | Authorization, receipt handling | Push sent ≠ shown |
| Auth | Refresh success/invalid grant/re-auth | Keychain access/error class | Redact credentials |

### 6.3. SLI là số đo, SLO là mục tiêu

**SLI (Service Level Indicator)** mô tả mức dịch vụ đang có; **SLO (Service Level Objective)** đặt mức mong muốn trong khoảng thời gian cụ thể. Ví dụ “tỷ lệ lưu phiếu local thành công” nên có **denominator** là số thao tác lưu hợp lệ, không phải số lần app mở.

\[
\text{Local save success rate}=
\frac{\text{số lần ghi DB+outbox commit thành công}}
{\text{số ý định lưu hợp lệ}}\times100\%.
\]

Một callback hiển thị toast trước commit **không** được tính là “lưu thành công”.

### 6.4. Các SLI gợi ý

~~~text
Crash-free sessions:
  1 - (sessions with crash / eligible sessions)
Open-detail latency:
  time from tap to required fields and preview ready
Local save success:
  committed DB+outbox writes / valid save attempts
Sync completion:
  operations accepted/reconciled / eligible operations
Oldest outbox age:
  now - createdAt of oldest eligible pending operation
Auth refresh success:
  successful rotations / eligible refresh attempts
Push delivery quality:
  separate server accepted, APNs/FCM result,
  device receipt/visible notification when measurable
~~~

**Eligible** phải được định nghĩa: outbox đang offline không có cơ hội sync chưa giống lỗi service. Nhưng không được loại toàn bộ offline cohort để che SLO UX; báo riêng **age of pending tasks** và tỷ lệ user bị chặn thực hiện công việc.

### 6.5. Minh họa rate và mẫu số

Giả định **không phải số liệu production**:

~~~text
App 1.8.0: 9,500 daily devices, 95 devices with ANR -> 1.0%.
App 1.9.0:   500 daily devices, 10 devices with ANR -> 2.0%.
~~~

Chỉ so số thô 10 vs 95 sẽ sai vì cohort khác cỡ. Cũng không tự quy mọi chênh lệch cho bản 1.9.0: cần phân tầng OS/device/network/adoption và xem cách đo “devices with ANR” nhất quán.

### 6.6. Phân tầng theo build và hệ sinh thái

Tối thiểu: app build, OS/API, device memory class/model khi được phép, install path (fresh/upgrade), network state và feature flag. Nếu crash chỉ ở arm64 sau SDK camera upgrade, trung bình toàn platform có thể che mức nghiêm trọng. **Giữ quyền riêng tư:** chỉ thu thiết bị/nhóm có nhu cầu vận hành rõ và chính sách cho phép.

### 6.7. Traces có IDs nhưng không chứa secret

~~~text
event=sync.retry_scheduled
client_build=1.9.0
platform=android
operation_id=op-82
account_bucket=opaque-anonymous
reason=network_unavailable
attempt=2
pending_age_bucket=30-60m
~~~

Không ghi `Authorization`, raw refresh token, ảnh/áp suất/địa chỉ người dùng hoặc đầy đủ bản ghi vào telemetry. `operation_id` phải được thiết kế để không tiết lộ PII và có retention.

### 6.8. Android symbols: hai bộ giải mã khác nhau

Stack Kotlin/Java bị R8 obfuscation cần **mapping** đúng `versionCode/build`; native crashes cần symbols theo **ABI/build ID**. Nếu không lưu artifacts, một crash “at a.b.c” có thể không điều tra được. Không upload mapping build A để giải crash build B.

### 6.9. iOS dSYM và distribution

iOS crash stack cần dSYM **đúng archive UUID**, bao gồm framework binary nếu cần; TestFlight/App Store reports có thể đến chậm. Build number/commit/OS và symbolication status phải được ghi rõ. Đừng quyết định đã hết crash chỉ vì dashboard chưa nhận đủ báo cáo.

### 6.10. Tín hiệu phải dẫn tới hành động

Một dashboard có 100 biểu đồ nhưng không có **ngưỡng đánh giá, người nhận, playbook và lịch xem** không phải observability hữu dụng. Mỗi alert quan trọng cần liên kết runbook, nguyên tắc lọc noise, owner và đường escalation.

## 7. Cảnh báo và mức độ sự cố (severity)

### 7.1. Mức độ dựa trên tác động, không chỉ loại lỗi

Một exception HTTP 401 có thể là refresh thông thường nếu app recovery ngay; cùng 401 nhưng khiến **mọi user mất phiên** là sự cố nặng. Một crash chỉ trên một bản thử nghiệm nội bộ khác với data loss trong nhóm nhân viên đang làm việc ngoài hiện trường.

### 7.2. Bảng phân loại ví dụ

| Mức | Tình huống mẫu | Hành động |
| --- | --- | --- |
| **SEV-1** | Mất dữ liệu người dùng rộng, lộ token/tenant, toàn bộ core flow dừng | IC ngay, security/data owner, dừng phát hành/contain |
| **SEV-2** | Nhóm lớn user không đăng nhập/sync, crash tăng mạnh sau release | On-call phối hợp, mitigation, cập nhật stakeholder |
| **SEV-3** | Tính năng phụ lỗi với fallback còn hoạt động, cohort nhỏ | Owner điều tra có hạn xử lý |
| **SEV-4** | Lỗi hiển thị nhẹ, không mất dữ liệu/khả năng dùng | Backlog có owner/ưu tiên |

Các mức **SEV-1..4 chỉ là chính sách minh họa**, không tự là quy định thực tế; tổ chức phải định nghĩa impact, thresholds, thời gian phản ứng và người được gọi riêng. Khi nghi **privacy/data loss**, ưu tiên bảo vệ và nâng mức đánh giá ngay cả trước khi có số lượng user chính xác.

### 7.3. Những câu hỏi để phân loại

1. Có mất dữ liệu, rò credentials hoặc truy cập chéo tài khoản không?
2. Người dùng còn hoàn thành core journey không?
3. Bao nhiêu account/devices bị ảnh hưởng, theo build/OS?
4. Lỗi có phát triển theo rollout hay không?
5. Có workaround an toàn không?
6. Sự cố có liên quan đến backend/provider toàn cục không?
7. Có hạn xử lý nghiệp vụ, quyền riêng tư hoặc an toàn con người không?

### 7.4. Severity có thể thay đổi

Bắt đầu SEV-3 vì một nhóm Android API 26 crash; sau đó phát hiện tất cả users API 26 đều mất 200 pending khi uninstall theo hướng dẫn support → cần nâng severity và thông báo. Không coi mức ban đầu là nhãn bất biến.

### 7.5. Threshold và cảnh báo chống false-positive

Rate spike chỉ có 2 events trong 3 devices có thể rất nhiễu; ngược lại lỗi mất dữ liệu từ **một** user cũng có thể rất nghiêm trọng. Kết hợp rate + minimum volume + error budget + **hard safety triggers**; không cần chờ đủ N samples khi có bằng chứng leak/privacy.

### 7.6. Alert routing

| Alert | First responder | Escalation |
| --- | --- | --- |
| Android launch crash tăng sau rollout | Android on-call | Release/IC |
| iOS crash/hang tăng | iOS on-call | Release/IC |
| Server sync 5xx/latency | Backend on-call | Mobile/Data |
| Outbox oldest age tăng | Mobile + backend | Data/IC |
| Auth invalid_grant tăng | Auth/backend | Security/mobile |
| PII/token leak indicator | Security on-call | IC/Privacy/legal theo policy |
| Push delivery lệch theo OS/build | Notifications owner | Mobile/platform/vendor |

### 7.7. Alert phải nêu kỳ vọng xác minh

“Crash rate high” là thiếu. Mẫu tốt: “App 1.9.0 Android API 35: crash-free sessions giảm dưới SLO qua hai cửa sổ giám sát; kiểm `RB-MOB-STARTUP`, so cohort baseline, xem signed build và release flags”. Ngưỡng cụ thể phải lấy từ SLO của tổ chức.

### 7.8. Tránh alert fatigue

Một backend outage có thể gây đồng thời 20 alerts client. Dùng correlation/suppression hợp lý để không gọi 20 người cho cùng root signal, **nhưng không suppress hard alerts** như data loss hoặc token leak.

## 8. Vòng đời incident từ phát hiện đến đóng

### 8.1. Sơ đồ vận hành

~~~mermaid
flowchart TD
    A["Alert hoặc báo cáo user"] --> B["Xác minh tín hiệu và phạm vi"]
    B --> C{"Có rò dữ liệu / mất dữ liệu?"}
    C -->|Có hoặc nghi ngờ đáng tin| D["Contain + IC + Security/Data"]
    C -->|Chưa thấy| E["Phân loại impact / SEV"]
    D --> E
    E --> F["Read-only diagnostics và giả thuyết"]
    F --> G{"Có mitigation an toàn?"}
    G -->|Có| H["Approval + thao tác + ghi log"]
    G -->|Không| I["Escalate; isolate; chuẩn bị hotfix"]
    H --> J["Đối chứng: user flow + metrics + dữ liệu"]
    I --> J
    J --> K{"Đã phục hồi và ổn định?"}
    K -->|Chưa| F
    K -->|Có| L["Thông báo + handover + aftercare"]
    L --> M["Postmortem / action tracking / runbook update"]
~~~

### 8.2. Bảy bước chính

1. **Detect:** từ alert, user report hoặc post-release monitoring.
2. **Acknowledge & own:** lập incident ID, IC/owner, thời điểm nhận.
3. **Assess:** xác định impact, SEV, phạm vi, data/security.
4. **Mitigate:** dừng tác hại bằng hành động ít rủi ro, ghi preconditions.
5. **Investigate & remediate:** xác minh root cause/hotfix.
6. **Validate & communicate:** người dùng hoàn thành được flow, metrics ổn.
7. **Review & handover:** timeline, action items, runbook updates.

### 8.3. Timeline phải tách biết và chưa biết

~~~text
2026-12-15 09:10 +07  Alert crash build 1.9.0 triggered.
2026-12-15 09:14 +07  IC assigned; impacted cohort UNKNOWN.
2026-12-15 09:20 +07  Evidence: API 35 launch failures on 1.9.0.
2026-12-15 09:28 +07  Decision: pause rollout (authorized operator).
2026-12-15 09:44 +07  New installs reduced; existing affected unresolved.
2026-12-15 10:02 +07  Synthetic reproduction confirms crash path.
~~~

**Đây là timeline giả định để học**, không phải sự cố xảy ra. Luôn ghi timezone hoặc timestamp chuẩn, phân biệt “đã xác minh” với “giả thuyết”.

### 8.4. Decision log

Mỗi hành động quan trọng cần: **ai đề nghị, lý do, bằng chứng, ai phê duyệt, thời điểm, expected impact và observed result**. Ví dụ feature flag disable có thể giúp một screen nhưng làm mất chức năng chụp ảnh: phải ghi tradeoff, users affected và hướng dẫn thay thế.

### 8.5. Đóng incident không đồng nghĩa hoàn thành postmortem

Có thể đánh **Resolved** khi service ổn và core flow phục hồi, trong khi root cause investigation/hardening còn mở với deadline/owner. Đừng để “incident closed” làm quên pending action items.

### 8.6. Các trạng thái hữu ích

~~~text
DETECTED -> ACKNOWLEDGED -> INVESTIGATING -> MITIGATING
-> MONITORING -> RESOLVED -> REVIEW_PENDING -> CLOSED

If impact reappears: REOPEN or create related incident,
not silently overwrite original timeline.
~~~

### 8.7. Đừng coi action chưa xác minh là thành công

“Đã restart API” là một thao tác; chưa chứng minh auth/sync đã hồi phục. Runbook phải yêu cầu hậu kiểm bằng successful end-to-end flow và error rates, có mẫu số/thời gian đủ tin cậy.

## 9. Phân biệt nguyên nhân client, OS, backend và SDK

### 9.1. Ma trận câu hỏi nhanh

| Tín hiệu | Khả năng liên quan | Kiểm đầu tiên |
| --- | --- | --- |
| Chỉ build 1.9.0 lỗi, backend chung khỏe | Client regression | Release diff + crash symbols |
| Mọi builds báo 503 cùng giờ | Backend/provider | Server health/errors/correlation |
| Chỉ một OEM/Android API lỗi camera | Device/OS/SDK | Physical reproducer, permissions/ABI |
| Chỉ TestFlight, debug ổn | Signing/entitlement/env | Signed binary + profiles |
| Chỉ sau schema upgrade không uninstall | Migration/data | Legacy fixture + store version |
| Chỉ sau reboot trước first unlock | Secure storage availability | Android/iOS protection states |
| Chỉ khi network switching | Retry/timeout/sync | Correlation + idempotency + network shaping |
| Push gửi thành công nhưng không hiển thị | Permission/OS/display policy | Per-stage delivery checks |

**Đây là hướng điều tra**, không phải chẩn đoán chắc chắn. Lỗi backend vẫn có thể chỉ ảnh hưởng app mới nếu app mới gọi endpoint khác; cần bằng chứng.

### 9.2. Golden signals của backend

Latency, traffic, errors, saturation giúp phát hiện hạ tầng. Với app mobile, bổ sung **offline queue age, auth refresh, upload completion và client crash-free sessions**; backend healthy không đồng nghĩa app unusable vì Keychain locked hoặc navigation lỗi.

### 9.3. Correlation ID

Một client `operationId` giúp đối chiếu local outbox → server acceptance → reconciliation. Nhưng correlation ID không nên là token/PII và không được ghi vào HTTP URL public có thể lộ. Chọn ID unique theo contract và retention.

### 9.4. Đối chứng theo bản và OS

Nếu A 1.8.0 trên cùng thiết bị/OS/cùng fixture hoạt động, B 1.9.0 lỗi, ưu tiên điều tra diff. Nếu cả A/B cùng lỗi lúc backend outage, xem server first. **Không reinstall/downgrade trên thiết bị user có unsynced data** để “so nhanh”.

### 9.5. Phân biệt missing evidence với negative evidence

Crash không có stack vì dSYM chưa upload ≠ không có crash. Worker không emit telemetry vì offline ≠ worker không chạy. Runbook nên ghi **Unknown/Not observed** thay vì “PASS”.

## 10. Runbook A — Crash hoặc ANR/hang sau bản phát hành

### 10.1. Khi nào kích hoạt?

Crash-free sessions giảm đáng kể so baseline, ANR/hang tăng, support báo app đóng ngay khi mở hoặc màn treo không thao tác được. Đánh giá theo **app build, OS, hardware, install path và thời điểm rollout**, không chỉ toàn bộ users.

### 10.2. Safety precondition

Không yêu cầu người dùng có 200 pending outbox **uninstall app, clear storage hoặc xóa cache DB**. Có thể xóa **cache tái tạo được** trên thiết bị test nếu scenario cần, nhưng phải tách nó khỏi user data và tệp mã hóa.

### 10.3. Bước triage không phá hủy

1. Xác nhận release artifact ID/`versionCode` hoặc iOS build number.
2. Xem crash signature, stack symbols, app startup state và occurrence distribution.
3. Xác định xảy ra ở cold start, after login, open detail hay camera path.
4. Phân biệt Java/Kotlin exception, native crash, OOM, ANR; iOS crash, hang hoặc jetsam.
5. So thời điểm với rollout, backend deploy, vendor SDK/OS update.
6. Reproduce trên synthetic dataset và cùng OS/build, không động đến máy khách.

### 10.4. Android: R8 và native symbols

Khi stack ở `a.b.c`, lấy mapping đúng build; nếu `SIGSEGV` trong `libcamera.so` hoặc vendor codec, cần native symbols đúng ABI/build ID. **Đừng đọc một stack không được symbolicate rồi sửa ngẫu nhiên class đầu tiên**. Kiểm có phải native library thiếu ABI, permission denial hoặc race lifecycle.

### 10.5. Android: ANR

ANR thường cần thread traces/scheduling evidence, không chỉ Java exception. Kiểm block main thread, heavy DB/Keystore I/O, synchronously waiting network, binder calls, deadlocks và startup initialization; dùng Android vitals, system trace/Perfetto phù hợp. Không “fix” bằng tăng timeout tùy tiện hoặc bỏ dữ liệu.

### 10.6. iOS: crash, hang và jetsam

Kiểm dSYM đúng UUID, exception/signal, OS/device conditions, last foreground/background state. Jetsam/low-memory kill có thể không tạo crash stack như exception thông thường; đối chiếu memory/MetricKit và OS reports. Không gộp mọi app termination thành “Swift exception”.

### 10.7. Biến thể khi lỗi chỉ ở upgrade-in-place

Nếu fresh install B hoạt động nhưng A→B crash, nghi local schema/legacy preferences/Keychain namespace. Test trên legacy fixture giữ data; không xóa DB để “chứng minh B đã sửa”.

### 10.8. Biện pháp giảm thiểu

| Giả thuyết đã xác minh | Hướng hợp lệ | Ranh giới |
| --- | --- | --- |
| Feature mới gây crash sau màn chính | Tắt feature bằng flag có fallback | Flag phải áp trước crash path |
| Camera SDK crash theo device | Disable mode mới, fallback picker nếu đúng product | Giữ khả năng công việc |
| Migration crash startup | Dừng rollout, build hotfix đọc DB cũ/mới | Không destructive reset |
| Backend payload mới làm parser crash | Server phục hồi backward-compatible payload | Đừng bỏ fields quan trọng |
| Crash do native ABI thiếu | Fix/repackage native artifact, phát hotfix | Không giả có thể patch .so trên thiết bị đã cài |

### 10.9. Hậu kiểm

Phải xác minh **core journey**: mở danh sách 1.000 phiếu, mở INSP-0204, lưu local, không mất 200 pending, kiểm auth/account, crash/ANR rate trên cohort và cold-start latency. Một test mở màn login trên emulator là chưa đủ.

### 10.10. Escalation

Nếu có dữ liệu mất, auth/bảo mật hoặc crash trên đa số core users: IC + Data/Security + Release. Nếu chỉ một thiết bị/vendor specific: Android/iOS owner + device lab/vendor support với artifacts không chứa PII.

## 11. Runbook B — Login loop và thông tin xác thực không truy cập được

### 11.1. Triệu chứng

Người dùng nhập đăng nhập, app trở lại login screen; refresh token liên tục `invalid_grant`; Android báo key unavailable hoặc iOS Keychain `errSecInteractionNotAllowed`, đặc biệt sau reboot/restore/SDK update.

### 11.2. Phân tầng lỗi

| Dấu hiệu | Nhánh điều tra |
| --- | --- |
| Server 401/invalid_grant | Token expiry/rotation/revocation/reuse |
| Android `KeyPermanentlyInvalidatedException` | Auth-bound Keystore policy |
| Android ciphertext restore mất key | Backup device migration/re-auth |
| iOS item unavailable trước first unlock | Accessibility/lock state |
| iOS missing entitlement | Signing/Keychain access groups |
| Deep link callback không về app | Browser/app links/universal links |
| Chỉ một user sau account switch | Session generation/stale callback |
| Toàn bộ users cùng giờ | Auth provider/backend/clock/config |

### 11.3. Điều không làm

Không yêu cầu user gửi password, OTP, raw token, exported Keychain dump hoặc access token header. Không ghi refresh token vào SharedPreferences/UserDefaults plaintext “tạm cho dễ debug”. Không xóa toàn bộ local phiếu để sửa login.

### 11.4. Triage an toàn

1. Xác định accountRef dưới dạng opaque ID, app build, OS, install/restore path.
2. Xem sanitized auth/error codes và backend session events tương ứng.
3. Kiểm có refresh storm/reuse detection hoặc 401 từ endpoint cụ thể.
4. Đối chiếu OS locked/first-unlock state và item/key accessibility policy.
5. Kiểm callback redirect/PKCE flow và session generation khi browser trở lại.
6. Quyết định retry sau unlock hay **re-authentication** theo nguyên nhân.

### 11.5. Error taxonomy tối thiểu

~~~text
CredentialAbsent          -> sign in if session required
CredentialTemporarilyLocked -> wait/retry after unlock
CredentialInvalidated     -> recover by re-auth
RefreshTokenRevoked       -> stop refresh loop; re-auth
NetworkUnavailable        -> offline mode/controlled retry
AuthServerUnavailable     -> circuit/backoff; notify status
StaleSessionGeneration    -> drop callback, no reactivation
SigningEntitlementError   -> build hotfix or correct distribution
~~~

### 11.6. Token rotation race

Hai concurrent refresh calls có thể dùng cùng T1; khi backend rotate, request còn lại bị reject và ghi đè state. Kiểm **single-flight**, snapshot generation, persist T2 trước publish, xử lý timeout khi server đã có thể rotate. Không retry T1 vô hạn chỉ để “vượt 401”.

### 11.7. U7→U8

Nếu U7 logout và U8 login trước khi callback U7 về, không ghi credentials hoặc data U7 vào slot U8. Một test read-only trên synthetic accounts cần xác minh HTTP client, cache, outbox và UI đều dùng **generation hiện hành**. Đây là hard security gate.

### 11.8. Hậu kiểm

User có thể login qua browser/app callback, refresh hoạt động khi network cho phép, logout không tái kích hoạt phiên cũ, server kiểm issuer/audience/tenant, local drafts không bị xóa. Với Keychain/Keystore restore cần test thiết bị thật; giả lập/fake không chứng minh hardware policies.

## 12. Runbook C — Hàng đợi offline không đồng bộ

### 12.1. Nhận biết

`pending_outbox_count` hoặc `oldest_pending_age` tăng, người dùng thấy “Đã lưu trên máy” nhưng không thấy “Đã đồng bộ”, server không có `operationId` tương ứng. Đừng coi mọi backlog khi **thiết bị offline có chủ đích** là lỗi worker.

### 12.2. State machine vận hành

~~~mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> SavingLocal: Tap Save
    SavingLocal --> Pending: DB and outbox commit
    SavingLocal --> SaveFailed: DB commit failure
    Pending --> Sending: Network + OS constraints allow
    Sending --> Synced: Server accept and reconcile
    Sending --> Pending: Retryable network/server failure
    Sending --> Conflict: Revision mismatch / 409
    Sending --> Reauth: Credentials unavailable/revoked
    Reauth --> Pending: Same account authenticated again
~~~

### 12.3. Safety banner

**KHÔNG:** clear app storage, reinstall, xóa queue, gọi server “mark everything synced”, đổi outbox U7 sang U8, tự tăng revision hoặc retry vô hạn không có idempotency. Có thể có dữ liệu **chưa bao giờ ra khỏi thiết bị**.

### 12.4. Điều tra theo ranh giới

1. **Local save:** có row và outbox command được commit cùng transaction?
2. **OS scheduling:** WorkManager/BGTask có đủ constraints/cơ hội chạy?
3. **Credentials:** app có phiên đúng account/generation, key accessible?
4. **Network/API:** timeout, TLS/5xx, rate limit, captive portal?
5. **Server acceptance:** operation ID đã được lưu chưa?
6. **Reconciliation:** client cập nhật local sync status đúng sau xác nhận?

### 12.5. Bảng phân loại lỗi

| Phản hồi | Có thể retry? | Hướng |
| --- | --- | --- |
| Network offline/timeout | Có, theo hợp đồng | Backoff + jitter, idempotency |
| HTTP 429 | Có khi server hướng dẫn | Tôn trọng Retry-After/limits |
| HTTP 5xx | Có kiểm soát | Tránh retry storm |
| 401 access expired | Refresh single-flight | Reauth nếu permanent |
| `invalid_grant` | Không với token cũ | Reauth, không reuse vô hạn |
| HTTP 409 revision conflict | Không retry y nguyên mù | Resolve conflict theo nghiệp vụ |
| HTTP 400 invalid payload | Thường cần sửa data/client | Terminal classification, user guidance |
| Server commit, response lost | Unknown | Reconcile bằng idempotency key |

Status codes chỉ có nghĩa khi phù hợp API contract; backend có thể dùng error codes riêng. **Không tự giả mọi 4xx đều terminal hoặc mọi 5xx đều an toàn để retry mãi**.

### 12.6. Mẫu truy vấn diagnostic read-only

~~~sql
-- Synthetic schema for illustration. Do not run on production DB
-- without data-owner approval; never dump token or user PII.
SELECT sync_status, COUNT(*) AS item_count
FROM outbox
WHERE account_ref = 'opaque-U7'
GROUP BY sync_status;
~~~

Đây là **SQL mô hình**, không biết schema production. Trên thiết bị người dùng, lấy telemetry aggregate hoặc chẩn đoán được consent/ủy quyền; không yêu cầu xuất raw SQLite chứa dữ liệu cá nhân.

### 12.7. Server check

Với `op-82`, kiểm server đã nhận/commit operation nào, idempotency key và revision ra sao. Nếu response bị mất sau commit, client phải reconcile thay vì gửi yêu cầu tạo bản ghi mới. Không “đánh dấu pending thành synced” mà thiếu bằng chứng server acceptance.

### 12.8. Khi offline thật

UI phải phân biệt SavedLocal với Synced. Có thể chỉ dẫn người dùng giữ ứng dụng/dữ liệu và kết nối mạng khi có thể; OS có thể trì hoãn background work, không hứa đồng bộ ngay. Nếu SLO yêu cầu user-initiated sync, thiết kế có thao tác foreground được kiểm thử.

### 12.9. Hậu kiểm cho fixture

Trước và sau mitigation:

~~~text
Before: U7 has 1000 records; 200 pending.
Action: Restore network + allow legitimate worker scheduling.
After: Server contains exactly corresponding accepted operations.
       Client marks only accepted operations Synced.
       No duplicate records; conflicts handled explicitly.
       INSP-0204 pressure 120 kPa, localRevision 7 consistent.
~~~

Các số ở đây là điều kiện **để test**, không phải số liệu hiện trường đã quan sát.

### 12.10. Điều kiện đóng

Backlog age/rate trở về trong mục tiêu theo cohort, operations không trùng/mất, account/credential path an toàn, có monitor tiếp cho users offline dài ngày. Nếu chỉ trên máy đã có mạng phục hồi, user còn offline chưa được giải quyết hoàn toàn.

## 13. Runbook D — Database migration và file đính kèm sau nâng cấp

### 13.1. Tín hiệu

Fresh install 1.9.0 chạy, nhưng cập nhật 1.8.0→1.9.0 crash/không mở được phiếu; Room báo migration missing, SwiftData/Core Data store error, attachments không thấy hoặc pending outbox biến mất.

### 13.2. Tình huống có nguy cơ mất dữ liệu không thể phục hồi

Vì 200 pending có thể chưa từng được gửi lên server, **không chạy destructive migration, clear data hoặc uninstall** trên user device. Dừng rollout nếu suspect data loss/irreversible write và chuyển Data owner/IC.

### 13.3. Chẩn đoán an toàn

1. Phân biệt fresh install vs upgrade-in-place; app/data version, DB schema.
2. Xác minh migration scripts, Room schemas, Core Data/SwiftData model changes.
3. Dùng **legacy fixture tạo từ build cũ**, không dùng clean DB của code mới.
4. Kiểm row counts, PK/FK, relationships, outbox and account partition.
5. Kiểm attachment file references/checksums; DB transaction không bao filesystem.
6. Fault-inject process kill giữa migration trên synthetic dataset.

### 13.4. Ví dụ migration Android

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_3_4 = object : Migration(3, 4) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE inspection " +
            "ADD COLUMN last_local_edit_at INTEGER NOT NULL DEFAULT 0"
        )
    }
}
~~~

Đây là **ví dụ minh họa** phụ thuộc schema, Room version và semantics `DEFAULT 0`. Không copy vào production nếu entity/schema/column không khớp hoặc timestamp 0 không hợp lý; cần migration test có golden data.

### 13.5. iOS persistence

SwiftData/Core Data migrations và availability theo deployment target khác Room. Kiểm model version, mappings, unique constraints, store open errors, file coordination/backups. Không dùng SQL Android để “sửa nhanh” Core Data store iOS.

### 13.6. Phục hồi và rolling forward

Nếu DB đã chuyển v3→v4, bản 1.8.0 có thể không hiểu v4. Dừng rollout chưa update, phát hotfix 1.9.1 tương thích schema v4/v3, hoặc dùng downgrade strategy **chỉ nếu đã thiết kế/test**. Không hướng dẫn người dùng cài APK/IPA cũ rồi tự xóa DB để chạy được.

### 13.7. Hậu kiểm dữ liệu

| Bất biến | Giá trị fixture |
| --- | --- |
| Inspection rows | 1.000 |
| Pending outbox | 200 trước khi sync |
| Phiếu INSP-0204 | Revision 7, 120 kPa |
| Tệp ảnh | Checksum không đổi |
| Owners | U7 không lẫn U8 |
| Local save mới | Durable sau process death |
| Sync sau nâng | Idempotent, không bỏ conflicts |

### 13.8. Escalation và communication

Nếu “phiếu biến mất” chỉ vì query/filter/UI load fail, chưa khẳng định data lost; support nên nói “chúng tôi đang kiểm tra khả năng truy cập dữ liệu” cho tới khi có kết luận. Nếu đã xác minh mất dữ liệu, kích hoạt incident data/security, retention/notification policy của tổ chức.

## 14. Runbook E — Push notification không đến hoặc hiển thị sai

### 14.1. Phân rã đường đi

~~~text
Business event -> backend enqueue -> APNs/FCM accepted
-> device connected/eligible -> OS delivery behavior
-> app/extension handler -> permission/channel/UI presentation
-> user interaction/deep link -> data refresh
~~~

“FCM/APNs accepted” **không bằng “thiết bị đã hiển thị”**. OS Focus/notification settings, permission, app state, token rotation và quota có thể ảnh hưởng.

### 14.2. Android checks

- Runtime notification permission khi API yêu cầu.
- Notification channel importance/disabled state.
- FCM token registration/refresh và app install state.
- Foreground/background message handling theo payload.
- PendingIntent/deep link destination, account scope.
- SDK/target changes và battery/background policies.

### 14.3. iOS checks

- User authorization status, Focus/notification settings.
- APNs entitlement, production/sandbox environment, device token.
- Bundle ID/provisioning, push capabilities và payload validity.
- App state, notification service extension nếu có.
- Background remote notification không có cam kết chạy ngay.
- Tap navigation bảo đảm đúng signed-in account.

### 14.4. Hậu kiểm

Test synthetic message end-to-end: backend event ID, APNs/FCM response, device receipt **khi quan sát được**, permission/UI presentation, tap/deep link và data freshness. Không ghi “push đã đến” chỉ vì provider trả 200; không gửi phiếu nhạy cảm/token trong lock-screen payload.

### 14.5. Workaround

Nếu push không đến, app vẫn cần khả năng mở để tự refresh nội dung hoặc xem cache/offline. Không nên biến notification thành **nguồn sự thật duy nhất** của các phiếu.

## 15. Runbook F — Camera, location, media và quyền truy cập

### 15.1. Nhóm triệu chứng

Camera crash trên một ABI/OEM, ảnh bị xoay/EXIF sai, picker trả URI không còn quyền, location luôn unavailable, background location không cập nhật, người dùng chỉ cấp approximate/limited access.

### 15.2. Chẩn đoán theo các chiều

| Chiều | Phải kiểm |
| --- | --- |
| Device/OS | Model, API/iOS, camera hardware, OS permissions |
| App | Build/targetSdk/Base SDK/entitlements |
| SDK | CameraX/AVFoundation/media plugin version |
| Lifecycle | Open camera → background → resume |
| Storage | URI/file access lifetime, sandbox migration |
| Network | Upload complete/retry/idempotency |
| Privacy | Có thật cần precise location/ảnh gốc? |

### 15.3. Điều tuyệt đối tránh

Không cấp tất cả permissions thay user, không đổi GPS từ approximate thành precise bằng code giả, không chuyển ảnh/định vị khách vào logs/tickets, không yêu cầu người dùng gửi bản ghi có thông tin nhạy cảm chỉ để thử codec.

### 15.4. Mitigation được phép

Khi camera SDK native lỗi, có thể tắt mode nâng cao và dùng system picker/capture fallback nếu sản phẩm cho phép, hoặc phát hotfix vendor SDK. Cần giữ chất lượng ảnh bằng chứng và trạng thái phiếu. Khi location unavailable, hiển thị thông tin quyền rõ và cho đường nhập thủ công **nếu hợp đồng nghiệp vụ cho phép**, không tạo tọa độ giả.

### 15.5. Phần cứng thật là bằng chứng bắt buộc khi liên quan

Emulator/simulator giúp thử permission/lifecycle nhưng không tái hiện đầy đủ camera HAL, RF, thermal, chip GPS và vendor behavior. Test physical device tương ứng, ghi NOT_RUN nếu lab không có.

## 16. Runbook G — Backend outage, mạng chập chờn và xung đột

### 16.1. Triệu chứng

HTTP 503/504 tăng, API timeout, TLS handshake fail, vùng mạng di động không ổn định; user vẫn sửa phiếu offline nhưng lâu sync, hoặc backend trả 409 khi client reconnect.

### 16.2. Phân biệt lỗi có thể retry

- 5xx và timeout có thể retry **theo idempotency và giới hạn**, không phải vô hạn.
- 429 cần cân nhắc Retry-After/rate limit policy.
- 401 access expired có thể dùng refresh single-flight; permanent invalid grant cần reauth.
- 409 conflict cần merge/resolve theo domain; không ghi đè server bằng local revision cũ.
- TLS validation fail không được “sửa” bằng tắt certificate verification.

### 16.3. Khi response mất sau server commit

Client không biết `op-82` đã thành công hay chưa; kiểm server theo idempotency key/correlation trước khi gửi lại, hoặc dùng protocol đảm bảo dedupe. **Exactly-once effect** cần server contracts, không thể có chỉ bằng timeout retry của mobile.

### 16.4. Circuit/backoff phải bảo vệ người dùng

Giới hạn retry storms, dùng backoff/jitter và constraints; giữ outbox bền. Tuy nhiên một circuit breaker không được chặn **lưu local** nếu sản phẩm cho phép offline edits. Tách API failure khỏi DB transaction.

### 16.5. Communication

Thông báo thích hợp: “Dữ liệu đã lưu trên thiết bị; đồng bộ đang bị chậm và sẽ được thử lại theo điều kiện mạng.” Chỉ nói “đã đồng bộ” nếu có xác nhận. Nếu cần người dùng mở app để hoàn thành foreground flow, nêu rõ và không hứa OS background tự chạy ngay.

### 16.6. Hậu kiểm

Kiểm 200 pending được reconcile hoặc giữ trạng thái conflict có hướng xử lý; latency/error rate backend về baseline, không duplicate server rows, dữ liệu U7 đúng owner, support không hướng dẫn xóa app.

## 17. Runbook H — Tác vụ nền, pin, nhiệt và suy giảm hiệu năng

### 17.1. Nhóm hiện tượng

- Đồng bộ chỉ chạy khi mở app thay vì chạy nền.
- Android báo foreground service start exception, worker bị defer hoặc retry storm.
- iOS BGTask hiếm khi chạy trên máy có Low Power Mode.
- User báo máy nóng/pin tụt nhanh sau update.
- Scroll chậm/OOM khi danh sách có nhiều ảnh.

### 17.2. OS quyết định lịch nền

Android WorkManager và iOS BackgroundTasks có constraints, quotas và cơ chế do OS điều phối. **Không kết luận worker lỗi chỉ vì chưa chạy sau đúng 1 phút**. Ghi request schedule, constraints, state/last attempt, network/battery, app standby/lifecycle và pending age — tách khỏi deadline người dùng cảm nhận.

### 17.3. Battery drain phải đo theo cùng công việc

Một phiên chạy có CPU thấp nhưng retry liên tục hàng giờ có thể tiêu pin hơn. So **energy/100 operations hoàn tất**, số wakeups, network bytes, retries, backlog age và cùng screen brightness/thermal/network/device. Không suy “tiết kiệm pin 20%” từ % CPU đơn lẻ.

### 17.4. Android foreground service/target changes

Nếu target SDK mới gây exception, kiểm service type/permissions/launch context và các OS behavior changes tương ứng; dùng WorkManager hoặc supported API khi thích hợp. Không cố chạy foreground service vô thời hạn để vượt chính sách của OS.

### 17.5. iOS BGTask scheduling

Kiểm identifiers, entitlements, permitted identifiers, registration timing, OS scheduling constraints và user settings. Test user-visible outcome qua outbox state, không tạo kỳ vọng “BGTask chạy chính xác vào 02:00”.

### 17.6. Khi latency tăng

Tách startup, screen-ready, scroll p90, memory/OOM và database commit latency. Đối chiếu build, cache, compiler profile, device/OS và dataset. Nếu patch render chỉ 800/1.000 phiếu, tốc độ tăng là **dữ liệu thiếu**, không phải tối ưu.

### 17.7. Khi battery quá nóng

Dừng stress test khi lab device vượt safety thresholds của lab; không bắt user tiếp tục thao tác nguy hiểm. Ghi thermal state khi có thể, so release-like builds và phục hồi bằng patch giảm work/retry, không chỉ tăng battery permission.

### 17.8. Mitigation

- Giảm batch/concurrency, thêm backoff/jitter/idempotency.
- Bật feature flag để tắt preloading ảnh không thiết yếu.
- Cải thiện caching bounded theo memory class.
- Chuyển tác vụ không khẩn sang OS-supported constraints.
- Giữ core offline save, không bỏ pending queue.

### 17.9. Exit criteria

Đã có repeated measurements trên device tiers liên quan, crash/ANR không xấu, outbox age không vượt SLO, năng lượng trên cùng completed work phù hợp budget và user journey vẫn hoàn chỉnh.

## 18. Runbook I — Phát hành, dừng rollout và hotfix

### 18.1. Các câu hỏi đầu tiên

**Bản nào** đang ở internal/testing/production track? **Bao nhiêu người đã nhận?** Store có hỗ trợ pause/release controls nào cho track đó? Có backend/feature flag mitigation không? DB schema/token protocol đã thay bất tương thích với binary cũ chưa?

### 18.2. Tách bốn hành động khác nhau

| Hành động | Tác dụng | Giới hạn |
| --- | --- | --- |
| Pause rollout | Giảm phân phối **tiếp** của bản lỗi | Không hạ những máy đã update |
| Feature flag off | Tắt nhánh code được thiết kế hỗ trợ | Không giúp crash trước khi đọc config |
| Backend compatibility fix | Khôi phục payload/contract cho client | Không sửa app native crash |
| Roll-forward hotfix | Phát binary version mới sửa lỗi | Cần build/sign/store review/install |

### 18.3. Trạng thái sau pause

Nếu 8% users đã cài bản lỗi trước khi pause, không ghi “rollback completed”; ghi “rollout paused; 8% cohort remains on affected build” và có kế hoạch giảm tác động cho cohort đó. **Số 8% là ví dụ**, cần thay bằng dữ liệu store analytics thực.

### 18.4. Migration không tự hạ

Room v3→v4, SwiftData/Core Data model migration hoặc token rotation có thể không reversible. Khi issue phát sinh, cân nhắc hotfix đọc cả v3/v4 hoặc forward-only compatible solution; cài binary cũ có thể crash/mất quyền đọc DB. Thao tác downgrade trên user devices chỉ thực hiện nếu đã chứng minh an toàn và được phép bởi distribution policy.

### 18.5. Store-specific constraints

Google Play và App Store có release tracks, phased/staged rollout, versioning, review/approval, signing và rollout controls khác nhau, có thể thay theo thời gian. Runbook cần link **đúng UI/tài liệu chính thức được xác nhận** và người có quyền; không mô tả một nút hạ bản tức thì như cam kết chung cho cả hai.

### 18.6. Signed artifacts và truy vết

Ghi build ID/hash, source revision, AGP/Gradle/JDK/Xcode/Swift SDK, `versionCode`/build number, signing identity reference, mapping/dSYM/native symbols và track/cohort. Không lưu private signing key trong runbook.

### 18.7. Go/No-Go sau hotfix

Không chỉ kiểm crash ban đầu biến mất; test **fresh install và upgrade-in-place**, data integrity U7/200 pending, auth/session, permissions, camera, background, offline/reconnect và app stores. Tránh hotfix chữa startup nhưng phá DB migration.

### 18.8. Hoàn thành

Rate về target theo cohort/bản, users đã có binary lỗi có đường nhận update, backlog và support incidents giảm, communication được cập nhật; còn các máy offline sẽ cần theo dõi riêng khi quay lại.

## 19. Runbook J — Nghi rò token, dữ liệu cá nhân hoặc truy cập chéo tài khoản

### 19.1. Kích hoạt ngay khi có tín hiệu đáng tin

Ví dụ: HTTP logging in `Authorization`, crash attachments chứa refresh token, backend API trả dữ liệu U8 cho token U7, push payload lộ thông tin nhạy cảm trên lock screen. Đây là **safety incident**, không chờ crash rate tăng hoặc đủ 30 mẫu để cân nhắc containment.

### 19.2. Người chịu trách nhiệm

Security/Privacy và IC điều phối; Auth/backend owner xử lý token revocation/server authorization; mobile owner tìm client leak paths; Support gửi hướng dẫn đã duyệt. Không tự báo “không có dữ liệu bị lộ” khi chưa xác định logging retention và access logs.

### 19.3. Không làm trầm trọng bằng chứng

Không copy raw tokens/PII vào issue tracker, chat chung, screenshot, crash debugging hoặc test fixtures. Dùng **opaque incident IDs**, redact/preserve theo quy trình pháp lý/forensics của tổ chức và quyền truy cập tối thiểu; tránh xóa bằng chứng nếu retention/legal hold áp dụng.

### 19.4. Containment

Tùy nguyên nhân đã xác minh, có thể chặn endpoint, tắt log route, revoke token/session family, rotate compromised credentials, chặn cross-tenant reads và pause rollout. Các thao tác này có thể ảnh hưởng users hợp lệ; cần người có quyền, risk tradeoff, audit và thông điệp hỗ trợ.

### 19.5. Điều tra độ lan rộng

Kiểm các nguồn: app/client logging, proxies, analytics SDK, crash platform, backup artifact, CI logs, server audit, stores/version distribution. **Không suy từ một token trong test log rằng production cũng bị lộ**, nhưng cũng không loại trừ production khi pipeline tương tự.

### 19.6. Xác minh server authorization

~~~text
Given: synthetic token for account U7.
When: request /users/U8/inspections/INSP-0204.
Then: server refuses unauthorized access with no U8 data.
Also: same resource is properly accessible with allowed U8 scope.
~~~

Client Keychain/Keystore đúng không thay server authorization; một exploit direct API có thể bỏ qua mọi UI check.

### 19.7. Thông báo và báo cáo

Tuân theo incident disclosure/privacy/legal timelines **theo pháp luật và policy áp dụng**, không đoán thời hạn cụ thể từ bài học. Nhận diện affected users, data classes, timeline, containment, remaining risk và contact point. Không trình bày kết luận chắc chắn trước khi đã có đủ chứng cứ.

### 19.8. Hậu kiểm

Test không còn secret marker trong telemetry, revoke được xác nhận theo server, access control U7/U8 từ chối đúng, log retention/access đã xử lý theo policy, có regression test và postmortem.

## 20. Runbook K — Backup, restore, reinstall và mất khóa

### 20.1. Backup và restore không đồng nhất với login

Android app-private data có thể được backup/transfer theo cấu hình, trong khi Android Keystore key không tự migrate theo cách giải mã được ciphertext cũ. iOS Keychain `ThisDeviceOnly` không chuyển sang thiết bị mới; Keychain có hành vi reinstall/backup khác theo policy. **Re-authentication có thể là kết quả đúng**, không phải mất dữ liệu nghiệp vụ.

### 20.2. Android

Nếu ciphertext preferences restore nhưng key alias cũ không tồn tại, **không tạo key mới rồi thử decrypt vòng lặp**. Phân loại credential unavailable, yêu cầu login lại, kiểm backup exclusions và **không xóa outbox chưa sync**. Nên chạy device restore test được phê duyệt với dữ liệu synthetic.

### 20.3. iOS

Trước first unlock sau reboot, item `AfterFirstUnlock...` có thể tạm chưa accessible. Phân biệt `errSecInteractionNotAllowed` với `errSecItemNotFound`/credential revoked. Tùy policy, chờ unlock hoặc reauth; không tự xóa Keychain items hàng loạt.

### 20.4. “Reinstall để sửa” có thể hủy dữ liệu

Support không nên đưa uninstall/clear storage làm bước đầu khi user chưa kiểm 200 drafts đã sync. Nếu sản phẩm có **export/recovery** an toàn, hướng dẫn theo flow đã QA và đúng quyền user; nếu không, escalate Data owner thay vì ép user xóa.

### 20.5. Kế hoạch restore của ứng dụng offline-first

Tách:

1. **Credentials/session**: có thể re-login để cấp lại token.
2. **Cloud-synced records**: có thể tải lại theo server ownership.
3. **Unsynced local drafts**: có thể **không có bản sao server**.
4. **Attachments**: file và DB references phải nhất quán.
5. **Encryption keys**: cần policy export/device binding và recovery riêng.

Không hứa “mọi dữ liệu tự khôi phục trên máy mới” nếu bản nháp chỉ tồn tại ở máy đã mất.

### 20.6. Exit

User có phiên hợp lệ hoặc được hướng dẫn recovery rõ, cloud data đúng owner, unsynced local drafts được bảo toàn nếu còn khả năng, không xuất hiện plaintext secret, không loop/crash khi missing key.

## 21. Chẩn đoán chỉ đọc, thu thập chứng cứ và bảo vệ quyền riêng tư

### 21.1. Tại sao lệnh ít quan trọng hơn precondition?

Một lệnh `adb logcat` có thể hợp lý trên test device, nhưng trên máy khách có thể chứa PII/token của nhiều apps. Runbook không được đưa command “chạy trên mọi điện thoại” mà không có **phạm vi, consent/authorization, filtering và retention**.

### 21.2. Lệnh minh họa Android trên máy lab

~~~sh
# CHỈ trên thiết bị test được phép, không đẩy raw logs lên ticket.
adb devices
adb shell getprop ro.build.version.sdk
adb shell getprop ro.product.model
adb shell dumpsys package com.example.fieldinspection
~~~

Các lệnh là **tham khảo**: package name giả, output có thể chứa thông tin thiết bị, `dumpsys` phụ thuộc OS/API và có thể dài/nhạy cảm. Chỉ xem trường cần thiết và redact theo policy; không dùng `adb shell pm clear` hay `adb uninstall` trên thiết bị có bản nháp chưa sync.

### 21.3. iOS lab

Kiểm iOS version/model, đúng TestFlight/App Store build, dSYM UUID, crash/hang diagnostics, authorization states, `Console`/Instruments theo quyền truy cập. Nếu cần sysdiagnose, thực hiện theo quy trình được ủy quyền và giới hạn dữ liệu; không yêu cầu gửi sysdiagnose public qua chat thường.

### 21.4. Truy vấn server phải scoped

~~~sql
-- Illustration only: read-only aggregate query on synthetic schema.
SELECT app_build, failure_category, COUNT(*) AS failures
FROM client_events
WHERE event_day = '2026-12-15'
GROUP BY app_build, failure_category;
~~~

Query chỉ minh họa mẫu; production cần schema/range timezone, sampling/duplicate events, IAM đúng scope và dữ liệu privacy compliant. Không lấy sự tồn tại của ví dụ SQL làm quyền truy cập database.

### 21.5. Những điều nên lưu trong incident record

| Trường | Ví dụ |
| --- | --- |
| Evidence ID | `ev-312`, không chứa secret |
| Collected by | Tên vai trò/nhân viên được ủy quyền |
| Scope | Android build 1.9.0, API 35 cohort |
| Time | Timestamp UTC hoặc offset rõ |
| Source | Vitals/Crash report/backend aggregate |
| Data class | Sanitized aggregate/limited diagnostic |
| Storage | Approved incident evidence store |
| Retention | Theo policy công ty |
| Limitation | Sampled, delayed, unavailable metrics |

### 21.6. Không log full request/response body khi auth

Token refresh, authorization codes, passwords, media uploads và phiếu có địa điểm/ảnh là dữ liệu nhạy cảm. Dùng allowlisted fields: error category, status, operationId, build, trace ID. Redact token/header và query params nhạy cảm **trước khi** dữ liệu rời client/server.

### 21.7. Chẩn đoán từ trên xuống

1. Overall impact (aggregate).
2. Build/OS/feature flag stratification.
3. Error signature/correlation metadata.
4. Synthetic reproduce.
5. Chỉ khi cần và được cấp phép, thu diagnostic chi tiết giới hạn.

Không bắt đầu bằng “xin toàn bộ database và mật khẩu của user”.

### 21.8. Lỗi “Không có dữ liệu” có thể do telemetry bị chặn

Một máy offline hoặc crash trước SDK analytics init có thể không gửi sự kiện. Khi incident nghiêm trọng, dùng **nhiều nguồn**: store vitals, server logs, user reports và device lab. Không diễn giải missing telemetry thành “0 user affected”.

## 22. Truyền thông trong sự cố: rõ ràng nhưng không suy đoán

### 22.1. Ba đối tượng cần cách viết khác nhau

- **Người dùng:** điều gì đang ảnh hưởng, điều gì nên/không nên làm, cách lấy hỗ trợ, khi nào sẽ có cập nhật tiếp theo theo chính sách.
- **Đội kỹ thuật/IC:** tác động, bằng chứng, quyết định, owners, mitigations, uncertainties và next steps.
- **Support/kinh doanh:** kịch bản đã xác minh, câu trả lời nhất quán, escalation path và thao tác tuyệt đối không hướng dẫn.

Không gửi crash stack/SQL raw/token vào một email rộng cho mọi stakeholders chỉ vì incident gấp.

### 22.2. Thông điệp đầu tiên nên có gì?

**Acknowledged**, phạm vi *đã xác minh*, trạng thái điều tra, khuyến cáo an toàn và kênh cập nhật tiếp. Nếu chưa biết nguyên nhân, nói **đang điều tra**, không gán ngay cho Google Play, Apple hoặc mạng của người dùng.

### 22.3. Mẫu thông báo cho kỹ thuật viên về đồng bộ chậm

~~~text
Chúng tôi đang ghi nhận tình trạng đồng bộ chậm trên một số
thiết bị dùng phiên bản ứng dụng [build].

Nếu ứng dụng hiển thị "Đã lưu trên thiết bị", dữ liệu có thể
chưa được gửi lên máy chủ. Vui lòng KHÔNG gỡ ứng dụng hoặc
xóa dữ liệu lưu trữ để thử khắc phục.

Bạn vẫn có thể tiếp tục thao tác ngoại tuyến trong phạm vi
ứng dụng cho phép. Chúng tôi sẽ cập nhật trạng thái qua
[kênh chính thức] khi có thông tin đã được xác minh.
~~~

Mẫu không hứa tất cả dữ liệu chắc chắn còn nguyên nếu chưa kiểm; cụm “có thể chưa được gửi” tách local save khỏi cloud. Nếu ứng dụng đã xác nhận DB commit thì có thể dùng thông điệp chắc hơn về local state theo product contract.

### 22.4. Mẫu cập nhật cho stakeholder

~~~text
Incident: INC-EXAMPLE-004 (synthetic)
Status: MITIGATING
Severity: SEV-2 (provisional)
Started/observed: 2026-12-15 09:10 +07
Scope: Android 1.9.0, OS API 35; exact impacted users unknown
Known: new-build startup crashes above baseline
Unknown: root cause, whether any local drafts inaccessible
Action: rollout paused by authorized release owner
Effect: fewer new updates; previously updated devices remain affected
Safety: no instruction to uninstall/clear storage
Owners: IC / Android / Data / Support
Next evidence: symbolicated stack + upgrade-in-place device test
Next communication: according to incident comms policy
~~~

Đây là **nội dung mẫu**, không phản ánh một incident thật hoặc một lần đã pause rollout. Thay placeholders bằng số liệu được xác minh khi dùng thực tế.

### 22.5. Không hứa thời điểm khắc phục khi chưa có cơ sở

Với Store review/hotfix, thời gian phân phối phụ thuộc xét duyệt/cài đặt và thiết bị. Thay vì bịa ETA, nêu **lần cập nhật trạng thái tiếp theo** nếu đội có lịch thật; không đồng nhất “đã submit” với “đã có trên thiết bị”.

### 22.6. Nếu thay đổi ảnh hưởng dữ liệu cá nhân

Security/Privacy/Legal phải duyệt thông điệp theo policy và luật liên quan. Không công khai user identifiers, tenant names, raw tokens, photos hoặc vị trí. Không cố “trấn an” bằng khẳng định chưa kiểm chứng.

### 22.7. Hỗ trợ cần script riêng cho thao tác rủi ro

Nếu support đề xuất user “xóa cache” nhưng app cache và DB cùng nằm trong vùng dữ liệu, câu hướng dẫn có thể gây thiệt hại. Runbook phải ghi cụ thể **không gỡ/xóa app data khi có unsynced drafts**, và phân biệt “cache tái tạo được” với “dữ liệu công việc”.

### 22.8. Thông báo sau phục hồi

Nêu: nguyên nhân đã xác minh hay vẫn đang điều tra, khắc phục nào đã thực hiện, phiên bản/hệ điều hành nào được kiểm, có cần user update hay login lại, dữ liệu offline cần thao tác gì, cách báo tiếp nếu còn lỗi. Tránh nói “toàn bộ đã sửa” khi cohort offline chưa nhận hotfix.

## 23. Bàn giao ca trực: tài liệu nào đủ cho người nhận tiếp tục?

### 23.1. Bàn giao là một hành động có xác nhận

Không chỉ gửi đường dẫn issue rồi biến mất. Người giao cần **nêu trạng thái, rủi ro, bước đã làm, hành động bị cấm, theo dõi cần tiếp và owner tiếp theo**; người nhận xác nhận đã hiểu và có quyền truy cập cần thiết. Với SEV cao, giữ overlap hoặc IC điều phối theo chính sách.

### 23.2. Mẫu handover note hoàn chỉnh

~~~yaml
# Synthetic handover; do not place real secrets here.
handoverId: HND-EXAMPLE-021
incidentId: INC-EXAMPLE-004
timestamp: "2026-12-15T11:30:00+07:00"
fromRole: "Android on-call"
toRole: "Mobile on-call next shift"
acknowledgedBy: "PENDING"
severity: "SEV-2 provisional"
status: "MITIGATED_NOT_RESOLVED"
affected:
  platform: Android
  appBuild: "1.9.0"
  osScope: "API 35 subset, still validating"
  knownUsers: "UNKNOWN"
facts:
  - "Rollout pause was requested and confirmed by release owner."
  - "Previously updated clients may remain affected."
uncertainties:
  - "Cause of startup crash not yet proven."
  - "Offline data integrity under upgrade path pending."
actionsTaken:
  - "Checked redacted crash grouping."
  - "Started reproduction using synthetic DB v3 fixture."
doNotDo:
  - "Do not ask users to uninstall or clear app data."
  - "Do not downgrade DB schema in production."
nextActions:
  - "Confirm symbols for exact 1.9.0 artifact."
  - "Run in-place v3->v4 migration test on device."
  - "Review crash rate for already-updated cohort."
owner:
  incidentCommander: "IC role"
  android: "Android owner"
  data: "Data owner"
links:
  timeline: "approved incident record location"
  evidence: "approved sanitized evidence location"
  runbook: "RB-MOB-STARTUP-001"
~~~

**Không** thay placeholder bằng credentials/private phone numbers trong một kho tài liệu mở rộng. Bản ghi thật cần link nội bộ có kiểm soát quyền và ghi nhận người nhận đã xác nhận.

### 23.3. Khung bàn giao trong một phút

~~~text
WHAT: symptom and affected build/cohort
IMPACT: user/business/data/security severity
NOW: mitigation applied; what remains broken
KNOWN / UNKNOWN: evidence vs hypotheses
DO NOT: irreversible or risky actions
NEXT: exact check, owner, deadline/condition
ESCALATE: which signals trigger IC/Data/Security
LINKS: runbook, incident timeline, redacted evidence
ACK: receiver confirms ownership
~~~

### 23.4. Không mất context về tác động dữ liệu

Với U7/200 pending, handover phải nói **dữ liệu chưa được xác nhận đồng bộ**, bản backup/recovery path đã được kiểm hay chưa, và vì sao uninstall không an toàn. “Có một bug sync” không đủ để người ca sau hiểu mức rủi ro.

### 23.5. Bàn giao giữa mobile và backend

Mobile cung cấp app build/OS, `operationId` đã redacted, state machine và client errors. Backend cung cấp server acceptance, idempotency/revision, auth health và deployed API version. Không bắt bên kia phỏng đoán data format; có test fixture cùng contract.

### 23.6. Bàn giao cho support

Support cần **mô tả user-visible symptom**, script an toàn, điều không làm, thông tin được phép thu, owner escalation và trạng thái release/hotfix. Không cần họ hiểu chi tiết Kotlin `CoroutineExceptionHandler` để hỏi đúng câu.

### 23.7. Bàn giao giữa Android và iOS

Một incident do backend có thể ảnh hưởng cả hai nhưng startup crash chỉ Android. Hand over phải ghi **đã kiểm platform nào và platform nào NOT_RUN**; không dùng Android physical PASS suy iOS Keychain/BGTask PASS.

### 23.8. Nếu người nhận chưa có quyền truy cập

Bàn giao chưa hoàn tất. Người giao/IC cần chuyển công việc cho người đủ quyền hoặc thực hiện access request theo thủ tục; **không gửi access token admin/private key qua chat để giải quyết nhanh**.

### 23.9. Khi nào ca trước có thể rời?

Theo policy nhân sự/on-call; tối thiểu incident có **owner được ACK, trạng thái và bước tiếp theo rõ, nguy cơ dữ liệu đã được cảnh báo, liên kết chứng cứ hợp lệ**. Nếu thiếu nhận bàn giao trong incident nghiêm trọng, escalate IC chứ không giả đã xong.

### 23.10. Bàn giao sau khi đã phục hồi

Vẫn ghi **monitoring window**, cohorts chưa update/offline, remaining user tickets, hotfix adoption, postmortem owner và action items. Một incident marked Resolved có thể còn công việc support cho users chưa vào mạng.

## 24. Bàn giao kiến thức kỹ thuật và quyền vận hành lâu dài

### 24.1. Bus factor là rủi ro bảo trì

Nếu chỉ một developer biết cách symbolicate Swift crash, migrate Room hoặc revoke session, tổ chức có rủi ro khi người đó vắng mặt. Runbook phải được **người khác thực hành thành công**, không chỉ do tác giả tự đọc và nói “dễ”.

### 24.2. Gói tài liệu bàn giao một module

| Thành phần | Nội dung tối thiểu |
| --- | --- |
| Architecture overview | Client/server/data flows; owned boundaries |
| Build/release | Toolchain pins, CI, signing, store tracks |
| Runbook index | Alerts, triage, mitigations, owners |
| Monitoring | Dashboard definitions/SLIs/retention |
| Data | Schemas, migration plan, outbox recovery |
| Auth/security | Token lifecycle, access policy, incident escalation |
| Test fixtures | Synthetic data, device/OS matrix |
| Known risks | Untested cohort, EOL SDK, open technical debt |
| Support | User-safe scripts and contact tree |
| Training | Drill records, handover ACK |

### 24.3. Tài liệu phải có owner rõ

Không để “team mobile” chung chung với 12 thành viên mà không ai cập nhật. Có **primary owner, backup owner, review schedule và trigger**. Nếu owner nghỉ việc, quy trình reassignment bảo đảm tài liệu không thành orphan.

### 24.4. Phân quyền tách “biết cách” và “được làm”

Runbook có thể nêu cách kiểm server auth/session nhưng không cấp quyền production admin cho mọi người đọc. Cơ chế **just-in-time access, approval và audit** giúp người được phép thực thi khi cần; không dán secret vào tài liệu để “lúc gấp có sẵn”.

### 24.5. Hệ thống liên kết phải còn hoạt động

Kiểm link dashboard, ticket, symbols artifact, feature flag panel, store console, device-lab booking và incident room. Một runbook hoàn chỉnh trên giấy nhưng mọi link 404 khi ca trực đổi người là **chưa đủ vận hành**.

### 24.6. Shadowing và reverse shadowing

Giai đoạn 1 người mới quan sát người cũ xử lý một incident drill. Giai đoạn 2 người mới điều phối, người cũ quan sát và ghi thiếu sót. Giai đoạn 3 người mới tự làm trong phạm vi quyền, kết quả review. Đây là phép kiểm thực tế cho khả năng bàn giao.

### 24.7. Chỉ thực hành trên môi trường được phép

Không diễn tập “xóa mọi sessions” hoặc “thử revoke token thật” trên production để xem runbook chạy được. Sử dụng synthetic tenants, test devices và staging/canary được phê duyệt. Nếu buộc kiểm production controls, cần change approval/safe guardrails và giới hạn blast radius.

### 24.8. Kế hoạch cho người vắng mặt

Ghi secondary on-call, escalation timeout theo policy, nguồn kiến thức thay thế và giấy phép access. Không xây quy trình phụ thuộc điện thoại cá nhân của một engineer hoặc bí mật chỉ họ giữ.

### 24.9. Hậu kiểm bàn giao

Receiver cần trả lời:

- Tôi tìm runbook và dashboard trong bao lâu?
- Tôi có hiểu when to stop/escalate không?
- Tôi có tái hiện một case trên synthetic fixture không?
- Tôi biết nơi tìm đúng mapping/dSYM/CI binary không?
- Tôi biết bảo toàn 200 pending khi user hỏi uninstall không?
- Tôi biết viết status update không chứa secret không?

Nếu không, bàn giao còn khoản phải sửa có owner.

## 25. Nhịp bảo trì chủ động: không chỉ phản ứng khi có sự cố

### 25.1. Ba cadence khác nhau

- **Thường xuyên:** health dashboard, crash/ANR, queue age, store reviews, on-call/handover.
- **Theo release/change:** SDK/compiler/OS update, DB migration, permissions, privacy manifests, signing, CI images.
- **Theo sự kiện:** security advisories, vendor SDK EOL, OS changes, customer incidents, certificate/key rotation.

Chu kỳ cụ thể phụ thuộc SLO và nguồn lực; không ép “mọi người phải kiểm 10 dashboard mỗi ngày” nếu alerts đã có routing hiệu quả.

### 25.2. Preventive maintenance backlog

| Nhóm | Hạng mục | Trigger |
| --- | --- | --- |
| Toolchain | AGP/Gradle/JDK, Xcode/Swift compatibility | Target SDK/store requirement |
| Dependencies | CVE/deprecation/vendor SDK support | Advisory/release |
| Credentials | Certificate/profile/keys expiry review | Calendar/rotation policy |
| Data | DB migrations/backup restoration drills | Schema change |
| OS | Android/iOS beta compatibility | Platform release cycle |
| Observability | Alert review/symbolication quality | Incident/noisy alert |
| Runbook | Broken links/owner missing/untested steps | Scheduled drill |
| Support | User script accuracy | Release/incident |

### 25.3. Đánh giá “món nợ có thể chờ” hay không

Toolchain EOL không ngay lập tức phá tất cả tính năng, nhưng có risk security/release deadline. Data migration thiếu test có thể là release blocker; lỗi text alignment hiếm có thể đưa vào backlog. Dùng severity/impact và date constraints, không ưu tiên theo người yêu cầu lớn tiếng nhất.

### 25.4. Review sau mỗi major SDK update

Nâng targetSdk hoặc iOS Base SDK có thể làm runbook về permissions, background, signing và privacy cũ. Gắn PR checklist: “Những runbook nào cần sửa? Alert definitions nào thay? Có link kiểm policy mới chưa?” để tài liệu cập nhật cùng code.

### 25.5. Tài liệu có version theo hành vi

Nếu một runbook áp cho app ≤1.8.0 khác ≥1.9.0, ghi cả hai branches hoặc version range; không viết lệnh cho v4 DB rồi áp lên user còn v3. Những bước destructive không nên có trong hướng dẫn chung.

### 25.6. Redundancy của kỹ năng

Không chỉ lưu scripts; nên có hơn một người có khả năng:

- Build/sign AAB/IPA và truy ngược đúng artifacts.
- Giải crash Android R8/native và iOS dSYM.
- Phân loại auth/keychain/keystore errors.
- Kiểm outbox/Room/Core Data migrations.
- Pause rollout/hotfix bằng kênh được duyệt.
- Xử lý privacy incident và giao tiếp cho support.

### 25.7. Runbook là sản phẩm có kiểm thử

Đặt acceptance criteria: có trigger/stop condition, có link evidence, các bước thực thi được trên lab, quyền được phân tách, alert gắn đúng owner, người nhận bàn giao xác nhận. “Đã viết dài 30 trang” không phải tiêu chí chất lượng.

## 26. Postmortem, root cause và hành động phòng ngừa

### 26.1. Postmortem không phải tìm người để đổ lỗi

Mục tiêu là hiểu **tại sao hệ thống và quy trình cho phép sự cố xảy ra/lan rộng**, rồi thay đổi thiết kế, tests, monitoring và ownership. Một lỗi code có thể là trigger, nhưng thiếu test upgrade-in-place, alert muộn và runbook hướng dẫn uninstall là các **yếu tố góp phần** cần xử lý.

### 26.2. Phân biệt triệu chứng, trigger, root causes và impact

Ví dụ:

~~~text
Symptom: crash on Android 1.9.0 startup after upgrade.
Trigger: Room schema v3->v4 migration not registered.
Contributing factors:
  - CI tested only fresh install, not upgrade-in-place.
  - Release checklist had no offline pending fixture.
  - Crash monitoring not stratified by install path.
Impact:
  - Some users unable to open local drafts.
  - Data loss not yet proven; preserve app data.
~~~

Không tự kết luận “đã mất dữ liệu” chỉ vì app crash, hay “không mất dữ liệu” vì test lab có dữ liệu vẫn tồn tại. Cần chứng cứ và phạm vi.

### 26.3. Timeline dạng sự kiện

| Thời điểm synthetic | Sự kiện | Chứng cứ |
| --- | --- | --- |
| 09:00 +07 | Rollout candidate bắt đầu | Release record |
| 09:10 +07 | Crash alert vượt ngưỡng | Dashboard aggregate |
| 09:14 +07 | IC nhận xử lý | Incident log |
| 09:28 +07 | Pause rollout được xác nhận | Store release record |
| 10:02 +07 | Reproduce trên DB v3 | Test artifact |
| 10:50 +07 | Mở PR fix migration | Code review |
| 12:20 +07 | Device test với 1.000/200 đạt | Device lab record |

Toàn bộ thời điểm chỉ để **luyện cách viết**, không phải biên bản có thật. Một bài postmortem thực chỉ ghi sự kiện đã được xác minh, kèm khoảng không chắc chắn.

### 26.4. Five whys không phải công cụ duy nhất

Hỏi “tại sao” có thể giúp thấy thiếu gate migration, nhưng hệ thống có nhiều yếu tố song song: rollout size, monitoring, release deadline, QA capacity, code reviews. Kết hợp causal graph/incident timeline/verification, không ép một “nguyên nhân duy nhất” cho sự cố phức tạp.

### 26.5. Action items cần đo được

| Hành động | Owner | Tiêu chí hoàn thành |
| --- | --- | --- |
| Thêm test upgrade-in-place v3→v4 | Android/data | PASS trên legacy fixture 1.000/200 |
| Tách alert theo install path | Telemetry owner | Dashboard + alert drill có evidence |
| Sửa script support | Support owner | Không còn khuyến cáo uninstall khi pending |
| Lưu R8 mapping theo release | Release owner | Crash 1.9.0 symbolicate đúng |
| Diễn tập bàn giao ca | On-call lead | Người khác tái hiện xử lý an toàn |

“Improve monitoring” không đủ vì không có **định nghĩa kết quả, owner hoặc thời hạn**.

### 26.6. Prevent vs detect vs mitigate

Một action **prevent**: migration test cản bản lỗi merge. **Detect**: alert sớm khi crash-after-upgrade tăng. **Mitigate**: pause rollout, hotfix đọc v3/v4, support script không làm mất data. Runbook trưởng thành cần cả ba, không tin một lớp kiểm soát đủ.

### 26.7. Theo dõi action đến khi có chứng cứ

Hành động có thể đã merge nhưng chưa được chạy trên physical device; trạng thái là **IMPLEMENTED, NOT_VERIFIED**. Tránh đóng CAPA chỉ vì ticket được đánh Done; kiểm link test/artifact và người xác nhận.

### 26.8. Mở lại incident nếu tái phát

Nếu hotfix 1.9.1 giảm crash trên Android API 35 nhưng tăng crash trên API 26, cần incident liên quan và đánh giá mới; không sửa timeline cũ thành “đã thành công toàn diện” khi có regression mới.

### 26.9. Nên ghi điều đã hoạt động tốt

Ví dụ: feature flag giúp ngăn thêm ảnh hưởng, support không hướng dẫn uninstall, server idempotency giữ 200 operations không duplicate. Những khả năng này cần được giữ như guardrails trong lần nâng tiếp theo.

## 27. Diễn tập runbook và kiểm tính sẵn sàng

### 27.1. Runbook chưa diễn tập là giả thuyết

Tài liệu có thể trông đầy đủ nhưng dashboard đổi tên, người trực không có quyền, rollback step bị store policy giới hạn hoặc fixtures không còn đúng. **Game day** và tabletop review giúp phát hiện lỗi quy trình trước khi khách hàng gặp.

### 27.2. Các tầng diễn tập

| Tầng | Cách thực hiện | Chứng minh được |
| --- | --- | --- |
| Tabletop | Cả nhóm đi qua giả thuyết/decision tree | Vai trò, câu hỏi, stop conditions |
| Unit/fake | Inject 401/timeout, session generation | Logic fallback |
| Integration | DB migration, server idempotency | Contract/data behavior |
| Device lab | Physical Android/iOS, permission/lifecycle | OS/hardware behavior |
| Staging | Backend outage, flags/monitoring | Cross-system reaction |
| Canary authorized | Limited real rollout/alert check | Production routing/observability |

Không dùng **production-wide destructive fault injection** để chứng minh runbook; chỉ thực hiện trong môi trường/giới hạn được phê duyệt và có kế hoạch kiểm soát thiệt hại.

### 27.3. Mười kịch bản diễn tập ưu tiên

1. App Android startup crash sau target SDK update.
2. iOS dSYM không đúng build; cần symbolicate.
3. Token refresh storm sau server rotation.
4. Keychain inaccessible trước first unlock.
5. Room upgrade v3→v4 lỗi với 200 pending.
6. Backend accepted `op-82` nhưng response timeout.
7. Push FCM/APNs accepted nhưng người dùng không thấy.
8. Camera SDK crash ở ABI khác emulator.
9. Canary crash rate gấp đôi cohort cũ.
10. Bàn giao SEV-2 giữa ca khi chưa rõ root cause.

### 27.4. Điều kiện của một drill an toàn

Chạy với synthetic accounts/data, lab devices và staging services, snapshot/restoration phù hợp, approval người phụ trách, có stop/cleanup và không gửi thông báo nhầm cho người dùng thật.

### 27.5. Đo thời gian tìm tài liệu, không chỉ MTTR

Với bài test định thời, có thể đo từ alert đến ACK, từ ACK đến owner đúng, thời gian tìm evidence, tới mitigation và tới recovery validation. Nhưng không biến metric thành cuộc thi “bấm nhanh” làm bỏ qua consent/backup/approval. Tập trung vào bottleneck có thể khắc phục.

### 27.6. Lỗi điển hình phát hiện qua drill

~~~text
Observed:
  - Link to crash dashboard is 404.
  - iOS owner does not have dSYM artifact permission.
  - Support script says "clear app data" for sync issue.
  - Android fixture has 0 pending, not 200.
  - Release owner cannot identify affected canary cohort.

Corrective:
  update links/access, replace unsafe script,
  repair fixture, add version/retention ownership,
  rerun drill with different responder.
~~~

### 27.7. Có người khác thực thi lại

Sau khi tác giả tự demo, yêu cầu người chưa tham gia thiết kế dùng runbook trên fixture mà không được hướng dẫn miệng. Những chỗ họ phải đoán là thiếu tài liệu. **Giữ record đã diễn tập, ngày, scope và kết quả**, không chỉ dấu check.

### 27.8. Kiểm cảnh báo vào đúng người

Một alert tạo ra nhưng route tới tài khoản nghỉ việc thì vẫn là failure. Trong staging/drill được phê duyệt, xác minh notification/escalation đến on-call hiện tại, incident ID được tạo, suppression không che alert an toàn.

### 27.9. Kiểm bàn giao trong drill

Để người xử lý đầu dừng giữa tình huống; ca sau chỉ được xem runbook và handover note. Họ phải biết **cái gì đã làm, chưa xác minh, không được làm và bước kế tiếp**. Đây là bài kiểm chất lượng bàn giao thực tế.

### 27.10. Bàn giao drill findings vào backlog

Mỗi lỗi phải có owner, priority, evidence và ngày kiểm lại; nếu chỉ thu “đánh giá 4/5 sao” nhưng không sửa broken link/quyền/step sai, diễn tập chưa đóng vòng cải tiến.

## 28. Mười hai tình huống tổng hợp để thực hành ra quyết định

### 28.1. Case A — Crash sau rollout và support đề nghị uninstall

**Dữ kiện:** Android 1.9.0 crash startup chỉ sau update từ 1.8.0, U7 có 200 pending, fresh install B bình thường. **Nguy cơ:** migration/data access. **Quyết định:** pause rollout, không uninstall/clear data, tái hiện trên DB v3 synthetic, giữ dữ liệu và chuẩn bị forward-compatible fix. **Hậu kiểm:** A→B fixture 1.000/200, process death, crash rate cohort.

### 28.2. Case B — Push không đến nhưng backend báo accepted

**Dữ kiện:** iOS TestFlight gửi APNs accepted, user không thấy thông báo. **Giả thuyết:** authorization, Focus, environment entitlement/token, payload/handler. **Quyết định:** kiểm từng stage với synthetic push; không tuyên bố mạng Apple bị lỗi chỉ vì backend accepted. **Hậu kiểm:** receipt/visible state/tap navigation theo OS policy.

### 28.3. Case C — Refresh storm sau cập nhật auth SDK

**Dữ kiện:** 30 requests cùng gặp access expiry; nhiều refresh cùng T1 và backend reuse detection. **Quyết định:** không retry vô hạn hoặc log T1, kiểm session single-flight/server rotation, reauth khi permanent. **Hậu kiểm:** 30 concurrent requests chỉ một refresh operation per generation, không stale callback.

### 28.4. Case D — Room migration làm outbox rỗng

**Dữ kiện:** 1.000 inspection rows còn nhưng 200 `PENDING_SYNC` không còn sau schema v4. **Quyết định:** data-loss critical; dừng phát hành, không gọi “migration PASS” vì list còn dữ liệu. **Hậu kiểm:** counts, operation IDs, checksum/revisions, local save/restart.

### 28.5. Case E — Outbox server commit nhưng response mất

**Dữ kiện:** Server accepted `op-82`, client timeout và retry thành hai phiếu server. **Nguyên nhân:** idempotency thiếu. **Quyết định:** backend/data owner sửa protocol, đối chiếu opID/revision, không xóa queue để che duplicates. **Hậu kiểm:** retry cùng opID không tạo thêm record.

### 28.6. Case F — Canary ít lỗi tuyệt đối hơn

**Dữ kiện:** B 500 devices có 10 ANRs, A 9.500 có 95. **Tính:** B 2%, A 1%. **Quyết định:** xem rate/OS cohorts, có thể pause, không tuyên bố B tốt vì 10 thấp hơn 95. **Hậu kiểm:** matched strata và confidence.

### 28.7. Case G — Keychain unavailable trước unlock

**Dữ kiện:** iOS `AfterFirstUnlockThisDeviceOnly` chưa accessible sau reboot. **Quyết định:** chờ first unlock, không delete item/revoke server một cách nhầm lẫn, bảo toàn drafts. **Hậu kiểm:** worker xử lý temporarily unavailable, hoạt động sau unlock.

### 28.8. Case H — Camera native crash theo ABI

**Dữ kiện:** Emulator thành công, thiết bị arm64 vật lý báo `UnsatisfiedLinkError` sau SDK camera update. **Quyết định:** kiểm AAB splits, .so ABI, symbols/release artifact; không yêu cầu user reset máy. **Hậu kiểm:** camera/capture/file trên physical device.

### 28.9. Case I — SDK analytics ghi Authorization

**Dữ kiện:** Một crash attachment chứa header bearer, có thể đã gửi cho vendor. **Quyết định:** Security/Privacy incident, contain logging, assess exposure/rotate/revoke theo policy, hạn chế bằng chứng. **Hậu kiểm:** synthetic token marker không còn xuất hiện trong logging pipeline và authorization vẫn đúng.

### 28.10. Case J — Backend v2 phá client cũ

**Dữ kiện:** Client 1.8.0 offline 3 tuần nay reconnect, server không còn hiểu payload v1. **Quyết định:** mở lại backward-compatible endpoint/contract hoặc cung cấp migration/recovery, không bỏ pending user. **Hậu kiểm:** old client và new client cùng sync đúng idempotency.

### 28.11. Case K — Handover SEV-2 chỉ có câu “đã xử lý”

**Dữ kiện:** Ca trước đã pause rollout nhưng không ghi build, affected cohorts, unknowns và offline risks; ca sau đánh Resolved. **Quyết định:** handover chưa đạt, yêu cầu ACK và bổ sung status/evidence/remaining risk; không đóng incident. **Hậu kiểm:** ca mới nêu đúng next actions.

### 28.12. Case L — Runbook có link signing key trong chat chung

**Dữ kiện:** Tài liệu ghi credential production để ca sau ký hotfix nhanh. **Quyết định:** vi phạm quản lý secrets; phối hợp security revoke/rotate nếu lộ, thay link bằng quy trình vault/JIT access, audit. **Hậu kiểm:** tài liệu không chứa secret và người được quyền vẫn có đường thực thi release.

## 29. Ma trận 80 ca nghiệm thu runbook và bàn giao

Các ca **RB-01 đến RB-80** là **đặc tả kiểm thử/diễn tập**, không phải 80 tests đã chạy. Mỗi ca cần ghi `scenario/version, environment, actor, role/permission, synthetic fixture, trigger, steps, expected, actual, evidence, status`. Chỉ đánh **PASS** khi có evidence ở đúng tier; thiếu thiết bị hoặc quyền production thì ghi **NOT_RUN/BLOCKED**, không tự suy đạt.

### 29.1. Tài liệu, kích hoạt và phân quyền (RB-01 đến RB-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| RB-01 | On-call mở runbook từ alert | Có link hợp lệ, title, owner, revision |
| RB-02 | Alert báo build mới crash | Chỉ rõ app build/OS/cohort applicability |
| RB-03 | Runbook có thao tác xóa app data | Có STOP/approval; không dùng ở unsynced user |
| RB-04 | Owner chính vắng mặt | Backup owner/escalation xác định |
| RB-05 | Người đọc không có quyền dashboard | Access request/escalation rõ, không share token |
| RB-06 | Runbook không cập nhật sau target SDK bump | Review trigger phát hiện stale steps |
| RB-07 | Một incident chứa nhiều giả thuyết | Facts/unknowns tách và có evidence links |
| RB-08 | Support đọc runbook kỹ thuật | Có script user-safe và ranh giới quyền |
| RB-09 | Production signing credential xuất hiện trong tài liệu | Security review phát hiện, không publish |
| RB-10 | Trigger không nêu SLI/điều kiện | Không đánh Verified cho đến khi sửa |
| RB-11 | Bước mitigation không có hậu kiểm | Checklist fail, bổ sung validation |
| RB-12 | Một phần OS/device chưa được diễn tập | Ghi NOT_RUN và giới hạn |

### 29.2. Triage, severity và quan sát (RB-13 đến RB-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| RB-13 | Crash tăng riêng Android 1.9.0 | Alert phân tầng build/OS đúng |
| RB-14 | iOS crash chưa có dSYM | Ghi unknown symbolication, không đoán root |
| RB-15 | Android Java stack bị R8 obfuscate | Lấy mapping đúng build |
| RB-16 | Android native crash có `SIGSEGV` | Native symbols đúng ABI/build ID |
| RB-17 | ANR/hang không có exception | Tìm thread/trace, không coi “no crash” là khỏe |
| RB-18 | Crash 2/3 devices nhưng samples ít | Đánh noise/impact đúng, không phóng đại |
| RB-19 | Một user mất dữ liệu có evidence | Hard SEV/data escalation không chờ sample lớn |
| RB-20 | Client telemetry thiếu do offline | Không suy 0 affected users |
| RB-21 | Auth 401 tăng nhưng recovery bình thường | Không tự nâng SEV-1 nếu không có user impact |
| RB-22 | Tài khoản U7 thấy dữ liệu U8 | Security/data critical trigger |
| RB-23 | Canary A/B có cohort sizes khác | So rate và strata, không absolute count |
| RB-24 | Incident lớn có 20 related alerts | Có IC/correlation và không suppress safety |

### 29.3. Android/iOS sự cố thiết bị (RB-25 đến RB-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| RB-25 | Android cold startup crash sau upgrade | Tái hiện A→B không clear data |
| RB-26 | iOS crash/hang sau Xcode upgrade | Dùng đúng signed build/dSYM |
| RB-27 | Android API 35 permission denial | Xác minh denied flow, không bắt grant tất cả |
| RB-28 | iOS Keychain unavailable trước first unlock | Chờ/retry, không xóa item |
| RB-29 | Android key restore mất alias | Re-auth an toàn, không sinh key để decrypt cũ |
| RB-30 | Camera SDK crash trên arm64 | Test physical device, ABI/symbols đúng |
| RB-31 | Location approximate/denied | App có honest fallback theo product |
| RB-32 | Android WorkManager bị OS defer | Đánh backlog/SLO, không đặt timer cứng |
| RB-33 | iOS BGTask không chạy đúng giờ dự đoán | Không gán failure chỉ vì schedule không chính xác |
| RB-34 | Push provider accepted nhưng không hiển thị | Kiểm APNs/FCM→device→OS stages |
| RB-35 | iOS TestFlight push fail, debug pass | Signing/entitlements/APNs environment được kiểm |
| RB-36 | App 1.9.0 nóng/pin nhanh hết | So cùng workload/device/thermal, không chỉ CPU% |

### 29.4. Offline, migration, backend và auth (RB-37 đến RB-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| RB-37 | Local save báo success trước DB commit | Guardrail phát hiện sai endpoint |
| RB-38 | U7 có 1.000 records sau upgrade | Count + checksum/owner đúng |
| RB-39 | U7 có 200 pending trước upgrade | Không biến mất sau schema v4 |
| RB-40 | INSP-0204 revision 7, 120 kPa | Giá trị giữ nguyên theo fixture |
| RB-41 | Room v3→v4 migration fail | Runbook cấm destructive reset, chuyển data owner |
| RB-42 | Client iOS model migration fail | Có branch Core Data/SwiftData không giả dùng Room |
| RB-43 | Attachment metadata DB đúng nhưng file thiếu | Detect filesystem/reference mismatch |
| RB-44 | Server accepted op-82, response timeout | Reconcile idempotency, không duplicate |
| RB-45 | API 409 revision conflict | Không retry mù, ghi conflict workflow |
| RB-46 | Refresh T1→T2 nhưng crash trước persist | Recovery/re-auth đúng server contract |
| RB-47 | U7 logout, U8 login, U7 callback về muộn | Generation guard không lộ U7 |
| RB-48 | App 1.8.0 offline 3 tuần reconnect | API backward-compatible hoặc recovery rõ |

### 29.5. Release, security và privacy (RB-49 đến RB-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| RB-49 | Pause rollout bản lỗi | Đã ghi track/build/% cohorts; không claim rollback |
| RB-50 | Binary B đã migrate DB v3→v4 | Không giả cài A khôi phục schema |
| RB-51 | Feature flag bị tắt sau startup crash | Test flag được đọc trước crash path hoặc nhận giới hạn |
| RB-52 | Hotfix B+1 sắp release | Signed artifact, migration, QA/rollout gates |
| RB-53 | Privacy incident có token trong logs | Security owner, containment, evidence redaction |
| RB-54 | Token marker lộ qua crash SDK | Scanner chặn, revoke/rotate theo policy |
| RB-55 | Incident report chứa raw GPS/ảnh | Privacy review fail, áp data minimization |
| RB-56 | Server API cho token U7 đọc record U8 | Authorization test fail closed |
| RB-57 | Cert/TLS fail sau SDK upgrade | Không tắt TLS verification để “fix” |
| RB-58 | Release key trong wiki public | Security incident, vault/JIT access |
| RB-59 | Support hứa server revoke khi app offline | Script sửa theo verified revocation status |
| RB-60 | User được hướng dẫn uninstall để fix sync | Runbook block nếu có unsynced records |

### 29.6. Communication, handover và postmortem (RB-61 đến RB-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| RB-61 | Incident mới mở | Có ID/IC/severity/status/timezone |
| RB-62 | Cập nhật stakeholder | Facts khác hypotheses; unknowns được ghi |
| RB-63 | Có mitigation nhưng cohort cũ còn lỗi | Status Mitigated, không vội Resolved |
| RB-64 | Ca trực thay người | Ghi WHAT/IMPACT/NOW/KNOWN/NEXT/ACK |
| RB-65 | Người nhận chưa ACK | Ownership chưa coi chuyển giao thành công |
| RB-66 | Người nhận không có quyền console | Escalate/access workflow, không share secret |
| RB-67 | Support nhận ticket “mất phiếu” | Không khẳng định lost trước data evidence |
| RB-68 | Chưa biết ETA hotfix/store review | Không hứa thời điểm phát hành |
| RB-69 | Handover thiếu offline data warning | Fail, sửa trước khi kết thúc ca |
| RB-70 | Postmortem ghi “engineer sai” không có controls | Cần systemic factors và action items |
| RB-71 | Action item đã merge nhưng chưa test | Status Implemented, Not Verified |
| RB-72 | Incident closed nhưng users offline còn | Theo dõi adoption/recovery có owner |

### 29.7. Diễn tập, bảo trì và hoàn tất (RB-73 đến RB-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| RB-73 | Tác giả runbook tự demo thành công | Người khác reverse-shadow test mới coi handover |
| RB-74 | Link dashboard 404 khi diễn tập | Phát hiện/sửa, ghi review timestamp |
| RB-75 | Alert route tới người đã nghỉ | Backup owner/routing được cập nhật |
| RB-76 | Runbook còn dùng command schema cũ | Version applicability/migration được sửa |
| RB-77 | Drill chỉ chạy fake unit | Hardware/device evidence ghi NOT_RUN |
| RB-78 | Fault injection có nguy cơ xóa dữ liệu thật | Dừng, chuyển synthetic staging và authorization |
| RB-79 | Runbook review sau incident | Cập nhật trigger/steps/owner/test evidence |
| RB-80 | Hoàn thiện handover module | Index, access, drill, owners, known risks và ACK đủ |

### 29.8. Ví dụ một case record

~~~text
ID: RB-39
Runbook: RB-MOB-MIGRATION-001 revision 2
Environment: Android physical lab device, API 34
App baseline: 1.8.0, Room schema 3
App candidate: 1.9.0, Room schema 4
Given:
  U7 owns 1000 synthetic inspection records and 200 pending ops.
When:
  In-place install B over A, no data clearing, open DB.
Then:
  1000 rows and 200 pending survive; no cross-account leak.
  INSP-0204 revision=7 and pressure=120kPa preserved.
  Restart/process death does not corrupt store.
Evidence:
  Legacy fixture checksum, SQL count assertion, app build IDs.
Owner: Android + Data
Status: NOT_RUN until actually executed.
~~~

### 29.9. Bốn loại kết quả cần tách

**PASS logic:** unit/fake cho session/backoff. **PASS integration:** DB/server contract. **PASS device:** permission/hardware/secure storage/lifecycle thực. **PASS operational:** alert route, on-call access, pause/hotfix flow và handover ACK. Một loại không tự thay các loại còn lại. **Không có actual data không được ghi PASS chỉ vì expected đã viết đầy đủ.**

## 30. Checklist hoàn thiện runbook, xử lý sự cố và bàn giao

### 30.1. Runbook metadata

- [ ] Có ID duy nhất, tên tình huống dễ tìm.
- [ ] Có owner chính, backup owner, escalation.
- [ ] Có review date, revision, application/build/OS applicability.
- [ ] Có trigger, symptom và exclusion rõ ràng.
- [ ] Có severity guidance dựa trên impact.
- [ ] Có link dashboard/alert/tài liệu đúng quyền truy cập.
- [ ] Không chứa passwords, signing keys hoặc raw bearer token.
- [ ] Có trạng thái đã diễn tập/NOT_RUN và giới hạn.

### 30.2. Triage đầu incident

- [ ] Nhận incident ID và IC/owner.
- [ ] Ghi thời điểm kèm timezone.
- [ ] Phân tầng app build, OS, device, cohort và track.
- [ ] Xác định core journey/data/security impact.
- [ ] Phân biệt facts với hypotheses và unknowns.
- [ ] Không dùng raw crash count khi denominator khác.
- [ ] Có screenshot/log/evidence đã được redact.
- [ ] Các signal thiếu/đến chậm được ghi là unknown.
- [ ] Chặn destructive steps khi còn unsynced data.
- [ ] Có branch client/backend/OS/third-party/data.

### 30.3. Bảo vệ dữ liệu offline

- [ ] App version và data schema được xác định.
- [ ] Fresh install khác upgrade-in-place được phân biệt.
- [ ] U7 1.000 records, 200 pending được kiểm trong fixture.
- [ ] INSP-0204 revision 7, pressure 120 kPa không bị thay sai.
- [ ] Outbox operation IDs và idempotency được giữ.
- [ ] Không dùng `fallbackToDestructiveMigration` để che thiếu migration.
- [ ] Không uninstall/clear storage trên user có pending drafts.
- [ ] DB transaction khác filesystem attachments được kiểm.
- [ ] Không đồng bộ outbox U7 bằng account U8.
- [ ] Auth failure không tự xóa local drafts.
- [ ] Server acceptance khác client SavedLocal được phân biệt.

### 30.4. Android

- [ ] Có Android vitals/Crash reporting và exact build ID.
- [ ] R8 mapping đúng artifact khi cần.
- [ ] Native symbols đúng ABI/build ID.
- [ ] Phân biệt crash, ANR, low-memory kill.
- [ ] Kiểm min/target/runtime OS nếu có behavior change.
- [ ] Permission denied/revoked/limited paths có test.
- [ ] WorkManager constraints/retry/backoff không tạo storm.
- [ ] Room migration được test từ legacy fixture.
- [ ] Camera/media/BLE/location hardware cần device lab.
- [ ] Không dùng `adb pm clear` như bước support mặc định.

### 30.5. iOS

- [ ] Xcode/SDK/build number/entitlements được xác minh.
- [ ] dSYM UUID đúng archive.
- [ ] Crash/hang/jetsam được phân biệt.
- [ ] Keychain errors absent/unavailable/invalidated khác nhau.
- [ ] BGTask scheduling không bị mô tả là deadline bảo đảm.
- [ ] APNs environment/device authorization được kiểm.
- [ ] SwiftData/Core Data migration có fixture cũ.
- [ ] Face ID/Touch ID/Camera/photo library có test theo hardware.
- [ ] TestFlight signed binary đã chạy core flow.
- [ ] Không dùng simulator PASS để nói đã test Secure Enclave thật.

### 30.6. Backend, auth và network

- [ ] Correlation/operation ID không chứa secret.
- [ ] 401/429/409/5xx/timeout được phân loại theo contract.
- [ ] Token refresh single-flight và session generation được test.
- [ ] Backend authorization kiểm U7/U8.
- [ ] Retry không duplicate server writes.
- [ ] Timeout không tự coi là server chưa commit.
- [ ] API v1/v2 hỗ trợ old clients theo support window.
- [ ] TLS verification không bị tắt.
- [ ] Logging/analytics redacts tokens/PII.
- [ ] Revocation trạng thái online/offline được truyền đạt đúng.

### 30.7. Mitigation, rollout và recovery

- [ ] Pause rollout có track/build/cohort confirmation.
- [ ] Không coi pause là binary rollback.
- [ ] Feature flag mitigation có startup-safe fallback nếu cần.
- [ ] DB schema/token migration rollback limitation được ghi.
- [ ] Hotfix có signed artifact và backward-compatible tests.
- [ ] Có Go/No-Go; data/security hard blocker không bị bỏ qua.
- [ ] Có kế hoạch hỗ trợ users đã update/offline.
- [ ] Monitoring window đủ và owner còn trực.
- [ ] Hậu kiểm dùng user-level outcome và số đo đúng.

### 30.8. Handover

- [ ] Có tình trạng hiện tại và severity.
- [ ] Có affected build/OS/cohort, dữ liệu business impact.
- [ ] Có facts, unknowns, hypotheses tách riêng.
- [ ] Có actions taken và hiệu quả đã quan sát.
- [ ] Có STOP/do-not-do warnings ở nơi dễ thấy.
- [ ] Có next exact step, owner và escalation trigger.
- [ ] Có links tới redacted evidence/runbook/timeline.
- [ ] Người nhận có quyền cần thiết hoặc access plan.
- [ ] Người nhận ACK trách nhiệm, không chỉ được CC email.
- [ ] Còn user chưa update/offline được nêu.
- [ ] Postmortem và remaining tasks có owner.

### 30.9. Postmortem và cải tiến

- [ ] Có timeline từ dữ liệu, không sửa lịch sử tùy ý.
- [ ] Root cause khác trigger/impact.
- [ ] Có contributing factors/controls chứ không chỉ đổ lỗi cá nhân.
- [ ] Actions phân loại prevent/detect/mitigate.
- [ ] Mỗi action có owner, due/risk, evidence gate.
- [ ] Runbook được sửa sau incident hoặc SDK change.
- [ ] Có diễn tập trên synthetic/staging/physical tier phù hợp.
- [ ] Người chưa viết runbook có thể thực hiện được.
- [ ] Link, access và alert routing đã thử.
- [ ] Tests chưa chạy ghi NOT_RUN, không giả PASS.

### 30.10. Exit criteria trước khi đánh “runbook ready”

~~~text
Discoverable:
  Alert/support ticket finds correct runbook and owner.
Safe:
  Destructive actions gated; user data/secrets protected.
Actionable:
  Triage -> decision -> mitigation -> validation -> escalation.
Evidence-based:
  Facts, SLI definitions, build/cohort, actual tests recorded.
Hand-offable:
  Next responder understands state and acknowledges ownership.
Tested:
  Tabletop + suitable integration/device drill evidence.
Maintained:
  Review date, release/incident triggers, backup owner.
Honest:
  Unknown/NOT_RUN/BLOCKED and limitations visible.
~~~

## 31. Bài tập thực hành độc lập

**Quy ước:** 20 bài sau **độc lập**, không dùng dữ liệu bài khác trừ khi đề dẫn rõ. Tên account, build, phiếu, thời gian, logs và incidents đều **synthetic**. Chỉ dùng các công cụ/thiết bị test được phép; không thực thi lệnh xóa dữ liệu hoặc lấy token thật. Mỗi đáp án nên có **mức tác động, nguyên nhân cần kiểm, bước an toàn, expected evidence, điểm dừng/escalation và mẫu bàn giao**.

### Bài tập 1 — Viết trang đầu runbook

Runbook cũ chỉ ghi: “App crash thì restart server. Nếu không được thì gỡ cài đặt.” Sau nâng Android 1.8.0→1.9.0, một số user có 200 phiếu chưa đồng bộ. Viết **trang đầu** của runbook mới gồm metadata, trigger, scope, red flags, bước read-only, mitigation và handover. Vì sao hai lời khuyên trong bản cũ không an toàn?

### Bài tập 2 — Tính tỉ lệ local save

Giả sử trong 1 giờ có 500 ý định lưu phiếu hợp lệ. Trong đó 480 lần DB + outbox commit thành công, 15 lần DB fail, 5 lần app hiện “Đã lưu” nhưng chưa commit trước crash. Tính SLI **durable local-save success** và nêu vì sao số toast “Đã lưu” không được làm tử số. Nêu một alert kết hợp hard failure và tỷ lệ nếu tổ chức có SLO phù hợp.

### Bài tập 3 — Chọn severity và người được gọi

Ba case độc lập:

~~~text
A: One TestFlight device has a cosmetic padding issue.
B: 40% production users cannot login due to auth backend.
C: One user account U7 can view U8 private inspections.
~~~

Chọn mức severity theo **bảng minh họa mục 7** và owner/escalation. Vì sao C có thể đòi xử lý khẩn dù chỉ một user báo cáo?

### Bài tập 4 — Startup crash sau upgrade

App A 1.8.0 với Room schema v3 có 1.000 phiếu và 200 pending. Install B 1.9.0 schema v4 **đè lên** A thì crash trước khi mở danh sách; fresh install B chạy. Support đề xuất “Clear storage”. Hãy lập sáu bước triage, một hành động không được thực hiện và ba điều kiện hậu kiểm trước khi gọi resolved.

### Bài tập 5 — Crash symbols và build identity

Android crash stack build 1900 xuất hiện `a.b.c`; iOS TestFlight build 1900 stack không symbolicate, team chỉ có mapping/dSYM của build 1800. Nêu loại symbol artifact đúng cho Android R8, native và iOS; giải thích vì sao không dùng artifacts phiên 1800 để suy stack của 1900.

### Bài tập 6 — Đồng bộ pending khi thiết bị offline

User U7 có 200 outbox operations, tất cả ở `PENDING_SYNC` và mạng bị tắt. Sau 30 phút, support nói “server đồng bộ chậm” vì oldest pending age tăng. Nêu các điểm phân biệt outage, offline state, OS scheduler và server acceptance. Viết thông điệp ngắn an toàn cho user.

### Bài tập 7 — Server đã commit, client không nhận response

`op-82` được server chấp nhận nhưng response timeout. Client gửi lại operation mới với `op-83`, backend tạo record trùng. Đặt root cause giả thuyết, idempotency contract, cách đối chiếu và hành động không nên làm. Nêu điều kiện chứng minh fix.

### Bài tập 8 — Không được xóa DB khi migration fail

Build 1.9.0 đổi Room schema v3→v4 và có `fallbackToDestructiveMigration`, khiến 200 pending biến mất. Viết incident severity, biện pháp containment, fixture kiểm thử đúng, migration recovery strategy và hướng hotfix. Việc “cài lại bản cũ” có chắc khôi phục phiếu không?

### Bài tập 9 — Keychain chưa accessible

iPhone vừa reboot nhưng chưa mở khóa lần đầu. Refresh token nằm trong `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`; background task gặp `errSecInteractionNotAllowed`. Một engineer định xóa token, yêu cầu login lại và xóa local drafts. Đề xuất cách phân loại/giảm thiểu, vì sao không coi đây là `invalid_grant`, và test vật lý cần chạy.

### Bài tập 10 — Push accepted không có nghĩa đã hiển thị

Backend gửi một push tới APNs, nhận thành công ở provider, nhưng người dùng không thấy notification. Thiết kế ma trận test iOS gồm bundle/entitlements, user authorization, Focus, app state, token, payload, delivery/visible/tap. Nêu ít nhất ba kết quả có thể và cách báo đúng scope.

### Bài tập 11 — Camera crash chỉ trên phần cứng

Android app build 1.9.0 sau SDK camera update chạy bình thường ở emulator x86_64 nhưng crash `UnsatisfiedLinkError` trên vài máy arm64. Viết 5 bước chẩn đoán, artifacts cần có và phương án giảm thiểu. Vì sao “emulator PASS” không đủ chứng minh đã sửa?

### Bài tập 12 — Background sync tốn pin

Bản B sau nâng WorkManager giảm thời gian foreground save từ 200 ms xuống 80 ms nhưng worker retry mỗi phút khi offline, tăng nhiệt và pin. Nêu metrics cần đo để đánh giá **toàn bộ workload**, cách kiểm thermal/network/low battery và điều gì không được đánh đổi để có UI nhanh.

### Bài tập 13 — Canary có số lỗi tuyệt đối thấp hơn

Trong cùng định nghĩa “devices with ANR trong ngày”, synthetic sample:

~~~text
Build A: 9,500 active devices, 95 devices with ANR.
Build B:   500 active devices, 10 devices with ANR.
~~~

Tính tỷ lệ từng build và risk ratio B/A. Có nên mở rộng rollout ngay vì 10 nhỏ hơn 95? Cần thêm tối thiểu hai phân tầng/giả định trước quyết định.

### Bài tập 14 — Rollback sau schema migration

Build B 1.9.0 đã chuyển DB v3→v4 trên 8% thiết bị. Người điều phối muốn hạ toàn bộ về binary A 1.8.0 và nói “pause rollout là rollback xong”. Hãy chỉ ra hai nhầm lẫn, đề xuất đường rollback/roll-forward phù hợp và cách báo tình trạng cohort đã cập nhật.

### Bài tập 15 — Có thể đã rò thông tin xác thực

Crash SDK bên thứ ba đang ghi nguyên `Authorization: Bearer ...` của một số request production. Viết 7 đầu việc đầu tiên của incident theo vai trò, từ containment, đánh giá scope đến revocation và thông báo. Những loại evidence nào không được copy vào ticket thường?

### Bài tập 16 — Viết thông báo chưa biết nguyên nhân

Một nhóm user Android 1.9.0 báo không mở được ứng dụng sau nâng; nguyên nhân chưa xác minh và có thể chứa phiếu chưa đồng bộ. Viết **một thông điệp 80–130 từ** cho user, không hứa ETA, không kết luận dữ liệu mất hoặc an toàn tuyệt đối. Bao gồm điều user không nên làm và kênh hỗ trợ.

### Bài tập 17 — Bàn giao giữa ca trong khi còn rủi ro

Ở 11:30, SEV-2 Android 1.9.0 đã pause rollout; vẫn có máy đã nhận build, nguyên nhân crash chưa xác định, test schema v3→v4 chưa chạy và support còn tickets. Viết handover **ít nhất 10 trường**; nêu điều kiện để ca mới ACK và vì sao chưa nên đánh Resolved.

### Bài tập 18 — Postmortem không đổ lỗi

Team viết postmortem: “Lập trình viên quên migration, hãy cẩn thận hơn.” Hãy thay bằng phân tích **trigger, ít nhất 3 contributing factors, impact chưa chắc chắn, 4 action items có owner/evidence**, phân loại Prevent/Detect/Mitigate. Vì sao “be more careful” không đủ?

### Bài tập 19 — Diễn tập có phát hiện link hỏng

Trong tabletop drill, alert trỏ tới dashboard 404; backup on-call đã nghỉ, một bước bảo user clear storage; iOS dSYM archive không còn. Hãy phân loại mức ưu tiên sửa, ownership, điều kiện chấp nhận và cách đo runbook usable sau khi sửa. Có cần chạy ngay một destructive test trên production để biết không?

### Bài tập 20 — Xây bộ runbook hoàn chỉnh cho module mobile

Tạo tối thiểu **12 Given–When–Then drills/tests**, bao phủ Android startup crash/ANR, iOS hang/symbolication, auth rotation, offline 200 pending, migration v3→v4, notification, camera/location, backend outage, security privacy, canary/pause/roll-forward, communication và shift handover.

Mỗi ca ghi **role/permission, fixture, app/build/OS, trigger, steps, expected/actual, stop/escalation, evidence và status**. Có ít nhất một test trên thiết bị thật, một test upgrade-in-place, một test negative privacy và một handover ACK. Trước khi thực thi, mọi case phải là **NOT_RUN**.

## 32. Gợi ý đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở đáp án 20 bài tập độc lập</summary>

**Bài 1 — Runbook startup.** Metadata phải có `RB-MOB-STARTUP-001`, owner/backup, app build/OS scope, trigger crash-rate, revision, alert/evidence links. Safety banner: **không uninstall/clear data khi có unsynced drafts**. Bước đầu: confirm build/cohort, kiểm crash stack đã symbolicate, so migration/in-place vs fresh, xem backend health; pause rollout nếu chứng cứ release-correlated và được Release phê duyệt. Hậu kiểm: app 1.9.0 mở DB v3→v4, giữ 1.000/200 và core flow; handover có next owner/ACK. “Restart server” có thể không liên quan client migration; uninstall xóa dữ liệu local chưa sync.

**Bài 2 — Local-save SLI.** Durable commits = 480, valid intents = 500; `480/500×100 = 96,00%`. Có 15 DB failures và 5 premature success UI, cả 20 không tính vào numerator. Toast count có thể là 485 nhưng không phản ánh durable writes. Alert nếu durable-save rate dưới **SLO chính thức qua cửa sổ đủ mẫu**, và hard alert tức thời khi phát hiện false-success/mất dữ liệu có chứng cứ; không tự dùng một ngưỡng % của bài làm policy production.

**Bài 3 — Severity.** Theo bảng ví dụ: A thường SEV-4 (UI cosmetic trên test) nếu không có accessibility blocker; B có thể SEV-1 hoặc SEV-2 tùy core availability/business impact, cần IC/Auth backend; C nên được coi **security/privacy critical** và escalate IC/Security/Data ngay dù mới một user báo vì cross-account exposure có thể lan rộng. Mức SEV chính xác theo policy tổ chức, không máy móc gán theo số người.

**Bài 4 — Startup sau upgrade.** Các bước: (1) không xóa storage, bảo toàn evidence; (2) identify build/OS/install path; (3) xác định crash signature/symbols; (4) tạo v3 legacy fixture bằng A; (5) upgrade-in-place B và kiểm schema/outbox; (6) xem migration scripts/DB open path và so fresh install. Pause rollout nếu impact, data owner/IC tham gia. Hậu kiểm: (a) launch core flow trên device impacted, (b) 1.000 records/200 pending/invariants còn và save bền, (c) crash rate cohort trở lại đủ ổn định. Không gọi resolved chỉ vì fresh install B PASS.

**Bài 5 — Symbols.** Android Kotlin/Java obfuscated crash cần **R8 mapping đúng build 1900**. Android native cần symbol files theo ABI/build ID nếu có `.so`. iOS cần **dSYM UUID đúng archive build 1900**; không dùng dSYM build 1800 dù cùng source module. Mapping/addresses thường đổi giữa compiler/R8/Xcode/SDK builds; dùng sai có thể tạo stack tên hàm giả và khiến fix sai chỗ.

**Bài 6 — Offline backlog.** Kiểm network state đầu tiên; 200 pending offline là trạng thái mong đợi trong một mức thời gian nhất định, chưa chứng minh server outage. Sau có mạng, kiểm OS constraints/worker scheduling, auth account, retry/5xx, server acceptance/correlation và reconciliation. User-safe message: “Phiếu đang được lưu trên thiết bị và chưa xác nhận đồng bộ lên máy chủ. Vui lòng không gỡ ứng dụng hoặc xóa dữ liệu. Khi mạng ổn định, hãy kiểm trạng thái đồng bộ trong ứng dụng; liên hệ hỗ trợ qua kênh chính thức nếu tiếp tục gặp lỗi.” Không khẳng định tất cả phiếu đã cloud-synced.

**Bài 7 — Timeout sau commit.** Root cause khả dĩ là thiếu **idempotency/reconciliation**, client tạo ID mới cho cùng logical operation sau timeout. Contract nên dùng stable operation ID từ local outbox, server dedupe và trả accepted/existing state; các retries giữ same ID. Data owner kiểm audit/opID + revisions, phân loại bản sao đúng theo policy, không xóa dữ liệu bừa bãi. Test fault injection “server commit xong, response lost” rồi retry cùng opID: chỉ **một** effect server, client reconcile đúng.

**Bài 8 — Migration data loss.** SEV đánh giá cao vì 200 pending chưa ở server; containment là pause rollout/hotfix plan, yêu cầu không clear/uninstall, có Data owner và IC. Test dùng **binary A tạo v3** với 1.000/200, nâng B in-place, verify file/DB/invariants và process-death. Fix explicit Room migration (không destructive fallback), kiểm schema exports và tests; 1.9.1 roll-forward có thể đọc v4/legacy path. Cài lại A không khôi phục drafts đã xóa và A có thể không hiểu DB v4.

**Bài 9 — Keychain lock.** `errSecInteractionNotAllowed` trong tình trạng chưa first unlock có thể là **temporarily unavailable**, không chứng minh token revoked/server invalid grant. Không xóa item hoặc drafts; worker chờ/reschedule, UI giải thích khi foreground theo policy; thử sau first unlock. Test iPhone vật lý đúng keychain accessibility/reboot/first unlock, app background/foreground, phân biệt not-found vs locked vs invalidated. Không giả simulator tái hiện mọi data protection states.

**Bài 10 — APNs stages.** Kiểm service/bundle ID/entitlements/APNs environment, device token và user authorization, payload type/size, OS Focus/settings, app state, extension handler và tap navigation. Ba nhánh hợp lệ: (a) provider accepted nhưng device không nhận được do connectivity/token state, (b) device nhận nhưng OS không hiển thị vì permission/Focus, (c) hiển thị nhưng tap/deep link sai account. Ghi server acceptance ≠ visible notification; test trên device và user settings tương ứng.

**Bài 11 — Native ABI.** Năm bước: (1) identify package/build ABI/OS/model; (2) inspect native libraries/APK splits từ AAB artifact; (3) kiểm vendor SDK `.so` và `System.loadLibrary` dependencies; (4) symbolicate native crash bằng symbols đúng ABI/build; (5) reproduce trên arm64 physical device, so baseline/candidate. Mitigation: update/repackage SDK đúng native slice hoặc feature fallback được phép; không buộc user reset. Emulator x86_64 không kiểm arm64 native loading/hardware HAL.

**Bài 12 — Background/energy.** Đo local save commit latency **thật**, số completed sync operations, pending backlog age, retry counts, wakeups, CPU time, network bytes và năng lượng trên **cùng số operations**. Giữ device, OS, brightness, thermal, low battery/network/charging state, app build và dataset. UI 200→80 ms có thể tốt nếu vẫn durable, nhưng worker mỗi phút offline có thể gây pin drain/SLO khác; fix backoff/constraints thay vì bỏ outbox hoặc báo SavedLocal trước commit. Không kết luận energy giảm chỉ từ CPU% foreground.

**Bài 13 — Canary.** A = `95/9500 = 1,00%`, B = `10/500 = 2,00%`, ratio `2,0×` trong fixture. B ít ANR tuyệt đối nhưng **tỷ lệ cao hơn**. Cần matched OS/device memory tier, app-usage intensity/time-of-day/network, sampling/telemetry coverage, rollout flags và uncertainty. Với risk/threshold phù hợp có thể pause/hạn chế rollout, không mở rộng chỉ dựa raw count.

**Bài 14 — Rollback.** Nhầm lẫn (1) pause chỉ chặn **phân phối tiếp**, máy đã update vẫn ở B; (2) DB v4 không tự trở lại v3 khi dùng binary A. Phương án an toàn thường là giữ pause và phát **roll-forward 1.9.1** đọc được v4/sửa lỗi, cùng backend feature flag/fallback nếu hỗ trợ; downgrade chỉ khi schema/distribution path đã kiểm. Thông báo: “rollout paused; 8% cohort đã cập nhật vẫn cần hotfix/monitoring”, với số liệu thực thay placeholder.

**Bài 15 — Token leak.** Bảy đầu việc: (1) mở incident SEV/security, IC/Security owner; (2) tạm ngừng tuyến log rò hoặc rollout theo approval; (3) giữ evidence tối thiểu bằng kênh forensics riêng; (4) đánh giá tokens/data/vendor access/retention và scope; (5) revoke/rotate session/keys phù hợp backend protocol; (6) sửa redaction HTTP/client/crash SDK, kiểm marker synthetic và auth integrity; (7) communication/legal/regulatory workflow và postmortem/actions. Không copy bearer tokens, passwords, OTP, raw user DB, ảnh GPS, crash raw body hoặc private signing keys vào ticket/chat phổ thông.

**Bài 16 — Mẫu user communication.** Một đáp án phù hợp:

> Chúng tôi đã ghi nhận tình trạng một số thiết bị Android sử dụng phiên bản 1.9.0 không mở được ứng dụng sau khi cập nhật. Nhóm kỹ thuật đang kiểm tra nguyên nhân và phạm vi ảnh hưởng; hiện chưa có kết luận đầy đủ về trạng thái các phiếu được lưu ngoại tuyến. Nếu bạn đang có phiếu chưa đồng bộ, vui lòng không gỡ cài đặt hoặc xóa dữ liệu ứng dụng để thử khắc phục. Hãy giữ thiết bị và ghi lại phiên bản ứng dụng, phiên bản Android cùng thời điểm lỗi nếu có thể. Bạn có thể báo sự cố qua kênh hỗ trợ chính thức của đơn vị. Chúng tôi sẽ thông báo khi có hướng xử lý đã được xác minh.

Đoạn này không hứa ETA và không khẳng định dữ liệu đã mất hoặc chắc chắn an toàn; trong sản phẩm thật phải thay kênh hỗ trợ và xác nhận phạm vi phiên bản bằng evidence.

**Bài 17 — Handover.** Trường tối thiểu: incident ID, severity, status `MITIGATED_NOT_RESOLVED`, timestamp+timezone, build/OS/cohort, affected users estimate/unknown, facts, unknowns, actions taken và observed effect, do-not-do, pending device tests, next actions/owners, escalation, evidence/runbook links, receiver ACK. Ca mới cần đọc/hiểu trạng thái và có quyền hoặc plan xin quyền; nếu chưa ACK thì escalation IC. Chưa Resolved vì crash vẫn ảnh hưởng máy đã update và migration data test chưa chạy.

**Bài 18 — Postmortem.** Trigger có thể là Room migration chưa đăng ký; contributing factors: (1) CI chỉ fresh install, (2) fixture không có 200 pending, (3) alert không phân tầng upgrade path, (4) support script hướng dẫn clear storage. Impact: không mở được data của một số users; **data loss chưa được chứng minh**. Actions có owner/evidence: *Prevent* Data owner thêm v3→v4 in-place tests 1.000/200; *Prevent* Android owner chặn destructive fallback; *Detect* Observability owner thêm alert theo install path; *Mitigate* Support owner sửa script cấm uninstall trước sync, diễn tập; Release owner kiểm pause/hotfix. “Be careful” không cho biết hệ thống sẽ ngăn lỗi lặp lại thế nào.

**Bài 19 — Drill findings.** Ưu tiên ngay bước **clear storage** vì có thể làm mất dữ liệu; support/IC owner sửa và duyệt. Dashboard 404 và backup on-call đã nghỉ là operational blockers cần Observability/On-call owner sửa routing/link/access. Mất dSYM làm thiếu evidence; Release/iOS owner sửa artifact retention, test symbolication đúng build. Chạy drill lại với responder khác, đo tìm runbook/ACK, khả năng đọc dashboard/stack và STOP conditions; không cần/không được thực hiện destructive production test không được phê duyệt.

**Bài 20 — Bộ drills.** Ví dụ 14 cases: (1) Android startup crash, (2) Android ANR, (3) iOS hang/dSYM, (4) refresh single-flight+late callback, (5) offline 200 pending, (6) server commit/timeout/idempotency, (7) Room v3→v4 upgrade-in-place, (8) iOS Core Data/SwiftData restore, (9) push provider vs visible, (10) camera physical device, (11) location permission denied, (12) privacy token marker leak, (13) canary 2% vs 1% + pause/roll-forward, (14) handover ACK giữa ca. Mỗi case ghi build/OS/actor/right, synthetic fixture, expected, actual evidence, stop/escalation, `NOT_RUN` ban đầu. Critical No-Go: mất 200 pending hoặc lộ dữ liệu U7→U8 dù test UI thành công.

</details>

## 33. Tài liệu chính thức và gợi ý nguồn vận hành

Các nguồn dưới đây giúp **đối chiếu API và phương pháp** khi nhóm áp dụng runbook. OS, SDK, store UI, API versions và policy thay đổi theo thời gian. Mọi URL cần được owner kiểm lại khi dùng thực tế; các bước/runbook trong bài **không được diễn tập hay thực thi trên production** chỉ vì xuất hiện trong tài liệu.

### 33.1. Android Developers

1. **Android vitals:** https://developer.android.com/topic/performance/vitals
2. **Android app performance:** https://developer.android.com/topic/performance
3. **Android debugging:** https://developer.android.com/studio/debug
4. **Android WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager
5. **Room database migrations:** https://developer.android.com/training/data-storage/room/migrating-db-versions
6. **Android Keystore:** https://developer.android.com/privacy-and-security/keystore
7. **Android backup:** https://developer.android.com/identity/data/autobackup
8. **Android platform behavior changes:** https://developer.android.com/about/versions
9. **Android Macrobenchmark:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview
10. **App quality guidance:** https://developer.android.com/quality

Khi áp dụng, đối chiếu **Android target/runtime API, merged manifest, signed build, WorkManager version, actual Room schema**. Android vitals và crash tools có sampling/delay, không thể khẳng định tất cả thiết bị đều gửi đầy đủ dữ liệu.

### 33.2. Apple Developer

1. **App crash reports and diagnostics:** https://developer.apple.com/documentation/xcode/acquiring-crash-reports-and-diagnostic-logs
2. **MetricKit:** https://developer.apple.com/documentation/metrickit
3. **Instruments:** https://developer.apple.com/documentation/xcode/instruments
4. **Testing apps in Xcode:** https://developer.apple.com/documentation/xcode/testing-your-apps-in-xcode
5. **BackgroundTasks:** https://developer.apple.com/documentation/backgroundtasks
6. **UserNotifications:** https://developer.apple.com/documentation/usernotifications
7. **Push notifications:** https://developer.apple.com/notifications/
8. **Keychain Services:** https://developer.apple.com/documentation/security/using-the-keychain-to-manage-user-secrets
9. **Core Data migration:** https://developer.apple.com/documentation/coredata/migrating-your-data-model-automatically
10. **SwiftData:** https://developer.apple.com/documentation/swiftdata
11. **App Store Connect Help:** https://developer.apple.com/help/app-store-connect/

Khi dùng crash reports, kiểm **dSYM UUID của đúng archive**, Build number, OS/device và data access permissions. iOS BGTask không hứa chạy đúng thời điểm; push provider accepted không là bằng chứng notification đã hiển thị.

### 33.3. Reliability, security và vận hành

1. **Google SRE incident management:** https://sre.google/workbook/incident-response/
2. **Google SRE being on-call:** https://sre.google/sre-book/being-on-call/
3. **Google SRE postmortem culture:** https://sre.google/sre-book/postmortem-culture/
4. **OWASP Mobile Application Security Verification Standard:** https://mas.owasp.org/MASVS/
5. **OWASP Mobile Application Security Testing Guide:** https://mas.owasp.org/MASTG/

SRE và OWASP cung cấp nguyên tắc reliability/security, nhưng **không thay policy thực tế** về incident severity, phân quyền, lưu evidence, thông báo pháp lý, thời gian lưu dữ liệu hay người được phép revoke session/xóa records. Tổ chức cần ghi policy riêng có owner.

### 33.4. Những thông tin phải xác minh tại thời điểm dùng

| Thông tin | Nguồn cần có | Vì sao |
| --- | --- | --- |
| Release/staged rollout controls | Play Console/App Store Connect tại thời điểm phát hành | UI/policy thay đổi |
| On-call roster | Internal paging/on-call system | Người trực có thể đổi |
| Alert thresholds/SLIs | Monitoring + SLO documents | Ngưỡng thuộc tổ chức |
| Current build/OS coverage | Release artifact/telemetry | Đúng affected cohort |
| Data schema | Repo migration/schema artifact được duyệt | Lệnh read-only phải đúng |
| Signing secrets access | Secret manager/IAM approved workflow | Không lưu secret trong runbook |
| Privacy/retention | Internal legal/privacy policy | Không xuất PII tùy tiện |
| Store requirements/deadlines | Official current notices | Không dùng hạn đã cũ |
| Support channels | Internal support directory | Không invent địa chỉ |
| Escalation times | Current incident response policy | Không bịa SLA |

### 33.5. Mẫu xác nhận “đã được diễn tập”

~~~text
Runbook ID/revision: RB-MOB-MIGRATION-001 v2
Verified on: YYYY-MM-DD
Environment: Staging physical Android device, API/build recorded
Operator: authorized responder not authoring the runbook
Scenario: A v3 -> B v4 with 1000 rows and 200 pending
Observed: [actual recorded outcome]
Pass/Fail/NotRun: [result]
Evidence: [approved redacted artifact link]
Known gaps: [device/OS/cohort not covered]
Owner acknowledgment: [role, not secret]
Next review trigger: [next release/schema change]
~~~

Không ghi `PASS` cho ô **Observed** chỉ vì case specification đã mô tả expected. Bài này chỉ tạo **nội dung hướng dẫn và test specifications**, không có evidence từ việc chạy incident drill, Android/iOS device test hoặc hệ thống release.

## 34. Tổng kết

**Một runbook hoàn chỉnh phải giúp người khác ứng phó đúng khi người viết không có mặt.** Nó không chỉ chứa lệnh mà phải có trigger, scope, owner, severity guidance, chứng cứ, điều không được làm, nhánh chẩn đoán, thao tác được phép, hậu kiểm, escalation, communication và trạng thái bàn giao được xác nhận.

Với ứng dụng di động, việc xử lý sự cố phải tôn trọng các ranh giới đặc thù của **Android/iOS và vòng đời ứng dụng**: process death, permissions, Keychain/Keystore, WorkManager/BGTask, camera/location, APNs/FCM, signing, SDK và các loại crash/ANR/hang khác nhau. **Ứng dụng có thể đã lưu dữ liệu ở máy mà chưa đồng bộ lên server**, nên tránh mọi hướng dẫn uninstall/clear data khi chưa xác nhận outbox an toàn. Phiếu U7, 200 pending operations và ảnh đính kèm phải được bảo vệ khi login, migration, rollback và hỗ trợ người dùng.

Phản ứng với sự cố cần theo vòng **phát hiện → xác minh tác động → phân loại → giảm thiểu → kiểm phục hồi → truyền thông → postmortem**. Một lần pause rollout chỉ hạn chế phân phối tiếp; không chữa những máy đã cập nhật. Một binary rollback không tự đảo Room/SwiftData schema hoặc server token rotation. Một lần restart service cũng không chứng minh dữ liệu và trải nghiệm đã bình thường. **Mỗi quyết định phải có actor, bằng chứng và tiêu chí hậu kiểm.**

**Bàn giao là phần bắt buộc của reliability.** Trạng thái `Mitigated` khác `Resolved`; ca sau cần biết điều đã chứng minh, điều chưa biết, hành động đã làm, thao tác nguy hiểm, công việc tồn và người chịu trách nhiệm. Người nhận phải **ACK** và có đường truy cập an toàn, không được chia sẻ production credentials trong tài liệu. Postmortem nên xem cả yếu tố hệ thống, có action items Prevent/Detect/Mitigate với owner và evidence, thay vì đổ lỗi cá nhân.

Cuối cùng, runbook phải được **diễn tập, kiểm tra và cập nhật** sau release, SDK/OS change, incident hoặc thay đội ngũ. Bộ 80 ca RB và 20 bài tập trong bài này là cơ sở để luyện tập, **không phải kết quả đã thực thi**. Khi đưa vào vận hành thật, nhóm cần điền phiên bản, SLO, escalation, quyền, thiết bị, bằng chứng và review date của chính mình, đánh dấu rõ **NOT_RUN/BLOCKED/UNKNOWN** trước khi có xác minh.

Nguyên tắc ghi nhớ: **Giữ an toàn dữ liệu và quyền riêng tư trước, thu đúng bằng chứng, giảm tác động bằng thao tác được phép, xác minh user journey thật, rồi bàn giao rõ trách nhiệm.** Một runbook có thể dùng được trong sự cố là kết quả của kỹ thuật, vận hành, QA, security và support cùng kiểm chứng, không phải một tài liệu viết một lần rồi cất đi.
