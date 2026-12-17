# Tạo hội thoại phân nhánh mở nhiệm vụ và kiểm tra điều kiện khi trò chuyện lần hai trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, việc phát triển game bằng Unity kết hợp scene, GameObject, prefab, C# và `MonoBehaviour`, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Một mẫu gameplay rất phổ biến là **nói chuyện với NPC để mở nhiệm vụ**, sau đó quay lại NPC và nhận lời thoại khác tùy trạng thái thực tế của nhiệm vụ.

Bài thuộc chương **Mẫu gameplay Unity**, tập trung vào yêu cầu: **“Tạo hội thoại phân nhánh mở nhiệm vụ và kiểm tra điều kiện khi trò chuyện lần hai”**. Ta xây một ví dụ có thể mở rộng: thợ rèn giao nhiệm vụ tìm **3 mảnh quặng**, người chơi chọn **Nhận** hoặc **Để sau**, rồi trở lại để **nhận nhắc nhở**, **giao quặng và nhận 50 xu**, hoặc nghe lời cảm ơn khi đã hoàn thành. Toàn bộ điều kiện phải dựa trên **trạng thái nhiệm vụ và kho đồ**, không dựa trên giả định “đã bấm nói chuyện hai lần thì được thưởng”.

Sau bài, bạn có thể:

1. Vẽ các nhánh hội thoại lần đầu, từ chối, đang làm, đủ vật phẩm, đã trả nhiệm vụ.
2. Phân biệt **số lần trò chuyện**, **quest stage**, **inventory count** và **điều kiện kết thúc**.
3. Thiết kế dữ liệu hội thoại bằng `ScriptableObject` gồm **node**, **choice**, **condition**, **command** và **next node**.
4. Viết `QuestRuntime` có hành động **Accept** và **TurnIn** được bảo vệ để không nhận thưởng hai lần.
5. Viết UI điều khiển bằng TextMeshPro và các Button được tạo động, có chặn click lặp.
6. Nối NPC interaction, pickup quặng và panel hội thoại trong Unity Inspector.
7. Kiểm tra **điều kiện lại ngay khi người chơi bấm lựa chọn**, tránh dùng một trạng thái đã cũ.
8. Lưu/khôi phục quest qua scene/restart theo quy tắc phù hợp; biết giới hạn của ví dụ file I/O.
9. Dùng kiểm tra đồ thị để phát hiện node trùng ID, target node thiếu và nhánh vào không có đích.
10. Kiểm thử một ma trận gồm các lần nói chuyện, thiếu/đủ quặng, spam, hủy scene và load save.
11. Phân tích funnel nhiệm vụ và những rủi ro khi thống kê số lần nói chuyện.

**Giới hạn:** ví dụ dưới đây dùng Unity C# thuần, uGUI và TextMeshPro để tập trung vào **mẫu gameplay**. Hệ thống không cần plugin dialogue bên thứ ba và không mặc định có multiplayer. Nếu dự án có Dialogue System, Yarn Spinner, Ink, Input System hoặc networking riêng, hãy chuyển các nguyên tắc trạng thái và điều kiện vào công cụ đang dùng, không trộn API không tương thích.

## 1. Tình huống: hai lần nói chuyện có thể dẫn tới nhiều kết quả

NPC thợ rèn đứng tại làng và cần 3 mảnh quặng để sửa một thanh kiếm. Người chơi có quyền nhận hoặc chưa nhận nhiệm vụ.

```text
NPC: THỢ RÈN
│
├── Nói chuyện khi nhiệm vụ chưa nhận
│   ├── "Nhận nhiệm vụ"
│   │       └── Quest = Active
│   └── "Để sau"
│           └── Quest vẫn = NotStarted
│
├── Nói chuyện lại khi Quest = Active
│   ├── OreCount < 3
│   │       └── "Bạn đang có x/3 mảnh quặng."
│   └── OreCount >= 3 và có thể trả thưởng
│           ├── "Giao 3 quặng"
│           │       └── Trừ đúng 3 quặng
│           │           + 50 xu; Quest = Completed
│           └── "Để lát nữa"
│                   └── Quest vẫn = Active
│
└── Nói chuyện khi Quest = Completed
        └── "Cảm ơn bạn, tôi đã sửa xong kiếm."
            Không phát thưởng lần nữa.
```

**Điểm then chốt:** “trò chuyện lần hai” chỉ là tình huống người chơi **quay lại**. Nếu lần đầu họ chọn “Để sau”, lần thứ hai vẫn phải thấy lời mời. Nếu lần thứ hai chưa có đủ quặng, phải được nhắc; nếu đã giao nhiệm vụ ở lần trước, không thể nhận thêm 50 xu vì đã nói chuyện lần thứ ba.

### Kết quả mong đợi

| Trạng thái trước khi mở hội thoại | Quặng | Hội thoại đầu vào | Kết quả nếu bấm hành động chính |
| --- | ---: | --- | --- |
| `NotStarted` | 0 | Mời nhận nhiệm vụ | Chuyển sang `Active` |
| `NotStarted` | 3 | Vẫn mời nhận nhiệm vụ | Chuyển sang `Active`, **chưa tự giao quặng** |
| `Active` | 0 | Nhắc đang tìm quặng | Không trừ vật phẩm |
| `Active` | 2 | “Bạn có 2/3 mảnh” | Không trừ vật phẩm |
| `Active` | 3 | Mời giao 3 mảnh | Trừ 3, cộng 50 xu, chuyển `Completed` |
| `Active` | 5 | Mời giao 3 mảnh | Trừ 3, giữ lại 2 mảnh |
| `Completed` | 0 hoặc nhiều | Lời cảm ơn | Không cộng xu lần nữa |

Bảng này là **hợp đồng gameplay**, giúp kiểm thử độc lập với cách vẽ UI.

## 2. Phân biệt nhiệm vụ và hội thoại

Hai hệ thống liên quan nhưng không nên bị trộn thành một script chứa hàng chục `if` trực tiếp trong nút bấm.

| Khái niệm | Chịu trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Quest state** | Trạng thái tiến trình có thể lưu | `NotStarted`, `Active`, `Completed` |
| **Inventory** | Người chơi có bao nhiêu vật phẩm | `OreCount = 2` |
| **Dialogue graph** | Nội dung câu thoại và lựa chọn | Node `offer`, `progress`, `ready` |
| **Condition resolver** | Quyết định node/choice có hợp lệ không | `Active && OreCount >= 3` |
| **Command handler** | Hành động nghiệp vụ sau click | Accept quest, Turn in quest |
| **Dialogue UI** | Hiển thị chữ và nút | TMP_Text, Button |
| **Interaction** | Khi nào NPC được nói chuyện | Người chơi vào vùng trigger, nhấn Interact |
| **Persistence** | Lưu/khôi phục quest và kho đồ | JSON save với version |
| **Telemetry/QA** | Quan sát luồng người chơi | Quest accepted/turned in, không phải quyền phát thưởng |

Các câu thoại không nên trực tiếp thay đổi **dữ liệu lưu trữ** chỉ vì một node đã được hiển thị. **Hiển thị không phải giao dịch**. Chỉ khi người chơi chủ động chọn hành động hợp lệ, hệ thống mới chạy command tương ứng.

### Vì sao tránh một biến `talkCount`?

Xét đoạn mã sai:

```csharp
// Không dùng số lượt nói chuyện làm nguồn chân lý nhiệm vụ.
talkCount++;

if (talkCount == 1)
    Show("Hãy tìm 3 quặng.");
else
    GiveReward(50);
```

Nó sai khi người chơi từ chối lần đầu, chưa có quặng ở lần hai, nói chuyện với nhiều NPC, load save, mở UI rồi hủy, hoặc bấm Interact liên tục. Hơn nữa, một người đã hoàn thành có thể liên tục nhận thêm phần thưởng.

**Quy tắc:** mọi nhánh quan trọng phải xác định bằng **quest stage + điều kiện cần thiết hiện tại**. Số lần trò chuyện chỉ hữu ích cho một số thoại phụ mang tính thẩm mỹ, không dùng để chứng minh điều kiện mở nhiệm vụ hay trả thưởng.

## 3. Mô hình trạng thái: ít trạng thái, điều kiện rõ

Đối với nhiệm vụ mẫu, chỉ cần ba trạng thái được lưu:

```mermaid
flowchart TD
    A["NotStarted"] -->|"Chọn nhận nhiệm vụ"| B["Active"]
    A -->|"Để sau"| A
    B -->|"Quặng chưa đủ"| B
    B -->|"Đủ quặng, nhưng chưa giao"| B
    B -->|"Giao đúng 3 quặng + nhận 50 xu"| C["Completed"]
    C -->|"Nói chuyện lại"| C
```

### Trạng thái tính toán khác trạng thái lưu

Ta **không nhất thiết lưu** `ReadyToTurnIn`. Tình trạng “sẵn sàng giao nhiệm vụ” được tính từ dữ liệu:

\[
Ready = (Stage = Active) \land (OreCount \ge 3) \land (RewardCanBeGranted)
\]

Nếu lưu thêm `ReadyToTurnIn`, người chơi có thể bán quặng sau khi đã đạt 3 mảnh và khiến save nói “sẵn sàng” dù inventory còn 1. Tính từ **state hiện tại** giúp tránh lỗi lệch dữ liệu.

### Luật bất biến

1. **Chỉ `NotStarted` được Accept.**
2. **Chỉ `Active` với đủ quặng và điều kiện trả thưởng hợp lệ mới được TurnIn.**
3. **TurnIn phải cập nhật quặng, xu, trạng thái trong cùng một thao tác logic trên main thread.**
4. **`Completed` không thể TurnIn lần nữa**, kể cả người chơi bấm nút rất nhanh.
5. **Đóng/mở UI không tự thay quest state.**
6. **Trả thưởng không xảy ra khi chỉ hiển thị node `ready`.**
7. **Load save phải kiểm tra phiên bản và giá trị**, không tin JSON từ disk.
8. **Một nguồn sở hữu quest state** trong phiên, không tạo nhiều manager cùng áp dụng reward.
9. **UI có thể hiển thị trạng thái đã cũ**, nên command luôn kiểm tra điều kiện lần cuối.
10. **Trong multiplayer, chỉ authority đáng tin được commit reward**, không chấp nhận client tự khai.

