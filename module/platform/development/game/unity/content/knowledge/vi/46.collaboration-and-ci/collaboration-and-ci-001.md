# Quản lý mã, scene, prefab và metadata bằng hệ thống phiên bản

> **Chương:** Cộng tác và CI  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Ba người cùng phát triển một game Unity. Người A sửa mã di chuyển, người B thêm một prefab cửa, còn người C trang trí scene `Level01`. Khi ghép nhánh, dự án vẫn compile, nhưng nút tương tác cửa mất liên kết script, một texture hiện màu hồng và prefab được nhân đôi. Kiểm tra Git cho thấy người B chỉ commit `Door.prefab` mà quên `Door.prefab.meta`; người C giải quyết xung đột scene bằng cách lấy nguyên file từ nhánh mình.

Đây là vấn đề **quản lý phiên bản tài sản và tham chiếu trong Unity**, không chỉ chuyện “biết dùng git add/commit”. Unity lưu mã C#, prefab, scene, ScriptableObject, settings và **metadata gắn GUID** thành nhiều file có quan hệ với nhau. Một commit đúng phải bảo vệ **cả nội dung lẫn danh tính asset**.

Bài học dùng **Git** làm ví dụ cụ thể vì phổ biến và dễ tái hiện. Nguyên tắc về GUID, scene, prefab và text/binary serialization cũng áp dụng khi nhóm chọn **Unity Version Control** hoặc hệ quản lý phiên bản khác. Phạm vi tập trung vào **quản lý mã, scene, prefab, metadata và phối hợp thay đổi**; CI trong chương này được giới thiệu như lớp kiểm tra ngăn commit lỗi, chưa xây hệ build/phát hành nhiều nền tảng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **`Assets/*.meta`** giữ GUID ổn định và liên quan đến liên kết script, prefab, material, scene.
2. Phân biệt **asset path**, **GUID**, **fileID**, prefab instance và các tham chiếu serialized.
3. Cấu hình **Visible Meta Files** và **Force Text** khi Unity version/target hỗ trợ.
4. Xác định thư mục/tệp nào nên commit: `Assets`, `Packages`, `ProjectSettings` và các metadata liên quan.
5. Viết `.gitignore` tránh đưa `Library`, `Temp`, `Logs`, build outputs và setting máy cá nhân vào repo.
6. Hiểu khi nào Git text diff đủ dùng, khi nào cần **Git LFS** cho tài sản nhị phân lớn.
7. Thực hành đổi tên/di chuyển asset không làm đứt GUID; phân biệt xóa/khôi phục `.meta` với tạo asset mới.
8. Thiết kế workflow nhánh/PR để hạn chế xung đột giữa **scene, prefab, nested prefab và ScriptableObject**.
9. Nhận biết giới hạn của **UnityYAMLMerge/Smart Merge** và quy trình kiểm tra kết quả sau merge.
10. Sử dụng `git status`, `git diff`, `git ls-files` và công cụ Unity Editor để phát hiện thay đổi ngoài ý muốn.
11. Xây checklist PR và các gate CI đơn giản cho serialized asset, package lock, metadata và smoke test.
12. Tự xử lý các tình huống mất metadata, script `Missing (Mono Script)`, prefab override lệch và merge scene sai.

## 2. Unity quản lý asset và danh tính như thế nào?

### 2.1. Một asset thường đi cùng một file .meta

Khi tạo `Assets/Prefabs/Door.prefab`, Unity thường có:

```text
Assets/
└── Prefabs/
    ├── Door.prefab
    └── Door.prefab.meta
```

Một ví dụ **minh họa rút gọn** của nội dung `Door.prefab.meta`:

```yaml
fileFormatVersion: 2
guid: 1234567890abcdef1234567890abcdef
PrefabImporter:
  externalObjects: {}
  userData:
  assetBundleName:
  assetBundleVariant:
```

**GUID trên chỉ là ví dụ**, không sao chép vào các asset khác. Unity tự tạo GUID. `.meta` còn giữ thông tin importer/config theo asset type: cách import texture, model, audio, default references hoặc các thiết lập khác.

**Một asset và file .meta của nó cần đi cùng nhau trong version control.** Với nhiều asset, Unity có thể tạo lại metadata bị thiếu khi quét lại dự án, nhưng GUID mới có thể khiến tham chiếu từ scene, prefab hoặc ScriptableObject không còn trỏ đúng asset cũ.

### 2.2. GUID khác đường dẫn và fileID

Trong dữ liệu serialized dạng text, một tham chiếu asset có thể trông giống:

```yaml
m_Script: {fileID: 11500000, guid: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa, type: 3}
```

- **GUID** chỉ tới **asset nguồn** được Unity nhận diện qua metadata.
- **fileID** chỉ tới **object/sub-asset cụ thể** bên trong asset được tham chiếu; giá trị tùy loại asset/đối tượng.
- **Path** như `Assets/Scripts/DoorController.cs` giúp người làm việc tìm file, **không phải khóa thay thế GUID** cho mọi tham chiếu serialized.
- Một prefab chứa nhiều GameObjects/Components có các local IDs để mô tả quan hệ nội bộ; prefab instance cũng có ánh xạ và overrides riêng.

Sơ đồ:

```mermaid
flowchart TD
    A["DoorController.cs + DoorController.cs.meta"] --> B["GUID script ổn định"]
    C["Door.prefab YAML"] --> D["m_Script: GUID + fileID"]
    D --> B
    E["Level01.unity YAML"] --> F["Prefab instance + overrides"]
    F --> G["Door.prefab + GUID từ .meta"]
    G --> C
```

Nếu chỉ đổi tên `DoorController.cs` thành `GateController.cs` **nhưng giữ đúng .meta**, GUID script thường không đổi. Khi đó còn phải bảo đảm **tên class MonoBehaviour, tên file và những điều kiện compile phù hợp**, bởi vì giữ GUID không tự sửa mọi lỗi C#.

### 2.3. Vì sao metadata quan trọng hơn nhìn bằng mắt?

Một asset có thể mở được trong Project window nhưng những prefab/scene cũ vẫn giữ tham chiếu tới GUID trước đây. Khi thiếu `.meta`:

- Unity có thể tạo **GUID mới**;
- prefab hiện `Missing (Mono Script)` hoặc mất material/texture;
- prefab variant không còn liên kết đúng base;
- import settings bị mất hoặc đổi, ảnh hưởng chất lượng texture, model rigs, compression;
- scene có các reference unresolved dù file thật vẫn có mặt trên đĩa.

Điều đó giải thích vì sao **repo có đủ `.prefab` và `.cs` nhưng vẫn hỏng** nếu không có metadata đúng từ lịch sử phiên bản.

### 2.4. Thư mục cũng có metadata

Unity có thể tạo `.meta` cho **folder** trong `Assets`. Khi rename/move thư mục, giữ metadata tương ứng để các thông tin asset database và importer ổn định theo workflow của project.

Git không theo dõi **thư mục rỗng** như một đối tượng độc lập. Đừng dựa vào một cây thư mục trống trong Editor làm dấu hiệu cấu trúc repo đã được lưu; nếu cấu trúc đó cần tồn tại, hãy dùng file hợp lệ và metadata đúng thay vì cố tình thêm một file ẩn mà Unity có thể xem như asset không cần thiết.

## 3. Cấu hình Unity để làm việc với version control

### 3.1. Force Text và Visible Meta Files

Trong Unity Editor, mở **Edit → Project Settings → Editor** (hoặc nhóm Settings tương đương của phiên bản đang dùng):

