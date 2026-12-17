# Xây dựng vòng chơi hoàn chỉnh với UI, âm thanh và lưu tiến trình

## Mục tiêu học tập

Trong một game Unity, nhân vật có thể di chuyển và nhặt vật phẩm nhưng **chưa tạo thành một vòng chơi hoàn chỉnh** nếu thiếu cách bắt đầu, thắng/thua, tạm dừng, phản hồi âm thanh, giao diện cập nhật đúng và dữ liệu vẫn tồn tại sau khi thoát ứng dụng. Một game chạy một lần thành công trong Editor cũng chưa chứng minh rằng **cài đè phiên bản mới** giữ được hồ sơ cũ hoặc **đóng ứng dụng giữa chừng** không làm mất tiến trình.

Bài thuộc chương **Thực hành tổng hợp** của module **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity, tổ chức scene/GameObject/prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Chúng ta xây **một mini game 2D top-down, một màn**, để tập trung vào tích hợp các hệ thống thay vì mở rộng khối lượng asset.

**Game mẫu: Crystal Cave**

- Khi mở game, người chơi thấy **Menu** với nút **Chơi mới** và **Tiếp tục** nếu còn checkpoint.
- Nhân vật có **3 HP**, di chuyển bằng bàn phím hoặc tay cầm.
- Màn có **5 pha lê**, mỗi viên có **ID cố định**; vào vùng trigger sẽ nhặt đúng một lần.
- Một bẫy gây **1 HP** khi nhân vật đi vào; HP bằng 0 thì **Thua**.
- Sau khi đủ **5/5 pha lê**, người chơi chạm **Cổng thoát** để **Thắng**.
- HUD hiển thị HP và số pha lê, nhận **sự kiện** thay vì đọc model mỗi frame.
- Có nhạc nền, âm nhặt pha lê, trúng bẫy, thắng và thua; trạng thái **Tắt âm** được lưu.
- Sau nhặt pha lê, mất HP, tạm dừng và hoàn thành màn, game ghi **checkpoint**.
- Nếu mở lại app giữa chừng, **Tiếp tục** giữ HP và danh sách pha lê đã nhặt; vị trí được đưa về **điểm xuất phát an toàn**, không lưu tọa độ trong phiên bản mẫu.
- Nếu file save không thể đọc/kiểm chứng, game **dừng ghi** và báo lỗi; không tự xóa tiến trình.

Sau bài học, bạn sẽ biết cách lắp các script, nối tham chiếu Inspector, kiểm toàn bộ vòng đời, triển khai file save có kiểm chứng và xây ma trận kiểm thử Player thực.

> **Tiêu chí thành công:** một lần chạy từ **Menu → Playing → Paused → Playing → Won/Lost → Menu**, UI và âm thanh đúng theo sự kiện; tắt mở app rồi **Continue** không làm sống lại pha lê đã nhặt; các lỗi file lưu không bị che bằng hồ sơ mặc định.

---

## 1. Thiết kế vòng chơi trước khi viết script

### 1.1. State machine

~~~mermaid
stateDiagram-v2
    [*] --> Menu
    Menu --> Playing: New Run
    Menu --> Playing: Continue checkpoint
    Playing --> Paused: Pause / app background
    Paused --> Playing: Resume
    Playing --> Won: 5/5 crystals + Exit
    Playing --> Lost: HP becomes 0
    Playing --> Menu: Return to Menu
    Paused --> Menu: Return to Menu
    Won --> Playing: Play Again
    Lost --> Playing: Retry
    Won --> Menu: Menu
    Lost --> Menu: Menu
~~~

| State | Input/physics gameplay | UI đang hiện | Save cần có? |
| --- | --- | --- | --- |
| **Menu** | Di chuyển/nhặt/hit bị chặn. | Menu + Continue nếu checkpoint hợp lệ. | Đọc hồ sơ, không tự overwrite. |
| **Playing** | Cho di chuyển và xử lý trigger. | HUD: HP, pha lê, Pause, Mute. | Checkpoint theo biến cố, không ghi mỗi frame. |
| **Paused** | `Time.timeScale=0` dừng fixed physics ticks; UI vẫn tương tác. | Pause panel với Resume/Menu. | Ghi checkpoint khi chuyển sang Pause. |
| **Won** | Không nhận thêm item/hit. | Kết quả thắng, Replay/Menu. | Đóng active run, cộng số lần thắng và lưu. |
| **Lost** | Không nhận thêm item/hit. | Kết quả thua, Retry/Menu. | Đóng active run, lưu metadata thống kê. |

**Quy tắc quyền sở hữu:** chỉ `CrystalGameLoop` quyết định game đang ở state nào và được trừ HP/cộng pha lê hay không. Các script trigger **đề nghị** thay đổi; HUD và Audio **quan sát** sự kiện. Không để UI gọi thẳng `PlayerPrefs.SetInt("HP", ...)`.

### 1.2. Phân biệt trạng thái trong RAM và trạng thái lưu

| Trường | RAM trong một phiên | File checkpoint |
| --- | --- | --- |
| `LoopPhase` | Menu/Playing/Paused/Won/Lost. | **Không** lưu: lần mở lại luôn bắt đầu từ Menu. |
| `Health` | Số HP hiện tại. | Có, nếu active run đang diễn ra. |
| `CollectedCrystalIds` | `HashSet<int>` phục vụ tra cứu nhanh. | Chuỗi ID sắp tăng theo quy tắc xác định. |
| `Player.position` | Rigidbody2D hiện tại. | **Không** lưu ở bản lab; Continue về spawn. |
| `CompletedRuns` | Thống kê cả phiên. | Có. |
| `BestCollected` | Thành tích pha lê tốt nhất. | Có. |
| `Muted` | Trạng thái nguồn âm. | Có. |
| `LastSaveError` | Thông tin vận hành hiện tại. | Không, tránh tự làm hỏng checksum. |

**Không đồng nhất “Save” với lưu tất cả object trong scene.** Chỉ lưu **dữ liệu có ý nghĩa gameplay và đủ để tái tạo state**. Rigidbody, AudioSource, Collider, UI và prefab được dựng lại từ scene/Inspector.

## 2. Sơ đồ kiến trúc liên kết

~~~mermaid
flowchart TD
    I["Keyboard/Gamepad<br/>PlayerMovement2D"] --> R["Rigidbody2D.MovePosition"]
    R --> P["CrystalPickup / SpikeHazard / ExitGate"]
    P --> G["CrystalGameLoop<br/>HP, IDs, Phase, Progress"]
    G -->|"Changed(LoopView)"| U["CrystalHudPresenter"]
    G -->|"CueRaised(LoopCue)"| A["CrystalAudioPresenter"]
    G -->|"Save checkpoint"| S["CrystalSaveRepository<br/>slotA + slotB"]
    U -->|"Button callbacks"| G
    S -->|"Load validated snapshot"| G
    G -->|"Reset collected visuals"| P
~~~

**Mỗi script có một việc:**

| Script | Trách nhiệm | Không làm |
| --- | --- | --- |
| `PlayerMovement2D` | Đọc input và di chuyển Rigidbody2D. | Không tự tính HP, điểm hoặc lưu file. |
| `CrystalPickup` | Thông báo có va chạm với player và có ID. | Không tự cộng biến global, không tự phát âm. |
| `SpikeHazard` | Yêu cầu game loop trừ HP khi vào bẫy. | Không thay thanh máu. |
| `ExitGate` | Yêu cầu hoàn tất màn. | Không tự chuyển UI hay ghi save. |
| `CrystalGameLoop` | Luật vòng chơi, state, mutation và events. | Không trực tiếp điều khiển TextMeshPro/AudioSource. |
| `CrystalSaveRepository` | Đọc/ghi JSON, revision và hai slot. | Không biết scene hierarchy. |
| `CrystalHudPresenter` | Hiển thị state và nhận nút UI. | Không sở hữu dữ liệu HP. |
| `CrystalAudioPresenter` | Chọn clip theo cue, mute. | Không quyết định luật thắng/thua. |

Cách phân vai này làm **test dễ hơn**: có thể kiểm game loop và save với những input cố định, rồi kiểm riêng input/UI/audio trên Player.

## 3. Cấu trúc scene và các điều kiện đầu vào

~~~text
SCN_CrystalCave
├── GameRoot                    (CrystalGameLoop)
├── Player                      (Rigidbody2D, CircleCollider2D, PlayerMovement2D)
│   └── Visual                  (SpriteRenderer)
├── Spawn                       (Transform)
├── Environment
│   ├── Walls                   (Collider2D; không phải trigger)
│   ├── Crystal_01              (CircleCollider2D IsTrigger, CrystalPickup id=1)
│   ├── Crystal_02              (CrystalPickup id=2)
│   ├── Crystal_03              (CrystalPickup id=3)
│   ├── Crystal_04              (CrystalPickup id=4)
│   ├── Crystal_05              (CrystalPickup id=5)
│   ├── Spike                   (BoxCollider2D IsTrigger, SpikeHazard)
│   └── ExitGate                (BoxCollider2D IsTrigger, ExitGate)
├── AudioRoot                   (2 AudioSources, CrystalAudioPresenter)
├── Canvas                      (CanvasScaler, GraphicRaycaster)
│   ├── MenuPanel               (New/Continue)
│   ├── HudPanel                (HP/Crystals/Pause)
│   ├── PausePanel              (Resume/Menu)
│   ├── ResultPanel             (ResultText/Replay/Menu)
│   └── CommonStrip             (MuteButton/MuteText/WarningText)
└── EventSystem                 (InputSystemUIInputModule)
~~~

### Thiết lập 2D

