# Tạo bản dựng bằng script và chạy Editor ở chế độ tự động trong Unity

## 1. Từ thao tác Build thủ công đến pipeline có thể kiểm chứng

Trong **MiniRunner Arena**, nhóm phát triển xây một game Unity 6 có scene Boot và Arena, GameObject/prefab của người chơi, C# MonoBehaviour điều khiển, vật lý, UI, âm thanh, Addressables và một bộ cấu hình hiệu năng cho thiết bị đích. Mỗi lần đưa bản thử nghiệm tới QA, một thành viên mở Unity, chọn nền tảng trong **File → Build Profiles**, bấm Build, nén kết quả rồi gửi file.

Cách làm này khó lặp lại và dễ phát sinh lỗi:

- Scene Boot ở đầu danh sách nhưng scene Arena chưa được bật trong cấu hình build: Editor chơi được, Player chuyển scene thì lỗi.
- Bản Android hôm nay dùng APK, tuần sau lẫn với AAB; một người dựng Development Build, người khác báo đây là Release.
- Game build lỗi nhưng job CI vẫn xanh vì Editor script chỉ ghi `Debug.LogError` và trả exit code 0.
- Unity được khởi động bằng target Windows rồi script đổi target Android trong cùng lượt chạy; Editor chưa reload assemblies/scripting symbols.
- Artifact của run trước vẫn nằm trong thư mục cũ và bị upload dù bản build mới thất bại.
- Nội dung Addressables remote không được dựng/đưa lên CDN nhưng `BuildPipeline` vẫn báo Player build thành công.

Mục tiêu của bài trong chương **Build và đóng gói**, thuộc module **GAME_UNITY**, là tự động hóa **build Unity Player bằng Editor C# script và gọi Unity Editor qua dòng lệnh**; đồng thời giữ bằng chứng đủ để phân biệt biên dịch thành công, build thành công và chạy được trên thiết bị. Đây là một phần của quy trình phát triển và phát hành game với scene, prefab, C#, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng.

### Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **Build Target**, **Build Profile**, **BuildPipeline**, **BuildPlayerOptions**, **BuildPlayerWithProfileOptions** và **BuildReport**.
2. Viết một entrypoint **`public static void Run()`** đặt trong thư mục `Assets/Editor`, dùng được với `-executeMethod`.
3. Gọi Editor bằng `-batchmode -quit -projectPath -buildTarget -executeMethod -logFile` hoặc `-activeBuildProfile`.
4. Kiểm tra **scene list, target đã chọn, BuildResult, artifact và exit code** thay vì chỉ nhìn console.
5. Dựng Windows, Android, Web theo **ba tiến trình Editor riêng**; không đổi target giữa một method batchmode.
6. Chạy **EditMode tests** trước build, ghi metadata/checksum và tách smoke test Player khỏi điều kiện Build PASS.
7. Xử lý an toàn signing credentials, cache, license, lỗi Android toolchain, Web delivery và Addressables version.

**Phiên bản:** Unity **6**, minh họa với tài liệu nhánh **6000.3.x**; API Build Profile có thay đổi giữa các nhánh 6000.x. `BuildPipeline.BuildPlayer(BuildPlayerOptions)` vẫn được hỗ trợ; với **saved Build Profile asset**, Unity khuyến nghị overload `BuildPlayer(BuildPlayerWithProfileOptions)` để áp dụng setting riêng của profile. Không cần chạy Unity thật mới đọc được bài, nhưng cần Unity + build modules khi thực hành.

## 2. Bốn lớp của một build đáng tin cậy

```text
 Git commit + ProjectSettings + Packages lock
                    │
                    ▼
      CI runner / Developer machine
       Unity Editor exact version
       installed modules / toolchain / license
                    │
                    ▼
       Unity.exe -batchmode -quit
          -projectPath PATH
          -buildTarget TARGET      HOẶC
          -activeBuildProfile ASSET
          -executeMethod N.C.Run
                    │
                    ▼
            Editor build script
    validate inputs → BuildPipeline.BuildPlayer
                    │
             BuildReport.summary
                 /       \
            Failed     Succeeded
              │             │
          exit != 0     validate artifact
                            │
                        metadata/hash
                            │
                      Player smoke test
                            │
                     QA/release approval
```

| Lớp | Điều cần chứng minh | Không đủ nếu chỉ... |
| --- | --- | --- |
| **Cấu hình** | Source đúng commit, Editor/package/modules đúng, target/scene đúng | Unity Editor mở được |
| **Biên dịch và build** | `BuildReport.summary.result == BuildResult.Succeeded`, process exit 0 | Không có exception trong một vài script |
| **Artifact** | File/thư mục xuất ra đúng vị trí/định dạng, chưa trộn bản cũ | Tên file có đuôi `.exe` hoặc `.apk` |
| **Gameplay/Phát hành** | Boot → Arena, input, prefab, asset, âm thanh, mạng, performance hoạt động trên target | BuildReport báo Succeeded |

Một Player `.exe` tồn tại trên đĩa sau khi job fail **không chứng minh** run hiện tại đã thành công: đó có thể là artifact từ lần trước. Vì vậy mỗi run cần **build ID riêng, output riêng và quy tắc không overwrite**.

## 3. Các khái niệm Unity phải phân biệt

### 3.1. Build Target, Build Profile và Scene list

| Khái niệm | Nhiệm vụ | Ví dụ |
| --- | --- | --- |
| **BuildTarget** | Nền tảng Unity biên dịch và đóng gói | `StandaloneWindows64`, `Android`, `WebGL` |
| **Build Profile** | Cấu hình build được lưu thành asset, có thể override Player Settings/scenes | `Assets/Settings/Build Profiles/Windows QA.asset` |
| **EditorBuildSettings.scenes** | Các scene cấu hình build mặc định và cờ enabled | `Boot.unity`, `Arena.unity` |
| **BuildPlayerOptions** | Mảng scene, output path, target và BuildOptions lập trình được | Script xây Player theo cấu hình thông thường |
| **BuildPlayerWithProfileOptions** | Build Player bằng saved `BuildProfile` asset | Build theo QA/Release profile |
| **BuildReport** | Kết quả build, thời gian, size và các bước | `report.summary.result` |

**Chọn nguồn cấu hình rõ ràng:** Đường chính của bài dùng `BuildPlayerOptions` và danh sách `EditorBuildSettings.scenes`. Nếu profile chứa **scene overrides hoặc settings khác mặc định**, dùng `BuildPlayerWithProfileOptions`, không cố áp `EditorBuildSettings.scenes` rồi tuyên bố đã dùng đúng profile.

### 3.2. Có thể dựng nhiều nền tảng trong một tiến trình batchmode không?

**Không nên.** Theo Unity 6, chọn `-buildTarget` hoặc `-activeBuildProfile` **ngay khi khởi động Editor** để hệ thống import/compile đúng target trước khi `-executeMethod` chạy. Các API đổi platform giữa một method, ví dụ `EditorUserBuildSettings.SwitchActiveBuildTargetAsync` hoặc `BuildProfile.SetActiveBuildProfile`, cần recompile/domain reload; reload đó không diễn ra như kỳ vọng khi method đang chạy. Tương tự `BuildPlayerOptions.target` **không bảo đảm** platform-specific assemblies đã đúng khi process khởi tạo ở một target khác.

```text
Run A: Editor process → -buildTarget StandaloneWindows64 → Player Windows
Run B: Editor process → -buildTarget Android             → Player Android
Run C: Editor process → -buildTarget WebGL               → Player Web

KHÔNG:
Một executeMethod → đổi target Windows → Android → Web → ba Player
```

