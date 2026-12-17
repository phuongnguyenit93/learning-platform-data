# Lưu checkpoint theo mã scene và khôi phục đúng vật phẩm đã nhặt sau khi tải lại trong Unity

Trong game phiêu lưu `ForestRunner`, người chơi vào màn **Rừng phía Bắc**, nhặt một viên đá xanh, kích hoạt checkpoint ở cây cầu, rồi nhặt thêm chìa khóa. Nếu nhân vật chết trước checkpoint kế tiếp, game phải đưa nhân vật về **đúng Scene và đúng checkpoint cây cầu**. Viên đá xanh đã được ghi nhận tại checkpoint **không xuất hiện lại**, còn chiếc chìa khóa nhặt sau checkpoint **được xuất hiện lại** vì chưa được lưu. Khi thoát ứng dụng rồi chọn **Continue**, kết quả phải giống lần khôi phục từ checkpoint đó — không cộng vật phẩm hai lần, không dịch chuyển nhầm sang màn khác.

Bài thuộc chương **Mẫu gameplay Unity** của module **GAME_UNITY**: phát triển và phát hành trò chơi Unity, tổ chức Scene/GameObject/prefab, lập trình C# và MonoBehaviour, quản lý dữ liệu, tài nguyên, hình ảnh/âm thanh và đo hiệu năng trên thiết bị đích. Trọng tâm là một mẫu triển khai đủ dùng: **sceneKey ổn định → checkpointId → trạng thái nhặt vật phẩm theo từng Scene → snapshot → lưu file → tải lại Scene → áp snapshot trước khi mở điều khiển**. Ví dụ sử dụng scene tải theo chế độ `Single`, một nhân vật và một slot save logic; game nhiều nhân vật, multiplayer hoặc streaming nhiều Scene cần mở rộng ownership rõ ràng.

## 1. Mục tiêu và kết quả mong đợi

Sau bài này, bạn có thể:

1. Giải thích tại sao **Scene build index, `GetInstanceID()`, tên GameObject và tọa độ** không phải ID save bền vững.
2. Thiết kế khóa riêng cho **mã Scene**, **mã checkpoint** và **mã pickup**; chấp nhận cùng `pickupId` ở hai Scene khác nhau mà không va chạm.
3. Phân biệt **runtime progress** (đã nhặt trong lượt chơi) và **committed checkpoint snapshot** (được giữ sau khi chết/tắt game).
4. Serialize dữ liệu riêng thành JSON bằng `JsonUtility`, kiểm phiên bản/schema và không lưu trực tiếp GameObject/Transform/Unity scene objects.
5. Ghi checkpoint theo cơ chế **hai file luân phiên** để có bản dự phòng khi ghi bị gián đoạn; biết giới hạn của checksum.
6. Dùng `SceneManager.LoadSceneAsync` để vào đúng Scene, định vị nhân vật tại anchor checkpoint và ẩn pickup đã lưu **theo mã Scene + mã pickup**.
7. Chặn nhặt vật phẩm hai lần do collider trigger lặp, nhấn nút nhiều lần, callback Scene hoặc prefab instance trùng ID.
8. Viết NUnit EditMode cho state/serialization và lập ma trận thử PlayMode/Player có bước tái hiện rõ ràng.

**Kết quả đạt:** sau khi lưu ở `bridge_cp` trong `forest_01` và nhặt thêm một item chưa lưu, thao tác **Reload Checkpoint** hoặc **Continue sau khi khởi động lại** đưa player về `bridge_cp`, giữ item đã commit, khôi phục pickup chưa commit, và không cộng thêm inventory cho item đã commit.

## 2. Định danh bền vững: Scene không phải một số thứ tự

| Khái niệm | Ví dụ | Phạm vi duy nhất | Vì sao |
| --- | --- | --- | --- |
| `sceneKey` | `forest_01`, `cave_02` | Toàn bộ campaign/save schema. | Không đổi khi chuyển vị trí Scene trong Build Settings. |
| `checkpointId` | `entry`, `bridge_cp` | Trong từng `sceneKey`. | Tìm đúng điểm hồi sinh thay vì giữ tọa độ vô nghĩa sau khi sửa level. |
| `pickupId` | `gem_blue_01`, `gate_key_01` | Trong từng `sceneKey`. | Định danh một instance có ý nghĩa trong level, không phụ thuộc object runtime. |
| `itemId` | `gem_blue`, `gate_key` | Theo catalog inventory toàn game. | Loại vật phẩm để tăng số lượng; nhiều pickup có thể cấp cùng loại. |
| `save schemaVersion` | `1` | Toàn bộ format save. | Cho phép từ chối hoặc migrate save của bản khác. |

**Khóa trạng thái của một pickup là cặp (`sceneKey`, `pickupId`)**. Vì vậy `forest_01/gem_blue_01` và `cave_02/gem_blue_01` là hai pickup khác nhau. Ngược lại, hai GameObject đặt trong **cùng Scene** có cùng `pickupId` là xung đột và phải sửa trong Editor.

### 2.1. Không dùng `SceneManager.GetActiveScene().buildIndex` làm save ID

Build index dễ thay đổi khi team thêm Scene menu, DLC, tutorial hoặc sắp xếp lại Build Profiles. Nếu save ghi `sceneIndex=3`, bản build sau có thể chuyển index 3 từ `forest_01` sang `boss_03`, khiến người chơi hồi sinh sai màn. Dùng `sceneKey` do nội dung game quản lý rồi ánh xạ sang Scene thực bằng một **Scene Catalog**.

Tên file Scene như `ForestNorth.unity` có thể dùng trong danh sách load nhưng **không phải ID save**: đổi tên file Scene không bắt buộc phải làm hỏng save nếu catalog được cập nhật. Unity Scene GUID trong meta file hữu ích cho tooling Editor, song cần ánh xạ phù hợp khi build Player; đừng tự giả định GUID Editor có API runtime load trực tiếp như `sceneKey`.

### 2.2. Không dùng `gameObject.name` hoặc `GetInstanceID()` làm pickup ID

- Prefab `GemBlue` được Instantiate hai lần có thể có tên `GemBlue(Clone)` giống nhau hoặc thứ tự đổi sau khi build.
- `GetInstanceID()` là số hiệu runtime Unity; không bền qua lần chạy ứng dụng.
- `Transform.position` không ổn định khi level designer di chuyển vật phẩm. Hai item có thể nằm gần nhau hoặc vật phẩm được spawn từ pool.
- Một GUID **tự sinh trong `Awake`** sẽ khác sau mỗi lần tải lại; không nhận diện được pickup cũ.

Mỗi pickup được đặt sẵn trong Scene cần một **ID serialized cố định** và được team kiểm trùng trước khi build. Với item spawn từ procedural generation, phải sinh ID từ **spawn seed + mã nguồn sinh + index ổn định** hoặc một registry lưu riêng; không áp ví dụ pickup đặt sẵn mà không thay đổi.

## 3. Chính sách checkpoint: chỉ những gì đã commit mới sống qua reload

Xem hai tầng dữ liệu:

~~~text
                   Runtime Progress
                 (RAM trong lượt chơi)
                  +-- picked items
                  +-- inventory counts
                  +-- current scene
                          |
                          | Kích hoạt checkpoint hợp lệ
                          v
               Snapshot đã được xác minh
                  +-- sceneKey
                  +-- checkpointId
                  +-- picked pairs
                  +-- inventory
                          |
                          | Ghi hai slot luân phiên
                          v
                 Persistent storage
                  slot_0 / slot_1
                          |
            +-------------+--------------+
            |                            |
       Death/Restart                  Chơi tiếp
            |                            |
     Load last valid slot          Runtime nhận pickup mới
            |                      (chưa tự lưu)
            v
     Load đúng Scene
     hide picked, restore inventory,
     move player tới anchor, enable input
~~~

### 3.1. Chọn rõ chính sách lưu

Trong bài này, **nhặt item không tự lưu xuống đĩa**; chỉ `ActivateCheckpoint` tạo snapshot. Khi chết:

1. Bỏ runtime progress sau lần commit gần nhất.
2. Tạo state mới từ snapshot đã commit.
3. Tải Scene ghi trong snapshot.
4. Ẩn mọi pickup có khóa nằm trong danh sách `collected` của snapshot.
5. Khôi phục inventory và đặt player tại checkpoint anchor.

Nếu game cần **auto-save ngay sau nhặt item** hoặc **collectible vĩnh viễn** không bị mất khi chết, đó là **policy khác**: có thể lưu nhóm collectible vĩnh viễn riêng với checkpoint tạm, nhưng phải thiết kế schema/rollback rõ ràng. Không vô tình gọi save trong `OnTriggerEnter` rồi khiến bài toán “item chưa checkpoint” thay đổi semantics.

### 3.2. Bất biến cần bảo vệ

| Bất biến | Hậu quả nếu vi phạm |
| --- | --- |
| Mỗi khóa `(sceneKey, pickupId)` được ghi nhận **tối đa một lần** trong runtime progress. | Nhặt hai lần do nhiều collider hoặc UI callback. |
| Inventory cộng một lần **chỉ khi pickup mới** được chấp nhận. | Item đã ẩn vẫn tăng số lượng sau load. |
| Save luôn chứa **sceneKey/checkpointId hợp lệ + toàn bộ trạng thái đã commit**. | Player vào nhầm Scene hoặc bị thiếu phần thưởng. |
| Khi `Reload`, dữ liệu sau checkpoint chưa commit bị bỏ. | Item sau checkpoint vẫn mất khỏi Scene nhưng không có trong inventory save. |
| Khi tải Scene, pickup bị ẩn **trước khi game chấp nhận tương tác**. | Người chơi nhặt trùng trong frame chuyển màn. |
| Thất bại ghi save **không thay thế** bản checkpoint hợp lệ trước đó. | Crash/full disk làm mất điểm khôi phục cuối. |

Nếu player đi từ `forest_01` sang `cave_02` **mà chưa kích hoạt checkpoint ở hang**, bản save vẫn trỏ về `forest_01/bridge_cp`. Runtime có thể tiếp tục giữ item mới trong RAM, nhưng khi chết sau đó nó vẫn phải khôi phục **checkpoint đã commit**, không tự giả định “Scene đang đứng = điểm hồi sinh”.

## 4. Cấu trúc dữ liệu: snapshot thuần, không serialize GameObject

Ta lưu **giá trị** cần khôi phục, không lưu tham chiếu tới `Transform`, `Collider` hay prefab instance. `JsonUtility` dùng public fields trong class có `[Serializable]`; root là một object có version, còn danh sách được lưu dưới dạng arrays/lists.

Ví dụ JSON của checkpoint sau khi đã nhặt đá xanh:

~~~json
{
  "schemaVersion": 1,
  "sceneKey": "forest_01",
  "checkpointId": "bridge_cp",
  "collected": [
    { "sceneKey": "forest_01", "pickupId": "gem_blue_01" },
    { "sceneKey": "cave_02", "pickupId": "coin_entrance_01" }
  ],
  "inventory": [
    { "itemId": "gem_blue", "quantity": 1 },
    { "itemId": "coin", "quantity": 5 }
  ]
}
~~~

Đây là **snapshot minh họa**, không phải toàn bộ save thực tế của một sản phẩm. Nếu game có thêm quest, cổng đã mở, boss đã hạ, trạng thái NPC hoặc tài nguyên tiêu hao, chúng cần bản ghi riêng với định danh bền vững và quy tắc khôi phục tương thích. Không chỉ lưu inventory rồi bỏ qua điều kiện world.

### 4.1. DTO có version và validator

Tạo `CheckpointData.cs` trong runtime assembly:

~~~csharp
using System;
using System.Collections.Generic;

[Serializable]
public sealed class CollectedPickupRecord
{
    public string sceneKey;
    public string pickupId;
}

[Serializable]
public sealed class InventoryStackRecord
{
    public string itemId;
    public int quantity;
}

[Serializable]
public sealed class CheckpointSaveData
{
    public int schemaVersion = 1;
    public string sceneKey;
    public string checkpointId;
    public List<CollectedPickupRecord> collected =
        new List<CollectedPickupRecord>();
    public List<InventoryStackRecord> inventory =
        new List<InventoryStackRecord>();
}

public static class CheckpointDataRules
{
    public const int Version = 1;
    public const int MaxPickups = 2000;
    public const int MaxItemKinds = 200;
    public const int MaxStack = 1000000;

    // Demo thống nhất id lowercase ASCII, chữ số, _ hoặc -.
    // Không dùng ký tự phân tách | trong khóa kép.
    public static bool ValidId(string value)
    {
        if (string.IsNullOrEmpty(value) || value.Length > 64)
            return false;

        foreach (char c in value)
        {
            bool allowed =
                (c >= 'a' && c <= 'z') ||
                (c >= '0' && c <= '9') ||
                c == '_' || c == '-';
            if (!allowed)
                return false;
        }
        return true;
    }

    public static bool TryValidate(
        CheckpointSaveData data, out string error)
    {
        error = "";
        if (data == null || data.schemaVersion != Version ||
            !ValidId(data.sceneKey) ||
            !ValidId(data.checkpointId))
        {
            error = "Save version/scene/checkpoint không hợp lệ.";
            return false;
        }

        if (data.collected == null || data.inventory == null ||
            data.collected.Count > MaxPickups ||
            data.inventory.Count > MaxItemKinds)
        {
            error = "Danh sách save thiếu hoặc vượt giới hạn.";
            return false;
        }

        var pickupKeys = new HashSet<string>(
            StringComparer.Ordinal);
        foreach (var record in data.collected)
        {
            if (record == null ||
                !ValidId(record.sceneKey) ||
                !ValidId(record.pickupId) ||
                !pickupKeys.Add(
                    record.sceneKey + "|" + record.pickupId))
            {
                error = "Pickup ID sai hoặc bị trùng trong save.";
                return false;
            }
        }

        var inventoryKeys = new HashSet<string>(
            StringComparer.Ordinal);
        foreach (var record in data.inventory)
        {
            if (record == null || !ValidId(record.itemId) ||
                record.quantity <= 0 ||
                record.quantity > MaxStack ||
                !inventoryKeys.Add(record.itemId))
            {
                error = "Inventory sai hoặc itemId bị trùng.";
                return false;
            }
        }
        return true;
    }
}
~~~

**Quy tắc của ví dụ:** các ID đều dùng lowercase ASCII, số, `_` hoặc `-`; dấu `|` chỉ được code dùng làm khóa ghép. Nếu đội muốn hỗ trợ ký tự Unicode/localization, hãy giữ **ID kỹ thuật ổn định** tách khỏi tên hiển thị người dùng, không đổi thuật toán so sánh theo ngôn ngữ UI.

Validator kiểm **cấu trúc dữ liệu**, chưa kiểm `sceneKey` có trong Scene Catalog hay `checkpointId` có anchor tương ứng. Những điều kiện đó sẽ được kiểm ở bước resolve Scene/restore. Không ghi `GameObject`, vị trí prefab của mỗi item hoặc direct reference vào JSON.

## 5. Runtime state: nhặt một lần và tạo snapshot nhất quán

Tầng state thuần C# nên **không tham chiếu Scene/GameObject**. Nó nhận một pickup key mới, tăng đúng loại item và có thể tạo snapshot độc lập. Với cách này, việc tải lại chỉ cần tạo một `ProgressState` mới từ save đã được kiểm.

Tạo `ProgressState.cs`:

~~~csharp
using System;
using System.Collections.Generic;

public sealed class ProgressState
{
    private readonly Dictionary<string, HashSet<string>> picked =
        new Dictionary<string, HashSet<string>>(
            StringComparer.Ordinal);

    private readonly Dictionary<string, int> items =
        new Dictionary<string, int>(StringComparer.Ordinal);

    private int pickedCount;

    public bool WasPicked(string sceneKey, string pickupId)
    {
        if (!CheckpointDataRules.ValidId(sceneKey) ||
            !CheckpointDataRules.ValidId(pickupId))
            return false;

        return picked.TryGetValue(
            sceneKey, out HashSet<string> ids) &&
            ids.Contains(pickupId);
    }

    public int ItemCount(string itemId)
    {
        return items.TryGetValue(itemId, out int count)
            ? count : 0;
    }

    public bool TryCollect(
        string sceneKey,
        string pickupId,
        string itemId,
        int quantity)
    {
        if (!CheckpointDataRules.ValidId(sceneKey) ||
            !CheckpointDataRules.ValidId(pickupId) ||
            !CheckpointDataRules.ValidId(itemId) ||
            quantity <= 0 ||
            quantity > CheckpointDataRules.MaxStack ||
            pickedCount >= CheckpointDataRules.MaxPickups)
            return false;

        if (WasPicked(sceneKey, pickupId))
            return false; // Không tăng inventory lần thứ hai.

        bool knownItem = items.TryGetValue(
            itemId, out int previous);

        if ((!knownItem &&
             items.Count >= CheckpointDataRules.MaxItemKinds) ||
            previous >
                CheckpointDataRules.MaxStack - quantity)
            return false;

        if (!picked.TryGetValue(
            sceneKey, out HashSet<string> sceneIds))
        {
            sceneIds = new HashSet<string>(
                StringComparer.Ordinal);
            picked.Add(sceneKey, sceneIds);
        }

        // Chỉ commit hai thay đổi sau khi đã kiểm đủ giới hạn.
        sceneIds.Add(pickupId);
        pickedCount++;
        items[itemId] = previous + quantity;
        return true;
    }

    public CheckpointSaveData CreateSnapshot(
        string sceneKey, string checkpointId)
    {
        var save = new CheckpointSaveData
        {
            schemaVersion = CheckpointDataRules.Version,
            sceneKey = sceneKey,
            checkpointId = checkpointId
        };

        foreach (var scene in picked)
        {
            foreach (string id in scene.Value)
            {
                save.collected.Add(new CollectedPickupRecord
                {
                    sceneKey = scene.Key,
                    pickupId = id
                });
            }
        }

        foreach (var item in items)
        {
            save.inventory.Add(new InventoryStackRecord
            {
                itemId = item.Key,
                quantity = item.Value
            });
        }

        // Ổn định thứ tự JSON/log/test, không lệ thuộc
        // thứ tự duyệt Dictionary/HashSet.
        save.collected.Sort((a, b) =>
        {
            int byScene = StringComparer.Ordinal.Compare(
                a.sceneKey, b.sceneKey);
            return byScene != 0 ? byScene :
                StringComparer.Ordinal.Compare(
                    a.pickupId, b.pickupId);
        });
        save.inventory.Sort((a, b) =>
            StringComparer.Ordinal.Compare(a.itemId, b.itemId));

        return save;
    }

    public static ProgressState FromValidatedSnapshot(
        CheckpointSaveData save)
    {
        if (!CheckpointDataRules.TryValidate(
            save, out string error))
            throw new ArgumentException(error, nameof(save));

        var state = new ProgressState();
        foreach (var record in save.collected)
        {
            if (!state.picked.TryGetValue(
                record.sceneKey, out HashSet<string> ids))
            {
                ids = new HashSet<string>(
                    StringComparer.Ordinal);
                state.picked.Add(record.sceneKey, ids);
            }
            ids.Add(record.pickupId);
            state.pickedCount++;
        }

        foreach (var record in save.inventory)
            state.items.Add(record.itemId, record.quantity);

        return state;
    }
}
~~~

### 5.1. Vì sao kiểm duplicate trước khi cộng inventory?

`OnTriggerEnter` có thể gọi nhiều lần do player có nhiều Collider, collider tạm enable lại hoặc một script gameplay khác cũng gọi thu thập. `WasPicked(sceneKey, pickupId)` chặn trường hợp cùng **một pickup** cấp vật phẩm hai lần. **Hai pickup khác nhau** có cùng `itemId` vẫn có thể cộng stack, đó là hành vi hợp lệ.

Khi full inventory/đạt giới hạn, `TryCollect` trả `false` và **không ghi pickup đã nhặt**. Gameplay có thể thông báo đầy túi hoặc xử lý item không thể nhặt. Không ẩn pickup trước khi xác nhận state đã cộng thành công, vì làm vậy sẽ đánh mất vật phẩm nếu logic trả fail.

### 5.2. Snapshot là bản sao, không tham chiếu runtime

`CreateSnapshot` tạo các record/list mới. Do đó khi sau checkpoint người chơi nhặt thêm chìa khóa, `ProgressState` trong RAM thay đổi nhưng **snapshot đã commit không bị thay đổi**. Khi chết, `FromValidatedSnapshot` tạo state mới từ snapshot; không chỉ gọi `SceneManager.LoadScene` rồi giữ dictionary cũ.

**Ranh giới của inventory:** ví dụ cho phép pickup làm tăng số lượng, chưa có thao tác **tiêu hao, bán, trang bị hoặc nhận thưởng nhiệm vụ**. Khi mở rộng, tất cả transaction làm thay đổi inventory cần đường ghi state nhất quán; không tái cộng toàn bộ inventory từ danh sách pickup mỗi lần load nếu còn các thay đổi loại khác. Với vật phẩm định danh riêng (vũ khí có chỉ số ngẫu nhiên), thêm **instance GUID bền vững** vào inventory schema thay vì chỉ đếm `itemId`.

