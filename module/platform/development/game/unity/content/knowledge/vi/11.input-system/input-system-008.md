# Hỗ trợ nhiều người chơi cục bộ và phân bổ thiết bị

Một trò chơi Unity có chế độ **local multiplayer** cho phép hai hoặc nhiều người chơi trên **cùng một thiết bị chạy game**, chẳng hạn hai tay cầm cùng điều khiển các nhân vật trong một đấu trường hoặc bốn người cùng chơi trên màn hình chia ô. Thách thức không chỉ là đọc được phím bấm: trò chơi phải biết **tín hiệu nào thuộc người chơi nào**, cho phép thiết bị mới tham gia, xử lý khi tay cầm bị rút và tránh để một thao tác điều khiển đồng thời nhiều nhân vật ngoài ý muốn.

Bài này thuộc chương **Nhập liệu** của module **GAME_UNITY**, tập trung vào **Unity Input System package**, `PlayerInput` và `PlayerInputManager`. Người học sẽ áp dụng cách tổ chức GameObject/prefab, C#/`MonoBehaviour`, scene, camera, UI và trạng thái phiên chơi để tạo trải nghiệm nhiều người chơi cục bộ có thể kiểm thử trên Editor và Player của thiết bị đích.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **thiết bị**, **action**, **control scheme** và **người chơi**.
- Tạo `Input Actions` asset để một hành vi như `Move` nhận được từ cả bàn phím và gamepad.
- Cấu hình `PlayerInputManager` tạo prefab người chơi mới và gán input device hợp lệ cho từng người.
- Viết script di chuyển chỉ sử dụng input thuộc **instance PlayerInput của nhân vật đó**.
- Chọn camera chung hoặc split-screen, đồng thời thiết kế UI không bị tranh quyền điều hướng.
- Xử lý tham gia, rời phiên, mất/kết nối lại tay cầm và các tình huống nhiều người muốn dùng chung bàn phím.
- Kiểm thử các luồng ghép thiết bị, đổi scene, tạm dừng và build trên thiết bị đích.

## 1. Local multiplayer không đồng nghĩa network multiplayer

| Kiểu chơi | Mô hình | Ví dụ |
| --- | --- | --- |
| **Local multiplayer** | Nhiều người dùng chung một máy/thiết bị và thường chung một phiên mô phỏng game. | Hai gamepad điều khiển hai nhân vật trên cùng PC. |
| **Split-screen** | Một cách **hiển thị** local multiplayer bằng nhiều camera/viewport. | Mỗi người chơi nhìn màn hình riêng trên cùng TV. |
| **Shared-screen** | Các nhân vật cùng xuất hiện trong một khung hình do camera chung quản lý. | Trò chơi co-op top-down. |
| **Online/network multiplayer** | Các người chơi kết nối qua mạng, cần đồng bộ trạng thái và quyền điều khiển giữa nhiều máy. | Người chơi ở hai nhà khác nhau kết nối máy chủ. |

`PlayerInputManager` phục vụ **tổ chức người chơi và thiết bị input trên cùng Unity Player**; nó không tự thêm kết nối mạng, đồng bộ vị trí nhân vật hay xử lý rollback/latency. Một trò chơi vừa local vừa online cần kiến trúc mạng riêng, không nên coi số `PlayerInput` là số người chơi đang kết nối qua Internet.

## 2. Các thành phần chính của Input System

Để làm local multiplayer, cần phân biệt những lớp trách nhiệm:

| Thành phần | Vai trò | Câu hỏi nó trả lời |
| --- | --- | --- |
| **Input device** | Đối tượng biểu diễn thiết bị thực/ảo như `Gamepad`, `Keyboard`, `Mouse`, `Touchscreen`. | Người dùng đã thao tác trên thiết bị nào? |
| **Input action** | Ý nghĩa gameplay như `Move`, `Jump`, `Attack`, không phụ thuộc một nút cụ thể. | Người chơi đang muốn thực hiện hành vi gì? |
| **Binding** | Ánh xạ đường điều khiển, ví dụ `<Gamepad>/leftStick` đến `Move`. | Nút/trục nào kích hoạt action? |
| **Control scheme** | Nhóm yêu cầu thiết bị và tập binding tương ứng, ví dụ `Gamepad` hoặc `KeyboardMouse`. | Cần những loại thiết bị nào cho cách chơi này? |
| **Input Actions asset** | Tập action maps, actions, bindings và control schemes được lưu thành asset. | Thiết lập input dùng chung của dự án là gì? |
| **PlayerInput** | Component đại diện cho **một người chơi cục bộ**, quản lý actions và thiết bị được ghép với người đó. | Những tín hiệu nào thuộc nhân vật này? |
| **PlayerInputManager** | Điều phối việc thêm người chơi cục bộ, instantiate player prefab và hỗ trợ chia màn hình. | Khi nào tạo nhân vật mới, gán thiết bị nào? |
| **InputUser** | API cấp thấp hơn để quản lý ghép thiết bị, control scheme và trạng thái một người dùng input. | Nếu cần điều khiển pairing chi tiết thì làm sao? |

Một mô hình trách nhiệm:

```mermaid
flowchart TD
    A["Gamepad A"] --> P1["PlayerInput #0"]
    B["Gamepad B"] --> P2["PlayerInput #1"]
    C["Keyboard + Mouse"] -. "Tùy cấu hình" .-> P3["PlayerInput #2"]
    M["PlayerInputManager"] -->|"Join / tạo prefab"| P1
    M -->|"Join / tạo prefab"| P2
    M -->|"Join / tạo prefab"| P3
    P1 --> G1["Player Character #0"]
    P2 --> G2["Player Character #1"]
    P3 --> G3["Player Character #2"]
    P1 -. "camera / UI" .-> V1["Viewport / UI 0"]
    P2 -. "camera / UI" .-> V2["Viewport / UI 1"]
```

**Một bản asset Input Actions có thể dùng chung làm khuôn**, nhưng mỗi `PlayerInput` phải xử lý trạng thái action và thiết bị của **người chơi riêng**. Đừng tạo script di chuyển luôn đọc `Gamepad.current` rồi gắn lên tất cả prefab: `Gamepad.current` là một thiết bị hiện tại ở cấp hệ thống, **không** có nghĩa là tay cầm đã được ghép với nhân vật đó.

## 3. Chuẩn bị dự án và Input Actions

### 3.1. Kích hoạt Unity Input System