Bạn có thể chạy ba job song song **trên ba checkout/workspace riêng**. Không mở cùng một project/`Library` với nhiều Unity Editor processes đang cùng ghi.

### 3.3. Build Profiles trong Unity 6

Trong **File → Build Profiles**, nhóm có thể lưu:

- `Windows QA.asset`: Development Build và một số development-only settings.
- `Android Release.asset`: target Android, AAB/signing theo quy trình phân phối.
- `Web QA.asset`: Web Build, compression/profile-specific settings.

Với **saved profile**, chạy `-activeBuildProfile "Assets/.../Windows QA.asset"` trước `-executeMethod` và dùng overload dành cho profile. Một profile asset phải nằm trong source control cùng `.meta` nếu CI cần tải đúng GUID/thiết lập.

## 4. Chuẩn bị project và runner trước khi viết script

### 4.1. Cấu trúc thực hành

```text
MiniRunner/
├── Assets/
│   ├── Scenes/
│   │   ├── Boot.unity
│   │   └── Arena.unity
│   ├── Prefabs/
│   │   └── PFB_Enemy.prefab
│   ├── Scripts/                  (Runtime MonoBehaviours)
│   ├── Tests/Editor/             (EditMode tests)
│   └── Editor/
│       ├── MiniRunnerCiBuild.cs  (Editor-only entrypoint)
│       └── BuildByProfile.cs     (ví dụ mở rộng)
├── Packages/
│   ├── manifest.json
│   └── packages-lock.json
├── ProjectSettings/
│   ├── ProjectVersion.txt
│   └── ...
└── BuildArtifacts/              (output, không commit)
    ├── StandaloneWindows64/<buildId>/
    ├── Android/<buildId>/
    └── WebGL/<buildId>/
```

`Assets/Editor` hoặc một **Editor-only assembly definition** là vị trí thích hợp cho `UnityEditor` APIs. Đừng đặt `using UnityEditor` trong script gameplay chạy trong Player: bản build sẽ không có UnityEditor assembly.

### 4.2. Preflight checklist

1. Cài đúng **Unity Editor patch version** như dự án yêu cầu; không dùng một đường dẫn “latest” mơ hồ.
2. Cài build modules tương ứng trong Unity Hub: Windows, Android Build Support (SDK/NDK/OpenJDK), Web Build Support; iOS cần quy trình Xcode/macOS để hoàn thiện ứng dụng phát hành.
3. Kích hoạt license/entitlement hợp lệ theo gói Unity và cách runner được quản lý.
4. Trong Build Profiles, đảm bảo `Boot.unity` đứng **đầu**, `Arena.unity` đứng sau và cả hai **Enabled** nếu không dùng scene override.
5. Kiểm tra Player Settings: bundle identifier, product/company, architecture, scripting backend, graphics API, Development flag và signing profile.
6. Đảm bảo CI checkout có đầy đủ `.meta`, `ProjectSettings`, `Packages` và không dùng cache import của một Unity version/platform khác.
7. Chỉ tạo build output **ngoài `Assets/` và `Library/`**; nếu cần log riêng, tạo thư mục log **trước** khi Editor khởi động.

**Lưu ý:** Script sẽ **validate scene đã enabled tồn tại**, nhưng không biết scene nào bắt buộc cho gameplay trừ khi ta viết thêm quy tắc. Một danh sách chỉ có `Boot.unity` vẫn có thể build PASS; smoke test phải bắt lỗi khi mở Arena, hoặc thêm EditMode contract test ở mục 9.

## 5. Các tham số CLI quan trọng

| Tham số | Ý nghĩa | Điều cần tránh |
| --- | --- | --- |
| `-projectPath "PATH"` | Project root chứa `Assets/Packages/ProjectSettings` | Trỏ nhầm tới riêng thư mục `Assets` |
| `-batchmode` | Chạy không cần tương tác GUI | Hiện dialog yêu cầu người bấm trong CI |
| `-quit` | Thoát Editor khi hoàn tất | Job bị treo vì Editor còn mở |
| `-executeMethod N.C.M` | Gọi static method trong Editor assembly | Sai namespace/class/method, script compile lỗi |
| `-buildTarget TARGET` | Đặt target khi Editor khởi động | Đổi target muộn bằng API trong script |
| `-activeBuildProfile PATH` | Dùng saved profile khi Editor khởi động | Không commit profile hoặc dùng đường dẫn sai |
| `-logFile PATH` | Lưu log đầy đủ | Chỉ dựa vào stdout rút gọn của batchmode |
| `-nographics` | Không khởi tạo GPU nếu job phù hợp | Dùng cho workflow cần bake GI hoặc GPU visual |
| `-accept-apiupdate` | Cho APIUpdater chạy trong batch khi thực sự cần | Tự nâng cấp API âm thầm trong release runner |
| `-runTests` | Dùng Unity Test Framework để chạy tests | Ghép thành một build step và làm mơ hồ exit/result |

`-executeMethod` yêu cầu **static method** được biên dịch và thường đặt dưới thư mục `Editor`. Muốn truyền tham số bổ sung, thêm vào dòng lệnh rồi đọc từ `Environment.GetCommandLineArgs()`. Để báo lỗi, **ném exception** hoặc gọi `EditorApplication.Exit(nonZero)`; `Debug.LogError` không tự là bảo đảm CI nhận mã lỗi khác 0.

**Phân biệt hai con đường build:**

- Không script: `-buildTarget Android -build` hoặc `-activeBuildProfile "...asset" -build`.
- Có script: `-buildTarget Android -executeMethod MiniRunner.BuildTools.MiniRunnerCiBuild.Run` hoặc `-activeBuildProfile "...asset" -executeMethod MiniRunner.BuildTools.BuildByProfile.Run`.

Không gắn cả `-build` và `-executeMethod` rồi giả định chỉ có một lần build. Chọn **một** entrypoint để quản lý kết quả.

## 6. Code chính — Editor script tạo Player và xác minh artifact

Tạo `Assets/Editor/MiniRunnerCiBuild.cs`. Mã dưới đây chủ động giới hạn ba target thực hành: **Windows 64-bit, Android, Web**. Runner chọn target bằng `-buildTarget`; script chỉ **kiểm tra** target đó, không thay đổi Player Settings hoặc platform giữa lúc chạy.

### 6.1. `MiniRunnerCiBuild.cs`