Mục 8 và 10 đặc biệt quan trọng khi dự án chuyển từ game một người sang chơi mạng.

## 4. Thiết kế đồ thị hội thoại dưới dạng dữ liệu

Thay vì tạo một chuỗi `if/else` để lựa chọn từng câu thoại trong UI, ta dùng **hội thoại phân nhánh (dialogue graph)**. Mỗi node có ID ổn định và danh sách lựa chọn.

```text
ENTRY (theo QuestStage + Inventory)
 ├── NotStarted          -> offer
 ├── Active && !CanTurnIn -> progress
 ├── Active && CanTurnIn  -> ready
 └── Completed           -> thanks

offer:
  "Nhận nhiệm vụ"  -> command AcceptQuest -> accepted
  "Để sau"         -> command None        -> declined

progress:
  "Tiếp tục tìm"  -> command None        -> [Đóng]

ready:
  "Giao 3 quặng"  -> command TurnInQuest -> rewarded
  "Để lát nữa"    -> command None        -> [Đóng]

accepted:
  "Tôi sẽ tìm"    -> [Đóng]

declined:
  "Đã hiểu"       -> [Đóng]

rewarded:
  "Cảm ơn"        -> [Đóng]

thanks:
  "Tạm biệt"      -> [Đóng]
```

**Entry rule** chọn node bắt đầu mỗi khi mở hội thoại. **Choice** chuyển đến node khác khi người chơi quyết định. **Command** là tác dụng gameplay không được trộn với văn bản.

### Thiết kế dữ liệu

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `nodeId` | ID duy nhất trong một graph | `offer` |
| `line` | Nội dung hiển thị hoặc khóa localization | “Tìm giúp tôi 3 quặng.” |
| `choice.text` | Nhãn nút | “Nhận nhiệm vụ” |
| `choice.showWhen` | Điều kiện cho phép hiển thị và thực thi | `QuestNotStarted` |
| `choice.command` | Tác dụng nghiệp vụ khi bấm | `AcceptQuest` |
| `choice.nextNodeId` | Node sau khi command thành công | `accepted` |
| `entry.condition` | Điều kiện để chọn một điểm bắt đầu | `QuestActiveReady` |
| `entry.startNodeId` | Node hiện đầu tiên khi trò chuyện | `ready` |

Graph chỉ giữ **định nghĩa**. Nó không nên giữ số quặng của người chơi, xu, save state hoặc số lần NPC được click.

## 5. Cấu trúc scene và prefab cho bài lab

Bắt đầu với một scene nhỏ `VillageQuestLab` có player, NPC và ba pickup quặng.

```text
VillageQuestLab
├── GameSystems
│   ├── VillageQuestRuntime
│   ├── QuestSaveDriver (tùy chọn)
│   └── DialogueUIController
├── World
│   ├── Player (Tag = Player, Collider + Rigidbody/CharacterController)
│   ├── BlacksmithNPC
│   │   ├── Visuals
│   │   └── InteractionZone (Collider, Is Trigger)
│   │       └── NpcTalkInteraction
│   ├── OrePickup_A
│   ├── OrePickup_B
│   └── OrePickup_C
├── Canvas
│   └── DialoguePanel
│       ├── SpeakerText     (TextMeshProUGUI)
│       ├── DialogueText    (TextMeshProUGUI)
│       ├── StatusText      (TextMeshProUGUI)
│       └── ChoicesRoot     (VerticalLayoutGroup)
└── EventSystem
```

Chuẩn bị thêm:

- Một **Button prefab** có TextMeshPro label, để script tạo các lựa chọn.
- Một asset `BlacksmithDialogueGraph` tạo qua `CreateAssetMenu`.
- Một nút hoặc Input System action **Interact** gọi `NpcTalkInteraction.InteractPressed()` khi player ở vùng NPC.
- Một HUD QA có thể hiện số quặng, số xu và stage hiện tại.
- Một nút QA để thêm quặng nếu chưa có pickup, nhưng **không để cheat/test button trong bản release ngoài ý định**.

### Ranh giới prefab

- NPC prefab: visuals, collider, interaction và tham chiếu tới **dialogue UI owner**.
- Dialogue UI prefab: panel, TextMeshPro, choice list.
- Quest runtime: tiến trình của người chơi, không lưu trong NPC prefab.
- Pickup prefab: cho đúng một vật phẩm khi có va chạm hợp lệ.
- Dialogue graph asset: dữ liệu thoại dùng chung, **không giữ runtime state**.

Tránh để mỗi NPC tạo một bản `QuestRuntime` độc lập, vì cuộc trò chuyện thứ hai có thể đọc một instance khác với instance đã nhận nhiệm vụ.

## 6. C# — Định nghĩa DialogueGraph bằng ScriptableObject

Tạo file `VillageDialogueGraph.cs` trong thư mục script runtime. Mã dùng các kiểu tuần tự hóa được Unity Inspector hỗ trợ: `[Serializable]`, mảng, enum và `ScriptableObject`.

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public enum VillageDialogueCondition
{
    Always = 0,
    QuestNotStarted = 1,
    QuestActiveNotReady = 2,
    QuestActiveReady = 3,
    QuestCompleted = 4
}

public enum VillageDialogueCommand
{
    None = 0,
    AcceptQuest = 1,
    TurnInQuest = 2
}

[Serializable]
public sealed class VillageDialogueEntry
{
    public VillageDialogueCondition condition;
    public string startNodeId;
}

[Serializable]
public sealed class VillageDialogueChoice
{
    public string text;
    public VillageDialogueCondition showWhen =
        VillageDialogueCondition.Always;
    public VillageDialogueCommand command;
    public string nextNodeId;
}

[Serializable]
public sealed class VillageDialogueNode
{
    public string nodeId;

    [TextArea(2, 5)]
    public string line;

    public VillageDialogueChoice[] choices;
}

[CreateAssetMenu(
    menuName = "GAME_UNITY/Quest/Blacksmith Dialogue Graph")]
public sealed class VillageDialogueGraph : ScriptableObject
{
    [SerializeField]
    private VillageDialogueEntry[] entryRules;

    [SerializeField]
    private VillageDialogueNode[] nodes;

    public VillageDialogueEntry[] EntryRules => entryRules;

    public VillageDialogueNode FindNode(string id)
    {
        if (nodes == null ||
            string.IsNullOrWhiteSpace(id))
            return null;

        foreach (VillageDialogueNode node in nodes)
        {
            if (node != null &&
                string.Equals(
                    node.nodeId, id,
                    StringComparison.Ordinal))
            {
                return node;
            }
        }

        return null;
    }

    // Có thể gọi từ Editor validation/CI.
    // Kiểm tra tính toàn vẹn cấu trúc,
    // không khẳng định gameplay dialogue hợp lý.
    public bool ValidateGraph(out string error)
    {
        error = null;

        if (nodes == null || nodes.Length == 0)
        {
            error = "Graph has no nodes.";
            return false;
        }

        if (entryRules == null ||
            entryRules.Length == 0)
        {
            error = "Graph has no entry rules.";
            return false;
        }

        var ids = new HashSet<string>(
            StringComparer.Ordinal);

        foreach (VillageDialogueNode node in nodes)
        {
            if (node == null ||
                string.IsNullOrWhiteSpace(node.nodeId))
            {
                error = "Node has an empty ID.";
                return false;
            }

            if (!ids.Add(node.nodeId))
            {
                error = "Duplicate node ID: " +
                    node.nodeId;
                return false;
            }
        }

        foreach (VillageDialogueEntry entry in entryRules)
        {
            if (entry == null ||
                !ids.Contains(entry.startNodeId ?? ""))
            {
                error = "Entry points to missing node.";
                return false;
            }
        }

        foreach (VillageDialogueNode node in nodes)
        {
            if (node.choices == null)
                continue;

            foreach (VillageDialogueChoice choice
                in node.choices)
            {
                if (choice == null ||
                    string.IsNullOrWhiteSpace(choice.text))
                {
                    error = "Empty choice in " +
                        node.nodeId;
                    return false;
                }

                // Empty nextNodeId means close dialogue.
                if (!string.IsNullOrWhiteSpace(
                    choice.nextNodeId) &&
                    !ids.Contains(choice.nextNodeId))
                {
                    error = "Missing target from " +
                        node.nodeId + ": " +
                        choice.nextNodeId;
                    return false;
                }
            }
        }

        return true;
    }
}
```

### Ưu điểm

- Nội dung và thứ tự lựa chọn được chỉnh trong Inspector mà không sửa thuật toán UI.
- Node có **ID ổn định**; không phụ thuộc index trong mảng.
- Một graph có thể được dùng bởi prefab NPC mà không chứa trạng thái người chơi.
- `ValidateGraph` phát hiện lỗi dễ gặp: node ID trùng, entry trỏ sai và choice trỏ node không tồn tại.
- Có thể thêm localization keys, portrait, voice clip, camera cues và điều kiện khác sau này.

### Giới hạn cần biết

- `ValidateGraph` **chưa kiểm tra reachability**, cycle không có đường thoát, tính đúng đắn của reward hay coverage của mọi quest state.
- UI sẽ duyệt node theo ID bằng vòng lặp; graph rất lớn nên xây dictionary **runtime cache** sau validation, không serialize `Dictionary` trực tiếp bằng giả định Unity Inspector hỗ trợ sẵn.
- `ScriptableObject` asset có thể bị nhiều NPC tham chiếu. **Không ghi runtime quest progress vào asset** khi game chạy.
- Khi rename ID, phải sửa các entry/choice trỏ tới ID; không coi ID như chữ hiển thị để localize.
- Ở production, dùng **localized string keys**, không chỉ literal Vietnamese text trong `line`.
- Mẫu gồm một quest; engine đa nhiệm vụ nên có `questId` và bộ điều kiện/action rõ ràng thay vì thêm 50 giá trị enum vào một file.

## 7. Khai báo dữ liệu NPC trong Inspector

Tạo asset qua menu `Assets > Create > GAME_UNITY > Quest > Blacksmith Dialogue Graph`. Tên menu có thể hiện khác đôi chút tùy Unity Editor, nhưng chuỗi trong `CreateAssetMenu` là nguồn xác định.

### Entry Rules — thứ tự

| Vị trí | Condition | Start Node ID | Ý nghĩa |
| ---: | --- | --- | --- |
| 0 | `QuestCompleted` | `thanks` | Nhiệm vụ đã trả |
| 1 | `QuestActiveReady` | `ready` | Đã nhận và đủ điều kiện giao |
| 2 | `QuestActiveNotReady` | `progress` | Đang làm nhưng chưa đủ điều kiện giao |
| 3 | `QuestNotStarted` | `offer` | Chưa nhận hoặc từ chối trước đó |

Các điều kiện này **loại trừ nhau** nếu state hợp lệ. Xếp theo hướng **cụ thể trước**, tránh dùng `Always` ở đầu làm nuốt mọi nhánh.

### Nodes — nội dung và lựa chọn

| Node ID | Line | Choice text | Show When | Command | Next |
| --- | --- | --- | --- | --- | --- |
| `offer` | “Tôi cần 3 mảnh quặng để sửa kiếm. Bạn giúp nhé?” | “Nhận nhiệm vụ” | `QuestNotStarted` | `AcceptQuest` | `accepted` |
| `offer` | *như trên* | “Để sau” | `Always` | `None` | `declined` |
| `accepted` | “Cảm ơn! Hãy quay lại khi có đủ 3 mảnh.” | “Tôi đi đây” | `Always` | `None` | *(để rỗng)* |
| `declined` | “Nếu đổi ý, cứ quay lại.” | “Tạm biệt” | `Always` | `None` | *(để rỗng)* |
| `progress` | “Bạn đã có {ore}/{required} mảnh quặng.” | “Tiếp tục tìm” | `Always` | `None` | *(để rỗng)* |
| `ready` | “Bạn đã có quặng! Muốn giao đủ 3 mảnh không?” | “Giao quặng” | `QuestActiveReady` | `TurnInQuest` | `rewarded` |
| `ready` | *như trên* | “Để sau” | `Always` | `None` | *(để rỗng)* |
| `rewarded` | “Cảm ơn! Đây là 50 xu.” | “Tạm biệt” | `Always` | `None` | *(để rỗng)* |
| `thanks` | “Cảm ơn bạn lần nữa! Kiếm đã được sửa.” | “Tạm biệt” | `Always` | `None` | *(để rỗng)* |

**Chú ý:** khi điền vào Inspector, mỗi node chỉ nhập `line` **một lần**; bảng lặp lại để thể hiện nhiều choices. `nextNodeId` để rỗng nghĩa là **đóng hội thoại**.

### Trường hợp người chơi đã nhặt 3 quặng trước khi Accept

Theo bản thiết kế mẫu, sau khi nhặt 3 quặng, người chơi mở hội thoại lần đầu vẫn ở `NotStarted` nên thấy `offer`. Chỉ sau khi chọn Accept, lần mở hội thoại **tiếp theo** mới thấy `ready`. Không tự chuyển trực tiếp từ `NotStarted` sang `Completed`.

Đây là một quyết định thiết kế, không phải giới hạn Unity. Một game khác có thể yêu cầu **chỉ tính quặng nhặt sau khi nhận nhiệm vụ** bằng bộ đếm riêng; nếu vậy phải thay cả state contract, logic pickup và test.

## 8. C# — Nguồn chân lý nhiệm vụ và giao dịch trả thưởng

Tạo file `VillageQuestRuntime.cs`. Script này quản lý ba đại lượng: `stage`, `oreCount` và `coins`. Nó không hiển thị thoại và không biết TextMeshPro.

**Quy tắc thiết kế:** hoàn thành nhiệm vụ là một thao tác có kiểm tra; **chỉ nơi này** được trừ quặng và cộng 50 xu.

```csharp
using System;
using UnityEngine;

