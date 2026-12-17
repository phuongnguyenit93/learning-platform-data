# Xây dựng nhiệm vụ, mục tiêu và tiến trình mở khóa

Một game Unity có thể yêu cầu người chơi **thu thập 3 cây thuốc**, **trò chuyện với người hướng dẫn**, rồi mới **mở khóa khu rừng**. Bài toán không dừng ở việc tăng một biến đếm: người chơi có thể nhận nhiệm vụ muộn, nhặt cùng một vật phẩm hai lần do callback trùng, thoát game trước khi hoàn tất hoặc chuyển Scene trong lúc cửa đang mở. Khi số lượng nhiệm vụ tăng, việc viết một chuỗi `if` trực tiếp trong từng NPC hay cánh cửa sẽ khó mở rộng và khó kiểm chứng.

Bài thuộc chương **Hệ thống gameplay** của **GAME_UNITY**, trong bối cảnh xây dựng và phát hành trò chơi bằng Unity: tổ chức Scene, GameObject, Prefab, viết C# trên `MonoBehaviour`, kết hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ thiết kế một hệ **quest → objectives → progression/unlocks** có dữ liệu định nghĩa riêng, trạng thái runtime riêng, sự kiện gameplay đã xác nhận, và tệp lưu tiến độ đơn giản. Đây là mẫu học tập **offline/single-player**, không tự giải quyết an toàn mạng hay nền kinh tế nhiều người chơi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Tách **định nghĩa nhiệm vụ** khỏi **trạng thái tiến độ của người chơi**.
- Mô hình hóa nhiệm vụ theo các trạng thái `Locked`, `Available`, `Active` và `Completed`; phân biệt điều kiện nhận nhiệm vụ với điều kiện hoàn tất.
- Thiết kế nhiều mục tiêu thuộc các loại **Collect**, **Defeat** và **Interact**, có ID ổn định và số lượng bắt buộc.
- Gửi tín hiệu tiến độ từ **sự kiện gameplay thành công** thay vì tự dò toàn bộ Scene mỗi frame.
- Kiểm soát mở khóa bằng **điều kiện tiên quyết** và **unlock key** được suy ra từ các nhiệm vụ đã hoàn thành.
- Dùng `ScriptableObject` để tác giả nội dung cấu hình quest, một `QuestManager` để cập nhật trạng thái và một UI đọc dữ liệu.
- Lưu/khôi phục tiến độ qua `JsonUtility` và `Application.persistentDataPath`, nhận biết giới hạn của tệp lưu local.
- Thử nghiệm nhận nhiệm vụ, cập nhật từng mục tiêu, mở khóa chuỗi nhiệm vụ, tải lại dữ liệu và chống đếm trùng.

## 2. Phân biệt quest, objective, progression và reward

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Quest (nhiệm vụ)** | Người chơi cần hoàn thành một việc có ý nghĩa gì? | “Chuẩn bị chuyến thám hiểm”. |
| **Objective (mục tiêu)** | Điều kiện đo được để xem quest tiến triển ra sao? | Nhặt `herb` 3 lần; tương tác `camp_npc` 1 lần. |
| **Prerequisite (điều kiện tiên quyết)** | Quest nào phải hoàn tất trước khi quest này xuất hiện/nhận được? | Hoàn tất “Chuẩn bị” mới nhận “Dọn đường”. |
| **Progress (tiến độ)** | Người chơi hiện đã đạt bao nhiêu? | Thu thập 2/3 cây thuốc. |
| **Reward/Unlock** | Hoàn tất mở ra quyền truy cập hoặc phần thưởng nào? | Khóa mở `workshop_access` hoặc `forest_gate`. |
| **Save data** | Dữ liệu nào cần sống qua lần chạy hoặc tải Scene? | Quest Active, Completed, số mục tiêu đã hoàn tất. |

**Quest không phải Objective.** Quest có thể chứa nhiều objective; chỉ khi **tất cả mục tiêu bắt buộc** đạt điều kiện thì quest mới Completed trong mô hình của bài. Những hệ thống nâng cao có thể có objective tùy chọn, nhánh lựa chọn, thời hạn hoặc mục tiêu theo thứ tự; chúng cần quy tắc riêng thay vì gắn tùy tiện vào cùng biến đếm.

```mermaid
flowchart LR
    E["Gameplay event đã xác nhận<br/>Collect / Defeat / Interact"]
    M["QuestManager<br/>lọc active objectives"]
    P["Runtime progress<br/>số lượng và status"]
    C{"Đủ tất cả objective?"}
    U["Complete quest<br/>mở prerequisite tiếp theo"]
    K["Unlock keys<br/>cửa, tính năng, khu vực"]
    S["Save data<br/>persistentDataPath"]
    E --> M --> P --> C
    C -->|"Chưa"| S
    C -->|"Đủ"| U --> K
    U --> S
```

**Điểm mấu chốt:** event chỉ phản ánh một hành động gameplay **đã được xác nhận**. QuestManager quyết định nó có thuộc một objective đang Active hay không, cập nhật tiến độ, rồi thông báo cho UI và hệ thống mở khóa.

## 3. Thiết kế trạng thái nhiệm vụ

Chọn bốn trạng thái:

| Trạng thái | Ý nghĩa | Hành động hợp lệ |
| --- | --- | --- |
| **Locked** | Chưa thỏa prerequisite. | Không nhận và không tích lũy tiến độ. |
| **Available** | Có thể nhận nhưng chưa nhận. | Người chơi `Accept`, chuyển sang Active. |
| **Active** | Đang theo dõi mục tiêu. | Tiến độ tăng khi có event đúng loại/target. |
| **Completed** | Tất cả objective bắt buộc đã đạt. | Mở prerequisite và unlock key, không đếm lại. |

```mermaid
stateDiagram-v2
    [*] --> Locked
    Locked --> Available: Đủ prerequisite
    Available --> Active: Accept quest
    Active --> Active: Event hợp lệ / tăng progress
    Active --> Completed: Đủ mọi objective
    Completed --> [*]
```

**Không có trạng thái “Failed”, “Abandoned” hoặc “TurnedIn” trong demo.** Nếu game muốn người chơi quay lại NPC để nộp, hãy tách **ReadyToTurnIn → Completed**. Nếu có nhiệm vụ lặp hàng ngày, cần quy tắc reset, định danh lượt thực hiện và thưởng. Đừng cố biểu diễn tất cả bằng một flag `isDone`.

### 3.1. Nguyên tắc bất biến

- `Locked` và `Available` **không nhận progress** trong mẫu này.
- `Completed` **không nhận progress lần nữa** và không thực hiện lại một reward không thể lặp.
- Mỗi `questId` là duy nhất; mỗi `objectiveId` trong một quest cũng duy nhất.
- `requiredCount >= 1`; progress được giới hạn trong `[0, requiredCount]`.
- Quest chỉ được `Available` khi **mọi prerequisite** ở `Completed`.
- Không thiết kế chu trình prerequisite kiểu `A → B → A`, vì không quest nào trong chu trình có thể được mở khóa từ trạng thái ban đầu.