## 6. Lưu file có bản dự phòng: hai slot và checksum

Một thao tác ghi có thể bị ngắt khi thiết bị hết pin, đầy bộ nhớ hoặc OS kill game. Ghi đè trực tiếp `checkpoint.json` có nguy cơ khiến **cả checkpoint tốt** bị hỏng. Ví dụ dùng **hai file luân phiên**:

~~~text
Lần commit 1: checkpoint_slot_0.json (sequence=1)
Lần commit 2: checkpoint_slot_1.json (sequence=2)
Lần commit 3: checkpoint_slot_0.json (sequence=3)

Load: đọc cả hai, kiểm checksum + schema, chọn sequence
      CAO NHẤT trong những slot còn hợp lệ.

Nếu đang ghi slot_0 lần 3 mà bị ngắt:
      slot_0 có thể hỏng; slot_1 (sequence=2) vẫn tồn tại.
      Continue phục hồi checkpoint hợp lệ gần nhất.
~~~

**Hai slot không đảm bảo tính nguyên tử tuyệt đối** nếu ổ đĩa hỏng cả hai hoặc storage không bảo đảm flush; mục tiêu là tăng cơ hội khôi phục **bản commit hợp lệ trước đó** mà không phải xóa file cũ trước khi ghi. `SHA-256` trong ví dụ dùng kiểm **tính toàn vẹn dữ liệu ghi**, **không phải chữ ký chống sửa save**: người dùng có thể sửa JSON rồi tự tính lại hash vì không có secret/server authority.

Tạo `CheckpointSaveStore.cs`. Bản lưu chứa `sequence`, JSON payload và checksum trên cả sequence + payload. Lưu dưới `Application.persistentDataPath` do Unity cung cấp khi sử dụng trong Player:

~~~csharp
using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

[Serializable]
public sealed class CheckpointEnvelope
{
    public int sequence;
    public string payload;
    public string sha256;
}

public sealed class CheckpointSaveStore
{
    private readonly string directory;

    public CheckpointSaveStore(string directory)
    {
        this.directory = directory;
    }

    private string PathFor(int slot)
    {
        return Path.Combine(
            directory, "checkpoint_slot_" + slot + ".json");
    }

    private static string Hash(int sequence, string payload)
    {
        byte[] bytes = Encoding.UTF8.GetBytes(
            sequence.ToString(
                System.Globalization.CultureInfo.InvariantCulture) +
            ":" + payload);

        using (SHA256 sha = SHA256.Create())
        {
            return BitConverter.ToString(
                sha.ComputeHash(bytes)).Replace("-", "");
        }
    }

    private bool TryReadSlot(
        int slot, out CheckpointSaveData data,
        out int sequence)
    {
        data = null;
        sequence = 0;
        try
        {
            string path = PathFor(slot);
            if (!File.Exists(path))
                return false;

            var info = new FileInfo(path);
            if (info.Length <= 0 || info.Length > 1024 * 1024)
                return false; // Giới hạn bytes trước khi đọc.

            string json = File.ReadAllText(
                path, Encoding.UTF8);
            var env = JsonUtility.FromJson<CheckpointEnvelope>(json);

            if (env == null || env.sequence <= 0 ||
                string.IsNullOrEmpty(env.payload) ||
                string.IsNullOrEmpty(env.sha256) ||
                !string.Equals(
                    env.sha256, Hash(env.sequence, env.payload),
                    StringComparison.OrdinalIgnoreCase))
                return false;

            var parsed = JsonUtility.FromJson<CheckpointSaveData>(
                env.payload);
            if (!CheckpointDataRules.TryValidate(
                parsed, out _))
                return false;

            data = parsed;
            sequence = env.sequence;
            return true;
        }
        catch (Exception)
        {
            // Không log raw JSON/đường dẫn chứa thông tin người chơi.
            return false;
        }
    }

    private bool TryLatest(
        out CheckpointSaveData data,
        out int sequence, out int activeSlot)
    {
        data = null;
        sequence = 0;
        activeSlot = -1;

        for (int slot = 0; slot < 2; slot++)
        {
            if (!TryReadSlot(
                slot, out CheckpointSaveData candidate,
                out int number))
                continue;

            if (activeSlot < 0 || number > sequence)
            {
                data = candidate;
                sequence = number;
                activeSlot = slot;
            }
        }
        return activeSlot >= 0;
    }

    public bool TryLoad(out CheckpointSaveData data)
    {
        return TryLatest(out data, out _, out _);
    }

    public bool TryCommit(
        CheckpointSaveData data, out string error)
    {
        error = "";
        if (!CheckpointDataRules.TryValidate(
            data, out error))
            return false;

        TryLatest(out _, out int lastSequence, out int oldSlot);
        if (lastSequence == int.MaxValue)
        {
            error = "Sequence đã hết giới hạn.";
            return false;
        }

        int targetSlot = oldSlot < 0 ? 0 : 1 - oldSlot;
        int nextSequence = lastSequence + 1;

        try
        {
            Directory.CreateDirectory(directory);

            string payload = JsonUtility.ToJson(data);
            var env = new CheckpointEnvelope
            {
                sequence = nextSequence,
                payload = payload,
                sha256 = Hash(nextSequence, payload)
            };

            // Chỉ ghi vào slot không phải bản mới nhất hợp lệ.
            File.WriteAllText(
                PathFor(targetSlot),
                JsonUtility.ToJson(env),
                new UTF8Encoding(false));

            if (!TryReadSlot(
                targetSlot, out _, out int verifiedSequence) ||
                verifiedSequence != nextSequence)
            {
                error = "Kiểm tra sau ghi không đạt.";
                return false;
            }
            return true;
        }
        catch (Exception e)
        {
            // Không coi ghi lỗi là checkpoint thành công.
            error = "Không ghi được checkpoint: " +
                e.GetType().Name;
            return false;
        }
    }

    // Chỉ gọi sau khi người dùng xác nhận New Game.
    public bool TryClear(out string error)
    {
        error = "";
        try
        {
            for (int i = 0; i < 2; i++)
            {
                string path = PathFor(i);
                if (File.Exists(path))
                    File.Delete(path);
            }
            return true;
        }
        catch (Exception e)
        {
            error = "Không xóa được save: " +
                e.GetType().Name;
            return false;
        }
    }
}
~~~

### 6.1. Quy tắc khi ghi và đọc

- **Một writer duy nhất**: `GameProgress` là owner của save. Không để hai script cùng ghi vào hai slot đồng thời hoặc dùng cloud-save callback tự ghi đè disk state.
- **Ghi khi checkpoint**, không mỗi `Update`. Mẫu trên ghi đồng bộ, nên với save nhỏ có giới hạn sẽ đơn giản nhưng vẫn cần **Profiler** để kiểm spike I/O trên thiết bị; với save lớn, chuyển sang queue/background phù hợp và đồng bộ lifecycle.
- **Bản cũ vẫn tồn tại** nếu lần ghi mới lỗi khi chỉ đang thao tác slot còn lại. Khi tải, chọn slot còn hợp lệ có sequence cao nhất; có thể hiển thị cảnh báo “khôi phục bản dự phòng” nếu phát hiện slot hỏng.
- **Không overwrite im lặng** khi người dùng bấm Continue mà cả hai slot invalid. Hiện menu **New Game / khôi phục từ cloud/backup / hỗ trợ**. Nếu chọn New Game thì xác nhận rõ việc xóa tiến trình cũ.
- **Không tin checksum chống cheating**: nếu phần thưởng/tiền tệ cần server authoritative, hệ lưu phải được backend xác minh. Hash chỉ bắt corruption ngẫu nhiên.
- **WebGL, console, mobile** có khác biệt persistence/quota/flush; phải thử Player thật. `Application.persistentDataPath` không phải đường dẫn dùng chung tùy ý và có thể bị xóa khi uninstall hoặc theo chính sách nền tảng.

**Giới hạn về khôi phục:** nếu phiên ghi thứ ba bị ngắt, hệ có thể quay về **commit thứ hai**, không có cách “lấy lại item chưa kịp lưu” mà không có journal khác. Đây là chủ đích checkpoint. File lưu bất kỳ có thể bị thiết bị xóa, cần cloud/backup khi sản phẩm yêu cầu và giải quyết xung đột nhiều thiết bị theo version/sequence của backend.

## 7. Scene Catalog: từ `sceneKey` sang Scene Unity có thật

Để save bền vững qua việc sắp xếp lại Build Settings, tạo một ScriptableObject catalog với mapping **`sceneKey → sceneName`**. Scene name dùng để tải; ID kỹ thuật lưu trên đĩa không thay đổi khi đổi tên file Scene.

Tạo `SceneKeyCatalog.cs`:

~~~csharp
using System;
using UnityEngine;

[CreateAssetMenu(
    menuName = "GAME_UNITY/Scene Key Catalog")]
public sealed class SceneKeyCatalog : ScriptableObject
{
    [Serializable]
    private sealed class Entry
    {
        public string sceneKey;
        public string sceneName;
    }

    [SerializeField] private Entry[] entries;

    public bool TryResolve(string sceneKey, out string sceneName)
    {
        sceneName = null;
        if (!CheckpointDataRules.ValidId(sceneKey) ||
            entries == null)
            return false;

        int matches = 0;
        foreach (Entry entry in entries)
        {
            if (entry == null ||
                !string.Equals(
                    entry.sceneKey, sceneKey,
                    StringComparison.Ordinal))
                continue;

            matches++;
            sceneName = entry.sceneName;
        }

        return matches == 1 &&
            !string.IsNullOrWhiteSpace(sceneName);
    }
}
~~~

Cấu hình asset trong Inspector:

| `sceneKey` | `sceneName` | Checkpoints phải có |
| --- | --- | --- |
| `forest_01` | `ForestNorth` | `entry`, `bridge_cp` |
| `cave_02` | `CaveEntrance` | `entry`, `deep_cp` |
| `boss_03` | `BossArena` | `entry`, `gate_cp` |

**Các bước Editor cần kiểm:**

1. Scene `ForestNorth`/`CaveEntrance`/`BossArena` được đưa vào **Build Settings/Build Profiles Scene List** (giao diện tùy phiên bản Unity).
2. Các `sceneKey` trong catalog không trùng, và `sceneName` thực tế đúng với Scene asset được build; không có **hai Scene cùng tên** dẫn tới load không rõ.
3. Không dùng `sceneKey` hiển thị làm tên địa phương hóa; `"forest_01"` có thể map sang Scene filename mới nhưng vẫn phải giữ cùng ID save.
4. Khi bỏ một Scene khỏi build, phải có **save migration hoặc đường fallback được người dùng biết**, không silently load một Scene khác.
5. Nếu sử dụng Addressables scene hoặc additive loading, thay loader/catalog tương ứng và quản lý nhiều Scene keys cùng lúc. Ví dụ này **chỉ tải Single Scene qua `SceneManager.LoadSceneAsync`**.

