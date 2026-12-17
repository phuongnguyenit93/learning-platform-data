# Đánh giá chất lượng rollout và quyết định tiếp tục hoặc dừng

Một ứng dụng di động qua được CI, unit tests, UI tests và kiểm thử nội bộ **chưa đủ để phát hành đồng loạt**. Khi phân phối qua Google Play hoặc App Store, ứng dụng có thể gặp loại thiết bị chưa từng nằm trong phòng QA, mạng yếu, dữ liệu cũ, lịch chạy tác vụ nền khác dự kiến và lượng người dùng tăng đột ngột. Một thay đổi chỉ gây mất 0,2% phiếu được lưu offline vẫn có thể là sự cố nghiêm trọng nếu hàng trăm nghìn phiếu công việc bị ảnh hưởng. Ngược lại, hai crash trong một cohort rất nhỏ không đủ để khẳng định bản mới kém gấp nhiều lần bản cũ nếu không biết **mẫu số, nguồn đo, độ trễ và khoảng tin cậy**.

Bài **“Đánh giá chất lượng rollout và quyết định tiếp tục hoặc dừng”** thuộc chương **Giám sát sau phát hành**, module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Trọng tâm là **một hệ thống ra quyết định có chứng cứ**, không phải chỉ nhìn dashboard màu xanh rồi tăng tỷ lệ phân phối.

Ví dụ xuyên suốt là **FieldNotes**, ứng dụng giả định cho kỹ thuật viên ghi phiếu công việc, chụp ảnh, lưu dữ liệu offline trong database và đồng bộ lên backend theo outbox. FieldNotes có nhiều tài khoản/tổ chức; nếu người dùng B nhìn thấy phiếu hoặc thumbnail của A, đó là lỗi phân quyền nghiêm trọng **không được cân bằng bằng các metric tốt khác**. Các mã phiên bản, số lượng operations, ngưỡng SLO, ngày và kết quả trong bài đều là **dữ kiện học tập giả định**, không phải số liệu production, kết quả chạy test hay phê duyệt thật.

**Quy tắc xuyên suốt:** một quyết định rollout chỉ hợp lệ khi trả lời được **“đúng binary nào, hiện đến nhóm người dùng nào, dữ liệu đo có đầy đủ không, so với ngưỡng nào, có lỗi P0 nào, ai phê duyệt và hành động cụ thể trên store/feature flag/backend là gì?”**. Tỷ lệ phân phối không đồng nghĩa tỷ lệ bản mới đã cài, còn pause không đồng nghĩa rollback trên thiết bị.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Giải thích khác nhau giữa **build, release, track, rollout, exposure, active installed version và user session**.
2. Phân biệt **Google Play staged rollout** và **Apple App Store phased release for automatic updates** theo tài liệu nền tảng hiện hành.
3. Hiểu trường hợp **first release** không có cơ chế staged update giống các bản cập nhật.
4. Biết cách **halt/resume/increase** Google Play staged rollout và giới hạn không thu hồi bản đã được cài.
5. Biết Apple phased release có lịch tự động và có thể **pause/resume** nhưng vẫn có **manual downloads**.
6. Không đánh đồng pause, unpublish, halt 100% release, feature kill switch, hotfix và device downgrade.
7. Xác lập **release contract**: App ID/package, marketing/build number, signer, CI commit, artifact digest, store build ID và audience.
8. Thiết kế **preflight gates** cho P0 bảo mật, dữ liệu, offline save, server authorization, permissions và signing trước khi phát hành.
9. Chọn **SLIs** có định nghĩa numerator/denominator rõ: crash/ANR, local-save success, sync ACK, startup, latency, energy và privacy.
10. Phân biệt Android vitals **user-perceived crash/ANR rates** với client SDK events, sessions và backend requests.
11. Hiểu Apple **MetricKit**, App Store Connect reports, diagnostics latency và giới hạn sample/cohort.
12. Tạo **rollout scorecard** có trạng thái PASS/FAIL/UNKNOWN/NOT_RUN/BLOCKED thay vì một điểm trung bình.
13. Dùng **minimum sample size, confidence intervals, sequential monitoring và guardrails** mà không tuyên bố sai về thống kê.
14. Phân biệt **assigned rollout percentage, eligible devices, actual installs, first launches và active observed users**.
15. Nhận diện **selection bias**, OS/device/network/region drift, concurrent backend incidents và instrumentation drift.
16. Không coi **missing telemetry** là zero crashes hoặc zero failures.
17. Đọc **data freshness** và reporting delay từ Play, MetricKit, crash provider và backend counter.
18. Lập **kế hoạch tăng dần** theo các nấc được phê duyệt, điều kiện chờ và tạm dừng.
19. Biết định nghĩa **STOP, HOLD, INVESTIGATE, ADVANCE, HOTFIX, RESUME** theo mức độ bằng chứng.
20. Bảo đảm P0 **cross-tenant leak**, mất dữ liệu, credential exposure hoặc harmful permission behavior chặn rollout bất kể tỷ lệ thành công chung.
21. Hiểu đặc trưng **offline-first**: pending/deferred không là failed, queued không là ACK và retry không là unique operation.
22. Lập runbook **pause/halt, disable feature, rollback service, hotfix và incident response** theo giới hạn store.
23. Không hứa một **remote config/feature flag** có thể sửa lỗi trong app trước lần fetch tiếp theo hoặc khi offline.
24. Gắn dashboard/alert với **release build identity, on-call, owner, severity, timestamp và quyết định**.
25. Thiết kế **privacy-preserving telemetry** không thu nội dung phiếu, ảnh, tọa độ, token hoặc raw user/tenant identifiers.
26. Tổ chức **release manifest và immutable decision log** để tái dựng ai đã quyết định tăng/dừng.
27. Rà đặc thù Android lifecycle/WorkManager và iOS Scene/BGTaskScheduler khi theo dõi.
28. Kiểm tác động của **manual download, phased schedule, country targeting và app version fragmentation**.
29. Lập kế hoạch hành động khi **store API outage**, sample quá nhỏ, provider data trễ hoặc crash symbolication thiếu.
30. Viết 60 ca kiểm thử và giải ba bài FieldNotes độc lập, tính đúng mẫu số/percent/decision.
31. Biết khi nào nên **đợi thêm dữ liệu** và khi nào phải **dừng ngay không chờ thống kê**.
32. Kết luận có căn cứ về “đủ điều kiện để được xét tăng rollout”, không tự gọi đó là “đã đến 100% thiết bị”.

## 2. Thuật ngữ: phần trăm trên cửa hàng không phải tỷ lệ thiết bị đã nhận bản mới

| Thuật ngữ | Nghĩa | Không nên suy ra |
|---|---|---|
| **Candidate binary** | Bản AAB/IPA và signed identity cụ thể | Cùng tên/version là cùng bytes |
| **Release** | Artifact(s) kèm cấu hình phân phối/track | Mọi device đã cài |
| **Track** | Production, internal/closed/open testing hoặc channel phù hợp | Bản beta đồng nghĩa production |
| **Rollout percentage** | Mục tiêu phân phối theo cơ chế store | Tỷ lệ active installed ngay lập tức |
| **Eligible population** | Tập thiết bị/user thuộc chính sách phân phối | Toàn bộ registered accounts |
| **Offered/available update** | Store có thể cung cấp bản mới | Device đã tải, cài, chạy |
| **Installed version** | Binary hiện được cài trên thiết bị | Người dùng đã mở và chịu tác động |
| **Active exposure** | Đã chạy code path phiên bản mới theo định nghĩa | Chỉ cài là đã dùng feature |
| **Observation** | Metric có nguồn/scope/window | Mọi user đều được đo |
| **HOLD** | Chưa tăng; cần thêm số liệu/điều tra | Bản phát hành sai chắc chắn |
| **STOP/PAUSE** | Chặn tiếp xúc mới trong phạm vi store/flag | Rollback ngay trên máy đã cài |
| **RESUME** | Tiếp tục sau khi gate được xác minh | P0 đã biến mất nếu chưa sửa |

### 2.1. Rollout phải có hai đồng hồ

**Distribution clock:** thời điểm store cho phép phân phối, phase/day, update installation/activation. **Quality clock:** thời điểm người dùng thực sự chạy bản mới, lúc dữ liệu được ghi, lúc metric được upload và lúc báo cáo sẵn sàng. Chúng có thể lệch nhiều giờ/ngày vì offline, auto-update settings và provider report delays.

### 2.2. Các tập con không đồng nhất

~~~mermaid
flowchart LR
    E["Eligible audience"] --> O["Update offered by store"]
    O --> I["Actually installed candidate"]
    I --> A["Actively opened candidate"]
    A --> F["Entered affected feature"]
    F --> T["Telemetry observed/eligible"]
    T --> Q["Quality decision with explicit denominators"]
~~~

Mỗi bước có thể mất một phần và có độ trễ. Nếu app có 5% store rollout, không thể tự kết luận 5% khách đã đi qua outbox sync mới. **Mẫu số local-save SLI là local-save attempts/operations**, không phải số lượt download từ Play Console.

### 2.3. Phân biệt đếm hoạt động và hiệu quả

Chỉ số “đã phát đến 10.000 devices” là distribution progress. Chỉ số “có 3 terminal failures trong 2.000 unique local saves” là product quality. Chỉ số “user-perceived crash rate” từ Android vitals là provider-defined population metric. Cần ghi nhãn nguồn/mẫu số cho từng biểu đồ.

### 2.4. Một bản có thể tồn tại trên nhiều track

Android internal, closed, open và production có audience/eligibility khác nhau; iOS TestFlight và App Store production cũng vậy. Không gộp beta testers thường dùng thiết bị đời mới với production user mix để tuyên bố có cùng regression risk. Artifact có thể mang same source/marketing version nhưng build/signing khác, phải giữ identity rõ.

### 2.5. Rollout không thay ý định người dùng

Người dùng có thể tắt auto-update, cập nhật thủ công, đang offline, thiếu dung lượng hoặc ở vùng khác. Không dùng store percentage làm proxy cho actual exposure mà không có số liệu phù hợp. Manual installs có thể vượt lịch phased release trên iOS.

### 2.6. Thành công là quyết định theo gate

Một release “healthy” không được định nghĩa bằng cảm giác “ít support tickets”. Cần **predefined thresholds + P0 override + data-quality gates + authorized human/approved automation action**. Dashboard xanh mà data collector outage là **UNKNOWN/HOLD**, không phải PASS.

## 3. Cơ chế rollout của Google Play và App Store: đừng trộn hai nền tảng

### 3.1. Google Play staged rollout

Theo [Google Play Console Help — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149), **staged rollouts dùng cho cập nhật app**, không phải lần xuất bản đầu tiên. Nhà phát triển chọn **một tỷ lệ phần trăm** và có thể tăng theo thời gian; tỷ lệ **không tự động tăng** nếu bạn không thay đổi. Người dùng đủ điều kiện được chọn theo cơ chế của Play; có thể giới hạn quốc gia khi cấu hình. **Halt** ngừng mở rộng phân phối bản đang staged, nhưng **người đã nhận bản đó vẫn giữ nó**. Có thể resume sau khi điều tra.

### 3.2. Halt một release đã ở 100% trên Google Play

Theo [Google Play Console Help — Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429), với những track/trạng thái được hỗ trợ và có bản cũ phù hợp, Play có thể ngừng cung cấp bản bị halt và phục vụ lại bản trước đó cho **new/eligible users chưa cài bản lỗi**. **Không hạ phiên bản trên thiết bị đã cập nhật.** Không áp dụng tự do cho bản đầu tiên của track hoặc trường hợp bản trước vi phạm policy; cần kiểm tính khả dụng chính xác trên Console/API trước khi xây incident runbook.

### 3.3. Apple App Store phased release

Theo [Apple App Store Connect Help — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases), phased release cho các bản cập nhật tự động có lịch 7 ngày **1%, 2%, 5%, 10%, 20%, 50%, 100%**. Các tỷ lệ là mẫu người dùng đủ điều kiện auto-updates theo cơ chế Apple, **không bảo đảm đúng số máy đã cài hay đã mở app mỗi ngày**. Người dùng vẫn có thể **tải bản cập nhật thủ công bất cứ lúc nào**, kể cả khi phase đang nhỏ.

### 3.4. Apple pause/resume và giới hạn

App Store Connect cho phép **pause phased release** với tổng thời gian pause tối đa **30 ngày** theo [chính sách Apple](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases) được kiểm ngày 15/12/2026; resume tiếp tục từ phase đã dừng. Quyền thay đổi thuộc vai trò quản trị phù hợp. Nếu đã chọn phát hành cho mọi người, không coi pause như cách thu hồi từng bản đã cài; phải xử lý bằng hotfix/backend/feature flags khi phù hợp.

### 3.5. Không dùng tính năng Android để mô phỏng Apple

| Câu hỏi | Google Play | Apple App Store |
|---|---|---|
| Cập nhật theo tỷ lệ? | Staged rollout theo tỷ lệ được chọn | Phased auto-update theo lịch Apple |
| Tỷ lệ tăng tự động? | Không, cần cập nhật rollout | Có lịch từng ngày |
| Chỉ áp dụng app updates? | Staged rollout không dùng cho lần phát hành đầu | Phased release là cho version updates |
| Tạm dừng? | Halt/resume theo track/state | Pause/resume trong giới hạn |
| Tải thủ công? | Eligibility theo chính sách Play | App Store manual download vẫn có |
| Người đã cài bản lỗi? | Không bị downgrade bởi halt | Không bị downgrade bởi pause |
| 100% đã tới mọi device? | Không khẳng định | Không khẳng định |
| Hành động hotfix? | Release mới, API/Console phù hợp | Version/build mới và review/release |

### 3.6. Kiểm provider state thay vì chỉ xem screenshot cũ

Hãy ghi **store version/build ID, track, rollout status/percentage, countries/regions, auto-update phase, action receipt và timestamp UTC**. Provider API có thể trễ/timeout; khi không xác minh được state, báo **PENDING/UNKNOWN**, không điền % bằng một biến local do script chọn. Dashboard không được giả app đã phân phối chỉ vì xcodebuild/gradle upload thành công.

## 4. Release identity và bằng chứng từ binary cuối

### 4.1. Một tên version chưa đủ

Trong một sprint có thể có FieldNotes **2.6.0 build 2607, 2608, 2609**, cùng marketing version nhưng khác code. Android cần **applicationId, versionName/versionCode, Play app signing context và AAB identity**; iOS cần **Bundle ID, CFBundleShortVersionString, CFBundleVersion, Team/signed entitlements và IPA identity**. Approval phải gắn đúng build và upload/provider receipt.

### 4.2. Release manifest tối thiểu

~~~yaml
release:
  id: "FN-MOBILE-2.6.0-R3"
  platform: "android"
  sourceCommit: "FULL_APPROVED_COMMIT_SHA"
  ciRunAndAttempt: "TRUSTED_CI_RUN_REF"
  distribution:
    provider: "google_play"
    track: "production"
    rolloutPercent: 5
    providerReleaseId: "OBSERVED_PROVIDER_RELEASE_ID"
    providerStatus: "NOT_VERIFIED"
  identity:
    applicationId: "com.example.fieldnotes"
    versionName: "2.6.0"
    versionCode: 2609
    artifactSha256: "ACTUAL_FINAL_AAB_DIGEST"
  approvals:
    productSecurityGate: "PENDING"
    reliabilityGate: "PENDING"
    releaseManager: "AUTHORIZED_ACTOR_REF"
~~~

Mọi chữ in hoa là placeholders. Không chứa API tokens, P12/cert private keys, business note payload hoặc test customer credentials. Với iOS thay các fields theo signed IPA, App Store Connect build ID và phased release state; không ép iOS version codes tuân Android syntax.

### 4.3. Artifact và provider states khác nhau

**CI test PASS** nói về binary được test. **Uploaded** nói provider nhận một binary. **Processed/approved** nói store đã sẵn sàng theo quy trình. **Staged/phased active** nói store đang phân phối tới audience theo quy tắc. **Installed/active observed** nói một tập thiết bị đã có/chạy version. Một trạng thái không suy được các trạng thái khác.

### 4.4. Crash symbols và mapping phải đúng build

Android R8/ProGuard mapping, native symbols và iOS dSYM cần map đúng binary/version, không chỉ folder tên 2.6.0. Một crash signature không symbolicated có thể khiến triage không rõ nguyên nhân; đừng tự gán “chưa có crash nghiêm trọng” vì report unreadable. Giữ access controls cho symbols/report attachments.

### 4.5. Config drift và backend compatibility

Mobile binary có thể dùng feature flag/remote config/backend schema đang đổi; một thiết bị offline có config cũ. Release manifest ghi **minimum backend API version, feature flag snapshot, migration rules, data storage schema version và rollback compatibility**. Không phê duyệt build chỉ từ source SHA mà bỏ trạng thái server/feature config.

### 4.6. Immutable release decision log

Mỗi quyết định có **actor, role, time UTC, release/build digest, target track, observed provider state, metric window, gate statuses, reason và action receipt**. Không sửa đè quyết định STOP cũ khi sau đó RESUME; thêm event mới để điều tra incident.

## 5. State machine: từ canary đến phát hành rộng

### 5.1. Các trạng thái tách biệt

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> BLOCKED: preflight critical FAIL
    PREPARED --> CANARY: approved small audience
    CANARY --> HOLD: insufficient/missing evidence
    CANARY --> STOPPED: critical regression/P0
    CANARY --> REVIEW: sufficient quality evidence
    HOLD --> CANARY: data recovers; checks verified
    HOLD --> STOPPED: risk confirmed/expiry reached
    REVIEW --> ADVANCING: authorized decision
    REVIEW --> STOPPED: gate FAIL
    ADVANCING --> HOLD: new cohort data pending
    ADVANCING --> STOPPED: observed harmful regression
    ADVANCING --> COMPLETE: verified store progression
    STOPPED --> HOTFIX: new artifact/remediation
    HOTFIX --> CANARY: new release verification
    COMPLETE --> MONITORING: existing installs remain
~~~

**COMPLETE ở provider** nghĩa rollout schedule đạt cuối, **không** phải mọi active device đã cập nhật. Việc re-advance qua các cohort phải tuân **policy Apple/Google** riêng; state machine nội bộ không thể buộc App Store chọn phần trăm tùy ý.

