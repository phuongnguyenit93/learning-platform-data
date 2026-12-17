# So sánh điều khiển và âm thanh trước và sau thao tác đầu tiên trên hai trình duyệt

Một bản **Unity WebGL** có thể hiển thị menu đúng nhưng **không phát âm thanh trước lần người dùng bấm đầu tiên**, hoặc tay cầm chỉ được nhận sau khi người chơi đưa focus vào trang. Ở trình duyệt A, nhấn Space làm nút hoạt động; ở trình duyệt B, Space cuộn trang vì canvas chưa có focus. Có khi người thử tưởng đây là lỗi âm thanh/input, nhưng thực tế **máy chủ phân phối file Brotli không kèm Content-Encoding**, khiến ứng dụng chưa tải đúng. Vì vậy, cần phân biệt **lỗi build/phân phối**, **chính sách trình duyệt**, **trạng thái thiết bị đầu vào** và **logic Unity** trước khi kết luận.

Bài thuộc chương **Build và đóng gói** của module **GAME_UNITY**, nơi scene, GameObject/prefab, C#/`MonoBehaviour`, hình ảnh, âm thanh, quản lý tài nguyên và phép đo trên thiết bị đích phải hoạt động nhất quán sau đóng gói. Trọng tâm là **so sánh trạng thái điều khiển và âm thanh trước và sau thao tác đầu tiên trên hai trình duyệt**: tái hiện được lỗi, ghi bằng chứng, sửa đúng tầng và kiểm thử lại sau tải mới/tải lại. Tình huống `kiem-thu-ban-dung` bổ sung một đợt kiểm tra phát hành **bản 41 → bản 42** trên Android/iOS để thấy vì sao không được đánh đồng kết quả WebGL với kiểm thử Player native. Các ngưỡng và số liệu trong tình huống đều **giả lập để tập ra quyết định**, không phải giới hạn chính thức của Unity.

## 1. Đặt đúng giả thuyết trước khi bấm Play

Muốn trả lời “trước và sau thao tác đầu tiên có gì khác?”, phải tách bốn mốc:

1. **Trang đã tải:** HTML/JavaScript/WebAssembly và dữ liệu WebGL được tải, giải nén, khởi tạo.
2. **Canvas có focus:** các sự kiện bàn phím/chuột được chuyển tới vùng game đúng cách; input action của Unity đã enable.
3. **Thao tác người dùng đầu tiên:** pointer/touch/keyboard hoặc thao tác khác mà trình duyệt có thể nhận là *user activation*.
4. **Gameplay phản hồi:** Unity nhận đúng Input Action, gọi AudioSource và người thử **thực sự nghe thấy** âm thanh hoặc quan sát được kết quả trên thiết bị.

Đừng suy ra mốc 4 chỉ từ mốc 3. **Người dùng đã bấm** không đồng nghĩa Unity nhận được event; **Unity gọi `AudioSource.Play()`** không đồng nghĩa trình duyệt đã cho phát tiếng. Một click đầu tiên có thể chỉ dùng để focus canvas hoặc mở khóa audio; lần bấm sau mới điều khiển được nhân vật nếu UI/input được thiết kế thiếu chủ đích.

### 1.1. Phân biệt ba loại “thao tác đầu tiên”

| Khái niệm | Quan sát | Điều không được tự kết luận |
| --- | --- | --- |
| **Đầu tiên ở trang** | Click/touch/key trên trang sau khi load | Chưa chắc tác động lên Unity canvas nếu bấm bên ngoài |
| **Đầu tiên đến game** | Unity Input System hoặc Pointer handler nhận event | Chưa chắc browser coi là gesture mở khóa audio |
| **Đầu tiên được gameplay chấp nhận** | Nhân vật nhảy, nút chọn menu hoặc SFX phát | Có thể event bị UI tiêu thụ, gameplay vẫn chưa vào đúng action map |

Trình duyệt có **autoplay policy** giới hạn audio phát trước tương tác người dùng. Tùy trình duyệt, thiết bị, cài đặt, lịch sử tương tác, frame nhúng và trạng thái audio context, hành vi khác nhau. Gamepad button **không nên được giả định** luôn được tính là gesture mở khóa âm thanh giống pointer/touch; cần thử từng browser.

### 1.2. Định nghĩa một lần đo có thể so sánh

Một lượt thử ghi:

- Browser và version, hệ điều hành, mã thiết bị, loại màn hình, refresh rate, audio output, keyboard/gamepad model/connection; build ID và Unity engine version.
- Website origin, protocol HTTPS/localhost, CDN/cache mode, build compression, WebGL template, Input System package và audio settings.
- Bài test: scene, vị trí spawn, mức âm lượng thiết bị, âm lượng game, ánh sáng/điều kiện thực nghiệm.
- Trạng thái **trước thao tác**: trang tải tới bước nào, canvas focus, keyboard/gamepad được nhận diện chưa, AudioSource gọi phát chưa, có nghe được không.
- **Event đầu tiên**: pointer, click, key, gamepad hay touch; vị trí bấm (trong canvas, nút HTML, iframe), thời điểm, UI/gameplay phản ứng.
- Trạng thái **ngay sau** và **sau reload**: audio có phát, action có chạy, input có lặp, console/network có lỗi, cache có lấy đúng build version không.

Nên có **hai lượt trong mỗi trình duyệt**: (a) profile/cache trống (*cold load*) và (b) tải lại cùng build; sau khi sửa release có thêm (c) **đổi build version**, kiểm cache không giữ file cũ. Không trộn các lần đo khác browser/OS và không tự gọi lần reload là fresh install.

## 2. Unity WebGL, audio và user activation

### 2.1. Vì sao audio có thể im lặng ở frame đầu?

Trên browser, Unity WebGL phụ thuộc vào khả năng phát audio của môi trường web, thông thường qua **Web Audio API** hoặc các cơ chế mà phiên bản engine sử dụng. Trình duyệt có thể khởi tạo hoặc giữ một **AudioContext** trong trạng thái `suspended` tới khi có cử chỉ người dùng hợp lệ.

Ví dụ:

```text
Load game
  → AudioSource.Play() tại Start
  → Browser chưa cho phép phát
  → không nghe thấy intro SFX

User nhấn nút "Bật âm thanh"
  → trình duyệt công nhận gesture
  → audio context có thể resume
  → game phát âm test từ chính callback tương tác
  → người thử nghe và xác nhận
```

**Không giả định SFX đã bị chặn ở Start sẽ tự phát lại sau đó.** Với UI quan trọng, đợi thao tác thích hợp rồi phát tín hiệu mới. Đối với nhạc nền, nên cung cấp nút bật/tắt tiếng rõ và khôi phục qua logic phù hợp sau khi audio đã được phép chạy.

