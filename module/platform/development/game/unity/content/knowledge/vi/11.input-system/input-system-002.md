# Cấu hình hệ thống nhập liệu phù hợp với dự án và phiên bản

> **Chương:** Nhập liệu  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Input Manager cũ (Legacy Input)** và gói **Input System** mới, hiểu chế độ cấu hình `Active Input Handling` và những điểm phụ thuộc phiên bản Unity.
2. Chọn hướng nhập liệu dựa trên yêu cầu thực tế: dự án cũ hay mới, số nền tảng, số thiết bị, UI, đổi phím, nhiều người chơi và vòng đời bảo trì.
3. Tạo **Input Actions asset**, phân nhóm **Action Maps**, khai báo **Actions**, **Bindings**, **Control Schemes**, tương tác và processor phù hợp.
4. Cấu hình `PlayerInput` hoặc `InputActionReference` để component C# nhận hành động mà không phụ thuộc trực tiếp vào tên phím hay thiết bị.
5. Tích hợp **EventSystem** và **Input System UI Input Module** cho UI, đồng thời tránh để hai hệ nhập liệu cùng xử lý một tương tác không có chủ đích.
6. Kiểm tra việc đọc input trong `Update`/`FixedUpdate`, xử lý pause, đổi thiết bị, sự kiện enable/disable và lỗi thường gặp trên bản build thiết bị đích.

## 1. Vì sao chọn hệ nhập liệu là một quyết định kiến trúc?

Một trò chơi Unity có thể được chơi bằng **bàn phím, chuột, gamepad, màn hình cảm ứng** hoặc nhiều bộ điều khiển. Khi viết `if (Input.GetKeyDown(KeyCode.E))`, script đang mô tả **thiết bị và phím cụ thể**; nếu về sau muốn hỗ trợ gamepad, đổi phím hoặc chơi nhiều người trên một máy, logic gameplay có thể phải sửa ở nhiều nơi.

Hệ nhập liệu hiện đại khuyến khích chuyển từ câu hỏi **“phím nào được nhấn?”** sang **“người chơi muốn thực hiện hành động gì?”**. Ví dụ hành động `Interact` có thể gắn với `E` trên bàn phím, nút phía nam trên gamepad và một nút cảm ứng. Component tương tác chỉ cần nhận ý định `Interact`, không nhất thiết biết thiết bị nào đã phát ra nó.

```mermaid
flowchart LR
    KB[Bàn phím: E] --> B[Binding]
    GP[Gamepad: buttonSouth] --> B
    TC[Nút cảm ứng] --> B
    B --> A[Input Action: Interact]
    A --> C[Component điều phối input]
    C --> G[Logic tương tác / gameplay]
```

**Không phải dự án nào cũng cần cấu hình giống nhau.** Một nguyên mẫu PC nhỏ dùng API cũ có thể hoàn thành mục tiêu nhanh; một trò chơi cần hỗ trợ gamepad, remapping và nhiều thiết bị sẽ có lợi khi tổ chức theo Input Actions. Với dự án đang vận hành, quyết định di chuyển hệ nhập liệu phải cân nhắc các plugin, script, UI hiện có và khả năng kiểm thử trước khi thay đổi.

## 2. Hai hệ nhập liệu chính trong Unity

Unity có hai hướng phổ biến để làm việc với đầu vào người dùng:

| Tiêu chí | **Input Manager (Legacy)** | **Input System package** |
| --- | --- | --- |
| API thường gặp | `UnityEngine.Input.GetKey`, `GetAxis`, `GetButtonDown`, `Input.mousePosition`. | `UnityEngine.InputSystem`, `InputAction`, `PlayerInput`, `InputActionAsset`. |
| Tổ chức | Các trục/nút định danh trong Input Manager và những lời gọi API từ script. | Action Maps, Actions và nhiều Bindings theo thiết bị. |
| Hỗ trợ nhiều thiết bị | Có khả năng dùng thiết bị quen thuộc nhưng việc mở rộng/hợp nhất binding thường phải xử lý thủ công hơn. | Hỗ trợ rõ Action, Control Schemes, pairing thiết bị, tương tác và processors. |
| Đổi phím trong ứng dụng | Thường cần cơ chế tự xây dựng, tùy cách dự án truy cập thiết bị. | Có API hỗ trợ interactive rebinding và lưu binding overrides. |
| Nhiều người chơi cục bộ | Cần tự tổ chức điều khiển nhiều người hoặc phụ thuộc giải pháp khác. | `PlayerInput`/`PlayerInputManager` hỗ trợ ghép thiết bị và người chơi. |
| Tích hợp UI | Thường dùng `StandaloneInputModule` trong EventSystem kiểu cũ. | `InputSystemUIInputModule` dùng Input Actions cho UI. |
| Phù hợp | Bảo trì dự án legacy, công cụ rất nhỏ, trường hợp cần giữ tính tương thích cụ thể. | Dự án mới hoặc dự án nhiều thiết bị, có yêu cầu mở rộng và remapping. |

Input System là **gói** có vòng đời phát hành riêng với phiên bản Unity Editor, thường được nhận diện bằng package ID `com.unity.inputsystem`. Vì thế câu nói “Unity phiên bản X chắc chắn có API Y” không đủ an toàn nếu chưa kiểm tra gói thực sự được cài và các API mà mã đang dùng. Đường dẫn menu, tên lựa chọn và phiên bản gói có thể khác nhau giữa các đời Editor.

**Nguyên tắc chọn phiên bản:** xác định chính xác **phiên bản Unity Editor**, **phiên bản Input System package**, **nền tảng build** và các package/phụ thuộc của dự án. Khi tích hợp thư viện bên ngoài, đọc tài liệu tương ứng với phiên bản đang cài; tránh sao chép đoạn code từ ví dụ của một phiên bản khác rồi giả định mọi tên API hoặc menu đều giống nhau.

## 3. Chọn chế độ Active Input Handling

Trong Unity Editor, một đường dẫn cấu hình thường gặp là **Edit > Project Settings > Player > Other Settings > Active Input Handling**. Vị trí và cách hiển thị có thể thay đổi theo phiên bản Editor, cấu hình build target hoặc việc gói Input System đã được cài hay chưa.

Những lựa chọn phổ biến:

| Lựa chọn | Ý nghĩa | Tình huống nên cân nhắc |
| --- | --- | --- |
| **Input Manager (Old)** | Chỉ bật hệ input cũ. | Dự án legacy chưa chuyển đổi và đang phụ thuộc `UnityEngine.Input`. |
| **Input System Package (New)** | Bật hệ Input System mới. | Dự án mới hoặc đã chuyển toàn bộ gameplay/UI sang Input Actions. |
| **Both** | Cho phép cả hai backend cùng khả dụng. | Giai đoạn chuyển đổi có kiểm soát hoặc plugin vẫn cần Input Manager cũ. |

Một số phiên bản Editor yêu cầu **khởi động lại Unity** sau khi thay đổi chế độ. Chế độ `Both` không tự chuyển các script legacy thành Input Actions và cũng không tự tránh **xử lý đầu vào hai lần**: nếu một gameplay action được đọc bởi cả script cũ và script mới, một lần nhấn có thể gây hai lệnh.

### Quy trình cấu hình an toàn

1. **Khảo sát dự án:** mã đã dùng `Input.GetAxis`, `GetKeyDown`, `InputAction`, `PlayerInput` hay cả hai? UI dùng loại Input Module nào? Những plugin nào xử lý input riêng?
2. **Chọn mục tiêu:** dự án mới có thể dùng **New** ngay; dự án cũ nên lập kế hoạch chuyển dần, có thể giữ **Both** tạm thời nếu yêu cầu tương thích.
3. **Cài/kiểm tra package:** mở **Window > Package Manager**, chọn nguồn package phù hợp (thường là **Unity Registry**) và cài hoặc xác nhận gói **Input System** theo phiên bản được hỗ trợ.
4. **Cấu hình Player Settings:** chọn `Active Input Handling` phù hợp, đồng ý restart Editor nếu được yêu cầu; sau đó xác nhận script và package biên dịch bình thường.
5. **Chuyển gameplay và UI:** thiết lập Action asset, event modules và mapping mới; tránh để một chức năng đồng thời do hai bộ xử lý không có chủ đích điều khiển.
6. **Kiểm tra lại bản build:** Editor có thể hoạt động nhưng build target hoặc plugin chuyên biệt có hành vi khác; cần kiểm tra trên nền tảng dự kiến phát hành.

**Lưu ý:** không chọn một cấu hình chỉ vì một video hướng dẫn dùng nó. Một dự án vốn có hàng chục script phụ thuộc Input Manager cũ có thể hỏng sau khi chuyển thẳng sang `New`, dù Input Actions mới đã được tạo. Cần kiểm kê và thay đổi theo phạm vi rõ ràng.

## 4. Đặt tiêu chí lựa chọn theo loại dự án

| Bối cảnh dự án | Hướng phù hợp để bắt đầu | Kiểm tra trước khi chốt |
| --- | --- | --- |
| Prototype PC chỉ dùng một bộ phím, thời gian rất ngắn | Legacy hoặc New đều có thể đủ; nếu muốn mở rộng, New thường có lợi. | Template và code mẫu của dự án đã dựa trên hệ nào? |
| Trò chơi mới cho PC + gamepad | Ưu tiên Input System và các Action Maps/Control Schemes rõ ràng. | Gamepad, focus, hot-plug, UI navigation, biểu tượng nút bấm. |
| Trò chơi mobile hoặc hybrid PC–mobile | Input System cùng binding/điều khiển cảm ứng phù hợp. | Touch UI, kích thước màn hình, cảm ứng đa điểm, keyboard ảo. |
| Local multiplayer nhiều tay cầm | Input System với `PlayerInput`/`PlayerInputManager` và pairing thiết bị. | Join/leave, mất thiết bị, map UI cho từng người, camera. |
| Dự án Unity cũ đã phát hành | Bảo trì hệ ổn định hoặc chuyển từng phần có test. | Plugin bên thứ ba, script dùng `UnityEngine.Input`, thiết lập UI. |
| Công cụ/ứng dụng tương tác kiosk | Chọn theo phần cứng đích và cách hệ UI xử lý input. | Cảm ứng, chuột, focus, trình điều khiển thiết bị đặc thù. |

Không có lựa chọn nào tự động giải quyết mọi yêu cầu. Cần ghi lại một **quyết định kiến trúc ngắn** trong nhóm: dùng hệ nào, tại sao, phần nào còn legacy, ai sở hữu Action asset và những thiết bị/nền tảng nào phải được kiểm thử.

## 5. Tạo Input Actions asset cho hệ Input System mới

Ví dụ bài học dùng một trò chơi 2D góc nhìn từ trên xuống. Người chơi cần **di chuyển** và **tương tác**; UI có menu cần điều hướng bằng bàn phím và gamepad.

### Bước 1 — Tạo asset

Trong **Project**, tạo **Input Actions asset** bằng menu Create tương ứng của phiên bản Editor (thường là **Create > Input Actions**). Đặt tên `GameControls.inputactions`. Mở asset bằng Input Actions Editor.

### Bước 2 — Tạo Action Maps

Tạo ít nhất hai Action Maps:

- **`Gameplay`**: di chuyển, tương tác, tạm dừng và các hành động chỉ có khi đang chơi.
- **`UI`**: điều hướng menu, xác nhận, hủy và thao tác con trỏ.

Tách map giúp trò chơi **bật/tắt nhóm hành động theo ngữ cảnh**. Khi mở pause menu, có thể ngừng di chuyển nhân vật nhưng vẫn giữ UI nhận Submit/Cancel. Map không tự đổi khi game pause; một bộ điều phối phải quyết định lúc nào bật map nào.

### Bước 3 — Tạo Actions và Bindings

| Action | Action Type / Control Type | Binding bàn phím–chuột | Binding gamepad |
| --- | --- | --- | --- |
| `Gameplay/Move` | **Value / Vector2** | Composite **2D Vector**: W/A/S/D; có thể thêm phím mũi tên. | `<Gamepad>/leftStick`; tùy yêu cầu thêm D-pad. |
| `Gameplay/Interact` | **Button / Button** | `<Keyboard>/e` | `<Gamepad>/buttonSouth` |
| `Gameplay/Pause` | **Button / Button** | `<Keyboard>/escape` | `<Gamepad>/start` |
| `UI/Navigate` | **Value / Vector2** | Phím mũi tên hoặc WASD tùy thiết kế. | D-pad/leftStick. |
| `UI/Submit` | **Button / Button** | Enter/Space theo quy ước UI. | Nút xác nhận theo sơ đồ điều khiển. |
| `UI/Cancel` | **Button / Button** | Escape. | Nút hủy theo sơ đồ điều khiển. |

