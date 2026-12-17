# Nâng cấp Unity hoặc package trên nhánh kiểm thử có kế hoạch quay lại

Nâng cấp **Unity Editor**, **render pipeline** hoặc một package như **Input System**, **Addressables** hay **Netcode for GameObjects** có thể sửa lỗi, bổ sung tính năng và tăng khả năng hỗ trợ thiết bị mới. Nhưng cùng lúc, project có thể phải reimport hàng nghìn asset, thay đổi serialized data của scene/prefab, lỗi API C#, khác shader hoặc không còn đọc được save cũ. Nếu cả nhóm nâng cấp ngay trên nhánh chính rồi mới phát hiện lỗi vào cuối tuần, việc quay về phiên bản trước không còn đơn giản là chọn một Editor cũ trong Unity Hub.

Bài thuộc chương **Cộng tác và CI** của module **GAME_UNITY**: phát triển và phát hành game bằng Unity với scene, GameObject/prefab, C#/`MonoBehaviour`, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là thiết lập **một nhánh thử nâng cấp có thể tái lập**, thu thập bằng chứng qua CI và Player build, đồng thời có **phương án quay lại được diễn tập trước khi merge hoặc phát hành**. Các hướng dẫn dùng quy trình Unity phổ biến nhưng không gắn cứng vào một phiên bản/package cụ thể: tính tương thích, API và công cụ build phải được xác nhận bằng release notes, package dependencies và bản Unity mà dự án chọn.

## 1. Nâng cấp là một thay đổi hệ thống, không chỉ thay số phiên bản

Phải phân biệt ít nhất ba phạm vi thay đổi:

| Phạm vi | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| **Unity Editor/engine** | Chuyển sang một bản Unity LTS/update khác | C# compiler/runtime, asset import, scene serialization, native player, rendering, build pipeline |
| **Package** | Update Input System, Cinemachine, Localization, Addressables, NGO hoặc XR Interaction Toolkit | API/namespace, package dependencies, prefabs, input bindings, asset catalogs, network protocol |
| **Toolchain/phân phối** | Android SDK/NDK/Gradle/JDK, Xcode, IL2CPP, CI agent, WebGL server | Ký/phát hành, SDK/OS compatibility, native plugins, content compression, signing, reproducibility |

Một lần nâng cấp có thể kéo theo thay đổi **gián tiếp**: Unity package manager chọn dependency mới, một shader do URP version khác xử lý, plugin Android đòi Gradle/Java khác, hoặc managed code stripping của Player làm lộ lỗi không thấy trong Editor.

**Không ghép một loạt tối ưu gameplay, thay asset và đổi Unity version vào cùng một commit lớn.** Khi lỗi xuất hiện, team cần biết nó đến từ Editor mới, package mới hay một thay đổi gameplay độc lập. Nếu bản Editor đòi nâng package theo quan hệ phụ thuộc, ghi thành **một nhóm thay đổi bắt buộc**, không giả vờ chúng độc lập hoàn toàn.

### 1.1. Vì sao “mở project bằng Editor cũ” không phải rollback đáng tin?

Một số phiên bản Unity có thể **nâng cấp serialized assets, scene, prefab, settings và import data** ngay khi mở/ghi lại project. Editor cũ không bảo đảm hiểu format mới hoặc phục hồi mọi thay đổi. Vì vậy:

- Nguồn quay lại là **commit/tag/bản sao sạch trước nâng cấp**, không phải việc đổi mục Editor Version trong Hub rồi mở tiếp **cùng thư mục đã bị chuyển đổi**.
- `Library` chứa cache/import artifacts có thể xây dựng lại; không dùng nó làm backup thay cho `Assets`, `Packages` và `ProjectSettings`.
- Dữ liệu runtime đã ghi bằng **save schema mới** hoặc state backend mới cần kế hoạch tương thích riêng; Git revert không khôi phục được tài khoản/số dư thực trên máy người chơi.
- Artifact cũ phải được lưu theo **đúng môi trường build** (Editor, toolchain, signing configuration, package resolution), để có thể tái tạo bản trước nếu cần.

**Quy tắc vận hành:** nhánh nâng cấp là sandbox; nhánh phát hành ổn định vẫn có thể được build và sửa lỗi độc lập trong suốt đợt thử.

## 2. Chốt baseline trước khi tạo nhánh

Mục tiêu là biết **trạng thái tốt cuối cùng** để so sánh. “Project hiện chạy trên máy tôi” chưa đủ.

### 2.1. Baseline nên ghi những gì?

| Nhóm | Bằng chứng tối thiểu | Tại sao cần |
| --- | --- | --- |
| **Nguồn** | Commit SHA, tag mốc, cấu trúc branch, tình trạng chưa commit | Có điểm khôi phục chính xác |
| **Engine** | Unity Editor version từ project, Hub/editor module cần cài | CI và đồng nghiệp dùng cùng môi trường |
| **Packages** | Các dependency trực tiếp và resolved dependencies/lock state | Reproduce đúng graph, phát hiện package tự đổi |
| **Assets** | Scene/prefab, `.meta` GUID, import settings, Addressables catalog/build layout | Tránh mất reference và thay đổi đóng gói ngoài ý muốn |
| **Build** | Platform, scripting backend, CPU architecture, target graphics API, compression, strip/IL2CPP options | So đúng build variant |
| **Tests** | Edit Mode, Play Mode, smoke trên Player, test save/scene/UI/input | Chứng minh tính đúng đã có từ bản gốc |
| **Performance** | p50/p95 frame, memory peak, startup, loading, app size trên máy đại diện | Không nhầm regression với vốn dĩ baseline đã chậm |
| **Release** | Build ID, artifact checksum, ký bởi pipeline nào, lịch phát hành | Còn cách phân phối/đối chiếu bản ổn định |

Trong Unity, các tệp thường cần được quản lý bởi source control gồm **`Assets/`**, file **`.meta`**, **`Packages/manifest.json`**, **`Packages/packages-lock.json`** (nếu pipeline dùng lock file), các cấu hình trong **`ProjectSettings/`** và các script CI/build có liên quan. Vị trí cấu hình Editor project version thường là **`ProjectSettings/ProjectVersion.txt`**.

