# Tránh truyền đạt thông tin chỉ bằng màu sắc hoặc âm thanh

> **Chương:** Bản địa hóa và tiếp cận  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một nhân vật trong game Unity đứng trước hai công tắc: công tắc **đỏ** mở cửa nguy hiểm, công tắc **xanh** mở đường an toàn. Màn hình chỉ khác nhau về màu. Người chơi khó phân biệt màu đỏ–xanh hoặc đang dùng màn hình độ tương phản kém có thể chọn nhầm dù hiểu đúng luật. Trong trận, một tiếng chuông báo bom sắp nổ vang lên nhưng **không có tín hiệu trên màn hình**; người chơi tắt tiếng để chơi nơi công cộng hoặc không nghe được chuông sẽ mất thông tin quyết định.

Đây là hai trường hợp của cùng một lỗi thiết kế: **để một kênh cảm giác duy nhất gánh thông tin quan trọng**. Mục tiêu không phải xóa màu sắc và âm thanh khỏi trò chơi; chúng vẫn tạo nhịp điệu, cảm xúc, định hướng rất tốt. Mục tiêu là đưa **cùng ý nghĩa cốt lõi** đến người chơi qua **tối thiểu một cách khác**: văn bản, hình dạng, biểu tượng, vị trí, chuyển động có kiểm soát, caption, thông báo hướng nguy hiểm hoặc phản hồi điều khiển.

Bài thực hành dùng **UGUI, TextMeshPro, Unity Localization** khi có package và C# MonoBehaviour để xây màn hình trạng thái đa kênh, caption cho âm thanh gameplay và tùy chọn người dùng. Các mẫu được tổ chức để không buộc code gameplay phải hard-code câu tiếng Việt/tiếng Anh. Bài cũng phân biệt accessibility trong Unity UI với việc tự động hỗ trợ **screen reader của hệ điều hành**: thêm một TMP_Text **không** có nghĩa VoiceOver/TalkBack chắc chắn đọc được nội dung trong player.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện các tín hiệu chỉ dựa trên **màu** hoặc **âm thanh**, và đánh giá hậu quả với gameplay, UI và thông tin an toàn.
2. Thiết kế tín hiệu **có tính dư thừa có chủ đích**: màu + hình dạng/icon + chữ; âm thanh + caption/visual direction.
3. Phân biệt **phản hồi thao tác** (đã nhấn), **trạng thái đang xử lý** và **kết quả thật** (thành công/thất bại).
4. Giải thích vì sao tương phản tốt, biểu tượng có nghĩa và văn bản rõ ràng quan trọng hơn chỉ chọn palette “dành cho người mù màu”.
5. Viết một `RedundantCuePresenter` hiển thị thông tin trạng thái bằng text, icon và màu; có audio tùy chọn.
6. Viết một `GameplayCaptionBanner` hiển thị caption đã bản địa hóa kể cả khi game bị tắt tiếng, tùy chính sách cài đặt.
7. Tạo `AccessibilityOptions` lưu tùy chọn caption, tiếng báo, tương phản cao và cỡ chữ; tránh áp đặt một cấu hình duy nhất.
8. Nối **String Tables/LocalizedString** vào tín hiệu động mà không nối màu với tên trạng thái trong bản dịch.
9. Kiểm thử tình huống tắt tiếng, chỉ hiển thị grayscale, thay locale và thay thiết bị/input.
10. Đo overhead UI/GC trong Unity Profiler và đặt tiêu chí nghiệm thu dựa trên **khả năng hiểu đúng thông tin**, không chỉ FPS.

## 2. Nguyên tắc: thông điệp trước, kênh truyền sau

### 2.1. Không phải mọi hiệu ứng đều cần ba kênh

Một tiếng lá xào xạc để tạo không khí có thể chỉ là âm thanh môi trường. Nhưng nếu **tiếng lá xào xạc là dấu hiệu duy nhất cho thấy Enemy đang đến từ phía sau**, âm thanh đã trở thành thông tin gameplay quan trọng. Tương tự, màu nền màn hình có thể mang tính thẩm mỹ; màu của một đèn báo **“cửa đã khóa”** là dữ liệu tác động tới quyết định người chơi.

Hãy hỏi: *nếu tắt hoàn toàn màu sắc hoặc âm thanh, người chơi vẫn có thể hiểu và thực hiện hành động quan trọng không?*

| Tình huống | Cách truyền đơn kênh dễ lỗi | Thiết kế đa kênh có nghĩa |
| --- | --- | --- |
| Nút lưu cấu hình | Đổi nút sang xanh lá. | Biểu tượng ✓, chữ **Đã lưu**, màu hỗ trợ, âm click tùy chọn. |
| Trang bị không thể dùng | Chỉ biến biểu tượng thành xám. | Chữ **Thiếu 20 năng lượng**, icon khóa, Disabled rõ ràng. |
| Máu nhân vật thấp | Chỉ đổi thanh HP thành đỏ. | Số HP, biểu tượng cảnh báo, viền/nhịp không nhấp nháy quá mức, âm báo tùy chọn. |
| Đếm ngược bom | Chỉ có tiếng bíp nhanh dần. | Số giây còn lại, icon bom, chỉ báo vị trí/vùng nguy hiểm, âm báo. |
| Địch tấn công ngoài màn hình | Chỉ có tiếng gầm từ hướng trái. | Mũi tên trái + chữ **Địch đang tấn công bên trái**, âm 3D tùy chọn. |
| Nhiệm vụ hoàn tất | Chỉ phát jingle. | **Nhiệm vụ hoàn tất**, dấu ✓, cập nhật mục nhiệm vụ, âm jingle tùy chọn. |
| Đúng/sai trong giải đố | Chỉ tô xanh/đỏ. | Ký hiệu ✓/×, chữ **Đúng/Sai** và giải thích cụ thể. |
| Chưa thể tham gia trận | Chỉ bật tiếng từ chối. | **Phòng đã đầy**, nút Retry/Back nếu có, âm hỗ trợ. |

**Tính dư thừa không có nghĩa lặp quá nhiều chữ trên màn hình.** Một icon có hình dạng phân biệt và một nhãn ngắn có thể đủ; caption nên xuất hiện đúng lúc và đúng khu vực để tránh che giao diện chiến đấu.

### 2.2. Xây tín hiệu từ một sự kiện có ý nghĩa

```mermaid
flowchart LR
    A["Gameplay event: HealthLow, BombArmed, QuestDone"] --> B["Mức ưu tiên + thông điệp ngữ nghĩa"]
    B --> C["String Table theo locale"]
    B --> D["Icon/hình dạng/vị trí"]
    B --> E["Âm thanh tùy chọn"]
    C --> F["UI text/caption"]
    D --> G["Visual cue"]
    E --> H["Audio / haptic bổ sung"]
    F --> I["Người chơi hiểu và quyết định"]
    G --> I
    H --> I
```

Luồng tốt bắt đầu bằng **một event ngữ nghĩa**, chẳng hạn `BombCountdownStarted(remainingSeconds)` hoặc `SaveFailed(reason)`. UI, caption và audio cùng phản ánh event đó. **Đừng viết logic gameplay kiểu “nếu đổi màu sang đỏ thì phát âm thanh báo nguy hiểm”**: màu là biểu diễn, không phải source of truth.

### 2.3. Quan trọng, khẩn cấp và chỉ để trang trí

Phân loại tối thiểu:

- **Decorative:** nhạc nền, ánh sáng môi trường, hạt bụi; không nhất thiết caption từng tiếng.
- **Informational:** nhặt vật phẩm, mở khóa kỹ năng, lưu game thành công; có thể dùng toast chữ/icon.
- **Actionable/urgent:** Enemy tấn công, mất kết nối, bom sắp nổ, HP nguy kịch; cần báo ở vùng người chơi dễ nhận ra, cho biết **cần làm gì**.
- **Blocking/error:** không thể lưu, mất quyền truy cập, không đủ tài nguyên; văn bản phải nêu **lý do và đường phục hồi**, không chỉ đỏ và tiếng lỗi.

Một cảnh có mười tiếng môi trường cùng lúc không nên tạo mười caption che toàn bộ HUD. Nhưng nếu một âm thanh là **telegraph của đòn tấn công**, phải có cách thay thế đủ rõ để không làm game bất công với người chơi tắt tiếng.

## 3. Thiết kế không dựa riêng vào màu sắc