```csharp
using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace MiniRunner.BuildTools
{
    public static class MiniRunnerCiBuild
    {
        [Serializable]
        private sealed class BuildMetadata
        {
            public string buildId;
            public string unityVersion;
            public string target;
            public string result;
            public string sizeBytes;
            public double durationSeconds;
            public int sceneCount;
            public bool development;
            public string artifactName;
        }

        // -executeMethod MiniRunner.BuildTools.MiniRunnerCiBuild.Run
        public static void Run()
        {
            string buildId = RequiredValue("-ciBuildId");
            string expectedText = RequiredValue("-ciExpectedTarget");
            bool development = HasFlag("-ciDevelopment");

            // Không cho CI input chứa ../ hoặc ký tự path.
            if (!Regex.IsMatch(buildId, @"^[A-Za-z0-9_-]{1,64}$"))
                throw new BuildFailedException(
                    "ciBuildId chỉ cho phép A-Z, a-z, 0-9, _ và -.");

            if (!Enum.TryParse(expectedText, true,
                    out BuildTarget expected))
                throw new BuildFailedException(
                    "ciExpectedTarget không hợp lệ.");

            BuildTarget target = EditorUserBuildSettings.activeBuildTarget;
            if (target != expected)
                throw new BuildFailedException(
                    "Active target=" + target +
                    ", expected=" + expected +
                    ". Chọn -buildTarget từ dòng lệnh.");

            if (target != BuildTarget.StandaloneWindows64 &&
                target != BuildTarget.Android &&
                target != BuildTarget.WebGL)
                throw new BuildFailedException(
                    "Demo chỉ hỗ trợ Windows64/Android/WebGL.");

            // Nguồn scene mặc định, không dùng saved profile override.
            string[] scenes = EditorBuildSettings.scenes
                .Where(x => x.enabled)
                .Select(x => x.path)
                .ToArray();

            if (scenes.Length == 0)
                throw new BuildFailedException("Không có scene enabled.");

            foreach (string scene in scenes)
            {
                if (AssetDatabase.LoadAssetAtPath<SceneAsset>(scene) == null)
                    throw new BuildFailedException(
                        "Scene không tồn tại: " + scene);
            }

            string projectRoot =
                Directory.GetParent(Application.dataPath).FullName;
            string root = Path.Combine(
                projectRoot, "BuildArtifacts", target.ToString(), buildId);

            // Không dùng lại thư mục output của lần trước.
            if (Directory.Exists(root))
                throw new BuildFailedException(
                    "Output ID đã tồn tại: " + root);
            Directory.CreateDirectory(root);

            string artifact = GetOutputPath(target, root);
            var options = new BuildPlayerOptions
            {
                scenes = scenes,
                target = target,
                locationPathName = artifact,
                options = development
                    ? BuildOptions.Development : BuildOptions.None
            };

            Debug.Log("[CI_BUILD] START id=" + buildId +
                " target=" + target + " scenes=" + scenes.Length +
                " development=" + development);

            BuildReport report = BuildPipeline.BuildPlayer(options);
            if (report == null ||
                report.summary.result != BuildResult.Succeeded)
            {
                string outcome = report == null
                    ? "null-report"
                    : report.summary.result.ToString();
                throw new BuildFailedException(
                    "BuildPipeline failed: " + outcome);
            }

            CheckOutput(target, artifact);
            BuildSummary summary = report.summary;
            var metadata = new BuildMetadata
            {
                buildId = buildId,
                unityVersion = Application.unityVersion,
                target = target.ToString(),
                result = summary.result.ToString(),
                sizeBytes = summary.totalSize.ToString(),
                durationSeconds = summary.totalTime.TotalSeconds,
                sceneCount = scenes.Length,
                development = development,
                artifactName = Path.GetFileName(artifact)
            };

            File.WriteAllText(
                Path.Combine(root, "ci-build.json"),
                JsonUtility.ToJson(metadata, true), Encoding.UTF8);

            Debug.Log("[CI_BUILD] PASS id=" + buildId +
                " sizeBytes=" + summary.totalSize +
                " seconds=" + summary.totalTime.TotalSeconds);
        }

        private static string GetOutputPath(BuildTarget target, string root)
        {
            switch (target)
            {
                case BuildTarget.StandaloneWindows64:
                    return Path.Combine(root, "MiniRunner.exe");
                case BuildTarget.Android:
                    return Path.Combine(root,
                        EditorUserBuildSettings.buildAppBundle
                            ? "MiniRunner.aab" : "MiniRunner.apk");
                case BuildTarget.WebGL:
                    return Path.Combine(root, "Web");
                default:
                    throw new BuildFailedException("Unsupported target.");
            }
        }

        private static void CheckOutput(BuildTarget target, string output)
        {
            if (target == BuildTarget.WebGL)
            {
                if (!File.Exists(Path.Combine(output, "index.html")) ||
                    !Directory.Exists(Path.Combine(output, "Build")))
                    throw new BuildFailedException(
                        "Web output thiếu index.html hoặc Build/: " +
                        output);
                return;
            }

            if (!File.Exists(output) || new FileInfo(output).Length == 0)
                throw new BuildFailedException(
                    "Player file không tồn tại/trống: " + output);
        }

        private static string RequiredValue(string key)
        {
            string[] args = Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] != key) continue;
                if (i + 1 >= args.Length ||
                    args[i + 1].StartsWith("-"))
                    throw new BuildFailedException(
                        "Thiếu giá trị của " + key);
                return args[i + 1];
            }
            throw new BuildFailedException("Thiếu CLI arg " + key);
        }

        private static bool HasFlag(string key)
        {
            return Environment.GetCommandLineArgs().Contains(key);
        }
    }
}
```

### 6.2. Tại sao script phù hợp CI?

1. **Entrypoint cố định:** method static trong Editor assembly; runner gọi chính xác namespace/class/method bằng `-executeMethod`.
2. **Không chuyển target:** đối chiếu target đang active với `-ciExpectedTarget`; còn `-buildTarget` phải được truyền khi **khởi động** Unity.
3. **Scene hợp lệ:** lọc scene `enabled`, fail khi danh sách rỗng hoặc asset scene bị mất.
4. **Định danh artifact an toàn:** `ciBuildId` chỉ chứa chữ/số/`_`/`-`, từ chối path traversal và không overwrite output cũ.
5. **Output ngoài Assets:** `BuildArtifacts` nằm ở project root, không bị Unity AssetDatabase import như nội dung runtime.
6. **Đúng container platform:** Windows xuất `.exe`, Android xuất `.apk` hoặc `.aab` theo `buildAppBundle`, Web xuất thư mục có `index.html` và `Build`.
7. **Thất bại trả nonzero:** lỗi validate hoặc `BuildResult` khác `Succeeded` khiến method ném `BuildFailedException`, Unity batchmode ghi lỗi để CI nhận process exit khác 0.
8. **Có dấu vết:** `ci-build.json` chứa version/target/size/time/scene count và Development flag; CI có thể bổ sung commit SHA và checksum trong bước tiếp theo.

Đây là **ví dụ BuildPlayerOptions**. Không đảm bảo tự áp tất cả profile-specific overrides. `BuildSummary.totalSize` là thống kê Player build của Unity, **không** đại diện cho RAM thiết bị hay số byte truyền CDN. Bản build vẫn phải chạy smoke test.

### 6.3. Đừng chỉ log lỗi rồi để process exit 0

```csharp
// Sai cho CI: process vẫn có thể trả 0.
if (report.summary.result != BuildResult.Succeeded)
    Debug.LogError("Build failed");

// Đúng: phản ánh BuildResult thành thất bại của job.
if (report.summary.result != BuildResult.Succeeded)
    throw new BuildFailedException("Build failed");
```

Unity có thể trả nonzero khi một exception không được xử lý trong `-executeMethod` (hoặc script dùng `EditorApplication.Exit(nonZero)`). Script này dùng exception vì log còn ghi được stack/error. **Không upload** artifact nếu BuildReport failed hoặc process exit khác 0.

## 7. Gọi Editor tự động: Windows, Android, Web

### 7.1. Windows PowerShell

```powershell
# Thay các đường dẫn và exact Unity patch theo runner thật.
$Unity = "C:\Program Files\Unity\Hub\Editor\6000.3.XXf1\Editor\Unity.exe"
$Project = "C:\UnityProjects\MiniRunner"
$Logs = "C:\BuildLogs"
New-Item -ItemType Directory -Force $Logs | Out-Null

# Dùng một dòng lệnh để tránh rủi ro xuống dòng PowerShell.
& $Unity -batchmode -quit -projectPath $Project -buildTarget StandaloneWindows64 -executeMethod MiniRunner.BuildTools.MiniRunnerCiBuild.Run -ciBuildId windows_ci_042 -ciExpectedTarget StandaloneWindows64 -logFile "$Logs\windows_ci_042.log"

$code = $LASTEXITCODE
if ($code -ne 0) {
    Get-Content "$Logs\windows_ci_042.log" -Tail 100
    exit $code
}

$exe = Join-Path $Project "BuildArtifacts\StandaloneWindows64\windows_ci_042\MiniRunner.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    Write-Error "Unity exit 0 nhưng không có EXE."
    exit 2
}
Write-Host "Build verified: $exe"
```