Nếu người chơi mở save v1 chứa `sceneKey="forest_01"` mà bản mới đổi thành `north_forest_v2`, dù tên file Scene vẫn là `ForestNorth`, save sẽ **không resolve**. Giữ ID cũ trong catalog hoặc cung cấp migration có test; không thay ID kỹ thuật khi chỉ đổi tên hiển thị.

## 8. Anchor checkpoint và vị trí hồi sinh sau khi Scene load

Một checkpoint gồm `checkpointId` và một `Transform` được level designer đặt có chủ đích. **Lưu ID** thay vì vị trí world-space giúp khi chỉnh địa hình/cầu/địa hình vật lý, level có thể cập nhật điểm hồi sinh mà không buộc save cũ đặt nhân vật vào trong tường.

Tạo `CheckpointAnchor.cs`:

~~~csharp
using UnityEngine;

public sealed class CheckpointAnchor : MonoBehaviour
{
    [SerializeField] private string checkpointId;

    public string CheckpointId => checkpointId;
}
~~~

Trong mỗi Scene gameplay, tạo một GameObject `SceneCheckpointContext` với đúng `sceneKey`, kéo `playerRoot`, các `CheckpointAnchor` và component input cần khóa khi restore. Tạo `SceneCheckpointContext.cs`:

~~~csharp
using UnityEngine;

public sealed class SceneCheckpointContext : MonoBehaviour
{
    [SerializeField] private string sceneKey;
    [SerializeField] private Transform playerRoot;
    [SerializeField] private CharacterController characterController;
    [SerializeField] private Behaviour[] gameplayInputBehaviours;
    [SerializeField] private CheckpointAnchor[] anchors;

    public string SceneKey => sceneKey;

    private void OnEnable()
    {
        SetInputReady(false);
    }

    public void SetInputReady(bool ready)
    {
        if (gameplayInputBehaviours == null)
            return;

        foreach (Behaviour input in gameplayInputBehaviours)
        {
            if (input != null)
                input.enabled = ready;
        }
    }

    public bool HasAnchor(string checkpointId)
    {
        if (!CheckpointDataRules.ValidId(checkpointId) ||
            anchors == null)
            return false;

        int found = 0;
        foreach (CheckpointAnchor anchor in anchors)
        {
            if (anchor != null &&
                anchor.CheckpointId == checkpointId)
                found++;
        }
        return found == 1; // 0 hoặc 2 anchor cùng ID đều lỗi.
    }

    public bool TryPlacePlayer(string checkpointId)
    {
        if (playerRoot == null || !HasAnchor(checkpointId))
            return false;

        foreach (CheckpointAnchor anchor in anchors)
        {
            if (anchor == null ||
                anchor.CheckpointId != checkpointId)
                continue;

            bool wasEnabled = characterController != null &&
                characterController.enabled;

            if (characterController != null)
                characterController.enabled = false;

            playerRoot.SetPositionAndRotation(
                anchor.transform.position,
                anchor.transform.rotation);

            if (characterController != null)
                characterController.enabled = wasEnabled;

            return true;
        }
        return false;
    }
}
~~~

**Phạm vi ví dụ:** nhân vật có thể được định vị qua `Transform`, tùy chọn `CharacterController`. Nếu controller vật lý dùng **Rigidbody**, phải reset velocity/angular velocity, đặt vị trí/rotation bằng API vật lý phù hợp phiên bản Unity và cân nhắc `Physics.SyncTransforms`/FixedUpdate. Nếu đang dùng **XR Origin** hoặc Netcode, vị trí root và quyền sở hữu khác; không lấy đoạn `SetPositionAndRotation` này gắn thẳng vào HMD camera hoặc client-authoritative network replica.

**Mức an toàn khi restore:** anchor phải đặt trên bề mặt hợp lệ, không ở trong Collider, trên vùng walkable nếu dùng NavMesh; đặt camera/fade và tắt input trước khi dịch chuyển để tránh một frame người chơi thấy vị trí sai. Với animation/physics đang có lực, reset state chuyển động trước khi bật điều khiển. Nếu không có anchor, **giữ input tắt và báo lỗi**, không tự dịch chuyển tới tọa độ `(0,0,0)`.

## 9. Điều phối khôi phục: `GameProgress` tồn tại xuyên Scene

Các lớp state/file không tự biết Scene đã load xong. Một MonoBehaviour **duy nhất** làm owner sẽ:

1. Tải/validate save khi người chơi bấm **Continue**.
2. Khởi tạo runtime state từ snapshot, rồi **đặt `ActiveSceneKey` trước lúc mở Scene**.
3. Tải Scene qua `SceneManager.LoadSceneAsync` ở chế độ `Single`.
4. Tìm đúng `SceneCheckpointContext` và anchor, đặt nhân vật vào checkpoint.
5. Chỉ khi restore thành công mới bật gameplay input và cho pickup nhận trigger.
6. Khi người chơi nhặt item, cập nhật **RAM**; khi chạm checkpoint, ghi snapshot ra hai slot.
7. Khi nhân vật chết, **bỏ state chưa commit** và nạp lại checkpoint cuối.

Đặt `GameProgress` trên GameObject `PersistentServices` trong **Bootstrap/Menu Scene**, kéo `SceneKeyCatalog` trong Inspector, không để Scene gameplay tạo lại service này. `DontDestroyOnLoad` chỉ áp dụng cho owner, **không áp cho pickup/anchor**. Khi dùng Play Mode trực tiếp ở `ForestNorth` mà không qua bootstrap, cần một test bootstrap rõ ràng thay vì mong GameProgress tự xuất hiện.

Tạo `GameProgress.cs`:

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class GameProgress : MonoBehaviour
{
    public static GameProgress Instance { get; private set; }

    [SerializeField] private SceneKeyCatalog catalog;
    [SerializeField] private string firstSceneKey = "forest_01";
    [SerializeField] private string entryCheckpointId = "entry";

    private CheckpointSaveStore store;
    private ProgressState progress = new ProgressState();
    private CheckpointSaveData lastCommitted;
    private SceneCheckpointContext currentContext;
    private bool loading;
    private bool ready;

    public string ActiveSceneKey { get; private set; }
    public bool CanInteract => ready && !loading;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
        store = new CheckpointSaveStore(
            Application.persistentDataPath);
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }

    // Nút Continue: nếu save không hợp lệ thì ở lại menu,
    // không tự ghi đè dữ liệu cũ.
    public bool ContinueSavedGame()
    {
        if (loading || ready || catalog == null ||
            !store.TryLoad(out CheckpointSaveData data) ||
            !catalog.TryResolve(data.sceneKey, out _))
            return false;

        progress = ProgressState.FromValidatedSnapshot(data);
        lastCommitted = data;
        StartCoroutine(
            LoadAndRestore(data.sceneKey, data.checkpointId));
        return true;
    }

    // Nút New Game CHỈ gọi sau khi xác nhận xóa save cũ.
    public bool StartNewGame()
    {
        if (loading || ready || catalog == null ||
            !catalog.TryResolve(firstSceneKey, out _) ||
            !CheckpointDataRules.ValidId(entryCheckpointId))
            return false;

        if (!store.TryClear(out string error))
        {
            Debug.LogError(error);
            return false;
        }

        progress = new ProgressState();
        lastCommitted = null;
        StartCoroutine(
            LoadAndRestore(firstSceneKey, entryCheckpointId));
        return true;
    }

    public bool HasCollected(string sceneKey, string pickupId)
    {
        return progress.WasPicked(sceneKey, pickupId);
    }

    public bool TryCollect(
        string sceneKey, string pickupId,
        string itemId, int quantity)
    {
        return CanInteract &&
            sceneKey == ActiveSceneKey &&
            progress.TryCollect(
                sceneKey, pickupId, itemId, quantity);
    }

    public bool ActivateCheckpoint(
        string sceneKey, string checkpointId)
    {
        if (!CanInteract || sceneKey != ActiveSceneKey ||
            currentContext == null ||
            !currentContext.HasAnchor(checkpointId))
            return false;

        CheckpointSaveData candidate = progress.CreateSnapshot(
            sceneKey, checkpointId);

        if (!store.TryCommit(candidate, out string error))
        {
            Debug.LogError("Checkpoint save failed: " + error);
            return false;
        }

        // Chỉ cập nhật mốc cuối sau khi file đã ghi + kiểm.
        lastCommitted = candidate;
        return true;
    }

    public bool ReloadLastCheckpoint()
    {
        if (loading || !ready || lastCommitted == null)
            return false;

        // Bỏ pickup/inventory nhặt thêm sau checkpoint.
        progress = ProgressState.FromValidatedSnapshot(lastCommitted);
        StartCoroutine(LoadAndRestore(
            lastCommitted.sceneKey, lastCommitted.checkpointId));
        return true;
    }

    // Chuyển màn nhưng KHÔNG tự lưu checkpoint mới.
    public bool TravelToScene(string sceneKey,
        string arrivalCheckpointId = "entry")
    {
        if (loading || !ready || catalog == null ||
            !catalog.TryResolve(sceneKey, out _) ||
            !CheckpointDataRules.ValidId(arrivalCheckpointId))
            return false;

        StartCoroutine(
            LoadAndRestore(sceneKey, arrivalCheckpointId));
        return true;
    }

    private IEnumerator LoadAndRestore(
        string sceneKey, string checkpointId)
    {
        loading = true;
        ready = false;
        if (currentContext != null)
            currentContext.SetInputReady(false);
        currentContext = null;

        if (!catalog.TryResolve(
            sceneKey, out string sceneName))
        {
            Debug.LogError("Scene key không có trong catalog.");
            loading = false;
            yield break;
        }

        // Pickup.OnEnable có thể chạy TRONG lúc tải Scene.
        // State và ActiveSceneKey phải sẵn từ trước.
        ActiveSceneKey = sceneKey;

        AsyncOperation operation = null;
        try
        {
            operation = SceneManager.LoadSceneAsync(
                sceneName, LoadSceneMode.Single);
        }
        catch (System.Exception e)
        {
            Debug.LogError(
                "Không thể tải Scene: " + e.GetType().Name);
        }
        if (operation == null)
        {
            Debug.LogError("LoadSceneAsync không khởi động được.");
            loading = false;
            yield break;
        }

        yield return operation;

        // Ví dụ tương thích nhiều LTS; trong Unity mới,
        // FindObjectsByType có thể được ưu tiên.
        SceneCheckpointContext[] contexts =
            FindObjectsOfType<SceneCheckpointContext>();

        int matches = 0;
        foreach (SceneCheckpointContext context in contexts)
        {
            if (context.SceneKey != sceneKey)
                continue;

            currentContext = context;
            matches++;
        }

        if (matches != 1 ||
            !currentContext.TryPlacePlayer(checkpointId))
        {
            Debug.LogError(
                "Restore fail: scene context/anchor thiếu hoặc trùng.");
            loading = false;
            yield break; // ready vẫn false, không bật input.
        }

        currentContext.SetInputReady(true);
        ready = true;
        loading = false;
        Debug.Log("Restore checkpoint complete: " +
            sceneKey + "/" + checkpointId);
    }
}
~~~

