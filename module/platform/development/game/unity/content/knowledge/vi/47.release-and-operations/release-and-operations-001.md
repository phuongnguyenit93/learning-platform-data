# Lập checklist hoàn thiện gameplay, nội dung và chất lượng kỹ thuật trước khi phát hành game Unity

## 1. Từ bản chơi được đến bản sẵn sàng phát hành

**MiniRunner Arena** là trò chơi hành động xây dựng bằng Unity 6. Nhóm có một scene Boot, Main Menu, Arena, prefab Player/Enemy, HUD, hệ vật lý, Input System, animation, VFX, âm thanh, save game, một số skin từ Addressables và bản dựng cho Windows, Android, Web. Sau ba tháng phát triển, người thiết kế nói “game đã xong”; tuy nhiên:

- Trên PC, người chơi qua được màn cuối; trên điện thoại, nút Pause nằm sát vùng tai thỏ và người chơi không thể chạm.
- Một prefab Enemy trong Arena 2 tham chiếu hiệu ứng đã xóa: Editor cache vẫn hiển thị, bản Player tải prefab thì thiếu particle.
- Sau khi cập nhật data schema, save từ bản cũ khôi phục sai checkpoint.
- QA đạt 60 FPS trong Unity Editor nhưng bản Android có frame-time spike ở lúc mở Inventory.
- Màn hình Shop còn một icon sai ngôn ngữ; bản Web không tải được skin vì CDN thiếu CORS.
- Nhóm chưa xác định ai có quyền **chặn release** khi lỗi còn mở và bằng chứng nào chứng minh chúng đã được sửa.

Những vấn đề này không được giải quyết bằng việc chỉ bấm **Build** thành công. Phát hành là **quyết định có bằng chứng** rằng gameplay, nội dung và chất lượng kỹ thuật đã đạt tiêu chí cho **tập thiết bị, thị trường và phiên bản cụ thể**.

Bài thuộc chương **Phát hành và vận hành** của module **GAME_UNITY**: phát triển và phát hành trò chơi với scene, GameObject/prefab, lập trình hành vi bằng C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo trên thiết bị đích. Chủ đề là thiết kế **checklist hoàn thiện** và quy trình **Go/No-Go**, không viết lại toàn bộ hướng dẫn dùng BuildPipeline hay tối ưu từng hệ thống.

### Sau bài này bạn sẽ làm được

1. Biến câu “game đã hoàn thiện” thành những tiêu chí **đo được, có owner và bằng chứng**.
2. Lập checklist tách **gameplay**, **nội dung**, **kỹ thuật**, **vận hành**, **pháp lý/quyền riêng tư**.
3. Phân loại P0–P3 và xác định lỗi nào **chặn phát hành tuyệt đối**, lỗi nào có thể chấp nhận bằng văn bản.
4. Kiểm tra đúng **release candidate, build profile, commit, platform, scene và Addressables catalog**, không dùng bằng chứng của build khác.
5. Phối hợp **Unity Test Framework, Profiler/Memory Profiler, device matrix, smoke/regression và kiểm tra thủ công**.
6. Tạo công cụ **Editor preflight không thay đổi project**, cho CI fail khi scene/cấu hình trọng yếu sai.
7. Lập kế hoạch staged rollout, theo dõi crash/performance, dừng phát hành và rollback/hotfix khi cần.

**Phiên bản tham khảo:** Unity 6 (các nhánh 6000.x). Menu và Diagnostics/Analytics phụ thuộc phiên bản; bài dùng tính năng công khai trong Unity 6. Với thống kê QA và các giới hạn tính toán phía dưới, **toàn bộ con số là giả định của MiniRunner**, không phải tiêu chuẩn áp dụng cho mọi game hoặc yêu cầu mặc định của Unity.

## 2. Release gate phải trả lời năm câu hỏi

Một checklist hữu ích không đơn thuần là các ô “đã làm”. Mỗi tiêu chí cần:

| Trường | Câu hỏi | Ví dụ MiniRunner |
| --- | --- | --- |
| **ID / scope** | Kiểm tra điều gì trên build/platform nào? | `G-07`: hoàn thành Arena 2 trên Android |
| **Owner** | Ai chịu trách nhiệm kiểm và sửa? | Gameplay QA / engineering owner |
| **Acceptance** | Điều kiện PASS đo bằng gì? | Hoàn thành qua 3 lượt, không softlock |
| **Evidence** | Log, video, test report, profiler nào? | Video + device model + RC build ID |
| **Decision** | PASS/FAIL/BLOCKED/WAIVED và người duyệt? | FAIL, issue `BUG-184` P1, release No-Go |

**Từ ngữ dùng nhất quán:**

- **PASS:** đã chạy phép thử cho đúng build và nền tảng, đáp ứng ngưỡng cụ thể.
- **FAIL:** quan sát vi phạm ngưỡng hoặc yêu cầu bắt buộc.
- **BLOCKED:** chưa thể thử vì thiếu thiết bị, tài khoản thử, backend, dữ liệu hoặc artifact; **không được tính là PASS**.
- **NOT APPLICABLE (N/A):** không áp dụng cho target này, có lý do và owner xác nhận.
- **WAIVED:** có lỗi/thiếu sót đã được xem xét và **chấp nhận rủi ro có điều kiện**; không đồng nghĩa lỗi đã sửa. P0/critical security không được waived theo policy bài.
- **RETEST NEEDED:** đã có bản sửa nhưng chưa thử lại **trên RC mới**, nên chưa PASS.

### 2.1. Đơn vị kiểm tra là release candidate, không phải “nhánh main”

Một release candidate (RC) phải có bản kê định danh:

```text
Game: MiniRunner Arena
Release candidate: RC-024
Source commit: <git-sha>
Unity Editor: 6000.x (exact patch trong báo cáo thật)
Build target: Android ARM64
Build Profile: Android Release
Application.version: 1.3.0 (ví dụ)
Android versionCode: 103024 (ví dụ)
Addressables catalog/content version: content-2026-12-rc24
UGS environment: production-ready test/staging theo từng phép thử
Asset/report hash: <SHA-256>
QA report: qa-rc024-android
Status: CANDIDATE / GO / NO-GO
```

**Những chuỗi trên là mẫu**, không phải build thực đã tồn tại. Khi bất kỳ scene, prefab, content catalog, Player Settings hoặc build code thay đổi, phải ghi **RC/build ID mới** và quyết định phạm vi hồi quy; không tiếp tục dùng video PASS của RC-023 để xác nhận RC-024 nếu vùng ảnh hưởng đã thay đổi.

### 2.2. Các vai trò và quyền chặn

| Vai trò | Chịu trách nhiệm | Không nên làm |
| --- | --- | --- |
| **Product/Game Design** | Core loop, độ khó, kinh tế gameplay, tiêu chí nghiệm thu | Tự tuyên bố lỗi crash không quan trọng |
| **Content/Art/Audio/Localization** | Asset cuối, license, chất lượng hiển thị, phụ đề | Đổi resource sau content freeze không báo RC |
| **QA Lead** | Ma trận test, severity, evidence, regression và coverage | Đánh dấu PASS cho ca chưa chạy |
| **Engineering Lead** | Build correctness, performance, stability, save/data migration | Lờ crash vì “máy yếu” chưa xác minh |
| **Release Owner** | Tổng hợp gate, phê duyệt Go/No-Go, rollout, rollback | Override P0 mà không có chính sách |
| **Operations/Support** | Dashboard, incident, server/CDN, thông báo người chơi | Chờ live outage mới chuẩn bị quy trình |

Một nhóm nhỏ có thể cho một người kiêm nhiều vai trò, nhưng **trách nhiệm và chữ ký quyết định** vẫn phải rõ. Không ép QA ghi PASS khi owner chỉ mới nói “đã sửa”.

## 3. Đóng băng phạm vi và chuẩn bị checklist theo giai đoạn

### 3.1. Bốn mốc

```text
Feature Complete → Content Freeze → Release Candidate → Go/No-Go
       │                 │                │              │
 Không thêm tính năng   chốt prefab,     build bất biến   quyết định
 mới nếu không duyệt    asset, lời thoại  + QA evidence   có điều kiện
```