`6000.3.XXf1` là ví dụ **chưa có version patch cụ thể**, phải thay đúng bản Editor cài trên runner. `C:\BuildLogs` cần được tạo trước khi gọi Unity. `$LASTEXITCODE` là mã thoát của process Unity vừa chạy; khi fail, bước CI phải dừng ngay.

### 7.2. Android — lần Editor riêng

```powershell
$Unity = "C:\Program Files\Unity\Hub\Editor\6000.3.XXf1\Editor\Unity.exe"
$Project = "C:\UnityProjects\MiniRunner"
New-Item -ItemType Directory -Force "C:\BuildLogs" | Out-Null

& $Unity -batchmode -quit -projectPath $Project -buildTarget Android -executeMethod MiniRunner.BuildTools.MiniRunnerCiBuild.Run -ciBuildId android_ci_043 -ciExpectedTarget Android -logFile "C:\BuildLogs\android_ci_043.log"

if ($LASTEXITCODE -ne 0) {
    Write-Error "Android build failed; xem build log."
    exit 1
}
```

`EditorUserBuildSettings.buildAppBundle` hoặc Build Profile quyết định output `.aab`/`.apk` theo cấu hình; **không** kết luận APK có thể upload mọi store. Android release còn cần đúng package ID, architecture, signing, Android SDK/NDK/JDK. Script demo **không** chứa keystore password.

### 7.3. macOS — Web build, không dùng file:// để test

```bash
UNITY="/Applications/Unity/Hub/Editor/<UNITY_VERSION>/Unity.app/Contents/MacOS/Unity"
PROJECT="$HOME/UnityProjects/MiniRunner"
mkdir -p "$HOME/BuildLogs"

"$UNITY" -batchmode -quit -projectPath "$PROJECT" -buildTarget WebGL -executeMethod MiniRunner.BuildTools.MiniRunnerCiBuild.Run -ciBuildId web_ci_044 -ciExpectedTarget WebGL -logFile "$HOME/BuildLogs/web_ci_044.log"
code=$?

if [ "$code" -ne 0 ]; then
  tail -n 100 "$HOME/BuildLogs/web_ci_044.log"
  exit "$code"
fi

test -f "$PROJECT/BuildArtifacts/WebGL/web_ci_044/Web/index.html" ||
  { echo "Missing Web index.html"; exit 2; }
```

Trên Linux, thay đường dẫn executable Unity theo Unity Hub trên Linux. **Web** còn đòi hosting HTTP/HTTPS, đúng `Content-Encoding`/`Content-Type` và CORS cho remote AssetBundles/Addressables. Không mở `index.html` trực tiếp qua `file://` rồi coi đó là kiểm thử deploy đầy đủ.

## 8. Lỗi khi đổi target, sử dụng -nographics và license

### 8.1. Những API không thể thay bước chọn target trước lúc compile

| Cách làm sai | Vì sao rủi ro trong batchmode | Giải pháp |
| --- | --- | --- |
| `EditorUserBuildSettings.SwitchActiveBuildTargetAsync(Android)` rồi ngay lập tức BuildPlayer Android | Chuyển nền tảng phải recompile/reload assemblies | Khởi động Editor mới với `-buildTarget Android` |
| `BuildProfile.SetActiveBuildProfile` trong method rồi build ngay | Profile, scripting defines/assemblies chưa chắc đã áp dụng | CLI `-activeBuildProfile` trước `-executeMethod` |
| Chỉ đặt `BuildPlayerOptions.target=WebGL` trong process Windows | Code đang compile bằng target khác | Chọn WebGL từ CLI và validate |
| Thay `PlayerSettings` scripting symbols rồi build ngay | Define thay đổi cần domain reload | Cấu hình trước bằng saved profile |
| Mở Unity GUI đồng thời cùng project với batch Editor | Project/Library lock và import xung đột | Đóng GUI hoặc dùng checkout khác |

**Một target mỗi process** là ranh giới do Unity docs khuyến nghị cho build CLI ổn định, không phải hạn chế của C# thông thường. Có thể parallelize **bằng nhiều runner/workspace riêng**, không bằng nhiều target trong một method đang chạy.

### 8.2. `-batchmode` khác `-nographics`

- `-batchmode` là chế độ tự động, tránh GUI interaction; gần như mọi job CI nên dùng.
- `-nographics` không khởi tạo graphics device, có ích khi script/test không cần GPU, nhưng **không cho rằng mọi bước build GI/visual assets đều hoạt động**.
- Unity nêu `-nographics` không hỗ trợ một số **GI baking** cần graphics Meta Pass. Shader/import/render plugin cũng có thể yêu cầu cấu hình đặc thù.
- Khi dùng `-nographics`, luôn chỉ định `-logFile` vì cách xuất log có thể thay đổi; không coi stdout tối giản là log đầy đủ.

### 8.3. License và module

Unity Editor cần entitlement/license phù hợp. Cách kích hoạt có thể khác giữa **Personal, Pro, Enterprise/Industry** và chính sách runner. Một số quy trình manual license chỉ hỗ trợ một số loại license nhất định; **không tự đưa credential Unity ID vào command string hoặc repository**. Runner nên được chuẩn bị theo tài liệu licensing chính thức và bảo vệ log/secret store.

`-accept-apiupdate` hữu ích khi thực sự nâng Editor/API trong batchmode, nhưng **release runner không nên tự sửa source âm thầm**. Chạy upgrade trong branch có review rồi commit kết quả. Không bật `-ignorecompilererrors` để làm pipeline “xanh” khi C# compile hỏng.

## 9. Chạy Unity Test Framework trước bước BuildPlayer

### 9.1. Vì sao tách test và build thành hai tiến trình?

Một bản Player có thể build PASS dù dữ liệu gameplay bị lỗi. Ngược lại, một test EditMode fail không có nghĩa hệ Unity BuildPipeline tự biết phải dừng; **CI** cần định nghĩa rõ thứ tự. Giải pháp đơn giản là **test step** chạy Editor một lần, sau đó **build step** chạy Editor lần khác với `-executeMethod` và target tương ứng.

```text
Checkout exact commit
     │
     ▼
Unity Test Framework -runTests
     ├─ fail → giữ testResults.xml / Editor.log, stop
     └─ pass → Unity BuildPlayer process mới
                   ├─ fail → giữ build log, stop
                   └─ pass → kiểm tra artifact
                                  │
                                  ▼
                             Player smoke test
                                  │
                                  ▼
                           QA / Release gate
```

Ví dụ EditMode tests từ Windows PowerShell:

```powershell
$Unity = "C:\Program Files\Unity\Hub\Editor\6000.3.XXf1\Editor\Unity.exe"
$Project = "C:\UnityProjects\MiniRunner"
New-Item -ItemType Directory -Force "C:\BuildLogs" | Out-Null
New-Item -ItemType Directory -Force "C:\TestResults" | Out-Null

& $Unity -batchmode -quit -projectPath $Project -runTests -testPlatform EditMode -testResults "C:\TestResults\editmode.xml" -logFile "C:\BuildLogs\editmode.log"

$code = $LASTEXITCODE
if ($code -ne 0) {
    Write-Error "EditMode tests failed"
    exit $code
}
if (-not (Test-Path -LiteralPath "C:\TestResults\editmode.xml")) {
    Write-Error "Test step không tạo XML report."
    exit 2
}
```

