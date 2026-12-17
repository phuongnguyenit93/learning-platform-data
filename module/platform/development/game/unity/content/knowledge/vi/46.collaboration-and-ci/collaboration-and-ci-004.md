# Khóa phiên bản Editor, package và cấu hình môi trường

“Máy tôi chạy được” không phải tiêu chuẩn phát hành. Một dự án Unity có thể mở trên máy lập trình viên A nhưng báo lỗi trên máy B: hai người dùng khác **Unity Editor patch version**, Package Manager giải quyết một package con khác nhau, máy CI thiếu Android Build Support, một prefab mất tham chiếu vì file `.meta` không được commit, hoặc Player build bằng scripting backend khác bản đã kiểm thử. Ngay cả khi C# source không đổi, môi trường có thể làm scene, shader, animation, input và IL2CPP hoạt động khác.

Bài thuộc chương **Cộng tác và CI** của module **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject/prefab, viết C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo trên thiết bị đích. Mục tiêu là xây một **hợp đồng môi trường có thể tái dựng**: ai checkout cùng commit cũng biết phiên bản Unity, package, cấu hình project, toolchain và đường kiểm chứng Player. Build thành công phải gắn với source và cấu hình xác định, không chỉ xuất một file thực thi.

Ví dụ xuyên suốt là game giả định **Harbor Runner** gồm scene `Bootstrap`, `MainMenu`, `Gameplay`, dùng Input System, Addressables và một plugin đăng nhập. Nhóm có hai lập trình viên Windows, một người thiết kế nội dung và CI build Windows x64; sau đó mở rộng Android. **Các tên, phiên bản và số liệu bài thực hành là dữ kiện minh họa, không phải thông số được xác minh cho project cụ thể.**

**Sau bài học, bạn có thể:**

- Phân biệt khóa **Editor**, **dependency trực tiếp/gián tiếp**, **asset/project settings** và **môi trường build native/CI**.
- Giải thích vai trò của `ProjectSettings/ProjectVersion.txt`, `Packages/manifest.json`, `Packages/packages-lock.json`.
- Quản lý GUID, `.meta`, serialization, Git/LFS và xung đột scene/prefab để tránh mất reference khi cộng tác.
- Tạo pipeline từ **clean checkout** đến import, kiểm thử, build, Player smoke và artifact có provenance.
- Viết **Editor build method C#** và runner PowerShell có kiểm tra version/drift, thất bại rõ khi môi trường sai.
- Thiết kế cache an toàn, ma trận build theo nền tảng, quy trình nâng Unity/package và rollback.
- Phân biệt **tái lập về hành vi** với **binary giống nhau từng byte**, rồi đưa ra bằng chứng đo được.

## 1. “Khóa phiên bản” cần khóa những tầng nào?

Đừng chỉ ghi một số phiên bản trên wiki. Hãy xác định những tầng cấu hình có thể làm hai máy build khác nhau:

| Tầng | Cần cố định | Chứng cứ/nơi quản lý | Hậu quả khi trôi |
| --- | --- | --- | --- |
| **Unity Editor** | Version patch/revision, build modules theo target. | `ProjectVersion.txt` và CI image/Unity Hub. | Serialization/import/API/build pipeline thay đổi. |
| **UPM packages** | Dependency trực tiếp và cây phụ thuộc gián tiếp. | `Packages/manifest.json` + `packages-lock.json`. | Input/URP/Addressables/SDK dùng các bản khác. |
| **Project settings** | Graphics/Quality/Physics, Player Settings, API Compatibility, scripting defines. | `ProjectSettings/` và các config asset trong `Assets/`. | Runtime/hiệu năng khác dù scripts như nhau. |
| **Assets và GUIDs** | Scene, prefab, ScriptableObject, importer settings và `.meta`. | Source control gồm asset + metadata. | Missing Script, reference mất, model/texture import lại khác. |
| **Native toolchain** | OS image, SDK/NDK/JDK, Xcode, MSVC, architecture. | CI runner specification/module inventory. | Gradle/Xcode/IL2CPP compile/link lỗi. |
| **CI workflow** | Command, target, tests, cache key, artifact policy. | Workflow/script được version control. | Hai runner chạy lệnh khác nhau. |
| **Services/config** | Environment, feature flags, endpoints, signing policy. | Config được review; secrets ở secret manager. | Build thử nghiệm trỏ nhầm production hoặc mất quyền. |

**Khóa không có nghĩa đóng băng mãi mãi.** Nhóm vẫn cập nhật Unity hoặc SDK khi có yêu cầu chức năng/bảo mật; điểm khác biệt là mọi thay đổi phiên bản đều có **PR, lý do, người review, test và kế hoạch rollback**.

### Hai cấp độ tái lập

1. **Tái lập chức năng:** cùng commit, cùng môi trường khai báo, chạy cùng luồng build và smoke tests cho kết quả hành vi tương đương.
2. **Tái lập bit-for-bit:** file artifact có cùng hash; yêu cầu cao hơn vì timestamp, signing, packaging, file order, compression hoặc native toolchain có thể tạo khác biệt.

Trước tiên hãy đạt **cấp độ 1**. Hai tệp Player có hash khác nhau không tự chứng minh gameplay khác, nhưng hai máy đều mở được Editor cũng **không chứng minh** build tái lập được.

## 2. Khóa Unity Editor bằng ProjectVersion.txt

Unity lưu phiên bản Editor project sử dụng trong `ProjectSettings/ProjectVersion.txt`. Dạng nội dung có thể thấy, **chỉ để minh họa cấu trúc**:

```text
m_EditorVersion: 6000.0.XXf1
m_EditorVersionWithRevision: 6000.0.XXf1 (revision-hash)
```

`XX` và `revision-hash` là **ký hiệu minh họa, không phải phiên bản Unity cài được**. Không chép chúng vào dự án thật. Trên project thực, lấy version/revision do Editor ghi và dùng đúng bản được cài trong Unity Hub hoặc CI image.

**Quy trình cho nhóm:**

- Clone project trước khi mở; kiểm tra `ProjectVersion.txt`, cài **đúng Editor patch** và modules của build target.
- Không mở rồi **Save Project/scene** bằng một phiên bản Unity gần giống và tự cho đó là nâng cấp hợp lệ.
- Khi nâng Editor, chỉ một branch được phép tạo migration-generated changes. Review asset serialization, shader import, renderer pipeline, packages và ProjectSettings trước khi merge.
- Trong CI, so **`Application.unityVersion` của Editor đang thực thi** với giá trị yêu cầu; không chỉ tin đường dẫn folder.
- Nếu dự án dùng **Build Profiles**, lưu và xác minh đúng profile/target. Build profile, active target và những override quan trọng phải được chọn rõ, không trôi theo trạng thái Editor lần trước.
- Ghi các thành phần ngoài `ProjectVersion.txt`: Android Build Support, OpenJDK, Android SDK/NDK, Xcode, compiler/toolchain desktop theo yêu cầu platform.

