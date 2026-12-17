# Tách chuỗi hiển thị khỏi mã và dữ liệu gameplay

## Mục tiêu học tập

Trong game Unity, một quest có trạng thái `Completed`. Nếu logic trao thưởng kiểm `statusText.text == "Đã hoàn thành"`, chỉ cần đổi giao diện sang tiếng Anh là điều kiện có thể sai. Nếu inventory dùng tên “Bình máu nhỏ” làm định danh, việc dịch sang “Small Health Potion” có thể làm hỏng save hoặc tra cứu item. Những lỗi này xuất hiện vì code đã dùng **chuỗi hiển thị** làm **dữ liệu gameplay**.

Bài thuộc chương **Bản địa hóa và tiếp cận** của module **GAME_UNITY**: phát triển trò chơi bằng Unity, tổ chức scene, GameObject/prefab, viết hành vi C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **giữ luật game độc lập ngôn ngữ**, dùng String Tables/LocalizedString cho phần trình bày, và kiểm được cả đổi Locale trong lúc chơi.

Sau bài học, bạn có thể:

1. Phân biệt **gameplay state, stable ID, localization key, Locale, bản dịch và câu đã format**.
2. Tránh so sánh bằng text, hardcode câu trong `Update()` hoặc lưu display name vào save/network.
3. Tổ chức **String Table Collection** và key có ngữ cảnh trong gói Unity Localization.
4. Dùng `LocalizedString.StringChanged` để cập nhật TextMeshPro mà không polling mỗi frame.
5. Đưa số liệu gameplay vào **Smart Strings** theo ngữ pháp của từng Locale.
6. Xây màn chọn Locale và lưu lựa chọn không ảnh hưởng quest/inventory.
7. Xử lý fallback, tải bảng bất đồng bộ, font/glyph, UI dài và vòng đời pooling.
8. Kiểm thử pseudo-localization, save/load, UI Toolkit/uGUI và Player trên thiết bị thật.

> **Nguyên tắc:** đường dữ liệu một chiều là **gameplay state → presentation key → translated string → UI**. Không lấy câu đã dịch quay ngược lại làm điều kiện gameplay.

---

## 1. Ba lớp dữ liệu cần tách

~~~mermaid
flowchart LR
  A["Gameplay / Domain<br/>QuestStage.Completed<br/>ItemId=potion_small<br/>Ammo=12"] --> B["Presentation mapping<br/>QuestUI/quest.stage.completed<br/>Items/item.potion_small.name"]
  B --> C["Localization String Tables<br/>vi, en, ..."]
  C --> D["Format/Render<br/>TMP text, subtitle, labels"]
  E["Locale selection"] --> C
  A --> F["Save/Network<br/>Stable ID, enum, int"]
~~~

| Lớp | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| **Gameplay/domain** | `QuestStage.Completed`, `ammo=12`, `itemId="potion_small"`. | Quyết định luật, vật phẩm, mạng và tiến trình. |
| **Presentation mapping** | `quest.stage.completed`, `item.potion_small.name`. | Chọn nội dung cần diễn đạt cho một trạng thái. |
| **Localization resource** | vi: “Đã hoàn thành”; en: “Completed”. | Cung cấp ngôn từ theo Locale. |
| **Formatting** | `"Đạn: {count}"`, `"Ammo: {count}"`. | Thay placeholders, số, plural và ký hiệu. |
| **UI** | `TMP_Text.text`, subtitle, tooltip, âm thanh. | Hiển thị và tương tác; không quyết định gameplay. |

Một Locale như `vi`, `en` hoặc `en-GB` là lựa chọn ngôn ngữ/vùng. Nó có thể ảnh hưởng ngày giờ, dấu thập phân, số ít/số nhiều và asset đi kèm, nhưng **không thay đổi số lượng đạn hoặc quyền nhận thưởng**.

### Một domain state, nhiều văn bản

| Domain state | Key ở bảng `QuestUI` | vi | en |
| --- | --- | --- | --- |
| `QuestStage.Locked` | `quest.stage.locked` | Chưa mở khóa | Locked |
| `QuestStage.Available` | `quest.stage.available` | Có thể nhận | Available |
| `QuestStage.InProgress` | `quest.stage.in_progress` | Đang thực hiện | In progress |
| `QuestStage.Completed` | `quest.stage.completed` | Đã hoàn thành | Completed |
| `QuestStage.Claimed` | `quest.stage.claimed` | Đã nhận thưởng | Reward claimed |

Đổi vi→en làm nhãn thay đổi nhưng `QuestStage.Completed` vẫn giữ nguyên. Nếu lúc đổi Locale game tự phát thêm thưởng, đó là lỗi kiến trúc domain/presentation.

## 2. Bốn anti-pattern thường gặp

### Sai A — So điều kiện bằng câu đã dịch

~~~csharp
// KHÔNG dùng: nội dung UI không đáng làm luật.
if (questLabel.text == "Đã hoàn thành")
{
    GiveQuestReward();
}
~~~

Đúng hướng:

