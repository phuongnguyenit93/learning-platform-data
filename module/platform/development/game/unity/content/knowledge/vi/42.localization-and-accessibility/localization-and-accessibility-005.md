# Thiết kế phụ đề, điều chỉnh âm lượng và phản hồi thay thế

## 1. Vì sao tiếp cận phải được thiết kế cùng gameplay?

Hãy hình dung một game Unity phiêu lưu có nhiệm vụ vượt qua phòng máy. Người chơi nhận hướng dẫn từ đồng đội qua radio, tiếng bước chân của robot cảnh báo hướng nguy hiểm, tiếng chuông báo khi cửa sắp khóa và một giai điệu đánh dấu thời điểm hoàn thành câu đố. Trong bản thử nghiệm, nhóm chỉ đặt một slider “Volume” và thêm phụ đề cho vài đoạn hội thoại. Người chơi giảm tiếng hoặc không nghe được âm thanh vẫn không nhận ra robot đang tiến đến từ phía sau; khi đổi ngôn ngữ, lời thoại dài tràn khỏi HUD.

Vấn đề không chỉ là “bật/tắt âm thanh” hay “dịch chữ”. Game phải bảo đảm **thông tin quan trọng có thể nhận biết qua nhiều kênh**, trong khi mỗi người được phép điều chỉnh cách nhận thông tin phù hợp nhu cầu và môi trường chơi.

Trong chương **Bản địa hóa và tiếp cận** của module `GAME_UNITY`, bài học gắn với hệ thống Scene, GameObject/Prefab, C# và `MonoBehaviour`, UI, âm thanh, quản lý tài nguyên và kiểm thử trên thiết bị đích. Chúng ta sẽ thiết kế một hệ thống gồm **subtitles/captions**, **điều chỉnh âm lượng theo nhóm** và **phản hồi thay thế** qua chữ, biểu tượng hoặc rung tùy nền tảng.

Sau bài, bạn có thể:

1. Phân biệt **phụ đề lời thoại** với **chú thích âm thanh** (captions/closed captions), xác định nội dung cần hiển thị.
2. Tổ chức cue lời thoại theo ID, thời điểm, người nói và bảng bản địa hóa thay vì hardcode câu chữ.
3. Hiển thị phụ đề bằng TextMeshPro và xử lý thay đổi Locale, pause, cutscene, thứ tự ưu tiên và tràn khung.
4. Dùng `AudioMixer` để xây slider Master/Music/SFX/Voice, đổi linear level sang decibel, lưu lựa chọn người dùng và xử lý mute.
5. Thiết kế tín hiệu hình ảnh, hướng nguy hiểm và haptic **không thay âm thanh bằng một tín hiệu duy nhất khác cũng có thể bị bỏ lỡ**.
6. Lập tiêu chí QA về thời gian đọc, độ tương phản, thiết bị âm thanh, đa ngôn ngữ, controller và hiệu năng.

**Phạm vi:** cách tích hợp TextMeshPro, Unity Localization package, AudioMixer và Input System có thể khác theo phiên bản Unity/package. Mã ví dụ giải thích trách nhiệm của từng thành phần; các tính năng chỉ có trong package cần được cài và cấu hình đúng trước khi biên dịch.

## 2. Ba kênh thông tin, một thiết kế thống nhất

```mermaid
flowchart TD
    Event[Gameplay event: nguy hiểm / thoại / tương tác]
    Event --> Meaning[Ngữ nghĩa: loại, nguồn, hướng, mức ưu tiên]
    Meaning --> Audio[Audio: Voice / SFX / Music]
    Meaning --> Text[Subtitle / Caption: chữ + người nói]
    Meaning --> Visual[Visual cue: biểu tượng + hướng + độ tương phản]
    Meaning --> Haptic[Haptic tùy thiết bị và lựa chọn]
    Options[Accessibility settings + Locale] --> Text
    Options --> Audio
    Options --> Visual
    Options --> Haptic
    Audio --> QA[QA theo kênh độc lập và khi kết hợp]
    Text --> QA
    Visual --> QA
    Haptic --> QA
```

| Kênh | Truyền đạt tốt | Rủi ro nếu dùng một mình |
| --- | --- | --- |
| **Âm thanh** | Giọng nói, nhạc, âm môi trường, hướng và khoảng cách bằng spatial audio | Không hữu ích khi game bị mute, người chơi không nghe được hoặc môi trường quá ồn. |
| **Văn bản** | Nội dung lời thoại, tên người nói, tiếng động quan trọng, thông báo nhiệm vụ | Quá nhiều dòng sẽ che gameplay; chữ nhỏ hoặc thời lượng quá ngắn gây khó đọc. |
| **Biểu tượng / hình ảnh** | Hướng đòn đánh, trạng thái nguy hiểm, thành công/thất bại, countdown | Chỉ dùng màu hoặc flashing có thể khó nhận biết, gây mỏi hoặc không phù hợp người dùng. |
| **Rung (haptic)** | Nhấn mạnh va chạm, tương tác, nguy hiểm theo nhịp | Không phải máy/tay cầm nào cũng có; có người tắt rung hoặc cần giảm cường độ. |

Một sự kiện nguy hiểm quan trọng không nên chỉ phát một tiếng “bíp”. Nó cần có **dấu hiệu trực quan trong World/HUD** hoặc cơ chế gameplay đủ nhận diện khi không nghe. Tùy trò chơi, thêm caption tiếng động, ký hiệu hướng và rung là bổ sung tốt; không bắt người chơi phải bật cả ba.

**Mục tiêu tiếp cận không phải tạo lợi thế tự động:** thông tin thay thế phải tương đương **về ý nghĩa và thời điểm**, không tự ý lộ vị trí kẻ địch mà người nghe âm thanh bình thường cũng không thể xác định trong game.

## 3. Phụ đề (subtitles) và chú thích âm thanh (captions) khác nhau thế nào?

Nhiều game dùng chung một giao diện hiển thị, nhưng dữ liệu và tùy chọn nên tách rõ:

| Loại | Nội dung | Ví dụ do bài học tự tạo |
| --- | --- | --- |
| **Subtitles — lời thoại** | Lời nhân vật, radio, voice-over, mô tả nội dung nói | **Kỹ sư:** “Cửa phía bắc sắp đóng!” |
| **Closed captions — lời + âm có ý nghĩa** | Lời thoại, ai đang nói, tiếng động cảnh báo, vị trí/hướng khi phù hợp | **[Tiếng kim loại va mạnh phía sau]** |
| **UI/system announcement** | Thông báo hành động, kết quả lưu, lỗi mạng, cooldown | “Không thể mở cửa: thiếu thẻ truy cập.” |
| **Environmental visual cue** | Biểu tượng nguy hiểm hoặc vị trí nguồn sự kiện | Ký hiệu cánh cửa đang rung kèm dấu “!” |

**Phụ đề lời thoại** không nhất thiết đủ cho người không nghe: nếu thông tin gameplay nằm trong tiếng chuông hoặc âm thanh robot, game cần một **caption phi lời nói hoặc dấu hiệu khác**. Ngược lại, caption không cần mô tả mọi âm thanh trang trí nếu nó làm che khuất thông tin quan trọng.

### 3.1. Các tùy chọn nên cho người chơi

- **Off / Dialogue only / Dialogue + important sounds**: phân biệt tắt phụ đề với bật chú thích đầy đủ. Một số game giữ mặc định thoại bật để hỗ trợ phổ rộng, nhưng cho người dùng điều chỉnh.
- **Text size** với ít nhất vài mức rõ ràng; thử thực tế ở khoảng cách màn hình, thiết bị và độ phân giải mục tiêu.
- **Background/contrast**: nền tối hoặc panel có độ mờ tùy chỉnh, viền chữ hợp lý; không chỉ chọn màu phụ đề.
- **Speaker label** và **directional label** khi có nhiều người nói hoặc tiếng phát từ ngoài màn hình.
- **Subtitle language** độc lập hoặc gắn với ngôn ngữ UI theo thiết kế; Voice language có thể khác subtitle language.
- **Position / safe area**: không để chữ chồng lên HUD thiết yếu, mép notch, UI VR hoặc phụ đề cutscene.
- **Reduce motion / reduce flashing**: không dùng nhấp nháy nhanh như một điều kiện bắt buộc để nhận biết cue.

