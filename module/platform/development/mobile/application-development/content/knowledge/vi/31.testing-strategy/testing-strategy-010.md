# Thiết lập tiêu chí chất lượng trước khi phát hành

> **Chương:** Chiến lược kiểm thử  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời biết khi nào cần giải pháp đa nền tảng.  
> **Phạm vi:** Định nghĩa tiêu chí **Go / No-Go**, cách chứng minh một bản Android/iOS đạt chuẩn bằng dữ liệu kiểm thử, kế hoạch triển khai từng đợt và hành động khi chất lượng suy giảm. Các mức mục tiêu và tên bản build trong ví dụ là **giả định nội bộ phục vụ học tập**, không phải ngưỡng bắt buộc của Apple/Google.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Definition of Done (DoD)**, **Release Candidate (RC)**, **release quality gate**, **production SLO** và **điều kiện tiếp tục rollout**.
2. Viết tiêu chí chất lượng có **mục tiêu đo được, đơn vị, mẫu số, thiết bị, điều kiện mạng, tập người dùng, cửa sổ quan sát, nguồn bằng chứng, owner và hành động nếu không đạt**.
3. Xác định **critical user journeys** cho app Android/iOS: cài mới, cập nhật/migrate dữ liệu, đăng nhập, quyền truy cập, API, offline, đồng bộ, deeplink, thông báo, thanh toán và đăng xuất.
4. Đặt chuẩn **P0/P1/P2/P3** gắn với mức tác động và chính sách chặn phát hành, thay vì dựa vào số lượng bug chung.
5. Thiết kế kiểm thử nhiều tầng: static/lint, unit, integration, UI, end-to-end, contract, thiết bị thật, exploratory và production canary.
6. Phân biệt **crash-free sessions**, **user-perceived crash rate trong Android vitals**, **ANR**, **UI hang**, latency P95/P99, tỷ lệ thành công nghiệp vụ và tỷ lệ test được thực thi.
7. Đo Android bằng Android vitals, Macrobenchmark, frame timing, thiết bị/OS matrix và Google Play pre-launch report; đo iOS bằng XCTest/XCUITest, Instruments, Xcode Organizer và TestFlight.
8. Đánh giá hiệu năng, pin/nhiệt, khả năng tiếp cận, quyền riêng tư, bảo mật, tương thích API, offline-first, lifecycle và khả năng phục hồi từ app bị kill.
9. Phân biệt **không có dữ liệu** với **đạt 0 lỗi**, tránh tuyên đạt ngưỡng từ mẫu nhỏ hoặc cohort bị thiên lệch.
10. Lập danh sách **blocking gates** và **warning gates**, cách xử lý waiver có giới hạn, risk acceptance và yêu cầu evidence cho quyết định Go/No-Go.
11. Thiết kế phát hành theo đợt, feature flag, rollback/roll-forward, theo dõi regression theo version/OS/model và ngưỡng dừng.
12. Giải bài thực hành với số liệu Android/iOS, tính KPI đúng mẫu số và ra quyết định cho từng nền tảng theo quy tắc có sẵn.

## 1. Bài toán: có bản build chạy được nhưng đã đủ chất lượng chưa?

Nhóm phát triển vừa hoàn thành phiên bản **BảoTrìGo 2.8.0**, ứng dụng hỗ trợ kỹ thuật viên nhận phiếu bảo trì, làm việc ngoại tuyến và đồng bộ khi có mạng trở lại. Bản Android và iOS đều biên dịch được, login trên máy của developer chạy bình thường.

Tuy nhiên:

- Một số người dùng mất mạng ngay khi bấm **“Hoàn tất phiếu”**.
- App cài mới hoạt động, nhưng chưa test **nâng cấp từ dữ liệu cũ**.
- Trên một điện thoại Android RAM thấp, khởi động chậm và có hiện tượng đứng ứng dụng.
- iOS có thể bị treo ở màn hình quyền camera trong một số phiên.
- Beta testers có vài crash nhưng không rõ đó là **6 phiên crash** hay **6 lần crash**.
- Nhóm nói “đã test hết” nhưng một trường hợp đăng nhập lại sau deep link chưa chạy.
- Có áp lực phát hành đồng thời hai nền tảng vì chiến dịch nội bộ.

**“Build thành công” chỉ chứng minh công cụ đã tạo artifact**, không chứng minh user hoàn tất việc, dữ liệu đúng, an toàn hoặc hiệu năng phù hợp trên thiết bị thật.

Câu hỏi trước phát hành phải là: **“Chúng ta có bằng chứng đủ tin cậy rằng rủi ro còn lại nằm trong mức đã chấp nhận, cho đúng người dùng và cấu hình sẽ nhận bản này không?”**

## 2. Quality gate là một hợp đồng quyết định, không phải lời hứa mơ hồ

Một tiêu chí có thể thực thi phải bao gồm:

~~~text
Gate ID: REL-OFFLINE-01
Risk: Kỹ thuật viên hoàn tất phiếu khi offline rồi đồng bộ.
Metric: successful unique sync operations / eligible attempted sync operations
Goal: >= 99.0% trong tập kiểm thử đã định nghĩa
Scope: Android và iOS riêng, release candidate cụ thể
Denominator: eligible operations đã thực sự bắt đầu
Window: đợt test 48 giờ, mỗi nền tảng >= 300 thao tác
Evidence: backend event ledger + test trace + CI/test run IDs
Owner: Mobile Lead + QA Lead
Fail: BLOCK release nền tảng ảnh hưởng
Missing evidence: BLOCK / NOT EVALUATED, không mặc định PASS
Retest: chạy lại toàn bộ critical path sau fix cùng build mới
~~~

**Ngưỡng 99,0% ở đây là mục tiêu giả định của bài**, không phải mức Google hay Apple công bố cho mọi app. Với đường thao tác đặc biệt nhạy cảm (thanh toán, cập nhật dữ liệu y tế), có thể yêu cầu **100% các ca kiểm thử có định danh cụ thể**, thay vì chấp nhận 1% lỗi.

### Các câu hỏi mọi gate phải trả lời

| Câu hỏi | Câu trả lời cần có |
|---|---|
| **Đo điều gì?** | Sự kiện, công thức và đơn vị rõ |
| **Đo trên ai/cái gì?** | Platform, build, OS, device class, cohort |
| **Đo trong khoảng nào?** | Thời gian, số mẫu và môi trường |
| **Mục tiêu?** | Threshold/pass criterion có phiên bản |
| **Bằng chứng ở đâu?** | Run ID, dashboard, report và người kiểm |
| **Nếu thất bại?** | Block, sửa, rollback, waiver hay monitor |
| **Ai chịu trách nhiệm?** | Owner có quyền xử lý và ký quyết định |

Một KPI “App mượt” không thể tự động kiểm tra. Một KPI “P95 cold startup ở device tier được chỉ định không quá 2,5 giây với ít nhất 100 lần đo theo protocol X” thì kiểm tra được.

## 3. DoD khác Release Readiness và production SLO

| Khái niệm | Dùng khi nào | Chứng minh gì | Chưa chứng minh |
|---|---|---|---|
| **Definition of Done** | Kết thúc một ticket/feature | Code, review, unit tests, docs của thay đổi đạt tiêu chí nhóm | Toàn app đủ an toàn để phát hành |
| **Release Candidate (RC)** | Đóng băng artifact đem kiểm cuối | Có version/build/signature/config cố định | Đã đạt tất cả quality gates |
| **Pre-release gate** | Trước khi đưa ra production | Bằng chứng test, performance, policy, incident readiness | Bản phát hành sẽ không bao giờ có lỗi |
| **Canary/staged gate** | Trong lúc một phần người dùng nhận bản | Có dữ liệu thực tế để quyết định mở rộng/dừng | Mọi device/config đã được quan sát đủ |
| **Production SLO** | Vận hành lâu dài | Mức độ tin cậy qua cửa sổ dài | Sự cố từng người không quan trọng |
| **Emergency hotfix policy** | Sự cố production | Cân bằng rủi ro của hotfix với lỗi đang xảy ra | Được bỏ mọi kiểm tra bảo mật |

**Một feature pass DoD không miễn kiểm tra migration, signing, store metadata và các luồng xuyên tính năng.** Ngược lại, không nên biến mỗi gate thành một quy trình hành chính không có dữ liệu đo.

## 4. Bản ứng viên phải được định danh và tái tạo

Mỗi bản được duyệt cần một **release evidence manifest**:

~~~yaml
release: "2.8.0"
android:
  versionCode: 2809
  artifact: "app-release.aab"
  signingIdentity: "release-key-id-redacted"
ios:
  marketingVersion: "2.8.0"
  buildNumber: "408"
  artifact: "ios-distribution-build"
backendCompatibility:
  apiContract: "v3.21"
  schemaMigration: "17-to-18"
ci:
  sourceCommit: "example-commit-8e31"
  pipelineRun: "ci-20261215-017"
  environment: "preprod"
  testDataSet: "ticket-fixture-v6"
~~~

Đây là **metadata giả định**, không phải file cần tạo trong workspace. Không viết private signing key, keystore password, provisioning secrets hoặc token vào manifest chia sẻ.

### Điều cấm khi ra quyết định

- Test **debug** rồi phát hành một **release build khác** mà không có kiểm chứng build đích.
- Thay dependency hoặc cấu hình sau khi đã ký Go, nhưng giữ nguyên báo cáo QA cũ.
- Chạy Android backend staging v3.21 rồi phát hành iOS kết nối một API v3.22 chưa test compatibility.
- Đổi remote config/feature flag không lưu lại trạng thái có lúc test.
- Đếm kết quả build RC-03 như thể đã được chạy trên RC-04.

**Bất cứ thay đổi có thể ảnh hưởng hành vi sau gate phải được đánh giá tác động và chạy lại phần test thích hợp.** Bản binary được review, ký và phân phối phải có thể truy ngược từ evidence.

## 5. Xếp hạng rủi ro P0–P3: severity khác priority

| Mức | Tác động ví dụ trên mobile | Release policy đề xuất |
|---|---|---|
| **P0 / Critical** | Mất/rò dữ liệu người dùng, thanh toán sai nghiêm trọng, truy cập trái tài khoản, crash toàn bộ màn hình đăng nhập | **Chặn phát hành**; có thể kích hoạt incident |
| **P1 / High** | Không hoàn tất quy trình nghiệp vụ chính, duplicate offline writes dẫn đến sai phiếu, crash thường gặp trên OS được hỗ trợ, lỗi a11y khóa critical task | **Chặn phát hành** nếu chưa được sửa và retest |
| **P2 / Medium** | Lỗi có workaround rõ, ảnh hưởng màn hình phụ hoặc một model ít dùng với giới hạn đã định | Có thể cân nhắc waiver có thời hạn và owner |
| **P3 / Low** | Sai khoảng cách, wording, minor visual issue không làm hiểu sai nghiệp vụ | Có thể đưa backlog và phát hành |

**Severity là mức thiệt hại; priority là thứ tự xử lý.** Một lỗi P2 xảy ra rất rộng có thể được ưu tiên hơn một lỗi P1 rất hiếm để sửa, nhưng nếu release gate quy định **P1 mở = BLOCK**, không được tự biến thành “P2 vì đã sát deadline”.

### Phân hạng theo impact, không chỉ tên lỗi

- Một crash ở màn hình giới thiệu có workaround có thể khác crash ở bước gửi thanh toán.
- Lỗi chỉ xuất hiện trên thiết bị đời cũ nhưng vẫn trong hỗ trợ và chiếm 20% user có thể là P1.
- Accessibility không cho người dùng VoiceOver/TalkBack thực hiện bước xác thực quan trọng có thể là P1/P0.
- Data corruption, cross-account leak và không khôi phục được offline drafts thường là blockers mạnh hơn vấn đề màu sắc.

## 6. Từ critical journeys đến danh mục chất lượng

Ứng dụng bảo trì có những luồng không thể hỏng:

1. Cài mới → onboarding → login an toàn.
2. Khôi phục phiên sau process death và token refresh.
3. Nhận danh sách phiếu từ backend, mở phiếu đúng người.
4. Chỉnh sửa nội dung, chụp ảnh/đính kèm với quyền camera/media được kiểm soát.
5. Offline tạo/chỉnh sửa/hoàn tất phiếu, lưu local transaction.
6. Online lại → đồng bộ idempotent, không mất draft/đè revision mới hơn.
7. Push/deep link → mở đúng phiếu sau auth, không lộ dữ liệu account khác.
8. Logout và login account khác → xóa/cô lập cache/tài liệu nhạy cảm.
9. Nâng cấp từ build cũ với database migration, không xóa dữ liệu người dùng.
10. Quay lại màn hình trước, orientation/foldable, background/foreground và battery constraints.
11. Khả năng truy cập cho TalkBack/VoiceOver và cỡ chữ lớn.
12. Nếu có paywall/entitlements: mua/khôi phục/hoàn tiền/expired không vượt quyền.

**Các luồng được chọn phải gắn rủi ro của sản phẩm thật**, không sao chép nguyên bộ test ứng dụng mạng xã hội sang app theo dõi phiếu.

## 7. Tám chiều chất lượng để không sót lỗi hệ thống

| Chiều | Câu hỏi trọng tâm | Bằng chứng |
|---|---|---|
| **Chức năng & dữ liệu** | Người dùng hoàn tất đúng tác vụ? | Critical E2E/DB/contract tests |
| **Độ ổn định** | Crash, ANR, hang có vượt mức chấp nhận? | Vitals, crash reports, session cohort |
| **Hiệu năng & tài nguyên** | Startup, UI jank, memory, CPU, pin ra sao? | Benchmark, Instruments, device traces |
| **An toàn & quyền riêng tư** | Có rò dữ liệu, quyền rộng, logging secrets? | Threat model, MASVS tests, review |
| **Accessibility & UX** | User có thể dùng bằng screen reader/cỡ chữ lớn? | Manual + automated accessibility audit |
| **Tương thích & lifecycle** | Chạy trên OS/model và khi process bị kill? | Device matrix, upgrade/migration tests |
| **Khả năng phục hồi** | Offline, retry, timeout, bad network, server unavailable? | Chaos/fault-injection + evidence |
| **Phân phối & vận hành** | Store compliance, observability, rollout/stop/rollback? | Release checklist, console/report, on-call |

Nếu chỉ có UI screenshots và “chạy demo mượt”, nhiều chiều chưa có bằng chứng. **Test coverage không chỉ là phần trăm dòng code được chạy; đó còn là độ bao phủ rủi ro và thiết bị.**

## 8. Đặt ngưỡng riêng cho mỗi nền tảng, không lấy bừa một con số chung

Một **policy ví dụ** cho BảoTrìGo, phải được nhóm phê duyệt trước khi xem kết quả:

| Gate | Mục tiêu giả định | Yêu cầu evidence |
|---|---|---|
| `G-SEC` | 0 P0/P1 security/privacy chưa giải quyết | Security review + device/data tests |
| `G-BUG` | 0 P0/P1 functional issues còn mở | Bug tracker triaged + owner |
| `G-E2E` | **48/48** critical test cases PASS **trên mỗi OS** | Test run cho đúng build/OS |
| `G-MIG` | **4/4** kịch bản DB migration PASS mỗi OS | Clean install + upgrade traces |
| `G-CRASH` | Crash-free sessions **≥99,70%** mỗi OS | ≥2.000 phiên đủ telemetry/nền tảng |
| `G-ANR-A` | Android user-perceived ANR **≤0,20%** | ≥1.000 DAU theo cách đo Android vitals |
| `G-START` | P95 cold start **≤2,50 giây** mỗi OS | ≥100 phép đo theo device protocol |
| `G-SYNC` | Offline sync success **≥99,0%** mỗi OS | ≥300 thao tác eligible/OS |
| `G-A11Y` | 0 lỗi P0/P1 ngăn critical task với assistive tech | Manual + screen reader evidence |
| `G-REL` | Signing, version, store privacy/data declarations, backward API compatibility PASS | Release/artifact checklist |
| `G-OPS` | Monitoring, rollback/stop, owner/on-call và runbook đã sẵn sàng | Diễn tập/kiểm tra trước phát hành |