Mô hình này hỗ trợ tiến trình **một chiều**. Reset toàn bộ tiến độ là một thao tác có chủ đích, không phải chuyển trạng thái bình thường của quest.

## 4. Kiến trúc dữ liệu: ScriptableObject và runtime state

Nên tách ba lớp dữ liệu:

1. **`QuestDefinition` (Asset):** ID, tên, mô tả, prerequisite, các objective, unlock key. Đây là **dữ liệu cấu hình dùng chung**, không chứa counter đang chơi.
2. **`QuestRuntime` (trong QuestManager):** trạng thái nhiệm vụ và số đếm objective **của lần chơi cụ thể**.
3. **`QuestSaveFile` (JSON):** phiên bản schema, ID và số đếm cần lưu; không serialize trực tiếp mọi GameObject/Transform trong Scene.

```text
Assets/GameData/Quests/
├── Q_GatherHerbs.asset
└── Q_ClearPath.asset

Trong Play Mode:
QuestManager
├── q_gather_herbs : Active / herb=2, camp_npc=0
└── q_clear_path   : Locked / slime=0

Trong ổ dữ liệu người chơi:
quest-progress.json
```

`ScriptableObject` là lựa chọn tốt cho **data authoring**, nhưng thay đổi một trường tiến độ trực tiếp trên Asset khi Play có thể dẫn tới trạng thái chia sẻ ngoài ý muốn giữa nhiều người chơi, Prefab/Scene hoặc lần thử trong Editor. Counter phải nằm trong instance runtime/save.

### 4.1. ID ổn định và tương thích save

| Thuộc tính | Ví dụ | Quy tắc |
| --- | --- | --- |
| Quest ID | `q_gather_herbs` | Ổn định, không dùng tên hiển thị làm khóa save. |
| Objective ID | `collect_herbs` | Duy nhất **trong quest**, không nhất thiết toàn dự án. |
| Event Target ID | `herb` | Định danh **loại sự kiện/đối tượng** mà objective cần đếm. |
| Unlock key | `forest_gate` | Dùng để truy vấn quyền truy cập đã mở; không bắt buộc trùng tên Scene. |

Đổi `title` có thể an toàn với save; đổi `questId`/`objectiveId` khiến dữ liệu cũ không tìm đúng mục tiêu nếu không có **migration**. Hãy duy trì một quy ước ID trong nhóm, review thay đổi dữ liệu và đưa tệp `.meta` của các Quest Asset vào version control.

## 5. Code 1 — Định nghĩa nhiệm vụ bằng `QuestDefinition.cs`

Tạo tệp `Assets/Scripts/QuestDefinition.cs`:

```csharp
using System;
using UnityEngine;

public enum QuestSignalType
{
    Collect,
    Defeat,
    Interact
}

[Serializable]
public sealed class ObjectiveDefinition
{
    [SerializeField] private string objectiveId;
    [SerializeField] private QuestSignalType signalType;
    [SerializeField] private string targetId;
    [SerializeField, Min(1)] private int requiredCount = 1;

    public string Id => objectiveId;
    public QuestSignalType SignalType => signalType;
    public string TargetId => targetId;
    public int RequiredCount => Mathf.Max(1, requiredCount);
}

[CreateAssetMenu(
    fileName = "QuestDefinition",
    menuName = "GAME_UNITY/Gameplay/Quest Definition")]
public sealed class QuestDefinition : ScriptableObject
{
    [SerializeField] private string questId;
    [SerializeField] private string title;
    [TextArea(2, 5)]
    [SerializeField] private string description;
    [SerializeField] private QuestDefinition[] prerequisites;
    [SerializeField] private ObjectiveDefinition[] objectives;
    [SerializeField] private string[] unlockKeys;

    public string Id => questId;
    public string Title => title;
    public string Description => description;
    public QuestDefinition[] Prerequisites => prerequisites;
    public ObjectiveDefinition[] Objectives => objectives;
    public string[] UnlockKeys => unlockKeys;
}
```

**Giải thích:**

- `[CreateAssetMenu]` cho phép tạo dữ liệu bằng **Assets > Create > GAME_UNITY > Gameplay > Quest Definition**.
- `ObjectiveDefinition` là một class `[Serializable]` được lưu bên trong Quest Asset.
- `signalType + targetId` giúp phân biệt “Collect herb” với “Defeat slime”, ngay cả khi hai hành động cùng làm tăng một bộ đếm.
- `prerequisites` giữ tham chiếu **Asset quest khác**, nhưng runtime chỉ dùng **ID** để đối chiếu trạng thái đã Completed.
- `unlockKeys` là danh sách quyền được mở khi quest Completed. Nó **không tự cộng vàng hay tạo Item**; phần thưởng có tác dụng phụ sẽ cần hệ thống xử lý một lần an toàn riêng.

Các field ID được điền ở Inspector. **Đừng dùng `GetInstanceID()`, tên GameObject hoặc thứ tự phần tử mảng làm ID lưu dài hạn**: chúng có thể thay đổi sau khi build, chuyển Scene hoặc sắp xếp lại dữ liệu.

## 6. Code 2 — `QuestManager.cs`: trạng thái, sự kiện, save và unlock

Tệp này dài hơn vì minh họa trọn luồng từ cấu hình đến tiến độ. Phần runtime chỉ giữ **số đếm trong RAM**, còn JSON lưu theo ID; không giữ tham chiếu GameObject trong save.

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

public enum QuestStatus
{
    Locked,
    Available,
    Active,
    Completed
}

[Serializable]
public sealed class ObjectiveSaveEntry
{
    public string objectiveId;
    public int count;
}

[Serializable]
public sealed class QuestSaveEntry
{
    public string questId;
    public QuestStatus status;
    public List<ObjectiveSaveEntry> objectives =
        new List<ObjectiveSaveEntry>();
}

[Serializable]
public sealed class QuestSaveFile
{
    public int version = 1;
    public List<QuestSaveEntry> quests =
        new List<QuestSaveEntry>();
}

public sealed class QuestManager : MonoBehaviour
{
    [SerializeField] private QuestDefinition[] catalog;

    public event Action Changed;

    private sealed class QuestRuntime
    {
        public readonly QuestDefinition Definition;
        public readonly int[] Counts;
        public QuestStatus Status = QuestStatus.Locked;

        public QuestRuntime(QuestDefinition definition)
        {
            Definition = definition;
            Counts = new int[definition.Objectives.Length];
        }
    }

    private readonly Dictionary<string, QuestRuntime> states =
        new Dictionary<string, QuestRuntime>();

    private string SavePath => Path.Combine(
        Application.persistentDataPath, "quest-progress.json");

    private void Awake()
    {
        BuildCatalog();
        Load();
        RefreshAvailability();
    }

