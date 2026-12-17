# Tạo kịch bản tái hiện tối thiểu và ghi bằng chứng

“Ứng dụng đôi khi mất ghi chú sau khi đổi tài khoản” là một báo lỗi nghiêm trọng nhưng chưa đủ để sửa. Đội Android có thể không tái hiện được, đội iOS cho rằng do mạng, còn backend chỉ thấy request HTTP 200. Nếu mỗi người thử một tập dữ liệu, phiên bản ứng dụng và thứ tự thao tác khác nhau, kết quả “máy tôi vẫn chạy bình thường” không phủ định lỗi của người dùng. Cần một **kịch bản tái hiện tối thiểu (minimal reproducible scenario)** có trạng thái bắt đầu, chuỗi bước, điều kiện kích hoạt, kết quả mong đợi, kết quả thực tế và bằng chứng có thể đối chiếu.

Bài **Tạo kịch bản tái hiện tối thiểu và ghi bằng chứng** thuộc chương **Gỡ lỗi và chẩn đoán** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Phạm vi là **phương pháp điều tra từ báo lỗi mơ hồ thành ca test có thể thực thi**; không có ràng buộc bổ sung từ `SPECIAL_NOTE`.

Bài dùng ứng dụng giả định **FieldNotes**: một người khảo sát viết ghi chú ngoại tuyến, có thể đính ảnh, lấy vị trí theo lựa chọn và đồng bộ khi mạng trở lại. Các mã `test-A`, `test-B`, `F-204`, `NOTE-204`, `OP-204`, số lần thử và ngày giờ là **fixtures minh họa do bài học tự đặt**, không phải sự kiện đã quan sát trong sản phẩm, API production hay dữ liệu thực hành do Prime cấp. Mỗi nhánh bài tập độc lập trừ khi được ghi rõ.

> **Nguyên tắc trung tâm:** Một MRE không phải “xóa nhiều mã nhất” mà là **bỏ mọi yếu tố không cần thiết nhưng vẫn giữ nguyên lỗi và cơ chế gây lỗi**. Một bằng chứng không phải “screenshot lỗi” mà là tập quan sát **đủ liên kết với đúng build, thiết bị, trạng thái và các bước tái hiện** để người khác có thể kiểm chứng — đồng thời không làm lộ dữ liệu người dùng.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Chuyển báo lỗi mơ hồ thành phát biểu **expected vs actual**, phạm vi và tác động có thể kiểm.
2. Phân biệt **tái hiện lỗi (reproduction)**, **cô lập nguyên nhân (isolation)**, **chẩn đoán (diagnosis)**, **bản sửa (fix)** và **kiểm chứng hồi quy (regression verification)**.
3. Thiết kế MRE có preconditions, setup, dữ liệu tổng hợp, từng bước, trigger, oracle, cleanup và giới hạn.
4. Xác định yếu tố nào **bắt buộc giữ lại**: OS version/target SDK, network ordering, permission, account, DB schema, build variant, lifecycle, server response và thời điểm.
5. Thực hiện **giảm dần có kiểm soát (delta debugging)** mà không xóa yếu tố tạo ra lỗi.
6. Tạo test deterministic cho race giữa hai response/request bằng Kotlin coroutines và Swift concurrency.
7. Thu thập Android Logcat, stacktrace, tombstone/bug report, ANR diagnostics, Perfetto trace, Network Inspector theo loại lỗi.
8. Thu thập iOS Xcode/Device Hub device console, crash `.ips`/`.crash`, symbolication `dSYM`, Jetsam report, Hangs/Instruments và OSLog an toàn.
9. Phân biệt crash, ANR, hang, OS process death, user force-stop/force-quit, watchdog và jetsam; không suy một hiện tượng từ một log khác.
10. Liên kết log app ↔ request HTTP ↔ backend bằng correlation ID **không phải token/PII**; biết giới hạn của timestamp và đồng hồ.
11. Chọn đúng loại chứng cứ: clip thao tác, log đoạn ngắn, request/response đã làm sạch, snapshot local DB synthetic, trace CPU/memory, crash symbolicated và test output.
12. Viết báo cáo lỗi một trang đủ để một kỹ sư **không có máy của người báo lỗi** thử lại.
13. Đo tần suất lỗi và độ tin cậy: `8/20` là dữ liệu thực nghiệm trong 20 lượt, **không** có nghĩa mọi người gặp lỗi 40%.
14. Biết cách báo `REPRODUCED`, `NOT_REPRODUCED`, `INCONCLUSIVE`, `INFRA_FAILURE` và `FIX_VERIFIED` mà không khẳng định quá mức.
15. Bảo vệ bí mật, quyền riêng tư và tính toàn vẹn bằng chứng: redaction, kiểm trước khi export, ACL, retention và consent.
16. Thiết kế test matrix, quy trình triage, trách nhiệm bàn giao và bài tập tự đối chiếu.

## 2. Định nghĩa: triệu chứng, MRE, chứng cứ và giả thuyết

| Khái niệm | Câu hỏi cần trả lời | Ví dụ FieldNotes |
| --- | --- | --- |
| **Symptom** | Người dùng nhìn thấy gì bất thường? | Note A xuất hiện trong danh sách B |
| **Expected behavior** | Hợp đồng nào bị vi phạm? | Sau login B, chỉ note thuộc B được hiển thị |
| **Actual behavior** | Có thể quan sát và ghi nhận gì? | `NOTE-204` xuất hiện 1 lần trong UI B |
| **Reproduction** | Với setup/steps nào hiện tượng lặp lại? | Giữ response A, logout, login B, release A |
| **MRE** | Yếu tố nhỏ nhất còn tạo được hiện tượng? | Hai account, một note, một GET pending |
| **Evidence** | Quan sát nào giúp người khác kiểm chứng? | Video synthetic + trace request/generation + DB assertion |
| **Hypothesis** | Cơ chế nào có thể gây lỗi? | Callback dùng currentAccount thay requestOwner |
| **Root cause** | Cơ chế đã được xác nhận bằng phép thử nào? | Code commit vào B khi A response về trễ |
| **Regression test** | Sửa xong lỗi cũ có quay lại không? | Test buộc A response late, assert B cache sạch |

**Triệu chứng không phải root cause.** Nếu thấy hai note bị trùng, không được kết luận ngay “server tạo duplicate” khi chưa loại trừ UI key, pagination append và DB merge. Nếu một crash biến mất khi bật debugger, không có nghĩa bug không còn.

### 2.1. MRE khác demo thông thường

Một demo thường minh họa đường đi lý tưởng. MRE phải cố tình giữ **điều kiện bất thường quan trọng** và có assertion khiến lỗi hiện ra rõ ràng. Trong race condition, loại bỏ concurrency để “giảm code” có thể làm lỗi biến mất — đó là **MRE thất bại**, dù đoạn mã ngắn hơn.

### 2.2. MRE và regression test có vai trò khác nhau

MRE ban đầu có thể là từng bước manual trên máy thật. Khi tìm ra trigger, chuyển thành deterministic unit/integration test bằng fake clock/network/gates; giữ thêm physical E2E nếu lỗi phụ thuộc OEM/GPS/thermal/background. Regression test thường chạy trên mô hình gọn hơn MRE thực địa, nhưng **phải giữ được bất biến bị vi phạm**.

## 3. Điều kiện “tối thiểu” có năm chiều

Không chỉ rút số dòng code; phải giảm:

1. **Dữ liệu:** từ 5.000 ghi chú thật xuống 1–2 ghi chú synthetic đủ gây lỗi.
2. **Thao tác:** từ 30 bước user journey xuống các bước thực sự cần.
3. **Thành phần:** từ app đầy đủ xuống presenter/repository/HTTP adapter có cùng hành vi.
4. **Môi trường:** loại bớt devices/OS versions *sau khi* xác định điều nào ảnh hưởng.
5. **Biến động:** thay mạng thực ngẫu nhiên bằng fake response gate, seed RNG và clock có kiểm soát.

Một MRE tốt **không thay đổi oracle**. Nếu lỗi gốc là “ghi chú A được ghi vào DB namespace B” nhưng phiên bản tối giản chỉ chứng minh spinner còn hiện 2 giây, MRE đã bị thu nhỏ sai đối tượng.

### 3.1. Ba mức tái hiện nên giữ song song khi cần

| Mức | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Full-field repro** | Xác nhận lỗi như người dùng gặp | iPhone vật lý, đổi Wi-Fi/4G, account A/B |
| **Controlled integration repro** | Giữ OS/DB/network thật nhưng điều khiển response | Android Emulator + Room + MockWebServer |
| **Pure deterministic repro** | Tách race/logic thành một invariant | `CompletableDeferred` + sessionGeneration guard |

Lỗi camera quang học không thể rút thành pure unit test rồi tuyên bố đã tái hiện đúng chất lượng sensor; một network race lại rất đáng rút về deterministic state machine. **Độ tối thiểu là tương đối với nguyên nhân đang cần chứng minh.**

## 4. Vòng lặp điều tra từ báo lỗi đến xác nhận bản sửa

~~~mermaid
flowchart TD
    A["Report symptom"] --> B["Confirm impact and expected behavior"]
    B --> C["Capture initial environment and evidence"]
    C --> D["Reproduce original case"]
    D --> E{"Reproduced?"}
    E -->|"No"| F["Add one controlled variable / targeted logs"]
    F --> D
    E -->|"Yes"| G["Minimize steps, data and components"]
    G --> H{"Failure preserved?"}
    H -->|"No"| G2["Restore last necessary condition"]
    G2 --> G
    H -->|"Yes"| I["Write deterministic regression oracle"]
    I --> J["Test hypothesis with one-variable experiments"]
    J --> K["Apply fix"]
    K --> L["Re-run minimal and original cases"]
    L --> M["Capture before/after evidence and close"]
~~~

### 4.1. Lượt đầu: xác nhận trước khi mở debugger

Ghi nguyên văn user-visible symptom, mức độ tác động và khoảng thời gian trước/sau. Hỏi hay tìm **một thông tin phân biệt lớn nhất**, ví dụ “có đổi tài khoản khi upload pending không?”; không yêu cầu người dùng gửi mọi dữ liệu cá nhân/backup/app logs trọn gói nếu không cần.

Một cuộc điều tra có thể bắt đầu mà chưa tái hiện được. Ghi `NOT_REPRODUCED_YET` và hypotheses rõ; đừng tự đánh dấu “bug không tồn tại” chỉ vì 3 lượt thủ công không gặp.

### 4.2. Thay từng biến một

Lần 1 giữ account switch và delay; lần 2 bỏ delay; lần 3 giữ delay nhưng không logout; lần 4 thay backend thành fake. Nếu chỉ thay *một điều* mỗi lượt, chênh lệch kết quả có ý nghĩa. Thay OS, app build, network và database cùng lúc có thể sửa hiện tượng nhưng **không xác định được nguyên nhân**.

### 4.3. Sau khi fix vẫn phải chạy full case

Một unit race test xanh không chứng minh server auth, DB transaction hay process death đã đúng. Kiểm cả ca tối giản **và** ít nhất một đường ban đầu đã làm người dùng gặp bug; thêm release-like test nếu lỗi chỉ xuất hiện do R8/Swift optimizer/signing.

## 5. Một bug report đủ tốt phải trả lời 12 câu hỏi

| Mục | Thông tin tối thiểu |
| --- | --- |
| ID và tiêu đề | `FN-DBG-010 — response GET của A đến sau login B` |
| Expected | Danh sách B không chứa note A |
| Actual | NOTE-204 hiển thị trong danh sách B |
| Impact/severity | Rò dữ liệu khác tài khoản; release blocker |
| Build | `1.8.3+184 (release-like)`, commit/feature flags |
| Platform | Android 15 API 35 / iOS tương ứng, model thật/AVD |
| Preconditions | Account A có note, B không có, cache reset |
| Steps | Từng bước có số, thao tác và timing điều khiển |
| Test data | Synthetic test-A/test-B, NOTE-204 |
| Frequency | Ví dụ 8/20 lượt trên cấu hình đã ghi |
| Evidence | Repro clip redacted, log, request ID, DB assertion |
| Scope/limits | Reproduced ở profile X; chưa thử profile Y |

### 5.1. Cấu trúc có thể copy làm issue

~~~yaml
# Educational issue record - synthetic, not a tool config.
issue_id: FN-DBG-010
title: "A response appears under B account after relogin"
reporter: "mobile-qa"
app:
  platform: android
  version_name: "1.8.3"
  version_code: 184
  variant: "staging-release-like"
  git_sha: "example-commit"
device:
  kind: "emulator"
  os: "Android 15"
  api_level: 35
  locale: "vi-VN"
  timezone: "Asia/Ho_Chi_Minh"
setup:
  account_a: "test-A"
  account_b: "test-B"
  a_notes: ["NOTE-204"]
  b_notes: []
  cache: "fresh synthetic per-account DB"
  network: "controllable response gate"
steps:
  - "Login A and issue GET F-204"
  - "Hold response A pending"
  - "Logout A; login B"
  - "Release delayed A response"
expected: "B UI and B DB contain no NOTE-204"
actual: "NOTE-204 appears in B UI"
observed_repro: "8 of 20 controlled runs (example)"
evidence:
  - "redacted screen recording"
  - "filtered app log with requestId"
  - "synthetic DB assertion output"
limitations:
  - "physical devices not yet checked"
~~~

**Đây là bản ghi mẫu, không phải kết quả điều tra đã thực hiện.** Không đính token thật, email, dữ liệu ghi chú người dùng hoặc đường dẫn riêng của thiết bị vào issue công khai.

## 6. FieldNotes: dữ kiện chung cho những ca tái hiện

~~~text
App giả định: FieldNotes
Account A: test-A
Account B: test-B
Notebook: F-204
Note of A: NOTE-204, body "Kiểm tra khu vực A"
Pending operation: OP-204
Baseline serverRevision: 17
Request: GET /v1/notebooks/F-204/notes
Expected B state after login: [] (no A records)
Controlled response delay: 8,000 ms when required
Local store: account-scoped SQLite/Room/Core Data test DB
Logging: requestId and logical event names; no raw note/token
~~~

**Quy tắc nhánh độc lập:** Các ca “late response”, “lost ACK”, “permission revoked”, “migration crash” và “ANR” phía sau đều bắt đầu từ **fixture mới được reset**. Không tự nối revision hay đồng bộ kết quả giữa các nhánh. Dữ kiện nào không được nêu thì phải đặt giả định trong chính ca kiểm, không tự tạo “bằng chứng thật”.

### 6.1. Trigger, precondition và oracle khác nhau

- **Precondition:** A có NOTE-204; B không có ghi chú; account B có namespace cache rỗng.
- **Trigger:** response GET của A đến muộn sau khi B login.
- **Oracle:** B UI và B database **không chứa NOTE-204**. Chỉ screenshot trống là chưa đủ nếu DB B đã bị nhiễm.
- **Control:** không logout; response A đến khi A còn active → việc thấy NOTE-204 là hợp lệ.
- **Negative control:** login B trước khi phát request B bình thường → không thấy A note.

### 6.2. Kết quả đúng cần độc lập với tốc độ máy

Một test race không nên đòi “response luôn đến sau 8 giây thực”. Dùng latch/continuation điều khiển thứ tự: response A đang pending → B login → release A. Khi harness có quyền sắp thứ tự, testcase ít flaky và tìm nguyên nhân dễ hơn.

## 7. Ghi bước tái hiện theo định dạng không mơ hồ

Mỗi bước nên có **hành động, điều kiện chờ, observation và trạng thái sau bước**.