**Cẩn trọng:** thay tay chuỗi `m_EditorVersion` không thực hiện migration. Editor mới có thể đổi Asset Serialization, import pipeline hoặc APIs; phải để Unity mở/nâng project trên branch có backup và sau đó xác minh Player. Không coi “không có compiler error” là chứng cứ scene/prefab/cutscene vẫn đúng.

## 3. Khóa package: manifest.json và packages-lock.json

`Packages/manifest.json` khai báo các package **trực tiếp** mà project cần và những thông tin registry liên quan. `Packages/packages-lock.json` ghi nhận **graph dependency đã được Unity Package Manager giải quyết**, bao gồm dependency gián tiếp theo cấu trúc do Unity tạo.

```text
Packages/
├── manifest.json       ← danh sách yêu cầu trực tiếp
└── packages-lock.json  ← graph dependency đã resolve

Project requirements + package registries + constraints
                       │
                       ▼
             UPM resolves versions
                       │
                       ▼
          lockfile + imported package content
                       │
                       ▼
                C# compile / Player
```

| Tệp | Nội dung/quyền sở hữu | Khi nào được đổi? |
| --- | --- | --- |
| `manifest.json` | Package trực tiếp, version/URL, scoped registry setup khi có. | Thêm/xóa/nâng package có chủ đích và review. |
| `packages-lock.json` | Phiên bản/nguồn/dependency tree đã resolve theo cơ chế UPM. | Resolver cập nhật do manifest/constraints hoặc nâng package được chấp thuận. |

**Commit cả hai** khi dùng workflow UPM thông thường. Không xóa `packages-lock.json` trong CI vì nghĩ “Unity tự tạo lại giống hệt”; việc resolve có thể khác do constraints, registry hoặc môi trường. **Lockfile không bảo đảm một registry còn tồn tại, credential hợp lệ, package không bị thay/thu hồi, hoặc plugin native tương thích.**

### Ví dụ mô tả, không phải cấu hình được khuyến nghị

```json
{
  "dependencies": {
    "com.unity.inputsystem": "1.11.0",
    "com.unity.addressables": "2.2.2"
  }
}
```

Hai version chỉ **minh họa cú pháp khai báo số phiên bản**; không mặc định chúng tồn tại hoặc tương thích với Unity version bạn dùng. Dự án thật phải chọn package qua registry/tài liệu đúng Editor và để UPM ghi lockfile, rồi review diff trước khi commit.

### Nguồn package cũng là một phần của bản khóa

- **Registry/Scoped Registry:** khóa URL/scope đã review; cung cấp token qua secret store của CI, không commit credentials.
- **Git package:** ưu tiên tag/revision/commit bất biến đã kiểm chứng thay cho branch luôn thay đổi; runner phải có quyền truy cập và có chính sách tin cậy nguồn package.
- **Local/embedded package:** đường dẫn phải tái dựng được trong clean checkout; phụ thuộc `file:...` trỏ ổ đĩa riêng của nhân viên sẽ hỏng trên CI.
- **SDK nằm trong Assets/Plugins:** có thể không đi qua UPM lock; version và native import settings phải được quản lý riêng.
- **PackageCache/Library:** cache phục vụ tốc độ import, **không phải nguồn sự thật** cho dependency.

Không sửa bằng tay graph trong lockfile để “ép version”. Dùng Package Manager/manifest làm đầu vào, cho resolver cập nhật, kiểm tra những dependency gián tiếp đã đổi. Nếu CI import làm lockfile thay đổi dù PR không hề nâng package, **fail và tìm nguyên nhân** thay vì commit thay đổi không review.

## 4. Quản lý assets và GUIDs để cộng tác không làm hỏng scene

Unity dùng **GUID** từ các file `.meta` để liên kết script, prefab, material, texture và nhiều tham chiếu serialized khác. Nếu ai đó commit `PlayerController.cs` nhưng bỏ quên `PlayerController.cs.meta`, máy khác có thể tạo GUID mới và scene báo **Missing Script** dù tên file vẫn đúng.

**Những mục thường cần version control:** `Assets/` cùng `.meta`, scene, prefab, ScriptableObject, scripts, assembly definitions, render pipeline config, Addressables settings, `Packages/`, `ProjectSettings/` và CI scripts/test fixtures. **Những mục thường không cần commit:** `Library/`, `Temp/`, `Obj/`, `Logs/`, `Builds/`, `UserSettings/`, IDE caches. Có thể có ngoại lệ theo team workflow; không xóa hàng loạt những tệp đã được dự án cố ý quản lý.

Ví dụ `.gitignore` rút gọn:

```gitignore
[Ll]ibrary/
[Tt]emp/
[Oo]bj/
[Ll]ogs/
[Uu]serSettings/
[Bb]uilds/
.vs/
.idea/
```

**Không thêm `*.meta` vào ignore.** Khi dùng **Git LFS** cho texture/video/audio/model nhị phân lớn, lưu `.gitattributes` với rules đúng loại tài nguyên, commit LFS pointers và bảo đảm CI chạy checkout/fetch LFS objects. Đừng đưa toàn bộ scene YAML hoặc C# vào LFS khiến diff/merge mất hiệu lực.

### Scene/prefab merge cần kiểm tra trong Editor

Khi các tùy chọn còn có mặt theo Unity version, nhóm thường chọn **Asset Serialization = Force Text** và **Version Control = Visible Meta Files**. Scene/prefab YAML cho phép diff và UnityYAMLMerge/Smart Merge hỗ trợ một số xung đột, nhưng **merge text hợp lệ không có nghĩa gameplay đúng**.

Ví dụ người A sửa AnimationClip trong prefab, người B sửa collider cùng prefab. Merge có thể giữ được cả hai file diff nhưng làm mất một **prefab override** hoặc link component. Hãy mở Unity bằng Editor đã khóa, kiểm tra Inspector, prefab overrides, rồi chạy PlayMode/scene smoke test. Với scene lớn, chia prefab/variants/subscenes hoặc phân quyền sở hữu nội dung để giảm việc nhiều người sửa cùng một file.

## 5. Môi trường CI ngoài repository: modules và native toolchain

Runner có cùng Unity Editor và manifest vẫn có thể build khác nếu thiếu Android SDK/NDK/JDK, Xcode, compiler, CPU architecture hoặc signing configuration. Vì vậy cần một **ma trận môi trường cho từng build target**:

| Hạng mục | Windows Player | Android Player | iOS Player |
| --- | --- | --- | --- |
| Unity Editor | Khớp project. | Khớp project. | Khớp project. |
| Build module | Desktop support/compiler khi cần. | Android Build Support. | iOS support và host phù hợp. |
| Scripting backend | Mono/IL2CPP nếu target cho phép. | Theo cấu hình sản phẩm, thường IL2CPP. | IL2CPP theo yêu cầu/khả năng platform. |
| Native toolchain | MSVC/desktop toolchain khi cần. | JDK, Android SDK/NDK, Gradle dependencies. | macOS/Xcode, signing và provisioning. |
| Graphics/player | Quality, graphics API, defines, architecture. | Tương thích ARM/target SDK/permissions. | Tương thích iOS min version/graphics/entitlements. |
| Artifact/smoke | EXE + data folders, launch. | APK/AAB, cài trên ARM64 device. | iOS app/archive, chạy trên thiết bị. |