### 5.2. Preflight → canary

Trước khi tiếp xúc users, hoàn thành P0 ACL/privacy/offline data regression tests, signing/artifact identity, crash mapping, backend compatibility, feature flag kill switch, monitoring coverage và on-call. Chọn canary nhỏ **theo khả năng từng provider** và ghi cửa sổ quan sát dự kiến; không hứa được nấc cố định ở iOS.

### 5.3. Canary → REVIEW

Canary cần **mẫu số đủ, SLI đúng, data freshness, cohort so được với stable, và không có critical errors**. Nếu chỉ có 100 operations, không tự suy tỷ lệ 0% failures là bảo đảm an toàn; ngưỡng confidence/min sample phải được xác định trước. Một security P0 đã xác minh **STOP ngay**, không chờ vài nghìn operations để có ý nghĩa thống kê.

### 5.4. HOLD không giống STOP

HOLD là **đóng băng tăng audience** khi thiếu bằng chứng hoặc lỗi chưa được xác nhận; dữ liệu hiện tại tiếp tục đến/được điều tra, thiết bị đã nhận build vẫn chạy. STOP/HALT có thể dùng khi đã có nguy cơ nghiêm trọng cần **chặn phân phối tiếp** theo provider, đồng thời kích hoạt mitigation. Chính sách có thể yêu cầu STOP ngay cả khi còn thiếu số liệu nếu risk đủ lớn.

### 5.5. STOP → HOTFIX → CANARY mới

Nếu phải sửa binary, tạo build/version mới theo rules, test lại, sign/upload/approve mới và bắt đầu monitoring trên **cohort của bản hotfix**. Không lấy PASS metrics của binary lỗi cộng với hotfix để tuyên bố hotfix đạt sample; hai populations khác identity và có potential confounding.

### 5.6. RESUME cần hậu kiểm

Chỉ RESUME khi root cause đã được xác định/mitigated, remaining users không còn bị exposure mới theo kế hoạch, tests/regression và provider state được xác minh. Nếu lỗi còn nằm trong **same binary** nhưng chỉ được chặn qua server-side feature flag, phải test flag hoạt động trên thiết bị **offline, cached config, app cold/warm, backend fallback**; “kill switch enabled” chưa chắc là user behavior đã dừng.

## 6. Release scorecard: một bảng hành động, không phải điểm trung bình

### 6.1. Những cột bắt buộc

| Gate | Nguồn bằng chứng | PASS nghĩa là | FAIL/BLOCKED nghĩa là |
|---|---|---|---|
| Identity/signing | AAB/IPA cuối + store receipt | Đúng build đã phê duyệt | NO-GO sai artifact/Team |
| Privacy/authorization | ACL tests, SDK egress review | Không rò user content/token | P0 STOP |
| Durable local save | DB transaction + relaunch tests | Không mất phiếu sau kill/restart | P0 STOP |
| Sync integrity | Server ACK/idempotency reconciliation | Không báo synced giả/mất mutation | STOP/HOTFIX |
| Crash/ANR/hangs | Play/App diagnostics và CI symbols | Dưới ngưỡng, đủ dữ liệu | STOP/HOLD tùy impact |
| Startup/energy | Per-cohort latency/power metrics | Không regression đáng kể | HOLD/triage |
| Backend health | API route, 5xx, authz aggregate | Hỗ trợ current & prior client | HOLD/STOP |
| Sample/coverage | Eligible counts, reporting freshness | Có đủ bằng chứng đáng tin | HOLD khi thiếu |
| Provider state | Play/App Store Connect actual status | Action available, đúng track | PENDING/BLOCKED |
| Decision authority | Release owner, on-call, approver | Có người chịu trách nhiệm | NO-GO khi thiếu |

### 6.2. Tình trạng nên dùng

- **PASS:** requirement đã kiểm bằng observed evidence gắn exact build/cohort.
- **FAIL:** observed requirement không đạt hoặc regression đã xác minh.
- **UNKNOWN:** chưa có dữ liệu hoặc định nghĩa/nguồn không chắc.
- **NOT_RUN:** required test chưa được thực thi.
- **BLOCKED:** không thể kiểm vì API/vendor/permissions/infrastructure.
- **NOT_APPLICABLE:** đã được phê duyệt không thuộc scope, có lý do.

**Không tính UNKNOWN/NOT_RUN thành PASS**. Một rollout scorecard 9/10 PASS vẫn **NO-GO** khi mục FAIL là P0 tenant data leak.

### 6.3. Điều kiện AND, không phải bình quân

~~~text
EligibleForAdvance =
    SignedArtifactVerified
    AND RequiredTestsPass
    AND CriticalSecurityPrivacyGatesPass
    AND RequiredSLIsPass
    AND QualityDataFreshEnough
    AND MinimumSampleMet
    AND NoOpenP0Incident
    AND StoreAndApproverAuthorized
~~~

Đây là **pseudocode** cho policy, chưa là rule engine. Ghi exception governance tường minh nếu một optional gate có thể override; critical identity/privacy/security checks không được miễn bằng điểm trung bình.

### 6.4. Cần chuẩn bị hành động trước khi nhìn metric

Trước rollout, quyết định rõ: **nếu X vượt ngưỡng trong Y window với tối thiểu Z operations → halt**, ai có quyền bấm, alert đến đâu, cách kiểm provider receipt và kênh thông báo incident. Nếu đợi tới lúc dashboard đỏ mới tranh luận định nghĩa “nặng”, đội sẽ mất thời gian trong lúc thêm người dùng nhận lỗi.

### 6.5. Khi một gate thiếu dữ liệu

Một Android build mới có 0 crash reports nhưng Play data chưa đến không thể ghi crash PASS. Một iOS bản mới chưa có MetricKit daily payload không có nghĩa không có hangs. Ghi **UNKNOWN + next evidence source + deadline review**, duy trì current rollout/hold, và dùng backend/device smoke nếu phù hợp. Khi nghi P0, chọn STOP theo incident policy dù metric bị thiếu.

### 6.6. Có thể cho phép tiến bước theo feature risk

Một thay đổi chỉ màu icon có risk khác với migration offline DB hoặc auth token policy. Preflight quy định **risk class** và required tests/SLO/canary size tương ứng; tuy nhiên cùng một lỗi cross-tenant hoặc mất dữ liệu vẫn chặn toàn bộ lớp risk. Đừng dùng “low risk” để bỏ qua lỗi critical đã xuất hiện.

## 7. Xây hệ thống SLI/SLO và error budget theo hậu quả người dùng

### 7.1. SLIs cần có owner và denominator

**Service-level indicator (SLI)** là đo lường cụ thể, ví dụ tỷ lệ logical offline saves thành công. **Service-level objective (SLO)** là ngưỡng/khoảng thời gian được phê duyệt cho SLI. **Error budget** là phần allowable failure theo SLO; không phải quota được phép làm mất dữ liệu nhạy cảm. SLO phải gắn outcome, không chỉ số request telemetry gửi thành công.

### 7.2. Gợi ý tín hiệu cho FieldNotes

| SLI | Numerator | Denominator | Phạm vi |
|---|---|---|---|
| Local save durable success | Unique DB transactions committed và đọc lại thành công theo contract | Unique eligible local save attempts | Android/iOS candidate |
| Outbox confirmed | Unique operations server ACKed | Unique eligible sync operations đã đủ window | Offline/sync |
| Terminal sync failure | Unique operations kết thúc failure | Unique eligible operations | Backend/client |
| API 5xx rate | Requests 5xx | Requests hợp lệ cùng route/window | Backend |
| Cold startup slow fraction | Cold launches vượt latency threshold | Cold launches đo được | Per build/OS |
| Crash metric | Provider-defined crash-affected population | Provider-defined active population | Android Play |
| Hang/diagnostic rate | Valid hang diagnostics hoặc supported aggregates | Mẫu số do nguồn quy định | iOS |
| Cross-tenant authorization leak | Confirmed exposures unauthorized | **Không “cho phép” lỗi P0** | Security incident |

### 7.3. Tính tỷ lệ bằng một mẫu số nhất quán

\[
\operatorname{LocalSaveFailureRate} =
\frac{\text{unique terminal failed local saves}}
{\text{unique eligible local save attempts}}
\times 100\%.
\]

Một user nhấn Save và hệ thống retry 3 lần không tự biến thành 3 logical saves. Nếu app đưa Snackbar “Saved” trước khi DB transaction committed, đó là vấn đề **product correctness**, không giải bằng dashboard. Nên có integration test force-stop/relaunch để xác nhận durability.

### 7.4. Đồng bộ: “đã queue” khác “đã tới server”

Một outbox operation có thể đang **DEFERRED_OFFLINE**, **RETRY_SCHEDULED**, **SERVER_ACKED** hoặc **TERMINAL_FAILED**. Nếu tính ACK rate, cần xác định eligibility (có mạng/chạy đủ window) và đếm **unique operations**, không dùng tổng HTTP send attempts. Không tự coi pending vài ngày khi user offline là data loss; nhưng backlog age quá dài là signal về UX và failure handling.

### 7.5. Error budget không hợp thức hóa P0

Ví dụ SLO availability 99,9% có error budget 0,1% ở service mức aggregate, **nhưng một trường hợp USER-B xem nội dung phiếu USER-A đã xác minh là P0**: dù aggregate 99,999% request vẫn đúng, cần STOP/containment. Tương tự token exfiltration hoặc queue xóa operation trước server ACK là critical invariant, không đưa vào “allowable failures”.

### 7.6. Guardrails phải gắn window

Một threshold “failure rate 2%” thiếu meaning nếu không nói **trong 30 phút/24 giờ, theo unique attempts hay users, đâu là minimum sample, có data freshness và so cohort nào**. Rủi ro hiếm P0 phải dùng invariant/alerts độc lập thay vì chờ đủ mẫu. KPI sản phẩm như retention/engagement không được thay integrity indicators.

## 8. Android: Play Console Android vitals và release dashboard

### 8.1. Android vitals đo đối tượng nào?

**Android vitals** có **user-perceived crash rate** và **user-perceived ANR rate** theo định nghĩa Google Play. Daily active user ở đây là một người dùng sử dụng ứng dụng trên **một thiết bị trong một ngày**, một người dùng dùng hai thiết bị có thể được tính hai device-user observations. Một crash callback từ SDK không phải là một DAU bị crash; phiên bản và device/OS cohorts phải được xác định đúng.

### 8.2. SLI crash sessions tự đo là chỉ số khác

Một crash SDK có thể tính **crashed sessions / observed sessions**, còn Play tính **affected DAU / eligible DAU** và chỉ include một số user-perceived events. Không được nối hai series rồi gọi “Android crash rate”, cũng không chia Play numerator cho backend active user denominator. Nếu khác nhau, điều tra coverage, consent, reporting lag, definition và source chứ không tùy tiện sửa tỷ lệ.

### 8.3. ANR không đồng nghĩa crash

ANR phản ánh ứng dụng không phản hồi, thường liên quan main-thread blockage/locks/IO. Một release có 0 crashes vẫn có thể ANR cao; ANR thường nghiêm trọng với app camera/database. Với WorkManager, background task bị trì hoãn theo OS constraints **không tự là ANR**; cần phân biệt task scheduling với UI thread stalls.

### 8.4. Release dashboard Play Console