- `Player`: `Rigidbody2D` loại Dynamic, `Gravity Scale=0`, `Freeze Rotation Z`, một `CircleCollider2D` **không phải trigger**.
- `CrystalPickup`/`SpikeHazard`/`ExitGate`: colliders **Is Trigger=true**, không cần mỗi item có Rigidbody2D vì Player có Rigidbody2D.
- Player bắt đầu ở `Spawn` **ngoài vùng trigger và ngoài tường**.
- Cấu hình Physics2D Layer Collision Matrix để Player tương tác đúng với Crystal/Hazard/Exit/Wall.
- Camera dùng Orthographic, nhìn từ trên xuống. UI dùng uGUI Canvas + TextMeshPro; game logic độc lập độ phân giải.
- Trong bước lab, mỗi player có **một collider**. Nếu prefab dùng nhiều colliders thì phải có dedupe theo target/contact; không suy `OnTriggerEnter2D` luôn xảy ra một lần/nhân vật.
- Chỉ một `CrystalGameLoop` trong scene; các script tham chiếu đến instance này qua Inspector, **không** gọi `FindObjectOfType` từng frame.

### Input System

Ví dụ chọn **Input System package** `com.unity.inputsystem`, **Active Input Handling = Input System Package (New)** hoặc **Both** theo project. UI EventSystem dùng `InputSystemUIInputModule`. Player dùng cách đọc thiết bị trực tiếp cho lab một màn; project sản xuất có remapping/accessibility nên chuyển sang **Input Actions**, control schemes và PlayerInput.

Nguồn: [Unity Input System manual](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/index.html), [Reading devices directly](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/ReadingDevices.html).

## 4. Hợp đồng gameplay và kết quả có thể kiểm

Ví dụ diễn biến khi người chơi không mất HP:

| Bước | HP | Pha lê | Active run | State |
| --- | ---: | ---: | --- | --- |
| Vào Menu lần đầu | 3 | 0/5 | Chưa | Menu |
| New Run | 3 | 0/5 | Có | Playing |
| Nhặt ID 1 | 3 | 1/5 | Có | Playing |
| Nhặt lại ID 1 | 3 | 1/5 | Có | Playing |
| Vào bẫy một lượt | 2 | 1/5 | Có | Playing |
| Pause → thoát ứng dụng | 2 | 1/5 | Có | Paused trước khi thoát |
| Mở lại → Continue | 2 | 1/5 | Có | Playing |
| Nhặt các ID 2–5 | 2 | 5/5 | Có | Playing |
| Chạm cổng | 2 | 5/5 | Không | Won |
| Play Again | 3 | 0/5 | Có | Playing |

Khi Continue, **pha lê ID 1 vẫn ẩn**, nhưng nhân vật xuất hiện tại Spawn. Đây là **checkpoint tiến trình**, không phải khôi phục chính xác vật lý/vị trí frame cuối.

Nếu HP về **0** trước khi đủ pha lê, state chuyển sang Lost; nút Retry mở lượt mới. Nếu người chơi chạm ExitGate khi chỉ có 4/5, **không thắng** và HUD vẫn thông báo còn một viên.

## 5. Save schema: dữ liệu nhỏ, version rõ và không ghi đè mù

Tạo `CrystalSaveData.cs`:

~~~csharp
using System;

[Serializable]
public sealed class CrystalSaveData
{
    public int schemaVersion = 1;
    public string levelId = "crystal-cave-01";
    public long revision;

    public bool hasActiveRun;
    public int health = 3;
    public string collectedIds = "";

    public int completedRuns;
    public int bestCollected;
    public bool muted;

    // Phát hiện thay đổi/corruption vô ý.
    // KHÔNG phải chữ ký chống gian lận.
    public string checksum = "";
}
~~~

**Quy tắc serialize:**

- `JsonUtility` serialize **fields** của class `[Serializable]`; không serialize trực tiếp `HashSet<int>`, `Dictionary<int,...>` hoặc reference scene.
- `collectedIds` là chuỗi dạng `1,3,5` đã **sắp tăng**, không có ID trùng.
- `schemaVersion=1` để biết cần migration khi đổi cấu trúc về sau.
- `levelId` cố định cho màn này; nếu đổi ID của level hay item ở phiên bản sau, phải có **mapping/migration**, không tự bỏ save cũ.
- `revision` tăng sau mỗi checkpoint được ghi; hai file xen kẽ giúp giữ một snapshot trước đó.
- `checksum` dùng SHA-256 để phát hiện một số hư hại file. **Không có secret key nên người sửa file có thể tính lại hash**; không dùng làm bảo mật cho tiền tệ/IAP.

### Vì sao không lưu mỗi lần `Update()`?

Vòng chơi chỉ đổi tiến trình ở các mốc **nhặt vật phẩm, trúng bẫy, pause, mute, thắng/thua hoặc trả về Menu**. Ghi hàng chục lần/giây tạo I/O và GC thừa, đặc biệt trên mobile. `OnApplicationQuit` **không phải nơi lưu duy nhất**: OS có thể kill ứng dụng mà không gọi đầy đủ callback.

## 6. Hai slot save A/B và kiểm chứng trước khi nạp

Dùng hai file `slotA.json` và `slotB.json` trong một thư mục con của `Application.persistentDataPath`.

~~~text
CrystalLoop/
├── slotA.json          ← revision lẻ
├── slotB.json          ← revision chẵn
└── *.tmp               ← file tạm của lượt đang ghi nếu bị gián đoạn
~~~

### 6.1. Quy tắc của kho lưu

1. Khi load, đọc **cả hai** file nếu tồn tại, kiểm schema, checksum và revision.
2. Nếu cả hai hợp lệ, chọn file có **revision lớn nhất**.
3. Nếu **một file hỏng hoặc còn file .tmp chưa giải quyết**, không âm thầm tạo save mới rồi overwrite. Trả trạng thái **NeedsRecovery** và để dữ liệu ở **read-only** chờ xử lý.
4. Nếu không có slot và không có file tạm, coi là **Fresh install**.
5. Mỗi lượt ghi chỉ thay **một slot**; slot đối diện còn là bản trước.
6. Khi không thể ghi, chặn chơi tiếp để tránh người chơi tin rằng tiến trình đã được lưu.

### 6.2. C# — CrystalSaveRepository.cs

~~~csharp
using System;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

public enum CrystalLoadState
{
    Fresh,
    Loaded,
    NeedsRecovery
}

public sealed class CrystalSaveRepository
{
    private readonly string directory;
    private readonly string slotA;
    private readonly string slotB;

    public CrystalSaveRepository(string persistentRoot)
    {
        directory = Path.Combine(
            persistentRoot, "CrystalLoop");

        slotA = Path.Combine(directory, "slotA.json");
        slotB = Path.Combine(directory, "slotB.json");
    }

    public CrystalLoadState Load(
        out CrystalSaveData result,
        out string diagnosis)
    {
        result = null;
        diagnosis = "";

        bool existsA = File.Exists(slotA);
        bool existsB = File.Exists(slotB);

        bool tmpExists =
            File.Exists(slotA + ".tmp") ||
            File.Exists(slotB + ".tmp");

        if (!existsA && !existsB && !tmpExists)
            return CrystalLoadState.Fresh;

        bool validA = TryRead(slotA, out CrystalSaveData a);
        bool validB = TryRead(slotB, out CrystalSaveData b);

        if (validA && validB && a.revision == b.revision)
        {
            diagnosis = "Two slots have same revision";
            return CrystalLoadState.NeedsRecovery;
        }

        if (validA && (!validB || a.revision > b.revision))
            result = a;
        else if (validB)
            result = b;

        if (tmpExists ||
            (existsA && !validA) ||
            (existsB && !validB) ||
            result == null)
        {
            diagnosis =
                "Interrupted/corrupt save; preserve files";
            return CrystalLoadState.NeedsRecovery;
        }

        return CrystalLoadState.Loaded;
    }

    public bool TryWrite(
        CrystalSaveData model,
        out string diagnosis)
    {
        diagnosis = "";

        if (model == null)
        {
            diagnosis = "Missing save model";
            return false;
        }

        long oldRevision = model.revision;
        string oldChecksum = model.checksum;

        try
        {
            Directory.CreateDirectory(directory);

            model.revision = checked(oldRevision + 1);
            model.checksum = ComputeChecksum(model);

            string slot = model.revision % 2 == 1
                ? slotA : slotB;

            string temporary = slot + ".tmp";
            byte[] bytes = Encoding.UTF8.GetBytes(
                JsonUtility.ToJson(model));

            using (var stream = new FileStream(
                temporary,
                FileMode.Create,
                FileAccess.Write,
                FileShare.None))
            {
                stream.Write(bytes, 0, bytes.Length);
                stream.Flush(true);
            }

            // Chỉ thay một slot: slot còn lại vẫn
            // là snapshot hợp lệ trước đó.
            // KHÔNG tuyên bố rename atomic trên mọi OS.
            if (File.Exists(slot))
                File.Delete(slot);

            File.Move(temporary, slot);
            return true;
        }
        catch (Exception ex)
        {
            model.revision = oldRevision;
            model.checksum = oldChecksum;

            // Không xóa file tạm khi lỗi: giữ
            // bằng chứng để cứu dữ liệu.
            diagnosis = "Save failed: " +
                ex.GetType().Name;
            return false;
        }
    }