### 3.1. Màu + hình dạng + văn bản

Với trạng thái thông tin, cảnh báo và nguy hiểm:

| Mức | Màu minh họa | Ký hiệu/hình học | Văn bản có nghĩa |
| --- | --- | --- | --- |
| Thông tin | Xanh dương | Chấm tròn chứa chữ **i** | **Đã nhận bản đồ mới** |
| Cảnh báo | Vàng/cam | Tam giác có dấu **!** | **Máu còn 25%** |
| Nguy hiểm | Đỏ | Bát giác/dấu **×** hoặc icon phù hợp | **Rời khỏi vùng nổ!** |
| Thành công | Xanh lá | Dấu ✓ | **Đã lưu thành công** |
| Vô hiệu hóa | Xám | Biểu tượng khóa | **Chưa đủ cấp độ 5** |

Bảng trên là **ngữ pháp thị giác gợi ý**, không phải quy chuẩn duy nhất. Khi có nhiều icon, người chơi cần được học ý nghĩa qua ngữ cảnh, hướng dẫn hoặc nhãn. Một icon đẹp nhưng **không giải thích được** vẫn có thể khó hiểu, đặc biệt khi game có nhiều hệ thống mới.

**Không dựa vào hình dạng một mình** khi biểu tượng có thể bị thu nhỏ, mất nét hoặc mang nghĩa khác ở các nền văn hóa. Nhãn ngắn, số đếm hoặc mô tả lỗi vẫn là tầng thông tin quan trọng.

### 3.2. Dùng thông tin có thể đọc, không chỉ bar màu

Ví dụ thanh máu:

- Không tốt: màu xanh khi đầy, vàng khi thấp, đỏ khi sắp hết; không có chữ/số.
- Tốt hơn: thanh độ dài giảm + **HP 18/100** + dấu **!** khi nguy kịch + âm báo tùy chọn.
- Khi chuyển sang grayscale, **độ dài thanh và con số** vẫn phân biệt được.
- Với mục tiêu thời gian thực, tránh overlay quá lớn che Enemy/đòn đánh.

Trong puzzle nhiều nút màu, thêm **hình ký hiệu khác nhau** (tròn, tam giác, vuông) và có thể có **tên**. Không chỉ thêm một filter “color-blind mode” làm đổi palette mà giữ nguyên toàn bộ luật dựa trên màu.

### 3.3. Tương phản và môi trường động

Văn bản UI nên có độ tương phản đủ cao so với **nền thực sự phía sau**. Nếu panel bán trong suốt đặt lên cảnh rừng sáng/tối thay đổi, kiểm tra cả những góc camera có tương phản kém nhất. Có thể tăng độ đục nền, thêm stroke/outline hợp lý hoặc đặt nhãn trên panel rõ.

Các ngưỡng tương phản như **4,5:1 với chữ thường** và **3:1 với chữ lớn** hay xuất hiện trong hướng dẫn cho nội dung số; có thể dùng làm **mốc thiết kế tham khảo** khi đo màu chữ/nền theo quy tắc tương phản tương ứng. Chúng **không tự động chứng nhận accessibility** cho gameplay XR/VR/TV/mobile có shader, chuyển động, khoảng cách nhìn và môi trường thay đổi. Cần đo trên **render thực** và kiểm tra đọc với người dùng.

Đừng lấy màu gốc của Sprite trong Inspector để khẳng định chữ đã đủ tương phản; post processing, độ sáng, HDR, Canvas alpha, tông nền và thiết bị có thể thay đổi kết quả.

### 3.4. Chớ thay một vấn đề bằng hiệu ứng nhấp nháy

Để báo lỗi, nhiều game thay màu đơn kênh bằng **flash đỏ liên tục**. Điều này có thể gây khó chịu, giảm khả năng đọc và rủi ro với người nhạy với ánh sáng/nhấp nháy.

Ưu tiên **thay đổi hình dạng/viền, icon ổn định, thông báo rõ, rung ngắn tùy chọn**. Nếu có animation, hỗ trợ **giảm chuyển động/giảm nhấp nháy**. Không dùng nhấp nháy tốc độ cao như kênh duy nhất; kiểm thử với tiêu chí sức khỏe và tính tiếp cận phù hợp nền tảng.

## 4. Thiết kế không dựa riêng vào âm thanh

### 4.1. Subtitle và caption không hoàn toàn giống nhau

- **Subtitle lời thoại:** chuyển lời nói của nhân vật thành văn bản, có thể có tên người nói.
- **Caption cho âm thanh quan trọng:** mô tả âm không lời nhưng liên quan gameplay, như **[Cửa thép đóng phía sau]**, **[Tiếng bước chân từ bên trái]** hoặc **[Chuông báo hết thời gian]**.
- **UI text trạng thái:** chỉ rõ thông tin hệ thống như **Mất kết nối — đang thử lại**; không nhất thiết trình bày như lời thoại.
- **Spatial threat indicator:** mũi tên/hình ảnh chỉ vị trí mối nguy; bổ sung caption nếu hướng là dữ kiện cần thiết.

Nếu chỉ làm phụ đề hội thoại mà bỏ hết âm thanh gameplay, người chơi không nghe được vẫn có thể thiếu thông tin để né đòn hay giải đố.

### 4.2. Caption tốt phải có đủ ý nghĩa và thời điểm

Một caption có thể bao gồm:

1. **Nguồn:** ai/nội dung gì phát ra âm thanh, khi điều đó quan trọng.
2. **Sự kiện:** đang có chuyện gì, ví dụ **[Cảnh báo: cửa sắp đóng]**.
3. **Hướng/vị trí:** **[Phía sau, bên trái]** khi cần hành động theo không gian.
4. **Mức ưu tiên:** nguy hiểm ngay hay chỉ âm môi trường.
5. **Thời lượng:** hiển thị đủ để đọc, không biến mất chỉ sau một frame.

Ví dụ tiếng gầm:

| Nội dung caption | Khả năng giúp gameplay |
| --- | --- |
| **[Tiếng gầm]** | Biết có âm thanh, thiếu vị trí/hành động. |
| **[Địch gầm phía sau]** | Có nguồn và hướng. |
| **[Địch lao tới từ phía sau — né ngay]** | Có nguy cơ và hành động cần thiết nếu đúng thiết kế đòn đánh. |

Không bịa thông tin mà người nghe âm thanh cũng không thể biết. Nếu âm thanh cố tình tạo bí ẩn không rõ hướng, caption không nên tiết lộ chính xác tên/địa điểm Enemy trước thời điểm luật game cho phép.

### 4.3. Caption khi âm thanh bị tắt

Người chơi tắt `AudioMixer`, hạ volume của thiết bị hoặc bật chế độ chỉ caption: **event gameplay vẫn phải tạo caption** khi tùy chọn caption bật. Một bug hay gặp là code:

```csharp
// Không nên: UI phụ thuộc vào việc audio thực sự phát.
if (audioSource.isPlaying)
    ShowCaption();
```

Thay vào đó, game phát một sự kiện có nghĩa:

```csharp
// Ý tưởng: caption và âm thanh là hai subscriber độc lập.
OnThreatDetected(threatId, direction, urgency);
```

Audio có thể bị tắt nhưng visual/caption vẫn hoạt động. Nếu người dùng tắt captions tùy chọn, **thông tin gameplay quan trọng vẫn phải hiện qua HUD/icon/chữ trạng thái độc lập**. Đừng cho phép một setting phụ đề vô tình xóa toàn bộ cảnh báo của trò chơi.

### 4.4. Caption cần bố trí để không che hành động

- Dùng vị trí nhất quán; tránh che tâm ngắm, nút gameplay hoặc subtitle hội thoại.
- Giới hạn số caption đồng thời; ưu tiên **threat > mục tiêu quan trọng > âm nền** theo luật game.
- Gộp tín hiệu lặp lại hợp lý: **[Tiếng súng liên tiếp từ bên phải]** thay cho 30 dòng giống nhau mỗi giây.
- Khi một cảnh có nhiều người nói, thêm tên/nhãn người nói và phân biệt dễ đọc.
- Nếu âm thanh đổi vị trí liên tục, cập nhật chỉ hướng không quá thường xuyên khiến chữ nhấp nháy.
- Với caption lời thoại, khớp thời điểm thoại nhưng bảo đảm thời lượng đọc và tuỳ chọn xem lại transcript khi phù hợp.

