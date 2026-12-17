# Phân loại dữ liệu thiết lập, tiến trình và trạng thái phiên chơi

Giả sử người chơi đang ở màn 3 của một trò chơi Unity, đã mở khóa kiếm bạc, bật phụ đề, đặt nhạc nền ở mức 30% và hiện còn 17 HP sau khi bị quái tấn công. Khi tắt game rồi mở lại, **những dữ liệu nào phải còn?** Khi bấm **New Game**, dữ liệu nào phải xóa? Khi chết và thử lại từ checkpoint, có nên giữ nguyên HP, vị trí quái, hiệu ứng buff và số vàng nhặt trong lượt chơi vừa rồi?

Không thể trả lời bằng một lệnh “save toàn bộ GameObject”. Cần phân biệt ít nhất ba loại dữ liệu: **thiết lập (settings)**, **tiến trình bền vững (progress)** và **trạng thái phiên chơi (session state)**. Việc phân loại quyết định **chủ sở hữu dữ liệu, thời gian tồn tại, thời điểm ghi xuống đĩa, cách khôi phục và luật Reset/New Game**.

Bài thuộc chương **Lưu tiến trình** của **GAME_UNITY**: phát triển và phát hành trò chơi với Unity, tổ chức Scene/GameObject/Prefab, hành vi C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm không phải một định dạng file duy nhất, mà là **thiết kế ranh giới giữa ba vòng đời dữ liệu** để trò chơi khôi phục được điều đáng giữ mà không lưu nhầm trạng thái nhất thời.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Settings**, **Progress**, **Session** và dữ liệu chỉ **tính được từ nguồn khác**.
- Xác định loại dữ liệu theo các thao tác **Quit/Restart**, **New Game**, **Retry**, **Load Checkpoint** và **Reset Settings**.
- Chọn **phạm vi sở hữu**: theo thiết bị, tài khoản, profile/save slot, lượt chơi hoặc Scene.
- Định nghĩa ranh giới **RAM → dữ liệu lưu bền**, bao gồm thời điểm commit và sự kiện save thích hợp.
- Tránh ghi trực tiếp GameObject/MonoBehaviour/Unity InstanceID hoặc cache tính toán vào save file.
- Dùng `PlayerPrefs` cho thiết lập đơn giản, `JsonUtility` và `Application.persistentDataPath` cho ví dụ dữ liệu tiến trình.
- Hiểu sự khác nhau giữa **khởi động lại phiên** và **khôi phục phiên dở**, cùng cách chọn checkpoint/snapshot.
- Bổ sung **schema version, stable ID, kiểm tra dữ liệu, backup và kế hoạch nâng cấp save format**.
- Thiết kế bài thực hành Unity và ma trận kiểm thử tình huống đóng game, lỗi file, thay đổi thiết bị và lưu đè.

## 2. Ba nhóm dữ liệu và câu hỏi phân loại

| Nhóm | Câu hỏi trả lời | Ví dụ | Có còn sau mở lại game? |
| --- | --- | --- | --- |
| **Settings** | “Người chơi muốn game được cấu hình thế nào?” | Âm lượng, phụ đề, ngôn ngữ, độ nhạy, layout nút, hỗ trợ màu. | Thường **có**, trừ khi Reset Settings. |
| **Progress** | “Người chơi đã đạt được những gì?” | Màn đã mở, quest hoàn thành, vật phẩm mở khóa vĩnh viễn, checkpoint, tiền đã xác nhận. | **Có**, cho tới khi New Game/delete slot hoặc thay đổi được xác nhận. |
| **Session** | “Thế giới đang diễn ra ra sao ngay bây giờ?” | HP hiện tại, combo, vị trí NPC, mục tiêu AI, cooldown, đạn đang bay, trạng thái Pause. | **Thường không**; chỉ lưu một phần nếu game hỗ trợ Resume Session. |

**Nhóm thứ tư rất hữu ích:** **Derived/Cache** — dữ liệu có thể tính lại từ nguồn gốc, như phần trăm thanh XP, nhãn “Level 4”, tổng sát thương sau buff, vị trí UI hoặc danh sách entity đang hiển thị. Thường **không ghi** nhóm này xuống save file, vì có thể tạo hai nguồn thông tin mâu thuẫn nhau.

### 2.1. Sơ đồ quyết định nhanh

```mermaid
flowchart TD
    A["Một trường dữ liệu trong game"]
    B{"Có thể tính lại chính xác<br/>từ dữ liệu gốc?"}
    C["Derived / Cache<br/>không cần lưu"]
    D{"Đại diện sở thích<br/>hoặc lựa chọn cấu hình?"}
    E["Settings<br/>lưu theo thiết bị/tài khoản"]
    F{"Đại diện thành tựu<br/>hay checkpoint được xác nhận?"}
    G["Progress<br/>lưu theo profile/slot"]
    H{"Cần tiếp tục đúng<br/>phiên dở sau khởi động?"}
    I["Session snapshot<br/>lưu có chủ đích"]
    J["Session runtime<br/>tạo lại khi bắt đầu lượt"]
    A --> B
    B -->|"Có"| C
    B -->|"Không"| D
    D -->|"Có"| E
    D -->|"Không"| F
    F -->|"Có"| G
    F -->|"Không"| H
    H -->|"Có"| I
    H -->|"Không"| J
```

Sơ đồ là **khung đặt câu hỏi**, không phải luật máy móc. Cùng một giá trị có thể đổi nhóm theo thiết kế: “số vàng đang mang” trong game roguelike có thể chỉ là **Session**; khi qua checkpoint và được cộng vào ngân hàng, phần vàng được xác nhận trở thành **Progress**.

### 2.2. Lấy trạng thái người chơi làm ví dụ

| Trường | Nhóm mặc định | Vì sao? |
| --- | --- | --- |
| `musicVolume = 0.3f` | Settings | Lựa chọn âm lượng phải còn qua nhiều lần chơi. |
| `languageCode = "vi"` | Settings | Ảnh hưởng UI/âm thanh, không phải thành tựu. |
| `unlockedLevelIds = ["level_01", "level_02"]` | Progress | Màn đã mở phải giữ sau khi thoát. |
| `completedQuestIds = ["quest_find_key"]` | Progress | Thành tựu có thể được xác nhận và dùng sau này. |
| `checkpointId = "village_gate"` | Progress | Điểm bắt đầu khi retry/load. |
| `hp = 17` | Session | Thường khởi tạo lại theo luật checkpoint hoặc New Run. |
| `comboMultiplier = 3` | Session | Chỉ có ý nghĩa trong một cuộc giao tranh. |
| `pauseOpen = true` | Session/UI runtime | Khởi động lại game thường không cần mở ở trạng thái Pause cũ. |
| `experienceBarPercent = 0.64f` | Derived | Tính từ XP hiện có và XP cần để lên cấp. |
| `GameObject.GetInstanceID()` | Runtime identity | Không phải ID bền qua các lần chạy. |

## 3. Vòng đời nào quyết định việc lưu?

### 3.1. Ma trận hành động phổ biến