### 2.2. Thế nào là bằng chứng âm thanh hoạt động?

Bốn phép kiểm khác nhau:

1. **Unity logic:** có log/event cho việc yêu cầu phát một `AudioClip` có tồn tại?
2. **Audio system:** `AudioSource` có bật, không bị mute, volume/mixer không bằng 0, `AudioListener` hợp lệ?
3. **Browser policy:** có cảnh báo autoplay trong Console/Media diagnostics không? AudioContext có thể ở `suspended` hay đã `running`?
4. **Tai người thử:** trên **thiết bị/loa/tai nghe đang dùng**, có nghe đúng âm, không bị ngắt do đổi tab/focus không?

`AudioSource.isPlaying` hoặc event “đã gọi PlayOneShot” **không đủ chứng minh âm thực sự nghe được**. Cần thử bằng tai trong kịch bản cần xác nhận âm thanh; Media/Console/AudioContext diagnostics chỉ là bằng chứng hỗ trợ. Không dựa vào đường dẫn nội bộ giả định của `AudioContext` trong bản Unity khác version; nếu cần quan sát state bằng JavaScript, tạo diagnostics bằng API/bridge được package đang dùng hỗ trợ.

### 2.3. UX được phép mở khóa audio nhưng không nuốt input

Một thiết kế thực tế:

- Menu khởi động có nút rõ: **“Bật âm thanh và bắt đầu”**, không tự động phát nội dung có tiếng trước khi người dùng tương tác.
- Khi người chơi chọn nút bằng pointer/touch (hoặc keyboard nếu browser công nhận), **trong chính callback trực tiếp** thử phát một âm ngắn và khởi động luồng audio phù hợp. Tránh để một tác vụ async quá dài chen giữa gesture và thao tác resume/phát do browser có thể mất ngữ cảnh activation.
- Hiển thị trạng thái “Đang tắt âm”/“Bật âm”, kể cả khi việc phát bị từ chối; cho phép thử lại mà không reload trang.
- Nếu một người không thể hoặc không muốn bật tiếng, **text, caption và visual cue** vẫn cung cấp thông tin gameplay quan trọng.
- Không coi việc người chơi tắt âm lượng trình duyệt/hệ điều hành là lỗi của Unity; kiểm tra volume/mute bên ngoài game một cách tôn trọng lựa chọn người dùng.

**Không dùng mẹo tự phát âm câm rồi cho rằng mọi trình duyệt sẽ mở khóa:** browser policy thay đổi, một số environment không cho autoplay, và hành vi của embedded iframe còn chịu permission policy. Nút do người dùng kích hoạt là phương án UX minh bạch hơn.

## 3. Điều khiển trước và sau thao tác đầu tiên

### 3.1. Keyboard và focus

Trong WebGL, bàn phím có thể được tiêu thụ bởi trình duyệt (ví dụ phím Space cuộn trang, Tab đổi focus, phím tắt của browser). Unity thường cần vùng canvas hoặc UI tương ứng có **focus**, action map đã bật và EventSystem/Input System hoạt động.

Checklist:

- Canvas đã nhận click/touch và **focus** chưa?
- Có text input/HTML overlay đang giữ bàn phím không?
- `PlayerInput` hoặc InputAction đang **enabled** không? Control Scheme phù hợp với keyboard hay gamepad?
- EventSystem/UI Input Module có thể tiêu thụ Submit trước gameplay; đó có thể là hành vi mong muốn ở menu.
- Phím đầu tiên có làm **focus** mà chưa chạy gameplay? Nếu có, UI cần cho biết trạng thái và tránh làm người chơi bấm lặp nguy hiểm.
- Sau khi chuyển tab rồi quay lại, có trạng thái phím giữ “kẹt” hoặc focus mất không?

Một số phiên bản Unity WebGL có API liên quan **capture all keyboard input** để quyết định keyboard events được giữ ở canvas hay tác động tới phần tử HTML của trang. Không bật/tắt cơ chế này vô điều kiện: nếu game nằm trong trang có biểu mẫu hoặc trợ năng, việc “bắt toàn bộ keyboard” có thể làm người dùng không điều khiển được các thành phần ngoài canvas. Kiểm tra API theo phiên bản Unity và thiết kế focus của WebGL template.

### 3.2. Gamepad và action maps

Gamepad trên WebGL thường dựa vào khả năng hỗ trợ **Gamepad API** của trình duyệt và hệ thống input mà Unity cung cấp. Một tay cầm kết nối ở hệ điều hành **chưa chắc** đã được browser trả cho trang trước khi người dùng tương tác. Tùy trình duyệt và cài đặt, nhận diện/mapping có thể khác nhau.

Điều cần đo:

- `Gamepad.current` hoặc danh sách thiết bị Input System có xuất hiện trước/sau event đầu không? (Khi dùng Input System package.)
- Thao tác Select/Submit thực tế là **button nào** trên tay cầm? Có chạy một lần hay double-trigger?
- Có xử lý **hotplug** (rút/cắm, Bluetooth reconnect) và chuyển keyboard ↔ gamepad trong cùng phiên?
- Menu có đúng **focus/navigation** khi người dùng không dùng chuột?
- Bấm nút gamepad đầu tiên có mở khóa audio trên browser này không, hay vẫn cần gesture pointer/keyboard?
- Khi tab mất focus, gamepad vẫn gửi button state hay game dừng/pause như chính sách sản phẩm?

Đừng viết `#if UNITY_WEBGL` rồi mặc định chỉ dùng keyboard. Một nền tảng không quyết định thiết bị input người chơi đang cầm. Thử cả **keyboard thuần**, **gamepad trước khi mở trang**, **gamepad gắn sau khi trang đã tải**; test mapping bằng Input System trên Player build chứ không chỉ Editor Play Mode.

### 3.3. Trạng thái browser/tab khác với trạng thái scene

`OnApplicationFocus` và `OnApplicationPause` có thể giúp Unity biết một số thay đổi, nhưng tín hiệu/thứ tự trong WebGL bị ảnh hưởng bởi browser và phiên bản Unity. Browser còn có Page Visibility API, focus của iframe/canvas và chính sách throttling tab nền. Không dùng riêng một callback Unity làm bằng chứng đầy đủ rằng tab bị ẩn hoặc thiết bị input biến mất.

Khi người dùng đưa game xuống nền:

- Dừng/giảm simulation theo chính sách, không để input kẹt.
- Âm thanh có thể bị browser suspend/mute, cần xử lý khi quay lại nếu chính sách audio yêu cầu.
- Nhạc/gameplay không nên tự phát lại trái lựa chọn tắt tiếng của người dùng.
- Với multiplayer, không suy “mất focus = mất mạng”; transport/session timeout phải được xử lý riêng.
- Sau resume, thử **một thao tác điều khiển và một sự kiện âm thanh** thực tế, không chỉ đọc `Application.isFocused`.

