# Phân biệt lỗi mã ứng dụng, SDK, dữ liệu và khác biệt thiết bị

## Mục tiêu học tập

Trong học phần **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK native, vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền — gỡ lỗi không chỉ là nhìn một dòng exception rồi sửa nơi bị crash. Triệu chứng có thể bắt nguồn từ **mã ứng dụng**, **SDK/thư viện**, **dữ liệu và trạng thái**, **hệ điều hành/thiết bị**, hoặc tương tác của nhiều nhóm. Người học sẽ:

1. Phân biệt **triệu chứng, điều kiện kích hoạt, nguyên nhân gần, nguyên nhân gốc và bên chịu trách nhiệm sửa**.
2. Xây dựng **giả thuyết có thể bác bỏ** thay vì suy đoán theo stack trace hoặc thương hiệu điện thoại.
3. Thu **reproduction steps, app/SDK/OS versions, build flags, account state, dữ liệu test, timestamps, logs và crash reports** mà không rò rỉ thông tin cá nhân.
4. Dùng **Android Studio Logcat, debugger, thread dumps, Android vitals, ApplicationExitInfo, StrictMode và Profiler**.
5. Dùng **Xcode debugger, Instruments, device console, crash/termination reports, dSYM và MetricKit** cho iOS.
6. Phân biệt **SDK có lỗi**, **app gọi SDK sai hợp đồng**, **dependency config sai**, **dữ liệu lỗi**, **OS policy thay đổi** và **đặc thù phần cứng**.
7. Lập **ma trận thí nghiệm có kiểm soát** cho build, SDK, API level, device model, mạng, locale và dữ liệu.
8. Phân tích **lifecycle, cancellation, offline cache, DB migration, backend payload, permissions, background jobs** như nguồn lỗi riêng.
9. Dùng **minimal reproducer, fake boundary, golden fixture, feature flags và git bisect** để cô lập nguyên nhân.
10. Viết kết luận có **mức tin cậy, chứng cứ, phạm vi, fix, regression tests và giới hạn chưa biết**.

## 1. Tình huống xuyên suốt: phiếu kiểm tra đôi khi biến mất

Ứng dụng giả định **Field Inspection** có bản Android/iOS, lưu phiếu kiểm tra thiết bị ngoại tuyến cùng ảnh hiện trường. Một số người dùng nhấn “Lưu”, được đưa về danh sách nhưng không thấy phiếu sau khi mở app lại. Có người báo “crash”; người khác báo “sync lỗi”. Ta phải tách triệu chứng khỏi nguyên nhân.

### 1.1. Dữ kiện thực hành giả định

| Trường | Giá trị mô phỏng |
| --- | --- |
| Account test | `U7` |
| Phiếu cần điều tra | `INSP-204`, local revision `7`, trạng thái `PENDING_SYNC` |
| Phiếu đối chứng | `INSP-310`, revision `2`, `SYNCED` |
| Giá trị nhập | Áp suất `120 kPa` |
| Attachment | `attachment-A.jpg`, dung lượng `2 MiB` |
| Hành động | Lưu offline → app vào background → mở lại |
| Backend giả | Có thể trả `HTTP 200`, `409`, `500` hoặc timeout |
| Thiết bị Android giả định | Device A API 34, Device B API 36, emulator API 34 |
| iOS môi trường thử | iPhone simulator và một iPhone thực, OS build được ghi khi test |
| App builds | `1.8.0` so với `1.8.1` |

Đây là **dữ liệu synthetic** để dạy phương pháp, không ngụ ý một OEM/OS thực đã mắc lỗi. Prime không cung cấp `PRACTICE_CONTEXT`, `SPECIAL_NOTE` rỗng; các bài tập cuối bài độc lập, không cộng dồn ca không liên quan.

### 1.2. Các giả thuyết ban đầu

| Mã | Giả thuyết | Dự đoán có thể kiểm |
| --- | --- | --- |
| H-A | App navigate trước khi transaction lưu commit | Phiếu mất khi DB fake bị delay, không phụ thuộc model |
| H-B | SDK ảnh/SQLite trả lỗi với attachment | Lỗi phụ thuộc ảnh/SDK version |
| H-C | DB lưu đủ nhưng filter ẩn `PENDING_SYNC` | Local row có mặt, UI không render |
| H-D | OS kill process trước khi job RAM commit | Tái hiện khi background/killed; giảm khi durable write trước |
| H-E | Data thuộc account khác/schema cũ | Chỉ xảy ra với fixture, tenant hoặc migration cụ thể |

Crash stack top nằm trong `ImageProcessor.process` chưa đủ chứng minh H-B: app có thể truyền stream đã đóng, ảnh corrupt, thiếu bộ nhớ hoặc call từ thread không được SDK hỗ trợ.

### 1.3. Bất biến cần giữ

~~~text
Given: U7 sửa INSP-204, revision=7, ảnh A hợp lệ.
When: User nhấn Lưu trong trạng thái offline.
Expected:
  - Local row và outbox operation được commit bền vững.
  - UI báo "Đã lưu trên thiết bị" chỉ sau commit.
  - Restart/process death không làm mất draft đã commit.
  - Sync khi điều kiện mạng/worker phù hợp.
  - Server 409 không âm thầm ghi đè revision mới.
  - U8 không được xem dữ liệu của U7 sau account switch.
~~~

**“Nút Lưu không crash” không phải tiêu chí đủ**. Trạng thái bền vững, bảo toàn dữ liệu và khả năng khôi phục mới là chuẩn nghiệm thu.

### 1.4. Một lỗi có thể nhiều lớp

App điều phối lưu sai (mã app), chỉ lộ ra sau thay đổi giới hạn background (OS trigger), với ảnh EXIF lạ (dữ liệu/thiết bị), và SDK ném exception khó hiểu (SDK surface). Điều tra phải ghi **chuỗi nhân quả**, không ép mọi báo cáo vào một nhãn duy nhất.

## 2. Symptom, trigger, proximate cause, root cause

### 2.1. Những thuật ngữ không thay thế nhau

- **Symptom:** User thấy màn trắng, phiếu biến mất, crash, ANR hoặc stale state.
- **Trigger:** Background, locale, attachment lớn, OS version, request đảo thứ tự.
- **Proximate cause:** `NullPointerException`, `SQLiteConstraintException`, `EXC_BAD_ACCESS`, thread deadlock.
- **Root cause:** Lỗi hợp đồng/thiết kế/validation/đồng bộ khiến trigger gây triệu chứng.
- **Fix owner:** App code, SDK adapter, upstream vendor, backend/data pipeline, tương thích platform.

### 2.2. Cây chẩn đoán phiếu biến mất

~~~mermaid
flowchart TD
    S["Triệu chứng: INSP-204 biến mất sau restart"] --> E{"Có row trong local DB?"}
    E -->|Không| P{"Transaction commit trước navigate?"}
    P -->|Không| A["App async/lifecycle bug"]
    P -->|Có| D["Schema, cleanup, migration, tenant partition"]
    E -->|Có| Q{"Query có lọc state/account?"}
    Q -->|Có| F["DAO filter hoặc data contract"]
    Q -->|Không| V{"Revision hoặc view cache stale?"}
    V -->|Có| C["Concurrency/cache diagnosis"]
    V -->|Không| N["Bổ sung evidence"]
~~~

**Không suy “thiết bị lỗi” chỉ vì sự cố được báo từ một model máy.** So cùng build, input, network và các khác biệt có thể đo.

### 2.3. Root cause có mức tin cậy

“Đổi SDK A sang SDK B hết crash” là bằng chứng phụ thuộc version, **chưa chứng minh SDK có bug** nếu lần nâng cũng thay target SDK, permissions hoặc shrinker config. Hãy ghi `CONFIRMED`, `STRONGLY_SUPPORTED`, `PLAUSIBLE` hoặc `UNKNOWN` kèm phép thử có thể bác bỏ.

### 2.4. Root cause khác bên cần sửa

Android policy background thay đổi có thể là trigger; nhưng app thiết kế giả rằng coroutine trong RAM luôn hoàn thành là vấn đề app phải khắc phục bằng persistence/WorkManager. Nếu SDK vi phạm tài liệu, app vẫn có thể mitigation: pin version, guard, timeout và báo upstream.

### 2.5. Đừng kết luận quá sớm từ dấu hiệu

| Dấu hiệu | Gợi ý | Chưa đủ kết luận |
| --- | --- | --- |
| Stack top ở package thư viện | Thư viện đang chạy | SDK chắc chắn lỗi |
| Chỉ sau upgrade | Có regression | Chính commit đó gây lỗi |
| Chỉ ở một OEM | Khác OS/driver/resource | OEM có bug |
| Chỉ một account | Data/state/permission | User thao tác sai |
| Chỉ production | Config/scale/timing/real data | Không thể debug |
| Chỉ khi offline | Retry/cache/session/worker | Lỗi mạng là root cause |
| Chỉ ở locale khác | Date/number/RTL/encoding | Data source hoàn toàn corrupt |

## 3. Bốn nhóm nguyên nhân và các đường ranh hợp đồng

### 3.1. Lỗi mã ứng dụng

Các sai sót do nhóm ứng dụng kiểm soát gồm: branch logic, nullability, race, sai thứ tự transaction, lifecycle misuse, dispatcher/thread, đăng ký listener quên hủy, mutable UI state, mapping DTO, thiếu tenant isolation và cách xử lý retry.

**Bằng chứng mạnh:** minimal reproducer dùng fake SDK/data hợp lệ tái hiện trên nhiều môi trường; sửa một điều kiện app với regression đỏ→xanh trong khi giữ nguyên SDK/OS.

### 3.2. Lỗi SDK hoặc cách app tích hợp SDK

SDK có thể thuộc AndroidX, Play services, Firebase, CameraX, ML Kit, AVFoundation, StoreKit, Core Location, thư viện bên thứ ba hoặc bridge đa nền tảng. Phân biệt:

1. **Lỗi thực trong implementation:** app gọi đúng documented contract nhưng SDK trả sai/crash.
2. **App vi phạm contract:** gọi khi permission chưa có, từ thread sai, sau khi object bị đóng, dùng listener ngoài vòng đời.
3. **Dependency conflict:** ABI mismatch, duplicate classes, transitive dependency, reflection/R8 keep rules, version skew.
4. **Lỗi adapter:** callback nổ hai lần, timeout bị đổi thành success, kết quả bị map sai, không hủy subscription.

“Stack nằm trong SDK” chỉ cho biết **điểm thất bại đang quan sát**, không tự nói ai tạo điều kiện gây lỗi.

### 3.3. Lỗi dữ liệu và state

Ví dụ JSON shape mới, null/empty bất ngờ, numeric overflow, timestamp/timezone, encoding, file ảnh bị hỏng, schema migration, duplicate IDs, stale cache, server revision conflict, orphan attachment, account partition, response cũ ghi đè.

**Bằng chứng mạnh:** cùng build/device nhưng fixture A fail và B pass; payload tối thiểu đã redacted tái hiện; validation/migration/merge guard giải quyết đúng điều kiện.

### 3.4. Khác biệt thiết bị và OS

Android: API/`targetSdkVersion` behavior changes, OEM battery management, memory pressure, camera HAL, WebView version, CPU ABI, codec, graphics driver, orientation/foldable, permission state. iOS: OS versions, iPhone/iPad form factor, device capability, memory class, app background policies, safe areas, system frameworks.

**Bằng chứng mạnh:** cùng build/data theo ma trận chỉ fail khi bật một platform behavior change hoặc device capability có thể đo. “Device dependent” không đồng nghĩa “device defective”: app có thể cần feature detection và fallback đúng API.

### 3.5. Khi nhiều nhóm cùng gây lỗi

| Quan sát | Điều kiện | Fix cần cân nhắc |
| --- | --- | --- |
| SDK camera crash | App truyền file handle đã đóng | Sửa ownership handle trong app, thêm adapter test |
| SDK parse crash | File EXIF hỏng chưa validate | Boundary validation + error fallback; nếu SDK vi phạm contract, báo vendor |
| Sync mất sau kill | App launch coroutine in-memory để ghi | Commit local outbox trước navigate, WorkManager |
| Dữ liệu chỉ sai trên Android mới | Target SDK policy thay đổi | Update permission/foreground service logic, version matrix |
| Dữ liệu sai một account | Tenant filter thiếu ở DAO | Sửa partition/auth + regression multi-account |

### 3.6. “Ai sửa?” không phải “Ai bị blame?”

Trong triage, viết **component owner** để chọn hướng fix, không đổ trách nhiệm cho user/OEM/SDK khi chưa chứng minh. Thường cần mitigation phía app dù lỗi gốc nằm ở dependency hoặc thay đổi hệ điều hành.

## 4. Chu trình chẩn đoán có thể bác bỏ

~~~mermaid
flowchart LR
    S["Nhận symptom"] --> R["Reproduce"]
    R --> E["Evidence"]
    E --> H["Giả thuyết"]
    H --> X["Controlled experiment"]
    X --> C{"Kết quả?"}
    C -->|Bác bỏ| H
    C -->|Ủng hộ| F["Targeted fix"]
    F --> T["Regression tests"]
    T --> M["Monitor rollout"]
    M -->|Tái phát| E
~~~

### 4.1. Hỏi trước khi mở debugger

- Có **crash** (process chết), **ANR/hang** (không đáp ứng), **UI state sai** nhưng process còn chạy, hay **lỗi backend**?
- Có thể tái hiện bằng các bước nào, tại build/OS/locale/network nào?
- Dữ liệu nào liên quan: file, row, token, revision, session hoặc permission?
- Có app update, SDK update, backend deploy, OS upgrade gần thời điểm bắt đầu lỗi?
- Lỗi có ảnh hưởng tất cả users hay một cohort? Mẫu số là sessions, active users hay devices?
- Việc khắc phục ngay cần rollback/feature flag, hay có thể điều tra không tác động sản xuất?

### 4.2. Giả thuyết tốt là dự đoán có thể sai

Yếu: “Chắc máy hãng X không tương thích SQLite.”

Tốt: “Cùng build 1.8.1 và cùng INSP-204, thao tác lưu thất bại nếu app bị đưa background **trước khi local transaction commit**, độc lập model máy. Khi await commit trước navigation, 0/20 thử nghiệm thất bại ở cả hai thiết bị; giả thuyết được hỗ trợ.” Đây chỉ là **ví dụ số liệu minh họa**, không phải thử nghiệm đã thực thi.

### 4.3. Mỗi thí nghiệm đổi một biến chính

Khi so SDK versions, giữ build source/permissions/flags ổn định tối đa. Khi đổi OS/device, giữ data seed, app version, account và network state. Đổi đồng thời build, SDK, backend, locale và device sẽ làm tương quan khó giải thích.

### 4.4. Tạo control/treatment

~~~text
Control: build 1.8.1, Device A, U7, no attachment -> PASS.
Treatment: same build, Device A, U7, 2 MiB JPEG -> FAIL.
~~~

Sau đó thử JPEG nhỏ, PNG cùng dung lượng, JPEG có EXIF orientation khác, ảnh corrupt có chủ đích và cùng ảnh ở device khác. Tách **size**, **format**, **EXIF**, **decoder** và **memory** thay vì kết luận “camera device lỗi”.

### 4.5. Tính tần suất có mẫu số

~~~text
Build 1.8.1; Device A; offline; 20 trials:
  7 failures / 20 = 35%.
Control build 1.8.0 with same fixture, 20 trials:
  0 failures / 20 = 0%.
~~~

Đây là **fixture thống kê**, không có ý nghĩa ước lượng sản xuất nếu mẫu nhỏ/lấy không ngẫu nhiên. Với race hiếm, dùng fake scheduler/fault injection để biến lỗi thành deterministic test.

### 4.6. Thang chứng cứ

| Mức | Ví dụ | Có thể kết luận |
| --- | --- | --- |
| E0 | User mô tả mơ hồ | Chỉ có symptom report |
| E1 | Screenshot/video, không lộ dữ liệu | Có dấu hiệu UI sai |
| E2 | Steps + build + environment, tái hiện được | Có reproduction |
| E3 | Logs/stack/DB snapshot + negative control | Giả thuyết được hỗ trợ |
| E4 | Minimal repro cô lập biến gây lỗi | Causal mechanism mạnh |
| E5 | Fix + hồi quy + đo rollout | Fix được chứng thực rộng hơn |

**Không cần đợi E4 mới mitigation** khi user đang mất dữ liệu; có thể rollback/kill switch trước, giữ evidence và điều tra root cause tiếp. Ghi riêng mức tin cậy của mitigation và root-cause conclusion.

## 5. Báo cáo tái hiện đủ chi tiết

### 5.1. Mẫu Given–When–Then

~~~text
ID: DIAG-204
Build: 1.8.1, release variant, signed, feature flag offline_v2=ON
Platform: Android Device A, API 34, locale vi-VN
Account: U7 synthetic test user
Fixture: INSP-204 local revision=7, attachment-A.jpg=2 MiB
Precondition: offline, battery saver=OFF, background restrictions recorded
Given: INSP-204 opened, pressure=120 kPa
When:
  1. Tap Save.
  2. Immediately press Home before save completion.
  3. Reopen app.
Then:
  Durable row and outbox exist.
  List shows INSP-204 / PENDING_SYNC.
Actual:
  [fill from reproduced observation, do not infer]
Evidence:
  sanitized event log + DB assertions + OS exit reason if available
Result:
  PASS / FAIL / NOT_RUN / BLOCKED
~~~

### 5.2. Đừng trộn sự kiện với kết luận