~~~csharp
// So trạng thái gameplay có kiểu rõ ràng.
if (questStage == QuestStage.Completed)
{
    GiveQuestReward();
}
~~~

Kể cả khi chỉ có một ngôn ngữ, text có thể thêm rich-text tags, khoảng trắng hoặc sửa câu theo nhu cầu UX. Những chỉnh sửa đó không được ảnh hưởng gameplay.

### Sai B — Lưu display name vào save

~~~text
KHÔNG NÊN:
  inventoryItem = "Bình máu nhỏ"

NÊN:
  itemId = "potion_small"
  count = 3

UI theo Locale:
  vi → "Bình máu nhỏ" × 3
  en → "Small Health Potion" × 3
~~~

### Sai C — Ghép câu theo một ngữ pháp

~~~csharp
// Không kiểm soát được vị trí từ và số nhiều.
string toast = "Đã nhặt " + count + " " + itemName;
~~~

Thay bằng một **full-sentence key** như `pickup.items`, có placeholders `count` và `itemName`. Người dịch được phép thay trật tự câu, cách viết số và plural rules.

### Sai D — Tạo chuỗi mới mỗi frame

~~~csharp
private void Update()
{
    ammoLabel.text = $"Đạn: {ammoCount}";
}
~~~

Khi số đạn không đổi, cách này vẫn format và gán text liên tục, có thể tạo cấp phát/chi phí UI. Tốt hơn: model phát event khi số đạn đổi; presenter nhận số và cập nhật Smart String. Locale đổi cũng là một sự kiện để refresh.

## 3. Stable ID không phải localization key

| Loại | Ví dụ | Quy tắc |
| --- | --- | --- |
| **Item ID** | `potion_small` | Bền qua dịch, save/load, network. |
| **Quest ID** | `quest_village_rescue` | Bền qua dịch; nếu đổi ID cần migration. |
| **Error code** | `inventory_full` | Logic/backend trả mã, view đổi mã thành text. |
| **Localization key** | `item.potion_small.name` | Định danh nội dung để dịch; quản lý qua bảng. |
| **Translated string** | “Small Health Potion” | Nội dung có thể được editor/translator sửa. |
| **SharedTableData entry ID** | ID nội bộ của collection | Giữ liên kết các Locale; không tự coi là gameplay save ID. |

Một quy ước đơn giản cho key:

- `ui.pause.resume` — nút Resume trong Pause Menu.
- `item.potion_small.name` — tên item.
- `item.potion_small.description` — mô tả item.
- `quest.stage.completed` — nhãn trạng thái quest.
- `error.inventory_full` — lỗi inventory đã đầy.
- `hud.ammo.count` — HUD có biến số đạn.

**Không tạo key bằng văn bản tiếng Anh nguồn**, chẳng hạn `key="Completed"`: khi bản nguồn đổi, khóa sẽ mất ổn định. Cũng không nhất thiết gộp hai câu cùng chữ “Open” vào cùng key: trong các ngôn ngữ khác, “mở rương” và “cửa đang mở” có thể có giống/động từ khác nhau.

### Nhóm key theo ngữ cảnh

| String Table Collection | Chứa |
| --- | --- |
| `UICommon` | Menu, Pause, Settings, Loading. |
| `QuestUI` | Trạng thái, tên, mô tả quest. |
| `Items` | Tên, mô tả, popup sử dụng item. |
| `HUD` | Ammo, HP, Score, control hints. |
| `Errors` | Mã lỗi được chuyển thành thông điệp người chơi. |

**Translator context** cần ghi nơi câu xuất hiện, người nói, người nghe, giới hạn layout, ý nghĩa placeholders và giọng điệu. Một key “Open” không đủ ngữ cảnh để dịch chính xác mọi nơi.

## 4. Tạo String Tables trong Unity Localization

Các ví dụ dưới đây hướng đến **Unity 6** và **Localization package 1.5.x**. Tên menu/nút có thể thay đổi theo Editor/package; kiểm đúng phiên bản đã cài trước khi dùng code.

### Quy trình thiết lập

1. Mở **Window > Package Manager**, cài `com.unity.localization` tương thích với Unity Editor và các dependencies như Addressables.
2. Tạo **Localization Settings** bằng công cụ Unity Localization.
3. Tạo các **Locale** dự kiến: `Vietnamese (vi)`, `English (en)`. Có thể thêm **Pseudo Locale** cho QA.
4. Tạo **String Table Collection** `QuestUI`; thêm các key ở mục 1.
5. Điền các bản dịch của từng key vào bảng vi/en tương ứng.
6. Tạo `Items` và `HUD`; đánh dấu **Smart** cho những entry chứa placeholders.
7. Đưa phần hiển thị vào TextMeshPro/uGUI bằng `Localize String Event` hoặc `LocalizedString` trong presenter.
8. Cấu hình **fallback** cho ngôn ngữ/entry chưa có bản dịch. Đừng phát hành với raw key lộ ra UI nếu không có policy.
9. Kiểm cả **Editor và Player build**; Locale được chọn phải cập nhật UI đang hiển thị mà không đổi dữ liệu quest/item.

