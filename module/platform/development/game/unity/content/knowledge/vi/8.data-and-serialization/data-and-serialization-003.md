# Phân biệt dữ liệu cấu hình, trạng thái runtime và dữ liệu lưu trò chơi

Trong một trò chơi phát triển bằng **Unity**, “dữ liệu của game” có thể chỉ ba thứ rất khác nhau: **quy tắc được thiết kế sẵn**, **trạng thái thay đổi khi người chơi đang chơi**, và **thông tin cần giữ lại khi tắt rồi mở game**. Ví dụ, một thanh máu hiển thị `75/100` liên quan tới cả ba: `100` có thể là chỉ số máu tối đa từ cấu hình nhân vật, `75` là máu hiện tại trong phiên chơi, còn bản lưu game có thể ghi `75` để khôi phục trong lần mở sau.

Nếu không tách ranh giới, nhóm phát triển dễ gặp các lỗi: thay máu của một kẻ địch nhưng mọi kẻ địch dùng chung prefab cùng thay đổi, chỉnh một asset `ScriptableObject` trong Play Mode rồi vô tình làm bẩn dữ liệu thiết kế, mất tiến trình khi đổi scene, hoặc lưu tham chiếu `GameObject` và không thể dựng lại sau khi khởi động ứng dụng. Bài này thuộc phần **Dữ liệu và serialization** của module `GAME_UNITY`; các ví dụ sử dụng C#, `MonoBehaviour`, prefab, scene và API lưu dữ liệu của Unity.

## 1. Ba lớp dữ liệu khác nhau về trách nhiệm và vòng đời

| Đặc điểm | Dữ liệu cấu hình (*configuration*) | Trạng thái runtime (*runtime state*) | Dữ liệu lưu trò chơi (*save data*) |
| --- | --- | --- | --- |
| Câu hỏi trả lời | **Trò chơi được thiết kế chạy theo quy tắc nào?** | **Điều gì đang xảy ra trong phiên chơi này?** | **Điều gì phải được khôi phục ở phiên chơi tiếp theo?** |
| Ví dụ | Máu tối đa, tốc độ di chuyển, sát thương cơ bản, bảng vật phẩm | Máu hiện tại, kẻ địch còn sống, cooldown, vị trí tạm thời | Level đã mở, vàng, checkpoint, kỹ năng đã học, máu tại điểm lưu |
| Ai thay đổi? | Nhà thiết kế/nhóm phát triển; một số cấu hình do người chơi tùy chọn | Gameplay và hệ thống đang chạy | Hệ thống lưu/khôi phục khi có sự kiện phù hợp |
| Vòng đời chính | Theo asset, phiên bản build hoặc thiết lập người dùng | Theo màn chơi, lượt chơi hoặc phiên ứng dụng | Qua lần tắt/mở game; có thể qua nhiều phiên bản nếu được hỗ trợ |
| Nơi lưu thường dùng | `ScriptableObject`, prefab, serialized field, dữ liệu thiết kế | Đối tượng C# thường, component `MonoBehaviour`, ECS hoặc hệ thống quản lý state | DTO JSON/binary, `PlayerPrefs` cho giá trị nhỏ, file/database/cloud theo kiến trúc |
| Quy tắc tham chiếu | Có thể trỏ tới asset/prefab hợp lệ | Có thể giữ tham chiếu đối tượng scene đang sống | Chủ yếu dùng dữ liệu đơn giản và **định danh ổn định**, không dùng tham chiếu scene sống |
| Sau khi đổi scene | Có thể dùng lại | Có thể được tạo lại hoặc giữ ở manager tồn tại qua scene | Không tự đổi cho tới khi thực hiện hành động save |
| Khi khởi động lại ứng dụng | Nạp lại cấu hình | Tạo runtime state mới rồi khôi phục phần cần thiết | Đọc từ nơi lưu bền vững và kiểm tra tính hợp lệ |

**Cấu hình không đồng nghĩa dữ liệu bất biến tuyệt đối.** Người chơi có thể đổi độ nhạy cảm ứng, âm lượng hoặc độ khó. Trong kiến trúc tốt, đó là **cấu hình người dùng** (user settings) được lưu riêng, khác với asset cân bằng gameplay của nhóm phát triển. Tương tự, **runtime state không tự trở thành save data**; chỉ những trường đã được chọn và ghi ra nơi lưu mới tồn tại qua lần mở game tiếp theo.

### 1.1. Một ví dụ để thấy ranh giới

Giả sử game hành động có `Player`, `Enemy` và ba scene: `MainMenu`, `Forest`, `Dungeon`.

- Asset `PlayerBalanceConfig`: `maxHealth = 100`, `attackDamage = 12`, `runSpeed = 5`. Đây là **cấu hình thiết kế**, có thể nhiều prefab tham chiếu cùng lúc.
- Instance `PlayerRuntimeState` trong phiên chơi: `currentHealth = 63`, `coins = 28`, `temporaryShield = 6`, `currentLevelId = "forest"`. Đây là **trạng thái runtime**, có thể đổi mỗi frame hoặc mỗi sự kiện gameplay.
- Tệp lưu ở checkpoint: `schemaVersion = 1`, `currentHealth = 63`, `coins = 28`, `levelId = "forest"`, `checkpointId = "camp_a"`. Đây là **ảnh chụp có chọn lọc** của runtime, được ghi khi người chơi chọn lưu hoặc chạm checkpoint.
- Khi mở game lại, game nạp cấu hình hiện tại, đọc bản lưu rồi tạo runtime state hợp lệ. `temporaryShield` có thể không được khôi phục vì thiết kế quy định lá chắn tạm mất khi thoát game.