Sai: “App không lưu vì hệ điều hành chặn.” Đúng hơn: “Sau 10 lần tái hiện background trước log `local_db_commit`, 4 lần thiếu row; chưa có `ApplicationExitInfo` xác nhận OS termination. Giả thuyết process death đang mở.”

### 5.3. Điều kiện tối thiểu để kỹ sư khác tái hiện

| Nhóm | Dữ liệu cần ghi |
| --- | --- |
| Phiên bản | Build number, commit, variant, package/bundle ID, target/min SDK |
| Hệ thống | OS version/build, model, memory class, ABI, OEM skin nếu liên quan |
| Runtime | Foreground/background, permissions, battery saver, thermal, storage free |
| Dữ liệu | Fixture ID, schema version, local/server revision, checksum không nhạy cảm |
| Kết nối | Wi-Fi/cellular, offline, VPN/proxy, backend environment, timeout |
| Thao tác | Steps, mốc thời gian, thứ tự sự kiện, số lần tái hiện |
| Chứng cứ | Crash/ANR log, sanitized trace, DB query assertions, screenshots |
| Giới hạn | Không test được gì và vì sao |

### 5.4. Không đưa thông tin nhạy cảm vào ticket

Không đính raw `Authorization` headers, OAuth token, user email, GPS chính xác, ảnh công trường, DB production, full JWS/purchase tokens hay log chứa payload riêng tư. Dùng **test fixtures**, redact fields, mã hóa artifacts và phân quyền/retention. Nếu phải làm việc trên dữ liệu thật, tuân theo chính sách quyền truy cập và giới hạn chia sẻ.

### 5.5. Freeze evidence trước khi thao tác phá hủy

`adb shell pm clear`, reinstall, xóa app data hoặc đổi signing key có thể **xóa bằng chứng**. Trước khi reset, giữ log, crash report, key configuration, local row counts/schema và consent cần thiết. Chỉ reset test account hoặc thiết bị được phép.

### 5.6. Tương quan thời gian

Log từ thiết bị/backend có thể dùng timezone hoặc đồng hồ lệch nhau; thêm `timestamp UTC` và `elapsed monotonic time` khi phù hợp, cùng `trace_id`/`operation_id` có thể tương quan. **Không so trực tiếp timestamp thiết bị với server khi chưa biết clock skew**.

## 6. Thu thập log và dấu vết theo vòng đời thao tác

### 6.1. Logging có cấu trúc, không chỉ in message

Mỗi sự kiện quan trọng nên có:

| Trường | Ví dụ giả lập | Mục đích |
| --- | --- | --- |
| `event_name` | `inspection.save.started` | Stage |
| `operation_id` | `op_7f21` | Tương quan trong một thao tác |
| `trace_id` | `trace_82b9` | Tương quan app↔backend khi có tracing |
| `app_build` | `1.8.1(1801)` | Regression cohort |
| `platform` | `android` | Phân nhóm |
| `os_api` | `34` | Phân nhóm compatibility |
| `phase` | `local_commit` | Phân biệt start vs durable complete |
| `result` | `ok/error/cancel` | Trạng thái |
| `reason_code` | `SQLITE_CONSTRAINT` | Dùng cho phân tích |
| `elapsed_ms` | `93` | Latency monotonic |
| `account_partition_hash` | `hashed-U7` | Kiểm tenant mà không log PII |

Không log mọi phím gõ, toàn bộ JSON từ server hoặc bí mật. Nếu phải tham chiếu row/device, dùng **correlation ID ngẫu nhiên hoặc digest/HMAC không đảo ngược**, chính sách phân quyền và retention.

### 6.2. Timeline tối thiểu cho Save

~~~text
t+0   inspection.save.started        op=op_7f21
t+8   inspection.validation.passed   op=op_7f21
t+20  attachment.copy.started        op=op_7f21
t+60  attachment.copy.completed      op=op_7f21
t+63  local.transaction.started      op=op_7f21
t+93  local.transaction.committed    op=op_7f21
t+98  ui.save.confirmed              op=op_7f21
t+200 background.sync.queued         op=op_7f21
~~~

**Dòng log `transaction.started` không chứng minh commit.** Nếu thiếu `committed`, cần kiểm DB/outbox thật và lỗi ghi; nếu `ui.save.confirmed` có trước `committed`, app có khả năng thông báo thành công sớm.

### 6.3. Kotlin Android logger với redaction

~~~kotlin
import android.os.SystemClock
import android.util.Log

class SaveDiagnostics(
    private val operationId: String,
    private val enabled: Boolean
) {
    private val startNanos = SystemClock.elapsedRealtimeNanos()

    fun event(stage: String, result: String) {
        if (!enabled) return
        val elapsedMs =
            (SystemClock.elapsedRealtimeNanos() - startNanos) / 1_000_000
        Log.i(
            "InspectionSave",
            "op=$operationId stage=$stage result=$result elapsedMs=$elapsedMs"
        )
    }
}
~~~

`operationId` phải là giá trị **không nhạy cảm**; `stage/result` thuộc allowlist được kiểm soát. Ví dụ dùng `Log.i` phục vụ debug/test, không phải lời khuyên log production không giới hạn. Với telemetry production, dùng structured events có sampling, privacy filters và kiểm quyền truy cập.

### 6.4. iOS Logger thay vì print tùy tiện

~~~swift
import Foundation
import os

struct SaveDiagnostics {
    private let logger = Logger(
        subsystem: "com.example.fieldinspection",
        category: "inspection.save"
    )

    func committed(operationID: String) {
        logger.info(
            "local_commit op=\(operationID, privacy: .private)"
        )
    }
}
~~~

`subsystem` chỉ là tên minh họa; `privacy: .private` hỗ trợ bảo vệ giá trị trong Unified Logging theo chính sách hệ thống nhưng **không thay thế việc tránh log secrets**. Không log raw auth tokens hoặc ảnh người dùng dù ở mức private. Khi cần tương quan hệ thống, ưu tiên ID được bảo vệ/redacted và log category hợp lý.

### 6.5. Structured event khác stack trace

Stack trace trả lời “đang thực thi ở đâu khi fail”; event timeline trả lời **“điều gì diễn ra trước/sau”**. Một exception stack chỉ có `SQLiteDatabase.endTransaction` có thể là bề mặt lỗi, nhưng timeline cho thấy app bị cancel giữa file copy và transaction.

### 6.6. Log-level

`VERBOSE/DEBUG` chỉ dùng khi cần, `INFO` cho transitions quan trọng, `WARN/ERROR` cho tình huống thất bại. Crash/ANR reports thường tách khỏi verbose logs. Log mức cao quá nhiều trong production có thể gây noise, chi phí, rủi ro dữ liệu và thậm chí ảnh hưởng hiệu năng.

### 6.7. Sampling và missing evidence

Nếu telemetry được sample 1%, một operation không xuất hiện trong logs **không nghĩa nó không diễn ra**. Ghi sampling policy trong incident report, dùng DB assertions/invariants khi cần bằng chứng bền vững. Không giả hệ thống logging hoàn hảo, especially khi process chết đột ngột.

## 7. Android: Logcat, stack trace và debugger

### 7.1. Logcat là điểm vào, không phải phán quyết

Android Studio **Logcat** có thời gian, process/thread ID, tag, package, priority và message; hỗ trợ lọc. Bắt đầu theo **package/process của app, thời gian xảy ra lỗi và operation ID**, không chỉ grep toàn log theo chữ `FATAL` rồi chọn dòng gần nhất.

### 7.2. Các lệnh ADB tham khảo

~~~bash
# Chỉ dùng trên thiết bị test/được phép; kiểm package thực tế.
adb devices -l
adb shell getprop ro.build.version.release
adb shell getprop ro.build.version.sdk
adb shell dumpsys package com.example.fieldinspection

# Logcat: lọc theo process/level với cấu hình phù hợp.
adb logcat -v threadtime

# Tạo bugreport trên thiết bị được phép.
adb bugreport
~~~

Ví dụ `com.example.fieldinspection` là **package giả định**. `adb bugreport` có thể chứa lượng lớn thông tin thiết bị và thông tin nhạy cảm; chỉ thu với quyền phù hợp và bảo quản an toàn. Không chạy các lệnh reset data hay bật debug flags trên thiết bị khách hàng.

### 7.3. Đọc exception chain, không chỉ frame đầu

~~~text
FATAL EXCEPTION: main
java.lang.IllegalStateException: save committed state missing
    at com.example.fieldinspection.SaveViewModel.showSuccess(...)
Caused by: android.database.sqlite.SQLiteConstraintException:
    UNIQUE constraint failed: inspection.id
    at android.database.sqlite.SQLiteDatabase.insertWithOnConflict(...)
~~~

Đây là stack **minh họa**, không phải crash thật. `IllegalStateException` ở ViewModel có thể là hậu quả, còn DB conflict nằm dưới `Caused by`. Tuy nhiên DB conflict cũng có thể chỉ là nguyên nhân gần; cần kiểm vì sao code cố insert cùng ID thay vì update/idempotent upsert.

### 7.4. Xác định thread và context

- Crash ở **main thread**: kiểm UI state, access sai lifecycle, parsing hoặc I/O chặn Main.
- Crash ở worker/background: kiểm cancellation, DB transaction, scheduler ownership, nguồn dữ liệu.
- Native crash: Java/Kotlin stack có thể không đủ; cần tombstone/native symbols.
- `RejectedExecutionException` hoặc coroutine cancellation: xem vòng đời executor/scope.

Một stack line trong coroutine dispatcher không cho biết gốc lỗi nếu không có cause/message và đoạn async trước đó; cần thêm coroutine context/log operation IDs.

### 7.5. Debugger breakpoints

Đặt breakpoint tại các ranh giới:

1. UI click handler.
2. Validation.
3. Repository save/transaction begin.
4. DB commit result.
5. Outbox enqueue.
6. UI navigation/status.
7. Worker resume khi network trở lại.

Inspect state tại các mốc, nhưng chú ý **debugger làm thay đổi timing**: race condition có thể biến mất khi pause. Khi nghi race, ưu tiên deterministic fake scheduler/fault injection bên cạnh debugger.

### 7.6. Conditional và exception breakpoints

Conditional breakpoint theo `inspectionId=="INSP-204"` hoặc exception breakpoint giúp tránh dừng ở hàng nghìn events không liên quan. Tránh log/inspect dữ liệu nhạy cảm không cần thiết trong debug sessions hoặc screen recording.

### 7.7. Phân biệt R8 obfuscation với “SDK khó đọc”

Release builds có thể làm stack chứa tên như `a.b.c` do R8. Cần **mapping file đúng build/version** để deobfuscate. Nếu dùng Firebase Crashlytics với plugin phù hợp, mapping có thể được upload tự động; với Play Console cũng cần quản lý mapping phù hợp. Không dùng mapping khác commit/build rồi kết luận sai dòng nguồn.

### 7.8. Kiểm native symbols

App có NDK hoặc SDK native cần giữ **symbol files/debug symbols** tương ứng đúng ABI/build ID. Java/Kotlin mapping không giải mã được C/C++ stack. Nếu native crash stack trỏ tới vendor `libcamera*.so`, vẫn kiểm input buffer lifetime, thread, ABI và cách app dùng API trước khi gán root cause cho vendor.

### 7.9. ApplicationExitInfo

Trên Android 11 (API 30) trở lên, `ApplicationExitInfo` mô tả lý do một quá trình app kết thúc khi có dữ liệu lịch sử phù hợp: crash, ANR, low memory, user/system action và một số nguyên nhân khác. Dữ liệu này hữu ích nhưng **không phải mọi lần process biến mất đều là unhandled crash**.

~~~kotlin
import android.app.ActivityManager
import android.os.Build

fun recentExitReasons(
    activityManager: ActivityManager,
    packageName: String
): List<Int> {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
        return emptyList()
    }
    return activityManager
        .getHistoricalProcessExitReasons(packageName, 0, 10)
        .map { it.reason }
}
~~~

Ví dụ chỉ đọc reason codes, không tự kết luận nguyên nhân gốc; production code phải kiểm security/data availability và tránh crash khi không có history. `REASON_LOW_MEMORY` không đồng nghĩa “app có memory leak”; có thể do pressure toàn hệ thống và app priority.

### 7.10. Lỗi có thể không có stack

App render sai danh sách nhưng vẫn sống, worker đánh dấu thành công dù backend chưa commit, hoặc permission bị từ chối làm UI “đứng” — các tình huống này có thể **không tạo unhandled exception**. Cần event tracing, DB/network assertions và kiểm behavior.

## 8. iOS: Xcode, crash reports, dSYM và MetricKit

### 8.1. Chứng cứ phân phối khác phiên debug

Debug build chạy dưới Xcode có debugger attached và entitlements khác distribution build. Một crash chỉ xảy ra trên TestFlight/App Store cần **crash reports của bản phân phối**, build number chính xác và archive/symbols tương ứng; chạy một bản debug tối ưu hóa khác có thể không tái hiện.

### 8.2. Đọc crash report đúng thứ tự

Với báo cáo iOS:

1. Xác minh **app identifier, version/build, OS, device type**.
2. Xác minh report đã được **symbolicate** đầy đủ hoặc đủ dùng.
3. Xem **Exception Type, Termination Reason**, phần diagnostic message nếu có.
4. Xem **Crashed Thread**, backtrace và các thread khác.
5. Đọc chuỗi gọi từ app ↔ SDK, không chỉ top native frame.
6. Đối chiếu operations/timestamps, dữ liệu và lifecycle lúc xảy ra.
7. Kiểm với source đúng revision và dSYM đúng archive/UUID.

Apple khuyến nghị phân tích **báo cáo đã symbolicate và toàn bộ các sections**, vì một backtrace đơn lẻ có thể bỏ sót race hoặc resource pressure.

### 8.3. dSYM phải khớp binary

`dSYM` chứa thông tin debug symbols cần để đổi địa chỉ máy trong crash report thành tên hàm/line numbers khi khả dụng. **Một dSYM của build khác không phù hợp**, dù version string trông giống. Giữ Xcode archive đúng build và kiểm UUID/build mapping. Với Swift/Objective-C mixed + native dependencies, có thể cần symbol files riêng cho frameworks.

### 8.4. Debug console và Unified Logging

Xcode debugger/Console và `Logger`/`os_log` hữu ích quan sát event timeline. Dùng privacy annotations và log levels, tránh log secrets. Tên các cửa sổ nhận log trong Xcode có thể thay đổi theo bản; tài liệu chính thức nên được đối chiếu khi thao tác.

### 8.5. LLDB và breakpoints

LLDB hỗ trợ breakpoints, inspecting stack/variables, exception breakpoints và memory diagnosis khi attached. Với crash tại async Task, cần quan sát actor/thread/lifecycle và dữ liệu tại thời điểm truy cập. **Debugger có thể thay đổi timing**; dùng test race/reproducer không attach khi kiểm lỗi nhạy timing.

### 8.6. Crash ≠ jetsam ≠ hang

| Hiện tượng | Chứng cứ có thể có | Không được suy |
| --- | --- | --- |
| Unhandled exception/runtime fatal | Crash report, terminated thread | Vendor SDK chắc chắn lỗi |
| Memory pressure jetsam | Jetsam event report/termination info nếu có | Chắc chắn app memory leak |
| UI hang | Main-thread stack, hang diagnostics, Instruments | Process crash |
| Force quit/user action | Lifecycle/termination context | OS crash |
| Task canceled/scene backgrounded | App event logs, lifecycle | User bị mất dữ liệu |

Trên iOS, OS có thể kill app dưới memory pressure hoặc khi background; app không luôn được gọi cleanup callback để lưu dữ liệu. Điều này làm **durable commit trước khi báo thành công** quan trọng.

### 8.7. Instruments

Chọn template theo triệu chứng: **Time Profiler** cho CPU, **Allocations/Leaks** cho memory, **Hangs/System Trace** theo phiên bản Instruments, networking/activity khi phù hợp. Profiling giúp tìm **bottleneck** và vấn đề performance, không tự quy kết SDK có bug nếu sample stack hiện trong framework.

### 8.8. MetricKit và thay đổi phiên bản API

MetricKit cung cấp metric và diagnostics cho performance/crash/hangs từ trải nghiệm thiết bị thật. **API thay đổi theo phiên bản nền tảng**: trên hệ sinh thái mới có `MetricManager` với `MetricReport`/`DiagnosticReport`, trong khi codebase cũ dùng `MXMetricManager`/`MXDiagnosticPayload` (có API được đánh dấu deprecated trong tài liệu mới). Không copy nguyên một mẫu iOS version mới vào app hỗ trợ iOS cũ; kiểm availability/target SDK.

MetricKit metrics thường được gom theo khoảng thời gian và không thay cho crash report trực tiếp; với diagnostic availability, delivery timing phụ thuộc OS/API. Log của MetricKit không bảo đảm mọi event từ mọi thiết bị được gửi kịp như một event streaming backend.

### 8.9. Ví dụ timeline Swift actor

~~~swift
import Foundation

actor SaveCoordinator {
    private var lastCommittedRevision: Int = 0

    func markCommitted(revision: Int) {
        if revision > lastCommittedRevision {
            lastCommittedRevision = revision
        }
    }

    func committedRevision() -> Int {
        lastCommittedRevision
    }
}
~~~

Actor ví dụ bảo vệ **shared state** khi truy cập từ concurrency contexts khác nhau; nó **không thay transaction database**. Một actor ghi revision 7 vào RAM không có nghĩa draft đã persist. Test riêng local storage persistence và data migration.

### 8.10. Swift concurrency cancellation

