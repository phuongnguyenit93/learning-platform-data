# Serialize dữ liệu riêng thay vì phụ thuộc trực tiếp vào scene runtime trong Unity

Một nhân vật đang đứng tại `(12, 0, -4)`, còn `Gate_A` đã mở và người chơi có 45 HP. Nếu game lưu trực tiếp tham chiếu đến `Transform`, `GameObject` hoặc toàn bộ `MonoBehaviour` của nhân vật, dữ liệu đó gắn với **phiên chạy và Scene hiện tại**: khi thoát game, tải lại Scene hoặc thay phiên bản nội dung, các đối tượng runtime cũ không còn là nguồn đáng tin cậy. Cách bền vững hơn là **chụp phần trạng thái cần lưu vào một mô hình dữ liệu riêng**, ghi mô hình đó xuống bộ nhớ lâu dài, rồi **ánh xạ dữ liệu trở lại các đối tượng mới** khi khôi phục.

Bài thuộc chương **Lưu tiến trình** của module **GAME_UNITY**: phát triển và phát hành trò chơi với Scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm tra trên thiết bị đích. Trọng tâm là **ranh giới giữa runtime và save data**; ví dụ dùng `JsonUtility`, một save slot và các đối tượng màn chơi có ID ổn định. Chưa thiết kế cloud sync, chống gian lận hoặc hệ save đa người chơi hoàn chỉnh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đối tượng runtime**, **trạng thái gameplay** và **dữ liệu cần lưu lâu dài**.
2. Tạo các lớp DTO (Data Transfer Object) `[Serializable]` chỉ chứa giá trị cần lưu, không chứa `Transform`, `GameObject` hay liên kết Scene.
3. Dùng **level ID** và **object ID ổn định** để tìm đúng đối tượng khi khôi phục; tránh `GetInstanceID()` hoặc tên GameObject dễ đổi.
4. Nắm giới hạn của `JsonUtility` với field, dictionary, polymorphism và phiên bản schema.
5. Viết luồng **Capture → Validate → Serialize → Write** và **Read → Validate/Migrate → Load Scene → Apply**.
6. Hiểu nguyên tắc ghi tệp tạm, bản sao dự phòng, đường dẫn `Application.persistentDataPath` và những giới hạn theo nền tảng.
7. Kiểm thử dữ liệu round-trip, ID trùng, save lỗi và việc khôi phục đúng Scene mà không phát lại hiệu ứng gameplay ngoài ý muốn.

## 2. Vì sao không lưu nguyên Scene runtime?

Trong Scene, một `MonoBehaviour` có thể giữ hàng chục dữ liệu khác nhau: tham chiếu camera, Animator, Collider, AudioSource, prefab, các coroutine đang chạy, trạng thái UI, cache tài nguyên, vị trí và HP. **Chỉ một phần nhỏ trong đó là tiến trình người chơi.**

| Thành phần đang có trong runtime | Có nên lưu lâu dài? | Cách xử lý |
| --- | --- | --- |
| Vị trí respawn hợp lệ của Player | **Có**, nếu thiết kế cần | Lưu các tọa độ số hoặc ID checkpoint. |
| HP và các nâng cấp đã sở hữu | **Có** | Lưu số/ID nâng cấp; kiểm tra giới hạn khi load. |
| Công tắc/cửa đã kích hoạt | **Có** | Lưu cặp `stableObjectId` + trạng thái. |
| Inventory | **Có** | Lưu `itemId` và số lượng, không lưu prefab của item. |
| `Transform`/`GameObject` runtime | **Không** | Khi load, Scene tạo object mới; ánh xạ dữ liệu vào object đó. |
| `Rigidbody.velocity` | Tùy game | Với checkpoint thường reset về 0; mô phỏng liên tục có thể cần lưu vận tốc. |
| `Animator`, `AudioSource`, coroutine | Thường **không** | Khôi phục trạng thái gameplay rồi để hệ thống hiển thị/phát âm tái dựng. |
| `UnityEngine.Object`, `GetInstanceID()` | **Không dùng làm ID lâu dài** | ID runtime không ổn định qua lần chơi/Scene load. |
| Cache Addressables/asset handle | **Không** | Tạo lại quyền sở hữu tài nguyên khi Scene chạy, không serialize handle. |

**Nguyên tắc:** Save data là **hợp đồng nghiệp vụ nhỏ, có version**. Scene và prefab là cách triển khai hiện tại của hợp đồng đó. Khi thiết kế level thay đổi, dữ liệu lưu nên còn đủ ý nghĩa để ánh xạ hoặc migration, thay vì phụ thuộc cấu trúc Hierarchy cũ.

### 2.1. Hai vòng đời khác nhau

~~~text
                    RUNTIME / SCENE
Scene loaded
  ├── Player MonoBehaviour
  ├── Gate_A GameObject + Components
  ├── Gate_B GameObject + Components
  └── Camera / Physics / Audio / UI / Asset caches
                   |
                   | Capture chỉ dữ liệu cần thiết
                   v
                     SAVE DTO
             schemaVersion = 1
             levelId = "forest-01"
             player = { x, y, z, hp }
             switches = [{ id, isOpen }, ...]
                   |
                   | JsonUtility + lưu bền vững
                   v
                slot-0.json

              (thoát rồi mở lại game)
                   |
                   v
             Read + Validate
                   |
             Load Scene từ levelId
                   |
        Resolve các ID trong Scene mới
                   |
             Apply trạng thái
                   v
         RUNTIME / SCENE MỚI
~~~

`Capture` không nên cần `DontDestroyOnLoad` cho mọi GameObject. Thay vào đó, chỉ service điều phối việc lưu/khôi phục (nếu cần) có vòng đời xuyên Scene; dữ liệu chỉ chứa giá trị độc lập với instance.

