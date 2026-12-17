# Xây dựng proof of concept cho luồng khó trước khi cam kết

Một bản demo mở được trên Android và iOS chưa chứng minh rằng kiến trúc đa nền tảng phù hợp với sản phẩm. Luồng thật thường có nhiều ràng buộc cùng lúc: người dùng phải đăng nhập đúng tài khoản, tạo dữ liệu khi offline, xin quyền camera đúng lúc, lưu ảnh bền vững, tiếp tục đồng bộ sau khi app bị hệ điều hành dừng và thông báo kết quả theo cách trợ năng có thể sử dụng. Nếu chỉ prototype màn hình đăng nhập hoặc một danh sách đơn giản, nhóm vẫn chưa biết phần khó nhất có hoạt động trên hai nền tảng hay không.

Bài thuộc chương **Giải pháp đa nền tảng** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Đề bài trực tiếp là **“Xây dựng proof of concept cho luồng khó trước khi cam kết”**.

> **Nguyên tắc:** chọn một hoặc vài luồng có rủi ro kỹ thuật cao, đặt giả thuyết có thể bác bỏ, dựng một lát cắt dọc chạy qua UI → domain → platform adapter → storage/network → kết quả quan sát được, rồi đo trên thiết bị và môi trường mục tiêu. Chỉ cam kết kiến trúc khi bằng chứng trả lời được các câu hỏi quan trọng.

Toàn bộ tên app, mã tài khoản, note, operation, thời lượng và ngưỡng trong bài là **fixture tổng hợp để học tập (synthetic)**. Các đoạn Kotlin, Swift, Dart, TypeScript, YAML và shell là mẫu minh họa, chưa được build hoặc chạy. Ma trận kiểm thử là kế hoạch test, không phải kết quả test đã thực thi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt spike, prototype, proof of concept (PoC), MVP và production implementation.
2. Xác định các luồng có rủi ro cao trước khi chọn native UI, shared UI hoặc chia sẻ theo feature.
3. Viết giả thuyết, câu hỏi kỹ thuật, tiêu chí đạt/trượt và điều kiện dừng cho một PoC.
4. Chọn phạm vi đủ nhỏ để kiểm chứng một rủi ro, nhưng đủ thật để không tạo kết luận giả.
5. Thiết kế vertical slice bao gồm UI, domain, native adapters, persistence, API contract và telemetry.
6. Prototype offline-first, camera/media, permissions, authentication, background work, accessibility và performance.
7. Kiểm tra khả năng tương thích giữa Android/iOS, framework/plugins, SDK và backend.
8. Tạo synthetic fixtures và môi trường test an toàn, không dùng dữ liệu production không cần thiết.
9. Đo thời gian, reliability, resource usage, test effort và native escape-hatch cost.
10. Phân biệt kết quả “đã chạy”, “chưa chạy”, “bị chặn” và “không áp dụng”.
11. Dùng evidence để tiếp tục, thay đổi boundary, chọn native implementation hoặc dừng một hướng.
12. Ghi decision record và kế hoạch chuyển PoC thành sản phẩm mà không bê nguyên code thử nghiệm vào production.

## 2. PoC là gì và không phải là gì?

### 2.1. Bốn loại hoạt động thường bị gọi chung là prototype

| Loại | Câu hỏi cần trả lời | Đầu ra điển hình | Có phải production-ready? |
|---|---|---|---|
| **Spike** | Một unknown cụ thể có giải được không? | Thử nghiệm ngắn, kết luận kỹ thuật | Không |
| **Prototype** | User/flow có thể tương tác và hiểu được không? | Mock, clickable flow, UI demo | Không |
| **Proof of concept (PoC)** | Một giả thuyết kỹ thuật/rủi ro có thể đạt yêu cầu trong môi trường mục tiêu không? | Vertical slice + evidence + giới hạn | Không mặc định |
| **MVP** | Giá trị tối thiểu nào có thể phát hành cho người dùng thật? | Product scope có security, support, release và operations | Có thể phát hành nếu đạt production gates |

Spike có thể chỉ là một đoạn thử native camera API. Prototype có thể mô phỏng màn hình đồng bộ. PoC cần chứng minh camera permission, asset persistence và upload qua lifecycle thực trên các OS mục tiêu. MVP phải thêm bảo mật, migrations, telemetry, accessibility, support và release controls.

### 2.2. PoC kiểm chứng giả thuyết, không phải làm một sản phẩm thu nhỏ

Ví dụ câu hỏi mơ hồ:

> “Flutter có phù hợp không?”

Chuyển thành giả thuyết có thể kiểm chứng:

> “Một luồng tạo note offline, chụp một ảnh, đóng/mở lại app và đồng bộ một lần có thể chạy bằng shared UI trên Android và iOS mà không mất draft, không gắn ảnh sai tài khoản và đạt ngưỡng thời gian thao tác đã thống nhất trên thiết bị mục tiêu.”

Giả thuyết này có thể **đạt**, **trượt**, hoặc **chưa đủ evidence**. Nó cũng làm rõ phạm vi chưa được chứng minh: notification scheduling, nhiều ảnh, conflict phức tạp, migration từ bản cũ hoặc tải nền lâu dài có thể vẫn chưa được kiểm tra.

### 2.3. Không dùng demo happy path làm bằng chứng duy nhất

Một demo có thể hoạt động khi:

- Thiết bị luôn online.
- User đã cấp mọi quyền từ trước.
- App không bị kill.
- Chỉ có một account.
- Server trả lời ngay và không conflict.
- Dữ liệu nhỏ, không có file lớn.
- Người thử chỉ dùng một cỡ màn hình và một locale.

Production có thể gặp điều kiện ngược lại. PoC có giá trị phải thử **failure paths, lifecycle transitions và boundary conditions** của luồng được chọn.

### 2.4. Đầu ra tối thiểu của một PoC tốt

1. Brief nêu câu hỏi, giả thuyết, scope, assumptions và owner.
2. Build hoặc artifact có thể tái lập trên đúng target platform.
3. Synthetic fixtures và kịch bản chạy được lặp lại.
4. Evidence gồm logs đã scrub, measurements, test results và OS/build versions.
5. Bảng đạt/trượt/chưa biết cho từng tiêu chí.
6. Known limitations và các phần chưa được kiểm tra.
7. Decision record: tiếp tục, đổi boundary, chọn phương án khác hoặc dừng.
8. Kế hoạch production hardening nếu quyết định tiếp tục.

## 3. Vì sao phải kiểm luồng khó trước khi cam kết?

### 3.1. Rủi ro thường tập trung ở các boundary

| Boundary | Unknown thường gặp | Hậu quả nếu phát hiện muộn |
|---|---|---|
| Shared code ↔ native API | Plugin thiếu API, bridge không hỗ trợ lifecycle | Viết lại feature hoặc tách native |
| UI ↔ accessibility tree | Focus/semantics không đúng trên OS | Không đạt acceptance hoặc người dùng không thao tác được |
| App ↔ OS lifecycle | Callback bị gián đoạn khi background/kill | Mất trạng thái hoặc job treo |
| Local DB ↔ file system | Transaction không bao trùm file attachment | Note có reference tới file mất |
| Client ↔ server | Retry, revision, auth và idempotency | Duplicate hoặc mất dữ liệu |
| Framework ↔ build pipeline | Native plugin/SDK incompatibility | Release bị block |
| Runtime ↔ device resources | Startup, memory, camera preview, battery | UX kém trên thiết bị thật |

### 3.2. Ưu tiên theo rủi ro, không theo độ đẹp của demo

Một cách xếp hạng đơn giản:

\[
Risk = Likelihood \times Impact \times Uncertainty
\]

Có thể chấm mỗi yếu tố từ 1 đến 5 để tạo thứ tự điều tra. Đây là **heuristic nội bộ**, không phải xác suất thống kê. Impact nên xét dữ liệu mất, quyền truy cập sai, privacy, accessibility, release blocker và chi phí rewrite. Uncertainty cao nghĩa là nhóm chưa có evidence đủ tin cậy.

| Ví dụ | Likelihood | Impact | Uncertainty | Điểm heuristic |
|---|---:|---:|---:|---:|
| Màu button trên settings | 2 | 1 | 1 | 2 |
| Camera plugin xử lý permission/lifecycle | 4 | 4 | 4 | 64 |
| Offline outbox sau process death | 4 | 5 | 5 | 100 |
| Deep link tới note của account khác | 3 | 5 | 4 | 60 |
| Scroll list đơn giản | 2 | 2 | 2 | 8 |

Điểm chỉ giúp thảo luận ưu tiên. Không được dùng nó để bù trừ một yêu cầu an toàn/bảo mật bắt buộc bằng điểm thấp ở feature khác.

### 3.3. Tìm “unknown có thể làm đổi quyết định”

Hỏi:

- Nếu plugin không hỗ trợ Android/iOS deployment target, kiến trúc có đổi không?
- Nếu background execution không đúng lịch nghiệp vụ, product có chấp nhận không?
- Nếu screen reader không đọc được shared chart, có native fallback không?
- Nếu local DB/file persistence không atomic, có thể thay adapter không?
- Nếu build pipeline cần hai team riêng, chi phí có còn hợp lý không?

Nếu câu trả lời có thể khiến team đổi kiến trúc, đó là ứng viên PoC sớm.

### 3.4. Luồng khó thường là chuỗi nhiều boundary

Ví dụ “chụp ảnh khi offline rồi sync” gồm:

1. User có session hợp lệ.
2. UI bắt đầu capture.
3. OS permission/camera flow.
4. App nhận media reference.
5. File được copy vào app-private storage hoặc vùng quản lý phù hợp.
6. Note và attachment metadata được lưu có kiểm soát transaction.
7. Outbox được ghi trước khi báo saved.
8. App có thể bị kill.
9. Khi điều kiện cho phép, worker upload file.
10. Backend trả receipt/revision.
11. Local state được cập nhật.
12. UI render trạng thái đồng bộ.

Một mock màn hình không kiểm chứng được phần lớn chuỗi này.

