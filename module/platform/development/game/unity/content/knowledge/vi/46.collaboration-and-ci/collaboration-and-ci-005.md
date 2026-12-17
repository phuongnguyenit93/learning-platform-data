# Thiết kế CI cho biên dịch, kiểm thử và tạo bản dựng Unity

> **Chương:** Cộng tác và CI  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity qua scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Bài trình bày quy trình **Continuous Integration (CI)** cho dự án Unity: từ mã nguồn và asset trong version control đến biên dịch, kiểm thử và tạo artifact PC/Android có thể truy vết. **CI không tự thay thế kiểm thử trải nghiệm trên thiết bị hoặc quyết định phát hành.**

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **restore/import**, **kiểm tra biên dịch**, **EditMode tests**, **PlayMode tests**, **player build**, **smoke tests**, **artifact packaging** và **release promotion**.
2. Thiết kế pipeline có **quality gates** để không phát hành bản dựng chưa qua các kiểm tra bắt buộc.
3. Chuẩn bị repository Unity có `Assets`, `Packages`, `ProjectSettings`, file `.meta` và quy tắc Git LFS/merge để nhiều người làm việc mà không mất GUID hoặc dữ liệu scene/prefab.
4. Dùng chế độ Unity **batch mode**, Unity Test Framework và một phương thức `Editor` C# để build Windows/Android theo thông số từ CI.
5. Tạo artifacts có **build ID, commit SHA, platform, editor/package versions, test report và log**, phân biệt bản debug/test với bản phát hành có ký.
6. Quản lý Unity licensing/activation, SDK, bộ nhớ, cache và secrets của build runner, không đưa khóa ký Android vào repo hoặc log.
7. Đặt lịch chạy theo PR/main/tag và xử lý lỗi **import, compile, test, build, ký gói, upload** có thể tái hiện.
8. Lập ma trận kiểm thử pipeline, giải bài thực hành có số liệu thời gian và lựa chọn tối ưu theo bằng chứng.

## 1. CI là hợp đồng kiểm chứng, không chỉ là nút “Build”

Một thành viên mở dự án Unity trong Editor, nhấn Play và thấy game chạy có thể vẫn gặp:

- Script của một assembly khác **không biên dịch** vì thiếu `asmdef` reference.
- Prefab hoặc scene có `Missing Script` do file `.meta` không được commit.
- Unit test vượt qua nhưng build Android lỗi do package/native SDK.
- Build thành công nhưng **không chứa scene đầu tiên**, khiến player mở lên màn hình đen.
- Một asset nằm trong cache local của developer nhưng **không được theo dõi trong Git/LFS**.
- Người sửa cuối chưa chạy tests, hoặc tự đổi Unity Editor version làm khác định dạng asset.

**CI** tự động kiểm các cam kết này sau mỗi lần push/pull request và ở các mốc phát hành. Một pipeline tốt cho biết **điều kiện nào đã đạt**, tạo **bằng chứng đọc được**, và ngăn một bước kế tiếp chạy nếu prerequisite chưa đạt.

### 1.1. “Compile”, “Test”, “Build” là ba mức khác nhau

| Mức | Câu hỏi | Đầu ra kiểm chứng | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **Import + Compile** | Editor đúng phiên bản có đọc asset và biên dịch assemblies không? | Batch exit/log, compiler errors/warnings, package resolution. | Game logic đúng hoặc player build được. |
| **EditMode tests** | Các hàm tính toán, state machine, serialization rules có đúng khi chạy trong Editor test context không? | Kết quả NUnit/XML + log. | UI/scene và runtime behavior trên Android đúng. |
| **PlayMode tests** | Một phần MonoBehaviour, prefab, scene và coroutine hoạt động ở Play Mode không? | Test runner results, scene/prefab integration assertions. | Player thực đã boot hoặc FPS/memory đạt. |
| **Player build** | Pipeline biên dịch/đóng gói cho target có thành công không? | `.exe` cùng `_Data` hoặc `.apk/.aab`, `BuildReport`. | Có thể cài/chạy trên thiết bị, store chấp nhận, UX đạt. |
| **Player smoke test** | Artifact có mở, load scene, hiện UI, thoát sạch không? | Log/screenshot/exit status trên target. | Toàn bộ gameplay và performance đã được QA. |
| **Release** | Bản build đã có chữ ký, version, phân phối và phê duyệt chưa? | Manifest, checksum, store/upload record, approval. | Mọi lỗi sản phẩm đều đã bị loại bỏ. |

**Không báo “CI xanh” chỉ vì Unity process trả exit code 0** nếu test report thiếu, file artifact không tồn tại hoặc logs thể hiện lỗi import/build. Ngược lại, một công đoạn CI bị lỗi do **runner hết disk hoặc license server timeout** không tự chứng minh gameplay code sai; cần phân loại nguyên nhân.

### 1.2. Pipeline điển hình

```text
Developer push / Pull Request
             |
      Checkout đúng commit
             |
  Git LFS + validate .meta + packages lock
             |
     Unity Editor/version/license
             |
       Import / Compile
             |
       +-----+-----+
       |           |
   EditMode      PlayMode
    tests         tests
       |           |
       +-----+-----+
             |
        Quality gate
             |
         Player Build
       /             \
    Windows         Android
       |               |
   Artifact         APK (test)
       \             /
        Build metadata/logs
             |
  Smoke on player / device farm
             |
       Signed release gate
             |
      Store / distribution
```

**Không phải mọi nhánh đều làm tất cả bước.** Pull request có thể chạy compile + EditMode ngắn, trong khi main chạy PlayMode/build và release tag chạy build ký + kiểm thử thiết bị. Quan trọng là **những bước bị lược bỏ phải được công khai**, không gắn nhãn PR “đã kiểm Android” khi nó chỉ chạy Editor trên Windows.

## 2. Đầu vào có thể tái hiện: repository Unity và quy tắc cộng tác

### 2.1. Cấu trúc mã nguồn được đưa vào version control

Một dự án Unity thông thường theo dõi:

```text
GameProject/
├── Assets/
│   ├── Scripts/
│   ├── Scenes/
│   ├── Prefabs/
│   ├── Tests/
│   └── *.meta  (đi cùng mọi asset/folder tương ứng)
├── Packages/
│   ├── manifest.json
│   └── packages-lock.json   (theo policy dự án)
├── ProjectSettings/
│   └── ProjectVersion.txt
├── .gitignore
├── .gitattributes
└── <CI workflow definitions>

Không commit:
  Library/, Temp/, Obj/, Logs/, Builds/,
  UserSettings/ nếu không có ngoại lệ đã thống nhất.
```

`ProjectVersion.txt` giúp cố định Unity Editor version của dự án; `manifest.json` khai báo packages và `packages-lock.json` góp phần ghim dependency graph khi dùng Unity Package Manager theo workflow. Nếu dự án dùng **Git packages theo branch, local file path hoặc registry riêng**, vẫn có yếu tố không bất biến; cần dùng commit/tag/version cố định và credential runner phù hợp.

### 2.2. `.meta` là định danh, không phải rác có thể tái tạo tùy tiện

Unity dùng **GUID trong file `.meta`** để tham chiếu assets giữa prefab, scene, animation, material và script. Ví dụ:

```text
Assets/Prefabs/Door.prefab
Assets/Prefabs/Door.prefab.meta

SceneA.unity  -> tham chiếu GUID của Door.prefab
```

Nếu ai đó xóa `Door.prefab.meta` rồi Unity sinh GUID mới, scene có thể mất tham chiếu dù tên file không đổi. Vì vậy:

- Đặt **Version Control > Visible Meta Files** và **Asset Serialization > Force Text** theo chính sách dự án.
- Commit asset và `.meta` **cùng một thay đổi**; không tự xóa GUID để “giải conflict”.
- Với prefab/scene YAML, cân nhắc **UnityYAMLMerge/Smart Merge** và phân quyền chỉnh scene khi có nhiều người đụng cùng asset.
- Kiểm missing references sau merge; một file YAML merge sạch về cú pháp **không chứng minh hierarchy/prefab overrides đúng**.
- Không bỏ qua file `.meta` của folder và asset mới vì chỉ nhìn thấy nội dung scene trong Editor.

### 2.3. Git LFS và assets lớn

Texture nguồn, video, AudioClip gốc và model binary lớn có thể dùng **Git LFS**, nếu repository policy cho phép. Ví dụ `.gitattributes`:

```gitattributes
*.psd filter=lfs diff=lfs merge=lfs -text
*.fbx filter=lfs diff=lfs merge=lfs -text
*.wav filter=lfs diff=lfs merge=lfs -text
*.mp4 filter=lfs diff=lfs merge=lfs -text
```

Đây là **minh họa**, không phải danh sách nên áp cho mọi studio. LFS cần server storage và bandwidth; CI phải chạy `git lfs pull` hoặc checkout action đã cấu hình LFS, nếu không có thể chỉ lấy **pointer text** thay vì bytes asset. Với assets cần Git diff/merge tốt, tránh tự động chuyển mọi file YAML scene/prefab sang LFS.

### 2.4. Branch, review và provenance

Một quy tắc đơn giản:

| Nhánh/sự kiện | Pipeline tối thiểu | Ai duyệt? |
| --- | --- | --- |
| **Feature branch / PR** | Validate repository, import/compile, EditMode nhanh, có thể PlayMode chọn lọc. | Reviewer code + asset owner liên quan. |
| **main** | EditMode + PlayMode đầy đủ hơn, build Windows/Android smoke, lưu artifacts. | CI gate tự động + người theo dõi lỗi. |
| **Release candidate/tag** | Full tests, signed build theo policy, install smoke, kiểm Addressables/catalog và approvals. | Release owner/QA/platform reviewer. |
| **Nightly** | Cảnh dài, memory/performance, thử nhiều scene và thiết bị. | Báo cáo về đội, không mặc định publish. |

