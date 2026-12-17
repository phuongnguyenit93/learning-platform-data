# Theo dõi đánh đổi giữa hiệu năng, chất lượng và độ phức tạp

> **Chương:** Hiệu năng và tài nguyên  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá phương án đa nền tảng.  
> **Trọng tâm:** Ra quyết định và theo dõi **đánh đổi** giữa tốc độ, chất lượng sản phẩm, độ phức tạp triển khai/vận hành và chi phí tài nguyên. Mọi số liệu, tên sản phẩm và ngưỡng trong ví dụ là **giả định đào tạo**, không phải kết quả benchmark hay chuẩn bắt buộc của Google/Apple.

## Mục tiêu học tập

Kết thúc bài học, người học có thể:

1. Phân biệt tối ưu một chỉ số hiệu năng với cải thiện **tổng thể trải nghiệm**; nhận ra tối ưu cục bộ có thể chuyển chi phí sang bộ nhớ, mạng, pin hoặc bảo trì.
2. Xác định các mục tiêu *không thể đánh đổi*: tính đúng đắn, quyền truy cập, bảo vệ dữ liệu, accessibility và không mất nội dung đã lưu.
3. Lập bản đồ tác động của một thay đổi đến startup, tương tác, frame jank, network, CPU, bộ nhớ, pin và vòng đời app.
4. Đặt performance budgets, guardrails, SLI/SLO, giới hạn regression và mức độ đủ bằng chứng trước khi so phương án.
5. Đọc số đo đúng ngữ cảnh **Android/iOS, cold/warm start, cohort thiết bị, network profile**, không gộp nhầm định nghĩa.
6. Chọn giải pháp với **hard constraints → Pareto frontier → weighted score/tie-break**, hiểu giới hạn của trọng số và độ bất định đo lường.
7. Ước lượng chi phí kỹ thuật: mã nguồn, nhánh logic, state transitions, dependencies, test maintenance, migration, crash recovery và on-call.
8. Thiết kế thay đổi **có thể đảo ngược** bằng feature flag, staged rollout, bounded cache/TTL và kill switch khi phù hợp.
9. Theo dõi trade-off sau phát hành bằng experiment ID, cohort, counterfactual, release gate, production telemetry và decision log.
10. Viết ví dụ Kotlin/Compose/AndroidX và Swift/SwiftUI để thể hiện cấu hình cache/prefetch, vòng đời, đồng bộ và đo đạc đúng chỗ.
11. Chẩn đoán thỏa hiệp sai: API phản hồi nhanh nhưng dữ liệu cũ, lặp requests, RAM cao, battery drain hoặc mất dữ liệu offline.
12. Giải một tình huống định lượng Android/iOS với nhiều phương án, nêu phép tính rõ, quyết định và bài kiểm chứng tiếp theo.
13. Lập kế hoạch thực nghiệm, đo lại theo thời gian, quy trách nhiệm khi ngân sách bị vượt và có tiêu chí dừng/canary rollback.
14. Trình bày quyết định cho product, kỹ thuật, bảo mật và QA bằng bằng chứng, không chỉ bằng cảm nhận “mượt hơn”.

## 1. Vì sao “nhanh nhất” không nhất thiết là “tốt nhất”?

Ứng dụng giả định **Phiếu hiện trường** cho phép kỹ thuật viên xem danh sách, mở ảnh biên bản, sửa phiếu offline và đồng bộ khi có mạng. Một developer đề xuất: “Cache tất cả ảnh full-resolution để mở gần như tức thì.”

Benchmark tương tác có thể cải thiện, nhưng đồng thời:

- Bộ nhớ tăng vài trăm MiB, gây áp lực heap/native/graphics và làm app bị OS kill nhiều hơn.
- Startup tốn thêm thời gian do khởi tạo cache/index và đọc disk.
- Số bytes tải từ network tăng, người dùng cellular chịu phí/pin và dễ timeout.
- Dữ liệu ảnh cũ giữ lâu sau khi user logout, làm tăng rủi ro **lộ dữ liệu account A sang B** nếu cache key thiếu owner.
- Mã invalidation, TTL, lifecycle, disk quota và instrumentation trở nên phức tạp.
- Những người dùng ít mở ảnh phải trả chi phí preload cho tính năng họ không dùng.

**Kết luận:** một cải thiện cục bộ ở `tap-to-image` có thể làm suy giảm độ ổn định, quyền riêng tư, network budget và chi phí bảo trì. Bài toán cần đánh giá **tổng giá trị**, không xếp hạng dựa duy nhất vào tốc độ.

## 2. Bốn lớp mục tiêu khi đánh đổi

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Giá trị người dùng** | Người dùng hoàn thành việc nhanh và đúng hơn? | Phiếu #42 mở được, lưu draft offline, ảnh không bị nhầm |
| **Chất lượng cốt lõi** | Điều kiện nào bắt buộc đúng? | Không cross-account leak, không mất outbox, TalkBack/VoiceOver usable |
| **Chi phí tài nguyên** | CPU/RAM/network/pin/storage có còn trong giới hạn? | Peak memory ≤ ngân sách mỗi device tier |
| **Độ phức tạp vòng đời** | Team có thể test, triển khai, support và đảo ngược? | Cache TTL, background work, migration, on-call |

Chất lượng **không chỉ là một điểm số** để cộng/trừ với tốc độ. Có hai loại ràng buộc:

- **Hard constraints:** vi phạm là không được triển khai, bất kể tốc độ tốt đến đâu. Ví dụ rò dữ liệu, bỏ backend auth, mất draft, không bảo đảm một operation sau crash.
- **Soft objectives:** có thể cân đối trong vùng an toàn, ví dụ startup nhanh hơn 100 ms đổi lấy 10 MiB cache tăng nhưng vẫn dưới ngưỡng đã duyệt.

Không đặt `-20 điểm bảo mật +30 điểm tốc độ = +10 điểm tổng`, vì điều đó cho phép một lỗ hổng bảo mật được “bù” bằng hiệu năng.

## 3. Performance, chất lượng và complexity là các đại lượng khác nhau

**Performance** là thước đo hành vi và tài nguyên của app trong một workload: P95 cold start, tap-to-feedback/actionable, frame jank, bytes/request, cache hit, CPU, memory, energy.

**Chất lượng** gồm tính đúng của kết quả, khả năng phục hồi khi offline, ổn định (crash/ANR/hang/jetsam), accessibility, privacy, security và tính nhất quán UI.

**Complexity** phản ánh số trạng thái và kiến thức mà team phải quản lý: số source of truth, ownership, concurrency, dependencies, migration paths, retry policies, test permutations, release flags và operational burden.

Một thay đổi có thể:
- **Nhanh hơn, ít phức tạp hơn:** loại bỏ request duplicate do observer bị subscribe hai lần.
- **Nhanh hơn, phức tạp hơn:** thêm cache nhiều tầng và invalidation.
- **Nhanh hơn nhưng sai:** hiện cached ticket không xác minh account.
- **Chậm hơn đôi chút nhưng đúng hơn:** xác minh receipt và idempotency trước khi báo “Đã đồng bộ”.
- **Chậm hơn nhưng dễ bảo trì hơn:** giảm số thư viện xử lý ảnh và chọn pipeline native có API phù hợp.

Vì vậy cần **ghi rõ hướng tác động và trade-off** thay cho câu “cải thiện hiệu năng” mơ hồ.

## 4. Ba bước trước khi tối ưu bất kỳ thứ gì

1. **Đo baseline cùng workload và cohort.** Ví dụ Android mid-tier, iPhone đời cũ còn hỗ trợ, release-like builds, hai network profiles, dataset 200 phiếu và 100 ảnh.
2. **Xác định nơi người dùng thực sự chịu chậm.** Startup TTID và thời gian actionable khác nhau; click có feedback nhanh nhưng ảnh mất 2 giây tải vẫn chưa xong.
3. **Định nghĩa guardrails và phương án quay lại.** Nếu memory >budget hoặc account isolation bị lỗi, không release; nếu thông số dao động, chưa kết luận từ một run.

Không bắt đầu bằng “hãy dùng công nghệ X để nhanh hơn”, bởi chưa biết bottleneck có nằm ở code, API, bộ nhớ hay môi trường đo.

## 5. Quan hệ nhân quả: tối ưu thay đổi đường đi của chi phí

~~~mermaid
flowchart TD
    A["Muốn giảm tap-to-content"] --> B{"Chiến lược?"}
    B --> C["Preload trước"]
    B --> D["Cache có giới hạn"]
    B --> E["Giảm payload / lazy load"]
    C --> F["Startup/network/energy có thể tăng"]
    D --> G["Memory/TTL/invalidation tăng"]
    E --> H["Đổi số requests/UX progressive loading"]
    F --> I["Đo lại cả 4 chiều + chất lượng"]
    G --> I
    H --> I
    I --> J{"Hard gates đều PASS?"}
    J -->|"Không"| K["Loại/chỉnh phương án"]
    J -->|"Có"| L["Pareto, cost, rollout và theo dõi"]
~~~

Điều quan trọng là tác động không luôn tuyến tính. Ví dụ cache vừa đủ có thể giảm **đồng thời** jank và bytes nhờ tránh decode/tải lặp, nhưng cache không giới hạn vượt một ngưỡng RAM sẽ dẫn tới OS kill; sau kill, những cold starts tiếp theo **làm perf tổng thể tệ hơn**.

## 6. Bảng tác động của những phương án phổ biến

| Phương án | Có thể cải thiện | Có thể gây hại | Complexity chính |
|---|---|---|---|
| **Lazy initialization** | Cold startup | First-use latency | Ownership, initialization race |
| **Baseline Profile / tối ưu compilation Android** | Startup và hot paths | Build/config/rerun cost | Toolchain, profile generation |
| **Downsample ảnh đúng kích thước** | RAM, frame time, decode | Zoom ảnh chi tiết nếu chọn sai | Size variants, cache key |
| **Bounded memory cache** | Tap/scroll, network bytes | Memory peak và stale data | LRU/TTL/account isolation |
| **Prefetch 2 ảnh tiếp theo** | Next-item latency | Cellular bytes, pin | Cancellation, priority |
| **Prefetch toàn bộ** | Immediate opens | Network/RAM/battery | Queue, stale cache, policy |
| **Offline local-first** | Time-to-local-content, UX khi mất mạng | Stale content risk | Outbox, conflict, cursor |
| **Parallel network requests** | Wall-clock nếu độc lập | Server load, memory, race | Ordering, backpressure |
| **Batch API** | N+1 requests, radio wakeups | Lớn payload/partial failure | Backend contract |
| **Compose/SwiftUI memoization** | Recompute/layout | Stale UI nếu state/key sai | Lifecycle/state invalidation |
| **Native SDK thay bridge đa nền tảng** | Access/performance hot path | Code duplication | Hai implementation/tests |
| **Cross-platform shared business logic** | Consistency/productivity | Bridge/interop/packaging trade-offs | Shared ABI, integration |
| **Làm nhẹ logging** | CPU/storage | Thiếu diagnostic nếu bỏ hết | Sampling/redaction/incident tracing |

**Đánh đổi phụ thuộc use case**: một giải pháp tốt cho gallery ảnh có thể không tốt cho màn nhập liệu nhạy cảm, camera live preview hoặc đồng bộ offline.

## 7. “Độ phức tạp” cần có chỉ số quan sát được

Không có một công thức chung “complexity score”. Dùng **vector bằng chứng**:

| Dimension | Ví dụ metric | Giới hạn của metric |
|---|---|---|
| Code surface | Số module/chỗ sửa, số branches có nghĩa | Dòng code không tự là complexity |
| State space | Số trạng thái cache/permission/network/lifecycle | Không cộng đơn giản để suy test coverage |
| Dependencies | Số SDK mới, native bindings, ABI constraints | Một thư viện tốt có thể giảm total maintenance |
| Migration | Số schema versions, rollback paths | Chỉ đếm migration không đủ để biết rủi ro |
| Test burden | Số required combinations/CI minutes | Flaky tests có thể làm chi phí cao hơn số ca |
| On-call | Incident classes, runbooks, observable traces | Chưa có incidents không chứng minh an toàn |
| Ownership | Ai review iOS/Android/backend, bus factor | “Một owner” có thể là rủi ro |
| Reversibility | Feature flag, rollback duration, data migration | Không phải mọi data migration đảo ngược được |

**Tránh thay complexity bằng số dòng code.** Một phiên bản 20 dòng “smart cache” che nhiều race có thể khó kiểm hơn 60 dòng thuần trạng thái với invariants rõ.

## 8. Phân biệt giá trị kỹ thuật và chi phí tổ chức

Một phương án có thể tiết kiệm 200 ms cho 2% phiên nhưng tiêu tốn nhiều tuần backend, QA và review security. Để đánh giá:

- **Độ phủ:** bao nhiêu % người dùng/phiên đi qua code path?
- **Cường độ lợi ích:** cải thiện P50, P95 hay P99? Có giảm lỗi hay chỉ đẹp average?
- **Chi phí ban đầu:** dev-days, API contract, migration, thiết bị kiểm thử.
- **Chi phí lặp lại:** CI, test flakiness, support, on-call, dependencies.
- **Rủi ro dư:** data staleness, account leak, rollback risk.
- **Cơ hội khác bị hoãn:** thay vì tối ưu 100 ms, team có thể xử lý crash trên low-RAM devices.

Có thể lập **cost-benefit** để ưu tiên backlog, nhưng bảo mật/đúng dữ liệu vẫn là điều kiện loại trừ trước mọi phép tính điểm.

## 9. Đơn vị phải rõ mới so được

Ví dụ:

- Startup và interaction: **ms**, P50/P95/P99, phân biệt cold/warm/hot.
- Frames: **jank %** theo tool, số frames và refresh rate; không coi FPS average tương đương.
- Network: **encoded response KiB**, request count/**một logical refresh**, bytes retransmitted, P95 client latency.
- Memory: **Android PSS/heap/graphics**, **iOS physical footprint** (khác định nghĩa), peak/steady/retained.
- Energy: mAh/Wh hoặc **hệ số tương đối được đo trong cùng protocol**, không suy pin chỉ từ CPU.
- Complexity: dev-days, test-case count, ongoing maintenance hours, incident MTTR; ghi phạm vi.
- Quality: crash-free sessions, lost-intent incidents, 401/403 paths, accessibility completion rate.

**Không gộp Android PSS và iOS physical footprint** thành một xếp hạng “iOS ít RAM hơn” nếu cách đo/OS workload không cùng cơ sở. So ứng viên **trong mỗi platform/cohort**, sau đó mới cân nhắc tổng chi phí sản phẩm.

## 10. Theo dõi cùng một quyết định qua nhiều phiên bản

Một trade-off không kết thúc khi PR được merge:

~~~text
Proposal → Hypothesis → Budget/guardrail approval
  → Experiment build & controlled measurement
  → Decision record: adopt/reject/hold
  → Canary by cohort + server feature flag
  → Telemetry and incident checks
  → Keep / rollback / revise
  → Review technical debt and docs
~~~

**Cần giữ decision ID xuyên suốt:** PR, benchmark run, backend traces, rollout cohort, issue, owner và quyết định. Nếu chỉ có bảng “đã giảm 18% startup” tại ngày merge, ba tháng sau không ai biết cache policy đã đổi, ROI thực ra thế nào và vì sao memory tăng.

## 11. Nguyên tắc Pareto: trước tiên loại phương án bị chi phối

Phương án X **chi phối (dominates)** Y nếu X **không tệ hơn Y ở tất cả mục tiêu đang xét**, và **tốt hơn ít nhất một mục tiêu**, với dữ liệu và điều kiện đủ tin cậy. Những phương án không bị chi phối tạo nên **Pareto frontier**.

Ví dụ hai phương án hợp lệ cùng cohort:

| Candidate | Tap P95 ↓ | Memory peak ↓ | Bytes ↓ | Complexity ↓ |
|---|---:|---:|---:|---:|
| A | 360 ms | 170 MiB | 180 KiB | 3 dev-days |
| B | 390 ms | 175 MiB | 190 KiB | 5 dev-days |

A tốt hơn ở mọi chiều, nên **A chi phối B** trong tập metrics này (nếu cùng quality constraints, cùng độ chắc chắn). Nhưng nếu B cho ảnh sắc nét hơn hoặc A có crash bug chưa được đo, kết luận đó không hợp lệ: **chưa đủ mục tiêu/quality evidence**.

Pareto frontier không tự chọn một phương án duy nhất; nó chỉ giúp bỏ các lựa chọn kém hơn trong cùng điều kiện.

## 12. Mô hình weighted score chỉ sử dụng sau hard gates

Sau khi đã loại những phương án không đạt bảo mật/ổn định, có thể so **soft objectives** bằng điểm chuẩn hóa minh bạch.

Ví dụ:

\[
\text{score}(a) = 0.40P(a) + 0.25M(a) + 0.20N(a) + 0.15C(a),
\]

trong đó điểm con nằm trong 0–100, cao là tốt, lần lượt biểu diễn performance, memory, network, complexity. Đây là **trọng số giả định** cho một quyết định sản phẩm, không phải công thức Android/iOS.

Nhược điểm:
- Các điểm con có thể chủ quan hoặc quy đổi không đúng đơn vị.
- Điểm tổng che mất một metric cực tệ khi thiếu hard gate.
- Thay trọng số có thể đảo thứ hạng.
- Không biểu diễn confidence interval, blast radius hay thay đổi hành vi thật ngoài lab.

**Dùng weighted score để thảo luận, không để “bỏ phiếu” che sự cố.** Đính kèm bảng raw metrics, gates, độ tin cậy và lý do chọn.

## 13. Chốt giả thuyết và mốc so sánh trước benchmark

Một đề xuất tốt có thể viết như sau:

> **Giả thuyết H-IMG-07:** Thay decode ảnh full-size bằng thumbnail theo kích thước hiển thị sẽ giảm P95 `open_photo` ít nhất 15%, giảm peak memory, không làm giảm khả năng đọc chi tiết biên bản, không tăng request count và không thêm rủi ro account/cache isolation.

Từ đó xác định:
- **Primary metric:** P95 `tap_to_photo_actionable` trên Android mid và iPhone đời cũ riêng.
- **Secondary metrics:** frame jank, memory peak/retained, network bytes, startup.
- **Quality guardrails:** full-resolution vẫn có đường mở khi cần kiểm chi tiết; không nhầm ảnh/account; 0 data-loss/privacy defect.
- **Complexity estimate:** số components mới, quy tắc cache invalidation, migration, QA overhead.
- **Cohort/protocol:** app build, toolchain, dataset, account, network, thermal, startup mode và number of repetitions.
- **Decision window:** khi nào thu kết quả, ai sign off, khi nào re-evaluate.

**Không sửa ngưỡng sau khi xem dữ liệu.** Nếu cần đổi mục tiêu vì sản phẩm đã thay scope, tạo version policy mới và ghi lý do, không ghi đè baseline cũ.

## 14. Đo performance bằng **phân phối**, không bằng một lần cảm nhận

Một measurement card tối thiểu:

~~~yaml
decisionId: OPT-PHOTO-2026-12
scenario: "open_and_close_photo_100_times"
metric: "tap_to_photo_actionable"
unit: ms
stat: "p95_nearest_rank"
minimumSamples: 120
buildPair: "baseline_vs_candidate_release_like"
platform: "android"
cohort: "mid_60hz_api35"
network: "LAB_WIFI_40ms_rtt"
dataset: "fixture_photos_100"
owner: "Android performance lead"
guardrails:
  accountIsolation: "PASS"
  noDataLoss: "PASS"
  peakMemoryMiBMax: 200
  encodedBodyKiBMax: 220
  crashCriticalCount: 0
~~~

Đây là **mẫu tài liệu**, không phải cấu hình phải lưu. `p95_nearest_rank` nghĩa là với n=120, giá trị thứ `ceil(0,95×120)=114` sau sắp xếp tăng. P95 có thể dao động theo device/thermal, nên **mỗi điểm dữ liệu phải gắn cohort**.

### Không so kết quả khi protocol khác

- Baseline ở debug APK, candidate trên release-like APK.
- Android baseline 60 Hz, candidate 120 Hz.
- Một lần test có cache nóng, lần khác cache lạnh.
- Baseline Wi-Fi ổn định, candidate mạng cellular yếu.
- iPhone baseline chạy khi nhiệt độ bình thường, candidate đã thermal throttling.
- Backend fixture có 100 ticket ở baseline, 1.000 ticket ở candidate.

Các cặp trên có confounder; **INSUFFICIENT_EVIDENCE** cho kết luận nhân quả, không tự tuyên cải thiện/thoái lui.

## 15. Đo Android theo đúng lớp hiệu năng

| Lớp | Công cụ thường dùng | Điều đo |
|---|---|---|
| Startup | `MacrobenchmarkRule`, `StartupTimingMetric` | TTID/TTFD theo khả năng marker của app |
| Frames/scroll | `FrameTimingMetric`, Perfetto FrameTimeline, JankStats | Jank/missed deadlines, thread activity |
| CPU/render | Android Studio CPU Profiler, Perfetto | Main/render thread hot paths |
| Heap/native/graphics | Memory Profiler, heap dump, memory stats | Allocations, retained references, PSS/peak |
| Network | OkHttp `EventListener`, request metrics, proxy staging | DNS/TLS/request/body timings, bytes |
| Energy | Android Studio Power Profiler/battery stats theo hỗ trợ | Radio/CPU/sensor/background power |

`TTID` và `TTFD` không phải cùng mốc; nếu màn hình đầu chỉ là skeleton, frame đầu nhanh **không chứng minh** phiếu dùng được. `reportFullyDrawn()`/`ReportDrawnWhen` cần gắn với nội dung **thực sự actionable**, không gọi sớm để làm số đo đẹp.

**Chỉ các metric có cùng định nghĩa** mới được so baseline/candidate. Không lấy Java heap peak để phản bác số PSS của cùng app rồi gọi profiler sai.

## 16. Đo iOS và tránh tương đương giả với Android

| Lớp | Công cụ thường dùng | Lưu ý |
|---|---|---|
| Launch | XCTest `XCTApplicationLaunchMetric`, Instruments launch | Metric không đồng nhất Android TTID/TTFD |
| UI responsiveness | Instruments Time Profiler, Animation Hitches; `XCTHitchMetric` khi hỗ trợ | Xem đúng gesture/cohort |
| Custom user journey | `OSSignposter`, app-defined timestamps | Mốc bắt đầu/kết thúc phải đúng |
| Network | `URLSessionTaskMetrics`, delegate callback, server trace ID | Một logical request có thể có redirects/cache |
| Memory | Allocations, Leaks, Memory Graph, process footprint, jetsam diagnostics | Khác Android PSS/Java heap |
| Production | Xcode Organizer, MetricKit theo SDK hiện hành | Có thể thiếu mẫu/đến trễ |

**Không tối ưu bằng cách ẩn một request khỏi telemetry.** Nếu URLSession tự cache hoặc background transfer, phải định nghĩa rõ “bytes on wire”, “encoded response bytes”, “content downloaded once” và “received bytes across retries”.

`XCTMemoryMetric` hay benchmark memory trong một test target không tự động phản ánh **peak footprint của app process**; cần công cụ và workload đúng.

## 17. Metrics chất lượng đi cùng performance

Đừng chỉ đặt latency và memory:

| Guardrail chất lượng | Cách kiểm | Vì sao không thể trade |
|---|---|---|
| **Account isolation** | A logout, B login; cache/deeplink/late response không thấy dữ liệu A | Privacy/security |
| **Offline durable save** | DB entity+outbox commit, process death/relaunch, retry same opId | Data integrity |
| **Backend authorization** | 401/403 vẫn được kiểm khi cache nhanh hơn | Server-side access control |
| **Correctness/staleness** | Version/ETag, no stale overwrite; UI ghi chú stale | Không báo sai |
| **Accessibility** | TalkBack/VoiceOver/Dynamic Type hoàn thành tác vụ | Inclusive UX |
| **Stability** | Crash-free, ANR/hang, OOM/jetsam reports | Reliability |
| **Concurrency** | Cancellation, late callback, double-submit, task ownership | Không race/double effect |
| **Privacy** | Không log ảnh, vị trí, note, token; retention đúng | Compliance/security |
| **Energy** | Không polling hoặc preload vô hạn; battery checks | Tác động thực tế tới thiết bị |

**Một hard gate fail = không chấp thuận phương án đó**. Không được dùng “latency giảm 30%” để hợp thức hóa việc backend 403 không còn được kiểm.

## 18. Complexity có thể lượng hóa đủ để ra quyết định

Một **complexity register** nên có:

~~~text
Change: bounded image cache v2
Components affected:
  Android image repository, lifecycle listener, test seam
  iOS image loader, NSCache ownership, memory-warning observer
  backend thumbnail variant API (unchanged schema)

New states:
  MISS, LOADING, READY, STALE, ERROR, CANCELLED
New invariants:
  ownerScope inside cache key
  cached item not shown after logout
  no request after screen owner is disposed

Maintenance:
  2 platform implementations, 8 regression tests each,
  one runbook, one feature flag, one rollback condition.
Estimated ongoing cost:
  developer-days/quarter = agreed estimate, not a stopwatch fact.
~~~

Thực tế **các giá trị estimate cần được review**; nếu không có dữ liệu lịch sử, ghi “low confidence” và yêu cầu spike/prototype. Complexity register giúp nhận ra một tính năng hiệu năng có thể tạo thêm nhiều trạng thái cần QA.

### Đừng cộng độ phức tạp theo kiểu vô nghĩa

Số branches hay modules là tín hiệu, không phải một điểm khách quan. Nên dùng các khoảng `Low/Medium/High` có bằng chứng và nhờ reviewer chéo nêu:
- Có bao nhiêu nguồn sự thật?
- Có bao nhiêu lifecycle/cancellation paths?
- Điều gì xảy ra sau process death, logout, permission revocation, disk full?
- Có thể canary/rollback không?
- Team có hiểu được trong 6 tháng nữa không?

## 19. Quy tắc ưu tiên cho một quyết định thiết kế

Một trình tự tránh “tối ưu nhưng làm sai”:

~~~mermaid
flowchart TD
    A["Đề xuất phương án"] --> B["Kiểm security/correctness/accessibility"]
    B --> C{"Hard quality PASS?"}
    C -->|Không| D["Loại, sửa, hoặc giữ HOLD"]
    C -->|Có| E["Kiểm perf/network/memory/energy budgets"]
    E --> F{"Đủ mẫu và trong budget?"}
    F -->|"Không đủ"| G["INSUFFICIENT_EVIDENCE: đo lại"]
    F -->|"Vượt hard gate"| D
    F -->|Có| H["Pareto + complexity + ongoing cost"]
    H --> I["Canary with rollback and owner"]
    I --> J["Quan sát production + re-evaluate"]
~~~

**“Không đủ dữ liệu” không phải PASS cũng không tự là FAIL.** Nếu cần release gấp, người có thẩm quyền phải chấp nhận rủi ro theo quy trình được định nghĩa, nhưng không được sửa nhãn kiểm thử thành “đã chứng minh” khi chưa có evidence.

## 20. Feature flag và kill switch không thay thế rollback dữ liệu

Feature flag phù hợp với:
- Bật/tắt aggressive prefetch.
- Đổi dung lượng memory/disk cache có mức trần.
- Chuyển sang image loader cũ khi memory spike.
- Tắt hiệu ứng animation/phần trang trí gây jank.
- Thử thuật toán dedup requests nhưng vẫn giữ API contract.

Flag **không tự đảo ngược**:
- DB schema migration destructive đã xóa drafts.
- Backend mutation đã commit.
- Ảnh nhạy cảm đã cache/log sai nơi.
- Phiên bản app cũ không hỗ trợ schema mới.

**Đừng ghi “rollback in 1 minute” chỉ vì có remote config**. Cần thử flag propagation (bao gồm offline), state cleanup và đường khôi phục thật.

## 21. Trade-off khởi động: eager init và lazy init

Tối ưu cold launch thường có ba hướng:
1. **Giảm công việc bắt buộc** trước first frame: không khởi tạo SDK không cần để render màn hình đầu.
2. **Đổi thứ tự công việc**: auth/session và local DB tối thiểu trước, analytics/prefetch sau.
3. **Thực hiện song song có kiểm soát** những bước độc lập, không tạo race hoặc tăng peak RAM.

| Lựa chọn | Có lợi | Nguy cơ |
|---|---|---|
| Eager init mọi SDK | Hạn chế delay first use | Cold start, memory, battery |
| Lazy init SDK camera khi user mở | Cold startup nhanh | Camera first-use latency/permission race |
| Prewarm thumbnail ít mục | Scroll đầu mượt | Network/RAM/energy |
| Prefetch tất cả thumbnails lúc launch | Có thể mở rất nhanh | TTFD, mobile data, device heat |
| Defer config không thiết yếu | Cold launch nhanh hơn | Flag/config state bị cập nhật muộn |

**Kiểm cả cold launch và first-use latency.** Một thay đổi chuyển 400 ms từ startup sang lần mở camera đầu tiên có thể là hợp lý hoặc gây hại, tùy hành trình sản phẩm.

## 22. Trade-off tương tác: responsiveness vs throughput

Một trang có thể tối ưu throughput bằng cách xử lý batch lớn, nhưng UI lại không nhận touch kịp:

- Giữ main/UI thread cho input/render; parse/DB/network sang công việc phù hợp.
- Không submit một `Task`/coroutine dài không có cancellation/ownership theo screen.
- Áp dụng debounce cho gõ tìm kiếm, nhưng không trì hoãn các action an toàn cần feedback.
- Với list 200/2.000 items, dùng lazy layout và stable IDs, không re-render tất cả trên một frame.
- Đo `tap-to-feedback` tách `tap-to-actionable`, tránh báo thành công trước API receipt.

Một nút đổi màu trong 50 ms nhưng thao tác lưu phiếu bị treo vô hạn là **feedback nhanh, completion thất bại**. Budget phải có cả terminal/error paths.

## 23. Trade-off mạng: cache, batching, đồng thời và retry

Ví dụ mở danh sách gồm 3 requests cần thiết và một số ảnh:
- Cache tốt giảm lần gọi lại, nhưng cần invalidation khi server revision thay đổi.
- Batch giúp giảm N+1, nhưng response quá lớn có thể gây memory spike/parse chậm.
- Gửi 5 requests song song có thể giảm wall-clock trên Wi-Fi nhưng gây nghẽn cellular và server 429.
- Prefetch giúp người dùng mở nhanh nếu họ thật sự bấm; nếu họ không bấm, toàn bộ bytes/pin đã lãng phí.
- Retry đúng làm tăng request count trong những lần lỗi, nhưng mất idempotency làm tăng **business effects** là bug.

Vì vậy một quyết định cần báo **logical operations, physical attempts và committed effects** riêng; không đánh đồng số lần HTTP gửi với số phiếu được thay đổi.

## 24. Trade-off bộ nhớ: chất lượng ảnh vs khả năng sống của app

Ví dụ một bitmap RGBA 4.000×3.000:

\[
4000 \times 3000 \times 4 = 48{,}000{,}000\ \text{bytes}
\approx 45.78\ \text{MiB}.
\]

File JPEG 2 MiB không biểu diễn chi phí decoded RAM 45,78 MiB (chưa kể copies/GPU). Nếu preload 10 ảnh full-size, chỉ decoded buffers lý thuyết đã khoảng 457,8 MiB. Điều đó không đồng nghĩa peak PSS/footprint tăng chính xác 457,8 MiB vì memory mapping/lifetime/copies, nhưng cho thấy rủi ro.

Giải pháp thực tế:
- Tạo thumbnail theo kích thước hiển thị.
- Hạn chế concurrently decoded images, downsample trước cache.
- Dùng `LruCache`/`NSCache` có capacity policy.
- Gắn cache key với `accountScope + mediaId + variant + revision`.
- Không giữ Activity/UIViewController qua singleton callback.
- Kiểm low-memory, background/foreground, logout và memory warning.

**Một cache tăng hit rate nhưng gây Android low-memory kill/iOS jetsam** có thể khiến user phải cold start nhiều hơn; chỉ số tap-to-photo của những lần app còn sống không phản ánh toàn bộ UX.

## 25. Trade-off pin và nền: “nhanh hơn” không phải luôn polling nhiều hơn

Android WorkManager, iOS BackgroundTasks/URLSession có cơ chế scheduling khác nhau. OS không bảo đảm công việc chạy ngay ở giây mong muốn. Nếu tăng polling từ mỗi 15 phút xuống 15 giây:

- Có thể làm freshness trung bình giảm khi app thực sự foreground, nhưng
- Tăng radio wakeups, network traffic, battery drain,
- Không bảo đảm được khi app background/Doze/suspended,
- Gây request storms trên backend,
- Tăng complexity của retry/cancellation/session generation.

**Chọn event-driven sync/opportunistic refresh**, policy network/battery-aware và giới hạn nếu business chấp nhận. Test không được viết `sleep(15s) ⇒ đã sync`; kiểm local outbox/receipt và khả năng phục hồi theo event.

## 26. Chỉ số hiệu năng nên có “điểm xác nhận giá trị”

Một **metric map** cho hành trình mở ảnh:

~~~text
User tap photo #42
  → UI visual feedback         (tap-to-feedback)
  → cache lookup, account check
  → local thumbnail decode     (time-to-preview)
  → optional network fetch     (bytes, call count)
  → full-res requested explicitly for inspection
  → render matching revision   (time-to-actionable)
  → screen closed
  → memory reclaimed/bounded   (retained/peak after cycle)

Quality checks:
  right account and photo ID
  no stale image silently presented as current
  no blocked UI/lifecycle leaked jobs
  screen reader knows loading/error/retry
~~~

Nếu chỉ đo thời điểm thumbnail mờ hiển thị rồi gọi “ảnh đã tải xong”, người dùng có thể không đọc được chữ trong biên bản. Cần định nghĩa **actionable quality** theo nhu cầu sản phẩm, không thuần “pixel xuất hiện”.

## 27. Android Kotlin: bounded bitmap cache gắn với tài khoản

Ví dụ sau dùng `android.util.LruCache` để cho thấy cache có **giới hạn dung lượng** và key chứa identity/version. Đây là mẫu minh họa; image loading production thường nên dùng thư viện phù hợp (Coil/Glide/Picasso tùy stack) với cache/resize/cancellation đã được kiểm, thay vì xây decoder mới không cần thiết.

~~~kotlin
import android.graphics.Bitmap
import android.util.LruCache

data class PhotoCacheKey(
    val accountScope: String,
    val mediaId: String,
    val serverRevision: Long,
    val targetWidthPx: Int,
    val targetHeightPx: Int
) {
    fun stableKey(): String = listOf(
        accountScope,
        mediaId,
        serverRevision.toString(),
        targetWidthPx.toString(),
        targetHeightPx.toString()
    ).joinToString("|")
}

class ScopedBitmapCache(
    maxCacheMiB: Int
) {
    init {
        require(maxCacheMiB > 0)
    }

    private val cache = object : LruCache<String, Bitmap>(
        maxCacheMiB * 1024
    ) {
        override fun sizeOf(
            key: String,
            value: Bitmap
        ): Int {
            // LruCache đơn vị KiB; tối thiểu 1 KiB.
            return (value.allocationByteCount / 1024)
                .coerceAtLeast(1)
        }
    }

    fun get(key: PhotoCacheKey): Bitmap? =
        cache.get(key.stableKey())

    fun put(key: PhotoCacheKey, bitmap: Bitmap) {
        cache.put(key.stableKey(), bitmap)
    }

    fun clearForLogout() {
        cache.evictAll()
    }

    fun sizeKiB(): Int = cache.size()
}
~~~

**Không xem giới hạn `LruCache` là giới hạn RAM toàn app**: bitmap có thể còn được reference bởi UI, GPU upload/copies, decoder buffers và thư viện khác. `maxCacheMiB * 1024` cần check overflow ở cấu hình production (nên có bound config). `allocationByteCount` không thay đo Android PSS. `get`/`put` phải dùng key đã xác minh **account hiện hành**; không nhận accountScope từ input thiếu trust rồi trả dữ liệu owner khác.

### Test nên có

- Ảnh #42 của A và B có `mediaId` giống nhau nhưng **không** trả cache của nhau.
- Revision/target size khác tạo key khác.
- Sau logout, `clearForLogout()` được gọi theo policy, bao gồm disk cache nếu có.
- Khi cache over capacity, LRU có thể evict mà ảnh vẫn render được bằng nguồn hợp lệ.
- Memory pressure/low-RAM vẫn không vượt **peak process memory** budget chỉ vì cache có trần.
- Cache decode có lỗi thì UI hiện retry/fallback, không giữ một bitmap sai.

## 28. Android Compose: công việc bất đồng bộ theo ownership màn hình

Một screen mở ảnh cần tránh kết quả muộn của account A cập nhật UI khi user đã chuyển sang B. `LaunchedEffect` theo identity giúp hủy coroutine cũ khi key thay đổi:

~~~kotlin
import android.graphics.Bitmap
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CancellationException

sealed interface PhotoState {
    data object Loading : PhotoState
    data class Ready(val bitmap: Bitmap) : PhotoState
    data class Error(val reason: String) : PhotoState
}

interface PhotoSource {
    suspend fun loadThumbnail(
        accountScope: String,
        mediaId: String,
        widthPx: Int
    ): Bitmap
}

@Composable
fun TicketPhoto(
    accountScope: String,
    mediaId: String,
    source: PhotoSource
) {
    var state by remember(accountScope, mediaId, source) {
        mutableStateOf<PhotoState>(PhotoState.Loading)
    }

    LaunchedEffect(accountScope, mediaId, source) {
        state = PhotoState.Loading
        try {
            val bitmap = source.loadThumbnail(
                accountScope,
                mediaId,
                widthPx = 360
            )
            state = PhotoState.Ready(bitmap)
        } catch (cancelled: CancellationException) {
            // Screen/account đổi: không hiển thị Error giả.
            throw cancelled
        } catch (e: Exception) {
            state = PhotoState.Error("LOAD_FAILED")
        }
    }

    when (val snapshot = state) {
        PhotoState.Loading ->
            CircularProgressIndicator()
        is PhotoState.Ready ->
            Text("Đã có thumbnail phù hợp")
        is PhotoState.Error ->
            Text("Không thể tải ảnh: ${snapshot.reason}")
    }
}
~~~

**Đoạn trên cố ý chưa hiển thị Bitmap** để tập trung lifecycle/state. UI production dùng `Image(bitmap=bitmap.asImageBitmap(), ...)` với semantics/accessibility đầy đủ. `PhotoSource` phải thực hiện decode/network off-main, tôn trọng cancellation và permission/auth, không decode full-size trên UI thread. Nếu có callback SDK không tự hủy khi coroutine bị cancel, phải **guard generation/account identity** ngay trước khi publish kết quả.

### Đánh đổi cần giám sát

`LaunchedEffect` làm giảm late-result leaks nhưng có thể tăng số lần request khi recomposition/key đổi sai hoặc source object được tạo mới ở mỗi frame. Do đó phải dùng **stable dependencies**, đo request count và tránh tạo `PhotoSource()` mới trong Composable mỗi lần recomposition.

## 29. Android: đánh giá response cache bằng trạng thái nghiệp vụ

Một repository tốt thường không trả `Bitmap` đơn thuần mà còn có:

~~~kotlin
sealed interface PhotoLoadOutcome {
    data class Ready(
        val bitmap: Bitmap,
        val mediaId: String,
        val serverRevision: Long,
        val isStale: Boolean,
        val source: Source
    ) : PhotoLoadOutcome {
        enum class Source {
            MEMORY_CACHE, DISK_CACHE, NETWORK
        }
    }

    data object PermissionDenied : PhotoLoadOutcome
    data object UnavailableOffline : PhotoLoadOutcome
    data class Failure(val code: String) : PhotoLoadOutcome
}
~~~

Nếu mục tiêu “preview nhanh khi offline” thì `isStale=true` **có thể chấp nhận** khi UI nói rõ và nghiệp vụ không đòi cập nhật tức thì. Nếu user cần xác minh ảnh phiếu hiện tại trước khi ký, có thể yêu cầu revalidate revision/ETag và không tự xác nhận bằng dữ liệu stale.

**Lợi ích performance có điều kiện:** cache hit rate cao không tự là chất lượng nếu hit vào revision cũ hoặc owner sai. Hãy đo `correct_cache_hit_rate`, `stale_display_events`, `account_isolation_tests`, không chỉ hit%.

## 30. iOS Swift: NSCache giới hạn gần đúng, không phải hard RAM cap

Trên iOS có thể giữ thumbnail đã decode trong `NSCache` và cho hệ thống tự evict khi memory pressure. Ví dụ skeleton trên main actor:

~~~swift
import Foundation
import UIKit

struct PhotoKey: Hashable {
    let accountScope: String
    let mediaId: String
    let revision: Int
    let widthPx: Int

    var cacheString: NSString {
        [
            accountScope,
            mediaId,
            String(revision),
            String(widthPx)
        ].joined(separator: "|") as NSString
    }
}

@MainActor
final class ScopedPhotoMemoryCache {
    private let cache = NSCache<NSString, UIImage>()

    init(approxLimitMiB: Int) {
        precondition(approxLimitMiB > 0)
        cache.totalCostLimit =
            approxLimitMiB * 1024 * 1024
    }

    func get(_ key: PhotoKey) -> UIImage? {
        cache.object(forKey: key.cacheString)
    }

    func put(
        _ image: UIImage,
        for key: PhotoKey,
        estimatedDecodedBytes: Int
    ) {
        cache.setObject(
            image,
            forKey: key.cacheString,
            cost: max(1, estimatedDecodedBytes)
        )
    }

    func clearForAccountChange() {
        cache.removeAllObjects()
    }
}
~~~

**`NSCache.totalCostLimit` là gợi ý evict theo cost, không phải cam kết tuyệt đối về footprint** và cost là do caller cung cấp. Không đo memory budget chỉ bằng `totalCostLimit`; cần Instruments/physical footprint/jetsam diagnostics trên workload thật.

`UIImage` ở đây dùng trên `@MainActor` để tránh sendability/actor crossing không cần thiết trong ví dụ. Việc decode thumbnail thực tế nên dùng **ImageIO/downsampling trên queue phù hợp**, rồi publish result đúng ownership; không giải mã ảnh lớn ngay trong SwiftUI `body` chỉ vì cache API rất ngắn.

## 31. iOS Swift concurrency: tránh late-result và double request

Một view model giữ `Task` và generation để tránh response cũ cập nhật màn hình:

~~~swift
import Foundation
import Combine

protocol PhotoMetadataSource: Sendable {
    func fetchTitle(
        accountScope: String,
        mediaId: String
    ) async throws -> String
}

@MainActor
final class PhotoViewModel: ObservableObject {
    enum State: Equatable {
        case idle
        case loading
        case ready(String)
        case failed(String)
    }

    @Published private(set) var state: State = .idle
    private var task: Task<Void, Never>?
    private var generation = 0

    func load(
        accountScope: String,
        mediaId: String,
        source: any PhotoMetadataSource
    ) {
        generation += 1
        let myGeneration = generation
        task?.cancel()
        state = .loading

        task = Task {
            do {
                let title = try await source.fetchTitle(
                    accountScope: accountScope,
                    mediaId: mediaId
                )
                try Task.checkCancellation()
                guard myGeneration == generation else {
                    return
                }
                state = .ready(title)
            } catch is CancellationError {
                return
            } catch {
                guard myGeneration == generation else {
                    return
                }
                state = .failed("LOAD_FAILED")
            }
        }
    }

    func clearForLogout() {
        generation += 1
        task?.cancel()
        task = nil
        state = .idle
    }
}
~~~

**Đây là skeleton logic metadata, không tải/giải mã ảnh**. `PhotoMetadataSource` phải giữ auth/owner scope, tôn trọng cancellation và backend permissions. Generation guard giúp chống UI update muộn, nhưng **backend vẫn phải trả 403** cho B khi xem media A. Một cancellation của Task local không chứng minh HTTP backend chưa commit.

### Complexity được tăng ở đâu?

- Có `generation`, task ownership, state machine và test cancel/late callback.
- Đổi lại, tránh data leakage và race khi user mở liên tiếp nhiều ảnh rồi logout.
- Quy tắc này có thể giảm incident cost lớn dù thêm vài dòng code; complexity không nên đánh giá theo LOC đơn thuần.

## 32. Bounded prefetch: chọn số lượng dựa trên dự đoán và budget

Một policy ví dụ:

~~~text
When user scrolls ticket list:
  prefetch at most 2 thumbnails beyond visible range
  only on allowed network; honor Data Saver/Low Data Mode
  pause/cancel when screen leaves foreground
  skip if device under memory pressure or remaining cache low
  always key requests by account+mediaId+revision
  never prefetch full-resolution private photos
  bound concurrent requests = 2
  trace bytes, useful-prefetch hit ratio, wasted-prefetch count
~~~

**Điểm mấu chốt:** `useful-prefetch` là prefetch được người dùng thật sự sử dụng trước khi cache bị evict; chỉ số cache hit rate bình thường không phản ánh **bytes bị tải vô ích**. Nếu 70% prefetch không được dùng, workload/ngân sách có thể không phù hợp.

### Thử nghiệm đối chứng

- Cohort A: không prefetch.
- Cohort B: prefetch tối đa 2.
- Cohort C: aggressive 20.

Cùng app build/cấu hình/network/fixture, khác flag; đo latency, bytes, memory, pin, 401/403 và test account switch. Nếu randomization bằng user thay vì session, cố định assignment và tránh spillover cache giữa hai cohorts; nếu không kiểm được, dùng crossover lab có **cache reset rõ**.

## 33. Offline-first: giữ tính đúng khi tối ưu time-to-content

Màn hình hiển thị từ DB local có thể usable trong 100 ms, còn server refresh mất 2 giây. Đó là thiết kế hợp lý nếu app nói đúng **freshness** và giữ intent:

~~~text
Local DB current snapshot available:
  show cached tickets with "Cập nhật lần cuối ..."
  enable local edits if domain policy permits
  local edit + outbox commit atomically

Background/foreground opportunity:
  schedule sync when eligible
  operation transitions PENDING → IN_FLIGHT → ACKED/CONFLICT
  server receipt confirms effect

If offline:
  never show "Đã đồng bộ với máy chủ"
  preserve draft and stable opId across process death
~~~

**Không giảm latency bằng cách chuyển mọi PENDING thành ACKED**. Tính đúng đắn của trạng thái “đã lưu trên thiết bị” vs “đã đồng bộ” là guardrail, dù badge PENDING trông ít “mượt” hơn.

## 34. Tác động của một tối ưu lên startup và memory phải được đo cùng nhau

Ví dụ lựa chọn preload 50 thumbnails khi startup:

- First draw có thể vẫn nhanh nếu preload async; nhưng fully actionable content bị tranh CPU/network.
- Memory peak có thể tăng đủ để OS kill lúc background.
- App nhiều lần cold restart hơn vì mất process, tạo **vòng lặp startup tệ**.
- Network request count tăng trên cellular, Data Saver.
- Complexity tăng vì cần memory pressure callbacks, cancellation, invalidation.

**Cách đo:** cold-start-to-actionable, first-use photo P95, peak/retained memory qua 100 photo opens, requests/bytes per screen, warm-resume success, OS kills, battery usage. Đây là ví dụ **multi-dimensional regression suite**; không có metric đơn nào bao trùm.

## 35. Staged rollout và rollback: theo dõi trade-off ở production

Với phương án đã qua lab gates:

1. **Internal/dogfood:** kiểm build, account scopes, logs redacted, performance traces.
2. **Canary nhỏ:** giới hạn cohort, watch crashes/OOM, stale image, permissions, battery/network costs.
3. **Ramp có kiểm:** tăng tỷ lệ sau mỗi observation window nếu đủ samples, không có hard gate fail.
4. **Halt/disable flag:** khi crash/ANR/jetsam hoặc data/security issue vượt quy định; giữ sự kiện và rollback proof.
5. **Post-release review:** so outcome theo OS/device/network/app version và maintenance work thực tế.

Mỗi bước cần **owner, ngưỡng dừng, nguồn dữ liệu và phản ứng**. “Chưa thấy dữ liệu” là `INSUFFICIENT_EVIDENCE`, không được tự tăng rollout vì dashboard trống. Không phân phối thử nghiệm chứa bypass authorization hoặc rò dữ liệu chỉ để lấy metric.

## 36. Guardrail cảnh báo sớm so với hard release gate

| Tín hiệu | Alert/Watch | Hard stop |
|---|---|---|
| Tap P95 tăng nhẹ | Điều tra khi tăng liên tục nhưng vẫn trong guard | Vượt budget/guard đã duyệt |
| Memory peak gần limit | Giảm rollout, profile | OOM/jetsam nghiêm trọng hoặc vượt hard limit |
| Network bytes tăng 8% | Xem cache/prefetch usefulness | Vượt cellular budget hoặc policy dữ liệu |
| Crash rate tăng theo cohort | Investigate immediate | P0/P1 hoặc ngưỡng incident được duyệt |
| Account leak | Không có vùng “watch” | **STOP, fix và đánh giá tác động** |
| Late data/stale badge | Đo freshness/affected sessions | Sai nghiệp vụ hoặc user-facing misinformation |
| Flaky bench sample | Rerun có evidence | Không đổi run thành PASS khi thiếu mẫu |
| Test-only bypass còn trong release binary | Không chấp nhận watch | Security BLOCK |

**Không cộng dồn alert thành điểm rồi cho phép một hard stop**. Các chỉ số an toàn không “mua bán” với metric tốc độ.

## 37. ADR (Architecture Decision Record) cho tối ưu hiệu năng

Một ADR ngắn, đủ sức bảo trì:

~~~text
ADR ID: PERF-ADR-017
Title: Thumbnail downsampling before decoded-memory cache
Status: Proposed / Accepted / Rejected / Superseded

Context:
  P95 open photo high on Android mid
  memory peak near hard budget
  users need readable evidence at zoom

Options:
  A. do nothing
  B. memory-cache full-resolution
  C. downsample thumbnails + on-demand full-res
  D. prefetch many images

Hard constraints:
  no account data leakage; no lost draft
  performance/memory/network budgets by platform

Evidence:
  benchmark run IDs + tools + raw sample sizes
  device/model/OS/network/cache state
  quality tests and uncertainty

Decision:
  selected option and why, rejected options and why
Trade-offs:
  startup, tap, RAM, bytes, complexity, maintenance
Rollout:
  owner, flags, canary cohorts, rollback policy
Revisit:
  date/event triggering reevaluation
~~~

**ADR không cần dài**, nhưng phải trả lời: “Tại sao hôm nay chấp nhận thêm một cache?” và “Điều kiện nào khiến quyết định không còn đúng?”

## 38. Theo dõi tổng chi phí sau khi triển khai

Một tối ưu có thể làm benchmark PASS nhưng khiến team bị kẹt sửa lỗi:
- Build/test times tăng 25%.
- Cần maintained forks cho Android/iOS.
- CI flaky do timing cache/network.
- Số incident liên quan images tăng.
- On-call khó chẩn đoán vì không có operation ID/cache source.
- Sau API backend nâng cấp, cache invalidation phải sửa ở nhiều nơi.

**Cần theo dõi engineering cost**, nhưng không đo developer productivity bằng số dòng code hoặc commit count. Ghi issue/time spent có phạm vi và confidence; lập cuộc review sau 1–2 release cycles để đánh giá cost thực tế so giả thuyết.

## 39. Khi nào dùng native, khi nào dùng shared/multiplatform?

Vì học phần bao gồm đánh giá giải pháp đa nền tảng, cần phân biệt:

| Phần | Có thể chia sẻ | Cần kiểm native |
|---|---|---|
| Domain state/validation | Kotlin Multiplatform hoặc layer shared nếu phù hợp | Bridge threading, Swift concurrency |
| API client/cache policy | Shared logic có thể giảm duplication | TLS/network stack, platform cache integration |
| Android UI | Compose/Android Views | Frame scheduler, JankStats, startup |
| iOS UI | SwiftUI/UIKit | Scene lifecycle, Instruments, UIKit/SwiftUI |
| Camera/video/sensors | Contract chung | Native permission/session APIs, memory/media |
| Background sync | Intent/outbox semantics | WorkManager vs BGTaskScheduler/URLSession |
| Performance telemetry | Metric IDs/semantics chung | Measurements/OS footprints riêng |

**Không quyết định “native nhanh hơn” hay “cross-platform rẻ hơn” từ định kiến.** Prototype critical path trên device tier thực, kiểm build size, startup, p95, memory, developer effort và test maintenance; lựa chọn theo **bằng chứng**.

## 40. Cách báo cáo trade-off cho người không chuyên kỹ thuật

Thay vì chỉ nói “cache mới tốt hơn”:

> Trên nhóm thiết bị Android trung bình, phương án downsample dự kiến giúp mở ảnh nhanh hơn trong khi giữ peak memory dưới giới hạn; chúng tôi cần xác nhận người dùng vẫn đọc được chữ trên ảnh ở chế độ zoom. Phương án prefetch toàn bộ cho thời gian mở nhanh hơn nhưng tăng bytes/memory và phải thêm xử lý vòng đời nên chưa đủ điều kiện. iPhone được đo và ra quyết định riêng. Bản thử tiếp theo chỉ rollout khi kiểm quyền truy cập, outbox và accessibility đạt, có đường quay lại đã thử.

Báo cáo ngắn nên có: **mốc trước/sau, tác động lên users, guardrails, nguồn đo, độ tin cậy, chi phí sở hữu, owner, next decision**. Không sử dụng ngôn từ “đảm bảo 100% nhanh/không bao giờ crash” khi dữ liệu chỉ từ một test lab.

## 41. Ma trận 80 ca kiểm thử trade-off và theo dõi quyết định

Các ca **TD-01 đến TD-80** là **kế hoạch kiểm thử**, chưa được chạy trong workspace. Mọi ca mặc định `NOT RUN`. Chỉ ghi `PASS` khi có build, OS/device/network, sample counts, actual measurements, oracle, raw trace/CI evidence và owner. Một ca về security/data không được quarantine chỉ vì đôi khi không tái hiện.

| ID | Tình huống | Oracle/hành động |
|---|---|---|
| TD-01 | Đề xuất không có baseline | HOLD/INSUFFICIENT_EVIDENCE |
| TD-02 | Baseline debug, candidate release | Không so trực tiếp |
| TD-03 | Baseline Android 60 Hz, candidate 120 Hz | Tách cohort |
| TD-04 | Startup cold bị gộp với warm | Chặn phân phối P95 sai |
| TD-05 | Android TTID đẹp nhưng TTFD chậm | Không báo actionable giả |
| TD-06 | iOS first draw bị gọi là Android TTID | Chỉnh metric contract |
| TD-07 | Có 20 mẫu trong khi policy cần 120 | INSUFFICIENT_EVIDENCE |
| TD-08 | Frame hitch tập trung lúc mở ảnh | Không dùng average FPS che |
| TD-09 | App main thread decode ảnh lớn | Trace và test jank |
| TD-10 | Perfetto và UI traces khác timestamp base | Correlate clocks rõ |
| TD-11 | LRU cache ownerScope A khác B | Không có cross-account hit |
| TD-12 | Cache key thiếu revision | Phát hiện ảnh cũ |
| TD-13 | Cache key thiếu target size | Không dùng bitmap quá lớn |
| TD-14 | B logout, A late callback hoặc ngược lại | Generation guard |
| TD-15 | Android `LaunchedEffect` source object không ổn định | Không tăng requests không cần |
| TD-16 | Android process death khi đang preload | Phục hồi đúng, không mất draft |
| TD-17 | Android low-memory kill do cache | Bắt memory/stability regression |
| TD-18 | Android cache over capacity | Evict theo policy |
| TD-19 | Android graphics memory vs heap | Không nhầm chỉ số |
| TD-20 | Android Room/outbox rollback khi disk full | Không mất local edit |
| TD-21 | iOS NSCache cost sai ước lượng | Đo footprint thật |
| TD-22 | iOS scene bị huỷ trong lúc load | Cancel/guard đúng |
| TD-23 | iOS `Task` late response sau logout | Không lộ dữ liệu |
| TD-24 | iOS jetsam memory pressure | Đo/recover đúng |
| TD-25 | iOS ImageIO downsample không đúng zoom | Full-res on demand |
| TD-26 | iOS async source không tôn trọng cancel | UI generation guard |
| TD-27 | Native/cross-platform bridge có reentrancy | Concurrency test |
| TD-28 | Shared domain code nhưng OS scheduler khác | Không coi tương đương |
| TD-29 | Thumbnail cache trước/sau account switch | Clear và scope |
| TD-30 | Stale cache không có freshness label | Quality BLOCK |
| TD-31 | GET list bị duplicate observer | Request count regression |
| TD-32 | Prefetch 2 ảnh vs 20 ảnh | Useful-prefetch và wasted bytes |
| TD-33 | Prefetch trên cellular Data Saver | Respect policy |
| TD-34 | Prefetch chạy sau screen dispose | Cancel và bounded |
| TD-35 | Prefetch nhiều ảnh cùng lúc | Concurrency limit |
| TD-36 | 429/Retry-After khi prefetch | Không retry storm |
| TD-37 | Prefetch làm chậm critical API | Priority/backpressure |
| TD-38 | HTTP 304 vs 200 full body | Đếm bytes đúng contract |
| TD-39 | P95 encoded bytes ×n = tổng bytes | Không suy tổng từ percentile |
| TD-40 | GET list response body tăng | Guard network budget |
| TD-41 | Tap-to-feedback nhanh, tap-to-result lâu | Assert cả hai |
| TD-42 | Spinner hiện nhưng server vẫn PENDING | UI không báo ACK giả |
| TD-43 | Server commit và response timeout | Same opId idempotent retry |
| TD-44 | 401/403 bị bỏ qua để giảm latency | Security BLOCK |
| TD-45 | Conflict 409/412 bị tự ghi đè | Data correctness BLOCK |
| TD-46 | Offline draft/outbox bị evict như cache | Data loss BLOCK |
| TD-47 | Disk cache chứa ảnh riêng tư không mã hóa đúng | Privacy BLOCK |
| TD-48 | Media preview mờ, zoom không đọc được | Quality guard FAIL |
| TD-49 | Màn hình reader không có loading/error label | Accessibility BLOCK |
| TD-50 | Reduce Motion bị ảnh hưởng bởi animation optimization | A11y regression |
| TD-51 | Cache làm startup chậm hơn | Startup budget guard |
| TD-52 | Lazy-init làm first camera use chậm | First-use budget guard |
| TD-53 | Eager init làm battery tăng | Energy/cohort guard |
| TD-54 | Fast launch do preload backend sai account | Security BLOCK |
| TD-55 | Android memory PSS vs iOS footprint | Hai verdict riêng |
| TD-56 | Cache hit rate cao nhưng chứa revision cũ | Correctness > hit rate |
| TD-57 | Quality PASS nhưng peak RAM vượt limit | Performance hard BLOCK |
| TD-58 | Tap nhanh nhất nhưng rò owner scope | Loại trước weighted score |
| TD-59 | Phương án 1 chi phối phương án 2 | Pareto test đúng |
| TD-60 | Hai phương án mỗi bên tốt một số chiều | Cùng frontier |
| TD-61 | Weighted score đảo hạng khi đổi trọng số | Sensitivity documented |
| TD-62 | Rubric 0–100 không được giải thích | Decision HOLD |
| TD-63 | Complexity chỉ tính LOC | Đo state/dependency/test burden |
| TD-64 | Một dependency mới không có owner | HOLD/assess risk |
| TD-65 | Estimate dev-days không có confidence | Ghi uncertainty/spike |
| TD-66 | Sửa cache nhưng thêm 20 test cases | Theo dõi test cost |
| TD-67 | ADR không có rejected options | Không đủ decision trace |
| TD-68 | CI benchmark invalid thermal/device | Rerun, không PASS giả |
| TD-69 | Rerun benchmark đến khi xanh | Giữ first-run + root cause |
| TD-70 | RC không có đủ hardware tier | INSUFFICIENT_EVIDENCE |
| TD-71 | Flag enable từ server khi offline | Fallback/cached config policy |
| TD-72 | Tắt flag sau khi schema destructive migration | Không hứa rollback |
| TD-73 | Canary 1% insufficient usage | Không ramp mù |
| TD-74 | Canary OOM/jetsam tăng theo build | Halt/flag/incident |
| TD-75 | Canary A→B privacy leak | STOP, điều tra tác động |
| TD-76 | Crash-free tăng nhưng battery giảm nặng | Multi-dimensional guard |
| TD-77 | Số requests giảm nhưng bytes tăng | So network cả hai |
| TD-78 | Android và iOS khác metric source | Platform-specific go/no-go |
| TD-79 | Product yêu cầu đổi trọng số sau số đo | Version policy, không rewrite history |
| TD-80 | Không có bằng chứng code/test chạy | NOT RUN, không ghi PASS |

### Ưu tiên khi triển khai

- **Correctness/security first:** TD-11–14, TD-20, TD-23, TD-30, TD-43–49, TD-54, TD-58, TD-75.
- **Performance/resource budgets:** TD-01–10, TD-17–19, TD-31–42, TD-51–57.
- **Decision governance:** TD-59–80 và cost/rollout register.
- Test riêng Android/iOS khi metric/API khác; `NOT APPLICABLE` phải có lý do, không đếm như PASS.
- Test matrix là **coverage plan**, không phải chứng cứ tự động khi một hồ sơ chỉ viết xong.

## 42. Tình huống thực hành: chọn tối ưu ảnh cho RC-03

### 42.1. Phạm vi và dữ kiện nền

Đây là **một tình huống liên tục, hoàn toàn giả định**, dùng cho phép tính, không phải số đo production. Thời điểm theo **Asia/Ho_Chi_Minh (UTC+7)** ngày **15/12/2026**.

Ứng dụng **Phiếu hiện trường** có tính năng mở 100 ảnh trong một tập 200 phiếu. Nhóm chuẩn bị RC-03, so năm cấu hình độc lập **trong cùng protocol**, không áp các cấu hình chồng lên nhau:

- **B0 — Baseline:** loader hiện tại, hai GET list trùng do observer, ảnh decode quá lớn.
- **B1 — Dedup + downsample:** loại duplicate GET, thumbnail theo kích thước hiển thị, full-resolution theo yêu cầu, cache theo account và revision.
- **B2 — Aggressive prefetch 20:** tạo tối đa 20 request ảnh lúc vào list, decode/cache nhiều ảnh trước, chất lượng zoom vẫn đúng nhưng tốn RAM/bytes.
- **B3 — Full-res cache không scope:** tốc độ mở ảnh nhanh nhất, nhưng key chỉ dùng mediaId và **bị phát hiện có thể trả ảnh A dưới B**.
- **B4 — B1 + bounded prefetch 2:** giữ dedup/downsample, prefetch 2 thumbnails kế tiếp khi đủ điều kiện; có cancellation và account guard.

**Thiết bị/công cụ:**

| Biến | Android D | iPhone I |
|---|---|---|
| Target | `3.2.0-rc03`, Android API 35, mid-tier 60 Hz | `3.2.0-rc03`, iOS 18, iPhone đời cũ còn hỗ trợ 60 Hz |
| Startup | P95 `cold_start_to_actionable` | P95 app-defined `cold_to_actionable` |
| Photo | P95 `tap_to_photo_actionable` | P95 theo iOS signpost |
| Memory | Peak Android app PSS | Peak iOS physical footprint |
| Rendering | Jank rate theo Android frame tool | Hitch/jank rate theo iOS tool |
| Network | P95 client GET latency; encoded body bytes trên list journey | Định nghĩa tương ứng được ghi riêng |
| Sample | 120 timings/metric, 1.000 frames, 10 memory passes, 120 list journeys mỗi candidate | Cùng minimums và test scope |

**Chú ý:** Android PSS/iOS footprint, TTID/iOS launch có thể khác định nghĩa. Vì vậy **không so Android D “tốt hơn” iPhone I dựa vào số tuyệt đối**, chỉ xét candidate vs baseline và budget trên từng platform.

### 42.2. Các quy tắc quyết định đã ký trước khi đo

Các con số này là **giới hạn đào tạo**, không phải chính sách Google/Apple:

| Gate | Android D | iPhone I | Nghĩa |
|---|---:|---:|---|
| `ST` Cold-to-actionable P95 | ≤2.700 ms | ≤2.500 ms | Hành trình khởi động hoàn chỉnh |
| `TP` Tap-to-photo P95 | ≤500 ms | ≤500 ms | Đọc được preview đúng |
| `JK` Jank/hitch rate | ≤3,0% | ≤3,0% | 1.000 frames, tool riêng |
| `NL` GET list client latency P95 | ≤900 ms | ≤900 ms | `LAB_WIFI` |
| `NB` Encoded bytes/list journey P95 | ≤220 KiB | ≤220 KiB | Gồm thumbnail prefetch do list kích hoạt |
| `NQ` HTTP requests/list journey | ≤5 | ≤5 | Gồm GET list/config/images list-driven |
| `ME` Peak memory | ≤200 MiB PSS | ≤180 MiB footprint | 10 workload passes |
| `EN` Relative energy index | ≤110 | ≤110 | Baseline=100 mỗi platform |
| `SAFE` | 0 critical privacy/data/a11y defect | Như Android | Có zoom đọc rõ, owner isolation, no lost draft |

**Nguyên tắc:** mọi gate ở bảng đều là **HARD** cho RC-03; không có quy tắc cộng điểm để bù bất kỳ gate đỏ. `EN` là chỉ số tương đối **đã đo theo một protocol năng lượng cố định trong fixture**; không suy mAh/Wh thực từ giá trị 99. Với P95, n≥120; JK n≥1.000 frames; ME n≥10 passes; nếu thiếu mẫu, ghi `INSUFFICIENT_EVIDENCE`.

**Không áp guard regression +10% cho mọi metric trong bài này** — đó là một policy khác. Ở đây chỉ có ngưỡng tuyệt đối cùng quality guards. Người học không được tự thêm threshold từ bài khác để thay kết quả.

### 42.3. Điểm số và ngân sách triển khai

- Soft decision sau hard gates: điểm `P` (perf UX), `M` (memory), `N` (network/energy), `C` (complexity/support), thang **0–100 cao là tốt**, rubric do review team chốt trước experiment.
- Trọng số mặc định: `P=0,40`, `M=0,25`, `N=0,20`, `C=0,15`.
- Dev-days là **tổng công sức hai nền tảng** ước lượng, không phải thời gian lịch chắc chắn; nguồn đo complexity còn có required tests/ops states.
- Team có tối đa **16 dev-days** trong khung RC, tất cả phương án đều nằm dưới nếu xét estimate; khi quá giới hạn phải chuyển release/scope hoặc phê duyệt lại.
- **Tính hard gates trước weighted score.** Rubric có tính chủ quan; muốn chuyển trọng số phải version decision policy và chạy sensitivity analysis.

### 42.4. Dữ liệu benchmark Android D

| Option | ST ms | TP ms | JK % | NL ms | NB KiB | NQ calls | ME MiB PSS | EN index |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **B0** | 2.200 | 650 | 4,5 | 820 | 180 | 5 | 155 | 100 |
| **B1** | 2.150 | 470 | 2,8 | 760 | 160 | 3 | 160 | 92 |
| **B2** | 2.750 | 300 | 2,2 | 940 | 850 | 23 | 235 | 135 |
| **B3** | 2.450 | 260 | 1,8 | 860 | 600 | 5 | 290 | 120 |
| **B4** | 2.180 | 390 | 2,4 | 800 | 200 | 5 | 175 | 99 |

### 42.5. Dữ liệu benchmark iPhone I

| Option | ST ms | TP ms | JK % | NL ms | NB KiB | NQ calls | ME MiB footprint | EN index |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **B0** | 2.100 | 610 | 4,0 | 840 | 175 | 5 | 145 | 100 |
| **B1** | 2.070 | 465 | 2,7 | 790 | 158 | 3 | 150 | 93 |
| **B2** | 2.550 | 295 | 2,1 | 910 | 820 | 23 | 205 | 130 |
| **B3** | 2.380 | 255 | 1,8 | 850 | 580 | 5 | 250 | 118 |
| **B4** | 2.120 | 385 | 2,3 | 820 | 198 | 5 | 168 | 98 |

Mọi giá trị P95 trong bảng là **tổng hợp giả định đã cung cấp**, không có raw 120 samples; không tự sinh P99/CI. Peak memory là **cực đại** 10 lượt workload, không phải P95. Các ứng viên đo **độc lập** với fixture reset, cache state và profile mạng giống nhau; không được cộng values của B1+B4 để ra cấu hình mới.

### 42.6. Kết quả chất lượng và ước lượng complexity

| Option | Account/data/a11y quality | Dev-days (cả hai OS) | Required new regressions | Ghi chú vận hành |
|---|---|---:|---:|---|
| B0 | PASS quality, nhưng có perf regressions | 0 | 0 bổ sung | Existing loader, no migration |
| B1 | PASS | 8 | 12 | Bounded cache, scope/revision keys |
| B2 | PASS functional tests | 13 | 18 | Prefetch queue, cancellation, pressure |
| **B3** | **FAIL account isolation A→B** | 6 | 10 | Cache key thiếu owner |
| B4 | PASS | 15 | 20 | Prefetch 2, policy, lifecycle/ops traces |

**B3 FAIL là bằng chứng test xác nhận trong fixture**, không phải một giả thuyết; phải loại dù TP tốt nhất. B2 có quality PASS nhưng không đạt nhiều hard performance/resource gates. B0 quality PASS không có nghĩa được phát hành khi TP/JK fail.

### 42.7. Weighted score đã review trước khi xem kết quả

Chỉ dùng các điểm chuẩn hóa cho **B1 và B4 nếu chúng qua hard gates**:

| Option | P | M | N | C | Weighted score |
|---|---:|---:|---:|---:|---:|
| B1 | 78 | 90 | 92 | 85 | **84,85** |
| B4 | 94 | 75 | 70 | 55 | **78,60** |

Đây là **điểm review rubric giả định**, không được giả vờ chúng tính máy móc từ P95 ms/KiB. Khi so, phải hiển thị cả raw values ở 42.4–42.6. Chưa có production outcome hay chi phí bảo trì thực tế ở bước này.

## 43. Timeline T0–T22: từ proposal đến quyết định chọn phương án

Đây là **một chuỗi đánh giá liên tục trong ngày 15/12/2026 (UTC+7)**. Các benchmark B0–B4 là **năm run độc lập**, reset fixtures giữa runs và thực hiện trên **hai platform riêng**. Mỗi dòng bảng nêu **bằng chứng giả định**; không có bước phát hành production/đụng dữ liệu người dùng thật.

| Mốc | Giờ | Sự kiện và chứng cứ |
|---|---|---|
| T0 | 08:00 | Mobile Lead, Security Lead, QA và Product ký hard gates `ST/TP/JK/NL/NB/NQ/ME/EN/SAFE` cùng trọng số mặc định `0,40/0,25/0,20/0,15` **trước khi xem measurements**. |
| T1 | 08:05 | Chốt build `3.2.0-rc03`, Android D API35 mid 60Hz, iPhone I iOS18 60Hz, dataset 200 phiếu/100 ảnh, `LAB_WIFI`; mỗi candidate chạy riêng với cache reset. |
| T2 | 08:10 | Xác nhận mỗi candidate có 120 observations cho các P95 metrics, 1.000 frames để tính JK, 10 memory passes, 120 list journeys/platform; không có samples thiếu trong fixture. |
| T3 | 08:20 | B0 baseline Android `TP=650ms`, `JK=4,5%`; iOS `TP=610ms`, `JK=4,0%`: chất lượng nghiệp vụ PASS nhưng hai gates hiệu năng này FAIL trên cả hai nền tảng. |
| T4 | 08:30 | B1 Android `TP=470ms`, `ME=160MiB`, `NB=160KiB`, `NQ=3`; iOS `TP=465ms`, `ME=150MiB`, `NB=158KiB`, `NQ=3`. |
| T5 | 08:40 | B2 prefetch20: `TP=300/295ms` nhưng ST=2.750/2.550ms, NQ=23, NB=850/820KiB, ME=235/205MiB và EN=135/130; nhiều hard gates vượt. |
| T6 | 08:50 | B3 full-res cache: `TP=260/255ms`, nhanh nhất, nhưng NB=600/580KiB, ME=290/250MiB, EN=120/118; cần quality check. |
| T7 | 09:00 | B4 bounded prefetch2: Android `TP=390ms`, `ME=175MiB`, `NB=200KiB`, `NQ=5`; iOS `TP=385ms`, `ME=168MiB`, `NB=198KiB`, `NQ=5`. |
| T8 | 09:10 | Trong test B3, tài khoản A logout rồi B login; cùng mediaId nhưng thiếu owner trong cache key làm B nhìn thấy ảnh A: **SAFE FAIL**, không rollout B3. |
| T9 | 09:20 | Test quality/account/zoom/offline/accessibility PASS cho B0/B1/B2/B4 theo fixture; B3 vẫn BLOCK bởi TD-11/TD-58/TD-75. |
| T10 | 09:30 | QA chấm B0: `TP` và `JK` không đạt trên Android lẫn iOS, nên B0 **không thể là RC candidate** theo policy hiện hành. |
| T11 | 09:40 | QA chấm B2: hai platform đều FAIL `ST`, `NL`, `NB`, `NQ`, `ME`, `EN`; TP/JK được cải thiện nhưng không bù được gates đỏ. |
| T12 | 09:45 | QA chấm B3: hai platform FAIL `NB`, `ME`, `EN` và **SAFE**; B3 bị loại ngay, không đưa vào weighted score. |
| T13 | 09:50 | QA chấm B1: tất cả **9/9 hard gates/platform** PASS; 0 critical quality defects trong fixture. |
| T14 | 09:55 | QA chấm B4: tất cả **9/9 hard gates/platform** PASS; nguồn dữ liệu và sample counts đáp ứng protocol. |
| T15 | 10:00 | Với 120 list journeys/platform: B1 tạo **360 requests trên Android và 360 trên iOS**; B4 tạo **600 requests mỗi platform**. B4 thêm **240 calls/platform** so B1. |
| T16 | 10:05 | B1 và B4 cùng **Pareto frontier**: B4 giảm tap latency và jank; B1 dùng ít memory/network/energy và dev-days hơn. Không bên nào chi phối bên kia. |
| T17 | 10:10 | Chấm weighted score mặc định: B1=**84,85**, B4=**78,60**. Team ưu tiên B1 cho RC-03, giữ B4 ở trạng thái HOLD nghiên cứu bổ sung. |
| T18 | 10:20 | Sensitivity thử trọng số thiên performance `(0,65/0,15/0,10/0,10)` → B1=**81,90**, B4=**84,85**. Thứ hạng có thể đảo, nhưng policy mặc định **không bị âm thầm sửa**. |
| T19 | 10:30 | Ghi ADR `PERF-ADR-017`, chọn B1: 8 dev-days, 12 new regression tests; B4 15 dev-days/20 tests, chênh +7 dev-days/+8 tests. |
| T20 | 10:40 | Product/QA xác nhận B1 vẫn cung cấp full-res theo yêu cầu, screen reader labels và đúng owner/revision; không dùng thumbnail mờ làm bằng chứng kiểm biên bản. |
| T21 | 10:50 | Release Manager chấp thuận **đề xuất cho B1 bước limited canary có guardrails**, chưa có canary thực thi/production telemetry trong fixture. B2/B3 không đủ điều kiện, B0 không đạt perf gates. |
| T22 | 11:00 | Chốt monitoring plan: theo dõi TP, memory, NB/NQ, useful-prefetch, ANR/jetsam, stale/cross-account events và maintenance cost; chưa phát hành production. |

**Đếm requests ở T15 chỉ tính các list journeys giả định**; không cộng GET 403 trong security test hay POST của offline outbox. Vì B1 có 3 calls/journey, B4 có 5 calls/journey, nên 120 journeys/platform cho B1=360, B4=600, chênh 240. Tổng **hai platform**: B1=720, B4=1.200, chênh **480 HTTP read calls**, nếu mỗi journey đúng số calls đã nêu.

### Các mốc dễ gây hiểu lầm

- `T8` là **lỗi bảo mật được chứng minh trong fixture**, không phải giả thuyết về performance. Điểm TP=260/255ms **không** xóa được FAIL.
- `T13/T14` chỉ chứng minh hard gates trong **cohort giả định**. Chưa có confidence interval/production observation ngoài lab.
- `T18` sensitivity chỉ cho thấy thứ hạng phụ thuộc trọng số; không phải bằng chứng tự động chọn B4.
- `T20` kiểm zoom/full resolution đúng nghiệp vụ là chất lượng không thể bù bằng thumbnail display nhanh.
- `T21` không có nghĩa một bản App Store/Play Store thật đã được phát hành; đây là **decision proposal**.
- Mọi candidate đo riêng, do đó **không cộng** số memory/bytes của B1+B4 thành một cấu hình.
- Không gộp Android PSS và iOS footprint để tính một “memory average” dù cả hai cùng đơn vị MiB.

## 44. Bài thực hành: 40 câu hỏi có số liệu và lập luận

Giải chỉ bằng **bảng 42.2–42.7 và timeline T0–T22**; không tự suy dữ liệu mới. Hãy xác định điều kiện hard trước khi chấm soft.

### A. Nền tảng và cách đo

1. Khác biệt giữa performance, chất lượng và complexity ở bài này? Vì sao không đổi một lỗi account leak lấy 100 ms latency?
2. Kể tên 9 hard gates của fixture và đơn vị của từng metric (riêng Android/iOS khi khác).
3. Tại sao `tap_to_photo_actionable` không thể dừng đồng hồ ngay khi thumbnail mờ vừa xuất hiện?
4. Vì sao mỗi candidate cần cache reset và cùng network/dataset/build policy?
5. Android PSS và iOS physical footprint có thể cộng rồi chia đôi để đánh giá candidate không?
6. P95 nearest-rank n=120 lấy phần tử thứ mấy; có thể tính P99 từ bảng P95 tổng hợp không?
7. Complexity estimate `8 dev-days` của B1 có nghĩa là một engineer chắc chắn hoàn thành trong 8 ngày lịch không?
8. Hard gate khác alert/soft score như thế nào? Khi nào ghi `INSUFFICIENT_EVIDENCE`?
9. Nếu cache hit rate 99% nhưng trả ảnh của A khi đang login B, metric đó có giá trị đánh đổi không?
10. Định nghĩa Pareto dominance và vì sao không thể dựa vào code line count để đánh giá complexity.

### B. Kiểm hard gates chính xác

11. B0 trên Android FAIL những gate nào? iOS thì sao?
12. B1 trên Android có qua cả 9 gates không? Hãy kiểm `ST/TP/JK/NL/NB/NQ/ME/EN/SAFE`.
13. B1 trên iOS có qua cả 9 gates không? Có được coi đây là bằng chứng mọi iPhone đều đạt không?
14. B2 Android vượt bao nhiêu ms ở ST/NL và bao nhiêu KiB ở NB?
15. B2 iOS vượt bao nhiêu ms ở ST/NL và bao nhiêu MiB ở ME?
16. B2 có TP nhanh hơn B1 không? Vì sao vẫn BLOCK?
17. B3 Android và iOS FAIL những gate nào, kể cả quality?
18. B3 có được đưa vào weighted score không, dù TP là nhanh nhất?
19. B4 Android có vượt `NQ≤5` khi tạo đúng 5 requests/journey không? iOS?
20. B4 có đạt tất cả 9 hard gates cả hai platform không?

### C. So lợi ích, chi phí và Pareto

21. B1 giảm Android TP từ 650 xuống 470 ms bao nhiêu ms và phần trăm so B0?
22. B1 giảm iOS TP từ 610 xuống 465 ms bao nhiêu ms và phần trăm?
23. B4 nhanh hơn B1 về TP bao nhiêu ms trên mỗi platform?
24. B4 phải trả thêm bao nhiêu MiB memory và bao nhiêu KiB encoded bytes so B1 trên Android và iOS?
25. B4 dùng nhiều hơn B1 bao nhiêu HTTP calls/journey? Với 120 journeys/platform, chênh tổng cộng hai platform bao nhiêu calls?
26. EN index của B4 so B1 tăng bao nhiêu đơn vị trên Android và iOS? Có được gọi đó là tăng đúng bấy nhiêu mAh không?
27. B4 đòi thêm bao nhiêu dev-days và regression tests so B1? Hai phương án có nằm trong 16 dev-days capacity không?
28. B1 có chi phối B4 về Pareto không? B4 có chi phối B1 không? Giải thích.
29. Tính weighted score B1 từ P=78/M=90/N=92/C=85 theo trọng số mặc định.
30. Tính weighted score B4 từ P=94/M=75/N=70/C=55 theo trọng số mặc định.
31. Nếu chuyển trọng số sang `(0,65/0,15/0,10/0,10)`, hai điểm mới là bao nhiêu và thứ hạng đổi thế nào?
32. Thứ hạng đảo có nghĩa nhóm phải tự động đổi quyết định T17 không? Điều gì cần phiên bản hóa?

### D. Bảo vệ chất lượng, vận hành và quyết định

33. Chọn ít nhất 15 ca TD-xx bao quát startup, image quality, account isolation, cancellation, battery/network, complexity và release.
34. Đề xuất cách test Android bitmap cache key có owner/revision và khi low-memory.
35. Đề xuất cách test iOS Task/generation khi user A logout, user B login và callback A đến muộn.
36. Viết oracle “ảnh zoom phải đọc được” sau downsample; khi nào tải full-resolution?
37. Nếu B1 sau rollout có peak memory tăng đột ngột ở low-RAM cohort nhưng lab PASS, cần làm gì?
38. Nếu B4 được chọn cho một nhóm chuyên xem ảnh và network cellular hạn chế, cần phân khúc và giới hạn nào?
39. Viết 5–8 dòng ADR chấp thuận B1 gồm rejected options, cost, security và rollback.
40. Kết luận chính xác tại T21: phương án nào được đề xuất canary, phương án nào HOLD/BLOCK, đã có production evidence chưa?

### Yêu cầu nộp

- Bảng **5 candidates × 2 platforms** với từng hard gate và trạng thái `PASS/BLOCK` theo fixture.
- Phép tính P95 improvement/added memory/bytes/requests/dev-days, **không** so trực tiếp Android PSS với iOS footprint.
- Bảng soft score hai phương án đủ điều kiện và một phép sensitivity.
- Một **decision log/ADR** nêu tính đảo ngược, owner, flag, điều kiện halt/rollback, rủi ro chưa đo.
- Một test matrix có ít nhất 15 ca TD-xx và status **NOT RUN** nếu chưa thực thi ngoài fixture.
- Tách quyết định lab **eligible for canary** khỏi khẳng định “đã rollout thành công”.

## 45. Đáp án tự đối chiếu và kết luận theo fixture

<details>
<summary>Mở đáp án sau khi tự giải hard gates, phép tính, Pareto và ADR</summary>

### 45.1. Nguyên tắc và điều kiện đo (câu 1–10)

**1.** Performance là latency/frame/memory/network/energy quan sát được; chất lượng là tính đúng, privacy, accessibility, ổn định; complexity là trạng thái/ownership/dependencies/tests/ops cần duy trì. Leak account A→B vi phạm **SAFE hard constraint**, không được đổi lấy bất kỳ số ms nào.

**2.** Chín gates: `ST` cold-to-actionable P95 **ms**, `TP` tap-to-photo P95 **ms**, `JK` jank/hitch rate **%/1.000 frames**, `NL` GET list client P95 **ms**, `NB` encoded list-journey P95 **KiB**, `NQ` HTTP requests/**journey**, `ME` peak memory **MiB** theo Android PSS hoặc iOS footprint, `EN` relative energy index trên baseline 100, `SAFE` tính đúng/bảo mật/accessibility, không có đơn vị số.

**3.** Preview mờ có thể chưa cho người dùng đọc chữ biên bản hay xác minh ảnh phù hợp. Mốc actionable phải nêu chất lượng hiển thị tối thiểu và full-res/zoom path.

**4.** Nếu dataset, cache warm/cold, device, network hoặc compilation mode khác, chênh lệch có thể do môi trường; không quy cho thuật toán.

**5.** Không. PSS và footprint dùng OS/tool definitions khác; so candidate vs baseline **trong cùng cohort/platform**.

**6.** Nearest-rank P95 n=120 là phần tử thứ `ceil(0,95×120)=114` trong dãy tăng. Không có raw samples thì **không** tính P99 hay confidence interval cụ thể.

**7.** Không. Dev-days là effort ước tính toàn team/hai platform, không tự bằng elapsed calendar days; còn phụ thuộc parallelism, review, QA và rủi ro.

**8.** Hard gate có thể loại phương án ngay; alert cho biết cần xem xét; soft score chỉ xếp hạng các phương án đủ điều kiện. Thiếu sample/build/protocol/quality evidence → `INSUFFICIENT_EVIDENCE`, không phải PASS.

**9.** Không thể dùng hit rate cao để bù data leak; cached owner sai là critical correctness/security bug.

**10.** X chi phối Y khi X không kém hơn Y ở mọi metric đang xét và tốt hơn ít nhất một metric, **với đầy đủ mục tiêu/quality evidence**. Lines of code không biểu thị số concurrency states, migration, test/ops burden.

### 45.2. Kết quả hard gates từng candidate

Bảng này dùng đúng thứ tự 9 gates tại mục 42.2. Ký hiệu: `P` = PASS, `B` = BLOCK. Đây là **bằng chứng giả định của bài tập**, không phải QA reports đã chạy.

| Candidate/platform | ST | TP | JK | NL | NB | NQ | ME | EN | SAFE | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 Android | P | **B** | **B** | P | P | P | P | P | P | **BLOCK** |
| B0 iOS | P | **B** | **B** | P | P | P | P | P | P | **BLOCK** |
| B1 Android | P | P | P | P | P | P | P | P | P | **PASS** |
| B1 iOS | P | P | P | P | P | P | P | P | P | **PASS** |
| B2 Android | **B** | P | P | **B** | **B** | **B** | **B** | **B** | P | **BLOCK** |
| B2 iOS | **B** | P | P | **B** | **B** | **B** | **B** | **B** | P | **BLOCK** |
| B3 Android | P | P | P | P | **B** | P | **B** | **B** | **B** | **BLOCK** |
| B3 iOS | P | P | P | P | **B** | P | **B** | **B** | **B** | **BLOCK** |
| B4 Android | P | P | P | P | P | P | P | P | P | **PASS** |
| B4 iOS | P | P | P | P | P | P | P | P | P | **PASS** |

**11.** B0 fail `TP` và `JK` trên cả hai platform: Android 650>500 ms, 4,5>3% jank; iOS 610>500 ms, 4,0>3%.

**12–13.** B1 đạt 9/9 trên cả Android và iOS trong fixture. Không suy toàn bộ điện thoại người dùng đều đạt từ 120 samples trên hai thiết bị tham chiếu.

**14.** B2 Android vượt ST **50 ms** (2.750−2.700), NL **40 ms** (940−900), NB **630 KiB** (850−220).

**15.** B2 iOS vượt ST **50 ms** (2.550−2.500), NL **10 ms** (910−900), ME **25 MiB** (205−180). B2 còn vượt NB/NQ/EN trên iOS.

**16.** B2 TP=300/295 ms so B1=470/465 ms, nhanh hơn **170 ms** mỗi platform. Tuy nhiên B2 fail **sáu gates** `ST/NL/NB/NQ/ME/EN` trên cả Android/iOS, nên BLOCK.

**17.** B3 fail `NB`, `ME`, `EN`, `SAFE` trên cả hai platform: Android 600>220KiB, 290>200MiB, 120>110 và account leak; iOS 580>220KiB, 250>180MiB, 118>110 và account leak.

**18.** Không. Quality `SAFE` FAIL làm B3 bị loại **trước** chấm weighted score, dù TP=260/255 ms nhanh nhất.

**19.** Không. `NQ` đặt `≤5`, bằng đúng 5 là **PASS**; Android và iOS B4 đều bằng 5.

**20.** Có. B4 đạt cả 9/9 gates trên hai platform trong cohort giả định; chưa phải sản phẩm đã rollout.

### 45.3. Phép tính cải thiện và chi phí (câu 21–32)

**21.** Android B1: 650−470=**180 ms** nhanh hơn B0, improvement `180/650×100≈27,69%`.

**22.** iOS B1: 610−465=**145 ms**, improvement `145/610×100≈23,77%`.

**23.** B4 nhanh hơn B1: Android 470−390=**80 ms** (≈17,02% so B1); iOS 465−385=**80 ms** (≈17,20%).

**24.** B4 so B1:

| Platform | TP cải thiện | Memory tăng | Encoded bytes tăng | NQ tăng |
|---|---:|---:|---:|---:|
| Android | −80 ms | +15 MiB PSS (175−160) | +40 KiB (200−160) | +2 calls |
| iOS | −80 ms | +18 MiB footprint (168−150) | +40 KiB (198−158) | +2 calls |

**Không cộng 15 MiB +18 MiB** để diễn giải tổng memory user: chúng là hai processes/cohorts và metric definitions khác.

**25.** B4 5−3=**2 calls/journey** nhiều hơn B1. Với 120 journeys/platform, chênh **240 calls/platform**. Tổng Android+iOS chênh **480 HTTP read calls**: B1 720 vs B4 1.200.

**26.** Relative energy index B4−B1 Android 99−92=**+7 index points**, iOS 98−93=**+5 points**. Đây không phải +7 mAh hoặc +5 mAh; không có chuyển đổi tuyệt đối.

**27.** Dev-days B4−B1=15−8=**+7 dev-days**, regression tests 20−12=**+8**. Cả hai dưới capacity 16 dev-days (B1 còn 8 dev-days headroom, B4 còn 1), **nhưng** đó chỉ là estimate, rủi ro B4 cao hơn.

**28.** **Không bên nào chi phối bên nào**. B4 có TP/JK tốt hơn; B1 có ME/NB/NQ/EN/dev-days/new tests tốt hơn và startup/network latency nhanh hơn. Cả hai là candidate Pareto-non-dominated theo các mục tiêu đã nêu.

**29.** B1:

\[
0.40(78)+0.25(90)+0.20(92)+0.15(85)
=31.20+22.50+18.40+12.75
=\mathbf{84.85}.
\]

**30.** B4:

\[
0.40(94)+0.25(75)+0.20(70)+0.15(55)
=37.60+18.75+14.00+8.25
=\mathbf{78.60}.
\]

**31.** Nếu thử trọng số thiên performance:

\[
\begin{aligned}
B1&=0.65(78)+0.15(90)+0.10(92)+0.10(85)
=\mathbf{81.90}\\
B4&=0.65(94)+0.15(75)+0.10(70)+0.10(55)
=\mathbf{84.85}
\end{aligned}
\]

Thứ hạng **đảo**, cho thấy kết luận nhạy với priorities.

**32.** Không tự đổi quyết định T17 vì policy mặc định đã ký trước khi đo. Để thay đổi cần phiên bản hóa priorities/weight/rubric, review owner và justification; giữ bảng cũ cùng sensitivity như evidence.

### 45.4. Thiết kế thử nghiệm và quyết định (câu 33–40)

**33.** Ví dụ 20 ca đủ lớp rủi ro: `TD-05, TD-09, TD-11, TD-12, TD-14, TD-17, TD-20, TD-23, TD-25, TD-31, TD-32, TD-33, TD-36, TD-40, TD-43, TD-48, TD-57, TD-59, TD-61, TD-70, TD-73, TD-75`. Đây là **22 ca gợi ý**, tất cả **NOT RUN** khi chưa có actual CI/device evidence. Không ghi danh sách này là executed tests.

**34.** Android test: cùng mediaId nhưng scope A/B nhận hai bitmaps riêng; revision khác không hit cache cũ; size variant khác có key khác; logout evicts; LruCache capacity evicts correctly; memory pressure trên device mid/low RAM không gây mất local outbox; PSS measured, không suy từ `cache.sizeKiB()`.

**35.** iOS test: create controlled `PhotoMetadataSource`, giữ response A pending, logout A/login B (generation tăng, task A cancel), release A, assert state của B không render title/ảnh A. Backend test 403 cho B khi yêu cầu A; client guard không thay server authorization.

**36.** Oracle zoom: preview có placeholder rõ, user mở full-res khi cần đọc ký tự hoặc chứng cứ, ảnh đúng mediaId/revision/account; QA dùng bộ ảnh độ phân giải cố định và tiêu chí đọc/zoom đã duyệt. Nếu thumbnail không đáp ứng inspection, không gọi *actionable full evidence* chỉ vì pixel đã render.

**37.** Nếu canary B1 có peak memory tăng bất thường: **pause/halt ramp**, kiểm device/build/OS/cohort, xác thực footprint/PSS đúng nguồn, profile heap/graphics, kiểm jetsam/OOM và quality; có thể tắt flag/switch fallback đã thử nếu an toàn, giữ incident evidence, không tự tăng rollout vì lab PASS.

**38.** Nếu muốn B4 cho cohort chuyên xem nhiều ảnh: phải chứng minh mức dùng ảnh cao, kiểm useful-prefetch %, bytes/energy trên cellular, disable/pause trong Data Saver/Low Data Mode/low-memory/offline, bound at most 2 requests, cancel khi rời screen, isolate account và đo riêng Android/iOS. Nếu vượt hard gate của cohort, không cho chạy.

**39.** ADR mẫu rút gọn:

> `PERF-ADR-017` — Chọn B1 (`dedup + downsample`) cho RC-03.  
> Android/iOS B1 đều PASS 9/9 gates trong lab; mở ảnh cải thiện 180/145 ms so B0.  
> B4 cũng PASS nhưng thêm 15/18 MiB, 40 KiB và 2 calls/journey, +7 dev-days/+8 tests so B1.  
> B2 FAIL tài nguyên và B3 FAIL tài nguyên **và account isolation**, không rollout.  
> B1 cần 8 dev-days, 12 tests; giữ cache owner+revision, full-res on demand và no-data-loss.  
> Thử limited canary theo owner QA/Security/Mobile, có memory/network/error guardrails và feature flag an toàn; không xem flag là rollback schema.  
> Nếu cohort OOM/jetsam, stale/account leak hoặc budget fail, halt và điều tra; xem lại B4 nếu priorities thay đổi.

**40.** T21 là **phê duyệt đề xuất limited canary cho B1**, không phải canary đã chạy thành công. B4 **HOLD** trên Pareto frontier vì score/cost, B0 **BLOCK** do TP/JK, B2 **BLOCK** do 6 hard resource/perf gates, B3 **BLOCK** do NB/ME/EN/SAFE (account leak). **Chưa có production telemetry** hoặc hành động phát hành store trong đề.

### 45.5. Tóm tắt quyết định

| Candidate | Android gates | iOS gates | Security/data | Soft decision |
|---|---|---|---|---|
| B0 | 7 PASS / 2 BLOCK | 7 PASS / 2 BLOCK | PASS | Không đáp ứng RC budget |
| **B1** | **9 PASS / 0 BLOCK** | **9 PASS / 0 BLOCK** | PASS | **Chọn để đề xuất limited canary** |
| B2 | 3 PASS / 6 BLOCK | 3 PASS / 6 BLOCK | PASS | Không được rollout |
| B3 | 5 PASS / 4 BLOCK | 5 PASS / 4 BLOCK | **FAIL** | Không được rollout |
| B4 | 9 PASS / 0 BLOCK | 9 PASS / 0 BLOCK | PASS | HOLD; cân nhắc cohort khác |

**Điều cốt lõi:** Quyết định B1 không khẳng định nó có latency thấp nhất. Nó chọn một **điểm cân bằng được chứng minh trong fixture**, với performance đủ tốt, data isolation đúng và maintenance cost phù hợp hơn dưới trọng số đã ký.

</details>

## 46. Kotlin: evaluator cổng ra quyết định không cho quality được “bù điểm”

Một evaluator **thuần logic** giúp CI giữ thứ tự: kiểm đủ bằng chứng → quality hard guard → performance budgets → chỉ sau đó chấm soft score.

~~~kotlin
enum class GateOutcome {
    PASS, BLOCK, INSUFFICIENT_EVIDENCE
}

data class DeviceBudget(
    val startupMaxMs: Double,
    val photoMaxMs: Double,
    val jankRateMaxPercent: Double,
    val networkLatencyMaxMs: Double,
    val encodedBytesMaxKiB: Double,
    val requestsMax: Int,
    val peakMemoryMaxMiB: Double,
    val energyIndexMax: Double
)

data class CandidateObservation(
    val startupP95Ms: Double,
    val photoP95Ms: Double,
    val jankFrames: Int,
    val totalFrames: Int,
    val networkP95Ms: Double,
    val encodedBytesP95KiB: Double,
    val requestsPerJourney: Int,
    val peakMemoryMiB: Double,
    val energyIndex: Double,
    val p95Samples: Int,
    val memoryPasses: Int,
    val qualityPass: Boolean
)

fun evaluateHardGates(
    data: CandidateObservation,
    budget: DeviceBudget
): GateOutcome {
    val measurements = listOf(
        data.startupP95Ms,
        data.photoP95Ms,
        data.networkP95Ms,
        data.encodedBytesP95KiB,
        data.peakMemoryMiB,
        data.energyIndex
    )

    val hasValidEvidence =
        data.p95Samples >= 120 &&
        data.totalFrames >= 1_000 &&
        data.memoryPasses >= 10 &&
        data.jankFrames in 0..data.totalFrames &&
        data.requestsPerJourney >= 0 &&
        measurements.all { it.isFinite() && it >= 0.0 }

    if (!hasValidEvidence) {
        return GateOutcome.INSUFFICIENT_EVIDENCE
    }

    if (!data.qualityPass) {
        return GateOutcome.BLOCK
    }

    val jankPercent =
        100.0 * data.jankFrames / data.totalFrames

    val passes =
        data.startupP95Ms <= budget.startupMaxMs &&
        data.photoP95Ms <= budget.photoMaxMs &&
        jankPercent <= budget.jankRateMaxPercent &&
        data.networkP95Ms <= budget.networkLatencyMaxMs &&
        data.encodedBytesP95KiB <= budget.encodedBytesMaxKiB &&
        data.requestsPerJourney <= budget.requestsMax &&
        data.peakMemoryMiB <= budget.peakMemoryMaxMiB &&
        data.energyIndex <= budget.energyIndexMax

    return if (passes) GateOutcome.PASS else GateOutcome.BLOCK
}
~~~

**Giới hạn rõ ràng:** hàm chỉ nhận **số tổng hợp đã được xác minh**. Nó không chứng minh source truth của `qualityPass`, không tính P95 từ raw samples, không biết Android PSS khác iOS footprint, không kiểm account scope/build/network profile hay confidence interval. Sản phẩm thực phải gắn `metricId`, unit, schema, OS, build SHA, run ID, timestamp, sample provenance và quality evidence, rồi reject measurement giả/thiếu trước khi gọi hàm.

### So với fixture Android

~~~kotlin
val androidBudget = DeviceBudget(
    startupMaxMs = 2700.0,
    photoMaxMs = 500.0,
    jankRateMaxPercent = 3.0,
    networkLatencyMaxMs = 900.0,
    encodedBytesMaxKiB = 220.0,
    requestsMax = 5,
    peakMemoryMaxMiB = 200.0,
    energyIndexMax = 110.0
)

val androidB1 = CandidateObservation(
    startupP95Ms = 2150.0,
    photoP95Ms = 470.0,
    jankFrames = 28, // 2,8% trong 1.000 frames.
    totalFrames = 1000,
    networkP95Ms = 760.0,
    encodedBytesP95KiB = 160.0,
    requestsPerJourney = 3,
    peakMemoryMiB = 160.0,
    energyIndex = 92.0,
    p95Samples = 120,
    memoryPasses = 10,
    qualityPass = true
)

// Kết quả mong đợi: PASS.
val outcome = evaluateHardGates(
    androidB1, androidBudget
)
~~~

**Đừng cho `qualityPass=true` chỉ vì test không được chạy.** Với chất lượng chưa có evidence, hệ thống thực phải giữ `INSUFFICIENT_EVIDENCE`. `qualityPass` Boolean ở ví dụ chỉ phục vụ test pure function, không phải một data model release đủ an toàn.

## 47. Kotlin/JUnit: regression tests cho điều kiện loại và điểm số

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test
import kotlin.math.abs

class TradeoffPolicyTest {
    private val android = DeviceBudget(
        startupMaxMs = 2700.0,
        photoMaxMs = 500.0,
        jankRateMaxPercent = 3.0,
        networkLatencyMaxMs = 900.0,
        encodedBytesMaxKiB = 220.0,
        requestsMax = 5,
        peakMemoryMaxMiB = 200.0,
        energyIndexMax = 110.0
    )

    private val good = CandidateObservation(
        2150.0, 470.0, 28, 1000,
        760.0, 160.0, 3,
        160.0, 92.0,
        120, 10, true
    )

    @Test
    fun approvedBalancedCandidatePasses() {
        assertEquals(
            GateOutcome.PASS,
            evaluateHardGates(good, android)
        )
    }

    @Test
    fun accountLeakCannotBeOffsetByFastPhoto() {
        val unsafe = good.copy(
            photoP95Ms = 260.0,
            qualityPass = false
        )
        assertEquals(
            GateOutcome.BLOCK,
            evaluateHardGates(unsafe, android)
        )
    }

    @Test
    fun lowMemoryPassCountIsInsufficient() {
        val invalid = good.copy(memoryPasses = 2)
        assertEquals(
            GateOutcome.INSUFFICIENT_EVIDENCE,
            evaluateHardGates(invalid, android)
        )
    }

    @Test
    fun tooManyPrefetchRequestsBlocks() {
        val aggressive = good.copy(
            requestsPerJourney = 23,
            photoP95Ms = 300.0
        )
        assertEquals(
            GateOutcome.BLOCK,
            evaluateHardGates(aggressive, android)
        )
    }

    @Test
    fun scoreIsOnlyForAlreadyQualifiedOptions() {
        fun weighted(p: Double, m: Double,
                     n: Double, c: Double): Double =
            .40 * p + .25 * m + .20 * n + .15 * c

        assertEquals(
            84.85,
            weighted(78.0, 90.0, 92.0, 85.0),
            0.0001
        )
        assertEquals(
            78.60,
            weighted(94.0, 75.0, 70.0, 55.0),
            0.0001
        )
    }
}
~~~

Trong test thực, **không gọi weighted score trên B3** (hoặc bất kỳ candidate chưa PASS). Skeleton trên chưa biên dịch/chạy; muốn dùng production phải cấu hình source set, dependencies và unit tests cho bound values, NaN, negative, wrong platform, missing QA evidence và từng metric direction.

### Kiểm thử “đủ mẫu” không chỉ là một số nguyên

`p95Samples=120` không tự chứng minh 120 observations độc lập: dữ liệu có thể là 120 bản copy của một sample hoặc gộp hai network profiles. CI cần kiểm **run IDs, unique timestamps, device/build metadata**, raw samples và provenance, đồng thời có policy xử lý warmups/outliers được duyệt trước.

## 48. Swift/XCTest: tách hard constraints và weighted selection

Một evaluator Swift đơn giản chỉ để minh họa nguyên tắc quality-first:

~~~swift
import Foundation

enum ReviewOutcome: Equatable {
    case pass
    case block
    case insufficientEvidence
}

struct ReviewMetrics {
    let photoP95Ms: Double
    let memoryMiB: Double
    let bytesKiB: Double
    let requestCount: Int
    let sampleCount: Int
    let qualityApproved: Bool?
}

func reviewPhotoCandidate(
    _ item: ReviewMetrics,
    maxMemoryMiB: Double
) -> ReviewOutcome {
    guard
        item.sampleCount >= 120,
        item.photoP95Ms.isFinite,
        item.memoryMiB.isFinite,
        item.bytesKiB.isFinite,
        item.photoP95Ms >= 0,
        item.memoryMiB >= 0,
        item.bytesKiB >= 0,
        item.requestCount >= 0,
        let quality = item.qualityApproved
    else {
        return .insufficientEvidence
    }

    guard quality else { return .block }

    let withinBudgets =
        item.photoP95Ms <= 500 &&
        item.memoryMiB <= maxMemoryMiB &&
        item.bytesKiB <= 220 &&
        item.requestCount <= 5

    return withinBudgets ? .pass : .block
}
~~~

XCTest mẫu:

~~~swift
import XCTest

final class TradeoffReviewTests: XCTestCase {
    func testB1PassesSubsetOfHardGates() {
        let b1 = ReviewMetrics(
            photoP95Ms: 465,
            memoryMiB: 150,
            bytesKiB: 158,
            requestCount: 3,
            sampleCount: 120,
            qualityApproved: true
        )
        XCTAssertEqual(
            reviewPhotoCandidate(
                b1, maxMemoryMiB: 180
            ),
            .pass
        )
    }

    func testFastButLeakyCandidateMustBlock() {
        let b3 = ReviewMetrics(
            photoP95Ms: 255,
            memoryMiB: 250,
            bytesKiB: 580,
            requestCount: 5,
            sampleCount: 120,
            qualityApproved: false
        )
        XCTAssertEqual(
            reviewPhotoCandidate(
                b3, maxMemoryMiB: 180
            ),
            .block
        )
    }

    func testUnknownQualityCannotPass() {
        let unknown = ReviewMetrics(
            photoP95Ms: 385,
            memoryMiB: 168,
            bytesKiB: 198,
            requestCount: 5,
            sampleCount: 120,
            qualityApproved: nil
        )
        XCTAssertEqual(
            reviewPhotoCandidate(
                unknown, maxMemoryMiB: 180
            ),
            .insufficientEvidence
        )
    }
}
~~~

**Quan trọng:** `reviewPhotoCandidate` chỉ kiểm **4 metrics + quality signal**, không bao trùm 9 hard gates của fixture. **Không** dùng kết quả `.pass` của helper này để nói toàn iOS RC đã PASS nếu chưa kiểm ST/JK/NL/EN. Các đoạn Swift trên là ví dụ, chưa chạy Xcode/XCTest.

## 49. Theo dõi đánh đổi trong CI và sản phẩm sau phát hành

Một pipeline nên có hai luồng bằng chứng:

~~~mermaid
flowchart TD
    A["PR/RC candidate"] --> B["Static correctness + unit tests"]
    B --> C["Android/iOS benchmark đúng fixture"]
    C --> D["Quality/security/a11y gates"]
    D --> E{"Evidence đầy đủ + hard PASS?"}
    E -->|"Không đủ"| F["HOLD + instrument/re-run"]
    E -->|"Fail"| G["BLOCK + issue/root cause"]
    E -->|Có| H["Pareto + score + ADR"]
    H --> I["Proposed canary with owner/flags"]
    I --> J["Production cohort telemetry"]
    J --> K{"Quality và resource guardrails giữ?"}
    K -->|"Không"| L["Pause/stop + incident + rollback an toàn"]
    K -->|Có| M["Controlled ramp + maintenance review"]
~~~

### Bảng quan sát vận hành

| Signal | Source | Alert action | Hard action |
|---|---|---|---|
| Android tap P95, frame jank | App trace/Android vitals/JankStats theo cohort | Profile list/image workload | Halt nếu vượt release/rollout guard |
| iOS hitches, actionable | Instruments/MetricKit/Organizer/app marker | Correlate scene/OS | Pause ramp khi đạt risk threshold |
| Memory pressure/OOM/jetsam | Android vitals, iOS diagnostics | Giảm preload/cache | Halt/flag off nếu gây incident |
| Encoded bytes / requests | Client/network dashboard | Kiểm prefetch usefulness | Không cho vượt cellular budget |
| Account isolation failures | Security QA/incident channel | Không phải alert mềm | **STOP ngay và điều tra** |
| Offline draft not recovered | Local persistence/server evidence | Investigate source/backup | **STOP và xử lý data loss** |
| Accessibility completion | A11y test/manual feedback | Sửa focus/labels | Block critical journey |
| Maintenance/test cost | Team issues/CI/test ownership | Review ROI | Deprecate/replace khi cost không còn phù hợp |

**Lưu telemetry có privacy:** sample theo cohort, không log raw media, location, ticket content, auth tokens; sử dụng trace IDs giả danh. MetricKit/Android vitals có thể có độ trễ và không đủ số mẫu trên một build mới. Dữ liệu chưa có **không** được hiểu là không có crash/jank.

### Thực nghiệm và nhân quả

Nếu canary B1 được bật cho người hay xem ảnh và cohort control toàn người ít xem, số TP có thể đẹp khác vì **selection bias**, không do thuật toán. Hãy randomize/stratify hợp lý theo OS/device/network/usage, giữ feature assignment nhất quán và lưu eligibility. Không thể kết luận cải thiện nhân quả từ khác biệt hai cohort nếu bản thân workload khác.

## 50. Checklist Android: theo dõi thay đổi trước và sau tối ưu

### Performance và nguồn đo

- [ ] Giữ baseline/candidate trên cùng build type, compilation mode, dataset, device tier, startup mode và network profile.
- [ ] `MacrobenchmarkRule`, `StartupTimingMetric`, `FrameTimingMetric` và/or Perfetto traces có nguồn đo/phạm vi rõ.
- [ ] Phân biệt TTID, TTFD, app-defined photo actionable; không dùng first frame của splash để giả fully drawn.
- [ ] Đo `tap-to-feedback` và `tap-to-photo_actionable` riêng, có account/revision và readable-preview oracle.
- [ ] Ghi refresh rate (60/90/120 Hz), frame counts, jank definition, gesture và thermal state.
- [ ] Gắn request count và encoded bytes với **logical list journey**, không chỉ một HTTP call thuận lợi.
- [ ] Không dùng `Android PSS` thay cho Java heap, hoặc ngược lại; peak/retained/GC/graphics scope tách nhau.
- [ ] Kiểm `LruCache` max cost bằng bitmap allocation size; đo peak process PSS thật.
- [ ] Load/decode ảnh và DB mapping không block main thread; không làm lag scroll bằng cache operations.
- [ ] Không có duplicate requests do Compose recomposition hoặc unstable repository object.

### Vòng đời, đúng dữ liệu và vận hành

- [ ] Cache key gắn accountScope, mediaId, revision và target-size variant.
- [ ] Login A→logout→B và late callbacks không render ảnh/phiếu của A.
- [ ] `LaunchedEffect`/coroutines hủy đúng; SDK callback không hủy phải có generation guard.
- [ ] Disk cache riêng tư có policy retention/clear, không chỉ `LruCache.evictAll()` trong RAM.
- [ ] Offline draft + outbox transaction sống qua process death/memory pressure.
- [ ] WorkManager constraints/background sync không giả chạy đúng một giây cụ thể.
- [ ] Android 401/403, 409/412 và lost ACK không bị che bởi fast optimistic UI.
- [ ] TalkBack, text size, contrast, image descriptions và fallback cho permission denied còn dùng được.
- [ ] Memory/OOM/ANR và network/battery regressions có hard/alert policy đã duyệt.
- [ ] Feature flag fallback và account cache cleanup đã được test, không hứa rollback schema sai.
- [ ] Android Lead và QA cùng ký gates/traces cho Android; không lấy iOS PASS thay.

## 51. Checklist iOS: theo dõi trade-off với SwiftUI/UIKit

### Benchmark/measurement

- [ ] Đọc đúng semantics của `XCTApplicationLaunchMetric` với Xcode/XCTest toolchain đang dùng.
- [ ] Không gọi `first draw` iOS là TTID/TTFD Android; custom marker có điểm bắt đầu/kết thúc thật.
- [ ] Dùng `OSSignposter`, Instruments/Time Profiler/Animation Hitches cho tương tác và render.
- [ ] Không lấy thời gian polling `XCUITest.waitForExistence` làm benchmark P95 của toàn app.
- [ ] `URLSessionTaskMetrics` và backend traces phân biệt DNS/TLS/server/body/decode/UI.
- [ ] Peak physical footprint, allocations, retain graph và jetsam được kiểm trên iPhone tier hỗ trợ.
- [ ] `NSCache.totalCostLimit` được coi là eviction hint, không phải hard RAM limit.
- [ ] Downsampling ImageIO có chất lượng ảnh phù hợp, full-res on demand khi nghiệp vụ yêu cầu.
- [ ] Đánh giá Low Data Mode, memory warning, app background/suspended và scene re-entry.
- [ ] Không gộp Xcode Organizer/MetricKit metrics khác definition hoặc sample chưa đủ.

### Chất lượng và complexity

- [ ] Swift `Task`/generation guard ngăn late result khi account/screen thay đổi.
- [ ] Không truyền `UIImage` qua actor boundaries sai concurrency rules; ownership rõ.
- [ ] Backend luôn kiểm quyền thực, không dựa hoàn toàn vào client cache guard.
- [ ] VoiceOver, Dynamic Type, Reduce Motion và focus flow không bị hy sinh vì ít layout passes.
- [ ] Offline state “đã lưu trên thiết bị” khác “đã đồng bộ lên máy chủ”.
- [ ] Không dùng background task chạy liên tục để tăng freshness; tuân thủ OS scheduling.
- [ ] Privacy logging/analytics và cache retention không vi phạm quyền người dùng.
- [ ] Có tests memory warning, jetsam recovery, login switch và repeated photo navigation.
- [ ] iOS Lead xác minh đủ raw samples/protocol/quality results; không dùng Android numbers thay.
- [ ] Flag-disable/rollback thực sự an toàn khi app ở foreground, background và offline.

## 52. Checklist quyết định đa mục tiêu và staged rollout

- [ ] Đề xuất có `decisionId`, giả thuyết, primary/secondary metrics, owner và thời điểm đánh giá.
- [ ] Baseline được đo trước theo cùng cohort, không tự dùng benchmark khác network/OS.
- [ ] Hard security/data/a11y gates được kiểm **trước weighted score**.
- [ ] Không có `NOT RUN`/thiếu bằng chứng được biến thành PASS.
- [ ] Định nghĩa unit, sample counts, percentile, response bytes và memory metric rõ.
- [ ] Bảng raw metrics Android/iOS riêng, không gộp PSS với footprint.
- [ ] Loại những phương án vượt hard budget, dù TP nhanh nhất.
- [ ] Trong tập còn lại, xét Pareto frontier; không loại phương án khi nó có trade-off thật.
- [ ] Weighted scores/rubric/trọng số được duyệt trước, ghi sensitivity/version và uncertainty.
- [ ] Dev-days estimate có confidence, ongoing test/ops costs có owner.
- [ ] Kiểm process death, permission, A→B login, TTL/revision và long-running tasks.
- [ ] Thay đổi cache/prefetch có rollback path đã **thử**, không chỉ một flag trong tài liệu.
- [ ] Quản lý backend/canary cohorts: randomize/stratify, tránh selection bias và cache contamination.
- [ ] Canary/halt triggers gồm memory kills, jank, bytes, auth/privacy, offline data loss.
- [ ] Không ramp khi production telemetry chưa đủ mẫu; cần review có trách nhiệm.
- [ ] Khi có P0/P1 bảo mật/dữ liệu, stop trước, không yêu cầu tính score bù.
- [ ] ADR lưu rejected options, run IDs, trace/protocol, owner, decision, revisit trigger.
- [ ] Sau 1–2 release cycles, review maintenance cost và hiệu quả người dùng thật.
- [ ] Một phương án lab được “eligible for limited canary” **không tự động đã phát hành**.
- [ ] Tất cả QA cases TD-xx có expected/actual/build/OS/seed/run status.

### Mẫu decision status

| Status | Điều kiện để dùng | Hành động |
|---|---|---|
| `PROPOSED` | Mới có hypothesis/budget | Làm prototype/đo |
| `INSUFFICIENT_EVIDENCE` | Thiếu mẫu/test/protocol | Thu thêm evidence |
| `BLOCKED` | Hard constraint fail | Sửa/loại, không rollout |
| `ELIGIBLE_FOR_CANARY` | Lab + quality gates PASS, ADR duyệt | Thử có kiểm soát |
| `CANARY_MONITORING` | Đã thật sự bật một cohort | Quan sát signals/owners |
| `ADOPTED` | Dữ liệu sản xuất đủ và giữ guardrails | Ramp theo policy |
| `ROLLED_BACK` | Đã chạy rollback an toàn, có bằng chứng | Incident follow-up |
| `SUPERSEDED` | Quyết định thay thế có migration/evidence | Dẫn liên kết ADR mới |

Đừng ghi `ADOPTED` từ bài tập chỉ có lab metrics. Ví dụ T21 hiện dừng ở `ELIGIBLE_FOR_CANARY`, chưa ở `CANARY_MONITORING`.

## 53. Những phản mẫu cần tránh khi theo dõi đánh đổi

| Phản mẫu | Tác hại | Cách thay |
|---|---|---|
| “Nhanh hơn 30% nên cứ merge” | Không biết metric/cohort | Chốt hypothesis và guardrails |
| Chỉ đo một flagship Android | Che low-tier memory/jank | Device-tiers riêng |
| So TTID Android với first-draw iOS trực tiếp | Khác measurement semantics | App-defined UX SLI theo platform |
| Tập trung FPS trung bình | Che long stalls/frame hitches | Jank rate/distribution + context |
| Nhìn server API p95 rồi suy UX | Thiếu network/parse/render | Client-to-actionable trace |
| Cache hit 99% = chất lượng cao | Có thể hit stale/cross-account | Correct hit rate + isolation |
| Prefetch full-res mọi ảnh | RAM/network/battery tăng | Bound and context-aware |
| `NSCache` totalCostLimit = app footprint limit | Không đúng OS semantics | Instruments/footprint |
| Android `LruCache` size = peak PSS | Cache không chiếm toàn app | Memory profiler/PSS |
| Kotlin coroutine cancel = server request rollback | Server có thể commit | Idempotency/reconcile |
| Swift actor dùng chung giữa users không guard scope | Data leak | Account/generation guard |
| Bỏ auth để giảm latency | Critical security bug | Auth hard constraint |
| Báo “Đã đồng bộ” trước server ACK | Misleading/data integrity | Local vs server state |
| Xóa outbox khi disk full | Mất nội dung offline | Bảo vệ durable data |
| Giảm accessibility labels để ít re-render | Users không truy cập được | Accessibility gate |
| Chấm điểm phương án hard FAIL | Cho phép speed bù rủi ro | Filter gates trước score |
| Cho một điểm complexity chỉ dựa LOC | Che state/ops/test burden | Complexity register |
| Coi Pareto là phương án nhanh nhất | Không phải multiobjective | Non-dominated alternatives |
| Đổi trọng số sau khi nhìn số | Chọn kết quả có lợi | Versioned decision policy |
| Trộn baseline debug với candidate release | Confounding | Matched build/protocol |
| Đếm requests không có logical journey | Không biết tác động UX | Count per journey |
| P95 response size ×n thành total bytes | Percentile không là mean | Raw byte sums |
| Đo B1+B4 rồi cộng memory | Hai experiments riêng | Reset, compare independently |
| Auto-retry benchmark tới khi PASS | Che instability | Record first-run + root cause |
| “No error in 10 passes” = no jetsam | Samples/cohort hạn chế | Real device + prod diagnostics |
| Chi phí 8 dev-days = 8 ngày chắc chắn | Estimate không có uncertainty | Confidence + buffer |
| Có feature flag = rollback database | Không đảo destructive writes | Safe schema migration plan |
| Canary chưa chạy nhưng báo production WIN | Không có outcome | `ELIGIBLE_FOR_CANARY` |
| Dashboard trắng = không có incident | Có thể thiếu data | Insufficient evidence |
| Đo energy index rồi gọi mAh | Sai đơn vị | Report normalized index/method |
| Chọn B3 vì TP nhanh nhất | Cross-account leak | Security BLOCK |
| Chọn B2 vì jank thấp nhất | Vượt ST/NB/NQ/ME/EN | Multi-dimensional hard gates |
| Không có owner cho ADR/flag | Không ai xử lý incident | Explicit ownership and runbook |
| Giữ cache sau logout cho nhanh | Rò dữ liệu riêng tư | Scope/clear/authorized retrieval |
| Không xem phí vận hành sau merge | Technical debt tích lũy | Post-release cost review |

**Cốt lõi:** tối ưu đúng có thể tăng một chút độ phức tạp nếu nó được kiểm soát và đem lại giá trị, nhưng không thể làm sai dữ liệu, mất quyền truy cập hoặc đánh đổi an toàn bằng tốc độ.

## 54. Tài liệu chính thức và nguồn tham khảo

**Lưu ý:** SDK, API performance và cách báo metric có thể thay đổi theo Android, Xcode, OS và phiên bản thư viện. Các mã Kotlin/Swift trong bài là **ví dụ học tập chưa biên dịch/chạy** trên repository được giao. Đối chiếu chính xác toolchain/project trước khi dùng production.

### Android

- [Android Developers — App startup time](https://developer.android.com/topic/performance/issues/launch-time): cold/warm/hot, TTID/TTFD, báo fully drawn.
- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): startup, frame timing, release-like benchmarks.
- [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): compilation profile và hot paths.
- [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats): frame jank và context.
- [Android Developers — Android Studio Profiler](https://developer.android.com/studio/profile): memory, CPU, network.
- [Perfetto documentation](https://perfetto.dev/docs/): hệ thống tracing và FrameTimeline analysis.
- [Android Developers — Cache bitmaps](https://developer.android.com/topic/performance/graphics/cache-bitmap): bitmap memory caching principles.
- [Android Developers — Memory management](https://developer.android.com/topic/performance/memory): process memory, allocation, low-memory behavior.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent/background work và constraints.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): repositories, state, lifecycles, single source of truth.
- [Android Developers — Android vitals](https://developer.android.com/google/play/vitals): production crash/stability/performance definitions.
- [Android Accessibility](https://developer.android.com/guide/topics/ui/accessibility): TalkBack và UX semantics.

### Apple

- [Apple Developer — XCTest Performance Tests](https://developer.apple.com/documentation/xctest/performance-tests): launch/performance test framework.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): Time Profiler, allocations, leaks và hitches.
- [Apple Developer — OSSignposter](https://developer.apple.com/documentation/os/ossignposter): custom timeline intervals và signposts.
- [Apple Developer — URLSessionTaskMetrics](https://developer.apple.com/documentation/foundation/urlsessiontaskmetrics): network transaction timing.
- [Apple Developer — NSCache](https://developer.apple.com/documentation/foundation/nscache): eviction policy/cost limits.
- [Apple Developer — Image I/O](https://developer.apple.com/documentation/imageio): decoding, image representations và downsampling.
- [Apple Developer — Reducing your app’s memory use](https://developer.apple.com/documentation/xcode/reducing-your-app-s-memory-use): footprint/pressure.
- [Apple Developer — Analyzing performance of shipping apps](https://developer.apple.com/documentation/xcode/analyzing-the-performance-of-your-shipping-app): app performance telemetry trong Xcode Organizer.
- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit): production diagnostics/metrics theo SDK.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): iOS background task scheduling.
- [Apple Developer — Accessibility](https://developer.apple.com/accessibility/): VoiceOver, Dynamic Type, Reduce Motion.

### Kiến trúc, đo lường và tính đúng

- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLI/SLO và measurement discipline.
- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): controlled rollout và risk management.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): bảo mật, lưu trữ, xác thực, quyền riêng tư.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): mobile app security testing.
- [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/): accessibility expectations.

Đọc tài liệu theo **phiên bản công cụ thực tế**. Đặc biệt Apple `MetricKit` metric types và Android benchmark/test APIs có thể deprecate/chuyển tên; không tự bảo đảm snippet đã build trên mọi phiên bản. Trong release thật phải lưu **source links, version, build/protocol, sample data và reviewer**.

## 55. Kết luận

**Theo dõi đánh đổi giữa hiệu năng, chất lượng và độ phức tạp là hoạt động kỹ thuật liên tục, không phải phép chọn điểm số cao nhất tại một cuộc họp.** Mục tiêu là làm ứng dụng Android/iOS nhanh và tiết kiệm hơn **mà không làm sai dữ liệu, rò quyền, giảm accessibility hoặc tạo ra chi phí bảo trì không bền vững**.

Mười nguyên tắc cần nhớ:

1. **Tối ưu từ vấn đề người dùng thật:** đo startup, tap, jank, bytes, memory theo journeys/cohort.
2. **Chất lượng cốt lõi không thể bù trừ:** account isolation, authorization, offline durability, accessibility và stability là hard gates.
3. **Hiệu năng đa chiều:** preload/cache có thể giảm latency nhưng tăng RAM/network/battery và risk.
4. **Đo đúng nghĩa và đơn vị:** Android TTID/TTFD/PSS và iOS first draw/footprint có semantics riêng.
5. **Complexity có thật:** lifecycle, cancellations, invalidation, migrations, tests, on-call và dependencies là chi phí cần theo dõi.
6. **Hard gates trước Pareto/score:** chỉ phương án đủ điều kiện mới được xếp hạng.
7. **Pareto cho thấy đánh đổi thật:** phương án nhanh hơn không nhất thiết chi phối phương án rẻ hơn, ít tài nguyên hơn.
8. **Weighted score có giả định:** ghi rubric, trọng số, sensitivity, owner; không sửa lịch sử sau khi nhìn kết quả.
9. **Canary và rollback cần bằng chứng:** feature flag không thay data migration, chưa có production metrics không phải production PASS.
10. **Đánh giá lại sau release:** đo kết quả người dùng và chi phí duy trì thực, không giữ tối ưu chỉ vì benchmark ban đầu đẹp.

Trong tình huống RC-03, **B3 mở ảnh nhanh nhất nhưng vi phạm account isolation**, B2 vượt nhiều ngân sách, B0 chưa đạt trải nghiệm, còn B1 và B4 cùng đủ điều kiện. Với trọng số đã duyệt, B1 được **đề xuất limited canary** vì cân bằng tốc độ, RAM, bytes, energy và complexity; B4 vẫn là lựa chọn hợp lệ để nghiên cứu cho cohort khác nếu priorities và bằng chứng thay đổi.

Một quyết định tối ưu tốt là quyết định có thể **giải thích, đo lại, kiểm chứng tính đúng, đảo ngược an toàn khi cần và được bảo trì lâu dài** — chứ không chỉ đẹp nhất trong một lần benchmark.