## 3. Hợp đồng ID: điểm nối từ save file sang Scene

Nếu save chứa `{"id":"Gate_A","isOpen":true}`, game phải xác định **Gate_A là đối tượng nào** trong Scene mới. Có ba loại định danh khác nhau:

| Định danh | Ví dụ | Yêu cầu ổn định |
| --- | --- | --- |
| **Level ID** | `forest-01` | Không đổi chỉ vì đổi tên Scene file hoặc cách đóng gói. |
| **Object ID trong level** | `gate-west-entrance` | Duy nhất trong phạm vi level; không đổi khi sắp xếp Hierarchy. |
| **Item/Prefab ID của nội dung** | `item-health-potion`, `enemy-guard` | Được quản lý trong catalog dữ liệu, không phụ thuộc `GameObject.name`. |

**Không dùng `GetInstanceID()`:** ID này phục vụ định danh đối tượng ở runtime và không bảo đảm sống sót qua phiên chạy khác. Tương tự, dùng `transform.GetSiblingIndex()`, `Hierarchy path` hoặc tên `Enemy(Clone)` làm ID dễ hỏng khi biên tập Scene.

Với object tĩnh được đặt sẵn trong Scene, hãy gán một **stable ID** qua Inspector hoặc Editor tool. Khi nhân đôi một prefab có cùng ID, công cụ kiểm kê phải phát hiện **ID trùng** và buộc cấp ID mới cho instance tĩnh. Với object được spawn động mà cần tồn tại qua save/load, dữ liệu thường phải chứa cả **prefab/catalog ID** và **persistent instance ID**, rồi tạo lại instance trước khi áp state.

### 3.1. Level ID không bắt buộc trùng tên Scene

`levelId = "forest-01"` là khóa dữ liệu. `SceneManager.LoadSceneAsync("Forest_Arena")` lại nhận tên/định danh Scene theo cách dự án build Scene. Hãy duy trì một **bảng ánh xạ levelId → scene asset/name/address** được kiểm soát và kiểm tra khi chuyển version. Không ghi trực tiếp tên Scene từ người dùng vào API load nếu chưa kiểm tra nó tồn tại trong danh mục được hỗ trợ.

## 4. Tạo DTO riêng với `JsonUtility`

Ví dụ save phiên bản 1 gồm vị trí/HP của Player và trạng thái các công tắc. Các lớp được đặt trong **`SaveGameData.cs`**, không cần kế thừa `MonoBehaviour` và không chứa tham chiếu đối tượng Unity:

~~~csharp
using System;
using System.Collections.Generic;

[Serializable]
public sealed class SaveGameData
{
    public int schemaVersion = 1;
    public string levelId = "";
    public PlayerSaveData player = new PlayerSaveData();
    public List<SwitchSaveData> switches =
        new List<SwitchSaveData>();
}

[Serializable]
public sealed class PlayerSaveData
{
    public float x;
    public float y;
    public float z;
    public int health;
}

[Serializable]
public sealed class SwitchSaveData
{
    public string persistentId;
    public bool isOpen;
}
~~~

Ví dụ JSON minh họa:

~~~json
{
  "schemaVersion": 1,
  "levelId": "forest-01",
  "player": { "x": 12.0, "y": 0.0, "z": -4.0, "health": 45 },
  "switches": [
    { "persistentId": "gate-west-entrance", "isOpen": true },
    { "persistentId": "gate-east-cave", "isOpen": false }
  ]
}
~~~

**Tại sao không lưu Player prefab?** Save chỉ yêu cầu biết **người chơi đang ở đâu và HP bao nhiêu**. Khi khôi phục, chính Scene/runtime sẽ tìm prefab/Player hiện tại, gắn camera, Animator, AudioSource và các quan hệ vật lý thích hợp.

### 4.1. Những giới hạn cần biết của `JsonUtility`

- Unity serializes **fields** công khai hoặc được đánh dấu phù hợp theo quy tắc Unity serialization; **C# property thông thường không tự được ghi** như field.
- `JsonUtility` không hỗ trợ trực tiếp mọi kiểu .NET. Đặc biệt, **`Dictionary<TKey,TValue>` không được lưu như bạn có thể kỳ vọng**; đổi sang danh sách cặp khóa–giá trị hoặc chọn serializer khác có quy tắc rõ.
- Với danh sách/array ở **root JSON**, nên dùng lớp wrapper `SaveGameData` thay vì serialize một `List<T>` thuần làm root.
- Polymorphism, tham chiếu vòng và các kiểu dữ liệu phức tạp cần thiết kế chuyên biệt; **không** suy ra serializer sẽ giữ mọi kiểu runtime chỉ vì có `[Serializable]`.
- Tham chiếu `UnityEngine.Object` có ý nghĩa trong serialization phục vụ Editor/asset, **không phải hợp đồng save độc lập giữa các phiên chơi**.
- Field thiếu/thừa sau thay đổi schema có thể gây default/giá trị thiếu. **Luôn kiểm tra version và validate sau khi đọc**; đừng coi parse JSON thành công là save hợp lệ.

Tương tự, `JsonUtility.ToJson` không tự quyết định lúc nào nên save, tránh đụng độ ghi file, bảo đảm tính toàn vẹn khi mất điện hay đồng bộ cloud. Đó là trách nhiệm của tầng lưu trữ và coordinator.

## 5. Validate dữ liệu trước khi ghi và sau khi đọc

Dữ liệu từ ổ đĩa có thể bị cắt dở, quá cũ, sửa tay hoặc trỏ tới ID không còn hợp lệ. Tách kiểm tra schema/tham số thành hàm thuần trong **`SaveGameValidator.cs`**:

~~~csharp
using System;
using System.Collections.Generic;

public static class SaveGameValidator
{
    public const int SupportedVersion = 1;

    public static bool TryValidate(
        SaveGameData data, out string error)
    {
        if (data == null || data.player == null ||
            data.switches == null)
        {
            error = "Thiếu dữ liệu bắt buộc.";
            return false;
        }

        if (data.schemaVersion != SupportedVersion)
        {
            error = "Phiên bản save chưa được hỗ trợ: " +
                data.schemaVersion;
            return false;
        }

        if (string.IsNullOrWhiteSpace(data.levelId))
        {
            error = "Thiếu levelId.";
            return false;
        }

        if (!IsFinite(data.player.x) ||
            !IsFinite(data.player.y) ||
            !IsFinite(data.player.z) ||
            data.player.health < 0)
        {
            error = "Vị trí/HP không hợp lệ.";
            return false;
        }

        var ids = new HashSet<string>(StringComparer.Ordinal);
        foreach (SwitchSaveData item in data.switches)
        {
            if (item == null ||
                string.IsNullOrWhiteSpace(item.persistentId))
            {
                error = "Có switch thiếu persistentId.";
                return false;
            }

            if (!ids.Add(item.persistentId))
            {
                error = "ID bị trùng trong save: " +
                    item.persistentId;
                return false;
            }
        }

        error = null;
        return true;
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value) &&
               !float.IsInfinity(value);
    }
}
~~~

**Giới hạn có chủ đích:** Validator trên kiểm tra **cấu trúc và một số miền giá trị cơ bản**, chưa xác thực tọa độ có nằm trong NavMesh/đất an toàn, HP có vượt maxHP của nhân vật, hoặc levelId có nằm trong catalog. Những kiểm tra đó cần dữ liệu gameplay của **phiên bản game đang load**. Nếu thiếu vật thể vì Scene đã thay đổi, hãy có chính sách fallback hoặc migration thay vì tạo object ngẫu nhiên theo ID cũ.

## 6. Chụp và áp trạng thái ở ranh giới MonoBehaviour

DTO thuần không biết Scene. Ta tạo **adapter** đọc trạng thái gameplay từ component hiện tại, trả về DTO, rồi áp DTO đã kiểm tra lên component **mới** sau khi Scene sẵn sàng.

### 6.1. Player runtime adapter

Ví dụ đơn giản **`DemoPlayerProgress.cs`** dành cho nhân vật dùng Transform hoặc CharacterController. Component này giữ HP phục vụ demo; game thật phải nối vào **hệ Health đang là nguồn sự thật**, không thêm một biến HP song song chỉ để save.

~~~csharp
using System;
using UnityEngine;

public sealed class DemoPlayerProgress : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;
    [SerializeField] private int currentHealth = 100;

    public event Action<int> HealthChanged;

    public PlayerSaveData Capture()
    {
        Vector3 p = transform.position;
        return new PlayerSaveData
        {
            x = p.x,
            y = p.y,
            z = p.z,
            health = currentHealth
        };
    }

    public void Apply(PlayerSaveData saved)
    {
        if (saved == null)
            throw new ArgumentNullException(nameof(saved));

        // CharacterController có thể tác động đến việc
        // thay vị trí bằng Transform trong cùng một frame.
        CharacterController cc = GetComponent<CharacterController>();
        bool wasEnabled = cc != null && cc.enabled;
        if (wasEnabled) cc.enabled = false;

        transform.position = new Vector3(
            saved.x, saved.y, saved.z);

        if (wasEnabled) cc.enabled = true;

        currentHealth = Mathf.Clamp(saved.health, 0, maxHealth);
        HealthChanged?.Invoke(currentHealth);
    }
}
~~~

**Không dùng nguyên cách đặt `Transform.position` này cho mọi nhân vật vật lý.** Nếu player di chuyển bằng `Rigidbody`/`Rigidbody2D`, controller network hoặc hệ motor khác, phải phối hợp đúng API, thời điểm cập nhật vật lý, vận tốc, collision và camera. Với checkpoint, thường đặt nhân vật vào **điểm an toàn đã kiểm chứng** và reset vận tốc; không khôi phục bừa một vị trí làm player lọt xuống nền.

### 6.2. Công tắc/cửa có ID ổn định

Ví dụ **`DemoWorldSwitch.cs`** đặt trên các GameObject của Scene:

~~~csharp
using UnityEngine;

public sealed class DemoWorldSwitch : MonoBehaviour
{
    [SerializeField] private string persistentId;
    [SerializeField] private bool initiallyOpen;
    [SerializeField] private GameObject closedVisual;
    [SerializeField] private GameObject openVisual;

    private bool isOpen;

    public string PersistentId => persistentId;
    public bool IsOpen => isOpen;

    private void Awake()
    {
        Apply(initiallyOpen);
    }

    public void RestoreDefault()
    {
        Apply(initiallyOpen);
    }

    public void Apply(bool shouldBeOpen)
    {
        // Áp state tuyệt đối; không phát lại reward/âm mở cửa.
        isOpen = shouldBeOpen;
        if (closedVisual != null)
            closedVisual.SetActive(!isOpen);
        if (openVisual != null)
            openVisual.SetActive(isOpen);
    }
}
~~~

**Vì sao dùng `Apply(bool)` thay vì gọi `OpenGate()` nhiều lần?** Khi load một công tắc đã mở, ta muốn **cửa ở trạng thái mở**, không muốn phát lại cutscene, trao thưởng nhiệm vụ lần hai hoặc gọi side effect không idempotent. Trong game thật, trạng thái collider/AI/navigation của cửa cũng phải được cập nhật cùng biểu hiện hình ảnh, nhưng không được tạo lại hậu quả “người chơi vừa bấm công tắc” một cách vô điều kiện.