**Không thể coi iOS đã build/test chỉ vì runner Windows có một module iOS được liệt kê.** Quy trình Xcode/signing đòi host/macOS được Apple và Unity hỗ trợ. IL2CPP desktop cũng phụ thuộc compiler và native toolchain tương thích.

### Phân biệt cấu hình với thông tin bí mật

| Loại | Nên quản lý ở đâu? | Ví dụ |
| --- | --- | --- |
| **Config công khai với nhóm** | Git/CI workflow được review. | Editor version, build target, quality tier, scripting defines, test command. |
| **Environment config** | CI environment/Build Profile theo stage. | API endpoint staging/production, feature flags. |
| **Secrets** | CI secret manager/vault với quyền tối thiểu. | Registry token, Unity license credential, signing key, keystore password. |
| **Artifact provenance** | Lưu cùng Player artifact. | Commit SHA, Editor version, lock hash, platform, test report. |

Không commit file `.env` chứa mật khẩu, cloud service secret, keystore, license token hoặc raw logs có chứa credential. Client game không phải nơi an toàn để lưu **server private key**. Hạn chế CI in toàn bộ command-line args nếu chúng mang secrets; ưu tiên secret injection do nền tảng hỗ trợ.

### Những cài đặt có thể thay đổi ngầm

`Scripting Define Symbols`, `API Compatibility Level`, `Managed Stripping Level`, `IL2CPP Code Generation`, `Graphics API`, `Color Space`, `Quality`, `Player Settings`, `Active Input Handling` và plugin platform filters đều có thể ảnh hưởng output. Nhiều giá trị ở `ProjectSettings/`, một số ở Build Profile/script/asset. Một artifact tên “Android Release” phải cho biết **chính xác** target, defines, signing mode và options được dùng, không phụ thuộc trạng thái Editor lần cuối của một nhân viên.

## 6. Pipeline CI: từ clean checkout đến Player artifact

Một pipeline tốt phải chỉ ra **đâu là nguồn sự thật**, làm gì khi môi trường sai và chứng cứ nào được lưu. Thứ tự có thể điều chỉnh theo tốc độ/chi phí runner, nhưng không nên bỏ qua kiểm tra dependency và kết quả runtime.

```mermaid
flowchart TD
    A["Commit SHA + fresh checkout + LFS/submodules"] --> B["Verify Editor version + build modules + toolchain"]
    B --> C["UPM resolve từ manifest + lockfile"]
    C --> D["Import/compile + detect configuration drift"]
    D --> E["EditMode/PlayMode tests theo khả năng CI"]
    E --> F["Build Player theo target/profile cố định"]
    F --> G["Player smoke/device tests"]
    G --> H["Publish artifact + version manifest + logs"]
    B -->|Mismatch| X["Fail fast: mô tả sai khác"]
    C -->|Resolve error| X
    D -->|Unapproved drift| X
    E -->|Test failed| X
    F -->|Build failed| X
```

**Mỗi bước cần điều kiện PASS/FAIL:**

1. Checkout **đúng commit**; lấy submodules và Git LFS assets khi project dùng chúng. Không build trên workspace còn file local chưa commit.
2. Xác minh Unity Editor hiện có **đúng version**, module và native toolchain phù hợp target; license đã được provision hợp lệ.
3. Chạy project import/package resolve và đọc rõ log lỗi dependency; phát hiện `manifest.json`, `packages-lock.json` hoặc ProjectVersion bị đổi ngoài ý muốn.
4. Compile, chạy EditMode tests và PlayMode tests thích hợp; **kiểm tra cả test XML**, không chỉ process exit code.
5. Build qua một **entry point** có version control; kiểm tra `BuildReport.summary.result`, output path và nội dung artifact.
6. Chạy smoke tests trên Player/thiết bị có thể hỗ trợ. **GPU/performance tests trên thiết bị thật** không thể thay bằng Editor `-nographics`.
7. Lưu build logs, test results, Editor version, dependency fingerprint, target/backend, source commit và hash của artifact.

**Một process Unity thoát mã 0 chưa đủ để đánh PASS:** output có thể thiếu, tests có failures trong XML, smoke marker thất bại, package lock bị thay đổi hoặc artifact không chạy. CI phải kiểm tra những trường hợp này theo stage.

### Clean checkout và cache khác vai trò

Máy lập trình viên thường có `Library/`, PackageCache, file .meta phát sinh, config chưa commit và assets đã được import bởi một Editor khác. Fresh workspace kiểm tra khả năng **tái dựng dự án từ version control**. Cache giúp giảm thời gian nhưng có thể **che dependency không còn tải được hoặc import lỗi**. Lần đầu thiết kế pipeline phải chứng minh thành công **không dựa vào cache**, sau đó mới bật cache có kiểm soát.

## 7. C# Editor script: kiểm tra version trước khi build

Đặt một entry point trong **Editor-only assembly/folder**, ví dụ file `Assets/Editor/CompanyCI/CIPlayerBuilder.cs` khi triển khai thực tế. Bài này **chỉ ghi Markdown**, không tạo script ngoài cặp tệp được giao. Mẫu dùng `BuildPipeline.BuildPlayer` để tạo **Windows x64**; Android/iOS phải có job/profile/script tương ứng.

```csharp
using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Company.CI
{
    public static class CIPlayerBuilder
    {
        // Called via -executeMethod on a Windows CI runner.
        public static void BuildWindows64()
        {
            string expectedVersion =
                Environment.GetEnvironmentVariable(
                    "CI_EXPECTED_UNITY_VERSION");

            if (string.IsNullOrWhiteSpace(expectedVersion))
                throw new InvalidOperationException(
                    "Missing CI_EXPECTED_UNITY_VERSION.");

            if (!string.Equals(
                Application.unityVersion,
                expectedVersion,
                StringComparison.Ordinal))
            {
                throw new InvalidOperationException(
                    "Unity version mismatch: expected " +
                    expectedVersion + ", actual " +
                    Application.unityVersion);
            }

            string projectRoot =
                Directory.GetParent(Application.dataPath).FullName;
            string packageRoot =
                Path.Combine(projectRoot, "Packages");

            if (!File.Exists(Path.Combine(
                    packageRoot, "manifest.json")) ||
                !File.Exists(Path.Combine(
                    packageRoot, "packages-lock.json")))
            {
                throw new InvalidOperationException(
                    "UPM manifest or lockfile missing.");
            }

            if (EditorUserBuildSettings.activeBuildTarget !=
                BuildTarget.StandaloneWindows64)
            {
                throw new InvalidOperationException(
                    "Wrong active build target for Windows64.");
            }

            string output =
                Environment.GetEnvironmentVariable("CI_BUILD_OUTPUT");

            if (string.IsNullOrWhiteSpace(output) ||
                !Path.IsPathRooted(output) ||
                !output.EndsWith(
                    ".exe", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    "CI_BUILD_OUTPUT must be an absolute .exe path.");
            }

            string[] scenes = EditorBuildSettings.scenes
                .Where(scene => scene.enabled)
                .Select(scene => scene.path)
                .ToArray();

            if (scenes.Length == 0)
                throw new InvalidOperationException(
                    "No enabled scenes in Build Settings.");

            Directory.CreateDirectory(
                Path.GetDirectoryName(output));

            var options = new BuildPlayerOptions
            {
                scenes = scenes,
                locationPathName = output,
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            if (report == null ||
                report.summary.result != BuildResult.Succeeded)
            {
                throw new InvalidOperationException(
                    "Unity BuildPipeline reported failure.");
            }

            Debug.Log(
                "[CI_BUILD_PASS] output=" + output +
                ", totalSize=" + report.summary.totalSize +
                ", sceneCount=" + scenes.Length);
        }
    }
}
```

