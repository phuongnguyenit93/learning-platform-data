# Thiết lập ignore và quản lý tệp nhị phân lớn

Một nhóm phát triển game Unity có thể gặp ba sự cố sau ngay trong tuần làm việc đầu tiên: máy A mở Scene bình thường nhưng máy B thấy **Missing Script** sau clone; Pull Request chứa hàng chục nghìn file trong `Library`; họa sĩ sửa `Character.psd` 250 MB khiến clone ngày càng chậm nhưng Git không thể hợp nhất hai phiên bản PSD độc lập. Chúng là ba vấn đề khác nhau: **mất metadata**, **đưa cache vào lịch sử mã nguồn** và **thiếu chiến lược version file nhị phân**.

Bài thuộc chương **Cộng tác và CI** của **GAME_UNITY** — phát triển và phát hành trò chơi Unity, tổ chức Scene/GameObject/Prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là xây workflow **Git + Unity + Git LFS + CI** để một commit có thể mở lại trên máy khác mà không mang cache máy cá nhân đi cùng.

**Nhớ ba vai trò:** `.gitignore` quy định đường dẫn chưa theo dõi sẽ bị Git bỏ qua; `.gitattributes` quy định cách Git xử lý nội dung đã được theo dõi; **Git LFS** lưu pointer trong Git, còn object nhị phân gốc nằm ở LFS storage. Unity cần **file gốc và `.meta`** để tái tạo dữ liệu import và các liên kết GUID.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân loại **source assets, serialized YAML, metadata, package dependencies, Unity cache, build outputs** và binary source lớn.
- Thiết lập **Visible Meta Files** và **Asset Serialization = Force Text** để Git theo dõi đúng nguồn tài nguyên.
- Tạo `.gitignore` bỏ qua `Library`, `Temp`, `Obj`, `Build`, `Logs` mà không bỏ nhầm `Assets`, `Packages`, `ProjectSettings` và `.meta`.
- Giải thích vì sao một file đã được commit **không ngừng tracked** chỉ bằng cách thêm rule ignore.
- Tạo `.gitattributes` ổn định line endings cho Unity YAML và đăng ký `.psd`/`.fbx`/`.blend` vào **Git LFS**.
- Phân biệt thêm file mới, chuyển file đã tracked trong một commit, và **rewrite lịch sử Git** với các mức rủi ro khác nhau.
- Xử lý asset nhị phân không merge được bằng **ownership, locking hoặc Version Control phù hợp**.
- Thiết kế CI **clean clone + hydrate Git LFS + Unity import/test/build**, tránh báo xanh giả khi thiếu binary.
- Kiểm tra một Pull Request có rename asset, thay `.meta`, conflict và binary lớn, kèm checklist tái hiện lỗi.

## 2. Bản đồ một Unity project và quyết định commit

Ví dụ một repository chỉ chứa **một Unity project**, đặt Git root cũng là Unity project root:

```text
CoopGame/
├── Assets/
│   ├── Scenes/
│   │   ├── Main.unity
│   │   └── Main.unity.meta
│   ├── Prefabs/
│   │   ├── Player.prefab
│   │   └── Player.prefab.meta
│   ├── Scripts/
│   │   ├── PlayerController.cs
│   │   └── PlayerController.cs.meta
│   └── Art/
│       ├── Character.fbx
│       ├── Character.fbx.meta
│       ├── Character.psd
│       └── Character.psd.meta
├── Packages/
│   ├── manifest.json
│   └── packages-lock.json
├── ProjectSettings/
│   └── ProjectVersion.txt
├── Library/                       (cache import)
├── Temp/                          (generated)
├── Logs/                          (logs local)
├── UserSettings/                  (preferences cá nhân)
├── .gitignore
└── .gitattributes
```

| Loại | Git có nên theo dõi? | Giải thích |
| --- | --- | --- |
| `Assets/**`: scripts, scenes, prefabs, shaders, materials, ScriptableObjects, art source | **Có** | Nội dung nguồn game cần để tái tạo build. |
| `Assets/**.meta`, cả metadata cho folder | **Có, bắt buộc theo asset** | Chứa GUID và importer settings; giúp liên kết Prefab/Scene. |
| `Packages/manifest.json` | **Có** | Danh sách packages; có thể gồm dependency nội bộ. |
| `Packages/packages-lock.json` | **Có** | Khóa resolved dependency graph phục vụ đồng bộ và CI. |
| Embedded package code, asmdef và meta trong `Packages` | **Có** nếu dự án sở hữu | Source code thực, không phải cache. |
| `ProjectSettings/**`, gồm `ProjectVersion.txt` | **Có** | Cấu hình chung của Unity, target/build/render/input. |
| `.gitignore`, `.gitattributes` | **Có** | Chính sách chung của các máy/CI. |
| `Library/**` | **Không** | Imported artifacts/editor cache được Unity tái tạo. |
| `Temp/**`, `Obj/**`, `Logs/**` | **Không** | Generated state và log cục bộ. |
| `Build/**`, `Builds/**` | **Thường không** | Player APK/EXE, đưa vào artifact/release storage. |
| `UserSettings/**` | **Thường không** | Cài đặt cá nhân của Editor. |
| `MemoryCaptures/**`, `Recordings/**` | **Thường không** | Có thể rất lớn/nhạy cảm, phải lưu có kiểm soát. |
| `.psd`, `.fbx`, `.blend`, `.wav` | **Có nếu thuộc nguồn thực** | Binary source; nhiều trường hợp nên dùng LFS. |

**Không đồng nhất “binary” với “file nên ignore”.** `Character.fbx` là asset nguồn, trong khi `Library/Artifacts/*` là cache import. Một dự án mất asset nguồn sẽ không thể build được từ clean clone, bất kể Git repository nhỏ đến đâu.

### 2.1. Khi Git root khác Unity root