Trong 2D Vector composite, từng hướng `Up`, `Down`, `Left`, `Right` nhận một binding bàn phím. Hãy chọn chế độ composite/processor phù hợp để giá trị đi chéo được xử lý đúng: không phải cứ nhấn W+D là muốn nhân vật chạy nhanh hơn theo đường chéo. Với gamepad analog, giá trị thường thay đổi liên tục theo độ nghiêng cần; có thể xử lý deadzone để hạn chế trôi cần.

**Ba cấp độ cần phân biệt:**

1. **Action Map** trả lời “đang ở ngữ cảnh nào?” — `Gameplay`, `UI`, `Vehicle`, `Dialogue`.
2. **Action** trả lời “người chơi muốn làm gì?” — `Move`, `Interact`, `Pause`.
3. **Binding** trả lời “thiết bị/control nào phát ra ý định đó?” — W/A/S/D, gamepad stick, touch button.

### Bước 4 — Control Schemes

Tạo Control Schemes hợp lý như **KeyboardMouse** và **Gamepad**. Scheme biểu thị nhóm thiết bị mong đợi và hỗ trợ lọc/pairing binding theo thiết bị, đặc biệt hữu ích khi dùng `PlayerInput`. Lưu ý có thể có **binding group** tương ứng với scheme và các yêu cầu thiết bị bắt buộc/tùy chọn; cấu hình phải khớp những binding thực sự khai báo.

Ví dụ `KeyboardMouse` có Keyboard bắt buộc và Mouse tùy nhu cầu; `Gamepad` có Gamepad. Nếu gameplay chỉ điều khiển bằng WASD và không cần chuột, đừng yêu cầu một thiết bị Mouse bắt buộc không cần thiết khiến nhóm thiết bị hợp lệ không được chọn như dự định.

### Bước 5 — Lưu và kiểm tra asset

Lưu thay đổi trong Input Actions Editor. Chọn Action asset trong Project và kiểm tra Action Maps, bindings, control schemes đã được lưu. Tùy phiên bản/giao diện, có thể bật **Generate C# Class** để sinh lớp wrapper; đây là cách truy cập bằng code có kiểu hơn nhưng **không bắt buộc**. Các ví dụ phía dưới sử dụng `InputActionReference` hoặc `PlayerInput` để tránh lệ thuộc vào tên lớp wrapper được sinh ra.

## 6. Cách nhận input thứ nhất: InputActionReference, phù hợp một nhân vật độc lập

Khi muốn minh họa rõ Action ở component C#, có thể gán `InputActionReference` cho những action cụ thể. Mẫu dưới đây dùng **Input System package**, không sử dụng `PlayerInput` để quản lý Action Map. Khi script enabled, chính script chịu trách nhiệm enable/disable hai action mà nó sở hữu.

**`TopDownInputMover.cs`**:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class TopDownInputMover : MonoBehaviour
{
    [SerializeField] private InputActionReference moveAction;
    [SerializeField] private InputActionReference interactAction;
    [SerializeField, Min(0f)] private float moveSpeed = 4f;

    private Rigidbody2D body;
    private Vector2 movement;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();

        if (moveAction == null || moveAction.action == null
            || interactAction == null || interactAction.action == null)
        {
            Debug.LogError("Chưa gán Move và Interact InputActionReference.", this);
            enabled = false;
        }
    }

    private void OnEnable()
    {
        moveAction.action.Enable();
        interactAction.action.performed += HandleInteract;
        interactAction.action.Enable();
    }

    private void Update()
    {
        // Đọc trong vòng cập nhật thông thường; lưu lại để xử lý vật lý.
        movement = Vector2.ClampMagnitude(
            moveAction.action.ReadValue<Vector2>(), 1f);
    }

    private void FixedUpdate()
    {
        // Ví dụ di chuyển kinematic top-down, không phải hệ nhảy 2D.
        Vector2 destination = body.position
            + movement * (moveSpeed * Time.fixedDeltaTime);
        body.MovePosition(destination);
    }

    private void HandleInteract(InputAction.CallbackContext context)
    {
        Debug.Log("Người chơi yêu cầu Interact.", this);
        // Có thể phát sự kiện hoặc gọi component tương tác ở đây.
    }

    private void OnDisable()
    {
        if (interactAction != null && interactAction.action != null)
        {
            interactAction.action.performed -= HandleInteract;
            interactAction.action.Disable();
        }

        if (moveAction != null && moveAction.action != null)
            moveAction.action.Disable();

        movement = Vector2.zero;
    }
}
```

### Thiết lập để chạy mẫu

1. Tạo `Player` trong scene, gắn `SpriteRenderer` hoặc đối tượng có hình ảnh, `Collider2D` phù hợp và `Rigidbody2D`.
2. Đặt `Rigidbody2D` thành **Kinematic** cho bản thử di chuyển top-down này; để tránh trọng lực kéo nhân vật xuống, kinematic là lựa chọn đơn giản. Sản phẩm cần va chạm và phản ứng vật lý khác có thể cần cách di chuyển khác.
3. Gắn `TopDownInputMover` lên Player. Kéo đúng Action `Gameplay/Move` và `Gameplay/Interact` từ asset vào hai trường `InputActionReference` trong Inspector (cách chọn action có thể thay đổi theo giao diện Editor).
4. Nhấn Play, thử W/A/S/D và gamepad left stick. Di chuyển phải mượt ở tốc độ tương đối ổn định; thử E và gamepad buttonSouth để xem Console có log `Interact`.
5. Tắt/bật component bằng hộp kiểm enabled để quan sát quá trình ngừng nhận input; `OnDisable` hủy đăng ký callback và làm rỗng vector di chuyển.

**Điều kiện mẫu:** không có script khác cùng điều khiển `Rigidbody2D` của Player. Việc `MovePosition` trên body kinematic phục vụ nguyên mẫu top-down. Nếu muốn nhân vật nhảy, chịu trọng lực hoặc có va chạm vật lý phức tạp, cần thiết kế mô hình `Rigidbody2D` và cập nhật vật lý riêng; không dùng mã này như một controller đi cảnh hoàn chỉnh.

**Quan trọng về quyền sở hữu Action:** ví dụ này giả định **hai action chỉ do component này quản lý**. `Enable()`/`Disable()` trực tiếp có thể ảnh hưởng tới hệ thống khác nếu nhiều component cùng dùng chính các `InputAction` trong một asset/map đang được bật chung. Khi dùng `PlayerInput` hay một input service trung tâm, hãy để **một nơi thống nhất quản lý việc bật/tắt map**, thay vì vừa bật bằng `PlayerInput` vừa dùng code trên cùng action asset không có chủ đích.

## 7. Cách nhận input thứ hai: PlayerInput cho thiết bị và người chơi

`PlayerInput` là component thuộc gói Input System, kết nối **Input Actions**, Control Scheme và thiết bị với **một người chơi**. Một số cách thông báo callback của nó gồm **Send Messages**, **Broadcast Messages**, **Invoke Unity Events** và **Invoke C# Events**; các tùy chọn cụ thể và giao diện cấu hình phụ thuộc phiên bản package. Chọn **một mô hình xử lý nhất quán** cho dự án.

Các bước cấu hình cơ bản:

1. Gắn `PlayerInput` lên root prefab Player.
2. Gán `GameControls.inputactions` vào trường **Actions**.
3. Đặt **Default Action Map = Gameplay** (tên phải khớp asset).
4. Chọn **Behavior = Invoke C# Events** nếu muốn dùng event `onActionTriggered` như ví dụ dưới; không chọn `Send Messages` rồi kỳ vọng `onActionTriggered` tự hoạt động theo cấu hình khác.
5. Kiểm tra Control Schemes và thiết bị đi kèm. Với chơi một người, có thể tự chuyển scheme theo thiết bị khi cấu hình cho phép; với nhiều người, thiết bị phải được ghép đúng từng PlayerInput.

Ví dụ **`PlayerInputSignals.cs`**, chỉ chuyển Action thành trạng thái và sự kiện gameplay; component di chuyển khác có thể đọc `Move`:

```csharp
using System;
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInput))]
public sealed class PlayerInputSignals : MonoBehaviour
{
    private PlayerInput playerInput;