    private void BuildCatalog()
    {
        states.Clear();

        if (catalog == null)
            return;

        foreach (QuestDefinition definition in catalog)
        {
            if (definition == null ||
                string.IsNullOrWhiteSpace(definition.Id) ||
                definition.Objectives == null ||
                definition.Objectives.Length == 0)
            {
                Debug.LogError("Quest thiếu ID/objectives.", this);
                continue;
            }

            if (states.ContainsKey(definition.Id))
            {
                Debug.LogError(
                    "Quest ID trùng: " + definition.Id, this);
                continue;
            }

            var objectiveIds = new HashSet<string>();
            bool valid = true;

            foreach (ObjectiveDefinition objective
                     in definition.Objectives)
            {
                if (objective == null ||
                    string.IsNullOrWhiteSpace(objective.Id) ||
                    string.IsNullOrWhiteSpace(objective.TargetId) ||
                    !objectiveIds.Add(objective.Id))
                {
                    valid = false;
                    break;
                }
            }

            if (!valid)
            {
                Debug.LogError(
                    "Objective ID hoặc Target ID không hợp lệ: " +
                    definition.Id, this);
                continue;
            }

            states.Add(definition.Id, new QuestRuntime(definition));
        }
    }

    private bool PrerequisitesCompleted(QuestDefinition definition)
    {
        QuestDefinition[] dependencies = definition.Prerequisites;
        if (dependencies == null)
            return true;

        foreach (QuestDefinition dependency in dependencies)
        {
            if (dependency == null ||
                !states.TryGetValue(dependency.Id, out QuestRuntime state) ||
                state.Status != QuestStatus.Completed)
            {
                return false;
            }
        }
        return true;
    }

    private void RefreshAvailability()
    {
        foreach (QuestRuntime state in states.Values)
        {
            if (state.Status == QuestStatus.Locked &&
                PrerequisitesCompleted(state.Definition))
            {
                state.Status = QuestStatus.Available;
            }
        }
    }

    public QuestStatus GetStatus(QuestDefinition definition)
    {
        if (definition != null &&
            states.TryGetValue(definition.Id, out QuestRuntime state))
        {
            return state.Status;
        }
        return QuestStatus.Locked;
    }

    public int GetProgress(QuestDefinition definition, int objectiveIndex)
    {
        if (definition != null &&
            states.TryGetValue(definition.Id, out QuestRuntime state) &&
            objectiveIndex >= 0 &&
            objectiveIndex < state.Counts.Length)
        {
            return state.Counts[objectiveIndex];
        }
        return 0;
    }

    public bool TryAccept(string questId)
    {
        if (string.IsNullOrEmpty(questId) ||
            !states.TryGetValue(questId, out QuestRuntime state) ||
            state.Status != QuestStatus.Available)
        {
            return false;
        }

        state.Status = QuestStatus.Active;
        Save();
        Changed?.Invoke();
        return true;
    }

    public void Report(
        QuestSignalType signalType, string targetId, int amount = 1)
    {
        if (string.IsNullOrWhiteSpace(targetId) || amount <= 0)
            return;

        bool changed = false;
        bool completedAny = false;

        foreach (QuestRuntime state in states.Values)
        {
            if (state.Status != QuestStatus.Active)
                continue;

            ObjectiveDefinition[] objectives =
                state.Definition.Objectives;
            bool changedThisQuest = false;

            for (int i = 0; i < objectives.Length; i++)
            {
                ObjectiveDefinition objective = objectives[i];
                if (objective.SignalType != signalType ||
                    objective.TargetId != targetId)
                    continue;

                int remaining = objective.RequiredCount - state.Counts[i];
                if (remaining <= 0)
                    continue;

                state.Counts[i] += Mathf.Min(amount, remaining);
                changedThisQuest = true;
                changed = true;
            }

            if (!changedThisQuest)
                continue;

            bool allComplete = true;
            for (int i = 0; i < objectives.Length; i++)
            {
                if (state.Counts[i] < objectives[i].RequiredCount)
                {
                    allComplete = false;
                    break;
                }
            }

            if (allComplete)
            {
                state.Status = QuestStatus.Completed;
                completedAny = true;
                Debug.Log(
                    "Quest completed: " + state.Definition.Id, this);
            }
        }

        if (!changed)
            return;

        if (completedAny)
            RefreshAvailability();

        Save(); // Demo nhỏ: lưu mỗi lần progress thay đổi.
        Changed?.Invoke();
    }

    public bool IsUnlocked(string unlockKey)
    {
        if (string.IsNullOrWhiteSpace(unlockKey))
            return false;

        foreach (QuestRuntime state in states.Values)
        {
            if (state.Status != QuestStatus.Completed)
                continue;

            string[] keys = state.Definition.UnlockKeys;
            if (keys == null)
                continue;

            foreach (string key in keys)
            {
                if (string.Equals(
                    key, unlockKey, StringComparison.Ordinal))
                {
                    return true;
                }
            }
        }
        return false;
    }

    private void Save()
    {
        var file = new QuestSaveFile();

        foreach (QuestRuntime state in states.Values)
        {
            var entry = new QuestSaveEntry
            {
                questId = state.Definition.Id,
                status = state.Status
            };

            ObjectiveDefinition[] objectives =
                state.Definition.Objectives;

            for (int i = 0; i < objectives.Length; i++)
            {
                entry.objectives.Add(new ObjectiveSaveEntry
                {
                    objectiveId = objectives[i].Id,
                    count = state.Counts[i]
                });
            }
            file.quests.Add(entry);
        }

        try
        {
            File.WriteAllText(
                SavePath, JsonUtility.ToJson(file, true));
        }
        catch (Exception exception)
        {
            Debug.LogWarning(
                "Không lưu được quest progress: " +
                exception.Message, this);
        }
    }

    private void Load()
    {
        if (!File.Exists(SavePath))
            return;

        try
        {
            QuestSaveFile file = JsonUtility.FromJson<QuestSaveFile>(
                File.ReadAllText(SavePath));

            if (file == null || file.version != 1 ||
                file.quests == null)
            {
                Debug.LogWarning(
                    "Quest save sai schema version.", this);
                return;
            }

            foreach (QuestSaveEntry entry in file.quests)
            {
                if (entry == null ||
                    string.IsNullOrEmpty(entry.questId) ||
                    !states.TryGetValue(
                        entry.questId, out QuestRuntime state))
                {
                    continue;
                }

                if (entry.status == QuestStatus.Active ||
                    entry.status == QuestStatus.Completed)
                {
                    state.Status = entry.status;
                }

                if (entry.objectives != null)
                {
                    ObjectiveDefinition[] objectives =
                        state.Definition.Objectives;

                    for (int i = 0; i < objectives.Length; i++)
                    {
                        foreach (ObjectiveSaveEntry saved
                                 in entry.objectives)
                        {
                            if (saved != null &&
                                saved.objectiveId == objectives[i].Id)
                            {
                                state.Counts[i] = Mathf.Clamp(
                                    saved.count,
                                    0,
                                    objectives[i].RequiredCount);
                                break;
                            }
                        }
                    }
                }

                // Completed là trạng thái đã ghi nhận;
                // chuẩn hóa counter để UI nhất quán với nó.
                if (state.Status == QuestStatus.Completed)
                {
                    for (int i = 0; i < state.Counts.Length; i++)
                    {
                        state.Counts[i] =
                            state.Definition.Objectives[i].RequiredCount;
                    }
                }
            }
        }
        catch (Exception exception)
        {
            Debug.LogWarning(
                "Không đọc được quest progress: " +
                exception.Message, this);
        }
    }