Trong runner production, **còn phải parse XML test result và đảm bảo mọi test được kỳ vọng đã chạy**, không chỉ thấy file tồn tại. Test runner/Unity version có thể áp dụng exit code và output format khác; khóa version package Unity Test Framework. Đừng để các test dùng graphics device chạy bằng `-nographics` nếu test case không hỗ trợ.

### 9.2. Test contract scene đầu tiên

Tạo `Assets/Tests/Editor/BuildSceneContractTests.cs` trong test assembly thuộc Editor:

```csharp
using System.Linq;
using NUnit.Framework;
using UnityEditor;

public sealed class BuildSceneContractTests
{
    [Test]
    public void BootAndArenaAreIncludedInCorrectOrder()
    {
        var scenes = EditorBuildSettings.scenes
            .Where(s => s.enabled)
            .Select(s => s.path)
            .ToArray();

        Assert.That(scenes.Length, Is.GreaterThanOrEqualTo(2));
        Assert.That(scenes[0],
            Is.EqualTo("Assets/Scenes/Boot.unity"));
        Assert.That(scenes,
            Does.Contain("Assets/Scenes/Arena.unity"));
    }
}
```

Đây là contract **cho cấu hình EditorBuildSettings mặc định**. Nếu dự án có scene overrides theo saved Build Profile, phải thay validator để kiểm đúng **profile của build cụ thể**. Không viết test một scene list chung rồi ngầm cho rằng nó kiểm hết mọi profile.

**EditMode khác PlayMode:** EditMode phù hợp code dữ liệu, asset paths, editor validators; PlayMode/Player tests phát hiện lifecycle GameObject/MonoBehaviour, physics, UI/input, scene loading và kết nối. Một test EditMode PASS **không chứng minh** bản Android/Web chạy được.

## 10. Unity 6 Build Profiles: overload dành riêng cho saved profile

Khi QA cần **profile Windows QA** có scene/defines/Player Settings khác Release, dùng `-activeBuildProfile` cùng `BuildPlayer(BuildPlayerWithProfileOptions)`. Ví dụ đơn giản sau chọn một **Web QA profile** đã lưu trong project:

```csharp
// Assets/Editor/BuildByProfile.cs
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Profile;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace MiniRunner.BuildTools
{
    public static class BuildByProfile
    {
        public static void Run()
        {
            // Profile đã được chọn từ CLI TRƯỚC khi compile.
            BuildProfile profile = BuildProfile.GetActiveBuildProfile();
            if (profile == null)
                throw new BuildFailedException(
                    "Chưa có saved Build Profile active.");

            var options = new BuildPlayerWithProfileOptions
            {
                buildProfile = profile,
                // Ví dụ profile Web: đầu ra là một folder.
                locationPathName = "BuildArtifacts/WebProfile_QA",
                options = BuildOptions.None
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            if (report == null ||
                report.summary.result != BuildResult.Succeeded)
                throw new BuildFailedException("Profile build failed.");

            Debug.Log("Profile build PASS, size=" +
                report.summary.totalSize);
        }
    }
}
```

Lệnh mẫu:

```powershell
$Unity = "C:\Program Files\Unity\Hub\Editor\6000.3.XXf1\Editor\Unity.exe"
$Project = "C:\UnityProjects\MiniRunner"
New-Item -ItemType Directory -Force "C:\BuildLogs" | Out-Null
& $Unity -batchmode -quit -projectPath $Project -activeBuildProfile "Assets/Settings/Build Profiles/Web QA.asset" -executeMethod MiniRunner.BuildTools.BuildByProfile.Run -logFile "C:\BuildLogs\web_profile.log"
```

**Không gọi `BuildProfile.SetActiveBuildProfile` từ `Run` rồi mong build profile mới có scripting symbols đúng ngay lập tức.** Lưu profile trước, dùng CLI chọn, và **dùng BuildPlayerWithProfileOptions**. Đoạn này minh họa API, **chưa** có unique build ID và validation theo platform; production cần mở rộng theo mẫu mục 6. Với Windows/Android/iOS, `locationPathName` phải có dạng đúng target (file `.exe`, `.apk`/`.aab` hoặc Xcode project folder), không dùng chung đường dẫn output Web cho mọi profile.

| Đường build | Ưu điểm | Khi nào dùng |
| --- | --- | --- |
| `BuildPlayerOptions` và `-buildTarget` | Gọn, code tự kiểm soát scene/target/output | Lab, project ít profiles |
| `BuildPlayerWithProfileOptions` và `-activeBuildProfile` | Dùng cài đặt profile được version control | CI đa cấu hình QA/Release và settings overrides |
| `-build` không script | Dễ chạy một build mặc định | Khi không cần metadata/validation custom |

## 11. Kiểm tra artifact: build thành công vẫn có thể không chạy được

### 11.1. `BuildReport` và exit status

`BuildPipeline.BuildPlayer` trả về `BuildReport`. Trạng thái quan trọng:

| Trường | Công dụng | Hạn chế |
| --- | --- | --- |
| `summary.result` | `Succeeded`, `Failed`, `Cancelled` ... | Không chứng minh gameplay |
| `summary.totalTime` | Thời gian do pipeline báo | Không gồm tất cả queue/network/copy artifact |
| `summary.totalSize` | Byte build được Unity báo | Không là RAM runtime hay transfer size CDN |
| `summary.platform` | Platform của bản dựng | Cần đối chiếu CLI target/profile |
| `summary.outputPath` | Output được báo bởi Unity | Phải kiểm file thực tồn tại |

Với Windows, kiểm `MiniRunner.exe` và các thư mục/data liên quan. Với Android, kiểm `.apk`/`.aab`, package ID, ký số và khả năng cài. Với Web, kiểm `index.html`, `Build/*`, `.wasm`/`.data` và file loader; browser phải tải qua HTTP/HTTPS cùng **MIME, Content-Encoding và CORS** đúng khi có remote assets.

### 11.2. Tại sao cần SHA-256/manifest?

Một manifest chứa `buildId`, source commit, Unity version, target, mode, size, hash, tests, thời điểm build và content version giúp QA đối chiếu bản cài. Hash giúp phát hiện file đổi khi upload/download; **không tự biến build thành reproducible bit-for-bit**, vì các yếu tố metadata/timestamps/toolchain có thể làm hash khác giữa hai lần build cùng commit.

Ví dụ thêm checksum ở bước CI PowerShell **sau khi build PASS**:

```powershell
$Project = "C:\UnityProjects\MiniRunner"
$exe = Join-Path $Project "BuildArtifacts\StandaloneWindows64\windows_ci_042\MiniRunner.exe"
if (-not (Test-Path -LiteralPath $exe)) { exit 2 }
$hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
Write-Host "Verified SHA256: $hash"
```

**Không dùng checksum như chữ ký phát hành:** Hash không xác thực ai tạo file nếu metadata/hash cùng bị sửa. Với kênh phân phối cần **code signing và kiểm soát quyền upload** riêng.

### 11.3. Ba kết quả phải ghi riêng

| BuildPipeline | Artifact | Smoke test Player | Quyết định |
| --- | --- | --- | --- |
| Succeeded | Tồn tại, hợp lệ | PASS | Có thể chuyển QA/release gate |
| Succeeded | Thiếu hoặc trống | Chưa chạy | **FAIL**: không có artifact đáng tin |
| Succeeded | Hợp lệ | Scene Arena không load | **FAIL**: runtime lỗi |
| Failed | File cũ còn tồn tại | Không được lấy làm kết quả run này | **FAIL** |
| Succeeded | Web files có đủ | Browser báo lỗi CORS/CDN catalog | **FAIL** ở bước staging |