public enum VillageQuestStage
{
    NotStarted = 0,
    Active = 1,
    Completed = 2
}

[Serializable]
public sealed class VillageQuestSaveData
{
    public int schemaVersion = 1;
    public int questStage;
    public int oreCount;
    public int coins;
}

public sealed class VillageQuestRuntime : MonoBehaviour
{
    public const int RequiredOre = 3;
    public const int RewardCoins = 50;

    private const int MaxOre = 9999;
    private const int MaxCoins = 999999;

    [SerializeField]
    private VillageQuestStage stage =
        VillageQuestStage.NotStarted;

    [SerializeField, Min(0)]
    private int oreCount;

    [SerializeField, Min(0)]
    private int coins;

    public event Action Changed;

    public VillageQuestStage Stage => stage;
    public int OreCount => oreCount;
    public int Coins => coins;

    public bool CanTurnIn =>
        stage == VillageQuestStage.Active &&
        oreCount >= RequiredOre &&
        coins <= MaxCoins - RewardCoins;

    private void Awake()
    {
        oreCount = Mathf.Clamp(
            oreCount, 0, MaxOre);
        coins = Mathf.Clamp(
            coins, 0, MaxCoins);

        if (stage != VillageQuestStage.NotStarted &&
            stage != VillageQuestStage.Active &&
            stage != VillageQuestStage.Completed)
        {
            stage = VillageQuestStage.NotStarted;
        }
    }

    public void AddOre(int amount)
    {
        if (amount <= 0 || oreCount >= MaxOre)
            return;

        int accepted = Mathf.Min(
            amount, MaxOre - oreCount);

        oreCount += accepted;
        Changed?.Invoke();
    }

    public bool TryAcceptQuest()
    {
        if (stage != VillageQuestStage.NotStarted)
            return false;

        stage = VillageQuestStage.Active;
        Changed?.Invoke();
        return true;
    }

    public bool TryTurnInQuest()
    {
        // Kiểm tra đủ vật phẩm và chỗ ghi thưởng
        // TRƯỚC khi đổi bất kỳ dữ liệu nào.
        if (!CanTurnIn)
            return false;

        oreCount -= RequiredOre;
        coins += RewardCoins;
        stage = VillageQuestStage.Completed;

        Changed?.Invoke();
        return true;
    }

    public VillageQuestSaveData Snapshot()
    {
        return new VillageQuestSaveData
        {
            schemaVersion = 1,
            questStage = (int)stage,
            oreCount = oreCount,
            coins = coins
        };
    }

