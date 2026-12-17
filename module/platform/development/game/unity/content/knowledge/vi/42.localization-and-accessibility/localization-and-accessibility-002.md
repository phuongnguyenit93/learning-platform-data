# Quản lý bảng dịch, khóa nội dung và fallback trong Unity

Một trò chơi Unity đã có menu, HUD, hội thoại NPC và phụ đề. Ban đầu, các chuỗi như `"Play"`, `"Inventory Full"` hay `"Quest Complete"` được ghi trực tiếp trong script và prefab. Khi thêm tiếng Việt, người chơi thấy nhiều phần của menu chưa dịch, thông báo số lượng bị đảo thứ tự, font thiếu dấu tiếng Việt và một nút `"Back"` được dịch thành “Lưng” thay vì “Quay lại”. Những lỗi ấy không chỉ nằm ở việc dịch câu chữ: dự án còn thiếu **quy tắc bảng dịch, khóa nội dung ổn định và chính sách fallback**.

Bài thuộc chương **Bản địa hóa và tiếp cận** của module **GAME_UNITY**, nơi phát triển và phát hành trò chơi bằng Unity với scene, GameObject/prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Mục đích của bài là tạo một **hợp đồng dữ liệu rõ ràng** giữa gameplay, UI, translator và QA, để thêm ngôn ngữ mới không đòi hỏi nhân bản prefab hoặc sửa toàn bộ code.

> **Tương thích phiên bản:** ví dụ dựa trên các khái niệm của Unity Localization package, TextMeshPro và Unity Test Framework. Menu và một số API có thể thay đổi theo Unity/Localization package version. Khi triển khai, kiểm tra đúng phiên bản đang dùng, cách cấu hình Locale Fallback và dữ liệu được đóng gói trong Player build.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **Locale**, **String Table Collection**, **String Table**, **Shared Table Data**, **key** và **entry ID**.
2. Chia bảng dịch theo tính năng, vòng đời và trách nhiệm của nhóm nội dung.
3. Thiết kế **key ổn định, có ngữ cảnh**, khác biệt với câu nguồn cần dịch.
4. Xây chính sách **fallback tường minh** khi thiếu table, entry, translation hoặc asset.
5. Sử dụng `LocalizedString` để cập nhật UI khi đổi locale mà không polling mỗi frame.
6. Giữ đúng **placeholder, plural, định dạng số/ngày, smart strings** và những từ mang ngữ cảnh.
7. Kiểm tra font TMP, glyph, layout, caption và accessible labels.
8. Tạo kiểm tra tự động đơn giản cho **key thiếu, key dư, placeholder không khớp**.
9. Phân biệt unit test của fallback policy với **PlayMode/Player QA**.
10. Thiết kế workflow xuất/nhập nội dung, review, release gate và báo cáo bản địa hóa.

## 2. Các lớp dữ liệu của hệ bản địa hóa

Một màn hình cần biết “thông điệp nào sẽ hiển thị”, thay vì “chuỗi tiếng Anh là gì”. Từ đó, code chỉ tham chiếu khóa và LocalizedString xử lý việc lấy câu theo locale.

~~~mermaid
flowchart TD
    A[UI/GamePlay yêu cầu nội dung] --> B[Table + key ổn định]
    B --> C[Locale được chọn]
    C --> D{Có entry đã tải và có bản dịch?}
    D -- Có --> E[Định dạng tham số]
    D -- Không --> F[Fallback theo policy]
    E --> G[TMP, UI Toolkit, subtitle, accessible label]
    F --> G
~~~

| Thuật ngữ | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Locale** | Mã ngôn ngữ/vùng và ngữ cảnh định dạng | `vi`, `en`, `en-GB` |
| **String Table Collection** | Tập các entries tương ứng ở nhiều locale | `GameUI` |
| **String Table** | Bản dịch của collection tại một locale | `GameUI (vi)` |
| **Shared Table Data** | Danh sách key và ID chung cho các tables trong collection | `hud.health` |
| **Key** | Tên nội dung mà game tham chiếu | `menu.play` |
| **Entry ID** | Định danh entry được Shared Table Data quản lý | ID dùng trong reference |
| **LocalizedString** | Tham chiếu nội dung bản địa hóa, hỗ trợ tải/refresh | Nút Play |
| **Asset Table Collection** | Asset khác nhau theo locale | Voice, sprite chứa chữ |
| **Fallback** | Thử dữ liệu thay thế theo chính sách xác định | `vi → en` nếu cấu hình |

**Key không phải câu được hiển thị.** `menu.play` là danh tính nội dung. `"Play"` và `"Chơi"` là hai giá trị có thể đổi bất kỳ lúc nào mà không nên buộc viết lại reference trong code.

## 3. Tạo Locales và String Table Collection

Quy trình cơ bản với Unity Localization package:

1. Qua **Package Manager**, thêm Localization package phù hợp phiên bản dự án.
2. Tạo **Localization Settings** và Locale assets, ví dụ `en` và `vi`.
3. Xác định locale mặc định cho lần mở game đầu, cơ chế chọn theo hệ điều hành và cách lưu lựa chọn của người chơi.
4. Mở công cụ **Localization Tables**, tạo `String Table Collection` tên `GameUI`.
5. Tạo các key `menu.play`, `menu.back`, `hud.health`, `inventory.full`.
6. Nhập câu tiếng Anh và tiếng Việt tương ứng trong hai String Tables.
7. Gắn `LocalizedString` cho TextMeshPro hoặc UI bằng collection + entry qua Inspector.
8. Chạy đổi locale để xem text cập nhật; kiểm tra dấu tiếng Việt, text wrap và UI input.
9. Build Player để xác minh Localization Tables/Assets được đóng gói và nạp đúng cách.