- **Feature Complete:** mọi tính năng trong scope release đã có đường chơi đầu-cuối. Đây chưa phải trạng thái “không còn bug”.
- **Content Freeze:** khóa asset/animation/audio/locale/Addressables catalog cho RC; nếu sửa phải đánh dấu ảnh hưởng và tạo candidate mới.
- **Release Candidate:** build/profile/content version có manifest và checksum, chạy đủ test theo phạm vi.
- **Go/No-Go:** dựa trên severity, coverage, performance, device compatibility, legal/privacy, vận hành và phương án dừng.

Khi phát hiện lỗi **P0/P1** sau content freeze, vẫn phải sửa; freeze là cơ chế kiểm soát thay đổi, **không phải lý do giữ lỗi nghiêm trọng**. Change request ghi: vì sao sửa, asset nào bị ảnh hưởng, cần rerun test nào, có đổi schema/remote catalog hay không.

### 3.2. Chốt ma trận phát hành

| Biến | Cần ghi nhận | Ví dụ |
| --- | --- | --- |
| Nền tảng | Desktop Windows / Android / Web, browser, store | Android ARM64, Windows x64, Chrome |
| Thiết bị | OS version, CPU/GPU, RAM, screen resolution | Android low/mid/high tier |
| Build mode | Release hay Development | Release để smoke; Development để profile |
| Định danh | Commit, RC ID, player version, content catalog | RC-024 / 1.3.0 / catalog-c24 |
| Dữ liệu | New install, upgrade từ bản cũ, corrupt save, offline | V1 save → V2 migration |
| Ngôn ngữ | Language/locale/script/RTL nếu hỗ trợ | vi/en; RTL N/A có lý do |
| Chế độ mạng | Online, offline, Wi-Fi↔mobile, reconnect | CDN lỗi, auth expired |
| Cấu hình đồ họa | Quality tier, resolution, framerate cap | Android Medium 30 FPS |

**Không đánh dấu “đã test mobile”** nếu chỉ dùng một điện thoại cao cấp, và không dựa vào Editor để kết luận Android/Web đã ổn. Với device matrix lớn, dùng **pairwise/critical path prioritization** nhưng phải công bố rõ phần thiết bị/chức năng chưa được bao phủ.

## 4. Nhóm checklist gameplay: luồng chơi không bị đứt

### 4.1. Core loop có định nghĩa hoàn thành

Luồng MiniRunner:

```text
Boot → Main Menu → New Game / Continue
                       │
                       ▼
                 Spawn Player
                       │
         ┌─────────────┴────────────────┐
         ▼                              ▼
       Move/Jump                    Combat/Damage
         │                              │
         └─────────────┬────────────────┘
                       ▼
                Objective Complete
                       │
                Save checkpoint
                       │
             Results → Next Arena/Menu
```

Mỗi hành động phải có **success path**, **failure path** và **resume path** khi phù hợp. Ví dụ “New Game” không được vào Arena với input bị disable; “Continue” khi save file không hợp lệ không được kẹt loading vô hạn.

| ID | Kiểm thử gameplay | Tiêu chí nghiệm thu | Bằng chứng |
| --- | --- | --- | --- |
| G01 | New Game từ lần cài mới | Vào Arena, spawn đúng player, có input | Video + Player log |
| G02 | Tất cả tương tác di chuyển/nhảy | Không kẹt ở mép collider, đáp ứng keyboard/gamepad/touch được hỗ trợ | Video 3 lượt / input device |
| G03 | Combat, HP, trạng thái chết | Trúng đòn/respawn không nhân đôi damage hoặc mất điều khiển | Gameplay trace |
| G04 | Pause/resume/menu | Không còn gameplay input khi pause; resume đúng time state | Video + state logs |
| G05 | Objective hoàn tất và chuyển scene | Chuyển đúng Arena; không mất GameManager hoặc duplicate singleton | Test/Profiler |
| G06 | Save/Load/Continue | Resume đúng checkpoint/inventory theo schema | Save matrix |
| G07 | Thua trận, hết mạng, back navigation | Có đường quay về menu và thử lại, không softlock | Negative tests |
| G08 | Tutorial và onboarding | Không bị bỏ qua bước bắt buộc; thông báo rõ sau input lỗi | Người chơi thử nghiệm |

### 4.2. “Không softlock” phải được kiểm thử có chủ đích

Một số lỗi không làm ứng dụng crash nhưng **chặn hoàn thành**: cửa cuối không mở vì trigger không kích hoạt, audio dialogue không đóng, nút Continue bị khoá sau cancel download, Player bị spawn trong collider, popup Inventory chặn toàn bộ input mà không có nút thoát. Đặt **P1** cho softlock ở core flow nếu ảnh hưởng đa số người chơi, thậm chí **P0** nếu mọi lần chơi mới đều không tiến được, theo policy ở mục 7.

Kiểm thêm **boundary conditions**:

- Player chết đúng lúc chuyển scene; collision/event gọi trùng.
- Pause trong lúc coroutine đang chờ, rồi resume.
- Save khi checkpoint đang ghi, sau đó mất điện/app kill.
- Người chơi nhấn Start hai lần liên tiếp, không spawn hai player prefabs.
- Đổi thiết bị điều khiển trong lúc menu mở.
- Multiplayer nếu có: disconnect/reconnect, authoritative state, host rời, kết thúc session; **N/A nếu game không triển khai chế độ này**.

### 4.3. Cân bằng gameplay là một gate khác với “không bug”

Tỉ lệ vượt tutorial, thời gian hoàn thành Arena, tỉ lệ thua sớm, phản hồi về độ rõ hit feedback và khả năng đọc HUD phải đạt **ngưỡng thiết kế của sản phẩm**. Không có “tỉ lệ chiến thắng chuẩn Unity”.

Ví dụ mini playtest giả định 20 người mới:

- 17 người hoàn thành tutorial → **85%**.
- Mục tiêu của MiniRunner giả định **ít nhất 80%** → đạt.
- Nhưng **3 người** báo không đọc được hướng dẫn Jump trên màn hình 5 inch → nội dung cần sửa; 85% completion **không xóa** phát hiện UX đó.

Với mẫu nhỏ, coi đây là **dữ liệu định hướng QA**, không phải suy luận thống kê cho toàn bộ người chơi. Lưu device/locale/phiên bản, phân tích điểm rơi chứ không chỉ số trung bình.

## 5. Nhóm checklist nội dung: đúng, đủ, có quyền sử dụng

Nội dung ở đây gồm art, animation, VFX, audio, text, địa phương hóa, UI, fonts, icon, tutorial, shop assets và dữ liệu ScriptableObject.

### 5.1. Art, prefab, shader và hiệu ứng

| ID | Điều cần xem | Điều kiện PASS |
| --- | --- | --- |
| C01 | Tất cả prefab từ scene và Addressables | Không missing script/component/asset reference trong đường chơi chính |
| C02 | Texture/material/URP shader variants | Không hiện shader hồng; tương thích target graphics API |
| C03 | LOD, mipmaps, compression | Chất lượng ổn trong giới hạn memory/texture format thiết bị |
| C04 | VFX/particles/trails | Đúng trạng thái bật/tắt; không che HUD, không đẩy GPU quá budget |
| C05 | Animation/Animator/root motion | State không stuck, event không gọi trùng, clip không thiếu |
| C06 | Lightmaps/light probes/shadows | Không missing/black lighting ở Player, không có artifact nghiêm trọng |
| C07 | UI assets và safe area | Không cắt text/nút trên màn nhỏ, notch, landscape/portrait |

Đừng chỉ kiểm **prefab xuất hiện trong Editor**. Shader stripping, quality tier và Addressables group có thể làm material/VFX khác trong **Player**. Với Addressables, dùng **Analyze window** và rule **Check Duplicate Bundle Dependencies**; kết quả chỉ là cảnh báo cấu trúc, cần review trước khi dùng **Fix Selected Rules** vì một số asset phức tạp có thể bị di chuyển group không mong muốn.

### 5.2. Âm thanh và ngôn ngữ

