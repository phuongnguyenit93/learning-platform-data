# Quản lý nâng dependency và xử lý thay đổi API

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **dependency trực tiếp, bắc cầu (transitive), plugin/build tool, SDK nền tảng, backend API và cấu hình phát hành** trong ứng dụng Android/iOS; giải thích vì sao nâng một gói có thể thay đổi toàn bộ đồ thị phụ thuộc.
2. Lập **dependency inventory** với version, nguồn, giấy phép, mức độ sử dụng, owner, chính sách cập nhật, mức độ rủi ro và dấu vết artifact; liên kết dependency với feature thực tế.
3. Giải thích ý nghĩa và giới hạn của **Semantic Versioning**, version ranges, pre-release, version catalogs, lockfiles, checksums, SBOM và xác minh nguồn cung ứng phần mềm.
4. Lựa chọn cách nâng **patch/minor/major, một gói hay một nhóm đồng bộ, toolchain trước hay runtime trước**, dựa trên constraints thực tế thay vì chỉ chọn phiên bản cao nhất.
5. Nâng và kiểm một **Android Gradle** project có Android Gradle Plugin (AGP), Gradle, JDK, Kotlin, AndroidX, Compose/KSP hoặc các plugins liên quan mà không giả tất cả version combinations đều tương thích.
6. Nâng và kiểm một **iOS Swift Package Manager (SwiftPM)** project, phân biệt direct package requirements, transitive packages, `Package.resolved`, Xcode/Swift language mode, deployment target và tích hợp thư viện Apple frameworks.
7. Nhận diện trường hợp còn dùng **CocoaPods**, binary XCFramework và third-party native SDK; lập kế hoạch migration thay vì chuyển công cụ quản lý gói bằng một lệnh thiếu kiểm chứng.
8. Phân biệt **API bị đánh dấu deprecated, API bị xóa, thay đổi chữ ký, hành vi runtime, default policy của OS, giao thức backend và thay đổi dữ liệu lưu trữ**; đo mức độ ảnh hưởng độc lập của từng loại.
9. Thiết kế **adapter/facade, compatibility layer, feature flag và migration theo nhiều giai đoạn** để giảm vùng ảnh hưởng khi nâng API hoặc dependency.
10. Kiểm **khả năng tương thích tiến/lùi** giữa mobile app cũ, app mới và backend; xử lý versioning, request/response, schema, lỗi API và rolling deployment an toàn.
11. Kiểm đặc thù **offline-first**: Room/Core Data/SwiftData migration, outbox, idempotency key, dữ liệu pending, token và file ảnh bền khi nâng phiên bản.
12. Phân biệt lỗi **compile-time, dependency resolution, linkage/runtime, hành vi OS, logic nghiệp vụ, hiệu năng, quyền riêng tư và phát hành**; chọn cách phát hiện tương ứng.
13. Thiết lập **CI matrix** theo OS/device/build variant/API version và tự động hóa unit, integration, contract, UI, database-migration và release-artifact checks.
14. Xây **risk register, migration decision record, release gate** với owner, phạm vi thay đổi, bằng chứng, kế hoạch rollback/roll-forward và rủi ro còn lại.
15. Áp dụng **staged rollout, server compatibility window, monitoring và kill switch**, đồng thời hiểu giới hạn rollback của ứng dụng đã được cài trên máy người dùng.
16. Đánh giá tác động bảo mật, license và privacy khi phụ thuộc/SDK thu thập dữ liệu, tăng permissions, thay entitlements hoặc thay policy của nền tảng.
17. Tổ chức một đợt nâng dependency lặp lại được: chọn baseline, snapshot, upgrade branch, release candidate, smoke/regression, phê duyệt, theo dõi sau ship.
18. Áp dụng một tình huống nâng đa nền tảng có số liệu/test cụ thể, viết acceptance criteria, giải một bài tập độc lập và dùng checklist trước phát hành.

Bài thuộc chương **Bảo trì và nâng cấp** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Trong vòng đời thực tế, **nâng phụ thuộc và thích ứng API không phải thao tác thay số phiên bản đơn thuần**: chúng có thể làm thay đổi cách build, hành vi của OS, quyền, trạng thái offline, khả năng đọc dữ liệu cũ và khả năng ứng dụng đang cài gọi backend.

**Nguyên tắc trung tâm:** *Một lần nâng được xem là hoàn tất khi **thành phần mới đã được chọn có kiểm soát, hành vi mới đã được đối chiếu với hợp đồng cũ, dữ liệu người dùng còn nguyên, các luồng quan trọng đã được kiểm trên artifact phát hành và tổ chức biết phải làm gì nếu xảy ra sự cố.*** Việc lệnh build thành công chỉ là một bước trong chuỗi xác minh.

## 1. Tình huống xuyên suốt: một lần nâng không chỉ có một dependency

### 1.1. Ứng dụng FieldInspection Mobile

**FieldInspection Mobile** là ứng dụng biên bản hiện trường có bản Android gốc bằng Kotlin và iOS gốc bằng Swift. Nó hỗ trợ đăng nhập, danh sách và detail, ảnh camera/picker, lưu bản nháp ngoại tuyến, đồng bộ biên bản/ảnh qua API, thông báo và deep link. Một SDK networking, image loader hoặc persistence library thay đổi có thể tác động tới **dữ liệu thật của người dùng**, không chỉ API compile.

Bản giả định hiện tại **R1** hoạt động ổn định; đội muốn lên **R2** để khắc phục một advisory thư viện, tương thích toolchain mới và chuẩn bị hỗ trợ API server mới. Bài sẽ dùng **những version giả lập được gắn nhãn** thay vì khẳng định đây là các phiên bản SDK đang phát hành trong năm bất kỳ.

| Dữ kiện | Giá trị synthetic | Giải thích |
| --- | --- | --- |
| Test run | `run-upgrade-042` | Namespace/fixture độc lập |
| Mobile baseline | `mobile-R1` | Bản đã phát hành |
| Mobile candidate | `mobile-R2-rc1` | Chỉ dùng để mô phỏng, chưa deploy thật |
| Android toolchain | `AGP-A → AGP-B`, `Kotlin-K1 → Kotlin-K2` | Tên version giả định, phải tra compatibility table thật |
| iOS toolchain | `Xcode-X → Xcode-Y`, `Swift-S1 → Swift-S2` | Không suy điều kiện toolchain từ tên |
| Shared backend | `api-v1 + api-v2` cùng tồn tại một giai đoạn | Window chuyển tiếp có chủ đích |
| Tenant | `TENANT-NORTH`, `TENANT-SOUTH` | Negative account-isolation tests |
| Account A/B | `INSPECTOR-A` / `INSPECTOR-B` | Token và outbox theo đúng owner |
| Biên bản | `INSP-204`, revision 7 | Đang có draft offline |
| Ảnh | `ASSET-204` | File pending upload |
| Operation ID | `OP-UPLOAD-204-1` | Không đổi qua retry hoặc app upgrade |
| Local DB baseline | `schema 4` | R2 chuyển lên `schema 5` |
| Clock synthetic | `2026-12-15T09:00:00Z` | Test contract/expiry, không đo runtime latency |

**Không có PRACTICE_CONTEXT do Prime cung cấp.** Các version, API paths, dates, accounts, backend behaviors và tests trong bài là **giả định để học phương pháp**, không phải bằng chứng hệ thống thật đã nâng hay đã được kiểm định. Không dùng các nhãn `AGP-A`, `Swift-S2` làm tọa độ phụ thuộc có thể tải.

### 1.2. Tại sao “update all” nguy hiểm?

Một thay đổi Gradle plugin có thể đòi **Gradle/JDK** khác; Kotlin compiler mới có thể thay compatibility với **KSP hoặc Compose compiler configuration**; một SDK đăng nhập có thể đổi redirect URI và token storage; một phiên bản iOS package mới có thể nâng **minimum deployment target**, yêu cầu Swift concurrency isolation chặt hơn hoặc thêm privacy manifest. Đồng thời API backend `api-v2` có thể thay field trả về và schema offline của app phải migrate.

Nếu tất cả được sửa trong một PR không chia giai đoạn, khi app crash trên thiết bị cũ rất khó biết lỗi từ **toolchain, dependency, OS default, backend contract hay DB migration**. Nâng hiệu quả là **giảm số biến độc lập thay đổi trong mỗi lần xác minh**, nhưng vẫn nhóm các thư viện bắt buộc đồng bộ.

### 1.3. Kết quả mong muốn

Đợt R2 phải chứng minh:

1. Binary Android/iOS được build từ **danh sách version và nguồn đã xác minh**.
2. Dependency graph không chứa rủi ro supply-chain/compatibility chưa được triage theo policy.
3. App R1 **vẫn hoạt động** với backend khi R2 được phát hành.
4. R2 đọc, migrate và đồng bộ **draft schema 4** mà không mất ảnh/operation ID.
5. Account B không thấy dữ liệu A sau upgrade hoặc callback đến muộn.
6. API mới có **compatibility/reconciliation strategy**, không tự coi lỗi 409 hoặc unknown field là success.
7. Build mới đúng permissions, signing, background behavior, privacy declarations.
8. Có metrics/gate và cách **dừng rollout, roll-forward hoặc phục hồi** nếu R2 lỗi.

### 1.4. Các nhóm thay đổi không được trộn

| Nhóm | Ví dụ | Cần xem điều gì? |
| --- | --- | --- |
| Build/toolchain | AGP, Gradle, JDK, Xcode, Swift compiler | Build cache, plugins, compiler flags, min deployment |
| Direct runtime dependencies | Networking, image loader, persistence | API/binary/runtime semantics, vulnerabilities |
| Transitive dependencies | Runtime helpers, native artifacts | Version resolution/graph, ABI, license |
| Android/iOS SDK | target SDK, permission/API OS | Policy runtime/background behavior |
| Backend API | `api-v1 → api-v2` | Contract/client versions/idempotency |
| Data migration | Room/Core Data/SwiftData schema 4→5 | Persistent data and rollback compatibility |
| Security/privacy | SDK telemetry, entitlements, manifest | Data collection, logging, backup, signing |
| Delivery | CI pipelines, store rollout | Artifact provenance, monitoring, recovery |

## 2. Mô hình dependency: phiên bản khai báo không phải phiên bản thực thi

### 2.1. Direct, transitive, plugin và platform dependency

**Direct dependency** được dự án khai báo (ví dụ thư viện network). **Transitive dependency** được thư viện đó kéo vào. **Build plugin/compiler** ảnh hưởng cách tạo binary dù không trực tiếp chạy khi người dùng sử dụng app. **OS SDK và backend API** là ranh giới tương thích khác, không phải chỉ thêm một dòng Gradle/SwiftPM.

~~~mermaid
flowchart TB
    APP["FieldInspection Mobile R2"]
    APP --> AND["Android build"]
    APP --> IOS["iOS build"]
    AND --> AGP["AGP / Gradle / JDK"]
    AND --> KOT["Kotlin / compiler plugins"]
    AND --> LIBA["Network SDK A"]
    LIBA --> TRANS["Transitive library C"]
    IOS --> XCODE["Xcode / Swift toolchain"]
    IOS --> SWIFTPM["SwiftPM package B"]
    SWIFTPM --> TRANSB["Transitive framework D"]
    APP --> API["Backend v1/v2"]
    APP --> LOCAL["Local schema 4/5"]
~~~

Một scanner chỉ liệt kê dependencies trực tiếp sẽ bỏ sót libraries bắc cầu; mặt khác một scanner phát hiện package tồn tại trong repository chưa đủ chứng minh nó **có mặt trong release binary**. Cần dùng **resolved graph, artifact build và reachability** theo mục tiêu kiểm.

### 2.2. Khóa version khác giới hạn version

| Cách khai báo | Tính chất | Rủi ro/quy tắc |
| --- | --- | --- |
| Exact version | Chỉ định một version | Dễ tái lập, cần chủ động update |
| Version range | Cho phép nhiều version | Resolved version có thể drift khi resolve lại |
| Dynamic/latest | Chọn version mới theo repository | Khó audit/tái lập, phù hợp hạn chế trong CI |
| Version catalog (Gradle) | Tập trung alias/coordinates | Không tự khóa resolved transitive graph |
| Gradle dependency locking | Ghi lại resolved versions theo configurations | Phải kích hoạt và kiểm lockfiles thật |
| `Package.resolved` (SwiftPM) | Ghi resolved package identities/versions/revisions | Tùy workspace/package integration và commit policy |
| CocoaPods `Podfile.lock` | Ghi versions/checksums theo Pod resolution | Không thay source provenance/build validation |

**Version catalog là nguồn khai báo**, không đồng nghĩa dependency lockfile. Một PR đổi alias có thể kéo graph transitives khác dù code ứng dụng không đổi.

### 2.3. Dependency graph có thể giải quyết khác nhau theo variant

Android `debugRuntimeClasspath`, `releaseRuntimeClasspath`, unit test, instrumentation và build flavors có thể giải quyết phụ thuộc khác. iOS target app, widgets/extensions, tests và build configurations cũng có constraints riêng.

Nếu kiểm chỉ graph debug mà bỏ graph release, có thể bỏ sót SDK telemetry/permissions/natives đóng trong artifact cuối. **Quy trình inventory phải gắn với cấu hình/binary được đưa store.**

### 2.4. SBOM và nguồn cung ứng

Một **Software Bill of Materials (SBOM)** là manifest thành phần dùng cho kiểm security, license và ứng phó advisory. SBOM không tự chứng minh package đã được build đúng nguồn hoặc mọi package an toàn; cần:

- Package name, version, origin/registry, direct/transitive relationship.
- Checksums/signatures/verification metadata khi hệ sinh thái hỗ trợ.
- License và nghĩa vụ phân phối.
- Reachability/affected paths theo advisory.
- Artifact hash, build ID và dependency graph gắn đúng release.
- Owner chịu trách nhiệm update hoặc xử lý exception.

Không lưu private registry token vào SBOM hoặc CI logs. Khi phát hiện lỗ hổng mới, SBOM giúp xác định **các release đã bị ảnh hưởng** thay vì chỉ nhìn branch hiện tại.

## 3. Kiểm kê dependency và ownership trước khi nâng

### 3.1. Tạo dependency inventory có thể hành động

Không chỉ lập một danh sách “tên / version”. Một inventory hiệu quả ghi:

| Trường | Mục đích |
| --- | --- |
| Component/coordinate | Xác định đúng gói/plugin/SDK |
| Current / proposed version | Đối chiếu baseline và target |
| Direct/transitive/build/runtime | Biết cơ chế kéo vào |
| Platforms/targets | Android/iOS/extension/CI |
| Feature consumer | Login, image, DB, network, notification |
| Owner | Nhóm nhận trách nhiệm sửa/test |
| Release artifact mapping | Có trong R1/R2 ở variant nào |
| Security/licensing status | Advisory, license notice, policy |
| API delta | Source/binary/behavior changes |
| Constraints | AGP/Gradle/JDK/Swift/deployment/API version |
| Test coverage | Unit/integration/device/contract |
| Rollback constraints | Schema/backend/OS compatibility |

Một package có version mới nhất không mặc nhiên là **“phải nâng ngay”**; cân nhắc hỗ trợ nền tảng, stability, security, cost và liệu nó có phá vỡ các luồng quan trọng.

### 3.2. Inventory giả định của R1→R2

| ID | Thành phần | Trạng thái R1 | Đích R2 (synthetic) | Owner | Thay đổi có thể gây rủi ro |
| --- | --- | --- | --- | --- | --- |
| D-01 | Android build stack | `AGP-A/Kotlin-K1` | `AGP-B/Kotlin-K2` | Android platform | Compiler/plugin incompatibility |
| D-02 | Android image SDK | `IMG-1` | `IMG-2` | Android UI | Request API/cache keys changed |
| D-03 | Android DB library | `DB-4` | `DB-5` | Data | Migration runtime behavior |
| D-04 | iOS network package | `NET-S1` | `NET-S2` | iOS/network | Async API/error semantics |
| D-05 | iOS persistence stack | `PERSIST-S1` | `PERSIST-S2` | Data/iOS | Schema & deployment target |
| D-06 | Auth SDK cả hai nền tảng | `AUTH-A` | `AUTH-B` | Identity | Redirect/session/token change |
| D-07 | SDK analytics | `AN-1` | `AN-2` | Privacy | Data collection/manifest |
| D-08 | Backend mobile API | `api-v1` | `api-v1+api-v2` | Backend | Contract and old clients |

Những tên viết hoa là **mã bài tập**, không phải tên package có thật. Nhờ phân bổ owner theo **consumer tính năng**, đội nâng build biết ai kiểm offline, auth, camera/ảnh, privacy và server.

### 3.3. Baseline kiểm tra cái gì?

Trước khi thay version:

1. Xác nhận R1 build/CI hiện tại **PASS** và có artifact identity.
2. Ghi resolved direct+transitive graph cho **release variants**.
3. Snapshot API contract, DB schema và dữ liệu offline synthetic.
4. Lưu baseline startup, crash-free sessions, frame latency, sync success rate theo phương pháp đo hiện có.
5. Chụp danh sách permissions/entitlements, background modes, privacy/SDK inventory.
6. Xác định policy support devices/OS versions.
7. Chốt người review và các tiêu chí chặn release.

Nếu baseline đã fail một UI test không liên quan, phải phân biệt **pre-existing failure** với regressions của R2; không âm thầm bỏ test để “mở đường nâng dependency”.

### 3.4. Risk register cho từng nhóm thay đổi

~~~text
dependency_change_id: D-06
component: Auth SDK (synthetic)
owner: identity-team
current: AUTH-A
target: AUTH-B
change_class: major or behavior-changing (to verify)
affected_flows:
  - sign in / callback redirect
  - refresh token / logout
  - background upload authorization
  - account A -> account B switch
risks:
  - stale token applied after logout
  - redirect URI mismatch
  - SDK migration changes secure storage
required_evidence:
  - API contract tests
  - Android+iOS device auth regression
  - release config and token storage review
rollback_assumptions:
  - backend accepts old/new token flows in overlap window
status: PLANNED
~~~

**Risk register không phải phụ thuộc vào một CVE mới được tạo**: một thay đổi hợp lệ về API có thể làm mất phiên đăng nhập hoặc dữ liệu offline, dù không có lỗ hổng thư viện.

## 4. Versioning và tương thích: SemVer giúp dự đoán chứ không bảo đảm

### 4.1. Đọc major.minor.patch với giả định

Theo **Semantic Versioning**, khi một dự án thực sự tuân SemVer và định nghĩa public API:

- **Patch:** sửa lỗi tương thích ngược ở API công khai.
- **Minor:** thêm tính năng tương thích ngược.
- **Major:** thay đổi không tương thích API công khai.

Tuy nhiên versioning của mỗi dự án có thể khác; **0.x**, prerelease, toolchain SDK, Apple/Android platform version và remote services không nhất thiết tuân SemVer như một package thư viện. Một patch vẫn có thể gây regression runtime do bug.

### 4.2. Ba lớp tương thích

| Lớp | Ví dụ | Test phát hiện |
| --- | --- | --- |
| **Source compatibility** | Đổi hàm/call signature, namespace/import | Compiler/typechecker, API usage tests |
| **Binary/link compatibility** | Native symbol/ABI bị thay, framework không load | Link/load tests trên artifact/ABI architectures |
| **Behavior compatibility** | Same method nhưng retry, cache, callbacks khác | Integration/device/API contract tests |

Đổi version không khiến compiler báo lỗi nếu thư viện thay **default timeout**, invalidation, caching hoặc analytics collection. Đó là lý do cần test hành vi nghiệp vụ và privacy bên cạnh build.

### 4.3. Deprecated không đồng nghĩa đã bị xóa

Một API `@Deprecated`/`@available(*, deprecated)` có thể vẫn compile nhưng có nguy cơ mất trong bản tương lai. Quy trình:

1. Xác định **phương án thay thế chính thức** và version hỗ trợ.
2. Xem ý nghĩa API mới: cancellation, thread, error type, option defaults, permissions.
3. Đặt deprecation warning vào **backlog có owner/deadline**, có thể biến thành CI gate có chọn lọc.
4. Viết adapter/contract tests trước khi di chuyển các callsites.
5. Không “fix warning” bằng suppress toàn diện rồi mất khả năng quản lý nâng version.