### 6.3. Coordinator của Scene

Ví dụ **`DemoSaveCoordinator.cs`** chỉ xử lý **Scene đang được load**. Nó có danh sách object xác định qua Inspector, không tìm toàn bộ runtime rồi cố serialize mọi MonoBehaviour.

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class DemoSaveCoordinator : MonoBehaviour
{
    [SerializeField] private string levelId = "forest-01";
    [SerializeField] private DemoPlayerProgress player;
    [SerializeField] private DemoWorldSwitch[] switches;

    public void SaveNow()
    {
        if (!TryBuildIndex(out var index, out string error) ||
            player == null)
        {
            Debug.LogError(
                "Không thể chụp Scene: " + error, this);
            return;
        }

        var data = new SaveGameData
        {
            schemaVersion = SaveGameValidator.SupportedVersion,
            levelId = levelId,
            player = player.Capture()
        };

        foreach (var entry in index)
        {
            data.switches.Add(new SwitchSaveData
            {
                persistentId = entry.Key,
                isOpen = entry.Value.IsOpen
            });
        }

        if (!SaveGameStore.TrySave(data, out error))
        {
            Debug.LogError("Save lỗi: " + error, this);
            return;
        }

        Debug.Log("Đã ghi save hợp lệ.", this);
    }

    public void LoadIntoCurrentScene()
    {
        if (!SaveGameStore.TryLoad(
                out SaveGameData data, out string error))
        {
            Debug.LogWarning("Không tải được save: " + error, this);
            return;
        }

        if (data.levelId != levelId)
        {
            Debug.LogWarning(
                "Save thuộc level khác, chưa được apply.", this);
            return;
        }

        if (!TryBuildIndex(out var index, out error) ||
            player == null)
        {
            Debug.LogError(
                "Scene thiếu adapter: " + error, this);
            return;
        }

        // Object mới trong Scene dùng default nếu ID chưa có save.
        foreach (var entry in index)
            entry.Value.RestoreDefault();

        foreach (SwitchSaveData item in data.switches)
        {
            if (index.TryGetValue(
                    item.persistentId, out DemoWorldSwitch runtime))
            {
                runtime.Apply(item.isOpen);
            }
            else
            {
                Debug.LogWarning(
                    "ID trong save không còn trong Scene: " +
                    item.persistentId, this);
            }
        }

        player.Apply(data.player);
        Debug.Log("Đã áp save lên Scene hiện tại.", this);
    }

    private bool TryBuildIndex(
        out Dictionary<string, DemoWorldSwitch> index,
        out string error)
    {
        index = new Dictionary<string, DemoWorldSwitch>(
            StringComparer.Ordinal);

        if (switches == null)
        {
            error = "Chưa gán danh sách switch.";
            return false;
        }

        foreach (DemoWorldSwitch item in switches)
        {
            if (item == null ||
                string.IsNullOrWhiteSpace(item.PersistentId))
            {
                error = "Có switch thiếu component/ID.";
                return false;
            }

            if (!index.TryAdd(item.PersistentId, item))
            {
                error = "ID trùng trong Scene: " +
                    item.PersistentId;
                return false;
            }
        }

        error = null;
        return true;
    }
}
~~~

**Lưu ý về tương thích C#:** `Dictionary.TryAdd` có sẵn trong các runtime hiện đại nhưng có thể không được hỗ trợ trong cấu hình Unity/.NET cũ. Khi cần, thay bằng `ContainsKey` rồi `Add`; **ý nghĩa kiểm soát ID trùng không thay đổi**.

Quy ước của ví dụ:

- `SaveNow` chụp **dữ liệu giá trị** tại đúng thời điểm gameplay cho phép lưu; không ghi trực tiếp component.
- `LoadIntoCurrentScene` chỉ hoạt động khi **Scene đúng levelId đã load xong** và các adapter đã sẵn sàng. Nó **không** tự load Scene.
- Kiểm tra ID trùng trước khi áp state. ID trong save không còn tồn tại được ghi cảnh báo và bỏ qua theo chính sách ví dụ; với nội dung bắt buộc có thể phải xem đó là lỗi version/migration.
- Switch mới chưa có trong save được đưa về **default do Scene định nghĩa**. Đối với logic quest phức tạp, phải xác định rõ default có hợp lệ khi load một slot cũ hay cần migration.
- Phần tử `switches` trong Inspector phải được gán **đầy đủ**, nếu bỏ sót một cửa thì dữ liệu của cửa đó không được chụp. Production nên có Editor validation báo thiếu/trùng ID trước build.

## 7. Lưu xuống đĩa: tách serializer và backend lưu trữ

Với local save đơn giản, Unity cung cấp `Application.persistentDataPath` làm vị trí lưu dữ liệu ứng dụng theo nền tảng. Nó không có nghĩa cùng một đường dẫn trên Windows/Android/iOS, và không nên ghi file save vào `Assets/` hoặc `Application.dataPath` để dùng trong Player.

Ví dụ **`SaveGameStore.cs`** lưu một slot JSON trên những nền tảng có filesystem và hỗ trợ các thao tác file bên dưới:

~~~csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

public static class SaveGameStore
{
    private const string FileName = "slot-0.json";

    private static string SavePath => Path.Combine(
        Application.persistentDataPath, FileName);