Các bảng trong một collection chia sẻ **SharedTableData** lưu khóa và entry IDs. Không sao chép/tự chỉnh ID thủ công để tạo “bảng tiếng Anh khác”, vì có thể làm mất liên kết entry khi import/export.

Nguồn: [String Tables — Localization 1.5](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/StringTables.html).

### String Table khác Asset Table

- **String Table:** các chuỗi UI, quest, item, hints, subtitle, error.
- **Asset Table:** sprite chứa chữ, font, AudioClip/voice-over hoặc asset phiên bản theo Locale.
- **Localization Settings:** danh sách Locale, cách chọn Locale, fallback và cơ chế load.
- **Addressables:** quản lý tải/giữ các bảng và assets theo cấu hình; việc tải mới có thể **bất đồng bộ**, không bảo đảm kết quả cùng frame.

Nếu thay audio voice-over sang tiếng Nhật, **đừng tạo một switch-case trong AI combat**. Gameplay phát sự kiện `dialogue.line.023`, presentation chọn localized clip/text theo Locale.

## 5. C# ví dụ 1: QuestProgress chỉ biết luật nhiệm vụ

Tạo `QuestProgress.cs`. Đây là **model C# thuần**, không phụ thuộc UI hoặc Localization.

~~~csharp
using System;

public enum QuestStage
{
    Locked = 0,
    Available = 1,
    InProgress = 2,
    Completed = 3,
    Claimed = 4
}

public sealed class QuestProgress
{
    public string QuestId { get; }
    public QuestStage Stage { get; private set; }

    public event Action<QuestStage> StageChanged;

    public QuestProgress(string questId)
    {
        if (string.IsNullOrWhiteSpace(questId))
            throw new ArgumentException(
                "Stable quest ID is required.", nameof(questId));

        QuestId = questId;
        Stage = QuestStage.Locked;
    }

    // Luật tuyến tính minh họa, không đại diện
    // hệ quest nhiều nhánh trong production.
    public bool TryAdvance(QuestStage next)
    {
        if (Stage == QuestStage.Claimed ||
            (int)next != (int)Stage + 1)
            return false;

        Stage = next;
        StageChanged?.Invoke(next);
        return true;
    }
}
~~~

**Save minh họa:**

~~~json
{
  "schemaVersion": 1,
  "questId": "quest_village_rescue",
  "stage": 3
}
~~~

Ở schema này `stage=3` nghĩa là **Completed**, không phải chữ “Đã hoàn thành”. Nếu nhóm sau này thêm trạng thái mới, cần migration/explicit numeric values hoặc một stable status code, không coi ordinal enum tự động bất biến qua mọi phiên bản save.

**Điểm kiến trúc:** cả `TryAdvance`, event `StageChanged`, quyền thưởng và save đều không đọc Locale. Đổi bảng dịch không thể làm quest tự tiến triển. Trong multiplayer, server đồng bộ **QuestId/QuestStage** theo authority, không đồng bộ câu chữ làm bằng chứng.

## 6. C# ví dụ 2: QuestStagePresenter hiển thị trạng thái

Tạo `QuestStagePresenter.cs` trên GameObject có `TMP_Text`. Logic quest/controller gọi `SetStage` khi trạng thái đổi.

~~~csharp
using TMPro;
using UnityEngine;
using UnityEngine.Localization;

[DisallowMultipleComponent]
public sealed class QuestStagePresenter : MonoBehaviour
{
    [SerializeField] private TMP_Text statusLabel;

    private readonly LocalizedString statusText =
        new LocalizedString("QuestUI", "quest.stage.locked");

    private QuestStage current = QuestStage.Locked;

    private void OnEnable()
    {
        // Tự nhận callback khi bảng sẵn sàng,
        // khi Locale/entry thay đổi.
        statusText.StringChanged += ApplyText;
        SetStage(current);
    }

    private void OnDisable()
    {
        statusText.StringChanged -= ApplyText;
    }

    public void SetStage(QuestStage value)
    {
        current = value;
        statusText.TableEntryReference = KeyFor(value);
    }

    private void ApplyText(string translated)
    {
        if (statusLabel != null)
            statusLabel.text = translated;
    }

    private static string KeyFor(QuestStage value)
    {
        switch (value)
        {
            case QuestStage.Locked:
                return "quest.stage.locked";
            case QuestStage.Available:
                return "quest.stage.available";
            case QuestStage.InProgress:
                return "quest.stage.in_progress";
            case QuestStage.Completed:
                return "quest.stage.completed";
            case QuestStage.Claimed:
                return "quest.stage.claimed";
            default:
                return "quest.stage.locked";
        }
    }
}
~~~

**Cách nối với gameplay:** controller giữ một `QuestProgress`, đăng ký `progress.StageChanged += questView.SetStage` khi enabled, hủy đăng ký khi disabled, và gọi `questView.SetStage(progress.Stage)` khi mở panel để cập nhật trạng thái ban đầu. Điều khiển gameplay **không** gọi `questView.GetComponent<TMP_Text>().text` để kiểm điều kiện.