Ví dụ monorepo có `game-unity/` và `backend/`. Rule `/[Ll]ibrary/` trong `game-unity/.gitignore` áp tương đối với **game-unity**, còn rule cùng tên ở `RepoRoot/.gitignore` chỉ áp đến `RepoRoot/Library`. Khi dùng root-level ignore trong monorepo, phải viết `/game-unity/[Ll]ibrary/`. **Xác định đường dẫn trước khi áp cấu hình**, không copy nguyên rule vào sai thư mục.

## 3. Vì sao file `.meta` quyết định tính toàn vẹn dự án?

Unity tạo `.meta` bên cạnh mỗi asset và folder bên dưới `Assets`. File chứa **GUID của asset** và dữ liệu import như cách texture nén/đọc, model rig, audio load type. Một Prefab có script thường tham chiếu script theo **GUID**, không dựa đơn thuần vào tên `PlayerController.cs`.

```text
Assets/Scripts/PlayerController.cs
Assets/Scripts/PlayerController.cs.meta
          |
          +--> guid: 8d1b...      (chuỗi minh họa)
                     |
Assets/Prefabs/Player.prefab ----+--> reference theo GUID
```

Nếu người A commit `PlayerController.cs` nhưng **không commit `PlayerController.cs.meta`**, Unity trên máy B có thể tạo **GUID mới**. Khi Prefab tham chiếu GUID cũ, hiện **Missing Script**. Với texture hoặc Material, lỗi có thể là mất Sprite, sai Texture Type, mất shader setup, hoặc Asset bị import khác setting.

**Quy tắc:**

1. Commit asset và `.meta` của chính nó **cùng một thay đổi**.
2. Rename/move trong **Unity Project window** khi có thể; Unity thường move `.meta` đi cùng và giữ GUID.
3. Nếu move bằng file manager/Git, đảm bảo cả asset lẫn file `.meta` được chuyển/rename; không xóa meta rồi để Unity sinh lại.
4. Một folder nguồn trống vẫn có thể có `folder.meta`; Git không lưu thư mục rỗng, nên metadata folder có ý nghĩa với project cần được theo dõi.
5. Đừng sửa GUID bằng tay để “sửa nhanh” Missing Script trừ khi có quy trình kiểm chứng reference và backup cụ thể.

### 3.1. Hai thiết lập Unity Editor

- **Edit > Project Settings > Version Control:** dùng **Visible Meta Files** (trong nhiều phiên bản Unity 6, đây là mặc định khi dùng hệ VCS ngoài). Mục tiêu là metadata có thể được quản lý trong Git.
- **Edit > Project Settings > Editor > Asset Serialization > Mode:** chọn **Force Text** để Unity serialize Scene/Prefab/Material và các tài nguyên hỗ trợ ở dạng text/YAML, phục vụ diff/merge và review.

**Force Text không chuyển PSD/FBX/PNG/âm thanh/video thành text.** Nó tác động các asset Unity serialize được; source binary từ Photoshop/Blender/DAW vẫn nhị phân. Khi đổi Asset Serialization cho project lớn, review số lượng file bị viết lại và chạy smoke tests; đừng tự reserialize toàn bộ project chỉ để sửa một conflict nhỏ.

## 4. `.gitignore` mẫu cho Unity

