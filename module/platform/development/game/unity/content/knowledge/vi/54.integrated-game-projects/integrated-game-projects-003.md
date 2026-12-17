# Tổ chức màn chơi bằng scene, prefab variant và dữ liệu ScriptableObject trong Unity

Khi làm một màn chơi Unity đầu tiên, bạn có thể đặt mọi thứ vào một Scene: nhân vật, quái, thông số máu, cổng chuyển màn và script tải Scene tiếp theo. Nhưng khi game có ba màn, hai loại quái và nhiều biến thể địa hình, cách làm này nhanh chóng sinh lỗi: sửa máu quái ở một Scene nhưng quên Scene khác, hai prefab copy không đồng bộ, cổng lưu nhầm build index, hoặc tăng độ khó bằng cách **ghi trực tiếp vào ScriptableObject** khiến cấu hình bị thay đổi ngoài ý muốn.

Bài thực hành tổng hợp này xây một lát cắt của game **ForestRunner**, thuộc module **GAME_UNITY** — phát triển và phát hành trò chơi Unity bằng Scene, GameObject/prefab, C# và MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Người chơi đi qua **Rừng → Hang → Đấu trùm**; mỗi Scene có bố cục riêng, kẻ địch được tạo từ **Prefab Variants**, còn dữ liệu số lượng đợt quái, đường chuyển màn và thuộc tính quái nằm trong **ScriptableObject assets**. Một session manager chịu trách nhiệm chuyển Scene và tách **runtime state** khỏi cấu hình.

Bài dùng **SceneManager.LoadSceneAsync** với chế độ **Single**, một người chơi, các kẻ địch được đặt bằng các điểm spawn có ID; không triển khai networking, Addressables, save/cloud hay một hệ thống combat hoàn chỉnh. Những thứ này có thể tích hợp sau khi ranh giới ownership rõ ràng. Các ví dụ C# sử dụng API Unity thường thấy trong các bản LTS; tên menu Build Settings/Build Profiles và API tìm Scene có thể khác theo phiên bản. **Mã trong bài là mẫu để người học đặt vào Project và kiểm tra**, không phải kết quả đã biên dịch hoặc chạy Unity Test Runner.

## 1. Kết quả học tập và định nghĩa hoàn thành

Sau bài này, bạn có thể:

1. Chỉ ra dữ liệu thuộc **Scene**, **Prefab/Prefab Variant**, **ScriptableObject** và **runtime session** mà không tạo nhiều nguồn sự thật.
2. Tạo **Prefab Variant** từ một prefab gốc, chỉ override phần khác nhau và hiểu ảnh hưởng của thao tác Apply/Revert.
3. Tạo `EnemyArchetypeSO`, `LevelDefinitionSO` và `LevelCatalogSO` bằng `CreateAssetMenu` để cấu hình nhiều màn theo dữ liệu.
4. Ánh xạ `levelKey` ổn định sang Scene bằng catalog, tránh dùng `Scene.buildIndex` làm ID lâu dài.
5. Dùng `SpawnMarker` trong từng Scene để đưa kẻ địch từ prefab variant vào đúng vị trí.
6. Tách **máu của từng EnemyActor** khỏi tài sản `EnemyArchetypeSO` được nhiều instance cùng tham chiếu.
7. Xây `LevelSessionManager` giữ phiên chơi qua Scene, tải bằng `SceneManager.LoadSceneAsync`, khởi tạo màn và chỉ mở input khi mọi bước chính đã xong.
8. Dùng `ExitPortal` chuyển màn khi điều kiện hoàn thành đạt, chống chuyển hai lần do nhiều Collider/triggers.
9. Chạy **EditMode NUnit** cho policy thuần C# và thiết kế ma trận thử **PlayMode/Player** cho liên kết Scene/prefab/data thực.

**Tiêu chí hoàn thành workshop:** bấm Play trong Bootstrap → vào `forest_01`, spawn hai Scout và một Brute đúng vị trí; đánh bại tất cả → mở cổng sang `cave_02`; dữ liệu Scene/biến thể khác mà code chuyển màn không cần sửa; không có quái nhân đôi, không sửa asset dữ liệu khi mất máu, và không chuyển Scene hai lần vì trigger lặp.

## 2. Bốn nơi lưu thông tin — bốn trách nhiệm khác nhau