**Những gì mẫu này thực sự xác minh:** phiên bản Editor đang chạy, sự tồn tại của hai file UPM, đúng target, có scene enabled, output path và kết quả BuildReport. **Nó chưa xác minh nội dung lockfile khớp commit, compiler toolchain, test results, server credentials hoặc runtime smoke.** Các bước đó thuộc pipeline bên ngoài.

**Build Profiles:** nếu dự án Unity mới dùng profile chứa override Player Settings, hãy dùng API profile/build workflow tương ứng với đúng phiên bản, không tự gọi `BuildPlayer` với settings mặc định rồi cho rằng output giống profile trong Editor. Trên Windows CI cũng phải cài Build Support/toolchain chính xác; đặt target trong script không tự tải module.

## 8. Runner PowerShell: fail fast và phát hiện package drift

Ví dụ dành cho **Windows runner** có Unity Editor đã được cài/licensed hợp lệ. CI cung cấp `CI_UNITY_EDITOR_PATH` trỏ tới `Unity.exe`; tên build output chỉ là ví dụ. Đặt script ở **root project** nếu triển khai. Trong bài học, đây chỉ là mẫu tham khảo, **không phải script được chạy trên repo hiện tại**.

```powershell
$ErrorActionPreference = 'Stop'
$projectRoot = (Get-Location).Path

$versionFile = Join-Path $projectRoot 'ProjectSettings/ProjectVersion.txt'
$manifest = Join-Path $projectRoot 'Packages/manifest.json'
$lockfile = Join-Path $projectRoot 'Packages/packages-lock.json'

foreach ($file in @($versionFile, $manifest, $lockfile)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Missing required project file: $file"
    }
}

$versionText = Get-Content -LiteralPath $versionFile -Raw
if ($versionText -notmatch '(?m)^m_EditorVersion:\s*([^\r\n]+)') {
    throw 'ProjectVersion.txt has no m_EditorVersion.'
}
$env:CI_EXPECTED_UNITY_VERSION = $Matches[1].Trim()

$unityExe = $env:CI_UNITY_EDITOR_PATH
if ([string]::IsNullOrWhiteSpace($unityExe) -or
    -not (Test-Path -LiteralPath $unityExe -PathType Leaf)) {
    throw 'CI_UNITY_EDITOR_PATH must point to an installed Unity.exe.'
}

$outDir = Join-Path $projectRoot 'Builds/Windows'
$logDir = Join-Path $projectRoot 'Builds/Logs'
New-Item -ItemType Directory -Path $outDir, $logDir -Force |
    Out-Null

$env:CI_BUILD_OUTPUT = Join-Path $outDir 'HarborRunner.exe'
$logFile = Join-Path $logDir 'unity-build.log'

$unityArgs = @(
    '-batchmode',
    '-nographics',
    '-quit',
    '-projectPath', $projectRoot,
    '-buildTarget', 'StandaloneWindows64',
    '-executeMethod', 'Company.CI.CIPlayerBuilder.BuildWindows64',
    '-logFile', $logFile
)

& $unityExe @unityArgs
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    throw "Unity build failed ($exitCode). Inspect $logFile"
}

if (-not (Test-Path -LiteralPath $env:CI_BUILD_OUTPUT)) {
    throw 'Build returned success, but Player .exe is missing.'
}

$drift = git status --porcelain --untracked-files=all -- 'Packages/manifest.json' 'Packages/packages-lock.json' 'ProjectSettings/ProjectVersion.txt'
if ($LASTEXITCODE -ne 0) {
    throw 'Cannot check Git worktree status.'
}
if (-not [string]::IsNullOrWhiteSpace(($drift -join ''))) {
    throw "Unexpected project/package drift: $($drift -join '; ')"
}

Write-Output '[CI_PASS] Editor, package lock and Player build.'
```

### Hiểu đúng điểm kiểm tra

- `ProjectVersion.txt` cho biết version **yêu cầu**; `Application.unityVersion` trong C# xác nhận Editor **đang chạy**. Một script chỉ parse file nhưng không kiểm tra binary thực có thể dùng nhầm Editor.
- `git status --porcelain` sau khi Unity import/build giúp phát hiện manifest/lockfile/project version bị sửa. CI nên bắt đầu từ **clean checkout**, nếu không thay đổi đã tồn tại trước build có thể làm kết luận sai.
- Tệp `packages-lock.json` hiện diện chưa đủ: phải được **track trong Git và không drift**. Nếu có source package không truy cập được, Package Manager vẫn có thể thất bại ngay cả khi lockfile được commit.
- Build scene/path/target cần được kiểm tra theo chính sách. Với Unity Test Framework, thêm một stage chạy EditMode/PlayMode tests và kiểm tra XML failure counts/exit codes theo phiên bản đã khóa.
- Không in Unity license hoặc registry token vào logs. Quá trình cấp phép/activation phải được CI runner quản lý bên ngoài script, theo giấy phép áp dụng.
- `-nographics` phù hợp cho nhiều tác vụ build headless, **không phải GPU test**. Test renderer, audio/hardware hoặc gamepad cần Player/thiết bị tương ứng.

Khi chuyển sang Android/iOS, cần entry point và thông số output thích hợp (`APK/AAB`, iOS Xcode project), signing an toàn, modules và player smoke riêng. **Không lấy script Windows làm script build Android chỉ bằng cách đổi phần mở rộng output.**

## 9. Fingerprint và artifact manifest: biết build này đến từ đâu

Khi một người báo “bản trên máy QA khác bản trên máy tôi”, hãy yêu cầu **artifact provenance** thay vì suy đoán từ ngày build. Mỗi artifact cần gắn với các trường tối thiểu sau:

| Nhóm | Metadata cần lưu | Ví dụ minh họa |
| --- | --- | --- |
| **Source** | Git commit SHA, branch/tag, trạng thái working tree. | `commit=abc123...`, `dirty=false`. |
| **Editor** | `m_EditorVersion`, revision nếu có, modules/build target. | `Unity version theo ProjectVersion.txt`. |
| **UPM** | Hash manifest và lockfile, package source policy. | SHA-256 của `packages-lock.json`. |
| **Build config** | Target, backend, architecture, defines, development/release, quality/build profile. | `StandaloneWindows64; BuildOptions.None`. |
| **Toolchain** | Host OS image, JDK/NDK/Xcode/MSVC khi liên quan. | `ci-image-id` và toolchain inventory. |
| **Tests** | EditMode/PlayMode/Player smoke result + nơi lưu logs. | `pass=42, fail=0` (dữ liệu minh họa). |
| **Artifact** | Package name, size, SHA-256, signing/channel. | `HarborRunner.exe` và data folder đi kèm. |