| Hành động | Settings | Progress | Session |
| --- | --- | --- | --- |
| **Tắt game rồi mở lại** | Khôi phục cài đặt. | Nạp từ save slot. | Tạo lại theo checkpoint, trừ khi hỗ trợ Resume. |
| **Retry sau khi chết** | Giữ nguyên. | Giữ thành tựu đã commit. | Reset HP, đạn, combo, AI theo luật retry. |
| **Load Checkpoint** | Giữ nguyên. | Dùng checkpoint đã lưu; không hồi sinh mọi thành tựu theo ý muốn. | Tạo lượt mới tại checkpoint, reset trạng thái nhất thời. |
| **New Game ở slot đang chơi** | Thường giữ nguyên. | Xóa/reset riêng slot được chọn. | Tạo phiên ban đầu. |
| **Reset Settings** | Về mặc định của phiên bản hiện tại. | **Không xóa** màn/quest đã mở. | Thường giữ nguyên hoặc áp dụng lại tùy setting. |
| **Đổi profile/slot** | Có setting global giữ, setting theo profile đổi. | Nạp tiến trình của profile/slot mới. | Hủy phiên cũ, tạo lại theo slot mới. |
| **Đổi Scene** | Giữ. | Giữ; chỉ cập nhật khi có milestone. | Chỉ giữ phần được GameState thiết kế sống qua Scene. |

**“Save game” không nhất thiết bằng “save Session”.** Một game hành động có thể lưu checkpoint và các unlock, nhưng sau khi thoát luôn đưa người chơi tới điểm an toàn. Một game xây dựng thế giới lại có thể cần snapshot vật thể và vị trí chi tiết để tiếp tục đúng trạng thái. Cả hai hợp lệ, miễn giao diện **Save/Continue** mô tả trung thực hành vi.

### 3.2. Commit và dữ liệu chưa xác nhận

Giả sử người chơi nhặt 7 đồng vàng trong một màn:

1. Khi vừa nhặt, `session.unbankedCoins += 7`.
2. Người chơi đến checkpoint, hệ game xác nhận “bank” → `progress.bankedCoins += session.unbankedCoins` và `session.unbankedCoins = 0`.
3. Dữ liệu Progress được đánh dấu **dirty** và ghi xuống save.
4. Nếu người chơi chết trước checkpoint, game quyết định có mất vàng tạm hay không theo thiết kế.

Phân biệt **nhận được trong lượt chơi** với **đã được commit thành tiến trình** giúp tránh bug nhân đôi tài nguyên khi checkpoint bị kích hoạt lại hoặc khi load file trong lúc session đang giữ bản sao chưa bank.

## 4. Phạm vi sở hữu: máy, tài khoản, profile và lượt chơi

Một trường dữ liệu đúng nhóm nhưng **sai owner** vẫn tạo lỗi. Ví dụ độ phân giải 4K lưu theo tài khoản rồi đồng bộ sang điện thoại có thể khiến UI hiển thị sai; màn đã mở lại không nên bị xóa khi người dùng chỉ reset âm lượng.

| Owner/scope | Dữ liệu phù hợp | Ranh giới |
| --- | --- | --- |
| **Thiết bị/app installation** | Độ phân giải cửa sổ, đồ họa, âm lượng local, tùy chọn dùng tay cầm. | Không phải lúc nào cũng đồng bộ giữa PC và mobile. |
| **Tài khoản** | Lựa chọn cross-device, ngôn ngữ, quyền lợi được server xác nhận. | Cần chính sách đăng nhập/cloud/server. |
| **Profile/save slot** | Quest hoàn thành, mở khóa, checkpoint, XP/level, tài sản của nhân vật. | Không để slot A ghi đè slot B. |
| **Run/session** | HP hiện tại, buff, combo, timer đang chạy, kẻ địch đang đuổi. | Reset khi lượt kết thúc, trừ một snapshot Resume được chỉ định. |
| **Scene/local UI** | Menu đang mở, focus hiện tại, object đang hover, dialog tạm. | Thường không tồn tại qua Scene unload/app restart. |

**Lưu theo file/slot có namespace rõ ràng.** Ví dụ `profiles/slot_01/progress.json` và `profiles/slot_02/progress.json`; còn `settings.local` hoặc PlayerPrefs keys có thể dùng chung cho cả hai slot. Nếu cài đặt như độ khó thực sự là quy tắc của một run, nó có thể thuộc **Progress hoặc Run Configuration** thay vì Settings global.

### 4.1. Hỏi ai có quyền thay đổi?

- **Settings:** UI Settings sở hữu yêu cầu, Settings Service áp dụng thay đổi cho AudioMixer, Render Pipeline, Input Actions hoặc localization.
- **Progress:** QuestManager/LevelFlow/Inventory xác nhận milestone, Save Service tạo snapshot và lưu.
- **Session:** Combat/PlayerController/AI cập nhật trong RAM. Chúng không nên mỗi frame tự mở file save.
- **Server authoritative game:** tiến trình/tiền/vật phẩm có giá trị liên tài khoản cần chủ sở hữu server và cơ chế xác nhận; save client không đủ đảm bảo chống sửa gian lận.

## 5. Thiết kế source of truth và dữ liệu có thể tính lại

```mermaid
flowchart LR
    UI["Settings UI"] --> S["Settings Service<br/>dữ liệu đang áp dụng"]
    GAME["Quest/Level/Inventory"] --> P["Progress Service<br/>state đã xác nhận"]
    LIVE["Combat/AI/Physics"] --> R["Run Session State<br/>volatile"]
    S --> STORE1["PlayerPrefs / Settings Store"]
    P --> STORE2["Progress Save Slot"]
    R -->|"checkpoint được xác nhận"| P
    R -.->|"chỉ khi có Continue Run"| SNAP["Optional Resume Snapshot"]
    S --> VIEW["HUD/Audio/Graphics"]
    P --> VIEW
    R --> VIEW
```

**Một giá trị có một nguồn gốc chính.** Nếu `unlockedLevelIds` được lưu trong file Progress, màn chọn level phải **đọc từ Progress Service**, không giữ một bool `buttonUnlocked` rồi lưu thêm như một nguồn song song. Khi Progress đổi, UI cập nhật lại từ nguồn đó.

Ví dụ về dữ liệu **không nên lưu hai lần**:

- `playerLevel` và `xpTotal` nếu level có thể tính chính xác từ bảng XP (chọn một nguồn theo thiết kế).
- `inventoryCount` nếu đã lưu danh sách vật phẩm.
- `isQuestFinished` trong cả danh sách quest và một bool lẻ cho cùng ID.
- `healthBarFillAmount` nếu đã có current HP và max HP (khi game thực sự lưu HP).
- `settingsButtonColor` nếu màu suy ra từ lựa chọn accessibility.

**Ngoại lệ hợp lý:** có thể lưu cache để tăng tốc nếu có cơ chế **version/invalidating** rõ ràng, nhưng cache không được là thẩm quyền cuối cùng cho tiến trình.

## 6. Settings: lựa chọn của người chơi, không phải thành tựu

### 6.1. Ví dụ Settings

| Trường | Kiểu | Mặc định minh họa | Khi ghi |
| --- | --- | --- | --- |
| Music volume | `float` từ 0 tới 1 | `0.8f` | Khi xác nhận thay đổi Slider hoặc rời Settings. |
| Subtitles | `bool` | `true` | Khi Toggle thay đổi. |
| Language | Mã `string` ổn định | `"vi"` | Khi chọn ngôn ngữ; tải tài nguyên localization phù hợp. |
| Camera sensitivity | `float` dương | `1.0f` | Khi xác nhận thay đổi. |
| Color-assist preset | Enum/string ID | `"default"` | Khi chọn trợ năng. |
| Resolution | Phụ thuộc thiết bị | Theo hệ/thiết kế | Áp dụng riêng từng platform, có xác nhận và fallback. |

**Settings phải được validate khi nạp:** âm lượng kẹp vào [0,1], ngôn ngữ chưa được hỗ trợ thì dùng fallback, màn hình không có resolution đã lưu thì chọn chế độ hợp lệ. Không giả định file/settings key cũ luôn đúng sau một bản cập nhật.

### 6.2. PlayerPrefs phù hợp cho key đơn giản