**Không commit** thư mục `Library`, `Temp`, log runtime lớn hoặc các sản phẩm build tạm chỉ để “giữ phiên bản”. Với asset lớn, cấu hình **Git LFS hoặc hệ quản lý binary phù hợp** và xác nhận file pointers thực sự tải được trên CI; chỉ có `.meta` mà thiếu binary asset sẽ làm project hỏng.

### 2.2. Chuẩn hóa serialization và cách merge

Trong Unity Editor, dự án cộng tác thường dùng **Visible Meta Files** và **Force Text** cho serialization của tài nguyên hỗ trợ YAML, để version control theo dõi GUID và có khả năng review diff. Các thiết lập thuộc **Version Control/Asset Serialization** trong Project Settings có thể thay đổi vị trí theo Editor version.

- `.meta` chứa thông tin định danh/import settings. **Không xóa rồi để Unity tự tạo GUID mới** cho asset vẫn còn được prefab/scene tham chiếu.
- Prefab/scene serialized text có thể được merge, nhưng **merge sạch về mặt dòng** chưa bảo đảm object graph hợp lệ. Cần mở scene, kiểm missing scripts/references và chạy Play Mode.
- Dữ liệu binary như PSD/FBX/audio thường không thể merge bằng ba chiều như C#; dùng LFS, lock hoặc quy tắc chủ sở hữu theo team.
- Công cụ **UnityYAMLMerge/Smart Merge** có thể hỗ trợ các tài nguyên serialized tương thích, nhưng vẫn phải review kết quả.

Đặt quy tắc **đóng băng thay đổi prefab/scene có rủi ro cao** trong thời gian chạy migration, hoặc yêu cầu đồng nghiệp phối hợp qua một luồng PR rõ. Đừng cherry-pick hàng loạt thay đổi scene từ nhánh khác trong lúc Unity đang rewrite serialization rồi coi conflict count thấp là an toàn.

### 2.3. Baseline ở thiết bị đích

Ví dụ game `SkyHarbor` đang phát hành trên Windows, Android và iOS, có Lobby, Arena, save game, UI, âm thanh và một prefab người chơi co-op. Mẫu phép đo trước khi nâng cấp:

| Mục tiêu | Chỉ số nên chụp | Lý do |
| --- | --- | --- |
| Android máy tầm trung | P95 frame ở Arena, peak memory, cold start, save/load | Phát hiện regression mobile và mất tiến trình |
| Windows | Build/launch, bàn phím–tay cầm, đồ họa, âm thanh | Phát hiện API/input/shader thay đổi |
| iOS | Build Xcode, ký bằng CI hợp lệ, launch/upgrade trên thiết bị | Phát hiện toolchain và data-container regression |
| WebGL (nếu hỗ trợ) | Build/load, Brotli headers, browser input/audio và cache | Editor không đại diện browser/player |
| Multiplayer (nếu có) | Host + remote Client, server approval, shared state, reconnect | Phát hiện khác protocol và serialization |

Các target không thuộc phạm vi sản phẩm **không cần đưa vào gate vô ích**. Nhưng mọi target định phát hành đều phải có cách build và smoke test trước khi chấp nhận nâng cấp.

## 3. Định nghĩa “đạt” và “quay lại” trước khi thử

Một bản nâng cấp không chỉ cần **compile PASS**. Phải có **ngưỡng chấp nhận** và **điều kiện dừng** mà QA, programmer và producer đều biết trước.

Ví dụ **tiêu chí do nhóm giả định**, không phải ngưỡng của Unity:

- **Build:** Windows, Android Release và iOS pipeline đều biên dịch; không có missing packages hoặc native linker failure.
- **Nội dung:** ba scene bắt buộc mở được, không có missing prefab component, shader hồng hoặc font/glyph bị mất.
- **Dữ liệu:** save từ bản cũ có **3 màn đã mở và 20 pha lê** khi nâng cấp vẫn phải giữ chính xác, không cộng/trừ sai.
- **Performance:** Android P95 Arena **≤ 33,3 ms**, bộ nhớ đỉnh **≤ 800 MB**, không tăng crash rate theo test.
- **Network:** client/server dùng cùng protocol được chấp nhận; không cho client cũ có schema bất tương thích vào trận mới.
- **Release:** có artifact reproducible và kế hoạch rollback; chưa đạt gate thì **không merge** lên nhánh release.

Các số **33,3 ms, 800 MB, 3 màn/20 pha lê** là ví dụ học tập; nhóm thực phải đặt ngân sách theo **thiết bị đích, đồ họa, FPS target, lịch sản phẩm** và phân bổ đủ mẫu.

### 3.1. Bảng quyết định có thể kiểm chứng

| Tình huống | Quyết định |
| --- | --- |
| Editor mới và package graph resolve tốt, test/build/QA PASS | Có thể đề xuất merge sau review |
| Một target không thể build | BLOCK; sửa toolchain/package hoặc quay lại nhánh ổn định |
| Mất GUID/prefab/scene reference | BLOCK; phục hồi dữ liệu, không coi “Editor vẫn mở” là PASS |
| Save migration làm mất item/tiến trình | BLOCK; không rollout, sửa migration và test bản sao dữ liệu cũ |
| p95 tăng vượt ngân sách trên máy đại diện | BLOCK; profile CPU/GPU/GC trước khi đổi giả thuyết |
| Một dependency chỉ tương thích sau khi nâng SDK/NDK ngoài kế hoạch | Đánh giá lại phạm vi, ghi thay đổi mới và rerun gates |
| CI PASS nhưng Player crash trên thiết bị đích | BLOCK; CI chỉ là một phần của bằng chứng |
| Bản đã tới production và bị lỗi | Theo playbook release: dừng rollout, hotfix/restore service tương thích, không chỉ Git revert |

**Cần có người quyết định:** một kỹ sư giữ upgrade branch, một reviewer hoặc tech lead phê duyệt thay đổi API/asset, QA xác nhận target thiết bị, release owner quyết định gate/rollback. Đây là phân công mẫu; nhóm nhỏ có thể gộp vai trò nhưng vẫn cần chữ ký trách nhiệm.

## 4. Quy trình trên nhánh thử: một thay đổi, một bằng chứng

### 4.1. Tạo nhánh từ điểm tốt đã được xác minh

Ví dụ tên nhánh:

```text
main / release-stable
   │ tag: unity-baseline-tested
   └── upgrade/editor-and-packages-lab
         ├─ Commit A: Unity Editor/ProjectVersion + thay đổi bắt buộc
         ├─ Commit B: cập nhật package graph + lock state
         ├─ Commit C: sửa API/asmdef/import và tests
         └─ Commit D: ghi bằng chứng CI, Player QA/decision
```

Tổ chức commit theo **thay đổi có thể hiểu**: nếu package bắt buộc nâng cùng Editor và không tách build được thì nêu rõ tương quan. Không nên tạo commit “Fix everything” chứa asset resave, plugin nâng version, UI redesign và save migration mà không có giải thích.

Một quy trình Git minh họa cho đồng nghiệp **đã kiểm tra working tree sạch**:

```text
git status
git switch main
git pull --ff-only
git switch -c upgrade/unity-lab
git status
```

Đây là **lệnh ví dụ**, không phải yêu cầu chạy tự động trong bài. Trong repo có protected branch, submodules/LFS hoặc thay đổi chưa commit, cần quy trình riêng. **Không dùng `git reset --hard` để “quay lại nhanh” khi chưa sao lưu**; thao tác đó có thể mất công việc local của thành viên.

### 4.2. Nâng Unity Editor theo nhịp kiểm soát

1. Kiểm tra release notes, **upgrade guide** và trang tương thích của Editor/Packages, render pipeline và plugin native đối với **target version cụ thể**.
2. Đảm bảo phiên bản Editor cũ vẫn sẵn sàng tại môi trường build ổn định; cài Editor mới và các build modules đúng target qua quy trình team.
3. Tạo nhánh thử sạch; mở project **bằng Editor mới trên working copy của nhánh ấy**, chờ asset reimport kết thúc.
4. Nếu Unity yêu cầu conversion/reserialization, ghi lại cảnh báo và diff; **không nhấn “save all” vô thức trên hàng trăm scene** trước khi biết phạm vi.
5. Chạy Editor compilation, xem Console và Package Manager có unresolved dependencies/compilation errors không.
6. Kiểm tra những file Unity đã sửa: `ProjectVersion.txt`, package manifest/lock, ProjectSettings, scene/prefab/assets. Thay đổi ngoài dự tính phải được giải thích.
7. Sửa lỗi compile theo **tài liệu version hiện tại**, không chỉ bọc mọi đoạn bằng `#if` để cho compiler im lặng.
8. Chạy Edit Mode/Play Mode trước, rồi Player build theo ma trận; **chỉ sau** khi có baseline/QA PASS mới đề xuất merge.

**Thay Editor mới có thể làm project import chậm lần đầu**. Đừng coi thời gian reimport của local Library lần đầu là bằng chứng runtime game chậm; đo Player cold start riêng.

### 4.3. Nâng package từng nhóm để dễ khoanh vùng

Ví dụ project có `Input System`, `Cinemachine`, `Addressables`, `URP` và `NGO`:

| Nhóm thay đổi | Kiểm tra riêng ngay sau nâng |
| --- | --- |
| **Input System** | Action assets, binding, control schemes, UI Input Module, tay cầm/touch, PlayerInput lifetime |
| **Cinemachine** | Camera rigs, follow/aim, damping và script references; khác API của các major version |
| **URP/HDRP** | Render pipeline asset, renderer features, shader compatibility, lighting/postprocessing và quality tiers |
| **Addressables** | Build content, bundle dependencies, catalogs, remote update và cache trên máy đang cài bản trước |
| **NGO/Transport** | NetworkManager init đúng một lần, prefabs, RPC/NetworkVariable serialization, approval, client/server protocol |
| **Localization** | String/Asset Tables, font, voice, fallback, scene unload/reload |
| **Native plugin/SDK** | Android/iOS build, manifest merge, linker, signing; không thử thay thế bằng Editor Play Mode |

**Khuyến nghị kỹ thuật:** chọn một nhóm package, chạy những gate nhanh nhất có liên quan, commit khi ổn định; sau đó mới chuyển nhóm khác. Nếu constraints yêu cầu update một cụm packages cùng lúc, ghi rõ **dependency cohort** và chạy integration test cho cả cụm.

Không chỉnh riêng `packages-lock.json` bằng tay để ép một transitive dependency nếu Package Manager không chấp nhận đồ thị ấy. Đồng thời không xóa lock file để “sửa lỗi resolve” mà không ghi hậu quả reproducibility. Phải xem resolved versions, declared constraints, scoped registries và registry/network permission nếu có.

## 5. Kiểm soát version và không làm mất dữ liệu serialized

### 5.1. Những tệp cần được review sau upgrade

| Nhóm thay đổi trong PR | Vì sao cần soi |
| --- | --- |
| `ProjectSettings/ProjectVersion.txt` | Editor version của project đã thay |
| `Packages/manifest.json` + `packages-lock.json` | Dependency trực tiếp và transitives đã resolve |
| `.asmdef`/`.asmref` và source C# | References, define constraints, conditional compilation, API compatibility |
| Scene/prefab YAML và `.meta` | Migration serialization, GUID, overrides, missing scripts |
| Graphics/Quality/URP Renderer assets | Shader/rendering pipeline và chất lượng theo thiết bị |
| InputActions assets | Binding GUID/action maps/control schemes/UI navigation |
| Addressables settings/groups/catalog config | Bundles local/remote, dữ liệu tải và update |
| Build/CI scripts | Build options, scripting backend, args, toolchain và test job |

**Không đánh giá chỉ bằng số lượng file thay đổi**: một commit reserialize 600 prefab có thể hợp lệ trong upgrade lớn, nhưng cần thiết kế một lượt kiểm asset đủ rộng. Ngược lại, chỉ có một thay đổi `ProjectVersion.txt` mà package graph không ổn thì vẫn không thể coi là nâng cấp hoàn chỉnh.

### 5.2. GUID và prefab variants

Một texture không còn tìm thấy trong scene có thể đến từ việc sửa/xóa `.meta`, đổi path, import settings hoặc prefab override bị mất. Khi phát hiện:

1. Kiểm Missing Script/Missing Reference trong scene và prefab variants.
2. So GUID và các override trước–sau trong diff (không phải chỉ tên file).
3. Mở những scene bắt buộc, spawn object, chơi qua animation/audio/VFX/physics.
4. Kiểm platform import overrides vì Editor có thể hiện texture đẹp nhưng Android nén khác.
5. Nếu phải phục hồi, lấy **nguồn asset + .meta từ commit baseline**, không tạo lại mới rồi gán tên trùng.

Một prefab tham chiếu shader hoặc asset chỉ có trong Addressables bundle remote có thể trông ổn trong Editor nhưng fail khi Player tải catalog cũ. Vì vậy gate phải có **content-update test** và test cả trường hợp chưa tải bundle mới.

### 5.3. Script serialization, IL2CPP và stripping

Nâng Unity/Packages có thể đổi cách package serialize type, thay namespace hoặc assembly. Trong scene, Missing Script có thể xảy ra dù tên class C# nhìn tương tự nếu assembly/reference thay đổi. Những kiểu dữ liệu JSON tự viết bằng reflection hoặc generic serializer có thể khác giữa Mono Editor và IL2CPP AOT Player.

Không vội chữa bằng cách giảm toàn bộ managed stripping xuống thấp nhất vĩnh viễn. Trước tiên tìm:
- Kiểu/assembly nào bị remove/rename?
- Có cần migration attribute như `FormerlySerializedAs` cho **field rename** hay không? Thuộc namespace `UnityEngine.Serialization`; không sửa được mọi thay đổi kiểu/phương thức tự động.
- Có reflection/AOT/serializer custom nào cần cấu hình bảo tồn metadata đúng chỗ?
- Có asset/package đang được dùng nhưng assembly definition reference chưa khai báo?
- Có Scene/Prefab/Addressables asset được build với format mới mà bản cũ phải đọc không?

**Không giả định Editor không lỗi = IL2CPP pass.** Những lỗi native build/link/AOT hoặc stripping chỉ lộ khi tạo/chạy Player phù hợp.

## 6. Xây pipeline CI cho nhánh nâng cấp

CI nên cho phép **chạy hai đường độc lập**: nhánh ổn định dùng Editor/packages cũ và nhánh upgrade dùng Editor/packages mới. Nếu cả hai cùng sửa một build agent không cách ly, baseline có thể bị nhiễm.

### 6.1. Các gate theo thứ tự chi phí

```text
Push/PR upgrade branch
   │
   ├─ G0: source/manifest/lock, secrets & diff review
   │
   ├─ G1: clean checkout + exact Unity Editor + packages resolve
   │
   ├─ G2: C# compile + Edit Mode tests
   │
   ├─ G3: Play Mode scene/prefab/save smoke
   │
   ├─ G4: Player build cho các target đang phát hành
   │
   ├─ G5: smoke trên device/browser, upgrade old save,
   │        input/audio/render/Addressables/network
   │
   └─ G6: performance + artifact trace + reviewer approval
                           │
                  PASS tất cả gate?
                    ├─ Không → sửa nhánh / rollback
                    └─ Có    → PR review / merge có kiểm soát
```

Đừng đặt bài kiểm tra tốn nhiều giờ trên thiết bị trước khi compile C# còn lỗi. Ngược lại, không được bỏ device test chỉ vì “CI xanh” trên Edit Mode. Nếu team không có device farm, phải có một **bước QA thủ công bắt buộc** với log/artifact trước khi release, không tự đánh dấu là tự động PASS.

### 6.2. Pin môi trường build

Một bản build có thể bị thay đổi dù code commit giống nhau nếu CI dùng:
- Unity Editor **không đúng patch version**;
- Package registry trả dependency khác vì manifest/lock state không cố định;
- Android SDK/NDK/JDK/Gradle hoặc Xcode khác, đặc biệt với plugin native;
- Các scripting define symbols, backend Mono/IL2CPP, architectures, compression, quality settings khác;
- Addressables content build không thuộc cùng revision;
- Biến môi trường, secrets/signing configuration thiếu hoặc runner cache bị lỗi.

Ghi trong CI artifact metadata: **commit, Unity version, package graph digest, target, build options, toolchain version, test results và checksum**. Giữ secrets trong secret manager/CI secure variables; log **nhãn chứng chỉ/signing profile**, không xuất private keys, passwords hoặc keystore.

**Cache CI:** Library/import cache có thể giúp giảm thời gian, nhưng cache key phải gắn với Editor version, target và các đầu vào quan trọng. Có thể chạy **một clean build không cache** làm kiểm chứng tính tái lập, tránh một build “pass vì cached asset cũ”.

### 6.3. Lệnh CI minh họa, không phụ thuộc vendor

Ví dụ dưới đây mô tả các bước do CI runner thực thi bằng **đường Editor đã pin**. Tên executable, đường dẫn và arguments cho platform cụ thể phải thay theo máy chạy/Unity version; không chạy từ một terminal ngẫu nhiên trên project của đồng nghiệp:

```text
# Stage EditMode: cú pháp batchmode phổ biến của Unity
<UnityEditorExecutable> -batchmode -nographics -quit
    -projectPath "<checked-out-upgrade-project>"
    -runTests -testPlatform editmode
    -testResults "<artifact-directory>/editmode.xml"
    -logFile "<artifact-directory>/editmode.log"

# Stage PlayerBuild: dùng build script Editor-only của team
<UnityEditorExecutable> -batchmode -nographics -quit
    -projectPath "<checked-out-upgrade-project>"
    -executeMethod BuildAutomation.BuildAndroidRelease
    -logFile "<artifact-directory>/android-build.log"
```

Dòng `BuildAutomation.BuildAndroidRelease` là **method do project tự cung cấp**, không phải hàm Unity có sẵn. Một số test/build workflows và `-nographics` có giới hạn hoặc yêu cầu môi trường graphics riêng: CI phải đối chiếu cách chạy được hỗ trợ bởi **Editor/version và target**. Nếu Play Mode test cần rendering hoặc thiết bị vật lý, dùng runner phù hợp, không ép mọi việc vào headless.

Mọi job cần lưu **exit code, test XML, Editor.log/build log, artifact và report**. Không coi log có chữ “Completed” là build thành công nếu process trả mã lỗi; CI phải kiểm cả trạng thái job và output.

## 7. Ví dụ C#: gate kiểm tra project trước khi build