    private static bool TryRead(
        string path,
        out CrystalSaveData data)
    {
        data = null;

        if (!File.Exists(path))
            return false;

        try
        {
            string json = File.ReadAllText(
                path, Encoding.UTF8);

            CrystalSaveData candidate =
                JsonUtility.FromJson<CrystalSaveData>(json);

            if (candidate == null ||
                candidate.schemaVersion != 1 ||
                candidate.revision <= 0 ||
                string.IsNullOrEmpty(candidate.levelId) ||
                candidate.health < 0 ||
                candidate.health > 1000 ||
                candidate.completedRuns < 0 ||
                candidate.bestCollected < 0 ||
                candidate.collectedIds == null)
                return false;

            string expected = ComputeChecksum(candidate);

            if (!string.Equals(
                expected,
                candidate.checksum,
                StringComparison.Ordinal))
                return false;

            data = candidate;
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }

    private static string ComputeChecksum(
        CrystalSaveData data)
    {
        CultureInfo c = CultureInfo.InvariantCulture;

        string canonical = string.Join("|",
            data.schemaVersion.ToString(c),
            data.levelId,
            data.revision.ToString(c),
            data.hasActiveRun ? "1" : "0",
            data.health.ToString(c),
            data.collectedIds ?? "",
            data.completedRuns.ToString(c),
            data.bestCollected.ToString(c),
            data.muted ? "1" : "0");

        using (SHA256 sha = SHA256.Create())
        {
            byte[] digest = sha.ComputeHash(
                Encoding.UTF8.GetBytes(canonical));

            return BitConverter.ToString(digest)
                .Replace("-", "");
        }
    }
}
~~~

### 6.3. Giới hạn quan trọng của ví dụ

- **File.Replace, File.Move, File.Delete và flush semantics khác nhau giữa filesystem/platform.** Mẫu cố giữ slot còn lại nguyên vẹn và kiểm .tmp, nhưng **không tuyên bố transaction/durability tuyệt đối** khi mất điện hoặc storage lỗi.
- Sau 1 checkpoint chỉ có một slot; nếu lần ghi đầu bị ngắt, **chưa có snapshot trước để cứu**. Test đúng tình huống này.
- Nếu có slot mới hỏng và slot cũ hợp lệ, repository trả `NeedsRecovery` chứ **không** lặng lẽ chọn slot cũ rồi cho ghi tiếp: còn có thể mất checkpoint cuối.
- `Checksum` không chống chỉnh sửa có chủ đích. Với giao dịch tiền/item premium, dùng backend-authoritative transactions và account verification.
- `Application.persistentDataPath` **không phải backup cloud**; người dùng có thể xóa data/uninstall, một số platform có giới hạn đặc thù. Thay Bundle Identifier/package ID có thể đổi đường dẫn truy cập.
- Trên **WebGL**, persistent data liên quan IDBFS/browser storage và đồng bộ xuống IndexedDB cần cơ chế/test riêng. File I/O sync của ví dụ hướng tới **desktop/mobile Player**, chưa hứa hỗ trợ WebGL bền vững.
- Save schema mới phải có **migration được kiểm từ schema cũ**, không sửa trực tiếp checksum hay dùng `JsonUtility.FromJson` rồi bỏ qua field validation.

Nguồn: [Application.persistentDataPath](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-persistentDataPath.html), [JsonUtility.FromJson](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/JsonUtility.FromJson.html).

## 7. Snapshot và sự kiện vòng chơi

Tránh để Presenter tự truy cập hàng loạt private fields của game loop. Tạo một **snapshot bất biến** để render giao diện.

### CrystalLoopTypes.cs

~~~csharp
using System;

public enum CrystalLoopPhase
{
    Menu,
    Playing,
    Paused,
    Won,
    Lost
}

public enum CrystalCue
{
    Collect,
    Hurt,
    Win,
    Lose
}

public readonly struct CrystalLoopView
{
    public readonly CrystalLoopPhase Phase;
    public readonly int Health;
    public readonly int MaxHealth;
    public readonly int Collected;
    public readonly int Required;
    public readonly int CompletedRuns;
    public readonly int BestCollected;
    public readonly bool CanContinue;
    public readonly bool Muted;
    public readonly bool SaveBlocked;
    public readonly string SaveProblem;

    public CrystalLoopView(
        CrystalLoopPhase phase,
        int health,
        int maxHealth,
        int collected,
        int required,
        int completedRuns,
        int bestCollected,
        bool canContinue,
        bool muted,
        bool saveBlocked,
        string saveProblem)
    {
        Phase = phase;
        Health = health;
        MaxHealth = maxHealth;
        Collected = collected;
        Required = required;
        CompletedRuns = completedRuns;
        BestCollected = bestCollected;
        CanContinue = canContinue;
        Muted = muted;
        SaveBlocked = saveBlocked;
        SaveProblem = saveProblem;
    }
}
~~~

Hai event do game loop sở hữu:

~~~csharp
public event Action<CrystalLoopView> Changed;
public event Action<CrystalCue> CueRaised;
~~~

- `Changed` chỉ phát khi state, HP, vật phẩm, mute hoặc lỗi save đổi; view vẫn phải **đọc snapshot ngay khi subscribe**.
- `CueRaised` phát khi một sự kiện gameplay thành công cần âm; Audio không cần biết cách tính HP.
- Không serialize event/delegate vào JSON. Subscription thuộc **vòng đời scene/MonoBehaviour**, phải unsubscribe khi đối tượng bị hủy.

## 8. Game loop — nơi duy nhất thay đổi tiến trình

Tạo `CrystalGameLoop.cs` trên `GameRoot`. Gán `playerBody`, `spawnPoint` và đúng **5** `CrystalPickup` ở Inspector. Mẫu dùng **một level ID cố định**; khi chuyển sang nhiều màn, tách repository/level data và migration rõ ràng.

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class CrystalGameLoop : MonoBehaviour
{
    private const string LevelId = "crystal-cave-01";

    [SerializeField, Min(1)] private int maxHealth = 3;
    [SerializeField] private Rigidbody2D playerBody;
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private CrystalPickup[] pickups;

    private readonly Dictionary<int, CrystalPickup>
        pickupById = new Dictionary<int, CrystalPickup>();

    private readonly HashSet<int> collected =
        new HashSet<int>();

    private CrystalSaveRepository repository;
    private CrystalSaveData data;
    private CrystalLoopPhase phase = CrystalLoopPhase.Menu;

    private bool saveBlocked;
    private string saveProblem = "";

    public event Action<CrystalLoopView> Changed;
    public event Action<CrystalCue> CueRaised;

    public bool IsPlaying =>
        phase == CrystalLoopPhase.Playing && !saveBlocked;

    public CrystalLoopView Snapshot => new CrystalLoopView(
        phase,
        data == null ? 0 : data.health,
        maxHealth,
        collected.Count,
        pickupById.Count,
        data == null ? 0 : data.completedRuns,
        data == null ? 0 : data.bestCollected,
        data != null && data.hasActiveRun && !saveBlocked,
        data != null && data.muted,
        saveBlocked,
        saveProblem);

    private void Awake()
    {
        Time.timeScale = 1f;
        data = new CrystalSaveData
        {
            levelId = LevelId,
            health = maxHealth
        };

        if (playerBody == null || spawnPoint == null ||
            pickups == null || pickups.Length == 0)
        {
            Block("Scene references missing");
            return;
        }

        foreach (CrystalPickup pickup in pickups)
        {
            if (pickup == null ||
                pickupById.ContainsKey(pickup.Id))
            {
                Block("Missing or duplicate Crystal ID");
                return;
            }

            pickupById.Add(pickup.Id, pickup);
        }

        string root = Application.persistentDataPath;

        if (string.IsNullOrEmpty(root))
        {
            Block("No supported persistentDataPath");
            return;
        }

        repository = new CrystalSaveRepository(root);

        CrystalLoadState state = repository.Load(
            out CrystalSaveData loaded,
            out string diagnosis);

        if (state == CrystalLoadState.Loaded)
        {
            if (!ValidateAndRestore(loaded))
                Block("Save level/IDs/HP incompatible");
        }
        else if (state == CrystalLoadState.NeedsRecovery)
        {
            // Không ghi đè file cũ; sao lưu trước
            // khi quyết định phục hồi.
            Block(diagnosis);
        }

        ApplyPickupVisuals();
    }

    private bool ValidateAndRestore(CrystalSaveData saved)
    {
        if (saved == null ||
            saved.levelId != LevelId ||
            saved.health > maxHealth ||
            (saved.hasActiveRun && saved.health <= 0) ||
            saved.bestCollected > pickupById.Count)
            return false;

        var restored = new HashSet<int>();

        if (!string.IsNullOrEmpty(saved.collectedIds))
        {
            string[] tokens = saved.collectedIds.Split(',');

            foreach (string token in tokens)
            {
                if (!int.TryParse(token, out int id) ||
                    !pickupById.ContainsKey(id) ||
                    !restored.Add(id))
                    return false;
            }
        }

        data = saved;
        collected.Clear();

        foreach (int id in restored)
            collected.Add(id);

        return true;
    }

    private void ApplyPickupVisuals()
    {
        foreach (var entry in pickupById)
            entry.Value.SetCollected(
                collected.Contains(entry.Key));
    }

    private void ResetPlayerToSpawn()
    {
        playerBody.linearVelocity = Vector2.zero;
        playerBody.angularVelocity = 0f;
        playerBody.position = spawnPoint.position;
    }

    private void Block(string diagnosis)
    {
        saveBlocked = true;
        saveProblem = diagnosis;
        Debug.LogError("CrystalLoop: " + diagnosis, this);
    }

    private bool Persist()
    {
        if (saveBlocked || repository == null)
            return false;

        var sorted = new List<int>(collected);
        sorted.Sort();
        data.collectedIds = string.Join(",", sorted);

        if (repository.TryWrite(
            data, out string diagnosis))
            return true;

        Block(diagnosis);
        phase = CrystalLoopPhase.Paused;
        Time.timeScale = 0f;
        return false;
    }

    private void Publish()
    {
        Changed?.Invoke(Snapshot);
    }

    public void NewRun()
    {
        if (saveBlocked)
            return;

        Time.timeScale = 1f;
        collected.Clear();

        data.health = maxHealth;
        data.hasActiveRun = true;

        ApplyPickupVisuals();
        ResetPlayerToSpawn();

        phase = CrystalLoopPhase.Playing;

        if (!Persist())
        {
            Publish();
            return;
        }

        Publish();
    }

    public void ContinueRun()
    {
        if (saveBlocked || !data.hasActiveRun)
            return;

        ResetPlayerToSpawn();
        ApplyPickupVisuals();

        Time.timeScale = 1f;
        phase = CrystalLoopPhase.Playing;
        Publish();
    }

    public void PauseRun()
    {
        if (!IsPlaying)
            return;

        phase = CrystalLoopPhase.Paused;
        Persist();

        Time.timeScale = 0f;
        Publish();
    }

    public void ResumeRun()
    {
        if (saveBlocked ||
            phase != CrystalLoopPhase.Paused)
            return;

        Time.timeScale = 1f;
        phase = CrystalLoopPhase.Playing;
        Publish();
    }

    public void ReturnToMenu()
    {
        if (phase == CrystalLoopPhase.Playing)
            Persist();

        Time.timeScale = 1f;
        phase = CrystalLoopPhase.Menu;
        Publish();
    }

    public void ToggleMuted()
    {
        if (saveBlocked)
            return;

        data.muted = !data.muted;
        Persist();
        Publish();
    }

    public void TryCollect(CrystalPickup pickup)
    {
        if (!IsPlaying || pickup == null ||
            !pickupById.TryGetValue(
                pickup.Id, out CrystalPickup registered) ||
            registered != pickup ||
            !collected.Add(pickup.Id))
            return;

        pickup.SetCollected(true);
        data.bestCollected = Mathf.Max(
            data.bestCollected, collected.Count);

        if (!Persist())
        {
            Publish();
            return;
        }

        Publish();
        CueRaised?.Invoke(CrystalCue.Collect);
    }

    public void TryTakeDamage(int amount)
    {
        if (!IsPlaying || amount <= 0)
            return;

        data.health = Mathf.Max(
            0, data.health - amount);

        bool lost = data.health == 0;

        if (lost)
        {
            data.hasActiveRun = false;
            phase = CrystalLoopPhase.Lost;
        }

        if (!Persist())
        {
            Publish();
            return;
        }

        Publish();
        CueRaised?.Invoke(
            lost ? CrystalCue.Lose : CrystalCue.Hurt);
    }

    public void TryFinish()
    {
        if (!IsPlaying ||
            collected.Count != pickupById.Count)
            return;

        data.hasActiveRun = false;
        data.completedRuns++;
        phase = CrystalLoopPhase.Won;

        if (!Persist())
        {
            Publish();
            return;
        }

        Publish();
        CueRaised?.Invoke(CrystalCue.Win);
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused && IsPlaying)
            PauseRun();
    }