Unity cung cấp `PlayerPrefs` với `int`, `float`, `string`; nó hữu ích cho **cài đặt nhỏ và ít trường**, nhưng **không mã hóa** và không phải kho dữ liệu bảo mật. Dùng key có prefix riêng để không xung đột giữa menu, scene và các phiên bản demo.

```csharp
const string MusicKey = "game.settings.musicVolume";
const string SubtitleKey = "game.settings.subtitles";

float musicVolume = Mathf.Clamp01(
    PlayerPrefs.GetFloat(MusicKey, 0.8f));
bool subtitlesEnabled = PlayerPrefs.GetInt(SubtitleKey, 1) != 0;

PlayerPrefs.SetFloat(MusicKey, 0.35f);
PlayerPrefs.SetInt(SubtitleKey, 1);
PlayerPrefs.Save(); // Dùng ở thời điểm phù hợp, không gọi mỗi frame.
```

**Không dùng PlayerPrefs lưu token đăng nhập, mật khẩu hoặc dữ liệu nhạy cảm.** Ngoài ra, người chơi có thể chỉnh dữ liệu local; nếu tiền/vật phẩm ảnh hưởng kinh tế multiplayer, cần kiểm soát từ phía server.

`PlayerPrefs.DeleteAll()` là thao tác **xóa mọi key của ứng dụng** trong kho PlayerPrefs, không phải “reset riêng âm lượng”. Khi làm nút Reset Settings, ưu tiên **DeleteKey/ghi lại các key settings cụ thể** để không vô tình xóa dữ liệu của các hệ khác từng sử dụng PlayerPrefs.

## 7. Progress: thành tựu, checkpoint và ID ổn định

Progress cần trả lời “những gì đã được xác nhận và phải còn khi tải lại?”. Một DTO minh họa có thể chứa:

```json
{
  "schemaVersion": 1,
  "unlockedLevelIds": ["level_01", "level_02"],
  "completedQuestIds": ["quest_find_key"],
  "checkpointId": "village_gate",
  "bankedCoins": 42
}
```

**Các ID phải ổn định theo nội dung game.** Đừng lưu `GameObject.GetInstanceID()` hoặc index phần tử trong một mảng Asset nếu thứ tự có thể thay đổi khi build. Thay vào đó, dùng ID như `"level_02"`, `"quest_find_key"`, `"village_gate"` và có bảng ánh xạ ID → Scene/Quest Definition do hệ nội dung kiểm soát.

### 7.1. Tiến trình thường phải nhất quán

- Khi `quest_find_key` đã hoàn thành, không đếm hoàn thành lại mỗi khi tải Scene.
- Nếu checkpoint hiện tại là `village_gate`, ID đó phải tồn tại trong dữ liệu nội dung của phiên bản game, hoặc có **fallback/migration**.
- Nếu `unlockedLevelIds` chứa cùng ID hai lần, hiển thị UI và hệ thưởng không nên nhân đôi phần thưởng.
- Tiền đã xác nhận cần kiểm tra hợp lệ (không âm, không vượt giới hạn của thiết kế).
- Nếu quest mở khóa một tính năng mới, quyết định có cần **lưu cả hai** hay có thể suy ra từ quest đã hoàn thành phải được nhất quán.

### 7.2. Checkpoint là tiến trình, nhưng không phải bản sao toàn bộ thế giới

`checkpointId = "village_gate"` có thể cho phép load tại cửa làng và **tạo HP mới**, respawn kẻ địch theo luật. Nó không mặc nhiên lưu mọi projectile, Animator time, vị trí từng NPC và trạng thái menu.

Nếu game yêu cầu “tiếp tục chính xác khi đang đi dở”, thiết kế **Session Snapshot** riêng ở mục 8 thay vì âm thầm nhét mọi trạng thái gameplay vào Progress.

## 8. Session: trạng thái của lượt chơi và lựa chọn Resume

Session có tốc độ thay đổi cao và thường gắn với vòng đời Scene/GameState:

| Session field | Thay đổi lúc nào | Cách khôi phục mặc định |
| --- | --- | --- |
| Current HP / stamina | Combat, hồi phục. | Theo giá trị bắt đầu tại checkpoint, không nhất thiết HP trước khi thoát. |
| Position/velocity Rigidbody | Physics step. | Teleport về điểm spawn/checkpoint; để Physics thiết lập lại trạng thái hợp lệ. |
| Combo/cooldown | Mỗi hit hoặc update. | Reset theo luật bắt đầu lượt. |
| Temporary buff | Khi nhặt buff/hết thời gian. | Reset; hoặc có quy định snapshot nếu Resume thật. |
| Enemy target / AI state | AI update. | Spawn/init lại AI; không lưu tham chiếu GameObject runtime. |
| Unbanked coins | Khi nhặt trong run. | Mất/giữ theo luật retry/checkpoint. |
| Pause panel, selected Button | UI input. | Đưa UI về màn đầu hoặc gameplay theo flow. |

### 8.1. Hai trải nghiệm khác nhau

**Continue from checkpoint:** nạp Progress và tạo Session mới; người chơi xuất hiện ở checkpoint đã xác nhận, không bảo đảm thế giới giống hệt trước khi đóng game.

**Resume exact session:** lưu snapshot có thiết kế rõ cho vị trí, HP, trạng thái nhiệm vụ giữa chừng, cửa, NPC quan trọng, RNG seed/timeline nếu cần. Phải khôi phục theo thứ tự, giải quyết tham chiếu giữa entity và đồng bộ Physics/Animator/Audio. Đây là **một tính năng bổ sung**, không phải kết quả mặc định của việc “save progress”.

Nếu có tính năng Continue Run, nên ghi snapshot dưới **namespace/file riêng**, ví dụ `profiles/slot_01/resume.json`, kèm `runId` và `schemaVersion` để không nhầm với Progress. Khi người chơi chết hoặc hoàn tất run, xóa/vô hiệu snapshot theo luật.

### 8.2. Những dữ liệu “ở giữa” cần quy tắc commit

Một vật phẩm nhặt giữa màn có thể thuộc:

- **Session** nếu chỉ giữ cho tới checkpoint; chết trước đó sẽ mất.
- **Progress** ngay lúc nhặt nếu game hỗ trợ autosave mỗi vật phẩm có giá trị.
- **Snapshot** nếu thiết kế cho phép tiếp tục đúng chỗ sau thoát ứng dụng.

Không chọn nhóm theo **kiểu C#** (int/string/GameObject) mà theo **lời hứa gameplay** với người chơi.

## 9. DTO lưu dữ liệu: tách runtime GameObject khỏi save file

**DTO (Data Transfer Object)** là cấu trúc dữ liệu chỉ chứa những trường cần lưu, độc lập với Component runtime. Trong Unity, `JsonUtility` hỗ trợ các trường public của lớp/struct `[Serializable]` theo quy tắc Unity serialization, nhưng không phù hợp trực tiếp với `Dictionary<K,V>` hoặc mạng tham chiếu GameObject phức tạp.

### 9.1. Hai dữ liệu bền và một dữ liệu runtime

Tạo `Assets/Scripts/SaveLab/SaveModels.cs`:

```csharp
using System;
using System.Collections.Generic;

[Serializable]
public sealed class GameSettingsData
{
    public float musicVolume = 0.8f;
    public bool subtitlesEnabled = true;
    public string languageCode = "vi";
}

[Serializable]
public sealed class ProgressSaveData
{
    public int schemaVersion = 1;
    public List<string> unlockedLevelIds =
        new List<string> { "level_01" };
    public List<string> completedQuestIds =
        new List<string>();
    public string checkpointId = "hub_spawn";
    public int bankedCoins = 0;
}

// Không serialize trong demo: dữ liệu chỉ sống trong RAM
// của lượt chơi hiện tại.
public sealed class RunSessionState
{
    public int currentHp = 100;
    public int unbankedCoins;
    public float comboMultiplier = 1f;
    public bool isPaused;
}
```