**Release artifact phải truy về một commit hoặc immutable source snapshot**, không tự build từ “đầu main hiện tại” sau khi tag đã được phê duyệt. Nếu artifacts dựng từ nhiều commits khác nhau, bug report không thể tái hiện chính xác.

## 3. Hợp đồng CI: xác định bước, đầu vào, đầu ra và gate

Trước khi viết YAML cho công cụ CI, lập **bảng hợp đồng**:

| Stage | Đầu vào | Đầu ra bắt buộc | Fail nếu |
| --- | --- | --- | --- |
| **Checkout** | Commit SHA + quyền truy cập repo/LFS. | Đủ mã nguồn/asset/package lock. | LFS pointer, thiếu `.meta`, dependency không tải được. |
| **Environment** | Unity Editor đúng version, license, SDK/NDK/JDK. | Environment manifest. | Sai Editor/build module, hết license, thiếu RAM/disk. |
| **Import/Compile** | Project trên working directory sạch. | Log compile thành công. | Compiler errors, package resolution fail, import crash. |
| **EditMode** | Compiled test assemblies. | XML test report hợp lệ, zero test failures. | Tests fail hoặc test runner không sinh report. |
| **PlayMode** | Scene/test prefabs, graphics/headless mode phù hợp. | XML test report hợp lệ. | Integration fail, timeout, test runner crash. |
| **Build** | Editor + project + platform target + metadata. | File/folder player build và BuildReport. | Unity BuildFailed, output thiếu, target chưa cài. |
| **Package** | Build artifact và resource files. | Manifest + SHA-256 + logs + test reports. | Thiếu executable/Data, checksum lỗi, build ID lệch. |
| **Smoke/Release** | Artifact đã đóng gói, thiết bị/runner phù hợp. | Boot/install result, approval và upload record. | Boot fail, launch scene sai, thiếu ký hoặc distribution lỗi. |

Nên có **timeout cho mỗi job**, concurrency limit và retention cho logs/artifacts. Một test treo vô hạn không nên khóa runner cả ngày. Nếu cho phép retry một lỗi hạ tầng, phân biệt **retry workflow** với **retry test**: test flaky cần được sửa, không chỉ chạy lại đến khi xanh rồi giấu số lần fail.

### 3.1. Các nguyên tắc chọn quality gate

1. **Không được bỏ qua compiler errors** trên bất cứ nhánh nào cần build.
2. **Không có report không phải Pass:** số tests thực chạy phải kiểm được, đặc biệt test platform filter.
3. Tách test **nhanh và xác định** khỏi test chạy GPU/network/device dài.
4. Failures của **hạ tầng** và **sản phẩm** phải có nhãn khác nhau, nhưng release gate vẫn không tự bypass.
5. Có con đường **reproduce tại local**: phiên bản Editor, command, scene/test name, package versions và commit được ghi lại.
6. Không lưu kết quả “đã build” cho commit B khi binary dựng từ commit A.

### 3.2. Lỗi phổ biến khi tách jobs quá sớm

Mỗi job Unity phải **import project**, nạp package và có điều kiện licensing. Nếu tạo một job cho mỗi test file rồi khởi tạo 20 Unity Editors song song, chi phí setup có thể lớn hơn thời gian test, runner hết RAM hoặc license seats. Có thể gộp các tests nhanh trong một job, sau đó song song hóa **job Windows build**, **Android build** và **PlayMode tests** theo số runner thực và giới hạn license.

**Song song phải dựa dependency graph:** build không chạy trước khi compile/test gates cần thiết đã đạt, trừ khi chính sách cho phép build song song với test để giảm tổng thời gian nhưng **cấm publish nếu test thất bại**.

## 4. Runner: Unity Editor, license và hệ build

### 4.1. Runner tối thiểu

| Thành phần | Yêu cầu |
| --- | --- |
| **Unity Editor** | Chính xác version theo `ProjectVersion.txt`/release policy. |
| **Build modules** | Windows Standalone Build Support, Android Build Support + SDK/NDK/OpenJDK phù hợp nếu build Android. |
| **Unity license** | Activation hợp lệ với loại license và automation policy của tổ chức; quản lý seats/returns theo quy định. |
| **Memory/CPU/disk** | Đủ cho import, shader compilation, Android packaging và artifacts; kiểm disk trước job. |
| **Network** | Quyền truy cập package registries/LFS, license service, artifact storage; secret credentials được quản lý. |
| **Isolation** | Workspace riêng mỗi job, tránh hai Unity instances dùng **cùng một project directory/Library** đồng thời. |
| **Artifacts/logging** | Chỗ lưu logs, XML test results, BuildReport/manifest, checksums và release binaries. |

Runner có thể là **máy ảo có Editor cài sẵn**, **Windows self-hosted runner**, hoặc môi trường container Unity tương thích với loại build/license. Một runner có Unity Editor nhưng **thiếu Android Build Support** vẫn không thể coi là Android build runner.

### 4.2. Licensing và secrets

Unity Editor chạy headless vẫn cần tuân thủ license; phương thức kích hoạt phụ thuộc phiên bản, loại license và điều khoản hiện hành. **Không commit file license cá nhân, mật khẩu, serial hoặc token vào Git**, không in chúng trong command output/CI logs.

- Secrets đưa qua **secret manager** của CI hoặc credential broker với quyền tối thiểu.
- Runner cô lập credentials giữa PR không tin cậy và release jobs.
- Không cấp **Android release keystore hoặc store publishing credentials** cho pull request từ fork.
- Sau job cần cleanup workspace và file signing tạm theo chính sách; tránh giữ secrets trong artifacts/cache.
- Nếu license/activation thất bại, **fail environment stage** và báo là infrastructure error; không để CI tự kết luận compilation lỗi.
- Nếu dùng runner có activation lâu dài, phải cân nhắc bảo vệ máy, quyền truy cập và cách thu hồi license khi mất máy.

### 4.3. Caching hiệu quả nhưng không phá tính tái hiện

Folder `Library` có thể tăng tốc import, nhưng cache của Unity còn phụ thuộc **Editor version, target platform, package graph, asset import settings, shader pipeline và đôi khi OS/graphics environment**. Không dùng một cache key chung `unity-library-latest` cho mọi branch/platform.

Ví dụ cache key (khái niệm):

```text
unity-library/
  Unity-<editor-version>/
  <os>/
  <build-target>/
  <hash(Packages-manifest+lock+relevant-settings)>/
  <cache-identity>
```

**Cache là tối ưu, không phải nguồn sự thật.** Pipeline phải có lượt **clean import** định kỳ hoặc khi nghi sai và xác minh checkout vẫn build được từ source. Không cache secrets, keystore hoặc file plugin chứa token. Với asset import đa nền tảng, tách cache Windows/Android để tránh importer bị chạy sai target.

## 5. Unity ở chế độ batch: biên dịch và lấy kết quả thật

Unity Editor cung cấp các **command-line arguments** để chạy job tự động, phổ biến là `-batchmode`, `-projectPath`, `-quit`, `-logFile`, `-executeMethod` và các tham số của Test Framework. Tên/thời điểm hỗ trợ có thể khác theo Unity version và package, nên ghi lệnh chạy **đã xác minh với Editor của dự án**.

### 5.1. Một lượt import/compile trên Windows runner

**Ví dụ PowerShell** (các path là biến môi trường của runner, không phải đường dẫn cố định từ máy cá nhân):

```powershell
$ErrorActionPreference = 'Stop'
$unity = $env:UNITY_EDITOR_PATH
$project = (Get-Location).Path
$logDir = Join-Path $project 'Artifacts/Logs'

if ([string]::IsNullOrWhiteSpace($unity) -or
    -not (Test-Path -LiteralPath $unity)) {
    throw 'Unity Editor path khong hop le'
}

New-Item -ItemType Directory -Force -Path $logDir |
    Out-Null

$logPath = Join-Path $logDir 'unity-import.log'
& $unity -batchmode -nographics -quit `
    -projectPath $project `
    -logFile $logPath

$exit = $LASTEXITCODE
if ($exit -ne 0) {
    throw "Import/compile failed. Unity exit: $exit"
}

if (-not (Test-Path -LiteralPath $logPath)) {
    throw 'Khong co Unity import log'
}
```

`-nographics` có thể phù hợp cho **import/compile không cần graphics device**, nhưng **không mặc định phù hợp** cho graphics tests, GPU profiling hoặc các plugin khởi tạo thiết bị render. Nếu shader importer/SDK cần GPU thật, chọn runner và tham số đúng theo thực tế. **Unity process exit 0** là một bằng chứng cần thiết, nhưng với CI production vẫn nên parse lỗi quan trọng trong log, xác nhận các assemblies đã được import, test report và artifact của các bước tiếp theo.

### 5.2. Chạy Unity Test Framework qua CLI

Sau khi compile thành công, chạy tests bằng hai invocation độc lập để có **report riêng**:

```powershell
# EditMode: thường phù hợp với kiểm tra logic nhanh.
& $unity -batchmode `
    -projectPath $project `
    -runTests -testPlatform editmode `
    -testResults (Join-Path $logDir 'editmode.xml') `
    -logFile (Join-Path $logDir 'editmode.log')
if ($LASTEXITCODE -ne 0) {
    throw 'EditMode test runner failed'
}

# PlayMode: kiểm MonoBehaviour/scene/prefab.
# Không đặt -nographics nếu các tests cần rendering.
& $unity -batchmode `
    -projectPath $project `
    -runTests -testPlatform playmode `
    -testResults (Join-Path $logDir 'playmode.xml') `
    -logFile (Join-Path $logDir 'playmode.log')
if ($LASTEXITCODE -ne 0) {
    throw 'PlayMode test runner failed'
}
```