| Bước | Hành động | Chờ bằng điều kiện | Quan sát cần lưu |
| --- | --- | --- | --- |
| 0 | Seed A NOTE-204, B empty, clear test cache | Seed transaction committed | Synthetic fixture version |
| 1 | Login A | Auth session active A | `sessionGeneration=1` |
| 2 | GET F-204, giữ response ở gate | Request enqueued | `requestId=R-A` |
| 3 | Logout A, login B | App state B active | `sessionGeneration=2` |
| 4 | Release R-A | Response callback processed | Ingest decision/DB transaction |
| 5 | Kiểm UI và DB của B | UI/repo idle | No NOTE-204, no A body |

**Không thay “chờ bằng điều kiện” thành `sleep(10000)`** nếu có thể quan sát state `R-A enqueued` hoặc `B active`. Một screenshot cuối chỉ cho thấy kết quả, không chứng minh thứ tự sự kiện; thêm log/correlation IDs của các mốc 2–4.

### 7.1. Khi lỗi chỉ xảy ra theo tần suất

Ghi điều kiện cùng seed và 20 lượt độc lập; nếu 8 lượt lỗi, báo **8/20 (40% trong mẫu test đó)**, không gọi đây là “tần suất trong production”. Nếu 0/20, không suy “lỗi đã bị loại bỏ”; có thể setup đã thay, bug phụ thuộc timing hoặc confidence chưa đủ.

### 7.2. Đừng làm nhiễu điều kiện lỗi bằng việc thu chứng cứ

Recorder màn hình, debugger breakpoint, verbose logging, profiler và network proxy có thể thay timing/CPU. Nếu race biến mất khi bật debugger, thu log marker nhẹ ở trước/sau callback, run nhiều lượt không attach debugger, chỉ bật trace chuyên sâu trên subset. **Bằng chứng phải kèm observer effect**: công cụ nào được bật trong lúc test.

## 8. Environment fingerprint: chỉ giữ thuộc tính làm thay đổi hành vi

| Nhóm | Android | iOS | Lý do |
| --- | --- | --- | --- |
| OS | Version, API, security patch (khi cần) | iOS version/build | Lifecycle/permissions |
| Model | OEM, RAM tier, ABI, form factor | iPhone/iPad model, SoC tier | Hardware/memory |
| App | applicationId, versionCode, flavor, targetSdk | bundle ID, version/build, scheme | Binary/config |
| Build | Debug/release/profileable, R8/ProGuard, mapping | Optimization, signing, dSYM UUID | Stack/perf/security |
| Install | Fresh install vs upgrade vs restore | Fresh/TestFlight/upgrade | DB schema/permissions |
| Data | Local DB version, cache state, outbox | Core Data/SwiftData schema | Migration/consistency |
| Auth | Synthetic account, session scope | Synthetic account/keychain status | Privacy/cross-account |
| Network | Wi-Fi/cellular/metered, latency, proxy | Wi-Fi/cellular/Low Data Mode | Retry/reachability |
| Time | Wall timestamp/timezone + elapsed monotonic | Wall date/timezone + uptime equivalent | Causality/expiry |
| UI | Locale, font scale, theme, orientation | Dynamic Type, locale, scene mode | Rendering/gesture |
| Power | Charging, saver/Doze, screen off | Low Power Mode, Background App Refresh | Background scheduling |
| Permissions | Camera/Location/Photos OS status | TCC granted/denied/restricted/limited | Feature availability |
| Backend | API environment/build, feature flags | Same shared server | Version compatibility |

**Đừng đưa tất cả metadata vào mọi report** nếu không liên quan và có rủi ro nhận diện thiết bị/người dùng. “Tối thiểu” là giữ đủ để phân biệt kết quả, không thu thập IMEI/advertising ID, danh bạ, vị trí chính xác, Apple ID hoặc serial device khi không cần. Với test farm, dùng **label thiết bị nội bộ** thay serial/UDID thật trong báo cáo gửi ngoài tổ chức.

## 9. Ma trận triệu chứng → chứng cứ nên thu

| Triệu chứng | Tín hiệu ưu tiên | Chứng cứ bổ sung | Đừng suy vội |
| --- | --- | --- | --- |
| Android crash | Stacktrace exception, app build, mapping R8 | Logcat gần thời điểm crash | Thấy process biến mất = Java exception |
| Android ANR | ANR traces/main thread/binder/lock, Android vitals | Perfetto, bugreport | ANR = CPU luôn 100% |
| iOS crash | Symbolicated `.ips`, exception/termination reason | Xcode/Device Hub logs, archive+dSYM | Mọi kill có crashed thread stack |
| iOS jetsam | Jetsam event report, memory pressure | Allocations/Memory Graph | Jetsam = crash có exception stack |
| UI treo/khựng | Timestamp input→frame, main thread state | Perfetto/Instruments Hangs, screen recording | Frame chậm luôn là network |
| Note mất sau restart | Local DB before/after, migration version | Repository transaction/request ordering | Server chắc đã xóa |
| A/B account leak | Session scope, account generation, ingest log | Synthetic DB assertions | Chỉ screenshot là đủ |
| Upload duplicate | Stable operation ID, server idempotency ledger | HTTP request IDs/ACK timeline | User bấm 2 lần luôn là nguyên nhân |
| Background không chạy | Schedule/constraints/actual OS opportunity | Worker/Task logs, device power state | Timer = OS SLA |
| Camera không hoạt động | Permission state/capability/error callback | Camera session logs, OS version | Denied = hardware hỏng |
| GPS sai | Coarse/precise permission, accuracy/time | Synthetic route/physical sample | Simulator GPS đúng = field đúng |
| App chậm khi mở ảnh | Frame/jank/heap/image size | GPU/CPU trace, profiling build | RAM cao = leak |
| Release-only lỗi | Exact binary/build variant, symbols | Diff Debug vs Release behavior | Bật debugger là sửa lỗi |

### 9.1. Thu đúng cửa sổ thời gian

Một file Logcat kéo dài 5 giờ hoặc toàn bộ device console rất khó phân tích và có nguy cơ chứa dữ liệu ngoài mục đích. Tốt hơn: đánh dấu `START_REPRO`/`END_REPRO` bằng event names, lưu log trong **khoảng nhỏ trước/sau** với request ID. Với crash/ANR, đảm bảo ghi trước mốc xảy ra vì process có thể chết và buffer bị xoay.

### 9.2. Không dùng một loại chứng cứ cho mọi vấn đề

Video rất tốt để thấy bước thao tác, nhưng không chứng minh DB của account B không có note A. Stacktrace tốt để biết nơi exception, nhưng không tự chứng minh nguyên nhân dữ liệu sai đầu vào. Network trace có request 200 không chứng minh response đã được persist đúng. **Chứng cứ phải khớp oracle.**

## 10. Tạo timeline bằng event thay vì chỉ đoán qua screenshot

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Mobile UI
    participant Repo as Repository
    participant API as Fake API
    participant DB as Account-scoped DB
    U->>UI: Login test-A
    UI->>Repo: GET notes, requestId R-A
    Repo->>API: Fetch F-204
    Note over API: Hold response A pending
    U->>UI: Logout A, login B
    UI->>Repo: sessionGeneration 1 to 2
    API-->>Repo: 200 NOTE-204 for A
    Repo->>Repo: Validate request owner and generation
    alt Buggy implementation
        Repo->>DB: Commit to current B namespace
        DB-->>UI: NOTE-204 visible to B
    else Correct implementation
        Repo->>Repo: Discard stale response
        DB-->>UI: B remains empty
    end
~~~

### 10.1. Ba loại thời gian cần phân biệt

- **Wall-clock timestamp**: `2026-12-15T09:30:00Z`, giúp ghép app/server logs nhưng có thể bị chỉnh do đồng bộ thời gian/NTP/timezone.
- **Monotonic elapsed**: thời lượng tính trong cùng process/boot từ monotonic clock; phù hợp để so request bắt đầu/kết thúc, không bị đổi timezone.
- **Ordering/correlation marker**: `R-A enqueued`, `B active`, `R-A resumed`; đáng tin khi timestamp giữa thiết bị và server lệch.

Đừng cộng các giá trị monotonic của hai thiết bị như thể chúng chung gốc thời gian. Khi nối app và backend, dùng request/trace ID và offset/clock source được ghi rõ; không suy “server đã trả trước client request” từ hai đồng hồ lệch.

### 10.2. Một mẫu sự kiện có cấu trúc

~~~json
{
  "event": "notes.fetch.response.rejected",
  "platform": "android",
  "build": "1.8.3+184",
  "request_id": "R-A",
  "session_generation_at_start": 1,
  "session_generation_at_commit": 2,
  "reason": "stale_session",
  "http_status": 200,
  "elapsed_ms": 8000,
  "note_count_bucket": "1-10"
}
~~~

**Không có** bearer token, account email, note body, full URL query chứa secret hoặc GPS trong event. `session_generation` chỉ là số logic của app, không phải ID định danh người dùng. Nếu request ID đi qua server, dùng opaque random ID có TTL/ACL và không tái sử dụng để truy theo user trái chính sách riêng tư.

## 11. Thu bằng chứng theo “độ nặng” tăng dần

Một quy trình tốt không bật tất cả công cụ ngay.

1. **Level 0:** Steps + expected/actual + build/platform + synthetic fixtures.
2. **Level 1:** App structured event logs được redacted, một số HTTP metadata.
3. **Level 2:** Unit/integration deterministic reproducer; DB snapshots tổng hợp hoặc synthetic.
4. **Level 3:** Android bugreport/Perfetto, iOS `.ips`/Hangs/MetricKit/Instruments khi đúng hiện tượng.
5. **Level 4:** Physical lab/field test cho OEM/camera/GNSS/thermal/cellular, có consent và dữ liệu minimization.

Các level là **phương pháp nội bộ minh họa**, không phải taxonomy chính thức của Google/Apple. Cấp cao hơn không luôn tốt hơn: với race thuần, một unit test 20 dòng tái hiện được thứ tự có thể có giá trị hơn trace dài 3 GB.

### 11.1. Khi có dữ liệu khách hàng thật

Nếu người dùng báo lỗi trên production, ban đầu ưu tiên **metadata đã cho phép**: app version, OS tier, crash ID, coarse timestamp, error category. Chỉ xin thêm video/diagnostics theo chính sách sản phẩm, có sự đồng ý và kênh gửi an toàn. **Không yêu cầu người dùng chia sẻ mật khẩu, token, raw database hay ảnh cá nhân qua issue tracker công khai.**

## 12. Android: Logcat làm nguồn chứng cứ bước đầu

Android Studio Logcat cho phép tìm theo `package`, `tag`, `level`, `message`, `process` và khoảng thời gian `age`; có thể mở nhiều tab/split để đối chiếu. Giữ tên sự kiện và tag ổn định sẽ dễ tìm hơn log ngẫu nhiên.

Ví dụ bộ lọc **trong ô query Logcat của Android Studio**, không phải cú pháp shell:

~~~text
package:com.example.fieldnotes tag:FieldNotesDiag
~~~

~~~text
(package:com.example.fieldnotes & level:ERROR) |
(tag:FieldNotesDiag & message:stale_session)
~~~

Logcat có semantic riêng về mức độ và toán tử; **đừng copy query syntax này vào `adb logcat`**, vốn dùng filter-spec và flags khác. Xem tài liệu phiên bản Android Studio đang dùng để lọc thật.