1. Mở **Window → Package Manager** và kiểm tra dự án đã cài package **Input System** (`com.unity.inputsystem`).
2. Trong **Project Settings → Player**, tìm **Active Input Handling** và chọn **Input System Package (New)** hoặc **Both**, tùy nhu cầu tương thích dự án. Unity có thể yêu cầu khởi động lại Editor để áp dụng.
3. Tạo `Input Actions` asset, ví dụ `LocalControls.inputactions`, bằng menu tạo asset tương ứng trong Project window.
4. Kiểm tra các gamepad được nhận bằng **Input Debugger** của Input System hoặc công cụ kiểm tra thiết bị phù hợp phiên bản Unity trước khi gỡ lỗi logic game.

**Lưu ý:** nếu dự án chỉ bật Input System mới, code gọi API cũ như `Input.GetAxis` hoặc `Input.GetKeyDown` theo **Legacy Input Manager** có thể không hoạt động theo thiết lập mong muốn. Bài này sử dụng `UnityEngine.InputSystem` để tránh trộn hai hệ khi phân bổ người chơi.

### 3.2. Thiết kế action map theo hành vi

Tạo một action map tên `Gameplay` với:

| Action | Action Type | Control Type | Binding ví dụ |
| --- | --- | --- | --- |
| `Move` | Value | Vector2 | `<Gamepad>/leftStick`; `2D Vector` composite của phím WASD |
| `Jump` | Button | Button | `<Gamepad>/buttonSouth`; `<Keyboard>/space` |
| `Attack` | Button | Button | `<Gamepad>/buttonWest`; `<Mouse>/leftButton` hoặc một phím phù hợp |

`2D Vector` composite kết hợp bốn phím lên/xuống/trái/phải thành `Vector2`. Với game 3D top-down trong ví dụ thực hành, `Move.x` điều khiển trục X và `Move.y` điều khiển trục Z; dự án 2D có thể ánh xạ X/Y thay vì X/Z.

Tạo thêm action map `UI` nếu cần điều hướng menu, xác nhận và hủy. Tách `Gameplay` và `UI` giúp chủ động bật hành vi trong lúc chơi, tạm dừng hoặc ở menu. Khi tắt map gameplay, cần xác định lúc nào xóa vận tốc hay state nút đang giữ.

### 3.3. Thiết kế control schemes

Ví dụ hai scheme:

- `Gamepad`: yêu cầu một thiết bị loại Gamepad; các binding gamepad gắn với nhóm `Gamepad`.
- `KeyboardMouse`: yêu cầu Keyboard và Mouse (nếu trò chơi dùng cả hai); các binding bàn phím/chuột gắn với nhóm tương ứng.

**Control scheme không phải tên người chơi.** Hai người có thể đều chọn scheme `Gamepad` nhưng được ghép với hai **Gamepad instance khác nhau**. Tương tự, scheme `KeyboardMouse` thường cần cả hai thiết bị được gán hợp lệ cho **cùng một PlayerInput**; chỉ ghép bàn phím nhưng thiếu chuột có thể làm scheme không thỏa yêu cầu.

Không nên gán cùng một binding trần cho mọi scheme rồi hy vọng Unity tự hiểu mục đích chia người chơi. Dùng **binding groups** và cách ghép thiết bị phù hợp để hạn chế việc action của người này nhận sự kiện từ thiết bị người khác.

## 4. PlayerInput đại diện cho một người chơi

Trên player prefab, `PlayerInput` kết nối **Input Actions asset**, **Default Action Map**, **Default Control Scheme** (nếu muốn cố định) và cách phát thông báo tới script gameplay.

| Thiết lập | Ví dụ cho bài thực hành | Vai trò |
| --- | --- | --- |
| **Actions** | `LocalControls.inputactions` | Các action mà người chơi sẽ sử dụng. |
| **Default Action Map** | `Gameplay` | Map được kích hoạt khi instance sẵn sàng, nếu phù hợp thiết lập. |
| **Default Control Scheme** | Để Unity chọn theo thiết bị được ghép, hoặc đặt chủ đích | Tránh áp một scheme không có đủ thiết bị. |
| **Behavior / Notification Behavior** | `Send Messages` | Gọi `OnMove`/`OnJump` trên script cùng GameObject theo tên action. |
| **Camera** | Camera con của prefab, nếu split-screen | Camera gắn với viewport của người chơi. |

`PlayerInput` có những thông tin quan trọng:

- `playerIndex`: chỉ số do hệ thống quản lý người chơi local gán cho instance. Không nhất thiết là chỉ số danh sách liên tiếp trong mọi giai đoạn join/leave; **không** dùng nó làm ID tài khoản hoặc khóa savegame lâu dài.
- `devices`: tập thiết bị đang được ghép với người chơi; một người có thể dùng nhiều thiết bị (như Keyboard + Mouse).
- `currentControlScheme`: scheme được chọn hiện tại nếu hệ thống có cấu hình scheme.
- `actions`: tập action dành cho instance; khi có nhiều `PlayerInput` dùng cùng một asset gốc, Unity quản lý action state theo từng player.
- `currentActionMap`: map đang được kích hoạt theo luồng của người chơi, hữu ích khi chuyển từ gameplay sang UI.

**Không lưu `InputAction` từ một asset toàn cục rồi dùng chung cho mọi nhân vật** nếu mục đích là đọc input riêng theo thiết bị đã ghép. Hãy nhận input từ `PlayerInput` của chính instance hoặc thao tác với bộ actions của player đó.

## 5. Ví dụ C#: di chuyển độc lập cho từng player prefab

Tạo file **`LocalPlayerMover.cs`**:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