### Vì sao StringChanged phù hợp?

`LocalizedString.StringChanged` có thể phát cập nhật khi:

- listener vừa đăng ký và bảng đã/đang được load;
- `LocalizationSettings.SelectedLocale` đổi;
- `TableEntryReference` đổi vì QuestStage mới;
- biến Smart String thay đổi hoặc code gọi `RefreshString()`.

Không cần polling `GetLocalizedString()` trong `Update()`. `OnDisable` hủy đăng ký, tránh callback ghi vào UI không còn active. Với bảng tải bất đồng bộ, có thể hiển thị placeholder ngắn đến khi nhận được bản dịch.

Tài liệu: [LocalizedString API](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.LocalizedString.html), [StringChanged](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.LocalizedString.StringChanged.html).

## 7. ItemDefinition lưu ID và hiệu ứng, không lưu câu chữ

Tạo `ItemDefinition.cs`:

~~~csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "ItemDefinition",
    menuName = "Game/Items/Definition")]
public sealed class ItemDefinition : ScriptableObject
{
    [SerializeField] private string stableId = "potion_small";
    [SerializeField, Min(1)] private int healPoints = 25;
    [SerializeField, Min(1)] private int maxStack = 20;

    public string StableId => stableId;
    public int HealPoints => healPoints;
    public int MaxStack => maxStack;
}
~~~

| String Table `Items` key | vi | en |
| --- | --- | --- |
| `item.potion_small.name` | Bình máu nhỏ | Small Health Potion |
| `item.potion_small.desc` | Hồi 25 HP. | Restores 25 HP. |

Game có thể đổi tên item, thêm ngôn ngữ và sửa tooltip **mà không sửa ID hay luật HealPoints=25**. Trong game có nhiều item, kiểm uniqueness của `StableId`; đừng sử dụng tên GameObject hoặc `GetInstanceID()` làm ID save.

Một presenter đơn giản có thể ánh xạ `item.StableId` sang `item.<id>.name` ở **presentation layer**. Nếu một item có nhiều tên theo ngữ cảnh (rarity/skin/quest), tạo catalog `ItemId → LocalizedString` riêng, không bắt domain model phải biết tất cả key.

### Bẫy UI pooling và callback tải chậm

Nếu `InventoryRow` trước đó bind item A, rồi được reuse cho B khi bảng đang tải, callback dịch của A có thể đến muộn trong code async tự viết. Giải pháp:

1. Mỗi lần `Bind` tăng `bindVersion` hoặc lưu `currentItemId`.
2. Hủy subscription/request cũ theo API được hỗ trợ.
3. Chỉ áp kết quả nếu `version` và `itemId` **vẫn đúng**.
4. Khi `Bind(null)`, xóa text, khóa callback cũ, không chỉ hide icon.
5. Với `LocalizedString` duy nhất trên row, thay `TableEntryReference` khi bind; vẫn test **đổi Locale nhanh + reuse row** để bảo đảm không hiển thị dữ liệu cũ.

**Hệ thống localization không phải owner của pooled GameObject**; UI pool/controller chịu trách nhiệm vòng đời row, item binding và unsubscribe.

## 8. Smart Strings: giá trị vẫn là dữ liệu, câu thuộc Locale

Nối `"Ammo: " + ammo` trong C# khiến tiếng Việt/Anh và các ngôn ngữ có ngữ pháp khác phải chia một thứ tự câu. Unity Localization hỗ trợ **Smart Strings** với placeholders và formatter.

| Key (Smart=true) | vi | en |
| --- | --- | --- |
| `hud.ammo.count` | Đạn: {count} | Ammo: {count} |
| `hud.hp` | HP: {current}/{max} | HP: {current}/{max} |
| `pickup.items` | Đã nhận {count} vật phẩm. | Received {count:plural:1 item\|{} items}. |

Trong bảng Markdown, dấu `\|` chỉ để **escape dấu phân cột**. Ở String Table thật, dùng ký tự `|` bình thường của Smart Formatter. Test count=0,1,2,101 theo từng Locale; ví dụ English có plural rule khác Vietnamese, một số ngôn ngữ còn có nhiều dạng khác.

### C# ví dụ: LocalizedAmmoCounter với IntVariable

Tạo `LocalizedAmmoCounter.cs`:

~~~csharp
using TMPro;
using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.Localization.SmartFormat.PersistentVariables;

public sealed class LocalizedAmmoCounter : MonoBehaviour
{
    [SerializeField] private TMP_Text ammoLabel;

    private readonly LocalizedString ammoString =
        new LocalizedString("HUD", "hud.ammo.count");

    private IntVariable countVariable;

    private void Awake()
    {
        countVariable = new IntVariable { Value = 0 };
        ammoString.Add("count", countVariable);
    }

    private void OnEnable()
    {
        ammoString.StringChanged += ApplyText;
    }