Không biến caption thành một lớp log kỹ thuật đầy đủ mọi âm. Mục tiêu là **truyền thông tin có thể hành động và hiểu được**.

## 5. Tùy chọn người dùng và chính sách thông tin bắt buộc

### 5.1. Tách tùy chọn khỏi luật an toàn của gameplay

Các tùy chọn hợp lý:

| Tùy chọn | Tác dụng | Không được phá |
| --- | --- | --- |
| **Captions On/Off** | Bật/tắt caption cho âm thanh và hội thoại theo lựa chọn người dùng. | HUD cảnh báo thiết yếu vẫn hiển thị khi Off. |
| **Audio cues On/Off** | Chọn dùng âm báo UI/gameplay bổ sung. | Không mất text/icon hoặc chỉ báo vùng nguy hiểm. |
| **High Contrast** | Dùng palette panel/chữ/viền dễ phân biệt hơn. | Không thay logic true/false của nhiệm vụ. |
| **Text Scale** | Tăng cỡ chữ và kích thước vùng UI liên quan. | Không cắt chữ, không che nút, không mất focus. |
| **Reduced Motion/Flashes** | Hạn chế nhấp nháy, rung UI/animation không thiết yếu. | Không bỏ hoàn toàn telegraph hành động; thay bằng chỉ báo ổn định. |
| **Haptics** | Bật/tắt rung nếu thiết bị hỗ trợ. | Không coi rung là cách báo lỗi duy nhất. |

Các tùy chọn này có thể được lưu bằng `PlayerPrefs` khi chỉ chứa cài đặt trình bày bình thường. **Không dùng PlayerPrefs để lưu bí mật/credential.** Nên cho người chơi xem thay đổi ngay trong menu Settings, có khả năng reset và hướng dẫn rõ ý nghĩa.

### 5.2. Một tín hiệu có thể có nhiều phiên bản trình bày

Ví dụ `LowHealth`:

- **Mặc định:** số **HP 12/100**, icon dấu **!**, nền cảnh báo, âm nhẹ.
- **Mute audio:** giữ số và icon, bỏ âm.
- **High Contrast:** đổi panel/text palette nhưng **giữ icon và nhãn**.
- **Large Text:** tăng chữ/khung nút, bố cục co giãn.
- **Reduced Motion:** bỏ pulse rung/nhấp nháy; giữ trạng thái hiển thị ổn định.
- **Không có haptics:** không có rung, thông tin vẫn đủ.

Dù cài đặt nào, **dữ kiện “HP nguy kịch” không được mất**.

## 6. Chuẩn bị scene Unity và nguồn bản địa hóa

### 6.1. Project và component

Đối với bài thực hành UGUI:

- Unity project có Canvas, EventSystem, `UnityEngine.UI` và TextMeshPro.
- Nếu dùng **Unity Localization package**, tạo `Locales`, `String Table Collection` cho UI/gameplay captions, chọn `Selected Locale`.
- Dùng font TMP có glyph phù hợp tiếng Việt và các locale mục tiêu, cấu hình font fallback khi cần.
- Có `AudioSource` cho UI sound; tiếng báo là **tùy chọn**, không bắt buộc cho visual cue.
- Chuẩn bị các Sprite icon **i**, **!**, **×** hoặc hình riêng có ý nghĩa thống nhất.

Một hierarchy đơn giản:

```text
AccessibilityCueLab
├── Canvas (Screen Space Overlay hoặc Camera theo thiết kế)
│   ├── PersistentHud
│   │   ├── HPText (TMP_Text: "HP 12/100")
│   │   └── DangerDirection (Image + TMP_Text)
│   ├── CueBanner (CanvasGroup + RedundantCuePresenter)
│   │   ├── Background (Image)
│   │   ├── Symbol (Image)
│   │   └── Message (TMP_Text)
│   ├── CaptionBanner (CanvasGroup + GameplayCaptionBanner)
│   │   └── CaptionText (TMP_Text)
│   └── SettingsPanel
│       ├── CaptionsToggle
│       ├── AudioCuesToggle
│       ├── HighContrastToggle
│       └── TextScaleSlider
├── AccessibilityOptions (MonoBehaviour)
└── DemoEvents (script/hệ gameplay cung cấp event)
```

**CueBanner** và **CaptionBanner** cần `CanvasGroup.blocksRaycasts = false` để không che nút bên dưới. Với nội dung cần người chơi xác nhận/đóng, dùng một dialog có buttons và focus policy riêng; không để tooltip/caption tình cờ chiếm input.

### 6.2. Dữ liệu ngữ nghĩa và nội dung hiển thị

Bảng minh họa:

| Key | Tiếng Việt | English |
| --- | --- | --- |
| `hud.hp.low` | **Máu thấp — tìm chỗ hồi phục** | **Low health — find healing** |
| `hud.save.ok` | **Đã lưu thành công** | **Game saved** |
| `hud.save.fail` | **Không lưu được — thử lại** | **Save failed — retry** |
| `caption.enemy.left` | **[Địch đang tiến tới từ bên trái]** | **[Enemy approaching from the left]** |
| `caption.door.close` | **[Cửa thép đóng phía sau]** | **[Metal door closes behind you]** |

**Không nhúng tên màu vào luật:** thay vì key `status.red` hoặc câu “Hãy nhấn nút màu xanh”, dùng `status.danger` hoặc **“Nhấn nút tam giác / nút B”** theo đúng input và hình dạng được hiển thị. Tên phím thực tế có thể cần **Control Scheme localization/rebinding**, không nên hard-code một nút gamepad chung cho mọi nền tảng.

### 6.3. Bản địa hóa không chỉ là thay chữ

Kiểm tra:

- **Chiều dài:** câu tiếng Việt/Đức/Nhật có độ dài khác, panel cần co giãn và tránh cắt chữ.
- **Font:** glyph, dấu thanh, font fallback, atlas capacity, emoji và icon không nên thay thế ý nghĩa bằng ký tự không hỗ trợ.
- **Số và đơn vị:** áp dụng định dạng theo locale, ví dụ thập phân, phần trăm và số lượng; code gameplay giữ số liệu chuẩn, UI format khi trình bày.
- **Biến động số lượng:** “1 vật phẩm” và “3 vật phẩm”; khi cần plural/gender/context, dùng Smart Strings/formatter của Localization theo phiên bản project.
- **Từ chỉ hướng:** trái/phải/trước/sau phụ thuộc **camera/người chơi**, không phụ thuộc hướng mặc định của bản dịch.
- **Màu và biểu tượng:** ký hiệu có thể mang liên tưởng văn hóa khác; kiểm thử người dùng/locale thực tế.

Đừng dùng một câu đã dịch để quyết định game logic qua phép so string. **Game logic dựa trên enum/event ID**, văn bản chỉ là một biểu diễn sau khi đã xác định trạng thái.

## 7. Script 1 — banner trạng thái đa kênh

Tạo file `Assets/Scripts/Accessibility/RedundantCuePresenter.cs`. Ví dụ dùng `CanvasGroup`, `Image`, `TMP_Text` và `AudioSource`; code **không tự dịch** câu: caller cung cấp `localizedMessage` đã lấy từ String Table/adapter tương ứng.

