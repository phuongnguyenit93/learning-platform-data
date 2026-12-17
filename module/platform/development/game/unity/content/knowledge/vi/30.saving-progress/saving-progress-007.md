# Thiết kế autosave, checkpoint và thời điểm lưu trong Unity

Một game có thể lưu khi người chơi đi qua checkpoint, nhặt vật phẩm, hoàn thành boss, mỗi 45 giây hoặc lúc ứng dụng đi vào nền. Tuy nhiên, **lưu càng nhiều không đồng nghĩa càng an toàn**. Nếu ghi giữa một giao dịch gameplay, file có thể chứa tiền đã trừ nhưng vật phẩm chưa được cấp. Nếu chỉ lưu ở `OnApplicationQuit`, người chơi có thể mất hàng giờ tiến trình khi mobile bị hệ điều hành đóng đột ngột.

Bài thuộc chương **Lưu tiến trình** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, quản lý scene, GameObject, prefab, lập trình C#/MonoBehaviour, phối hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **chọn thời điểm tạo snapshot nhất quán**, xác định **mốc hồi sinh an toàn** và thiết kế **ghi/đọc có thể phục hồi khi một bản lưu bị hỏng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt autosave, checkpoint, manual save và save slot.
2. Xác định dữ liệu tiến trình cần lưu, không serialize nguyên scene hay MonoBehaviour.
3. Chỉ lưu **sau khi thay đổi gameplay đã commit**, không ghi snapshot nửa giao dịch.
4. Dùng **dirty flag**, autosave interval, sự kiện ưu tiên cao và cơ chế chống ghi lặp.
5. Thiết kế checkpoint bằng **stable ID, scene key và điểm hồi sinh**.
6. Lưu snapshot C# qua `JsonUtility` vào `Application.persistentDataPath`.
7. Giữ hai khe A/B có **revision và checksum**, phục hồi khe hợp lệ khi một khe ghi lỗi.
8. Hiểu giới hạn của `OnApplicationPause`, `OnApplicationQuit` và background I/O.
9. Tổ chức load scene, khôi phục state và cập nhật UI mà không tạo thêm tiến trình.
10. Thử mất nguồn, file hỏng, schema cũ và đo CPU/I/O trên bản build thiết bị đích.

## 2. Autosave không đồng nghĩa checkpoint

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Autosave** | Game tự lưu theo chính sách | Cứ 45 giây nếu có thay đổi, sau boss |
| **Checkpoint** | Mốc khôi phục mà gameplay công nhận | Cờ Level01, cửa phòng boss |
| **Manual save** | Người chơi chủ động yêu cầu ghi | Nút Lưu ở menu hoặc save point |
| **Save slot/backup** | Phiên bản dữ liệu được giữ trong bộ nhớ lưu trữ | Khe A, khe B, cloud backup |

Checkpoint thường **kích hoạt một lần lưu ưu tiên cao**, nhưng hai khái niệm khác nhau. Autosave có thể lưu HP, tiền và nhiệm vụ mới nhất **mà không cập nhật vị trí hồi sinh**.

Ví dụ: Player rời checkpoint `Level01:CP_02`, chạy tới gần vực và nhặt 5 đồng xu. Lần autosave kế tiếp ghi `coins = 5` và `checkpointId = Level01:CP_02`. Nếu game thiết kế hồi sinh tại checkpoint, **không lưu vị trí hiện tại bên mép vực làm spawn** chỉ vì autosave vừa diễn ra.

### Bốn điều hệ lưu phải bảo đảm

- Chỉ lưu **trạng thái đã được chấp nhận**, sau các bước cộng item, sửa quest và chốt checkpoint.
- Lưu **ID ổn định** của scene/checkpoint/item; không lưu `GetInstanceID()` hoặc tham chiếu object runtime.
- Nếu ghi lỗi, **giữ dirty**, báo lỗi thích hợp và không xóa bản hợp lệ trước đó.
- Khi load, không chạy lại luật thưởng, trigger hay autosave chỉ vì đang dựng lại scene.

## 3. Ma trận chọn thời điểm lưu

| Sự kiện | Chính sách lưu | Lý do |
| --- | --- | --- |
| HP thay đổi sau combat | Dirty; lưu theo chu kỳ | Có thể thay nhiều lần trong vài giây |
| Nhặt một đồng xu thông thường | Dirty | Ghi đĩa mỗi item dễ gây spike |
| Nhặt vật phẩm hiếm/đã mua | Lưu ưu tiên cao sau giao dịch | Tránh mất thay đổi quan trọng |
| Chạm checkpoint mới | Lưu ưu tiên cao sau khi commit | Giữ mốc hồi sinh |
| Boss chết / quest hoàn tất | Lưu ưu tiên cao sau toàn bộ reward/flags | Tránh cấp thưởng trùng khi load |
| Người chơi mở inventory | Không ghi nếu state không đổi | Tránh I/O vô ích |
| Thay volume trong Settings | Lưu setting khi Apply, khác save tiến trình | Không trộn hai loại dữ liệu |
| Bắt đầu đổi scene | Lưu trước/sau transition theo hợp đồng nhất quán | Không ghi scene mới kèm checkpoint cũ |
| Ứng dụng vào background | Cố gắng flush nếu dirty | Mobile có thể bị kill bất ngờ |
| Ứng dụng quit | Bổ sung best-effort, không phải cơ chế chính | Crash/force kill có thể bỏ qua callback |