## 4. Chọn một luồng PoC đủ hẹp nhưng đủ thật

### 4.1. Chọn vertical slice thay vì demo ngang

**Demo ngang:** tạo nhiều màn hình có dữ liệu giả nhưng không có persistence, permission hoặc API thật.

**Vertical slice:** một use case đi qua các layer cần thiết, có thể chỉ một entity/attachment, nhưng thực sự persist, xử lý lifecycle, gọi adapter và quan sát kết quả.

```mermaid
flowchart TB
  U["User action in UI"] --> P["Presentation state"]
  P --> D["Domain/use case"]
  D --> A["Native/platform adapter"]
  A --> L["Local persistence / file"]
  A --> N["Network / OS capability"]
  N --> R["Receipt / callback / OS result"]
  R --> D
  D --> P
  P --> V["Observable outcome"]
```

Một vertical slice không cần bao phủ toàn bộ sản phẩm. Nó cần chứa các boundary mà giả thuyết muốn kiểm tra.

### 4.2. Phạm vi mẫu cho luồng offline note + ảnh

| Bao gồm | Chưa bao gồm |
|---|---|
| Một note synthetic | Tìm kiếm, báo cáo và dashboard |
| Một account fixture | Multi-tenant administration |
| Một ảnh cỡ nhỏ và một attachment reference | Batch media, video và camera editing |
| Persist local note/outbox | Offline migration từ nhiều năm dữ liệu |
| Một lần retry sau reconnect | Sync hàng nghìn items đồng thời |
| Server mock hoặc test API được phép | Production customer data |
| Android và iOS target build | Mọi OS version/OEM |
| Một accessibility flow quan trọng | Full product accessibility certification |

Giới hạn scope phải được ghi thành văn bản. “Chưa kiểm tra” không có nghĩa “chắc chắn hoạt động”.

### 4.3. Chọn thiết bị và môi trường ngay từ đầu

Ghi:

- Android OS/API level, device class, manufacturer nếu cần.
- iOS version, device model và deployment target.
- Framework/runtime/plugin versions.
- Build mode (debug/profile/release-like).
- Backend endpoint/environment và schema version.
- Network profile (online, offline, flaky/slow).
- Locale, display size/font scaling, screen reader state.
- Permission state trước khi chạy.

Một kết quả từ simulator không tự chứng minh camera, background execution hoặc memory pressure trên thiết bị thật.

### 4.4. Đừng thử mọi thứ cùng lúc

Nếu PoC đồng thời đổi framework, database, auth provider, API contract và navigation, khi fail sẽ khó xác định nguyên nhân. Cố định những thành phần không thuộc giả thuyết hoặc dùng adapter/fake có chủ đích. Thay đổi một biến chính mỗi experiment, ghi lại các biến môi trường khác.

## 5. Viết experiment brief và tiêu chí có thể bác bỏ

### 5.1. Mẫu brief

```text
POC ID: MOBILE-POC-01
Question:
  Can the proposed cross-platform architecture complete [critical flow]
  on the supported Android and iOS targets?

Hypothesis:
  [A falsifiable statement with measurable outcomes]

User/business value:
  [What product risk this removes]

Scope:
  [One vertical slice and explicit exclusions]

Targets:
  [Devices, OS versions, framework/runtime/plugin versions]

Dependencies:
  [Backend contract, credentials, test service, native APIs]

Acceptance:
  [Thresholds, correctness, accessibility, failure recovery]

Stop conditions:
  [Security/data-loss/unsupported API/failed hard gate]

Evidence:
  [Build IDs, test run IDs, scrubbed logs, measurements]

Owner/reviewers:
  [Names/roles in the real project]
Timebox:
  [Start/end date and review checkpoint]
```

Đây là template; các field phải được điền theo dự án thật. Không để “nhanh”, “ổn định”, “native-like” làm tiêu chí không đo được.

### 5.2. Acceptance criteria nên có bốn loại

1. **Correctness:** dữ liệu, state transitions, authorization và retry đúng.
2. **Reliability:** process death, timeout, permission denial và reconnect không làm mất dữ liệu.
3. **Experience:** accessibility, input, layout, latency và feedback đạt yêu cầu.
4. **Operability:** build lặp lại được, logs đủ chẩn đoán, owner biết xử lý lỗi.

Ví dụ synthetic:

| Tiêu chí | Expected |
|---|---|
| Note được lưu offline | Sau local transaction thành công mới báo “Đã lưu trên thiết bị” |
| App bị kill/reopen | Note và outbox vẫn tồn tại |
| Retry cùng operation ID | Không tạo duplicate |
| Account switch | Không hiển thị attachment/note của account cũ trong account mới |
| Permission bị từ chối | Có fallback và không crash |
| Screen reader | User có thể tạo note và đọc trạng thái save/sync |
| Release-like build | Có thể build và cài trên target đã khai báo |

### 5.3. Tách hard gates và soft goals

**Hard gate:** không mất dữ liệu đã xác nhận lưu; không leak account; permission flow tuân OS; app build trên target bắt buộc; accessibility yêu cầu pháp lý/sản phẩm được đáp ứng.

**Soft goal:** giảm thời gian triển khai, tăng tỷ lệ shared UI, giảm số dòng code, cải thiện một số animation. Soft goal không được bù cho hard gate bị fail.

### 5.4. Định nghĩa trước cách đo

Ví dụ:

- Save latency: từ user action đến khi local transaction commit, đo bằng monotonic clock.
- Sync latency: phân biệt client enqueue, request start, server receipt và local ACK.
- Startup: cold start đến first usable frame theo định nghĩa rõ.
- Crash-free: cần số lần chạy/số sessions và khoảng quan sát; PoC nhỏ không đủ suy population rate.
- Memory: ghi tool, build mode, device và sampling point.
- Accessibility: task completion bằng TalkBack/VoiceOver, không chỉ số lượng labels.

Đừng thay metric sau khi đã thấy kết quả chỉ để biến fail thành pass.

## 6. Thiết kế PoC để kiểm chứng boundary kiến trúc

### 6.1. Mô hình ba phần

- **Shared core:** domain entities, validation, workflow policy, serialization contract hoặc sync rules có thể dùng chung.
- **Platform adapters:** camera, permissions, file storage, local database, secure storage, notification/background scheduling.
- **Presentation/app shell:** UI framework, navigation, lifecycle integration và error presentation.

PoC cần làm rõ boundary nào đang được kiểm. Ví dụ nếu giả thuyết là shared UI plugin camera, hãy kiểm chính plugin/lifecycle thật; không thay camera bằng fake rồi kết luận plugin hoạt động.

### 6.2. So sánh các phương án trong cùng một experiment

Nếu có hai ứng viên kiến trúc:

| Phương án A | Phương án B |
|---|---|
| Native UI + shared domain | Shared UI + shared domain |
| Cùng API contract | Cùng API contract |
| Cùng synthetic fixtures | Cùng synthetic fixtures |
| Cùng device classes | Cùng device classes |
| Cùng acceptance criteria | Cùng acceptance criteria |
| Ghi riêng effort/defects/risks | Ghi riêng effort/defects/risks |

Không so một phương án được polish ba ngày với phương án kia chỉ có demo hai giờ. Timebox, skillset, scope và điều kiện môi trường cần tương đương hoặc được ghi nhận.

### 6.3. Khi nào dùng fake/mock?

Mock hữu ích để cô lập domain behavior, mô phỏng timeout/conflict và tạo lỗi lặp lại. Nhưng:

- Fake camera không chứng minh camera plugin.
- Mock server không chứng minh auth/session của backend.
- Fake repository không chứng minh local transaction/file persistence.
- Simulated background callback không chứng minh OS scheduler.
- Screenshot mock không chứng minh accessibility semantics.

Gắn nhãn evidence **SIMULATED**, **INTEGRATION** hay **DEVICE** để không nâng mức tin cậy vượt quá thực tế.

### 6.4. Tách code dùng thử khỏi production

PoC có thể có shortcuts nhưng cần:

- Package/module path rõ là experiment.
- Test credentials và synthetic accounts.
- Feature flag hoặc build flavor riêng.
- Không dùng production signing secrets/API tokens.
- Không log raw notes, images hoặc auth tokens.
- README/brief chỉ ra code nào throwaway và code nào có thể tái sử dụng sau review.
- Không merge trực tiếp prototype code thành production chỉ vì demo đã pass.

### 6.5. Điều kiện kết thúc

PoC kết thúc khi:

- Đã chạy đủ acceptance tests trong scope.
- Đã ghi kết quả cả Android và iOS, kể cả blocked/failed.
- Đã trả lời hypothesis hoặc chứng minh chưa đủ evidence.
- Đã ghi known limitations và risks.
- Đã có decision owner/reviewer.
- Đã quyết định next step: production design, PoC mở rộng, đổi kiến trúc hoặc stop.

Không kéo dài PoC vô hạn để tránh đưa ra quyết định.

## 7. PoC offline-first: chứng minh dữ liệu sống sót qua lifecycle

### 7.1. Luồng cần kiểm

Với fixture `NOTE-204` thuộc `ACCOUNT-A`, người dùng tạo một note khi không có mạng. Sau khi lưu local, app có thể bị force-stop/kill, khởi động lại, reconnect, retry upload và nhận server receipt. PoC cần chứng minh:

1. Note được persist bền vững trước khi UI báo đã lưu.
2. Outbox operation và note có quan hệ nhất quán.
3. Retry dùng cùng operation ID, không duplicate.
4. Conflict/revision mismatch được giữ lại để giải quyết.
5. Process death không làm mất dữ liệu đã commit local.
6. Account switch không đưa note/outbox của A sang B.

### 7.2. State machine tối thiểu

```mermaid
stateDiagram-v2
  [*] --> Editing
  Editing --> SavingLocal: user saves
  SavingLocal --> PendingSync: local transaction commits
  SavingLocal --> SaveFailed: local write fails
  SaveFailed --> Editing: retry/edit
  PendingSync --> Uploading: sync policy allows
  Uploading --> Synced: server receipt persisted locally
  Uploading --> Conflict: revision mismatch
  Uploading --> Retryable: timeout/transient failure
  Retryable --> Uploading: retry same operation ID
  Conflict --> PendingResolution: preserve local and server copies
  PendingResolution --> PendingSync: user resolves and creates new operation
```