**Cách đặt tên quan trọng:** `ProgressSaveData` có `schemaVersion` để kiểm định dạng và migration. `RunSessionState` không đưa vào `JsonUtility.ToJson`; việc lớp có public fields không khiến nó tự động được lưu. Chỉ hệ Save gọi serialize DTO cụ thể mới quyết định ranh giới.

### 9.2. Những giới hạn cần xử lý từ đầu

- `JsonUtility` không tự serialize **C# properties** (`get; set;`) như public fields thông thường; dùng fields đúng quy tắc hoặc hệ serialization phù hợp.
- `Dictionary<K,V>` không được Unity serialization hỗ trợ trực tiếp trong workflow này; dùng `List<T>` chứa cặp ID/value rồi chuyển về dictionary runtime nếu cần.
- `FromJson<T>` **không bảo đảm chạy constructor/field initializer** của lớp để đặt giá trị mặc định cho trường thiếu. Phải **validate và normalize sau khi đọc**.
- Không ghi tham chiếu `GameObject`/`Transform`/`ScriptableObject` với hy vọng InstanceID giữ nguyên qua lần chạy khác. Lưu **stable asset/content ID**.
- Không dùng enum số nguyên theo vị trí trong danh sách nội dung nếu việc thêm/sắp xếp enum làm ý nghĩa cũ thay đổi; thiết kế migration cho dữ liệu đã phát hành.
- Không đồng thời thay đổi DTO ở main thread trong lúc một background serialization task đang đọc nó; tạo snapshot bất biến trước nếu triển khai async.

## 10. Thực hành Unity: hai vùng lưu bền, một phiên chơi trong RAM

Ví dụ dùng **PlayerPrefs** cho hai setting và **JSON file** cho Progress. Session được tạo mới trong RAM. Đây là demo để quan sát phân loại; phần sản phẩm cần bổ sung **ghi file an toàn, backup, kiểm thử hỏng dữ liệu và hệ save không blocking** theo mục 11.

### 10.1. Cấu trúc Scene

```text
SaveClassificationLab
├── Main Camera
└── SaveDemo             (SaveClassificationLab)

Assets/Scripts/SaveLab/
├── SaveModels.cs
└── SaveClassificationLab.cs
```

Tạo Scene trống, GameObject `SaveDemo`, gắn script dưới đây. Game view sẽ có nút **đổi âm lượng**, **nhặt vàng tạm**, **xác nhận checkpoint**, **mở khóa level**, **bắt đầu run mới**, **New Game** và **Reset Settings**. Script dùng `OnGUI` để bạn không phải cấu hình Canvas; bản game thực nên chuyển sang uGUI/UI Toolkit và gọi các method tương ứng.

### 10.2. Code `SaveClassificationLab.cs`

```csharp
using System;
using System.IO;
using UnityEngine;

public sealed class SaveClassificationLab : MonoBehaviour
{
    private const int SchemaVersion = 1;
    private const string MusicKey = "save_lab.settings.music";
    private const string SubtitleKey = "save_lab.settings.subtitles";
    private const string FileName = "save_lab_progress_v1.json";

    private GameSettingsData settings;
    private ProgressSaveData progress;
    private RunSessionState session;

    private bool progressDirty;
    private bool saveBlocked;

    private string SaveFile =>
        Path.Combine(Application.persistentDataPath, FileName);

    private void Awake()
    {
        settings = new GameSettingsData
        {
            musicVolume = Mathf.Clamp01(
                PlayerPrefs.GetFloat(MusicKey, 0.8f)),
            subtitlesEnabled =
                PlayerPrefs.GetInt(SubtitleKey, 1) != 0
        };

        progress = new ProgressSaveData();
        session = new RunSessionState();
        LoadProgress();
    }

    public void SetMusicVolume(float value)
    {
        settings.musicVolume = Mathf.Clamp01(value);
        PlayerPrefs.SetFloat(MusicKey, settings.musicVolume);
        PlayerPrefs.Save();
    }

    public void ToggleSubtitles()
    {
        settings.subtitlesEnabled = !settings.subtitlesEnabled;
        PlayerPrefs.SetInt(
            SubtitleKey, settings.subtitlesEnabled ? 1 : 0);
        PlayerPrefs.Save();
    }

    public void PickUpRunCoins()
    {
        // Chỉ đổi Session: chưa đụng file Progress.
        session.unbankedCoins += 7;
    }

    public void CompleteCheckpoint()
    {
        // Chuyển dữ liệu Session thành Progress được xác nhận.
        progress.bankedCoins += session.unbankedCoins;
        session.unbankedCoins = 0;
        progress.checkpointId = "village_gate";
        progressDirty = true;
        SaveProgress();
    }

    public void UnlockLevel2()
    {
        if (!progress.unlockedLevelIds.Contains("level_02"))
        {
            progress.unlockedLevelIds.Add("level_02");
            progressDirty = true;
            SaveProgress();
        }
    }

    public void StartFreshRun()
    {
        // Ví dụ retry: không động tới Settings hoặc Progress.
        session = new RunSessionState();
    }

    public void StartNewGame()
    {
        // Thao tác phá dữ liệu Progress: cần xác nhận ở UI thật.
        progress = new ProgressSaveData();
        session = new RunSessionState();
        saveBlocked = false; // Người chơi chủ động bỏ save cũ.
        progressDirty = true;
        SaveProgress();
    }

    public void ResetSettings()
    {
        settings = new GameSettingsData();
        PlayerPrefs.DeleteKey(MusicKey);
        PlayerPrefs.DeleteKey(SubtitleKey);
        PlayerPrefs.Save();
    }

    private void LoadProgress()
    {
        if (string.IsNullOrEmpty(Application.persistentDataPath))
        {
            saveBlocked = true;
            Debug.LogError(
                "Nền tảng này không có persistentDataPath hợp lệ.",
                this);
            return;
        }

        if (!File.Exists(SaveFile))
            return; // New player: giữ Progress mặc định.

        try
        {
            string json = File.ReadAllText(SaveFile);
            ProgressSaveData loaded =
                JsonUtility.FromJson<ProgressSaveData>(json);

            if (loaded == null ||
                loaded.schemaVersion != SchemaVersion ||
                loaded.unlockedLevelIds == null ||
                loaded.completedQuestIds == null ||
                loaded.bankedCoins < 0 ||
                string.IsNullOrEmpty(loaded.checkpointId))
            {
                throw new InvalidDataException(
                    "Save schema hoặc dữ liệu không hợp lệ.");
            }

            progress = loaded;
        }
        catch (Exception error)
        {
            // Không tự ghi đè file hỏng/version lạ bằng mặc định.
            saveBlocked = true;
            Debug.LogError(
                "Không đọc được Progress: " + error.Message,
                this);
        }
    }

    public bool SaveProgress()
    {
        if (!progressDirty || saveBlocked)
            return false;

        try
        {
            string directory = Application.persistentDataPath;
            if (string.IsNullOrEmpty(directory))
                throw new IOException("Không có đường dẫn lưu.");

            Directory.CreateDirectory(directory);
            string json = JsonUtility.ToJson(progress, true);
            File.WriteAllText(SaveFile, json);
            progressDirty = false;
            return true;
        }
        catch (Exception error)
        {
            Debug.LogError(
                "Ghi Progress thất bại: " + error.Message,
                this);
            return false;
        }
    }

    private void OnApplicationPause(bool paused)
    {
        // Best effort; không phải đảm bảo save khi OS kill app.
        if (paused && progressDirty)
            SaveProgress();
    }

    private void OnApplicationQuit()
    {
        if (progressDirty)
            SaveProgress();
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(12f, 12f, 430f, 430f), GUI.skin.box);

        GUILayout.Label("SAVE CLASSIFICATION LAB");
        GUILayout.Label(
            "Settings: music=" + settings.musicVolume.ToString("F1") +
            ", subtitles=" + settings.subtitlesEnabled);
        GUILayout.Label(
            "Progress: bankedCoins=" + progress.bankedCoins +
            ", checkpoint=" + progress.checkpointId);
        GUILayout.Label(
            "Level 2 unlocked: " +
            progress.unlockedLevelIds.Contains("level_02"));
        GUILayout.Label(
            "Session: HP=" + session.currentHp +
            ", unbankedCoins=" + session.unbankedCoins);
        GUILayout.Label(
            "Save blocked: " + saveBlocked);

        if (GUILayout.Button("Settings: toggle volume"))
            SetMusicVolume(
                settings.musicVolume > 0.5f ? 0.3f : 0.8f);

        if (GUILayout.Button("Settings: toggle subtitles"))
            ToggleSubtitles();

        if (GUILayout.Button("Session: pick up 7 coins"))
            PickUpRunCoins();

        if (GUILayout.Button("Progress: reach checkpoint"))
            CompleteCheckpoint();

        if (GUILayout.Button("Progress: unlock level 2"))
            UnlockLevel2();

        if (GUILayout.Button("Session: restart run"))
            StartFreshRun();

        if (GUILayout.Button("New Game (overwrite progress!)"))
            StartNewGame();

        if (GUILayout.Button("Reset Settings (only)"))
            ResetSettings();

        GUILayout.EndArea();
    }
}
```