## 4. Đặt probe C# để ghi đúng thời điểm

Dùng một prefab hoặc panel UI thử nghiệm `WebGLFirstActionLab`. Nó có một vùng có thể click/touch, `AudioSource`, clip ngắn và text hiển thị trạng thái. Trong Inspector, gắn một `InputActionReference` đã cấu hình cho hành động `Submit`/`Interact` và được **InputActionManager/PlayerInput quản lý enable**.

File `BrowserFirstActionProbe.cs` dưới đây **không tự unlock AudioContext bằng JS**; nó giúp ghi **Unity nhận hành động khi nào và có yêu cầu phát tiếng hay không**. Cần nghe thật và kiểm tra Console/Media của browser để xác nhận tiếng.

```csharp
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;

public sealed class BrowserFirstActionProbe :
    MonoBehaviour, IPointerDownHandler
{
    [SerializeField] private AudioSource audioSource;
    [SerializeField] private AudioClip clickClip;
    [SerializeField] private TMP_Text status;
    [SerializeField] private InputActionReference interactAction;

    private bool firstUnityActionSeen;
    private int pointerCount;
    private int actionCount;

    private void OnEnable()
    {
        // Action phải được enable bởi PlayerInput/InputActionManager.
        if (interactAction != null && interactAction.action != null)
            interactAction.action.performed += OnInteractPerformed;

        WriteStatus("Loaded: chưa có thao tác vào Unity.");
    }

    private void OnDisable()
    {
        if (interactAction != null && interactAction.action != null)
            interactAction.action.performed -= OnInteractPerformed;
    }

    public void OnPointerDown(PointerEventData eventData)
    {
        pointerCount++;
        MarkFirstAction("PointerDown");

        // Gọi trực tiếp từ event pointer của người dùng.
        // Browser có thể cần thao tác này mới cho phát tiếng.
        RequestShortSound("pointer");
    }

    private void OnInteractPerformed(
        InputAction.CallbackContext context)
    {
        actionCount++;

        string device = context.control != null &&
                        context.control.device != null
            ? context.control.device.displayName
            : "unknown";

        MarkFirstAction("InputAction from " + device);

        // Test cả keyboard và gamepad. Lưu ý: gamepad button
        // không chắc đã là gesture mở khóa audio ở browser.
        RequestShortSound("action:" + device);
    }

    private void MarkFirstAction(string source)
    {
        if (firstUnityActionSeen) return;

        firstUnityActionSeen = true;
        Debug.Log("[FirstAction] first=" + source, this);
    }

    private void RequestShortSound(string source)
    {
        if (audioSource == null || clickClip == null)
        {
            WriteStatus("Thiếu AudioSource/AudioClip.");
            return;
        }

        audioSource.PlayOneShot(clickClip);
        WriteStatus(
            "Sound requested by " + source +
            " | pointer=" + pointerCount +
            " | action=" + actionCount);

        // Không gọi đây là "audio đã phát thành công".
        // Cần xác nhận qua tai người thử và browser diagnostics.
    }

    private void WriteStatus(string message)
    {
        if (status != null)
            status.text = message;

        Debug.Log("[FirstAction] " + message, this);
    }

    private void OnApplicationFocus(bool hasFocus)
    {
        Debug.Log("[FirstAction] focus=" + hasFocus, this);
    }

    private void OnApplicationPause(bool isPaused)
    {
        Debug.Log("[FirstAction] paused=" + isPaused, this);
    }
}
```

### 4.1. Cách dùng probe không làm sai thí nghiệm

1. Tạo `Canvas` có `EventSystem`/Input System UI module theo package đang dùng. Tạo `Image` hoặc `Button` với vùng nhận raycast/PointerDown, gắn `BrowserFirstActionProbe` lên object nhận event; đảm bảo `Raycast Target` hoạt động.
2. Gán `AudioSource` và `AudioClip` ngắn, âm lượng phù hợp. Gán TMP text để thấy yêu cầu âm thanh; không dùng nhạc nền dài làm clip kiểm tra.
3. Tạo `InputActionReference` cho `Interact` trên keyboard và gamepad. **Không** đồng thời bật cả `PlayerInput` và tự enable action ở một chỗ khác mà không biết nơi nào sở hữu lifecycle.
4. Build WebGL, chạy trên web server đúng cấu hình; không dùng `file://` để đánh giá resource loading và browser policies.
5. Trong Browser X/Y, ghi log trước click đầu, click vào vùng thử, nhấn bàn phím, nhấn gamepad; phân biệt log `first`, `Sound requested` với **âm thanh thật nghe được**.
6. Tải lại trang, thử thứ tự **gamepad đầu tiên**, rồi **pointer đầu tiên**. Việc pointer sau đó làm âm phát được chỉ là bằng chứng cần kiểm tra audio activation, **không đủ để chứng minh mọi trình duyệt có luật giống nhau**.

**Lưu ý có thể nhận hai events từ một thao tác:** một click UI đồng thời kích hoạt `IPointerDownHandler` và action Submit tùy binding/focus. Bảng đo phải ghi **event ID và số lần callback** để tránh nhầm một cử chỉ thành hai lần gameplay. Nếu clip được gọi hai lần, xem routing/suppression của UI và Input System; không chặn tất cả callback mù quáng vì có thể làm mất gamepad.

**Điểm giới hạn:** Test này dùng các API của Input System package và TextMeshPro; phải có assembly/package references đúng. Nó không introspect Web Audio context; nếu browser từ chối phát, probe vẫn log **request**, vì script không thể xác nhận tai người chơi có nghe. Với bản production, không giữ log nóng trong `Update`, không hiển thị diagnostics nội bộ trong UI người dùng.

## 5. Ma trận hai trình duyệt: trước, sau và reload

Chọn **hai trình duyệt thực sự thuộc phạm vi hỗ trợ của sản phẩm** (ví dụ một bản Chrome và một bản Firefox hiện được dự án hỗ trợ trên hệ điều hành thử). Không suy rằng Chrome/Firefox trên desktop đại diện mọi browser mobile; nếu game hỗ trợ Safari/iOS hay Android browser, bổ sung test thiết bị thật.

### 5.1. Các bước cố định cho mỗi trình duyệt

Thực hiện riêng cho Browser X và Browser Y, mỗi bên với **cache/site data đã làm sạch theo quy trình test** và cùng phiên bản build:

| Bước | Thao tác | Bằng chứng cần ghi |
| --- | --- | --- |
| **B0** | Mở URL trong profile/cache sạch; chưa click vào trang | Loader/scene có chạy? Console, Network, output audio/video mặc định |
| **B1** | Trước thao tác đầu tiên: kiểm UI focus, thiết bị keyboard/gamepad, mute/audio | Chưa phát/đã phát? Action active chưa? Không suy diễn |
| **B2** | Click/touch vào vùng thử hoặc nút “Bật âm thanh” | Có PointerDown? Audio request? Có nghe SFX thật? |
| **B3** | Nhấn Interact trên keyboard sau B2 | Unity action nhận không? Browser có scroll/đổi focus? |
| **B4** | Nhấn cùng action trên gamepad sau B2 | Được nhận đúng thiết bị, đúng số lần; không nhầm UI/gameplay |
| **B5** | Blur/focus: chuyển tab, quay lại, thử lại âm thanh và input | Không stuck input, không tự bật tiếng trái setting |
| **B6** | Reload cùng build | Xác nhận lại audio policy và keyboard/gamepad, cache/response headers |
| **B7** | Mở lại với build version mới và cache kiểm soát | Không còn file Build cũ/hỗn hợp loader–wasm–data |
| **B8** | Thử gamepad là thao tác đầu tiên trong lượt sạch khác | Browser có nhận gamepad và cho audio chưa? Nếu không, pointer/keyboard còn cứu được? |

**B0 là trạng thái trước user gesture**, không nhất thiết có gamepad được browser expose. **B2/B3/B4 là các thao tác độc lập**, mỗi lần phải ghi event và trạng thái tương ứng. Nếu muốn so “keyboard trước pointer” với “pointer trước keyboard”, sử dụng **hai lượt load sạch tách biệt**; không tự coi event lần hai trong một lượt là “thao tác đầu tiên”.

### 5.2. Bảng ghi chép mẫu, chưa phải số đo

| Browser / lượt | Trước thao tác | Thao tác đầu | Input sau thao tác | Âm nghe được? | Reload | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| X / cold | Điền từ thực nghiệm | Pointer | Điền log action | Người thử xác nhận | Kiểm headers/cache | PASS/FAIL theo tiêu chí |
| X / cold khác | Điền từ thực nghiệm | Gamepad | Device/mapping được ghi | Không mặc định có | Kiểm lại | PASS/FAIL |
| Y / cold | Điền từ thực nghiệm | Pointer | Điền log action | Người thử xác nhận | Kiểm headers/cache | PASS/FAIL |
| Y / cold khác | Điền từ thực nghiệm | Keyboard | Focus và mapping | Người thử xác nhận | Kiểm lại | PASS/FAIL |

Không tự điền “PASS” theo browser nổi tiếng; **phải chạy**. Mỗi case nên ghi timestamp/record ngắn, browser Console warnings và hành động người thử. Dùng âm/video test **hợp pháp có sẵn trong dự án**, không tải nội dung ngoài chỉ để thêm trang trí.

## 6. Chẩn đoán WebGL Brotli trước khi quy lỗi cho Input/Audio

Trong tình huống `kiem-thu-ban-dung`, **máy chủ thử phân phối các file nén Brotli nhưng thiếu thông tin mã hóa nội dung, và không bật giải nén dự phòng**. Đây là lỗi **phục vụ build**, có thể khiến browser không giải mã đúng JavaScript/WebAssembly/data để chạy Unity. Khi app chưa load xong, không thể kết luận “gamepad không hoạt động” hoặc “WebGL mute vì autoplay”.

### 6.1. Header phải mô tả nội dung thật

Giả sử build Unity WebGL xuất ra các file `*.br` đã được nén bằng Brotli. Với một server phục vụ file nén sẵn theo đúng cấu hình và browser hỗ trợ Brotli, các response điển hình cần:

| Tệp ví dụ | `Content-Encoding` | `Content-Type` của nội dung gốc |
| --- | --- | --- |
| `Build/game.framework.js.br` | `br` | `application/javascript` |
| `Build/game.wasm.br` | `br` | `application/wasm` |
| `Build/game.data.br` | `br` | `application/octet-stream` |
| `Build/game.symbols.json.br` (nếu có) | `br` | `application/json` |

**`Content-Encoding: br`** thông báo bytes đã được Brotli-compress để browser giải nén ở tầng HTTP; **`Content-Type`** mô tả loại dữ liệu **sau khi giải nén**, không đặt bừa `application/brotli` cho wasm. Một số tên file/pipeline khác sẽ dùng gzip hoặc nén runtime: phải đối chiếu **định dạng tệp thật và cách Unity WebGL Loader của build ấy yêu cầu**, không áp header `br` lên file chưa nén.

Với **Brotli compression không bật Decompression Fallback**, server cần gửi header nén đúng. Nếu thiếu, browser có thể cố parse **bytes nén** thành JavaScript/wasm/data, dẫn đến lỗi load/compile. Nếu CDN đã giải nén nội dung trước khi trả, **không** gắn `Content-Encoding: br` sai với bytes thực. Trường `Content-Length` nếu có phải tương ứng thực tế với bytes được chuyển theo HTTP, không được hard-code kích thước chưa nén.

### 6.2. Cách điều tra qua Developer Tools

1. Mở tab **Network** trước khi reload, bật giữ log nếu cần và kiểm đúng origin/bản build.
2. Xem response của `.js.br`, `.wasm.br` và `.data.br`: status code, response headers, `Content-Encoding`, `Content-Type`, size/transferred và cache status.
3. So với **build output thật**: tệp có thực sự là Brotli-compressed không? Nếu response ghi `br`, browser có nhận bytes đúng định dạng không?
4. Kiểm Console xem có lỗi parse, WebAssembly compile, decompression hoặc MIME thay vì chỉ nhìn một dòng “Unity failed to load”.
5. Sửa cấu hình web server/CDN cho đúng loại tệp. Với WebAssembly, MIME `application/wasm` giúp trình duyệt thực hiện đường tải/compile phù hợp.
6. Nếu phục vụ cùng URL với nhiều bản encoding theo negotiation, cache/proxy phải tôn trọng `Accept-Encoding`; dùng `Vary: Accept-Encoding` khi cấu hình content negotiation phù hợp.
7. Reload với cache được kiểm soát, xác nhận loader và scene hoạt động **trước khi** kiểm âm thanh và điều khiển.

**Ví dụ thông điệp kiểm tra:** server đáp `Content-Encoding: br`, `Content-Type: application/wasm` cho `game.wasm.br`; file `game.framework.js.br` đáp `Content-Type: application/javascript`; `game.data.br` đáp `application/octet-stream`. Đây là mẫu **mục tiêu**, không chứng minh server của nhóm đã sửa nếu chưa inspect response thật.

### 6.3. Cache khi đổi phiên bản

Một lần sửa header không đủ nếu browser/CDN vẫn trả file cũ:

- Ghi **build ID/content hash** của HTML loader, JS, wasm, data, Addressables bundles.
- Dùng chiến lược **versioned/hashed filenames** cho nội dung bất biến khi có thể; cấu hình cache lâu cho tệp có hash và cache ngắn/revalidate cho HTML/bootstrap theo kế hoạch phát hành.
- Khi cần, thực hiện invalidate/purge CDN theo quy trình; không tự động xóa mọi cache người dùng làm biện pháp lâu dài.
- Sau đổi build, kiểm Network xem **loader, wasm, data và asset catalog** thuộc cùng bản tương thích, không trộn file cũ/mới.
- Thử một lượt **cache sạch** và một lượt **reload**, cả Browser X/Y; ghi version trong UI/log để biết đang chơi bản nào.

Nếu trình duyệt tải file từ **memory/disk cache**, HTTP response headers ở Network có thể không giống một lần tải từ server mới; có thể cần disable cache/clear site data **cho lượt chẩn đoán**, rồi lại thử cache thường để kiểm chính sách phát hành. Đừng dùng “nhấn F5 là chạy” làm bằng chứng đúng server configuration.

## 7. Vì sao cần đối chiếu với bản Android/iOS?

WebGL có browser policies, còn Player Android/iOS có lifecycle, file save, permission, signing và các trình đóng gói khác. Trường hợp trong `kiem-thu-ban-dung` dùng **bản 41 và 42**: bản 41 có hồ sơ **3 màn đã mở, 20 pha lê**; bản 42 thêm tùy chọn **giảm chuyển động**. Chạy **hai tuyến độc lập**:

1. **Cài mới bản 42:** không dùng dữ liệu `3 màn/20 pha lê` làm kỳ vọng của cài mới nếu chưa tạo hồ sơ đó trong chính tuyến test. Kiểm onboarding, lựa chọn giảm chuyển động, điều khiển, audio và save mới.
2. **Nâng cấp 41 → 42:** bắt đầu từ **bản sao hồ sơ gốc** chứa đúng 3 màn và 20 pha lê, xác nhận trước nâng cấp, cài bản 42 bằng đường upgrade chính thức, rồi kiểm **giữ nguyên tiến trình**. Không uninstall/reset app giữa đường mà gọi đó là nâng cấp.

Giữ cùng **scene, đường đi, độ sáng màn hình** và điều kiện thử đã nêu. Ghi mã máy, OS, engine version, build variant, thời điểm, lỗi, bản 41/42, quality setting và cả trạng thái giảm chuyển động. Một số nền tảng làm thay đổi hành vi khi battery saver/thermal profile được kích hoạt; ghi nhận điều đó nếu có bằng chứng.

### 7.1. Bảng số liệu giả lập của bài

| Thiết bị | P95 phút đầu | P95 phút 20 | Bộ nhớ đỉnh | Kết quả nâng cấp 41→42 |
| --- | ---: | ---: | ---: | --- |
| **Android A** | **26 ms** | **31 ms** | **640 MB** | Giữ **3 màn, 20 pha lê** |
| **Android B** | **30 ms** | **46 ms** | **920 MB** | Giữ **3 màn, 20 pha lê** |
| **iOS C** | **21 ms** | **27 ms** | **700 MB** | Giữ **3 màn, chỉ 10 pha lê** |

Ngân sách do nhóm đặt: **P95 ≤ 33,3 ms** (ở các thời điểm được đo), **bộ nhớ đỉnh ≤ 800 MB** và **không mất tiến trình**. Khi triển khai thật, phải ghi P95/bộ nhớ **cho cả tuyến cài mới và tuyến nâng cấp**. Bảng giả lập trên chỉ cho một bộ mẫu/thiết bị cùng kết quả nâng cấp, **không đủ để suy kết quả cài mới riêng**.

**Đánh giá đúng dữ kiện:**

- **A: PASS ba điều kiện đã cho.** `26 ≤ 33,3`, `31 ≤ 33,3`, `640 ≤ 800`; tiến trình đủ 3 màn và 20 pha lê.
- **B: FAIL hai ngân sách.** P95 phút 20 `46 > 33,3`, bộ nhớ `920 > 800`; tuy tiến trình được bảo toàn, B không đạt để mở rộng rollout.
- **C: FAIL dữ liệu.** P95 `21/27 ≤ 33,3`, peak `700 ≤ 800` nhưng pha lê `20 → 10`, mất **10 pha lê**. Hiệu năng đạt **không bù** được lỗi mất tiến trình.

P95 **không phải FPS trung bình**: P95 là ngưỡng thời gian mà khoảng 95% frame trong cửa sổ đo không vượt quá, theo cách công cụ tính; FPS trung bình không mô tả đầy đủ frame spike. Ngân sách 33,3 ms xấp xỉ nhịp 30 FPS, nhưng vẫn cần xem pacing, độ dài cửa sổ và thống kê GPU/CPU thật.

**Không đổ lỗi cho nhiệt độ khi chỉ thấy `30 → 46 ms` trên Android B.** Ghi nhiệt/trạng thái throttling do thiết bị báo **nếu có**, cùng CPU/GPU frame time, memory, GC, loading, nền ứng dụng và power mode. Nhiệt chỉ là một giả thuyết cần bằng chứng, không được suy ra từ thời gian khung hình tăng.

### 7.2. Cần bằng chứng nền tảng nào?

| Đích | Bằng chứng phát hành/upgrade | Vì sao liên quan |
| --- | --- | --- |
| **Android** | **Merged AndroidManifest** sau Gradle merge, đúng **build variant** (debug/release hoặc flavor) và nhật ký cài nâng cấp | Manifest/quyền/activity/provider thực có thể khác file template; variant ảnh hưởng config |
| **iOS** | **Bundle identifier**, cấu hình signing/entitlements trong dự án **Xcode**, log khởi động và kết quả upgrade trên **máy thử** | Tránh bản 42 được cài như app khác hoặc data container không giống đường dự kiến |
| **WebGL** | Response headers của Brotli, cache/loader/wasm/data, Console, input/audio trước–sau gesture ở **hai browser** | Lỗi server hoặc browser policy không lộ khi chỉ chạy Editor |
| **Cả ba** | Build ID, Unity engine version, OS/device, logs không có secrets, kết quả save/UI/audio/input | Đảm bảo có thể tái hiện và so đúng build |

**Không đưa khóa ký, private certificate, provisioning secret, access token hoặc tài liệu account nhạy cảm vào bộ hồ sơ QA.** Ghi định danh/nhãn cấu hình và trạng thái hợp lệ đã xác minh, không đính kèm bí mật ký.

### 7.3. Kiểm tra hành vi thiết bị thật

