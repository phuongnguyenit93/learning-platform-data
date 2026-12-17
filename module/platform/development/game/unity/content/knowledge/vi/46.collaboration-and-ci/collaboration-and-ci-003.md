# Giảm xung đột scene, prefab và tài nguyên dùng chung trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, một nhóm cùng phát triển game Unity có thể đồng thời chỉnh sửa scene, GameObject, prefab, C# với `MonoBehaviour`, vật lý, giao diện, âm thanh, hình ảnh và tài nguyên dành cho thiết bị đích. Cộng tác hiệu quả không chỉ là đẩy code lên Git: nhiều asset Unity lưu bằng YAML, có tham chiếu theo **GUID**, có **prefab overrides** và phụ thuộc importer. Một bản merge không còn dấu `<<<<<<<` vẫn có thể làm mất liên kết material, đổi hành vi spawn hoặc khiến UI chạy sai trên Player build.

Bài thuộc chương **Cộng tác và CI**, với mục tiêu trực tiếp là **giảm xung đột khi nhiều người sửa scene, prefab và tài nguyên dùng chung**. Ta thiết kế ranh giới sở hữu rõ, chọn cách phân chia scene/prefab, bảo toàn `.meta`, thiết lập quy tắc Git/Unity Version Control và sử dụng CI để phát hiện những lỗi không hiện ra khi merge văn bản.

Sau bài, bạn có thể:

1. Phân biệt **xung đột văn bản**, **xung đột GUID/tham chiếu**, **xung đột prefab override**, **xung đột asset nhị phân** và **xung đột ngữ nghĩa**.
2. Bật các lựa chọn serialization/version control phù hợp để scene và prefab dễ so sánh.
3. Hiểu vì sao cần giữ đúng cặp **asset + `.meta`** khi di chuyển/đổi tên file.
4. Phân chia scene theo **đơn vị chỉnh sửa có chủ sở hữu**, giảm hai người thay đổi cùng file `.unity`.
5. Chọn khi nào dùng **prefab, nested prefab, prefab variant, ScriptableObject** để chia trách nhiệm.
6. Sử dụng **Git, Git LFS/lock khi cần, UnityYAMLMerge** hoặc cơ chế tương đương theo kho mã và phiên bản.
7. Thiết lập quy tắc branch, pull request, review và khóa asset dùng chung.
8. Viết một **Editor audit C#** phát hiện prefab có script bị thiếu, dùng như bước kiểm tra trong CI.
9. Thiết kế kiểm chứng **sau merge**: mở scene, kiểm tra references/overrides, chạy Play Mode và Player build.
10. Giải một tình huống xung đột nhóm, lượng hóa số PR cần xử lý thủ công và chọn cải tiến thích hợp.

**Phạm vi:** bài chỉ thay đổi tư duy và quy trình cho project Unity, không yêu cầu một nhà cung cấp VCS duy nhất. Lệnh Git và đoạn code là ví dụ đưa vào tài liệu; phải điều chỉnh theo cấu trúc/Unity version của dự án thật trước khi áp dụng. Không giả định đã chạy CI hoặc sửa bất kỳ repository nào trong bài.

## 1. Vì sao tài nguyên Unity dễ xung đột hơn một file C#?

Với code C#, hai người sửa các phương thức khác nhau trong một file đôi khi Git có thể ghép được. Với một scene Unity, việc kéo một GameObject trong Hierarchy hoặc chỉnh một tham số Inspector có thể làm thay đổi **nhiều dòng serialized data**. Một prefab thay đổi default value có thể ảnh hưởng hàng chục scene và prefab variants.

| Loại xung đột | Ví dụ | Git có tự phát hiện không? |
| --- | --- | --- |
| **Text conflict** | Hai người sửa cùng vùng YAML của `Arena.unity` | Thường có, nếu dùng text serialization |
| **Binary conflict** | Hai người chỉnh cùng `Hero.fbx` hoặc `Explosion.psd` | Không merge nội dung bằng Git text merge |
| **Reference/GUID conflict** | Một người xóa `.meta`, Unity cấp GUID mới | Có thể **không báo conflict**, nhưng references bị gãy |
| **Prefab override conflict** | Variant sửa `Speed`, prefab gốc thay component/hierarchy | Có thể merge sạch về văn bản nhưng override sai |
| **Importer conflict** | Một người đổi texture compression, người khác đổi sprite slicing | Có thể xung đột ở `.meta` hoặc kết quả import khác |
| **Semantic conflict** | Hai người thêm AudioManager riêng vào hai scene | Git merge sạch, chạy game lại phát hai bản nhạc |
| **Build/content conflict** | Đổi Addressables key nhưng caller cũ chưa cập nhật | Compile có thể thành công, Player không tải được asset |
| **Package/config conflict** | Hai nhánh thay `manifest.json` hoặc Input Actions | Merge đôi khi hợp lệ cú pháp nhưng không tương thích |

**Không đặt mục tiêu “merge không hiện conflict” làm thước đo duy nhất.** Mục tiêu đúng là: **ít phải chỉnh cùng một nguồn chân lý, tham chiếu vẫn đúng, hành vi game sau tích hợp vẫn đúng**.

### Minh họa

Nhóm có ba vai trò:

- **An** thiết kế môi trường `Arena` và lighting.
- **Bình** thiết kế player controller, enemy spawn và vật lý.
- **Chi** thiết kế HUD, audio feedback và màn Result.

Nếu cả ba cùng sửa `Assets/Scenes/Arena.unity`, mọi đợt chỉnh scene đều phải tranh nhau một file. Cách tổ chức tốt hơn sẽ tách phần **môi trường**, **gameplay**, **UI** và giữ một nơi duy nhất chịu trách nhiệm điều phối chúng.

## 2. Nhìn toàn bộ “bề mặt xung đột” của một thay đổi

Một thay đổi nhỏ như “tăng tốc độ chạy của nhân vật” có thể đụng tới:

```text
Gameplay tuning
 ├── Player.prefab (serialized movement settings)
 ├── FastPlayer.prefab Variant (overrides)
 ├── GameBalance.asset (ScriptableObject config)
 ├── PlayerController.cs (logic)
 ├── Arena.unity (instance overrides)
 ├── InputActions.inputactions
 ├── Audio feedback (footstep timing)
 └── Automated tests / CI
```

Đây là các **nguồn chân lý có khả năng bị nhân đôi**. Nếu giá trị `moveSpeed` được chỉnh trực tiếp ở prefab gốc, instance trong scene và variant, một người có thể nghĩ mình đã đổi tốc độ nhưng scene vẫn dùng override cũ.

### Quy tắc đầu tiên: một giá trị, một nơi sở hữu chính

Ví dụ:

- Hành vi tính vận tốc thuộc **PlayerController.cs**.
- Giá trị tốc độ mặc định thuộc **GameBalance_Player.asset** hoặc prefab gốc theo kiến trúc đã thống nhất.
- Variant chỉ override khác biệt có lý do, ví dụ chế độ slow-motion.
- Scene instance **không được tự override** tốc độ nếu không có yêu cầu thiết kế riêng.

Không nhất thiết dùng ScriptableObject cho mọi biến. Điều cần đạt là **rõ nguồn cấu hình nào được phép quyết định giá trị cuối**, và biết nơi nào có override.