```csharp
using System.Collections;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public enum CuePriority
{
    Info = 0,
    Warning = 1,
    Danger = 2
}

[RequireComponent(typeof(CanvasGroup))]
public sealed class RedundantCuePresenter : MonoBehaviour
{
    [Header("Visual references")]
    [SerializeField] private TMP_Text messageText;
    [SerializeField] private Image symbolImage;
    [SerializeField] private Image panelImage;
    [SerializeField] private AudioSource cueAudio;
    [SerializeField] private AccessibilityOptions options;

    [Header("Different symbols, not color alone")]
    [SerializeField] private Sprite infoSymbol;
    [SerializeField] private Sprite warningSymbol;
    [SerializeField] private Sprite dangerSymbol;

    [Header("Normal background colors")]
    [SerializeField] private Color infoBackground =
        new Color(0.08f, 0.18f, 0.40f, 1f);
    [SerializeField] private Color warningBackground =
        new Color(0.42f, 0.24f, 0.04f, 1f);
    [SerializeField] private Color dangerBackground =
        new Color(0.50f, 0.06f, 0.08f, 1f);

    [Header("High-contrast background")]
    [SerializeField] private Color highContrastBackground =
        new Color(0f, 0f, 0f, 1f);
    [SerializeField] private Color labelColor = Color.white;

    [SerializeField, Min(0.5f)]
    private float temporarySeconds = 3.5f;

    private CanvasGroup canvasGroup;
    private Coroutine hideRoutine;
    private bool visible;
    private CuePriority activePriority;

    private void Awake()
    {
        canvasGroup = GetComponent<CanvasGroup>();
        canvasGroup.interactable = false;
        canvasGroup.blocksRaycasts = false;
        SetVisible(false);
    }

    public void Show(
        CuePriority priority,
        string localizedMessage,
        AudioClip optionalSound = null)
    {
        if (string.IsNullOrWhiteSpace(localizedMessage) ||
            messageText == null ||
            panelImage == null ||
            symbolImage == null)
        {
            Debug.LogWarning(
                "Thiếu nội dung hoặc UI reference.", this
            );
            return;
        }

        // Không để toast ít quan trọng che nguy hiểm
        // còn đang tồn tại.
        if (visible && priority < activePriority)
            return;

        if (hideRoutine != null)
        {
            StopCoroutine(hideRoutine);
            hideRoutine = null;
        }

        activePriority = priority;
        messageText.text = localizedMessage;
        messageText.color = labelColor;

        Sprite symbol = priority == CuePriority.Danger
            ? dangerSymbol
            : priority == CuePriority.Warning
                ? warningSymbol
                : infoSymbol;

        symbolImage.sprite = symbol;
        symbolImage.enabled = symbol != null;

        bool highContrast =
            options != null && options.HighContrast;

        panelImage.color = highContrast
            ? highContrastBackground
            : priority == CuePriority.Danger
                ? dangerBackground
                : priority == CuePriority.Warning
                    ? warningBackground
                    : infoBackground;

        SetVisible(true);

        // Audio chỉ bổ sung, không quyết định việc hiện text.
        bool allowSound =
            options == null || options.AudioCuesEnabled;

        if (allowSound && cueAudio != null &&
            optionalSound != null)
        {
            cueAudio.PlayOneShot(optionalSound);
        }

        // Nguy hiểm kéo dài tới lúc gameplay gọi Clear().
        // Cảnh báo/thông tin thông thường có thể tự ẩn.
        if (priority != CuePriority.Danger)
            hideRoutine = StartCoroutine(HideAfterDelay());
    }

    private IEnumerator HideAfterDelay()
    {
        yield return new WaitForSecondsRealtime(
            temporarySeconds
        );

        hideRoutine = null;
        Clear();
    }

    public void Clear()
    {
        if (hideRoutine != null)
        {
            StopCoroutine(hideRoutine);
            hideRoutine = null;
        }

        activePriority = CuePriority.Info;
        SetVisible(false);
    }

    private void SetVisible(bool show)
    {
        visible = show;

        if (canvasGroup != null)
            canvasGroup.alpha = show ? 1f : 0f;
    }

    private void OnDisable()
    {
        Clear();
    }
}
```

### 7.1. Điểm kỹ thuật đáng chú ý

- **Text luôn được hiển thị** khi `Show` thành công, bất kể audio có phát được hay không.
- **Icon khác hình dạng** cho từng mức; nếu thiếu Sprite, text vẫn truyền thông tin — nhưng đó là lỗi cấu hình nên sửa trước khi phát hành.
- **High Contrast** đổi màu nền, không thay tính đúng của `CuePriority`.
- Nguy hiểm có thể **giữ nguyên đến khi sự kiện giải quyết**, tránh mất cảnh báo chỉ vì người chơi đọc chậm. Caller phải gọi `Clear` khi nguy hiểm hết.
- Một thông báo `Info` đến trong lúc `Danger` đang hiển thị sẽ không tự che mất cảnh báo quan trọng.
- `WaitForSecondsRealtime` để thời gian UI không bị thay bởi `Time.timeScale` của pause/slow-motion trong demo.
- Đây là **banner một ô**, chưa phải hệ queue đa cảnh báo. Trong production, cần quản lý queue/priority/timestamp và đặt giới hạn để sự kiện mới không bị mất mà vẫn tránh che HUD.

**Không đặt các Sprite/Color thành dữ liệu quyết định gameplay.** Caller gửi enum trạng thái và nội dung; UI chỉ chọn cách vẽ. Khi người chơi chọn high contrast trong lúc banner đang hiện, bài mẫu sẽ lấy palette mới ở **lần Show tiếp theo**; production có thể bổ sung `RefreshVisuals` khi options thay đổi để cập nhật ngay.

### 7.2. Dùng với sự kiện gameplay

Ví dụ một hệ Health đã phát hiện `HealthLow` và nhận câu dịch sẵn:

```csharp
// localizedLowHealth đã được resolve từ String Table.
cuePresenter.Show(
    CuePriority.Warning,
    localizedLowHealth,
    lowHealthClip
);

// Khi vùng nguy hiểm thực sự kết thúc:
cuePresenter.Clear();
```

Ví dụ chỉ là **đoạn gọi**, không phải file script độc lập có thể compile ngoài class. Khi hiện `CuePriority.Danger`, đừng gọi `Clear` ngay sau `Show` trong cùng frame; chờ nguồn nguy hiểm thực sự kết thúc.

## 8. Script 2 — caption cho âm thanh gameplay

Caption nên được tạo từ **event gameplay** cùng lúc với âm thanh, không phải dò `AudioSource.isPlaying`. File `Assets/Scripts/Accessibility/GameplayCaptionBanner.cs` là một banner caption đơn giản; caller cung cấp **đầy đủ câu đã bản địa hóa**, ví dụ **[Địch đang đến từ bên trái]**, kèm thời lượng đề xuất.

```csharp
using System.Collections;
using TMPro;
using UnityEngine;

[RequireComponent(typeof(CanvasGroup))]
public sealed class GameplayCaptionBanner : MonoBehaviour
{
    [SerializeField] private TMP_Text captionText;
    [SerializeField] private AccessibilityOptions options;

    [SerializeField, Min(1f)]
    private float defaultDurationSeconds = 3.5f;

    private CanvasGroup group;
    private Coroutine hideRoutine;

    private void Awake()
    {
        group = GetComponent<CanvasGroup>();
        group.blocksRaycasts = false;
        group.interactable = false;
        group.alpha = 0f;
    }

    public void Announce(
        string localizedFullCaption,
        float requestedDurationSeconds = 0f)
    {
        if (captionText == null ||
            string.IsNullOrWhiteSpace(localizedFullCaption))
            return;

        // Caption tuân theo cài đặt, không phụ thuộc âm lượng.
        if (options != null && !options.CaptionsEnabled)
            return;

        if (hideRoutine != null)
            StopCoroutine(hideRoutine);

        captionText.text = localizedFullCaption;
        group.alpha = 1f;

        float duration = requestedDurationSeconds > 0f
            ? requestedDurationSeconds
            : defaultDurationSeconds;

        hideRoutine = StartCoroutine(
            HideAfter(Mathf.Max(1f, duration))
        );
    }

    private IEnumerator HideAfter(float seconds)
    {
        yield return new WaitForSecondsRealtime(seconds);
        hideRoutine = null;
        group.alpha = 0f;
    }

    private void OnEnable()
    {
        if (options != null)
            options.Changed += OnOptionsChanged;
    }

    private void OnOptionsChanged()
    {
        if (options != null && !options.CaptionsEnabled)
            Clear();
    }

    public void Clear()
    {
        if (hideRoutine != null)
        {
            StopCoroutine(hideRoutine);
            hideRoutine = null;
        }

        if (group != null)
            group.alpha = 0f;
    }

    private void OnDisable()
    {
        if (options != null)
            options.Changed -= OnOptionsChanged;

        Clear();
    }
}
```

### 8.1. Điểm khác với banner trạng thái

- `GameplayCaptionBanner` là **tùy chọn captions** cho âm thanh/thoại, còn `RedundantCuePresenter` dùng để hiển thị **trạng thái/cảnh báo quan trọng** và không bị tắt chỉ vì caption setting Off.
- `Announce` không tự phát AudioClip, nên có thể gọi ngay từ event **dù audio bị mute/không có thiết bị âm thanh**.
- Một caption mới sẽ thay caption cũ trong demo. Với game có nhiều âm đồng thời, cần một **caption scheduler** ưu tiên, ghép tiếng lặp và giữ đủ thời gian đọc; không dùng bản demo này để xếp 20 âm liên tiếp.
- Không tự thêm tiền tố **“Âm thanh:”** trong code: câu caption được dịch đủ ngữ cảnh, bao gồm nguồn và hướng nếu cần.
- Khi UI/caption đang ẩn, `CanvasGroup.blocksRaycasts=false` đảm bảo không giữ một vùng Graphic vô hình chặn click.