State `Synced` chỉ được ghi sau khi app xác minh receipt theo API contract và persist receipt/local revision. Một HTTP 202 hoặc socket response chưa xác nhận transaction cuối cùng có thể chỉ có nghĩa server đã nhận request.

### 7.3. Transaction boundary giữa note và outbox

Pseudo-SQL:

```sql
BEGIN TRANSACTION;

INSERT INTO notes (
  note_id, owner_scope, payload_json, local_revision, sync_state
) VALUES (
  'NOTE-204', 'ACCOUNT-A', :payload, 1, 'PENDING_SYNC'
);

INSERT INTO outbox (
  operation_id, owner_scope, aggregate_id, operation_type, state
) VALUES (
  'OP-204', 'ACCOUNT-A', 'NOTE-204', 'SUBMIT_NOTE', 'QUEUED'
);

COMMIT;
```

Đây là schema minh họa, chưa phải migration/SQL production. Nếu note và outbox ở hai store không cùng transaction, PoC phải chứng minh recovery strategy: transactional outbox, journal/reconciliation hoặc cách khác có thể phục hồi sau crash. Không giả file attachment và database row tự động atomic.

### 7.4. Retry idempotent

```text
send(operationId, payload, expectedRevision):
    load persisted operation
    verify active account owns operation
    submit with same operationId on every retry
    if server returns committed receipt:
        transactionally persist receipt + new revision + ACK state
    if server returns conflict:
        preserve local and server versions
    if transient error:
        retain queued state and retry under backoff policy
    if auth expired:
        pause and require session recovery
```

Client không tự tạo operation ID mới cho mỗi network retry. Backend cần idempotency contract và server-side deduplication; PoC mock chỉ kiểm tra client behavior, không chứng minh production API đã có deduplication.

### 7.5. Bài test process death

1. Xóa data test cũ, login synthetic account A.
2. Tắt network.
3. Tạo note và attachment theo scope.
4. Đợi local transaction hoàn tất, xác minh UI báo `Saved locally`.
5. Force-stop/kill app theo cách phù hợp từng OS.
6. Khởi động lại app, xác minh note/outbox còn nguyên.
7. Bật network, chạy sync.
8. Mô phỏng ACK lost sau server commit.
9. Retry cùng operation ID.
10. Xác minh một note server, một receipt và local state nhất quán.

Không chỉ nhấn nút Home rồi kết luận đã test process death; background, suspended và killed là các trạng thái khác nhau.

### 7.6. Account switch khi callback đang bay

Nếu request của A đang in-flight rồi user logout và login B:

- Increment session/account generation token.
- Cancel requests nếu có thể; nếu không, fence callback.
- Không ghi receipt vào active repository B.
- Không hiển thị note/attachment A trên screen B.
- Không xóa operation A nếu policy cần giữ để reconcile khi A đăng nhập lại.
- Backend xác thực owner ở mọi endpoint.

PoC cần test response đến **sau** account switch, không chỉ switch khi không có request.

## 8. PoC authentication, session và deep links

### 8.1. Câu hỏi kỹ thuật

- Shared UI framework có mở browser/system auth session đúng platform không?
- Redirect/deep link có trở về đúng app/build flavor?
- PKCE/state/nonce được giữ an toàn qua app suspension không?
- Token lưu trong secure storage phù hợp OS không?
- Refresh token rotation và concurrent requests được xử lý thế nào?
- Logout có xóa đúng credentials/cache của account hiện tại không?
- Deep link tới resource protected có chờ authentication và server authorization không?

### 8.2. Luồng thử nghiệm

```mermaid
sequenceDiagram
  participant U as User
  participant A as Mobile app
  participant B as Browser/OS auth
  participant S as Identity server
  participant API as App backend
  U->>A: Tap sign in
  A->>B: Start authorization with PKCE
  B->>S: Authenticate
  S-->>B: Redirect with authorization code
  B-->>A: Verified redirect/deep link
  A->>S: Exchange code + verifier
  S-->>A: Tokens
  A->>A: Persist credentials securely
  A->>API: Request account-scoped data
  API-->>A: Authorized response
```

Sơ đồ chỉ là luồng OAuth/OIDC khái niệm. Thực thi phải theo identity provider contract, native redirect registration và security review. Không tự xây một flow password/token tùy tiện trong PoC rồi xem đó là giải pháp production.

### 8.3. PoC không dùng token thật trong logs

- Dùng identity tenant và account synthetic được cấp riêng.
- Không ghi authorization code, access token, refresh token hoặc PKCE verifier vào logs.
- Redact URL query khi callback có code/state.
- Kiểm certificate/network trust theo chính sách dự án.
- Token chỉ lưu trong secure storage adapter; không dùng preferences/plaintext.
- Khi account switch, clear/invalidate state theo owner.
- Có test expired/revoked token và refresh race.

### 8.4. Deep link security

Test:

1. Link hợp lệ đến note do account hiện tại sở hữu.
2. Link mở app khi chưa đăng nhập.
3. Link giả mạo hoặc malformed.
4. Link trỏ resource của account khác.
5. Link tới app build flavor/environment sai.
6. Callback tới khi app cold-start, warm-start hoặc đang background.

Không coi việc app mở được deep link là authorization thành công. Backend vẫn quyết định user có quyền đọc resource.

## 9. PoC camera, media và permission

### 9.1. Chọn câu hỏi có rủi ro thật

Đừng chỉ hỏi “camera có mở không?”. Cần kiểm:

- Runtime permission states và Settings return.
- Picker/capture cancellation.
- Camera unavailable/busy.
- Activity/scene recreation và process death.
- Image size, orientation, EXIF metadata và compression.
- Temporary URI/file lifetime.
- App-private storage và backup/retention policy.
- Upload resume/retry và file integrity.
- Accessibility của capture controls.

### 9.2. Capability contract

```text
CameraGateway:
  availability() -> Available | PermissionRequired | Denied
                       | Restricted | HardwareUnavailable
  capture() -> Captured(assetRef) | Cancelled | PermissionDenied
              | Unavailable | Failed(errorCode)
  release() -> Completed

AssetRepository:
  persist(sourceRef, ownerScope) -> durableAssetId
  open(durableAssetId, ownerScope) -> readable stream
  delete(durableAssetId, ownerScope) -> result
```

`assetRef` và `durableAssetId` phải là opaque identifiers theo app contract. Không truyền arbitrary file path hoặc native object vào domain chung. Cần xác định ai sở hữu temporary file, khi nào copy vào app-private storage và khi nào được xóa.

### 9.3. Permission matrix

| Trạng thái | Android test | iOS test | Kỳ vọng product |
|---|---|---|---|
| Chưa hỏi | First request | Not determined | Chỉ hỏi khi user chọn feature |
| Granted | Capture success | Authorized capture | Tiếp tục flow |
| Denied | Request denied | Denied | Giải thích/fallback, không crash |
| Không hỏi lại/Settings | OS-specific state | Settings path | Không loop prompt |
| Restricted/limited | Capability-specific | Restricted/limited library | Tôn trọng giới hạn |
| Hardware unavailable | No camera | No camera | Cho phép ghi note không ảnh |
| User cancel | Picker/camera cancel | Picker/camera cancel | Không tạo attachment rỗng |

Không gom photo library permission và camera permission thành một boolean. Trên iOS, limited library selection có semantics riêng; trên Android, system photo picker có thể cho chọn media mà không cần quyền đọc toàn bộ thư viện.

### 9.4. Kiểm file thật và vòng đời

PoC nên kiểm:

- File được copy/retain theo đúng ownership trước khi picker temporary reference hết hạn.
- Image orientation đúng khi preview và upload.
- File lớn không block UI thread.
- Cancel/denied không để orphan file.
- App kill giữa file write và DB commit có recovery.
- DB row không trỏ tới file đã bị xóa.
- Logout/account switch không khiến file của A xuất hiện trong B.
- Backup/export/retention policy rõ.

### 9.5. Không dùng một ảnh mock để kết luận pipeline media

Ảnh asset trong bundle có thể test UI. Nhưng không test được camera permissions, picker, EXIF, URI security, large file, native resource lifecycle hoặc temporary file expiry. Gắn nhãn evidence rõ nếu dùng mock asset.

## 10. PoC background work và notifications

### 10.1. Phân biệt loại công việc

| Công việc | Đặc tính | Hướng kiểm |
|---|---|---|
| Deferred sync | Có thể chạy khi OS cho phép | Retry, constraints, process restart |
| User-initiated upload | User mong thấy tiến trình | Foreground/progress/cancel policy |
| Periodic maintenance | Không cần chính xác từng phút | Work scheduling constraints |
| Exact reminder | Người dùng yêu cầu thời điểm cụ thể | Exact alarm/calendar semantics, permission và delivery limits |
| Long-running transfer | Có thể kéo dài và bị ngắt | Resume, background transfer, server idempotency |

Không dùng cùng một abstraction “background task” cho tất cả use cases mà không thể hiện timing/reliability semantics.

### 10.2. Android PoC

Thử theo deployment target:

- WorkManager cho deferred work có thể bị trì hoãn theo constraints.
- AlarmManager/exact alarms chỉ khi yêu cầu thực sự cần và app đáp ứng chính sách/quyền của OS.
- Notification permission, channel và user settings.
- Process death, reboot, battery restrictions và app standby.
- Job retry/backoff và duplicate prevention.

Không giả WorkManager chạy đúng phút hoặc exact alarm luôn được phép. Ghi API level, permission state và OEM/device khi kết quả khác nhau.

### 10.3. iOS PoC

Thử:

- BGTaskScheduler scheduling/expiration behavior.
- Background URLSession cho transfer phù hợp.
- UserNotifications authorization và pending/delivered requests.
- App suspension/termination và callback restoration.
- Background task expiration/cancellation.
- OS quyết định thời điểm thực thi.

