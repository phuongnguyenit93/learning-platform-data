# Thiết kế schema dữ liệu lưu và định danh đối tượng trong Unity

## 1. Bài toán: tải lại đúng **trạng thái**, không chỉ dựng lại scene

Người chơi thoát game khi đang ở làng: nhân vật còn **72/100 HP**, kho có **Gỗ ×7** và **Đá ×3**, rương bên cổng đã mở, một quái vật được sinh lúc chạy game vẫn đang tồn tại. Sau khi mở game lại, điều người chơi mong muốn là **những trạng thái ấy tiếp tục đúng**, kể cả khi đội phát triển đổi tên GameObject, đổi thứ tự Hierarchy hoặc phát hành bản cập nhật mới.

Nếu chỉ lưu `transform.position` và một mảng số lượng vật phẩm, bạn chưa trả lời được các câu hỏi quan trọng: **rương nào** đã mở, hai stack Gỗ cùng loại có bị trộn vào nhau không, ID của prefab khác gì ID của bản sao được spawn, và save phiên bản cũ có đọc được bằng code mới không?

Trong chương **Lưu tiến trình** của module **GAME_UNITY**, bài này tập trung vào hai quyết định nền tảng:

1. **Schema dữ liệu lưu:** cấu trúc, kiểu dữ liệu, version, quy tắc kiểm tra và di trú.
2. **Định danh đối tượng:** khóa ổn định dùng để tìm đúng vật thể khi khôi phục, độc lập với reference trong RAM.

Đây là một phần của quy trình phát triển game Unity từ scene, prefab, C# và MonoBehaviour đến quản lý tài nguyên, phát hành bản build và kiểm thử trên thiết bị đích. Bài thực hành dùng `JsonUtility` để người học nhìn rõ dữ liệu thực; với dự án lớn có thể thay serializer hoặc storage provider nhưng vẫn cần giữ các nguyên tắc schema/identity.

### Kết quả học tập

- Xác định **những trạng thái cần lưu** và loại bỏ dữ liệu có thể tính lại từ prefab/asset.
- Tạo DTO có `schemaVersion`, player, inventory, trạng thái rương và đối tượng sinh động.
- Phân biệt **content ID, scene object ID, runtime instance ID, save/run ID** và ID của slot/stack.
- Gắn ID ổn định cho **scene-placed object**, phát hiện ID trùng khi duplicate prefab.
- Nạp JSON phiên bản cũ qua **migration**, kiểm tra dữ liệu trước khi áp vào gameplay.
- Khôi phục theo thứ tự đúng khi scene, prefab, inventory và hệ thống khác có vòng đời riêng.
- Lập ma trận kiểm thử save/load, scene reload, chuyển phiên bản và hỏng file.

**Phạm vi:** Hướng dẫn dành cho Unity 6. Các API thuộc `UnityEditor` **chỉ chạy trong Editor**, không nằm trong player build. Các ví dụ lưu đĩa là bản minh họa, chưa thay thế một hệ thống lưu an toàn trước mất điện hoặc đồng bộ cloud trong sản phẩm thương mại.

## 2. Vẽ ranh giới: dữ liệu lưu khác dữ liệu định nghĩa

Một file save tốt ghi **sự thay đổi của thế giới**, không sao chép cả cây GameObject hoặc ScriptableObject.

| Loại | Ví dụ | Có nên ghi vào save? | Tại sao? |
| --- | --- | --- | --- |
| **Định nghĩa tĩnh** | `ItemDefinition`: icon, tên, max stack, prefab | **Không sao chép toàn bộ** | Asset/catalog đã nằm trong bản build hoặc Addressables |
| **Khóa nội dung** | `itemId = "material.wood"` | **Có** | Dùng khóa này tìm lại định nghĩa khi load |
| **Trạng thái Player** | HP, vị trí, quest flags | **Có** nếu có ý nghĩa với tiến trình | Thay đổi trong gameplay |
| **Kho đồ** | Mỗi stack, slot, số lượng | **Có** | Cần khôi phục đúng vật phẩm và thứ tự |
| **Vật thể đặt sẵn** | Rương `sceneObjectId` đã mở | **Có**, lưu trạng thái theo ID | Prefab gốc vẫn tồn tại trong scene |
| **Vật thể được spawn** | Instance có `instanceId` và `prefabKey` | **Có** nếu cần tồn tại qua phiên chơi | Khi load phải tạo lại instance tương ứng |
| **Trạng thái tạm thời** | Particle spark đang chạy, hover UI, cache texture | Thường **không** | Có thể dựng lại từ trạng thái gameplay |
| **Reference runtime** | `GameObject`, `Transform`, `GetInstanceID()` | **Không lưu trực tiếp** | Không phải định danh ổn định giữa các lần chạy |

Ví dụ với Gỗ: save chỉ cần `itemId`, `quantity`, `slotIndex` và khóa stack nếu cần; tên, icon và prefab được tra lại từ **Item Catalog** tại phiên bản game hiện tại. Nếu người thiết kế đổi tên hiển thị từ “Gỗ” thành “Khúc gỗ”, save cũ không cần cập nhật chỉ vì thay nội dung UI.

### 2.1. Định nghĩa hợp đồng dữ liệu trước khi viết code

Một schema cần trả lời rõ:

- **Ai là owner?** Save coordinator tập hợp snapshot từ player, inventory và các saveable object; không để mỗi MonoBehaviour tự ý ghi chung một file.
- **Đơn vị đo?** Vị trí world space theo quy ước scene, HP số nguyên, thời gian UTC và tốc độ theo thiết kế.
- **Khóa nào ổn định?** `sceneKey` do thiết kế kiểm soát; `itemId` từ catalog; `sceneObjectId` của từng instance đặt trong scene.
- **Mặc định khi thiếu?** Một trường mới có thể nhận giá trị mặc định thông qua migration, nhưng ID quan trọng bị thiếu phải báo lỗi thay vì âm thầm tạo rương khác.
- **Quy tắc nguồn sự thật?** Gameplay quyết định số lượng và trạng thái quest; DTO là **ảnh chụp tại thời điểm lưu**, không phải model gameplay sống.

## 3. Năm loại ID không được trộn lẫn

| ID | Xác định | Nguồn sinh/chính sách | Lưu trong DTO nào? |
| --- | --- | --- | --- |
| **Content ID** | *Loại* vật phẩm/prefab/quest | Catalog có key do team giữ ổn định | `itemId`, `prefabKey` |
| **Scene key** | Cảnh/level logic | Khóa thiết kế như `scene.village` | `sceneKey` |
| **Scene object ID** | *Một instance* đặt sẵn trong scene | Gán trong Editor, ghi vào scene/prefab instance override | `sceneObjectId` |
| **Spawn instance ID** | Một instance được tạo **trong lúc chơi** | Sinh một lần khi spawn, rồi giữ lại trong save | `instanceId` |
| **Stack/run ID** | Một stack kho hoặc một phiên tiến trình | Sinh khi tạo thực thể logic, giữ qua save/load | `stackId`, `runId` |