    private void OnDestroy()
    {
        // Demo chỉ có một scene.
        Time.timeScale = 1f;
    }
}
~~~

### Phân tích các ranh giới quan trọng

1. **Có một chủ sở hữu dữ liệu:** `CrystalGameLoop`; các trigger không tự viết file.
2. **ID là hợp đồng của level:** thay ID 1 thành 7 trong bản cập nhật mà không migration sẽ khiến saved ID 1 không tìm thấy; code **chặn ghi** thay vì tự xóa.
3. `HashSet.Add` trả false nếu ID đã có, do đó một viên không cộng hai lần nếu physics callback bị lặp.
4. `TryFinish` yêu cầu **5/5** trước khi đổi state; nhặt đủ pha lê **chưa tự động thắng** nếu chưa chạm cổng.
5. `NewRun` reset HP/IDs nhưng **giữ** số lần hoàn thành, thành tích tốt nhất và mute.
6. `ContinueRun` dùng snapshot đã load, **không tạo save mới** chỉ vì bấm Continue.
7. `ReturnToMenu` khi đang Playing lưu trước khi đổi Menu; khi Paused đã có checkpoint.
8. `OnApplicationPause(true)` gửi yêu cầu checkpoint nếu đang Playing; không phụ thuộc `OnApplicationQuit`.
9. Nếu ghi thất bại, `Persist` chuyển sang Paused và `saveBlocked=true`; game không cho tiếp tục tăng tiến trình với giả định sai rằng file đã lưu.
10. Một hồ sơ không thể kiểm chứng **không được overwrite tự động**. Bản thực tế phải có UI/quy trình hỗ trợ backup/restore được kiểm quyền trước khi cho tạo hồ sơ mới.
11. Code demo chỉ có một màn và không có live server. Với IAP/economy/multiplayer, dùng server-authoritative ledger và conflict resolution thay vì file JSON client làm nguồn sự thật.

**Điểm cần biết về `Time.timeScale=0`:** nó dừng các bước `FixedUpdate` mô phỏng vật lý mặc định, nhưng `Update` và UI vẫn hoạt động; Audio DSP có chính sách riêng. Vì vậy `IsPlaying` vẫn phải bảo vệ mọi đường thay đổi gameplay.

## 9. C# PlayerMovement2D — Input System và Rigidbody2D

Tạo `PlayerMovement2D.cs` trên Player. Mẫu đọc thiết bị trực tiếp vì project lab chỉ có một người điều khiển. Không dùng `Input.GetAxisRaw` khi project chỉ kích hoạt Input System mới.

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class PlayerMovement2D : MonoBehaviour
{
    [SerializeField] private CrystalGameLoop loop;
    [SerializeField, Min(0f)] private float speed = 4f;

    private Rigidbody2D body;
    private Vector2 direction;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    private void Update()
    {
        Keyboard keyboard = Keyboard.current;
        Gamepad pad = Gamepad.current;

        if (keyboard != null &&
            keyboard.escapeKey.wasPressedThisFrame)
        {
            if (loop.IsPlaying)
                loop.PauseRun();
            else
                loop.ResumeRun();
        }

        if (pad != null &&
            pad.startButton.wasPressedThisFrame)
        {
            if (loop.IsPlaying)
                loop.PauseRun();
            else
                loop.ResumeRun();
        }

        if (!loop.IsPlaying)
        {
            direction = Vector2.zero;
            return;
        }

        Vector2 fromKeys = Vector2.zero;

        if (keyboard != null)
        {
            if (keyboard.aKey.isPressed ||
                keyboard.leftArrowKey.isPressed)
                fromKeys.x -= 1f;

            if (keyboard.dKey.isPressed ||
                keyboard.rightArrowKey.isPressed)
                fromKeys.x += 1f;

            if (keyboard.sKey.isPressed ||
                keyboard.downArrowKey.isPressed)
                fromKeys.y -= 1f;

            if (keyboard.wKey.isPressed ||
                keyboard.upArrowKey.isPressed)
                fromKeys.y += 1f;
        }

        Vector2 fromPad = pad == null
            ? Vector2.zero
            : pad.leftStick.ReadValue();

        direction = fromPad.sqrMagnitude > 0.04f
            ? fromPad
            : fromKeys;

        direction = Vector2.ClampMagnitude(
            direction, 1f);
    }

    private void FixedUpdate()
    {
        if (!loop.IsPlaying)
            return;

        body.MovePosition(
            body.position +
            direction * speed * Time.fixedDeltaTime);
    }
}
~~~

- `Update` đọc input một lần mỗi khung hình; `FixedUpdate` di chuyển Rigidbody2D trong physics tick.
- `MovePosition` dành cho Rigidbody2D tương tác vật lý; không dùng `transform.Translate` xuyên collider mỗi frame.
- `ClampMagnitude(1)` tránh di chuyển chéo nhanh hơn trục chính.
- `Escape`/Gamepad Start là lệnh tạm dừng; nút Pause/Resume trên UI cũng gọi đúng `CrystalGameLoop`.
- Trên mobile, có thể thêm `OnScreenStick` trỏ đến `<Gamepad>/leftStick` và điều khiển UI tương ứng; phải kiểm thực tế các virtual devices và control scheme.
- Cách đọc trực tiếp chưa hỗ trợ rebinding/local multiplayer tốt như **Input Actions**. Khi mở rộng game, chuyển điều khiển sang asset `InputActionAsset`/`PlayerInput`, giữ giao diện của `CrystalGameLoop` không đổi.

Nguồn: [Rigidbody2D.MovePosition](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Rigidbody2D.MovePosition.html), [Input System read devices](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/ReadingDevices.html).

## 10. C# CrystalPickup, SpikeHazard và ExitGate

Mỗi script đặt trên **chính GameObject chứa Collider2D trigger**, nối trường `loop` bằng Inspector.

### CrystalPickup.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class CrystalPickup : MonoBehaviour
{
    [SerializeField, Min(1)] private int crystalId;
    [SerializeField] private CrystalGameLoop loop;

    public int Id => crystalId;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (other.GetComponentInParent<PlayerMovement2D>()
            == null)
            return;

        loop.TryCollect(this);
    }

    public void SetCollected(bool value)
    {
        gameObject.SetActive(!value);
    }
}
~~~

### SpikeHazard.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class SpikeHazard : MonoBehaviour
{
    [SerializeField] private CrystalGameLoop loop;
    [SerializeField, Min(1)] private int damage = 1;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (other.GetComponentInParent<PlayerMovement2D>()
            != null)
            loop.TryTakeDamage(damage);
    }
}
~~~