- **Asset Serialization Mode: Force Text**: cố gắng lưu các Unity-serialized assets được hỗ trợ ở dạng YAML/text để dễ diff và merge.
- **Version Control Mode: Visible Meta Files** nếu phiên bản Unity hiển thị tùy chọn này: bảo đảm các `.meta` có thể thấy và được hệ quản lý phiên bản theo dõi. Các Unity version mới có thể không còn cùng UI tùy chọn; kiểm tra hành vi metadata trong dự án.

Lưu ý **Force Text không biến mọi asset thành text**. Ảnh PSD/PNG, FBX, WAV, video, nhiều file plugin và nội dung binary khác vẫn không thể merge như YAML.

### 3.2. Kiểm tra đã áp dụng đúng chưa

1. Tạo một prefab thử có Component, đặt trong `Assets/TestAssets`.
2. Kiểm tra `Test.prefab` và `Test.prefab.meta` đều tồn tại.
3. Mở `Test.prefab` bằng text viewer **chỉ để xem**; phải thấy dữ liệu serialized dạng text nếu loại asset đó hỗ trợ Force Text.
4. Tạo `TestController.cs` và kéo vào một GameObject trong prefab; nhìn reference `m_Script` theo dạng GUID/fileID.
5. Đổi tên script **trong Unity Project window** khi thực hành, xem Git diff có nhận ra rename/metadata đi kèm hay không.
6. Hoàn nguyên bài thử bằng Unity Editor khi không cần, hoặc dùng version control theo quy trình an toàn.

**Không chỉnh GUID trực tiếp trong YAML hay `.meta` để làm các bài thử thông thường.** Chỉnh text bằng tay có thể hữu ích khi forensic/repair có kiểm soát, nhưng không phải workflow mặc định vì dễ tạo GUID trùng hoặc làm sai cấu trúc serialized.

### 3.3. Hạn chế noise do Editor và package version

Hai người dùng Unity version khác nhau có thể khiến một số asset **re-serialize** hoặc importer settings thay đổi. Khi kéo theo hàng nghìn dòng diff mà không có sửa gameplay thực, merge sẽ trở nên khó.

- Thống nhất **Unity Editor version** cho team; pin qua `ProjectSettings/ProjectVersion.txt` và tài liệu onboarding.
- Commit có chủ đích các thay đổi `ProjectSettings` và package.
- Tránh mở project bằng version mới chỉ để “xem thử”, rồi commit toàn bộ file Unity tự cập nhật.
- Khi nâng Unity version, làm **PR nâng cấp riêng**, có kiểm thử và kế hoạch rollback; không gộp vào một feature nhỏ.

## 4. File nào phải được commit, file nào nên bỏ qua?

### 4.1. Bộ lõi tái tạo project

| Đường dẫn | Thường commit? | Lý do |
| --- | --- | --- |
| `Assets/**` | **Có** | Mã, scenes, prefabs, art, ScriptableObjects và metadata. |
| `Assets/**/*.meta` và metadata của thư mục | **Có** | GUID và import settings; không tách khỏi asset. |
| `Packages/manifest.json` | **Có** | Các package dependencies project khai báo. |
| `Packages/packages-lock.json` | **Có**, nếu được Unity Package Manager sinh trong project | Giúp tái tạo version dependency đã resolve. |
| `ProjectSettings/**` | **Có** | Player settings, tags/layers, input, quality, rendering và Unity version. |
| `UserSettings/**` | Thường **không** | Thói quen và layout/editor state của máy cá nhân. |
| `Library/**` | **Không** | Cache/imported data được tạo lại, có thể rất lớn. |
| `Temp/**`, `Obj/**`, `Logs/**` | **Không** | Tệp tạm, output và log theo máy. |
| `Build/**`, `Builds/**` | Thường **không** | Artifact player/installer, quản lý riêng qua CI/release storage. |
| `.vs/**`, file IDE generated | **Không** | Cache và project files có thể được Unity/IDE tái tạo. |
| Test assets, license, README, CI definitions do team viết | **Có**, nếu cần project | Quy ước, xác minh và tự động hóa có chủ đích. |

**Ngoại lệ:** nếu một asset nằm ngoài `Assets` và được build pipeline dùng (ví dụ generated source có chủ đích, external build scripts, package nội bộ), cần quy định rõ tệp đó là **source of truth** hay **generated output**. Không bỏ qua dữ liệu quan trọng chỉ vì tên chứa “Generated”.

### 4.2. Mẫu .gitignore gọn cho Unity

Đặt file `.gitignore` tại **root của repository**. Ví dụ:

```gitignore
# Unity generated caches
[Ll]ibrary/
[Tt]emp/
[Oo]bj/
[Ll]ogs/
[Uu]ser[Ss]ettings/
[Mm]emoryCaptures/
[Rr]ecordings/

# Player/build outputs (the team publishes them elsewhere)
[Bb]uild/
[Bb]uilds/

# IDE and local caches
.vs/
.idea/
.vscode/
*.csproj
*.sln
*.user
*.suo
*.pidb
*.booproj
*.opendb
*.VC.db

# OS/editor scratch
.DS_Store
Thumbs.db
*.tmp

# Example local secrets; commit a non-secret template instead
.env
.env.local
!.env.example
```

Đây là **mẫu khởi đầu**, không phải một .gitignore bắt buộc cho mọi pipeline. Một team có thể chọn commit một số file `.vscode/settings.json` chung hoặc generated solution vì yêu cầu đặc thù; khi đó phải **điều chỉnh rules rõ ràng**. Không thêm pattern `*.meta` hay `Assets/**` vào `.gitignore`.

**Quan trọng:** `.gitignore` không tự làm Git ngừng theo dõi file **đã được commit**. Nếu trước đó `Library` đã bị track, cần xem `git ls-files` và bỏ track bằng quy trình được review, **không xóa bừa thư mục làm việc**. Một lệnh có thể loại path khỏi index nhưng cũng có thể ảnh hưởng lịch sử/commit; nên làm trên nhánh riêng, backup và kiểm tra diff trước khi push.

### 4.3. Có nên commit ProjectSettings/ProjectVersion.txt?

**Có.** Unity version của người tạo/đồng bộ project là một phần của khả năng tái hiện. Tuy nhiên file này không tự cài Editor version lên máy mới. Team nên dùng Unity Hub/CI image đúng Editor version và package dependencies phù hợp.

Tương tự, `Packages/packages-lock.json` chỉ giúp **khóa kết quả resolve dependencies**; nếu project dùng private registry, file Git dependency hoặc local package, vẫn phải bảo đảm runner có **quyền truy cập, credential an toàn và nội dung package phù hợp**. Không commit secret/token trong manifest hoặc CI YAML.

## 5. Tạo repo và kiểm tra một commit Unity đầu tiên

### 5.1. Quy trình Git tối thiểu

Ví dụ thực hiện tại **root project Unity** khi đã thảo luận cấu trúc repo:

```bash
git init
git status --short
git add .gitignore Assets Packages ProjectSettings
git status --short
git diff --cached --stat
git diff --cached --check
git commit -m "Initialize Unity project with assets and metadata"
```

Giải thích:

- `git init` tạo repo Git; nếu project đã có repo, **không** chạy lại chỉ để thử.
- `git add` thêm nội dung dự kiến vào staging; **kiểm tra lại** trước commit.
- `git diff --cached --stat` cho thấy số lượng file và quy mô thay đổi.
- `git diff --cached --check` tìm whitespace errors trong staged diff.
- `git commit` lưu một snapshot có thể review.

Nếu `.gitignore` chưa tồn tại, tạo theo quy ước trước khi add. Các lệnh trên là **hướng dẫn cho người học**, không phải lệnh đã được thực thi trong phiên tạo bài này.

### 5.2. Sau khi commit, kiểm tra tracked files