Cần có **hai nguồn kích hoạt chính**: autosave theo interval khi dirty và các sự kiện quan trọng. Nhiều sự kiện trong cùng một transaction nên được gộp lại để chụp **một snapshot sau commit**.

~~~mermaid
flowchart TD
    A[Gameplay thay đổi hợp lệ] --> B[Commit toàn bộ state]
    B --> C[Dirty = true]
    C --> D{Checkpoint / sự kiện quan trọng?}
    D -- Có --> E[Lưu ưu tiên cao]
    D -- Không --> F[Chờ autosave interval]
    E --> G[Capture snapshot nhất quán]
    F --> G
    G --> H[Ghi khe A/B theo revision]
    H --> I[Đọc lại, kiểm tra checksum]
    I --> J{Hợp lệ?}
    J -- Có --> K[Đánh dấu Saved, Dirty = false]
    J -- Không --> L[Giữ Dirty, báo lỗi và retry sau]
~~~

## 4. Chọn dữ liệu lưu: state, không phải GameObject

Một save file không phải snapshot toàn bộ scene. Nó lưu **đủ dữ liệu để dựng lại** gameplay theo những prefab/scene được phát hành.

| Nên lưu | Nên dựng lại từ dữ liệu/game assets |
| --- | --- |
| `levelKey` và `checkpointId` | Scene GameObject references |
| Vị trí spawn đã được xác nhận | Transform của particle, vệt đạn, camera shake |
| HP, tiền, inventory item IDs | Renderer/AudioSource/Animator objects |
| Danh sách rương đã mở và item đã nhặt | Instance ID của GameObject |
| Quest flags, unlocks, boss defeated IDs | UI text, popup đã hiển thị |
| Phiên bản schema, revision, thời điểm lưu | Cached AudioClip/texture/Addressables handles |

**Stable ID** là mã do hệ nội dung định nghĩa và giữ ổn định giữa các lần load, ví dụ `Level02:Chest_07`. Không dùng tên hiển thị có thể bị biên tập viên đổi, index mảng không ổn định hoặc `GetInstanceID()`.

**Checkpoint spawn** nên là Transform được đặt ở vị trí an toàn trong scene. Không tự động đổi checkpoint thành Player Transform mỗi khi autosave: nếu Player đang rơi, combat với boss hoặc đi qua cửa dịch chuyển, lưu vị trí đó có thể khiến game mắc kẹt sau load.

## 5. Đường dẫn, serializer và schema version

Dùng `Application.persistentDataPath` cho save local, vì đường dẫn này được Unity định nghĩa theo nền tảng:

~~~csharp
string saveFile = System.IO.Path.Combine(
    Application.persistentDataPath, "progress_a.json");
~~~

Đừng dùng `Application.dataPath` làm thư mục ghi tùy ý trên mobile hoặc trong bản build đóng gói; nó có thể không được phép ghi.

### Chọn serializer

- `PlayerPrefs` chỉ phù hợp setting nhỏ như âm lượng, quality, locale; không phải hệ save slot đầy đủ hay kho dữ liệu bảo mật.
- `JsonUtility` hỗ trợ những class/struct `[Serializable]` với **fields** mà Unity serializer nhận diện. Nó không phải JSON serializer tổng quát cho mọi .NET type.
- Để lưu inventory, dùng `List<string>` với stable IDs trong DTO; không giả định `Dictionary<TKey,TValue>` hoặc property getter/setter sẽ được serialize như mong muốn.
- Không serialize `MonoBehaviour`, `GameObject` hay reference asset runtime vào file JSON như một save độc lập có thể khôi phục xuyên phiên bản.

Snapshot phải có `schemaVersion`. Khi cập nhật game khiến `coins` đổi thành một mô hình ví mới, bạn cần migration rõ ràng thay vì bỏ field cũ và mất tiền của người chơi.

## 6. Mô hình C#: SaveSnapshot và GameSessionState

Ví dụ minh họa một game 3D có HP, tiền, các đồng xu đã nhặt và checkpoint. `GameSessionState` là gameplay model **sống xuyên scene**, không chịu trách nhiệm ghi file. Đặt hai class dưới đây trong các file C# phù hợp.

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public sealed class SaveSnapshot
{
    public int schemaVersion = 1;
    public int revision;
    public string levelKey = "Level01";
    public string checkpointId = "Level01:Start";
    public Vector3 checkpointPosition;
    public int health = 5;
    public int coins;
    public long savedAtUtcTicks;
    public List<string> collectedIds = new List<string>();
}