## 3. Thiết lập project để Unity asset dễ theo dõi phiên bản

Với workflow Unity truyền thống, vào **Edit > Project Settings > Editor** rồi kiểm tra các lựa chọn tương đương:

- **Asset Serialization > Mode: Force Text** khi phiên bản và asset types hỗ trợ.
- **Version Control > Mode: Visible Meta Files** khi tùy chọn còn được hiển thị. Một số phiên bản Unity có hành vi quản lý meta mặc định khác; điều cần kiểm chứng là `.meta` được lưu cùng asset.
- Khóa **Unity Editor version** và các package dependency được nhóm dùng.
- Cấu hình line endings và merge tools thống nhất, tránh sửa YAML toàn file do thay CRLF/LF.

### Vì sao Force Text quan trọng?

Scene `.unity`, prefab `.prefab` và nhiều `.asset` lưu dữ liệu serialized ở dạng văn bản YAML, giúp VCS tạo diff và nhiều trường hợp có thể dùng merge tool. Tuy nhiên:

- **Không phải mọi asset trở thành text**; texture, video, audio, model gốc vẫn thường là nhị phân.
- Force Text **không làm YAML dễ hiểu như code**: file chứa object IDs, references và các serialized modifications.
- Unity có thể thay thứ tự/nội dung serialization theo version; vì vậy phải thống nhất Editor/package versions.
- Một số dữ liệu được Unity/SDK tạo bằng format riêng; không sửa trực tiếp khi chưa hiểu hệ tạo ra nó.

### Cần đưa những gì vào source control?

| Nhóm | Nên version control? | Lý do |
| --- | --- | --- |
| `Assets/**` | Có, trừ dữ liệu sinh ra được quy định rõ | Code, scene, prefab, textures, fonts, asset metadata |
| `Assets/**/*.meta` | **Có** | Giữ GUID và importer settings |
| `Packages/manifest.json` | Có | Các package mà dự án dùng |
| `Packages/packages-lock.json` | Thường có | Khóa dependency resolution cho dự án |
| `ProjectSettings/**` | Có phần cần chia sẻ | Cấu hình Player, Editor, Graphics, Input... |
| `*.asmdef`/`*.asmref` | Có | Ranh giới assemblies và dependencies |
| `Library/**` | Thường **không** | Unity import cache sinh theo máy |
| `Temp/**`, `Obj/**`, `Logs/**` | Thường **không** | Output tạm/log |
| `UserSettings/**` | Thường **không** | Preferences cá nhân theo máy |
| `Builds/**` | Thường không trong source repository | Artifact phát hành nên quản lý qua CI/artifact store |
| Credentials/keystores/passwords | Theo secret policy, **không commit bí mật** | Bảo vệ quyền phát hành/dịch vụ |

**Không xóa `packages-lock.json` để “giải conflict cho nhanh”** nếu chính sách dự án dùng nó để tái lập package versions. Hãy giải quyết manifest/lock theo package manager và chạy lại import/compile.

## 4. GUID và `.meta`: một lần mất là cả dự án có thể gãy

Unity dùng **GUID trong `.meta`** để nhận dạng asset; serialized references trong scene/prefab thường chứa GUID cùng thông tin fileID/type. Đường dẫn và tên file có thể đổi nhưng GUID ổn định giúp references được giữ.

### Ví dụ khái niệm

```yaml
# Một đoạn minh họa, không phải toàn bộ Unity .meta.
fileFormatVersion: 2
guid: 9a1b2c3d4e5f67890123456789abcdef
TextureImporter:
  # Các cấu hình import tùy phiên bản...
```

Một serialized reference trong prefab có thể trông giống:

```yaml
m_Sprite: {fileID: 21300000, guid: 9a1b2c3d4e5f67890123456789abcdef, type: 3}
```

**Các giá trị GUID/fileID chỉ là ví dụ**, không được sao chép làm định danh thật.

### Quy tắc bảo vệ GUID

1. Đổi tên/move asset **trong Unity Project window** khi thuận tiện, để Unity giữ cặp asset–meta và cập nhật dữ liệu liên quan.
2. Nếu thao tác bằng Git/file system, phải move **cả file và `.meta` tương ứng**.
3. Không tạo bản sao `.meta` với cùng GUID cho một asset mới. **Duplicate GUIDs** có thể làm Unity phải xử lý lại, khiến references khó dự đoán.
4. Không xóa `.meta` chỉ vì thấy nó “sinh tự động”; Unity có thể cấp GUID mới khi import.
5. Khi hai nhánh thêm hai asset có tên giống nhau, cần **kiểm tra GUID độc lập và import settings**, không chọn bừa một meta.
6. Khi thiếu/mất reference, kiểm tra `GUID trước/sau`, đường dẫn asset, tình trạng `.meta` và các prefab/scene references.
7. Không chỉnh GUID thủ công như cách chữa lỗi chung: bạn có thể phải cập nhật mọi serialized reference, nhiều trường hợp còn phức tạp hơn.
8. Chạy build/asset validation sau merge, không chỉ `git status`.

### Tình huống nguy hiểm

An đổi `Assets/Art/Hero.png` sang `Assets/Characters/Hero.png` nhưng chỉ commit file ảnh, không commit `Hero.png.meta`. Sau khi Bình pull, Unity có thể tạo `.meta` mới với GUID khác; sprite references trong HUD hoặc prefab có nguy cơ thành Missing. **Lỗi không nhất thiết xuất hiện như Git merge conflict.**

Giải pháp: hoàn nguyên việc mất GUID bằng cách khôi phục **cặp asset/meta đúng** từ commit có nguồn đáng tin, rồi kiểm tra các references. Đừng chạy hàng loạt rename/regen meta trước khi xác định trạng thái thực.

## 5. Giảm xung đột scene bằng cách chia theo vùng trách nhiệm

Một **monolithic scene** chứa environment, player, UI, managers, lighting và VFX sẽ buộc nhiều thành viên sửa cùng file. Dùng **phân chia scene theo chức năng hoặc khu vực** khi kiến trúc cho phép.

### Tổ chức tham khảo

```text
Assets/Game/Scenes/
  00_Bootstrap.unity       # Người sở hữu: Integrator
  10_MainMenu.unity        # UI team
  20_Arena_Composition.unity   # Integrator: lắp ghép
  Arena_Environment.unity  # Environment team
  Arena_Gameplay.unity     # Gameplay team
  Arena_UI.unity           # UI team
  Arena_Lighting.unity     # Lighting/Art team (nếu cần)

Assets/Game/Prefabs/
  Player/
  Enemies/
  Environment/
  UI/
Assets/Game/Configs/
  GameBalance_Player.asset
  GameBalance_Enemy.asset
  AudioMixSettings.asset
```

Không phải scene nào cũng phải tách ra. Với một màn chơi nhỏ chỉ một người chỉnh, một scene có thể đơn giản và ít lỗi hơn. **Tách scene nên giảm phạm vi thay đổi, không làm wiring/runtime complexity vượt lợi ích.**

### Phân chia ownership mẫu