    public Vector2 Move { get; private set; }
    public event Action InteractRequested;

    private void Awake()
    {
        playerInput = GetComponent<PlayerInput>();
    }

    private void OnEnable()
    {
        playerInput.onActionTriggered += OnActionTriggered;
    }

    private void OnDisable()
    {
        playerInput.onActionTriggered -= OnActionTriggered;
        Move = Vector2.zero;
    }

    private void OnActionTriggered(InputAction.CallbackContext context)
    {
        // Action names trong ví dụ phải duy nhất trong phạm vi đang xử lý.
        if (context.action.name == "Move"
            && (context.performed || context.canceled))
        {
            Move = context.ReadValue<Vector2>();
        }

        if (context.action.name == "Interact" && context.performed)
        {
            InteractRequested?.Invoke();
        }
    }
}
```

Với cách này, `PlayerInput` chịu trách nhiệm quản lý Action Maps và thiết bị; `PlayerInputSignals` chỉ chuyển callback thành `Move` hoặc `InteractRequested`. Các script điều khiển chuyển động, animation hoặc hệ tương tác có thể phụ thuộc vào **component tín hiệu** thay vì trực tiếp biết binding bàn phím.

**Không gắn đồng thời `TopDownInputMover` ở mục 6 để nó enable/disable cùng hai action khi đang dùng mô hình PlayerInput này.** Nếu cần di chuyển, hãy viết component chuyển động đọc `PlayerInputSignals.Move` và áp dụng vận tốc trong `FixedUpdate`, hoặc thay toàn bộ điều khiển theo một cách duy nhất. Đây là hai **phương án độc lập**, không phải hai script bắt buộc phải chạy cùng nhau.

### Khi dùng nhiều người chơi cục bộ

Với local multiplayer, `PlayerInputManager` có thể tạo Player prefab mới khi người chơi tham gia theo chính sách join đã cấu hình. `PlayerInput` quản lý cặp thiết bị tương ứng và có thể sử dụng bản action riêng cho từng người chơi. Vì thế nếu muốn xử lý đúng người chơi thứ hai, **không nên đọc trực tiếp một `InputActionReference.action` toàn cục rồi coi nó tương đương action trong từng `PlayerInput`**. Hãy sử dụng action hoặc callback đúng với **instance PlayerInput** của người chơi đó.

Kiểm tra kịch bản hai tay cầm, ngắt rồi gắn lại một tay cầm, và bàn phím–chuột kết hợp gamepad. Một gamepad không tự động phải điều khiển cả hai Player; pairing và control scheme phải được thiết kế theo kiểu trò chơi.

## 8. Tích hợp UI: EventSystem và Input System UI Input Module

Đầu vào gameplay và UI có thể sử dụng cùng thiết bị nhưng cần **đường xử lý rõ ràng**. Ví dụ khi đang mở Pause Menu, phím Escape có thể đóng menu thay vì đồng thời làm nhân vật tương tác; gamepad D-pad điều hướng nút, không di chuyển Player bên dưới.

Khi dùng Input System mới với UI Canvas/EventSystem:

1. Tạo **Canvas**, các Button/Slider cần thiết và **một EventSystem chủ đạo** theo kiến trúc giao diện.
2. Trên EventSystem, sử dụng **`InputSystemUIInputModule`** (từ gói Input System) thay cho `StandaloneInputModule` nếu UI cần nhận input từ hệ mới. Tránh để nhiều input module cùng xử lý một EventSystem mà không có lý do rõ ràng.
3. Gán **Actions Asset** và các tham chiếu action UI cần thiết cho module. Tùy phiên bản và cách tạo component, có thể có bộ UI Actions mặc định; hãy kiểm tra thay vì mặc định giả định các binding sẽ tự khớp asset `GameControls` của bạn.
4. Cấu hình các action UI phù hợp: `Point`, `Left Click`, `Right Click`, `Middle Click`, `Scroll Wheel`, `Move/Navigate`, `Submit`, `Cancel` theo các trường mà module đang yêu cầu. Tên action trong asset **không tự đồng nghĩa** với module đã được gán đúng reference.
5. Khi dùng `PlayerInput`, có thể gán **UI Input Module** phù hợp trong cấu hình PlayerInput và quyết định UI dùng chung hay UI theo người chơi. Kiểm tra sự ghép cặp thiết bị nếu có nhiều PlayerInput.

| Tình huống | Cấu hình mong muốn |
| --- | --- |
| Điều hướng menu bằng gamepad | `UI/Navigate`, `UI/Submit`, `UI/Cancel` được gán đúng vào UI module; EventSystem có phần tử đang được chọn phù hợp. |
| Click chuột | `Point` đọc vị trí con trỏ và `Left Click` đọc nút nhấn; EventSystem/UI raycaster có cấu hình phù hợp. |
| Màn hình cảm ứng | UI module nhận điều khiển từ thiết bị touch hoặc hành động tương đương; phần tử có kích thước và vùng nhấn phù hợp. |
| Mở Pause Menu | Gameplay ngừng nhận một số action, UI vẫn nhận điều hướng/chọn nút; quy tắc đóng menu được định nghĩa rõ. |

**Cần tránh hai nguồn điều khiển gameplay độc lập:** một nút UI gọi `Jump()` và đồng thời có action `Jump` từ bàn phím có thể là chủ đích. Nhưng nếu một lần chạm UI còn bị hệ gameplay hiểu nhầm là click tương tác dưới màn hình, phải kiểm soát focus, map đang bật và cách UI chặn tương tác. Không nên coi chỉ việc tạo EventSystem là đã giải quyết toàn bộ xung đột đầu vào.

## 9. Action Maps và chuyển ngữ cảnh gameplay–pause–dialogue

Việc chia Action Maps sẽ có giá trị khi có **một bộ điều phối nắm quyền quyết định trạng thái input**. Ví dụ một trò chơi có ba trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Gameplay
    Gameplay --> Paused: yêu cầu Pause
    Paused --> Gameplay: Resume
    Gameplay --> Dialogue: bắt đầu hội thoại
    Dialogue --> Gameplay: kết thúc hội thoại
```