Người chơi có thể cần phụ đề dù nghe được âm thanh: môi trường ồn, chơi không bật loa, không quen ngôn ngữ thoại, hoặc muốn tập trung vào nhiệm vụ. Không đặt lựa chọn này sau màn hình thiết lập khó tìm.

## 4. Thiết kế dữ liệu cue: ổn định trước khi dịch

Một cue là một đơn vị thông tin có **thời điểm xuất hiện**, **thời điểm kết thúc**, **ý nghĩa**, **người nói/nguồn** và **nội dung được bản địa hóa**.

```text
Cue ID: dlg.engineer.north_gate_01
Kind: Dialogue
Speaker key: speaker.engineer
Text key: dlg.engineer.north_gate_01
Start: 0.45 s (theo timeline của đoạn audio/cutscene)
End:   2.85 s
Priority: Narrative
Audio event: radio.north_gate_01
World source: EngineerRadio (nếu có)
```

**Văn bản nên nằm trong String Table**, không được coi AudioClip, Prefab name hoặc một dòng C# là “bản dịch”. `Text key` là định danh ổn định; nội dung của mỗi Locale thay đổi độc lập. `Speaker key` cũng được dịch vì tên, chức danh và cách gọi nhân vật có thể khác giữa ngôn ngữ.

### 4.1. Cấu trúc dữ liệu gợi ý

| Trường | Kiểu khái niệm | Vai trò |
| --- | --- | --- |
| `cueId` | Stable ID / GUID / string key | Theo dõi trong Timeline, QA, telemetry không nhạy cảm và thay đổi bản dịch. |
| `kind` | Dialogue / ImportantSound / System | Quyết định chế độ subtitles hay captions nào hiển thị. |
| `speakerKey` | String Table entry | Tên người nói có thể dịch, được hiển thị riêng. |
| `lineKey` | String Table entry | Nội dung được dịch; không nối chuỗi bằng vị trí trong câu cố định. |
| `startSeconds`, `endSeconds` | Timestamp theo clock của audio/cutscene | Đồng bộ với phát thoại và hỗ trợ seek/pause. |
| `sourceId`, `worldAnchor` | ID/Transform tùy kịch bản | Hiển thị hướng nguồn cảnh báo, không lẫn với localized text. |
| `priority` | Critical / Dialogue / Ambient | Điều phối khi nhiều cue cùng xuất hiện. |
| `interruptPolicy` | Queue / Replace / Parallel | Tránh cue quan trọng bị ghi đè bất ngờ. |

**Phân biệt các đồng hồ:** thời gian tính theo `Timeline`/AudioSource playback **khác** `Time.time` trong gameplay, `Time.unscaledTime` của UI và `AudioSettings.dspTime` của audio engine. Không trộn chúng bằng phép cộng tùy ý.

### 4.2. Không gộp tất cả vào một chuỗi

Ví dụ không nên tạo:

```csharp
// Cách ghép giòn, làm mất khả năng dịch tên/đổi bố cục.
subtitleText.text = "Engineer: " + line;
```

Thay vào đó, lưu **speaker** và **body** riêng, để giao diện quyết định cách sắp xếp. Nếu một bản dịch cần thứ tự hoặc dấu câu khác, dùng **localized format string/Smart String** phù hợp thay vì hardcode dấu hai chấm chung cho mọi Locale.

### 4.3. Nội dung mô tả tiếng động

Một caption tốt tập trung vào thông tin nhận biết được:

- `[Tiếng chuông báo động vang lên]`: có âm cảnh báo.
- `[Tiếng robot tiến lại từ bên trái]`: thêm hướng nếu audio/gameplay đã truyền tải hướng đó.
- `[Cửa an toàn khóa lại]`: mô tả kết quả âm học/gameplay rõ, không cần chỉ viết `[tiếng ồn]`.

Không chèn thêm spoiler như tên kẻ địch chưa lộ diện nếu game chỉ phát một tiếng động bí ẩn. Trong nhiều game cạnh tranh, caption hướng cần tuân thủ chính sách công bằng; **caption không được biến thành công cụ nhìn xuyên tường** ngoài khả năng âm thanh hiện có.

## 5. Đồng bộ phụ đề với audio, Timeline và trạng thái pause

### Những sự kiện cần xử lý

| Kịch bản | Cách xử lý |
| --- | --- |
| Audio bắt đầu bình thường | Bật đúng cue tại thời điểm được xác định trong audio/timeline. |
| Cutscene tạm dừng | Subtitle ở trạng thái tương ứng, **không hết hạn theo đồng hồ chạy tiếp** nếu thoại đang dừng. |
| Cutscene seek tới mốc khác | Tìm cue đang active ở mốc mới, không phát lại tất cả cue cũ. |
| Người chơi skip cutscene | Tắt/flush cues của cutscene đó, không còn subtitle treo. |
| Audio bị ngắt vì chuyển Scene | Hủy những cue thuộc audio session cũ. |
| Hai NPC nói đè lên nhau | Dùng priority/queue hoặc vùng chữ riêng; không chỉ để cue sau xóa cue trước theo thứ tự packet nhận. |
| Đổi Locale giữa câu thoại | Cập nhật nội dung cue hiện hành **nếu trò chơi cho phép đổi tức thời**, hoặc báo thay đổi có hiệu lực khi đoạn thoại mới bắt đầu. |
| Voice asset chưa tải xong | Không bật subtitle dựa vào thời điểm dự kiến nếu audio chưa thật sự chạy; có quy tắc timeout/cancel. |
| Audio bị mute nhưng game vẫn chạy | Phụ đề/caption tiếp tục hiển thị vì thông tin gameplay vẫn tồn tại. |

Một giải pháp đơn giản là **timeline/cue director** làm owner thời gian: nó quyết định khi nào `Show` và `Hide`. Presenter chỉ phụ trách render text. Với cutscene Unity Timeline, có thể dùng markers/signals hoặc một track phụ đề riêng. Với AudioSource runtime, director có thể tham chiếu playback time nhưng phải thử các trường hợp âm thanh nén/streaming, pause, seek và DSP scheduling; `AudioSource.time` không bảo đảm độ chính xác tuyệt đối từng frame cho mọi clip nén.

**Không dùng `WaitForSecondsRealtime(duration)` để tự kết thúc một câu trong cutscene có thể pause/seek**: realtime vẫn trôi khi gameplay/timeline dừng, nên chữ có thể biến mất trước khi lời nói kết thúc. Realtime timeout chỉ hợp lý cho một số thông báo UI ngắn không gắn clock của audio.

## 6. Thời gian đọc và bố cục: chỉ số để kiểm tra, không phải luật cứng

Một cue quá dài nhưng chỉ hiện trong 0,8 giây có thể không thể đọc, dù TextMeshPro render đúng.

```text
Characters per second (CPS) =
    số ký tự hiển thị / thời gian hiển thị (giây)

Ví dụ: 48 ký tự / 3,0 giây = 16 ký tự/giây.
Một dòng 54 ký tự / 2,0 giây = 27 ký tự/giây.
```

Khoảng **12–20 ký tự/giây** đôi khi được dùng như *điểm xuất phát QA*, nhưng **không phải ngưỡng phù hợp mọi người, ngôn ngữ hay thể loại game**. Chữ Hán, dấu kết hợp Unicode, chữ ghép, tốc độ lời nói, mức căng thẳng gameplay và khoảng cách hiển thị đều ảnh hưởng. Đếm `string.Length` của C# chỉ là số UTF-16 code units, **không chính xác bằng số ký tự người đọc cảm nhận** với mọi ngôn ngữ.

### Nguyên tắc thiết kế dễ thực hiện

1. Cho phụ đề đủ thời gian để **đọc và quay lại gameplay**; câu dài nên tách theo nhịp nói/ý nghĩa, không chia máy móc mỗi 40 ký tự.
2. Thường dùng **1–2 dòng** cho thoại thông thường và có chính sách rõ khi nội dung dài, nhưng đây là hướng thiết kế, không phải giới hạn cứng cho mọi UI hoặc thiết bị.
3. Tránh ép font nhỏ chỉ để giữ số dòng; ưu tiên mở vùng chứa, thay xuống dòng hợp lý hoặc rút gọn bản dịch mà không mất nghĩa.
4. Không chỉ dựa vào chữ nghiêng, chữ hoa, màu hoặc biểu tượng để phân biệt người nói; có thể thêm tên/nhãn.
5. Dùng **TextMeshPro font asset và fallback phù hợp** cho dấu tiếng Việt, ký tự CJK, dấu RTL khi project hỗ trợ shaping/bidi đúng.
6. Kiểm tra chiều rộng trên tỉ lệ 16:9, 21:9, mobile portrait, UI scale lớn và safe area; thiết kế riêng cho VR/world-space nếu có.
7. Nếu caption quan trọng trùng UI combat, điều chỉnh bố cục theo **độ ưu tiên gameplay**, không biến mất không báo trước.