public sealed class GameSessionState : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 5;
    [SerializeField] private string levelKey = "Level01";
    [SerializeField] private string checkpointId = "Level01:Start";
    [SerializeField] private Vector3 checkpointPosition;
    [SerializeField, Min(0)] private int health = 5;
    [SerializeField, Min(0)] private int coins;

    private readonly HashSet<string> collected =
        new HashSet<string>();

    public event Action ProgressChanged;
    public event Action CheckpointCommitted;
    public event Action Restored;

    public string LevelKey => levelKey;
    public string CheckpointId => checkpointId;
    public Vector3 CheckpointPosition => checkpointPosition;
    public int Health => health;
    public int Coins => coins;

    public void TakeDamage(int amount)
    {
        if (amount <= 0 || health <= 0)
            return;

        int next = Mathf.Max(0, health - amount);
        if (next == health)
            return;

        health = next;
        ProgressChanged?.Invoke();
    }

    public bool CollectItem(string stableId)
    {
        if (string.IsNullOrWhiteSpace(stableId) ||
            !collected.Add(stableId))
            return false;

        coins++;
        ProgressChanged?.Invoke();
        return true;
    }

    public bool WasCollected(string stableId)
    {
        return collected.Contains(stableId);
    }

    public bool CommitCheckpoint(
        string sceneKey, string newId, Vector3 spawn)
    {
        if (string.IsNullOrWhiteSpace(sceneKey) ||
            string.IsNullOrWhiteSpace(newId))
            return false;

        // Không lưu lại khi nhiều collider chạm cùng mốc.
        if (levelKey == sceneKey && checkpointId == newId)
            return false;

        // Commit đầy đủ rồi mới phát tín hiệu lưu.
        levelKey = sceneKey;
        checkpointId = newId;
        checkpointPosition = spawn;

        ProgressChanged?.Invoke();
        CheckpointCommitted?.Invoke();
        return true;
    }

    public SaveSnapshot Capture(int revision)
    {
        return new SaveSnapshot
        {
            revision = revision,
            levelKey = levelKey,
            checkpointId = checkpointId,
            checkpointPosition = checkpointPosition,
            health = health,
            coins = coins,
            savedAtUtcTicks = DateTime.UtcNow.Ticks,
            collectedIds = new List<string>(collected)
        };
    }

    public void ApplyLoaded(SaveSnapshot data)
    {
        levelKey = data.levelKey;
        checkpointId = data.checkpointId;
        checkpointPosition = data.checkpointPosition;
        health = Mathf.Clamp(data.health, 0, maxHealth);
        coins = Mathf.Max(0, data.coins);

        collected.Clear();
        foreach (string id in data.collectedIds)
        {
            if (!string.IsNullOrWhiteSpace(id))
                collected.Add(id);
        }

        // Khi restore không chạy lại gameplay change/reward.
        Restored?.Invoke();
    }
}
~~~

### Những điều mẫu này thể hiện

- `ProgressChanged` đánh dấu dirty; `CheckpointCommitted` yêu cầu lưu ngay sau khi checkpoint được xác nhận.
- `CollectItem` dùng `HashSet` runtime để chống một item bị cộng nhiều lần do trigger lặp; khi capture chuyển thành `List<string>` mà `JsonUtility` có thể serialize.
- `ApplyLoaded` chỉ áp dữ liệu và phát `Restored` cho presenter/HUD cập nhật. **Không phát ProgressChanged hay CheckpointCommitted khi load** vì sẽ tự ghi lại file, thậm chí vô tình trao thưởng lần hai.
- Không có reference scene objects trong DTO; khi load Level02, game sẽ tìm item/checkpoint thông qua stable ID của scene.
- Những rule khác như max HP, quest completion, skill unlock và trạng thái combat cần được mở rộng theo cùng nguyên tắc: **commit state → thông báo → lưu**.

Đây không phải bộ gameplay system đầy đủ. Với nhiều inventory item types/quest states, tạo DTO riêng có version và validate thay vì thêm dictionary phức tạp trực tiếp vào serializer.

## 7. Hai khe lưu A/B và checksum: chống file ghi dở

Ghi đè một file duy nhất có rủi ro: nếu ứng dụng bị đóng khi file mới đang ghi, **bản mới bị cắt và bản cũ đã mất**. Mẫu dùng hai khe:

~~~text
Lần 1 → progress_a.json, revision 1
Lần 2 → progress_b.json, revision 2
Lần 3 → progress_a.json, revision 3
Lần 4 → progress_b.json, revision 4

Load → đọc cả hai → kiểm tra schema và checksum
     → chọn revision hợp lệ lớn nhất.
~~~

Nếu khe B đang ghi revision 4 bị cắt, khe A revision 3 vẫn có thể khôi phục. Mỗi file chứa **envelope** với revision, dữ liệu JSON và checksum SHA-256 của dữ liệu.

**Checksum chỉ kiểm tra tính toàn vẹn**, không chống sửa save có chủ đích: bất kỳ ai có thể sửa file và tính lại SHA-256. Nó không phải mã hóa, chữ ký xác thực hay cơ chế chống gian lận.

Hai khe giảm nguy cơ mất cả bản lưu, nhưng **không bảo đảm tuyệt đối** chống mọi tình huống power loss, hệ file cache chưa flush, storage quota hoặc lỗi phần cứng. Với sản phẩm có yêu cầu cao, thử nghiệm durable write/backup theo nền tảng.

## 8. SaveCoordinator: autosave theo dirty và lưu checkpoint ngay