```bash
git status --short
git ls-files "Assets/*.meta"
git ls-files "Assets/**/*.meta"
git ls-files "Packages/*"
git ls-files "ProjectSettings/*"
```

Pattern Git pathspec và cách shell diễn giải glob có thể khác giữa Bash/PowerShell. Đây là cách **kiểm tra danh sách tracked files**, không phải bằng chứng đầy đủ rằng mọi asset đều có metadata; nên đối chiếu cả asset dưới các thư mục con.

Một bài kiểm tra quan trọng là **fresh clone**:

1. Clone repo vào thư mục mới, không copy `Library` từ máy cũ.
2. Mở bằng **đúng Unity version** và cho Unity import lại.
3. Chạy scene chính: script references, prefab overrides, materials, Animation Controllers còn đầy đủ?
4. Xác minh build/smoke test, không chỉ nhìn có đủ filename trong Project window.
5. Nếu Unity import tự tạo hàng loạt `.meta` không được track, có thể project đã thiếu metadata hoặc script build tạo asset ngoài kế hoạch.

### 5.3. Cam kết Git không đồng nghĩa project đã chạy đúng

Git xác minh **lịch sử file**; nó không biết một `MonoBehaviour` đang gắn thiếu script, một Prefab Variant bị mất base hoặc một scene sẽ crash trên Android. Vì vậy cần cả:

- xem diff có **đúng file**;
- kiểm tra **tham chiếu và import** trong Unity;
- chạy các scene/test quan trọng;
- dùng CI như **lớp bảo vệ** khi có thể.

## 6. Vòng đời .meta: đổi tên, di chuyển, xóa và khôi phục

### 6.1. Đổi tên hoặc di chuyển asset

Ưu tiên rename/move asset trong **Unity Project window** để Unity cùng quản lý nội dung và `.meta`. Ví dụ chuyển `Assets/Prefabs/Door.prefab` thành `Assets/Gameplay/Interactables/Door.prefab`:

1. Đảm bảo chưa có task/CI đang sửa asset cùng lúc.
2. Di chuyển trong Unity hoặc bằng **AssetDatabase.MoveAsset** trong một Editor tool có kiểm tra.
3. Kiểm tra Git diff: asset và `Door.prefab.meta` đi cùng vị trí mới.
4. Mở scene có sử dụng Door, xác minh prefab connection/overrides đúng.
5. Chạy Play Mode hoặc test tối thiểu, rồi commit **cùng một thay đổi logic**.

Nếu di chuyển bằng file explorer khi Editor đóng, hãy di chuyển **cả asset và .meta**. Di chuyển file mà quên meta thường khiến Unity sinh metadata mới khi mở lại.

### 6.2. Khôi phục sau khi lỡ xóa .meta

Giả sử `Assets/Scripts/DoorController.cs` còn nhưng `DoorController.cs.meta` bị xóa, scene báo `Missing (Mono Script)`.

**Không sửa ngay bằng cách xóa và gắn lại component trên mọi prefab.** Hãy tìm bản `.meta` đúng trong Git history:

```bash
git log --oneline -- Assets/Scripts/DoorController.cs.meta
git show HEAD:Assets/Scripts/DoorController.cs.meta
```

Nếu bản metadata đúng vẫn ở HEAD và bạn đã xác nhận file cần khôi phục, dùng workflow restore được team chấp thuận (ví dụ `git restore` cho **đúng path**, có thể ghi đè chỉnh sửa local ở path đó) rồi để Unity reimport. **Kiểm tra `git status` trước khi restore**, vì thay đổi chưa commit ở metadata có thể là công việc hợp lệ của người khác.

Nếu file đã bị đổi tên trong lịch sử, dùng `git log --follow` trên path phù hợp hoặc tìm commit trước rename, không ngẫu nhiên lấy `.meta` từ một asset khác.

### 6.3. Nếu asset thực sự được thay thế

Có trường hợp cần **tạo một asset mới** với GUID mới (ví dụ bỏ prefab cũ, thay bằng hệ prefab mới). Khi đó:

- Đặt kế hoạch di trú các references từ asset cũ sang asset mới;
- sửa scene/prefab/ScriptableObject refs trong Unity Editor;
- giữ commit chuyển đổi đủ rõ để review;
- xóa asset cũ và meta **sau khi** mọi references đã được kiểm tra;
- không tái sử dụng GUID cũ một cách tùy tiện cho asset hoàn toàn khác.

Không xem “giữ GUID” là mục tiêu tuyệt đối: giữ GUID **khi vẫn là cùng danh tính asset**, còn migration thay asset phải được quản lý có chủ đích.

### 6.4. GUID trùng là tình huống phải dừng

Nếu hai `.meta` của **hai asset khác nhau** có cùng GUID, asset database có thể sửa metadata, báo warning hoặc làm tham chiếu trỏ nhầm. **Không tự chọn một GUID mới rồi commit ngay**; phải xác định asset nào cần giữ danh tính lịch sử, asset nào là bản copy mới, ai đang tham chiếu asset đó, rồi di trú có kiểm soát.

Phòng ngừa:

- Khi muốn **clone prefab thành asset mới**, dùng Duplicate/Create trong Unity để nhận GUID mới.
- Không copy nguyên cặp `asset + .meta` rồi thay nội dung để làm một asset khác.
- Không cherry-pick chỉ `.prefab` mà bỏ `.prefab.meta`.
- Với cùng một asset được sửa ở hai nhánh, **giữ cùng GUID**; quyết định merge nội dung, không coi xung đột là lý do tạo GUID mới.

## 7. Hiểu diff của scene, prefab và ScriptableObject

### 7.1. YAML serialization không phải file văn xuôi

Một đoạn Unity YAML có thể có dạng:

```yaml
--- !u!1 &200000
GameObject:
  m_Name: DoorRoot
  m_IsActive: 1
--- !u!4 &200001
Transform:
  m_GameObject: {fileID: 200000}
  m_LocalPosition: {x: 0, y: 1, z: 0}
```

Đây là **minh họa rút gọn**, không phải một prefab Unity hợp lệ có thể dán làm file mới. Thực tế các object IDs, thứ tự serialization, các key về prefab instances/overrides và mã class tag phong phú hơn.

Khi Git cho thấy một block lớn bị thay đổi, **đừng vội kết luận toàn bộ object đã bị sửa về mặt gameplay**. Unity có thể re-serialize, đổi thứ tự object hoặc cập nhật importer. Nhưng cũng **đừng xem mọi đổi lớn là noise**: một thay đổi `m_Script` GUID hay `m_SourcePrefab` có thể phá toàn bộ reference.

### 7.2. Các cấu trúc cần đọc khi review

| Loại thay đổi | Ý nghĩa tiềm năng | Việc cần kiểm tra |
| --- | --- | --- |
| `m_Name` hoặc `m_IsActive` | Đổi tên/bật tắt object. | Có ảnh hưởng gameplay và tìm object bằng tên không? |
| `m_LocalPosition/Rotation/Scale` | Di chuyển/scale Transform. | Vật có lệch camera, collision, UI safe area không? |
| `m_Script: guid` | Đổi Component script. | Script đúng, field serialize còn tương thích? |
| `m_SourcePrefab` / prefab refs | Base prefab/nested prefab liên kết. | Prefab Variant/override còn hoạt động? |
| `m_AddedComponents` / modifications | Override trên prefab instance. | Override là chủ ý hay vô tình? |
| `m_EditorClassIdentifier` / serialized fields | Thay đổi dữ liệu/script serializer. | Data migration và prefab values còn đúng? |
| Texture/Model importer metadata | Compression, rigs, normals, platform overrides. | Có thay đổi kích thước/chất lượng/runtime không? |