### Đổi ngôn ngữ có thể làm vỡ thời lượng

Một cue tiếng Anh dài 36 ký tự, bản dịch dài 61 ký tự nhưng AudioClip không đổi độ dài. Không nên tự tăng thời lượng subtitle nếu cue tiếp theo phải bắt đầu chính xác, khiến hai câu đè lên nhau. Các lựa chọn:

- Kiểm tra bản dịch với ngữ cảnh gameplay, điều chỉnh câu ngắn gọn mà đủ nghĩa.
- Tách cue theo đoạn nói thực tế hoặc mở rộng bố cục nếu timeline cho phép.
- Nếu voice cũng được bản địa hóa, tạo **cue timing riêng theo Locale/audio asset** khi cần, không tái sử dụng mù quáng timecodes của bản gốc.
- Cung cấp lịch sử hội thoại/log để đọc lại khi gameplay cho phép, thay vì chỉ cố giữ mọi caption trên màn hình quá lâu.

## 7. Unity Localization và TextMeshPro: phân chia trách nhiệm

Trong một dự án dùng **Unity Localization package**, thường có **String Table Collection**, một hoặc nhiều **Locales**, và các entry định danh bởi key. `LocalizedString` cho phép tham chiếu entry để nhận giá trị theo Locale hiện hành; API sự kiện `StringChanged` có thể giúp cập nhật khi Locale thay đổi.

| Thành phần | Trách nhiệm |
| --- | --- |
| **String Table** | Lưu speaker name, subtitle line và caption text theo Locale. |
| **LocalizedString** | Tham chiếu key, yêu cầu/cập nhật nội dung theo Locale. |
| **Cue director** | Phát cue start/end theo timeline, ưu tiên, pause/seek, queue. |
| **SubtitlePresenter** | Hiển thị speaker và body đã được dịch, áp font/size/background/safe area. |
| **Accessibility settings** | Quyết định chế độ hiển thị, cỡ chữ và panel opacity. |
| **Audio dialogue player** | Phát voice clip đúng ngôn ngữ/giọng và báo actual playback state. |

**Quan trọng:** phụ đề và voice có thể được đặt ở **hai Locale hoặc ngôn ngữ khác nhau**. `SelectedLocale` toàn ứng dụng là thiết kế đơn giản; nếu sản phẩm cho chọn subtitle language độc lập, cần một lớp **locale context** riêng cho subtitle thay vì mọi `LocalizedString` đều lấy ngôn ngữ UI hiện hành.

### Tạo bảng nội dung thử

| Key | vi | en |
| --- | --- | --- |
| `speaker.engineer` | Kỹ sư | Engineer |
| `dlg.engineer.north_gate_01` | Cửa phía bắc sắp đóng! | The north gate is closing! |
| `caption.metal_impact.behind` | [Tiếng kim loại va mạnh phía sau] | [Loud metal impact behind you] |
| `ui.accessibility.subtitles` | Phụ đề | Subtitles |
| `ui.accessibility.voice_volume` | Âm lượng thoại | Voice volume |

Mỗi bản dịch phải được kiểm tra với **context**, ảnh màn hình, speaker, vị trí trong câu chuyện và chiều dài hiển thị. Đừng đưa cho người dịch một chuỗi `"Close!"` không biết là nút “Đóng” hay lời thoại “Đóng cửa!”.

## 8. Ví dụ C#: SubtitlePresenter không tự đoán thời gian audio

Tạo một Canvas UI chứa panel nền, `TMP_Text` cho tên người nói và `TMP_Text` cho nội dung. Presenter dưới đây nhận **chuỗi đã bản địa hóa**, không lưu hardcoded text và không tự quyết khi nào câu thoại kết thúc.

### `SubtitlePresenter.cs`

```csharp
using TMPro;
using UnityEngine;

public sealed class SubtitlePresenter : MonoBehaviour
{
    [SerializeField] private CanvasGroup subtitlePanel;
    [SerializeField] private TMP_Text speakerLabel;
    [SerializeField] private TMP_Text bodyLabel;

    private void Awake()
    {
        Hide();
    }

    public void Show(string localizedSpeaker, string localizedBody)
    {
        if (subtitlePanel == null || bodyLabel == null)
            return;

        bool hasSpeaker =
            !string.IsNullOrWhiteSpace(localizedSpeaker);

        if (speakerLabel != null)
        {
            speakerLabel.text = localizedSpeaker ?? string.Empty;
            speakerLabel.gameObject.SetActive(hasSpeaker);
        }

        bodyLabel.text = localizedBody ?? string.Empty;
        subtitlePanel.alpha = 1f;

        // Panel đọc thông tin không chặn tương tác gameplay.
        subtitlePanel.interactable = false;
        subtitlePanel.blocksRaycasts = false;
    }

    public void Hide()
    {
        if (subtitlePanel != null)
        {
            subtitlePanel.alpha = 0f;
            subtitlePanel.interactable = false;
            subtitlePanel.blocksRaycasts = false;
        }
    }
}
```

**Sử dụng:** `DialogueDirector` xác định cue hợp lệ tại thời gian playback và gọi `Show(localizedSpeaker, localizedBody)`; khi cue kết thúc, skip hoặc Scene unload, director gọi `Hide()`. Đổi Locale khi cue còn active thì lớp Localization phải cấp lại chuỗi mới và gọi Show, không phụ thuộc vào việc Gameplay Update tự xây string mỗi frame.

**Giới hạn chủ ý:** đây là presenter **một cue tại một thời điểm**. Khi nhiều người nói đồng thời, phải có scheduler quyết định queue/priority hoặc các panel song song. Gọi `Show` theo thứ tự mạng nhận được mà không điều phối sẽ làm nội dung quan trọng bị mất.

### 8.1. Chú thích âm thanh cần phân biệt kiểu cue

Caption về tiếng động có thể không có người nói. Khi đó `localizedSpeaker` rỗng; body có thể là `[Tiếng cửa sập đóng ở bên trái]`. Nên dùng **dấu ngoặc/kiểu chữ và ký hiệu nhất quán** theo quy ước đã kiểm thử; không dùng duy nhất màu đỏ cho “nguy hiểm” mà thiếu từ hoặc biểu tượng.

### 8.2. UI và screen reader

TextMeshPro hiển thị text lên màn hình **không tự bảo đảm hỗ trợ screen reader của hệ điều hành**. Nếu sản phẩm đặt yêu cầu đọc màn hình hoặc điều hướng bằng công nghệ hỗ trợ, phải kiểm tra SDK/plugin/đường accessibility cụ thể trên nền tảng và cung cấp semantic labels/focus order phù hợp. Không coi hiển thị phụ đề là đã giải quyết toàn bộ yêu cầu accessibility.

## 9. Ví dụ C#: kết nối String Table với cue đang hiển thị

Ví dụ này **cần Unity Localization package** và TextMeshPro đã được cài trong project. Gán hai `LocalizedString` từ Inspector cho một cue, rồi dùng sự kiện `StringChanged` để nhận giá trị ban đầu hoặc khi Locale đổi. Controller timeline gọi `BeginCue` và `EndCue`.

### `LocalizedSubtitleCueBinder.cs`