// Ví dụ minh họa chuyển động Transform trong đấu trường 3D phẳng.
// Không dùng trực tiếp cho Rigidbody động nếu cần mô phỏng vật lý.
public sealed class LocalPlayerMover : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float moveSpeed = 4f;

    private Vector2 movement;
    private PlayerInput playerInput;

    private void Awake()
    {
        playerInput = GetComponent<PlayerInput>();
        if (playerInput == null)
        {
            Debug.LogError(
                "[PLAYER_INPUT_MISSING] Prefab thiếu PlayerInput.", this);
            enabled = false;
        }
    }

    // Được gọi khi PlayerInput Behavior = Send Messages
    // và action có tên chính xác là "Move".
    private void OnMove(InputValue value)
    {
        movement = value.Get<Vector2>();
    }

    private void Update()
    {
        if (playerInput == null || !playerInput.inputIsActive)
            return;

        Vector3 direction = new Vector3(movement.x, 0f, movement.y);
        direction = Vector3.ClampMagnitude(direction, 1f);

        transform.position += direction * moveSpeed * Time.deltaTime;
    }

    private void OnDisable()
    {
        movement = Vector2.zero;
    }
}
```

**Cách hoạt động:**

1. `PlayerInput` của **mỗi instance** theo dõi action `Move` từ những thiết bị đã ghép với instance đó.
2. Khi action phát thông báo, `OnMove(InputValue)` chỉ lưu giá trị `Vector2` mới nhất; không lưu chính đối tượng `InputValue` ngoài thời gian callback.
3. `Update()` dùng giá trị đó để di chuyển đúng Transform của prefab hiện tại theo thời gian `Time.deltaTime`.
4. Khi component bị tắt, `movement` trở về 0 để tránh “kẹt” hướng di chuyển.

Đặt `LocalPlayerMover` **cùng GameObject với `PlayerInput`** vì `Send Messages` phát thông báo theo tên tới các component trên GameObject đó. Nếu script nằm ở một GameObject con hoặc dùng `Invoke Unity Events`, phải cấu hình cách chuyển thông báo cho phù hợp; không trông chờ `OnMove` tự chạy từ mọi nơi trong prefab.

Đoạn mã chỉ dành cho **một ví dụ di chuyển Transform trên mặt phẳng không dùng động lực học Rigidbody**. Với nhân vật có physics, phải dùng cách cập nhật thích hợp với `Rigidbody`/`CharacterController` và hệ va chạm, không ép `transform.position` thay thế điều khiển vật lý.

### Vì sao không dùng Gamepad.current trong script này?

Đoạn code sau **không phù hợp** cho per-player local multiplayer:

```csharp
// Sai phạm vi: cả hai instance có thể đọc cùng một thiết bị hiện tại.
Vector2 move = Gamepad.current.leftStick.ReadValue();
```

Nó cũng có thể gặp lỗi khi `Gamepad.current == null`. `PlayerInput` giúp áp dụng scheme và thiết bị đã ghép cho từng nhân vật; callback `OnMove` là một cách đọc đúng phạm vi.

## 6. Tạo người chơi bằng PlayerInputManager

Tạo scene `LocalArena` với một GameObject tên `LocalPlayers` gắn **PlayerInputManager**. Tạo prefab `LocalPlayer` chứa:

```text
LocalPlayer (prefab root)
├── PlayerInput
├── LocalPlayerMover
├── Mesh / Sprite hiển thị nhân vật
└── (Camera) chỉ khi chọn chế độ split-screen
```

Trong Inspector của `PlayerInputManager`:

| Thuộc tính | Thiết lập minh họa | Mục đích |
| --- | --- | --- |
| **Player Prefab** | `LocalPlayer` | Prefab được tạo khi có người tham gia. |
| **Join Behavior** | `Join Players When Join Action Is Triggered` hoặc `Join Players When Button Is Pressed` | Quy tắc thiết bị nào có thể yêu cầu tham gia. |
| **Join Action** | Một action nút `Join` với binding `<Gamepad>/start`, nếu chọn chế độ Join Action | Giới hạn nút xin tham gia để tránh nhấn ngẫu nhiên tạo player. |
| **Max Player Count** | `2` | Giới hạn số người tham gia ví dụ. |
| **Notification Behavior** | `Invoke Unity Events` (nếu dùng script giám sát ở mục 7) | Cách thông báo khi người chơi tham gia/rời phiên. |
| **Enable Split-Screen** | Tắt ở ví dụ dùng camera chung; bật khi cấu hình camera riêng | Chọn cách chia viewport hiển thị. |

Trong thực tế, tên/vị trí các mục Inspector có thể thay đổi theo phiên bản Unity/Input System, nhưng ý nghĩa là **một manager điều phối các prefab PlayerInput** và ghép thiết bị tương ứng.

### Hai kiểu tham gia tự động

**Join Players When Button Is Pressed:** một nút trên thiết bị chưa được ghép có thể làm xuất hiện người chơi mới. Cách này tiện để thử nhanh với nhiều gamepad, nhưng không lý tưởng cho menu chính nếu bất kỳ nút nào cũng có thể tạo người chơi ngoài ý muốn.

**Join Players When Join Action Is Triggered:** chỉ thao tác khớp **Join Action** (ví dụ nút Start trên gamepad) mới yêu cầu tham gia. Join action cần đúng kiểu Button, binding hợp lệ cho loại thiết bị dự kiến và không bị hiểu nhầm với một action đang dùng trong gameplay.

Lưu ý: thiết bị đã ghép với người chơi hiện hữu không tự trở thành “thiết bị mới” chỉ vì người đó lại nhấn Start. Trò chơi cần có quy tắc rõ để thêm, rời hoặc đổi thiết bị.

### Trình tự join nên được xác định

```mermaid
flowchart TD
    A["Thiết bị chưa ghép gửi Join"] --> B{"Còn chỗ và cho phép join?"}
    B -->|Không| C["Bỏ qua / thông báo đủ người"]
    B -->|Có| D["PlayerInputManager tạo player prefab"]
    D --> E["Ghép thiết bị và chọn control scheme"]
    E --> F["PlayerInput kích hoạt actions"]
    F --> G["Thông báo Player Joined"]
    G --> H["Gán spawn point / camera / UI / thông tin người chơi"]
    H --> I["PlayerReady: cho phép điều khiển"]
```

Trong dự án hoàn chỉnh, **join thành công chưa chắc là nhân vật đã sẵn sàng để chơi**. Bạn có thể cần cấp spawn point, nạp skin, cấu hình HUD và chờ scene hoàn tất khởi tạo. Tốt nhất tách **PlayerJoined** với **PlayerReady** để không bật input trước khi thiết lập xong.

## 7. Theo dõi người tham gia và rời phiên

Tạo script **`LocalPlayerJoinReporter.cs`** và gắn lên một GameObject trong scene, ví dụ `LocalPlayers`:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class LocalPlayerJoinReporter : MonoBehaviour
{
    // Gán qua PlayerInputManager → Notification Behavior:
    // Invoke Unity Events → On Player Joined.
    public void OnPlayerJoined(PlayerInput player)
    {
        if (player == null)
            return;

        // Chỉ minh họa: tách các nhân vật theo index khi thử hai gamepad.
        // Game thật nên dùng spawn slots do session manager quản lý.
        player.transform.position =
            new Vector3(player.playerIndex * 3f, 1f, 0f);

        Debug.Log(
            $"[PLAYER_JOINED] index={player.playerIndex} " +
            $"scheme={player.currentControlScheme}", player);

        foreach (InputDevice device in player.devices)
        {
            Debug.Log(
                $"[PLAYER_DEVICE] player={player.playerIndex} " +
                $"device={device.displayName} id={device.deviceId}",
                player);
        }

        // Không dùng playerIndex làm ID tài khoản lưu vĩnh viễn.
    }

    // Gán qua PlayerInputManager → On Player Left.
    public void OnPlayerLeft(PlayerInput player)
    {
        if (player == null)
            return;

        Debug.Log(
            $"[PLAYER_LEFT] index={player.playerIndex}", this);
    }
}
```

