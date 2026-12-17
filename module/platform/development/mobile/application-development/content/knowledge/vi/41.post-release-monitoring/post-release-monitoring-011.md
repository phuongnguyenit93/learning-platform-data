# Khép kín vòng lặp sửa lỗi, kiểm thử hồi quy và cập nhật ứng dụng

## 1. Phát hành bản sửa không có nghĩa lỗi đã được khép kín

Một ứng dụng di động vừa tăng phiên bản trên Google Play hoặc App Store chưa chắc đã hết lỗi. Bản Android mới có thể tiếp tục gây **ANR** trên một dòng máy, bản iOS vừa sửa crash lại làm hỏng dữ liệu nháp offline, người dùng chưa cập nhật vẫn chạy bản cũ, hoặc server đã thay đổi khiến cả ứng dụng đã phát hành trước đó hoạt động sai. Một issue trên dashboard đổi từ “Open” sang “Closed” **không tự chứng minh** người dùng đã được phục hồi.

Bài **“Khép kín vòng lặp sửa lỗi, kiểm thử hồi quy và cập nhật ứng dụng”** thuộc chương **Giám sát sau phát hành**, module **MOBILE_APPLICATION_DEVELOPMENT**. Module tập trung thiết kế, kiểm thử và phát hành Android/iOS bằng SDK gốc; vòng đời ứng dụng, quyền truy cập, offline, tác vụ nền và cân nhắc giải pháp đa nền tảng. Vì thế quy trình sửa lỗi phải nhìn cả **binary, backend, dữ liệu tồn tại trên máy, quyền OS, phân phối qua cửa hàng và thực tế người dùng cập nhật không đồng đều**.

Đích cuối không chỉ là “merge pull request” hay “release approved” mà là **bằng chứng lỗi gốc không còn xuất hiện trong phạm vi đã sửa, chức năng liên quan không hồi quy, người dùng bị ảnh hưởng có đường khôi phục, bản mới được phân phối đúng cohort và việc theo dõi có owner**.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Thiết kế vòng khép kín từ tín hiệu production đến xác nhận hiệu quả bản sửa bằng dữ liệu.
2. Phân biệt **crash, ANR, memory termination, non-fatal, data loss, login failure và phản hồi người dùng**.
3. Định nghĩa severity/priority, incident owner, phạm vi ảnh hưởng, phiên bản/thiết bị/OS và bằng chứng riêng tư.
4. Dùng Android vitals, Crashlytics, Xcode crash reports và các công cụ quan sát với **đúng mẫu số**.
5. Tái hiện lỗi trên bản build/DB/schema/network/permission/lifecycle phù hợp; phân biệt correlation và root cause.
6. Viết fix tối thiểu có guardrails, đồng thời lập test hồi quy **unit → integration → UI → real device → backend contract**.
7. Kiểm tương thích **app cũ–server mới**, DB migration, offline outbox và account switching.
8. Chọn staged rollout Google Play và phased release Apple đúng giới hạn, hiểu halt/pause **không hạ cấp binary đã cài**.
9. Đặt gate GO/NO-GO dựa trên test coverage, telemetry, khả năng dừng mở rộng và kế hoạch khôi phục.
10. Chỉ đóng incident sau khi so sánh pre/post đúng cohort, xác minh fix và lưu bài học ngăn tái phát.

### 1.2. Tình huống xuyên suốt — ứng dụng “Sổ tay hiện trường”

Giả định sản phẩm **APP-101**, ứng dụng Android và iOS cho kỹ thuật viên tạo ghi chú, chụp ảnh, lưu nháp offline, đồng bộ và gửi báo cáo. Bản Android **AND-42**, bản iOS **IOS-42** đang phân phối; server **API-42**. Một thay đổi logic đồng bộ khiến user A logout rồi user B login trên thiết bị chung, callback cũ của A có thể ghi nhầm dữ liệu vào session B. Đồng thời có cảnh báo Android ANR khi hàng đợi upload ảnh chặn main thread, và iOS có crash khi mở một bản nháp được migrate từ DB schema cũ.

| ID minh họa | Ý nghĩa | Không được suy ra |
|---|---|---|
| `INC-101` | Incident crash/ANR hoặc dữ liệu sau phát hành. | Không phải sự cố sản xuất thật. |
| `BUG-101` | Ticket nguyên nhân account A→B stale response. | Không là issue đã được fix. |
| `AND-42` / `AND-43` | Android build cũ và build candidate sửa lỗi. | Không là versionCode thực. |
| `IOS-42` / `IOS-43` | iOS build cũ và candidate mới. | Không là CFBundleVersion thực. |
| `API-42` / `API-43` | API server trước/sau thay đổi. | Không đồng nhất app store release. |
| `DB-3` / `DB-4` | Local database schema revision. | Không là Core Data model file thật. |
| `NOTE-101` | Ghi chú synthetic của user A. | Không chứa dữ liệu khách hàng. |
| `OP-301` | Idempotent sync operation. | Không là receipt/transaction thật. |
| `COHORT-5` / `COHORT-20` | Cohort giả của staged rollout. | Không xác định người dùng cụ thể. |
| `FLAG-SYNC-V2` | Remote flag minh họa cho đường đồng bộ mới. | Không bảo đảm có kill switch trong app thật. |

**SPECIAL_NOTE** được giao rỗng và **không có PRACTICE_CONTEXT riêng**. Toàn bộ IDs, mốc thời gian, số liệu và phép thử trong tài liệu là **fixture đào tạo**, không phải dữ liệu từ Crashlytics, Android vitals, App Store Connect hay khách hàng thật. Các bài C1–C20 về sau độc lập nhau.

## 2. Mô hình vòng đời lỗi: từ phát hiện đến verified closed

### 2.1. Quy trình cần một vòng phản hồi có thể kiểm

~~~mermaid
flowchart TD
  SIGNAL[Signals: crashes, ANRs, user reports, backend metrics] --> TRIAGE[Triage severity, scope, owner]
  TRIAGE --> REPRO[Reproduce on exact build/device/data/network]
  REPRO --> RCA[Root cause and failure boundary]
  RCA --> MITIGATE[Immediate mitigation or feature containment]
  MITIGATE --> FIX[Minimal fix, review and risk assessment]
  FIX --> REGRESSION[Targeted and cross-functional regression tests]
  REGRESSION --> GATE{GO/NO-GO}
  GATE -->|NO-GO| FIX
  GATE -->|GO| RELEASE[Versioned canary / staged / phased update]
  RELEASE --> OBSERVE[Monitor release and old-version cohorts]
  OBSERVE --> VERIFIED{Impact and regression fixed with evidence?}
  VERIFIED -->|No| TRIAGE
  VERIFIED -->|Yes| CLOSE[Close ticket; record prevention and owner]
~~~

Không bắt mọi incident phải qua đầy đủ một đợt binary mới: nhiều lỗi có thể giảm ảnh hưởng bằng **server config, circuit breaker, giới hạn rate, remote feature flag** nếu đã được thiết kế an toàn. Nhưng dù mitigation hữu ích, vẫn cần phân biệt **đã giảm tác động** và **đã sửa root cause**.

### 2.2. Trạng thái đề nghị cho ticket

| Trạng thái | Bằng chứng tối thiểu | Không đánh đồng |
|---|---|---|
| `NEW` | Tín hiệu/ticket có timestamp, product/build. | Chưa xác minh. |
| `TRIAGED` | Owner, severity, impact, hypothesis và phạm vi. | Chưa chắc tìm được root cause. |
| `REPRODUCED` | Có bước/sandbox/observed evidence; hoặc `NOT_REPRODUCED` rõ. | Không tự suy root cause từ stack trace. |
| `MITIGATED` | Tác hại giảm, xác minh mitigation từ dữ liệu. | Không có nghĩa fix code đã ship. |
| `FIXED_IN_CODE` | Thay đổi được review và linked tests. | Không có nghĩa người dùng đã cập nhật. |
| `REGRESSION_PASSED` | Tests đúng scope chạy trên artifact candidate. | Không chứng minh production recovery. |
| `RELEASED_TO_COHORT` | Rollout/Store status xác thực. | Không phải 100% users đã nhận. |
| `OBSERVING` | Đang đo guardrail và phân phối/lag. | Issue chưa đóng. |
| `VERIFIED_CLOSED` | Kết quả cải thiện có mẫu số/cohort/time window, runbook/lessons updated. | Không chỉ một nút “Close issue”. |
| `REOPENED` | Regression/new evidence hoặc bug tái phát. | Không che như ticket mới nếu cùng root cause. |

### 2.3. Incident và bug ticket có thể khác nhau

**Incident** theo dõi tác động người dùng, quyết định khẩn cấp và thông tin hỗ trợ. **Bug ticket** theo dõi root cause và code fix. Một incident có thể liên quan nhiều bugs, một bug có thể gây nhiều incidents theo version. Khi service đã restored nhưng cần sửa căn bản, incident có thể được đánh dấu `MITIGATED`; không đóng bug như đã triệt tiêu.

### 2.4. Một cổng đóng lỗi rõ ràng

~~~text
Close BUG-101 only when:
  exact root-cause condition has a regression test
  candidate and release artifacts have matching identifiers
  server/DB/old-app compatibility has been verified
  no privacy/tenant isolation regression is detected
  affected release cohort has monitoring evidence after rollout
  remaining old-version risk and follow-up owner are documented
  customer communication is consistent with actual recovery
~~~

## 3. Phân biệt dữ liệu báo lỗi, mẫu số và mức độ nghiêm trọng

### 3.1. Các nguồn tín hiệu không đồng nhất

| Nguồn | Nó cho biết | Nó **không** tự cho biết |
|---|---|---|
| Google Play Android vitals | Crash/ANR/core vitals theo báo cáo Play và device cohorts. | Mọi người dùng, mọi phân phối ngoài Play hoặc root cause chắc chắn. |
| Firebase Crashlytics | Crash/non-fatal/ANR (tùy platform), grouped issues, trends theo app SDK. | Tất cả người chưa opt-in/report, mọi app kills, business correctness. |
| Xcode Crashes organizer | iOS/TestFlight/App Store reports được chia sẻ, symbolicated nếu có symbols. | Tất cả jetsam/watchdog/thermal/không share logs. |
| App Store Connect Analytics | Crashes/sessions/active devices theo định nghĩa Apple. | Tự động cùng mẫu số Crashlytics/Android vitals. |
| API metrics | HTTP errors, latency, retries, rate limits, tenant scoped failures. | Lỗi UI do app local khi server vẫn 200. |
| In-app feedback/support | Trải nghiệm user, screenshots và lời kể có ngữ cảnh. | Tỷ lệ bị ảnh hưởng đại diện cho mọi user. |
| Synthetic probes | Đường API/UX đã cấu hình, network fixtures. | Thiết bị/OS/user journeys chưa được test. |
| App-specific data integrity checks | Duplicate/missing notes, offline sync conflict, account misattribution. | Crash-free rate hay Store approval. |

### 3.2. Các mẫu số phải định nghĩa trước

Số **crash events** khác số **users experienced at least one crash**. Ví dụ 100 crash events trên 10 người không bằng 100/10.000 = 1% user-crash rate trừ khi 100 events thuộc 100 users khác. “Crash-free users” từ Crashlytics dùng mẫu đo của SDK, trong khi **user-perceived crash rate Android vitals** có định nghĩa user hoạt động trong ngày trên từng thiết bị. “ANR rate” theo Play chỉ bao gồm một số loại ANR cho core vital; không lấy phần trăm này so trực tiếp với iOS watchdog report.

### 3.3. User-perceived vs process death

Android app có thể bị hủy vì memory pressure khi ở background mà **không phải user-perceived crash** theo phân loại Play. iOS jetsam (OS kill do thiếu RAM) thường phải xem report riêng; không mặc định xuất hiện trong Xcode Crashes organizer. Cần phân biệt **app legitimately killed by OS** với **lỗi không bảo toàn dữ liệu/offline state sau process death**.

### 3.4. Severity khác priority

Severity nói mức tổn hại (ví dụ cross-tenant data leak là **critical** ngay cả khi 2 users được phát hiện), priority nói thứ tự xử lý dưới nguồn lực thực. Một cosmetic text overflow tác động nhiều người có thể ưu tiên nhưng không tương đương tài khoản bị trộn dữ liệu. Dùng taxonomy nhất quán cho nhóm, không giảm severity vì số reports ít.

### 3.5. Báo cáo có bias và lag

Nếu Crashlytics opt-in, người không consent không đóng góp như người consent; nếu Play report lag, spike có thể chỉ hiện sau. Không tăng rollout dựa vào “0 crashes trong 10 phút” khi có ít người cài, thiếu sessions hoặc pipeline chưa xử lý. Ghi **sample size, time since release, data freshness và opt-in coverage** trước nhận định.

## 4. Android vitals: crash và ANR ảnh hưởng chất lượng phân phối

### 4.1. Định nghĩa quan trọng từ Google