### Bảng GameUI mẫu

| Key | `en` | `vi` | Ngữ cảnh |
| --- | --- | --- | --- |
| `menu.play` | Play | Chơi | Bắt đầu game |
| `menu.settings.title` | Settings | Cài đặt | Tiêu đề panel |
| `menu.back` | Back | Quay lại | Đóng panel, quay về |
| `hud.health` | Health: {0}/{1} | Máu: {0}/{1} | HP hiện tại / HP tối đa |
| `inventory.full` | Inventory is full | Túi đồ đã đầy | Không thể nhận item |
| `quest.remaining` | {0} enemies remaining | Còn {0} kẻ địch | Số mục tiêu còn lại |
| `accessibility.interact` | Interact | Tương tác | Nhãn hành động điều khiển |

Các placeholder trên dùng ví dụ **indexed format**. Trong Unity, cần xác minh cách đánh dấu entry là Smart String và cách cung cấp arguments đúng với Localization package version, thay vì suy rằng mọi chuỗi chứa dấu ngoặc nhọn đều tự format.

## 4. Chia bảng theo tính năng và vòng đời

Một collection `AllText` dễ tạo nhưng khó bảo trì khi có hàng nghìn dòng. Ngược lại, mỗi nút một collection khiến import/export, reference và loading khó quản lý.

| Collection | Nội dung | Chủ sở hữu nội dung |
| --- | --- | --- |
| `GameUI` | Menu chung, settings, HUD | UI/UX |
| `Combat` | Thông báo kỹ năng, điều kiện combat | Gameplay |
| `Inventory` | Item names, descriptions, errors | Systems/content |
| `QuestText` | Nhiệm vụ, objective, phần thưởng | Narrative |
| `Dialogue` | Hội thoại, speaker, phụ đề | Narrative/audio |
| `Tutorial` | Hướng dẫn input, onboarding | Design/UX |
| `Accessibility` | Caption, tên hành động, text thay thế | Accessibility/QA |
| `StoreAndLegal` | Nội dung thương mại/pháp lý nếu có | Product/legal |

**Chia theo ý nghĩa, owner và tần suất cùng thay đổi**. Chẳng hạn, `menu.play` thường thuộc GameUI; hàng nghìn mô tả item có thể cần Inventory riêng.

### Vòng đời tài nguyên

- **Core UI** cần có trước khi Main Menu xuất hiện.
- **Quest/Dialogue** có thể tải theo level, nhưng phải chuẩn bị fallback khi bắt đầu hội thoại.
- **Audio/Sprite theo locale** cần ownership của asset handles; đổi ngôn ngữ không được giải phóng clip khi AudioSource vẫn dùng.
- Quá nhiều collections nhỏ tạo thêm operations; một collection rất lớn tăng chi phí tải/giữ dữ liệu. **Đo load time và memory trên Player build**, không chọn cấu trúc dựa trên trực giác.

## 5. Đặt tên khóa như một API

Tên khóa là **hợp đồng liên kết** code, prefab, UI, nội dung narrative và tests. Không dùng bản gốc tiếng Anh làm key, vì bản gốc thay đổi theo yêu cầu biên tập.

~~~text
<feature>.<flow>.<meaning>

menu.play
menu.settings.title
hud.health
inventory.error.full
combat.result.victory
tutorial.move.hint
accessibility.button.settings
dialogue.chapter01.guard.greeting01
~~~

### Quy tắc thực tế

1. Key **ổn định và có nghĩa**, dùng quy tắc chữ thường/dấu chấm thống nhất.
2. Không tạo key động từ giá trị người chơi, tên nhân vật nhập vào hoặc dữ liệu nhạy cảm.
3. Một key biểu diễn **một ngữ nghĩa**, không chỉ một câu tiếng Anh có cùng chữ.
4. Thêm **context notes** cho translator: text ở đâu, là nút hay danh từ, có giới hạn hiển thị không.
5. Khi chỉ thay câu nguồn nhưng ý nghĩa không đổi, **giữ key**.
6. Khi ý nghĩa thay đổi đáng kể, tạo key mới và migrate reference có kiểm soát.
7. Kiểm tra duplicated/unused keys và conventions trong pipeline QA.
8. Không cho nội dung production cuối cùng hiển thị một raw key như `inventory.error.full` nếu không có chính sách minh bạch.

### Một từ có nhiều nghĩa

| Nguồn en | Ngữ cảnh | Key riêng |
| --- | --- | --- |
| Back | Quay về màn trước | `menu.back` |
| Back | Lưng nhân vật | `character.body.back` |
| Charge | Nạp vũ khí | `weapon.action.charge` |
| Charge | Phí thanh toán | `shop.payment.charge` |
| Save | Lưu game | `menu.save.progress` |
| Save | Cứu NPC | `quest.action.save_npc` |

**Không gộp hai key chỉ vì câu nguồn giống nhau**; bản dịch tiếng Việt hoặc các ngôn ngữ khác có thể hoàn toàn khác.

## 6. Shared Table Data, entry ID và đổi key an toàn

Shared Table Data giữ danh sách key và ID chung giữa các Locale String Tables. Khi thay key trong một collection, **reference bằng ID và reference bằng tên chuỗi** có thể bị ảnh hưởng khác nhau.