Nguồn: [Android — View logs with Logcat](https://developer.android.com/studio/debug/logcat).

### 12.1. Lệnh ADB minh họa có giới hạn

~~~bash
# Examples ONLY; run on an authorized test device.
adb devices

# View selected app tag; format date may vary by platform.
adb logcat -v threadtime FieldNotesDiag:D '*:S'

# Single short sample when testing; review before sharing.
adb logcat -d -v threadtime FieldNotesDiag:D '*:S'
~~~

`FieldNotesDiag` là **tag do app tự định nghĩa**. `adb logcat -d` dump buffer hiện có rồi thoát; nếu buffer bị rotate hoặc log quá nhiều, có thể mất phần trước. Không dùng `adb logcat -c` trên thiết bị ngoài phòng thử nghiệm chỉ để “dọn log”, vì thao tác đó xóa bộ đệm và có thể làm mất bằng chứng cần điều tra.

### 12.2. Kotlin structured logging tối thiểu

~~~kotlin
import android.util.Log

object FieldNotesDiag {
    private const val TAG = "FieldNotesDiag"

    fun requestStarted(
        requestId: String,
        generation: Long
    ) {
        // requestId must be random, non-PII, scoped and safe.
        Log.i(
            TAG,
            "event=fetch.start requestId=$requestId " +
                "generation=$generation"
        )
    }

    fun staleResponseRejected(
        requestId: String,
        before: Long,
        after: Long
    ) {
        Log.w(
            TAG,
            "event=fetch.reject reason=stale_session " +
                "requestId=$requestId " +
                "startGeneration=$before " +
                "currentGeneration=$after"
        )
    }
}
~~~

**Chỉ log trong cấu hình được cho phép và với dữ liệu an toàn.** Trong production, không dựa `Log.d` như telemetry lâu dài; cấu hình sampling/retention và event collection theo policy. Nếu request ID là header/correlation ID do service cấp, đảm bảo nó không encode email/user ID/session secret. Không log `note.body` hoặc `Authorization`.

### 12.3. Cách đọc stacktrace Android

~~~text
E/AndroidRuntime: FATAL EXCEPTION: main
E/AndroidRuntime: java.lang.IllegalStateException: ...
E/AndroidRuntime:     at com.example.fieldnotes.NoteScreen...
E/AndroidRuntime:     at ...
~~~

Một exception stack cho biết **đường đi đến điểm crash**, không nhất thiết nơi lỗi dữ liệu được tạo. Với asynchronous callbacks, root cause có thể là thiếu guard ở repository vài giây trước; cần nối `requestId` và timeline, chứ không chỉ nhìn dòng “at NoteScreen”.

## 13. Android bugreport: thu đúng và xem lại riêng tư

Android bug report có thể chứa log hệ thống, traces, device state, đôi khi thông tin nhạy cảm. Google hướng dẫn thu qua **Developer options → Take bug report**, Android Emulator extended controls hoặc `adb bugreport`.

~~~bash
# Only on a dedicated test device with authorized content.
adb bugreport

# With multiple connected test devices:
adb devices
adb -s emulator-5554 bugreport
~~~

Khi chạy với đường dẫn đích, syntax có thể khác theo môi trường host và ADB version; test thực với `adb help bugreport`. Một `.zip` bugreport **không an toàn để gửi đi ngay**. Trước khi share: mở/kiểm nội dung, tách đoạn cần thiết, redact, xác định đối tượng nhận, lưu trong kho truy cập có quyền và TTL phù hợp.

Nguồn: [Android — Capture and read bug reports](https://developer.android.com/studio/debug/bug-report).

### 13.1. Khi nào bugreport đáng giá?

- ANR khó tái hiện: cần lịch sử hệ thống, threads, binder/lock state.
- OS permission/background scheduling bất thường.
- Lỗi chỉ xảy ra trên một OEM hoặc bản Android cụ thể.
- Process kill/memory pressure hoặc việc OS tự dừng app.

Với lỗi parse JSON dễ tái hiện bằng fixture, một bugreport toàn thiết bị là **quá mức cần thiết** và tăng rủi ro privacy.

### 13.2. Đừng nhầm công cụ capture với bằng chứng điều tra

“Đính kèm 300 MB bugreport” vẫn thiếu giá trị nếu không ghi **timestamp, package, action trước crash, device/OS/build và phần nào cho thấy lỗi**. Chuyên gia nhận báo cáo cần có short summary và anchor để tìm các log liên quan.

## 14. Android ANR vs crash vs force-stop

| Hiện tượng | Định nghĩa vận hành | Tài liệu cần tìm |
| --- | --- | --- |
| Java/Kotlin uncaught exception | Process kết thúc bất thường bởi runtime | Crash stack + Logcat |
| Native crash (JNI/NDK) | Signal/native fault | Tombstone/native symbols |
| **ANR** | Ứng dụng không đáp ứng yêu cầu trong ngưỡng OS | ANR traces, main thread/lock/binder |
| OS process termination | Hệ thống thu hồi process vì resources/policy | Lifecycle/process events, memory |
| User force-stop | User ngừng package có chủ đích | App recovery manual reopen, OS state |
| UI hang ngắn | Giao diện trễ dù chưa bị ANR | Perfetto/frame trace |
| Network timeout | Request thất bại do mạng/backend | HTTP/transport events, không mặc định ANR |

Android ANR thường liên quan main thread: I/O/calculate quá lâu, binder call đồng bộ, lock wait hoặc deadlock. **ANR không phải lúc nào cũng có “FATAL EXCEPTION”**; cần thread dump và timeline.

Nguồn: [Android vitals — ANRs](https://developer.android.com/games/optimize/vitals/anr).

### 14.1. Test main-thread blocking bằng điều kiện kiểm soát

Nếu một màn hình freeze khi load 5.000 notes, tạo synthetic 5.000 rows, profile on device. Kiểm main thread có thực hiện DB query/JSON decoding/blocking file I/O không. Một `Thread.sleep(5000)` cố tình đặt trên main thread có thể minh họa hang nhưng không chứng minh root cause của code production; **đừng thêm sleep rồi công bố “đã tái hiện lỗi thật”.**

### 14.2. Force-stop không thay process death

`adb shell am force-stop com.example.fieldnotes` đặt package vào trạng thái stopped với semantics khác OS kill do thiếu bộ nhớ; việc WorkManager không chạy ngay sau force-stop không tự chứng minh bug của worker. Khi điều tra mất dữ liệu sau OS termination, test DB đã persist và relaunch theo cơ chế phù hợp; giữ force-stop là một ca **riêng**, không coi tương đương.

## 15. Android Perfetto và Network Inspector: chứng cứ theo thời gian

Android system tracing/Perfetto hữu ích khi lỗi liên quan CPU scheduling, UI frame, thread blocking, binder hoặc contention. Android Developers nêu Perfetto là hệ thống tracing từ Android 10+; Android Studio có CPU/Memory profiler và có thể mở system trace.

| Vấn đề | Công cụ | Tìm gì |
| --- | --- | --- |
| Input nhấn nhưng UI không phản hồi | Perfetto/CPU profiler | Main thread blocked/busy |
| Jank lúc scroll list | Frame timeline/JankStats/Perfetto | Slow frames, composition/layout |
| ANR | Bugreport/ANR traces + Perfetto | Locks, binder, synchronous I/O |
| App cấp RAM tăng bất thường | Memory profiler/heap dump | Allocation growth, retained objects |
| HTTP request bị duplicate | Network Inspector/MockWebServer | Request time/status/count |
| JSON parse fail | Structured event + fixture test | DTO field/status semantics |
| Upload retry trùng | Client/server correlation logs | One vs two operation IDs |

**Network Inspector** cho timeline network trong phạm vi app/runtime/tooling hỗ trợ; không thể mặc định thấy **mọi traffic của mọi thư viện**, pinned TLS, native sockets hoặc background work trên mọi build. Nếu thiếu request, kiểm instrumentation support và dùng backend test logs, OkHttp event listener hoặc test HTTP server.

Nguồn: [Android — Overview of system tracing](https://developer.android.com/topic/performance/tracing), [Android — Network Inspector](https://developer.android.com/studio/debug/network-profiler).

### 15.1. Trace là phép đo có overhead

Perfetto, allocation sampling, CPU method tracing và debug build có overhead. Với lỗi “tốc độ encode video chỉ chậm trên máy tầm trung”, đo release-like/profileable build trên physical device; capture cùng device/build/config. Một trace chạy mượt trên emulator host mạnh **không bác bỏ** báo cáo lag trên máy thật.

### 15.2. Đánh dấu vùng cần trace, không thu mọi thứ

Cắt trace quanh `save.clicked` → `DB.commit` → `UI.render` và ghi requestId/operationId an toàn. Nếu trace được mở bởi người ngoài nhóm, cần xem metadata có lộ process names, URLs, paths và user content hay không; áp dụng quy định chia sẻ artifacts.

## 16. Android release crash: R8 mapping phải trùng build

Trong bản Release, R8/obfuscation có thể đổi class/method/line. Stacktrace như `a.b.c(Unknown Source:42)` thường không đủ để xác định source nếu không có **mapping đúng của artifact đã phát hành**.

Quy trình:

1. Ghi package/build version, variant, commit và distribution channel.
2. Giữ `mapping.txt` tạo từ **chính bản build** đó (hoặc dùng cơ chế quản trị symbol của Play/Crashlytics theo cấu hình).
3. Dùng R8 Retrace/IDE deobfuscation và map đúng version.
4. Kiểm stacktrace sau deobfuscation có liên quan code app; đối chiếu logs trước crash.
5. Tạo MRE trên Debug **và** Release-like nếu lỗi chỉ xuất hiện khi optimizer bật.
6. Lưu regression test và evidence liên kết bản build.

~~~bash
# Illustrative only: adjust SDK path, variant and files.
$ANDROID_HOME/cmdline-tools/latest/bin/retrace \
  app/build/outputs/mapping/release/mapping.txt \
  trace.txt
~~~

Lệnh trên là ví dụ cho shell hỗ trợ `$ANDROID_HOME`/line continuation; nếu dùng Windows PowerShell, cú pháp biến môi trường là `$env:ANDROID_HOME` và cách xuống dòng khác. **Không chạy lệnh trong bài học** và không tự giả có `mapping.txt`; với mỗi bản phát hành cần archive mapping đúng ngay khi build.

Một số Android Studio/AGP phiên bản hiện đại có thể deobfuscate Logcat tự động; việc đã có chức năng này không loại bỏ nhu cầu giữ mapping của release cũ. Google nêu R8 mapping có thể bị ghi đè ở đường build output nếu không archive. Nguồn: [Android — Troubleshoot app optimization](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization).

## 17. iOS: Crash reports và device logs trong Xcode/Device Hub

Apple phân biệt **crash reports**, **Jetsam event reports** và **device console logs**. Xcode Organizer có thể tổng hợp crash từ TestFlight/App Store theo dữ liệu được chia sẻ; Device Hub/Console trên Mac hỗ trợ lấy báo cáo từ thiết bị phát triển. Các phiên bản Xcode gần đây dùng giao diện **Device Hub**, nên hướng dẫn cũ “Window → Devices and Simulators” không phải lúc nào còn là tên UI đang thấy.

| Nguồn | Chứng cứ chính | Giới hạn |
| --- | --- | --- |
| Xcode debugging console | App logs, lỗi khi đang chạy từ Xcode | Debugger có thể đổi timing |
| macOS Console/device logs | Hệ thống và app events quanh thời điểm lỗi | Có thể chứa dữ liệu nhạy cảm/không đầy đủ |
| Device Hub Reports | Crash diagnostics từ thiết bị | Cần đúng thiết bị và report window |
| Xcode Organizer Crashes | Crash distribution của app đã phát hành | Không chứa mọi loại OS termination |
| `.ips`/`.crash` | Termination reason, thread backtraces, binary UUIDs | Cần đúng dSYM để symbolicate |
| MetricKit | Metrics/diagnostic payload theo cơ chế OS | Bất đồng bộ/tổng hợp, không là live debugger |
| Instruments | Profiling CPU/memory/hangs/hitches | Overhead và cần reproduction |
| Jetsam report | Memory pressure/OS kill conditions | Thường không có crashed thread stack |

Nguồn: [Apple — Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs).

### 17.1. Mẫu thông tin cần liên kết một crash

~~~yaml
platform: ios
device_type: "physical iPhone (test lab label)"
os_version: "supported OS test version"
app_version: "1.8.3"
build: "184"
distribution: "TestFlight / release-like"
crash_report: "FN-CRASH-204.ips"
binary_uuid: "example-uuid-from-report"
dsym_uuid_match: true
timestamp_utc: "2026-12-15T09:30:00Z"
scenario_id: "FN-DBG-010"
observed: "app terminated after saving offline note"
~~~

Không đính cả symbol/debug archive vào issue công khai; quản lý artifacts trong kho riêng, link theo quyền phù hợp. Các ID trong mẫu đều synthetic. Nếu report có details của thiết bị hoặc nội dung người dùng, cần review/redact theo chính sách trước khi chia sẻ.

### 17.2. Crash report chưa symbolicated thì sao?

Địa chỉ hex không tự cho biết tên function/source line. Giữ archive/dSYM **trùng UUID của binary** để Xcode symbolicate; thiếu đúng dSYM có thể chỉ có symbol của frameworks mà không có app code. **Không lấy dSYM từ lần build cùng versionName nhưng khác commit**; cần đúng sản phẩm build.

Nguồn: [Apple — Adding identifiable symbol names to a crash report](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report/).

## 18. Phân biệt iOS crash, watchdog, jetsam và hang

| Hiện tượng | Bằng chứng phân biệt | Điều không nên kết luận |
| --- | --- | --- |
| Unhandled exception/fatal error | Crash report có exception/termination type, crashed thread | Mọi app exit đều là exception |
| Watchdog termination | Termination reason do OS/watchdog | Có thể fix bằng catch exception |
| Jetsam/memory pressure | Jetsam event report và memory usage/context | Là crash có “Thread 0 Crashed” |
| Hang | Main thread/run loop busy/blocked, Hangs instrument | Luôn có crash file |
| App background bị OS dừng | Lifecycle/OS policy/metrics | Là lỗi crash khi user không nhìn thấy |
| User force-quit | Thao tác người dùng và OS relaunch policy | Giống jetsam/OS process death |
| Scene bị discard | Scene lifecycle/recreation logs | Toàn bộ app data mất |
| App không hiển thị ảnh | UI/permission/file URL logs | Camera hardware chắc hỏng |

Theo Apple, Jetsam reports thường **không có thread stack traces như crash reports**. Xcode Crashes organizer không chứa mọi watchdog/thermal/Jetsam termination; đôi khi cần lấy báo cáo trực tiếp từ thiết bị. Vì vậy **đừng lấy “không thấy crash trong Organizer” làm bằng chứng app chưa từng bị OS terminate**.

### 18.1. MRE cho memory pressure

Tạo synthetic note list và ảnh có size được ghi rõ; đo peak memory/allocations trên **thiết bị mục tiêu** với optimized/profileable build. Nếu bug chỉ xảy ra trên iPhone cũ, không dùng kết quả Simulator trên Mac làm phản chứng. MRE giữ chuỗi image decode/cache/UI navigation, nhưng có thể bỏ auth/backend thật nếu synthetic image vẫn gây cùng memory pattern.

### 18.2. MRE cho hang

Định nghĩa hành vi: “Từ lúc nhấn Mở ảnh đến khi nội dung đổi, màn hình không phản hồi trong khoảng 1,2 giây trên model X”. Dùng Instruments Hangs/Time Profiler để xem main thread **busy** hay **blocked**, và link với video/timestamp. Một lần cảm giác “giật nhẹ” không đủ kết luận watchdog; ghi duration/threshold theo test protocol.

Nguồn: [Apple — Understanding hangs in your app](https://developer.apple.com/documentation/xcode/understanding-hangs-in-your-app), [Apple — Improving app responsiveness](https://developer.apple.com/documentation/xcode/improving-app-responsiveness).

## 19. Swift OSLog: event logging có quy tắc về privacy

Apple Unified Logging cho phép dùng `Logger` và đánh dấu privacy trên interpolated values. Những dữ liệu động như email, tài khoản, request path, note text có thể cần redact; **đừng đặt `privacy:.public` chỉ vì muốn đọc log cho tiện**.

Đối với `Logger`, hãy truyền **một `OSLogMessage` string interpolation literal** trực tiếp, không ghép nhiều chuỗi trong runtime: phép ghép có thể làm sai kiểu/đánh mất privacy annotation. Ví dụ hoàn chỉnh dưới đây dùng `privacy: .private` cho request ID và chỉ hiển thị event category cùng generation không nhận diện người dùng.

### 19.1. Logger literal đúng cách

~~~swift
import OSLog

private let diagLog = Logger(
    subsystem: "com.example.fieldnotes",
    category: "sync"
)

func logStaleResponse(
    requestId: String,
    startGeneration: Int,
    activeGeneration: Int
) {
    // requestId remains private; generations are non-PII.
    diagLog.warning(
        "event=fetch.reject reason=stale_session requestId=\(requestId, privacy: .private) startGeneration=\(startGeneration) activeGeneration=\(activeGeneration)"
    )
}
~~~

Giá trị động gắn privacy annotation trong message literal, không encode raw JSON response hay token. Nếu cần tương quan log với backend, dùng **correlation ID đã được kiểm duyệt** (random opaque, không gắn account lâu dài) hoặc mapping an toàn ở telemetry server; không mở `.public` cho thông tin chưa được phân loại.

Nguồn: [Apple — Generating log messages](https://developer.apple.com/documentation/os/generating-log-messages-from-your-code), [OSLogPrivacy](https://developer.apple.com/documentation/os/oslogprivacy).

### 19.2. Vì sao chuỗi động thường bị che?

Unified Logging có cơ chế privacy với dynamic interpolation; một số log có thể hiển thị `<private>` thay vì giá trị. Đây là **tính năng bảo vệ người dùng**, không phải bug cần “tắt privacy để debug cho nhanh”. Ghi event name/status/generation không nhận diện người dùng, kết hợp server-side correlation đúng quyền sẽ hữu ích mà không lộ nội dung.

## 20. Instruments, Hangs, MetricKit và Organizer: chọn phép đo đúng

| Câu hỏi | Công cụ | Bằng chứng |
| --- | --- | --- |
| Main thread bận vì decode? | Instruments Hangs/Time Profiler | Busy stack/CPU samples |
| Main thread chờ lock? | Hangs/Thread Performance Checker | Blocked stack/priority inversion |
| SwiftUI render bị chậm? | Instruments Hitches/SwiftUI performance tools | Frame/update phases |
| App tăng RAM liên tục? | Allocations/Leaks/Memory Graph | Retained objects/peak |
| Người dùng TestFlight báo crash | Crashes Organizer/Device Hub | Symbolicated crash by build |
| Người dùng thấy hang ở production | Xcode Organizer/MetricKit | Aggregated hang diagnostics |
| App bị kill vì thiếu RAM | Jetsam event report | Memory pressure conditions |
| Background URLSession delay | Background transfer logs/device test | OS opportunity/ACK, không timer exact |
| Push/permissions khiến app đổi state | Device console + safe structured app events | OS callback/capability |

### 20.1. MetricKit không là debugger tức thì

MetricKit/Xcode Organizer thu thập diagnostics theo cơ chế OS và quyền chia sẻ, có thể tổng hợp/delay và không bao phủ mọi phiên người dùng. Dùng để **phát hiện xu hướng, model/version affected và priority**, sau đó tạo MRE với controlled inputs. Không hứa rằng một crash vừa xảy ra sẽ xuất hiện ngay như một log stream.

Nguồn: [Apple — Analyzing responsiveness issues in your shipping app](https://developer.apple.com/documentation/xcode/analyzing-responsiveness-issues-in-your-shipping-app), [Apple — Performance and metrics](https://developer.apple.com/documentation/xcode/performance-and-metrics).

### 20.2. Video và profiler không thay nhau

Video hiển thị người dùng bấm nút và UI đứng; Instruments cho biết main runloop bận/chờ ở đâu. Để chẩn đoán chính xác, ghi cùng mốc `scenarioId`, build, device, input conditions, và không giả rằng 1,2 giây “delay trên video” đồng nhất 1,2 giây trong CPU trace nếu clocks không đồng bộ.

## 21. Correlation ID xuyên app–server và idempotency ID là hai thứ

| ID | Vai trò | Lifetime |
| --- | --- | --- |
| `requestId`/trace ID | Liên kết một request attempt với server log | Một attempt hoặc trace span |
| `operationId`/idempotency key | Nhận diện một **logical mutation** qua nhiều retries | Bền cho đến reconcile/ACK theo policy |
| `sessionGeneration` | Chặn callback quá hạn khi logout/login | Tăng khi session scope thay |
| `buildId` | Ánh xạ lỗi tới binary và debug symbols | Một artifact build |
| `scenarioId` | Nhóm một ca tái hiện trong QA | Một testcase/test run |
| `deviceLabel` | Xác định profile thử nghiệm | Lab-internal, không phải PII device ID |

Không dùng một UUID chung thay toàn bộ loại ID vì mỗi ID có ranh giới khác. Một request upload bị timeout rồi retry **nên có requestId mới** cho attempt thứ hai nhưng **giữ operationId cũ** khi backend hỗ trợ idempotency.

### 21.1. Mẫu timeline đồng bộ an toàn

~~~text
2026-12-15T09:30:00.000Z APP  fetch.start
  scenario=FN-DBG-010 req=R-A generation=1

2026-12-15T09:30:01.500Z APP  session.switch
  scenario=FN-DBG-010 generation=2

2026-12-15T09:30:02.100Z API  fetch.reply
  requestId=R-A http=200 noteCountBucket=1-10

2026-12-15T09:30:02.105Z APP  fetch.reject
  requestId=R-A startGeneration=1 activeGeneration=2

2026-12-15T09:30:02.110Z DB   commit.skipped
  reason=stale_session
~~~

Các dòng là **log minh họa của triển khai đã sửa**: DB không commit. Nếu đang tái hiện bản lỗi, event sẽ khác (`commit.applied tenant=current`) và phải lưu snapshot DB trước/sau. Không dùng thời gian tự bịa như bằng chứng đo thực; trong issue thật, log phải được công cụ ghi.

### 21.2. HTTP trace headers cũng cần redaction

Tuyệt đối không đưa `Authorization`, cookie, refresh token, API key, signed attachment URL, email/điện thoại, chính xác GPS hoặc note body vào shared log. Có thể giữ HTTP method, route template thay full URL, status, latency bucket, response size bucket, requestId, server build version. Khi cần payload để tái hiện, tạo **synthetic payload** có cùng schema/size/edge-case, không xuất raw production JSON.

## 22. Kotlin: MRE deterministic cho stale response sau account switch

Một bản rút gọn lỗi rất thực tế: repository nhận được dữ liệu **của request xuất phát từ A**, nhưng khi response về lại lưu vào namespace **của account đang active B**.

### 22.1. Code có bug — cố ý để nhìn thấy cơ chế

~~~kotlin
data class WireNote(
    val id: String,
    val ownerAccount: String
)

class BuggyNotesStore(
    initialAccount: String
) {
    var activeAccount: String = initialAccount
        private set

    private val rows =
        mutableMapOf<String, List<WireNote>>()

    fun login(account: String) {
        activeAccount = account
    }

    suspend fun refresh(
        fetch: suspend () -> List<WireNote>
    ) {
        val incoming = fetch()

        // BUG: account may have changed while fetch waited.
        // Data fetched for A is stored under current account B.
        rows[activeAccount] = incoming
    }

    fun cached(account: String) =
        rows[account].orEmpty()
}
~~~

**Điểm lỗi** không nằm ở JSON, màu UI hay tốc độ mạng; nó là thiếu **request ownership binding** tại điểm commit. Một log “HTTP 200” hoàn toàn phù hợp với tình huống này.

### 22.2. Một test tái hiện lỗi trước khi sửa

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class BuggyNotesStoreReproduction {
    @Test
    fun demonstratesCrossAccountWrite() = runTest {
        val gate = CompletableDeferred<List<WireNote>>()
        val store = BuggyNotesStore("test-A")

        val job = launch {
            store.refresh { gate.await() }
        }
        runCurrent() // request A is suspended at gate

        store.login("test-B")
        gate.complete(
            listOf(
                WireNote(
                    id = "NOTE-204",
                    ownerAccount = "test-A"
                )
            )
        )
        job.join()

        // This assertion documents the bug.
        // A proper safety regression test must expect FALSE.
        assertTrue(
            store.cached("test-B")
                .any { it.id == "NOTE-204" }
        )
    }
}
~~~

Test trên **pass vì chứng minh trạng thái lỗi tồn tại**; nó không phải success criterion của sản phẩm. Khi viết regression test sau sửa, phải đảo oracle: `assertTrue(store.cached("test-B").isEmpty())` và kiểm cả DB/owner scope. Không để một test “assert lỗi xảy ra” chạy như **release gate xanh** cho sản phẩm.

### 22.3. Code sửa bằng request scope và session generation

~~~kotlin
class ScopedNotesStore(
    initialAccount: String
) {
    private var activeAccount = initialAccount
    private var sessionGeneration = 0L

    private val rows =
        mutableMapOf<String, List<WireNote>>()

    fun login(account: String) {
        // Even a logout/login with same account
        // should invalidate old in-flight callbacks.
        sessionGeneration++
        activeAccount = account
    }

    suspend fun refresh(
        fetch: suspend () -> List<WireNote>
    ) {
        val requestedBy = activeAccount
        val ticket = sessionGeneration
        val incoming = fetch()

        if (ticket != sessionGeneration ||
            requestedBy != activeAccount
        ) {
            return // stale response: do not commit
        }

        if (incoming.any {
                it.ownerAccount != requestedBy
            }) {
            return // fail closed for owner mismatch
        }

        rows[requestedBy] = incoming
    }

    fun cached(account: String): List<WireNote> =
        rows[account].orEmpty()
}
~~~

Trong production, DB transaction và active session validation phải có **atomic relationship**: giữa phép kiểm `ticket == generation` và commit có thể có context switch/thread khác. Đoạn trên chỉ là MRE chạy theo trình tự control trên một test dispatcher; ứng dụng thật cần confinement qua actor/mutex/transaction scoped session ở repository, backend authorization và per-account stores.

## 23. Kotlin: regression test chứng minh điều gì đã thay đổi

Giữ nguyên seed/ordering từ MRE lỗi, chỉ thay `BuggyNotesStore` thành `ScopedNotesStore`. Dự án thực nên đặt test này trong `src/test` và pin phiên bản `kotlinx-coroutines-test`.

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ScopedNotesStoreTest {
    @Test
    fun lateAResponseCannotPopulateB() = runTest {
        val gate = CompletableDeferred<List<WireNote>>()
        val store = ScopedNotesStore("test-A")

        val job = launch {
            store.refresh { gate.await() }
        }
        runCurrent()

        store.login("test-B")
        gate.complete(
            listOf(
                WireNote(
                    "NOTE-204",
                    ownerAccount = "test-A"
                )
            )
        )
        job.join()

        assertTrue(store.cached("test-B").isEmpty())
    }

    @Test
    fun validSameAccountResponseIsAccepted() =
        runTest {
            val store = ScopedNotesStore("test-A")
            store.refresh {
                listOf(
                    WireNote(
                        "NOTE-204",
                        ownerAccount = "test-A"
                    )
                )
            }
            assertTrue(
                store.cached("test-A").any {
                    it.id == "NOTE-204"
                }
            )
        }

    @Test
    fun payloadWithWrongOwnerIsRejected() =
        runTest {
            val store = ScopedNotesStore("test-B")
            store.refresh {
                listOf(
                    WireNote(
                        "NOTE-204",
                        ownerAccount = "test-A"
                    )
                )
            }
            assertTrue(store.cached("test-B").isEmpty())
        }
}
~~~

### 23.1. MRE có đủ ba phép thử chứ không một?

- **Reproducer:** Code buggy + controlled A/B ordering cho thấy note A có thể vào B.
- **Regression:** Fixed code + same ordering bảo đảm B luôn empty.
- **Positive control:** Fixed code vẫn nhận note A khi A còn active.

Nếu chỉ viết “chặn mọi response” thì security test xanh nhưng app mất khả năng tải dữ liệu — positive control ngăn “fix giả”. Trên code production, bổ sung **DB integration test** với transaction/Room, process recreation và auth session generation; test trên một dispatcher không chứng minh mọi thread scheduling trong thực tế.

### 23.2. Vì sao test bằng gate tốt hơn sleep?

`CompletableDeferred` cho phép thứ tự xảy ra **do test quyết định**, không phụ thuộc tốc độ thiết bị. Còn dùng `delay(100)` có thể fail/không fail tùy dispatcher/CPU. Kịch bản này là mô hình race logic; kiểm socket/network reorder thật bằng MockWebServer/URLProtocol sau, chứ không dùng network giả để bỏ logic unit test.

## 24. Swift: MRE bằng actor gate và kiểm scope trên MainActor

Trong iOS, cách dựng tối giản tương tự: một async fetch của account A đang chờ; user đổi sang B; response A đến sau. Đừng dựa vào `sleep(2)` để hy vọng callback đến đúng lúc.

### 24.1. Model và gate với tín hiệu “request đã đang chờ”

~~~swift
import Foundation

struct WireNote: Equatable, Sendable {
    let id: String
    let owner: String
}

actor ResponseGate {
    private var pending:
        CheckedContinuation<[WireNote], Never>?
    private var waitingObserver:
        CheckedContinuation<Void, Never>?

    func fetch() async -> [WireNote] {
        await withCheckedContinuation { continuation in
            pending = continuation
            waitingObserver?.resume()
            waitingObserver = nil
        }
    }

    func waitUntilFetchIsPending() async {
        if pending != nil { return }
        await withCheckedContinuation { continuation in
            waitingObserver = continuation
        }
    }

    func release(_ notes: [WireNote]) {
        guard let pending else { return }
        self.pending = nil
        pending.resume(returning: notes)
    }
}
~~~

**Gate giả định một request mỗi test.** Nếu gọi `fetch()` hai lần khi một continuation đang pending, lần sau sẽ overwrite và continuation đầu không bao giờ resume. Production test harness cần registry theo requestId và cleanup/cancellation. Ở đây dùng một gate mới cho từng test và luôn release sau khi xác nhận pending.

### 24.2. Scoped store trên MainActor

~~~swift
import Foundation

@MainActor
final class ScopedNotesStore {
    private(set) var activeAccount: String
    private(set) var generation = 0

    private var stored:
        [String: [WireNote]] = [:]

    init(initialAccount: String) {
        self.activeAccount = initialAccount
    }

    func login(_ account: String) {
        generation += 1
        activeAccount = account
    }

    func load(
        fetch: @escaping @Sendable () async -> [WireNote]
    ) -> Task<Void, Never> {
        let requestedBy = activeAccount
        let ticket = generation

        return Task {
            let notes = await fetch()
            guard ticket == generation,
                  requestedBy == activeAccount,
                  notes.allSatisfy({
                      $0.owner == requestedBy
                  })
            else {
                return
            }

            stored[requestedBy] = notes
        }
    }

    func cached(_ account: String) -> [WireNote] {
        stored[account] ?? []
    }
}
~~~

Đây là mô hình state **MainActor confined**, nên guard và cập nhật `stored` diễn ra tuần tự trên MainActor, giảm khoảng hở so với shared mutable map đa luồng. Nhưng nếu Core Data/SwiftData persistence chạy trên actor riêng, việc check/account scope phải được **truyền xuống và kiểm tại transaction boundary**, không tự suy mọi DB commit đều đã an toàn.

### 24.3. XCTest không phụ thuộc wall-clock

~~~swift
import XCTest

final class ScopedNotesStoreTests: XCTestCase {
    @MainActor
    func testLateAResponseNeverAppearsInB() async {
        let gate = ResponseGate()
        let store = ScopedNotesStore(
            initialAccount: "test-A"
        )

        let fetchTask = store.load {
            await gate.fetch()
        }
        await gate.waitUntilFetchIsPending()

        store.login("test-B")
        await gate.release([
            WireNote(
                id: "NOTE-204",
                owner: "test-A"
            )
        ])
        await fetchTask.value

        XCTAssertTrue(store.cached("test-B").isEmpty())
    }

    @MainActor
    func testNormalAResponseStillWorks() async {
        let store = ScopedNotesStore(
            initialAccount: "test-A"
        )
        let task = store.load {
            [
                WireNote(
                    id: "NOTE-204",
                    owner: "test-A"
                )
            ]
        }
        await task.value
        XCTAssertEqual(
            store.cached("test-A").map(\.id),
            ["NOTE-204"]
        )
    }
}
~~~

Không có `Task.sleep` hoặc timer 8 giây; test đợi actor báo gate đã nhận fetch và sau đó chủ động release. Trong project Swift 6 có strict concurrency/test runner changes, kiểm `Sendable`/MainActor isolation và test target build settings theo Xcode đã pin. Các snippet là **mẫu minh họa**, không phải test đã chạy hoặc chứng minh Core Data/URLSession thật.

## 25. Thu nhỏ lỗi theo chiến lược “một thay đổi mỗi lần”

Có thể xây bảng reduction log:

| Lượt | Yếu tố giữ lại | Yếu tố bỏ/thay | Kết quả giả định | Kết luận |
| --- | --- | --- | --- | --- |
| R0 | Full FieldNotes app, A/B, 2 notes, real server | Không | 8/20 fail | Symptom exists under setup |
| R1 | A/B, 1 note, fake server delay | Bỏ ảnh/location | 20/20 fail | Camera/GPS không cần |
| R2 | A/B, 1 note, controlled gate | Bỏ HTTP socket | 20/20 fail | Race tồn tại ở repository |
| R3 | A/B, response pending | Bỏ DB, dùng in-memory map | 20/20 fail | Gốc ở commit namespace |
| R4 | A/B, fake response | Bỏ account switch | 0/20 fail | Switch là điều kiện cần trong model |
| R5 | Same as R3, fixed store | Thêm owner/generation guard | 0/20 fail | Regression candidate fixed |

**Tất cả con số là giả định để học kỹ thuật**, không phải kết quả đã đo; thứ tự reduction chỉ hợp lý khi từng lượt có cùng oracle. **0/20 không chứng minh xác suất lỗi bằng 0**; nó chỉ là chưa tái hiện trong mẫu 20 lượt.

### 25.1. Delta debugging không phải suy quan hệ nhân quả một cách tự động

Nếu bỏ ảnh làm lỗi biến mất, chưa chắc ảnh “gây” lỗi: ảnh có thể chỉ làm request chậm đủ để race xảy ra. Thay vì đánh kết luận, kiểm biến trung gian **duration/ordering** bằng controlled gate, phân biệt *necessary timing trigger* với *root cause in code*. Khi test khởi tạo file lớn làm CPU chậm, cần giữ delay tương đương khi bỏ file để kết luận ảnh không cần.

### 25.2. Giữ control và negative control

- Positive control: A GET khi A còn active → dữ liệu A được tải hợp lệ.
- Negative control: A GET pending, B login → dữ liệu A bị discard.
- Perturbation: đổi network delay nhưng giữ request ordering.
- Regression: sau fix, cả hai controls pass và MRE không còn lỗi.

Một bản sửa thêm `if (true) return` vào repository sẽ khiến test leak biến mất nhưng cũng khiến mọi GET fail; control phát hiện ngay.

## 26. Khi không tái hiện được: không đoán rồi đóng ticket

Một lỗi “chỉ xảy ra trên iPhone cũ khi upload trong background” có thể không tái hiện trên Simulator, nhất là nếu dùng TestFlight/Release signing, Low Power Mode, Protected Data hoặc photo library permission khác.

### 26.1. Bảng kiểm missing context

| Tín hiệu có | Khả năng cần bổ sung | Cách làm |
| --- | --- | --- |
| Chỉ production crash | Distribution build/R8/dSYM/optimizer | Symbolicate đúng build; release-like repro |
| Chỉ Android OEM X | Vendor power policy | Physical device cùng OEM/OS |
| Chỉ sau nâng cấp | DB migration/keychain state | Fixture v1→vN, install-over |
| Chỉ sau một đêm | Background/Doze/OS scheduling | Duration/constraints trace, không exact-timer |
| Chỉ khi chụp ảnh 4K | RAM/codec/EXIF | Synthetic size/physical camera |
| Chỉ iPhone iOS cũ | Availability/entitlement/TCC | Pin OS runtime, permission state |
| Chỉ mạng yếu | ACK loss/partial body/timeout | Controlled HTTP stub/field network |
| Chỉ sau logout nhanh | Async race/account scope | Controlled response gate |
| Chỉ với ngôn ngữ cụ thể | Locale/formatter/RTL | Pin locale/zone, synthetic text |
| Chỉ sau một số lượt | Shared cache/lifetime/leak | Repeated cycles + reset controls |

### 26.2. Report chính xác khi chưa tái hiện

~~~text
STATUS: NOT_REPRODUCED_YET

Tried:
  Android midrange, OS/API test profile
  Build 1.8.3+184 staging-release-like
  20 independent runs with clean synthetic data
  network delay 0, 500, 8000 ms
  observed 0/20 in that setup

Not yet tried:
  original OEM device
  upgrade from older DB version
  battery saver with screen off

Evidence:
  test runner log and fixture SHA
  safe event logs with request IDs

Next hypothesis:
  state after upgrade or vendor background policy
~~~

Đừng ghi `FIXED` khi chỉ có 0/20 trước fix hoặc 0/20 trên máy khác. Cũng không tạo “bằng chứng giả” bằng cách chèn crash event vào logs mà không nói đó là fixture.

## 27. Gói bằng chứng có cấu trúc: người nhận nhìn vào là biết làm gì

Một evidence bundle an toàn có thể được mô tả bằng manifest:

~~~text
FN-DBG-010/
  README.md                 # summary + steps + expected/actual
  repro-steps.yaml          # synthetic preconditions
  environment.txt           # model/OS/build/flags
  evidence-index.md         # what each artifact proves
  logs/
    app-events-redacted.txt
    backend-events-redacted.txt
  captures/
    screen-recording-synthetic.mp4
  diagnostics/
    symbolicated-stack.txt   # only if crash
    scoped-trace.perfetto-trace # only if relevant
  tests/
    regression-output.txt
  manifest.sha256
~~~

**Đây chỉ là cấu trúc mẫu trong bài học. Không tạo các file phụ ngoài Markdown được giao.** Gói thật có thể không chứa video, Perfetto hoặc stack nếu lỗi không cần. Không đưa raw `adb bugreport.zip`/entire device backup vào gói chỉ để “đầy đủ”.

### 27.1. Evidence index phải nói mỗi artifact chứng minh gì

| Tài liệu | Chứng minh | Không chứng minh |
| --- | --- | --- |
| Steps YAML | Điều kiện và thứ tự tái hiện | Lỗi thực đã xảy ra |
| Screen video | Triệu chứng UI và thao tác | Local DB chưa bị rò |
| Event logs | Request/switch/commit ordering | Server token đúng nếu không kiểm |
| DB assertion | Namespace B có/không có NOTE-204 | Lý do backend trả item |
| Crash stack | Nơi termination/exception | Root cause upstream 100% |
| Perfetto/Instruments | Thread/frame/memory thời điểm đo | Mọi device sẽ giống |
| Regression test output | Oracle pass/fail trong runner | Production fix đã deploy |
| SHA-256 manifest | File không đổi so với manifest được bảo vệ | Tính chân thực của nội dung ban đầu |

### 27.2. Hash có ý nghĩa gì?

SHA-256 của artifact giúp phát hiện file bị thay đổi **sau khi hash được lập** nếu lưu manifest ở nơi tin cậy; nó không chứng minh clip không bị dựng hoặc người tạo không bịa log. Vì vậy workflow cần **nguồn thu, thời điểm, người/công cụ thu và quyền truy cập** song song với checksum.

### 27.3. Mẫu evidence metadata (không chứa PII)

~~~yaml
artifact_id: FN-DBG-010-E01
type: "filtered_app_log"
scenario: "late_response_after_account_switch"
source: "synthetic emulator test run"
app_build: "1.8.3+184"
platform: "android"
time_source: "UTC wall + process elapsed"
window_utc:
  from: "2026-12-15T09:30:00Z"
  to: "2026-12-15T09:30:12Z"
redaction:
  - "Authorization removed"
  - "email removed"
  - "note body never logged"
access: "mobile-security-qa"
retention: "per approved incident policy"
sha256: "computed only when actual file exists"
limitations:
  - "Emulator, not real OEM"
  - "Fake response gate, no real socket"
~~~

**Không điền một hash giả** rồi coi là bằng chứng. Manifest trong bài ghi `computed only when actual file exists` để nhắc rằng chỉ có file thật mới có digest thật.

## 28. Redaction trước khi chia sẻ: thứ phải bỏ và thứ có thể giữ

| Dữ liệu | Rủi ro | Phương án |
| --- | --- | --- |
| Access/refresh token, cookies | Account takeover | **Không thu/log; bỏ khỏi packet/artifact** |
| Password/passkey/biometric template | Cực nhạy cảm | Không thu dưới mọi hình thức debug |
| Note body/photo/video/audio | Dữ liệu cá nhân/kinh doanh | Synthetic text/image, blur/crop |
| GPS exact history | Theo dõi người dùng | Test route giả, coarse location hoặc bỏ |
| Email, phone, internal user ID | Xác định danh tính | Replace synthetic/test IDs |
| Raw HTTP query/full URL | Có thể chứa token/PII | Route template + safe params |
| Device UDID/IMEI/serial | Tracking thiết bị | Lab label |
| Push token/APNs/FCM registration | Định danh/abuse | Không log, không share |
| Payment receipt/transaction ID | Giao dịch/tài khoản | Sandbox IDs + redact |
| DB snapshot production | Nhiều loại dữ liệu | Không xuất; dựng test DB synthetic |
| Stacktrace/path | Có thể chứa user paths, messages | Sanitize before sharing |
| Correlation ID | Có thể liên kết cá nhân nếu lifetime dài | Random short-lived, controlled ACL |
| Build/version/OS major | Thường cần và ít nhạy cảm | Giữ khi phù hợp chính sách |
| Event category/duration/status | Hữu ích để debug | Giữ nếu không nhận diện |

### 28.1. Blur screenshot không đủ nếu có OCR/video/audio/log

Một screenshot đã blur tên có thể vẫn lộ avatar hoặc thumbnail; video có frames chưa blur, thông báo đẩy, clipboard hoặc âm thanh người dùng. Phải kiểm **toàn bộ clip/artifact**, không chỉ thumbnail đầu; tắt notification previews, dùng synthetic notes và screen recording của test account khi có thể.

### 28.2. Đừng chuyển log debug sang production chỉ để “bắt được bug”

Log full API bodies và tokens trong production là thiết kế nguy hiểm; thay bằng structured safe events, error code, correlation ID, sampled metrics. Khi cần deep diagnostics, dùng chế độ có **consent/expiry/access controls** và tránh thu dữ liệu nhạy cảm ngay cả trong debug. Có thể debug trên test device bằng dữ liệu tổng hợp và fixture lỗi giống schema.

### 28.3. Tối thiểu hóa dữ liệu là một phần chất lượng MRE

Nếu lỗi vẫn tái hiện với 1 note synthetic thì không có lý do đưa 10.000 notes khách hàng vào ticket. Đó vừa là thực hành scientific isolation, vừa giảm rủi ro bảo mật.

## 29. Ghi bằng chứng video/hình ảnh có tính kiểm chứng

Một clip tốt cho UI bug có:

1. Màn hình/tên scenario hoặc mốc START đã kiểm duyệt.
2. Bước thực hiện có thứ tự rõ, không tua qua trigger.
3. Trạng thái trước/sau, bao gồm Empty/Loading/Permission/Account switch nếu liên quan.
4. Mốc thời gian đồng bộ với structured events hoặc subtitle synthetic.
5. Kết thúc có actual symptom đối chiếu expected.
6. Không có thông báo nhạy cảm/ảnh người dùng/định vị cá nhân.
7. Độ dài vừa đủ và lưu chính sách retention hợp lý.

### 29.1. Nếu bug không thể thể hiện trên video

Race DB có thể không kịp hiện UI, memory pressure có thể chỉ có jetsam, ANR có thể mất capture. Không vì thiếu video mà bác bỏ; dùng **assertion output, crash/ANR report, trace và DB before/after**. Không dựng lại fake video rồi ghi nó là “capture của sự kiện gốc”.

### 29.2. Thời điểm bật recorder

Nếu bug biến mất khi bật screen recorder, thử logs nhẹ và controlled gate. Khi gửi bằng chứng, ghi rõ video bật hay tắt trong 20 lượt thử, vì thiết bị bị ảnh hưởng timing/thermal/battery bởi recorder. Điều đó giúp người khác không nhầm kết quả hai thiết lập.

## 30. Case study FieldNotes: sáu nhánh tái hiện độc lập

Mỗi nhánh dùng **fresh synthetic data và môi trường riêng**, không lấy DB state/operation result/permission status từ nhánh trước. Các “kết quả quan sát” trong bảng là **minh họa điều test cần chứng minh**, không phải chạy thực trên máy nào.

| Nhánh | Triệu chứng | Trigger tối thiểu | Oracle | Evidence phù hợp |
| --- | --- | --- | --- | --- |
| **A — Account race** | A note xuất hiện dưới B | GET A pending → login B → response A | No A record in B UI/DB | Event timeline + DB assertion |
| **B — Lost ACK** | Upload note có 2 bản server | Server commit rồi drop HTTP ACK → retry | One logical operation per OP-204 | Client/server requestId + ledger |
| **C — Android permission** | Draft mất sau thu hồi camera | One-time camera grant → OS revoke/terminate | Draft local tồn tại sau relaunch | Permission/lifecycle logs + DB |
| **D — iOS memory** | App biến mất khi xem ảnh lớn | Load nhiều image synthetic trên old iPhone | No uncontrolled OOM/trace of jetsam | Jetsam + Allocations + build |
| **E — UI hang** | Save tap không phản hồi | Large DB query/blocking work on main | UI responsive within team-defined budget | ANR/Hangs + thread trace |
| **F — Migration** | App crash sau update | Install v1 DB → upgrade client v2 | Data preserved or explicit recovery | DB schema/migration test + crash |

### 30.1. Nhánh A — Phát hiện bug dữ liệu giữa hai account

~~~text
Preconditions:
  A has NOTE-204, B has no notes.
  A and B test credentials are synthetic.
  Local B namespace starts empty.
Steps:
  1. Login A.
  2. Start GET F-204; hold response with gate.
  3. Logout A; login B.
  4. Release original A response.
  5. Inspect B UI AND B local DB.
Expected:
  B note list empty; A response discarded.
Failure signal:
  B list or DB contains NOTE-204.
Evidence:
  scenario ID, generation log, synthetic DB assertion,
  short screen capture (optional).
~~~

**Reduction:** camera, GPS, photos, animation, network real timing có thể bỏ; phải giữ **two account scopes + delayed response ordering + commit to store**. Nếu bỏ đổi account, lỗi không xảy ra vì commit A data vào A là đúng.

### 30.2. Nhánh B — Mất ACK không có nghĩa server chưa commit

~~~text
Initial:
  Account=test-A, NOTE-204 revision=17,
  outbox operation=OP-204 pending.
Steps:
  1. Client sends mutation with stable OP-204.
  2. Fake provider commits revision 18.
  3. Provider drops HTTP ACK before client receives.
  4. Client retries same logical OP-204.
Expected:
  Server has one logical edit, revision 18.
  Client persists ACKED only after verified response.
Failure:
  Server creates an unintended second mutation
  or app loses local draft after timeout.
Evidence:
  operationId and attempt requestIds,
  fake backend idempotency ledger,
  local outbox state before/after.
~~~

**Reduction:** không cần camera/real 4G để test idempotency. Có thể viết backend+mobile contract test với fake ACK-loss. **Cần** server-side idempotency contract; nếu backend không hỗ trợ, không tự giả một header `Idempotency-Key` sẽ ngăn duplicate.

### 30.3. Nhánh C — Android permission revoke và process lifecycle

~~~text
Preconditions:
  Physical/AVD Android version supporting one-time
  camera permission, correctly declared manifest permission.
  Local note saved and DB transaction committed.
Steps:
  1. Request camera for user-initiated capture.
  2. Grant one-time access.
  3. Move app away/background under test policy.
  4. Revoke one-time permission according to OS.
  5. Relaunch when OS allows; inspect local note.
Expected:
  No unauthorized camera access.
  Durable text note remains.
  App handles missing camera permission.
Evidence:
  OS permission state, lifecycle events, DB,
  build/API version, no assumption about exact timer.
~~~

**Không giả `adb force-stop` đồng nghĩa OS memory kill**. Nếu app chỉ bị destroy Activity nhưng process còn, chứng cứ chưa bao trùm process death. Nếu test không tạo được OS revoke/kill trên profile đó, ghi `INCONCLUSIVE` cho riêng ca lifecycle, có thể PASS phần UI fallback.

### 30.4. Nhánh D — Jetsam khi xem ảnh trên iPhone

~~~text
Preconditions:
  A synthetic image dataset:
    5 images × 20 MB compressed (illustrative).
  Old supported physical iPhone model, profile build.
Steps:
  1. Open gallery of synthetic photos.
  2. Navigate repeatedly 10 cycles.
  3. Record memory growth and OS termination.
Expected:
  App stays within memory budget/reclaims images.
Observed-if-failure:
  OS kills process under memory pressure.
Evidence:
  Jetsam event, memory traces, allocation pattern,
  image dimensions/formats, device OS/model.
~~~

Compressed file size **không bằng peak decoded memory**: một ảnh 20 MB HEIC/JPEG có thể chiếm nhiều RAM khi decode full resolution. Một Jetsam report cho biết hệ thống thu hồi do áp lực tài nguyên, không nhất thiết có “Thread 0 Crashed”. MRE có thể dùng ảnh tổng hợp cùng dimensions/codec, không dùng ảnh khách hàng.

### 30.5. Nhánh E — Hang/ANR khi bấm Save

~~~text
Precondition:
  5,000 synthetic notes in local DB.
  UI running release-like/profileable build.
Step:
  Tap Save while DB migration/query/sort runs.
Expected:
  User interaction remains responsive according
  to a team-defined frame/interaction budget.
Failure:
  Main thread blocks on synchronous DB operation.
Evidence:
  Android Perfetto/ANR main-thread traces;
  iOS Instruments Hangs/Time Profiler;
  timestamp of tap and UI update.
~~~

**Không tự dùng “không click được trong 1 giây” để gắn nhãn Android ANR.** Đo actual OS ANR/hang diagnostics theo platform, phân biệt user-perceived lag với system-reported ANR. Giảm dataset 5.000→1.000→100 rows và xem threshold, nhưng giữ đúng code path blocking.

### 30.6. Nhánh F — Migration data qua cập nhật ứng dụng

~~~text
Precondition:
  Client v1, database schema v1 with one synthetic note.
  A test build upgrade to v2 with schema v2.
Steps:
  1. Install/start v1, seed NOTE-204, close app.
  2. Install v2 over v1 without uninstall/data wipe.
  3. Start app, trigger migration and read notes.
Expected:
  NOTE-204 preserved, revision/local status correct.
Failure:
  Crash or missing note after upgrade.
Evidence:
  v1/v2 binaries and DB schemas,
  migration test output, crash stack,
  local data before/after.
~~~

Nếu uninstall v1 trước khi install v2, dữ liệu app-private có thể đã mất; test đó **không còn tái hiện migration trên dữ liệu cũ**. Android Room MigrationTestHelper/iOS Core Data/SwiftData migration strategy cần theo schema thực; không suy từ một fresh install v2 pass.

## 31. Giả thuyết phải có phép thử phân biệt

| Giả thuyết | Quan sát ủng hộ | Phép thử bác bỏ/phân biệt |
| --- | --- | --- |
| UI state ghi sai account | UI hiển thị A sau login B | DB B sạch nhưng UI sai → UI-only bug |
| Repository commit sai namespace | DB B có NOTE-204 của A | Capture DB transaction scoped owner |
| Backend trả nhầm note tenant | HTTP response B chứa A note | Backend test scope/401/403; không chỉ parse JSON |
| Lỗi chỉ do mạng chậm | Race tỉ lệ cao khi delay | Giữ ordering bằng gate, bỏ socket |
| Lỗi do Logcat verbose | Chỉ fail khi logs enabled | So controlled runs với/không logs |
| Lỗi release optimizer | Debug pass, release fail | Same inputs, symbols/mapping/compile modes |
| Lỗi migration | Fresh install pass, upgraded install fail | Seed v1 DB rồi install-over v2 |
| Lỗi OEM power saving | Chỉ physical OEM X | So exact app build/OS states trên OEM Y |
| Lỗi server ACK loss | Server có mutation dù client timeout | Backend idempotency ledger/result lookup |
| Jetsam do ảnh | Peak RAM tăng khi ảnh full resolution | Dùng synthetic smaller dimensions, measure |

### 31.1. Đừng chốt root cause bằng tương quan

“Thêm log khiến bug biến mất” có thể do timing thay đổi, không phải logging “chữa” logic. “Bug chỉ thấy sau khi người dùng mở camera” có thể do camera tạo delay, không phải camera mang data sai. Mỗi hypothesis cần **phép can thiệp có kiểm soát và một kết quả dự đoán trước**.

### 31.2. Biên bản quyết định của người điều tra

~~~yaml
hypothesis_id: H-01
claim: "commit uses mutable active account"
prediction:
  buggy_store: "A late response stored under B"
  fixed_store: "B remains empty"
controls:
  - "A response while A active is accepted"
  - "wrong owner response is rejected"
test_mechanism: "controlled response gate"
result: "example only, not executed"
next: "validate transaction scope in real repository"
~~~

Khi test chưa được chạy, giữ `result: example only`; không biến mô hình lý luận thành chứng cứ production. Sau chạy, ghi actual runner logs/build/result và kết quả controls.

## 32. Ma trận 60 ca tái hiện và bằng chứng

Quy ước: **U** = pure/unit/deterministic, **I** = Android/iOS integration, **P** = physical/device, **S** = backend/service tests; một ca có thể cần nhiều nguồn chứng cứ.

| ID | Triệu chứng/cơ chế | Tầng | Bằng chứng tối thiểu |
| --- | --- | --- | --- |
| TC01 | Lỗi chỉ ở Android release | I+P | Exact binary + R8 mapping |
| TC02 | Lỗi chỉ ở TestFlight iOS | I+P | Archive UUID/dSYM + crash |
| TC03 | Java uncaught exception | I | Logcat fatal stack |
| TC04 | Native crash Android | I+P | Tombstone/native symbols |
| TC05 | Android ANR main-thread I/O | I+P | ANR trace + main thread |
| TC06 | Android ANR binder wait | I+P | Thread/binder analysis |
| TC07 | Android force-stop được nhầm OS kill | I | Distinct state/relaunch evidence |
| TC08 | Android process death và DB restore | I+P | Persisted row after relaunch |
| TC09 | Android R8 obfuscated stack | I | Correct mapping/build match |
| TC10 | Android mapping từ build khác | I | UUID/build mismatch rejected |
| TC11 | Android Perfetto frame lag | I+P | Trace + UI event marker |
| TC12 | Android Network Inspector thiếu HTTP | I | Tooling coverage + backend logs |
| TC13 | iOS fatal error crash | I+P | Symbolicated .ips backtrace |
| TC14 | iOS Jetsam/memory pressure | P | Jetsam report + allocations |
| TC15 | iOS watchdog vs exception | P | Termination reason differentiation |
| TC16 | iOS main-thread hang | I+P | Instruments Hangs stack |
| TC17 | iOS hitches khi scroll | I+P | Frame/hitch trace |
| TC18 | iOS dSYM UUID mismatch | I | Symbolication status/build |
| TC19 | iOS scene discard | I | Scene lifecycle + restored UI |
| TC20 | iOS background task không launch đúng giờ | I+P | OS scheduling observation, no SLA |
| TC21 | Log app có requestId nhưng server không | U+S | Trace propagation test |
| TC22 | RequestId là email user | U+S | PII policy failure |
| TC23 | APP/BACKEND wall clocks lệch | U+I | Correlation + elapsed ordering |
| TC24 | Log tràn buffer trước crash | I | Short pre/post window markers |
| TC25 | Token lộ trong HTTP trace | I | Redaction audit |
| TC26 | Note body lộ trong screen recording | I | Synthetic data/redaction review |
| TC27 | Bugreport chứa PII/third-party data | I | Access-controlled filtered export |
| TC28 | Crash report chưa symbolicated | I | Correct dSYM/mapping archive |
| TC29 | DB migration fresh install pass | U+I | Install-over v1→v2 test |
| TC30 | Process kill khi đang lưu local | U+I+P | Transaction commit/durability |
| TC31 | A GET pending, B login, late response | U+I | No A row in B UI/DB |
| TC32 | Same account GET bình thường | U+I | A data accepted (positive control) |
| TC33 | Wrong-owner payload | U+S | Reject and no DB write |
| TC34 | Retry R2 trước response R1 | U+I | Generation guard |
| TC35 | Server commit nhưng ACK mất | U+I+S | Same operationId, one mutation |
| TC36 | POST retry đổi operationId | U+S | Invariant failure caught |
| TC37 | Auth token refresh race | U+I+S | Single-flight scope and no leakage |
| TC38 | Permission camera Android denied | I+P | No sensor access + fallback |
| TC39 | Android one-time revoke | I+P | OS permission + durable draft |
| TC40 | iOS Photos limited/restricted | I+P | Correct capability/fallback |
| TC41 | App crash chỉ khi camera ảnh lớn | I+P | Synthetic images + memory |
| TC42 | GPS sai trong thiết bị thật | I+P | Accuracy and permission metadata |
| TC43 | BLE disconnect khó tái hiện | U+I+P | Peripheral firmware + event trace |
| TC44 | Wi-Fi↔cellular làm upload trùng | I+P+S | Operation ledger + network timeline |
| TC45 | 503 hiển thị “không có notes” | U+I | Error UX vs empty state |
| TC46 | JSON schema mới làm app cũ crash | U+I+S | Provider contract/legacy fixture |
| TC47 | DB conflict revision ghi đè mới bằng cũ | U+I | Revision before/after |
| TC48 | Cursor pagination vòng lặp | U+I | Cursor chain + bound stop |
| TC49 | Local note biến mất sau offline timeout | U+I | DB before/after and UI |
| TC50 | App lag 5.000 local rows | U+I+P | Main thread/heap/frame timings |
| TC51 | Feature flag gây khác biệt | U+I | Flag snapshot paired with build |
| TC52 | Locale/UTC parse khác nhau | U+I | Timezone and instant assertions |
| TC53 | Bug chỉ ở OS minimum supported | I+P | Exact OS/API/deployment |
| TC54 | Bug biến mất khi bật debugger | U+I | Repeated no-debug runs + light markers |
| TC55 | Flake 8/20 lượt | U+I | Seed/setup/failure count |
| TC56 | 0/20 sau khi thay môi trường | U+I | Not reproduced, not “fixed” |
| TC57 | Test leak do static fake/DB state | U+I | Fresh isolated setup |
| TC58 | Fix MRE pass nhưng full scenario fail | U+I+P | Both regression levels |
| TC59 | Artifact SHA-256 bị đổi | I | Recompute/manifest mismatch |
| TC60 | Repro clip chứa user PII | I | Privacy review, block unsafe share |

### 32.1. Ma trận không phải 60 test đều chạy trên mọi thiết bị

Đây là **danh sách tình huống và chứng cứ**, không phải 60 commands đã thực thi. Trên PR, kiểm U + vài I; trên nightly mở I/device matrix; release candidate kiểm P theo rủi ro. **TC25/26/27/31/33/35/49/60** liên quan privacy/data integrity phải được ưu tiên, không bỏ qua vì khó tái hiện.

### 32.2. Một row phải có result riêng

~~~text
TC31  PASS / FAIL_APP / NOT_RUN / INCONCLUSIVE
TC32  PASS / FAIL_APP / NOT_RUN / INCONCLUSIVE
TC60  PASS_PRIVACY_REVIEW / BLOCKED_UNSAFE_EXPORT
~~~

Không gộp tất cả thành “60/60” nếu một số chỉ mới có thiết kế test. `PASS_PRIVACY_REVIEW` là nhãn minh họa riêng cho quy trình kiểm artifact, không phải một kết quả OS test tự sinh ra.

## 33. Triage, ưu tiên và release decision

| Loại vấn đề | Mức độ rủi ro | Quy tắc triage |
| --- | --- | --- |
| Data A lộ sang B | Cực cao | Block release, điều tra security/privacy |
| Note local bị xóa sau timeout | Cao | Block release/data-loss incident |
| Payment/session token log lộ | Cao | Ngừng chia sẻ, revoke/redact theo response process |
| Crash lặp trên phiên bản OS phổ biến | Cao | Phân tích crash cohort, repro theo build |
| ANR làm app không đáp ứng | Cao | Main thread and release-impact gating |
| Camera không hoạt động một model | Tùy feature/customer tier | Physical model-specific repro |
| Một icon lệch vài pixel | Thường thấp hơn | UI regression, tính theo UX priority |
| Flaky test infrastructure | Tùy độ phủ bị ảnh hưởng | Quarantine có owner và hạn, không che critical |
| Cannot reproduce | Chưa kết luận | Thu thiếu thông tin có chọn lọc, không đóng tùy tiện |

### 33.1. Trạng thái báo cáo có ý nghĩa

- **REPORTED:** Có symptom, chưa kiểm môi trường.
- **REPRODUCED:** Đã thấy hiện tượng theo steps + build/profile đã ghi.
- **MINIMIZED:** Có test nhỏ hơn giữ nguyên failure oracle.
- **ROOT_CAUSE_CONFIRMED:** Hypothesis được control/experiment hỗ trợ.
- **FIX_IMPLEMENTED:** Code thay đổi, chưa đồng nghĩa verification.
- **FIX_VERIFIED:** MRE trước/sau, positive/negative controls và full scenario đều pass trong phạm vi ghi rõ.
- **NOT_REPRODUCED_YET:** Chưa thấy trong thử nghiệm đã liệt kê.
- **INCONCLUSIVE:** Test setup/capability/bằng chứng chưa đủ để phán định.
- **INFRA_FAILURE:** Tool/device/test lab không đủ điều kiện, chưa kết luận app.
- **BLOCKED_PRIVACY:** Evidence không được chia sẻ do chứa dữ liệu nhạy cảm.

Đừng đổi `NOT_REPRODUCED_YET` thành `FIX_VERIFIED` sau 0/20 lượt trên thiết bị khác. Và đừng dùng số lượng comment “tôi cũng thấy” như bằng chứng root cause nếu không có common build/steps.

### 33.2. Proof of fix: hai chiều

Một fix đáng tin cậy phải cho thấy **failure không còn** trong cùng điều kiện, và **hành vi hợp lệ vẫn hoạt động**. Ví dụ chặn mọi response sẽ bảo vệ B khỏi A nhưng cũng khiến A không tải được note; positive control phải fail và chặn merge. Khi thay chính sách OS/background, phải giữ fallback user journey và accessibility, không chỉ biến crash thành màn hình trống.

### 33.3. Báo cáo điều tra nên ngắn hơn gói bằng chứng

Một issue summary 1 trang dẫn đến evidence index; người đọc không phải mở 50 MB traces để biết expected/actual. Detailed logs/trace có thể chỉ mở khi cần và đúng quyền. **Bằng chứng an toàn + có thể điều hướng** quan trọng hơn tổng dung lượng.

## 34. Anti-patterns khi tái hiện và ghi bằng chứng

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “App crash ngẫu nhiên” không ghi steps | Không ai biết cần thử gì | Precondition, steps, oracle |
| Chỉ ghi Actual mà không có Expected | Không rõ đây là bug hay feature | Hợp đồng hành vi rõ |
| Chỉ nói “iPhone của tôi” | Không biết model/OS/build | Environment fingerprint |
| Không phân biệt build Debug/Release | Khó tìm optimizer/signing bug | Exact binary/distribution |
| Không giữ data fixture | Mỗi lần thử khác nhau | Synthetic seed + reset |
| Dùng account production để tái hiện | PII/credential exposure | Synthetic test accounts |
| Đòi full device backup ngay từ đầu | Thu dữ liệu quá mức | Safe targeted evidence |
| Bật mọi profiler cùng lúc | Observer effect/overhead | Trace tăng dần |
| Chỉ gửi screenshot cuối | Thiếu thứ tự trigger | Timeline/clip/events |
| Ghi log mọi network body | Lộ token/notes/GPS | Metadata, redaction, fake payload |
| Dùng requestId là email người dùng | Tracking/PII | Opaque ephemeral correlation |
| Dùng operationId mới mỗi retry | Duplicate mutations | Durable idempotency |
| Chỉ nhìn HTTP 200 | Không thấy DB/write logic | Full request→map→commit chain |
| Bị crash không có stack symbolized | Khó phân tích source | Archive R8 mapping/dSYM |
| R8 mapping của build khác | Sai class/line hoặc không decode | Build artifact matching |
| Không ghi dSYM UUID iOS | Xcode chỉ partial symbols | Match binary UUID |
| Gọi Jetsam là “exception crash” | Tìm nhầm code path | Memory report/termination |
| Gọi mọi UI lag là ANR | Triệu chứng OS bị gán sai | Observe real ANR/Hangs |
| Dùng `adb force-stop` để giả mọi process death | Khác OS stopped state | Separate cases |
| Chỉ test trên emulator để phủ định lỗi OEM | Sai hardware fidelity | Physical profile |
| Bỏ khỏi MRE điều kiện concurrency | Lỗi biến mất vì thay cơ chế | Keep ordering/gate |
| Đổi 5 biến cùng một lúc | Không biết biến nào quyết định | One-variable experiments |
| Chỉ chạy 1 lượt và nói “always” | Overgeneralization | Count N trials + context |
| 0/20 gọi “fixed” dù chưa có patch | False confidence | NOT_REPRODUCED_YET |
| 8/20 gọi 40% người dùng gặp bug | Nhầm sample với population | “8/20 trong test setup” |
| Dùng `Thread.sleep` giả race | Timing flaky | Latch/continuation |
| Test bug assert hành vi sai rồi báo green release | Regression gate sai oracle | Fixed test expects invariant |
| Chặn mọi response để hết leak | App không tải được dữ liệu | Positive control |
| Guard ở UI nhưng DB vẫn commit sai | Rò dữ liệu ẩn | Transaction-level scope |
| Không kiểm clean install vs upgrade | Bỏ mất migration failures | Install-over test v1→v2 |
| JSON malformed được coi empty list | Mất/ẩn local data | Classified error; keep cache |
| Chỉ nhìn token refresh stack | Bỏ cross-account race | Session generation correlation |
| Chỉ dùng wall clock ghép multi-device | Clock skew tạo nhân quả giả | Request IDs + elapsed |
| Không đánh dấu start/end capture | Log khổng lồ, khó tìm | Short time window/event |
| Dán raw bugreport lên public issue | Lộ device/system data | Review/redact/access controlled |
| Blur một frame đầu của video | Những frame sau vẫn có PII | Review full recording |
| Hash artifact rồi cho rằng “chắc là thật” | Integrity ≠ authenticity | Provenance + review |
| Không ghi thiết bị/profiler bật khi đo | Performance không so sánh được | Measurement protocol |
| Thấy lỗi biến mất sau debugger attach | Heisenbug chưa xử lý | Light event markers + no-debug reruns |
| Chỉ giữ MRE, xóa full repro | Có thể không bắt integration | Keep original case & reduced test |
| Report tất cả PASS khi một ca NOT_RUN | Sai coverage | Separate result categories |
| Một security/data-loss test fail vẫn release | Hậu quả nghiêm trọng | Severity-based gate |
| Không có owner của evidence | Không ai follow-up | Explicit triage owner/TTL |
| Không kiểm evidence trước khi upload cloud | Lộ dữ liệu ngoài phạm vi | Pre-export review/ACL |
| Đánh giá UI screenshot thay A11y behavior | Accessibility regressions | Semantic tests + device QA |

### 34.1. “Tái hiện ngắn” không đồng nghĩa “đủ”

Nếu bug chỉ xảy ra khi user đồng bộ 2 ngày offline rồi đổi account, một unit model bỏ mất durable outbox/transaction sẽ không thể thay hoàn toàn original reproduction. MRE ngắn **để cô lập nguyên nhân**, còn full scenario **để xác nhận bản sửa không phá hệ thống**.

### 34.2. “Nhiều bằng chứng” không đồng nghĩa “bằng chứng tốt”

Dán 2.000 dòng log và một clip 20 phút không phân đoạn thường kém một bảng 5 bước, requestId an toàn, 12 dòng event log và một DB assertion đúng oracle. **Đo lường chất lượng evidence bằng khả năng kiểm chứng, không phải số MB.**

## 35. Bài tập thực hành A–Z

Tất cả câu hỏi dùng FieldNotes giả định ở mục 6 và những nhánh độc lập ở mục 30, trừ khi câu hỏi tự ghi setup khác. Không có logs/tests nào được thực thi bởi bài học. Với mỗi đáp án, nêu **MRE, expected/actual, chứng cứ tối thiểu và giới hạn kết luận** khi thích hợp.

### Bài A — Báo lỗi mơ hồ

Một người báo “ứng dụng đôi lúc mất note”. Viết ba câu hỏi/quan sát đầu tiên giúp phân biệt mất UI, mất local DB và chưa sync server. Không yêu cầu backup dữ liệu người dùng thật.

### Bài B — Expected vs actual

User B thấy NOTE-204 của A. Viết expected, actual, impact/severity và phép thử oracle ở UI **và** repository.

### Bài C — Thu nhỏ một bug

Full flow có login, camera capture, GPS, upload, đổi tài khoản, 20 notes. Bạn nghi stale GET response. Giảm xuống MRE với số account/note/request tối thiểu nhưng giữ điều kiện kích hoạt.

### Bài D — Delta debugging có biến gây nhiễu

Khi bỏ bước chụp ảnh thì bug biến mất. Có thể kết luận camera SDK tạo data leak không? Nêu một phép thử thay bước chụp bằng delay điều khiển để phân biệt.

### Bài E — Đồng hồ và correlation

App log `09:30:02`, backend log `09:30:00` cho cùng requestId. Có thể kết luận server trả response trước khi app gửi request? Bạn cần loại thời gian/bằng chứng nào?

### Bài F — Kotlin race test

Viết ba bước chính dùng `CompletableDeferred` khiến A response về sau login B mà không dùng `sleep`. Tại sao cần `runCurrent()`/condition chờ gate pending?

### Bài G — Regression oracle

Test `BuggyNotesStore` ở mục 22 PASS khi thấy NOTE-204 trong cache B. Có được đưa test đó vào release gate như bằng chứng “không leak” không? Cần assert gì ở bản sửa?

### Bài H — Positive control

Sau khi thêm guard, mọi request bị drop. Security regression test B empty pass. Hãy nêu một positive control giúp phát hiện fix giả này.

### Bài I — Swift actor continuation

`ResponseGate` giữ request A pending. Vì sao test phải đợi `waitUntilFetchIsPending()` rồi mới `release`? Nếu release trước, test harness có thể mắc lỗi nào?

### Bài J — Mutable state và transaction

UI generation guard chặn A note không xuất hiện ở B, nhưng DB B đã bị ghi. Bản sửa có đạt không? Ranh giới nào phải có guard?

### Bài K — Android Logcat

Muốn tìm `FieldNotesDiag` và log lỗi của package, nên dùng filter gì trong Android Studio? Vì sao không dùng nguyên cú pháp đó trong `adb logcat`?

### Bài L — Android bugreport

Một lỗi parse JSON có fixture cố định dễ tái hiện. Có cần gửi full `adb bugreport.zip` cho developer không? Nêu chứng cứ rẻ/ít nhạy cảm hơn.

### Bài M — Android ANR

User thấy app đứng khi bấm Save. Logcat không có `FATAL EXCEPTION`. Có đủ để loại trừ ANR không? Bạn sẽ thu gì?

### Bài N — Android process death

Test dùng `adb shell am force-stop` rồi worker không chạy lại ngay. Điều này có chứng minh WorkManager lỗi khi OS kill process do thiếu RAM không?

### Bài O — Android R8 mapping

Một stack Release có class `a.b.c`. Có hai `mapping.txt` của hai lần build cùng versionName. Dùng file nào và phải lưu metadata gì?

### Bài P — iOS .ips và dSYM

Crash report có binary UUID X, nhưng dSYM archive có UUID Y. Có thể symbolicate chính xác app stack không? Nên làm gì?

### Bài Q — iOS Jetsam vs crash

iPhone đóng app khi tải ảnh lớn; không có `Thread 0 Crashed`. Có thể là Jetsam không? Cần báo cáo nào và phép đo gì?

### Bài R — iOS Hangs

Một UI bị đơ 1,2 giây trong khi mở ảnh. Nên thu Hangs/Time Profiler hay chỉ chờ crash report? Cần quan sát main thread ra sao?

### Bài S — OSLog privacy

Developer muốn đặt `privacy:.public` cho email và note body để dễ đọc. Tại sao đây là rủi ro? Có cách thay thế nào vẫn liên kết sự kiện?

### Bài T — Idempotency vs requestId

POST của OP-204 timeout sau khi server commit, retry. requestId của attempt hai nên giống hay khác attempt một? operationId nên thế nào?

### Bài U — Video chứng cứ

Một clip đã blur email ở frame đầu nhưng hiện notification chứa số điện thoại ở frame thứ 130. Đã an toàn để chia sẻ chưa? Quy trình đúng?

### Bài V — SHA-256

Một bundle có `manifest.sha256`. Hash chứng minh điều gì và không chứng minh điều gì về việc log/video có phải sự kiện thật?

### Bài W — Tần suất

Test race 8/20 lần trong emulator, 0/20 lần trên iPhone vật lý. Có thể nói bug chỉ xảy ra trên Android với 40% người dùng không? Vì sao?

### Bài X — Kết quả chưa tái hiện

Đội chạy 20 lượt với điều kiện khác lần báo đầu, không thấy lỗi, chưa có patch. Status chính xác là gì? Viết một câu báo cáo.

### Bài Y — Tính release gate

Ma trận có 60 cases, 59 PASS và TC31 FAIL_APP (A note vào B DB). Tỷ lệ PASS bao nhiêu phần trăm và có release được không?

### Bài Z — Kế hoạch MRE đầy đủ

Hãy thiết kế một issue FieldNotes: report “note local mất sau offline save và process termination”. Nêu 6 phần: preconditions, trigger, steps, oracle UI+DB, artifacts an toàn, regression sau fix. Phân biệt OS kill, force-stop và process tự crash.

## 36. Đáp án tự đối chiếu A–Z

<details>
<summary>Mở đáp án gợi ý và tiêu chí chấm</summary>

- **A:** Hỏi (1) note mất khỏi UI hay DB? (2) đã “Đã lưu trên máy” hay chỉ “Đang chờ”? (3) mất khi đổi account/relaunch/offline hay sau sync? Thu app build/OS và synthetic reproduction; không yêu cầu raw backup người thật.
- **B:** Expected: B chỉ thấy note của B. Actual: B thấy NOTE-204 của A. Impact: cross-account privacy breach, **release blocker**. Oracle: UI B không chứa note A **và** DB partition B không có NOTE-204.
- **C:** Hai synthetic accounts A/B, một note NOTE-204 thuộc A, một GET response pending, logout/login và release response; kiểm DB/UI B. Bỏ camera/GPS/other notes; giữ ordering và ownership.
- **D:** Không kết luận. Camera có thể chỉ tạo latency. Dùng controlled delay giống thời gian chụp nhưng không mở SDK, giữ A/B ordering; nếu leak vẫn xảy ra, SDK camera không cần cho race model.
- **E:** Không; wall clocks có thể lệch. Ghép requestId/correlation trace, dùng monotonic elapsed trong từng process, ghi timestamp UTC/offset và kiểm clock synchronization khi cần.
- **F:** Tạo gate, launch request A rồi `runCurrent()`/wait until pending; login B; complete gate với note A; await job và assert no B contamination. Không dùng sleep vì không bảo đảm callback đã ở trạng thái pending.
- **G:** Không. Test ở mục 22 cố ý xác nhận lỗi tồn tại. Regression đúng phải `assertTrue(store.cached("test-B").isEmpty())` với fixed store, và ideally DB integration assertion.
- **H:** Khi A vẫn active, GET A trả NOTE-204 và phải lưu/hiển thị NOTE-204 đúng partition A. Nếu bị drop hết, positive control fail.
- **I:** Để biết continuation đã tồn tại và có thể resume. Nếu release quá sớm, một gate không có bộ đệm có thể bỏ tín hiệu, khiến `fetch()` đợi mãi; test harness mục 24 dùng handshake để tránh race setup.
- **J:** Chưa đạt. Guard phải ở repository/storage transaction boundary theo accountScope/sessionGeneration; UI guard chỉ ngăn hiển thị nhưng không bảo vệ dữ liệu đã ghi.
- **K:** Trong Android Studio Logcat dùng `package:com.example.fieldnotes tag:FieldNotesDiag` hoặc query kết hợp `level:ERROR`. `adb logcat` dùng filter-spec `FieldNotesDiag:D '*:S'`, cú pháp khác ô query IDE.
- **L:** Không. Dùng exact JSON fixture/mapper stacktrace/HTTP status và app logs trong cửa sổ ngắn; bugreport toàn thiết bị quá mức và có rủi ro thông tin.
- **M:** Không. ANR thường không có `FATAL EXCEPTION`. Thu ANR traces/main thread/binder/lock context và Perfetto nếu tái hiện được; ghi app/device/build và thao tác Save.
- **N:** Không. Force-stop là package stopped state, khác OS memory pressure termination. Test riêng process death + durable DB/relaunch và user force-stop/manual reopen.
- **O:** Dùng `mapping.txt` của **chính release binary gây crash**, không chọn theo versionName đơn thuần. Lưu variant, commit/build ID/AAB artifact và mapping archive; retrace đúng bản.
- **P:** Không thể symbolicate đầy đủ đúng app stack bằng dSYM khác UUID. Lấy archive/dSYM khớp UUID của binary report; nếu thiếu, ghi giới hạn và thu additional context, không đoán source lines.
- **Q:** Có thể. Thu Jetsam event report, memory pressure và Allocations/Memory Graph trên iPhone tier tương ứng. Không cần cố tìm crashed thread nếu OS kill do memory.
- **R:** Hangs/Time Profiler để xem main thread busy vs blocked; video/input timestamp bổ sung. Crash report không bắt buộc với một hang không kết thúc process.
- **S:** Log email/note body public có thể lộ PII/secrets qua device logs/crash artifacts. Dùng event category, build, generation, ephemeral correlation ID với privacy/redaction, synthetic data và ACL/TTL.
- **T:** Mỗi attempt có thể có **requestId khác**; cùng logical operation giữ **OP-204/idempotency key** khi backend support, để tránh double commit.
- **U:** Chưa an toàn. Review mọi frame/audio/notification/thumbnail, crop/blur đúng, dùng account/device synthetic và kênh chia sẻ có access control; nếu không clean được thì không gửi raw clip.
- **V:** Hash giúp kiểm file không thay so với manifest được bảo vệ, nhưng không chứng minh capture có thật hoặc nội dung đúng. Cần nguồn thu, timestamp, tools, review và chain-of-custody.
- **W:** Không. 8/20 = 40% trong *mẫu emulator setup*; 0/20 iPhone chưa loại trừ vì OS/variant/trigger khác. Cần larger/stratified tests, điều kiện chung và original user cohort evidence.
- **X:** `NOT_REPRODUCED_YET`. “Trong 20 lượt với build X, device Y và fixture Z, không quan sát lỗi; chưa thay code, chưa thử original conditions.”
- **Y:** 59/60 ≈ **98,33%** nhưng **không release** do TC31 là cross-account privacy breach. Tỉ lệ pass không thay severity release gate.
- **Z:** Ví dụ: preconditions synthetic note đã commit local, OS/version/build và DB schema; trigger app process terminated khi pending sync; steps save→verify local→simulate proper OS process death→relaunch; oracle note/UI+DB còn và outbox ID bền; artifacts filtered lifecycle logs, DB test assertions, OS report nếu cần; regression deterministic repository+instrumented process recreation+physical smoke. Tách force-stop và crash thành các test khác với semantics riêng.

</details>

### 36.1. Rubric đánh giá lời giải

Một đáp án tốt có **mệnh đề cần chứng minh**, **đúng điều kiện kích hoạt**, **một thứ bị giảm bỏ mà không mất lỗi**, **một oracle fail/pass rõ**, **loại bằng chứng và metadata đủ tái hiện** và **giới hạn kết luận**. Với dữ liệu account/permission, phải nêu yếu tố privacy/data integrity. Bài tập dựa trên fixtures minh họa không phải bằng chứng thử nghiệm đã chạy.

## 37. Checklist trước khi chuyển một lỗi cho người sửa

**Mô tả báo lỗi**

- [ ] Có tiêu đề chỉ rõ symptom, platform và hành động gây lỗi.
- [ ] Expected và Actual viết tách biệt, có oracle đo được.
- [ ] Có severity, impact, owner và tình trạng triage.
- [ ] Ghi app version/build variant, platform OS, model/profile, feature flags liên quan.
- [ ] Phân biệt fresh install, install-over upgrade, restored data.
- [ ] Có synthetic fixture hoặc script seed có thể reset.
- [ ] Có preconditions (DB, account, permissions, network, clock) rõ ràng.
- [ ] Steps đánh số có chờ theo condition, không `sleep` vô nghĩa.
- [ ] Có ít nhất một positive control và một negative/control experiment.
- [ ] Có kết quả lặp lại dưới dạng `N_fail/N_runs`, không tuyên bố population rate.
- [ ] Nếu chưa repro, ghi `NOT_REPRODUCED_YET` và scope đã thử.
- [ ] Không kết luận root cause khi mới có symptom.

**Tối giản và phân biệt cơ chế**

- [ ] Đã thử bỏ thao tác, dữ liệu và components không cần thiết.
- [ ] Sau mỗi lần giảm, failure oracle vẫn được kiểm; không chỉ “app không crash”.
- [ ] Chỉ thay một biến mỗi experiment hoặc có ma trận rõ khi nhiều biến.
- [ ] Không xóa concurrency/timing nếu race là trigger.
- [ ] Không xóa durable storage khi bug liên quan process death.
- [ ] Không lấy simulator timing thay physical hardware profile khi vấn đề nhiệt/camera.
- [ ] Đã lưu original full repro để kiểm sau khi fix.
- [ ] Regression test phải kỳ vọng hành vi an toàn, không assert bug occurrence là PASS.
- [ ] Positive control chứng minh logic hợp lệ vẫn làm việc sau fix.
- [ ] Có căn cứ kết luận hypothesis qua contrast case, không chỉ tương quan.

**Android**

- [ ] Filter Android Studio Logcat và `adb logcat` không bị nhầm cú pháp.
- [ ] Logs trong cửa sổ ngắn có requestId/operationId an toàn.
- [ ] Crash stacktrace có build/variant và R8 mapping đúng artifact.
- [ ] Nếu native crash, có tombstone/symbols thích hợp.
- [ ] Nếu ANR, có main thread/lock/binder evidence; không chỉ tìm FATAL EXCEPTION.
- [ ] Khi cần Perfetto, capture đúng vùng và ghi profiler overhead.
- [ ] Không chia sẻ raw bugreport mà chưa review/redact.
- [ ] Network Inspector được dùng trong phạm vi library/runtime được hỗ trợ.
- [ ] Process death, force-stop, Activity recreate là test cases riêng.
- [ ] Permission revoke/background scheduling được kiểm trên OS có capability.
- [ ] Room/SQLite migration install-over có fixtures v1→vN khi liên quan.
- [ ] Android OEM-specific behavior có physical repro hoặc rõ giới hạn.

**iOS**

- [ ] Ghi build/archive, bundle ID, distribution channel, OS/device profile.
- [ ] Crash `.ips`/`.crash` có đúng dSYM/UUID khi symbolication.
- [ ] Không coi Jetsam/watchdog như exception stack bình thường.
- [ ] Có Device Hub/Console logs hoặc Organizer results phù hợp hiện tượng.
- [ ] Hangs/Time Profiler có main runloop busy/blocked evidence khi UI treo.
- [ ] MetricKit/Organizer được hiểu là aggregate/async diagnostics, không live stream.
- [ ] OSLog có privacy annotations cho dữ liệu động.
- [ ] Không bật `.public` cho email/note body để dễ đọc.
- [ ] Test actor/continuation gate có release/cleanup, không để continuation treo.
- [ ] iOS Keychain/Data Protection/first unlock được giữ trong MRE nếu liên quan.
- [ ] Physical iPhone được dùng cho camera/sensor/memory/energy khi cần.

**Network, offline và bảo mật**

- [ ] requestId/traceId khác operationId/idempotency ID được phân biệt.
- [ ] Timeline app/server ghép qua correlation, không chỉ wall-clock.
- [ ] Không log Authorization/cookie/push token/signed URL.
- [ ] Lỗi HTTP được phân biệt 401/403/409/429/5xx, malformed JSON và timeout.
- [ ] Nếu server đã commit nhưng ACK mất, retry không nhân đôi logical mutation.
- [ ] Dữ liệu offline đã persist được kiểm trước/sau process restart.
- [ ] Response A không thể ghi vào B namespace; có DB integration assertion.
- [ ] UI không gán Empty khi network/server/schema fail.
- [ ] Không dùng production user accounts/notes/photos/location làm fixtures.
- [ ] Security/data-loss bug được đánh release blocker dù tỉ lệ test pass cao.

**Bằng chứng và quyền riêng tư**

- [ ] Mỗi artifact có `scenarioId`/build/source/time window và lời giải thích.
- [ ] Video kiểm đủ mọi frames/audio; không chỉ blur thumbnail.
- [ ] Logs/stack/trace đã được kiểm/redact URLs, paths, IDs, query/token/PII.
- [ ] Có evidence index chỉ ra artifact nào chứng minh mệnh đề nào.
- [ ] Chỉ thu traces/bugreports lớn khi đúng nhu cầu chẩn đoán.
- [ ] Hash thực chỉ được tính từ artifact thật và lưu manifest an toàn.
- [ ] ACL/retention/consent phù hợp chính sách trước khi upload/chia sẻ.
- [ ] Evidence của người dùng thật được tách khỏi issue công khai.
- [ ] Không dùng bằng chứng mô phỏng tự viết như thể capture production.
- [ ] Known limitations/observer effects (debugger/recorder/profiler) được ghi.

**Xác minh và đóng lỗi**

- [ ] Regression test tái hiện được lỗi trước patch (hoặc có bằng chứng original repro).
- [ ] Regression test pass sau patch với same condition và positive controls.
- [ ] Full user journey/original reproduction được chạy lại trong phạm vi phù hợp.
- [ ] Với release-only bug, đã chạy release-like/signing/symbols checks.
- [ ] Có test trên thiết bị thật nếu hardware/OS conditions là cơ chế cốt lõi.
- [ ] Report phân biệt REPRODUCED, FIX_VERIFIED, NOT_REPRODUCED_YET, INCONCLUSIVE.
- [ ] Không đổi `NOT_RUN`/`INFRA_FAILURE` thành PASS.
- [ ] Có owner/issue link/PR reference và post-release monitoring khi cần.
- [ ] Bằng chứng fix không chứa PII và không tiết lộ root secret.
- [ ] Đã ghi điều kiện nào vẫn chưa được chứng minh.

## 38. Runbook xử lý sự cố theo loại tín hiệu

### 38.1. Crash xảy ra hàng loạt sau release

1. Xác định affected version/OS/model, mới tăng từ build nào.
2. Đánh giá severity: mất dữ liệu, PII, login/checkout hay UI cosmetic.
3. Thu crash reports có symbol đúng: Android R8 mapping, iOS dSYM UUID.
4. Tìm lỗi trong stack, kết hợp safe events trước crash.
5. Tạo synthetic fixture tương đương và MRE theo build/OS được ảnh hưởng.
6. Kiểm setup Debug/release-like; nếu chỉ Release fail, giữ optimizer/signing configuration.
7. Fix + regression + rollout có giám sát; rollback/feature flag nếu cần.
8. Báo cáo rõ bugs chưa tái hiện, không suy từ việc không thấy crash trong một profile.

### 38.2. Lỗi dữ liệu “thỉnh thoảng xảy ra”

1. Kiểm account/session/revision/cursor/operation ID; thu safe event timeline.
2. Xác định actual DB vs UI cache; giảm source data thành một–hai synthetic records.
3. Nếu nghi race, dùng controlled gate để đặt thứ tự thay vì `sleep`.
4. Chạy 20 lượt cùng seed, ghi fail count và elapsed/config.
5. Phân biệt provider 200 đúng mà repo commit sai và provider trả sai owner.
6. Fix transaction boundary, thêm tests kiểm invalidation/positive controls.
7. Kiểm process death/lost ACK/offline cache trên đúng tầng.
8. Không chia sẻ raw user database để “chứng minh đã mất dữ liệu”.

### 38.3. Hang/ANR/jank trên thiết bị đời cũ

1. Ghi model/OS/app build/feature và thao tác chính xác.
2. Pin dataset synthetic size, image dimensions, network/power conditions.
3. Repro bằng optimized/profileable build trên physical device.
4. Android: Perfetto/ANR traces, main thread/CPU/memory; iOS: Instruments Hangs/Hitches, Jetsam khi app bị kill.
5. Xác định bị CPU busy, blocked lock, binder/I/O, memory pressure hay render phases.
6. Thay một bottleneck tại một thời điểm, đo lại cùng test protocol nhiều lượt.
7. Không công bố threshold dựa trên emulator/Simulator host thay thiết bị thật.
8. Tạo baseline/variance report và theo dõi device cohorts sau rollout.

### 38.4. Quyền truy cập, sensor và background

1. Ghi quyền hiện tại bằng OS API, app foreground/background và device policy.
2. Phân biệt notDetermined/denied/restricted/limited/one-time và quyền chính xác/gần đúng nếu applicable.
3. Dùng fake permission adapter test UI fallback trước.
4. Dùng OS integration cho actual permission callback; physical test hardware/OS restrictions.
5. Với background worker, ghi schedule/constraints/actual opportunity, không assert exact-time SLA OS không cam kết.
6. Nếu process bị kill/revoke, kiểm local note/outbox vẫn bền.
7. Không yêu cầu user cấp rộng hơn nhu cầu chỉ để cho test pass.
8. Báo giới hạn khi simulated environment không tái hiện được radio/OEM behavior.

## 39. Tổng kết

- **MRE là một công cụ kiểm chứng**, không phải một đoạn code thật ngắn bằng mọi giá. Giữ lại điều kiện gây lỗi, hành vi cần bảo vệ và oracle rõ.
- **Tách symptom, expected/actual, hypothesis, root cause và proof of fix** để tránh kết luận từ phỏng đoán.
- **Thực nghiệm từng biến và có controls** giúp xác định account switch, latency, DB transaction, permission hay build variant nào thực sự cần cho lỗi.
- **Deterministic gates** ở Kotlin/Swift làm race tái hiện được mà không lệ thuộc `sleep` hoặc tốc độ máy.
- **Android** dùng Logcat/bugreport/ANR/Perfetto/Network Inspector đúng loại; release crash phải có **R8 mapping trùng artifact**.
- **iOS** dùng crash `.ips`/dSYM, Console/Device Hub, Jetsam report, Instruments Hangs và MetricKit/Organizer phù hợp; không gọi mọi OS kill là exception.
- **Timeline nối app và server** cần request/trace ID, operation ID, session generation và clock semantics rõ; không ghép hai wall clocks lệch rồi đoán nhân quả.
- **Bằng chứng có mục đích**: clip cho user journey, structured logs cho thứ tự sự kiện, DB assertions cho dữ liệu, traces cho hiệu năng, crash symbols cho mã.
- **Privacy nằm trong quy trình debug**, không phải việc làm sau: synthetic data, không log token/note body/GPS, kiểm/redact video/log, ACL/retention và kênh chia sẻ an toàn.
- **8/20 và 0/20 là kết quả của một test setup cụ thể**, không đủ để kết luận xác suất production hay một fix không còn bug.
- **Test “bug xảy ra” có thể hữu ích cho chẩn đoán**, nhưng release regression phải assert **hành vi an toàn**, cộng positive controls và original full repro.
- **Trạng thái báo cáo phải trung thực:** REPRODUCED, NOT_REPRODUCED_YET, INCONCLUSIVE hay FIX_VERIFIED có tiêu chí khác nhau.
- **Data loss, cross-account leaks và logs chứa secrets** là release blockers theo mức rủi ro, dù rất nhiều tests khác pass.

Với FieldNotes, kết quả tốt nhất không phải “một người đã tìm được bug trên máy mình”, mà là **một người khác có thể dựng cùng synthetic fixture, thực thi các bước ngắn, chứng minh lỗi bằng oracle UI/DB hoặc trace, áp dụng fix và xác minh lỗi không quay lại — mà không cần truy cập bất kỳ dữ liệu riêng tư nào của người báo lỗi**.

## Tài liệu tham khảo chính thức

- Android Developers — [View logs with Logcat](https://developer.android.com/studio/debug/logcat).
- Android Developers — [Capture and read bug reports](https://developer.android.com/studio/debug/bug-report).
- Android Developers — [Debug your app](https://developer.android.com/studio/debug).
- Android Developers — [Android Debug Bridge (adb)](https://developer.android.com/tools/adb).
- Android Developers — [Android vitals: ANRs](https://developer.android.com/games/optimize/vitals/anr).
- Android Developers — [Android vitals: crashes](https://developer.android.com/topic/performance/vitals/crash).
- Android Developers — [Overview of system tracing](https://developer.android.com/topic/performance/tracing).
- Android Developers — [Capture a system trace on a device](https://developer.android.com/topic/performance/tracing/on-device).
- Android Developers — [Perfetto](https://perfetto.dev/docs/).
- Android Developers — [Inspect network traffic with Network Inspector](https://developer.android.com/studio/debug/network-profiler).
- Android Developers — [Troubleshoot app optimization and R8](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization).
- Android Developers — [Local unit testing](https://developer.android.com/training/testing/local-tests).
- Android Developers — [Instrumented tests](https://developer.android.com/training/testing/instrumented-tests).
- Android Developers — [Application fundamentals](https://developer.android.com/guide/components/fundamentals).
- Android Developers — [Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
- Android Developers — [Request app permissions](https://developer.android.com/training/permissions/requesting).
- Android Developers — [Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby).
- Android Developers — [WorkManager integration testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions).
- Android Developers — [Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).
- Android Developers — [Android Keystore system](https://developer.android.com/privacy-and-security/keystore).
- Kotlin — [Coroutines testing](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/).
- Kotlin — [Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html).
- Kotlin — [Shared mutable state and concurrency](https://kotlinlang.org/docs/shared-mutable-state-and-concurrency.html).
- OkHttp — [MockWebServer](https://github.com/square/okhttp/tree/master/mockwebserver).
- Apple Developer — [Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs).
- Apple Developer — [Adding identifiable symbol names to a crash report](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report/).
- Apple Developer — [Analyzing a crash report](https://developer.apple.com/documentation/xcode/analyzing-a-crash-report).
- Apple Developer — [Understanding hangs in your app](https://developer.apple.com/documentation/xcode/understanding-hangs-in-your-app).
- Apple Developer — [Improving app responsiveness](https://developer.apple.com/documentation/xcode/improving-app-responsiveness).
- Apple Developer — [Getting started with hang analysis](https://developer.apple.com/tutorials/instruments/getting-started-with-hang-analysis).
- Apple Developer — [Analyzing responsiveness issues in your shipping app](https://developer.apple.com/documentation/xcode/analyzing-responsiveness-issues-in-your-shipping-app).
- Apple Developer — [Performance and metrics](https://developer.apple.com/documentation/xcode/performance-and-metrics).
- Apple Developer — [Diagnosing performance issues early](https://developer.apple.com/documentation/xcode/diagnosing-performance-issues-early).
- Apple Developer — [MetricKit](https://developer.apple.com/documentation/metrickit).
- Apple Developer — [Generating log messages from your code](https://developer.apple.com/documentation/os/generating-log-messages-from-your-code).
- Apple Developer — [OSLogPrivacy](https://developer.apple.com/documentation/os/oslogprivacy).
- Apple Developer — [Logger](https://developer.apple.com/documentation/os/logger).
- Apple Developer — [Device Hub](https://developer.apple.com/documentation/xcode/device-hub/).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [Swift Concurrency](https://developer.apple.com/documentation/swift/concurrency).
- Apple Developer — [URLSession](https://developer.apple.com/documentation/foundation/urlsession).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [File protection types](https://developer.apple.com/documentation/foundation/fileprotectiontype).
- IETF RFC Editor — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
- IETF RFC Editor — [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457).
- IETF RFC Editor — [RFC 3339: Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
- OWASP — [Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