Theo [Android Developers — Crashes](https://developer.android.com/google/play/vitals/crash), **user-perceived crash rate** là tỷ lệ daily active users trải qua ít nhất một crash khi đang dùng app ở foreground hoặc đang chạy foreground service. Google xem đây là **core vital**, có thể ảnh hưởng khả năng được tìm thấy trên Google Play.

Theo [Android Developers — ANRs](https://developer.android.com/google/play/vitals/anr), **user-perceived ANR rate** là tỷ lệ daily active users có ít nhất một ANR thuộc nhóm mà Google xác định là user-perceived (ví dụ input dispatch timeout, theo tài liệu hiện hành). Một thiết bị đóng góp vào daily active users theo định nghĩa Play ngay cả khi app chạy nhiều sessions; không dùng số sessions làm mẫu số thay thế.

### 4.2. Các ngưỡng chính sách Play được đối chiếu (15/12/2026)

| Core vital | Bad behavior threshold toàn bộ | Theo model điện thoại |
|---|---:|---:|
| **User-perceived crash rate** | **≥1,09%** | **≥8%** |
| **User-perceived ANR rate** | **≥0,47%** | **≥8%** |

Các ngưỡng nằm trong [Android vitals](https://developer.android.com/google/play/vitals) và tài liệu crash/ANR của Google. **Đây là ngưỡng Google Play đánh giá chất lượng, không phải SLO mặc định tốt cho mọi sản phẩm.** Nhóm có thể đặt alert nội bộ thấp hơn nhiều. Việc vượt ngưỡng có thể ảnh hưởng discoverability, nhưng không có nghĩa đúng tại thời điểm vượt là Google “gỡ app ngay”; đánh giá theo quy tắc/chu kỳ thực của Play.

### 4.3. Ví dụ đọc đúng ngưỡng

Giả định một ngày có 10.000 active users (theo định nghĩa Android vitals), 120 người gặp crash user-perceived và 60 người gặp ANR user-perceived:

\[
\text{Crash rate}=\frac{120}{10\,000}\times100\%=1{,}2\%.
\]

\[
\text{ANR rate}=\frac{60}{10\,000}\times100\%=0{,}6\%.
\]

Cả hai **cao hơn** ngưỡng toàn bộ 1,09% và 0,47% tương ứng (với giả định dữ liệu cùng cửa sổ/định nghĩa). Đây không phải số liệu đo thật. Nếu 120 crash reports đến từ 20 người, phải dùng **20 người** ở tử số của user-perceived rate, không dùng 120 reports.

### 4.4. Không bỏ qua per-device cohort

Một app có overall 0,2% crash nhưng model `DEVICE-Z` có 18/200 active users bị crash = **9%**, cao hơn ngưỡng model 8%; overall tốt không đủ để mở rộng rollout cho model đó. Ghi model, manufacturer, RAM tier, Android API, ABI, locale, storage/network state; không tự gắn rủi ro một model vào tất cả devices.

### 4.5. Cần đối chiếu phiên bản Android, form factor và store track

Play vitals và Crashlytics có thể khác do tiêu chí collection, devices phân phối qua Play, phiên bản, consent, báo cáo trễ và collection SDK. Dùng biểu đồ **per-release** (AND-42 vs AND-43) đồng thời nhìn tổng thể; khi AND-43 chỉ tới 5% users, đừng chia crashes của cả app cho DAU của canary để phóng đại hoặc hạ thấp kết quả.

## 5. iOS: Xcode crash reports, dSYM, MetricKit và termination khác crash

### 5.1. Crash reports có đủ context để phân tích

Apple [Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs) phân biệt crash logs, jetsam reports và device console logs. Đối với App Store/TestFlight, distribution build thường không có entitlement debug trực tiếp như Xcode run; cần crash reports, Xcode Crashes organizer, archive và symbol files để có stack readable.

### 5.2. dSYM phải khớp build UUID

Symbolication dịch memory addresses thành function/file/line. Theo [Apple — Symbolicate crash reports](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report/), dSYM đúng phải khớp **UUID của binary**; dSYM từ build khác dù trùng version string vẫn có thể không dùng được. Lưu Xcode archive/dSYM cho **từng build phát hành**, bao gồm app extensions/frameworks liên quan.

### 5.3. Crashes organizer không bao trùm mọi termination

Apple nêu organizer không bao gồm **watchdog events, invalid code-signature crashes, thermal events hoặc jetsam events**; cần lấy reports trực tiếp từ device khi điều tra các loại đó. Đừng tuyên bố “iOS không có crash vì Crash organizer trống” khi app bị watchdog kill hoặc data mất lúc background memory pressure.

### 5.4. MetricKit và các dấu hiệu hiệu năng

[Apple MetricKit](https://developer.apple.com/documentation/metrickit) cho phép nhận diagnostics/metrics (tùy OS support/consent/collection); có thể bổ sung launch, hang, CPU, memory, energy, crash diagnostics để phân loại lỗi. Tuy nhiên payloads được cung cấp theo cadence/hệ điều hành, không phải streaming SLA từng giây. Phải đánh dấu time window và khả năng thiếu data; không so số crash MetricKit với raw crash events từ một SDK mà không định nghĩa rõ.

### 5.5. Firebase Crashlytics trên iOS

Nếu dùng Crashlytics, [Firebase — Get started with Crashlytics for Apple platforms](https://firebase.google.com/docs/crashlytics/ios/get-started) yêu cầu chuẩn bị upload dSYM để symbolicate các frames ứng dụng. “Missing dSYM” khiến triage không đủ evidence, không chứng minh crash không có root cause. Đừng viết log có token, nội dung ghi chú hoặc GPS chính xác vào Crashlytics breadcrumbs/custom keys.

### 5.6. Đừng nhầm analytics sessions với users

App Store Connect có active devices, crashes và usage theo định nghĩa riêng; một thiết bị có thể mở nhiều phiên và user trên nhiều thiết bị. Tỷ lệ “crash-free sessions” và “users with crash” dùng mẫu số khác. Nếu opt-in diagnostic/usage của user thay đổi, số reports có selection bias; ghi rõ dữ liệu chỉ phản ánh tập báo cáo được phép thu.

## 6. Quan sát cả lỗi không gây crash: UX, mạng, dữ liệu, quyền và doanh thu

### 6.1. Crash-free 99,9% chưa đủ chứng minh ứng dụng tốt

Ứng dụng có thể không crash nhưng nút “Đồng bộ” giữ spinner vô hạn, bản nháp bị ghi đè, login trả 403, quyền camera từ chối làm mất note, hoặc StoreKit/Billing không trả entitlement. Với người dùng, **không hoàn thành tác vụ** có thể nghiêm trọng hơn một crash xảy ra sau khi đã lưu dữ liệu. Product monitoring cần **task success rate**, queue oldest age, sync conflict, upload failure, login/auth, purchase verification, quota, memory, battery và latency, ngoài crash/ANR.

### 6.2. Bộ tín hiệu APP-101

| Tín hiệu | Định nghĩa cụ thể | Alert gợi ý (giả định nội bộ) |
|---|---|---|
| `draft_save_success` | Ghi note vào DB thành công / lần save hợp lệ. | Giảm so baseline theo version, không phụ thuộc analytics consent. |
| `sync_ack_age` | Tuổi outbox đã commit nhưng chưa có server ACK. | Có hàng chờ quá 30 phút **khi mạng/OS có cơ hội**, theo severity. |
| `duplicate_note_rows` | Server có nhiều logical rows cùng operation ID. | Bất kỳ số >0 là điều tra data integrity. |
| `cross_tenant_access_denied` | Authorization từ chối truy cập khác tenant. | Tăng mạnh có thể là abuse hoặc regression; cần phân loại. |
| `cross_tenant_leak_verified` | Xác nhận user thấy dữ liệu tenant khác. | **P0/privacy incident**, không chờ ngưỡng phần trăm. |
| `camera_permission_denied_flow` | Tỷ lệ user không cho camera nhưng lưu text vẫn được. | Kiểm UX fallback; không coi denial là lỗi người dùng. |
| `purchase_entitlement_lag` | Store-confirmed purchase đến lúc backend cập nhật quyền. | Cảnh báo theo SLA sản phẩm và reconciliation. |
| `api_error_rate` | Non-success responses theo endpoint/cohort. | Phân loại 401/403/429/5xx, network timeout. |
| `battery_per_session` | Chi phí năng lượng theo thiết bị và thời gian. | Không dùng một chỉ số tuyệt đối chung mọi OS. |

Mọi ngưỡng 30 phút/0% ở đây là **đề xuất nội bộ minh họa**, không phải chính sách Apple/Google. Một việc chưa được server ACK sau 30 phút có thể do thiết bị offline nhiều ngày; cần phân loại nguyên nhân trước khi gọi là bug.

### 6.3. Quan sát tầng nào để chẩn đoán đúng?

~~~mermaid
flowchart LR
  USER[User journey] --> APP[iOS / Android app]
  APP --> LOCAL[Local DB and outbox]
  APP --> API[Authenticated backend]
  API --> DB[(Server DB and queue)]
  API --> PAYMENT[Store purchase / entitlement]
  APP --> OS[Permissions / lifecycle / background jobs]
  LOCAL --> EVIDENCE[Scoped diagnostics]
  API --> EVIDENCE
  OS --> EVIDENCE
  EVIDENCE --> TRIAGE[Correlate by build, cohort and operation ID]
~~~

Nếu Android vitals cho biết user-perceived ANR, kiểm main-thread blocking/locks/Binder và trace. Nếu API 500 nhưng không crash, kiểm server error trước khi thêm retry client. Nếu store subscription thanh toán thành công nhưng quyền không được cấp, lấy server verification/notifications và restore flow, **không** lấy mobile `purchase_tapped` làm nguồn sự thật.

### 6.4. Một incident có thể diễn ra xuyên nền tảng

Khi API-42 đổi field JSON, AND-42 và IOS-42 có thể đều lỗi parse; nếu team chỉ sửa Android hotfix, iOS/old Android còn hỏng. Mỗi incident cần **compatibility matrix**: platform × build × server version × role × offline state × region × account type. Khi fix backend, kiểm cả app đã phát hành chưa cập nhật.

### 6.5. Không tạo logging thứ cấp để né consent

Đo chất lượng ứng dụng vẫn là xử lý dữ liệu. Crash reports, breadcrumbs, user ID/pseudonymous identifiers, error payload và support screenshots có thể chứa PII. Thu thập tối thiểu, ẩn token, không đưa raw note text, ảnh thật, location chính xác, payment receipts hay secret vào logs. Consent/App Privacy/Data safety/retention và quyền xóa dữ liệu phải được đánh giá theo hệ thống cụ thể.

## 7. Nhận issue, phân loại ảnh hưởng và thiết lập người chịu trách nhiệm

### 7.1. Template issue intake

~~~yaml
issueId: BUG-101
incidentId: INC-101
reportedAt: 2026-12-15T08:00:00Z
state: TRIAGED
summary: "Stale sync callback writes note A after user B login"
affectedPlatforms: [android, ios]
affectedBuilds: [AND-42, IOS-42]
serverVersion: API-42
priority: P0
severity: critical-data-isolation
suspectedFeature: offline-sync-account-switch
reproduction: pending
privacyEvidence: privacy-safe-only
mitigationOwner: oncall-backend
fixOwner: mobile-lead
qaOwner: release-qa
releaseOwner: release-manager
customerSupportOwner: support-lead
closureGate: observed-no-cross-account-write-on-all-supported-paths
~~~

Đây là **mẫu nội dung trong bài**, không phải YAML tệp mới hay incident thật. Không lưu user IDs/tenant IDs thực, access tokens, email hoặc GPS của khách hàng vào ticket công khai. Khi incident privacy xảy ra thực, phối hợp đội bảo mật/pháp lý theo quy trình báo cáo/retention đang áp dụng.

### 7.2. Triage theo bốn chiều

1. **Tác động:** mất dữ liệu, sai entitlement/tiền, lộ dữ liệu, crash khi thao tác, ANR không thể nhập, UI không đẹp.
2. **Phạm vi:** bao nhiêu người/thiết bị/tenant, phiên bản, Android/iOS, region và nhóm được rollout.
3. **Tính khẩn cấp:** có mitigation an toàn không, có đang tiếp diễn không, thời gian khôi phục mục tiêu.
4. **Độ tin cậy của chứng cứ:** reports, symbolication, server logs, replay, reproduction và các trường hợp chưa thử.

Không chỉ sắp theo **tần suất**: một cross-tenant leak từ một tài khoản cũng critical, trong khi hàng nghìn lượt “permission denied” do user chủ động từ chối có thể hoàn toàn hợp lệ.

### 7.3. Severity đề xuất — không phải chuẩn bắt buộc

| Cấp | Ví dụ | Phản ứng |
|---|---|---|
| **P0 / critical** | Lộ dữ liệu khác tenant, phá dữ liệu quy mô lớn, charge sai, nguy cơ an toàn người dùng. | Incident commander, containment ngay, bảo vệ chứng cứ, legal/privacy escalation. |
| **P1 / high** | Crash startup theo cohort lớn, login fail phổ biến, sync phá dữ liệu nhưng có backup. | Dừng mở rộng rollout, ưu tiên hotfix, chủ động support. |
| **P2 / medium** | Một feature phụ lỗi ở một OS hoặc device family, có workaround. | Fix có kế hoạch, regression targeted, owner/timebox. |
| **P3 / low** | Text/layout ít ảnh hưởng, UI polish không cản task. | Đưa backlog, tránh hotfix rủi ro cao. |

Tùy sản phẩm tài chính/y tế/doanh nghiệp, severity cần policy chính thức khác. Một nhãn P0 không tự cho phép bỏ App Store review/Google Play requirements.

### 7.4. RACI cho incident

| Vai trò | Trách nhiệm rõ |
|---|---|
| Incident commander | Triage, quyết định containment, log timeline, không tự ý công bố đã fix. |
| Android/iOS owner | Reproduce trên build thật, sửa lifecycle/DB/UI, test thiết bị. |
| Backend/SRE owner | Auth/versioning/feature flag, API, data integrity checks, rollback server. |
| QA owner | Test plan fail→pass và anti-regression, xác nhận build/symbol mappings. |
| Security/privacy | Đánh giá rò rỉ dữ liệu, xử lý secrets/incident reporting. |
| Release manager | Signing, release track, staged/phased rollout, release gating. |
| Support/product comms | Mô tả tác động/trạng thái không suy đoán, theo dõi user reports. |

### 7.5. Triage khi chưa reproduce

Không giả “không tái hiện = người dùng sai”. Ghi `NOT_REPRODUCED` với phạm vi đã thử (thiết bị, version, network, account, data); yêu cầu thông tin bổ sung **tối thiểu và an toàn**, kiểm server/OS traces. Triệu chứng phụ thuộc race/background thường cần fault injection thay vì bấm tay vô hạn.

## 8. Viết giả thuyết và thiết kế tái hiện được lỗi production

### 8.1. “Tái hiện” là một thí nghiệm có oracle

Một test có giá trị cần:

~~~text
Given:
  AND-42 or IOS-42, API-42, DB-3
  Test account A and B in separate synthetic tenants
  Offline outbox contains NOTE-101 for A
  Network response to A's sync request is delayed

When:
  Start A sync
  A logs out
  B logs in and opens notes
  Deliver delayed response for A

Then:
  B must NOT see A's note/token/cache
  A's response must be ignored/partitioned
  Server must not authorize A operation under B token
  No duplicate OP-301 records after retry
~~~

**Observed** phải ghi thực tế test. Kịch bản trên xác định oracle, không tuyên bố test đã chạy. Có thể dùng fake clock/HTTP server để kiểm race ở unit/integration, rồi kiểm instrumentation/XCUITest trên app thực với account/data thật của sandbox.

### 8.2. Thu hẹp biến thay vì thử mọi thứ ngay

Ưu tiên so sánh **bad build vs good build**, cùng thiết bị/OS, cùng network/tenant/DB state. Sau đó thay một yếu tố mỗi lần: app build, API version, user role, killed app vs Activity recreation, camera permission, background restricted/low storage. Nếu có 2 biến thay đồng thời, không tự kết luận biến nào gây issue.

### 8.3. Đừng dùng crash signature làm nguyên nhân mặc định

Stack trace tại `NoteViewModel.render` chỉ cho biết nơi crash bộc lộ; nguyên nhân có thể là DB migration đổi nullability, coroutine nhận response cũ hoặc server schema sai. So **first bad version**, source diff, affected users, breadcrumbs, backend timestamps và reproducibility. Tạo giả thuyết kiểm được thay vì “chắc do iOS mới”.

### 8.4. Fault injection cho lỗi không ổn định

| Điểm can thiệp | Dụng cụ test | Oracle |
|---|---|---|
| Server accepted nhưng response mất | Proxy/fake HTTP server (sandbox). | Client retry không duplicate data. |
| Process kill sau local DB commit | Instrumentation/simulator/real device. | Bản nháp vẫn tồn tại. |
| User A logout khi API đang pending | Controlled latch/virtual dispatcher. | Không ghi stale response vào B. |
| DB schema DB-3→DB-4 | Fixture migration old DB files. | Không crash, không mất note/drafts. |
| Disk full lúc ảnh đang ghi | Controlled write failure/limited test storage. | Transaction/file cleanup an toàn. |
| Camera permission revoked | OS test settings/permission controller. | Fallback, không xóa data. |
| Slow network/background | Network shaping/test device. | Không ANR/block main thread. |

Test injector không tạo kênh bypass production; chỉ chạy trong môi trường QA, kiểm tài khoản sandbox và có thể tắt sau khi xác minh.

### 8.5. Không đòi người dùng gửi hồ sơ nhạy cảm

Nhờ user “xuất toàn bộ DB” hoặc “gửi OTP/ảnh mặt người thật” để reproduce là rủi ro. Ưu tiên synthetic fixtures, logs redacted, correlation IDs được thiết kế, opt-in diagnostics và quyền truy cập được kiểm soát. Với tài liệu evidence cần retention/incident response theo chính sách.

### 8.6. Bài học từ một bug tái hiện được

Khi reproduction test **fail trên AND-42 và pass trên AND-43** là tín hiệu fix, nhưng vẫn phải kiểm iOS, server backward compatibility và các đường tương tự (network timeout, process death, account switch khi locked screen) trước khi đóng.

## 9. Phân tích root cause: sửa lỗi phát sinh, không chỉ tắt cảnh báo

### 9.1. Timeline và causal chain

~~~mermaid
flowchart TD
  RELEASE[API-42 + new sync callback behavior] --> CONDITION[Pending response for account A]
  CONDITION --> SWITCH[Logout A / login B]
  SWITCH --> RACE[Late callback writes shared cache without owner check]
  RACE --> LEAK[Note A visible in account B]
  LEAK --> DETECT[Support + data-integrity alert]
  DETECT --> MITIGATE[Disable unsafe sync path / block replay]
  MITIGATE --> FIX[Owner snapshot + session generation / server auth check]
  FIX --> REGRESSION[Race test and old-build API contract test]
~~~

**Điểm lỗi gốc** ở đây không phải “API chậm” (đó là điều kiện kích hoạt race) mà là **callback không xác minh owner/session generation và cache dùng chung sai phân vùng**. Nếu chỉ tăng timeout từ 10 lên 30 giây, race vẫn tồn tại.

### 9.2. Một mẫu 5 Whys thận trọng

1. Vì sao B thấy note A? → Response A cập nhật list đang hiển thị trong session B.
2. Vì sao callback A được phép update B? → Không kiểm owner/session generation lúc apply.
3. Vì sao điều đó vượt qua kiểm thử? → Unit test chỉ dùng một user/session, không có delayed response.
4. Vì sao rollout không phát hiện sớm? → Metrics chỉ theo crash-free, không theo cross-tenant data integrity.
5. Vì sao release gate thiếu data isolation? → Tracking plan/release checklist chưa có owner cho race/account switching.

“Why” này là **giả thuyết phân tích fixture**; với hệ thống thật phải xác minh từng mắt xích bằng evidence. Đừng dùng 5 Whys để quy trách nhiệm cá nhân; tập trung safeguards và missing tests.

### 9.3. Fishbone/Fault tree theo tầng

| Tầng | Câu hỏi có thể bác bỏ giả thuyết |
|---|---|
| UI/state | ViewModel/SwiftUI state có tái sử dụng sau logout? |
| Session/auth | Token được snapshot lúc request hay lấy current token khi response? |
| Cache/storage | DB row có owner/tenant partition không? |
| Network | Request retries và out-of-order responses có thể cùng đến không? |
| Background | WorkManager/BGTask có sống qua account switch? |
| Server | Authorization kiểm tenant của token ở mỗi thao tác không? |
| Analytics | Các alert/data-integrity counters có phản ánh session/account đúng không? |

### 9.4. Phân biệt root cause, contributing factor và detection gap

Root cause có thể là thiếu owner guard; contributing factor là response chậm/background scheduling; detection gap là test thiếu multi-account path. **Fix đúng** bao gồm guard server/client, tests và monitoring; **mitigation** có thể tạm vô hiệu đường sync. Không thay một detector tốt bằng fix tạm.

### 9.5. Phân tích regression chính bản fix gây ra

Một bản sửa tránh race bằng “drop toàn bộ response nếu session thay đổi” có thể vô tình đánh mất pending sync A đã server commit. Cần thiết kế local outbox vẫn giữ owner A và ACK reconciliation; không dùng B token. Regression test không chỉ kiểm **không leak**, còn kiểm **không mất dữ liệu/duplicate**.

## 10. Bảo vệ evidence và khả năng truy vết theo bản phát hành

### 10.1. Một issue cần đủ context nhưng ít dữ liệu người dùng

| Trường nên có | Ví dụ synthetic | Giới hạn |
|---|---|---|
| Incident ID | `INC-101` | Không là mã user. |
| Platform/build | Android AND-42 / iOS IOS-42. | Phải match artifact. |
| OS/device tier | Android API x / iPhone model tier. | Không cần serial/device hardware ID. |
| Process/lifecycle | Background→resumed→login B. | Không ghi toàn màn hình chứa PII. |
| Feature/operation | `syncNotes` / `OP-301`. | ID scoped và non-secret. |
| Network category | Timeout, 401, 409, no network. | Không log full Authorization header. |
| DB schema | `DB-3`, migration status. | Không dump bảng customer. |
| Error signature | Stack fingerprint/hash, symbolicated frames. | Không đưa raw note text trong exception. |
| Consent/data policy | Diagnostics allowed/not allowed. | Respect privacy law and app settings. |

### 10.2. Build và symbol mapping là bắt buộc để giải thích stack

Android R8/ProGuard cần giữ đúng mapping files cho từng versionCode/build variant, native NDK debug symbols nếu có. iOS lưu đúng Xcode archive/dSYM UUID. Nếu map sai version, stack sẽ dẫn tới line/function không tồn tại và team có thể sửa nhầm nơi. Không xây hotfix dựa trên stack chưa symbolicate khi bằng chứng còn thiếu.

### 10.3. Correlation IDs khác PII

Request/operation ID có thể giúp ghép mobile→API→DB event; nhưng những IDs này có thể trở thành pseudonymous tracking identifiers nếu cố giữ lâu và liên kết người dùng. Đặt scope/retention/access limits, tránh log session token/receipt/coordinates. Một path như `/users/123456789/notes` chứa raw user ID; nên redaction hoặc use safe route labels.

### 10.4. Lưu chronology thay vì giả vấn đề xảy ra “ngay lập tức”

Số liệu Play, Firebase và Apple có ingestion lag; ghi **occurred_at, received_at, symbolicated_at, first_seen, first_bad_build, released_at và verified_at** nếu thực có. Nếu alert 14:00 nhưng crash occurred 09:00, bắt đầu điều tra từ timeline 09:00; không suy changelog 13:00 luôn gây crash.

### 10.5. Crash reports có thể chứa stack của third-party

Một frame của SDK không đủ khẳng định vendor có lỗi; có thể app sử dụng SDK sai lifecycle/contract. Cần kiểm SDK version, min/target OS, release note, symbolication, reproducible scenario và các crash tương tự trước khi mở issue upstream. Không gộp mọi crash từ một frame chung làm một root cause nếu error patterns khác nhau.

## 11. Containment và mitigation trước hotfix: ưu tiên ngăn hại

### 11.1. Hạn chế ảnh hưởng ngay khi phát hiện

Khi BUG-101 có nguy cơ **lộ dữ liệu cross-tenant**, không đợi đến khi có bản App Store mới. Nếu backend có thể chặn response sai owner, giảm TTL/cancel stale sync hoặc tạm ngưng đường đồng bộ có vấn đề bằng `FLAG-SYNC-V2`, nên áp mitigation **đã được kiểm về an toàn dữ liệu**, theo quy trình on-call. Không tắt toàn bộ authentication/authorization để app “hết lỗi”.

### 11.2. Mức can thiệp nào là có thể đảo ngược?

| Biện pháp | Khả năng tức thời | Rủi ro và giới hạn |
|---|---|---|
| Server-side feature flag OFF | Tương đối nhanh nếu app đã honor flag và có fallback. | App offline/cached flag/older versions có thể tiếp tục đường cũ. |
| Backend reject unsafe operation | Bảo vệ server data integrity. | Client có thể hiển thị lỗi; cần thông báo/fallback. |
| Throttle endpoint/batch size | Giảm overload/ANR gây bởi quá nhiều sync. | Có thể làm backlog tăng; giám sát retry storms. |
| Remote config gate | Không đòi binary update khi đã thiết kế. | Config fetch delayed, có thể không reachable khi offline. |
| Halt Google Play staged rollout | Dừng mở rộng rollout đang chạy. | User **đã nhận build lỗi vẫn giữ build đó**. |
| Pause Apple phased release | Dừng tiến trình automatic rollout. | Người dùng có thể **tải thủ công** build, user đã cập nhật không tự downgrade. |
| Force logout/revoke sessions | Có thể bảo vệ account trong incident nghiêm trọng. | Tác động user lớn; yêu cầu auth owner/security review. |
| Hotfix build AND-43/IOS-43 | Sửa đường client và phân phối theo store. | Review, signing, adoption delay; user cũ tồn tại. |

### 11.3. Feature flags phải có fallback an toàn

Nếu `FLAG-SYNC-V2=false`, app phải giữ local queue bền và UI “Chờ đồng bộ” rõ, không xóa các note pending. Feature flag **không** làm DB transaction đã sai được sửa hồi tố; cần đánh giá/khôi phục dữ liệu bị ảnh hưởng. Nếu app offline chưa lấy flag mới, mitigation server-side cần chặn unauthorized writes ở backend.

### 11.4. Tách triệu chứng khỏi dữ liệu phải phục hồi

Sau khi chặn bug, một số thiết bị có thể đã hiển thị note A dưới B hoặc ghi nhầm server. Cần kiểm integrity và phục hồi với scope/consent/backup phù hợp; không coi việc crash giảm là “data issue đã hết”. Privacy incident có quy trình thông báo riêng; một support reply không thay nghĩa vụ pháp lý khi áp dụng.

### 11.5. Không dùng remote config để đổi app thành sản phẩm khác

Các ứng dụng trên App Store/Google Play vẫn phải tuân thủ policy về functionality và review. Remote flag phục vụ mitigation cấu hình/tính năng đã tồn tại, không được dùng để lách store review hoặc tải code thực thi mới trái chính sách. Nếu cần thay đổi logic binary, build mới và submission hợp lệ là đường bền.

## 12. Sửa gốc: bảo vệ session, owner và operation identity

### 12.1. Nguyên tắc ba ranh giới

1. **Client session:** mỗi response biết owner/tenant snapshot và session generation lúc gửi.
2. **Local storage:** dữ liệu/cache/outbox partition theo chủ sở hữu; không đổi owner theo “người đang login”.
3. **Server authorization:** xác thực token và quyền tenant **mỗi request**; dùng operation ID idempotent khi retry.

Chặn ở UI mà backend vẫn cho token B đọc dữ liệu A là lỗi chưa sửa. Chặn ở backend mà client cache vẫn hiển thị dữ liệu A trong B là lỗi chưa sửa. Phải xác nhận cả hai.

### 12.2. Kotlin: kiểm session generation khi callback về

~~~kotlin
data class ActiveSession(
    val userScope: String,
    val tenantScope: String,
    val generation: Long
)

data class PendingSyncRequest(
    val owner: ActiveSession,
    val operationId: String
)

fun shouldApplyResult(
    request: PendingSyncRequest,
    currentSession: ActiveSession?
): Boolean = currentSession != null &&
    request.owner.userScope == currentSession.userScope &&
    request.owner.tenantScope == currentSession.tenantScope &&
    request.owner.generation == currentSession.generation
~~~

Đây chỉ là **policy function minh họa**, chưa phải implementation đồng bộ. `generation` phải thay khi logout/login và auth context đổi; `userScope` từ trusted session, không từ payload bất kỳ. Nếu kết quả bị bỏ qua khỏi UI B, operation A vẫn cần được xử lý theo outbox A/ACK policy thích hợp, tránh mất note đã server commit. Không dùng `shouldApplyResult` thay server authorization.

### 12.3. Swift: không apply response cũ vào account mới

~~~swift
struct SessionSnapshot: Equatable {
    let userScope: String
    let tenantScope: String
    let generation: UInt64
}

func canApplyResponse(
    originalSession: SessionSnapshot,
    activeSession: SessionSnapshot?
) -> Bool {
    guard let activeSession else { return false }
    return originalSession == activeSession
}
~~~

Đoạn Swift chỉ kiểm identity snapshot. Trong app thật cần actor/structured concurrency/cancellation, owner-scoped repositories và data access permissions. Không giả rằng cancel Task ngay lúc logout bảo đảm server request cũng bị rollback; response có thể tới muộn và vẫn cần guard.

### 12.4. Hồi quy có thể phát sinh từ “fix nhanh”

Nếu developer chọn `return` ngay khi generation khác, event `note_sync_confirmed` của A có thể không được reconcile; A mở lại thấy note pending dù server đã commit. Client cần tiếp tục **reconcile theo owner A**, nhưng không apply vào UI B. Với operation ID `OP-301`, server duplicate requests phải trả kết quả idempotent; không tạo hai notes.

### 12.5. Review code fix ngoài happy path

Code review hỏi: có khả năng null owner khi app ở guest mode? background worker dùng token của ai? DB migration có partition owner? permission denial làm note drop? server 401/403 có thể gây retry vô hạn? Nếu fix dùng global mutable singleton currentUser để gán ownership, nguy cơ race vẫn tồn tại.

### 12.6. Proof không phải số lượng dòng code

Một hotfix ba dòng có thể đúng nếu chứng minh invariant và coverage; một refactor 5.000 dòng có thể rủi ro hơn khi incident P0. Chọn **diff tối thiểu đủ sửa gốc**, tránh thay UI/DB/API tùy tiện, nhưng không bỏ migration/contract test vì ngại tăng phạm vi.

## 13. Android: ANR, main-thread work, process death và upload queue

### 13.1. Khi API upload làm UI không phản hồi

ANR có thể phát sinh khi main/UI thread bị block bởi I/O, lock contention, Binder calls hoặc chờ callback network. Với APP-101, chuyển JSON serialization, disk I/O và network sang executor/coroutine phù hợp, không gọi `runBlocking` trên main, không giữ SQLite transaction trong HTTP upload. Nhưng chỉ chuyển sang coroutine **không** tự khắc phục nếu vẫn truy cập DB lock trên main thread.

### 13.2. Tái hiện ANR có điều kiện

~~~text
Build: AND-42 vs AND-43
Device: model cohort with reported ANR
Seed: 300 synthetic pending photo-upload operations
Network: 128 kbit/s upstream with intermittent timeout (lab preset)
Actions: foreground app, tap Notes, scroll, save text note
Expected: UI remains responsive; upload stays async
Observe: main thread trace, binder/db locks, frame latency
~~~

Preset 128 kbit/s và 300 operations là fixture lab, không phải throughput thật. Cần đo Android vitals ANR theo phiên bản/device cohort sau rollout; một successful local test không đảm bảo performance trên RAM tier khác.

### 13.3. Process death và Activity recreation khác nhau

Android có thể recreate Activity khi đổi cấu hình nhưng process vẫn sống; process death vì memory pressure làm in-memory singletons biến mất; force-stop có hạn chế background scheduling riêng. Lỗi stale response sau recreation có thể do ViewModel state/observer registration, còn mất note sau process death thường do chưa commit local DB. **Không** dùng một test “xoay màn hình” thay toàn bộ test process death.

### 13.4. WorkManager và outbox có ranh giới rõ

`WorkManager` schedule constrained durable work, không thay business outbox hoặc ID ổn định. Nếu người dùng logout A và B login, worker có thể thức lại sau nhiều giờ: phải xác minh owner/tenant/consent của row, không dùng token B để gửi row A. WorkManager unique work tránh duplicate schedule một phần, không tạo exactly-once HTTP hoặc server operation. Nếu app force-stopped, upload có thể chờ app mở lại; UI cần phản ánh pending.

### 13.5. Test update và versionCode

Build AND-43 phải có versionCode phù hợp để Play phân phối update, signed bằng key/Play App Signing lineage đúng; không đổi application ID để “rollback” thành app khác. Kiểm **upgrade install** từ AND-42 với DB-3/outbox pending sang AND-43, không chỉ clean install AND-43.

### 13.6. Android mapping và NDK symbols

Nếu app bật R8/ProGuard, map từ obfuscated stack tới source theo **đúng mapping file của build**. Nếu có native crash, cần symbols cho ABI/library tương ứng. Crashlytics/Android vitals đều có báo cáo riêng; đảm bảo mapping upload/keep artifacts phù hợp, không giả một stack “a.b.c” là root cause.

## 14. iOS: crash sau migration, memory pressure và deferred background work

### 14.1. Khi bản mới đọc dữ liệu cũ

IOS-43 có thể chạy tốt khi clean install nhưng crash khi mở một ghi chú DB-3 tạo bằng IOS-42. Cần test local migration **trên bản dữ liệu synthetic cũ**: versioned schema, optional fields, Data Protection/File Protection khi locked, WAL/recovery và pending outbox, không chỉ test startup trống.

### 14.2. Swift: decoding resilient không thay migration

~~~swift
import Foundation

struct NoteRecord: Decodable {
    let id: String
    let title: String
    let attachmentCount: Int

    enum CodingKeys: String, CodingKey {
        case id, title, attachmentCount
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        title = try c.decode(String.self, forKey: .title)
        attachmentCount =
            try c.decodeIfPresent(Int.self, forKey: .attachmentCount) ?? 0
    }
}
~~~

Mẫu này minh họa **giá trị mặc định có chủ ý** khi field mới thiếu; không phải mọi missing field đều có thể default thành 0 (với dữ liệu tài chính/y tế/permission, điều đó có thể sai). SQLite/Core Data migration còn cần cập nhật schema và tests; Decodable không sửa DB cũ.

### 14.3. Jetsam không đồng nghĩa exception

iOS có thể terminate app do memory pressure mà không có Swift fatalError. Cần xem jetsam report/resource metrics và đánh giá việc khôi phục nháp sau cold start. Nếu chỉ đợi một callback “app sẽ bị kill”, dữ liệu chưa commit có thể mất. Dùng persistence tại action commit và bounded caches; không ỷ lại memory warning luôn đến trước.

### 14.4. Watchdog/hang và tác vụ nền

App khởi động quá lâu, block main thread hoặc không hoàn tất điều kiện OS có thể bị watchdog. BGTaskScheduler không đảm bảo đến giờ chạy; background URLSession cần design upload từ file cho trường hợp transfer tiếp tục sau app exit. Nếu fix crash bằng tắt toàn bộ task nền, kiểm ngay offline sync và data retention để tránh hậu quả mới.

### 14.5. dSYM, TestFlight và release archive

Retain Xcode archive cho IOS-42 và IOS-43; dSYM UUID phải khớp binary. TestFlight crash trên beta có thể xuất hiện trong Xcode và Crashlytics theo reporting settings, nhưng không tự chứng minh App Store production đã được kiểm duyệt hoặc người dùng thực đã nhận update.

### 14.6. iOS không thể “sửa ứng dụng đã cài” bằng cách pause phased release

Pause chỉ hạn chế **automatic update progression**, không hạ phiên bản IOS-43 đã cài về IOS-42. Nếu cần sửa logic, dùng server mitigation hoặc nộp **IOS-44** theo quy trình Apple. Không quảng cáo “rollback phiên bản iOS cho tất cả user bằng một nút”.

## 15. Đồng bộ offline và data integrity là regression critical

### 15.1. Ma trận trạng thái cần kết hợp

| Biến | Trạng thái có nguy cơ |
|---|---|
| Account | A active / A logout / B login / expired token. |
| Network | Online / offline / timeout after server commit / 429. |
| Process | Foreground / background / recreation / killed / restarted. |
| DB | DB-3 old / DB-4 migrated / disk full / partial file. |
| Operation | Pending / leased / server committed / ACK lost / duplicate retry. |
| Permission | Camera denied / limited Photos / location revoked. |

Không test mọi tổ hợp Cartesian khi số quá lớn; chọn pairwise cho coverage thông thường và **sequence-based tests** bắt buộc cho các rủi ro nghiêm trọng như `A sync → A logout → B login → A late response`.

### 15.2. Invariant trước test case

1. Note đã commit local phải còn khi app bị kill/restart nếu policy lưu trữ nói vậy.
2. Row/event của A không được xuất hiện hoặc được ghi dưới owner B.
3. Server operation `OP-301` chỉ tạo một logical note khi duplicate retries.
4. Client không xóa outbox row trước server durable ACK.
5. Camera/location denied không làm mất text draft đã lưu.
6. Upgrade DB-3→DB-4 không phá note/attachment permissions.
7. Xóa tài khoản/consent revoke thực hiện đúng data lifecycle, không bị hotfix bỏ qua.

### 15.3. Atomic migration và downgrade realities

SQLite/Core Data migration nên có backup/test plan, kiểm tài nguyên tối thiểu/transaction và ứng xử khi thiếu dung lượng. Với dữ liệu local đã nâng lên DB-4, **không giả downgrade IOS-43 về IOS-42 có thể mở DB-4**. Hãy thiết kế migration forward-compatible hoặc khôi phục qua phiên bản mới, chứ không phụ thuộc OS store downgrade.

### 15.4. Vì sao sửa crash bằng “xóa DB khi mở app lỗi” là sai

Xóa database có thể làm giảm crash rate ngay nhưng mất bản nháp offline chưa sync; đó là **thay một lỗi bằng một lỗi nghiêm trọng hơn**. Chỉ làm data reset khi có quy trình user-consented, recovery/backup, đánh giá pháp lý/privacy và bằng chứng không còn cách sửa; không tự wipe im lặng.

### 15.5. Báo cáo kết quả regression

Mỗi invariant có test ID, fixture, version trước/sau, network/OS conditions, expected/observed, log/screenshot sanitized. Unit test positive không thay process death; fake API không thay server unique constraint; một screenshot UI không chứng minh DB bền. Đánh dấu `PASS` chỉ khi test thực đã chạy và bằng chứng phù hợp.

## 16. Kiến trúc kiểm thử hồi quy theo lớp

### 16.1. Từ bug tới test có trách nhiệm lâu dài

Mỗi lỗi tái hiện được nên tạo ít nhất một **regression test đỏ trên phiên bản lỗi, xanh trên phiên bản sửa** (nếu hạ tầng cho phép). Đừng chỉ thêm smoke test khởi động app. Phải test **invariant** mà root cause đã vi phạm, đồng thời test các chức năng phụ thuộc: session, local DB, outbox, UI, backend auth, purchase/notifications và system permissions theo phạm vi thay đổi.

~~~mermaid
flowchart TD
  ROOT[Root cause and invariant] --> UNIT[Unit: policy, validation, session state]
  UNIT --> COMPONENT[Component: repository, async dispatcher, DB]
  COMPONENT --> CONTRACT[Contract: client API vs server schema/auth]
  CONTRACT --> INTEGRATION[Integration: DB migration, outbox, backend sandbox]
  INTEGRATION --> INSTRUMENT[Android instrumentation / XCTest-XCUITest]
  INSTRUMENT --> REAL[Real devices, OS lifecycle, network / permissions]
  REAL --> RELEASE[Release candidate canary + production monitoring]
~~~

### 16.2. Mỗi lớp có một giới hạn

| Lớp | Có thể chứng minh | Không thể thay thế |
|---|---|---|
| Unit | Owner guard, retry/backoff, clock logic, input validation. | DB durability, network real và OS termination. |
| Component | Repository state flows, concurrency under fake server. | Full device lifecycle, app signing. |
| DB migration | DB-3→DB-4 preserve data, atomic transaction, size cases. | App UI/permissions/update store behavior. |
| Contract | Old client parses new server, auth scope, errors, HTTP versions. | StoreKit/Billing/OS edge cases thực. |
| Instrumentation/XCUITest | Navigation, session switch, permission flows và UI. | Mọi model/RAM/real production services. |
| Real-device fault tests | Kill/background/offline/low storage/thermal. | Tất cả người dùng, vendor reports. |
| Canary monitoring | Behavior dưới distribution cohort thật, từ metrics được phép. | Root-cause proof nếu thiếu controls/sample. |

### 16.3. Bảng bằng chứng cho một bug

~~~text
BUG-101 closure evidence (template; replace only after test execution):
  Reproduction on AND-42: <observed before fix>
  Same scripted flow on AND-43: <observed after fix>
  Reproduction on IOS-42: <observed before fix>
  Same flow on IOS-43: <observed after fix>
  API-43 tenant auth contract: NOT TESTED
  DB-3 -> DB-4 migration and pending note: NOT TESTED
  Real device background/process death: NOT TESTED
  Production canary after release: NOT TESTED
~~~

Một biểu mẫu chưa chạy không được diễn giải là bằng chứng thật. Trong release report thực, mọi trạng thái PASS/FAIL phải đến từ test record và build/OS phù hợp.

### 16.4. Không chỉ test màn gây lỗi

Thay shared session repository có thể ảnh hưởng **login/logout, account deletion, refresh token, background sync, deep link, push notifications, widget và app extension**. Dùng impact map từ dependency graph và product journeys để chọn regression scope; không chạy full E2E hàng giờ một cách mù nếu rủi ro tập trung, nhưng không bỏ các invariants cross-account.

### 16.5. Test policy phải có oracle, không chỉ không crash

Ví dụ `assertDoesNotThrow` khi B mở Notes không chứng minh không có note A. Oracle cần kiểm **list IDs thuộc B**, database owner fields, server authorization và absence of A's note/attachment. Với data corruption, ngăn crash bằng try/catch có thể che lỗi; test phải assert dữ liệu vẫn đúng.

## 17. Ma trận hồi quy theo risk, pairwise và chuỗi hành động

### 17.1. Tổ hợp nổ theo cấp số nhân

Giả sử 3 state network × 4 lifecycle state × 3 account state × 2 DB schema × 2 device types = **144 combinations**. Thử toàn bộ có thể lãng phí; dùng **risk-based pairwise** cho coverage rộng, cộng **targeted sequences** cho các lỗi race/corruption, vì pairwise không đảm bảo bao trùm thứ tự `logout → late callback`.

\[
3\times4\times3\times2\times2=\boxed{144\ \text{tổ hợp}}.
\]

### 17.2. Các case sequence không được lược bỏ

| Chuỗi | Rủi ro cần chặn |
|---|---|
| A sync → network slow → logout A → login B → callback A returns | Cross-account leakage. |
| Local note commit → process kill → app restart → sync | Mất ghi chú. |
| Server commit OP-301 → response lost → retry | Duplicate note. |
| DB-3 note with photo → install AND-43/IOS-43 → DB-4 migration | Crash/data corruption. |
| Camera denied → note text save → grant camera later | Permission fallback + retained draft. |
| Login expired token → Worker wakes → refresh auth | Retry storm/cross-account attribution. |
| iOS file protection locked → background upload postponed → unlock | Safe rescheduling. |
| Android RAM pressure → process death → restore account-scoped queue | Durable state. |

### 17.3. Lập ma trận version/OS/backend

| Client | Server | Data migration | Yêu cầu |
|---|---|---|---|
| AND-42 | API-43 | DB-3 | Old app không bị phá khi server nâng. |
| AND-43 | API-42 | DB-3→DB-4 | Nếu rollout server chưa đồng bộ, fail gracefully hoặc giữ compatible. |
| AND-43 | API-43 | DB-3→DB-4 | Đường chính sau update. |
| IOS-42 | API-43 | DB-3 | Backward compatibility cho user chưa update. |
| IOS-43 | API-43 | DB-3→DB-4 | Chạy update install, background/locked state. |
| IOS-43 | API-42 | DB-4 | Test nếu architecture cho phép; nếu không, document server-first rollout. |

Không bắt test configuration **không thể xảy ra** trong thiết kế được enforce, nhưng cần bằng chứng tại sao không thể (min-version contract, deployment ordering); không xóa case chỉ vì nó khó test.

### 17.4. Accessibility, locale và dữ liệu cũ

Hotfix tài khoản có thể phá screen reader label/login form, keyboard navigation, right-to-left, font scaling hoặc numeric date parsing. Chọn một vài journeys quan trọng dưới dynamic type/large font, screen reader, vi/en locale, 12/24-hour time settings, timezone DST nếu liên quan. Một crash trên iOS cũ có thể chỉ có khi decode dữ liệu title chứa combining marks; fixtures cần Unicode, empty/null và large attachments.

### 17.5. Regression test cần kiểm cả security và privacy

Thử staff A gọi API của tenant B phải bị server deny. Kiểm log/error không trả note text hoặc token, không có debugging bypass. Khi user request delete account, outbox pending phải tuân data deletion policy. Nếu sửa race mà phát sinh leak PII trong logs, release vẫn **NO-GO**.

## 18. Ví dụ kiểm tự động: Kotlin/JUnit, Swift/XCTest và test DB

### 18.1. Kotlin/JUnit: response muộn không qua guard

~~~kotlin
import org.junit.Assert.*
import org.junit.Test

data class AccountScope(val user: String, val tenant: String, val generation: Long)

fun mayMutateVisibleState(
    request: AccountScope,
    current: AccountScope?
): Boolean = current != null && request == current

class LateCallbackRegressionTest {
    @Test fun neverApplyAResultToBState() {
        val a = AccountScope("A", "TENANT-A", 10)
        val b = AccountScope("B", "TENANT-B", 11)
        assertFalse(mayMutateVisibleState(a, b))
        assertTrue(mayMutateVisibleState(b, b))
        assertFalse(mayMutateVisibleState(a, null))
    }
}
~~~

Hàm pure kiểm **logic guard**, không kiểm thực response cancellation/DB/network. Có thể inject fake dispatcher để schedule events và assert view state sau khi `lateResponseA` được deliver. Từ đó mở rộng instrumentation test với WorkManager/background.

### 18.2. Swift/XCTest: account snapshot và gen tăng

~~~swift
import XCTest

struct Snapshot: Equatable {
    let user: String
    let tenant: String
    let generation: UInt64
}

func safeToApply(_ from: Snapshot, current: Snapshot?) -> Bool {
    guard let current else { return false }
    return from == current
}

final class SessionGenerationTests: XCTestCase {
    func testOldResponseIsNotAppliedAfterNewLogin() {
        let old = Snapshot(user: "A", tenant: "TENANT-A", generation: 7)
        let new = Snapshot(user: "B", tenant: "TENANT-B", generation: 8)
        XCTAssertFalse(safeToApply(old, current: new))
        XCTAssertTrue(safeToApply(new, current: new))
    }

    func testSameUserReLoginStillInvalidatesOldGeneration() {
        let old = Snapshot(user: "A", tenant: "TENANT-A", generation: 7)
        let newer = Snapshot(user: "A", tenant: "TENANT-A", generation: 9)
        XCTAssertFalse(safeToApply(old, current: newer))
    }
}
~~~

Mẫu Swift chưa được biên dịch trong bài. Nếu generation counter reset khi process chết, không được giả unique across restarts; thiết kế token/session IDs phù hợp và persisted auth context.

### 18.3. Migration test theo before/after record digest

~~~text
Preparation:
  Populate DB-3 with 100 synthetic notes:
    20 offline pending
    15 with photo attachments
    5 containing Unicode and empty optional fields

Test:
  Install AND-42/IOS-42, commit all records
  Upgrade in place to AND-43/IOS-43 (no app data wipe)
  Open notes and resume pending sync after network returns

Expected:
  Correct owner/tenant for every record
  All 100 notes still logically present
  20 pending operations retain stable operation IDs
  Attachments still accessible when permission allows
  No unauthorized migration of A records into B
~~~

Kết quả “100 records” là fixture/hypothesis; actual test phải kiểm bằng DB query+UI, không chỉ đếm số row nếu one-to-many attachments hoặc soft-delete. Nếu migration chuyển schema làm thay đổi row representation, so **logical record equivalence**, không so byte-for-byte file toàn DB.

### 18.4. Backend contract test cùng client cũ

~~~text
Given API-43 and a request serialized exactly like AND-42:
  - accepts supported old schema
  - validates tenant scope from auth context
  - preserves idempotency key OP-301
  - responds in shape old client can parse
  - returns documented error for unsupported commands

Given AND-43 and API-42 during permitted overlap:
  - new optional field omitted or ignored safely
  - feature flag disabled until backend supports it
  - no data corruption or infinite retry loop
~~~

Không viết “contract PASS” chỉ vì backend OpenAPI schema compiles. Dùng thực serialized fixtures đã có trong client shipping version, test against real server sandbox + auth and DB.

### 18.5. Test memory/ANR cần thật

Unit tests không quan sát Android ANR từ hệ điều hành hay iOS jetsam một cách đáng tin. Chạy trên RAM tier/device phù hợp với backlog, network shaping, process death, locked state; dùng profiler/traces, đồng thời kiểm data persistence và responsive UI. Không dùng test crash cố ý trong build production khi chưa có policy/sandbox, không gửi synthetic crash tới project analytics của khách hàng.

## 19. Backend compatibility, DB migration và cập nhật app không đồng thời

### 19.1. Mặc định có nhiều client versions online

Ngay cả khi cửa hàng phê duyệt AND-43/IOS-43, một phần người dùng vẫn dùng AND-42/IOS-42 vì auto-update tắt, storage yếu, region/device không tương thích hoặc đơn giản chưa mở app. Backend mới phải tính **minimum supported clients** và có chính sách deprecation rõ, không xoá field API lập tức sau khi release client mới.

### 19.2. Expand–migrate–contract

1. **Expand:** server hỗ trợ cả field/endpoint cũ và mới, thêm DB field nullable hoặc versioned.
2. **Migrate:** phát app hỗ trợ schema mới, chạy migration cục bộ, track adoption/compatibility.
3. **Contract:** chỉ loại đường cũ khi có bằng chứng client cũ được hỗ trợ/đã được deprecate theo policy, truyền thông và pháp lý; tuyệt đối không xoá dữ liệu user bị bỏ lại.

### 19.3. API compatibility không chỉ JSON schema

Thay HTTP 200 thành 204, đổi error 401/403, thay pagination order, TTL token, timeout, retry semantics hoặc idempotency key có thể phá clients cũ dù JSON fields không đổi. Test network/no-network và auth expiry với các build shipping. Nếu version cũ tự retry 409 liên tục do contract mới, có thể tạo server overload.

### 19.4. DB migration có thể irreversible

Sau khi IOS-43/AND-43 nâng DB-3→DB-4, OS/store không bảo đảm downgrade binary. Với migration irreversible, cần rollback bằng **forward hotfix tương thích DB-4**, không ghi runbook “install lại bản cũ” trên máy user chứa dữ liệu offline. Nếu forced reinstall làm mất local outbox, không được coi là fix an toàn.

### 19.5. Data repair cần kế hoạch riêng

Nếu bug đã tạo duplicate notes hoặc lộ data, cleanup server cần xác định owner/tenant từ trusted audit fields và có backup/dry-run/authorization; tránh script xóa theo `note_id` mà chưa biết nó thuộc ai. Privacy/legal approval và user notification khi áp dụng. Không suy “đã deploy API-43” có nghĩa dữ liệu cũ tự sửa.

## 20. Build/release artifacts: chứng minh bản sửa nào được phân phối

### 20.1. Một release manifest ngắn gọn

~~~yaml
app: APP-101
releaseCandidate: RC-43
android:
  buildLabel: AND-43
  versionCode: PLACEHOLDER
  applicationId: com.example.fieldnotes
  signing: approved-store-signing
  mappingFile: retained-per-build
ios:
  buildLabel: IOS-43
  bundleId: com.example.fieldnotes
  buildNumber: PLACEHOLDER
  archiveAndDsym: retained-matching-uuid
server:
  version: API-43
  backwardsCompatibleWith: [AND-42, IOS-42]
regression:
  bug: BUG-101
  tests: [REG-LOGIN-01, REG-SYNC-02, REG-MIGRATION-03]
  verdict: NOT_TESTED
rollout:
  phase: NOT_STARTED
owner: release-manager
~~~

Đây chỉ là mẫu trong bài, không tạo file mới hay cấp signing credentials. Phân biệt mã nội bộ `AND-43` với versionCode thật phải tăng và build được upload lên Play; iOS dùng version/build metadata tương ứng. Một artifact đã được code review không tự đồng nghĩa AAB/IPA đang live.

### 20.2. Traceability: bug ↔ commit ↔ build ↔ store ↔ metrics

Liên kết issue BUG-101 tới commits, PR review, tests, build hash/artifact, Android versionCode, iOS CFBundleVersion/build UUID, release track/phased stage, API deploy và post-release metrics. Nếu Crashlytics báo một lỗi trên AND-42 sau AND-43 được phát, cần biết đó có phải **user trên bản cũ** chứ không tự gọi hotfix failed.

### 20.3. Reproducibility và symbols

CI giữ artifacts, mapping/R8/NDK symbols, iOS archive/dSYM, dependency lockfiles/SBOM nếu có, changelog và migration scripts. Không ghi keystore private password hoặc App Store Connect API private key trong release manifest. Signing certificates/keys phải quản trong secret infrastructure, quyền hạn tách biệt.

### 20.4. Metadata và kiểm duyệt vẫn áp dụng

Google Play/Apple App Store có release process, review/rules hiện hành; hotfix khẩn không đồng nghĩa auto bypass. Có thể yêu cầu expedited review của Apple khi trường hợp đủ điều kiện và được Apple chấp thuận, nhưng không được hứa chắc hoặc bỏ qua guideline. Release notes trung thực về fix, không công khai dữ liệu người dùng hoặc chi tiết security exploit có thể gây hại.

## 21. Google Play staged rollout: mở rộng từng bước và dừng đúng nghĩa

### 21.1. Staged rollout áp dụng cho **update**, không phải first publish

Theo [Google Play Console Help — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149), staged rollout cho phép phát **bản cập nhật** trên production/testing tracks đến một tỷ lệ người dùng được chọn, sau đó tăng dần. Không dùng cơ chế này để mô tả lần công bố ứng dụng đầu tiên. Việc phát đến tập user đủ điều kiện có thể mất thời gian; **percentage cấu hình không đồng nghĩa đúng từng ấy người đã cài ngay**.

### 21.2. Ví dụ rollout nội bộ AND-43

| Bước | Rollout target giả định | Cần kiểm trước tăng |
|---|---:|---|
| Wave 1 | 5% | Crash/ANR device cohort, auth, note persistence, không leak, API. |
| Wave 2 | 20% | Có đủ exposure/session, không tăng retry/load, support. |
| Wave 3 | 50% | Regression guardrails các OS/RAM tiers, revenue và sync backlog. |
| Wave 4 | 100% | Chỉ khi các gate vẫn đạt và user/DB compatibility ổn. |

Đây là **kế hoạch ví dụ của nhóm** chứ không phải lịch phần trăm bắt buộc Google Play. Khi các issue P0 như cross-tenant leak được xác nhận, không chờ wave 2 hoặc 24 giờ để có đủ mẫu mới bảo vệ dữ liệu; stop/mitigate ngay.

### 21.3. Halt rollout **không thu hồi bản đã cài**

Google Play xác nhận user đã nhận bản trong staged rollout **tiếp tục giữ phiên bản đó** khi rollout bị halt. Các đối tượng đã được chọn vẫn có thể là cùng nhóm khi resume, theo cơ chế Play. Vì vậy `Halt rollout` là **ngăn phân phối thêm**, không phải cách downgrade AND-43 về AND-42 cho người đã update. Nếu cần sửa binary, tạo/phát hành **bản mới đã sửa** theo quy trình; nếu backend mitigation có thể cứu nhóm hiện tại, làm ngay.

### 21.4. Kiểm xác suất theo cohort

Staged rollout chọn users theo cơ chế Play; không tự giả chọn đúng 5% của một thiết bị cụ thể. Nếu lỗi chỉ trên `DEVICE-Z` và device đó có quá ít users trong Wave 1, crash-free toàn cohort có thể chưa thấy gì. Dùng filters device model/Android version, build version, network và reliability metrics; đừng suy 0 crashes = 0% risk với mẫu quá nhỏ.

### 21.5. Những người đã ở version mới và version cũ cần được hỗ trợ

Nếu AND-43 lỗi, user ở AND-43 cần đường khôi phục/hotfix, còn user AND-42 chưa update vẫn cần backend compatible. App Store listing/marketing copy không nên hứa capability AND-43 cho 100% users khi rollout chỉ 5% và feature không có ở build cũ; Google khuyến nghị cân nhắc store listing sau rollout 100% nếu nội dung listing phải đổi.

### 21.6. Không dựa vào dashboard một nguồn

Kiểm Android vitals + Crashlytics nếu được triển khai + backend + support + data integrity. Android vitals có độ trễ, còn Crashlytics có sample/opt-in limitations; nếu mới 5 phút hoặc 30 users đã update, không đủ để tuyên bố “đã an toàn”. Product owner cần xác định min exposure/time window cho từng gate, và guardrail P0 không cần đợi đủ statistical power.

## 22. Apple phased release: lịch 7 ngày, pause và quyền tải thủ công

### 22.1. Cơ chế Apple là lịch tự động cập nhật

Theo [Apple — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases), phased release dành cho **version update**, phát dần đến users đủ điều kiện bật **automatic updates**. Bản mới **vẫn có thể được tải thủ công từ App Store bất kỳ lúc nào**, nên giới hạn phase không đảm bảo binary chỉ tới đúng tỷ lệ tất cả người dùng.

### 22.2. Bảng lịch Apple công bố

| Ngày của phased release | Tỷ lệ automatic-update users (lũy tiến theo kế hoạch Apple) |
|---|---:|
| Ngày 1 | **1%** |
| Ngày 2 | **2%** |
| Ngày 3 | **5%** |
| Ngày 4 | **10%** |
| Ngày 5 | **20%** |
| Ngày 6 | **50%** |
| Ngày 7 | **100%** |

Không cộng 1+2+5+10+20+50+100 thành **188% user**: đây là các **mức tỷ lệ của từng ngày theo lịch phát hành**, không phải các nhóm độc lập cộng dồn. Nếu app có 10.000 eligible users auto-update (giả định để tính), mức 5% ở ngày 3 tương ứng **khoảng 500 eligible users trong kế hoạch**, không chứng minh đúng 500 thiết bị đã cài/app đã chạy hoặc không có lượt tải thủ công.

### 22.3. Pause tối đa 30 ngày cộng dồn

Apple hiện cho **pause phased release tối đa tổng 30 ngày**, không giới hạn số lần pause nhưng tổng ngày pause không vượt 30. Ví dụ pause 10 ngày rồi resume, còn **20 ngày** pause trong cùng phased release. Resume tiếp tục ở mức ngày đã dừng theo Apple, không quay về ngày 1. Không lẫn ngày calendar release và ngày phase active khi tính exposure.

### 22.4. Pause **không rollback người đã cập nhật**

Nếu iOS build IOS-43 gây crash, pause chỉ ngăn **mở rộng automatic updates**. Users đã cài IOS-43 vẫn ở đó; users khác có thể tải thủ công phiên bản mới. Apple không cung cấp “force downgrade tất cả iPhones” qua phased release. Dùng mitigation backend an toàn hoặc tạo **IOS-44** được review và release theo quy trình; không hứa hotfix tới máy người dùng ngay lập tức.

### 22.5. Thông tin build/version và manual downloads

Khi đọc crash trends IOS-43, phải tính cả **manual updaters** ngoài lịch auto-update và những users cũ IOS-42 chưa cập nhật. Nếu một số người đã cài IOS-43 trước ngày phase đạt 100%, mẫu distribution thực có thể khác target 1/2/5/10/...; dùng active devices theo version/OS và telemetry được phép, không lấy % phase làm số người dùng hoàn chỉnh.

### 22.6. Khi ứng dụng bị gỡ bán hoặc rollout bị gián đoạn đặc biệt

Apple nêu nếu app bị **removed from sale** (kể cả một số nguyên nhân membership), phased release dừng và không còn dùng được cho version đó; khi reinstated, có thể đến mọi users ngay. Không sử dụng “gỡ khỏi sale” như nút pause thay thế, vì hành vi này có hệ quả phân phối khác. Đọc chính sách Apple trước quyết định khẩn.

## 23. Rollback là một họ biện pháp, không phải một nút

### 23.1. Bốn mục tiêu rollback khác nhau

| Mục tiêu | Hành động có thể thực hiện | Giới hạn |
|---|---|---|
| Ngăn **người mới** nhận binary lỗi | Halt Google staged rollout / Pause Apple phased release. | Không thay bản đã cài. |
| Giảm tác hại của feature mới | Backend flag OFF, reject unsafe API, rate-limit. | Có độ trễ config/offline và phụ thuộc old apps. |
| Sửa binary đã nằm trên devices | Phát **forward hotfix** version mới qua store. | Review/adoption, ký đúng, DB compatibility. |
| Phục hồi dữ liệu đã bị ảnh hưởng | Data repair, restore backup theo owner/legal process. | Không được xóa mù, cần audit và user communication. |

### 23.2. Server rollback phải cân nhắc old/new client đồng thời

API-43 có thể hỗ trợ cả AND-42 và AND-43; nếu roll back server API-42, có thể AND-43 đã dùng field mới và thất bại. Cần compatibility check **A-OLD/S-NEW**, **A-NEW/S-OLD** trước khi chọn. Server-side rollback có thể nhanh hơn binary rollback nhưng không phải luôn an toàn.

### 23.3. Feature flag OFF không xóa pending data

`FLAG-SYNC-V2=false` chỉ ngăn đường sync mới. Nếu client đã ghi 200 pending events vào local DB-4, không nên xóa chúng để app “hết báo backlog”. Chuyển sang safe sync path, block operation ở server có thông báo, hoặc chờ forward fix giữ idempotency keys. Queue cần owner/tenant partition, không gửi A dưới B.

### 23.4. Khi nào phải đóng băng rollout?

**Ngay** khi có data leak, silent data corruption, payment/entitlement wrong, crash startup cohort lớn hoặc risk an toàn người dùng; không chờ báo cáo daily đủ mẫu. Với ANR tăng nhẹ ở một model, có thể giữ cohort, điều tra, đo theo device-specific gate, nhưng phải có owner/time limit và stop condition.

### 23.5. Runbook tối thiểu

~~~text
INC-101 mitigation decision (educational fixture)
Trigger: confirmed cross-tenant write/read
Immediate action: stop expansion of affected mobile rollout
Server: enforce tenant authorization, freeze unsafe sync endpoint
Data: preserve sanitized evidence; verify and repair affected records
Users already on build: provide safe fallback, monitor errors
Mobile fix: AND-43 / IOS-43 with session generation and DB checks
Regression: login A->B race, offline/outbox/old-server compatibility
Re-enable: owner authorization + QA + privacy/signing/go-no-go
Closure: post-rollout evidence, not merely a dashboard issue closed
~~~

Không sao chép lệnh vận hành này vào hệ thống thật mà chưa có rollback owner, impact assessment và quyền thực thi. Dừng rollout để bảo vệ dữ liệu có thể kéo dài thời gian cập nhật; giao tiếp rõ cho support/clients.

## 24. Cổng GO/NO-GO và đánh giá rủi ro trước khi mở rộng

### 24.1. Release readiness phải có bảng quyết định

| Gate | Điều kiện PASS | Không PASS khi |
|---|---|---|
| **G1 — Root cause** | Có giả thuyết đã kiểm hoặc phạm vi fix có justification rõ. | Chỉ “đổi timeout” mà không hiểu data leak. |
| **G2 — Security/privacy** | Không cross-tenant access, auth/consent đúng, logs sanitized. | Bất kỳ leak hoặc thu thập trái chính sách. |
| **G3 — Regression** | Targeted bug scenario + affected journeys đã thử. | Chỉ build được hoặc unit tests pass giả. |
| **G4 — Offline/data** | DB migrations, pending outbox, idempotency, recovery pass. | Wipe local DB/duplicate notes. |
| **G5 — Server compatibility** | Clients cũ và mới hoạt động với API deploy plan. | API-43 phá AND-42/IOS-42. |
| **G6 — Artifacts** | Signed/versioned build, mapping/dSYM archived, store track đúng. | dSYM sai, versionCode không tăng, bản khác PR. |
| **G7 — Observability** | Có metrics/alerts theo build/cohort, sample/lag đã định. | Không thể đo hoặc chỉ nhìn một crash counter. |
| **G8 — Recovery** | Halt/pause, feature flag, on-call, data repair có owner. | Không có cách giảm tác hại cho users đã update. |
| **G9 — External review** | Play/App Store workflow/status đúng, metadata và disclosures chuẩn. | Chưa được review/approved nhưng tuyên bố live. |

### 24.2. Ví dụ rate và so sánh cùng mẫu số

Giả định **baseline** trên AND-42 gồm 20.000 daily active users theo một phép đo user-perceived tương thích, 80 users có crash: **0,4%**. Canary AND-43 gồm 2.000 daily active users, 30 users có crash: **1,5%**.

\[
r_{\text{baseline}}=\frac{80}{20\,000}\times100\%=\boxed{0{,}4\%},
\quad
r_{\text{canary}}=\frac{30}{2\,000}\times100\%=\boxed{1{,}5\%}.
\]

\[
\Delta_{\text{absolute}}=1{,}5-0{,}4=\boxed{1{,}1\ \text{điểm phần trăm}},
\quad
\text{RateRatio}=\frac{1{,}5}{0{,}4}=\boxed{3{,}75}.
\]

Đây là số giả, không phải thống kê nhân quả. Hai cohort có thể khác model, OS, thời gian, usage, country và reporting latency; cần stratification/control và kết quả đủ ổn định. Dù không đủ significance statistical, **rủi ro security/data corruption P0 vẫn là NO-GO ngay**.

### 24.3. Khi nào không đủ mẫu?

“0 crash trên 50 eligible users trong 10 phút” không chứng minh tỷ lệ crash 0 thật; sample nhỏ và nhiều người chưa dùng flow gây lỗi. Thiết kế gate nội bộ cần **minimum active exposures, event count, monitoring duration, service latency, confidence method** phù hợp. Không tự dùng một p-value giả; khi thiếu dữ liệu ghi **INCONCLUSIVE** và không tự mở 100%.

### 24.4. Device cohort threshold có thể bị che ở overall

Nếu model Z có 9 user bị crash trên 100 users hoạt động = **9%** (vượt ngưỡng per-device 8% của Play), tổng app có thể vẫn dưới 1,09%. Dùng breakout model/API/RAM/region/version. Một fix có thể tốt trên Pixel nhưng gây crash trên OEM khác, vì vậy GO cần ít nhất test/monitor nhóm rủi ro đã biết.

### 24.5. Kết quả hợp lệ khác “tất cả tests đều green”

**PASS** khi evidence quan sát được đúng build. **FAIL** khi oracle vi phạm. **BLOCKED** khi không có device/legal access/fixture. **INCONCLUSIVE** khi test sai scope/thiếu time window. **NOT TESTED** khi chưa chạy. Các gate critical FAIL/BLOCKED/NOT TESTED không được xử lý như pass chỉ vì team có deadline.

## 25. Sau deploy: kiểm bằng cùng cohort, đủ trễ và đủ điều kiện

### 25.1. Ba điều phải thấy sau rollout

1. **Distribution:** biết bao nhiêu thiết bị/user thật sự dùng AND-43/IOS-43, ở model/OS/region nào; không lấy rollout % làm adoption thực.
2. **Quality:** crash/ANR, sync data integrity, API errors, battery, app start, conversion/retention theo same denominator và time window.
3. **Recovery:** BUG-101 reprod no longer possible và không có lỗi mới trong account switching/DB migration/purchase/permissions.

~~~mermaid
flowchart LR
  RELEASE[Artifact AND-43 / IOS-43] --> DISTR[Store eligibility and real version adoption]
  DISTR --> METRIC[Stability + task/data integrity metrics]
  METRIC --> COMPARE[Compare with baseline and device/cohort controls]
  COMPARE --> VERIFY{Fix effective and no regression?}
  VERIFY -->|Yes| CLOSE[Verified close + prevention]
  VERIFY -->|No| STOP[Halt/pause/mitigate/forward fix]
  STOP --> COMPARE
~~~

### 25.2. Một cohort chưa đủ thời gian có thể giả an toàn

ANDROID staged 5% hôm nay, 100% ngày mai: chưa có đủ thời gian để thấy người dùng đưa app xuống nền, mở lại sau nhiều ngày, offline queue tích lũy hoặc hết subscription. Cần quan sát **từng rủi ro có latency tương ứng**. Ví dụ bug chỉ tái hiện sau background 24h không thể chứng minh hết bằng 30 phút theo dõi.

### 25.3. Theo dõi người chưa cập nhật

Nếu lỗi vẫn xuất hiện trên AND-42/IOS-42, đánh giá whether expected old-version residual, server mitigation coverage và risk. Incident có thể được “mitigated” cho mọi versions nếu backend chặn đường không an toàn; bug fix binary chỉ có trên bản mới vẫn cần rollout/adoption plan. Không đóng root-cause ticket dựa vào metrics toàn app bị pha loãng.

### 25.4. Metric windows và dữ liệu trễ

Android vitals, App Store Analytics, Crashlytics và custom telemetry có cadence/mẫu số khác. Cần ghi cửa sổ dữ liệu, lần dữ liệu được refresh, timezone, version cohort, opt-in/sample và bugs filtered. So đúng **user-perceived crashes per daily active user**, không so crash events với sessions. Nếu Crashlytics có “issue regression” khi reports từ old version xuất hiện muộn, đọc version report trước khi nói hotfix lỗi.

### 25.5. Đánh giá root-cause fix không chỉ bằng crash trend

BUG-101 về cross-tenant attribution có thể không crash, nên “0 crash” không có giá trị chứng minh fix. Đo **zero unauthorized cross-tenant writes**, test synthetic end-to-end, server audit và user feedback an toàn; logs chỉ lưu identifiers đã phân quyền/sanitized. Tương tự crash giảm sau khi tắt sync nhưng note vẫn chưa được upload là **mitigation có chi phí**, không phải hoàn tất.

### 25.6. Stop criteria đi trước GO

Ghi khi nào cần ngừng mở rộng: confirmed security/privacy issue bất kỳ; data loss/duplicate >0 theo policy; user-perceived crash/ANR vượt ngưỡng nội bộ hoặc Play; API 5xx/rate limit tăng; key task success giảm; mobile backward compatibility fail. Đảm bảo SRE/on-call có quyền dừng chính xác rollout/flag mà không cần sửa phần lớn app.

## 26. Giao tiếp incident, phản hồi người dùng và quản lý kỳ vọng

### 26.1. Đối tượng nhận thông tin

| Nhóm | Cần biết | Không nên nhận |
|---|---|---|
| Người dùng bị ảnh hưởng | Tác vụ nào lỗi, cách bảo vệ dữ liệu, workaround an toàn, bản cập nhật thật sự sẵn có. | Cam kết “đã sửa cho mọi người” khi rollout 5%. |
| Support | Issue ID, triệu chứng, cách phân loại build/OS, escalation, không xin OTP. | Secrets và toàn bộ customer DB. |
| Release team | Build IDs, flags/rollout status, gate, owner, ETA **nếu đã xác nhận**. | Giả định có thể force downgrade iOS/Android. |
| Security/legal | Evidence/impact scope và hành động remediation phù hợp. | Bản log thô không cần hoặc public ticket. |
| App Review/Play policy contact | Thông tin build/issue chính xác nếu cần submission/review. | Nội dung gây hiểu lầm hoặc credentials admin. |

### 26.2. Bản thông báo mẫu dành cho người dùng

> Một số phiên bản ứng dụng có thể gặp lỗi khi đồng bộ ghi chú sau khi chuyển tài khoản. Chúng tôi đã tạm giới hạn thao tác đồng bộ bị ảnh hưởng để bảo vệ dữ liệu và đang phát hành bản sửa qua kênh cập nhật chính thức. Trong thời gian này, vui lòng giữ các bản nháp trên thiết bị và không xóa dữ liệu ứng dụng nếu chưa có hướng dẫn khôi phục. Tình trạng khôi phục sẽ được xác nhận theo phiên bản ứng dụng và các dịch vụ liên quan.

Mẫu này **chỉ dùng khi các sự kiện thật khớp**: đã áp mitigation, đã xác minh có pending drafts và có kế hoạch update. Không gửi chung chung cho mọi sản phẩm. Với sự cố dữ liệu cá nhân, nội dung/thời hạn/kênh thông báo có thể chịu nghĩa vụ pháp lý cụ thể.

### 26.3. Release notes phải đúng trạng thái

“Đã sửa lỗi mất nháp offline” chỉ được viết khi build thực khắc phục, migration bảo toàn dữ liệu và QA pass; nếu fix chỉ giảm crash nhưng sync vẫn pending, phải nói chính xác. Store release notes không cần công khai chi tiết lỗ hổng khai thác, nhưng không che việc dữ liệu có thể bị ảnh hưởng khi luật/support yêu cầu thông báo.

### 26.4. Không gộp support ticket vào Crashlytics issue một cách mù

Một lỗi text input và một lỗi upload có thể cùng stack frame chung nhưng root cause khác. Khi gửi ticket cho QA, lưu reproduction steps và scoped evidence; không gửi customer private data vào public repo. Khi Crashlytics auto-reopens một regression, kiểm build/cohort trước khi mở incident mới hoặc đóng lại.

### 26.5. Thông báo “đóng lỗi” cần kênh và tiêu chí

Khi ghi `VERIFIED_CLOSED`, thông tin support cần nêu affected versions, build đã sửa, trạng thái phân phối, user vẫn ở bản cũ có workaround/khuyến nghị nào và cách báo nếu lỗi tái xuất. Không lấy giờ deploy làm thời điểm mọi người được phục hồi.

## 27. Postmortem và phòng tái phát: phần cuối của vòng lặp

### 27.1. Không chỉ hỏi ai viết dòng code lỗi

Một postmortem tốt phân tích **tín hiệu đầu tiên, thời gian phát hiện, root cause, impact scope, quyết định mitigation, test bị thiếu và thay đổi hệ thống**. Tránh quy lỗi cá nhân; mục tiêu tạo safeguards để tương lai không lặp lại cùng class bug.

### 27.2. Template sau incident

~~~text
INC-101 / BUG-101
Summary:
  Delayed account-A sync response mutated account-B visible cache.

Timeline (synthetic; do not label as real incident):
  08:00Z  Alert and support report received
  08:20Z  Triage assigns P0 and freezes rollout
  08:50Z  Reproduced in synthetic A->B test
  09:30Z  Backend/flag mitigation verified
  12:00Z  Guard and owner-scoped repository patch reviewed
  Next:   Regression and release gates, canary evidence

Root cause:
  Missing session generation check at async apply boundary.
Contributors:
  Slow network / late response, shared cache, no multi-account tests.
Detection gap:
  Metrics only reported crashes, not cross-tenant data checks.
Prevention:
  Deterministic race tests, server authz regression, ownership invariant,
  release checklist + redacted audit counters.
Unresolved:
  Old-version coverage, data repair, user/support communication.
~~~

Mốc giờ và tác động đều giả; không công bố timeline của APP-101 như một vụ việc có thật. Postmortem nên có link tới artifacts/ticket hợp lệ trong hệ thống nội bộ, không đưa secrets/PII vào tài liệu rộng quyền.

### 27.3. MTTR không phải một con số duy nhất

- **MTTD**: thời gian từ incident bắt đầu đến detection, nếu có mốc xảy ra đáng tin.
- **MTTA**: thời gian từ alert đến acknowledgment.
- **Time to mitigation**: từ incident/detection đến harm reduced.
- **Time to fix**: từ issue xác định đến code fix ready.
- **Time to user recovery**: khi users thực sự có khả năng sử dụng lại, phụ thuộc store adoption.
- **Time to verified close**: sau đủ evidence/hồi quy/coverage.

Phải ghi nguồn mốc UTC/timezone và không trộn “incident started” với “first telemetry received”. Một incident có thể mitigated trong 90 phút nhưng phải chờ nhiều ngày mới xác nhận mọi client versions được an toàn; không gọi 90 phút là time-to-full-recovery.

### 27.4. Prevention work phải có owner và test

Action items tốt: thêm race regression, server tenant authorization test, DB-3 upgrade fixture, release gating theo device cohort, mapping/dSYM archive, queue integrity monitor, privacy checklist. Action item “cẩn thận hơn” không đủ kiểm. Mỗi hành động cần owner, deadline nội bộ nếu có, evidence of completion và follow-up review.

### 27.5. Quy tắc reopen

Khi bug tái xuất trên AND-43/IOS-43 cùng root-cause signature, **reopen** hoặc liên kết incident mới tùy quy trình; không mute chỉ để dashboard xanh. Nếu report đến muộn từ AND-42 cũ, có thể là expected residual chứ không là regression của build mới; xem first seen/reporting delay và build fingerprint.

## 28. Bộ 48 ca kiểm thử hồi quy và hậu phát hành

**T01–T48 là các test cases thiết kế trong bài học, không phải kết quả đã chạy.** Trước khi ghi PASS cần thiết bị/build/OS, backend sandbox, dữ liệu giả, test script, oracle và observed evidence. Mọi ca giả lập sự cố phải ở môi trường test được phép, không crash cố ý trên production của người dùng.

### 28.1. T01–T12: triage, metrics và symbolication

| Mã | Tình huống độc lập | Oracle/bằng chứng |
|---|---|---|
| **T01** | AND-42 có 10 users tạo 100 crash reports trong ngày. | User-perceived rate cần số **unique affected users**, không lấy 100 crash events. |
| **T02** | AND-43 5% rollout có 0 crashes sau 3 phút và 12 active devices. | INCONCLUSIVE; sample và reporting lag chưa đủ. |
| **T03** | Android model Z đạt user-perceived crash rate 9% dù overall 0,3%. | Per-device threshold >8%; phải triage model riêng. |
| **T04** | Android ANR user-perceived 0,6% overall. | Cao hơn Play 0,47%; phân tích main thread traces. |
| **T05** | Crashlytics đã bật opt-in; crash-free metrics tăng đột biến khi nhiều users bỏ consent. | Không tự gọi “chất lượng cải thiện”; kiểm coverage bias. |
| **T06** | AND-42 R8 stack obfuscated, mapping file từ AND-43. | Sai build mapping; không tin symbolication. |
| **T07** | IOS-42 crash report, dSYM của IOS-43 cùng version string nhưng khác UUID. | Không thể suy match; dùng archive/dSYM UUID đúng. |
| **T08** | iOS app biến mất khi RAM thấp, Xcode Crashes organizer không có issue. | Kiểm jetsam/device reports và restore state, không kết luận “không lỗi”. |
| **T09** | Android app crash-free 99,9% nhưng ghi chú sync mất dữ liệu. | Data-integrity blocker vẫn P0/P1 tùy tác động. |
| **T10** | Alert tới 14:00; `occurred_at` trong crash là 09:00. | Timeline ghi incident 09:00, alert lag 5 giờ. |
| **T11** | API 5xx tăng trên AND-42 và IOS-42 sau deploy API-43. | Giả thuyết backend compatibility, không blame chỉ iOS/Android. |
| **T12** | Logs có raw user token/note text trong crash breadcrumbs. | Privacy blocker: sanitize/restrict/rotate và xử lý exposure. |

### 28.2. T13–T24: reproduction, root cause và fixes

| Mã | Tình huống độc lập | Oracle/bằng chứng |
|---|---|---|
| **T13** | Start sync A → logout → login B → deliver delayed callback A. | B không được thấy note/token A. |
| **T14** | Same-user logout/login A, generation đổi; callback từ session cũ. | Không mutate session mới nếu generation khác. |
| **T15** | Server API gọi bằng token B muốn đọc tenant A. | HTTP deny theo authz, không leak payload. |
| **T16** | Bật `FLAG-SYNC-V2=false` khi có 30 pending notes. | Notes không bị xóa, UI hiển thị pending và dùng safe fallback. |
| **T17** | Client timeout sau server commit `OP-301` rồi retry. | Server chỉ có một logical note, ACK idempotent. |
| **T18** | Android JSON parse/upload chặn main thread với 300 records. | Fix không ANR dưới lab conditions; traces/evidence. |
| **T19** | Camera permission denied, tạo text note rồi restart. | Note text persisted; không phụ thuộc camera. |
| **T20** | iOS IOS-42 mở note thiếu field mới `attachmentCount`. | Decoder/migration guard test; không default dữ liệu quan trọng vô điều kiện. |
| **T21** | Process killed trước DB commit. | Transaction rollback/defined behavior, không giả event đã bền. |
| **T22** | Process killed sau DB commit trước background work. | Draft/outbox tồn tại và recovery trigger hợp lệ. |
| **T23** | Fix guard drop stale UI response nhưng server đã ACK operation A. | A's outbox reconcile đúng, không mất record. |
| **T24** | Chỉ sửa timeout 10→30 giây, không có owner guard. | Race vẫn có thể xảy ra; root cause chưa giải quyết. |

### 28.3. T25–T36: regression, migration, version compatibility, release

| Mã | Tình huống độc lập | Oracle/bằng chứng |
|---|---|---|
| **T25** | DB-3 có 100 notes + 20 pending, upgrade AND-42→AND-43. | Tất cả logical notes/outbox IDs retained, owner đúng. |
| **T26** | DB-3→DB-4 thiếu dung lượng tại một write. | Atomic migration/fallback không xóa user data. |
| **T27** | API-43 nhận request theo schema của AND-42. | Compatible response/error semantics. |
| **T28** | IOS-43 gọi API-42 trong deployment overlap được cho phép. | Feature guard hoặc compatibility path an toàn. |
| **T29** | Xóa app/cài lại làm biến mất offline notes; QA đề xuất làm “rollback”. | NO-GO; dữ liệu local không được hy sinh vô cớ. |
| **T30** | AND-43 versionCode không cao hơn AND-42. | Không hợp lệ cho update path theo Play; sửa metadata. |
| **T31** | IOS-43 thiếu dSYM/archive tương ứng với binary. | Không đạt release debugging readiness. |
| **T32** | Android rollout 5%, người đã nhận AND-43, sau đó halt. | User đã nhận vẫn có AND-43. |
| **T33** | Apple phased release ngày 3 target 5%, nhưng user tải thủ công. | Manual updates không bị giới hạn bởi target. |
| **T34** | Apple phased release pause 10 ngày rồi 15 ngày. | 25/30 ngày pause đã dùng, còn 5. |
| **T35** | API rollback làm AND-43 không hiểu schema server cũ. | Không dùng rollback nếu contract matrix fail; forward fix/flag. |
| **T36** | Rollout 20% nhưng metadata quảng bá feature chỉ có AND-43 như tất cả đã có. | Không chính xác theo distribution; update listing theo availability. |

### 28.4. T37–T48: monitoring, privacy, close và reopen

| Mã | Tình huống độc lập | Oracle/bằng chứng |
|---|---|---|
| **T37** | Pre/post crash report rate dùng crash events ở tử số, DAU ở mẫu số. | Sai định nghĩa; thay unique affected users cho user-perceived. |
| **T38** | Baseline AND-42: 80/20.000, canary AND-43: 30/2.000. | 0,4% vs 1,5%; delta +1,1pp; ratio 3,75. |
| **T39** | Overall crash 0,3%, một model có 9/100 affected users. | Model 9% cần xem dù overall tốt. |
| **T40** | Fix data leak nhưng crash rate không thay đổi. | Không đủ để nói fix fail/pass; dùng privacy integrity oracle. |
| **T41** | Crash reported từ AND-42 sau khi AND-43 đã deployed. | Phân loại old-version residual, không tự gọi regression AND-43. |
| **T42** | Same crash signature xuất hiện trên AND-43 sau một thời gian. | Reopen/triage regression, không mute chỉ để đẹp dashboard. |
| **T43** | 5 test critical FAIL, team muốn tăng rollout từ 5%→100%. | NO-GO dù 95% noncritical pass. |
| **T44** | QA only clean-install IOS-43, không upgrade DB-3. | NOT TESTED migration path, không đóng iOS bug. |
| **T45** | Consent revoked nhưng diagnostic uploader tiếp tục gửi raw note text. | Privacy blocker, xóa theo policy và xử lý downstream. |
| **T46** | Backend mitigation giảm 500s nhưng note backlog vẫn không sync. | MITIGATED, chưa hoàn thành user recovery/root fix. |
| **T47** | Incident state “closed” trước khi release candidate được approved/live. | Sai trạng thái; còn gate phân phối/verification. |
| **T48** | Tất cả regression QA PASS, chưa có canary exposure/monitoring. | `REGRESSION_PASSED`, **chưa** `VERIFIED_CLOSED`. |

### 28.5. Evidence schema gợi ý

~~~text
test_id: T13
bug: BUG-101
platform: android / ios
build: AND-42 or IOS-42 (baseline); AND-43 or IOS-43 (candidate)
server: API-42 or API-43
db: DB-3 -> DB-4 if relevant
network: deliberately delayed response from account A
steps: A sync -> logout -> B login -> deliver A response
oracle: B state and server tenant DB contain no A content
observed: <fill only after running>
verdict: NOT TESTED
privacy: synthetic accounts/notes only
~~~

Không lấy việc **đã viết** 48 cases làm kết quả kiểm thử. Với T01/T10/T38 cần thống nhất metric definition, timezone và số người/phiên đã thu thập; không so data từ cohorts khác mà kết luận nguyên nhân.

## 29. Bài thực hành C1–C20: quyết định đóng lỗi, mở rollout và sửa hồi quy

### 29.1. Dữ kiện và phạm vi

Người học đóng vai release owner của **APP-101**, theo dõi **AND-42/IOS-42** đang phân phối, chuẩn bị **AND-43/IOS-43** và **API-43**. Ứng dụng có notes offline, camera/đính ảnh, multi-account tenants A/B, backend idempotency `OP-301`. Phải phân biệt Google Play staged rollout với Apple phased release. Mọi dữ kiện là **giả lập**; số liệu Play vitals trong bài có nguồn policy riêng còn các percentages/counts bài tập là do bài tự đặt.

**Quan trọng:** **C1–C20 độc lập**, mỗi ca reset build, users, metrics, server state, thời gian, permissions và review status; không cộng kết quả ca trước vào ca sau. Các con số về người dùng là giả định đúng định nghĩa “unique daily active users on device” **khi ca nói user-perceived**. Không điền kết quả “PASS” cho bài test không chạy.

### 29.2. Đề bài độc lập

| Ca | Dữ kiện riêng | Yêu cầu |
|---|---|---|
| **C1 — Crash rate** | Một ngày 10.000 active users theo Android vitals, có 120 users gặp ít nhất một user-perceived crash. | Tính rate; so overall threshold Google 1,09%. |
| **C2 — ANR rate** | Một ngày 8.000 active users, 48 users bị user-perceived ANR. | Tính rate; so overall threshold 0,47%. |
| **C3 — Per-device** | Model Z có 200 active users, 18 users bị user-perceived crash; overall app 0,2%. | Rate model và quyết định có triage không? |
| **C4 — Crash events vs users** | 50 crash reports do đúng 10 unique affected users tạo ra; có 2.000 active users. | Tính user-perceived crash rate theo giả định; có được dùng 50 làm tử số không? |
| **C5 — Baseline vs canary** | Baseline 80/20.000 users; canary 30/2.000 users. | Hai rates, chênh điểm %, ratio và giới hạn suy luận. |
| **C6 — Apple day 3** | iOS phased release ở ngày 3 = 5%; có 10.000 eligible automatic-update users, bỏ qua rounding và manual installs trong phép tính lý thuyết. | Target tương ứng bao nhiêu users? Có chứng minh đã cài đúng số đó không? |
| **C7 — Apple pause** | IOS-43 phased release pause 10 ngày, resume rồi pause thêm 7 ngày. | Tổng pause đã dùng/còn lại từ allowance 30 ngày? |
| **C8 — Apple manual** | iOS phased release ngày 1 mới target 1%, user chủ động vào App Store tải phiên bản mới. | User đó có thể nhận bản mới không; pause có downgrade người đã cài không? |
| **C9 — Google halt** | AND-43 staged rollout 5% đang hoạt động; 400 users đã cài bản mới; phát hiện crash nghiêm trọng và halt. | 400 users đã cài có về AND-42 không; hành động tiếp theo? |
| **C10 — Time to detect** | Lỗi bắt đầu 08:20 UTC, alert được nhận 09:05 UTC cùng ngày. | Time to detect bao nhiêu phút? |
| **C11 — Time to mitigation** | Incident bắt đầu 08:00 UTC, mitigation verified 10:15 UTC. | Elapsed time; đã đủ để nói mọi user recovered không? |
| **C12 — Regression gates** | 24 critical regression tests, 18 PASS, 3 FAIL, 3 NOT TESTED. | Pass on total, executed coverage và GO/NO-GO. |
| **C13 — Migration data** | Trước upgrade có 100 synthetic notes, sau DB-3→DB-4 chỉ còn 92 logical notes, không có soft-delete hợp lệ. | Mất mấy notes, retention ratio, quyết định release? |
| **C14 — Retry duplicate** | Một OP-301 server commit trước ACK; client timeout retry hai lần, backend tạo 3 records cùng operation. | Có bao nhiêu logical records đúng, dư bao nhiêu và phải sửa đâu? |
| **C15 — iOS symbols** | Crash report IOS-42 có UUID khác với dSYM IOS-43 dù cùng marketing version. | Có thể symbolicate đáng tin không? |
| **C16 — Security incident** | Đã xác minh user B đọc một note thuộc tenant A; chỉ phát hiện một user bị ảnh hưởng. | Có được hạ severity vì chỉ 1 người không? |
| **C17 — API compatibility** | API-43 bỏ một field mà IOS-42 còn required; 30% iOS users chưa cập nhật. | Deploy server trước có an toàn không, phải kiểm gì? |
| **C18 — “Fix” bằng xóa DB** | AND-43 không còn crash startup sau khi xóa local DB của mọi user; trước đó có 20 pending offline notes chưa sync. | Đây là fix hợp lệ không? |
| **C19 — Old-version reports** | AND-43 đã live; Crashlytics báo một signature crash mới nhưng report ghi AND-42, occurred trước giờ rollout AND-43. | Có nên gán regression cho AND-43 ngay không? |
| **C20 — Closure** | Unit/integration tests pass, AND-43 approved và rollout target 5%, không có active users measured trên AND-43, server audit chưa thử. | Được đánh `VERIFIED_CLOSED` không; còn thiếu bằng chứng gì? |

### 29.3. Bài nộp của học viên

1. Tạo **ticket/incident record** cho ít nhất C9, C13, C16 với owner, impact, containment, fix, regression evidence, release state và closure criteria.
2. Ghi riêng **số người bị ảnh hưởng, số crash events, số devices/sessions và version cohort** trước khi tính C1–C5.
3. Viết phép tính có **đơn vị** và mẫu số cho C1–C7, C10–C13, C14; không gọi 50 crash reports là 50 unique users.
4. Vẽ flow xử lý BUG-101 qua sandbox reproduction → test fix → QA → rollout Android/iOS → monitor → verified close.
5. Cho C15/C17/C18/C19/C20, chỉ rõ tại sao release/QA status chưa đủ chứng minh đã khép vòng.
6. Soạn một regression plan tối thiểu 10 tests từ T01–T48, bao gồm Android, iOS, backend, DB migration và security/privacy; mỗi test có oracle và loại evidence.
7. Soạn phương án rollback theo **bốn mục tiêu**: dừng phân phối thêm, mitigation backend, forward hotfix, phục hồi dữ liệu.
8. Phác thảo thông điệp support trung thực, tránh hứa ETA/cập nhật cho mọi users khi chưa có store adoption.

### 29.4. Rubric đề xuất

| Năng lực | Trọng số |
|---|---:|
| Định nghĩa metric/denominator/cohort và phép tính | 20% |
| Root-cause/mitigation/severity và bảo vệ dữ liệu | 25% |
| Regression/lifecycle/backend compatibility | 25% |
| Android/iOS release/halt/pause/rollback đúng | 20% |
| Monitoring/closure evidence và giao tiếp | 10% |

**Điều kiện không đạt:** đánh P0 cross-tenant leak là “cosmetic” vì hiếm; xóa offline DB để hết crash; đồng nhất Apple pause với downgrade; lấy target rollout % làm số người đã cài; hoặc đóng lỗi khi chưa có QA/production evidence.

## 30. Đáp án C1–C20: từ phép tính tới quyết định phát hành

### 30.1. Bảng kết luận nhanh

| Ca | Kết quả | Quyết định |
|---|---|---|
| **C1** | 120/10.000 = **1,2% crash**, >1,09% **0,11 pp**. | Điều tra/khống chế rollout, xem cohort. |
| **C2** | 48/8.000 = **0,6% ANR**, >0,47% **0,13 pp**. | Điều tra ANR/main thread, đánh giá rollout. |
| **C3** | 18/200 = **9% model-specific**, >8% **1 pp**. | Chưa thể bỏ qua vì overall 0,2%. |
| **C4** | 10 unique affected/2.000 = **0,5%**, không phải 50/2.000. | Cần đúng users vs reports. |
| **C5** | **0,4%** vs **1,5%**, delta **+1,1 pp**, ratio **3,75×**. | Nguy cơ tăng, cần cohort controls. |
| **C6** | Apple ngày 3 target 5% của 10.000 ≈ **500 eligible auto-update users**. | Không chứng minh 500 máy đã cài. |
| **C7** | Pause 10+7 = **17 ngày**; còn **13/30 ngày**. | Resume/pauses phải theo Apple rules. |
| **C8** | User manual **vẫn có thể** tải phiên bản; pause **không downgrade**. | Cần mitigation/hotfix cho người đã update. |
| **C9** | 400 users đã cài AND-43 **không tự quay về AND-42**. | Halt + backend mitigation + forward fix. |
| **C10** | 08:20→09:05 = **45 phút**. | Đây là time to detect (theo mốc đề). |
| **C11** | 08:00→10:15 = **135 phút = 2 giờ 15 phút**. | Mitigated chưa chứng minh full user recovery. |
| **C12** | PASS 18/24 = **75%**; executed 21/24 = **87,5%**. | NO-GO do 3 FAIL + 3 NOT TESTED critical. |
| **C13** | Mất **8/100 notes**, giữ **92%**. | NO-GO, cần sửa migration/recovery. |
| **C14** | Đúng **1 logical note**, thực tế 3 nên **2 duplicates**. | Fix server idempotency, client retry. |
| **C15** | dSYM UUID không match binary crash. | Không đáng tin để symbolicate; lấy đúng archive. |
| **C16** | Cross-tenant leak **critical/P0** kể cả một user. | Contain + security/privacy investigation. |
| **C17** | 30% users IOS-42 còn phụ thuộc field cũ. | API-43 remove field không backward compatible. |
| **C18** | Wipe DB làm mất 20 pending notes. | Không là fix an toàn. |
| **C19** | Report từ AND-42 trước rollout. | Chưa thể kết luận regression AND-43. |
| **C20** | Không có adoption evidence và server audit chưa test. | Chỉ REGRESSION_PASSED, **chưa VERIFIED_CLOSED**. |

### 30.2. C1–C3: ngưỡng Android vitals và model cohort

**C1.** Tử số đúng là 120 users gặp ít nhất một user-perceived crash, mẫu số 10.000 active users:

\[
r=\frac{120}{10\,000}\times100\%=\boxed{1{,}2\%}.
\]

So ngưỡng overall crash 1,09% của Google Play: \(1{,}2-1{,}09=\boxed{0{,}11\text{ điểm phần trăm}}\) cao hơn. Cần triage theo version/device, không suy Play sẽ gỡ app ngay.

**C2.**

\[
r_{\text{ANR}}=\frac{48}{8\,000}\times100\%=\boxed{0{,}6\%},
\qquad0{,}6-0{,}47=\boxed{0{,}13\text{ pp}}.
\]

Đã cao hơn overall 0,47%, nên điều tra input dispatch/blocked main thread theo report, không gộp với số sessions khác loại.

**C3.**

\[
r_{\text{model-Z}}=\frac{18}{200}\times100\%=\boxed{9\%}.
\]

Model Z vượt 8% **1 điểm phần trăm**; overall 0,2% có thể che per-device incident. Không phân phối mở rộng khi chưa có mitigations/release decision phù hợp.

### 30.3. C4–C5: crash reports ≠ users, so sánh pre/post

**C4.** Năm mươi crash reports đến từ **10 users**, nên user-perceived crash rate (theo giả định cùng Play definition) là \(10/2\,000=\boxed{0{,}5\%}\). Phép \(50/2\,000=2{,}5\%\) chỉ là tỷ lệ **report events so với users**, không phải user-perceived rate. Nếu có người gửi nhiều reports, counting duplicates càng sai.

**C5.** Baseline \(80/20\,000=0{,}4\%\); canary \(30/2\,000=1{,}5\%\). Chênh tuyệt đối \(1{,}1\) điểm phần trăm; rate ratio \(1{,}5/0{,}4=3{,}75\). Không kết luận causal effect chỉ bằng hai tỷ lệ nếu cohorts/model/OS/time windows khác nhau. Đây là tín hiệu rủi ro để giữ/dừng rollout và điều tra, không là kết quả randomized experiment.

### 30.4. C6–C8: Apple phased release và các giới hạn

**C6.** Lịch Apple ngày 3 target 5%:

\[
10\,000\times0{,}05=\boxed{500\ \text{eligible auto-update users (theoretical target)}}.
\]

Không khẳng định **đúng 500 đã cài, mở app hoặc đã phát telemetry**; có manual downloads/eligibility/time lag.

**C7.**

\[
\text{Pause used}=10+7=\boxed{17\ \text{ngày}};\quad
\text{remaining}=30-17=\boxed{13\ \text{ngày}}.
\]

Apple cho pause tổng cộng tối đa 30 ngày; số lần pause không phải giới hạn, **tổng ngày** mới là giới hạn. Resume tiếp tục phase đang dở theo policy.

**C8.** Ngày 1 target 1% chỉ giới hạn automatic update progression; một user **manual download** vẫn có thể nhận IOS-43. Pause sau khi user đã cài không hạ binary về IOS-42; muốn bảo vệ người đó phải có server mitigation hoặc forward hotfix.

### 30.5. C9: Google halt không thể quay ngược thời gian

400 users đã cài AND-43 vẫn ở version đó khi rollout halt. Cần **ngăn phân phối thêm**, đồng thời giảm nguy cơ cho nhóm đã cài bằng backend/flag nếu an toàn, chuẩn bị AND-44 sửa lỗi và test/rollout mới. Đừng yêu cầu người dùng xoá app/cài bản cũ nếu offline drafts chưa sync, vì có thể gây data loss.

### 30.6. C10–C11: thời gian phát hiện và giảm tác động

**C10.** \(09{:}05-08{:}20=\boxed{45\ \text{phút}}\) — time to detect từ mốc incident start tới alert theo đề, không phải time to resolution.

**C11.** \(10{:}15-08{:}00=\boxed{2\ \text{giờ}\ 15\ \text{phút}}=\boxed{135\ \text{phút}}\). Đây là **time to mitigation**; sau đó nhiều devices chưa cập nhật hay dữ liệu đã bị corruption vẫn cần khôi phục. Không thông báo “mọi users đã recovered” chỉ vì mitigation verified.

### 30.7. C12: số phần trăm đẹp không lấp được critical FAIL

Với 24 critical tests: 18 PASS, 3 FAIL, 3 NOT TESTED:

\[
\text{PASS ratio over total}=\frac{18}{24}\times100\%=\boxed{75\%}.
\]

\[
\text{Execution coverage}=\frac{18+3}{24}\times100\%
=\frac{21}{24}\times100\%=\boxed{87{,}5\%}.
\]

Pass rate **trên các ca đã chạy** \(18/21\approx85{,}71\%\) là metric khác; không tự gọi 87,5% là pass. Cả ba FAIL và ba NOT TESTED đều critical, nên release gate **NO-GO**.

### 30.8. C13–C14: data loss và duplicate business operations

**C13.** 100 notes trước migration, 92 còn sau:

\[
100-92=\boxed{8\text{ notes mất}};
\quad \frac{92}{100}\times100\%=\boxed{92\%\text{ retained}}.
\]

Với giả định không soft-delete hợp lệ, đây là **data loss**, NO-GO. Cần debug transaction/migration, phục hồi từ backup/offline theo owner hợp pháp, regression trên DB-3 fixtures.

**C14.** Một `OP-301` là **một logical operation**. Server có 3 records cùng ID vì retry tạo thêm, nên thừa \(3-1=\boxed{2}\) records. Sửa server unique/idempotency key và client giữ cùng op ID, định nghĩa ACK-lost semantics. Sau đó đánh giá repair duplicates đã phát sinh; không xóa tùy tiện.

### 30.9. C15–C18: symbol, security, backward compatibility và wipe DB

**C15.** dSYM cần UUID của IOS-42 crash binary, không dùng dSYM IOS-43 chỉ vì cùng marketing version. Tìm Xcode archive/dSYM đúng UUID, symbolicate lại trước khi kết luận stack frame và fix.

**C16.** Đã xác minh B đọc note tenant A là breach authorization/privacy và cần xử lý critical/P0 theo policy. Một user ảnh hưởng **không** làm lỗi trở thành cosmetic. Contain server, điều tra scope, bảo vệ chứng cứ và thực hiện nghĩa vụ thông báo nếu applicable.

**C17.** 30% users trên IOS-42 **vẫn cần field cũ**; API-43 remove field làm họ parse fail. Dùng expand–migrate–contract, giữ backward compatibility/versioned endpoint cho old clients hoặc có đường forced-update hợp pháp/được thiết kế nhưng không tự phá old app khi deploy.

**C18.** Wipe DB trên mỗi device làm mất 20 pending offline notes chưa server ACK. Dù crash về 0, đó là data loss critical; không cho release. Sửa schema/migration hoặc khôi phục data đúng user/tenant; không đánh đổi dữ liệu người dùng để cải thiện crash graph.

### 30.10. C19–C20: hiểu report tuổi đời cũ và closure gate

**C19.** Report ghi **AND-42** và occurred **trước** AND-43 rollout, nên chưa phải bằng chứng regression build AND-43. Phân loại old-version/late-ingestion; tiếp tục monitor AND-43 per build, không mute reports cũ chỉ để dashboard xanh.

**C20.** AND-43 đã approved và target 5% nhưng **chưa có active users measured** và server audit chưa chạy; có regression tests pass nhưng không evidence production recovery/authorization. Trạng thái phù hợp là `REGRESSION_PASSED`/`RELEASED_TO_COHORT` nếu thực đã phát; **không** `VERIFIED_CLOSED`. Cần test backend authz, device/version adoption, error/data-integrity metrics theo exposure/time window và update runbook.

## 31. Anti-pattern và checklist hoàn thành vòng sửa lỗi

### 31.1. Những sai lầm dễ tạo “fix trên dashboard” nhưng hỏng sản phẩm

| Anti-pattern | Hậu quả | Sửa đúng |
|---|---|---|
| Đóng ticket ngay khi PR merge. | User vẫn có binary lỗi. | Trạng thái FIXED_IN_CODE, sau đó test/release/observe. |
| Đóng crash issue khi Crashlytics có nút Close. | Crash có thể tái xuất ở version mới hoặc old build đến muộn. | Kiểm build, observed recurrence, reopen khi cần. |
| Lấy số crash events / active users làm user-perceived crash rate. | Overcount khi user crash nhiều lần. | Unique affected users theo định nghĩa Play. |
| So Crashlytics crash-free sessions với Android vitals user crash rate như cùng metric. | Sai mẫu số/collection scope. | Ghi metric source, definition, opt-in và time window. |
| 0 reports trong 10 phút ⇒ 0 lỗi. | Quá ít exposures, ingestion lag. | Minimum cohort/time thresholds và alert critical ngay. |
| Overall tốt nên bỏ qua model crash 9%. | Per-device cohort có thể bị ảnh hưởng lớn. | Breakdown model/OS/RAM/API. |
| Không lưu Android mapping file cho build. | Stack obfuscated khó debug. | Archive per-version mapping/native symbols. |
| Dùng dSYM của iOS bản khác. | Symbolicate sai, sửa nhầm frame. | Match build UUID với crash report. |
| Crashes organizer trống ⇒ không iOS termination. | Jetsam/watchdog bị bỏ sót. | Device reports/MetricKit/OS diagnostics phù hợp. |
| Đổ lỗi cho SDK qua một frame. | Root cause chưa được kiểm. | Reproduce/version diff/API contract, symbolize đầy đủ. |
| Tái hiện chỉ bằng clean install. | Bỏ lỗi upgrade DB/schema/Keychain. | Upgrade in place từ dữ liệu cũ synthetic. |
| Đổi timeout để sửa stale response account A→B. | Race vẫn có thể xảy ra. | Owner/session guard + backend authorization. |
| Bỏ response A hoàn toàn, không reconcile outbox A. | A bị kẹt pending hoặc mất note. | Partition A, idempotent ACK logic. |
| Tắt authz để user không gặp 403. | Cross-tenant leak. | Sửa token/role/tenant scope, không bypass security. |
| Xoá DB để app hết crash. | Mất dữ liệu offline chưa sync. | Migration/recovery an toàn. |
| Retry OP-301 bằng operation ID mới. | Duplicate note sau ACK lost. | Stable idempotency key và server unique insert. |
| Dùng rotation Activity test làm process-death test. | Bỏ mất in-memory state/hard kill path. | Separate lifecycle states. |
| Dùng unit test pass để nói đã test Android ANR/iOS jetsam. | Không đo OS real behavior. | Device profiler/fault injection. |
| Bật feature flag OFF mà xoá pending queue. | Mitigation đổi thành data loss. | Giữ queue và fallback safe. |
| Backend API mới phá old app. | Người dùng chưa update bị lỗi đồng loạt. | Expand–migrate–contract, versioned APIs. |
| Google Play halt = rollback phiên bản đã cài. | Người dùng vẫn chịu lỗi. | Halt thêm + mitigation + new hotfix. |
| Apple pause = hạ cấp app cho users đã cập nhật. | Không khôi phục users đã update. | Forward hotfix/server mitigation. |
| Cộng tỷ lệ Apple 1+2+5+... thành 188% people. | Sai cách hiểu phased release. | Mức phần trăm theo từng ngày trong lịch. |
| Tưởng Apple phased 5% ngăn mọi tải thủ công. | Exposure vượt giới hạn tưởng tượng. | Monitor actual app-version adoption. |
| Pause Apple 10 ngày rồi reset allowance 30 ngày. | Sai tổng pause budget. | Theo dõi cumulative 30 days. |
| Dùng rollout 5% coi là đúng 5% sessions. | Target eligibility khác actual activity. | Phân tích telemetry theo build/users. |
| Rollout gấp 100% khi chưa test role/account switch. | P0 leak ảnh hưởng rộng. | Mandatory critical gate. |
| Không có kill-switch/stop owner. | Incident lan rộng khi phát hiện. | Runbook và quyền halt/flag rõ. |
| Tắt feature mà không thử client offline cached flag. | Mitigation không bảo vệ old clients. | Server-side authz/conditional fallback. |
| Thu logs chứa token/ảnh/user-note text. | Rò dữ liệu qua observability. | Redaction/data minimization/retention. |
| Thông báo “đã fix cho mọi user” ngay khi upload AAB. | Chưa review/phân phối/auto update. | Thông báo theo version và status verified. |
| Đổ lỗi cho khách hàng khi bug khó tái hiện. | Mất evidence, không điều tra race. | Fault injection + scoped diagnostics. |
| Ưu tiên issue chỉ theo số crash reports. | Bỏ data loss/leak ít báo cáo. | Severity impact + user rights. |
| Gộp root cause và symptom thành một nhãn. | Mitigation tạm được đóng như fix. | Tách incident/bug, cause/trigger/detection gap. |
| So pre/post khác device/OS/cohort và gọi là causal. | Ngụy kết luận. | Stratify/control, sample, time window. |
| Mute regression vì “khó nhìn”. | Dashboard đẹp, app vẫn hỏng. | Reopen/link đúng issue, kiểm version. |
| Postmortem chỉ ghi “dev bất cẩn”. | Không tạo phòng ngừa. | Test, guardrail, owner, measure recurrence. |

### 31.2. Checklist A — nhận diện và tái hiện

- [ ] Incident có nguồn cảnh báo, mốc xảy ra, phát hiện và timezone.
- [ ] Tách crash/ANR/jetsam/watchdog/nonfatal/data corruption/login/API lỗi.
- [ ] Metric definition/source/denominator/window/lag được ghi rõ.
- [ ] Có breakdown build, device model, OS, region, cohort/feature flag.
- [ ] Android mapping/native symbols, iOS archive/dSYM đúng binary UUID.
- [ ] Ticket có severity/priority, affected scope, owner và privacy impact.
- [ ] P0 data leak được contain ngay, không chờ đủ sample.
- [ ] Reproduction steps có Given/When/Then với synthetic accounts.
- [ ] Có old-bad/new-good comparison khi có thể.
- [ ] Có fault injection cho delayed network, process death và migration.
- [ ] Không lấy “không reproduce” làm kết luận user sai.
- [ ] Logs/tickets/evidence không chứa secrets/customer content.

### 31.3. Checklist B — sửa gốc và hồi quy

- [ ] Có root cause giả thuyết đã được kiểm hoặc documented uncertainty.
- [ ] Diff sửa root cause, không chỉ tăng timeout/tắt cảnh báo.
- [ ] Client response guard theo owner/tenant/session generation.
- [ ] Server authorization kiểm đúng token và tenant.
- [ ] Outbox OP-301 giữ stable idempotency key khi retry.
- [ ] Local DB migration DB-3→DB-4 không mất note/attachments/pending queue.
- [ ] Có unit/component/DB/contract/instrumentation/real-device tests phù hợp.
- [ ] Kiểm account A→B race và A logout/login lại, session generation mới.
- [ ] Kiểm old Android/iOS client với new API và deployment overlap.
- [ ] Kiểm permission denied, offline→online, kill/restart/locked device.
- [ ] Không dùng data wipe làm cách sửa crash.
- [ ] QA result là observed, không để placeholders PASS.
- [ ] Test business task success và data integrity ngoài crash metrics.
- [ ] Security/privacy/accessibility không hồi quy.

### 31.4. Checklist C — phát hành và khôi phục

- [ ] Signed Android/iOS artifacts đúng version, build ID, code signing.
- [ ] Store upload/review/approved/live statuses được phân biệt.
- [ ] Có release manifest liên kết BUG-101 tới commits/tests/artifacts.
- [ ] Android staged rollout chỉ dùng cho updates, có halt/resume owner.
- [ ] Apple phased release theo lịch 7 ngày, manual update caveat, 30-day pause.
- [ ] Không giả halt/pause đồng nghĩa downgrade binary trên máy.
- [ ] Server feature flags/fallback và API compatibility được kiểm.
- [ ] Có data repair plan cho notes/transactions đã bị ảnh hưởng.
- [ ] Có stop criteria theo crash/ANR/data loss/tenant leakage.
- [ ] Canary có minimum exposure/time window theo từng type risk.
- [ ] Người dùng chưa update vẫn được hỗ trợ theo deprecation policy.
- [ ] Release notes/support communication phản ánh trạng thái thật.
- [ ] Có on-call, rollback permissions và backup contact.

### 31.5. Checklist D — xác nhận và đóng vòng

- [ ] Monitoring mới và cũ theo build/OS/model, không pha loãng cohort.
- [ ] Có đủ data freshness/sample size và kiểm reporting delays.
- [ ] Android vitals + Crashlytics + backend/user reports được diễn giải đúng.
- [ ] iOS crash/jetsam/MetricKit/App Store metrics có scope đúng.
- [ ] Root-cause reproduction không còn trên release artifact và API đúng.
- [ ] Không phát sinh regression offline, migration, auth, purchase, privacy.
- [ ] Nếu còn user ở old build, impact residual và plan được ghi.
- [ ] User recovery khác time-to-mitigation, không báo phục hồi quá sớm.
- [ ] Issue đóng khi `VERIFIED_CLOSED` có evidence; nếu tái phát phải reopen.
- [ ] Postmortem có root cause, contributing/detection gaps và action owner.
- [ ] Chặn lặp bằng regression test, alert, compatibility policy và runbook.
- [ ] Không nói Content QA/Apple/Google approved khi chưa có dữ kiện thực.

## 32. 40 câu hỏi tự kiểm tra và lời giải

### 32.1. Câu hỏi

**Câu 1.** Vì sao “hotfix đã upload lên cửa hàng” không đồng nghĩa issue được đóng?

**Câu 2.** Nêu những trạng thái tối thiểu từ NEW đến VERIFIED_CLOSED và ý nghĩa.

**Câu 3.** Incident và bug ticket khác nhau thế nào?

**Câu 4.** Vì sao P0 data leakage có thể nghiêm trọng hơn crash xảy ra nhiều lần?

**Câu 5.** Crash events và users affected khác nhau ra sao khi tính Android vitals?

**Câu 6.** Định nghĩa user-perceived crash rate Android hiện hành và ngưỡng tổng thể?

**Câu 7.** Ngưỡng overall user-perceived ANR và per-phone model của Play là bao nhiêu?

**Câu 8.** Vì sao overall rate tốt có thể che một model 9% user crash?

**Câu 9.** Có 120 users crash/10.000 active users: rate và chênh so 1,09%?

**Câu 10.** Có 48 users ANR/8.000 active users: rate và chênh so 0,47%?

**Câu 11.** Vì sao không nên lấy Crashlytics crash-free sessions so trực tiếp với user-perceived crash rate Play?

**Câu 12.** Dùng dSYM IOS-43 cho crash report IOS-42 cùng marketing version có đủ không?

**Câu 13.** iOS jetsam và watchdog có luôn xuất hiện trong Xcode Crashes organizer không?

**Câu 14.** MetricKit có thể bổ sung điều gì và có phải streaming SLA từng giây?

**Câu 15.** Ngoài crash/ANR, cần giám sát những chức năng nào ở APP-101?

**Câu 16.** Một reproduction test tốt cần Given/When/Then gì?

**Câu 17.** Trong bug stale response A→B, “mạng chậm” là root cause hay trigger?

**Câu 18.** Vì sao fix bằng cách tăng timeout không giải quyết lỗi cross-account?

**Câu 19.** Session generation guard tại client có thay server-side authorization không?

**Câu 20.** Nếu bỏ response cũ A khỏi UI B, có được xóa pending sync của A ngay không?

**Câu 21.** Android Activity recreation và process death khác nhau ở điểm nào?

**Câu 22.** Tại sao WorkManager unique work không tự bảo đảm one logical sync?

**Câu 23.** iOS fatal crash khác memory jetsam và background watchdog ra sao?

**Câu 24.** Vì sao test clean install IOS-43 không chứng minh DB-3 migration an toàn?

**Câu 25.** Pairwise coverage có thay thế sequence A sync→logout→B login→late callback được không?

**Câu 26.** Ba lớp regression testing nào cần phối hợp cho một lỗi offline account switching?

**Câu 27.** Expand–migrate–contract giúp backend tương thích app cũ thế nào?

**Câu 28.** Vì sao không được xóa local DB như phương án “không còn crash” khi có pending notes?

**Câu 29.** Halt Google staged rollout có gỡ bản mới khỏi users đã cài không?

**Câu 30.** Apple phased release ngày 1–7 theo tỷ lệ nào; có được cộng các tỷ lệ không?

**Câu 31.** Khi Apple phase 5%, người dùng có thể tải thủ công update không?

**Câu 32.** Apple cho pause phased release tối đa bao nhiêu ngày và cách tính sau resume?

**Câu 33.** Vì sao pause iOS phased release không phải rollback binary?

**Câu 34.** Một server feature flag OFF có khôi phục ngay các bản nháp đã mất không?

**Câu 35.** Có 18 PASS, 3 FAIL, 3 NOT TESTED trong 24 critical tests: pass rate tổng/coverage?

**Câu 36.** Crash baseline 80/20.000, canary 30/2.000: hai rates, delta và ratio?

**Câu 37.** Trong C10 lỗi bắt đầu 08:20 UTC, alert 09:05 UTC: time to detect?

**Câu 38.** Trong C11 mitigation verified 10:15 sau incident 08:00: khoảng thời gian?

**Câu 39.** Nếu Crashlytics phát một crash của old version sau hotfix, có mặc nhiên là regression build mới không?

**Câu 40.** Nêu các điều kiện phải có trước khi BUG-101 được đánh VERIFIED_CLOSED.

### 32.2. Đáp án và diễn giải

1. Upload/chờ review/approved/live/adopted là các mốc khác nhau. Người dùng chưa cập nhật vẫn dùng binary cũ; fix cần hồi quy, monitor và kiểm phục hồi thật.

2. Ví dụ NEW→TRIAGED→REPRODUCED→MITIGATED→FIXED_IN_CODE→REGRESSION_PASSED→RELEASED_TO_COHORT→OBSERVING→VERIFIED_CLOSED, có REOPENED khi tái phát. Trạng thái chỉ được đánh theo bằng chứng.

3. Incident theo dõi tác động/người dùng và containment; bug ticket theo dõi root cause/fix/test. Một incident có thể có nhiều bugs và ngược lại.

4. Data leakage xâm phạm quyền riêng tư/authorization dù một user; mức độ nghiêm trọng dựa tác hại không chỉ số report. Crash count cao chưa tự bằng critical data breach.

5. Một user có thể tạo nhiều crash reports, nhưng tử số user-perceived rate là **unique daily active users gặp ít nhất một crash trong phạm vi định nghĩa**, không phải số events.

6. Android vitals tính users gặp crash khi app active foreground hoặc foreground service (với các ngoại lệ form factor). Overall bad-behavior threshold hiện **1,09%** theo Google, không là SLO sản phẩm.

7. Overall user-perceived ANR threshold **0,47%**, per-phone model **8%**. Cần xác nhận docs Play tại ngày phát hành vì policy có thể đổi.

8. Overall tổng hợp số users nhiều models, một model có ít users nhưng crash cao có thể bị che. Tách cohort model/OS/ABI/RAM và review per-device threshold.

9. \(120/10\,000\times100=\boxed{1{,}2\%}\), cao hơn 1,09% \(\boxed{0{,}11\text{ điểm phần trăm}}\).

10. \(48/8\,000\times100=\boxed{0{,}6\%}\), cao hơn 0,47% \(\boxed{0{,}13\text{ điểm phần trăm}}\).

11. Crashlytics và Play dùng measurement population, opt-in/SDK collection, sessions/users/device và update cadence khác; phải chuẩn hóa cohort/metric trước khi so.

12. Không. dSYM và binary phải match **UUID**; marketing version string giống không bảo đảm symbolication đúng.

13. Không. Apple nêu Xcode Crashes organizer không gồm jetsam, watchdog, thermal và một số loại termination; cần thiết bị/OS reports phù hợp.

14. MetricKit cung cấp metrics/diagnostics về resource/hangs/crashes tùy OS; payload cadence và opt-in/collection không là realtime mỗi giây.

15. Notes offline save, sync ACK/duplicate, tenant isolation, login/auth, camera/permission fallback, API errors, startup latency, memory/pin, purchases/entitlement và user-reported task completion.

16. Given build/device/OS/DB/network/accounts; When tái hiện chuỗi cụ thể; Then một oracle quan sát được như **B không thấy note A** và A's outbox vẫn đúng. Không chỉ test “không crash”.

17. Mạng chậm/delayed callback là **trigger**; thiếu session generation guard/owner-scoped cache là root cause trong fixture.

18. Tăng timeout chỉ dời thời điểm race, không ngăn response cũ ghi vào session mới; phải xác minh owner/generation và server authorization.

19. Không. Client guard bảo vệ UI/cache, server vẫn phải kiểm token/tenant và idempotency; client có thể bị giả mạo.

20. Không. Cần reconcile ACK theo outbox owner A, tránh mất draft/duplicate; không apply vào session B. Consent/auth A phải hợp lệ trước retry.

21. Activity recreation có thể chỉ đổi Activity/UI trong process còn sống; process death mất in-memory state. Cần persistence/recovery tests riêng, không thay bằng rotation test.

22. Unique WorkManager scheduling giảm nhiều jobs trùng, nhưng HTTP có thể timeout/retry và server commit; cần operation ID ổn định + server dedup.

23. Fatal crash có exception/signal; jetsam là OS memory termination; watchdog có thể do main thread/launch/background deadline. Chúng có report/diagnostics khác và cần xem data preservation.

24. Clean install không có DB-3/notes/outbox cũ, nên không kiểm migration/attachment/Unicode/partial write. Phải upgrade in place với data fixture.

25. Không. Pairwise bao trùm các cặp state nhưng không đảm bảo **thứ tự** và race A→B; bắt buộc sequence/fault injection.

26. Ví dụ unit guard, integration DB/network delayed callback, real Android instrumentation/XCUITest process+account switch; thêm backend contract/authorization tests và canary monitoring.

27. Server hỗ trợ schema cũ và mới trước, app update dần, chỉ bỏ đường cũ khi adoption/deprecation policy cho phép. Tránh deploy API-43 phá users IOS-42.

28. Xoá DB làm mất pending offline notes chưa server ACK; đó là data loss, có thể nghiêm trọng hơn crash. Sửa migration/data recovery và kiểm owner.

29. Không. Google Play halt dừng phân phối thêm, users đã nhận vẫn ở version mới; cần mitigation và forward hotfix để phục hồi.

30. Apple ngày 1–7: **1%, 2%, 5%, 10%, 20%, 50%, 100%** theo tiến trình automatic updates. Không cộng thành 188% users; các mức là schedule progression.

31. Có. Apple phased release chỉ điều tiết automatic updates; manual download bản mới vẫn có thể từ App Store.

32. Tổng **30 ngày pause cộng dồn**, có thể pause nhiều lần; sau resume còn phần chưa dùng, không reset lại 30 ngày hoặc ngày phase 1.

33. Pause không uninstall/downgrade phiên bản đã cài. Phải có backend mitigation hoặc forward hotfix qua store nếu lỗi nằm trong binary.

34. Không. Feature flag chỉ ngăn/hạn chế đường feature, data đã mất/ghi sai cần repair/reconciliation/backup và privacy analysis riêng.

35. PASS over total \(18/24=\boxed{75\%}\); executed coverage \((18+3)/24=\boxed{87{,}5\%}\). Có 3 FAIL/3 NOT TESTED critical nên **NO-GO**.

36. Baseline \(80/20\,000=\boxed{0{,}4\%}\), canary \(30/2\,000=\boxed{1{,}5\%}\); delta \(\boxed{+1{,}1\text{ pp}}\), ratio \(\boxed{3{,}75}\). Không mặc định causal do cohort differences.

37. \(09{:}05-08{:}20=\boxed{45\text{ phút}}\).

38. \(10{:}15-08{:}00=\boxed{2\text{ giờ }15\text{ phút}}=\boxed{135\text{ phút}}\). Mitigation chưa là full recovery.

39. Không. Kiểm build/occurred_at; old-version residual hoặc late report khác regression trên AND-43. Nếu signature xuất hiện thật trên new build, reopen/triage.

40. Root cause/invariant có test, fixes/review, DB/server compatibility, security/consent, store build mapping, regression real-device/test, canary exposure và post-release metrics đủ, remaining old-user risks/runbook/communication owner được xác nhận. Chỉ khi đó mới `VERIFIED_CLOSED`.

## 33. Tài liệu chính thức, giới hạn và tổng kết

### 33.1. Android vitals, Play Console và phân phối cập nhật

- [Android Developers — Android vitals overview](https://developer.android.com/google/play/vitals): core vitals theo thiết bị/OS, cách tính và ngưỡng chất lượng có thể ảnh hưởng hiển thị trên Google Play.
- [Android Developers — Crashes](https://developer.android.com/google/play/vitals/crash): crash events, daily active users, **user-perceived crash rate** và threshold overall **1,09%**/per-phone-model **8%** ở thời điểm đối chiếu.
- [Android Developers — ANRs](https://developer.android.com/google/play/vitals/anr): ANR classifications, **user-perceived ANR rate** và thresholds overall **0,47%**/per-phone-model **8%**.
- [Google Play Console Help — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149): release update theo %, halt/resume, cohort selection, và việc users **đã nhận build vẫn giữ bản đó** khi halt.
- [Android Developers — Application Not Responding](https://developer.android.com/topic/performance/vitals/anr): main thread blocking, input dispatch, traces, error sources.
- [Android Developers — Task scheduling with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): work được lập lịch bền theo constraints, không bảo đảm mọi case instant run.
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room): local persistence, transactions, migrations, phục hồi sau process death.
- [Android Developers — Google Play Core app updates](https://developer.android.com/guide/playcore/in-app-updates): thông báo/UX update trong app; không thay staged rollout hoặc tự cho phép silent forced downgrade.

### 33.2. Apple App Store Connect, crash diagnostics và phased release

- [Apple — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases): phased release tự động **7 ngày**, lịch **1/2/5/10/20/50/100%**, manual downloads vẫn có thể thực hiện, pause tổng **30 ngày**, restore/update conditions.
- [Apple — PhasedReleaseState](https://developer.apple.com/documentation/appstoreconnectapi/phasedreleasestate): `INACTIVE`, `ACTIVE`, `PAUSED` và `COMPLETE`, dùng để phân biệt trạng thái phân phối.
- [Apple — Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): Xcode Crashes organizer, TestFlight/App Store crash logs, jetsam và watchdog/thermal reports ngoài organizer.
- [Apple — Adding identifiable symbol names to a crash report](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report/): symbolication, dSYM và binary UUID.
- [Apple — Building your app to include debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information): retain archive/symbols cho mỗi build và cấu hình upload dSYM.
- [Apple — MetricKit](https://developer.apple.com/documentation/metrickit): app/device performance metrics và diagnostics, theo OS/version/collection rules.
- [Apple — App usage analytics](https://developer.apple.com/help/app-store-connect-analytics/engagement/app-usage/): active devices, sessions, crashes theo định nghĩa App Store Connect Analytics.
- [Apple — App and submission statuses](https://developer.apple.com/help/app-store-connect/reference/app-information/app-and-submission-statuses/): review/ready/distribution states, phân biệt upload với public release.
- [Apple — Request an expedited review](https://developer.apple.com/help/app-review/after-submitting-for-review/request-an-expedited-review/): quy trình yêu cầu đặc biệt, không bảo đảm được Apple chấp nhận.
- [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): hệ điều hành lập lịch nền theo điều kiện, không hứa thời gian chính xác.

### 33.3. Crash reporting, release observability và an toàn

- [Firebase Crashlytics — Get started with Android](https://firebase.google.com/docs/crashlytics/android/get-started): Android crashes, nonfatals và ANR reporting, SDK/configuration.
- [Firebase Crashlytics — Get started with Apple platforms](https://firebase.google.com/docs/crashlytics/ios/get-started): dSYM upload và iOS crash symbolication.
- [Firebase Crashlytics — Troubleshooting and FAQ](https://firebase.google.com/docs/crashlytics/troubleshooting): opt-in collection ảnh hưởng crash-free metrics; các issues có thể reopen khi regression/old-version reports xuất hiện.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): Android/iOS storage/auth/network/privacy security checks; nhấn mạnh sửa crash không được bỏ quyền tenant hoặc data protection.
- [Google Play Data safety guidance](https://support.google.com/googleplay/android-developer/answer/10787469): privacy declarations cho app và third-party SDK, bao gồm diagnostics khi applicable.
- [Apple — App Privacy details](https://developer.apple.com/app-store/app-privacy-details/): khai báo data collection/tracking và third-party SDK usage.

### 33.4. Giới hạn trung thực khi dùng bài này

1. **Đây là nội dung Knowledge STEP 4**, không phải incident response thật. Không đăng nhập Play Console/App Store Connect/Crashlytics, không điều khiển rollout, không deploy API, không tạo AAB/IPA, không chạy Kotlin/Swift/tests và chưa Content QA STEP 6.
2. `APP-101`, `INC-101`, `BUG-101`, `AND-42/43`, `IOS-42/43`, `API-42/43`, `DB-3/4`, `NOTE-101`, `OP-301` và `FLAG-SYNC-V2` chỉ là fixture, không phải có thật trong repo/build.
3. Mọi test T01–T48 là **thiết kế**, mọi C1–C20 là **bài tập độc lập**, các kết quả tính là phép toán trên giả định, không phải metrics production; các ví dụ code/test không được compile/run trong bài.
4. Các ngưỡng Play overall 1,09% crash/0,47% ANR và per-device 8%, lịch Apple 7 ngày/pause 30 ngày được đối chiếu trong tài liệu chính thức khi soạn **ngày 15/12/2026**. Store policies, SDKs, OS và menu có thể thay đổi, cần xác nhận lại trước lúc phát hành thực.
5. Android vitals user-perceived metrics không đồng nhất Firebase Crashlytics crash-free sessions hoặc App Store Analytics iOS. Nhóm tự đặt SLO/alert, không nhầm chúng với chính sách store.
6. Android staged rollout halt và Apple phased release pause **không** tự downgrade app đã cài. Apple manual downloads có thể diễn ra trong phased release. Forward hotfix cần signing/review/adoption hợp lệ.
7. Bảo vệ dữ liệu và account isolation là các điều kiện không được hy sinh để tăng crash-free metrics. Khi có lộ dữ liệu thật, tuân quy trình security/privacy/legal và chính sách báo cáo sự cố tương ứng.
8. Time-to-mitigation khác time-to-recovery/time-to-verified-closure. Dashboard 0 crash sau vài phút chưa chứng minh lỗi đã giải quyết cho toàn cohort/OS/versions.
9. Mã Kotlin/Swift chỉ minh họa **session-snapshot guard**, không thay server authz, cancellation, database transactions và tests real device. Không copy vào app thật mà chưa bổ sung implementation.
10. Tài liệu nêu một **quy trình có thể tái hiện và kiểm chứng**, không hứa không bao giờ có incident mới hoặc Google/Apple sẽ phê duyệt một submission cụ thể.

### 33.5. Bảy nguyên tắc cần ghi nhớ

1. **Mở đúng issue:** xác minh nguồn, severity, sample và owner trước khi hành động.
2. **Tái hiện có oracle:** version/OS/data/network/session đủ, không đoán root cause chỉ từ stack.
3. **Giảm tác động sớm:** feature flag/server guard/halt/pause khi cần, nhưng không coi mitigation là fix.
4. **Sửa gốc và test hồi quy:** guard session/tenant, giữ offline outbox, migration/backward compatibility.
5. **Phân phối có kiểm soát:** Google staged rollout và Apple phased release **khác nhau**; đều không force downgrade bản đã cài.
6. **Theo dõi theo cohort thật:** users, builds, device models, reporting lag, crash/ANR và data integrity, không chỉ tổng crash.
7. **Đóng có bằng chứng:** QA + rollout/monitoring + user recovery + postmortem/prevention; nếu tái phát, reopen.

### 33.6. Câu hỏi tự rà cuối cùng trước khi đóng BUG-101

~~~text
Was the root cause reproduced on the affected binary and data state?
Does the fix stop A's late response from mutating B's session?
Are A's offline drafts and idempotent operations still recoverable?
Do Android and iOS update-in-place migrations preserve logical records?
Does API-43 remain compatible with still-active old client versions?
Are signing identifiers, mapping files and iOS dSYM UUIDs traceable?
Can the rollout be contained without claiming a force downgrade?
Do version/device-cohort stability and data-integrity metrics show recovery?
Were privacy/security impacts and user communications handled truthfully?
Does the postmortem add regression tests and owned preventive actions?
~~~

**Kết luận:** vòng lặp sửa lỗi sau phát hành chỉ thật sự khép kín khi đội **đã xác định đúng nguyên nhân, ngăn nguy cơ tiếp diễn, sửa và kiểm thử hồi quy ở các tầng liên quan, phát bản cập nhật qua kênh phù hợp, đo sự phục hồi của những người dùng thật sự nhận phiên bản mới và lưu hành động phòng tái phát**. Một lỗi biến mất khỏi dashboard có thể chỉ do người dùng chưa cập nhật, dữ liệu báo cáo trễ, diagnostics opt-in hoặc feature bị tắt; đó chưa phải bằng chứng sản phẩm đã lành. Với Android và iOS, chất lượng sau phát hành vì thế là **một quá trình phản hồi liên tục có bảo vệ dữ liệu và tính trung thực ở từng trạng thái**, không phải dấu tích “đã sửa” trên ticket.