```csharp
using UnityEngine;
using UnityEngine.Localization;

public sealed class LocalizedSubtitleCueBinder : MonoBehaviour
{
    [SerializeField] private SubtitlePresenter presenter;
    [SerializeField] private LocalizedString speakerName;
    [SerializeField] private LocalizedString subtitleLine;

    private string currentSpeaker = string.Empty;
    private string currentLine = string.Empty;
    private bool cueActive;

    private void OnEnable()
    {
        if (speakerName != null)
            speakerName.StringChanged += OnSpeakerChanged;

        if (subtitleLine != null)
            subtitleLine.StringChanged += OnLineChanged;
    }

    private void OnDisable()
    {
        if (speakerName != null)
            speakerName.StringChanged -= OnSpeakerChanged;

        if (subtitleLine != null)
            subtitleLine.StringChanged -= OnLineChanged;

        EndCue();
    }

    public void BeginCue()
    {
        cueActive = true;
        Refresh();
    }

    public void EndCue()
    {
        cueActive = false;
        if (presenter != null)
            presenter.Hide();
    }

    private void OnSpeakerChanged(string value)
    {
        currentSpeaker = value ?? string.Empty;
        Refresh();
    }

    private void OnLineChanged(string value)
    {
        currentLine = value ?? string.Empty;
        Refresh();
    }

    private void Refresh()
    {
        if (!cueActive || presenter == null)
            return;

        // Đừng hiện một line rỗng khi bảng dịch đang tải.
        if (string.IsNullOrEmpty(currentLine))
            return;

        presenter.Show(currentSpeaker, currentLine);
    }
}
```

**Ý nghĩa:**

- `StringChanged` xử lý nội dung theo Locale thay vì code lấy text mới trong mọi `Update`.
- `BeginCue/EndCue` do Timeline/audio owner quyết định. Một binder chỉ đại diện **một cue đang được kết nối**, không thay thế hàng đợi nhiều cue.
- Nếu đổi cue ID trên cùng binder ở runtime, cần có code chuyển `LocalizedString.TableReference/TableEntryReference` và phòng **kết quả tải bất đồng bộ của cue cũ** ghi đè cue mới. Mẫu này cố ý dùng tham chiếu entry ổn định được gán trong Inspector.
- Không nhầm `LocalizedString` với file voice. Đổi subtitle Locale không tự thay AudioClip đang phát hoặc thay timing voice.
- Với bản địa hóa RTL/complex scripts, cần bộ font, fallback và hệ xử lý shaping/bidi phù hợp. Không suy Unity/TMP ở mọi phiên bản tự xử lý đầy đủ mọi hệ chữ.

## 10. Thiết kế âm thanh có khả năng điều chỉnh theo nhóm

Một slider Master duy nhất không đủ khi người chơi muốn **nghe thoại rõ hơn mà giảm nhạc**. Hệ âm thanh cần phân tuyến `AudioSource` vào `AudioMixerGroup` theo vai trò:

```text
AudioMixer (Output)
└── Master
    ├── Music           (nhạc nền, nhạc combat)
    ├── SFX             (va chạm, robot, cửa, UI click)
    ├── Voice           (lời thoại, radio, narrative VO)
    └── Ambience        (gió, máy móc, tiếng nền)
```

Mỗi group có thể expose parameter volume tương ứng trong AudioMixer. Gợi ý tên ổn định (do project tự tạo và gán):

| Mixer group | Exposed parameter | Nơi phát |
| --- | --- | --- |
| Master | `MasterVolumeDb` | Tổng output của Mixer. |
| Music | `MusicVolumeDb` | AudioSource phát nhạc. |
| Voice | `VoiceVolumeDb` | AudioSource thoại, radio, cutscene. |
| SFX | `SfxVolumeDb` | Âm hành động, combat, UI SFX nếu không tách riêng. |
| Ambience | `AmbienceVolumeDb` | Nền môi trường và tiếng cảnh. |

### Kiểm tra routing trước khi viết slider

1. Tạo AudioMixer và các groups.
2. Ở mỗi group, **Expose Volume parameter** và đặt tên được code tham chiếu chính xác.
3. Gán `AudioSource.outputAudioMixerGroup` cho đúng nhóm; AudioSource không route tới mixer đó sẽ **không chịu tác động từ slider**.
4. Phân biệt Voice và SFX; nếu toàn bộ tiếng thoại bị route vào SFX, slider Voice không làm gì.
5. Test với **Mixer Master, Unity AudioListener và volume phần cứng OS**; đây là các mức điều chỉnh khác nhau, không nên trộn thành một setting không thể giải thích.

### Cẩn trọng với spatial audio

Âm thanh 3D có attenuation theo khoảng cách và spatialization; slider group điều chỉnh **mức tín hiệu chung**, không thay logic âm nguồn, doppler hoặc khả năng định hướng. Với cảnh báo quan trọng, caption/hình ảnh cần giữ ý nghĩa khi nguồn ở ngoài màn hình hoặc âm bị che/mute.

## 11. Slider 0–100% và đơn vị decibel

`AudioMixer.SetFloat` thường nhận volume parameter theo **dB** khi bạn expose Group Volume. Thanh UI thường có giá trị chuẩn hóa từ **0 đến 1**. Không truyền trực tiếp `0.5` vào parameter dB rồi mong còn 50% âm lượng: `+0.5 dB` gần như không giảm mức tín hiệu.

Để ánh xạ **normalized amplitude** sang dB:

```text
dB = 20 × log10(max(level, 0.0001))

level = 1.00 ->   0.00 dB
level = 0.50 ->  -6.02 dB
level = 0.10 -> -20.00 dB
level = 0.01 -> -40.00 dB
level = 0.00 -> -80.00 dB (ngưỡng thực tế cho mute)
```

`0` được clamp trước `log10` để tránh log(0). Mức `-80 dB` là ngưỡng rất nhỏ và thường được mixer xem là **im lặng thực dụng** trong UI; về toán học nó tương đương amplitude `0.0001`, **không nhất thiết là digital zero tuyệt đối** trong mọi đường xử lý. Nếu dự án đòi mute tuyệt đối hoặc có mixing phức tạp, thiết kế trạng thái mute riêng và kiểm thử trên thiết bị.

**Khác biệt quan trọng:** slider amplitude tuyến tính **không mang lại cảm giác loudness tuyến tính** theo tâm lý âm học. Dự án có thể thiết kế đường cong khác cho cảm giác tăng âm tự nhiên hơn, nhưng phải nhất quán giữa UI, công thức, hiển thị % và giá trị lưu.

### Khi nhiều group cùng giảm

Giả sử Master = 50% (`-6,02 dB`) và Voice = 50% (`-6,02 dB`) trên hệ hierarchy thường gặp: mức suy giảm hiệu dụng của đường Voice có thể cộng theo dB thành khoảng **-12,04 dB** so với nguồn trước mixer (chưa tính các mức nguồn/effects khác). Nếu người chơi nói “thoại quá nhỏ”, đừng chỉ kiểm tra slider Voice mà quên Master và routing.

## 12. Ví dụ C#: một Component cho mỗi bus âm thanh

Gắn `MixerBusVolumeSetting` lên mỗi slider, mỗi instance cấu hình khác `exposedParameter` và `playerPrefsKey`. Mẫu dùng một mixer chung nhưng các bus khác nhau; **không ghi PlayerPrefs.Save xuống disk sau từng lần kéo slider**.

### `MixerBusVolumeSetting.cs`

```csharp
using UnityEngine;
using UnityEngine.Audio;
using UnityEngine.UI;

public sealed class MixerBusVolumeSetting : MonoBehaviour
{
    [SerializeField] private AudioMixer mixer;
    [SerializeField] private Slider slider;
    [SerializeField] private string exposedParameter = "VoiceVolumeDb";
    [SerializeField] private string playerPrefsKey = "Audio.Voice";
    [SerializeField, Range(0f, 1f)] private float defaultLevel = 1f;

    private const float MinLevelForLog = 0.0001f;
    private bool isDirty;
    private bool hasWarned;

    private void OnEnable()
    {
        if (slider == null || mixer == null)
        {
            Debug.LogWarning("Thiếu Slider hoặc AudioMixer.", this);
            return;
        }

        slider.minValue = 0f;
        slider.maxValue = 1f;
        slider.wholeNumbers = false;

        float saved = PlayerPrefs.GetFloat(
            playerPrefsKey, defaultLevel);
        float level = Mathf.Clamp01(saved);

        slider.SetValueWithoutNotify(level);
        ApplyToMixer(level);
        slider.onValueChanged.AddListener(OnSliderChanged);
    }

    private void OnDisable()
    {
        if (slider != null)
            slider.onValueChanged.RemoveListener(OnSliderChanged);
        FlushPreferences();
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused)
            FlushPreferences();
    }

    private void OnApplicationQuit()
    {
        FlushPreferences();
    }

    private void OnSliderChanged(float level)
    {
        level = Mathf.Clamp01(level);
        ApplyToMixer(level);
        PlayerPrefs.SetFloat(playerPrefsKey, level);
        isDirty = true;
    }

    private void ApplyToMixer(float level)
    {
        float decibels =
            20f * Mathf.Log10(Mathf.Max(MinLevelForLog, level));

        if (!mixer.SetFloat(exposedParameter, decibels) &&
            !hasWarned)
        {
            Debug.LogWarning(
                $"AudioMixer chưa expose parameter: " +
                exposedParameter, this);
            hasWarned = true;
        }
    }

    private void FlushPreferences()
    {
        if (!isDirty) return;
        PlayerPrefs.Save();
        isDirty = false;
    }
}
```

