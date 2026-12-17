# Lựa chọn native, đa nền tảng hoặc kết hợp dựa trên bằng chứng

Khi bắt đầu một ứng dụng Android/iOS, câu hỏi thường xuất hiện rất sớm là nên viết hai app native, dùng một framework đa nền tảng hay kết hợp nhiều công nghệ. Câu trả lời không thể dựa vào xu hướng, lời quảng cáo “một codebase”, hoặc một bản demo chạy được trên hai điện thoại. Cần hiểu **sản phẩm phải làm gì, OS nào kiểm soát hành vi, rủi ro nào không thể chấp nhận, đội có thể duy trì điều gì và bằng chứng nào xác nhận lựa chọn**.

Bài **“Lựa chọn native, đa nền tảng hoặc kết hợp dựa trên bằng chứng”** thuộc chương **Giải pháp đa nền tảng**, module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Bài này tập trung vào **quy trình ra quyết định kiến trúc**: từ yêu cầu, must-have gates, POC, đo lường, tổng chi phí sở hữu đến ADR và review sau khi triển khai.

Ví dụ xuyên suốt là **FieldNotes**, ứng dụng giả định dành cho kỹ thuật viên hiện trường: tạo phiếu, chụp ảnh, quét mã, ghi chú offline, đồng bộ khi có mạng, nhận thông báo và đôi khi kết nối thiết bị Bluetooth. Bài tập và số liệu là **fixtures học tập**, không phải kết quả benchmark, khảo sát người dùng hoặc triển khai production đã xảy ra.

**Nguyên tắc:** chọn kiến trúc có bằng chứng tốt nhất cho workload và rủi ro của sản phẩm. Native, shared logic, shared UI, WebView/PWA và hybrid đều là công cụ. Không có lựa chọn nào tự động tốt nhất cho mọi ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt native, cross-platform, hybrid, shared business logic, shared UI và WebView/PWA.
2. Phân rã yêu cầu sản phẩm thành workflow, capability và platform constraints.
3. Phân biệt functional requirements với non-functional requirements và critical invariants.
4. Xác định những khác biệt Android/iOS ảnh hưởng kiến trúc: lifecycle, permissions, background, storage, UI, hardware và distribution.
5. Nhận biết yêu cầu nào bắt buộc native integration và yêu cầu nào có thể chia sẻ.
6. So sánh native UI, Flutter, React Native, Kotlin Multiplatform, Compose Multiplatform và web-centric approaches ở mức quyết định.
7. Phân tích team skills, hiring, maintenance, release cadence và ownership.
8. Tạo must-have gates trước khi dùng weighted scorecard.
9. Chọn tiêu chí, trọng số, thang điểm và evidence cho architecture decision.
10. Tính weighted score mà không dùng average để che critical failures.
11. Thiết kế POC theo vertical slice và đặt acceptance criteria trước khi thực hiện.
12. Benchmark performance bằng release builds, cùng thiết bị, workload và measurement definitions.
13. Đánh giá accessibility, platform fidelity, privacy và offline data integrity.
14. Đánh giá maturity của plugin/vendor và dependency supply chain.
15. Tính TCO trong nhiều năm, bao gồm native adapters, CI, QA, upgrades và migration.
16. Xây dựng hybrid architecture có ranh giới, source of truth và navigation ownership rõ.
17. Đánh giá khi nào nên bắt đầu bằng shared logic và khi nào nên chia sẻ UI.
18. Xác định điều kiện để đổi hướng, dừng migration hoặc thay framework.
19. Viết Architecture Decision Record (ADR) có alternatives, evidence, assumptions và residual risks.
20. Xây dựng test matrix theo platform, OS version, lifecycle, device class và integration.
21. Phân tích ba tình huống FieldNotes độc lập và kiểm tra scorecard.
22. Nhận diện anti-patterns khi chọn công nghệ theo cảm tính.
23. Trình bày quyết định cho product, engineering, security và release owners.

## 2. Từ vựng kiến trúc: cần gọi đúng mô hình

| Mô hình | UI được tạo bằng | Code có thể chia sẻ | Phần platform-specific |
|---|---|---|---|
| **Native app** | SwiftUI/UIKit và Compose/Views | Contracts, API schemas, design tokens, tests | UI, lifecycle, SDK, adapters |
| **Shared logic + native UI** | UI native riêng cho mỗi OS | Domain, validation, sync, data policies | Presentation và native services |
| **Shared UI cross-platform** | Flutter, React Native, Compose Multiplatform | UI/state và thường domain | Native modules/plugins, shell, signing |
| **Hybrid app** | Native screens kết hợp shared UI/web content | Theo từng module | Shell, routing, bridges và integrations |
| **WebView app** | HTML/CSS/JS trong WKWebView/Android WebView | Web app | Native wrapper/JS bridge |
| **PWA/web app** | Browser DOM/web runtime | Web application | Browser capabilities, install/distribution limits |

### 2.1. Native không chỉ có nghĩa “viết bằng Swift/Kotlin”

Một ứng dụng có thể có native binary nhưng UI được vẽ bằng engine riêng; có thể có shared Kotlin logic chạy trên iOS; hoặc một native shell chứa WebView. Khi đánh giá, hãy phân biệt:

- **Native toolchain/binary:** build và chạy theo target OS/ABI.
- **Native UI controls:** control do UIKit/SwiftUI hoặc Android UI framework quản lý.
- **Native APIs:** camera, permissions, Bluetooth, Keychain/Keystore, background APIs.
- **Native lifecycle:** Activity/process, App/Scene và callbacks.
- **Native user experience:** navigation, input, accessibility và conventions.
- **Native ownership:** đội có thể debug, upgrade, ký và phát hành.

Một giải pháp có thể native ở một lớp và cross-platform ở lớp khác. Đừng ép tất cả vào một nhãn.

### 2.2. Cross-platform không đồng nghĩa một codebase duy nhất

Một app có thể chia sẻ domain nhưng giữ UI native; chia sẻ UI nhưng giữ camera native; hoặc dùng WebView cho help center. Đếm số repo/file không đo được ranh giới kiến trúc, rủi ro hay chi phí.

### 2.3. Hybrid không phải “giải pháp tạm”

Hybrid có thể là kiến trúc lâu dài nếu module boundaries rõ: native shell sở hữu lifecycle/authentication/system navigation; shared UI sở hữu một số workflows; WebView hiển thị nội dung; native adapters quản lý hardware. Hybrid trở nên khó bảo trì khi có hai nguồn state, hai navigation roots hoặc nhiều bridge tùy tiện.

## 3. Bắt đầu bằng product outcomes, không bắt đầu bằng framework

### 3.1. Mô tả công việc người dùng

Với mỗi workflow, viết:
- Ai thực hiện và trong bối cảnh nào;
- Điều kiện mạng, thiết bị và quyền;
- Input/output và trạng thái thành công;
- Hành vi khi user cancel, app background hoặc OS terminate;
- Dữ liệu cần lưu và thời điểm được xem là durable;
- Hậu quả nếu workflow thất bại.

Ví dụ “tạo phiếu” chưa đủ. Phải làm rõ kỹ thuật viên có thể lưu phiếu khi offline, chụp ảnh dung lượng lớn, thoát app, đăng nhập lại và tiếp tục đồng bộ hay không.

### 3.2. Phân rã workflow thành capability

| Workflow | Capability | Platform dependency |
|---|---|---|
| Tạo phiếu | Form, validation, local transaction | UI/input, database |
| Chụp ảnh | Camera preview/capture, file ownership | Camera SDK, permissions |
| Quét mã | Camera/decoder | Camera, hardware |
| Kết nối thiết bị | BLE scan/connect | Bluetooth stack/permissions |
| Lưu offline | DB, encryption, outbox | Storage/secure key |
| Đồng bộ | Network, retries, background scheduling | OS scheduler/network |
| Nhận việc | Push, deep link, routing | APNs/FCM/notifications |
| Đăng nhập | OAuth/biometrics/secure token | Browser/Keychain/Keystore |

### 3.3. Tách happy path khỏi edge cases

Một POC chỉ chụp được ảnh khi app đang foreground và permission đã granted chưa chứng minh camera workflow đạt yêu cầu. Liệt kê:
- Permission denied/revoked/limited;
- Camera interrupted;
- Device storage full;
- App process killed;
- Network offline/unstable;
- Account switched;
- Backend schema changed;
- OS delays background work;
- User uses assistive technology.

### 3.4. Định lượng outcome

Ví dụ:
- Tỷ lệ phiếu được lưu bền vững;
- Tỷ lệ sync ACK đúng, không duplicate;
- Thời gian mở màn hình chính p50/p95;
- Tỷ lệ thao tác camera thành công theo device cohort;
- Tỷ lệ workflow hoàn tất với TalkBack/VoiceOver;
- Crash/ANR/hang rate theo đúng nguồn và mẫu số;
- Chi phí build/release và thời gian đưa feature tới user.

Không đặt target giả định rồi gọi là requirement đã được user xác nhận. Mỗi target phải có owner, rationale và cách đo.

## 4. Phân biệt functional requirements, quality attributes và invariants

### 4.1. Functional requirements

Mô tả tính năng: chụp ảnh, tạo phiếu, tìm kiếm, gửi thông báo, kết nối BLE, xem dashboard. Chúng có thể thay đổi theo product scope.

### 4.2. Quality attributes

Mô tả mức chất lượng: startup, responsiveness, accessibility, reliability, maintainability, portability, privacy, energy use, scalability và testability. Các thuộc tính này cần scenarios có stimulus, context, expected response và measurement.

### 4.3. Critical invariants

Một invariant phải luôn đúng, không được đánh đổi bằng weighted average:
- User B không thể đọc phiếu/ảnh của User A;
- UI chỉ báo “đã lưu” sau durable local commit theo contract;
- Outbox không đánh dấu synced trước server ACK;
- Logout/account switch không để lộ cache cũ;
- Secrets không rò qua logs/analytics/bridge;
- User có quyền truy cập trợ năng vẫn hoàn tất workflow cốt lõi.

Nếu một framework/architecture không chứng minh được invariant, đó là **must-have gate fail** cho tới khi có mitigation và evidence.

### 4.4. Phân loại risk theo impact và reversibility

| Risk | Ví dụ | Cách xử lý |
|---|---|---|
| Critical/data/security | Tenant leak, mất phiếu, token leak | Gate bắt buộc, test độc lập, STOP nếu fail |
| High/platform | Camera/BLE/background không ổn định | POC và device matrix |
| Medium/UX | Navigation/keyboard khác conventions | Usability/accessibility test |
| Medium/operations | Build plugin khó nâng cấp | CI spike, owner, TCO |
| Low/reversible | Cosmetic mismatch nhỏ | Backlog và design decision |

Không lấy probability thấp làm lý do bỏ qua impact critical. Cần đánh giá cả khả năng phát hiện, rollback/mitigation và số người bị ảnh hưởng.

## 5. Evidence hierarchy: loại bằng chứng nào đáng tin?

### 5.1. Thang bằng chứng

1. **User/workflow evidence:** quan sát task thật, usability sessions, field research, support patterns.
2. **Platform documentation:** API guarantees, lifecycle, OS policies, supported devices, deprecations.
3. **Reproducible POC:** exact framework/plugin/toolchain version, device, source commit và steps.
4. **Controlled benchmark:** same workload/device/OS/build mode, repeated measurements.
5. **Automated tests:** unit, contract, integration, device UI, lifecycle, accessibility và security tests.
6. **Production telemetry:** cohort/denominator rõ, privacy-compliant, data freshness và coverage được biết.
7. **Team delivery evidence:** cycle time, CI failures, defect rate, maintenance effort, incident ownership.
8. **Community sentiment/vendor claims:** useful for discovery, không đủ làm gate hoặc benchmark.