### Trường hợp cần phân biệt

| Thay đổi | Cách xử lý |
| --- | --- |
| Text `"Play"` đổi thành `"Start Game"` nhưng cùng hành động | Giữ `menu.play`, cập nhật và review translation |
| Hành động `menu.play` trở thành `"Find Match"` | Tạo key mới phù hợp ý nghĩa |
| Rename `menu.settings.title` để theo convention | Dùng công cụ rename theo package; audit mọi reference bằng string |
| Xóa nội dung không còn dùng | Deprecate → tìm consumers → remove |
| Nhập file dịch đã cũ | Kiểm tra revision của nguồn và Shared Table Data trước khi merge |

~~~text
Yêu cầu thay đổi "inventory.full"
    |
    +-- Xác định có đổi nghĩa hay chỉ đổi câu?
    +-- Nếu đổi nghĩa: tạo key mới + context
    +-- Điền nguồn và bản dịch các locales
    +-- Migrate code/Inspector/Timeline references
    +-- Audit missing keys và entry IDs
    +-- Retest scene thực
    +-- Xóa key cũ khi không còn tham chiếu
~~~

**Không xóa hàng loạt những key “có vẻ không dùng”** chỉ dựa trên việc tìm trong các file C#: nhiều references nằm trong prefab, asset, timeline, content data hoặc được tạo từ hệ nhập dữ liệu.

## 7. Fallback cần là chính sách rõ ràng

Fallback giúp tránh UI trống khi bản dịch đang thiếu. Nhưng fallback cũng có thể che lỗi content cho đến khi phát hành.

~~~text
Requested locale: vi-VN
  |
  +-- GameUI/vi-VN: có bản dịch? → dùng
  +-- Fallback được cấu hình: vi có? → dùng
  +-- Default fallback: en có? → dùng
  +-- Không có:
        +-- QA: báo missing entry, hiển thị sentinel
        +-- Release: áp chính sách đã phê duyệt
~~~

**Đây là chuỗi minh họa**, không phải khẳng định Unity tự suy fallback `vi-VN → vi → en`. Đường fallback thực tế cần cấu hình theo Locale/database và API của **Localization package version**; phải kiểm thử cả Editor và Player.

### Những trường hợp trông giống “thiếu bản dịch”

| Tình trạng | Vấn đề thực | Hành động |
| --- | --- | --- |
| Key không tồn tại trong collection | Code/asset tham chiếu sai | Báo lỗi reference |
| Entry tồn tại nhưng locale thiếu bản dịch | Thiếu translation | Fallback + ghi nhận |
| Entry có chuỗi `""` | Có thể rỗng cố ý hoặc lỗi nhập | Quy ước allowlist rõ |
| Table chưa load xong | Pending, không phải missing | Chờ completion/loading state |
| Locale không được đóng gói trong build | Build/content configuration sai | Build validation |
| Text dịch đúng nhưng font thiếu glyph | Vấn đề font asset | Font fallback/glyph QA |

Không nên dùng chuỗi rỗng để đại diện đồng thời “loading”, “missing” và “intentionally empty”.

### Fallback phải có giới hạn

Một số key phải **được dịch đầy đủ** trước khi công bố hỗ trợ locale:

- Hành động chính của UI và tutorial thiết yếu.
- Hướng dẫn truy cập/accessible labels và captions quan trọng.
- Nội dung pháp lý/thanh toán theo vùng nếu sản phẩm có.
- Thông tin cốt truyện hoặc nhiệm vụ không thể thay bằng một câu không đúng ngữ cảnh.

Đặt **release gate theo nhóm key**, ví dụ nhóm CoreUI yêu cầu 100% translations đã duyệt; nhóm thông báo phụ có thể tạm fallback. **Có fallback không đồng nghĩa đã hoàn thành bản địa hóa**.

## 8. Locale mặc định, locale nguồn và fallback locale

- **Source locale**: ngôn ngữ designer dùng khi tạo nội dung.
- **Default locale**: ngôn ngữ game dùng khi người chơi chưa chọn.
- **Fallback locale**: nguồn thay thế khi locale hiện tại không có nội dung.

Ba thứ có thể giống nhau hoặc khác nhau. Game viết nội dung gốc en nhưng mặc định vi trên thiết bị Việt Nam vẫn có thể fallback về en khi thiếu dịch.

| Requested | Ví dụ policy | Điều cần chú ý |
| --- | --- | --- |
| `en-GB` | en-GB → en | Chính tả và vùng khác nhau |
| `fr-CA` | fr-CA → fr → en | Thuật ngữ vùng cần review |
| `pt-BR` | pt-BR → pt → en | Cấu trúc câu có thể khác biến thể vùng |
| `vi-VN` | vi-VN → vi → en | Phải thực sự có cấu hình/locale tương ứng |
| `zh-Hant-TW` | Policy do team định nghĩa | Không tự cắt code bằng dấu gạch ngang |

Không dùng `localeCode.Split('-')` để tạo fallback chung cho mọi ngôn ngữ: script/region có thể phức tạp và fallback sai chữ viết.

### Hai số liệu cần báo cáo

1. **Coverage của locale** = số key bắt buộc có translation đã duyệt / tổng key bắt buộc.
2. **Fallback usage** = các trường hợp lấy text/asset từ nguồn khác locale được chọn, nên xem theo key và màn hình.