Một dữ liệu có thể xuất hiện ở nhiều lớp với **vai trò khác nhau**. Ví dụ `maxHealth` là giới hạn từ cấu hình; `currentHealth` là giá trị đang sống; bản save chỉ chứa `currentHealth` hoặc phần trăm máu tùy quy tắc thiết kế. Không cần chép toàn bộ cấu hình vào bản lưu nếu game có thể khôi phục nó từ asset theo phiên bản build.

## 2. Dữ liệu cấu hình: nguồn quy tắc dùng chung

### 2.1. ScriptableObject là lựa chọn hữu ích cho cấu hình Unity

`ScriptableObject` kế thừa `UnityEngine.Object`, có thể lưu dưới dạng **asset** độc lập để nhiều GameObject, prefab và scene cùng tham chiếu. Dùng nó cho bảng chỉ số, định nghĩa kỹ năng, dữ liệu vũ khí hoặc các thông số cân bằng thường giúp tránh sao chép cùng cấu hình vào nhiều prefab.

Ví dụ `PlayerBalanceConfig.cs`:

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "PlayerBalance",
    menuName = "Game/Player Balance")]
public sealed class PlayerBalanceConfig : ScriptableObject
{
    [SerializeField, Min(1)]
    private int maxHealth = 100;

    [SerializeField, Min(0)]
    private int startingCoins = 0;

    [SerializeField, Min(0f)]
    private float runSpeed = 5f;

    public int MaxHealth => maxHealth;
    public int StartingCoins => startingCoins;
    public float RunSpeed => runSpeed;
}
```

Trong Editor, tạo asset qua **Assets → Create → Game → Player Balance** rồi chỉnh thông số trong Inspector. Kéo asset vào một field `[SerializeField] private PlayerBalanceConfig balance;` của component điều phối. Nhiều instance có thể tham chiếu cùng **một asset**, nhưng mỗi instance vẫn cần có **trạng thái máu runtime riêng**.

**Cần nhớ:** một asset ScriptableObject chứa dữ liệu thiết kế dùng chung. Nếu gameplay gán trực tiếp vào field mutable của asset, những đối tượng khác đọc cùng asset có thể thấy thay đổi; trong Editor, thay đổi trong Play Mode còn có thể ảnh hưởng tới dữ liệu asset theo quy trình chỉnh sửa. Nên đọc cấu hình qua API thể hiện ý định và lưu biến thay đổi trong state riêng, thay vì dùng asset như kho trạng thái của một lượt chơi.

### 2.2. Cấu hình có thể sống ở nhiều nơi

| Loại cấu hình | Biểu diễn phù hợp | Điều cần tránh |
| --- | --- | --- |
| Cân bằng gameplay áp dụng cho nhiều prefab | ScriptableObject asset hoặc bảng dữ liệu được import | Mỗi prefab giữ một bản copy riêng khó đồng bộ |
| Thông số chỉ áp dụng cho một prefab | Field `[SerializeField]` trên component/prefab | Biến mọi giá trị nhỏ thành asset riêng không cần thiết |
| Hệ thống mặc định theo nền tảng | Quality/Player/Project Settings, asset cấu hình tương ứng | Giả định một profile hợp mọi thiết bị đích |
| Thiết lập do người chơi lựa chọn | Runtime settings và vùng lưu thiết lập riêng | Ghi thay đổi của người chơi vào asset cấu hình phát hành |
| Nội dung cập nhật từ server | Bản cấu hình có version và kiểm tra nguồn dữ liệu | Tin tưởng dữ liệu tải về không kiểm tra kiểu, phạm vi hoặc quyền truy cập |

Không phải lúc nào `ScriptableObject` cũng là lựa chọn duy nhất. Một bộ dữ liệu cấu hình lớn có thể đến từ JSON, bảng dữ liệu hoặc dịch vụ backend; điều quan trọng là **có nguồn chân lý rõ ràng, phiên bản tương thích và nguyên tắc chỉ đọc/chỉ sửa phù hợp**.

### 2.3. Phân biệt asset và bản sao lúc chạy

Nếu người chơi được tăng sát thương tạm thời, có ít nhất hai cách an toàn: lưu `damageBonus` trong runtime state rồi tính `effectiveDamage = config.BaseDamage + damageBonus`, hoặc tạo **bản sao runtime** của dữ liệu cấu hình khi cần một đối tượng cấu hình có vòng đời riêng. Khi dùng `Instantiate`/API tạo ScriptableObject runtime, phải biết ai sở hữu và khi nào hủy instance đó.

Đừng tùy tiện ghi chỉ số phát sinh trong chiến đấu vào một asset vốn dùng chung cho nhiều kẻ địch, hoặc gọi `Destroy` với asset cấu hình gốc mà các đối tượng khác vẫn cần.

## 3. Trạng thái runtime: dữ liệu đang thay đổi trong phiên chơi

### 3.1. Runtime state không nhất thiết là MonoBehaviour

Một class C# bình thường rất phù hợp để biểu diễn trạng thái không phụ thuộc trực tiếp vào Scene/Transform:

```csharp
using System;

public sealed class PlayerRuntimeState
{
    public int CurrentHealth { get; private set; }
    public int Coins { get; private set; }
    public string LevelId { get; private set; }