| ID | Điều cần xem | Điều kiện PASS |
| --- | --- | --- |
| C08 | Music/SFX mix, mute, volume slider | Không vỡ tiếng/clipping rõ; mute có hiệu lực |
| C09 | Audio playback trên device | Không phát hai bản nhạc do scene singleton, không bị mất audio sau focus |
| C10 | Dialog/subtitles/caption | Đủ nội dung, sync hợp lý, đọc được ở kích thước hỗ trợ |
| C11 | Localization và font glyph coverage | Không lộ key `MENU_START`, không ô vuông/missing font |
| C12 | Text overflow/dynamic text | Tiếng dài hơn bản gốc vẫn đọc được; UI scale hợp lý |
| C13 | Asset license, credits, third-party attribution | Đã đối chiếu giấy phép và lưu bằng chứng theo nguồn |

**Đặc biệt với tiếng Việt:** kiểm dấu thanh, font fallback, dấu câu, xuống dòng và TextMeshPro atlas trên Android/Web, không chỉ Windows Editor. Nếu game có tiếng Nhật/Ả Rập/RTL, cần kiểm đúng các locale được công bố; với locale chưa hỗ trợ, không được đánh dấu PASS bằng việc bỏ qua.

### 5.3. Nội dung phát hành công khai

Store listing phải khớp **bản thực tế**: icon, screenshots, gameplay trailer, mô tả, ngôn ngữ, in-app purchases/advertising disclosures, tuổi phù hợp, privacy policy, contact/support và các giấy phép thứ ba. Quy định store và luật có thể đổi theo ngày/nền tảng: **đối chiếu tài liệu chính thức của cửa hàng tại thời điểm nộp**, không tin một checklist cũ là chứng cứ compliance tự động.

Không dùng “ảnh render đẹp” làm bằng chứng game có tính năng chưa được triển khai. Nếu sản phẩm hỗ trợ người chơi nhỏ tuổi hoặc thu thập dữ liệu, policy privacy/account deletion cần được legal/product review riêng.

## 6. Nhóm checklist kỹ thuật: cấu trúc, tải, dữ liệu và mạng

### 6.1. Kết cấu Unity và asset references

| ID | Phạm vi | Điều kiện release |
| --- | --- | --- |
| T01 | Build Profile/scene order | Boot đúng index đầu, mọi scene cần có trong Player hoặc tải động có kiểm chứng |
| T02 | C# assemblies và Player logs | Không compile errors/uncaught exceptions trong core loop |
| T03 | GameObject/prefab dependency | Không missing serialized reference, Missing Script trên asset trọng yếu |
| T04 | Input System/physics/render pipeline | Đúng device actions, layer collision matrix, URP settings cho từng target |
| T05 | Addressables content | Catalog tương thích version, local/remote key load đúng |
| T06 | Resource lifecycle | Addressables handles, scene unload, pooled objects và event subscriptions không tích tụ vô hạn |
| T07 | Save/schema migration | V1→V2/continue/new game/corrupt save có đường xử lý, không mất dữ liệu âm thầm |
| T08 | Networking/auth | Offline/timeout/retry có giới hạn, không lặp request, session đúng owner |
| T09 | Platform integration | Android permission/ABI, Web HTTPS/CORS/compression, desktop display/input theo target |
| T10 | Security/privacy | Không secret embedded trong client, log có redaction, consent/retention/deletion rõ |

**Player build Succeeded không tự đồng nghĩa T01–T10 PASS.** Chẳng hạn nếu remote AssetBundle chưa upload, `BuildPipeline.BuildPlayer` vẫn có thể tạo EXE. Cần vào Player và thực hiện `Addressables.LoadAssetAsync`/scene load thực tế. Với Web, kiểm header Brotli/gzip, Wasm MIME, CDN CORS và điều kiện cache.

### 6.2. Kiểm thử save game trước khi release

Ba dữ liệu quan trọng:

1. **Save hiện tại:** hoàn thành Arena 1, thoát app, mở lại, kiểm checkpoint và vật phẩm.
2. **Save bản cũ:** sử dụng fixture từ bản đã phát hành, chạy migration theo version; giữ bản backup hoặc phương án recovery.
3. **Save hỏng/mất:** nếu JSON thiếu field, version lạ hoặc storage đầy, hiện thông báo/khôi phục hợp lý; không crash hay tự xóa dữ liệu cũ chưa xác minh.

Không dựa vào việc `PlayerPrefs.SetInt` thành công để chứng minh **toàn bộ hệ save/Cloud Save** ổn; `PlayerPrefs` không là kho dữ liệu an toàn hoặc giao dịch atomic cho tiến độ có giá trị. Với nhiều thiết bị, cần xử lý conflicting writes/version và quyền tài khoản.

### 6.3. Crash/exception phải có phân tích theo phiên bản

Theo tài liệu Unity hiện hành, **Diagnostics trong Unity Dashboard** cung cấp crash, exception, telemetry và ANR cho một số Android versions. **Cloud Diagnostics cũ đã deprecated**, và quy tắc bật thu thập khác nhau theo Unity 6.2–6.6, Unity 6.7+. Vì vậy checklist phải ghi **Unity patch version, Diagnostics configuration, build symbols và policy consent**; không dùng nguyên hướng dẫn Cloud Diagnostics legacy cho mọi Unity 6.

Khi QA báo crash, evidence tối thiểu: build ID, OS/device, bước tái hiện, session stage, symbolicated stack trace (nếu có), tỷ lệ ảnh hưởng và issue ID. Không lưu raw access tokens, email, GPS, dữ liệu phòng riêng hoặc save secrets trong log.

## 7. Hiệu năng và độ ổn định: đặt budget theo từng nền tảng

### 7.1. Chỉ số nên đo

| Chỉ số | Đo bằng | Vì sao cần |
| --- | --- | --- |
| Frame time median / P95 / P99 | Unity Profiler + frame timing trên **Player/device** | Bắt spike mà FPS trung bình che giấu |
| CPU main/render thread | Profiler CPU Timeline | Biết script/physics/render submission bottleneck |
| GPU frame time | GPU profiler/tool tương thích thiết bị | Không quy lỗi GPU cho C# khi chưa đo |
| Allocated/reserved/peak memory | Memory Profiler + OS/platform tool | Phát hiện memory pressure trong load/unload |
| GC alloc/frame & collection | Unity Profiler Memory/CPU | Hạn chế stutter do cấp phát tạm |
| Startup/scene transition | Custom markers + timestamps | UX chờ, phát hiện bundle/scene load chậm |
| Crash/ANR, freeze và disconnect | Diagnostics/log + tester report | Đo độ ổn định bản thật |
| Download/caching/CDN error | DevTools/network telemetry khi được phép | Phân biệt lỗi mạng và asset decode |

Trong Unity 6, vào **Window → Analysis → Profiler**; để đo Player qua Profiler, thường dùng **Development Build**/Autoconnect hoặc kết nối thiết bị phù hợp. **Development Build/Deep Profiling tạo overhead**, nên cần bổ sung smoke test Release thực, OS/native tools và so với bản release khi kết luận hiệu năng phát hành. Unity Profiler trong Editor không thay cho đo Android/Web target.

### 7.2. Frame budget không phải một số chung cho mọi platform

Ví dụ mục tiêu riêng của **MiniRunner**:

| Target | FPS mục tiêu | Frame budget lý thuyết | Tiêu chí lab giả định |
| --- | ---: | ---: | --- |
| PC Windows | 60 FPS | `1000/60 ≈ 16,67 ms` | P95 frame time ≤16,7 ms trong cảnh đo |
| Android tầm trung | 30 FPS | `1000/30 ≈ 33,33 ms` | P95 ≤33,3 ms, không có thermal throttling nghiêm trọng |
| Web desktop | 30 FPS | `33,33 ms` | P95 ≤33,3 ms trong browser được hỗ trợ |

**Đây là ngưỡng riêng của bài thực hành**, không phải khuyến nghị Unity bắt buộc. Ứng dụng XR, game đối kháng hoặc thiết bị 120 Hz có tiêu chí khác. Khi giới hạn FPS bằng `Application.targetFrameRate` và VSync, frame pacing cũng phụ thuộc nền tảng; cần ghi rõ refresh rate, quality settings, network và trạng thái profiler.

P95 có nghĩa **95% mẫu frame time không vượt ngưỡng**, không đồng nghĩa không có hitch; do đó còn cần P99, worst stutter, cold load và phản hồi người chơi. Đo liên tục cùng một workload (ví dụ 1200 frames combat, 10 lần chuyển Arena) và bỏ warm-up theo protocol cố định.