`Task.cancel()` là yêu cầu hủy hợp tác, không hủy một HTTP request/DB write đã commit ở server. Nếu SDK callback không chịu cancellation, cần guard theo operation ID/scene/account và kiểm không update UI bằng response cũ. Tách **hủy hiển thị** khỏi **bảo đảm exactly-once server action**.

### 8.11. Simulator khác physical device

Simulator tiện cho unit/integration và nhiều OS versions, nhưng không mô phỏng đầy đủ camera, thermal, memory, radio/network, background limits, sensor/driver, push và một số GPU/codec conditions. “Chỉ lỗi trên iPhone thật” là manh mối nhưng **không chứng minh phần cứng bị hỏng**.

### 8.12. Xcode crash report không tự chứa data contract

Nếu app parse JSON thành object sai nhưng không crash, crash report không giúp nhiều. Hãy lưu **sanitized schema version, validation result, operation ID**, và kiểm golden payload. Không đính toàn bộ payload chứa PII vào crash attachments.

## 9. Phân biệt crash, ANR, freeze, jank và process death

### 9.1. Từ mô tả người dùng

“App bị đơ” có thể là:

- **Android ANR:** hệ thống phát hiện app không đáp ứng một loại tương tác trong một khoảng timeout có quy tắc.
- **iOS hang:** main thread block, giao diện không phản hồi nhưng app chưa crash.
- **Jank:** animation dropped frames, vẫn nhận input.
- **Deadlock:** threads/locks chờ nhau, có thể gây ANR/hang.
- **Network waiting:** UI hiển thị Loading vô hạn do thiếu timeout, dù Main vẫn responsive.
- **App background/killed:** màn hiện tại bị hệ thống thay bằng app khác hoặc user mở lại từ cold start.

### 9.2. Android ANR và main thread

Android ANR có thể liên quan main thread block bởi synchronous disk/network I/O, lock contention, binder calls hoặc expensive rendering. **Timeout cụ thể khác theo loại ANR/OS/OEM**, không dùng một con số “mọi ANR = 5 giây”. Thu `ANR traces` và xem trạng thái main thread **tại thời điểm sự cố**, nhưng một stack dump được lấy quá muộn có thể chỉ thấy `nativePollOnce` hoặc main idle.

### 9.3. ANR không luôn do app tự tính toán nặng

System server contention hoặc device resource overload có thể làm binder call hay scheduling chậm. Đánh giá **system health, threads và trace context**, không chỉ frame stack top. Nếu một OEM có GPU hang mà app không kiểm soát được, ghi sự thật và feature fallback/mitigation nếu khả thi.

### 9.4. StrictMode để phát hiện main-thread misuse

~~~kotlin
import android.os.Build
import android.os.StrictMode

fun enableDebugStrictMode() {
    if (!BuildConfig.DEBUG) return
    StrictMode.setThreadPolicy(
        StrictMode.ThreadPolicy.Builder()
            .detectAll()
            .penaltyLog()
            .build()
    )
}
~~~

Đây là cấu hình **development**, không mặc định bật penalty death/trace nhạy cảm production. `detectAll()` giúp phát hiện các vi phạm theo policy khả dụng; không tự chứng minh toàn bộ ANR được tìm thấy.

### 9.5. Jank không phải crash

Một frame render mất 100 ms có thể gây giật nhưng không làm process chết. Dùng frame timing/Profiler/Perfetto/Instruments theo OS; xem UI thread, graphics thread, Compose recomposition, image decode và disk operations. Không gộp jank metric vào crash-free sessions.

### 9.6. Process death và lifecycle

Android có thể kill process background; iOS có thể terminate/suspend app. **`onStop()`, `onDestroy()` hay Swift `scenePhase` handlers không luôn được chạy trước mọi process kill**. Lưu dữ liệu khi cần qua persistence, không chờ “đúng callback cuối cùng”.

### 9.7. Lỗi UI chỉ là state mismatch

Nếu DB chứa INSP-204 nhưng danh sách không thấy, process có thể khỏe. Xem query filters, StateFlow/Combine, cache invalidation, account context và main-thread state; không cố tạo crash dump cho lỗi không có crash.

### 9.8. Bảng phân biệt nhanh

| Symptom | Công cụ ưu tiên | Bằng chứng phân biệt |
| --- | --- | --- |
| Exception làm app đóng | Crash report + symbols | Exception/termination + stack |
| Android ANR | Play vitals/ANR traces/system trace | Main thread wait và context |
| iOS app hang | Hang diagnostics/Instruments | Main thread/locks |
| UI stale không crash | State/DB logs, UI tests | Data có đúng nhưng render sai? |
| Background sync không chạy | WorkManager/BGTask events/OS policy | Constraints, scheduling, outbox |
| App tự restart | Exit reasons/jetsam reports | Process death vs manual relaunch |

### 9.9. Phải thống nhất định nghĩa metrics

`crash_rate` có thể đếm crashes trên sessions, users hoặc devices; `ANR_rate` có denominator riêng. Không so tỉ lệ Android vitals với một metric nội bộ khác denominator rồi suy “Android tệ hơn iOS”. Ghi time window, cohort, opt-in/reporting coverage và platform definition.

## 10. Điều tra ranh giới SDK: lỗi thư viện hay lỗi gọi API?

### 10.1. Phân biệt documented contract với observed behavior

Khi API `cameraSdk.capture()` trả exception, thu:

1. SDK/library và version chính xác (kể cả transitive modules).
2. Documented preconditions: quyền, lifecycle, thread/executor, object lifetime, input format.
3. Input tối thiểu đã sanitized.
4. Build variant, shrinker/ABI rules, OS/device.
5. Stack + trace trong adapter trước/sau callback.
6. So với một minimal sample dùng SDK thuần, không qua app business logic.

Chỉ khi gọi đúng contract mà SDK vẫn vi phạm hành vi được hứa, mới có bằng chứng mạnh cho SDK defect.

### 10.2. Tạo adapter để cô lập SDK

~~~kotlin
interface ImageDecoder {
    suspend fun decode(
        bytes: ByteArray,
        maxPixels: Long
    ): DecodeResult
}

sealed interface DecodeResult {
    data class Success(val width: Int, val height: Int) : DecodeResult
    data class InvalidInput(val reason: String) : DecodeResult
    data class Unavailable(val reason: String) : DecodeResult
}
~~~

Business logic phụ thuộc contract nội bộ, không phụ thuộc trực tiếp exception types của vendor. Fake decoder có thể trả Success/InvalidInput/Unavailable để test app mapping. **Integration test** với SDK thật chứng minh adapter xử lý callbacks, threading và error codes thực.

### 10.3. Version pin và transitive dependencies

Một thay đổi từ CameraSDK 5.1 sang 5.2 có thể kéo theo AndroidX, Kotlin stdlib hoặc native .so mới. Ghi **dependency graph/bill of materials thực tế** chứ không chỉ dòng version trực tiếp. Với Swift Package Manager/CocoaPods, lưu resolved versions và binary framework identities. Không ghi “SDK unchanged” khi lockfile thay đổi.

### 10.4. Shrinker và reflection

Release-only `ClassNotFoundException`/serialization failure có thể do R8 removing class được gọi qua reflection. So **debuggable release-like build có minification giống production**, kiểm mapping/keep rules do SDK vendor cung cấp. Không fix bằng cách tắt toàn bộ shrinker vĩnh viễn nếu một rule có thể giải quyết.

### 10.5. Native ABI/architecture mismatch

Android app sử dụng native .so cần ABI phù hợp: `arm64-v8a`, `armeabi-v7a`, `x86_64` tùy cấu hình. Một SDK thiếu binary cho một ABI có thể gây `UnsatisfiedLinkError` trong khi emulator khác PASS. Kiểm APK/AAB packaging/ABI split trên artifacts của build được giao; không khẳng định lỗi CPU nếu thực tế thiếu packaging.

### 10.6. Callback lặp và reentrancy

SDK có thể gọi callback nhiều lần theo documented contract (progress/final result), hoặc app đăng ký listener hai lần. Nếu app cấp quyền/ghi DB hai lần, cần **idempotency và lifecycle registration test** trước khi buộc lỗi cho SDK. Dùng counter/log với operation ID để biết callback nào được nhận và bởi listener nào.

### 10.7. SDK trả lỗi đúng nhưng app biến thành crash

Ví dụ camera SDK trả `CameraUnavailable` vì app background. App gọi `requireNotNull(cameraResult.bitmap)` và crash. Root cause cần fix trong **error mapping của app**, dù trigger là camera unavailable. Unit test nên đưa mọi documented error status vào adapter.

### 10.8. SDK regression thực

Nếu cùng minimal sample và dữ liệu hợp lệ trên cùng device/OS:

~~~text
SDK 5.1 -> expected success (10/10)
SDK 5.2 -> crash in native decode (10/10)
SDK 5.3 -> expected success (10/10)
~~~

Đây chỉ là dữ kiện giả lập để học cách suy luận. Có thể **strongly support** regression tại SDK 5.2; xác minh build flags, inputs và vendor changelog, báo upstream issue kèm minimal reproduction, chọn pin/update/rollback có kiểm soát.

### 10.9. Không tùy tiện cập nhật toàn bộ thư viện

“Nâng tất cả dependencies lên bản mới nhất” vừa khó xác định nguyên nhân, vừa làm tăng risk. Chọn một thay đổi nhằm kiểm hypothesis; khi fix được, khóa regression test, rồi nâng phụ thuộc theo kế hoạch riêng.

### 10.10. Cơ chế báo lỗi của SDK khác nhau

Một SDK ném exception, SDK khác trả error enum, một SDK trả null, một SDK phát callback async sau khi screen biến mất. Phải xác định **contract từng SDK** thay vì viết catch-all khiến mọi lỗi bị chuyển thành “Thiết bị không hỗ trợ”.

## 11. Điều tra dữ liệu: schema, encoding, revision và cache

### 11.1. Dữ liệu xấu có thể tạo crash đúng trong mã tốt

Nếu backend gửi field `pressure` là chuỗi `"120,5"` thay vì số JSON, parser có thể fail đúng theo schema. Không tự sửa parser thành “nuốt mọi giá trị lạ”; cần quyết định **server violation**, **backward compatibility**, **validation** và **user-facing fallback**.

### 11.2. Golden fixtures

Thiết kế một bộ data đã synthetic:

| Fixture | Dữ kiện | Mục tiêu |
| --- | --- | --- |
| D-01 | INSP-204 revision 7, valid | Baseline |
| D-02 | Missing optional note | Null/absence |
| D-03 | Missing required ID | Validation error |
| D-04 | Pressure = 0 | Business validation |
| D-05 | Pressure string `"120,5"` | Locale/contract mismatch |
| D-06 | Duplicate inspection ID | DB uniqueness/upsert policy |
| D-07 | Attachment corrupt JPEG | Decoder validation |
| D-08 | Server revision 8, local draft revision 7 | Conflict merge |
| D-09 | U8 record in U7 partition | Tenant isolation |
| D-10 | Old schema version with new app | Migration |

Fixture nên **đủ nhỏ để hiểu và tái hiện**, không phải bản copy của production DB.

### 11.3. JSON schema và validation boundary

~~~kotlin
data class InspectionDto(
    val id: String,
    val pressure: Double?,
    val serverRevision: Long?
)

fun validate(dto: InspectionDto): Result<InspectionDto> {
    if (dto.id.isBlank()) {
        return Result.failure(IllegalArgumentException("MISSING_ID"))
    }
    if (dto.pressure != null &&
        (!dto.pressure.isFinite() || dto.pressure < 0.0)
    ) {
        return Result.failure(IllegalArgumentException("BAD_PRESSURE"))
    }
    return Result.success(dto)
}
~~~

**Validation rule là giả định domain**: giá trị áp suất bằng 0 có thể được parse hợp lệ nhưng không đáp ứng quy tắc lưu phiếu yêu cầu >0. Tách validation syntax/contract khỏi business validation, tránh biến mọi “0” thành parser crash.

### 11.4. Migration và trường cũ

Một Row tồn tại trong database schema v1 nhưng không hiện sau upgrade v2 có thể do:

- Migration bỏ quên cột `sync_status`, default sai.
- Query mới lọc `status = 'ACTIVE'` nhưng dữ liệu cũ dùng `PENDING_SYNC`.
- Index/collation/foreign key assumptions thay đổi.
- App đang mở database ở account partition khác.
- Migration destructive làm mất unsynced drafts.

Test migration phải **mở database tạo theo schema cũ, chạy migration, kiểm rows/constraints, rồi chạy query của phiên bản mới**. Không dùng in-memory DB tạo trực tiếp schema mới để tuyên bố migration PASS.

### 11.5. Cache có thể cũ dù DB đúng

Kiểm chain:

~~~text
Server payload -> Mapper -> Local transaction -> DAO query
  -> Flow/StateFlow -> ViewModel -> UI filter -> Rendered list
~~~

Đặt evidence tại mỗi boundary. Nếu DB chứa row nhưng DAO Flow không emit, kiểm invalidation/collection scope. Nếu DAO trả row nhưng UI không render, kiểm filter/state mapping hoặc account context. “Xóa cache rồi hết lỗi” chỉ là workaround, **không chứng minh dữ liệu ban đầu corrupt**.

### 11.6. Revision conflict không phải “lỗi mạng”

Server trả `HTTP 409` vì revision mismatch. Nếu app tự retry request cũ rồi ghi đè, có thể mất chỉnh sửa. Cần policy merge/conflict UI, idempotency key và audit log. Test data A/B conflict, không map 409 thành “Thử lại khi có mạng”.

### 11.7. Timezone, timestamp và clock skew

`2026-12-15T10:00:00Z` là UTC instant; `2026-12-15 10:00` không có timezone là local datetime không xác định. So expiry/sync timestamps đúng `Instant`/`Date` với timezone/locale theo contract. Không dùng `System.currentTimeMillis` của thiết bị để quyết định bản server mới hơn khi clock skew chưa được kiểm.

### 11.8. Number formats và Unicode

Ở locale vi-VN, dấu phẩy thập phân phổ biến trong UI. Parse JSON number **không phụ thuộc locale UI**. Kiểm Unicode normalization với tên, sorting/collation, email/phone country handling và RTL layout nếu app hỗ trợ. Đừng assume chuỗi ASCII trong input người dùng.

### 11.9. File attachment và database không atomically đồng nhất

Copy ảnh sang filesystem và ghi metadata vào SQLite/Core Data thường là **hai nguồn lưu trữ khác nhau**; một DB transaction không rollback việc copy file tự động. Test crash tại từng điểm:

1. File chưa copy.
2. File copy xong, DB chưa commit.
3. DB đã commit, file rename chưa xong.
4. Outbox đã tạo, app bị kill.

Cần recovery/garbage collection/ref count/temp file strategy; không gán “SDK camera lỗi” khi ảnh bị mồ côi do app crash giữa hai thao tác.

### 11.10. Bằng chứng dữ liệu phải có nguồn gốc

Khi QA gửi CSV/JSON, ghi checksum, schema version, generation method, redaction và expected values. Nếu không thể tái hiện data production vì privacy, tạo **synthetic equivalent** giữ chính thuộc tính gây bug (null, length, encoding, revision) mà không giữ PII.

## 12. Khác biệt Android/iOS, phiên bản OS và phần cứng

### 12.1. “Android API level” không mô tả toàn bộ máy

Hai thiết bị cùng API có thể khác OEM ROM, security patch, Google Play services, WebView, keyboard/IME, memory class, CPU ABI, display density, camera HAL, power manager và driver. **API level là một biến, không phải toàn bộ device profile.**

### 12.2. Compatibility behavior changes

Android có thay đổi ảnh hưởng **mọi app** và thay đổi chỉ áp dụng theo **targetSdkVersion**. Android compatibility framework cho phép bật/tắt một số thay đổi riêng lẻ để kiểm thử khi đáp ứng điều kiện debug; không coi mọi thay đổi mới là OS bug khi app chưa cập nhật contract.

### 12.3. Ma trận so sánh

| Cell | App | OS/API | Device | Data | Kết quả giả định |
| --- | --- | --- | --- | --- | --- |
| A | 1.8.1 | API 34 | Device A | D-01 | FAIL |
| B | 1.8.1 | API 36 | Device B | D-01 | PASS |
| C | 1.8.1 | API 34 | Emulator | D-01 | FAIL |
| D | 1.8.0 | API 34 | Device A | D-01 | PASS |
| E | 1.8.1 | API 34 | Device A | D-07 | FAIL |

Nếu emulator cùng API cũng FAIL, khả năng chỉ do OEM A giảm; build cũ PASS hỗ trợ regression hypothesis. Nhưng chưa cô lập nếu flags, migration, permission và SDK thay đổi cùng build.

### 12.4. iOS simulator và physical device

Simulator không tái tạo đầy đủ camera, thermal, GPU/codec, memory pressure, background scheduling hay các cảm biến. Lỗi chỉ ở iPhone thật cần so thêm model/OS khác với cùng build và fixture, không tự kết luận phần cứng bị lỗi.

### 12.5. Feature detection thay vì model blacklist

~~~kotlin
// Fragile: đừng mặc định OEM nào cũng lỗi.
if (Build.MANUFACTURER == "ExampleBrand") {
    disableHighResolution()
}
~~~

Ưu tiên kiểm camera capabilities/stream configuration, quyền, API availability. Workaround theo model chỉ nên dùng khi đã xác minh có lỗi cụ thể, giới hạn scope, có telemetry và kế hoạch gỡ workaround.

### 12.6. Foldable, tablet và density