    public PlayerRuntimeState(
        int startingHealth, int startingCoins, string startingLevelId)
    {
        CurrentHealth = Math.Max(0, startingHealth);
        Coins = Math.Max(0, startingCoins);
        LevelId = startingLevelId;
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0) return;
        CurrentHealth = Math.Max(0, CurrentHealth - amount);
    }

    public void AddCoins(int amount)
    {
        if (amount <= 0) return;
        Coins += amount;
    }

    public void EnterLevel(string levelId)
    {
        if (string.IsNullOrEmpty(levelId)) return;
        LevelId = levelId;
    }

    public void Restore(int health, int coins, string levelId)
    {
        CurrentHealth = Math.Max(0, health);
        Coins = Math.Max(0, coins);
        LevelId = levelId;
    }
}
```

`PlayerRuntimeState` là đối tượng managed thuần C#, có thể tạo bằng `new` và kiểm thử logic mà không cần scene. Nó không tự có `Awake`/`Update`, không tự xuất hiện trong Hierarchy và không tự lưu xuống đĩa. Một `MonoBehaviour` có thể **sở hữu** instance và phản ánh giá trị lên thanh máu, UI, animation hoặc hệ thống vật lý.

**Không nên để UI Text, Slider hoặc Transform là nguồn chân lý duy nhất của dữ liệu gameplay.** UI chỉ nên hiển thị trạng thái. Ví dụ, khi nhận sát thương hãy cập nhật `PlayerRuntimeState.CurrentHealth` rồi refresh thanh máu; không suy máu thật từ `healthBar.fillAmount` để quyết định nhân vật còn sống hay không.

### 3.2. Khi chuyển scene, state tồn tại ở đâu?

Một `MonoBehaviour` gắn trong scene thường bị hủy cùng scene khi chuyển bằng `LoadSceneMode.Single`. Nếu muốn giữ tiền, checkpoint hay level đang chơi qua scene, có thể:

- Dùng một **session manager** được tạo tại scene khởi động và giữ bằng `DontDestroyOnLoad`; kiểm soát việc không sinh manager trùng khi quay lại menu.
- Giữ model C# tại một dịch vụ có vòng đời dài hơn scene; component ở scene mới nhận tham chiếu tới model khi khởi tạo.
- Sử dụng kiến trúc scene additive và coordinator, hoặc cơ chế state management đã chọn cho dự án.
- Lưu checkpoint ra đĩa trước khi chuyển, rồi khôi phục từ bản lưu nếu muốn luồng dựa trên dữ liệu bền vững.

**`DontDestroyOnLoad` không đồng nghĩa với “save game”.** Nó chỉ giúp một `UnityEngine.Object` tiếp tục tồn tại khi thay scene trong **cùng một phiên ứng dụng**. Nếu app bị đóng hoặc hệ điều hành kết thúc tiến trình, state chưa được ghi vào nơi bền vững có thể mất.

### 3.3. Phân loại runtime state theo chính sách lưu

| Dữ liệu runtime | Thường lưu qua phiên? | Lý do |
| --- | --- | --- |
| Level đã mở, nhiệm vụ hoàn thành, tiền/đồ đã kiếm | Có | Tiến trình người chơi cần khôi phục |
| Máu, vị trí tại checkpoint | Tùy thiết kế | Game cho phép resume chính xác hay quay về checkpoint? |
| Vị trí tạm của projectile, particle, animation frame | Thường không | Có thể tạo lại từ gameplay khi nạp scene |
| Cooldown đang chạy hoặc buff tạm | Tùy thiết kế | Có game xóa buff khi thoát, có game cần khôi phục với mốc thời gian |
| Trạng thái kết nối mạng, socket, UI hover | Không | Phụ thuộc phiên chạy và thiết bị hiện tại |
| Tùy chọn âm lượng, rung, ngôn ngữ | Có, nhưng thường trong **file settings riêng** | Thuộc thiết lập người dùng, không nhất thiết gắn với từng slot save |

Chính sách lưu nên được quyết định từ yêu cầu gameplay. Nếu không chốt, một bản save có thể vô tình giữ những thứ đáng ra phải reset hoặc bỏ mất những dữ liệu thiết yếu để khôi phục.

## 4. Save data: ảnh chụp có cấu trúc và có phiên bản

### 4.1. DTO là gì và vì sao nên dùng?

**DTO** (*Data Transfer Object*) là lớp/struct mang dữ liệu dễ serialize, thường không chứa logic engine. Khi save, ta **trích xuất dữ liệu cần giữ** từ runtime state vào DTO; khi load, ta **kiểm tra DTO** rồi tạo/cập nhật runtime state. DTO không cần giữ `Transform`, `GameObject`, delegate hoặc instance `MonoBehaviour`.

Ví dụ `GameSaveData.cs`:

```csharp
using System;