| File/vùng | Chủ sở hữu chính | Thành viên khác thay đổi thế nào? |
| --- | --- | --- |
| `00_Bootstrap.unity` | Integrator | Đề xuất qua PR, tránh sửa đồng thời |
| `Arena_Environment.unity` | Level artist | Gameplay dùng prefabs/contract, không sửa trực tiếp |
| `Arena_Gameplay.unity` | Gameplay engineer | Artist đề nghị vị trí spawn qua review |
| `Arena_UI.unity` | UI designer | Gameplay gửi data/events, không chỉnh layout |
| `Arena_Lighting.unity` | Lighting artist | Đổi settings qua PR có kiểm tra chất lượng |
| `Player.prefab` | Character team | Tuning qua config/variant hoặc PR |
| `GameBalance_Player.asset` | Game designer | Tránh thay từ scene instance |
| `InputActions.inputactions` | Input owner | Các tính năng thêm action qua coordination |

Đây là **quy ước nhóm**, không phải cơ chế tự động khóa mọi file. Ownership rõ giúp tránh va chạm trước khi Git phát hiện.

## 6. Scene additive và composition scene: phân chia không làm mất tính thống nhất

Một **composition scene** có thể mở/tải các scene phần việc theo chế độ additive. Với Unity, `SceneManager.LoadSceneAsync(pathOrName, LoadSceneMode.Additive)` giữ scene đã tải thay vì thay toàn bộ như `Single`.

```mermaid
flowchart TD
    A["00_Bootstrap"] --> B["20_Arena_Composition"]
    B --> C["Arena_Environment"]
    B --> D["Arena_Gameplay"]
    B --> E["Arena_UI"]
    B --> F["Arena_Lighting"]
    C --> G["World assembled at runtime"]
    D --> G
    E --> G
    F --> G
```

### Quy tắc thiết kế composition

- Một hệ **điều phối scene** sở hữu thứ tự load/unload và xử lý lỗi.
- Các scene thành phần cần **scene paths/names duy nhất** hoặc reference có quản lý.
- Có hợp đồng rõ về **active scene**; trong Unity, active scene có thể ảnh hưởng việc tạo object mới và một số môi trường lighting/instantiation, nên không dựa vào mặc định ngẫu nhiên.
- Không tạo hai AudioListeners/EventSystems/GameManagers khi load additive.
- Khi unload, dọn event handlers, pooled objects và references theo scene ownership.
- Không tạo serialized cross-scene references dễ gãy giữa các scene vốn có thể không cùng được load.
- Định nghĩa **scene ready** khi mọi phần cần thiết hoàn tất, không chỉ khi một operation đầu tiên báo done.
- Nếu scene được tải qua Addressables, dùng **Addressables scene workflow** đúng version và release handles tương ứng.

### Không serialize trực tiếp reference tới object nằm trong scene khác

Một gameplay component cần tìm UI health bar từ `Arena_UI`; việc kéo tham chiếu từ Hierarchy scene khác vào Inspector có thể dẫn tới giới hạn/reference không ổn định, nhất là khi unload/reload.

Các cách ít coupling hơn:

1. Một **runtime composition root** khởi tạo dependencies sau khi hai scene đã load.
2. Event/channel với rõ ownership và lifecycle; UI subscribe khi active và unsubscribe khi unload.
3. Một interface service (ví dụ `IHealthDisplay`) được đăng ký khi UI xuất hiện.
4. Truyền dữ liệu bằng API/serialized config asset có scope rõ, không giữ pointer tới scene object bị hủy.

Không giải quyết bằng `GameObject.Find("HealthBar")` khắp code: tên object dễ đổi, tốn tìm kiếm và khó kiểm soát khi có nhiều scene.

## 7. Prefab gốc, nested prefab, prefab variant và instance overrides

**Prefab** tạo nguồn định nghĩa object dùng chung. **Nested prefab** cho phép ghép prefab nhỏ bên trong prefab khác. **Prefab variant** kế thừa prefab gốc và lưu phần khác biệt. **Scene instance overrides** là thay đổi cục bộ tại một instance trong scene.

```text
BaseEnemy.prefab
  ├── Animator + Collider + EnemyController
  ├── Damageable component
  └── Shared VFX child prefab
       │
       ├── EnemyGrunt.prefab (Variant)
       │    └── Override: HP, movement config
       │
       └── EnemyElite.prefab (Variant)
            └── Override: equipment, materials

Arena_Gameplay.unity
  ├── EnemyGrunt instance
  └── EnemyElite instance
```

### Bề mặt xung đột cần quản lý

| Lớp | Ai nên thay đổi? | Điều cần tránh |
| --- | --- | --- |
| Base prefab | Owner của component/hierarchy nền | Sửa để phục vụ một level duy nhất |
| Nested prefab | Owner của subsystem lặp lại, ví dụ VFX | Tạo dependency vòng/nhân bản object |
| Variant | Owner của kiểu nhân vật/feature | Override quá nhiều làm mất ý nghĩa base |
| Scene instance | Level designer cho placement/instance đặc biệt | Override field gameplay nền vô ý |
| ScriptableObject config | Người phụ trách cân bằng hoặc subsystem | Nhiều nhóm cùng sửa một file cấu hình khổng lồ |

### Quy ước thay đổi prefab an toàn

1. Mở prefab gốc ở **Prefab Mode** khi thay đổi default chung.
2. Dùng variant cho khác biệt có ý nghĩa, không copy/paste toàn bộ prefab.
3. Khi thêm/xóa/rename component trong base, kiểm tra lại các variants và scene instances.
4. Mở **Overrides** để xem override đang tồn tại và xem lựa chọn **Apply/Revert** trước khi bấm.
5. **Apply** sẽ đưa thay đổi lên nguồn cấp cao hơn theo context; có thể ảnh hưởng nhiều instance. **Revert** xóa override cục bộ. Không thao tác nếu chưa hiểu tác động.
6. Khi đổi hierarchy, kiểm tra references như animation bindings, scripts serialized fields và child paths.
7. Với prefab đang dùng ở nhiều scene, review **dependency impact** trước khi merge.
8. Không chỉnh cùng base prefab và một loạt variants trong hai branch độc lập mà không thông báo nhóm.

### Vì sao merge sạch vẫn nguy hiểm?

Bình đổi `BaseEnemy`: loại component cũ, thay bằng component mới. An có một variant override giá trị ở component cũ. Hai branch có thể ghép YAML mà không có text conflict, nhưng **override không còn trỏ tới component hợp lệ** hoặc gameplay dùng default khác. Phải mở variant trong Unity và kiểm tra kết quả, không chỉ xem Git báo merge success.

## 8. Giảm xung đột tài nguyên cấu hình bằng các asset có ranh giới nhỏ

Một `GameSettings.asset` chứa toàn bộ speed, damage, audio volume, VFX limits và UI colors khiến nhiều nhóm phải chạm cùng một file. Nên phân chia **theo domain và owner** khi hợp lý.

```text
Configs/
  Gameplay/
    PlayerMovementSettings.asset
    EnemyDifficultySettings.asset
  Audio/
    CombatAudioSettings.asset
  UI/
    InterfaceThemeSettings.asset
  Rendering/
    TargetQualitySettings.asset
```

### Ví dụ ScriptableObject cấu hình đọc trong runtime

```csharp
using UnityEngine;

[CreateAssetMenu(
    menuName = "GAME_UNITY/Player Movement Settings")]
public sealed class PlayerMovementSettings : ScriptableObject
{
    [SerializeField, Min(0.1f)]
    private float walkSpeed = 5f;

    [SerializeField, Min(0.1f)]
    private float runSpeed = 8f;

    public float WalkSpeed => walkSpeed;
    public float RunSpeed => runSpeed;

    private void OnValidate()
    {
        runSpeed = Mathf.Max(runSpeed, walkSpeed);
    }
}
```