    [ContextMenu("Reset Quest Progress (Practice)")]
    public void ResetProgress()
    {
        foreach (QuestRuntime state in states.Values)
        {
            state.Status = QuestStatus.Locked;
            Array.Clear(state.Counts, 0, state.Counts.Length);
        }

        RefreshAvailability();
        Save();
        Changed?.Invoke();
    }
}
```

### 6.1. Các điểm quyết định trong code

- **`BuildCatalog`** kiểm tra ID quest và objective trước khi tạo runtime. Một definition thiếu objective hoặc ID trùng được bỏ qua để không làm hỏng Dictionary.
- **`PrerequisitesCompleted`** yêu cầu *mọi* quest tiên quyết có mặt trong catalog và đã Completed. Một reference bị thiếu hoặc chu trình dependency sẽ khiến quest không mở được; demo chưa có thuật toán tự phát hiện chu trình.
- **`TryAccept`** chỉ nhận nhiệm vụ `Available`. Sự kiện xảy ra **trước khi nhận nhiệm vụ** không tự được tính; nếu game cần “tiến độ hồi tố”, phải thiết kế nguồn dữ liệu inventory/achievement để đồng bộ riêng.
- **`Report`** chỉ tăng objective của quest `Active`. Bộ đếm được chặn tại `requiredCount`; khi hoàn thành, trạng thái chuyển `Completed` và `RefreshAvailability` mở các quest tiếp theo.
- **`IsUnlocked`** **suy ra quyền truy cập** từ các quest Completed thay vì lưu và cấp một phần thưởng lần nữa mỗi khi load. Cách này tránh phát lại unlock do save/load.
- **`Changed`** thông báo sau khi trạng thái/progress thay đổi để UI, cửa hoặc map cập nhật. Listener không cần tự sửa trạng thái quest.
- **`ResetProgress`** chỉ dùng trong bài thực hành để xóa toàn bộ tiến độ trong bộ nhớ và ghi lại save mới; không nên đưa nút Reset không bảo vệ vào game phát hành.

### 6.2. Ranh giới đúng của một event gameplay

`QuestManager.Report` là cửa vào của tiến độ, **không phải nơi xác nhận vật phẩm đã vào inventory hay kẻ địch thực sự chết**. Ví dụ:

```csharp
// Trong hệ Inventory: chỉ báo sau khi thêm item thành công.
bool added = inventory.TryAdd("herb", 1);
if (added)
{
    quests.Report(QuestSignalType.Collect, "herb", 1);
}

// Trong hệ Health/Combat: chỉ báo khi enemy chuyển sang Dead
// lần đầu, không báo mỗi lần nhận damage.
quests.Report(QuestSignalType.Defeat, "slime", 1);
```

Đoạn mã trên mang tính **minh họa tích hợp**; `inventory` và `quests` là các đối tượng do hệ gameplay của dự án sở hữu. Không copy nguyên đoạn khi chưa có lớp Inventory và kiểm soát sự kiện chết.

**Lỗi phổ biến:** cả `OnTriggerEnter` của item lẫn nút UI “Nhặt” cùng báo `Collect` cho **một** vật thể. Khi đó quest tăng 2 thay vì 1. Hãy đặt **một nguồn phát có thẩm quyền** sau thao tác thành công, có cờ `consumed` hoặc transaction ID nếu cần. Demo không thể tự phát hiện mọi event bị gửi trùng chỉ dựa trên `targetId = "herb"`, vì người chơi hợp lệ có thể nhặt nhiều cây thuốc giống nhau.

## 7. Lưu và tải tiến trình: những gì cần hiểu

`Application.persistentDataPath` trỏ tới vùng lưu dành cho ứng dụng trên nền tảng đang chạy; `JsonUtility` chuyển những class `[Serializable]` chứa field thích hợp thành JSON. Trong ví dụ, save mô tả gần như sau:

```json
{
  "version": 1,
  "quests": [
    {
      "questId": "q_gather_herbs",
      "status": 2,
      "objectives": [
        {"objectiveId": "collect_herbs", "count": 2},
        {"objectiveId": "talk_to_mentor", "count": 0}
      ]
    },
    {
      "questId": "q_clear_path",
      "status": 0,
      "objectives": [
        {"objectiveId": "defeat_slimes", "count": 0}
      ]
    }
  ]
}
```

Ở ví dụ này, enum `QuestStatus` tuần tự có giá trị số: `Locked=0`, `Available=1`, `Active=2`, `Completed=3`. Đây là **định dạng minh họa theo mã hiện tại**; khi phát hành thật, phải cân nhắc thay đổi enum/schema và migration trước khi sửa thứ tự giá trị.

### 7.1. Quy tắc đọc dữ liệu cũ

- **Tìm theo `questId`/`objectiveId`**, không theo index trong Inspector.
- Nếu objective được tăng required từ 3 lên 5, dữ liệu cũ `2` vẫn tương ứng 2/5.
- Nếu objective bị xóa/đổi ID, số đếm cũ không còn ánh xạ được nếu chưa viết migration.
- Nếu quest đã Completed trong save, demo giữ nó Completed và chuẩn hóa counter. Đây là lựa chọn đơn giản cho nhiệm vụ không lặp; sản phẩm có thể cần quy tắc versioning khác.
- Save lỗi định dạng được cảnh báo và manager chạy trạng thái mới. Đừng âm thầm ghi đè tệp hỏng trong bản phát hành nếu còn cần cho phép người dùng khôi phục.

### 7.2. Giới hạn quan trọng của cách lưu đơn giản

Mẫu `File.WriteAllText` giúp thấy rõ cơ chế, nhưng chưa phải hệ save production:

1. **Không bảo đảm ghi nguyên tử:** ứng dụng tắt giữa lúc ghi có thể làm tệp thiếu dữ liệu. Cần chiến lược tệp tạm, backup và thay thế an toàn phù hợp nền tảng.
2. **Không chống gian lận:** JSON local có thể bị sửa. Với game online hoặc giao dịch giá trị cao, phần thưởng/tiến độ phải được hệ thống máy chủ có thẩm quyền xác nhận.
3. **Không kiểm soát tần suất ghi:** gọi `Save` mỗi lần nhặt vật phẩm là chấp nhận được với demo nhỏ, nhưng game lớn có thể cần debounce/batch, flush ở checkpoint và xử lý suspend/quit.
4. **Không quản lý nhiều profile/slot:** cần tên file/đường dẫn tách theo người chơi, bảo vệ dữ liệu đúng profile.
5. **Không tự xử lý xung đột cloud save:** hai thiết bị cùng ghi có thể tạo trạng thái mâu thuẫn; cần chính sách merge/last-write/authoritative riêng.

**Đừng lưu tham chiếu `GameObject`, `Transform` hoặc `ScriptableObject` vào JSON rồi kỳ vọng chúng tự khôi phục đúng sau khi tải Scene.** Save nên chứa các ID và dữ liệu nguyên thủy; hệ thống runtime tìm lại Asset qua catalog và đối tượng Scene qua một lớp mapping thích hợp.

## 8. Thực hành: chuỗi hai nhiệm vụ mở khóa

Ta dựng một bài học không cần Inventory, Combat hoặc Input System hoàn chỉnh. Nút UI demo sẽ **giả lập tín hiệu thành công** để kiểm chứng QuestManager. Sau đó mới nối vào nhặt vật phẩm, hạ kẻ địch hoặc NPC trong Scene.

### 8.1. Dữ liệu hai nhiệm vụ

Tạo hai Quest Asset bằng menu **Assets > Create > GAME_UNITY > Gameplay > Quest Definition**:

| Thuộc tính | `Q_GatherHerbs.asset` | `Q_ClearPath.asset` |
| --- | --- | --- |
| Quest ID | `q_gather_herbs` | `q_clear_path` |
| Title | Chuẩn bị thảo dược | Dọn đường vào rừng |
| Prerequisites | Rỗng | Tham chiếu `Q_GatherHerbs.asset` |
| Objective 1 | ID `collect_herbs`; `Collect`; Target `herb`; Required `3` | ID `defeat_slimes`; `Defeat`; Target `slime`; Required `2` |
| Objective 2 | ID `talk_to_mentor`; `Interact`; Target `camp_npc`; Required `1` | Không có |
| Unlock Keys | `workshop_access` | `forest_gate` |

Giải thích luồng:

1. Lúc bắt đầu, quest **Chuẩn bị thảo dược** là `Available` vì không có prerequisite.
2. Người chơi nhận quest: trạng thái chuyển `Active`.
3. Gửi `Collect("herb")` ba lần và `Interact("camp_npc")` một lần, theo thứ tự tùy ý.
4. Quest đầu **Completed**; quyền `workshop_access` được suy ra là đã mở, quest **Dọn đường vào rừng** chuyển `Available`.
5. Nhận quest thứ hai, gửi `Defeat("slime")` hai lần.
6. Quest thứ hai Completed; `IsUnlocked("forest_gate")` trở thành true.

**Không có nhiệm vụ nào tự nhận trong demo.** Việc quest `Available` chỉ có nghĩa **có thể nhận**, không phải tự động theo dõi mọi hành động.

### 8.2. Dựng Scene

Tạo Scene 3D đơn giản:

```text
GameplayQuestLab
├── QuestManager          (QuestManager, catalog: 2 quest assets)
├── QuestDemoPanel        (QuestDemoPanel, references)
├── Player                (tùy chọn cho nhặt item thật)
├── CampMentor            (tùy chọn cho tương tác thật)
└── ForestGate            (UnlockGate, child GateBlocker)
    └── GateBlocker