### 9.1. Thứ tự lifecycle cần chú ý

`SceneManager.LoadSceneAsync` bắt đầu tải Scene, còn `Awake`/`OnEnable` của GameObject trong Scene có thể chạy **trước khi coroutine owner tiếp tục sau `yield return operation`**. Vì vậy code chủ động đặt **`progress` và `ActiveSceneKey` trước lệnh load**; pickup sẽ dựa vào chúng trong `OnEnable` để ẩn đúng.

Trong `SceneCheckpointContext.OnEnable`, input scripts bị tắt **trước khi gameplay được mở**. Sau khi load xong, `GameProgress` đặt player vào anchor rồi bật input. Dự án dùng timeline/physics/animation hoặc scene transition phức tạp cần thêm **fade, camera readiness và reset motion**; không coi một lần `yield return LoadSceneAsync` đủ để toàn bộ dịch vụ async (Addressables, NavMesh, networking) đã sẵn.

**Lưu ý xử lý lỗi:** code mẫu ghi lỗi rồi giữ `ready=false` khi scene/anchor không hợp lệ. Menu pause/recovery phải vẫn có thể mở và quay về safe menu; không để người chơi kẹt trong một màn trống. Nếu Scene asset thiếu khỏi build, Unity có thể ném exception ở lệnh `LoadSceneAsync`; trong sản phẩm nên kiểm preflight scene catalog/build và xử lý lỗi trước khi bắt đầu load.

### 9.2. Đừng tự lưu trong `OnDisable`/`OnApplicationQuit`

Mobile app có thể bị kill mà không gọi đủ callback, Scene unload cũng kích hoạt `OnDisable` cho nhiều script. Nếu mỗi pickup hoặc UI tự lưu trong `OnDestroy`, save có thể chứa **trạng thái nửa hồi phục** hoặc ghi sau khi Scene đã unload. Chỉ **checkpoint owner** (hoặc hệ auto-save được thiết kế tách riêng) được phép commit snapshot.

Nếu game muốn autosave khi background, cần transactional policy rõ và không dựa duy nhất vào `OnApplicationQuit`. Đặc biệt, đừng gọi `ActivateCheckpoint` trong `OnDisable` của mọi Scene: nó có thể ghi sceneKey/anchor sai ngay lúc chuyển màn.

## 10. Pickup trong Scene: ẩn đúng vật phẩm đã được ghi nhận

Mỗi prefab pickup đặt trong Scene cần một component có **ba định danh serialized**:

- `sceneKey`: Scene chứa pickup, ví dụ `forest_01`.
- `pickupId`: instance ID ổn định, ví dụ `gem_blue_01`.
- `itemId` + `quantity`: phần thưởng khi được nhặt, ví dụ `gem_blue × 1`.

Tạo `PersistentPickup.cs`:

~~~csharp
using UnityEngine;

public sealed class PersistentPickup : MonoBehaviour
{
    [SerializeField] private string sceneKey;
    [SerializeField] private string pickupId;
    [SerializeField] private string itemId;
    [SerializeField, Min(1)] private int quantity = 1;

    private void OnEnable()
    {
        if (!CheckpointDataRules.ValidId(sceneKey) ||
            !CheckpointDataRules.ValidId(pickupId) ||
            !CheckpointDataRules.ValidId(itemId))
        {
            Debug.LogError(
                "Pickup cần sceneKey/pickupId/itemId ổn định.",
                this);
            enabled = false;
            return;
        }

        GameProgress session = GameProgress.Instance;
        if (session == null)
        {
            Debug.LogWarning(
                "Chưa có GameProgress: mở game từ Bootstrap.", this);
            return;
        }

        // OnEnable của Scene chạy trước lúc coroutine load hoàn tất.
        // State đã được GameProgress khôi phục từ trước LoadScene.
        if (session.HasCollected(sceneKey, pickupId))
            gameObject.SetActive(false);
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player"))
            return;

        GameProgress session = GameProgress.Instance;
        if (session == null)
            return;

        // Ghi nhận inventory + picked state chỉ một lần.
        // Không tắt item nếu TryCollect trả false.
        if (session.TryCollect(
            sceneKey, pickupId, itemId, quantity))
        {
            gameObject.SetActive(false);
        }
    }
}
~~~

### 10.1. Cách cấu hình prefab pickup

1. Collider của pickup đặt `Is Trigger = true`; player có tag `Player` trên Collider được dùng; cấu hình Rigidbody/CharacterController và Physics Layer Collision Matrix theo quy tắc Unity để trigger callback phát sinh.
2. Kéo `PersistentPickup` vào prefab/instance; **ID của mỗi instance đặt sẵn phải duy nhất trong Scene**. Không cho toàn bộ bản sao dùng cùng `pickupId` mặc định của prefab.
3. `itemId` phải khớp inventory catalog do game quản lý; `quantity` chỉ dùng trong giới hạn của `ProgressState`.
4. Pickup không thuộc `DontDestroyOnLoad` và không phải static singleton. Tải lại Scene sẽ tạo instance từ Scene; `OnEnable` kiểm state, item đã nhặt được ẩn ngay.
5. Nếu item dùng VFX/âm thanh khi nhặt, phát hiệu ứng **sau khi `TryCollect` thành công**, trước khi ẩn item hoặc thông qua effect owner khác; không phát reward hai lần do hai Collider.

**Đừng dùng `Destroy(gameObject)` như bản ghi vĩnh viễn.** `Destroy` chỉ xóa object runtime hiện tại; Scene load lại sẽ tạo nó từ asset. `SetActive(false)` ở đây chỉ thay đổi hiển thị/physics của lần chạy hiện tại; **dữ liệu `ProgressState` mới quyết định có ẩn lại khi restore hay không**.

### 10.2. Trùng ID trong Scene là lỗi thiết kế, không phải trường hợp bình thường

Nếu hai pickup của `forest_01` đều mang `gem_blue_01`, nhặt một sẽ ghi khóa; pickup kia sau khi Scene load có thể cũng bị ẩn, khiến người chơi mất item chưa từng lấy. **Không sửa bằng cách xóa kiểm duplicate trong `ProgressState`.** Cần editor validation liệt kê mọi `PersistentPickup` trong Scene, nhóm theo cặp `sceneKey/pickupId` và chặn build khi có trùng hoặc sceneKey không khớp `SceneCheckpointContext.SceneKey`.

Nếu muốn pool pickup runtime, pooling có lifecycle riêng: mỗi instance phải được cấp **mã spawn bền vững theo nội dung level**, không tạo GUID ngẫu nhiên ở `OnEnable`, và reset local state mỗi lần lấy từ pool. Với drop loot tự sinh có random roll, lưu **seed + spawn identity + reward roll** hoặc state entity theo server/quest; không tự giả định một item prefab ID là đủ.

## 11. Checkpoint trigger: chỉ commit khi người chơi chạm mốc hợp lệ

Vùng checkpoint được đặt cạnh một `CheckpointAnchor` tương ứng. Trigger chỉ yêu cầu **GameProgress** tạo snapshot, không tự ghi JSON và không tự đổi Scene.

Tạo `CheckpointTrigger.cs`:

~~~csharp
using UnityEngine;

public sealed class CheckpointTrigger : MonoBehaviour
{
    [SerializeField] private string sceneKey;
    [SerializeField] private string checkpointId;

    // Debounce khi player có nhiều collider hoặc trigger lặp.
    private float nextAllowedTime;

    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player") ||
            Time.unscaledTime < nextAllowedTime)
            return;

        GameProgress session = GameProgress.Instance;
        if (session == null)
            return;

        if (session.ActivateCheckpoint(sceneKey, checkpointId))
        {
            nextAllowedTime = Time.unscaledTime + 0.75f;
            Debug.Log(
                "Checkpoint saved: " + sceneKey + "/" +
                checkpointId);
            // Tại đây cập nhật UI/VFX checkpoint active.
        }
    }
}
~~~

**Vì sao có debounce?** Trigger có thể phát sinh nhiều event trong thời gian ngắn; mỗi event nếu commit sẽ ghi thêm một sequence/slot dù snapshot chưa đổi. `0,75 giây` chỉ là policy demo, không phải Unity default. Nếu game có nhiều Collider cho một player, cách chắc hơn là gom tương tác qua một **PlayerInteractor** duy nhất; kiểm cooldown một mình không thay thế validation trên service.

**Checkpoint đầu game:** trước khi kích hoạt checkpoint `entry` đầu tiên, `lastCommitted` có thể là `null`. Trong mẫu, người chơi chưa thể **ReloadLastCheckpoint** cho đến khi có một commit. Hãy đặt vùng `entry` sao cho nhân vật **thực sự đi qua sau khi input đã ready**, hoặc chủ động gọi `ActivateCheckpoint(firstSceneKey, "entry")` từ bước khởi tạo có kiểm soát sau khi Scene khôi phục. Đừng dựa vào `OnTriggerEnter` nếu player đã đứng sẵn bên trong vùng và không có sự kiện enter mới. Nếu sử dụng save slot cũ, nút Continue sẽ lấy checkpoint đã lưu, không tự ghi đè nó bằng `entry`.

### 11.1. Khi nào hiển thị biểu tượng “đã lưu”?

Chỉ khi `ActivateCheckpoint` trả `true` (file đã ghi, đọc kiểm slot mới và snapshot được nhận). Nếu storage đầy hoặc bị từ chối quyền ghi, không hiện icon **Save Complete** giả. UI nên có:

- **Saving** ngắn, chỉ khi có tác vụ chưa hoàn thành trong phiên bản async.
- **Saved** khi hoàn tất xác minh.
- **Save Failed / Retry** với hướng dẫn an toàn và có thể giữ gameplay nhưng thông báo **chưa có mốc mới**.

Mã mẫu ghi đồng bộ trên main thread; UI có thể cập nhật ngay sau return. Nếu chuyển sang async write, trả callback/Task kết quả thật và serialize requests theo thứ tự; **không** cập nhật `lastCommitted` trước khi disk commit thành công.