### 5.2. Bằng chứng phải có provenance

Một số đo performance cần kèm device model, OS version, framework/plugin version, release/debug mode, workload, repetitions và measurement tool. Một test report cần commit, build digest, test data, environment và result. Một ý kiến “framework này nhanh” không có các thông tin đó chỉ là claim.

### 5.3. Phân biệt fact, assumption và hypothesis

- **Fact:** đã quan sát/đo hoặc được tài liệu chính thức xác nhận.
- **Assumption:** tạm dùng để planning, cần owner xác nhận.
- **Hypothesis:** dự đoán sẽ được POC/test kiểm.
- **Unknown:** chưa có bằng chứng.
- **Decision:** lựa chọn có thẩm quyền, gắn rationale và review trigger.

Không chuyển “team nghĩ Flutter dễ hơn” thành fact. Ghi rõ ai nói, dựa trên trải nghiệm nào và điều gì sẽ bác bỏ nhận định.

### 5.4. Confidence không đồng nghĩa nhiều slide

Một POC có 20 screens mock nhưng không tích hợp camera, offline DB hoặc process death có confidence thấp với FieldNotes. Một vertical slice nhỏ nhưng chứng minh camera interruption → local save → process kill → restore → sync ACK có thể có giá trị cao hơn.

## 6. Lập requirements matrix theo platform trước khi chấm framework

### 6.1. Một feature có thể có semantics khác nhau

| Feature | Android cần kiểm | iOS cần kiểm | Rủi ro kiến trúc |
|---|---|---|---|
| Navigation/back | System back/predictive back, task stack | Navigation stack, swipe-back, scene | Shared UI phải thích nghi |
| Camera | CameraX/Camera2, permission/version/device | AVFoundation, usage description, interruptions | Native pipeline/adapter |
| Media picker | Photo Picker, URI grants | Photos picker, limited library | File ownership |
| Background sync | WorkManager, Doze, foreground restrictions | BGTaskScheduler/background modes | Không bảo đảm giờ chạy |
| Notifications | Runtime notification permission, channels | Authorization, categories/APNs | Shell/config khác |
| Secure storage | Keystore, BiometricPrompt | Keychain, LocalAuthentication | Key lifecycle |
| BLE | Scan/connect permissions, foreground/background | CoreBluetooth states/background modes | Hardware/device matrix |
| Location | Approximate/precise, foreground/background | Reduced/full accuracy, Always/When In Use | Permission semantics |
| Accessibility | TalkBack, font scale | VoiceOver, Dynamic Type | Semantics and focus |
| App links | Android App Links/intent filters | Universal Links/associated domains | Signing/domain config |

### 6.2. Ghi requirement theo capability, không theo framework

Không ghi “Flutter plugin phải hỗ trợ camera”. Ghi:
- Live preview với orientation đúng;
- Capture khi app chuyển background phải cancel an toàn;
- Permission denied có đường recovery;
- Ảnh được lưu bền vững và mã hóa theo policy;
- EXIF/location metadata được giữ hoặc xóa theo product privacy;
- Camera unavailable có fallback;
- Android/iOS target device coverage rõ.

Sau đó mới đánh giá plugin/native API có đáp ứng hay không.

### 6.3. NFR có target và measurement

Một NFR tốt có **scenario + metric + target + scope**. Ví dụ: “Trên thiết bị Android low-tier thuộc support matrix, màn hình tạo phiếu hiển thị interactive state p95 dưới 2 giây trong release build, với dataset và cache state được cố định.” Target này cần product/engineering owner xác nhận; không mặc định dùng cho mọi app.

### 6.4. Không tạo target không thể đo

“App phải nhanh”, “native-like”, “offline tốt”, “hỗ trợ mọi thiết bị” là những câu chưa đủ. Chuyển thành:
- Startup p50/p95 theo device tier;
- Jank/frame-time theo refresh rate;
- Offline save durability test;
- Backlog age và retry policy;
- OS/device support matrix;
- Screen reader task completion;
- Permission recovery path.

## 7. Must-have gates: loại phương án không đạt yêu cầu critical

### 7.1. Gate phải đứng trước weighted score

Một phương án có thể đạt 95 điểm vì UI consistency/team fit nhưng không thể đảm bảo tenant isolation hoặc offline durability. Không được chọn bằng cách để điểm cao bù cho một lỗi critical. Đánh dấu **PASS / FAIL / UNKNOWN / NOT_RUN / BLOCKED / N/A có lý do**.

### 7.2. Ví dụ must-have gates cho FieldNotes

| Gate | Bằng chứng tối thiểu | Nếu chưa đạt |
|---|---|---|
| Tenant isolation | Account switch/cache/ACL tests | NO-GO |
| Local durability | Save→kill→reopen tests | NO-GO |
| Sync correctness | Outbox ACK/idempotency contract | NO-GO |
| Camera capability | Device POC, permission/interruption tests | HOLD/NO-GO |
| Background constraints | OS scheduler POC và fallback UX | HOLD |
| Accessibility | VoiceOver/TalkBack critical flows | HOLD/NO-GO theo policy |
| Privacy | SDK data-flow and egress review | NO-GO nếu leak |
| Build/release | Clean Android+iOS signed pipeline | HOLD |
| Ownership | Named Android/iOS/shared owners | HOLD |
| OS support | Minimum/target versions feasible | NO-GO nếu unsupported |

### 7.3. Unknown không phải pass

Nếu plugin chưa test trên iOS deployment target, gate là UNKNOWN. Nếu app build không được vì missing signing environment, đó là BLOCKED chứ không phải framework failure. Nếu feature chưa được test, NOT_RUN. Giữ nguyên trạng thái để quyết định đúng.

### 7.4. Gate có thể có mitigations

Nếu background execution không thể bảo đảm thời điểm, product có thể đổi requirement sang “sync opportunistically, show pending state, foreground retry”. Mitigation chỉ hợp lệ nếu product owner chấp nhận behavior và POC/test chứng minh data không mất. Không hạ gate bằng cách đổi tên vấn đề.

## 8. Chọn mức chia sẻ: domain, UI, shell và integrations

### 8.1. Bốn lớp chia sẻ độc lập

1. **Domain/business logic:** validation, pricing, rules, sync state machine.
2. **Data/network:** API client, serialization, repository, database abstraction.
3. **Presentation/UI:** component tree, state, navigation, animations.
4. **Platform shell/capabilities:** lifecycle, permissions, camera, notifications, background, signing.

Một app có thể share domain 90%, UI 0%, platform adapters 0%; hoặc share UI nhiều nhưng native capability modules vẫn tách. Tỷ lệ chia sẻ cần tính theo layer và ownership.

### 8.2. Khi shared logic là bước đầu hợp lý

- Quy tắc nghiệp vụ phải nhất quán;
- UI có platform conventions mạnh;
- Team Android/iOS đã có native skills;
- Native APIs quan trọng hoặc plugins chưa trưởng thành;
- Muốn giảm duplicated validation/sync bugs mà không đổi presentation.

KMP là một lựa chọn, nhưng shared contracts, generated API clients hoặc domain package khác cũng có thể đạt mục tiêu.

### 8.3. Khi shared UI mang lại giá trị

- Screens tương tự về interaction và visual language;
- UI changes diễn ra thường xuyên;
- Team có kỹ năng framework;
- Native capabilities có adapters ổn định;
- POC chứng minh accessibility/performance/keyboard/navigation đạt;
- Product chấp nhận một số platform-specific UI decisions.

### 8.4. Khi hybrid là lựa chọn phù hợp

- Existing native app cần thêm một workflow shared;
- Một số màn web/content cần update nhanh;
- Camera/AR/payment/native SDK cần giữ platform-native;
- Migration từng phần giảm risk hơn rewrite;
- Có ownership rõ giữa shell và embedded runtime.

### 8.5. Khi full native là lựa chọn hợp lý

- Hardware/OS integration là product differentiator;
- Platform-specific UX, extensions hoặc accessibility sâu;
- Native SDK APIs thay đổi nhanh và plugin ecosystem yếu;
- Có đội native đủ năng lực và release cadence phù hợp;
- Tổng chi phí hai implementations chấp nhận được.

### 8.6. Khi WebView/PWA có thể đủ

- Sản phẩm chủ yếu content, catalog, forms hoặc dashboards;
- Online-first và browser APIs đủ;
- Native capabilities ít, bridge nhỏ và allowlisted;
- Team web mạnh, cần chia sẻ với desktop;
- App không yêu cầu offline transaction/hardware behavior mà web platform không đáp ứng.

## 9. So sánh nhóm giải pháp theo điều kiện thực tế

### 9.1. Bảng lựa chọn định tính

| Approach | Thường phù hợp | Cần chứng minh | Rủi ro chính |
|---|---|---|---|
| Native UI/logic | Hardware, OS UX, platform-specific app | Hai đội và parity/TCO | Duplicated features |
| KMP shared logic + native UI | Domain cần consistency, UI cần native | Kotlin/Swift interop, libraries | Shared module ownership |
| Flutter | Shared custom UI, design consistency | Platform views, plugins, accessibility | Engine/plugin integration |
| React Native | React/TS team, host components | Native module/SDK, New Architecture | Native dependency graph |
| Compose Multiplatform | Kotlin/Compose team, shared UI | iOS rendering/interop and libraries | iOS integration maturity |
| WebView/PWA | Content/web-centric | Browser APIs, bridge/security, offline | Browser/lifecycle limitations |
| Hybrid | Existing app + selective sharing | Navigation/state/ownership | Multiple runtimes |

### 9.2. Flutter: khi custom UI đáng giá

Flutter custom rendering giúp consistency và control trên UI tree. Phải chứng minh camera preview/platform views, accessibility, keyboard/text input, startup, memory, plugin maturity và lifecycle. Đội vẫn cần Kotlin/Swift để sửa plugin/hardware issues. Không chọn chỉ vì widget demo đẹp.

### 9.3. React Native: khi host-native components và TS skills phù hợp

React Native dùng host components và Fabric/New Architecture. Cần kiểm native modules, SDK compatibility, Codegen, JS runtime work, deep links, push, payment, app lifecycle và dependency upgrade. JSI giảm một số bridge overhead, không thay profiling.

### 9.4. KMP: khi domain sharing giải quyết drift

KMP phù hợp nếu business logic/sync/data policies là phần cần thống nhất nhưng UI cần SwiftUI/UIKit và Compose/Views. Kiểm library support, Kotlin/Native interop, API ergonomics, Gradle/Xcode build, concurrency và iOS owner. Không mặc định share database layer nếu driver/migration/transactions chưa chứng minh.

### 9.5. Compose Multiplatform: khi shared Kotlin UI có POC tốt

CMP có thể share screens và vẫn embed native components. Cần kiểm iOS renderer, text/input, accessibility, native interop, memory, lifecycle và library support. “Stable framework” không có nghĩa mọi dependency/feature đã production-ready.

### 9.6. Native + web: khi web content có vòng đời riêng

Help center, policies và knowledge base có thể là web content trong WebView; app shell giữ auth, navigation, secure storage và core workflows. Bridge cần origin allowlist, schema validation, user authorization, cookie policy và process recovery. Đừng đưa toàn bộ offline business logic vào web chỉ vì content screens dùng web.

## 10. Platform behavior và lifecycle có thể đảo quyết định

### 10.1. Android process/lifecycle

Activity recreation, process death, task stack, Doze, background execution limits, permission changes và device-specific power management có thể ảnh hưởng shared runtime. Framework không làm OS ngừng quản lý process. Persist state trong DB, xử lý restore và chạy work qua native scheduler theo constraints.

### 10.2. iOS app/scene lifecycle