### 7.3. RAM và download size khác nhau

Texture 2048×2048 RGBA32 chưa nén:

\[
2048\times2048\times4 = 16\,777\,216\ \text{byte}=16\ \text{MiB},
\]

chưa có mipmaps, duplicate buffers, render targets hay texture compression theo GPU. File bundle tải qua CDN 3 MiB **không** nghĩa texture chỉ dùng 3 MiB GPU. Một bản build nhỏ vẫn có thể bị OS kill ở lần tải Arena thứ hai vì **đỉnh memory** cao hơn lúc gameplay ổn định.

Đo **baseline menu → Arena → Inventory → Arena 2 → trở về menu**, kiểm cả lúc tải và sau khi release asset. Nếu reserved memory không giảm ngay, chưa đủ kết luận leak: Unity allocator/caching có thể giữ vùng nhớ. So Object counts, Addressables refcount, Memory Profiler snapshots và xu hướng qua nhiều vòng workload giống nhau.

## 8. Ngưỡng chặn release: severity và waiver

| Mức | Nghĩa trong chính sách MiniRunner | Ví dụ | Quyết định |
| --- | --- | --- | --- |
| **P0 — Critical** | Mất dữ liệu/tài khoản, crash hoặc lỗi bảo mật diện rộng; có thể gây hại nghiêm trọng | Save corruption sau update; token lộ; mọi user không thể boot | **No-Go** tuyệt đối |
| **P1 — High** | Core loop không hoàn thành, tính năng chính hỏng, crash tái hiện thường xuyên ở thiết bị hỗ trợ | Arena cuối softlock; Android crash khi nhấn Play | **No-Go** cho release này |
| **P2 — Medium** | Có workaround rõ, ảnh hưởng hạn chế, không làm sai dữ liệu/chi phí | Text overflow tại một locale phụ trong một popup không bắt buộc | Có thể waiver có owner, deadline, scope |
| **P3 — Low** | Lỗi thẩm mỹ nhỏ không làm hiểu nhầm hay cản trải nghiệm | Một particle lệch nhẹ trong cảnh tùy chọn | Có thể đưa backlog, cần record |

**Không đánh đồng priority với severity:** P2 có thể được ưu tiên sửa trước P1 trong quy trình phát triển vì chi phí rẻ, nhưng lúc release, **P1 vẫn chặn**. Waiver cần văn bản: issue ID, thiết bị/locale, mức ảnh hưởng, workaround, owner đồng ý, thời hạn và kế hoạch sửa. Không waiver P0 vì “còn ít thời gian”.

### 8.1. Quy tắc Go/No-Go mẫu

**Go chỉ khi đồng thời**:

1. Không có **P0/P1 mở** đối với phạm vi được công bố.
2. Mọi gate bắt buộc (gameplay core, save migration, security/privacy, target build, store policies) **PASS**, không còn BLOCKED.
3. Tiêu chí performance, load, crash theo device matrix đã đạt hoặc có ranh giới hỗ trợ/waiver hợp lệ với lỗi không chặn.
4. Bản release được trace tới **một RC ID/build hash**, content catalog version tương thích và regression tests đã rerun sau sửa.
5. Có observability, incident owner và phương án dừng rollout/hotfix/restore dữ liệu đã được thực hành.

**Ví dụ:** 29/30 test PASS nhưng test số 30 phát hiện save bị hỏng khi nâng cấp → **No-Go** dù tỷ lệ “PASS 96,7%”. Tổng điểm checklist không được phép bù trừ cho một lỗi P0.

## 9. Bằng chứng và kiểm thử: không biến checklist thành cảm giác

### 9.1. Ba tầng

| Tầng | Công cụ/khả năng | Bằng chứng |
| --- | --- | --- |
| **EditMode/unit** | Unity Test Framework/NUnit, kiểm data/validator/save migration logic | Test XML, log, commit |
| **PlayMode/integration** | Scene load, prefab/MonoBehaviour lifecycle, input, physics, Addressables, UI flow | Player/test recordings, issue |
| **Device/E2E** | QA trên bản Release thật, Windows/Android/Web, network/device matrix | Video, crash reports, profiler, dashboard |

Luôn test **cold install và upgrade path**; mở App mới trên máy sạch chưa được tính là test nâng từ 1.2.0 → 1.3.0. Với mạng, test offline giữa lúc tải, 404/503, auth expired, reconnect và chuyển Wi-Fi/4G khi sản phẩm hỗ trợ. Các chức năng không có (multiplayer, mua hàng, analytics) phải được ghi **N/A có lý do**, không tự cho PASS.

### 9.2. Mẫu evidence record

```text
caseId: T07
releaseCandidate: RC-024
platform: Android ARM64
device: Android mid-tier, OS x.y (điền cụ thể khi thực hiện)
buildHash: <sha256>
contentVersion: content-2026-12-rc24
precondition: save schema V1 level=4, inventory=2 items
steps: install 1.2.0 → save → upgrade 1.3.0 → Continue
expected: level=4, đúng 2 items, no duplicate
actual: [điền kết quả quan sát]
status: PASS / FAIL / BLOCKED
issue: [BUG-xxx nếu fail]
evidence: [log/video/test case]
owner: QA-Save
date: [ngày giờ/thời múi giờ]
```

Không ghi “PASS” rồi để `actual` trống nếu phép thử đòi kết quả quan sát. Khi bug được sửa ở RC-025, liên kết evidence mới và ghi **retest PASS**, không xóa lịch sử FAIL RC-024.

### 9.3. Độ phủ khi nguồn lực hạn chế

Ưu tiên ca thuộc **critical user journeys** (new game, save/load, mua hàng nếu có, reconnect, chuyển scene) và thiết bị có tỷ lệ người chơi lớn/khả năng lỗi cao. Có thể dùng **pairwise test combinations** để giảm bùng nổ tổ hợp OS × GPU × locale × input × mạng, nhưng bắt buộc liệt kê **coverage gaps**. Không được suy “10/10 ca PASS trong Editor” tương đương “10/10 ca PASS trên Android và Web”.

## 10. Code 1 — công cụ Editor preflight release (không sửa project)

Để tránh người phụ trách phải kiểm bằng mắt một số điều lặp lại, hãy viết công cụ **kiểm tra chỉ đọc** trong `Assets/Editor/ReleasePreflightAudit.cs`. Công cụ này xác minh danh sách scene mặc định, tên product, version và Development Build flag của **target đang active**. Nó **không** build Player, không thay đổi settings, không thay thế review nội dung hay performance tests.

### 10.1. Mã C# đầy đủ

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;

namespace MiniRunner.Release
{
    public static class ReleasePreflightAudit
    {
        private const string BootPath = "Assets/Scenes/Boot.unity";
        private const string MenuPath = "Assets/Scenes/MainMenu.unity";
        private const string ArenaPath = "Assets/Scenes/Arena.unity";

        // Có thể gọi bằng -executeMethod trong CI.
        public static void RunCi()
        {
            List<string> issues = CollectIssues();
            foreach (string issue in issues)
                Debug.LogError("[RELEASE AUDIT] " + issue);

            if (issues.Count > 0)
                throw new BuildFailedException(
                    "Release preflight FAIL: " +
                    issues.Count + " blocking issue(s).");

            Debug.Log("[RELEASE AUDIT] PASS, activeTarget=" +
                EditorUserBuildSettings.activeBuildTarget +
                ", version=" + PlayerSettings.bundleVersion);
        }

        [MenuItem("MiniRunner/Release/Run Preflight Audit")]
        public static void RunFromMenu()
        {
            List<string> issues = CollectIssues();
            foreach (string issue in issues)
                Debug.LogError("[RELEASE AUDIT] " + issue);

            if (issues.Count == 0)
                Debug.Log("[RELEASE AUDIT] PASS: static checks.");
            else
                Debug.LogWarning(
                    "[RELEASE AUDIT] FAIL: " +
                    issues.Count + " issue(s).");
        }