### 4.4. Ma trận tác động thay đổi

| Thay đổi | Có thể build fail? | Có thể runtime fail? | Có thể mất dữ liệu? |
| --- | --- | --- | --- |
| Renamed Kotlin API | Có | Nếu wrapper fallback sai | Thấp nếu chỉ UI |
| KSP/compiler incompatibility | Có | Có thể lỗi generated code | Tùy data layer |
| Swift strict concurrency | Có thể warning/error | Có thể race nếu “fix” sai | Có với shared state |
| Auth SDK token storage changed | Không nhất thiết | Có | Có thể mất phiên/retry |
| Backend removed JSON field | Không nhất thiết | Có | Có nếu ghi đè default |
| Room/Core Data migration changed | Không nhất thiết | Có | **Cao** nếu destructive migration |
| OS tightened background permission | Không nhất thiết | Có | Pending work có thể đình trệ |
| Analytics SDK new data collection | Không nhất thiết | Có | Privacy/compliance risk |

### 4.5. Chọn phiên bản bằng evidence

Không chọn `latest` chỉ vì lớn hơn. Trước khi chọn target:

- Official release notes/changelog và migration guide của đúng package.
- Đồ thị phiên bản tương thích do vendor cung cấp.
- Security advisory/reachability và support lifecycle.
- Min OS/SDK, target SDK, CPU architectures, Swift language mode.
- License/privacy changes và OS permissions/entitlements mới.
- CI/device coverage hiện có và chi phí khôi phục.

Nếu một phiên bản gỡ API cần dùng trong app nhưng bản tiếp theo có fix, có thể chọn đích khác **có cơ sở**; không viết “skip major version là an toàn” khi đường nâng dữ liệu cần đi theo từng bước.

## 5. Quy trình nâng có kiểm soát và ra quyết định chia giai đoạn

### 5.1. Chu trình đề xuất

~~~mermaid
flowchart TD
    INV["Inventory + baseline"] --> READ["Changelog/advisory/compatibility"]
    READ --> RISK["Risk + impact + migration plan"]
    RISK --> BR["Small upgrade branch / grouped compatible stack"]
    BR --> COMP["Compile + dependency resolution"]
    COMP --> UNIT["Unit + contract + DB migration"]
    UNIT --> DEV["Android/iOS device regression"]
    DEV --> REV["Security/privacy/release review"]
    REV --> GATE{"All mandatory gates pass?"}
    GATE -->|No| FIX["Fix/revert/replan"]
    FIX --> BR
    GATE -->|Yes| STAGE["Signed RC + staged rollout"]
    STAGE --> MON["Observe + roll-forward/mitigate"]
~~~

### 5.2. Nâng theo cụm tương thích, không nhất thiết từng dependency

Ví dụ **AGP/Gradle/JDK/Kotlin/compiler-plugin** có ràng buộc version; không thể nâng Kotlin một mình nếu KSP hoặc compiler plugin chưa hỗ trợ. Nhóm theo **compatibility cluster**:

1. Build toolchain (AGP/Gradle/JDK, Kotlin/compiler plugins).
2. Android runtime libraries (network, UI/image, storage) khi tương thích.
3. iOS toolchain/Swift language mode.
4. SwiftPM/CocoaPods/framework dependencies.
5. Backend API compatibility changes.
6. DB schema + offline migration.

Các nhóm này có thể khác thứ tự theo sản phẩm. Điều quan trọng là có **bước kiểm tra giữa mỗi cụm**, không đổ toàn bộ vào một lần rồi không có causal attribution.

### 5.3. Change budget, risk-first

Một cách ưu tiên có ích:

- **Security urgent:** advisory reachable/secret leak, nhưng vẫn cần regression và risk gate.
- **Platform deadline:** OS/store target SDK hoặc Xcode requirement; kiểm thời hạn theo nguồn chính thức của kỳ phát hành, không tự đoán.
- **Compatibility critical:** SDK vendor sẽ ngừng hỗ trợ server/API cũ, cần overlap.
- **Product feature:** tính năng mới chỉ có ở version mới; cân nhắc business value.
- **Housekeeping:** cập nhật nhỏ, ổn định, có thể batch trong giới hạn an toàn.

Không để “đủ 100% latest versions” là KPI duy nhất; một ứng dụng crash offline hoặc không thể đăng nhập sau update gây rủi ro lớn hơn nhiều.

### 5.4. Quy tắc tách PR và điều kiện revert

Một PR nâng thư viện nên có:

- Old/new coordinates và phạm vi resolved graph thay đổi.
- Links tới release notes/migration docs.
- Code adapters/callsites đã đổi.
- Unit/regression/contract results.
- API/DB compatibility implications.
- Owner và người review chịu trách nhiệm.
- Rollback/revert constraints (có schema migration không? backend đã đổi chưa?).

**Revert source PR** không tự khôi phục **DB của user đã migrate trên máy** hoặc backend contract bị xóa. Quyết định rollback phải bắt đầu bằng **data and protocol compatibility**, không bằng nút Revert trên Git.

## 6. Android: Gradle version catalog, khóa phiên bản và dependency graph

### 6.1. Chia cấu hình build và ứng dụng

Trong một Android project dùng Gradle Kotlin DSL, những loại version thường nằm ở các nơi khác nhau:

- **Gradle wrapper:** phiên bản Gradle runtime dùng để điều phối build.
- **Android Gradle Plugin (AGP):** plugin tạo Android variants/artifacts.
- **JDK:** chạy Gradle và các tác vụ build; còn **Java bytecode target** và `coreLibraryDesugaring` là cấu hình khác.
- **Kotlin compiler/compiler plugins:** hỗ trợ Kotlin source và code generation.
- **AndroidX/Compose/Room/KSP/third-party SDKs:** libraries/plugins theo tọa độ riêng.
- **compileSdk, minSdk, targetSdk:** ba mục đích khác nhau, **không** phải phiên bản dependency thông thường.

Đừng gộp việc tăng `compileSdk` với `targetSdk`: compileSdk cho phép build với API mới; **targetSdk có thể thay behavior/policy** của OS khi chạy. Nâng AGP cũng không tự bảo đảm mọi SDK/library đã tương thích.

### 6.2. Ví dụ version catalog có cú pháp minh họa

Một project thật có thể dùng `gradle/libs.versions.toml`:

~~~toml
# Illustrative syntax only; DO NOT copy sample versions as official targets.
[versions]
androidxCore = "1.12.0"
retrofit = "2.9.0"

[libraries]
androidx-core = { module = "androidx.core:core-ktx", version.ref = "androidxCore" }
retrofit = { module = "com.squareup.retrofit2:retrofit", version.ref = "retrofit" }

[bundles]
network = ["retrofit"]
~~~

Các số `1.12.0`/`2.9.0` **chỉ giúp minh họa cấu trúc cấu hình**, không đại diện bản nên dùng tại thời điểm học. Thực tế phải đối chiếu changelog/advisory/compatibility của target đã chọn; không cần thêm một package chỉ để bài này hợp cú pháp.

~~~kotlin
// app/build.gradle.kts — illustrative use of generated catalog accessors
dependencies {
    implementation(libs.androidx.core)
    implementation(libs.retrofit)
}
~~~

Nếu tên alias/catalog khác, generated accessors cũng có thể khác. Catalog tập trung khai báo, **không đảm bảo bản dependency bắc cầu đã được resolve giống hệt ở mọi machine** nếu resolution strategy và lock/verification không thống nhất.

### 6.3. Lock dependency resolution có điều kiện

Gradle có cơ chế **dependency locking** hỗ trợ lưu resolved version cho những configurations thích hợp. Ví dụ cú pháp:

~~~kotlin
// Root build.gradle.kts; behavior is project/Gradle-version dependent.
allprojects {
    dependencyLocking {
        lockAllConfigurations()
    }
}
~~~

Một quy trình thường gồm:

~~~bash
# Illustrative Gradle commands; choose real tasks/configurations in project.
./gradlew :app:dependencies --configuration releaseRuntimeClasspath
./gradlew :app:dependencies --configuration releaseRuntimeClasspath --write-locks
./gradlew :app:dependencyInsight --dependency example-module --configuration releaseRuntimeClasspath
~~~

**Cần lưu ý:** lệnh `--write-locks` chỉ cập nhật lock state cho configurations **thực sự được resolve** trong run; khác configurations/build variants có thể chưa được bao phủ. Một số project dùng các cách cấu hình locking khác nhau theo Gradle version, nên luôn kiểm chính **lockfiles được tạo**, danh sách variants và CI resolution. Không dùng flag để ghi lại lockfiles mới rồi bỏ qua code review.

### 6.4. Dependency verification khác dependency locking

Locking giúp ổn định **phiên bản được chọn**; **dependency verification** kiểm tính toàn vẹn/trust metadata của artifacts theo cơ chế Gradle hỗ trợ (ví dụ checksum/signatures). Hai lớp giải quyết các vấn đề khác nhau:

| Vấn đề | Locking | Verification |
| --- | --- | --- |
| Transitive dependency nâng version ngoài ý định | Hỗ trợ chặn drift | Không trực tiếp |
| Artifact bytes bị thay so với metadata tin cậy | Không đủ | Hỗ trợ phát hiện |
| Registry/plugin repository đã bị kiểm soát | Không bảo đảm | Cần policy trust, verification, provenance |
| License/CVE advisory | Không tự kiểm | Không tự kiểm |
| Reproducible output artifact | Chỉ là một điều kiện | Chỉ là một điều kiện |

Phải bảo vệ **quy trình tạo và review verification metadata**: tin và lưu checksum của chính artifact độc hại đầu tiên sẽ không tự làm package trở nên an toàn.

### 6.5. Phân tích dependencyInsight và conflicts

Một package có thể xuất hiện nhiều lần trong graph với version constraints khác. Gradle có rules để giải quyết các phiên bản; khi một nâng cấp buộc transitive lên target khác, cần xem:

1. Ai yêu cầu module?
2. Version nào đã được **selected** và vì sao?
3. Có conflict, constraint, force hoặc platform/BOM không?
4. Đã xem `releaseRuntimeClasspath` và relevant test/flavor variants chưa?
5. Package mới có native code hoặc permission/resources mới không?

Tránh `force` một version bừa bãi để làm build xanh. Ép version có thể vượt qua metadata constraints nhưng tạo `NoSuchMethodError`/`ClassNotFoundException` hoặc runtime corruption khi consumer mong ABI khác.

### 6.6. BOM và platform

Một **Bill of Materials (BOM)** trong Gradle có thể giúp đồng bộ version của **một nhóm modules thuộc cùng hệ sinh thái**, nhưng **không** có nghĩa nó tự kiểm tương thích với AGP/Gradle/JDK, tất cả AndroidX, hay mọi SDK bên thứ ba.

~~~kotlin
// Illustrative structural pattern; choose BOM coordinates/version
// only from the official documentation for the actual project.
dependencies {
    implementation(platform("example.vendor:mobile-bom:1.0.0"))
    implementation("example.vendor:feature-a")
    implementation("example.vendor:feature-b")
}
~~~

`example.vendor` và `1.0.0` chỉ là tọa độ giả; **không phải gói có thể tải**. Dù dùng BOM, vẫn review resolved graph, known incompatible combinations và release binary.

### 6.7. Không sao chép cache như biện pháp kiểm dependency

Gradle cache là cơ chế tăng tốc, không phải source of truth. Khi build khác kết quả giữa máy, trước hết so **wrapper/toolchain/resolution/lockfile/repository settings/environment/build variants**; đừng giải quyết bằng “xóa mọi cache” rồi báo đã sửa root cause. Khi cần clean build để kiểm reproducibility, hãy ghi rõ **cold cache/warm cache** và test actual release graph.

## 7. Android: quản lý compatibility cluster AGP, Gradle, JDK, Kotlin, KSP, Compose

### 7.1. Vì sao compiler stack phải được kiểm theo ma trận?

Một bản AGP mới có thể yêu cầu Gradle/JDK tối thiểu, Gradle mới có thể thay plugin APIs, Kotlin compiler mới thay language behavior hoặc compiler plugin API, và KSP/codegen plugin cần version tương thích. Compose compiler integration có thể thay theo Kotlin generation/tooling. Không có quy tắc tổng quát rằng tăng **mọi version lên latest** sẽ thành một tổ hợp hợp lệ.

Trước khi sửa:

| Thành phần | Current | Proposed | Kiểm bắt buộc |
| --- | --- | --- | --- |
| Gradle wrapper | Wrapper R1 | Wrapper R2 | AGP plugin compatible? |
| AGP | AGP-A | AGP-B | Gradle/JDK/compile SDK requirements |
| JDK runtime | JDK-J1 | JDK-J2 | CI/local machine/Gradle daemon |
| Kotlin | K1 | K2 | Android/Compose/KSP/serialization plugins |
| KSP/codegen | P1 | P2 | Kotlin compiler compatibility |
| Compose/toolkit | U1 | U2 | Runtime/compiler/libraries and API changes |
| Test framework | T1 | T2 | Test discovery/instrumentation/device support |

**Tất cả nhãn ở bảng là synthetic.** Khi làm thật, lấy các yêu cầu phiên bản từ **tài liệu release notes và compatibility tables của chính vendor**, không dùng số ghi trong bài làm tham chiếu hiện hành.

### 7.2. Thứ tự thử nghiệm khi build fail

~~~text
1. Verify JDK used to run Gradle, wrapper version, AGP constraints.
2. Resolve plugins and all release dependencies.
3. Compile Kotlin/Java and generated code (KSP/annotation processors).
4. Resolve Android resources, manifest merge and R8/shrinker.
5. Assemble release-like artifact and inspect merged settings.
6. Run tests that execute generated code and platform API calls.
7. Run device smoke/regression and performance.
~~~

Lỗi `Unresolved reference` có thể do API rename, nhưng lỗi symbol/plugin initialization có thể do compiler binary mismatch. Phân loại **root cause** trước khi sửa bằng cách downgrade tùy ý.

### 7.3. Android compileSdk, targetSdk, minSdk

- **compileSdk:** Android SDK APIs mà code có thể biên dịch theo; tăng compileSdk có thể đưa ra API/deprecation warnings.
- **targetSdk:** cho OS biết ứng dụng hướng tới hành vi/chính sách thế hệ nào; nâng có thể làm **permission, background execution, intent/export, storage** thay đổi.
- **minSdk:** mức OS tối thiểu được hỗ trợ; tăng minSdk làm **loại thiết bị cũ** và phải là quyết định sản phẩm/phân phối có số liệu.

Ba giá trị không buộc luôn bằng nhau. Một thư viện mới tăng **minimum supported Android version** có thể ép thay minSdk; cần kiểm binary metadata và device population, không tự thay và gọi đó là refactor vô hại.

### 7.4. R8/ProGuard/shrinker là thành phần của bản phát hành

Một SDK mới có thể thêm reflection/serialization/names hoặc cần giữ classes khi shrink. App **debug hoạt động nhưng release crash** nếu keep rules không phù hợp hoặc code dựa vào reflection không được mô tả.

Kiểm:

- Release variant có minify/shrink như production.
- Serialization/DI generated code hoặc reflection có unit/integration tests.
- Mapping file được giữ bảo mật cho crash deobfuscation.
- Không vô hiệu toàn bộ shrinker chỉ để che root cause mà bỏ qua kích thước/bảo mật/hiệu năng.
- Không dùng broad keep rule quá mức nếu có chính sách tối ưu/giảm bề mặt tấn công.

### 7.5. Nâng image loader hoặc navigation không chỉ thay tên phương thức

Ví dụ image SDK đổi API request/cancellation:

~~~text
OLD:
  view-model asks loader to fetch image
  results delivered through callback
NEW:
  suspending loader call + explicit lifecycle ownership

Required tests:
  - No stale image after RecyclerView reuse
  - Cancel old request on Compose row identity change
  - Account A image never displayed in B session
  - New cache key still includes tenant/asset/version/size
  - No accidental full-resolution decode / memory spike
~~~

Đây là **mẫu thay đổi tổng quát**, không phải API migration guide của một image loader cụ thể. Mục tiêu là kiểm **hành vi**: quyền, chất lượng ảnh, memory, network, lifecycle.

### 7.6. Permission và background execution khi tăng target SDK

Một lần nâng SDK có thể khiến app cần sửa:

- Runtime permissions/notification access.
- Truy cập media/photo picker/URI grants và persistent upload sources.
- Scheduling constraints/foreground service types.
- Notifications/deep links/PendingIntent mutability.
- Storage backup/data extraction policies.

Không suy “WorkManager sẽ chạy đúng giờ” chỉ vì app build với targetSdk mới. Tác vụ nền chịu điều phối OS; test **state recovery, retry, data integrity, authorization**, không chỉ thời điểm callback.

### 7.7. Những lỗi cần chia tầng

| Dấu hiệu | Khả năng nguyên nhân | Test/công cụ phù hợp |
| --- | --- | --- |
| Gradle sync fail | Plugin/repository/AGP-wrapper mismatch | Plugin resolution/build diagnostics |
| KSP task fail | Kotlin/KSP compiler mismatch | Codegen/plugin version matrix |
| Compile Unresolved API | Signature/namespace changed | Compiler + migration guide |
| `NoSuchMethodError` | Runtime dependency conflict/ABI mismatch | Release dependency graph + device |
| App start crash only release | Shrinker/manifest/resources | Signed release-like smoke |
| Push denied after target update | Permission behavior | OS target-device E2E |
| Upload stuck after OS upgrade | Background/network/storage policy | Long-running device tests + outbox |
| Cache leak after SDK update | New key/lifetime/defaults | Account-switch tests + memory profiler |

Một lần nâng phải gắn lỗi với **thành phần và test đang fail**, tránh “sửa cho hết đỏ” bằng cách suppress mọi warning.

## 8. Android: xử lý API AndroidX/Room/Navigation/WorkManager và schema

### 8.1. Đổi API declarative/UI có thể làm hỏng lifecycle

Compose, ViewModel/Lifecycle, Navigation và UI toolkit khác có thể thay semantics của `remember`, state observation, navigation back stack, SavedState hoặc recomposition. Khi đổi API:

- Xác định state nào là **tạm UI**, state nào là **screen state**, state nào phải được lưu bền.
- Kiểm repeat rotation, process death, multi-window, deep links.
- Không lưu token/bitmap lớn vào Bundle/SavedState chỉ để “khôi phục”.
- Không để coroutine/callback của màn A sống và ghi vào màn B.

**API đổi tên** không đủ lý do refactor toàn bộ state architecture trong cùng PR nếu không có coverage. Ưu tiên bọc dependency sau facade và thay dần từng screen.

### 8.2. Room schema migration không tương đương nâng version thư viện

Có **hai khái niệm khác nhau**:

1. **Room library version** thay đổi thư viện/runtime/compiler.
2. **App database schema version** thay đổi cấu trúc dữ liệu người dùng.

Nâng Room library mà schema không đổi **không nhất thiết** cần migration DB; ngược lại thay entity/table làm version schema tăng dù Room library giữ nguyên. Phải có test migration cho **từng đường từ phiên bản đang được người dùng sử dụng** đến schema mới.

### 8.3. Ví dụ migration schema 4 → 5

Giả định R1 có bảng `outbox`: operation_id, owner_tenant, file_path, status. R2 muốn thêm cột `last_attempt_at_epoch_ms` để quan sát retry. Một migration minh họa:

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_4_5 = object : Migration(4, 5) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE outbox " +
            "ADD COLUMN last_attempt_at_epoch_ms INTEGER"
        )
    }
}
~~~

**Ý nghĩa:** thêm nullable column cho records cũ để **không phá operation ID/file_path/owner**. Thực tế cần đối chiếu exact entity schema, default values, indices/foreign keys, Room export schema, database engine/version và DAO logic. Không giả mọi phép `ALTER TABLE` hoặc column type đều được hỗ trợ giống nhau.

### 8.4. Test migration phải dùng dữ liệu từ version cũ

~~~text
Before upgrade (R1 schema 4):
  outbox operation = OP-UPLOAD-204-1
  owner = TENANT-NORTH / INSPECTOR-A
  file_path = app-owned durable staged photo
  status = PENDING
  inspection INSP-204 rev7 exists

