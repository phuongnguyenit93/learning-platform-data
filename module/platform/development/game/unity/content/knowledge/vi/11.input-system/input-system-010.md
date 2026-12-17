# Kiểm thử độ trễ, dead zone và thao tác trên thiết bị đích

## Mục tiêu bài học

Game có thể nhận đúng phím trong Unity Editor nhưng lại tạo cảm giác “đơ”, tự di chuyển khi cần analog ở vị trí giữa, hoặc bỏ sót cú chạm nhanh trên điện thoại. Những lỗi này thường chỉ lộ ra trên **thiết bị đích**: điện thoại Android/iOS, gamepad Bluetooth/USB, laptop cấu hình thấp hay màn hình có tần số quét khác nhau. Một game chơi được về mặt chức năng vẫn có thể không đáp ứng trải nghiệm điều khiển.

Bài thuộc chương **Nhập liệu** của module **GAME_UNITY**. Trong quy trình phát triển và phát hành game Unity, kiểm thử input phải gắn với C# và `MonoBehaviour`, scene, GameObject/prefab, vật lý, UI, hình ảnh, âm thanh, quản lý tài nguyên và ngân sách hiệu năng của chính thiết bị dự kiến phát hành.

Sau bài này, bạn có thể:

1. Phân biệt **độ trễ nhập liệu (input latency)**, **độ trễ phản hồi gameplay** và **độ trễ nhìn thấy trên màn hình (end-to-end)**.
2. Cấu hình `Input System` và chọn `Update Mode` phù hợp với `Update`/`FixedUpdate`, tránh bỏ sót hoặc xử lý lặp thao tác bấm nút.
3. Xác định ý nghĩa `StickDeadzone`, `AxisDeadzone`, `min`, `max`; đo stick drift và điều chỉnh ngưỡng hợp lý.
4. Sử dụng `Input Debugger`, timestamp `InputAction.CallbackContext.time` và Unity Profiler để tìm nguyên nhân gây trễ.
5. Lập ma trận thử nghiệm cho gamepad, bàn phím, chuột và cảm ứng trên **bản build thiết bị thật**.
6. Viết mã C# đo đạc nhẹ, có quy tắc thống kê và biết giới hạn của từng phương pháp.
7. Ghi nhận, phân loại và tái kiểm thử lỗi input sau khi tối ưu frame rate, vật lý hoặc giao diện.

> **Điểm quan trọng:** Input nhận được không đồng nghĩa người chơi đã nhìn thấy phản hồi. Một kết quả “callback nhanh” vẫn có thể đi kèm animation chậm, khung hình bị nghẽn, VSync hoặc hiển thị có độ trễ cao.

---

## 1. Chuỗi thời gian từ thao tác của người chơi đến phản hồi

Khi người chơi nhấn **Jump**, tín hiệu phải đi qua nhiều tầng. Chúng không được tính vào một khái niệm “độ trễ” duy nhất nếu chưa xác định điểm bắt đầu và kết thúc đo.

~~~mermaid
flowchart LR
    A["Người chơi<br/>chạm/nhấn"] --> B["Thiết bị và OS<br/>lấy mẫu/gửi sự kiện"]
    B --> C["Unity Input System<br/>xếp hàng & xử lý event"]
    C --> D["InputAction/Callback<br/>đọc và ghi trạng thái"]
    D --> E["Gameplay<br/>Update/FixedUpdate"]
    E --> F["Render<br/>CPU/GPU/VSync"]
    F --> G["Màn hình<br/>hiển thị phản hồi"]
~~~

Một cách phân loại hữu ích:

| Chỉ số | Điểm bắt đầu | Điểm kết thúc | Ý nghĩa |
| --- | --- | --- | --- |
| **Input event → callback** | Timestamp của input event/action trong hệ thống input | Lúc callback C# được thực thi | Phản ánh phần **chờ xử lý trong hệ thống** và việc lên lịch; **không phải tổng độ trễ vật lý**. |
| **Callback → gameplay state** | Lúc callback nhận input | Lúc mã gameplay đổi velocity/trạng thái | Độ trễ do kiến trúc mã, quy trình update và các bước gameplay. |
| **Input → frame hiển thị** | Thao tác vật lý của người chơi | Frame đầu tiên hiển thị phản hồi | Độ trễ **end-to-end / input-to-photon**, phù hợp cảm nhận thực tế. |
| **Frame time / hitches** | Bắt đầu frame | Hoàn thành xử lý frame theo công cụ đo | Không đo trực tiếp latency, nhưng tác động đến thời điểm phản hồi được hiển thị. |
| **Miss / duplicate / false trigger** | Tập thao tác có chủ ý | Số hành động gameplay ghi nhận | Đo **độ tin cậy nhập liệu**, không chỉ tốc độ. |

### Ví dụ diễn giải

Ở **60 FPS**, một frame lý tưởng kéo dài khoảng:

\[
1000 / 60 \approx 16.67\ \text{ms}.
\]

Ở **30 FPS**, mỗi frame lý tưởng là khoảng `33.33 ms`; ở **120 FPS**, khoảng `8.33 ms`. Nếu một hành động bị trì hoãn thêm ba frame ở 60 FPS, riêng thời gian chờ khung hình đã gần `50 ms`, chưa tính OS, thiết bị và hiển thị. Các con số chỉ là **quy đổi thời gian**, không phải kết quả đo hay cam kết độ trễ của Unity.

Ví dụ người chơi nhấn nút ở thời điểm `t = 1000 ms`:

~~~text
1000 ms  : người chơi thực sự nhấn nút
1008 ms  : input được Unity ghi nhận / timestamp sự kiện
1017 ms  : InputAction callback bắt đầu xử lý
1033 ms  : gameplay mới cập nhật trạng thái có thể render
1050 ms  : phản hồi xuất hiện trên màn hình
~~~

Trong ví dụ **giả định** này, `callback - event timestamp = 9 ms` nhưng **end-to-end = 50 ms**. Không được báo cáo “độ trễ input là 9 ms” mà quên điểm đầu/cuối của phép đo. Đây cũng là lý do game phản hồi chậm có thể không phải do riêng Input System.

## 2. Chuẩn bị dự án và bộ test tái lập được

### 2.1. Cấu hình Input System

1. Mở **Window > Package Manager**, xác nhận đã cài package **Input System** phù hợp với Unity Editor của dự án.
2. Mở **Edit > Project Settings > Player > Other Settings > Active Input Handling**, chọn chế độ có **Input System Package** theo yêu cầu dự án (một số project chọn **Both** để chuyển đổi từ hệ thống input cũ; có chi phí và rủi ro đọc hai lần nếu code lẫn cả hai).
3. Mở **Edit > Project Settings > Input System Package** (tên mục có thể thay đổi theo phiên bản package), kiểm tra **Input Settings > Update Mode**, **Default Deadzone Min/Max**, **Button Press Point** và các tùy chọn liên quan.
4. Tạo một **Input Actions** asset với map `Gameplay` chứa các action `Move` (Value, Vector2), `Jump` (Button), `Interact` (Button); bổ sung map `UI` khi cần.
5. Thêm binding dự kiến: `<Keyboard>/space`, `<Gamepad>/buttonSouth`, `<Gamepad>/leftStick` và input touch/UI tùy nền tảng.
6. Cấu hình `PlayerInput` nếu dự án cần tự quản lý control scheme, thiết bị được gán cho player hoặc local multiplayer. Đừng tạo thêm một action riêng mà quên quản lý việc enable/disable của nó.

**Không cài lại package hoặc thay đổi Update Mode trên nhánh sản phẩm chỉ để đo cho nhanh**; ghi nhận cấu hình ban đầu và chỉ đổi một biến khi thử nghiệm so sánh.

### 2.2. Thiết lập scene thử nghiệm riêng

Tạo scene minh họa `InputTestScene` với:

~~~text
InputTestScene
├── Player
│   ├── Rigidbody2D / Collider2D (nếu test vật lý)
│   └── PlayerInput / InputReader
├── TestTarget
│   └── SpriteRenderer hoặc Image đổi màu ngay khi nhận Jump
├── EventSystem
│   └── InputSystemUIInputModule (nếu test UI)
├── Diagnostics
│   └── InputCallbackProbe
└── Canvas
    ├── JumpButton (nếu dùng touch UI)
    └── StatusText (hiển thị số lần thao tác)