Đặt script **Editor-only** ở `Assets/Editor/UpgradePreflight.cs` hoặc Editor assembly. Nó kiểm project version theo kỳ vọng của **nhánh nâng cấp**, các scene bắt buộc đang bật và package ID tối thiểu. Ví dụ không sửa asset hay ghi dữ liệu nhạy cảm; chỉ cảnh báo/kết thúc sớm khi dấu vết môi trường sai.

### 7.1. Editor script minh họa

```csharp
using System;
using System.Linq;
using UnityEditor;
using UnityEditor.PackageManager;
using UnityEngine;

public static class UpgradePreflight
{
    // Giá trị mẫu; đồng bộ với file cấu hình CI của nhánh.
    private const string ExpectedEditorPrefix = "6000.";
    private static readonly string[] RequiredPackages =
    {
        "com.unity.inputsystem",
        "com.unity.addressables",
        "com.unity.netcode.gameobjects"
    };

    [MenuItem("Tools/Upgrade/Run Preflight")]
    public static void RunPreflight()
    {
        if (!Application.unityVersion.StartsWith(
            ExpectedEditorPrefix, StringComparison.Ordinal))
        {
            throw new InvalidOperationException(
                "Unexpected Unity Editor: " +
                Application.unityVersion);
        }

        string[] enabledScenes = EditorBuildSettings.scenes
            .Where(scene => scene.enabled)
            .Select(scene => scene.path)
            .ToArray();

        if (enabledScenes.Length == 0)
            throw new InvalidOperationException(
                "No enabled Player scenes in build settings.");

        string[] packageNames =
            PackageInfo.GetAllRegisteredPackages()
                .Select(package => package.name)
                .ToArray();

        foreach (string id in RequiredPackages)
        {
            if (!packageNames.Contains(id))
                throw new InvalidOperationException(
                    "Missing required package: " + id);
        }

        Debug.Log("[UpgradePreflight] Editor=" +
            Application.unityVersion +
            ", scenes=" + enabledScenes.Length +
            ", packages checked=" + RequiredPackages.Length);
    }
}
```

**Giới hạn và cách dùng:**

- `ExpectedEditorPrefix = "6000."` chỉ là **điều kiện giả định cho nhánh thử** trong ví dụ; không áp cho mọi game, không có nghĩa “Unity 6000 là phiên bản phải nâng”. Trong CI production, tốt hơn pin **full Editor version** do nhóm chọn và kiểm từ cấu hình/metadata nhất quán.
- `PackageInfo.GetAllRegisteredPackages()` trả package đã đăng ký trong Editor theo API hỗ trợ; script chỉ kiểm **ID hiện diện**, chưa xác nhận version range, dependency resolution quality hay license của package. Khi cần, kiểm cụ thể version và package lock bên ngoài script.
- Những package được liệt kê là **ví dụ cho game có Input System, Addressables, NGO**; nếu project không dùng multiplayer hoặc không dùng Addressables, **phải sửa danh sách theo sản phẩm**.
- `EditorBuildSettings.scenes` kiểm enabled scenes theo thiết lập được Editor version cung cấp; ở dự án dùng Build Profiles/Scene Lists khác, cần ánh xạ đúng active profile thay vì mặc định một danh sách chung.
- `MenuItem` chỉ để chạy tay. CI có thể gọi `-executeMethod UpgradePreflight.RunPreflight`; không gắn logic kiểm thử phức tạp vào `Awake` của scene runtime.
- Đây là **preflight nhanh**, không thay thế Edit Mode, Play Mode, Player build, package compatibility hay test thiết bị. Nó không tạo artifact hoặc chạy test giúp bạn.

Không dùng script này để thay đổi manifest/lock tự động, vì gate nên **đọc và đánh giá**, còn quyết định nâng package là công việc có review rõ trong PR.

## 8. Dữ liệu người chơi, multiplayer và content update khi nâng cấp

Đây là ba loại state **không nằm gọn trong Git revert**.

### 8.1. Save migration: giữ data trước khi sửa schema

Giả sử save cũ lưu `unlockedLevels = 3`, `crystals = 20`. Bản mới thêm tùy chọn **giảm chuyển động**. Một lỗi điển hình là thay một field hoặc khởi tạo object mới nhưng quên copy `crystals`, khiến người chơi còn 3 màn nhưng chỉ 10 hoặc 0 pha lê sau update.

Thiết kế rõ:
- Có **schema version** trong dữ liệu save, không phụ thuộc số Unity Editor version.
- Khi đọc save cũ, migrate qua các bước có version và validation; **không ghi đè save gốc trước khi biết bản mới hợp lệ**.
- Tạo backup hoặc write-to-temp + atomic replace theo khả năng filesystem, có recovery nếu crash lúc upgrade.
- Không dùng `PlayerPrefs` làm cơ chế xác nhận entitlement/purchase currency phía server; nếu crystal là tiền tệ có thẩm quyền backend thì migration phải tuân theo backend.
- Sau upgrade, test dữ liệu thật **trên bản sao an toàn**; không dùng hồ sơ duy nhất của người chơi QA làm vật thử rollback.

Ví dụ hàm chuyển đổi **thuần C#**, dễ unit test:

```csharp
public sealed class SaveV1
{
    public int UnlockedLevels;
    public int Crystals;
}

public sealed class SaveV2
{
    public int SchemaVersion = 2;
    public int UnlockedLevels;
    public int Crystals;
    public bool ReduceMotion;
}

public static class SaveUpgrade
{
    public static SaveV2 FromV1(
        SaveV1 oldData, bool defaultReduceMotion = false)
    {
        if (oldData == null ||
            oldData.UnlockedLevels < 0 ||
            oldData.Crystals < 0)
            throw new System.ArgumentException(
                "Invalid old save data.");

        return new SaveV2
        {
            SchemaVersion = 2,
            UnlockedLevels = oldData.UnlockedLevels,
            Crystals = oldData.Crystals,
            ReduceMotion = defaultReduceMotion
        };
    }
}
```

Hàm này chỉ chứng minh **copy đúng dữ liệu và thêm field**, không tự giải quyết JSON/binary serialization, checksum, save backup, cloud conflict hoặc ghi file nguyên tử. Nếu build đã lưu `SaveV2` xuống máy, **bản cũ không nhất thiết đọc được** nó; rollback production phải dùng **reader tương thích ngược** hoặc kế hoạch xử lý dữ liệu phù hợp.