Scene có thể inactive/background, app bị suspend/terminate và background task được cấp thời gian theo OS. UIKit/SwiftUI host vẫn kiểm soát lifecycle kể cả khi UI là Flutter/React Native/CMP. Không dựa một JS Promise/Dart Future/coroutine đang ở RAM để bảo đảm sync sau kill.

### 10.3. Background requirement phải được thương lượng

Nếu product yêu cầu “upload trong 30 giây kể cả app force-quit”, điều đó có thể không khả thi theo platform policies. Cần thay requirement thành durable queue + opportunistic background + foreground recovery, hoặc chọn native API phù hợp khi OS cho phép. Không framework nào có thể vượt policy của OS.

### 10.4. Permission state không phải Boolean

Granted/denied/limited/restricted/revoked/one-time/provisional có semantics khác nhau. Shared abstraction cần giữ đủ trạng thái và recovery action. Nếu adapter map mọi trường hợp về true/false, UI sẽ không giải thích đúng cách mở Settings, chọn limited photos hoặc thử lại.

### 10.5. System UI và user expectations

Navigation/back, keyboard, safe area, share sheet, date picker, photo picker, notification settings và biometric prompt có thể khác. Native controls có thể giảm công sức tái tạo semantics; custom renderer/shared UI phải kiểm soát cụ thể.

## 11. Offline data, security và privacy là architecture gates

### 11.1. Local save phải bền vững

Nếu app báo “Saved” trước DB transaction commit, framework không cứu được UX. Kiểm save→process kill→reopen, DB migrations, file attachments, disk full, encryption keys và account switch. Ghi rõ local saved khác server synced.

### 11.2. Outbox/server ACK

Một mutation phải có stable operation ID/idempotency key. Outbox chỉ chuyển sang confirmed sau server commit/ACK theo contract. Network retries không được tạo duplicate work order. Background scheduling là cơ hội gửi, không là bằng chứng đã gửi.

### 11.3. Tenant isolation

Account A logout, account B login: DB rows, thumbnails, files, cache, pending requests và key references phải tách. Backend kiểm authorization theo principal; client shared state không phải security boundary. Một lần B thấy nội dung A là P0, không dùng weighted average để bù.

### 11.4. Native secure storage

Android Keystore/BiometricPrompt và iOS Keychain/LocalAuthentication có policy riêng. Chọn framework cần chứng minh adapter giữ key lifecycle, invalidation, device lock và account binding. Không lưu token trong JS/Dart bundle, shared preferences hoặc UserDefaults plaintext.

### 11.5. SDK telemetry và data flow

Crash/analytics SDK có thể thu device metadata, IP, URLs, breadcrumbs, attachments. Rà Apple App Privacy, PrivacyInfo.xcprivacy, Google Play Data safety, consent, retention và vendor processors theo behavior thực. Một abstraction analytics chung không chứng minh native SDK không auto-collect.

### 11.6. Security bridge

Platform channel/TurboModule/FFI/JS bridge đều là trust boundaries. Allowlist methods, validate typed input, cap payload, enforce backend authorization và audit sensitive actions. Không expose arbitrary file read, URL open, token access hoặc native command execution.

## 12. Performance, UX và accessibility: phải đo theo workload

### 12.1. Không có benchmark framework chung cho mọi sản phẩm

Một app catalog scroll-heavy khác app camera, BLE và offline sync. Xác định workload:
- Cold/warm startup và first interactive screen;
- List rendering, scrolling, image decode;
- Text input, keyboard, animation và navigation;
- Native capability calls;
- DB reads/writes và large attachments;
- Background/foreground transitions;
- Memory pressure, battery và long sessions.

### 12.2. Frame budget và refresh rate

Ở 60 Hz, frame cadence khoảng **16,67 ms**; ở 120 Hz khoảng **8,33 ms**. Đây không phải ngân sách cho một hàm riêng lẻ. UI/main thread, layout, JS/Dart/Kotlin runtime, raster/GPU, native composition và I/O đều ảnh hưởng. Đo frame time/jank trên thiết bị hỗ trợ refresh rate của user base.

### 12.3. Performance protocol

Mỗi benchmark phải ghi:
- Exact source commit và signed/release build;
- Framework/runtime/plugin versions;
- Device model, RAM/SoC, OS version, refresh rate;
- Thermal/battery/power mode;
- Cache state, dataset size và network condition;
- Number of repetitions và warm-up;
- p50/p95, frame/jank, startup, memory peak, CPU/GPU, battery;
- Tool version, raw traces và analysis method.

Không so emulator với thiết bị thật, debug với release hoặc dataset khác nhau.

### 12.4. UX evidence

Dùng task completion rate, time-on-task, error/recovery rate, accessibility task completion và qualitative feedback. Screenshot pixel equality không đo focus order, spoken feedback, keyboard action hoặc native navigation expectation. Kiểm TalkBack/VoiceOver, font scaling/Dynamic Type, RTL, keyboard/IME và safe areas.

### 12.5. Performance gate phải dựa trên product targets

Nếu camera preview cần real-time frame processing, define frame latency/drop rate. Nếu dashboard chỉ tải sau thao tác user, startup/interactive time và data consistency có thể quan trọng hơn animation FPS. Chọn metrics phù hợp workflow, không dùng một benchmark tổng quát để quyết định.

## 13. Plugin và native SDK maturity: đánh giá dependency chứ không chỉ framework

### 13.1. Plugin due diligence

| Tiêu chí | Evidence cần có |
|---|---|
| API coverage | Use-case matrix Android/iOS |
| Version support | Framework, OS, toolchain compatibility |
| Architecture support | Fabric/TurboModules, Flutter plugin, KMP targets |
| Maintenance | Release cadence, maintainers, issue response |
| Reliability | Integration tests, known issues, crash history |
| Security | Data flow, vulnerabilities, license, provenance |
| Permissions | Manifest/Info.plist/entitlements/runtime flow |
| Background | OS constraints and real-device tests |
| Exit strategy | Native replacement/fork/migration path |
| Ownership | Named internal owner and support plan |

### 13.2. “Plugin exists” không có nghĩa feature complete

Một camera plugin có thể chỉ mở picker, không có preview/manual focus/torch. Một BLE plugin có thể scan foreground nhưng không xử lý background reconnect. Một biometric plugin có thể không hỗ trợ key invalidation. Viết capability acceptance criteria trước khi đánh giá package.

### 13.3. Critical plugin risk

Nếu plugin là single point of failure cho auth, secure storage, camera hoặc offline DB, cần:
- Pin version và kiểm changelog;
- Có owner hiểu native implementation;
- Theo dõi advisories/deprecations;
- Có test trên target OS;
- Có fallback/replace plan;
- Định kỳ kiểm compatibility với framework upgrade.

### 13.4. Fork và vendor lock-in

Fork giải quyết blocker ngắn hạn nhưng tạo upstream merge, security patch và release ownership. Vendor SDK có thể ràng buộc data format hoặc service contract. Tính chi phí migration/exit, không chỉ integration day-one.

## 14. Team capability và operating model

### 14.1. Skill matrix

| Kỹ năng | Native | Flutter | React Native | KMP/CMP | WebView |
|---|---|---|---|---|---|
| Swift/iOS lifecycle | Cốt lõi | Cần cho adapters | Cần cho modules | Cốt lõi khi native UI | Cần cho shell |
| Kotlin/Android | Cốt lõi | Cần cho adapters | Cần cho modules | Cốt lõi | Cần cho shell |
| Dart | Không bắt buộc | Cốt lõi | Không bắt buộc | Không bắt buộc | Không bắt buộc |
| TypeScript/React | Không bắt buộc | Không bắt buộc | Cốt lõi | Không bắt buộc | Có thể dùng web |
| Kotlin Multiplatform | Optional | Không bắt buộc | Không bắt buộc | Cốt lõi | Không bắt buộc |
| Web/DOM/CSS | Optional | Optional | Optional | Optional | Cốt lõi |
| Native debugging/release | Cần | Cần | Cần | Cần | Cần |

Cross-platform thay đổi phân bố kỹ năng, không loại bỏ kỹ năng platform.

### 14.2. Ownership theo capability

Chỉ định:
- Android native owner;
- iOS native owner;
- Shared runtime/UI owner;
- Data/offline/sync owner;
- Security/privacy reviewer;
- Build/release owner;
- Plugin/vendor owner;
- QA/accessibility owner.

Một người có thể giữ nhiều vai trò trong team nhỏ, nhưng không được để capability critical không có owner.

### 14.3. On-call và incident response

Khi lỗi chỉ xảy ra trên iOS native plugin, team shared UI vẫn cần phối hợp với iOS owner. Khi Android background scheduler không chạy, không đổ lỗi chung cho “cross-platform”. Incident runbook cần build ID, OS cohort, plugin version, reproduction steps và data-safe recovery.

### 14.4. Hiring và retention

Đánh giá framework theo kỹ năng hiện có có thể giảm time-to-market, nhưng cũng tạo concentration risk. Tính chi phí tuyển dụng/đào tạo, khả năng thay thế người giữ native modules và cộng đồng/market support. Không chọn framework chỉ vì một developer chủ chốt thích nó.

## 15. Build, CI/CD và store release: vẫn phải vận hành từng platform

### 15.1. Toolchains

- Android: Gradle, Android Gradle Plugin, SDK/NDK khi cần, AAB signing, Play tracks.
- iOS: macOS/Xcode, Swift/Objective-C toolchain, provisioning, entitlements, signing, App Store Connect.
- Flutter: Flutter/Dart SDK, engine artifacts, plugin registrant.
- React Native: Node, Metro, Hermes, Codegen, Gradle/Xcode/native modules.
- KMP/CMP: Kotlin Gradle plugin, Kotlin/Native, framework export, CocoaPods/SPM integration.
- WebView/PWA: web bundler, asset versioning, browser compatibility và native shell.

### 15.2. Clean reproducible build

Pin toolchain versions, lock dependencies, preserve generated code contracts, run clean Android/iOS builds and signing. Record source commit, build number, artifact digest, native symbols, framework/plugin versions. A successful shared compile does not prove both platform binaries build.

### 15.3. CI runners và signing

Full iOS build/sign/device testing needs macOS/Xcode. Android build can run on supported CI environments but native SDK/NDK and signing still require controlled toolchain. TCO includes macOS runners, signing secrets, provisioning renewal, device farm and release approvals.

### 15.4. Platform releases are independent

Android and iOS have different store review, staged/phased rollout, versioning and update adoption. One shared source commit can produce different binary identities and different rollout states. Track each platform build separately and keep backend compatibility across active versions.

### 15.5. Upgrade strategy

Schedule framework/plugin upgrades, OS beta testing, target SDK/Xcode updates, security fixes and migration. Do not defer upgrades until mandatory store deadlines. Dependency graph upgrades can take longer than application code changes.

## 16. Total cost of ownership (TCO): so sánh theo vòng đời

### 16.1. Các thành phần chi phí

TCO nên tính:
- Discovery, architecture, migration and learning;
- UI/domain implementation;
- Native adapters/plugins and SDK integration;
- Android/iOS build and signing infrastructure;
- QA, device coverage and accessibility;
- Framework/plugin upgrades;
- Security/privacy review and dependency audits;
- Incident response, maintenance and on-call;
- Hiring/training/retention;
- Exit strategy and migration to another architecture.

### 16.2. Planning model

\[
TCO_{3y}=C_{initial}+C_{native\ integration}+C_{CI}+C_{QA}
+C_{upgrades}+C_{operations}+C_{people}+C_{exit}.
\]

Đây là mô hình planning, không phải công thức kế toán chuẩn. Ước lượng theo loaded labor cost, vendor/tool fees, device/runner costs, effort, uncertainty và risk impact.