~~~

Mục tiêu của scene này là có một phản hồi **đơn giản và tức thời**, ví dụ đổi màu một `SpriteRenderer` khi nhận `Jump`, để hạn chế các yếu tố phụ như animation dài hay network request. Sau đó mới thử lại trong gameplay đầy đủ, nơi vật lý, animation, âm thanh và tải tài nguyên đều có thể tăng độ trễ.

### 2.3. Mẫu biên bản cho một lần test

Mỗi lần đo cần ghi:

| Thông tin | Ví dụ mẫu, không phải dữ liệu thực đo |
| --- | --- |
| Bản game | `0.3.1 - Development Build` |
| Unity Editor / Input System package | Ghi chính xác từ project |
| Thiết bị | `Android A / Gamepad B` (tên thật khi thực hiện) |
| OS và hình thức kết nối | `Android 15, Bluetooth` hoặc `Windows, USB` |
| Cấu hình hiển thị | `60 Hz / VSync / targetFrameRate` được ghi nhận |
| Input update mode | `Process Events in Dynamic Update` |
| Action/binding | `Jump: <Gamepad>/buttonSouth` |
| Dead zone đang thử | `Stick min = 0.15, max = 0.95` |
| Kịch bản | `100 lần bấm độc lập, có khoảng nghỉ thống nhất` |
| Dữ liệu đầu ra | `p50/p95, miss, duplicate, thao tác sai, ghi chú` |

Không cần mọi thử nghiệm đều dùng 100 lần, nhưng **phải ghi số mẫu** và chạy đủ nhiều để không kết luận từ một lần bấm. Trên thiết bị di động, cần ghi nhiệt độ/tình trạng throttling và chế độ tiết kiệm pin nếu có.

---

## 3. Update Mode ảnh hưởng thế nào đến độ trễ?

Input System nhận các sự kiện từ thiết bị và xử lý chúng theo **các đợt input update**. Input có thể đến sau khi Unity đã xử lý input của frame hiện tại, rồi chờ tới lần cập nhật kế tiếp.

Mở **Project Settings > Input System Package > Input Settings > Update Mode**.

| Chế độ | Khi nào xử lý input? | Phù hợp / lưu ý |
| --- | --- | --- |
| **Process Events in Dynamic Update** | Trước các `MonoBehaviour.Update` của frame. | Thường phù hợp điều khiển theo frame và trường hợp cần giảm trễ nhận input; khi đưa lệnh sang vật lý cần lưu/đệm input. |
| **Process Events in Fixed Update** | Trước các `FixedUpdate` theo lịch physics. | Dễ căn với mô phỏng vật lý nhưng có thể thêm thời gian chờ, nhất là khi frame rate khác fixed timestep. |
| **Process Events Manually** | Chỉ khi mã gọi `InputSystem.Update()`. | Dành cho quy trình đặc biệt có chủ đích; bỏ quên update có thể làm tồn sự kiện hoặc mất input. |

Đừng mặc định rằng **Fixed Update luôn nhanh hơn vì chạy theo bước cố định**. Khi FPS cao hơn tần suất fixed timestep, có frame không chạy `FixedUpdate`; khi FPS thấp hơn, có thể chạy nhiều bước fixed trong một frame. Vì vậy sự kiện phát sinh “giữa hai mốc” có thể chờ thêm một hoặc nhiều frame nếu input được xử lý theo fixed timestep.

Tài liệu hướng dẫn về timing của Input System nêu: khi ưu tiên latency thấp, **Dynamic Update** thường có lợi, ngay cả khi mô phỏng vật lý nằm trong `FixedUpdate`, nhưng cần tránh đọc sai sự kiện rời rạc. Xem [Select an appropriate input processing mode](https://docs.unity.cn/Packages/com.unity.inputsystem%401.15/manual/timing-select-mode.html) và [Optimize for fixed-timestep scenarios](https://docs.unity.cn/Packages/com.unity.inputsystem%401.15/manual/timing-optimize-fixed-update.html).

### 3.1. Phân biệt input liên tục và thao tác rời rạc

**Input liên tục** (di chuyển stick, WASD) có thể được lưu thành `Vector2 move` rồi áp dụng mỗi bước physics. **Input rời rạc** (Jump, Interact) nên được lưu như một lần yêu cầu hoặc số sự kiện đang chờ xử lý.

Sai lầm thường gặp:

~~~csharp
// Cấu hình Input System xử lý trong Dynamic Update,
// nhưng cố đọc cạnh nhấn bằng polling trong FixedUpdate.
private void FixedUpdate()
{
    if (jumpAction.WasPressedThisFrame())
        Jump();
}
~~~

Theo cấu hình và tần suất frame, `WasPressedThisFrame` trong `FixedUpdate` có thể bị **miss** hoặc bị quan sát nhiều lần. Khi dùng Dynamic Update, hãy đọc `WasPressedThisFrame` trong `Update`, hoặc sử dụng callback `performed` rồi đệm một yêu cầu cho `FixedUpdate`. Đừng lấy trạng thái một input đã xử lý ở domain update khác rồi giả định “this frame” có cùng nghĩa.

### 3.2. Ví dụ: buffer Jump trong Update, tiêu thụ ở FixedUpdate

Đây là **script minh họa tự chứa** cho một nhân vật 2D. Nó tạo action riêng, nên không cần `PlayerInput` quản lý các action đó:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class BufferedJump2D : MonoBehaviour
{
    [SerializeField, Min(0f)] private float jumpImpulse = 7f;

    private Rigidbody2D body;
    private InputAction jump;
    private bool jumpQueued;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();

        jump = new InputAction("Jump", InputActionType.Button);
        jump.AddBinding("<Keyboard>/space");
        jump.AddBinding("<Gamepad>/buttonSouth");
    }

    private void OnEnable()
    {
        jump.performed += OnJumpPerformed;
        jump.Enable();
    }

    private void OnDisable()
    {
        jump.Disable();
        jump.performed -= OnJumpPerformed;
        jumpQueued = false;
    }

    private void OnDestroy()
    {
        jump.Dispose();
    }

    private void OnJumpPerformed(InputAction.CallbackContext context)
    {
        // Đặt cờ ở callback, không gọi physics tại đây.
        jumpQueued = true;
    }

    private void FixedUpdate()
    {
        if (!jumpQueued)
            return;

        jumpQueued = false;

        // Bản minh họa chưa có kiểm tra chạm đất.
        body.AddForce(Vector2.up * jumpImpulse,
                      ForceMode2D.Impulse);
    }
}
~~~

**Điểm cần chú ý:**

- `jumpQueued` tránh làm mất thao tác chỉ vì frame hiện tại không có `FixedUpdate`.
- Callback chỉ ghi dữ liệu; thay đổi trạng thái physics ở `FixedUpdate`.
- Ví dụ dùng **một cờ**, nên nhiều lần bấm rất nhanh trước fixed tick kế tiếp sẽ được **gộp thành một**. Nếu game yêu cầu đếm mọi lần bấm, dùng counter/queue có quy tắc giới hạn và tiêu thụ rõ ràng.
- Khi `OnDisable`, cờ được reset, tránh một lần Jump cũ xuất hiện khi bật lại nhân vật.
- Một game hoàn chỉnh cần kiểm tra grounded, giới hạn nhảy, buffering window, coyote time và input khi pause; không coi đoạn mẫu này là controller di chuyển hoàn chỉnh.

**Không gán thêm cùng các action cho `PlayerInput` và script riêng mà không tính đến quyền sở hữu**; nếu hai nơi cùng xử lý một nút, hành động gameplay có thể chạy hai lần. Với `PlayerInput`, lựa chọn tốt thường là dùng action do component đó quản lý và đăng ký callback một lần.

---

## 4. Dead zone: giải quyết stick drift mà không làm điều khiển “lì”

**Dead zone** là vùng giá trị input được xem như **không có thao tác**. Gamepad analog gần tâm thường không trả đúng `(0,0)` ngay cả khi người chơi đã thả tay. Nếu game lấy trực tiếp giá trị rất nhỏ này để di chuyển, nhân vật hoặc camera có thể “tự trôi” (*stick drift*).