    private void OnDisable()
    {
        ammoString.StringChanged -= ApplyText;
    }

    public void SetAmmo(int value)
    {
        if (countVariable == null)
            return;

        int safeValue = Mathf.Max(0, value);

        if (countVariable.Value != safeValue)
            countVariable.Value = safeValue;
    }

    private void ApplyText(string translated)
    {
        if (ammoLabel != null)
            ammoLabel.text = translated;
    }
}
~~~

**Cần nhớ:** entry `HUD/hud.ammo.count` phải bật **Smart** và có placeholder `{count}` khớp chính tả. `IntVariable.Value` có thể báo thay đổi khiến LocalizedString refresh. Đừng gọi `SetAmmo` hay format chuỗi mỗi frame nếu ammo không đổi. Smart formatting/rendering vẫn có thể có chi phí CPU/GC khi số thực sự đổi; nếu HUD rất nóng, đo bằng Profiler.

### Toàn câu phải thuộc quyền người dịch

Những câu như “Nhận {count} {itemName} từ {npcName}” nên giữ **một key đầy đủ**, không tách thành “Nhận”, “từ” và các mảnh từ ghép. Đơn vị thời gian, ngày/giờ, tiền tệ và số nhiều cần policy locale cụ thể; gameplay vẫn lưu số/đơn vị chuẩn hóa và chỉ **format** ở lớp UI.

Nguồn: [Smart Strings](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/Smart/SmartStrings.html), [IntVariable](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.SmartFormat.PersistentVariables.IntVariable.html).

## 9. Chọn Locale khi game đang chạy

Localization Settings quản lý `AvailableLocales` và `SelectedLocale`. Nếu menu ngôn ngữ có nút vi/en, code nên chọn từ danh sách **Locale thật của dự án**, không chấp nhận mã người dùng tùy ý để tạo dữ liệu sai.

Tạo `LocalePreferenceController.cs`:

~~~csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.Localization.Settings;

public sealed class LocalePreferenceController : MonoBehaviour
{
    private const string PreferenceKey = "settings.locale";
    private bool ready;

    private IEnumerator Start()
    {
        // Tránh truy cập ngay khi tables/locales
        // chưa khởi tạo xong ở lần vào game đầu.
        yield return LocalizationSettings.InitializationOperation;
        ready = true;

        string savedCode = PlayerPrefs.GetString(
            PreferenceKey, string.Empty);

        if (!string.IsNullOrEmpty(savedCode))
            TryApply(savedCode, save: false);
    }

    public bool ChooseLocale(string localeCode)
    {
        return TryApply(localeCode, save: true);
    }

    private bool TryApply(string code, bool save)
    {
        if (!ready || string.IsNullOrWhiteSpace(code))
            return false;

        foreach (Locale locale in
                 LocalizationSettings.AvailableLocales.Locales)
        {
            if (!string.Equals(
                    locale.Identifier.Code,
                    code,
                    StringComparison.OrdinalIgnoreCase))
                continue;

            LocalizationSettings.SelectedLocale = locale;

            if (save)
            {
                PlayerPrefs.SetString(
                    PreferenceKey, locale.Identifier.Code);
                PlayerPrefs.Save();
            }

            return true;
        }

        return false;
    }
}
~~~

**Vận hành đúng:**

- Lần đầu có thể dùng **Startup Locale Selectors** để chọn Locale phù hợp hệ điều hành hoặc fallback.
- Người chơi chọn lại thì lưu `locale.Identifier.Code`, và lần sau kiểm có trong `AvailableLocales` hay không.
- Không ép `SelectedLocale` ở nhiều scene khác nhau; nên có **một owner** cho setting.
- `PlayerPrefs` chỉ phù hợp với sở thích không nhạy cảm, không dùng làm nguồn tin cậy cho progress/token.
- `PlayerPrefs.Save()` có thể có chi phí I/O; gọi khi người chơi xác nhận, không gọi mỗi frame.
- Nếu project hỗ trợ DLC/thay đổi tập Locale khi game chạy, giao diện chọn Locale phải refresh danh sách hợp lệ và policy fallback.

Tài liệu: [LocalizationSettings API](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.Settings.LocalizationSettings.html).

## 10. Async loading, fallback và vòng đời tham chiếu

### Khi mở panel lần đầu

~~~text
Panel được bật
  → LocalizedString yêu cầu String Table/entry
  → Localization chọn SelectedLocale/fallback
  → StringDatabase/Addressables load nếu cần
  → Formatting/Smart Variables
  → StringChanged cập nhật TMP_Text
~~~

Không bảo đảm `GetLocalizedString()` trả ngay mà không chờ khi bảng chưa có trong cache. `GetLocalizedStringAsync()` hoặc `StringChanged` giúp UI nhận kết quả về sau; **WaitForCompletion không hỗ trợ trên WebGL**. Không dùng synchronous load trong hot path hoặc mỗi `Update()`.