### 10.3. Điều gì được ghi, điều gì không?

| Nút bấm | Dữ liệu trong RAM | Dữ liệu bền | Quan sát khi khởi động lại |
| --- | --- | --- | --- |
| **Toggle volume** | `settings.musicVolume` đổi. | PlayerPrefs key `save_lab.settings.music` đổi. | Giữ âm lượng đã chọn. |
| **Pick up 7 coins** | `session.unbankedCoins += 7`. | **Chưa ghi Progress**. | Vàng tạm không còn nếu thoát trước checkpoint. |
| **Reach checkpoint** | Chuyển vàng tạm sang `progress.bankedCoins`. | File JSON chứa bankedCoins và checkpoint mới. | Giữ vàng đã bank và checkpoint. |
| **Unlock level 2** | Thêm stable ID nếu chưa có. | JSON tiến trình được ghi. | Level 2 vẫn mở, không nhân đôi ID. |
| **Restart run** | Tạo Session mới, HP = 100 và vàng tạm = 0. | Không đổi. | Progress/Settings giữ nguyên. |
| **New Game** | Reset Progress và Session. | **Ghi đè file Progress hiện tại**. | Level 2/coins/checkpoint về mặc định. |
| **Reset Settings** | Cài đặt về mặc định. | Xóa **chỉ hai key** của demo. | Progress không bị mất. |

**Lưu ý an toàn:** trong demo, nút **New Game** thao tác ngay, để người học dễ quan sát. **Trong game phát hành phải có hộp thoại xác nhận**, hiển thị đúng slot sắp bị ghi đè và cho người chơi Cancel. Nếu có cloud save, phải phân biệt reset local với xóa tiến trình trên tài khoản.

### 10.4. Tình huống file lỗi

Nếu `save_lab_progress_v1.json` có version không hỗ trợ hoặc trường bắt buộc bị lỗi, demo đặt `saveBlocked = true` để **không tự ghi đè file cũ** bằng progress mặc định. Đây là lựa chọn an toàn hơn việc đọc lỗi rồi âm thầm tạo save mới.

Lựa chọn **New Game** là thao tác hủy tiến trình **có chủ đích** và cho phép ghi mới. Một sản phẩm thực cần trình bày tùy chọn **Retry Load / Restore Backup / Create New Slot / Contact Support** thay vì chỉ hai trạng thái “Load thành công hoặc mất hết dữ liệu”.

**Giới hạn đã công khai của demo:** `File.WriteAllText` ghi trực tiếp vào file, chưa có backup/atomic replace. Không sử dụng nguyên xi cho save quý giá mà chưa bổ sung **ghi vào file tạm, thay thế an toàn trên nền tảng hỗ trợ và khôi phục bản sao dự phòng**.

## 11. Thời điểm lưu: durability, performance và lỗi mất điện

### 11.1. Không ghi mỗi frame

| Sự kiện | Cần lưu loại gì? | Lý do |
| --- | --- | --- |
| Đổi âm lượng/phụ đề và xác nhận | Settings | Tần suất thấp, phù hợp lưu ngay hoặc khi thoát menu. |
| Hoàn thành quest, mở khóa level | Progress | Milestone đã xác nhận; nên được ghi sớm. |
| Tới checkpoint | Progress, có thể Resume Snapshot | Tránh mất quá nhiều thời gian chơi nếu app tắt đột ngột. |
| Mỗi bước chân/physics frame | **Không lưu** session mặc định | Dữ liệu thay đổi liên tục, I/O/GC lớn, dễ tạo frame hitch. |
| Pause gameplay | Không mặc định đồng nghĩa save | Cần phân biệt **Pause trong game** với **OS background**. |
| App chuyển xuống nền | Có thể flush Progress dirty | Chỉ là cơ hội **best effort**, không được xem là cam kết hoàn tất. |
| App quit | Có thể flush Progress dirty | Mobile/OS kill có thể **không gọi** callback theo kỳ vọng. |
| Death/retry | Theo luật checkpoint | Không ghi đè thành tựu hợp lệ bằng session thất bại. |

Trong Unity, `OnApplicationPause(true)` có thể được gọi khi ứng dụng bị pause/background; nhưng **không bảo đảm OS cho đủ thời gian ghi, đặc biệt nếu tiến trình bị kill**. Vì vậy, milestone quan trọng nên được save **khi nó xảy ra**, không chờ duy nhất `OnApplicationQuit`.

### 11.2. Chiến lược ghi bền cho bản phát hành

```mermaid
flowchart TD
    A["Gameplay xác nhận milestone"]
    B["Tạo snapshot DTO + version"]
    C["Validate dữ liệu / size limit"]
    D["Serialize và ghi file tạm"]
    E["Đảm bảo dữ liệu tạm hợp lệ"]
    F["Replace/rename an toàn<br/>+ backup theo platform"]
    G["Chỉ báo save thành công<br/>khi write/commit thành công"]
    H["Lúc load: validate primary<br/>nếu lỗi thử backup"]
    A --> B --> C --> D --> E --> F --> G
    F --> H
```

Các nguyên tắc cần có:

- **Snapshot có cấu trúc:** chụp DTO đã xác nhận trước khi ghi; không đọc ngẫu nhiên nhiều MonoBehaviour sau khi Scene đang unload.
- **Temporary file + backup:** ghi vào file khác, kiểm dữ liệu rồi thay thế; bảo đảm chiến lược replace/rename phù hợp filesystem/OS. **Không coi `File.Move` hay `File.Replace` luôn atomic trên mọi nền tảng Unity**.
- **Chống ghi chồng:** hai save request đến gần nhau phải có hàng đợi hoặc cơ chế khóa để snapshot cũ không ghi đè snapshot mới.
- **Error handling:** full disk, permission, dữ liệu lỗi, app suspend và thiếu đường dẫn phải được phát hiện; không báo “Saved” nếu write fail.
- **Tiết kiệm main thread:** với save lớn, serialization/I/O có thể gây hitch; cần thiết kế async/worker với snapshot bất biến và kiểm hỗ trợ từng platform. Tránh chạm UnityEngine.Object từ background thread.
- **Lưu backup có giới hạn:** ví dụ primary + một/tập backup gần nhất; backup cũng có thể hỏng, cần kiểm version/checksum khi phù hợp.