### 16.3. Chi phí hidden của shared UI

Shared UI có thể giảm duplicate implementation nhưng tăng:
- Native adapters và platform-specific exceptions;
- Plugin debugging;
- Renderer-specific performance/accessibility fixes;
- Toolchain and generated-code maintenance;
- Framework upgrade coupling;
- Cross-platform regression matrix.

Phải đo net effect, không chỉ số file được loại bỏ.

### 16.4. Chi phí hidden của native

Native có thể giảm abstraction/plugin risk nhưng tăng:
- Hai UI implementations;
- Parity and regression coordination;
- Shared business logic strategy;
- Two release trains and QA matrices;
- Duplicated bug fixes and design-system maintenance.

Native cũng cần architecture để giảm duplicated business rules.

### 16.5. Scenario và sensitivity analysis

Tính base/optimistic/pessimistic case cho hiring, plugin maintenance, CI, QA, upgrade frequency và migration. Nếu thứ hạng đổi khi tăng native integration effort 20%, quyết định nhạy cảm; cần POC thêm. Không trình bày một số TCO giả chính xác tới hàng đơn vị.

### 16.6. Chi phí cơ hội

Framework có thể tăng tốc feature delivery nhưng làm team mất thời gian học/build. Native có thể tốn hai implementations nhưng giảm delay với OS APIs. So **time to validated user value**, defect/incident cost và long-term ownership, không chỉ time to first screen.

## 17. Migration và hybrid adoption: tránh rewrite toàn bộ

### 17.1. Vertical slice thay vì big bang

Chọn một workflow end-to-end có thể kiểm chứng: validation → local save → offline state → process death → sync ACK. Tích hợp shared module vào Android/iOS hiện tại, so behavior và chi phí. Nếu đạt mới mở rộng.

### 17.2. Chia module theo ownership

Mỗi module có:
- Public contract/version;
- Source of truth cho state;
- Lifecycle owner;
- Error/cancellation semantics;
- Native dependency list;
- Build/release integration;
- Test matrix;
- Maintainer and on-call.

### 17.3. Navigation ownership

Native shell và embedded Flutter/React Native/WebView/CMP screen không được cùng sở hữu root navigation. Quy định deep links, back gestures, modal, status bar, safe area, orientation, restoration và logout behavior.

### 17.4. Shared auth/session state

Chọn một source of truth cho account/tenant/token. Không để native shell, JS runtime và WebView mỗi nơi giữ session cache không đồng bộ. Bridge chỉ chuyển typed events/claims tối thiểu, không copy raw credentials sang nhiều runtimes.

### 17.5. Khi nào dừng migration

Dừng hoặc giới hạn shared layer nếu:
- Critical plugin không support target OS;
- Accessibility/performance không đạt;
- Native integration cost vượt code reuse;
- Platform-specific conditionals áp đảo;
- Team không thể sở hữu runtime/CI;
- Exit/migration cost tăng vượt benefit;
- POC không đáp ứng must-have gate.

Không sunk-cost chỉ vì đã viết nhiều code.

## 18. Weighted scorecard: dùng để làm rõ trade-offs, không thay thế judgment

### 18.1. Chọn tiêu chí gắn với product requirements

Ví dụ tiêu chí:
- Native API/hardware coverage;
- Offline/data integrity;
- Platform UX/accessibility;
- Performance/energy;
- Shared code value;
- Plugin/library maturity;
- Team skills/time to market;
- CI/release complexity;
- Long-term ownership/TCO.

Không thêm tiêu chí chỉ vì dễ chấm điểm. Mỗi tiêu chí phải có định nghĩa, evidence source và owner.

### 18.2. Chấm điểm có trọng số

Gán trọng số \(w_i\) sao cho tổng bằng 100. Chấm mỗi phương án \(s_i\) từ 1 đến 5:
- 1: không phù hợp hoặc risk rất cao;
- 2: yếu, cần mitigation lớn;
- 3: đáp ứng với trade-offs rõ;
- 4: phù hợp, có evidence tốt;
- 5: rất phù hợp với evidence mạnh.

\[
\text{Weighted score}=
\frac{\sum_i w_i s_i}{5\sum_i w_i}\times100\%.
\]

Nếu tổng weight=100, maximum points=500. Điểm này **không phải probability thành công**, cũng không phải benchmark performance.

### 18.3. Mọi score phải có evidence

Một dòng scorecard nên có:
- Criteria definition;
- Weight and rationale;
- Score per alternative;
- Evidence/reference;
- Assumptions and unknowns;
- Confidence (high/medium/low);
- Mitigation/cost;
- Reviewer/owner.

Không ghi React Native “5” vì team nghe nói dễ; cần POC hoặc delivery evidence. Không ghi Flutter “5” cho camera nếu chỉ test photo picker mà requirement cần live camera analysis.

### 18.4. Không cộng bù critical gate

Nếu tenant isolation FAIL, phương án không đủ điều kiện dù tổng score 98%. Weighted score chỉ so các phương án **đã qua must-have gates**, hoặc làm exploratory comparison với FAIL được hiển thị rõ và không được lựa chọn.

### 18.5. Tránh false precision

92% và 89% không có nghĩa architecture A chính xác hơn B 3% trong thực tế. Chúng là một cách cấu trúc thảo luận theo weights/ratings. Nếu confidence thấp hoặc score gần nhau, POC bổ sung và sensitivity analysis quan trọng hơn phần trăm.

### 18.6. Sensitivity analysis

Thử:
- Tăng weight hardware/offline;
- Giảm weight code reuse;
- Thay team skills assumptions;
- Tăng plugin maintenance cost;
- Giả định framework upgrade mỗi năm;
- Giả định một critical plugin ngừng support.

Nếu phương án thắng thay đổi dễ dàng, quyết định nhạy cảm; ghi điều kiện khiến ADR phải review lại.

## 19. POC: thiết kế thử nghiệm để trả lời câu hỏi có rủi ro

### 19.1. POC không phải prototype marketing

POC phải kiểm một hypothesis cụ thể. Ví dụ:
- “KMP shared sync logic có thể được gọi ổn định từ Kotlin Android và Swift iOS”;
- “Flutter platform view đáp ứng camera preview latency và accessibility”;
- “React Native New Architecture plugin thanh toán hoạt động trên hai OS”;
- “WebView bridge chỉ expose allowlisted navigation và không rò session”.

### 19.2. Chọn vertical slice rủi ro cao

FieldNotes nên thử:
1. Permission request → camera capture → local encrypted file;
2. DB transaction → app process kill → restore;
3. Outbox → network retry → server ACK/idempotency;
4. Account A logout → account B login → cache isolation;
5. Background scheduling khi OS trì hoãn;
6. TalkBack/VoiceOver trong form nhập dài;
7. Native control embedded trong shared UI;
8. Clean signed build Android/iOS.

### 19.3. Acceptance criteria trước khi code

Mỗi POC có:
- Hypothesis;
- Scope/non-scope;
- Exact framework/plugin/toolchain version;
- Target devices/OS;
- Test data and workload;
- Metric/threshold;
- Required invariants;
- Owner/reviewer;
- Timebox;
- Exit/decision rule.

Nếu không đặt success criteria trước, POC dễ được gọi là thành công chỉ vì code chạy.

### 19.4. POC evidence record

~~~yaml
poc:
  id: "POC-CROSS-001"
  hypothesis: "Shared domain can preserve identical sync semantics"
  candidate: "kmp_shared_logic_native_ui"
  versions:
    kotlin: "PINNED_VERSION"
    androidToolchain: "PINNED_VERSION"
    xcode: "PINNED_VERSION"
  workloads:
    - "offline_save_then_process_kill"
    - "retry_then_server_ack"
    - "account_switch"
  devices:
    android: ["DEVICE_AND_OS"]
    ios: ["DEVICE_AND_OS"]
  criteria:
    dataDurability: "MUST_PASS"
    idempotency: "MUST_PASS"
    p95Latency: "APPROVED_TARGET"
    buildReproducibility: "MUST_PASS"
  result:
    status: "NOT_RUN"
    evidence: []
    owner: "ASSIGNED_OWNER"
~~~

Đây là template, không phải POC đã chạy. Không điền PASS trước khi có evidence.

### 19.5. Timebox và decision gate

POC có thể giới hạn 1–3 tuần tùy scope, nhưng không chọn duration tùy tiện. Timebox nên đủ test critical APIs/build/lifecycle, không cần hoàn thiện UI toàn sản phẩm. Nếu critical integration chưa rõ sau timebox, ghi UNKNOWN và quyết định có cần thêm spike hay loại phương án.

### 19.6. So sánh công bằng

Nếu so framework:
- Cùng feature scope;
- Cùng device class/OS;
- Cùng dataset/API/backend;
- Cùng release/profile mode;
- Cùng measurement tools;
- Cùng acceptance criteria;
- Cùng team skill assumptions hoặc ghi rõ khác biệt.

Không bắt một phương án làm full offline DB/camera còn phương án kia chỉ hiển thị list rồi so velocity.

### 19.7. POC không chứng minh scale production

Một POC cho thấy API integration khả thi, không chứng minh 2.000 technicians, long sessions, OS upgrades, store review hoặc 3-year maintainability. Bổ sung architecture review, stress/soak, dependency audit và production-like CI trước release.

## 20. Production evidence: đo sau khi chọn để xác nhận giả định

### 20.1. Leading indicators và lagging indicators

**Leading indicators:** POC completion, build time, plugin issue backlog, test flakiness, developer cycle time, dependency freshness. **Lagging indicators:** production crashes/hangs, sync failures, user task completion, incident volume, support burden, upgrade cost. Dùng cả hai; đừng đợi production incident mới biết plugin không có owner.

### 20.2. Metrics cần định nghĩa rõ

| Metric | Definition cần ghi |
|---|---|
| Startup p95 | Cold/warm, process state, timestamp endpoints |
| Frame/jank | Frame deadline/refresh rate/device cohort |
| Native call latency | Request start/end, payload size, thread |
| Memory peak | Process vs whole app, OS/device, sampling |
| Battery/energy | Test duration/workload/network conditions |
| Crash/ANR/hang | Provider/SDK definition and denominator |
| Offline save | Unique eligible DB transactions committed |
| Sync ACK | Unique logical operations server-confirmed |
| Accessibility completion | Task, assistive tech, test participants |
| Delivery lead time | Commit-to-store availability/active version scope |

### 20.3. Production cohort segmentation

Phân biệt:
- Platform, app version/build;
- OS major/device class;
- Feature/flag version;
- Network/online/offline cohort;
- App lifecycle state;
- Plugin/runtime version.

Không gửi raw user/tenant IDs, note content, GPS hoặc secrets nếu aggregate/categorical signals đủ cho mục đích.

### 20.4. Missing telemetry

Không có report không đồng nghĩa không có failure. Collector có thể offline, SDK crash, user opt-out, background task không chạy hoặc provider data đến trễ. Ghi freshness/coverage và đánh UNKNOWN khi không đủ dữ liệu. Backend authoritative metrics có thể thay client telemetry cho các operations đã server nhận, nhưng không chứng minh local-only behavior trên máy offline.

### 20.5. Cohort composition và confounding

Nếu Android cohort chủ yếu thiết bị cao cấp còn iOS cohort có OS cũ, average startup không so trực tiếp. Match device/OS/workload hoặc report per cohort. Backend deploy/feature flags cùng thời điểm có thể gây confounding; ghi change points và dùng control cohort khi có assumptions hợp lệ.

### 20.6. Review architecture bằng production evidence

Sau vài release, so assumptions ban đầu với:
- Feature delivery cycle time;
- Defect/incident distribution theo platform/plugin;
- Native integration effort;
- Build/release time;
- Accessibility/performance outcomes;
- Upgrade effort;
- Hiring/ownership burden.