Install/launch R2 schema 5:
  schema migration completes
  operation ID unchanged
  owner/tenant unchanged
  file still exists and can be opened
  newly added last_attempt_at_epoch_ms may be null
  retry uses authorized A context and stable ID
  backend accepts exactly-once effect by idempotent contract
~~~

Không test bằng cách cài R2 sạch rồi tạo DB schema 5 từ đầu: đó là **fresh-install test**, không phải **upgrade migration test**. Phải tạo database R1 hoặc dùng fixture được xuất/kiểm từ schema cũ, sau đó nâng app.

### 8.5. Không bật destructive fallback cho dữ liệu nghiệp vụ

`fallbackToDestructiveMigration` (hoặc tương đương) có thể xóa và tạo lại DB khi thiếu đường migration. Với **pending offline drafts/outbox**, điều đó có thể gây mất dữ liệu không thể khôi phục. Chỉ dùng chiến lược xóa được **trong các store thực sự có thể tái tạo**, được product/security/data policy cho phép, và có test chứng minh; đừng dùng nó để làm crash biến mất.

### 8.6. WorkManager nâng version phải kiểm bền vững

Một job đã persist trong scheduler có thể chạy sau app update. Worker class/parameters/schema có thể thay, session token bị revoke và input data cũ vẫn còn. Kiểm:

- Worker name/entrypoint và input schema cũ có được xử lý sau nâng không.
- Unique work/policy giữ idempotency.
- Retry/backoff đúng API error classes (401/403 vs 503).
- File nguồn tồn tại và có quyền đọc, không nằm duy nhất trong evictable cache.
- Account A worker không mượn B token khi B vừa login.
- OS constraints không được hiểu là SLA thời gian.

Không tạo một worker mới “đúng” trong R2 nhưng bỏ mặc persisted work R1 rồi kết luận migration thành công.

## 9. iOS: Swift Package Manager, Package.resolved và phạm vi dependency

### 9.1. SwiftPM quản lý những gì?

**Swift Package Manager (SwiftPM)** mô tả packages/products/targets và version requirements. Một Xcode app project có thể thêm package dependencies qua Xcode hoặc cấu hình package manifests; **không phải mọi app đều có một `Package.swift` ở thư mục gốc**. Trong CI, `Package.resolved` hoặc workspace resolution state phải được kiểm theo cấu hình thực.

Giới hạn:

- Package dùng nguồn Swift, Objective-C, C/C++ hoặc binary targets tùy khai báo.
- Từng target iOS/macOS/watchOS và extension có availability/platform requirements.
- Package mới có thể đổi minimum deployment target hoặc Swift tools version.
- Một package có thể phụ thuộc bắc cầu vào version khác cùng tên/dải, gây resolution conflict.
- Binary target như XCFramework có platform slices, signing/integrity/privacy requirements riêng.

### 9.2. Ví dụ SwiftPM manifest

~~~swift
// Package.swift for an illustrative reusable Swift package,
// not necessarily the app's own Xcode project.
// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "InspectionCore",
    platforms: [
        .iOS(.v16)
    ],
    products: [
        .library(name: "InspectionCore", targets: ["InspectionCore"])
    ],
    dependencies: [
        .package(
            url: "https://github.com/example/inspection-network.git",
            exact: "1.4.0"
        )
    ],
    targets: [
        .target(
            name: "InspectionCore",
            dependencies: [
                .product(
                    name: "InspectionNetwork",
                    package: "inspection-network"
                )
            ]
        )
    ]
)
~~~

**Toàn bộ URL/package/version ở đây là synthetic**; nó có thể không tồn tại và không dùng làm target thực. `.iOS(.v16)` là ví dụ tối thiểu của package manifest chứ không tự chứng minh app R2 hỗ trợ iOS 16; deployment target của app/extensions và transitive packages cần kiểm riêng. Trong dự án thực, chỉ dùng các tọa độ được xác minh từ nguồn chính thức.

### 9.3. Package.resolved giúp audit nhưng không thay test

SwiftPM giải quyết package graph từ version requirements, còn `Package.resolved` ghi các pins đã resolve theo workspace/project integration. Quy trình:

1. Xác định **đúng vị trí resolution file** của Xcode workspace/package.
2. So pins cũ/mới, nguồn repository, revisions và transitive graph.
3. Ghi nhận thay đổi ngoài ý định do dependency updates.
4. Commit/giữ file resolution theo policy của app team và kiểm CI dùng đúng file.
5. Build cho app target, widget/share extension, tests và device/simulator architectures.

Không kết luận “mọi transitive package đã khóa” nếu CI đang tự resolve lại với settings khác hoặc file `Package.resolved` không được dùng tại workspace thực.

### 9.4. Xcode resolve package command cần gắn environment

Một pipeline có thể gọi:

~~~bash
# Illustrative macOS runner commands; replace workspace/scheme with real names.
xcodebuild -resolvePackageDependencies \
  -workspace FieldInspection.xcworkspace \
  -scheme FieldInspection

xcodebuild -showBuildSettings \
  -workspace FieldInspection.xcworkspace \
  -scheme FieldInspection
~~~

Chạy trong môi trường macOS có **Xcode đã chọn đúng phiên bản**, signing/capabilities và workspace path hợp lệ. Các lệnh minh họa nhằm chỉ rõ điểm kiểm; không có workspace thật để thực thi trong bài. Không dùng máy CI tự chọn Xcode khác với local mà vẫn tuyên bố build có thể tái lập.

### 9.5. Exact pin không giải quyết API changes

Nếu app pin package ở một revision mới và build thành công nhưng package đổi:

- Delegate callback execution context.
- Kiểu lỗi hoặc default retry policy.
- Cache invalidation behavior.
- Network certificate validation configuration.
- Data collection/privacy declarations.

thì **integration/device contract tests** vẫn cần chạy. Resolved pin làm thay đổi có thể **truy vết**; nó không chứng minh **hành vi** giống version trước.

### 9.6. Transitive constraints và diamond graph

Giả sử package A và B đều phụ thuộc C nhưng hai version ranges không có giao nhau. Không có một “lệnh force bất kỳ” chắc chắn an toàn. Cần:

1. Kiểm upstream package requirements.
2. Xác định version C thật sự tương thích với cả hai.
3. Đổi target A/B hoặc chờ bản sửa chính thức.
4. Nếu fork, quản lifecycle/security/licensing, không tạo mã mãi không owner.
5. Chạy binary/runtime checks với đúng sản phẩm cuối.

Một fork transitive dependency còn tồn tại sau release là **nợ bảo trì có owner**, không phải sửa tạm rồi quên.

## 10. iOS: CocoaPods, XCFramework, Xcode và toolchain migration

### 10.1. Khi app còn dùng CocoaPods

Nhiều app cũ dùng `Podfile`, `Podfile.lock` và `.xcworkspace`. Không nhất thiết phải chuyển ngay sang SwiftPM trong cùng đợt nâng SDK: chuyển package manager cũng có thể làm đổi binary linking, resource bundles, build phases và target settings.

Quy trình an toàn:

- Kiểm `Podfile.lock` được quản theo policy, đối chiếu resolved dependencies.
- Dùng `pod install` để tái hiện lock hiện có; `pod update` khi **có chủ đích** thay version theo scope.
- Review podspec/targets, script phases, static/dynamic framework embedding.
- Kiểm resource bundles, privacy manifests, architectures và extension compatibility.
- Không commit/xuất credentials từ private spec repositories.

Không coi `pod install` và `pod update` đồng nghĩa; lệnh cập nhật rộng có thể kéo nhiều transitives ngoài ý định.

### 10.2. Migration CocoaPods → SwiftPM là một dự án riêng

Khi chuyển:

1. Lập inventory pods nào có SwiftPM support chính thức.
2. So product/module names, import paths và resources.
3. Kiểm build settings, linker flags và third-party scripts.
4. Kiểm target app/extension cùng dùng package hay cần split.
5. So binary size/startup, signing, dSYM, symbolication.
6. Kiểm privacy manifest/license notices được đóng gói đúng.
7. Chạy hai nhánh **tương đương functional test**, không chỉ xóa `Pods/`.

Trong một migration lớn, có thể giữ CocoaPods và SwiftPM cùng tồn tại theo thiết kế, nhưng phải tránh **trùng library/symbol** hoặc hai phiên bản runtime khác nhau. Cleanup package manager cũ chỉ khi build graph/artifacts đã được xác minh.

### 10.3. XCFramework và native binary dependencies

Với SDK phân phối dạng `.xcframework`, kiểm:

- Có slices đúng cho device/simulator architectures được hỗ trợ.
- Minimum OS và Swift module/ABI compatibility theo vendor.
- Resource bundles, code signing/embedding settings và privacy data.
- Symbols/dSYM, crash reporting, license và provenance.
- Native callbacks/threading/cancellation và lifecycle trong release.

Một library compile được trên simulator có thể thiếu device slice hoặc crash do runtime linkage khi phân phối. Cần **archive/distribution smoke** trên thiết bị hoặc pipeline tương đương.

### 10.4. Xcode/Swift compiler version và language mode

Nâng Xcode có thể mang theo Swift compiler, SDK headers, signing toolchain và warnings mới. **Swift language mode không nhất thiết tự chuyển chỉ vì Xcode mới**, nên kiểm cụ thể:

- Swift language version/mode của từng target.
- Strict concurrency checking settings và mức diagnostics.
- Minimum iOS deployment target/availability annotations.
- Target architectures/build configuration và binary distribution settings.
- Compile-time availability vs runtime feature checks.

Không tự bật mọi strict mode và refactor hàng trăm callsites trong cùng PR với đổi networking SDK nếu chưa có plan test. Mỗi thay đổi về compiler/language có thể đáng một bước kiểm riêng.

### 10.5. iOS entitlements, permission và store metadata

Một SDK mới có thể yêu cầu:

- Additional background modes, push notifications hoặc Associated Domains.
- Keychain access group/App Groups.
- Photo/camera/location usage descriptions.
- Privacy manifest, tracking/data collection disclosures.
- Security transport exceptions (cần review nghiêm).

**Không** chấp nhận tất cả permission/entitlement mà vendor đề nghị nếu tính năng không dùng chúng. Có thể từ chối SDK hoặc cấu hình feature hẹp hơn để giảm bề mặt rủi ro. Rebuild signed IPA và inspect **entitlements thực của artifact** thay vì chỉ Info.plist trong source.

### 10.6. Apple platform APIs và lifecycle

Khi nâng deployment target hoặc SDK, app có thể tiếp cận API mới nhưng vẫn cần kiểm:

- `scenePhase`/scene lifecycle khi multi-window, background, foreground.
- `URLSession` cancellation và background transfer/file ownership.
- `Keychain` accessibility khi device locked/reboot.
- Local persistence migration khi app được nâng từ version cũ.
- Push/Universal Link/WKWebView handler behavior.

Không xem các phiên bản iOS có cùng behavior chỉ vì một API được đánh dấu available. Hãy test **lowest supported OS** và OS mới theo device matrix.

## 11. Swift API migration: async/await, errors, actors và ownership

### 11.1. Callback → async không chỉ là đổi cú pháp

Một SDK cũ có callback:

~~~swift
// Synthetic legacy SDK API.
func fetchRecord(
    id: String,
    completion: @escaping (Result<Record, Error>) -> Void
)
~~~

Một phiên bản mới có thể cung cấp:

~~~swift
// Synthetic new SDK API.
func fetchRecord(id: String) async throws -> Record
~~~

Trong cả hai trường hợp, cần kiểm **hành vi**:

- Callback có luôn được gọi đúng một lần trong lỗi/cancel?
- Thread nào nhận kết quả? Có đưa UI update lên main actor không?
- Cancellation của `Task` có **thực sự hủy network request**, hay chỉ ngừng chờ?
- Lỗi `401/403/409/503` còn phân biệt chính xác không?
- Kết quả A đến sau logout có bị gắn vào B UI không?
- Retry có đổi operation ID hoặc body không?

Việc compiler tự đề xuất `async/await` không giải quyết các questions này.

### 11.2. Adapter cô lập dependency mới

Thay vì để toàn bộ screens gọi SDK trực tiếp, định nghĩa interface ứng dụng:

~~~swift
struct InspectionDTO: Sendable {
    let id: String
    let revision: Int
    let tenantId: String
}

protocol InspectionGateway {
    func load(
        id: String,
        session: SessionSnapshot
    ) async throws -> InspectionDTO
}
~~~

`SessionSnapshot` là kiểu **application-defined** cần tạo trong dự án thật, giữ thông tin identity/tenant/credential theo contract an toàn; không phải type có sẵn của Swift. Gateway cho phép app test auth/tenant constraints mà không lệ thuộc signature riêng của vendor SDK.

### 11.3. @MainActor và actor isolation

Khi nâng strict concurrency checking, lỗi compiler có thể cho thấy UI state đang được mutate từ background callback. Cách xử lý đúng là định nghĩa **ownership/isolation**, không bôi `@unchecked Sendable` lên toàn bộ models chỉ để hết cảnh báo.

~~~swift
@MainActor
final class InspectionViewModel {
    private(set) var record: InspectionDTO?
    private var activeSessionGeneration: Int = 0

    func setSessionGeneration(_ value: Int) {
        activeSessionGeneration = value
        record = nil
    }

    func applyIfCurrent(
        _ result: InspectionDTO,
        generation: Int
    ) {
        guard generation == activeSessionGeneration else { return }
        record = result
    }
}
~~~

Đây là **ví dụ cô lập state**; production còn cần account/tenant check ở local store và server, xử lý loading/errors/cancellation. Guard generation tránh một loại stale callback, không phải cơ chế xác thực server.

### 11.4. Continuation wrapper khi SDK cũ chưa có async API

Nếu bắt buộc bọc callback vào continuation, phải đảm bảo **resume đúng một lần** trong success/failure/cancellation theo contract của SDK. Việc thêm `withCheckedThrowingContinuation` không tự hủy native request khi Task cancel; cần thiết kế cancellation/ownership riêng. Không giữ callback chứa ViewController mãi trong SDK singleton.

Nếu SDK có thể gọi callback hai lần do bug, continuation có thể trap; **test adapter** phải phát hiện và xử lý nguồn lỗi bằng trạng thái bảo vệ. Chọn **native async API của vendor khi tin cậy** hoặc wrapper có ownership rõ, không code continuation tùy tiện.

### 11.5. Error taxonomy giữ nguyên hợp đồng nghiệp vụ

Một API mới có thể đổi error type:

~~~text
Old SDK:
  failure(code="token_expired")
  failure(code="permission_denied")
  failure(code="conflict")
  failure(code="timeout")

App-level mapped result:
  AuthRequired / Forbidden / Conflict / Retryable / PermanentFailure

New SDK:
  custom Error enum with different cases

Adapter must preserve the app-level mapping and associated data.
~~~

Nếu adapter bắt mọi lỗi thành `Retryable`, app có thể retry 403 vô hạn hoặc ghi trùng upload khi timeout. Do đó **error mapping regression tests** là một phần bắt buộc của nâng dependency.

### 11.6. Data/Keychain/persistence và actors

Khi sửa theo strict concurrency, tránh truyền non-Sendable database contexts/keychain wrappers/native image buffers qua threads/actors không được phép. Một fix bằng copying mọi object có thể tăng memory hoặc phá identity; thay vào đó dùng **immutable DTO, actor-owned context hoặc access APIs được nhà cung cấp khuyến nghị**.

Đặc biệt offline sync có thể chạy khi UI biến mất. Thử **background transfer/file staging** và transaction boundaries, không chỉ luồng UI đang foreground.

### 11.7. Deprecation migration phải có xóa đường cũ

Một chiến lược thường:

1. Bọc old API trong adapter có tests.
2. Thêm new implementation phía sau feature flag.
3. Chạy contract tests hai implementations.
4. Chuyển các callsites theo màn/feature.
5. Theo dõi errors/performance trên canary.
6. Xóa old implementation sau thời gian bảo đảm support/rollback thích hợp.

Không để hai token stores hoặc hai networking clients hoạt động đồng thời mãi mà không có owner; đó là nguồn rò secrets, đăng nhập sai và dependency drift.

## 12. Backend API thay đổi: quản lý hợp đồng khi nhiều client version cùng tồn tại

### 12.1. App store không cập nhật tất cả thiết bị đồng thời

Một backend có thể được triển khai trong một giờ, nhưng mobile app R1 có thể tồn tại trên thiết bị **nhiều ngày, tuần hoặc lâu hơn** tùy người dùng, thị trường, chính sách cập nhật và thiết bị offline. Vì thế **deploy api-v2** không đồng nghĩa mọi client đều dùng v2. Nếu backend xóa api-v1 trước khi client còn dùng, hậu quả có thể là:

- Màn list hiện trống hoặc parse fail.
- App offline không thể sync khi có mạng lại.
- Access token/refresh flow không tương thích.
- Workflows đang chờ ACK bị duplicate hoặc mất dữ liệu.
- User không thể nâng app ngay do OS/thiết bị unsupported.

**Điều kiện phát hành R2** phải có **compatibility window** cho R1 và kế hoạch đo adoption/version usage; tránh hứa một deadline tắt v1 không dựa trên dữ liệu.

### 12.2. Additive, behavior-breaking và contract-breaking

| Loại thay đổi | Ví dụ | Nguy cơ |
| --- | --- | --- |
| Additive | Thêm optional response field có default hợp lệ | Old client cần ignore unknown field |
| Schema-breaking | Đổi tên `inspectionId` thành `recordId`, xóa field cũ | Old parser fail/đọc rỗng |
| Type-breaking | `revision: Int` → nested object | Serialization/runtime fail |
| Semantic-breaking | Cùng HTTP 200 nhưng trạng thái chưa được commit | False success/data integrity |
| Authorization-breaking | Endpoint mới check scope khác | 403 hoặc security bypass |
| Retry-breaking | Thay idempotency lookup semantics | Duplicate upload/response leak |
| Error-breaking | 409 trả 200 với conflict field | Client ghi đè revision |
| Performance-breaking | Pagination defaults khác | UI/timeouts/memory pressure |

**Tương thích JSON syntax** không bảo đảm tương thích semantics. Một field mới có thể hợp lệ về serialization nhưng làm client cũ hiểu sai trạng thái “đã đồng bộ”.

### 12.3. Contract v1 và v2 dạng ví dụ

Giả sử API v1 trả:

~~~json
{
  "id": "INSP-204",
  "revision": 7,
  "status": "DRAFT",
  "lastModifiedUtc": "2026-12-15T09:00:00Z"
}
~~~

V2 thêm metadata:

~~~json
{
  "id": "INSP-204",
  "revision": 7,
  "status": "DRAFT",
  "lastModifiedUtc": "2026-12-15T09:00:00Z",
  "syncPolicy": {
    "requiresOwnerRecheck": true
  }
}
~~~

Nếu client v1 được cấu hình **strict unknown-field rejection**, ngay cả thay đổi additive cũng có thể gây parse fail. Cần kiểm serializer policy thực tế; đừng suy từ lý thuyết JSON. Nếu v2 thay hẳn tên field, backend nên cung cấp endpoint/representation v1 trong giai đoạn overlap hoặc adapter server rõ.

### 12.4. Contract test cho hai thế hệ client

~~~text
Client R1 + backend v1: baseline (PASS expected)
Client R1 + backend dual v1/v2: MUST remain compatible
Client R2 + backend dual v1/v2: MUST work
Client R2 + backend v2: MUST work when cutover planned

Additional:
  - unknown/missing optional fields
  - null and unknown enum values
  - 401, 403, 409, 429, 503, timeout
  - pagination and sorting semantics
  - attachment upload and idempotency
  - tenant/role authorization
~~~

Nếu một client v1 không thể parse unknown fields, đó là **compatibility defect cần khắc phục** ở server hoặc cần strategy giữ representation v1; không tự sửa v1 đã phát hành nếu người dùng chưa cập nhật.

### 12.5. Consumer-driven contracts có lợi gì?

Các consumer tests mô tả **những trường và hành vi R1/R2 thực sự cần**, giúp backend phát hiện breaking changes trước deploy. Tuy nhiên contract tests không thay:

- Authorization và cross-tenant negative tests.
- Data migrations ở server.
- Network/latency/partial-failure tests.
- OS lifecycle của mobile/background.
- E2E integration từ app cũ đến server mới.