Một `PlayerController` có serialized reference đến asset này, đọc tốc độ từ nó, thay vì mỗi scene instance tự mang thông số. Nhóm gameplay chỉnh logic C#; người phụ trách tuning chỉnh asset.

**Lưu ý quan trọng:**

- Chia nhỏ config không phải “tách mỗi float thành một asset”, vì quá nhiều asset làm khó quản lý.
- `ScriptableObject` asset dùng chung có GUID; vẫn cần bảo toàn `.meta`.
- **Đừng ghi đè giá trị của asset project trong lúc Play Mode để lưu tiến trình.** Một số tình huống Editor có thể giữ thay đổi; runtime state/save nên nằm ở object riêng, instance copy hoặc data transfer object rõ vòng đời.
- Nếu nhiều prefab tham chiếu config, đổi một giá trị sẽ có phạm vi ảnh hưởng lớn: cần review và test.
- `OnValidate` là hỗ trợ trong Editor khi dữ liệu thay đổi, **không thay runtime validation** đối với dữ liệu đến từ network/save.
- Nếu cần override theo level, thiết kế hệ **config layering** có quy tắc ưu tiên và test thay vì chỉnh mỗi scene theo ý riêng.

## 9. Unity import settings và asset nhị phân: chọn chiến lược khác text

Không phải mọi loại file được merge giống nhau.

### Đối với texture

Hai người có thể cùng thay `Sprite Mode`, compression, `Max Size`, platform overrides hoặc Sprite Editor slicing. Những cài đặt thường nằm trong `.meta`. Một merge ở `.meta` có thể tạo tổ hợp không có ý nghĩa nếu không kiểm tra importer trong Unity.

**Quy trình:**

1. Chỉ định người sở hữu import settings cho texture có nhiều phụ thuộc.
2. Khi đổi `TextureImporter`, ghi ảnh hưởng trên platform mục tiêu.
3. Sau merge, mở Inspector kiểm tra Sprite Mode, slicing, compression và override per-platform.
4. Run/play scene sử dụng asset; test Player nếu thay compression/shader-related settings.
5. Không tự xóa `.meta` để Unity import lại từ đầu.

### Đối với model, âm thanh và file nguồn sáng tạo

- `.fbx`, `.blend`, `.psd`, `.wav`, `.mp4` thường là binary; Git text merge không hiểu thay đổi.
- Dùng **file locking** khi một tài nguyên lớn chỉ một người nên chỉnh tại một thời điểm; tùy repository host/Unity Version Control.
- Phân chia **source art files** và assets xuất cho Unity với naming/version rõ.
- Khi artist thay model hierarchy, phải kiểm tra prefab/Animator/mesh/material references.
- Khi audio source đổi sample rate/clip content, kiểm tra import settings và AudioMixer/memory/streaming modes.
- Không dùng lock như thay thế review: lock giảm concurrent edits, không đảm bảo nội dung mới tương thích.

### Đối với Addressables và bundles

Nếu thay address, label hoặc group:

- Kiểm tra các callers bằng string/key/reference.
- Đồng bộ catalog và Player build/content version.
- Xem asset có bị đóng gói trùng bundles không.
- CI có thể compile thành công nhưng runtime vẫn báo missing location.
- Tránh đổi shared group settings trên nhiều branch không phối hợp.

## 10. Git: những tệp phải commit và những thứ nên ignore

Một mẫu `.gitignore` để tham khảo, **không phải file cần thêm máy móc vào mọi repository**:

```gitignore
/[Ll]ibrary/
/[Tt]emp/
/[Oo]bj/
/[Ll]ogs/
/[Uu]ser[Ss]ettings/
/[Bb]uild/
/[Bb]uilds/
/[Mm]emoryCaptures/
*.csproj
*.sln
*.user
.DS_Store
Thumbs.db
```

Các ví dụ loại trừ IDE files có thể cần điều chỉnh nếu nhóm quản lý project solution files có chủ đích. Đừng ignore cả `Assets` hoặc `*.meta`.

### Kiểm tra trước commit

```bash
git status --short
git diff --stat
git diff -- Assets/Game/Scenes/Arena_Gameplay.unity
git diff -- Assets/Game/Prefabs/Player/Player.prefab
git diff -- Packages/manifest.json
git diff -- ProjectSettings
```

Lệnh mang tính minh họa. Diff YAML có thể lớn; cần phân biệt thay đổi có chủ đích và việc Unity **tự serialize lại hàng loạt object** do Editor version khác hoặc việc mở/saving scene.

### Điều không nên làm

- `git add -A` trong lúc import plugin mới mà không xem những file được stage.
- Commit `Library`/`Temp` làm repository phình và gây xung đột vô nghĩa.
- Git ignore `.meta` rồi để đồng đội tự import; GUID có thể khác.
- Thay đổi cả `ProjectSettings` để sửa một prefab nhỏ mà không giải thích.
- Lưu access token, keystore password hay cloud service credentials trong file config có commit.
- Reformat hoặc mass-rewrite scene YAML bằng editor text không có kế hoạch.

**Một commit tốt có phạm vi giải thích được**: “Tách enemy spawns khỏi Arena scene; tạo prefab variants” dễ review hơn “Chỉnh 1.200 assets và nâng Unity version cùng lúc”.

## 11. Git LFS, `.gitattributes` và cơ chế khóa tài nguyên

Git LFS hỗ trợ lưu các file lớn theo cơ chế pointer/content store thay vì đưa toàn bộ binary history vào Git objects. Nó **không biến binary thành file có thể text merge**.

Ví dụ quy ước `.gitattributes`:

```gitattributes
# Unity text-serialized files:
*.unity text eol=lf merge=unityyamlmerge
*.prefab text eol=lf merge=unityyamlmerge
*.asset text eol=lf merge=unityyamlmerge
*.meta text eol=lf

# Large binary sources chosen by team policy:
*.psd filter=lfs diff=lfs merge=lfs -text
*.fbx filter=lfs diff=lfs merge=lfs -text
*.blend filter=lfs diff=lfs merge=lfs -text
*.wav filter=lfs diff=lfs merge=lfs -text
```

**Các dòng `merge=unityyamlmerge` chỉ hoạt động như dự định khi máy/CI đã cấu hình merge driver đúng và xác minh nó.** Không copy rồi nghĩ Git tự biết đường đến `UnityYAMLMerge`. Các kiểu `.asset` có thể không phải text YAML trên mọi asset/version; chỉ áp text merge khi đã kiểm tra loại file.

### Những lưu ý về LFS

1. Chỉ track loại file lớn cần thiết theo **policy của repo**, không mặc định đưa mọi file PNG nhỏ vào LFS.
2. Nếu một binary đã được commit thường trước khi bật LFS, cần kế hoạch migration lịch sử nếu muốn chuyển toàn bộ; việc thêm pattern không tự rewrite lịch sử cũ.
3. Runner CI cần **LFS content**, không chỉ pointer files; nếu không, Unity import có thể lỗi.
4. Repository host phải hỗ trợ Git LFS và quota/bandwidth phù hợp.
5. File locking cần hỗ trợ của server/host và quy tắc team. Một số môi trường dùng Unity Version Control/Plastic SCM có cơ chế locking riêng.
6. Một file `.meta` của binary vẫn nên theo dõi version độc lập để bảo toàn GUID/import settings.
7. LFS lock giảm nguy cơ hai người cùng sửa binary; nó không giải quyết scene references hay xung đột ở `.meta`.