Scene và prefab thường chứa rất nhiều **tham chiếu cùng GUID/fileID**, không chỉ các transform. Hai nhánh sửa **hai component khác nhau** trên cùng một prefab đôi khi có thể merge, nhưng vẫn phải kiểm tra output trong Editor.

### 7.3. Prefab/Variant nên dùng để giảm vùng xung đột

Một game có scene `Level01` với 300 đèn, 50 enemy và UI. Nếu mỗi thay đổi cân bằng enemy đều chỉnh trực tiếp trên scene, hầu như mọi feature sẽ đụng cùng `Level01.unity`.

Một cấu trúc tốt hơn:

- **EnemyBase.prefab** giữ logic/mẫu chung;
- **EnemyFast.prefab Variant** giữ tốc độ/visual khác;
- **GameBalance.asset** hoặc ScriptableObject giữ dữ liệu điều chỉnh;
- scene chỉ có **instances** và những override thực sự cần theo vị trí;
- hệ thống spawn cấu hình từ data để tránh sửa hàng trăm objects trong scene.

**Đừng lạm dụng prefab variants sâu quá mức**: một override không rõ nguồn cũng có thể khó review. Mục tiêu là chia ownership hợp lý, không tạo cây asset khó truy vết.

### 7.4. Script serialization và đổi tên field

Khi rename field C#:

```csharp
using UnityEngine;
using UnityEngine.Serialization;

public sealed class DoorController : MonoBehaviour
{
    [FormerlySerializedAs("openSpeed")]
    [SerializeField] private float animationSpeed = 2f;
}
```

`[FormerlySerializedAs]` giúp Unity **đọc dữ liệu serialized cũ** cho một field được đổi tên, khi dùng đúng trong phạm vi API hỗ trợ. Nó **không** tự khôi phục GUID script đã mất, không cứu mọi kiểu đổi dữ liệu phức tạp và không bảo đảm thay đổi class/assembly bất kỳ giữ tham chiếu.

Đổi field nên làm trong **commit rõ ràng**, kiểm tra prefab/scene/ScriptableObject values sau reserialization và cân nhắc migration tool nếu dữ liệu đổi cấu trúc.

## 8. Git LFS cho tài sản nhị phân lớn

### 8.1. Khi nào Git text diff không đủ?

Hình `.psd`, model `.fbx`, audio `.wav`, video và nhiều art sources không thể merge ở mức dòng YAML. Git lưu mỗi phiên bản binary làm repo tăng nhanh; **Git LFS** lưu pointer trong Git và tải nội dung lớn qua storage LFS.

Ví dụ cấu hình `.gitattributes` tại repo root:

```gitattributes
# Unity serialized text (verify your project's actual formats)
*.unity text eol=lf
*.prefab text eol=lf
*.mat text eol=lf
*.controller text eol=lf
*.anim text eol=lf
*.asset text eol=lf
*.meta text eol=lf

# Large/binary authoring assets chosen by the team
*.psd filter=lfs diff=lfs merge=lfs -text
*.fbx filter=lfs diff=lfs merge=lfs -text
*.wav filter=lfs diff=lfs merge=lfs -text
*.mp4 filter=lfs diff=lfs merge=lfs -text
```

**Không phải mọi file `.asset` đều chắc chắn phù hợp quy tắc text trên:** một số dữ liệu được tool/importer lưu dạng binary. Trước khi áp đặt glob toàn repo, kiểm tra file types, serialization settings và định dạng thật của asset. Tương tự, không tự động đưa mọi PNG nhỏ vào LFS chỉ vì nó là ảnh; cân nhắc kích thước, tần suất thay đổi, hosting/storage quotas và chính sách team.

Lệnh minh họa cho người học:

```bash
git lfs install
git lfs track "*.psd"
git lfs track "*.fbx"
git add .gitattributes
git status --short
```

Nếu nhóm tự sửa `.gitattributes`, `git lfs track` có thể thêm quy tắc mới; hãy review file sau khi chạy. **Git LFS không bảo đảm asset bị lock**, không tự merge hình ảnh và không thay thế policy sở hữu file.

### 8.2. LFS vẫn cần .meta đi cùng

`Character.fbx` có thể được lưu trong LFS, nhưng `Character.fbx.meta` vẫn cần **theo dõi bằng Git** để giữ GUID/import rig. Repo thiếu `.meta` vẫn có nguy cơ đứt tham chiếu dù LFS tải đúng model binary.

Ngược lại, nếu máy mới chỉ có **LFS pointer file** thay vì nội dung FBX thật, Unity importer có thể báo lỗi. CI/fresh clone phải có Git LFS được cài và **fetch/pull đúng objects**, phù hợp với authentication và storage quota.

### 8.3. Lock để giảm conflict binary

Với một scene binary đặc biệt hoặc art source có nhiều người cùng chỉnh, team có thể dùng **file locking workflow** (Git LFS locks khi đã cấu hình, Unity Version Control locks hoặc quy ước ownership).

- Lock giúp báo rõ **ai đang sửa**; không tự giải quyết việc không ai chịu review.
- Không nên lock vô tội vạ mọi script/prefab text có thể merge.
- Trong tình huống người giữ lock đi nghỉ, phải có quy trình chuyển quyền/giải phóng lock hợp lệ, không sửa trực tiếp ở repo của người khác.
- Với scene lớn có conflict thường xuyên, **chia scene/subscene/prefab/data** thường bền vững hơn chỉ tăng lock.

## 9. Phối hợp nhánh, PR và ownership asset

### 9.1. Workflow mẫu

```mermaid
flowchart LR
    A["main: build/test xanh"] --> B["feature/door-interaction"]
    B --> C["Sửa code + prefab + .meta có chủ đích"]
    C --> D["Local test + Git diff review"]
    D --> E["Pull Request"]
    E --> F["CI checks + reviewer mở scene/prefab"]
    F --> G{"Pass và không conflict?"}
    G -- "Có" --> H["Merge vào main"]
    G -- "Không" --> I["Resolve trên branch + kiểm tra lại"]
    I --> D
```

Ví dụ nhánh: `feature/door-interaction` hoặc `fix/door-script-reference`. Team có thể dùng Git Flow, trunk-based hoặc một mô hình khác; không cần ép quy trình nhiều nhánh nếu nhóm chỉ có hai người. Điều quan trọng là **không commit trực tiếp file hỏng vào nhánh phát hành mà chưa xác minh**.

### 9.2. Quy ước PR riêng cho Unity

Một PR nên ghi:

- Unity Editor version và package changes;
- feature/bugfix và scene để người review mở;
- danh sách assets **thêm, đổi, xóa, rename** cùng `.meta`;
- prefab/scene nào có xung đột với nhánh khác;
- có chỉnh `ProjectSettings`, input, tags/layers, build profile không;
- ảnh trước/sau hoặc video ngắn **khi thay đổi visual cần review**;
- test đã chạy: Play Mode, Edit Mode, headless import, build target;
- có ảnh hưởng Addressables/asset GUID migration hay không.

PR chỉ có “Fix stuff” với 200 file thay đổi không giúp người khác quyết định phần nào đáng tin, phần nào là **reimport noise**.

### 9.3. Quy tắc ownership khi hai người sửa cùng scene

- Thảo luận trước những object/phân đoạn lớn của scene sẽ được chỉnh.
- Tách nội dung có thể độc lập thành prefabs, ScriptableObjects, additive scenes nếu phù hợp gameplay.
- Không đặt mọi designer cùng vào `Level01.unity` giờ cao điểm nếu có thể chia việc.
- Nếu không thể chia, thống nhất **cửa sổ chỉnh sửa/lock** hoặc thứ tự merge.
- Sau mỗi merge scene lớn, reviewer phải **mở scene bằng đúng Unity version**, không chỉ kiểm tra `git merge` exit code.
- Prefab overrides cũng cần review: một người có thể “Apply All” vô ý và đưa override scene thành mặc định toàn project.