    public static bool TrySave(
        SaveGameData data, out string error)
    {
        if (!SaveGameValidator.TryValidate(data, out error))
            return false;

        try
        {
            string dir = Application.persistentDataPath;
            if (string.IsNullOrWhiteSpace(dir))
                throw new IOException("Không có persistentDataPath.");

            Directory.CreateDirectory(dir);

            string path = SavePath;
            string temp = path + ".tmp";
            string backup = path + ".bak";

            string json = JsonUtility.ToJson(data, true);
            File.WriteAllText(
                temp, json, new UTF8Encoding(false));

            if (File.Exists(path))
            {
                // Chỉ dùng nếu nền tảng hỗ trợ thay thế tệp.
                File.Replace(temp, path, backup);
            }
            else
            {
                File.Move(temp, path);
            }

            error = null;
            return true;
        }
        catch (Exception ex)
        {
            error = ex.GetType().Name + ": " + ex.Message;
            return false;
        }
    }

    public static bool TryLoad(
        out SaveGameData data, out string error)
    {
        data = null;

        try
        {
            if (!File.Exists(SavePath))
            {
                error = "Chưa có save slot.";
                return false;
            }

            string json = File.ReadAllText(
                SavePath, Encoding.UTF8);
            SaveGameData candidate =
                JsonUtility.FromJson<SaveGameData>(json);

            if (!SaveGameValidator.TryValidate(
                    candidate, out error))
            {
                return false;
            }

            data = candidate;
            error = null;
            return true;
        }
        catch (Exception ex)
        {
            error = ex.GetType().Name + ": " + ex.Message;
            return false;
        }
    }
}
~~~

### 7.1. Điều gì được bảo đảm và điều gì chưa?

- **File tạm** giúp tránh ghi đè trực tiếp nội dung save chính trong lúc serialize/write.
- Với một save chính đã tồn tại, `File.Replace(temp, path, backup)` có thể thay nội dung tệp đích và giữ bản cũ làm `.bak`, **trên nền tảng/filesystem có hỗ trợ**. Nếu nền tảng báo không hỗ trợ, ví dụ trả lỗi để game xử lý; **không** tự xóa save chính rồi move file tạm như một “fallback an toàn”.
- Với lần save đầu tiên, `File.Move(temp, path)` được dùng vì chưa có tệp chính để replace; tính bền vững khi thiết bị mất điện còn phụ thuộc filesystem và cơ chế ghi đệm.
- Ví dụ **chưa triển khai khôi phục tự động từ `.bak`**. Khi tệp chính hỏng, production nên kiểm tra backup bằng cùng validator, hiển thị rõ tình trạng khôi phục và cho phép quyết định có kiểm soát.
- Đây là **save local một slot**, chưa có locks, nhiều luồng ghi, file checksum, encryption, cloud conflict resolution hoặc UI chọn slot. `JsonUtility` và thao tác file không tự chống chỉnh sửa save.
- `File.Replace`, `Application.persistentDataPath` và khả năng filesystem **khác nhau theo nền tảng**. Trên WebGL, console, tvOS hoặc sandbox đặc biệt, phải dùng backend lưu trữ thích hợp và kiểm chứng SDK; không giả định đoạn file IO desktop chạy y nguyên.

Một API production hợp lý là tách interface như `ISaveStorage` khỏi `SaveGameData`: cùng một DTO có thể dùng backend filesystem, sandbox API hoặc cloud, trong khi Scene/Player không biết dữ liệu được lưu ở đâu.

### 7.2. Khi nào nên lưu, và trên thread nào?

Đối với ví dụ ít dữ liệu, việc ghi đồng bộ ở checkpoint/loading screen giúp minh họa rõ. Với save lớn, ghi file đồng bộ có thể làm **khựng main thread**. Hướng phát triển:

1. Chụp snapshot từ `MonoBehaviour`/GameObject trên **main thread** ở thời điểm trạng thái nhất quán.
2. Validate và serialize snapshot độc lập runtime; chỉ chuyển **chuỗi/byte bất biến** cho tác vụ ghi nền khi backend cho phép.
3. Không gọi `Transform`, `JsonUtility` hoặc các Unity API thiếu hỗ trợ đa luồng từ worker thread theo suy đoán. Nếu cần serialize ngoài main thread, phải kiểm tra contract/API phiên bản đang dùng.
4. Serialize/ghi xong mới báo **Save Complete**; đừng hiện thông báo thành công ngay khi mới bắt đầu coroutine/task.
5. Không cho hai lần save cùng slot chạy song song nếu chưa có hàng đợi/khóa; một file tạm dùng chung có thể bị ghi đè lẫn nhau.
6. Xử lý app suspend/quit: không giả định mọi event `OnApplicationQuit` luôn có đủ thời gian để hoàn tất một tác vụ async.

## 8. Load đúng thứ tự: dữ liệu không tự tạo Scene

Sai thứ tự thường gặp là đọc JSON ở menu rồi lập tức áp `Transform.position` lên **Player của menu hoặc Scene cũ**. Khi chuyển Scene, GameObject mới được tạo và trạng thái vừa áp bị mất.

Luồng khôi phục đề xuất:

~~~text
1. Chọn slot -> Read + Validate -> biết schemaVersion, levelId
2. Nếu version cũ -> migrate dữ liệu trước khi áp
3. Resolve levelId -> tên/address Scene được hỗ trợ
4. Tạm khóa input hoặc hiển thị loading screen
5. Load Scene bằng SceneManager/Addressables theo kiến trúc dự án
6. Đợi gameplay services, Player và world objects sẵn sàng
7. Lập chỉ mục stable IDs, kiểm tra trùng/thiếu
8. Apply trạng thái thế giới, inventory, player
9. Refresh HUD/quest/audio/camera, ổn định physics/AI
10. Cho phép input và tiếp tục chơi
~~~

**Không coi `SceneManager.LoadSceneAsync` tự thực hiện các bước 6–10.** Nó chỉ giúp nạp Scene theo quy tắc Unity; game phải điều phối việc dựng lại trạng thái. Với các đối tượng khởi tạo trong `Start`, cần tránh để `Start` **ghi đè lên save vừa apply**. Có thể xây một lifecycle rõ như `InitializeDefault → RestoreFromSave → EnterGameplay`; các hệ nhận state sau khi ready.