**Không cần lưu secret để tái dựng artifact.** Dùng định danh version của secret/credential set theo cơ chế quản lý nội bộ khi cần audit, không xuất private key/token vào manifest.

### Tạo fingerprint từ tệp đã khóa

Ví dụ PowerShell đọc metadata và hash để **ghi vào log**, không sửa file project:

```powershell
$files = @(
    'ProjectSettings/ProjectVersion.txt',
    'Packages/manifest.json',
    'Packages/packages-lock.json'
)
foreach ($file in $files) {
    $item = Get-FileHash -Algorithm SHA256 -LiteralPath $file
    Write-Output "$file : $($item.Hash)"
}
git rev-parse HEAD
```

SHA-256 của lockfile giúp nhận diện **nội dung lockfile**, không chứng minh bytes của mọi package trong registry được cung cấp vĩnh viễn. Nếu yêu cầu chuỗi cung ứng chặt hơn, cần kiểm soát source artifact, checksum/registry access và cách lưu/cấp package offline. Đừng gắn toàn bộ nguồn sai khác vào một hash của manifest.

### Không đánh đồng binary reproducibility với correctness

Hai build cùng version có thể khác bytes do timestamp, ký số, file packing, thứ tự archive, metadata hoặc công cụ native; ngược lại hai binary cùng hash vẫn có thể đều chứa bug. Hãy đo **tính năng, import/render, Player logs, save data, frame pacing** trước. Nếu doanh nghiệp yêu cầu bitwise reproducibility, phải định nghĩa thêm những nguồn nondeterminism, ký số và quy trình artifact canonicalization riêng.

## 10. Cache: tăng tốc mà không che sự khác biệt

`Library/` chứa nhiều kết quả import và state được Unity sinh ra; UPM cache/downloads, shader/IL2CPP outputs, Gradle caches và build cache cũng có thể giảm thời gian CI. Nhưng cache sai key gây hiện tượng **machine A PASS, machine B FAIL** hoặc **build cũ lẫn với build mới**.

| Cache | Có thể giúp gì? | Điều kiện phải kiểm tra |
| --- | --- | --- |
| **Unity Library/import cache** | Giảm reimport textures/models/shaders. | Editor version, OS, platform/target, package graph, import/asset configuration. |
| **Package cache** | Tránh download lại package. | Source/registry, lockfile, checksum và quyền truy cập. |
| **Shader cache** | Giảm build/import thời gian compile shader. | Render pipeline, graphics API, Editor/platform settings. |
| **IL2CPP/native compile cache** | Giảm compile khi cùng code/toolchain. | Editor, compiler/SDK/target, flags và code fingerprint. |
| **Gradle/Android cache** | Giảm tải dependencies. | Android SDK/Gradle/plugin dependency graph, không nuốt lỗi AAR xung đột. |

**Chính sách cache nên có ba điểm:**

1. Key có fingerprint của **Editor version + OS/toolchain + target + manifest/lockfile hash** và cấu hình import quan trọng; invalidate khi chúng thay đổi.
2. Cache là **có thể xóa**; một clean build phải vẫn resolve/package được nếu nguồn dependency còn hợp lệ.
3. Khi lỗi khó tái hiện, làm **clean checkout/build không cache** trên cùng commit; nếu kết quả khác, điều tra cache poisoning/stale imports trước khi thay code gameplay.

**Không commit `Library/` để “khóa môi trường”.** Điều đó thường làm repository lớn, kém portable và không thay thế việc khóa package/project settings. Khi hai người khác target graphics/platform, imported artifacts có thể khác dù bản source hoàn toàn hợp lệ.

## 11. Build Profiles, Editor Tests và môi trường Player thực tế

Một build pipeline chỉ có một stage `Unity.exe -batchmode` chưa đủ cho game nhiều nền tảng. Cần tách **lớp phát hiện lỗi nhanh** khỏi **lớp phát hiện lỗi platform-specific**:

| Lớp | Thời điểm | Chặn được | Không thay thế |
| --- | --- | --- | --- |
| **Static/repo validation** | Mỗi PR | Thiếu meta, config/lockfile drift, file format, secrets sai chỗ. | Unity import và runtime. |
| **Unity compile + EditMode** | Mỗi PR | API C#, data validation, logic không cần scene. | Player IL2CPP, shader và native SDK. |
| **PlayMode** | PR/merge theo thời gian chạy | MonoBehaviour lifecycle, prefab/scene smoke, coroutine và Unity API. | Mobile hardware và frame pacing. |
| **Player build** | PR quan trọng/merge/release | Build scripts, packages, target/native linking. | Test mọi hành vi runtime. |
| **Player smoke** | Merge/nightly/release | Startup, scene transition, input, save/load, service init. | Soak/performance trên thiết bị thật. |
| **Device/performance** | Nightly/release và khi thay graphics/SDK | IL2CPP runtime, thermal, FPS p95/p99, permissions, store requirements. | Thay thế kiểm thử logic và unit. |

### Lệnh chạy test trong batchmode (minh họa)

Trên runner đã có Unity, có thể chạy EditMode tests qua Unity Test Framework theo command-line options mà **Unity version đã khóa hỗ trợ**, ví dụ:

```powershell
& $unityExe '-batchmode' '-nographics' '-quit' '-projectPath' $projectRoot '-runTests' '-testPlatform' 'EditMode' '-testResults' (Join-Path $logDir 'editmode.xml') '-logFile' (Join-Path $logDir 'editmode.log')
if ($LASTEXITCODE -ne 0) {
    throw 'EditMode test runner failed.'
}
```

Đây chỉ là **bước minh họa**, không tự ghép vào script build ở mục 8 mà bỏ qua kiểm tra test XML. CI còn phải xác nhận **`editmode.xml` được tạo, có tests phù hợp và không có failures/errors**. Với PlayMode/Player tests, cú pháp, thời gian khởi chạy và output khác; kiểm tra tài liệu Test Framework của phiên bản project và khả năng chạy đồ họa/thiết bị của runner.

### Cấu hình có thể khác theo Build Profile

Một project có thể có cấu hình **Windows Development**, **Windows Release**, **Android Internal** và **Android Store**. Mỗi profile cần xác định:

- Build target, architecture và scripting backend, IL2CPP/stripping nếu có.
- Development Build, profiler connection và scripting defines; không đưa Debug/cheat features vào Release vô tình.
- Product/bundle identifier, version/build number, scenes, Player Settings và quality/graphics.
- Addressables/profile endpoint tương ứng, nếu build có remote content; cần content catalog phù hợp với Player.
- Signing/keystore/entitlements, permissions, endpoint/auth redirects theo môi trường, quản lý secret riêng.