Đề xuất phân vai:

| Trạng thái | Map/hành động cần hoạt động | Điều cần tắt hoặc chuyển hướng |
| --- | --- | --- |
| `Gameplay` | `Move`, `Interact`, `Pause` và UI tối thiểu nếu HUD cần. | Không để menu ẩn bắt Submit/Cancel không cần thiết. |
| `Paused` | `UI/Navigate`, `UI/Submit`, `UI/Cancel` và hành động Resume. | Ngừng điều khiển di chuyển/đánh của nhân vật. |
| `Dialogue` | `UI/Submit`, `UI/Cancel` hoặc map hội thoại riêng. | Ngừng input gameplay gây di chuyển ngoài ý muốn. |

Khi dùng `PlayerInput`, có thể yêu cầu `playerInput.SwitchCurrentActionMap("Gameplay")` hoặc `playerInput.SwitchCurrentActionMap("UI")`, miễn là map tồn tại đúng tên trong Actions asset. Tuy nhiên, việc chuyển hoàn toàn sang `UI` có thể tắt cả action `Pause` nếu action đó chỉ tồn tại trong map `Gameplay`. Muốn dùng Escape đóng menu, hãy cấu hình `UI/Cancel` và/hoặc hành động chung tương ứng; đừng trông đợi `Gameplay/Pause` vẫn tự chạy.

Nếu `InputSystemUIInputModule` sử dụng các action trong cùng asset mà một component khác tắt map, cần kiểm soát quyền sở hữu việc enable/disable. Với UI dùng chung, có thể có một action asset hoặc map UI do lớp UI điều phối; với per-player UI, cần kết nối đúng `PlayerInput` cho từng người. **Thiết kế ngữ cảnh và ownership quan trọng hơn việc gọi `Enable()` ở nhiều script.**

### Pause có nghĩa gì với thời gian?

Nhiều trò chơi đặt `Time.timeScale = 0` để tạm dừng mô phỏng gameplay. Trong cấu hình input cập nhật theo dynamic frame, UI vẫn có thể nhận input để Resume; nhưng phần vật lý dùng `FixedUpdate` thường không tiến khi time scale bằng 0. Hãy kiểm tra cách gói Input System đang xử lý update mode, event và UI của phiên bản dự án. Đừng đặt toàn bộ logic unpause trong callback chỉ hoạt động khi hệ gameplay đã tắt hoặc một vòng cập nhật không còn chạy.

## 10. Thời điểm xử lý input: Update, FixedUpdate và update mode

Input và chuyển động vật lý là hai lĩnh vực có nhịp cập nhật khác nhau:

- `Update()` chạy theo frame render; thường phù hợp để nhận trạng thái điều khiển và phản hồi UI.
- `FixedUpdate()` chạy theo nhịp mô phỏng vật lý; thường phù hợp để gọi API chuyển động trên `Rigidbody`/`Rigidbody2D` khi gameplay dựa vào physics.
- Các **Input System event/callback** được xử lý theo **Update Mode** của Input System package, không nhất thiết trùng chính xác với thời điểm `MonoBehaviour.Update()` hay `FixedUpdate()`.

Trong **Project Settings > Input System Package**, tên và vị trí cụ thể tùy phiên bản, có tùy chọn điều khiển cách Input System cập nhật như **Process Events In Dynamic Update**, **Process Events In Fixed Update** hoặc **Manual**. Nếu dùng Manual, dự án phải chủ động cập nhật Input System đúng quy trình; nếu chưa có lý do chuyên biệt, không nên chọn chế độ này chỉ để thử rồi quên xử lý event.

Một mẫu thường dùng cho controller vật lý:

```mermaid
sequenceDiagram
    participant I as Input System
    participant U as Update / callback
    participant F as FixedUpdate
    participant R as Rigidbody2D
    I->>U: Move: Vector2
    U->>U: Lưu movement đã chuẩn hóa
    F->>R: MovePosition theo fixedDeltaTime
    R-->>F: Cập nhật vật lý
```