Coverage có thể thấp dù game chưa crash; việc ghi fallback usage giúp nhìn thấy các lỗi bị hệ thống che đi.

## 9. Định dạng placeholders, số và plural

Tránh viết trực tiếp:

~~~csharp
// Không nên khóa cấu trúc ngữ pháp vào thứ tự tiếng Anh.
label.text = "You have " + count + " coins";
~~~

Cách tốt hơn là **dịch toàn bộ câu** rồi đưa dữ liệu vào placeholders.

| Key | en | vi |
| --- | --- | --- |
| `wallet.balance` | You have {0} coins | Bạn có {0} xu |
| `hud.health` | Health: {0}/{1} | Máu: {0}/{1} |
| `quest.objective` | Defeat {0} enemies in {1} | Hạ {0} kẻ địch tại {1} |

### Contract cho tham số

- Định nghĩa **ý nghĩa** của từng tham số, ví dụ `{0} = HP hiện tại`, `{1} = HP tối đa`.
- Với named placeholders, translator được đổi thứ tự câu nhưng không được làm mất tên biến quan trọng.
- Với Smart Strings, cần kiểm tra **Smart flag, formatter syntax và arguments** của entry theo version package.
- Định dạng số, ngày, tiền tệ nên theo **locale hiển thị**, không ghép dấu phẩy/dấu chấm theo code cố định.
- Plural không thể luôn quy thành `count == 1`; một số ngôn ngữ có nhiều dạng hoặc trường hợp 0 khác.
- Không dùng câu hiển thị làm logic gameplay. So sánh `itemId`, enum, state ID, không so `"Sword"` với `"Kiếm"`.

### Rich text và text từ người dùng

Nếu placeholder là tên người chơi, chuỗi do người dùng nhập có thể chứa `<color=red>` hoặc ký tự đặc biệt. Với TMP Rich Text bật, dữ liệu đó có thể bị diễn giải thành markup. **Escape hoặc vô hiệu rich text theo policy phù hợp**, giới hạn chiều dài, thử các ký tự đa ngôn ngữ. Cũng cần kiểm tra translator không làm hỏng các thẻ rich text được phê duyệt.

## 10. String fallback không thay thế font fallback

Bản dịch `"Cài đặt"` có thể có trong bảng nhưng hiển thị thành ô vuông nếu TMP Font Asset không có glyph thích hợp.

| Lớp | Lỗi | Giải pháp |
| --- | --- | --- |
| **String Table** | Không có `"Cài đặt"` | Dịch/fallback |
| **TMP Font Asset** | Thiếu glyph `à` hoặc `đ` | Font atlas + fallback font |
| **Layout** | Text dịch dài hơn làm nút tràn | Responsive layout và text wrapping |
| **RTL/bidi** | Arabic/Hebrew và số bị đảo thứ tự | Đường render/shaping được kiểm chứng |
| **Accessibility label** | Nút icon không có tên hành động | Localized accessible label |
| **Caption** | Âm thanh quan trọng không có mô tả | Localized caption/cue |
| **Audio voice** | Thiếu clip lồng tiếng | Voice fallback với phụ đề phù hợp |

**Không suy rằng TextMeshPro tự hỗ trợ đầy đủ mọi screen reader**. Tính năng tiếp cận phụ thuộc platform, cách tích hợp accessibility APIs và QA thiết bị thật.

Một quy trình font QA nên kiểm tra: glyph tiếng Việt, ngôn ngữ dài, font size scaling, safe area trên mobile, line breaks, rich text, user input và bộ glyph của locale mới. Khi dùng dynamic atlas, còn phải đo **memory và thời gian tạo glyph** ở Player build.

## 11. String Tables và Asset Tables có vòng đời khác nhau

String Table quyết định câu được hiển thị; Asset Table chọn tài nguyên theo locale như voice clip, hình ảnh có chữ hoặc video.

~~~text
String Table "Dialogue"         Asset Table "DialogueVoice"
  npc.guard.greeting01            npc.guard.greeting01
       |                                |
       +-- en: "Stop!"                  +-- en: clip_en
       +-- vi: "Dừng lại!"               +-- vi: clip_vi
~~~

Đây là ví dụ **căn chỉnh key theo ngữ nghĩa**; không khẳng định String Table và Asset Table khác collection phải chia sẻ cùng entry ID.

### Các tình huống bắt buộc thiết kế policy

- Có phụ đề tiếng Việt nhưng chưa có voice tiếng Việt: dùng voice nguồn + phụ đề vi hay không?
- Một tutorial sprite chứa text trong ảnh: thay bằng UI text riêng hay dùng asset theo locale?
- Khi đổi locale giữa đoạn thoại: giữ voice hiện tại đến hết câu hay tải clip mới?
- Khi Asset Table/Addressables tải chậm: hiển thị loading, placeholder hay dừng lời thoại?
- Khi đổi ngôn ngữ nhiều lần: ai giữ và **release asset handles** khi không còn consumer?

**Không hủy Asset Table Result khi một AudioSource hoặc view khác còn sử dụng.** Vòng đời StringChanged callback khác với vòng đời audio clip/material/resource được tải; ownership phải được thiết kế riêng.

## 12. C# thực hành: bind LocalizedString vào TextMeshPro

Thay vì `Update()` mỗi frame, dùng sự kiện `LocalizedString.StringChanged` để cập nhật label khi text được tải hay locale đổi.

### LocalizedMenuLabel.cs