iOS không cho app tùy ý chạy code liên tục nền theo lịch do app tự đặt. Nếu nghiệp vụ cần thời gian delivery rất chính xác, cần xem xét server push/notification architecture và giới hạn thực tế.

### 10.4. Một experiment cho reminder

Giả thuyết: “Khi user cấp notification permission, app có thể đăng ký một reminder cho occurrence ID và không tạo duplicate sau app restart/reschedule.”

Acceptance:

- Pending request ID có tính ổn định.
- Sửa schedule hủy occurrence cũ theo policy.
- Reboot/resume không tạo duplicate.
- Denied permission được phản ánh đúng.
- DST gap/overlap policy có định nghĩa.
- OS delivery delay được ghi nhận, không đánh đồng với scheduler calculation.

PoC này chứng minh **registration/reconciliation behavior trong test environment**, không chứng minh mọi thiết bị sẽ deliver notification đúng từng giây.

## 11. PoC UI, navigation và accessibility

### 11.1. Chọn một flow có tương tác thực

Ví dụ form inspection:

- Text fields và keyboard.
- Validation và error summary.
- Camera button.
- Save offline indicator.
- Sync status.
- Conflict state.
- Navigation/back khi form dirty.

Một mock có thể kiểm màu và layout; PoC UI cần interaction, state changes, focus, accessibility tree và lifecycle.

### 11.2. Acceptance cho screen reader

- TalkBack/VoiceOver đọc label, role, value, hint và state đúng.
- Focus đi theo thứ tự logic.
- Validation error được announce và focus đến field cần sửa.
- Loading/syncing state được thông báo mà không lặp quá nhiều.
- Icon-only actions có accessible labels.
- Custom chart có text/table alternative.
- Modal/sheet mở/đóng trả focus hợp lý.
- User có thể hoàn thành luồng mà không phụ thuộc gesture-only action.

### 11.3. Dynamic Type và localization

Kiểm:

- Font scale/dynamic type lớn.
- Text expansion 30–50% trong locale giả định.
- RTL.
- Date/number/currency formatting theo locale.
- Keyboard/IME và autocorrect.
- Screen nhỏ và landscape.
- Tablet/foldable/window resizing.

Không dùng ảnh screenshot tiếng Anh để kết luận form tiếng Việt/RTL không bị overflow.

### 11.4. Navigation/lifecycle

PoC phải thử:

- Android system back khi dialog/keyboard/form dirty.
- iOS swipe-back khi form dirty.
- Deep link vào note khi chưa auth.
- App background rồi resume trong lúc submit.
- OS kill rồi restore safe navigation state.
- Modal dismissal khi network request còn pending.

Không persist secrets hoặc sensitive form content vào navigation restoration state ngoài policy.

### 11.5. Shared UI và native UI có tiêu chí khác nhau

Nếu so sánh shared UI với native UI, dùng cùng:

- User task và data fixture.
- Acceptance criteria.
- Device classes và accessibility settings.
- API/backend latency.
- Test scripts.

Nhưng expected visual output có thể khác theo platform conventions. Đánh giá task completion, error rate, time-on-task, focus/semantics và usability, không chỉ pixel similarity.

## 12. PoC performance và resource usage

### 12.1. Đo đúng workload

Chọn workload thực tế:

- Cold start và first usable frame.
- Scroll list dài.
- Render form và validation.
- Preview/capture image.
- Compress/upload media.
- Reconnect/retry sync.
- Background/resume.

Ghi device, OS, build mode, thermal state nếu đo performance nhạy, network profile, data size và repetitions.

### 12.2. Metrics cơ bản

| Metric | Định nghĩa cần thống nhất | Lưu ý |
|---|---|---|
| Cold startup | Launch đến first usable frame | Tách debug/release-like |
| Frame time | Thời gian xử lý frame/render | Phân tích jank percentile |
| Memory | Peak/steady-state footprint | Ghi công cụ và sampling |
| CPU | Workload CPU usage | Tách UI/background |
| Battery | Energy impact theo workload | PoC ngắn có giới hạn kết luận |
| Network | Bytes, retries, latency | Tách payload và protocol overhead |
| Save latency | User action đến durable local commit | Dùng monotonic clock |
| Sync completion | Enqueue đến persisted server receipt | Phân biệt server commit và local ACK |

### 12.3. Lặp lại và báo độ biến thiên

Không báo một lần chạy nhanh nhất. Với experiment nhỏ, ghi số lần chạy, median và percentile nếu sample đủ; nếu sample quá nhỏ, nêu rõ đó chỉ là quan sát. Giữ cùng device/build/network khi so hai phương án.

### 12.4. Đặt ngưỡng theo sản phẩm

Không dùng ngưỡng phổ quát giả định cho mọi app. Product/team cần thống nhất target, ví dụ:

```text
Illustrative acceptance only:
  offline save: durable before success feedback
  cold start: <= agreed target on target device class
  UI interaction: no visible blocking during media preparation
  memory: within product budget under representative workload
  accessibility: critical tasks completable with screen reader
  crash: no reproducible crash in in-scope scenarios
```

Không gắn số cụ thể khi chưa biết device class, app complexity và business target. Ghi actual observations thay vì sửa expected threshold sau khi test.

### 12.5. Phân biệt bottleneck framework và bottleneck code

Nếu UI lag:

1. Profile main/UI thread.
2. Xác định layout/rendering, bridge calls, image decode, database query hay network.
3. Dùng cùng fixture và device để so.
4. Thử native implementation cho đúng component nếu đó là boundary đang nghi ngờ.
5. Đo lại.

Không kết luận “framework chậm” từ một screen có synchronous database call hoặc image decode trên UI thread.

## 13. Ma trận thiết bị và môi trường PoC

### 13.1. Chọn target theo rủi ro

Không cần thử mọi model điện thoại. Cần chọn thiết bị đại diện cho:

- Minimum supported OS/API level.
- OS version phổ biến trong user base.
- Thiết bị cấu hình thấp nếu sản phẩm hỗ trợ.
- Màn hình nhỏ và lớn/tablet.
- Android OEM khác nhau khi background/battery behavior quan trọng.
- iOS device class phù hợp deployment target.
- Thiết bị có/không có camera hoặc capability phụ trợ nếu feature yêu cầu.

Ghi lý do chọn từng device. Một matrix nhỏ có chủ đích tốt hơn danh sách thiết bị dài nhưng không có coverage rationale.

### 13.2. Matrix mẫu

| Target | Vai trò | Luồng ưu tiên |
|---|---|---|
| Android minimum API emulator | Compatibility | Startup, navigation, permission, DB |
| Android low-memory physical device | Resource pressure | Camera, large image, process death |
| Android current OS physical device | Current behavior | Background, notifications, account switch |
| iOS minimum supported simulator/device | Compatibility | Auth redirect, storage, lifecycle |
| iOS current OS physical device | Current behavior | Camera, picker, BGTask/notifications |
| Tablet/foldable target nếu hỗ trợ | Adaptive UI | Form layout, navigation, multi-window |

Đây là template; điền OS/device thật theo support policy. Simulator có ích cho deterministic UI/unit flows nhưng không thay camera hardware, OEM restrictions hoặc background behavior trên thiết bị.

### 13.3. Ghi environment fingerprint

```text
RUN_ID: POC-01-RUN-003
APP: Android / iOS
APP_BUILD: exact build number + commit
FRAMEWORK: exact version
PLUGIN_SET: exact versions
OS_VERSION: exact version/API
DEVICE_CLASS: model/class
BUILD_MODE: debug/profile/release-like
BACKEND_ENV: isolated test environment
API_SCHEMA: exact contract version
NETWORK_PROFILE: online/offline/slow/interrupted
ACCOUNT_FIXTURE: synthetic owner ID
PERMISSION_STATE: initial state for each capability
LOCALE/DISPLAY: locale, timezone, font scale
SCREEN_READER: enabled/disabled and version
```

Nếu thiếu fingerprint, không thể biết một kết quả có tái lập được sau khi framework/plugin/OS nâng cấp hay không.

### 13.4. Network profiles

Tạo các profiles có thể lặp:

- Online stable.
- Offline before action.
- Disconnect during upload.
- High latency.
- Intermittent packet loss/connection reset.
- Reconnect after process restart.
- Server timeout after commit but before client receives response.

Ghi profile và công cụ điều khiển. Không suy network resilience từ việc tắt Wi-Fi một lần.

## 14. Thu thập evidence và telemetry cho PoC

### 14.1. Evidence phải trả lời câu hỏi

| Evidence | Trả lời được | Không tự chứng minh |
|---|---|---|
| Shared unit test report | Rule chạy đúng với test vectors | Native integration hoạt động |
| Android device run | Hành vi Android trên target đã thử | Mọi OEM/OS |
| iOS device run | Hành vi iOS trên target đã thử | Mọi iOS versions |
| Mock server trace | Client xử lý response giả định | Production backend contract |
| Test API receipt | Server test environment commit theo contract | Production load/reliability |
| Screen reader task recording | Flow được thực hiện trên cấu hình cụ thể | Accessibility toàn sản phẩm |
| Profiler trace | Resource usage trong workload | Tất cả user sessions |
| CI artifact | Build lặp lại trong pipeline | Store approval |

### 14.2. Event timeline cho offline note

```text
T0 user_tapped_save
T1 local_note_transaction_started
T2 local_note_and_outbox_committed
T3 UI_saved_locally
T4 upload_started
T5 server_received_operation
T6 server_committed_revision
T7 client_received_receipt
T8 local_receipt_transaction_committed
T9 UI_synced
```

Không gộp T5, T6 và T9 thành một event `sync_success`. Nếu ACK mất sau T6, server đã commit nhưng client chưa biết; retry/reconciliation phải trả receipt idempotent.

### 14.3. Dùng clock phù hợp