**Không dùng** `gameObject.name`, đường dẫn Hierarchy, tọa độ world hoặc `GetInstanceID()` làm persistent ID. Tên/đường dẫn và vị trí có thể thay đổi khi thiết kế scene; `GetInstanceID()` của Unity chỉ ổn định cho **instance đang sống trong session hiện tại**, và tài liệu Unity xác nhận ID này có thể đổi giữa các phiên chạy.

**Không dùng trực tiếp** `UnityEditor.GlobalObjectId` trong player build: nó là API Editor cho định danh đối tượng authoring. Có thể dùng nó trong công cụ phát triển để hỗ trợ sinh mapping, nhưng runtime phải được cấp **một khóa đã serialize vào nội dung build** hoặc hệ thống ID tương đương. `GlobalObjectId` của đối tượng scene cũng có thể đổi khi chuyển đối tượng sang scene khác.

### 3.1. Khi nào ID phải sinh mới?

- Duplicate một **scene-placed chest** để tạo rương khác → **ID instance mới**.
- Tạo hai vật phẩm cùng loại `material.wood` → **ItemId giống**, nhưng nếu cần phân biệt từng stack → **stackId khác**.
- Spawn thêm một Enemy từ cùng `PFB_Guard` → **prefabKey giống**, **instanceId khác**.
- Save và load lại một rương đã tồn tại → **giữ nguyên sceneObjectId**.
- Di chuyển rương sang vị trí khác trong **cùng scene** → **giữ ID**.
- Di chuyển một rương giữa các scene logic → phải có **quy tắc migration** nếu muốn kế thừa trạng thái; không tự coi nó là đối tượng mới chỉ vì chuyển file scene.

### 3.2. GUID dạng chuỗi

Trong ví dụ ta lưu GUID dưới dạng chuỗi 32 ký tự hex được tạo bằng `Guid.NewGuid().ToString("N")`, ví dụ:

```text
sceneKey       = "scene.village"
sceneObjectId  = "43a0bd6d90d84f5f95a3a1ae4b694f7d"
itemId         = "material.wood"
stackId        = "stack-wood-01"
prefabKey      = "enemy.guard"
```

Chuỗi GUID có xác suất trùng rất thấp nhưng **không thay thế bước validation**. Đây không phải khóa bí mật; không dùng GUID để kiểm tra quyền sở hữu vật phẩm trên server. Với save từ client, game server (nếu authoritative) vẫn phải xác thực trạng thái và giao dịch.

## 4. Thiết kế DTO phiên bản 2: dùng dữ liệu thuần

Tạo file `SaveDtos.cs`. Các lớp này không kế thừa `MonoBehaviour` hoặc `ScriptableObject` và không lưu reference tới GameObject, Renderer, AudioClip hay prefab. Unity `JsonUtility` serialize **field** được hỗ trợ, `[Serializable]`, mảng và `List<T>`; **Dictionary** và nhiều cấu trúc generic/phức hợp không được hỗ trợ trực tiếp theo luật serialization cơ bản.

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.Saves
{
    [Serializable]
    public sealed class SaveGameV2
    {
        public int schemaVersion = 2;
        public string runId;
        public string sceneKey;
        public long savedAtUtcSeconds;
        public PlayerStateDto player = new PlayerStateDto();
        public List<ItemStackDto> inventory = new List<ItemStackDto>();
        public List<ChestStateDto> chests = new List<ChestStateDto>();
        public List<SpawnStateDto> spawns = new List<SpawnStateDto>();
    }

    [Serializable]
    public sealed class PlayerStateDto
    {
        public Vector3 position;
        public int currentHealth;
        public int maxHealth;
    }

    [Serializable]
    public sealed class ItemStackDto
    {
        public string stackId;
        public string itemId;
        public int slotIndex;
        public int quantity;
    }

    [Serializable]
    public sealed class ChestStateDto
    {
        public string sceneObjectId;
        public bool opened;
    }

    [Serializable]
    public sealed class SpawnStateDto
    {
        public string instanceId;
        public string prefabKey;
        public Vector3 position;
        public Quaternion rotation;
    }
}
```

### 4.1. Ví dụ JSON minh họa

```json
{
  "schemaVersion": 2,
  "runId": "run-0001",
  "sceneKey": "scene.village",
  "savedAtUtcSeconds": 1700000000,
  "player": {
    "position": { "x": 2.0, "y": 0.0, "z": 5.0 },
    "currentHealth": 72,
    "maxHealth": 100
  },
  "inventory": [
    { "stackId": "stack-wood-01", "itemId": "material.wood",
      "slotIndex": 0, "quantity": 7 },
    { "stackId": "stack-stone-01", "itemId": "material.stone",
      "slotIndex": 1, "quantity": 3 }
  ],
  "chests": [
    {
      "sceneObjectId": "43a0bd6d90d84f5f95a3a1ae4b694f7d",
      "opened": true
    }
  ],
  "spawns": []
}
```

`runId` ở JSON là chuỗi minh họa; bản chơi thật có thể sinh bằng GUID khi **New Game** và giữ nguyên qua các lần **Save**/**Continue**. `savedAtUtcSeconds` là timestamp ví dụ, **không đại diện thời điểm hiện tại**. Tất cả field runtime thuộc DTO; ở bản build, vị trí hoặc object state cần được gán lại đúng owner sau khi đã load scene.

### 4.2. Quy tắc schema cần được ghi rõ

| Field | Kiểu | Ràng buộc | Khi thay đổi trong tương lai |
| --- | --- | --- | --- |
| `schemaVersion` | int | Version được hỗ trợ: 1 hoặc 2 trong demo | Tăng version khi cần migration |
| `runId` | string | Không rỗng; giữ nguyên trong một lượt tiến trình | Không đổi khi overwrite cùng lượt chơi |
| `sceneKey` | string | Phải có trong registry scene | Dùng alias/migration khi đổi key |
| `player.position` | Vector3 | Ba số hữu hạn; phù hợp vị trí spawn | Nếu đổi hệ tọa độ, migration |
| `currentHealth/maxHealth` | int | `0 ≤ HP ≤ maxHealth`, maxHealth hợp lệ | Chuyển giá trị nếu đổi luật gameplay |
| `inventory[]` | List | `stackId` duy nhất, `itemId` tra được catalog, quantity dương | Map item ID cũ sang mới |
| `chests[]` | List | `sceneObjectId` không trùng, trạng thái bool | Nếu object bị xóa, đặt chính sách orphan |
| `spawns[]` | List | `instanceId` duy nhất, prefabKey hợp lệ | Registry prefab, fallback/skip theo thiết kế |

**Không giả định JSON “parse được” tức save “hợp lệ”.** Ví dụ HP âm, hai chest cùng ID, slot trùng, position NaN hoặc `sceneKey` của cảnh khác đều cần được xử lý trước khi áp vào scene.

## 5. Định danh rương đặt sẵn trong scene — không cấp ID lúc chơi

### 5.1. Runtime component chứa ID đã được ghi trong scene

Tạo file `ScenePersistentId.cs` và gắn vào **đối tượng đặt trong scene** cần lưu trạng thái.

```csharp
using UnityEngine;

namespace MiniRunner.Saves
{
    [DisallowMultipleComponent]
    public sealed class ScenePersistentId : MonoBehaviour
    {
        [SerializeField] private string _id;