### 9.4. Commit nhỏ nhưng giữ đầy đủ tính nhất quán

Một commit “Đổi Door prefab” thường nên chứa:

```text
Assets/Prefabs/Door.prefab
Assets/Prefabs/Door.prefab.meta        # nếu thêm/move/đổi importer
Assets/Scripts/DoorController.cs
Assets/Scripts/DoorController.cs.meta  # nếu là script mới/move
Assets/Scenes/TestDoor.unity           # nếu kiểm thử scene cũng có thay đổi chủ đích
```

File `.meta` **không nhất thiết phải có diff trong mọi commit sửa nội dung asset**; GUID thường giữ nguyên khi asset được chỉnh. Quy tắc đúng là **metadata phải đang được track** và khi asset mới/rename/move thì cặp file đi cùng nhau, không phải cố thay đổi `.meta` vô ích để “cho đủ”.

## 10. Merge scene/prefab và UnityYAMLMerge

### 10.1. Vì sao Git line merge có thể nguy hiểm?

Git biết gộp các dòng text. Nó không tự hiểu toàn bộ quy tắc cấu trúc Scene/Preset/Prefab của Unity: hai nhánh có thể cùng thêm object IDs, thay nested prefab modifications hoặc thay data một cách **hợp lệ về text nhưng sai ý nghĩa**.

Ví dụ hai người cùng sửa `Door.prefab`:

- A thêm `AudioSource` và gắn `DoorClick.wav`;
- B đổi `DoorController` và serialized field `animationSpeed`.

Có thể merge được nếu modifications độc lập. Nhưng nếu một người **xóa DoorRoot** và người kia **thêm child vào DoorRoot**, kết quả line merge có thể tạo orphan references hoặc prefab bị mất object.

### 10.2. UnityYAMLMerge / Smart Merge dùng để làm gì?

Unity phát hành công cụ **UnityYAMLMerge** ở nhiều bản Editor desktop, cho phép thử merge cấu trúc YAML Unity trong một số trường hợp scene/prefab thay đổi. Tên, vị trí binary và cách tích hợp có thể khác theo OS/Unity version.

**UnityYAMLMerge không bảo đảm mọi conflict được giải tự động.** Không dùng nó thay review, không ép “chấp nhận hết output vì tool báo success”.

Workflow an toàn:

1. Xác định **Unity version đang dùng** và vị trí UnityYAMLMerge đi cùng version đó.
2. Cấu hình Git merge/mergetool theo **hướng dẫn của version được cài**; test với một prefab nhỏ trước.
3. Khi có conflict, kiểm tra branch common base, ours, theirs và semantics của mỗi chỉnh sửa.
4. Chạy tool nếu trường hợp được hỗ trợ, lưu/chấp nhận result sau khi inspect diff.
5. Mở project bằng Unity, xem Console import errors và serialized reference warnings.
6. Mở từng scene/prefab bị conflict; kiểm tra component IDs, overrides, references, hierarchy.
7. Chạy smoke test liên quan rồi mới đánh dấu conflict đã resolve.

### 10.3. Cấu hình mergetool: minh họa, không phải đường dẫn phổ quát

Để liên hệ Git với UnityYAMLMerge, một workflow dùng `git mergetool` có thể có các biến:

```text
BASE   = bản tổ tiên chung của hai nhánh
LOCAL  = phiên bản trên nhánh đang checkout
REMOTE = phiên bản từ nhánh đang merge vào
MERGED = đường dẫn file kết quả cuối
```

UnityYAMLMerge hỗ trợ một lệnh merge với các đầu vào phù hợp với **tool version**; các ví dụ Git thường ánh xạ **base / theirs / mine / merged**. Thứ tự và flags phải theo tài liệu/`--help` của chính binary đang dùng, không đoán dựa trên tên biến.

Ví dụ lệnh **minh họa cấu hình**, không chạy nguyên văn vì `<unity-install>` là placeholder:

```text
<Unity-install>/Editor/Data/Tools/UnityYAMLMerge merge -p BASE REMOTE LOCAL MERGED
```

Trên Windows, binary có thể là `UnityYAMLMerge.exe` dưới thư mục cài Editor; trên macOS, đường dẫn khác. Khi tích hợp Git, xử lý **đường dẫn có dấu cách/Unicode**, kết quả exit code và fallback đúng cách. Không trỏ Git đến một UnityYAMLMerge của version khác dự án nếu có lựa chọn tương ứng.

### 10.4. Không commit conflict markers

Một file Unity YAML bị merge thủ công sai có thể còn:

```text
<<<<<<< HEAD
m_Name: DoorOpen
=======
m_Name: DoorClosed
>>>>>>> feature/door
```

Đó là **dấu conflict Git**, không phải cú pháp Unity YAML hợp lệ. Đừng commit file với markers. Dù đã xóa markers, vẫn phải kiểm tra prefab/scene trong Unity vì file có thể **parse được nhưng tham chiếu sai**.

Dùng:

```bash
git status --short
git diff --check
git diff --name-only --diff-filter=U
```

Các lệnh này giúp phát hiện file conflict/whitespace đang tồn tại; **không đủ** để chứng minh serialized IDs/reference của Unity còn đúng.

## 11. Một ca merge cụ thể: prefab cửa và scene

### 11.1. Bối cảnh bài thực hành

- Nhánh `main` có `Door.prefab` với `DoorController.cs` và `Level01.unity`.
- Nhánh `feature/sfx` thêm `AudioSource` vào Door prefab, có `DoorClick.wav` mới.
- Nhánh `feature/animation` thay `animationSpeed` và thêm Animator.
- Cả hai nhánh đều thay `Door.prefab`; người C sửa `Level01.unity` để đặt thêm một instance.

Mục tiêu sau merge:

1. Door prefab có **AudioSource và Animator** hợp lệ.
2. `DoorController` giữ đúng reference và `animationSpeed` mới.
3. `DoorClick.wav.meta` được track, GUID của audio reference đúng.
4. Scene có đúng số instance, không mất overrides cũ hoặc nhân đôi.
5. Mỗi prefab instance hoạt động khi load từ fresh clone.

### 11.2. Kế hoạch giải quyết

1. Trên nhánh feature đang mở, commit/stash công việc hiện tại **được biết rõ** trước khi merge; không bỏ thay đổi local không kiểm tra.
2. Merge branch còn lại theo policy nhóm. Nếu `Door.prefab` conflict, đừng bấm “Accept Current” chỉ vì nhanh.
3. Đối chiếu **cả hai bản**: A thêm component/audio, B đổi field/Animator; ghi danh sách object IDs/refs cần bảo toàn.
4. Nếu UnityYAMLMerge có thể xử lý, dùng trên một bản copy/working tree có lịch sử restore được và inspect kết quả.
5. Mở `Door.prefab` trong Prefab Mode, xác nhận component và refs.
6. Mở `Level01.unity`, kiểm tra số instance, overrides/Animator, xem Console.
7. Chạy Play Mode/automated test cho thao tác cửa.
8. Dùng `git status --short`, `git diff --cached` và kiểm tra meta mới/asset bị xóa ngoài ý muốn.
9. Chỉ commit merge khi **Git conflict sạch và Unity semantics đúng**.

### 11.3. Hai hướng giải conflict cần tránh

**“Lấy nguyên file nhánh mình”** làm mất feature từ nhánh kia. Với prefab lớn, bạn có thể tưởng không có conflict vì Unity vẫn mở prefab, nhưng AudioSource hoặc Animator của đồng đội đã biến mất.