Input System có hai processor phổ biến:

| Processor | Kiểu dữ liệu | Cơ chế | Dùng khi |
| --- | --- | --- | --- |
| `StickDeadzone` | `Vector2` | Dựa trên **độ lớn vector** (hình tròn theo bán kính), giữ hướng và chuẩn hóa lại khoảng hữu ích. | Analog stick 2 trục cho di chuyển/camera. |
| `AxisDeadzone` | `float` | Áp ngưỡng theo **một trục đơn** và chuẩn hóa khoảng còn lại. | Trigger/axis đơn hoặc mỗi trục riêng khi thực sự cần. |

### 4.1. Ý nghĩa min và max

Đối với `StickDeadzone`, gọi `r = magnitude(inputVector)`:

- `r ≤ min`: đầu ra là `Vector2.zero`.
- `min < r < max`: độ lớn được co giãn lại về khoảng `0..1`, giữ hướng.
- `r ≥ max`: đầu ra đạt độ lớn `1` theo hướng tương ứng.

Một công thức minh họa cho độ lớn sau xử lý (khi `0 ≤ min < max ≤ 1`) là:

\[
r_{\text{out}} =
\begin{cases}
0, & r \le \text{min},\\
\dfrac{r-\text{min}}{\text{max}-\text{min}}, & \text{min}<r<\text{max},\\
1, & r \ge \text{max}.
\end{cases}
\]

Ví dụ, với **min = 0.15** và **max = 0.95**:

| Giá trị độ lớn input trước xử lý | Độ lớn sau xử lý (minh họa tính toán) | Ý nghĩa |
| ---: | ---: | --- |
| `0.05` | `0` | Chuyển động rất nhỏ bị loại. |
| `0.15` | `0` | Nằm trong ranh giới vùng chết. |
| `0.35` | `0.25` | Phần hữu ích được chuẩn hóa. |
| `0.55` | `0.50` | Nửa khoảng hữu ích. |
| `0.95` | `1.00` | Đạt biên tối đa. |
| `1.00` | `1.00` | Bị kẹp vào giới hạn đầu ra. |

**Các ngưỡng trên là cấu hình minh họa để tính toán, không phải khuyến nghị áp dụng cho mọi gamepad.** Phải thử trên nhiều thiết bị và với thể loại game cụ thể; stick cũ bị drift mạnh có thể cần min lớn hơn nhưng đổi lại khó điều khiển chuyển động nhỏ.

### 4.2. Điều chỉnh đúng nơi

Trong Input System:

1. Chọn Input Actions asset, mở action `Move` với binding `<Gamepad>/leftStick`.
2. Kiểm tra control của `Gamepad` có processor dead zone **mặc định** hay không. Trên nhiều layout, stick đã có xử lý dead zone ở cấp control.
3. Chỉ thêm processor `StickDeadzone(min=...,max=...)` vào binding khi có lý do rõ ràng; tránh **áp dead zone chồng nhiều tầng** khiến ngưỡng thực tế quá lớn.
4. Kiểm tra **Project Settings > Input System Package > Input Settings > Default Deadzone Min/Max**; đây là giá trị mặc định cho processor khi không chỉ định tham số, và phạm vi ảnh hưởng có thể rộng.
5. Với action `Move` dùng composite WASD hoặc D-pad và gamepad, cân nhắc đặt cấu hình xử lý **trên binding gamepad**, tránh tự áp quy tắc analog sai cho đường input kỹ thuật số.
6. Dùng Input Debugger và log mẫu để so sánh đầu vào trước/sau xử lý, rồi thử trên ít nhất hai gamepad vật lý.

`Gamepad.current.leftStick.ReadValue()` có thể đã qua processor mặc định của control. Khi muốn khảo sát drift thô, có thể dùng `ReadUnprocessedValue()` trên control tương ứng. **Không đồng nhất giá trị chưa xử lý của control** với `InputAction.ReadValue<Vector2>()`, vì action có thể áp thêm processor của binding/action.

### 4.3. Script quan sát stick: raw và processed

Ví dụ thử nhanh, chỉ dùng trong **scene chẩn đoán**:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class StickDriftProbe : MonoBehaviour
{
    [SerializeField, Min(0.05f)]
    private float logInterval = 0.5f;

    private float nextLogTime;

    private void Update()
    {
        Gamepad pad = Gamepad.current;
        if (pad == null)
            return;

        if (Time.unscaledTime < nextLogTime)
            return;

        nextLogTime = Time.unscaledTime + logInterval;

        Vector2 raw = pad.leftStick.ReadUnprocessedValue();
        Vector2 processed = pad.leftStick.ReadValue();

        Debug.Log(
            $"Stick raw={raw} |r|={raw.magnitude:F3}; " +
            $"processed={processed} |r|={processed.magnitude:F3}",
            this);
    }
}
~~~

Cách làm:

1. Để gamepad trên mặt phẳng, không chạm stick trong **10 giây**; ghi biến thiên `raw.magnitude`.
2. Giữ stick ở 8 hướng (trên/dưới/trái/phải và 4 đường chéo), thử tiến dần từ tâm ra biên.
3. Lặp lại với hai bộ giá trị min/max khác nhau, **ghi từng kết quả**.
4. Thử thả tay 30 lần để phát hiện tình huống stick không về đúng tâm, camera vẫn trôi hoặc hành động không dừng.
5. Khi đo thời gian thực/hiệu năng, bỏ `Debug.Log` vì chính log có thể làm tăng frame time.

**Lưu ý:** `Gamepad.current` chỉ là gamepad đang được xem là hiện hành, không nhất thiết đúng gamepad của một người chơi trong local multiplayer. Khi có `PlayerInput` và nhiều gamepad, phải lấy device đã **pair** với player tương ứng thay vì dùng `Gamepad.current` toàn cục.

### 4.4. Dead zone quá nhỏ hoặc quá lớn gây gì?

| Triệu chứng | Khả năng cao | Hướng kiểm tra |
| --- | --- | --- |
| Camera/nhân vật trôi dù không chạm stick | Drift nằm ngoài ngưỡng min | Đo raw ổn định khi thả tay; thử tăng min có kiểm soát. |
| Đẩy nhẹ stick mà không thấy chuyển động | Min lớn hoặc bị áp processor chồng | Kiểm tra cấp control và binding, giảm min nếu có thể. |
| Chuyển động khó đạt tốc độ tối đa | Max quá cao so với biên thực tế của thiết bị | Đo raw ở các hướng, điều chỉnh max theo phạm vi thực. |
| Di chuyển chéo khác cảm giác theo hướng thẳng | Áp `AxisDeadzone` riêng từng trục hoặc dùng Vector2 không chuẩn hóa đúng | So sánh `StickDeadzone` dạng tròn và composite, kiểm tra hướng/magnitude. |
| Trigger liên tục bấm/nhả gần ngưỡng | Button press/release thresholds, nhiễu analog | Kiểm tra `Button Press Point` và release threshold, không chỉ stick dead zone. |
| Gamepad A tốt, gamepad B lỗi | Phần cứng/layout/OS khác nhau | Ghi model, firmware, kết nối, binding và test riêng từng thiết bị. |

**Dead zone không thay thế debounce hay timing của nút bấm.** Analog trigger có ngưỡng **press/release**, còn thao tác **Tap/Hold/MultiTap** dùng interaction/time thresholds. Phân biệt các cơ chế trước khi sửa vì cùng triệu chứng “bấm không ăn” có thể do những nguyên nhân khác nhau.

---

## 5. Đo độ trễ event → callback bằng timestamp Input System

`InputAction.CallbackContext.time` cho biết timestamp tại thời điểm action được kích hoạt; thông thường bắt nguồn từ **input event**, chứ không phải thời điểm callback C# được gọi. Trong API Input System, giá trị liên quan đến mốc thời gian gần `Time.realtimeSinceStartup`. Vì vậy có thể so với `Time.realtimeSinceStartupAsDouble` để **ước lượng** độ trễ từ timestamp sự kiện tới callback.

**Đây không phải thời điểm vật lý người chơi đặt ngón tay xuống/phím bắt đầu di chuyển.** Giá trị có thể chịu ảnh hưởng driver/OS, hệ thống đồng hồ và cách thiết bị timestamp event. Nếu thấy kết quả âm hoặc quá lớn, kiểm tra clock/source thay vì tùy tiện xem đó là latency âm.