        public string Id => _id;
    }
}
```

Không đặt `_id = Guid.NewGuid()` trong `Awake` hoặc `Start`: nếu scene mới load lại mà runtime tạo ID khác, save cũ không tìm được đối tượng. **ID phải được cấp một lần ở Editor và được serialize** vào đối tượng scene (hoặc hệ thống mapping có tính ổn định tương đương).

**Đối với prefab source:** để trường ID **trống** trong asset prefab. Khi kéo prefab vào scene, gán ID **trên prefab instance**, lưu property override vào scene. Nếu lưu sẵn một ID trong prefab asset, tất cả bản sao có thể mang **cùng ID**.

### 5.2. Công cụ Editor gán ID cho object được chọn

Tạo file `Assets/Editor/ScenePersistentIdTool.cs` **trong Unity project khi thực hành**; không đặt code này trong thư mục runtime thông thường. Công cụ chỉ gán ID **còn trống**, kiểm tra trùng ID trong các scene đã load và từ chối chạy khi đang mở Prefab Mode.

```csharp
using System;
using System.Collections.Generic;
using MiniRunner.Saves;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class ScenePersistentIdTool
{
    [MenuItem("Tools/Saves/Assign Missing Scene IDs")]
    private static void AssignMissingIds()
    {
        if (PrefabStageUtility.GetCurrentPrefabStage() != null)
        {
            Debug.LogError(
                "Đóng Prefab Mode trước khi cấp ID cho scene instances.");
            return;
        }

        var seen = new HashSet<string>(StringComparer.Ordinal);
        bool hasDuplicates = false;
        var all = UnityEngine.Object.FindObjectsByType<
            ScenePersistentId>(
            FindObjectsInactive.Include, FindObjectsSortMode.None);

        foreach (ScenePersistentId item in all)
        {
            if (!item.gameObject.scene.isLoaded ||
                string.IsNullOrWhiteSpace(item.Id))
                continue;

            if (!seen.Add(item.Id))
            {
                Debug.LogError(
                    "ID bị trùng: " + item.Id, item);
                hasDuplicates = true;
            }
        }

        if (hasDuplicates)
        {
            Debug.LogError(
                "Sửa/clear ID của bản sao bị trùng trước khi gán mới.");
            return;
        }

        int changed = 0;
        foreach (GameObject selected in Selection.gameObjects)
        {
            if (!selected.scene.isLoaded ||
                PrefabUtility.IsPartOfPrefabAsset(selected))
                continue;

            var components =
                selected.GetComponentsInChildren<ScenePersistentId>(true);

            foreach (ScenePersistentId item in components)
            {
                if (!string.IsNullOrWhiteSpace(item.Id)) continue;

                string newId;
                do
                {
                    newId = Guid.NewGuid().ToString("N");
                }
                while (!seen.Add(newId));

                // Ghi vào field được serialize, hỗ trợ Undo.
                var serialized = new SerializedObject(item);
                serialized.FindProperty("_id").stringValue = newId;
                serialized.ApplyModifiedProperties();

                // Bảo toàn override khi item nằm trong prefab instance.
                PrefabUtility.RecordPrefabInstancePropertyModifications(
                    item);
                EditorSceneManager.MarkSceneDirty(item.gameObject.scene);
                changed++;
            }
        }

        Debug.Log("Đã gán ID cho " + changed + " scene object(s).");
    }
}
```

**Quy trình:** chọn rương trong **Hierarchy**, mở **Tools → Saves → Assign Missing Scene IDs**; xác nhận ID có giá trị trong Inspector, lưu scene, **thoát Play Mode và mở scene lại** để kiểm tra ID vẫn giữ. Lặp khi thêm instance mới.

Khi **Duplicate** một rương đã có ID, hai instance thường sao chép cả chuỗi ID; công cụ sẽ **báo trùng và không âm thầm chọn bản nào để đổi**. Hãy quyết định bản nào là rương cũ cần giữ trạng thái, xóa ID trên rương **mới được duplicate**, sau đó gán lại cho bản mới. Tự sửa cả hai ID sẽ làm save cũ mất tham chiếu tới rương đã tồn tại.

**Giới hạn kiểm tra:** Script chỉ quét các scene **đang được mở trong Editor**, không phải tất cả scene nằm trong project hoặc Addressables. Một quy trình production nên có validation/CI riêng cho scene build, scene additive và prefab variants. `GlobalObjectId` có thể hỗ trợ công cụ authoring nhưng vẫn không được gọi trong player.

## 6. Lưu/khôi phục đối tượng scene bằng registry ID → component

Tạo prefab rương với GameObject chứa `ScenePersistentId` và `ChestSaveable`. Hai child `ClosedVisual` và `OpenVisual` đại diện trạng thái nhìn thấy; logic thưởng vật phẩm vẫn do gameplay quản lý.

### 6.1. ChestSaveable.cs

```csharp
using UnityEngine;

namespace MiniRunner.Saves
{
    [RequireComponent(typeof(ScenePersistentId))]
    public sealed class ChestSaveable : MonoBehaviour
    {
        [SerializeField] private bool _opened;
        [SerializeField] private GameObject _closedVisual;
        [SerializeField] private GameObject _openVisual;

        public string PersistentId =>
            GetComponent<ScenePersistentId>().Id;

        private void Awake() => ApplyVisuals();

        public void Open()
        {
            if (_opened) return;
            _opened = true;
            ApplyVisuals();
            // Quest/loot reward xử lý ở gameplay riêng;
            // Restore KHÔNG được trao thưởng lần nữa.
        }

        public ChestStateDto Capture()
        {
            return new ChestStateDto
            {
                sceneObjectId = PersistentId,
                opened = _opened
            };
        }

        public void Restore(ChestStateDto data)
        {
            if (data == null) return;
            _opened = data.opened;
            ApplyVisuals();
        }