### Cách gắn vào Options Scene

1. Tạo ít nhất các sliders **Master**, **Music**, **Voice**, **SFX** (Ambience là tùy nhu cầu sản phẩm).
2. Mỗi Slider có một component `MixerBusVolumeSetting` và cùng một AudioMixer asset.
3. Gán tên exposed parameter **đúng chính tả**: `MasterVolumeDb`, `MusicVolumeDb`, `VoiceVolumeDb`, `SfxVolumeDb`.
4. Dùng các `playerPrefsKey` **khác nhau**: `Audio.Master`, `Audio.Music`, `Audio.Voice` và `Audio.SFX`; tránh bốn slider ghi đè một key.
5. Mở Options lần đầu, kéo slider Voice về 0 rồi phát một thoại thử; nhạc vẫn nghe được nếu routing đúng và Master còn bật.
6. Đóng/mở Options, tạm dừng và chạy lại Player để kiểm tra lựa chọn được giữ.

**Giới hạn và trách nhiệm:**

- `PlayerPrefs` phù hợp lưu cấu hình đơn giản, **không phải kho dữ liệu nhạy cảm hoặc an toàn chống sửa đổi**.
- `OnApplicationQuit` và pause callbacks không được đảm bảo xảy ra trong mọi kiểu app termination; lưu ở điểm người dùng hoàn tất lựa chọn hoặc Scene/app lifecycle phù hợp để giảm rủi ro mất cấu hình.
- `AudioMixer.SetFloat` có thể không tác động nếu parameter không được expose hoặc mixer chưa khả dụng; kiểm tra return value/log.
- Việc điều khiển parameter **exposed** bằng code có thể ảnh hưởng cách **AudioMixer Snapshots** điều khiển cùng parameter. Nếu game dùng snapshot cho combat/menu/pause, hãy thiết kế thứ tự phối hợp user volume và mix changes, hoặc tách bus/gain stage để chúng không tranh quyền.
- `OnEnable` sẽ áp lại giá trị khi mở Options. Nếu game có cài đặt âm lượng trong persistent settings manager, chọn một **nguồn sở hữu giá trị duy nhất** để tránh component khác ghi đè.
- Chú ý mức thay đổi âm lượng lớn có thể khó chịu: cung cấp khoảng điều chỉnh mượt, kiểm thử cùng tai nghe và không phát sample thử quá to khi người chơi đang giảm volume.

## 13. Mute, tắt tiếng thoại và nội dung vẫn phải tiếp cận được

Một nút `Mute` chỉ hạ audio không đồng nghĩa phụ đề tự bật. Nên đặt **trạng thái audio** và **trạng thái captions** độc lập:

| Tùy chọn | Tác động | Không nên tác động |
| --- | --- | --- |
| **Mute all audio** | Mức phát output gần im lặng theo policy | Không xóa dialogue/subtitle/caption events hay gameplay state. |
| **Voice volume = 0** | Không nghe thoại | Không xóa bản dịch thoại đang hiển thị hoặc ẩn nút replay dialogue. |
| **Music volume = 0** | Không phát nhạc ra output theo mức group | Không chặn cue nhạc có ý nghĩa gameplay nếu game cần thông tin thay thế. |
| **Captions = Off** | Ẩn caption không bắt buộc theo lựa chọn | Không bỏ telegraph trực quan thiết yếu mà gameplay đã thiết kế. |
| **Haptics = Off** | Không gọi phản hồi rung | Không bỏ cảnh báo nếu đó là kênh duy nhất còn lại. |

**Tình huống cần phân biệt:** nếu người chơi chủ động tắt phụ đề, game vẫn có thể đảm bảo chỉ dẫn gameplay bằng HUD/object state; không nên tự bật lại phụ đề mỗi khi Voice = 0 nếu không thông báo và không tôn trọng lựa chọn. Có thể hiển thị lời gợi ý “Bạn có muốn bật phụ đề?” khi thiết lập âm lượng thấp, nhưng người dùng quyết định.

### Phát hiện âm thanh bị tắt bởi phần cứng/OS

Ứng dụng không nên dựa vào khả năng đọc “âm lượng hệ điều hành đang bằng 0” như một điều kiện bắt buộc. Nhiều nền tảng không cung cấp API ổn định cho thông tin đó, hoặc quyền truy cập có giới hạn. Một thiết kế tốt **không cần biết người dùng có nghe được âm thanh hay không**: caption và visual cues có thể được bật chủ động theo tùy chọn của họ.

## 14. Phản hồi thay thế: mô tả *ý nghĩa*, không chỉ đổi định dạng

Một event gameplay nên được phát từ **nguồn nghiệp vụ duy nhất**. Ví dụ cửa sắp đóng:

```text
DoorController -> GateClosingSoon(eventId, worldPosition, secondsLeft)
  -> Audio: warning bell / metallic motor
  -> Text: "[Chuông báo: cửa phía bắc sắp đóng]"
  -> Visual: icon cửa + timer + viền rõ
  -> Haptic: pulse ngắn tùy người dùng và thiết bị
```

Nếu VisualCue chỉ nhấp nháy đỏ không kèm hình hoặc từ, người chơi có khó khăn phân biệt màu hoặc giảm hiệu ứng nhấp nháy sẽ không nhận đủ thông tin. Nếu Haptic chỉ rung mà không có mô tả, người dùng không có tay cầm phù hợp sẽ bị loại khỏi cơ chế.

### 14.1. Các mẫu thay thế phù hợp

| Tín hiệu gốc | Phản hồi bổ sung | Điều cần giữ |
| --- | --- | --- |
| Tiếng bước chân phía sau | Caption định hướng hoặc chỉ báo vị trí tương đối khi âm thanh đủ cho người nghe định hướng | Không tiết lộ mục tiêu vượt quá thông tin âm học. |
| Tiếng chuông trước khi hết thời gian | Timer/biểu tượng rõ với text “Cửa sắp đóng” | Khoảng thời gian cảnh báo tương đương. |
| Tiếng bắn trúng / parry thành công | Icon trạng thái + animation nhẹ + âm thanh tùy chọn | Có thể phân biệt success/failure không chỉ bằng màu. |
| Thiết bị hoàn tất tương tác | Text “Đã kích hoạt” + icon và rung tùy chọn | Không chỉ rung vì một số controller không hỗ trợ. |
| Radio từ NPC ngoài màn | Speaker label + line + optional directional indicator | Ai nói, nội dung và thời gian tương ứng. |
| Giai điệu giải đố | Visual beat/timer hoặc biểu đồ nhịp theo thiết kế | Không đòi người chơi phân biệt cao độ/nhịp chỉ bằng tai. |

### 14.2. Định hướng mà không gây quá tải

Một mũi tên quanh tâm màn hình có thể che mục tiêu hoặc gây khó đọc khi camera xoay nhanh. Dùng **mũi tên cạnh HUD, world marker hoặc viền hướng** tùy loại game; giới hạn số cue cùng lúc và thời gian sống. Nếu NPC phát âm ở phía trên/bên trái, chuyển vector từ World sang camera-relative direction đúng, tránh dùng tọa độ World X/Z trực tiếp cho HUD nếu camera đang xoay.

**Không nhấp nháy nhanh** như một cơ chế duy nhất; với tuỳ chọn reduced motion, có thể dùng icon tĩnh, chuyển opacity nhẹ hoặc text rõ. Việc dùng hiệu ứng sáng nháy để báo nguy hiểm còn phải được đánh giá theo chính sách tránh kích thích thị giác của dự án.

## 15. Ví dụ C#: router cho visual cue và haptic tùy chọn