Tạo `SaveCoordinator.cs`. Gắn nó cùng `GameSessionState` trên **một GameObject Bootstrap duy nhất**; mẫu gọi `DontDestroyOnLoad` để giữ qua các scene. **Không tạo thêm một Bootstrap trùng** ở mỗi scene.

Mẫu sử dụng **ghi đồng bộ snapshot nhỏ** và đọc xác minh, để quy trình dễ kiểm tra. Game nhiều dữ liệu cần đo chi phí I/O trước khi giữ kiểu ghi đồng bộ này.

~~~csharp
using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

[Serializable]
public sealed class SaveEnvelope
{
    public int revision;
    public string payloadJson;
    public string sha256;
}

[RequireComponent(typeof(GameSessionState))]
public sealed class SaveCoordinator : MonoBehaviour
{
    [SerializeField, Min(5f)] private float autosaveEvery = 45f;
    [SerializeField, Min(2f)] private float retryAfterFailure = 10f;

    private GameSessionState session;
    private bool dirty;
    private bool writing;
    private int revision;
    private float nextAutosave;

    private string SlotA => Path.Combine(
        Application.persistentDataPath, "progress_a.json");
    private string SlotB => Path.Combine(
        Application.persistentDataPath, "progress_b.json");

    private void Awake()
    {
        session = GetComponent<GameSessionState>();
        DontDestroyOnLoad(gameObject);
    }

    private void OnEnable()
    {
        if (session == null)
            session = GetComponent<GameSessionState>();

        session.ProgressChanged += MarkDirty;
        session.CheckpointCommitted += HandleCheckpoint;
    }

    private void Start()
    {
        if (TryLoadLatest(out SaveSnapshot data))
        {
            revision = data.revision;
            session.ApplyLoaded(data);
            Debug.Log($"Loaded save revision {revision}.");
        }

        nextAutosave =
            Time.realtimeSinceStartup + autosaveEvery;
    }

    private void OnDisable()
    {
        if (session == null)
            return;

        session.ProgressChanged -= MarkDirty;
        session.CheckpointCommitted -= HandleCheckpoint;
    }

    private void MarkDirty()
    {
        dirty = true;
    }

    private void HandleCheckpoint()
    {
        dirty = true;
        WriteNow("checkpoint");
    }

    // Gọi sau khi boss reward/quest/level state đã commit.
    public void RequestCriticalSave()
    {
        dirty = true;
        WriteNow("critical");
    }

    private void Update()
    {
        if (dirty && Time.realtimeSinceStartup >= nextAutosave)
            WriteNow("autosave");
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused && dirty)
            WriteNow("pause");
    }

    private void OnApplicationQuit()
    {
        if (dirty)
            WriteNow("quit");
    }

    private void WriteNow(string reason)
    {
        if (!dirty || writing || session == null)
            return;

        writing = true;
        try
        {
            SaveSnapshot data = session.Capture(revision + 1);
            string payload = JsonUtility.ToJson(data);

            var envelope = new SaveEnvelope
            {
                revision = data.revision,
                payloadJson = payload,
                sha256 = Checksum(payload)
            };

            string path = data.revision % 2 == 1
                ? SlotA : SlotB;

            Directory.CreateDirectory(
                Application.persistentDataPath);

            File.WriteAllText(
                path, JsonUtility.ToJson(envelope),
                new UTF8Encoding(false));

            if (!TryReadSlot(path, out SaveSnapshot verified) ||
                verified.revision != data.revision)
                throw new IOException(
                    "Khe vừa ghi không qua kiểm tra.");

            revision = data.revision;
            dirty = false;
            nextAutosave =
                Time.realtimeSinceStartup + autosaveEvery;

            Debug.Log(
                $"Save OK ({reason}), revision {revision}");
        }
        catch (Exception ex)
        {
            // Không xóa Dirty nếu ghi/đọc lỗi.
            nextAutosave = Time.realtimeSinceStartup
                + retryAfterFailure;
            Debug.LogError("Save failed: " + ex.Message);
        }
        finally
        {
            writing = false;
        }
    }

    public bool TryLoadLatest(out SaveSnapshot latest)
    {
        latest = null;

        if (TryReadSlot(SlotA, out SaveSnapshot a))
            latest = a;

        if (TryReadSlot(SlotB, out SaveSnapshot b) &&
            (latest == null || b.revision > latest.revision))
            latest = b;

        return latest != null;
    }

    private static bool TryReadSlot(
        string path, out SaveSnapshot result)
    {
        result = null;
        if (!File.Exists(path))
            return false;

        try
        {
            string json = File.ReadAllText(
                path, Encoding.UTF8);
            var envelope =
                JsonUtility.FromJson<SaveEnvelope>(json);

            if (envelope == null ||
                envelope.revision <= 0 ||
                string.IsNullOrEmpty(envelope.payloadJson) ||
                envelope.sha256 !=
                    Checksum(envelope.payloadJson))
                return false;

            SaveSnapshot data = JsonUtility.FromJson<SaveSnapshot>(
                envelope.payloadJson);

            if (data == null ||
                data.schemaVersion != 1 ||
                data.revision != envelope.revision ||
                string.IsNullOrWhiteSpace(data.levelKey) ||
                string.IsNullOrWhiteSpace(data.checkpointId) ||
                data.health < 0 || data.coins < 0 ||
                data.collectedIds == null)
                return false;

            result = data;
            return true;
        }
        catch (Exception)
        {
            // File bị lỗi hoặc không đọc được: thử khe còn lại.
            return false;
        }
    }

    private static string Checksum(string value)
    {
        using (SHA256 sha = SHA256.Create())
        {
            byte[] hash = sha.ComputeHash(
                Encoding.UTF8.GetBytes(value));
            return Convert.ToBase64String(hash);
        }
    }
}
~~~