## 12. Chuỗi khôi phục: trước/sau checkpoint, qua Scene và khởi động lại

### 12.1. Một ví dụ đầy đủ

Giả sử người chơi có dữ liệu:

| Thời điểm | Scene hiện tại | Hành động | Runtime state | Last committed snapshot |
| --- | --- | --- | --- | --- |
| **T0** | `forest_01` | Vào từ `entry`, chưa nhặt gì. | `{}` | Chưa có. |
| **T1** | `forest_01` | Nhặt `gem_blue_01` → `gem_blue ×1`. | `{forest_01/gem_blue_01}` | Chưa có. |
| **T2** | `forest_01` | Kích hoạt `bridge_cp` và lưu. | Giữ đá xanh. | `forest_01/bridge_cp`; đá xanh ×1. |
| **T3** | `forest_01` | Nhặt `gate_key_01` → `gate_key ×1`. | Đá xanh + chìa khóa. | **Vẫn chỉ có đá xanh.** |
| **T4** | `forest_01` | Chết → Reload. | Được tạo mới từ T2. | Không thay đổi. |
| **T5** | `forest_01` | Tải Scene hoàn tất, về `bridge_cp`. | Đá xanh ×1, chìa khóa ×0. | `forest_01/bridge_cp`. |
| **T6** | `forest_01` | Ấn lại trigger chìa khóa. | Nhặt lại `gate_key ×1`. | Vẫn chỉ có đá xanh nếu chưa lưu. |

Kết quả ở T5: **viên đá đã nhặt trước checkpoint bị ẩn**, chìa khóa nhặt sau checkpoint **xuất hiện lại**; inventory khớp **đá xanh ×1, chìa khóa ×0**. Không có tình huống “vừa giữ chìa khóa trong inventory vừa thấy một bản chìa khóa mới để nhặt lần nữa” khi dữ liệu restore nhất quán.

### 12.2. Đi qua màn khác rồi chết

Ví dụ người chơi ở `forest_01` đã commit `bridge_cp`, sau đó vào `cave_02` và nhặt `coin_entrance_01` nhưng **không kích hoạt checkpoint hang**:

1. Trong RAM, `progress` có cả `forest_01/gem_blue_01` và `cave_02/coin_entrance_01`; quay lại hang **trong cùng lượt chơi** vẫn ẩn đồng tiền đã nhặt.
2. `lastCommitted` vẫn trỏ `forest_01/bridge_cp`, nên chết trong hang sẽ **tải lại `ForestNorth`** và bỏ `coin_entrance_01` chưa commit.
3. Sau này vào hang lại, đồng tiền **hiện lại** và có thể nhặt, trong khi đá xanh ở rừng vẫn ẩn.
4. Nếu người chơi kích hoạt `cave_02/deep_cp` sau khi nhặt đồng tiền, snapshot mới lưu **cả hai Scene records**. Reload tiếp sẽ vào `CaveEntrance` ở `deep_cp`, giữ đồng tiền.

**Lưu collected theo từng Scene trong một save tổng** thay vì chỉ lưu danh sách của Scene hiện tại. Nếu chỉ lưu `pickedIds` không kèm sceneKey, hai Scene dùng trùng `pickupId` sẽ tác động sai lẫn nhau.

### 12.3. Thoát ứng dụng và bấm Continue

Khi app tắt sau T3 (chưa checkpoint mới), file vẫn là T2. Lần mở sau `ContinueSavedGame`:

- Đọc slot hợp lệ cao nhất.
- Kiểm schema, checksum, sceneKey có trong catalog.
- Khởi tạo `ProgressState` **từ snapshot**, không từ object scene cũ.
- Tải `ForestNorth`, Pickup `gem_blue_01` tự ẩn khi `OnEnable`.
- Đặt player tại anchor `bridge_cp`, bật input, cập nhật UI inventory từ `ProgressState`.

**Nếu cả hai slot hỏng:** đừng tự chạy `StartNewGame` rồi xóa save. Đưa người chơi đến menu recovery, báo thông tin phù hợp và cho lựa chọn có xác nhận.

## 13. EditMode NUnit: kiểm state trước khi chạy Scene thật

Các lớp `ProgressState`, `CheckpointDataRules` và `CheckpointSaveStore` không cần physics hay Player Controller để kiểm logic. Tạo **EditMode Test Assembly** trong Unity Test Framework, thêm reference tới runtime assembly chứa các lớp trên.

### 13.1. Kiểm nhặt một lần và rollback về snapshot

Tạo `ProgressStateTests.cs`:

~~~csharp
using NUnit.Framework;
using UnityEngine;

public sealed class ProgressStateTests
{
    [Test]
    public void SamePickup_CannotGrantTwoRewards()
    {
        var state = new ProgressState();

        Assert.IsTrue(state.TryCollect(
            "forest_01", "gem_blue_01", "gem_blue", 1));
        Assert.IsFalse(state.TryCollect(
            "forest_01", "gem_blue_01", "gem_blue", 1));

        Assert.AreEqual(1, state.ItemCount("gem_blue"));
    }

    [Test]
    public void SamePickupId_InDifferentScenes_IsIndependent()
    {
        var state = new ProgressState();

        Assert.IsTrue(state.TryCollect(
            "forest_01", "coin_01", "coin", 5));
        Assert.IsTrue(state.TryCollect(
            "cave_02", "coin_01", "coin", 2));

        Assert.AreEqual(7, state.ItemCount("coin"));
        Assert.IsTrue(state.WasPicked("forest_01", "coin_01"));
        Assert.IsTrue(state.WasPicked("cave_02", "coin_01"));
    }

    [Test]
    public void UnsavedPickup_IsLostAfterCheckpointReload()
    {
        var state = new ProgressState();
        state.TryCollect(
            "forest_01", "gem_blue_01", "gem_blue", 1);

        CheckpointSaveData committed = state.CreateSnapshot(
            "forest_01", "bridge_cp");

        state.TryCollect(
            "forest_01", "gate_key_01", "gate_key", 1);
        Assert.AreEqual(1, state.ItemCount("gate_key"));

        ProgressState restored =
            ProgressState.FromValidatedSnapshot(committed);

        Assert.AreEqual(1, restored.ItemCount("gem_blue"));
        Assert.AreEqual(0, restored.ItemCount("gate_key"));
        Assert.IsTrue(restored.WasPicked(
            "forest_01", "gem_blue_01"));
        Assert.IsFalse(restored.WasPicked(
            "forest_01", "gate_key_01"));
    }

    [Test]
    public void JsonRoundTrip_PreservesCheckpointAndPickedPairs()
    {
        var state = new ProgressState();
        state.TryCollect(
            "cave_02", "coin_entrance_01", "coin", 5);
        CheckpointSaveData snapshot = state.CreateSnapshot(
            "cave_02", "deep_cp");

        string json = JsonUtility.ToJson(snapshot);
        CheckpointSaveData decoded =
            JsonUtility.FromJson<CheckpointSaveData>(json);

        Assert.IsTrue(CheckpointDataRules.TryValidate(
            decoded, out string error), error);
        Assert.AreEqual("cave_02", decoded.sceneKey);
        Assert.AreEqual("deep_cp", decoded.checkpointId);

        var restored =
            ProgressState.FromValidatedSnapshot(decoded);
        Assert.AreEqual(5, restored.ItemCount("coin"));
        Assert.IsTrue(restored.WasPicked(
            "cave_02", "coin_entrance_01"));
    }

    [Test]
    public void InvalidOrDuplicateRecords_AreRejected()
    {
        var save = new CheckpointSaveData
        {
            sceneKey = "forest_01",
            checkpointId = "bridge_cp"
        };
        save.collected.Add(new CollectedPickupRecord
        {
            sceneKey = "forest_01", pickupId = "gem_blue_01"
        });
        save.collected.Add(new CollectedPickupRecord
        {
            sceneKey = "forest_01", pickupId = "gem_blue_01"
        });

        Assert.IsFalse(CheckpointDataRules.TryValidate(
            save, out _));
    }

    [Test]
    public void RejectedCollect_DoesNotHalfUpdateInventory()
    {
        var state = new ProgressState();

        Assert.IsFalse(state.TryCollect(
            "forest_01", "wrong_01", "coin", -1));
        Assert.IsFalse(state.WasPicked(
            "forest_01", "wrong_01"));
        Assert.AreEqual(0, state.ItemCount("coin"));
    }
}
~~~

### 13.2. Kiểm two-slot recovery khi bản ghi mới bị hỏng

Để test không chạm save của người chơi thật, constructor `CheckpointSaveStore` nhận directory riêng. Ví dụ `CheckpointSaveStoreTests.cs` dùng thư mục tạm **do test tạo và xóa**:

~~~csharp
using System;
using System.IO;
using NUnit.Framework;

public sealed class CheckpointSaveStoreTests
{
    private string directory;
    private CheckpointSaveStore store;