Trong `PlayerInputManager` chọn **Notification Behavior = Invoke Unity Events** và nối các sự kiện **On Player Joined** / **On Player Left** đến hai phương thức public tương ứng trên `LocalPlayerJoinReporter`. Chữ ký callback cần khớp loại tham số của sự kiện ở phiên bản Input System đang dùng. Đặt tên phương thức là `OnPlayerJoined` không đủ để tự nhận Unity Event nếu bạn chưa nối listener trong Inspector.

**Chú ý về On Player Left:** người chơi *rời phiên* theo cơ chế quản lý PlayerInput và một **thiết bị tạm ngắt kết nối** là hai sự kiện khác nhau. Đừng tự mặc định rút tay cầm sẽ hủy ngay prefab hoặc tự phát `OnPlayerLeft`. Game có thể chọn giữ nhân vật, hiển thị thông báo “Reconnect controller” và chờ ghép lại.

**Danh sách người chơi của game** nên do một `LocalSessionManager` hoặc lớp quản lý phiên lưu dưới dạng các đối tượng/record có vòng đời rõ. `playerIndex` tiện cho debug và ánh xạ viewport, nhưng một slot phiên chơi hoặc ID người chơi do trò chơi quản lý hữu ích hơn khi có rời phiên, tham gia lại hoặc lưu profile.

## 8. Phân bổ thiết bị: một người chơi, một hoặc nhiều device

Một người có thể dùng **một gamepad**, nhưng cũng có thể dùng **cặp Keyboard + Mouse**. Những điểm cần phân biệt:

- **Device pairing:** ghép những instance `InputDevice` cụ thể vào một `PlayerInput`/`InputUser`.
- **Control scheme selection:** chọn bộ quy tắc phù hợp với nhóm device đã ghép.
- **Binding resolution:** xác định các đường điều khiển trong action đang được nhận trên nhóm thiết bị đó.
- **Player ownership:** mỗi nhân vật chỉ xử lý input thuộc player của nó.

| Tình huống | Cách hiểu đúng |
| --- | --- |
| Hai gamepad cắm trên PC | Hai thiết bị khác nhau, có thể ghép mỗi gamepad vào một `PlayerInput`. |
| Một người dùng bàn phím và chuột | Một control scheme có thể yêu cầu **hai thiết bị** được ghép cùng một player. |
| Người chơi thứ hai cắm gamepad sau khi game bắt đầu | Thiết bị mới cần được phát hiện, cho tham gia/ghép thiết bị và tạo player khi còn chỗ. |
| Hai người cùng sử dụng **một bàn phím** | Cả hai đều thao tác trên **một Keyboard device**, không phải hai device riêng. Cần thiết kế action/ghép thiết bị chủ động. |
| Một gamepad rút rồi cắm lại | Input System có thể nhận trạng thái mất/tìm lại thiết bị; game cần xác nhận người chơi nào được ghép và xử lý nối lại. |

Không nên suy ra “thiết bị số 0 luôn là Player 1, thiết bị số 1 luôn là Player 2”. Thứ tự thiết bị có thể khác sau lần cắm/rút, khởi động ứng dụng hoặc thay đổi backend hệ điều hành.

### Ghép lại theo lựa chọn của người chơi

Nếu có menu **Assign Controller**, luồng nên là:

1. Xác định **player slot** cần nhận thiết bị.
2. Nhận một thiết bị được chọn từ luồng tương tác rõ ràng (ví dụ người chơi bấm nút trên gamepad muốn gán).
3. Kiểm tra thiết bị có đang được một player khác sử dụng không, và chính sách có cho phép chia sẻ không.
4. Ghép vào `PlayerInput`/`InputUser` phù hợp, chọn lại control scheme nếu cần.
5. Đồng bộ trạng thái action và cập nhật nhãn giao diện theo device thực sự được gán.
6. Kiểm chứng điều khiển của các player còn lại không bị ảnh hưởng.

Unity có API `InputUser` cho trường hợp cần điều khiển pairing sâu hơn, cùng các API chuyển control scheme trên `PlayerInput`. Tuy nhiên, nếu chỉ cần mỗi người có một gamepad và tham gia qua nút Start, **ưu tiên PlayerInputManager** thay vì tự viết lại toàn bộ bộ điều phối thiết bị.

## 9. Hai người dùng chung một bàn phím

Đây là tình huống thường gặp trong trò chơi đối kháng hoặc co-op đơn giản:

- Người chơi 1 di chuyển bằng **WASD**, tương tác bằng **F**.
- Người chơi 2 di chuyển bằng **phím mũi tên**, tương tác bằng **Right Ctrl**.

Hai nhóm phím trên **cùng một bàn phím vật lý** không tạo ra hai đối tượng `Keyboard`. Vì vậy, chế độ tự động join dựa trên “thiết bị chưa ghép” **không tự giải quyết** việc tạo hai người chơi độc lập từ một Keyboard device đã ghép cho player khác.

Có hai hướng thiết kế:

**Hướng A — Một bộ đọc bàn phím chung, xuất lệnh riêng cho từng player.** Một component biết cả hai layout phím sẽ lấy input từ một Keyboard và gửi hai giá trị `Vector2` cho hai nhân vật. Đây là cách rõ ràng cho trò chơi nhỏ sử dụng split-keyboard. Bộ đọc này nên được coi là **adapter của chế độ local keyboard**; gameplay nhân vật vẫn dùng giao diện nhận lệnh di chuyển chung, tránh nhúng thẳng phím WASD/arrow vào mọi controller.