**Không coi profile name là nguồn đủ để audit.** Runner phải ghi các **settings thực tế đã dùng** và artifact manifest. Nếu Unity version dùng Build Profiles với API riêng, build script phải áp dụng đúng profile chứ không bỏ qua override.

## 12. Quy trình nâng Unity Editor và packages có thể rollback

Muốn nâng từ Editor/package hiện tại sang bản mới, hãy coi đó là **một migration có kiểm soát**, không phải chỉnh version rồi merge ngay.

| Giai đoạn | Việc cần làm | Bằng chứng |
| --- | --- | --- |
| **Baseline** | Chốt commit, ghi `ProjectVersion.txt`, manifest/lockfile, runner image, module versions. | Bản build cuối hoạt động, smoke/performance report. |
| **Đọc migration notes** | Xem breaking changes Unity, Input System, Addressables, URP/HDRP, SDK native, minimum OS. | Danh sách API/assets/cấu hình có nguy cơ. |
| **Branch nâng** | Cài Editor mới và modules phù hợp; mở project bằng branch riêng. | Diff chỉ gồm file được dự kiến + migration-generated changes đã kiểm kê. |
| **Resolve packages** | Chọn versions tương thích, để UPM cập nhật manifest/lock. | Diff trực tiếp và gián tiếp được review. |
| **Import/compile/tests** | Clean import, EditMode, PlayMode, scene/prefab validation. | Logs và test results, không còn missing reference. |
| **Player matrix** | Build Android/iOS/desktop theo các target đã cam kết. | Player logs, permissions, scene transitions, IL2CPP. |
| **So chất lượng** | So FPS/GC/memory, screenshot/visual, audio, save data và asset-loading. | Before/after cùng kịch bản, ghi nhiễu. |
| **Rollout/rollback** | Canary khi cần, gắn artifact với commit, chuẩn bị quay lại cấu hình cũ. | Release/rollback plan và ownership rõ. |

### Nên nâng những gì cùng lúc?

Nếu mục tiêu là **sửa lỗi package X**, hạn chế nâng đồng thời Unity Editor, URP, Input System và Android Gradle plugin nếu không bắt buộc. Khi thay nhiều tầng cùng lúc, một lỗi sẽ khó quy nguyên nhân. Tuy vậy có trường hợp **Unity mới yêu cầu dải package/toolchain mới**; khi ấy hãy ghi chúng là **tập thay đổi bắt buộc có liên quan** và test tập đó như một migration.

### Rollback có điều kiện

Rollback ở mức source bằng cách quay về **commit/manifest/lockfile/Editor/toolchain trước đó** thường cần thiết nhưng **chưa đủ** nếu:

- Asset/scene đã được lưu bằng format mới không còn mở được an toàn ở Editor cũ.
- Backend đã đổi schema save/cloud content hoặc endpoint auth; client cũ có thể không đọc dữ liệu mới.
- Android/iOS store đã phát hành bản mới; không thể chắc chắn tất cả người dùng tự hạ app về bản cũ.
- Package/registry version cũ đã bị gỡ hoặc runner image không còn tải được.
- Signing credentials đã đổi hoặc bị thu hồi.

Vì vậy **branch/backup**, dữ liệu test từ release trước, khả năng phục hồi package artifacts và smoke test với **bản client cũ sau khi server mới hoạt động** là một phần quan trọng của kế hoạch. Không thử rollback bằng cách mở trực tiếp project đã migration trong Editor cũ trên branch đang phát triển.

## 13. Chẩn đoán: cùng commit nhưng hai máy cho kết quả khác

Khi QA báo “build trên máy A hoạt động, CI fail”, hãy phân lớp, **không xóa Library rồi coi mọi lỗi là đã được giải thích**:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Scene mất script/reference trên CI | Thiếu `.meta` hoặc asset chưa được commit/LFS fetch. | Git status, GUID, LFS pointer, scene/prefab YAML. |
| UPM resolve lại dependency sau checkout | Manifest/lockfile thiếu, scoped registry hoặc Git ref thay đổi. | Diff lockfile, package source, registry access. |
| Một máy compile được, máy khác lỗi C# API | Khác Editor/UPM package hoặc assembly define constraints. | `ProjectVersion.txt`, package hashes, asmdef refs. |
| CI không tìm thấy Unity.exe | Runner chưa cài đúng Editor hoặc env var sai. | CI image và `CI_UNITY_EDITOR_PATH`. |
| Windows Editor chạy, Android build lỗi | Thiếu SDK/NDK/JDK, target SDK, ABI hoặc Android dependency xung đột. | Modules/toolchain/version, Gradle logs. |
| iOS Player không build trên Windows | Host/toolchain không hỗ trợ pipeline iOS cần thiết. | Dùng macOS/Xcode runner phù hợp. |
| Editor PlayMode PASS, Player IL2CPP lỗi | Reflection/stripping/AOT/native plugin khác backend. | Player logs, package migration notes và IL2CPP smoke. |
| Shader/VFX khác giữa hai máy | Graphics API/quality/URP asset/shader variants khác. | Build Profile, Graphics Settings, render pipeline asset. |
| Tải prefab Addressables lỗi sau build | Catalog/remote content profile khác, dependency chưa upload. | Content build version, labels, hosting path và hash. |
| Android APK chạy nhưng AAB store fail | Signing/bundle config, ABI delivery, store validation khác. | Store/internal track, signed artifact và device testing. |
| Unity tự sửa ProjectVersion khi import | Dùng Editor version khác project yêu cầu. | Dừng build, chọn đúng binary, restore unapproved diff. |
| Runtime trỏ production thay vì staging | Environment config/Build Profile bị lựa chọn ngầm. | Artifact manifest, endpoints và CI parameter review. |
| CI cache PASS, clean checkout FAIL | Cache che dependency không được commit hoặc import state stale. | Rebuild không cache, so package/asset fetch. |
| Build size tăng dù source ít đổi | Package graph, stripping, content/shader variant hoặc native plugin đổi. | Build Report và before/after artifact manifest. |
| Một PR merge scene YAML nhưng game sai | Merge conflict được giải về text nhưng prefab override mất. | Unity Editor validation + PlayMode scene smoke. |
| License/build service thất bại | Runner chưa provision license hợp lệ hoặc hạn mức. | Licensing diagnostics, không đưa token vào logs. |

### Thứ tự điều tra một ca cụ thể

**Ví dụ:** cùng commit, máy A build Windows trong 6 phút, CI fail vì một package sau import không còn API dự kiến.

1. So `git rev-parse HEAD` trên hai máy, xác minh workspace sạch.
2. So `m_EditorVersion`, `Application.unityVersion` và Editor revision/build module.
3. So SHA-256 của `manifest.json` và `packages-lock.json`; xem lockfile có bị UPM viết lại không.
4. So registry/Git ref và bản package đã resolve, kiểm tra scoped registry auth. Không đăng credentials lên issue tracker.
5. Chạy clean import trên CI không cache với **cùng commit**.
6. Nếu API lỗi vẫn còn, tạo minimal repro, đối chiếu package version/assembly references và migration guide.
7. Sửa version/constraint có chủ đích trong PR; xây lại và thêm gate ngăn trường hợp lockfile drift.