Nếu shared UI giảm duplicated work nhưng plugin incidents tăng, cập nhật TCO/ADR. Không bảo vệ lựa chọn cũ bằng sunk cost.

## 21. Decision process: từ discovery tới signed ADR

### 21.1. Các bước

1. **Discover:** workflow, user research, capabilities và business constraints.
2. **Specify:** functional/NFR/invariants và platform support.
3. **Gate:** security, data, accessibility, hardware và release feasibility.
4. **Shortlist:** chọn tối đa vài kiến trúc hợp lý, không thử tất cả.
5. **POC:** vertical slices cho rủi ro lớn nhất.
6. **Measure:** benchmark/test/ownership evidence.
7. **Score:** weighted comparison và sensitivity.
8. **Decide:** ADR, owners, residual risks, migration/exit.
9. **Deliver:** incremental rollout và platform-specific QA.
10. **Review:** production evidence và triggers.

### 21.2. Decision roles

| Vai trò | Trách nhiệm |
|---|---|
| Product owner | Workflow, outcomes, user impact, trade-offs |
| Mobile architect | Options, boundaries, ADR |
| Android owner | SDK/lifecycle/build/device evidence |
| iOS owner | SDK/lifecycle/build/device evidence |
| Security/privacy | Threats, data flow, secrets, policies |
| QA/accessibility | Test strategy and assistive tech |
| Platform/release owner | CI, signing, store distribution |
| Finance/engineering manager | TCO, staffing, ownership |

Một team nhỏ có thể gộp vai trò, nhưng quyết định cần người chịu trách nhiệm rõ.

### 21.3. Decision state

- **DISCOVERY:** requirements/evidence chưa đủ.
- **POC:** thử nghiệm đang chạy.
- **PROPOSED:** option có evidence nhưng chưa được phê duyệt.
- **ACCEPTED:** ADR được owner/approver ký.
- **CONDITIONALLY_ACCEPTED:** còn mitigation/deadline rõ.
- **REJECTED:** không đáp ứng gates hoặc TCO/risk.
- **SUPERSEDED:** quyết định mới thay thế.

Không đánh dấu ACCEPTED vì một demo chạy được hoặc một weighted score cao.

### 21.4. ADR cần ghi

- Context and forces;
- Requirements and must-have gates;
- Alternatives considered;
- Evidence/provenance;
- Scorecard/weights/assumptions;
- Decision and rationale;
- Consequences/trade-offs;
- Owners and operations;
- Migration/exit plan;
- Review triggers/date.

## 22. Case study A — FieldNotes offline-first, camera và Bluetooth

### 22.1. Bối cảnh

Một doanh nghiệp triển khai FieldNotes cho 2.000 kỹ thuật viên. Ứng dụng cần:
- Chụp ảnh phiếu và quét mã bằng camera;
- Một số workflow kết nối Bluetooth accessory;
- Local database và outbox hoạt động offline 8–24 giờ;
- Sync idempotent, tenant isolation và secure storage;
- Background scheduling khi OS cho phép;
- Native navigation/permission UX/accessibility;
- Team có Android Kotlin và iOS Swift skills, có thể thử KMP.

Camera, Bluetooth và background execution có khác biệt platform đáng kể. Mất phiếu hoặc lộ dữ liệu tenant khác là critical. Chia sẻ domain/sync logic có giá trị nhưng UI/hardware không nhất thiết nên dùng chung.

### 22.2. Weights

| Tiêu chí | Weight |
|---|---:|
| Native behavior/hardware | **25** |
| Offline/data durability | **20** |
| Platform UX/accessibility | **15** |
| Team skills | **15** |
| Code reuse | **10** |
| Plugin/library maturity | **10** |
| Long-term TCO | **5** |
| **Tổng** | **100** |

### 22.3. Scorecard fixture

Điểm 1–5 là giả định cho bài tập, không phải benchmark:

| Phương án | Hardware | Offline | UX/a11y | Team | Reuse | Ecosystem | TCO | Weighted points |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hai app native | 5 | 5 | 5 | 4 | 2 | 5 | 3 | **445/500** |
| **KMP shared logic + native UI** | **5** | **5** | **5** | **4** | **4** | **4** | **4** | **460/500** |
| Flutter | 3 | 4 | 3 | 3 | 5 | 4 | 4 | **355/500** |
| React Native | 3 | 3 | 3 | 4 | 5 | 3 | 4 | **340/500** |
| Compose Multiplatform UI | 4 | 4 | 3 | 4 | 5 | 3 | 4 | **385/500** |

### 22.4. Tính KMP

- Hardware: 25×5 = 125;
- Offline: 20×5 = 100;
- UX/accessibility: 15×5 = 75;
- Team: 15×4 = 60;
- Reuse: 10×4 = 40;
- Ecosystem: 10×4 = 40;
- TCO: 5×4 = 20.

Tổng **460/500 = 92%**. Native hai app đạt **445/500 = 89%**. KMP hơn 3 điểm phần trăm theo weights giả định, không phải hơn 3% về tốc độ hay chất lượng production.

### 22.5. Hướng kiến trúc

KMP có thể chia sẻ validation, domain models, sync state machine, API contracts và phần data logic nếu library/transaction support đủ. Android giữ Compose/Views, CameraX, WorkManager, Keystore; iOS giữ SwiftUI/UIKit, AVFoundation, BGTaskScheduler và Keychain. Shared logic gọi capability interfaces, không trực tiếp phụ thuộc Activity/UIViewController.

### 22.6. Must-have gates và POC

- Tenant isolation/account switch PASS;
- Local save survives process kill;
- Outbox idempotency/server ACK PASS;
- Camera interruption/permission recovery PASS;
- Bluetooth capability/connection loss behavior PASS;
- Background scheduler fallback UX accepted;
- Accessibility critical flows PASS;
- Clean Android and iOS build/sign pipeline;
- Swift/Kotlin owners assigned.

POC tối thiểu: offline save→kill→restore→sync ACK; camera permission/interruption; BLE reconnect; account A→B; iOS framework integration/CI.

### 22.7. Câu hỏi Case A

1. Tổng weights của case A là bao nhiêu?
2. KMP đạt bao nhiêu weighted points trên 500?
3. Percentage score của KMP là bao nhiêu?
4. Hai app native đạt bao nhiêu điểm và bao nhiêu phần trăm?
5. KMP hơn native bao nhiêu điểm phần trăm?
6. Vì sao Flutter 71%? (Score của Flutter trong bảng là bao nhiêu?)
7. Những lớp nào nên chia sẻ?
8. Những capability nào cần native implementation/adapter?
9. Nêu ba POC slices có risk cao nhất.
10. Nếu không có iOS owner hiểu Swift/Xcode, có thể ACCEPT KMP ngay không? Giải thích.

## 23. Case study B — Consumer shopping, team TypeScript/React mạnh

### 23.1. Bối cảnh

Một app shopping có catalog, search, product detail, cart, checkout, profile, push và payment SDK. Khoảng 90% UI là forms/cards/lists và cần design system nhất quán. Team có 8 developer TypeScript/React, chỉ 1 mobile native specialist. Camera/Bluetooth/background work không phải core feature; payment/push/biometric có native SDK/vendor support.

### 23.2. Weights

| Tiêu chí | Weight |
|---|---:|
| UI consistency | **20** |
| Team skills/time to market | **20** |
| Native integration | **10** |
| Performance/animation | **15** |
| Accessibility | **10** |
| Ecosystem | **10** |
| Long-term ownership | **10** |
| TCO | **5** |
| **Tổng** | **100** |

### 23.3. Scorecard fixture

| Phương án | UI | Team/time | Native | Perf | A11y | Ecosystem | Ownership | TCO | Weighted points |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Native hai app | 3 | 2 | 5 | 5 | 5 | 5 | 4 | 2 | **375/500** |
| Flutter | 5 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | **420/500** |
| **React Native New Architecture** | **4** | **5** | **4** | **4** | **4** | **5** | **4** | **5** | **435/500** |
| KMP + native UI | 4 | 3 | 4 | 4 | 4 | 3 | 4 | 3 | **365/500** |

### 23.4. Tính React Native

- UI: 20×4 = 80;
- Team/time: 20×5 = 100;
- Native integration: 10×4 = 40;
- Performance: 15×4 = 60;
- Accessibility: 10×4 = 40;
- Ecosystem: 10×5 = 50;
- Ownership: 10×4 = 40;
- TCO: 5×5 = 25.

Tổng **435/500 = 87%**. Flutter đạt **420/500 = 84%**. Chênh lệch 3 điểm phần trăm nhỏ; plugin support, payment SDK và POC có thể đảo thứ hạng.

### 23.5. Hướng kiến trúc

React Native là ứng viên hợp lý theo assumptions do đội TypeScript/React mạnh, UI dựa host components và integrations vừa phải. POC cần payment, push, biometric, secure storage, deep links, navigation, accessibility, New Architecture compatibility và clean signed builds. Flutter vẫn là alternative đáng thử nếu đội sẵn sàng đầu tư Dart và POC chứng minh UX/integration.

### 23.6. Must-have gates và POC

- Payment SDK support và security policy;
- Native push registration/deep links;
- Biometric/login lifecycle;
- Accessibility checkout;
- New Architecture modules/components;
- Performance list/animation/checkout;
- CI signing and release;
- Native reviewer/owner được phân công.

### 23.7. Câu hỏi Case B

1. Tổng weights của case B là bao nhiêu?
2. React Native đạt bao nhiêu weighted points?
3. Percentage score của React Native?
4. Flutter đạt bao nhiêu points và percent?
5. React Native hơn Flutter bao nhiêu điểm phần trăm?
6. Vì sao native hai app đạt 75% theo assumptions?
7. Nêu bốn integrations cần POC.
8. JSI/Fabric có tự bảo đảm performance không?
9. Nếu team chuyển sang Kotlin/Swift native skills, score nào cần thay?
10. Nêu hai điều kiện có thể đổi lựa chọn sang Flutter hoặc native.

## 24. Case study C — Knowledge portal, web-first và native features ít

### 24.1. Bối cảnh

Một doanh nghiệp cần app tra cứu hướng dẫn, policies, catalog nội bộ và form feedback. Nội dung thay đổi hàng ngày, team web mạnh, workflow online-first; user cần login, notification cơ bản và share links. Camera/Bluetooth/AR, offline record editing và background sync không phải requirements bắt buộc. Native wrapper có thể mở tài liệu, share sheet và deep links.

### 24.2. Weights

| Tiêu chí | Weight |
|---|---:|
| Web code reuse | **25** |
| Content UX | **20** |
| Native requirements | **5** |
| Team skills | **20** |
| Offline needs | **10** |
| Accessibility | **10** |
| Long-term TCO | **10** |
| **Tổng** | **100** |

### 24.3. Scorecard fixture

| Phương án | Web reuse | Content UX | Native | Team | Offline | A11y | TCO | Weighted points |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Native hai app | 2 | 4 | 5 | 2 | 5 | 5 | 4 | **335/500** |
| Flutter | 3 | 3 | 4 | 3 | 4 | 4 | 4 | **335/500** |
| React Native | 3 | 3 | 4 | 4 | 4 | 4 | 4 | **355/500** |
| **Responsive web/PWA + native shell/WebView khi cần** | **5** | **5** | **2** | **5** | **3** | **4** | **4** | **445/500** |

### 24.4. Tính Web-first

- Web reuse: 25×5 = 125;
- Content UX: 20×5 = 100;
- Native requirements: 5×2 = 10;
- Team: 20×5 = 100;
- Offline: 10×3 = 30;
- Accessibility: 10×4 = 40;
- TCO: 10×4 = 40.