Một contract được viết sai hoặc không phản ánh client ngoài đời vẫn có thể PASS mà sản phẩm fail. Theo dõi **telemetry adoption** và thiết bị còn dùng API cũ.

### 12.6. Phân biệt endpoint version và semantics version

Có thể version API qua URL (ví dụ `/v1/inspections`, `/v2/inspections`), header hoặc feature negotiation. Chọn cách nào phải dựa vào hợp đồng backend và quản lý version; không chỉ thêm `/v2` rồi cho rằng mọi request đã có backward compatibility.

**Tốt hơn là tương thích theo khả năng** với một số thay đổi: thêm optional field, duy trì enum fallback và bảo toàn semantics. Nhưng với breaking protocol, một endpoint/version riêng có thể giảm rủi ro.

### 12.7. Không dựa riêng vào User-Agent/mobile version để kiểm quyền

Backend có thể dùng client version để điều phối feature nhưng **authorization** luôn dựa vào identity/tenant/role/resource. Header `X-App-Version` do client gửi có thể bị sửa, không phải trust anchor. Nếu dùng remote feature flags/capability tokens, cần validation và fallback an toàn.

### 12.8. API sunset và telemetry

Trước khi loại v1:

1. Đo số requests/unique active clients còn dùng v1 theo privacy policy.
2. Kiểm clients offline lâu có thể sync pending data không.
3. Quyết định min supported app version và UX required-upgrade khi thật sự cần.
4. Thông báo/thiết kế fallback cho clients không tương thích OS mới.
5. Có cutover rehearsal và rollback server plan.
6. Không tắt v1 chỉ vì dashboard thấy “hầu hết” đã lên R2 trong một ngày.

Trong trường hợp **API v1 có lỗ hổng nghiêm trọng**, có thể buộc disable sớm theo incident response; nhưng vẫn cần phương án tránh mất offline data và giảm ảnh hưởng, không chấp nhận giữ security bypass chỉ để giữ compat.

## 13. Migration trạng thái offline: DB, outbox, file và token

### 13.1. Nâng package không được làm mất dữ liệu bền

Với R1, thiết bị A đang offline có `INSP-204`, `ASSET-204` và `OP-UPLOAD-204-1`. Khi app R2 cài thay R1:

~~~mermaid
sequenceDiagram
    participant R1 as R1 installed app
    participant DB as Durable DB/files
    participant R2 as R2 upgraded app
    participant WORK as Background worker
    participant API as Backend dual v1/v2
    R1->>DB: Store draft rev7 + pending OP-UPLOAD-204-1
    Note over R1,DB: App upgrades while offline
    R2->>DB: Read schema 4 -> migrate to 5
    DB-->>R2: Same owner, op ID, staged file
    R2->>R2: Verify session/account scope
    R2->>WORK: Resume eligible work
    WORK->>API: Retry same stable operation ID
    API->>API: Authorize and deduplicate
    API-->>WORK: Canonical ACK
    WORK->>DB: Persist ACK and cleanup per retention policy
~~~

**Đây là sơ đồ kỳ vọng**, không bảo đảm OS khởi chạy worker đúng thời điểm. Bảo đảm cần đạt là **bất kể app bị kill/background, dữ liệu/owner vẫn đúng sau nâng**.

### 13.2. Schema migration có tính một chiều

Nhiều storage migrations trên thiết bị là **forward-only** trong quy trình phân phối thông thường. Nếu R2 nâng DB lên schema 5, việc cài lại R1 schema 4 có thể không đọc được dữ liệu. Vì vậy:

- Không hứa **rollback binary** nếu không có **downgrade migration/data compatibility strategy** được test.
- Một downgrade có thể bị hạn chế bởi cơ chế ký/phân phối/OS; không mặc định người dùng cài lại bản cũ.
- Ưu tiên **roll-forward bằng hotfix R3**, server feature disable và giữ dữ liệu bền.
- Khi thật sự cần downgrade, phải test trên **copy dữ liệu synthetic được nâng từ R1**, không test trên fresh DB.

### 13.3. Expand–migrate–contract cho dữ liệu

Mô hình ba giai đoạn:

1. **Expand:** thêm cột/representation mới **không phá** đường đọc cũ.
2. **Migrate:** đọc cũ/ghi mới hoặc dual read/write có điều kiện; kiểm dữ liệu và cleanup.
3. **Contract:** xóa field/schema cũ chỉ sau khi toàn bộ supported clients/records đã chuyển và có rollback strategy.

**Dual write** có thể gây consistency risk nếu hai stores lệch; không tự xem nó an toàn hơn. Nếu dữ liệu quan trọng, cần transaction boundaries, reconciliation và idempotency tests.

### 13.4. Core Data/SwiftData/SQLite trên iOS

Với iOS:

- Core Data có lightweight migration cho một số model changes, nhưng **không phải mọi schema transformation đều tự suy ra được**.
- SwiftData migration model/schema/version behavior phụ thuộc OS/Xcode framework version; cần test theo **API và deployment target thực**.
- SQLite trực tiếp cần rõ versioning/transaction/backup/rollback.

Một model v2 được tạo sạch trên simulator không chứng minh app có thể mở **store v1 chứa dữ liệu cũ**. Tạo migration fixtures độc lập, kiểm file URLs, encryption/Data Protection, account scope và background access.

### 13.5. Persisted work/input data cũng là schema

WorkManager và iOS app-owned scheduling metadata có thể lưu:

~~~text
operationId: OP-UPLOAD-204-1
ownerAccount: INSPECTOR-A
tenant: TENANT-NORTH
assetPath: durable staged file path/reference
requestSchemaVersion: 1
state: RETRY_WAIT
~~~

Khi adapter/API mới thay worker input names hoặc encoding, cần **migrate hoặc đọc tương thích cả input version cũ**. Nếu chỉ đổi key `assetPath` thành `fileUrl` và coi field cũ absent, worker R2 có thể âm thầm bỏ pending upload.

### 13.6. Token và session cần chính sách migration riêng

Nâng auth SDK không nên:

- Chép refresh token từ Keychain/Keystore sang plaintext preferences.
- Mất owner/tenant rồi dùng token tài khoản active khác cho pending operation cũ.
- Không revoke session cũ mà tạo hai tokens stores kéo dài.
- Đọc logout state sai sau backup/restore.

Nếu token storage schema thay, đặt migration/reauth policy: **không cần duy trì mọi phiên bằng mọi giá**, nhưng app phải thông báo cần đăng nhập lại và giữ pending dữ liệu theo đúng security/data retention policy.

### 13.7. File nguồn ảnh khác decoded image cache

Một image library upgrade có thể thay cache keys hoặc vị trí disk cache; việc mất thumbnail cache thường có thể **tải/decode lại**. Nhưng file ảnh **gốc** đang chờ upload không được đặt duy nhất trong vùng cache có thể bị OS/SDK xóa. Test dọn cache sau upgrade **không** xóa outbox original và không làm rò ảnh tenant A cho B.

### 13.8. Test 4 đường nâng dữ liệu

| Lộ trình | Mục đích | Expected |
| --- | --- | --- |
| Fresh install R2 | R2 tạo dữ liệu mới | Schema 5 tạo chuẩn |
| R1 data → R2 install | Nâng DB thật | INSP-204, operation/file/owner còn |
| R1 offline → R2 offline → online | Khôi phục sau update | Retry đúng API/ID, không mất file |
| R1 account A → R2 account B login | Ngăn rò cross-account | Không apply A pending/callback vào B |

**Bài test thứ hai/thứ ba** không thể thay bằng fresh install test. Nếu người dùng đã có nhiều version lịch sử, cần test **từng phiên bản database được hỗ trợ nâng trực tiếp** hoặc đường migration chain từ chúng.

## 14. Chiến lược adapter và migration theo nhiều giai đoạn

### 14.1. Anti-corruption layer cô lập library-specific APIs

Thay vì để mọi ViewModel biết tên SDK method, định nghĩa:

~~~text
UI -> Feature Service -> App-defined Interface
                       |
                       +-> Adapter V1 (legacy vendor SDK)
                       +-> Adapter V2 (new vendor SDK)
                                      |
                                      +-> Network/database/platform API
~~~

Interface nên mô tả **ngữ nghĩa nghiệp vụ**: load record với session snapshot, submit operation idempotent, observe statuses. Không bọc mọi vendor API một-một rồi vẫn phụ thuộc vào SDK types ở UI; như vậy facade chỉ đổi tên.

### 14.2. Kotlin adapter interface

~~~kotlin
data class InspectionRecord(
    val id: String,
    val tenantId: String,
    val revision: Long,
    val state: String
)

data class SessionScope(
    val accountId: String,
    val tenantId: String,
    val generation: Long
)

interface InspectionApi {
    suspend fun load(
        recordId: String,
        session: SessionScope
    ): InspectionRecord

    suspend fun submit(
        operationId: String,
        record: InspectionRecord,
        session: SessionScope
    ): SubmitResult
}
~~~

`SubmitResult` là application-defined sealed type cần mô tả sau, không có sẵn trong Kotlin. Để production-safe, session scope thường còn có auth provider phù hợp, không đưa raw token vào DTO/log; backend vẫn phải validate permissions. Interface đủ hẹp để fake test V1/V2 adapters nhưng không giả adapter có thể sửa mọi thay đổi server.

### 14.3. Mapping lỗi: giữ nghĩa từ v1 sang v2

~~~kotlin
sealed interface SubmitResult {
    data class Acknowledged(
        val serverRevision: Long
    ) : SubmitResult

    data object AuthRequired : SubmitResult
    data object Forbidden : SubmitResult
    data class Conflict(
        val latestServerRevision: Long
    ) : SubmitResult
    data class Retryable(
        val retryAfterMillis: Long? = null
    ) : SubmitResult
}
~~~

Đây là **ví dụ Kotlin với cú pháp `data object`**, cần compiler/language version hỗ trợ; nếu project cũ chưa hỗ trợ, dùng object/class tương đương theo toolchain thực. Mapping từ SDK errors vào app-level statuses phải có unit tests; một lỗi 403 không được biến thành Retryable, và timeout sau server commit không được biến thành “đã thất bại chắc chắn”.

### 14.4. Feature flag song song không phải dual-run tác vụ ghi

Có thể test cả V1/V2 adapters bằng **read-only requests** trên synthetic staging để so output. Nhưng **không** mặc định gửi **hai write operations** đồng thời lên production để “so kết quả”: có thể tạo side effects và vi phạm idempotency/authorization. Nếu shadow traffic cần, phải có backend isolation, non-mutating contract, approval và privacy controls.

### 14.5. Chọn điểm cutover

~~~mermaid
flowchart LR
    A["V1 active"] --> B["V2 adapter behind flag"]
    B --> C["Contract tests and synthetic shadow reads"]
    C --> D["V2 limited rollout"]
    D --> E["Measure errors / data integrity / adoption"]
    E --> F["V2 default with v1 fallback if safe"]
    F --> G["Remove V1 after support window"]
~~~

Fallback chỉ hữu ích khi **an toàn và tương thích dữ liệu**. Nếu V1 có lỗ hổng authorization hoặc backend đã thay state contract, bật lại V1 có thể nguy hiểm; khi đó **stop feature hoặc roll-forward fix** tốt hơn. Không giữ v1 route vô thời hạn chỉ vì có flag.

### 14.6. Adapter test nên so semantics, không so serialized bytes

Ví dụ V1 trả `revision=7`, V2 trả `revision=7` nhưng thêm metadata; adapter outputs có thể tương đương về business meaning dù JSON khác. Ngược lại V2 trả `status="sent"` trước khi server commit, dù JSON parse được, là **semantic regression**.

Contract assertion phải bao gồm authentication/authorization, revision consistency, idempotency, cancellation và offline state—not just structural JSON equality.

### 14.7. Tiêu chí xóa adapter cũ

Không xóa V1 chỉ vì R2 đang build:

- Không còn supported app versions cần v1 (theo policy/telemetry).
- Backend migration/compatibility tests đạt.
- Dữ liệu pending từ old app format đã xử lý được.
- Release monitors không thấy usage bất ngờ hoặc có fallback policy rõ.
- Security/product owners phê duyệt bỏ path.
- Đã lên lịch xóa code, dependencies, flags và telemetry đã hết vai trò.

Thay đổi nhỏ, có giới hạn đời sống thường an toàn hơn để hai SDK chạy song song mãi mà không có owner.

## 15. Security, supply-chain, license và privacy trong đợt nâng

### 15.1. Dependency update là thay đổi trust boundary

Một package mới có thể:

- Chạy code trong **build process** qua Gradle plugin, CocoaPods script phase hoặc SwiftPM plugin.
- Đưa thêm permissions/Android manifest entries/entitlements.
- Đổi cách lưu token, TLS trust, cookie/session.
- Thu thêm analytics events, crash breadcrumbs, device identifiers.
- Kéo native binary/framework hoặc transitive dependency với provenance khác.
- Đổi chính sách/license/data retention hoặc tải resource ở runtime.

Do đó code review **không** chỉ nhìn diff của app source; cần kiểm **script/build phases, resolved graph, manifests, privacy manifests và binary outputs**. Một package “đang là dependency phổ biến” không phải bằng chứng code mới an toàn.

### 15.2. Chuỗi kiểm đối với advisory

**SCA (Software Composition Analysis)** dùng inventory/resolved graph và dữ liệu advisory/license để phát hiện thành phần phần mềm có khả năng gặp rủi ro. SCA khác **SBOM**: SBOM mô tả **có những thành phần nào**, còn một SCA workflow gắn chúng với **vulnerability/advisory, license và policy evaluation**. Một công cụ có thể thực hiện cả hai chức năng, nhưng **scan result không chứng minh exploit path reachable hoặc không reachable** nếu chưa phân tích phiên bản đóng trong artifact, luồng code và điều kiện sử dụng. Đối với build plugins/scripts, cần xem cả **nguy cơ khi build**, không chỉ libraries chạy trên thiết bị. Kết quả triage phải ghi owner, affected variants, chính sách và deadline.

~~~text
advisory_id: ADV-EXAMPLE-01 (synthetic, NOT real CVE)
component: NET-S1
affected_versions: example range
fixed_version: NET-S2 (to verify with vendor)
present_in_release: yes/no/unknown
reachable_code_path: evaluated by owner
exploit_preconditions: documented
business_data_at_risk: documented
proposed_action: upgrade / remove / verified mitigation
proof: build artifact + tests + advisory reference
residual_risk: owner, review date and release gate
~~~

Nếu advisory là **critical reachable** trên feature đang dùng, nâng ưu tiên cao; nhưng app không được phát hành một bản fix security làm mất dữ liệu offline hoặc mở thêm TLS trust-all. Cần test đặc thù của advisory **và** regression tính năng.

### 15.3. Package registry và dependency confusion

Khi dự án dùng public/private registries, cần kiểm:

- Package coordinates/namespace đúng vendor.
- Repository order/mirrors/proxy/credentials theo chính sách.
- Checksum/signature hoặc verification metadata khi hỗ trợ.
- Không dùng version ranges không kiểm soát trên release.
- Không log registry token/private source code trong CI.
- Transitive dependencies mới có được owner và security triage không.

Không tải mọi public package tên giống internal package rồi tin phiên bản cao hơn là đúng nguồn. Dependency confusion có thể xảy ra khi tên/registry resolution bị cấu hình không an toàn; lock/verification/provenance giúp kiểm soát nhưng cần chính sách repository và access.

### 15.4. License và nghĩa vụ phân phối

Nâng package có thể làm license/notice thay đổi; kiểm:

1. License thực của bản package được đóng gói.
2. Direct và transitive notices/attributions khi chính sách yêu cầu.
3. SDK có điều khoản usage, telemetry hoặc phân phối binary mới không.
4. Khi chuyển từ CocoaPods sang SwiftPM, resource license/notice còn nằm đúng artifact không.
5. Sản phẩm công khai có đáp ứng nghĩa vụ phân phối mã nguồn/notice nếu package license áp dụng không.

Không chỉ kết luận từ chuỗi license tên trong một scanner; nếu điều khoản không rõ, nhờ bộ phận phụ trách pháp lý/license review. Bài không thay tư vấn pháp lý.

### 15.5. Privacy thay đổi dù app UI không đổi

Một SDK analytics/ads/crash/reporting mới có thể thêm dữ liệu thu thập, domain upload, device identifiers hoặc retention. Kiểm:

- Android Play Data safety và permissions/SDK metadata phù hợp.
- iOS privacy manifests/App Store privacy declarations theo version/capability.
- Consent/opt-in/opt-out khi chính sách/pháp luật yêu cầu.
- Logs/signed URLs/EXIF/notes có bị gửi tới SDK không.
- App Extensions có copy SDK và thu data riêng không.
- Toggle disable SDK có thật sự **ngừng khởi tạo và ngừng gửi data** khi cần không.

Không đưa một SDK mới vào release chỉ vì dependency update bot cho PR xanh; **privacy review** có thể là gate bắt buộc.

### 15.6. Signing và artifact provenance

Version lock không đủ nếu artifact khác nguồn. Mỗi release cần nối:

~~~text
source commit / protected branch
Gradle wrapper + AGP + JDK + Kotlin versions
Xcode / Swift toolchain versions
resolved dependency graph + lock/resolved files
dependency integrity verification metadata
CI runner/build settings / signing identity
APK/AAB/IPA hash, build ID, distribution track
backend deployment version and API compatibility mode
~~~

Không ghi raw signing keys, repository tokens hay private credentials vào release report. Bản **được người dùng cài** mới là thứ cần xác minh; một build debug giống source không đảm bảo manifest/entitlements/trust config giống release.

### 15.7. Security là điều kiện release, không chỉ một số CVEs

Ví dụ **D-06 Auth SDK** nâng version, test A login → logout → B login phải xác minh token owner, cache scope, backend tenant authorization. Nếu app không còn CVE nhưng callback A vẫn hiện dữ liệu trong B, **release không đạt**.

Ngược lại, một advisory ở tính năng không đóng gói/reachable có thể được triage theo evidence và policy, không mặc định buộc nhóm nâng mọi package rồi tăng rủi ro hệ thống không cần thiết.

## 16. CI matrix: build xanh mới chỉ là điểm khởi đầu

### 16.1. Các chiều cần chọn theo rủi ro

| Trục | Những điểm thử gợi ý | Lý do |
| --- | --- | --- |
| Mobile version | R1 baseline, R2 candidate | Forward/backward compatibility |
| Backend | v1, dual v1+v2, v2 | Chuyển giao API |
| Install state | Fresh R2, upgrade R1→R2 | DB/data migrations |
| Network | Online, offline, loss-ACK, 503 | Outbox integrity |
| Android | Min supported API/target API, low-memory device | OS policy/runtime |
| iOS | Min supported OS/current supported OS, device | Swift/Foundation/Keychain/background |
| Account | A alone, A→B, wrong-tenant access | Authorization/cache |
| Build | Debug, release-like signed/minified | R8/entitlements/trust |
| Data | Schema 4 sample, large pending queue, corrupted fixture | Migration performance/recovery |

**Full Cartesian product** có thể rất lớn. Chọn **pairwise/risk-weighted** phủ các tương tác quan trọng rồi chạy E2E bắt buộc cho đường dữ liệu nhạy cảm, không chỉ chọn cặp ngẫu nhiên mà bỏ A→B offline upgrade.

### 16.2. Pyramid kiểm thử khi nâng

~~~mermaid
flowchart TB
    DEP["Dependency / toolchain inventory"] --> COMP["Resolution + compile + lint"]
    COMP --> UNIT["Unit adapter / parsing / error semantics"]
    UNIT --> MIG["DB migration + backward compatibility tests"]
    MIG --> API["Consumer-driven contracts + real sandbox API"]
    API --> DEV["Android / iOS device workflows"]
    DEV --> PERF["Performance / security / privacy"]
    PERF --> RC["Signed release candidate and rollout gate"]
~~~

Pipeline tốt phân biệt:

- **Fast PR:** resolution/compile/lint/unit/serialization/security scans.
- **Nightly/candidate:** full graph inspection, DB/API integration, UI/device matrix.
- **Release candidate:** signed artifact, R1+R2 compatibility, privacy/permissions/security, performance, rollback rehearsal.
- **Post-release:** crash/sync/upgrade funnel telemetry, regressions và user feedback.