```

Gắn `QuestManager` lên GameObject riêng. Trong **Catalog**, chọn cả hai Asset `Q_GatherHerbs` và `Q_ClearPath`. Đây là bước bắt buộc: nếu quest thứ hai không có trong catalog, manager không tìm được prerequisite và nó sẽ không mở khóa như dự kiến.

### 8.3. Code 3 — `QuestDemoPanel.cs`

Tạo script hiển thị trạng thái và gửi tín hiệu mô phỏng:

```csharp
using UnityEngine;

public sealed class QuestDemoPanel : MonoBehaviour
{
    [SerializeField] private QuestManager manager;
    [SerializeField] private QuestDefinition gatherQuest;
    [SerializeField] private QuestDefinition clearQuest;

    private void OnGUI()
    {
        if (manager == null)
            return;

        GUILayout.BeginArea(
            new Rect(12f, 12f, 450f, 510f), GUI.skin.box);

        GUILayout.Label("QUEST / OBJECTIVE / UNLOCK DEMO");

        DrawQuest(gatherQuest);
        DrawQuest(clearQuest);

        if (GUILayout.Button("Accept: Gather Herbs") &&
            gatherQuest != null)
        {
            manager.TryAccept(gatherQuest.Id);
        }

        if (GUILayout.Button("Signal: Collect herb"))
            manager.Report(QuestSignalType.Collect, "herb");

        if (GUILayout.Button("Signal: Interact camp_npc"))
            manager.Report(QuestSignalType.Interact, "camp_npc");

        if (GUILayout.Button("Accept: Clear Path") &&
            clearQuest != null)
        {
            manager.TryAccept(clearQuest.Id);
        }

        if (GUILayout.Button("Signal: Defeat slime"))
            manager.Report(QuestSignalType.Defeat, "slime");

        GUILayout.Label(
            "Unlock workshop_access: " +
            manager.IsUnlocked("workshop_access"));
        GUILayout.Label(
            "Unlock forest_gate: " +
            manager.IsUnlocked("forest_gate"));

        if (GUILayout.Button("RESET progress (Practice only)"))
            manager.ResetProgress();

        GUILayout.EndArea();
    }

    private void DrawQuest(QuestDefinition definition)
    {
        if (definition == null)
            return;

        GUILayout.Label(
            definition.Title + " — " + manager.GetStatus(definition));

        ObjectiveDefinition[] objectives = definition.Objectives;
        if (objectives == null)
            return;

        for (int i = 0; i < objectives.Length; i++)
        {
            ObjectiveDefinition goal = objectives[i];
            if (goal == null)
                continue;

            GUILayout.Label(
                "  " + goal.Id + ": " +
                manager.GetProgress(definition, i) +
                "/" + goal.RequiredCount);
        }
    }
}
```

Gắn `QuestDemoPanel` lên một GameObject và kéo đúng tham chiếu **Manager**, **Gather Quest**, **Clear Quest** từ Inspector. `OnGUI` chỉ dùng cho **bài thực hành**, không phải UI hoàn chỉnh cho game phát hành. Ở sản phẩm, nên dùng UI Toolkit/uGUI và chỉ render lại khi `QuestManager.Changed` phát sự kiện.

### 8.4. Kiểm thử theo từng bước

| Thao tác | Gather Herbs | Clear Path | Quyền mở |
| --- | --- | --- | --- |
| Reset progress | Available; 0/3, 0/1 | Locked | Cả hai false |
| Nhấn **Collect herb** khi chưa Accept | Không đổi | Locked | Không đổi |
| Accept Gather | Active | Locked | Không đổi |
| Nhấn Collect herb hai lần | Active; 2/3, 0/1 | Locked | Không đổi |
| Nhấn Interact camp_npc | Active; 2/3, 1/1 | Locked | Không đổi |
| Nhấn Collect herb lần ba | Completed; 3/3, 1/1 | Available | `workshop_access=true` |
| Accept Clear Path | Completed | Active; 0/2 | `forest_gate=false` |
| Nhấn Defeat slime hai lần | Completed | Completed; 2/2 | `forest_gate=true` |
| Stop Play, mở Play lại với cùng save | Giữ Completed | Giữ Completed | Vẫn mở khóa |

Nếu bắt đầu Play mà quest đã Completed từ lần trước, hãy bấm **RESET progress** để thực hiện lại đầy đủ kịch bản. Bài demo tạo lại trạng thái từ save tại `Awake`, do đó việc tải Scene khác có QuestManager mới cũng có thể đọc cùng file; tuy nhiên hãy tránh **hai QuestManager cùng giữ quyền ghi một save** trong thời gian chạy.

## 9. Code 4 — Gate đọc unlock key, không tự cấp quyền

Một cánh cửa trong Scene **không nên tự hoàn tất quest** khi người chơi tới gần. Nó chỉ cần đọc trạng thái đã được hệ thống quest xác nhận.

Tạo `UnlockGate.cs`:

```csharp
using UnityEngine;