### 11.4. Khi dùng Addressables

`BuildPipeline.BuildPlayer` không bảo đảm đã thực hiện đầy đủ một **Addressables content build**, remote bundle upload và catalog rollout theo mọi cấu hình. Nếu MiniRunner tải scene Arena 2 hoặc skin qua Addressables:

1. Thêm bước build content đúng target và group/build profile.
2. Đối chiếu catalog, bundle hash và CDN URL với Player release ID.
3. Upload bundle và catalog theo thứ tự tránh client đọc catalog mới nhưng bundle chưa có.
4. Kiểm tra local/remote `Addressables.LoadAssetAsync` trong Player thật.
5. Duy trì nội dung cũ cần thiết cho phiên Player chưa cập nhật, có release/rollback policy.

Một game có thể **build Player PASS** nhưng không chơi được do Addressables missing key, CORS, sai platform bundle, duplicated dependencies hoặc resource lifecycle không đúng. Đây là **lỗi release/integration**, không phải lý do tự thêm `-ignorecompilererrors`.

## 12. Thiết kế pipeline CI hoàn chỉnh

```text
Git commit / merge request
   │
   ▼
Checkout + validate exact Unity version, modules, profile, license
   │
   ▼
EditMode Tests (new Unity process)
   ├─ FAIL → log + test XML, stop
   ▼
Build Player (new Unity process, one target/profile)
   ├─ FAIL → Editor.log + build failure report, stop
   ▼
Artifact validation (path, size, metadata, checksum)
   ├─ FAIL → stop, do not upload stale files
   ▼
Smoke test on target Player/device/browser
   ├─ FAIL → crash/runtime logs, stop
   ▼
Upload QA/staging artifact + logs + checksum
   │
   ▼
Approval → secure signing/store/CDN release
```

### 12.1. Script wrapper Windows cho một job build

```powershell
# Ví dụ wrapper CI một target. Các đường dẫn cần được thay thực tế.
$Unity   = "C:\Program Files\Unity\Hub\Editor\6000.3.XXf1\Editor\Unity.exe"
$Project = "C:\UnityProjects\MiniRunner"
$Target  = "StandaloneWindows64"
$BuildId = "windows_ci_042"
$LogDir  = "C:\BuildLogs"

New-Item -ItemType Directory -Force $LogDir | Out-Null
$Log = Join-Path $LogDir "$BuildId.log"

& $Unity -batchmode -quit -projectPath $Project -buildTarget $Target -executeMethod MiniRunner.BuildTools.MiniRunnerCiBuild.Run -ciBuildId $BuildId -ciExpectedTarget $Target -logFile $Log

$unityExit = $LASTEXITCODE
if ($unityExit -ne 0) {
    Get-Content $Log -Tail 80
    Write-Error "Unity build failed: $unityExit"
    exit $unityExit
}

$root = Join-Path $Project "BuildArtifacts\$Target\$BuildId"
$exe = Join-Path $root "MiniRunner.exe"
$manifest = Join-Path $root "ci-build.json"
if (-not (Test-Path -LiteralPath $exe) -or
    -not (Test-Path -LiteralPath $manifest)) {
    Write-Error "Thiếu artifact/manifest, không upload."
    exit 2
}

$sha256 = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
Write-Host "PASS build=$BuildId SHA256=$sha256"
# Upload chỉ sau khi Player smoke tests PASS.
```

**Các lưu ý vận hành:**

- Job cần bắt **process exit code ngay sau Unity**; đừng để một command chạy sau đó làm mất `$LASTEXITCODE`.
- `-logFile` phải trỏ vào thư mục đã có; thu toàn bộ log làm artifact debug nhưng **không log signing password/tokens**.
- Bắt buộc dùng build ID **không trùng** để tránh tải nhầm artifact cũ.
- Nếu CI platform không phải Windows, chuyển wrapper sang bash/runner tương ứng; không dùng PowerShell Windows path trong macOS/Linux.
- Không tự upload lên store/CDN trong `MiniRunnerCiBuild.Run()`: publish cần kiểm soát secret, approval, rollback.
- Nếu người dùng hủy job, CI phải dừng chờ process/thu thập logs theo chính sách và không nhận một output chưa xác minh là PASS.

### 12.2. CI logging tối thiểu

| Trường báo cáo | Ví dụ | Vai trò |
| --- | --- | --- |
| `sourceCommit` | `cafe1234` | Truy nguồn chính xác |
| `unityVersion` | `6000.3.XXf1` | Biết compiler/import pipeline |
| `target/profile` | `StandaloneWindows64 / Windows QA` | Đúng build configuration |
| `buildId` | `windows_ci_042` | Ghép log/test/artifact |
| `result` | `Succeeded` | Unity BuildReport |
| `durationSeconds` | `205` | Theo dõi CI regression |
| `sizeBytes` + SHA-256 | Giá trị được đo | Kiểm tra artifact |
| `testResults` + smoke test | XML + pass/fail | Release gate |
| `contentVersion` | Addressables catalog version | Tương thích Player/content |

Không ghi username/password, keystore secrets, service-account key, license file hoặc access token vào report.

## 13. Tái lập build, cache và bảo mật signing

### 13.1. Vì sao build lần đầu chậm?

Pipeline thường có các giai đoạn:

- Mở Unity Editor, kiểm tra entitlement.
- Resolve packages, import textures/models/audio/shaders vào `Library`.
- Compile C# và các assemblies theo target/scripting defines.
- Với IL2CPP, chuyển C# IL sang C++, compile/link native toolchain.
- Xây scene/player data, nén và đóng gói.
- Android: Gradle, SDK/NDK/JDK, manifest/signing; iOS: export Xcode project và xử lý Xcode/signing.

Cache import có thể giảm thời gian nhưng cần **key theo exact Unity version, package lock, build target, platform/toolchain và import settings**. Không chia sẻ một `Library` đang ghi đồng thời cho nhiều runners.

### 13.2. So sánh ba cách chạy

| Cách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Tuần tự trên một runner | Dễ quản lý license/workspace | Chậm; đổi platform có thể reimport |
| Song song trên runners riêng | Rút wall-clock của pipeline | Tốn tài nguyên/license, cần cache riêng |
| Song song cùng project root/Library | **Không khuyến nghị** | Project lock/cache race và source/generated files bị tranh chấp |

**Cùng commit không bảo đảm byte-identical:** output còn phụ thuộc Unity patch, package/toolchain, order và timestamp metadata, signing, compression, cache, môi trường. Chỉ tuyên bố bit-for-bit reproducible khi đã đo kiểm băm output và kiểm soát các yếu tố liên quan.

### 13.3. Cách bảo vệ secrets và hành vi release

- Dùng **CI secret manager**, quyền tối thiểu và không `echo` secret ra log.
- Không commit Android keystore password, certificate private key, service-account credential hoặc store API token vào `Assets`, `ProjectSettings`, script hay manifest.
- Không truyền secret trong CLI args dễ bị lưu trong process listings/logs nếu có phương án an toàn khác.
- Nếu job cần ký phát hành, tách bước signing/upload, giới hạn runner/branch được quyền gọi và yêu cầu approval.
- Không dùng `Development Build` hoặc bật debug/profiler không phù hợp cho bản store phát hành.
- Khi runner bị hủy/compromised, thu hồi credentials, không tin các artifact chưa được kiểm chứng.