### Giải thích luồng lưu

1. `GameSessionState` đổi HP/coin hợp lệ → `ProgressChanged` → `dirty = true`.
2. `Update` đợi đến hạn `autosaveEvery`, chỉ ghi nếu dirty.
3. Checkpoint mới gọi `CheckpointCommitted` → lưu sớm mà không đợi 45 giây.
4. `Capture` sao chép state đã commit, tạo revision mới.
5. Serializer tạo JSON; ghi vào khe có parity của revision rồi **đọc lại và kiểm tra checksum**.
6. Chỉ khi xác minh thành công mới cập nhật revision và xóa dirty.
7. Khi lỗi I/O, dirty vẫn giữ nguyên và autosave thường chờ `retryAfterFailure` rồi thử lại.

### Giới hạn cần nắm

- `TryLoadLatest` demo trả false cả khi **chưa có save**, **file hỏng** lẫn **schema không hỗ trợ**. Game thương mại phải tách trạng thái lỗi và **không tự tạo/ghi đè save không tương thích** trước khi người chơi quyết định.
- Việc kiểm tra file ngay sau WriteAllText bảo đảm **nội dung có thể đọc trong lúc đó**, nhưng không chứng minh dữ liệu đã được flush bền vững xuống thiết bị vật lý.
- Ghi đồng bộ trong callback checkpoint có thể gây **frame spike** khi snapshot lớn. Chỉ thích hợp làm nền tảng học tập hoặc save nhỏ đã đo; xem phương án queue/background ở phần sau.
- `Start` chỉ phục hồi **GameSessionState**. Nó **không tự load Level02 hay teleport Player**. Hệ khôi phục scene riêng cần thực hiện thứ tự ở mục 10.

## 9. CheckpointTrigger: cập nhật mốc trước khi lưu

Mỗi checkpoint có **scene key**, **ID không đổi** và **spawn Transform an toàn**. Script sau gửi một cập nhật duy nhất khi Player vào vùng:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class CheckpointTrigger : MonoBehaviour
{
    [SerializeField] private GameSessionState session;
    [SerializeField] private string sceneKey = "Level01";
    [SerializeField] private string checkpointId = "Level01:CP_02";
    [SerializeField] private Transform safeSpawnPoint;

    private void OnTriggerEnter(Collider other)
    {
        if (session == null || !other.CompareTag("Player"))
            return;

        Vector3 spawn = safeSpawnPoint != null
            ? safeSpawnPoint.position : transform.position;

        if (session.CommitCheckpoint(
                sceneKey, checkpointId, spawn))
            Debug.Log("Checkpoint: " + checkpointId, this);
    }
}
~~~

**Thiết lập:**

1. Gắn Collider có `Is Trigger` trên checkpoint và cấu hình Rigidbody/Collider của Player cùng collision layer matrix đúng yêu cầu Physics 3D.
2. Gán `session` từ Bootstrap persistent, không tạo session mới ở mỗi level.
3. Đặt `safeSpawnPoint` trên mặt đất có khoảng trống, tránh Enemy hazard, vực và tường.
4. Giữ `checkpointId` ổn định sau khi phát hành; nếu level thay bố cục, cung cấp mapping/fallback.
5. Khi Player có nhiều child colliders, đảm bảo tag `Player` được phát hiện đúng hoặc dùng PlayerMarker qua `GetComponentInParent`.

**Chống lặp:** cùng scene key và checkpoint ID, `CommitCheckpoint` trả false và không phát yêu cầu ghi nữa. Nếu game cho phép phục hồi HP khi chạm lại cùng checkpoint, phải tách sự kiện hồi máu khỏi việc đổi mốc và tự quyết định có cần save thay đổi HP đó không.

## 10. Đọc file xong chưa có nghĩa đã khôi phục game

Một snapshot hợp lệ có `levelKey = Level02`, nhưng Bootstrap đang ở Main Menu hoặc Level01. Để tiếp tục game, cần:

~~~mermaid
flowchart TD
    A[Đọc hai khe, chọn revision hợp lệ] --> B[Kiểm tra version và scene key]
    B --> C[LoadSceneAsync đúng level]
    C --> D[Scene có Player/CheckpointRegistry/ItemRegistry]
    D --> E[Áp trạng thái và chọn spawn an toàn]
    E --> F[Đặt Player theo checkpoint]
    F --> G[Khôi phục item/quest/door theo stable IDs]
    G --> H[Refresh HUD rồi mở gameplay input]
~~~

### Thứ tự khôi phục gợi ý