Mẫu sau nhận **thông điệp đã được bản địa hóa** từ gameplay và hiển thị icon + text; thời gian hiển thị của visual cue ngắn dùng realtime để không biến mất vì `Time.timeScale = 0` trong menu. Với cue gắn Timeline/audio pause, hãy dùng **director riêng** và gọi `ClearCue()` theo đồng hồ của nó như ở phần phụ đề.

Một hệ haptics phụ thuộc vào device và package đang dùng. Vì thế lớp mẫu chỉ định nghĩa **interface adapter**; nó không khẳng định mọi tay cầm có motor, không gọi API rung trên thiết bị không hỗ trợ và cho phép người dùng tắt rung hoàn toàn.

### `AccessibleFeedbackPresenter.cs`

```csharp
using System.Collections;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public enum AccessibleCueKind
{
    Threat,
    Objective,
    Interaction
}

public interface IAccessibilityHaptics
{
    // Implementation riêng cho Input System/thiết bị cần
    // kiểm tra có haptics và luôn dừng motor khi kết thúc.
    void TryPlayCue(AccessibleCueKind kind);
}

public sealed class AccessibleFeedbackPresenter : MonoBehaviour
{
    [SerializeField] private CanvasGroup cuePanel;
    [SerializeField] private TMP_Text cueText;
    [SerializeField] private Image cueIcon;
    [SerializeField] private Sprite threatIcon;
    [SerializeField] private Sprite objectiveIcon;
    [SerializeField] private Sprite interactionIcon;
    [SerializeField] private MonoBehaviour hapticsAdapter;

    [SerializeField] private bool showVisualCues = true;
    [SerializeField] private bool allowHaptics = true;

    private IAccessibilityHaptics haptics;
    private Coroutine hideCoroutine;

    private void Awake()
    {
        haptics = hapticsAdapter as IAccessibilityHaptics;
        HidePanel();
    }

    public void Configure(bool visuals, bool hapticsEnabled)
    {
        showVisualCues = visuals;
        allowHaptics = hapticsEnabled;
        if (!showVisualCues)
            ClearCue();
    }

    public void Notify(
        AccessibleCueKind kind,
        string localizedDescription,
        float visibleSeconds = 2.5f)
    {
        if (allowHaptics && haptics != null)
            haptics.TryPlayCue(kind);

        if (!showVisualCues || cuePanel == null ||
            cueText == null) return;

        if (hideCoroutine != null)
        {
            StopCoroutine(hideCoroutine);
            hideCoroutine = null;
        }

        cueText.text = localizedDescription ?? string.Empty;

        if (cueIcon != null)
        {
            cueIcon.sprite = kind == AccessibleCueKind.Threat
                ? threatIcon
                : kind == AccessibleCueKind.Objective
                    ? objectiveIcon : interactionIcon;
            cueIcon.enabled = cueIcon.sprite != null;
        }

        cuePanel.alpha = 1f;
        cuePanel.interactable = false;
        cuePanel.blocksRaycasts = false;

        if (visibleSeconds > 0f)
            hideCoroutine = StartCoroutine(
                HideAfterRealtime(visibleSeconds));
    }

    private IEnumerator HideAfterRealtime(float seconds)
    {
        yield return new WaitForSecondsRealtime(seconds);
        hideCoroutine = null;
        HidePanel();
    }

    public void ClearCue()
    {
        if (hideCoroutine != null)
        {
            StopCoroutine(hideCoroutine);
            hideCoroutine = null;
        }
        HidePanel();
    }

    private void OnDisable()
    {
        ClearCue();
    }

    private void HidePanel()
    {
        if (cuePanel == null) return;
        cuePanel.alpha = 0f;
        cuePanel.interactable = false;
        cuePanel.blocksRaycasts = false;
    }
}
```

**Dùng như sau:** cửa cảnh báo gửi `Notify(AccessibleCueKind.Threat, localizedMessage, 3f)`; adapter âm thanh cũng phát tiếng chuông từ cùng gameplay event. Các event cần xếp hàng hoặc có mức ưu tiên phải đi qua một **Cue Coordinator** trước khi gọi presenter một-slot này, nếu không thông báo sau sẽ thay thông báo trước.

**Để thực hiện rung thật**, tạo một `MonoBehaviour` adapter hiện thực `IAccessibilityHaptics` và gắn vào `hapticsAdapter`. Adapter cần xác định **thiết bị hiện có**, mức cường độ người dùng chọn, hỗ trợ haptics, cách dừng rung khi controller disconnect/Scene unload và package API tương ứng. Không gọi rung liên tục mỗi `Update`, không giữ motor hoạt động vô hạn và không coi `InputSystem` là dependency bắt buộc của bài.

**Điều cần cải tiến trong sản phẩm:** mẫu minh họa dùng một panel, nên khi nhiều threat liên tiếp đến nhanh nó sẽ chỉ giữ cue cuối. Hệ thực tế nên có **priority, cooldown/dedup theo event ID, queue, giới hạn tốc độ và phương án bố cục**; riêng hazard telegraph quan trọng nên nằm cả trong World state, không chỉ một toast tự ẩn sau 2,5 giây.

## 16. Cài đặt tiếp cận phải có một owner và tồn tại giữa các Scene

Một Options menu được Destroy khi chuyển sang gameplay không có nghĩa mọi tùy chọn biến mất. Cần một hệ cấu hình phiên chơi, ví dụ `AccessibilitySettingsService`, làm nguồn dữ liệu cho:

```text
AccessibilityPreferences (persisted)
  - subtitleMode: Off / Dialogue / DialogueAndSounds
  - subtitleSize: Small / Standard / Large / ExtraLarge
  - subtitleBackgroundOpacity: 0..1
  - subtitleLocale: lựa chọn hoặc follow UI
  - master/music/voice/sfx/ambience: 0..1
  - visualCues: On/Off (nhưng core gameplay telegraph vẫn có)
  - haptics: On/Off + intensity nếu phù hợp
  - reduceMotion: On/Off
  - color-independent status indicators: On/Off hoặc always-on
```

**Không để từng màn hình tự đọc PlayerPrefs khác nhau** rồi mỗi màn hình ghi đè mixer, font hoặc caption mode. Một manager chịu trách nhiệm đọc/migrate/save, phát `SettingsChanged`; subtitle presenter, audio bus controller và feedback router subscribe theo lifecycle.

### Một thay đổi cài đặt có thể chạm nhiều hệ

Khi người dùng chọn “Text size: Large”:

1. Update setting trong manager.
2. Subtitle UI áp style/font size và layout responsive.
3. Kiểm tra safe area và vùng HUD đang bị chiếm.
4. Duy trì cue hiện tại: không reset đồng hồ audio hoặc phát lại SFX.
5. Lưu setting ở mốc hợp lý, có cách quay về mặc định.

Đổi ngôn ngữ phụ đề có thể kích hoạt load String Table và font fallback; test bất đồng bộ để tránh text trống, sai glyph hoặc nội dung cue cũ đè cue mới.

### Lưu trữ và quyền riêng tư

Âm lượng, kích cỡ chữ và caption mode là sở thích trải nghiệm, có thể lưu bằng PlayerPrefs hoặc profile settings. Không cần thu thập dữ liệu nhạy cảm về tình trạng thính giác, khuyết tật hoặc sức khỏe để bật tùy chọn tiếp cận. Thiết kế giao diện theo nhu cầu sử dụng, không yêu cầu người chơi “khai báo lý do”.

## 17. Audio, voice và subtitles khi thay đổi Scene/Prefab

Trong một game Unity lớn, người chơi có thể skip cutscene, chuyển Scene additive, chết/respawn, mở Options giữa thoại hoặc nghe radio từ object pooled. Các hệ phải quản lý vòng đời rõ:

| Trường hợp | Owner phải làm gì? |
| --- | --- |
| Dialogue Prefab bị Destroy | Dừng audio nếu thuộc Prefab, hủy cue và gỡ event handlers. |
| AudioSource từ pool được tái sử dụng | Tăng cue/session generation, bỏ callback/timer cũ, không hiện thoại của instance trước. |
| Scene additive unload | Hủy cue của Scene đó; persistent UI chỉ giữ những cue còn owner. |
| Player chuyển Locale | Refresh caption hiện hành theo lựa chọn; không nhân đôi audio hoặc tạo bản dịch từ chuỗi cũ. |
| Voice Clip chưa load | Dời start cue theo actual playback hoặc trạng thái đã được xác nhận. |
| App pause/resume | Subtitle clock và audio playback tiếp tục đúng trạng thái; không để hide timer realtime chạy riêng khi không phù hợp. |
| Mixer snapshot combat/menu | Thay routing/attenuation theo mix policy, vẫn tôn trọng user volume. |
| UI/HUD prefab đổi Canvas scale | Caption nằm trong safe area, không che button chiến đấu. |