### Ví dụ khóa file có kiểm soát

```bash
git lfs locks
git lfs lock Assets/Art/Characters/Hero.fbx
# Người sở hữu chỉnh sửa và commit.
git lfs unlock Assets/Art/Characters/Hero.fbx
```

Chỉ chạy khi Git LFS locking được host hỗ trợ; người giữ khóa chịu trách nhiệm unlock sau khi xong. Không ép unlock của đồng đội bằng quyền quản trị để né phối hợp, trừ khi có quy trình xử lý khóa treo được phê duyệt.

## 12. UnityYAMLMerge/Smart Merge: hỗ trợ nhưng không thay review

Unity cung cấp công cụ **UnityYAMLMerge** hoặc “Smart Merge” cho một số loại dữ liệu Unity dạng YAML. Nó hiểu cấu trúc serialized tốt hơn text merge thuần trong những trường hợp được hỗ trợ, nhưng vẫn có giới hạn.

### Điều kiện sử dụng

- Unity version và tool path đã được nhóm thống nhất.
- Asset là dữ liệu Unity YAML thích hợp và đã lưu ở **Force Text**.
- Git/Unity Version Control có cấu hình merge driver đúng, có kiểm tra error/fallback behavior.
- Người review vẫn xem **final prefab/scene ở trong Unity** và chạy validation.

### Quy trình khi gặp conflict

1. **Ngừng chỉnh sửa** scene/prefab liên quan để không chồng thêm thay đổi.
2. Tạo một bản sao hoặc branch an toàn của trạng thái cần giữ trước thao tác nguy hiểm.
3. Xác định **base / ours / theirs** và các asset thật sự bị xung đột, kể cả `.meta`.
4. Nếu có merge tool đã được kiểm chứng, áp vào file YAML phù hợp; ghi nhận cảnh báo hoặc unresolved conflicts.
5. Mở Unity để **reimport và kiểm tra Inspector/hierarchy/Overrides**, không chỉ kiểm tra các marker văn bản biến mất.
6. Kiểm tra các references tới prefab, ScriptableObject, sprites, shaders và audio của hai nhánh.
7. Chạy test cùng các scene chịu ảnh hưởng, kiểm tra Play Mode và build.
8. Chỉ commit merge khi QA và chủ sở hữu vùng dữ liệu xác nhận.

### Ví dụ cấu hình driver mang tính nguyên lý

Git custom merge driver nhận các file **base (`%O`), current (`%A`), other (`%B`)**; UnityYAMLMerge có một CLI riêng nhận base, remote, local và output theo version/tool docs. Nếu cấu hình bằng Git:

```text
.gitattributes:
    *.unity merge=unityyamlmerge
    *.prefab merge=unityyamlmerge

.gitconfig (per machine/runner):
    [merge "unityyamlmerge"]
        name = Unity Smart Merge
        driver = <UnityYAMLMerge executable> merge -p %O %B %A %A
```

Đây chỉ là **sơ đồ cấu hình**: đường executable, quoting, thứ tự `%A/%B`, exit codes và fallback mode **phải kiểm tra theo OS/Unity version/merge driver docs** trước khi dùng. Không chạy trực tiếp dòng placeholder; nếu driver được cấu hình sai, merge có thể ghi đè nhánh không mong muốn. Thiết lập mẫu một lần với repository thử và kiểm tra kết quả trước khi đưa vào team.

### Khi nào nên giải quyết thủ công?

- Hai nhánh cùng thay hierarchy/phần tử gốc theo ý nghĩa trái nhau.
- Một branch xóa component, branch kia thêm override vào component đó.
- Xung đột GUID/import settings.
- Binary asset cùng được chỉnh hai phiên bản.
- Serialized reference đã mất do chuyển asset không giữ `.meta`.
- Merge thành công về văn bản nhưng **gameplay sau merge sai**.

Smart Merge không phải cơ chế “auto choose correct design”. Nhiều vấn đề cần **quyết định của người phụ trách nội dung**.

## 13. Làm việc theo nhánh và PR để tránh merge cuối tuần

Quy trình có thể áp dụng với Git hoặc dịch vụ VCS tương đương.

### Trước khi sửa

1. Đồng bộ branch mục tiêu và **mở project trên Unity Editor version thống nhất**.
2. Xem bảng ownership: file scene/prefab/config nào đang có người sửa?
3. Nếu định đổi một asset dùng chung, **báo trước trong ticket/PR draft** và xác định người chịu trách nhiệm.
4. Với binary asset cần lock, lấy khóa theo quy trình.
5. Chỉ sửa tập file cần thiết, không mở/saving hàng loạt scene nếu không cần.
6. Với thay đổi ảnh hưởng hierarchy hoặc serialized fields, xác định variants/scenes phụ thuộc.

### Khi hoàn thành một thay đổi

1. Save scene/prefab và thoát Play Mode nếu cần.
2. Kiểm tra `git diff --stat` và diff của `.meta`; loại những thay đổi không chủ đích.
3. Đảm bảo tài nguyên mới có đúng `.meta` và không để mất GUID cũ.
4. Chạy ít nhất **compile + smoke test scene** liên quan trước commit.
5. Commit nhỏ theo mục đích; tránh gộp rewrite serialization với gameplay fix.
6. Đẩy PR sớm; để owner khác biết mình đang sửa vùng nào.
7. Review cả **runtime behavior và serialized overrides**, không chỉ code.
8. Merge khi CI và checks required đạt, rồi tiếp tục test tích hợp.

### Thông tin cần có trong PR

| Mục | Câu hỏi review |
| --- | --- |
| Intent | Thay đổi hành vi/nội dung nào và vì sao? |
| Touched assets | Những scene/prefab/meta/config nào bị ảnh hưởng? |
| Ownership | Chủ sở hữu vùng nào đã xem? |
| GUID/import | Có move/rename và giữ GUID không? |
| Overrides | Base/variants/instances có thay đổi ngoài ý định? |
| Runtime references | Các nơi dùng asset có còn đúng không? |
| Target platforms | Android/iOS/desktop có khác nhau không? |
| Tests | Đã mở scene, Play Mode, build/smoke tới đâu? |
| Screenshots | Có ảnh Inspector/scene/runtime trước–sau không? |
| Rollback | Nếu lỗi, revert được mà không làm hỏng data không? |

PR được review sớm và nhỏ thường dễ giải quyết hơn một branch sống nhiều tuần rồi thay 20 scene trong một lượt merge.

## 14. Editor C# audit: tìm prefab thiếu script trước khi merge

Một lỗi hay xuất hiện sau refactor là prefab có **Missing Mono Script**: C# class bị xóa, namespace/assembly đổi hoặc serialized reference không còn resolve. Unity có thể hiển thị “Missing (Mono Script)” trong Inspector, nhưng một kho lớn có nhiều prefab khó kiểm tra thủ công.