**“Ghép text bằng copy/paste block bất kỳ”** có thể tạo fileIDs trùng hoặc references trỏ tới component không còn. Khi sửa thủ công bất khả kháng, phải hiểu object ids/relations và xác minh bằng Unity Editor + test.

### 11.4. Nếu thay đổi không thể merge an toàn?

Một phương án hợp lệ là **quay về bản ổn định**, rồi reapply có chủ đích các thay đổi cần thiết trong Unity Editor dựa trên checklist của cả hai nhánh. Tốn thêm thời gian nhưng an toàn hơn commit một prefab corrupt.

Đừng giải quyết bằng xóa toàn bộ `.meta` để Unity tạo lại. Điều đó phá identity và gây cascade changes ở scene/prefab khác.

## 12. Kiểm tra bằng công cụ Unity Editor — Audit Selected Assets

Ví dụ **Editor-only** sau giúp kiểm tra metadata và một số dependency **đã được AssetDatabase nhận diện** của asset đang chọn. Nó **không** thay thế quét mọi GUID/serialized YAML bị thiếu hoặc phát hiện mọi duplicate GUID. File gợi ý trong project thực hành: `Assets/Editor/SelectedAssetMetaAudit.cs`.

```csharp
#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEngine;

public static class SelectedAssetMetaAudit
{
    [MenuItem("Tools/GAME_UNITY/Audit Selected Asset Metadata")]
    private static void AuditSelected()
    {
        string[] guids = Selection.assetGUIDs;

        if (guids == null || guids.Length == 0)
        {
            Debug.LogWarning("Chọn asset trong Project window.");
            return;
        }

        string projectRoot = Path.GetFullPath(
            Path.Combine(Application.dataPath, "..")
        );

        int inspected = 0;
        int errors = 0;

        foreach (string guid in guids)
        {
            string assetPath =
                AssetDatabase.GUIDToAssetPath(guid);

            // Package cache/engine built-ins không phải
            // tài sản nằm dưới Assets/ của repository này.
            if (string.IsNullOrEmpty(assetPath) ||
                !assetPath.StartsWith(
                    "Assets/", StringComparison.Ordinal))
                continue;

            inspected++;

            string absolutePath = Path.Combine(
                projectRoot,
                assetPath.Replace(
                    '/', Path.DirectorySeparatorChar)
            );

            bool exists = File.Exists(absolutePath) ||
                Directory.Exists(absolutePath);

            if (!exists)
            {
                errors++;
                Debug.LogError(
                    "Asset không tồn tại trên đĩa: " + assetPath
                );
                continue;
            }

            if (!File.Exists(absolutePath + ".meta"))
            {
                errors++;
                Debug.LogError(
                    "Thiếu metadata: " + assetPath + ".meta"
                );
            }

            // Không quét dependencies cho cả folder lớn:
            // với asset được chọn, GetDependencies chỉ
            // thấy references mà AssetDatabase resolve được.
            if (Directory.Exists(absolutePath))
                continue;

            foreach (string dependency in
                AssetDatabase.GetDependencies(
                    assetPath, true))
            {
                if (!dependency.StartsWith(
                    "Assets/", StringComparison.Ordinal))
                    continue;

                string dependencyGuid =
                    AssetDatabase.AssetPathToGUID(dependency);

                if (string.IsNullOrEmpty(dependencyGuid))
                {
                    errors++;
                    Debug.LogError(
                        "Dependency chưa resolve GUID: " +
                        dependency + " <- " + assetPath
                    );
                }
            }
        }

        Debug.Log(
            "[GAME_UNITY metadata audit] inspected=" +
            inspected + "; errors=" + errors +
            ". Cần kiểm tra thêm broken refs trong scene/prefab."
        );
    }
}
#endif
```

### 12.1. Cách dùng

1. Lưu script trong thư mục `Editor` hoặc assembly definition có platform **Editor-only**; không đưa `UnityEditor` vào runtime player assemblies.
2. Để Unity compile/import asset database, chọn một prefab/scene/texture trong **Project window**.
3. Chạy menu `Tools → GAME_UNITY → Audit Selected Asset Metadata`.
4. Xem Console: asset có file tồn tại, có `.meta` hay không và dependency nào được AssetDatabase resolve không đúng.
5. Thử trên **prefab lớn** và nhỏ, nhưng không chạy audit cả thư mục art chứa hàng chục nghìn file trong lúc đang benchmark Editor.
6. Ghi nhận kết quả trong PR khi asset có nguy cơ mất references.

**Giới hạn quan trọng:**

- Nếu `.meta` mất rồi Unity **đã tái tạo một file mới**, script có thể thấy file hiện hữu và trả 0 errors, nhưng **GUID cũ vẫn mất**.
- `AssetDatabase.GetDependencies` chỉ trả về dependencies đã được hệ thống nhận diện; **missing references bị rớt khỏi graph** có thể không hiện trong danh sách.
- Không chứng minh script Component không bị `Missing (Mono Script)`, prefab variant không mất base hoặc scene không corrupt.
- Không quét toàn bộ project và không xác minh Git **đã track** metadata; việc đó cần `git ls-files`/CI.
- Không tự sửa `.meta` hoặc GUID, vì tự động “chữa” sai có thể làm hỏng nhiều assets hơn.

Công cụ này nhằm minh họa **hợp đồng asset path → .meta → resolved GUID**, không phải một validator dự án hoàn chỉnh.

### 12.2. Kiểm tra sâu hơn bằng Unity Editor/test

Sau khi merge:

- Mở từng scene bị sửa và xem Console cho missing scripts/missing assets.
- Kiểm tra `PrefabUtility`, Prefab Mode và những instances quan trọng; đối chiếu overrides.
- Chạy Edit Mode tests cho serialized data/ScriptableObject và Play Mode tests cho tương tác thật.
- Với project có nhiều references, xây validator riêng dùng SerializedObject/SerializedProperty và AssetDatabase theo đúng schema của project; tránh dựa hoàn toàn vào grep GUID.
- Với Addressables, chạy kiểm tra labels/group/build artifacts theo pipeline của project.

Một automated check có thể **pass import nhưng vẫn có lỗi logic**, vì Unity chỉ biết file parse được, không biết cửa phải mở khi người chơi bấm E.

## 13. CI và kiểm tra PR: lớp bảo vệ, không phải phép màu

### 13.1. Pipeline tối thiểu hợp lý

```mermaid
flowchart TD
    A["PR: Git checkout + LFS pull"] --> B["Xác minh Unity Editor version + packages"]
    B --> C["Static checks: meta pairs / conflict markers / diff hygiene"]
    C --> D["Unity batchmode import + compile"]
    D --> E["Edit Mode tests"]
    E --> F["Play Mode tests nếu CI hỗ trợ"]
    F --> G["Build smoke target quan trọng"]
    G --> H["Review scene/prefab visuals và merge approval"]
```

Các bước yêu cầu runner có **Unity Editor, license/entitlement hợp lệ, platform modules, toolchain và credentials ở secret store**. Không đưa token của Unity license, registry, cloud build hay private repo vào `Assets` hoặc source control.

Đây là thiết kế kiểm thử, không phải toàn bộ file workflow GitHub Actions/GitLab/Unity DevOps CI. CI target nên phù hợp project: không ép chạy Play Mode GUI trên headless Linux runner nếu test cần graphics/audio mà không có môi trường giả lập.

### 13.2. Gate kiểm tra repo đơn giản

Ở một runner Bash hoặc terminal Git, có thể bắt đầu bằng:

```bash
git status --short
git diff --check
git ls-files "Assets/**/*.meta"
git ls-files "Packages/manifest.json" "Packages/packages-lock.json"
git ls-files "ProjectSettings/ProjectVersion.txt"
```

**Đừng hiểu các lệnh trên là một CI test tự động fail khi file thiếu:** `git ls-files` chỉ liệt kê các file match. CI thực tế phải **so sánh danh sách assets với meta pairs, kiểm tra exit codes và đánh dấu failure** đúng logic của pipeline.

Cũng đừng kiểm tra conflict marker bằng grep đơn giản trên **mọi binary** vì sẽ đọc cả file không phải text. Với YAML Unity text, có thể tìm các chuỗi `<<<<<<<`/`=======`/`>>>>>>>` trong các tệp bị thay, nhưng phải biết context để tránh false positive. Kiểm tra kết quả merge bằng Editor vẫn là bước quan trọng.

### 13.3. Kiểm tra meta pairs và GUID trong CI

Một script CI nâng cao nên:

1. Liệt kê các assets thuộc `Assets` cần track; phân biệt folder, file, file không do Unity quản lý nếu có.
2. Kiểm tra mỗi asset/folder phù hợp có `.meta`, và asset mới trong commit có meta đi kèm.
3. Parse các dòng `guid:` trong `.meta`, phát hiện **GUID rỗng, sai format, bị trùng** theo quy tắc Unity.
4. So `git ls-files` để không nhầm file tồn tại local nhưng chưa commit.
5. Phát hiện thao tác rename “mất meta” thay vì move metadata cũ.
6. Trả mã lỗi khác 0 khi có vấn đề và báo **đường dẫn cụ thể**.
7. **Không tự regenerate GUID** hoặc xóa file để “pass CI”.
8. Kết hợp Unity import/smoke tests để phát hiện broken references sau khi asset database resolve.

Có thể triển khai bằng script có kiểm thử riêng hoặc Editor utility trong project; quy định chính xác asset types/đường dẫn **được miễn** check trước khi áp dụng.

### 13.4. Vì sao lock file và clean import quan trọng?

Một runner checkout branch mới có `Packages/manifest.json` nhưng thiếu/khác `packages-lock.json` có thể resolve package khác version, dẫn đến reimport/serialization hoặc compile khác máy người viết. Nếu một package/private registry không truy cập được, CI phải **fail có thông tin** thay vì dùng cache cũ không rõ nguồn.

Tương tự, nếu build chỉ thành công khi runner có `Library` từ một phiên trước, phải phân biệt **cache optimization** với **dependency bắt buộc**. Một **clean import có thể tái tạo** là tiêu chí quan trọng để repo không phụ thuộc vào trạng thái riêng của máy phát triển.

### 13.5. Điều CI không thay được

- Review prefab/scene từ góc nhìn thiết kế và gameplay.
- Kiểm tra màu sắc, animation, âm thanh và UI trong bối cảnh thật.
- Test asset importer trên các platform/graphics APIs đặc thù.
- Phân tích hiệu năng trên điện thoại/console/XR đích.
- Đánh giá workflow giữa designer và programmer có quá nhiều conflict hay không.

CI chỉ giảm xác suất đưa lỗi phổ biến vào main. Một pipeline xanh không có nghĩa **mọi asset reference và mọi game scenario đều đúng**.

## 14. Tình huống lỗi và quy trình phục hồi

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Prefab hiện `Missing (Mono Script)` sau pull | Mất/đổi GUID của script meta, assembly hoặc class compile lỗi. | So `.cs.meta` trong Git history, compile errors, assembly/class. |
| Scene mất material sau merge | Texture/material meta bị đổi, reference GUID thiếu hoặc asset bị loại. | Khôi phục meta đúng, kiểm tra material references và import. |
| Assets mới có local nhưng đồng đội không thấy | Chưa `git add` asset/meta hoặc .gitignore quá rộng. | Kiểm tra `git status` và `git check-ignore -v` trên path. |
| Git repo rất lớn | Commit `Library`/binary histories mà không có LFS policy. | Đánh giá file tracking, migrate lịch sử có backup và team phối hợp. |
| Fresh clone import lại tạo nhiều meta | Source checkout thiếu metadata đúng. | Kiểm tra tracked files, GUID lịch sử và import settings. |
| Merge scene pass Git nhưng thiếu object | Resolve lấy nguyên một phía hoặc YAML IDs bị mất. | Mở scene, đối chiếu ours/theirs, reapply changes an toàn. |
| Có xung đột ở prefab variants | Hai người sửa base/overrides cùng lúc. | Review base và mỗi variant, kiểm tra Prefab Mode/instances. |
| Thay đổi 500 prefab chỉ vì một Edit/Save | Unity version/re-serialization hoặc batch Apply All ngoài ý muốn. | So source version, tách reserialize PR, revert noise đúng phạm vi. |
| Chỉ thiếu .meta của asset mới | Staging thiếu metadata. | Stage asset + .meta cùng commit trước review. |
| Duplicate GUID warning | Copy metadata của asset khác hoặc merge bất cẩn. | Phân tích identity/references, không tự xóa GUID hàng loạt. |
| Cùng model FBX luôn conflict binary | Nhiều người sửa cùng asset mà không lock. | Ownership/locking và workflow xuất model rõ ràng. |
| Git LFS hiện file pointer thay model | LFS objects chưa tải hoặc auth lỗi. | Cài/cấu hình LFS và fetch/pull đúng refs. |
| CI compile nhưng player lỗi vì package | Manifest/lock/version/toolchain không đồng bộ. | Pin Unity/package versions, clean import và build target. |
| .gitignore mới không loại Library đã track | Ignore chỉ áp dụng untracked files. | Inspect Git index và untrack có review, không xóa mất dữ liệu. |
| Script rename bị mất dữ liệu serialized | Đổi field không migration, mất script GUID hoặc API class mismatch. | Giữ .meta, `FormerlySerializedAs` khi phù hợp, test prefab values. |
| Editor thấy đúng nhưng build sai | Editor-only asset/code, stripping, platform-specific importer, scene list. | Test player build target và inspect build settings. |
| CI fail vì thiếu secret | Secret để trong file local không được cung cấp runner. | Dùng secure CI secrets/permissions, không commit credential. |
| Mỗi PR đều đụng Level01.unity | Scene “monolith” quá nhiều ownership chung. | Tách prefab/data/additive scene, chia nhiệm vụ và thời điểm merge. |

### 14.1. Chẩn đoán theo thứ tự nào?

1. **Git:** Có file bị xóa/rename ngoài ý muốn, .meta thiếu, file conflict hoặc LFS pointer?
2. **Unity import:** Có lỗi Console, missing script/material, duplicate GUID hoặc version migration?
3. **Prefab/scene semantics:** Scene hierarchy, overrides, prefab base, serialized references đúng?
4. **Runtime:** Tương tác và state gameplay còn đúng trong Play Mode/player build?
5. **CI:** Clean checkout/build/test có tái hiện được kết quả, không dựa local cache?
6. **Lịch sử:** Nếu vẫn lỗi, so commit/PR nào đầu tiên gây regression và khôi phục **đúng asset + .meta** theo policy nhóm.

Tránh “chữa” bằng cách xóa toàn bộ `Library`, xóa mọi `.meta` rồi mở lại project. Xóa cache có thể giúp **truy nguyên import issue** trong vài trường hợp, nhưng xóa metadata là thay đổi danh tính asset; hai hành động hoàn toàn khác nhau.

## 15. Bài tập tự luyện

### Bài 1 — Asset không có metadata