Một **stable cue ID + session/epoch** giúp callback bất đồng bộ cũ không hiển thị sau Scene reload. Nếu chỉ dùng coroutine gọi `Hide` sau 2 giây, coroutine của cue trước có thể tắt cue mới; cần cancel coroutine hoặc token/version khi đổi cue. Mã `AccessibleFeedbackPresenter` đã dừng coroutine cũ khi thông báo mới đến, còn phụ đề thoại dùng owner thời gian rõ ràng.

## 18. Thiết kế QA: kiểm thử không nghe tiếng trước khi đo hiệu năng

Khả năng tiếp cận phải được kiểm thử trong **trạng thái thực tế của người chơi**, không chỉ kiểm tra một checkbox trong Options.

### Ma trận kiểm thử phụ đề, âm lượng và phản hồi thay thế

| Mã | Tình huống | Dấu hiệu PASS |
| --- | --- | --- |
| A01 | Tắt hết audio, bật Dialogue captions | Lời thoại cần thiết vẫn đọc được, tiến trình gameplay không phụ thuộc âm thanh. |
| A02 | Bật Dialogue + Important Sounds | Tiếng chuông/cửa/robot quan trọng được chú thích đúng nghĩa và hướng khi phù hợp. |
| A03 | Chỉ bật Dialogue, không bật non-speech captions | Thoại còn, caption môi trường tuân thủ tùy chọn; telegraph cốt lõi không mất. |
| A04 | Đổi Locale vi ↔ en khi cue đang hiện | Text cập nhật theo policy, không hiện key thô hoặc dòng cũ sai session. |
| A05 | Bản dịch tiếng Việt dài hơn tiếng Anh | Không tràn/đè HUD, đủ thời gian theo QA, dấu tiếng Việt hiển thị đúng. |
| A06 | Locale RTL/CJK nếu nằm trong phạm vi hỗ trợ | Font, shaping, line break và bố cục đúng qua plugin/hệ đã chọn. |
| A07 | Subtitle size lớn và UI scale cao | Chữ đọc được, safe area/collision UI được xử lý. |
| A08 | Hai NPC nói gần đồng thời | Có policy ưu tiên/queue, tên người nói không nhầm. |
| A09 | Pause rồi resume cutscene tại giữa cue | Subtitle giữ đồng bộ với audio, không hết hạn riêng khi pause. |
| A10 | Seek/skip cutscene | Cue cũ được flush, không kéo dài sang Scene sau. |
| A11 | Kéo Music về 0, Voice còn 100% | Nhạc hạ rõ; thoại không mất do routing sai. |
| A12 | Kéo Voice về 0, SFX còn 100% | Chỉ thoại hạ; captions vẫn chạy. |
| A13 | Master 50%, Voice 50% | AudioMixer nhận giá trị gần -6,02 dB mỗi bus, không truyền 0,5 dB. |
| A14 | Mute/unmute liên tục và khởi động lại | Không phát sample đột ngột quá to, mức lưu/khôi phục đúng. |
| A15 | AudioMixer parameter bị đặt sai tên (test lỗi) | Có cảnh báo và QA phát hiện slider không có tác dụng. |
| A16 | Dùng snapshot chuyển Menu → Combat | Mix logic vẫn giữ user volume theo chính sách. |
| A17 | Không có gamepad/haptic device | Visual/text vẫn hoạt động, không lỗi API rung. |
| A18 | Haptics Off hoặc controller disconnect giữa cue | Không rung tiếp, thông tin cảnh báo vẫn đủ. |
| A19 | Reduced Motion và chỉ báo nguy hiểm | Không buộc nháy sáng; icon/text/hình tĩnh vẫn nhận ra. |
| A20 | Player build mobile/desktop, Safe Area và tỉ lệ rộng | Caption không che nút, text sắc nét và hỗ trợ input. |
| A21 | 20 phút gameplay nhiều SFX/captions | Không tạo GC/log spike đáng kể, queue không tăng vô hạn. |
| A22 | Scene unload/reload, AudioSource pool | Không còn subtitle, event hay callback của phiên cũ. |

Mỗi ca cần lưu **build ID, Unity/Localization/TMP versions, Locale, caption mode, audio mixer routing, thiết bị/output, scene, kết quả thực tế và ảnh/video khi cần**. Nếu thiếu thiết bị hoặc Locale chưa được hỗ trợ, ghi `N/A` có lý do thay vì tự coi PASS.

### Kiểm thử bằng cách “khóa từng kênh”

Một bài thử hữu ích là **tắt từng kênh một**:

1. Không nghe audio: có thể qua cửa và tránh hazard nhờ chữ/hình không?
2. Không dùng rung: có thể nhận biết combat/interaction state không?
3. Giảm saturation hoặc dùng simulated color vision differences: có còn phân biệt trạng thái bằng shape/text không?
4. Tắt captions theo lựa chọn người chơi: gameplay telegraph cơ bản còn không, và Options có dễ tìm lại không?
5. Chỉ dùng controller/keyboard: có thể vào Options, điều chỉnh slider và quay lại gameplay không?

Đừng gọi mô phỏng màu hoặc “tắt loa” là bằng chứng đầy đủ thay cho **kiểm thử với người dùng có nhu cầu khác nhau**. Đây là vòng kiểm thử kỹ thuật; QA trải nghiệm phải bao gồm phản hồi thực tế và tôn trọng lựa chọn cá nhân.

## 19. Đo hiệu năng và giới hạn tài nguyên

Một hệ tiếp cận không nhất thiết nặng, nhưng triển khai chưa tốt có thể gây spike:

- **Không rebuild TMP text mỗi `Update`** nếu nội dung không thay đổi; cập nhật theo cue/localization/settings event.
- Không liên tục `FindObjectOfType` tìm subtitle presenter cho mọi SFX; dùng reference do manager/factory cấp.
- Font fallback/atlas có chi phí memory; kiểm tra missing glyph khi chạy trên build, nhất là lúc load Locale đầu tiên.
- Tải Localized String Tables hoặc voice clips có thể bất đồng bộ; prewarm những nội dung cần cho cutscene gần kề khi phù hợp, giữ quyền sở hữu handle đúng.
- AudioSource pooling/voice streaming cần memory và CPU budget; đổi chất lượng âm thanh không nên làm biến mất cue/caption events.
- Visual cue animation hạn chế overdraw, Canvas rebuild và flashing; giảm animation khi người dùng chọn Reduce Motion.
- Haptic API có thể cập nhật phần cứng, không gọi liên tục nếu chỉ cần một pulse ngắn; adapter phải dừng rung đúng lifecycle.
- Với mobile/XR, kiểm tra P95 CPU/GPU frame time và frame pacing; một subtitle panel luôn trên màn hình không được khiến chữ mờ hoặc che góc nhìn quan trọng.

### Những chỉ số nên ghi

| Chỉ số | Dùng để trả lời |
| --- | --- |
| Caption latency so với cue start/end | Chữ có đến đúng lúc và hết đúng khi âm/cảnh kết thúc không? |
| Cue dropped/overwritten count | Thông tin quan trọng có mất khi nhiều sự kiện cùng lúc không? |
| Maximum visible line count / overflow | Có tràn khung ở Locale hoặc text scale lớn không? |
| Audio bus dB và routing | Slider có thật sự điều chỉnh đúng Music/SFX/Voice không? |
| GC Alloc, UI rebuild và CPU frame time | Có script/UI cập nhật quá thường xuyên không? |
| Memory after Locale switch/Scene unload | Font/voice/LocalizedString handles có bị giữ sai không? |
| User-option persistence | Thiết lập có được khôi phục đúng qua restart/resume không? |

**Lưu ý:** một caption xuất hiện trễ có thể do audio thực sự phát trễ, load asset, DSP scheduling hoặc Timeline bị pause. Đo **actual cue/audio clock**, không chỉ đo thời gian từ lúc gọi `Show` tới khi text hiển thị.