1. Bootstrap xác định file nào hợp lệ; nếu không có, tạo New Game có chủ đích.
2. Xác nhận `levelKey` nằm trong danh sách scene được hỗ trợ.
3. Dùng `SceneManager.LoadSceneAsync` để load level, chờ scene và các manager/registry sẵn sàng.
4. Tìm Checkpoint Registry qua `checkpointId`. Nếu ID cũ không còn, chọn **fallback spawn an toàn** được định nghĩa cho level, không teleport mặc định đến (0,0,0).
5. Áp HP, tiền, quest, danh sách item đã thu thập và ẩn item tương ứng **mà không gọi lại CollectItem**.
6. Đặt Player Transform/Rigidbody/CharacterController qua cơ chế teleport đúng loại controller, tránh physics phát callback/hit sai trong frame restore.
7. Refresh UI bằng event **Restored** hoặc snapshot đọc trực tiếp, sau đó mới mở input.

**Quan trọng:** ví dụ `SaveCoordinator.Start()` load model ngay trong Start để gọn. Một Bootstrap loader hoàn chỉnh cần phối hợp **thứ tự khởi tạo session, scene và view**, không giả định tất cả GameObjects đã sẵn sàng cùng lúc. Cần xác định một owner cho luồng khôi phục, không để mỗi component tự load file riêng.

## 11. Autosave interval, debounce, throttle và nhiều yêu cầu liên tiếp

| Cơ chế | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Dirty flag** | Có thay đổi kể từ lần lưu cuối | Coins 2 → 3 |
| **Interval** | Đến hạn mới xét autosave thông thường | 45 giây |
| **Debounce** | Đợi một loạt thay đổi ngừng trong thời gian ngắn | 0,5 giây sau chuỗi sắp item |
| **Throttle** | Giới hạn số lần ghi trong một khoảng | Không quá một autosave thường/10 giây |
| **Critical save** | Yêu cầu ưu tiên cho sự kiện hiếm | Checkpoint, boss clear |

Mẫu ở mục 8 thực hiện **dirty + interval và critical save đồng bộ**. Nếu gameplay có nhiều thay đổi cùng frame, nên gom chúng thành **một transaction** rồi mới phát event. Với dữ liệu kéo thả inventory, có thể bổ sung debounce; với dữ liệu rất quan trọng, cần yêu cầu save ưu tiên và kết quả xác nhận.

**Nếu chuyển sang ghi bất đồng bộ:** tuyệt đối không tạo nhiều task ghi cùng một file trong lúc các snapshot cạnh tranh. Thiết kế **single writer queue**, mỗi snapshot có revision, không cho lần ghi cũ hoàn thành muộn làm mất trạng thái dirty của lần mới. Snapshot phải được tạo độc lập và không bị thay đổi sau khi giao cho writer.

## 12. Pause, quit, focus và thay đổi scene

### Pause/quit là best-effort

- `OnApplicationPause(true)` trên mobile là thời điểm thích hợp để **cố flush** nếu dirty, nhưng OS có thể suspend/kill quá sớm.
- `OnApplicationQuit()` có thể không chạy khi crash, force kill, mất pin hoặc đóng tab browser.
- `OnApplicationFocus(false)` có thể xảy ra nhiều lần chỉ vì đổi cửa sổ. Nếu dùng, cần điều phối và deduplicate với Pause.
- Đừng bắt đầu một coroutine chờ vài giây hoặc request mạng lớn **khi đã vào background** rồi mặc định nó sẽ hoàn tất.

**Hệ chống mất tiến trình phải dựa vào autosave/checkpoint thực hiện trong lúc game còn hoạt động**, không dồn toàn bộ việc ghi tới lúc thoát.

### Chuyển scene là một giao dịch

Quy trình dễ sai:

~~~text
Nhặt chìa khóa → Lưu ngay
→ Cập nhật quest “đã mở cửa”
→ Đổi scene
~~~

Nếu bị kill sau bước lưu, file có chìa khóa nhưng quest chưa đánh dấu, có thể nhận reward hai lần. Quy trình tốt hơn:

~~~text
Gameplay xác nhận nhặt chìa khóa
→ Cập nhật inventory + quest + reward flag
→ Commit checkpoint/scene key hợp lệ
→ Capture + lưu + xác minh
→ Chỉ sau đó cho phép chuyển scene nếu đây là save bắt buộc
~~~

Nếu save trước khi scene mới load, giữ **scene key và checkpoint cũ còn hợp lệ**. Chỉ commit scene key mới khi level đích đã load và checkpoint trong level đó tồn tại. Không ghi snapshot với `levelKey = Level02` nhưng `checkpointId = Level01:CP_02`.

**Đừng coi `RequestCriticalSave()` trong mẫu là lời hứa save thành công**: nó trả `void`. Nếu progression phải chờ lưu xong mới sang level, cần API có **kết quả thành công/thất bại** hoặc một state machine/async operation cho phép flow controller chờ/hiển thị lỗi.

## 13. File hỏng, version migration và cloud sync

### Những lỗi cần phân biệt