### 5.1. Mã mẫu có thống kê mà không log mỗi lần bấm

Tạo file `InputCallbackLatencyProbe.cs`:

~~~csharp
using System;
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class InputCallbackLatencyProbe : MonoBehaviour
{
    // Phạm vi bài thử: Space / gamepad South / chạm màn hình.
    private InputAction press;

    // Bộ đệm cố định, không cấp phát danh sách mỗi callback.
    private readonly double[] samplesMs = new double[512];
    private int sampleCount;
    private int invalidCount;

    private void Awake()
    {
        press = new InputAction(
            "ProbePress",
            InputActionType.Button);

        press.AddBinding("<Keyboard>/space");
        press.AddBinding("<Gamepad>/buttonSouth");
        press.AddBinding("<Touchscreen>/primaryTouch/press");
    }

    private void OnEnable()
    {
        sampleCount = 0;
        invalidCount = 0;
        press.performed += OnPressed;
        press.Enable();
    }

    private void OnPressed(InputAction.CallbackContext context)
    {
        double callbackAt = Time.realtimeSinceStartupAsDouble;
        double latencyMs = (callbackAt - context.time) * 1000.0;

        // Lọc mẫu sai clock / không hợp lệ cho phép thử.
        if (double.IsNaN(latencyMs) ||
            latencyMs < 0.0 ||
            latencyMs > 1000.0)
        {
            invalidCount++;
            return;
        }

        if (sampleCount < samplesMs.Length)
            samplesMs[sampleCount++] = latencyMs;

        // Không Debug.Log ở đây: log làm nhiễu phép đo.
    }

    private void OnDisable()
    {
        press.Disable();
        press.performed -= OnPressed;

        PrintSummary();
    }

    private void PrintSummary()
    {
        if (sampleCount == 0)
        {
            Debug.Log(
                $"Không có mẫu hợp lệ; invalid={invalidCount}.",
                this);
            return;
        }

        Array.Sort(samplesMs, 0, sampleCount);

        int medianIndex = (sampleCount - 1) / 2;
        int p95Index = Math.Max(
            0, (int)Math.Ceiling(sampleCount * 0.95) - 1);

        double p50Approx = samplesMs[medianIndex];
        double p95 = samplesMs[p95Index];
        double worst = samplesMs[sampleCount - 1];

        Debug.Log(
            $"Input event->callback: n={sampleCount}, " +
            $"p50~={p50Approx:F2} ms, " +
            $"p95={p95:F2} ms, max={worst:F2} ms, " +
            $"invalid={invalidCount}",
            this);
    }

    private void OnDestroy()
    {
        press.Dispose();
    }
}
~~~

**Cách chạy:** gắn `InputCallbackLatencyProbe` lên GameObject trong scene thử nghiệm, bấm Play, thực hiện nhiều lần bấm/chạm, rồi tắt component để in thống kê. Các input trên ba thiết bị được gộp chung trong code mẫu, nên **đo riêng từng device/binding trong từng lượt** để kết quả có ý nghĩa; nếu muốn chạy đồng thời, hãy ghi `context.control.device` và nhóm dữ liệu theo thiết bị.

**Giới hạn của code mẫu:**

- Đây là thời gian xấp xỉ từ **timestamp input event/action tới callback**, không đo màn hình, phần cứng hay phản ứng animation.
- `p50~` dùng chỉ số giữa thấp của dãy đã sắp xếp; với số mẫu chẵn, đó là **ước lượng p50**, không phải median nội suy chính xác.
- Bộ đệm chứa tối đa **512 mẫu**, vì vậy phải kết thúc từng lượt test và đọc summary trước khi vượt giới hạn; số lần bấm vượt quá sẽ không được thêm vào mẫu.
- Một số input tương tác (Tap/Hold) phát `performed` theo quy tắc riêng. Muốn so sánh nhấn tức thì, giữ binding/action ở dạng `Button` không có interaction gây chờ; khi kiểm thử Hold/Tap, đo tương ứng với ý nghĩa interaction.
- Cần xác minh timestamp cùng miền thời gian trên nền tảng mục tiêu; nếu `invalidCount` lớn, phân tích clock, package và backend trước khi dùng chỉ số này.
- Trong cấu hình `PlayerInput` của game, có thể thay action tự tạo bằng `InputActionReference` hoặc action hiện có, nhưng phải quản lý enable/disable và tránh đếm double.

### 5.2. Thống kê p50, p95 và số lần miss

Không chỉ ghi giá trị trung bình. Với dữ liệu theo thời gian:

- **p50 / median**: mức điển hình.
- **p95**: 95% mẫu có giá trị không cao hơn ngưỡng này (theo cách tính percentile đã công bố).
- **max**: trường hợp tệ nhất được quan sát, cần xem có phải do hitch/GC/OS hay không.
- **miss rate**: số thao tác **không tạo hành động gameplay** chia tổng thao tác hợp lệ.
- **duplicate rate**: số thao tác tạo **nhiều hành động ngoài mong muốn** chia tổng thao tác hợp lệ.

Ví dụ giả định một bài kiểm thử `100` cú Jump:

| Chỉ tiêu | Kết quả minh họa |
| --- | ---: |
| Tổng thao tác người thử thực hiện | `100` |
| Jump được ghi nhận đúng một lần | `97` |
| Miss | `2` |
| Thao tác tạo Jump lặp | `1` |
| Miss rate | `2 / 100 = 2%` |
| Duplicate rate | `1 / 100 = 1%` |

Hai trường hợp sai không thể được phát hiện chỉ bằng giá trị p50 của **những callback đã xảy ra**: một thao tác bị miss không có callback để đo. Vì vậy cần **đếm thao tác thực tế** bằng người thử, video hoặc thiết bị bấm chuẩn, rồi so với số hành động.

### 5.3. Timestamp callback ≠ input-to-photon

Để đo **từ tay người chơi đến phản hồi hiển thị**, có thể dùng:

1. Một **camera quay tốc độ cao** quan sát đồng thời nút tay người chơi và vùng màn hình đổi màu khi nhận input; đo khoảng cách frame giữa hai mốc. Video 240 FPS có bước thời gian khoảng `4.17 ms`, chưa kể sai số nhận diện mốc và độ phơi sáng.
2. Thiết bị kích hoạt vật lý có thể đồng thời phát tín hiệu đánh dấu và ghi tín hiệu ánh sáng từ màn hình; phù hợp kiểm thử chuyên sâu nếu nhóm có phần cứng.
3. Công cụ profiler/input debugger để phân rã phần mềm, **không thay** phép đo ngoài màn hình.

Không lấy một video quay 30 FPS rồi tuyên bố chính xác độ trễ ở mức 1 ms. Với màn hình có VSync, frame pacing, scanout hoặc panel response khác nhau, cùng một callback time có thể dẫn tới thời gian phản hồi nhìn thấy khác nhau.

---

## 6. Dùng Input Debugger và Profiler để tìm nguyên nhân

### 6.1. Input Debugger

Trong Unity Editor, mở **Window > Analysis > Input Debugger**. Tùy phiên bản package, cửa sổ cho phép quan sát:

- **Devices**: bàn phím, chuột, gamepad, Touchscreen… được nhận diện hay không.
- **Controls**: trạng thái nút/axis/stick theo thời gian.
- **Actions**: action đang enabled và binding đã resolve, thường thấy khi Play Mode.
- **Users/PlayerInput**: các thiết bị đã pair và control scheme trong game nhiều người chơi.
- **Settings/Metrics**: cấu hình Input System và thông tin vận hành.
- **Event trace**: các input event thực tế, timestamp, phân tích input bất thường.

Đối với một gamepad có drift, quy trình:

1. Trong **Devices**, chọn đúng gamepad, xem control `leftStick`.
2. Thả tay khỏi stick, quan sát giá trị có dao động không.
3. So với giá trị `Move` mà action đang đưa cho gameplay.
4. Kiểm tra action có binding sai, processor chồng hoặc control scheme chưa chuyển không.
5. Gắn gamepad khác và lặp lại. Nếu thiết bị **không hiện trong Devices**, ưu tiên kiểm tra OS, driver, platform support, kết nối trước khi chỉnh dead zone.