Tổng **445/500 = 89%**. React Native đạt **355/500 = 71%**. Web-first hơn 18 điểm phần trăm theo assumptions online/content-centric của case.

### 24.5. Hướng kiến trúc

Web/PWA có thể là lựa chọn chính; native shell giữ authentication integration, push routing, share sheet và deep links nếu cần. WebView bridge phải giới hạn origin/method/schema. Nếu sau này thêm offline editing, camera hoặc BLE, phải đánh giá lại weights/gates; không kéo dài WebView chỉ vì đã đầu tư.

### 24.6. Must-have gates và POC

- Browser/WebView accessibility;
- Cookie/session and authentication boundaries;
- Deep links/share sheet;
- Offline cache behavior and stale content;
- JS bridge origin/allowlist security;
- Content update/rollback policy;
- Store distribution eligibility and UX;
- Performance on low-end devices.

### 24.7. Câu hỏi Case C

1. Tổng weights của case C?
2. Web-first đạt bao nhiêu weighted points?
3. Percentage score của Web-first?
4. React Native đạt bao nhiêu points và percent?
5. Web-first hơn React Native bao nhiêu điểm phần trăm?
6. Vì sao native requirements chỉ weight 5?
7. Những chức năng nào nên giữ native trong shell?
8. Nêu bốn rủi ro WebView bridge/session.
9. Nếu thêm offline editing, camera và BLE, weights/gates nào phải đổi?
10. Vì sao không thể dùng Case C để chọn WebView cho FieldNotes?

## 25. Đáp án và giải thích ba case study

### 25.1. Case A — KMP shared logic + native UI

**Câu 1:** Tổng weights = 25+20+15+15+10+10+5 = **100**.

**Câu 2:** KMP:
- Hardware: 25×5 = 125;
- Offline: 20×5 = 100;
- UX/accessibility: 15×5 = 75;
- Team: 15×4 = 60;
- Reuse: 10×4 = 40;
- Ecosystem: 10×4 = 40;
- TCO: 5×4 = 20.

Tổng **460/500**.

**Câu 3:** 460/500×100% = **92%**.

**Câu 4:** Native = 125+100+75+60+20+50+15 = **445/500 = 89%**.

**Câu 5:** 92−89 = **3 điểm phần trăm**, không phải 3% performance gain.

**Câu 6:** Flutter đạt **355/500 = 71%** trong bảng; native/hardware, offline và platform UX scores thấp hơn do assumptions của case. Đây là điểm giả định, phải kiểm bằng POC.

**Câu 7:** Share domain models, validation, sync state machine, API contracts, retry/idempotency rules và business logic không phụ thuộc OS.

**Câu 8:** CameraX/AVFoundation, Bluetooth, permission prompts, Keychain/Keystore, notifications, WorkManager/BGTaskScheduler, file access và platform lifecycle.

**Câu 9:** Ba slices ưu tiên: (1) local save→process kill→restore→sync ACK; (2) camera permission/interruption→file persistence; (3) BLE connection/background/reconnect. Bổ sung account A→B isolation và clean iOS build nếu có thể.

**Câu 10:** Không. Cần iOS owner hiểu Swift/Xcode/native APIs hoặc đào tạo/thuê/partner có ownership và on-call. Nếu không, gate team ownership chưa PASS; cân nhắc hai native apps hoặc phương án có support capability thực tế.

### 25.2. Case B — React Native

**Câu 1:** Tổng weights = 20+20+10+15+10+10+10+5 = **100**.

**Câu 2:** React Native:
- UI: 20×4 = 80;
- Team: 20×5 = 100;
- Native integration: 10×4 = 40;
- Performance: 15×4 = 60;
- Accessibility: 10×4 = 40;
- Ecosystem: 10×5 = 50;
- Ownership: 10×4 = 40;
- TCO: 5×5 = 25.

Tổng **435/500**.

**Câu 3:** 435/500×100% = **87%**.

**Câu 4:** Flutter = 100+80+40+60+40+40+40+20 = **420/500 = 84%**.

**Câu 5:** 87−84 = **3 điểm phần trăm**. POC/plugin support có thể đảo thứ hạng.

**Câu 6:** Native = 60+40+50+75+50+50+40+10 = **375/500 = 75%**, do team hiện tại mạnh TypeScript và time-to-market assumptions.

**Câu 7:** Payment SDK, push/deep links, biometric/secure storage, checkout accessibility, navigation và release signing.

**Câu 8:** Không. Fabric/JSI giảm một số interop costs nhưng không tự tối ưu JS work, native main thread, list rendering, image decode, network hoặc plugin code. Cần profile release build.

**Câu 9:** Nếu team Kotlin/Swift mạnh, tăng team/time scores cho native/KMP và giảm React Native. Cập nhật cả hiring, ownership và maintenance assumptions.

**Câu 10:** Ví dụ: payment SDK không hỗ trợ New Architecture; app thêm camera/BLE/background; checkout yêu cầu native system UX; accessibility/performance POC không đạt. So lại native/Flutter/KMP bằng evidence.

### 25.3. Case C — Web-first/PWA

**Câu 1:** Tổng weights = 25+20+5+20+10+10+10 = **100**.

**Câu 2:** Web-first:
- Web reuse: 25×5 = 125;
- Content UX: 20×5 = 100;
- Native: 5×2 = 10;
- Team: 20×5 = 100;
- Offline: 10×3 = 30;
- Accessibility: 10×4 = 40;
- TCO: 10×4 = 40.

Tổng **445/500**.

**Câu 3:** 445/500×100% = **89%**.

**Câu 4:** React Native = 75+60+20+80+40+40+40 = **355/500 = 71%**.

**Câu 5:** 89−71 = **18 điểm phần trăm**.

**Câu 6:** Native requirements hiếm, không chi phối workflow theo fixture. Nếu hardware/background/offline trở thành core, weight phải tăng.

**Câu 7:** Native shell có thể giữ auth integration/secure storage theo policy, push registration/routing, share sheet, deep links và system settings integration.

**Câu 8:** Origin allowlist, JS bridge method allowlist, schema/input validation, session/cookie isolation, external navigation/intent handling, file access và user authorization.

**Câu 9:** Tăng trọng số offline durability, camera/BLE/native integration, background scheduling, secure storage, performance và accessibility. Thêm gates cho process death, outbox, permission, file ownership và native hardware.

**Câu 10:** FieldNotes offline-first có camera, BLE, outbox, background sync và tenant isolation. Case C online/content-first, weights khác; score Web-first 89% không áp dụng.

### 25.4. Bảng tổng hợp

| Case | Phương án có score cao nhất | Score | Điều kiện quyết định |
|---|---|---:|---|
| A — FieldNotes | KMP shared logic + native UI | **92%** | Native hardware/offline/data gates PASS |
| B — Shopping | React Native | **87%** | Payment/push/checkout POC PASS |
| C — Knowledge portal | Web/PWA + native shell | **89%** | Browser UX/bridge/accessibility PASS |

Không so phần trăm giữa các case để xếp hạng framework. Weights và assumptions khác nhau. Các score chỉ minh họa quy trình, không phải benchmark.

### 25.5. Thang chấm bài

| Tiêu chí | Trọng số | Điều kiện đạt |
|---|---:|---|
| Case A | **25%** | Tính đúng 460/500, 92%, native boundary |
| Case B | **25%** | Tính đúng 435/500, 87%, integrations |
| Case C | **25%** | Tính đúng 445/500, 89%, WebView security |
| Gate/evidence methodology | **10%** | Không dùng score bù P0 |
| Technical/platform reasoning | **10%** | Lifecycle, offline, native API |
| Evidence honesty | **5%** | Không gọi fixture là production benchmark |

Tổng **100%**. Bài không đạt nếu lấy code reuse làm tiêu chí duy nhất, cộng điểm bù critical gate, hoặc gọi scorecard là xác suất thành công.

## 26. Ma trận 60 ca kiểm thử để xác nhận lựa chọn kiến trúc

Đây là **test plan**, không phải report đã chạy. Mỗi ca cần ghi candidate/architecture version, exact build, device/OS, initial state, action, expected, observed, PASS/FAIL/BLOCKED/NOT_RUN và evidence. Chạy trên tài khoản/dữ liệu synthetic được phê duyệt.

### 26.1. Requirements, native capability và platform coverage — G01–G20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **G01** | Workflow list được map sang capabilities | Không bỏ sót platform dependency |
| **G02** | Functional requirements có acceptance criteria | Outcome kiểm được |
| **G03** | Startup/performance NFR có target và device scope | Measurement rõ |
| **G04** | Tenant isolation được phân loại critical invariant | Must-have gate |
| **G05** | Local durability được mô tả | Save/commit/restore semantics rõ |
| **G06** | Android camera capability matrix | API/device/permission coverage |
| **G07** | iOS camera capability matrix | AVFoundation/permission/interruptions |
| **G08** | BLE requirement trên Android/iOS | Background/reconnect limits rõ |
| **G09** | Background sync timing requirement | OS constraints accepted or redesigned |
| **G10** | Notification/deep link flow | Native shell ownership clear |
| **G11** | Permission limited/revoked/restricted | Typed states/recovery |
| **G12** | Accessibility critical workflow | TalkBack/VoiceOver acceptance |
| **G13** | Minimum OS/device support | Feasible target matrix |
| **G14** | Third-party SDK/API coverage | Critical functions supported |
| **G15** | Native dependency owner | Named owner/support path |
| **G16** | Privacy/data-flow inventory | SDK collection/disclosure verified |
| **G17** | Store/signing pipeline | Android/iOS build/sign feasibility |
| **G18** | Offline outbox contract | Retry/idempotency/ACK defined |
| **G19** | User research evidence | Workflow assumptions validated |
| **G20** | Requirements conflict (e.g. force-quit sync) | Conflict exposed, product decision recorded |

### 26.2. POC, performance, accessibility và architecture — P01–P20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **P01** | Native UI POC Android/iOS | Build and workflow evidence |
| **P02** | KMP shared domain POC | Same business semantics |
| **P03** | Flutter shared UI POC | Render/keyboard/accessibility |
| **P04** | React Native New Architecture POC | Fabric/native module compatibility |
| **P05** | Compose Multiplatform iOS POC | Renderer/interoperability |
| **P06** | WebView/PWA POC | Browser behavior/bridge security |
| **P07** | Native platform view embedded in shared UI | Focus/gesture/z-order |
| **P08** | Camera capture interrupted by background | Safe cancel/resume |
| **P09** | DB save→process kill→restore | Durable record |
| **P10** | Outbox retry→server ACK | Exactly-once business effect via idempotency |
| **P11** | Account A→B switch | No cache/file/thumbnail leakage |
| **P12** | 60 Hz/120 Hz release benchmark | Frame/jank measured consistently |
| **P13** | Cold/warm startup benchmark | p50/p95 and exact build |
| **P14** | Memory pressure/large images | No leak/OOM within target |
| **P15** | Battery/long session | Energy and thermal evidence |
| **P16** | VoiceOver/TalkBack + large font | Task completion/accessibility |
| **P17** | RTL/localization/text expansion | No clipped/incorrect layout |
| **P18** | Native callback after screen disposal | Cancellation/ownership safe |
| **P19** | CI clean build both platforms | Reproducible artifacts |
| **P20** | Weighted score sensitivity | Decision robust or trigger POC |