Google Play **release dashboard** cho so releases theo installs/updates, uninstalls, ratings/reviews, crashes và ANRs; có definitions/time windows riêng và labels ví dụ **crashes per 1,000 devices**. Đọc bảng **release comparison** chứ không lấy screenshot tổng quan all versions để gắn cho candidate. Play có dữ liệu theo Pacific Time cho install-related stats; so với logs UTC phải chuẩn hóa ngày/giờ. Nguồn: [Play Console Help — Review your app's data per release](https://support.google.com/googleplay/android-developer/answer/7383463).

### 8.5. Crash/ANR core vitals ảnh hưởng discoverability

Google Play có các **bad behavior thresholds** cho core vitals, có thể thay theo thời gian; hãy xem trực tiếp Play Console/Android Developers khi đặt external guardrail. **Internal release-stop threshold** có thể nghiêm ngặt hơn và phải gắn product risk, không chỉ dùng ngưỡng store. Không nhầm một “per-device bad behavior threshold” với global 100% rollout GO threshold.

### 8.6. Cần phân đoạn Android OS/device/network

Nếu candidate lỗi trên Android 15 ở một nhóm model, global average có thể che regression; kiểm per-platform/OS major/device family **khi mẫu đủ và privacy rules cho phép**, avoid arbitrary raw device IDs. Đặc biệt kiểm permissions, background execution, camera/media import và offline DB migration trên những phiên bản Android thực sự được phân phối.

## 9. iOS: App Store Connect, MetricKit và chất lượng theo phase

### 9.1. App Store Connect không là real-time app health stream

App Store Connect có app analytics, crash reports, review ratings và trạng thái phased release theo provider; data availability/aggregation khác nguồn SDK tự thu. Một bản phased day 2 nhưng không thấy crash trong provider reports chưa đủ kết luận safe. **Manual downloads** có thể tạo exposure ngoài nhóm auto-update phase.

### 9.2. MetricKit reports có độ trễ và khác giữa OS versions

Apple mô tả MetricKit là framework cho metrics/diagnostics hệ thống; metrics thường liên quan **chu kỳ tổng hợp 24 giờ**, trong khi diagnostics có delivery paths khác. Trong iOS 27+, **MetricManager** Swift API mới cung cấp **MetricReport/DiagnosticReport** theo asynchronous sequences; apps còn hỗ trợ iOS cũ phải có availability-aware integration với API phù hợp. MetricKit report đến muộn không tự là app khỏe. Nguồn: [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit).

### 9.3. iOS hangs, startup và memory

Theo dõi **app launch time distributions, hangs, crash diagnostics, memory exceptions, energy** khi API/support cho phép, per build/OS cohort. Không cộng iOS hang count với Android ANR count rồi gọi một “global ANR rate” vì definitions khác. Đối với camera/large attachments FieldNotes, nên có binary-specific smoke tests cho memory peak và process termination.

### 9.4. Dsym và build selection

Một release có app version 2.6.0 nhưng build 2608 và 2609, cần map diagnostics về **đúng CFBundleVersion/provider build**, và dSYM/Mach-O UUID match. Nếu symbolication thiếu, phải đánh **TRIAGE_BLOCKED/UNKNOWN**, không ghi không có regression. App Store selected build có thể khác TestFlight build đã test; approval cần gắn đúng identity.

### 9.5. Apple phase percentage không là active user percentage

Theo Apple, ngày phased release tương ứng **mẫu ngẫu nhiên người dùng bật automatic updates**, và **người dùng khác vẫn tải thủ công**. Một ngày 5% không có nghĩa 5% MAU đã chạy, cũng không đảm bảo chỉ 5% tổng installed users thấy regression. Muốn tính outcome phải có **actual observation/eligible denominator**, tách manual-download exposure nếu có evidence.

### 9.6. Pause, resume và hậu quả cho device đã cài

Phased release pause chỉ ngăn lịch tự động tiếp tục theo cơ chế Apple; **không gỡ build đã cài, không chặn mọi manual downloads**, và không khiến all previously updated users quay về binary cũ. Nếu có P0, có thể cần **remote feature kill switch/server-side mitigation + expedited hotfix**, tùy policy và Apple review. Đừng nói “iOS đã rollback” chỉ vì button Pause được nhấn.

## 10. Telemetry cho quyết định rollout: dữ liệu tối thiểu, đúng nguồn

### 10.1. Những trường thường đủ

Một event kỹ thuật như **local_save_failure** có thể mang **event/schema version, platform, build ID, coarse OS major, reason enum, duration bucket, outcome**, không cần note text, user/tenant ID, screenshot, file path, GPS hoặc bearer token. Với backend counters thường có thể tính aggregate authoritative outcomes thay vì gửi per-operation raw events từ client.

### 10.2. Data minimization trước khi xuất thiết bị

~~~json
{
  "event_name": "sync_result",
  "schema_version": 2,
  "platform": "android",
  "release_build": "2.6.0-2609",
  "result": "terminal_failed",
  "reason_code": "SERVER_TIMEOUT",
  "attempt_count_bucket": "3_5",
  "network_bucket": "cellular"
}
~~~

Đây là **synthetic event**, không có actual customer ID/Note fields. Validate enum/schema ngay ở client, server kiểm lần nữa. Không serialize raw Exception.toString, HTTP Authorization headers, URL query hoặc DB row để “phòng khi cần debug”.

### 10.3. SDK/bộ thu cũng có thể thất bại

Nếu collector 503, user offline, app process killed, privacy opt-out, SDK auto-capture disabled, attribution không có — data coverage không đầy. Dashboard cần **last seen, ingestion gap, dropped count, sample status và source definitions**; nếu không có dữ liệu thì nói **UNKNOWN**, không hiển thị 0 failures như một số đo có thật.

### 10.4. Privacy và SDK bên thứ ba

Các SDK crash/performance có thể tự thu **IP, device metadata, session IDs, breadcrumbs hoặc network URLs** tùy cấu hình. Rà **Apple App Privacy details, PrivacyInfo.xcprivacy, Google Play Data safety, vendor processing/retention và consent/processing policy** theo actual app/SDK behavior. Những dữ liệu từ FieldNotes như tên kỹ thuật viên, phiếu công việc và ảnh không được tự dùng để phân tích chất lượng rollout.

### 10.5. Debug logs cần chống rò dữ liệu

Một stacktrace có exception message chứa note title có thể tới vendor dù event schema đã giảm fields. Cần sanitized error classification, do-not-collect rules, runtime network capture với synthetic PII canaries và restricted crash attachments. Khi kiểm privacy, **thành công là payload không chứa dữ liệu cấm** ở client, network, collector logs và vendor export.

### 10.6. Không để telemetry ảnh hưởng nghiệp vụ

Khi analytics upload fail, **local DB save và business outbox vẫn phải chạy**. Telemetry queue có quota/TTL, priority thấp, backoff/jitter; không chiếm storage khiến note mất, không tạo foreground service chỉ để gửi optional events. Data-quality gate quan trọng nhưng không được biến rollout health collector thành điểm lỗi mới của app.

## 11. Định nghĩa exposure và đúng mẫu số cho từng phép đo

### 11.1. Một sơ đồ release có nhiều mẫu số

~~~text
Store audience eligible
  -> store assigned/offered update
      -> new version installed
          -> app opened (active installed build)
              -> feature entered
                  -> operation attempted
                      -> operation completed/failed
                          -> telemetry received
~~~

**Không được rút gọn** các tập này thành một tỷ lệ duy nhất. “Play staged 10%” nói phân phối, không là 10% DAU đã mở. “1.500 server requests” không là 1.500 users. “1.000 received events” không có nghĩa đủ 1.000 unique operations nếu exporter retry.

### 11.2. Logical operation so với attempts

Một kỹ thuật viên bấm Save một lần; DB write retry hai lần rồi commit. **Một logical save**, có thể **ba low-level attempts**. Tương tự outbox gửi cùng mutation 4 lần trước server ACK: một logical sync operation, bốn network attempts. Nếu muốn đo retry load, đếm attempts; nếu muốn đo confirmed sync success, dùng unique operations. Mỗi SLI phải ghi riêng.

### 11.3. Provider DAU và business users

Android vitals daily active users tính per device-day theo provider. Backend có thể có **tài khoản active 7 ngày**, khác về đơn vị và time zone. Đừng gộp numerator Play user-perceived crashes với denominator server users. Trên iOS, App Analytics/MetricKit có mẫu số và phương pháp collection/eligibility riêng. Không đặt tên tất cả là “CrashRate” mà không có source suffix.

### 11.4. Đếm cohort theo installed build thực tế

Gắn release/build ID đọc từ signed binary, không dùng remote flag hoặc tên git branch để suy version. Khi iOS user cập nhật thủ công trước scheduled auto-update phase, họ có candidate binary; cần phân đoạn theo **observed actual build**, không chỉ scheduled phase day. Với Android cũng phân biệt eligible vs installed vs active.

### 11.5. Bất định khi user offline hoặc mất consent

Một thiết bị FieldNotes có thể lưu 40 phiếu offline nhưng không upload analytics vì collector không có mạng hoặc user tắt optional diagnostics. Nếu chỉ đếm received client events, denominator bị thiếu. Nếu backend có authoritative ACKs thì dùng source đó cho server-side sync; local-save correctness vẫn cần client/device instrumentation and tests với coverage rõ. Không điền 0 offline saves cho thiết bị không gửi report.

### 11.6. Instrumentation version là một phần dữ liệu

Nếu candidate thay instrumentation từ **save_failed khi DB exception** sang **save_failed khi UI retry cancel**, cùng event name có meaning khác. Phải **bump schema/metric-definition version** hoặc normalize trước so. Một chất lượng thật không đổi có thể cho biểu đồ cải thiện/xấu đi chỉ vì cách đo đổi.

## 12. Độ trễ, data freshness và unknown — dừng so sánh khi dữ liệu chưa tới

### 12.1. Ba mốc thời gian

- **event_time:** khi lỗi/success xảy ra trên thiết bị hoặc server.
- **received_time:** khi collector nhận report.
- **decision_time:** khi người có thẩm quyền xem scorecard và ra action.

Android offline WorkManager/iOS background tasks có thể gửi sau khi mạng quay lại; MetricKit metrics theo chu kỳ tổng hợp; App Store/Play reports có thời gian xử lý. So “hôm nay” cần định nghĩa rõ các mốc.

### 12.2. Freshness gate

Một policy có thể yêu cầu **ít nhất 90% expected counter coverage trong 30 phút gần nhất** đối với backend metrics đã được đo đầy đủ, hoặc yêu cầu provider diagnostics window gần ngày phát hành. Đây chỉ là **policy mẫu**, phải định nghĩa cách ước lượng expected coverage. Khi thiếu 30% telemetry, không tính rate “0/0 = 0%” và GO; đánh **UNKNOWN/HOLD**, tìm nguồn thay thế.

### 12.3. Không suy metric missing từ install count

Nếu iOS phased day 2 đã phục vụ bản mới cho một phần auto-updates, nhưng **MetricKit daily payload chưa đến**, không có cơ sở kết luận bản mới không crash. Nếu crash provider báo 0 events trong 2 giờ, kiểm SDK init/consent/network, symbolication và active exposure. Data quality không đạt → bổ sung kiểm thử/quan sát, không tô xanh.

### 12.4. Sample / no sample / zero count khác nhau

~~~text
Observed eligible events = 1,000; observed failures = 0
  -> measured zero failures IN OBSERVED COHORT (uncertainty remains)

Observed eligible events = 0; observed failures = 0
  -> NO OBSERVATIONS, NOT zero failure rate

Expected 1,000; only 300 events received; failures = 0
  -> DATA_INCOMPLETE; cannot infer population failure rate

Provider diagnostics not yet available
  -> PENDING_REPORT; no claim about crash absence
~~~

### 12.5. Offline delayed events làm lệch rollout time window

FieldNotes Android beta offline cả ngày, upload telemetry vào sáng hôm sau. Nếu backend phân loại bằng **received_time** mà không biết source event window, regression có thể xuất hiện sai ngày hoặc sai phase. Giữ **bounded event-time bucket** và received time, clock-skew policy, tránh gửi exact per-user timestamp/GPS chỉ vì cần analytics.

### 12.6. Một provider outage là một blocker đo lường

Play Console API, App Store Connect API hoặc crash vendor có thể trả 429/503, timeout hay processing pending. Rút ra **“không lấy được evidence”** chứ không “PASS”. Record attempt/response/error, retry có backoff theo provider guidance và giữ last verified data với **age/staleness badge trong dashboard**; không dùng last week's pass để sign hôm nay.

## 13. Minimum sample size, confidence và nhìn nhận regression

### 13.1. Tỷ lệ từ mẫu nhỏ nhiễu mạnh

Trong 20 sessions, 1 crash cho tỷ lệ 5%. Trong 10.000 sessions, 500 crashes cũng là 5%, nhưng bằng chứng ổn định hơn. Cùng point estimate không có cùng uncertainty. **Đặt minimum sample trước khi rollout**, phù hợp mức độ hiếm của failure và expected impact.

### 13.2. Ước lượng tỷ lệ nhị thức

Nếu dữ liệu là **n unique independent-ish eligible operations** và **x failures**, point estimate:

\[
\hat{p}=\frac{x}{n}.
\]

Một Wilson interval (với giả thiết Bernoulli/independence phù hợp) có center:

\[
c=\frac{\hat{p}+\frac{z^{2}}{2n}}{1+\frac{z^{2}}{n}},
\]

và half-width:

\[
h=\frac{z\sqrt{\frac{\hat{p}(1-\hat{p})}{n}+\frac{z^{2}}{4n^{2}}}}
{1+\frac{z^{2}}{n}}.
\]

**Interval = [c−h, c+h]**. Với 95% confidence, z≈1,96. Nhưng mobile data thường **clustered theo user/device/tenant, sampled, missing và autocorrelated**; Wilson naive có thể đánh giá thấp uncertainty nếu coi các attempts tương quan là độc lập. Phải ghi assumptions, tránh biến công thức thành giấy bảo đảm.

### 13.3. Zero failures không là zero risk

Với 0 failures trong n trials độc lập-ish, quy tắc xấp xỉ “rule of three” cho 95% upper bound là **~3/n**. Ví dụ n=100 thì upper bound khoảng **3%**; n=10.000 khoảng **0,03%**. Đây chỉ là illustration thống kê cho Bernoulli trials, không bảo đảm rủi ro security exploit/rare tenant leak. **P0 còn cần invariant tests và threat-model-based validation**.

### 13.4. Kiểm mức tăng tương đối và tuyệt đối

Stable failure 0,5%, candidate 1,5% có **+1,0 điểm phần trăm**, relative **3×**. Bài báo cáo phải nói cả hai, n và window. Một relative increase 100% từ 0,01%→0,02% không có cùng impact với 5%→10%; severity dựa absolute harm, affected population và product criticality.

### 13.5. Threshold có thể dùng hai tầng

- **Safety stop:** known P0/critical invariant failure hoặc observed regression vượt hard threshold với evidence đáng tin. Có thể dừng ngay dù sample nhỏ khi impact nghiêm trọng.
- **Advance:** minimum exposure/sample, quality data coverage, no critical incident, reliable SLI under threshold, comparison confidence phù hợp và approver.

Đừng dùng ngưỡng advance làm lý do **không dừng khi P0**. Ngược lại, thiếu min sample trong khi metrics xanh là **HOLD**, không phải STOP do regression đã chứng minh.

### 13.6. Định nghĩa sample size theo mục tiêu

Nếu mục tiêu là local-save failure rate, **n=unique local save attempts**; nếu mục tiêu crashes per active users, **n=provider-defined DAU/device-day**. Một launch session có thể tạo 20 API requests nhưng chỉ 1 local save; cộng requests để đạt n cho save SLI là sai. Những devices ít hoạt động có thể chưa gặp feature risky dù rollout % cao.

## 14. Sequential monitoring: nhìn dashboard liên tục cũng cần policy

### 14.1. “Peeking” có thể tạo false positives

Nếu cứ mỗi 5 phút thử một hypothesis test p<0,05 và dừng khi thấy có ý nghĩa, **family-wise false alarm risk** tăng so với một lần test định trước. Nhiều đội mobile liên tục nhìn dashboard để bảo vệ users là cần thiết, nhưng không nên tuyên bố một p-value từ test không được thiết kế sequential là bằng chứng chắc chắn.

### 14.2. Những cách thực tế

- **Fixed decision windows:** định trước review sau 2h, 6h, 24h kèm min exposure.
- **Sequentially valid method:** dùng confidence sequences/alpha spending hoặc framework thử nghiệm liên tục đã phê duyệt.
- **Guardrail thresholds + trend/context:** dùng ngưỡng operational/triage, không gọi thành kiểm định nhân quả khi chưa đủ assumptions.
- **Incident overrides:** verified P0/clear critical regression không chờ statistical significance.

Chọn phương pháp theo safety impact, nguồn dữ liệu, số lần kiểm và power; không coi mô hình phức tạp thay được triage kỹ thuật.

### 14.3. Multiplicity theo thiết bị, OS, route

Bạn có thể kiểm 10 thiết bị × 5 OS × 12 metric. Nếu chọn cohort xấu nhất sau khi nhìn và tuyên bố đây là primary hypothesis, dễ bị multiple comparisons bias. Định trước **primary guardrails** và exploratory drilldowns; có cơ chế escalation cho bug thiết bị thật dù chỉ một cohort nhỏ nhưng critical.

### 14.4. Không “đợi đủ 1.000” khi dữ liệu P0 rõ ràng

Nếu một synthetic test chứng minh USER-B đọc được ảnh của USER-A bằng client candidate, **STOP ngay** để giảm tiếp xúc, dù chưa có 1.000 active users. Đây là **invariant violation**, không cần 95% confidence interval về tần suất trong production.

### 14.5. Tăng rollout theo quyết định, không chỉ theo timer

Một mốc iOS phased có lịch tự động; đội cần **monitor liên tục và pause kịp** khi gate fail, không giả iOS dừng chờ approval ở mỗi nấc như Android. Với Android có thể chọn nấc thủ công; approval/monitoring window phải được ghi cho từng increase.

### 14.6. Predefine stop-loss và recovery

Đặt các hành động khi **failure rate vượt threshold, symbolication missing, backend 5xx spike, security report hoặc store API outage**. Có thể HOLD khi không đủ dữ liệu, STOP nếu critical; mỗi action phải có **owner, time target, provider mechanism, rollback plan và notification**, không để on-call tùy tiện chọn dựa cảm giác.

## 15. Cohort confounding và Simpson's paradox: trung bình đẹp có thể che lỗi

### 15.1. Stable và candidate không hoàn toàn ngẫu nhiên

Google Play staged audience và Apple auto-update groups có selection rules; thiết bị được cập nhật có thể khác OS/network/hardware/engagement. Internal testers thường có mạng tốt và phiên bản OS mới, trong khi production công trường có offline kéo dài. So average toàn bộ stable với candidate ít giờ tuổi mà không match cohort có thể đánh lừa.

### 15.2. Ví dụ Simpson's paradox (fixtures)

| Cohort | Stable failed/eligible | Stable rate | Candidate failed/eligible | Candidate rate |
|---|---:|---:|---:|---:|
| Wi-Fi | 10/1.000 | **1%** | 180/9.000 | **2%** |
| Cellular | 450/9.000 | **5%** | 6/100 | **6%** |
| Tổng | 460/10.000 | **4,60%** | 186/9.100 | **2,04%** |

Ở cả hai cohort, candidate đều **xấu hơn** (Wi-Fi 2% so với 1%; cellular 6% so với 5%) nhưng **tỷ lệ gộp candidate lại thấp hơn** (2,04% so với 4,60%) do candidate có tỷ trọng Wi-Fi lớn. Đây là một ví dụ **Simpson's paradox**: tổng trung bình “đẹp hơn” **không** chứng minh binary mới an toàn hơn. Hãy so **per-cohort rates, composition và tác động tuyệt đối** trước khi quyết định; không dùng global aggregate để bỏ qua một nhóm bị tổn hại.

### 15.3. Regression có thể chỉ ở một OS major

Android 15+ permission/lifecycle thay đổi có thể tăng camera failures; iOS 27 có API availability khác. Nếu global crash thấp nhưng iOS OS mới có hang spike trên thiết bị ít user, cần kiểm impact severity và eligibility. **Thiếu đủ mẫu cho cohort nhỏ không có nghĩa risk bằng 0**; có thể kéo dài canary hoặc targeted regression tests.

### 15.4. Đồng thời backend deploy ảnh hưởng cả stable/candidate

Nếu backend service vừa rollout một schema mới, cả app stable và candidate đều sync fail. Phân tích **difference-in-differences** hoặc control cohort có thể giúp điều tra, nhưng cần assumptions (parallel trends). Không vội quy mọi error cho mobile binary, cũng không đổ backend để bỏ qua mobile behavior. Incident response ưu tiên giảm harm trước, root cause sau.

### 15.5. Product mix và seasonality

Kỹ thuật viên có thể lưu nhiều ảnh vào chiều tối, hoặc chiến dịch tạo spike ngày đầu. Candidate cohort có nhiều heavy users nên latency cao; nếu metric distributions khác nhau, compare similar usage/operation types. Đừng tự cắt “outlier khó chịu” khỏi denominator để pass. Document exclusions trước khi review.

### 15.6. Một chart nên có tiêu đề đủ thông tin

Ví dụ **“Android local_save_terminal_failure_rate, build 2.6.0-2609, 2026-12-15 00:00–06:00 UTC, unique eligible saves, sample n=850, 100% backend-confirmed, no missing events”** rõ hơn “Save failure: 1.2%”. Nếu sample được chọn theo consent/only-online, ghi coverage/bias; chớ nói “100% observed” khi thật ra chỉ một subset.

## 16. Offline-first FieldNotes: điều kiện dừng nghiêm trọng hơn crash đơn thuần

### 16.1. Mô hình dữ liệu có nhiều trạng thái

~~~mermaid
flowchart TD
    USER["User edits note"] --> SAVE{"Local durable transaction?"}
    SAVE -->|No| ERROR["LOCAL_SAVE_FAILED"]
    SAVE -->|Yes| LOCAL["LOCAL_COMMITTED"]
    LOCAL --> OUTBOX["Pending mutation in outbox"]
    OUTBOX --> OFFLINE{"Network permitted?"}
    OFFLINE -->|No| DEFER["DEFERRED_OFFLINE"]
    DEFER --> OUTBOX
    OFFLINE -->|Yes| SEND["Send with idempotency key"]
    SEND -->|Server ACK| ACK["SERVER_CONFIRMED"]
    SEND -->|Retriable| RETRY["RETRY_SCHEDULED"]
    RETRY --> OUTBOX
    SEND -->|Permanent| TERMINAL["TERMINAL_FAILED"]
~~~

**LOCAL_COMMITTED** là lưu cục bộ bền vững. **SERVER_CONFIRMED** là server áp dụng đúng mutation và trả acknowledgment theo contract. “Saved locally” không phải “Synced” và **HTTP 200** có thể chưa đủ nếu backend có business-level ACK/revision semantics.

### 16.2. Những invariants cần test P0

- Sau local transaction success, force-stop/process death và mở lại vẫn thấy phiếu đúng người sở hữu.
- Khi app đang upload Ảnh A, crash/restart không mất record outbox/attachment reference.
- Outbox không đánh DONE trước khi server xác nhận mutation/revision.
- Retry dùng idempotency key nghiệp vụ ở backend, không tạo duplicate work orders.
- Logout USER-A/login USER-B không hiển thị local cache/thumbnail A.
- Permission denied hoặc offline không làm app ghi success rồi drop data.
- DB migration giữa app versions giữ dữ liệu hoặc rollback path theo schema compatibility.
- Background worker bị OS trì hoãn không gây mất queue.

Các tests này quan trọng hơn một crash rate thấp: app có thể không crash nhưng âm thầm mất phiếu, đặc biệt khi offline.

### 16.3. Deferred không tự terminal failure

Một kỹ thuật viên ngoại tuyến 18 giờ có 20 pending notes. Nếu outbox chưa thể gửi do không có mạng, **pending/deferred** là trạng thái có thể đúng; không tính hết thành “terminal failed sync” chỉ để làm báo cáo đỏ. Tuy nhiên UI phải nói rõ local vs cloud, backlog growth và nguy cơ hết disk. Đặt SLI độ tuổi backlog hợp lý cho business requirements.

### 16.4. Eligibility theo window

Để tính confirmed rate, định nghĩa **eligible operations** đã online/đủ retry window và không bị user-cancelled theo policy. Không chia 400 ACK cho 400 ACK+300 queued offline để nói server thất bại 43%, nếu 300 chưa eligible. Nhưng cũng không loại **terminal failures** khỏi denominator để làm tỷ lệ đẹp.

### 16.5. Thiết bị offline và remote kill switch

Nếu một bug nằm trong logic local-save chạy offline, **remote flag không thể đến đúng mọi máy ngay**. Khi STOP rollout trên store, các máy đã cài vẫn có bug và chưa chắc đã online. Mitigation phải dựa app-local safe default/version gate, fail-safe policy, user communication hoặc hotfix khi có thể, không hứa server flag là rollback tức thời.

### 16.6. Data recovery plan

Khi nghi mất phiếu, ưu tiên backup/DB integrity logs tối thiểu, safe sync behavior và incident evidence bảo vệ quyền riêng tư; tránh “clear app data/reinstall” có thể xóa dữ liệu chưa đồng bộ. Support runbook cần cảnh báo rõ và gắn version/symptom, không bắt users gửi raw note content lên public crash analytics.

## 17. Feature flags, remote config và backend compatibility không phải phép màu

### 17.1. Có hai trục rollout khác nhau

- **Binary distribution:** Store cài một phiên bản AAB/IPA mới.
- **Feature exposure:** App đang cài binary có một flag bật cho cohort/tenant/user theo policy.

Bạn có thể giữ binary ở 20% nhưng bật tính năng mới chỉ cho 5% active users trong đó, hoặc ship code disabled rồi bật sau. **Tỷ lệ phân phối không đồng nghĩa tỷ lệ feature exposed**. SLI phải gắn cả **binary build và effective flag version** khi cần, mà không làm lộ persistent user IDs.

### 17.2. Các giới hạn của flags

Một remote flag có thể:
- Chưa được fetch vì offline/low-power;
- Bị cache trong app đã mở;
- Nhận callback sau khi view đã dùng code path;
- Có default value khác khi config service outage;
- Không tác động tới code chạy trước init hoặc DB migration;
- Thay đổi semantics của cohort so stable.

Do đó mỗi critical flag phải có **safe default**, fetch policy, TTL, scoped targeting, freeze/kill operation và test outage/offline. Không đặt business security enforcement hoàn toàn ở client flag.

### 17.3. Contract-versioned backend

Nếu phiên bản mới ghi DB schema/queue payload mà phiên bản cũ không đọc được, **rollback binary bằng hotfix/store** có thể không giúp user. Một backend rollback cũng có thể từ chối queued operations mới. Cần compatibility matrix **old-client↔new-server, new-client↔old-server**, migration forward-only risk, rollback-safe feature toggles và server API version handling.

### 17.4. Immutable conditions thay vì silent config mutation

Khi app code không đổi nhưng remote config bật feature mới, đây là **new experiment/rollout exposure**; decision log phải ghi flag key/version/percentage và thời gian. Nếu critical issue xuất hiện sau config change, phân tích theo **effective configuration**, không chỉ app version.

### 17.5. Tính bảo mật của kill switch

Không cho client tự đặt **enableSecurityChecks=false** hoặc route bypass auth qua untrusted remote config. Backend ACL/policy phải fail closed. Kill switch nên tắt code path rủi ro hoặc switch sang safe fallback, không biến OFF thành bỏ kiểm quyền hoặc xóa data. Verify signing/authorization của config server và audit who toggled.

### 17.6. Tests bắt buộc

~~~text
FLAG ON + user online: feature works under authorized ACL.
FLAG OFF + user online: safe legacy fallback, data preserved.
FLAG ON cached + user offline: risk documented and mitigated.
CONFIG SERVICE 503: safe default, no UI crash/data loss.
FLAG changes during background sync: no duplicate mutation.
ACCOUNT A -> B: effective targeting and cache context reset.
APP COLD START: no risky feature before config/auth ready.
~~~

## 18. Lập lịch rollout canary: nấc phân phối, thời gian quan sát và người phê duyệt

### 18.1. Lộ trình nội bộ mẫu

Đối với Android cập nhật app, **một kế hoạch giả định** có thể là:
- Internal/closed track → functional/security and device smoke PASS.
- Production 1% → kiểm distributed installs/samples, P0 và crash.
- Production 5% → tiếp tục chỉ nếu 1% cohort đủ min sample/coverage.
- Production 20% → kiểm rộng device/region mix, backend load.
- Production 50% → kiểm support tickets, long-tail devices.
- Production 100% → chỉ khi tất cả critical release gates đạt.

**Google Play không tự tăng nấc** và provider percentage/eligibility cần verify tại mỗi lần action. Đây không phải universal mandated cadence; doanh nghiệp cần risk-adjusted policy.

### 18.2. Apple phased release cần khác lịch

Apple 7-day auto-update phases đã có schedule mặc định; đội phải **định trước thời điểm nhìn dashboard và khi nào PAUSE**. Không viết pipeline ép Apple “5% hôm nay, 7% ngày mai” nếu Console/API không cung cấp nấc đó. Manual download có thể khiến active candidate cohort tăng ngoài lịch; mô hình QA phải tính đến.

### 18.3. Mẫu rollout plan có điều kiện

~~~yaml
releaseDecisionPolicy:
  releaseId: "FN-ANDROID-2.6.0-R3"
  platform: "android"
  currentRolloutPercent: 5
  proposedPercent: 20
  required:
    noOpenP0: true
    privacyAuthzGates: "PASS"
    offlineDataIntegrityGates: "PASS"
    localSave:
      eligibleUniqueMin: 1000
      terminalFailureMaxPercent: 2.0
      observedCoverage: "VERIFIED"
    crashAnr:
      source: "PLAY_ANDROID_VITALS"
      status: "REQUIRES_FRESH_PROVIDER_EVIDENCE"
    backendHealth:
      status: "PASS"
    signedBuildIdentity: "PASS"
    approverRole: "RELEASE_MANAGER"
  onMissingEvidence: "HOLD"
  onCriticalFailure: "HALT_AND_INCIDENT"
  observedStatus: "NOT_VERIFIED"
~~~

Các ngưỡng là **fixtures minh họa**, không phản ánh chính sách thật của Android vitals hoặc FieldNotes. Khóa **source/definition/window/units** trong policy engine để tránh đọc nhầm numbers.

### 18.4. Không lấy elapsed time thay sample

Một ngày trôi qua có thể có 30 notes mới vì weekend, nên chưa đủ n=1.000. Ngược lại, high-volume app có thể đạt sample trong 30 phút nhưng crash/ANR provider report chưa cập nhật; cần đợi nguồn slow telemetry khi yêu cầu, hoặc dùng tested fallback/override governance. **Cửa sổ thời gian và sample size là hai gates khác nhau**.

### 18.5. Risk-based canary population

Phân phối quá hẹp tới một nhóm test-friendly cũng có thể không bao phủ OS cũ, tablet, low-RAM, camera heavy và offline network. Chọn **device/country/track eligibility theo store capabilities**, sau đó phân tích composition và đặc điểm sản phẩm. Không tự target sensitive cohorts chỉ để đạt metrics đẹp, và không dùng location/PII telemetry vượt purpose.

### 18.6. Change freeze và concurrent releases

Khi mobile candidate đang canary, backend service/feature flags cũng thay đổi liên tục thì attribution of regression khó. Áp **change calendar, freeze window/flag snapshots** hoặc đánh dấu change points trong dashboards; không nhất thiết đóng băng cả tổ chức nhưng phải có owner phối hợp và rollback plan riêng cho backend/mobile.

## 19. Store controls: HALT/PAUSE không xóa binary đã được phát

### 19.1. Google Play halt staged rollout

Halt một staged release ngăn **thêm users nhận phiên bản đang staged** theo Google Play; những người đã cài giữ nguyên. Resume ảnh hưởng nhóm đã được chỉ định theo provider rules và có thể tiếp tục percentage; không giả lập user eligibility bằng hash tự tạo trong mobile app. Ghi Console/API receipt và kiểm status sau action.

### 19.2. Google Play halt 100% release khi được hỗ trợ

Tài liệu Google Play hiện hành mô tả control **halt fully rolled-out release** cho các track hợp lệ ngoài internal test, với điều kiện có bản trước dùng được. Nó có thể làm bản cũ được phục vụ lại cho người chưa có binary bị halt; **không downgrade người đã nhận bản mới**. Đừng cố dùng khi đó là **first release** trên track hoặc bản trước bị policy violation; verify provider capability trước. Nguồn: [Google Play Help — Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429).

### 19.3. Apple phased release PAUSE

Pause từ App Store Connect/API chỉ thay **tiến trình auto-updates**, không chặn user **tải thủ công** binary đang available. Tổng pause allowance theo Apple là **30 ngày** trong chính sách được kiểm; resume tiếp tục phase. Khi STOP do P0, tiếp tục containment phía server/feature flags và hotfix, không chỉ bấm Pause rồi coi issue resolved.

### 19.4. Store action là event cần xác nhận

Một tool gọi API có thể timeout sau khi provider đã nhận action, hoặc status cache chưa cập nhật. Đừng bấm HALT 10 lần và ghi 10 “successful stops”; query actual state bằng provider release ID, lưu request/receipt/confirmed timestamp UTC, phân biệt **REQUESTED, CONFIRMED, UNKNOWN, FAILED**.

### 19.5. Unpublish/remove-from-sale khác rollback

Gỡ app khỏi store sale hoặc unpublish có hậu quả về availability, mua mới, review và đối tượng người dùng; không đồng nghĩa gỡ app khỏi device. Trên iOS, Apple ghi rõ removal during phased release có thể chấm dứt khả năng resume phased flow cùng version và khi khôi phục có behavior riêng. **Không dùng như phương án đầu tiên cho mọi crash spike**.

### 19.6. Phân biệt bảo vệ người dùng đã cài và chưa cài

- **Not-yet-updated users:** halt/pause giảm exposure mới.
- **Already-updated users:** cần app-side fix/feature flag/backend mitigation/hotfix/support warning.
- **Offline users:** có thể không nhận flag/hotfix ngay.
- **Manual-download users iOS:** vẫn có thể lấy bản candidate dù phase paused theo cơ chế Apple.
- **Returning users với local DB mới:** không đơn giản downgrade data schema.

Một incident response plan tốt giải riêng cả năm nhóm, không chỉ nhấn một nút trên store.

## 20. Hotfix, rollback và data migrations: phục hồi an toàn

### 20.1. Không có rollback “một lệnh” trên mobile

App đã được cài trên máy user không chịu control tức thời như backend deployment. Google Play halt/phased pause chủ yếu **chặn phân phối tiếp**; hotfix yêu cầu **new binary/new build number, store processing/review và users update**. Platform downgrade có thể bị ngăn bởi versioning hoặc data format incompatibility. Không quảng cáo “rollback mobile complete” khi chỉ mới sửa Git branch.

### 20.2. Data schema và offline queue compatibility

Nếu FieldNotes 2.6.0 đã migrate DB v7→v8, build 2.5.9 có thể không đọc v8. Nếu binary bị rollback về code cũ nhưng data mới không backward-compatible, người dùng có thể crash hoặc mất phiếu. Thiết kế **forward-safe migrations, rollback compatibility analysis**, backup strategy và explicit stop conditions; đừng bảo user xóa app/reinstall khi phiếu chưa sync.

### 20.3. Thứ tự giảm thiệt hại P0

~~~mermaid
flowchart TD
    REPORT["Critical report on rollout candidate"] --> CONTAIN["Stop new exposure via provider where available"]
    CONTAIN --> FLAG{"Safe feature/server mitigation available?"}
    FLAG -- "Yes" --> DISABLE["Disable risky path and verify on online/offline cohorts"]
    FLAG -- "No" --> GUARD["Restrict backend operation or safe read-only mode"]
    DISABLE --> PRESERVE["Preserve existing unsynced data and evidence"]
    GUARD --> PRESERVE
    PRESERVE --> FIX["Fix root cause, build/test new version"]
    FIX --> APPROVE["Security/data regression QA + new approval"]
    APPROVE --> CANARY["Controlled hotfix rollout"]
    CANARY --> VERIFY["Monitor actual versions, telemetry, and user recovery"]
~~~

### 20.4. Server rollback cũng có rủi ro

Backend API rollback có thể từ chối queued mutations đã format theo new client, thay auth token semantics hoặc reset server counters. Khi rollback service, cần kiểm **dual-version compatibility** với active installed app builds và pending offline outbox, không chỉ thông báo backend API health 200.

### 20.5. “Force update” phải cân nhắc offline và access

Ép user update ngay có thể chặn kỹ thuật viên đang ngoại tuyến, không có Play/App Store access và còn phiếu chưa sync. Với P0 security có thể cần **deny dangerous server operations**, nhưng cung cấp safe data-preserving path (read-only/export protected/queue preserved) theo policy. Không dùng forced logout làm mất database key hay xóa local note trước xác nhận.

### 20.6. Dùng hotfix mới để xác minh khác bản cũ

Sau fix, tính SLI trên **hotfix candidate với observed eligible denominator riêng**; không nối 1.000 PASS của build cũ để đạt min sample cho hotfix. Re-run P0 regression tests và compatibility matrix, lưu new source/binary digest/provider build ID. Một hotfix đạt 100% track vẫn không có nghĩa mọi device offline đã cập nhật.

## 21. On-call alerts: ai thấy, ai xác minh, ai có quyền dừng?

### 21.1. Tín hiệu phải gắn action

Một alert **“Crash rate increased”** thiếu version, source, window, denominator và suggested action thì rất khó vận hành. Ví dụ thông báo chuẩn hơn:

~~~text
SEVERITY           : P1 / potential rollout regression
PLATFORM_BUILD     : Android 2.6.0-2609 / production
SOURCE             : Play Android vitals (provider metric)
CURRENT_WINDOW     : 2026-12-15 (provider day)
BASELINE_COHORT    : previous stable release, matched OS family
CURRENT_RATE       : [observed provider result]
BASELINE_RATE      : [observed provider result]
SAMPLE_FRESHNESS   : [verified timestamp]
DATA_QUALITY       : [PASS / PENDING]
ACTION             : HOLD increase, verify P0 and Play status
OWNER              : mobile release on-call
EVIDENCE           : restricted metric/dashboard reference
~~~

Không đưa raw customer note/user IDs hoặc crash secrets vào Slack/email alerts. Những bracket values là placeholders, không là data đã đo.

### 21.2. Alert severity theo tác động

| Severity | Tình huống ví dụ | Hành động mẫu |
|---|---|---|
| **P0** | Unauthorized tenant content, data loss, token leak | STOP/containment/security incident ngay |
| **P1** | Crash/ANR surge rõ, nhiều users không lưu/sync được | HALT/HOLD và incident triage |
| **P2** | Startup p95 tăng, có workaround | HOLD next phase, điều tra |
| **P3** | Minor cosmetic regression | Có thể tiếp tục theo approved policy |
| **UNKNOWN** | Telemetry outage, samples quá ít | HOLD, kiểm nguồn thay thế |

Severity phải phù hợp product/service policy. “P0 cần STOP” không đồng nghĩa store cho phép tức thời remove installed binary.

### 21.3. Escalation chain

Release manager chịu trách nhiệm **store action**, on-call mobile/backend đánh giá nguyên nhân, security/privacy phụ trách P0 leakage, product owner quyết định UX/communication theo governance. Không để một dashboard bot gọi Play/App Store admin actions nếu thiếu authorization/scope. **Automation có thể đề xuất** nhưng action provider cần role/policy rõ và audit trail.

### 21.4. Không spam và không bỏ qua

Giới hạn duplicate alerts theo release/SLI/window; metric outage có alert riêng, không chỉ suppress “no data”. Có runbook: xác minh build identity → kiểm datasource → đối chiếu stable/cohorts → đánh P0 → stop/hold/advance → ghi receipt/communication. Nếu on-call không thể truy cập provider console, cần backup approver, không tự claim halt succeeded.

### 21.5. Phản hồi support/ratings là leading signal không chắc tuyệt đối

Một spike 1-star reviews hoặc ticket “mất phiếu” cần điều tra kể cả SLI còn xanh, nhưng reviews có selection bias/delay. Tránh chờ 20 support tickets để nhận P0 khi một report có evidence đáng tin. Nguồn support có thể chứa customer data, cần restricted handling và không paste raw note text vào analytics dashboard.

### 21.6. Runbook phải tập dượt

Trong tabletop exercise, giả lập Android staged 5%, Play API 503, iOS phased day3, telemetry 30% missing và report USER-B thấy ảnh A. Đo đội có xác minh đúng provider, ngừng exposure hợp lệ, giữ dữ liệu offline, bảo vệ evidence, thông báo đúng người, tạo hotfix và không tuyên bố rollback toàn bộ. Một runbook chưa từng thử có thể thiếu quyền/API ở thời điểm cần.

## 22. Dừng vì bảo mật, dữ liệu và riêng tư: những tín hiệu không cần đợi “statistically significant”

### 22.1. Authorization leak là invariant failure

Nếu backend cho USER-B truy cập work order A hoặc app hiển thị thumbnail cache A trước 403, đây không phải “1 failure trong 10.000” để average. Là **vi phạm ranh giới tenant**, cần bảo vệ tài khoản và giảm exposure ngay, dù app crash rate thấp. Kiểm cả server ACL và client offline cache/transition, vì một phía đúng không đảm bảo phía còn lại đúng.

### 22.2. Data durability có priority cao

Với FieldNotes, mất một phiếu được báo “saved locally” sau process death là lỗi nghiêm trọng. Đừng đợi Play user-perceived crash rate tăng; app có thể hoạt động bình thường bề ngoài. Có thể cần safe mode, disable risky migration/sync path, thông báo backup/không uninstall và điều tra local storage lifecycle.

### 22.3. Secret/PII egress

Nếu crash vendor đột nhiên nhận URL có JWT, note title, GPS/EXIF hoặc email, **privacy incident** có thể cần tắt collection/SDK, giữ evidence giới hạn và rà notifications/legal obligations. Không đổ thêm diagnostics raw để điều tra sự cố privacy. Dùng synthetic canary tests và allowlisted fields để ngăn tái diễn.

### 22.4. Permissions và platform policy

Bản mới yêu cầu camera/location/notification permissions không tương thích hoặc làm UI crash khi user từ chối có thể ảnh hưởng functionality. Rà App Store privacy/Play Data safety disclosures, actual signed capabilities, user choice và runtime behavior. Không gọi “feature adoption lower” chỉ vì permission denial — có thể là design bug.

### 22.5. Critical behavior có thể ngoài đường đo chính

Một user offline 10 ngày không upload telemetry; nếu dữ liệu đã corrupted, SLO server vẫn xanh. Security and offline-first critical gates phải có **pre-release reproducible tests, backend invariants và user incident channels**, không trông chờ mọi bug đều xuất hiện trong event stream. Thiếu evidence về P0 path không được tính P0 test PASS.

### 22.6. Chặn secondary harm trong recovery

Không hướng dẫn “clear data” hoặc “đăng nhập lại để sửa” khi có thể xóa unsynced notes, cắt keychain encryption key hoặc thay account context khiến cache lộ. Communications cần nêu đúng affected versions và cách bảo toàn dữ liệu; security team xử lý private incident evidence riêng không để lộ thông tin tổ chức.

## 23. Incident workflow: xác minh, giảm hại, sửa và xem xét tiếp tục

### 23.1. Từng bước khi nhận cảnh báo

1. **Triage:** nhận alert/ticket và phân loại P0/P1/P2; record timestamp/source.
2. **Identify:** app package/Bundle ID, version/build, platform, track, rollout provider status.
3. **Validate measurement:** numerator/denominator/cohort, data freshness/sampling; xác minh event không giả do retry.
4. **Contain:** HALT/PAUSE provider when available, disable risky feature/server operation nếu safe.
5. **Preserve:** data offline, crash symbols, sanitized evidence và provider receipts.
6. **Investigate:** compare stable/candidate cohorts, OS, backend deploy, flags, reproducible regression.
7. **Remediate:** hotfix/new build hoặc verified server/flag mitigation.
8. **Verify:** P0 regression tests, data integrity, live cohort telemetry, privacy/authorization.
9. **Decide:** HOLD, RESUME, ADVANCE hoặc continued STOP với authorized approver.
10. **Close:** postmortem, notification/support, cleanup excess diagnostics và review release policy.

### 23.2. Điều gì cần đưa vào incident timeline

~~~text
2026-12-15T03:00Z  Android 2.6.0-2609 staged 5% requested
2026-12-15T03:06Z  Provider state confirmed staged 5%
2026-12-15T05:00Z  Local-save SLI data window 03:00-04:30 reviewed
2026-12-15T05:08Z  One reproducible P0 local-save data loss detected
2026-12-15T05:10Z  Halt request submitted
2026-12-15T05:12Z  Provider halt confirmed; device users remain exposed
2026-12-15T05:15Z  Safe server-side operation restriction enabled
2026-12-15T06:00Z  Hotfix plan, tests, and user guidance approved
~~~

Dòng trên là **một timeline giả để thực hành**, không phải hệ thống FieldNotes đã dừng thật. UTC giúp đối chiếu nhiều nguồn; nếu Play report dùng PT, dashboard cần normalize.

### 23.3. Store state với status không khớp

Nếu Play Console hiển thị halt confirmed nhưng client custom telemetry vẫn báo new version first opens, điều này có thể là **users đã cài nhưng mở lần đầu sau halt**. Không tự kết luận halt thất bại. So provider assignment/update installs timestamps và active version; ngược lại, nếu có new installs sau confirmed halt trong group không nên được phục vụ, cần điều tra provider caching/eligibility và escalations.

### 23.4. Quản lý incident đồng thời trên hai OS

Android và iOS có binaries, store review, rollout mechanics khác nhau. Nếu bug nằm ở backend shared API, mitigation có thể áp chung; nếu chỉ Android Room migration, không cần tự dừng mọi iOS update trừ khi risk/contract chung. Decision record tách **platform/build/cohort/state** để tránh làm người dùng không liên quan bị ảnh hưởng.

### 23.5. Khi nào resume có trách nhiệm?

- Root cause hoặc containment mechanism đã được chứng minh.
- Critical tests/ACL/offline durability pass trên affected paths.
- Provider state đủ điều kiện resume và đúng release version.
- Data-quality/cohort SLI đủ sample, window/freshness.
- Customer harm/communication đã được xử lý.
- Authorized release manager phê duyệt và audit action.

Nếu vẫn có người dùng chạy binary lỗi vì offline, không tuyên bố “incident fully resolved” chỉ vì store rollout resumed cho bản hotfix; phải có strategy theo installed version.

### 23.6. Postmortem không chỉ thêm alerts

Postmortem nên hỏi **vì sao preflight không thấy bug, metrics có mẫu số sai không, flag default có gây lỗi offline không, tại sao provider halt action bị chậm, support guidance có gây mất dữ liệu không**, và loại bỏ event fields không phục vụ quyết định. Cải tiến cả release process và data minimization, không chỉ thêm một biểu đồ xanh.

## 24. Release ledger và mô hình bằng chứng không thể sửa đè

### 24.1. Một decision không thể chỉ là chat “GO”

Một decision cần gắn:
- Release ID, platform/app identity và exact artifact digest;
- Provider release/build/track/channel;
- Requested/confirmed rollout stage, actual time UTC;
- Observation windows, data source, numerator/denominator;
- Security/privacy/offline gates, unknowns;
- Decision actor/role, approval policy version;
- Action receipt, follow-up monitoring deadline.

### 24.2. Mẫu JSON decision record

~~~json
{
  "release_id": "FN-ANDROID-2.6.0-R3",
  "build_identity": {
    "application_id": "com.example.fieldnotes",
    "version_code": 2609,
    "artifact_sha256": "ACTUAL_VERIFIED_DIGEST"
  },
  "provider": {
    "name": "google_play",
    "track": "production",
    "release_id": "PROVIDER_RELEASE_ID",
    "observed_rollout_percent": 5,
    "state": "STAGED"
  },
  "review": {
    "window_utc": "OBSERVED_RANGE",
    "local_save_eligible_count": "MEASURED_NUMBER",
    "local_save_failure_count": "MEASURED_NUMBER",
    "metric_data_quality": "PENDING",
    "p0_security_gate": "REQUIRES_VERIFIED_EVIDENCE",
    "platform_vitals": "PENDING_PROVIDER_FRESHNESS",
    "decision": "HOLD"
  },
  "audit": {
    "reviewer": "AUTHORIZED_REVIEWER_ID",
    "decision_time_utc": "ACTUAL_TIMESTAMP",
    "policy_version": "APPROVED_POLICY_VERSION",
    "provider_action_receipt": "NOT_REQUESTED"
  }
}
~~~

Các strings in hoa chỉ placeholders và record có **HOLD** minh họa. Không in auth tokens, PII, notes, debug logs hay API credentials. Một record ở trạng thái PENDING không phải evidence cho GO.

### 24.3. Event-sourced history

~~~text
ReleaseCreated -> PreflightPassed -> CanaryRequested
-> CanaryConfirmed -> MetricsReviewed -> HoldDecided
-> ProviderHaltRequested -> ProviderHaltConfirmed
-> HotfixCandidatePrepared -> HotfixApproved
-> NewCanaryConfirmed -> AdvanceApproved
~~~

Không sử dụng một row mutable “current status GO” rồi xóa lịch sử FAIL; audit là chuỗi sự kiện có actor/receipt và timestamp. Correction events có thể đính chính nhưng không xóa facts cũ.

### 24.4. Evidence link và least privilege

Store credentials/CI signing private keys, AAB/IPA, dSYM/mapping, support tickets có thể nhạy cảm. Decision log chứa **hash, restricted artifact reference và sanitized metrics**, không copy secret payload. Người xem growth metrics không nhất thiết được xem private crash attachments; RBAC tách security, release, support và product roles.

### 24.5. Data quality là evidence riêng

Ngoài metrics, record **number of active candidates observed, cohort selection, sampling policy, data lag, interval exclusions và analyst assumptions**. Một chart rate 1,2% cần biết n, event source và completeness. Nếu số liệu bị sửa khi provider backfill, thêm **revision event** chứ không âm thầm thay quyết định cũ.

### 24.6. Actions có thể đồng bộ hóa sai

Hai release managers cùng bấm tăng 5→20% và halt trên Console/API có thể race; nếu tool nhận status stale, action không thể đoán. Dùng change lock/role control, idempotent requests khi provider hỗ trợ và query final state. Không update release ledger thành HALTED trước khi provider xác nhận.

## 25. Quy tắc quyết định STOP, HOLD, ADVANCE và RESUME — ví dụ thực hành

### 25.1. Bảng quyết định

| Tình huống | Kết luận | Hành động |
|---|---|---|
| P0 tenant content leak được tái hiện | **STOP/CONTAIN** | Halt/pause khi được, security incident |
| Local durable save mất dữ liệu sau relaunch | **STOP** | Chặn rủi ro, preserve outbox/DB |
| Candidate terminal failure > hard limit, đủ n, data fresh | **STOP hoặc HOLD theo severity policy** | Xác minh & giảm exposure |
| Crash rate tăng nhưng source/denominator lệch | **HOLD** | Sửa measurement/compare cohorts |
| 0 observed errors trong 20 operations | **HOLD** | Chờ mẫu/coverage |
| Play/App Store report chưa đến | **HOLD/UNKNOWN** | Đợi provider/fallback source |
| App healthy nhưng cross-account test NOT_RUN | **NO-GO ADVANCE** | Chạy mandatory test |
| Hotfix đạt metric nhưng provider state sai | **HOLD** | Xác minh đúng build/track |
| P0 clear, min sample/coverage đúng, SLIs PASS | **ELIGIBLE FOR ADVANCE REVIEW** | Approver ký, provider action |
| Store reports rollout 100% | **MONITOR ACTIVE INSTALLED USERS** | Không gọi mọi device đã cập nhật |

### 25.2. Precedence của các gates

~~~mermaid
flowchart TD
    S["Review candidate build/cohort"] --> P0{"Confirmed critical security or data P0?"}
    P0 -- "Yes" --> STOP["STOP/contain immediately"]
    P0 -- "No" --> PREF{"Required preflight gates complete?"}
    PREF -- "No" --> BLOCK["HOLD/NO-GO advance"]
    PREF -- "Yes" --> DATA{"Samples, fresh data, valid denominators?"}
    DATA -- "No" --> HOLD["HOLD and investigate evidence"]
    DATA -- "Yes" --> RATE{"Quality SLIs under approved thresholds?"}
    RATE -- "No" --> INVEST["HOLD/STOP as risk policy requires"]
    RATE -- "Yes" --> APPROVE{"Authorized release approval and provider ready?"}
    APPROVE -- "No" --> WAIT["HOLD pending authorization"]
    APPROVE -- "Yes" --> ADVANCE["Advance through provider, verify receipt"]
    ADVANCE --> MON["Monitor newly exposed and already-installed users"]
~~~

### 25.3. Không cho số liệu trễ lật ngược P0

Một Apple MetricKit daily report tới sau thời điểm security team xác nhận cross-tenant leakage có thể cho crash rate thấp, nhưng không làm P0 biến mất. **Safety gates override average metric**. Với P0 được khắc phục, cần tested hotfix và review mới, không sửa status P0 cũ thành false rồi RESUME binary cũ mà chưa xác minh.

### 25.4. Ai được bấm hành động?

Tách **human decision** (release manager/on-call), **provider action** (Console/API) và **verification** (provider state/receipts). Một CI job có thể thu evidence tự động, nhưng bấm full release/pause phải theo role authorization. Không in API keys trong runbook hoặc log.

### 25.5. Trước khi tăng audience, hỏi năm câu

1. Có đúng **binary và cohort** đã được kiểm không?
2. Các critical data/security tests **đã chạy và PASS** chưa?
3. Có **mẫu số, data freshness và confidence** đủ theo policy không?
4. Có **root cause/changelog** nào ảnh hưởng so sánh stable/candidate không?
5. **Store action có thể đảo ngược tới mức nào**, và ai xử lý users đã cài nếu lỗi?

Nếu một câu trả lời quan trọng là UNKNOWN, không tự tăng; nếu phát hiện P0, dừng theo incident policy ngay.

### 25.6. Sự thật cuối cùng vẫn là user outcome

Mục đích rollout không phải đạt “100% available” càng nhanh càng tốt, mà là **phát hành giá trị mới mà vẫn bảo vệ data, quyền truy cập, hiệu năng và độ tin cậy**. Có thể giữ rollout ở 5% lâu hơn vì sample chưa đủ, hoặc dừng khi chỉ một lỗi P0 được tái hiện. Một quyết định đáng tin có **ngữ nghĩa, chứng cứ, owner và hành động phục hồi**.

## 26. Ma trận 60 ca kiểm thử cho rollout monitoring và quyết định

Bảng sau là **kế hoạch kiểm thử** — không phải 60 tests đã chạy thật. Khi triển khai, mỗi case cần **ID, exact app/OS/build, initial provider state, metric source/window, expected outcome, observed outcome, status PASS/FAIL/BLOCKED/NOT_RUN, owner và evidence**. Dùng test stores, synthetic accounts/notes và approved release tracks; không gây lỗi P0 cố ý trên dữ liệu khách hàng thật.

### 26.1. Provider distribution và binary identity — P01–P20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **P01** | Google Play staged 5% update đúng production track | Provider observed release state/percentage match |
| **P02** | Google Play first production version yêu cầu staged update | Unsupported setup được chặn/giải thích |
| **P03** | Google Play staged release không tự tăng qua ngày | Không tự gán auto-increase |
| **P04** | Play halt staged 5% | Không mở thêm audience; existing installs remain |
| **P05** | Play resume staged với version đúng | Provider state receipt, eligible cohort theo Play |
| **P06** | Play 100% release halt khi đủ điều kiện | Provider behavior thực được kiểm, no device downgrade |
| **P07** | Play first release 100% yêu cầu halt về prior version | Detect no previous eligible version |
| **P08** | Play previous version có policy violation | Không coi valid rollback candidate |
| **P09** | Android AAB SHA khác approved manifest | Block wrong artifact |
| **P10** | App báo marketing version đúng nhưng versionCode sai | Build identity FAIL |
| **P11** | Apple phased day 1 | Auto-update target 1% theo provider schedule |
| **P12** | Apple phased day 3 | Auto-update target 5%; not active install % |
| **P13** | Apple manual download trong phased 5% | Có thể nhận build ngoài auto-update phase |
| **P14** | Apple pause phased release | Auto-update schedule pauses; installed remains |
| **P15** | Apple pause cumulative 12 days | Remaining pause allowance checked |
| **P16** | Apple resume sau 12-day pause | Continues appropriate phase |
| **P17** | Apple release-to-all status | Provider complete ≠ all devices updated |
| **P18** | iOS selected provider build khác tested build | NO-GO |
| **P19** | IPA signed entitlements khác approved target | NO-GO security/config |
| **P20** | Provider API times out during pause request | UNKNOWN until provider state verified |

### 26.2. Quality metrics, sample và offline invariants — Q01–Q20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **Q01** | Play user-perceived crash rate | Uses provider DAU/device-day denominator |
| **Q02** | Crash SDK session rate gắn nhãn Play vitals | Definition mismatch blocked |
| **Q03** | Android ANR được cộng trực tiếp vào iOS hangs | Cross-source rate blocked |
| **Q04** | iOS MetricKit daily metric report trễ | Data freshness UNKNOWN, no zero inferred |
| **Q05** | iOS 27 MetricManager vs older OS API | Availability and reporting paths valid |
| **Q06** | Zero observed failures trong 0 operations | NO_DATA, not 0% PASS |
| **Q07** | Zero failures trong n=100 unique operations | CI/low sample cautions shown |
| **Q08** | Collector 40% events missing | Data-quality HOLD |
| **Q09** | Candidate 800 unique saves/24 failures | 3% failure; threshold policy evaluated |
| **Q10** | Backend authoritative 1200 saves/18 failures | 1.5% failure; source preferred |
| **Q11** | Sync retry 4 network sends for one mutation | 1 logical operation not 4 |
| **Q12** | Offline pending outbox 12h without network | Deferred, not terminal failed |
| **Q13** | Local DB save says success but gone on restart | P0 STOP, not average |
| **Q14** | Backend ACK removed queued mutation before apply | P0 integrity NO-GO |
| **Q15** | Camera import crashes only on low-RAM model | Per-cohort triage and stop policy |
| **Q16** | Stable and candidate have inverted OS/device mix | Matched-cohort review |
| **Q17** | Global rate appears better but both groups worse | Simpson paradox identified |
| **Q18** | Fixed p-value test repeatedly peeked | Sequential inference warning |
| **Q19** | Unapproved missing crash symbols/mapping | Triage blocked, not clean |
| **Q20** | Candidate metric PASS but privacy/ACL P0 | Critical STOP overrides |

### 26.3. Operational GO/HOLD/STOP, flags và incident response — O01–O20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **O01** | Critical ACL leak confirmed | STOP/contain immediately |
| **O02** | Security required test NOT_RUN | No advance approval |
| **O03** | Backend crash unrelated to mobile change | Evidence-driven root cause, protect users |
| **O04** | Feature kill switch issued while device offline | Safe cached/default behavior tested |
| **O05** | Config service 503 while app starts | No risky default, no UI crash |
| **O06** | Old client against new backend migration | Contract compatibility |
| **O07** | New client offline outbox against rolled-back backend | Safe queue/ACK semantics |
| **O08** | Store HALT button clicked but API status UNKNOWN | Not reported confirmed |
| **O09** | Halt confirmed but first opens continue | Recognize already-installed audience |
| **O10** | Two operators concurrently halt and advance | Serialized action/audit reconciliation |
| **O11** | Collector all-zero after outage | Data quality alert, HOLD |
| **O12** | Manual iOS downloads after pause | Existing exposure/availability handled |
| **O13** | iOS 2.6.1 hotfix introduced with new binary | New cohort/sample and approval |
| **O14** | Android 5→20% advance with n below minimum | HOLD |
| **O15** | Update server flag without versioned decision record | Audit gate FAIL |
| **O16** | P0 recovery guidance says clear app storage | Reject data-destructive instruction |
| **O17** | User still has old binary after provider 100% | Monitor active installed versions |
| **O18** | Marketing suggests adding user ID to metrics | Privacy/minimization gate |
| **O19** | Support reports note loss with crash rate low | Investigate P0 offline path |
| **O20** | All gates verified, approver confirms, provider ready | Eligible for authorized advance |

**Đủ 60 ca**: P01–P20, Q01–Q20 và O01–O20. Một tên case “GO” chỉ là expected decision khi dữ liệu fixture đáp ứng mọi conditions, **không có nghĩa App Store/Play thực đã được điều khiển**. Không lấy 60 rows trong Markdown làm bằng chứng 60 tests đã chạy.

### 26.4. Template execution evidence

~~~text
TEST_ID                  : Q13
PLATFORM                 : Android / iOS (execute separately)
RELEASE_BUILD            : [exact signed binary/build reference]
INITIAL_STATE            : local save committed + process running
ACTION                   : force-stop/process termination and reopen
EXPECTED                 : durable note remains for same authorized account
EXPECTED_USER_CONTENT_LOG: zero leaked note text
OBSERVED_DB_STATE        : [to fill from controlled test]
OBSERVED_UI              : [to fill from controlled test]
OBSERVED_PROVIDER_STATUS : [only when relevant]
STATUS                   : NOT_RUN
EVIDENCE_REF             : synthetic restricted report
OWNER                    : mobile reliability + privacy
~~~

### 26.5. Phép tính trong tests chỉ là assertions minh họa

Ví dụ Q09: **24/800 = 3%** theo số liệu giả định. Một unit test rate đúng không tự chứng minh provider accepted 5→20% rollout; test action cần mocked API/sandbox và xác minh **requested vs observed state** khi chạy thật.

### 26.6. Tests phải kiểm absence of harm

Với Q13/Q14/O01, assert **không có** lost note/unauthorized thumbnail/token trong storage, network, UI frames và backend logs. “Màn lỗi xuất hiện cuối cùng” chưa đủ nếu một frame trước đó đã lộ dữ liệu. Dùng account/tenant giả, không chèn credentials thật vào CI artifacts.

### 26.7. Missingness và action race phải được mô phỏng

Mô phỏng API timeout sau khi provider thực hiện HALT; collector 503 gây 0 events; App Store phase paused nhưng user tải thủ công; Android app không nhận kill flag khi offline; hai operators bấm actions cạnh tranh. Expected là **UNKNOWN/HOLD/mitigation hợp lý**, không báo success trước receipts.

### 26.8. Traceable status và release ownership

Mỗi case ghi **PASS/FAIL/BLOCKED/NOT_RUN/N/A có lý do**, execution timestamp, source commit, app/build digest, actor và evidence. Không xóa failures khỏi mandatory denominator để report “100% tests passing”. STEP 4 tạo plan; STEP 6 mới làm academic content QA, và hiện chưa có test execution trên project thật.

## 27. Bài tập FieldNotes: ba quyết định rollout độc lập

**Cả ba ca đều là dữ kiện giả định**. Không dùng dữ liệu ca Android để tăng mẫu cho iOS hoặc trộn bản hotfix với bản lỗi. Số lần thử network không tự bằng unique operations, manual-update target không bằng active installed version, telemetry missing không là success. Đọc đề và giải trước khi xem đáp án mục 28.

### 27.1. Chính sách dùng trong bài

1. **Critical P0 leak/data loss → STOP/CONTAIN** ngay sau khi xác minh, không yêu cầu minimum sample.
2. Với custom quality SLI, **denominator là unique eligible operations/starts** được mô tả trong từng ca, không phải số callbacks/provider-assigned devices.
3. Khi thiếu min sample/data freshness, hành động **HOLD** nếu chưa có P0/clear dangerous regression.
4. Khi metric vượt stop threshold và n đủ/nguồn tin cậy, **STOP/PAUSE** theo fixture.
5. Khi metric dưới/equal approved advance threshold và n đủ, chỉ **ELIGIBLE_FOR_ADVANCE_REVIEW** nếu security, offline, store, privacy và approvals khác PASS.
6. **Mỗi binary/version** có một population riêng; không cộng sample của hotfix vào candidate cũ.
7. **Provider phase %** là phân phối theo store rules, không tự là actual installed/active users.
8. **Không có dữ liệu** hoặc **collector thiếu dữ liệu** → UNKNOWN/HOLD, không tự gán tỷ lệ lỗi 0%.
9. **STOP/PAUSE/HALT** không tự gỡ binary khỏi thiết bị đã cài, và iOS manual downloads có behavior riêng.
10. Các policy thresholds, values và giả định statistical independence trong bài là **fixtures học tập**, không phải ngưỡng Google/Apple hay chính sách thật.

### 27.2. Ca A — Android rollout: STOP candidate, HOLD hotfix, rồi xét ADVANCE

FieldNotes Android bản stable **2.5.9** đã chạy ở cohort tham chiếu có **5.000 unique eligible local save operations**, **25 terminal local-save failures**. Candidate **2.6.0 build 2609** đang được Play staged **5%**, trong một cửa sổ quan sát có **800 unique eligible local saves** và **24 terminal failures**. Hai cohorts được giả định có định nghĩa SLI, window, network/OS composition so được và coverage đầy đủ.

**Policy của ca A**:
- **STOP/HALT staged rollout** nếu local-save terminal failure rate **> 2%** và ít nhất **500 eligible unique operations** trên candidate.
- **Được xét ADVANCE** đối với một bản đã sửa nếu có ít nhất **1.000 eligible unique operations**, failure rate **≤ 2%**, không P0, source/data fresh, tests/approvals/provider ready.
- Dưới min sample advance nhưng không có critical failure mới → **HOLD**, không tự tăng %.

Nhóm phát hành khắc phục lỗi, tạo **hotfix build 2.6.1-2610**, ký/upload/test riêng, đã qua P0 tests trong fixture. Trong **phase 1 của hotfix**, có **900 unique eligible saves** và **9 terminal failures**. Sau đó thu thêm **300 unique eligible saves mới không trùng** cùng build 2.6.1-2610, có **3 terminal failures**. Giả định data quality vẫn đạt và không có P0/approval blocker. Không có provider receipt cho việc hotfix đã lên 100%.

**Câu hỏi Ca A:**

1. Tỷ lệ terminal local-save failure của stable 2.5.9 là bao nhiêu?
2. Tỷ lệ candidate 2.6.0-2609 là bao nhiêu?
3. Candidate có tỷ lệ failure gấp bao nhiêu lần stable, và tăng bao nhiêu điểm phần trăm?
4. Candidate có thỏa điều kiện STOP/HALT của policy không? Vì sao?
5. Phase 1 hotfix 2.6.1-2610 có tỷ lệ failure bao nhiêu?
6. Sau phase 1 hotfix, có được ADVANCE chưa hay phải HOLD? Vì sao?
7. Sau 300 saves bổ sung, hotfix có tổng bao nhiêu unique eligible saves và failures?
8. Tỷ lệ failure cumulative của hotfix sau bổ sung là bao nhiêu?
9. Với dữ kiện cuối, hotfix có **đủ điều kiện được xét** ADVANCE không? Điều gì chưa thể khẳng định về store?
10. Google Play HALT candidate 2.6.0 có tự đưa người đã cài bản đó về 2.5.9 không? Cần hành động nào khác?

### 27.3. Ca B — iOS phased: manual downloads, số liệu nhỏ và P0 tenant leak

Đây là ca **độc lập** với A. FieldNotes iOS version update **2.7.0 build 2705** ở Apple **phased release ngày thứ ba**, tức lịch **5% auto-updates** theo policy được Apple công bố. Giả định có **20.000 người dùng/thiết bị đủ điều kiện automatic update trong population tham chiếu** cho bài tính. Phía App Store báo **180 manual downloads** của build 2705 **ngoài nhóm auto-update được phân phối theo lịch**; đây là con số download đã được quan sát, còn 5% auto-target là **mục tiêu/assignment theo lịch**, chưa có evidence tất cả đã cài/chạy.

Ở custom performance metric **slow cold-start fraction**, stable iOS 2.6.9 có **2.000 eligible cold starts**, trong đó **80 starts > 3 giây**. Candidate 2.7.0 có **350 eligible observed cold starts**, trong đó **21 starts > 3 giây**. Định nghĩa và source như nhau. **Policy performance**: chỉ ra quyết định STOP dựa riêng metric nếu **slow rate > 5%** và **n ≥ 500**; xét advance nếu n đạt **600** và slow rate **≤ 5%** cùng data/other gates PASS. Khi n chưa đủ, HOLD để điều tra.

Nhưng QA đã **tái hiện chắc chắn P0**: khi USER-A logout rồi USER-B login, candidate đôi lúc hiển thị **thumbnail phiếu A cho USER-B trong một frame** trước khi backend trả 403. Security incident được xác nhận; P0 gate đòi **STOP/PAUSE ngay**, không chờ đạt n=500. Release manager đã sử dụng **12 ngày tổng pause allowance** của Apple (giả định provider receipt VERIFIED) từ mức tối đa **30 ngày**. Một hotfix **2.7.1 build 2706** tách biệt được test, P0 regression tests PASS; nó có **650 eligible cold starts** và **20 slow starts**, telemetry fresh và các gates khác PASS trong fixture. Không có evidence hotfix được review/released tới mọi người.

**Câu hỏi Ca B:**

1. Apple phased day 3 có tỷ lệ auto-update scheduled là bao nhiêu?
2. Theo giả định population 20.000, số auto-update targets tương ứng là bao nhiêu?
3. Có thể cộng **targets** ở câu 2 với 180 manual downloads rồi khẳng định đó là **actual installed/active devices** không?
4. Slow cold-start fraction của candidate 2.7.0 là bao nhiêu?
5. Slow cold-start fraction của stable 2.6.9 là bao nhiêu?
6. Candidate chậm gấp bao nhiêu lần stable và tăng bao nhiêu điểm phần trăm?
7. Nếu chỉ xét performance metric (chưa có P0), nên STOP hay HOLD theo minimum sample?
8. Khi P0 thumbnail leak được tái hiện, quyết định đúng là gì dù n=350?
9. Với tổng 30 ngày pause allowance, đã dùng 12 ngày thì còn bao nhiêu? Pause có ngăn tất cả manual downloads hoặc gỡ bản đã cài không?
10. Tỷ lệ slow starts của hotfix 2706 là bao nhiêu, và nó có thể được xét ADVANCE tự động hay còn bước nào?

### 27.4. Ca C — collector xanh giả, backend xác nhận regression

Ca C **độc lập A/B**, dùng FieldNotes Android **2.8.0 build 2804** đang staged ở cohort mới. Backend/DB integrity reconciliation xác minh **1.200 unique eligible local save operations** và **18 terminal failures** trong đúng window. Đây là **nguồn authoritative đã được kiểm đủ 100%** cho bài; không phải request attempts hay user counts.

Trong cùng window, client telemetry collector chỉ nhận **750 unique save outcomes**, trong đó **3 outcomes ghi terminal failure**. Có **450 eligible operations chưa có report** vì network/SDK/consent conditions; chưa biết phân bố success/failure của các missing outcomes. Không được coi sample collector là representative; bản này có thể hoạt động offline.

**Policy của ca C:** backend verified unique local-save terminal failure rate **> 1%** và n **≥ 1.000** → **STOP/HALT**; muốn xét advance sau fix cần **≥ 1.000 unique eligible operations**, failure rate **≤ 1%**, authoritative coverage/freshness và P0 tests/approval/provider state PASS.

Một hotfix **2.8.1 build 2805** được kiểm riêng, backend xác nhận **1.250 eligible unique local saves, 5 terminal failures**, coverage đầy đủ và P0/offline/ACL/security regression tests PASS trong fixture; store release approval chưa được thực hiện. Không cộng sample bản 2804 vào 2805.

**Câu hỏi Ca C:**

1. Theo backend authoritative, có bao nhiêu unique eligible saves và bao nhiêu terminal failures?
2. Backend-authoritative terminal failure rate của candidate 2804 là bao nhiêu?
3. Collector nhận bao nhiêu unique outcomes so với số backend thật?
4. Collector coverage là bao nhiêu phần trăm, và missing count/fraction bao nhiêu?
5. Tỷ lệ failure tính ngây thơ trên received client events là bao nhiêu?
6. Vì sao tỷ lệ client ở câu 5 không được dùng thay authoritative rate để GO?
7. Candidate có vượt policy STOP/HALT không? Nêu n và threshold.
8. Sau store HALT, người đã cài 2804 còn có thể gặp lỗi hay không? Vì sao?
9. Backend rate của hotfix 2805 là bao nhiêu, và có đủ điều kiện xét advance theo fixture không?
10. Có được lấy 1.200 operations của 2804 cộng với 1.250 operations của 2805 để tăng n hotfix, hoặc coi hotfix đã phát hành production không? Vì sao?

### 27.5. Hồ sơ thực hành cần nộp

Ngoài 30 câu trả lời, nộp:
1. Bản đồ eligible→offered→installed→active→feature entered→observed.
2. Mẫu Android staged Play release manifest và versionCode mapping.
3. Mẫu iOS phased release với manual downloads/remaining pause allowance.
4. Release scorecard PASS/FAIL/UNKNOWN/NOT_RUN/BLOCKED có owner.
5. SLI contract cho local-save, sync-ACK, Play crash/ANR, iOS startup.
6. Một ví dụ confidence interval cho rate với assumptions rõ.
7. Sequential monitoring review windows và incident overrides.
8. Cohort composition/Simpson's paradox phân tích.
9. Offline deferred vs terminal failure và outbox ACK rules.
10. Privacy-minimal event schema, no note/user/tenant fields.
11. Feature flag kill-switch default khi offline.
12. Backend old/new client compatibility matrix.
13. Provider halt/pause request vs confirmed receipt.
14. Android Play 100%-halt eligibility checklist.
15. iOS manual-download exposure mitigation plan.
16. Incident runbook P0 thumbnail leak với no cached flash.
17. Đề xuất hotfix mới và sample riêng.
18. Decision ledger immutable events/actor/timestamp.
19. Tối thiểu 12 ca test P/Q/O chọn làm executable sandbox tests nếu có project.
20. Postmortem chất lượng quyết định và data completeness.

### 27.6. Ba mẫu số không được cộng

**Ca A** tính tỷ lệ unique local saves của từng Android build; **Ca B** tính tỷ lệ slow cold starts của từng iOS build và auto-update target %; **Ca C** tính integrity rate từ backend versus incomplete client collector. Không cộng samples Android↔iOS, stable↔hotfix, assigned auto-update users↔actual installs hoặc received events↔backend operations để báo GO.

## 28. Đáp án, phép tính và quyết định rollout cho ba ca FieldNotes

### 28.1. Ca A — Android: 0,5%, 3%, 1%, 1%

**Câu 1:** Stable 2.5.9 có 25/5.000 unique eligible local saves bị terminal failure:

\[
\frac{25}{5000}\times100\% = 0{,}50\%.
\]

**Câu 2:** Candidate 2.6.0-2609 có 24/800:

\[
\frac{24}{800}\times100\% = 3{,}00\%.
\]

**Câu 3:** Candidate **3% / 0,5% = 6× stable rate**; absolute increase **3,0−0,5 = 2,5 điểm phần trăm**. Hai cohorts được giả định comparable trong fixture, nên comparison hợp lệ trong phạm vi đề.

**Câu 4:** **STOP/HALT** staged 5% vì **800 ≥ 500** và **3% > 2%**. Không cần đạt 1.000 operations của ngưỡng ADVANCE để nhận diện failure đã vượt STOP threshold.

**Câu 5:** Hotfix 2.6.1 phase 1 có **9/900 = 1%** terminal failures.

**Câu 6:** Tuy 1% ≤ 2%, n=900 **chưa đạt minimum 1.000 unique eligible saves để xét advance**, nên **HOLD**, tiếp tục thu dữ liệu với data freshness/other gates. Không được cộng candidate build 2609 để đủ n.

**Câu 7:** Hotfix thêm 300 saves mới và 3 failures → **1.200 unique eligible saves**, **12 terminal failures** (9+3).

**Câu 8:** Cumulative hotfix rate:

\[
\frac{12}{1200}\times100\% = 1{,}00\%.
\]

**Câu 9:** Với n=1.200 ≥ 1.000, rate=1% ≤2%, data fresh, P0 tests/approvals khác PASS theo giả định, hotfix **ELIGIBLE_FOR_ADVANCE_REVIEW**, không phải tự động tăng Play percentage và **chưa có provider receipt 100% rollout**. Release manager phải phê duyệt và verify provider action.

**Câu 10:** Google Play HALT staged **ngừng phân phối tiếp**, **không downgrade các máy đã cài build 2609**. Cần mitigation cho installed users (flag/server-safe mode/hotfix/support guidance), bảo toàn unsynced notes và kiểm phiên bản active.

| Cohort | Eligible saves | Terminal failures | Tỷ lệ | Quyết định |
|---|---:|---:|---:|---|
| Stable 2.5.9 | **5.000** | **25** | **0,50%** | Comparator |
| Candidate 2.6.0-2609 | **800** | **24** | **3,00%** | **STOP/HALT** |
| Hotfix 2.6.1 phase 1 | **900** | **9** | **1,00%** | **HOLD**, n<1.000 |
| Hotfix 2.6.1 cumulative | **1.200** | **12** | **1,00%** | Eligible for approval to advance |

**Không gộp 800 candidate + 1.200 hotfix** thành 2.000 samples cho hotfix; mỗi binary là cohort riêng.

### 28.2. Ca B — iOS: 5% scheduled, 6% slow, P0 STOP

**Câu 1:** Phased release **ngày thứ ba = 5% auto-update target** theo lịch Apple nêu trong đề.

**Câu 2:** 20.000 × 5% = **1.000 auto-update targets** trong population giả định. Đây là **scheduled/assigned audience**, không là 1.000 actual installs hoặc active opens.

**Câu 3:** **Không** cộng 1.000 targeted + 180 manual downloads để tuyên bố **1.180 actual installed/active devices**. Manual downloads là observed installs/download events theo fixture, còn targets là eligibility/assignment; muốn active installed phải có matching source và observed data. Manual updates có thể gây exposure ngoài auto-phase.

**Câu 4:** Candidate 2.7.0 slow cold-start rate = **21/350 = 6%**.

**Câu 5:** Stable 2.6.9 slow rate = **80/2.000 = 4%**.

**Câu 6:** **6% / 4% = 1,5×**, absolute increase **+2 điểm phần trăm**.

**Câu 7:** Chỉ xét performance metric, n=350 **<500** dù point estimate 6%>5%; policy yêu cầu minimum sample để STOP **dựa riêng thống kê này**, nên **HOLD và điều tra**, chưa tuyên bố regression đủ sample. Có thể tăng mức ưu tiên nếu thấy rõ user harm, nhưng không được giả định mẫu đã đủ.

**Câu 8:** Một frame rò thumbnail A sang USER-B là **P0 đã tái hiện**, phải **STOP/PAUSE và security containment ngay**, bất chấp sample 350 và bất chấp 6% performance metric chưa đủ statistical gate. Không cần chờ 500 cold starts để ngăn tiếp xúc mới.

**Câu 9:** **30−12 = 18 ngày pause allowance còn lại** theo policy Apple được kiểm. PAUSE chỉ tác động phased automatic updates, **không gỡ những binary đã cài** và **không tự chặn mọi manual downloads**. Mitigation cho installed/users manual channel vẫn cần thực hiện.

**Câu 10:** Hotfix 2706 slow rate **20/650 ≈ 3,08%**, n=650 ≥600 và rate ≤5%. Với P0 regression tests/data/other gates PASS theo đề, hotfix **đủ điều kiện xét ADVANCE**, **không tự là GO/published**: cần exact binary identity, Apple review/version/phase provider state và authorized release approval riêng. Không dùng observations của build 2705 làm mẫu hotfix.

| Build/cohort | Eligible cold starts | Slow starts >3s | Slow fraction | Kết luận |
|---|---:|---:|---:|---|
| Stable 2.6.9 | **2.000** | **80** | **4,00%** | Comparator |
| Candidate 2.7.0-2705 | **350** | **21** | **6,00%** | Metric alone HOLD; **P0 STOP** |
| Hotfix 2.7.1-2706 | **650** | **20** | **3,08%** | Eligible for separate release review |

Một iOS phase report **ACTIVE 5%** không làm rò thumbnail bớt nghiêm trọng. Cả khi PAUSE confirmed, users cài sẵn hoặc tải thủ công vẫn có thể gặp lỗi; truyền thông và backend safe mitigation phải có.

### 28.3. Ca C — incomplete collector 0,4% nhưng backend 1,5%

**Câu 1:** Backend authoritative xác minh **1.200 unique eligible saves** và **18 terminal failures**.

**Câu 2:** Backend terminal failure rate:

\[
\frac{18}{1200}\times100\% = 1{,}50\%.
\]

**Câu 3:** Collector chỉ thấy **750/1.200 unique outcomes**, không phải 1.200.

**Câu 4:** Coverage = **750/1.200 = 62,5%**; missing count **1.200−750=450**, missing fraction **450/1.200=37,5%**. Không biết 450 missing là toàn success hay tập trung failures.

**Câu 5:** Client naive rate từ received sample là **3/750 = 0,40%**.

**Câu 6:** Không dùng 0,4% để GO vì **37,5% operations missing** có thể không random (offline clients, SDK crash, consent, network). Đề đã cung cấp **backend authoritative complete source**; phải dùng nó cho SLI đã định nghĩa. “Ít failures thấy được” không là “ít failures xảy ra”.

**Câu 7:** Candidate n=1.200 ≥1.000, backend rate=1,5% **>1%**, vì thế **STOP/HALT** theo policy. Không cần lấy collector 0,4% làm đối trọng vì nguồn đó incomplete và không đại diện.

**Câu 8:** **Có**, đã cài build 2804 vẫn có thể gặp lỗi khi store halt, đặc biệt nếu offline hoặc đã active. Halt ngăn tiếp tục phân phối theo provider mechanism, không thu hồi binary. Cần data-preserving mitigation/hotfix.

**Câu 9:** Hotfix 2805 authoritative rate **5/1.250 = 0,40%**; n=1.250 ≥1.000, rate ≤1%, data coverage/freshness đủ và các mandatory tests PASS theo fixture. Nó **đủ điều kiện được xem xét ADVANCE** với đúng hotfix cohort, không phải tự được provider phát hành.

**Câu 10:** Không cộng 1.200 candidate vào 1.250 hotfix để tăng mẫu hoặc pha loãng errors; **hai release identities khác nhau**. Store chưa có action/receipt phê duyệt nên không thể nói bản mới production published. Tăng rollout cần authorized reviewer và provider confirmation, tiếp tục quan sát active versions đã cài.

| Source / build | Eligible saves | Terminal failures | Tỷ lệ | Data completeness |
|---|---:|---:|---:|---|
| Backend 2804 authoritative | **1.200** | **18** | **1,50%** | **100% verified** |
| Client collector 2804 subset | **750** | **3** | **0,40%** | **62,50%** so backend |
| Backend hotfix 2805 | **1.250** | **5** | **0,40%** | **100% verified** |

**Chính giá trị 0,4% của client và hotfix có thể trùng nhau mà vẫn mang ý nghĩa khác hẳn:** client 2804 thiếu mẫu, hotfix 2805 có nguồn authoritative hoàn chỉnh. Không dùng point estimate mà bỏ qua provenance.

### 28.4. Tóm tắt số liệu, mẫu số và decision

~~~text
CA A — Android unique local-save operations:
  stable 25/5000 = 0.50%
  candidate 24/800 = 3.00% (6x, +2.5 percentage points): STOP
  hotfix phase 1: 9/900 = 1.00%, n<1000: HOLD
  hotfix cumulative: 12/1200 = 1.00%, n>=1000:
    Eligible for release manager ADVANCE review, not auto-GO.

CA B — iOS scheduled auto-updates vs observed app starts:
  phased day3: 5% of 20000 eligible = 1000 auto-update targets
  manual downloads: 180 (different observed unit)
  stable slow starts: 80/2000 = 4.00%
  candidate slow starts: 21/350 = 6.00% (1.5x)
  metric-only: n<500 HOLD; confirmed cross-tenant P0: STOP
  pause allowance: 30-12 = 18 days
  hotfix slow starts: 20/650 = 3.08%:
    Eligible for separate advance review with security gates.

CA C — authoritative backend vs incomplete client telemetry:
  backend candidate: 18/1200 = 1.50%: STOP (>1%, n>=1000)
  client observed: 3/750 = 0.40%
  client coverage 750/1200 = 62.50%; missing 450 = 37.50%
  backend hotfix: 5/1250 = 0.40%:
    Eligible for separate advance review, not published.
~~~

### 28.5. Thang chấm bài

| Tiêu chí | Trọng số | Điều kiện đạt |
|---|---:|---|
| Ca A Android STOP/HOLD/advance | **25%** | 0,5%, 3%, 6×, 1%, n=1.200 và decision đúng |
| Ca B iOS phased/manual/P0 | **25%** | 5%, 1.000 targets, 6%/4%, P0 STOP, 18 days remain |
| Ca C authoritative vs incomplete | **25%** | 1,5%, 62,5% coverage, 0,4% naive, STOP và hotfix scope |
| Provider semantics | **10%** | Không gọi halt/pause là rollback installed |
| Security/data/practical response | **10%** | P0 override, privacy/offline preservation |
| Trung thực về evidence | **5%** | Không báo test/store operations đã diễn ra thật |

Tổng **100%**. Bài không đạt nếu cộng hotfix samples vào candidate, coi iOS 5% là 5% active user sessions, dùng collector 0,4% để lấn át backend 1,5%, hoặc cho USER-B thấy nội dung A dù một frame rồi vẫn GO.

## 29. 50 anti-patterns khi đánh giá và điều khiển rollout

1. **Coi Play staged 5% là 5% toàn bộ thiết bị đã cài bản mới**, nhầm assignment và installed exposure.
2. **Coi iOS phased day3 là 5% active sessions**, không phải scheduled eligible auto-updates.
3. **Bỏ qua iOS manual downloads trong phased release**, đánh giá thấp exposure.
4. **Dùng một lịch tăng % Android tự động mà không query provider**, sai staged semantics.
5. **Cho staged rollout áp dụng first production publish trên Play**, thiếu platform support.
6. **Tin Play halt sẽ downgrade máy đã cài bản lỗi**, không có cơ chế như vậy.
7. **Không biết Play có 100%-release halt ở track phù hợp**, bỏ sót mitigation khả dụng.
8. **Giả Play 100%-halt dùng được cho first release**, không có prior version để phục vụ.
9. **Bấm Apple Pause rồi nói đã thu hồi bản mới khỏi iPhone**, sai tác động.
10. **Không tính giới hạn tổng 30 ngày Apple pause**, runbook không thực thi được.
11. **Dùng App Store manually downloaded user như phần tự động của 5% phase**, sai denominator.
12. **Coi store upload success là published/active**, không tra processing/review/status.
13. **Phê duyệt tên 2.6.0 mà không gắn exact build/IPA/AAB hash**, chọn nhầm binary.
14. **Không map Android R8/NDK symbols hoặc iOS dSYM theo binary**, crash triage mù.
15. **Coi crash SDK session fraction bằng Android vitals user-perceived crash DAU rate**, sai metric semantics.
16. **Gộp Android ANRs và iOS hangs thành một mẫu số chung**, so không cùng loại.
17. **Lấy sessions làm mẫu số unique local saves**, làm sai SLI.
18. **Đếm mỗi network retry là một unique outbox operation**, thổi phồng failures.
19. **Tính deferred offline thành terminal sync failure**, hiểu sai business state.
20. **Coi HTTP 200 luôn là mutation đã server ACK/commit**, có thể xóa outbox sớm.
21. **Dùng 0/0 làm 0% failures**, missing data bị tô xanh.
22. **Coi MetricKit daily payload chưa đến nghĩa app không crash**, reporting delay.
23. **Client collector thiếu 40% events nhưng vẫn GO bằng observed rate**, selection bias.
24. **Lấy telemetry sampled numerator chia toàn bộ backend denominator**, tỷ lệ không hợp lệ.
25. **Dùng số liệu received_time như event_time khi offline dài**, sai rollout window.
26. **Không ghi metric definition/schema version**, comparison bị instrumentation drift.
27. **Tính p95 chung bằng trung bình p95 mỗi device**, sai thống kê.
28. **Coi 1 lỗi trong 20 sessions có độ tin cậy như 500/10.000**, quên uncertainty.
29. **Lặp hypothesis p<0,05 mỗi 5 phút rồi tuyên bố chính xác 95%**, repeated peeking.
30. **Chọn OS/device cohort xấu nhất sau khi xem 50 charts mà không nói exploratory**, multiple comparisons.
31. **Global rate thấp nên bỏ qua một nhóm OS có critical regression**, cohort harm.
32. **Không kiểm Simpson's paradox/composition drift**, global average gây ảo tưởng.
33. **Cộng hotfix samples vào build cũ để đạt min sample**, cohort mixing.
34. **Chờ đủ n=1.000 trước khi dừng cross-tenant leak P0 đã tái hiện**, ưu tiên sai.
35. **Coi 99,99% success bù cho một lần USER-B thấy phiếu A**, sai security gate.
36. **Để remote flag OFF nhưng app offline vẫn chạy ON mà không test**, mitigation giả.
37. **Chuyển backend schema mà không kiểm old client compatibility**, rollback nguy hiểm.
38. **Hướng dẫn user clear app data khi notes chưa sync**, có thể gây mất dữ liệu.
39. **Ép update không có safe path cho offline kỹ thuật viên**, chặn công việc/khôi phục.
40. **Dùng vendor crash SDK thu full note text/ảnh/token**, privacy incident.
41. **Bật telemetry mà không có owner/retention/SDK disclosures**, thiếu purpose.
42. **Collector 503 khiến local save operation fail**, business path phụ thuộc telemetry.
43. **Alert chỉ có màu đỏ, không có source/denominator/owner/action**, on-call không thể xử lý.
44. **Xóa lịch sử quyết định STOP sau khi RESUME**, mất audit/forensics.
45. **Ghi store state HALTED trước khi provider xác nhận**, false claim.
46. **Hai operators tranh nhau increase/halt không có change lock**, race.
47. **Cho rằng manual review của store xong nghĩa App đã được update trên mọi device**, sai.
48. **Không phân biệt backend outage với binary regression**, remediation sai.
49. **Chỉ đo crash nên không phát hiện silent local data loss/tenant cache leak**, coverage sai.
50. **Nói đã thực hiện rollout/hotfix vì Markdown có runbook và test plan**, báo cáo không trung thực.

### 29.1. Không phải mọi failure đều cùng severity

Một icon lệch lề trên một thiết bị có thể là P3; một permission regression làm camera không dùng được có thể P1; một trường hợp **mất phiếu sau khi UI báo đã lưu hoặc lộ dữ liệu tenant khác** có thể là P0. Phân loại theo **impact, exploitability, dữ liệu bị ảnh hưởng, số lượng người dùng và khả năng khôi phục**, không chỉ raw event count hoặc percent.

### 29.2. Khắc phục đúng lớp

- **Store distribution config sai:** sửa Play/App Store rollout record và verify receipt.
- **Binary signing/identity sai:** rebuild/re-sign/re-export, không sửa manifest đã ký.
- **ANR/hang:** phân tích thread/main loop/locks và OS cohort, không chỉ update release note.
- **Local DB data loss:** sửa transaction/migration và recovery, không chỉ giảm log volume.
- **Backend authz leak:** enforce ACL, cache isolation, regression tests; không tắt security gate.
- **Data missing:** sửa instrumentation/coverage, không giả denominator nhỏ là toàn bộ.
- **P0 already-installed users:** contain/backport/hotfix/communication; store HALT đơn lẻ không đủ.

### 29.3. Rollout có chủ đích chứ không theo thói quen

Một ngày có ít crashes không tự đủ điều kiện tăng từ 20% lên 100%. Đôi khi HOLD là quyết định đúng; đôi khi một P0 cần STOP ngay không cần confidence interval. Hãy theo **gates được xác định trước và cơ chế nhà cung cấp hiện hành**, đồng thời vẫn có incident override khi user harm đã rõ.

### 29.4. Không dùng production user data để minh họa lỗi

Khi training/test, tạo FieldNotes users/tenants, offline notes, photo thumbnails và tokens **giả**, không dùng dữ liệu khách thật hoặc làm leak cố ý trên production. Giữ report restricted và redact log; tách QA simulation khỏi incident thật để không tạo tác hại mới.

## 30. Checklist GO/HOLD/STOP khi rollout Android và iOS

Đây là **mẫu operational checklist**. Người dùng phải ghi **actual evidence** từ exact build, source/CI, Play/App Store và app/backend metrics; bài chỉ cung cấp khung. Một ô [ ] chưa được tick không tự nghĩa đã FAIL, nhưng nếu là mandatory gate thì chưa thể coi PASS. **Không có thao tác phát hành, tạm dừng hay điều khiển store thật được thực thi trong bài**.

### 30.1. Release identity và preflight

- [ ] Có full approved source SHA, CI run/attempt và protected build inputs.
- [ ] Android AAB/IPA final artifact SHA-256 được đo thật.
- [ ] Android applicationId/versionName/versionCode đúng release ledger.
- [ ] iOS Bundle ID/CFBundleShortVersionString/CFBundleVersion đúng IPA.
- [ ] Signing Team/certificate/provisioning entitlements đúng target/channel.
- [ ] App extensions/embedded targets được verify identity và permissions.
- [ ] Provider app record/build ID/track đúng binary đã test.
- [ ] Crash mapping files/R8 symbols/dSYM match binary identity.
- [ ] Backend API versions, DB migration compatibility được phê duyệt.
- [ ] Crash/ANR/energy, offline-save và authz critical suites đã chạy.
- [ ] Không có P0 data loss/cross-tenant leak/token exposure pending.
- [ ] Privacy/permission/SDK disclosures được rà khi cần.
- [ ] Feature flags/defaults và kill-switch owner được ghi.
- [ ] Không có required gate NOT_RUN/BLOCKED bị bỏ qua khỏi decision.

### 30.2. Google Play staged update

- [ ] Release là bản update được staged, không nhầm first publish.
- [ ] Đúng production/testing track và audience/countries theo policy.
- [ ] Rollout % requested và provider-observed trùng.
- [ ] Người được chọn ngẫu nhiên/eligible theo semantics Play, không tự tính installed%.
- [ ] Play staged rollout không bị script auto-increase trái policy.
- [ ] Play Console release dashboard/Android vitals được kiểm theo version.
- [ ] User-perceived crash/ANR definitions/DAU denominator không bị đổi.
- [ ] Crash rate per device/OS model được rà khi meaningful và đủ sample.
- [ ] Android Play signing context và distributed bundle match release.
- [ ] Halt/resume permissions và fallback owner được xác minh.
- [ ] Play 100%-halt availability/first-release/prior-version constraints được kiểm.
- [ ] HALT không được mô tả là downgrade installed users.
- [ ] Store state/time/event receipts được lưu immutable.
- [ ] Khi Play API timeout, trạng thái UNKNOWN và query provider trước retry.

### 30.3. Apple App Store phased update

- [ ] App Store Connect version/build và signed IPA khớp approved release.
- [ ] Release đã qua review/approval stages phù hợp.
- [ ] Phased release option được chọn khi là version update eligible.
- [ ] Auto-update phase/day và percentage lấy từ provider.
- [ ] Apple 7-day schedule không bị giả là customer-installed rate.
- [ ] Manual downloads/updates vẫn được xem như exposure ngoài auto phase.
- [ ] Apple pause/resume permission/30-day cumulative allowance được kiểm.
- [ ] Pause không được ghi là uninstalled/downgraded.
- [ ] Không dùng same build TestFlight observations thay production cohort vô điều kiện.
- [ ] MetricKit/App Store diagnostics/data lag hiểu đúng.
- [ ] iOS 27 new MetricManager vs older MXMetricManager availability được kiểm nếu tích hợp.
- [ ] dSYM symbolication matches exact build.
- [ ] iOS background/scene/permission/device coverage đủ cho risk.
- [ ] App Store Connect provider state sau release action được xác minh.
- [ ] Review/pause/rollout action có authorized actor và receipt.

### 30.4. Instrumentation, data quality và privacy

- [ ] Mỗi metric có purpose, owner, numerator, denominator và sampling scope.
- [ ] local-save rate dùng unique eligible DB operations.
- [ ] Sync-ACK rate dùng unique eligible server-confirmed outbox operations.
- [ ] Deferred offline khác terminal failed.
- [ ] Network retries không tạo duplicate logical operations.
- [ ] Play user-perceived crash khác crash SDK session fraction.
- [ ] iOS hang/MetricKit data không bị nhập vào Android ANR mẫu số.
- [ ] Source event time vs collector received time được chuẩn hóa.
- [ ] Có timestamp timezone/unit và data freshness.
- [ ] Missing/unknown/provider lag được hiển thị, không điền zero.
- [ ] Sampling/consent bias và expected coverage được ghi.
- [ ] Cohort composition Android/iOS/OS major/network được kiểm.
- [ ] Không lấy average p95 per device thành global p95.
- [ ] Rà repeated peeking/multiple comparisons khi dùng inference.
- [ ] Confidence/min samples tương thích risk class.
- [ ] Không gửi raw note content/ảnh/GPS/token/user/tenant ID vào telemetry.
- [ ] Runtime SDK/collector egress canaries đã kiểm với synthetic data.
- [ ] Google Play Data safety/Apple App Privacy/PrivacyInfo.xcprivacy đúng data flow.
- [ ] Retention/vendor processors/erasure roles được kiểm.
- [ ] Collector outage không làm business local save thất bại.

### 30.5. Business correctness và offline-first

- [ ] Local save trả success chỉ sau durable DB commit theo contract.
- [ ] Process-kill/reopen không làm mất saved notes.
- [ ] Android Room/iOS Core Data/SwiftData migrations tương thích.
- [ ] Attachments/import không orphan hoặc mất references.
- [ ] Permission denied/camera failure có safe fallback.
- [ ] Outbox ghi pending trước/sau DB changes theo atomic policy.
- [ ] Network retry không làm duplicate mutation ở backend.
- [ ] Server ACK chỉ sau business commit/revision thực.
- [ ] App báo “Saved locally” khác “Synced” và không lừa user.
- [ ] Offline backlog có TTL/recovery đúng; không drop unsynced notes.
- [ ] WorkManager/BGTaskScheduler không được giả chạy đúng thời điểm.
- [ ] Account A→B clear private cache/thumbnail/tenant state.
- [ ] Backend 403 ngăn mọi unauthorized data access.
- [ ] UI không flash unauthorized content trước auth callback.
- [ ] P0 data integrity/authz tests độc lập luôn PASS.
- [ ] Support recovery guidance không hướng dẫn clear data khi chưa sync.

### 30.6. Canary thresholds và decision methodology

- [ ] Có baseline release/cohort match theo metric semantics.
- [ ] Có approved stop threshold và min sample rõ.
- [ ] Có approved advance threshold và min sample riêng.
- [ ] Data freshness và coverage minimum có policy.
- [ ] So cả absolute percentage points và relative ratio.
- [ ] Không mix candidate/stable/hotfix samples.
- [ ] User/session/device/operations denominators tách đúng.
- [ ] Đã kiểm khả năng Simpson's paradox/composition changes.
- [ ] Statistical confidence assumptions được ghi, không thần thánh hóa p-values.
- [ ] Sequential monitoring/repeated peeking được xử lý theo thiết kế.
- [ ] P0 override được ưu tiên hơn sample/confidence.
- [ ] Ngưỡng của Play/Apple hiện hành được kiểm nếu dùng.
- [ ] Status PASS/FAIL/UNKNOWN/NOT_RUN/BLOCKED/N/A được ghi rõ.
- [ ] Khi metrics thiếu, HOLD thay vì giả GO.
- [ ] Khi critical failure xuất hiện, STOP/containment có owner.
- [ ] Khi SLIs pass, chỉ đánh eligible-for-advance trước approver.
- [ ] Actual provider state/percentage phải được confirm sau approval.

### 30.7. Features, rollout flags và backend

- [ ] Binary distribution và feature exposure có version/identity riêng.
- [ ] Remote config có safe default khi mạng/service down.
- [ ] Flag changes và percentage/actor/time được audit.
- [ ] Device offline/cached flag vẫn an toàn.
- [ ] Kill switch không bỏ backend authentication/authorization.
- [ ] Old client/new server compatibility được test.
- [ ] New client/old server rollback compatibility được test.
- [ ] Schema/DB migration không khiến downgrade mất dữ liệu.
- [ ] Pending operations lưu an toàn khi server rollback.
- [ ] Config and backend deployment change points hiện trên dashboard.
- [ ] Có chặn feature server-side nếu binary đã tới users.
- [ ] Không hứa flag thay đổi tức thời trên máy offline.

### 30.8. Incident, provider action và phục hồi

- [ ] On-call/release manager/security/product owner được chỉ định.
- [ ] Có quyền truy cập Play Console và App Store Connect phù hợp.
- [ ] HALT/PAUSE/RESUME action dùng đúng provider APIs/state.
- [ ] Khi action timeout, query provider rồi mới đánh confirmed.
- [ ] Không có race giữa operators bấm halt và advance.
- [ ] Incident timeline ghi UTC và actual observed facts.
- [ ] Already-installed users được xử lý riêng với not-yet-updated users.
- [ ] iOS manual download cohorts được bao quát trong response plan.
- [ ] User offline vẫn có data-preserving safe behavior.
- [ ] Root cause/mitigation và hotfix mới được xác minh.
- [ ] Hotfix re-run P0 tests và thu sample riêng.
- [ ] Không thông báo “rolled back on device” khi chỉ mới pause store.
- [ ] Có status update/support communications theo incident policy.
- [ ] Có runbook staged rollouts và postmortem.
- [ ] Những fields/logs không cần thiết được purge theo retention.

### 30.9. Mẫu scorecard ký quyết định

~~~yaml
releaseReview:
  releaseId: "FN-ANDROID-2.6.0-R3"
  source: "PROTECTED_COMMIT_REF"
  signedArtifact: "ACTUAL_FINAL_AAB_SHA256"
  provider:
    name: "google_play"
    track: "production"
    reportedStatus: "NOT_VERIFIED"
    reportedRolloutPercent: "PENDING_PROVIDER_READ"
  observation:
    startUtc: "ACTUAL_START"
    endUtc: "ACTUAL_END"
    metricSource: "APPROVED_BACKEND_AND_PLATFORM"
    eligibleUniqueOperations: "ACTUAL_NUMBER"
    terminalFailures: "ACTUAL_NUMBER"
    samplePolicy: "APPROVED_MINIMUM"
    dataFreshness: "PENDING"
  gates:
    localDataDurability: "NOT_RUN"
    crossTenantAuthorization: "NOT_RUN"
    appPrivacy: "PENDING"
    platformCrashAnr: "UNKNOWN"
    backendHealth: "PENDING"
  approval:
    actor: "AUTHORIZED_RELEASE_MANAGER"
    decision: "HOLD"
    actionReceipt: "NOT_SUBMITTED"
~~~

Đây là **template**, không phải release đã kiểm. Trường “NOT_RUN” được giữ rõ; không đổi thành PASS trước khi có evidence. Release approval chỉ gắn final signed artifact, đúng source/cohort và actual provider status.

### 30.10. Phiếu quyết định nhanh trên trực ca

~~~text
RELEASE ID / PLATFORM     : [...]
EXACT BUILD / SHA         : [...]
STORE TRACK / STATUS      : [...]
CURRENT ROLLOUT STAGE     : [...]
OBSERVED ELIGIBLE SAMPLE  : [...]
NUMERATOR / DENOMINATOR   : [...]
SLI WINDOW & SOURCE       : [...]
DATA QUALITY / FRESHNESS  : PASS / UNKNOWN / BLOCKED
P0 SECURITY/DATA STATUS   : PASS / FAIL / NOT_RUN
CLIENT/BACKEND COMPAT     : PASS / FAIL / UNKNOWN
INCIDENTS OPEN            : [...]
STOP THRESHOLD            : [...]
ADVANCE MIN SAMPLE        : [...]
APPROVER / POLICY VERSION : [...]
DECISION                  : STOP / HOLD / ELIGIBLE_ADVANCE
PROVIDER ACTION REQUESTED : [...]
PROVIDER ACTION CONFIRMED : [...]
FOLLOW-UP / MONITOR       : [...]
~~~

**Quy tắc chốt:** nếu critical gate FAIL, STOP/NO-GO; nếu mandatory evidence thiếu, HOLD; nếu đủ evidence và đúng risk limits, mới xét ADVANCE. Provider action chỉ được coi thành công khi đã **xác minh state**; users đã cài vẫn cần tiếp tục được bảo vệ.

## 31. Nguồn chính thức và quy trình cập nhật release policy

Các nguồn bên dưới được dùng để xác minh semantics **tại thời điểm soạn bài, ngày 15/12/2026**. Platform UI, API permissions, release statuses, percentages và reporting sources có thể được Google/Apple thay đổi. Khi chuẩn bị release thật, **kiểm lại chính sách hiện hành** trước khi xây automation hoặc truyền đạt cho on-call; không coi code/schema/thông số ví dụ trong bài là production configuration.

### 31.1. Google Play staged rollout và fully rolled-out halt

- [Google Play Console Help — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149)
- [Google Play Console Help — Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429)
- [Google Play Console Help — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348)
- [Google Play Console Help — Review your app's data per release](https://support.google.com/googleplay/android-developer/answer/7383463)
- [Google Play Console Help — Control when changes are reviewed and published](https://support.google.com/googleplay/android-developer/answer/9859654)

**Điểm đã xác minh:** staged rollout dùng cho **app updates**; nhà phát triển chủ động tăng tỷ lệ, Play **không tự tăng** nấc như Apple. Halting a staged rollout ngừng phân phối mới nhưng không hạ bản đã cài. Google Play còn có **halt fully rolled-out release** cho các track/trạng thái phù hợp, nhưng không được hiểu là uninstall trên máy người dùng và có restrictions với first release/prior noncompliant version. Provider state vẫn là nguồn cần truy vấn thật.

### 31.2. Android vitals và chất lượng ứng dụng

- [Android Developers — Monitor app quality with Android vitals](https://developer.android.com/topic/performance/vitals)
- [Android Developers — Crashes and user-perceived crash rate](https://developer.android.com/games/optimize/vitals/crash)
- [Android Developers — Android vitals ANR overview](https://developer.android.com/games/optimize/vitals/anr)
- [Google Play Console Help — Monitor technical quality](https://support.google.com/googleplay/android-developer/answer/9844486)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — App startup time](https://developer.android.com/topic/performance/vitals/launch-time)
- [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats)

**Điểm đã xác minh:** user-perceived crash/ANR rates của Play có **provider-defined DAU/device-day denominator**. Chúng khác custom “crashes per observed sessions”; Android vitals cũng có bad behavior thresholds có thể đổi. Rà Play Console/official guidance trước khi dùng như một external SLO. WorkManager/background execution tuân OS constraints, không hứa telemetry luôn upload ngay sau lỗi.

### 31.3. Apple App Store phased release, state và quyền thao tác

- [Apple App Store Connect Help — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases)
- [Apple App Store Connect API — PhasedReleaseState](https://developer.apple.com/documentation/appstoreconnectapi/phasedreleasestate)
- [Apple App Store Connect API — App Store Version Phased Releases](https://developer.apple.com/documentation/appstoreconnectapi/app-store-version-phased-releases)
- [Apple App Store Connect Help — Version release options](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/select-an-app-store-version-release-option)
- [Apple App Store Connect Help — App Analytics](https://developer.apple.com/help/app-store-connect/view-app-analytics)
- [Apple Developer — App Store Connect](https://developer.apple.com/app-store-connect/)

**Điểm đã xác minh:** iOS/macOS/tvOS phased version update được phát tới một sample của users bật **automatic updates** theo lịch 7 ngày **1/2/5/10/20/50/100%**; manual downloads vẫn có thể xảy ra. Apple cho phép **pause nhiều lần, tối đa 30 ngày cộng dồn** theo hướng dẫn hiện tại. Apple có provider states **INACTIVE, ACTIVE, PAUSED, COMPLETE**. Không dùng các thuật ngữ đó thay actual installed-user exposure/rollback effect.

### 31.4. Apple MetricKit, diagnostics và iOS lifecycle

- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit)
- [Apple Developer — MetricKit updates](https://developer.apple.com/documentation/updates/metrickit)
- [Apple Developer — iOS & iPadOS 27 Release Notes](https://developer.apple.com/documentation/ios-ipados-release-notes/ios-ipados-27-release-notes)
- [Apple Developer — MXMetricManager (legacy)](https://developer.apple.com/documentation/metrickit/mxmetricmanager)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — Improving your app's performance](https://developer.apple.com/documentation/xcode/improving-your-app-s-performance)

**Điểm đã xác minh:** MetricKit có **daily performance/power metrics** và diagnostics riêng; **iOS 27+** có Swift-first **MetricManager** báo cáo qua asynchronous sequences, APIs legacy đã được Apple đánh dấu không khuyến nghị cho adoption mới. Nếu app vẫn hỗ trợ OS cũ, chọn API theo availability. Không lấy MetricKit delay hoặc missing payload để tự điền crash rate = 0.

### 31.5. Quyền riêng tư, chống dữ liệu thừa

- [Apple Developer — App Privacy details](https://developer.apple.com/app-store/app-privacy-details/)
- [Apple Developer — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files)
- [Apple Developer — User privacy and data use](https://developer.apple.com/app-store/user-privacy-and-data-use/)
- [Google Play Console Help — Provide information for Data safety](https://support.google.com/googleplay/android-developer/answer/10787469)
- [Android Developers — Privacy and security](https://developer.android.com/privacy-and-security)
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/)

**Điểm quan trọng:** observability data không tự là dữ liệu vô hại. Third-party crash SDKs, pseudonymous IDs, raw URLs, notes, crash attachments hoặc network headers có thể có privacy implications. Nếu không cần user content để dừng rollout, không thu. Dùng allowlisted metrics, retention/recipients policy và test egress trên Android/iOS.

### 31.6. Checklist cập nhật sau mỗi thay đổi platform/release

1. Khi **Google Play update staged/fully rolled-out halt policies**, cập nhật runbook và quyền Console/API.
2. Khi **Apple phased release schedule/pause behavior** đổi, cập nhật nấc/window/maximum pause và tests manual-download exposure.
3. Khi **Android vitals metric definitions/thresholds** đổi, sửa dashboard/denominator/alerts.
4. Khi **iOS SDK/MetricKit API** đổi, cập nhật availability, report delivery và dSYM symbolication.
5. Khi **CI signing/versioning** đổi, kiểm exact binary identity và provider build selection.
6. Khi **backend migrations** đổi, test old/new clients và rollback safety cho outbox.
7. Khi **feature flags** đổi, ghi effective config identity, safe default/offline state.
8. Khi **telemetry SDK/vender/consent** đổi, rà data coverage, privacy manifest/Data safety và retention.
9. Khi **rollout thresholds** đổi, version policy, statistical assumptions và data-quality requirements.
10. Khi **region/device mix** đổi, kiểm cohort confounding và targeted testing.
11. Khi **on-call ownership hoặc provider credentials** đổi, tập dượt pause/halt/verify receipts.
12. Khi **postmortem phát hiện dữ liệu thừa**, sunset fields/purpose thay vì thu thêm một cách mặc định.

## 32. Kết luận: quyết định phát hành phải dựa vào kết quả người dùng thật và bằng chứng đáng tin

Một lần CI xanh, một biểu đồ crash rate thấp hay một số “5% rollout” **chưa đủ để kết luận tiếp tục phát hành**. Phải biết exact build, cohort eligible và actual exposure, numerator/denominator, sự chậm trễ của provider, sự đầy đủ của dữ liệu và mức độ tác động đến công việc người dùng. Đặc biệt với ứng dụng offline-first, **data integrity, outbox ACK và tenant authorization** có thể quan trọng hơn cả số crash nhìn thấy.

### 32.1. Sáu nguyên tắc cuối

1. **Nguồn phân phối là trạng thái provider, không phải biến trong CI:** kiểm Play/App Store Connect và receipt sau action.
2. **Store percentage không là tỷ lệ thiết bị active:** đo exposure theo build/feature/operation có mẫu số đúng.
3. **Quality không chỉ crash:** có local save, sync ACK, startup, ANR/hang, backend compatibility, privacy và P0.
4. **Thiếu dữ liệu thì HOLD, không điền zero:** sampling, offline, provider lag và collector failures ảnh hưởng kết luận.
5. **Security/data P0 vượt mọi tỷ lệ đẹp:** đã xác minh leak/loss thì STOP/contain, không chờ statistical significance.
6. **Pause/halt chỉ giảm exposure mới:** người dùng đã cài cần data-preserving mitigation/hotfix và monitoring riêng.

### 32.2. Một quy trình thực hiện ngắn gọn

~~~text
Identify exact signed release artifact and provider track/state.
    -> Verify security/privacy/offline-data critical gates.
    -> Confirm eligible cohort, real exposure, and observation window.
    -> Compute SLIs with matching numerator/denominator and data source.
    -> Inspect data freshness, sample size, confidence and cohort mix.
    -> If confirmed P0: STOP/contain; protect already-installed users.
    -> Else if required evidence absent: HOLD; investigate and recheck.
    -> Else if approved quality guardrails fail: STOP/HOLD per severity.
    -> Else: submit ELIGIBLE_FOR_ADVANCE for authorized approval.
    -> Execute provider action only via permitted mechanism.
    -> Read provider receipt, monitor active installed users.
    -> Record decision and re-evaluate with new cohort observations.
~~~

### 32.3. FieldNotes cần bảo vệ điều gì nhất?

Nếu candidate Android có **3% lỗi local save** với đủ mẫu, dừng phân phối mới và bảo toàn phiếu offline. Nếu iOS phased release ở ngày thứ ba chỉ cho 5% auto-update audience nhưng một tài khoản B **thấy thumbnail của A**, security gate yêu cầu dừng ngay kể cả performance metrics chưa đủ mẫu. Nếu client collector báo **0,4% lỗi** nhưng thiếu **37,5% observations**, còn backend authoritative xác minh **1,5%**, phải ưu tiên nguồn đầy đủ và ngăn quyết định sai. Các con số này chỉ là **tình huống luyện tập**, không phải incidents thật.

**Mục tiêu của “Đánh giá chất lượng rollout và quyết định tiếp tục hoặc dừng” là phát hành giá trị mới mà không đánh đổi dữ liệu, quyền truy cập và độ tin cậy của người dùng, với một hồ sơ quyết định có thể kiểm tra lại.** Tệp này là bài kiến thức được soạn ở **STEP 4**; không có app thật được build, không có Play/App Store action, telemetry, tests, privacy review hay hotfix nào được thực hiện khi viết. Chỉ đánh dấu GO/STOP/HOLD cho production khi có **bằng chứng thực tế, đúng provider và người có thẩm quyền**.