        private void ApplyVisuals()
        {
            if (_closedVisual != null)
                _closedVisual.SetActive(!_opened);
            if (_openVisual != null)
                _openVisual.SetActive(_opened);
        }
    }
}
```

**Phân biệt `Open` và `Restore`:** Khi người chơi tương tác, `Open` thay đổi gameplay, có thể phát quest event hoặc cấp loot **một lần**. Khi load save, `Restore` chỉ đặt lại trạng thái đã xác thực; **không gọi sự kiện nhặt đồ hay trao thưởng** lần nữa. Đây là cách tránh lỗi nhân đôi phần thưởng khi load.

### 6.2. SceneSaveCoordinator.cs — tập hợp theo sceneKey và ID

Script dưới đây minh họa một scene có Player Transform, HP và rương. Phần inventory/spawn trong DTO giữ mảng rỗng **cho tới khi được nối với hệ thống gameplay tương ứng**; không coi đó là implementation production đầy đủ.

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.Saves
{
    public sealed class SceneSaveCoordinator : MonoBehaviour
    {
        [SerializeField] private string _sceneKey = "scene.village";
        [SerializeField] private Transform _player;
        [SerializeField, Min(1)] private int _demoMaxHealth = 100;
        [SerializeField] private int _demoCurrentHealth = 72;

        private string _runId;

        private void Awake()
        {
            // Sinh một lần cho một NEW GAME, không mỗi lần Save.
            _runId = Guid.NewGuid().ToString("N");
        }

        public bool TryCapture(out SaveGameV2 output)
        {
            output = null;
            if (_player == null ||
                string.IsNullOrWhiteSpace(_sceneKey))
            {
                Debug.LogError(
                    "Thiếu Player hoặc sceneKey.", this);
                return false;
            }

            var states = new List<ChestStateDto>();
            var ids = new HashSet<string>(StringComparer.Ordinal);

            var chests = FindObjectsByType<ChestSaveable>(
                FindObjectsInactive.Include,
                FindObjectsSortMode.None);

            foreach (ChestSaveable chest in chests)
            {
                if (chest.gameObject.scene != gameObject.scene)
                    continue;

                string id = chest.PersistentId;
                if (string.IsNullOrWhiteSpace(id) || !ids.Add(id))
                {
                    Debug.LogError(
                        "Rương thiếu/trùng PersistentId: " +
                        chest.name, chest);
                    return false; // Không viết save thiếu đối tượng.
                }

                states.Add(chest.Capture());
            }

            output = new SaveGameV2
            {
                runId = _runId,
                sceneKey = _sceneKey,
                savedAtUtcSeconds =
                    DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                player = new PlayerStateDto
                {
                    position = _player.position,
                    currentHealth = _demoCurrentHealth,
                    maxHealth = Mathf.Max(1, _demoMaxHealth)
                },
                chests = states
                // inventory, spawns: dùng List rỗng do DTO khởi tạo.
            };

            return SaveSchemaCodec.TryValidate(
                output, out _);
        }

        public bool TryRestore(SaveGameV2 data)
        {
            if (!SaveSchemaCodec.TryValidate(data, out string error))
            {
                Debug.LogError("Save không hợp lệ: " + error, this);
                return false;
            }

            if (data.sceneKey != _sceneKey || _player == null)
            {
                Debug.LogError(
                    "Sai sceneKey hoặc thiếu Player.", this);
                return false;
            }

            var map = new Dictionary<string, ChestSaveable>(
                StringComparer.Ordinal);

            var chests = FindObjectsByType<ChestSaveable>(
                FindObjectsInactive.Include,
                FindObjectsSortMode.None);

            foreach (ChestSaveable chest in chests)
            {
                if (chest.gameObject.scene != gameObject.scene)
                    continue;

                string id = chest.PersistentId;
                if (string.IsNullOrWhiteSpace(id) ||
                    map.ContainsKey(id))
                {
                    Debug.LogError(
                        "Scene thiếu/trùng PersistentId.", chest);
                    return false;
                }
                map.Add(id, chest);
            }

            // Tất cả kiểm tra quan trọng hoàn thành trước khi đổi trạng thái.
            _runId = data.runId;
            _demoMaxHealth = data.player.maxHealth;
            _demoCurrentHealth = data.player.currentHealth;
            _player.position = data.player.position;

            foreach (ChestStateDto state in data.chests)
            {
                if (map.TryGetValue(state.sceneObjectId,
                    out ChestSaveable chest))
                {
                    chest.Restore(state);
                }
                else
                {
                    Debug.LogWarning(
                        "Save tham chiếu rương không còn trong scene: " +
                        state.sceneObjectId, this);
                }
            }
            return true;
        }
    }
}
```

**Giới hạn của demo:** Cập nhật `_player.position` chỉ phù hợp để minh họa một Transform thông thường. Nếu Player dùng `CharacterController`, `Rigidbody` hoặc network movement, cần sử dụng **API di chuyển/teleport và thứ tự bật/tắt controller phù hợp**, đồng thời cập nhật vận tốc, checkpoint, camera follow theo thiết kế. Đừng ghi đè Transform trong lúc physics/Animator/network đang sở hữu di chuyển.

**Rương bị phá hủy:** `FindObjectsByType` chỉ tìm được object còn trong scene, kể cả inactive. Nếu gameplay gọi `Destroy(chest.gameObject)` rồi mới Save, rương đã mất khỏi registry và `Capture` không thể ghi dấu “đã phá hủy”. Phải lưu **tombstone/removed ID** trong world-state service trước khi Destroy, hoặc chỉ ẩn/disable rương và giữ component saveable để capture được. **Không coi “không có record” là “đã phá hủy” nếu schema không định nghĩa rõ.**

### 6.3. Capture/Restore không phải lưu tất cả mọi thứ

Để nối hệ inventory thật, dùng một adapter độc lập chuyển **stack hiện thời** thành `List<ItemStackDto>`. Khi restore, adapter kiểm tra catalog ID, maxStack, slotIndex và yêu cầu gameplay dựng lại stack; **không sửa trực tiếp Text của UI**. Đối với quest, enemy AI hoặc door state, bổ sung các DTO riêng có ID và version policy rõ, tránh nhét reference tới MonoBehaviour vào một JSON tùy ý.

## 7. Đối tượng sinh ở runtime cần hai khóa

Đối tượng scene-placed đã tồn tại sau khi load scene; nhưng một quái được sinh bởi spawner trong Play Mode **không tồn tại trong scene gốc**. Một record save cần ít nhất:

```text
instanceId:  "0a0120d1502443dba4e392ca74b76515"  (duy nhất cho instance)
prefabKey:   "enemy.guard"                        (catalog / Addressables)
position:    (4, 0, 9)
rotation:    Quaternion.identity
```

- **`prefabKey`** tìm đúng **loại prefab** trong catalog. Hai Guard cùng dùng prefabKey.
- **`instanceId`** nhận diện **một Guard cụ thể** để lưu HP, trạng thái quest, đã bị tiêu diệt chưa, quan hệ với spawner.
- **`sceneKey`** của save xác định nơi nó được dựng lại. Nếu có nhiều scene additive, mỗi spawn có thể cần thêm key scene riêng.

Ví dụ tạo ID **một lần khi spawn**:

```csharp
using System;
using UnityEngine;

namespace MiniRunner.Saves
{
    public sealed class RuntimeSpawnIdentity : MonoBehaviour
    {
        [SerializeField] private string _instanceId;
        public string InstanceId => _instanceId;

        // Gameplay gọi khi vừa Instantiate prefab THẬT.
        public void InitializeNew()
        {
            if (!string.IsNullOrEmpty(_instanceId)) return;
            _instanceId = Guid.NewGuid().ToString("N");
        }

        // Loader gọi sau khi Instantiate từ record đã lưu.
        public void RestoreId(string savedId)
        {
            if (string.IsNullOrWhiteSpace(savedId))
                throw new ArgumentException("Instance ID rỗng.");

            _instanceId = savedId;
        }
    }
}
```

**Đặt `_instanceId` trống trong prefab nguồn.** Nếu dùng `InitializeNew` trong `Awake` và `RestoreId` sau Instantiate, có một khoảng thời gian instance đã có **ID tạm khác**: các subsystem lắng nghe `Awake/OnEnable` có thể ghi ID sai. Ví dụ trên **không tự sinh ID trong Awake**; spawner/loader phải điều phối trước khi đăng ký instance vào registry. Nếu cần mọi component có ID ngay trong Awake, dùng **factory khởi tạo/state registration hai giai đoạn** rõ ràng thay vì tự sinh và ghi đè tùy tiện.