Một đồng đội thêm `Assets/Prefabs/Chest.prefab` nhưng không commit `Chest.prefab.meta`. Khi clone, Unity sinh metadata mới và `Level02.unity` báo mất tham chiếu tới Chest. Bạn sẽ kiểm tra và phục hồi theo thứ tự nào? Vì sao không nên tự sao chép `Door.prefab.meta` sang Chest?

### Bài 2 — Chọn phạm vi commit

Project có `Assets`, `Packages`, `ProjectSettings`, `Library`, `Temp`, `Logs`, `UserSettings`, một build `Windows_x64` và `Assets/Art/Hero.fbx`. Hãy phân nhóm source-of-truth, cache/output và binary cần xem xét LFS. `Hero.fbx.meta` thuộc nhóm nào?

### Bài 3 — Resolve conflict prefab

Nhánh A thêm AudioSource vào `Door.prefab`, nhánh B thay `DoorController.animationSpeed` và Animator. Git báo conflict. Một đồng đội chọn **Accept Ours** toàn bộ prefab vì scene vẫn mở. Hãy nêu ít nhất năm bước cần làm để merge đúng và nghiệm thu.

### Bài 4 — GUID và đổi tên script

Trong Unity, `DoorController.cs` đổi tên thành `GateController.cs` và class cùng đổi tên; sau pull một số prefab `Missing (Mono Script)`. Lý do có thể là gì? `FormerlySerializedAs` có giải quyết hoàn toàn chuyện mất GUID script không?

### Bài 5 — Fresh clone và CI

Dự án build tốt trên laptop A nhưng fresh clone trên runner CI không có texture và package. Runner có `Assets` nhưng `Packages/packages-lock.json` chưa track; LFS cũng chưa cài. Hãy thiết kế bốn gate tối thiểu để phát hiện sớm lỗi này.

### Bài 6 — Tối ưu cộng tác thay vì tăng lock

Một nhóm 6 designer cùng chỉnh `BossArena.unity` hằng ngày, mất hàng giờ resolve merge. Họ đề xuất lock scene cho một người duy nhất 24/7. Có thể cải thiện kiến trúc asset và quy trình như thế nào để vẫn cộng tác được?

### Gợi ý tự đối chiếu

**Bài 1:** kiểm tra `git status` và Git history của `Chest.prefab` + `.meta`; xác minh GUID trong scene reference; nếu metadata đúng có ở commit khác/branch, khôi phục **đúng file** trước khi Unity tiếp tục regenerate. Nếu GUID chưa từng được commit, cần xác định một migration an toàn các tham chiếu và test scene, không bịa GUID. Dùng `Door.prefab.meta` sẽ tạo **GUID trùng**, có thể hỏng nhiều asset.

**Bài 2:** `Assets` (gồm .meta), `Packages/manifest.json`/lock và `ProjectSettings` là source-of-truth, cần commit; `Library/Temp/Logs/UserSettings` và player build là generated/local output, thường ignore. `Hero.fbx` là binary có thể cân nhắc LFS theo policy; **`Hero.fbx.meta` phải track bình thường** để giữ GUID/import settings.

**Bài 3:** xem diff hai nhánh/base; hiểu component IDs/refs; dùng UnityYAMLMerge nếu phù hợp; đảm bảo AudioSource, Animator và field mới cùng tồn tại; kiểm tra audio `.meta`; mở Prefab Mode và scene instances/overrides; chạy Play Mode/test, kiểm tra `git diff --check` và không có conflict markers trước commit.

**Bài 4:** có thể đã đổi tên file không giữ `.meta`, khiến GUID mới; hoặc class/file mismatch/compile errors, đổi assembly definition, script serialization changes. Giữ metadata gắn với script identity, sửa compile/assembly hợp lệ, kiểm tra scene/prefab. `FormerlySerializedAs` hỗ trợ **đổi tên serialized field**, không thay thế việc giữ GUID của script.

**Bài 5:** checkout cả `Assets/Packages/ProjectSettings` và metadata, có meta-pair/GUID checks; cài và tải LFS objects, không chỉ pointer; dùng đúng Unity Editor version, manifest+lock và private registry credentials hợp lệ; clean import/compile/test scene/build smoke, fail có thông báo khi missing references.

**Bài 6:** tách Boss thành prefab + variants/data ScriptableObjects; chia Arena thành additive scenes/phân vùng asset; đặt ownership theo khu vực/feature, đưa thay đổi cân bằng vào data riêng thay vì scene; review PR nhỏ và merge thường xuyên; dùng lock **chỉ khi cần** với asset không merge an toàn, không biến một người thành nút cổ chai.

## 16. Checklist trước khi merge một PR Unity

- [ ] Repo có đúng `Assets`, `Packages`, `ProjectSettings` và metadata cần thiết; không thiếu file source quan trọng.
- [ ] `Library`, `Temp`, `Logs`, `UserSettings`, generated build output và IDE cache không bị track ngoài chính sách.
- [ ] `.gitignore` và `.gitattributes` được review; không ignore `*.meta` hay ép mọi binary thành text.
- [ ] Unity Editor version của PR phù hợp `ProjectVersion.txt` và policy team.
- [ ] Asset Serialization Mode là Force Text khi cần và loại file có hỗ trợ; metadata ở trạng thái nhìn thấy/được track.
- [ ] Asset/dir mới có `.meta` đúng; move/rename giữ GUID khi asset identity không đổi.
- [ ] Không copy GUID giữa hai asset khác nhau; không có duplicate-GUID warnings.
- [ ] Các `.cs` mới đi cùng `.cs.meta`; không có `Missing (Mono Script)` trong scene/prefab liên quan.
- [ ] Prefab base/variants, nested references và overrides được kiểm tra sau đổi script/serialized field.
- [ ] Scene/prefab diff không chứa thay đổi reserialize noise quá rộng ngoài ý định PR.
- [ ] Git merge conflict đã được xử lý **về semantics**, không chỉ xóa marker để parse text.
- [ ] Nếu dùng UnityYAMLMerge, đã inspect output và mở scene/prefab trong đúng Unity version.
- [ ] Art source/binary lớn tuân thủ LFS/lock policy, người fresh clone có thể tải được nội dung thật.
- [ ] `Packages/manifest.json` và `packages-lock.json` tương thích, CI có quyền tải dependencies an toàn.
- [ ] Không commit API token, credentials, private keys hoặc file cấu hình chứa bí mật của máy cá nhân.
- [ ] PR nêu rõ Unity version, file/scene bị ảnh hưởng, asset add/move/delete và test đã chạy.
- [ ] `git status --short` và staged diff đã được review, không có asset ngoài phạm vi hoặc đổi metadata vô ý.
- [ ] Fresh clone/clean import không cần `Library` từ máy tác giả để hoạt động.
- [ ] Scene/prefab được mở trong Editor sau merge và các tương tác chính được test.
- [ ] Edit Mode/Play Mode tests và build smoke trên platform quan trọng đạt yêu cầu theo CI.
- [ ] Reviewer có thể giải thích asset nào là source of truth, ai sở hữu phần thay đổi và cách rollback an toàn.

**Kết luận:** quản lý phiên bản một dự án GAME_UNITY không chỉ là đưa mã C# vào Git. **Scene, prefab, ScriptableObject, asset nhị phân, cấu hình project và nhất là file `.meta`** cùng tạo nên cấu trúc tham chiếu của Unity. Khi giữ GUID ổn định, commit đúng Assets/Packages/ProjectSettings, loại cache sinh lại, áp dụng Force Text/Git LFS theo loại tài sản và review kết quả merge trong Unity Editor, nhóm có thể hợp tác mà không đánh đổi tính toàn vẹn của game. CI giúp bắt lỗi sớm; nhưng **review semantics và thử scene/prefab sau merge** vẫn là bước không thể bỏ qua.