**Hướng B — Cấu hình chia sẻ device có chủ đích qua Input System.** Thiết kế các action/binding tách riêng theo slot và ghép nhiều `InputUser` với cùng Keyboard nếu kiến trúc cho phép. Đây là phương án nâng cao, cần chủ động kiểm soát pairing, schemes, phát sinh action và tránh việc tự động chọn scheme làm cả hai người cùng điều khiển một nhân vật.

**Không giả định:** tạo hai prefab `PlayerInput` với scheme `KeyboardMouse` và đặt mỗi prefab một bộ WASD/mũi tên sẽ tự hoạt động đúng trong mọi dự án. Với một thiết bị được chia sẻ, cần xác minh cách Input System đang ghép và lọc binding cho từng player.

**Giới hạn phần cứng:** nhiều bàn phím có hiện tượng *key ghosting* hoặc giới hạn số phím bấm cùng lúc; hãy thử các tổ hợp thực tế thay vì chỉ thử mỗi người một phím.

## 10. Khi tay cầm bị ngắt hoặc kết nối lại

Trong một game local multiplayer, việc rút dây USB, hết pin Bluetooth, tắt tay cầm hoặc app mất focus đều có thể làm thiết bị không còn gửi input. Hai mục tiêu quan trọng là:

1. **Không để nhân vật tiếp tục chạy theo giá trị stick cuối cùng** nếu device bị mất.
2. **Không nhầm mất thiết bị với người chơi chủ động rời trận.**

`PlayerInput` cung cấp cơ chế thông báo **Device Lost** và **Device Regained** (theo Notification Behavior/Inspector và API tương ứng) để trò chơi biết khi thiết bị ghép với player không còn sẵn dùng hoặc được tìm lại. Nên ghi rõ player liên quan, tạm ngừng input/gameplay theo thiết kế và cho phép kết nối lại.

### Theo dõi thay đổi device ở cấp hệ thống

Để debug thiết bị trên toàn ứng dụng, có thể dùng `InputSystem.onDeviceChange`:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class DeviceChangeLogger : MonoBehaviour
{
    private void OnEnable()
    {
        InputSystem.onDeviceChange += OnDeviceChange;
    }

    private void OnDisable()
    {
        InputSystem.onDeviceChange -= OnDeviceChange;
    }

    private void OnDeviceChange(
        InputDevice device,
        InputDeviceChange change)
    {
        if (device == null)
            return;

        if (change == InputDeviceChange.Added ||
            change == InputDeviceChange.Removed ||
            change == InputDeviceChange.Disconnected ||
            change == InputDeviceChange.Reconnected)
        {
            Debug.Log(
                $"[DEVICE_CHANGE] name={device.displayName} " +
                $"id={device.deviceId} change={change}", this);
        }
    }
}
```

**Giới hạn:** đây là callback **cấp hệ thống**, không phải bằng chứng đã xác định được *người chơi* nào bị ảnh hưởng. Khi cần xử lý UI “Player 2 bị mất tay cầm”, hãy kết hợp dữ liệu pairing của `PlayerInput`/`InputUser` thay vì chỉ dùng thứ tự `Gamepad.all` hoặc `deviceId`. Device ID hữu ích cho log trong một lần chạy, nhưng không mặc định là mã định danh phần cứng bền vững qua mọi lần khởi động.

### Chính sách reconnect

| Vấn đề | Quy tắc nên xác định |
| --- | --- |
| Tay cầm biến mất giữa trận | Tạm ngừng nhân vật hoặc cả trận? Có timeout hay không? |
| Người chơi đang giữ hướng di chuyển | Xóa input đã cache và tránh giữ trạng thái `pressed` cũ. |
| Gamepad mới xuất hiện khi slot còn người chơi | Cho ghép lại slot cũ hay bắt buộc xác nhận? |
| Có hai gamepad giống hệt nhau | Không ghép nhầm người chỉ dựa vào tên thiết bị. |
| Thiết bị được gán cho player khác | Có cho chuyển quyền sở hữu? Ai xác nhận? |
| Không thể reconnect | Có thể rời trận, đưa nhân vật thành AI hoặc trả về menu theo thiết kế? |

Khi input không còn hợp lệ, một hệ thống di chuyển tốt nên đặt giá trị điều khiển về 0 và công bố trạng thái “đang chờ thiết bị” thay vì tiếp tục mô phỏng hành động cũ. Nếu game có menu Pause, bảo đảm người chơi **vẫn có cách điều khiển menu** khi tay cầm chính bị mất (ví dụ bằng một gamepad khác hoặc bàn phím) theo khả năng nền tảng.

## 11. Shared-screen và split-screen là quyết định riêng với pairing

**Phân bổ thiết bị** trả lời “ai điều khiển nhân vật nào?”. **Camera layout** trả lời “người chơi nhìn thấy gì?”. Hai việc có liên quan nhưng không phải một.

### Shared-screen

Một camera duy nhất theo dõi tất cả nhân vật. Cách này phù hợp đấu trường nhỏ và co-op cùng không gian:

- Có thể dùng **một camera của scene**, không bắt buộc đặt camera trong từng player prefab.
- Camera logic tính vùng bao của nhiều nhân vật, điều chỉnh vị trí/zoom theo thiết kế.
- Một HUD chung có thể hiển thị thông tin riêng của Player 1/Player 2; cần gán đúng dữ liệu và màu nhận diện.
- Khi hai nhân vật đi xa nhau, cần xác định quy tắc camera, giới hạn khoảng cách hoặc chuyển chế độ hiển thị.

### Split-screen

Nếu mỗi người cần góc nhìn riêng, mỗi player có thể có **camera riêng** và `PlayerInput.camera` được cấu hình; `PlayerInputManager` có lựa chọn **Enable Split-Screen** để phân chia viewport khi điều kiện được đáp ứng.

Những điểm cần kiểm tra:

| Chủ đề | Cần xử lý |
| --- | --- |
| Camera trong player prefab | Có component `Camera` đúng tham chiếu vào `PlayerInput`; prefab không tạo camera sai vùng hiển thị. |
| Chia viewport | Layout thay đổi khi join/leave; cân nhắc tỷ lệ màn hình, số người tối đa và độ đọc được của HUD. |
| Camera phụ của scene | Không để một camera toàn màn hình phủ lên viewport của các player ngoài chủ đích. |
| Audio Listener | Một cấu hình nhiều camera thường cần kiểm soát để **không có nhiều Audio Listener hoạt động đồng thời** trên cùng một đầu ra audio. |
| Canvas | Dùng thiết kế UI phù hợp với từng viewport/camera hoặc một Canvas tổng có vùng chia rõ; `Screen Space - Overlay` không tự chia đúng vùng theo camera. |
| Hiệu năng | Mỗi camera có thể tăng chi phí render; kiểm thử CPU/GPU, bộ nhớ, UI và chất lượng hình ảnh trên thiết bị đích. |

**Ví dụ:** game co-op 2 người trên PC có thể chạy hai gamepad nhưng chỉ một camera chung. Chuyển sang split-screen sẽ cần quyết định về camera/HUD và render, **không** phải viết lại toàn bộ hệ input từng nhân vật.

## 12. UI cho nhiều người: tránh tranh quyền điều hướng

Game có hai nhân vật nhưng chỉ một **EventSystem** cho mọi menu có thể gặp tình huống cả hai gamepad cùng điều khiển cùng một ô lựa chọn. Điều này có thể phù hợp với **menu Pause chung**, nhưng không phù hợp với menu chọn nhân vật riêng cho mỗi người.

Với Input System:

- `InputSystemUIInputModule` giúp UI nhận input từ Input Actions.
- `MultiplayerEventSystem` hỗ trợ hệ thống UI theo người chơi, cho phép các player có lựa chọn/navigational focus riêng khi được cấu hình phù hợp.
- `PlayerInput.uiInputModule` có thể liên kết input của player với UI module tương ứng; tránh dùng một module toàn cục cho mọi player khi cần điều hướng độc lập.
- Với split-screen, cần đồng bộ canvas, camera và vùng UI của từng player với viewport.

**Lựa chọn thực tế:**

| Nhu cầu UI | Phương án |
| --- | --- |
| Menu chính trước khi có người tham gia | Một UI global và quy tắc ai được phép điều khiển menu. |
| Mỗi người chọn nhân vật độc lập | UI và focus theo player; có thể dùng `MultiplayerEventSystem` riêng, gắn vùng UI của từng slot. |
| Pause chung cả trận | Một coordinator quản lý Pause, xác định người có quyền Resume/Exit, có hỗ trợ thiết bị dự phòng. |
| HUD máu/đạn của từng player | Bind trực tiếp từ `PlayerInput`/nhân vật tương ứng, không lấy “player đầu tiên” bằng Find. |

Không tạo thêm nhiều EventSystem một cách tùy tiện nếu không dùng mô hình UI nhiều người. Cần kiểm tra thiết lập **InputSystemUIInputModule**, các action UI, phạm vi UI và focus khi join, leave, pause hoặc chuyển scene.

## 13. Vòng đời người chơi và scene

Một phiên local multiplayer có thể trải qua:

```text
MainMenu
  ↓ Join controller / chọn slot / chọn nhân vật