Đặt file `.gitignore` dưới **Unity project root**. Đây là **mẫu cơ bản**, tinh giản từ [GitHub Unity.gitignore](https://github.com/github/gitignore/blob/main/Unity.gitignore), cần review theo project:

```gitignore
# Unity generated import/cache state
/[Ll]ibrary/
/[Tt]emp/
/[Oo]bj/
/[Ll]ogs/
/[Uu]ser[Ss]ettings/
/[Bb]uild/
/[Bb]uilds/

# Captures / recordings often large and potentially sensitive
/[Mm]emory[Cc]aptures/
/[Rr]ecordings/

# IDE personal cache
/.vs/
/.idea/
*.suo
*.user
*.userprefs
*.pidb
*.opendb

# Generated solution/project files at this project root
/*.csproj
/*.sln
/*.slnx
/*.unityproj

# Unity crash and generated build leftovers
mono_crash.*
sysinfo.txt
/*_BackUpThisFolder_ButDontShipItWithYourGame/
/*_BurstDebugInformation_DoNotShip/

# Example release packages in this root
/*.apk
/*.aab
/*.obb

# Optional, only after inspecting actual project:
# /.vscode/
# /ExportedGradleProject/
# /Assets/Art/GeneratedPreviewCache/
```

**Các rule sai nghiêm trọng:**

```gitignore
# WRONG: illustrative only - DO NOT use these
Assets/
*.meta
Packages/
ProjectSettings/
*.unity
*.prefab
*.asset
```

Chúng làm thiếu source, GUID, settings hoặc serialized game state. **Không ignore `Assets/Plugins/` một cách máy móc**: native `.dll`, `.so`, `.aar`, `.framework` cùng `.meta` có thể cần để build, trừ khi đã được cung cấp bằng package source/dependency có version và quyền phân phối hợp lệ.

### 4.1. Những ngoại lệ tùy project phải quyết định riêng

- `.unitypackage` có thể là export tạm hoặc **tài liệu phát hành/source cần giữ**; chọn theo thư mục, không bỏ qua toàn extension khi chưa biết.
- `Assets/AddressableAssetsData` có thể chứa **cấu hình nhóm/source Addressables**; không ignore cả folder. Phân biệt config source và Addressables content builds/output được sinh.
- `.vscode/` có thể chứa preference cá nhân hoặc cấu hình debugging chung; đội phải thỏa thuận.
- Một thư mục tên `Build` có thể do team cố dùng làm source/template; rule ignore root chỉ đúng nếu thực sự là build output.
- Memory Captures có thể chứa dữ liệu người dùng/đối tượng runtime: không chuyển toàn bộ lên Git LFS chỉ vì cần điều tra một lỗi; lưu riêng theo quyền truy cập và thời hạn.

## 5. Kiểm chứng ignore và sửa khi cache đã lỡ commit

Lệnh dưới đây là **bài tập gợi ý**, không phải thao tác đã thực hiện trên project của người dùng:

```bash
git status --short

# Tìm rule nào áp vào path giả định
git check-ignore -v --no-index Library/ArtifactDB
git check-ignore -v --no-index Temp/scratch.dat

# File nguồn và .meta thường KHÔNG có output
git check-ignore -v --no-index Assets/Scenes/Main.unity
git check-ignore -v --no-index Assets/Scenes/Main.unity.meta

# Kiểm file nào đã được Git index
git ls-files -- Library/
git ls-files -- Temp/
git ls-files -- Assets/
```

- `git check-ignore -v` in ra rule/path khi bị ignore; im lặng khi không match là bình thường. `--no-index` cho phép kiểm rule ngay cả với path đã tracked.
- `git ls-files -- Library/` **vẫn hiển thị** file trước đây đã commit, bất kể `.gitignore` vừa thêm có rule.
- `git status --ignored --short` cho phép xem ignored state, nhưng có thể in hàng nghìn dòng; giới hạn phạm vi kiểm tra khi cần.

Nếu `Library` đang tracked thật sự, đã kiểm rõ đó là cache và cả đội đồng ý bỏ khỏi Git index:

```bash
git status --short
git ls-files -- Library/

# Chỉ bỏ tracking, giữ file trên working tree
git rm -r --cached -- Library/
git add .gitignore
git status --short
git commit -m "Stop tracking Unity Library cache"
```

**`git rm -r --cached` không xóa file trong working directory**, nhưng làm chúng bị xóa **khỏi revision Git mới**; đây là thay đổi lớn cần review. Nếu không có file tracked, `git rm` có thể báo lỗi pathspec, không cần cố chạy. Không dùng `git clean -fdx` hoặc recursive delete để thử sửa ignore: chúng có thể xóa tài sản cục bộ chưa commit.

**Lưu ý lịch sử:** bỏ tracking hôm nay không làm các blob cache trong **các commit lịch sử** tự biến mất. Tối ưu lịch sử phải cân nhắc riêng, có thể thay đổi toàn bộ commit hashes.

## 6. Git LFS phù hợp cho loại file nào?

Git có thể version binary thông thường, nhưng mỗi lần một PSD/FBX lớn thay đổi thường là một blob mới; Git không merge được layer PSD hoặc hình học FBX như YAML. Với các file lớn và thay đổi nhiều, **Git LFS** có thể giúp Git repository nhẹ hơn, nhờ lưu bản tham chiếu nhỏ ở Git và tải object thật từ LFS storage.

| Asset | Thông thường | Gợi ý |
| --- | --- | --- |
| `.cs`, `.json`, `.shader`, `.asmdef` | Text, diff tốt | Git thường. |
| `.unity`, `.prefab`, `.mat`, `.controller` | Unity text nếu Force Text | Git thường; review merge. |
| `.meta` | Metadata text có GUID | **Git thường**, kể cả meta của LFS asset. |
| `.psd`, `.psb` | Layered art source | LFS nếu lớn/cần nhiều version, có thể lock. |
| `.fbx`, `.blend`, `.glb` | Model/animation source | LFS cho asset lớn, thường không merge. |
| `.exr`, `.tif`, `.wav`, `.mp4` | Texture/audio/video lớn | LFS theo tài nguyên thực sử dụng. |
| `.png`, `.jpg` | Binary, nhiều file nhỏ | Không cần LFS cho mọi icon; cân nhắc kích thước và số bản revision. |
| `Library/Artifacts` | Generated binary | **Ignore**, tuyệt đối không cần LFS. |
| `.apk`, `.aab`, bản build Player | Build output | CI artifacts / release storage, không source repo. |

Một nhóm có thể đặt ngưỡng **ví dụ** “xem xét LFS nếu file source trên 20 MiB hoặc thường xuyên đổi”. **Đây không phải ngưỡng mặc định của Git/Unity**. Lưu ý `git lfs track "*.psd"` theo extension sẽ áp cả file PSD nhỏ; nếu muốn ngưỡng thật theo bytes thì cần workflow/tool chọn theo path và policy, không phải rule extension tự kiểm size.

**LFS không biến 250 MiB thành 1 KiB trên server.** Pointer Git nhỏ, nhưng **object thực và các version** vẫn có chi phí storage và transfer; hosted CI có thể tải lại rất nhiều phiên bản asset nếu checkout khác revision thường xuyên.

## 7. `.gitattributes`: text vs LFS

Mẫu cho một Unity project dùng Force Text; **lựa chọn binary extension phải phù hợp team**:

```gitattributes
* text=auto

# Unity serialized text and metadata
*.meta        text eol=lf
*.unity       text eol=lf
*.prefab      text eol=lf
*.mat         text eol=lf
*.asset       text eol=lf
*.controller  text eol=lf
*.anim        text eol=lf
*.overrideController text eol=lf
*.playable    text eol=lf
*.asmdef      text eol=lf
*.asmref      text eol=lf
*.inputactions text eol=lf

# Source code / project configuration
*.cs     text eol=lf
*.shader text eol=lf
*.hlsl   text eol=lf
*.compute text eol=lf
*.uxml   text eol=lf
*.uss    text eol=lf
*.json   text eol=lf
*.yaml   text eol=lf
*.yml    text eol=lf

# Selected large binary source assets
*.psd   filter=lfs diff=lfs merge=lfs -text
*.psb   filter=lfs diff=lfs merge=lfs -text
*.fbx   filter=lfs diff=lfs merge=lfs -text
*.blend filter=lfs diff=lfs merge=lfs -text
*.exr   filter=lfs diff=lfs merge=lfs -text
*.wav   filter=lfs diff=lfs merge=lfs -text
*.mp4   filter=lfs diff=lfs merge=lfs -text
```

**Giải thích kỹ:**

- `text eol=lf` chuẩn hóa line endings trong Git cho file thực sự là text. Với một `.asset` nhị phân do importer/plugin tạo, phải **kiểm loại file thật và cấu hình ngoại lệ**; đừng ép mọi binary vào text conversion.
- `filter=lfs diff=lfs merge=lfs -text` đánh dấu file thuộc Git LFS. `.gitattributes` chỉ hướng dẫn Git, **không sửa importer settings của Unity**.
- `Character.fbx.meta` không match `*.fbx` và tiếp tục là text trong Git thường; giữ GUID.
- `*.psd` khớp toàn repository theo cách Git attributes match; muốn chỉ `Assets/Art`, đặt pattern scoped hoặc tệp `.gitattributes` tại folder đó.
- Với Unity Scene/Prefab YAML, **UnityYAMLMerge** có thể giúp giải xung đột nếu cả team cấu hình driver đúng; không thêm custom merge attribute khi driver chưa được cấu hình. LFS **không** làm PSD tự hòa giải.

## 8. Git LFS: lần đầu thêm source asset lớn

Git LFS cần có trên máy **và Git hosting** phải hỗ trợ object storage. Người học có thể thực hành:

```bash
git lfs version
git lfs install

# Các lệnh track ghi/update .gitattributes
git lfs track "*.psd"
git lfs track "*.fbx"
git lfs track "*.blend"

git lfs track
git status --short
git add .gitattributes

# Ví dụ thêm cùng lúc binary source và .meta của Unity
git add Assets/Art/Character.psd
git add Assets/Art/Character.psd.meta

git status --short
git commit -m "Track source artwork through Git LFS"
git push origin feature/art-import
```

Một Git LFS pointer trong Git object có dạng minh họa:

```text
version https://git-lfs.github.com/spec/v1
oid sha256:<sha256-of-binary-object>
size 262144000
```

`size 262144000` chỉ minh họa một object khoảng **250 MiB**. Trong working directory sau `git lfs pull`, `Character.psd` phải chứa dữ liệu PSD thật, **không phải ba dòng text**. Khi chưa hydrate, Unity có thể coi file “PSD bị lỗi/không import được”; đừng xóa `.psd.meta` để chữa một lỗi LFS.

Kiểm những gì thực sự được track bằng LFS:

```bash
git lfs track
git lfs ls-files
git lfs status
git lfs fsck

git check-attr filter diff merge text -- Assets/Art/Character.psd

# Tải object cần thiết ở revision hiện tại
git lfs pull
```

**`git lfs ls-files` có thể rỗng dù `.gitattributes` đã có rule**, nếu chưa có file nào được đưa vào Git index qua filter LFS. Chỉ khi file được add đúng, pointer mới thuộc commit. Khi push, Git và LFS remote đều phải nhận đối tượng; nếu LFS upload thất bại, cần xử lý trước khi bảo đồng đội clone.

## 9. Đưa binary đã tracked trước đó sang LFS

Nếu `Hero.psd` đã nằm trong Git index dưới dạng binary thường trước khi khai `git lfs track "*.psd"`, Git LFS **không tự chuyển các commit cũ**. Có hai công việc khác nhau: **chuyển file ở revision hiện tại** và **viết lại toàn bộ lịch sử**.

### 9.1. Chuyển file hiện tại bằng commit mới

Sau khi nhóm review phạm vi, working tree sạch và có backup, có thể dùng:

```bash
# Kiểm phạm vi file nguồn của đội
git status --short
git ls-files -- Assets/Art/

# Thiết lập filter
git lfs install
git lfs track "*.psd"
git add .gitattributes

# Áp lại clean filters cho tracked assets đúng thư mục
git add --renormalize -- Assets/Art/

# Xem phạm vi và file LFS thật
git diff --cached --stat
git lfs ls-files
git status --short

# Sau khi review, commit và push theo workflow nhóm
git commit -m "Migrate current source art to Git LFS"
```

**`git add --renormalize` có thể stage nhiều thay đổi ngoài ý muốn** nếu file trong thư mục có line endings/filter mới. Vì vậy kiểm staged diff, tránh chạy trên toàn repository không xét tác động. Nếu một binary chưa từng được tracked, chỉ cần `git add` bình thường. Đừng xóa `.meta` của asset trong lúc migrate.

Với các file đã được convert trong **commit hiện tại**, `git lfs ls-files` phải liệt kê đúng đường dẫn. Sau push, thử **clean clone ở máy khác** để kiểm remote chứa object thật, không chỉ pointer.

### 9.2. Vì sao lịch sử Git vẫn lớn?

Một `Hero.psd` 220 MiB từng được commit qua 10 revision. Dù revision mới chuyển sang Git LFS, **các blob ở những commit trước vẫn thuộc Git history**. `git lfs track` và `git add --renormalize` **không viết lại lịch sử**.

Để **khảo sát trước khi ra quyết định**, có thể chạy trên bản sao hoặc clone chuyên dùng:

```bash
git lfs migrate info --everything
```

Một thao tác `git lfs migrate import --everything` có thể **thay đổi commit SHA và các ref liên quan**. **Không chạy việc này trong shared repository nếu chưa được repository owner/team phê duyệt**: cần backup, maintenance window, branch freeze, thông báo re-clone/reset, kiểm PR/CI/release tags/forks và quyền force push. Trường hợp cần xóa **secret bị lộ**, chuyển sang LFS **không phải một biện pháp bảo đảm thu hồi bản sao cũ**, cần quy trình security incident riêng.

## 10. Merge, asset ownership và Git LFS locking

Git LFS giải quyết **cách lưu**, không tự giải quyết **conflict nội dung**. Hai họa sĩ cùng sửa một file `Hero.psd`, cả hai tạo binary khác nhau: Git chỉ biết chúng xung đột, không biết nên hợp nhất các layer nào.

| Kiểu file | Khả năng giải quyết conflict | Chiến lược |
| --- | --- | --- |
| `.cs`, `.shader`, `.json` | Diff/merge theo text tương đối tốt. | Branch, code review, tests. |
| `.unity`, `.prefab` YAML | Có thể merge nhưng kết quả logic vẫn cần kiểm. | Chia Scene/Prefab ownership, thử UnityYAMLMerge, mở Editor smoke test. |
| `.meta` | Text nhưng GUID/import settings rất nhạy cảm. | Giữ GUID, tránh hai GUID cho một asset, review metadata. |
| `.psd`, `.fbx`, `.blend` | Không merge tự động có ý nghĩa. | Giao một owner cho asset hoặc dùng locking. |
| Build artifacts | Không cần merge/version trong Git. | CI artifacts/release. |

### 10.1. LFS lock cho file không merge được

Nếu Git hosting **hỗ trợ Git LFS File Locking**, team có thể đánh dấu pattern `lockable`:

```bash
git lfs track --lockable "*.psd"
git add .gitattributes

# Người sửa lấy lock, kiểm quyền và owner
git lfs lock Assets/Art/Hero.psd
git lfs locks

# Sau khi chỉnh, commit/push và review xong
git lfs unlock Assets/Art/Hero.psd
```

`lockable` có thể làm file **read-only khi không có lock** theo client/server setup. Không dùng `unlock --force` để lấy lock của người khác khi chưa phối hợp. Nếu remote không hỗ trợ locks, dùng **ownership/task assignment** hoặc cân nhắc **Unity Version Control (UVCS) / Perforce** cho pipeline nhiều binary lớn và exclusive checkouts.

### 10.2. Cùng sửa Scene khác với cùng sửa PSD

Scene và Prefab được Unity serialize theo YAML khi Force Text có thể dùng **UnityYAMLMerge/Smart Merge** sau khi cấu hình merge driver chính xác. Nhưng hai người cùng sửa component, Prefab overrides, Transform hierarchy hoặc scene lighting vẫn có **xung đột logic** dù text merge không báo lỗi. Sau merge phải mở Scene, kiểm Missing Components/References và chạy Play Mode tests; Git báo “merge success” không phải kiểm thử gameplay.

## 11. Đổi tên, di chuyển và xóa asset: review cùng metadata

Khi làm việc trên Unity project chung, thao tác rename/move trong **Project window của Unity Editor** là lựa chọn tốt vì Unity có thể **di chuyển file `.meta` và giữ GUID**. Nếu đổi bằng file explorer hoặc Git, phải bảo đảm meta đi theo.

**Quy trình minh họa:**

1. Họa sĩ chuyển `Assets/Art/Boss.fbx` sang `Assets/Characters/Boss.fbx` trong Unity Project window.
2. Git diff có thể nhận diện rename của **Boss.fbx** và **Boss.fbx.meta**; reviewer kiểm GUID meta vẫn giống.
3. Vì asset gốc qua LFS, kiểm `git check-attr filter -- Assets/Characters/Boss.fbx` và `git lfs ls-files`. Nếu `.gitattributes` chỉ scoped thư mục Art, đường mới có thể mất LFS rule.
4. Mở Prefab/Scene dùng Boss, kiểm Mesh/Materials/Animator/Addressable references.
5. Commit cùng những serialized references thực sự thay đổi; không commit lại toàn bộ Library do Editor import.

**Sai lầm phổ biến:** chỉ xóa `Boss.fbx.meta` vì nghĩ Unity sẽ regenerate. Unity có thể sinh GUID mới và làm mất reference; phải khôi phục **metadata gốc** từ Git/backup nếu đã lỡ.

## 12. CI/clone sạch: LFS object phải được tải trước Unity import

Một build chạy tốt trên máy lập trình viên **không chứng minh** repository đầy đủ: máy này đã có `Library` cache, asset được copy thủ công hoặc package đã tải sẵn. CI là nơi thử lại từ **clean clone** và có thể phát hiện thiếu nguồn.

```mermaid
flowchart TD
    A["Checkout commit + .gitattributes"]
    B["Hydrate LFS objects / verify binary source"]
    C["Load Unity version from ProjectVersion.txt"]
    D["Resolve Packages/manifest + packages-lock"]
    E["Recreate Library by importing Assets + meta"]
    F["Run tests and Player build"]
    G["Publish build + logs as CI artifacts"]
    A --> B --> C --> D --> E --> F --> G
```

**Điều kiện PASS sau clean clone:**

- Repo có `Assets`, `Packages`, `ProjectSettings` và `.meta` cần thiết; không dựa vào `Library` đã commit.
- Git LFS file trong working tree là **binary thật** (PSD/FBX/audio), không phải ba dòng `version https://git-lfs.github.com/spec/v1`.
- Unity Editor/Hub/CI dùng **đúng phiên bản** trong `ProjectSettings/ProjectVersion.txt`, package lock và platform modules phù hợp.
- Unity import thành công, không Missing Script/texture/material; các package/plugin hợp lệ được tải bằng nguồn có thể lặp lại.
- CI test và build Player theo target mong muốn, kết quả log/build được lưu **ở artifact storage**, không push vào `Assets` hoặc Git lịch sử.

### 12.1. Ví dụ GitHub Actions preflight

`actions/checkout` có tham số `lfs: true`; mặc định nó **không tải LFS objects**. Đây là workflow minh họa **checkout + kiểm source**, phần Unity build phải cấu hình tiếp theo license/runner/toolchain riêng:

```yaml
name: Unity source preflight

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verify-source:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout Git source and LFS objects
        uses: actions/checkout@v4
        with:
          lfs: true

      - name: Verify project and binary source
        shell: bash
        run: |
          git lfs version
          git lfs pull
          git lfs ls-files
          test -d Assets
          test -d Packages
          test -d ProjectSettings
          test -f Packages/manifest.json
          test -f Packages/packages-lock.json
          test -f ProjectSettings/ProjectVersion.txt
          test -f .gitattributes
          echo "Source preflight PASS"

      # Then install/use the project's pinned Unity Editor
      # license + build target modules, run tests, create build.
```

**Workflow này không phải tệp tự động được tạo hay đã chạy:** người học phải thêm dưới `.github/workflows` trong repository thật khi thực hành. Với **monorepo**, điều chỉnh working directory/source paths cho đúng. Nếu code đã dùng embedded packages hoặc manifest version policy đặc biệt, chỉnh preflight theo cấu trúc thật.

### 12.2. Kiểm cả authorization và chi phí lưu trữ

- Runner cần Git LFS client, **quyền truy cập remote**, network và hosting quota/bandwidth.
- Với private LFS endpoint, quyền checkout khác giữa PR từ fork và branch nội bộ; không đưa token/license secrets cho untrusted code/PR.
- `git lfs fsck` kiểm dữ liệu LFS sẵn có; nó không thay smoke tests để phát hiện lỗi GUID/Prefab/Unity import.
- Nếu cần cache `Library` trong CI để nhanh hơn, khóa cache theo **Unity version, package lock, platform, relevant asset inputs**; đây là performance optimization, không phải nguồn sự thật.
- Build outputs nên có **commit ID, Unity version, target, build number** để trace.
- Không commit Unity license credentials, certificates, signing keys, provisioning profiles hay tokens vào Git hoặc LFS; dùng CI secret manager.

## 13. Kiểm lỗi theo tầng thay vì “xóa Library cho nhanh”

| Triệu chứng | Nguyên nhân thường gặp | Kiểm và xử lý |
| --- | --- | --- |
| Clone có ProjectSettings nhưng thiếu Scene. | `.gitignore` sai, đã ignore `Assets`/`*.unity`. | `git check-ignore -v`, sửa rule; add đúng source/meta. |
| Scene hiện Missing Script. | Script `.meta` mất/đổi GUID. | So meta GUID, restore metadata gốc. |
| Texture import khác giữa hai người. | Import settings trong `.meta` chưa tracked. | Kiểm file meta/importer, Unity version. |
| `Library` có hàng nghìn changes dù đã ignore. | File tracked từ trước. | `git ls-files Library`, bỏ tracking với `--cached` sau review. |
| PSD trong Unity thực chất là text pointer. | Clone chưa tải LFS objects. | `git lfs version`, `git lfs pull`, remote auth. |
| `git lfs ls-files` không có model vừa track. | Rule có nhưng file chưa được index qua LFS. | `git check-attr`, add/renormalize scoped. |
| Push bị từ chối vì file quá lớn. | LFS filter chưa dùng hoặc hosting giới hạn. | Kiểm attributes/index, remote quota/bandwidth. |
| File PSD trở thành read-only. | LFS `lockable` và chưa lấy lock. | `git lfs locks`, quyền của owner. |
| Hai artist sửa cùng PSD bị conflict. | Binary không merge. | Exclusive ownership/lock, DCC compare bằng người. |
| Auto merge Scene xong nhưng Prefab mất component. | Conflict logic/metadata dù YAML merge thành công. | Mở Unity Editor, kiểm hierarchy và references. |
| Các file YAML bị đổi toàn dòng giữa OS. | EOL attributes không thống nhất. | `git check-attr eol`, migration có review. |
| Addressables mất group sau clone. | Ignore nhầm source config. | Giữ source Addressables config, chỉ ignore generated outputs. |
| CI không import được FBX nhưng máy dev bình thường. | CI chưa hydrate LFS hoặc thiếu plugin/toolchain. | Tách step LFS và import, xem log riêng. |
| LFS đầy quota và pipeline lỗi. | Binary nhiều phiên bản/CI download quá mức. | Xem hosting quota/traffic, điều chỉnh assets và cache. |
| Repo vẫn lớn sau khi thêm LFS. | Những blob cũ vẫn nằm trong history. | Không tự rewrite, lập kế hoạch migration có phê duyệt. |
| Người dùng vô tình dùng `git clean -fdx`. | Dọn tệp ignored/untracked không kiểm scope. | Khôi phục từ backup/artifact nếu có; tránh lệnh destructive. |
| Mất secret trong Git history. | Quản lý bí mật sai. | Revoke/rotate token, xử lý history incident chuyên biệt; LFS không chữa triệt để. |

**Thứ tự debug:** **Git root và ignore rule → tracked index → asset/meta GUID → attributes/LFS pointer → remote hydration → Unity import → Scene/Prefab → CI build/toolchain**. Không xóa metadata vì một lỗi Git LFS.

## 14. Bài thực hành tổng hợp: Art lớn và một bản clone mới

**Tình huống do bài học đặt ra:** project có `Assets/Art/Boss.fbx` **180 MiB**, `Assets/Art/Boss.psd` **220 MiB**, `Assets/Scenes/BossFight.unity` YAML và `Assets/Prefabs/Boss.prefab`. Một nhánh cũ từng track `Library`.

### 14.1. Yêu cầu người học

1. Đặt Visible Meta Files/Force Text, lưu các setting Unity phù hợp.
2. Viết `.gitignore` để bỏ cache mà **không bỏ** `BossFight.unity` và metadata.
3. Đánh dấu `Boss.fbx` và `Boss.psd` qua LFS; commit hai file `.meta` của chúng ở Git thường.
4. Nếu binary đã tracked thường, đưa **phiên bản hiện tại** sang LFS bằng phạm vi `--renormalize` có review.
5. Bỏ tracking `Library` có kiểm soát, không xóa working files và không tự rewrite history.
6. Clean clone ở máy khác: hydrate LFS, import bằng đúng Unity version, mở BossFight, xác nhận Prefab/material references và package lock.
7. Thử rename Boss.fbx **bên trong Unity**, kiểm GUID meta và filter LFS tại đường dẫn mới.
8. Giả sử hai artist cùng muốn sửa Boss.psd; chọn ownership/lock rõ ràng.
9. Giả định file PSD có **bốn phiên bản khác nhau**, mỗi phiên bản **220 MiB**. Tính tổng kích thước phiên bản gần đúng trước compression/dedup/retention. Giải thích vì sao pointer trong Git **không xóa chi phí LFS object storage**.

### 14.2. Tự đối chiếu

- **1–2:** Assets/Scene/Prefabs và `.meta` là source, Library/Temp/Logs không phải source; Force Text giúp diff YAML.
- **3:** `git lfs ls-files` liệt kê Boss.fbx/Boss.psd, `.meta` vẫn nằm Git thường, không bị ignore.
- **4:** Staged diff/`git lfs ls-files` xác minh filter mới; lưu ý các version cũ vẫn thuộc Git history.
- **5:** Khi đã kiểm chắc cache tracked, `git rm -r --cached -- Library/` cùng commit review; working files vẫn tồn tại.
- **6:** Binary thật được tải, Unity import thành công với đúng GUID/import settings, không Missing Script/Material.
- **7:** Move/rename trong Unity giữ `.meta`; kiểm attributes khi asset đổi đường dẫn và Scene còn link.
- **8:** Một owner sửa hoặc LFS lock nếu hosting cho phép; Git LFS không tự hòa trộn layers.
- **9:** `4 × 220 MiB = 880 MiB` dữ liệu phiên bản nếu đều khác nhau, trước compression/dedup/expiry. Đây là **ví dụ số học**, không phải giá dịch vụ thực.

## 15. Ma trận kiểm thử trước khi bàn giao

| ID | Thử nghiệm | Kỳ vọng |
| --- | --- | --- |
| V01 | Clone sạch từ Git. | Có `Assets`, `Packages`, `ProjectSettings`; không cần Library tracked. |
| V02 | Add một script và một Prefab mới. | `.cs.meta`/`.prefab.meta` đi cùng. |
| V03 | Rename/move model. | GUID giữ nguyên, reference không mất. |
| V04 | Add PSD lớn qua LFS. | Binary thật trong LFS; meta thường trong Git. |
| V05 | CI checkout thiếu LFS. | Gate phát hiện asset pointer/missing object thay vì build xanh giả. |
| V06 | CI checkout đã hydrate LFS. | Unity import model/audio/texture được. |
| V07 | LFS remote trả lỗi auth/quota. | Fail ở bước LFS, log lỗi rõ, không tự bỏ qua. |
| V08 | Hai artist cùng sửa PSD. | Có lock/owner workflow, không auto merge mù quáng. |
| V09 | Hai người cùng sửa Scene YAML. | Merge có review + Scene smoke test. |
| V10 | Bỏ tracking Library đã commit. | File local còn, commit mới bỏ cache khỏi Git. |
| V11 | Đổi Unity Editor/package version. | ProjectVersion/manifest/lock được cập nhật đúng và CI thử lại. |
| V12 | Sửa Addressables source config. | Config được commit, generated content build không lọt vào source. |
| V13 | Binary source đổi folder. | `.gitattributes`/LFS filter vẫn match đúng file. |
| V14 | Build APK/EXE. | Output nằm CI artifacts/release, không commit vào Assets. |
| V15 | Clone trên máy mới khác OS. | Line endings ổn định, script/meta vẫn đúng, không mất refs. |
| V16 | Import Asset Store plugin/license. | Chỉ track asset hợp quyền và có nguồn reproducible. |

### 15.1. Metric phục vụ CI/cộng tác

Đo riêng: **Git checkout time**, **LFS download time**, **Unity import duration**, **compile/test/build duration**, LFS storage/bandwidth và tỷ lệ clean-clone PASS. Không gộp toàn bộ vào một “CI chậm” rồi kết luận Git LFS gây ra; một asset cần thời gian import shader/texture hoặc Unity Editor licensing cũng có thể là bottleneck.

## 16. Bài tập tự kiểm tra (khác với lab tổng hợp)

### Bài 1 — Tệp cần commit

Đội có `Main.unity`, `Main.unity.meta`, `Library/Artifacts/abc`, `Packages/packages-lock.json` và `ProjectSettings/ProjectVersion.txt`. Tệp nào phải giữ trong source repository?

### Bài 2 — Meta và Missing Script

Một script được commit thiếu `.cs.meta`; Unity máy đồng đội tự tạo GUID khác. Giải thích cơ chế lỗi và cách sửa không làm mất tham chiếu Scene.

### Bài 3 — Ignore quá muộn

`.gitignore` đã có `/Library/`, nhưng Git vẫn báo nhiều file Library modified. Vì sao và xử lý thế nào?

### Bài 4 — Force Text và binary

Tại sao Force Text giúp review `Main.unity` nhưng không giúp merge layer PSD hoặc geometry FBX?

### Bài 5 — Meta cho LFS

Nếu `Boss.fbx` nằm trong LFS, `Boss.fbx.meta` cũng bắt buộc phải nằm trong LFS không? Có thể xóa meta không?

### Bài 6 — Tracked binary cũ

Team thêm rule `git lfs track "*.psd"` sau 10 commits PSD. Có làm history nhỏ ngay không? Thao tác nào chuyển revision hiện tại?

### Bài 7 — CI chỉ tải pointer

Một CI dùng `actions/checkout` mặc định (không có `lfs: true`) rồi Unity lỗi import PSD. Tại sao và sửa ở đâu?

### Bài 8 — Lock và quyền chỉnh sửa

A và B cần sửa một PSD không merge được. Hosting hỗ trợ LFS locking. Mô tả quy trình tránh xung đột.

### Bài 9 — Đổi tên model

Bạn đổi `Assets/Art/Boss.fbx` bằng file explorer nhưng không chuyển `.meta`. Dự án có thể hỏng gì? Cách phòng tránh?

### Bài 10 — Dung lượng các phiên bản

Một file art có bốn revision không trùng nhau, mỗi bản 220 MiB. LFS pointer có nghĩa tổng LFS storage chỉ 220 MiB không? Tính gần đúng trước tối ưu storage.

### Tự đối chiếu

1. **Bài 1:** Commit `Main.unity`, `Main.unity.meta`, `packages-lock.json` và `ProjectVersion.txt`; không commit Library.
2. **Bài 2:** Unity reference theo GUID trong meta; restore `.cs.meta` gốc từ Git/backup, kiểm Prefab/Scene references.
3. **Bài 3:** Ignore không tác động file tracked; `git ls-files -- Library/` rồi `git rm -r --cached -- Library/` sau review, commit mới.
4. **Bài 4:** Unity YAML serialized là text mergeable; PSD/FBX vẫn là binary do DCC tạo, không có line-level merge đáng tin.
5. **Bài 5:** Không cần đưa meta vào LFS; nó là text **bắt buộc commit trong Git thường** để giữ GUID/import settings.
6. **Bài 6:** Không. Rules áp cho nội dung re-staged; dùng `git add --renormalize -- Assets/Art/` có kiểm soát. History cũ cần kế hoạch migration riêng.
7. **Bài 7:** `checkout` mặc định không hydrate LFS, Git chỉ có pointer. Bật `lfs: true`, chạy `git lfs pull`/kiểm object trước Unity import.
8. **Bài 8:** Một người lấy `git lfs lock`, sửa, commit/push; khi hoàn tất theo quy trình nhóm mới `unlock`. Không force unlock file của người khác.
9. **Bài 9:** Unity tạo GUID mới, mất references hoặc import settings; move trong Unity Project window hoặc di chuyển cùng meta.
10. **Bài 10:** Có thể khoảng **880 MiB** cho 4 bản × 220 MiB (chưa compression/dedup/retention); pointer không xóa các object gốc.

## 17. Checklist, tài liệu tham khảo và tổng kết

### 17.1. Checklist trước khi merge/release

- [ ] Xác định đúng Unity project root, kể cả trường hợp monorepo.
- [ ] `Assets`, `Packages`, `ProjectSettings`, `.gitignore`, `.gitattributes` được theo dõi.
- [ ] Asset và **`.meta`** đi cùng nhau; GUID không bị thay khi rename/move.
- [ ] Unity sử dụng Visible Meta Files phù hợp Editor và **Force Text** cho serialized asset.
- [ ] `Library`, `Temp`, `Obj`, `Logs`, `UserSettings` và build outputs không còn tracked.
- [ ] `.gitignore` không bỏ nhầm scripts, Scene/Prefab, embedded packages hoặc plugin source.
- [ ] Binary source lớn có LFS rules theo policy, **không** chuyển Library cache sang LFS.
- [ ] `.gitattributes` giữ line endings text; các file LFS được `git lfs ls-files` nhận diện.
- [ ] Các tracked binary cũ được xử lý có review, **không rewrite history** ngoài thẩm quyền.
- [ ] Không đưa token, license secret, signing key hoặc dữ liệu người dùng vào Git/LFS.
- [ ] Đội có owner/locking cho binary khó merge và quy tắc mở Scene/Prefab sau merge.
- [ ] CI clean clone có **LFS hydration + Unity import**, đúng Editor version và package lock.
- [ ] CI log tách checkout/LFS/import/build, artifacts nằm ngoài repository.
- [ ] Có thử clone trên máy khác/OS khác, rename asset, LFS error, conflict và missing metadata.
- [ ] Theo dõi Git/LFS storage, traffic, size source, import/build time và quyền hosting.

### 17.2. Tài liệu chính thức

- [Unity — Version Control settings](https://docs.unity.com/en-us/engine/6000.7/manual/unity-editor/editor-settings-reference/comp-manager-group/class-version-control-settings): Visible Meta Files.
- [Unity — Editor Settings / Asset Serialization](https://docs.unity.com/en-us/engine/6000.6/manual/unity-editor/editor-settings-reference/comp-manager-group/class-editor-manager): Force Text.
- [Unity — Asset metadata](https://docs.unity.com/en-us/engine/6000.7/manual/assets-and-media/import-assets/asset-metadata): GUID, importer settings và move/rename.
- [Unity — Asset Database source vs artifacts](https://docs.unity.com/en-us/engine/6000.6/manual/assets-and-media/asset-database/contents): file nguồn so với cache import.
- [GitHub — Unity.gitignore template](https://github.com/github/gitignore/blob/main/Unity.gitignore): mẫu bắt đầu và ngoại lệ.
- [Git LFS — Usage](https://github.com/git-lfs/git-lfs/blob/main/README.md): pointer, track, upload.
- [Git LFS — Track](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-track.adoc): patterns/`.gitattributes`/lockable.
- [Git LFS — FAQ](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-faq.adoc): renormalize files đã track, tránh sai filter.
- [Git LFS — Migrate](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-migrate.adoc): history migration và rủi ro.
- [GitHub Actions — actions/checkout](https://github.com/actions/checkout/blob/main/action.yml): tùy chọn `lfs: true`.
- [Git — gitignore](https://git-scm.com/docs/gitignore): ignore patterns và index.
- [Git — gitattributes](https://git-scm.com/docs/gitattributes): line ending/filter/merge.

**Ghi nhớ:** **Cache có thể tái tạo thì ignore, source asset cần để build thì track, binary lớn khó merge thì cân nhắc Git LFS và ownership**. Với Unity, **`.meta` quan trọng ngang asset** vì bảo toàn GUID/import settings. Git LFS giúp quản trị binary lớn trong lịch sử hiện tại nhưng không tự xóa history cũ, không tự merge PSD/FBX và không thay kiểm thử trong Unity.

Trong **GAME_UNITY**, quy trình an toàn là **Visible Meta Files + Force Text → .gitignore đúng phạm vi → .gitattributes/LFS phù hợp → commit asset cùng meta → clean clone tải LFS objects → Unity import/build trong CI → kiểm metadata, scene và hiệu năng pipeline**. Nếu một revision có thể tái hiện trên máy lập trình viên và CI runner mà **không phải chép Library từ một máy cụ thể**, nhóm đã xây được nền tảng cộng tác vững chắc.