| Thành phần | Nên chứa | Không nên chứa |
| --- | --- | --- |
| **Scene (`.unity`)** | Địa hình, ánh sáng, Camera, NavMesh, điểm spawn, cổng thoát, bố cục UI/Audio, Scene-owned objects. | Bản sao code chuyển màn ở nhiều nơi; stat quái hardcode độc lập; ID dựa trên build index. |
| **Prefab gốc** | Các component dùng chung: Collider, Rigidbody/NavMeshAgent phù hợp, EnemyActor, animation hooks, VFX slots. | Mọi chi tiết duy nhất của từng màn hoặc copy cấu hình màn vào prefab. |
| **Prefab Variant** | Override **hình dáng, collider, animation/controller, visual và liên kết archetype** của Scout/Brute. | Một bản copy prefab không còn quan hệ với gốc; script tương tự nhưng tên khác. |
| **ScriptableObject assets** | Định nghĩa **đọc như dữ liệu gốc**: enemy stats, level metadata, spawn plan, chuỗi màn. | HP hiện tại, số mạng trong lượt chơi, kill count từng phiên, các giá trị sẽ mutate khi Player đang chạy. |
| **Runtime state (C# trong session/actor)** | Current HP, số kẻ địch còn sống, level hiện tại, loading/ready, tiến trình phiên chơi. | Quy tắc cân bằng cố định của mọi prefab; thông tin level asset cần sửa bằng tay. |

**Mô hình xử lý:**

~~~text
                         SO: LevelCatalog
                         /       |       \
                 LevelDefinition A, B, C (data)
                        |           |
                        v           v
                  sceneName      spawn plan
                        |           |
                        v           v
      Scene ForestNorth        Prefab Variant Scout/Brute
      + SceneLevelRoot         \        /
      + SpawnMarker(s)          EnemyActor (base behavior)
      + Player + ExitPortal         |
                        \          v
                         \--- Runtime Enemy HP
                                   |
                            OnDied event
                                   |
                           LevelRoot remaining
                                   |
                           ExitPortal / Session
                                   |
                     SceneManager.LoadSceneAsync
~~~

### 2.1. Cùng dữ liệu, nhiều Scene — không nhân đôi cấu hình

Giả sử Scout có `maxHealth=30`, `moveSpeed=3.5` và `contactDamage=5`. Nếu để ba giá trị trong một `EnemyArchetypeSO`, tất cả Scout dùng asset đó thấy cùng cấu hình; khi cân bằng gameplay, designer thay ở **một chỗ**. Nhưng **currentHealth=17`** sau khi Scout bị đánh phải là **giá trị trên instance EnemyActor**, không được ghi vào asset dùng chung.

Tương tự, `forest_01` có 3 quái và `cave_02` có 4 quái là **dữ liệu màn**; vị trí spawn cụ thể như `west_entrance` hoặc `upper_ledge` là **dấu mốc trong Scene**, vì chỉ Scene biết thế giới hình học thực.

### 2.2. Tránh ba loại liên kết nguy hiểm

- **Copy nguyên prefab** rồi sửa từng bản: mỗi bản có thể mất cập nhật Collider/animation bugfix từ gốc. Dùng **Prefab Variant** khi hành vi nền giống nhau.
- **Đặt tọa độ spawn trong ScriptableObject** bằng world positions bất biến: sau khi level designer dời địa hình, vị trí cũ dễ nằm trong tường. Dùng **marker ID → Transform trong Scene**.
- **Ghi trực tiếp SO lúc chạy** (`archetype.maxHealth -= damage` hoặc `level.spawnCount++`): mọi instance dùng asset chịu ảnh hưởng, và trong Editor thay đổi có thể làm bẩn asset. Giữ runtime state trong object/session; SO làm nguồn cấu hình.

## 3. Đề bài dự án tích hợp ForestRunner

### 3.1. Bảng màn và luồng

| `levelKey` | Scene file | Mục tiêu | `nextLevelKey` | Quái theo cấu hình |
| --- | --- | --- | --- | --- |
| `forest_01` | `ForestNorth` | Đánh bại 3 kẻ địch rồi qua cổng. | `cave_02` | `2 × Scout` + `1 × Brute`. |
| `cave_02` | `CaveEntrance` | Đánh bại 4 kẻ địch rồi qua cổng. | `boss_03` | `3 × Scout` + `1 × Brute`. |
| `boss_03` | `BossArena` | Đánh bại 1 Boss để kết thúc demo. | Rỗng — màn cuối. | `1 × Boss`. |

Mọi ID ở bảng là **ID kỹ thuật mẫu**; tên người chơi thấy có thể địa phương hóa riêng. **Không** dùng `Build Settings` index `1, 2, 3` làm `levelKey` vì thứ tự Scene có thể thay khi thêm Tutorial/Menu.

### 3.2. Một cây thư mục gợi ý

~~~text
Assets/
  _Game/
    Scenes/
      Bootstrap.unity
      ForestNorth.unity
      CaveEntrance.unity
      BossArena.unity
    Prefabs/
      Enemies/
        Enemy_Base.prefab
        Enemy_Scout.variant.prefab     (Prefab Variant asset)
        Enemy_Brute.variant.prefab
        Enemy_Boss.variant.prefab
      Level/
        ExitPortal.prefab
    Data/
      Enemies/
        Enemy_ScoutStats.asset
        Enemy_BruteStats.asset
        Enemy_BossStats.asset
      Levels/
        Level_Forest.asset
        Level_Cave.asset
        Level_Boss.asset
        LevelCatalog.asset
    Scripts/
      Data/
      Runtime/
      Tests/
    Materials/
    Audio/
~~~

Đây là **sơ đồ để thực hành**, không phải yêu cầu worker tạo các file trên trong repository. Với Unity, asset `.meta` đi kèm phải được version control, đồng thời Project Settings nên dùng **Visible Meta Files** và **Force Text** theo quy trình cộng tác nhóm. Các tham chiếu prefab/SO/Scene dựa vào GUID từ `.meta` sẽ dễ bảo toàn khi di chuyển asset qua Unity Editor thay vì copy file bên ngoài.

### 3.3. Các ràng buộc thiết kế

1. **Bootstrap** là Scene đầu tiên trong build để giữ `LevelSessionManager`. Các Scene gameplay không tự tạo một session manager thứ hai.
2. Mỗi Scene gameplay có **đúng một `SceneLevelRoot`** cùng `levelKey` như `LevelDefinitionSO`.
3. Mỗi `SpawnMarker.markerId` trong một Scene phải duy nhất; mỗi `SpawnEntry.markerId` phải tìm được chính xác một marker.
4. `LevelDefinitionSO` chứa refs tới **Prefab Variant có EnemyActor**, không dùng string path để Instantiate.
5. `EnemyArchetypeSO` được đọc, không ghi HP runtime; spawn count và kill count runtime cũng không ghi ngược vào level asset.
6. Chỉ được chuyển màn khi mục tiêu đạt, có `nextLevelKey` hợp lệ và session **không đang tải**.
7. Lỗi cấu hình phải **fail closed**: giữ input/gameplay bị khóa và hiển thị đường quay lại menu; không tự spawn một prefab/Scene ngẫu nhiên.

## 4. Prefab gốc và Prefab Variant khác nhau ở đâu?

Một **Prefab Asset** là mẫu GameObject có hierarchy và serialized components. **Prefab Variant** kế thừa từ prefab gốc, đồng thời lưu **overrides** có chủ đích. Nó vẫn có quan hệ với base; chỉnh phần chung ở base có thể lan tới variants không override thuộc tính đó.

### 4.1. Tạo bằng Editor

1. Tạo `Enemy_Base` trong Scene với `EnemyActor`, Collider và visual placeholder, cấu hình Rigidbody hoặc NavMeshAgent đúng cơ chế di chuyển dự án.
2. Kéo vào Project để tạo `Enemy_Base.prefab`; sửa base từ **Prefab Mode**.
3. Trong Project window, chọn base prefab và tạo **Prefab Variant** bằng thao tác được phiên bản Editor hỗ trợ (thường qua menu chuột phải **Create → Prefab Variant**).
4. Tạo `Enemy_Scout` variant: mesh/model nhỏ, material xanh, collider tương ứng và tham chiếu `Enemy_ScoutStats`.
5. Tạo `Enemy_Brute` variant: mesh/model lớn, material đỏ, collider tương ứng và `Enemy_BruteStats`.
6. Tạo `Enemy_Boss` variant nếu hành vi chung đủ tương thích. Nếu boss có hệ AI/animation khác hoàn toàn, cân nhắc **base prefab riêng hoặc composition** thay vì ép nó kế thừa cấu trúc không phù hợp.
7. Kéo **variant prefab assets** vào `LevelDefinitionSO.Spawns`, không kéo prefab instance từ Scene.

**Apply/Revert cần phân biệt:**

| Thao tác | Tác động | Cần tránh |
| --- | --- | --- |
| Sửa base prefab | Thay phần kế thừa của nhiều variant. | Vô tình đổi Collider chung làm Brute clip địa hình. |
| Override field ở Variant | Chỉ variant đó có giá trị khác base. | Override quá nhiều khiến việc sửa base không còn tác dụng. |
| Revert override | Quay về giá trị base. | Xóa cấu hình model/stats quan trọng của variant mà không kiểm. |
| Apply instance override lên asset | Có thể ghi thay đổi vào prefab/variant asset tùy đích. | Bấm Apply lên **base** trong khi chỉ muốn sửa một Scene instance. |
| Prefab instance override trong Scene | Chỉ instance ở Scene có khác biệt. | Lạm dụng đến mức không còn biết dữ liệu chuẩn nằm ở đâu. |

**Nguyên tắc:** cấu trúc/hành vi chung ở base, khác biệt art/collider/animation hoặc tham chiếu archetype ở variant, số lượng và nơi xuất hiện ở **LevelDefinitionSO + SpawnMarker**. Không giữ `maxHealth=30` ở cả `EnemyActor` field, Prefab Variant và SO rồi để ba nơi tranh nhau làm nguồn chuẩn.

## 5. ScriptableObject số liệu: `EnemyArchetypeSO`

Một ScriptableObject là **asset dữ liệu**, không phải GameObject trong Scene. Nó phù hợp cho cấu hình chia sẻ nhiều instance. Ví dụ `EnemyArchetypeSO.cs`:

~~~csharp
using UnityEngine;

[CreateAssetMenu(
    menuName = "GAME_UNITY/Enemies/Archetype",
    fileName = "EnemyArchetype")]
public sealed class EnemyArchetypeSO : ScriptableObject
{
    [SerializeField] private string archetypeId;
    [SerializeField, Min(1)] private int maxHealth = 30;
    [SerializeField, Min(0f)] private float moveSpeed = 3.5f;
    [SerializeField, Min(0)] private int contactDamage = 5;

    public string ArchetypeId => archetypeId;
    public int MaxHealth => maxHealth;
    public float MoveSpeed => moveSpeed;
    public int ContactDamage => contactDamage;
}
~~~

Số liệu ví dụ:

| Asset | `archetypeId` | `maxHealth` | `moveSpeed` | `contactDamage` |
| --- | --- | ---: | ---: | ---: |
| `Enemy_ScoutStats` | `scout` | 30 | 3,5 | 5 |
| `Enemy_BruteStats` | `brute` | 100 | 1,5 | 12 |
| `Enemy_BossStats` | `boss` | 250 | 2,0 | 20 |

### 5.1. Data asset không phải singleton trạng thái

Hai EnemyActor cùng dùng `Enemy_ScoutStats.asset` sẽ có **cùng maxHealth=30** nhưng **mỗi actor có currentHealth riêng**. Khi trúng đạn, giảm một field trên EnemyActor; không thay `Enemy_ScoutStats.maxHealth`. Nếu cần buff nhân vật trong session, tính `effectiveSpeed`/`effectiveDamage` trên runtime actor từ base config + buffs, không mutate asset.

**ScriptableObject không tự lưu tiến trình người chơi.** Nó lưu cấu hình được đóng gói trong game. Với inventory, quest flags, defeated enemies, checkpoint hay save slot, dùng state/serialization riêng theo nhu cầu. Nếu game hỗ trợ cân bằng qua server/Remote Config, cần chính sách version/hash/validation; đừng coi một SO trong binary có thể tự cập nhật từ mạng.

## 6. ScriptableObject của màn: `LevelDefinitionSO`

`LevelDefinitionSO` là nơi designer khai báo **màn nào được tải, xuất hiện ở đâu, tạo bao nhiêu kẻ địch từ variant nào và màn tiếp theo là gì**. Đừng để mỗi ExitPortal tự gõ tên Scene tiếp theo: mọi cổng dùng chung chính sách từ level definition.

Tạo `LevelDefinitionSO.cs`:

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public sealed class SpawnEntry
{
    [SerializeField] private string markerId;
    [SerializeField] private EnemyActor prefab;
    [SerializeField, Range(1, 12)] private int count = 1;

    public string MarkerId => markerId;
    public EnemyActor Prefab => prefab;
    public int Count => count;
}

[CreateAssetMenu(
    menuName = "GAME_UNITY/Levels/Definition",
    fileName = "LevelDefinition")]
public sealed class LevelDefinitionSO : ScriptableObject
{
    [SerializeField] private string levelKey;
    [SerializeField] private string sceneName;
    [SerializeField] private string displayName;
    [SerializeField] private string playerEntryMarkerId = "entry";
    [SerializeField] private string nextLevelKey;
    [SerializeField] private SpawnEntry[] spawns;

    public string LevelKey => levelKey;
    public string SceneName => sceneName;
    public string DisplayName => displayName;
    public string PlayerEntryMarkerId => playerEntryMarkerId;
    public string NextLevelKey => nextLevelKey;

    public IReadOnlyList<SpawnEntry> Spawns =>
        spawns ?? Array.Empty<SpawnEntry>();
}
~~~

**Tại sao ScriptableObject tham chiếu prefab variant thay vì tên prefab?** Tham chiếu asset được Unity serialize theo GUID/meta và được include như dependency khi cần; string `"Enemy_Scout"` không tự bảo đảm loader tìm đúng prefab hoặc type của nó. Với hệ nạp theo Addressables, thay bằng `AssetReference` và xử lý async release/reference counting riêng, không trộn đường Instantiate trực tiếp của demo.

### 6.1. Từng field thuộc trách nhiệm nào?

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `LevelKey` | `forest_01` | ID ổn định trong gameplay/session/save. |
| `SceneName` | `ForestNorth` | Tên Scene chính xác Unity phải load. |
| `DisplayName` | `Rừng phía Bắc` | Nhãn hiển thị; có thể thay bằng localization key. |
| `PlayerEntryMarkerId` | `entry` | Anchor đặt người chơi sau khi Scene load. |
| `NextLevelKey` | `cave_02` | ID của level tiếp theo, không phải Scene index. |
| `Spawns[].MarkerId` | `north_gate` | ID đặt trong Scene bằng `SpawnMarker`. |
| `Spawns[].Prefab` | `Enemy_Scout` Prefab Variant | Mẫu kẻ địch cần tạo. |
| `Spawns[].Count` | `2` | Số instance của variant tại marker. |

Giữ `nextLevelKey` **rỗng ở BossArena** để chỉ màn cuối. Nếu level có nhiều cổng rẽ nhánh, mở rộng thành graph transitions có điều kiện thay vì nhét dấu phẩy nhiều IDs vào một field string.

### 6.2. Ví dụ Inspector cho ba assets

| Asset | LevelKey / SceneName | PlayerEntry | Spawns | Next |
| --- | --- | --- | --- | --- |
| `Level_Forest.asset` | `forest_01 / ForestNorth` | `entry` | `north_gate: Scout ×2; west_rock: Brute ×1`. | `cave_02` |
| `Level_Cave.asset` | `cave_02 / CaveEntrance` | `entry` | `lower_tunnel: Scout ×3; stone_arch: Brute ×1`. | `boss_03` |
| `Level_Boss.asset` | `boss_03 / BossArena` | `entry` | `arena_center: Boss ×1`. | Rỗng. |

Đây là dữ kiện **độc lập với tọa độ**: level designer có thể dời GameObject `north_gate` mà không sửa asset `Level_Forest`. Nếu cần ngẫu nhiên hóa số lượng dựa vào độ khó, lưu **base count** trong SO, còn **effective count** tính khi bắt đầu phiên theo difficulty seed/state. Không đổi `SpawnEntry.Count` trực tiếp lúc chơi.

## 7. Danh mục level và quy tắc ID

Để giải quyết `levelKey` sang data/Scene, tạo một `LevelCatalogSO` làm **Scene Catalog logic và nguồn ánh xạ duy nhất**. Nó không tự quản lý tiến trình; nhiệm vụ chỉ tìm định nghĩa theo key.

Tạo `LevelFlowRules.cs` trước, vì quy tắc ID này được dùng cả khi cấu hình và runtime:

~~~csharp
public static class LevelFlowRules
{
    // ID kỹ thuật trong demo: chữ thường ASCII, số, _, -.
    public static bool ValidId(string key)
    {
        if (string.IsNullOrEmpty(key) || key.Length > 64)
            return false;

        foreach (char c in key)
        {
            bool valid =
                (c >= 'a' && c <= 'z') ||
                (c >= '0' && c <= '9') ||
                c == '_' || c == '-';
            if (!valid)
                return false;
        }
        return true;
    }

    // Đây là một điều kiện CẦN. Scene/level lookup và
    // owner approval phải kiểm ở nơi điều phối thực tế.
    public static bool CanAdvance(
        bool ready, bool loading, int enemiesRemaining,
        string nextLevelKey)
    {
        return ready &&
               !loading &&
               enemiesRemaining == 0 &&
               ValidId(nextLevelKey);
    }
}
~~~

**Không dùng tên hiển thị hoặc một localized string làm khóa**. Ví dụ `Rừng phía Bắc` có thể được dịch sang ngôn ngữ khác, còn `forest_01` phải giữ ổn định. Nếu đưa level ID vào save file hoặc remote content, đổi ID cần migration/compatibility, không chỉ đổi text trong Inspector.

Tạo `LevelCatalogSO.cs`:

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[CreateAssetMenu(
    menuName = "GAME_UNITY/Levels/Catalog",
    fileName = "LevelCatalog")]
public sealed class LevelCatalogSO : ScriptableObject
{
    [SerializeField] private LevelDefinitionSO[] levels;

    public IReadOnlyList<LevelDefinitionSO> Levels =>
        levels ?? Array.Empty<LevelDefinitionSO>();

    public bool TryGet(string levelKey,
        out LevelDefinitionSO definition)
    {
        definition = null;
        if (!LevelFlowRules.ValidId(levelKey))
            return false;

        int matches = 0;
        foreach (LevelDefinitionSO level in Levels)
        {
            if (level == null ||
                !string.Equals(level.LevelKey, levelKey,
                    StringComparison.Ordinal))
                continue;

            matches++;
            definition = level;
        }

        // Trùng ID là lỗi cấu hình, không chọn ngẫu nhiên
        // asset đầu tiên hoặc asset cuối cùng.
        return matches == 1;
    }
}
~~~

**Phải kiểm trùng trước build.** Hai LevelDefinition cùng `levelKey="forest_01"` khiến ánh xạ mơ hồ. `TryGet` trả false khi có 0 hoặc hơn 1 kết quả để tránh tự chọn asset sai; pipeline Editor/CI cần làm **preflight báo lỗi rõ asset nào trùng** chứ không đợi người chơi mở menu.

### 7.1. Scene file và levelKey không phải một loại ID

- `levelKey=forest_01` được lưu/tra cứu, không tự đổi khi rename Scene.
- `sceneName=ForestNorth` là tên nạp ở `SceneManager.LoadSceneAsync`.
- Scene `ForestNorth.unity` phải nằm trong danh sách Scene được build theo **Build Settings/Build Profiles** của Unity version đó; đừng nhầm có file Scene trong Assets là Player đã đóng gói nó.
- Nếu hai Scene có cùng tên ở hai folder, nạp theo tên ngắn có thể không đủ rõ; nên đảm bảo tên duy nhất trong dự án workshop, hoặc thiết kế mapping theo Scene path/addressable key và loader tương ứng.
- Khi di chuyển Scene và đổi tên, giữ `levelKey` và cập nhật `sceneName`; kiểm Player đã dùng save cũ nếu tiến trình có lưu `levelKey`.

### 7.2. Preflight của Level Catalog

Trước build, nhóm nên có một Editor validation job rà:

1. `LevelCatalogSO` tham chiếu đủ 3 LevelDefinition, không null và không trùng `LevelKey`.
2. Mỗi `SceneName` tồn tại, **được bật trong Build Profiles/Scene list**, không trùng tên gây load mơ hồ.
3. `NextLevelKey` hoặc rỗng (màn cuối) hoặc resolve chính xác tới level khác; không có vòng lặp tiến trình vô ý.
4. `PlayerEntryMarkerId` và mọi `SpawnEntry.MarkerId` là ID hợp lệ, có đối tượng tương ứng trong Scene.
5. Mỗi `SpawnEntry.Prefab` có `EnemyActor` và tham chiếu tới `EnemyArchetypeSO` hợp lệ; số lượng trong giới hạn đã duyệt.
6. LevelRoot/SpawnMarkers đúng `levelKey`, không có hai marker cùng ID trong cùng Scene.

Một số bước trên **cần mở Scene/AssetDatabase trong Unity Editor** (qua editor tooling), không thể xác minh bằng code runtime thuần hoặc chỉ kiểm JSON. Khi làm workshop, người học kiểm thủ công theo bảng ở mục 14 trước, sau đó mới mở rộng bằng Editor validation script chạy trong CI.

## 8. Kẻ địch: Prefab Variant dùng cùng hành vi, khác dữ liệu

Tạo `EnemyActor.cs` và đặt trên `Enemy_Base.prefab`. Variants kế thừa component này, chỉ override tham chiếu archetype và visual/collider theo nhu cầu.

~~~csharp
using System;
using UnityEngine;

public sealed class EnemyActor : MonoBehaviour
{
    [SerializeField] private EnemyArchetypeSO archetype;

    private int currentHealth;
    private bool dead;

    public event Action<EnemyActor> Died;

    public EnemyArchetypeSO Archetype => archetype;
    public int CurrentHealth => currentHealth;
    public bool IsDead => dead;

    private void Awake()
    {
        if (archetype == null ||
            archetype.MaxHealth <= 0)
        {
            Debug.LogError(
                "EnemyActor thiếu archetype hợp lệ.", this);
            enabled = false;
            return;
        }

        currentHealth = archetype.MaxHealth;
        dead = false;
    }

    public void ApplyDamage(int damage)
    {
        if (dead || archetype == null || damage <= 0)
            return;

        currentHealth = Mathf.Max(0, currentHealth - damage);
        if (currentHealth != 0)
            return;

        dead = true; // Chặn event Death bị phát hai lần.
        Died?.Invoke(this);
        Destroy(gameObject);
    }
}
~~~

**Một ví dụ số học:** Scout có `MaxHealth=30`. Sau khi bị đánh `12` damage, `CurrentHealth=18` của **Scout instance đó**; một Scout instance khác vẫn `30`, còn `Enemy_ScoutStats.asset` vẫn `30`. Khi Scout chết, `dead=true` trước khi phát event `Died`, nên nhiều lượt gọi `ApplyDamage` trong cùng frame **không** làm `remainingEnemies` giảm nhiều lần.

### 8.1. Một lưu ý về trạng thái lỗi prefab

Code `Awake` báo lỗi và tắt component nếu thiếu archetype; điều này giúp phát hiện cấu hình sai nhưng **chưa tự thông báo cho màn rằng spawn đó không hợp lệ**. Vì vậy ở `SceneLevelRoot` ta phải preflight `Prefab` và `Prefab.Archetype` trước khi Instantiate. Không đánh dấu hoàn thành mục tiêu chỉ vì một quái “không chạy AI” do missing config.

### 8.2. Đặt trách nhiệm cho hệ combat và AI

`EnemyActor` demo chỉ thể hiện HP/event. Hệ AI thực cần dùng `archetype.MoveSpeed` và `ContactDamage` để cấu hình locomotion/attack, đồng thời thử Animator, NavMeshAgent/physics, hitboxes và attack cooldown trên Prefab Variant. Không dùng `currentHealth` làm serialized config chung. Với object pool, `Destroy` trong ví dụ sẽ được thay bằng **despawn + ResetFromArchetype**; bắt buộc reset event subscriptions/HP khi tái sử dụng instance để không giảm enemy count sai.

## 9. Scene chịu trách nhiệm về vị trí: `SpawnMarker` và `SceneLevelRoot`

LevelDefinition chỉ nói **`"north_gate"`**; Scene thực xác định `north_gate` nằm ở đâu. Nhờ đó chuyển địa hình trong Scene không làm hỏng cấu hình đợt quái, miễn ID vẫn giữ nguyên.

### 9.1. Component đánh dấu tọa độ

Tạo `SpawnMarker.cs`, đặt trên GameObject trống ở đúng vị trí gameplay:

~~~csharp
using UnityEngine;

public sealed class SpawnMarker : MonoBehaviour
{
    [SerializeField] private string markerId;

    public string MarkerId => markerId;
}
~~~

Trong `ForestNorth`, tạo:

| GameObject | `markerId` | Được dùng bởi |
| --- | --- | --- |
| `PlayerEntry` | `entry` | Điểm xuất hiện của nhân vật. |
| `NorthGate` | `north_gate` | Spawn Scout ×2. |
| `WestRock` | `west_rock` | Spawn Brute ×1. |

Trong `CaveEntrance`, dùng `entry`, `lower_tunnel`, `stone_arch`; trong `BossArena` dùng `entry` và `arena_center`. Một ID có thể **lặp giữa các Scene** vì mỗi Scene có hệ marker riêng, nhưng **không được trùng hai lần trong cùng Scene**.

### 9.2. SceneLevelRoot: một owner cho màn

`SceneLevelRoot` là MonoBehaviour **thuộc Scene gameplay**, không tồn tại qua Scene load. Nó giữ references tới player, input, CharacterController (nếu dùng), markers và parent để chứa kẻ địch mới tạo. Nó **không chọn màn kế tiếp** — việc đó thuộc session manager.

Tạo `SceneLevelRoot.cs`:

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class SceneLevelRoot : MonoBehaviour
{
    [SerializeField] private string levelKey;
    [SerializeField] private SpawnMarker[] markers;
    [SerializeField] private Transform playerRoot;
    [SerializeField] private CharacterController playerController;
    [SerializeField] private Behaviour[] gameplayInputBehaviours;
    [SerializeField] private Transform spawnedEnemiesRoot;

    private readonly List<EnemyActor> spawned =
        new List<EnemyActor>();

    public string LevelKey => levelKey;
    public int RemainingEnemies { get; private set; }

    private void Awake()
    {
        // Không để người chơi di chuyển trong khi tải/khởi tạo.
        SetGameplayReady(false);
    }

    public void SetGameplayReady(bool ready)
    {
        if (gameplayInputBehaviours == null)
            return;

        foreach (Behaviour input in gameplayInputBehaviours)
        {
            if (input != null)
                input.enabled = ready;
        }
    }

    public bool TryFindMarker(
        string id, out Transform markerTransform)
    {
        markerTransform = null;
        if (!LevelFlowRules.ValidId(id) || markers == null)
            return false;

        int matches = 0;
        foreach (SpawnMarker marker in markers)
        {
            if (marker == null ||
                !string.Equals(marker.MarkerId, id,
                    StringComparison.Ordinal))
                continue;

            matches++;
            markerTransform = marker.transform;
        }
        return matches == 1;
    }

    private bool Validate(LevelDefinitionSO definition)
    {
        if (definition == null ||
            !LevelFlowRules.ValidId(levelKey) ||
            definition.LevelKey != levelKey ||
            playerRoot == null || markers == null)
            return false;

        // Chặn mọi marker trùng/invalid trước khi tạo quái.
        var ids = new HashSet<string>(
            StringComparer.Ordinal);
        foreach (SpawnMarker marker in markers)
        {
            if (marker == null ||
                !LevelFlowRules.ValidId(marker.MarkerId) ||
                !ids.Add(marker.MarkerId))
                return false;
        }

        if (!TryFindMarker(
            definition.PlayerEntryMarkerId, out _))
            return false;

        foreach (SpawnEntry entry in definition.Spawns)
        {
            if (entry == null ||
                entry.Prefab == null ||
                !entry.Prefab.gameObject.activeSelf ||
                !entry.Prefab.enabled ||
                entry.Prefab.Archetype == null ||
                entry.Prefab.Archetype.MaxHealth <= 0 ||
                entry.Count < 1 || entry.Count > 12 ||
                !TryFindMarker(entry.MarkerId, out _))
                return false;
        }
        return true;
    }

    public bool TryInitialize(LevelDefinitionSO definition)
    {
        SetGameplayReady(false);
        if (!Validate(definition) || spawned.Count != 0)
            return false;

        RemainingEnemies = 0;
        Transform parent = spawnedEnemiesRoot != null
            ? spawnedEnemiesRoot : transform;

        try
        {
            foreach (SpawnEntry entry in definition.Spawns)
            {
                TryFindMarker(
                    entry.MarkerId, out Transform point);

                // Các vị trí dịch một khoảng minh họa.
                // Game thực nên kiểm NavMesh/ground/collider.
                for (int i = 0; i < entry.Count; i++)
                {
                    Vector3 offset =
                        point.right * (i % 3) * 1.5f +
                        point.forward * (i / 3) * 1.5f;

                    EnemyActor actor = Instantiate(
                        entry.Prefab,
                        point.position + offset,
                        point.rotation,
                        parent);

                    if (actor == null || !actor.isActiveAndEnabled)
                        throw new InvalidOperationException(
                            "Enemy prefab không hoạt động.");

                    actor.Died += HandleEnemyDied;
                    spawned.Add(actor);
                    RemainingEnemies++;
                }
            }
            return true;
        }
        catch (Exception e)
        {
            Debug.LogError(
                "Level spawn failed: " + e.GetType().Name,
                this);
            foreach (EnemyActor actor in spawned)
            {
                if (actor == null)
                    continue;
                actor.Died -= HandleEnemyDied;
                Destroy(actor.gameObject);
            }
            spawned.Clear();
            RemainingEnemies = 0;
            return false;
        }
    }

    public bool TryPlacePlayer(string markerId)
    {
        if (playerRoot == null ||
            !TryFindMarker(markerId, out Transform point))
            return false;

        bool controllerEnabled =
            playerController != null &&
            playerController.enabled;

        if (playerController != null)
            playerController.enabled = false;

        playerRoot.SetPositionAndRotation(
            point.position, point.rotation);

        if (playerController != null)
            playerController.enabled = controllerEnabled;

        return true;
    }

    private void HandleEnemyDied(EnemyActor actor)
    {
        if (actor == null || !spawned.Remove(actor))
            return;

        actor.Died -= HandleEnemyDied;
        RemainingEnemies--;
    }

    private void OnDestroy()
    {
        foreach (EnemyActor actor in spawned)
        {
            if (actor != null)
                actor.Died -= HandleEnemyDied;
        }
        spawned.Clear();
    }
}
~~~

### 9.3. Tại sao `Validate` phải chạy trước Instantiate?

Giả sử spawn plan gồm 2 Scout hợp lệ rồi 1 Brute có `markerId="west_cliff"` không có trong Scene. Nếu vòng lặp vừa tạo Scout vừa phát hiện Brute lỗi, người chơi có thể thấy **màn được khởi tạo một nửa** và cổng vẫn mở. `Validate` kiểm toàn bộ plan trước khi spawn; nếu có lỗi thì **không tạo kẻ địch**. Khối `catch` xử lý lỗi phát sinh trong lúc Instantiate và cleanup những actor đã tạo.

**Không được bỏ qua lỗi bằng cách trừ quái không spawn khỏi `RemainingEnemies` rồi xem stage đạt.** Đó là một lỗi cấu hình release, nên session manager phải giữ trạng thái not-ready và gửi người chơi về đường recovery/menu.

### 9.4. Chú ý vật lý và vòng đời Scene

- **Marker không phải cam kết vị trí có thể đứng.** Nếu dùng NavMeshAgent, kiểm NavMesh và thử `NavMesh.SamplePosition` với bán kính/điều kiện được thiết kế. Nếu dùng Rigidbody, kiểm mặt sàn và collision.
- Code `TryPlacePlayer` chỉ minh họa di chuyển bằng Transform và tùy chọn CharacterController. Với Rigidbody, phải thiết kế reset velocity/angular velocity và thao tác trong physics lifecycle thích hợp; với Cinemachine/XR Origin, cần đặt đúng root.
- `Destroy` diễn ra theo lifecycle Unity; các actor cleanup có thể còn tồn tại trong phần còn lại của frame. **Không bật gameplay input** nếu khởi tạo thất bại. Trong production, có thể dùng một container inactive và bật khi tất cả spawn thành công.
- `RemainingEnemies` chỉ giảm qua event `Died`. Nếu một kẻ địch bị hủy vì cleanup/Scene unload, đó **không phải chiến thắng**; không gọi event death để “bù” count.
- Đừng dùng `FindObjectsOfType<EnemyActor>()` mỗi frame để đếm quái. Thay vào đó, event-driven count giảm đúng một lần, ít chi phí và dễ test.

### 9.5. Kết quả Spawn ở ba màn

| Level | Plan | Số EnemyActor khi sẵn sàng | Đủ điều kiện ra cổng? |
| --- | --- | ---: | --- |
| `forest_01` | Scout ×2 + Brute ×1 | **3** | Chưa, đến khi RemainingEnemies=0. |
| `cave_02` | Scout ×3 + Brute ×1 | **4** | Chưa, đến khi RemainingEnemies=0. |
| `boss_03` | Boss ×1 | **1** | Không có NextLevelKey; sau khi boss chết, hiển thị hoàn thành campaign. |

**Lưu ý quan trọng:** cùng một `Enemy_Scout.prefab` được Spawn nhiều instance nhưng mỗi actor có state HP riêng. Spawn configuration không nằm trong EnemyArchetypeSO; nó nằm trong LevelDefinitionSO của từng level.

## 10. Session manager: tải Scene theo `levelKey` và tránh đua trạng thái

`LevelSessionManager` là **duy nhất một instance** giữ qua các Scene bằng `DontDestroyOnLoad`. Nó đọc `LevelCatalogSO` và khởi tạo `SceneLevelRoot` sau khi Scene mới đã load. Mọi scene transition phải đi qua owner này, không cho nhiều script cùng gọi `SceneManager.LoadSceneAsync`.

### 10.1. Thứ tự bắt buộc của một lần tải

~~~text
UI Start / ExitPortal
      |
      v
LevelSessionManager.RequestLoad(levelKey)
      |
      +--> Kiểm key/catalog/Scene trong Build Profile
      +--> loading=true, ready=false ngay lập tức
      +--> Tắt input của Scene cũ
      |
      v
SceneManager.LoadSceneAsync(sceneName, Single)
      |
      v
Tìm đúng SceneLevelRoot trong Scene mới
      |
      +--> Trùng/thiếu root? FAIL + giữ input OFF
      |
      v
SceneLevelRoot.TryInitialize(definition)
      |
      +--> Validate toàn bộ markers/variants
      +--> Instantiate enemy variants
      +--> Gắn callback Died và đếm quái
      |
      v
SceneLevelRoot.TryPlacePlayer(entryMarkerId)
      |
      v
ready=true, loading=false, enable gameplay input
~~~

**Không bật input ngay khi `LoadSceneAsync.progress >= 0.9`.** Progress/scene activation chưa đồng nghĩa player đã có vị trí, spawn enemies xong hoặc camera/UI sẵn sàng. Trong game có Addressables, async networking, camera blends hoặc large prefabs, cần thêm một barrier readiness riêng trước khi cho tương tác.

### 10.2. C# `LevelSessionManager.cs`

~~~csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class LevelSessionManager : MonoBehaviour
{
    public static LevelSessionManager Instance { get; private set; }

    [SerializeField] private LevelCatalogSO catalog;
    [SerializeField] private string firstLevelKey = "forest_01";

    private bool loading;
    private bool ready;
    private bool started;
    private SceneLevelRoot sceneRoot;
    private LevelDefinitionSO currentDefinition;

    public bool IsReady => ready && !loading;
    public string CurrentLevelKey =>
        currentDefinition != null
            ? currentDefinition.LevelKey : string.Empty;

    public int EnemiesRemaining =>
        sceneRoot != null ? sceneRoot.RemainingEnemies : -1;

    public bool IsFinalLevelCleared =>
        IsReady &&
        currentDefinition != null &&
        string.IsNullOrEmpty(currentDefinition.NextLevelKey) &&
        EnemiesRemaining == 0;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }

    // Chỉ dùng từ menu Bootstrap lúc chưa bắt đầu.
    public bool TryStartCampaign()
    {
        if (loading || started || ready)
            return false;
        return RequestLoad(firstLevelKey);
    }

    public bool TryAdvance()
    {
        if (sceneRoot == null ||
            currentDefinition == null ||
            !LevelFlowRules.CanAdvance(
                ready,
                loading,
                sceneRoot.RemainingEnemies,
                currentDefinition.NextLevelKey))
            return false;

        return RequestLoad(currentDefinition.NextLevelKey);
    }

    private bool RequestLoad(string levelKey)
    {
        if (loading || catalog == null ||
            !catalog.TryGet(levelKey, out LevelDefinitionSO next) ||
            string.IsNullOrWhiteSpace(next.SceneName) ||
            !Application.CanStreamedLevelBeLoaded(next.SceneName))
        {
            Debug.LogError(
                "Không tìm được level/Scene hợp lệ.");
            return false;
        }

        // Đặt flag đồng bộ TRƯỚC khi StartCoroutine:
        // hai OnTriggerEnter cùng frame không thể load hai lần.
        loading = true;
        ready = false;
        if (sceneRoot != null)
            sceneRoot.SetGameplayReady(false);

        StartCoroutine(LoadAndInitialize(next));
        return true;
    }

    private IEnumerator LoadAndInitialize(LevelDefinitionSO next)
    {
        AsyncOperation operation = null;
        try
        {
            operation = SceneManager.LoadSceneAsync(
                next.SceneName, LoadSceneMode.Single);
        }
        catch (Exception e)
        {
            Debug.LogError(
                "Scene load failed: " + e.GetType().Name);
        }

        if (operation == null)
        {
            // Lệnh load chưa bắt đầu: Scene cũ còn hợp lệ.
            loading = false;
            if (sceneRoot != null)
            {
                ready = true;
                sceneRoot.SetGameplayReady(true);
            }
            yield break;
        }

        yield return operation;

        // Single mode đã thay Scene; Scene cũ bị unload.
        sceneRoot = null;
        Scene loadedScene = SceneManager.GetActiveScene();
        SceneLevelRoot found = null;
        int matches = 0;

        foreach (GameObject root in
            loadedScene.GetRootGameObjects())
        {
            foreach (SceneLevelRoot candidate in
                root.GetComponentsInChildren<SceneLevelRoot>(true))
            {
                if (candidate == null)
                    continue;
                found = candidate;
                matches++;
            }
        }

        if (matches != 1 ||
            found == null ||
            !found.isActiveAndEnabled ||
            found.LevelKey != next.LevelKey ||
            !found.TryInitialize(next) ||
            !found.TryPlacePlayer(next.PlayerEntryMarkerId))
        {
            // Không cho player điều khiển màn khởi tạo lỗi.
            if (found != null)
                found.SetGameplayReady(false);
            ready = false;
            loading = false;
            Debug.LogError(
                "Level initialization FAILED: " +
                next.LevelKey);
            // Production: hiển thị recovery overlay/
            // cho quay về Bootstrap qua đường có kiểm soát.
            yield break;
        }

        currentDefinition = next;
        sceneRoot = found;
        started = true;
        loading = false;
        ready = true;
        sceneRoot.SetGameplayReady(true);

        Debug.Log(
            "Level ready: " + next.LevelKey +
            ", enemies=" + sceneRoot.RemainingEnemies);
    }
}
~~~

### 10.3. Giới hạn cần hiểu của manager mẫu

| Điểm | Đã xử lý | Chưa triển khai trong ví dụ |
| --- | --- | --- |
| Trùng session manager | Singleton guard `Instance` + `DontDestroyOnLoad`. | Multi-profile/multi-player session. |
| Chuyển màn trùng | `loading=true` đặt đồng bộ trước coroutine; `TryAdvance` kiểm ready. | Loading queue ưu tiên/nhiều luồng. |
| Scene không nằm trong build | `Application.CanStreamedLevelBeLoaded` chặn ngay. | Nạp Addressables scene theo key. |
| Không có root hoặc spawn fail | Log lỗi, giữ input bị khóa, không bật ready. | UI recovery/Return to Menu hoàn chỉnh. |
| Đúng điểm vào | `TryPlacePlayer` theo marker ID. | Restore checkpoint/save state, camera blend, physics velocity. |
| Hoàn thành màn cuối | `IsFinalLevelCleared` dựa vào số quái còn sống. | Màn hình chiến thắng/credits cụ thể. |
| Đồng bộ async | Chờ load Scene và Initialize trước bật input. | Chờ mọi UI, assets, audio và network async. |

**Recovery là một phần của sản phẩm:** ở bản thật, khi Scene bị thiếu prefab/marker, hiển thị overlay do persistent UI owner quản lý, cho người chơi quay về Bootstrap/đóng game an toàn, ghi build/levelKey và lỗi cấu hình. **Không** gọi lại `TryAdvance` hoặc chọn level ngẫu nhiên để che lỗi. Mã mẫu chủ yếu minh họa boundary; recovery UI chi tiết nằm ngoài phạm vi bài.

### 10.4. Không hiểu sai `DontDestroyOnLoad`

Chỉ `LevelSessionManager` hoặc một service container có ownership rõ mới cần tồn tại xuyên Scene. **Không** đặt toàn bộ EnemyActors, SceneLevelRoot, camera và cổng vào `DontDestroyOnLoad`; nếu làm vậy, mỗi lần tải màn mới quái cũ vẫn ở lại và các Scene references có thể trỏ tới object đã bị unload.

Nếu designer bấm Play trực tiếp trong `CaveEntrance` (không chạy Bootstrap), `Instance` có thể là null. Đây là **điều kiện setup/test**, không nên tự “chữa” bằng cách để mọi Scene tạo một manager độc lập. Dùng một bootstrap test scene, editor enter-play-mode hook được kiểm soát hoặc scene test fixture thiết kế rõ.

## 11. Cổng chuyển màn và HUD: không chứa logic dữ liệu trùng lặp

`ExitPortal` cần biết **người chơi có chạm trigger không**, rồi hỏi session manager. Nó **không giữ sceneName kế tiếp** và không tăng kill count riêng.

Tạo `ExitPortal.cs`:

~~~csharp
using UnityEngine;

public sealed class ExitPortal : MonoBehaviour
{
    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player"))
            return;

        LevelSessionManager session =
            LevelSessionManager.Instance;
        if (session == null)
            return;

        // Session kiểm ready, remaining enemies và
        // NextLevelKey. Trigger lặp không tạo 2 loads.
        session.TryAdvance();
    }
}
~~~

**Lắp Collider:** bật `Is Trigger`, cấu hình Rigidbody/CharacterController và Layer Collision Matrix để Unity thực sự gửi `OnTriggerEnter`. Nếu root nhân vật có nhiều child colliders, có thể nhận nhiều event; `LevelSessionManager.RequestLoad` đã chặn trong lúc loading. Với hệ tương tác phức tạp, chọn một `PlayerInteractor` để tránh tất cả collider cùng kích hoạt.

**Kết nối nút Start trong uGUI:** `Button.onClick` của Unity thường liên kết các phương thức `public void` trong Inspector; không giả định một phương thức trả `bool` như `TryStartCampaign()` sẽ hiện trong danh sách. Tạo adapter nhỏ `CampaignStartButton.cs` trên GameObject UI rồi gắn `OnStartPressed`:

~~~csharp
using UnityEngine;

public sealed class CampaignStartButton : MonoBehaviour
{
    public void OnStartPressed()
    {
        LevelSessionManager session =
            LevelSessionManager.Instance;

        if (session == null || !session.TryStartCampaign())
            Debug.LogWarning(
                "Start bị từ chối: session chưa sẵn sàng.");
    }
}
~~~

Adapter chỉ nối UI với application service, không giữ level ID, spawn count hay refs vào Scene gameplay. Nếu dùng UI Toolkit hoặc hệ UI khác, thay cách bind sự kiện nhưng vẫn giữ **một API session**.

### 11.1. Khi nào cổng được kích hoạt?

- Khi `RemainingEnemies > 0`, `TryAdvance()` trả false: cổng có thể hiển thị khóa và UI “Còn 2 kẻ địch”.
- Khi `RemainingEnemies == 0` và có `NextLevelKey` hợp lệ, cổng có thể chuyển màn.
- Khi `loading==true` hoặc `ready==false`, cổng không làm gì.
- Khi `NextLevelKey` rỗng ở `boss_03`, không dùng cổng chuyển tới tên Scene rỗng; giao diện hiển thị **hoàn thành demo** dựa vào `IsFinalLevelCleared`.

Nếu muốn mở cổng tự động khi enemy cuối chết, dùng event `RemainingEnemiesChanged` phát từ `SceneLevelRoot` để UI/door animation cập nhật, **không cần polling mỗi frame**. Chỉ cập nhật visual, còn kiểm quyền chuyển màn vẫn nằm ở session. Khi người chơi tắt game giữa màn, hệ save/progress riêng mới quyết định có phục hồi kill count hay không; **SO không phải save slot**.

### 11.2. UI/Audio và Scene ownership

| Thành phần | Nên đặt ở đâu | Ghi chú |
| --- | --- | --- |
| HUD số quái còn lại | Trong gameplay Scene/UI prefab dùng chung, bind vào root/session. | Đọc `EnemiesRemaining`; không tự đếm physics objects. |
| Menu Start | Bootstrap Scene. | Gọi `TryStartCampaign` một lần từ Button. |
| Cổng kết thúc | Gameplay Scene hoặc prefab dùng trong Scene. | Chỉ gọi `TryAdvance`. |
| Background music | Scene-local hoặc Audio service persistent có policy riêng. | Tránh double AudioListener/audio playback khi load Scene. |
| Camera | Scene hoặc persistent camera rig có ownership rõ. | Không để Camera cũ và mới cùng active ngoài thiết kế stacking. |
| Scene UI fade/loading | Persistent UI owner nếu cần sống qua Scene change. | Không phụ thuộc GameObject đang bị unload. |

Sự kiện enemy death có thể dùng để phát âm thanh/VFX, nhưng **đừng để callback audio quyết định hoàn thành màn**. Phân lớp: actor báo chết → root cập nhật remaining → session quyết định chuyển level → UI/audio phản ánh trạng thái.

## 12. Luồng dữ liệu từ Inspector tới Player

Khi người chơi mở `forest_01`, không có một hệ “đọc tất cả SO trong thư mục rồi spawn hết”. Từng quan hệ phải được cấu hình và kiểm:

~~~text
LevelSessionManager (Bootstrap)
    |
    +-- catalog --> LevelCatalog.asset
                       |
                       +-- Level_Forest.asset
                       |      levelKey = forest_01
                       |      sceneName = ForestNorth
                       |      nextLevelKey = cave_02
                       |      spawns = [Scout x2, Brute x1]
                       |
                       +-- Level_Cave.asset
                       +-- Level_Boss.asset
    |
    v
Load Scene ForestNorth
    |
    +-- SceneLevelRoot(levelKey=forest_01)
    |      +-- playerRoot
    |      +-- SpawnMarkers(entry/north_gate/west_rock)
    |
    +-- Instantiate Enemy_Scout.prefab VARIANT x2
    |      +-- EnemyActor
    |      +-- archetype --> Enemy_ScoutStats.asset
    |      +-- HP riêng: 30 / 30
    |
    +-- Instantiate Enemy_Brute.prefab VARIANT x1
           +-- EnemyActor
           +-- archetype --> Enemy_BruteStats.asset
           +-- HP riêng: 100
~~~

**Mỗi mũi tên có ràng buộc khác nhau:** catalog ↔ level assets được Unity serialize qua references; `levelKey` và `markerId` là **chuỗi logic** cần validation; prefab variant ↔ archetype cũng là serialized asset ref; player runtime HP/count lại là **biến sống trong RAM**. Phân biệt chúng giúp biết phải sửa nơi nào khi thấy bug.

### 12.1. Một lỗi thường gặp: override dữ liệu ở nhầm tầng

Designer thấy Brute quá mạnh trong `forest_01`, muốn giảm HP **chỉ tại rừng**:

- Nếu mọi Brute trên tất cả màn đều cần yếu hơn: sửa `Enemy_BruteStats.asset` sau khi đánh giá balance.
- Nếu Brute ở Rừng là một loại riêng: tạo `Enemy_BruteForestStats.asset` hoặc tham số cân bằng level riêng có tên/owner rõ, rồi dùng prefab variant tương ứng.
- **Không** viết `brute.Archetype.maxHealth = 70` lúc spawn (vừa không compile với property read-only, vừa sai ownership). Có thể tính runtime modifier từ level config để actor khởi tạo effective maxHP mà không mutate SO.
- Không dùng Inspector instance override của EnemyActor trong Scene để giả vờ nó là biến thể định nghĩa toàn game, khi kẻ địch thực đang được spawn từ prefab asset.

### 12.2. Vì sao không lưu Scene instance vào LevelDefinition?

`LevelDefinitionSO` là asset Project, tồn tại độc lập với Scene. Nếu nó giữ một `Transform` reference tới GameObject chỉ tồn tại bên trong `ForestNorth`, asset không có một Scene-independent reference bền vững trong Player. Thay bằng **marker ID** và tìm Transform từ root của **Scene đang active sau load**.

Đặc biệt, `SpawnEntry.Prefab` phải là **prefab asset** có thể Instantiate, không phải EnemyActor instance từ Scene khác. Nếu đội dùng Editor tool để kiểm `PrefabUtility.IsPartOfPrefabAsset`, code validation đó cần nằm trong **Editor assembly**, không dùng `UnityEditor` trong runtime assembly vì sẽ làm hỏng Player build.

## 13. Lắp dự án trong Unity Editor theo thứ tự

Không nên tạo tất cả Scene trước rồi kéo references ngẫu nhiên. Hãy lắp **một đường dọc chạy được** từ Bootstrap sang một màn, kiểm rồi mới nhân rộng cấu hình.

### 13.1. Bước A — Unity Project và Scene list

1. Dùng Project 3D hoặc 2D phù hợp (ví dụ thực hành Collider/CharacterController **3D**) và render pipeline đã chọn. Nếu dùng URP, cấu hình URP asset/material trước khi kiểm hình.
2. Tạo Scene `Bootstrap.unity`, `ForestNorth.unity`, `CaveEntrance.unity`, `BossArena.unity`.
3. Đưa tất cả Scene vào **Build Settings → Scenes In Build** hoặc **Build Profiles → Scene List** tùy Unity version và đảm bảo chúng được bật.
4. Đặt `Bootstrap` làm Scene khởi đầu trong Player. Chỉ đây là giả định của workshop; sản phẩm thật có thể có splash/loading scene riêng.
5. Tạo một menu tối giản trong Bootstrap với Button **Start Campaign**. Gắn `CampaignStartButton.OnStartPressed` vào `Button.onClick`; adapter gọi `LevelSessionManager.TryStartCampaign()`.
6. Cố ý di chuyển thứ tự `ForestNorth` và `CaveEntrance` trong Scene list; `levelKey` phải vẫn dẫn đến đúng Scene bằng catalog/sceneName.

**Chú ý Unity Editor:** nếu mở trực tiếp `ForestNorth` rồi Play, Bootstrap không được nạp nên không có `LevelSessionManager.Instance`. Kiểm tích hợp bằng **Play từ Bootstrap**. Nếu muốn test Scene riêng, tạo fixture/bootstrapping cho Test Runner thay vì để mỗi Scene gameplay tự instantiate manager.

### 13.2. Bước B — enemy base và variants

1. Tạo `Enemy_Base` có `EnemyActor`, Collider và phần visual root; lưu thành Prefab Asset.
2. Tạo ba `EnemyArchetypeSO` với số liệu `scout/brute/boss` như mục 5.
3. Tạo variants `Enemy_Scout`, `Enemy_Brute`, `Enemy_Boss` từ base theo Editor.
4. Trong Inspector của từng variant, gán **đúng archetype**, mesh/material/Animator override; kiểm Collider kích thước khớp hình.
5. Mở từng variant ở **Prefab Mode** rồi kiểm có thật component `EnemyActor`, archetype được gán và object root enabled.
6. Thử sửa một field chung vô hại trên base rồi kiểm nó có được kế thừa bởi variants **không override**. Revert/restore sau thí nghiệm.

**Không bỏ qua bước variant:** một Prefab Variant mang link kế thừa với base; chỉ copy GameObject và đổi tên thành “Scout Variant” **không tạo Prefab Variant thật**. Trong Inspector/Prefab Mode, kiểm đường base và các overrides.

### 13.3. Bước C — tạo level data và catalog

1. Tạo ba `LevelDefinitionSO` ở `Assets/_Game/Data/Levels`, điền `levelKey`, `sceneName`, `playerEntryMarkerId`, `nextLevelKey`.
2. Kéo đúng **prefab variant asset** vào mỗi `SpawnEntry.Prefab`.
3. Điền `MarkerId/Count` theo bảng mục 6, không nhập world coordinates.
4. Tạo `LevelCatalogSO` chứa đúng ba định nghĩa, không trùng keys; gán catalog cho `LevelSessionManager` trong Bootstrap.
5. Trường `firstLevelKey` của manager đặt thành `forest_01`.
6. Mở catalog, dùng checklist hoặc tool Editor để kiểm `nextLevelKey` đều resolve, boss có next rỗng.

**Trước khi thử spawn:** một lỗi spelling nhỏ như `forest-01` thay vì `forest_01` là đủ khiến `TryGet` fail. Lý do để có preflight là bắt lỗi này trước khi mở Player.

### 13.4. Bước D — cấu hình Scene roots và markers

Trong `ForestNorth`:

1. Tạo GameObject `LevelRoot`, thêm `SceneLevelRoot`, `levelKey=forest_01`.
2. Gán `playerRoot` tới nhân vật có Transform/CharacterController; đưa **component nhận input** của nhân vật vào mảng `gameplayInputBehaviours`.
   Với gameplay script cần chờ restore, hãy **tắt input mặc định trong Inspector** rồi chỉ để `SceneLevelRoot` bật lại sau khi sẵn sàng; không phụ thuộc vào một frame khởi tạo ngẫu nhiên.
3. Tạo các `SpawnMarker` với ID `entry`, `north_gate`, `west_rock`; đưa đúng tất cả vào mảng `markers`.
4. Đặt `spawnedEnemiesRoot` thành một Transform trống `RuntimeEnemies` (optional), là nơi chứa quái instance để dễ quan sát Hierarchy.
5. Đặt `ExitPortal` ở cuối đường đi, Collider bật `Is Trigger`; player gắn tag `Player` trên collider phù hợp.
6. Kiểm `entry` không nằm trong tường, không ở ngoài NavMesh/terrain, và Camera nhìn thấy nhân vật sau khi đặt.
7. **Lưu Scene** rồi lặp với `CaveEntrance` và `BossArena`, dùng đúng level keys/markers của chúng.

Đừng tự kéo các EnemyActor prefab vào Scene **nếu chúng cũng có trong SpawnEntry**, vì khi vào Play sẽ có **cả quái tĩnh lẫn quái sinh runtime** và số quái đếm khác số đang nhìn thấy. Nếu game cần NPC tĩnh không phải objective, quản lý chúng với một nhóm khác, không coi chúng thuộc enemy spawn plan hiện tại.

### 13.5. Bước E — nối gameplay và HUD

1. Gắn một script tấn công test (input/hitbox) gọi `EnemyActor.ApplyDamage` khi trúng; không để logic vũ khí sửa trực tiếp `EnemyArchetypeSO`.
2. HUD có thể đọc `LevelSessionManager.EnemiesRemaining` để hiển thị `Còn 3 quái`. Tốt hơn về sau là subscribe event khi count thay đổi thay vì polling mọi frame.
3. Khi RemainingEnemies đạt 0, phát âm thanh/mở animation cổng; quyền `TryAdvance` vẫn do session giữ.
4. Với `BossArena`, kiểm `IsFinalLevelCleared` và hiện **Victory panel**. Không cố chuyển đến một `NextLevelKey` rỗng.
5. Dùng Scene view Gizmos để hiển thị SpawnMarkers và đường dẫn NavMesh/địa hình; bắt vị trí spawn lỗi trước khi build.

### 13.6. Kiểm nhanh bằng bảng trạng thái

| Hành động | Scene active | `CurrentLevelKey` | `EnemiesRemaining` | `IsReady` |
| --- | --- | --- | ---: | --- |
| Chưa bấm Start | Bootstrap | Rỗng | -1 | false |
| Tải xong rừng | ForestNorth | `forest_01` | **3** | true |
| Giết 1 Scout | ForestNorth | `forest_01` | **2** | true |
| Giết Brute và Scout cuối | ForestNorth | `forest_01` | **0** | true |
| Chạm cổng, trong lúc loading | Đang chuyển Scene | Tạm mang key cũ | Không dùng để ra quyết định mới | false |
| Tải xong hang | CaveEntrance | `cave_02` | **4** | true |
| Hoàn thành BossArena | BossArena | `boss_03` | **0** | true; `IsFinalLevelCleared=true` |

**Nếu một dòng sai**, xem đúng lớp chịu trách nhiệm thay vì chỉnh số liệu ở nơi bất kỳ. Ví dụ `EnemiesRemaining=6` ngay khi vào rừng gợi ý spawn plan bị lặp hoặc có hai session/load, không phải lỗi phải sửa bằng cách chia đôi HP.

## 14. Kiểm logic bằng EditMode NUnit

Một phần kiến trúc có thể kiểm **không cần load Scene hay Instantiate Prefab**: tính hợp lệ của `levelKey` và policy cho phép đi màn kế tiếp. Unit test giúp tránh regression khi sửa rule, nhưng không chứng minh Inspector references đúng.

Tạo `LevelFlowRulesTests.cs` trong **EditMode Test Assembly** tham chiếu runtime assembly:

~~~csharp
using NUnit.Framework;

public sealed class LevelFlowRulesTests
{
    [TestCase("forest_01", true)]
    [TestCase("cave_02", true)]
    [TestCase("boss-03", true)]
    [TestCase("", false)]
    [TestCase("ForestNorth", false)]
    [TestCase("rừng_01", false)]
    [TestCase("forest 01", false)]
    public void StableLevelIdValidation_IsExplicit(
        string key, bool expected)
    {
        Assert.AreEqual(
            expected, LevelFlowRules.ValidId(key));
    }

    [Test]
    public void CanAdvance_OnlyWhenReadyAndNoEnemiesRemain()
    {
        Assert.IsTrue(LevelFlowRules.CanAdvance(
            ready: true, loading: false,
            enemiesRemaining: 0, nextLevelKey: "cave_02"));
    }

    [Test]
    public void EnemyRemaining_BlocksExit()
    {
        Assert.IsFalse(LevelFlowRules.CanAdvance(
            ready: true, loading: false,
            enemiesRemaining: 1, nextLevelKey: "cave_02"));
    }

    [Test]
    public void LoadingOrNotReady_BlocksExit()
    {
        Assert.IsFalse(LevelFlowRules.CanAdvance(
            ready: true, loading: true,
            enemiesRemaining: 0, nextLevelKey: "cave_02"));

        Assert.IsFalse(LevelFlowRules.CanAdvance(
            ready: false, loading: false,
            enemiesRemaining: 0, nextLevelKey: "cave_02"));
    }

    [Test]
    public void FinalLevelHasNoNextScene()
    {
        Assert.IsFalse(LevelFlowRules.CanAdvance(
            ready: true, loading: false,
            enemiesRemaining: 0, nextLevelKey: ""));
    }

    [Test]
    public void InvalidEnemyCountCannotAdvance()
    {
        Assert.IsFalse(LevelFlowRules.CanAdvance(
            ready: true, loading: false,
            enemiesRemaining: -1, nextLevelKey: "cave_02"));
    }
}
~~~

Các test này chỉ kiểm **policy**, không đọc `LevelCatalog.asset`, không xét prefab đang là variant thật hay không, không thấy điểm spawn trong Scene và không xác nhận `SceneManager.LoadSceneAsync` đã tải được Scene. Khi dùng Unity Test Framework, setup asmdef/test assemblies và Unity version đúng Project; **không chép code NUnit vào Runtime Assembly dùng cho Player nếu không cấu hình test assemblies**.

### 14.1. Điều gì cần test ngoài EditMode?

- **Prefab Variant inheritance** và các asset references trong Inspector.
- **Scene list trong Player build**: Editor có thể mở Scene tồn tại trong Project dù Player build chưa include nó.
- **Callback `Awake`/`Start`**, khởi tạo actor, lifecycle Destroy/OnTriggerEnter.
- **CharacterController/physics**, vị trí spawn có va chạm, NavMesh và camera.
- **Chuyển Scene liên tục**: input lock, trùng manager, scene leaks, Coroutine.
- **Audio/UI**: listener và HUD được dựng/huỷ phù hợp scene ownership.
- **Mobile/performance**: thời gian load, bộ nhớ, frame pacing trên Player thật.

Tách **unit tests** và **integration/Player smoke** giúp tránh lỗi “NUnit PASS nhưng level vẫn không tải được”.

## 15. Ma trận PlayMode và Player

| Ca | Thử nghiệm | Kết quả cần đạt |
| --- | --- | --- |
| **P1 — Boot** | Bắt đầu từ Bootstrap và bấm Start một lần. | ForestNorth được load, có đúng một LevelSessionManager. |
| **P2 — Double Start** | Bấm nhanh nút Start hai lần. | Không chạy hai loading operations, không spawn trùng. |
| **P3 — Forest spawn** | Vào `forest_01`. | Scout ×2, Brute ×1, `RemainingEnemies=3`. |
| **P4 — Independent HP** | Đánh Scout A 12 damage. | Scout A HP 18, Scout B HP 30, SO maxHealth vẫn 30. |
| **P5 — Enemy death once** | Gây damage đủ hạ Scout bằng nhiều hit gần nhau. | Count giảm một lần; không âm và không double reward. |
| **P6 — Portal locked** | Chạm ExitPortal khi còn quái. | Không chuyển Scene. |
| **P7 — Portal unlocked** | Hạ tất cả rồi chạm cổng. | Chỉ load `cave_02` một lần. |
| **P8 — Cave data** | Vào hang. | Scout ×3, Brute ×1, count=4, không có quái rừng còn sống. |
| **P9 — Final level** | Hạ hết hang, tới BossArena, hạ Boss. | `IsFinalLevelCleared=true`; không load Scene rỗng. |
| **P10 — Scene reorder** | Đổi thứ tự Scene list nhưng giữ tên/mapping. | `forest_01` vẫn tải ForestNorth, `cave_02` vẫn CaveEntrance. |
| **P11 — Missing scene** | Test package cố ý không include CaveEntrance. | Preflight/RequestLoad từ chối; không tải Scene ngẫu nhiên. |
| **P12 — Duplicate marker** | Đặt hai `north_gate` trong ForestNorth. | Initialize fail, input bị khóa, build validation phải chặn. |
| **P13 — Invalid prefab** | Xóa archetype reference khỏi Brute variant. | Validate fail, không coi màn spawn thiếu quái là hoàn thành. |
| **P14 — Asset isolation** | Tăng/giảm HP của một enemy instance trong Play. | Không mutate `EnemyArchetypeSO` và không đổi HP actor khác. |
| **P15 — Portal spam** | Nhiều colliders cùng trigger hoặc portal bị gọi hai lần. | Session busy guard chặn load lặp. |
| **P16 — Scene leak** | Chuyển rừng → hang → boss. | Old Scene roots/EnemyActors bị unload; manager duy nhất vẫn tồn tại. |
| **P17 — Recovery** | Cố tình xóa SceneLevelRoot trong test fixture. | Không bật input; báo lỗi rõ và cần đường quay về menu. |
| **P18 — Device test** | Build Android/Windows theo target. | Scene/assets/shaders/physics hoạt động, không chỉ Editor PASS. |

**Các test phá cấu hình** (P11–P13/P17) phải chạy trên **bản sao hoặc test fixture**, không sửa bừa assets production rồi quên restore. Khi thực hiện P4, kiểm Inspector/stat runtime và domain reload config để tránh đọc nhầm giá trị asset đã thay trong Editor.

### 15.1. Mẫu báo cáo PlayMode/Player

~~~text
Game / Workshop  : ForestRunner Integrated Levels
Unity version    : <actual editor/player version>
Render Pipeline  : <Built-in / URP / HDRP>
Platform         : <Editor / Android ARM64 / Windows x64>
Scene sequence   : Bootstrap -> forest_01 -> cave_02 -> boss_03
Catalog asset    : LevelCatalog.asset (revision/ID)
Prefab variants  : Scout / Brute / Boss
Spawn expected   : 3 / 4 / 1
Spawn observed   : <counts from actual Player>
Enemy HP check   : <instance A / B / archetype asset>
Input during load: disabled / unexpected
Double load      : blocked / reproduced
Level exit       : allowed only at RemainingEnemies=0
CPU/GPU load     : <measured timing and device details>
Result           : PASS / FAIL / NOT TESTED
~~~

Đây là **mẫu** để điền sau khi kiểm thử, không phải một kết quả đã thực hiện. Đừng ghi PASS chỉ vì bản demo biên dịch trong Editor; cần kiểm Player trên nền tảng mục tiêu.

## 16. Kiểm cấu hình Editor trước Build

Một hệ chạy được ở Scene đầu vẫn có thể thiếu prefab/Scene thứ hai. Trước khi đóng gói, thêm bước **Editor validation** đọc các assets thuộc Project, không thay runtime data. Chỉ có Editor assembly mới được dùng `UnityEditor`.

### 16.1. Một audit script cho Catalog/Prefab Variant

Mã sau có thể đặt **trong `Assets/Editor/LevelCatalogAudit.cs` khi làm workshop**. Trong bài Markdown này chỉ trình bày code, không tạo file dự án thật.

~~~csharp
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

public static class LevelCatalogAudit
{
    [MenuItem("GAME_UNITY/Validate Level Catalog")]
    public static void Validate()
    {
        string[] ids = AssetDatabase.FindAssets(
            "t:LevelCatalogSO");
        if (ids.Length != 1)
            throw new InvalidOperationException(
                "Workshop cần đúng một LevelCatalogSO asset.");

        string path = AssetDatabase.GUIDToAssetPath(ids[0]);
        var catalog =
            AssetDatabase.LoadAssetAtPath<LevelCatalogSO>(path);
        if (catalog == null)
            throw new InvalidOperationException(
                "Không tải được catalog.");

        var keys = new HashSet<string>(
            StringComparer.Ordinal);
        var sceneNames = new HashSet<string>(
            StringComparer.Ordinal);

        // Đối chiếu với scenes được bật trong Editor Build Settings.
        // Với Build Profiles độc lập, cần kiểm active profile đúng.
        var scenesInBuild = new HashSet<string>(
            StringComparer.Ordinal);

        foreach (EditorBuildSettingsScene scene in
            EditorBuildSettings.scenes)
        {
            if (!scene.enabled)
                continue;

            string name =
                Path.GetFileNameWithoutExtension(scene.path);
            if (!scenesInBuild.Add(name))
                throw new InvalidOperationException(
                    "Có Scene trùng tên trong build: " + name);
        }

        foreach (LevelDefinitionSO level in catalog.Levels)
        {
            if (level == null ||
                !LevelFlowRules.ValidId(level.LevelKey) ||
                !keys.Add(level.LevelKey))
                throw new InvalidOperationException(
                    "Level null, invalid hoặc trùng levelKey.");

            if (string.IsNullOrWhiteSpace(level.SceneName) ||
                !scenesInBuild.Contains(level.SceneName) ||
                !sceneNames.Add(level.SceneName))
                throw new InvalidOperationException(
                    "Scene thiếu/trùng: " + level.LevelKey);

            if (!LevelFlowRules.ValidId(
                level.PlayerEntryMarkerId))
                throw new InvalidOperationException(
                    "Entry marker invalid: " + level.LevelKey);

            foreach (SpawnEntry entry in level.Spawns)
            {
                if (entry == null ||
                    !LevelFlowRules.ValidId(entry.MarkerId) ||
                    entry.Prefab == null ||
                    entry.Prefab.Archetype == null ||
                    entry.Count < 1 || entry.Count > 12 ||
                    PrefabUtility.GetPrefabAssetType(
                        entry.Prefab.gameObject) !=
                        PrefabAssetType.Variant)
                {
                    throw new InvalidOperationException(
                        "Spawn config/prefab variant invalid: " +
                        level.LevelKey);
                }
            }
        }

        foreach (LevelDefinitionSO level in catalog.Levels)
        {
            if (!string.IsNullOrEmpty(level.NextLevelKey) &&
                !catalog.TryGet(level.NextLevelKey, out _))
                throw new InvalidOperationException(
                    "NextLevelKey không tồn tại: " +
                    level.LevelKey);
        }

        Debug.Log(
            "LevelCatalogAudit PASS: " + keys.Count +
            " level definitions đã kiểm.");
    }
}
#endif
~~~

### 16.2. Audit này kiểm được gì và chưa kiểm được gì?

**Đã kiểm:**

- Không null/trùng/invalid `levelKey`, không để hai level cùng `sceneName`.
- Scene file name được bật trong **`EditorBuildSettings.scenes`** đang được dùng để kiểm.
- `NextLevelKey` resolve được tới một định nghĩa, số quái trong khoảng cho demo.
- `SpawnEntry.Prefab` đúng **Prefab Asset Type Variant** và có `EnemyArchetypeSO`.

**Chưa kiểm:**

- Asset `SceneLevelRoot` và các `SpawnMarker` bên trong **từng Scene**; cần mở Scene additive trong Editor/tooling hoặc một PlayMode integration test để kiểm marker instances.
- Collider, NavMesh, camera, visual và runtime `EnemyActor.Awake`.
- Cấu hình **active Build Profile** mới nếu Project dùng workflow mà `EditorBuildSettings.scenes` không đại diện đúng profile; cần tích hợp kiểm tra đúng hệ build của Unity version.
- Prefab Variant kế thừa **đúng base prefab mong muốn**, không chỉ là bất kỳ variant nào; muốn ràng buộc nghiêm ngặt hơn, bổ sung kiểm base relation qua `PrefabUtility.GetCorrespondingObjectFromSource` và thiết kế policy phù hợp.
- Vòng lặp graph có chủ đích hay vô ý. Mã trên chỉ kiểm level kế tiếp **tồn tại**; đồ thị/cycle detection và reachability là bước mở rộng.

Khi team chạy audit trong CI bằng Unity Editor, cần đảm bảo **build job fail khi audit báo lỗi**, không chỉ nhìn console có dòng màu đỏ rồi vẫn tiếp tục upload Player. Có thể nối vào editor validation step với exit status/error handling theo Unity version; **không gọi script này từ runtime assembly**.

## 17. Tối ưu số lượng prefab và quản lý tài nguyên

Việc tách Scene, variants và SO còn giúp kiểm hiệu năng. **Prefab Variant không bảo đảm giảm draw call hoặc RAM chỉ vì có chữ “Variant”**; lợi ích chính là **tái sử dụng cấu trúc và quản lý cấu hình**. Chi phí runtime vẫn đến từ mesh, material, Animator, Collider, script execution, Instantiate và tài nguyên Scene.

### 17.1. Những điểm nên đo trong ForestRunner

| Mục | Đo ở đâu | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Scene load** | Unity Profiler/Player, từ RequestLoad đến ready. | Spike khi đồng thời instantiate 50–100 quái thay vì 3–4. |
| **Instantiate/Destroy** | CPU Timeline, GC allocations, hierarchy count. | Nhiều instance tạo/hủy mỗi frame, frame spikes. |
| **AI/physics** | FixedUpdate/physics profiler, NavMeshAgent cost. | Variant Brute có Collider nhiều child quá nặng hoặc AI chạy trên quái đã chết. |
| **Render** | Batches/SetPass/GPU frame time. | Variant dùng material instances/meshes không phù hợp, tăng draw/overdraw. |
| **Memory** | Unity Memory Profiler/Player. | Scene cũ không được unload vì có refs/objects persistent không dự kiến. |
| **Addressables/AssetBundles nếu mở rộng** | Loading logs/catalog/ref counts. | Prefab dependencies bị giữ sau khi không còn sử dụng. |
| **Scene-bound UI/audio** | Profiler, hierarchy, AudioListener count. | Audio/Canvas bị nhân đôi hoặc giữ qua Scene change. |

Với chỉ 3–4 kẻ địch mỗi màn, Instantiate một lượt là đủ rõ để học; **đừng thêm object pool trước khi có đo đạc**. Khi số lượng tăng, có thể spawn theo ngân sách thời gian hoặc pool enemy variants, nhưng phải chuyển `EnemyActor` sang API reset state và quản lý subscribe/unsubscribe `Died` chặt chẽ. Không chỉ thay `Destroy` bằng `SetActive(false)` mà giữ `currentHealth=0` khi reuse.

### 17.2. Scene unload có giải phóng mọi thứ ngay lập tức không?

`LoadSceneMode.Single` unload Scene trước khi active Scene mới, nhưng asset memory có thể vẫn được tham chiếu bởi persistent services, static caches, asset bundles hoặc Unity resource lifetime. **Không giả định** mọi texture/prefab/SO sẽ biến mất ngay trong cùng frame khi Scene unload. Profile memory trên Player và theo dõi tham chiếu owner; nếu dùng `Resources.UnloadUnusedAssets`, chạy theo thời điểm được đo và chấp nhận chi phí CPU/GC, không gọi mỗi lần hạ một con quái.

ScriptableObject trong Catalog có thể giữ tham chiếu các prefab variants và archetypes của **mọi màn**, khiến các assets phụ thuộc được coi là dùng tùy cách build/loading. Với game lớn, cân nhắc LevelDefinition per-addressable group/asset references và unload theo session; đó là **thiết kế nạp khác** so với direct asset references của workshop.

### 17.3. Data-only không có nghĩa bỏ qua vòng đời version

Khi game phát hành và level data thay đổi:

- `levelKey` đã dùng trong save nên phải ổn định hoặc được migrate.
- Rename/move asset trong Unity Editor giữ `.meta`/GUID sẽ giúp giữ reference; xóa rồi tạo lại asset có thể làm gãy references.
- Đổi một `EnemyArchetypeSO` ảnh hưởng mọi prefab variants dùng nó trong bản phát hành đó; QA cần kiểm các màn chịu ảnh hưởng.
- Đổi spawn plan có thể làm save/quest progress trở nên không nhất quán nếu game lưu enemy IDs; thiết kế ID spawn dài hạn khi cần persistence.
- Không lấy `ScriptableObject.instanceID` hoặc `GetInstanceID()` làm khóa save/network.

**Trong một bản build đã đóng gói**, SO là dữ liệu tĩnh theo build. Nếu game tải dữ liệu cân bằng mới từ server, đó phải là versioned/validated remote configuration với quy tắc fallback; không “cấp quyền ghi asset Project” trên thiết bị người chơi.

## 18. Bài thực hành tổng hợp: một campaign đi qua ba màn

### 18.1. Đề bài và dữ kiện

Bạn nhận dự án mẫu ForestRunner với các asset/bảng dữ kiện ở mục 3–7. Mục tiêu là để người chơi đi từ Bootstrap tới ba màn mà **không cần hardcode Scene tiếp theo trong Prefab ExitPortal**.

**Cấu hình đã duyệt:**

| Màn | Enemy variants | EnemyArchetypeSO | Marker IDs | NextLevel |
| --- | --- | --- | --- | --- |
| `forest_01` | Scout ×2, Brute ×1 | Scout HP30; Brute HP100 | `entry`, `north_gate`, `west_rock` | `cave_02` |
| `cave_02` | Scout ×3, Brute ×1 | Scout HP30; Brute HP100 | `entry`, `lower_tunnel`, `stone_arch` | `boss_03` |
| `boss_03` | Boss ×1 | Boss HP250 | `entry`, `arena_center` | Rỗng |

Giả định mỗi enemy phát `Died` **chính xác một lần** khi HP về 0, không có đợt spawn phụ, không có save/resume giữa chừng và player không bị mất quyền điều khiển vì lý do khác. Các phần sau là **bài tính và tình huống mô phỏng**, chưa phải kết quả Game View.

**Luồng chơi liên tục S1–S8:**

1. **S1:** mở Bootstrap, bấm Start Campaign một lần.
2. **S2:** ForestNorth hoàn tất khởi tạo. Gây **12 damage** lên Scout A, không tác động Scout B hoặc Brute.
3. **S3:** Hạ Scout A. Chạm ExitPortal khi vẫn còn Scout B và Brute.
4. **S4:** Hạ Brute, sau đó hạ Scout B. Chạm ExitPortal hai lần thật nhanh.
5. **S5:** CaveEntrance tải xong, bạn thấy ba Scout và một Brute.
6. **S6:** Hạ hết bốn quái, qua cổng tới BossArena.
7. **S7:** Boss nhận 200 damage, rồi nhận thêm 50 damage.
8. **S8:** Kiểm `IsFinalLevelCleared` và màn hình chiến thắng.

**Các tình huống lỗi độc lập, không tác động trạng thái S1–S8:**

| Mã | Thay đổi cố ý |
| --- | --- |
| **F1** | Hai SpawnMarker trong ForestNorth đều mang `markerId=north_gate`. |
| **F2** | Level_Cave có `sceneName=CaveEntrance` nhưng Scene không được bật trong Build Profiles. |
| **F3** | Brute variant bị mất tham chiếu `Enemy_BruteStats.asset`. |
| **F4** | Level_Forest và một LevelDefinition mới cùng có `levelKey=forest_01`. |
| **F5** | Chỉ muốn Brute ở rừng có HP=70, không đổi Brute ở hang. |
| **F6** | Designer đổi tên file Scene từ `ForestNorth.unity` thành `ForestNorthRevised.unity`. |
| **F7** | Một developer sửa `Enemy_ScoutStats.maxHealth` từ 30 thành 40 trong Editor. |
| **F8** | Designer kéo một Enemy_Scout instance vào ForestNorth **và** vẫn giữ spawn plan Scout ×2. |
| **F9** | Button Start được bấm hai lần trong khi load và player có hai Collider cùng chạm ExitPortal. |

### 18.2. Nhiệm vụ

1. Vẽ sơ đồ mối quan hệ từ `LevelCatalogSO` đến `LevelDefinitionSO`, `Prefab Variant` và `SceneLevelRoot`. Ghi rõ owner của HP runtime và spawn count.
2. Điền `RemainingEnemies` và `CurrentLevelKey` ở cuối S1–S8; khi nào `TryAdvance` phải trả false?
3. Tính HP của Scout A/B và Brute ngay sau S2. Chỉ ra giá trị `Enemy_ScoutStats.MaxHealth` sau khi Scout A bị đánh.
4. Sau S4, giải thích vì sao chạm cổng hai lần không load `CaveEntrance` hai lần.
5. Với S7, tính HP Boss sau 200 damage rồi 50 damage và số lần `Died` được phát.
6. Với F1–F4, phân loại lỗi nên bị bắt bởi **Catalog audit**, **SceneLevelRoot validation** hay **Player build preflight**.
7. Với F5–F7, quyết định cần đổi dữ liệu nào để bảo toàn hành vi các màn.
8. Với F8, dự đoán Hierarchy có bao nhiêu Scout nếu cả Scene instance và spawn plan cùng tồn tại; tại sao `RemainingEnemies` có thể khác số object nhìn thấy?
9. Với F9, chỉ ra các cờ/rules bảo vệ session khỏi load lặp và hướng tăng độ tin cậy cho input.
10. Chạy `LevelFlowRulesTests` trong EditMode, sau đó chạy bảng P1–P18 trong PlayMode/Player; ghi kết quả thật theo mẫu mục 15.1.

### 18.3. Đáp án cho luồng chơi

| Bước | `CurrentLevelKey` | `RemainingEnemies` | Kết quả |
| --- | --- | ---: | --- |
| S1 — ngay khi bắt đầu tải | Chưa sẵn sàng hoặc key cũ/rỗng | Không dùng để ra quyết định | `loading=true`, `ready=false`; nút Start lần hai bị từ chối. |
| S2 — rừng ready | `forest_01` | **3** | Scout A HP **18**, Scout B HP **30**, Brute HP **100**. Scout SO vẫn maxHP **30**. |
| S3 — Scout A chết | `forest_01` | **2** | Cổng vẫn khóa vì Scout B và Brute còn sống. |
| S4 — Brute và Scout B chết | `forest_01`, rồi chuyển | **0** trước khi tải | Lần chạm đầu có thể khởi tạo load hang; lần chạm sau bị `loading` chặn. |
| S5 — hang ready | `cave_02` | **4** | Ba Scout và một Brute, không mang actor rừng qua Scene vì `Single`. |
| S6 — hang cleared, boss ready | `boss_03` | **1** sau khi boss load | Trong hang còn 0 trước cổng; boss mới có 1 actor. |
| S7 — boss nhận damage | `boss_03` | **1 → 0** | Sau 200 damage Boss HP 50; sau thêm 50 HP 0, `Died` phát **1 lần**. |
| S8 — kết thúc | `boss_03` | **0** | `IsFinalLevelCleared=true`; không có next level, cần Victory UI. |

**Phân biệt thời điểm trong S4/S6:** ngay khi RequestLoad bắt đầu, `CurrentLevelKey` có thể vẫn là level cũ vì `currentDefinition` chỉ được đổi **sau khi Scene mới initialize thành công**. Trong lúc đó `IsReady=false` và không ai được dùng key/count để xử lý gameplay. Không coi một trạng thái chuyển tiếp giữa hai frame là lỗi dữ liệu nếu policy đã quy định readiness.

### 18.4. Đáp án cho cấu hình lỗi

| Case | Kết quả/biện pháp đúng |
| --- | --- |
| **F1 — marker trùng** | `SceneLevelRoot.Validate` trả false khi `HashSet` thấy `north_gate` hai lần. **Không spawn** và không bật input; Editor scene validation nên chặn trước Player. |
| **F2 — Scene thiếu khỏi build** | Audit scene list phát hiện; `Application.CanStreamedLevelBeLoaded` trả false trong các trường hợp tương ứng và `RequestLoad` không khởi động chuyển màn. Cập nhật đúng active Build Profile. |
| **F3 — Brute thiếu SO** | `LevelCatalogAudit` và `SceneLevelRoot.Validate` phát hiện `Prefab.Archetype==null`. Sửa prefab variant/asset reference, không giảm yêu cầu kill count để lách lỗi. |
| **F4 — trùng levelKey** | Audit báo trùng; `LevelCatalogSO.TryGet("forest_01")` trả false vì có hai matches. Sửa ID/cấu trúc catalog. |
| **F5 — HP70 chỉ tại rừng** | Tạo variant/dữ liệu riêng, ví dụ `Enemy_BruteForestStats.asset` và `Enemy_BruteForest` variant tham chiếu nó; sửa `Level_Forest.Spawns`. Không đổi shared Brute SO nếu hang phải giữ HP100. |
| **F6 — rename Scene file** | Giữ `levelKey=forest_01`, đổi `Level_Forest.SceneName` thành `ForestNorthRevised` và cập nhật Build Profile; kiểm Scene nội bộ vẫn có `SceneLevelRoot.levelKey=forest_01`. |
| **F7 — sửa Scout SO HP40** | Tất cả Scout từ asset đó ở **cả rừng và hang** sẽ khởi tạo với HP40 ở phiên/build dùng cấu hình mới; HP hiện tại của những actor đã spawn **không tự đổi** trừ khi code cập nhật runtime. |
| **F8 — quái đặt tay và spawn runtime** | Trong ForestNorth có **3 Scout instances** (1 tĩnh + 2 spawn), nhưng `RemainingEnemies` chỉ đếm **2 Scout runtime + 1 Brute = 3**. Quái tĩnh không nằm trong spawn registration nên có thể sống sau khi cửa mở. |
| **F9 — double input** | `TryStartCampaign` từ chối khi `loading/started`; `TryAdvance` cần ready + count 0, còn `RequestLoad` đặt `loading=true` trước `StartCoroutine`. Nên có `PlayerInteractor` độc lập và UI button debounce. |

### 18.5. Nhận xét thiết kế từ bài thực hành

- **Scene** trả lời “vật thể/điểm spawn đang ở đâu?”.
- **Prefab Variant** trả lời “instance này có cấu trúc/hình dáng/animation khác base thế nào?”.
- **EnemyArchetypeSO** trả lời “loại quái có cấu hình cân bằng ban đầu ra sao?”.
- **LevelDefinitionSO** trả lời “màn này cần những biến thể quái nào, số lượng bao nhiêu và màn kế tiếp là gì?”.
- **LevelCatalogSO** trả lời “levelKey này trỏ tới định nghĩa nào?”.
- **SceneLevelRoot** trả lời “Scene đã spawn đủ chưa, còn bao nhiêu quái?”.
- **LevelSessionManager** trả lời “đang tải màn nào, khi nào được chuyển, đã sẵn sàng chưa?”.

**Một lỗi, một nguồn sửa:** phân ranh này giúp không phải tìm cùng một giá trị trên ba Prefab/Scene/ScriptableObject khác nhau.

## 19. Lỗi thường gặp và bảng chẩn đoán

| Triệu chứng | Nguyên nhân điển hình | Kiểm/sửa |
| --- | --- | --- |
| Bấm Start không có phản hồi | Button chưa bind adapter `void`, manager chưa có trong Bootstrap. | Kiểm `CampaignStartButton.OnStartPressed`, `Instance` và Console. |
| Scene tải đúng trong Editor nhưng Player fail | Scene không có trong active Build Profile hoặc tên/path sai. | Kiểm build Scene list và `Application.CanStreamedLevelBeLoaded`. |
| Vào rừng nhưng quái không xuất hiện | `LevelDefinitionSO.Spawns` rỗng, Prefab null hoặc marker sai ID. | Inspector và `SceneLevelRoot.Validate`. |
| Có nhiều quái hơn plan | Đặt sẵn quái trong Scene cộng với runtime spawn, hoặc load lặp. | Hierarchy, session busy flag, root ownership. |
| Hai Scout cùng mất HP khi đánh một con | Code ghi vào shared SO hoặc static HP. | Đổi sang `EnemyActor.currentHealth` instance field. |
| Brute thay đổi stats ở cả hai màn | Hai variants cùng tham chiếu một archetype asset. | Tạo data/variant riêng nếu cần khác nhau. |
| Prefab Variant không nhận sửa base | Property đã bị override ở variant/instance. | Xem Overrides, Apply/Revert đúng tầng. |
| Artist sửa variant nhưng Scene không đổi | Scene đang dùng bản prefab copy/instance khác hoặc asset reference không trỏ variant đó. | Kiểm Prefab Mode và `SpawnEntry.Prefab`. |
| Missing SceneLevelRoot | Gameplay Scene chưa tạo root hoặc có hai root. | Root preflight, mỗi Scene một owner. |
| Player xuất hiện trong tường | SpawnMarker sai vị trí hoặc CharacterController/Rigidbody chưa reset. | Marker, physics, NavMesh/Collider. |
| Quái chết nhưng RemainingEnemies không giảm | Event `Died` không phát hoặc spawn không được đăng ký. | `EnemyActor.ApplyDamage` và `SceneLevelRoot.HandleEnemyDied`. |
| Quái bị đếm giảm hai lần | Callback death gọi lặp hoặc hai hệ đếm riêng. | Guard `dead` và `spawned.Remove(actor)`. |
| Cổng qua màn trước khi giết hết quái | Portal tự gọi `LoadSceneAsync`, bỏ qua session gate. | Chỉ dùng `TryAdvance`, kiểm count và readiness. |
| Chạm cổng hai lần tải hai Scene | Không đặt loading flag ngay khi nhận yêu cầu. | `RequestLoad` đặt flag đồng bộ trước coroutine. |
| Scene đã tải nhưng input không bật | Initialize fail vì marker/prefab không hợp lệ. | Console/validation, recovery UI; không bật input để che lỗi. |
| Vào Boss rồi không đi tiếp | `NextLevelKey` rỗng theo thiết kế. | Dùng `IsFinalLevelCleared` và Victory UI. |
| Các script Scene tham chiếu object đã bị Destroy | Giữ refs qua unload trong persistent singleton. | Tách Scene-owned refs, reset khi load, không giữ root cũ. |
| UI/audio bị nhân đôi sau ba Scene | Persistent và Scene-local services cùng tồn tại. | Xác định owner UI/Audio, kiểm AudioListener. |
| Android FPS giảm khi vào Hang | Spawn nhiều kẻ địch/Animator/NavMesh/texture khác nhau, GC/overdraw. | Unity Profiler + Player GPU/CPU/memory trên thiết bị thật. |
| Sau rename file asset, references bị mất | Xóa/tạo lại asset meta, di chuyển ngoài Unity sai quy trình. | Giữ GUID/`.meta`, thao tác qua Unity Editor và kiểm VCS. |
| Code Editor audit làm Player compile fail | Để `using UnityEditor` trong runtime assembly. | Dời vào `Editor` assembly, dùng `#if UNITY_EDITOR` khi thích hợp. |

## 20. Checklist nghiệm thu của bài thực hành tổng hợp

- **Scene ownership rõ:** Bootstrap chỉ chứa persistent session/UI đầu, mỗi gameplay Scene có đúng một SceneLevelRoot và markers.
- **Prefab Variant thật:** Scout/Brute/Boss có quan hệ kế thừa phù hợp với Enemy_Base; chỉ override khác biệt cần thiết.
- **SO chỉ lưu config:** EnemyArchetypeSO/LevelDefinitionSO/LevelCatalogSO không bị mutate bởi gameplay runtime.
- **Không trùng nguồn sự thật:** enemy stats không hardcode thêm ở mỗi Scene; spawn count nằm ở LevelDefinition, không có quái tĩnh vô ý.
- **ID ổn định:** levelKey/markerId hợp lệ; nextLevelKey resolve, SceneName đúng và nằm trong active Build Profile.
- **Spawn đầy đủ trước ready:** validate toàn bộ plan, instantiate đúng variants/count, không chấp nhận partial init.
- **Player được đặt an toàn:** entry marker có tọa độ hợp lệ, CharacterController/physics và camera được kiểm.
- **HP độc lập:** trúng đòn một Scout không thay máu Scout khác hoặc archetype asset.
- **Death idempotent:** `Died` một lần, `RemainingEnemies` không âm, cleanup không được tính là kill.
- **Session duy nhất:** `DontDestroyOnLoad` chỉ áp cho owner; không double Start/portal load.
- **Chuyển màn đúng điều kiện:** khi còn quái thì khóa, khi hết và có next thì chuyển, màn cuối hiển thị hoàn thành.
- **UI/Audio nhất quán:** bindings sống/huỷ đúng Scene, không có duplicate listener hoặc controls chạy trong lúc loading.
- **Validation nhiều lớp:** Editor audit, EditMode NUnit, PlayMode/Player smoke, negative fixtures và kiểm assets trước build.
- **Có số liệu Player:** thời gian load, CPU/GPU frame time, memory, Instantiate/Destroy, Scene unload và device behavior.
- **Không tuyên bố QA khi chỉ viết code:** đánh dấu `NOT TESTED` cho những test chưa thực chạy bằng Unity Editor/Player.

## Ghi nhớ

**Tổ chức màn chơi tốt là đặt mỗi loại dữ liệu và hành vi ở đúng nơi sở hữu.** Dùng **Scene** cho bố cục và `SpawnMarker`, **Prefab Variant** cho những phiên bản hình dáng/animation cùng hành vi nền, **ScriptableObject** cho cấu hình kẻ địch và đợt spawn, còn **runtime Actor/LevelRoot/Session** để giữ HP, kill count, readiness và chuyển Scene. Catalog ánh xạ `levelKey` ổn định sang Scene; `LevelSessionManager` tải bằng `SceneManager.LoadSceneAsync`, kiểm đầy đủ các references rồi mới bật input. Kết hợp **Editor validation + NUnit + PlayMode/Player smoke** để bảo đảm Rừng, Hang và Đấu trùm đều chạy theo một kiến trúc thống nhất. Khi cần đổi số quái, cân bằng Brute hoặc di chuyển spawn point, hãy sửa **đúng một nguồn dữ liệu**, không sao chép logic sang từng Scene.