### 11.3. Autosave khác transaction của gameplay

Việc **trừ vàng rồi cấp vật phẩm** phải nhất quán. Nếu cập nhật hai field rời rạc và ghi giữa chừng, game có thể mất vàng nhưng không nhận vật phẩm sau crash. Một cách tiếp cận:

1. Xác nhận giao dịch hợp lệ trong gameplay.
2. Áp dụng thay đổi vào **một trạng thái Progress nhất quán**.
3. Tạo **một snapshot** sau khi giao dịch thành công.
4. Save snapshot như một đơn vị; nếu save thất bại, biết trạng thái trong RAM còn dirty và cần retry.

Đối với giao dịch tiền thật, economy online hoặc tài sản có giá trị, cần **server authoritative transaction**, không xem file JSON client là bằng chứng giao dịch.

## 12. Version, nâng cấp dữ liệu và tương thích qua bản cập nhật

### 12.1. Vì sao cần schemaVersion?

Phiên bản đầu có `checkpointId = "village_gate"`; phiên bản sau đổi tên Scene, tách Quest hoặc thêm hệ tiền tệ. File cũ vẫn có thể tồn tại trên máy người chơi hàng tháng.

| Tình huống | Hành động đúng |
| --- | --- |
| **Version giống code** | Deserialize, validate, dùng. |
| **Version cũ hơn** | Chạy migration theo từng bước được hỗ trợ; giữ backup trước khi ghi lại. |
| **Version mới hơn (downgrade game)** | Không ghi đè bằng format cũ; thông báo không tương thích hoặc mở ở chế độ an toàn. |
| **Thiếu field mới** | Đặt default **trong migration/validation**, không tin constructor đã được chạy bởi FromJson. |
| **ID nội dung đã đổi** | Ánh xạ ID cũ → ID mới; nếu thiếu content, dùng fallback có chủ đích. |
| **Save bị cắt giữa chừng** | Thử backup; nếu cả hai lỗi, giữ file để hỗ trợ, không âm thầm reset. |

Ví dụ mapping dữ liệu:

```text
schema 1:
  checkpointId = "gate_01"

schema 2:
  checkpointId = "village_gate"

Migration map:
  "gate_01" --> "village_gate"
```

**Không chỉ tăng `schemaVersion` và hy vọng file tự nâng cấp.** Migration phải chuyển ý nghĩa dữ liệu. Cần test load file **cũ thực tế**, không chỉ test save được tạo trong bản game mới.

### 12.2. Stable ID và content-driven data

- Lưu `"quest_find_key"`, không lưu tham chiếu runtime của Quest Component.
- Lưu `"skin_silver"`, không lưu trực tiếp Renderer Material instance.
- Lưu `"level_02"`, không lưu build index nếu build index có thể đổi.
- Với save có inventory instance, dùng ID riêng cho item instance và ID định nghĩa asset (nếu game cần phân biệt hai thanh kiếm giống nhau).
- Không lưu tên hiển thị đã dịch làm ID; localization có thể đổi mà dữ liệu phải vẫn nhận ra content cũ.

## 13. Multi-slot, cloud save và bảo mật

### 13.1. Nhiều slot

Một profile có thể có:

```text
persistentDataPath/
├── settings.global (hoặc PlayerPrefs keys)
└── profiles/
    ├── slot_01/
    │   ├── progress.json
    │   └── resume.json (nếu game hỗ trợ)
    └── slot_02/
        ├── progress.json
        └── resume.json
```

Đây là **sơ đồ kiến trúc**, không phải cấu trúc mà Unity tự tạo. Demo chỉ dùng một file `save_lab_progress_v1.json` ở thư mục gốc. Nếu cho người dùng đặt tên slot, **không đưa trực tiếp chuỗi không tin cậy vào Path.Combine**; hãy tạo/validate slot ID cố định để tránh path traversal hoặc ghi ngoài thư mục dự kiến.

### 13.2. Cloud: không chỉ copy file gần nhất

Khi cùng một tài khoản có hai thiết bị đang chơi offline:

- Nếu **slot A** ở PC đã hoàn thành màn 4, còn mobile mở màn 3 và đồng bộ sau, “last upload wins” có thể **xóa tiến trình mới hơn**.
- Unlocks/quests có thể hợp nhất dạng tập hợp nếu sản phẩm cho phép, nhưng **số vàng, checkpoint, giao dịch** không thể tùy tiện lấy max/sum.
- Cần metadata như `revision`, timestamp từ nguồn đáng tin, device/session ID và **conflict policy**. Đồng hồ local không phải nguồn tin tuyệt đối.
- Settings như graphics quality/resolution nên được tách khỏi thông tin đồng bộ xuyên thiết bị nếu chúng phụ thuộc phần cứng.

**Không tự thiết kế thuật toán merge chỉ bằng “file nào mới hơn”.** Quy tắc phải dựa vào **bất biến gameplay**: vật phẩm không được nhân đôi, giao dịch không được hoàn tác nhầm, checkpoint không được nhảy tới level chưa mở.

### 13.3. Local save không chống gian lận

`PlayerPrefs` và JSON file local có thể đọc hoặc chỉnh sửa. Mã hóa/obfuscation có thể làm khó sửa, nhưng **không biến client thành nguồn tin đáng tin cậy**. Với xếp hạng hoặc economy multiplayer, server phải xác nhận những trường có tác động tới người khác. Đối với game single-player offline, ưu tiên **khả năng khôi phục và trải nghiệm người chơi**, không biến mọi file save thành cơ chế chống hack phức tạp.

## 14. Kiểm thử theo từng vòng đời dữ liệu

### 14.1. Kịch bản thực hành với demo

1. Tạo Scene, gắn hai script ở mục 9–10, nhấn Play.
2. **Toggle volume** → **Pick up 7 coins** → dừng Play Mode rồi Play lại. Kỳ vọng: volume giữ; vàng tạm về 0; bankedCoins chưa đổi.
3. **Pick up 7 coins** → **Reach checkpoint** → dừng/chạy lại. Kỳ vọng: bankedCoins tăng 7, checkpoint `village_gate`.
4. **Unlock level 2** → restart Play. Kỳ vọng: `level_02` vẫn nằm trong unlockedLevelIds; bấm thêm lần nữa không nhân đôi.
5. **Start Fresh Run** sau khi đã bank vàng. Kỳ vọng: session HP/vàng tạm reset, bankedCoins và level unlock vẫn giữ.
6. **Reset Settings**. Kỳ vọng: music/subtitles về mặc định, **progress không đổi**.
7. **New Game** (chỉ demo, thao tác hủy dữ liệu). Kỳ vọng: progress mặc định, settings vẫn giữ giá trị vừa thiết lập nếu chưa reset.
8. Kiểm file `save_lab_progress_v1.json` trong `Application.persistentDataPath`, xác nhận **không có** trường `currentHp` hay `unbankedCoins`.
9. Để kiểm xử lý file hỏng, chỉ thao tác trên **dữ liệu demo đã backup riêng**, thay `schemaVersion` thành 99 hoặc làm JSON không hợp lệ, chạy lại. Kỳ vọng: Console báo lỗi và `saveBlocked = true`; code **không tự ghi đè**.

**Không dùng file tiến trình thật để thử corruption.** Với Play Mode trong Editor, `PlayerPrefs` và `persistentDataPath` có thể **tồn tại qua các lần Play**; nếu muốn bắt đầu test sạch, hãy dùng key/file demo riêng và xóa đúng dữ liệu test, không gọi `DeleteAll` trên ứng dụng đang sử dụng thật.