    public bool TryRestore(
        VillageQuestSaveData save)
    {
        if (save == null ||
            save.schemaVersion != 1 ||
            save.questStage < 0 ||
            save.questStage > 2 ||
            save.oreCount < 0 ||
            save.oreCount > MaxOre ||
            save.coins < 0 ||
            save.coins > MaxCoins)
        {
            return false;
        }

        stage = (VillageQuestStage)save.questStage;
        oreCount = save.oreCount;
        coins = save.coins;

        Changed?.Invoke();
        return true;
    }
}
```

### Vì sao mã có tính idempotent trong một phiên?

- Lần bấm `TryAcceptQuest` đầu tiên chuyển `NotStarted → Active`.
- Lần bấm thứ hai thấy `stage != NotStarted` nên trả `false`, không có tác dụng.
- Lần giao đúng điều kiện chuyển `Active → Completed` sau khi trừ 3 quặng và cộng 50 xu.
- Lần giao tiếp theo thấy `stage != Active`, do đó không thể cộng thêm 50 xu.
- Các giới hạn `MaxOre` và `MaxCoins` giúp tránh trường hợp tràn số nguyên/đổ reward khi số xu đã chạm mức quy định.

**Tính idempotent ở đây là logic trong một instance có quyền sở hữu state.** Nó **không bảo đảm giao dịch lưu bền vững** khi thiết bị mất điện giữa save, cũng **không chống exploit multiplayer** nếu mỗi client tự quản quest. Với game mạng, reward/inventory phải được xác nhận bằng server hoặc authority đã được thiết kế.

### Vì sao `Changed` là event, không cập nhật UI ngay trong runtime?

Quest state cần hoạt động ngay cả khi không có panel hội thoại. HUD, save adapter hoặc quest log có thể đăng ký sự kiện này để cập nhật riêng. Event giúp giảm coupling, nhưng subscriber phải **unsubscribe đúng vòng đời** và không đòi hỏi event được gọi trên worker thread; ở mẫu này tất cả tương tác Unity chạy trên main thread.

## 9. C# — DialogueUIController chọn entry, lọc choice và thực thi command

Tạo file `VillageDialogueUI.cs`. Script chạy trong GameObject **luôn tồn tại khi panel bị ẩn**, không gắn lên chính `DialoguePanel` nếu `SetActive(false)` làm bạn không còn nhận được input mở hội thoại.

Mẫu dùng TextMeshPro và Button prefab; không tạo một Button riêng trong Inspector cho từng lựa chọn.

```csharp
using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class VillageDialogueUI : MonoBehaviour
{
    [Header("Domain")]
    [SerializeField] private VillageDialogueGraph graph;
    [SerializeField] private VillageQuestRuntime quest;

    [Header("UI")]
    [SerializeField] private GameObject dialoguePanel;
    [SerializeField] private TMP_Text speakerLabel;
    [SerializeField] private TMP_Text lineLabel;
    [SerializeField] private TMP_Text statusLabel;
    [SerializeField] private Transform choicesRoot;
    [SerializeField] private Button choiceButtonPrefab;

    private string _activeNodeId;
    private int _viewGeneration;
    private bool _opened;

    private void Start()
    {
        CloseConversation();
    }

    public void OpenConversation()
    {
        if (graph == null || quest == null ||
            dialoguePanel == null ||
            choicesRoot == null ||
            choiceButtonPrefab == null)
        {
            Debug.LogWarning(
                "[DIALOGUE-QA] Missing scene references.",
                this);
            return;
        }

        if (!graph.ValidateGraph(out string error))
        {
            Debug.LogWarning(
                "[DIALOGUE-QA] Invalid graph: " + error,
                this);
            return;
        }

        string entryId = FindEntryId();

        if (string.IsNullOrEmpty(entryId))
        {
            Debug.LogWarning(
                "[DIALOGUE-QA] No entry matches state.",
                this);
            return;
        }

        _opened = true;
        dialoguePanel.SetActive(true);

        if (speakerLabel != null)
            speakerLabel.text = "Thợ rèn";

        ShowNode(entryId);
    }

    private string FindEntryId()
    {
        var entries = graph.EntryRules;

        if (entries == null)
            return null;

        foreach (VillageDialogueEntry entry in entries)
        {
            if (entry != null &&
                Meets(entry.condition))
            {
                return entry.startNodeId;
            }
        }

        return null;
    }

    private bool Meets(VillageDialogueCondition condition)
    {
        switch (condition)
        {
            case VillageDialogueCondition.Always:
                return true;

            case VillageDialogueCondition.QuestNotStarted:
                return quest.Stage ==
                    VillageQuestStage.NotStarted;

            case VillageDialogueCondition.QuestActiveNotReady:
                return quest.Stage ==
                    VillageQuestStage.Active &&
                    !quest.CanTurnIn;

            case VillageDialogueCondition.QuestActiveReady:
                return quest.CanTurnIn;

            case VillageDialogueCondition.QuestCompleted:
                return quest.Stage ==
                    VillageQuestStage.Completed;

            default:
                return false;
        }
    }

    private void ShowNode(string nodeId)
    {
        VillageDialogueNode node = graph.FindNode(nodeId);

        if (node == null)
        {
            CloseConversation();
            return;
        }

        _activeNodeId = nodeId;
        int generation = ++_viewGeneration;

        ClearChoices();

        if (lineLabel != null)
        {
            string line = node.line ?? "";

            // Nội dung chỉ dùng các placeholder
            // thuộc danh sách cho phép.
            lineLabel.text = line
                .Replace("{ore}",
                    quest.OreCount.ToString())
                .Replace("{required}",
                    VillageQuestRuntime.RequiredOre.ToString())
                .Replace("{coins}",
                    quest.Coins.ToString());
        }

        if (statusLabel != null)
            statusLabel.text = "";

        if (node.choices == null)
            return;

        foreach (VillageDialogueChoice choice
            in node.choices)
        {
            if (choice == null || !Meets(choice.showWhen))
                continue;

            VillageDialogueChoice selectedChoice = choice;

            Button button = Instantiate(
                choiceButtonPrefab, choicesRoot);

            TMP_Text label =
                button.GetComponentInChildren<TMP_Text>();

            if (label != null)
                label.text = selectedChoice.text;

            button.onClick.AddListener(
                () => Choose(
                    selectedChoice, nodeId, generation));
        }
    }

    private void Choose(
        VillageDialogueChoice choice,
        string sourceNodeId,
        int sourceGeneration)
    {
        // Guard cho click lặp, button cũ còn
        // tồn tại trong frame Destroy deferred.
        if (!_opened ||
            sourceGeneration != _viewGeneration ||
            _activeNodeId != sourceNodeId ||
            !Meets(choice.showWhen))
        {
            return;
        }

        // Hành động phải tự kiểm tra điều kiện
        // ngay khi được thực thi.
        bool success = Execute(choice.command);

        if (!success)
        {
            OpenConversation();

            if (statusLabel != null)
                statusLabel.text =
                    "Điều kiện đã thay đổi; hãy xem lại.";
            return;
        }

        if (string.IsNullOrWhiteSpace(choice.nextNodeId))
            CloseConversation();
        else
            ShowNode(choice.nextNodeId);
    }

    private bool Execute(VillageDialogueCommand command)
    {
        switch (command)
        {
            case VillageDialogueCommand.None:
                return true;

            case VillageDialogueCommand.AcceptQuest:
                return quest.TryAcceptQuest();

            case VillageDialogueCommand.TurnInQuest:
                return quest.TryTurnInQuest();

            default:
                return false;
        }
    }

    private void ClearChoices()
    {
        if (choicesRoot == null)
            return;

        // Destroy thường bị hoãn đến cuối frame.
        // Ẩn và vô hiệu hóa ngay để không nhận
        // click cũ khi transition node.
        for (int i = choicesRoot.childCount - 1;
            i >= 0; i--)
        {
            Transform child = choicesRoot.GetChild(i);
            child.gameObject.SetActive(false);
            Destroy(child.gameObject);
        }
    }

    public void CloseConversation()
    {
        _opened = false;
        _activeNodeId = null;
        _viewGeneration++;

        ClearChoices();

        if (dialoguePanel != null)
            dialoguePanel.SetActive(false);
    }

    private void OnDisable()
    {
        // Unity có thể disable controller khi
        // scene unload; không giữ UI state cũ.
        CloseConversation();
    }
}
```

### Điểm quan trọng trong điều khiển

1. **`FindEntryId()` chạy mỗi lần mở hội thoại**, nên cuộc trò chuyện tiếp theo dùng state mới.
2. `Meets()` kiểm tra **quest state hiện tại**, không dựa vào `talkCount`.
3. UI chỉ render những choice đáp ứng điều kiện.
4. Khi click, `Choose()` **kiểm tra lại condition** và gọi command kiểm tra lần nữa.
5. `_viewGeneration` tránh xử lý một button từ node trước khi Unity chưa kịp Destroy vật thể cũ.
6. `TryTurnInQuest` là nguồn quyết định phần thưởng, không phải button hay node `rewarded`.
7. Node chứa placeholder chỉ được thay từ **danh sách cố định**, không thực thi chuỗi hoặc expression do người dùng cung cấp.
8. Khi không có node entry phù hợp, script ghi lỗi thay vì tự phát 50 xu hoặc nhảy tới `thanks`.
9. `OnDisable` dọn UI; sau khi mở lại sẽ phân nhánh lại từ runtime state.

### Hai giới hạn của ví dụ

**Thứ nhất:** khi một quest state đổi trong lúc panel vẫn mở (ví dụ quặng được thêm qua console/Debug button), các nút hiện tại có thể chưa tự vẽ lại. Mẫu vẫn an toàn vì `Choose()` và `TryTurnInQuest()` xác minh lại. Với sản phẩm thực, subscribe `quest.Changed` để **refresh UI đúng cách**, tránh tự gọi vào node mới giữa callback thực thi command; nên gom render vào một phase ổn định hoặc deferred UI refresh.

**Thứ hai:** ví dụ dùng một graph/quest cho thợ rèn. Với nhiều NPC và quests, nên đưa `graph` và `questId` từ chính NPC vào `OpenConversation(graph, context)` hoặc một service điều phối. Không nhân bản `QuestRuntime` cho từng NPC để giải bài đa NPC.

## 10. Kết nối nút Interact với NPC và tránh nói chuyện ngoài phạm vi

Một vùng tương tác 3D có thể dùng Collider có `Is Trigger`. Để Unity phát sự kiện trigger, cấu hình Collider/Rigidbody tương ứng theo hệ vật lý dự án; nếu dùng CharacterController hoặc hệ physics khác thì áp dụng callback phù hợp.

Tạo `NpcTalkInteraction.cs`:

```csharp
using UnityEngine;

public sealed class NpcTalkInteraction : MonoBehaviour
{
    [SerializeField]
    private VillageDialogueUI dialogue;

    private bool _playerNearby;

    private void OnTriggerEnter(Collider other)
    {
        if (other.CompareTag("Player"))
            _playerNearby = true;
    }

    private void OnTriggerExit(Collider other)
    {
        if (other.CompareTag("Player"))
        {
            _playerNearby = false;

            if (dialogue != null)
                dialogue.CloseConversation();
        }
    }

    // Được gọi khi Input Action "Interact" được
    // dispatch từ Player/Input Controller.
    public void InteractPressed()
    {
        if (!_playerNearby || dialogue == null)
            return;

        dialogue.OpenConversation();
    }
}
```

### Gắn trong Inspector

1. Gắn `NpcTalkInteraction` vào `InteractionZone` thuộc NPC.
2. Bật `Is Trigger` trên Collider và cấu hình physics layers để vùng nhận player.
3. Player phải có tag `Player` hoặc đổi check sang một cách định danh đáng tin theo kiến trúc.
4. Gán reference `VillageDialogueUI` đang điều khiển panel chung.
5. Dùng Unity Input System, input manager hoặc event từ controller để gọi `InteractPressed()` khi người chơi nhấn phím/nút tương tác.
6. Khi player ra khỏi vùng, panel tự đóng. NPC không còn tác dụng nếu người chơi đã đi xa.
7. Nếu game dùng Physics 2D, thay `Collider` và `OnTriggerEnter/Exit` bằng callback **`Collider2D`/`OnTriggerEnter2D`/`OnTriggerExit2D`**, không trộn hai hệ.

**Không gọi `Input.GetKeyDown` bên trong nhiều NPC scripts khi hệ input của game đã có Interact action chung**: việc nhiều NPC cùng phản ứng có thể mở nhiều panel. Với sản phẩm thật, một **InteractionResolver** chọn NPC gần nhất/có ưu tiên, rồi chỉ dispatch một action.

### Edge case: nhiều colliders trên Player

Nếu Player có nhiều child colliders cùng mang tag, bool đơn giản có thể false khi một collider rời nhưng collider còn lại vẫn ở trong vùng. Cần điều chỉnh theo project: nhận một **root collider duy nhất**, theo dõi `HashSet<Collider>` hoặc dùng reference tới Player entity/interaction owner để đếm. Đối với bài lab, giữ một collider được nhận diện rõ.

## 11. Cho người chơi nhặt quặng và thông báo tiến trình

Tạo pickup quặng để thực hành mà không phải chỉnh kho đồ bằng Inspector liên tục.

```csharp
using UnityEngine;

public sealed class OrePickup : MonoBehaviour
{
    [SerializeField]
    private VillageQuestRuntime quest;

    private bool _collected;

    private void OnTriggerEnter(Collider other)
    {
        if (_collected || !other.CompareTag("Player") ||
            quest == null)
        {
            return;
        }

        _collected = true;
        quest.AddOre(1);

        // Không Destroy ngay nếu game dùng pool;
        // tắt đúng object theo ownership.
        gameObject.SetActive(false);
    }