**Không dựa duy nhất vào `$LASTEXITCODE`.** Kiểm XML report đã được sinh, đúng test suite và **có test thực thi**; một invocation trỏ nhầm `-testPlatform` hoặc không có test assembly có thể khiến pipeline tưởng đã kiểm nhưng thực tế không có test nào.

### 5.3. Xác minh XML report kiểu NUnit

Ví dụ kiểm một report theo dạng `<test-run ...>` mà Unity Test Framework thường dùng:

```powershell
function Assert-UnityTestReport($reportPath) {
    if (-not (Test-Path -LiteralPath $reportPath)) {
        throw "Missing test report: $reportPath"
    }

    [xml]$doc = Get-Content -LiteralPath $reportPath -Raw
    $root = $doc.SelectSingleNode('/test-run')
    if ($null -eq $root) {
        throw "Unexpected XML root: $reportPath"
    }

    $total = [int]$root.GetAttribute('total')
    $failed = [int]$root.GetAttribute('failed')
    if ($total -le 0) {
        throw "No tests ran: $reportPath"
    }

    if ($failed -gt 0) {
        throw "$failed tests failed: $reportPath"
    }
}

Assert-UnityTestReport (
    Join-Path $logDir 'editmode.xml')
Assert-UnityTestReport (
    Join-Path $logDir 'playmode.xml')
```

**Quan trọng:** schema XML/runner options có thể khác theo Test Framework version. Kiểm thực tế `result`, `total`, `passed`, `failed`, `skipped` và số case bắt buộc; nếu cả suite bị skip/ignored, chính sách có thể yêu cầu fail. Một CI gate nên báo **test runner error** khác với **test assertion fail** và có log/test name giúp chẩn đoán.

### 5.4. Lựa chọn flags an toàn

| Tham số | Vai trò | Lưu ý |
| --- | --- | --- |
| `-batchmode` | Editor hoạt động tự động không cần tương tác. | Vẫn cần license, tài nguyên import và các dependencies. |
| `-quit` | Thoát Editor khi hoàn thành workflow phù hợp. | Với Test Framework, dùng chuỗi tham số đã kiểm của runner; tránh thêm tùy tiện nếu mâu thuẫn test runner lifecycle. |
| `-nographics` | Không khởi tạo graphics device trong môi trường hỗ trợ. | Không dùng cho test hình ảnh, GPU hoặc cảnh cần render. |
| `-projectPath` | Xác định project root. | Dùng đường dẫn tuyệt đối trên runner; không mở cùng workspace bằng hai Editor. |
| `-logFile` | Lưu Editor logs. | Nên ghi vào nơi artifact collection; không in secrets vào log. |
| `-runTests`/`-testPlatform` | Chạy tests ở loại phù hợp. | EditMode khác PlayMode; kết quả phải được parse. |
| `-testResults` | Xuất báo cáo. | Kiểm report tồn tại và có số test >0. |
| `-executeMethod` | Gọi public static method trong assembly Editor. | Method phải biên dịch và ném lỗi khi BuildFailed. |

### 5.5. Xác định compile không thành công nhưng job vẫn “xanh”

Một số cấu hình pipeline chỉ gọi Editor rồi upload log mà **không kiểm exit code**; hoặc dùng shell với cơ chế bỏ qua error. Đặt `$ErrorActionPreference = 'Stop'`, kiểm `$LASTEXITCODE` **ngay sau khi chạy Unity** và ràng buộc bước test/build bằng status. Đừng thêm `continue-on-error: true` cho compiler/test stage của release gate chỉ để giảm số lượt CI đỏ.

## 6. EditMode tests: kiểm luật gameplay tách khỏi Scene

**Nền tảng:** C# gameplay có thể được tổ chức thành các hàm thuần không cần MonoBehaviour; EditMode tests chạy nhanh và có dữ liệu vào/ra rõ. Nhờ đó CI bắt lỗi logic trước khi mở scene hoặc khởi tạo renderer/physics.

### 6.1. Runtime code `DamageRules.cs`

```csharp
using UnityEngine;

public static class DamageRules
{
    // Quy ước của game mẫu:
    // armor giảm damage, health không âm.
    public static int RemainingHealth(
        int currentHealth, int attack, int armor)
    {
        int health = Mathf.Max(0, currentHealth);
        int incoming = Mathf.Max(0, attack);
        int reduction = Mathf.Max(0, armor);

        // Không trừ khi armor lớn hơn attack.
        int applied = Mathf.Max(0, incoming - reduction);
        return Mathf.Max(0, health - applied);
    }
}
```

Trong dự án thật, có thể có luật armor, chí mạng, kháng nguyên tố hoặc invulnerability phức tạp hơn; đây chỉ là **đơn vị logic nhỏ để minh họa test có thể chạy ở CI**. Đầu vào được giới hạn không âm nhằm tránh công thức trả giá trị sức khỏe ngoài miền.

### 6.2. NUnit EditMode test `DamageRulesTests.cs`

```csharp
using NUnit.Framework;

public sealed class DamageRulesTests
{
    [TestCase(100, 25, 0, 75)]
    [TestCase(100, 25, 10, 85)]
    [TestCase(10, 50, 0, 0)]
    [TestCase(100, 10, 20, 100)]
    [TestCase(100, -5, -5, 100)]
    public void RemainingHealth_ClampsAsDesigned(
        int health, int attack, int armor, int expected)
    {
        Assert.AreEqual(
            expected,
            DamageRules.RemainingHealth(
                health, attack, armor));
    }
}
```

**Tổ chức test assemblies:** đặt tests trong **EditMode test assembly** có reference tới runtime assembly chứa `DamageRules` và NUnit/Test Framework. Nếu project dùng `asmdef`, khai báo **assembly references**, test-only platform/define đúng tài liệu. Không đưa NUnit assertions vào player runtime assembly rồi thắc mắc build phát hành có test dependency.

### 6.3. Các test EditMode hữu ích cho dự án Unity

- Save DTO serialization/schema validation, migration và giá trị biên.
- Inventory rules, damage, cooldown, score và state machine transitions.
- Input binding configuration không phụ thuộc hardware.
- Prefab metadata/asset validation qua Editor APIs trong Editor test assembly.
- Không có **duplicate IDs** trong ScriptableObject catalogs.
- Cấu hình level/scriptable tables có các tham chiếu bắt buộc.

**Không dùng EditMode để kết luận player Android có âm thanh, cảm ứng hoặc shader chạy đúng.** Với Editor-only API như `AssetDatabase` hay `PrefabUtility`, test phải nằm trong Editor assembly và không được copy vào runtime assembly của player.

## 7. PlayMode tests: xác minh component và vòng đời

PlayMode tests giúp phát hiện lỗi MonoBehaviour lifecycle, GameObject/component attachment, event subscription, basic physics hoặc scene transition. Những test cần GPU/device hoặc network thật vẫn có thể phải chạy **player/device integration tests riêng**.

### 7.1. Component trình diễn cửa

Tạo `DoorPresentation.cs` trong runtime:

```csharp
using UnityEngine;

public sealed class DoorPresentation : MonoBehaviour
{
    [SerializeField] private Collider blocker;
    public bool IsOpen { get; private set; }

    public void BindBlocker(Collider value)
    {
        blocker = value;
        ApplyState();
    }

    public void SetOpen(bool open)
    {
        IsOpen = open;
        ApplyState();
    }

    private void ApplyState()
    {
        if (blocker != null)
            blocker.enabled = !IsOpen;
    }
}
```