**Không dùng `Time.deltaTime` tùy tiện trong callback Button để tính lực nhảy** và không giả định mỗi input event tương đương một physics tick. Với Button `Interact`, chọn pha `.performed` theo Interaction đã cấu hình; với Value `Move`, đọc `ReadValue<Vector2>()` hoặc phản ứng `performed`/`canceled` và reset vector khi thả điều khiển. Luồng sự kiện phải rõ ràng khi action bị disable, người chơi đổi thiết bị hoặc đối tượng bị hủy.

## 11. Ví dụ nếu dự án vẫn dùng Input Manager cũ

Không phải cứ cài Input System mới là các dự án trước đó phải bỏ mã cũ ngay. Đoạn dưới dùng **Input Manager (Old)** để di chuyển một GameObject trong prototype bằng Transform. Nó **không** phải mã cho New-only.

**`LegacyMoveExample.cs`**:

```csharp
using UnityEngine;

public sealed class LegacyMoveExample : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 3f;

    private void Update()
    {
        float x = Input.GetAxisRaw("Horizontal");
        float y = Input.GetAxisRaw("Vertical");
        Vector3 direction = new Vector3(x, y, 0f).normalized;

        transform.position += direction * (speed * Time.deltaTime);

        if (Input.GetKeyDown(KeyCode.E))
            Debug.Log("Legacy Interact", this);
    }
}
```

Đoạn mã dựa vào các trục `Horizontal`/`Vertical` được cấu hình trong **Project Settings > Input Manager**. Những tên trục này thường có trong nhiều template cũ, nhưng không nên giả định mọi dự án đã chỉnh sửa vẫn còn chúng. `Input.GetKeyDown` đọc một phím trực tiếp, chưa có cơ chế action/binding trừu tượng như Input System mới.

Nếu đổi `Active Input Handling` sang **New-only** mà chưa chuyển mã này, API `UnityEngine.Input` có thể báo lỗi hoặc không hoạt động theo cơ chế cũ. Trong giai đoạn `Both`, đừng gắn `LegacyMoveExample` và `TopDownInputMover` lên cùng GameObject rồi để cả hai điều khiển một Transform/Rigidbody; hành vi sẽ phụ thuộc xung đột giữa hai script.

## 12. Thiết bị cảm ứng, gamepad và đổi binding

### Gamepad và Control Scheme

Gamepad thường cần xử lý **left stick, D-pad, trigger và các button**; một số control là analog, một số là digital. `Move` nên là **Value/Vector2**, còn `Interact` thường là **Button**. Tùy lối chơi, cần kiểm tra deadzone để hạn chế trôi analog, hành vi khi tay cầm bị ngắt và cách hiển thị biểu tượng nút bấm trên UI.

### Touch trên thiết bị di động

Màn hình cảm ứng không tự biến toàn bộ gameplay bàn phím thành thao tác touch hữu dụng. Có hai hướng phổ biến:

- **Touch UI controls:** đặt các nút hoặc joystick ảo trên Canvas, dùng các component như `OnScreenButton`/`OnScreenStick` của Input System khi phù hợp, gắn chúng tới control path và hành động mong muốn.
- **Touch gestures:** xử lý chạm, kéo, giữ, vuốt bằng Input System hoặc API touch chuyên biệt; có thể cần cơ chế Enhanced Touch nếu ứng dụng dùng kiểu truy cập đó. Không mặc định rằng `EnhancedTouchSupport` bắt buộc cho mọi dự án dùng Input Actions.

Với mobile, ngoài chuyện input hoạt động, cần đo kích thước vùng chạm, tỷ lệ màn hình, safe area, xoay thiết bị và việc UI che gameplay. Một mapping phím đúng kỹ thuật nhưng nút chạm quá nhỏ vẫn là trải nghiệm kém.

### Remapping và lưu tùy chọn điều khiển

Input System cung cấp cơ chế **interactive rebinding** và lưu **binding overrides** để người chơi đổi phím mà không sửa asset gốc của game. Một luồng điển hình:

1. Xác định Action và binding mà người chơi muốn thay, ví dụ `Gameplay/Interact` từ E sang F.
2. Bắt đầu thao tác rebinding với loại control và đường dẫn hợp lệ; loại trừ các phím/control không được phép nếu yêu cầu trải nghiệm đòi hỏi.
3. Tạm quản lý action hoặc UI để phím nhấn chọn binding mới không đồng thời kích hoạt gameplay.
4. Lưu các binding overrides thành dữ liệu tùy chọn người chơi, chẳng hạn JSON trả về từ API thích hợp của Input System đang dùng.
5. Nạp lại overrides khi khởi động và cung cấp thao tác **Reset to Defaults**.

Đây là mô tả quy trình, không phải lời hứa rằng mọi phiên bản package có cùng chữ ký method. Khi triển khai, phải kiểm tra API rebind và lưu trữ đúng phiên bản Input System đã cài, đồng thời kiểm thử xung đột binding, đổi thiết bị, layout bàn phím và việc người chơi mất phím cần thiết để mở menu.

## 13. Kiểm thử và chẩn đoán cấu hình nhập liệu

**Test input không dừng ở việc ấn W và thấy Player di chuyển.** Một cấu hình đúng cần hoạt động từ asset tới component và UI, qua nhiều môi trường:

| Lớp cần kiểm tra | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **Cài package và Player Settings** | Build dự án dùng `UnityEngine.InputSystem`. | Input System được cài đúng, mã biên dịch và Active Input Handling tương thích. |
| **Input Actions asset** | Gọi `Gameplay/Move` bằng W/A/S/D và gamepad. | Một Vector2 đúng hướng, không trôi khi không chạm điều khiển. |
| **Button action** | Nhấn rồi thả E hoặc gamepad buttonSouth. | `Interact` phát theo Interaction/phase đã cấu hình, không gọi lặp ngoài ý muốn. |
| **PlayerInput** | Chuyển thiết bị hoặc gắn tay cầm mới. | Người chơi nhận đúng scheme/thiết bị; với multiplayer không điều khiển nhầm nhân vật. |
| **Action Map** | Mở pause menu, sau đó Resume. | Gameplay không nhận input khi đã tắt; UI vẫn điều hướng và cho phép Resume. |
| **UI** | Click chuột, nhấn Submit/Cancel bằng gamepad, chạm trên mobile. | EventSystem và UI Input Module phản hồi đúng. |
| **Vòng đời** | Tắt/bật component, đổi scene, hủy prefab Player. | Không để event callback thừa, không giữ vector Move cũ hoặc lỗi tham chiếu. |
| **Build đích** | Chạy trên thiết bị thực hoặc môi trường kiểm thử phù hợp. | Không thiếu backend/binding, input có độ trễ và cảm giác đúng thiết kế. |