### 14.2. Ma trận acceptance

| Ca | Settings | Progress | Session | Kỳ vọng quan trọng |
| --- | --- | --- | --- | --- |
| App restart bình thường | Giữ. | Giữ dữ liệu đã save. | Reset hoặc resume theo thiết kế. | Không nhân đôi thưởng. |
| Retry khi chết | Giữ. | Giữ checkpoint/unlock đã commit. | Khởi tạo lại. | Không mang theo combo cũ. |
| Reset Settings | Về mặc định. | **Không đổi**. | Tùy thiết kế. | Không xóa save slot. |
| New Game slot A | Giữ setting chung. | Reset **chỉ slot A**. | Reset. | Slot B không ảnh hưởng. |
| File version cao hơn code | Giữ. | **Không tự ghi đè**. | Không tự resume. | Có thông báo/fallback. |
| Save file bị cắt/hỏng | Giữ. | Thử backup hoặc chặn overwrite. | Không đoán trạng thái. | Giữ bằng chứng để phục hồi. |
| App sang background | Giữ. | Flush dirty best effort. | Thường giữ trong RAM nếu app chưa bị kill. | Không chỉ dựa vào OnQuit. |
| Chuyển Scene | Giữ. | Giữ state đã xác nhận. | Giữ phần được coordinator sở hữu. | Không để Scene cũ ghi save muộn. |
| Đổi thiết bị / cloud conflict | Theo phạm vi. | Có chính sách merge/conflict. | Theo tính năng. | Không nhân đôi currency. |
| Lưu thất bại do hết dung lượng | Giữ RAM. | Đánh dấu dirty/chưa commit. | Tiếp tục theo thiết kế. | Không báo Save Success sai. |

### 14.3. Test đơn vị dữ liệu, không chỉ nhấn nút

Một bộ test tốt nên có các tình huống:

- Serialize → Deserialize → các trường Progress quan trọng giữ đúng giá trị.
- Mất field do save cũ → migration/default có chủ đích, không null-reference.
- List ID có phần tử trùng hoặc ID không còn tồn tại → normalize/fallback nhất quán.
- New Game không gọi DeleteAll hoặc chạm file của slot khác.
- Reset Settings không xóa unlockedLevelIds.
- Session mới tạo HP/buff/combos đúng mặc định; checkpoint được đọc đúng ID.
- Hai save request đến liên tiếp không ghi snapshot cũ sau snapshot mới.
- Khi load thất bại, **không tự SaveProgress mặc định đè lên file hỏng**.

Nếu muốn tự động hóa bằng Unity Test Framework, nên đưa logic DTO/validation vào lớp không phụ thuộc Scene rồi kiểm bằng **Edit Mode tests**; phần Scene/UI/khởi động lại app cần **Play Mode/build tests** tương ứng. **Test gọi method trong RAM không đủ chứng minh file lưu được sau OS kill**.

## 15. Troubleshooting theo nhóm dữ liệu

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Mất âm lượng sau khi mở lại. | Không gọi SetFloat/Save đúng lúc hoặc key name thay đổi. | Log key/value và PlayerPrefs theo platform. |
| New Game xóa cả cài đặt người chơi. | Gọi `PlayerPrefs.DeleteAll()` hoặc reset nhầm Settings Service. | Tách owner và namespace; chỉ reset slot. |
| Qua checkpoint nhưng lần sau lại ở màn trước. | Chưa commit dirty Progress, file save failed hoặc checkpoint ID sai. | Xem return/error, nội dung DTO và ID mapping. |
| Nhặt vàng rồi thoát, vàng bị mất. | Vàng chỉ nằm trong Session theo luật. | Xác nhận sản phẩm hứa “save ngay khi nhặt” hay “bank tại checkpoint”. |
| Mở lại game thấy HP đầy. | Session được tạo mới từ checkpoint. | Đây có thể là **đúng thiết kế**, không phải lỗi lưu. |
| Save file có trường UI/Pause/Animator không mong muốn. | Serialize toàn bộ runtime state thay vì DTO. | Kiểm nguồn `ToJson`, chuyển sang Save DTO. |
| Quest hoàn thành hai lần. | Event hoàn thành được replay khi load; thiếu guard stable ID. | Dùng tập ID đã hoàn thành và phân biệt restore với reward grant. |
| `JsonUtility` làm mất dữ liệu Dictionary. | Unity serializer không hỗ trợ trực tiếp dictionary. | Dùng List DTO hoặc serializer khác có hợp đồng rõ. |
| Field mới luôn bằng 0 sau khi load file cũ. | `FromJson` không chạy field initializer như kỳ vọng. | Migration/validate sau load và default explicit. |
| Save hỏng sau khi app bị tắt đột ngột. | Ghi đè trực tiếp, thiếu temp/backup/commit an toàn. | Thiết kế atomic-ish write theo nền tảng và restore backup. |
| Nút “Saved” hiện dù save thất bại. | UI không kiểm kết quả ghi/flush. | Thể hiện trạng thái dirty/error, thử đầy ổ đĩa/permission. |
| Load từ cloud bị mất unlock mới. | Conflict policy “newest wins” không phù hợp. | Kiểm revision, merge rules và authoritative source. |
| Progress không giữ khi đổi platform. | Dữ liệu chỉ ở persistentDataPath local. | Cần cloud/account sync có chủ đích. |
| Khởi động lại sau build mới bị lỗi slot. | Đổi tên field/content ID không migration. | Test file save từ bản cũ, schema version và alias map. |
| Save chậm gây giật frame. | Serialize/I/O đồng bộ quá thường xuyên hoặc dữ liệu quá lớn. | Đo profiler, giảm tần suất, snapshot/async có kiểm soát. |

**Thứ tự debug:** **xác nhận loại dữ liệu → owner/scope → nơi thay đổi source of truth → điều kiện commit → định dạng/path → kết quả ghi → kiểm tra load/migration → áp dụng lại vào gameplay**. Một giá trị không xuất hiện sau load có thể do Save Service bỏ sót, nhưng cũng có thể do **Scene Start() khởi tạo mặc định và ghi đè dữ liệu vừa nạp**.

## 16. Bài tập tự kiểm tra

Hãy phân loại và trả lời trước khi xem phần tự đối chiếu. Mỗi tình huống độc lập, không cộng dồn dữ kiện giữa các bài.

### Bài 1 — Bốn nhóm

Xếp các trường sau vào **Settings, Progress, Session, Derived**: `subtitlesEnabled`, `unlockedLevelIds`, `currentHp`, `experienceBarFill`, `completedQuestIds`, `aimSensitivity`, `currentCombo`, `UI.focusedButton`.

### Bài 2 — New Game

Người chơi có volume 0,2; đã mở level 5; đang còn 12 HP. Họ chọn **New Game tại slot A**, trong khi slot B của người khác vẫn có tiến trình. Cần reset/giữ những gì?

### Bài 3 — Retry và checkpoint

Trong một lượt chơi, người chơi nhặt 18 coin chưa bank và bị chết trước checkpoint. Nếu luật game chỉ xác nhận coin tại checkpoint, sau Retry có bao nhiêu coin được cộng vào ngân hàng? Dữ liệu nào nên reset?

### Bài 4 — Source of truth

Save file đã có `unlockedLevelIds=["level_01","level_02"]`, nhưng UI lưu thêm bool `level02ButtonUnlocked=false`. Đây là vấn đề gì? Nên sửa thế nào?

### Bài 5 — Unity serialization