- Không có file: New Game có thể là hành vi đúng.
- Một khe hỏng: thử khe còn lại và báo đã phục hồi từ backup slot.
- Cả hai khe hỏng: báo lỗi và cung cấp Restore Backup hoặc New Game; **không ghi đè ngay**.
- Version schema chưa hỗ trợ: không ép đọc rồi lưu bằng cấu trúc cũ.
- Save thuộc profile khác: không lấy file của người chơi A để gán cho người chơi B.
- File bị sửa có chủ ý: checksum thông thường không đủ bảo mật.

### Migration

Giả sử v1 có field `coins` còn v2 có `wallet.softCurrency`. Luồng migrate nên là:

~~~text
Đọc dữ liệu + xác minh checksum
→ Xác định schemaVersion
→ Chuyển SaveSnapshotV1 sang SaveSnapshotV2
→ Kiểm tra invariants (HP, IDs, currencies)
→ Apply vào model
→ Chỉ ghi v2 khi kết quả hợp lệ, giữ đường rollback
~~~

Đừng đổi schema mà không cung cấp test load save tạo từ bản Player đã phát hành.

### Cloud và thiết bị khác nhau

Revision chỉ so sánh **hai khe trên một máy**. Hai thiết bị chơi offline cùng một profile có thể tạo progression khác nhau; chọn file có timestamp mới nhất không luôn đúng (đồng hồ thiết bị có thể sai). Cloud sync cần profile/user ID, base revision, conflict policy và quyền người dùng rõ ràng.

Nếu game có tiền ảo trả phí, competitive achievements hoặc dữ liệu có giá trị, không dùng file local như **nguồn xác thực duy nhất**; dùng dịch vụ authoritative phù hợp.

## 14. Nền tảng và hiệu năng I/O

| Nền tảng | Rủi ro/thử nghiệm |
| --- | --- |
| Windows/macOS/Linux | Quyền ghi, disk full, file bị cắt, quá trình quit giữa ghi |
| Android/iOS | `persistentDataPath`, OS suspend, force stop, storage pressure |
| WebGL | Lưu trữ trong browser, quota và cơ chế đồng bộ dữ liệu khác desktop |
| Console | SDK save, user profile, storage quota/certification của platform |
| Cloud backup | Xung đột revision, offline mode, retry và khôi phục |

Mẫu ghi đồng bộ bằng `File.WriteAllText` và xác minh bằng `File.ReadAllText` có thể tạo **frame spike**, nhất là snapshot lớn. Dùng Unity Profiler và bộ đo runtime để quyết định có cần chuyển I/O ra worker không.

### Tối ưu không làm mất tính đúng

1. Chụp snapshot nhất quán trên **main thread**; không truy cập `GameObject`/`Transform` từ background writer.
2. Nếu platform hỗ trợ threading, serialize/ghi một **immutable DTO/JSON string** ở hàng đợi writer duy nhất.
3. Gắn revision, xác minh slot và chỉ xác nhận completion đúng phiên bản đang lưu.
4. Không để callback của save cũ dọn Dirty của thay đổi mới.
5. Trên WebGL hoặc platform có hạn chế threading/file APIs, cần giải pháp riêng và thử trên Player build.
6. Dữ liệu quan trọng cần cơ chế durable writes/backup được platform hỗ trợ; hai-slot chỉ giảm nguy cơ khi một khe hỏng.

| Chỉ số | Cần đo |
| --- | --- |
| **Save time trung bình và cực đại** | Có vượt ngân sách frame (60 FPS ≈ 16,67 ms/frame) không? |
| **GC allocations** | List/string/JSON cấp phát bao nhiêu mỗi snapshot? |
| **File size** | Tăng ra sao khi có hàng nghìn collected IDs? |
| **Failure rate** | Có lỗi I/O, permission hoặc storage full? |
| **Recovery success** | Một khe hỏng có load được khe còn lại? |
| **Lost progress window** | Crash giữa hai lần lưu làm mất tối đa bao lâu? |

## 15. Thử nghiệm: autosave 45 giây, ba checkpoint

**Bối cảnh:** game Unity có Level01 và Level02, Player ban đầu 5 HP, mười đồng xu, ba checkpoint. Khi load, nhân vật hồi sinh ở checkpoint cuối đã được chấp nhận; item đã nhặt không cấp tiền lần hai.

### Dữ kiện

| Hạng mục | Giá trị |
| --- | --- |
| Autosave | **45 giây nếu Dirty** |
| Checkpoint IDs | `Level01:Start`, `Level01:CP_02`, `Level02:CP_01` |
| Item | 10 đồng xu với ID duy nhất, ví dụ `Level01:Coin_01` |
| Player HP | Khởi đầu 5 |
| File | Hai khe A/B, JSON + checksum + revision |
| Save ưu tiên cao | Checkpoint, boss clear, giao dịch reward |
| Mục tiêu | Khôi phục đúng HP/coin/scene/mốc, không duplicate item |
| Platform | Test PC build và mobile nếu có |

### Bước triển khai