Lỗi chỉ xuất hiện landscape/foldable có thể là layout constraints, lifecycle recreation, insets, multi-window, font scaling hoặc input method. Test cùng data qua window sizes trước khi đổ cho GPU.

### 12.7. Background restrictions

Android/iOS hạn chế tác vụ nền theo OS/version. Coroutine trong `viewModelScope` hay Swift `Task` không tự sống qua process death. Với hoạt động cần bền, dùng persistent outbox và platform-supported scheduling; nghiệm thu bằng device/system tests.

### 12.8. Thermal và resource pressure

Thermal throttling làm decode chậm có thể kích timeout policy app quá thấp, khiến một race lộ rõ hơn. OS condition là trigger, còn timeout/race là code-level cause. Ghi trạng thái battery saver/thermal khi có quyền và công cụ phù hợp.

### 12.9. Platform services độc lập OS

Android WebView và Play services có thể update mà không đổi API level. Nếu lỗi auth/web/map, ghi versions của các components này. Trên iOS, vendor frameworks/remote config vẫn có thể thay độc lập với OS.

### 12.10. Screenshot không chứng minh driver bug

Text bị cắt có thể do locale, font scale, safe area, layout hoặc keyboard. Kiểm layout hierarchy, constraint metrics và visual settings trước khi kết luận graphics driver.

## 13. Networking, auth và offline: ranh giới lỗi

### 13.1. HTTP status không quyết định thủ phạm

| Response | Cần phân biệt |
| --- | --- |
| `400` | Client payload sai contract hoặc backend validation regression |
| `401` | Token expiration, refresh flow, session mismatch |
| `403` | Authorization/tenant policy; khác permission camera |
| `404` | ID sai, endpoint version, resource đã xóa |
| `409` | Conflict revision/idempotency |
| `429` | Rate limiting, Retry-After, retry storm |
| `5xx` | Backend/dependency error, malformed/overload request |
| Timeout | Network/DNS/TLS, server slow, client deadline, background |

### 13.2. Trace request end-to-end

~~~text
UI -> validate -> requestId -> DNS/connect/TLS -> request
  -> backend receive -> DB commit -> response -> client parse
  -> local commit -> UI update
~~~

Khi timeout, cần biết **request có đến server và commit chưa**. Gửi lại POST không idempotent có thể tạo dữ liệu trùng khi response đầu bị mất.

### 13.3. Retry theo loại lỗi

Retry/backoff/jitter có thể hợp lý với transient 5xx/429/network, nhưng `409` cần conflict policy, `400` cần sửa payload, `401` cần session handling. Cancellation thường nên propagates, không kích một vòng retry độc lập ngoài lifecycle.

### 13.4. Local saved khác remote synced

~~~text
local.saved(op=7f21)   -> DB transaction committed
remote.synced(op=7f21) -> backend accepted/reconciled
~~~

Nếu app nói “Đã đồng bộ” ngay sau ghi local, đó là lỗi trạng thái/wording của app chứ không chỉ do offline.

### 13.5. External login callback

Redirect auth có thể bị ảnh hưởng deep link association, browser, scheme/host, nonce/state, session expiration hoặc app lifecycle. Test URI/callback replay và account binding. Đừng bỏ kiểm OAuth `state`/`nonce` để “fix” login.

### 13.6. Account switch khi request chưa xong

~~~text
t0 U7 requests INSP-204.
t1 U7 logout; U8 login.
t2 U7 response arrives.
~~~

Yêu cầu: không render/cache lẫn account, không lộ ảnh U7. Client job cancellation là lớp bảo vệ nhưng transport callback có thể đến muộn; cần session generation, tenant boundary và backend authZ.

### 13.7. TLS/certificate

Lỗi TLS chỉ ở một device có thể đến từ chain/trust store, clock skew, certificate pinning config, proxy/captive portal, OS support. Không tắt certificate verification để qua test. Thu **loại lỗi không chứa secret**, OS/network/time context.

### 13.8. Logging authentication phải an toàn

Không log bearer/refresh token, cookies, OAuth code, PKCE verifier hoặc full redirect URL chứa secrets. Có thể log reason enum, age bucket, operation ID và session generation đã redacted.

### 13.9. HTTP 200 nhưng dữ liệu sai

Server 200 không chứng minh UI đúng. Tách response schema, mapper, DB transaction, Flow invalidation, UI filter để tìm stage làm sai. Kiểm với synthetic payload, không lưu raw production response trong ticket.

## 14. Lifecycle, concurrency và cancellation

### 14.1. Bug chỉ sau rotate hoặc background

Activity/Fragment lifecycle, Compose recomposition và iOS scene lifecycle đều tạo cơ hội đăng ký lại listener. Một camera callback được đăng ký ở `onResume` nhưng không unregister đúng có thể trả **hai lần**, dẫn tới lưu cùng attachment hai lần. Test `resume → pause → resume` và đếm subscribers/owner.

### 14.2. Scope có owner rõ ràng

Hủy parent coroutine yêu cầu hủy children. `GlobalScope.launch` chỉ để “không bị hủy” dễ tạo orphan jobs, khiến response cũ update UI đã đóng. Swift `Task.detached` cũng cần được dùng có chủ đích với ownership/reconciliation rõ.

### 14.3. Cancellation không là lỗi mạng

Nếu `catch(Exception)` nuốt `CancellationException` rồi hiển thị “Không có Internet”, app có thể tạo retry lỗi thời. Unit test phải chứng minh cancellation propagates hoặc được chuyển đổi đúng boundary đã định nghĩa.

### 14.4. Swift Task cancellation cooperative

`Task.cancel()` không bảo đảm callback native bị xóa hoặc HTTP POST đã commit bị rollback. Kiểm task state ở suspension/checkpoints và dùng request generation/account guard cho kết quả tới muộn.

### 14.5. Race A/B cập nhật cùng revision

~~~text
Save A reads revision 7.
Save B reads revision 7.
B commits revision 8.
A finishes later, attempts revision 7.
~~~

Nếu app cho A ghi lại 7, đó là **race/version bug** có thể xảy ra nhiều hơn ở CPU/thiết bị khác. Cần optimistic compare-and-swap hoặc DB transaction condition, không vá bằng `delay(100)`.

### 14.6. Controlled race với CompletableDeferred

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class FakeVersionedRepository(startRevision: Int) {
    var currentRevision = startRevision
        private set

    suspend fun applyWhenNewer(next: Int) {
        if (next > currentRevision) {
            currentRevision = next
        }
    }
}

@Test
fun staleResponseDoesNotRollBackRevision() = runTest {
    val pendingA = CompletableDeferred<Int>()
    val pendingB = CompletableDeferred<Int>()
    val repo = FakeVersionedRepository(startRevision = 7)
    val a = async { repo.applyWhenNewer(pendingA.await()) }
    val b = async { repo.applyWhenNewer(pendingB.await()) }

    pendingB.complete(8)
    b.await()
    pendingA.complete(7)
    a.await()
    assertEquals(8, repo.currentRevision)
}
~~~

Fake này chạy trên scheduler test một luồng, **không chứng minh atomicity khi DB có hai writers trên nhiều threads/processes**. Integration test phải dùng conditional SQL update/transaction constraint thật. Nêu rõ phạm vi để tránh một test mock PASS che race production.

### 14.7. UI state chain

~~~text
Repository -> ViewModel/Observable state -> Screen model
  -> Compose/SwiftUI render -> Accessibility tree
~~~

Nếu DB đúng nhưng UI stale, đặt observation tại mỗi boundary để tìm stage không phát hoặc lọc sai state. Không kết luận “lỗi API” khi payload và DB đã đúng.

### 14.8. Process death khác coroutine cancellation

Khi process bị kill, không bảo đảm `finally` hoặc Swift `defer` trong task sẽ chạy. Với dữ liệu phải bền, commit trước thông báo success, lưu outbox và có startup recovery. Test forced process kill trong môi trường được phép, không chỉ test `cancelAndJoin`.

### 14.9. WorkManager/BGTask có policy riêng

Work bị trì hoãn do constraints/quota/battery chưa chắc là bug; ghi `WorkInfo` state, enqueue time, unique work policy và deadline business. iOS background execution có cửa sổ do OS cấp, không hứa một timer trong RAM sẽ chạy đúng phút. Với promise “sync eventually”, cần theo dõi backlog/reconciliation.

### 14.10. Hai thao tác Save sát nhau

Test một lần bấm, double-tap, hai process/network callbacks và resume sau crash. Nếu idempotency key gắn theo user action, chỉ một durable save/movement đúng; nếu hai edits thực sự khác nhau, phải có cách phân biệt và ordering đúng. Đừng khóa nút UI rồi cho rằng backend không thể nhận duplicate requests.

## 15. Permission, storage và OS policy

### 15.1. Permission denial không là thiết bị lỗi

App yêu cầu camera/location/notifications có thể nhận `DENIED`, `RESTRICTED` hoặc quyền giới hạn theo OS. Chẩn đoán phải kiểm:

- Manifest/Info.plist declared permissions/capabilities đúng.
- OS/runtime permission state thực.
- App handling cho granted/denied/revoked.
- “Only this time”/limited/approximate permissions nếu platform hỗ trợ.
- User đã tắt quyền trong Settings khi app đang background.

Nếu app crash khi user chọn Deny, đây thường là **app error handling bug** chứ không phải quyền hệ thống “sai”.

### 15.2. Scoped storage và file providers

Android content URIs có permission/stream lifetime riêng; không được giả URI là đường dẫn file truy cập vĩnh viễn. Với photo picker, lưu permission/copy ảnh theo documented contract; handle expired/missing URI sau restart. iOS Photos picker có provider/file transfer semantics riêng. FileNotFound sau restart có thể do **sai cách lưu URI**, không phải ảnh corrupt.

### 15.3. Permission mới theo targetSdk

Một build nâng target SDK có thể chịu behavior/permission changes khác. Thí nghiệm: cùng source/SDK versions, chỉ đổi target SDK khi công cụ hỗ trợ; kiểm logs và OS documentation. Không khẳng định mọi lỗi xuất hiện sau targetSdk upgrade đều do permission.

### 15.4. Foreground service/background type

Android có giới hạn foreground service theo API level và loại service. Một sync job hoạt động khi app foreground nhưng fail khi background có thể do service type/permission/launch restrictions hoặc do app thiếu outbox. Kiểm exception và OS policy từng version thay vì dùng một foreground service vô điều kiện để “giữ sống app”.

### 15.5. Notification permission

Android notification runtime permission ở versions hỗ trợ có thể làm app không gửi thông báo, nhưng **worker logic/DB commit có thể vẫn chạy**. Không gộp “không thấy notification” thành “sync job không chạy”. Tách `notification.posted`/`permission.granted` với `remote.synced`.

### 15.6. iOS entitlement/capability

App target/signing/entitlement khác giữa debug, TestFlight và App Store có thể làm Keychain, push notifications, App Groups, associated domains hoặc background modes khác nhau. Kiểm **provisioning profile/entitlements trên binary phát hành** và lỗi OS, không chỉ Xcode project setting.

### 15.7. Không dùng quyền cao để che bug

Không đề nghị người dùng bật root/jailbreak, tắt sandbox, cấp “All files access” không cần thiết, tắt TLS validation hoặc ép quyền vị trí chính xác để né bug. Sửa code theo principle of least privilege và fallback đúng nhu cầu.

### 15.8. Reset permission phải ghi lại trạng thái

Một test không tái hiện sau reinstall có thể vì app được cấp quyền khác, database sạch hoặc keychain state khác, không phải vì bug đã biến mất. Mỗi run cần ghi permission state, install type và dữ liệu còn tồn tại.

### 15.9. Tình huống quyền camera và UI

~~~text
Given: U7 mở INSP-204.
When: Tap "Thêm ảnh", chọn Deny trong system permission dialog.
Expected:
  - App không crash.
  - Draft còn trong DB/UI.
  - App nêu cách tiếp tục nếu không có ảnh hoặc mở Settings khi cần.
  - Không ghi attachment metadata giả đã thành công.
~~~

Kiểm trên Android/iOS riêng, vì permission prompts và SDK APIs khác nhau.

## 16. Camera, media, location và thiết bị cảm biến

### 16.1. Đường dữ liệu camera

~~~text
Permission -> Camera provider/session -> Frame/Image buffer
  -> Decode/rotate/resize -> Temporary file -> Durable file
  -> DB metadata -> UI thumbnail -> Sync worker
~~~

Crash ở cuối chain không nghĩa camera driver lỗi. Đặt event trace ở boundary và kiểm buffer ownership, file path, EXIF orientation, memory footprint và lifecycle.

### 16.2. Camera session contention

Nếu camera không mở sau khi app chuyển background, có thể vì camera resource đang bị app khác giữ, session chưa close hoặc OS policy. SDK đúng hợp đồng có thể trả unavailable. Test **open → background → foreground → retry** và kiểm error branch, không ép camera luôn sẵn sàng.

### 16.3. Ảnh lớn và OOM

Một JPEG 2 MiB có thể giải nén thành bitmap nhiều chục MiB tùy dimensions/pixel format. File size ≠ decoded heap footprint. Đo width/height, decode sample/downscale, memory class, bitmap ownership. Nếu app decode full-size trên main thread, có thể gây jank/ANR/OOM ở máy RAM thấp.

### 16.4. EXIF/format/codec

Ảnh có EXIF orientation, HEIC/HEIF hoặc codec capability khác giữa OS/devices. Nếu decoder throw, test cùng file trên nhiều versions, kiểm library capability và fallback. **Không tự đổi đuôi file từ HEIC sang JPG** như thể convert format thật.

### 16.5. Media playback

Video không phát ở thiết bị A có thể do codec unsupported, DRM, file corrupt, permissions, network hoặc decoding resource. Phân biệt MediaCodec/AVPlayer error code, content profile, OS support và data fixture. Kiểm alternative stream/quality và fallback, không hardcode model chỉ dựa một lỗi.

### 16.6. Location có nhiều độ chính xác

GPS không fix trong nhà không chứng minh SDK location bug. Ghi: permission precise/approximate, location services on/off, mock locations, connectivity, accuracy radius, timeout và environment. Nếu business cần một điểm gần đúng, đừng chặn toàn bộ màn khi user chỉ cấp approximate location nếu policy cho phép.

### 16.7. Sensor không có trên mọi model

Không giả mọi máy có gyroscope/barometer/NFC/biometrics. Dùng capability checks và UI fallback; một `null` từ sensor manager có thể là **thiết bị không hỗ trợ feature**, không phải crash-worthy error.

### 16.8. Device rotation và foldable

App có thể recreate screen trong lúc camera callback pending; nếu callback giữ Activity cũ, memory leak hoặc stale update. Test resize/rotate khi capture và dialog mở, assert listener closed và result delivered đúng owner.

### 16.9. Permission khác hardware capability

Có camera phần cứng nhưng chưa có quyền là hai điều khác nhau. Có location permission nhưng không có fix cũng khác. Log error codes rõ: `PERMISSION_DENIED`, `DEVICE_UNAVAILABLE`, `TIMEOUT`, `UNSUPPORTED_CAPABILITY`, `INVALID_INPUT`.

### 16.10. SDK camera là dependency cần quan sát

Nếu crash chỉ ở bản SDK mới, chạy SDK sample/minimal repro; nhưng giữ fixture, OS và settings đồng nhất. Khi có issue upstream đã xác nhận, pin version và cân nhắc mitigation, không biến workaround thành chặn vĩnh viễn cho cả OEM.

## 17. Memory, CPU, battery và latency

### 17.1. Memory leak không đồng nghĩa OOM

**OOM** là triệu chứng không cấp được memory, có thể do dữ liệu lớn hoặc pressure; **leak** là object không còn cần nhưng vẫn được giữ qua reference. Một decode ảnh 100 MiB có thể gây OOM dù không leak; một Activity leak nhỏ có thể làm app chậm dần qua hàng giờ. Test heap snapshots sau các vòng mở/đóng màn, theo dõi retained objects và triggers cụ thể.

### 17.2. Android memory tools

Android Studio **Memory Profiler**/heap dump giúp nhìn allocations và references; `dumpsys meminfo`/system stats cho bức tranh process; `ApplicationExitInfo` cung cấp lý do exit nếu có. Khi suspect NDK heap, cần native-aware tools; Java heap nhỏ không bảo đảm native buffers không phình.

### 17.3. iOS Instruments

**Allocations/Leaks** hỗ trợ tìm retained objects/leaks, **Time Profiler** cho CPU, **Hangs/System Trace** (tên template tùy Xcode) cho response time, và diagnostics/MetricKit bổ trợ production. Một sample stack trong `libsystem` không đủ để blame OS; xem call chain và work owner.

### 17.4. CPU/Main thread

Parsing JSON lớn, image decoding, synchronous I/O hoặc expensive Compose recomposition có thể block Main. Nếu ứng dụng mượt trên emulator mạnh nhưng đơ trên device RAM/CPU thấp, test release-like build với fixture lớn và đo **CPU trace, frame timeline, disk I/O**, không kết luận “thiết bị yếu nên không sửa”.

### 17.5. Battery drain

Nguyên nhân có thể do polling liên tục, GPS high accuracy không cần thiết, runaway retry, wakelock giữ lâu hoặc background sync không đúng constraints. Hãy so **baseline cùng điều kiện mạng/screen/brightness/công việc** trước khi kết luận SDK ngốn pin.

### 17.6. Network retry storm

Một lỗi HTTP 500 kéo theo retry ở repository, SDK network client và WorkManager cùng lúc có thể nhân số requests. Ghi retry layer, backoff, jitter, attempt number và idempotency key. So request count ở cả client/backend; không dựa chỉ battery graph.