**Mọi threshold trong bảng là mục tiêu nội bộ GIẢ ĐỊNH.** Google Play có ngưỡng Android vitals riêng (phụ thuộc metric), Apple có reporting/goals riêng; không coi 99,70%, 2,50 giây hoặc 0,20% là yêu cầu chính thức của các store. Đối với một số rủi ro (rò PII, cấp quyền nhầm), không nên chấp nhận "99%" vì hậu quả quá lớn.

### Những gate bắt buộc đủ mẫu

Nếu 20 phiên beta không crash, điều đó **không** chứng minh crash-free sessions ≥99,70% với độ tin cậy hợp lý. Không đủ mẫu → **INSUFFICIENT_EVIDENCE** chứ không phải PASS.

## 9. Hard gate, warning gate và no-data

Một bảng đánh giá nên có ít nhất bốn trạng thái:

| Kết quả | Điều kiện | Phản ứng |
|---|---|---|
| **PASS** | Evidence hợp lệ + đủ mẫu + đạt threshold | Có thể xem gate khác |
| **BLOCK** | Lỗi nghiêm trọng hoặc metric không đạt | Dừng phát hành phần liên quan |
| **INSUFFICIENT_EVIDENCE** | Không chạy test/thiếu dữ liệu/thiếu thiết bị | Thu thập thêm; với hard gate thì chưa Go |
| **WARN** | Gate cảnh báo không bắt buộc, có regression nhỏ đã định nghĩa | Review owner, tạo theo dõi và plan cải thiện |

**Không biến `INSUFFICIENT_EVIDENCE` thành PASS vì dashboard hiện “0 lỗi”.** Có thể dashboard mới bật, chỉ đo 30% người dùng hoặc logs chưa về.

### Waiver có điều kiện

Chỉ cân nhắc cho lỗi **không nằm ở hard security/data gate** và theo chính sách:

~~~text
Waiver:
  gateId: G-UI-OPTIONAL
  affectedBuild: RC-04
  scope: iPhone nhỏ, màn hình lịch sử cũ
  impact: Không cản critical task
  workaround: Có và đã kiểm
  owner: Mobile Lead + Product Owner
  expiresAt: Trước lần release kế tiếp
  followUpIssue: BUG-921
  rollbackTrigger: Tỷ lệ support tăng ...
~~~

Không chấp nhận waiver cho leak token, mất dữ liệu hoặc bypass authorization chỉ để đạt deadline. Quyết định cần được ghi lại và có người chịu trách nhiệm.

## 10. Test policy phải cố định **trước** khi đo

Hãy đóng băng:

- Release candidate/versionCode/buildNumber/commit.
- Product scope và danh sách **critical tests** có ID, owner.
- Cách đếm và thiết bị/phân khúc tham gia.
- Định nghĩa crash/session, ANR/DAU, startup P95, sync-success và cửa sổ.
- Severity rubric, hard/soft gates và fallback.
- Baseline bản hiện tại (nếu có), cách đánh giá regression.
- Quy tắc feature flag, stop rollout, owner, phương án hotfix.
- Cách đo accessibility/security trên thiết bị.

**Không hợp thức hóa một bản lỗi bằng cách đổi threshold sau khi nhìn kết quả.** Nếu buộc thay policy vì yêu cầu mới, ghi quyết định và áp lại cho các bản/cohorts liên quan; không lặng lẽ sửa số.

## 11. Dựa vào rủi ro để chọn test, không chạy mọi thứ với cùng tần suất

| Rủi ro | Tầng test nhanh | Tầng test thực tế |
|---|---|---|
| `null` / state reducer / validation | Unit tests | UI test lỗi nhập |
| Backend API schema thay đổi | Contract tests, fake server | Staging integration, backward compat |
| Đồng bộ offline sai thứ tự | State machine/property tests | Device airplane mode, process death |
| DB migration lỗi | Migration tests nhiều schema versions | Upgrade app thật giữ dữ liệu |
| Permission camera bị từ chối | ViewModel tests | Android/iOS permission flows |
| Login/token refresh | Auth-state unit tests | 401/re-auth/deep link cold start |
| Crash/ANR | Static analyzers, stress tests | Android vitals/TestFlight/Organizer |
| Startup/memory/battery | Macrobenchmark/XCTest metrics | Device profiling/network variability |
| Accessibility | Semantics checks | TalkBack, VoiceOver, font scale |
| Signing/entitlements | CI validation | TestFlight/Play track smoke |
| Tính năng mua hàng | Fake billing + server tests | Sandbox/store test purchases |

Một unit test pass không chứng minh permission dialog hoạt động trên OS mới. Một device test pass trên flagship không chứng minh máy RAM thấp không ANR.

## 12. Test pyramid và chi phí phát hiện lỗi

~~~mermaid
flowchart TB
    A["Unit / pure state tests — nhiều, nhanh"]
    B["Component / repository / contract tests — vừa"]
    C["UI instrumentation + integration — có chọn lọc"]
    D["Device E2E, exploratory + beta — ít nhưng rủi ro cao"]
    A --> B --> C --> D
~~~

- **Unit:** milliseconds/seconds; dùng cho validation, reducers, authorization decisions, retry idempotency.
- **Component/integration:** DB thật hoặc in-memory, fake API, contract tests; kiểm transaction/caching.
- **UI instrumentation:** test navigation, accessibility semantics, input, back stack, lifecycle.
- **End-to-end:** test với backend staging, store sandbox, thiết bị thật, network interruptions và permission OS.
- **Exploratory:** người kiểm thử tìm bug nằm ngoài script, nhất là UX/cảm giác giật, haptic, layout, rotation.
- **Beta/field telemetry:** bổ sung thông tin thực tế; không thay cho P0/P1 test trước phát hành.

Mục tiêu không phải “100% dòng code có test” bằng mọi giá. Ưu tiên **mỗi rủi ro quan trọng có ít nhất một biện pháp phát hiện đáng tin**, rồi dùng thêm các tầng nhanh để giảm thời gian sửa.

## 13. Release pipeline theo thứ tự tăng chi phí

~~~mermaid
flowchart TD
  A["Commit + pull request"] --> B["Static, lint, dependency scan"]
  B --> C["Unit + contract tests"]
  C --> D["Build/sign RC đúng cấu hình"]
  D --> E["Instrumented/UI + migration"]
  E --> F["Device matrix + perf/security/a11y"]
  F --> G["Beta Android track / TestFlight"]
  G --> H{"Hard quality gates đạt?"}
  H -->|No| I["BLOCK, fix, new RC, retest"]
  H -->|Yes| J["Go/No-Go có chữ ký owners"]
  J --> K["Staged/Phased rollout"]
  K --> L{"Production guards đạt?"}
  L -->|No| M["Halt/pause/disable flag / hotfix"]
  L -->|Yes| N["Expand with monitoring"]
~~~

**CI xanh là điều kiện cần, không đủ.** Màn hình đăng nhập có thể hoạt động trên simulator nhưng crash khi camera permission bị từ chối trên máy thật. Ngược lại, test flaky cần được điều tra/quarantine có kiểm soát; không tự bỏ qua mọi test đỏ trong một lần release.

## 14. Chất lượng evidence: test xanh nhưng có đáng tin không?

Một test chỉ có ý nghĩa nếu dữ liệu thử **đúng lớp lỗi** và kết quả **có thể truy vết**:

- **Deterministic input:** cùng seed, mock responses, clock/timezone và initial DB state.
- **Controlled failures:** có 401/403/409/429/5xx, timeout, mạng mất, callback lặp.
- **Version matching:** test đúng RC, package/bundle ID, backend contract, remote config.
- **Device and environment:** emulator/simulator hay máy thật, Android API, iOS version, RAM tier, storage/mạng.
- **Test isolation:** dữ liệu của case trước không vô tình tạo PASS case sau.
- **Repeatable report:** ID, status, screenshot/log redacted, trace, owner, nguyên nhân nếu fail.
- **Privacy:** không ghi token đăng nhập, dữ liệu y tế, ảnh khách hàng và địa chỉ thật vào artifacts CI.

### Bằng chứng theo một ca

~~~text
Test: CRIT-OFFLINE-07
Build: android 2.8.0 (2809) / iOS 2.8.0 (408)
Environment: Staging API v3.21
Given: Ticket #42 revision 8; app offline
When: User cập nhật ghi chú, app bị kill, online lại
Then: Draft tồn tại, sync đúng một lần, server revision 9
Evidence: ci-run-017, server-op-42-note-1, test-video-redacted
Result: PASS/FAIL/NOT RUN
Device: Pixel 6a API 35 / iPhone 13 iOS 18 (fixtures)
Owner: Mobile QA
~~~

**Tên model/OS trong ví dụ là dữ liệu giả định.** Một case PASS ở simulator không tự xác nhận behavior trên thiết bị thật; đánh dấu nguồn evidence minh bạch.

## 15. Static checks, dependency và phát hành đúng artifact

Lớp nhanh trong CI:

| Kiểm tra | Android | iOS | Policy |
|---|---|---|---|
| Compiler + warnings nghiêm trọng | Kotlin/Java build, lint | Swift build, static analyzer | 0 compile errors; warning mới nghiêm trọng được review |
| Dependency/version scan | Gradle dependencies, SBOM | Swift Package/CocoaPods/lock files | Không để lỗ hổng mức block chưa xử lý |
| Secret scanning | Keystore/token/key trong repo | Signing keys/API keys | Không có secret lộ |
| Test unit | JUnit/Kotlin tests | XCTest tests | Toàn bộ required tests PASS |
| Contract schema | API models/serialization | API models/serialization | Backward compatible |
| Signed build metadata | AAB/versionCode/signature config | IPA/build number/entitlements | Khớp release manifest |
| App permissions | Manifest target SDK / dangerous permissions | Info.plist purpose strings, entitlements | Xin quyền tối thiểu, mô tả đúng |
| Privacy/disclosure | Play Data safety/permissions forms | App privacy details/required-reason API declarations | Khớp chức năng thực |

Với mã native, **build configuration** thường thay đổi tối ưu hóa, minification, symbol stripping, signing, push capabilities và endpoint. Test QA phải bao gồm artifact gần với production nhất, không chỉ ứng dụng debug.

### Checklist artifact

~~~text
Build reproducible? → commit + lockfile + toolchain.
Release symbols uploaded? → Android mapping/native symbols,
                            iOS dSYM theo build.
Backend compatibility? → API N-1/N nếu rollout không đồng bộ.
Feature flags documented? → enabled/disabled per cohort.
Signed artifact smoke? → cài đặt, mở, login, deep link,
                         offline DB và crash reporting.
Store submission metadata? → privacy, screenshots, policy,
                             export compliance nếu liên quan.
~~~

## 16. Kotlin: unit test cho quy tắc không ghi đè state offline cũ

Một hàm domain nhỏ thường dễ kiểm tra hơn UI flow dài:

~~~kotlin
data class TicketVersion(
    val ticketId: String,
    val revision: Long,
    val isOwnedByCurrentAccount: Boolean
)

enum class MergeDecision {
    APPLY,
    IGNORE_OLD_OR_DUPLICATE,
    WRONG_TICKET,
    NEEDS_AUTHORIZATION,
    NEEDS_RECONCILIATION
}

fun decideRemoteMerge(
    local: TicketVersion,
    remote: TicketVersion
): MergeDecision {
    if (local.ticketId != remote.ticketId) {
        return MergeDecision.WRONG_TICKET
    }
    if (!remote.isOwnedByCurrentAccount) {
        return MergeDecision.NEEDS_AUTHORIZATION
    }
    if (remote.revision <= local.revision) {
        return MergeDecision.IGNORE_OLD_OR_DUPLICATE
    }
    if (remote.revision > local.revision + 1L) {
        return MergeDecision.NEEDS_RECONCILIATION
    }
    return MergeDecision.APPLY
}
~~~

### JUnit

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class TicketVersionTest {
    @Test
    fun outdatedPushDoesNotOverwriteTicket() {
        val local = TicketVersion("42", 9, true)
        val oldRemote = TicketVersion("42", 8, true)

        assertEquals(
            MergeDecision.IGNORE_OLD_OR_DUPLICATE,
            decideRemoteMerge(local, oldRemote)
        )
    }

    @Test
    fun revisionGapRequiresFetch() {
        val local = TicketVersion("42", 8, true)
        val remote = TicketVersion("42", 11, true)

        assertEquals(
            MergeDecision.NEEDS_RECONCILIATION,
            decideRemoteMerge(local, remote)
        )
    }

    @Test
    fun foreignAccountNeverGetsAccess() {
        val local = TicketVersion("42", 8, true)
        val remote = TicketVersion("42", 9, false)

        assertEquals(
            MergeDecision.NEEDS_AUTHORIZATION,
            decideRemoteMerge(local, remote)
        )
    }
}
~~~

**Ý nghĩa:** kiểm quy tắc nhận phiên bản, không phải bảo đảm mọi trạng thái offline an toàn. Production còn cần outbox idempotency, DB transaction, tombstone, token/account scope và server authorization. `isOwnedByCurrentAccount` chỉ là cờ minh họa đã có từ tầng auth; client không thể tự gán true để vượt quyền backend.

## 17. Jetpack Compose UI tests: assertion quan sát được

Tạo UI nhỏ có ngữ nghĩa dễ kiểm:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ConnectionBanner(isOffline: Boolean) {
    if (isOffline) {
        Text("Đang ngoại tuyến; thay đổi sẽ đồng bộ sau.")
    }
}
~~~

Test trong **androidTest** với Compose UI test dependencies:

~~~kotlin
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class ConnectionBannerTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun offlineBannerIsVisible() {
        rule.setContent {
            ConnectionBanner(isOffline = true)
        }
        rule.onNodeWithText(
            "Đang ngoại tuyến; thay đổi sẽ đồng bộ sau."
        ).assertIsDisplayed()
    }
}
~~~

Đây là ví dụ component; để test một hành trình thật, injection phải cung cấp fake repository để mô phỏng offline/online rồi kiểm data persisted. **Đừng dùng `Thread.sleep()` để chờ ngẫu nhiên**; tận dụng Compose idling resources/await assertions, đồng bộ callback theo trạng thái ổn định.

### UI assertions nên đủ nghĩa

- Form lỗi có mô tả và action sửa.
- Nút gửi không bị kích hoạt hai lần khi request đang xử lý.
- Back navigation không làm mất draft.
- Trạng thái offline hiển thị mà không che thao tác khẩn.
- Permission denied tạo fallback không làm app crash.
- Không thấy nội dung của account A sau login account B.

## 18. Android migration và instrumentation tests

Một nâng cấp app có thể thất bại dù cài mới thành công:

~~~text
Old build 2.7.0:
  Room schema v17
  Ticket #42 draft local, offline
  Outbox op-1 PENDING

Upgrade 2.8.0:
  Room migration 17 → 18
  Ticket #42 draft vẫn đủ text/owner
  Outbox op-1 vẫn pending và idempotency key giữ nguyên
  Khi mạng về → gửi đúng một operation
  Không tạo duplicate, không mất owner scope
~~~

### Bốn kịch bản migration nên có

1. DB sạch (new install) lên schema v18.
2. DB có draft + outbox từ v17 lên v18.
3. DB v17 có tombstone/pending delete, không làm dữ liệu hồi sinh.
4. DB thuộc account A, sau nâng cấp/logout B không đọc được dữ liệu A.

Room `MigrationTestHelper` có thể tạo schema cũ rồi chạy migrations trong test. Song migration correctness phải kiểm **dữ liệu sau migrate** chứ không chỉ DB mở thành công.

**Không dùng destructive migration (`fallbackToDestructiveMigration`) để “sửa lỗi” trên production dữ liệu user cần giữ**. Nếu sản phẩm chủ động xóa dữ liệu cache tái tải được, hãy mô tả rõ cái gì có thể bỏ và cái gì là draft/user-generated không được mất.

## 19. Android vitals: Crash và ANR là metric theo người dùng hoạt động