[Serializable]
public sealed class GameSaveData
{
    public int schemaVersion;
    public string levelId;
    public int currentHealth;
    public int coins;
}
```

`[Serializable]` cho phép serializer của Unity xử lý các field tương thích. Với `JsonUtility`, **field** được serialize theo những quy tắc serialization của Unity; property tự động như `public int Coins { get; set; }` thường không được ghi/đọc như một field thông thường. Trong ví dụ, các field `public` đơn giản giúp minh họa việc serialize rõ ràng.

Bản lưu JSON tạo ra có thể giống:

```json
{
  "schemaVersion": 1,
  "levelId": "forest",
  "currentHealth": 63,
  "coins": 28
}
```

**Đây là dữ liệu của một lần save**, không phải mô tả tất cả vật thể tồn tại trong scene. `schemaVersion` là version của **định dạng save**, khác phiên bản Unity hoặc phiên bản phát hành game.

### 4.2. Không lưu tham chiếu scene sống như một định danh lâu dài

Sau khi game tắt, một `GameObject` runtime hoặc `Transform` từ scene cũ không còn là đối tượng có thể nối lại bằng cách lưu tham chiếu C# của nó. Vì vậy:

- Với level, dùng một **ID ổn định** như `"forest"` rồi tra map ID → scene asset hợp lệ lúc load.
- Với vật phẩm, dùng **item ID** ổn định (`"potion_small"`, `"sword_01"`) và số lượng; tra định nghĩa vật phẩm từ bảng/config hiện tại.
- Với checkpoint, dùng **checkpoint ID** đã được thiết kế, rồi tìm điểm spawn phù hợp trong scene mới.
- Với thực thể cần lưu trạng thái riêng, dùng ID được quản lý rõ ràng, tránh dựa vào `GetInstanceID()` của Unity vì ID instance không phải khóa bền vững giữa các lần chạy.

Không cần serialize `AudioSource`, `Rigidbody`, `ParticleSystem` hoặc toàn bộ prefab nếu mọi thứ có thể được dựng lại từ **config + ID + dữ liệu gameplay cần thiết**.

### 4.3. Serialization không đồng nghĩa lưu bền vững

Cần phân biệt:

- **Serialization**: biến dữ liệu trong bộ nhớ thành biểu diễn có thể lưu/truyền (`JsonUtility.ToJson`), và **deserialization** biến biểu diễn trở lại thành dữ liệu (`FromJson`).
- **Persistence**: thực sự ghi biểu diễn đó vào nơi sống qua lần khởi động lại, như file trong `Application.persistentDataPath`, nơi lưu riêng của nền tảng hoặc backend có hợp đồng rõ ràng.
- **Restoration**: kiểm tra dữ liệu đã đọc, chọn đúng config/scene/prefab, tạo state mới rồi gắn các đối tượng cần thiết.

Một dòng `string json = JsonUtility.ToJson(save);` mới chỉ tạo chuỗi trong bộ nhớ; nếu không ghi chuỗi ấy vào nơi lưu thì lần mở game tiếp theo không có gì để khôi phục.

## 5. Ví dụ Unity: từ cấu hình đến runtime và file save

Phần này nối ba lớp dữ liệu thành một luồng nhỏ. Các file `PlayerBalanceConfig.cs`, `PlayerRuntimeState.cs`, `GameSaveData.cs` đã được định nghĩa ở phần trên. Bổ sung bộ đọc/ghi JSON và một `MonoBehaviour` điều phối phiên chơi.

### 5.1. Lưu và đọc JSON qua persistentDataPath

Tạo `SaveFileStore.cs`:

```csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

public enum SaveLoadResult
{
    Missing,
    Loaded,
    Invalid,
    ReadError
}

public static class SaveFileStore
{
    public const int CurrentVersion = 1;

    private static string SavePath =>
        Path.Combine(Application.persistentDataPath, "slot-01.json");

    public static bool TrySave(GameSaveData data)
    {
        if (data == null) return false;

        try
        {
            Directory.CreateDirectory(Application.persistentDataPath);

            string json = JsonUtility.ToJson(data, true);
            File.WriteAllText(SavePath, json, Encoding.UTF8);

            return true;
        }
        catch (Exception exception)
        {
            Debug.LogWarning("Save thất bại: " + exception.Message);
            return false;
        }
    }

    public static SaveLoadResult TryLoad(out GameSaveData data)
    {
        data = null;

        try
        {
            if (!File.Exists(SavePath))
                return SaveLoadResult.Missing;

            string json = File.ReadAllText(SavePath, Encoding.UTF8);
            GameSaveData candidate =
                JsonUtility.FromJson<GameSaveData>(json);

            if (candidate == null ||
                candidate.schemaVersion != CurrentVersion ||
                string.IsNullOrEmpty(candidate.levelId) ||
                candidate.currentHealth < 0 ||
                candidate.coins < 0)
            {
                return SaveLoadResult.Invalid;
            }

            data = candidate;
            return SaveLoadResult.Loaded;
        }
        catch (ArgumentException exception)
        {
            Debug.LogWarning("Save không hợp lệ: " + exception.Message);
            return SaveLoadResult.Invalid;
        }
        catch (Exception exception)
        {
            Debug.LogWarning("Không đọc được save: " + exception.Message);
            return SaveLoadResult.ReadError;
        }
    }
}
```

`Application.persistentDataPath` trả về vị trí lưu lâu dài do Unity cung cấp cho **nền tảng và ứng dụng cụ thể**. Không ghép đường dẫn tuyệt đối của máy lập trình như `C:\\Saves\\...\` vào logic phát hành. Đường dẫn thực tế, quyền truy cập và tính bền vững khi gỡ/cài lại phụ thuộc nền tảng, sandbox và chính sách của hệ điều hành. `persistentDataPath` **không mặc định đồng bộ đám mây**, không đảm bảo giữ dữ liệu sau khi gỡ cài đặt và không thay thế thiết kế backup.

Đoạn mã trên là **ví dụ tối thiểu** cho game một người chơi trên môi trường hỗ trợ file system. `File.WriteAllText` có thể ghi dở dang nếu ứng dụng bị ngắt điện/tắt giữa chừng; game phát hành nên có **cơ chế ghi file tạm + xác nhận + backup/khôi phục** với cách thay file phù hợp từng nền tảng. Không cho rằng một lần copy/rename luôn nguyên tử trên mọi filesystem. Với Web hoặc dịch vụ lưu cloud, phải tuân thủ API, giới hạn và hành vi của nền tảng đích thay vì mặc định mọi môi trường hỗ trợ file I/O giống PC.

### 5.2. Điều phối phiên chơi bằng MonoBehaviour

Tạo `GameSessionController.cs`:

```csharp
using UnityEngine;

public sealed class GameSessionController : MonoBehaviour
{
    [SerializeField] private PlayerBalanceConfig balance;
    [SerializeField] private string firstLevelId = "forest";

    public PlayerRuntimeState State { get; private set; }

    private static GameSessionController instance;