Tạo `DoorPresentationTests.cs` trong PlayMode test assembly:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class DoorPresentationTests
{
    [UnityTest]
    public IEnumerator OpenDoor_DisablesBlocker_AcrossFrames()
    {
        var root = new GameObject("TestDoor");
        var collider = root.AddComponent<BoxCollider>();
        var presentation =
            root.AddComponent<DoorPresentation>();

        try
        {
            presentation.BindBlocker(collider);
            Assert.IsTrue(collider.enabled);

            presentation.SetOpen(true);
            yield return null; // qua một frame PlayMode

            Assert.IsTrue(presentation.IsOpen);
            Assert.IsFalse(collider.enabled);

            presentation.SetOpen(false);
            Assert.IsTrue(collider.enabled);
        }
        finally
        {
            Object.Destroy(root);
        }
    }
}
```

**Bài học từ ví dụ:** test xác minh một thành phần thật trong GameObject/PlayMode, nhưng **không tự chứng minh** prefab trong production scene đã gán đúng `blocker` trong Inspector. Với project thực, nên có **prefab integration test** load prefab được sử dụng trong game, kiểm Serialized references và PlayMode behavior thay vì chỉ tự tạo một object sạch trong test.

### 7.2. Một test tốt cần tính cô lập

- Tạo dữ liệu/scene riêng hoặc fixture đã biết; không đọc profile/save cá nhân từ máy runner.
- Không dựa **thứ tự chạy** của các test cases; test sau không cần test trước.
- Dọn GameObjects, event handlers, global `Time.timeScale`, `AudioListener.pause` và temp configuration đã thay đổi.
- Dùng timeout có ý nghĩa với coroutine/network test; đừng để `WaitForSeconds` treo khi `Time.timeScale=0`.
- Nếu test cần hardware input, tạo **input injection/test device** bằng Input System test tooling phù hợp thay vì phụ thuộc người nhấn nút trên runner.
- Nếu test scene loading thực, đăng ký scene test và giữ hoàn toàn độc lập với game state của người dùng.

### 7.3. Những PlayMode tests nên tách khỏi CI headless

| Loại test | Vì sao có thể không thích hợp với `-nographics`? | Chạy ở đâu? |
| --- | --- | --- |
| Pixel/screenshot golden images | Không có render device hoặc pipeline khác. | Player/device/graphics-enabled runner. |
| URP/Shader/PBR correctness | Renderer/API/driver cần đúng target GPU. | Windows graphics runner, Android device. |
| Touch/controller haptics | Thiếu thiết bị vật lý. | Device farm/manual QA. |
| Mobile lifecycle/memory | Editor không đại diện OS pause/low-memory. | Android/iOS player builds. |
| Network latency/packet loss thực | Local loopback khác internet/di động. | Integration test với network simulator + target devices. |

**Nhãn kiểm thử cần chính xác:** CI PlayMode chạy trên Windows có thể xác nhận gameplay script lifecycle, nhưng không cho phép gắn badge “Android PlayMode/graphics verified” nếu chưa có player-based verification.

## 8. C# Editor entry point: tạo bản dựng Windows và Android

Một CI job cần có thể gọi **cùng logic build** ở local và trên runner. Thay vì CI click menu Build Settings, tạo `public static` method trong thư mục `Assets/Editor` hoặc một **Editor-only assembly** rồi gọi bằng `-executeMethod`.

### 8.1. Hợp đồng đầu vào

| Biến môi trường | Ví dụ | Tác dụng |
| --- | --- | --- |
| `CI_TARGET` | `win64`, `android-apk`, `android-aab` | Chọn platform/định dạng. |
| `CI_VERSION` | `1.4.0` | Giá trị version đã được release policy kiểm tra. |
| `CI_GIT_SHA` | `a1b2c3d...` | In commit nguồn vào log/manifest. |
| `UNITY_EDITOR_PATH` | Đường cài Unity trên runner. | Dùng ở shell để gọi Editor, không đọc trong BuildPipeline. |

Đối với Android, `CI_VERSION` chỉ là một phần: còn **bundle identifier, Android versionCode, signing configuration, target API, architecture, SDK/NDK**. Chúng phải được kiểm bằng release pipeline riêng; đừng coi `bundleVersion = "1.4.0"` là đủ để phát hành AAB lên store.

### 8.2. `Assets/Editor/CiBuildEntry.cs`

Ví dụ dùng `BuildPipeline.BuildPlayer` và `BuildReport` của Unity Editor. Nó kiểm có scene enabled, yêu cầu target hợp lệ, tạo output path theo platform và **ném exception** nếu build không đạt. Code chạy trong **Editor assembly**, không nằm trong player runtime.

```csharp
using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

public static class CiBuildEntry
{
    public static void Run()
    {
        string targetText =
            Environment.GetEnvironmentVariable("CI_TARGET");
        string buildVersion =
            Environment.GetEnvironmentVariable("CI_VERSION");
        string commit =
            Environment.GetEnvironmentVariable("CI_GIT_SHA");

        if (string.IsNullOrWhiteSpace(buildVersion))
            throw new InvalidOperationException(
                "CI_VERSION is required.");

        string[] scenes = EditorBuildSettings.scenes
            .Where(scene => scene.enabled
                && File.Exists(scene.path))
            .Select(scene => scene.path)
            .ToArray();

        if (scenes.Length == 0)
            throw new InvalidOperationException(
                "No enabled, existing player scenes.");

        // Bắt buộc bootstrap có mặt và nằm đầu tiên
        // trong Build Settings theo contract game mẫu.
        const string bootstrap =
            "Assets/Scenes/Bootstrap.unity";
        if (scenes[0] != bootstrap)
            throw new InvalidOperationException(
                "First enabled scene must be Bootstrap.");

        bool isAndroid;
        bool buildAppBundle;
        BuildTarget target;
        string relativeOutput;

        switch (targetText)
        {
            case "win64":
                isAndroid = false;
                buildAppBundle = false;
                target = BuildTarget.StandaloneWindows64;
                relativeOutput = "Artifacts/Windows/Game.exe";
                break;

            case "android-apk":
                isAndroid = true;
                buildAppBundle = false;
                target = BuildTarget.Android;
                relativeOutput = "Artifacts/Android/Game.apk";
                break;

            case "android-aab":
                isAndroid = true;
                buildAppBundle = true;
                target = BuildTarget.Android;
                relativeOutput = "Artifacts/Android/Game.aab";
                break;

            default:
                throw new InvalidOperationException(
                    "Unsupported CI_TARGET: " + targetText);
        }

        string outputPath = Path.GetFullPath(relativeOutput);
        Directory.CreateDirectory(
            Path.GetDirectoryName(outputPath));

        // Runner/workspace cần sạch. Restore các
        // Editor settings sau build để không tạo
        // thay đổi lâu dài trong project source.
        string oldVersion = PlayerSettings.bundleVersion;
        bool oldBundleOption =
            EditorUserBuildSettings.buildAppBundle;

        try
        {
            PlayerSettings.bundleVersion = buildVersion;

            if (isAndroid)
            {
                EditorUserBuildSettings.buildAppBundle =
                    buildAppBundle;
            }

            Debug.Log(
                "CI build target=" + targetText +
                ", version=" + buildVersion +
                ", commit=" + commit);

            var options = new BuildPlayerOptions
            {
                scenes = scenes,
                locationPathName = outputPath,
                target = target,
                options = BuildOptions.None
            };

            BuildReport report =
                BuildPipeline.BuildPlayer(options);

            if (report == null
                || report.summary.result
                    != BuildResult.Succeeded
                || report.summary.totalErrors > 0)
            {
                throw new InvalidOperationException(
                    "BuildPipeline.BuildPlayer failed.");
            }

            if (!File.Exists(outputPath))
                throw new InvalidOperationException(
                    "Build output not found: " + outputPath);

            Debug.Log(
                "CI build succeeded: " +
                report.summary.outputPath +
                ", size=" + report.summary.totalSize +
                " bytes, time=" +
                report.summary.totalTime.TotalSeconds +
                " sec");
        }
        finally
        {
            PlayerSettings.bundleVersion = oldVersion;
            if (isAndroid)
                EditorUserBuildSettings.buildAppBundle =
                    oldBundleOption;
        }
    }
}
```

**Đây là cấu hình dự án mẫu**, trong đó scene `Assets/Scenes/Bootstrap.unity` đã tồn tại và là scene đầu tiên. Khi áp dụng vào game khác, thay **hợp đồng scene đầu tiên** bằng đúng scene bootstrap của project; **đừng xóa validation** rồi mặc định mọi scene được đưa vào build đúng thứ tự.

### 8.3. Lệnh CI gọi build

```powershell
# Trong thư mục project, sau khi tests đạt.
$env:CI_TARGET = 'win64'
$env:CI_VERSION = '1.4.0'
$env:CI_GIT_SHA = 'a1b2c3d4'

& $env:UNITY_EDITOR_PATH -batchmode -quit `
    -projectPath (Get-Location).Path `
    -executeMethod CiBuildEntry.Run `
    -logFile 'Artifacts/Logs/build-windows.log'

if ($LASTEXITCODE -ne 0) {
    throw "Unity player build failed ($LASTEXITCODE)"
}

if (-not (Test-Path -LiteralPath 'Artifacts/Windows/Game.exe')
    -or -not (Test-Path -LiteralPath 'Artifacts/Windows/Game_Data')) {
    throw 'Missing Windows executable or Game_Data folder'
}
```

Đối với Windows, bản player thường gồm **file thực thi và thư mục dữ liệu tương ứng**, vì vậy **chỉ upload `Game.exe` là sai**. CI phải đóng gói **cả `Game_Data` và những file runtime phụ thuộc**; Unity version/build configuration có thể thêm files khác, nên kiểm artifact thực của target.

Để thử Android, đặt `CI_TARGET=android-apk` rồi dùng **runner có Android Build Support**. Với `android-aab`, phải bổ sung **release signing/versionCode** và quy định phát hành; `BuildResult.Succeeded` chưa chứng minh AAB đã ký đúng hoặc store sẽ chấp nhận.

### 8.4. Những vấn đề cần xử lý trong production

- **Active Build Target:** phải xác nhận target/module đã được cài và chuyển target đúng khi import/build; `BuildPipeline` không tự làm mọi cấu hình Editor/SDK chính xác trên mọi Unity version. Có thể dùng `-buildTarget` hoặc bước switch target trước theo workflow đã test.
- **Addressables:** nếu project dùng remote/local content, phải build/cập nhật Addressables content đúng phiên bản/target, và kiểm artifact chứa local catalog/bundles cần thiết **trước** player build. `BuildPipeline.BuildPlayer` một mình không chứng minh CDN đã được upload đúng.
- **Version số Android:** store yêu cầu `versionCode` tăng phù hợp. Đặt ở release metadata và xác minh không trùng với release đã phát hành.
- **Signing:** đưa keystore và passwords qua secret store trên **trusted release job**; không đặt trong Git hoặc truyền vào một PR không tin cậy. Đừng in `PlayerSettings.Android.keystorePass` vào log.
- **Windows output:** nếu tên executable hoặc folder khác, chỉnh kiểm artifact cho đúng. Nếu sau build cần nén, tạo manifest SHA-256 của **toàn bộ package**.
- **Build flags:** `BuildOptions.Development`/script debugging chỉ dùng khi cần kiểm thử; bản release có profile riêng, đừng để Development Build được upload lên store do quên cờ.
- **Biên dịch lại:** việc gọi `-executeMethod` yêu cầu C# Editor assembly biên dịch thành công. Nếu method không tìm thấy do script compile fail, CI phải fail và lưu Editor log.
- **Bản build không hoàn toàn bitwise deterministic:** timestamps, asset import, toolchains, signing và platform packaging có thể khác. Ghi **toolchain/environment manifest** để tái tạo có kiểm soát, đừng hứa SHA binary giống nhau trên mọi runner.

## 9. Workflow minh họa: GitHub Actions với Windows runner đã cài Unity