### 8.2. Khi có nhiều nguồn âm thanh

Một trường hợp dễ sai: cánh cửa đóng ở phía sau, Enemy xuất hiện bên trái cùng lúc. Một banner một ô có thể chỉ hiển thị sự kiện đến sau và làm mất tín hiệu trước. Production nên định nghĩa:

- `priority`: nguy hiểm cao hơn âm môi trường;
- `sourceId`: để gộp tiếng lặp;
- `direction`: left/right/front/back, chuyển thành câu theo locale;
- `startTime/endTime`: quản lý thời gian đọc;
- `cooldown`/`maxConcurrentCaptions`: tránh spam;
- tùy chọn **subtitle history** hoặc nhật ký sự kiện nếu phù hợp thể loại.

**Không hiện chính xác vị trí kẻ địch bí mật** nếu luật game chỉ cho phép biết âm thanh mơ hồ. Caption nên bảo toàn **thông tin và độ không chắc chắn** mà người nghe được âm có thể suy ra, không tạo một chế độ chơi gian lận ngoài ý muốn.

## 9. Script 3 — lưu tùy chọn accessibility

Tạo `Assets/Scripts/Accessibility/AccessibilityOptions.cs`, gắn lên GameObject persistent trong scene settings/bootstrap. Ví dụ dùng `PlayerPrefs` cho **tùy chọn trình bày**, lưu khi người chơi thực hiện thay đổi; không tạo write mỗi frame.

```csharp
using System;
using TMPro;
using UnityEngine;

public sealed class AccessibilityOptions : MonoBehaviour
{
    private const string CaptionsKey = "acc.captions";
    private const string AudioKey = "acc.audioCues";
    private const string ContrastKey = "acc.highContrast";
    private const string MotionKey = "acc.reducedMotion";
    private const string TextScaleKey = "acc.textScale";

    [SerializeField] private TMP_Text[] scalableTexts;

    public bool CaptionsEnabled { get; private set; } = true;
    public bool AudioCuesEnabled { get; private set; } = true;
    public bool HighContrast { get; private set; }
    public bool ReducedMotion { get; private set; }
    public float TextScale { get; private set; } = 1f;

    public event Action Changed;

    private float[] baseFontSizes;

    private void Awake()
    {
        CaptionsEnabled =
            PlayerPrefs.GetInt(CaptionsKey, 1) != 0;

        AudioCuesEnabled =
            PlayerPrefs.GetInt(AudioKey, 1) != 0;

        HighContrast =
            PlayerPrefs.GetInt(ContrastKey, 0) != 0;

        ReducedMotion =
            PlayerPrefs.GetInt(MotionKey, 0) != 0;

        TextScale = Mathf.Clamp(
            PlayerPrefs.GetFloat(TextScaleKey, 1f),
            0.8f, 1.6f
        );

        if (scalableTexts == null)
            scalableTexts = new TMP_Text[0];

        baseFontSizes = new float[scalableTexts.Length];

        for (int i = 0; i < scalableTexts.Length; i++)
        {
            if (scalableTexts[i] != null)
                baseFontSizes[i] = scalableTexts[i].fontSize;
        }

        ApplyFontScale();
    }

    public void SetCaptionsEnabled(bool enabled)
    {
        CaptionsEnabled = enabled;
        PlayerPrefs.SetInt(CaptionsKey, enabled ? 1 : 0);
        PlayerPrefs.Save();
        Changed?.Invoke();
    }

    public void SetAudioCuesEnabled(bool enabled)
    {
        AudioCuesEnabled = enabled;
        PlayerPrefs.SetInt(AudioKey, enabled ? 1 : 0);
        PlayerPrefs.Save();
        Changed?.Invoke();
    }

    public void SetHighContrast(bool enabled)
    {
        HighContrast = enabled;
        PlayerPrefs.SetInt(ContrastKey, enabled ? 1 : 0);
        PlayerPrefs.Save();
        Changed?.Invoke();
    }

    public void SetReducedMotion(bool enabled)
    {
        ReducedMotion = enabled;
        PlayerPrefs.SetInt(MotionKey, enabled ? 1 : 0);
        PlayerPrefs.Save();
        Changed?.Invoke();
    }

    public void SetTextScale(float scale)
    {
        TextScale = Mathf.Clamp(scale, 0.8f, 1.6f);
        ApplyFontScale();
        PlayerPrefs.SetFloat(TextScaleKey, TextScale);
        // Slider có thể phát rất nhiều sự kiện khi kéo.
        // Tránh ép ghi xuống đĩa ở từng lần đổi giá trị.
        Changed?.Invoke();
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused)
            PlayerPrefs.Save();
    }

    private void OnDisable()
    {
        PlayerPrefs.Save();
    }

    private void ApplyFontScale()
    {
        for (int i = 0; i < scalableTexts.Length; i++)
        {
            TMP_Text label = scalableTexts[i];

            if (label != null && baseFontSizes[i] > 0f)
                label.fontSize = baseFontSizes[i] * TextScale;
        }
    }
}
```

### 9.1. Phạm vi của ví dụ

- Script hỗ trợ các setter để nối với `Toggle.onValueChanged` và `Slider.onValueChanged`; event `Changed` cho các view biết khi tùy chọn đổi. Caption đang hiện được ẩn ngay khi người dùng tắt captions.
- Các Toggle được lưu ngay; Slider chỉ cập nhật giá trị trong PlayerPrefs khi kéo, rồi ghi xuống đĩa khi component bị disable hoặc ứng dụng pause để tránh I/O liên tục. Trong production, cũng nên lưu khi người dùng hoàn tất thao tác hoặc khi thoát ứng dụng theo lifecycle thực tế.
- `TextScale` được nhân từ **kích thước font gốc đã ghi lúc Awake**, tránh mỗi lần kéo slider lại nhân tiếp vào kích thước đã tăng.
- `HighContrast` được `RedundantCuePresenter` đọc khi `Show`; các UI khác cần áp dụng setting riêng. Đây chưa phải một **theme manager** hoàn chỉnh.
- `ReducedMotion` là một cờ cho animation/VFX UI trong hệ khác; ví dụ presenter **không có tween nhấp nháy**, nên cờ không tự làm biến mất animation của toàn bộ dự án.
- `CaptionsEnabled` không xóa các cảnh báo gameplay quan trọng ở `RedundantCuePresenter`.
- Không tự gán `AudioListener.volume=0` để tắt toàn bộ thoại/nhạc của game; `AudioCuesEnabled` trong ví dụ chỉ chi phối **âm báo tùy chọn** mà presenter phát. Dự án có AudioMixer cần tổ chức các nhóm Audio riêng.

### 9.2. Nối Settings UI đúng cách

1. Gắn một `AccessibilityOptions` vào object tồn tại đủ lâu; không tạo hai instance cùng ghi/tải setting trong scene chuyển đổi.
2. Tạo bốn Toggle và một Slider; nối các setter với `OnValueChanged`.
3. Khi mở menu Settings, đặt trạng thái ban đầu của Toggle/Slider theo giá trị đã load **mà không phát lại thay đổi không cần thiết**; có thể dùng `SetIsOnWithoutNotify` và `SetValueWithoutNotify` theo UI version.
4. Với `TextScale`, dùng layout có khả năng mở rộng: Vertical/Horizontal Layout Group, Content Size Fitter khi phù hợp, giới hạn wrapping thay vì cắt dòng.
5. Chạy thử tiếng Việt, English và một locale có chuỗi dài; kiểm tra nút không vượt màn hình.
6. Khi game hỗ trợ cloud save/settings nhiều thiết bị, định nghĩa rõ thứ tự ưu tiên local/cloud thay vì ghi đè vô tình.

**Một giới hạn có chủ đích:** ví dụ tăng font của các `TMP_Text` có trong mảng. Nó không tự động scale text mới được spawn sau `Awake`; production cần đăng ký dynamic views hoặc dùng theme/text-scale service khi object sinh sau.