- Dùng monotonic clock để đo duration trong cùng process/session.
- Dùng server receipt/revision làm authority cho commit.
- Device wall clock có thể dùng làm provisional diagnostic field với confidence rõ.
- Không trừ wall-clock từ hai nguồn khác nhau để kết luận latency chính xác nếu chưa kiểm skew.
- Không đưa monotonic ticks lên server như UTC.

### 14.4. Privacy trong evidence

PoC nên dùng synthetic account/data. Nếu cần log:

- Không ghi access/refresh tokens, authorization codes hoặc secrets.
- Không ghi raw note body, ảnh hoặc GPS chính xác nếu không cần.
- Redact account/resource identifiers hoặc dùng test IDs.
- Không gửi screen recordings có dữ liệu cá nhân vào nơi không được phép.
- Đặt retention và access controls cho logs/artifacts.
- Xóa test account/media theo cleanup plan.

### 14.5. Evidence ledger

```text
EVIDENCE ID: E-014
HYPOTHESIS: H-02
TEST IDS: XPC-21, XPC-22, XPC-23
TARGETS: Android device A / iOS device B
BUILD IDS: [...]
OBSERVATION: [...]
MEASUREMENT: [...]
STATUS: PASS / FAIL / NOT_RUN / BLOCKED / N/A
LIMITATION: [...]
ARTIFACT LOCATION: approved project evidence path
REVIEWER: [...]
```

Evidence location phải theo workspace/project policy. Không ghi secrets vào ledger hoặc tự tạo đường dẫn giả.

## 15. Cấu trúc PoC và ranh giới với production

### 15.1. Cấu trúc gợi ý

```text
mobile-poc/
  brief/
    hypothesis.md
    acceptance-criteria.md
    decision-record.md
  shared/
    domain/
    use-cases/
    contracts/
  android/
    app-shell/
    adapters/
    device-tests/
  ios/
    app-shell/
    adapters/
    device-tests/
  fixtures/
    synthetic-notes/
    api-responses/
  evidence/
    run-metadata/
    measurements/
    test-results/
  scripts/
    reproducible-build-notes.md
```

Đây là ví dụ bố trí, không phải yêu cầu bắt buộc hoặc cấu trúc repo hiện tại. Đừng tạo folder/file production trong PoC nếu chưa có owner/approval.

### 15.2. Tách shared domain và platform adapters

Ví dụ:

```text
shared/domain:
  Note
  SubmitPolicy
  ConflictPolicy
  ValidationError

shared/use-cases:
  CreateNote
  SaveDraft
  SubmitNote
  ReconcileOutbox

shared/contracts:
  ApiRequest
  ApiReceipt
  ErrorMapping

android/adapters:
  RoomNoteRepository
  AndroidCameraGateway
  AndroidSecureStore
  AndroidBackgroundScheduler

ios/adapters:
  IOSNoteRepository
  IOSCameraGateway
  IOSSecureStore
  IOSBackgroundScheduler
```

Một PoC shared UI có thể có UI module chung bổ sung; không để adapter native nằm trong domain chỉ vì framework có thể import native class.

### 15.3. Throwaway code và reusable code

Đánh dấu:

- **Throwaway:** fake server, hardcoded test credentials, temporary UI, diagnostic hooks.
- **Candidate reusable:** domain models, pure validation, API contract tests nếu được review.
- **Must redesign:** error handling chưa đầy đủ, storage không transaction-safe, security shortcuts, hardcoded paths.

Đừng merge throwaway code chỉ vì nó “đang chạy”. Nếu tái sử dụng shared core, review naming, error semantics, concurrency, test coverage, public API, documentation và compatibility trước.

### 15.4. Không để PoC trở thành production bằng quán tính

Một PoC pass vẫn thiếu:

- Threat model và security review.
- Privacy/data retention.
- Production auth/authorization.
- Database migrations và backup/restore.
- Observability/on-call.
- Accessibility review đầy đủ.
- Localization QA.
- Load/reliability testing.
- Crash recovery và support playbooks.
- Store signing/release/rollback.

Đánh dấu rõ `NOT_FOR_PRODUCTION` trong artifacts/configuration khi phù hợp; không nhúng credentials test vào build release.

## 16. CI/CD, build reproducibility và signing

### 16.1. PoC phải build được lặp lại

Ghi chính xác:

- JDK/Gradle/Android Gradle Plugin/Android SDK versions nếu dùng Android.
- Xcode/Swift toolchain/iOS SDK versions nếu dùng iOS.
- Flutter/Dart, React Native/Node, KMP, .NET SDK versions tùy stack.
- Lockfiles/dependency versions.
- Native plugin versions và transitive dependencies.
- Build flags/flavors/environment variables.
- Required entitlements/permissions/config manifests.

Không dựa trên “máy của developer build được” nếu CI không tái lập được.

### 16.2. Signing trong PoC

- Dùng debug/test signing cho experiment.
- Không đưa production signing keys/certificates/profiles vào repository.
- Không chia sẻ secrets qua logs hoặc artifacts public.
- Ghi những entitlements/manifest permissions cần thiết.
- Nếu thử release-like build, dùng signing process được cấp quyền.
- Phân biệt installable test artifact và store-ready artifact.

### 16.3. Build matrix tối thiểu

| Job | Android | iOS |
|---|---|---|
| Shared module compile | Android target | iOS framework target |
| Native compile | Gradle toolchain | Xcode toolchain |
| Unit tests | Shared + Android | Shared + iOS |
| Adapter integration | Emulator/device | Simulator/device |
| UI/accessibility | Compose/Views framework tests + TalkBack | SwiftUI/UIKit tests + VoiceOver |
| Package | APK/AAB test artifact | IPA/archive test artifact |
| Metadata | Build ID, mapping/native symbols | Build ID, dSYM |

Một target compile pass không chứng minh app cài/chạy được. Một debug build pass không chứng minh release build/signing pass.

### 16.4. Dependency/plugin health

Ghi:

- Maintainer và ownership.
- Release cadence/compatibility.
- License/policy review theo dự án.
- Android/iOS support matrix.
- Open issues liên quan critical flow.
- Native source access/fork/patch strategy.
- Upgrade and rollback path.

Không chỉ nhìn số lượt tải hoặc demo sample để kết luận plugin an toàn cho sản phẩm.

## 17. Timebox, experiment sequencing và decision gates

### 17.1. Timebox theo câu hỏi

Ví dụ lịch **minh họa**, không phải cam kết:

| Chặng | Công việc | Exit evidence |
|---|---|---|
| 0. Brief | Hypothesis, scope, targets, owners | Acceptance được duyệt |
| 1. Spike | Kiểm API/plugin khó nhất | Feasibility + limitations |
| 2. Vertical slice | UI → adapter → local/API → receipt | End-to-end flow |
| 3. Failure paths | Kill/retry/permission/conflict | Recovery evidence |
| 4. UX/performance | Accessibility/device/resource checks | Measurements |
| 5. Review | Compare alternatives, TCO, risks | ADR/decision |

Đặt checkpoint giữa các chặng. Nếu spike chứng minh API không hỗ trợ target bắt buộc, dừng sớm hoặc đổi adapter; không tiếp tục xây UI để “cứu” giả thuyết.

### 17.2. Continue / pivot / stop

| Quyết định | Khi nào |
|---|---|
| **CONTINUE** | Hard gates pass, risks còn lại có owner/mitigation, economics hợp lý |
| **PIVOT** | Shared core khả thi nhưng shared UI/plugin boundary không phù hợp; đổi native/shared split |
| **EXTEND POC** | Evidence thiếu ở một câu hỏi quan trọng có thể kiểm trong timebox mới |
| **STOP** | Hard gate fail, target unsupported, risk không thể giảm hoặc TCO không chấp nhận |

Không gọi `EXTEND POC` chỉ vì nhóm không muốn chọn. Mỗi extension phải có câu hỏi mới, owner, timebox và exit criteria.

### 17.3. Quy tắc hard gate

Các điều kiện có thể là hard gate:

- Dữ liệu đã báo lưu không bị mất trong failure scenarios thuộc scope.
- Không cross-account leakage.
- Không bypass permission/auth.
- App chạy được trên target OS bắt buộc.
- Accessibility critical task đạt yêu cầu.
- Native plugin/SDK license/security review đạt policy.
- Build pipeline có thể tái lập và signing không lộ secrets.

Một điểm số cao về tốc độ UI không thể bù cho account isolation fail.

### 17.4. So sánh hai phương án công bằng

Nếu so native UI + shared logic với shared UI + shared logic:

- Dùng cùng user flow, fixtures và backend test environment.
- Dùng cùng target devices/OS.
- Dùng cùng acceptance criteria.
- Ghi kinh nghiệm người thực hiện và timebox.
- Tách initial build time khỏi debugging/test/maintenance time.
- Ghi native code/bridge/plugin customizations.
- Chạy lại tests khi dependency versions khác nhau.

Nếu chỉ một phương án có device integration, kết luận phải nói rõ evidence không cân xứng.

### 17.5. TCO và effort không chỉ là dòng code

Tính:

```text
POC comparison:
  initial implementation hours
  native adapter hours
  debugging/bridge hours
  unit + integration + device test hours
  CI/signing setup hours
  accessibility/localization effort
  plugin upgrade/maintenance risk
  expected platform-specific feature work
  incident diagnosis/ownership cost
```

Không extrapolate chính xác chi phí 3 năm từ một PoC vài ngày. Dùng kết quả để xác định cost drivers và uncertainty, rồi lập estimate có assumptions.

## 18. Bài thực hành tổng hợp: thiết kế PoC cho Nhật ký hiện trường

### 18.1. Quy ước chung

Bạn là technical lead đánh giá một kiến trúc mới cho Android/iOS. Product cần tạo note, camera, offline sync, enterprise login, notifications và accessibility. Các nhánh A–L dưới đây là **tình huống độc lập**; không cộng các số liệu hoặc giả định giữa các nhánh. Mọi IDs/dữ liệu là synthetic.

Mỗi nhánh yêu cầu:

1. Nêu unknown có thể làm đổi quyết định.
2. Viết hypothesis có thể bác bỏ.
3. Chọn vertical slice nhỏ nhất có thể chứng minh.
4. Chỉ rõ fake/mock nào được dùng và phần nào cần adapter/thiết bị thật.
5. Viết acceptance criteria/hard gates.
6. Nêu evidence và limitations.
7. Chọn CONTINUE, PIVOT, EXTEND POC hoặc STOP theo kết quả giả định.

### 18.2. Nhánh A — Offline draft và process death

**Đề:** User tạo `NOTE-204` offline, app báo đã lưu, sau đó OS kill app. Khi mở lại, note có thể biến mất do chỉ nằm trong memory. Thiết kế PoC nhỏ để chứng minh durable local save.

**Tự đối chiếu:** Dùng một note và một outbox row; ghi transaction boundary; kiểm local commit trước feedback; kill/reopen; xác minh note/outbox còn nguyên. Fake network được phép, nhưng persistence phải dùng adapter thật trên cả target platforms. Hard gate: không mất note sau khi UI báo local saved. Chưa chứng minh server sync hoặc migration nhiều version.

### 18.3. Nhánh B — Retry sau ACK lost

**Đề:** Backend test server đã commit operation `OP-204` nhưng response bị mất. App retry. Làm sao tránh duplicate?

**Tự đối chiếu:** Cùng operation ID/payload/revision phải được gửi lại; server contract cần idempotency receipt. Dùng test API hoặc server stub có behavior commit-then-drop-response. Verify một server record và một logical operation. Mock client không đủ chứng minh backend production deduplication.

### 18.4. Nhánh C — Camera permission trên hai OS

**Đề:** Shared UI có action capture nhưng Android/iOS có permission state và Settings behavior khác nhau. Prototype điều gì?

**Tự đối chiếu:** Capability contract typed result, native permission adapters và capture flow trên thiết bị thật. Test first request, deny, revoke/Settings return, cancel và no hardware. UI mock có thể thử copy/layout, nhưng không chứng minh OS prompt/lifecycle.

### 18.5. Nhánh D — File lifetime và attachment

**Đề:** Picker trả temporary reference, app lưu reference vào DB nhưng file biến mất sau khi process restart. Thiết kế experiment.

**Tự đối chiếu:** Persist/copy file vào app-managed storage theo ownership policy; commit metadata và outbox có recovery; restart và reopen file. Kiểm orphan file, DB dangling reference, account isolation và cleanup. Không dùng một bundled image làm bằng chứng file picker lifecycle.

### 18.6. Nhánh E — Auth redirect và deep link

**Đề:** Login browser redirect hoạt động trên iOS nhưng Android build flavor nhận sai callback scheme. Cần PoC nào?

**Tự đối chiếu:** Test app IDs/schemes per flavor, PKCE/state, cold/warm/background callback, cancel/expired token, account ownership. Dùng synthetic identity tenant. Redact callback codes/tokens. Build/install app thực; mock browser callback không đủ chứng minh OS registration.

### 18.7. Nhánh F — Background upload

**Đề:** Upload ảnh lớn phải tiếp tục khi app chuyển background và có thể bị OS dừng. Xác định khả năng thực tế.

**Tự đối chiếu:** Chọn API đúng platform và transfer type; test suspend/kill/reopen/network loss/resume; verify server idempotency/checksum và local state. Không yêu cầu Android/iOS chạy cùng thời điểm. Nếu OS constraints không đáp ứng product SLA, pivot sang user-initiated transfer hoặc server-side flow.

### 18.8. Nhánh G — Notification reminder

**Đề:** App cần nhắc lịch một lần, nhưng user từ chối notification permission. PoC có nên đánh dấu reminder delivered?

**Tự đối chiếu:** Không. Phân biệt reminder rule, schedule registration, authorization và OS delivery. Test denied/granted/reschedule/duplicate/reboot/DST policy. Ghi rõ PoC chỉ chứng minh registration/reconciliation trong target environment.

### 18.9. Nhánh H — Shared UI accessibility

**Đề:** Shared form hoạt động bằng touch nhưng TalkBack không đọc validation errors. Đề xuất PoC.

**Tự đối chiếu:** Prototype critical form task với TalkBack và VoiceOver, semantics, focus order, error announcement, keyboard và dynamic type. Hard gate nếu accessibility là acceptance requirement. Screenshot test không đủ. Native component hoặc accessibility bridge changes có thể là pivot.

### 18.10. Nhánh I — Native UI + shared domain so với shared UI

**Đề:** Team phân vân hai kiến trúc. Cách so sánh công bằng?

**Tự đối chiếu:** Dùng cùng flow, fixtures, devices, backend, acceptance, timebox và skill mix được ghi. Đo effort end-to-end, defect, accessibility, plugin cost, performance và CI. Không so một native feature hoàn chỉnh với một shared UI mock.

### 18.11. Nhánh J — Low-memory device

**Đề:** Camera preview và ảnh độ phân giải cao làm app bị kill trên thiết bị Android cấu hình thấp, trong khi simulator pass.

**Tự đối chiếu:** Profile trên physical target; kiểm image decode/compression, resource lifetime, peak memory và background/resume. So cùng workload; thử native media adapter nếu boundary đang nghi ngờ. Không kết luận toàn framework lỗi khi chưa loại trừ synchronous decode/leak.

### 18.12. Nhánh K — Build reproducibility

**Đề:** Developer build được shared app, CI không build được iOS do native plugin/toolchain mismatch.

**Tự đối chiếu:** Ghi exact Xcode/SDK/plugin/dependency versions, lockfiles và build settings; tạo CI job tái lập. Kiểm plugin support matrix/ownership/upgrade path. Nếu target bắt buộc không thể build, đây là hard gate fail cho cấu hình hiện tại.

### 18.13. Nhánh L — PoC pass nhưng có unknown còn lại

**Đề:** Offline save/retry và camera pass, nhưng notification exact timing chưa test trên OS targets. Có được kết luận kiến trúc sẵn sàng production?

**Tự đối chiếu:** Không. Kết luận chỉ cho các giả thuyết đã kiểm. Ghi notification là NOT_RUN/BLOCKED, đánh giá nó có phải hard gate không; nếu có, mở PoC tiếp với timebox/owner/criteria. Nếu không, quyết định có thể tiếp tục với risk/mitigation rõ và production gate sau.

### 18.14. Phiếu kết quả

```text
STUDY: CROSS-PLATFORM-010
SCENARIO: [A-L]
DATA: SYNTHETIC

UNKNOWN:
  [...]
HYPOTHESIS:
  [...]
SCOPE / EXCLUSIONS:
  [...]
TARGETS:
  [...]
MOCKED PARTS:
  [...]
REAL ADAPTERS / DEVICES:
  [...]
ACCEPTANCE / HARD GATES:
  [...]
EVIDENCE:
  [...]
LIMITATIONS:
  [...]
DECISION:
  CONTINUE / PIVOT / EXTEND POC / STOP
OWNER / REVIEW DATE:
  [...]
```

Không chấm điểm theo framework nào được chọn. Chấm cách nhóm biến unknown thành experiment có thể lặp lại và decision dựa trên evidence.

## 19. Ma trận 80 ca kiểm thử PoC đa nền tảng

Các mã **`XPC-01…XPC-80`** là test designs, **chưa được thực thi**. Trạng thái mặc định là `NOT_RUN`. Mỗi lần chạy phải ghi build, OS/device, framework/plugin, backend fixture, expected/observed, evidence và owner. `PASS` chỉ dùng khi có execution thực và bằng chứng; `BLOCKED` khi thiếu target/permission/environment; `N/A` cần lý do.

### 19.1. Brief, build và shared domain (XPC-01…XPC-16)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPC-01** | PoC brief thiếu hypothesis | Review gate chặn bắt đầu experiment | Planning |
| **XPC-02** | Hypothesis không có acceptance threshold | Không thể kết luận pass/fail | Planning |
| **XPC-03** | Scope không ghi exclusions | Bổ sung trước khi so sánh phương án | Planning |
| **XPC-04** | Android target build sạch | Artifact build được, metadata ghi đủ | Build |
| **XPC-05** | iOS target build sạch | Framework/app build được, metadata ghi đủ | Build |
| **XPC-06** | Shared domain compile Android/iOS | Cùng API/domain contract trên targets | Shared core |
| **XPC-07** | Shared module import Android UI API | Architecture test phát hiện dependency sai | Boundary |
| **XPC-08** | Shared module import iOS UI API | Architecture test phát hiện dependency sai | Boundary |
| **XPC-09** | Valid note fixture | Cùng validation outcome | Domain |
| **XPC-10** | Missing equipment | Cùng domain error code | Validation |
| **XPC-11** | Missing inspection date | Cùng domain error code | Validation |
| **XPC-12** | Empty result list | Submit bị reject trên hai clients | Validation |
| **XPC-13** | Already submitted note | Duplicate submit bị chặn/idempotent handling | State |
| **XPC-14** | Unknown enum/API value | Version policy xử lý rõ, không crash | Contract |
| **XPC-15** | Decimal/quantity boundary | Precision/rounding semantics giống nhau | Domain |
| **XPC-16** | Shared error mapping | Native UI không làm mất error meaning | Error |

### 19.2. Offline, persistence và sync (XPC-17…XPC-32)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPC-17** | Save note khi offline | Local commit trước success feedback | Offline |
| **XPC-18** | Local DB write fail | Không báo saved; error recoverable | Persistence |
| **XPC-19** | Crash trước local transaction commit | Không tạo trạng thái nửa chừng giả | Recovery |
| **XPC-20** | Crash sau note/outbox commit | Cả hai cùng tồn tại sau reopen | Recovery |
| **XPC-21** | Note và outbox atomic transaction | Không orphan operation trong supported store | Persistence |
| **XPC-22** | Note/outbox store không atomic | Recovery/journal strategy hoạt động | Persistence |
| **XPC-23** | Process kill sau save | Note/outbox vẫn tồn tại | Lifecycle |
| **XPC-24** | Reopen offline | UI render local note chính xác | Offline |
| **XPC-25** | Retry cùng operation ID | Không tạo duplicate operation | Idempotency |
| **XPC-26** | Server commit rồi drop ACK | Retry nhận cùng logical receipt | Idempotency |
| **XPC-27** | Revision mismatch | Conflict state giữ local/server copies | Conflict |
| **XPC-28** | Account A logout khi request in-flight | Callback bị cancel/fence | Security |
| **XPC-29** | Account B login sau A | Không lộ note/outbox A | Isolation |
| **XPC-30** | Auth expired khi sync | Outbox giữ nguyên, yêu cầu session recovery | Auth |
| **XPC-31** | Network reconnect nhiều lần | Không tạo retry storm/duplicate | Reliability |
| **XPC-32** | Local receipt write fail sau server commit | Reconciliation phục hồi ACK | Recovery |