1. Gắn `GameSessionState` và `SaveCoordinator` vào một Bootstrap GameObject persistent. Không nhân bản hệ lưu khi vào scene mới.
2. Trong Level01, tạo checkpoint trigger với stable ID và `safeSpawnPoint`.
3. Với mỗi coin, khi đã xác minh Player đủ điều kiện nhặt, gọi `CollectItem(stableId)`; chỉ ẩn/destroy coin nếu lời gọi trả true hoặc item đã được lưu là collected.
4. Gọi `TakeDamage` từ combat logic, không ghi file từ HUD.
5. Đi tới `Level01:CP_02`, quan sát log ghi thành công và revision tăng.
6. Nhặt 5 coins rồi chờ autosave; xác nhận snapshot vẫn dùng CP_02 nhưng `coins = 5`.
7. Xây Bootstrap loader nạp scene theo `levelKey`, tra checkpoint registry, restore items rồi mới mở input.
8. Tạo đủ hai lượt save để cả A/B có dữ liệu hợp lệ, sau đó **trên bản sao save QA** cắt hỏng file có revision cao nhất.
9. Khởi động game và xác nhận bản revision thấp hơn còn hợp lệ được khôi phục.
10. Thử save bị lỗi quyền ghi/hết dung lượng trên môi trường an toàn; hệ phải giữ Dirty và báo lỗi, không xóa khe tốt.
11. Thử chuyển scene/đóng game ngay sau boss reward; không được có scene key và checkpoint ID mâu thuẫn.
12. Đo thời gian ghi, CPU/GC, memory khi có 10, rồi 1.000 stable IDs; cân nhắc giới hạn/async policy.

### Bảng tự đối chiếu

| Phép thử | Kết quả mong đợi |
| --- | --- |
| Đứng yên không thay đổi state 45 giây | Không có save mới |
| Nhặt nhiều coin nhanh | Dirty và một lượt autosave theo interval |
| Chạm cùng checkpoint nhiều lần | Không ghi lặp vô ích |
| Đến checkpoint mới | State đã commit trước khi ghi ưu tiên cao |
| Autosave khi đang giữa hai checkpoint | Vẫn hồi sinh ở mốc an toàn |
| B ghi dở/hỏng checksum | Chọn A hợp lệ |
| Reload scene | Không nhận item đã thu thập lần hai |
| HP/coin sau load | Khớp dữ liệu đã được save |
| Cả hai khe không hợp lệ | Thông báo lỗi, không tự overwrite |
| Quit/force kill trên mobile | Tiến trình mất nằm trong chính sách chấp nhận |
| Schema không hỗ trợ | Không tự chuyển sang New Game rồi ghi đè |
| Profiler trên Player build | Thời gian ghi không gây spike không chấp nhận |

**Yêu cầu báo cáo:** nộp sơ đồ trigger/lưu/load, danh sách stable IDs, ví dụ hai slot ở các revision khác nhau, test khe hỏng và bảng đo thời gian ghi. Phải giải thích vì sao **checkpoint quyết định nơi hồi sinh**, còn **autosave quyết định thời điểm snapshot được ghi**.

## 16. Câu hỏi ôn tập

1. Autosave và checkpoint khác nhau về trách nhiệm gì?
2. Vì sao không nên dùng Player Transform lúc autosave làm điểm hồi sinh mặc định?
3. Dirty flag, debounce, throttle và critical save khác nhau ra sao?
4. Khi nhặt chìa khóa rồi mở cửa, vì sao save giữa hai bước dễ gây lỗi?
5. Vì sao stable ID tốt hơn `GetInstanceID()` trong file save?
6. `JsonUtility` có giới hạn gì với Dictionary và MonoBehaviour references?
7. Hai khe A/B bảo vệ tình huống nào khi một lần ghi bị cắt?
8. Vì sao SHA-256 checksum không phải biện pháp chống hack save?
9. Khi load được JSON, còn cần làm gì trước khi Player có thể tiếp tục chơi?
10. Vì sao `ApplyLoaded` không phát `ProgressChanged` trong ví dụ?
11. Vì sao `OnApplicationQuit` không đủ tin cậy trên mobile?
12. Nếu save chuyển sang background, làm sao ngăn revision cũ ghi đè revision mới?
13. Điều gì xảy ra nếu scene key đã đổi nhưng checkpoint ID vẫn thuộc scene cũ?
14. Tại sao game thương mại cần phân biệt file không tồn tại với file không tương thích?
15. Khi save schema thay đổi, cần chuẩn bị migration và test nào?
16. Tại sao revision local không tự giải quyết cloud conflict giữa hai thiết bị?
17. Công cụ/số liệu nào chứng minh việc save không làm giật gameplay?

**Kết luận:** Hệ lưu đáng tin cậy bắt đầu bằng **định nghĩa state nào đã commit và khi nào cần ghi**, không phải gọi file I/O thường xuyên. Autosave theo Dirty và chu kỳ giảm I/O, checkpoint cung cấp điểm hồi sinh an toàn, còn save ưu tiên cao bảo vệ thay đổi quan trọng. DTO với stable IDs, schema version và hai khe có checksum giúp phục hồi khi một file hỏng; quá trình load phải dựng lại scene/state trước khi mở input. Hãy kiểm tra crash, app pause, lỗi storage và frame time **trên Player build thiết bị đích** trước khi phát hành.