    private void OnEnable()
    {
        // Chỉ reset khi đây là một lần spawn/pool
        // mới hợp lệ, không phải re-enable ngẫu nhiên
        // một pickup đã được nhặt và chưa lưu.
        _collected = false;
    }
}
```

### Lưu ý quan trọng với pickup và save

Trong mẫu `OrePickup`, `OnEnable` reset cờ để một object được pool có thể dùng lại. Nhưng nếu Unity vô tình bật lại **chính pickup đã thu** khi load scene, người chơi có thể nhặt vật phẩm một lần nữa. Vì thế:

- Với vật phẩm **respawn có chủ ý**: reset khi pool/spawner bắt đầu một vòng mới và có chính sách rõ.
- Với vật phẩm **chỉ được nhặt một lần trong save**: cần `pickupId` ổn định và lưu danh sách ID đã nhặt, hoặc hệ spawning/quest inventory authoritative.
- Khi dùng multiplayer: **server/host authority** cần quyết định một pickup đã bị tiêu thụ chưa; không nhận `AddOre(1)` từ nhiều client không xác thực.
- `AddOre` đã giới hạn số quặng; nếu inventory đầy thì UI nên báo không nhận được, không âm thầm biến mất pickup. Sample hiện **tắt pickup sau khi gọi AddOre**, kể cả đã đầy — đây là điểm cần nâng cấp ở production bằng API `TryAddOre` trả bool.

**Quy tắc gameplay:** nhặt quặng là một action, nhận nhiệm vụ là một action và trả nhiệm vụ là một action khác. Chúng không nên xảy ra chỉ vì UI đổi câu thoại.

## 12. Luồng minh họa bốn lần trò chuyện

Để đảm bảo “kiểm tra điều kiện khi trò chuyện lần hai” dễ hiểu, hãy chạy bảng trạng thái chứ không chỉ xem hoạt ảnh.

### Kịch bản A — nhận nhiệm vụ và quay lại khi chưa đủ quặng

```text
Trước Talk 1: Stage=NotStarted, Ore=0, Coins=0

Talk 1:
  Entry = offer
  Player chọn "Nhận nhiệm vụ"
  Command TryAcceptQuest() = true
  Stage=Active; Ore=0; Coins=0
  Hiện accepted; đóng

Nhặt 1 quặng:
  Stage=Active; Ore=1; Coins=0

Talk 2:
  Entry = progress
  Line = "Bạn đã có 1/3 mảnh quặng."
  Chọn "Tiếp tục tìm" -> đóng
  Stage không đổi, Coins vẫn 0
```

### Kịch bản B — quay lại khi đã đủ

```text
Trước Talk 2: Stage=Active, Ore=4, Coins=10

Talk 2:
  Entry = ready
  Player chọn "Giao quặng"
  TryTurnInQuest() = true
  Stage=Completed; Ore=1; Coins=60
  Hiện rewarded

Talk 3:
  Entry = thanks
  Không còn lựa chọn TurnInQuest
  Stage=Completed; Ore=1; Coins=60
```

### Kịch bản C — lần đầu từ chối

```text
Trước Talk 1: Stage=NotStarted, Ore=0

Talk 1: offer -> "Để sau" -> declined
Stage=NotStarted

Talk 2: offer một lần nữa
Chọn "Nhận nhiệm vụ" -> Stage=Active
```

### Kịch bản D — có 3 quặng trước khi nhận

```text
Trước Talk 1: Stage=NotStarted, Ore=3

Talk 1: offer -> nhận nhiệm vụ -> Active
Không trừ Ore, không cộng Coins.

Talk 2: ready -> giao -> Completed
Ore=0, Coins=50
```

Nhìn vào bốn kịch bản, **cùng là Talk 2 nhưng node khác nhau**. Điều này chứng minh vì sao **quest state** là điều kiện đúng hơn số lần trò chuyện.

## 13. Tránh nhận thưởng trùng và trạng thái UI đã cũ

Đây là lỗi nghiêm trọng ở mọi hệ quest, đặc biệt nếu reward có thể mua vật phẩm hoặc gửi lên backend.

### Vì sao bảo vệ ở button là chưa đủ?

Giả sử UI tắt nút `Giao quặng` khi đã click. Nếu một event khác gọi thẳng `TryTurnInQuest()`, nếu load save tạo một manager khác, hoặc nếu popup từ node cũ vẫn còn callback, bạn vẫn có thể cộng thưởng lặp lại.

Mẫu đã dùng **hai lớp phòng thủ**:

1. UI kiểm tra `sourceGeneration` và `showWhen`.
2. Domain layer `TryTurnInQuest` kiểm tra `Stage == Active`, `OreCount >= 3` và điều kiện nhận 50 xu.

Điểm quyết định nằm ở **domain layer**, vì nút có thể bị thay thế bởi gamepad input, network RPC hoặc test script.

### Mức đảm bảo và giới hạn

| Mức | Đã được bảo đảm bởi ví dụ? | Cần thêm gì? |
| --- | --- | --- |
| Double-click trên một node UI | Có guard thế hệ và stage | Test spam trên Player |
| Giao nhiệm vụ hai lần trong một runtime | Stage Completed chặn | Đảm bảo chỉ một owner state |
| Giao nhiệm vụ sau save/load hợp lệ | Stage được lưu/khôi phục | Kiểm tra save durability |
| Crash đúng giữa thao tác thưởng và lưu | **Chưa** | Transaction/backup/commit protocol |
| Hai thiết bị cùng giao quest qua mạng | **Chưa** | Server authority + idempotency key |
| Người chơi chỉnh local JSON để gian lận | **Chưa** | Định nghĩa trust, server-authoritative progression |
| Asset/prefab duplicate managers | **Chưa** | Singleton/DI owner, scene lifecycle validation |

**Đừng phát thưởng trong node `rewarded` hoặc animation event**. Node đó chỉ mô tả một action đã thành công. Nếu animation bị replay hoặc người chơi bỏ qua, reward không được lặp hay mất.

## 14. Lưu/đọc: lần trò chuyện sau phải nhớ tiến trình

Nếu người chơi nhận quest, thoát game rồi mở lại, việc hiển thị `offer` sẽ làm họ tưởng nhiệm vụ bị mất. Cần lưu **state** chứ không lưu “NPC đang hiện node nào”.

### Save data của nhiệm vụ

```json
{
  "schemaVersion": 1,
  "questStage": 1,
  "oreCount": 2,
  "coins": 0
}
```

Ở ví dụ enum: `0=NotStarted`, `1=Active`, `2=Completed`. Record phải được validate trước khi áp dụng. Không lưu reference tới GameObject/TMP_Text, vì các object đó không tồn tại xuyên lần khởi động.

### Ví dụ persistence adapter cho lab

Tạo file `VillageQuestSaveDriver.cs` và gắn vào một GameObject sống cùng quest runtime. **Chỉ chạy với save thử riêng**; đường lưu của ví dụ không được trùng save slot production nếu bạn đang làm trên dự án có dữ liệu thật.

```csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class VillageQuestSaveDriver : MonoBehaviour
{
    [SerializeField]
    private VillageQuestRuntime quest;

    private string SavePath =>
        Path.Combine(
            Application.persistentDataPath,
            "qa_village_quest_v1.json");

    private void Awake()
    {
        if (quest == null)
            return;

        try
        {
            if (!File.Exists(SavePath))
                return;

            string json =
                File.ReadAllText(
                    SavePath, Encoding.UTF8);

            var data =
                JsonUtility.FromJson<VillageQuestSaveData>(
                    json);

            if (!quest.TryRestore(data))
            {
                Debug.LogWarning(
                    "[QUEST-QA] Invalid save; not applied.",
                    this);
            }
        }
        catch (Exception error)
        {
            Debug.LogWarning(
                "[QUEST-QA] Load failed: " +
                error.GetType().Name,
                this);
        }
    }

    private void OnEnable()
    {
        if (quest != null)
            quest.Changed += SaveNow;
    }

    private void OnDisable()
    {
        if (quest != null)
            quest.Changed -= SaveNow;
    }

    public void SaveNow()
    {
        if (quest == null)
            return;

        string temporaryPath = SavePath + ".tmp";

        try
        {
            string directory =
                Path.GetDirectoryName(SavePath);

            if (!string.IsNullOrEmpty(directory))
                Directory.CreateDirectory(directory);

            string json =
                JsonUtility.ToJson(quest.Snapshot());

            File.WriteAllText(
                temporaryPath,
                json,
                new UTF8Encoding(false));

            // Đơn giản cho lab: Copy KHÔNG bảo đảm
            // atomic durability trên mọi platform.
            File.Copy(
                temporaryPath,
                SavePath,
                true);

            File.Delete(temporaryPath);
        }
        catch (Exception error)
        {
            Debug.LogWarning(
                "[QUEST-QA] Save failed: " +
                error.GetType().Name,
                this);
        }
    }
}
```

### Những giới hạn không được bỏ qua

- `Application.persistentDataPath` phù hợp cho nhiều platform, nhưng path/backing storage khác nhau; **WebGL/mobile console** có yêu cầu I/O và đồng bộ riêng.
- `File.Copy` không phải transaction atomic. Nếu app bị kill khi copy, bản save có thể bị hỏng.
- Code không có **backup/recovery**, checksum, write journal hay migration từ schema v2. Chỉ nên dùng **QA profile riêng**.
- Event save chạy đồng bộ trên main thread; với save lớn/thường xuyên, cần batch/async hợp lý và không gọi Unity Object API sai thread.
- Nếu save fail sau khi reward đã cấp trong memory, UI vẫn có thể hiển thị Completed nhưng chưa bền vững trên đĩa. Production cần thiết kế **commit semantics** và trạng thái “đã lưu” riêng.
- `TryRestore` từ chối dữ liệu không hợp lệ, **không nên tự ghi đè** save hỏng nếu chưa có backup/recovery policy.
- Save nên được khôi phục **trước khi cho người chơi tương tác**; thứ tự `Awake/Start`, bootstrap và chuyển scene phải được quản lý để không đọc state mặc định do load chưa xong.
- Khi đổi schema hoặc thêm nhiều quest, dùng versioned DTO, stable quest IDs và migration thay vì sửa JSON thủ công theo tên trường.
- Không dùng `PlayerPrefs` như một kho an toàn cho token/credential hoặc giao dịch kinh tế quan trọng.

## 15. Kiểm tra graph trước khi chạy và trong CI

Một lỗi dễ có khi chỉnh Inspector: designer đổi `rewarded` thành `complete_message` nhưng quên sửa `choice.nextNodeId`. Runtime có thể đóng panel ngay sau khi trừ quặng khiến người chơi không thấy phần thưởng, dù reward logic vẫn đúng.

Tạo một **Editor-only validation** trong `Assets/Editor/VillageDialogueValidator.cs`:

```csharp
#if UNITY_EDITOR
using System;
using UnityEditor;
using UnityEngine;