Google Play **Android vitals** phân biệt:

- `User-perceived crash rate`: phần trăm **daily active users** có ít nhất một crash được coi là người dùng cảm nhận được theo định nghĩa vitals.
- `User-perceived ANR rate`: phần trăm daily active users có ít nhất một ANR kiểu thuộc diện user-perceived (thường liên quan input dispatch timeout).
- `Per-device thresholds`: rủi ro riêng của một model có thể cao dù tỷ lệ tổng nhìn ổn.
- Crash traces/ANR clusters: cần triage theo stack trace, phiên bản build, OS/model.

Theo tài liệu Android Developers truy cập tháng 12/2026, ngưỡng **bad behavior** của Play cho điện thoại gồm: user-perceived crash **1,09%** tổng, user-perceived ANR **0,47%** tổng; mức theo model là **8%** cho cả hai. Đây là **ngưỡng ảnh hưởng khả năng được đề xuất/hiển thị trên Google Play**, **không phải đề xuất cho phép phát hành sát ngưỡng đó**. Các định nghĩa và threshold có thể đổi, vì vậy kiểm Play Console/docs mới khi ra quyết định.

Nguồn: [Android vitals — Crashes](https://developer.android.com/google/play/vitals/crash), [Android vitals — ANRs](https://developer.android.com/google/play/vitals/anr).

### Mẫu số không đồng nhất

~~~text
Android vitals:
  2 người dùng-đang-hoạt-động trong ngày có user-perceived ANR
  2.000 daily active devices/users theo nguồn
  → 2/2000 = 0,10%.

Crash-free sessions trong công cụ telemetry riêng:
  6 sessions gặp >=1 crash
  4.000 sessions đã quan sát
  → (4000-6)/4000 = 99,85%.
~~~

**Không lấy `6/4.000` rồi gọi là Android vitals user-perceived crash rate**: một user có thể có nhiều phiên trong ngày, vitals dùng mẫu số khác và bộ lọc “user-perceived” riêng.

### Khi Android vitals chưa có đủ dữ liệu

- Bản RC chưa được phát tới nhóm Play đủ lớn.
- Cửa sổ dashboard/report chưa cập nhật.
- Một số thiết bị/phiên không gửi diagnostics.
- Dữ liệu tổng có thể ẩn lỗi nặng ở model RAM thấp.

Hãy dùng **beta telemetry + device tests** trước, rồi bổ sung Android vitals trong rollout. Không báo vitals 0% nếu app chưa có user đủ để đo.

## 20. Android Macrobenchmark: đo cold startup và UI performance

Đo hiệu năng trên **release-like build** và device profile cố định; không lấy thời gian `gradlew assemble` thay app startup.

~~~kotlin
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class StartupBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldStart() {
        benchmarkRule.measureRepeated(
            packageName = "com.example.maintenance",
            metrics = listOf(StartupTimingMetric()),
            startupMode = StartupMode.COLD,
            iterations = 10,
            setupBlock = {
                pressHome()
            }
        ) {
            startActivityAndWait()
        }
    }
}
~~~

**Điều kiện:** Macrobenchmark phải ở **benchmark test module**, target app/build phù hợp (non-debuggable/profileable theo setup), hardware phù hợp và manifest/packageName thực sự tồn tại. Đoạn code này chỉ là skeleton, **chưa chạy** trên dự án.

### Đặt protocol để có thể so

- Cold/warm/hot start **đo riêng**, không trộn.
- App data đã login hay clean login? Chọn đúng user journey.
- Pin %, thermal state, OS animations, network, server stub/real, background load.
- Thiết bị đại diện low/mid/high RAM, ít nhất một Android model đang chiếm tỷ trọng người dùng đáng kể.
- Mỗi build giữ đúng compiler flags, startup profile/Baseline Profile khi có.
- Báo **P50/P95/P99**, số mẫu, thiết bị, thay đổi so baseline và độ lệch.
- `iterations=10` trong snippet không đủ thay yêu cầu **≥100 mẫu/gate** của fixture; cần thu lặp từ protocol đủ số mẫu và kiểm phân phối.

**Không dùng một flagship mới để chứng minh P95 startup trên mọi thiết bị Android**. Nếu kết quả không đủ mẫu, coi chưa có evidence.

## 21. Memory, nhiệt, pin và xử lý nền trên Android

Các kiểm tra quan trọng:

| Kiểm thử | Lỗi có thể phát hiện |
|---|---|
| Cuộn danh sách dài và ảnh lớn | Jank, bitmap cache quá lớn, OOM |
| Back/forward nhiều lần | Memory leak Activity/Composable/observer |
| Background rồi foreground | Dữ liệu cũ, duplicate collector, work restart |
| Chạy trên máy RAM thấp | Process eviction, state restore, startup |
| Offline + sync backlog | CPU/network burst, battery drain |
| GPS/camera/Bluetooth active | Quyền và energy consumption |
| Notification + WorkManager | Wakeup quá thường xuyên, task duplication |
| Long running navigation/FGS | Service types/permissions, OS restrictions |
| Device nóng/pin thấp | Thermal throttling, app responsiveness |

**Mục tiêu phải có workload và thiết bị so sánh**. “Pin giảm 5% sau 10 phút” không phải benchmark ổn định nếu không kiểm brightness, cellular signal, battery capacity, thiết bị, background apps và thermal state.

Android Studio Profiler, Perfetto/System Tracing và Power Profiler giúp tìm nguyên nhân. Các chỉ số Android vitals về battery/wakelocks cũng có định nghĩa theo nền tảng, không tự thay ngưỡng của sản phẩm.

## 22. iOS: XCTest unit và test những trạng thái sai

Giả sử domain model iOS cần từ chối revision cũ:

~~~swift
struct TicketState: Equatable {
    let ticketId: String
    let revision: Int
    let ownerMatchesSession: Bool
}

enum TicketUpdateDecision: Equatable {
    case apply
    case oldOrDuplicate
    case wrongTicket
    case unauthorized
    case reconcile
}

func evaluateTicketUpdate(
    current: TicketState,
    incoming: TicketState
) -> TicketUpdateDecision {
    guard current.ticketId == incoming.ticketId else {
        return .wrongTicket
    }
    guard incoming.ownerMatchesSession else {
        return .unauthorized
    }
    guard incoming.revision > current.revision else {
        return .oldOrDuplicate
    }
    guard incoming.revision == current.revision + 1 else {
        return .reconcile
    }
    return .apply
}
~~~

### XCTest

~~~swift
import XCTest

final class TicketStateTests: XCTestCase {
    func testOlderRevisionIsIgnored() {
        let current = TicketState(
            ticketId: "42",
            revision: 9,
            ownerMatchesSession: true
        )
        let old = TicketState(
            ticketId: "42",
            revision: 8,
            ownerMatchesSession: true
        )
        XCTAssertEqual(
            evaluateTicketUpdate(
                current: current,
                incoming: old
            ),
            .oldOrDuplicate
        )
    }

    func testForeignSessionIsRejected() {
        let current = TicketState(
            ticketId: "42",
            revision: 9,
            ownerMatchesSession: true
        )
        let foreign = TicketState(
            ticketId: "42",
            revision: 10,
            ownerMatchesSession: false
        )
        XCTAssertEqual(
            evaluateTicketUpdate(
                current: current,
                incoming: foreign
            ),
            .unauthorized
        )
    }
}
~~~

**Mã này chưa được biên dịch và chạy**. `ownerMatchesSession` là fixture do tầng auth đáng tin cậy chuẩn bị, không phải client authorization proof. Test cần kiểm backend trả 403 và UI không lộ cached data khi thực thi thật.

## 23. iOS XCUITest: startup và hành trình có nhãn accessibility

~~~swift
import XCTest

final class AppLaunchPerformanceTests: XCTestCase {
    func testColdLaunchPerformance() {
        measure(
            metrics: [XCTApplicationLaunchMetric()]
        ) {
            XCUIApplication().launch()
        }
    }
}
~~~

Ở một UI test khác, ta có thể dùng:

~~~swift
import XCTest

final class TicketNavigationUITests: XCTestCase {
    func testTicketListOpensDetail() {
        let app = XCUIApplication()
        app.launchArguments += ["-uiTesting", "-fixture", "tickets"]
        app.launch()

        let ticketButton = app.buttons[
            "ticket_42_open"
        ]
        XCTAssertTrue(
            ticketButton.waitForExistence(timeout: 10)
        )
        ticketButton.tap()

        XCTAssertTrue(
            app.staticTexts["ticket_42_heading"]
                .waitForExistence(timeout: 10)
        )
    }
}
~~~

**Điều kiện:** app thực phải triển khai accessibility identifiers tương ứng và một **test-only fixture mode** an toàn, không có trong production user entry. Không hardcode UI tree trôi nổi, không dùng `sleep()` để đoán network latency. `XCTApplicationLaunchMetric` cung cấp metric ở môi trường test, **không tự đồng nhất** với toàn bộ phân phối startup P95 production.

### Những lỗi XCUITest dễ bỏ sót

- iOS permission prompt từng xuất hiện ở lần đầu, còn sau lần thứ hai không.
- Keyboard/locale làm button bị che.
- Deep link tới account A nhưng app đang login B.
- App được OS terminate rồi user mở từ notification.
- Background fetch/push không gọi app khi bị OS hạn chế.

UI tests trên simulator hữu ích cho regression, nhưng **thiết bị thật vẫn cần cho hardware, push, pin/nhiệt và hiệu năng**.

## 24. iOS Instruments, Xcode Organizer và MetricKit

Nguồn bằng chứng:

- **Xcode Instruments:** Time Profiler, Allocations/Leaks, Network, Energy, Core Animation, signposts.
- **Xcode Organizer:** dữ liệu hiệu năng aggregate từ các bản đã phân phối, như launch times, responsiveness, memory, battery; có thể thông báo **“Insufficient usage data available”**.
- **Crash reports:** symbolication bằng đúng dSYM/build; điều tra app exception, termination do bộ nhớ (jetsam) và hangs riêng.
- **MetricKit:** thu metrics/diagnostics được hệ thống cung cấp theo contract, không hứa realtime mỗi thao tác.
- **TestFlight metrics:** sessions, crashes và feedback theo beta build, không là mọi phiên production.