        public static List<string> CollectIssues()
        {
            var issues = new List<string>();
            var enabled = EditorBuildSettings.scenes
                .Where(s => s.enabled)
                .Select(s => s.path)
                .ToArray();

            if (enabled.Length == 0)
                issues.Add("Không có scene enabled.");
            else if (enabled[0] != BootPath)
                issues.Add(
                    "Boot phải là scene enabled đầu tiên.");

            CheckScene(enabled, BootPath, issues);
            CheckScene(enabled, MenuPath, issues);
            CheckScene(enabled, ArenaPath, issues);

            if (enabled.Distinct(StringComparer.Ordinal)
                .Count() != enabled.Length)
                issues.Add("Scene enabled bị trùng.");

            string version = PlayerSettings.bundleVersion;
            if (string.IsNullOrEmpty(version) ||
                !Regex.IsMatch(version, @"^\d+\.\d+\.\d+$"))
                issues.Add(
                    "Version phải dạng major.minor.patch trong lab.");

            if (string.IsNullOrWhiteSpace(PlayerSettings.productName))
                issues.Add("PlayerSettings.productName đang rỗng.");

            if (EditorUserBuildSettings.development)
                issues.Add(
                    "Target active đang bật Development Build; " +
                    "không dùng profile này để phát hành.");

            return issues;
        }

        private static void CheckScene(
            string[] enabled, string path, List<string> issues)
        {
            if (!enabled.Contains(path))
            {
                issues.Add("Scene chưa enabled: " + path);
                return;
            }

            if (AssetDatabase.LoadAssetAtPath<SceneAsset>(path) == null)
                issues.Add("Scene asset không tồn tại: " + path);
        }
    }
}
```

### 10.2. Cách chạy và diễn giải

Trong Editor, chọn **MiniRunner → Release → Run Preflight Audit**. Trong CI, sử dụng Unity Editor version và Build Target/Profile đã được chọn từ trước:

```powershell
# Ví dụ lệnh Windows PowerShell trên project mẫu:
$Unity = "C:\Program Files\Unity\Hub\Editor\6000.3.XXf1\Editor\Unity.exe"
$Project = "C:\UnityProjects\MiniRunner"
New-Item -ItemType Directory -Force "C:\BuildLogs" | Out-Null

& $Unity -batchmode -quit -projectPath $Project -buildTarget StandaloneWindows64 -executeMethod MiniRunner.Release.ReleasePreflightAudit.RunCi -logFile "C:\BuildLogs\release_audit.log"

if ($LASTEXITCODE -ne 0) {
    Write-Error "Release preflight failed."
    exit 1
}
```

**Không coi dòng PASS này là quyết định Go.** Công cụ chỉ xác minh **scene list mặc định** và một số cài đặt target hiện tại; Build Profiles có thể có scene list/Development flag **override**, vì thế nếu phát hành bằng saved `BuildProfile` cần **chạy audit theo profile đó** và mở rộng validator đọc đúng cấu hình profile. `Regex` dạng 3 số chỉ là chính sách version của MiniRunner; SemVer có prerelease/build metadata cần parser khác.

**Một Editor audit không thể kiểm:** game logic softlock, texture mất trên GPU thật, font tiếng Việt lỗi trong build, UI safe area Android, remote catalog, crash, license, bảo mật server, quyền store, tình trạng data migration hay hiệu năng. Bất kỳ P0/P1 phát hiện bằng test khác vẫn khiến release **No-Go** dù script PASS.

### 10.3. Vì sao không tự động “sửa mọi lỗi”?

Một preflight gate nên **không thay đổi source/Player Settings**. Nếu script tự bật scene, đổi graphics API, thay product version hoặc gọi Addressables Fix Selected Rules, bản được kiểm sau đó có thể khác commit/source RC đã phê duyệt. CI nên **fail với thông báo rõ**, developer sửa có review, commit và tạo RC mới. Tách một tool **Fix** riêng khi thực sự muốn hỗ trợ sửa có kiểm soát.

## 11. Code 2 — kiểm tra boot và scene contract trên Player

Một EditMode audit PASS vẫn không chứng minh Player có thể nạp Arena. Dưới đây là probe **runtime** chỉ ghi thông tin không nhạy cảm trong Editor/Development Build, và một test PlayMode đơn giản. Với bản Release cuối, QA cần **chạy thật** và xác minh theo kịch bản thay vì chỉ xem log.

### 11.1. Probe trong Boot scene

Tạo `Assets/Scripts/Diagnostics/ReleaseBootProbe.cs`, gắn vào GameObject có vòng đời Boot phù hợp:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MiniRunner.Release
{
    public sealed class ReleaseBootProbe : MonoBehaviour
    {
        private void Start()
        {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            bool arenaAvailable =
                Application.CanStreamedLevelBeLoaded("Arena");

            Debug.Log("[SMOKE] version=" + Application.version +
                ", platform=" + Application.platform +
                ", bootScene=" +
                SceneManager.GetActiveScene().name +
                ", arenaAvailable=" + arenaAvailable +
                ", resolution=" + Screen.width +
                "x" + Screen.height);

            if (!arenaAvailable)
                Debug.LogError(
                    "[SMOKE] Arena không có trong build scene list.");
#endif
        }
    }
}
```

`Application.CanStreamedLevelBeLoaded("Arena")` chỉ trả lời scene **trong Player build** có khả dụng theo cơ chế SceneManager hay không; **không chứng minh** scene có thể khởi tạo toàn bộ gameplay, tải được Addressables hoặc server vẫn online. Nếu Arena được cung cấp bằng Addressables, cần một smoke test tải **đúng key/handle** theo workflow của dự án.

Probe dùng conditional compilation để **không log debug liên tục trong Release**. Nhưng chính vì vậy, để xác minh binary phát hành, QA phải chạy qua đầy đủ menu/gameplay và có bằng chứng UI/device ngoài log probe.

### 11.2. Test PlayMode cho việc chuyển cảnh