Đoạn sau là **Editor-only** và **read-only**: quét prefab assets trong `Assets/Game`, mở nội dung prefab tạm thời để đếm missing scripts, **không tự sửa prefab hoặc GUID**. Để dùng, đặt vào `Assets/Editor/CollaborationPrefabAudit.cs` **trong dự án thực khi triển khai**, và điều chỉnh search root.

```csharp
#if UNITY_EDITOR
using System;
using UnityEditor;
using UnityEngine;

public static class CollaborationPrefabAudit
{
    private const string SearchRoot = "Assets/Game";

    [MenuItem(
        "Tools/Collaboration/Audit Prefabs For Missing Scripts")]
    public static void RunChecked()
    {
        string[] guids = AssetDatabase.FindAssets(
            "t:Prefab",
            new[] { SearchRoot });

        int checkedPrefabs = 0;
        int missingScriptSlots = 0;

        foreach (string guid in guids)
        {
            string path =
                AssetDatabase.GUIDToAssetPath(guid);

            if (!path.EndsWith(
                ".prefab",
                StringComparison.OrdinalIgnoreCase))
                continue;

            GameObject root = null;

            try
            {
                root = PrefabUtility.LoadPrefabContents(path);
                checkedPrefabs++;

                Transform[] transforms =
                    root.GetComponentsInChildren<Transform>(true);

                foreach (Transform transform in transforms)
                {
                    int missing =
                        GameObjectUtility
                            .GetMonoBehavioursWithMissingScriptCount(
                                transform.gameObject);

                    if (missing <= 0)
                        continue;

                    missingScriptSlots += missing;

                    // Chỉ log path nội bộ + object name;
                    // không đọc user data hay secrets.
                    Debug.LogError(
                        "[PREFAB-AUDIT] " + path +
                        " : " + transform.name +
                        " has " + missing +
                        " missing script slots.");
                }
            }
            finally
            {
                if (root != null)
                    PrefabUtility.UnloadPrefabContents(root);
            }
        }

        Debug.Log(
            "[PREFAB-AUDIT] Prefabs checked=" +
            checkedPrefabs +
            ", missing script slots=" +
            missingScriptSlots);

        if (missingScriptSlots > 0)
        {
            throw new InvalidOperationException(
                "Prefab audit failed: missing scripts found.");
        }
    }
}
#endif
```

### Vì sao cách này giúp giảm xung đột?

Một branch đổi `EnemyController.cs`, branch khác vẫn giữ prefab reference cũ. Git có thể merge bình thường, nhưng **CI chạy audit sau merge** phát hiện prefab chứa missing script trước khi đi xa hơn tới build phát hành.

### Giới hạn kỹ thuật và bảo mật

- API `PrefabUtility.LoadPrefabContents` và `GameObjectUtility.GetMonoBehavioursWithMissingScriptCount` thuộc **UnityEditor**, không được có trong Player. Đặt script trong Editor folder/assembly.
- Mẫu quét **prefab assets dưới `Assets/Game`**; không quét scene, Addressables bundles remote, imported model internals hoặc prefab ngoài search root nếu chúng không được tìm thấy. Muốn audit thêm cần mở rộng có kiểm soát.
- Prefab variants/nested prefabs được mở theo API, nhưng một kết quả `0 missing scripts` **không chứng minh overrides/logic hợp lệ**.
- Có thể tốn thời gian trên repository lớn; chạy trong CI/pre-merge, không trong `Update` hay mỗi lần người chơi vào game.
- Trong dự án có tên asset/object nhạy cảm, hạn chế việc log path; đừng gửi toàn bộ repository names lên hệ analytics công khai.
- Nếu API khác theo Unity version, điều chỉnh từ documentation/IDE của phiên bản thực. Không biến ví dụ thành lý do nâng Editor không có kế hoạch.
- **Không tự động remove missing scripts**: có thể làm mất serialized data cần khôi phục từ branch cũ.
- Một test fail phải được xem xét bởi người có quyền thay đổi prefab; không chỉ bỏ qua check để CI xanh.

## 15. Cấu hình CI: thêm “asset-integrity gate”, không chỉ kiểm tra C#

Với Unity, một PR có thể compile sạch nhưng scene/prefab vẫn bị lỗi sau merge. CI cần nhiều lớp phù hợp.

```mermaid
flowchart TD
    A["PR / Merge Request"] --> B["Pinned Unity + packages + LFS checkout"]
    B --> C["Import / compile"]
    C --> D["Editor test suite"]
    D --> E["Prefab/asset integrity audit"]
    E --> F["PlayMode/integration tests"]
    F --> G["Target build + BuildReport"]
    G --> H["Smoke/device QA theo policy"]
    H --> I["Ready for merge/release gate"]
```

### Ví dụ các lệnh chạy trong CI

```bash
# Ví dụ minh họa: thay UNITY_EDITOR, project path,
# work directory, credentials và artifacts location.

"$UNITY_EDITOR" \
  -batchmode -nographics -quit \
  -projectPath "/ci/GameUnity" \
  -runTests -testPlatform EditMode \
  -testResults "/ci/artifacts/editmode-results.xml" \
  -logFile "/ci/artifacts/editmode.log"

"$UNITY_EDITOR" \
  -batchmode -nographics -quit \
  -projectPath "/ci/GameUnity" \
  -executeMethod CollaborationPrefabAudit.RunChecked \
  -logFile "/ci/artifacts/prefab-audit.log"
```

Đây là **mẫu lệnh**, không có nghĩa hệ đang triển khai CI thật. Unity executable, license activation, package registry credentials và build support modules phụ thuộc môi trường runner và phiên bản.

### Những lưu ý khi thực thi

1. **Không chạy hai Editor trên cùng workspace/Library** đồng thời, dễ gây import/cache conflict. Dùng workspace độc lập hoặc tuần tự.
2. Đảm bảo runner checkout **Git LFS objects** đầy đủ; không chỉ pointer.
3. Khóa Unity Editor version và packages/manifest/lock để giảm reserialization không chủ đích.
4. Fail pipeline khi **Editor compile lỗi, tests fail, audit throw hoặc BuildReport báo Failed**.
5. Kiểm tra exit code và test result file cùng log; nếu file result không được tạo, xem như **không có bằng chứng PASS**.
6. `-nographics` không phù hợp cho mọi render/graphics test; chọn runner/device/virtual display theo khả năng target.
7. Build target/platform tests cần build support và toolchain tương ứng.
8. Không in secrets trong Unity Editor log/CI output; cung cấp tokens/license qua secret manager và tối thiểu hóa quyền.
9. Giữ artifacts và **test reports** theo retention policy, không commit hàng nghìn file build vào source repository.
10. Sau merge các PR đụng scene/prefab chung, cần test gameplay thực trên target theo rủi ro, không chỉ xem CI green.

### Quy tắc quan trọng

**CI phát hiện được lỗi mà ta đã định nghĩa cách kiểm tra.** Missing scripts có thể được audit; một viên đạn bắn xuyên tường vì collider bị đổi layer thì cần **PlayMode/integration test hoặc human smoke test**. Không có một pipeline tự động nào đảm bảo mọi thay đổi scene/prefab là đúng về thiết kế.

## 16. Năm tình huống xung đột và cách giải quyết thực tế

### Tình huống A — Hai người sửa cùng `Arena.unity`