Khi load:

1. Đọc và xác minh `prefabKey` (không coi chuỗi từ save là đường dẫn file tùy ý).
2. Load prefab từ catalog/Addressables, Instantiate vào **đúng scene**, lấy `RuntimeSpawnIdentity`.
3. Gọi `RestoreId(savedId)` trước khi đăng ký instance vào game systems; apply position/rotation/state.
4. Phát event **WorldRestored** sau khi tất cả đối tượng và tham chiếu chéo đã được khôi phục.
5. Kiểm tra trùng instanceId; hai record có cùng ID phải bị từ chối hoặc xử lý theo chính sách xác định, không âm thầm tạo hai bản sao.

Nếu game multiplayer có server authoritative, instance ID và quyền spawn phải do server hoặc hệ thống có thẩm quyền xác nhận; không chấp nhận mọi prefabKey/quantity từ save do client tự sửa.

## 8. Schema version và migration: đừng để bản cập nhật phá save cũ

Giả sử **V1** chỉ có `sceneKey`, `playerPosition` và `playerHealth`; **V2** thêm `runId`, maxHealth, inventory và trạng thái rương. Nếu nạp trực tiếp JSON V1 vào DTO V2, bạn có thể nhận HP bằng 0 hoặc field null mà không biết đang đọc nhầm schema.

**Quy tắc versioning:**

- Tăng `schemaVersion` khi đổi cấu trúc hoặc **nghĩa** của trường (ví dụ centimet → mét).
- Viết hàm migration **rõ ràng từng bước**: V1 → V2, sau này V2 → V3.
- Với version tương lai mà build hiện tại chưa hiểu, **không tự overwrite save cũ** bằng file trắng.
- Sau migration, **validate** rồi mới áp state vào gameplay; chỉ ghi lại schema mới khi đã có backup và load thành công.

### 8.1. SaveSchemaCodec.cs — đọc V1/V2 và kiểm tra dữ liệu

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.Saves
{
    [Serializable]
    public sealed class SaveHeaderDto
    {
        public int schemaVersion;
    }

    [Serializable]
    public sealed class SaveGameV1Dto
    {
        public int schemaVersion;
        public string sceneKey;
        public Vector3 playerPosition;
        public int playerHealth;
    }

    public static class SaveSchemaCodec
    {
        public const int CurrentVersion = 2;

        public static bool TryDecode(
            string json, out SaveGameV2 data, out string error)
        {
            data = null;
            error = null;

            if (string.IsNullOrWhiteSpace(json))
            {
                error = "File JSON trống.";
                return false;
            }

            try
            {
                var header = JsonUtility.FromJson<SaveHeaderDto>(json);
                if (header == null)
                {
                    error = "Không đọc được save header.";
                    return false;
                }

                if (header.schemaVersion == CurrentVersion)
                {
                    data = JsonUtility.FromJson<SaveGameV2>(json);
                }
                else if (header.schemaVersion == 1)
                {
                    var old = JsonUtility.FromJson<SaveGameV1Dto>(json);
                    if (old == null)
                    {
                        error = "Save V1 không hợp lệ.";
                        return false;
                    }

                    // Chính sách migration demo: V1 có HP tối đa 100.
                    data = new SaveGameV2
                    {
                        runId = Guid.NewGuid().ToString("N"),
                        sceneKey = old.sceneKey,
                        player = new PlayerStateDto
                        {
                            position = old.playerPosition,
                            maxHealth = 100,
                            currentHealth =
                                Mathf.Clamp(old.playerHealth, 0, 100)
                        }
                    };
                    // Các List V2 mới được khởi tạo trống.
                }
                else
                {
                    error = "Không hỗ trợ schemaVersion = " +
                            header.schemaVersion;
                    return false;
                }
            }
            catch (Exception e)
            {
                error = "Lỗi parse/migrate: " + e.GetType().Name;
                data = null;
                return false;
            }

            if (!TryValidate(data, out error))
            {
                data = null;
                return false;
            }

            return true;
        }

        public static bool TryValidate(
            SaveGameV2 data, out string error)
        {
            error = null;
            if (data == null ||
                data.schemaVersion != CurrentVersion ||
                string.IsNullOrWhiteSpace(data.runId) ||
                string.IsNullOrWhiteSpace(data.sceneKey) ||
                data.player == null)
            {
                error = "Thiếu header, runId, sceneKey hoặc player.";
                return false;
            }

            if (data.inventory == null ||
                data.chests == null || data.spawns == null)
            {
                error = "Thiếu collection bắt buộc.";
                return false;
            }

            if (data.player.maxHealth <= 0 ||
                data.player.maxHealth > 100000 ||
                data.player.currentHealth < 0 ||
                data.player.currentHealth > data.player.maxHealth ||
                !IsFinite(data.player.position))
            {
                error = "Player state nằm ngoài giới hạn.";
                return false;
            }

            var stackIds = new HashSet<string>(
                StringComparer.Ordinal);
            var usedSlots = new HashSet<int>();
            foreach (ItemStackDto stack in data.inventory)
            {
                if (stack == null ||
                    string.IsNullOrWhiteSpace(stack.stackId) ||
                    string.IsNullOrWhiteSpace(stack.itemId) ||
                    !stackIds.Add(stack.stackId) ||
                    stack.slotIndex < 0 ||
                    !usedSlots.Add(stack.slotIndex) ||
                    stack.quantity <= 0 || stack.quantity > 9999)
                {
                    error = "Inventory chứa stack/slot không hợp lệ.";
                    return false;
                }
            }

            var sceneIds = new HashSet<string>(
                StringComparer.Ordinal);
            foreach (ChestStateDto chest in data.chests)
            {
                if (chest == null ||
                    string.IsNullOrWhiteSpace(chest.sceneObjectId) ||
                    !sceneIds.Add(chest.sceneObjectId))
                {
                    error = "Chest ID trống hoặc trùng.";
                    return false;
                }
            }

            var spawnIds = new HashSet<string>(
                StringComparer.Ordinal);
            foreach (SpawnStateDto spawn in data.spawns)
            {
                if (spawn == null ||
                    string.IsNullOrWhiteSpace(spawn.instanceId) ||
                    string.IsNullOrWhiteSpace(spawn.prefabKey) ||
                    !spawnIds.Add(spawn.instanceId) ||
                    !IsFinite(spawn.position))
                {
                    error = "Spawn record không hợp lệ.";
                    return false;
                }
            }

            return true;
        }

        private static bool IsFinite(Vector3 value)
        {
            return !(float.IsNaN(value.x) ||
                     float.IsNaN(value.y) ||
                     float.IsNaN(value.z) ||
                     float.IsInfinity(value.x) ||
                     float.IsInfinity(value.y) ||
                     float.IsInfinity(value.z));
        }
    }
}
```

**Đây là validation cấp schema**, chưa thay validation domain. Khi restore kho đồ thật, bạn còn phải đối chiếu `itemId` với Item Catalog, maxStack, sức chứa, uniqueness của quest item, slot limit và giới hạn quà nhiệm vụ. Với `SpawnStateDto`, phải kiểm tra `prefabKey` có nằm trong **whitelist/registry prefab** và rotation hợp lệ; không Instantiate tùy ý theo một chuỗi không tin cậy.

**Khác biệt Unity version cần lưu ý:** Tài liệu Unity `JsonUtility.FromJson` phiên bản cũ mô tả constructor/field initializer không được gọi khi deserialize; các tài liệu Unity 6 mới hơn nêu constructor mặc định và initializer có thể được chạy. Vì hành vi có thay đổi theo phiên bản, **không dựa vào field initializer để thay thế migration và validation**. Mặc định an toàn là sau parse phải kiểm tra mọi trường bắt buộc và chủ động tạo/di trú cấu trúc thiếu.

### 8.2. Ví dụ nâng cấp

JSON V1:

```json
{
  "schemaVersion": 1,
  "sceneKey": "scene.village",
  "playerPosition": { "x": 2, "y": 0, "z": 5 },
  "playerHealth": 72
}
```

Sau `SaveSchemaCodec.TryDecode`: `schemaVersion = 2`, `player.currentHealth = 72`, `maxHealth = 100`, các List mới rỗng và `runId` mới được tạo. **Không tự ghi bản đã migrate đè lên V1** khi chưa cho người chơi/QA cơ hội backup và xác minh.

## 9. Từ DTO ra JSON và file save: ranh giới lưu trữ

Trên desktop/mobile, một lựa chọn thông thường là đường dẫn do `Application.persistentDataPath` cung cấp. Không ghi vào `Assets/` hay `Application.dataPath` trong bản build rồi kỳ vọng dữ liệu tiếp tục tồn tại sau cập nhật. Đường dẫn và cơ chế lưu thực tế khác nhau theo nền tảng; **tvOS không hỗ trợ persistentDataPath**, WebGL có đặc thù lưu vào hệ thống của trình duyệt, console hoặc cloud save cần provider riêng.

Ví dụ chuyển DTO thành JSON và đọc từ JSON:

```csharp
// save có kiểu SaveGameV2 và đã được TryValidate.
string json = JsonUtility.ToJson(save, true);