### 26.3. Decision, security, ownership và delivery — D01–D20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **D01** | Weighted score high but P0 gate FAIL | Candidate rejected/no-go |
| **D02** | Critical evidence UNKNOWN | HOLD, not PASS |
| **D03** | Plugin abandoned/unmaintained | Exit/replace plan |
| **D04** | Plugin changes permissions/entitlements | Review catches drift |
| **D05** | Framework upgrade breaks native module | Upgrade gate and owner |
| **D06** | Native module receives forged resource ID | Backend authorization |
| **D07** | WebView remote origin invokes bridge | Block unauthorized call |
| **D08** | Telemetry SDK sends raw note/token | Privacy gate FAIL |
| **D09** | Collector unavailable | Core save/sync unaffected |
| **D10** | iOS build attempted on non-macOS runner | Explicitly blocked, no false success |
| **D11** | Android/iOS artifact digests differ from tested | Release NO-GO |
| **D12** | Shared UI and shell both own navigation | Conflict detected/one owner assigned |
| **D13** | Background task delayed by OS | Pending state and foreground recovery |
| **D14** | User revokes permission in Settings | Capability state updated |
| **D15** | Security key invalidated after biometric change | Recovery policy |
| **D16** | Backend schema changed while old clients active | Compatibility matrix |
| **D17** | New feature increases native-specific conditions | Re-evaluate share boundary |
| **D18** | Team lacks owner for critical plugin | Ownership gate BLOCKED |
| **D19** | TCO sensitivity changes winning option | Decision uncertainty recorded |
| **D20** | Production evidence contradicts ADR assumption | Architecture review trigger |

**Tổng cộng 60 ca:** G01–G20, P01–P20 và D01–D20. Một test Android không chứng minh iOS. Test plan không được trình bày thành “60 tests đã PASS”.

### 26.4. Execution record mẫu

~~~text
TEST_ID                : P10
ARCHITECTURE            : [native / KMP / Flutter / RN / CMP]
FRAMEWORK_VERSION       : [exact version]
ANDROID_BUILD           : [artifact digest]
IOS_BUILD               : [artifact digest]
DEVICE_OS               : [model / OS]
INITIAL_STATE           : local note saved, sync pending
ACTION                  : retry network request, receive server ACK
EXPECTED                : one logical mutation, durable confirmed state
OBSERVED_ANDROID        : [fill from test]
OBSERVED_IOS            : [fill from test]
STATUS                  : NOT_RUN
EVIDENCE                : [restricted synthetic report]
OWNER                   : data/offline reliability
~~~

### 26.5. Gate precedence

G04/G05/G11/G16/G18 và D06–D08 có thể là critical. Nếu authorization/data-loss/privacy invariant fail, **NO-GO** bất kể các test render khác PASS. Không tính điểm trung bình để bù P0.

### 26.6. Kiểm thử các ranh giới chứ không chỉ màn hình

Test hybrid/shared UI phải bao gồm focus, gesture, safe area, navigation, native callback lifecycle, file ownership, permission state và process death. Common unit tests không phát hiện hết interop bugs. POC phải chạy trên thiết bị thật với exact target OS.

## 27. 50 anti-patterns khi chọn native, cross-platform hoặc hybrid

1. **Chọn framework theo độ nổi tiếng**, không theo workflow/risk.
2. **Dùng tỷ lệ code reuse làm tiêu chí duy nhất**, bỏ TCO/ownership.
3. **Coi một codebase nghĩa là một platform implementation**, quên native shell.
4. **Cho rằng cross-platform không cần Kotlin/Swift**, không có người debug native failures.
5. **Chọn shared UI trước khi hiểu platform controls**, tạo UX regression.
6. **Chọn native chỉ vì “native luôn nhanh hơn”**, không benchmark.
7. **Chọn Flutter chỉ vì UI demo đẹp**, bỏ camera/accessibility/platform views.
8. **Chọn React Native chỉ vì team biết React**, không kiểm native modules.
9. **Chọn KMP và nghĩ iOS không cần Swift/Xcode**, thiếu ownership.
10. **Chọn CMP vì stable mà không kiểm plugin/API maturity**, nhầm framework với ecosystem.
11. **Dùng WebView cho offline-first transaction app mà không kiểm storage**, rủi ro data loss.
12. **Đưa tất cả nội dung vào native app dù web content thay đổi thường xuyên**, tăng release cost.
13. **Rewrite toàn bộ app trước khi có vertical-slice POC**, rủi ro big bang.
14. **Chấm scorecard trước khi định nghĩa must-have gates**, average che P0.
15. **Gán score 5 không có evidence**, false confidence.
16. **Coi 92% score là xác suất thành công 92%**, hiểu sai model.
17. **So score giữa hai case có weights khác nhau**, ranking vô nghĩa.
18. **Đổi weights sau khi biết phương án thắng**, bias decision.
19. **Không làm sensitivity analysis**, bỏ qua assumptions mong manh.
20. **Đặt target performance không có device/workload scope**, không thể đo.
21. **So debug build với release build**, benchmark sai.
22. **So emulator với device thật**, bỏ native/hardware differences.
23. **POC chỉ có Hello World**, không kiểm critical capability.
24. **POC không đặt acceptance criteria trước**, success được định nghĩa sau.
25. **POC chạy Android nhưng suy ra iOS support**, thiếu evidence.
26. **Dùng plugin download count thay API coverage**, bỏ feature gaps.
27. **Không có owner cho critical plugin/vendor**, maintenance risk.
28. **Fork plugin không có upstream/security plan**, tích lũy debt.
29. **Không kiểm framework/plugin upgrade compatibility**, build/release có thể bị chặn.
30. **Không tính macOS/Xcode/signing/device farm trong TCO**, thiếu chi phí thật.
31. **Coi background task sẽ chạy đúng giờ**, vi phạm OS constraints.
32. **Giữ business state trong UI runtime**, mất khi process death.
33. **Đánh dấu sync complete trước server ACK**, mất dữ liệu.
34. **Dùng shared client validation thay backend authorization**, security bug.
35. **Không test account A→B cache isolation**, cross-tenant leak.
36. **Dùng Boolean permission abstraction**, mất limited/revoked semantics.
37. **Bỏ accessibility vì screenshot đẹp**, loại người dùng.
38. **Ép pixel parity hai OS**, phá platform conventions.
39. **Để native shell và shared runtime cùng sở hữu navigation**, back stack race.
40. **Để nhiều runtimes giữ auth/session state riêng**, account switch sai.
41. **Expose arbitrary methods qua JS/platform bridge**, tăng attack surface.
42. **Chuyển payload lớn liên tục qua method channel**, overhead/memory.
43. **Không define thread/cancellation/ownership native callback**, race/leak.
44. **Đo average startup thay p95/cohort**, che thiết bị chậm.
45. **Không phân biệt missing telemetry và zero failure**, false pass.
46. **Coi store approval là mọi device đã update**, nhầm distribution với installed state.
47. **Không có exit/migration strategy**, lock-in.
48. **Giữ framework cũ vì sunk cost**, bỏ qua evidence mới.
49. **Không review ADR khi requirements/team/OS thay đổi**, decision stale.
50. **Gọi scorecard/POC fixture là production benchmark**, báo cáo không trung thực.

### 27.1. Cách sửa theo tầng

- Requirements mơ hồ → viết workflow/capability/NFR/invariants.
- Critical gate fail → loại phương án hoặc thiết kế mitigation có evidence.
- Renderer không phù hợp → đổi mức chia sẻ UI, giữ native screen.
- Plugin thiếu capability → native adapter/replace/fork có owner.
- Lifecycle/background issue → native scheduler + durable state.
- Data integrity issue → local transaction/outbox/server ACK tests.
- Team gap → training/owner/hiring hoặc chọn architecture fit hơn.
- TCO sai → sensitivity model và production evidence.
- ADR stale → review/supersede với rationale mới.

### 27.2. Dừng sớm cũng là một quyết định

Nếu POC chứng minh plugin không hỗ trợ một capability critical hoặc native integration quá tốn kém, dừng phương án sớm có thể tiết kiệm nhiều tháng. Ghi rõ lý do loại và evidence để không thử lại cùng giả định trong dự án sau.

## 28. Checklist chọn kiến trúc trước khi ACCEPT

### 28.1. Product/workflow

- [ ] User journeys và operating context đã rõ.
- [ ] Online/offline, camera, Bluetooth, location và background capabilities đã liệt kê.
- [ ] Failure impact/recovery được mô tả.
- [ ] Functional requirements có acceptance criteria.
- [ ] NFR có metric, target, device/OS scope và owner.
- [ ] Critical invariants được tách khỏi weighted score.

### 28.2. Platform coverage

- [ ] Android lifecycle/process/permissions được rà.
- [ ] iOS app/scene/permissions/background được rà.
- [ ] Camera/media/BLE/NFC/location API coverage được kiểm riêng.
- [ ] Keyboard, navigation, system UI và accessibility được kiểm.
- [ ] Minimum OS/device matrix khả thi.
- [ ] Signing/entitlements/manifest/store requirements khả thi.

### 28.3. Architecture boundaries

- [ ] Shared domain/UI/data/shell boundaries được vẽ.
- [ ] Source of truth cho auth/session/tenant/local data rõ.
- [ ] Native capability interfaces có typed contracts.
- [ ] Lifecycle owner/thread/cancellation defined.
- [ ] File/URI/buffer ownership và cleanup defined.
- [ ] Navigation root có một owner.
- [ ] Hybrid bridge/origin/method allowlist rõ.

### 28.4. Evidence và POC

- [ ] Mỗi score có evidence/provenance.
- [ ] Assumptions/hypotheses/unknowns phân biệt.
- [ ] Must-have gates PASS.
- [ ] POC kiểm vertical slice rủi ro cao.
- [ ] Acceptance criteria đặt trước POC.
- [ ] Android/iOS device tests riêng.
- [ ] Performance benchmark release build, same workload.
- [ ] Accessibility/permission/lifecycle tests có evidence.
- [ ] Dependency maturity/security review xong.
- [ ] Sensitivity analysis thực hiện khi score gần nhau.

### 28.5. Team và TCO

- [ ] Android/iOS/shared/plugin owners assigned.
- [ ] Native debugging/on-call coverage có.
- [ ] CI macOS/Xcode/Gradle/SDK costs tính đủ.
- [ ] Plugin/framework upgrade cadence và owner.
- [ ] Hiring/training/bus-factor risk đánh giá.
- [ ] QA/device farm/accessibility costs tính.
- [ ] TCO 3 năm có optimistic/base/pessimistic assumptions.
- [ ] Migration/exit strategy và triggers được ghi.

### 28.6. Security/release

- [ ] Tenant isolation/backend ACL tests PASS.
- [ ] Local durability/outbox ACK tests PASS.
- [ ] Secrets/secure storage/bridge tests PASS.
- [ ] SDK privacy/data-flow review PASS.
- [ ] Clean signed builds reproducible.
- [ ] Store release plan theo từng platform.
- [ ] Rollout/rollback and already-installed user mitigation defined.
- [ ] ADR được authorized owner ký.

### 28.7. Decision outcomes

- **ACCEPT:** tất cả must-have gates PASS, evidence đủ, owner/ADR ký.
- **CONDITIONAL ACCEPT:** chỉ còn mitigations không critical, owner/deadline/guardrail rõ.
- **POC:** evidence chưa đủ, còn câu hỏi cần test.
- **HOLD:** dependency/owner/toolchain/evidence đang BLOCKED.
- **REJECT:** critical gate không đáp ứng hoặc TCO/risk không chấp nhận.
- **SUPERSEDE:** quyết định mới thay thế kiến trúc cũ có migration plan.

Không tự nâng trạng thái chỉ vì project deadline đến gần.

## 29. Architecture Decision Record (ADR): biến lựa chọn thành cam kết có thể kiểm tra

### 29.1. Mẫu ADR