~~~csharp
using TMPro;
using UnityEngine;
using UnityEngine.Localization;

public sealed class LocalizedMenuLabel : MonoBehaviour
{
    [SerializeField] private TMP_Text targetText;
    [SerializeField] private LocalizedString localizedText;

    private void Awake()
    {
        if (targetText == null)
            targetText = GetComponent<TMP_Text>();
    }

    private void OnEnable()
    {
        if (localizedText == null)
        {
            Debug.LogError("Thiếu LocalizedString.", this);
            return;
        }

        localizedText.StringChanged += ApplyText;

        // Yêu cầu cập nhật khi view vừa bật lại.
        localizedText.RefreshString();
    }

    private void OnDisable()
    {
        if (localizedText != null)
            localizedText.StringChanged -= ApplyText;
    }

    private void ApplyText(string value)
    {
        if (targetText != null)
            targetText.text = value;
    }
}
~~~

### Dùng trong scene

1. Tạo nút Play có label TMP, gắn component và gán `targetText`.
2. Trong `localizedText`, chọn collection `GameUI`, entry `menu.play`.
3. Với en, nút hiển thị `Play`; đổi sang vi, hiển thị `Chơi`.
4. Disable/enable panel nhiều lần; view vẫn hiển thị locale hiện tại, không có callback trùng.
5. Chuyển scene rồi trở về; không cần hard-code `"Play"` trong prefab.
6. Thử thiếu translation để xác minh fallback và missing-key diagnostics.

**Lưu ý:** `LocalizedString.StringChanged` hoạt động theo cơ chế tải/refresh của Localization package; dữ liệu có thể đến bất đồng bộ. Khi cần chắc chắn UI sẵn sàng trước khi mở, hãy **preload những bảng bắt buộc** hoặc có trạng thái loading, không xem việc label còn trống ở frame đầu luôn là lỗi missing translation.

## 13. C# thực hành: chuyển locale và lưu sở thích

Dùng `LocalizationSettings.SelectedLocale` để thay đổi ngôn ngữ toàn hệ; các localized references hợp lệ tự được cập nhật. Việc lưu ngôn ngữ nên tách khỏi gameplay state.

### GameLocaleSelector.cs

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.Localization.Settings;

public sealed class GameLocaleSelector : MonoBehaviour
{
    private const string PreferenceKey = "settings.locale";

    [SerializeField] private Locale[] supportedLocales;

    private IEnumerator Start()
    {
        yield return LocalizationSettings.InitializationOperation;

        string saved = PlayerPrefs.GetString(
            PreferenceKey, "");

        if (string.IsNullOrWhiteSpace(saved) ||
            supportedLocales == null)
            yield break;

        foreach (Locale locale in supportedLocales)
        {
            if (locale != null &&
                locale.Identifier.Code == saved)
            {
                LocalizationSettings.SelectedLocale = locale;
                yield break;
            }
        }

        Debug.LogWarning(
            "Locale đã lưu không còn được hỗ trợ.");
    }

    // Gọi từ nút/dropdown, không gọi mỗi frame.
    public void SelectLocale(int index)
    {
        if (supportedLocales == null ||
            index < 0 || index >= supportedLocales.Length)
            return;

        Locale selected = supportedLocales[index];
        if (selected == null)
            return;

        LocalizationSettings.SelectedLocale = selected;

        PlayerPrefs.SetString(
            PreferenceKey, selected.Identifier.Code);
        PlayerPrefs.Save();
    }
}
~~~

### Quyết định cần ghi trong thiết kế

- Người chơi chưa chọn: theo **system locale** hay default locale nào?
- Locale cũ không còn trong bản build mới: chọn fallback nào, có báo người dùng không?
- Thay locale khi một câu phụ đề đang chạy: đổi câu ngay hay ở câu tiếp theo?
- Asset/font/voice tải trễ: khi nào coi thao tác đổi locale đã hoàn tất?
- Nếu cấu hình lưu bằng `PlayerPrefs` bị xóa: game còn hiển thị chính xác không?

**PlayerPrefs không phải nơi lưu bí mật.** Một game có nhiều tài khoản nên cân nhắc locale gắn với user profile, nhưng vẫn cần fallback an toàn khi offline.

## 14. Kiểm toán key và placeholders trước khi build

Fallback có thể khiến UI không bị trống, nhưng không nên dùng nó để **che việc thiếu dịch**. Hệ pipeline nên xuất báo cáo sau mỗi lần import translation.

| Kiểm tra | Mục đích |
| --- | --- |
| Missing key | Source có entry nhưng locale target không có |
| Empty value | Entry trống ngoài allowlist |
| Extra/orphan key | Target có entry không nằm trong source |
| Placeholder mismatch | Bản dịch thiếu/thêm biến |
| Duplicate/ambiguous key | Key bị tái dùng cho nhiều nghĩa |
| Smart String syntax | Plural/select/formatter đúng |
| Rich text | Tags hợp lệ, không bị dịch sai |
| Font/glyph | Nội dung hiển thị được trên TMP |
| Coverage/fallback | Key bắt buộc có bản dịch và review |
| Asset alignment | Voice/captions/subtitle keys không lệch |

### SimpleTranslationAudit.cs

Ví dụ sau kiểm tra **subset** của placeholder tên `{name}`, `{count}`. Nó **không hiểu** Smart String đầy đủ, escaped braces phức tạp, plural/select hoặc indexed placeholders `{0}`. Với dữ liệu thực, cần validator/parser tương ứng format đang dùng.