if (SaveSchemaCodec.TryDecode(
    json, out SaveGameV2 restored, out string reason))
{
    Debug.Log("Đọc save scene: " + restored.sceneKey);
}
else
{
    Debug.LogWarning("Không thể đọc save: " + reason);
}
```

Hai lệnh trên có thể đặt trong **một phương thức** của Save UI/SaveCoordinator; không phải file C# độc lập. `JsonUtility.ToJson`/`FromJson` chỉ chuyển **dữ liệu**, không tự ghi file, tải scene hay khôi phục GameObject.

### 9.1. Đường ghi file cơ bản và giới hạn

Một lưu trữ tối giản cho desktop/mobile:

```csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

namespace MiniRunner.Saves
{
    public static class SaveFileStoreDemo
    {
        // Chỉ nhận slot nguyên 0..2 để tránh path traversal.
        private static string PathFor(int slot)
        {
            if (slot < 0 || slot > 2)
                throw new ArgumentOutOfRangeException(nameof(slot));

            if (string.IsNullOrWhiteSpace(
                Application.persistentDataPath))
            {
                throw new NotSupportedException(
                    "Nền tảng không cung cấp persistentDataPath.");
            }

            return Path.Combine(
                Application.persistentDataPath,
                "slot-" + slot + ".json");
        }

        public static bool TryWrite(
            int slot, SaveGameV2 save, out string error)
        {
            if (!SaveSchemaCodec.TryValidate(save, out error))
                return false;

            try
            {
                string path = PathFor(slot);
                Directory.CreateDirectory(
                    Application.persistentDataPath);
                File.WriteAllText(
                    path, JsonUtility.ToJson(save, true),
                    new UTF8Encoding(false));
                error = null;
                return true;
            }
            catch (Exception e)
            {
                error = "Không ghi được save: " + e.GetType().Name;
                return false;
            }
        }

        public static bool TryRead(
            int slot, out SaveGameV2 save, out string error)
        {
            save = null;
            try
            {
                string path = PathFor(slot);
                if (!File.Exists(path))
                {
                    error = "Slot chưa có file.";
                    return false;
                }

                if (new FileInfo(path).Length > 2 * 1024 * 1024)
                {
                    error = "File lớn hơn giới hạn demo 2 MiB.";
                    return false;
                }

                string json = File.ReadAllText(
                    path, Encoding.UTF8);
                return SaveSchemaCodec.TryDecode(
                    json, out save, out error);
            }
            catch (Exception e)
            {
                error = "Không đọc được save: " + e.GetType().Name;
                return false;
            }
        }
    }
}
```

**Cảnh báo quan trọng:** `File.WriteAllText` ghi đè file đích trực tiếp; nếu game bị tắt, mất điện hoặc hết dung lượng giữa lúc ghi thì save có thể hỏng. **Đừng dùng bản demo này làm cơ chế lưu production** mà chưa bổ sung:

1. Ghi vào `.tmp` và flush dữ liệu theo nền tảng.
2. Kiểm tra JSON mới, rồi **thay thế file chính theo cơ chế an toàn được hệ điều hành hỗ trợ**; giữ bản sao `.bak`/nhiều thế hệ backup.
3. Khi mở game, nếu file chính hỏng, thử bản backup **đã validate**, không tự xóa backup.
4. Chặn ghi song song, kiểm tra dung lượng và bảo đảm scene/world snapshot **nhất quán** trước khi ghi.
5. Cân nhắc thao tác I/O trên luồng phù hợp; **chụp state Unity API trên main thread** rồi mới chuyển DTO thuần sang bước I/O bất đồng bộ nếu cần.

**JSON không phải mã hóa hay chống gian lận.** Người chơi có thể sửa file local; không lưu token, mật khẩu hoặc dữ liệu nhạy cảm ở dạng rõ. Với game có kinh tế online, server phải giữ trạng thái authoritative hoặc xác thực yêu cầu, không tin số lượng vật phẩm chỉ vì client gửi JSON hợp lệ.

## 10. Thứ tự load: không khôi phục trước khi đối tượng tồn tại

Một game có nhiều scene, inventory, Addressables và nhân vật dùng physics cần chia rõ **giai đoạn**:

```text
Đọc file từ persistentDataPath
           │
    Parse + Version Migration
           │
    Validate + Resolve sceneKey
           │
    Load/Activate đúng scene
           │
    Scene-placed objects + prefab catalog sẵn sàng
           │
    Dựng registry sceneObjectId → component
           │
    Load prefab cần cho runtime spawns
           │
    Instantiate + gắn instanceId + restore state
           │
    Restore Player/Inventory/Chest/Quest...
           │
    Resolve references giữa các hệ thống
           │
    Phát WorldRestored / bật input và AI