### 6.2. Remote Player trên điện thoại hoặc máy khác

Khi kết nối Development Player với Editor qua **PlayerConnection**, Input Debugger có thể quan sát **remote devices/events** tùy phiên bản và tính năng hỗ trợ. Nhưng **không mặc định remote debug có đầy đủ action/user data như trong Editor**; đối chiếu tài liệu package đang dùng. Dùng Profiler kết nối Player để xem CPU/GPU khi chạy trên thiết bị.

**Giới hạn:** dùng Unity Remote, Device Simulator hoặc giả lập chuột thành touch có ích để kiểm tra bố cục/binding, nhưng **không đại diện cho độ trễ cảm ứng vật lý thật** trên Android/iOS. Những đường đi khác nhau qua OS/driver, kết nối mạng và màn hình làm kết quả latency thay đổi.

### 6.3. Profiler và frame pacing

Input cảm thấy trễ có thể do:

- `Update` và animation tính xong nhưng **render queue hoặc VSync** đưa kết quả ra màn hình muộn.
- **CPU main thread** quá tải (pathfinding, physics, script, cấp phát/GC).
- **GPU** mất nhiều thời gian vẽ hiệu ứng, ánh sáng, fill-rate hoặc UI.
- Fixed timestep tạo thêm thời gian chờ cho phản ứng vật lý.
- Frame rate bị giới hạn ở `Application.targetFrameRate`, cấu hình VSync hoặc giới hạn nền tảng.
- Thermal throttling, background apps, chế độ tiết kiệm pin.

Hãy chạy **Development Build + Unity Profiler** khi phân tích trên thiết bị thật và so sánh với **non-development/release-like build** để xác nhận overhead của công cụ debug không làm thay đổi kết luận. Trong báo cáo, ghi CPU frame time, GPU frame time nếu có, FPS, số hitch và thời điểm có input delay bất thường.

**Không kết luận “Input System gây trễ” chỉ vì người chơi thấy phản hồi chậm.** Nếu callback được ghi nhận trước nhưng hình ảnh chưa đổi, cần xem animation, physics và rendering trước.

---

## 7. Kiểm thử thao tác cảm ứng trên Android/iOS

Cảm ứng có nhiều khác biệt so với phím và gamepad:

- Vị trí chạm là **tọa độ màn hình**, thay đổi theo độ phân giải, safe area, DPI và orientation.
- Chạm rất nhanh có thể bắt đầu và kết thúc giữa hai frame, cần xử lý **event-driven action** hoặc API touch ghi nhận đầy đủ.
- Hai hoặc nhiều ngón tay có thể cùng tương tác với UI; cần xác định rõ hành vi dự kiến.
- Người dùng có thể kéo ngón tay ra khỏi nút, thả ở nơi khác, hoặc OS có thao tác cạnh màn hình.
- UI có thể ăn input thông qua `InputSystemUIInputModule` trên `EventSystem` trước khi logic gameplay đọc/cần xử lý; phải quy định tương tác giữa UI và gameplay.
- Touchscreen vật lý có tần suất lấy mẫu/OS gesture arbitration riêng; Simulator không thể tái hiện mọi điều kiện.

### 7.1. EnhancedTouch cho việc kiểm thử nhiều ngón

Input System có namespace `UnityEngine.InputSystem.EnhancedTouch`. Khi cần **poll các lần chạm** trong `Update`, dùng `EnhancedTouch.Touch.activeTouches` thay vì giả định đọc `Touchscreen.current.touches` mỗi frame sẽ nắm mọi thay đổi trạng thái ngắn.

Ví dụ chẩn đoán sự kiện touch nhẹ:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem.EnhancedTouch;
using Touch = UnityEngine.InputSystem.EnhancedTouch.Touch;

public sealed class MultiTouchProbe : MonoBehaviour
{
    private void OnEnable()
    {
        EnhancedTouchSupport.Enable();
    }

    private void OnDisable()
    {
        EnhancedTouchSupport.Disable();
    }

    private void Update()
    {
        int activeCount = Touch.activeTouches.Count;

        // Đây chỉ là số liệu tạm thời để hiển thị trên HUD debug.
        // Không spam Debug.Log mỗi frame trong bản đo latency.
        if (activeCount > 2)
        {
            // Có trên hai touch record trong frame đang xử lý.
            // Kiểm tra phase để phân biệt Began/Moved/Ended.
        }
    }
}
~~~

Đoạn trên minh họa quy tắc **Enable/Disable đối xứng** và cách đọc collection. Nếu dự án đã xử lý touch qua `InputAction` hoặc nút uGUI và không cần per-finger polling, **không nhất thiết phải bật EnhancedTouch**. `EnhancedTouch` có overhead ghi nhận các lần chạm, nên chỉ bật khi thật sự cần.

Để lưu số touch theo phase hoặc vị trí, đọc `touch.phase` và `touch.screenPosition`; nhớ rằng các record có phase `Ended/Canceled` vẫn có thể xuất hiện trong dữ liệu frame nên **không dùng mỗi số phần tử làm số ngón hiện đang đặt trên màn hình** mà chưa kiểm tra phase.

### 7.2. Các kịch bản touch phải thử

| Kịch bản | Cách thực hiện | Kết quả cần xác nhận |
| --- | --- | --- |
| **Tap rất nhanh** | Chạm-thả liên tục trên nút Jump. | Không bỏ sót thao tác hợp lệ; không tạo hai Jump từ một tap. |
| **Hold** | Giữ nút 0,5–2 giây. | Có trạng thái bắt đầu, duy trì và kết thúc đúng thiết kế. |
| **Drag/Swipe** | Kéo với tốc độ chậm và nhanh, đổi hướng. | Vị trí/độ dài/hướng được nhận đúng; không nhầm drag thành tap. |
| **Hai ngón** | Một ngón điều khiển joystick ảo, ngón còn lại Jump. | Hai thao tác độc lập, không mất một ngón. |
| **Rời khỏi vùng UI** | Chạm nút rồi kéo ra ngoài và thả. | Quy tắc hủy/giữ thao tác đúng thiết kế, không kẹt “pressed”. |
| **Cạnh màn hình** | Vuốt/chạm sát góc, notch, gesture bar. | Không bị hệ điều hành cướp thao tác ngoài mong đợi; nút không nằm trong vùng khó bấm. |
| **Xoay màn hình** | Thử portrait/landscape nếu game hỗ trợ. | Tọa độ và bố cục UI phù hợp sau orientation change. |
| **App pause/resume** | Chuyển app ra nền rồi quay lại khi đang giữ nút. | Trạng thái input được reset/cancel, không giữ nút vô hạn. |
| **Tần số quét khác** | Test 60 Hz và 90/120 Hz nếu thiết bị hỗ trợ. | Không có lỗi logic theo frame; cảm giác điều khiển ổn định. |
| **Chạm ngoài UI** | Tap phần chơi và nút UI cạnh nhau. | Không vừa bấm nút Menu vừa bắn súng nếu thiết kế không cho phép. |

### 7.3. Virtual joystick và dead zone

Joystick ảo không có “stick drift cơ khí” nhưng vẫn cần **vùng chết** để ngăn rung tay và sai số touch. Một cách làm thường gặp:

1. Lấy vector từ **tâm joystick ảo tới vị trí ngón tay** theo hệ tọa độ UI phù hợp.
2. Chia độ dài vector cho bán kính thao tác để thu độ lớn chuẩn hóa `0..1`.
3. Áp min/max trên độ lớn chuẩn hóa; khi nhỏ hơn min thì vector output bằng 0.
4. Khi ngón tay rời vùng hoặc hủy touch, đưa output về `Vector2.zero`.
5. Với màn hình khác kích thước, không hard-code dead zone bằng số pixel cố định mà không xét kích thước joystick và DPI.

Ví dụ dùng bán kính joystick `80 px` với dead zone `0.15` thì bán kính vùng không di chuyển là `12 px`; đây chỉ là **ví dụ tính toán**, không phải ngưỡng tối ưu cho mọi thiết bị. Cần đánh giá độ chính xác ngón tay, cỡ nút và hướng/biên chạm trên điện thoại thật.

---