~~~csharp
using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

public static class SimpleTranslationAudit
{
    private static readonly Regex TokenPattern =
        new Regex(
            @"(?<!\{)\{([A-Za-z_][A-Za-z0-9_]*)\}(?!\})",
            RegexOptions.Compiled);

    public static List<string> FindIssues(
        IReadOnlyDictionary<string, string> source,
        IReadOnlyDictionary<string, string> target,
        string targetLocale)
    {
        if (source == null)
            throw new ArgumentNullException(nameof(source));

        if (target == null)
            throw new ArgumentNullException(nameof(target));

        var issues = new List<string>();

        foreach (var pair in source)
        {
            if (!target.TryGetValue(
                pair.Key, out string translated) ||
                string.IsNullOrWhiteSpace(translated))
            {
                issues.Add(
                    $"MISSING [{targetLocale}] {pair.Key}");
                continue;
            }

            var needed = Tokens(pair.Value ?? "");
            var present = Tokens(translated);

            if (!needed.SetEquals(present))
            {
                issues.Add(
                    $"PLACEHOLDER_MISMATCH " +
                    $"[{targetLocale}] {pair.Key}");
            }
        }

        foreach (string key in target.Keys)
        {
            if (!source.ContainsKey(key))
            {
                issues.Add(
                    $"EXTRA_KEY [{targetLocale}] {key}");
            }
        }

        issues.Sort(StringComparer.Ordinal);
        return issues;
    }

    private static HashSet<string> Tokens(string text)
    {
        var result = new HashSet<string>(
            StringComparer.Ordinal);

        foreach (Match match in TokenPattern.Matches(text))
            result.Add(match.Groups[1].Value);

        return result;
    }
}
~~~

**Quy trình:** export source và target String Table thành dữ liệu kiểm thử (theo công cụ package/version), tạo dictionaries, chạy `FindIssues`. Với các key bắt buộc, có thể đưa kết quả vào **CI build gate** sau khi có allowlist rõ ràng. Kết quả từ audit subset **không thể chứng minh mọi Smart String hợp lệ**; phải dùng validation bổ sung.

## 15. Mô phỏng fallback policy để unit test

Để test thứ tự fallback độc lập Unity runtime, tạo resolver **thuần C#** nhận danh sách locale theo ưu tiên. Nó minh họa quy tắc, **không thay thế** Locale Fallback của Unity khi tích hợp sản phẩm.

### TranslationFallbackPolicy.cs

~~~csharp
using System;
using System.Collections.Generic;

public static class TranslationFallbackPolicy
{
    public static bool TryResolve(
        IReadOnlyDictionary<string,
            IReadOnlyDictionary<string, string>> tables,
        IReadOnlyList<string> localePriority,
        string key,
        out string text,
        out string usedLocale)
    {
        if (tables == null)
            throw new ArgumentNullException(nameof(tables));

        if (localePriority == null)
            throw new ArgumentNullException(nameof(localePriority));

        text = null;
        usedLocale = null;

        if (string.IsNullOrWhiteSpace(key))
            return false;

        foreach (string locale in localePriority)
        {
            if (string.IsNullOrWhiteSpace(locale))
                continue;

            if (!tables.TryGetValue(
                locale, out var entries))
                continue;

            if (entries == null ||
                !entries.TryGetValue(key, out string value))
                continue;

            // Demo policy: giá trị rỗng coi là thiếu.
            if (string.IsNullOrWhiteSpace(value))
                continue;

            text = value;
            usedLocale = locale;
            return true;
        }

        return false;
    }
}
~~~

### Hai trường hợp NUnit cơ bản

~~~csharp
using System.Collections.Generic;
using NUnit.Framework;

public sealed class TranslationFallbackPolicyTests
{
    [Test]
    public void ViMissing_UsesEnglish()
    {
        var tables = new Dictionary<string,
            IReadOnlyDictionary<string, string>>
        {
            ["vi"] = new Dictionary<string, string>(),
            ["en"] = new Dictionary<string, string>
            {
                ["inventory.full"] = "Inventory is full"
            }
        };

        bool found = TranslationFallbackPolicy.TryResolve(
            tables, new[] { "vi", "en" },
            "inventory.full",
            out string text, out string locale);

        Assert.IsTrue(found);
        Assert.AreEqual("en", locale);
        Assert.AreEqual("Inventory is full", text);
    }

    [Test]
    public void MissingEverywhere_ReturnsFalse()
    {
        var tables = new Dictionary<string,
            IReadOnlyDictionary<string, string>>
        {
            ["vi"] = new Dictionary<string, string>(),
            ["en"] = new Dictionary<string, string>()
        };

        bool found = TranslationFallbackPolicy.TryResolve(
            tables, new[] { "vi", "en" },
            "quest.unknown",
            out string text, out string locale);

        Assert.IsFalse(found);
        Assert.IsNull(text);
        Assert.IsNull(locale);
    }
}
~~~

**Phải có kiểm thử tích hợp:** trên Unity Player, tạo String Tables thật, cấu hình fallback, đổi SelectedLocale và chờ localized operations hoàn tất; quan sát kết quả so với policy. Tránh có cả resolver tự viết và Unity fallback chạy chồng nhau mà không có chủ sở hữu rõ.

## 16. Workflow biên dịch viên và release gates