## 10. Nối Unity Localization vào các presenter

### 10.1. Workflow bằng String Tables

1. Cài package **Localization** tương thích với phiên bản Unity project.
2. Tạo Locales, ví dụ **vi-VN** và **en**.
3. Tạo một `String Table Collection`, ví dụ `GameAccessibility`.
4. Thêm các key có ngữ nghĩa `hud.hp.low`, `hud.save.ok`, `caption.enemy.left`; dịch đầy đủ.
5. Bảo đảm Localization Settings được khởi tạo đúng và locale được chọn trước lúc phát tín hiệu quan trọng.
6. Ở code gameplay, giữ **CuePriority/Event ID**, tra **LocalizedString** hoặc String Table theo key, rồi truyền **chuỗi đã resolve** vào presenter.
7. Khi người chơi đổi locale trong lúc một cảnh báo còn hiện, cập nhật lại text từ nguồn String Table chứ không giữ câu cũ trong cache.

Đường API cụ thể thay đổi theo package version và quy trình async. Đừng xem một mẫu `GetLocalizedStringAsync` là luôn đồng bộ ngay ở mọi thời điểm. Khi chưa load table/locale, cần loading/fallback rõ hoặc chờ initialization theo thiết kế.

### 10.2. Ví dụ bridge tự cập nhật khi locale đổi

Mẫu này chỉ cần khi project đã cài **Unity Localization**. File `Assets/Scripts/Accessibility/LocalizedDangerCueBridge.cs`:

```csharp
using UnityEngine;
using UnityEngine.Localization;

public sealed class LocalizedDangerCueBridge : MonoBehaviour
{
    [SerializeField] private LocalizedString dangerLine;
    [SerializeField] private RedundantCuePresenter presenter;

    private bool dangerActive;

    private void OnEnable()
    {
        if (dangerLine != null)
            dangerLine.StringChanged += OnLocalizedText;
    }

    private void OnDisable()
    {
        if (dangerLine != null)
            dangerLine.StringChanged -= OnLocalizedText;
    }

    public void BeginDanger()
    {
        dangerActive = true;

        if (dangerLine != null)
            dangerLine.RefreshString();
    }

    public void EndDanger()
    {
        dangerActive = false;

        if (presenter != null)
            presenter.Clear();
    }

    private void OnLocalizedText(string localizedValue)
    {
        // StringChanged cũng có thể chạy khi locale thay đổi.
        if (dangerActive && presenter != null)
        {
            presenter.Show(
                CuePriority.Danger, localizedValue
            );
        }
    }
}
```

**Lưu ý:** đây là một cầu nối cho **một cảnh báo**. Không tạo một `LocalizedString` mới mỗi frame, cũng không gửi cùng sound khi locale thay đổi để tránh phát lại tiếng báo vô cớ. Nếu game có nhiều cảnh báo, dùng catalog sự kiện/locale và dịch theo priority/snapshot thay vì sao chép cả MonoBehaviour cho từng key.

### 10.3. Giao diện không thay thế hỗ trợ screen reader tự động

Một `TMP_Text` trong UGUI là **chữ được render trong game**, không bảo đảm được VoiceOver/TalkBack hoặc screen reader trên desktop biết đến như một control semantic của hệ điều hành. Để xây điều hướng bằng screen reader, có thể cần:

- framework accessibility/plugin tương thích với Unity và hệ điều hành;
- semantic labels/roles cho Button/Slider, focus order và trạng thái động;
- cơ chế phát announcement khi state đổi, có throttle để tránh nói quá nhiều;
- kiểm thử thực tế với VoiceOver/TalkBack/narrator nếu đó là yêu cầu sản phẩm.

Với gamepad/console, phải kiểm tra **focus navigation**, không chỉ mouse pointer. Cài TMP và captions là hai bước cần nhưng **chưa đủ** để tuyên bố game hỗ trợ đầy đủ người khiếm thị.

## 11. Thực hành end-to-end: ba sự kiện gameplay

### 11.1. Sự kiện A — lưu game thành công/thất bại

**Dữ kiện:** người chơi bấm nút `Save`, hệ save trả success hoặc failure. Thiết kế:

- Success: **✓ Đã lưu thành công**, màu hỗ trợ, âm click nhẹ nếu bật.
- Failure: **× Không lưu được — thử lại**, icon lỗi, có nút Retry nếu có thể.
- Không dùng “nút biến xanh/đỏ” làm thông báo duy nhất.
- Nếu đang lưu bất đồng bộ, có **Đang lưu...** và khóa nút để tránh request trùng.
- Chỉ hiển thị success **sau khi save service xác nhận**, không hiển thị ngay từ `OnPointerDown`.

Code gameplay có thể gọi:

```csharp
// Đặt trong callback sau khi SaveAsync hoàn tất.
// localizedSaved / localizedFailed đến từ String Tables.
cuePresenter.Show(
    saveSucceeded ? CuePriority.Info : CuePriority.Warning,
    saveSucceeded ? localizedSaved : localizedFailed,
    saveSucceeded ? successAudio : errorAudio
);
```

Khi tự viết wrapper, đảm bảo việc update UI Unity diễn ra ở **main thread** theo kiến trúc async đang dùng. Không gọi `TMP_Text.text` từ worker thread thuần.

### 11.2. Sự kiện B — bom sắp nổ

**Dữ kiện demo:** bom có 5 giây trước khi nổ, vùng ảnh hưởng hiển thị trong world, người chơi cần thoát vùng.

- Trên HUD: icon bom, chữ **Bom nổ sau 5 s** rồi 4/3/2/1 với timer đồng bộ.
- Trong world: vòng/vùng nguy hiểm hoặc đường viền hình học, không chỉ tint đỏ.
- Âm: bíp tăng gấp nếu hữu ích; tắt tiếng không ẩn HUD.
- Caption: **[Tiếng bíp cảnh báo bom đang tăng nhanh]** nếu âm thanh có thêm ý nghĩa; nhưng **timer HUD** vẫn tồn tại dù captions Off.
- Khi nổ hoặc vô hiệu hóa, gỡ danger status; không giữ cảnh báo sai.

Không format string/tạo GC allocations trên mọi frame nếu chỉ cần cập nhật số giây **khi integer giây thay đổi**. Với Localization Smart Strings, dùng tham số số lượng/timer và kiểm tra định dạng theo locale.

### 11.3. Sự kiện C — tiếng địch ở ngoài màn hình

**Dữ kiện demo:** một Enemy ở bên trái camera phát tiếng gầm và bắt đầu tấn công.

- Âm 3D cho người có thể nghe.
- Caption **[Địch đang lao tới từ bên trái]** cho người dùng captions.
- Mũi tên/edge indicator bên trái với icon kẻ địch, đổi kích thước/vị trí nếu camera xoay.
- Nếu captions Off, visual warning thiết yếu vẫn hiện.
- Nếu Enemy đi ra trước mặt, hướng cảnh báo phải theo **camera hiện tại** và policy, không lấy một `worldX < 0` cố định làm “trái”.
- Nếu game có cơ chế tàng hình, caption và mũi tên chỉ tiết lộ **thông tin tương đương âm thanh**, không tự hiện chính xác vị trí mọi Enemy.

Khi làm directional indicator, dùng camera-space direction (ví dụ dot sản phẩm với right/forward của camera hoặc logic screen projection) và xử lý mục tiêu **phía sau camera**; không chỉ so vị trí X trong thế giới.

### 11.4. Cùng ý nghĩa khi chuyển locale hoặc đổi thiết bị

Trong một lượt kiểm thử:

1. Phát event SaveFailed với locale tiếng Việt.
2. Chuyển sang English trong menu.
3. Kích hoạt lại event: nhận **Save failed — retry** nhưng **vẫn cùng icon lỗi**.
4. Tắt âm toàn game: success/error text + icon tiếp tục xuất hiện.
5. Bật grayscale/thiết lập mô phỏng khác biệt màu: người chơi vẫn nhận ra đúng/sai.
6. Dùng gamepad thay chuột: focus/selection/activated vẫn nhận đúng phản hồi.
7. Tăng `TextScale`: text không cắt nút Retry, không che thông tin gameplay.

**Không chỉ kiểm tra screenshot.** Người thử cần thực hiện nhiệm vụ và xác nhận hiểu đúng, ví dụ “cảnh báo này yêu cầu bạn làm gì?” hoặc “bạn có biết game đã lưu thành công chưa?”.