### Công cụ kiểm tra hữu ích

- **Input Debugger** (nếu được gói Input System/phiên bản Editor cung cấp) để xem các thiết bị nhận diện và trạng thái/control của chúng. Vị trí menu có thể khác nhau theo phiên bản.
- **Input Actions Editor** để xác định chính xác binding/control scheme nào đã lưu trong asset.
- **Console/Profiler** để theo dõi lỗi package, log callback, frame time và phần code đọc input.
- **Unity Test Framework** nếu cần kiểm thử tự động phần logic điều phối bằng fake input hoặc hỗ trợ mô phỏng input từ package Test Framework tương ứng; không phụ thuộc vào thao tác tay cho tất cả quy tắc.

Khi đo latency, đừng chỉ đếm số frame trong Editor. Tốc độ render, update mode, VSync, cách xử lý input event, UI và thiết bị đích đều có thể ảnh hưởng cảm giác điều khiển. Với sản phẩm cần độ nhạy cao, hãy xây dựng quy trình đo thực tế và xác định ngân sách frame phù hợp.

## 14. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / hướng xử lý |
| --- | --- | --- |
| `The type or namespace name 'InputSystem' could not be found` | Chưa cài package, assembly thiếu tham chiếu hoặc code đặt ở assembly không nhìn thấy Input System. | Xem Package Manager, cấu hình asmdef và phiên bản package. |
| Script cũ dùng `Input.GetAxis` báo lỗi khi Play | Đã chọn `Input System Package (New)` nhưng code cũ vẫn gọi API legacy. | Chuyển code hoặc chọn chế độ chuyển tiếp phù hợp có chủ đích. |
| Nhấn phím mà action không phát | Action/map chưa enable, binding sai, thiết bị không thuộc scheme hoặc đang dùng một map khác. | Kiểm tra Input Actions asset, active map và control scheme thực tế. |
| `ReadValue<Vector2>()` trả zero | Chưa gán đúng action `Value/Vector2`, action disabled hoặc binding không hợp lệ. | Kiểm tra Action Type, Control Type, composite và cách Enable. |
| Button Interact gọi hai lần | Có hai script hoặc cả legacy/new cùng xử lý, hoặc cấu hình Interaction gây callback ở nhiều phase. | Xem mọi nơi đăng ký callback; chọn `.performed` có chủ đích và loại bỏ điều khiển trùng. |
| Di chuyển giật hoặc quá nhanh theo đường chéo | Đọc input sai thời điểm, thêm vector chưa chuẩn hóa hoặc vừa sửa Transform vừa dùng Rigidbody. | Cache Vector2, giới hạn độ lớn, xử lý vật lý trong FixedUpdate và chỉ có một component sở hữu chuyển động. |
| UI click được bằng chuột nhưng không dùng gamepad | UI map hoặc InputSystemUIInputModule chưa nối đúng Navigate/Submit/Cancel. | Kiểm tra EventSystem, Input Module, action references, phần tử được chọn và scheme. |
| Mở pause menu rồi không thể Resume | Map Gameplay chứa Pause đã bị tắt nhưng UI không có Cancel/Resume hợp lệ. | Định nghĩa action cho trạng thái Paused, kiểm tra switch map và UI. |
| Mất input sau khi GameObject được bật lại | Component không enable action, không đăng ký lại callback hoặc PlayerInput bị tắt. | Xem `OnEnable`/`OnDisable`, quyền sở hữu action và trạng thái hiện tại. |
| Multiplayer điều khiển nhầm hai Player | Các script đọc chung một action asset thay vì instance `PlayerInput` riêng của mỗi người. | Truy cập qua đúng PlayerInput và pairing; kiểm tra `PlayerInputManager`. |
| Bản build mobile thiếu nút di chuyển | Chỉ có WASD/gamepad binding mà chưa có touch UI hoặc gesture. | Thiết kế và kiểm thử touch controls cùng Canvas trên thiết bị. |
| Input khi đang gõ vào ô nhập liệu vẫn kích hoạt gameplay | Gameplay map vẫn bật và cùng nhận phím, không kiểm soát focus/UI. | Tách map, quản lý trạng thái menu và vô hiệu hóa hành động gameplay không phù hợp. |

Nếu gặp sự cố, kiểm tra theo thứ tự: **Editor và package → Active Input Handling → Actions asset → map/action enabled → binding/scheme/device → script callback và vòng đời → UI module/physics → bản build**. Cách tiếp cận này giúp tách lỗi cấu hình khỏi lỗi gameplay thay vì sửa ngẫu nhiên các phím trong code.

## 15. Bài thực hành: chọn và cấu hình input cho một trò chơi 2D

**Tình huống:** nhóm đang xây dựng game 2D góc nhìn từ trên xuống trên PC, dự kiến hỗ trợ gamepad và có màn hình pause. Người chơi cần di chuyển bằng W/A/S/D hoặc left stick, tương tác bằng E hoặc nút gamepad, điều hướng menu và chọn Resume. Yêu cầu quan trọng là **không phải sửa logic di chuyển khi bổ sung gamepad**.

### Đề bài