| Tình huống | Policy đề xuất |
| --- | --- |
| Hệ điều hành dùng Locale chưa hỗ trợ | Chọn fallback công bố (ví dụ en hoặc vi). |
| Missing entry ở Locale hiện tại | Fallback translation theo cấu hình, ghi metric để sửa. |
| Missing key trên mọi bảng | Nhãn dự phòng an toàn và thông báo QA; không làm crash quest. |
| Bảng chưa load | Placeholder/loading state, không block main thread. |
| Đổi ngôn ngữ liên tục | Callback thuộc **lựa chọn mới nhất**, tránh stale view. |
| UI row được reuse khi async chưa xong | Đúng itemId/bindVersion và unsubscribe owner. |
| Scene unload | View hủy event, không ghi vào TMP đã Destroy. |
| UI toàn app có 6 Locale | Chỉ preload cần thiết; đo memory, không tải mọi voice/font cùng lúc. |

### Những giới hạn phải ghi rõ

- Một LocalizedString có thể tự quản lý tải bảng và thông báo đổi Locale, nhưng **custom async calls** của bạn phải kiểm generation/token khi có nhiều request cùng lúc.
- Nếu dùng `GetLocalizedStringAsync` trực tiếp, quản lý operation handles/subscription theo chính **API của phiên bản gói**, không giả định xử lý như một Task .NET thuần.
- `GC.Alloc` và UI rebuild vẫn có thể xảy ra khi nội dung thay đổi; đó là công việc có chủ đích, khác với allocation lặp vô ích.
- Chuỗi fallback không phải dữ liệu gameplay: nếu thiếu text `error.inventory_full`, logic vẫn trả error code, không bỏ validation.

## 11. Accessibility: văn bản không phải kênh duy nhất

Localization giúp người dùng đọc bằng ngôn ngữ phù hợp; accessibility còn yêu cầu **font đủ glyph, kích cỡ đọc được, thông tin không chỉ dựa vào màu, phụ đề và điều khiển thay đổi được**.

| Tình huống | Gameplay giữ gì? | UI/accessibility làm gì? |
| --- | --- | --- |
| Player thiếu máu | `hp=15, max=100` | Số HP, icon/cảnh báo dễ nhận, không chỉ thanh màu đỏ. |
| Nhiệm vụ Completed | `QuestStage.Completed` | Label, icon và mô tả đọc máy nếu có. |
| Nút Interact | `ActionId.Interact` | Tên hành động dịch và control glyph theo binding hiện hành. |
| Inventory Full | `ErrorCode.InventoryFull` | Lỗi có thể đọc, subtitle/voice/haptic tùy lựa chọn. |
| Dialogue | `DialogueLineId` | Subtitle, tên speaker, voice localized Asset Table. |

**Không hardcode “Nhấn E”** nếu người dùng remap sang F hoặc tay cầm. Domain/input dùng `ActionId.Interact`; Input System cung cấp binding/glyph, câu hướng dẫn thuộc String Table. Kiểm UI theo keyboard, gamepad và touch.

### Font, glyph và RTL

- TextMeshPro font asset phải có glyph dấu tiếng Việt, các ký tự thực dùng và fallback fonts.
- Không suy rằng một font Latin có đầy đủ chữ Nhật/Ả Rập; thử asset/atlas/texture memory trên thiết bị.
- Pseudo-localization có thể kéo dài câu 30–60%; cần wrap, padding, scroll hoặc responsive layout, không giảm toàn bộ font xuống quá nhỏ.
- Với ngôn ngữ phải-sang-trái, cần xem **bidirectional text, shaping, font và layout direction**; việc thay String Table không tự giải quyết hoàn toàn.
- Subtitles cần cỡ chữ, độ tương phản, tốc độ đọc, nhãn nhân vật và timing đủ tốt.
- Voice-over/localized sprite/font dùng **Asset Tables**; thay ngôn ngữ có thể cần load/release assets và tránh làm giật.
- Tránh dùng **màu đơn độc** để phân biệt quest completed/failed; icon và chữ phải có nghĩa.

## 12. Quản trị nội dung dịch có thể kiểm toán

Một row tốt cần metadata:

| Thuộc tính | Ví dụ |
| --- | --- |
| Collection/key | `QuestUI/quest.stage.completed` |
| Source | Completed |
| Locale vi | Đã hoàn thành |
| Context | Nhãn trạng thái trong Quest Journal, không phải màn victory. |
| Placeholders | Không có. |
| UI constraints | Tối đa hai dòng ở HUD nhỏ; cần test font/dynamic layout. |
| Owner | Quest designer và localization reviewer. |
| Trạng thái | Active, deprecated hoặc cần migrate. |

Quy trình chỉnh nội dung:

1. Designer đăng ký key và context, không đợi đến lúc lập trình UI xong mới nghĩ đến dịch.
2. Translator điền bản dịch ở String Tables; không thay value gameplay như HealPoints.
3. Dùng CSV/XLIFF hoặc quy trình export/import được Unity Localization hỗ trợ; lưu thay đổi qua version control.
4. Kiểm **placeholder parity**, tên biến, rich-text tags, các key trùng hoặc thiếu entry.
5. Chạy pseudo-localization và review layout/glyph.
6. Test build Player để phát hiện font, async load và layout khác Editor.
7. Khi đổi key hoặc xóa entry, quản lý migration của prefab/LocalizedString references, không chỉ đổi text ở một bảng.