## 12. Bộ ca kiểm thử accessibility

| ID | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| **C1** | Chỉ xem ảnh grayscale | Phân biệt Info/Warning/Danger bằng icon/chữ, không chỉ màu. |
| **C2** | Thử mô phỏng khó phân biệt đỏ–xanh | Nút trạng thái đúng/sai không gây nhầm nhờ ký hiệu khác. |
| **C3** | HUD trên nền sáng/tối mạnh | Chữ đủ tương phản, có nền/viền khi cần. |
| **C4** | Bỏ hết Sprite icon do cấu hình sai | Chữ vẫn đủ ý nghĩa, báo lỗi cấu hình để sửa. |
| **C5** | Tắt âm game và device volume | Caption bật vẫn chạy; critical HUD vẫn báo. |
| **C6** | Tắt captions | Không mất cảnh báo gameplay quan trọng. |
| **C7** | Hai âm quan trọng phát gần nhau | Hệ caption production ưu tiên đúng, không che mất cảnh báo khẩn. |
| **C8** | Enemy xuất hiện bên trái/phải/sau camera | Directional visual và caption đúng hướng tương đối. |
| **C9** | Một âm lặp 20 lần/giây | Không tạo 20 caption che màn hình; có gộp/cooldown. |
| **C10** | Đổi vi-VN ↔ en lúc danger đang hiện | Text được refresh, không đổi nhầm CuePriority. |
| **C11** | Dịch câu dài gấp 1,5–2 lần | Nút/panel không cắt chữ; layout co giãn. |
| **C12** | Font thiếu glyph/dấu tiếng Việt | Fallback được cấu hình; không còn ô vuông. |
| **C13** | Text Scale 1,6× | Không che nút hoặc rơi ra ngoài safe area. |
| **C14** | High Contrast bật/tắt | Không biến mất icon hoặc mất nghĩa khi đổi palette. |
| **C15** | Reduced Motion bật | Trạng thái vẫn rõ, không buộc người dùng xem nhấp nháy. |
| **C16** | Gamepad focus/keyboard navigation | Button có focus ring/text, không chỉ hover bằng chuột. |
| **C17** | App pause rồi resume | Timer/caption đúng lifecycle, không giữ cảnh báo đã hết. |
| **C18** | Save thất bại, người dùng nhấn Retry | Chỉ phát event thành công khi backend xác nhận. |
| **C19** | Chơi trên màn hình nhỏ hoặc TV xa | Icon/text đủ lớn theo khoảng cách sử dụng, không chỉ pixel size. |
| **C20** | Thử VoiceOver/TalkBack khi sản phẩm cam kết hỗ trợ | Screen reader focus, label, announcement hoạt động qua adapter đúng nền tảng. |

### 12.1. Tiêu chí nghiệm thu dựa trên người dùng

Một nhóm test nhỏ có người dùng sở thích/thị lực/khả năng nghe khác nhau có thể giúp phát hiện vấn đề mà kỹ sư không thấy. Với cùng nhiệm vụ:

- Người chơi có nhận đúng **mức độ nguy hiểm** không?
- Có biết **nên thực hiện hành động gì** không?
- Có nhầm **đã nhấn nút** với **thao tác đã thành công** không?
- Có cần bật âm chỉ để nhận một dữ kiện gameplay nào đó không?
- Khi dùng layout chữ lớn, có hoàn thành nhiệm vụ mà không phải giảm setting không?
- Tỉ lệ chọn sai, thời gian phản ứng và mức độ khó chịu có thay đổi không?

Một nút có màu được đánh giá “đẹp” nhưng khiến người dùng chọn sai thường xuyên vẫn là **lỗi usability**.

## 13. Hiệu năng Unity và khung hình phản hồi

### 13.1. Tín hiệu được thiết kế tốt không cần cập nhật mỗi frame

- Chỉ gọi `RedundantCuePresenter.Show` **khi event thay đổi**.
- Chỉ cập nhật caption khi âm thanh/sự kiện mới có ý nghĩa, không mỗi frame kiểm tra `AudioSource.isPlaying`.
- Với countdown, cập nhật nhãn khi **số giây nguyên thay đổi**; không nối string 60 lần/giây.
- Đừng phát `AudioSource.PlayOneShot` cho cùng warning trong mọi `Update`; dùng cooldown.
- Tránh thay Layout Group/Canvas lớn mỗi frame; chỉ refresh khi text/locale/style thực sự thay.
- Tái sử dụng Sprite/icon và Color presets; đừng tạo object UI khi mỗi lần Enemy tấn công nếu có thể dùng banner/pool.

### 13.2. Dùng Unity Profiler để đo

Trong **Development Build trên thiết bị đích**, mở Unity Profiler và theo dõi:

| Module/marker | Cần xem |
| --- | --- |
| **CPU Usage** | Main Thread, Scripts, thời gian khi cập nhật UI/caption. |
| **UI** (nếu có) | Canvas rebuild, layout, graphic raycasting. |
| **GC.Alloc** | Text formatting, string concatenation, cache locale và các danh sách thông báo. |
| **Rendering/GPU** | Overdraw của nhiều panel trong suốt, shader UI, fill rate. |
| **Audio** | Số AudioSources/voices phát đồng thời và độ trễ cues. |
| **Frame p95/p99** | Xem có spike khi đổi locale, vào menu hoặc bắn nhiều event cùng lúc. |

**Không tối ưu bằng cách xóa caption/visual cue quan trọng để tiết kiệm vài micro/millisecond không có bằng chứng.** Nếu UI cost cao, tối ưu cách xây/rerender, pooling, animation và event dispatch; mục tiêu accessibility vẫn phải giữ.

### 13.3. Cần phân biệt latency và chi phí rendering

Một thông báo chỉ xuất hiện **500 ms sau khi Enemy bắt đầu tấn công** có thể vô dụng dù frame time đạt 60 FPS. Đo:

- Mốc **gameplay event** xảy ra.
- Mốc UI presenter nhận event.
- Mốc cue thực sự **được vẽ** ở frame tiếp theo.
- Mốc người chơi có thể phản ứng trước nguy hiểm.

Caption lời thoại nên đồng bộ với audio, còn cảnh báo gameplay phải đủ sớm theo **design telegraph window**. Đừng cho dịch vụ localization async trễ khiến thời gian báo nguy hiểm khác nhau giữa các locale; chuẩn bị string tables/critical UI content trước giai đoạn chiến đấu nếu cần.

## 14. Lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Người chơi không biết Save thành công | Chỉ tint nút sang xanh. | Thêm ✓ và **Đã lưu**, giữ ít nhất đủ thời gian đọc. |
| Người chơi mute thì không né được đòn | Telegraph chỉ có audio. | Caption và directional indicator/HUD, không phụ thuộc âm lượng. |
| “Color-blind mode” vẫn không giúp giải đố | Chỉ đổi đỏ/xanh sang palette khác. | Thêm shape/label/texture và kiểm tra luật. |
| Text trắng biến mất trên nền sáng | Panel alpha thấp, post/scene đổi nền. | Nền/viền có tương phản, test nhiều camera/quality. |
| Chữ lớn bị cắt | Fixed RectTransform, thiếu layout/wrap. | Dùng layout co giãn, test nhiều locale và text scale. |
| Caption chỉ hiện khi AudioSource đang phát | Code gắn điều kiện vào `isPlaying`. | Phát caption từ gameplay event độc lập. |
| Subtitle có nhưng không cảnh báo bước chân | Chỉ phụ đề hội thoại, chưa caption non-speech. | Phân loại âm thanh gameplay quan trọng, bổ sung nguồn/hướng. |
| Nghe tiếng bên trái nhưng caption “bên phải” | Dùng world X thay camera-relative direction. | Tính hướng theo camera/player và trạng thái listener. |
| Caption che tâm ngắm | Banner không giới hạn vị trí/priority. | Safe region, gộp lặp và scheduler. |
| Nút Disabled chỉ bị làm xám | Không có lý do và text. | Thêm icon khóa + thông báo tại sao không dùng được. |
| Nhấn một lần nhưng action chạy hai lần | Gọi gameplay ở `PointerDown` và `Button.onClick`. | Chỉ gửi action qua click hợp lệ, có busy guard. |
| Đổi ngôn ngữ nhưng cảnh báo cũ không đổi | Lưu cached literal text không theo locale. | Dùng `LocalizedString.StringChanged`/refresh. |
| Bản dịch chứa thiếu dấu/ô vuông | TMP font chưa đủ glyph/fallback. | Chọn font asset, glyph atlas và fallback đúng locale. |
| High Contrast chỉ áp dụng một panel | Chỉ một script đọc setting. | Central theme system hoặc event apply toàn UI. |
| Reduced Motion không tác dụng | Setting được lưu nhưng animation khác không đọc. | Chia sẻ options tới hệ UI/VFX tương ứng. |
| VoiceOver/TalkBack không đọc TMP_Text | UGUI text chưa được expose semantic accessibility. | Dùng platform accessibility adapter, focus/labels và test thực tế. |
| Một warning nhỏ che thông báo nguy hiểm | Thiếu priority/queue. | Định nghĩa mức ưu tiên, deadline và trạng thái persistent. |
| FPS giảm khi đổi locale | Rebuild font/layout, load string table, atlas lần đầu. | Warm-up resource hợp lý và profile CPU/UI/GC. |