Đặt test trong PlayMode test assembly phù hợp, có tham chiếu Unity Test Framework:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class ArenaSceneSmokeTests
{
    [UnityTest]
    public IEnumerator ArenaSceneCanOpen()
    {
        Assert.That(
            Application.CanStreamedLevelBeLoaded("Arena"),
            Is.True,
            "Arena phải có trong danh sách Player scenes.");

        AsyncOperation load = SceneManager.LoadSceneAsync("Arena");
        Assert.IsNotNull(load);

        while (!load.isDone)
            yield return null;

        Assert.AreEqual(
            "Arena", SceneManager.GetActiveScene().name);
    }
}
```

**Điều kiện test:** Scene phải có trong Editor build scene list hoặc môi trường Player test tương ứng. Nếu project có custom build profile scene override, chạy test trên **Player dựng từ profile đó**. Đây là kiểm thử **scene load cơ bản**, không thay kiểm thử va chạm, input, save hay memory của scene; mỗi thay đổi liên quan Arena vẫn phải rerun regression.

## 12. Checklist sẵn dùng để ký Go/No-Go

Mẫu checklist dành cho **một RC và một target/profile**, người phụ trách cập nhật từ test report; không sử dụng một danh sách chung chưa gắn build ID cho cả Windows, Android và Web.

### 12.1. Gameplay và UX

- [ ] **RG-01:** New Game → Arena → hoàn thành → kết quả → Menu chạy liên tục, không softlock (Owner: Gameplay QA).
- [ ] **RG-02:** Pause/resume, death/respawn, retry và quay lại menu không giữ input/TimeScale sai.
- [ ] **RG-03:** Input được kiểm trên keyboard/gamepad/touch tương ứng nền tảng công bố.
- [ ] **RG-04:** Tutorial và mục tiêu game rõ; không có popup chặn thoát hay softlock.
- [ ] **RG-05:** Save mới, save cũ/migration, save hỏng và cloud conflict (nếu có) đều có kết quả.
- [ ] **RG-06:** Trải nghiệm trên màn nhỏ/safe area, camera, subtitles và cảnh báo mạng đáp ứng tiêu chí thiết kế.

### 12.2. Nội dung

- [ ] **RC-01:** Không thiếu prefab component, script, material, shader variants trong các scene/asset quan trọng.
- [ ] **RC-02:** VFX, particles, Animator và lighting được xem trên device/graphics API thật.
- [ ] **RC-03:** Audio/music/SFX/subtitles không bị cắt, lặp, mất mix hoặc lệch trạng thái mute.
- [ ] **RC-04:** Fonts, glyph tiếng Việt, localization, text wrapping và dynamic UI được duyệt.
- [ ] **RC-05:** Addressables catalog/bundles đúng target/content version; không missing key/duplicate dependencies nghiêm trọng.
- [ ] **RC-06:** Asset license/credits, store images, mô tả tính năng và content rating đã được owner duyệt.

### 12.3. Kỹ thuật và chất lượng

- [ ] **RT-01:** Unity/build profile/commit/version/scene list đã khóa; BuildReport và artifact checksum đúng RC.
- [ ] **RT-02:** EditMode/PlayMode/Player smoke/regression reports gắn đúng build; không có P0/P1 mở.
- [ ] **RT-03:** Frame time P95/P99, startup/scene load, memory peak theo device budget đã đo.
- [ ] **RT-04:** Nhiều vòng load/unload, Inventory, pooling, Addressables releases không tạo leak/timeout.
- [ ] **RT-05:** Network/offline/retry/auth/consent/error UI đúng; không có vòng retry vô hạn.
- [ ] **RT-06:** Android permissions/ABI/signing, Web CDN/MIME/CORS, desktop resolution/input đạt target thực.
- [ ] **RT-07:** Không secrets/token ở client/log; privacy/analytics consent/data deletion policy đã kiểm.

### 12.4. Phát hành và vận hành

- [ ] **RO-01:** Release manifest có build ID, content catalog, commit, artifact hash, owner và ngày tạo.
- [ ] **RO-02:** Diagnostics crash/exception/symbol upload và release dashboards được kiểm trên staging/phiên bản tương ứng.
- [ ] **RO-03:** Có thử nghiệm upgrade, rollback hoặc hotfix theo từng platform, không mất dữ liệu save.
- [ ] **RO-04:** Incident on-call owner, đường liên hệ support, cách dừng rollout/kill switch được xác nhận.
- [ ] **RO-05:** Store/privacy/legal/payment/subscription requirements được đối chiếu theo thị trường phát hành.
- [ ] **RO-06:** Release Owner ký Go/No-Go với liên kết bằng chứng; mọi waiver P2/P3 có expiry và người duyệt.

**Cách dùng:** mỗi dòng có **trạng thái PASS/FAIL/BLOCKED/N/A/WAIVED và link evidence riêng** trong tracker, không chỉ tick checkbox trên giấy. Nếu một dòng không áp dụng (ví dụ game không có cloud save), đánh N/A có lý do thay vì đánh PASS. Một ô chưa tick hoặc BLOCKED trong gate bắt buộc **không được ngầm xem là hoàn tất**.

## 13. Lab MiniRunner RC-024: đánh giá ba nền tảng

**Đề bài:** MiniRunner chuẩn bị phát hành **1.3.0 / RC-024**. Gameplay gồm Boot, Menu, Arena 1/2, chuyển cảnh, save migration từ 1.2.0, Inventory dùng Addressables, âm thanh và hai ngôn ngữ vi/en. Nhóm dự định hỗ trợ PC 60 FPS, Android tầm trung 30 FPS, Web desktop 30 FPS.

### 13.1. Giới hạn thử nghiệm (do nhóm giả định)

| Gate | Windows | Android tầm trung | Web desktop |
| --- | --- | --- | --- |
| P95 frame time trong 1200 combat frames | ≤16,7 ms | ≤33,3 ms | ≤33,3 ms |
| Menu đến tương tác được | ≤5,0 s | ≤8,0 s | ≤10,0 s (cold network định nghĩa rõ) |
| Chuyển Arena 1→2 | ≤4,0 s | ≤6,0 s | ≤8,0 s |
| Crash-free sessions trong mẫu 200 phiên | ≥99,5% | ≥99,5% | ≥99,5% |
| Gameplay core, save migration, asset load | PASS | PASS | PASS |
| Lỗi P0/P1 còn mở | 0 | 0 | 0 |

**Về mẫu crash-free:** `crash-free sessions = (sessions tổng − sessions có ít nhất một crash) / sessions tổng ×100%`. Với đúng 200 sessions, **199/200 = 99,5%**; nếu 2 sessions bị crash → 198/200 = **99%**. Mẫu 200 quá nhỏ để suy tự tin về tỷ lệ thực ở hàng triệu người chơi; trong lab chỉ là một gate QA minh họa.

### 13.2. Dữ liệu QA mô phỏng

| Quan sát | Windows RC-024 | Android RC-024 | Web RC-024 |
| --- | ---: | ---: | ---: |
| P95 frame time | **16,1 ms** | **37,0 ms** | **30,5 ms** |
| Menu interactive | 3,8 s | 7,1 s | 9,4 s |
| Arena transition | 2,5 s | 5,4 s | 7,2 s |
| Crash sessions / 200 | 0 / 200 | **2 / 200** | 0 / 200 |
| Save V1→V2 | PASS | **FAIL: mất checkpoint** | PASS |
| Remote skin AssetBundle | PASS | PASS | **FAIL: CORS** |
| UI safe area / font tiếng Việt | PASS | **FAIL: nút Pause bị che** | PASS |

**Đề nghị người học trước khi xem tự đối chiếu:** đánh PASS/FAIL cho từng nền tảng và **Go/No-Go cho cả release**; phân loại lỗi, đề xuất người phụ trách, test bổ sung cần chạy, và lập một bản evidence record cho hai lỗi nghiêm trọng nhất.

**Kết luận tự đối chiếu của dữ liệu này:**

- **Windows:** các chỉ số đã cho đạt budget; **có thể đề xuất GO ở cổng Windows** nếu toàn bộ checklist khác đã PASS. Không tự suy store/legal/asset licensing cũng PASS vì bảng chưa cho dữ liệu đó.
- **Android:** P95 **37,0 >33,3 ms**, crash-free **198/200=99% <99,5%**, save migration mất checkpoint (**P0**), safe area chặn Pause (**P1/P2 tùy mức cản core flow**). **NO-GO**.
- **Web:** P95 **30,5 ≤33,3 ms**, startup **9,4 ≤10 s**, transition **7,2 ≤8 s** và crash-free **100%**, nhưng remote skin fail **CORS**. Nếu skin là tính năng quảng bá/bắt buộc hoặc gây block Shop, **NO-GO**; nếu hoàn toàn tùy chọn và có fallback có bằng chứng, có thể cân nhắc P2 waiver theo policy, nhưng không tự đánh PASS.
- **Cả release đa nền tảng:** **NO-GO** nếu phạm vi công bố bao gồm Android/Web như hiện tại. Cần sửa Android save/camera safe area/performance/crash và xử lý Web CDN rồi tạo RC mới.

### 13.3. Cách tạo RC-025 sau sửa

1. Log issue tách biệt: `BUG-201` save migration P0, `BUG-202` Android crash, `BUG-203` GPU/frame-time, `BUG-204` Pause safe area, `BUG-205` Web CORS.
2. Sửa với owner, review diff, đánh dấu các scene/data/content/config chịu ảnh hưởng.
3. Tạo **RC-025** với commit/content catalog mới. Không thay thế binary RC-024 mà giữ tên/hashes cũ.
4. Chạy retest trực tiếp các lỗi đã sửa **trên cùng device/browser**, rồi regression các đường gameplay liên quan (save/load, scene switch, Inventory, UI localization).
5. Chạy lại profiler Android **Release/Development** theo phương pháp đo thống nhất, kiểm build version và P95 frame time sau khi warm-up.
6. Cập nhật evidence cho RC-025, review waiver hợp lệ, rồi triệu tập Go/No-Go. **Không dùng trạng thái PASS của RC-024 cho lỗi chưa retest**.

## 14. Ma trận kiểm thử 22 ca cho release checklist

| Ca | Bước thử | Expected/Evidence |
| --- | --- | --- |
| Q01 | New install + New Game | Boot → Arena, không crash, có input |
| Q02 | Complete Arena, Next, Results | Không softlock, objective và điểm đúng |
| Q03 | Pause/resume khi combat | TimeScale/input/HUD không lệch |
| Q04 | Death/respawn ở ranh giới scene | Không spawn trùng, không stuck collider |
| Q05 | App kill trong lúc save | Recovery không làm hỏng dữ liệu; thông báo hợp lý |
| Q06 | Upgrade save 1.2.0 → 1.3.0 | Checkpoint/inventory giữ nguyên theo schema |
| Q07 | Corrupt/missing save | Không crash, fallback/backup theo thiết kế |
| Q08 | Player disconnected/offline trong remote load | Retry có giới hạn, có error UI, không đứng mãi |
| Q09 | Asset prefab tham chiếu VFX thiếu | Build/content QA phát hiện hoặc báo FAIL, không âm thầm bỏ qua |
| Q10 | Open/close Inventory 10 lần | Không tăng object/Addressables handle vô hạn |
| Q11 | Switch keyboard/gamepad/touch | Input và prompt hiển thị đúng platform |
| Q12 | Android notch/safe area & portrait/landscape | Pause và mọi nút chính chạm được |
| Q13 | VFX/lighting/URP shader trên Android/Web | Không material hồng, không render lỗi |
| Q14 | vi/en font, locale switch, text overflow | Đúng glyph, không lộ key localization |
| Q15 | Audio/music/SFX/subtitles + mute | Không nhân đôi audio, text đọc được |
| Q16 | Scene load/unload, Memory Profiler | Không có leak/peak vượt budget target |
| Q17 | 1200 combat frames trên mỗi target | P95/frametime report so đúng budget |
| Q18 | 200 sample sessions trên từng target | Crash-free rate theo mẫu; ghi mẫu số |
| Q19 | Web HTTP/CDN/Addressables catalog | HTTPS/MIME/compression/CORS, load skin đúng |
| Q20 | Development vs Release build flags | Release không chứa debug/secret, version/profile đúng |
| Q21 | Store content/license/privacy review | Bằng chứng owner, đúng thị trường và target |
| Q22 | Canary rollout + pause/rollback drill | Có người on-call, dashboard và lệnh hành động khả thi |

**Ghi chú:** Q22 là bài **mô phỏng staging**. Không triển khai thật lên người chơi production chỉ để chứng minh một checklist. Những phép thử Q17/Q18 phải ghi **raw measurements**, không tự tạo số liệu giả và đánh PASS.

## 15. Bài tập định lượng và tình huống

### Đề bài

1. Windows P95 = **16,1 ms**, budget **16,7 ms**. Dư headroom bao nhiêu ms? Với một frame time đúng **16,67 ms**, FPS tức thời xấp xỉ bao nhiêu?
2. Android P95 = **37,0 ms**, budget **33,3 ms**. Vượt ngưỡng bao nhiêu ms, bao nhiêu phần trăm trên budget? Có được suy chắc chắn lỗi do CPU AI không?
3. Có **200** test sessions Android, **2** sessions có crash. Tính crash-free rate và kết luận so với ≥99,5%.
4. Windows chạy **200** sessions không crash. Tỷ lệ mẫu là bao nhiêu? Có thể tuyên bố tỷ lệ crash thật là 0% với mọi người chơi không?
5. Một checklist có **30 gate**, 29 PASS, 1 FAIL do save corrupt P0. Tỷ lệ PASS bao nhiêu? Release có GO được không?
6. Một bug VFX đẹp nhưng optional ở một cảnh hiếm, có workaround; sau khi QA xác minh không ảnh hưởng core loop, nó có thể thuộc severity nào? Những trường waiver nào bắt buộc?
7. Sau sửa Web CORS ở origin, CDN cache còn giữ header cũ. QA vẫn thấy lỗi. Cần đo gì trước khi đánh bug Fixed?
8. Một asset `PFB_Enemy` có component Missing Script; nó chỉ xuất hiện khi load Addressables remote ở Arena 2. Có thể dựa vào test scene Boot để ký RC-025 không?
9. Android build Release có P95 37 ms; Development Build có P95 42 ms. Có thể dùng Development Build trực tiếp để tuyên bố release tốn 42 ms không? Cần thêm gì?
10. Một staged rollout giả định từ 5% → 25% → 100%. Ở 5% phát hiện spike crash-free giảm dưới ngưỡng. Cần làm gì và vì sao “rollback App Store binary ngay lập tức” không phải phương án luôn khả dụng?
11. Save V1→V2 cần chuyển `level=4` và inventory **2 items**; sau nâng cấp UI hiển thị level=4 nhưng inventory chỉ còn **1 item**. Test status và severity nên là gì?
12. QA test localization tiếng Việt PASS trên Windows nhưng Android có ô vuông thay chữ “Đồng ý”. Đây là thiếu sót ở nhóm gameplay, content hay technical? Cần thu bằng chứng nào?

### Tự đối chiếu

- **1:** Headroom `16,7−16,1=0,6 ms`; `1000/16,67≈60 FPS`. Cần thêm P99 và frame pacing, không suy từ P95 đã ổn mọi frame.
- **2:** Vượt `37,0−33,3=3,7 ms`, tỷ lệ `3,7/33,3×100≈11,11%`. **Không** quy nguyên nhân CPU AI khi chưa có CPU/GPU Timeline/markers.
- **3:** `(200−2)/200×100=99%` → **FAIL**, thấp hơn ≥99,5% **0,5 điểm phần trăm**. Mẫu 200 chưa đủ để tuyên bố tỉ lệ thực.
- **4:** `200/200=100%` trong mẫu, không bảo đảm population crash-free 100%; cần live Diagnostics, device mix và confidence/volume phù hợp.
- **5:** `29/30×100≈96,67%` nhưng **NO-GO** vì một P0 không được bù bằng số PASS khác.
- **6:** Có thể **P2** (hoặc P3 nếu hầu như chỉ mỹ thuật) sau đánh giá. Waiver ghi issue ID, tác động/device, workaround, owner, người phê duyệt, deadline/sprint và kế hoạch theo dõi.
- **7:** Kiểm **response headers thật từ CDN**, Network/Console, cache status, URL hash/version, invalidation/purge, browser profile cold. Không chỉ nhìn cấu hình origin.
- **8:** **Không**. Phải load prefab/scene remote đúng target/catalog, kiểm không missing component trong Player, test Arena 2 và regression asset dependencies.
- **9:** **Không**. Development Build/Profiler có overhead; đo trên Player/thiết bị với chế độ/quality/settings nhất quán, đối chiếu Release smoke và GPU/native tools khi phù hợp.
- **10:** **Dừng mở rộng rollout**, điều tra alert với build ID, xử lý kill switch cho tính năng phù hợp hoặc hotfix; rollback binary mobile store **không luôn tức thời** và còn data/schema compatibility.
- **11:** **FAIL**, có thể **P0** vì mất dữ liệu tiến độ. Không đánh PASS vì level vẫn đúng; phải kiểm toàn bộ schema/migration và bản backup.
- **12:** Có yếu tố **content** (font/glyph/localization) và **technical** (TMP atlas/platform asset import). Ghi build ID/device/OS/locale, ảnh màn hình, font asset/glyph coverage và log, rồi sửa/kiểm Player Android.

## 16. Ra mắt từng đợt, theo dõi và phương án dừng

### 16.1. Phân biệt rollout, hotfix, rollback và kill switch

| Chiến lược | Ý nghĩa | Cần kiểm soát |
| --- | --- | --- |
| **Staged rollout** | Mở bản mới cho một phần người chơi, đo trước khi mở rộng | Store/CDN policy, sample, ngưỡng dừng và ownership |
| **Hotfix** | Tạo một build/content version mới sửa lỗi | Regression, signing, store review và versioning |
| **Rollback** | Đưa người chơi về phiên bản hoặc dữ liệu trước | Platform hỗ trợ hay không, save schema backward compatibility |
| **Remote Config kill switch** | Tắt tính năng được thiết kế có feature flag, không cần binary mới | Client phải đã hỗ trợ flag, có default an toàn và server authority |

Unity **Remote Config** hỗ trợ feature flags/campaign overrides/staged rollout khi được tích hợp đúng. Nhưng **kill switch không thể sửa mã crash nằm trong quá trình boot trước khi đọc config**, cũng không được dùng để bỏ qua xác thực server hoặc làm dữ liệu kinh tế không nhất quán. Đối với mobile store, cập nhật/rollback binary có thể cần review, người chơi giữ bản cũ và save schema đã di chuyển một chiều; đừng hứa rollback ngay như thay một web file.

### 16.2. Theo dõi sau phát hành

**Theo phiên bản/build ID**, kiểm tra:

- Crash-free users và **crash-free sessions** (không trộn mẫu số), ANR/freezes, stack traces có symbols.
- Startup/load time P50/P95/P99, frame-time/device breakdown, RAM pressure.
- Tỷ lệ chuyển từ menu → bắt đầu game → qua tutorial → kết thúc Arena.
- Rate của Save/Cloud Save failure, Addressables CDN errors, auth timeout, purchase failure nếu có.
- Phản hồi support/đánh giá có phân tách device/locale/build.

**Privacy trước telemetry:** trong Unity **6.2 trở lên với Analytics SDK 6.1 trở lên**, theo tài liệu Unity có **Developer Data framework / `EndUserConsent`** để quản lý consent; SDK cũ dùng cách gọi khác như `StartDataCollection`. Khi dùng Diagnostics/Analytics, phải thiết lập **chính sách consent, thông báo, retention, xóa dữ liệu** theo SDK, khu vực và luật áp dụng. Không thu ID/PII hay stack traces chứa secret quá mức cần thiết. Không tự động coi “đã liên kết Unity Cloud project” là người chơi đã đồng ý Analytics.

### 16.3. Runbook khi có cảnh báo

```text
Alert: Crash / ANR / Save data loss / CDN failure
   │
   ▼