public sealed class UnlockGate : MonoBehaviour
{
    [SerializeField] private QuestManager manager;
    [SerializeField] private string requiredKey = "forest_gate";
    [SerializeField] private GameObject blockerVisualAndCollider;

    private void OnEnable()
    {
        if (manager != null)
            manager.Changed += ApplyUnlockState;

        ApplyUnlockState();
    }

    private void OnDisable()
    {
        if (manager != null)
            manager.Changed -= ApplyUnlockState;
    }

    private void ApplyUnlockState()
    {
        if (blockerVisualAndCollider == null)
            return;

        bool open = manager != null &&
            manager.IsUnlocked(requiredKey);

        blockerVisualAndCollider.SetActive(!open);
    }
}
```

Trong `ForestGate`, gắn `UnlockGate` vào **GameObject cha**; tạo child `GateBlocker` có MeshRenderer/Collider và kéo vào field `blockerVisualAndCollider`. **Không** gắn `UnlockGate` lên chính child bị `SetActive(false)`, vì khi đó listener cũng bị tắt và không còn nhận event để cập nhật.

Khi `forest_gate` mở, blocker child được tắt. Đây chỉ là minh họa điều khiển khả năng đi qua: trong sản phẩm có thể dùng Animator mở cửa, SFX, Cinemachine shot hoặc tải Scene, nhưng **điều kiện mở khóa** vẫn nên được lấy từ một nguồn thống nhất.

### 9.1. Nếu portal cần chuyển Scene

Kiểm tra `IsUnlocked("forest_gate")` **ngay trước khi kích hoạt chuyển Scene**, không chỉ lúc UI hiện nút. Một tính năng có thể được gọi từ nhiều đường: nút, phím tắt, interaction, save/load hoặc code Scene khác. Mỗi đường thực thi phải dùng cùng quy tắc truy cập.

Một key đã mở khóa là **quyền truy cập**, không phải bằng chứng người chơi đã đứng đúng vùng portal hoặc đã thỏa điều kiện vật lý của interaction.

## 10. Tích hợp với hệ gameplay thật

### 10.1. Nhặt vật phẩm

Trong mô hình nhặt đồ bằng Collider 3D, `OnTriggerEnter` có thể được gọi khi Player vào vùng vật phẩm. Nguồn phát tiến độ chỉ nên phát sau khi:

1. Xác minh đúng nhân vật có quyền nhặt.
2. Inventory chấp nhận vật phẩm (đủ chỗ, ID đúng, không bị khóa).
3. Vật phẩm được đánh dấu đã tiêu thụ/đã chuyển ownership.
4. Sau đó mới gọi `Report(Collect, "herb")` đúng một lần.

Nếu Inventory trả `false`, quest không được tăng. Nếu Prefab item có nhiều Collider, không để mỗi Collider gửi cùng một sự kiện nhận thưởng.

### 10.2. Hạ kẻ địch

Nguồn phát `Defeat("slime")` nên nằm ở nơi xử lý **chuyển từ Alive sang Dead**. Đòn đánh gây damage không đồng nghĩa mục tiêu bị hạ: cùng một kẻ địch có thể nhận nhiều hit trước khi chết.

Trong game có triệu hồi, respawn hoặc object pooling, hãy phân biệt **lượt sinh ra** của kẻ địch. Nếu cùng một Enemy vừa chết đã được trả pool rồi khởi tạo lượt khác, hai lượt có thể tính thành hai `Defeat` hợp lệ, nhưng **cùng một death event** không được gửi lặp.

### 10.3. Tương tác với NPC hoặc vật thể

`Interact("camp_npc")` chỉ được báo sau khi hệ interaction xác nhận đúng target và thao tác hợp lệ. Mở UI hội thoại chưa chắc là **đã trò chuyện xong**. Nếu thiết kế yêu cầu đọc hết đoạn hội thoại, sự kiện phải phát tại thời điểm **hoàn thành hội thoại**, không phải lúc bước vào trigger.

### 10.4. Quest và Scene lifecycle

Một hệ quest có thể tồn tại qua Scene hoặc được tạo lại mỗi lần tải:

- **Manager persistent:** `DontDestroyOnLoad` cho một manager duy nhất; phải xử lý tham chiếu UI/NPC mới ở Scene kế tiếp và tránh duplicate.
- **Manager per Scene:** mỗi lần load sẽ khởi tạo từ cùng save; phải đảm bảo dữ liệu được lưu trước khi unload và các listener không còn giữ instance cũ.

Trong demo, `QuestManager` là **một instance trong Scene**, dùng tệp save chung. Không nên tạo hai manager đều ghi `quest-progress.json` đồng thời vì instance cũ có thể ghi đè trạng thái mới.

## 11. Quy tắc mở khóa và lỗi thiết kế dependency

### 11.1. Cấu trúc dependency phải là DAG

Đồ thị tiên quyết nên **không có vòng** (*Directed Acyclic Graph*, DAG):

```mermaid
flowchart LR
    A["Q1: Thu thập"] --> B["Q2: Dọn đường"]
    A --> C["Q3: Sửa cầu"]
    B --> D["Q4: Vào rừng"]
    C --> D