### 19.3. Auth, camera, media và permissions (XPC-33…XPC-48)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPC-33** | Android auth redirect cold start | Callback route/PKCE state được xác minh | Auth |
| **XPC-34** | iOS auth redirect cold start | Callback route/PKCE state được xác minh | Auth |
| **XPC-35** | Auth redirect khi app background | Session không mất/callback không lặp | Lifecycle |
| **XPC-36** | Expired/revoked token | Refresh/reauth policy đúng | Auth |
| **XPC-37** | Deep link malformed | Reject an toàn | Navigation |
| **XPC-38** | Deep link tới note account khác | Backend authorization deny | Security |
| **XPC-39** | Android camera first request | OS permission flow đúng | Permission |
| **XPC-40** | iOS camera first request | Authorization flow đúng | Permission |
| **XPC-41** | Permission denied Android | Fallback/Settings path không loop | Permission |
| **XPC-42** | Permission denied iOS | Fallback/Settings path không loop | Permission |
| **XPC-43** | Permission revoke khi app background | Resume re-check state | Lifecycle |
| **XPC-44** | Camera hardware unavailable | Capability unavailable, không crash | Device |
| **XPC-45** | User cancel picker | Không tạo attachment rỗng | Media |
| **XPC-46** | Temporary media reference expires | Durable asset copy/ownership được xác minh | Storage |
| **XPC-47** | Large image orientation/compression | Preview/upload orientation và file integrity đúng | Media |
| **XPC-48** | Account switch trong camera callback | Không gắn asset sang account khác | Security |

### 19.4. Background, UI, accessibility và performance (XPC-49…XPC-64)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPC-49** | Android deferred sync | Constraints/retry/restart behavior được ghi | Background |
| **XPC-50** | iOS background task | Expiration/resume behavior được ghi | Background |
| **XPC-51** | Android notification permission denied | Không báo schedule/delivery thành công giả | Notification |
| **XPC-52** | iOS notification authorization denied | State/fallback chính xác | Notification |
| **XPC-53** | Reminder reschedule/reboot | Không tạo duplicate occurrence | Notification |
| **XPC-54** | DST gap/overlap reminder fixture | Policy rõ, không giả exact delivery | Time |
| **XPC-55** | Android system back khi form dirty | Confirm/discard behavior đúng | Navigation |
| **XPC-56** | iOS swipe-back khi form dirty | State không mất ngoài policy | Navigation |
| **XPC-57** | Android TalkBack critical form | Task hoàn thành được, semantics đúng | Accessibility |
| **XPC-58** | iOS VoiceOver critical form | Task hoàn thành được, semantics đúng | Accessibility |
| **XPC-59** | Large font/dynamic type | Không mất field/action | Accessibility |
| **XPC-60** | RTL/text expansion | Layout và focus vẫn usable | Localization |
| **XPC-61** | Cold start physical device | Đo first usable frame theo target | Performance |
| **XPC-62** | Low-memory camera workload | Không có reproducible OOM/resource leak | Performance |
| **XPC-63** | Long list/scroll | Frame pacing đạt product baseline | Performance |
| **XPC-64** | Background/resume trong upload | State/progress/recovery chính xác | Lifecycle |

### 19.5. CI, evidence, security và decision (XPC-65…XPC-80)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **XPC-65** | CI build Android clean checkout | Build tái lập, artifact metadata đầy đủ | CI |
| **XPC-66** | CI build iOS clean checkout | Build tái lập, toolchain ghi rõ | CI |
| **XPC-67** | Plugin version thay đổi | Compatibility tests phát hiện regression | Dependency |
| **XPC-68** | Native dependency license/security review | Review status rõ trước quyết định | Governance |
| **XPC-69** | Debug/test signing | Không chứa production secrets | Security |
| **XPC-70** | Release-like artifact | Signing/configuration đúng target test | Release |
| **XPC-71** | Synthetic fixture cleanup | Test accounts/files được dọn theo policy | Privacy |
| **XPC-72** | Logs có token/code | Privacy/security gate fail, redact | Security |
| **XPC-73** | Evidence thiếu OS/build version | Ledger bị đánh dấu incomplete | Evidence |
| **XPC-74** | Mock server result | Gắn nhãn SIMULATED, không coi production proof | Evidence |
| **XPC-75** | Device integration run | Gắn target device/build/observed result | Evidence |
| **XPC-76** | Acceptance hard gate fail | Không được CONTINUE theo score trung bình | Decision |
| **XPC-77** | Shared UI fail nhưng domain pass | Đánh giá PIVOT sang native UI/adapter | Decision |
| **XPC-78** | Critical target OS unsupported | STOP hoặc đổi target/architecture có phê duyệt | Decision |
| **XPC-79** | PoC pass nhưng một critical flow NOT_RUN | Ghi unknown, mở PoC riêng nếu hard gate | Decision |
| **XPC-80** | Kết thúc PoC | ADR có evidence, owner, risks và review trigger | Governance |

### 19.6. Mẫu báo cáo từng test

```text
TEST ID: XPC-xx
HYPOTHESIS: H-xx
PLATFORM: Android / iOS / both
DEVICE + OS: exact target
APP BUILD / COMMIT: [...]
FRAMEWORK / PLUGINS: exact versions
BACKEND / FIXTURE: synthetic environment
EXPECTED: [...]
OBSERVED: [...]
STATUS: PASS / FAIL / NOT_RUN / BLOCKED / N/A
EVIDENCE: run ID, logs, profiler, accessibility result
LIMITATION: [...]
OWNER / FOLLOW-UP: [...]
```

Một test design chưa chạy là `NOT_RUN`. Nếu test bị chặn do chưa có physical device, ghi `BLOCKED` và target cần bổ sung; không suy từ simulator.

## 20. Checklist trước, trong và sau PoC

### 20.1. Trước khi bắt đầu

- [ ] Có một câu hỏi kỹ thuật cụ thể có thể làm đổi quyết định kiến trúc.
- [ ] Hypothesis có thể bác bỏ và gắn với user/business value.
- [ ] Scope/exclusions rõ, chọn một vertical slice.
- [ ] Đã xác định hard gates và soft goals.
- [ ] Đã chọn Android/iOS target OS/device class.
- [ ] Đã khóa framework/plugin/toolchain versions cho experiment.
- [ ] Có backend/test environment và synthetic accounts.
- [ ] Có fixtures/API schema và network profiles.
- [ ] Có owner cho native adapters, shared core và evidence.
- [ ] Có timebox, checkpoints và stop conditions.
- [ ] Security/privacy review cho dữ liệu/credentials test đã rõ.
- [ ] Đã xác định phần nào mock, phần nào phải chạy thật.

### 20.2. Khi đang thực hiện

- [ ] Build được trên đúng targets.
- [ ] Mỗi thay đổi có build/commit/run ID.
- [ ] Shared logic và platform adapters có dependency direction rõ.
- [ ] Test failure paths, process death và permission denial.
- [ ] Test account switch trong lúc request/callback in-flight.
- [ ] Kiểm local transaction, outbox và attachment lifecycle.
- [ ] Kiểm background constraints riêng Android/iOS.
- [ ] Kiểm TalkBack/VoiceOver trên flow quan trọng.
- [ ] Đo startup, memory, frame time và media workload.
- [ ] Gắn nhãn SIMULATED/INTEGRATION/DEVICE cho evidence.
- [ ] Không log tokens, note bodies, ảnh hoặc location không cần.
- [ ] Ghi ngay limitations/unknowns khi phát hiện.

### 20.3. Trước khi kết luận

- [ ] Đã chạy đủ tests cho scope và ghi trạng thái từng test.
- [ ] Có cả kết quả Android và iOS.
- [ ] Không dùng mock để khẳng định native capability đã pass.
- [ ] Hard gates pass hoặc có quyết định stop/pivot rõ.
- [ ] Performance measurements có device/build/workload context.
- [ ] Accessibility critical tasks có evidence.
- [ ] Plugin/framework/build compatibility có owner.
- [ ] Known limitations và unsupported targets được ghi.
- [ ] So sánh phương án dùng cùng fixtures/acceptance/timebox.
- [ ] TCO/maintenance risks được ước lượng với assumptions.
- [ ] ADR có decision, alternatives, evidence, owners và review trigger.
- [ ] PoC code được phân loại throwaway/reusable/needs redesign.
- [ ] Production hardening được giao thành công việc riêng.