Ví dụ dưới đây **chỉ là khung tham khảo để chuyển vào workflow của dự án**, không phải tệp đã được tạo ngoài bài học. Giả định tổ chức có **self-hosted Windows runner** mang labels `windows` và `unity`, cài **PowerShell 7 (`pwsh`)**, Unity Editor đúng version/license, và khai báo **repository variable `UNITY_EDITOR_PATH`** chỉ chứa đường dẫn executable. Workflow PR này **không cấp release signing secrets**.

```yaml
name: Unity CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  compile-test-build:
    runs-on: [self-hosted, windows, unity]
    timeout-minutes: 90
    env:
      UNITY_EDITOR_PATH: ${{ vars.UNITY_EDITOR_PATH }}
      CI_TARGET: win64
      CI_VERSION: '1.4.0'
      CI_GIT_SHA: ${{ github.sha }}

    steps:
      - name: Checkout with Git LFS
        uses: actions/checkout@v4
        with:
          lfs: true

      - name: Prepare logs
        shell: pwsh
        run: |
          New-Item -ItemType Directory -Force `
            -Path 'Artifacts/Logs' | Out-Null
          if (-not (Test-Path -LiteralPath $env:UNITY_EDITOR_PATH)) {
            throw 'Unity Editor missing'
          }

      - name: Import and compile
        shell: pwsh
        run: |
          & $env:UNITY_EDITOR_PATH -batchmode -nographics -quit `
            -projectPath $pwd.Path `
            -logFile 'Artifacts/Logs/import.log'
          if ($LASTEXITCODE -ne 0) {
            throw 'Unity import/compile failed'
          }

      - name: EditMode tests
        shell: pwsh
        run: |
          & $env:UNITY_EDITOR_PATH -batchmode `
            -projectPath $pwd.Path `
            -runTests -testPlatform editmode `
            -testResults 'Artifacts/Logs/editmode.xml' `
            -logFile 'Artifacts/Logs/editmode.log'
          if ($LASTEXITCODE -ne 0) {
            throw 'EditMode runner failed'
          }
          [xml]$report = Get-Content 'Artifacts/Logs/editmode.xml' -Raw
          $root = $report.SelectSingleNode('/test-run')
          if ($null -eq $root -or
              [int]$root.GetAttribute('total') -le 0 -or
              [int]$root.GetAttribute('failed') -gt 0) {
            throw 'EditMode report invalid or failed'
          }

      - name: PlayMode tests
        shell: pwsh
        run: |
          & $env:UNITY_EDITOR_PATH -batchmode `
            -projectPath $pwd.Path `
            -runTests -testPlatform playmode `
            -testResults 'Artifacts/Logs/playmode.xml' `
            -logFile 'Artifacts/Logs/playmode.log'
          if ($LASTEXITCODE -ne 0) {
            throw 'PlayMode runner failed'
          }
          [xml]$report = Get-Content 'Artifacts/Logs/playmode.xml' -Raw
          $root = $report.SelectSingleNode('/test-run')
          if ($null -eq $root -or
              [int]$root.GetAttribute('total') -le 0 -or
              [int]$root.GetAttribute('failed') -gt 0) {
            throw 'PlayMode report invalid or failed'
          }

      - name: Build Windows player
        shell: pwsh
        run: |
          & $env:UNITY_EDITOR_PATH -batchmode -quit `
            -projectPath $pwd.Path `
            -executeMethod CiBuildEntry.Run `
            -logFile 'Artifacts/Logs/build.log'
          if ($LASTEXITCODE -ne 0) {
            throw 'Player build failed'
          }
          if (-not (Test-Path 'Artifacts/Windows/Game.exe') -or
              -not (Test-Path 'Artifacts/Windows/Game_Data')) {
            throw 'Player output missing'
          }

      - name: Upload evidence and player
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: unity-ci-evidence
          path: |
            Artifacts/Logs/
            Artifacts/Windows/
          if-no-files-found: warn
```

**Chú ý cú pháp:** ký tự nối dòng trong những lệnh PowerShell là dấu nháy ngược; nó chỉ hoạt động nếu không có ký tự không mong muốn ở cuối dòng. Nếu runner dùng **Windows PowerShell 5.1** thay `pwsh`, chỉnh `shell` hoặc cài PowerShell 7; có thể cần thay các flags theo Unity package version. Các biểu thức chứa `vars.UNITY_EDITOR_PATH` và `github.sha` là **cú pháp GitHub Actions**, không phải biến PowerShell.

### 9.1. Những gì workflow này kiểm — và chưa kiểm

**Đã minh họa:** checkout/LFS, import/compile, EditMode và PlayMode có XML guard, build Windows, upload log/artifact kể cả khi job fail.

**Chưa có trong workflow:** check license activation cụ thể, Android SDK/NDK build, test trên thiết bị, signed AAB, secure storage of keystore, versionCode monotonicity, Addressables publish, PR source trust policy, scene boot smoke, hash manifest và release approval. Đó là các **jobs/gates bổ sung bắt buộc nếu sản phẩm tuyên bố CI phát hành chính thức**.

### 9.2. Giảm chi phí bằng jobs có dependency rõ

Trong ví dụ một job tuần tự dễ hiểu và tránh phải import project ở ba runner khác nhau. Khi dự án lớn:

```text
validate-and-test (EditMode/PlayMode)
       |
       +--- windows-build --- windows-smoke ---+
       |                                     |
       +--- android-build --- android-smoke --+--- release-gate
       |                                     |
       +--- content-build --- content-verify -+
```

Mỗi job downstream phải lấy **đúng commit**, toolchain/profile và cần có cách chứng minh artifact thuộc build ID hiện tại. Nếu cho chạy build song song với tests, dùng `needs`/release gate để **không publish** khi tests sau đó fail. Đừng cố tái sử dụng một folder `Library` đang bị hai Editor ghi đồng thời như một cache “tối ưu”.

## 10. Đóng gói và nhận dạng artifact

### 10.1. Cấu trúc artifact nên chứa

```text
Artifacts/
├── Logs/
│   ├── import.log
│   ├── editmode.log
│   ├── editmode.xml
│   ├── playmode.log
│   ├── playmode.xml
│   └── build.log
├── Windows/
│   ├── Game.exe
│   └── Game_Data/...
├── Android/
│   └── Game.apk (CI test) hoặc Game.aab (release gate)
└── Evidence/
    ├── manifest.json
    ├── sha256.json
    └── build-report-summary.txt
```

Manifest tối thiểu mô tả **commit SHA, Unity Editor version, target platform, app version/build number, artifact path, Addressables content version/catalog, test suite counts, date (UTC) và workflow run ID**. Chỉ ghi giá trị được CI đo/nhận từ nguồn tin cậy; không tự phỏng đoán git commit từ tên branch.

### 10.2. Hash và kiểm sự đầy đủ

Trên Windows runner, có thể sinh hash cho files đã đóng gói:

```powershell
$rootPath = (Resolve-Path 'Artifacts/Windows').Path
New-Item -ItemType Directory -Force `
    -Path 'Artifacts/Evidence' | Out-Null