### ExitGate.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class ExitGate : MonoBehaviour
{
    [SerializeField] private CrystalGameLoop loop;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (other.GetComponentInParent<PlayerMovement2D>()
            != null)
            loop.TryFinish();
    }
}
~~~

**Những giới hạn phải kiểm bằng Player thật:**

- `OnTriggerEnter2D` phụ thuộc Rigidbody2D/Collider2D/Layer Matrix; không dùng Collider 3D rồi mong callback 2D chạy.
- Script cho bẫy dùng **một collider Player**. Nếu actor có nhiều colliders, xử lý **một contact per actor** hoặc i-frames riêng để tránh bị trừ hai lần.
- Khi đã thua/thắng/Paused, GameLoop từ chối item/hazard/exit; trigger vẫn có thể gọi nhưng không làm thay đổi state.
- Vừa nhặt viên cuối cùng vừa đi xuyên cổng có thể khiến Exit event được xử lý **trước** Crystal event trong một physics step. Trong trường hợp đó, người chơi cần **rời cổng rồi vào lại** hoặc game cần thiết kế kiểm tra khi complete collection (quy tắc này phải được quyết định rõ).
- `SetActive(false)` làm ẩn sprite và collider của pha lê đã nhặt, nên hồi phục checkpoint cần đưa active state đúng từ tập ID.
- Mỗi crystal ID phải **không trùng**; không dùng `GetInstanceID` vì không phải ID bền giữa các lần mở game.

## 11. HUD theo sự kiện, không đọc HP mỗi frame

Giao diện có các nhóm panel và thành phần sau:

| Thành phần | Reference trong Presenter | Tác dụng |
| --- | --- | --- |
| `MenuPanel` | `menuPanel` | Hiện khi phase Menu. |
| `HudPanel` | `hudPanel` | Hiện trong Playing/Paused. |
| `PausePanel` | `pausePanel` | Hiện khi Paused. |
| `ResultPanel` | `resultPanel` | Hiện trong Won/Lost. |
| Text HP/Pha lê | `hudText` | Hiển thị snapshot. |
| ResultText | `resultText` | Win hoặc Lose, số lần hoàn thành. |
| WarningText | `warningText` | Lỗi load/save đang chặn ghi. |
| Buttons | `new/continue/pause/resume/replay/menu/mute` | Gọi hành động công khai của GameLoop. |

### CrystalHudPresenter.cs

~~~csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class CrystalHudPresenter : MonoBehaviour
{
    [SerializeField] private CrystalGameLoop loop;

    [Header("Panels")]
    [SerializeField] private GameObject menuPanel;
    [SerializeField] private GameObject hudPanel;
    [SerializeField] private GameObject pausePanel;
    [SerializeField] private GameObject resultPanel;

    [Header("Text")]
    [SerializeField] private TMP_Text hudText;
    [SerializeField] private TMP_Text resultText;
    [SerializeField] private TMP_Text muteText;
    [SerializeField] private TMP_Text warningText;

    [Header("Buttons")]
    [SerializeField] private Button newButton;
    [SerializeField] private Button continueButton;
    [SerializeField] private Button pauseButton;
    [SerializeField] private Button resumeButton;
    [SerializeField] private Button replayButton;
    [SerializeField] private Button pauseMenuButton;
    [SerializeField] private Button resultMenuButton;
    [SerializeField] private Button muteButton;

    private void Start()
    {
        newButton.onClick.AddListener(loop.NewRun);
        continueButton.onClick.AddListener(loop.ContinueRun);
        pauseButton.onClick.AddListener(loop.PauseRun);
        resumeButton.onClick.AddListener(loop.ResumeRun);
        replayButton.onClick.AddListener(loop.NewRun);
        pauseMenuButton.onClick.AddListener(loop.ReturnToMenu);
        resultMenuButton.onClick.AddListener(loop.ReturnToMenu);
        muteButton.onClick.AddListener(loop.ToggleMuted);

        loop.Changed += Refresh;

        // Nếu sự kiện đã phát trước khi HUD Start,
        // snapshot vẫn cho màn hiển thị chính xác.
        Refresh(loop.Snapshot);
    }

    private void Refresh(CrystalLoopView state)
    {
        bool playing =
            state.Phase == CrystalLoopPhase.Playing;

        bool paused =
            state.Phase == CrystalLoopPhase.Paused;

        bool finished =
            state.Phase == CrystalLoopPhase.Won ||
            state.Phase == CrystalLoopPhase.Lost;

        menuPanel.SetActive(
            state.Phase == CrystalLoopPhase.Menu);

        hudPanel.SetActive(playing || paused);
        pausePanel.SetActive(paused);
        resultPanel.SetActive(finished);

        hudText.text =
            $"HP {state.Health}/{state.MaxHealth}  " +
            $"| Pha lê {state.Collected}/{state.Required}";

        resultText.text =
            state.Phase == CrystalLoopPhase.Won
                ? "THẮNG! Số lần hoàn thành: " +
                    state.CompletedRuns
                : "THUA! Thử lại để vượt qua màn.";

        muteText.text = state.Muted
            ? "Bật âm"
            : "Tắt âm";

        warningText.text = state.SaveBlocked
            ? "Không thể lưu an toàn: " +
                state.SaveProblem
            : "";

        newButton.interactable = !state.SaveBlocked;
        continueButton.interactable = state.CanContinue;

        pauseButton.interactable =
            playing && !state.SaveBlocked;

        resumeButton.interactable =
            paused && !state.SaveBlocked;

        replayButton.interactable = !state.SaveBlocked;
        muteButton.interactable = !state.SaveBlocked;
    }

    private void OnDestroy()
    {
        if (loop != null)
            loop.Changed -= Refresh;

        if (newButton != null)
            newButton.onClick.RemoveListener(loop.NewRun);
        if (continueButton != null)
            continueButton.onClick.RemoveListener(
                loop.ContinueRun);
        if (pauseButton != null)
            pauseButton.onClick.RemoveListener(loop.PauseRun);
        if (resumeButton != null)
            resumeButton.onClick.RemoveListener(loop.ResumeRun);
        if (replayButton != null)
            replayButton.onClick.RemoveListener(loop.NewRun);
        if (pauseMenuButton != null)
            pauseMenuButton.onClick.RemoveListener(
                loop.ReturnToMenu);
        if (resultMenuButton != null)
            resultMenuButton.onClick.RemoveListener(
                loop.ReturnToMenu);
        if (muteButton != null)
            muteButton.onClick.RemoveListener(loop.ToggleMuted);
    }
}
~~~

### Tại sao snapshot ban đầu quan trọng?

Giả sử `CrystalGameLoop.Awake` đọc được checkpoint HP=2 và đã 1/5 pha lê. `CrystalHudPresenter.Start` xảy ra sau đó. Nếu Presenter **chỉ chờ `Changed` trong tương lai**, UI có thể hiển thị 3/3 và 0/5 từ prefab. Dòng `Refresh(loop.Snapshot)` bảo đảm đồng bộ ngay lúc bind.

**Không có `Update()` trong HUD.** Chỉ các hành động làm đổi state phát event; văn bản được format khi cần. Đối với UI nhiều đối tượng/cấp số liên tục, có thể coalesce thay đổi vào cuối frame nhưng vẫn giữ model làm nguồn sự thật.

**Cấu hình bắt buộc:** đặt `CrystalHudPresenter` trên một Canvas root **luôn active** trong scene. Chỉ bật/tắt các panel con; nếu vô hiệu hóa luôn object chứa Presenter thì subscription/khởi tạo UI cần kiến trúc vòng đời khác.

## 12. Âm thanh theo cue và lưu tùy chọn tắt âm

Tạo một GameObject `AudioRoot` với **hai AudioSource**:

- `musicSource`: Loop=true, Play On Awake=false; gán clip BGM êm.
- `sfxSource`: Play On Awake=false; phát `PlayOneShot` cho collect/hit/win/lose.
- Dùng clip được import đúng, có giấy phép, volume được cân chỉnh; SFX không cần tạo AudioSource mới mỗi lần.
- `CrystalAudioPresenter` nghe `Changed` (mute) và `CueRaised` (tín hiệu gameplay).

### CrystalAudioPresenter.cs

~~~csharp
using UnityEngine;

public sealed class CrystalAudioPresenter : MonoBehaviour
{
    [SerializeField] private CrystalGameLoop loop;
    [SerializeField] private AudioSource musicSource;
    [SerializeField] private AudioSource sfxSource;

    [SerializeField] private AudioClip musicClip;
    [SerializeField] private AudioClip collectClip;
    [SerializeField] private AudioClip hurtClip;
    [SerializeField] private AudioClip winClip;
    [SerializeField] private AudioClip loseClip;

    private void Start()
    {
        musicSource.loop = true;
        musicSource.clip = musicClip;

        if (musicClip != null)
            musicSource.Play();

        loop.Changed += ApplySettings;
        loop.CueRaised += PlayCue;

        ApplySettings(loop.Snapshot);
    }

    private void ApplySettings(CrystalLoopView view)
    {
        musicSource.mute = view.Muted;
        sfxSource.mute = view.Muted;
    }

    private void PlayCue(CrystalCue cue)
    {
        AudioClip clip = null;

        switch (cue)
        {
            case CrystalCue.Collect:
                clip = collectClip;
                break;
            case CrystalCue.Hurt:
                clip = hurtClip;
                break;
            case CrystalCue.Win:
                clip = winClip;
                break;
            case CrystalCue.Lose:
                clip = loseClip;
                break;
        }

        if (clip != null)
            sfxSource.PlayOneShot(clip);
    }