## 8. Gamepad, bàn phím/chuột và ngắt kết nối

### 8.1. Gamepad: khác biệt giữa model và kết nối

Không phải mọi gamepad có cùng vùng chết, tần suất lấy mẫu hay tên control. Thử ít nhất:

- Một gamepad phổ biến và một loại có driver/layout khác nếu sản phẩm hỗ trợ.
- USB và Bluetooth khi cả hai được hỗ trợ; ghi rõ phương thức kết nối.
- Stick mới và stick đã qua sử dụng để đánh giá drift.
- Khi cắm/rút, mất kết nối hoặc kết nối lại, xác nhận control scheme và player ownership cập nhật đúng.
- Nếu có nhiều người chơi, gamepad A không được điều khiển nhân vật B.

Một số backend (ví dụ XInput trên một số nền tảng) dùng **polling**; `InputSystem.pollingFrequency` có thể thay đổi tần suất lấy mẫu của một số loại thiết bị, nhưng **không tác động như nhau tới mọi gamepad/nền tảng**. Việc tăng polling frequency có thể tăng số event/chi phí xử lý và không bảo đảm giảm end-to-end latency. Chỉ thử khi đã xác định backend bị giới hạn bởi polling và đo A/B trên thiết bị cụ thể.

~~~csharp
// Minh họa thiết lập để THỬ NGHIỆM, không đặt
// mặc định 120 Hz cho mọi nền tảng mà không đo.
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class PollingExperiment : MonoBehaviour
{
    private float originalFrequency;

    private void OnEnable()
    {
        originalFrequency = InputSystem.pollingFrequency;
        InputSystem.pollingFrequency = 120f;
    }

    private void OnDisable()
    {
        InputSystem.pollingFrequency = originalFrequency;
    }
}
~~~

Trong project thật, chỉ **một hệ thống** nên sở hữu việc cấu hình polling toàn cục; nếu nhiều component cùng thay đổi giá trị và restore không đúng thứ tự, kết quả rất khó giải thích. Không tăng polling khi chưa kiểm chứng CPU/event volume.

### 8.2. Bàn phím và chuột

Với bàn phím:

- Thử nhấn nhanh, giữ lâu, release, nhiều phím đồng thời (WASD + Jump + Interact).
- Kiểm tra key rollover/ghosting trên bàn phím laptop hoặc phần cứng rẻ.
- Kiểm tra focus của Game View/Player; mất focus có thể thay đổi việc nhận input.
- Nếu dùng remapping, đảm bảo binding mới và control scheme hiện hành được lưu/khôi phục đúng.

Với chuột:

- Thử click nhanh/double click, drag, DPI khác nhau, lock/unlock cursor và trỏ ra ngoài cửa sổ.
- Kiểm tra input UI và gameplay không cùng phản ứng ngoài mong muốn.
- Không tính delta chuột một cách làm camera phụ thuộc FPS; khi chuyển động liên quan thời gian, cần hiểu đơn vị input và phương thức xử lý đang dùng.
- Kiểm tra chuyển đổi thiết bị khi người dùng đổi từ gamepad sang bàn phím/chuột giữa trận.

## 9. Ma trận kiểm thử trên thiết bị đích

Không cần mua hàng chục thiết bị ngay lập tức, nhưng phải có **ma trận rủi ro**. Một bảng khởi đầu cho game 2D mobile hỗ trợ gamepad:

| Nền tảng / thiết bị | Thao tác chính | Tình huống nguy cơ | Chỉ số cần ghi |
| --- | --- | --- | --- |
| Android cấu hình thấp | Tap, swipe, joystick ảo | FPS thấp, OS gesture, throttling | Miss/duplicate, p95 end-to-end, frame time |
| Android cấu hình cao | Multitouch, gamepad BT | Refresh rate cao, thay control scheme | Touch phase, input response, FPS |
| iOS hỗ trợ | Tap, hold, pause/resume | Safe area, gesture hệ thống, app background | Miss, stuck press, screen response |
| PC + bàn phím/chuột | WASD + Jump + click | Focus, key rollover, polling trong UI | Miss/duplicate, callback timing |
| PC + gamepad USB | Stick, trigger, button | Dead zone, binding, analog jitter | Raw magnitude, min/max, p50/p95 |
| PC + gamepad Bluetooth | Stick, button, disconnect | Kết nối trễ/nhiễu và reconnect | p95, reconnect, miss, drift |
| Màn hình 60/120 Hz | Jump → sprite đổi màu | VSync/frame pacing | Input-to-photon, hitch, frame time |

### Kịch bản A: phát hiện và chỉnh dead zone

**Thiết lập thử nghiệm:**

- Tạo scene, gán `Move` nhận `Vector2` từ `<Gamepad>/leftStick`.
- Giữ cố định device, FPS/VSync, action và gameplay code.
- Chạy ba cấu hình minh họa: `min = 0.10`, `min = 0.15`, `min = 0.25`; `max = 0.95`, có kiểm soát việc processor mặc định.
- Mỗi cấu hình thử 30 lần thả stick về tâm và 8 hướng di chuyển chậm.

**Ghi:** độ lớn raw lớn nhất khi thả tay, số lần tự di chuyển, độ dài khoảng stick phải đẩy trước khi game phản hồi, cảm nhận chính xác ở tốc độ nhỏ. Nếu một gamepad cũ tự trôi ở min 0.10 nhưng gamepad mới đã ổn, đừng vội tăng min toàn cục lên mức khiến mọi người khó điều khiển.

### Kịch bản B: latency Jump

**Thiết lập thử nghiệm:**

- Dùng phản hồi đổi màu trực tiếp trên màn hình khi action `Jump.performed` được gọi.
- Giữ cùng thiết bị, refresh rate, build, VSync/target frame rate.
- Thử hai cách xử lý: phản hồi trong `Update` và cơ chế Jump qua `FixedUpdate` với buffer; ghi rõ điều kiện.
- Thu ít nhất 100 cú bấm riêng biệt theo một lịch tương đối đồng đều; dùng camera tốc độ cao nếu cần đo end-to-end.

**Ghi:** p50/p95 input event → callback, số frame tới khi phản hồi nhìn thấy, miss, duplicate. Nếu chỉ có số timestamp callback, ghi rõ đó **không phải input-to-photon**.

### Kịch bản C: multitouch và UI

**Thiết lập thử nghiệm:**

- Giữ joystick ảo bằng ngón tay trái, bấm Jump 30 lần bằng tay phải.
- Thử ngón chạm theo thứ tự đảo ngược; thử kéo ngón trái qua gần vùng Jump.
- Thử orientation/safe area và tắt/mở panel.

**Ghi:** số Jump đúng, trạng thái joystick khi thả tay, vùng chạm không bấm được, các tap gây kích hoạt nhầm gameplay/UI. Dùng video nếu lỗi không tái hiện ổn định.

### Kịch bản D: kiểm thử khi frame rate giảm

Chủ động tạo tình huống hiệu năng thấp có kiểm soát hoặc dùng thiết bị thấp hơn:

- So sánh ở mục tiêu 30/60 FPS phù hợp thiết bị, ghi cấu hình thực tế.
- Không thêm `Debug.Log` trong callback khi đo.
- Kiểm tra `FixedUpdate` chạy nhiều lần trong một frame có gây xử lý lặp Jump không.
- Quan sát p95 và max end-to-end, số hitch, thời gian CPU/GPU.
- Nếu trò chơi chấp nhận điều khiển ở FPS cao nhưng thất bại ở FPS thấp, ưu tiên sửa đường truyền input/gameplay và tối ưu frame budget; không chỉ chỉnh dead zone.

## 10. Quy trình A/B để không tối ưu nhầm

Một kết luận có giá trị phải dựa trên thay đổi **một yếu tố tại một thời điểm**:

1. Tạo **baseline**: input action, update mode, dead zone, phần cứng, FPS/refresh rate, build.
2. Thay đổi **một** thông số (ví dụ min dead zone từ 0.15 sang 0.20).
3. Chạy lại cùng thiết bị, cùng số lần thao tác, cùng quy trình, và nếu có thể cùng thứ tự điều kiện thử.
4. So sánh p50/p95, miss/duplicate, cảm nhận điều khiển và frame time.
5. Kiểm tra regression trên ít nhất một thiết bị khác. Một thay đổi có lợi cho stick cũ có thể gây mất điều khiển tinh tế ở stick mới.
6. Ghi quyết định kèm dữ liệu: giữ, rollback hoặc cần thử thêm.