~~~mermaid
flowchart TD
    A[Designer tạo key, source, context] --> B[Review nội dung]
    B --> C[Export theo package/version]
    C --> D[Translator dịch + glossary review]
    D --> E[Import, diff, key/placeholder audit]
    E --> F[PlayMode + visual/font/accessibility QA]
    F --> G{Tất cả hard gates PASS?}
    G -- Không --> H[Issue → sửa/nhập lại]
    H --> E
    G -- Có --> I[Freeze bản dịch theo build ID]
~~~

### Hợp đồng với translator

Gửi **key, source text, collection, context, ảnh màn hình nếu có, placeholder meanings, glossary, rich-text rules và loại nội dung**. Đừng chỉ gửi cột source/target không có ngữ cảnh: `"Back"` có thể bị dịch sai.

### Quản lý thay đổi

1. Khi cập nhật source text, ghi revision của content.
2. Khi merge bản dịch, so key/entry ID để tránh overwrite thay đổi mới bằng export cũ.
3. Báo các key bị xóa, đổi nghĩa, thiếu translation và placeholder mismatch.
4. Kiểm tra localization assets trong build, đặc biệt khi dùng Addressables.
5. Sau release, thu feedback lỗi dịch ở **key + locale + build ID**, không cần lấy thông tin riêng tư.
6. Khi thêm locale mới, bật release gate riêng cho **font, subtitles, input labels và quy trình chọn locale**.

**Không giả định CSV, XLIFF hoặc Google Sheets giữ metadata/entry ID giống nhau trong mọi package version.** Dùng workflow có hỗ trợ chính thức và thử export/import roundtrip trước khi giao nội dung lớn.

## 17. Ma trận kiểm thử và tình huống lỗi

| Test | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| **L01** | Menu với `en` | Các key chính đúng ngữ cảnh |
| **L02** | Menu với `vi` | Dấu tiếng Việt/font đầy đủ |
| **L03** | Thiếu optional translation | Fallback đúng và có QA report |
| **L04** | Thiếu mandatory translation | Release gate FAIL |
| **L05** | `en → vi → en` khi panel active | Text cập nhật, không callback trùng |
| **L06** | Disable/Enable panel 20 lần | Đúng locale hiện tại, listener không tích lũy |
| **L07** | Chuyển scene rồi quay lại HUD | Không bị hard-code quay về en |
| **L08** | Text chứa 0, 1, 10 và số lớn | Placeholder/plural đúng |
| **L09** | Text dài, font size lớn, nhiều aspect ratios | Nút/label quan trọng không bị che |
| **L10** | Font của locale mới | Không thiếu glyph/tofu |
| **L11** | Voice và subtitle đổi locale | Clip/label đúng; handles được release |
| **L12** | Asset Table đang load, offline/mạng yếu | Loading/fallback hợp lệ |
| **L13** | Build Player sau thay package/Addressables | Tables/Assets load đúng |
| **L14** | Accessibility labels/captions | Đọc đúng ngôn ngữ và ngữ cảnh |

### Lỗi phổ biến

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| UI hiển thị raw key | Key/table sai, missing và không có fallback | Audit reference và table |
| Label trống sau startup | Dữ liệu còn pending hoặc chưa có Locale | Chờ initialization/preload |
| Đổi locale nhưng label không đổi | Binding không subscribe/refresh đúng | Kiểm tra `LocalizedString.StringChanged` |
| Event chạy nhiều lần | View subscribe lặp, không unsubscribe | Dọn trong `OnDisable` |
| Text tiếng Việt có ô vuông | TMP font thiếu glyph | Fallback font và atlas |
| Text bị cắt | UI layout không chịu được expansion | Responsive layout/scroll |
| “Back” dịch sai | Key thiếu context hoặc dùng chung sai | Tách key theo ý nghĩa |
| Chuỗi có `{button}` hiển thị nguyên | Smart formatting chưa được cấu hình | Kiểm tra Smart flag/Arguments |
| Key có ở Editor nhưng mất ở Player | Localization/Addressables build content thiếu | Player build QA |
| Voice cũ còn trong memory | Asset handle/reference còn được giữ | Cleanup theo owner |
| QA báo PASS nhưng nhiều fallback | Release gates chỉ đo crash, bỏ translation coverage | Báo coverage + fallback usage |

**Chẩn đoán theo thứ tự:** xác nhận locale → table/entry → loading state → fallback policy → formatting → font/layout → asset ownership → Player build. Không thay font để “sửa” một key không tồn tại; không dùng fallback để che lỗi cấu hình build.

## 18. Bài thực hành: hoàn thiện GameUI cho tiếng Việt

**Bối cảnh:** game phiêu lưu Unity có MainMenu, Inventory, QuestHUD và popup hướng dẫn. Ngôn ngữ nguồn và fallback cuối là `en`, locale người dùng chọn là `vi`. Tiếng Nhật `ja` mới là mục tiêu tương lai, **chưa công bố hỗ trợ**.

### Dữ kiện ban đầu

| Key | en source | vi hiện tại | Bắt buộc để release |
| --- | --- | --- | --- |
| `menu.play` | Play | Chơi | Có |
| `menu.settings.title` | Settings | Cài đặt | Có |
| `menu.back` | Back | *Thiếu* | Có |
| `hud.health` | Health: {0}/{1} | Máu: {0}/{1} | Có |
| `inventory.full` | Inventory is full | *Thiếu* | Không, fallback tạm |
| `quest.remaining` | {0} enemies remaining | Còn {0} kẻ địch | Có |
| `tutorial.interact` | Press {button} to interact | Nhấn để tương tác | Có |
| `accessibility.button.inventory` | Open inventory | Mở túi đồ | Có |