~~~yaml
adr:
  id: "ADR-MOBILE-ARCH-001"
  title: "Choose native, cross-platform or hybrid architecture"
  status: "POC"
  decisionOwner: "MOBILE_ARCHITECTURE_OWNER"
  date: "YYYY-MM-DD"
  reviewDate: "YYYY-MM-DD"
  context:
    product: "FIELDNOTES"
    platforms: ["android", "ios"]
    primaryWorkflows:
      - "offline_work_order"
      - "camera_capture"
      - "background_sync"
    criticalInvariants:
      - "tenant_isolation"
      - "durable_local_save"
      - "server_ack_before_sync_complete"
  alternatives:
    - "native_two_apps"
    - "kmp_shared_logic_native_ui"
    - "flutter_shared_ui"
    - "react_native_shared_ui"
    - "compose_multiplatform_ui"
    - "webview_pwa_hybrid"
  mustHaveGates:
    security: "NOT_RUN"
    offlineDurability: "NOT_RUN"
    platformApiCoverage: "UNKNOWN"
    accessibility: "NOT_RUN"
    buildRelease: "NOT_RUN"
    ownership: "UNKNOWN"
  evidence:
    pocReferences: []
    benchmarkReferences: []
    platformDocs: []
    assumptions: []
    unknowns: []
  scorecard:
    weightsTotal: 100
    weightedResults: "NOT_FINAL"
    sensitivityAnalysis: "NOT_RUN"
  decision:
    selectedOption: "TO_BE_DECIDED"
    rationale: "PENDING_EVIDENCE"
    consequences: []
    residualRisks: []
  ownership:
    androidOwner: "ASSIGNED_OWNER"
    iosOwner: "ASSIGNED_OWNER"
    sharedRuntimeOwner: "ASSIGNED_OWNER"
    securityReviewer: "ASSIGNED_OWNER"
    releaseOwner: "ASSIGNED_OWNER"
  migration:
    firstVerticalSlice: "DEFINED"
    exitStrategy: "PENDING"
    rollbackPlan: "PENDING"
~~~

Đây là template chưa được phê duyệt. Không đổi status thành ACCEPTED trước khi gates, evidence và owners được xác nhận.

### 29.2. Context và forces

Mô tả product goals, user context, platform targets, current codebase, team skills, delivery deadlines, privacy constraints, hardware/offline capabilities và risk appetite. Ghi các force xung đột: shared UI consistency có thể mâu thuẫn với native UX; release speed có thể mâu thuẫn với native SDK coverage.

### 29.3. Alternatives considered

Ít nhất xem xét:
- Hai app native;
- Shared business logic + native UI;
- Shared UI framework;
- Hybrid native shell + shared UI;
- WebView/PWA khi workload phù hợp.

Không cần POC tất cả phương án; shortlist dựa trên requirements/gates. Ghi vì sao loại một option để người đọc không phải suy đoán.

### 29.4. Evidence and assumptions

Mỗi claim quan trọng có source, date, exact version, owner và confidence. Phân biệt official platform behavior, POC result, controlled benchmark, production metric, team delivery data, assumption/hypothesis và unknown. Không ghi “plugin supported” nếu chỉ có README mà chưa test critical API.

### 29.5. Consequences và residual risks

Nêu cả lợi ích và chi phí: UI parity/native fidelity, plugin maintenance, iOS/Android ownership, CI/build/release, performance/accessibility, lifecycle/offline data, migration/exit cost và vendor/community dependency. Ghi risk owner và mitigation, không chỉ list rủi ro.

### 29.6. Review triggers

Review ADR khi:
- Thêm capability/hardware mới;
- OS major update thay API/lifecycle;
- Critical plugin deprecated hoặc không còn maintainer;
- Framework architecture/renderer thay đổi;
- Team skills/ownership thay đổi;
- TCO thực tế lệch estimate;
- Accessibility/performance/data integrity không đạt;
- Sản phẩm đổi từ online content sang offline transaction workflow.


## 30. Tài liệu chính thức để kiểm chứng lựa chọn

Các nguồn dưới đây giúp xác nhận platform capabilities, framework architecture và lifecycle. Framework versions, API availability và plugin support thay đổi; luôn kiểm đúng version/target trước khi chốt ADR. Core docs không thay POC.

### 30.1. Flutter

- [Flutter — Architectural overview](https://docs.flutter.dev/resources/architectural-overview)
- [Flutter — Platform channels](https://docs.flutter.dev/platform-integration/platform-channels)
- [Flutter — Platform views on iOS](https://docs.flutter.dev/platform-integration/ios/platform-views)
- [Flutter — Add-to-app](https://docs.flutter.dev/add-to-app)
- [Flutter — Impeller renderer](https://docs.flutter.dev/perf/impeller)

Kiểm widget/element/render-object pipeline, engine/embedder, channels, platform views và renderer support theo target device/version.

### 30.2. React Native

- [React Native — New Architecture overview](https://reactnative.dev/architecture/landing-page)
- [React Native — Fabric renderer](https://reactnative.dev/architecture/fabric-renderer)
- [React Native — Turbo Native Modules](https://reactnative.dev/docs/turbo-native-modules-introduction)
- [React Native — Platform-specific code](https://reactnative.dev/docs/platform-specific-code)
- [React Native — 0.82 New Architecture only](https://reactnative.dev/blog/2025/10/08/react-native-0.82)

Kiểm Fabric/JSI/Codegen/TurboModules, version migration và native module compatibility. New Architecture default từ 0.76; 0.82 chuyển sang New Architecture only theo release notes.

### 30.3. Kotlin Multiplatform và Compose Multiplatform

- [Kotlin Multiplatform — Overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html)
- [Kotlin Multiplatform — Supported platforms and stability](https://kotlinlang.org/docs/multiplatform/supported-platforms.html)
- [Kotlin Multiplatform — Share code between platforms](https://kotlinlang.org/docs/multiplatform/multiplatform-share-on-platforms.html)
- [Compose Multiplatform — Share UI](https://kotlinlang.org/docs/multiplatform/compose-share-feature.html)
- [Compose Multiplatform — Integration with SwiftUI](https://kotlinlang.org/docs/multiplatform/compose-swiftui-integration.html)
- [Compose Multiplatform — Integration with UIKit](https://kotlinlang.org/docs/multiplatform/compose-uikit-integration.html)

KMP chia sẻ code; CMP là lựa chọn UI. Kiểm target stability, Swift/Objective-C interop, Compose iOS renderer và từng library version.

### 30.4. Android

- [Android Developers — Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle)
- [Android Developers — Process lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Compose/View interoperability](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis)
- [Android Developers — CameraX](https://developer.android.com/media/camera/camerax)
- [Android Developers — App architecture guide](https://developer.android.com/topic/architecture)

Kiểm lifecycle/process, scheduling constraints, native UI interoperability, camera support và recommended architecture.

### 30.5. Apple

- [Apple Developer — SwiftUI](https://developer.apple.com/documentation/swiftui)
- [Apple Developer — UIKit](https://developer.apple.com/documentation/uikit)
- [Apple Developer — UIKit integration with SwiftUI](https://developer.apple.com/documentation/swiftui/uikit-integration)
- [Apple Developer — Managing app lifecycle](https://developer.apple.com/documentation/uikit/app_and_environment/managing_your_app_s_life_cycle)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — AVFoundation](https://developer.apple.com/documentation/avfoundation)
- [Apple Developer — Core Bluetooth](https://developer.apple.com/documentation/corebluetooth)
- [Apple Developer — Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines)

Kiểm app/scene lifecycle, native controls, camera/Bluetooth, background scheduling và design/accessibility conventions.

### 30.6. Privacy, accessibility và web platform

- [Apple Developer — App Privacy details](https://developer.apple.com/app-store/app-privacy-details/)
- [Apple Developer — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files)
- [Google Play Console Help — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469)
- [Android Developers — Privacy and security](https://developer.android.com/privacy-and-security)
- [W3C — Web Content Accessibility Guidelines (WCAG)](https://www.w3.org/TR/WCAG22/)
- [MDN — Web security](https://developer.mozilla.org/en-US/docs/Web/Security)

Rà data flow thật, third-party SDKs, privacy manifests, consent, accessibility conformance và web bridge security.

### 30.7. Quy trình cập nhật nguồn

1. Ghi ngày/version khi kiểm docs.
2. Đọc release notes khi framework/OS nâng major.
3. Kiểm native API docs, không chỉ wrapper/plugin docs.
4. Kiểm plugin support trên cả Android/iOS.
5. Build clean signed artifact.
6. Test real devices và lifecycle/permission/offline.
7. Update ADR nếu evidence hoặc assumptions đổi.
8. Không coi source link là bằng chứng POC đã chạy.



## 31. Kết luận: chọn kiến trúc có thể chứng minh và duy trì

Lựa chọn native, cross-platform hay hybrid là quyết định về **mức chia sẻ, ranh giới native, risk ownership và chi phí vòng đời**. Native UI có lợi khi OS behavior/hardware/accessibility chi phối. Shared logic phù hợp khi business rules cần consistency nhưng UI vẫn cần native. Shared UI có giá trị khi screens tương tự, đội sở hữu framework và POC chứng minh performance/accessibility/integration. WebView/PWA phù hợp với content/web-centric workflows; hybrid giúp chuyển đổi từng phần nếu shell, navigation và state có ownership rõ.

### 31.1. Sáu nguyên tắc cuối

1. **Bắt đầu từ workflow và invariant.** Hiểu điều người dùng phải hoàn thành và hậu quả khi fail.
2. **Gate trước, score sau.** Security, offline data, accessibility và platform support không được bù bằng average.
3. **Chia sẻ theo layer.** Domain, UI, data và native shell là những quyết định độc lập.
4. **POC theo risk.** Kiểm vertical slice trên Android/iOS devices, đặt criteria trước khi code.
5. **Tính đủ TCO và ownership.** Native adapters, plugins, CI, QA, upgrades, people và exit cost.
6. **Review theo evidence mới.** Production outcomes có thể xác nhận hoặc bác bỏ ADR ban đầu.

### 31.2. Quy trình quyết định ngắn gọn

~~~text
Understand users, workflows, platform capabilities and critical invariants.
    -> Specify measurable functional and non-functional requirements.
    -> Build Android/iOS requirements and dependency matrices.
    -> Apply must-have gates for security, data, accessibility and release.
    -> Shortlist native / shared logic / shared UI / hybrid / web.
    -> Design risky vertical-slice POCs with acceptance criteria.
    -> Benchmark and test both platforms using equivalent workloads.
    -> Score alternatives with evidence, weights and sensitivity analysis.
    -> Calculate TCO and assign platform/plugin/on-call owners.
    -> Approve an ADR with consequences, residual risks and exit strategy.
    -> Adopt incrementally and review with production evidence.
~~~

### 31.3. FieldNotes: kết luận phụ thuộc vào evidence

Với FieldNotes, KMP shared logic + native UI có thể là ứng viên tốt nếu team chứng minh được shared sync/domain semantics, còn camera/Bluetooth/background và native UI giữ adapter theo OS. Nếu POC cho thấy CMP/Flutter/React Native đạt accessibility, offline data và native integration với chi phí thấp hơn, shared UI có thể được mở rộng. Nếu chỉ có knowledge/help content online-first, WebView/PWA có thể đơn giản hơn. Không áp score của một workload cho workload khác.

**Mục tiêu của “Lựa chọn native, đa nền tảng hoặc kết hợp dựa trên bằng chứng” là giúp đội ra quyết định có thể giải thích, kiểm chứng và duy trì, thay vì chọn framework theo xu hướng.** Tệp này được soạn ở **STEP 4**; các case scores và POC templates là fixtures, không phải benchmark hoặc production architecture decision. Không có app thật được build, device tests, plugin integration hay architecture approval nào được thực hiện khi viết. Quyết định triển khai cần dựa trên **actual user requirements, exact framework/plugin versions, real-device evidence và owners của cả Android/iOS**.