### Ví dụ bảng báo cáo (dữ liệu giả định)

| Phương án | Gamepad | Miss / 100 | Drift / 30 lần thả | p95 event→callback | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| A: min = 0.10 | Pad đã sử dụng | 0 | 8 | 12 ms | Tự trôi nhiều. |
| B: min = 0.15 | Pad đã sử dụng | 0 | 1 | 11 ms | Cải thiện drift. |
| C: min = 0.25 | Pad đã sử dụng | 0 | 0 | 12 ms | Khó di chuyển chậm. |
| B: min = 0.15 | Pad mới | 0 | 0 | 8 ms | Cần kiểm tra nhiều hướng. |

Đây là **số liệu minh họa để học cách trình bày**, không phải kết quả đo trên thiết bị thật. Bảng cũng cho thấy thay dead zone giúp giảm drift nhưng **không nhất thiết làm event→callback nhanh hơn**. Hai vấn đề phải được đo tách bạch.

Không chọn một cấu hình chỉ vì điểm p95 đẹp nếu tỷ lệ miss tăng hoặc người chơi không thể di chuyển tinh tế. Các mục tiêu chất lượng phải phản ánh thể loại game: platformer nhịp nhanh có yêu cầu khác game chiến thuật theo lượt.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Jump đôi lúc mất khi game chạy 120 FPS | Đọc `WasPressedThisFrame` trong `FixedUpdate` dù Input Update Mode là Dynamic. | Đọc trong `Update` hoặc lưu sự kiện `performed`, tiêu thụ trong FixedUpdate. |
| Bấm Jump một lần nhưng nhân vật nhảy hai lần | Hai script/PlayerInput cùng xử lý, hoặc sự kiện rời rạc được đọc hai domain update. | Kiểm tra subscription, action map, input handling và bộ đệm. |
| Stick tự trôi khi thả tay | Raw stick không về zero và dead zone quá nhỏ. | Đo raw, xem processor mặc định, thử min hợp lý. |
| Stick rất khó di chuyển chậm | Min quá lớn hoặc xử lý dead zone chồng. | Quan sát control và binding; loại một lớp processor nếu thừa. |
| Gamepad không nhận, keyboard vẫn bình thường | Thiết bị không được OS/Unity nhận diện, sai binding/scheme. | Input Debugger Devices, PlayerInput Users, device pairing. |
| Thay gamepad khiến nhân vật A bị điều khiển bởi B | Dùng `Gamepad.current` thay vì thiết bị pair theo player. | Kiểm tra `PlayerInput`, `InputUser` và control scheme. |
| Tap nhanh trên mobile bị bỏ | Poll touch phase không phù hợp, OS gesture hoặc UI đang chặn. | Input Debugger remote, action callbacks/EnhancedTouch, vùng UI. |
| Giữ joystick ảo nhưng thả tay rồi nhân vật vẫn đi | Không xử lý release/cancel/focus change. | Reset vector khi touch Ended/Canceled và khi UI disable. |
| UI nút bấm không hoạt động trên bản build | Thiếu/sai EventSystem InputSystemUIInputModule hoặc action map không enabled. | Kiểm tra component UI và Input Actions trên thiết bị. |
| Callback nhanh nhưng animation xuất hiện chậm | Logic gameplay chờ physics/animation/render hoặc FPS thấp. | Profiler, frame pacing, input-to-photon bằng video tốc độ cao. |
| Tăng pollingFrequency không cải thiện | Backend không dùng polling đó hoặc bottleneck nằm ở render/OS. | Đo trên đúng backend, kiểm tra CPU/event rate, rollback nếu không có lợi. |
| Kết quả Editor khác Android/iOS | OS touch, GPU, thermal, refresh rate, focus khác nhau. | Build và đo trên thiết bị thật, ghi cấu hình cụ thể. |
| Số đo latency tăng mạnh khi bật log | `Debug.Log` trong callback gây chi phí hoặc GC. | Bộ đệm mẫu, in thống kê sau khi test; thử release-like build. |
| Số liệu timestamp âm bất thường | Đồng hồ/timestamp/input event đến từ nguồn khác hoặc cấu hình đo sai. | Ghi domain thời gian, loại mẫu không hợp lệ, không ép kết quả âm thành 0. |

### Phân loại lỗi để xử lý đúng tầng

~~~text
Có event từ thiết bị không?
├─ Không → OS/driver/thiết bị/kết nối/backend
└─ Có
   ├─ Action không kích hoạt → binding, scheme, action map, processor, interaction
   └─ Action kích hoạt
      ├─ Gameplay không phản ứng → callback, buffer, Update/FixedUpdate, logic
      └─ Gameplay phản ứng
         ├─ Hình ảnh ra chậm → render, FPS, animation, display
         └─ Đúng và nhanh → xác minh trên các thiết bị khác
~~~

Quy trình này tránh sửa sai tầng: nếu lỗi do gamepad chưa pair với người chơi, thay dead zone không giải quyết; nếu GPU nghẽn, đổi `Update Mode` có thể chỉ làm cải thiện rất nhỏ hoặc không đáng kể.

---

## 12. Bài thực hành tổng hợp

### Đề bài

Một nhóm đang xây dựng game 2D bằng Unity cho **Android** và **PC**, có thể điều khiển bằng **bàn phím, gamepad và cảm ứng**. Scene thử `InputTestScene` gồm một nhân vật và một nút Jump. Người chơi phản ánh ba vấn đề:

1. Gamepad cũ làm nhân vật di chuyển nhẹ khi không đụng stick.
2. Có lúc bấm Jump nhanh nhưng nhân vật không nhảy, nhất là khi FPS và FixedUpdate không đều.
3. Khi chơi trên điện thoại, vừa giữ joystick ảo vừa chạm Jump có lúc mất một thao tác.

Cấu hình thử giả định:

- Target frame rate trong một vòng test là **60 FPS**; vòng khác thử **30 FPS** nếu nền tảng cho phép.
- `Time.fixedDeltaTime = 0.02 s` (tức mô phỏng vật lý theo bước **50 Hz**).
- Dead zone thử lần lượt `min = 0.10`, `0.15` và `0.25`; giữ `max = 0.95`.
- Test **100 lần Jump** cho từng thiết bị/cách cấu hình được lựa chọn.
- Test stick bằng **30 lần thả tay** sau khi đẩy, kèm 8 hướng di chuyển.
- Thiết bị thật sẽ do nhóm ghi rõ khi thực hiện; **đề không cung cấp số đo latency thực tế**, nên không được tự đặt kết quả rồi coi là phép đo.

### Nhiệm vụ

1. Xác nhận package Input System đang dùng và ghi lại `Active Input Handling`, `Update Mode`, Input Actions `Move`/`Jump`, binding và control scheme.
2. Tạo bảng các thành phần của **input-to-photon** và đánh dấu nơi mỗi công cụ có thể đo: Input Debugger, callback timestamp, Profiler, video tốc độ cao.
3. Tạo script `InputCallbackLatencyProbe` hoặc bản tương đương, đo event→callback cho `Jump`, không log ở từng callback; báo `n, p50, p95, max, invalid`.
4. Tạo script `StickDriftProbe`, đo `ReadUnprocessedValue` và `ReadValue`; thử ba cấu hình dead zone, ghi số lần drift, khả năng đẩy nhẹ và tốc độ tối đa.
5. Dùng `performed` đệm Jump để xử lý trong `FixedUpdate` hoặc đọc `WasPressedThisFrame` trong đúng `Update` phù hợp. Chứng minh không mất/lặp Jump khi frame rate thay đổi.
6. Trên Android thật, thử tap/hold, hai ngón, drag, thả ngoài vùng UI, safe area, pause/resume. Ghi trường hợp nào không đúng.
7. Thử gamepad USB và Bluetooth nếu có, ghi rõ thiết bị được OS nhận diện và PlayerInput pair thế nào. Không dùng `Gamepad.current` để chọn người chơi trong local multiplayer.
8. Lấy ít nhất một phép đo **end-to-end** bằng video quan sát thao tác vật lý cùng frame phản hồi nếu có điều kiện; nêu rõ độ phân giải thời gian của video.
9. Lập bảng A/B cho dead zone và update mode, giữ các yếu tố còn lại tương đồng; chọn cấu hình dựa trên **độ chính xác thao tác + latency + cảm giác điều khiển**, không chỉ một chỉ số.
10. Viết báo cáo gọn về lỗi tìm được, bước tái hiện, nguyên nhân, thay đổi và kiểm thử regression trên thiết bị khác.