**Không nhảy thẳng đến bước sửa game source** khi chưa biết dependency graph trên hai máy có giống nhau không.

## 14. Dữ kiện mô phỏng: phân tích một đợt nâng package

Giả sử nhóm Harbor Runner có các lượt đo trên cùng Windows runner, cùng source gameplay, cùng build target. Những số dưới đây là **giả định phục vụ bài tập phân tích**, không phải benchmark thật:

| Lượt | Editor/package | Cache | Import + compile | Build Player | Status |
| --- | --- | --- | ---: | ---: | --- |
| **A** | E1 + lock L1 | Clean | 480 s | 210 s | PASS |
| **B** | E1 + lock L1 | Warm hợp lệ | 95 s | 208 s | PASS |
| **C** | E1 + lock L2 (sau nâng package) | Clean | 540 s | 225 s | PASS |
| **D** | E1 + lock L2 | Warm bị sai key (cache L1) | 120 s | 225 s | FAILED: prefab validation |

Từ A đến B:

\[
T_A=480+210=690\ \text{s},\qquad
T_B=95+208=303\ \text{s}.
\]

Thời gian pipeline rút từ **690 s xuống 303 s**, tiết kiệm **387 s**, tức khoảng **56,1%** trong kịch bản giả định. Nhưng ở D, **cache trông như nhanh hơn không quan trọng** vì bài kiểm tra prefab thất bại. Nếu cache key không chứa lock hash hoặc Editor/target, runner có thể tái dùng import artifact sai và gây sai lệch.

**Cách kết luận đúng:** B cho thấy cache hợp lệ *có thể* tăng tốc; C là baseline sạch của package mới; D là dấu hiệu cần sửa cache policy. **Không cộng dồn** thời gian A–D để nói một build mất bao lâu, vì đây là bốn lượt độc lập với điều kiện riêng.

### Một regression gate mẫu

- **Không có bất kỳ file lock/version bị sửa** sau import trong clean workspace.
- **0 failed EditMode/PlayMode tests** theo danh sách bắt buộc.
- Player build result = **Succeeded**, artifact tồn tại, có đúng commit/version metadata.
- Có Player smoke PASS trên target yêu cầu trước release.
- Tăng package/build size hay p95 frame time vượt ngưỡng nội bộ phải được **review có số đo**, không tự coi mọi tăng trưởng là lỗi.

Với game thật, hãy xác định ngân sách **CPU/GPU p95/p99, memory và cold startup** theo thiết bị đích; một pipeline build nhanh nhưng tạo Player tụt FPS vẫn không đáp ứng mục tiêu phát hành.

## 15. Bài thực hành: khóa môi trường cho Harbor Runner

**Bối cảnh:** hai lập trình viên và CI cùng làm trên game Harbor Runner. Source có ba scene `Bootstrap`, `MainMenu`, `Gameplay`, Input System, Addressables, một SDK đăng nhập và Windows Player x64. Sau khi stabilise Windows, đội sẽ thử Android. Mục tiêu là cùng commit → **cùng dependency graph/cấu hình và Player có thể kiểm chứng**.

### Đề bài và dữ kiện

| Hạng mục | Dữ kiện bắt buộc |
| --- | --- |
| Source | Một Git commit được chốt; tất cả workspace được checkout sạch từ commit đó. |
| Editor | Dùng phiên bản thực đọc từ `ProjectSettings/ProjectVersion.txt`; không được đổi giữa lượt A/B. |
| Packages | `manifest.json` và `packages-lock.json` được track; Input System, Addressables và SDK phiên bản lấy từ project thật. |
| Assets | Ba scene, prefab Player, `.meta`, ProjectSettings, test assets; Git LFS nếu có. |
| Target lần 1 | Windows x64 Player, scene list có Bootstrap → MainMenu → Gameplay. |
| CI variables | `CI_UNITY_EDITOR_PATH`, `CI_EXPECTED_UNITY_VERSION`, `CI_BUILD_OUTPUT`; secrets cấp riêng. |
| Test | Import/compile, EditMode tests, ít nhất một PlayMode scene smoke, Player launch khi runner hỗ trợ. |
| Artifact | EXE cùng `_Data` folder và các output đi kèm, build log, commit hash, Editor/lock fingerprints. |
| Target mở rộng | Android IL2CPP ARM64 khi có module/toolchain và thiết bị, **không tuyên bố PASS nếu chưa chạy**. |

### Phần A — dựng baseline từ source control

1. Trên branch thực hành, xác minh `Assets/` cùng `.meta`, `Packages/manifest.json`, `Packages/packages-lock.json` và `ProjectSettings/` đã được commit. Kiểm tra `.gitignore` không loại nhầm metadata.
2. Ghi chính xác Editor version/revision, Input System/Addressables version, package sources, scripting backend và build target.
3. Kiểm tra ba scene thuộc Build Settings/Build Profiles theo đúng thứ tự dự kiến; test chuyển Bootstrap → MainMenu → Gameplay không lỗi.
4. Tạo clean checkout trên máy B. Không copy `Library/` từ máy A; import bằng Editor đã khóa và ghi outcome.
5. Hash `ProjectVersion.txt`, manifest/lockfile trên cả hai máy và xác minh **các hash đầu vào khớp**.

### Phần B — thiết lập CI build Windows

6. Trong nhánh lab, thêm Editor build method tương tự `CIPlayerBuilder.BuildWindows64` vào đúng Editor-only assembly; tạo runner script PowerShell như mục 8. (Trong nhiệm vụ học này, đây là **hướng dẫn người học làm**, không phải thay đổi tệp ngoài bài Markdown.)
7. Thiết lập runner có Unity Editor/module phù hợp và license hợp lệ; đưa `CI_UNITY_EDITOR_PATH` qua CI environment, không ghi mật khẩu/license vào repo.
8. Chạy từ clean checkout; kiểm tra fail fast nếu Editor không khớp; sau khi build kiểm tra `packages-lock.json` không tự sửa.
9. Thu EditMode test XML, Unity import/build logs, BuildReport result, build output và Git commit SHA. Nếu runner không thể launch Player, ghi **Player smoke Not Tested** và đặt gate release ở job/thiết bị khác.
10. So kết quả máy B và CI: version, lock hashes, scene list, build config, Player launch/test, không chỉ tên file EXE.

### Phần C — thử sai khác có kiểm soát