### 8.1. GameObject sống qua Scene cần cẩn thận

Một SaveManager được `DontDestroyOnLoad` có thể giữ DTO hoặc tên slot trong khi Scene chuyển. Nhưng **không giữ reference cũ tới Player/WorldSwitch** sau khi Scene đã unload rồi áp tiếp. Hãy giải quyết lại các adapter ở Scene mới.

Với checkpoint, nhiều game chỉ cần lưu **checkpointId** và trạng thái world: điểm respawn thực tế nên lấy từ một registry trong level mới, thay vì khôi phục tọa độ `x/y/z` có thể rơi vào vật cản sau khi level được chỉnh sửa.

### 8.2. Khôi phục phải nhất quán và idempotent

Nếu mở cửa làm thay đổi Collider, NavMesh obstacle, quest state và animation, `Apply(isOpen=true)` phải đưa **tất cả hệ liên quan** về trạng thái mong muốn, nhưng không phát lại âm “mở cửa lần đầu”, trao phần thưởng hay kích hoạt cutscene.

Với state có nhiều phụ thuộc (ví dụ quest mở cửa sau khi boss chết), xác định **nguồn sự thật**: có thể chỉ lưu `bossDefeated=true` rồi suy ra cửa mở; nếu lưu cả hai, validator/migration phải giải quyết tổ hợp mâu thuẫn. Đừng serialize đồng thời nhiều bản sao của cùng một dữ kiện rồi để các hệ tự ghi đè lẫn nhau khi load.

## 9. Thiết kế schema version và tương thích nội dung

Save file được tạo ngày hôm nay có thể phải đọc sau khi phát hành bản cập nhật đổi tên Scene, xóa item hoặc thay hệ quest. Vì vậy có `schemaVersion` và stable IDs ngay từ đầu.

| Thay đổi dự án | Rủi ro | Chính sách hợp lý |
| --- | --- | --- |
| Thêm một field optional | Save cũ không có giá trị mới. | Khai báo default rõ và migration nếu cần. |
| Đổi tên field JSON | Save cũ không điền field mới. | Hàm migration từ schema cũ sang mới, có test. |
| Đổi tên Scene/asset | Level ID/Item ID không còn resolve được. | Bảng alias hoặc mapping ID → nội dung phiên bản mới. |
| Xóa một cửa cũ | Save vẫn có persistentId của cửa đó. | Bỏ qua có log, chuyển trạng thái sang object khác hoặc reject tùy quan trọng. |
| Đổi HP tối đa từ 100 thành 80 | HP cũ có thể vượt giới hạn mới. | Clamp theo hệ Health hiện tại, tránh giữ số vô lý. |
| Thay luật nhiệm vụ | Hai flag cũ thành một trạng thái mới. | Migration có chủ đích, không khôi phục bằng side effects ngẫu nhiên. |

**Ví dụ chỉ hỗ trợ version 1.** Khi nhận version khác, `SaveGameValidator` báo không hỗ trợ; **không tự dùng số liệu không hiểu để ghi đè tiến trình**. Production nên có sơ đồ `v1 → v2 → v3`, test từng bước và giữ backup trước khi nâng schema.

Đối với inventory, một snapshot có thể chứa:

~~~json
{
  "items": [
    { "itemId": "item-health-potion", "quantity": 3 },
    { "itemId": "item-iron-key", "quantity": 1 }
  ]
}
~~~

Đây là **minh họa mở rộng của dữ liệu inventory**, không phải field đã cài trong DTO v1 ở mục 4. Khi bổ sung thật, cần tăng schema version/migration theo chính sách, kiểm tra `itemId` qua catalog và số lượng hợp lệ, không lưu `InventoryItemPrefab` hoặc `Sprite` trực tiếp.

## 10. Kiểm thử EditMode cho DTO và round-trip

Tạo `SaveGameValidatorTests.cs` trong Unity Test Framework/EditMode assembly (có tham chiếu mã DTO/validator):

~~~csharp
using NUnit.Framework;
using UnityEngine;

public sealed class SaveGameValidatorTests
{
    private static SaveGameData ValidExample()
    {
        var data = new SaveGameData
        {
            schemaVersion = 1,
            levelId = "forest-01",
            player = new PlayerSaveData
            {
                x = 12f,
                y = 0f,
                z = -4f,
                health = 45
            }
        };

        data.switches.Add(new SwitchSaveData
        {
            persistentId = "gate-west-entrance",
            isOpen = true
        });

        return data;
    }

    [Test]
    public void JsonRoundTrip_PreservesGameplayValues()
    {
        SaveGameData before = ValidExample();

        string json = JsonUtility.ToJson(before);
        SaveGameData after =
            JsonUtility.FromJson<SaveGameData>(json);

        Assert.IsTrue(
            SaveGameValidator.TryValidate(after, out _));
        Assert.AreEqual("forest-01", after.levelId);
        Assert.AreEqual(45, after.player.health);
        Assert.AreEqual(12f, after.player.x);
        Assert.AreEqual(-4f, after.player.z);
        Assert.AreEqual("gate-west-entrance",
            after.switches[0].persistentId);
        Assert.IsTrue(after.switches[0].isOpen);
    }

    [Test]
    public void DuplicatePersistentId_IsRejected()
    {
        SaveGameData data = ValidExample();
        data.switches.Add(new SwitchSaveData
        {
            persistentId = "gate-west-entrance",
            isOpen = false
        });

        Assert.IsFalse(
            SaveGameValidator.TryValidate(data, out _));
    }