1. Xác định phiên bản Unity Editor và Input System package mà dự án dùng. Ghi lại lựa chọn `Active Input Handling`, lý do chọn và kế hoạch xử lý nếu còn script legacy. **Không mặc định chọn Both** nếu không có nhu cầu chuyển đổi.
2. Tạo `GameControls.inputactions` với Action Map `Gameplay`, các Action `Move` (`Value/Vector2`), `Interact` (`Button`) và `Pause` (`Button`). Tạo Action Map `UI` với điều hướng/xác nhận/hủy phù hợp UI module.
3. Tạo binding W/A/S/D dạng 2D Vector composite, gamepad leftStick cho `Move`; E và gamepad buttonSouth cho `Interact`; Escape và gamepad start cho `Pause`.
4. Tạo Player có `SpriteRenderer`, `Collider2D`, `Rigidbody2D` Kinematic và gắn **một** trong hai phương án: `TopDownInputMover` dùng ActionReference **hoặc** `PlayerInput` + `PlayerInputSignals` kèm script di chuyển đọc `Move`. Không gắn cả hai bộ điều khiển cùng một Rigidbody2D.
5. Cấu hình EventSystem và `InputSystemUIInputModule` cho Canvas có nút Resume và Quit/Back. Thử thao tác bằng chuột, bàn phím và gamepad. Đảm bảo các action UI được gán thật, không chỉ có trong asset.
6. Thiết kế quy tắc Pause: trong khi Paused, không được điều khiển Player, nhưng có thể dùng UI để Resume. Kiểm tra trạng thái khi mở–đóng menu nhiều lần và khi timeScale được đặt 0 nếu dự án dùng cách pause đó.
7. Tắt/bật Player và chuyển scene thử. Quan sát sự kiện có bị đăng ký trùng không, `Move` có được xóa khi tắt không, và UI có mất điều khiển không.
8. Nếu có thiết bị đích, tạo build và kiểm tra bàn phím/gamepad hoặc touch theo nền tảng. Ghi lại ít nhất ba trường hợp lỗi và cách tái hiện; không coi Play Mode trong Editor là đủ để kết luận bản build đúng.

### Tiêu chí hoàn thành

| Bài kiểm tra | Kết quả cần quan sát | Điều chứng minh |
| --- | --- | --- |
| Nhấn W hoặc leftStick lên | `Move` có Y dương, Player di chuyển lên theo thiết kế 2D. | Một action nhận nhiều binding khác nhau. |
| Nhấn A+D đồng thời | Composite cho giá trị phù hợp cấu hình, thường triệt tiêu theo trục X. | Biết cách đọc và chuẩn hóa Vector2. |
| Nhấn E hoặc gamepad buttonSouth | Nhận **một** yêu cầu `Interact` theo pha/interaction mong muốn. | Gameplay độc lập với phím cụ thể. |
| Mở Pause Menu | Player không tiếp tục di chuyển; UI nhận Navigate/Submit/Cancel. | Action maps phản ánh đúng ngữ cảnh. |
| Resume | Player tiếp tục nhận input; giao diện không giữ focus sai. | Bật/tắt map và khôi phục trạng thái hợp lệ. |
| Tắt/bật Player | Không có callback nhân đôi, không phát hành động từ tham chiếu cũ. | Quản lý vòng đời đúng. |
| Thử trên gamepad/thiết bị đích | Thiết bị được nhận và mapping hoạt động. | Cấu hình không chỉ đúng trong một trình giả lập/Editor. |

### Câu hỏi tự kiểm tra

1. Vì sao Input System mới mô tả hành động bằng `InputAction` thay vì để tất cả script tự kiểm tra `KeyCode`?
2. `Active Input Handling = Both` có tự chuyển code legacy sang Input Actions không? Vì sao phải kiểm tra xử lý trùng?
3. `Action Map` khác `Action` và `Binding` ở vai trò nào?
4. Vì sao `Move` dùng `Value/Vector2`, còn `Interact` thường là `Button`?
5. Vì sao chỉ tạo `UI/Submit` trong asset chưa chắc đủ để gamepad chọn được nút trên Canvas?
6. Khi `PlayerInput` quản lý map, điều gì có thể xảy ra nếu script khác gọi `Disable()` trên cùng action chung?
7. Vì sao không nên để hai Player trong local multiplayer đọc cùng một `InputActionReference.action` mà bỏ qua pairing?
8. Khi mở pause và tắt map Gameplay, làm sao vẫn nhận được yêu cầu Resume?
9. Khi đọc phím trong script dùng Legacy Input Manager, điều kiện nào khiến mã không tương thích với thiết lập New-only?
10. Vì sao code Input System không chạy trong build có thể là vấn đề phiên bản package/assembly hoặc cấu hình thiết bị chứ không chỉ là bug `Update()`?

**Gợi ý tự đối chiếu:** (1) Tách ý định gameplay khỏi nút thiết bị để đổi binding mà không sửa luật. (2) Không; Both chỉ làm hai backend khả dụng, còn script và thiết bị vẫn do dự án quản lý. (3) Map là ngữ cảnh; Action là ý định; Binding nối control tới Action. (4) Di chuyển nhận vector liên tục, tương tác là sự kiện nhấn theo pha. (5) Cần EventSystem, Input Module và action references được nối đúng, phần tử UI hợp lệ. (6) Có thể làm action không còn hoạt động trong những hệ thống khác; nên có một chủ sở hữu việc bật/tắt. (7) Không bảo đảm phân tách input của từng người; cần đúng PlayerInput và thiết bị đã ghép. (8) Dùng UI/Cancel, action chung hoặc bộ điều phối luôn hoạt động. (9) API `UnityEngine.Input` cũ không được bảo đảm khi chỉ bật New Input System. (10) Build phụ thuộc vào package, assembly, device layout, settings và asset/config đúng nền tảng.

## Kết luận

Cấu hình hệ thống nhập liệu trong Unity cần bắt đầu từ **phiên bản Editor, package thực tế và yêu cầu thiết bị/nền tảng**, sau đó mới chọn Legacy Input Manager, Input System mới hoặc giai đoạn chuyển tiếp có kiểm soát. Với dự án cần mở rộng, tổ chức **Action Maps – Actions – Bindings – Control Schemes** giúp tách ý định gameplay khỏi phím bấm; `InputActionReference` phù hợp ví dụ đơn giản có một nơi sở hữu action, còn `PlayerInput` hữu ích khi quản lý thiết bị và nhiều người chơi. Để sản phẩm hoạt động đúng, phải phối hợp UI Input Module, vòng đời sự kiện, cập nhật vật lý, pause/menu và kiểm thử trên bản build thiết bị đích. Đây là nền tảng để hành vi C# và MonoBehaviour cùng các hệ thống scene, prefab, vật lý, hình ảnh, âm thanh vận hành nhất quán khi dự án Unity tăng độ phức tạp.