Trên Android/iOS bản 42, kiểm tra **nút sát mép màn hình** khi đổi hướng portrait/landscape, safe area/notch và layout sau resume. Đưa ứng dụng **về nền giữa lúc tải scene**, rồi trở lại: scene phải hoàn tất hoặc recover rõ, không nhân GameObject/EventListener, không để save ở trạng thái nửa ghi.

Tùy chọn **giảm chuyển động** phải có hành vi quan sát được: hạn chế screen shake/camera bob/flash/transition nặng theo thiết kế, không làm mất dấu hiệu gameplay bắt buộc. So trước/sau đổi option, sau restart và sau upgrade. Không suy rằng người chơi vừa đổi orientation trên thiết bị có nghĩa WebGL sẽ xử lý tương tự.

**Việc nào chỉ xác minh được trên thiết bị:** Android merged manifest/build variant và upgrade install thực; iOS signing, app identity và data retention qua update thật; nhiệt/battery/OS lifecycle; audio device output và input keyboard/gamepad trên browser/thiết bị thật. Editor mock chỉ thử **logic**, không chứng minh policy của browser hoặc store/OS.

## 8. Thiết kế bài kiểm thử tự động và thủ công

### 8.1. Cách ghi observation không lẫn với suy luận

Dùng ba cấp:

- **Fact:** “Browser X trả `game.wasm.br` thiếu `Content-Encoding`”, “Android B P95 phút 20 = 46 ms”, “iOS C còn 10 pha lê”.
- **Hypothesis:** “Browser chưa unlock Web Audio”, “Android B có thể throttling”, “iOS C có thể lỗi migration key”.
- **Next test:** “Sửa header rồi tải sạch”, “Đọc thermal report và CPU/GPU marker”, “Dùng bản sao save41, trace migrate/load/save từng bước”.

Đừng viết “nguyên nhân đã biết” khi chưa có phép thử phân biệt giả thuyết. Đặc biệt, khi trang WebGL không load, phải sửa **Content-Encoding/Content-Type** trước khi diễn giải âm thanh/keyboard.

### 8.2. Mã C# thuần để đánh giá ba máy

Đặt trong runtime/test assembly để chạy unit test mà không cần thiết bị thật. Nó **đánh giá dữ kiện**, không đo P95 hoặc bộ nhớ thay công cụ:

```csharp
public readonly struct ReleaseObservation
{
    public readonly double P95FirstMinuteMs;
    public readonly double P95Minute20Ms;
    public readonly double PeakMemoryMB;
    public readonly int UnlockedLevelsAfterUpgrade;
    public readonly int CrystalsAfterUpgrade;

    public ReleaseObservation(
        double first, double minute20, double peakMb,
        int levels, int crystals)
    {
        P95FirstMinuteMs = first;
        P95Minute20Ms = minute20;
        PeakMemoryMB = peakMb;
        UnlockedLevelsAfterUpgrade = levels;
        CrystalsAfterUpgrade = crystals;
    }
}

public readonly struct ReleaseVerdict
{
    public readonly bool FrameTimeOk;
    public readonly bool MemoryOk;
    public readonly bool ProgressOk;

    public bool AllOk => FrameTimeOk && MemoryOk && ProgressOk;

    public ReleaseVerdict(
        bool frameTimeOk, bool memoryOk, bool progressOk)
    {
        FrameTimeOk = frameTimeOk;
        MemoryOk = memoryOk;
        ProgressOk = progressOk;
    }
}

public static class ReleaseBudgetCheck
{
    public static ReleaseVerdict EvaluateUpgrade(
        ReleaseObservation observation)
    {
        bool frames =
            observation.P95FirstMinuteMs <= 33.3 &&
            observation.P95Minute20Ms <= 33.3;

        bool memory = observation.PeakMemoryMB <= 800.0;

        // Kỳ vọng của BẢN SAO hồ sơ 41 trong bài;
        // không áp cho tuyến cài mới.
        bool progress =
            observation.UnlockedLevelsAfterUpgrade == 3 &&
            observation.CrystalsAfterUpgrade == 20;

        return new ReleaseVerdict(frames, memory, progress);
    }
}
```

**Nên bổ sung validation đầu vào trong production** (thiếu số đo, NaN, âm, khoảng đo khác nhau, đơn vị MB/MiB, telemetry bất thường). Nếu giá trị P95 bị thiếu, không được tự coi là PASS chỉ vì phép so trong C# trả true/false ngoài mong muốn. Mẫu này chỉ chứng minh cách đọc ngân sách của **bài tập**, không thay điều kiện phát hành đa thiết bị.

Unit test:

```csharp
using NUnit.Framework;

public sealed class ReleaseBudgetCheckTests
{
    [Test]
    public void AndroidA_PassesThreeConditions()
    {
        var a = new ReleaseObservation(26, 31, 640, 3, 20);
        ReleaseVerdict result =
            ReleaseBudgetCheck.EvaluateUpgrade(a);

        Assert.IsTrue(result.FrameTimeOk);
        Assert.IsTrue(result.MemoryOk);
        Assert.IsTrue(result.ProgressOk);
        Assert.IsTrue(result.AllOk);
    }

    [Test]
    public void AndroidB_FailsFrameAndMemory()
    {
        var b = new ReleaseObservation(30, 46, 920, 3, 20);
        ReleaseVerdict result =
            ReleaseBudgetCheck.EvaluateUpgrade(b);

        Assert.IsFalse(result.FrameTimeOk);
        Assert.IsFalse(result.MemoryOk);
        Assert.IsTrue(result.ProgressOk);
        Assert.IsFalse(result.AllOk);
    }

    [Test]
    public void IosC_FailsProgressOnly()
    {
        var c = new ReleaseObservation(21, 27, 700, 3, 10);
        ReleaseVerdict result =
            ReleaseBudgetCheck.EvaluateUpgrade(c);

        Assert.IsTrue(result.FrameTimeOk);
        Assert.IsTrue(result.MemoryOk);
        Assert.IsFalse(result.ProgressOk);
        Assert.IsFalse(result.AllOk);
    }
}
```

Các test xác minh **phép ra quyết định từ dữ kiện mẫu**, không chạy Unity Player, không phát hiện lỗi migrate profile hay Web Audio. Bài thực hành cần thêm **Play Mode/device E2E** cho input, âm thanh, state machine tải scene và upgrade thật.

## 9. Quy trình khoanh vùng lỗi theo thứ tự ít tốn công

Giả sử nhóm báo: “Trình duyệt Y không có tiếng, gamepad không hoạt động, nút Start bấm lần đầu không có phản hồi”. Thứ tự đúng:

1. **WebGL build đã tải?** Kiểm Console/Network, Brotli headers và đúng asset version. Không debug Input System nếu loader chưa xong.
2. **UI/Canvas focus?** Click vùng game, kiểm EventSystem, action maps và browser dùng phím tắt.
3. **Unity có nhận event?** Probe log pointer/action, device name; so keyboard vs gamepad trước/sau gesture.
4. **Unity có yêu cầu audio?** Kiểm clip/mixer/AudioListener và callback Play; đừng kết luận nghe được từ log.
5. **Browser cho audio chạy?** Tìm cảnh báo autoplay, thử nút Enable Sound trực tiếp và nghe bằng thiết bị thực.
6. **Reload có khác không?** Chạy Browser X/Y với cache sạch và cache bình thường; kiểm đúng build.
7. **Background/focus có ảnh hưởng?** Chuyển tab, quay lại, kiểm các action bị giữ và trạng thái audio.
8. **So build settings:** đúng Unity engine/package/version và WebGL compression/template; nếu chỉ xảy ra trên một browser, ghi browser/OS version, không gán “Unity lỗi” khi chưa có repro đủ nhỏ.

### 9.1. Một số triệu chứng và phép thử phân biệt

| Triệu chứng | Có thể do | Phép thử |
| --- | --- | --- |
| Trang trắng, wasm không khởi tạo | Brotli header/MIME sai, 404 hoặc cache hỗn hợp | Network/Console + kiểm bytes trả về |
| Nhạc Start im, tiếng click sau pointer chạy | Autoplay/audio activation | So AudioContext policy và callback direct gesture |
| Có log PlayOneShot nhưng không nghe | Browser suspend, mixer/mute, thiết bị output | Thử Enable Sound + tai nghe/loa thực, volume |
| Keyboard chưa chạy tới click thứ hai | Canvas focus, HTML overlay, Input System disabled | Focus log, action.enabled, event target |
| Gamepad không xuất hiện lúc mới load | Browser privacy/user gesture, mapping, kết nối thiết bị | So device list trước/sau interaction và hotplug |
| Gamepad chạy nhưng UI không di chuyển focus | Thiếu UI action bindings/Navigation | Kiểm Input System UI module, EventSystem |
| Âm hoạt động rồi tắt sau đổi tab | Background audio suspension hoặc game pause policy | Blur/focus rồi thử âm và resume có chủ đích |
| Reload dùng hành vi cũ sau khi sửa | Cache/CDN hoặc asset catalog cũ | Kiểm build ID, headers, resource versions |
| Android B 46 ms sau 20 phút | CPU/GPU/GC/memory/thermal/network... | Profile và log nhiệt thật, không suy từ FPS |
| iOS C còn 10 pha lê | Save migration, storage key/account, nửa ghi, bản copy sai | Thử lại upgrade bằng bản sao 41 và trace state |

## 10. Bài thực hành có dữ kiện: `kiem-thu-ban-dung`

**Tên tình huống:** **Kiểm tra bản phát hành trên thiết bị**. Nhóm có bản **41** với hồ sơ **3 màn đã mở, 20 pha lê**; bản **42** thêm tùy chọn **giảm chuyển động**. Hai tuyến phải thử **độc lập**: cài mới 42 và nâng cấp 41→42. Trong từng tuyến, giữ cùng scene, đường đi và độ sáng màn hình; ghi mã máy, OS, Unity engine version, build variant, lỗi và nếu có thì **trạng thái nhiệt do thiết bị báo**.

### 10.1. Đề bài

Số liệu giả lập trên Android A/B và iOS C:

| Thiết bị | P95 phút đầu / phút 20 | Bộ nhớ đỉnh | Hồ sơ sau nâng cấp |
| --- | --- | ---: | --- |
| Android A | **26 / 31 ms** | **640 MB** | **3 màn, 20 pha lê** |
| Android B | **30 / 46 ms** | **920 MB** | **3 màn, 20 pha lê** |
| iOS C | **21 / 27 ms** | **700 MB** | **3 màn, 10 pha lê** |

Ngưỡng do nhóm đặt: **P95 ≤ 33,3 ms**, **peak memory ≤ 800 MB**, **không mất tiến trình**.

**Bằng chứng phát hành được yêu cầu:**

- Android: **merged Manifest**, **Gradle variant** và **nhật ký cài nâng cấp**.
- iOS: **định danh ứng dụng**, cấu hình **signing trong Xcode** và **log khởi động trên thiết bị**; **không đưa khóa ký** vào hồ sơ.
- WebGL: thử **hai trình duyệt**, cache trống rồi reload, quan sát điều khiển và âm thanh **trước/sau thao tác đầu tiên**. Máy chủ đang phục vụ tệp nén **Brotli** nhưng **thiếu thông tin mã hóa nội dung**, **không bật phương án giải nén dự phòng**.
- Tất cả: kiểm **nút sát mép sau đổi hướng**, chuyển app **về nền khi tải scene**, trạng thái âm thanh, bàn phím và gamepad trước/sau lần tương tác đầu.

**Yêu cầu thực hiện:**

1. Tạo **hai checklist riêng** cho cài mới 42 và nâng cấp 41→42. Mỗi checklist phải ghi dữ liệu khởi đầu/kỳ vọng riêng; không tự dùng 3 màn/20 pha lê cho tuyến clean install.
2. Dựa trên ngưỡng, chấm A/B/C theo **frame time**, **memory** và **giữ tiến trình**. Tính độ tăng P95 từ phút đầu tới phút 20 cho từng máy; không tự gán nguyên nhân cho nhiệt.
3. Nêu quyết định phát hành/mở rộng phù hợp với dữ kiện, và hành động khẩn cấp cho Android B và iOS C.
4. Lập một **ma trận Browser X/Y**: trước pointer/keyboard/gamepad, sau gesture đầu tiên, sau reload và sau khi đổi build version. Cần log gì để tách “không nhận input” khỏi “audio bị chặn”?
5. Sửa cấu hình phục vụ WebGL Brotli: nêu `Content-Encoding` và `Content-Type` cho `.js.br`, `.wasm.br`, `.data.br`; làm sao chứng minh response mới không dùng cache cũ?
6. Kiểm tra **âm thanh/keyboard/gamepad** trước/sau thao tác đầu: event nào là bằng chứng Unity nhận input; vì sao `AudioSource.PlayOneShot` không chứng minh nghe được tiếng; gamepad button có chắc unlock audio không?
7. Nêu bằng chứng **Android Manifest sau merge/Gradle variant** và **iOS bundle identity/Xcode signing/startup log**; mô tả vì sao không được lưu signing keys trong báo cáo.
8. Thiết kế ít nhất tám test bao phủ xoay hướng, safe area, app background giữa scene load, giảm chuyển động, save migration, browser audio, input focus, cache và build identity.
9. Đánh dấu bước nào **có thể unit test trong Editor** và bước nào **bắt buộc xác minh trên Player/browser/thiết bị thực**.