11. **Chỉ trong branch lab**, chọn sai một Unity Editor version hoặc chỉ định sai `CI_EXPECTED_UNITY_VERSION` để chứng minh build **FAIL trước khi tạo Player**. Sau đó khôi phục đúng Editor.
12. Đổi một version package theo đúng Package Manager, để lockfile cập nhật; xác minh PR diff có cả thay đổi trực tiếp/gián tiếp. Đừng sửa package cache để làm thay đổi “ẩn”.
13. Giả lập trường hợp `packages-lock.json` bị thay đổi ngoài ý muốn trong CI; pipeline phải phát hiện dirty worktree và báo rõ file.
14. Thử thiếu một `.meta` **trong bản sao thực hành**, kiểm tra scene/prefab reference và khôi phục metadata đúng. Không cố ý xóa GUID trong branch làm việc chung.
15. Bật cache có key gồm Editor/version, target và lock hash; đo hai lượt clean/warm rồi đổi lock, kiểm tra cache cũ bị invalidated.
16. Nếu có Android runner và thiết bị, bổ sung job Android với toolchain/IL2CPP/permissions và smoke test riêng. Không cố dùng Windows output settings để tạo Android Player.

### Phiếu kết quả

| Test ID | Tình huống | Kỳ vọng | Kết quả cần ghi |
| --- | --- | --- | --- |
| **C01** | Máy B clean checkout, đúng Editor | UPM resolve, import/compile thành công. | PASS/FAIL + logs. |
| **C02** | CI dùng Editor khác phiên bản yêu cầu | Fail fast trước build. | Mismatch message. |
| **C03** | Manifest + lockfile không đổi sau import | Git worktree sạch ở các tệp khóa. | Hash/`git status`. |
| **C04** | Package nâng có chủ đích | Diff manifest/lock được review. | PR references. |
| **C05** | Mất một `.meta` trong bản lab | Reference lỗi được phát hiện. | Scene/prefab validation. |
| **C06** | Windows Player output | BuildReport Succeeded và artifact đủ file. | Build log/output manifest. |
| **C07** | Player launch + scene transitions | Vào menu/gameplay không lỗi. | Player logs/test result. |
| **C08** | Cache warm cùng fingerprint | Tăng tốc nhưng không làm thay đổi kết quả. | Time + test results. |
| **C09** | Cache invalidation khi lock đổi | Không dùng import artifact cũ sai key. | Cache key/log. |
| **C10** | Android Player (khi có) | Build và smoke trên device đã cam kết. | PASS/FAIL/Not Tested. |
| **C11** | Upload provenance | Commit, Unity version, lock hash, target và test results có đủ. | Artifact manifest. |

**Tiêu chí đạt:** từ một clean checkout có thể xác nhận đúng Editor, packages, project settings, asset GUIDs và tạo Player theo target; CI thất bại khi version hoặc lock trôi; có test result/provenance gắn artifact; kết quả trên thiết bị thật chỉ được đánh PASS khi đã thực hiện. **Không lấy số liệu giả định ở mục 14 làm số đo của project.**

## 16. Tự kiểm tra kiến thức

1. Khóa `ProjectVersion.txt` đã đủ tái lập một Android Player chưa? Vì sao?
2. `manifest.json` và `packages-lock.json` khác nhau ở trách nhiệm gì?
3. Vì sao không được tùy tiện xóa lockfile trong CI khi muốn “build sạch”?
4. Package Git trỏ branch thay đổi liên tục có nguy cơ gì?
5. `Library/` có phải là nguồn cấu hình cần commit để mọi máy giống nhau không?
6. Vì sao thiếu `.meta` có thể làm prefab hiện Missing Script dù file C# vẫn tồn tại?
7. Asset Serialization = Force Text giúp gì, và vì sao merge YAML hợp lệ vẫn cần kiểm tra Unity Editor?
8. Git LFS cần thêm điều kiện gì để CI nhận đúng texture/model lớn?
9. Vì sao Runner đúng Editor nhưng thiếu Android SDK/NDK/JDK vẫn không thể xác nhận Android Player?
10. Khi nào một config thuộc Git, khi nào thuộc secret manager?
11. Lệnh `-executeMethod` trong batchmode có tự xác nhận package lock không bị sửa không?
12. CI cần kiểm tra gì ngoài `Unity.exe` exit code bằng 0?
13. Vì sao `-nographics` build được không có nghĩa game đạt GPU frame budget?
14. Khi cache `Library/`, những fingerprint nào nên tham gia vào cache key?
15. Hai Player có SHA-256 khác nhau có luôn khác chức năng không?
16. Khi nâng Unity/package, vì sao cần có baseline và diff trước/sau?
17. Một rollback bằng manifest cũ có luôn khôi phục được dữ liệu cloud/savegame không?
18. Nếu máy A build PASS, CI FAIL, nên so commit, Editor và lock hash trước hay sửa gameplay code trước?

**Gợi ý tự đối chiếu:**

1. **Chưa.** Còn package graph, toolchain, project settings, assets, signing và build profile.
2. Manifest yêu cầu dependency trực tiếp; lockfile ghi graph đã resolve theo UPM.
3. Có thể resolve sang phiên bản khác, mất khả năng truy vết và gây lỗi chỉ có ở CI.
4. Mỗi lần fetch có thể lấy commit/API khác; nên pin revision/tag bất biến đã xác minh.
5. **Không.** Library là generated import/cache, không thay thế source/config được version control.
6. Unity references dùng GUID từ meta, máy mới có thể sinh GUID khác.
7. YAML dễ diff/merge hơn, nhưng semantic prefab overrides/scene behavior vẫn có thể sai.
8. Checkout cần fetch LFS objects, không chỉ lấy pointer text.
9. Build module/native toolchain và target OS/architecture là những dependency khác Editor version.
10. Thông số không nhạy cảm ở Git/config, private keys/tokens/license credentials ở secret manager.
11. **Không.** Phải kiểm tra Git status/hashes sau import/build và fail khi drift.
12. Test XML failures, BuildReport, artifact existence, Player smoke, log errors và metadata.
13. Headless build không chạy renderer/hardware cùng kịch bản gameplay trên thiết bị đích.
14. Editor version, OS/toolchain, target/platform, package lock/manifest và import config quan trọng.
15. **Không.** Timestamp, signing và packaging có thể tạo khác bytes; kiểm chứng hành vi riêng.
16. Để định vị hồi quy, kiểm tra compatibility và chuẩn bị rollback khi bản mới không đạt.
17. **Không.** Server schema/endpoint/asset format có thể đã đổi; cần test compatibility và backup.
18. So nguồn đầu vào trước để xác định có thật sự đang build cùng dự án; chỉ sửa code khi đã khoanh vùng.

**Kết luận:** khóa môi trường Unity là **một hợp đồng cộng tác có thể kiểm tra**, không phải ghi tên Editor trong README. Hãy commit **ProjectVersion, manifest/lockfile, Assets cùng .meta và ProjectSettings**, khóa toolchain/target/profile trong CI, tách secrets khỏi cấu hình, bắt lỗi drift sau import và tạo Player artifact kèm provenance. Sử dụng cache để tăng tốc nhưng luôn giữ đường **clean checkout**, và nâng Unity/package qua PR, smoke tests, thiết bị đích cùng kế hoạch rollback. Khi hai máy cùng build một commit, đội phải có bằng chứng vì sao kết quả giống hoặc khác — thay vì chỉ nói “trên máy tôi vẫn chạy”.