### 17.7. Timeout quá ngắn theo môi trường

Network 800 ms trên Wi-Fi nhanh, 10 s trên mạng yếu. Timeout 1 s có thể đúng với search gợi ý nhưng không phù hợp upload ảnh. Tách **connect/read/write/overall deadline**, business SLA và nền tảng thực. Không dùng một timeout toàn app để “fix” mọi fail.

### 17.8. Các chỉ số nên quan sát

| Metric | Đọc cùng | Tránh nhầm |
| --- | --- | --- |
| Cold start p95 | OS/device cohort, storage state | One-off profiler run |
| App memory peak | Heap/native/graphics, device RAM | Leak confirmed |
| ANR rate | Denominator, release, OS, OEM | Jank count |
| Crash-free sessions | App version + symbol coverage | Device crash-free users |
| DB commit latency | Operation and row count | Network latency |
| Sync backlog age | Worker constraints, network, outbox | Push notification delivery |
| Attachment decode duration | Dimensions/codec/ABI | JPEG compressed size |

### 17.9. Không dùng debug build để kết luận production performance

Debug instrumentation, logging và lack of compiler optimizations ảnh hưởng timing/memory. Phân tích với **profileable/release-like configuration** có symbols đúng; ghi variant. Không bỏ hết crash logging/validation chỉ để benchmark.

### 17.10. Tách performance regression khỏi nguyên nhân

“P95 start tăng từ 900 ms lên 1.5 s sau update” là triệu chứng có thể đo; nguyên nhân có thể initialization mới, SDK startup, DB migration, feature flag hoặc OS. Cần trace span theo stage và controlled experiment thay vì kết luận SDK chỉ vì thêm dependency.

## 18. Thiết kế thí nghiệm cô lập nguyên nhân

### 18.1. Ma trận 2×2 app và data

| | Dữ liệu hợp lệ D-01 | Dữ liệu lạ D-07 |
| --- | --- | --- |
| Build 1.8.0 | PASS | PASS |
| Build 1.8.1 | PASS | FAIL |

Mẫu giả định hỗ trợ **tương tác giữa build mới và input D-07**; không đủ chứng minh D-07 “hỏng” hay build mới “vô dụng”. Dùng minimal repro và inspect code changes trong decode/mapping.

### 18.2. Ma trận 2×2 SDK và OS

| | OS A | OS B |
| --- | --- | --- |
| SDK 5.1 | PASS | PASS |
| SDK 5.2 | FAIL | PASS |

Tương tác SDK 5.2 × OS A gợi ý compatibility issue. Trước khi báo vendor, xác minh app adapter/input/permission/ABI/release shrinker ở hai cells và kiểm sample tối giản. Thêm OS A emulator/physical control để giảm sai lệch.

### 18.3. Binary search regressions

Nếu bug bắt đầu giữa builds 1.8.0 và 1.8.1 với nhiều commits, `git bisect` trên **test tái hiện đáng tin** có thể khoanh commit. Nhưng nếu mỗi run chỉ fail 20% ngẫu nhiên, bisect có thể cho kết luận sai. Dùng stress harness, sample đủ và ghi uncertainty.

### 18.4. Feature flag thí nghiệm an toàn

Tắt `image_transcode_v2` có thể giảm crash, nhưng cần kiểm ảnh được lưu đúng và không tạo dữ liệu mồ côi. Flag chỉ là mitigation; việc user không còn thấy crash không chứng minh pipeline data consistency.

### 18.5. A/B trên thiết bị thật

Nếu dự kiến chỉ một OS bị ảnh hưởng, hãy giữ build/SDK/data cố định; khi không thể trên cùng phần cứng, ghi các yếu tố khác (RAM, graphics, locale, permission). Có thể dùng **paired runs** theo fixture và nhiều thử nghiệm để tránh nhầm effects.

### 18.6. Fault injection

Chèn lỗi ở boundary có kiểm soát:

~~~text
FI-01: DB write throws before commit.
FI-02: Process killed immediately after commit.
FI-03: Response timeout after server committed.
FI-04: File copy succeeds, metadata insert fails.
FI-05: SDK callback returns after account logout.
FI-06: Network swaps Wi-Fi -> cellular mid-upload.
FI-07: Permission revoked while app background.
FI-08: Fake decoder fails for corrupt EXIF.
~~~

Test phải assert **invariants**: không báo đã lưu khi chưa commit, không mất draft đã commit, không double-write, không lộ dữ liệu U7, có cleanup/recovery sau crash.

### 18.7. Negative controls

Nếu nghi `PENDING_SYNC` filter, test cùng row chỉ đổi `sync_status`; nếu nghi EXIF, test cùng image pixels có/không có EXIF; nếu nghi OS permission, test granted vs denied trên cùng build. Negative control làm root-cause confidence mạnh hơn so “thử lại có vẻ hết”.

### 18.8. Lỗi khó tái hiện

Thay vì thêm sleep:

- Đưa `CompletableDeferred`/virtual scheduler vào unit concurrency tests.
- Inject DB delay/failure và fake response order.
- Stress lifecycle nhiều vòng có log event IDs.
- Chạy release-like test trên hardware trong kiểm soát.
- Ghi sampling và denominator; không tạo data production nhạy cảm.

### 18.9. Thí nghiệm không được làm hại sản xuất

Không force kill app khách hàng, xóa production DB, làm hỏng thật dữ liệu hoặc tắt TLS validation để chứng minh giả thuyết. Sử dụng test environment/synthetic fixtures, opt-in instrumentation và rollout guard.

### 18.10. Thang mức tin cậy kết luận

| Mức | Câu viết đúng |
| --- | --- |
| Unknown | “Chưa xác định nguyên nhân, có 3 giả thuyết cần thử.” |
| Plausible | “Log cho thấy thiếu commit trước navigation, nhưng chưa có control.” |
| Strong | “Tái hiện có/không có fault, cùng build và dữ liệu, 20/20 vs 0/20.” |
| Confirmed within scope | “Root cause là UI báo thành công trước DB transaction; test fail trước, pass sau fix và kiểm crash recovery.” |

**Không dùng từ “confirmed” cho mọi OS/device chỉ vì một test fixture pass.** Ghi phạm vi đã kiểm và rủi ro còn lại.

## 19. Test harness chẩn đoán và kiểm dữ liệu bền vững

### 19.1. Fake API không thay real integration

Một fake trả error enum, delay, cancellation và response lặp giúp kiểm app error mapping. Nhưng không chứng minh SDK thật tuân contract, database thật rollback hoặc WorkManager được OS chạy. Tách test tiers.

### 19.2. Fake versioned repository độc lập

~~~kotlin
class DiagnosticVersionedRepository(startRevision: Int) {
    var currentRevision: Int = startRevision
        private set

    suspend fun applyWhenNewer(nextRevision: Int): Boolean {
        if (nextRevision <= currentRevision) return false
        currentRevision = nextRevision
        return true
    }
}
~~~

Trong test single scheduler, fake bảo đảm **điều kiện version**; production cần atomic conditional update/transaction để tránh race giữa threads/processes. Đừng copy fake vào Room layer như implementation thật.

### 19.3. Kiểm app không báo success trước commit

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun saveWaitsForDurableCommit() = runTest {
    val commitGate = CompletableDeferred<Unit>()
    var uiStatus = "editing"
    val save = async {
        uiStatus = "saving"
        commitGate.await()  // Fake DB commit controlled by test.
        uiStatus = "saved_local"
    }

    runCurrent() // Cho child chạy tới điểm chờ commit.
    assertEquals("saving", uiStatus)
    commitGate.complete(Unit)
    save.await()
    assertEquals("saved_local", uiStatus)
}
~~~

**Lưu ý:** với `runTest`/`StandardTestDispatcher` mặc định, `async` không chạy ngay khi tạo. `runCurrent()` ở mẫu trên là bắt buộc để assert `saving` khi task đã tới điểm chờ commit. Tầng integration còn phải kiểm row/outbox thật và persistence sau process recreation.

### 19.4. SQL conditional revision

~~~sql
UPDATE inspection
SET server_revision = :incoming_revision,
    title = :incoming_title
WHERE id = :inspection_id
  AND account_id = :account_id
  AND server_revision < :incoming_revision;
~~~

Kiểm affected row count; với schema null revisions, conflict/draft policy cần xử lý riêng. Câu SQL mang ý nghĩa minh họa cho **server revision monotonic**, không phải tự hợp thức hóa overwrite local unsynced draft.

### 19.5. DB + outbox atomicity

~~~text
BEGIN TRANSACTION
  Upsert inspection draft U7/INSP-204 with local revision.
  Insert outbox event with unique operation_id.
COMMIT

Only after COMMIT:
  update UI -> "saved_local"
  request background sync
~~~

Nếu file attachments nằm ngoài DB, có thêm temp-file/rename/recovery strategy. Không giả DB transaction rollback file copy.

### 19.6. Test process death cần tier khác

Unit test with fake DB chứng minh thứ tự gọi; Room/Core Data integration chứng minh transaction/constraints; Android/iOS device/process recreation test chứng minh persistence/restore under OS lifecycle. **Không nâng unit result thành device evidence**.

### 19.7. Một build có thể nhiều symbols

Đối với Android R8 mapping và native debug symbols, iOS dSYM, lưu artifacts theo **versionCode/build ID, ABI/UUID, distribution variant**, không chỉ tên release. Khi crash arrive muộn từ phiên bản cũ, symbols cũ vẫn cần.

## 20. Quy trình xử lý sự cố trong đội phát triển

### 20.1. Triage trước khi sửa

1. Xác định **mức độ tác động**: crash blocker, mất dữ liệu, lộ dữ liệu, performance, cosmetic.
2. Ghi affected cohorts: app build, OS, device, geography nếu có dữ liệu được phép.
3. Xác nhận triệu chứng và các phiên bản xuất hiện lần đầu.
4. Thu minimum evidence; không reset thiết bị trước khi thu thông tin cần thiết.
5. Xây một hoặc vài hypotheses có thể bác bỏ.
6. Cân nhắc rollback/feature flag để giảm ảnh hưởng ngay.
7. Thí nghiệm có control, ghi kết quả và uncertainty.
8. Chọn fix nhỏ nhất đáp ứng invariant.
9. Thêm regression tests ở đúng tier.
10. Theo dõi crash/ANR/data consistency sau rollout, không kết luận khỏi bệnh chỉ vì issue count bằng 0 trong thời gian ngắn.

### 20.2. Phân loại mức độ nghiêm trọng

| Severity | Ví dụ | Hành động |
| --- | --- | --- |
| SEV-1 | Mất draft sau người dùng thấy “Đã lưu”, cross-account leak | Mitigate nhanh, điều tra ưu tiên, data recovery |
| SEV-2 | Crash diện rộng trên một OS/camera path quan trọng | Rollback/disable feature nếu cần, ưu tiên fix |
| SEV-3 | Một số ảnh không decode được nhưng có fallback | Có workaround, fix có kiểm thử |
| SEV-4 | Text UI cắt ở một layout hiếm không chặn nghiệp vụ | Backlog, kiểm severity thực |

Severity dựa **hậu quả và phạm vi**, không chỉ số crash. Một data loss không crash có thể nghiêm trọng hơn một crash tự phục hồi.

### 20.3. Owner và escalation

- **Mobile app team:** UI state, lifecycle, data mapping, adapter.
- **SDK integration owner:** vendor reproducer, version matrix, contract.
- **Backend/data team:** payload schema, server revision, idempotency, authZ.
- **QA/device lab:** reproducibility matrix, OS/firmware, sensor/hardware.
- **Security/privacy:** cross-account exposure, secrets trong logs, access control.
- **Release/ops:** rollout, rollback, crash/ANR monitoring, feature flags.

Không dùng ticket “SDK lỗi, giao vendor” để đóng trách nhiệm **mitigation và bảo vệ dữ liệu** phía ứng dụng.

### 20.4. Mitigation khác root fix

Nếu chức năng crop ảnh làm crash trên một OS, có thể tắt qua feature flag; đây là giảm tác động. Root fix có thể là ownership bitmap, SDK update hoặc dữ liệu. Cần xác định người dùng vẫn có thể lưu phiếu không ảnh hoặc chọn file khác; mitigation không được tự làm mất dữ liệu.

### 20.5. Kiểm phục hồi dữ liệu

Khi đã xảy ra data loss, cần kiểm:

- Draft thật sự bị xóa hay chỉ bị filter/ẩn?
- Outbox có event chưa sync, có replay an toàn không?
- Có bản local backup hợp lệ, tenant đúng, encryption key còn không?
- Server đã nhận save nhưng client mất acknowledgment không?
- Duplicate/retry có thể gây ghi đè dữ liệu khác không?

Không chạy script sửa DB thủ công trên thiết bị người dùng nếu thiếu quyền và audit; có thể phá bằng chứng và tính nhất quán.

### 20.6. Theo dõi sau release

Chia cohort theo build, OS, model, SDK feature flag và symptom type. Kiểm **rate với denominator**, không chỉ issue count. Nếu 1.8.2 được rollout 5% users, chưa thể so số crash tuyệt đối với 1.8.1 ở 95% users rồi nói cải thiện 95%.

### 20.7. Definition of Done

Một issue chỉ “verified fixed” khi có: reproduction ban đầu hoặc evidence đủ, causal hypothesis mạnh, fix được review, regression tests phù hợp, manual/device tests cho đường chính, crash/data consistency monitoring sau rollout và known limitations ghi rõ.

## 21. Tám case study phân loại nguyên nhân

### 21.1. Case A — App code: UI báo lưu trước DB commit

**Triệu chứng:** INSP-204 biến mất sau restart, nhất là khi nhấn Home ngay sau Save.

**Evidence:**

~~~text
t+0 save.start
t+10 ui.toast("Đã lưu")
t+40 db.transaction.start
t+45 process terminated
no db.transaction.committed
~~~

**Dự đoán:** Nếu chờ transaction commit trước navigation/status, hành vi không còn mất draft khi restart sau thông báo success.

**Control:** Dùng fake DB delay trên mọi OS; không cần camera.

**Fix:** UI state machine `Editing → Saving → SavedLocal` sau durable commit; outbox cùng transaction; rollback trạng thái về lỗi khi DB fail.

**Test:** Unit với CompletableDeferred; Room/Core Data transaction integration; forced process death after commit trên device.

**Phân loại:** App logic/concurrency, OS termination là trigger.

### 21.2. Case B — SDK adapter: callback lặp khi resume

**Triệu chứng:** Hai attachments có cùng URI được tạo sau khi người dùng quay lại từ picker.

**Evidence:** Hai callback registration cùng owner; cùng callback ID được xử lý hai lần sau resume. SDK docs cho phép lifecycle registration nhưng app không unregister.

**Dự đoán:** Đảm bảo một active listener và idempotency key sẽ loại duplicate.

**Control:** Dùng fake SDK gửi đúng một event khi một listener và hai events khi listener bị đăng ký hai lần. Chạy test trên Android/iOS adapter nếu hai nền tảng có flow khác.

**Fix:** Register/unregister đúng owner, dedup theo purchase/attachment operation ID; không gọi “vendor SDK bug” nếu callback của SDK phù hợp contract.

**Phân loại:** App–SDK integration contract.

### 21.3. Case C — Data: migration ẩn bản ghi PENDING_SYNC

**Triệu chứng:** Sau upgrade 1.8.0→1.8.1, phiếu offline biến mất khỏi danh sách.

**Evidence:** DB vẫn có row INSP-204 `status=PENDING_SYNC`, query bản mới chỉ lọc `status=SYNCED`; clean install không tái hiện vì không có legacy unsynced rows.

**Dự đoán:** Sửa DAO query/mapper để gồm state hợp lệ sẽ hiện lại row mà không cần network.

**Test:** Migration từ v1 có pending row, query v2; account scoping U7; không destructive migration.

**Phân loại:** Data contract + app query regression, **không phải data bị xóa**.

### 21.4. Case D — Device/OS: camera capability khác

**Triệu chứng:** High-resolution capture không khả dụng ở Device A; Device B PASS.

**Evidence:** Camera capability/stream configurations khác, SDK trả unsupported combination. App trước đó chỉ kiểm camera present rồi gọi format/resolution cụ thể.

**Dự đoán:** Query supported combinations/fallback trước capture sẽ giảm lỗi mà vẫn có ảnh.

**Test:** Device capability matrix, no-camera emulator, denied permission, background resume; test supported format/resolution.

**Phân loại:** App capability assumption + platform device difference, không nhất thiết vendor defect.

### 21.5. Case E — iOS crash: EXC_BAD_ACCESS khi camera callback

**Triệu chứng:** Release-only crash ở iPhone thật sau khi dismiss capture screen.

**Evidence cần tìm:** Symbolicated crash report + dSYM đúng UUID, thread backtraces, lifetime of delegate/buffer, sanitizer/instruments reproduction. `EXC_BAD_ACCESS` gợi vấn đề truy cập bộ nhớ, **không tự chứng minh lỗi thư viện**.

**Dự đoán:** Dùng ownership đúng/cancel callbacks, giữ/đóng resources đúng, test repeated present/dismiss và late callback; khi dùng C/C++/Objective-C wrappers cần kiểm thread safety.

**Test:** Xcode Address/Thread Sanitizer khi áp dụng, loop 100 lần trên device test, crash reports sau fix.

**Phân loại:** Chưa xác định cho tới khi trace và minimal repro cho thấy lỗi nằm trong app, SDK hoặc integration; tránh premature blame.

### 21.6. Case F — Server state: HTTP timeout sau commit