### 10.2. Tự đối chiếu

**Câu 1 – Hai tuyến:** clean install bản 42 dùng trạng thái mới của chính app và ghi baseline mới; upgrade cài bản 41, chuẩn bị và **sao chép dự phòng** hồ sơ 3 màn/20 pha lê, xác nhận trước khi nâng lên 42, rồi kiểm dữ liệu còn nguyên. Hai tuyến cần cùng scene/đường đi/độ sáng khi đo; **không trộn dữ liệu cài mới với kết quả upgrade**.

**Câu 2 – Chấm ngưỡng:**

| Thiết bị | P95 tăng | Frame ≤33,3 ms? | Peak ≤800 MB? | Save đúng? | Tổng |
| --- | ---: | --- | --- | --- | --- |
| **Android A** | `31 − 26 = 5 ms` | **PASS** | **PASS** | **PASS** | **PASS** |
| **Android B** | `46 − 30 = 16 ms` | **FAIL** phút 20 | **FAIL** | **PASS** | **FAIL** |
| **iOS C** | `27 − 21 = 6 ms` | **PASS** | **PASS** | **FAIL**, mất 10 pha lê | **FAIL** |

**Câu 3 – Quyết định:** **tạm dừng mở rộng phát hành** theo bài cho đến khi kiểm tra lại B và chạy lại **đường nâng cấp trên C bằng bản sao hồ sơ gốc**. Trên B, bổ sung CPU/GPU frame timing, Memory/GC, OS thermal state nếu có, power/battery và background activity; không quy lỗi cho nhiệt chỉ vì P95 tăng. Trên C, kiểm upgrade install, save schema/version, migration path, account/storage key và trước/sau các bước load–save bằng bản sao dữ liệu 41. A đạt các chỉ số **trong bảng mẫu**, không có nghĩa toàn bộ QA đã hoàn thành.

**Câu 4 – Hai browser:** mỗi browser có cold cache (trước first gesture), pointer/keyboard/gamepad lần đầu, sau gesture, blur/focus, reload và build update với cache có kiểm soát. Ghi focus, InputAction performed và device name, Unity audio request, browser autoplay warnings/AudioContext state nếu quan sát được, âm **nghe thật**, Network headers, build ID và resource cache status. Không tự điền PASS khi chưa chạy.

**Câu 5 – Brotli:** với tệp **thực sự được Brotli-compress** và **không có decompression fallback**, server phải đáp `Content-Encoding: br` cùng MIME đúng, ví dụ `application/javascript` cho `.js.br`, `application/wasm` cho `.wasm.br` và `application/octet-stream` cho `.data.br`. Mở Developer Tools Network sau sửa, kiểm response từ server/CDN, làm lượt cache sạch và lượt reload, kiểm build hash/version không trộn. **Không** gắn `br` nếu bytes trả về không còn là Brotli.

**Câu 6 – Input/audio:** event `OnPointerDown`/InputAction callback chứng minh Unity nhận event tương ứng; Device name xác nhận keyboard/gamepad nào. `PlayOneShot` chỉ chứng minh Unity **yêu cầu** phát, cần nghe/Media diagnostics để xác nhận audio thật. Một số browser không cho gamepad press làm user activation; thử nút bật âm bằng pointer/keyboard trong callback trực tiếp. Khi chưa có audio, **visual/captions** vẫn phải đưa đủ thông tin.

**Câu 7 – Native bằng chứng:** Android lấy Manifest **sau khi các manifest/plugin được merge** trong variant đang phát hành, cùng log cài update giữ app/data. iOS đối chiếu Bundle ID và signing/entitlements **của Xcode project đang build**, log khởi động và đường upgrade trên máy thử. **Không đưa private key, certificate secret hay tài khoản ký** vào tài liệu QA.

**Câu 8 – Ví dụ test:** (a) clean install 42; (b) upgrade 41→42 giữ 3 màn/20 pha lê; (c) đổi hướng và bấm nút sát mép/safe area; (d) background/resume khi scene loading; (e) tùy chọn giảm chuyển động không xóa cue gameplay; (f) Browser X/Y cold cache + reload + build update; (g) keyboard và gamepad trước/sau gesture; (h) audio trước/sau pointer/keyboard và khi mute; (i) WebGL `Content-Encoding`/MIME; (j) Android merged Manifest/Gradle logs; (k) iOS bundle/signing/save; (l) p95 phút 1/20, peak memory và nhiệt báo trên thiết bị.

**Câu 9 – Ranh giới:** trong Editor có thể unit test `ReleaseBudgetCheck`, UI layout rules, save migration function với bản dữ liệu mẫu và InputAction bindings ở mức logic; **không thể chứng minh** browser autoplay/Web Audio state, cache/CDN/Brotli response, gamepad browser permissions, Android merged manifest/update install, iOS signing/data container, thermal behavior hay âm thực sự từ loa chỉ bằng Editor. Những mục này phải xác minh trên **đích phát hành**.

### 10.3. Tiêu chí hoàn thành

- Phân biệt được **WebGL load**, **canvas focus**, **Unity Input Action** và **browser audio activation**; không nhầm thao tác người dùng với âm thanh đã nghe.
- Có ma trận **hai trình duyệt** kiểm trạng thái trước/sau thao tác đầu tiên, keyboard/gamepad, reload, background và cache.
- Chẩn đoán đúng server **Brotli thiếu Content-Encoding**, kiểm MIME và version cache trước khi gán lỗi cho game logic.
- Dùng sự kiện C# theo vòng đời `MonoBehaviour` và Input System để ghi thử nghiệm; tránh double callback và báo cáo giả.
- Áp đúng tình huống `kiem-thu-ban-dung`: hai tuyến cài mới/nâng cấp độc lập; A đạt mẫu, B vượt frame/memory, C mất tiến trình.
- Thu đủ bằng chứng merged AndroidManifest/Gradle, Xcode bundle/signing, device logs, UI orientation, app background, P95/memory và trạng thái nhiệt nếu có.
- Chặn mở rộng phát hành khi thiết bị không đạt; tách **dữ kiện–giả thuyết–phép thử tiếp theo**, không suy nguyên nhân từ một con số.

**Kết quả cần đạt:** người học xây được quy trình so sánh điều khiển và âm thanh của Unity WebGL trước/sau thao tác đầu tiên trên hai trình duyệt, biết phân biệt lỗi browser autoplay/focus/input với lỗi phân phối Brotli và cache, thiết kế probe C# và ma trận kiểm thử có bằng chứng, đồng thời dùng dữ liệu kiểm tra bản dựng Android/iOS để quyết định phát hành theo ngân sách hiệu năng và tính toàn vẹn tiến trình mà không đánh đồng các nền tảng.