Nguồn: [Apple — Analyzing performance of shipping apps](https://developer.apple.com/documentation/xcode/analyzing-the-performance-of-your-shipping-app), [Apple — Crash reports](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs), [Apple — Performance tests](https://developer.apple.com/documentation/xctest/performance-tests).

### Tiêu chí iOS

- P95 cold start trên device matrix thử nghiệm.
- Hangs/UI responsiveness không có regression P1.
- Memory peak và jetsam không vượt mức đã thống nhất trên thiết bị tier thấp.
- Background/foreground state restore không mất draft.
- App Store distribution entitlements đúng: push/camera/location capabilities, Info.plist usage strings.
- VoiceOver, Dynamic Type, Reduce Motion, landscape/split view trên thiết bị hỗ trợ.
- TestFlight crash feedback đã triage, không có open P0/P1.

**Không suy số crash TestFlight chia sessions bằng Apple App Analytics “crash rate” khi hai hệ thống có định nghĩa khác.**

## 25. TestFlight: beta distribution là một vòng evidence riêng

TestFlight cho phép triển khai build beta tới internal/external testers. Theo Apple App Store Connect Help:

- **Internal testers** có thể thuộc nhóm người được cấp quyền trên App Store Connect; **external testers** đi qua beta distribution/review phù hợp.
- TestFlight builds có thời hạn thử nghiệm **tối đa 90 ngày**.
- TestFlight quản lý status, sessions, crashes và feedback cho từng build.
- Beta testers có thể gửi screenshots, comments/crash feedback.
- Crash logs TestFlight giúp điều tra, nhưng không thay mọi hệ thống telemetry hoặc thử nghiệm bảo mật.

Nguồn: [Apple — TestFlight Overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/), [View build status and metrics](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-build-status-and-metrics).

### Vòng beta nên làm

1. Upload **đúng iOS RC build** đã qua static/unit/integration.
2. Test nội bộ trên iPhone đời cũ/mới và một số cấu hình accessibility.
3. Mời nhóm external testers phù hợp khi cần, xử lý review.
4. Nhận crash feedback có symbol, triage thành bug cụ thể.
5. Kiểm lại critical journeys trên bản beta, không chỉ launch.
6. Đối chiếu người tham gia: nếu chỉ testers là developers, cohort có thể lệch user thật.
7. Tạo RC mới sau fix và chạy lại gates; không dùng pass của bản cũ.

**Không coi “10 testers không gửi feedback” là bằng chứng không có lỗi**. Có thể họ không sử dụng luồng nguy cơ hoặc không biết gửi phản hồi.

## 26. Google Play testing tracks và pre-launch report

Google Play Console hỗ trợ internal/closed/open testing và pre-launch report với checks về **stability, performance, accessibility** theo coverage của thiết bị tự động. Một số bug chỉ xuất hiện khi login hoặc quyền chưa cấp, cần cung cấp test credentials an toàn/flow truy cập cho automation khi phù hợp.

Nguồn: [Play Console — Pre-launch report](https://support.google.com/googleplay/android-developer/answer/9842757), [Android — Accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing).

### Phân biệt các tầng evidence

| Evidence | Điều có thể chứng minh | Giới hạn |
|---|---|---|
| Unit/integration CI | State machine/network/DB contract | Không test OS notification/lifecycle toàn diện |
| Pre-launch report | Một số lỗi tự động trên những máy/luồng được crawl | Không bao phủ custom login/paid/offline path đầy đủ |
| Internal/closed testing | Người thử cụ thể hoàn tất luồng | Sample nhỏ và bias |
| Android vitals | Một số lỗi production theo users/devices | Có trễ và coverage cần đủ |
| Crash reporting SDK | Exception/stack trace trên phiên có thu thập | SDK/consent/OS limits khác vitals |
| Manual QA | Mức độ dùng thật và UX | Có thể thiếu repeatability |

**Báo cáo pre-launch xanh không làm `G-E2E` tự PASS**, vì chưa biết các ca critical offline migration/account switch đã được crawl hay chưa.

## 27. Device matrix cho Android và iOS

Một ma trận hợp lý phải theo **dữ liệu thị trường ứng dụng**, không chỉ máy phát triển đang có:

| Chiều | Android | iOS |
|---|---|---|
| OS | Min supported, target/current và một phiên bản cũ còn được hỗ trợ | Min deployment, current và một version cũ trong hỗ trợ |
| RAM/perf | Low, mid, high tier; OEM ảnh hưởng | iPhone đời cũ RAM thấp và đời mới |
| Màn hình | Phone nhỏ/lớn, tablet, foldable, font scale | iPhone nhỏ/lớn, iPad, Dynamic Type |
| Kết nối | Wi-Fi, 4G/5G, chậm, captive portal, offline | Wi-Fi, cellular, offline, network switching |
| Permission | Camera, notification, media, location | Camera, photos limited, notification/location |
| Lifecycle | Process death, Doze/App Standby, back stack | Terminated/background/suspended, scene restoration |
| Storage | Dung lượng thấp, disk full, file URI | iOS sandbox, disk low, data protection |
| Locale/zone | Tiếng Việt/Anh, timezone, 12/24h | Tiếng Việt/Anh, Dynamic Type, time format |

### Rủi ro riêng của hai nền tảng

- **Android:** fragmentation, OEM, notification channels, POST_NOTIFICATIONS, ANR, Activity recreation, back navigation, WorkManager restrictions.
- **iOS:** permission prompts, App Transport Security, UIKit/SwiftUI lifecycle, suspension, background task limits, safe area/Dynamic Island, App Review entitlements.
- **Chung:** session expiry, offline sync, server migration, file upload, notification routing, multi-account isolation.

Device matrix **không buộc mỗi test chạy trên mọi thiết bị**. Chọn test theo rủi ro: critical journeys trên các tier/OS bắt buộc; layout/a11y trên màn hình đại diện; performance trên tier cố định; exploratory bổ sung khi có telemetry regression.

## 28. Lifecycle và navigation phải có gate riêng

Trong mobile, vòng đời không do ứng dụng toàn quyền kiểm soát. Test ít nhất:

| Tình huống | Android | iOS | Expected |
|---|---|---|---|
| App từ foreground sang background | `onPause/onStop`, Activity recreation | `inactive/background` | Không mất draft |
| OS hủy process vì thiếu RAM | Restore từ SavedState/DB | Scene/state restore hoặc reload | Không tin in-memory state là bền vững |
| Rotation/split screen/font lớn | Compose/Activity state | SwiftUI/UIKit layout/scenes | Không gửi duplicate request |
| Deep link từ notification khi cold start | Intent/PendingIntent | Scene/Universal Link/notification delegate | Auth rồi route đúng |
| Session expired lúc đang upload | Refresh/re-auth flow | Refresh/re-auth flow | Không loop 401 vô hạn |
| App update giữa lúc offline outbox còn pending | Room/SQLite migration | Core Data/SQLite migration | Pending ops vẫn tồn tại |
| Logout A/login B ngay khi callback mạng đang về | Generation/ownership checks | Task cancellation/actor checks | Không rò data A sang B |

**Test phải xác định trạng thái nào cần durable**, trạng thái nào có thể khởi tạo lại. `ViewModel`/`@State` không thay DB cho offline edits; cũng không phải bằng chứng app giữ process sống khi background.

### Evidence cho vòng đời

- Test trên thiết bị thực hoặc emulator/simulator đủ điều kiện, ghi OS/version.
- App state trước/sau, saved draft IDs, server revision, outbox operations.
- Không dùng thao tác force-stop như tương đương chính xác với OS memory pressure: trên Android force-stop còn tác động tới background scheduling.
- Khi route sai account, đây là **security/data integrity gate**, không chỉ lỗi điều hướng P3.

## 29. Offline-first và mạng yếu: quy định thế nào là “thành công”?

Một đồng bộ không thành công chỉ khi server chưa ack, hoặc client chưa nhất quán theo **contract**. Không lấy việc tap button nhận spinner làm “success”.

Các ca cần có:

1. **Không có mạng:** thay đổi lưu local atomic transaction + outbox.
2. **Timeout sau server commit:** retry cùng idempotency key không tạo bản ghi trùng.
3. **401/403:** không gửi bằng session/token hết hạn hoặc sai account.
4. **409/412:** trình bày conflict, không âm thầm ghi đè dữ liệu mới.
5. **500/503/429:** retry exponential backoff, tôn trọng retry-after khi có.
6. **Process death** giữa local write và network: outbox không mất.
7. **Đổi Wi-Fi ↔ cellular:** không làm thao tác có side effect bị phát đôi.
8. **Download delta out of order:** cursor và dữ liệu cập nhật trong một transaction.
9. **Xóa/tombstone:** dữ liệu đã xóa không hồi sinh từ snapshot cũ.
10. **Đồng bộ thành công:** khi UI báo thành công, server đã xác nhận trạng thái và revision phù hợp.

### Định nghĩa rate mẫu

~~~text
SyncSuccessRate =
  số thao tác eligible được server ack đúng,
  có kết quả nhất quán và không duplicate
  /
  số thao tác eligible đã thực sự thử đồng bộ
~~~

**Phải công bố deadline:** ví dụ “được ack trong 5 phút sau khi kết nối phục hồi” khác “được ack cuối ngày”. Một thao tác đang offline chưa tới thời điểm retry **không** được tính như failed network attempt; tùy gate có thể là pending trong tập thời gian riêng.

### Instrumentation

~~~json
{
  "event": "offline_sync_outcome",
  "operationId": "op-42-note-1",
  "appBuild": "2.8.0-rc04",
  "platform": "ios",
  "outcome": "acknowledged_once",
  "durationMs": 980,
  "deviceTier": "mid",
  "ownerScope": "pseudonymous",
  "source": "backend_receipt"
}
~~~

Ví dụ **không chứa nội dung phiếu**. `source=backend_receipt` chỉ hợp lệ nếu backend thật sự đã ack. Không log raw auth token, ảnh, danh tính khách hàng hoặc payload chi tiết.

## 30. Migration, rollback và tương thích API: phải thử đường nâng cấp

Các thay đổi nguy hiểm nhất trước release:

- Thêm NOT NULL column cho local DB mà không backfill.
- Đổi format encryption/key hoặc chuyển UserDefaults/SharedPreferences.
- Thay đổi outbox operation payload mà backend cũ không hiểu.
- Thêm server field bắt buộc khiến app cũ crash.
- Xóa endpoint khi phần lớn người dùng vẫn đang ở app cũ.
- Đổi notification channel ID khiến user settings bị bỏ qua.
- Xóa cache sai account khi upgrade/logout hoặc lưu dữ liệu riêng tư ở storage không phù hợp.

**Server phải hỗ trợ đồng thời một số phiên bản client trong quá trình staged rollout**, vì Android/iOS và từng người dùng không cập nhật cùng lúc.

### Roll-forward hơn là rollback schema phá hủy

Khi backend schema migration đã ghi dữ liệu mới, việc rollback binary không chắc khôi phục được schema cũ. Nên thiết kế:

~~~text
Expand schema (backward compatible)
  → deploy server chấp nhận old/new clients
  → test RC app
  → rollout dần
  → đo adoption + errors
  → chỉ contract/remove legacy khi đủ điều kiện
~~~

Một `rollback plan` tốt gồm **feature flag kill switch**, giới hạn server-side, compatibility window và **hotfix forward** khi không thể quay lại schema. Không hứa “nếu lỗi chỉ cần upload lại bản AAB/IPA cũ” vì quy tắc versioning/review và local migration có thể ngăn.

## 31. Security và privacy: release gate phải cứng

Các nhóm kiểm thử theo OWASP MASVS/MASTG:

| Rủi ro | Negative test | Điều kiện đạt |
|---|---|---|
| Broken authorization | Account B mở ticket A qua deep link/API | Backend 403, không có cached leak |
| Token leakage | Crash logs, screenshot, push payload, logs | Không chứa bearer/PII nhạy cảm |
| Insecure storage | Keychain/Keystore và backup/cloud restore | Secrets được bảo vệ/không sao lưu trái policy |
| Network MITM | HTTPS/TLS và endpoint config | Không bypass cert validation ở release |
| Account switch | A logout, B login, callbacks A đến muộn | Không render/ghi data A dưới B |
| Replay/idempotency | Gửi lại thanh toán/sync operation | Không tạo grant/side effect trùng |
| Unauthorized permissions | Camera/location/media khi user từ chối | Không truy cập quá phạm vi, fallback |
| Privacy disclosure | Data safety/App Privacy thực tế | Không khai báo thiếu hoặc trái consent |

**“0 finding high severity” chỉ đạt nếu có security review và coverage đã định nghĩa.** Không chạy scan mà bảng trống không đồng nghĩa app an toàn.

### Supply chain gate

- Dependency audit, lockfile, chữ ký artifact.
- Secret scanning và build logs không lộ key.
- SDK analytics/advertising/notification cập nhật cần review data collection.
- Mã native/third-party SDK không bypass sandbox và TLS.
- Backend endpoints được kiểm access cả khi app đã bị sửa đổi.

App không được dùng **client-side flag** để bảo vệ tài nguyên server; backend mới là nơi ủy quyền.

## 32. Permissions và chính sách cửa hàng

Thay đổi quyền hoặc mục đích sử dụng dữ liệu có thể làm build bị review/reject dù UI test xanh.

### Android

- `POST_NOTIFICATIONS` Android 13+, permission camera/location/media theo phiên bản.
- Foreground service types, background location, photo picker, exact alarm theo use case.
- Play Data safety, app content/declarations, target API requirements tại thời điểm phát hành.
- Không dùng notification channel mới để vượt setting người dùng đã tắt.
- Android 8+ channels, OS restrictions và OEM-specific behavior trong device matrix.

### iOS

- Info.plist purpose strings cho camera/microphone/location/photos.
- App Tracking Transparency nếu app có tracking theo định nghĩa Apple.
- App privacy details/privacy manifests/required reason API declarations khi có SDK/API áp dụng.
- APNs capabilities, associated domains/Universal Links, Keychain access groups.
- Chấp hành App Review Guidelines về payments, privacy, account deletion nếu app thuộc diện yêu cầu.

**Không hardcode “permission nào luôn cần” cho mọi app.** Tạo checklist từ chức năng/capability build thực, đối chiếu rules hiện tại của Apple/Google và storefront. Thiếu purpose string khi gọi API nhạy cảm có thể gây crash/rejection dù code business đúng.

## 33. Thanh toán và thuê bao: critical path nếu tính năng có bán hàng

Nếu ứng dụng có In-App Purchases, các gate bổ sung:

- Apple StoreKit 2 chỉ grant từ verified transaction, backend owner đúng account.
- Google Play Billing `PURCHASED` vs `PENDING`, acknowledge/consume idempotent.
- Subscription **cancel nhưng chưa hết hạn** không bị khóa sớm.
- Refund/revoke/expiry làm backend cập nhật entitlement đúng.
- Restore sau cài lại/đổi máy tìm lại quyền hợp lệ mà không tạo purchase mới.
- App account A khác store account X/Y không làm giao dịch bị chiếm quyền.
- Payment test dùng Sandbox/Play license testers, không tạo hóa đơn thật ngẫu nhiên.
- Hỗ trợ/accessibility ở màn hình lỗi thanh toán.

**Nếu bản RC không có mua hàng**, có thể ghi `NOT APPLICABLE` với lý do, không tự đánh dấu PASS cho một tính năng không tồn tại. Nếu đã có thanh toán, lỗi cấp quyền trái phép hoặc trừ tiền kép thường là P0/P1.

## 34. Notifications, background jobs và hệ thống bên ngoài

| Nhóm | Case quan trọng | Điều không nên suy |
|---|---|---|
| Push provider | APNs/FCM accepted | Người dùng đã thấy banner |
| Notification permission | User từ chối | Backend assignment đã fail |
| Background sync | OS trì hoãn WorkManager/BGTask | App scheduler chắc lỗi |
| Deep link | Tap notification khi session expired | Đã xem được đúng nội dung |
| Local notification | App gọi API đăng thành công | Banner luôn xuất hiện |
| Location | GPS unavailable/denied | Có thể dùng vị trí cũ làm hiện tại |
| Camera/media | Permission limited/cancelled | Có thể đọc toàn thư viện |
| Share sheet/file picker | User hủy | App nên crash |
| Orientation/foldables | Kích thước vùng thay đổi | Chỉ có một layout cố định |

Đặc biệt, **background execution có giới hạn OS**. Release gate nên kiểm app xử lý đúng khi OS không gọi task đúng giờ, thay vì yêu cầu OS đảm bảo một API không hứa.

## 35. Tính “khả dụng” của luồng nghiệp vụ phải xét kết quả backend

Một UI E2E “bấm nút Submit rồi màn hình chuyển xanh” có thể bỏ sót:

- Server đã trả 500 nhưng app vẫn show success.
- Request gửi hai lần do race.
- DB local báo hoàn tất trong khi outbox còn pending.
- Phiếu được tạo dưới account khác.
- Data snapshot cũ ghi đè server revision mới.
- Người dùng vào đúng màn hình nhưng xem dữ liệu không đúng owner.

**Khi ghi critical path PASS, yêu cầu cả UI outcome và backend/domain receipt**, hoặc dùng test contract xác minh hệ quả của thao tác. Nếu chỉ có screenshot, ghi “UI transition observed” thay vì “business transaction succeeded”.

### Anti-flaky contract

- Eventual consistency cần timeout theo domain, không sleep cố định.
- Fake clock để test expiry/TTL và debounce.
- Idempotency keys để đảm bảo retry không tạo side effect.
- Test tags/accessibility identifiers thay tọa độ click tuyệt đối.
- Isolation test user/DB giữa các case.
- Quarantine flaky test có bug ID, owner và deadline; critical test bị quarantine phải có **thay thế evidence** hoặc giữ block.

## 36. Accessibility gate phải bao phủ đường đi thật

Tự động quét accessibility là tốt nhưng chưa đủ. Android có **Compose UI Check**, **Accessibility Scanner** và pre-launch accessibility report; Apple có Accessibility Inspector và VoiceOver.

Test ít nhất:

- TalkBack/VoiceOver có thể login, mở phiếu, sửa, lưu offline, gửi lại sau lỗi.
- Focus order, label/hint/error context hợp lý.
- Touch targets phù hợp với khuyến nghị nền tảng; nút nhỏ không chỉ "được nhấn trên máy developer".
- Contrast/hiển thị lỗi không chỉ bằng màu.
- Font scale/Dynamic Type lớn mà không cắt nút quan trọng.
- Reduce Motion/animation không cản tương tác.
- Switch Control/keyboard khi nhóm user có nhu cầu.
- Locale tiếng Việt/Anh không làm accessibility label khó hiểu.

**Gate hợp lý:** **0 lỗi P0/P1 cản critical user journey**; các vấn đề P2 có owner và fix plan được review. Không gắn nhãn mọi a11y issue là “cosmetic” chỉ vì một người dùng dùng ngón tay có thể thao tác.

Nguồn: [Android accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing), [Apple Accessibility](https://developer.apple.com/accessibility/).

## 37. Performance gate: P95 cần cùng phương pháp đo

**P95** là giá trị mà khoảng 95% mẫu đo **không vượt quá** trong tập được sắp xếp, theo phương pháp percentile đã công bố. Không lấy 95% của trung bình hoặc `avg * 1.95`.

### Ví dụ

~~~text
100 phép đo cold startup của một build trên thiết bị tham chiếu
với điều kiện cố định.

P50 = 1,45 giây
P95 = 2,35 giây
P99 = 3,10 giây

Gate giả định: P95 <= 2,50 giây.
→ P95 PASS, dù P99 cần theo dõi nếu gây tác động.
~~~

**Có thể đặt P99 riêng** nếu tail latency làm người dùng bỏ cuộc. Nếu người dùng thuộc tier low-end có P95 4 giây nhưng tổng công ty 2 giây, cần xem gate per-device tier thay vì chỉ trung bình tổng.

### Đo battery/thermal

Định nghĩa workload giống nhau: 15 phút cuộn danh sách + ảnh, hoặc 30 phút offline sync có 50 operations; brightness, network, thermal conditions, OS và background activity được kiểm soát. So mức pin **tương đối với baseline** và traces, không chỉ một lần % pin giảm.

### CI performance regression

Có thể fail khi P95 vượt absolute threshold **hoặc** regression vượt mức tương đối so bản đang phát hành. Ví dụ RC mới 2,3 giây vs bản cũ 1,5 giây vẫn dưới ngưỡng 2,5 nhưng +53% là tín hiệu nghiêm trọng đáng điều tra. Threshold regression phải phê duyệt **trước** khi đo, không đổi tùy kết quả.

## 38. Instrumentation và bảo vệ sample denominator

Một event metrics tối thiểu:

~~~json
{
  "eventName": "ticket_sync_result",
  "build": "2.8.0-rc04",
  "platform": "android",
  "osVersion": "35",
  "deviceTier": "mid",
  "operationId": "op-42-1",
  "eligible": true,
  "attempted": true,
  "acknowledgedOnce": true,
  "elapsedMs": 850,
  "measuredAt": "2026-12-15T02:00:00Z",
  "environment": "preprod"
}
~~~

- `operationId` dedup retries để một logical operation không được tính 3 lần.
- Nếu dashboard đếm attempts chứ không phải logical operation, ghi rõ và chọn mẫu số nhất quán.
- Ghi build ID/OS/device tier ngay trong event, tránh gộp nhiều bản.
- Tách staging/test data với production và privacy consent.
- Không log nội dung phiếu, access token, tài khoản thật hoặc ảnh khách hàng.
- Events đến muộn: dùng event-time/ingest-time và cửa sổ chốt báo cáo.
- Analytics SDK có thể bị opt-out, offline ingest hoặc sampling; missing events không tự là failed ops.

**Một tỷ lệ có mẫu số chính xác nhưng không đại diện cohort vẫn có thể dẫn đến quyết định sai.**

## 39. Công thức các metric phải được công bố

| Metric | Công thức đúng theo mục đích | Dễ nhầm |
|---|---|---|
| Crash-free sessions | `(sessions - sessions_with_at_least_one_crash) / sessions` | Crash events / sessions không cùng nghĩa |
| Crash event rate | `number_of_crash_events / sessions` | Có thể >100% nếu nhiều crash/phiên |
| User-perceived ANR rate (vitals) | `DAU impacted by user-perceived ANR / measured DAU` | Dùng app sessions làm mẫu số |
| Sync success | `logical operations acknowledged once / eligible attempted operations` | Tính retries thành nhiều successful ops |
| Critical test coverage | `executed critical cases / planned critical cases` | Pass rate trên chỉ executed |
| Critical pass rate (planned) | `passed critical cases / planned critical cases` | Loại NOT RUN khỏi mẫu số rồi gọi 100% |
| Test pass rate (executed) | `passed / executed` | Không đồng nghĩa complete coverage |
| P95 startup | 95th percentile của distribution | Trung bình startup |
| Migration coverage | `passed required migrations / listed required migrations` | Chỉ test clean install |
| Auth route success | `authorized routes completed / eligible route attempts` | Đếm unauthorized 403 là lỗi nếu đúng policy |
| Crash-free users | `users without crash / observed users` | Không đồng nhất crash-free sessions |
| App launch success | `successful launches / eligible launch attempts` | Exclude app fatal crash |

**Bắt buộc ghi nguồn và quy tắc loại trừ.** Ví dụ `sync_success=99%` có thể không dùng được nếu 40% operations bị skip vì offline và không nằm trong denominator theo định nghĩa.

## 40. Số mẫu nhỏ: 0 lỗi không phải chứng cứ 100% ổn định

Giả sử kiểm 100 phiên và không có crash. Với mô hình Bernoulli độc lập đơn giản, một xấp xỉ khoảng trên 95% cho tỷ lệ lỗi khi 0 events là **3/n** (“rule of three”).

~~~text
0 crash trong 100 sessions:
  upper risk bound gần 3/100 = 3%.

0 crash trong 1.000 sessions:
  upper risk bound gần 3/1000 = 0,3%.

0 crash trong 2.000 sessions:
  upper risk bound gần 3/2000 = 0,15%.
~~~

**Đây là xấp xỉ thống kê, không phải ngưỡng store**. Trong thực tế sessions trên cùng thiết bị/user **không độc lập**, mẫu beta có selection bias và crash telemetry không hoàn hảo. Cần xem sample diversity, confidence/credible intervals, historical baseline và trọng số device cohorts.

### “Không có dữ liệu” khác “0 lỗi”

- Dashboard trống vì chưa có phiên nào: **no evidence**.
- Có 5 phiên, 0 crash: evidence rất yếu.
- Có 4.000 phiên đại diện, 6 phiên crash: evidence đủ theo **quy tắc mẫu của bài**, vẫn phải xem crash clusters P0/P1.
- Dù 99,9% crash-free, một lỗi cross-account leak vẫn là blocker vì metric tổng không bắt được rủi ro đó.

## 41. Release scorecard cần cho phép kiểm toán

Một scorecard chuẩn:

| Cột | Ví dụ |
|---|---|
| Gate ID + version | `G-SYNC v2` |
| Severity | HARD/BLOCK hoặc WARNING |
| Platform/build | Android 2.8.0 (2809), iOS 2.8.0 (408) |
| Target/cohort | ≥99% / 500 ops, Android mid-tier |
| Actual | 497/500 = 99,4% |
| Evidence | `test-run-sync-rc04-android`, timestamp |
| Status | PASS |
| Owner | Android Lead |
| Exceptions/waivers | None |
| Retry/next action | Revalidate during 10% canary |
| Approval | QA Lead + Product/Release owner |

**Không ghi mỗi chữ “PASS” mà không biết nguồn.** Nếu số liệu tính lại khác, người review phải truy được dữ liệu gốc (đã khử PII), bộ lọc, logic tính, người ký và thời điểm chốt.

### Bảo mật scorecard

User IDs, crash stacks có PII, token và ảnh màn hình nội bộ được đặt ở hệ thống evidence bảo vệ quyền truy cập. Scorecard chỉ nên chứa ref/ID an toàn, không dán toàn bộ log vào tài liệu mở rộng.

## 42. Quy tắc ra quyết định Go/No-Go

Một biểu thức trực quan:

~~~text
GO(platform, build) nếu:
  tất cả required hard gates = PASS
  và mọi gate bắt buộc đủ sample/evidence
  và không còn open P0/P1
  và backend compatibility = PASS
  và on-call/kill-switch/rollout plan = READY

NO-GO nếu:
  bất kỳ hard gate = BLOCK
  hoặc hard gate = INSUFFICIENT_EVIDENCE
  hoặc artifact build không khớp evidence.
~~~

Đây là **giả mã quy tắc**, không phải lệnh chạy. Release decision cần ghi rõ **từng nền tảng**. Nếu cả hai app bắt buộc ra đồng thời vì backend migration chỉ hỗ trợ khi đồng bộ, No-Go cho một bên có thể kéo theo No-Go chung; nếu backend backward compatible và business cho phép, có thể rollout Android trước.

### Vai trò

- **QA Lead:** xác nhận test coverage/evidence và bug severity.
- **Android/iOS Lead:** chịu trách nhiệm platform gates, signing/build, native constraints.
- **Backend Lead:** API compatibility, migrations, entitlement/data integrity.
- **Security/Privacy owner:** chặn leaks/policy gaps.
- **Product owner:** đánh giá tác động business, waiver non-critical.
- **Release manager/on-call:** rollout schedule, monitoring, stop/go.
- **Người phê duyệt cuối:** được chỉ định theo quy trình tổ chức, không tự gán từ một dashboard.

## 43. Phát hành theo đợt trên Android và iOS

### Google Play staged rollout

Google Play staged rollout cho **bản cập nhật** có thể chọn tỷ lệ user được tiếp cận, sau đó tăng hoặc **halt**. Người dùng đã nhận bản mới **không tự quay về bản trước** khi bạn halt.

~~~text
Android release candidate đạt mọi hard gates G-SEC..G-OPS.
→ đưa lên production 5% (ví dụ policy nội bộ)
→ theo dõi 2 giờ và 24 giờ các metrics phù hợp
→ tăng 10% rồi 25% ... nếu gates tiếp tục PASS
→ nếu vượt trigger: halt + disable risky feature +
  chuẩn bị hotfix (versionCode mới) khi cần.
~~~

**5%/10%/25% ở đây là chiến lược giả định**, không phải lịch bắt buộc Play. Google Play không cho staged rollout cho **lần công bố ứng dụng đầu tiên** theo hướng dẫn hiện hành; cần kiểm điều kiện track/release.

Nguồn: [Google Play — Staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149).

### Apple App Store phased release

Theo App Store Connect Help hiện hành, **phased release cho version update** phân phối các cập nhật tự động theo **7 ngày**:

| Ngày | Người dùng eligible có automatic updates |
|---|---:|
| 1 | 1% |
| 2 | 2% |
| 3 | 5% |
| 4 | 10% |
| 5 | 20% |
| 6 | 50% |
| 7 | 100% |

Apple cho phép **pause** phased release theo giới hạn thời gian được tài liệu hóa (tổng đến 30 ngày), nhưng **người dùng vẫn có thể tải cập nhật thủ công** ở bất kỳ thời điểm nào. Vì vậy **1% phased release không nghĩa 99% tuyệt đối chưa thể chạy bản mới**, và pause không tự gỡ binary đã cài.

Nguồn: [Apple — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases).

### Không nhầm store rollout và feature rollout

Có thể phát hành binary với tính năng mới **tắt bằng remote config** để giảm blast radius, nhưng config phải được bảo mật và **server-compatible**. Feature flag không nên tự bypass security/authorization hoặc lặng lẽ làm mất khả năng truy cập dữ liệu người dùng.

## 44. Canary monitoring và stop triggers

Khi RC đã Go và một phần user nhận bản:

- So với baseline theo **platform/version/model/OS/region/network**, không chỉ số tổng.
- Xem crash/ANR/hang, launch errors, offline sync, API 4xx/5xx, auth failures, support tickets, review trends và app uninstall nếu có.
- Theo dõi **số mẫu và độ trễ telemetry**; chưa đủ mẫu thì giữ rollout thay vì tự tăng.
- Cảnh báo P0/P1 security/data integrity phải kích hoạt ngay cả khi user count nhỏ.
- Phân biệt **backend incident chung** và **regression chỉ ở bản mobile mới**.
- Có on-call, contact, runbook, feature kill switch và người quyết định.

### Stop trigger giả định

~~~text
IMMEDIATE HALT nếu:
  - Có confirmed cross-account data leak, unauthorized purchase,
    corruption/loss of user draft, hoặc P0/P1 nghiêm trọng.

HOLD/INVESTIGATE nếu:
  - Crash-free sessions xuống dưới mục tiêu
    trên cohort đủ mẫu và cùng định nghĩa.
  - Android user-perceived ANR tăng mạnh trên device model.
  - Sync-success < 99% hoặc startup P95 > 2,5s
    theo gate đã phê duyệt và mẫu đủ.

DO NOT EXPAND nếu:
  - Không có dữ liệu telemetry đủ mạnh,
    dù dashboard không báo lỗi.
~~~

**Rollout safeguard có thể chặt hơn pre-release**, vì đây là user thật. Mọi stop trigger phải ghi rõ metric window, baseline/absolute threshold, minimum sample, owner và phản ứng.

## 45. Rollback, roll-forward và ghi nhận incident

| Sự cố | Hành động ngay | Phần không thể tự đảo |
|---|---|---|
| Android rollout crash trên model X | Halt rollout, flag off, hotfix | Máy đã cài bản mới không tự downgrade |
| iOS phased release crash | Pause phased release, kill switch, submit hotfix | User đã tải/cài vẫn chạy bản lỗi |
| Backend API gây lỗi cả hai nền tảng | Rollback server/config nếu tương thích | Dữ liệu đã migrate có thể không revert |
| DB migration làm hỏng local drafts | Ngăn rollout, khắc phục data, forensic/recovery | Không dùng destructive downgrade tự động |
| Leak token/PII | Revoke secrets, bảo vệ endpoint, incident procedure | Dữ liệu đã bị lộ không tự xóa ở mọi nơi |
| Subscription entitlement sai | Fix backend ledger, reconcile store proof | Không trừ/cộng tiền khách qua hack client |
| Notification chỉ chậm/không có banner | Kiểm permission/provider/OS | Không thể bảo đảm OS display bằng re-send liên tục |

**Đường quay lui phải được diễn tập trước release**, gồm trường hợp **không thể quay lại binary** do App Store/Play policy, versionCode/build number hoặc schema changes. Trong những trường hợp đó, thường dùng **roll-forward hotfix + feature flag + server compatibility**.

### Báo cáo hậu sự cố

~~~text
Incident ID:
Affected build(s):
First detected time:
Detection source:
Impacted platforms / OS / devices:
User impact and severity:
Evidence:
Root cause confirmed / unknown:
Immediate mitigation:
Long-term prevention:
New or updated release gate:
Owner and follow-up date:
~~~

Hậu kiểm tốt biến sự cố thành **một tiêu chí chất lượng có thể đo hoặc test trong lần sau**, không chỉ thêm chữ “cẩn thận hơn” vào checklist.

## 46. Ma trận 80 ca kiểm thử trước phát hành

Danh sách này là **kế hoạch kiểm thử**, không phải kết quả đã chạy. Mọi ca mặc định **NOT RUN** cho tới khi có evidence với build/device/API phù hợp. Khi lựa chọn critical suite cho một ứng dụng, phải liệt kê **ID và số case chính xác**, không nói mơ hồ “đã test gần hết”.

| ID | Nhóm/điều kiện | Kỳ vọng |
|---|---|---|
| TQ-01 | Source commit và RC manifest cố định | Test gắn đúng bản build/commit |
| TQ-02 | Android signing/release variant | Không dùng debug build thay evidence release |
| TQ-03 | iOS distribution entitlements | Push/camera/associated domains đúng |
| TQ-04 | Android/iOS compile warnings nghiêm trọng | Review và phân hạng, không bỏ qua |
| TQ-05 | Dependency lock và SBOM | Không có critical vulnerable dependency chưa xử lý |
| TQ-06 | Secret scanner repo/build logs | Không lộ tokens/keystore/credentials |
| TQ-07 | Unit tests Android/iOS | Required tests PASS |
| TQ-08 | API contract với backend v3.21 | Compatible old/new clients |
| TQ-09 | Build reproducibility/signature | Release manifest đối chiếu đúng |
| TQ-10 | Crash symbols/mapping/dSYM | Stack trace symbolication khả thi |
| TQ-11 | Feature flags khi test | Snapshot config được lưu |
| TQ-12 | Dữ liệu test và account isolation | Case không ảnh hưởng nhau |
| TQ-13 | Fresh install Android | Onboarding/login hoạt động |
| TQ-14 | Fresh install iOS | Onboarding/login hoạt động |
| TQ-15 | Upgrade local schema v17→v18 | Draft/outbox vẫn chính xác |
| TQ-16 | Migration schema clean DB | Không crash hoặc mất dữ liệu |
| TQ-17 | Migration tombstone/delete | Không resurrect item cũ |
| TQ-18 | Migration account A rồi switch B | Không lộ cache A |
| TQ-19 | Android offline edit + process kill | Local transaction/outbox bền vững |
| TQ-20 | iOS offline edit + process kill | Draft bền vững và sync sau restart |
| TQ-21 | Sync timeout sau backend commit | Retry cùng idempotency key, không duplicate |
| TQ-22 | Server revision conflict 409/412 | Không ghi đè dữ liệu mới hơn |
| TQ-23 | Delete tombstone + full resync | Không hồi sinh bản đã xóa |
| TQ-24 | Account A logout, B login | Không dùng data/token A ở B |
| TQ-25 | Session expired 401 trên background sync | Login/refresh hợp lệ, không loop |
| TQ-26 | Deep link cold start sau auth expiry | Chỉ mở content sau auth đúng |
| TQ-27 | Unauthorized ticket ID 403 | Không xem cached private data |
| TQ-28 | Bấm Submit hai lần | Server chỉ commit một operation |
| TQ-29 | Token refresh race | Không dùng access token cũ khi logout |
| TQ-30 | Backend API 429/503 | Retry/backoff đúng policy |
| TQ-31 | Backend PII redaction | Log/analytics không chứa nội dung riêng |
| TQ-32 | Local secure storage | Keychain/Keystore và backup policy đúng |
| TQ-33 | HTTPS/TLS test | Không disable certificate validation |
| TQ-34 | Security review P0/P1 | Zero unresolved high-impact findings |
| TQ-35 | Android API33+ POST_NOTIFICATIONS denied | Không crash, in-app fallback |
| TQ-36 | Android channel IMPORTANCE_NONE | Không spam/bypass user settings |
| TQ-37 | Android background FCM legacy notification | Không mong onMessageReceived luôn chạy |
| TQ-38 | Android foreground/background restore | Không duplicate observers |
| TQ-39 | Android Activity recreation/rotation | Form/draft đúng |
| TQ-40 | Android Doze/WorkManager delay | Không hứa sync tức thì |
| TQ-41 | Android low-RAM process death | State đúng sau restart |
| TQ-42 | Android foldable/tablet layout | Không cắt CTA/semantics |
| TQ-43 | Android Back/back stack | Điều hướng đúng, không mất draft |
| TQ-44 | Android pre-launch report triage | Findings được xét từng case |
| TQ-45 | Android crash/ANR device tiers | Không có P1 cluster trên model supported |
| TQ-46 | Android installed update từ Play track | Install/open/deeplink hoạt động |
| TQ-47 | iOS request camera permission denied | Fallback và purpose string đúng |
| TQ-48 | iOS photo limited access | Không tự đòi full library |
| TQ-49 | iOS foreground→background→suspended | Không mất draft |
| TQ-50 | iOS terminated rồi mở từ notification | Auth + route đúng |
| TQ-51 | iOS SwiftUI state restoration | Không double submit |
| TQ-52 | iOS Safe Area/Dynamic Type | CTA không bị che |
| TQ-53 | iOS VoiceOver critical task | Đọc đúng label, focus, error |
| TQ-54 | iOS TestFlight build status/feedback | Logs gắn đúng build |
| TQ-55 | iOS App Privacy declarations | Khớp SDK/data thực |
| TQ-56 | iOS App Transport Security | Không thêm exception vô lý |
| TQ-57 | iOS push/Universal Link entitlement | Cold start và callback đúng |
| TQ-58 | iOS low-memory termination/jetsam | Recover state hoặc hiển thị fallback |
| TQ-59 | Android cold startup trên low/mid/high tiers | P95 trong ngưỡng từng tier |
| TQ-60 | iOS cold startup trên iPhone tier phù hợp | P95 trong ngưỡng |
| TQ-61 | Frame pacing/scroll 200 items | Không có regression jank đáng kể |
| TQ-62 | Photo upload memory peak | Không OOM/jetsam hoặc leak |
| TQ-63 | Battery/background sync workload | Không tăng wakeups bất thường |
| TQ-64 | Network 3G throttled/high latency | UI không block, retries đúng |
| TQ-65 | No network + captive portal | UI phân biệt timeout, offline |
| TQ-66 | Android TalkBack form/submit | Task hoàn tất bằng screen reader |
| TQ-67 | iOS VoiceOver login/offline flow | Task hoàn tất bằng screen reader |
| TQ-68 | Font scale/contrast/color blind modes | Nội dung/nút/lỗi tiếp cận được |
| TQ-69 | Crash-free sessions metric | Numerator/denominator đúng |
| TQ-70 | Android vitals ANR per DAU | Không đổi sang sessions |
| TQ-71 | Telemetry missing/small sample | Gate INSUFFICIENT, không PASS |
| TQ-72 | P95 startup vs P50/average | Tính trên sample nhất quán |
| TQ-73 | Critical cases có 1 NOT RUN | G-E2E không PASS dù executed pass rate cao |
| TQ-74 | P0/P1 unresolved | G-BUG BLOCK |
| TQ-75 | Android staged rollout halt | Dừng mở rộng, không kỳ vọng downgrade |
| TQ-76 | iOS phased release pause | Chặn automatic expansion, manual install vẫn có |
| TQ-77 | Feature flag kill switch | Có khả năng tắt rủi ro đúng scope |
| TQ-78 | Backend backward compatibility | Old iOS + new Android cùng hoạt động |
| TQ-79 | On-call alert và incident ownership | Có người nhận và runbook |
| TQ-80 | Store/distribution approval/evidence | Không release khi thiếu policy/artifact check |

### Cách sử dụng ma trận

- **Không có một “80/80 PASS” giả định.** Muốn được tính PASS, case phải có test run và evidence cụ thể.
- Chọn critical suite từ risk assessment, ví dụ **48 test cases** trong fixture tiếp theo; ghi IDs ở test management.
- Trên Android/iOS có các case **không áp dụng** (ví dụ ANR Android với iOS), đánh `NOT APPLICABLE` có lý do, **không** làm tăng tử số PASS.
- Dùng `BLOCKED` khi test không chạy được do môi trường; hard gate vẫn chưa đạt.
- Lỗi P0/P1 có thể xuất hiện ngoài 48 critical cases (security review, exploratory); G-BUG/G-SEC vẫn phải chặn.
- Các case platform-specific nên chạy trên OS/device thích hợp, không gán iOS result từ Android.

## 47. Bài thực hành: chốt release BảoTrìGo 2.8.0

### 47.1. Các giả định bắt buộc

Đề sau là **dữ liệu giả định học tập**, không phải số liệu thật của Google Play/TestFlight. Mọi dữ kiện cần giải đều có trong bài; **không thêm lỗi/phiên/test không được liệt kê**.

- **Ngày chốt:** 15/12/2026, múi giờ UTC+7.
- **Android RC-04:** version `2.8.0`, `versionCode=2809`, artifact `aab-rc04`, backend API v3.21.
- **iOS RC-04:** version `2.8.0`, `buildNumber=408`, artifact `ipa-rc04`, cùng backend API v3.21.
- **Backend compatibility:** server v3.21 đã thử tương thích các ứng dụng 2.7.x và 2.8.0 trên hai nền tảng. Có thể phát hành Android trước iOS **nếu** mọi Android gates đạt.
- **Release policy:** đúng `G-SEC`, `G-BUG`, `G-E2E`, `G-MIG`, `G-CRASH`, `G-ANR-A` (chỉ Android), `G-START`, `G-SYNC`, `G-A11Y`, `G-REL`, `G-OPS` tại mục 8; đây đều là **hard gates** trong fixture. Với G-E2E, **mọi 48 cases phải PASS trên mỗi OS**, không phải chỉ 100% những case đã thực thi.
- **P0/P1:** bất kỳ issue còn mở ở một platform làm G-BUG platform đó BLOCK.
- **Telemetry:** các counts trong bảng là **đã dedup**, cùng một cửa sổ đo **48 giờ**, cùng build/OS ở phạm vi test tương ứng. Source được giả định đã đủ khả năng đo cho fixture; khi dùng sản phẩm thật phải xác minh SDK coverage, consent, confidence và device mix. `crashed sessions` là số phiên có ≥1 crash, không phải số crash events. `Android impacted DAU` là số device-users/day có user-perceived ANR theo định nghĩa của phép đo trong fixture, **không tự tuyên đây là official Play Console vitals thực tế**.
- **Sync:** thao tác eligible đã bắt đầu và có deadline **5 phút kể từ khi mạng trở lại**. Những thao tác chưa ack đúng deadline được tính không thành công trong cửa sổ rate, **nhưng local outbox vẫn còn và chưa mất draft**. Không suy dữ liệu đã mất từ rate này.
- **Performance:** P95 cold startup do phép đo có protocol cố định trên các device tiers đã chọn; sample count mỗi OS là số đo đủ điều kiện.
- **Các gate không có số trong bảng** (`G-SEC`, `G-MIG`, `G-A11Y`, `G-REL`, `G-OPS`) được đánh theo các evidence được mô tả; không có unknown riêng ngoài ca iOS `NOT RUN` đã nêu.
- **Tình huống business:** phiên bản này **không có in-app purchases**; các test payment ở phần tổng quát là `NOT APPLICABLE` cho fixture này.
- **Rollout:** nếu Android có GO, kế hoạch nội bộ là **5% staged rollout đầu tiên**, sau đó mở rộng theo production guards. iOS vẫn không tự động phát hành theo Android. Nếu một quyết định business khác đòi hai OS đồng thời thì **toàn release phải chờ iOS**.

### 47.2. Quality gate policy cố định

| Gate | Target bắt buộc |
|---|---|
| G-SEC | 0 P0/P1 security/privacy findings |
| G-BUG | 0 P0/P1 bugs còn mở |
| G-E2E | 48/48 critical tests PASS / platform |
| G-MIG | 4/4 migration tests PASS / platform |
| G-CRASH | Crash-free sessions ≥99,70%, n≥2.000 / platform |
| G-ANR-A | Android user-perceived ANR ≤0,20%, n≥1.000 DAU |
| G-START | P95 cold start ≤2,50 giây, n≥100 / platform |
| G-SYNC | Offline sync success ≥99,0%, n≥300 / platform |
| G-A11Y | 0 P0/P1 blocking accessible journeys |
| G-REL | Signing/privacy metadata/API compatibility PASS |
| G-OPS | Monitoring, stop/feature flag, on-call ready |

### 47.3. Dữ liệu từ RC-04

| Bằng chứng | Android RC-04 | iOS RC-04 |
|---|---:|---:|
| Critical tests **được lên kế hoạch** | 48 | 48 |
| Critical tests PASS | 48 | 46 |
| Critical tests FAIL | 0 | 1 |
| Critical tests **NOT RUN** | 0 | 1 |
| Migration tests PASS / required | 4/4 | 4/4 |
| Open P0 issues | 0 | 0 |
| Open P1 issues | 0 | **1** |
| Security/privacy P0/P1 findings | 0 | 0 |
| Sessions có telemetry | 4.000 | 3.000 |
| Sessions gặp ít nhất 1 crash | 6 | 6 |
| Android DAU có đo ANR | 2.000 | N/A |
| Android DAU bị user-perceived ANR | 2 | N/A |
| Cold startup sample size | 120 | 120 |
| Cold startup P95 | 2,30 giây | **2,70 giây** |
| Eligible sync operations | 500 | 500 |
| Sync operations ack đúng 5 phút | 497 | **480** |
| A11y P0/P1 findings | 0 | 0 |
| G-REL distribution/privacy/API compatibility | PASS | PASS |
| G-OPS monitoring/halt/on-call ready | PASS | PASS |

### 47.4. Hai thiếu sót iOS được chỉ rõ

- **Critical case `CRIT-IOS-OFFLINE-17` FAIL:** iOS khi offline rồi retry sau timeout có thể gửi trùng thao tác “Hoàn tất phiếu” do idempotency key không được tái sử dụng đúng; backend đã ghi nhận duplicate side effect. Bug `BUG-IOS-427` đang **P1 OPEN**, chưa có bản vá và chưa retest.
- **Critical case `CRIT-IOS-AUTH-12` NOT RUN:** tình huống mở deep link từ notification khi session hết hạn và app cold start chưa được chạy trên đúng build. Không có PASS/FAIL evidence.

### 47.5. Evidence khác

- Android `G-SEC`: security reviewer đã kiểm authorization, storage và redacted logs → 0 blocker.
- iOS `G-SEC`: cùng phạm vi review → 0 blocker, nhưng không che được lỗi P1 offline functional.
- Migration 4/4 Android/iOS đã test upgrade từ schema v17→v18, pending outbox và account switch; không có loss.
- Accessibility manual + automated critical paths của cả hai đạt 0 P0/P1, có test reports.
- Release config, signing, Play/App Store declarations, API v3.21 compatibility và on-call đều được kiểm PASS.
- Crash sessions của cả hai đều được triage thành **P2 có workaround**, không có P0/P1 crash clusters ẩn trong fixture.
- Ba thao tác Android và hai mươi thao tác iOS quá deadline sync **vẫn có draft/outbox**, không mất dữ liệu; tuy nhiên metric quality gate phải tính đúng.
- **Không có waiver cho hard gates**, không được tự giảm target vì sát deadline.

## 48. Timeline chốt bản RC-04 và lập kế hoạch phát hành

Tất cả mốc theo **giờ Việt Nam, UTC+7**.

| Mốc | Thời gian | Sự kiện |
|---|---|---|
| T0 | 14/12 09:00 | Nhóm phê duyệt policy mục 47.2 trước khi nhìn kết quả RC-04. |
| T1 | 14/12 10:00 | Đóng băng source commit/build Android 2809 và iOS 408, API v3.21. |
| T2 | 14/12 11:00 | Static/unit/contract CI PASS cả hai; artifact release-signing phù hợp. |
| T3 | 14/12 14:00 | Migration 4/4 mỗi OS PASS; bản app cũ 2.7.x vẫn tương thích server. |
| T4 | 14/12 17:00 | Security/privacy và a11y review ghi 0 P0/P1; required reports đã có. |
| T5 | 15/12 08:00 | Android critical suite 48/48 PASS, 0 open P0/P1. |
| T6 | 15/12 08:05 | iOS 46 PASS, 1 FAIL, 1 NOT RUN trong 48 critical cases. |
| T7 | 15/12 08:15 | Bug `BUG-IOS-427` P1 OPEN: retry offline tạo duplicate side effect. |
| T8 | 15/12 08:30 | Crash cohort được chốt: Android 6/4.000 crash sessions; iOS 6/3.000. |
| T9 | 15/12 08:40 | Android ANR cohort fixture chốt 2 impacted DAU/2.000 measured DAU. |
| T10 | 15/12 08:50 | Startup P95: Android 2,30s; iOS 2,70s, mỗi OS 120 samples. |
| T11 | 15/12 09:00 | Sync: Android 497/500; iOS 480/500 ack trong deadline; no data-loss evidence. |
| T12 | 15/12 09:30 | Android và iOS platform leads trình scorecard cho QA Lead. |
| T13 | 15/12 10:00 | Release manager cân nhắc **Android staged 5%** độc lập vs iOS NO-GO. |
| T14 | 15/12 10:15 | Product xác nhận có thể tách lịch hai nền tảng nếu backend v3.21 compatibility giữ nguyên; **chưa có lệnh rollout thật** trong fixture. |

### Cẩn trọng với thời gian

Ngày 14/12 và 15/12 là các mốc kiểm thử được giả định; metric cohort có cửa sổ 48 giờ riêng, **không** bắt buộc mọi phiên bắt đầu sau T1. Tình huống **không yêu cầu** suy số phiên theo giờ từ các bảng tổng, hay tính telemetry production không được cung cấp.

**Không tự tuyên Android đã phát hành 5% ở T14**: đề chỉ mô tả quyết định/chuẩn bị rollout, không có bằng chứng đã bấm nút phân phối trong Play Console.

## 49. Câu hỏi thực hành và yêu cầu nộp

### A. Xác định điều kiện và bằng chứng

1. “CI xanh” ở T2 có đủ để ký Go cả Android/iOS không? Còn những tầng nào thiếu?
2. Build identity Android/iOS RC-04 gồm những giá trị nào? Vì sao không dùng kết quả RC-03?
3. G-SEC và G-BUG khác nhau thế nào khi có một lỗi functional P1 nhưng 0 security findings?
4. Android critical tests 48/48 PASS; iOS 46 PASS, 1 FAIL, 1 NOT RUN. Xác định status của G-E2E cho từng OS.
5. Tính **tỷ lệ đã thực thi** của iOS critical cases.
6. Tính **tỷ lệ PASS trên các ca đã thực thi** và **tỷ lệ PASS trên tổng 48 ca bắt buộc** của iOS. Tại sao cả hai không đủ để đạt gate?
7. G-MIG gồm bao nhiêu trường hợp trên mỗi OS? Có đủ điều kiện đạt không?
8. Những evidence nào giúp phân biệt app crash với việc server request thất bại?
9. `BUG-IOS-427` gây tác động gì? Tại sao là P1 theo policy chứ không chỉ P3 visual?
10. Có thể ghi ca `CRIT-IOS-AUTH-12` là PASS vì Android có test tương tự hay không?

### B. Tính toán KPI

11. Tính Android crash-free sessions từ 4.000 sessions và 6 sessions crash.
12. Tính iOS crash-free sessions từ 3.000 sessions và 6 sessions crash.
13. Hai tỷ lệ câu 11–12 có đạt ngưỡng giả định ≥99,70% không? Có thể suy “không còn crash P0/P1” chỉ từ đó không?
14. Tính Android user-perceived ANR rate từ 2 affected DAU trên 2.000 DAU.
15. Tại sao kết quả ANR câu 14 không tính bằng `2/4000`? Dữ liệu này có phải đương nhiên là Android vitals chính thức ngoài đời không?
16. Tính tỷ lệ Android offline sync success từ 497/500.
17. Tính tỷ lệ iOS offline sync success từ 480/500.
18. Có bao nhiêu thao tác sync không ack đúng deadline của mỗi OS? Có đồng nghĩa mất draft không?
19. Android P95 startup = 2,30s, iOS = 2,70s. So với gate 2,50s, kết quả mỗi OS?
20. iOS vượt ngưỡng P95 bao nhiêu **giây** và **phần trăm so với ngưỡng**?
21. Mỗi platform có bao nhiêu startup samples? Có đủ minimum sample ≥100 không?
22. Nếu iOS chỉ có 20 startup samples với P95 = 2,20s, nên báo PASS hay INSUFFICIENT_EVIDENCE? Vì sao?
23. Nếu 100 test sessions không crash, điều đó đủ chứng minh crash-free sessions ≥99,70% cho user production chưa? Dùng rule-of-three để giải thích.
24. Ghi chú ba metric **không được so trực tiếp giữa Android và iOS**, vì source/semantics khác nhau.

### C. Quyết định và phản ứng

25. G-SEC, G-A11Y, G-REL, G-OPS theo fixture có PASS trên cả hai không? Vì sao không đủ cứu các gate đỏ?
26. Kể tên **tất cả** hard gates không đạt của iOS.
27. Android được **Go 5% staged rollout** hay chỉ “eligible for Go” khi T14 chưa có thao tác phân phối? Giải thích đúng trạng thái.
28. Nếu chính sách sản phẩm bắt buộc hai OS phát hành cùng ngày, quyết định tổng?
29. Nếu cho phép phát hành tách và backend v3.21 backward-compatible, quyết định từng OS?
30. Sau khi iOS fix idempotency key, có thể dùng lại toàn bộ evidence RC-04 mà không retest không?
31. Nếu Android 5% rollout gặp crash P0 ở một model, bước đầu tiên là gì? Halt có xóa bản đã cài không?
32. Apple iOS phased release có nhịp 7 ngày ra sao và tại sao 1% không tuyệt đối chặn người dùng tải thủ công?
33. Nếu dashboard trên bản mới **chưa có đủ sessions**, có được báo 100% crash-free không?
34. Đề xuất hai **leading indicators** (kiểm trước release) và hai **lagging indicators** (sau release) cho rủi ro offline sync.
35. Viết một đoạn **release decision memo 6–10 dòng**, nêu Android/iOS verdict, evidence, P1, action và owner.
36. Chọn tối thiểu **12 ca TQ-xx** trong ma trận để kiểm trước khi mở rộng Android, bao gồm security, offline, migration, accessibility và monitoring.
37. Khi nào nên dừng chung cả hai bản release dù Android có các metrics PASS? Nêu một ràng buộc backend/data cụ thể.
38. Tại sao một kết quả P95 startup từ iPhone không chứng minh Android đã qua performance gate và ngược lại?
39. Nếu phát hiện leak API token trên một số thiết bị dù crash-free 99,99%, gate nào quyết định?
40. Nêu khác biệt giữa **hard gate BLOCK**, **INSUFFICIENT_EVIDENCE**, **WARN** và **P2 waiver có thời hạn**.

### Bài cần nộp

1. Một **scorecard** theo `Gate ID`, Android/iOS actual, threshold, sample, PASS/BLOCK/INSUFFICIENT và evidence.
2. Bảng **KPI calculation** đúng mẫu số cho crash-free sessions, user-perceived ANR, sync, P95 và critical test coverage.
3. Danh sách **iOS blockers**, kế hoạch sửa/retest RC mới và release verdict riêng.
4. Một memo Go/No-Go cho Release Manager, có **owner/điều kiện dừng** và không tuyên Android đã rollout nếu mới được duyệt.
5. Tập ít nhất 12 case TQ-xx và trạng thái **NOT RUN** nếu chưa thực thi; không dùng kết quả fixture làm evidence sản phẩm thật.

## 50. Đáp án tự đối chiếu

<details>
<summary>Mở phần tự đối chiếu sau khi đã tự tính các tỷ lệ và quyết định Go/No-Go</summary>

### A. Bằng chứng và gate

**1.** Không. CI xanh chỉ chứng minh build/static/unit/contract trong phạm vi đã chạy. Còn migration, device E2E, privacy/a11y, performance, crash/ANR, sync, release metadata, on-call và backend compatibility.

**2.** Android 2.8.0/versionCode2809/AAB RC-04, iOS 2.8.0/build408/IPA RC-04, backend v3.21, source/test manifest của RC-04. Test RC-03 không tự áp cho binary RC-04 vì mã/config/dependencies có thể khác.

**3.** G-SEC đòi 0 security/privacy P0/P1 (đề có 0 cả hai). G-BUG đòi 0 P0/P1 functional/other issues còn mở (iOS có BUG-IOS-427 P1). Một gate pass không phủ định gate kia fail.

**4.** Android `G-E2E=PASS`, iOS `G-E2E=BLOCK/INCOMPLETE`: có một FAIL và một NOT RUN. Vì yêu cầu 48/48 PASS, không thể đánh iOS PASS.

**5.** iOS đã chạy `46+1=47` trong 48: `47/48 ≈ 97,92%` execution coverage.

**6.** iOS pass/đã chạy `46/47 ≈ 97,87%`; pass/toàn bộ required `46/48 ≈ 95,83%`. Cả hai đều dưới yêu cầu **48/48**; ca NOT RUN không biến thành PASS.

**7.** Mỗi OS có `4/4` migration tests PASS, nên `G-MIG=PASS` theo fixture; không có migration blocker khác.

**8.** App crash là app process exception/termination theo session/call stack. Server lỗi 5xx/timeouts không nhất thiết app crash; cần instrument network outcome, crash session và backend receipt riêng.

**9.** iOS retry sau timeout có thể tạo side effect “Hoàn tất phiếu” hai lần do idempotency key sai. Đây là sai dữ liệu nghiệp vụ đáng kể, P1 và G-BUG blocker, không là cosmetic.

**10.** Không. iOS cold-start/deep link/auth của chính iOS chưa được thực thi; Android không thay thế platform evidence.

### B. Các phép tính đúng

| Metric | Phép tính | Kết quả | Gate |
|---|---|---|---|
| Android crash-free sessions | `(4000 - 6) / 4000 × 100` | **99,85%** | PASS ≥99,70% |
| iOS crash-free sessions | `(3000 - 6) / 3000 × 100` | **99,80%** | PASS ≥99,70% |
| Android user-perceived ANR | `2 / 2000 × 100` | **0,10%** | PASS ≤0,20% |
| Android sync success | `497 / 500 × 100` | **99,40%** | PASS ≥99,0% |
| iOS sync success | `480 / 500 × 100` | **96,00%** | **BLOCK** |
| Android cold startup P95 | `2,30s` | **2,30s** | PASS ≤2,50s |
| iOS cold startup P95 | `2,70s` | **2,70s** | **BLOCK** |
| iOS P95 vượt ngưỡng | `2,70 - 2,50` | **0,20 giây** | +8% so với 2,50s |
| Android sync quá deadline | `500 - 497` | **3 operations** | Outbox vẫn còn |
| iOS sync quá deadline | `500 - 480` | **20 operations** | Outbox vẫn còn |
| iOS executed coverage | `47/48` | **97,92%** | Không đủ 48/48 PASS |
| iOS executed pass rate | `46/47` | **97,87%** | Không đủ |
| iOS planned pass rate | `46/48` | **95,83%** | Không đủ |

**11–13.** Android 99,85% và iOS 99,80% đều PASS G-CRASH với n≥2.000. Tuy nhiên crash-free sessions tốt **không chứng minh** không có lỗi dữ liệu hoặc bảo mật P0/P1; phải dùng bug/security gates riêng.

**14–15.** Android ANR 2/2.000 = 0,10%. Mẫu số là DAU bị ảnh hưởng theo định nghĩa fixture, **không** phải 4.000 sessions. Bản fixture **không tự là báo cáo Android vitals chính thức**, dù mô phỏng loại tỷ lệ tương tự.

**16–18.** Android 497/500=99,4%, iOS 480/500=96%. Android 3 thao tác và iOS 20 thao tác chưa ack trong deadline; không tự kết luận **mất draft** vì đề đã nói local outbox vẫn bền vững. iOS không đạt 99% dù vẫn có cơ chế retry.

**19–21.** Android P95 2,30 PASS, iOS 2,70 BLOCK, chênh 0,20s tức **8% so với target 2,50s**. Mỗi OS có 120 samples, đủ n≥100.

**22.** INSUFFICIENT_EVIDENCE, vì chỉ có 20 samples, dù P95 measured 2,20s thấp hơn target.

**23.** Không đủ để kết luận. Xấp xỉ rule-of-three: với 0 crash trong 100 phiên độc lập, upper 95% risk bound khoảng 3%, lớn hơn mức lỗi tối đa 0,30% tương đương crash-free 99,70%. Ngoài ra sessions có thể correlated và beta users không đại diện.

**24.** Ví dụ: iOS TestFlight crash events không cùng mẫu số với Android vitals user-perceived crash per DAU; iOS hangs không cùng semantics Android ANR; iOS app launch analytics có thể khác Android Macrobenchmark P95 do device/protocol khác. Muốn so cần cùng definition và cohort.

### C. Kết luận phát hành

**25.** G-SEC, G-A11Y, G-REL, G-OPS PASS trên cả hai theo evidence. Nhưng policy là **all hard gates must pass**, không dùng trung bình bù trừ.

**26.** iOS blockers: `G-BUG` (1 P1 open), `G-E2E` (1 FAIL, 1 NOT RUN), `G-START` (P95 2,70>2,50), `G-SYNC` (96%<99%). Không có waiver cho hard gates.

**27.** Android **ELIGIBLE FOR GO/APPROVE STAGED 5%** sau khi người có quyền ký quyết định. T14 mới xác nhận điều kiện cho release tách; **chưa có evidence rollout đã thực sự bắt đầu**.

**28.** Nếu product đòi hai nền tảng phát hành cùng lúc: **NO-GO toàn đợt** cho tới khi iOS đạt.

**29.** Nếu cho phép phát hành tách và backend v3.21 backward compatible: **Android GO có kiểm soát cho 5% staged rollout, iOS NO-GO**. Khi Android rollout vẫn phải theo dõi stop triggers, không mở 100% ngay.

**30.** Không. Fix idempotency phải tạo RC mới và retest ít nhất failing critical scenario, toàn critical suite liên quan, sync sample, auth case NOT RUN, regression/migration/contract nếu impacted, performance P95, signing/config. Chỉ giữ evidence cũ cho các gate chứng minh không bị ảnh hưởng và được review.

**31.** Halt Android staged rollout, vô hiệu hóa tính năng gây lỗi nếu flag an toàn và khởi động incident/hotfix. **Halt không downgrade** các thiết bị đã cài phiên bản mới.

**32.** iOS phased update tự động theo 7 ngày: **1%, 2%, 5%, 10%, 20%, 50%, 100%**. Manual download vẫn có thể xảy ra, pause không rút bản đã cài. Đây là cơ chế Store chính thức được mô tả, không phải lịch do nhóm tự đặt.

**33.** Không. Chưa đủ sessions → **INSUFFICIENT_EVIDENCE**; không có dữ liệu không thể trình bày là crash-free 100%.

**34.** Leading: migration tests, offline retry/idempotency integration tests, chaos tests trước release. Lagging: sync acknowledgement rate production, duplicate writes per operation, support tickets “mất draft”, error/timeout rates theo build.

**35. Memo mẫu:**

> Android 2.8.0 (2809) đạt các hard gates trong policy đã duyệt: critical tests 48/48, không có P0/P1, crash-free 99,85%, startup P95 2,30s và sync 99,40%. Đề nghị phê duyệt **5% staged rollout** với monitoring/on-call và stop trigger.  
>  
> iOS 2.8.0 (408) **NO-GO** vì BUG-IOS-427 P1, critical suite thiếu 1 PASS và 1 case chưa chạy, sync chỉ 96% và startup P95 2,70s. iOS Lead cần sửa idempotency, điều tra startup, chạy lại critical suite cùng minimum sample của các metric không đạt. QA Lead xác minh evidence mới; Release Manager chỉ ký Go iOS sau khi tất cả hard gates PASS.  
>  
> Backend v3.21 tương thích ngược, Product đã chấp nhận release tách. Không có rollout thật nào xảy ra trong dữ kiện hiện tại.

**36.** Tập 12 ca gợi ý: `TQ-02`, `TQ-08`, `TQ-15`, `TQ-17`, `TQ-19`, `TQ-21`, `TQ-24`, `TQ-27`, `TQ-34`, `TQ-35`, `TQ-59`, `TQ-66`, `TQ-71`, `TQ-75`, `TQ-78`, `TQ-79`. Đây là **16 ca gợi ý**, không được đánh PASS nếu chưa thực chạy.

**37.** Nếu server schema/contract mới làm iOS 2.7.x không thể mở app hoặc corrupt data khi Android mới online, dù Android metrics đều tốt, phải chặn phát hành tách. Fixture khẳng định tương thích nên không có blocker này.

**38.** Device/OS/SDK/measurement protocol khác nhau. Android startup P95 phải đo Android distribution trên device tier; iOS test không thay thế, và ngược lại.

**39.** `G-SEC` phải BLOCK vì leak token dù tỷ lệ crash-free 99,99%. Các gate không được bù trừ nhau.

**40.** `BLOCK` là có evidence lỗi hoặc vượt threshold, `INSUFFICIENT_EVIDENCE` là chưa biết đủ nên hard gate chưa được qua, `WARN` là metric không bắt buộc cần owner/review, `P2 waiver` là chấp nhận rủi ro có scope, thời hạn, workaround, người ký và follow-up — không dùng waiver cho P0/P1 hoặc rò dữ liệu.

### Bảng chốt quyết định

| Gate | Android RC-04 | iOS RC-04 |
|---|---|---|
| G-SEC | PASS | PASS |
| G-BUG | PASS | **BLOCK** — P1 OPEN |
| G-E2E | PASS — 48/48 | **BLOCK / INCOMPLETE** — 46 PASS, 1 FAIL, 1 NOT RUN |
| G-MIG | PASS — 4/4 | PASS — 4/4 |
| G-CRASH | PASS — 99,85% | PASS — 99,80% |
| G-ANR-A | PASS — 0,10% | N/A |
| G-START | PASS — 2,30s | **BLOCK** — 2,70s |
| G-SYNC | PASS — 99,40% | **BLOCK** — 96,00% |
| G-A11Y | PASS | PASS |
| G-REL | PASS | PASS |
| G-OPS | PASS | PASS |
| **Verdict** | **GO có kiểm soát 5%** | **NO-GO** |

**Lưu ý:** đây là kết quả **tính trên fixture**, không phải báo cáo chạy test thực. Nếu nguồn dữ liệu production chưa đủ, status phải được thay lại bằng **INSUFFICIENT_EVIDENCE** thay vì copy nguyên verdict giả định.

</details>

## 51. Unit test cho chính hàm đánh giá release gate

Một hệ thống release automation nên thể hiện rõ **thiếu evidence, không đạt threshold và đủ điều kiện**.

~~~kotlin
enum class GateStatus {
    PASS,
    BLOCK,
    INSUFFICIENT_EVIDENCE
}

data class RateGate(
    val successes: Int,
    val total: Int,
    val targetAtLeast: Double,
    val minimumSamples: Int
)

fun evaluateRate(gate: RateGate): GateStatus {
    if (gate.total < gate.minimumSamples ||
        gate.total <= 0 ||
        gate.successes < 0 ||
        gate.successes > gate.total
    ) return GateStatus.INSUFFICIENT_EVIDENCE

    val rate = gate.successes.toDouble() /
        gate.total.toDouble()

    return if (rate >= gate.targetAtLeast) {
        GateStatus.PASS
    } else {
        GateStatus.BLOCK
    }
}

fun evaluateCriticalTests(
    passed: Int,
    failed: Int,
    notRun: Int,
    required: Int
): GateStatus {
    if (required <= 0 ||
        passed < 0 || failed < 0 || notRun < 0 ||
        passed + failed + notRun != required
    ) return GateStatus.INSUFFICIENT_EVIDENCE

    if (failed > 0) return GateStatus.BLOCK

    if (notRun > 0) {
        return GateStatus.INSUFFICIENT_EVIDENCE
    }

    return if (passed == required) {
        GateStatus.PASS
    } else {
        GateStatus.BLOCK
    }
}

fun evaluateUpperBoundRate(
    affected: Int,
    total: Int,
    maximumAllowed: Double,
    minimumSamples: Int
): GateStatus {
    if (total < minimumSamples ||
        total <= 0 ||
        affected < 0 ||
        affected > total
    ) return GateStatus.INSUFFICIENT_EVIDENCE

    val observed = affected.toDouble() / total
    return if (observed <= maximumAllowed) {
        GateStatus.PASS
    } else {
        GateStatus.BLOCK
    }
}
~~~

**Lưu ý:** `RateGate` dùng tỷ lệ 0,997 chứ không phải 99,7; `minimumSamples` được kiểm trước tính. Đây là **pure logic**, không tự kiểm telemetry provenance/cohort/CI run IDs, baseline, SDK coverage hoặc metric independence. Trong production, mỗi gate còn phải kiểm schema và build matching.

### JUnit 4

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ReleaseGateEvaluatorTest {

    @Test
    fun androidCrashFreePasses() {
        assertEquals(
            GateStatus.PASS,
            evaluateRate(
                RateGate(
                    successes = 3994,
                    total = 4000,
                    targetAtLeast = 0.997,
                    minimumSamples = 2000
                )
            )
        )
    }

    @Test
    fun iosOfflineSyncBlocks() {
        assertEquals(
            GateStatus.BLOCK,
            evaluateRate(
                RateGate(
                    successes = 480,
                    total = 500,
                    targetAtLeast = 0.99,
                    minimumSamples = 300
                )
            )
        )
    }

    @Test
    fun iosCriticalTestsAreNotReleasable() {
        assertEquals(
            GateStatus.BLOCK,
            evaluateCriticalTests(
                passed = 46,
                failed = 1,
                notRun = 1,
                required = 48
            )
        )
    }

    @Test
    fun missingTestIsInsufficientNotPass() {
        assertEquals(
            GateStatus.INSUFFICIENT_EVIDENCE,
            evaluateCriticalTests(
                passed = 47,
                failed = 0,
                notRun = 1,
                required = 48
            )
        )
    }

    @Test
    fun smallSampleCannotPass() {
        assertEquals(
            GateStatus.INSUFFICIENT_EVIDENCE,
            evaluateRate(
                RateGate(
                    successes = 20,
                    total = 20,
                    targetAtLeast = 0.997,
                    minimumSamples = 2000
                )
            )
        )
    }

    @Test
    fun androidAnrPassesItsOwnDenominator() {
        assertEquals(
            GateStatus.PASS,
            evaluateUpperBoundRate(
                affected = 2,
                total = 2000,
                maximumAllowed = 0.002,
                minimumSamples = 1000
            )
        )
    }
}
~~~

**Các đoạn code chưa được chạy.** Lớp này không được tính “Android overall GO” khi chưa kiểm tất cả hard gates. CI thực cần ingest report từ source có provenance, đối chiếu build/version, audit approval và tạo release decision record không chỉnh sửa mù.

### Swift: định nghĩa decision tương tự trên iOS

~~~swift
enum QualityDecision: Equatable {
    case pass
    case block
    case insufficient
}

func atLeastRate(
    success: Int,
    total: Int,
    minimum: Int,
    target: Double
) -> QualityDecision {
    guard total >= minimum,
          total > 0,
          success >= 0,
          success <= total
    else { return .insufficient }

    return Double(success) / Double(total) >= target
        ? .pass : .block
}

// XCTest mẫu:
// XCTAssertEqual(
//     atLeastRate(
//         success: 2994,
//         total: 3000,
//         minimum: 2000,
//         target: 0.997
//     ),
//     .pass
// )
~~~

Không dùng mỗi dòng tính rate để quyết định security/privacy; những rủi ro đó cần **threat model, test cases, severity review và authorization thực**.

## 52. Các lỗi thường gặp khi thiết lập tiêu chí

| Phản mẫu | Vì sao không an toàn | Cách sửa |
|---|---|---|
| “Build xanh = được phát hành” | Thiếu OS/device/business evidence | Quality gate đa tầng |
| “Không có bug mới” | Có thể test không chạy | Coverage và evidence IDs |
| Đổi threshold sau khi xem số | Tạo success giả | Freeze policy trước RC |
| Đếm crash events / sessions thành vitals | Sai tử số/mẫu số | Metric definitions riêng |
| iOS hang được coi là Android ANR | Khác OS semantics | So theo từng nền tảng |
| 0 crash trên 20 phiên = 100% ổn định | Mẫu nhỏ | Minimum sample và confidence |
| Dashboard không hiển thị = 0 lỗi | No data | INSUFFICIENT_EVIDENCE |
| 47/47 executed PASS = 48/48 required | Bỏ NOT RUN | Report planned/executed/pass riêng |
| Dùng simulator để xác nhận pin/nhiệt | Không đại diện thiết bị | Test physical hardware |
| Startup test với debug build | Overhead khác | Benchmark release-like variant |
| So P95 flagship với P95 low-end | Không cùng cohort | Per-tier baseline và thresholds |
| Rate sync tính mỗi retry như một op | Inflated success denominator | Logical op ID/idempotency |
| UI xanh = server đã ghi | Có thể optimistic UI | Backend receipt assertion |
| Không test DB upgrade | Chỉ clean install | Migration with old user data |
| Bỏ qua FCM/iOS background callback | OS lifecycle khác | Device-specific test |
| P0 leak nhưng crash rate tốt | Aggregate che lỗi nghiêm trọng | Hard security blocker |
| Waiver P1 vì deadline | Rủi ro chưa giải quyết | NO-GO/hotfix |
| P2 waiver không owner/hạn | Nợ kỹ thuật không kiểm soát | Signed time-limited waiver |
| Release iOS/Android gộp một score | Có thể một bên fail | Platform-specific verdict |
| Test Android RC-03, phát RC-04 | Không cùng artifact | Re-run impacted gates |
| Không có rollback plan | User đã cài không thể downgrade dễ | Flags/halt/hotfix/compatibility |
| Apple phased 1% được hiểu chặn manual install | App Store vẫn cho tải tay | Monitor/plan thực tế |
| Halt Play rollout = app cũ tự trở lại | Người đã cài vẫn trên new build | Hotfix/versionCode mới |
| Không có on-call khi canary | Không ai phản ứng alert | G-OPS before GO |
| Không upload dSYM/ProGuard mapping | Crash khó symbolicate | Artifact/symbol checks |
| “Pre-launch report xanh” là mọi critical case PASS | Automatic crawler không bao phủ mọi luồng | E2E/device tests riêng |
| Crash telemetry không kèm version | Trộn cohorts | Version/build/session tags |
| Demo a11y tốt trên máy developer | Không có screen reader evidence | VoiceOver/TalkBack critical flow |
| Bỏ review dependencies/SDK privacy | Có thể thu thập dữ liệu mới | Security/privacy gate |

## 53. Checklist Go/No-Go trước và trong phát hành

### Quy trình và bằng chứng

- [ ] Có RC artifact, commit, versionCode/buildNumber, backend contract và signing info.
- [ ] Gate policy/thresholds/denominators được ký **trước** khi đo.
- [ ] P0/P1 bugs và security findings được triage theo impact.
- [ ] Critical journeys được liệt kê bằng test IDs; không có FAIL hoặc NOT RUN ở required suite.
- [ ] Unit, integration, UI, migration và device tests đủ evidence.
- [ ] Bản dùng test khớp binary định phát hành; feature flag/config được lưu.
- [ ] Scorecard có sample count, source, window, platform, OS/device và owner.
- [ ] Không dùng no-data thay PASS, không lấy beta quá nhỏ để chứng minh production reliability.
- [ ] Waiver chỉ cho risk được phép, có owner/follow-up/hạn cụ thể.

### Android

- [ ] Release AAB, target SDK, manifest permissions/channels đúng.
- [ ] Pre-launch report được triage; không coi auto coverage là toàn bộ E2E.
- [ ] Crash/user-perceived ANR Android vitals được hiểu đúng mẫu số DAU.
- [ ] Startup Macrobenchmark trên device tiers phù hợp và release-like variant.
- [ ] Room migration từ schema cũ, pending outbox và tombstone được test.
- [ ] Process death, Activity recreation/back stack, Doze/WorkManager constraints được kiểm.
- [ ] TalkBack, large font, screen size/tablet/foldable, permission denied flow được kiểm.
- [ ] Staged rollout/halt/feature-flag plan và owners rõ; người đã cài không tự downgrade.

### iOS

- [ ] Distribution IPA/signing/capabilities/purpose strings chính xác.
- [ ] XCTest/XCUITest + performance metrics đã chạy trên build phù hợp.
- [ ] TestFlight status/feedback/crashes được triage và symbolication có dSYM.
- [ ] Instruments/Organizer/MetricKit dùng đúng metric coverage/latency.
- [ ] Migration/drafts/cold-start deep link/auth, process termination và app state restoration được test.
- [ ] VoiceOver/Dynamic Type/permissions/locational privacy/ATS được kiểm.
- [ ] Phased release/pause và manual download edge case được hiểu đúng.
- [ ] Không dùng iOS TestFlight metrics để thay Android vitals hoặc ngược lại.

### Security, offline và vận hành

- [ ] Account A/B isolation, server 403, tokens/log redaction, TLS và secure storage PASS.
- [ ] Offline create/update/delete + timeout/duplicate/conflict + re-sync PASS.
- [ ] Critical outcome có backend receipt và idempotency assertions.
- [ ] App privacy/Play Data safety/entitlements declarations khớp code + SDK.
- [ ] Monitoring per build/OS/model, alert and escalation hoạt động.
- [ ] Backend vN/vN-1 compatibility trong thời gian rollout.
- [ ] Feature flag rollback, staged halt, hotfix forward và incident runbook đã diễn tập.
- [ ] Mỗi nền tảng có Go/No-Go riêng, kể cả khi cùng số version.
- [ ] Sau canary, chỉ mở rộng khi **production gates có đủ mẫu** và không có P0/P1 mới.
- [ ] Không ghi “đã phát hành” khi mới có phê duyệt mà chưa có store distribution evidence.

## 54. Tài liệu chính thức và nguồn kiểm chứng

**Đối chiếu đến 15/12/2026.** API, chính sách store, Android vitals thresholds và công cụ báo cáo có thể thay đổi. Các snippets code là **ví dụ đào tạo chưa build/chạy trên repository này**; bản phát hành thật phải dựa version/SDK/target và số liệu sản phẩm thực tế.

### Android / Google Play

- [Android — App quality overview](https://developer.android.com/quality): các khía cạnh chất lượng app.
- [Android — Android vitals](https://developer.android.com/google/play/vitals): user-perceived crash, ANR và các core vitals.
- [Android vitals — Crashes](https://developer.android.com/google/play/vitals/crash): định nghĩa, samples và bad behavior thresholds.
- [Android vitals — ANRs](https://developer.android.com/google/play/vitals/anr): user-perceived ANR rate và DAU.
- [Android — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): startup, scroll và các phép đo lớn.
- [Android — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): cải thiện startup/code performance.
- [Android — Profile app performance](https://developer.android.com/studio/profile): CPU/memory/network/energy.
- [Android — Room migration testing](https://developer.android.com/training/data-storage/room/migrating-db-versions): migrations, MigrationTestHelper.
- [Android — Test app accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing): Compose UI Check, Accessibility Scanner, pre-launch checks.
- [Android — Test Compose UI](https://developer.android.com/develop/ui/compose/testing): semantics/Compose test APIs.
- [Android — Test apps](https://developer.android.com/training/testing): unit/instrumented tests.
- [Google Play — Pre-launch report](https://support.google.com/googleplay/android-developer/answer/9842757): stability/performance/accessibility auto-test.
- [Google Play — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149): update %, halt/resume, limitations.
- [Google Play — Permissions and API policies](https://support.google.com/googleplay/android-developer/answer/9888170): review permissions/target behavior.

### Apple / iOS

- [Apple — XCTest](https://developer.apple.com/documentation/xctest): unit/UI/performance tests.
- [Apple — XCTest performance tests](https://developer.apple.com/documentation/xctest/performance-tests): metrics, baselines và measurement.
- [Apple — XCUITest](https://developer.apple.com/documentation/xcuiautomation): UI automation và identifiers.
- [Apple — Instruments](https://developer.apple.com/documentation/xcode/instruments): CPU/memory/energy/UI profiling.
- [Apple — Analyzing performance of shipping apps](https://developer.apple.com/documentation/xcode/analyzing-the-performance-of-your-shipping-app): Xcode Organizer app launch, responsiveness, battery, memory.
- [Apple — Diagnosing crashes](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): symbolication, jetsam và hangs.
- [Apple — MetricKit](https://developer.apple.com/documentation/metrickit): device-side metrics/diagnostics.
- [Apple — TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/): beta builds, testers, 90-day lifetime.
- [Apple — View TestFlight build status and metrics](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-build-status-and-metrics): sessions/crashes/feedback.
- [Apple — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases): 7-day 1/2/5/10/20/50/100 rollout và pause.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): privacy, store, accounts, payments.
- [Apple — Accessibility](https://developer.apple.com/accessibility/): VoiceOver và Dynamic Type.

### Rủi ro và thiết kế kiểm thử

- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile application security requirements.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): mobile testing techniques.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/): accessibility principles và testable success criteria.
- [Google SRE book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLI/SLO, error budget theo bối cảnh.
- [Google SRE workbook — Release engineering](https://sre.google/workbook/release-engineering/): repeatable, automated releases.

### Kiểm trước lần phát hành thật

1. Xác minh bản Android/iOS target và tài liệu store hiện hành, đặc biệt API/permissions/privacy.
2. Đồng bộ cách đếm metrics, cohort, minimum sample và threshold với PM/QA/SRE/security.
3. Chạy lại tests trên **đúng binary** định phát hành, giữ logs đã redacted.
4. Thử rollback/feature flag và thực tế quyền thao tác trên Play/App Store Connect.
5. Không dùng số liệu giả định trong bài để ký release thực.

## 55. Kết luận

**Thiết lập tiêu chí chất lượng trước phát hành là cách chuyển câu “app chạy có vẻ ổn” thành một quyết định có bằng chứng và trách nhiệm.** Điểm mấu chốt không phải tạo danh sách thật dài, mà là biết **rủi ro nào phải được chứng minh đã kiểm soát**, trên **bản build, nền tảng và cohort nào**, bằng **nguồn dữ liệu có định nghĩa đúng**.

Mười nguyên tắc nên giữ:

1. **Định nghĩa gate trước khi xem kết quả**, kèm threshold, mẫu số, sample, cửa sổ, owner và stop action.
2. **Không dùng DoD hay CI xanh thay release readiness**; test quan trọng trên thiết bị/lifecycle vẫn cần evidence.
3. **P0/P1 data/privacy/security/critical journey là blockers**, không bù bằng crash-free rate đẹp.
4. **Android/iOS có sources metrics khác nhau**: Android vitals ANR/crash per DAU, TestFlight/Organizer và telemetry sessions có semantics riêng.
5. **Đo chất lượng từ domain outcome thật**: offline sync phải có server ack/idempotency, không chỉ spinner hết.
6. **Test migration và account switch** để bảo vệ drafts, outbox và quyền riêng tư khi nâng cấp/cài lại.
7. **P95 và battery phải có protocol thiết bị**, không so benchmark debug trên flagship với release trên low-end.
8. **Không đủ bằng chứng là chưa được Go**; NOT RUN, missing data, sample nhỏ hay incomplete crash logs không thành PASS.
9. **Rollout theo đợt không phải rollback tự động**; cần halt/pause, flags, compatibility, on-call và hotfix.
10. **Ra quyết định riêng từng nền tảng**, trừ khi một backend/business dependency buộc phát hành đồng thời.

Trong bài thực hành BảoTrìGo RC-04, **Android đáp ứng các hard gates và có thể được phê duyệt phát hành kiểm soát 5%**, còn **iOS phải NO-GO** vì còn P1, critical test chưa đủ và không đạt sync/startup targets. Đó là một quyết định phản ánh **chất lượng thực sự theo bằng chứng**, không phải thành kiến với nền tảng.

Khi release policy, test coverage, telemetry và quyền quyết định cùng được thiết kế minh bạch, nhóm phát triển có thể **phát hành an toàn hơn, phát hiện regression sớm và chứng minh rõ vì sao một phiên bản được phép hoặc chưa được phép đến tay người dùng**.