    private void Awake()
    {
        if (instance != null && instance != this)
        {
            Destroy(gameObject);
            return;
        }

        instance = this;
        DontDestroyOnLoad(gameObject);

        if (balance == null)
        {
            Debug.LogError("Chưa gán PlayerBalanceConfig.", this);
            enabled = false;
            return;
        }

        State = new PlayerRuntimeState(
            balance.MaxHealth,
            balance.StartingCoins,
            firstLevelId);

        SaveLoadResult result = SaveFileStore.TryLoad(out GameSaveData save);

        if (result == SaveLoadResult.Loaded)
        {
            // Kiểm soát dữ liệu lưu trước khi đưa vào gameplay.
            int restoredHealth =
                Mathf.Clamp(save.currentHealth, 0, balance.MaxHealth);

            State.Restore(restoredHealth, save.coins, save.levelId);
        }
        else if (result == SaveLoadResult.Invalid ||
                 result == SaveLoadResult.ReadError)
        {
            // Ở game thật: thông báo lỗi và cho người chơi lựa chọn.
            // Không tự ghi đè bản save lỗi trước khi người chơi xác nhận.
            Debug.LogWarning("Save chưa thể khôi phục.", this);
        }
    }

    public void AddCoins(int amount)
    {
        if (State == null) return;
        State.AddCoins(amount);
    }

    public void TakeDamage(int amount)
    {
        if (State == null) return;
        State.TakeDamage(amount);
    }

    public void SaveAtCheckpoint(string levelId)
    {
        if (State == null || string.IsNullOrEmpty(levelId))
            return;

        State.EnterLevel(levelId);

        var snapshot = new GameSaveData
        {
            schemaVersion = SaveFileStore.CurrentVersion,
            levelId = State.LevelId,
            currentHealth = State.CurrentHealth,
            coins = State.Coins
        };

        if (!SaveFileStore.TrySave(snapshot))
        {
            Debug.LogWarning("Không lưu được checkpoint.", this);
        }
    }

    private void OnDestroy()
    {
        if (instance == this)
            instance = null;
    }
}
```

**Tại sao phân tách như vậy?**

- `balance` tham chiếu **asset cấu hình**, được kéo từ Inspector; code không thay đổi giá trị của asset theo trạng thái chơi.
- `State` là **instance C# của phiên chơi**, thay đổi khi nhận sát thương hoặc thu thập tiền.
- `snapshot` là **DTO tạm**, chỉ chứa những field cần tồn tại qua lần khởi động lại; nó được tạo tại checkpoint.
- `SaveFileStore` chịu trách nhiệm **đọc/ghi**, không biết GameObject, prefab, UI hay các quy tắc chiến đấu.
- Khi nạp, giá trị máu được giới hạn theo `MaxHealth` của **cấu hình hiện tại**. Đây là một **chính sách minh họa**: nếu game thay đổi chỉ số cân bằng, cần quy định rõ xử lý save cũ.
- `DontDestroyOnLoad` giữ manager giữa các scene trong cùng phiên nhưng **không làm dữ liệu tự lưu**. GameObject chứa manager cần là **root GameObject**; tránh tạo nhiều manager ở các scene khác nhau.

**Giới hạn của ví dụ:** tên level trong file chưa được đối chiếu với bảng scene/level hợp lệ, số tiền chưa được kiểm tra giới hạn trên và chưa có chuyển đổi save version cũ. Khi sản xuất thực tế, phải validate các ID, phạm vi giá trị và dependency gameplay **trước khi cho người chơi vào scene**. Nếu nạp lỗi, phiên chơi có thể dùng state mặc định để hiển thị menu, nhưng **không tự ghi đè file lỗi** hoặc âm thầm xóa tiến trình người chơi.

Vì Unity không đảm bảo thứ tự `Awake` giữa các GameObject khác nhau, hệ thống cần phụ thuộc vào `State` nên được khởi tạo **sau khi controller đã sẵn sàng** theo luồng bootstrap có điều phối, thay vì đọc từ `Awake` của mọi component và giả định controller luôn chạy trước.

### 5.3. Trình tự nạp game chuẩn

```text
Mở ứng dụng
    ↓
Nạp cấu hình hiện tại (ScriptableObject, asset, settings)
    ↓
Tìm save của slot → đọc dữ liệu → kiểm tra schema, ID, phạm vi
    ↓
Nếu hợp lệ: áp chính sách migration/balance và tạo runtime state
Nếu không có: tạo runtime state mới từ cấu hình
Nếu lỗi: hiển thị lựa chọn phục hồi/backup/game mới
    ↓
Tải scene theo levelId được ánh xạ hợp lệ
    ↓
Tạo GameObject/prefab, gắn runtime state, khôi phục checkpoint
    ↓
Chờ hệ thống gameplay ready → cho phép điều khiển
```

Trong một dự án có loading scene, `levelId` từ save nên được ánh xạ sang scene, prefab và checkpoint đã biết trước khi gọi `SceneManager.LoadSceneAsync`. Không truyền chuỗi đọc từ file vào tải scene mà không kiểm tra liệu scene ấy có nằm trong danh sách nội dung hợp lệ, vì save có thể cũ, bị hỏng hoặc bị chỉnh sửa.

## 6. Unity serialization và các giới hạn cần hiểu

### 6.1. Inspector serialization khác hoàn toàn với file save

Unity dùng hệ thống serialization để lưu **scene, prefab, asset và field trong Inspector**. Hệ thống này giúp duy trì giá trị của `[SerializeField]` khi lưu scene hoặc xây dựng asset. Nó không có nghĩa rằng mọi thay đổi runtime ở component được **tự ghi vào file save người chơi**.

Ví dụ:

```csharp
using UnityEngine;

public sealed class EnemyView : MonoBehaviour
{
    [SerializeField] private int defaultHealth = 100; // Cấu hình prefab.
    private int currentHealth;                        // State runtime.