## 20. Bài tập: phòng máy, ba nhóm âm thanh và hai ngôn ngữ

**Bối cảnh:** game Unity 3D có một phòng máy với các sự kiện sau:

- Tại thời điểm audio playback `t = 0,50 s`, kỹ sư nói “Cửa phía bắc sắp đóng!” và kết thúc tại `t = 3,50 s`.
- Tiếng va kim loại phát từ **phía sau nhân vật** tại `t = 2,25 s`. Đây là cảnh báo gameplay vì robot đang đến gần.
- Một chuông báo bắt đầu tại `t = 4,00 s` và cửa khóa sau **3,00 giây**.
- AudioMixer có Master, Music, Voice, SFX; tất cả route đúng. Người chơi đặt **Master = 50%**, **Voice = 100%**, **Music = 10%**, **SFX = 50%** theo normalized amplitude.
- Gameplay render 60 FPS nhưng animation UI có thể bị pause; audio timeline không bị giả định trùng render frames.
- Một bản dịch thoại có **54 ký tự hiển thị** và chỉ được hiển thị từ `0,50` tới `2,50 s` trong một phiên bản cue sai để phục vụ bài tính; bản đúng theo audio có 3,00 giây. Đây là **hai cấu hình kiểm thử độc lập**, không cộng hai thời gian.

### Yêu cầu

1. Phân loại mỗi sự kiện là **dialogue subtitle**, **non-speech caption** hoặc **visual telegraph**. Hãy đề xuất thêm thông tin thay thế khi tắt audio.
2. Với câu 54 ký tự và thời gian 2,00 giây, tính CPS. Với thời gian 3,00 giây, CPS là bao nhiêu? Giải thích vì sao CPS chỉ là tín hiệu QA.
3. Tính dB cho bốn sliders bằng công thức `20 × log10(level)`. Master và Voice trên cùng đường thoại gây suy giảm hiệu dụng bao nhiêu dB trước các xử lý khác?
4. Khi chuyển từ Scene gameplay sang menu trong lúc thoại đang chạy, phải hủy/release những thành phần nào? Vì sao chỉ `Hide()` không đủ nếu vẫn còn event subscription cũ?
5. Với voice mute nhưng captions bật, hãy mô tả người chơi vẫn nhận cảnh báo robot và cửa khóa như thế nào.
6. Nếu AudioSource pause trong 5 giây tại `t = 1,20 s`, vì sao coroutine `WaitForSecondsRealtime(3)` để hide subtitle có thể sai? Chọn một clock owner phù hợp.
7. Đề xuất cách giữ tên người nói và câu thoại trong **String Tables** cho vi/en. Nếu bản dịch dài hơn, làm gì để không chèn dấu hai chấm cứng cho mọi Locale?
8. Viết sáu ca regression có: đổi Locale, text scale lớn, input controller, pause/skip, haptic không hỗ trợ và mobile Player build.

### Tự đối chiếu

- Thoại kỹ sư thuộc subtitles; va kim loại phía sau nên có **caption quan trọng** và có thể có directional visual cue; chuông/cửa khóa cần **timer/icon/state** ngoài audio.
- 54 ký tự/2 s = **27 CPS**; 54 ký tự/3 s = **18 CPS**. Chưa thể quyết định PASS chỉ bằng hai số; phải xem cách chia câu, nhịp thoại, ngôn ngữ và thử người dùng.
- Master 50% ≈ **-6,02 dB**, Voice 100% = **0 dB**, Music 10% = **-20 dB**, SFX 50% ≈ **-6,02 dB**. Đường thoại qua Voice/Master nhận khoảng **-6,02 dB** tổng suy giảm nếu không có mức/effect khác.
- Một pause audio 5 s có thể khiến realtime hide timer hết trước khi lời nói kết thúc. Director phải bám playback clock và xử lý pause/seek/skip.
- Scene unload cần dừng cue owner, unsub event, xử lý asset/AudioSource và token phiên; một binder còn đăng ký `StringChanged` có thể tiếp tục cập nhật UI đã bị thay.
- Haptic là lựa chọn bổ sung, không bắt buộc; hình ảnh/tên sự kiện phải rõ kể cả khi thiết bị không có rung.

## 21. Những hiểu nhầm cần sửa trước khi phát hành

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Đã có subtitle cho thoại là đủ accessibility âm thanh.” | Tiếng động mang thông tin cũng cần caption hoặc visual telegraph tương đương. |
| “Bản dịch chỉ cần cùng nghĩa, độ dài không quan trọng.” | Độ dài, font, thời gian và line breaks ảnh hưởng khả năng đọc. |
| “Có TextMeshPro thì screen reader chắc đọc được.” | Semantic accessibility của hệ điều hành là tích hợp riêng, cần kiểm thử. |
| “Cứ đặt WaitForSecondsRealtime theo độ dài clip là đồng bộ.” | Pause/seek/voice loading có thể khiến hai đồng hồ khác nhau. |
| “Slider 50% thì SetFloat(0.5f).” | AudioMixer group volume thường theo dB; cần đường cong chuyển đổi rõ. |
| “Tắt Voice cũng có thể tắt subtitle cho gọn.” | Audio output và thông tin qua chữ là hai lựa chọn độc lập. |
| “Haptics được mọi gamepad hỗ trợ.” | Phụ thuộc thiết bị/package và thiết lập; cần fallback. |
| “Cảnh báo màu đỏ là đủ cho mọi người.” | Thêm icon/shape/text và tránh phụ thuộc duy nhất màu sắc. |
| “Cứ bật chữ nhấp nháy để người chơi chú ý.” | Flashing có thể gây khó chịu; có cách thể hiện tĩnh và giảm chuyển động. |
| “Các Locale đều chia dòng giống tiếng Anh.” | Font, độ rộng, shaping/RTL, safe area và cách đọc khác. |
| “Phụ đề UI phải nằm ở góc dưới cố định.” | HUD, safe area, thiết bị và kích cỡ text có thể yêu cầu bố cục khác. |
| “Profile một lần trên Editor là đủ.” | Cần Player build, đa ngôn ngữ, memory/cpu/audio device thực. |

## 22. Checklist bàn giao

| Câu hỏi | Dấu hiệu hoàn thành |
| --- | --- |
| Có phân biệt subtitles và captions quan trọng không? | Dialogue, tiếng động và thông báo gameplay được phân loại. |
| Có key bản địa hóa và speaker label ổn định không? | String Table đủ Locale, tên nhân vật tách khỏi câu và UI. |
| Subtitle clock có bám actual audio/timeline không? | Pause, seek, skip, load và Scene unload không làm chữ sai thời gian. |
| UI có điều chỉnh kích cỡ và độ tương phản không? | Font fallback, background, safe area và bố cục dài được kiểm thử. |
| Mixer có routing theo Music/Voice/SFX/Master không? | AudioSource đúng group, dB mapping và mute được kiểm chứng. |
| Cài đặt được giữ mà không tranh quyền nhiều hệ không? | Một owner, prefs được lưu/khôi phục và user override được tôn trọng. |
| Gameplay cue quan trọng có kênh ngoài âm thanh không? | Có text/icon/world state tương đương; không chỉ màu hoặc haptic. |
| Haptic adapter có fallback và shutdown không? | Không lỗi khi thiếu thiết bị, không rung vô hạn khi mất focus. |
| Có xử lý overlap và lifecycle event không? | Queue/priority/token và cleanup Scene/Prefab rõ ràng. |
| Đã QA ngôn ngữ và Player build thực chưa? | Có ca vi/en và Locale khác trong scope, text scale, audio routing, P95 và memory. |

**Ghi nhớ:** một hệ phụ đề tốt không chỉ render câu chữ, mà còn **giữ đúng ngữ nghĩa, người nói, ngôn ngữ và thời điểm**. Một hệ điều chỉnh âm lượng tốt phải **tách các nhóm âm thanh**, ánh xạ slider sang mixer chính xác và giữ lựa chọn của người dùng. Phản hồi thay thế nên dựa trên **sự kiện gameplay chung**, để người chơi có thể nhận thông tin bằng chữ, hình và rung tùy khả năng thiết bị, **không bị bắt buộc phụ thuộc vào một giác quan hoặc một hiệu ứng duy nhất**. Đó là cách xây trải nghiệm Unity nhất quán, có thể kiểm thử và tôn trọng nhiều cách chơi khác nhau.