## 14. Lab MiniRunner: build ba nền tảng

**Đề bài:** Có project Unity 6 với hai scene `Boot` và `Arena`, prefab `PFB_Enemy`, HUD và một asset Addressables dùng trong Arena. Người học tạo script build từ CLI, chạy EditMode tests, kiểm artifact và chạy Player. **Ba target được chạy bằng ba tiến trình Unity độc lập**.

### 14.1. Thông số giả định

| Thuộc tính | Giá trị lab | Ý nghĩa |
| --- | --- | --- |
| Unity | 6000.3.x, exact patch do runner chọn | Không chọn ngẫu nhiên |
| Scene order | `Boot.unity`, `Arena.unity` | Cả hai enabled |
| Windows build ID | `windows_ci_042` | Output riêng cho Windows |
| Android build ID | `android_ci_043` | Output APK/AAB theo cấu hình |
| Web build ID | `web_ci_044` | Output Web folder |
| Build Mode | Release mặc định | `-ciDevelopment` chỉ cho QA |
| Output | `BuildArtifacts/<target>/<buildId>` | Ngoài `Assets`/`Library` |
| Test step | Unity Test Framework EditMode | Fail → dừng build |

### 14.2. Thực hiện 12 bước

1. Khóa source commit và Unity version; kiểm tra build modules, Player Settings, package lock, license và thư mục output/log.
2. Bật Boot/Arena theo đúng thứ tự trong Build Profiles; với saved profile, kiểm tra scene overrides riêng.
3. Tạo `Assets/Editor/MiniRunnerCiBuild.cs` bằng code mục 6, đợi Editor compile thành công.
4. Tạo test EditMode mục 9, chạy `-runTests -testPlatform EditMode` và kiểm kết quả XML; **không** build nếu test fail.
5. Đóng Editor GUI nếu đang mở cùng project; khởi động Windows CLI `-buildTarget StandaloneWindows64`.
6. Xác minh Windows artifact + `ci-build.json`, mở bản `.exe` trên PC, vào Boot → Arena và kiểm tra input/UI/audio.
7. Chạy invocation Android **mới** `-buildTarget Android`; kiểm tra `.apk`/`.aab` và cài/thử trên thiết bị tương thích.
8. Chạy invocation Web **mới** `-buildTarget WebGL`; kiểm tra thư mục Web và test trang bằng localhost/HTTPS.
9. Thử dùng build ID đã tồn tại: script phải fail trước khi ghi đè; thử ID `../bad` để kiểm preflight chặn path traversal.
10. Thử `-buildTarget StandaloneWindows64 -ciExpectedTarget Android`: code phải fail sớm, CI exit khác 0.
11. Bỏ Arena khỏi danh sách scene và build với **ID mới**: EditMode contract test phải fail, hoặc runtime smoke test phát hiện lỗi; đừng tưởng preflight generic tự biết Arena là bắt buộc.
12. Lưu lại **log, build ID, commit, result, totalTime, artifact hash và kết quả Player smoke test**; đánh dấu từng target PASS/FAIL riêng, không gộp một lần Editor chạy thành cả ba nền tảng.

### 14.3. Ma trận 18 ca kiểm thử

| Ca | Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| A | Hai scene hợp lệ, Boot đầu tiên | Test contract PASS và build đủ scene |
| B | Không có scene enabled | `BuildFailedException`, exit != 0 |
| C | Scene path bị xóa nhưng vẫn enabled | Preflight fail, ghi path |
| D | `-ciBuildId` bị thiếu | Fail, không output tùy tiện |
| E | `-ciBuildId=../bad` | Regex chặn traversal |
| F | Build ID đã có output root | Fail, không ghi đè |
| G | `-ciExpectedTarget` khác `-buildTarget` | Fail trước BuildPlayer |
| H | `BuildReport.summary.result != Succeeded` | Process fail, không upload |
| I | Report Succeeded nhưng EXE bị xóa | Artifact validation/publish gate fail |
| J | Windows build đúng | `MiniRunner.exe`, Boot → Arena chạy |
| K | Android xuất AAB khi buildAppBundle true | Đúng extension, signing/QA theo target |
| L | Web output đủ file | Host localhost/HTTPS, scenes tải được |
| M | Web AssetBundle CDN sai CORS | Build có thể PASS, release smoke FAIL |
| N | Run `-runTests` có test thất bại | CI dừng trước build |
| O | `-nographics` với GI bake cần GPU | Không suy sẽ chạy như GUI; ghi hạn chế |
| P | Mở hai Unity processes cùng workspace | Không được coi là pipeline hợp lệ |
| Q | Profile overrides nhưng dùng BuildPlayerOptions mặc định | Phát hiện sai settings; dùng profile overload |
| R | Build success nhưng Android Player crash | QA FAIL, không release |

### 14.4. Tiêu chí đạt

- Chạy Unity batch mode không cần người thao tác dialog; logs được giữ.
- Build có **đúng target/profile được chọn trước khi Editor compile**, một process cho mỗi target.
- BuildResult, exit code và artifact validation cùng PASS.
- Build ID/metadata/checksum khớp run đang đánh giá, không lấy bản cũ.
- Tests và Player smoke đều qua; Android/Web test trên platform tương ứng.
- Không rò signing/Unity license secrets ra source, log hay artifact.

## 15. Bài tập tự kiểm tra và phép tính

### Đề bài

1. Nhóm cần build Windows, Android, Web. Nếu **một Editor batch process chỉ dựng một target**, cần ít nhất bao nhiêu invocation? Có nên đổi target từ `-executeMethod` giữa chừng không?
2. Danh sách build có Boot (enabled), Arena (enabled), Debug (disabled). Nếu script lọc `enabled`, có bao nhiêu scene vào Player và scene đầu là gì?
3. Editor script gọi BuildPlayer, Unity trả `BuildResult.Failed` nhưng code chỉ `Debug.LogError`, process exit 0. CI sai ở đâu? Cần sửa cách báo lỗi như thế nào?
4. Ba lượt build lần đầu mất lần lượt Windows **300 s**, Android **540 s**, Web **240 s**. Tổng thời gian tuần tự là bao nhiêu phút? Nếu có ba runner độc lập và chạy song song hoàn toàn, thời gian lý thuyết tối thiểu theo job dài nhất là bao nhiêu phút?
5. Android sau khi có import cache giảm từ **540 s** xuống **360 s**. Giảm bao nhiêu giây và bao nhiêu phần trăm so với ban đầu?
6. Build Player có size **180 MiB**, file nén khi upload **125 MiB**. Dung lượng tải giảm bao nhiêu MiB và phần trăm? Có suy ra RAM runtime từ file tải không?
7. Web build PASS, `index.html` tồn tại nhưng AssetBundle trên CDN bị CORS chặn. Có được phát hành không và bằng chứng nào cần xem?
8. CI output Android là `.apk` nhưng kênh phân phối yêu cầu `.aab`. Cần kiểm những cấu hình nào, vì sao BuildResult PASS chưa đủ?
9. Hai runner cùng mở một project/Library. Có rủi ro gì và nên tổ chức workspace/cache ra sao?
10. Report Succeeded nhưng file EXE không còn khi upload. Nêu ít nhất ba phép kiểm bắt buộc ở gate artifact.
11. Một game cần Build Profile Windows QA với scene override riêng. Vì sao `BuildPlayerOptions` lấy `EditorBuildSettings.scenes` không chắc áp dụng đúng profile? Cần API nào?
12. Build target đúng và EditMode tests đều PASS nhưng Android mở màn hình đen sau khi tải scene. Nên tuyên bố pipeline hoàn tất hay chuyển sang bước chẩn đoán nào?

