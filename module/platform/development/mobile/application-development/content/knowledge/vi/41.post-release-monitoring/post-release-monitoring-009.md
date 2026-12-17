# Điều tra lỗi chỉ xảy ra trong môi trường production

> **Chương:** Giám sát sau phát hành  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; sử dụng SDK native, vòng đời ứng dụng, quyền, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng.  
> **Mục tiêu:** Điều tra có bằng chứng các lỗi chỉ thấy sau khi phát hành nhưng không tái hiện trong debug, simulator, staging hoặc TestFlight/internal testing: xác định khác biệt môi trường, bảo toàn bằng chứng, lập giả thuyết có thể bác bỏ, tạo bản thử nghiệm tương đương production mà không làm lộ dữ liệu, và lựa chọn mitigation/hotfix có thể kiểm chứng.  
> **Giới hạn:** Các log, câu lệnh minh họa, phiên bản, số liệu, accounts và thiết bị trong bài là **giả lập**. Không có ứng dụng production, console Google Play/Apple, crash SDK, backend, thiết bị hay test suite nào được truy cập hoặc chạy trong bước soạn bài. Mọi thao tác thực tế phải do người có quyền phê duyệt trong hệ thống của tổ chức.

**Bài toán mở đầu.** Ứng dụng FieldNotes cho nhân viên hiện trường tạo biên bản offline và đồng bộ với workspace. Bản Android `2.8.0 (280001)` đã qua unit/UI test, QA staging và internal track; sau khi phát hành 10% người đủ điều kiện, app chỉ crash khi một nhóm người dùng trên thiết bị RAM thấp đính ảnh từ thư viện. Trên iOS `2.8.0 (140)`, một số người dùng nâng cấp từ bản cũ thấy nháp mất khỏi danh sách sau khi đổi tài khoản; TestFlight cài mới không gặp. Cả hai có thể được gọi là “lỗi production”, nhưng nguyên nhân có thể hoàn toàn khác: release-only shrinker, iOS Keychain/entitlements, migration, process death, feature flag, dữ liệu lâu năm, race condition hay backend ACL.

Nguyên tắc quan trọng nhất: **“Chỉ xảy ra trong production” là một mô tả về điều kiện quan sát, chưa phải một nguyên nhân.** Công việc điều tra là chuyển phát biểu mơ hồ ấy thành **hành vi có thể đo, ranh giới môi trường rõ, bằng chứng tin được, và một phép thử có khả năng xác nhận hoặc bác bỏ giả thuyết**, đồng thời không biến production thành phòng thí nghiệm gây hại cho người dùng.

## 1. Nhận diện đúng lỗi production-only

### 1.1. Production-only là một nhóm hiện tượng, không phải loại exception

Một lỗi có thể chỉ được thấy ở production vì: (1) code khác, (2) cấu hình khác, (3) tập dữ liệu hoặc traffic khác, (4) thiết bị/OS khác, (5) timing/thời gian chạy khác, (6) collection/visibility khác, hoặc (7) QA chưa chạy đúng tình huống. Trước khi sửa code, nhóm cần xác minh **đã xảy ra lỗi gì** và **nơi nào chưa thấy lỗi do thiếu khả năng quan sát**.

### 1.2. Bốn nghĩa khác nhau của “không tái hiện được”

| Câu nói | Thực chất có thể là | Hành động |
| --- | --- | --- |
| “Simulator OK” | Simulator không có RAM/OS/power/camera/OEM giống device thật | Thử thiết bị tương đương |
| “Staging OK” | Staging thiếu data history, traffic, SSO, quota, flag hoặc API contract | Đối chiếu configuration và synthetic history |
| “Debug OK” | Debug không bật R8/minification, Release Optimization hoặc signing giống Store | So bản release-like theo cùng artifact |
| “Monitoring không có crash” | Crash SDK initialization/consent/ingest trễ, hoặc lỗi nghiệp vụ không crash | So OS/store/backend/business sources |

**Chưa tái hiện** không đồng nghĩa **không có lỗi**. Cũng không nên giả mọi crash user báo là bug mới khi có thể là SDK hoặc bộ đếm grouping đã đổi.

### 1.3. Phân loại tác động thay vì chỉ đọc stack

| Tác động | Ví dụ | Nguồn kiểm |
| --- | --- | --- |
| Fatal crash | Android process exception, iOS fatal signal | Symbolicated crash/OS diagnostics |
| ANR/hang | Android main thread block, iOS UI unresponsive | Android vitals traces, Xcode/Instruments |
| System termination | Memory pressure, app bị hệ thống chấm dứt | OS memory signals và device reproduction |
| Logic/data loss | Nháp bị xóa/ẩn sai, server báo ACK giả | Local DB + server operation ledger |
| Privacy/security | User B thấy report A | Backend ACL/security audit + test synthetic |
| Availability/performance | Upload không xong trên mạng yếu, startup p95 tăng | Valid denominator + operation traces |
| Release configuration | Feature route vắng vì flag/entitlement sai | Build/flag snapshot và actual exposure |

Không dùng tỷ lệ crash-free làm chứng nhận dữ liệu được đồng bộ hoặc account isolation đúng. Một report bị lộ dù chỉ một người chịu ảnh hưởng có thể nghiêm trọng hơn một lỗi UI trên hàng nghìn phiên.

### 1.4. Bắt đầu bằng triệu chứng có thể kiểm chứng

Mô tả kém: “App bị lỗi chỉ ở production.” Mô tả tốt hơn:

~~~text
Observation: Android release 2.8.0 (280001), distributed by Play.
Action: choose a 12 MP synthetic-format photo in Attach screen.
Affected cohort: Android API 29-30, device RAM tier LOW.
Symptom: process terminates after preview decode.
Actual evidence: 18 affected users / 260 observed eligible users,
                 same normalized native/managed fingerprint in 24h.
Baseline: release 2.7.9 did not show same fingerprint in comparable cohort.
Unknown: image sizes and sampling/consent coverage outside observed users.
~~~

Đây là **ví dụ**, không khẳng định có 18 users thật. Tử số/mẫu số, cohort, window và issue fingerprint phải được xác minh từ nguồn quan sát thực trước khi kết luận.

### 1.5. Sự kiện xảy ra khác sự kiện được báo cáo

App có thể crash lúc 09:00 nhưng offline, SDK upload diagnostic lúc 11:00 sau khi máy khởi động lại. Nếu vào lúc 10:00 app đã được cập nhật hotfix, join crash với **current app version** sẽ gán lỗi nhầm bản hotfix. Luôn phân biệt `occurred_at_utc`, `ingested_at_utc`, `app_build_at_event`, `backend_version_at_event` và thời điểm người dùng gửi ticket.

### 1.6. Mục tiêu của điều tra là hành động an toàn

Để release owner quyết định, cần biết: có nên tạm dừng mở rộng rollout, tắt phần chức năng gây lỗi bằng flag, khắc phục server, chuẩn bị hotfix, hay tiếp tục thu thêm bằng chứng? Mỗi lựa chọn phải xét người đang sử dụng bản lỗi, dữ liệu offline chưa gửi, compatibility của API và quyền riêng tư. **“Đồ thị xanh sau khi tắt tính năng” không đủ** nếu nháp hoặc quyền truy cập bị phá.

### 1.7. Không tái hiện bằng cách sao chép dữ liệu nhạy cảm

Không tải production database, ảnh khách hàng, access tokens, private tenant config hay crash memory dumps chưa scrub vào máy cá nhân để chạy debug. Dùng synthetic fixtures có cùng **cấu trúc** (schema/history/size/permission), sandbox có phân quyền và chỉ thu restricted traces khi thật sự cần, theo chính sách retention/incident của tổ chức.

### 1.8. Khác nhau giữa root cause và trigger

Nếu backend deploy S-52 trả 503, client xóa outbox trong `catch`, thì 503 là trigger; root cause của **mất dữ liệu** là client xử lý lỗi sai (và có thể thiếu backend idempotency). Không đóng sự cố bằng cách khôi phục backend rồi bỏ qua nguy cơ mất nháp khi có outage lần sau.

## 2. Quy trình điều tra theo bằng chứng

### 2.1. Sơ đồ end-to-end

~~~mermaid
flowchart TD
    A["Incident signal / support report"] --> B["Classify impact and contain P0"]
    B --> C["Verify source, window, build, cohort"]
    C --> D["Build a production vs test delta matrix"]
    D --> E["List falsifiable hypotheses"]
    E --> F["Reproduce in isolated production-like setup"]
    F --> G{"Supported by evidence?"}
    G -->|No| H["Revise hypothesis and observability"]
    H --> D
    G -->|Yes| I["Root-cause fix + regression tests"]
    I --> J["Controlled release / safe mitigation"]
    J --> K["Matched-cohort monitoring and closure"]
~~~

Đối với P0 mất dữ liệu hoặc lộ thông tin, **containment không chờ tái hiện đầy đủ**. Với lỗi nhẹ, chọn phép đo chi phí thấp trước khi phát nhiều bản thử production.

### 2.2. Chốt loại lỗi và độ tin cậy thông tin

Phân biệt `OBSERVED` (có tín hiệu phù hợp), `VERIFIED` (đối chiếu bằng nguồn độc lập), `REPRODUCED` (test cùng đường code/đầu vào), `HYPOTHESIZED` (giả thuyết), `UNKNOWN` (chưa đủ dữ kiện). Một báo cáo “có vẻ do iOS 18” chỉ nên là hypothesis, không nằm trong root cause field.

### 2.3. Đường đi của bằng chứng

~~~text
Support ticket/user symptom
   -> release artifact/build/channel
   -> normalized crash/ANR/log fingerprint
   -> OS/device/network/account cohort
   -> backend config/deploy and business ledger
   -> synthetic controlled reproduction
   -> fix verification + rollout observation
~~~

Đối với lỗi đã làm người dùng thiệt hại, lưu bằng chứng tối thiểu có chain of custody và quyền truy cập phù hợp. Không gửi raw diagnostics vào chat công khai để “debug nhanh”.

### 2.4. Chuẩn hóa incident record

~~~text
Incident ID:
First occurred_at (UTC), first observed_at, ingestion lag:
Platform/package or Bundle ID:
App marketing version + exact build and channel:
OS major/minor/API, device class/RAM/ABI where supported:
Feature/flag assignment and actual exposure:
Backend release, schema and API contract:
User harm: crash, hang, data loss, privacy, payment:
Affected numerator/eligible denominator/window/coverage:
Known issue fingerprints and symbolication status:
Confirmed findings, hypotheses and missing evidence:
Mitigation options, owner and data-safety checks:
Next reproduction experiment and release decision:
~~~

**Không đặt email, report title, tọa độ chính xác hoặc token vào incident summary**. Nếu cần hỗ trợ khách hàng, sử dụng reference opaque và restricted support system.

### 2.5. Mẫu số tương ứng đúng câu hỏi

Crash-affected user rate = distinct affected users / observed eligible users; crash-affected session rate = distinct sessions with crash / eligible sessions. Nếu người dùng bấm tải ảnh năm lần và có hai failures, `2/5` là failure-per-attempt, không phải tỷ lệ người dùng bị crash. Google Play Android vitals, Crashlytics và Apple diagnostics có population/cadence riêng; **không so tỉ lệ nếu mẫu số khác**.

### 2.6. So sánh cùng cửa sổ và cùng điều kiện

Khi release A1 mới chạy 2 giờ, không so 2 giờ với toàn bộ A0 30 ngày rồi tuyên bố A1 an toàn/hỏng. Chuẩn hóa `app_build`, device/OS, feature activation, source, thời gian sau first install và ingestion maturity. Nếu rollback/flag được đổi, ghi effective configuration tại **event-time**, không join với config hiện tại.

### 2.7. Bắt các nhóm nhỏ bị average che khuất

~~~text
All observed release sessions:          20,000
Distinct crash-affected sessions:           80 -> 0.40%
Photo-attach sessions on Android LOW_RAM:  200
Affected sessions in that subgroup:         40 -> 20.00%
Other 19,800 sessions affected:              40 -> ~0.20%
~~~

Hai nhóm trên giả **rời nhau**, cùng window và định nghĩa. Tổng 0,40% che một đường lỗi 20% khi attach trên RAM thấp. Đây vẫn là **tương quan quan sát**; muốn nói low RAM gây lỗi, cần reproduction/controls cho ảnh, OS/API, build, feature flag.

### 2.8. Biến mất trong telemetry cũng là tín hiệu

Nếu số event crash giảm còn 0 đồng thời `SDK initialized` giảm 50%, có thể là **observability regression**. Đếm ingestion coverage, missing OS/ABI fields, dropped events, delayed uploads; dùng Store vitals/MetricKit/backend độc lập khi hợp lệ. Đừng dùng “không có crash log” để bỏ qua ticket có dữ liệu bị mất.

### 2.9. Báo cáo kết luận có độ chắc chắn

Ví dụ: “Xác nhận: build 280001, Android API 29 RAM-low, stack đã symbolicate ở photo decode; synthetic 12 MP tái hiện OOM khi flag ON, không tái hiện khi dùng bounded downsample trên cùng device. Chưa xác minh tất cả production crashes có file 12 MP; cần kiểm sau hotfix theo cùng cohort.” Viết như vậy **mạnh hơn** “do thiết bị cũ” vì có phép thử bác bỏ và nêu giới hạn.

## 3. Ma trận chênh lệch production với debug/staging/TestFlight

### 3.1. Ma trận phải có giá trị thực, không chỉ ô “khác”

| Dimension | Debug/QA thường có | Production có thể khác | Phép kiểm |
| --- | --- | --- | --- |
| Artifact | Unminified/debug, local build | Store release, minified, signing khác | Exact build/mapping/symbols |
| Environment | Staging API/feature stubs | Backend thật, quota/rate limits | Config snapshots, contract tests |
| Identity | Demo account ít role | Enterprise SSO/MFA, nhiều workspace | Synthetic role parity |
| Data history | Fresh empty DB | Old schema, nhiều pending outbox | Migration fixtures |
| Platform | Simulator/emulator mới | RAM thấp, OEM firmware, OS minor khác | Device test farm/physical |
| Network | Ổn định, LAN | Packet loss, captive portal, roaming, proxy | Controlled network conditions |
| Traffic | 1–10 QA users | Thousands, burst/concurrent writes | Load & race reproduction |
| SDK/consent | Debug telemetry luôn bật | Privacy opt-out, sampling, ingestion lag | Pipeline audit |
| Feature flags | Forced ON in QA | Staged rollout, cached configs | Effective exposure at event time |
| Time | Manual test 5 phút | Long-running, midnight, DST, expiration | Time/clock deterministic tests |

Một ô **UNKNOWN** không nên điền bằng đoán. Đối với secrets production, chỉ so **key presence, approved hash/fingerprint hoặc policy class** khi có quyền, không đưa value thật vào bảng.

### 3.2. “Cùng commit” vẫn có thể là hai sản phẩm khác

Android `debug` và `release` có `BuildConfig`, `applicationIdSuffix`, `minifyEnabled`, shrinking/resource optimization, manifest placeholders, ABI splits và signing khác. iOS `Debug` vs `Release` có optimization, compilation flags, entitlements, provisioning profile, bundle ID, architectures và SDK settings khác. **Một commit không chứng minh hành vi binary tương đương**.

### 3.3. “Cùng backend URL” vẫn chưa bằng môi trường

Hai build trỏ chung hostname có thể dùng token scopes, mTLS/API gateway routing, tenant region, feature config hoặc cached certificates khác. Cần so **client config, backend deployment, API contract, identity, data shape và network conditions**. Không copy production credentials/tenant IDs sang staging để đạt parity; mô phỏng policy bằng tài khoản test.

### 3.4. Phân biệt production-like và production thật

`production-like test` dùng artifact đủ giống (release mode, size/ABI/symbols), backend cách ly có config **cùng cấu trúc** và synthetic data; `production observation` dùng telemetry thực đã được cấp quyền và có consent/privacy constraints. Không tự phát hành thử một bản phá dữ liệu tới users production chỉ để xem crash có tái hiện không.

### 3.5. Thử phản thực tế có kiểm soát

Ví dụ hypothesis “R8 xóa tên class dùng reflection”:

~~~text
Control: release-like build, minification ON, synthetic fixture.
Experiment: same build/settings, keep rule for specific reflection type.
Measure: same route, same OS/API, same input, exception fingerprint.
Interpret: if only keep-rule variant passes, evidence supports cause.
~~~

Không thay đồng thời shrinker, backend URL, OS và user state rồi gọi test “đã xác minh R8”. Với bug ở production signing, test phải dùng đúng **signing/entitlement semantics** nhưng không đưa private production signing keys vào máy lạ.

### 3.6. File cấu hình có thể bị override nhiều lớp

~~~text
Build-time defaults
  -> per-flavor/per-target assets
  -> environment variables/CI injection
  -> remote config fetch and cached snapshot
  -> account/tenant eligibility
  -> backend route and feature response
~~~

Nhìn giá trị hardcoded trong code chưa đủ biết flag cuối cùng trên thiết bị user. Log **versioned effective config bucket** ở event-time, tránh log secret values. Nếu feature tắt với user không thuộc cohort, test phải dùng fixture có assignment hợp lệ, không bypass authorization bằng client toggle.

### 3.7. So data volume, cardinality và độ lâu của installation

Staging một account có 3 reports không tái hiện memory leak chỉ có khi 10.000 reports và 4 năm migration. Dùng synthetic data generator theo **shape và boundaries**: record count, attachment file size, Unicode content length, cache footprint, history of schema versions. Không export toàn bộ DB production/ảnh thật để “có data đúng”.

### 3.8. Khi chưa thể tạo parity hoàn toàn

Một số điều kiện như APNs production distribution, Play-generated splits, OEM skin hoặc Apple Store receipt không dễ tái tạo trong unit tests. Ghi **unreproduced gap**, dùng authorized internal/closed store tracks, test backend và restricted telemetry, **không giả test qua simulator đã kiểm điều kiện Store thật**. Điều tra cần kết hợp nhiều nguồn thay vì hứa clone production 100%.

## 4. Thu thập bằng chứng production mà không gây rò dữ liệu

### 4.1. Phân biệt crash analytics, structured logs và business audit