Xác định buildId, player/content version, platform, phạm vi
   │
   ▼
Severity P0/P1? → PAUSE rollout và kích hoạt incident owner
   │
   ▼
Phân tách source: binary / remote bundle / backend / device / save
   │
   ▼
Mitigate:
  - kill switch feature đã hỗ trợ
  - CDN/catalog rollback an toàn theo content version
  - hotfix binary/store nếu cần
  - server-side freeze/recovery cho dữ liệu quan trọng
   │
   ▼
Xác minh bằng staging/regression + live metrics
   │
   ▼
Tài liệu hóa incident, nguyên nhân, action items
```

**Lưu ý quan trọng:** Nếu migration save đã ghi version mới không thể đọc bằng binary cũ, **rollback client có thể khiến người chơi mất khả năng load save**. Bởi vậy mỗi plan rollback phải có **schema compatibility matrix** và bản backup/recovery policy, không chỉ một nút “revert deploy”.

## 17. Những lỗi checklist thường mắc và cách khắc phục

| Sai sót | Hệ quả | Khắc phục |
| --- | --- | --- |
| Checklist toàn câu “đã kiểm tra” không có tiêu chí | Không biết PASS dựa trên gì | Ghi steps, acceptance, owner, evidence và build ID |
| “90% mục đã PASS nên GO” | Một P0 có thể bị che bởi nhiều mục nhỏ | Gate bắt buộc độc lập, P0/P1 chặn |
| Dùng video/test từ RC cũ | Bỏ sót regression sau asset/code đổi | Mỗi RC/version có bộ bằng chứng và retest mới |
| Chỉ chơi trong Unity Editor | Bỏ lỗi platform input/graphics/permissions | Test Player trên device/browser thật |
| Chỉ đo FPS trung bình | Che stutter/thermal spikes | P95/P99 frame time, profiler CPU/GPU |
| Chỉ kiểm BuildReport Succeeded | Asset missing/corrupt save/CDN vẫn có thể lỗi | Smoke/E2E data/network trên Player |
| Quên old-save migration | Update phá tiến độ người chơi | Fixture từ bản đã phát hành, upgrade path và backup |
| Tất cả testers dùng cùng máy high-end | Không có coverage low-end | Device matrix, công khai lỗ hổng kiểm thử |
| Sửa content sau freeze không tạo RC mới | Không biết bản đã được test là bản nào | Chốt artifact hash, content catalog và rerun regression |
| Quá tin Addressables Analyze Fix | Có thể chuyển dependencies không mong muốn | Review kết quả từng rule/asset trước khi fix |
| Bỏ lỗi P2 mà không ghi waiver | Hậu quả không ai chịu trách nhiệm | Owner, deadline, impact, mitigation được ký |
| Giới hạn Web lấy từ kích thước tải xuống | Không phản ánh peak memory/texture | Browser DevTools + Unity Memory Profiler |
| Nâng cấp app nhưng không thử network offline | Infinite loading/hang | Offline/timeout/cancel/retry scenarios |
| Dùng Cloud Diagnostics cũ theo mọi Unity 6 | Không đúng mặc định/đường thu thập | Kiểm Unity 6.2+/Diagnostics dashboard và package |
| Telemetry chứa token hoặc chưa có consent | Rủi ro privacy/bảo mật | Redaction, consent SDK phù hợp, data retention |
| Release không có rollback/incident owner | Không biết làm gì khi rollout lỗi | Runbook, stop thresholds, kill switch/hotfix drill |
| Rollback binary nhưng schema save đã đổi | Bản cũ có thể không đọc save | Compatibility matrix, migration/recovery, thử giả lập |

## 18. Tổng kết và nguồn tài liệu chính thức

**Một bản game Unity hoàn thiện là bản đã được chứng minh hoàn thiện trong phạm vi phát hành**, chứ không chỉ là một project chạy được ở Editor.

1. **Đặt tiêu chí và owner trước khi test:** mỗi mục có ID, scope, acceptance, evidence và trạng thái.
2. **Kiểm core gameplay:** new/continue, input, combat, objective, pause, save, failure/reconnect, không softlock.
3. **Kiểm nội dung:** art/VFX/shader/animation/audio/localization, asset references, Addressables, giấy phép và store listing.
4. **Kiểm kỹ thuật:** build/profile, device runtime, save migrations, network, performance/memory/crash và privacy/security.
5. **Dùng gate có mức độ:** P0/P1 hoặc gate bắt buộc chưa PASS → No-Go, bất kể tỷ lệ checkbox đã tick.
6. **Tự động hóa phép kiểm lặp lại** bằng Editor audit, Unity Test Framework và CI; vẫn cần Player/device QA.
7. **Trước và sau phát hành:** khóa release candidate, ký Go/No-Go, triển khai từng đợt khi phù hợp, giám sát Diagnostics/metrics, sẵn sàng dừng/hotfix/rollback có xét compatibility.

### Tài liệu chính thức của Unity

- [Unity 6.3 — Introduction to building: Release vs Development Builds](https://docs.unity.com/en-us/engine/6000.3/manual/building-and-publishing/building-introduction)
- [Unity 6.3 — Build Profiles: độc lập theo platform và configuration](https://docs.unity.com/en-us/engine/6000.3/manual/building-and-publishing/build-settings/build-profiles)
- [Unity 6.3 — Build Profiles Profiler settings](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/profiler/profiling-applications/build-settings-reference)
- [Unity 6.3 — Unity Test Framework chạy trong Editor hoặc Player](https://docs.unity.com/en-us/engine/6000.3/manual/programming-environment/test-framework-introduction/running-tests)
- [Unity 6.0 — Unity Profiler introduction](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/profiler/introduction)
- [Unity 6.3 — Profiling Web builds](https://docs.unity.com/en-us/engine/6000.3/manual/platform-specific/webgl/building-distribution/web-profile)
- [Addressables 2.9 — Analyze dependencies, resources và bundles](https://docs.unity.cn/Packages/com.unity.addressables@2.9/manual/analyze-addressables-window-reference.html)
- [Unity Dashboard — Diagnostics: crashes, exceptions, ANR](https://docs.unity.com/en-us/cloud/developer-data/diagnostics)
- [Unity Cloud — Migration from deprecated Cloud Diagnostics](https://docs.unity.com/en-us/cloud-diagnostics/migration)
- [Unity Remote Config — Feature flags và staged configuration](https://docs.unity.com/en-us/remote-config)
- [Unity Analytics — Player consent và data privacy by SDK version](https://docs.unity.com/en-us/analytics/privacy-and-consent/manage-data-privacy)
- [Unity Analytics — 6.2+ Developer Data consent / earlier SDK behavior](https://docs.unity.com/en-us/analytics/get-started/get-started)
- [Unity PlayerSettings.bundleVersion — version chuỗi ở runtime](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityeditor/playersettings/bundleversion)