## 21. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Prototype chỉ có màn hình đẹp | Không kiểm boundary kỹ thuật | Chọn vertical slice có persistence/API/native service |
| Gọi mọi demo là PoC | Kết luận vượt quá evidence | Phân biệt spike/prototype/PoC/MVP |
| Hypothesis kiểu “framework phù hợp” | Không thể bác bỏ hoặc đo | Viết outcome, target và threshold |
| Chỉ test happy path | Không phát hiện lifecycle/retry/permission failures | Test failure paths có kiểm soát |
| Chỉ dùng simulator | Bỏ qua camera, OEM, background và memory thật | Chọn physical devices theo risk |
| Mock camera rồi kết luận plugin pass | Chưa test OS permission/file lifecycle | Chạy adapter/device integration |
| Mock backend rồi kết luận API production ổn | Không chứng minh server auth/idempotency | Test contract/test environment |
| Không test process death | Draft/outbox có thể mất | Kill/reopen sau local commit |
| Dùng operation ID mới mỗi retry | Duplicate server operations | Idempotency key ổn định |
| Gộp HTTP 202 với ACK cuối | Báo synced trước khi commit/receipt | State machine rõ |
| Không fence account callbacks | Dữ liệu A rò sang B | Session generation/owner scope |
| Lưu native URI tạm vào domain | File mất sau lifecycle change | Durable asset abstraction |
| Dùng boolean permission | Mất denied/restricted/limited states | Typed capability state |
| Chỉ xin quyền ở startup | UX tệ, permission denial không có ngữ cảnh | Request just-in-time |
| Giả background chạy đúng giờ | Hứa SLA OS không đảm bảo | Đo constraints/uncertainty riêng |
| Chỉ test một OS | Khác biệt adapter/build không lộ | Android+iOS matrix |
| Chỉ test shared unit | Native adapters có thể fail | Integration/device tests |
| Screenshot pass = accessibility pass | Focus/semantics có thể sai | TalkBack/VoiceOver task tests |
| So hai phương án bằng timebox khác nhau | Kết quả thiên lệch | Scope/targets/acceptance tương đương |
| So native polished với shared mock | Không công bằng | Vertical slice tương đương |
| Đo một lần nhanh nhất | Kết quả không ổn định | Repetitions/median/variance |
| Đổi threshold sau khi thấy kết quả | Biến fail thành pass giả | Freeze criteria trước test |
| Chỉ tối ưu % shared code | Bỏ qua plugin/critical-path risk | Đo TCO và defect divergence |
| Bê nguyên PoC vào production | Shortcut/security debt đi theo | Re-review/redesign/hardening |
| Dùng production token/test data | Rủi ro privacy/security | Synthetic identity/secret management |
| Ghi token vào debug logs | Credential leakage | Redaction và log review |
| Không ghi OS/plugin version | Không tái lập được | Environment fingerprint |
| Không có CI clean build | “Máy tôi chạy” nhưng release fail | Reproducible pipeline |
| Chỉ build debug | Release/signing có thể lỗi | Release-like build test |
| Không có owner plugin | Lỗi native không ai xử lý | Ownership/support strategy |
| Mở PoC vô hạn | Tránh quyết định, tăng sunk cost | Timebox và exit criteria |
| Dùng scorecard bù hard gate fail | Rủi ro nghiêm trọng bị che | Hard gates tách soft scores |
| Kết luận từ một target device | Không đại diện target matrix | Device rationale/coverage |
| Bỏ qua old client/backend compatibility | Release train lệch gây lỗi | Version skew tests |
| Không test migration | User cũ mất data sau upgrade | Upgrade from old fixtures |
| Không ghi NOT_RUN | Người đọc tưởng đã test | Status/evidence ledger |
| Không ghi limitations | Stakeholders over-trust PoC | Explicit limitations |
| Không cleanup test accounts/files | Data tồn tại ngoài scope | Cleanup owner/retention |
| Không có decision record | Team quên lý do chọn kiến trúc | ADR và review trigger |

### 21.1. Mẫu kết luận đúng mức

Không nên viết:

> “PoC thành công, framework X phù hợp và có thể dùng cho production.”

Nên viết:

> “PoC đã chứng minh vertical slice lưu note offline, phục hồi sau process death và retry operation idempotently trên các Android/iOS targets được ghi trong evidence. Camera permission/capture đã chạy trên một thiết bị mỗi nền tảng; notification delivery và migration từ phiên bản cũ chưa được kiểm tra. Shared domain phù hợp với các invariant đã thử; shared UI vẫn cần accessibility/performance review cho form phức tạp. Đề xuất tiếp tục với production design sau khi đóng các hard gates còn lại; không coi PoC artifact là production-ready.”

Kết luận phải nói rõ **đã chứng minh gì, chưa chứng minh gì, trên target nào và quyết định tiếp theo là gì**.

## 22. Câu hỏi tự kiểm tra

1. Spike, prototype, PoC và MVP khác nhau ở mục tiêu/đầu ra nào?
2. Vì sao demo màn hình đẹp không đủ để quyết định cross-platform architecture?
3. Một hypothesis PoC tốt cần có những thành phần nào?
4. Thế nào là một giả thuyết có thể bác bỏ?
5. Vì sao cần ghi exclusions và assumptions?
6. Vertical slice khác demo ngang ở điểm nào?
7. Khi nào mock/fake là hợp lý và khi nào làm kết luận mất giá trị?
8. Vì sao camera permission phải được test trên adapter/thiết bị thật?
9. Process death khác background/suspended như thế nào?
10. Vì sao local save feedback chỉ được đưa ra sau durable commit?
11. Transactional outbox giải quyết rủi ro nào?
12. Vì sao retry phải giữ operation ID?
13. HTTP 202 có thể khác final server receipt thế nào?
14. Account switch cần fence callback và cache ra sao?
15. Tại sao server revision đáng tin hơn client wall-clock trong conflict?
16. Asset reference tạm thời có thể gây lỗi gì sau app restart?
17. Vì sao camera permission và photo library access không nên gộp thành một boolean?
18. Shared UI framework có thể giải quyết những gì và vẫn cần native adapters nào?
19. Vì sao Android WorkManager và iOS BGTaskScheduler không được giả định chạy cùng thời điểm?
20. Khi nào background URLSession hoặc long-running upload cần được thử?
21. Vì sao notification registration không chứng minh delivery chính xác?
22. PoC auth redirect cần kiểm PKCE/state/deep link/lifecycle nào?
23. Vì sao token/authorization code không được ghi vào evidence logs?
24. Deep link mở được app có đồng nghĩa user được quyền đọc resource không?
25. TalkBack/VoiceOver test phải kiểm gì ngoài label?
26. Vì sao screenshot tests không đủ cho accessibility?
27. Dynamic Type, RTL và text expansion có thể làm lộ lỗi nào?
28. Vì sao cần ghi device/OS/framework/plugin versions?
29. Simulator có thể chứng minh điều gì và không chứng minh điều gì?
30. Network profiles nào cần cho offline/retry PoC?
31. Save latency và sync completion nên đo từ mốc nào?
32. Vì sao monotonic clock phù hợp đo duration trong process?
33. Tại sao không trừ client/server wall clocks để suy chính xác offline elapsed?
34. Cold start cần định nghĩa mốc “first usable frame” thế nào?
35. Vì sao một lần chạy nhanh nhất không phải performance evidence tốt?
36. Cần phân biệt debug/profile/release-like build ra sao?
37. Vì sao CI clean build quan trọng với native plugin/framework?
38. PoC signing nên xử lý secrets thế nào?
39. Khi nào plugin support matrix là hard gate?
40. Shared unit tests khác device integration tests ở evidence nào?
41. Vì sao cần test DB migration và old outbox fixtures?
42. Khi nào nên dừng PoC sớm sau spike?
43. CONTINUE, PIVOT, EXTEND POC và STOP khác nhau thế nào?
44. Vì sao hard gates không được bù bằng weighted score?
45. So sánh hai kiến trúc PoC cần giữ điều kiện nào tương đương?
46. TCO của cross-platform PoC gồm những khoản nào ngoài code?
47. Vì sao code thử nghiệm không tự động trở thành production code?
48. Một ADR tốt cần ghi evidence, risks và review triggers nào?
49. Nếu PoC pass một luồng nhưng notification chưa test, kết luận nên giới hạn ra sao?
50. Evidence nào đủ để quyết định tiếp tục xây dựng, đổi boundary hoặc dừng một phương án?

## 23. Kết luận: PoC phải làm giảm đúng uncertainty

Proof of concept có giá trị không phải vì có nhiều màn hình hoặc nhiều dòng code, mà vì nó trả lời được một câu hỏi kỹ thuật quan trọng bằng evidence có thể lặp lại. Với mobile Android/iOS, các luồng khó thường nằm ở nơi shared code gặp native SDK, OS lifecycle, permissions, local persistence, background execution, network retries, authentication, accessibility và build/release pipelines.

Đối với **Nhật ký hiện trường**, một PoC hữu ích có thể chọn vertical slice tạo note offline, chụp một ảnh, lưu file bền vững, đóng/mở lại app, đồng bộ cùng operation ID và nhận server receipt. Slice này cần thử trên Android và iOS targets đã khai báo, kiểm account switch và permission failure, đo save/sync/resource behavior, đồng thời ghi rõ những phần chưa kiểm tra như notification delivery, multi-attachment, migration hoặc load scale. Một prototype UI mock không thay thế được những kiểm tra đó.

Hãy bắt đầu bằng brief có hypothesis falsifiable, hard gates, exclusions, device matrix, timebox và owner. Cố định fixtures/toolchain, phân biệt simulated với device evidence, thu thập logs đã scrub và dùng clock phù hợp. Khi kết thúc, chọn **CONTINUE**, **PIVOT**, **EXTEND POC** hoặc **STOP** theo kết quả và giới hạn. Nếu tiếp tục, chuyển các kết quả đã chứng minh thành design/production tasks, review security, migrations, accessibility, observability, CI và release; không đưa shortcuts thử nghiệm vào production theo quán tính.

Ma trận **80 ca XPC-01…XPC-80**, **12 nhánh thực hành A–L** và **50 câu hỏi tự kiểm tra** trong bài là kế hoạch/học liệu tổng hợp, không phải test report. Các snippets chưa được compile, build trên SDK, chạy trên thiết bị, kết nối production API hay phát hành store. Content QA/refactor chuyên môn thuộc các bước tiếp theo của quy trình.

**Nguyên tắc cuối:** thử trước phần có khả năng làm thay đổi quyết định; dựng lát cắt đủ thật để kiểm boundary; đo trên đúng target; ghi cả điều đã biết và điều chưa biết. Một PoC tốt giúp nhóm cam kết có căn cứ, thay đổi kiến trúc sớm hoặc dừng một hướng trước khi chi phí rewrite trở nên lớn.