```

Với Q4 có prerequisite Q2 và Q3, cần hoàn thành **cả hai**. Nếu muốn “hoàn thành Q2 **hoặc** Q3”, dữ liệu `Prerequisites` dạng danh sách **AND** của ví dụ chưa đủ; cần biểu diễn điều kiện OR (nhóm điều kiện hoặc expression).

Một vòng `Q1 requires Q2`, `Q2 requires Q1` khiến hai quest luôn Locked khi reset. Để phát hiện sớm, hệ authoring production nên có **validator** kiểm tra reference trống, ID trùng, cycle, quest không thể truy cập, unlock key trùng/conflict và mục tiêu vô hiệu.

### 11.2. Reward cần phân biệt “quyền” với “hành động một lần”

| Loại kết quả | Cách phù hợp | Nguy cơ |
| --- | --- | --- |
| **Quyền truy cập** (cửa, kỹ năng, khu vực) | `IsUnlocked(key)` suy ra từ quest Completed. | Cần đồng bộ status và save qua Scene. |
| **Vật phẩm/vàng một lần** | Hệ reward transaction có **reward claim ID** và trạng thái đã cấp. | Save/load hoặc nhận callback lặp có thể cấp vật phẩm hai lần. |
| **Mở quest kế tiếp** | `RefreshAvailability` khi prerequisite Completed. | Chu trình dependency/thiếu asset. |
| **Đổi hội thoại NPC** | NPC đọc quest status hoặc unlock key. | NPC dùng state cũ nếu không lắng nghe Changed/refresh khi load. |

Không nên viết trong `OnEnable` của cửa:

```csharp
if (manager.IsUnlocked("forest_gate"))
{
    inventory.AddGold(100); // Sai: mỗi lần bật Scene có thể cộng lại.
}
```

Cửa chỉ nên **thực thi trạng thái truy cập**. Tiền/vật phẩm phải được cấp bằng một hệ reward có idempotency hoặc dấu `claimed` bền vững, tốt nhất do một thành phần có thẩm quyền xác nhận.

### 11.3. Khi thiết kế có mục tiêu tuần tự

Mẫu demo cho phép hai objective của `q_gather_herbs` tiến triển **đồng thời**. Nếu yêu cầu phải “nhặt đủ thuốc **rồi** mới nói chuyện NPC”, cần bổ sung điều kiện thứ tự: chỉ objective hiện hành được nhận event, hoặc objective có prerequisite riêng.

Tránh cách “khóa UI không cho nhìn thấy objective sau” nhưng vẫn cho `Report` âm thầm tăng: đó là sự khác biệt giữa **ẩn thông tin** và **điều kiện gameplay**.

## 12. Kiểm thử tiến độ và dữ liệu lưu

Nên kiểm thử ở ba tầng:

| Tầng | Thử nghiệm | Điều cần chứng minh |
| --- | --- | --- |
| **Definition** | ID quest/objective duy nhất, requiredCount ≥ 1, prerequisite có trong catalog. | Dữ liệu authoring hợp lệ. |
| **QuestManager** | Accept sai trạng thái; event đúng/sai target; completed/unlock; reset/save/load. | Logic trạng thái nhất quán. |
| **Scene Integration** | Item, Enemy, NPC, Gate, chuyển Scene, Disable/Destroy, UI. | Không mất hoặc đếm trùng do callback và vòng đời. |

### 12.1. Bảng tình huống

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Report `Collect herb` khi quest chưa nhận. | Không có progress. |
| Report `Collect herb` với `amount = 0` hoặc âm. | Bỏ qua, không thay đổi save. |
| Quest Active yêu cầu `herb`, nhưng Report `Collect wood`. | Không tăng. |
| Quest Active yêu cầu 3 `herb`, Report số lượng 100. | Tiến độ chặn tại 3, không vượt requiredCount. |
| Objective Collect đủ, Interact chưa đủ. | Quest vẫn Active. |
| Mọi objective đủ. | Quest Completed, prerequisite kế tiếp Available và unlock key có hiệu lực. |
| Gửi event sau khi Completed. | Không tăng lại và không phát thưởng lại. |
| Đổi thứ tự objective trong Asset nhưng giữ ID. | Load khớp theo ID, tiến độ đúng objective. |
| Save bị hỏng hoặc phiên bản khác. | Cảnh báo; demo bắt đầu từ trạng thái mặc định, không nhận nhầm dữ liệu. |
| Mở lại game sau hoàn tất. | Quest và unlock key được khôi phục từ save. |
| Quest prerequisite thiếu trong catalog. | Quest phụ thuộc vẫn Locked; cần sửa dữ liệu. |

### 12.2. Thử tự động cho logic thuần

`QuestManager` trong demo là `MonoBehaviour`, vì thế muốn tự động kiểm thử đầy đủ có thể dùng Unity Test Framework và tạo GameObject/QuestDefinition runtime trong Play Mode tests. Với dự án lớn, nên tách phần **state machine thuần C#** khỏi MonoBehaviour để kiểm thử logic không cần Scene.

Những bất biến đáng kiểm tra bằng unit test:

- `TryAccept` lần thứ hai trả false khi quest đã Active.
- Mục tiêu không tăng nếu quest Locked/Available/Completed.
- Một lần event đúng loại/target chỉ tăng đúng phần lượng cho phép.
- Hoàn tất objective cuối chuyển trạng thái Completed **một lần**.
- Load rồi Save không làm thay đổi unlock key đã có.

Đừng nhầm **test trạng thái** với **test hình ảnh UI**. Một cửa có thể hoạt họa mở đúng nhưng dữ liệu Completed không lưu; cần kiểm cả hai.

## 13. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Quest đầu tiên luôn Locked. | Catalog thiếu asset, ID sai/duplicate hoặc prerequisite ngoài ý muốn. | Kiểm tra Catalog, Quest ID, Prerequisites. |
| Nhặt đúng item mà mục tiêu không tăng. | Quest chưa Active; sai `targetId` hoặc event báo trước khi thao tác thành công. | Kiểm trạng thái, loại event và nơi gọi Report. |
| Nhặt một item tăng 2–3 lần. | Nhiều collider/UI cùng phát một tín hiệu. | Chỉ phát sau transaction thành công một lần, có cờ consumed/dedupe. |
| Quest Completed nhưng quest sau chưa xuất hiện. | Prerequisite asset chưa ở Catalog hoặc chu trình dependency. | Kiểm ID, tham chiếu Asset, tất cả prerequisite đều Completed. |
| Gate không mở dù `forest_gate` true. | Không gán Manager, sai key, listener không refresh khi load, blocker không đúng. | Kiểm Inspector, gọi ApplyUnlockState ở OnEnable. |
| Gate đóng lại sau khi tải Scene. | Manager mới chưa load save, Gate tham chiếu instance cũ hoặc dữ liệu chưa ghi được. | Xác minh `persistentDataPath`, vòng đời manager và load. |
| Vàng cộng lại khi vào Scene. | Dùng Completed làm tín hiệu gọi AddGold ở OnEnable. | Reward transaction có trạng thái claimed, không phát lại sau load. |
| Số objective bị đổi chỗ sau chỉnh Inspector. | Save theo index thay vì objective ID. | Save/load theo `objectiveId` và viết migration khi đổi ID. |
| Save không cập nhật. | File IO lỗi, quyền ghi, đường dẫn sai hoặc đa manager cùng ghi. | Đọc Console, path theo nền tảng, xác minh một owner. |
| Save local bị chỉnh sửa. | JSON không bảo mật/chống giả mạo. | Với online, dùng backend có thẩm quyền; không tin local cho tài sản giá trị. |
| UI hiển thị tiến độ cũ. | Không subscribe `Changed` hoặc không refresh khi mở UI. | Subscribe/unsubscribe cân xứng, đọc snapshot mới khi OnEnable. |
| FPS giảm khi nhặt hàng loạt. | Ghi file và cập nhật UI quá thường xuyên. | Batch/debounce save, giới hạn tần suất thông báo UI khi phù hợp. |

**Thứ tự debug hữu ích:** **Quest Asset/ID → trạng thái Available/Active → gameplay event → progress → Completed → unlock key → Gate/UI → save/load**. Nếu `GetProgress` đã đúng mà cửa không mở, nguyên nhân thường thuộc lớp trình diễn/truy cập, không phải bộ đếm.

## 14. Bài tập tự kiểm tra

Hãy giải trước khi xem phần tự đối chiếu. Các tình huống độc lập, không cộng dồn trạng thái giữa bài.

### Bài 1 — Phân biệt dữ liệu

Một Quest Asset được dùng cho ba save slot. Người lập trình đặt field `currentHerbs` trực tiếp trên `QuestDefinition`. Hãy giải thích nguy cơ và chọn nơi lưu counter thích hợp.

### Bài 2 — Trạng thái

Quest `q_guide` cần `Interact("guide")` một lần. Người chơi trò chuyện khi nhiệm vụ `Available` nhưng chưa Accept. Theo mô hình bài, tiến độ có tăng không? Muốn tính hồi tố cần thay đổi hệ thống thế nào?

### Bài 3 — Objective cùng lúc

Quest Active có mục tiêu Collect `herb` 3 lần và Interact `camp_npc` 1 lần. Người chơi gửi hai Collect, một Interact rồi thêm một Collect. Quest chuyển Completed ở bước nào? Khi nào unlock key có hiệu lực?

### Bài 4 — Chuỗi mở khóa

Q3 yêu cầu Completed cả Q1 và Q2; Q1 Completed nhưng Q2 mới Active. Q3 có được Available không? Nếu chỉ cần một trong hai, kiểu dữ liệu prerequisite AND hiện tại có đủ không?

### Bài 5 — Save migration

Phiên bản cũ có objective ID `collect_herbs`, bản mới đổi thành `gather_plants` nhưng vẫn để Quest ID giữ nguyên. Vì sao tiến độ cũ có thể trở về 0? Cách ngăn mất dữ liệu người chơi?

### Bài 6 — Chống lặp

Một Enemy có hai Collider; lần chết đầu cả hai handler cùng gọi `Report(Defeat, "slime")`. Quest cần hạ 2 slime có thể hoàn tất chỉ bằng một Enemy. Nên sửa ở hệ Quest hay hệ Combat/Death? Vì sao?

### Bài 7 — Unlock và reward

Sau khi Completed quest, `IsUnlocked("forest_gate")` trả true qua nhiều lần tải Scene. Có nên để `UnlockGate.OnEnable` cấp 100 vàng không? Nêu cách phát thưởng một lần an toàn.

### Bài 8 — Tính số lượng

Objective yêu cầu 5 vật phẩm; progress hiện tại là 4. Gọi `Report(Collect, "herb", 10)`. Progress mới là bao nhiêu? Vì sao không nên dùng phép cộng không giới hạn?

### Bài 9 — Quest liên chương

Q1 mở workshop, Q2 cần Q1 Completed, nhưng Q2 thuộc một Scene khác. Làm sao để Q2 biết prerequisite đã hoàn thành mà không phụ thuộc Transform/NPC của Scene trước?

### Tự đối chiếu

1. **Bài 1:** ScriptableObject là định nghĩa dùng chung, không phải save riêng; đặt counter trong `QuestRuntime`/save theo ID của người chơi.
2. **Bài 2:** Không tăng khi chỉ Available. Hồi tố đòi nguồn dữ liệu có thẩm quyền như Inventory, Achievement hoặc event history cùng quy tắc đồng bộ khi Accept.
3. **Bài 3:** Hoàn tất ở lần Collect thứ ba (sau khi Interact đã 1/1); chuyển Completed và unlock key có hiệu lực ngay sau lần Report đó.
4. **Bài 4:** Chưa; tất cả prerequisite phải Completed. Nếu cần OR, phải mở rộng mô hình biểu thức điều kiện/nhóm AND–OR.
5. **Bài 5:** Load tìm theo Objective ID nên không khớp tên mới. Giữ ID ổn định hoặc viết migration ánh xạ `collect_herbs → gather_plants` theo schema version.
6. **Bài 6:** Sửa ở nguồn **Death event có thẩm quyền**, chỉ gửi một Defeat khi Enemy chuyển Alive → Dead. QuestManager không phân biệt hai sự kiện hợp lệ với hai callback trùng nếu chỉ biết target type.
7. **Bài 7:** Không. Gate chỉ đọc quyền truy cập. Vàng cần reward claim ID, trạng thái đã nhận được lưu và cấp một lần qua transaction.
8. **Bài 8:** Bằng **5**, không vượt requiredCount; chặn tránh hiển thị sai và hoàn tất lặp.
9. **Bài 9:** Cả hai Quest Asset thuộc catalog đầy đủ và save lưu Completed theo Quest ID; Manager ở Scene sau load tiến độ rồi đối chiếu prerequisite, không cần GameObject ở Scene trước.

## 15. Checklist triển khai quest và mở khóa

- [ ] Quest Definition và runtime progress đã được **tách riêng**, không sửa counter trên ScriptableObject Asset.
- [ ] `questId`, `objectiveId` và `targetId` có quy ước ổn định, không trùng sai phạm vi.
- [ ] Từng quest có trạng thái rõ: Locked, Available, Active, Completed.
- [ ] Chỉ objective của quest Active được tăng khi **gameplay event đã xác nhận**.
- [ ] Counter có giới hạn và không tăng lại sau Completed.
- [ ] Prerequisite tồn tại trong catalog, không có vòng phụ thuộc không thể mở.
- [ ] Unlock key được đọc từ một nguồn duy nhất; quyền truy cập không đồng nghĩa cấp thưởng tài sản lặp.
- [ ] Sự kiện Item/Enemy/Interaction có một nguồn phát có thẩm quyền; chống callback trùng do Collider/pooling.
- [ ] UI, cửa, NPC đăng ký/hủy đăng ký `Changed` đúng vòng đời và refresh khi mở Scene.
- [ ] Save theo ID và schema version, có kiểm tra file hỏng/migration và chiến lược ghi an toàn trước khi phát hành.
- [ ] Không có nhiều manager cùng ghi một save slot mà không điều phối.
- [ ] Đã thử Accept, progress, Complete, unlock, Reset, Stop/Play, đổi Scene và phục hồi tiến độ.
- [ ] Với game online, server xác minh các sự kiện và phần thưởng có giá trị.
- [ ] Đã kiểm thử và đo chi phí cập nhật UI/ghi save trên thiết bị đích.

## 16. Ghi nhớ

**Nhiệm vụ** mô tả điều người chơi cần đạt, **mục tiêu** mô tả tiến độ đo được, **trạng thái quest** thể hiện vòng đời, còn **unlock** là hệ quả của việc hoàn thành theo điều kiện tiên quyết. Trong Unity, nên dùng **ScriptableObject làm định nghĩa**, **QuestManager giữ trạng thái runtime**, **gameplay events làm đầu vào**, **UI/Gate đọc kết quả** và **save file lưu theo ID**.

Khi mở rộng lên nhiều Scene, Prefab, tính năng combat, inventory, audio và animation, hãy giữ nguyên ranh giới: **xác nhận hành động ở hệ gameplay sở hữu nó; cập nhật tiến độ trong hệ quest; thực thi quyền truy cập và hiệu ứng ở các consumer**. Cách tách này giúp việc thêm nhiệm vụ, đổi thứ tự objective, kiểm thử tiến độ và duy trì dữ liệu người chơi trở nên dễ kiểm soát hơn, đồng thời tránh lỗi đếm trùng hoặc mở khóa sai khi phát hành trò chơi Unity.