    private void Awake()
    {
        currentHealth = defaultHealth;
    }
}
```

Field `defaultHealth` được cấu hình trong Inspector/prefab. `currentHealth` khởi tạo khi game chạy. Người chơi đánh địch còn 20 máu **không khiến prefab asset tự lưu “20 máu”**; nếu game cần khôi phục HP của kẻ địch qua lần mở sau, phải thiết kế dữ liệu save với **ID của kẻ địch** và HP tương ứng.

### 6.2. JsonUtility phù hợp kiểu dữ liệu nào?

`JsonUtility` dùng các quy tắc serialization liên quan tới Unity. Đối với DTO đơn giản, hãy ưu tiên:

- Lớp `[Serializable]` chứa **field** kiểu nguyên thủy, chuỗi, enum, struct/lớp serializable và các `List<T>`/mảng được Unity hỗ trợ.
- Một lớp **wrapper** khi cần lưu danh sách ở cấp gốc, thay vì giả định có thể truyền trực tiếp mọi collection cho `JsonUtility.ToJson`.
- Tên field ổn định, có `schemaVersion` và quy tắc mặc định rõ ràng cho field mới.

Không nên cho rằng `JsonUtility` tự hỗ trợ đầy đủ `Dictionary<TKey, TValue>`, property thông thường, đồ thị tham chiếu tùy ý, đa hình phức tạp hay mọi kiểu dữ liệu của thư viện .NET. Khi cần những cấu trúc đó, hãy **thiết kế DTO chuyển đổi** (ví dụ danh sách cặp item ID–số lượng) hoặc chọn serializer phù hợp với yêu cầu sản phẩm và nền tảng.

Ví dụ inventory save:

```csharp
using System;
using System.Collections.Generic;

[Serializable]
public sealed class ItemStackSave
{
    public string itemId;
    public int quantity;
}

[Serializable]
public sealed class InventorySave
{
    public List<ItemStackSave> items = new List<ItemStackSave>();
}
```

Dùng `itemId` thay cho tham chiếu tới `ItemDefinition` ScriptableObject hoặc component item đang sống. Khi nạp, hệ thống inventory tra cứu `itemId`, xác nhận `quantity > 0` và asset định nghĩa vật phẩm tồn tại trong phiên bản game hiện tại.

### 6.3. ScriptableObject không phải file save theo mặc định

Có thể serialize dữ liệu cấu hình trong một `ScriptableObject` asset, nhưng asset đó thuộc **nội dung được đóng gói/phân phối** và không mặc định là nơi người chơi có quyền ghi bền vững. Trong build, việc thay field của một ScriptableObject runtime không phải phương pháp lưu tiến trình qua lần mở app tiếp theo.

Nếu cần lưu nội dung thiết kế có thể được biên tập từ công cụ Editor, hãy xác định đó là workflow tạo asset; nếu cần lưu tiến trình người chơi, dùng một hệ thống persistence được thiết kế cho runtime. Đừng nhầm **“Unity có thể serialize object này”** với **“người chơi có thể lưu nó từ bản build”**.

### 6.4. PlayerPrefs phù hợp với phạm vi nào?

`PlayerPrefs` là API lưu **giá trị nhỏ theo khóa** (như int, float, string), thường hữu ích cho âm lượng, chất lượng đồ họa hoặc tùy chọn điều khiển:

```csharp
PlayerPrefs.SetFloat("music_volume", 0.75f);
PlayerPrefs.Save();