### 8.2. Unit test cho phép nâng save

```csharp
using NUnit.Framework;

public sealed class SaveUpgradeTests
{
    [Test]
    public void MigrateOldSave_PreservesProgress()
    {
        var oldData = new SaveV1
        {
            UnlockedLevels = 3,
            Crystals = 20
        };

        SaveV2 newer = SaveUpgrade.FromV1(oldData);

        Assert.AreEqual(2, newer.SchemaVersion);
        Assert.AreEqual(3, newer.UnlockedLevels);
        Assert.AreEqual(20, newer.Crystals);
        Assert.IsFalse(newer.ReduceMotion);
    }

    [Test]
    public void InvalidOldSave_IsNotSilentlyAccepted()
    {
        var oldData = new SaveV1
        {
            UnlockedLevels = 3,
            Crystals = -1
        };

        Assert.Throws<System.ArgumentException>(
            () => SaveUpgrade.FromV1(oldData));
    }
}
```

Test migration thuần chỉ là tầng đầu: còn cần **test nâng cấp cài đặt thật** (không uninstall) với bản build cũ và bản mới, kiểm app identifier/data container, save schema, progress và cloud sync, trên Android/iOS/PC trong phạm vi phát hành. Chạy test sau khi app bị đưa về nền hoặc kill giữa ghi save cũng giúp lộ lỗi nửa ghi.

### 8.3. NGO, Relay và protocol compatibility

Khi nâng **Netcode for GameObjects**, Unity Transport, Sessions hoặc serialization:

- So client/server network protocol, prefab registrations, NetworkVariable/RPC payloads, authority và owner.
- Không cho client incompatible protocol vào một server mới rồi hy vọng state tự đúng; cần thông báo update hoặc cơ chế version compatibility được thiết kế.
- Khi Host rời/reconnect, client có thể nhận player ID/network ID mới; phân biệt ID kết nối với account/seat có xác thực.
- Bản cũ trong store chưa được update ngay; nếu có online service, phải thiết kế **giai đoạn coexistence** hoặc thông báo buộc cập nhật theo policy.
- Đừng tự deploy server migration làm mất sessions đang chạy chỉ vì một build client CI xanh.

**Rollback hai phía:** rollback package NGO trên nhánh client nhưng server vẫn chạy protocol mới có thể khiến matchmaking từ chối hoặc gây lỗi kết nối. Kế hoạch release phải chỉ ra **thứ tự cập nhật server/client**, version gates và đường quay về khi hai phiên bản cùng tồn tại.

### 8.4. Addressables và AssetBundle là một phần của release

Editor/package upgrade có thể thay **catalog, bundle format, dependency layout hoặc build settings**. Nếu đã phát content remote mới lên CDN, client cũ có thể tải dữ liệu không tương thích. Cần:

- Gắn catalog/bundles với **build/content version**; lưu các artifact cũ đủ lâu cho rollback.
- Test **client cũ + catalog cũ**, **client mới + catalog mới** và trường hợp client đang cache bundle cũ rồi update.
- Không xóa content cũ khỏi CDN khi vẫn còn client cần nó, trừ khi có migration/blocking update hợp lệ.
- Với remote content, ghi checksum/version và kiểm cache; không xem rebuild Addressables là xóa sạch cache người chơi.
- Test offline và mạng yếu nếu nội dung bắt buộc phải hoạt động không tải thêm.

## 9. Diễn tập kế hoạch quay lại trước khi merge

Kế hoạch rollback không chỉ là một dòng “revert PR nếu lỗi”. Nó phải trả lời **trở về cái gì, trong bao lâu, ai phê duyệt và dữ liệu nào vẫn tương thích**.

### 9.1. Ba tình huống quay lại khác nhau

| Tình huống | Cách quay lại phù hợp | Giới hạn |
| --- | --- | --- |
| **Thất bại ngay trong upgrade branch, chưa merge** | Bỏ/thay đổi commit của nhánh thử hoặc checkout baseline trong working copy sạch | Không dùng lại thư mục đã chuyển đổi với Editor cũ rồi tin là restored |
| **PR đã merge nhưng chưa publish** | Revert commit/merge theo quy trình protected branch hoặc tạo hotfix từ tag ổn định | Cần chạy lại CI/build trên code khôi phục; kiểm package lock |
| **Bản mới đã phát hành/đổi backend/content** | Dừng rollout, giảm phạm vi, hotfix phiên bản, restore service/config/content tương thích và xử lý dữ liệu | Store/platform có thể không cho downgrade app đơn giản; save/client/backend có thể đã thay schema |

**Không cho production rollback chạy lệnh Git phá hủy tùy tiện**. Trong nhóm, ưu tiên **revert commit trong PR** hoặc một nhánh release từ tag ổn định, review và build/test trước khi phát hành. Nếu merge commit cần thao tác revert đặc biệt, phải biết parent/đường lịch sử theo quy trình Git của team; không hướng dẫn chung một câu lệnh có thể làm mất code người khác.

### 9.2. Một playbook tối thiểu

Trước khi merge upgrade branch, điền:

1. **Baseline:** tag/commit + artifact checksum + Unity Editor/packages/toolchain đã pin + test result.
2. **Trigger rollback:** build target fail, save bị mất, crash nghiêm trọng, network protocol mismatch, P95 vượt ngưỡng hoặc shader/scene không hoạt động.
3. **Owner:** người được quyền dừng rollout, người làm revert/build, người kiểm QA và người điều phối release.
4. **Hành động tạm thời:** chặn merge/publish; nếu đã phát hành, pause rollout/feature flag/stop session creation theo khả năng của platform và chính sách sản phẩm.
5. **Code/artifacts:** checkout/branch từ baseline sạch; restore package lock, settings và approved assets; CI build lại trong môi trường cũ có thể tái lập.
6. **Data/backend:** xác định schema nào đã được ghi; dùng forward-compatible migration hoặc recovery backup theo chính sách, không ghi đè dữ liệu mới bằng save cũ khi chưa có đánh giá.
7. **Remote content:** đảm bảo catalog/bundle cũ còn truy cập được và CDN/cache không trả hỗn hợp versions.
8. **Verification:** rerun smoke critical trên Player, load save đã có, kiểm multiplayer và asset; ghi build ID/report vào PR.
9. **Communication:** thông báo cho team/QA/support phạm vi ảnh hưởng và phiên bản còn được hỗ trợ; không viết “đã hoàn tất” trước khi dữ liệu và hành vi đã kiểm chứng.
10. **Postmortem:** ghi nguyên nhân, test bị thiếu, quy tắc gate cần bổ sung, deadline nâng cấp lại nếu cần.