$records = Get-ChildItem -LiteralPath $rootPath -Recurse -File |
    Sort-Object FullName |
    ForEach-Object {
        $h = Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256
        [pscustomobject]@{
            relativePath = $_.FullName.Substring(
                $rootPath.Length).TrimStart('\','/')
            sha256 = $h.Hash
            sizeBytes = $_.Length
        }
    }

$records | ConvertTo-Json -Depth 3 |
    Set-Content -LiteralPath 'Artifacts/Evidence/sha256.json'
```

SHA-256 dùng để **đối chiếu artifact integrity**, không tự là chữ ký xuất xứ an toàn nếu cả manifest lẫn artifact đều do nguồn không tin cậy cung cấp. Với phát hành chính thức, dùng artifact signing/attestation và access controls phù hợp hệ phân phối.

### 10.3. Giữ bằng chứng khi CI thất bại

Upload `Editor.log`, `test.xml`, build report (nếu có), asset import trace và summary ngay cả khi job fail. Tuy vậy, đừng upload **Library toàn bộ** hoặc thư mục chứa keystore/licensing secrets. Cấu hình **retention** theo chính sách, và hạn chế quyền đọc artifacts nếu log có đường dẫn nội bộ hoặc thông tin cần bảo vệ.

**CI thành công nhưng artifact bị xóa do retention hết hạn không còn là bản có thể giao QA**. Release pipeline cần kho artifact có retention/version phù hợp và provenance/approval, không chỉ dựa vào một liên kết tạm thời của PR.

## 11. CI đa nền tảng: Windows, Android và Addressables

### 11.1. Windows player không phải Android player

Một dự án Unity có thể compile trong Windows Editor nhưng build Android thất bại do:

- Thiếu Android Build Support, Android SDK/NDK/JDK theo Editor đã cài.
- Plugin native chỉ hỗ trợ Windows, thiếu assembly define/Android library.
- Gradle dependencies xung đột, Android manifest merge lỗi hoặc target API không phù hợp.
- Shader variant/texture compression khác, keystore/versionCode không đúng.
- Một asset/scene phụ thuộc đường dẫn filesystem vốn chỉ tồn tại trên PC.
- Cấu hình IL2CPP, architecture, stripping hoặc platform conditionals `#if UNITY_ANDROID`.

Do đó nên có **Android build job** riêng theo cùng commit sau test gates. Một build `.apk` để QA cài thử khác với **bản `.aab` ký để phát hành qua store**. Nếu game dự kiến hỗ trợ thiết bị yếu, cần thử trên **player build/điện thoại thật**, không kết luận chỉ từ Android Gradle Build succeeded.

### 11.2. Các bước Android CI gợi ý

1. Runner chuẩn bị **Unity Editor + Android Build Support + SDK/NDK/OpenJDK** đúng version; xác nhận available modules.
2. Checkout cùng commit với test results, restore packages/LFS, cache theo Android target riêng.
3. Import/compile Android assembly path, chạy validation/tests được thiết kế cho target (EditMode/PlayMode Editor tests chỉ cung cấp bằng chứng trong Editor).
4. Build **development/test APK** theo `CiBuildEntry.Run` với `CI_TARGET=android-apk`; kiểm file tồn tại và BuildReport không có errors.
5. Cài lên thiết bị/emulator phù hợp, kiểm boot scene, input, permissions, crash log, basic assets; không dùng emulator thay toàn bộ test GPU/touch thật.
6. Với release candidate, chạy **trusted signing job** riêng tạo `AAB` hoặc artifact theo store, thiết lập versionCode/keystore credentials bằng secure injection.
7. Xác minh package ID, target SDK, architecture, signing identity và khả năng store/publisher chấp nhận trước khi phát hành.

**Không buộc tất cả PR chạy Android release signing.** Một PR chỉ thay C# gameplay vẫn có thể cần compile cho Android để phát hiện platform conditionals, nhưng không cần/không nên tiếp xúc khóa ký chính thức.

### 11.3. Content build có pipeline riêng nhưng phải nối đúng app version

Với dự án dùng **Addressables/AssetBundles**, hai loại outputs cần tương thích:

```text
                  Git commit X
                       |
                Unity app source
                 /          \
        Player build      Addressables content build
         (Windows/         (Windows/Android bundles)
          Android)                 |
            |                     |
       Application ID        Catalog + bundles + hashes
            |                     |
            +----------+----------+
                       |
              Compatibility validation
                       |
        Publish app/store + content release plan
```

- Không để **PR build** tự publish bundles lên production CDN; dùng staging, permissions và content release approval.
- Kiểm remote catalog URL theo **app version/platform/channel**, dependency graph và bundle hashes.
- Khi cần content update cho app đã phát hành, giữ **baseline/content state** của release tương ứng, không lẫn output của app version mới.
- Chạy smoke trên player build **cache trống** và **cache từ release trước**, vì CI chỉ build content không chứng minh client cũ load được.
- Nếu prefab remote yêu cầu class C# hoặc shader feature chưa có trong player, phải **app update** hoặc giữ compatible variant; không upload bundle rồi hy vọng client tự có code mới.

### 11.4. Khả năng tái hiện khi Android chỉ lỗi ở thiết bị thật

Giả sử Editor/Windows tests đều xanh, build Android thành công nhưng app lỗi sau splash screen trên thiết bị. Hãy gắn **build ID** vào Android artifact và thu:

- Android logcat/player log/crash trace có redaction.
- Thiết bị, Android version, ABI/graphics API và RAM.
- Package ID/versionCode, Unity Editor/IL2CPP/SDK versions.
- Scene bootstrap và Addressables local catalog có được đóng gói đúng không.
- Kết quả tái hiện từ **cùng APK/AAB** đã upload, không build lại mới rồi coi là artifact tương đương.

Khi lỗi nằm ở shader/graphics hoặc thermal throttling, cần GPU/Memory Profiler trên thiết bị; CI compilation thuần không có tín hiệu thay thế.

## 12. Bảo mật CI và tin cậy giữa nhánh PR với release

CI chạy **mã có thể thực thi**: Unity Editor scripts, `InitializeOnLoad`, asset import hooks, build processors, package scripts và các action của CI. Người có quyền thay đổi repository hoặc một dependency có thể ảnh hưởng đến code chạy trên runner.

### 12.1. Ranh giới cần giữ

| Loại workflow | Nguồn đầu vào | Quyền runner được cấp |
| --- | --- | --- |
| **Untrusted PR** (fork/external) | Chưa qua review. | Runner cô lập/ephemeral, quyền tối thiểu, **không** release secrets; cân nhắc không cấp quyền tới nội mạng. |
| **Trusted PR/internal** | Cùng tổ chức nhưng vẫn là code chưa merge. | License/build dependencies cần thiết, không mặc định cấp key phân phối. |
| **main build** | Commit đã merge và được bảo vệ. | Artifact storage/write giới hạn, test/build permissions. |
| **Release tag/manual approval** | Commit/tag bất biến đã đạt gates. | Signing, store publisher/CDN promotion permissions có audit. |

**Đặc biệt với self-hosted runner:** ngay cả khi workflow YAML **không truyền secrets cho PR**, runner có thể giữ Unity activation, cache credentials, network access hoặc workspace của job trước. Nếu PR từ bên ngoài có thể chạy code tùy ý trên máy đó, có rủi ro đánh cắp dữ liệu/persist. Hãy **chỉ chạy PR đáng tin trên runner tự quản**, hoặc dùng **máy/VM ephemeral cô lập không có bí mật** và đúng chính sách security của tổ chức. Không dùng ví dụ GitHub Actions ở phần 9 nguyên xi cho public fork PR trên máy phát hành có credentials.

### 12.2. Ký Android và khóa phát hành

- Lưu **keystore** ở secret store bảo vệ, mã hóa và có phân quyền riêng; mật khẩu và alias được cấp chỉ cho job được phê duyệt.
- Không commit `.keystore`/`.jks` hoặc dump `PlayerSettings` chứa password; không đưa keystore vào build cache/artifact.
- Có kế hoạch backup/rotation/recovery theo chính sách Android signing hiện hành; mất khóa có thể ảnh hưởng khả năng cập nhật app.
- Dùng app version/versionCode đúng release policy; ghi **signing certificate fingerprint** nếu cần kiểm định, không log private key.
- Chỉ upload artifact **đã qua validation**. Nếu store reject, ghi rõ lỗi signing/policy khác với BuildPipeline compile failure.

### 12.3. Supply-chain và package integrity

Một package Unity từ registry/Git có thể thay đổi code hoặc importer. Nên:

1. Ghim version package, dùng `packages-lock.json`/Git commit pin khi thích hợp.
2. Bảo vệ package registries và credentials; không đặt token đọc registry trong URL/log.
3. Review plugin native/Editor scripts trước khi cho chạy trên release runner.
4. Ghi danh sách dependencies/Editor version vào manifest hoặc SBOM phù hợp.
5. Quản lý GitHub Actions/CI dependencies theo chính sách: version pin, hạn chế scopes và giữ workflow definitions được code review.
6. Dùng job isolation và permissions tối thiểu cho artifact upload/CDN publishing.

**Không coi một hash trong file manifest tự nó là chữ ký bảo đảm nguồn gốc**: nếu nguồn không tin cậy thay được artifact và manifest, hash vẫn có thể “khớp”. Với release cần attestation/signature từ hệ có quyền và key management riêng.

## 13. Hiệu quả CI và khả năng phát hiện lỗi

### 13.1. Đo thời gian từng stage

| Stage | Chỉ số nên ghi | Tối ưu có thể thử |
| --- | --- | --- |
| Checkout/LFS | Bytes và thời gian tải. | Tránh tải nội dung không dùng ở job, LFS policy hợp lý. |
| Import/Compile | Thời gian asset import, package resolution, compiler errors. | Library/Unity Accelerator theo key/phiên bản phù hợp. |
| EditMode tests | Duration, số tests, failures, skipped, flaky retries. | Test thuần logic, dữ liệu nhỏ, gom suite hợp lý. |
| PlayMode tests | Scene load, coroutine stalls, số tests, memory. | Fixture nhỏ, preload assets, giảm phụ thuộc thứ tự. |
| Windows/Android build | Shader/IL2CPP/Gradle time, artifact size. | Build cache/toolchain đúng và chọn worker đủ CPU/RAM. |
| Artifact upload | Bytes, timeout, retention. | Gói artifacts cần thiết, không upload toàn bộ Library. |

**Đo median, p95 build duration và failure rate theo nhiều lần chạy**, không chỉ lần build tốt nhất. Một CI nhanh nhưng mất báo cáo lỗi hoặc thất bại ngẫu nhiên trong mỗi hai lượt sẽ làm đội chậm hơn.

### 13.2. Tối ưu DAG phải tính thời gian setup thực

Giả sử **kịch bản đơn giản hóa** có tổng thời gian:

| Công đoạn | Thời gian giả định |
| --- | ---: |
| Checkout/import/compile | **10 phút** |
| EditMode tests | **3 phút** |
| PlayMode tests | **7 phút** |
| Windows build | **12 phút** |
| Android build | **18 phút** |

**Giả định quan trọng:** thời gian Windows/Android build ở bảng **đã bao gồm overhead chuẩn bị/import riêng trên runner tương ứng**, hoặc artifact/cache setup đã được tính trong số này; hai build jobs có runners độc lập và đủ license capacity. Không cộng import 10 phút **lần nữa** nếu nó đã được tính vào từng build stage của mô hình.

Nếu chạy **tuần tự** tất cả:

\[
T_{\mathrm{serial}}=10+3+7+12+18=50\ \text{phút}.
\]

Nếu sau quality gate chạy **Windows và Android song song**:

\[
T_{\mathrm{parallel}}=10+3+7+\max(12,18)=38\ \text{phút}.
\]

Tiết kiệm lý tưởng **12 phút**, tương ứng **24%** so với 50 phút. Con số này **không phải benchmark CI thật**. Nếu chỉ có một runner hoặc giới hạn license/CPU/memory khiến hai builds tranh tài nguyên, song song có thể chậm hoặc fail hơn; cần đo thực tế.

### 13.3. Flaky tests không được giấu

Một PlayMode test phụ thuộc thứ tự callbacks, đồng hồ thực hoặc tài nguyên scene chưa load có thể fail một lần rồi pass lần sau. Nguyên tắc:

- Lưu **tên test, seed, scene, environment và log** của lần fail.
- Nếu retry vì hạ tầng, ghi số lần retry và trạng thái **flaky** thay vì chỉ hiển thị run cuối xanh.
- Fix state ownership, teardown, timing và test fixtures; không tăng timeout vô hạn để né race.
- Với test không ổn định đang quarantine, phải có **owner, thời hạn và coverage thay thế**; không xem nó như một kiểm tra phát hành đã pass.
- Tách test có tính ngẫu nhiên/gameplay simulation thành **deterministic seed/test clocks** khi kiến trúc cho phép.

### 13.4. Quality gates nên công bố dashboard gì?

Một dashboard gọn gồm **CI success rate**, import/compile time, test counts/pass/fail/ignored, build durations từng platform, artifact size, smoke install/boot status, cache hit và failure breakdown. Đi kèm commit SHA, Unity version, app version, timestamp và link tới logs/report. Chỉ số này giúp phân biệt **import regression do asset lớn** với **test regression do gameplay** hoặc **Android Gradle lỗi do SDK mới**.

## 14. Bài thực hành: thiết kế pipeline cho game StarForge

**Bối cảnh giả định:** nhóm làm game Unity `StarForge` (PC Windows + Android), chứa scene `Bootstrap`, `Menu`, `Arena`, các prefab nhân vật và cửa tương tác. Nhóm dùng Git + Git LFS cho `.fbx`/`.psd`, Unity Test Framework, có remote content Addressables theo target. Mỗi bản phát hành phải có **EditMode, PlayMode, Windows/Android builds, smoke và artifact provenance**.

### 14.1. Dữ liệu đầu vào

| Nhóm | Dữ kiện trong bài tập |
| --- | --- |
| Source | Commit `7f21c8e`, app version `1.6.0`, Unity Editor cố định theo `ProjectVersion.txt`. |
| PR #101 | Có thay đổi `DoorPresentation.cs`, 48 EditMode tests và 12 PlayMode tests. |
| Test PR #101 | EditMode: **47 passed, 1 failed, 0 skipped**; PlayMode: **12 passed, 0 failed**. |
| PR #102 | Một contributor từ fork mở PR, workflow định chạy trên self-hosted runner có quyền release signing. |
| Windows artifact dự kiến | `Game.exe` **24 MB** + `Game_Data` và dependencies **396 MB**, tổng **420 MB**. |
| Android test APK dự kiến | **145 MB**. |
| Logs/report minh họa | **5 MB** cho một bộ artifacts. |
| Artifact storage quota bài tập | **550 MB** cho một lần upload, không thể tăng ngay. |
| Timings giả định | Checkout/import/compile **11 phút**, EditMode **4 phút**, PlayMode **6 phút**, Windows build **15 phút**, Android build **20 phút**. |
| Hạ tầng song song | Có **hai runner build riêng** và đủ license; số build-stage đã gồm import overhead riêng của từng runner. |
| Release condition | Không phát hành nếu test bắt buộc fail, build/smoke thiếu, artifact thiếu hoặc release signing chưa được chấp thuận. |
| Remote content | Addressables catalog staging/production theo `app version/platform`; PR không có quyền publish production. |

**Phạm vi dữ liệu:** sizes/timings/tests đều là **giả định học tập**, không phải phép đo sản phẩm. PR #101 và PR #102 là **hai tình huống khác nhau**; không cộng số test của chúng hoặc giả định chúng dùng cùng commit. Quota 550 MB áp cho **một upload** trong kịch bản; ngoài đời artifact service có chính sách và giới hạn riêng.

### 14.2. Câu hỏi

1. Vẽ pipeline từ checkout/LFS đến import, EditMode, PlayMode, Windows/Android build, smoke và release. Đặt **quality gates** rõ; stage nào có thể song song?
2. PR #101 có Unity import/compile thành công và Windows build có file `Game.exe`, nhưng **một EditMode test fail**. Có được đánh `CI PASS` hay publish artifact lên release channel không? Vì sao?
3. Giả sử EditMode report bị thiếu hẳn dù command trả exit code 0. Pipeline nên báo lỗi loại nào? Nó khác **test assertion failure** thế nào?
4. Một contributor ở PR #102 từ fork chỉnh Editor script. Vì sao không được chạy nó trên runner giữ **keystore/license credentials** và quyền upload production? Chọn cách phân quyền hợp lý.
5. Tính tổng dung lượng **Windows player**, tổng bộ **Windows + Android + logs**, và xác định có vừa **quota 550 MB/1 upload** không. Nếu không, gợi ý cách đóng gói/chia artifact mà không làm mất dữ liệu player.
6. Theo timings đã cho, tính **thời gian tuần tự** khi build Windows rồi Android sau test, và thời gian nếu **hai build job song song** sau quality gate. Tiết kiệm bao nhiêu phút và bao nhiêu phần trăm so với tuần tự?
7. Người kiểm thử tải được `Game.exe` nhưng thiếu `Game_Data`. Đây là lỗi ở stage nào, có thể coi Windows artifact đủ để smoke không?
8. Android build test APK thành công nhưng chưa có keystore release và `versionCode` chưa được kiểm. Có được phát hành lên store không? Tách **build**, **signing** và **store verification**.
9. Đội giữ Editor đúng version nhưng quên `git lfs pull`. Một `.fbx` trở thành pointer text trên runner. Pipeline phải phát hiện thế nào và vì sao không nên chỉ import lại rồi cho qua?
10. Một remote prefab v1.6 có component C# chưa tồn tại trong app v1.5 và CI vừa build Addressables content thành công. Hãy chỉ ra **content compatibility gate** trước khi publish CDN.
11. Đề xuất **ít nhất tám test failure injection**: thiếu `.meta`, thiếu LFS bytes, import error, empty test suite, PlayMode fail, missing player Data, license timeout, Android Gradle fail, signing missing, CDN catalog mismatch.
12. Hãy viết một **release decision** theo từng trường hợp: PR #101, PR #102, build Windows thiếu Data, và release candidate sau khi đã sửa mọi lỗi nhưng **chưa chạy smoke Android**.

### 14.3. Gợi ý tự đối chiếu

- Pipeline tối thiểu: **checkout + LFS/metadata → environment/license → import/compile → EditMode + PlayMode → Windows/Android builds → artifact validation → player/device smoke → signing/publish approval**. Song song hóa builds **sau khi** tests đạt hoặc chạy sớm nhưng bắt buộc gate publish.
- PR #101 **Fail** do EditMode có 1 assertion fail; PlayMode pass không xóa lỗi EditMode. Có thể upload artifact **nội bộ để debug** theo policy nhưng **không** xem là release-ready hoặc tự publish.
- **Missing report với exit 0:** đánh **runner/report contract failure** (không đủ bằng chứng test), khác với assertion result `failed=1` trong XML đã được sinh. Không tự ghi “0 failed” nếu không có báo cáo.
- PR #102 không được chạm **self-hosted release runner** có secrets/privileged access; chạy trên **ephemeral isolated untrusted runner** hoặc yêu cầu review/trusted workflow tách biệt. Kể cả không inject keystore vào env, runner có thể chứa secrets lâu dài.
- Windows: `24+396=420 MB`. Tổng gồm Android và logs `420+145+5=570 MB`, **vượt quota 550 MB đúng 20 MB**. Có thể chia upload Windows/Android/logs thành artifacts riêng, retention/lifecycle rõ; **không bỏ `Game_Data`** chỉ để làm file nhỏ.
- **Tuần tự:** `11+4+6+15+20=56 phút`. **Hai build song song:** `11+4+6+max(15,20)=41 phút`. Tiết kiệm **15 phút**, khoảng `15/56×100≈26,8%`; chỉ có ý nghĩa theo giả định runner/license đã cho.
- Chỉ có `Game.exe` là **artifact packaging failure**, không đủ để smoke như một Windows player. Phải có thư mục dữ liệu/dependencies của build.
- APK/AAB thành công từ BuildPipeline **chưa** nghĩa là store-ready: thiếu signing, versionCode/platform checks và device/store verification.
- Git LFS pointer text có thể hiện như asset bị hỏng/metadata mismatch. Kiểm thực tế LFS checkout, file type/size và import; không chữa bằng cách xóa `.meta` để Unity tạo GUID mới.
- Content v1.6 chưa tương thích code v1.5: tách catalog theo version/platform, giữ bản cũ hoặc yêu cầu nâng app, không publish chung `latest` cho cả hai.
- Release candidate **chưa chạy Android smoke** là **Not Verified/Blocked theo gate**, không phải Pass chỉ vì Android Gradle/IL2CPP đã dựng xong. Release owner phải lấy bằng chứng đã chạy trên thiết bị/target theo chính sách.

## 15. Chẩn đoán lỗi CI thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách sửa hoặc xác minh |
| --- | --- | --- |
| Unity chạy local nhưng CI fail import | Library cache cũ, thiếu package, license hoặc version Editor khác. | Ghi toolchain, chạy clean import, xem import log. |
| Scene prefab mất tham chiếu trong runner | Thiếu hoặc thay `.meta`/GUID, merge YAML sai. | Restore asset+meta đúng commit, review Smart Merge. |
| Model/texture không mở được trong CI | Git LFS chỉ checkout pointer. | Kiểm LFS pull và kích thước/kiểu file trước import. |
| Package resolve fail ngẫu nhiên | Registry/Git dependency hoặc token/network. | Version pin, retry có giới hạn, phân loại infrastructure. |
| Compile fail chỉ trên Android | `#if UNITY_ANDROID`, native plugin hoặc asmdef platform refs. | Android compile/build job, sửa platform defines/references. |
| Script chạy được Editor nhưng player missing type | Lỡ tham chiếu `UnityEditor` trong runtime, stripping/AOT khác. | Assembly separation, IL2CPP/player build tests. |
| Tests report không được sinh | Sai CLI options, test assembly không phát hiện, runner crash. | Bắt buộc XML tồn tại, `total>0` và exit status. |
| Tests `total=0` nhưng pipeline xanh | Không có assertion cho số tests, sai platform filter. | Report gate với min count, kiểm test discovery. |
| PlayMode treo trong batch | Coroutine phụ thuộc scaled time, fixture còn object, đợi input/hardware. | Timeout, teardown, unscaled deadlines và isolate tests. |
| Screenshot/GPU tests lỗi với `-nographics` | Không có graphics device. | Graphics-enabled player/runner, không ép headless. |
| Windows build success nhưng không mở | Artifact chỉ có `.exe`, thiếu `_Data`/runtime files. | Check full output, install/launch smoke. |
| Android APK build không thành công | Thiếu SDK/NDK/JDK/Gradle dependencies hoặc config manifest. | Version match modules, upload Gradle log. |
| Android build xong nhưng store reject | Chưa ký đúng, versionCode trùng, target API/policy. | Trusted release job và store validation. |
| Build output trùng phiên bản cũ | Artifact path cache/stale workspace không sạch. | Clean output trước build, commit/version manifest, checksums. |
| Build xanh nhưng thiếu local Addressables | Content build/profile sai hoặc local catalog không copy. | Build layout/report, smoke fresh install/offline. |
| Remote prefab thiếu script | C# type không có trong app hoặc content catalog sai version. | App-content compatibility gate. |
| Import được nhưng build mất quá nhiều RAM | Shader variants/asset import và parallel jobs cạnh tranh. | Memory profile, giảm concurrency, runner sizing. |
| CI xanh sau retry nhưng hay đỏ lần đầu | Flaky tests, race/clock/scene order. | Theo dõi retry và sửa test determinism. |
| Runner không đủ Unity seats | License/activation contention. | Quản lý license pool/capacity, fail infra riêng. |
| PR có quyền ký release | Secrets injection hoặc self-hosted runner dùng chung không cô lập. | Trusted/isolated runners, protected environments. |
| Logs chứa keystore pass/token | Debug/CLI in environment vars, log SDK quá chi tiết. | Redact logs, rotate secret, hạn chế upload. |
| Cache giúp pass nhưng clean build fail | Dependency không vào repo hoặc cache chứa dữ liệu bị quên. | Clean baseline, kiểm LFS/meta/manifest, cache chỉ tối ưu. |
| Build artifact từ sai commit | Trigger/tag và checkout ref không cố định, dùng branch head. | Pin commit SHA và manifest, audit workflow. |

### 15.1. Mỗi failure phải có chủ sở hữu và bằng chứng

Một lỗi `BuildPipeline` phải có **target, scene list, BuildReport.result, error message, Unity Editor version, commit và runner identity**. Lỗi NUnit phải có **test case, exception/stack trace, XML result, environment và cách chạy lại tại local**. Lỗi packaging phải có **danh sách files/hash**. Đừng tạo một nhãn chung “CI failed” khiến đội mất hàng giờ chỉ để tìm bước đầu tiên gặp sự cố.

### 15.2. Không lấy log thành công của bước trước làm bằng chứng bước sau

EditMode tests pass không chứng minh PlayMode tests đã chạy. `BuildReport.result=Succeeded` không chứng minh app boot trên Android, cũng không chứng minh bundle CDN đã publish đúng. Hãy tách **stage status + artifact evidence** để người kiểm tra biết chính xác phần nào đã được xác nhận.

## 16. Checklist trước khi coi Unity CI đạt yêu cầu

### Repository và khả năng tái hiện

- [ ] Repo có `Assets`, `Packages`, `ProjectSettings` và các `.meta` cần thiết; không commit `Library`/`Temp`/file build không chủ đích.
- [ ] `ProjectVersion.txt` và package manifest/lock phù hợp Editor/Package Manager policy.
- [ ] `.gitignore` và `.gitattributes`/Git LFS được kiểm, không có pointer thay cho asset bytes.
- [ ] Cấu trúc scene/prefab sau merge không có missing references và test bootstrap scene hợp lệ.
- [ ] Có một **clean import** kiểm chứng source vẫn đầy đủ khi không có cache.

### Build environment và runner

- [ ] Unity Editor version, modules, license và Android toolchain đã được kiểm trên runner.
- [ ] Không có hai Unity processes cùng ghi một `Library`/project workspace.
- [ ] Cache key phân tách Unity version/package/platform và không chứa secrets.
- [ ] PR không tin cậy không chạy trên runner có keystore, release credentials hoặc quyền mạng nhạy cảm.
- [ ] Có timeout, logs, resource budget và người sở hữu job hạ tầng.

### Compile, test và chất lượng

- [ ] Import/compile fail khi có compiler errors, package import lỗi hoặc Editor process không thành công.
- [ ] EditMode test XML có số test thực chạy và được kiểm `failed=0` theo quality policy.
- [ ] PlayMode tests có fixtures độc lập, teardown sạch và kết quả XML được kiểm riêng.
- [ ] Các tests bị skipped/quarantined được ghi rõ, không âm thầm tính là pass release coverage.
- [ ] Các phép thử GPU/audio/device thực không bị thay bằng headless Editor tests.
- [ ] CI có quality gate không cho build/phát hành trái policy khi test fail hoặc report thiếu.

### Player build và artifacts

- [ ] Có `CiBuildEntry`/build entrypoint tái sử dụng được ở local, target và scene bootstrap được validate.
- [ ] Windows artifact gồm executable, `_Data` và mọi runtime dependencies bắt buộc.
- [ ] Android test APK/build và signed AAB release được phân biệt, kiểm SDK/ABI, versionCode và key identity.
- [ ] Khi dùng Addressables, content build/catalog/bundles đúng target/version được kiểm trước player/release.
- [ ] Artifact có commit SHA, Unity Editor/version, target, app version, BuildReport và test results.
- [ ] Logs và manifest/checksum được lưu; artifact không bị stale hoặc ghép từ nhiều commits.
- [ ] Có player install/boot smoke trên nền tảng được hỗ trợ, không chỉ `BuildResult.Succeeded`.

### Phát hành và vận hành

- [ ] Release signing/store/CDN credentials chỉ cấp ở workflow tin cậy và có phê duyệt.
- [ ] Artifact upload có retention phù hợp, hạn chế quyền xem logs và không chứa secrets.
- [ ] Có chính sách version/channel, canary/rollback và kiểm tương thích remote content khi update game.
- [ ] Có báo cáo CI success/failure, test counts, elapsed time/variance và artifact sizes.
- [ ] Lỗi có classification, owner, cách tái hiện và không bị “sửa” bằng cách lờ quality gate.

**Tự kiểm cuối:** lấy một commit mới trong repo và một runner sạch; nếu có thể tạo **cùng loại artifact**, chỉ rõ **EditMode/PlayMode tests nào đã chạy**, tìm lại **BuildReport, logs và metadata**, và phát hiện ngay khi một test/cảnh/asset biến mất khỏi pipeline, thiết kế CI đã đạt nền tảng kiểm chứng tốt. Nó vẫn cần **QA chơi thật, hiệu năng thiết bị và phê duyệt phát hành** trước khi sản phẩm được phân phối.

## Tài liệu tham khảo chính thức

- [Unity Manual — Command-line arguments](https://docs.unity3d.com/Manual/EditorCommandLineArguments.html): `-batchmode`, `-projectPath`, `-executeMethod` và logging theo Unity version.
- [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/manual/index.html): EditMode, PlayMode, NUnit và Test Runner.
- [Unity Scripting API — BuildPipeline.BuildPlayer](https://docs.unity3d.com/ScriptReference/BuildPipeline.BuildPlayer.html): xây dựng player từ Editor code.
- [Unity Scripting API — BuildReport](https://docs.unity3d.com/ScriptReference/Build.Reporting.BuildReport.html): build result/summary và chẩn đoán.
- [Unity Manual — Assembly definitions](https://docs.unity3d.com/Manual/ScriptCompilationAssemblyDefinitionFiles.html): tách runtime/editor/test assemblies và reference graph.
- [Unity Manual — Version control](https://docs.unity3d.com/Manual/Versioncontrol.html): serialization, visible meta và collaboration.
- [Unity Manual — UnityYAMLMerge](https://docs.unity3d.com/Manual/SmartMerge.html): merge scene/prefab YAML có kiểm soát.
- [Unity Manual — Build Profiles / Build Settings](https://docs.unity3d.com/Manual/BuildSettings.html): lựa chọn scenes/target và cấu hình build theo Editor version.
- [Unity Manual — Android development](https://docs.unity3d.com/Manual/android.html): Android Build Support, toolchain và đóng gói.
- [Unity Addressables package](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/index.html): content builds, catalogs, local/remote dependencies.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): CPU/GC/memory và chẩn đoán performance trên player build.
- [Git LFS](https://git-lfs.com/): version control cho binary assets lớn.
- [GitHub Actions — workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions): dependency jobs, event triggers và artifact steps.
- [GitHub Actions — Security](https://docs.github.com/en/actions/security-for-github-actions): runner, secrets, permissions và untrusted pull requests.

> **Lưu ý phiên bản:** CLI flags, XML test report, `BuildPipeline`/`BuildReport`, Android `buildAppBundle`, signing, Build Profiles và Unity licensing có thể thay đổi theo **Unity Editor, Unity Test Framework, Android toolchain và nền tảng CI**. Các snippets C#, PowerShell và YAML là **tài liệu thiết kế minh họa**, chưa được biên dịch/chạy trên một Unity project thực. Trước khi dùng trong production, kiểm API đúng phiên bản, cấu hình runner/license hợp lệ, chạy thử trên repo riêng và xác nhận **player artifact + test results trên môi trường đích**.