    [Test]
    public void WrongVersionAndNonFinitePosition_AreRejected()
    {
        SaveGameData data = ValidExample();
        data.schemaVersion = 2;
        Assert.IsFalse(
            SaveGameValidator.TryValidate(data, out _));

        data.schemaVersion = 1;
        data.player.x = float.NaN;
        Assert.IsFalse(
            SaveGameValidator.TryValidate(data, out _));
    }

    [Test]
    public void MissingRequiredData_IsRejected()
    {
        SaveGameData data = ValidExample();
        data.player = null;

        Assert.IsFalse(
            SaveGameValidator.TryValidate(data, out _));
    }
}
~~~

Các test này xác minh **hợp đồng và round-trip JSON**, không chứng minh file IO là atomic trên mọi nền tảng hoặc Scene nào cũng có ID hợp lệ. Cần test PlayMode và Player build bổ sung cho vòng đời runtime.

### 10.1. Ma trận tích hợp phải thử

| Trường hợp | Kết quả mong muốn |
| --- | --- |
| Save khi Player có 45 HP ở vị trí hợp lệ | JSON chứa số/levelId đúng; không có GameObject reference. |
| Thoát rồi mở lại game, load đúng level | Scene mới, Player và các Switch nhận trạng thái đã lưu. |
| Save có trạng thái cửa mở | Cửa mở và collider/nav đúng; không phát lại reward/cutscene. |
| Nhân đôi một switch giữ nguyên persistentId | Bị báo ID trùng trước khi ghi/áp; không chọn đại một object. |
| File save JSON sai cú pháp | TryLoad trả lỗi; game không áp trạng thái nửa chừng. |
| Save schemaVersion lạ | Báo cần migration/không hỗ trợ, không ghi đè save cũ. |
| Save trỏ level khác Scene hiện tại | Không apply vào Scene sai. |
| Scene mới có object mới chưa có trong file | Dùng default đã định nghĩa; ghi vào report thay đổi. |
| Object cũ bị xóa khỏi Scene | Có cảnh báo ID thiếu và chính sách migration/ignore rõ. |
| Crash/mất điện trong lúc ghi | Kiểm tra file chính, temp, backup và hướng khôi phục; không giả định chắc chắn an toàn. |
| Ghi save liên tiếp hai lần rất nhanh | Không có race giữa hai writer cùng slot. |
| Build Android/iOS hoặc target khác | `persistentDataPath`, quyền ghi, restore và app resume đã được thử. |

## 11. Bài thực hành: lưu một cổng, HP và vị trí Player

### Đề bài

Tạo Scene `Forest_Arena` với một Player có `DemoPlayerProgress` và hai GameObject cổng có `DemoWorldSwitch`. Đặt các ID:

| Đối tượng | ID / trạng thái ban đầu |
| --- | --- |
| Level | `forest-01` |
| Cổng phía tây | `gate-west-entrance`, mặc định đóng |
| Cổng hang phía đông | `gate-east-cave`, mặc định đóng |
| Player | Xuất phát gần `(0,0,0)`, maxHP = 100 |

Sau khi chơi một lúc, giả sử Player ở `(12,0,-4)`, HP = **45**, cổng tây đã mở, cổng đông vẫn đóng. Mục tiêu là **lưu các giá trị trên** và khi chạy lại Scene, khôi phục đúng mà **không phát lại âm mở cổng hoặc thưởng nhiệm vụ**.

### Các bước thực hiện

1. Tạo các lớp `SaveGameData`, `PlayerSaveData`, `SwitchSaveData` và `SaveGameValidator` theo ví dụ.
2. Gắn `DemoPlayerProgress` lên Player, `DemoWorldSwitch` lên hai cổng; bảo đảm cả hai `persistentId` là duy nhất.
3. Tạo GameObject `SaveCoordinator`, gắn `DemoSaveCoordinator`; gán `levelId = forest-01`, Player và **đủ hai switch** trong Inspector.
4. Thiết lập cổng sao cho `Apply(true)` thay hình ảnh/collider theo thiết kế hiện tại; trong demo chỉ thay visual, nhưng bản game thật phải cập nhật collider/navigation.
5. Cho gameplay đưa cổng tây về trạng thái mở, Player tới `(12,0,-4)` và HP 45; gọi `SaveNow()` (qua debug UI/UnityEvent).
6. Dừng Play Mode rồi chạy lại Scene; gọi `LoadIntoCurrentScene()` **sau khi các object sẵn sàng**. Kiểm tra Player, cả hai cổng và HUD.
7. Đổi ID cổng đông thành `gate-west-entrance` để cố ý tạo **ID trùng**, rồi thử SaveNow. Xác nhận từ chối, không tạo một save mới sai.
8. Khôi phục ID, thử sửa `schemaVersion` trong một **bản sao file thử nghiệm** thành 2, kiểm tra thông báo không hỗ trợ. Không dùng slot chứa tiến trình thật để thí nghiệm phá file.
9. Chạy `SaveGameValidatorTests`, thử build trên thiết bị mục tiêu và kiểm tra `Application.persistentDataPath` cùng chính sách backup.

### Tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| JSON cần chứa Player? | `x=12, y=0, z=-4, health=45` và levelId `forest-01`. |
| Cửa tây sau load? | `gate-west-entrance → isOpen=true`. |
| Cửa đông sau load? | `gate-east-cave → isOpen=false`. |
| Có lưu `Transform` hay `GameObject` vào DTO không? | **Không**; chỉ tọa độ/ID/trạng thái cần thiết. |
| Đổi tên GameObject cổng nhưng giữ persistentId có nhất thiết phá save? | **Không**, nếu mapping ID và thiết kế gameplay vẫn đúng. |
| Dùng `GetInstanceID()` làm ID lâu dài có ổn không? | **Không**; ID runtime không ổn định giữa các phiên chạy. |
| Hai cổng có cùng persistentId? | Từ chối lưu/áp vì không xác định được đối tượng duy nhất. |
| `JsonUtility.FromJson` thành công có đủ để apply không? | **Chưa**; phải kiểm schema/miền dữ liệu và level/IDs. |
| Khi load cổng đã mở có nên chạy lại `OpenGate()` và trao thưởng? | **Không**; áp state tuyệt đối, side effects có chính sách riêng. |
| Save file cũ schema v1 khi app hỗ trợ schema v2? | Cần migration hoặc báo không hỗ trợ; không đoán cách ghép field. |
| Khi nào báo Save Complete? | Khi serializer/storage đã ghi thành công theo contract, không phải lúc người chơi bấm nút. |

**Bài tập mở rộng:** thêm inventory hai vật phẩm `item-health-potion:3` và `item-iron-key:1`. Thiết kế DTO danh sách `itemId + quantity`, kiểm tra ID qua catalog và tạo migration khi đưa field này vào schema v2. Không lưu prefab, Sprite hay instance của item vào JSON.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Load ra GameObject null/missing | Lưu reference runtime hoặc instance ID không tồn tại nữa. | Lưu ID/DTO rồi resolve Scene mới. |
| Vị trí Player bị reset sau load | Apply vào Scene cũ hoặc Start/motor ghi đè vị trí. | Load Scene trước, chốt lifecycle restore và physics. |
| Player xuất hiện trong tường | Tọa độ cũ không còn hợp lệ sau cập nhật level. | Validate spawn/checkpoint ID, fallback vị trí an toàn. |
| Cửa mở hai lần, reward lặp | Gọi gameplay event `OpenGate` thay vì apply state. | Khôi phục idempotent, không phát lại side effects. |
| Hai switch nhận cùng trạng thái | ID trùng hoặc mapping bằng tên object. | Dùng persistentId duy nhất, build-time validator. |
| Inventory mất item sau cập nhật | Dùng index/prefab name thay itemId ổn định. | Dùng catalog ID, version/migration và default có chủ đích. |
| File JSON có mà các field rỗng | Dùng C# properties/dictionary không được serializer hỗ trợ. | Thiết kế DTO với public serializable fields/wrapper. |
| Parse được nhưng HP/position vô lý | Không validate dữ liệu từ file. | Kiểm schema, miền số và luật gameplay trước Apply. |
| Save v1 không load trên v2 | Đổi field/IDs không có migration. | Giữ schemaVersion, chuyển đổi từng version có test. |
| Trò chơi báo lưu thành công nhưng file thiếu | Báo UI trước khi lưu xong hoặc bắt exception rồi bỏ qua. | Chỉ báo sau TrySave success; log lỗi có kiểm soát. |
| Save bị hỏng khi thiết bị tắt | Ghi đè file chính trực tiếp hoặc backend không bảo đảm commit. | Temp/replace/backup theo nền tảng, kiểm thử recovery. |
| File Replace không chạy ở một thiết bị | Filesystem/API không hỗ trợ thao tác. | Dùng backend/phương thức commit phù hợp platform, không xóa save cũ vô điều kiện. |
| WebGL không có đường file như desktop | Storage backend khác; filesystem ảo/persistence có quy tắc riêng. | Thiết kế ISaveStorage theo platform và thử thực tế. |
| Save lag khung hình | Snapshot quá lớn hoặc serialize/file IO đồng bộ khi gameplay. | Chụp dữ liệu nhỏ, ghi ở checkpoint/loading hoặc queue background write phù hợp. |

## 13. Quy tắc đưa vào pipeline GAME_UNITY

- **Lưu giá trị, không lưu object:** DTO chứa dữ liệu tiến trình tối thiểu và không phụ thuộc Scene/Hierarchy đang chạy.
- **Ánh xạ bằng ID ổn định:** levelId, itemId, objectId; không dùng instance ID hoặc tên Clone làm khóa save lâu dài.
- **Chụp và áp có chủ sở hữu:** runtime adapters chuyển state qua DTO; một coordinator điều phối thời điểm save/load.
- **Validate trước cả hai chiều:** kiểm tra dữ liệu trước khi ghi và trước khi áp, gồm schema/version/ID/giới hạn.
- **Khôi phục theo lifecycle:** Scene phải sẵn sàng, world states được thiết lập nhất quán, physics/UI/AI được refresh rồi mới mở input.
- **Ưu tiên không mất dữ liệu:** không ghi đè file chính trực tiếp trong tình huống dễ lỗi; thiết kế temp, backup, recovery và kiểm chứng filesystem đích.
- **Version hóa nội dung:** có migration khi đổi ID/schema/logic quest; không để save cũ bị lặng lẽ ghi đè bởi default.
- **Đo và test trên thiết bị:** PlayMode kiểm state, EditMode kiểm DTO/serialization, Player build kiểm IO, suspend/resume và thời gian lưu.

## Ghi nhớ

**Scene runtime là nơi gameplay hoạt động; save data là hợp đồng bền vững mô tả phần tiến trình cần tái dựng.** Hãy chụp **tọa độ/HP/ID/trạng thái** vào DTO thuần, serialize bằng công cụ có hiểu giới hạn, lưu qua backend thích hợp và khôi phục bằng cách **resolve object mới theo stable ID**. Một save đáng tin cậy cần **schemaVersion, validation, thứ tự load/apply rõ ràng và phương án ghi/khôi phục khi lỗi**, không chỉ một lệnh `JsonUtility.ToJson`. Khi đã tách được hai vòng đời này, thay đổi Scene, prefab hay cách lưu trữ sẽ dễ kiểm soát và kiểm thử hơn.