### 16.3. Smoke test không được chỉ mở màn hình đầu

Một **release-like smoke** tối thiểu cần:

1. Cold launch và session restoration.
2. Đăng nhập/refresh/logout và đổi tài khoản.
3. Đọc list/detail theo đúng role.
4. Mở ảnh và kiểm quyền camera/media.
5. Ghi draft offline, kill process, relaunch và thấy draft.
6. Bật mạng, worker sync và nhận canonical ACK.
7. Deep link/notification action không bypass authorization.
8. Kiểm một thiết bị min supported OS và một thiết bị newest supported OS.

Không xem `assembleRelease` hoặc `xcodebuild archive` là smoke test ứng dụng đang chạy.

### 16.4. Test contract cho lỗi và dữ liệu v1/v2

Mỗi API adapter cần test:

| Input server | Expected client |
| --- | --- |
| JSON v1 thiếu field mới | R2 đọc được với fallback rõ |
| JSON v2 có field mới | R1 không crash nếu thuộc compatibility contract |
| Unknown enum | Không giả chuyển thành thành công |
| 401 | Refresh/reauth đúng; không loop |
| 403 | Forbidden; không retry mù |
| 409 | Reconcile revision; không overwrite |
| 429 | Bounded backoff/Retry-After nếu contract cung cấp |
| 503 | Retryable theo policy với jitter |
| Timeout after commit | Unknown → retry stable operation ID |
| Cross-tenant record ID | Backend deny và không data leak |

Không tạo mock trả 200 cho mọi request rồi tuyên bố API v2 tương thích. Consumer contract test có ích khi backend thực thi đúng contract và có integration suite kiểm side effects.

### 16.5. CI gating nên theo severity

Một số gate bắt buộc:

- Build/dependency resolution/locks/verification **PASS**.
- Affected regression tests **PASS**.
- Schema migration từ R1 và previous supported versions **PASS**.
- Auth/tenant negative API tests **PASS**.
- R1+backend dual và R2+backend dual **PASS**.
- No critical security/privacy findings chưa được xử lý theo policy.
- Signed RC config/permissions/entitlements **PASS**.
- Rollout/monitor/mitigation plan được review.

Nếu 98% tests PASS nhưng migration làm mất pending draft, **NO GO**. Một tỷ lệ trung bình che lỗi critical không nên override gate.

### 16.6. Test doubles và fake clock không đủ cho mọi thuộc tính

Fake tests có thể chứng minh **adapter mapping/guard generation/state transition**. Nhưng không chứng minh OS scheduler, binary linking trên device, Keychain/Keystore, API authz hay file protection. Với những thuộc tính đó cần platform/backend tests; nếu môi trường thiếu, ghi **BLOCKED/NOT_TESTED**, không gán PASS.

### 16.7. Build reproducibility không đồng nghĩa bitwise identical trên mọi máy

Artifact bitwise identity có thể bị ảnh hưởng bởi signing, timestamps, tools và nondeterministic build steps. Mục tiêu quan trọng là **provenance/repeatable resolution** và khả năng giải thích khác biệt. Nếu tổ chức yêu cầu reproducible builds ở mức bitwise, cần quy trình riêng để chuẩn hóa artifacts, toolchains và compare outputs; một file lock không bảo đảm điều đó.

## 17. Quan sát regressions và phân loại root cause sau nâng

### 17.1. Không chữa mọi lỗi bằng downgrade

| Triệu chứng | Câu hỏi đầu tiên | Dấu hiệu cần thu |
| --- | --- | --- |
| Compiler error | API signature hay compiler-plugin mismatch? | Build log, changed callsite, version matrix |
| Dependency conflict | Chọn version nào, vì sao? | Resolved graph/dependencyInsight/SwiftPM resolution |
| Crash lúc startup | Binary/linkage/shrinker/migration? | Crash trace + signed RC + schema state |
| Auth 401 tăng | SDK token storage/refresh/redirect changed? | Sanitized auth events, server audit |
| Sync 409/duplicate | Contract/revision/idempotency changed? | Outbox operation ID + server ledger |
| Disk/memory tăng | New cache default/format/telemetry? | Profile cold/warm, cache paths |
| ANR/jank | Main-thread work/decoder/network changed? | CPU/frame trace, device conditions |
| iOS main-actor warning | New compiler isolation rule? | Typechecker diagnostic, concurrency ownership |
| Background tasks không chạy | OS policy/scheduling/permissions? | Device traces, persisted work state |
| R1 clients lỗi sau backend deploy | Breaking API v1 path? | Backend contract/old-client integration |

### 17.2. Bisect theo cluster và artifact

Khi R2 gặp regression:

1. Có **R1 baseline** tái hiện tốt trên cùng device/backend không?
2. R2 với chỉ toolchain change có lỗi không?
3. R2 với chỉ network SDK/adapter change có lỗi không?
4. Lỗi có xuất hiện trong debug nhưng không release hoặc ngược lại?
5. Backend đang ở mode nào (v1/dual/v2)?
6. Dữ liệu là fresh schema5 hay upgraded schema4?

Thay đúng **một biến lớn mỗi lần** giúp cô lập nguyên nhân. Không gộp results từ hai thiết bị khác CPU/OS rồi quy mọi khác biệt cho dependency.

### 17.3. Baseline metrics và công thức

Một số chỉ số:

\[
\operatorname{SyncSuccessRate}
=\frac{\text{eligible operations with canonical ACK}}
{\text{eligible operations attempted}}\times100\%.
\]

\[
\operatorname{UpgradeCrashRate}
=\frac{\text{upgrade sessions with crash}}
{\text{observed upgrade sessions}}\times100\%.
\]

Với dữ liệu thiếu, delayed telemetry hoặc privacy sampling, cần **chú thích denominator và khoảng thời gian**; không coi crash-free sessions đo từ SDK mới tương đương SDK cũ nếu cách thu dữ liệu thay đổi.

### 17.4. Regression thresholds phải được chốt trước

Trong một bài tập minh họa, tổ chức có thể định:

| Metric | Baseline synthetic R1 | Ngưỡng gate giả định R2 |
| --- | ---: | --- |
| Sync canonical ACK rate | 99,2% | Không thấp hơn 98,8% trong cùng test conditions |
| Crash-free upgrade sessions | 99,7% | Ít nhất 99,5% với sample đáng tin |
| Cold-start p95 | 1.800 ms | Không cao hơn 2.100 ms theo device matrix |
| Image list dropped frames | 4% | Không cao hơn 6% cùng scroll script |
| Cross-account data leakage | 0 trong tests | **0, stop-ship nếu tái hiện** |
| Pending upload lost during migration | 0 trong tests | **0, stop-ship nếu tái hiện** |

Đây là **mục tiêu giả định**, không phải kết quả đo hay SLA chung cho ngành. Thực tế chọn ngưỡng theo baseline/product/SLO và statistical confidence; không viết PASS nếu chưa chạy đo.

### 17.5. Khi metrics xấu nhưng tests vẫn xanh

Một dependency networking mới có thể thay default connection pool khiến **p95 API latency** tăng trong mạng yếu; unit tests vẫn PASS. Image loader mới có cache eviction khác khiến re-download nhiều ảnh, memory spike; rendering test chỉ assert đúng ảnh. Vì vậy kết hợp **performance profiling/canary telemetry** và business metrics sau nâng.

### 17.6. Privacy của release telemetry

Nâng monitoring SDK có thể làm thay data fields/identifiers; không log raw tokens, notes, EXIF GPS hoặc signed URLs để debug phiên bản. Dùng opaque operation/request IDs, route templates, error categories, app/backend version, device class và timestamps khi có căn cứ privacy. Dashboard phải phân biệt R1/R2 và backend mode để tìm regression.

## 18. Staged rollout, rollback, roll-forward và compatibility window

### 18.1. Không có một nút hoàn tác mobile toàn diện

Sau khi người dùng cài R2, việc dừng rollout trong store chủ yếu **ngăn người dùng mới nhận R2**; nó không tự quay những máy đã nâng về R1. Việc downgrade có thể bị hạn chế bởi signing/OS và **schema 5 có thể không mở được bằng R1 schema 4**.

Do đó cần chuẩn bị từ trước:

- Server-side feature flags/kill switches nếu có.
- Backend giữ API v1+v2 trong compatibility window.
- Roll-forward hotfix R3 thay vì giả có thể downgrade mọi người.
- DB migration forward-safe, không tự xóa dữ liệu khi đọc schema mới.
- Monitoring theo version cohort và nhóm OS/thiết bị.
- Reauthentication/repair flow an toàn nếu auth SDK mới fail.

### 18.2. Rollout theo vòng nhỏ

~~~text
R2 candidate on staging
  -> internal device tests / QA accounts
  -> limited production cohort (only after gates)
  -> monitor crash / auth / sync / DB migration
  -> expand cohort when evidence supports
  -> broad release
~~~

Các tỷ lệ cụ thể (ví dụ 1%, 5%, 25%, 100%) là quyết định sản phẩm/console hiện hành, không bắt buộc và không được coi đã xảy ra. Khi dùng store staged rollout, kiểm cơ chế của từng nền tảng/version, thời gian review và khả năng pause rollout.

### 18.3. Compatibility window và phiên bản client còn sống

Backend có thể giữ:

~~~text
api-v1:
  served to supported R1 clients
  security patches maintained

api-v2:
  served to R2 clients
  new optional fields / protocol improvements

shared authorization:
  object/tenant/role policy enforced on BOTH

shared operation ledger:
  idempotent results bound to principal and payload
~~~

Không giữ v1 **có lỗi security không sửa** chỉ vì backwards compatibility. Khi v1 phải bị tắt sớm, cần kế hoạch xử lý clients cũ/offline queue và thông tin người dùng phù hợp, đồng thời không phát tán dữ liệu.

### 18.4. Feature flag giúp gì, không giúp gì?

Flag có thể giúp disable **một feature/new API adapter** trước khi toàn bộ users cập nhật. Nhưng không khôi phục local DB schema 4, không thay hoàn toàn một native library đã được linked vào binary và không sửa backend authorization bypass. Test flag **on/off** và khi device offline; không giả remote flag mới có thể luôn tải đúng lúc.

### 18.5. Khi nào nên revert dependency upgrade PR?

Trước khi RC phát hành: revert code/lockfiles/build config có thể là lựa chọn nhanh nếu chưa có migration/data side effects. Sau khi R2 đã cài:

- Kiểm dữ liệu đã migrate chưa.
- Server compatibility của old/new clients còn không.
- Thay dependency về version cũ có đọc token/schema mới không.
- Phân phối downgrade có thực sự khả thi không.
- Có thể **roll-forward bằng RC/hotfix mới** để giữ dữ liệu không.

Một rollback plan tốt có **quyết định theo trạng thái**, không chỉ “git revert”.

### 18.6. Trạng thái release decision

| Gate | Kết luận gợi ý |
| --- | --- |
| Build hoặc app release artifact invalid | NO GO |
| Critical offline migration mất dữ liệu | NO GO |
| API R1 client bị backend dual phá | NO GO cho backend cutover theo policy |
| Cross-tenant auth/privacy fail | NO GO |
| Dependency advisory critical reachable chưa fix/mitigate | NO GO hoặc security escalation theo policy |
| Minor visual regression có fallback và owner | Có thể CONDITIONAL theo policy sau review |
| Regression trong canary | Pause rollout, investigate, rollback/roll-forward |
| No test evidence cho mandatory case | BLOCKED, không tự PASS |

Không có một điểm tổng “85/100” có thể thay thế mandatory stop-ship gates. **Tính toàn vẹn dữ liệu và phân quyền** thường quan trọng hơn một thay đổi minor UI chậm.

## 19. Hai mươi bốn phản mẫu khi nâng dependency và API

### 19.1. “Cập nhật mọi package lên latest”

**Sai:** toolchains và runtime dependencies có compatibility constraints khác nhau. **Sửa:** inventory, kiểm matrix vendor, nâng theo nhóm bắt buộc đồng bộ và có tests giữa các bước.

### 19.2. “Version catalog đồng nghĩa lock”

**Sai:** alias không khóa transitive resolution. **Sửa:** dependency locking/resolved files và review graph của release variants.

### 19.3. “Version số lớn nhất luôn an toàn”

**Sai:** có thể nâng minSdk/deployment target, đổi API hoặc thêm permissions. **Sửa:** đọc release notes, migration guide, support matrix và artifact metadata.

### 19.4. “SemVer patch không cần test”

**Sai:** runtime bugs, defaults hoặc vendor noncompliance vẫn có. **Sửa:** ít nhất compile/unit/smoke theo risk, regression khi feature quan trọng.

### 19.5. “Chỉ chạy debug build”

**Sai:** release shrinker, signing, network trust, manifest/entitlements khác. **Sửa:** inspect và chạy signed release-like artifact.

### 19.6. “Nâng compileSdk là đã đáp ứng targetSdk policy”

**Sai:** hai thuộc tính khác mục đích. **Sửa:** xem behavior targetSdk, permissions và deadline phát hành từ nguồn chính thức.

### 19.7. “AGP mới sẽ tự phù hợp mọi Kotlin/KSP/Compose”

**Sai:** plugin/compiler compatibility có ràng buộc riêng. **Sửa:** kiểm đúng version matrix trước khi resolve/build.

### 19.8. “Gradle force version nào cũng được nếu build xanh”

**Sai:** có thể tạo binary/runtime mismatch. **Sửa:** phân tích graph và constraints, test release runtime.

### 19.9. “Chỉ nâng dependency trực tiếp”

**Sai:** transitive CVE/native SDK vẫn có trong artifact. **Sửa:** SBOM/resolved graph và source provenance.

### 19.10. “Pod install giống pod update”

**Sai:** hai hoạt động khác nhau với version resolution/lock. **Sửa:** dùng lệnh có chủ đích, review Podfile.lock.

### 19.11. “Chuyển CocoaPods sang SwiftPM cùng lúc mọi thứ”

**Sai:** thêm một biến lớn về linker/resources/targets. **Sửa:** migration project riêng hoặc phases có so artifact/tests.

### 19.12. “Xcode mới nghĩa Swift language mode tự chuyển”

**Sai:** compiler SDK và language mode/settings khác nhau. **Sửa:** inspect build settings/targets và strict concurrency diagnostics.

### 19.13. “Vượt warning concurrency bằng unchecked Sendable”

**Sai:** có thể che data race/ownership bug. **Sửa:** actor isolation, immutable DTOs, adapter tests.

### 19.14. “Async API tự hủy network khi Task cancel”

**Sai:** cancellation có thể chỉ là cancellation của consumer. **Sửa:** kiểm SDK contract, test resource/task cleanup.

### 19.15. “API mới parse JSON được thì tương thích”

**Sai:** semantics revision, status, idempotency có thể khác. **Sửa:** consumer contract và backend side-effect tests.

### 19.16. “App R2 ra store thì server xóa v1 ngay”

**Sai:** R1 còn nhiều máy/offline. **Sửa:** compatibility window, adoption data và retirement policy.

### 19.17. “Ẩn nút thay server authorization”

**Sai:** client version/feature flag không là trust boundary. **Sửa:** kiểm object/tenant/role ở backend v1 và v2.

### 19.18. “Room library version bằng database schema version”

**Sai:** hai loại version độc lập. **Sửa:** migration schema có fixture version cũ và tests.

### 19.19. “Bật destructive migration để tránh crash”

**Sai:** có thể xóa draft/outbox/ảnh chờ upload. **Sửa:** migration an toàn hoặc explicit recovery theo data policy.

### 19.20. “Fresh install PASS là upgrade PASS”

**Sai:** chưa đọc data/schema cũ. **Sửa:** R1→R2 on-device migration, offline/restart/reauth tests.

### 19.21. “Rollback app là git revert”

**Sai:** client R2 đã cài, schema/API có thể không downgrade. **Sửa:** hotfix/roll-forward/server compat và thử state recovery.

### 19.22. “Canary giảm crashes thì mọi thứ ổn”

**Sai:** sync success/privacy/authz có thể regress khi crash thấp. **Sửa:** business/security metrics theo cohort.

### 19.23. “SDK mới không đổi UI nên privacy không đổi”

**Sai:** network telemetry/permissions/cookies/data collection có thể khác. **Sửa:** inspect SDK/manifest/privacy declarations.

### 19.24. “Tất cả warnings suppressed là upgrade xong”

**Sai:** che API deprecations và coverage gaps. **Sửa:** migration debt có owner/deadline/test, chỉ suppress có justification.

## 20. Ma trận 64 ca kiểm thử cho một đợt nâng dependency/API

### 20.1. Đọc đúng phạm vi của test

Bộ `UPG-01` tới `UPG-64` được chia theo inventory, Android, iOS, backend, offline, security/privacy và release. Mỗi ca phải có:

- **Input và phiên bản:** mobile build ID/hash, backend mode, OS/device, schema, dependencies.
- **Expected:** điều kiện có thể kiểm, không chỉ “không crash”.
- **Observed:** kết quả thật từ tool/test và evidence refs.
- **Owner:** nhóm chịu trách nhiệm nếu FAIL/BLOCKED.
- **Cleanup:** chỉ xóa dữ liệu synthetic/test-owned, không làm mất draft/outbox người dùng.

Không yêu cầu 64 ca cùng chạy trong một PR; chọn bắt buộc theo risk và chạy **release suite** đủ coverage trước ship. Không tự gắn PASS cho ca chưa thực hiện.