    [SetUp]
    public void SetUp()
    {
        directory = Path.Combine(
            Path.GetTempPath(),
            "checkpoint-test-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        store = new CheckpointSaveStore(directory);
    }

    [TearDown]
    public void TearDown()
    {
        if (Directory.Exists(directory))
            Directory.Delete(directory, recursive: true);
    }

    [Test]
    public void LatestValidCommit_IsLoaded()
    {
        var first = new ProgressState();
        first.TryCollect(
            "forest_01", "gem_blue_01", "gem_blue", 1);

        Assert.IsTrue(store.TryCommit(
            first.CreateSnapshot("forest_01", "entry"),
            out string error), error);

        Assert.IsTrue(store.TryCommit(
            first.CreateSnapshot("forest_01", "bridge_cp"),
            out error), error);

        Assert.IsTrue(store.TryLoad(
            out CheckpointSaveData loaded));
        Assert.AreEqual("bridge_cp", loaded.checkpointId);
    }

    [Test]
    public void CorruptLatestSlot_RestoresPreviousCommit()
    {
        var state = new ProgressState();
        state.TryCollect(
            "forest_01", "gem_blue_01", "gem_blue", 1);

        Assert.IsTrue(store.TryCommit(
            state.CreateSnapshot("forest_01", "entry"),
            out string error), error);

        state.TryCollect(
            "forest_01", "gate_key_01", "gate_key", 1);
        Assert.IsTrue(store.TryCommit(
            state.CreateSnapshot("forest_01", "bridge_cp"),
            out error), error);

        // Commit đầu ghi slot_0; commit thứ hai ghi slot_1.
        File.WriteAllText(
            Path.Combine(directory, "checkpoint_slot_1.json"),
            "{ broken json");

        Assert.IsTrue(store.TryLoad(
            out CheckpointSaveData recovered));
        Assert.AreEqual("entry", recovered.checkpointId);

        var restored =
            ProgressState.FromValidatedSnapshot(recovered);
        Assert.AreEqual(1, restored.ItemCount("gem_blue"));
        Assert.AreEqual(0, restored.ItemCount("gate_key"));
    }

    [Test]
    public void NoValidSlot_DoesNotPretendContinueSucceeded()
    {
        Assert.IsFalse(store.TryLoad(out _));
    }
}
~~~

**Ý nghĩa của test:** slot thứ hai hỏng thì hệ **đọc lại commit thứ nhất**, không tự nhận “bridge_cp đã được lưu” khi file mới không còn hợp lệ. Với unit test, `Directory.Delete` dùng trên một thư mục tạm do test sở hữu; **không bao giờ dùng cùng mã dọn này trên `Application.persistentDataPath` của người chơi**.

NUnit không kiểm được callback vật lý, Scene build list, vị trí anchor, collider setup hay frame render. Phần đó cần PlayMode/Player tests có scene fixture.

## 14. Ma trận PlayMode và Player: không chỉ thấy item biến mất

Một buổi thử đúng cần xem **đồng thời**: player ở Scene nào, anchor nào, object nào được active, inventory bao nhiêu, file commit chứa gì và điều gì xảy ra sau khởi động lại.

| Case | Bước thực hiện | Kỳ vọng bắt buộc |
| --- | --- | --- |
| **P1 — New Game** | Xác nhận New Game, vào `forest_01/entry`. | Player ở đúng anchor; mọi pickup chưa nhặt đều hiện. |
| **P2 — Collect duplicate** | Cho nhiều Collider/trigger cùng chạm `gem_blue_01`. | Inventory gem ×1, không phải ×2; pickup ẩn. |
| **P3 — Commit** | Nhặt gem, đi tới `bridge_cp` và lưu. | `TryCommit` PASS; slot hợp lệ có `forest_01/bridge_cp` và gem. |
| **P4 — Unsaved rollback** | Sau P3 nhặt key rồi chết. | Gem ẩn/được giữ; key **hiện lại**, inventory key = 0. |
| **P5 — App restart** | Sau P3 nhặt key, tắt Player rồi Continue. | Tương tự P4; không tự lưu key khi app quit. |
| **P6 — Cross-scene** | Từ forest sang cave, nhặt coin nhưng chưa checkpoint, chết. | Về forest/bridge_cp, coin cave chưa commit. |
| **P7 — New scene checkpoint** | Từ forest sang cave, nhặt coin, lưu `deep_cp`, chết. | Về cave/deep_cp, coin cave đã nhặt phải ẩn; gem forest vẫn được lưu. |
| **P8 — Same pickupId, different Scene** | Đặt `coin_01` ở cả forest và cave. | Cả hai có thể nhặt độc lập nếu sceneKey đúng. |
| **P9 — Duplicate ID in same Scene** | Hai item cùng `forest_01/coin_01`. | Editor validation báo lỗi; không cho build phát hành. |
| **P10 — Missing anchor** | Save chỉ `bridge_cp` nhưng xóa anchor khi sửa Scene. | Restore FAIL và giữ input khóa; có đường recovery/migration. |
| **P11 — Missing Scene mapping** | Save `forest_01` nhưng catalog thiếu key. | Continue FAIL, không tự mở Scene khác hoặc overwrite save. |
| **P12 — Corrupt latest save** | Sửa hỏng slot mới, giữ slot cũ. | Hệ chọn bản cũ hợp lệ và báo recovery phù hợp. |
| **P13 — Corrupt both slots** | Sửa hỏng cả hai trong fixture test. | Không Continue; yêu cầu chọn recovery/New Game có xác nhận. |
| **P14 — Full disk/read-only** | Mô phỏng storage error có kiểm soát. | Checkpoint không báo Saved; last committed giữ nguyên. |
| **P15 — Rapid scene reload** | Bấm Reload liên tục; gọi chuyển Scene giữa lúc loading. | Một load operation; không nhân đôi GameProgress/Input/Inventory. |
| **P16 — Rename Scene asset** | Đổi tên `ForestNorth`, cập nhật catalog nhưng giữ `forest_01`. | Save cũ vẫn vào đúng Scene, pickup IDs không đổi. |

### 14.1. Kiểm trên Player theo đúng nền tảng

- **Windows/macOS/Linux:** test path lưu, quyền ghi, backup sau force close khi có thể kiểm soát và test sau nâng build.
- **Android/iOS:** test app background/foreground, force stop, low storage, upgrade từ bản trước, uninstall/reinstall theo kỳ vọng save; không giả định callback `OnApplicationQuit` luôn được gọi.
- **WebGL:** lưu trữ phụ thuộc browser/origin/quota/flush; xác minh `Application.persistentDataPath`, refresh tab, private mode và giới hạn browser cụ thể trên build thật.
- **Console/cloud save:** theo SDK và yêu cầu platform; nhiều user profiles hoặc cloud conflict cần namespacing, encryption/access controls và recovery policy.

**Lưu ý về quyền riêng tư:** save chứa trạng thái game trong `persistentDataPath` không phải nơi lưu token đăng nhập hay secret server. Nếu save có thông tin cá nhân, áp policy bảo vệ dữ liệu và mã hóa ở tầng phù hợp; checksum `SHA-256` của ví dụ **không mã hóa**.

### 14.2. Các log có thể đối chiếu

~~~text
Build             : ForestRunner 1.4.0 / revision demo-01
Unity / Platform  : <actual Unity version> / Android ARM64
Save schema       : 1
Active sceneKey   : forest_01
Checkpoint        : bridge_cp
Committed pickups : forest_01/gem_blue_01
Committed items   : gem_blue=1
Runtime extra     : forest_01/gate_key_01 (not committed)
Reload origin     : last valid save slot
After reload      : forest_01/bridge_cp
Visible pickups   : gate_key_01 only; gem_blue_01 hidden
Inventory         : gem_blue=1, gate_key=0
Result            : PASS / FAIL / NOT TESTED
~~~

Đây là **mẫu báo cáo**, chưa phải kết quả đã chạy trên Player. Không log toàn bộ dữ liệu người chơi hoặc lưu đường dẫn private chứa tài khoản khi chỉ cần sceneKey/checkpointId/pickupId để tái hiện lỗi.

## 15. Lỗi thường gặp và hướng điều tra

| Hiện tượng | Nguyên nhân điển hình | Kiểm và xử lý |
| --- | --- | --- |
| Continue vào sai Scene sau khi thêm menu mới | Lưu `buildIndex` thay vì ID nội dung. | Dùng `sceneKey` + Scene Catalog, kiểm migration. |
| Continue báo load Scene thất bại | Mapping thiếu, sceneName sai hoặc Scene chưa vào Build Profiles. | Kiểm catalog, Scene list và Player logs; không sửa bằng index mặc định. |
| Player xuất hiện ở gốc world thay vì checkpoint | Thiếu/trùng `checkpointId` hoặc dùng tọa độ lưu cũ. | Kiểm `SceneCheckpointContext.HasAnchor` và prefab anchor. |
| Player bị kẹt trong sàn sau restore | Anchor đặt sai hoặc CharacterController/Rigidbody chưa reset. | Kiểm Collider, mặt sàn, tắt motion trước dịch chuyển, bật input sau. |
| Item đã nhặt xuất hiện lại dù checkpoint đã lưu | `pickupId` đổi sau khi thiết kế prefab, hoặc `OnEnable` chạy trước khi load state. | Giữ ID cố định, state ready trước load Scene, so cặp sceneKey/pickupId. |
| Hai item cùng loại cùng biến mất dù chỉ nhặt một | Hai instance cùng `pickupId` trong một Scene. | Chạy Editor validation/chặn duplicate, không xóa cơ chế guard. |
| Cùng item cộng inventory hai lần | Hai Collider triggers/đường reward khác nhau bypass `TryCollect`. | Đưa mọi pickup qua state service, chỉ cộng khi khóa mới được chấp nhận. |
| Vật phẩm đã nhặt sau checkpoint vẫn biến mất khi chết | Reload chỉ Scene nhưng giữ runtime dictionary cũ. | Dùng `FromValidatedSnapshot(lastCommitted)` trước khi load. |
| Nhặt chìa khóa xong rồi quit lại vẫn giữ key dù chưa checkpoint | Có autosave ở `OnDisable`/`OnApplicationQuit` hoặc code tự ghi khi nhặt. | Xác định save policy, chỉ checkpoint commit theo yêu cầu bài. |
| Inventory bị trùng sau load | Tải inventory rồi lại cộng item từ `collected`, hoặc gọi grant khi ẩn pickup. | Restore inventory nguyên trạng; `OnEnable` chỉ ẩn, không grant. |
| Checkpoint báo Saved nhưng mở game mất dữ liệu | UI báo thành công trước khi file ghi/verify. | Chỉ báo Saved sau `TryCommit == true` và readback mới. |
| File save mới lỗi, bản cũ cũng mất | Ghi đè/xóa bản cũ trước khi commit mới xong. | Two-slot hoặc cơ chế transactional được platform hỗ trợ. |
| Sau khi đổi schema, toàn bộ save bị báo invalid | Không migrate `schemaVersion` hoặc đổi tên ID kỹ thuật. | Versioned migration có backup và regression test. |
| Android/WebGL không giữ save như desktop | Quota, sandbox, filesystem flush/OS lifecycle khác. | Test `persistentDataPath` trên Player và khởi động lại nhiều lần. |
| Save từ hai thiết bị ghi đè nhau | Chỉ dùng local sequence để giải quyết xung đột cloud. | Backend/cloud revision + account scope + conflict policy; không dùng local sequence như global version. |
| Bật New Game mất save cũ không có cảnh báo | Xóa slot ngay khi vào menu hoặc load fail. | Dialog xác nhận New Game, giữ recovery path cho lỗi đọc. |
| Item trong level mới có ID giống level cũ | Lưu mỗi `pickupId` mà thiếu `sceneKey`. | Khóa trạng thái bằng cặp sceneKey/pickupId. |
| Load Scene nhanh tạo hai service | Bootstrap/persistent prefab được Instantiate lại. | Một owner `GameProgress.Instance`, không tạo service trong gameplay scene. |
| Item tương tác trước khi checkpoint apply xong | Input/physics trigger hoạt động trong loading. | `CanInteract` guard, khóa điều khiển, áp state trong OnEnable. |
| Tải đúng Scene nhưng lỗi asset/serialization khi nâng bản | Prefab/Addressables catalog/Unity version thay đổi và không tương thích save. | Kiểm build/content version và migration, không chỉ parser JSON. |

### 15.1. Migrations: khi level thay đổi qua bản cập nhật

Những thay đổi sau cần kế hoạch rõ ràng:

- **Đổi tên file Scene**: giữ `sceneKey`, cập nhật mapping catalog; test bản save cũ.
- **Di chuyển checkpoint**: giữ `checkpointId`, di chuyển anchor đến vị trí mới an toàn; người chơi hồi sinh tại anchor mới.
- **Xóa checkpoint**: quyết định fallback migration từ `bridge_cp` sang anchor còn hợp lệ **cùng Scene** sau khi thiết kế/QA duyệt; không lấy ngẫu nhiên checkpoint đầu tiên.
- **Xóa/chuyển pickup giữa Scene**: nếu chỉ đổi transform, giữ ID cũ. Nếu chuyển vật phẩm sang Scene khác, phải migrate cặp (`sceneKey`, `pickupId`) hoặc định nghĩa lại loot semantics.
- **Thay đổi inventory schema**: tăng `schemaVersion`, migrate bản cũ sang mới trong một bản sao được kiểm và commit an toàn. Không sửa `schemaVersion` bằng chuỗi thay thế JSON thô.
- **Thêm DLC/Scene không còn trong build**: cần fallback/recovery hoặc hướng dẫn tải content; không im lặng bỏ dữ liệu đã lưu.

Từng migration phải được test trên **bản save thực tế đại diện cho phiên bản cũ**, ngoài các unit tests dữ liệu mẫu mới. Nếu game nhiều profile/save slots, thêm **profile ID và slot ID** do hệ thống sở hữu vào đường lưu; không để hai tài khoản dùng chung hai file `checkpoint_slot_*.json`.

## 16. Bài thực hành: từ rừng qua hang, chết rồi khôi phục

### 16.1. Cấu hình đề bài

Game `ForestRunner` có hai Scene đã nằm trong Build Profiles:

| Mã Scene | File Scene | Anchor | Pickup và phần thưởng |
| --- | --- | --- | --- |
| `forest_01` | `ForestNorth` | `entry`, `bridge_cp` | `gem_blue_01` → `gem_blue ×1`; `gate_key_01` → `gate_key ×1`. |
| `cave_02` | `CaveEntrance` | `entry`, `deep_cp` | `coin_entrance_01` → `coin ×5`; `gem_blue_01` → `gem_blue ×1`. |

**Lưu ý:** `gem_blue_01` xuất hiện ở **cả hai Scene**, nhưng mang **hai khóa riêng** nhờ sceneKey; nếu người chơi lấy cả hai thì inventory `gem_blue` tăng **2**, không phải 1.

Quy trình:

1. Chọn New Game và đi qua `forest_01/entry` để có checkpoint đầu nếu game đã nối trigger.
2. Nhặt `forest_01/gem_blue_01` rồi kích hoạt `bridge_cp`; xác nhận save đã commit.
3. Nhặt `forest_01/gate_key_01` nhưng **không** đi qua checkpoint mới.
4. Từ menu pause chọn **Reload Last Checkpoint**.
5. Sau khi khôi phục, nhặt lại chìa khóa, đi sang `cave_02` và nhặt `cave_02/coin_entrance_01`.
6. Chết trong hang **trước khi kích hoạt `deep_cp`**.
7. Đi lại vào hang, nhặt coin và `cave_02/gem_blue_01`, kích hoạt `deep_cp`.
8. Thoát game, khởi động lại và chọn **Continue**.

**Giả định:** người chơi không tiêu hao vật phẩm, không có hệ auto-save ngoài checkpoint và không có loot ngẫu nhiên. Mỗi bước là tiếp nối **một lượt chơi duy nhất**; khác với các ca test lỗi độc lập ở mục 14.

### 16.2. Nhiệm vụ người học

1. Lắp `SceneKeyCatalog`, `SceneCheckpointContext`, 2 anchors/Scene, `GameProgress` tại Bootstrap, 4 pickup instances có ID đúng.
2. Vẽ sơ đồ thay đổi **runtime progress vs last committed snapshot** tại từng bước.
3. Sau bước 4, ghi sceneKey/checkpointId, gem/key counts và vật phẩm visible.
4. Sau bước 6, xác định checkpoint nào được dùng, dù player đang ở hang.
5. Sau bước 8, tính inventory `gem_blue`, `gate_key`, `coin` và tình trạng pickup ở cả hai Scene.
6. Đổi `sceneKey` của pickup gem trong hang thành `forest_01` nhưng giữ ID cũ, thử giải thích vì sao pickup không còn hoạt động đúng.
7. Cố ý tạo hai instance cùng `forest_01/gate_key_01` và xác định vì sao duplicate ID là lỗi dữ liệu level.
8. Chạy `ProgressStateTests` và `CheckpointSaveStoreTests`; ghi test evidence. Kiểm tiếp P1–P16 trong PlayMode/Player.
9. Thử một file mới bị hỏng, giữ slot trước; giải thích checkpoint nào được load.
10. Đề xuất cách migrate nếu một bản game sau đổi `ForestNorth` thành `ForestNorthRevised` nhưng vẫn giữ `sceneKey=forest_01`.

### 16.3. Đáp án tự đối chiếu

| Bước/câu hỏi | Kết quả đúng |
| --- | --- |
| **Sau bước 2** | Snapshot = `forest_01/bridge_cp`, `gem_blue=1`, `gate_key=0`, `coin=0`. |
| **Sau bước 3** | Runtime có gem ×1 + key ×1; **snapshot vẫn chỉ có gem**. |
| **Sau bước 4** | Player về `forest_01/bridge_cp`; gem rừng **ẩn**, key rừng **hiện lại**; inventory gem ×1, key ×0. |
| **Sau bước 5** | Runtime: gem rừng ×1, key ×1, coin ×5; last committed vẫn `forest_01/bridge_cp`. |
| **Sau bước 6** | Về `forest_01/bridge_cp`; mất key và coin chưa commit. |
| **Sau bước 7** | Runtime và commit mới ở `cave_02/deep_cp`: gem ×2 (1 rừng + 1 hang), coin ×5, key ×0. |
| **Sau bước 8** | Continue vào `cave_02/deep_cp`, inventory **gem=2, coin=5, key=0**; gem/coin hang **ẩn**, key rừng **hiện lại** nếu quay về rừng. |
| Pickup gem hang bị gắn nhầm `forest_01` | `TryCollect` từ chối khi `ActiveSceneKey=cave_02`; kiểm ID và Scene Context, không tự ép cho nhặt. |
| Hai key pickups cùng khóa trong rừng | Chỉ một khóa có thể được ghi, item kia sẽ bị ẩn/không cấp quyền khi duplicate; phải sửa ID instance. |
| Đổi file `ForestNorth` thành `ForestNorthRevised` | Cập nhật Scene Catalog `forest_01 → ForestNorthRevised`, giữ save sceneKey và test Build Profiles. |
| Slot mới corrupt nhưng slot cũ còn hợp lệ | `TryLoad` trả commit hợp lệ cũ nhất còn lại, có thể mất tiến trình của lần commit mới. |

**Cách phát hiện lỗi inventory khi tải lại:** nếu sau bước 8 inventory có `gem=3`, có khả năng hệ đã **cộng lại item đã lưu khi `OnEnable` chạy** hoặc cộng hai lần qua trigger. `OnEnable` chỉ nên **ẩn** pickup thuộc `collected`; inventory được đọc từ `CheckpointSaveData.inventory`, không tính lại bằng cách cộng mỗi khi ẩn item.

## 17. Checklist nghiệm thu trước khi dùng trong GAME_UNITY

- **ID ổn định:** sceneKey không dùng build index; checkpointId duy nhất trong Scene; pickupId duy nhất theo Scene; itemId tách khỏi pickup instance.
- **Save có version:** `schemaVersion`, validator giới hạn dữ liệu, migration được thiết kế cho bản cũ.
- **State không phụ thuộc Scene objects:** DTO/lists chỉ chứa string/int và dữ liệu có thể serialize; không lưu GameObject, Transform hoặc InstanceID.
- **Nhặt item idempotent:** `TryCollect` kiểm cặp sceneKey/pickupId, chỉ cộng inventory khi pickup mới và thành công.
- **Checkpoint rõ policy:** chỉ commit khi đã đạt mốc; death/restart loại bỏ tiến trình sau mốc chưa lưu.
- **Ghi đáng tin:** dùng bản lưu dự phòng, kiểm sau ghi, báo FAIL nếu storage không nhận; không coi checksum là anti-cheat.
- **Tải đúng Scene:** catalog resolve sceneKey, Scene build list hợp lệ, anchor tồn tại duy nhất; thất bại không dịch chuyển tùy ý.
- **Restore đúng thứ tự:** state ready trước khi load Scene; pickup ẩn ở OnEnable; input khóa cho đến khi player được đặt tại anchor.
- **Một owner:** GameProgress chỉ có một instance xuyên Scene, không lưu trong OnDisable của các pickup.
- **UI đúng trạng thái:** Continue chỉ khi có save hợp lệ, New Game có xác nhận xóa, Save Complete chỉ sau disk commit.
- **Nhiều Scene:** đã nhặt ở Scene trước vẫn được lưu theo cặp sceneKey/pickupId; không va chạm khi hai Scene dùng cùng pickupId.
- **Có kiểm thử:** NUnit state/JSON/backup, PlayMode Scene/Collider/anchor, Player persistence trên nền tảng đích.
- **Có đường mở rộng:** versioned migration, cloud conflict/profile slots, Addressables/procedural spawn, inventory transaction khác được xử lý có thiết kế.

## Ghi nhớ

**Checkpoint đáng tin phải lưu một bản trạng thái đã commit, không chỉ lưu tọa độ nhân vật.** Trong Unity, hãy dùng **`sceneKey` ổn định** để tải đúng Scene, **`checkpointId`** để tìm anchor hồi sinh và cặp **`(sceneKey, pickupId)`** để nhớ đúng vật phẩm nào đã nhặt. Dùng **`ProgressState` trong RAM** cho thay đổi tức thời, chỉ ghi **`CheckpointSaveData`** khi checkpoint hợp lệ; khi chết hoặc Continue, **khôi phục state đã lưu trước khi Scene nhận input và pickup triggers**. Chống nhặt trùng ở cả world state lẫn inventory, lưu dự phòng có kiểm tra, kiểm lỗi/scene migration và thử trên Player thật. Kết quả đúng là: **vật phẩm đã commit không xuất hiện lại; vật phẩm nhặt sau checkpoint chưa commit xuất hiện lại; inventory và vị trí hồi sinh luôn nhất quán với cùng một snapshot**.