**Triệu chứng:** User nhấn “Đồng bộ ngay” rồi thấy timeout; bấm lại tạo hai phiên bản phiếu.

**Evidence:** Backend log cho thấy request A đã commit, response mất; client retry request B với idempotency key khác.

**Dự đoán:** Giữ stable operation ID qua retry và server dedup sẽ ngăn duplicate.

**Fix:** Persist outbox/idempotency key, query operation status khi outcome unknown; UI không khẳng định thất bại hoàn toàn khi server có thể đã commit.

**Test:** Fake server commit-then-timeout, concurrent duplicate, process restart/retry.

**Phân loại:** Network là trigger, app/backend **idempotency contract** là root issue.

### 21.7. Case G — Android ANR do synchronous image decode

**Triệu chứng:** UI đông cứng khi mở chi tiết có ảnh lớn, nhất là máy memory thấp.

**Evidence:** ANR/system trace cho thấy Main gọi decode ảnh/I/O; kích thước bitmap giải nén cao dù file compressed nhỏ.

**Dự đoán:** Decode/downsample off Main, giới hạn pixels và dùng placeholder sẽ loại input dispatch block.

**Test:** Perfetto/Profiler traces, StrictMode, large-image fixture, UI responsiveness test và memory class matrix.

**Phân loại:** App performance/design; thiết bị chậm là điều kiện kích hoạt, không phải lý do bỏ qua.

### 21.8. Case H — Permissions và ký ứng dụng khác build

**Triệu chứng:** Push/device association hoạt động debug nhưng thất bại trên bản phân phối iOS.

**Evidence:** Entitlement/provisioning khác giữa archives, môi trường push sandbox/production không khớp, callback errors có code rõ.

**Dự đoán:** Kiểm signed entitlements/production endpoint và build-specific environment để xác định mismatch.

**Test:** TestFlight/release-like signed build, OS notification permissions, account mapping và backend environment.

**Phân loại:** Build configuration/SDK integration, không mặc định do iPhone model.

## 22. Ma trận 80 ca kiểm thử chẩn đoán và phân loại lỗi

Các hàng là **test specifications**, không phải kết quả test đã chạy. Mỗi ca phải có **platform, app/SDK/build/OS, fixture, reproduction steps, control, actual evidence và PASS/FAIL/NOT_RUN/BLOCKED**. Phần “PASS” là tiêu chí dự kiến, không phải xác nhận đã thực thi.

### 22.1. Phân loại và tái hiện (DIAG-01 đến DIAG-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| DIAG-01 | Bug report chỉ nói “app crash” | Triage yêu cầu build/device/steps, không gán root cause |
| DIAG-02 | App UI stale nhưng process sống | Phân loại state issue, không báo crash |
| DIAG-03 | Device A fail, B pass, cùng dữ liệu | Ghi khác biệt và kiểm control trước khi blame OEM |
| DIAG-04 | Cùng lỗi trên emulator cùng API | Giả thuyết “chỉ OEM” được xem xét lại |
| DIAG-05 | Lỗi chỉ với app 1.8.1 | Thử 1.8.0 cùng fixture, kiểm build flags khác |
| DIAG-06 | Lỗi chỉ data D-07 | Dùng D-01 làm negative control, tối thiểu hóa payload |
| DIAG-07 | Cùng lúc đổi SDK và target SDK | Không quy lỗi cho một biến khi chưa tách |
| DIAG-08 | Lỗi tái hiện 7/20 lần | Ghi count/denominator và confidence, không nói “always” |
| DIAG-09 | Symptom cần mitigation khẩn cấp | Rollback có audit trước khi E4, giữ evidence |
| DIAG-10 | Sau fix không crash một lần | Chưa ghi CONFIRMED toàn cohort; thêm hồi quy/monitor |
| DIAG-11 | Ticket chứa production token | Sanitization/privacy triage trước khi chia sẻ |
| DIAG-12 | Báo cáo chưa có actual result | Ghi NOT_RUN hoặc UNKNOWN, không điền PASS |

### 22.2. Android, crash/ANR và trace (DIAG-13 đến DIAG-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| DIAG-13 | Stack có `Caused by` SQLite exception | Kiểm cause chain, không chỉ top ViewModel frame |
| DIAG-14 | Release stack R8 obfuscated | Dùng mapping đúng build/version để giải mã |
| DIAG-15 | Native crash trên arm64 | Dùng native symbols đúng ABI/build ID, không chỉ R8 mapping |
| DIAG-16 | Android API >=30, process death | Kiểm `ApplicationExitInfo` và không coi low memory là crash |
| DIAG-17 | Main thread block disk I/O | StrictMode/trace phát hiện và fix async/architecture |
| DIAG-18 | ANR report main `nativePollOnce` | Kiểm dump timing/system context, không kết luận main idle là root |
| DIAG-19 | UI jank nhưng vẫn responsive | Đo frame/CPU, không ghi crash |
| DIAG-20 | ANR chỉ trên OEM A dưới tải | Kiểm system/resource/binder, không blame app/OS chưa có chứng cứ |
| DIAG-21 | `adb bugreport` từ device có PII | Consent/redaction/access đúng trước lưu artifact |
| DIAG-22 | Crash ở background worker | Xem worker thread/coroutine ownership và task stage |
| DIAG-23 | No crash, DB row mất sau restart | Kiểm commit/outbox và process exit reason |
| DIAG-24 | Play vitals khác Crashlytics count | So denominator, cohort, reporting coverage trước kết luận |

### 22.3. iOS, crash/dSYM và SDK (DIAG-25 đến DIAG-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| DIAG-25 | App Store crash chứa hex addresses | Lấy dSYM/archive đúng UUID và symbolicate |
| DIAG-26 | `EXC_BAD_ACCESS` ở SDK frame | Kiểm memory ownership/sanitizer, không kết luận vendor defect |
| DIAG-27 | iOS jetsam report | Phân biệt memory pressure termination và code exception |
| DIAG-28 | iOS UI hang | Dùng main-thread trace/Instruments, không gộp crash |
| DIAG-29 | Debug works, TestFlight fails | So entitlements/signing/build optimization/environment |
| DIAG-30 | Simulator pass, iPhone fails | Test capability/hardware/OS khác biệt có kiểm soát |
| DIAG-31 | MetricKit report không xuất hiện ngay | Kiểm delivery cadence/availability, không giả đã không có event |
| DIAG-32 | SDK callback vào sau khi screen đóng | App không update stale UI, cleanup callback owner |
| DIAG-33 | SDK error enum “unavailable” | App hiện fallback, không force unwrap crash |
| DIAG-34 | Nâng SDK có transitive version mới | Ghi lockfile/dependency graph, không nói SDK isolated |
| DIAG-35 | Crash chỉ với minified build | Kiểm R8 reflection/keep rules, mapping đúng |
| DIAG-36 | Native SDK thiếu ABI | Packaging/ABI evidence thay vì giả camera không hỗ trợ |

### 22.4. Dữ liệu, schema và cache (DIAG-37 đến DIAG-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| DIAG-37 | JSON pressure là `"120,5"` thay số | Contract/locale validation, không parse mù theo UI locale |
| DIAG-38 | Field required ID bị thiếu | Báo data contract error, không crash vô nghĩa |
| DIAG-39 | Duplicate row ID | DB uniqueness/upsert policy có test rõ |
| DIAG-40 | App nâng DB v1→v2 với pending draft | Migration giữ row và outbox, đúng schema |
| DIAG-41 | Query v2 chỉ lấy SYNCED | Test phát hiện PENDING_SYNC bị lọc sai |
| DIAG-42 | DB có INSP-204, UI không có | Kiểm DAO Flow/ViewModel filter và account partition |
| DIAG-43 | Server revision 7 đến sau revision 8 | Không ghi lùi bản mới |
| DIAG-44 | Local draft chưa sync gặp remote update | Conflict policy bảo toàn local edits |
| DIAG-45 | File copy xong, DB insert fail | Recovery cleanup/repair không mất dữ liệu đã báo saved |
| DIAG-46 | DB commit xong nhưng file rename fail | Orphan/reference được phát hiện và xử lý |
| DIAG-47 | Cache thuộc U7 sau logout | U8 không xem được U7 records/attachments |
| DIAG-48 | Timestamps khác timezone/clock skew | So instant/revision đúng contract, không theo string local |

### 22.5. Device/OS, permissions, media (DIAG-49 đến DIAG-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| DIAG-49 | API 34 fail, API 36 pass | So target SDK/behavior changes và build matrix |
| DIAG-50 | Cùng API trên OEM và emulator | Tách OEM-specific khỏi OS-common hypothesis |
| DIAG-51 | Permission camera denied | App giữ draft, có fallback, không crash |
| DIAG-52 | Runtime permission revoked trong background | Resume kiểm state mới, không dùng stale grant |
| DIAG-53 | Content URI không còn quyền sau restart | Contract/copy/persist permission được kiểm |
| DIAG-54 | iOS distribution entitlement khác debug | Signed archive/entitlements được đối chiếu |
| DIAG-55 | Camera high-resolution không supported | Feature detect và fallback định dạng hợp lệ |
| DIAG-56 | 2 MiB JPEG decode gây OOM | Đo dimensions/decoded heap, downsample |
| DIAG-57 | EXIF orientation lạ | Fixture cô lập EXIF; không blame model khi decoder/logic sai |
| DIAG-58 | Location approximate permission | UI/domain behavior phù hợp chính sách |
| DIAG-59 | Device không có sensor cần dùng | Capability check và alternative flow |
| DIAG-60 | Foldable landscape UI fail | Layout/insets/lifecycle tests, không mặc định driver bug |

### 22.6. Concurrency, mạng, performance (DIAG-61 đến DIAG-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| DIAG-61 | UI nói saved trước DB commit | Regression đỏ→xanh khi chờ durable commit |
| DIAG-62 | Process kill sau local commit | DB/outbox survive restart |
| DIAG-63 | Process kill trước commit | Không báo saved; retry/recovery policy rõ |
| DIAG-64 | Response A revision 7 sau B revision 8 | Conditional update chặn stale write |
| DIAG-65 | U7 logout, response U7 đến U8 | Không lộ data/account |
| DIAG-66 | HTTP POST commit rồi response timeout | Stable idempotency key qua retry |
| DIAG-67 | Network 429 với Retry-After | Client backoff hợp lệ, không retry storm |
| DIAG-68 | HTTP 409 conflict | Mở conflict resolution, không retry như network error |
| DIAG-69 | Main thread decode ảnh lớn | Chuyển work khỏi Main, Perf trace cải thiện |
| DIAG-70 | Memory peak cao sau nhiều opens | Phân biệt leak với intentional bitmap allocation |
| DIAG-71 | WorkManager chưa chạy vì constraints | Đánh giá scheduling đúng, không báo SDK broken |
| DIAG-72 | Cancel coroutine nhưng backend đã commit | Không giả rollback; reconciliation/idempotency đúng |

### 22.7. Incident response, security và chứng cứ (DIAG-73 đến DIAG-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| DIAG-73 | Log chứa bearer token/PII | Redact và giới hạn quyền/retention trước khi chia sẻ |
| DIAG-74 | Tạo synthetic repro từ payload production | Giữ shape gây bug, không giữ dữ liệu nhạy cảm |
| DIAG-75 | Test 5% staged rollout | So rate với denominator/cohort tương ứng |
| DIAG-76 | Feature flag tắt pipeline ảnh | Crash giảm, core save vẫn bền và ảnh không bị mồ côi |
| DIAG-77 | Root cause chưa đủ evidence | Ghi PLAUSIBLE/UNKNOWN, không CONFIRMED giả |
| DIAG-78 | Bug đã fix trong unit test nhưng không device | Ghi integration/device NOT_RUN, không giả release verified |
| DIAG-79 | R8 mapping/dSYM không khớp build | Không symbolicate sai; lấy artifacts đúng |
| DIAG-80 | Issue closed sau rollout | Có regression, monitor và documented residual risks |

### 22.8. Test case mẫu có khả năng bác bỏ giả thuyết

~~~text
Test: DIAG-41
Hypothesis H-C: UI query loại bỏ PENDING_SYNC từ DB.
Tier: Room/DAO integration + UI state test
Given:
  Synthetic DB contains:
    U7 / INSP-204 / PENDING_SYNC / localRevision=7
    U7 / INSP-310 / SYNCED / localRevision=2
When:
  Launch list query for U7 with no status filter selected.
Expect:
  Both INSP-204 and INSP-310 appear.
Negative control:
  Query with explicit filter SYNCED returns only INSP-310.
Diagnostic:
  If raw SQL returns 2 but UI returns 1, inspect mapping/UI filters.
Evidence:
  DB rows, query output, ViewModel state, version of test.
Status:
  PASS/FAIL/NOT_RUN, never auto-fill PASS from a description.
~~~

### 22.9. Đúng tầng mới đúng bằng chứng

Một fake SDK test có thể chứng minh error mapping; không chứng minh camera HAL của device. Một Room in-memory test có thể chứng minh SQL/transaction; không chứng minh process death persistence nếu teardown làm DB biến mất. Một screenshot có thể chứng minh UI state; không chứng minh server đã commit. **Chẩn đoán tốt nêu rõ “đã chứng minh gì” và “chưa chứng minh gì”**.

## 23. Những sai lầm thường gặp khi gỡ lỗi

**“Stack top ở thư viện thì thư viện có bug.”** Sai. App có thể gọi SDK sau khi object bị đóng, truyền input sai hoặc bỏ qua preconditions.

**“Chỉ một OEM gặp lỗi thì chắc OEM có bug.”** Không. Race, timing, ABI, target SDK, font scaling và memory condition có thể làm lộ lỗi app.

**“Không tái hiện trên emulator nên production user sai.”** Không. Emulator không có đủ hardware/OS conditions của physical device.

**“Chỉ xảy ra production thì không thể test.”** Có thể dùng release-like build, synthetic fixture, remote config, symbols, device lab và sanitized telemetry.

**“Một dòng NullPointerException là nguyên nhân gốc.”** Không. Cần biết data source/ownership nào làm giá trị null.

**“Crash type là đủ để phân loại root cause.”** Không. Cùng exception type có thể từ nhiều mã/data paths.

**“ANR nghĩa là mọi thread app bị chết.”** Không. Main/input responsiveness bị ảnh hưởng; process có thể vẫn sống.

**“Một Android ANR luôn có timeout đúng 5 giây.”** Không. Loại ANR và OS/OEM có timeouts khác nhau.

**“Main thread `nativePollOnce` chắc chắn chứng minh app không lỗi.”** Không. Dump có thể lấy quá muộn hoặc system load khác; cần trace context.

**“Chỉ thấy một iOS jetsam là app memory leak.”** Không. Jetsam là memory pressure termination; cần heap/allocations/traces để xác định leak.

**“iOS `EXC_BAD_ACCESS` luôn do SDK native.”** Không. Có thể từ app/bridge/ownership/concurrent memory access.

**“Release stack obfuscated thì đành bỏ.”** Không. Giữ R8 mapping đúng build, dSYM đúng UUID, native symbols đúng ABI.

**“Dùng mapping/dSYM gần đúng cũng có ích.”** Nguy hiểm. Symbolicate sai có thể dẫn tới sửa sai code path.

**“Nếu một crash không vào Crashlytics thì không xảy ra.”** Không. Crash trước SDK initialization, opt-in, sampling và reporting coverage có thể khác.

**“Android vitals và Crashlytics crash rate phải bằng nhau.”** Không. Denominator, opt-in và nguồn events khác nhau.

**“App version bằng nhau nghĩa là binary giống nhau.”** Không. Build number, variant, signing, feature flag và server environment có thể khác.

**“SDK version không đổi thì integration không đổi.”** Không. Transitive dependencies, OS services và flags có thể thay.

**“Upgrade toàn bộ SDK rồi bug hết là đã tìm root cause.”** Không. Quá nhiều biến đồng thời; cần cô lập thay đổi.

**“R8 lỗi thì tắt shrinker vĩnh viễn.”** Không mặc định. Cần fix keep rules/serialization và test minified build.

**“Có camera permission thì camera luôn mở được.”** Không. Session contention, hardware capabilities và lifecycle vẫn quan trọng.

**“File ảnh 2 MiB chỉ cần 2 MiB RAM.”** Không. Decoded bitmap footprint phụ thuộc dimensions/pixel format.

**“Đổi .heic thành .jpg là convert format.”** Không. Phải decode/transcode thật với capability và error handling.

**“Lỗi chỉ trên một locale thì backend payload chắc hỏng.”** Không. App có thể dùng locale-dependent parser sai cho JSON number/timestamp.

**“HTTP 200 nghĩa là tất cả pipeline thành công.”** Không. Client parse/DB/UI mapping có thể fail sau response.

**“HTTP 409 là mạng chập chờn, retry vô hạn.”** Sai. Đây thường là conflict/idempotency cần xử lý theo domain.

**“Timeout nghĩa là server chưa nhận request.”** Không. Server có thể đã commit và response bị mất.

**“Cancel HTTP POST là rollback giao dịch server.”** Không. Cần idempotency/reconciliation.

**“Không có mạng nên mọi lỗi lưu offline là lỗi mạng.”** Không. Local DB/file/transaction vẫn có thể sai.

**“UI nói ‘Đã lưu’ chứng minh row đã commit.”** Không. Phải kiểm durable DB/outbox.

**“App còn sống nên dữ liệu lưu trong ViewModel đủ.”** Không. Process death xóa RAM.

**“`onDestroy()` luôn chạy trước Android process kill.”** Không. Không dựa vào callback cuối để commit critical data.