public static class VillageDialogueValidator
{
    [MenuItem(
        "Tools/GAME_UNITY/Validate Village Dialogues")]
    public static void ValidateAll()
    {
        string[] assetGuids = AssetDatabase.FindAssets(
            "t:VillageDialogueGraph");

        int checkedGraphs = 0;
        int failedGraphs = 0;

        foreach (string guid in assetGuids)
        {
            string path =
                AssetDatabase.GUIDToAssetPath(guid);

            var graph =
                AssetDatabase.LoadAssetAtPath<
                    VillageDialogueGraph>(path);

            if (graph == null)
                continue;

            checkedGraphs++;

            if (!graph.ValidateGraph(out string error))
            {
                failedGraphs++;
                Debug.LogError(
                    "[DIALOGUE-QA] " + path +
                    " : " + error);
            }
        }

        Debug.Log(
            "[DIALOGUE-QA] Checked=" +
            checkedGraphs +
            " Failed=" + failedGraphs);

        if (checkedGraphs == 0 || failedGraphs > 0)
        {
            throw new InvalidOperationException(
                "Dialogue graph validation failed.");
        }
    }
}
#endif
```

### Gọi từ Editor và CI

- Trong Editor: dùng menu `Tools > GAME_UNITY > Validate Village Dialogues`.
- Trong CI: chạy Unity ở batch mode với `-executeMethod VillageDialogueValidator.ValidateAll` nếu pipeline đã cài Editor/License đúng.
- Lưu log và fail PR nếu có node/entry/choice target không hợp lệ.
- Không đưa script này vào Player build; `UnityEditor` chỉ dùng trong Editor assembly.
- Đừng sửa graph YAML bằng tay để che lỗi CI. Chỉnh asset trong Inspector và review diff.

### Kiểm tra cấu trúc chưa đủ

Validator mẫu **chưa phát hiện**:

- `Active` bị thiếu entry vì mọi ID vẫn hợp lệ.
- Nhánh `TurnInQuest` được gắn vào node `offer` và không có điều kiện hiển thị.
- Người chơi có thể bị kẹt trong cycle lựa chọn không có đường đóng.
- Lời thoại `“50 xu”` nhưng `RewardCoins` thật là 20 sau khi cân bằng lại.
- Một asset ScriptableObject mất bản dịch, voice, icon hoặc portrait.
- Một trigger NPC vô tình tham chiếu graph của NPC khác.
- Save/load xảy ra sau khi dialogue đã được mở.

Phải kết hợp **review nội dung, test Unity runtime và ma trận tình huống**. CI phát hiện lỗi nó được lập trình kiểm tra, không xác nhận chất lượng thiết kế hội thoại.

## 16. Unit test cho state transition và phần thưởng

Lỗi logic reward nên được kiểm tra bằng **Unity Test Framework** và test domain layer riêng, trước khi thử UI.

Ví dụ file `Assets/Tests/EditMode/VillageQuestRuntimeTests.cs` trong **test assembly** đã tham chiếu project assembly phù hợp:

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class VillageQuestRuntimeTests
{
    private GameObject _go;
    private VillageQuestRuntime _quest;

    [SetUp]
    public void SetUp()
    {
        _go = new GameObject("QuestTest");
        _quest = _go.AddComponent<VillageQuestRuntime>();
    }

    [TearDown]
    public void TearDown()
    {
        Object.DestroyImmediate(_go);
    }

    [Test]
    public void AcceptingTwiceDoesNotResetQuest()
    {
        Assert.IsTrue(_quest.TryAcceptQuest());
        Assert.IsFalse(_quest.TryAcceptQuest());
        Assert.AreEqual(
            VillageQuestStage.Active, _quest.Stage);
    }

    [Test]
    public void CannotTurnInWithTwoOre()
    {
        _quest.TryAcceptQuest();
        _quest.AddOre(2);

        Assert.IsFalse(_quest.TryTurnInQuest());
        Assert.AreEqual(2, _quest.OreCount);
        Assert.AreEqual(0, _quest.Coins);
    }

    [Test]
    public void TurnInConsumesThreeAndPaysOnce()
    {
        _quest.TryAcceptQuest();
        _quest.AddOre(5);

        Assert.IsTrue(_quest.TryTurnInQuest());
        Assert.AreEqual(2, _quest.OreCount);
        Assert.AreEqual(50, _quest.Coins);
        Assert.AreEqual(
            VillageQuestStage.Completed, _quest.Stage);

        Assert.IsFalse(_quest.TryTurnInQuest());
        Assert.AreEqual(50, _quest.Coins);
    }

    [Test]
    public void CompletedStateSurvivesRestore()
    {
        _quest.TryAcceptQuest();
        _quest.AddOre(3);
        Assert.IsTrue(_quest.TryTurnInQuest());

        VillageQuestSaveData save = _quest.Snapshot();

        Assert.IsTrue(_quest.TryRestore(save));
        Assert.IsFalse(_quest.TryTurnInQuest());
        Assert.AreEqual(
            VillageQuestStage.Completed, _quest.Stage);
    }

    [Test]
    public void InvalidSaveIsRejected()
    {
        var bad = new VillageQuestSaveData
        {
            schemaVersion = 100,
            questStage = -7,
            oreCount = -1,
            coins = -99
        };

        Assert.IsFalse(_quest.TryRestore(bad));
        Assert.AreEqual(
            VillageQuestStage.NotStarted, _quest.Stage);
    }
}
```

### Vì sao chỉ cần test domain trước UI?

Nếu `TurnInConsumesThreeAndPaysOnce` fail, vấn đề nằm ở nghiệp vụ, không phải TextMeshPro hay Graph. Khi domain pass, PlayMode test mới kiểm tra node `ready`, lựa chọn `Giao quặng` và scene interaction có gọi đúng command hay không. Phân lớp test giúp khoanh vùng lỗi nhanh hơn.

**Lưu ý:** Editor tests không chứng minh Player build cùng hành vi với IL2CPP/stripping, Input System và scene thật. Cần thêm **PlayMode/Player smoke tests** để xác minh khả năng tương tác trên thiết bị đích.

## 17. Vòng đời, object pool và scene unload

Hội thoại là UI tạm thời, quest progress là dữ liệu dài hơn một scene. Khi thay scene hoặc NPC bị pool/reuse, hai loại dữ liệu cần vòng đời khác nhau.

### Vòng đời đề xuất

```text
Bootstrap / GameSession owner
  ├── QuestRuntime           (progress của người chơi)
  ├── QuestSaveDriver        (durable save)
  └── Shared Dialogue UI     (chỉ 1 panel mở)

Village scene
  ├── NPC prefab            (InteractionZone + graph)
  └── Ore pickups           (theo spawn/pickup IDs)

Transition to another scene
  ├── Close panel
  ├── Detach scene callbacks
  ├── Preserve/load quest state một lần
  └── Create new interaction objects
```

### Các lỗi phổ biến

| Lỗi | Nguyên nhân | Cách phòng |
| --- | --- | --- |
| Quay lại làng thấy `NotStarted` | Scene tạo mới quest manager không load save | Một quest owner hoặc bootstrap load/restore đúng lúc |
| 2 dialogue panels mở cùng lúc | Mỗi NPC instantiate UI không có điều phối | Dùng một shared UI / interaction resolver |
| NPC hiển thị câu thoại của NPC trước | Reuse UI mà không reset node/data context | Reset state và graph/context khi Open |
| Quest được giao lại sau khi load | Save chưa được đọc hoặc sai schema | Validate và load trước khi Interact |
| Nhận thưởng hai lần | Reward gọi từ node UI, animation và callback | Chỉ domain `TryTurnInQuest` cấp thưởng |
| Ore pickup được nhặt lại khi scene reload | Không lưu pickup ID hoặc spawn policy | Stable pickup IDs / respawn rules |
| Event được gọi nhiều lần | Subscribe ở `OnEnable` nhưng không unsubscribe ở `OnDisable` | Paired lifecycle handlers |
| MissingReferenceException khi rời scene | Callback giữ UI/NPC đã Destroy | Close/unsubscribe và không giữ stale references |
| Quest biến mất khi NPC despawn | Quest state nằm trong NPC prefab | Chuyển state về GameSession owner |
| Save bị ghi trước khi stage mới áp dụng | Save operation xảy ra sai thứ tự | Domain commit rồi event save, kiểm tra return |
| Chuyển scene làm nút không nhận click | EventSystem hoặc Input Module bị mất/nhân đôi | Scene bootstrap và UI ownership |

**Không mặc định `DontDestroyOnLoad` là đủ.** Nếu mỗi lần vào làng lại tạo một QuestManager khác và cùng đánh dấu persistent, vấn đề còn nghiêm trọng hơn. Cần kiểm soát **một owner** hoặc dependency injection/service locator có vòng đời rõ.

## 18. UX: hội thoại có ý nghĩa thay vì chỉ đúng điều kiện

Một hệ phân nhánh kỹ thuật đúng vẫn có thể khiến người chơi nhầm nếu không hiển thị tiến trình rõ.

### Thực hành UX

- Có **chỉ báo Interact** khi đứng gần NPC, không hiện ngoài vùng.
- Nút nhận và từ chối khác nhau rõ; không dùng màu là tín hiệu duy nhất.
- Khi chưa đủ quặng, hiển thị `x/3`, không chỉ câu “chưa đủ”.
- Khi đủ quặng, ghi **“Giao 3 quặng → nhận 50 xu”** và cho hủy.
- Khi trả thành công, cập nhật quest log/HUD cùng trạng thái đã commit.
- Khi đã hoàn thành, NPC thay câu thoại để người chơi nhận ra tiến trình được ghi nhớ.
- Có hỗ trợ gamepad/keyboard/touch focus và nút đóng hội thoại.
- Nếu NPC có voice/audio, đồng bộ subtitle và ngắt voice đúng khi đổi node; không phát voice lặp do UI re-render.
- Đối với TextMeshPro tiếng Việt, kiểm tra font có đủ dấu và fallback glyph trên Player.
- Nếu có nhiều ngôn ngữ, tách **node ID ổn định** và **localized string key**, tránh dùng chính text hiển thị làm key logic.
- Nếu đang hiển thị lời thoại mà quest state đổi, hãy có chính sách **refresh/re-evaluate** rõ thay vì chuyển node không báo.