| ID | Đầu vào/thao tác | Oracle/bằng chứng cần có | Tầng |
| --- | --- | --- | --- |
| UPG-01 | Inventory tất cả direct deps R1 | Coordinates, owner, feature consumers đầy đủ | Architecture |
| UPG-02 | Export resolved transitive graph R1 | Release variant graph lưu baseline | Gradle/SwiftPM |
| UPG-03 | So version requirements R1/R2 | Intentional ranges/versions, không dynamic drift ngoài policy | Build config |
| UPG-04 | Update lock/resolved file có chủ đích | Diff chỉ phiên bản dự kiến, có reviewer | Supply chain |
| UPG-05 | Dependency artifact integrity verification | Checksums/signatures/provenance theo policy | CI/security |
| UPG-06 | Generate/review SBOM R2 | Direct/transitive + artifact mapping + license | CI/security |
| UPG-07 | Triage advisory D-04/D-06 | Reachability, affected version, owner, mitigation | Security |
| UPG-08 | License/privacy SDK delta | New notices/permissions/SDK data collection reviewed | Legal/privacy |
| UPG-09 | Android Gradle wrapper/AGP compatibility | CI build dùng JDK/Gradle/AGP trong supported matrix | Android build |
| UPG-10 | Kotlin/KSP/compiler-plugin combination | Generated code builds, không compiler mismatch | Android build |
| UPG-11 | Compose/UI toolkit migration | Recomposition/state/cancellation tests PASS | Android UI |
| UPG-12 | Release dependencyInsight cho conflict | Selected versions/constraints giải thích được | Android build |
| UPG-13 | Android compileSdk vs targetSdk review | Không nhầm hai mục đích; behavior delta documented | Android OS |
| UPG-14 | Minimum Android OS support | Không vô tình drop devices ngoài product decision | Android compatibility |
| UPG-15 | Android merged manifest sau nâng SDK | Permissions/exported/background config đúng | Android release |
| UPG-16 | Android release shrinker/R8 | Không crash reflection/serialization/linkage | Android device |
| UPG-17 | Image SDK đổi request/cancellation | Không ảnh stale row/recycle; cache scope đúng | Android UI |
| UPG-18 | WorkManager persisted task trước update | R2 đọc input cũ và resume/paused theo policy | Android background |
| UPG-19 | Schema4→5 Room migration | Owner/op ID/file preserved, nullable new field | Android DB |
| UPG-20 | Missing migration path | Test phát hiện lỗi có controlled recovery, không xóa dữ liệu | Android DB |
| UPG-21 | Android backup/restore + Keystore | Không lộ/mất token sai policy, reauth an toàn | Android security |
| UPG-22 | Android target SDK permission denied | Camera/photo/notification UX đúng trên OS mục tiêu | Android device |
| UPG-23 | SwiftPM Package.resolved R1/R2 | Pin revisions/transitives khớp RC target | iOS build |
| UPG-24 | Xcode/Swift tools version change | Build và archive dùng đúng compiler/settings | iOS build |
| UPG-25 | Swift language/strict concurrency checks | State isolation/reentrancy tests PASS, không blanket suppress | iOS concurrency |
| UPG-26 | CocoaPods→SwiftPM nếu có | Không duplicate symbols/missing resources/framework | iOS build |
| UPG-27 | XCFramework release arch/slices | Device/simulator và distribution target smoke | iOS binary |
| UPG-28 | iOS min deployment target change | App/extension targets supported, user impact reviewed | iOS compatibility |
| UPG-29 | iOS entitlements/privacy manifest delta | Capability/data declarations đúng signed candidate | iOS privacy |
| UPG-30 | Swift callback→async adapter | Completion/errors/cancel/late result semantics đúng | iOS integration |
| UPG-31 | Keychain/token migration SDK mới | Session owner/reauth/lock behavior đúng | iOS security |
| UPG-32 | iOS local schema/model migration | Old store opens, notes/outbox/file refs preserved | iOS DB |
| UPG-33 | iOS background URLSession khi nâng | File source/credential handling và callbacks đúng | iOS background |
| UPG-34 | iOS multi-scene/account switch | Không stale result/owner leak giữa scenes | iOS UI |
| UPG-35 | R1 + backend v1 baseline | Existing client contract works | API baseline |
| UPG-36 | R1 + backend dual v1/v2 | R1 vẫn đọc/ghi theo quyền, không parse fail | API backward |
| UPG-37 | R2 + backend dual v1/v2 | R2 dùng v2/fallback đúng semantics | API forward |
| UPG-38 | R2 + backend v2 planned mode | New feature, canonical response and errors correct | API contract |
| UPG-39 | Unknown optional JSON fields | Parser behavior đúng compatibility policy | Serialization |
| UPG-40 | Missing/null/new enum values | App có fallback/error rõ, không false success | Serialization |
| UPG-41 | HTTP 401/403 after auth SDK upgrade | Reauth/forbidden handling giữ nguyên | API identity |
| UPG-42 | HTTP 409 revision conflict | Không overwrite dữ liệu mới hoặc skip reconcile | API data |
| UPG-43 | HTTP 429/503/timeout | Bounded retry/backoff/unknown result đúng | API resilience |
| UPG-44 | Tenant B đọc INSP-204/A | Backend deny/not-found, không data A | API security |
| UPG-45 | Reviewer/inspector role changes | Action-level authorization đúng ở cả API versions | API security |
| UPG-46 | API v1 sunset telemetry | Adoption/compatibility gap được đo và review | Operations |
| UPG-47 | R1 schema4 + pending OP-UPLOAD-204-1 | R2 migration không đổi op ID/owner/file | Offline migration |
| UPG-48 | Offline upgrade, process kill/relaunch | Draft+outbox restored; no lost pending operation | Offline lifecycle |
| UPG-49 | Backend commit rồi lost ACK | Retry same ID, one side effect, canonical ACK | Offline/API |
| UPG-50 | Account A→B sau update | Không B token gửi A upload/hiện A cache | Privacy/auth |
| UPG-51 | File nguồn ảnh trong durable staging | Còn tới ACK, cache trim không xóa nhầm | Data integrity |
| UPG-52 | Migration chạy với malformed/old DB fixture | Controlled failure/repair; không silent destructive reset | Data safety |
| UPG-53 | Fresh install R2 | Schema5/init success, không chỉ dựa upgrade fixture | Data |
| UPG-54 | Downgrade attempt trên upgraded DB | Không tự hứa R1 đọc schema5; có safe policy | Recovery |
| UPG-55 | New SDK telemetry/PII fields | Privacy/consent/log redaction đúng | Privacy |
| UPG-56 | Network trust config R2 release | Không trust-all/debug CA/signed URL leak | Security |
| UPG-57 | New dependency CVE/approval | No unmitigated reachable critical issue theo policy | Security |
| UPG-58 | CI reproducibility check | Wrapper/resolved graph/runner metadata truy vết | Supply chain |
| UPG-59 | Signed APK/AAB và IPA inspection | Merged config/entitlements/provenance đúng | Release |
| UPG-60 | Device cold start R1 vs R2 | Compare same conditions, p95 within agreed target | Performance |
| UPG-61 | Image/list scroll R1 vs R2 | Memory/frame metrics, no identity/reuse regression | Performance |
| UPG-62 | Limited rollout/canary R2 | Crash/auth/sync/upgrade funnel monitored per cohort | Operations |
| UPG-63 | Kill switch/fallback/roll-forward drill | App old/new/backend API compatibility respected | Recovery |
| UPG-64 | Final upgrade release gate | Mandatory tests PASS, owners approve risks, plan documented | Governance |

### 20.2. Negative test rất đáng đầu tư

Một số tests **cố ý gửi sai** để chứng minh hệ thống không phụ thuộc vào may mắn:

~~~text
Tenant B requests INSP-204 owned by A -> deny.
R1 client parses v2 optional field -> safe according to v1 contract.
App R2 loses network after server commit -> same op ID, no duplicate.
App upgrades while A has pending file -> file remains readable.
App R2 receives stale A result after B login -> ignore/discard safely.
Backend v1 deprecated but R1 still active -> supported compatibility path.
DB migration fails on corrupt fixture -> user data not silently wiped.
KSP/compiler plugin mismatch -> CI fails before shipping.
~~~

Các yêu cầu trên cần **sandbox được cấp phép** và dữ liệu synthetic; không thử authorization bằng cách lấy biên bản người dùng thật ngoài phạm vi.

### 20.3. Phân biệt trạng thái test

| Trạng thái | Ý nghĩa | Release handling |
| --- | --- | --- |
| PASS | Đã chạy đúng build/config, expected đúng | Chỉ trong scope test |
| FAIL | Vi phạm expected | Fix/retest; stop-ship nếu mandatory |
| BLOCKED | Không đủ device/backend/fixture | Không tính PASS; owner quyết định |
| NOT_RUN | Chưa chạy | Không tính PASS |
| N/A | Bề mặt không áp dụng, có justification | Không tính vào denominator hợp lệ |
| ACCEPTED_EXCEPTION | Có residual risk được phê duyệt | Không tự đổi test FAIL thành PASS |

Nếu **63/64 PASS, UPG-47 FAIL do xóa outbox**, kết luận đúng vẫn là **NO GO** cho R2, không phải “98,4% nên triển khai”.

### 20.4. Một test có thể chứng minh đến đâu?

| Assertion | Unit/mock đủ? | Cần bổ sung |
| --- | --- | --- |
| Error map 403→Forbidden | Có | API integration confirm server behavior |
| Session generation guard | Có với delayed fake | Device/login/logout state integration |
| Version parser ignores optional field | Có | Contract tests của backend dual |
| Room schema4→5 giữ outbox | Không từ fresh DB | Migration test với DB schema4 thật |
| WorkManager task sống sau app update | Không bằng fake worker | Device/reinstall-over-app test |
| SwiftPM resolved graph reproducible | Không từ unit app | CI/Package.resolved/runner audit |
| R8 release không xóa reflection class | Không từ debug build | Release-like artifact/device |
| Keychain khi device locked | Không chỉ simulator mock | Device OS test |
| Store staged rollout giảm sự cố | Không chỉ test logic | Canary telemetry thực với quyền/đủ mẫu |

### 20.5. Không lấy snapshots từ nhiều RC trộn thành một PASS

`UPG-19` có thể PASS trên `mobile-R2-rc1` trong khi `UPG-44` chỉ chạy trên backend staging mode khác. Security gate cần nêu **build/backend/config nào** tương ứng với từng result. Khi thay dependency lockfile hoặc backend deployment sau test, chọn **những bài kiểm bị ảnh hưởng cần chạy lại**, không sao chép kết luận sang release candidate mới.

### 20.6. Các metric đo chỉ có nghĩa khi denominator rõ

Ví dụ `UPG-62`: crash-free upgrade sessions của R2 chỉ có ý nghĩa với **mẫu users đã nâng R1→R2**, khoảng thời gian và device mix rõ. Nếu chỉ nhìn fresh installs R2, không có bằng chứng migration an toàn. Tương tự sync success rate cần phân biệt eligible operations, pending offline, 401/403 và các attempts retries.

## 21. Tình huống nghiệm thu: FieldInspection Mobile R1 → R2

### 21.1. Mục tiêu và dữ kiện cụ thể

Một đội chuẩn bị phát hành `mobile-R2-rc1`, nâng Android/Swift toolchains và vài SDK, đồng thời chuyển ứng dụng sang endpoint `api-v2`. Bản R1 đã được người dùng cài, có dữ liệu ngoại tuyến. Phải chứng minh **nâng không làm mất dữ liệu và backend tiếp tục hỗ trợ R1 trong compatibility window**.

| Đầu vào | Giá trị synthetic | Quy tắc áp dụng |
| --- | --- | --- |
| Test run | `run-upgrade-042` | Chỉ synthetic fixtures |
| Mobile R1 | `mobile-R1`, DB schema 4 | Baseline đã phát hành giả định |
| Mobile R2 candidate | `mobile-R2-rc1`, DB schema 5 | Chưa có hash/build thật |
| Android | `AGP-A→AGP-B`; `Kotlin-K1→Kotlin-K2` | Labels, không phải version thật |
| iOS | `Xcode-X→Xcode-Y`; `Swift-S1→Swift-S2` | Labels, phải xác minh vendor compatibility |
| Backend | `api-v1 + api-v2` | Mode dual trong thời gian chuyển tiếp |
| Tenant A | `TENANT-NORTH` | Owner record A |
| User A | `INSPECTOR-A` | Có quyền INSP-204 |
| Tenant B | `TENANT-SOUTH` | Không có quyền INSP-204 |
| User B | `INSPECTOR-B` | Negative tenant-switch test |
| Record | `INSP-204`, revision 7, `DRAFT` | Có trên R1 local DB |
| Image | `ASSET-204`, app-owned staging file | Không được xóa cùng cache |
| Upload op | `OP-UPLOAD-204-1`, `PENDING` | Stable key qua migration/retry |
| Offline dataset | **120 biên bản, 40 có ảnh pending** | Fixture synthetic, không cộng với bài độc lập |
| Clock giả | `2026-12-15T09:00:00Z` | Dùng cho test sequence, không là scheduler SLA |
| Rollout gate | Offline data loss = **0 trong test**, cross-tenant leak = **0** | Mandatory stop-ship |

**Tất cả outcomes trong case là dữ liệu giả định phục vụ diễn tập**. Không có Gradle/Xcode/backend test nào thực sự chạy khi viết bài. Những labels RC/CI version không chứng minh binary có tồn tại hoặc đã được ký.

### 21.2. Tám rủi ro cần review

| ID | Thay đổi giả định | Rủi ro cụ thể | Owner |
| --- | --- | --- | --- |
| D-01 | Android AGP/Kotlin/KSP cluster | Release build/codegen/ABI fail | Android platform |
| D-02 | Android image loader 1→2 | Ảnh A stale sau B login, memory regression | Android UI |
| D-03 | Room runtime/compiler + schema4→5 | Xóa 40 pending photos/outbox khi migrate | Data/mobile |
| D-04 | Swift network package old→new async | 403 bị coi Retryable, callback lỗi/cancel sai | iOS/network |
| D-05 | iOS persistence stack/model migration | Store cũ không mở, file refs mất | iOS data |
| D-06 | Auth SDK nâng cả hai | Token A/B bị trộn, redirect/refresh lỗi | Identity |
| D-07 | Analytics SDK upgrade | Thu thập/truyền PII thêm ngoài privacy policy | Privacy |
| D-08 | API v2 và dual backend | R1 parse fail; lost ACK duplicate; cross-tenant data | Backend/API |

Mức rủi ro phải phản ánh **ảnh hưởng đối với app và dữ liệu**, không chỉ mức major của package. D-03/D-08 đáng kiểm sớm dù không cần thiết tạo compile errors.

### 21.3. Ma trận compatibility bắt buộc

| Client | Backend | Dữ liệu/điều kiện | Expected |
| --- | --- | --- | --- |
| R1 | v1 | Online baseline | CRUD/sync đúng quyền |
| R1 | dual v1/v2 | Online và pending v1 | Không bị xóa field/status phụ thuộc |
| R2 | dual v1/v2 | Fresh install schema5 | Đọc v2, xử lý errors đúng |
| R2 | dual v1/v2 | Upgrade DB schema4→5 | Draft/outbox/files còn; sync đúng |
| R2 | v2 | Sau cutover được phê duyệt | Canonical response/idempotency đúng |
| R1 offline | dual khi online trở lại | Operation chưa ACK | Retry theo v1 vẫn được hỗ trợ |
| R2 A→B | dual | Account switch và late callback | Không rò dữ liệu A |

**Nếu R1 + backend dual FAIL, không nên triển khai backend dual ra production** trước khi sửa; R2 build PASS không khắc phục clients đang cài R1.

### 21.4. Timeline thử nghiệm được điều khiển

| Giờ UTC giả | Sự kiện | Expected state |
| --- | --- | --- |
| **09:00:00** | Cài R1 với 120 synthetic records, 40 ảnh pending | Schema4, owner và op IDs tồn tại |
| **09:01:00** | Tắt mạng, A thêm INSP-204 rev7/ASSET-204 | Outbox A pending |
| **09:02:00** | Cài R2 đè lên R1 khi offline | Schema5 migration, không reset dữ liệu |
| **09:02:20** | Kill/relaunch process | 120 records/40 file refs đúng fixture |
| **09:03:00** | Mở detail/scroll và chờ worker | Không crash, background pending đúng |
| **09:04:00** | Mạng online, backend dual nhận operation A | Server check A/tenant/ledger |
| **09:04:10** | Backend commit rồi ACK response bị mất trong test | Client giữ unknown/pending, không false success |
| **09:04:40** | Retry cùng operation ID | Một effect/ACK canonical |
| **09:05:00** | A logout, B login, A request cũ trả chậm | B không thấy A data/cache/callback |
| **09:06:00** | Chạy smoke R1 với backend dual | V1 compatibility vẫn được đảm bảo |

Mốc giờ chỉ là **synthetic test script**, không phải lời hứa WorkManager/BGTaskScheduler sẽ chạy chính xác mỗi giây. E2E trên thiết bị thực dùng **eventually observed condition** với timeout hợp lý và lưu actual timing.

### 21.5. Bảo toàn tính toàn vẹn của 40 pending assets

Trước và sau migration, so:

~~~text
Before R2:
  records = 120
  pending_assets = 40
  pending_operation_ids = 40 unique IDs
  owner partitions = A / tenant NORTH per fixture
  staged original files = 40 readable synthetic files

Immediately after R2 migration, still offline:
  records = 120
  pending_assets = 40
  pending_operation_ids = same 40 IDs
  file refs resolve to the same original bytes
  no new server attempts yet

After server ACK for eligible operations:
  state transitions are recorded durably
  cleanup follows ACK/retention policy
  exactly-once effects are checked at server ledger
~~~

Nếu test data có 40 files mà 39 file refs đúng, **không được làm tròn thành 97,5% PASS**. Với outbox pending, mất một file có thể là mất dữ liệu người dùng. Nếu policy cho phép người dùng tự phục hồi một số loại attachment, phải ghi expected recovery rõ trước khi test, không thay gate sau khi thấy lỗi.

### 21.6. So version-specific API calls

~~~text
R1:
  GET /v1/inspections/INSP-204
  returns revision=7 and status=DRAFT

R2:
  GET /v2/inspections/INSP-204
  returns same business state + optional syncPolicy

Both:
  inspect tenant scope on every request
  forbidden for INSPECTOR-B
  handle 401, 403, 409, 429, 503 correctly
  keep stable OP-UPLOAD-204-1 across timeout/retry
~~~

Các path chỉ là **ví dụ API**, không phải endpoint có thật. Khi backend đã commit nhưng ACK mất, R2 không được đổi operation ID và tạo một bản ghi khác; server phải có **contract idempotency và auth binding** hỗ trợ đúng semantics.

### 21.7. Rủi ro định lượng minh họa

Nhóm chọn thang **Likelihood × Impact** 1–5 như một **thang nội bộ bài tập**, không phải CVSS:

\[
R = L\cdot I,\quad L,I \in \{1,2,3,4,5\}.
\]

| Risk | L trước | I trước | R trước | Rủi ro sau control phải kiểm |
| --- | ---: | ---: | ---: | --- |
| D-01 build chain | 3 | 3 | 9 | Compiler/RC artifacts tests PASS |
| D-02 stale image | 3 | 4 | 12 | A→B cache/late callback negative tests |
| D-03 offline data loss | 4 | 5 | 20 | Upgrade schema4→5, 40 pending files preserved |
| D-04 error mapping | 3 | 4 | 12 | 401/403/409/503/timeout adapter tests |
| D-05 iOS store migration | 3 | 5 | 15 | Old store fixture upgraded without data loss |
| D-06 auth SDK | 4 | 5 | 20 | Session/refresh/tenant isolation tests |
| D-07 privacy SDK | 3 | 4 | 12 | SDK data disclosures and release config |
| D-08 API compat/replay | 4 | 5 | 20 | R1/R2 matrix, ledger and backend auth |

**Không hạ điểm chỉ vì sửa code đã merge**. Chỉ sau khi control thực sự được implement và **verified trên RC/backend được chọn**, risk owner mới có cơ sở giảm likelihood. Impact của mất dữ liệu hàng loạt vẫn có thể là 5 nếu sự cố tái xuất hiện.

### 21.8. Ví dụ trạng thái ban đầu: NO GO

Giả sử `mobile-R2-rc1`:

1. Build Android/iOS đều thành công.
2. Fresh-install smoke PASS.
3. Nhưng `UPG-47` **FAIL**: migration làm mất một số pending file references.
4. `UPG-36` **BLOCKED**: chưa có sandbox backend dual để thử R1.

Đây là **NO GO**, không phụ thuộc việc release build xanh. Cần sửa migration, kiểm lại fixtures và đưa backend dual vào test đủ scope; không xem BLOCKED là PASS hoặc ship rồi “theo dõi”.

### 21.9. Chuyển sang RC2 chỉ khi bằng chứng thay đổi

Giả sử nhóm tạo `mobile-R2-rc2` và backend `api-dual-test-2`, **giả định**:

- Schema4→5 migration giữ nguyên 120 records/40 pending sources.
- R1 trên backend dual vẫn đọc/ghi đúng.
- R2 đọc v2 và error mapping đúng.
- A→B account switch không lộ cache/callback.
- Lost ACK replay không tạo duplicate.
- Privacy/permissions/signing đều PASS.
- Staged rollout monitoring và rollback/roll-forward runbook được chuẩn bị.

Những kết quả này **chỉ là điều kiện giả định của case**, không phải test đã chạy. Với release thực, cần test report gắn commit, dependency lock/resolved versions, signed artifacts và backend deployment đã kiểm.

### 21.10. Mười sáu tiêu chí nghiệm thu

| ID | Tiêu chí | Bằng chứng phải có |
| --- | --- | --- |
| REL-01 | Inventory và owner đầy đủ | D-01..D-08, direct/transitive/toolchain/backend |
| REL-02 | Dependency graph bị khóa/được xác minh | Gradle release graph, SwiftPM pins, integrity/SBOM |
| REL-03 | Toolchain target version tương thích | AGP/Gradle/JDK/Kotlin/KSP và Xcode/Swift verified |
| REL-04 | Android release-like build hoạt động | Manifest/shrinker/permissions/device smoke |
| REL-05 | iOS distribution build hoạt động | Entitlements/framework/Keychain/device smoke |
| REL-06 | Old client R1 còn chạy với backend dual | Contract/integration tests R1+dual |
| REL-07 | R2 chạy đúng với backend dual | R2+dual canonical response/error semantics |
| REL-08 | API authorization/tenant isolation đúng | A/B negative cases ở v1+v2 |
| REL-09 | Schema4→5 không mất dữ liệu | 120 records, 40 pending original files/ops còn |
| REL-10 | Offline retry sau upgrade không ghi trùng | Same operation ID, backend ledger one effect |
| REL-11 | Account/session/token không bị trộn | A→B, refresh/logout/late callbacks |
| REL-12 | iOS old store và Android persisted tasks sống | Device upgrade tests, not only fresh install |
| REL-13 | Security/license/privacy review đã xong | No unmitigated policy violations, SDK declarations |
| REL-14 | Performance/quality không regress quá ngưỡng | p95 startup, image scroll, sync metrics by device |
| REL-15 | Artifact provenance và release gate đúng | Signed R2 RC, resolved dependencies, backend snapshot |
| REL-16 | Rollout/recovery/compat window có owner | Staged deployment, monitoring, flag, R1 support |