**Diễn tập rollback** có thể thực hiện trong một clean worktree/clone riêng hoặc runner CI riêng từ baseline; không cần phá nhánh ổn định thật. Mục tiêu là chứng minh **team vẫn build được bản trước bằng đúng toolchain**, không chỉ nhớ mã commit.

### 9.3. Vì sao “Git revert PASS” vẫn chưa phải rollback sản phẩm?

Giả sử build A có save schema 1; build B ghi schema 2 và chuyển currency state sang backend mới. Revert về source A không xóa file schema 2 đã nằm trên điện thoại, cũng không đảo ngược cơ sở dữ liệu backend. Bản A có thể đọc sai hoặc reset data. **Rollback khả thi** đòi:
- file format có chiến lược compatible/version reader;
- backup/recovery dữ liệu có kiểm tra, không mất thay đổi người dùng vừa tạo;
- cấu hình feature flag, rollout hoặc server protocol coexistence;
- asset/content versioning;
- test thật trên một thiết bị đã từng chạy build B.

Nếu không thể downgrade an toàn, chọn **hotfix tiến lên (roll-forward)** dựa trên version B hoặc dừng rollout trong khi sửa, thay vì phát lại A rồi tạo lỗi dữ liệu nghiêm trọng hơn.

## 10. Cộng tác trong PR và xử lý xung đột

Một PR nâng cấp nên có mô tả **vì sao nâng**, **phạm vi**, **hành vi đã đổi**, **rủi ro**, **kết quả test và plan quay lại**. Reviewer không thể đánh giá một PR 800 file asset bằng tiêu đề “Upgrade packages”.

### 10.1. PR template ngắn, đủ kiểm tra

```text
TITLE: Upgrade Unity/Packages – <version cohort>
BASELINE: <commit/tag + Editor/packages>
TARGET: <Editor version + direct package changes>

MOTIVE:
  - Tính năng/bảo trì/lỗi cần khắc phục
CHANGES:
  - ProjectVersion, manifest/lock, asmdef, asset migration
  - API/scene/prefab/graphics/Addressables impacts
GATES:
  - Edit Mode / Play Mode: PASS/FAIL, test artifact
  - Windows/Android/iOS/WebGL: PASS/FAIL/N/A
  - Save old→new, multiplayer, Addressables: PASS/FAIL/N/A
  - Performance/device measurements: baseline vs candidate
ROLLBACK:
  - Baseline tag/artifact + CI toolchain + data/content note
OWNER/REVIEWERS:
  - Tech lead, QA, release owner
```

**N/A phải có lý do.** Nếu game chỉ chạy Windows, iOS có thể N/A; nếu dự án vừa thêm SDK iOS thì iOS không thể N/A chỉ vì chưa có máy thử.

### 10.2. Phân trách nhiệm cho từng loại xung đột

- **Code/API:** owner của subsystem (input, audio, networking, gameplay) chỉnh theo API mới; thêm test regression.
- **Scene/prefab:** owner của scene kiểm missing components và prefab overrides; người review không tự xóa GUID để hết conflict.
- **Graphics/assets:** technical artist kiểm shader/texture import quality trên thiết bị đích; không chỉ nhìn Game View trong Editor.
- **CI/toolchain:** build engineer kiểm version pin, jobs, logs, Gradle/Xcode/plugin và artifact provenance.
- **Save/backend:** người phụ trách dữ liệu xác nhận migration, rollback/forward compatibility và test account.
- **Release:** người quyết định merge/rollout dựa vào tất cả gate, không dựa duy nhất vào compile.

Nếu bug xuất hiện sau một commit độc lập, team có thể cô lập bằng một nhánh thử tiếp hoặc revert **phần thay đổi liên quan** trong upgrade branch, rồi chạy lại tests. Đừng tự rewrite lịch sử commit đã được người khác dựa vào mà chưa thống nhất.

## 11. Bài thực hành: nâng cấp có điểm quay về

### 11.1. Tình huống và số liệu giả định

Game `SkyHarborCoop` hiện dùng một phiên bản Unity được đội đánh dấu **Editor A** và các packages cố định ở mốc `BASE-041`. Đội muốn thử **Editor B** và nâng cụm packages đồ họa/input, đồng thời giữ khả năng dùng Android, Windows và một bản co-op NGO. Mốc tốt cuối cùng có:

- Build Android Release: **P95 Arena = 28 ms**, **peak memory = 690 MB**.
- Bộ save chuẩn trước nâng cấp: **3 màn đã mở, 20 pha lê**.
- Tất cả scene `MainMenu`, `Lobby`, `Arena` mở được; PlayerHost + remote Client cùng điểm số.
- Artifact Android/Windows và package graph baseline đã được lưu theo build ID/tag trong CI.

Ngưỡng của bài tập: **P95 ≤ 33,3 ms**, **peak memory ≤ 800 MB**, không mất tiến trình và không có shader/material hỏng; tất cả target phát hành phải build được.

Sau khi tạo nhánh thử, nhóm thu hai kết quả **độc lập**:

| Phương án | Android P95 | Peak memory | Save sau update | Player build/QA |
| --- | ---: | ---: | --- | --- |
| **Candidate B1** – Editor B, URP/Input package upgrades | **37 ms** | **760 MB** | 3 màn, 20 pha lê | Android build; Windows build; một shader ở Arena thành màu hồng |
| **Candidate B2** – B1 đã sửa shader và tối ưu | **31 ms** | **790 MB** | 3 màn, **10 pha lê** | Android/Windows build và shader hiển thị đúng; NGO reconnect test chưa chạy |