```

Thứ tự cụ thể tùy game, nhưng hai nguyên tắc không đổi:

- **Không gọi Restore trong Awake của từng rương** để tự tìm file save, vì scene có thể chưa hoàn thiện, registry chưa có, hoặc Player chưa spawn.
- **Không kích hoạt AI/loot events khi mới restore** trước khi dữ liệu quest, inventory và các instance liên quan đã được gán.

### 10.1. Snapshot nhất quán và thao tác lưu

Giả sử Player đã nhặt Gỗ ×7 nhưng animation nhặt đồ vẫn đang chạy. Save phải lấy số lượng từ **InventoryModel sau khi transaction được commit**, không lấy số đang nhấp nháy trên HUD. Nếu có nhiều hệ thống cùng cập nhật, chụp snapshot tại **điểm đồng bộ** (ví dụ sau khi sự kiện gameplay trong frame đã xử lý xong) để tránh nửa trạng thái cũ nửa trạng thái mới.

**Scene ID không phải tên scene hiển thị.** Nếu bạn đổi file `Village.unity` thành `Village_Remastered.unity` nhưng vẫn muốn save cũ quay về cùng vùng chơi, `sceneKey = "scene.village"` nên có mapping/alias tới scene mới. Nếu bản cập nhật tách một scene thành hai scene, cần migration ở cấp **nội dung game**, không chỉ parser JSON.

### 10.2. References và tombstone

Một chest có thể mở xong rồi bị `Destroy`, một NPC có thể bị tiêu diệt, một cánh cửa có thể đổi scene. Khi đối tượng **không còn tồn tại**, save cần mô tả “đã bị xóa/đã hoàn tất” bằng **record trạng thái hoặc tombstone**, không thể chỉ dựa vào danh sách các GameObject đang tìm thấy.

Khi save chứa một `sceneObjectId` không còn trong bản build mới:

- **Không tự gán trạng thái cho rương “gần nhất”** theo vị trí/tên; có thể làm sai gameplay.
- Theo policy, bỏ qua và cảnh báo trong log, migrate sang ID mới, hoặc từ chối load nếu đó là đối tượng cốt truyện bắt buộc.
- Lưu một bảng ánh xạ **oldId → newId** có kiểm soát khi content team thay thế prefab/object.

Đối với **inventory**, ID item không còn trong catalog cũng cần policy: vật phẩm thay thế, voucher bồi hoàn, giữ dữ liệu chưa giải quyết, hoặc từ chối load. Không tự chuyển mọi item lạ thành item đầu tiên của catalog.

## 11. Kiểm thử schema và ID trước khi cho phép phát hành

### 11.1. Ma trận kiểm thử

| Ca | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| A | Save 72/100 HP, Gỗ ×7, rương mở | JSON V2 chứa đúng các trạng thái do gameplay cung cấp |
| B | Tắt game/mở lại scene | HP/vị trí/rương được khôi phục; không trao thưởng mở rương lần hai |
| C | Đổi tên rương trong Hierarchy | Không mất trạng thái vì sceneObjectId giữ nguyên |
| D | Duplicate rương trong scene | Công cụ Editor phát hiện ID trùng; không ghi save mơ hồ |
| E | Gán ID mới cho rương duplicate | Rương cũ giữ ID, rương mới có ID riêng |
| F | Hai stack Gỗ cùng ItemId | Có thể giữ riêng stackId và slotIndex |
| G | Sinh hai Guard từ một prefab | Cùng prefabKey, khác instanceId; load lại đúng hai instance |
| H | Đổi tên asset/prefab | Content key catalog vẫn map được hoặc có migration alias |
| I | Load file `schemaVersion = 1` | Di trú sang V2, HP/số liệu phù hợp policy |
| J | Load file `schemaVersion = 99` | Từ chối, **không overwrite file tương lai** |
| K | JSON bị cắt/chứa trường sai | Báo lỗi, không mutate thế giới; thử backup theo policy |
| L | Hai ChestStateDto cùng ID | Validation chặn, không để bản ghi sau đè bản trước |
| M | Save tham chiếu chest bị xóa ở bản mới | Bỏ qua/migrate/từ chối theo policy, không tìm bừa |
| N | Load trên máy/thiết bị đích | Đúng persistentDataPath, build scene và catalog dependencies |
| O | Load scene additive hoặc rương inactive | Registry bao gồm đúng đối tượng có thể restore, không trộn scene |
| P | Save khi gameplay đang giao dịch/craft | Snapshot nhất quán trước khi ghi file |

### 11.2. Unit tests nên tách riêng

Một bài test **EditMode** không cần dựng cả scene để kiểm tra migration:

```csharp
using MiniRunner.Saves;
using NUnit.Framework;

public sealed class SaveSchemaTests
{
    [Test]
    public void OldSave_MigratesToVersion2()
    {
        const string json =
            "{\"schemaVersion\":1," +
            "\"sceneKey\":\"scene.village\"," +
            "\"playerPosition\":{\"x\":2,\"y\":0,\"z\":5}," +
            "\"playerHealth\":72}";

        bool ok = SaveSchemaCodec.TryDecode(
            json, out SaveGameV2 data, out string error);

        Assert.IsTrue(ok, error);
        Assert.AreEqual(2, data.schemaVersion);
        Assert.AreEqual(72, data.player.currentHealth);
        Assert.AreEqual(100, data.player.maxHealth);
        Assert.IsEmpty(data.inventory);
    }

    [Test]
    public void DuplicateChestId_IsRejected()
    {
        var data = new SaveGameV2
        {
            runId = "run-test",
            sceneKey = "scene.village",
            player = new PlayerStateDto
            {
                maxHealth = 100,
                currentHealth = 50
            }
        };
        data.chests.Add(new ChestStateDto
            { sceneObjectId = "same-id", opened = true });
        data.chests.Add(new ChestStateDto
            { sceneObjectId = "same-id", opened = false });

        Assert.IsFalse(
            SaveSchemaCodec.TryValidate(data, out _));
    }