## 15. Bài tập tự luyện

### Bài 1 — Tín hiệu chỉ có màu

Một UI crafting cho biết nguyên liệu đủ/thiếu bằng các ô xanh/đỏ; không có số lượng. Người chơi có 7 gỗ, công thức cần 10 gỗ. Hãy đề xuất **ít nhất ba tầng thông tin** giúp họ biết đang thiếu gì và bao nhiêu ngay khi dùng grayscale.

### Bài 2 — Âm thanh ngoài màn hình

Enemy phát tiếng bước chân bên trái camera, chuẩn bị tấn công sau 1,5 giây. Game chỉ có âm thanh stereo. Thiết kế lại tín hiệu sao cho người chơi mute vẫn có thông tin phù hợp; nêu cách tránh làm lộ kẻ địch khi game cố tình giấu vị trí chính xác.

### Bài 3 — Tắt phụ đề nhưng không tắt cảnh báo

Người chơi chọn **Captions Off**, **Audio Cues Off**. Khi `LowHealth` xuất hiện, hệ UI hiện gì? So sánh trách nhiệm của `GameplayCaptionBanner` và `RedundantCuePresenter`.

### Bài 4 — Đổi locale và text scale

Một nút tiếng Việt **“Thử lại”** vừa đủ rộng. Ở một locale khác, nội dung trở thành chuỗi dài gấp đôi; người chơi đặt Text Scale = 1,6. Kể ba kiểm thử layout cần làm và giải thích vì sao game logic không được so sánh chuỗi text để quyết định đây là nút Retry.

### Bài 5 — Thông báo đồng thời và độ trễ

Trong 2 giây, game phát bốn sự kiện: **Đã nhặt 1 xu**, **Bước chân phía sau**, **Bom nổ sau 3 giây**, **Đã lưu**. Màn hình hiện 4 caption chồng nhau và mất thời gian đọc. Hãy sắp xếp ưu tiên, đề xuất hiển thị đa kênh và cách kiểm tra người chơi phản ứng kịp với bom.

### Gợi ý tự đối chiếu

**Bài 1:** hiển thị **Gỗ 7/10**, chữ **Thiếu 3 gỗ** và biểu tượng thiếu/khóa hoặc dấu ×; màu có thể hỗ trợ nhưng không quyết định. Độ dài thanh tiến độ và số đếm cũng là hai biểu diễn khác màu; kiểm tra grayscale.

**Bài 2:** thêm **mũi tên hướng trái tương đối camera** và caption ngắn **[Có tiếng bước chân bên trái]**, hoặc cảnh báo Enemy tấn công nếu luật game cho phép. Không dùng marker chính xác tọa độ Enemy nếu âm thanh gốc chỉ cho biết hướng mơ hồ. Đo thời gian từ event tới cue so với cửa sổ 1,5 giây.

**Bài 3:** `GameplayCaptionBanner` có thể ẩn caption tùy chọn, còn **HP số + icon cảnh báo + chữ “Máu thấp”/HUD critical** vẫn phải hiển thị độc lập qua `RedundantCuePresenter` hoặc HUD. Âm không phát, nhưng thông tin gameplay không mất.

**Bài 4:** test wrap và auto layout; min/max size/safe area trên màn hình nhỏ; focus/target hitbox và không che nút kề; thử font fallback/glyph. Game logic dùng **event ID/enum `Retry`**, string chỉ là bản dịch trình bày.

**Bài 5:** **Bom nổ** có ưu tiên cao nhất, cần timer/mũi chỉ vùng/biểu tượng nguy hiểm luôn hiện; **bước chân phía sau** là tín hiệu định hướng quan trọng, caption có thể theo thứ tự hoặc gần HUD; “nhặt xu/đã lưu” có thể gộp, đưa vào log nhỏ hoặc trì hoãn. Kiểm tra tỷ lệ né bom thành công khi mute, dưới điều kiện frame/input thực và với người dùng mục tiêu.

## 16. Checklist nghiệm thu

- [ ] Mọi tín hiệu quan trọng đã được liệt kê theo event ngữ nghĩa, mức ưu tiên và hành động cần làm.
- [ ] **Không có trạng thái đúng/sai, đủ/thiếu, nguy hiểm/an toàn chỉ phân biệt bằng màu.**
- [ ] Color cue có icon/hình dạng và nhãn/số lượng dễ hiểu.
- [ ] Text/icon có tương phản và độ lớn phù hợp trên các background/render settings thực.
- [ ] Grayscale và mô phỏng khác biệt nhận biết màu không làm người chơi mất thông tin.
- [ ] Không dùng nhấp nháy/chuyển động mạnh làm kênh cảnh báo thay thế bắt buộc.
- [ ] Âm thanh gameplay quan trọng có caption/visual direction/timer hoặc biểu diễn tương đương.
- [ ] Tắt tiếng hoàn toàn không làm mất thông tin cần để chơi công bằng.
- [ ] Caption có nguồn, hướng/ý nghĩa khi cần, đủ thời gian đọc và không che giao diện chính.
- [ ] Sự kiện lặp được gộp/cooldown, cảnh báo nguy hiểm không bị toast trang trí che.
- [ ] Captions Off không tắt HUD warning bắt buộc; Audio Cues Off không tắt visual.
- [ ] Có tùy chọn High Contrast, Text Scale và Reduced Motion/Flashes theo phạm vi sản phẩm.
- [ ] Các tùy chọn được lưu/khôi phục đúng và không thay đổi gameplay state.
- [ ] Bản địa hóa dựa trên String Table/event ID, không dựa vào tên màu hoặc chuỗi đã dịch trong logic.
- [ ] Các locale mục tiêu có font/glyph đầy đủ, không cắt chữ dài và không mất nội dung ở text scale lớn.
- [ ] Mọi action quan trọng có trạng thái đang xử lý, thành công/thất bại và cách phục hồi rõ ràng.
- [ ] Không nhầm TMP/UGUI hiển thị chữ với hỗ trợ screen reader tự động; nếu cam kết hỗ trợ thì test adapter nền tảng thật.
- [ ] Đã chạy kịch bản có chuột, gamepad/touch và thiết bị mục tiêu với input/focus/hover khác nhau.
- [ ] Đã kiểm tra độ trễ cue, tỷ lệ hiểu đúng, tỷ lệ thao tác sai và thời gian phản ứng của người dùng.
- [ ] Unity Profiler không cho thấy UI/GC/rendering regression lớn do caption/banner, hoặc đã tối ưu mà vẫn giữ thông tin.
- [ ] Đã kiểm tra bản build trên thiết bị đích và đối chiếu nội dung trong ít nhất hai locale.

**Kết luận:** màu sắc và âm thanh vẫn rất quan trọng trong trò chơi Unity, nhưng **không nên là con đường duy nhất tới thông tin quyết định**. Bắt đầu từ event có ý nghĩa, dùng **icon/hình dạng/chữ** để tránh phụ thuộc màu và **caption/visual direction/HUD** để tránh phụ thuộc âm thanh. Khi bản địa hóa đúng ngữ cảnh, cung cấp tùy chọn mà không xóa cảnh báo thiết yếu, và kiểm thử việc người chơi thật sự **hiểu, phản ứng và hoàn thành nhiệm vụ**, GAME_UNITY có giao diện vừa rõ ràng, vừa công bằng và tiếp cận được với nhiều người hơn.