### Tự đối chiếu

- **1:** **Ba invocation** riêng, mỗi lần chọn `-buildTarget` hoặc `-activeBuildProfile`. Không dùng `SwitchActiveBuildTargetAsync` để chuyển platform bên trong một lượt method batch.
- **2:** Có **hai scene**, Boot đứng đầu, Arena đứng sau. Debug bị loại vì disabled.
- **3:** CI chỉ xem exit 0 nên nhận false PASS. Phải kiểm `report.summary.result` và **throw `BuildFailedException`**/`EditorApplication.Exit(nonZero)` khi fail, kiểm artifact trước upload.
- **4:** Tuần tự `300+540+240=1080 s=18 phút`. Song song lý thuyết `max(300,540,240)=540 s=9 phút`, chưa tính startup/queue/CPU contention.
- **5:** `540−360=180 s`, tỷ lệ `180/540×100≈33,33%`. Cache giảm thời gian, không bảo đảm output byte-identical.
- **6:** `180−125=55 MiB`, tỷ lệ `55/180×100≈30,56%`. Không suy RAM runtime từ kích thước file nén; textures, heap/GPU và dữ liệu giải nén khác nhau.
- **7:** **Không release**; cần Browser DevTools Console/Network, HTTPS/CORS response headers, Addressables catalog/bundle paths và Player runtime smoke test.
- **8:** Kiểm `EditorUserBuildSettings.buildAppBundle`/Build Profile, signing, package ID, architecture và store yêu cầu. APK hợp lệ không tự đáp ứng AAB distribution policy.
- **9:** Import/project lock, file/cache race hoặc artifact bị trộn. Chạy **checkout/workspace/Library riêng** hoặc tuần tự; cache key đúng Unity/platform, không share Library đang ghi.
- **10:** Kiểm (a) process exit/BuildReport, (b) đúng đường dẫn build ID với file **tồn tại/không rỗng**, (c) hash/manifest/source version khớp. Sau đó mới smoke test và upload.
- **11:** `EditorBuildSettings.scenes` có thể khác scene list override của profile. Dùng `-activeBuildProfile` và `BuildPlayer(BuildPlayerWithProfileOptions)`, validate đúng profile.
- **12:** **Chưa hoàn tất**; cần Player runtime logs, graphic/shader/scene/asset dependency, target device smoke test và Profiler. Test Editor không thay Player test.

## 16. Troubleshooting

| Biểu hiện | Nguyên nhân thường gặp | Cách kiểm và khắc phục |
| --- | --- | --- |
| `-executeMethod` không tìm method | Sai tên, method không static, compile lỗi hoặc sai assembly | Dùng FQN `Namespace.Class.Run`; kiểm Editor compilation |
| Unity thoát với exit 1 | Compile exception, build failure, license, import lỗi | Đọc logfile đầy đủ, tìm nguyên nhân đầu tiên |
| Unity không kết thúc job | Thiếu `-quit` hoặc code chờ dialog/Task | Bật `-batchmode -quit`, bỏ tương tác UI |
| CI xanh dù build thất bại | Script chỉ `Debug.LogError` | Kiểm BuildResult và throw/Exit nonzero |
| Build ghi vào Assets hoặc đọc chính output | Sai root output | Dùng project root/`BuildArtifacts` ngoài Assets |
| Player mở được Boot nhưng thiếu Arena | Scene disabled/sai profile overrides | Contract test và Player smoke |
| Windows build dùng Android scripting defines | Chọn target muộn trong method | `-buildTarget` ở CLI trước script |
| Android IL2CPP/Gradle fail | Thiếu module SDK/NDK/JDK, architecture/toolchain mismatch | Pin modules, kiểm build/Gradle logs |
| APK được tạo nhưng cần AAB | `buildAppBundle` sai cho release profile | Đặt AAB, signing và test store upload |
| iOS output không phải IPA ngay | Unity thường export Xcode project | Build/sign trên Mac/Xcode theo workflow |
| Web files đủ nhưng trang không load | MIME, Brotli, CORS, HTTPS, catalog mismatch | Kiểm browser Network/Console và staging server |
| Saved profile không áp setting riêng | Dùng BuildPlayerOptions thay profile overload | `BuildPlayerWithProfileOptions` |
| `-nographics` gây lỗi baking GI | Bước phụ thuộc GPU | Runner có graphics context hoặc tách bước |
| Job không có license | Runner entitlement chưa kích hoạt | Thiết lập Unity licensing đúng plan, bảo vệ credentials |
| Nhiều process cùng project path | Unity project/Library lock và cache race | Workspace riêng |
| Output cũ bị phát hành nhầm | Reuse build ID/thư mục | Unique ID, không overwrite, hash + manifest |
| Remote Addressables thiếu trong Player | Content chưa build/upload hoặc sai target | Bước content riêng, smoke load |
| Thử nghiệm trên Editor đạt, Player crash | Runtime dependencies/device khác | Chạy Player smoke, thu device logs |
| Credentials xuất hiện trong log | Script/CI echo secret | Dùng secret manager và giới hạn quyền |

## 17. Tổng kết và tài liệu Unity chính thức

**Build tự động đáng tin** phải kết hợp **cấu hình đúng, script có lỗi rõ và output được kiểm thử**:

1. Viết script **Editor-only** có `public static void Run()`, dùng `BuildPipeline.BuildPlayer` đúng overload.
2. Chọn `-buildTarget` hoặc `-activeBuildProfile` **trước lúc khởi động/compile**; **mỗi process một platform/profile**.
3. Chạy `-batchmode -quit -projectPath -executeMethod -logFile`; lưu process exit code, không chỉ đọc console.
4. Validate scene/build ID/output; `BuildResult.Succeeded` **và artifact hợp lệ** mới cho CI build step PASS.
5. Tách Unity Test Framework, build, asset packaging, artifact checks, Player smoke, signing và upload thành các gate riêng.
6. Pin Unity/modules/packages/profile, bảo vệ cache/credential, giữ build metadata và source commit.
7. Chỉ chuyển QA hoặc phát hành khi bản Player chạy đúng trên **thiết bị/nền tảng đích**, không dựa vào trạng thái Editor Build đơn thuần.

### Tài liệu Unity chính thức

- [Unity 6 — Build a player from the command line](https://docs.unity.com/en-us/engine/6000.3/manual/building-and-publishing/build-command-line)
- [Unity 6 — Editor command-line arguments](https://docs.unity.com/en-us/engine/6000.3/manual/unity-editor/command-line-arguments/editor)
- [Unity 6 — Create a custom build script](https://docs.unity.com/en-us/engine/6000.3/manual/building-and-publishing/build-customize-build-pipeline/build-script-build)
- [Unity 6 — BuildPipeline.BuildPlayer API](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityeditor/buildpipeline/buildplayer)
- [Unity 6 — Run tests from the command line](https://docs.unity.com/en-us/engine/6000.3/manual/programming-environment/test-framework-introduction/running-tests/run-tests-from-command-line)
- [Unity 6 — Build Profiles](https://docs.unity.com/en-us/engine/6000.3/manual/building-and-publishing/build-profiles/build-profiles.html)
- [Unity 6 — Licenses and activation](https://docs.unity.com/en-us/engine/6000.3/manual/get-started/install-and-upgrade/licenses-and-activation)
- [Unity 6 — Manual licensing limits](https://docs.unity.com/en-us/engine/6000.3/manual/get-started/install-and-upgrade/licenses-and-activation/manual-license-activation)