**“Đổi Activity orientation gây mất state là lỗi OS.”** Không. App cần state restoration đúng lifecycle.

**“Coroutine hủy rồi thì callback không thể đến nữa.”** Không. Native callback/transport có thể đã được enqueue hoặc task không cooperative.

**“`CancellationException` là lỗi mạng nên phải retry.”** Sai. Thường là tín hiệu scope không còn muốn công việc.

**“Một scheduler test chạy pass nghĩa là Room DB concurrency đúng.”** Không. Cần integration test cho transaction/locking thật.

**“Có cache row mà list không thấy tức database hỏng.”** Không. Query filter/UI state/account partition có thể ẩn.

**“Reinstall xong hết bug chứng minh fix.”** Không. Reinstall làm mất legacy DB state, permission và cache, có thể che migration bug.

**“Destructive migration được dùng để fix local data lỗi.”** Không đối với unsynced drafts quan trọng; có thể làm mất dữ liệu.

**“Xóa cache là root fix.”** Thường chỉ mitigation, chưa tìm vì sao cache stale hoặc partition sai.

**“Nếu data từ U7 hiển thị ở U8 thì chỉ là UI bug nhỏ.”** Không. Đây có thể là privacy/security incident cần ưu tiên.

**“Không cần log operation ID vì có timestamp.”** Khó tương quan async/network khi clocks lệch; operation ID giúp trace.

**“Raw auth token trong log cho debug nhanh hơn.”** Không an toàn. Dùng redacted reason codes và correlation IDs.

**“Chỉ có stack, không cần timeline.”** Không. Race, background và data loss cần biết thứ tự các stage.

**“Log không có transaction.committed nên transaction chắc chắn không commit.”** Không. Logs có thể bị sample/drop hoặc process chết trước flush; kiểm DB.

**“Một máy chạy ổn 10 lần là đủ chứng minh không flaky.”** Không. Tỉ lệ hiếm cần nhiều trials/fault injection.

**“Thêm Thread.sleep 2 giây để chờ async là fix.”** Không. Che race, làm chậm UI/CI và không bảo đảm ở device chậm.

**“Chỉ chạy debug build là đủ đánh giá performance.”** Không. Debugger/profiling overhead và compiler optimization có thể khác production.

**“Bật mọi StrictMode penalty trong production là tốt.”** Không. Debug policy cần kiểm tác động, privacy và performance.

**“Memory peak cao nghĩa là memory leak.”** Không. Có thể là allocation có chủ đích; phân biệt retained objects.

**“Bản Android mới luôn cùng target behavior với bản cũ.”** Không. Behavior changes có thể phụ thuộc target SDK.

**“Chỉ version Android là đủ biết WebView/Play services.”** Không. Một số components có thể update độc lập OS.

**“Bật All files access/root để hết lỗi permission.”** Không phù hợp least privilege và không sửa API contract.

**“Chỉ cần thiết bị flagship để test camera/codec.”** Không. Capability/memory/driver khác nhau; có target device matrix.

**“Issue SDK vendor đã báo không cần giữ regression app.”** Không. App vẫn cần mitigation/tests cho release compatibility.

**“Sửa crash xong là fix data loss.”** Không nhất thiết; verify transaction state và recovery riêng.

**“Crash count giảm ở rollout 5% là mức cải thiện 95%.”** Không. So rate với cohort/denominator cùng thời gian.

**“Bằng chứng yếu có thể ghi CONFIRMED vì cần đóng ticket.”** Không. Ghi uncertainty, verification tier và next experiment.

**“Nâng unit PASS thành device PASS cho nhanh.”** Không. Mỗi tier có phạm vi chứng cứ khác nhau.

### 23.1. Những câu hỏi cần hỏi khi có dấu hiệu thiết bị khác nhau

1. App binary/build flags có thực sự giống nhau không?
2. OS API và `targetSdkVersion`, permissions có khác?
3. SDK/WebView/Play services versions có khác?
4. Data fixture/DB schema/tenant có thật giống?
5. Input/locale/timezone/font scale/display size có giống?
6. Device resource pressure, free storage, thermal, battery saver có khác?
7. Lỗi có tái hiện trên emulator cùng API/physical khác OEM?
8. Có logs/trace cho **điểm khác biệt đầu tiên**, hay chỉ cùng symptom cuối?

### 23.2. Khi không thể xác định ngay

Báo cáo tốt vẫn có giá trị: “Root cause UNKNOWN; mitigation tắt crop ảnh, dữ liệu local không mất; cần thêm crash symbol file đúng archive và reproduce trên iOS device B”. Đừng bịa nguyên nhân để tạo cảm giác hoàn tất.

## 24. Checklist chẩn đoán, sửa lỗi và phát hành

### 24.1. Quy trình 20 bước

1. Ghi symptom theo lời user, không gắn root cause trước.
2. Xác định crash/ANR/hang/UI state/data loss/network/auth.
3. Chấm severity theo tác động, đặc biệt data loss và privacy.
4. Ghi build/OS/device/SDK/feature flag/locale/permissions.
5. Thu reproduction steps và synthetic fixture.
6. Tạo operation ID/timeline từ UI tới DB/backend.
7. Thu stack/ANR/termination report và symbols đúng build.
8. Kiểm logs an toàn, không chứa token/PII.
9. Tách 2–4 giả thuyết có thể bác bỏ.
10. Kiểm DB/data contract/tenant trước khi kết luận device bug.
11. Kiểm SDK documented preconditions và adapter behavior.
12. Kiểm OS compatibility/permission/capability thay đổi.
13. Thực hiện controlled experiment có negative control.
14. Tối thiểu hóa reproducer hoặc dùng fault injection.
15. Kiểm race, process death, idempotency và recovery.
16. Chọn mitigation khi severity cần, không chờ full root cause.
17. Sửa targeted code/config/data migration nhỏ nhất.
18. Viết unit/integration/device regression phù hợp.
19. Release theo staged rollout và theo dõi rate đúng denominator.
20. Đóng issue khi có evidence, residual risks và documentation.

### 24.2. Checklist chứng cứ ban đầu

- [ ] Symptom được ghi tách khỏi giả thuyết.
- [ ] Đã xác minh build number/commit/variant và app identity.
- [ ] Có OS/API, OEM/model, RAM/ABI nếu liên quan.
- [ ] Đã ghi locale/timezone, permission/network/foreground conditions.
- [ ] Fixture chứa ID/revision/status và input synthetic cần thiết.
- [ ] Có reproduction steps hoặc “cannot reproduce” với thông tin rõ.
- [ ] Có sanitized crash/ANR/device logs nếu symptom tương ứng.
- [ ] Có mapping/dSYM/native symbols đúng build khi cần.
- [ ] Có request/operation IDs để nối app và backend.
- [ ] Có dữ kiện numerator/denominator khi phát biểu tỉ lệ.

### 24.3. Checklist phân loại root cause

- [ ] Đã kiểm xem stack top có phải chỉ là surface của lỗi app.
- [ ] Đã đối chiếu SDK preconditions và exact versions.
- [ ] Đã kiểm account ownership, cache partition và local DB row.
- [ ] Đã kiểm API schema, nullable fields, locale/encoding, revision.
- [ ] Đã kiểm migration từ schema cũ nếu bug sau upgrade.
- [ ] Đã kiểm process death/cancellation và thứ tự durable commit.
- [ ] Đã kiểm OS policy/targetSdk/permissions theo version.
- [ ] Đã kiểm capability/ABI/memory class nếu chỉ một device.
- [ ] Có negative control và kết quả có thể bác bỏ hypothesis.
- [ ] Kết luận ghi mức tin cậy cùng giới hạn.

### 24.4. Checklist Android

- [ ] Logcat filter đúng package/process/time/op ID.
- [ ] Đã đọc `Caused by`/threads, không chỉ top frame.
- [ ] R8 mapping/native symbols đúng release artifact.
- [ ] Crash vs ANR vs LMK được phân biệt.
- [ ] `ApplicationExitInfo` được dùng khi API/support có dữ liệu.
- [ ] StrictMode/Profiler/ANR traces phù hợp symptom.
- [ ] Target SDK compatibility changes và platform services được kiểm.
- [ ] Room/outbox WorkManager evidence được xác minh ở đúng tier.

### 24.5. Checklist iOS

- [ ] Crash report symbolicated bằng dSYM đúng archive/UUID.
- [ ] Exception/termination reason và crashed thread được đọc.
- [ ] Jetsam/memory pressure khác unhandled crash.
- [ ] Instruments/sanitizers được chọn theo memory/CPU/hang.
- [ ] Xcode debug so với TestFlight/App Store signing/entitlements.
- [ ] MetricKit API/report delivery được xét theo OS version.
- [ ] Simulator vs physical device differences được ghi.
- [ ] Swift concurrency/scene lifecycle/permission được kiểm.

### 24.6. Checklist dữ liệu và privacy

- [ ] Không dùng raw production DB làm fixture chia sẻ.
- [ ] Không đưa token/PII/precise location vào log/ticket.
- [ ] Ảnh/attachments đã redacted hoặc tổng hợp.
- [ ] Migration không xóa unsynced drafts một cách mù quáng.
- [ ] Local file và DB metadata có recovery/cleanup strategy.
- [ ] Server 409/unknown outcomes được xử lý bằng version/idempotency.
- [ ] Account U7/U8 partition không rò dữ liệu.
- [ ] Artifacts có retention, access controls, owner.

### 24.7. Checklist regression và release

- [ ] Root fix có test đỏ trước xanh sau khi khả thi.
- [ ] App code tests: units cho branch/state/cancellation.
- [ ] Adapter tests: SDK errors/callback order/ABI/config khi cần.
- [ ] Data tests: schema/migration/golden fixture/locale.
- [ ] Device tests: OS/API/physical/simulator/permissions/battery.
- [ ] Process death/rollback/restart được kiểm khi dữ liệu cần bền.
- [ ] Regressions không phụ thuộc arbitrary sleep.
- [ ] Telemetry theo build, OS và symptom cohort.
- [ ] Rollback/feature flag có tiêu chí bật/tắt rõ.
- [ ] NOT_RUN/BLOCKED không biến thành PASS.

### 24.8. Tiêu chí hoàn tất một investigation

~~~text
Reproducible:
  Steps, fixture, build, environment, failure rate.
Evidence-based:
  Stack/data/trace + control, privacy-safe.
Causal:
  Root hypothesis challenged by targeted experiment.
Recoverable:
  No data loss, tenant leak, or duplicate writes after fix.
Platform-aware:
  App/SDK/data/device scope is stated explicitly.
Verified:
  Relevant unit, integration, device and rollout evidence.
Honest:
  Residual uncertainty and unrun checks recorded.
~~~

## 25. Bài tập thực hành độc lập

Các bài tập sau là **20 ca độc lập**. Chỉ sử dụng dữ kiện cho trong từng đề; không nhập kết quả/trạng thái từ bài khác. Mọi thiết bị, phiên bản, ID và log là synthetic fixtures. Trả lời theo mẫu: **Symptom → nhóm nguyên nhân khả dĩ → phép thử phân biệt → kết luận có mức tin cậy → test hồi quy**.

### Bài tập 1 — Stack trace nằm trong SDK

Log Android:

~~~text
FATAL EXCEPTION: main
java.lang.IllegalStateException: Buffer already closed
  at com.vendor.camera.ImageDecoder.decode(...)
  at com.example.inspection.PhotoAdapter.process(...)
~~~

App tự đóng `Image` trong `onStop`, nhưng callback decode vẫn đến sau `onStop`. Có được kết luận vendor SDK có bug ngay không? Nêu hai giả thuyết và test tối thiểu để tách ownership/cancellation của app khỏi SDK.

### Bài tập 2 — Build mới và một thiết bị

Trong cùng fixture D-01, build 1.8.0 PASS trên Device A API 34; 1.8.1 FAIL trên Device A API 34. Build 1.8.1 cũng FAIL trên emulator API 34 nhưng PASS trên Device B API 36. Những kết luận nào được hỗ trợ? Thí nghiệm tiếp theo nên thay một biến nào?

### Bài tập 3 — Mất phiếu sau background

Log:

~~~text
t+0 save.start
t+8 ui.toast("Đã lưu")
t+40 db.transaction.start
t+45 process terminated
NO db.transaction.committed
~~~

Tìm app invariant bị vi phạm, nêu fix và ba tầng test cần dùng. Có thể nói “OS kill process là root cause” không?

### Bài tập 4 — SQL query ẩn phiếu

Local DB chứa U7/INSP-204/`PENDING_SYNC` và U7/INSP-310/`SYNCED`. DAO query bản 1.8.1:

~~~sql
SELECT * FROM inspection
WHERE account_id='U7' AND sync_status='SYNCED';
~~~

Người dùng cho rằng phiếu bị xóa. Chứng minh lỗi ở đâu và viết expected result khi filter trạng thái không được bật. Có nên xóa toàn bộ DB để sửa?

### Bài tập 5 — Server revision đến sai thứ tự

Local INSP-204 có revision 7. Server response B revision 8 tới trước; response A revision 7 đến sau. Sau đó UI hiển thị revision 7. Lỗi thuộc nhóm nào, liên quan race thế nào? Hãy viết một điều kiện update SQL để không ghi lùi revision.

### Bài tập 6 — iOS crash thiếu symbols

TestFlight build 1207 có crash `EXC_BAD_ACCESS`, backtrace chỉ là addresses; nhóm chỉ còn dSYM từ build 1206. Có được dùng dSYM 1206 để kết luận dòng code gây lỗi? Cần thu những gì và dùng công cụ gì tiếp?

### Bài tập 7 — ANR hay network waiting?

User nói “app treo khi load phiếu”. Test 1: Main thread đang chờ disk decode, không nhận touch. Test 2: Main vẫn nhận touch, spinner quay mãi vì HTTP timeout không được xử lý. Phân loại hai triệu chứng và công cụ/evidence phù hợp; tại sao không gọi cả hai là ANR?

### Bài tập 8 — JSON với locale

Backend JSON trả `{"pressure":"120,5"}` dù API spec yêu cầu numeric `120.5`. App crash parse ở locale vi-VN nhưng PASS khi một developer sửa JSON thành `120.5`. Xác định lỗi contract và app defensive handling; tránh gắn cho locale/device root cause khi chưa kiểm.

### Bài tập 9 — Ảnh nhỏ nhưng OOM

JPEG 2 MiB có dimensions 8000×6000, decode bitmap RGBA 4 byte/pixel. Tính **ước lượng tối thiểu** dung lượng pixel buffer (MiB, không tính overhead), giải thích vì sao file size không bằng RAM và đề xuất test/fix. Giả sử 1 MiB = 1.048.576 byte.

### Bài tập 10 — WebView lỗi sau Android update

Một máy chạy Android API 34 hôm qua PASS đăng nhập WebView; hôm nay FAIL, OS/API vẫn 34. Play services/WebView tự cập nhật trong đêm. Cần thu phiên bản/điều kiện gì và tạo control thế nào để phân biệt OS, WebView, auth config và app code?

### Bài tập 11 — Callback lặp sau resume

App đăng ký một location listener mỗi lần `onResume`, không unregister ở `onPause`. Sau ba vòng mở/đóng màn, một location update dẫn tới ba bản ghi. Hãy xác định lỗi ownership, cách sửa và các assertions cho fake SDK/integration.

### Bài tập 12 — Permission denied sau nâng target

Build 1.8.1 nâng Android target SDK, camera permission được user chọn Deny nhưng app lập tức crash ở `bitmap!!`. Hãy tách trigger OS/permission, root app error và behavior mong muốn sau denial. Vì sao không nên yêu cầu user cấp “tất cả quyền” để sửa?

### Bài tập 13 — Timeout nhưng server đã commit

Client gửi POST save `operation_id=op-77`, server commit rồi response bị mất. Client tự sinh op-78 và retry, tạo duplicate. Nêu nguyên nhân gốc, fix idempotency và cách test network fault injection.

### Bài tập 14 — SDK nâng bản và R8

Android SDK 5.1→5.2; debug PASS nhưng release minified FAIL với `ClassNotFoundException`. Hãy thiết kế controlled experiment cô lập shrinker/keep rules khỏi SDK implementation. Có nên tắt toàn bộ R8 cho mọi release không?

### Bài tập 15 — Memory leak hay allocation lớn?

App mở màn ảnh 10 lần, memory peak tăng trong lúc decode nhưng trở về baseline sau GC; không có retained Activity qua heap dump. Một trường hợp khác, mỗi lần đóng màn vẫn giữ một Activity và callback. Phân biệt hai tình huống, công cụ đo và fix.

### Bài tập 16 — Location không trả fix

App được cấp quyền approximate location, thiết bị ở trong nhà và GPS không fix trong deadline 5 giây. UI nói “Không có GPS trên thiết bị”. Có thể kết luận hardware không hỗ trợ không? Nêu các biến điều tra và fallback phù hợp.

### Bài tập 17 — Metrics rollout

Build mới 1.8.2 rollout tới **500 daily active device-users** trong một ngày, có 10 user-perceived ANRs. Build cũ 1.8.1 có **9.500 daily active device-users**, 95 user-perceived ANRs cùng thời gian và định nghĩa. Tính tỉ lệ mỗi build; có được nói build mới tốt hơn vì 10 nhỏ hơn 95 không? Nêu giới hạn thống kê.

### Bài tập 18 — Swift crash khi dismiss camera

Một app iOS release-only crash `EXC_BAD_ACCESS` khi đóng camera sheet. Stack top thuộc vendor framework; `dSYM` khớp archive. Phương án điều tra bằng Instruments/sanitizers, lifetime/ownership và SDK minimal reproducer như thế nào? Khi nào mới nói vendor SDK có bug?