Với chat do người dùng nhập, **không coi nội dung user-generated là localization key**. Đồng thời không đưa access token, dữ liệu cá nhân hoặc save người dùng thật vào file dịch hay ảnh QA gửi đối tác.

## 13. Bộ kiểm thử lỗi kiến trúc

| ID | Thử nghiệm | Điều kiện PASS |
| --- | --- | --- |
| **L01** | Quest Completed, đổi vi→en. | QuestStage không đổi; text cập nhật. |
| **L02** | Sửa trực tiếp chữ trong TMP label. | Gameplay không phụ thuộc label; không phát thưởng sai. |
| **L03** | Item potion_small đổi Locale. | ID, HealPoints, MaxStack không đổi. |
| **L04** | Save ở en, load ở vi. | Quest và item vẫn đầy đủ. |
| **L05** | Locale OS không hỗ trợ. | Chọn fallback hợp lệ. |
| **L06** | Thiếu bản dịch `quest.stage.claimed`. | Có fallback/QA warning, game vẫn đúng. |
| **L07** | Mở HUD khi table chưa preload. | Async update, không sync-hitch main thread. |
| **L08** | Đổi vi→en→vi nhanh. | UI cuối khớp Locale đang chọn. |
| **L09** | Tắt/bật panel 20 lần. | Không nhân đôi StringChanged listeners. |
| **L10** | Reuse UI row item A→B khi đang load. | Không hiện text item A trên row B. |
| **L11** | Ammo 12→0. | Smart String đổi theo biến, không format mỗi frame. |
| **L12** | Count 0,1,2,101. | Plural/placeholder theo Locale đúng. |
| **L13** | Tiếng Việt đầy đủ dấu. | Không có missing glyph hoặc ô vuông. |
| **L14** | Pseudo-locale text dài 50%. | Không mất nút/chữ quan trọng. |
| **L15** | ErrorCode.InventoryFull. | Validation dùng code; UI hiển thị câu dịch. |
| **L16** | Input remap E→F/tay cầm. | Hint/glyph theo binding mới, không cứng E. |
| **L17** | WebGL first-load nếu hỗ trợ. | Không gọi WaitForCompletion không hỗ trợ. |
| **L18** | Android/PC Player build đổi Locale. | Layout đúng, đo CPU/UI/GC, không spike quá ngân sách thiết kế. |
| **L19** | Multiplayer clients dùng Locale khác nhau. | Server/gameplay đồng bộ ID/state, không đồng bộ text làm luật. |
| **L20** | Export/import translation data. | SharedTableData keys/IDs và placeholders không hỏng. |

Không tự gắn PASS cho thiết bị/bản dịch chưa thử; dùng `BLOCKED`/`NOT APPLICABLE` nếu không có môi trường hoặc Locale phù hợp.

## 14. Bài thực hành: Town Hub nhiều ngôn ngữ

### Dữ kiện

Một scene `SCN_TownHub` có:

- Quest ID `quest_village_rescue`, bắt đầu `QuestStage.Locked`.
- Item ID `potion_small` với `HealPoints=25`, `MaxStack=20`; inventory đang có **3 bình**.
- HUD đang có **12 viên đạn**.
- UI gồm QuestStatusLabel, ItemNameLabel, AmmoLabel và menu chọn Locale.
- Tập Locale **vi, en, pseudo-locale**, các bảng `QuestUI`, `Items` và `HUD` theo bài.
- Người chơi đổi Locale **en→vi→en** trong cùng scene.
- Màn hình mục tiêu **60 FPS**, ngân sách lý thuyết \(1000/60\approx16{,}67\) ms/frame.
- Save schema 1 lưu QuestId/Stage và ItemId/Count, **không lưu display text**.
- Không có số liệu benchmark thực, không có backend/gameplay logic ngoài ví dụ.

### Nhiệm vụ

1. Tạo Localization Settings, Locales và String Tables.
2. Viết QuestProgress model, kết nối `StageChanged` với QuestStagePresenter.
3. Điền các entry trạng thái quest trong vi/en.
4. Tạo ItemDefinition trong Project với ID ổn định, kiểm hiển thị item theo bảng Items.
5. Gắn LocalizedAmmoCounter với Smart entry `hud.ammo.count` và thay ammo 12→0.
6. Thực hiện đổi Locale en→vi→en, xác nhận model quest/item **không đổi**.
7. Save inventory ở en, load ở vi; đảm bảo vẫn có 3 `potion_small` và QuestStage đúng.
8. Tạo tình huống UI row pooling bind item A rồi B, kiểm callback stale.
9. Xóa tạm một bản dịch ở Locale vi trong bản test; kiểm fallback và phục hồi.
10. Bật pseudo-locale, cửa sổ hẹp, chữ dài, font thiếu glyph và input remap để thử khả năng tiếp cận.
11. Chạy Player build trên nền tảng có sẵn, đo first-load latency, UI rebuild/GC Alloc khi đổi Locale.
12. Hoàn thành bảng L01–L20 với PASS/FAIL/BLOCKED, ghi Unity/Localization package versions và ảnh kiểm thử.