float volume = PlayerPrefs.GetFloat("music_volume", 1f);
```

`PlayerPrefs` có cơ chế lưu theo nền tảng và **không phải kho dữ liệu mã hóa an toàn**. Không lưu mật khẩu, token hoặc thông tin bí mật chỉ vì API dễ dùng. Với save game có nhiều entity, inventory, phiên bản và nhiều slot, nên dùng định dạng/địa điểm lưu phù hợp hơn, thay vì hàng trăm khóa không có giao ước cập nhật nhất quán.

## 7. Phiên bản save, tính toàn vẹn và phục hồi lỗi

### 7.1. Schema version là hợp đồng với người chơi

Giả sử phiên bản save 1 chứa:

```json
{
  "schemaVersion": 1,
  "levelId": "forest",
  "currentHealth": 63,
  "coins": 28
}
```

Sang bản cập nhật, game thêm `unlockedSkills` và đổi quy tắc max HP. Có ba chính sách thường gặp:

1. **Tương thích ngược:** field mới có giá trị mặc định hợp lý; game đọc save cũ theo schema đã biết.
2. **Migration:** khi thấy `schemaVersion = 1`, chuyển dữ liệu qua từng bước có kiểm tra để tạo DTO schema mới rồi **chỉ ghi đè sau khi xác nhận chuyển thành công**.
3. **Không hỗ trợ:** báo rõ save quá cũ/không hợp lệ và cho lựa chọn phù hợp; tránh âm thầm xóa dữ liệu mà người chơi đã tích lũy.

Không thể chỉ nâng hằng `CurrentVersion` từ 1 lên 2 trong code rồi coi như đã migration. Cần quyết định ID nào thay đổi, field mới nhận giá trị gì, dữ liệu cũ nào phải loại bỏ, ảnh hưởng của cân bằng gameplay và cách đảm bảo người chơi không mất tiến trình.

### 7.2. Kiểm tra giá trị trước khi khôi phục

Một file JSON có thể bị sửa, hỏng hoặc chỉ còn một phần sau sự cố. Khi đọc:

- Kiểm tra đúng kiểu DTO, schema version và các field bắt buộc.
- Kiểm tra số lượng/giới hạn: `coins >= 0`, `0 <= health <= MaxHealth`, số item hợp lệ, không có dữ liệu vô hạn.
- Kiểm tra ID level, item, checkpoint có tồn tại trong nội dung của game hiện tại.
- Với save có danh sách lớn, đặt giới hạn độ dài để tránh tạo hàng triệu đối tượng ngoài dự kiến.
- Phân biệt **file chưa tồn tại** (lần chơi đầu) với **file tồn tại nhưng lỗi**; không tự coi mọi lỗi đọc là “game mới” rồi ghi đè save cũ.

**JSON không tự bảo đảm tính toàn vẹn hoặc bảo mật.** Một checksum có thể phát hiện một số trường hợp hỏng ngẫu nhiên nhưng không ngăn người chơi chủ động sửa file; mã hóa đơn giản cũng không bảo đảm chống gian lận. Với game online cần tính công bằng, dữ liệu quan trọng phải được xác thực và có chính sách lưu ở phía server phù hợp.

### 7.3. Khi nào cần lưu?

Một số thời điểm hợp lý: khi chạm checkpoint, hoàn thành màn, nhận phần thưởng quan trọng, thoát về menu, hoặc tự động lưu theo chu kỳ phù hợp. **Không nhất thiết ghi toàn bộ JSON mỗi frame**, vừa tốn I/O vừa tăng nguy cơ gặp file đang viết dở.

Với mobile, nên cân nhắc sự kiện `OnApplicationPause`/`OnApplicationFocus`, nhưng **không dựa duy nhất vào `OnApplicationQuit`** vì hệ điều hành có thể kết thúc ứng dụng mà không đi qua luồng thoát bình thường. Ghi ở các mốc quan trọng, tránh thao tác đĩa nặng trên main thread và đo thời gian lưu thực tế. Với một file lớn hoặc đồng bộ cloud, có thể cần quy trình bất đồng bộ và giao ước xử lý xung đột.

### 7.4. An toàn ghi file và nhiều slot

Một triển khai sản phẩm cần cân nhắc:

- Ghi **file tạm**, xác nhận dữ liệu có thể đọc/kiểm tra, rồi cập nhật file chính bằng thao tác phù hợp nền tảng.
- Giữ **backup bản lưu tốt gần nhất** để phục hồi khi file mới hỏng; không thay backup bằng file lỗi.
- Có **slot ID** và metadata (thời gian, level, phiên bản) tách biệt với dữ liệu gameplay chính nếu sản phẩm cần danh sách slot.
- Quy định người chơi chọn **tiếp tục, khôi phục backup hoặc tạo game mới** khi có lỗi.
- Nếu dùng cloud save, định nghĩa rõ quy tắc xung đột giữa hai thiết bị và không ghi đè dữ liệu mới một cách tùy tiện.

Các thao tác move/copy/replace file có mức hỗ trợ và khả năng nguyên tử khác nhau theo hệ điều hành. Cần kiểm tra trên thiết bị đích, nhất là Android, iOS, Web hoặc console; không suy ra tính an toàn của hệ thống lưu từ việc chạy đúng trên máy phát triển.

## 8. Lỗi thường gặp và cách chọn lớp dữ liệu đúng

| Hiện tượng | Sai lầm về ranh giới | Hướng sửa |
| --- | --- | --- |
| Mọi enemy dùng chung HP | Ghi current HP vào ScriptableObject cấu hình dùng chung | Mỗi enemy tạo `HealthModel`/`MonoBehaviour` state riêng; asset chỉ giữ max HP |
| Chuyển scene bị mất coin | Coin chỉ nằm trong component thuộc scene bị unload | Đặt state trong session manager hoặc khôi phục từ save; xác định vòng đời |
| Tắt game mất checkpoint | Chỉ gọi `DontDestroyOnLoad` mà không ghi bền vững | Tạo DTO checkpoint và thực hiện save khi checkpoint hoàn thành |
| Bản build thay đổi dữ liệu design asset sau Play | Dùng asset cấu hình như runtime state mutable | Giữ runtime state riêng, chỉ tham chiếu config khi đọc |
| Save JSON có `levelId` nhưng load scene báo lỗi | ID cũ, đổi tên scene hoặc chưa có trong build | Tra map ID → scene đã biết, có migration/fallback hợp lệ |
| Bản save không có item sau khi nạp | Lưu thẳng `Dictionary` hoặc property không được serializer hỗ trợ | Chuyển thành DTO với danh sách field serializable |
| Load được file nhưng HP vượt max | Không validate dữ liệu và chưa có chính sách khi balance thay đổi | Kiểm tra giới hạn; áp chính sách clamp/migration có chủ đích |
| Dữ liệu lưu bị mất sau crash | Ghi trực tiếp file chính, không backup/commit | Dùng file tạm, xác nhận, backup và phục hồi lỗi |
| Prefab reference trong save không khôi phục | Lưu runtime `GameObject` hoặc instance ID | Lưu prefab/item ID, spawn lại từ nội dung hiện tại |
| PlayerPrefs chứa token đăng nhập | Dùng storage không bảo mật cho bí mật | Dùng cơ chế bảo vệ thông tin xác thực phù hợp nền tảng/backend |

## 9. Thực hành: thiết kế lớp dữ liệu cho game có checkpoint

### 9.1. Đề bài

Giả sử một game Unity có hai scene `Forest` và `Dungeon`, nhân vật chính dùng asset cấu hình:

```text
PlayerBalanceConfig:
    MaxHealth = 120
    StartingCoins = 15
    RunSpeed = 5.5