### Bài tập 19 — Account switch và data privacy

U7 đang xem INSP-204 thì logout; U8 login. Response cũ cho U7 về muộn, UI U8 hiển thị ảnh INSP-204. Phân loại severity và lớp nguyên nhân; cần kiểm ở UI, repository/cache partition và backend authorization như thế nào?

### Bài tập 20 — Lập kế hoạch chẩn đoán 12 ca

Thiết kế ít nhất **12 Given–When–Then tests** để phân biệt:

- App code/lifecycle/race và durable local commit.
- SDK callback/contract/version/ABI/shrinker.
- Data schema/null/revision/migration/tenant.
- Device OS/permissions/capabilities/low memory.
- Android crash vs ANR vs jank.
- iOS crash/dSYM vs jetsam/hang.
- HTTP timeout/unknown server outcome.
- Rollout metrics, privacy-safe logs và NOT_RUN evidence.

Với mỗi test, ghi **build, environment, synthetic fixture, control variable, expected, actual evidence, failure rate, tier và result**. Không tuyên bố đã chạy trên thiết bị nếu chỉ lập kế hoạch hoặc dùng fake.

## 26. Gợi ý đáp án và tự đối chiếu

<details>
<summary>Mở đáp án 20 bài tập</summary>

**Bài 1 — SDK stack.** Stack trong SDK là bề mặt crash. H1: app đóng `Image` trước khi decoder hoàn thành, vi phạm ownership/lifecycle. H2: SDK gọi callback sau khi documented cancellation/close guarantee và có defect. Thử: cùng valid image, controlled late callback, không close sớm vs close sớm; kiểm docs SDK, register/unregister, minimal SDK sample. Nếu không tái hiện khi app giữ lifetime đúng, lỗi app integration được hỗ trợ mạnh; vendor root cần thêm evidence.

**Bài 2 — Build và OS.** 1.8.1 fail trên Device A và emulator cùng API 34, PASS API 36, nên giả thuyết **khác API/target behavior hoặc app regression tương tác API** đáng thử hơn một lỗi chỉ OEM. Cùng device, build cũ PASS gợi regression. Giữ app/SDK/data/flags, kiểm Android behavior change toggles, logs/permissions; cần kiểm targetSdk/versionConfig trước khi nói OS 34 có bug. Không đủ bằng chứng chọn một root duy nhất.

**Bài 3 — Local commit.** App vi phạm invariant **không thông báo đã lưu trước durable transaction**. Fix: await atomic DB+outbox commit rồi mới chuyển UI sang SavedLocal/navigate, lỗi DB trả SavingFailed không giả success. Test: unit fake gate có `runCurrent`/Deferred, DB integration transaction rollback/commit, device process death trước và sau commit. OS kill là **trigger**, việc báo success sớm và chưa persist là app design bug.

**Bài 4 — DAO filter.** Row không bị xóa: raw DB vẫn có INSP-204/PENDING_SYNC. Query mặc định bị lọc `SYNCED` sai nếu màn yêu cầu xem tất cả phiếu. Expected no explicit status filter: **INSP-204 và INSP-310** cho U7; khi chọn SYNCED chỉ INSP-310. Fix query/mapper/UI filter và migration regression. **Không xóa DB**, vì unsynced draft có thể mất vĩnh viễn.

**Bài 5 — Revision.** Lỗi **app concurrency/state và data version contract**. Dùng conditional update:

~~~sql
UPDATE inspection
SET server_revision = :incoming_revision
WHERE id = :id
  AND account_id = :account_id
  AND server_revision < :incoming_revision;
~~~

Assert affected row count, test B=8 trước A=7 và final revision 8; nếu có local draft chưa sync phải áp conflict policy khác thay vì overwrite âm thầm.

**Bài 6 — dSYM.** Không dùng symbols build 1206 để kết luận crash của 1207; mapping sai có thể chỉ vào code line khác. Lấy **archive/dSYM build 1207 đúng UUID**, report đầy đủ từ TestFlight/device/Xcode, exception/termination, all thread stacks. Dùng Xcode Crash organizer/devices, symbolication và Instruments/sanitizers khi tái hiện. Có thể vẫn chưa biết root cause nếu report không đủ.

**Bài 7 — ANR vs spinner.** Test 1: Main blocked by disk decode, có thể gây Android ANR hoặc UI hang; đo thread/ANR trace, StrictMode, CPU profiler. Test 2: Main còn responsive, spinner waiting indefinitely vì timeout/error handling; cần event/network state/UI timeout tests. Không gọi cả hai là ANR khi cái thứ hai không có bằng chứng input dispatch failure/ANR.

**Bài 8 — JSON locale.** API contract numeric `120.5` nhưng backend gửi string `"120,5"`, nên **backend contract violation** là một hypothesis mạnh; app cần validation và user-safe error/fallback, không crash. Nếu API đã cho phép string theo locale thì app parser có thể sai; kiểm spec/version. Test golden fixtures numeric, string, null, locale vi-VN/en-US; không suy root từ mỗi locale.

**Bài 9 — Bitmap.** `8000 × 6000 × 4 = 192.000.000 byte`. Chia 1.048.576 → khoảng **183,11 MiB** chỉ cho một RGBA pixel buffer, chưa tính overhead, copies, GPU textures, decoder scratch. File JPEG 2 MiB không phản ánh RAM sau decode. Fix sample/downscale, cap pixels, bitmap lifecycle, decode off Main; test memory/device matrices và high-dimensions fixture.

**Bài 10 — WebView.** Ghi WebView package/version, Android System WebView/Chrome association, Play services version, app build/flags, OAuth redirect host/scheme, cert/network, browser cookies, OS build/security patch và timestamps. Thí nghiệm cùng device/build/data với WebView version đối chứng nếu môi trường test cho phép, hoặc so device khác cùng WebView version. Không rollback WebView trên thiết bị khách hàng tùy tiện; không bỏ OAuth state/security checks.

**Bài 11 — Listener leak.** App đăng ký listener mới ở mỗi `onResume` mà không unregister nên một event được xử lý ba lần. Fix: một owner, idempotent register, unregister ở lifecycle phù hợp, xử lý event IDs chống double-write. Unit fake SDK assert `listenerCount 0→1→0` qua resume/pause, integration device test rotation/background/foreground và assert chỉ một DB row.

**Bài 12 — Permission denied.** Deny là trạng thái runtime hợp lệ do OS/user quyết định. App force unwrap `bitmap!!` sau denied là lỗi error handling. Fix: check permission, không mở capture khi thiếu quyền, lưu draft tiếp, hiển thị lý do và lựa chọn phù hợp; test grant/deny/revoke trên target SDK versions. Không yêu cầu mọi quyền vì phá least privilege mà không chữa root.

**Bài 13 — Commit-then-timeout.** Server đã commit op-77 nhưng client tạo op-78, nên **idempotency contract** bị phá. Persist một operation ID ổn định cho cùng user action, backend unique key/transaction, retry dùng đúng ID và query status khi outcome unknown. Fault injection: server commit và drop response, client retry 3 lần, assert **một** server row/operation và UI không đề nghị user tạo phiếu mới.

**Bài 14 — R8.** So same SDK 5.2 source/data/device trong release-like minified ON/OFF, kiểm mapping/keep rules/`ClassNotFoundException`, và so SDK 5.1 với minification ON. Nếu lỗi chỉ khi minified ON, khả năng shrinker/reflection config lớn. Fix keep rules từ vendor và verify release packaging; không tắt toàn bộ R8 vĩnh viễn khi có giải pháp targeted.

**Bài 15 — Leak.** Trường hợp 1 tăng memory trong decode rồi trở baseline sau GC, không có retained Activity: có thể là **allocation peak hợp lệ hoặc quá lớn**, chưa phải leak. Trường hợp 2 retained Activity tăng mỗi lần: nghi **listener/reference leak**. Dùng heap dumps, reference chain, Allocations/Leaks, callbacks count và repeated lifecycle test; fix unregister/clear references, downsample để giảm peak ở trường hợp 1.

**Bài 16 — Location.** Không: approximate grant + indoor GPS timeout không chứng minh thiết bị thiếu GPS. Kiểm location services, granted accuracy, environment indoor/outdoor, providers/last known location, timeout, OS battery constraints, data age và user consent. Cung cấp lựa chọn địa chỉ thủ công/approximate fallback nếu policy cho phép; message đúng là “Không xác định được vị trí lúc này”, không tự kết luận hardware.

**Bài 17 — ANR rollout.** Build mới: 10/500 = **2,0%**. Build cũ: 95/9500 = **1,0%**. Mặc dù absolute 10 nhỏ hơn 95, **tỉ lệ mới cao gấp đôi trong fixture này**; không được nói bản mới tốt hơn. Giới hạn: số mẫu mới nhỏ, cohort selection/OS mix/opt-in/reporting window khác; cần repeated time windows, confidence và controls. Định nghĩa “daily active device-user” phải nhất quán.

**Bài 18 — iOS EXC_BAD_ACCESS.** Dùng crash report đã symbolicate đúng archive/dSYM, xem termination/VM region/threads, tái hiện repeated dismiss với app/vendor minimal SDK sample, chạy Address/Thread Sanitizer và Instruments nếu tương thích. Kiểm delegate/buffer ownership, object lifetime, callbacks sau dismissal, Swift/ObjC/C bridging. Chỉ gọi vendor SDK bug khi app gọi đúng contract và minimal repro chứng minh SDK vi phạm trên tương đương environment, hoặc vendor xác nhận.

**Bài 19 — Cross-account leak.** Đây là **privacy/security issue nghiêm trọng**, không chỉ UI bug. Root candidates: stale response được accept sau logout, shared cache không partition, backend authorization thiếu. Test U7→U8 with delayed response; assert ViewModel U8 không render INSP-204; local DB/files chia account; backend từ chối U8 fetch U7 resource. Mitigate bằng session invalidation, cache isolation, authZ và rà logs/access; không chỉ ẩn row ở giao diện.

**Bài 20 — Kế hoạch.** Một kế hoạch đạt có tối thiểu 12 cases tương ứng: delayed DB commit, process death, duplicate callback, SDK version/R8, native ABI, malformed JSON, DB migration, revision race, camera permission/capability, Android ANR vs spinner, iOS dSYM/jetsam, network commit-then-timeout, account switch, staged rollout. Mỗi case có **negative control**, environment/build, fixture synthetic, expected row/event/state, crash stack/trace nếu có, tier và result được ghi sau test. Không viết PASS cho kế hoạch chưa chạy.

</details>

## 27. Tài liệu chính thức và kiểm tra phiên bản

Các tài liệu sau là nguồn đối chiếu nên mở khi áp dụng vào production. Công cụ, menu, tên API, supported OS versions và telemetry semantics có thể đổi theo các bản SDK; **không lấy mã minh họa trong bài làm kết quả đã build/kiểm trên máy thật**.

### 27.1. Android Studio, crash và ANR

1. **Debug your app:** https://developer.android.com/studio/debug
2. **Write and view logs with Logcat:** https://developer.android.com/studio/debug/logcat
3. **Diagnose and fix ANRs:** https://developer.android.com/topic/performance/anrs/diagnose-and-fix-anrs
4. **ApplicationExitInfo API:** https://developer.android.com/reference/android/app/ApplicationExitInfo
5. **Android vitals — Crashes:** https://developer.android.com/google/play/vitals/crash
6. **Android vitals — ANRs:** https://developer.android.com/games/optimize/vitals/anr
7. **Firebase Crashlytics deobfuscated reports:** https://firebase.google.com/docs/crashlytics/android/get-deobfuscated-reports

Khi sử dụng Android vitals, đọc kỹ denominator: Play theo dõi các rates theo **daily active users/devices** trong phạm vi có reporting, còn công cụ khác có thể tính theo **sessions**. Một ANR cluster với `nativePollOnce` có thể không chỉ ra nguyên nhân gần vì dump được lấy muộn; tham khảo tài liệu chẩn đoán chi tiết.

### 27.2. Android OS compatibility

1. **App compatibility on Android:** https://developer.android.com/guide/app-compatibility
2. **Compatibility framework tools:** https://developer.android.com/guide/app-compatibility/test-debug
3. **App quality technical guidance:** https://developer.android.com/quality/technical

Tách OS changes ảnh hưởng **mọi apps** và changes theo **target SDK**. Không suy ra API level/behavior giống nhau trên mọi OEM; cập nhật test matrix khi nâng target version hoặc phụ thuộc vào Android system components cập nhật riêng.

### 27.3. Apple/Xcode diagnostics

1. **Diagnosing issues using crash reports and device logs:** https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs
2. **Analyzing a crash report:** https://developer.apple.com/documentation/xcode/analyzing-a-crash-report
3. **Adding identifiable symbol names to a crash report:** https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report/
4. **Identifying the cause of common crashes:** https://developer.apple.com/documentation/xcode/identifying-the-cause-of-common-crashes
5. **Investigating memory access crashes:** https://developer.apple.com/documentation/xcode/investigating-memory-access-crashes
6. **MetricKit overview:** https://developer.apple.com/documentation/metrickit
7. **Monitoring app performance with MetricKit:** https://developer.apple.com/documentation/metrickit/monitoring-app-performance-with-metrickit

Apple crash guidance khuyến khích xem **symbolicated reports**, đầy đủ exception/termination/threads và đúng symbols của archive phát hành. `EXC_BAD_ACCESS` gợi memory access issue, không tự xác nhận vendor bug. Với MetricKit, các mẫu code cũ dùng `MXDiagnosticPayload` có thể đã deprecated trên SDK mới; xem availability và thay đổi API trước khi triển khai.

### 27.4. Kotlin coroutines và Android testing

1. **Testing Kotlin coroutines:** https://developer.android.com/kotlin/coroutines/test
2. **Testing Kotlin Flows:** https://developer.android.com/kotlin/flow/test
3. **Android lifecycle and coroutines:** https://developer.android.com/topic/libraries/architecture/coroutines
4. **Kotlin coroutine cancellation:** https://kotlinlang.org/docs/cancellation-and-timeouts.html
5. **Android Room testing:** https://developer.android.com/training/data-storage/room/testing-db
6. **Testing WorkManager:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing

Đặt regression tests theo tầng: unit coroutine tests điều khiển race nhưng không tự chứng minh Room rollback, WorkManager constraints hay process termination. Cần integration/instrumentation khi ranh giới hệ thống là mục tiêu.

### 27.5. Những câu hỏi review trước khi tuyên bố đã tìm ra root cause

- Evidence nào phân biệt **symptom, trigger và causal mechanism**?
- Có control test giữ build/data/OS ổn định không?
- Đã kiểm adapter gọi SDK theo documented contract chưa?
- Có thể làm lỗi xuất hiện với dữ liệu synthetic tối thiểu không?
- Dữ liệu quan trọng đã được commit bền vững trước khi báo success chưa?
- Có account/tenant/session generation và revision guards không?
- Crash report đã symbolicate đúng build, đúng ABI/UUID chưa?
- Có test cùng build trên nhiều device và cùng OS ở nhiều form factors chưa?
- Khi timeout, server đã commit trước khi response mất chưa?
- Có một regression test sẽ **thất bại trở lại nếu bỏ fix** không?
- Metrics rollout có cohort/denominator/reporting coverage cùng định nghĩa không?
- Những giới hạn chưa chứng minh được ghi trong ticket hay bị che đi?

## 28. Tổng kết

**Một lỗi di động được nhận biết từ triệu chứng, nhưng phải được phân loại bằng chứng cứ.** Crash ở thư viện không nhất thiết là SDK defect; lỗi chỉ ở một máy không nhất thiết là device defect; thiếu phiếu trong UI không chứng minh row đã bị xóa; timeout không chứng minh server chưa commit. Cần phân biệt **mã ứng dụng, SDK và integration contract, dữ liệu/state, thiết bị/OS** và ghi những tác nhân tương tác giữa các nhóm.

Quy trình thực hành hiệu quả là **reproduce có điều kiện → thu log/trace/DB/network evidence an toàn → đặt giả thuyết có thể bác bỏ → chạy controlled experiment với negative control → sửa targeted → kiểm hồi quy ở đúng tier → quan sát rollout**. Android có Logcat, ANR traces, ApplicationExitInfo, Profiler, R8 mapping và Android vitals; iOS có crash/termination reports, dSYM, LLDB, Instruments và MetricKit. Các công cụ này bổ sung lẫn nhau nhưng **không công cụ nào chỉ bằng một dòng stack trace có thể chứng minh toàn bộ nguyên nhân gốc**.

Trong ứng dụng lưu offline như Field Inspection, điều cần bảo vệ không chỉ là sự ổn định của process mà là **tính bền vững dữ liệu và tính đúng đắn của state**: chỉ báo đã lưu sau local commit, không cho response cũ ghi đè revision mới, không để dữ liệu U7 lộ sang U8, và dùng idempotency/outbox khi HTTP outcome không rõ. Một fix ngăn crash nhưng làm mất draft vẫn chưa đạt yêu cầu.

**Kết luận có trách nhiệm luôn nêu phạm vi đã thử, mức tin cậy và phần còn chưa biết.** Nếu một regression unit test PASS nhưng chưa chạy camera/SDK/WorkManager trên thiết bị, hãy ghi NOT_RUN ở tầng đó. Mục tiêu của chẩn đoán không phải tìm một “thủ phạm” thật nhanh, mà là xác định **điều kiện nhân quả đủ rõ để sửa đúng và ngăn lỗi lặp lại trên Android, iOS và các thế hệ thiết bị khác nhau**.