### Tự đối chiếu

- `QuestStage.Completed` là trạng thái, `quest.stage.completed` là key, “Đã hoàn thành” là bản dịch.
- `potion_small` không đổi khi hiển thị “Bình máu nhỏ” hay “Small Health Potion”.
- Việc đổi ngôn ngữ không kích hoạt `QuestProgress.TryAdvance` hay tự phát thưởng.
- `count=12` vẫn là int; Smart String chỉ format để UI đọc được.
- Missing localization key là lỗi trình bày/content, không cho phép bỏ qua luật inventory/quest.
- StringChanged giúp cập nhật theo sự kiện, không đòi load string mỗi Update.
- PlayerPrefs lưu **tùy chọn Locale**, không lưu quyền thưởng hoặc authentication.
- Các phép đo FPS chỉ là giả định thiết kế đến khi chạy trên Player.

## 15. Checklist triển khai

- [ ] Dữ liệu gameplay chỉ gồm enum/ID/số/trạng thái độc lập Locale.
- [ ] Không có điều kiện gameplay so với TMP_Text.text hoặc bản dịch.
- [ ] Save/network/backend không dùng display name làm khóa.
- [ ] Key có namespace, context, owner và migration policy.
- [ ] String Tables được quản lý theo collection/SharedTableData đúng cách.
- [ ] Câu có tham số dùng Smart Strings/placeholder theo Locale.
- [ ] Plural, ngày giờ, đơn vị và số được test đúng ngôn ngữ.
- [ ] LocalizedString subscriptions được hủy khi view disable/despawn.
- [ ] UI pooling và custom async chống stale callbacks.
- [ ] Có fallback cho Locale/entry thiếu và QA missing-key report.
- [ ] Không sync-load mọi bảng trong gameplay hot path hoặc WebGL.
- [ ] Chọn Locale từ AvailableLocales, lưu vào cài đặt không nhạy cảm.
- [ ] Fonts có glyph/fallback; UI dài không bị cắt.
- [ ] Control hints phản ánh Input binding và vẫn có nghĩa không cần màu.
- [ ] Subtitles/voice/screen reader labels được xem xét nếu sản phẩm yêu cầu.
- [ ] Có pseudo-locale, vi/en và Player build tests.
- [ ] Đã đo UI, GC và first-load, không suy từ Editor Game view.
- [ ] Không tuyên bố Content QA hay compile PASS khi chưa chạy.

## 16. Kết luận và tài liệu tham khảo

**Localization nên thay đổi cách game diễn đạt, không thay đổi cách game vận hành.** QuestStage, ItemId, Ammo và ErrorCode thuộc domain; khóa String Table là cầu nối; `LocalizedString` và Smart Strings biến dữ liệu đó thành câu thích hợp cho Locale. Thiết kế đúng cho phép dịch game, làm UI dễ tiếp cận, đổi font và chỉnh lời thoại **mà không làm hỏng save, networking, gameplay hoặc quyền nhận thưởng**.

**Nguồn Unity chính thức:**

1. [Unity Localization 1.5 — Tổng quan](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/index.html): String/Asset localization, gói và dependencies.
2. [String Tables](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/StringTables.html): collection, keys, SharedTableData.
3. [LocalizedString API](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.LocalizedString.html): TableEntryReference, StringChanged, async.
4. [LocalizedString.StringChanged](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.LocalizedString.StringChanged.html): cập nhật khi entry/Locale/variable đổi.
5. [Smart Strings](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/Smart/SmartStrings.html): placeholders và plural.
6. [IntVariable API](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.SmartFormat.PersistentVariables.IntVariable.html): biến động có event.
7. [LocalizationSettings](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.Settings.LocalizationSettings.html): SelectedLocale, AvailableLocales và initialization.
8. [Pseudo-Localization](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/Pseudo-Localization.html): test text dài và lỗi bố cục.
9. [Unity 6 — UI Toolkit localization](https://docs.unity3d.com/6000.0/Documentation/Manual/best-practice-guides/ui-toolkit-for-advanced-unity-developers/localization.html): localization bindings cho UI Toolkit.
10. [Unity Profiler](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html): CPU/UI/GC của đổi Locale và tải bảng.

> **Phạm vi:** bài minh họa Unity 6, package Localization 1.5.x và TextMeshPro/uGUI. Các ví dụ C# chưa được biên dịch/chạy Player trong bước tạo tài liệu; cách quản lý fallback/async phụ thuộc thiết lập dự án. Bảng dịch và bài thực hành là dữ kiện học tập, không phải chứng nhận QA hay benchmark thực tế. Content QA chuyên môn sâu thuộc STEP 6.