**Crash analytics** phù hợp nhóm stack/native signals; **structured logs/traces** phù hợp luồng network, feature flags, retries; **server business ledger** là *source of truth* cho commit/receipt/authorization của nghiệp vụ tương ứng; **OS diagnostics** cho ANR/hang/memory; **support tickets** ghi triệu chứng người dùng. Không một nguồn nào tự chứng minh toàn bộ câu chuyện. Riêng hành vi cross-account hoặc false sync ACK cần server evidence chứ không chỉ `recordException`.

### 4.2. Event contract hỗ trợ triage

~~~json
{
  "schema": 1,
  "kind": "sync_unknown_outcome",
  "platform": "android",
  "app_build": "280001",
  "distribution": "play-production",
  "device_tier": "low-memory",
  "os_major": 14,
  "feature_bucket": "photo-v2-on",
  "backend_contract": "reports-v5",
  "request_phase": "awaiting_response",
  "operation_ref": "opaque-test-ref",
  "occurred_at_utc": "2030-03-01T09:00:00Z"
}
~~~

Mẫu này dùng **giá trị giả**, không nhúng email, token, report body, tên workspace, GPS hoặc ảnh. `operation_ref` thật thường là dữ liệu liên kết được: chỉ lưu ở restricted trace với retention/ACL phù hợp, không đặt làm public metric label.

### 4.3. Correlation ID và idempotency ID khác nhau

`trace_id` hoặc `request_id` dùng để nối bước của một request; `operation_id` định danh một **business action** có thể retry qua nhiều requests; `event_id` định danh một occurrence analytics; `incident_id` định danh vụ điều tra. Một `OP-17` có thể có `req-1`, `req-2` và cùng một server receipt. **Không tạo OP mới khi retry response timeout** chỉ vì cần request ID khác.

### 4.4. Tối thiểu ba timestamps

`client_occurred_at` (có clock skew), `collector_received_at` và `server_committed_at`. Đối với crash SDK upload trễ, còn cần source occurrence timestamp. Dùng UTC, phân biệt local time zone khi người dùng báo giờ. Không suy event sau hotfix do `ingested` sau khi deploy; version tại event-time là quan trọng.

### 4.5. Bắt exception không đồng nghĩa “crash”

~~~kotlin
try {
    repository.syncPending()
} catch (e: IOException) {
    // Recoverable network failure: keep business outbox intact.
    // Record a sanitized, bounded operational diagnostic if permitted.
    showPendingState()
}
~~~

Đây là pseudocode, `repository` và `showPendingState` chưa khai báo. Lỗi được bắt thường được báo dạng **non-fatal** nếu SDK hỗ trợ; không cộng vào fatal crash-affected users. `IOException` có thể có URL/token trong message; nếu ghi exception, cần scrub/avoid raw messages theo policy.

### 4.6. Controlled diagnostic flags

Một remote diagnostic flag có thể tăng log cho một **synthetic test account** hoặc cohort theo quyền, thời hạn ngắn, bounded volume, fields whitelist và khả năng tắt ngay. Không triển khai “upload full database on crash” hay “record screen” như debug mặc định. Flag phải có owner, thời gian hết hạn, audit và privacy assessment; người dùng không nên vô tình bị theo dõi sâu hơn đã cho phép.

### 4.7. Không viết `Log.d` secrets trong release

Android Logcat và iOS unified logging có lifecycle/lưu trữ/visibility phụ thuộc thiết bị/OS. Dù log “chỉ debug”, máy đã cài thử hoặc người nhận bugreport có thể nhìn thấy thông tin. Tránh `Authorization`, session cookie, signing credentials, full backend URL có signed query, token push, raw file path chứa username. Dùng allowlist/coded error enums và redaction unit tests.

### 4.8. Pseudonymous vẫn có thể là personal data

Stable hashed email hoặc installation ID có thể join với account table; không gọi hoàn toàn anonymous nếu có khả năng tái định danh. Tầng metrics chia sẻ rộng chỉ dùng `platform/build/os_major/device_tier/failure_kind` với bucket đủ lớn; restricted incident trace mới được phép dùng opaque operation IDs theo purpose/retention.

### 4.9. Khi event thiếu: tự kiểm pipeline

~~~text
Event did not occur.
Event occurred but logging trigger was never reached.
Event created, but not persisted before process death.
Event queued, blocked by consent/network/OS scheduler.
Event sent, collector rejected invalid schema.
Event accepted, ingestion delayed/warehouse transform failed.
Event exists, but dashboard filtered wrong build or cohort.
~~~

Mỗi khả năng đòi bằng chứng khác. **Không tự coi event thiếu là user không gặp lỗi**; các crash trước SDK initialization thường thiếu log nhất.

### 4.10. Thu thập feedback từ người dùng không làm mất dữ liệu

Hỏi người dùng cách tái hiện ở mức không nhạy cảm (màn, thao tác, build, thời điểm), xin consent khi cần gửi diagnostics. Không yêu cầu người dùng xóa app/cache/storage có nháp chưa sync; không nhờ gửi password, OTP, raw database, ảnh khách hàng hoặc API response đầy đủ qua email. Hướng dẫn giữ draft và liên hệ support qua kênh an toàn.

### 4.11. Biên giới log trên Android và iOS

Android vitals, crash SDK, Play Console và Logcat không có cùng population; Apple Xcode Organizer, MetricKit và third-party SDK có độ trễ/permission khác nhau. Để so Android/iOS, dùng metric cùng định nghĩa/nguồn đủ điều kiện hoặc trình bày riêng. Không tuyên bố iOS có ít crash hơn chỉ vì MetricKit chuyển diagnostics theo chu kỳ.

### 4.12. Incident evidence có nguồn gốc

~~~text
Artifact signature/build ID and deployment manifest:
Redacted log/trace ID, source, UTC window:
Fingerprint and symbolication/mapping version:
Screenshot/video from synthetic reproduction:
Effective remote config and backend deploy timeline:
Business ledger/receipt summary (restricted):
Expected/actual, investigator, authorization and retention:
~~~

Không dùng screenshot Crashlytics có email người thật làm tài liệu đào tạo. Nếu dùng dữ liệu production theo policy, lưu nơi restricted, có audit và kết thúc retention đúng hạn.

## 5. Android production-only: R8, App Bundle, ABI, permissions và OEM

### 5.1. R8/shrinker có thể chỉ bật trên release

Một SDK sử dụng reflection/JNI/serialization có thể không hoạt động khi R8 đổi tên hoặc loại class/method trong bản release. Debug unminified PASS không bác bỏ hypothesis này. Cần đối chiếu exact build `minifyEnabled`, keep rules, generated mapping, versions của SDK và exception fingerprint; không giải quyết bằng `-keep class ** { *; }` vô hạn vì làm mất lợi ích shrinker và che lỗi contract.

### 5.2. Gradle build configuration minh họa