    [Test]
    public void UnknownFutureSchema_IsRejected()
    {
        const string json = "{\"schemaVersion\":99}";
        Assert.IsFalse(
            SaveSchemaCodec.TryDecode(json, out _, out _));
    }
}
```

Đặt test vào **EditMode Test Assembly** có tham chiếu đúng tới assembly runtime chứa `MiniRunner.Saves`; dự án dùng asmdef cần khai báo reference tương ứng. Test này không đòi scene được load hoặc file đĩa tồn tại. Các trường hợp rương prefab, ID giữa additive scenes và physics/player restore phải kiểm tra thêm bằng **PlayMode/build test**.

## 12. Bài tập thực hành và tự đối chiếu

### 12.1. Đề bài

Tạo scene `SaveSchemaLab` có Player, ba rương (A/B/C), inventory gồm 12 slot và một Enemy được spawn từ prefab. Gán ID cho rương bằng công cụ Editor trước khi Play. Bắt đầu từ Player **100 HP**:

1. Player nhận **28 damage**. Rương A mở, B/C đóng. Kho có Gỗ ×7 ở slot 0, Đá ×3 ở slot 1. Viết các record DTO tối thiểu cho Player, rương và inventory. Vì sao itemId phải là key catalog thay vì tên tiếng Việt?
2. Duplicate rương A thành rương D **sau khi** A đã có ID. Điều gì bị sai và phải giữ ID của rương nào khi sửa?
3. Spawn hai Guard từ prefab có `prefabKey = "enemy.guard"`; hãy cho biết số lượng prefabKey khác nhau và số lượng instanceId cần có. Nếu người chơi tiêu diệt Guard đầu rồi Save, bạn cần thông tin gì để nó không hồi sinh ngoài ý muốn?
4. Một file V1 có `playerHealth = 72`, schema V2 quy định maxHealth = 100. Sau migration, hai giá trị này là bao nhiêu? Vì sao không nên tự đặt `schemaVersion = 2` rồi bỏ các field mới?
5. Một save V2 chứa hai ChestStateDto cùng `sceneObjectId`. Loader nên chọn trạng thái trước, trạng thái sau hay từ chối? Nêu tác động nếu load tiếp khi không biết rương nào là rương nào.
6. Game đổi tên scene từ `Village.unity` thành `Village_2027.unity` và đổi tên hiển thị item “Đá” thành “Đá thô”. Nếu giữ `sceneKey` và `itemId` ổn định, file save có phải sửa không? Khi nào bắt buộc có migration?

### 12.2. Tự đối chiếu

- HP còn `100 - 28 = 72`. Player record có `currentHealth=72`, `maxHealth=100` và vị trí; inventory có hai `ItemStackDto` với `quantity=7`, `3`, `slotIndex=0`, `1`, stackId khác nhau; chest A `opened=true`, B/C `false`, mỗi rương một ID.
- Duplicate rương A thường sao chép ID, khiến hai scene objects có cùng khóa. **Giữ ID của A**, xóa ID trên rương D mới rồi cấp ID khác. Không sửa A vì save cũ phải tìm được A.
- Có **1 prefabKey** cho cả hai Guard, nhưng **2 instanceId khác nhau**. Khi một Guard bị tiêu diệt, phải cập nhật spawn registry/tombstone hoặc chỉ lưu các instance còn sống theo policy rõ để không spawn lại Guard đã chết.
- V1 → V2: `currentHealth=72`, `maxHealth=100`, các collection mới trống theo migration minh họa. Nếu thiếu migration, dữ liệu mới có thể bị mặc định sai hoặc mất tiến trình.
- **Từ chối trước khi mutate** và ghi thông báo trùng ID. Chọn “last wins” không xác định về gameplay; có thể mở rương sai hoặc cấp loot lặp.
- Đổi tên file scene/tên hiển thị **không buộc đổi save** nếu mapping sceneKey và content ID giữ nguyên. Cần migration khi **đổi khóa**, chia scene, thay schema/nghĩa trường hoặc bỏ asset mà save cũ vẫn tham chiếu.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Khắc phục |
| --- | --- | --- |
| Mỗi lần load rương lại đóng | ID sinh trong Awake/Start hoặc không lưu vào scene | Gán ID một lần bằng Editor, save scene và kiểm tra readback |
| Mở rương A mà rương B cũng mở | Prefab source/duplicate mang cùng ID | Xóa ID trên bản duplicate mới, cấp ID riêng, validate |
| Save không tìm được item | Dùng tên/đường dẫn asset thay cho catalog key | Stable ItemId và mapping phiên bản |
| Hai stack cùng loại bị gộp sai | Chỉ lưu ItemId, không lưu stack/slot identity | Lưu stackId + slotIndex theo luật kho đồ |
| Load game ra sai scene | Dùng scene file name không có mapping | Stable sceneKey + registry/alias |
| Prefab runtime hồi sinh sai số lượng | Chỉ lưu prefabKey hoặc không lưu despawn state | instanceId riêng và registry/tombstone |
| File V1 đọc được nhưng HP = 0 | Parse V1 trực tiếp vào DTO V2 | Version-specific migration rồi validate |
| Build cũ mở save version mới làm mất tiến trình | Không chặn schemaVersion tương lai | Từ chối mà không overwrite |
| Dữ liệu hai scene additive va nhau | Chỉ dùng tên object/đếm thứ tự Hierarchy | ID duy nhất và scene ownership rõ |
| Load cấp thưởng rương thêm lần nữa | Restore gọi lại Open/OnLoot events | Restore state không phát gameplay reward |
| Player xuyên tường sau load | Ghi Transform khi physics/controller chưa sẵn sàng | Teleport theo controller/physics, validate spawn point |
| JSON thiếu inventory nhưng loader vẫn dùng | Không kiểm tra field/collection quan trọng | Validate và chính sách dữ liệu thiếu/migration |
| Save bị hỏng sau crash | Ghi đè trực tiếp file chính | Temp file + replace an toàn + backup có validate |
| Build WebGL/tvOS lỗi đường lưu | Giả định mọi platform giống desktop | Storage provider theo platform và test thiết bị |
| Lưu ScriptableObject thành JSON trực tiếp | Trộn định nghĩa asset với trạng thái runtime | DTO thuần, lưu catalog key và state |

## 14. Tổng kết và nguồn Unity chính thức

Một hệ thống lưu tiến trình đáng tin cậy bắt đầu từ **mô hình dữ liệu và định danh**, không bắt đầu bằng lệnh `File.WriteAllText`:

1. **Schema có version:** đặt tên trường và đơn vị rõ; dùng DTO chỉ chứa dữ liệu cần phục hồi.
2. **ID đúng loại:** content ID trỏ asset, sceneObjectId trỏ instance đặt trong scene, instanceId trỏ vật được spawn, stackId trỏ stack trong kho.
3. **ID tĩnh được tạo ở Editor:** không dùng GetInstanceID, GameObject.name hoặc tự tạo GUID mới trong Awake.
4. **Save = snapshot; Load = migration → validation → restore:** không thay đổi scene khi file chưa đủ tin cậy.
5. **Tách restoration khỏi side effect:** khôi phục rương mở không trao loot lần nữa; khôi phục enemy không phát sự kiện spawn như một lần sinh mới nếu không mong muốn.
6. **Kiểm tra vòng đời và phiên bản:** duplicate prefab, đổi scene, item bị xóa, corrupt JSON, mobile storage và cloud sync đều cần quy tắc riêng.

### Tài liệu Unity chính thức

- [Unity 6 — Script serialization rules](https://docs.unity3d.com/6000.0/Documentation/Manual/script-Serialization.html)
- [Unity 6.3 — JsonUtility.FromJson](https://docs.unity.cn/6000.3/Documentation/ScriptReference/JsonUtility.FromJson.html)
- [Unity 6 — JsonUtility.ToJson](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/JsonUtility.ToJson.html)
- [Unity 6 — Object.GetInstanceID không ổn định giữa sessions](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Object.GetInstanceID.html)
- [Unity 6 — GlobalObjectId chỉ dành cho Editor workflows](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityeditor/globalobjectid)
- [Unity 6 — PrefabStageUtility.GetCurrentPrefabStage](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityeditor/scenemanagement/prefabstageutility/getcurrentprefabstage)
- [Unity 6 — PrefabUtility.RecordPrefabInstancePropertyModifications](https://docs.unity.cn/6000.0/Documentation/ScriptReference/PrefabUtility.RecordPrefabInstancePropertyModifications.html)
- [Unity 6 — Application.persistentDataPath](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-persistentDataPath.html)
- [Unity Test Framework package](https://docs.unity3d.com/Packages/com.unity.test-framework@latest)