### Gợi ý tự đối chiếu

- Có định nghĩa rõ **timestamp event→callback** không phải toàn bộ input-to-photon.
- `Update Mode` được ghi nhận; các sự kiện rời rạc được đọc đúng domain hoặc được buffer để không miss/duplicate.
- `StickDeadzone` được phân biệt với `AxisDeadzone`, có kiểm tra processor ở cả control và binding.
- Mỗi phép đo ghi **thiết bị, OS, Input System package, FPS, kết nối và số mẫu**.
- Các giá trị minh họa không bị trình bày như kết quả đo thật.
- Trên mobile có thử **multitouch**, release/cancel và safe area, không chỉ một tap giữa màn hình.
- Có xét `PlayerInput`/`InputUser` và tình huống thay thiết bị.
- Không có `Debug.Log` mỗi frame trong bản thu số liệu độ trễ.
- Có kết luận từ p50/p95 **và** tỷ lệ miss/duplicate, cùng frame time.
- Có kế hoạch test lại sau khi thay dead zone để bảo đảm không làm mất thao tác tinh tế.

## 13. Checklist trước khi phát hành

- [ ] Tất cả binding hỗ trợ đúng nền tảng mục tiêu và control scheme đang hoạt động.
- [ ] Không có tình trạng một nút gây hai thao tác do đọc trùng ở legacy/new Input System hoặc nhiều listener.
- [ ] Jump/Interact không bị miss khi frame rate thấp hoặc khác fixed timestep.
- [ ] Gamepad không drift đáng kể khi thả tay, và vẫn điều khiển chính xác ở mức input nhỏ.
- [ ] Dead zone/trigger press point được kiểm tra trên nhiều thiết bị; không áp processor chồng không chủ đích.
- [ ] Touch xử lý đúng tap, hold, swipe, đa ngón, Ended/Canceled, pause/resume.
- [ ] UI có EventSystem/InputSystemUIInputModule và vùng bấm phù hợp màn hình/safe area.
- [ ] Đã đo p50/p95, miss/duplicate; chỉ tiêu có định nghĩa và đủ mẫu.
- [ ] Có kiểm thử input-to-photon hoặc đánh dấu rõ chỉ mới có số đo phần mềm.
- [ ] Đã kiểm tra CPU/GPU/frame pacing, không quy mọi trễ cho Input System.
- [ ] Các lần đo được thực hiện trên **bản build thiết bị thật** và có bản phát hành gần thực tế để xác nhận.
- [ ] Đã lưu biên bản thiết bị, phiên bản package, thiết lập input và kết quả regression.

## 14. Tóm tắt

- **Input latency** có nhiều lớp: từ phần cứng/OS đến callback, gameplay, render và màn hình. Phải đặt tên chỉ số theo **điểm bắt đầu–kết thúc**.
- **Dynamic Update** thường cho kết quả đầu vào sớm hơn trong những tình huống cần tối ưu độ trễ; với vật lý `FixedUpdate`, dùng **cache/buffer** để tránh mất hoặc lặp thao tác rời rạc.
- **Dead zone** giải quyết nhiễu quanh tâm stick. Chọn min/max bằng **đo trên thiết bị**, không chọn theo một công thức chung cho mọi gamepad.
- **Input Debugger** dùng kiểm tra device/event/binding; **Profiler** dùng tìm nghẽn CPU/GPU; **video tốc độ cao** giúp quan sát độ trễ thực tế từ thao tác đến hiển thị.
- **Android/iOS, gamepad USB/Bluetooth và màn hình có refresh rate khác nhau** phải có kịch bản test riêng. Simulator và Editor hỗ trợ phát hiện lỗi sớm nhưng không thay thế build chạy trên thiết bị.
- **p95, miss rate, duplicate rate và phản hồi người chơi** quan trọng cùng nhau. Một thao tác không được ghi nhận không xuất hiện trong danh sách callback latency.

Kiểm thử input tốt giúp điều khiển nhân vật, vật lý, UI và âm thanh phản hồi nhất quán ở nhiều scene và prefab, đồng thời cung cấp dữ liệu thực để quyết định khi nào cần tối ưu mã C#, thay đổi cấu hình Input System hay giảm chi phí render trên thiết bị đích.

## Tài liệu tham khảo chính thức

1. Unity Input System, [Timing and latency](https://github.com/Unity-Technologies/InputSystem/blob/develop/Packages/com.unity.inputsystem/Documentation~/timing-and-latency.md): tổng quan pipeline nhận/xử lý input và giới hạn về timing.
2. Unity Input System 1.15, [Select an appropriate input processing mode](https://docs.unity.cn/Packages/com.unity.inputsystem%401.15/manual/timing-select-mode.html): lựa chọn Dynamic/Fixed/Manual update.
3. Unity Input System 1.15, [Optimize for fixed-timestep or physics-based scenarios](https://docs.unity.cn/Packages/com.unity.inputsystem%401.15/manual/timing-optimize-fixed-update.html): cách tránh input lag khi xử lý vật lý.
4. Unity Input System 1.12, [Avoid missed or duplicate discrete events](https://docs.unity.cn/Packages/com.unity.inputsystem%401.12/manual/timing-missed-duplicate-events.html): rủi ro `WasPressedThisFrame` ở sai update domain.
5. Unity Input System 1.13, [Optimize for dynamic update scenarios](https://docs.unity.cn/Packages/com.unity.inputsystem%401.13/manual/timing-optimize-dynamic-update.html): đọc input trong `Update` với polling hoặc callback.
6. Unity Input System 1.15, [Processor types — Stick Deadzone / Axis Deadzone](https://docs.unity.cn/Packages/com.unity.inputsystem%401.15/manual/ProcessorTypes.html): processor và tham số min/max.
7. Unity Input System 1.14, [InputSettings](https://docs.unity.cn/Packages/com.unity.inputsystem%401.14/api/UnityEngine.InputSystem.InputSettings.html): Default Deadzone, threshold và Update Mode.
8. Unity Input System 1.14, [Debugging](https://docs.unity.cn/Packages/com.unity.inputsystem%401.14/manual/Debugging.html): Input Debugger, remote devices và event trace.
9. Unity Input System 1.12, [InputAction.CallbackContext](https://docs.unity.cn/Packages/com.unity.inputsystem%401.12/api/UnityEngine.InputSystem.InputAction.CallbackContext.html): `time`, `startTime`, `performed` và thông tin callback.
10. Unity Input System 1.19, [Gamepad support](https://docs.unity.cn/Packages/com.unity.inputsystem%401.19/manual/Gamepad.html): thiết bị hỗ trợ và cơ chế polling trên một số backend.
11. Unity Input System 1.14, [Touch / Enhanced Touch](https://docs.unity.cn/Packages/com.unity.inputsystem%401.14/manual/Touch.html): xử lý touch và nhiều ngón trên thiết bị di động.
12. Unity Input System 1.14, [Player Input component](https://docs.unity.cn/Packages/com.unity.inputsystem%401.14/manual/PlayerInput.html): action maps, control schemes và phân phối thiết bị tới người chơi.
13. Unity Manual, [Profiler overview](https://docs.unity3d.com/Manual/Profiler.html): phân tích CPU, GPU và hiệu năng build.
14. Unity Manual, [Frame rate management](https://docs.unity3d.com/Manual/TimeFrameManagement.html): quan hệ `Update`, `FixedUpdate` và thời gian frame.

> Đường dẫn tài liệu Input System nêu rõ **phiên bản package** để người học đối chiếu với phiên bản đang cài. Khi Unity Editor/package khác nhau, cần xác minh lại tên menu, API, phương thức đo và kết quả trên bản build thật; vòng Content QA chuyên môn được dành cho STEP 6.