### Accessible choice UX

Lựa chọn cần có thứ tự focus dự đoán được, đủ kích thước trên màn cảm ứng, đọc được ở scaling lớn và có nhãn nêu hành động. Một lựa chọn “Có” có thể mơ hồ khi đọc bằng screen reader; “Nhận nhiệm vụ tìm 3 quặng” rõ hơn.

**Không ép thời gian giới hạn** cho người đọc thoại nếu game không có lý do gameplay thực sự. Nếu có timed choices, phải xử lý timeout/cancellation và accessibility riêng.

## 19. Troubleshooting theo lớp

| Triệu chứng | Tầng nghi ngờ | Kiểm tra |
| --- | --- | --- |
| Không có nút thoại | NPC Collider/trigger/Input callback | Tags, layers, Is Trigger, Player collider/Rigidbody |
| Click Interact không mở panel | Chưa gán `VillageDialogueUI` hoặc component disable | Inspector references, scene lifecycle |
| UI mở nhưng không có câu chữ | `lineLabel`/graph/node ID bị thiếu | Graph Inspector và `ValidateGraph` |
| Không thấy lựa chọn nhận nhiệm vụ | `QuestNotStarted` false do state bị load sai | QuestRuntime snapshot và entry ordering |
| Talk 2 vẫn thấy lời mời dù đã nhận | QuestRuntime bị tạo mới hoặc save/load sai | Một owner, Stage sau Accept |
| Talk 2 hiện `ready` khi mới có 2 quặng | Logic `CanTurnIn`/inventory khác nguồn | Domain condition và data ownership |
| Nút giao quặng vẫn hiện khi đã Completed | UI stale, graph condition thiếu | Recheck `Meets` và `TryTurnInQuest` |
| Mỗi lần mở lại cộng 50 xu | Thưởng trong node/dialogue Start | Chuyển thưởng vào TryTurnInQuest |
| Có đủ 3 quặng nhưng không giao được | Xu đạt cap, quest chưa Active, state stale | `CanTurnIn`; thông báo lý do cụ thể |
| Dialogue bị kẹt không đóng | Choice thiếu next/handler, panel ownership | Empty next = Close, nút Cancel |
| Nút được nhân bản khi đổi node | Không dọn choices cũ | `ClearChoices`, generation guard |
| Lỗi Missing Script trong NPC prefab | Refactor C#, assembly/meta | Component/serialized refs |
| Scene mới làm quest về mặc định | Manager không persistent và không restore | Bootstrap/save timing |
| Save hỏng khiến app crash | Parse/JSON không có validation | `TryRestore` và recovery policy |
| Quặng nhặt lại sau scene reload | Pickup reset không theo save/spawn | Pickup ID/respawn policy |
| NPC bị pool nhưng panel hiện thoại cũ | UI state không reset, graph context stale | Close khi despawn, open với context mới |
| Text “{ore}” không được thay | Sai placeholder hoặc line render path | Placeholder whitelist |
| UI tiếng Việt hiện ô vuông trên Android | TMP font thiếu glyph | Font asset/fallback và device test |
| Player build lỗi nhưng Editor chạy | Asset/reference/IL2CPP/stripping/input | Target build, Player logs, QA |
| Multiplayer cho guest tự phát thưởng | Domain chạy trên client không authority | Server-side quest and reward validation |

**Thứ tự điều tra hợp lý:** player interaction → UI references → dialogue graph → condition resolver → quest runtime → inventory/reward → save/scene lifecycle → Player-specific issues. Đừng sửa font khi thực ra entry không được chọn do Stage sai.

## 20. Ma trận kiểm thử GP-01 đến GP-28

Dùng `VillageQuestLab` với ba pickup quặng và graph có các node `offer`, `accepted`, `declined`, `progress`, `ready`, `rewarded`, `thanks`. Với những case có save hỏng hoặc dữ liệu biên, chỉ dùng **QA slot và dữ liệu thử**. Ghi **PASS / FAIL / BLOCKED / NOT RUN** kèm bằng chứng.

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **GP-01** | Player đứng ngoài vùng NPC, nhấn Interact | Không mở hội thoại |
| **GP-02** | Player vào vùng NPC, nhấn Interact | Mở đúng panel và graph |
| **GP-03** | `NotStarted`, mở thoại | Thấy node `offer` |
| **GP-04** | Chọn “Để sau” lần đầu | Stage giữ `NotStarted`, không nhận thưởng |
| **GP-05** | Sau từ chối, trò chuyện lần hai | Vẫn thấy `offer` |
| **GP-06** | Chọn “Nhận nhiệm vụ” | Stage chuyển `Active` đúng một lần |
| **GP-07** | Chọn nhận lần nữa qua code/test | `TryAcceptQuest()` trả false |
| **GP-08** | `Active`, quặng 0, trò chuyện lần hai | `progress` và 0/3 |
| **GP-09** | `Active`, quặng 2 | `progress` và 2/3 |
| **GP-10** | `Active`, quặng 3 | `ready` và choice Giao quặng |
| **GP-11** | `Active`, quặng 5, giao | Còn 2 quặng, +50 xu, Completed |
| **GP-12** | Sau Completed nói chuyện thêm | `thanks`, không có reward mới |
| **GP-13** | Spam nút Giao quặng | Chỉ nhận một reward |
| **GP-14** | Chọn “Để sau” ở `ready` | Không tiêu quặng, vẫn Active |
| **GP-15** | Nhặt đủ quặng **trước** khi Accept | Talk 1 vẫn `offer`; Talk 2 mới `ready` |
| **GP-16** | Quặng giảm giữa lúc panel mở | Command kiểm lại và từ chối giao nếu thiếu |
| **GP-17** | Số xu gần mức trần | Không tràn xu/không trừ quặng nếu không thể thưởng |
| **GP-18** | Graph thiếu target `rewarded` | Validation fail có thông báo |
| **GP-19** | Graph có hai node trùng ID | Validation fail |
| **GP-20** | Đổi node rồi click nút cũ liên tiếp | Generation guard không thực thi lại |
| **GP-21** | Ra khỏi vùng NPC khi panel mở | Hội thoại đóng, không đổi quest |
| **GP-22** | Unload/reload scene sau Accept | Quest Stage được giữ hoặc restore đúng |
| **GP-23** | Lưu sau nhặt 2 quặng, restart | Stage Active/Ore 2, Talk sau là progress |
| **GP-24** | Save Completed rồi restart | Talk là thanks; không trả thưởng lần nữa |
| **GP-25** | JSON QA sai version/giá trị âm | Không áp dụng save hỏng |
| **GP-26** | Pool pickup/re-enter scene | Không nhận lại vật phẩm trái respawn policy |
| **GP-27** | TMP font, focus, gamepad/mobile input | Lời thoại có dấu và lựa chọn điều khiển được |
| **GP-28** | Player build Release-like trên thiết bị đích | Quest, hội thoại, save và UI hoạt động đúng |

**Không đánh PASS GP-22–GP-28** nếu chỉ chạy EditMode tests. Scene lifecycle, restart thật, input trên thiết bị và filesystem persistence cần PlayMode/Player smoke test. Với multiplayer, thêm test nhiều client trên authority phù hợp trước khi đưa reward vào production.

### Mẫu ghi bằng chứng

```text
Build ID: gameunity-quest-lab-qa-01
Unity version / platform: ghi phiên bản đang chạy
Graph asset: BlacksmithDialogueGraph
Save state before: stage=Active, ore=2, coins=0
Action: Interact with Blacksmith
Expected: progress, "2/3"; no reward
Observed: ghi ảnh/video + text thực
Result: PASS / FAIL / BLOCKED / NOT RUN
Notes: không đưa dữ liệu tài khoản/secret vào log
```

## 21. Tính toán gameplay và analytics của nhiệm vụ

### A. Kiểm tra trạng thái sau hai lần giao tiếp

Giả sử người chơi có **5 quặng** và **10 xu** khi bắt đầu nói chuyện ở `Active`. Họ giao nhiệm vụ thành công:

\[
Ore_{after}=5-3=2
\]

\[
Coins_{after}=10+50=60
\]

\[
Stage_{after}=Completed
\]

Sau đó họ nói chuyện thêm **4 lần**. Vì domain từ chối `TryTurnInQuest()` ở `Completed`, phần thưởng vẫn là **50 xu một lần**, không phải `4 × 50`.

### B. Đo funnel nhận và hoàn thành nhiệm vụ

Giả sử trong một đợt QA có:

- **500** người chơi distinct đã mở hội thoại NPC ít nhất một lần.
- **320** người đã chọn Accept ít nhất một lần.
- **210** trong số 320 đã quay lại trò chuyện sau Accept.
- **130** trong số 320 đã TurnIn thành công trong cửa sổ quan sát.

Tỷ lệ Accept trong số người đã trò chuyện:

\[
AcceptRate=\frac{320}{500}\times100\%=64\%
\]

Tỷ lệ quay lại trong số người Accept:

\[
ReturnRate=\frac{210}{320}\times100\%
=65{,}625\%
\]

Tỷ lệ TurnIn thành công trong số người Accept:

\[
CompletionRate=\frac{130}{320}\times100\%
=40{,}625\%
\]

Nếu hỏi “trong nhóm quay lại đã hoàn thành” và **130 người hoàn thành đều thuộc nhóm 210 người quay lại** theo định nghĩa trên:

\[
\frac{130}{210}\times100\%
\approx61{,}90\%
\]

**Không lấy số lần NPC được click làm mẫu số người chơi distinct.** Một người có thể nói chuyện 10 lần, do dự hoặc mở/đóng panel mà không đổi quest stage. Ngoài ra, người chơi offline, từ chối analytics hoặc mới nhận nhiệm vụ ở cuối cửa sổ thống kê có thể khiến funnel bị thiếu dữ liệu.

### C. Những event telemetry nên và không nên ghi