An thêm props/lighting, Bình thêm enemy spawn points. Git báo conflict ở Unity YAML.

**Cách làm:** dừng commit mới vào file; thống nhất vùng sở hữu; merge bằng công cụ đã cấu hình hoặc chọn một base an toàn; mở scene kiểm tra **cả props và spawn points**; chạy Play Mode. Về dài hạn, tách `Arena_Environment` và `Arena_Gameplay`.

### Tình huống B — Một người move texture, người khác đổi Sprite settings

An move `Hero.png` và meta; Chi chỉnh slicing/import settings trong `Hero.png.meta` ở path cũ.

**Cách làm:** xác định **cùng GUID** trước/sau, áp import settings lên file tại path mới bằng Inspector, giữ asset/meta pair; kiểm tra HUD/prefab references và target build. Không “merge” bằng cách để hai file .meta cùng GUID ở hai path.

### Tình huống C — Base prefab đổi, variant giữ override cũ

Bình xóa component `OldDamage` trong `BaseEnemy`; An sửa damage value của variant.

**Cách làm:** quyết định thiết kế mới, cập nhật variant có chủ đích, kiểm tra override mapping, missing scripts và giá trị runtime. **Không coi text merge thành công là xong**.

### Tình huống D — Hai artist sửa cùng model nhị phân

An và Chi đều chỉnh `Boss.fbx`. Git không thể hợp nhất hai version binary bằng diff ba chiều thông thường.

**Cách làm:** trước khi sửa, dùng locking hoặc phân công một owner; nếu đã diverge, đưa file sang hai nhánh nội dung tạm, artist quyết định bản cuối/hợp nhất trong DCC tool, xuất lại một asset chính thức; giữ GUID và kiểm tra prefab/Animator references.

### Tình huống E — Thay key Addressables trong khi gameplay thay code

Chi đổi key `vfx/boss-hit`; Bình code vẫn gọi key cũ. Merge sạch, build compile sạch, nhưng runtime load thất bại.

**Cách làm:** tạo migration/alias hoặc cập nhật callers cùng một PR, build catalog/content đúng revision, chạy runtime asset-load test. Tách “thay tên hiển thị” khỏi “thay stable address” trong quy trình review.

## 17. Ma trận kiểm thử cộng tác và CI: CO-01 đến CO-24

Tạo một sandbox project có `Arena_Composition`, `Arena_Environment`, `Arena_Gameplay`, `Arena_UI`; ít nhất một prefab gốc, một variant, một ScriptableObject config, một texture có `.meta` và một binary asset được quản lý theo VCS. Các bài tạo xung đột chỉ làm **trong branch/sandbox đã được cho phép**, không phá nhánh production.

| Mã | Thử nghiệm | Kết quả mong đợi |
| --- | --- | --- |
| **CO-01** | Kiểm tra Force Text và meta tracking | Unity YAML diff xem được, `.meta` không bị ignore |
| **CO-02** | Commit scene, prefab, package settings | Asset và metadata đúng, không đưa Library/Temp |
| **CO-03** | Rename asset trong Unity Project window | GUID giữ nguyên, references còn hoạt động |
| **CO-04** | Move bằng file system nhưng quên meta trong sandbox | Phát hiện Missing reference, biết cách khôi phục |
| **CO-05** | Branch A/B sửa khác scene | Merge độc lập, composition chạy đúng |
| **CO-06** | Hai branch sửa cùng scene | Conflict được phân loại và giải quyết có review |
| **CO-07** | Load additive scenes, unload/reload | Không duplicate managers/event listeners |
| **CO-08** | Scene UI mất sau unload | Không giữ cross-scene reference tới object destroyed |
| **CO-09** | Base prefab thay default | Variants và instances nhận đúng giá trị theo overrides |
| **CO-10** | Variant thay riêng một field | Base không bị sửa ngoài ý định |
| **CO-11** | Thử Apply/Revert override trong sandbox | Hiểu phạm vi thay đổi và có thể phục hồi |
| **CO-12** | Refactor component trong prefab | Audit phát hiện missing scripts nếu có |
| **CO-13** | Hai người sửa cùng `GameBalance` | Có owner/split config và test nghiệp vụ |
| **CO-14** | Import texture trên Android/Desktop | Settings per-platform đúng sau merge |
| **CO-15** | Thay binary asset có Git LFS/lock | Không mất version, host hỗ trợ locking nếu sử dụng |
| **CO-16** | Git LFS checkout trên CI runner | Asset import được, không chỉ còn pointer |
| **CO-17** | Thử UnityYAMLMerge trên repo sandbox | Có diff/exit behavior đúng, không silent data loss |
| **CO-18** | Merge đổi Addressables key | Caller/content catalog đồng bộ, load được trên Player |
| **CO-19** | Scene/prefab mở bằng Unity version khác | Nhận biết reserialization noise, không merge bừa |
| **CO-20** | PR có missing Mono Script | CI asset audit fail rõ, không auto-remove |
| **CO-21** | PR compile và EditMode test | Có reports, fail đúng khi lỗi |
| **CO-22** | PR thay collider/layers nhưng compile pass | Integration/PlayMode test hoặc smoke phát hiện sai |
| **CO-23** | Merge hai PR rồi build target | Scene/prefab/asset references và runtime đều đúng |
| **CO-24** | Release-like Player trên thiết bị đích | Không lỗi liên quan merge, gameplay chạy ổn |

Đánh dấu **PASS / FAIL / BLOCKED / NOT RUN** có căn cứ. Không có CI runner, host có file locking hoặc Player device thì các ca tương ứng **không thể được báo PASS chỉ bằng lý thuyết**.

### Bằng chứng cần lưu

- Unity/Package versions và source revision.
- Danh sách scene/prefab/meta bị chạm và owner của thay đổi.
- Diff/merge strategy, file nào phải quyết định thủ công.
- Before/after GUID hoặc asset path khi move/rename.
- Ảnh Prefab Overrides/Hierarchy khi thay thiết kế.
- Editor compile/test, asset audit và BuildReport.
- Player smoke/device results ở những môi trường thật.
- Không đưa secrets, credentials, thông tin người chơi vào logs.

## 18. Bài tập nhóm: giảm xung đột mà không mất tính đúng đắn

### Đề bài

Một nhóm 4 người tạo game hành động 3D bằng Unity:

- An: môi trường `Arena` và ánh sáng.
- Bình: Player, enemies, spawn, vật lý.
- Chi: UI/HUD và âm thanh.
- Dũng: integrator, quản lý build và CI.

Ban đầu cả ba người đầu đều chỉnh `Arena.unity` và các prefab trong scene; Dũng thường merge vào cuối tuần. Trong **12 PR đầu**, có **8 PR đụng trực tiếp `Arena.unity`**, và **6 PR phải giải quyết thủ công conflict liên quan scene**. Nhóm sau đó chia `Arena` thành composition/environment/gameplay/UI scenes, đưa config theo owner, dùng prefab variants và quy trình PR nhỏ. Trong **12 PR tiếp theo**, có **2 PR đụng `Arena_Composition.unity`**, và **1 PR cần giải quyết thủ công conflict liên quan composition**.

Lưu ý: đây là **hai giai đoạn dữ liệu giả định**, không phải thí nghiệm có nhóm đối chứng. Độ khó công việc, số lượng người sửa và phạm vi PR có thể khác.