Lobby: PlayerJoined (1..N)
  ↓ Mọi người chọn Ready
Load Level01
  ↓ Spawn prefab và bind camera, UI
PlayerReady / GameplayReady
  ↓ Trận đấu
PlayerLeft hoặc mất thiết bị / reconnect
  ↓ Trở về Lobby hoặc MainMenu
```

Cần quyết định **PlayerInput tồn tại ở đâu**:

- **Player prefab sống theo scene:** scene mới tạo lại các player object rồi ghép input với thiết bị phù hợp. Cần quản lý state/thiết bị qua scene và tránh tạo người chơi hai lần.
- **Đối tượng player hoặc session sống qua scene:** chỉ giữ phần thật sự cần dùng, ví dụ session/ghép thiết bị; không giữ camera, HUD và nhân vật của scene cũ vô thời hạn nếu thiết kế không yêu cầu.

Không nên xem `DontDestroyOnLoad` là cách tự động “giải quyết local multiplayer”. Nếu cả manager và các player prefab cùng được tạo lại tại scene sau, bạn có thể có **hai người chơi cùng được gán một gamepad**, hai camera, hai HUD hoặc nhiều event listener.

Tách ba trạng thái rõ ràng:

1. **PlayerJoined:** đã tạo slot/`PlayerInput` và ghép input hợp lệ.
2. **PlayerReady:** nhân vật, spawn, camera và UI đã được thiết lập.
3. **MatchReady:** điều kiện bắt đầu trận đấu của toàn bộ người chơi được đáp ứng.

Khi đổi scene, ưu tiên coordinator chịu trách nhiệm bind lại tham chiếu và cho phép input sau khi các điều kiện ready tương ứng hoàn tất. Không dựa vào thứ tự `Awake` của nhiều player prefab để quyết định người nào bắt đầu trước.

## 14. Khi nào cần join thủ công?

`PlayerInputManager` có thể hỗ trợ chế độ **Join Players Manually** để trò chơi tạo hoặc ghép người chơi theo quy trình menu riêng. Chọn hướng này khi:

- Người chơi chọn slot, nhân vật hoặc hồ sơ trước khi được tạo instance.
- Cần chuyển gamepad giữa các player một cách kiểm soát.
- Hai người dùng chung bàn phím và logic phải quản lý phân phối phím riêng.
- Cần giữ trạng thái lobby trong lúc tải scene rồi tái sử dụng thông tin player ở trận đấu.
- Thiết bị đầu vào không theo mô hình thông thường của một gamepad cho mỗi player.

Các API cấp thấp như `InputUser.PerformPairingWithDevice` hoặc các phương thức tạo PlayerInput có tham số thiết bị có thể được dùng trong kiến trúc nâng cao. Nhưng pairing thủ công cần xử lý cả **unpair**, control scheme, activation/deactivation của actions và vòng đời của device; không chỉ tạo hai prefab rồi để cả hai đọc `Gamepad.current`.

Với phiên đơn giản hai gamepad và nút Start để join, **chế độ tự động** thường đủ dễ hiểu và ít mã dễ sai hơn.

## 15. Kiểm thử phân bổ input trên nhiều loại thiết bị

Nên kiểm tra theo **một ma trận**, không chỉ thử thành công lần đầu:

| Trường hợp | Kỳ vọng | Điều cần quan sát |
| --- | --- | --- |
| Cắm gamepad A, nhấn Join | Chỉ tạo Player 1. | Có một prefab, scheme Gamepad và thiết bị A được ghép. |
| Cắm gamepad B, nhấn Join | Tạo Player 2, không điều khiển Player 1. | Hai `playerIndex`, hai device instance khác nhau. |
| Di chuyển left stick A | Chỉ Player 1 di chuyển. | Player 2 không có giá trị input từ A. |
| Di chuyển left stick B | Chỉ Player 2 di chuyển. | Player 1 không có giá trị input từ B. |
| Nhấn Join lần nữa trên device đã ghép | Không nhân đôi player ngoài ý muốn. | Số player và log join không tăng sai. |
| Đã đạt Max Player Count, cắm gamepad C | Không vượt giới hạn số người. | Có phản hồi hoặc từ chối theo thiết kế. |
| Rút gamepad B giữa trận | Player 2 không tiếp tục chạy theo input cũ; Player 1 vẫn hoạt động. | Thông báo device lost và trạng thái nhân vật. |
| Cắm lại gamepad B | Reconnect theo chính sách, không gán nhầm sang Player 1. | Pairing sau reconnect và scheme hợp lệ. |
| Player 2 rời phiên | Dọn player/slot, camera, UI, event theo thiết kế. | Không còn đối tượng/handler trùng. |
| Thử Keyboard + Mouse | Có thể điều khiển player dành cho scheme này nếu đủ device. | Không gây input lên gamepad player. |
| Thử split-keyboard | Chỉ hoạt động khi có cơ chế chia phím/chia device rõ ràng. | WASD/arrow không điều khiển nhầm nhân vật. |
| Chuyển scene rồi quay lại lobby | Không còn duplicate manager hoặc input lặp. | Số instance và device ownership vẫn đúng. |

**Kiểm thử Player thực tế:** trên Windows/macOS/Linux, Android/iOS và những nền tảng khác, khả năng nhận gamepad, kết nối Bluetooth, hỗ trợ nút, focus, gián đoạn nền hoặc số lượng gamepad đồng thời có thể khác nhau. Không kết luận hành vi từ **Editor Play Mode** là đúng trên mọi thiết bị. Build và kiểm thử đúng tổ hợp **nền tảng + thiết bị + số người chơi** dự kiến hỗ trợ.

Đối với ứng dụng mobile, cân nhắc cả touch UI, gamepad Bluetooth và ứng dụng chuyển nền/quay lại foreground. Đối với ứng dụng Web, quyền truy cập gamepad và cách trình duyệt phát tín hiệu có thể phụ thuộc môi trường; cần xác minh ở trình duyệt đích.

## 16. Bài thực hành: hai gamepad điều khiển hai nhân vật

**Mục tiêu:** thiết kế một đấu trường 3D phẳng có hai nhân vật độc lập, tham gia bằng hai gamepad và hiển thị log cho biết thiết bị nào thuộc player nào.

### Điều kiện thực hành

- Unity có package Input System đang hoạt động.
- Một scene `LocalArena` và một prefab `LocalPlayer`.
- Hai gamepad được Input System nhận diện; nếu chỉ có một gamepad, vẫn có thể làm phần kiểm tra một player và thực hiện các phần còn lại khi có đủ thiết bị hoặc môi trường input mô phỏng phù hợp.

### Các bước

1. **Tạo action asset.** Trong `LocalControls.inputactions`, tạo map `Gameplay` với action `Move` kiểu **Value/Vector2**. Bind `<Gamepad>/leftStick`. Tạo control scheme `Gamepad`, gán binding vào nhóm scheme đó.
2. **Tạo Join action.** Tạo action nút `Join` với binding `<Gamepad>/start` phù hợp với Input System, dùng cho `PlayerInputManager` ở chế độ **Join Players When Join Action Is Triggered**.
3. **Tạo prefab.** Tạo một Capsule làm root `LocalPlayer`, gắn `PlayerInput` và `LocalPlayerMover` cùng root. Gán action asset, đặt Default Action Map là `Gameplay`, Behavior là **Send Messages**. Thêm một MeshRenderer hoặc hình ảnh dễ phân biệt player.
4. **Tạo manager.** Trong `LocalArena`, thêm GameObject `LocalPlayers` với `PlayerInputManager`, gán prefab, Max Player Count = 2, Join Action phù hợp, **Enable Split-Screen = false**. Thêm `LocalPlayerJoinReporter` và cấu hình hai sự kiện Unity Event tương ứng.
5. **Tạo sàn và camera chung.** Đặt camera nhìn bao quát đấu trường, sàn đơn giản. Vì ví dụ dùng `transform.position`, tránh kỳ vọng phản ứng Rigidbody vật lý khi hai Capsule đi qua nhau; đây là bài tập phân bổ input, không phải mô phỏng va chạm.
6. **Chạy và tham gia.** Nhấn Play. Dùng gamepad A nhấn Start rồi gamepad B nhấn Start. Quan sát có hai instance `LocalPlayer` ở hai vị trí X khác nhau theo ví dụ giám sát, và hai log `PLAYER_JOINED`; mỗi player có `devices` khác nhau.
7. **Kiểm tra cô lập input.** Chỉ di chuyển analog stick A, sau đó B. Mỗi nhân vật chỉ được điều khiển bởi gamepad đã ghép. Nếu cả hai cùng di chuyển, kiểm tra script có đọc `Gamepad.current` hay dùng chung asset/action state sai phạm vi không.
8. **Kiểm tra giới hạn.** Thử gamepad thứ ba hoặc một lần Join lặp; số player không được vượt Max Player Count. Kiểm tra log không tạo thêm nhân vật ngoài ý định.
9. **Kiểm tra mất kết nối.** Rút gamepad B trong môi trường thử an toàn, xác định player bị ảnh hưởng và chính sách Pause/Wait/Reconnect. Không giả định log `PLAYER_LEFT` xuất hiện ngay.
10. **Thử split-screen nâng cao.** Thêm Camera vào mỗi player prefab, nối vào field Camera của `PlayerInput`, bật chế độ split-screen trên manager và xử lý viewport/HUD/Audio Listener. Quan sát cách layout thay đổi khi người thứ hai tham gia; thử ở các tỷ lệ màn hình khác nhau.

### Kỳ vọng sau thực hành

| Hành động | Kết quả dự kiến |
| --- | --- |
| A nhấn Join | Một player prefab, một gamepad được ghép. |
| B nhấn Join | Thêm player thứ hai, gán gamepad B. |
| A đẩy stick | Chỉ nhân vật A di chuyển. |
| B đẩy stick | Chỉ nhân vật B di chuyển. |
| Rút B | Nhận sự kiện/device state phù hợp; không chuyển input của A cho B. |
| Bật split-screen và gán camera đúng | Mỗi player có viewport của mình; UI/Audio Listener được cấu hình tránh xung đột. |

**Tiêu chí hoàn thành:** không có hai player đọc nhầm cùng gamepad, các player có prefab và action lifecycle rõ ràng, giới hạn người tham gia được áp dụng, thao tác ngắt/kết nối lại có chính sách, và khi đổi camera layout không cần viết lại script `LocalPlayerMover`.

## 17. Những lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể xảy ra | Cách kiểm tra/sửa |
| --- | --- | --- |
| Nhấn Start nhưng không tạo Player 2 | Join action/binding chưa đúng; gamepad chưa được nhận; manager không cho join hoặc đã đạt Max Player Count. | Kiểm tra Input Debugger, Join Behavior, Join Action và các thiết bị đã pair. |
| Cả hai nhân vật di chuyển cùng lúc | Script đọc `Gamepad.current` hoặc input toàn cục, không đọc action riêng mỗi player. | Dùng `PlayerInput` instance/`OnMove` và kiểm tra `devices`. |
| `OnMove` không được gọi | Tên action/kiểu Value sai, Behavior sai, script không cùng GameObject, action map chưa enabled. | Kiểm tra `Gameplay.Move`, kiểu `Vector2`, Send Messages và Default Action Map. |
| Gamepad thứ hai bị nhận là thiết bị của player đầu | Logic pairing/scheme sai hoặc code ghép thiết bị không kiểm tra quyền sở hữu. | Log `PlayerInput.devices` và thiết kế pairing chủ động. |
| Keyboard và Mouse không hoạt động cùng nhau | Scheme yêu cầu cả hai device nhưng mới pair một; binding group sai. | Kiểm tra requirements và nhóm binding của `KeyboardMouse`. |
| Hai người cùng bàn phím không join được bằng manager mặc định | Chỉ có **một Keyboard device**, không phải hai thiết bị độc lập. | Chọn split-keyboard adapter hoặc pairing chia sẻ device có kiểm soát. |
| Rút gamepad nhưng nhân vật vẫn chạy | Giá trị di chuyển đã cache không được xóa khi mất device. | Xóa state input, tạm ngừng gameplay; lắng nghe Device Lost của đúng player. |
| Player mới không có UI hoặc camera | Chỉ tạo prefab mà chưa thiết lập view/viewport/scene binding. | Tách PlayerJoined và PlayerReady; gán camera và HUD. |
| Split-screen hiển thị camera phủ toàn màn hình | Camera main của scene hoặc Camera của player chưa cấu hình. | Kiểm tra `PlayerInput.camera`, viewport, thứ tự render/culling. |
| Hai UI cùng thay đổi focus khi người chơi khác bấm nút | Dùng chung UI module/EventSystem cho những UI cần điều hướng độc lập. | Cấu hình `MultiplayerEventSystem` và input module riêng. |
| Chuyển scene tạo duplicate controller | Manager/prefab bị giữ lại và được tạo thêm một lần nữa. | Xác định vòng đời session, quản lý join/spawn và dọn object cũ. |
| Chạy đúng Editor nhưng sai trên máy khách | Device/backend/focus/platform khác. | Kiểm thử Development Build và thiết bị đích. |

## 18. Câu hỏi tự kiểm tra

Hãy trả lời trước khi xem gợi ý:

1. Phân biệt local multiplayer, shared-screen, split-screen và network multiplayer.
2. Vai trò của `PlayerInput` khác `PlayerInputManager` ở điểm nào?
3. Vì sao hai script trên hai player prefab không nên dùng `Gamepad.current` để xác định hướng di chuyển?
4. `ControlScheme = Gamepad` có đồng nghĩa với “người chơi 1” không?
5. Nếu Keyboard + Mouse được khai báo chung thành một scheme nhưng chỉ ghép Keyboard, vấn đề nào có thể xảy ra?
6. Tại sao một bàn phím dùng chung không giống trường hợp hai gamepad độc lập?
7. Khi gamepad bị rút, có nên lập tức gọi hành vi “Player Left” và xóa nhân vật trong mọi trò chơi không?
8. Khi tạo mới PlayerInput, `PlayerJoined` có đủ để bật gameplay nếu scene còn phải tải nhân vật/camera không?
9. Nếu hai người có HUD/menu điều hướng độc lập, tại sao một EventSystem toàn cục có thể không đủ?
10. Vì sao `playerIndex` không nên là ID lưu hồ sơ người chơi lâu dài?

**Gợi ý tự đối chiếu:**

1. Local multiplayer là nhiều người cùng một thiết bị chạy game; shared/split-screen là hai cách hiển thị, còn network multiplayer yêu cầu liên kết nhiều máy và đồng bộ mạng.
2. `PlayerInput` quản lý input của một người; `PlayerInputManager` điều phối việc thêm người, tạo prefab, ghép thiết bị và hỗ trợ split-screen.
3. `Gamepad.current` không phải thiết bị đã ghép riêng cho mỗi player; hai instance có thể đọc cùng một gamepad.
4. **Không.** Nhiều người có thể dùng cùng loại scheme nhưng với các gamepad instance khác nhau.
5. Scheme có thể không thỏa yêu cầu thiết bị; action của chuột không hoạt động hoặc pairing không đúng.
6. Một Keyboard chỉ là một device; phải chia phím và phân phối lệnh chủ động hoặc xây dựng cơ chế shared-device pairing thay vì đợi hai unpaired Keyboard xuất hiện.
7. **Không bắt buộc.** Tùy thiết kế có thể giữ slot, tạm dừng, cho reconnect hoặc cho rời; mất device và leave là hai trạng thái khác nhau.
8. **Không.** Cần đợi PlayerReady/GameplayReady và mọi phụ thuộc thiết yếu đã được gán hợp lệ.
9. Hai người cần focus/UI actions khác nhau; có thể dùng `MultiplayerEventSystem`, UI module và vùng giao diện riêng.
10. Chỉ số này thuộc quản lý instance hiện tại và có thể thay đổi/không liên tiếp qua join/leave; profile nên có ID do ứng dụng quản lý.

**Nguyên tắc cốt lõi:** hãy thiết kế một **quan hệ rõ ràng giữa player slot → PlayerInput → thiết bị đã ghép → gameplay prefab → camera/UI**. Input action mô tả *người chơi muốn làm gì*; pairing quyết định *ai gửi lệnh đó*. Tách được hai trách nhiệm này giúp trò chơi Unity mở rộng từ một người chơi sang nhiều người chơi cục bộ mà vẫn dễ kiểm thử, xử lý hot-plug và triển khai trên thiết bị đích.