Vì sao `JsonUtility.ToJson` không nên nhận trực tiếp MonoBehaviour chứa GameObject references để làm save qua nhiều phiên? Nếu cần lưu quest và vật phẩm, nên dùng dữ liệu gì?

### Bài 6 — Schema

Version 1 dùng checkpoint `"gate_01"`. Version 2 đổi thành `"village_gate"`. Người chơi nâng game rồi load file cũ. Trình tự xử lý cần những bước nào?

### Bài 7 — Suspend

Một game mobile chỉ gọi save trong `OnApplicationQuit`. Người chơi đạt checkpoint, sau đó vuốt tắt app và mất tiến trình. Vì sao? Cần thay đổi sự kiện save nào?

### Bài 8 — Resume session

Một game quảng cáo “Continue exactly where you left off”, nhưng chỉ lưu level đã mở và checkpoint. Lời hứa này có đúng không? Cần lưu thêm loại dữ liệu nào và xử lý tham chiếu thế giới ra sao?

### Bài 9 — Hai thiết bị

PC mở level 4 rồi offline; mobile chỉ mở level 3 nhưng upload sau. Vì sao không nên luôn dùng file được upload mới nhất? Một quy tắc nào có thể merge unlocks nhưng vẫn không làm nhân đôi coin?

### Bài 10 — Save corrupted

File JSON có `schemaVersion = 99`, trong khi code chỉ hiểu version 1. Có nên đọc thất bại rồi ghi đè bằng file progress mặc định không? Vì sao?

### Tự đối chiếu

1. **Bài 1:** Settings: subtitlesEnabled, aimSensitivity. Progress: unlockedLevelIds, completedQuestIds. Session: currentHp, currentCombo, UI.focusedButton (UI runtime). Derived: experienceBarFill.
2. **Bài 2:** Volume 0,2 thường giữ vì Settings global; tiến trình slot A trở về mặc định; Session HP khởi tạo lại theo luật; slot B không đổi.
3. **Bài 3:** **0 coin** được bank từ lần nhặt chưa xác nhận. Reset unbankedCoins và trạng thái run; giữ bankedCoins/quest đã commit trước đó.
4. **Bài 4:** Có hai nguồn sự thật mâu thuẫn. UI cần suy ra trạng thái Button từ ProgressService/unlockedLevelIds, không lưu bool riêng.
5. **Bài 5:** Unity object/InstanceID là tham chiếu runtime không bền qua lần chạy; dùng DTO có **stable content ID**, số lượng, trạng thái được xác nhận và schema version.
6. **Bài 6:** Backup file, đọc version, chạy migration `"gate_01" → "village_gate"`, validate content ID, ghi lại định dạng mới an toàn và thử load file cũ thực.
7. **Bài 7:** Quit callback không được bảo đảm khi mobile bị OS kill; save ở **milestone/checkpoint**, dùng OnApplicationPause như best effort, có backup.
8. **Bài 8:** Chưa đủ. Cần **Resume Snapshot** riêng cho trạng thái được hứa, stable IDs cho entities và trình tự restore Physics/AI/Scene phù hợp; hoặc đổi lời hứa thành “Continue from last checkpoint”.
9. **Bài 9:** Last upload có thể ít tiến trình hơn. Có thể merge tập unlock IDs theo union nếu luật cho phép; coin/transaction phải có revision/authority và quy tắc chống double spend/duplication.
10. **Bài 10:** Không. Có thể là save từ bản game mới hơn hoặc dữ liệu cần phục hồi; phải tránh ghi đè, thông báo và thử backup/migration theo chính sách.

## 17. Checklist và tài liệu tham khảo

- [ ] Mọi trường dữ liệu được phân vào **Settings / Progress / Session / Derived** theo **hành vi**, không chỉ theo kiểu C#.
- [ ] Mỗi nhóm có owner/scope rõ: thiết bị, tài khoản, profile/slot, run, Scene.
- [ ] Đã định nghĩa **Quit/Restart, Retry, Checkpoint, New Game, Reset Settings, Continue** làm gì với từng nhóm.
- [ ] Dữ liệu được lưu là **source of truth**, không lưu dư bản sao UI/cache có thể tính lại.
- [ ] Quest/unlock/inventory có **stable ID**, không lưu Unity InstanceID/runtime GameObject refs làm khóa chính.
- [ ] Settings validate giá trị và được áp dụng lại vào Audio/Graphics/Input/Localization sau load.
- [ ] PlayerPrefs chỉ dùng cho key đơn giản, **không lưu bí mật** và không gọi DeleteAll khi reset riêng Settings.
- [ ] Progress DTO có **schemaVersion**, danh sách/field theo hợp đồng serializer, validation và kế hoạch migration.
- [ ] Session chỉ được snapshot khi game **thực sự hỗ trợ Resume**, không âm thầm lưu mọi MonoBehaviour.
- [ ] Milestone quan trọng được commit trước khi người chơi có thể mất app; không dựa duy nhất vào OnApplicationQuit.
- [ ] Save file production có temp/backup/recovery và xử lý lỗi I/O; không báo Saved nếu write fail.
- [ ] Ghi đồng thời từ nhiều save requests được kiểm soát để không save đè snapshot cũ.
- [ ] New Game chỉ xóa slot xác nhận, Reset Settings không làm mất Progress; có UI xác nhận hành động hủy dữ liệu.
- [ ] Content IDs và save versions từ các bản phát hành trước đã được kiểm thử migration.
- [ ] Cloud save có conflict policy và server authoritative khi cần; không tin dữ liệu client cho giao dịch cạnh tranh.
- [ ] Có test reopen, corrupt file, app background/kill, nhiều slot, nhiều thiết bị và build trên target.

### Tài liệu Unity chính thức

- [Unity Scripting API — PlayerPrefs](https://docs.unity3d.com/ScriptReference/PlayerPrefs.html): kiểu dữ liệu hỗ trợ và lưu local không mã hóa.
- [Unity Scripting API — Application.persistentDataPath](https://docs.unity3d.com/ScriptReference/Application-persistentDataPath.html): thư mục dữ liệu lưu bền theo nền tảng.
- [Unity Scripting API — JsonUtility.ToJson](https://docs.unity3d.com/ScriptReference/JsonUtility.ToJson.html): serialize public fields và giới hạn Unity serialization.
- [Unity Scripting API — JsonUtility.FromJson](https://docs.unity3d.com/ScriptReference/JsonUtility.FromJson.html): giải mã DTO và ý nghĩa của trường thiếu.
- [Unity Scripting API — MonoBehaviour.OnApplicationPause](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnApplicationPause.html): callback ứng dụng vào nền/tiếp tục.
- [Unity Manual — Script serialization](https://docs.unity3d.com/Manual/script-Serialization.html): quy tắc kiểu/trường có thể serialize.

**Ghi nhớ:** **Settings** lưu cách người chơi muốn trải nghiệm trò chơi; **Progress** lưu thành tựu và checkpoint đã được xác nhận; **Session** chứa những gì đang diễn ra trong một lượt chơi; **Derived** được tính lại và không cần là nguồn lưu độc lập. Việc phân loại đúng giúp thiết kế chính xác **Continue/Retry/New Game**, giảm file save khó bảo trì và ngăn UI/Scene vô tình ghi đè tiến trình.

Trong GAME_UNITY, hãy bắt đầu bằng **lời hứa gameplay về dữ liệu nào phải sống sót**, rồi mới chọn `PlayerPrefs`, JSON, database hoặc cloud. Khi tách chủ sở hữu, commit tại milestone, kiểm schema và thử mất dữ liệu trên thiết bị đích, trò chơi sẽ giữ đúng tiến trình quan trọng mà không cố ghi lại mọi trạng thái nhất thời của thế giới.