| Event gợi ý | Khi nào phát? | Không nên làm |
| --- | --- | --- |
| `dialogue_opened` | Khi panel mở thành công, có quest ID | Không coi là nhận nhiệm vụ |
| `quest_accepted` | Khi `TryAcceptQuest` trả true | Không phát lặp mỗi lần nhìn node accepted |
| `quest_progressed` | Khi inventory/progress thay đổi nếu thật sự cần | Không gửi mọi frame |
| `quest_turnin_succeeded` | Khi domain commit TurnIn thành công | Không để telemetry tự quyết định reward |
| `quest_completed` | Khi stage chuyển sang Completed | Không gửi lại khi load save |
| `dialogue_closed` | Khi đóng panel | Không coi là nhiệm vụ thất bại |

Báo cáo theo **questId, buildId, session ID ngẫu nhiên nếu được phép**, tránh raw save, player chat, token hoặc thông tin cá nhân. Metrics cần tách số lượt phát sự kiện và số người/phiên distinct; nếu tính từ client events, ghi rõ giới hạn consent và khả năng mất dữ liệu.

## 22. Bài tập tổng hợp

### Bối cảnh GAME_UNITY

Một team làm game phiêu lưu có NPC thợ rèn `Blacksmith`. Nhiệm vụ `ore_delivery_01` yêu cầu **3 mảnh quặng** và thưởng **50 xu**. Game có HUD, pickup object pool, một scene làng và một scene mỏ. Nhiệm vụ phải hoạt động sau khi load/save và không thể nhận thưởng hai lần.

Dữ kiện để giải:

- `VillageQuestStage` có ba giá trị: `NotStarted`, `Active`, `Completed`.
- Dialogue graph gồm `offer, accepted, declined, progress, ready, rewarded, thanks`.
- Người chơi A từ chối lần đầu, nhận nhiệm vụ trong lần nói chuyện thứ hai.
- Người chơi B đã nhận quest và có 2 mảnh quặng khi nói chuyện lần hai.
- Người chơi C đã nhận quest, có 5 quặng và 10 xu khi nói chuyện lần hai, chọn giao.
- Một phiên QA có **500 người distinct** trò chuyện với NPC, **320** nhận nhiệm vụ, **210** quay lại sau Accept, **130** hoàn thành.
- Có một bug: sau khi reload scene, pickup quặng đã nhặt hiện lại; người chơi có thể nhận lại quặng.
- Có một bug khác: người chơi bấm nút `Giao` liên tục, thỉnh thoảng được cộng 100 xu.

### Yêu cầu

1. Vẽ sơ đồ entry rules cho 4 điều kiện `NotStarted`, `ActiveNotReady`, `ActiveReady` và `Completed`.
2. Liệt kê các choice tại node `offer` và hành động tương ứng.
3. Giải thích vì sao người chơi A ở lần nói chuyện thứ hai phải thấy `offer`, không phải `ready`.
4. Người chơi B phải thấy node nào và dòng tiến độ gì? Có được TurnIn không?
5. Người chơi C sau TurnIn còn bao nhiêu quặng, bao nhiêu xu và quest stage gì?
6. Ở lần nói chuyện tiếp theo của C, NPC phải nói gì và vì sao không trả thêm xu?
7. Nêu hai lớp guard giúp chống click lặp và stale UI.
8. Cho biết lý do **không cấp phần thưởng từ node `rewarded`** hoặc `OnEnable` của UI.
9. Tạo asset `BlacksmithDialogueGraph` theo bảng mục 7 và chạy `ValidateGraph`.
10. Lắp `VillageDialogueUI` vào scene với TMP_Text, Button prefab và Input Action Interact.
11. Dùng `OrePickup` trong scene mỏ, giải thích cần bổ sung gì để tránh nhận lại pickup sau scene reload.
12. Thực hiện test `TryTurnInQuest` cho trường hợp 2 quặng, 3 quặng và 5 quặng.
13. Thiết kế lưu/đọc tiến trình với `schemaVersion`; vì sao phải load trước khi người chơi tương tác NPC?
14. Viết một PlayMode/Player smoke test sau khi chuyển Village→Mine→Village.
15. Tính AcceptRate, ReturnRate, CompletionRate của đợt QA; chỉ rõ mẫu số.
16. Giải thích vì sao số lần nói chuyện không thay được số người distinct trong analytics.
17. Chọn ít nhất 15 ca **GP-01 đến GP-28**, ghi dữ liệu đầu vào và bằng chứng để đánh PASS.
18. Đề xuất nâng cấp cho multiplayer với authority về quest/reward.

## 23. Đáp án tự đối chiếu

### A. Những entry đúng

| Condition | Node |
| --- | --- |
| `QuestNotStarted` | `offer` |
| `QuestActiveNotReady` | `progress` |
| `QuestActiveReady` | `ready` |
| `QuestCompleted` | `thanks` |

Các trạng thái phải được đánh giá **mỗi khi mở hội thoại**. Nếu dùng `Always`, chỉ đặt sau các điều kiện cụ thể để làm fallback có chủ đích.

### B. Người chơi A từ chối rồi mới nhận

Sau Talk 1 chọn “Để sau”, `TryAcceptQuest` **không được gọi**, stage vẫn `NotStarted`. Vì vậy Talk 2 vào `offer`. Chỉ khi chọn “Nhận nhiệm vụ” mới chuyển `Active`.

### C. Người chơi B có 2 quặng

Stage `Active` nhưng `OreCount=2`, trong khi yêu cầu `3`. `CanTurnIn=false`, nên entry vào `progress` và câu thoại hiển thị **“Bạn đã có 2/3 mảnh quặng.”**. Không được trừ vật phẩm hay cộng xu.

### D. Người chơi C giao 3 trong 5 quặng

\[
Ore=5-3=2
\]

\[
Coins=10+50=60
\]

\[
Stage=Completed
\]

Talk tiếp theo vào `thanks`; `TryTurnInQuest` từ chối vì không còn stage `Active`. Không cộng thêm 50 xu.

### E. Guard chống reward trùng

- UI giữ `_viewGeneration` và đối chiếu node/condition lúc click, tránh callback của button cũ.
- Quest domain `TryTurnInQuest` kiểm tra stage, quặng và giới hạn xu rồi thực hiện thay đổi **một lần**.

Đây là hai lớp ở cùng một client. Với multiplayer cần server-authoritative validation/idempotency và xử lý persistence giao dịch.

### F. Pickup hồi sinh sai

Cần lưu `pickupId` đã thu hoặc một quy tắc spawn/respawn rõ ràng. Không reset `_collected` chỉ vì Unity bật lại GameObject khi quay lại scene. Nếu pool tái sử dụng, chỉ reset sau khi **spawn một entity mới có identity/vòng đời hợp lệ**.

### G. Save/load và lần nói chuyện sau

Save phải chứa `schemaVersion`, quest stage, số quặng và xu; khi mở lại, restore trước khi cho Interact. Nếu stage đã Completed, NPC luôn thấy node `thanks` chứ không phát lại quest.

### H. Tính funnel

\[
AcceptRate=320/500=64\%
\]

\[
ReturnRate=210/320=65{,}625\%
\]

\[
CompletionRate=130/320=40{,}625\%
\]

Nếu 130 người hoàn thành thuộc 210 người quay lại:

\[
130/210\approx61{,}90\%
\]

Các tỷ lệ dùng **những mẫu số khác nhau**. Phải ghi cohort/cửa sổ quan sát và phân biệt event attempts với distinct players.

### I. Các bước chứng minh game hoạt động

1. Test domain stage/reward bằng EditMode.
2. Validate graph trước khi mở scene.
3. PlayMode test nhận/từ chối/trò chuyện lại với các mức quặng.
4. Test scene transitions và inventory/pickup lifecycle.
5. Test save/restart trên QA save riêng.
6. Build Player Release-like trên thiết bị đích, kiểm tra TMP font, input, panel focus và không bị duplicate managers.
7. Chỉ chấm PASS những ca đã có bằng chứng, ghi **BLOCKED/NOT RUN** cho môi trường chưa có.

## 24. Ghi nhớ

- **“Trò chuyện lần hai” là một lần đánh giá lại state**, không phải điều kiện giao thưởng tự thân.
- **Quest stage và inventory là nguồn chân lý**; node/choice chỉ biểu diễn nội dung và hành động được phép.
- **Node ID, condition, command, nextNodeId phải tách biệt** để graph dễ chỉnh và kiểm tra.
- **ScriptableObject chứa định nghĩa**, còn tiến trình là runtime/save data; không ghi quest progress vào asset của project.
- **Accept và TurnIn phải kiểm tra điều kiện tại domain layer**, không chỉ ẩn nút UI.
- **Một nhiệm vụ được trả một lần**, trừ đúng vật phẩm và cộng đúng phần thưởng; stage Completed chặn lặp.
- **Đóng/mở panel không thay tiến trình**; từ chối nhiệm vụ để stage NotStarted và có thể nhận ở lần sau.
- **Quặng nhặt trước Accept** có thể tính theo inventory hiện có nếu luật game cho phép; phải ghi rõ chính sách.
- **Lưu stage, số quặng và xu bằng schema version**, không chỉ lưu node hiện tại; kiểm tra file hỏng và giao dịch save.
- **Node graph cần validation**, nhưng EditMode graph checks không thay PlayMode/Player tests.
- **Prefab, trigger, input và scene lifetime** phải có ownership rõ; tránh tạo nhiều quest managers hoặc duplicate UI.
- **Object pool và pickup reset** phải gắn với đúng entity lifecycle, không cho nhận quặng lặp ngoài chủ đích.
- **Khi chuyển sang multiplayer**, quest/reward/inventory cần authority và cơ chế chống replay/double submission.
- **Analytics về nhiệm vụ phải nêu đúng mẫu số**: người đã trò chuyện, người đã nhận, người quay lại và người hoàn thành là những cohort khác nhau.
- **Thử thật trên thiết bị đích**, đặc biệt font tiếng Việt, input, pause/resume và save qua restart.

Câu hỏi cốt lõi khi thiết kế mẫu hội thoại phân nhánh của **GAME_UNITY** là: **“Khi người chơi quay lại NPC, hệ thống có đọc đúng trạng thái nhiệm vụ và kho đồ hiện tại, chỉ cho phép hành động hợp lệ, và đảm bảo phần thưởng chỉ được cấp đúng một lần không?”** Khi trả lời được bằng state machine, code có kiểm tra và bộ test tái lập, hội thoại lần hai sẽ phản ánh tiến trình gameplay một cách nhất quán thay vì phụ thuộc số lượt click.