~~~kotlin
// build.gradle.kts — illustrative, not a complete module.
android {
    buildTypes {
        getByName("debug") {
            isMinifyEnabled = false
        }
        getByName("release") {
            isMinifyEnabled = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
}
~~~

Tùy Android Gradle Plugin/DSL, settings khác nhau; bản trên chỉ minh họa nơi xuất hiện chênh lệch. **Không sửa production signing hay upload AAB** chỉ để thử. Lấy exact artifact/build và R8 mapping tương ứng, chạy test riêng với `release-like` minified variant trên device.

### 5.3. Reflection/serialization giữ đúng phần cần thiết

~~~kotlin
// Test-only example of reflective lookup prone to obfuscation.
val clazz = Class.forName("com.example.fieldnotes.model.SyncPayload")
val instance = clazz.getDeclaredConstructor().newInstance()
~~~

Nếu class string bị hardcode và R8 đổi tên, release có thể `ClassNotFoundException`; cần kiểm SDK/serializer annotation/adapters và **keep rules tối thiểu** theo tài liệu thư viện. Có thể ưu tiên code generation không dùng reflection. Không tạo một rule keep quá rộng làm tăng attack surface/build size.

### 5.4. Resource shrinking và dynamic names

`Resources.getIdentifier()` với string tự tạo có thể không còn asset sau resource shrinking trong release, gây missing UI/layout. Kiểm source generated resources và `shrinkResources` thực tế; dùng resource IDs typed khi có thể hoặc keep resources theo hướng dẫn đúng. Lỗi “ảnh không hiển thị trên một locale production” có thể là resource split/shrink hơn là server.

### 5.5. App Bundle và Play-generated splits

Google Play tạo APK splits theo ABI, density, language và device eligibility từ AAB. APK build debug hay `bundletool` local không mặc định có cấu hình giống bản Play installed. Khi lỗi native chỉ một ARM ABI/language split, ghi `versionCode`, installed splits, ABI, device/OS và native symbols; dùng test Play track/approved artifact, không suy mọi thiết bị được cùng binary.

### 5.6. Native symbol và mapping tách biệt

Stack JVM/Kotlin minified cần mapping R8 đúng build; NDK/JNI crashes cần native symbols đúng ABI/build ID. **Không dùng mapping của hotfix A2 để giải stack A1**. Nếu chưa symbolicate, status root cause còn `UNKNOWN` dù crash count rõ. Release pipeline phải lưu symbols/mapping cùng artifact, hạn chế public access.

### 5.7. Manifest merge/flavors và provider initialization

Một plugin manifest merger có thể thêm/remove `exported`, permission, provider authority hoặc meta-data khác giữa debug và production flavors. Kiểm **merged manifest của exact variant** và installed package; không chỉ đọc `src/main/AndroidManifest.xml`. Nếu provider authority clash với app suffix hoặc library init order, debug APK có thể PASS nhưng release crash startup.

### 5.8. Application ID, signature và App Links

App Links validation, OAuth redirect allowlists, Google/Firebase config và API key restrictions có thể ràng buộc **package name + signing certificate**. App debug dùng debug signing SHA trong allowlist, Play app có thể dùng Play App Signing certificate, dẫn tới production login/deep link failure. Xác minh fingerprint qua kênh đáng tin và allowlists, không công bố private keystore hay bỏ kiểm OAuth `state/nonce` để tránh lỗi.

### 5.9. Android target SDK so với device API

`targetSdk` là thuộc tính build; `Build.VERSION.SDK_INT` thuộc OS thiết bị. Permission/media/background/notification behavior có thể đổi khi tăng target SDK hoặc device API. So cùng OS khác build và cùng build khác OS, thêm runtime permission granted/denied/revoked flows. Không gọi API 35 là nguyên nhân chỉ vì cohort API 35 nhiều lỗi, trong khi flag ON chỉ bật cho API 35.

### 5.10. OEM battery, Doze và background scheduling

WorkManager được OS điều phối theo network/power/battery restrictions; app không được cam kết sẽ sync trong đúng 30 giây sau background. Trên một số thiết bị, worker bị hoãn hợp lệ; ghi `enqueued/eligible/started/result`, outbox age và notification/user-visible pending. Không xin user tắt battery optimization cho toàn app như default fix nếu không có lý do và chính sách cho phép.

### 5.11. Memory pressure từ bitmap/cache

Ảnh chụp thật có thể là HEIC/JPEG nhiều MP, EXIF/alpha/orientation hoặc thumbnail decode khác trên low-RAM devices. Debug ở máy flagship với ảnh 100 KB không test production path. Dùng synthetic high-res files cùng dimensions/encoding, monitor heap/native allocations, cache size, lifecycle teardown và cancellation; không thu ảnh user thật. Bản fix phải preserve original user attachment/draft và kiểm upload consistency.

### 5.12. Android-only mini runbook

~~~text
1. Exact applicationId + versionCode + Play track + rollout state.
2. Crash vs ANR vs process kill; OS/API/OEM/RAM/ABI cohort.
3. Confirm R8 mapping/NDK symbols match deployed artifact.
4. Compare merged manifest/resources/shrinker and SDK initialization.
5. Verify signing certificate-bound OAuth/API/App Links config.
6. Reproduce with release-like app, synthetic old DB and real device.
7. Test WorkManager/permission/offline/foreground transitions.
8. Apply safe mitigation; regression test before staged hotfix.
~~~

## 6. iOS production-only: signing, entitlements, optimizer, receipts và lifecycle

### 6.1. Xcode Debug và App Store-distributed build

Swift compiler optimization, code stripping, whole-module optimization, `DEBUG` flags, linked frameworks, signing entitlements, schemes, build configuration và provisioning có thể khác. Nếu crash chỉ trong App Store, đừng dùng `Run` ở Debug simulator để kết luận; kiểm archive/distribution artifact, dSYM UUID và **thực hành giống production bằng kênh test hợp lệ**.

### 6.2. dSYM đúng UUID và bản phân phối

iOS crash log khi stripped symbols cần dSYM của **exact built binary/framework**. Một tên version như `2.8.0` chưa đủ, phải xác nhận build number/UUID và frameworks, bao gồm symbol files do pipeline/Apple cung cấp khi áp dụng. Nếu dSYM mismatch, backtrace line có thể sai; giữ artifact/symbols bảo mật theo retention, không share crash log chứa private payloads.

### 6.3. Swift optimizer làm thay timing và lifetime

`Debug` optimization khác `Release` có thể thay inlining/lifetime/thread timing, khiến race hoặc unsafe memory behavior chỉ lộ ở production. **Compiler optimization không tự là root cause**; có thể phơi bày unsynchronized mutable state, unsafe pointers hoặc incorrect assumptions. Kiểm Thread Sanitizer ở build/test phù hợp, actor isolation, structured concurrency/cancellation, device release-like repro; không chỉ tắt optimization global để che bug.

### 6.4. Entitlements và provisioning profiles

Push notifications (APS environment), associated domains, Keychain access groups, App Groups, iCloud/Sign in with Apple hoặc background modes có thể được cấp/nhúng khác giữa builds. Kiểm signed entitlements của exact archive và capabilities trên Developer/App Store Connect, không dựa vào checkbox Xcode project. Thiếu entitlement có thể khiến production-only API fail dù simulator/debug chạy; không tự chèn quyền vào file .entitlements mà chưa kiểm provisioning/service policy.

### 6.5. APNs development và production

Push tokens, APNs environment, provider credentials/topics và payload delivery cần phân biệt dev vs production; một token từ sandbox không được giả dùng trên production endpoint. Nếu notification deep link chỉ fail ở App Store, kiểm token registration, environment/topic, server routing, payload version, user permission và report ACL; **không** sửa bằng cách bỏ authentication trên linked report.

### 6.6. Keychain access groups sau update

Một app nâng từ ký/cấu hình khác có thể đọc Keychain items không giống fresh install; security access groups/Team ID và data protection state tác động. Test upgrade từ **old signed installed baseline**, migration/login B sau logout A, device locked/rebooted; không xóa Keychain hoặc tạo global access group để “dễ qua”. Việc một item còn tồn tại sau uninstall/restore phụ thuộc hệ thống và không nên được giả định để đo user identity.

### 6.7. StoreKit sandbox vs production transactions

Purchase flow trong local StoreKit Testing, App Store sandbox, TestFlight và App Store production có environment/receipt/transaction semantics khác. Nếu app có IAP, server phải verify transaction/entitlement đúng environment và xử lý retries/refunds/renewals; không tin callback `purchaseSucceeded` đủ để cấp vĩnh viễn. Không đưa production App Store credentials/payment method thật vào test, cũng không phân loại sandbox purchases là doanh thu.

### 6.8. TestFlight không đồng nghĩa bản App Store

TestFlight giúp phân phối beta, nhưng build, review gate, tester population, store/sandbox environment, associated services hoặc release timing có thể khác. Một TestFlight PASS không chứng minh production fail là “lỗi Apple” — cần so exact candidate, effective entitlements, account/region/data history, distribution environment và backend. Cũng không giả mọi API sẽ khác TestFlight; đo **khác biệt thực**.

### 6.9. BackgroundTasks và system scheduling

`BGTaskScheduler` chạy theo OS budgets/policies, có thể không được gọi khi app force-quit hoặc resource constraints; background URLSession có cơ chế riêng. Khi báo “sync mất sau đóng app”, phải tách OS-delayed work khỏi business data loss. Outbox local phải durable, thao tác retry idempotent và UI pending trung thực; không đảm bảo callback đến vào một phút xác định chỉ để qua QA.

### 6.10. Multi-scene iPad, SwiftUI và UIKit

App Store users có iPad split view, Stage Manager/size classes, Dynamic Type và nhiều scenes mà QA trên một iPhone simulator bỏ sót. `onAppear`, `scenePhase` và task cancellation có thể chạy lại/đổi thứ tự; chỉ giữ state thuộc user/session đúng owner. Khi report A xuất hiện trong scene B, đây là vấn đề privacy dù app không crash.

### 6.11. PhotosPicker, file lifecycle và memory

PhotosPicker/UIDocumentPicker có thể cấp **representation tạm thời**, callback asynchronous, file được hệ thống cleanup, ảnh iCloud chưa tải, memory pressure khi decode. Một file provider production có behavior khác synthetic fixture. Test file copied/stored appropriately trước khi process chết, size limit, permission denied/limited, cancellation và upload queue; không giả giữ URL tạm là đủ để dùng sau reboot.

### 6.12. iOS-only mini runbook

~~~text
1. App Store/TestFlight channel + CFBundleShortVersionString/build.
2. Exact signed artifact, profile and entitlements by capability.
3. Correct dSYM UUID, crash vs hang vs jetsam/termination.
4. iOS/iPadOS minor, device memory, size class and locale.
5. Compare API endpoints, APNs, Universal Links and StoreKit environment.
6. Replay on-device upgrade from old schema/Keychain state.
7. Reproduce with production-like configuration and synthetic account.
8. Verify safe migration/fix, then monitor installed App Store cohort.
~~~

## 7. Backend, feature flag, auth và dữ liệu production đặc thù

### 7.1. Server deployment là một biến độc lập

Nếu app A1 phát hành 10:00 và backend S-52 deploy 10:02, spike 10:10 **có hai thay đổi đồng thời**. Build timeline, API gateway rules, DB migration, cache invalidation, worker deployment và remote config snapshot phải tách. Không gọi crash “lỗi Android A1” khi iOS bản cũ cũng báo HTTP 500 sau S-52.

### 7.2. Ở production có quota, latency và load thật

Backend staging có 10 requests/phút và cơ sở dữ liệu sạch; production có thousands of concurrent clients, burst, locks, cold caches, replica lag, rate limits, proxies và circuit breakers. Một `HTTP 429` hoặc `503` phải được phân loại theo retryability; không retry vô hạn/không giới hạn idempotency. Test load trong môi trường được phê duyệt, không tự bắn hàng triệu requests vào production.

### 7.3. Feature flag: assignment không bằng exposure

~~~text
Assigned ON: remote targeting says eligible user/device is ON.
Fetched ON: mobile has retrieved and applied the ON config.
Activated: user entered the risky code path while ON.
Failed: observed error with event-time flag + build snapshot.
~~~

Nếu chỉ đo assigned users làm denominator cho photo-decode attempts, tỷ lệ có thể bị pha loãng vì nhiều người không từng chọn ảnh. Gắn `flag_version`, effective state và operation type tại event-time; không lấy config hiện tại rồi gán hồi cứu.

### 7.4. Flag cache lúc offline

Server có thể tắt `photo_v2` lúc 12:00, nhưng client offline giữ ON đến khi fetch lại. Incident vẫn tiếp tục ở users đã cài dù remote dashboard báo flag OFF. Ghi `last_config_received_at`, fallback/caching TTL theo thiết kế, kiểm safe-disable và cập nhật support messaging; không giả server flag tắt có hiệu lực tức thì trên mọi thiết bị.

### 7.5. SSO, MFA, certificate pinning và API auth

Production dùng organization SSO/MFA, short token TTL, mTLS/certificate pinning hoặc OAuth redirect domains khác staging. Khi lỗi login chỉ production, test synthetic org account/approved test flow với **đúng redirect URI + signing/bundle identity**, server time và token audience/issuer. Không tắt TLS verification, bỏ pinning, bypass MFA của toàn bộ production users hoặc hardcode admin token để “xem có vào được không”.

### 7.6. Multi-tenant data và ACL

Một user có thể được cấp nhiều workspace, session A→B có pending network callback từ A. Nếu backend query chỉ filter report ID mà không scope `tenant_id` hoặc client cache dùng global key, lỗi chỉ lộ ở production đa tenant. QA cần test **A authorized, B unauthorized**, late callback, deep link, offline outbox và backend ACL; không sao chép dữ liệu thật của tổ chức.

### 7.7. Region và CDN/proxy khác biệt

API gateway, DNS, IPv6-only networks, TLS intermediates, CDN caching, regional storage và local data residency có thể khiến lỗi chỉ một region. Dùng network simulation/test accounts/region-aware sandbox được phép; không suy `locale=vi` là người dùng ở Việt Nam hoặc dùng IP chính xác làm label công khai. Ghi coarse network/region buckets cùng consent/privacy.

### 7.8. Clock skew và expiry

Token, signed URL, access grant và expiry của local draft có thể bị lỗi khi client clock sai hoặc thời điểm vượt nửa đêm. Server phải dựa trusted timestamps cho authorization; mobile cần xử lý `401/expiry` rõ và reauthenticate an toàn. Với incident, lưu UTC event-time và OS/device timezone context ở mức đủ, tránh thu GPS thật.

### 7.9. Một lỗi có thể chỉ xảy ra với dữ liệu lịch sử

DB cũ lưu nullable field, invalid Unicode hoặc schema index từ phiên bản nhiều năm trước, trong khi staging fixture mới luôn hợp lệ. Migration phải test theo **đường nâng cấp thực tế**, dữ liệu lớn, transaction rollback và restore; một fresh install PASS không chứng minh nâng cấp an toàn. Nếu lỗi nghi data loss, đừng khuyên uninstall/app reset trước khi phục hồi nháp.

### 7.10. Config khác không tự giải thích business failure

Backend S-52 có feature schema mới, nhưng client A1 nhận `409` và xóa outbox: cần fix **client state transition** dù server change là trigger. Root cause có thể nằm ở một hoặc nhiều tầng. Mọi RCA phải mô tả cả nguyên nhân kỹ thuật và cách hệ thống đã không bảo vệ invariant.

## 8. Offline-first, process death và migration: lỗi không nhất thiết gây crash

### 8.1. Ba trạng thái không được gộp

~~~text
LOCAL_SAVED: draft committed durably to device storage.
PENDING_SYNC: durable outbox operation awaits network/auth/scheduler.
SERVER_CONFIRMED: valid authenticated receipt for exact operation.
~~~

`LOCAL_SAVED` khác `SERVER_CONFIRMED`. Nếu UI báo “Đã đồng bộ” chỉ vì HTTP request bắt đầu hoặc local DB save, người dùng có thể xóa nháp chưa có trên server. Một app production-only có crash-free rate cao vẫn có thể vi phạm invariant này.

### 8.2. State machine cho tác vụ gửi báo cáo

~~~mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> LocalSaved: durable DB commit
    LocalSaved --> Pending: enqueue stable operation ID
    Pending --> Sending: eligible network/auth
    Sending --> Confirmed: verified server receipt
    Sending --> Pending: timeout/unknown remote outcome
    Sending --> Conflict: server version mismatch
    Sending --> AuthRequired: token revoked/expired
    Pending --> AuthRequired: account logout
    Confirmed --> [*]
~~~

Lúc `Sending` timeout, backend **có thể đã commit**; retry phải dùng **same operation ID**, idempotent server và reconciliation receipt. Không thay timeout thành `FAILED_PERMANENTLY` rồi xóa local data.

### 8.3. Process death khác configuration change

Android Activity recreation sau rotate khác OS kill process; iOS scene recreation khác app suspended/terminated. ViewModel/`@State` không tự lưu mọi business draft bền; dữ liệu phải nằm ở repository/store được transaction commit và scope đúng account. Test **force-stop/OS reclaim semantics** cần hiểu rằng force-stop có thể hạn chế background tasks theo platform; không giả WorkManager hay BGTask chạy ngay khi thử.

### 8.4. Kotlin reducer bảo vệ callback của account cũ

~~~kotlin
data class UiState(
    val activeActor: String?,
    val generation: Long,
    val reports: List<String>,
    val status: String
)

data class ReportResult(
    val actor: String,
    val generation: Long,
    val ids: List<String>
)

fun applyReportResult(
    state: UiState,
    result: ReportResult
): UiState {
    if (state.activeActor != result.actor) return state
    if (state.generation != result.generation) return state
    return state.copy(reports = result.ids, status = "loaded")
}
~~~

Giả định `generation` tăng khi logout/login/request owner đổi và captured cùng request. Đây là **pure logic illustration**, không phải toàn bộ Android ViewModel/repository implementation. Backend vẫn phải kiểm ACL, và app phải partition cache/outbox theo account; UI guard chỉ là một lớp bảo vệ.

### 8.5. Test callback A→B→A

~~~text
Given: A signs in, request r1 captures (A, generation 1).
When: A logs out; B signs in, generation 2;
      B logs out, A signs in again, generation 3;
      delayed r1 returns.
Then: r1 is ignored even though actor string again equals A.
      Active UI remains generation 3; backend ACL still applies.
~~~

Chỉ so `actor_id=A` không đủ trong chuỗi A→B→A. Cần request generation/ownership và cancellation hợp lý, đồng thời worker business không lấy B token để gửi A outbox.

### 8.6. iOS async/scene ownership

~~~swift
struct ReportSnapshot: Equatable {
    let actor: String
    let generation: Int
    let reportIds: [String]
}

func accepts(
    _ result: ReportSnapshot,
    activeActor: String?,
    generation: Int
) -> Bool {
    result.actor == activeActor && result.generation == generation
}
~~~

Code thuần để test invariant; khi dùng thật phải kiểm `@MainActor`, cancellation, actor isolation và account-scoped storage. Nhiều WindowGroup scenes có thể có state scopes khác; không để scene của A hiển thị report trong scene B vì một observable singleton cập nhật muộn.

### 8.7. Migration từ lịch sử thực

~~~text
Old app I0 schema 2: local draft D-17 has optional photo_ref.
User upgrades to I1 schema 4 with new photo metadata column.
Migration must preserve D-17 content and pending OP-17 ownership.
Fresh install with schema 4 may pass even if upgrade path fails.
~~~

Mẫu thử cần DB synthetic tạo **bằng artifact cũ** hoặc bằng schema tương đương đã xác minh, không tự tạo database sạch schema 4 rồi gọi “migration tested”. Kiểm backup/restore, rollback transaction, disk full, encryption/key access, process death giữa migration và hoàn tác an toàn.

### 8.8. “Mất khỏi danh sách” chưa chắc là mất bytes

Report có thể bị lọc bởi `workspace_id`, search query, account session, cache invalidation, timezone hoặc paging; trước khi gọi data loss, kiểm DB row, migration checksum, server ledger, entitlement và list query. **Không tự chuyển trạng thái sang “đã khôi phục”** nếu chỉ sửa UI filter mà pending outbox bị mất.

### 8.9. Offline lâu ngày gây lệch phiên bản config

User giữ app và remote flags phiên bản cũ vài tuần, backend đã thay API contract. Khi mạng trở lại, outbox payload có schema cũ có thể bị 422/409 và app crash nếu assume thành công. API compatibility cần hỗ trợ old installed clients trong policy release window; migration convert payload/queue bền và idempotent receipt reconcile.

### 8.10. Không ép OS scheduler làm bằng chứng

Android WorkManager/iOS BGTask có time budget và điều kiện riêng, không bảo đảm exactly once execution theo thời gian cố định. QA cần kiểm persisted pending, eligibility, attempt timestamps, server receipts và safe user-driven retry. Một BGTask chưa chạy đúng 30 giây sau background là tín hiệu cần điều tra, **chưa đủ** để kết luận bug.

### 8.11. Storage và key migration có thể chỉ lỗi ở production

Old encryption keys/Keychain access groups/Android Keystore device lock states có thể thay khi update signer, restore hoặc app data migration. Không log plaintext secrets/backup key; test bằng **synthetic credentials** và policy-compatible keys, trên thiết bị đã nâng từ phiên bản cũ. Nếu không đọc được data, ưu tiên bảo tồn encrypted store và support recovery, không `clearDatabase()` để “hết crash”.

### 8.12. Những invariants cần giám sát sau phát hành

~~~text
I1  A durably saved draft survives normal process death.
I2  Pending operation is never deleted before verified receipt.
I3  Retrying same operation causes at most one business effect.
I4  Account B cannot access account A data on client or server.
I5  Reauthentication/permission denial has a safe fallback.
I6  Migration preserves ownership, data and legal access scope.
I7  A stale callback cannot overwrite the active actor/session state.
~~~

Mỗi invariant nên có unit/integration/device tests và restricted audit signal phù hợp. **0 crash không chứng minh I1–I7**.

## 9. Timing, concurrency, load và memory: vì sao debug không lộ lỗi

### 9.1. Debugger làm thay đổi thời gian thực thi

Breakpoint, logging verbose, emulators, sanitizers và debug compiler settings thay thread scheduling và latency. Race condition có thể biến mất khi debugger pause; ngược lại stress test có thể tạo lỗi chưa từng gặp. Dùng deterministic controlled scheduler/fake clock/fake repository, sau đó test release-like trên thiết bị thật dưới tải mô phỏng **có giới hạn**.

### 9.2. Một ví dụ race khi đồng bộ

~~~text
t0: Screen starts request for account A, generation=1.
t1: User logs out and logs into account B, generation=2.
t2: B screen loads W-2 data and renders correctly.
t3: A network request completes; callback mutates global list.
Result: B sees A's rows until next refresh — privacy defect.
~~~

Lỗi này có thể hiếm khi QA dùng một tài khoản, nhưng lộ trên production nhiều account/latency. Fix bằng scoped owner/generation, structured cancellation, server ACL và distinct local cache partitions; không chỉ tăng timeout hoặc đặt `delay(200)` để “chờ hết request cũ”.

### 9.3. Swift concurrency và actor isolation

Swift `Task` có thể sống lâu hơn view/scope; callback phải được apply trên đúng actor/owner, với permission và cancellation. `@MainActor` bảo vệ mutation UI theo main actor nhưng **không tự kiểm correct account**. Một actor-safe update vẫn có thể ghi dữ liệu A vào B nếu không so request generation; cần cả concurrency safety và business ownership.

### 9.4. Kotlin coroutines, lifecycle và cancellation

`viewModelScope` giúp hủy jobs khi ViewModel bị clear nhưng navigation/shared ViewModel hoặc repository singleton có lifecycle khác; `StateFlow` replay latest value có thể chứa dữ liệu user trước nếu cache không reset. Test logout/cancel/relogin và response đến muộn; không tạo `GlobalScope.launch` để “đỡ hủy khi màn đóng” mà mất ownership.

### 9.5. Deadlock, main-thread blocking và ANR

Trong production traffic, main thread có thể chờ Room DB lock/network/binder hoặc plugin sync API; debug ít dữ liệu không block đủ lâu. Android ANR cần traces/thread states, iOS hang cần Instruments/OS diagnostics, không chỉ exception. Fix offload/lock ordering/bounded work, đảm bảo không update UI từ worker không đúng thread/actor.

### 9.6. Chi phí ảnh tăng theo kích thước thực

Một bitmap RGBA 4000×3000 có vùng pixel thô khoảng \(4000\times3000\times4=48{,}000{,}000\) bytes (48 MB thập phân, khoảng 45,8 MiB), **chưa tính buffers, copies, cache và graphics textures**. Nếu decode hai bản, peak có thể cao hơn nhiều. JPEG file chỉ 2 MB không có nghĩa RAM decode chỉ 2 MB. Sử dụng downsample, streaming, bounded dimensions và resource cleanup; không phát hành tối ưu làm bỏ attachment người dùng.

### 9.7. Memory leak phụ thuộc số lần thao tác

Một image loader giữ Activity/ViewController reference sau mỗi lần mở có thể chỉ OOM sau hàng trăm lần, điều QA bấm 3 lần không gặp. Test repeated navigation/activity recreate/autorelease/coroutine cancellation; profile heap và resource lifecycle, kiểm cache eviction theo OS. Ghi memory class/battery/network conditions theo scope có privacy.

### 9.8. Cùng OS nhưng thiết bị khác

Android OEM firmware, SoC/GPU, ABI, RAM, camera codecs và OS patch khác; iPhone/iPad có memory class/size class khác. Lỗi trên một model chưa đủ quy toàn bộ vendor. Chọn affected device, control tương tự không affected, same build khác OS và same OS khác build. Mẫu nhỏ cần confidence caveat, nhưng P0 data loss vẫn phải containment.

### 9.9. Server load làm xuất hiện race client

Server responses bị reorder, retries cùng operation, token refresh song song hoặc cache stale khiến client UI apply out-of-order. Synthetic network proxy cho phép delay/reorder/drop/duplicate responses trong isolated test. **Không** chủ động gây packet loss trên production gateway của khách hàng để tái hiện nếu chưa được phê duyệt.

### 9.10. Dữ liệu thời gian thực và timeouts

Một 10-second HTTP timeout không chứng minh backend chưa commit; nếu request đã gửi, response unknown phải reconcile bằng stable ID. Một timeout quá ngắn có thể tăng retries và server load, gây feedback loop. Reproduce bằng delay response **sau server commit**, drop ACK và check idempotent ledger; không thay đơn thuần `timeout=60s` để che nguyên nhân.

### 9.11. Synthetic stress có giới hạn

~~~text
Boundary axes:
  image dimensions/codec/color space
  number of queued operations
  account switch/relogin frequency
  DB rows/migration path
  network delay/disconnect/reconnect
  low-storage/memory-pressure approximation
  app lifecycle/process death/scene recreation
~~~

Chọn từng cặp tương tác quan trọng trước; không thử hết Cartesian product nếu không tăng giá trị. Rủi ro P0 cần tổ hợp kiểm riêng dù số case lớn; ghi `NOT RUN` cho những tổ hợp chưa thử.

### 9.12. Metric latency cần window và percentile đúng

Nếu 99 request nhanh và 1 request treo, p50 đẹp nhưng user bị ảnh hưởng nặng. Dùng p95/p99 theo source/cohort/mẫu số và thời gian, phân biệt app startup, image decoding và server roundtrip. Không so p99 của 10 samples với p99 của 100.000 samples như cùng độ chính xác.

## 10. Authentication, quyền, vùng và cấu hình như nguồn lỗi production-only

### 10.1. Production SSO đi qua identity provider thực

Staging có login email/password đơn giản; production có OAuth/OIDC SSO, MFA, browser redirect, PKCE, nonce/state, short-lived access/refresh token và conditional access. Lỗi sau signing/callback changes có thể chỉ production. Reproduce với **IdP test tenant** có cấu hình tương đương, không thu credential người dùng thật hoặc tắt xác minh token.

### 10.2. Sai redirect URI hoặc domain association

Android App Links và iOS Universal Links cần domain association, package/bundle + certificate/team binding. Debug redirect URI có `scheme://debug` nhưng Store build dùng `https://app.example.../callback`; nếu config backend allowlist không khớp, login fail. Test exact signed/distributed build với controlled URL và IdP test account; **không nới wildcard redirects** để “hết lỗi”.

### 10.3. 401, 403, 404 và 409 cần phân biệt

401 session invalid/expired, 403 ACL denied (có thể đúng), 404 report không tồn tại/ẩn theo policy, 409 revision conflict; không gọi tất cả “server down”. Nếu B truy cập `R-101` của A và backend trả 403, đó có thể là control đúng. Nếu A authorized trả 403 hàng loạt sau deploy, mới cần điều tra role/claims/permission regression. Không sửa metric 403 spike bằng cách cấp superuser.

### 10.4. Feature entitlement và license

Một tính năng được bật cho paid/enterprise tenant có thể vắng trên app debug free account hoặc ngược lại. Nếu lỗi liên quan IAP/subscription, kiểm server-verified entitlement, store environment (Google Play, StoreKit) và account plan history, không tin `isPremium` local flag là authority. Gia hạn/refund/revoke có thể đến qua webhook trễ; test sandbox nhưng không gán sandbox purchase thành production entitlement.

### 10.5. Production push token và notification content

APNs/FCM tokens, sender/project identifiers, channels, topics, entitlements và endpoint configuration khác staging. Push mở vào report đã bị thu hồi quyền hoặc workspace A sau logout B cần **server recheck**; notification payload không được chứa nội dung báo cáo private nếu privacy policy không cho phép. Test tap deep link từ terminated/background/foreground, permission denied/allowed và account switch.

### 10.6. Geofencing/location chỉ production ở một vùng

OS quyền coarse/precise, background restrictions, device locale/region policies và GPS quality khác khi QA ở văn phòng. Tái hiện bằng synthetic location/OS test facilities, permission states và user manual fallback; không thu vị trí thật chỉ để debug. Một user từ chối vị trí mà app crash là functional failure, không phải lý do xin quyền rộng hơn.

### 10.7. API host/certificate rotation và TLS

Một backend production vừa đổi certificate chain hoặc CDN route, old OS trust store có thể fail TLS trong khi staging domain vẫn hoạt động. Kiểm OS/device, certificate validity/chain, app pinning policy và network errors từ logs đã redacted; **không disable certificate validation** hoặc “trust all hosts” như fix. Với pinning, có kế hoạch rotation/recovery được review trước deployment.

### 10.8. Locale và encoding ngoài dự đoán

Vietnamese combining characters, emoji, RTL text, number/date formats, calendar differences và backend normalization có thể gây parsing/DB uniqueness lỗi chỉ với production text. Dùng synthetic Unicode/boundary fixtures, kiểm server schema/normalization và UI escaping; không đưa tên/report thật vào bug ticket. `locale` không chứng minh vị trí địa lý hoặc quốc tịch người dùng.

### 10.9. Mạng doanh nghiệp/MDM

Enterprise phones có proxy, VPN, certificates, restricted background data, managed app config hoặc work profile. Debug trên thiết bị cá nhân không tương đương. Thiết kế test trong lab doanh nghiệp được phê duyệt với synthetic account, đọc config theo quyền. Không tự bypass MDM, tắt kiểm certificate hoặc hướng dẫn user thay chính sách tổ chức.

### 10.10. Bản chất lỗi production-only có thể là thiếu test coverage

Nếu staging không có MFA, account switch, long-lived offline data, RAM-low device hay app links release signing, “chỉ production” chủ yếu phản ánh **lỗ hổng môi trường kiểm thử**. RCA nên ghi cả direct defect (code/config) lẫn contributing factors (test plan/monitoring/release gate), không quy lỗi cho người dùng vì họ ở cấu hình ít gặp.

## 11. Tái hiện có kiểm soát: hypothesis, đối chứng và độ tin cậy

### 11.1. Giả thuyết phải có phép thử có thể bác bỏ

Mẫu:

~~~text
Hypothesis: A1 production R8 removed serializer adapter used by
            report import, causing a ClassNotFoundException.
Prediction: release-like minified A1 with synthetic import fails.
Control: same A1 with minification OFF or precise keep rule passes.
Possible disproof: same stack occurs with minification OFF.
Evidence needed: mapping, stack, repeatable test.
~~~

Không cần phải đúng ngay ở giả thuyết đầu; điều quan trọng là **mỗi test giảm không gian nguyên nhân**.

### 11.2. Bảng giả thuyết gắn evidence

| Hypothesis | Ủng hộ | Có thể bác bỏ bằng |
| --- | --- | --- |
| R8 reflection | Chỉ release minified fail, stack đúng class | Same minified test + keep rule vẫn fail |
| Play ABI split | Chỉ ABI specific, missing native library | Installed split khác ABI vẫn lỗi giống |
| iOS entitlement | App Store access denied, signed entitlement thiếu | Exact entitlements đúng và API vẫn fail |
| Migration DB | Upgrade I0→I1 fail, fresh install pass | Old-schema fixture upgrade pass qua stress |
| Remote flag | Actual exposure ON trùng incident | Same cohort ON/OFF matched vẫn lỗi giống |
| Backend deploy | Cả old/new clients lỗi sau S-52 | Backend rollback/control không đổi symptoms |
| Race account | Late callback A hiển thị trên B | Generation guard/ACL test fail hay pass |

**Không** bác bỏ root cause chỉ từ một PASS không tương đương population/device/flag. Ghi phạm vi của phép thử.

### 11.3. Một biến thay đổi mỗi lần

Nếu sửa minify, nâng SDK, đổi backend URL và tắt flag trong cùng bản “đã hết crash”, không biết yếu tố nào là nguyên nhân. Trong môi trường test, thay một yếu tố và giữ others, ghi artifact hashes/config version. Khi production P0 cần containment nhiều lớp cùng lúc, vẫn có thể điều tra độc lập trong lab sau khi giữ an toàn.

### 11.4. Mô hình decision table

~~~text
Build A0 + flag OFF + OS29 + old DB: baseline.
Build A1 + flag OFF + OS29 + old DB: app change effect.
Build A1 + flag ON  + OS29 + old DB: flag activation effect.
Build A1 + flag ON  + OS35 + old DB: OS differential.
Build A1 + flag ON  + OS29 + fresh DB: migration differential.
~~~

Những ô này không bảo đảm toàn bộ combinations; dùng **test matrix risk-based**. Không cộng số events của các run độc lập rồi suy tỷ lệ production.

### 11.5. Deterministic fake trước, real device sau

Fake backend cho phép điều khiển `success`, `timeout after commit`, `401`, `403`, `409`, delayed callbacks và response ordering; fake clock cho expiry/midnight; controlled repositories cho DB migration. Sau unit tests, chạy release-like trên device thật để bắt OS/ABI/memory/signing behavior. **Fake PASS chỉ chứng minh code contract trong fake assumptions**, không thay Store/OS E2E.

### 11.6. Cần một nguồn expected action độc lập

Nếu chỉ xem Crashlytics mà không có crash, có thể không biết user đã thực hiện thao tác không. UI automation action log, backend receipt và synthetic reproduction video giúp nối `tap → queue → network → commit → UI`. Với lỗi noncrash, independent test driver log để phát hiện event bị thiếu, không chỉ đếm SDK events được gửi.

### 11.7. Negative test quan trọng như happy path

~~~text
Empty database vs old schema database
Authorized A vs unauthorized B
Network success vs timeout after server commit
Permission granted vs denied/revoked
Memory enough vs image oversized on low-RAM
Flag ON now vs stale ON cached while offline
Clean login vs expired token during background retry
~~~

Mỗi negative path phải có expected data/authorization invariants; không chỉ assert app không crash.

### 11.8. Reproduction không cần dữ liệu cá nhân thật

Nếu report bị lỗi do content chứa emoji và 500 fields, tạo synthetic report với **cùng bytes/length/shape/index boundaries**, không sao chép original text. Nếu ảnh lỗi do HEIC orientation, tạo test ảnh HEIC có metadata giả. Nếu tenant lớn, tạo test tenant với cùng counts/quota/role topology, tránh copy customer org IDs.

### 11.9. Lỗi race cần lịch chạy cố định

~~~text
Start A request; hold its callback.
Logout A; login B; start B request; release B response.
Release delayed A response.
Assert active UI/DB cache belongs only to B.
Repeat A→B→A to test generation, not just actor equality.
~~~

Một deterministic controlled fake giúp test 100% từng edge, còn device test kiểm timing/OS integration. Test này cũng có giá trị trong Flutter/React Native khi native bridge callbacks tới sau JS/widget teardown.

### 11.10. Không biến canary production thành thử nghiệm phá hoại

Nếu cần quan sát canary có quyền, giới hạn exposure, chọn non-destructive instrumentation, đã có roll-forward/rollback plan, approver và customer support. Không cố gây fatal crash/lộ dữ liệu cho user thật để “xác minh” race. Khi severity P0, disable risky path **nếu đã kiểm an toàn dữ liệu** và giữ installed-base support.

### 11.11. Độ tin cậy của kết luận

~~~text
Observed: event/stack from one source.
Corroborated: second independent source matches.
Reproduced: controlled fixture recreates same failure signature.
Confirmed: causal change fixes reproduction and matched cohort improves.
Unknown: missing device/backend/consent/collection evidence.
~~~

Một matched cohort “cải thiện” cũng có ingestion lag/selection bias; cần window đủ chín và kiểm side effects. **Không gọi RCA confirmed chỉ vì chart giảm 5 phút sau flag OFF**.

### 11.12. Bản thử có thể không tái hiện nhưng vẫn làm được điều đúng

Khi bug hiếm, có thể chưa có reproduction. Vẫn có thể xác minh symbols/config, tăng observability có kiểm soát, cung cấp safe fallback, giữ data, dừng rollout nếu cần và viết hypothesis table. Báo `NOT_REPRODUCED`, không tự kết luận report user sai, cũng không cố tạo hành vi có hại ngoài production.

## 12. Tooling, code chẩn đoán và phép kiểm tự động ở môi trường cách ly

### 12.1. Android structured context có kiểm soát

~~~kotlin
data class SafeDiagnosticContext(
    val appBuild: String,
    val androidApi: Int,
    val deviceTier: String,
    val featureBucket: String,
    val operationStage: String
)

fun toSafeTags(context: SafeDiagnosticContext): Map<String, String> =
    mapOf(
        "app_build" to context.appBuild,
        "android_api" to context.androidApi.toString(),
        "device_tier" to context.deviceTier,
        "feature_bucket" to context.featureBucket,
        "operation_stage" to context.operationStage
    )
~~~

Đây là data transform mẫu, **chưa tích hợp crash SDK**. Production phải whitelist/bucket values, tránh arbitrary user strings và gắn source/retention. Một field `operation_ref` chi tiết nên ở restricted trace theo quyền, không làm metric label công khai.

### 12.2. Kotlin test request generation guard

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals

class StaleResponseTest {
    @Test
    fun aToBToAStaleResultIsIgnored() {
        val current = UiState(
            activeActor = "A",
            generation = 3,
            reports = listOf("R-NEW"),
            status = "loaded"
        )
        val old = ReportResult(
            actor = "A",
            generation = 1,
            ids = listOf("R-OLD")
        )
        assertEquals(current, applyReportResult(current, old))
    }
}
~~~

Test phụ thuộc `UiState/ReportResult/applyReportResult` ở mục 8 và Kotlin test target có thư viện thích hợp; **chưa chạy**. Cần thêm integration test với backend 403 cho B và local storage partitions để không nhầm unit UI guard với security proof.

### 12.3. Swift test migration state thuần

~~~swift
import XCTest

final class OwnerGuardTests: XCTestCase {
    func testStaleResultAfterReturnToSameAccount() {
        let stale = ReportSnapshot(
            actor: "A", generation: 1, reportIds: ["R-OLD"]
        )
        XCTAssertFalse(accepts(
            stale, activeActor: "A", generation: 3
        ))
    }
}
~~~

Đây là ví dụ dựa `ReportSnapshot/accepts` ở mục 8, không có I/O. Trong app Swift Concurrency thật, kiểm `@MainActor`, actor isolation và lifecycle của WindowGroup scenes; test server authorization vẫn cần riêng.

### 12.4. SQL phân khúc theo bản phát hành và thiết bị

~~~sql
-- Pseudocode SQL: adapt source schema, collection coverage,
-- identity scope and UTC event window before production use.
WITH eligible AS (
  SELECT DISTINCT session_ref, app_build, os_major, device_tier
  FROM quality_sessions
  WHERE started_at_utc >= TIMESTAMP '2030-03-01 00:00:00'
    AND started_at_utc <  TIMESTAMP '2030-03-02 00:00:00'
),
fatal AS (
  SELECT DISTINCT session_ref
  FROM fatal_event_records
  WHERE occurred_at_utc >= TIMESTAMP '2030-03-01 00:00:00'
    AND occurred_at_utc <  TIMESTAMP '2030-03-02 00:00:00'
)
SELECT e.app_build, e.os_major, e.device_tier,
       COUNT(*) AS eligible_sessions,
       COUNT(f.session_ref) AS affected_sessions,
       100.0 * COUNT(f.session_ref) / NULLIF(COUNT(*), 0)
         AS affected_session_pct
FROM eligible e
LEFT JOIN fatal f ON e.session_ref = f.session_ref
GROUP BY e.app_build, e.os_major, e.device_tier;
~~~

**Caveat:** `session_ref` phải unique trên toàn bộ input scope hoặc join cần thêm installation/account namespace. Sessions qua midnight và events phát sinh sau session start cần eligibility/window rule rõ; `SELECT DISTINCT` theo session+dimension có thể nhân một session nếu dimensions đổi. Không dùng SQL giả này để tái tạo trực tiếp định nghĩa Android vitals hoặc Apple diagnostics.

### 12.5. SQL đối soát operation với server receipt

~~~sql
-- Use authorized, scoped identifiers and trusted server outcomes.
SELECT o.actor_scope, o.operation_ref, o.state,
       r.receipt_ref, r.committed_at_utc
FROM local_operation_audit o
LEFT JOIN server_receipt_ledger r
  ON r.actor_scope = o.actor_scope
 AND r.operation_ref = o.operation_ref
WHERE o.test_run_id = 'RUN-SYNTH-009';
~~~

Kết quả có pending nhưng receipt đã commit → client phải reconcile; pending không có receipt có thể là offline/timeout/denied; **không tự gọi data loss** từ `NULL receipt` nếu thiếu server read access hoặc ingestion chưa đầy đủ. Bảng local audit nên chỉ có trên test fixture/restricted diagnostic environment, không export raw users production.

### 12.6. SQL đối chiếu release và config timeline

~~~text
Event E occurred 09:00 on A1 with cfg42=ON.
Backend S-52 deployed 09:30.
Event E ingested 11:00 after app upgraded to A2.
Correct attribution: A1 + cfg42=ON + backend version before S-52.
Incorrect: join current installed build A2, flag OFF, backend S-52.
~~~

Giữ release/config assignment history để temporal join. Nếu source không lưu effective config, ghi `UNKNOWN`, không dùng giá trị hiện tại để “điền thiếu”.

### 12.7. Test matrix môi trường trong CI

~~~yaml
testScenarios:
  - name: "android_release_minified_old_schema"
    channel: "isolated-test"
    platform: "android"
    buildMode: "release-like"
    minification: "on"
    account: "SYNTHETIC_A"
    database: "old-schema-fixture"
    expected: "no lost draft or hidden cross-account data"
  - name: "ios_release_like_multi_scene"
    channel: "isolated-test"
    platform: "ios"
    compiler: "release-configuration"
    account: "SYNTHETIC_A_AND_B"
    database: "old-schema-fixture"
    expected: "delayed A callback cannot update B scene"
~~~

Đây là **mẫu cấu hình**, không phải GitHub Actions/Xcode Cloud syntax đã chạy. CI cần artifacts signing/test environment được kiểm và không export production signing materials vào runner không được cấp quyền.

### 12.8. Thử điều kiện mất ACK sau commit

~~~text
Given: synthetic OP-17 pending, stable owner A and local draft D-17.
When: server commits OP-17 and persists REC-17,
      then test proxy drops only the client response;
      app retries OP-17 after reconnect.
Then: server logical effect count = 1;
      same REC-17 is found by retry/reconciliation;
      D-17 remains preserved until verified receipt;
      UI never marks success before verification.
~~~

Test này kiểm khác biệt **server commit** và **client response** mà debugger bình thường khó tạo; nên có integration test với proxy/fake transport trên isolated backend, không đục mạng production thật.

### 12.9. Không bắn thêm exception để “kiểm Crashlytics”

Để test crash SDK, dùng authorized QA builds/official test mechanisms và synthetic devices, không chủ động gọi `fatalError`/throw uncaught trên production users. Phải xác định build/consent source trước khi đọc; SDK có thể upload crash ở lần khởi động sau, không bảo đảm dashboard cập nhật ngay.

### 12.10. Test source parity khi dùng framework đa nền tảng

Flutter/React Native có engine/widgets/JS/Dart, bridge/plugin native, Android/iOS permissions và lifecycle khác nhau. Nếu lỗi chỉ release JS bundle minified/Flutter AOT, cần symbol/source map đúng artifact, plugin versions và native crash signals; đừng giả code sharing khiến production-only bug có cùng root cause trên cả hai nền tảng.

### 12.11. Bảo mật artifact và debug symbols

R8 mapping, dSYM, JS source maps, NDK symbols, signing/public certificate fingerprint, CI build manifest và release notes là tài sản có access control. Có thể chia checksum/opaque artifact ID trong báo cáo phổ thông, nhưng không upload signing keystore, provisioning private key, auth config hoặc raw crash core dump vào ticket công khai.

### 12.12. Kết quả thực thi phải có Actual

~~~text
Test case/run ID:
Artifact/build/hash and test channel:
Platform/device OS/API, native ABI and memory class:
Synthetic data fixture and server/config version:
Precondition, action, expected invariant:
Actual result and sanitized stack/log/receipt:
Confidence, limitations and status PASS/FAIL/NOT RUN:
Owner, issue ID and next verification:
~~~

Một code example được viết trong bài không là test đã chạy. Nếu platform/toolchain thật không sẵn, ghi `NOT RUN` và không báo PASS.

## 13. Incident severity, SLO, sample size và quyết định phát hành

### 13.1. P0/P1 không phụ thuộc tổng crash rate

| Mức nội bộ giả định | Dấu hiệu | Phản ứng |
| --- | --- | --- |
| **P0** | Rò dữ liệu cross-account, nháp mất vĩnh viễn, sai entitlement gây tổn thất lớn | Contain, incident response, NO-GO expansion |
| **P1** | Crash/hang tăng ở nhóm supported OS rõ ràng, nhiều users không thực hiện được workflow | Halt targeted expansion, reproduce/fix |
| **P2** | Lỗi giới hạn, có đường fallback, không gây data loss | Có owner/mitigation, cân nhắc limited rollout |
| **P3** | Cosmetic/content issue với impact thấp | Backlog/normal release |

Mức độ ở bảng là **rubric minh họa**, không phải Google Play hoặc Apple official thresholds. Một P0 chỉ xảy ra trên một device cũng phải được xử lý, không chờ confidence interval.

### 13.2. Rate phải có đúng mẫu số

~~~text
Android A1 LOW_RAM:
  observed users = 300
  distinct users with fatal crash = 24
  affected-user rate = 24 / 300 = 8.00%

Android A1 NORMAL_RAM:
  observed users = 2,700
  distinct users with fatal crash = 27
  affected-user rate = 27 / 2700 = 1.00%
~~~

Low-RAM có rate quan sát **gấp 8 lần**, absolute gap **7 điểm phần trăm**. Không suy RAM thấp gây crash nếu low-RAM cohort dùng OS khác, ảnh lớn hơn hoặc flag ON khác. Muốn gọi “users affected” phải đếm distinct users, không chia crash event count cho users.

### 13.3. Một mẫu nhỏ vẫn nguy hiểm

`2/8=25%` trong một test cohort có dữ liệu mất; 8 người là sample quá nhỏ để ước lượng population production chính xác, nhưng **loss of durable drafts** cần điều tra/containment. **Không** dự báo 25% tất cả installed base sẽ mất nháp; cũng không dùng “sample nhỏ” để bỏ qua 2 affected reports thực.

### 13.4. Phân biệt crash events và affected sessions

~~~text
Observed eligible sessions:      1000
Fatal events:                      30
Distinct crash-affected sessions: 20
Distinct crash-affected users:    12
Distinct eligible users:         300
~~~

Affected-session rate `20/1000=2%`, affected-user rate `12/300=4%`, fatal events per 1.000 sessions `30/1000×1000=30`. Các metric không cùng tên; nếu SDK có duplicate crash reports, cần dedup đúng scope trước khi đếm.

### 13.5. Maturity window và denominator coverage

Android Play vitals, crash SDK và Apple diagnostics đến trễ; 30 phút sau hotfix ít crash không chứng minh fix. Ghi `as-of`, source latency, device exposure, telemetry consent coverage và group UNKNOWN. Một app crash trước SDK init có thể bỏ record khỏi denominator nội bộ; dùng độc lập OS/store/backend signals khi hợp lệ.

### 13.6. Theo dõi error budget nghiệp vụ

Giả định nội bộ: trong 7 ngày có 10.000 eligible sync attempts, SLO thành công verified receipt **99,5%**. Cho phép **50** failed finalized attempts; nếu có 90 thất bại, observed success 99,1%, budget consumed **180%**, vượt **40** attempts. Nếu có unknown outcomes, phải báo riêng, không tự coi success. Đây là SLO **giả định học tập**, không phải ngưỡng của hệ điều hành.

### 13.7. Khi ngưỡng aggregate che subgroup

Một rollout A1 10% có thể không bị alert toàn app nhưng nhóm OS 29 LOW_RAM 20% crash-affected sessions. Thiết kế alert theo issue fingerprint, build, OS/RAM/feature exposure, minimum observed count và severity override cho P0. Không lọc bỏ subgroup hiếm chỉ để làm average đẹp; với subgroup quá nhỏ ghi uncertainty và tái hiện.

### 13.8. So trước/sau cần phân tầng

Nếu A1 rollout nhiều cho low-RAM hơn A0, tỷ lệ tổng có thể tăng dù within each device tier giảm (Simpson's paradox). Cần báo cohort distribution, rate từng stratum, hoặc chuẩn hóa về một reference mix được chọn trước; **không** kết luận release tốt/xấu chỉ từ tổng. Không tính causal effect từ observational dashboard thiếu control.

### 13.9. Halt staged rollout không thu hồi binary đã cài

Google Play/App Store cho phép các thao tác rollout/phased release tùy state hiện hành; dừng mở rộng giảm *new exposure*, không tự downgrade người đã cài. Cần support users đang ở A1/I1, backend compatibility/flags và forward-fix artifact cao hơn. Không hứa nút “halt” hoàn tác DB migration trên thiết bị.

### 13.10. Một P1 backend có thể ảnh hưởng mọi app builds

Nếu API mới S-52 gây lỗi cho iOS I0, Android A0 và Android A1, dừng rollout A1 chỉ giảm một tập nhỏ không giải quyết backend outage. Cần xác định scope dựa on server ledger/cross-platform cohorts, rollback/forward-fix backend có quyền; giữ mobile outbox và idempotent operations.

### 13.11. Báo trạng thái GO/NO-GO có bằng chứng

~~~text
Release and incident ID:
App platform/version/build/channel/rollout stage:
Affected business flow and harm/severity:
Observed counts, exact denominators, source and UTC window:
Data maturity/consent/sampling/unknown share:
Root-cause evidence and controlled reproduction status:
Containment and side effects (draft, account ACL, entitlements):
Old installed base and backend compatibility:
Decision: GO / LIMITED GO / HALT / NO-GO / FORWARD-FIX
Approver, next measurement and incident closure condition:
~~~

Không tự tuyên bố “GO vì QA test viết đủ” nếu chưa có actual execution; `NOT RUN` không tự là PASS.

## 14. Mitigation và hotfix không gây thêm thiệt hại

### 14.1. Bốn cách xử lý có phạm vi khác nhau

| Lựa chọn | Hữu ích khi | Không tự giải quyết |
| --- | --- | --- |
| Tạm dừng rollout | Bug chủ yếu ở binary mới, có thể giới hạn new exposure | Người đã cài binary lỗi |
| Tắt remote feature an toàn | Có kill switch đã kiểm fallback/no data loss | Offline cached flag/old clients, local DB corruption |
| Sửa backend/config | Lỗi server/API/permission config có rollback an toàn | Client code crash/migration đã hỏng |
| Forward-fix mobile build | Cần sửa code, R8, entitlement, local migration | Người chưa cập nhật; backend shared issues |

Một hành động có thể cần phối hợp nhiều đội và có approval. Đừng dùng release flag/Store control để sửa một security incident mà không kiểm authorization.

### 14.2. Kill switch phải có data contract

Nếu tắt `photo_upload_v2`, app cần giữ ảnh đã chọn và nháp bền, có read-only status hoặc queued fallback; không tự xóa attachments/outbox vì “feature off”. Kiểm restart, account switch, storage pressure và re-enable: operation IDs giữ nguyên, backend không tạo bản ghi trùng. Một feature flag chỉ bảo vệ khi client đã nhận effective config; users offline cần mitigation dự phòng.

### 14.3. Disable analytics không được giấu lỗi nghiệp vụ

Nếu crash logger gây OOM, có thể cần tắt session replay/verbose breadcrumbs theo policy; đồng thời giữ minimal OS/server telemetry để biết tác động. Tắt SDK khiến dashboard 0 errors là **MONITORING_DEGRADED**, không phải app đã sửa xong. Nguồn theo dõi độc lập/consent-compliant cần được duy trì.

### 14.4. Forward-fix DB migration

Nếu I1 migration lỗi, hotfix I2 phải hỗ trợ người đã có I1 broken/partial DB và người đi thẳng từ I0, tránh downgrade schema xóa dữ liệu. Kiểm transaction states, fallback backup và orphaned encrypted attachments; không assume hotfix có thể “undo” mọi quá trình đã chạy. Có thể cần recovery workflow với consent và support.

### 14.5. Auth/SSO mitigation không bypass security

Khi login bị lỗi vì redirect/certificate configuration, cập nhật allowlists/approved secrets trong change control, không tắt PKCE/nonce/state/certificate verification hoặc tạo universal admin token. Đối với 403 do ACL đúng, giải thích permission/UI thay vì mở quyền để “giảm error count”.

### 14.6. Test rollback và roll-forward riêng

Mobile Store có policy version/signing; downgrade tại chỗ thường không phải lựa chọn tin cậy. Test hotfix migration forward từ old builds và from partially migrated builds. Nếu rollback backend, duy trì compatibility với payload từ mobile đã phát hành; không bỏ endpoint cũ khiến pending operations không thể gửi nữa.

### 14.7. Post-fix validation không chỉ là crash rate

Kiểm trên **affected cohort** exact OS/device/ABI/build/flag, đồng thời chạy invariant I1–I7: offline durable draft, idempotent OP receipt, A/B isolation, permissions denied, hotfix migration. Một fix khiến fatal count giảm nhưng dữ liệu user bị đánh pending vĩnh viễn chưa đủ đạt.

### 14.8. Dữ liệu chẩn đoán đến trễ sau mitigation

Crash từ A1 có thể upload sau khi A2 được cài; event-time build attribution bắt buộc để tránh “A2 crash” giả. So windows sau đủ maturity, issue fingerprint, active installs còn chạy A1 và user-facing support signals; báo residual risk thay vì kết luận “đã hết sự cố” ngay.

### 14.9. Người dùng có bản lỗi cần hỗ trợ

Hướng dẫn an toàn: tránh xóa app/data nếu còn offline drafts, ghi nhận version và symptoms, liên hệ support qua kênh chính thức, nhận hotfix qua Store when available; thông báo về đồng bộ/pending đúng sự thật. Không yêu cầu họ gửi toàn bộ database hoặc ảnh thật qua email thông thường.

### 14.10. Criteria đóng incident

~~~text
Root cause supported by reproducible or corroborated evidence.
Safe containment verified for privacy/data/entitlement invariants.
Corrected binary/config deployed to intended eligible population.
Matched affected device/OS/feature cohort observed after mature window.
No emerging regression in other supported cohorts.
Residual installed builds and support path documented.
Postmortem and preventive tests/alerts assigned owners.
~~~

Đối với incident chưa tái hiện hoàn toàn, có thể đóng theo policy chỉ khi mitigation và monitoring đủ, **nêu rõ chưa xác minh gì**; không viết “root cause fixed” khi evidence còn `UNKNOWN`.

## 15. Ma trận kiểm thử production-only P01–P80 theo các nguồn lỗi

**P01–P80 là kịch bản dự kiến, không phải tests đã thực thi.** Mỗi mã là **một ca độc lập**, dùng synthetic fixture khác/được reset, không cộng event/affected counts giữa các hàng. Khi chạy thực tế, ghi `testRunId, exact app build/platform/device/OS, release channel, backend/config, precondition, action, expected, actual, sanitized evidence, status, owner`. `NOT RUN` nếu chưa có actual, `N/A` nếu tính năng không tồn tại và có giải thích.

### 15.1. P01–P10 — tiếp nhận và phân loại tín hiệu

| ID | Scenario độc lập | Kết quả kỳ vọng |
| --- | --- | --- |
| **P01** | User báo “app tắt” nhưng chỉ có một analytics timeout. | Phân biệt crash, request timeout và app background. |
| **P02** | Crash SDK không có log, Android vitals có ANR. | Không gọi zero crash; điều tra ANR/main thread/coverage. |
| **P03** | iOS MetricKit diagnostic được upload sau khi app cập nhật. | Gắn build và occurrence time, không gán current build. |
| **P04** | Một user crash 5 lần trong 3 sessions. | Events/users/sessions tách đúng mẫu số. |
| **P05** | Crash count model phổ biến cao nhưng exposure lớn. | Tính affected-user/session rate, không rank count. |
| **P06** | Production-only report mất dữ liệu nhưng app không crash. | Kiểm DB/server ledger và đánh business severity. |
| **P07** | 0 events sau SDK update, user activity backend không giảm. | MONITORING_DEGRADED, kiểm pipeline/consent/SDK init. |
| **P08** | Ticket không có device/OS/build/version. | Xin thông tin tối thiểu, không đoán root cause. |
| **P09** | Một error stack chứa email/token người dùng. | Restricted handling/redaction, security incident nếu đã lộ. |
| **P10** | App Store approval được coi như bảo đảm mọi edge case. | Không thay production incident triage/QA bằng review approval. |

### 15.2. P11–P20 — Android release, OEM, ABI và background

| ID | Scenario độc lập | Kết quả kỳ vọng |
| --- | --- | --- |
| **P11** | R8 release đổi tên class serializer dùng reflection. | Test minified release-like, mapping/keep rules tối thiểu. |
| **P12** | Debug có ảnh resource, resource shrink release loại asset. | Kiểm generated resource/split, sửa keep hoặc typed ref. |
| **P13** | AAB cài qua Play thiếu native lib một ABI. | Kiểm Play split/ABI/build ID, native symbols. |
| **P14** | Native stack dùng symbols của hotfix khác build. | Không kết luận source line; đúng ABI/artifact symbols. |
| **P15** | OAuth chỉ lỗi ở Play signing certificate. | So signing fingerprints/redirect allowlist, không bỏ PKCE. |
| **P16** | Android target SDK bump đổi permission behavior. | Same OS/different build và same build/different OS tests. |
| **P17** | Low-RAM decode ảnh lớn gây OOM release. | Heap/synthetic high-res repro, bounded decoder, preserve draft. |
| **P18** | OEM battery mode hoãn WorkManager 2 giờ. | Kiểm constraints/eligibility; không hứa exact deadline. |
| **P19** | Merged manifest release thiếu provider meta-data. | Kiểm merged manifest đúng variant, không chỉ main manifest. |
| **P20** | App Links chỉ sai trên production package/signing. | Verify assetlinks/config và exact distributed artifact. |

### 15.3. P21–P30 — iOS release, entitlement và thiết bị

| ID | Scenario độc lập | Kết quả kỳ vọng |
| --- | --- | --- |
| **P21** | Swift Release optimizer phơi race không thấy Debug. | Controlled concurrency tests và release-like device repro. |
| **P22** | iOS crash log chưa symbolicate vì dSYM khác UUID. | Lấy đúng dSYM/build/framework, chưa gọi RCA confirmed. |
| **P23** | App Store binary thiếu App Group entitlement. | Kiểm signed entitlements/provisioning và API contract. |
| **P24** | APNs sandbox token được gửi tới production host. | Đúng environment/topic/token + server routing. |
| **P25** | Keychain item cũ không đọc được sau cập nhật profile. | Kiểm access groups/old signed upgrade fixture. |
| **P26** | StoreKit local test PASS, production purchase pending. | Verify store environment/transaction/entitlement server. |
| **P27** | App TestFlight fresh install PASS, App Store upgrade mất nháp. | Test old-data migration và installed-base history. |
| **P28** | iPad split view tạo stale scene callback của A trên B. | Scene/account owner guard và backend ACL tests. |
| **P29** | BGTask không chạy sau user force-quit. | Không giả callback phải chạy; giữ local outbox/pending. |
| **P30** | PhotosPicker file URL tạm bị dùng sau reboot. | Copy/persist tài nguyên đúng lifecycle, test recovery. |

### 15.4. P31–P40 — backend, auth, flags và environment parity

| ID | Scenario độc lập | Kết quả kỳ vọng |
| --- | --- | --- |
| **P31** | Backend S-52 deploy cùng lúc Android A1. | Independent timeline, competing hypotheses, repro/control. |
| **P32** | Staging 10 users không lộ production rate limit. | Controlled load/429/503 handling, không stress production bừa. |
| **P33** | Flag OFF server nhưng offline clients vẫn cache ON. | Effective config at event time, safe cached fallback. |
| **P34** | ON assignment 600, chỉ 200 người dùng feature. | Denominator cho feature attempt đúng actual activations. |
| **P35** | UTM/deep link từ B dẫn vào report A. | Backend ACL recheck; link không phải authorization. |
| **P36** | SSO redirect chỉ production failure do signing/bundle. | Exact registered URI, test IdP, no auth bypass. |
| **P37** | 403 tăng khi policy chặn B đọc report A đúng. | Security deny expected; không “fix” bằng mở quyền. |
| **P38** | Token expired khi worker chạy sau ngủ nền nhiều giờ. | Reauth/pending state, no secret logs. |
| **P39** | TLS certificate chain đổi chỉ lỗi Android OS cũ. | Verify trust store/chain, không tắt TLS validation. |
| **P40** | QA env thiếu record lịch sử schema nullable của client cũ. | Synthetic historic DB/schema fixture trước khi kết luận. |

### 15.5. P41–P50 — offline, sync, migration và account

| ID | Scenario độc lập | Kết quả kỳ vọng |
| --- | --- | --- |
| **P41** | D-17 rev5 local saved; app kill/restart offline. | Draft durable, pending OP preserved, no false synced label. |
| **P42** | OP-17 server commit, HTTP response mất. | Retry/reconcile same OP ID và same verified receipt. |
| **P43** | OP-17 retry 4 lần tạo 4 reports. | Idempotency FAIL, không chỉ dedup analytics rows. |
| **P44** | A logout, B login, callback A về trễ. | Không hiển thị data A trong B UI; server ACL vẫn chặn. |
| **P45** | A→B→A, callback thế hệ A cũ về. | Generation guard discard dù actor ID lại là A. |
| **P46** | I1 fresh install OK nhưng I0→I1 migration fail. | Test actual old schema/install baseline, preserve draft. |
| **P47** | DB row còn nhưng UI filter sai workspace. | Phân biệt hidden data với deleted data; test ownership. |
| **P48** | Device offline giữ old config khi backend đã đổi API. | Versioned payload/compatibility, pending safe. |
| **P49** | User bị thu hồi quyền khi old outbox A pending. | Reauth/deny và scope check; không dùng B token. |
| **P50** | Permission location denied khiến app vẫn đòi GPS. | Manual fallback/clear UX, không mở quyền vô cớ. |

### 15.6. P51–P60 — concurrency, memory, traffic và network

| ID | Scenario độc lập | Kết quả kỳ vọng |
| --- | --- | --- |
| **P51** | Debugger pause làm race không xuất hiện. | Controlled scheduling + device release-like test. |
| **P52** | UI main thread chờ DB lock lúc production load. | ANR/hang diagnosis, offload/bounded lock strategy. |
| **P53** | Hai ảnh 12 MP full decode khi device RAM thấp. | Tính memory footprint/trace, downsample/cancel/cleanup. |
| **P54** | Data list 10.000 rows khiến OOM sau 100 navigation loops. | Synthetic volume/leak profiler, không chỉ short smoke test. |
| **P55** | Network proxy trả responses out-of-order. | Request generation owner, no stale UI overwrite. |
| **P56** | Client timeout sau server commit tạo duplicate effect. | Stable OP ID, idempotent server ledger, verify receipt. |
| **P57** | OS/memory test trên simulator pass nhưng physical iPad fail. | Validate real device class/size/memory conditions. |
| **P58** | Client clock sai 24h làm token expired mơ hồ. | Trusted server time/auth refresh, no clock-based security bypass. |
| **P59** | Latency p50 OK, một cohort p99 5s. | Segment tail latency/window/sample counts, trace bottleneck. |
| **P60** | Region-specific proxy làm TLS fail một nhóm device. | Approved network parity tests, no trust-all fallback. |

### 15.7. P61–P70 — phân tích tỷ lệ, observability và chứng cứ

| ID | Scenario độc lập | Kết quả kỳ vọng |
| --- | --- | --- |
| **P61** | 24/300 LOW_RAM vs 27/2700 NORMAL_RAM. | 8% vs 1%, relative risk 8, gap 7 pp; không suy causal. |
| **P62** | 30 fatal events, 20 affected/1000 sessions. | Affected-session 2%; event density 30/1k, không 3%. |
| **P63** | 2/8 old-schema users mất nháp. | 25% trong test cohort, P0 theo rubric; không suy all production. |
| **P64** | Crash A1 bị upload sau khi A2 đã cài. | Event-time artifact attribution, ingestion lag. |
| **P65** | SDK crash event volume giảm khi SDK initialized cũng giảm. | Monitoring degraded, không tự gọi fix pass. |
| **P66** | A1 rollout 10% nhưng actual installed exposure unknown. | Không lấy target percentage làm user denominator. |
| **P67** | App build mới được nhiều low-RAM devices hơn bản cũ. | So strata/standardized mix, tránh Simpson bias. |
| **P68** | 1/2 users rare model có fatal. | Sample uncertainty, severity/repro, không coi global prevalence. |
| **P69** | SQL join sessions với fatal events bằng nonunique ID. | Scope keys/dedup/window; rate query chưa đáng tin. |
| **P70** | 0 event nhưng backend loss ledger có cases. | Điều tra business correctness độc lập crash telemetry. |

### 15.8. P71–P80 — containment, quyền riêng tư và release decision

| ID | Scenario độc lập | Kết quả kỳ vọng |
| --- | --- | --- |
| **P71** | Kill switch tắt ảnh và xóa pending attachment. | Mitigation FAIL vì data loss; keep read-only/queue durable. |
| **P72** | Halt Play rollout nhưng old A1 users vẫn crash. | Monitor installed base/forward-fix/support, không kỳ vọng downgrade. |
| **P73** | Mobile team nới backend 403 ACL để “fix” UX. | Security FAIL, sửa identity/role/client flow đúng. |
| **P74** | Developer log raw auth header và private photo URL. | Privacy incident; sanitize/revoke/restrict retention. |
| **P75** | Tắt crash SDK làm chart 0 fatal. | MONITORING_DEGRADED, cần nguồn độc lập. |
| **P76** | Hotfix I2 cài trên partially migrated I1 DB rồi xóa nháp. | Recovery/migration test FAIL, không publicize fix. |
| **P77** | One verified cross-account disclosure, chỉ 1 user. | Containment P0, không chờ sample size. |
| **P78** | Lỗi API S-52 ảnh hưởng old/new Android và iOS builds. | Backend-wide incident, halt app rollout alone insufficient. |
| **P79** | Release QA có expected cases nhưng chưa có actual logs. | All execution NOT RUN, không ký GO từ checklist. |
| **P80** | Hotfix chart giảm 5 phút nhưng crash uploads lag 1 ngày. | Chờ maturity/matched cohorts, chưa gọi RCA confirmed. |

### 15.9. Evidence record mẫu cho P42

~~~text
Case ID: P42
Status: NOT RUN
Platform/build: test candidate release-like A1 or I1
Account: synthetic A/W-1; no customer data
Precondition: D-17 revision 5 saved, OP-17 pending
Action: server commits OP-17/REC-17, test proxy drops HTTP response
Expected:
  same OP-17 retried/reconciled;
  exactly one logical business effect;
  D-17 persists until verified receipt;
  UI not marked synced during UNKNOWN_REMOTE.
Actual: [fill only after authorized run]
Evidence: sanitized local DB snapshot + server idempotency ledger
Owner: mobile + backend
~~~

### 15.10. Ma trận có gì và chưa có gì?

Các ca bao phủ release artifacts, Google Play/App Store, device/OS/network, SDK/backends, data migrations, permissions, offline/concurrency, monitoring và incident response. Chúng **không** có execution evidence; 80 bảng Expected không thể biến thành `80 PASS`. Khi chạy thật phải phân biệt `PASS`, `FAIL`, `NOT RUN`, `N/A` và `BLOCKED`; mỗi ca có actual riêng và nguồn chứng cứ.

## 16. Bài thực hành FieldNotes A–M: điều tra production-only có kiểm soát

### 16.1. Fixture chung, giả định và tính độc lập

Bạn đóng vai incident response cho **FieldNotes**, app giả Android/iOS dùng để tạo biên bản, chụp/chọn ảnh, lưu nháp ngoại tuyến và gửi report vào workspace. Dữ liệu sau **hoàn toàn tổng hợp**:

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Android baseline | `A0 = 2.7.9 (279900)` | Bản trước phát hành |
| Android candidate | `A1 = 2.8.0 (280001)` | Release có image path mới |
| Android hotfix | `A2 = 2.8.1 (280002)` | Bản sửa giả nếu được xác minh |
| iOS baseline | `I0 = 2.7.9 (139)` | Dữ liệu cũ trên thiết bị |
| iOS candidate | `I1 = 2.8.0 (140)` | App Store release sau migration |
| Backend | `S-52` | Đợt deploy có thể ảnh hưởng cả hai platform |
| Feature config | `cfg42` bật/tắt `photo_v2` | Assignment khác actual exposure |
| Account A | `A/W-1` | Chủ `R-101`, `D-17 rev5` |
| Account B | `B/W-2` | Chủ `R-202`, không có quyền `R-101` |
| Business operation | `OP-17` | Stable idempotency key của A |
| Server receipt | `REC-17` | Chỉ tồn tại khi server commit |

**Mỗi phần A–M là một bài toán độc lập**. Reset tất cả counts/IDs/status được nêu trong từng phần; không tự mang một `REC-17` từ phần đã commit sang phần giả định offline, không cộng người/phiên của các phần và không coi số liệu là production thật. Không cần tài khoản Apple/Google, IDP, API hoặc ảnh người dùng thật để làm bài.

### 16.2. Phần A — Phân loại “chỉ production”

Sáu báo cáo trong **sáu ca riêng**:

~~~text
A1: Android Play release exits while a synthetic photo is previewed.
A2: Android OS reports main-thread ANR after a long DB operation.
A3: iOS app has no crash but D-17 disappeared after I0 -> I1 upgrade.
A4: Server reports one unauthorized B read of A's R-101.
A5: A1's crash SDK stopped sending any events after its SDK upgrade.
A6: iPad UI becomes unresponsive only in split view.
~~~

Hãy phân loại fatal crash/ANR/data correctness/security/observability/hang. Nêu nguồn evidence tối thiểu và ca nào cần containment trước khi tìm root cause.

### 16.3. Phần B — Số event nhiều chưa chắc tỷ lệ cao

Trong một cửa sổ cùng nguồn/metric, hai nhóm **loại trừ nhau**, đủ instrumentation:

| Nhóm | Distinct observed users | Distinct users có ≥1 fatal crash |
| --- | ---: | ---: |
| Android A1 / LOW_RAM | 300 | 24 |
| Android A1 / NORMAL_RAM | 2.700 | 27 |

Tính affected-user rate từng nhóm, toàn bộ population, relative risk LOW/NORMAL, absolute percentage-point difference, affected user count nhiều hơn ở nhóm nào. Có được nói RAM thấp là nguyên nhân chắc chắn chưa?

### 16.4. Phần C — Tổng đẹp che ảnh đính kèm gây crash

Một bảng **độc lập**, cùng cửa sổ, các phiên thuộc đúng một nhóm:

~~~text
All eligible observed sessions:             20,000
Distinct crash-affected sessions:              80
Photo-attach on LOW_RAM eligible sessions:    200
Affected in photo-attach/LOW_RAM:               40
Other eligible sessions:                    19,800
Affected in other sessions:                    40
~~~

Tính affected-session rates cả ba dòng, ratio của high-risk subgroup so với other sessions, gap theo điểm phần trăm; đề xuất một cảnh báo cohort và một test tái hiện có control.

### 16.5. Phần D — iOS update lỗi nhưng fresh install không lỗi

Fixture D độc lập:

~~~text
Fresh I1 installation on iPad: 20/20 can create and reopen draft.
Upgrade I0(schema2) -> I1(schema4): 8 old-data test users.
Of these, 2 do not see D-17 after update.
Neither user has a verified server receipt or known backup.
Database row existence not yet checked.
~~~

Tính tỷ lệ quan sát trong nhóm 8, chỉ ra **hai giả thuyết khác nhau** về data loss và UI filter/ownership; quyết định GO/NO-GO mở rộng rollout theo severity bài học. Có được khẳng định 25% production users mất nháp?

### 16.6. Phần E — Release-only R8/hình phản chiếu

Một feature import trên Android A1:

~~~text
Debug A1 unminified -> PASS.
Release-like A1 minification ON -> ClassNotFoundException.
Release-like A1 + precise keep rule for serializer adapter -> PASS.
Reproduction uses same OS/API, synthetic payload and backend.
Exact production R8 mapping not yet uploaded to crash reporting.
~~~

Nêu hypothesis, tại sao evidence ủng hộ nhưng chưa chứng minh mọi production crashes cùng nguyên nhân; điều cần làm với mapping/ABI/build và nguy cơ của keep-all rule.

### 16.7. Phần F — iOS entitlement và signer

Scenario riêng:

~~~text
Debug signed app reads shared group container.
App Store I1 reports permission error for App Group container.
Current Xcode project has App Group checkbox enabled.
Actual signed App Store binary entitlements have NOT been inspected.
~~~

Nêu hai bước xác minh nguồn gốc entitlement/provisioning, cách thử với release-like signed artifact và lý do checkbox không chứng minh production capability. Có nên bật entitlement bằng file text và phát ngay không?

### 16.8. Phần G — Lỗi do backend hay do mobile build?

Một timeline giả:

~~~text
09:00 UTC  Android A1 staged rollout starts, 10% target.
09:20 UTC  Backend S-52 deployed.
09:25 UTC  Android A1 users see 503 sync failures.
09:27 UTC  iOS I0 users also see 503.
09:30 UTC  Android A0 users also see 503.
~~~

Đưa ra các giả thuyết ưu tiên, chỉ rõ `10% target` không phải actual installed count, và cách đối chiếu server errors/safe mitigation mà không mất outbox.

### 16.9. Phần H — Timeout sau commit và retry

Fixture H:

~~~text
H0 A owns D-17 rev5; OP-17 pending locally.
H1 network returns; server receives OP-17, commits exactly REC-17.
H2 server response/ACK is lost before reaching client.
H3 client retries 3 more times using the SAME OP-17.
H4 backend idempotency ledger records ONE logical report effect.
~~~

Tính tổng HTTP attempts và business effects. Trạng thái UI ở H2 là gì, ở H4 sau reconcile là gì? Những fields nào đủ để giám sát mà không log report content?

### 16.10. Phần I — A→B→A và callback muộn

Scenario I độc lập:

~~~text
t0 A logs in: generation 1, starts request r1 for R-101.
t1 A logs out; B logs in: generation 2, opens R-202.
t2 B logs out; A logs in again: generation 3, opens a fresh list.
t3 old r1 returns with (actor A, generation 1).
~~~

Vì sao so actor ID không đủ? Viết expected behavior cho UI, repository/worker và backend ACL; thiết kế unit test assertion. Hãy phân biệt stale-response discard với user event error.

### 16.11. Phần J — Memory footprint không phải kích thước file

Một ảnh synthetic `4000×3000` pixel, decode vào buffer RGBA 4 bytes/pixel. Một bản ảnh nén JPEG chỉ 2 MB. Tính bytes thô, MB thập phân, MiB gần đúng; nếu decode **hai buffers đầy đủ** cùng lúc, riêng phần pixel tối thiểu bao nhiêu MB? Nêu ít nhất ba phần overhead khác và hai kỹ thuật hạn chế peak memory trong app.

### 16.12. Phần K — Lag dữ liệu gây gán lỗi nhầm build

Một crash Android A1 xảy ra **2030-03-01 09:00 UTC** với `cfg42=ON`; thiết bị cài A2 lúc 10:00, remote config OFF lúc 10:30, crash log chỉ tới collector lúc 12:00. Dashboard join crash với build/flag “hiện tại” ở 12:00. Xác định sai attribution, thông tin cần snapshot ở event-time và cách báo sau mitigation để tránh coi A2 thất bại.

### 16.13. Phần L — Error budget không trùng crash rate

Mô hình dịch vụ giả lập, cửa sổ 7 ngày:

~~~text
Eligible sync attempts: 10,000.
SLO verified success: 99.5%.
Finalized failed attempts: 90.
Unknown/pending outcomes: 0 in this fixture.
~~~

Tính failures allowed, failure/success rates, error budget consumed và excess failure count. Đây có phải threshold chính thức của Apple/Google? Có nên lấy 90 failures làm số crash users?

### 16.14. Phần M — Quyết định dưới thông tin chưa đầy đủ

Một tập **độc lập** trước khi mở rộng rollout:

~~~text
Android A1 crash-free eligible sessions: 99.6% (valid aggregate).
Android API 29 LOW_RAM photo cohort:
  40 crash-affected sessions / 200 eligible photo sessions.
iOS I1 upgrade cohort:
  2 of 8 synthetic old-schema users cannot find offline draft.
Evidence shows no verified server receipts or guaranteed backup.
Photo decoder hypothesis is reproduced on one synthetic device.
Migration failure root cause is NOT yet confirmed.
Server S-52 has also deployed, but independent timing not reviewed.
Remote photo_v2 kill switch has NOT been proven draft-safe.
~~~

Hãy lập **GO/NO-GO dossier**: tách observed/verified/hypothesized/unknown, tính các rates có mẫu số, đề xuất hành động ngay, các tests cần PASS để xem xét lại và ownership cho Android/iOS/backend/release/security. Vì sao 99,6% crash-free **không** đủ GO?

~~~text
Decision ID / UTC window / exact builds / track:
Observed numerator + denominator by problem:
Data and privacy harm (including offline draft state):
Confirmed, reproduced, suspected and unknown causes:
Current exposure vs rollout target:
Proposed safe containment and open tests:
Product/engineering/release owners:
Decision: GO / LIMITED GO / NO-GO / HALT:
Next evidence and communication:
~~~

## 17. Đáp án tự đối chiếu A–M và giới hạn suy luận

### 17.1. Đáp án A — Lỗi phải được đặt đúng lớp

| Ca | Loại | Evidence cần |
| --- | --- | --- |
| A1 | Fatal process crash, nghi image/memory | Android vitals/crash fingerprint, device RAM/OS, heap |
| A2 | Android ANR | OS ANR trace, main-thread/DB lock |
| A3 | Data correctness/migration, chưa biết bytes mất hay hidden | Synthetic DB old→new, local rows, receipt/owner |
| A4 | **Security/privacy incident P0** nếu verified unauthorized read | Backend ACL/security audit, containment |
| A5 | Observability/telemetry incident | SDK init/consent/ingest, independent OS/backend source |
| A6 | iOS/iPad UI hang | Xcode/Instruments/MetricKit, size-class test |

**A4** cần containment khi verified; **A3** có nguy cơ mất durable data nên cần bảo vệ nháp và cân nhắc dừng rollout trước khi RCA hoàn tất. Không gọi A5 “hết crash” vì logger ngừng gửi.

### 17.2. Đáp án B — Risk rate khác số người

~~~text
LOW_RAM:    24 / 300   = 8.00%.
NORMAL_RAM: 27 / 2700  = 1.00%.
All users:  (24 + 27) / (300 + 2700) = 51/3000 = 1.70%.
Relative risk observed LOW/NORMAL = 8.0 / 1.0 = 8.
Absolute difference = 8.00% - 1.00% = 7.00 percentage points.
~~~

NORMAL_RAM có **27 affected users**, lớn hơn LOW_RAM **24**, nhưng tỷ lệ LOW_RAM cao hơn. Cả hai nhóm cùng source/window/definition mới cho phép cộng tổng; không chứng minh RAM gây lỗi. Cần so OS/API, image size, actual flag exposure, app build và kiểm synthetic decode.

### 17.3. Đáp án C — Tỷ lệ tổng che cohort nguy hiểm

~~~text
All sessions:          80/20,000 = 0.40%.
Photo/LOW_RAM:          40/200   = 20.00%.
Other sessions:         40/19800 ≈ 0.20202%.
Observed rate ratio:    20.00 / 0.20202 ≈ 99.
Absolute gap:           20.00 - 0.20202 ≈ 19.798 pp.
~~~

Một alert mẫu `affected_sessions / eligible_photo_attach_sessions` theo build + API + RAM + flag, với sample floor/horizon và severity override; không dùng chỉ chart all-app. Tái hiện trên cùng Android device/OS/binary với synthetic 12 MP, so flag ON vs bounded image decode/control; so memory trace/issue signature. **RR≈99 là association của hai exposure groups**, không là bằng chứng “RAM gây crash 99×”.

### 17.4. Đáp án D — Mẫu nhỏ nhưng dữ liệu có thể mất

\(2/8\times100=25\%\) **trong đúng tám old-data test users**, không chứng minh 25% production. Giả thuyết (1) migration xóa/hỏng row/outbox; (2) row còn nhưng `workspace_id`/account filter/UI query sai nên không thấy. Kiểm synthetic DB contents trước/sau, schema transaction/migration logs, session owner và server receipt. Vì chưa có verified backup/receipt, đây có thể là **P0 data-risk theo rubric**, quyết định **NO-GO mở rộng I1** cho tới khi có phương án bảo vệ/phục hồi dữ liệu và regression PASS. Không đề nghị user uninstall để giải quyết UI.

### 17.5. Đáp án E — Có evidence hướng R8, chưa phải nguyên nhân mọi crash

Chênh debug unminified PASS → release minified FAIL, thêm **keep rule chính xác** PASS trong same OS/data là chứng cứ mạnh cho tên/adapter bị R8 tối ưu sai giả định. Cần đối chiếu symbolicated stack, mapping đúng A1, target serializer/SDK rules và Play installed artifact; kiểm các crashes có **same fingerprint** không. `-keep class **` quá rộng làm tăng binary size, giảm shrink optimization và che dependency contract; ưu tiên keep rule tối thiểu hoặc serializer codegen, test ABI/resource variants riêng.

### 17.6. Đáp án F — App Group checkbox không phải signed entitlement

Kiểm (1) signed entitlements **trong exact App Store archive/distributed artifact** với Bundle/Team ID và expected App Group; (2) provisioning/App ID capabilities, embedded profile/Developer account, entitlement mismatch và container access on real authorized test device. Sau đó chạy release-like signed build với synthetic data và App Group test, giữ iOS version/device tương đương. **Không** chỉ sửa text file rồi public: entitlement cần signing/capability/provisioning nhất quán và regression tests.

### 17.7. Đáp án G — S-52 là giả thuyết chung, chưa là RCA

A1 gặp 503 lúc 09:25 sau S-52 09:20, nhưng **I0 và A0 cũng gặp** từ 09:27/09:30; đây là tín hiệu cross-version/cross-platform hỗ trợ giả thuyết backend-wide incident. So gateway/server logs, 5xx rates/routes/tenant, release timelines, request payload versions và S-52 feature/config diff, với test backend rollback có approval nếu an toàn. `10%` là **rollout target**, không biết actual installed A1 population. Dừng A1 expansion có thể hữu ích, nhưng **không sửa backend chung**; giữ OP/drafts pending, stable ID retry, phục hồi API/forward-fix theo owner.

### 17.8. Đáp án H — Bốn attempts, một logical effect

`H1` một POST + `H3` ba retries → **4 HTTP attempts** cho **1 unique `OP-17`** và **1 business report effect** với receipt `REC-17`. Tại H2 client **UNKNOWN_REMOTE/PENDING** chứ không tự báo đã sync; sau H4 và verified reconciliation client có thể chuyển `SERVER_CONFIRMED`/synced. Metrics an toàn: `operation_stage`, attempt number, status class, server receipt validity, anonymous device/OS bucket, elapsed time; operation reference chỉ trong restricted trace. Không ghi report body/token/ảnh thật.

### 17.9. Đáp án I — Generation là bắt buộc

`r1` có `(A, gen1)`, active session là `(A, gen3)`; so actor A sẽ **chấp nhận nhầm**, còn so cả generation sẽ **discard callback stale**. UI không được thay fresh gen3 list; repository/pending worker giữ account/tenant ownership, không dùng B token cho A op. Backend deny unauthorized access độc lập với client. Unit assertion: `applyReportResult(UiState(A,3,["R-NEW"]), ReportResult(A,1,["R-OLD"]))` trả nguyên state; thêm test A→B và real auth scope. Stale callback discarded là **phòng vệ đúng**, không tự là app error.

### 17.10. Đáp án J — Kích thước nén không phản ánh RAM

~~~text
Raw bytes: 4000 * 3000 * 4 = 48,000,000 bytes.
Decimal MB: 48,000,000 / 1,000,000 = 48.00 MB.
Binary MiB: 48,000,000 / 1,048,576 ≈ 45.78 MiB.
Two full RGBA buffers: 96,000,000 bytes = 96.00 MB
                      ≈ 91.55 MiB, pixels only.
~~~

Còn overhead image decoding, source encoded buffer, graphics/GPU textures, thumbnails, copies, compression temp/output, cache/GC/allocator fragmentation và memory for rest of app. Giảm peak bằng downsampling theo display size, streaming/thumbnail decode, bounded concurrency, cache eviction và release buffers; test với synthetic large image trên low-RAM real device. Không xóa ảnh người dùng để giảm memory.

### 17.11. Đáp án K — Crash của A1 không thành lỗi A2

Crash occurrence `09:00` thuộc `A1 cfg42=ON`; A2 chỉ được cài lúc 10:00 và OFF lúc 10:30, `12:00` chỉ là lúc telemetry đến. Join `current_build/config` sẽ tạo false **A2+OFF crash**. Lưu event-time build ID, effective flag snapshot/assignment history và crash timestamp; khi source không đủ, `UNKNOWN` thay vì suy. Sau mitigation so cohorts với matured diagnostics window và users vẫn đang ở A1.

### 17.12. Đáp án L — Budget riêng của sync

~~~text
Allowed failures = 10,000 * (1 - 0.995) = 50.
Observed failure rate = 90 / 10,000 = 0.90%.
Observed success rate = 99.10%.
Budget consumed = 90 / 50 * 100 = 180%.
Exceeded by 90 - 50 = 40 failed attempts.
~~~

Đây là **SLO nội bộ giả**, không phải Apple/Google official threshold. 90 là **failed sync attempts**, không thể gọi 90 crash-affected users; nhiều attempts có thể thuộc cùng user và không gây crash. Nếu outcomes unknown/pending xuất hiện trong thực tế, phải định nghĩa eligibility/deadline và báo riêng.

### 17.13. Đáp án M — Không dùng 99,6% tổng để che data loss

**Số liệu có thể ghi:** Android aggregate crash-free 99,6% = 0,4% crash-affected *sessions* theo nguồn/denominator đã nêu; Android LOW_RAM photo `40/200=20%`; iOS I1 old-schema cohort `2/8=25%` *trong fixture*, chưa đại diện production. Đây là **hai population khác platform/metric**, không cộng.

**Bằng chứng:** photo decoder repro trên một synthetic device nhưng chưa chứng minh mọi production crashes cùng fingerprint; mất nháp ở hai account old-schema được quan sát trong test, **nguyên nhân chưa xác nhận**; S-52 cùng thời gian nhưng chưa chứng minh tác động. Chưa biết actual installs, flag effective OFF coverage, receipt/backup và telemetry maturity.

**Quyết định:** **NO-GO mở rộng hai candidate affected cohorts** theo rubric bảo vệ dữ liệu, cân nhắc **HALT** theo Store state/approval; không tự bật kill switch chưa được kiểm an toàn. Giữ app data, điều tra migration vs UI-filter, xác minh backend receipts, build synthetic rollback/forward-fix paths. Android cần memory/flag reproduction và test không mất attachment; iOS cần old-schema migration/recovery tests; backend cần auth/idempotency/compatibility; release/security phê duyệt response và support người đã cài. Chỉ xem lại quyết định khi critical data/ACL invariants PASS, mitigation safe, có actual matched cohort monitoring đủ độ chín và owner sign-off. Tổng crash-free **không đo đúng rủi ro nháp**.

### 17.14. Rubric tự chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| Triệu chứng | Phân biệt crash/ANR/hang/data/security/monitoring |
| Evidence | Artifact, source, UTC event time, symbolication, coverage |
| Parity | Android R8/Play, iOS entitlements/dSYM và old data fixture |
| Causal | Có giả thuyết, control, test bác bỏ, unknowns rõ |
| Toán | Đúng users/sessions/attempts, relative risk, pp và MiB |
| Offline | Draft/OP/receipt durable, callback A→B→A bị guard |
| Safety | Không lộ token/PII, không bypass ACL, mitigation giữ nháp |
| Release | Hạn chế new exposure, hỗ trợ installed users, actual QA evidence |

Không đạt nếu chỉ đưa “máy yếu”, “Apple/Google lỗi”, “tắt flag ngay” hoặc “reinstall” mà không kiểm root cause, coverage, dữ liệu và quyền của user.

## 18. Runbooks xử lý sự cố production-only theo từng lớp

### 18.1. Runbook A — Android crash chỉ bản minified

~~~text
1. Identify exact package/versionCode and Play track/install source.
2. Compare debug vs release shrinker/resources/manifest settings.
3. Verify crash grouping and R8 mapping for the same artifact.
4. Reproduce in isolated release-like minified build.
5. Test specific reflection/serializer/JNI class path.
6. Apply precise keep rule or code-generation correction.
7. Run the same synthetic scenario and regression across API/ABI.
8. Inspect PII-safe telemetry after a controlled candidate rollout.
~~~

Không dùng toàn cục keep-everything để che các dependency contract không rõ. Một release-only failure có thể vẫn là manifest/signing/SDK config chứ không phải R8, nên giữ competing hypotheses cho tới khi có evidence.

### 18.2. Runbook B — Chỉ một Android ABI/model có native crash

Kiểm `versionCode`, Google Play-generated split/native library placement, ABI, CPU/GPU, OS API, NDK build ID và matching native symbols. Reproduce trên actual affected device class với synthetic input; đối chứng same OS khác ABI và same ABI khác OS khi có thể. Nếu app bug là missing binary, cập nhật packaging/ABI filters/NDK build, không bỏ hỗ trợ thiết bị đã công bố mà không có quyết định product/release.

### 18.3. Runbook C — iOS API permission fail trong App Store

~~~text
1. Identify exact Bundle ID, build, distribution channel.
2. Inspect signed entitlements/profile and App ID capabilities.
3. Compare TestFlight/debug/App Store effective configuration.
4. Check API requirements, OS availability and permission state.
5. Reproduce with release-like signed test distribution/device.
6. Change approved capability/provisioning/implementation if needed.
7. Retest denied/revoked/relogin and existing installed data.
8. Deliver forward-fix using authorized release workflow.
~~~

Không “fix” bằng bỏ xác minh entitlement, disable TLS hoặc tăng quyền không cần thiết.

### 18.4. Runbook D — Crash stack chưa thể đọc

Với Android tìm R8 mapping của exact build, NDK symbols theo ABI; iOS lấy dSYM UUID của exact binary/framework. So build metadata từ event occurrence, không current installed version. Khi symbols không đủ, giữ `ROOT_CAUSE_UNKNOWN`, bảo toàn original redacted diagnostic và bổ sung QA reproduction; không viết postmortem chỉ dựa address frame.

### 18.5. Runbook E — Production SSO/MFA chỉ fail trên Store build

Xác minh package/bundle signing fingerprints, redirect URI, registered domain association, IDP client IDs/audience, PKCE/state/nonce flow, token expiry/time skew và conditional policies. Test với **IdP synthetic tenant** qua external network, không cần VPN/OTP nhân viên thật. Nếu 403 đúng do quyền, không cấp superuser; fix entitlement/account mapping. Audit thay đổi login config và hồi quy sau hotfix.

### 18.6. Runbook F — Backend rollout trùng mobile update

~~~text
1. Align UTC events for mobile A1/I1, backend S-52 and cfg42.
2. Separate old/new clients and actual flag exposures.
3. Compare API status/latency by authenticated route and region.
4. Verify whether 401/403/409/503 are legitimate by contract.
5. Use staging/test backend to isolate S-52 vs app change.
6. Contain backend safely if cross-version clients affected.
7. Preserve client pending outbox and support old payloads.
8. Monitor verified receipts, not only UI success screens.
~~~

Không tự rollback DB migration hoặc deploy lại server khi chưa xem compatibility với mobile clients đã phát hành.

### 18.7. Runbook G — Timeout sau server commit

Kiểm stable `OP-17`, backend ledger, receipt state, network attempts và local outbox state. Reproduce bằng drop response **sau commit** trong isolated test. Một retry dùng same OP ID phải trả same logical outcome; nếu HTTP callback mất, UI vẫn pending/unknown cho đến khi reconciled. Không tạo OP mới mỗi retry hoặc xóa local attachment khi request timeout.

### 18.8. Runbook H — Nháp cũ mất sau iOS/Android update

Đầu tiên giảm tác động: ngừng mở rộng nếu nghi data loss, không hướng dẫn uninstall. So actual old DB schema/path, backup, current row, encryption key, account owner, query filter và migration log; test old installed fixture→new app với process death/disk full. Viết recovery workflow cho both intact-but-hidden và truly missing rows. Test hotfix trên partially migrated DB, không chỉ fresh installs.

### 18.9. Runbook I — Account A/B lộ dữ liệu khi callback muộn

Xử lý như security incident nếu verified; hạn chế quyền, bảo toàn audit/ownership evidence được phép, xem backend ACL blast radius. Tái hiện A→B→A và overlapping requests với deterministic fake, sửa generation guard/local cache scope và backend owner validation. Revoke exposed tokens theo policy, không log account emails/report bodies. Sau fix kiểm notification/deep link/offline worker lại.

### 18.10. Runbook J — Low-RAM photo crash

Đối chiếu synthetic high-res image dimensions/codec, heap/native allocations, inBitmap cache, texture duplication và OS terminations trên same build/device. Kiểm downsample, constrained concurrency, lifecycle release và cancellation; giữ file original/draft. Nếu cần flag OFF, test fallback read-only/pending preservation trước khi áp dụng, nhất là offline users còn cache ON.

### 18.11. Runbook K — Android ANR/iOS hang chỉ ở tải thật

Thu OS traces/Instruments thread states, main-thread blocking, DB locks, image processing, binder waits, synchronous network và long-running work. Tạo synthetic workload tương đương data volume/rate trong test environment, quan sát p95/p99 đúng cohort và sample counts. Fix async/lock ordering/bounded work; không tăng timeout hoặc nuốt exception để che freeze.

### 18.12. Runbook L — Crash SDK không gửi sự kiện

Kiểm SDK initialization timing, consent, network/collector/SDK config, drop/queue retention, duplicate event ID, schema changes và ingestion lag. So independent OS/store/backend sources; dashboard cần ghi `MONITORING_DEGRADED`. Không ép users opt out phải gửi analytics hoặc tuyên bố đã sửa vì chart về 0.

### 18.13. Runbook M — Halt rollout nhưng lỗi tiếp tục

Kiểm Store rollout **state thực**, active installed A1/I1 population, offline cached config, delayed diagnostics và backend shared changes. Halt giới hạn new installs, không downgrade. Hỗ trợ installed users qua patch/flag safe/forward-fix và tương thích server; release notes/support messages không hứa lỗi “đã hoàn toàn biến mất” khi vẫn còn người dùng cũ.

### 18.14. Runbook N — Telemetry chứa token hoặc ảnh riêng tư

Contain restricted logs/exports, đánh giá vendor/retention/exposure, revoke token nếu cần, sửa logging whitelist và exception serializers, cập nhật App Privacy/Data safety và incident policy. Giữ evidence tối thiểu trong kho có quyền theo yêu cầu; không copy raw user data vào issue tracker chung. QA dùng synthetic fixtures, audit access sau sửa.

### 18.15. Runbook O — TestFlight PASS, App Store production FAIL

Không suy “App Store review sai”. So exact app build/binary, release optimizer, signed entitlements, StoreKit/APNs environment, tester/data/account cohort và backend flags. Có thể nhờ approved internal/closed distribution để test production-like mà không gây lỗi user thật. Khi test khác biệt đã tìm được, ghi hypothesis/Actual và bổ sung gate CI/device có thể lặp lại.

### 18.16. Runbook P — Kết thúc incident bằng hành động phòng ngừa

~~~text
Incident ID + UTC timeline and affected platform/build:
Symptoms vs verified user harm:
Population, numerator/denominator, telemetry coverage:
Root cause evidence and reproduction steps:
Why debug/staging failed to catch it (coverage/environment gap):
Containment alternatives and side-effect tests:
Corrective code/config + release artifacts:
Actual matched-cohort post-fix evidence:
Residual installed users and support obligations:
Preventive CI/device/flag/permission/migration tests:
Owners for follow-up and closure approval:
~~~

Một postmortem tốt không kết thúc bằng “người dùng gặp thiết bị kỳ lạ”; nó chuyển lỗi production-only thành **một điều kiện kiểm thử, monitoring hoặc release gate có owner**, đồng thời bảo vệ dữ liệu người đã chịu ảnh hưởng.

## 19. Checklist nghiệm thu trước, trong và sau sự cố production-only

### 19.1. Checklist tiếp nhận incident

- [ ] Đã ghi exact app/build/package/Bundle ID và distribution channel.
- [ ] Triệu chứng user được phân loại fatal/ANR/hang/data/privacy/network.
- [ ] Có UTC occurrence time và ingestion time/lag riêng.
- [ ] Đã bảo toàn sanitized evidence, không hỏi user gửi token/ảnh thật.
- [ ] Xác định affected workflow, khả năng hồi phục và thiệt hại.
- [ ] Có numerator/denominator/unknown coverage theo nguồn hợp lệ.
- [ ] P0 privacy/data incident được contain mà không chờ sample size.
- [ ] Không suy “production-only” là root cause hoặc lỗi người dùng.
- [ ] Incident owner và người phê duyệt thay đổi production đã được chỉ định.

### 19.2. Checklist thu thập diagnostics

- [ ] Crash SDK events, OS/store diagnostics và backend ledger được phân vai.
- [ ] Crash và nonfatal exception không bị gộp.
- [ ] Android ANR và iOS hang/termination được phân biệt.
- [ ] Mapping R8/NDK native symbols/dSYM đúng **exact artifact**.
- [ ] OS/API/device/RAM/ABI/feature config gắn với event-time.
- [ ] Exception message/HTTP breadcrumbs được redaction PII/token.
- [ ] Raw diagnostics có access scope, retention và audit.
- [ ] Unknown/missing telemetry không tự điền bằng success.
- [ ] Dashboards có source/window/denominator và `as-of` cutoff.
- [ ] Không gán crash A1 sang current installed A2 sau delayed upload.

### 19.3. Checklist đối chiếu Android debug vs production

- [ ] `versionCode`, application ID, Play track và signing certificate đã xác minh.
- [ ] Release minification/shrinker/optimization flags được ghi.
- [ ] R8 mapping, reflection keep rules và resource shrinking đã xem xét.
- [ ] Native ABI/APK splits/NDK symbols kiểm theo installed artifact.
- [ ] Merged manifest, provider authorities và permission declarations đúng variant.
- [ ] Target SDK vs device API được tách thành hai dimensions.
- [ ] OAuth/App Links/API restrictions gắn đúng signing/package identity.
- [ ] Low-RAM/codec/OEM background behavior có physical-device tests khi cần.
- [ ] WorkManager/Doze/permission denied và process death được thử.
- [ ] Không sử dụng bản debug unminified để chứng minh release crash đã fix.

### 19.4. Checklist iOS TestFlight vs App Store

- [ ] Version/build, archive/optimization mode và signing provenance đúng.
- [ ] dSYM UUID và frameworks khớp crash artifact.
- [ ] Signed entitlements, App Group/Keychain/Associated Domains được xác minh.
- [ ] APNs environment/topic/provider routing và app capabilities đúng.
- [ ] StoreKit sandbox/production verification tách đúng khi có IAP.
- [ ] iPhone/iPad size class, multi-scene, memory pressure có coverage.
- [ ] PhotosPicker/temp file lifecycle được test khi process death.
- [ ] Old installed DB/Keychain fixture nâng lên build mới đã thử.
- [ ] BGTaskScheduler/time budget không bị coi là đảm bảo thời điểm chạy.
- [ ] Không lấy một simulator/TestFlight PASS thay cho App Store production parity.

### 19.5. Checklist backend, network và flags

- [ ] Server deploy S-52/API contract/DB schema timeline có UTC timestamps.
- [ ] Cross-platform old/new builds được xem để phát hiện lỗi server chung.
- [ ] Rate limiting, server timeouts, packet loss, TLS chain có synthetic tests.
- [ ] Remote flag assignment/fetched/actual exposure khác nhau được ghi rõ.
- [ ] Offline cached flags có safe fallback/TTL và không tắt phá draft.
- [ ] SSO/MFA/redirect URI/token audience/expiry được kiểm qua test IdP.
- [ ] ACL backend được test với authorized A và unauthorized B.
- [ ] Region/CDN/enterprise MDM impacts được xử lý theo policy.
- [ ] Không tắt TLS validation, PKCE hoặc 403 ACL để “làm cho hết lỗi”.
- [ ] Không chạy stress test phá production traffic khi chưa được phép.

### 19.6. Checklist offline và consistency

- [ ] D-17 durable sau process death và update.
- [ ] OP-17 pending được giữ đến verified server receipt.
- [ ] Timeout after commit được reconcile bằng **same OP ID**.
- [ ] Server idempotency tạo tối đa một logical effect.
- [ ] Pending offline hợp lệ không bị báo “server failed” sai nghĩa.
- [ ] UI chỉ hiển thị `Synced` sau receipt đúng owner.
- [ ] A→B→A delayed callback được chặn theo account + generation.
- [ ] Backend account/tenant ACL được kiểm độc lập UI.
- [ ] Migration old schema/partial failure/disk pressure có regression.
- [ ] Kill switch/hotfix không xóa file, outbox hoặc local keys.

### 19.7. Checklist RCA có thể bác bỏ

- [ ] Có ít nhất hai competing hypotheses nếu dữ liệu chưa xác định.
- [ ] Hypothesis dự đoán một quan sát kiểm được.
- [ ] Repro fixture dùng synthetic data cùng shape/history/timing.
- [ ] Có control chỉ thay một biến trong môi trường test khi khả thi.
- [ ] Same failure fingerprint được so với production issue.
- [ ] Evidence phân loại OBSERVED/REPRODUCED/VERIFIED/UNKNOWN.
- [ ] Những test không chạy được được ghi `NOT RUN`.
- [ ] Causal claim không dựa chỉ vào timeline/trùng OS model.
- [ ] Root cause và contributing gaps trong QA/monitoring được tách.
- [ ] Fix đã được đo ở chính cohort OS/device/config chịu ảnh hưởng.

### 19.8. Checklist severity và rollout

- [ ] Severity theo harm/data/privacy, không chỉ global crash-free%.
- [ ] Affected user/session/attempt denominator đúng ngữ nghĩa.
- [ ] Mẫu nhỏ có uncertainty, P0 vẫn có containment ngay.
- [ ] Rollout target 10% không bị nhầm actual installed exposure.
- [ ] Halt không bị báo như downgrade của thiết bị đã cài.
- [ ] Backend rollback/forward-fix xét compatibility với old clients.
- [ ] Remote flag OFF được kiểm không mất pending attachments.
- [ ] Hotfix A2/I2 được test cả fresh install và old/partially migrated update.
- [ ] Monitoring sau fix đủ ingestion maturity và source coverage.
- [ ] Support nhận thông báo cách bảo vệ nháp/báo cáo offline.

### 19.9. Checklist privacy

- [ ] Có App Privacy/Google Play Data safety/SDK vendor review khi đổi logs.
- [ ] Log không có access tokens, emails, customer report bodies, precise GPS.
- [ ] Pseudonymous refs không được gọi vô danh tuyệt đối khi còn join được.
- [ ] Restricted traces không bị xuất sang shared public dashboard.
- [ ] Small cohorts không làm định danh cá nhân qua device/region/time.
- [ ] Consent/opt-out được tôn trọng; không ép gửi dữ liệu chưa được phép.
- [ ] Logs và incident artifacts có retention/deletion phù hợp.
- [ ] Credential leak có quy trình revoke/containment riêng.
- [ ] Người dùng không bị yêu cầu gửi dữ liệu nhạy cảm qua email thường.
- [ ] Diagnostic feature flags có TTL, owner, bounded volume, audit.

### 19.10. Checklist kiểm thử P01–P80

- [ ] 80 case IDs có expected và fixture độc lập.
- [ ] Các nhóm Android/iOS/backend/thiết bị/OS/privacy đều có owner.
- [ ] Actual chưa có thì `NOT RUN`, không tự chấm PASS.
- [ ] N/A có lý do sản phẩm/tính năng, không dùng để che lỗi.
- [ ] Code mẫu Kotlin/Swift/SQL được chỉnh theo project/version trước chạy.
- [ ] Tests thật có signed build/device/source+UTC timestamps.
- [ ] Bằng chứng không gồm production private data hoặc secrets.
- [ ] Cần QA/approval riêng nếu đụng production rollback/rollout.
- [ ] STEP 4 Markdown written không tự thành STEP 6 academic QA passed.

### 19.11. Checklist đóng incident

- [ ] Có decision record và người duyệt.
- [ ] Có bằng chứng mitigation bảo toàn user data/ACL/entitlement.
- [ ] Root cause status minh bạch, không viết confirmed khi vẫn hypothesized.
- [ ] Installed faulty build users còn lại có monitoring/support.
- [ ] Event lag/sampling/missingness đã xét trước tuyên bố giảm crash.
- [ ] Test regression thêm vào CI/device matrix cho đợt phát hành sau.
- [ ] Mọi thay đổi backend/API/flags có owner và rollback/forward-fix policy.
- [ ] Postmortem ghi thời gian phát hiện, thiệt hại và prevention.
- [ ] Trường hợp không tái hiện đủ có kết luận có giới hạn và follow-up.
- [ ] Không xóa evidence/nháp để tạo kết quả test sạch giả.

### 19.12. Mười câu hỏi cuối cùng trước khi “đã sửa”

1. Có xác nhận **bản binary đang gặp lỗi** chứ không chỉ version string không?
2. Đã đối chiếu **OS/thiết bị/ABI/RAM, entitlement/signing và backend config** chưa?
3. Crash stack/memory/ANR trace đã được symbolicate đúng artifact chưa?
4. Số người/phiên bị ảnh hưởng có cùng source/window/denominator không?
5. Lỗi có thể là data/security noncrash chứ không phải fatal exception không?
6. Vì sao debug/staging/TestFlight không chạy được cùng điều kiện?
7. Đã có giả thuyết, control và kết quả tái hiện bằng synthetic data chưa?
8. Mitigation có giữ nháp, operation IDs, receipts và quyền A/B không?
9. Users đã cài bản lỗi có đường hỗ trợ/forward-fix không?
10. Dữ liệu monitoring sau fix đã đủ độ chín và owner chấp thuận đóng incident chưa?

Nếu câu trả lời quan trọng còn **UNKNOWN**, ghi rõ và tiếp tục theo điều kiện rủi ro; đừng đặt toàn bộ checklist là PASS chỉ vì đã upload hotfix.

## 20. Tài liệu tham khảo, mô hình quyết định và kết luận

### 20.1. Android: chất lượng và bộ công cụ release

- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): nguồn OS/store về crash, ANR và các khía cạnh performance theo định nghĩa đang áp dụng.
- [Android Developers — Diagnose and fix ANRs](https://developer.android.com/topic/performance/vitals/anr): đọc main-thread blocking/traces và phân tích Android ANR.
- [Android Developers — Shrink, obfuscate, and optimize](https://developer.android.com/build/shrink-code): R8/resource shrinking, keep rules và build behavior.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): app delivery/device-specific artifacts, ABI/resource splits.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền có constraints, retry và OS scheduling.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): tách UI/data/async state ownership, lifecycle và recovery.
- [Firebase — Crashlytics](https://firebase.google.com/docs/crashlytics): issue grouping, build mapping, fatal/nonfatal diagnostics và giới hạn tích hợp.
- [Android Developers — Android Studio profilers](https://developer.android.com/studio/profile): profiling memory/CPU/network khi tái hiện.

**Lưu ý:** Android vitals và Crashlytics có populations/metric definitions/collection delays khác; không lấy thresholds cũ thành SLA áp dụng cho mọi release. Khi kiểm Play App Signing, certificate fingerprint cần lấy từ chính tài khoản/artifact có quyền, không đoán từ debug keystore.

### 20.2. Apple: crash, signing, lifecycle và distribution

- [Apple Developer — Xcode Documentation](https://developer.apple.com/documentation/xcode): build settings, archive, distribution, crash diagnosis và symbolication.
- [Apple Developer — Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): ý nghĩa crash logs/symbolication và thiết bị.
- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit): aggregated metrics/diagnostics với điều kiện scheduling của OS.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): đo memory, CPU, hangs và system performance.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): scheduling background tasks theo iOS budgets/policies.
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services): lưu thông tin bảo mật và access groups.
- [Apple Developer — StoreKit](https://developer.apple.com/documentation/storekit): purchase transactions và verification/entitlement semantics.
- [Apple Developer — TestFlight](https://developer.apple.com/testflight/): testing/beta distribution, không thay public App Store release.
- [Apple Developer — App Store Connect Help](https://developer.apple.com/help/app-store-connect/): release channels, App Review và quản lý phiên bản.

**Lưu ý:** Một checkbox capability trong Xcode không thay việc kiểm signed entitlements/provisioning trong artifact thật. MetricKit/Organizer diagnostics có collection delay/availability; không diễn giải thiếu event thành không có lỗi.

### 20.3. Observability, privacy và mobile security

- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): chuẩn hóa traces, metrics, logs và context propagation.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): cách liên kết trace giữa hệ thống, cần kiểm dữ liệu propagation.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): yêu cầu bảo mật mobile về storage, auth, network và privacy.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): hướng dẫn kiểm thử mobile security.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): phân biệt SLI/SLO, error budget và quyết định vận hành.
- [Apple — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/): đánh giá khai báo thu thập dữ liệu/chẩn đoán.
- [Google Play — Data safety guidance](https://support.google.com/googleplay/android-developer/answer/10787469): khai báo xử lý dữ liệu theo yêu cầu Play.

Các tài liệu tham khảo hỗ trợ phương pháp, **không phải xác nhận app FieldNotes đạt compliance**. Trong triển khai thật cần kiểm SDK/toolchain/OS, guideline và quyền của tổ chức tại thời điểm release. Không có bước đọc web hay công cụ platform live trong việc soạn Markdown này.

### 20.4. Cây quyết định nhanh cho on-call

~~~mermaid
flowchart TD
    A["Production-only symptom"] --> B{"Security/privacy/data loss?"}
    B -->|Yes| C["Contain, preserve data, incident owner"]
    B -->|No| D["Classify fatal/ANR/hang/noncrash"]
    C --> E["Identify artifact, cohort, timestamps"]
    D --> E
    E --> F{"Evidence source trustworthy?"}
    F -->|No| G["Fix telemetry/symbolication and mark UNKNOWN"]
    F -->|Yes| H["Build environment delta and hypotheses"]
    G --> H
    H --> I["Synthetic release-like reproduction + controls"]
    I --> J{"Cause supported?"}
    J -->|No| K["Instrument safely, revise hypothesis"]
    K --> H
    J -->|Yes| L["Safe mitigation, regression fix, release"]
    L --> M["Verify same cohort + data/ACL invariants"]
    M --> N["Monitor installed base, postmortem, close"]
~~~

Không có đường tắt “cứ tắt logger/flag và gọi incident resolved”. Khi data/ACL integrity có nguy cơ, containment không chờ xác nhận toàn bộ root cause; ngược lại thao tác production destructive cần có phê duyệt và test đảm bảo không gây hại thêm.

### 20.5. Mười bốn điều thường bị hiểu nhầm

~~~text
"Debug pass means production release cannot be buggy."     -> FALSE
"Same Git commit means identical binary/signing/config."   -> FALSE
"Staging using same hostname means identical production."  -> FALSE
"No Crashlytics report means user did not see a bug."       -> FALSE
"ANR and iOS hang are always fatal exceptions."            -> FALSE
"R8 mapping from any build can symbolicate my crash."      -> FALSE
"Simulator pass covers low-RAM/OEM/iPad memory behavior."   -> FALSE
"An iOS Xcode capability checkbox proves signed rights."  -> FALSE
"Backend HTTP timeout means no server commit happened."    -> FALSE
"A client UI shows Synced, so server data is safe."        -> FALSE
"Comparing user ID alone prevents A->B->A stale response." -> FALSE
"A rollout halted means all installed builds are reverted."-> FALSE
"A lower global crash rate proves all users are safer."    -> FALSE
"A remote flag OFF instantly reaches offline clients."    -> FALSE
~~~

Khi gặp một mệnh đề trên trong postmortem, hãy yêu cầu bằng chứng cụ thể: build artifact, trusted server receipt, signed entitlement, correct denominator, config effective time hoặc reproduction control.

### 20.6. Tối thiểu một hồ sơ tình huống hoàn chỉnh

~~~text
Incident: FIELDBOOK-PROD-009 (synthetic)
Platform: Android A1 Play production staged, API29, LOW_RAM
Symptom: fatal at photo preview after app upgrade
Evidence: same symbolicated fingerprint on affected cohort
Population: exact eligible observed sessions + affected counts
Config: photo_v2 effective ON at event time
Alternative hypotheses: R8, native image decode, backend response
Control: same signed release-like build/device, synthetic 12 MP photo,
         flag OFF vs ON; retain local draft and report ownership
Root cause: [unknown until verified]
Containment: [approved and draft-safe only]
Post-fix: verify same cohort after maturity window, include old installs
Owners: Android + backend + security + release
Status: NOT RUN (teaching example)
~~~

Một hồ sơ test nên có **Actual** trống khi chưa chạy, thay vì gán root cause theo phỏng đoán. Dữ liệu/ID trong ví dụ không đại diện sự cố thật.

### 20.7. Thực hành chuyển giao giữa các đội

| Vai trò | Trách nhiệm |
| --- | --- |
| Android engineer | Release R8/mapping, manifest, ABI/device, WorkManager, crash/ANR |
| iOS engineer | dSYM, archive/entitlements, MetricKit, scene/Keychain/migration |
| Backend engineer | API contract, SSO/ACL, idempotency/receipts, deploy timeline |
| QA | Synthetic parity fixtures, deterministic controls và device matrix |
| SRE/data analyst | Metric units/denominators, sample coverage, alerts, log latency |
| Security/privacy | Restricted evidence, cross-account incident, consent/retention |
| Release/product/support | Rollout decisions, installed-base users, safe communication |

Nhóm nhỏ có thể kiêm nhiệm, nhưng không để approval không có chủ sở hữu. Khi báo cáo phân tích dựa dữ liệu khách hàng, phải chỉ ra cấp quyền/phân lớp dữ liệu, không chỉ “đã gửi Slack”.

### 20.8. Những gì bài học **không** kiểm chứng

- Các ví dụ Kotlin/Swift/SQL/Gradle/YAML/Mermaid là tài liệu minh họa **chưa được biên dịch hoặc chạy**.
- Các bản `A0/A1/A2, I0/I1, S-52, cfg42`, thiết bị, users, DB/operation IDs và timestamps `2030` đều là **fixtures tổng hợp**.
- Ma trận **P01–P80** chỉ cung cấp expected behaviors và phương pháp lấy evidence, không có 80 ca PASS.
- Bài thực hành **FieldNotes A–M** là các bài toán **độc lập**; không cộng tỷ lệ hay sự kiện giữa chúng.
- Các mức severity và SLO/alert là **policy minh họa**, không phải chuẩn ngưỡng bắt buộc Apple/Google.
- Chưa thực hiện content QA/refactor chuyên môn của **STEP 6**; đó là bước độc lập với việc tác giả ghi/đọc lại file Markdown trong STEP 4.

### 20.9. Kết luận

**Điều tra lỗi chỉ xảy ra trong môi trường production** bắt đầu bằng việc nghi ngờ **sự khác nhau của điều kiện**, chứ không quy lỗi cho production như một nguyên nhân bí ẩn. Một app Android có thể bị R8 thay class, Play phát ABI split khác, OEM hoãn worker hoặc low-RAM không đủ buffer. Một app iOS có thể chịu ảnh hưởng release optimization, dSYM sai, signed entitlement, Keychain cũ, iPad multi-scene hoặc migration không từng chạy trong TestFlight fresh install. Backend load, SSO, flags, dữ liệu lịch sử và consent/telemetry còn tạo ra những khác biệt mà unit test bình thường không thể nhìn thấy.

Phương pháp đáng tin cậy là nối **triệu chứng → exact build/artifact → sự kiện và cohort → môi trường khác nhau → giả thuyết có thể bác bỏ → synthetic reproduction → mitigation an toàn → matched-cohort verification**. Tỷ lệ phải đi kèm đúng user/session/operation denominator; event time phải tách ingestion time; stack phải có đúng symbols; khách hàng phải được bảo vệ bằng account/tenant ACL và business receipt, không chỉ một màn UI “Synced”.

Ma trận **P01–P80**, thực hành **FieldNotes A–M**, các mẫu diagnostic/SQL, runbooks và checklist giúp biến sự cố production-only thành **quy tắc kiểm thử và release gate lặp lại được**. Kết quả tốt không phải là ép crash log biến mất, mà là xác định điều kiện gây lỗi, sửa đúng cơ chế, giữ dữ liệu offline, quyền truy cập và trải nghiệm của người dùng — kể cả những người đã cài bản lỗi và chưa thể cập nhật.