### 21.11. Quyết định diễn tập

- **RC1: NO GO** vì UPG-47 FAIL và UPG-36 BLOCKED.
- **RC2: CONDITIONAL GO (mô phỏng)** nếu và chỉ nếu cả 16 tiêu chí có evidence PASS/approved đúng policy, không còn mandatory blockers, rollout có giới hạn và recovery đã được test.
- **GO cho phạm vi rộng hơn** chỉ sau giai đoạn theo dõi với dữ liệu thực đủ tin cậy, không tự động vì canary 5 phút không crash.

Một approved conditional rollout có thể bị dừng nếu xuất hiện **mất pending records, cross-account leak, crash spikes hoặc API v1 clients lỗi hàng loạt**. Phải có người phụ trách nhận tín hiệu và quyết định.

### 21.12. Bản ghi release decision mẫu

~~~yaml
release_id: fieldinspection-mobile-R2-rc2
status: CONDITIONAL_GO_EXAMPLE_ONLY
builds:
  android: "synthetic-signed-rc2"
  ios: "synthetic-signed-rc2"
backend_mode: "api-v1+api-v2"
required_tests: "UPG-01..UPG-64 as applicable"
acceptance_criteria: "REL-01..REL-16"
offline_fixture:
  records_before: 120
  pending_assets_before: 40
  expected_records_after_migration: 120
  expected_pending_assets_before_ack: 40
known_risks:
  - "API v1 client sunset is deferred"
  - "Background timing subject to OS scheduling"
release_constraints:
  - "Keep backend v1 compatibility window"
  - "Pause rollout on data-integrity or cross-tenant issues"
  - "Monitor by mobile version and OS cohort"
decision_owner: "authorized-release-manager"
security_review: "required"
evidence_refs: "must be replaced with real test artifacts"
~~~

**Chú thích:** một file YAML mô phỏng không phải approval thật. Với hệ thống thực, phải có người đủ quyền, chữ ký/decision history và bản test evidence **khớp đúng artifact**.

## 22. Bài tập độc lập: nâng StockCount Mobile từ schema 6 lên 7

### 22.1. Đề bài

**StockCount Mobile** là ứng dụng kiểm kê kho trên Android/iOS, có ảnh sản phẩm, offline counting, upload phiếu kiểm kê và vai trò `AUDITOR/SUPERVISOR`. Nhóm muốn nâng networking SDK và database library, chuyển compiler/toolchain lên phiên bản được vendor hỗ trợ, đồng thời bật một API kiểm kê mới.

**Đây là bài tập độc lập** với case FieldInspection ở mục 21. **Không cộng** 75 phiếu/18 ảnh ở đây với 120 biên bản/40 ảnh của case chính; không dùng operation ID/tenant của bài kia trong báo cáo StockCount.

### 22.2. Dữ liệu synthetic được giao

| Thuộc tính | Giá trị | Phạm vi |
| --- | --- | --- |
| Run | `run-stockupgrade-280` | Namespace riêng |
| App baseline | `stock-R3`, DB schema **6** | Bản cũ đã cài |
| App candidate | `stock-R4-rc1`, DB schema **7** | Bản thử, chưa ship |
| Android toolchain | `A-OLD → A-NEW` | Tên synthetic; tra compatibility thật |
| iOS toolchain | `X-OLD → X-NEW` | Tên synthetic |
| Android networking library | `NET-A1 → NET-A2` | Đổi error type |
| iOS networking package | `NET-S1 → NET-S2` | Callback→async, concurrency |
| Local DB libraries | `DB-A1→DB-A2`, `DB-S1→DB-S2` | Schema/storage paths phải test |
| Analytics plugin | `TELEMETRY-1→TELEMETRY-2` | Privacy review bắt buộc |
| Backend | `inventory-v2 + inventory-v3` | Dual support window |
| Tenant C | `DEPOT-WEST` | Có dữ liệu CNT-780 |
| Account C | `AUDITOR-C` | Role AUDITOR |
| Tenant D | `DEPOT-EAST` | Account D không có quyền với C |
| Account D | `AUDITOR-D` | Negative test |
| Record | `CNT-780`, revision 3, `OPEN` | Offline fixture |
| Upload operation | `OP-COUNT-780-1` | Stable ID across retry |
| Dataset | **75 phiếu**, **18 ảnh pending** | Tất cả synthetic |
| Network sequence | OFFLINE → ONLINE → 503 → ACK | Điều khiển trong test |
| Test clock | `2026-12-16T14:00:00Z` | Không là SLA của OS |

Các nhãn SDK không phải tọa độ có thể tải. Trong bài giải, tự xây một bảng “compatibility evidence required”, **không tự điền các version thật mà không có tài liệu được phép tra cứu**.

### 22.3. Nhiệm vụ 1 — phân rã dependency và API impact

1. Phân loại **toolchain, direct runtime libraries, transitive, compiler plugin, OS SDK, backend và schema** trong dữ kiện.
2. Lập dependency inventory tối thiểu 8 dòng với owner, baseline, target, risk, required tests.
3. Vẽ graph hai nền tảng và ghi những cạnh bắt buộc phải tương thích theo vendor matrices.
4. Xác định vì sao tăng Android compileSdk khác targetSdk/minSdk.
5. Liệt kê Gradle lock/resolution evidence cần kiểm trên `releaseRuntimeClasspath`.
6. Chỉ ra nơi `Package.resolved`/SwiftPM resolution có thể nằm trong Xcode workspace; cần review gì trước khi merge?
7. Nếu iOS project còn CocoaPods, phân tích giữ nguyên quản lý gói vs chuyển SwiftPM trong đợt này.
8. Liệt kê ít nhất ba thay đổi runtime có thể xảy ra ngay cả khi source compile.
9. Kiểm license, privacy/data collection và SDK telemetry mới trước khi phê duyệt.
10. Nêu rollback constraints khi database đã lên schema 7.

### 22.4. Nhiệm vụ 2 — thiết kế migration và version contract

R3 schema 6 có:

~~~text
count_record:
  count_id
  tenant_id
  owner_account
  revision
  state

outbox:
  operation_id
  count_id
  owner_account
  tenant_id
  staged_asset_path
  sync_state
~~~

R4 schema 7 cần thêm:

- `last_attempt_at_epoch_ms`: nullable timestamp cho outbox.
- `remote_revision_token`: optional string cho record khi backend v3 cung cấp.

Thực hiện:

1. Viết migration **không destructive** (SQL Room hoặc iOS persistence tương đương) có checks dữ liệu cũ.
2. Nêu cách lưu lại/copy fixture database schema 6 trước khi upgrade app.
3. Đặt các asserts về **75 phiếu và 18 pending file refs** ngay sau migration khi vẫn offline.
4. Kiểm 18 operation IDs không đổi; `OP-COUNT-780-1` vẫn thuộc `AUDITOR-C/DEPOT-WEST`.
5. Thử app process death/relaunch với schema 7, bảo đảm pending work không mất.
6. Thử HTTP 503 rồi ACK, retry giữ operation ID và đúng owner.
7. Thử backend đã commit nhưng ACK bị mất; xác minh một effect trên ledger.
8. Thử D login khi C worker còn pending; không lấy D token để gửi C.
9. Thiết kế compatibility matrix `R3 × v2`, `R3 × dual`, `R4 × dual`, `R4 × v3`.
10. Chỉ ra điều kiện nào mới được tắt backend inventory-v2.

### 22.5. Nhiệm vụ 3 — xử lý thay đổi networking API

Giả sử thư viện cũ báo:

~~~text
NETWORK_OLD:
  callback(result: Success | NetworkError)
  NetworkError codes:
    UNAUTHORIZED, FORBIDDEN, CONFLICT,
    RATE_LIMITED, SERVICE_UNAVAILABLE, TIMEOUT
~~~

Thư viện mới:

~~~text
NETWORK_NEW:
  async request() throws typed Error
  error cases differ from old names
  request cancellation semantics must be checked
~~~

Yêu cầu:

1. Thiết kế một **app-defined error mapping** với `AuthRequired/Forbidden/Conflict/Retryable/UnknownRemoteResult`.
2. Viết ít nhất 6 unit tests cho mapping cũ và mới.
3. Kiểm cancellation và callback đến muộn sau account switch.
4. Không gom 403 và 503 thành một retry behavior.
5. Khi timeout xảy ra sau server commit, không tạo operation ID mới.
6. Ghi rõ adapter có thể thay bao nhiêu callsites mà không lan vendor types vào UI.

### 22.6. Nhiệm vụ 4 — kiểm thử và rollout

Lập ít nhất **20 ca test** theo các nhóm:

- Toolchain/build resolution (Android + iOS).
- Binary release/package signing/resources.
- Backend v2/v3 compatibility.
- Old database migration và fresh install.
- Offline/worker/operation ledger.
- Account/tenant/role authorization.
- Performance/regression (startup, image scroll, sync).
- Privacy/telemetry SDK.

Mỗi test có **fixture, expected/observed, owner và evidence ref**. Thiết kế một **release gate có tối thiểu 12 bắt buộc**; có điều kiện pause canary/roll-forward/hotfix.

### 22.7. Timeline synthetic để tự kiểm

| Giờ UTC giả | Thao tác | Expected |
| --- | --- | --- |
| **14:00:00** | Seed R3 với 75 phiếu/18 ảnh pending | DB schema 6 |
| **14:00:30** | A/C tạo CNT-780 rev3, lưu OP-COUNT-780-1 khi offline | Outbox C/WEST pending |
| **14:01:00** | Cài R4-rc1 đè lên R3 offline | Schema 7, 75/18 không đổi |
| **14:01:30** | Kill/relaunch app | Pending originals còn |
| **14:02:00** | Network ONLINE, backend dual | Auth correct owner, submit one op |
| **14:02:10** | Server 503 hoặc commit-lost-ACK theo từng subtest | Unknown/retry giữ ID |
| **14:02:40** | Retry/receive canonical ACK | Một effect, cleanup theo policy |
| **14:03:00** | C logout, D login | Không D UI/cache/outbox nhận C result |
| **14:04:00** | Dùng stock-R3 với backend dual | Client cũ không bị phá |

**Mốc giờ là test script**, không cam kết công việc nền được OS thực thi đúng thời gian. Với E2E thật cần controlled server events/timeout condition và collect timestamps thực tế.

### 22.8. Tự đối chiếu các điều kiện bắt buộc

Một lời giải đạt:

| Chủ đề | Expected invariant |
| --- | --- |
| Old data upgrade | 75 phiếu và 18 pending file refs được bảo toàn **trước ACK** |
| DB schema | 6→7 có migration; new nullable fields không phá rows cũ |
| Identity | OP-COUNT-780-1 giữ owner C/DEPOT-WEST |
| Client compatibility | R3 dùng được backend dual, không chỉ R4 |
| Retry | 503/unknown result không đổi stable operation ID |
| Authorization | AUDITOR-D không đọc/sửa data C qua API/cache |
| Swift async adapter | Cancellation/typed error semantics được test |
| Toolchain | AGP/Kotlin/KSP và Xcode/Swift phải theo vendor matrix |
| Dependency graph | Direct+transitive resolution/lock/provenance reviewed |
| Data privacy | TELEMETRY-2 collection/consent/disclosures được audit |
| Recovery | Không giả có thể downgrade R4 schema7 về R3 schema6 |
| Release | NO GO nếu mất pending data/cross-tenant violation/mandatory tests blocked |

### 22.9. Tình huống đánh giá quyết định

Giả sử R4-rc1 compile và fresh install PASS nhưng có 3 kết quả giả:

- Test migration schema6→7 **FAIL**, chỉ còn 17/18 staged assets.
- Backend dual compatibility với R3 **PASS**.
- Privacy review cho TELEMETRY-2 **BLOCKED** vì chưa có tài liệu SDK.

**Đáp án:** **NO GO** vì mất một pending asset và privacy gate bị chặn. Không lấy tỷ lệ 17/18 ~94,4% hoặc build success để hợp thức phát hành. Sửa migration/file lifecycle và hoàn tất privacy review trước khi xét lại.

Nếu các issues được sửa và đúng tests PASS trên R4-rc2, có thể đề xuất **CONDITIONAL GO** với rollout giới hạn và monitoring, **chỉ sau khi risk/release owners phê duyệt thật**. Không công bố “đã phát hành an toàn” dựa trên một tình huống giả định.

### 22.10. Câu hỏi tự kiểm tra

1. Dependency trực tiếp và bắc cầu khác nhau thế nào?
2. Version catalog khác dependency locking ở điều gì?
3. Một SBOM có chứng minh tất cả gói an toàn không?
4. Tại sao package manager migration cần test app extension/resource?
5. AGP, Gradle, JDK, Kotlin và KSP phải kiểm theo quan hệ nào?
6. Nâng compileSdk có đồng nghĩa targetSdk thay đổi không?
7. Bản iOS package nâng minimum deployment target gây hậu quả gì?
8. Một deprecation warning có phải runtime crash không?
9. Cách phát hiện lỗi API parse được nhưng status semantics thay đổi?
10. Tại sao R3 vẫn cần backend v2 sau R4 rollout?
11. Ảnh pending có được lưu trong evictable image cache không?
12. Tại sao fresh install R4 không đủ chứng minh migration?
13. Khi chuyển callback sang async, nên kiểm những gì về cancellation và actor?
14. Vì sao `@unchecked Sendable` không phải fix mặc định?
15. Khi nào feature flag không giúp rollback?
16. App store pause rollout có đưa thiết bị đã nâng về bản cũ không?
17. R4 schema 7 có thể được R3 schema 6 đọc không, và phải chứng minh bằng gì?
18. Lỗi 401/403/409/503 cần mapping thành trạng thái nào?
19. Nếu backend commit nhưng ACK bị mất, làm thế nào không duplicate?
20. Thêm analytics SDK có thể thay privacy declarations thế nào?
21. Có thể bỏ test blocked khi 95% các tests khác PASS không?
22. Nếu resolved graph đúng mà release binary sai signing, có được ship không?
23. Khi nào một security advisory cần nâng gấp, và vẫn phải test gì?
24. Khi nào đủ dữ liệu để xóa API legacy?

## 23. Runbook chẩn đoán và khôi phục khi nâng dependency/API thất bại

### 23.1. Bắt đầu từ hiện tượng, không từ giả thuyết “library mới bị lỗi”

Các vấn đề thường xuất hiện ở nhiều giai đoạn; dùng bảng sau:

| Hiện tượng | Giả thuyết ưu tiên | Bằng chứng cần thu |
| --- | --- | --- |
| Gradle sync fail | Wrapper/AGP/JDK/plugin/repository mismatch | Toolchain versions + Gradle diagnostic |
| Kotlin compile fail | API rename, compiler/plugin version mismatch | Error location + migration guide + graph |
| KSP/code generation fail | Kotlin/KSP incompatible, schema processor change | Compiler versions, generated source |
| Xcode package resolve fail | SwiftPM conflicting requirements/credentials/registry | Package.resolved + package constraints |
| iOS archive fail | Deployment target, XCFramework slice, signing/resource | Archive logs, target settings, symbols |
| Android debug pass, release crash | R8/minify/reflection/manifest/ABI | Signed/minified artifact and crash |
| iOS simulator pass, device fails | Architecture/signing/Keychain/OS policy | Device OS/build/entitlements |
| App crash khi mở DB cũ | Thiếu/incorrect schema migration | DB schema version, migration trace |
| Pending upload biến mất | Destructive migration/cache cleanup/file path change | Outbox rows, durable files pre/post |
| 401/403 tăng đột biến | Auth SDK storage, refresh, backend policy | Sanitized session/API audit |
| UI có ảnh sai account | Image cache key/session lifecycle changed | Delayed callback test + scoped cache |
| API R1 clients lỗi sau server deploy | Backend phá v1 contract | R1+dual contract tests, backend logs |
| Timeout/retry tạo duplicate | Changed idempotency/error mapping | Stable op ID + backend ledger |
| Thời gian khởi động tăng | New SDK initialization/caches/allocations | Startup profile by device/version |
| Privacy declaration bị từ chối | SDK data/permission changes | Signed artifact + vendor/privacy inventory |

Một lỗi có thể có nhiều nguyên nhân, nhưng test có **baseline, bản đích và điểm thay đổi rõ** giúp loại trừ giả thuyết. Không gọi `clean project/reinstall/delete app data` là giải pháp nếu nó làm mất đúng dữ liệu đang cần giữ khi nâng.

### 23.2. Runbook A — lỗi Gradle/AGP/Kotlin resolution

1. Ghi **build commit, JDK dùng chạy Gradle, Gradle wrapper, AGP và Kotlin/KSP versions**.
2. Chạy resolution/build diagnostics trong project thật bằng toolchain phù hợp (không lẫn shell của Android và macOS).
3. So release classpath với baseline; dùng dependencyInsight để tìm dependency bị chọn ngoài chủ đích.
4. Kiểm chính thức compatibility của AGP–Gradle–JDK, Kotlin–KSP và compiler plugins.
5. Tách lỗi **plugin resolve** khỏi source API errors và R8 runtime.
6. Sửa version constraint/toolchain hoặc code migration **có scope**, cập nhật locks và review graph.
7. Build release variant, chạy relevant tests và kiểm artifact.

Ví dụ các lệnh mang tính tham khảo:

~~~bash
# Android project examples; they are NOT run by this lesson.
./gradlew --version
./gradlew :app:dependencies --configuration releaseRuntimeClasspath
./gradlew :app:dependencyInsight \
  --dependency androidx.core \
  --configuration releaseRuntimeClasspath
./gradlew :app:assembleRelease
~~~

Chúng có thể cần đổi task/variant/module names; `releaseRuntimeClasspath` không tồn tại nguyên tên nếu dự án có flavors/cấu hình đặc thù. Không tự động chạy `--write-locks` trên mọi config trong bước chẩn đoán rồi commit toàn bộ drift.

### 23.3. Runbook B — lỗi SwiftPM/CocoaPods/Xcode

1. Ghi selected Xcode version, toolchain, workspace/scheme và deployment targets.
2. So `Package.resolved`/`Podfile.lock` với baseline; xem versions/transitives bị thay.
3. Kiểm package graph, binary XCFramework targets và minimum OS của app/extensions.
4. Phân loại `module not found`, `ambiguous symbols`, `Sendable` diagnostics, signing errors và resources missing.
5. Kiểm migration APIs/Swift language/actor isolation theo vendor docs, không blanket suppress concurrency warnings.
6. Archive release-like IPA đúng signing config; test trên thiết bị mục tiêu.
7. Ghi incident root cause, update pins/resolved files và regression tests.

Các lệnh tham khảo cần chạy trên môi trường macOS có Xcode/project thật:

~~~bash
xcodebuild -version
xcodebuild -resolvePackageDependencies \
  -workspace StockCount.xcworkspace \
  -scheme StockCount
xcodebuild -showBuildSettings \
  -workspace StockCount.xcworkspace \
  -scheme StockCount
~~~

`StockCount.xcworkspace`/`StockCount` là tên minh họa. Đừng làm sạch toàn bộ `DerivedData` như một phương thức “giải quyết tận gốc” khi package resolution vẫn đang chọn version sai; clean build có thể dùng để **kiểm giả thuyết cache**, không thay graph audit.

### 23.4. Runbook C — ứng dụng không đọc được database sau update

Nếu app chỉ lỗi khi cài đè R1:

1. **Dừng mọi cleanup/destructive fallback** trên test fixture để giữ evidence.
2. Sao lưu/copy test-owned DB/file theo permission/trust policy; không xuất dữ liệu khách.
3. So app DB schema version trước/sau, entity/indices/foreign keys và migration path.
4. Kiểm đúng loại schema history: Room exported schema, Core Data/SwiftData model versions hoặc SQLite migrations.
5. Chạy migration test với store R1 thật **được tổng hợp**, không fresh R2.
6. Kiểm 120 records/40 staged file refs và stable op IDs nếu dùng case chính.
7. Xác minh idempotency/backend state sau reconnect, không chỉ DB mở thành công.
8. Sửa migration/roll-forward hotfix, không yêu cầu users gỡ app cài lại nếu làm mất dữ liệu.

Một log “migration completed” không đủ: phải so **checksum/file content, record count, owner/tenant, revision và pending state**.

### 23.5. Runbook D — backend contract thay đổi làm hỏng app cũ

Nếu R1 clients bắt đầu lỗi sau backend deploy dual:

1. Đối chiếu **backend deployment time** với tăng errors theo client version.
2. Kiểm consumer contract và concrete request/response của **R1 + backend dual**.
3. Tìm changed field, enum, serialization defaults, status codes, pagination hoặc authorization behavior.
4. Nếu có thể, **khôi phục server representation v1** an toàn mà không mở lỗ hổng.
5. Giữ API v2 cho R2 nếu không phá logic; sửa backend adapter/chính sách rollout.
6. Chạy negative API authz/tenant và outbox/idempotency tests cho cả v1/v2.
7. Chỉ tiếp tục rollout khi error metrics/contract tests bình thường.

Đừng yêu cầu mọi user cập nhật app ngay nếu **R1 vẫn nằm trong supported client policy** và backend mới là nguồn break. Một forced update vì security incident cần kịch bản và quyền quyết định riêng.

### 23.6. Runbook E — app được nâng nhưng login/sync thất bại

Kiểm theo thứ tự:

~~~text
1. Can R2 read the expected credential safely?
2. Is account/tenant owner still bound to pending operation?
3. Did auth SDK change redirect URI or token refresh semantics?
4. Does API return 401, 403, 409, 429, 503 or timeout?
5. Did adapter map errors correctly?
6. Is original staged file still readable?
7. Is operation ID stable across retries?
8. Has backend committed and response been lost?
9. Is UI displaying canonical ACK only after persistence?
10. Can account B accidentally observe or process A operation?
~~~

Không “sửa” bằng cách chấp nhận mọi lỗi HTTP như success hoặc chuyển token của B cho worker A. Mục tiêu là **khôi phục đúng owner/permission và consistency**.

### 23.7. Runbook F — canary R2 có regression

1. Xác định **cohort/OS/version/build/backend mode** có lỗi, không suy từ tổng số users.
2. Kiểm crash-free upgrades, migration data loss, sync rate, auth errors, p95 startup và frame metrics.
3. Nếu có **data loss, security bypass, account leak**, dừng rollout/feature theo incident policy.
4. Đánh giá **roll-forward hotfix** hay server-side compat/kill switch; không giả mọi client có thể downgrade.
5. Nếu lỗi không critical, có thể giữ rollout tạm dừng và điều tra, theo product/risk owners.
6. Kiểm các R1 clients còn hoạt động khi backend config được điều chỉnh.
7. Retest source/RC mới, release owners phê duyệt và tiếp tục rollout theo điều kiện.

### 23.8. Bảng quyết định rollback/roll-forward

| Trạng thái thực | Tùy chọn hợp lý | Cảnh báo |
| --- | --- | --- |
| Chưa ship, test RC FAIL | Revert scoped PR, sửa dependency locks | Chưa có dữ liệu user R2 nhưng CI/artifacts cần rebuild |
| Ship một phần, lỗi chỉ new feature | Remote kill switch nếu thiết kế sẵn | Flag có thể không tải lúc offline |
| Ship một phần, API server phá R1 | Fix/restore v1-compatible server behavior | Không hạ authz/security |
| Ship R2 schema5, migration lỗi | Roll-forward hotfix + repair | Downgrade R1 có thể không đọc schema5 |
| Security issue trong old SDK | Upgrade/disable feature và incident process | Không dùng fallback quay về vulnerable path |
| Crash chỉ device/OS cohort | Pause staged rollout, targeted fix | Cohort khác vẫn có thể bị ảnh hưởng chưa quan sát |

### 23.9. Mẫu incident/change note có thể kiểm toán

~~~text
incident_id:
upgrade_id:
source commit / resolved lockfiles:
android APK/AAB or iOS IPA hash:
backend deployment/mode:
affected OS/device/tenant cohort:
symptom and first observed time:
baseline behavior and test fixture:
reproduction steps with synthetic data:
suspected dependency/API/DB change:
evidence references (sanitized):
root cause confirmed?:
data integrity/security impact:
mitigation/rollback/roll-forward selected:
retest evidence:
remaining risk / owner / next review:
decision authority and time:
~~~

Một bug ticket không nên chỉ ghi “update SDK caused issue, fixed by clearing app data”, vì hành động đó có thể **che triệu chứng và xóa dữ liệu**; phải ghi rõ root cause và cách tái kiểm trên thiết bị có dữ liệu R1 thật.

### 23.10. Tổng kết bước xử lý sự cố

Nếu sau nâng xuất hiện lỗi, trước tiên hãy phân loại **build/config**, **API source/binary**, **behavior runtime**, **backend protocol**, **data migration** hay **privacy/security**. Mỗi loại có baseline và oracle khác. Một PR revert có thể giải quyết compile nhưng không đảo ngược schema đã migrate; một backend fix có thể cứu R1 clients mà không sửa R2 offline storage. Chọn hành động sau khi biết **dữ liệu nào phải được bảo toàn và phiên bản nào còn trong cộng đồng người dùng**.

## 24. Checklist nâng cấp có kiểm soát, tài liệu tham khảo và tổng kết

### 24.1. Trước khi thay bất kỳ version nào

- [ ] Có mục đích nâng rõ: advisory, vendor support, platform deadline, feature cần thiết hoặc maintenance.
- [ ] Đã kiểm **baseline build và test R1** trên cùng CI/device/profile được ghi nhận.
- [ ] Dependency inventory có **direct/transitive/build/runtime**, version, feature owner, support status.
- [ ] Ghi đúng **resolved graph, lock/resolved files, repositories và integrity verification**.
- [ ] Đã phân biệt version catalogs, lockfiles, SBOM, checksums và signing provenance.
- [ ] Có release notes/migration docs/compatibility matrix của **đúng vendor**.
- [ ] Có danh sách changed APIs, deprecated APIs, behaviors, default values và deleted methods.
- [ ] Đã phân loại **API signature/binary vs behavior vs OS/target SDK vs backend contract**.
- [ ] Có plan nâng theo **compatibility clusters** và điểm kiểm giữa các nhóm.
- [ ] Xác định nâng có làm giảm số thiết bị hỗ trợ (Android minSdk/iOS deployment target) không.
- [ ] Security/license/privacy status của các dependencies mới đã được review.
- [ ] Phạm vi của old-client support, backend compatibility window và API sunset được thống nhất.
- [ ] Biết bản release đã cài sẽ có data/schema/outbox nào cần giữ, kể cả khi offline.
- [ ] Có người chịu trách nhiệm và release gate/stop-ship conditions từ trước.

### 24.2. Android build và dependency management

- [ ] Gradle wrapper, AGP và JDK runner phù hợp compatibility table của toolchain thực.
- [ ] Kotlin version và KSP/serialization/Compose compiler plugins tương thích với nhau.
- [ ] Gradle version catalog aliases đúng nhưng không được coi là replacement cho lock.
- [ ] Lockfiles được generate/review cho các configurations/variants **thực sự dùng**.
- [ ] Dependency verification/provenance metadata được kiểm khi policy/tooling hỗ trợ.
- [ ] `dependencyInsight` hoặc graph audit giải thích transitive version changes.
- [ ] Không dùng dynamic versions/forces tùy tiện trong artifact phát hành.
- [ ] BOM/platform chỉ đồng bộ đúng nhóm package được hỗ trợ; không giải quyết mọi conflicts.
- [ ] `compileSdk/targetSdk/minSdk` được review **riêng**, có test OS behavior khi cần.
- [ ] Merged manifest/permissions/exported components/FGS/background policy từ **final RC** đã inspect.
- [ ] R8/shrinker/serialization/reflection không crash chỉ ở release variant.
- [ ] Image loader, navigation, state/lifecycle/cancellation, account switch tests PASS.
- [ ] Room library upgrade không bị nhầm với database schema migration.
- [ ] DB schema4→5 và các supported historical migrations được test với **old DB fixtures**.
- [ ] Không dùng destructive migration cho pending outbox/user-owned dữ liệu không tái tạo được.
- [ ] Persisted WorkManager job inputs/worker names có compatibility/recovery strategy.
- [ ] Android Keystore, backup/data extraction và token lifecycle còn đúng sau SDK upgrade.
- [ ] Build, unit, instrumentation và release-like device tests đủ coverage cho thay đổi.

### 24.3. iOS dependency và API migration

- [ ] Xcode/Swift tools/language mode được ghi đúng cho app, tests và extensions.
- [ ] SwiftPM direct/transitive dependencies có resolved pins/requirements được review.
- [ ] `Package.resolved` của đúng workspace/package integration được dùng trong CI.
- [ ] Nếu còn CocoaPods, `Podfile.lock` được quản và không thay cả graph vô ý.
- [ ] Không gộp CocoaPods→SwiftPM với upgrade khác khi không có coverage phù hợp.
- [ ] Không trùng frameworks/symbols hoặc mất bundle resources khi chuyển package manager.
- [ ] XCFramework support device/simulator slices, min OS, signing và resource embedding.
- [ ] Swift API changes/callback→async giữ cancellation, error taxonomy và UI isolation.
- [ ] Không fix strict concurrency warnings bằng `@unchecked Sendable` đại trà.
- [ ] Actor ownership/main-actor UI updates và late callbacks được test.
- [ ] Keychain, Data Protection, auth SDK storage và token rotation không regress.
- [ ] Core Data/SwiftData/SQLite migration mở được old stores, không chỉ tạo fresh store.
- [ ] iOS URLSession/background transfers vẫn có file/credential lifetime đúng.
- [ ] Permissions, Associated Domains, ATS, App Groups, extensions, privacy manifests được review.
- [ ] Distribution signing/entitlements trong IPA đúng với target project.
- [ ] Có device tests trên lowest supported và newer supported OS/architecture.

### 24.4. Backend contract và dữ liệu ngoại tuyến

- [ ] R1 client hoạt động trên backend v1/dual theo chính sách hỗ trợ.
- [ ] R2 hoạt động trên backend dual/v2 và không giả version header là quyền.
- [ ] Additive/removed fields, unknown enums, null/defaults và status semantics được test.
- [ ] Consumer-driven contracts, API integration/tenant authorization và side effects được kiểm.
- [ ] 401/403/409/429/503/timeout giữ đúng mapping và retry policy.
- [ ] API v1 sunset có telemetry adoption/compat window và recovery plan.
- [ ] Local DB upgrade giữ record IDs, owner/account/tenant, revision và outbox statuses.
- [ ] Operation ID bền qua app upgrade, process kill, HTTP timeout và retry.
- [ ] Backend ledger idempotency liên kết đúng operation/owner/tenant/payload semantics.
- [ ] B account không đọc/ghi/submit operation A sau đổi tài khoản.
- [ ] File staged original còn và đọc được tới ACK/retention boundary.
- [ ] Image thumbnail/cache có thể evict nhưng không xóa original pending-upload file.
- [ ] Không hủy pending drafts/outbox bằng `fallbackToDestructiveMigration` hoặc cleanup mặc định.
- [ ] Old app có thể tiếp tục gửi pending operations trong overlap window, không chỉ online reads.
- [ ] Server-side authorization được áp cho **mọi supported API versions**.

### 24.5. Security/privacy, CI và release artifact

- [ ] Advisory direct/transitive/compile/plugin/runtime được triage theo reachability.
- [ ] Không còn usable secrets, test trust stores hoặc insecure debug flags trong final RC.
- [ ] SDK analytics/crash/network changes đã review data collection/retention/consent.
- [ ] Android permissions và iOS entitlements/privacy manifests khớp tính năng thực.
- [ ] License/notice obligations và source provenance của new dependencies được xử lý.
- [ ] CI runners/toolchains và signing identities có provenance đủ để truy vết.
- [ ] Artifact hash và dependency graph được gắn với cùng commit/backend deployment.
- [ ] Không xuất token/raw user data/EXIF GPS/signed media URL trong logs hoặc report.
- [ ] `UPG-01..UPG-64` có status PASS/FAIL/BLOCKED/N/A đúng nghĩa, không tô xanh những ca chưa chạy.
- [ ] Release decision dẫn về `REL-01..REL-16` và các rủi ro có owner.
- [ ] Device OS/targetSdk/min deployment và security/privacy policy đã được check theo **thời điểm phát hành thật**.

### 24.6. Rollout, khôi phục và lifecycle dài hạn

- [ ] Có staged rollout plan và cohort metrics theo app/OS/backend mode.
- [ ] Monitoring có crash-free upgrades, sync ACK rate, auth/403/409 errors, startup/frame p95.
- [ ] Data loss và cross-tenant leak được coi là stop-ship/incident triggers.
- [ ] Backend v1/v2 compatibility window và sunset owner/date được ghi rõ.
- [ ] Feature flags/kill-switches có default offline an toàn và đã được test.
- [ ] Không hứa downgrade binary khi local schema đã tăng mà không có strategy khả thi.
- [ ] Có hotfix/roll-forward plan cho DB/API migration incidents.
- [ ] Có quy trình pause rollout, server-side mitigation và communication khi cần.
- [ ] Sau rollout, theo dõi unsupported/older clients và lên lịch xóa deprecated API **chỉ khi có evidence**.
- [ ] Nhắc lại security/privacy/advisory review nếu dependency versions thay tiếp sau RC.
- [ ] Quyết định GO/CONDITIONAL GO/NO GO có owner/phê duyệt và evidence refs thật.
- [ ] Những risk exceptions còn lại có expiry/trigger/next review, không “tạm thời” vô hạn.

### 24.7. Bảng lựa chọn nhanh

| Câu hỏi | Hành động phù hợp |
| --- | --- |
| Không rõ version nào thật sự được resolve? | Graph audit + lockfile/resolved review |
| Build fail sau AGP/Kotlin upgrade? | Kiểm wrapper/JDK/plugin/compiler compatibility matrix |
| App debug chạy nhưng release crash? | Kiểm R8/shrinker/manifest/native ABI trên signed RC |
| Xcode không resolve package? | Kiểm requirements, Package.resolved, Swift/Xcode/project target |
| Swift code có concurrency warnings? | Thiết kế actor isolation/ownership, không blanket suppress |
| Lỗi API renamed? | Migration guide + adapter + compile/unit tests |
| API parse được nhưng status sai? | Semantic contract + backend state assertions |
| Room/SwiftData app crash khi nâng từ R1? | Old DB fixture + migration, tránh destructive fallback |
| Upload pending mất sau app upgrade? | Outbox/file ownership, rollback/repair plan |
| R1 fail sau backend deploy? | Server v1 compatibility và old-client integration tests |
| R2 mới bị mất quyền/403 nhiều? | Auth SDK/token lifecycle + server role policies |
| Analytics version mới cần thêm data declaration? | Privacy review + actual SDK data flow |
| Canary R2 lỗi trên một nhóm thiết bị? | Pause rollout, phân cohort và roll-forward/mitigate |
| Cần “revert” sau schema5 migration? | Đánh giá data compatibility, ưu tiên hotfix thay vì giả downgrade |
| Có một migration data-loss test FAIL? | **NO GO**, sửa và retest đúng RC |

### 24.8. Tài liệu tham khảo chính thức và cách đọc

Khi đưa bài vào dự án, tài liệu cần được đối chiếu với **những version đang thực sự chọn và ngày phát hành**. Những trang sau là điểm tra cứu, không phải lời xác nhận AGP/Kotlin/Swift hay store policy đang ở version nào:

- [Gradle — Dependency Management](https://docs.gradle.org/current/userguide/dependency_management.html)
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html)
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [Gradle — Verifying Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle — Command-line dependency insight](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Android Developers — Android Gradle Plugin release notes](https://developer.android.com/build/releases/gradle-plugin)
- [Android Developers — Android Gradle Plugin and Gradle compatibility](https://developer.android.com/build/releases/gradle-plugin)
- [Android Developers — Build and test your app](https://developer.android.com/studio/build)
- [Android Developers — Android version behavior changes](https://developer.android.com/about/versions)
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent)
- [Kotlin — Compatibility guide for language changes](https://kotlinlang.org/docs/compatibility-guide.html)
- [Kotlin — KSP](https://kotlinlang.org/docs/ksp-overview.html)
- [Swift.org — Swift Package Manager](https://www.swift.org/package-manager/)
- [Swift Package Manager — PackageDescription](https://docs.swift.org/package-manager/PackageDescription/PackageDescription.html)
- [Apple Developer — Adding package dependencies to your app](https://developer.apple.com/documentation/xcode/adding-package-dependencies-to-your-app)
- [Apple Developer — Updating app dependencies](https://developer.apple.com/documentation/xcode/updating-app-dependencies)
- [Apple Developer — Swift Concurrency](https://developer.apple.com/documentation/swift/concurrency)
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata)
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata)
- [Apple Developer — Distributing your app](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases)
- [CocoaPods — Using CocoaPods](https://guides.cocoapods.org/using/using-cocoapods.html)
- [Semantic Versioning 2.0.0](https://semver.org/)
- [OWASP — Software Component Verification / Dependency-Track resources](https://owasp.org/)
- [OpenSSF — Scorecard and supply chain security](https://openssf.org/)
- [CycloneDX — SBOM specification](https://cyclonedx.org/)

**Lưu ý:** một số tài liệu được tổ chức lại theo version. Khi link chuyển hướng, tra cứu phiên bản được toolchain thực hỗ trợ. Đối với các thay đổi phụ thuộc **up-to-date** như target SDK deadlines, AGP/Gradle matrix, Swift language mode, App Store submission requirements, luôn kiểm **chính thức tại thời điểm quyết định nâng**, không chọn một con số từ ví dụ học thuật.

### 24.9. Tóm tắt mô hình nâng an toàn

~~~text
Inventory and ownership
  -> choose compatible target versions
  -> snapshot release graph + current behavior
  -> upgrade compatible cluster
  -> adapt API/semantics with tests
  -> migrate old local data without losing drafts/outbox
  -> keep old/new mobile clients compatible with backend
  -> inspect security/privacy/permissions and signed artifacts
  -> run device/CI/performance/regression gates
  -> staged rollout and monitor
  -> roll-forward/mitigate when needed
  -> remove legacy code only after supported usage ends
~~~

### 24.10. Kết luận

**Ghi nhớ:** quản lý nâng dependency và xử lý thay đổi API trong ứng dụng Android/iOS là **quản lý rủi ro tương thích và dữ liệu theo thời gian**, không chỉ thay version trong Gradle hay SwiftPM. Hãy lưu **dependency inventory, resolved graph/lockfiles, SBOM, owner và nguồn gốc artifact**; kiểm compatibility của AGP/Gradle/JDK/Kotlin/KSP và Xcode/Swift/packages theo tài liệu chính thức. Tách **API source/binary changes** khỏi **behavior/backend/OS policy changes**, dùng adapter và consumer contracts thay vì lan SDK-specific types khắp ứng dụng. Khi nâng schema/Room/Core Data/SwiftData, kiểm bằng **dữ liệu R1 thật của fixture**, giữ nguyên draft, file và operation IDs trong outbox, không dùng destructive migration để che lỗi. Backend phải tiếp tục phục vụ **client cũ** trong compatibility window hoặc có kế hoạch sunset được chứng minh an toàn; stop-ship nếu migration làm mất dữ liệu hoặc phân quyền sai. Sau phát hành, **pause rollout không tự hạ cấp máy đã cài R2**: cần feature mitigation, rollback backend khi an toàn và **roll-forward hotfix** với dữ liệu bền. Một upgrade thành công là khi **phiên bản được truy vết, hành vi được xác minh, dữ liệu được bảo toàn và đội ngũ có bằng chứng để quyết định phát hành/khôi phục**, không phải khi tất cả dependency mang nhãn “mới nhất”.