**Chú ý:** đây là **hai candidate snapshot riêng**, không được lấy frame time của B2 cộng với tình trạng shader của B1 rồi gọi chung là một bản. Không có số liệu iOS/WebGL vì đề bài chỉ yêu cầu Android/Windows + NGO. Những tiêu chí thiếu test **không mặc nhiên PASS**.

### 11.2. Yêu cầu thực hiện

1. Vẽ sơ đồ nhánh từ `BASE-041` tới upgrade branch; liệt kê những tệp/nhóm thay đổi cần commit khi nâng Editor B và packages.
2. Lập **checklist baseline** có tối thiểu: commit, Editor/packages, CI runner/toolchain, Player target, scene/prefab, performance, save, NGO network state.
3. Vì sao chỉ mở project trong Editor B và bấm Play ở `MainMenu` chưa chứng minh Android Release hoặc co-op NGO hoạt động?
4. Đánh giá **Candidate B1** theo P95, memory, save, shader. Có được merge không?
5. Đánh giá **Candidate B2** theo các ngưỡng; vì sao build xanh và shader tốt vẫn chưa đủ?
6. Tính chênh P95 và memory từ baseline sang B1 và B2, dùng đúng đơn vị.
7. Viết skeleton pipeline G0–G6, chọn bước nào chạy trước để tiết kiệm thời gian CI và bước nào cần Player/device QA.
8. Đề xuất **hai dạng rollback**: (a) upgrade branch chưa merge, (b) phiên bản mới đã tới máy và thay save schema.
9. Chỉ rõ ai kiểm soát conflict prefab/GUID, package lock, Android toolchain và NGO protocol compatibility.
10. Viết PR summary có **rollback trigger, baseline tag, test evidence** và quyết định xử lý candidate.

### 11.3. Tự đối chiếu

**Câu 1–2.** Tạo `upgrade/editor-b` từ tag/commit `BASE-041`; ghi ProjectVersion, manifest/lock, .asmdef và các migration asset theo thay đổi thực tế. Chụp baseline trong một runner pin Editor A, package graph và toolchain cùng các test/Player artifacts. Không cần commit `Library`.

**Câu 3.** Editor Play không chạy IL2CPP/Gradle/player import path như Android Release, không phát hiện tất cả stripping/native library lỗi; host cùng process không chứng minh remote NGO client hoặc reconnect. Phải build và chạy target.

**Câu 4.** B1 **FAIL P95** vì `37 > 33,3 ms`; **PASS memory** `760 ≤ 800 MB`; **PASS save** 3 màn/20 pha lê; **FAIL shader** ở Arena. Không merge, cần profile frame và sửa shader rồi test lại.

**Câu 5.** B2 **PASS P95** `31 ≤ 33,3` và **PASS memory** `790 ≤ 800`; shader đã đúng, nhưng **FAIL save** vì `20 → 10`, mất 10 pha lê. NGO reconnect **chưa kiểm** nên không được coi PASS. **Không merge B2**; sửa migration trên bản sao hồ sơ cũ và chạy NGO integration tests trước khi xét lại.

**Câu 6.** Từ baseline 28 ms/690 MB: B1 tăng `37 − 28 = 9 ms` và `760 − 690 = 70 MB`; B2 tăng `31 − 28 = 3 ms` và `790 − 690 = 100 MB`. Đừng cộng thời gian khung hình và dung lượng bộ nhớ vào một “điểm hiệu năng”.

**Câu 7.** G0 source/manifest/lock → G1 clean resolve + exact Editor → G2 compile/Edit Mode → G3 Play Mode/prefab/save → G4 Player builds → G5 QA thiết bị/network/content upgrade → G6 performance/evidence/approval. G0–G3 chạy sớm, G5–G6 cần thiết bị/người kiểm khi chưa có automation phù hợp.

**Câu 8.** (a) Khi chưa merge, giữ nhánh ổn định, bỏ/đảo thay đổi trên upgrade branch hoặc checkout `BASE-041` trong clean worktree và build lại; không mở project đã chuyển đổi bằng Editor A rồi hy vọng phục hồi. (b) Khi bản đã phát hành và ghi schema mới, phải xem save compatibility/backend/Addressables; có thể cần **forward-fix/hotfix và dừng rollout**, không chỉ revert source. Không overwrite hồ sơ người dùng bằng backup cũ mà không có kế hoạch bảo toàn tiến trình vừa tạo.

**Câu 9.** Prefab/GUID: scene/technical artist hoặc module owner kiểm; package lock: dependency/build owner; Android toolchain: CI/build engineer; NGO protocol: multiplayer/server owner; QA và release owner kiểm tổng hợp.

**Câu 10.** PR chỉ được đề xuất sau khi giải quyết tất cả fail/untested bắt buộc. Ghi rõ `BASE-041`, Editor/Packages target, diff quan trọng, build/test logs, frame/memory/scene/save/network checks, và trigger rollback nếu mất tiến trình hoặc fail device. B1/B2 **đều chưa được merge** theo dữ kiện.

### 11.4. Tiêu chí hoàn thành

- Chỉ nâng Unity/packages trên **nhánh thử**, giữ baseline đã biết tốt và build được độc lập.
- Theo dõi đúng `ProjectVersion.txt`, package manifest/lock, `.meta` GUID và diff prefab/scene khi migration.
- Dùng CI để kiểm compile, Edit Mode, Play Mode, build đa target; dùng Player/device test để xác nhận input/audio/graphics/save/network/hiệu năng.
- Có tiêu chí PASS/FAIL cụ thể trước khi nâng, báo cáo evidence và review ownership rõ.
- Biết phân biệt rollback code/project trước merge với release/rollback sau khi data hoặc backend đã thay.
- Diễn tập khôi phục baseline bằng source/artifact/toolchain sạch, không phá dữ liệu người chơi hoặc nội dung remote.
- Đánh giá regression dựa trên **số đo đúng target**; không chấp nhận build xanh thay cho quality gates.

**Kết quả cần đạt:** người học thực hiện được quy trình nâng cấp Unity Editor hoặc package trên một nhánh kiểm thử tách biệt, giữ được commit và môi trường build gốc để đối chiếu, kiểm soát thay đổi serialization/asset/package, tổ chức CI và kiểm thử Player theo thiết bị đích, đồng thời xây dựng và diễn tập kế hoạch quay lại an toàn cho code, data, network và content trước khi merge hoặc phát hành.