```

Khi bắt đầu game mới, runtime state có `health = 120`, `coins = 15`, `levelId = "forest"`. Người chơi nhận **30 sát thương** và nhặt **25 coins**, rồi chạm checkpoint `camp_a` trong `Forest`. Game lưu bản tiến trình dạng JSON. Người chơi sau đó đóng ứng dụng và mở lại. Ở một bản cập nhật giả định, đội thiết kế giảm `MaxHealth` thành **80** nhưng vẫn muốn đọc được save cũ với quy tắc **clamp máu tối đa theo config mới**.

**Yêu cầu:**

1. Phân loại `MaxHealth`, `RunSpeed`, `CurrentHealth`, `Coins`, `CheckpointId`, `Transform` của player và slider thanh HP theo cấu hình/runtime/save. Chỉ ra dữ liệu nào thuộc nhiều lớp với vai trò khác nhau.
2. Tính `CurrentHealth` và `Coins` ở thời điểm checkpoint. Viết một DTO JSON tối thiểu có `schemaVersion = 1`, `levelId`, `checkpointId`, `currentHealth`, `coins`.
3. Sau khi mở game bằng bản cập nhật có `MaxHealth = 80`, máu runtime được khôi phục là bao nhiêu nếu áp dụng chính sách clamp nói trên? Có cần ghi `RunSpeed` vào save không, và vì sao?
4. Nêu cách khôi phục vị trí nhân vật trong `Forest` từ `checkpointId = "camp_a"` mà không serialize `Transform` runtime.
5. Phân tích hai lỗi: (a) file save bị hỏng một nửa; (b) `checkpointId` không còn tồn tại sau bản cập nhật. Đề xuất UI hoặc cách xử lý phù hợp.
6. Lựa chọn thời điểm lưu khi người chơi hoàn thành màn hoặc app bị đưa vào nền. Vì sao chỉ lưu ở `OnApplicationQuit` là không đủ trên mobile?

### 9.2. Tự đối chiếu

**Câu 1.** `MaxHealth` và `RunSpeed` thuộc **cấu hình thiết kế**. `CurrentHealth` và số coin đang có thuộc **runtime state**; bản save ghi các giá trị cần khôi phục. `CheckpointId` là một giá trị tiến trình runtime khi chạm checkpoint và **được snapshot vào save**. `Transform`/slider là các đối tượng engine thuộc scene/UI lúc chạy, không phải tham chiếu bền vững nên không đưa trực tiếp vào DTO save. Slider chỉ phản ánh `CurrentHealth/MaxHealth` (cẩn thận max > 0), không là nguồn chân lý.

**Câu 2.** `CurrentHealth = 120 - 30 = 90`; `Coins = 15 + 25 = 40`. DTO ví dụ:

```json
{
  "schemaVersion": 1,
  "levelId": "forest",
  "checkpointId": "camp_a",
  "currentHealth": 90,
  "coins": 40
}
```

**Câu 3.** Với cấu hình mới `MaxHealth = 80`, `CurrentHealth = min(90, 80) = 80`. Đây là **quy tắc xử lý được nêu trong đề**, không phải Unity tự áp dụng. `RunSpeed` không cần ghi nếu vẫn lấy từ config hiện tại và người chơi không có cơ chế nâng cấp chỉ số đó; nếu game có nâng cấp tốc độ bền vững, hãy lưu **mức nâng cấp/ID hiệu ứng** rồi tính tốc độ hiệu dụng khi nạp.

**Câu 4.** Sau khi load scene Forest, tìm điểm checkpoint được đăng ký với ID `"camp_a"`, xác nhận hợp lệ, rồi spawn hoặc di chuyển nhân vật tới tọa độ của điểm đó. Dùng bảng map checkpoint ID → Transform hợp lệ trong scene hiện tại; lưu **ID**, không serialize reference tới Transform của lần chạy cũ.

**Câu 5.** (a) Nếu JSON hỏng, hệ thống không nên ghi đè âm thầm: thử bản backup đã xác nhận, thông báo để người chơi chọn và ghi log lỗi đọc. (b) Nếu ID checkpoint cũ không còn, dùng **migration/map ID cũ sang mới** hoặc fallback checkpoint an toàn theo thiết kế; báo rõ khi phải đặt lại vị trí, tránh tự spawn vào tọa độ không hợp lệ.

**Câu 6.** Nên lưu ở checkpoint/hoàn thành màn và các điểm quan trọng, kết hợp xử lý app pause nếu phù hợp. Mobile có thể bị OS chấm dứt mà không gọi `OnApplicationQuit`; việc đợi đến lúc quit để ghi file có nguy cơ mất tiến trình. Tần suất/khối lượng ghi phải phù hợp hiệu năng thiết bị đích.

### 9.3. Checklist đánh giá

- Phân biệt được **nguồn quy tắc**, **giá trị đang sống** và **ảnh chụp bền vững**; không dùng chung một đối tượng mutable làm cả ba mà không có giao ước.
- Biết dùng **ScriptableObject asset** cho cấu hình dùng chung và **class/MonoBehaviour** cho trạng thái phiên chơi có vòng đời rõ.
- Có DTO **`[Serializable]`** phù hợp với `JsonUtility`, ID ổn định, schema version và đường dẫn lưu hợp lệ.
- Không lưu tham chiếu `GameObject`, `Transform`, prefab instance hoặc `GetInstanceID()` như khóa khôi phục giữa hai lần chạy.
- Phân biệt **serialization** với **ghi bền vững**, và kiểm tra dữ liệu trước khi tạo scene/prefab từ save.
- Thiết kế được cách lưu an toàn, fallback, backup và migration cho game phát hành.
- Kiểm thử được luồng game mới → chơi → save → thoát app → load → tiếp tục trên thiết bị đích.

**Kết quả cần đạt:** người học xác định đúng dữ liệu nào thuộc cấu hình, runtime và save trong một dự án Unity; thiết kế được luồng `ScriptableObject` → model C# → DTO JSON → file save → khôi phục runtime; kiểm soát scene, GameObject, prefab và tham chiếu hợp lệ; đồng thời xử lý versioning, dữ liệu hỏng và giới hạn nền tảng khi lưu tiến trình trò chơi.