### Phần A — Tạo và bind

1. Tạo Locales `en` và `vi`, String Table Collection `GameUI`.
2. Điền đầy đủ key và những giá trị được cung cấp.
3. Thêm context `menu.back`: nút đóng popup trở lại menu trước, **không phải lưng nhân vật**.
4. Gắn `LocalizedMenuLabel` cho nút Play/Back với table và entry chính xác.
5. Gắn `GameLocaleSelector` vào dropdown, thử lưu lựa chọn.
6. Cấu hình TMP font hỗ trợ các glyph tiếng Việt.

### Phần B — Audit và fallback

7. Chạy audit để phát hiện `menu.back`, `inventory.full` chưa có vi.
8. Kiểm tra `tutorial.interact`: bản dịch thiếu placeholder `{button}` nên phải báo lỗi.
9. Bổ sung `menu.back = Quay lại` và `tutorial.interact = Nhấn {button} để tương tác`.
10. Cho phép `inventory.full` fallback sang en theo policy tạm; phải ghi fallback usage.
11. Thêm một reference tới `quest.unknown_test` không tồn tại để xác minh QA báo missing; gỡ test reference trước release.
12. Đổi `en → vi → en`, chuyển scene, bật/tắt panel và kiểm tra không còn label tiếng cũ.

### Phần C — QA và tự đối chiếu

13. Thử số `0, 1, 10` và chuỗi có text dài; kiểm tra Smart formatting và responsive UI.
14. Bật cỡ chữ lớn và thay aspect ratio, không cắt nút quan trọng.
15. Chạy **Player build** và xác nhận String Tables/font tải được khi offline.
16. Với locale `ja`, ghi **NOT_TESTED/NOT_SUPPORTED** cho tới khi có đủ bản dịch/font/visual QA.

**Tự đối chiếu:**

- Trước sửa, **release gate FAIL** do `menu.back` chưa dịch và `tutorial.interact` không giữ `{button}`.
- `inventory.full` có thể dùng en fallback nhưng **không được tính là translation vi hoàn chỉnh**.
- Sau khi sửa hai lỗi bắt buộc, vẫn cần Player QA và xác nhận mọi keys khác trước khi cấp PASS.
- Có Locale asset `ja` chưa đủ để công bố tiếng Nhật được hỗ trợ.

### Báo cáo nghiệm thu cần có

| Mục | Kết quả kỳ vọng |
| --- | --- |
| Key contract | Không raw key, không key trùng nghĩa |
| Required translations | Đủ en/vi, đã review |
| Placeholders | Không mất `{button}`, `{0}`/`{1}` đúng định dạng |
| Fallback | Chỉ ở key được cho phép, có report |
| UI | Không thiếu glyph, không tràn text |
| Binding | Đổi locale/scene không nhân đôi listener |
| Accessibility | Nhãn hành động và caption được kiểm tra |
| Build | String/Asset Tables hoạt động trong Player |

## 19. Câu hỏi ôn tập

1. Locale và String Table Collection khác nhau ở điểm nào?
2. Shared Table Data giúp những Locale String Tables liên hệ với nhau ra sao?
3. Vì sao `menu.play` ổn định hơn `"Play"` để dùng làm key?
4. Hai chuỗi en giống nhau có nhất thiết dùng chung một key không?
5. Khi chỉ sửa câu nguồn mà không đổi nghĩa, vì sao nên giữ key?
6. Rename key có thể ảnh hưởng như thế nào tới reference bằng tên và entry ID?
7. Fallback theo locale khác missing translation như thế nào?
8. Vì sao chuỗi rỗng và table đang tải phải được coi là hai trạng thái khác nhau?
9. Có thể tự suy `vi-VN → vi → en` cho mọi project không?
10. Vì sao fallback en không chứng minh bản dịch vi đã đạt đủ coverage?
11. Plural/number formatting đòi hỏi gì ngoài việc nối prefix với số?
12. Regex mẫu ở mục 14 không phát hiện được loại placeholder nào?
13. Vì sao string fallback không sửa được TMP glyph bị thiếu?
14. Vì sao accessibility button label nên có key và ngữ cảnh riêng?
15. `LocalizedString.StringChanged` giúp giảm loại công việc gì trong `Update()`?
16. Vì sao phải unsubscribe trong `OnDisable` khi panel được pooling?
17. Khi đổi SelectedLocale, vì sao cần quan tâm loading của voice/font assets?
18. Tại sao một unit test fallback thuần C# chưa chứng minh Player build chạy đúng?
19. Những lỗi nào có thể phát sinh khi import file dịch của revision cũ?
20. Cần điều kiện gì trước khi công bố hỗ trợ locale mới?

**Kết luận:** Quản lý bản địa hóa Unity là thiết kế **bảng dịch và khóa ổn định** giữa nội dung, gameplay, UI và QA. String Table Collections cần được chia theo owner và vòng đời; key phải đại diện cho **ngữ nghĩa**, không phải câu tiếng Anh. Fallback cần có thứ tự và giới hạn, được ghi nhận thay vì âm thầm che lỗi dịch. Kết hợp `LocalizedString` event-driven binding, kiểm tra placeholders/plural/font/accessibility, audit CI và **PlayMode/Player build QA** để bảo đảm người chơi luôn nhận được nội dung đúng, đủ và dễ tiếp cận.