### Nhiệm vụ

1. Vẽ bảng ownership phù hợp với An, Bình, Chi, Dũng.
2. Đề xuất cấu trúc scenes/prefabs/config khiến người làm môi trường và người làm gameplay **không phải sửa cùng file mặc định**.
3. Giải thích khi nào nên dùng **nested prefab** và khi nào dùng **variant**.
4. Nêu ba lỗi “merge sạch” vẫn có thể gây hỏng runtime.
5. Giải thích quy tắc move `Hero.png` và `Hero.png.meta` để bảo toàn GUID.
6. Cấu hình khái niệm `.gitignore`/`.gitattributes`: phần nào là Unity YAML, phần nào binary/LFS; vì sao cần kiểm tra merge driver?
7. Mô tả một quy trình giải quyết conflict khi base prefab đổi component nhưng variant override vẫn tồn tại.
8. Tạo `CollaborationPrefabAudit` trong **một project thử** và chạy khi tạo lỗi Missing Script có chủ đích.
9. Lập một CI gate tối thiểu gồm compile, EditMode tests, asset audit và build.
10. Tính tỷ lệ PR phải giải quyết thủ công trong hai giai đoạn **theo toàn bộ 12 PR của mỗi giai đoạn**.
11. Tính tỷ lệ PR chạm file composition/scene chung ở từng giai đoạn.
12. Nếu chỉ xét PR có chạm file scene chung, tính tỷ lệ phải giải quyết thủ công từng giai đoạn; giải thích vì sao mẫu số nhỏ làm kết luận kém chắc chắn.
13. Nêu lý do không được suy “kiến trúc mới chắc chắn giảm 83% lỗi” từ dữ liệu này.
14. Chọn ít nhất 10 ca trong CO-01–CO-24, thiết lập trạng thái và evidence cần thu.

### Đáp án tự đối chiếu

**A. Phân chia trách nhiệm hợp lý**

- An sở hữu `Arena_Environment.unity`, art prefabs và lighting.
- Bình sở hữu `Arena_Gameplay.unity`, player/enemy prefabs, scripts và movement/spawn rules.
- Chi sở hữu `Arena_UI.unity`, HUD prefabs và audio assets.
- Dũng sở hữu `Arena_Composition.unity`, Bootstrap, build configuration và CI gates.
- Config chung có owner theo domain; thay đổi cross-domain cần PR review.

**B. Tỷ lệ PR cần giải quyết thủ công theo toàn bộ PR**

Trước:

\[
\frac{6}{12}\times100\%=50\%
\]

Sau:

\[
\frac{1}{12}\times100\%\approx8{,}33\%
\]

Giảm **41,67 điểm phần trăm** ở hai mẫu giả định. Không suy đây là mức giảm chắc chắn trong toàn bộ công việc của nhóm.

**C. Tỷ lệ PR chạm file chung**

Trước:

\[
\frac{8}{12}\times100\%\approx66{,}67\%
\]

Sau:

\[
\frac{2}{12}\times100\%\approx16{,}67\%
\]

Điều này cho thấy việc phân chia trách nhiệm có thể **giảm tần suất chạm cùng file** trong ví dụ, nhưng chưa kết luận toàn bộ lỗi runtime đã giảm.

**D. Tỷ lệ conflict thủ công trong PR đã chạm file chung**

Trước:

\[
\frac{6}{8}\times100\%=75\%
\]

Sau:

\[
\frac{1}{2}\times100\%=50\%
\]

Mẫu sau chỉ có **2 PR**, nên tỷ lệ 50% rất thiếu ổn định; một PR nữa có thể thay kết quả nhiều. Đừng đánh đồng 50% với 8,33% vì **mẫu số khác**.

**E. Vì sao vẫn cần QA sau merge?**

Vì merge tool kiểm soát cấu trúc text, không bảo đảm prefab overrides, GUID references, collider layers, scene loading, animation bindings hoặc Addressables keys còn đúng. Phải mở nội dung trong Unity và kiểm tra hành vi thực.

**F. Bảo toàn GUID**

Move/rename cả asset và `.meta` (ưu tiên qua Unity Project window), không tự tạo meta mới. Khi có duplicate/missing GUID, khôi phục từ commit đáng tin, kiểm tra references và importer settings.

**G. CI tối thiểu**

Unity version/packages locked → compile → EditMode tests → prefab missing-scripts audit → PlayMode/integration tests → target build + BuildReport → release/device smoke theo rủi ro. LFS checkout/merge driver phải hoạt động trên runner thật.

**H. Kết luận được phép từ dữ liệu**

Có thể nói trong dữ liệu giả định **số PR cần xử lý thủ công giảm từ 6/12 xuống 1/12**, đồng thời số PR chạm file chung giảm từ 8/12 xuống 2/12. Không thể chứng minh quan hệ nhân quả chỉ bằng hai giai đoạn vì PR scope và team workload có thể khác; cần theo dõi nhiều kỳ và **đo cả semantic regressions, thời gian review và lỗi sau merge**.

## 19. Ghi nhớ

- **Giảm xung đột bằng thiết kế ownership trước, dùng merge tool sau.** Không để mọi người sửa cùng một monolithic scene khi có thể chia hợp lý.
- **Unity asset và `.meta` đi thành cặp**; GUID ổn định bảo vệ prefab/scene references.
- **Force Text + versioned meta** giúp diff/merge, nhưng không tự đảm bảo đúng hành vi.
- **Scene additive/composition** giúp tách vùng chỉnh sửa; phải quản lý lifecycle, dependencies và scene readiness.
- **Prefab gốc, nested, variant và instance overrides** có phạm vi ảnh hưởng khác nhau. Apply/Revert phải được review.
- **ScriptableObject config theo domain** giảm va chạm vào một asset cấu hình khổng lồ, nhưng vẫn cần ownership.
- **Binary art/audio/models cần chiến lược LFS/locking**; không thể text-merge tùy ý.
- **UnityYAMLMerge là công cụ hỗ trợ**, không thay việc mở scene/prefab và kiểm tra kết quả sau merge.
- **PR nhỏ, thường xuyên và có bảng thay đổi asset** giúp team phối hợp tốt hơn một branch dài ngày.
- **CI nên kiểm tra asset integrity**, không chỉ C# compile; missing script, thiếu catalog, sai reference vẫn có thể xuất hiện.
- **Bản merge xanh không bảo đảm game chạy đúng trên thiết bị đích**; cần PlayMode/integration và Player smoke theo rủi ro.
- **Đo đúng tỷ lệ và mẫu số**: số conflicts được Git phát hiện không phản ánh hết semantic conflicts hoặc mất dữ liệu.

Câu hỏi cần hỏi trước mỗi thay đổi Unity dùng chung là: **“Ai sở hữu nguồn dữ liệu này, những scene/prefab/variants nào phụ thuộc vào nó, GUID và overrides có được bảo toàn không, và sau merge ta sẽ chứng minh hành vi của game vẫn đúng bằng cách nào?”** Khi tổ chức quyền sửa, chia tài nguyên theo trách nhiệm và đặt các bước kiểm tra trong CI, nhóm **GAME_UNITY** có thể cộng tác nhanh hơn mà không đánh đổi sự ổn định của bản dựng trên thiết bị đích.