    private void OnDestroy()
    {
        if (loop == null)
            return;

        loop.Changed -= ApplySettings;
        loop.CueRaised -= PlayCue;
    }
}
~~~

**Phân biệt các kênh:**

- `PlayOneShot` phát clip ngắn trên nguồn SFX; không gọi `Stop`/`Play` lại liên tục làm mất tiếng trước đó.
- `AudioSource.mute` giúp demo đơn giản. Sản phẩm lớn nên dùng **AudioMixer** với nhóm Music/SFX/Voice, volume tính theo dB và lưu các mức riêng.
- `Time.timeScale=0` không tự bảo đảm **nhạc cũng tạm dừng**. Ở demo, BGM vẫn có thể chơi trong menu Pause; nếu design muốn giảm âm/pause nhạc, tạo chính sách riêng.
- Gửi cue **sau khi GameLoop chấp nhận sự kiện**; một crystal ID đã nhặt không phát tiếng collect lần thứ hai.
- Âm thanh trên WebGL/browser có thể cần user gesture trước khi hệ thống được phép phát; mobile cần thử focus/headphones/silent-mode theo platform.

Nguồn: [AudioSource.PlayOneShot](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSource.PlayOneShot.html), [Unity Audio Mixer](https://docs.unity3d.com/6000.0/Documentation/Manual/AudioMixer.html).

## 13. Nối tham chiếu Inspector: không bỏ qua bước này

**Trình tự ráp:**

1. Tạo project/scene Unity 6, cài Input System và TextMeshPro (nếu chưa có), để scripts compile.
2. Tạo `GameRoot` gắn `CrystalGameLoop`.
3. Tạo `Player` với Rigidbody2D/Collider2D/`PlayerMovement2D`; kéo `GameRoot` vào `loop`.
4. Tạo `Spawn` trong vùng an toàn, kéo vào `playerSpawn` của GameLoop; kéo Rigidbody2D Player vào `playerBody`.
5. Tạo **5 pha lê**, mỗi pha lê có ID **1–5**, Collider2D Is Trigger và `CrystalPickup`; kéo GameRoot vào từng `loop`.
6. Thêm đủ **5** đối tượng vào array `pickups` của GameLoop; không để phần tử null hoặc duplicate ID.
7. Tạo bẫy/cổng, gắn scripts, Collider2D Is Trigger, kéo GameRoot vào `loop`.
8. Tạo Canvas theo mục 3; dùng các TMP_Text và Button cần thiết. Nút **Mute** nằm ở dải UI luôn active.
9. Gắn `CrystalHudPresenter` lên Canvas root, kéo **đúng từng panel/button/text** vào Inspector.
10. Tạo hai AudioSource, thêm `CrystalAudioPresenter` và gán clip.
11. EventSystem phải có **InputSystemUIInputModule**. Thử click Button bằng mouse; nếu UI không nhận input, kiểm module trước khi nghi game loop.
12. Thêm `SCN_CrystalCave` vào Build Profile Scenes; kiểm hướng Camera, sorting layers và physics.
13. Trong Play Mode, bắt đầu từ Menu, click New Run và ghi chuỗi HP/pha lê.
14. Nếu có compile errors, xử lý trước khi mở QA; không để scene chạy với scripts missing.
15. Lặp lại trên một **Development Player** cùng build target để tìm khác biệt Input/IO/Audio/physics.

### Quy ước tên và trách nhiệm

| Tên biến | Reference phải gán | Lỗi khi bỏ quên |
| --- | --- | --- |
| `CrystalGameLoop.playerBody` | Rigidbody2D root Player. | Bị Block lúc Awake. |
| `CrystalGameLoop.spawnPoint` | Transform Spawn. | Bị Block lúc Awake. |
| `CrystalGameLoop.pickups` | Array đúng 5 CrystalPickup. | 0 item/null/ID trùng → Block. |
| `CrystalPickup.loop` | GameRoot. | NullReference khi va chạm. |
| `SpikeHazard.loop` / `ExitGate.loop` | GameRoot. | Hit/Win không xử lý. |
| `PlayerMovement2D.loop` | GameRoot. | Không di chuyển/logic pause lỗi. |
| `CrystalHudPresenter.*` | Các panel, Button, TMP_Text. | UI lỗi khi Start/Refresh. |
| `CrystalAudioPresenter.*` | Loop/AudioSources/AudioClips. | Không phát BGM/SFX hoặc lỗi. |

**Không cố “sửa” null references bằng `GameObject.Find()` mỗi frame.** Prefab/scene references là phần của bản thiết kế; trong production có thể bổ sung validation `OnValidate` hoặc setup kiểm tự động tại build time.

## 14. Lộ trình test từng hệ rồi tích hợp

### Bước A — Chưa có Save

Chạy Play Mode lần đầu, xây hierarchy, kiểm Physics2D/MovePosition, thu 5 crystal rồi đi vào cổng. Dùng log có tiết chế để ghi `Collected/Health/Phase`, không cần profiler lúc này.

### Bước B — UI

Gắn Presenter, kiểm New/Continue/Pause/Resume/Replay/Menu và giá trị HP/Crystals không sai khi đổi panel. **Presenter không có Update**.

### Bước C — Âm thanh

Gắn AudioPresenter, thử từng cue. Mute khi đang có BGM; đóng và mở app để xác nhận tùy chọn vẫn được lưu. Đừng thêm `AudioListener.pause` nếu chưa thiết kế việc nghe menu click sound khi tạm dừng.

### Bước D — Save

- Mở lần đầu: không có file, New Run tạo **slotA revision 1**.
- Nhặt ID 1: tạo **slotB revision 2**, ID 1 bị ẩn.
- Nhặt ID 2: revision 3 quay lại slotA.
- Pause: tăng revision, lưu HP/IDs.
- Quit/kill sau checkpoint: mở lại, Continue đúng IDs/HP; vị trí về Spawn.
- Nếu tắt source trong lúc đang ghi: có thể còn `*.tmp` và hệ Load trả NeedsRecovery. **Không tự clear data** để “đạt test”.

### Bước E — Device/Build

Chạy trên target device; kiểm camera/UI theo tỷ lệ màn hình, audio focus, input handling, I/O performance, app background/resume, storage. Editor Play Mode chỉ là một lớp test, không đủ để kết luận build release.

## 15. Phân tích đường save/restore bằng số liệu cụ thể

Giả sử lần chơi đầu:

~~~text
T0  Fresh install:
    slotA absent, slotB absent → LoadState.Fresh
    Menu; Continue disabled.

T1  New Run:
    HP 3, collected ""
    Save revision 1 → slotA.

T2  Pick crystal ID 1:
    HP 3, collected "1"
    Save revision 2 → slotB.
    UI: 1/5; collect cue once.

T3  Touch hazard:
    HP 2, collected "1"
    Save revision 3 → slotA.
    UI: HP 2/3; hurt cue.

T4  Pause, close application:
    Save revision 4 → slotB.
    Runtime phase Paused only.

T5  Relaunch:
    Load slotB revision 4.
    Menu; Continue enabled.

T6  Continue:
    HP 2; crystal 1 inactive.
    Player appears at Spawn.
    Game phase Playing; no new revision solely from Continue.

T7  Collect IDs 2,3,4,5:
    HP 2, collected "1,2,3,4,5".
    UI: 5/5.

T8  Enter ExitGate:
    Won, hasActiveRun=false, completedRuns +=1.
    Save new revision, Win cue.

T9  Replay:
    HP=3, collected="".
    CompletedRuns stays incremented.
~~~

Lưu ý: tên `slotA`/`slotB` và revision minh họa đúng theo quy tắc **lẻ/A, chẵn/B**. Các mốc có thể lệch nếu bạn bấm Mute hoặc ReturnToMenu và phát sinh thêm checkpoint; **điều phải giữ là thứ tự revision tăng** và nội dung đúng.

### Khi bấm Continue nhưng save có 2/3 HP

Game **không** tạo lại `health=3` chỉ vì chuyển scene/start. Nó dùng giá trị từ save và các ID pha lê, chỉ reset **vị trí** theo thiết kế. Nếu muốn checkpoint theo tọa độ, phải thêm vùng an toàn/level geometry validation và test restore khi vật cản đã thay đổi.

## 16. Xử lý lỗi lưu tiến trình và nâng phiên bản

| Tình huống | Không nên làm | Hướng xử lý đúng |
| --- | --- | --- |
| `slotA` hỏng, `slotB` tốt. | Chọn B rồi ghi đè A không thông báo. | NeedsRecovery; backup cả file, xác minh mức độ mất tiến trình. |
| Hai slot checksum sai. | Tạo save trắng ngay trong Awake. | Chặn ghi, giữ forensic copy, support/manual recovery. |
| `levelId` đổi sau cập nhật. | Bỏ mọi `collectedIds` cũ. | Viết schema/ID migration được test. |
| Scene thiếu crystal ID 4 mà save có ID 4. | Lặng lẽ bỏ ID đó. | Chặn load và sửa content/migration. |
| Hết dung lượng đĩa. | Vẫn cho tiếp tục nhặt mà không cảnh báo. | Pause + error; hướng người chơi giải phóng dung lượng và phục hồi có kiểm soát. |
| Mobile bị kill trước OnApplicationQuit. | Chỉ lưu khi Quit. | Save theo event + OnApplicationPause; test kill thật. |
| Cài đè bản mới. | Uninstall/reinstall để kiểm upgrade. | Cài **đè đúng package/signature**, giữ dữ liệu cũ. |
| Người chơi xóa app/data. | Hứa local file luôn còn. | Giải thích giới hạn local storage; cần cloud/account backup nếu sản phẩm yêu cầu. |
| Muốn giảm giật do file IO. | Ghi JSON mỗi frame. | Event checkpoint, profile write latency; xem xét background IO theo ownership an toàn. |
| Hồ sơ có currency/IAP. | Tin giá trị JSON client. | Server-authoritative ledger, receipts, idempotency và anti-tamper phù hợp. |

**Mẫu hai slot không phải database.** Khi sản phẩm có nhiều màn, cloud sync, account, offline conflict, giao dịch và dung lượng lớn, hãy thiết kế format, migration, checksum/authentication và chính sách durability tương ứng. Không dùng lớp `CrystalSaveRepository` làm hệ thống production nguyên trạng mà không thử crash/recovery.

### Phiên bản mới thêm dữ liệu

Nếu v1 có `schemaVersion=1`, v2 thêm `selectedSkinId`:

1. Viết `MigrateV1ToV2` **trong bộ nhớ**, không overwrite trực tiếp trước khi validate.
2. Bảo tồn HP, IDs, completedRuns và muted.
3. Gán default cho `selectedSkinId` nếu chưa tồn tại.
4. Ghi lại ở schema v2 theo quy trình hai slot/migration được kiểm.
5. Chạy test **v1→v2**, v2 fresh, schema không hỗ trợ và app kill giữa migration.
6. Chỉ bật cập nhật cho tất cả khi không có mất tiến trình.

**Không tự đổi `schemaVersion=1` sang 2 trong sample rồi tuyên bố migration đã xong.** Bài dừng ở schema 1, dùng ví dụ trên để hướng dẫn cách mở rộng.

## 17. Hiệu năng và trải nghiệm người chơi

### 17.1. Ngân sách minh họa

Nếu game hướng tới 60 FPS:

\[
1000/60 \approx 16{,}67\ \text{ms/frame}.
\]

Đây là **ngân sách tổng** cho CPU, GPU và trình bày frame, không phải “CPU có 16,67 ms cộng thêm GPU 16,67 ms” theo phép cộng đơn giản.

| Thành phần | Rủi ro hiệu năng | Cách kiểm |
| --- | --- | --- |
| Physics2D trigger | Nhiều colliders/multi-hit, sai layer matrix. | Physics Profiler, FixedUpdate callbacks, test Player. |
| UI cập nhật liên tục | TMP format/Canvas rebuild, GC. | `Changed` events, Unity UI Profiler. |
| Âm SFX | Tạo AudioSource liên tục, voice limit, clip load. | Dùng nguồn SFX reuse/PlayOneShot, Audio Profiler. |
| JSON save | Alloc/IO hitch khi ghi, đặc biệt storage chậm. | Ghi event, đo CPU/GC/write latency trên device. |
| SHA-256 checksum | Tạo byte array/hash tại mỗi checkpoint. | Nhỏ cho lab, profile khi save lớn/frequent. |
| Input System | Input event/control scheme và UI module cấu hình sai. | Kiểm input delay, gamepad/mobile touch. |
| Scene loads | Asset spikes và UI reset. | Unity Profiler, async loading/pool nếu mở rộng. |

**Không quy lỗi frame time tăng về nhiệt độ** nếu không có số liệu OS/thermal state. Giữ cùng scene, đường di chuyển, render resolution, ánh sáng, device/build variants và phiên đo.

### 17.2. Feedback không chỉ bằng âm thanh

Nếu người chơi tắt âm hoặc có vấn đề nghe:

- HUD số HP/pha lê phải luôn rõ.
- VFX khi nhặt/hit nên vừa đủ và hỗ trợ tùy chọn **Reduce Motion** khi game cần.
- Màu sắc phải có bổ trợ bằng số, biểu tượng hoặc nhãn.
- Nút Pause/Mute đủ kích thước tap target, an toàn với **Safe Area** trên điện thoại.
- Input hỗ trợ keyboard/gamepad, nếu mobile có on-screen controls và không che HUD.

### 17.3. Game audio khi pause/background

Một app có thể chạy BGM khi menu Pause, hoặc hạ âm theo AudioMixer snapshot. Chọn chính sách thống nhất:

| State | Đề xuất UX | Lưu ý |
| --- | --- | --- |
| Menu | Nhạc nền nhẹ. | Sau user gesture nếu target WebGL. |
| Playing | Music + SFX. | Nhiều SFX cần limiter/group volume. |
| Paused | Nhạc tiếp tục nhỏ hoặc tạm dừng theo design. | `Time.timeScale=0` không tự pause AudioSource. |
| Background | Tôn trọng audio focus và OS policy. | Test trên iOS/Android thật. |
| Muted | Không phát audible music/SFX. | Mute persisted; UI vẫn có text feedback. |

## 18. Ma trận kiểm thử tổng hợp 26 tình huống

| ID | Setup / tác động | Điều kiện PASS |
| --- | --- | --- |
| **G01** | Fresh install không slot. | Menu hiện, Continue disabled, không ghi save tự động. |
| **G02** | Bấm New Run. | HP=3, 0/5, checkpoint revision 1. |
| **G03** | Nhặt crystal ID=1. | UI 1/5, item ẩn, collect SFX một lần. |
| **G04** | Trigger ID=1 gọi lần nữa. | Không cộng hai lần, không lặp SFX/checkpoint. |
| **G05** | Nhặt ID=2, rồi đi vào bẫy. | HP giảm 3→2, Hurt cue, save đúng. |
| **G06** | Đứng trong bẫy nhiều physics ticks. | Một collider chỉ bị trừ theo mỗi lần vào; không gọi OnTriggerStay damage. |
| **G07** | Nhặt 4/5, vào ExitGate. | Không Won; HUD vẫn báo 4/5. |
| **G08** | Nhặt 5/5, rời và vào ExitGate. | Won, runActive=false, Win SFX, completedRuns+1. |
| **G09** | Nhận damage từ 1 HP. | Lost, HP=0, no active run, Lose SFX. |
| **G10** | Replay sau Won/Lost. | Reset HP/IDs, giữ best/completed/mute. |
| **G11** | Pause bằng UI. | `Time.timeScale=0`, PausePanel hiện, checkpoint. |
| **G12** | Resume. | Di chuyển tiếp, không nhân đôi event listeners. |
| **G13** | Pause bằng Escape/Gamepad Start. | Chỉ toggle đúng Playing/Paused, state khác không bị nhảy. |
| **G14** | Mở/tắt Mute. | Cả BGM và SFX mute, state lưu; UI nhãn đổi. |
| **G15** | Đóng app sau nhặt ID=1 và hit 1 HP. | Mở lại Continue có HP=2 và ID=1 ẩn, respawn safe. |
| **G16** | So slotA/slotB sau nhiều checkpoints. | Revision tăng, dữ liệu mới nhất được chọn theo checksum. |
| **G17** | Giả lập slot mới corrupt. | NeedsRecovery, không tự overwrite slot còn tốt. |
| **G18** | Để lại file *.tmp. | Game vào mode chặn ghi, báo cần phục hồi. |
| **G19** | Sửa `levelId` hoặc ID crystal giữa builds. | Load validation chặn, không xóa save cũ. |
| **G20** | Hết dung lượng/IO failure. | Error state chặn chơi tiếp; báo cần xử lý. |
| **G21** | App về nền giữa scene/loading. | Checkpoint được thử trước pause; không chỉ dựa vào Quit. |
| **G22** | Cài đè bản mới đúng package/signature. | Progress không mất, save đọc được. |
| **G23** | Các nút UI sau đổi aspect/orientation. | HUD, Pause/Mute/Replay vẫn bấm được, đúng Safe Area. |
| **G24** | Gamepad/keyboard/touch nếu triển khai. | Input không điều khiển gameplay khi Paused/Menu. |
| **G25** | Audio focus/silent mode/headphones. | Không tự phát trái policy OS, có phản hồi bằng hình. |
| **G26** | Chạy Development/Release Player 20 phút. | Có bằng chứng CPU/Physics/GC/UI/audio/I/O và không tự tuyên bố FPS đạt khi chưa đo. |

### Cách ghi bằng chứng

~~~yaml
testId: G15
unityVersion: "ghi chính xác patch"
buildId: "crystal-cave-qa-001"
platform: "Android/Windows/iOS"
osVersion: "ghi thực"
device: "model hoặc mã máy QA"
packageOrBundleId: "ghi định danh build thật"
before: "HP=2, IDs=1"
action: "Pause → close application → reopen → Continue"
expected: "HP=2, IDs=1, crystal1 inactive"
observed: "NOT_RUN"
evidence: "screenshot/log/checkpoint revision"
verdict: "NOT_RUN"
~~~

**Không ghi PASS từ ví dụ YAML.** Phải ghi bằng chứng đo/build thật. Với hồ sơ cá nhân, tránh đính kèm raw save chứa thông tin nhận dạng hoặc token; game mẫu không lưu các thông tin đó.

## 19. Bài thực hành có thể chấm điểm

### 19.1. Đề bài

Tạo một **Unity 6 2D top-down mini game** tên `Crystal Cave` với:

- Một scene và một nhân vật di chuyển được.
- **3 HP**, **5 pha lê** có ID **1, 2, 3, 4, 5**.
- Một bẫy mất **1 HP** mỗi lần player vào (mẫu một collider).
- Chạm cổng chỉ thắng khi đã nhặt **5/5**.
- Menu, Playing HUD, Pause, Win/Lose và Replay.
- Nhạc nền và **4 SFX**: nhặt, hit, win, lose.
- Mute được lưu; UI cập nhật bằng sự kiện, không poll HP trong Update.
- Checkpoint lưu HP/IDs và các thống kê. Continue giữ dữ liệu nhưng **reset vị trí về spawn**.
- Hai slot save có revision/checksum; hồ sơ có lỗi **không bị xóa/ghi đè tự động**.
- Input keyboard/gamepad; nếu mục tiêu mobile, bổ sung on-screen stick và test thật.

### 19.2. Các bài thử bắt buộc

**Tuyến A — chơi đầy đủ**

1. Fresh install → Menu, Continue disabled.
2. New Run → HP=3, 0/5.
3. Nhặt ID 1, 2; hit 1 lần → HP=2, 2/5.
4. Pause/Resume → HP giữ 2, UI và âm đúng.
5. Nhặt ID 3, 4, 5 → 5/5.
6. Chạm Exit → Won và Win cue.
7. Replay → HP=3, 0/5; `completedRuns` không giảm.

**Tuyến B — tiếp tục phiên**

1. Dùng bản sao dữ liệu riêng: New Run, nhặt ID 1 và hit một lần.
2. Pause, đóng app rồi mở lại.
3. Bấm Continue → HP=2, ID 1 đã ẩn, 1/5.
4. Kiểm `revision` và checksum slot được chọn.
5. Nếu chưa chạy build thật, ghi **NOT_RUN**, không ghi PASS từ mô phỏng.

**Tuyến C — xử lý save lỗi**

1. Sao lưu cả hai slot vào bản sao QA (không dùng save người chơi).
2. Trong môi trường thử, cố ý làm hỏng một file JSON.
3. Chạy game → phải cảnh báo **NeedsRecovery/read-only**.
4. Không được có lệnh tự clear/recreate save đang hỏng.
5. Kiểm lại nguyên trạng các file backup; ghi quy trình phục hồi riêng trước khi cho chơi tiếp.

### 19.3. Tự đối chiếu

| Mốc | Kết quả cần nhận |
| --- | --- |
| New Run | 3/3 HP, 0/5 pha lê, slot mới revision 1. |
| Nhặt ID 1 rồi ID 2 | 2/5; không có ID trùng và mỗi viên chỉ phát SFX một lần. |
| Một lượt chạm bẫy | HP **3→2**, HUD 2/3, một Hurt cue. |
| Tắt/mở menu Pause | Không làm tự cộng item hoặc hồi HP; vẫn có checkpoint. |
| Reload + Continue | 2/3 HP, ID 1/2 ẩn nếu hai item đã được lưu; vị trí Spawn. |
| Chỉ đủ 4 pha lê | ExitGate không thắng. |
| Đủ 5 pha lê rồi vào ExitGate | Won, completedRuns +1, hasActiveRun false. |
| Replay | HP 3, IDs rỗng; completedRuns và Mute vẫn còn. |
| Một slot hỏng | NeedsRecovery, không tự ghi đè hồ sơ. |

## 20. Mở rộng sau khi vòng chơi cơ bản đạt

**Không thêm nhiều hệ thống trước khi bản một-màn pass end-to-end.** Khi dự án mở rộng, theo thứ tự:

1. **Multi-scene/level:** tách LevelDefinition ScriptableObject với stable ID; map checkpoint theo level; test async scene loading và UI/audio lifetime.
2. **Prefabs:** tạo Player/Crystal/Hazard prefab; dùng prefab variants; tránh trùng IDs khi duplicate.
3. **Pooling:** chỉ pool VFX/SFX/hazards phù hợp, dọn callbacks/lifecycle, không mặc định reset save khi OnEnable.
4. **Input Actions:** rebind keyboard/gamepad, accessibility controls, mobile on-screen controls và profile support.
5. **AudioMixer:** nhóm Music/SFX/Voice và mixer snapshots cho Pause/Win/Lose.
6. **Reduce Motion/localization:** tùy chọn giảm hiệu ứng động, nội dung UI có String Tables/localized audio nếu cần.
7. **Cloud Save/account:** dùng write locks, reconciliation/migration; phân biệt local vs cloud authoritative state.
8. **Netcode:** server quyết loot/HP/rewards, client chỉ hiển thị predicted/replicated state phù hợp.
9. **Build/release:** test cài mới và nâng cấp từ bản trước, giữ package/bundle ID, quyền truy cập và crash reporting.
10. **Profiling:** đo CPU P95, GPU time, peak memory, GC/IO trên máy mục tiêu sau 20 phút; chọn tối ưu từ số đo.

### Khi nào nên giữ một scene?

Một scene là hợp lý cho bài học nếu mục tiêu là tích hợp UI, audio, save và state machine. Đừng cố chia thành bootstrap/menu/gameplay/result scenes chỉ để “giống dự án lớn” trước khi đã có **vòng chơi đúng và test được**. Khi nhiều scene trở thành yêu cầu thật, thêm scene transition service, load cancellation, persistent managers và kiểm thứ tự Awake/OnEnable/Start.

## 21. Checklist nghiệm thu và nguồn chính thức

### Checklist sản phẩm

- [ ] Scene nằm trong Build Profile và compile không lỗi.
- [ ] Rigidbody2D/Collider2D/trigger/layers đúng, Player chỉ có một collider trong lab.
- [ ] Có Menu, Playing, Paused, Won, Lost; các đường chuyển state hợp lệ.
- [ ] Trạng thái gameplay chỉ thay ở `CrystalGameLoop`.
- [ ] 5 pha lê có ID 1–5, không trùng, và chỉ cộng một lần.
- [ ] ExitGate chỉ thắng khi đủ 5/5, hazard chỉ gây 1 HP khi vào.
- [ ] HUD cập nhật theo `Changed` và refresh snapshot khi bind.
- [ ] Audio nghe `CueRaised`, có BGM/4 SFX và mute persisted.
- [ ] Tạm dừng không tiếp tục move/collect/hit, UI vẫn bấm được.
- [ ] Save theo checkpoint biến cố, không viết file trong Update.
- [ ] Load kiểm schema/level/IDs/revision/checksum; file hỏng không overwrite.
- [ ] Hai slot A/B và file .tmp được kiểm bằng test gián đoạn.
- [ ] Continue giữ HP/IDs nhưng reset vị trí đúng thiết kế.
- [ ] New Run chỉ reset dữ liệu **thuộc lượt**, giữ thống kê/tùy chọn.
- [ ] Test kill/background và cài đè từ bản trước trên Player thật.
- [ ] UI Safe Area, input device, audio focus và accessibility được kiểm.
- [ ] Không ghi tài khoản/token/PII vào save/log demo.
- [ ] Có ma trận G01–G26 với evidence, phân biệt PASS/FAIL/NOT_RUN.
- [ ] Không tuyên bố code đã compile/device QA nếu chưa chạy.
- [ ] Có kế hoạch mở rộng/migration trước khi phát hành nhiều level.

### Tài liệu Unity chính thức

1. [Unity 6 — Application.persistentDataPath](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-persistentDataPath.html): vị trí lưu giữa các lần chạy, khác biệt từng platform.
2. [Unity 6 — JsonUtility.ToJson](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/JsonUtility.ToJson.html): serialize các public fields phù hợp.
3. [Unity 6 — JsonUtility.FromJson](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/JsonUtility.FromJson.html): deserialize và rủi ro khi thiếu fields.
4. [Unity 6 — Rigidbody2D](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Rigidbody2D.html): body 2D, linearVelocity, MovePosition.
5. [Unity 6 — OnTriggerEnter2D](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnTriggerEnter2D.html): điều kiện trigger 2D.
6. [Unity Input System](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/index.html): input events, keyboard/gamepad, UI module.
7. [Unity Input System — Reading Devices](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/ReadingDevices.html): cách đọc trực tiếp khi làm lab nhỏ.
8. [Unity 6 — MonoBehaviour.OnApplicationPause](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnApplicationPause.html): background/resume lifecycle.
9. [Unity 6 — AudioSource.PlayOneShot](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSource.PlayOneShot.html): phát SFX theo cue.
10. [Unity 6 — Audio Mixer](https://docs.unity3d.com/6000.0/Documentation/Manual/AudioMixer.html): nhóm âm và mixer snapshots.
11. [Unity 6 — Time.timeScale](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Time-timeScale.html): pause physics và ảnh hưởng timing.
12. [Unity 6 — UI EventSystem](https://docs.unity3d.com/6000.0/Documentation/Manual/UIE-Events.html): tương tác UI và input routing (tùy UI framework).
13. [Unity 6 — Profiler](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html): CPU/Physics/GC/Audio và kiểm Player.
14. [Unity 6 — Application.version](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-version.html): ghi build metadata khi QA.

**Kết luận:** Một vòng chơi hoàn chỉnh không phải tập hợp các MonoBehaviour chạy riêng lẻ. Nó cần **state machine rõ**, sự kiện thống nhất, UI/audio nhận cùng một snapshot, và save chỉ lưu **những dữ liệu cần tái dựng gameplay** với chính sách lỗi an toàn. Game `Crystal Cave` là bài thực hành đủ nhỏ để người học dựng được, nhưng cũng đủ chặt để kiểm vấn đề thật: trigger lặp, button lifecycle, audio focus, checkpoint mất điện, save corruption và nâng cấp Player.

> **Phạm vi:** bài minh họa Unity 6, một scene Physics2D, uGUI/TextMeshPro, Input System, AudioSource và file JSON tại persistentDataPath trên desktop/mobile. Các class và thông số là **mẫu giảng dạy**: chưa compile Unity, chưa chạy Build/Player, chưa xác minh filesystem crash trên thiết bị hoặc đo performance. STEP 6 thực hiện Content QA chuyên môn; không xem các kết quả mong đợi trong test matrix là kết quả đã đo.
