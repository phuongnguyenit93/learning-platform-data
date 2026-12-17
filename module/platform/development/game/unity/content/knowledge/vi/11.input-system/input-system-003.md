# So sánh đọc giá trị liên tục với xử lý sự kiện started, performed và canceled của Input Action

Trong trò chơi Unity, nhân vật thường cần **di chuyển liên tục** khi người chơi giữ phím hoặc nghiêng cần analog, trong khi hành động **nhảy, xác nhận, tương tác, nạp đạn** lại cần được xử lý tại một thời điểm cụ thể. Unity Input System hỗ trợ cả hai nhu cầu qua `InputAction`: mã có thể **đọc giá trị hiện tại** bằng `ReadValue<T>()` hoặc **đăng ký callback** `started`, `performed` và `canceled` khi trạng thái của action thay đổi.

Vấn đề không phải chọn một cách đúng cho tất cả trường hợp. Với chuyển động, đọc input mỗi frame thường dễ hiểu; với nhấn nút, callback hoặc phương thức truy vấn cạnh nhấn giúp tránh xử lý lặp. Nếu dùng callback không đúng ngữ nghĩa, người học có thể nhầm `started` là "đã nhảy", `performed` là "gọi mỗi frame" hoặc `canceled` lúc nào cũng đồng nghĩa "người chơi thả phím".

Bài thuộc chương **Nhập liệu** của **GAME_UNITY**, hướng đến phát triển và phát hành game Unity: tổ chức Scene, GameObject, Prefab, viết hành vi C#/MonoBehaviour, phối hợp vật lý, hình ảnh, âm thanh và kiểm thử hiệu năng trên thiết bị đích. Trọng tâm ở đây là cách **quan sát và xử lý Input Action** một cách nhất quán giữa bàn phím, tay cầm và các cơ chế nhập liệu khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả `InputAction`, Binding, Control, Action Map, Action Type và Interaction trong Input System.
- Dùng `ReadValue<Vector2>()` hoặc `ReadValue<float>()` để đọc **giá trị hiện tại** và hiểu vì sao việc đọc không đồng nghĩa nhận một sự kiện mới.
- Phân biệt `started`, `performed`, `canceled` theo **trạng thái action**, không đồng nhất chúng với một thao tác bấm/thả vật lý.
- Giải thích khác nhau giữa `Value`, `Button` và `Pass Through`, đặc biệt với Interaction `Press`, `Hold` và `Tap`.
- Biết khi nào nên lưu giá trị input từ callback để xử lý trong `Update`/`FixedUpdate`, thay vì di chuyển vật thể trực tiếp trong callback.
- Quản lý `Enable`, `Disable`, đăng ký/hủy đăng ký callback và vòng đời của `InputAction` đúng cách.
- Thực hành một demo Unity so sánh hai đối tượng di chuyển theo **polling** và **event cache**, cùng nút Jump được quan sát qua ba phase.
- Nhận diện lỗi như callback bị đăng ký trùng, không reset input khi disable, nhấn rất nhanh không được bắt, hoặc trộn Input System mới với Legacy Input Manager.

## 2. Input System và các khái niệm nền tảng

Unity có **Input System package** mới (namespace `UnityEngine.InputSystem`), khác với cách nhập liệu cũ dùng `UnityEngine.Input` như `Input.GetAxis` hay `Input.GetKeyDown`. Trong bài này, mọi mã về action sử dụng **Input System package**.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Device** | Thiết bị gửi tín hiệu đầu vào. | Keyboard, Mouse, Gamepad, Touchscreen. |
| **Control** | Nguồn giá trị cụ thể trên Device. | `<Keyboard>/space`, `<Gamepad>/leftStick`. |
| **Binding** | Quy tắc nối một hoặc nhiều Control với action. | WASD hoặc D-pad cùng điều khiển `Move`. |
| **Composite Binding** | Kết hợp nhiều Control thành một giá trị. | `2DVector` từ phím W/A/S/D. |
| **InputAction** | Đại diện cho ý định của người chơi, độc lập tên thiết bị khi cấu hình phù hợp. | `Move`, `Jump`, `Interact`. |
| **InputActionMap** | Nhóm action cùng ngữ cảnh. | `Gameplay`, `UI`, `Vehicle`. |
| **Action Type** | Cách action theo dõi giá trị và chuyển phase. | `Value`, `Button`, `Pass Through`. |
| **Interaction** | Quy tắc xác định hành động đạt ngưỡng/thời lượng. | `Press`, `Hold`, `Tap`. |
| **Processor** | Biến đổi giá trị đọc từ Control. | Deadzone, Normalize, Scale. |

Ví dụ cùng một action `Move` có thể có Binding từ phím WASD, phím mũi tên và cần trái gamepad. Mã điều khiển nhân vật chỉ đọc **vector hướng di chuyển** thay vì tự viết ba bộ if cho từng Device.

```mermaid
flowchart LR
    K["Keyboard: WASD"]
    G["Gamepad: leftStick"]
    B["Bindings / Composite"]
    A["InputAction Move"]
    P["ReadValue<Vector2>()"]
    C["started / performed / canceled"]
    U["Update: di chuyển"]
    K --> B
    G --> B
    B --> A
    A --> P
    A --> C
    P --> U
    C -->|"Lưu giá trị cache"| U
```

**Hai đường đọc và callback không nhất thiết loại trừ nhau.** Bạn có thể dùng cả hai để quan sát cùng một action, hoặc chọn cách phù hợp cho từng loại hành vi.

### 2.1. Chuẩn bị Input System package

Trong một dự án Unity có hỗ trợ Input System:

1. Mở **Window > Package Manager** và kiểm tra package **Input System** (`com.unity.inputsystem`) đã được cài.
2. Trong **Edit > Project Settings > Player > Other Settings**, kiểm tra mục **Active Input Handling**; chọn **Input System Package (New)** hoặc **Both** tùy nhu cầu của dự án.
3. Nếu Editor yêu cầu khởi động lại sau khi đổi cấu hình, lưu công việc và làm theo hướng dẫn của Editor.
4. Kiểm tra `using UnityEngine.InputSystem;` được nhận diện và Console không có lỗi package/assembly.

Tên menu có thể khác đôi chút theo phiên bản Unity và platform. Nếu dự án dùng **Legacy Input Manager** hoàn toàn, các ví dụ `InputAction` ở bài này cần Input System package và cấu hình thích hợp trước khi chạy.

## 3. Polling: đọc giá trị hiện tại bằng `ReadValue<T>()`

**Polling** là việc chủ động hỏi action: *Giá trị của người chơi tại thời điểm này là gì?* Ví dụ:

```csharp
Vector2 move = moveAction.ReadValue<Vector2>();
```

Khi action `Move` được cấu hình để trả giá trị `Vector2`, nó có thể biểu diễn:

- `(0, 0)`: không có hướng di chuyển có hiệu lực.
- `(0, 1)`: đi tới.
- `(-1, 0)`: sang trái.
- `(0.4, 0.8)`: cần analog nghiêng chếch, sau khi được xử lý bởi binding/processor phù hợp.

### 3.1. Đọc trong `Update`

Nếu muốn GameObject đi liên tục theo hướng người chơi đang giữ, ta đọc giá trị **mỗi lần `Update`**, rồi dùng `Time.deltaTime` để tính tốc độ theo giây game:

```csharp
private void Update()
{
    Vector2 direction = moveAction.ReadValue<Vector2>();
    Vector3 motion = new Vector3(direction.x, 0f, direction.y);

    transform.position += motion * (speed * Time.deltaTime);
}
```

Đây là **đoạn minh họa logic**, giả định `moveAction` đã được tạo/cấu hình và `Enable()`, `speed` là một biến tốc độ. Mục 7 có script hoàn chỉnh.

Điểm đáng chú ý:

- Khi người chơi giữ phím W, bạn có thể đọc `(0, 1)` trên **nhiều frame liên tiếp**. **Không cần có callback `performed` trong từng frame**.
- Một action bị `Disable()` sẽ không cung cấp một giá trị điều khiển đang hoạt động như trước; `ReadValue<T>()` của action không còn in progress thường trả giá trị mặc định cho kiểu đọc.
- Kiểu `T` phải phù hợp với giá trị được action tạo ra: `Vector2` cho Move, `float` cho một nút/trigger analog, `Vector3` cho Control tương ứng. Đọc sai kiểu có thể gây ngoại lệ.
- Giá trị đọc chịu ảnh hưởng của Binding, Composite, Processor và cách action chọn Control. Hai Binding cùng active không có nghĩa vector của chúng luôn được cộng đơn giản.

### 3.2. Polling dùng để quan sát trạng thái, không chỉ sự kiện

Một nút Jump có thể được thăm dò bằng:

```csharp
bool held = jumpAction.IsPressed();
```

`IsPressed()` cho biết action hiện được coi là **đang nhấn theo ngưỡng của Input System**. Nó phù hợp với hành vi như "giữ nút để tiếp tục nạp lực" hoặc "đỡ đòn khi giữ nút".

Nếu muốn phát hiện **cạnh vừa nhấn**, có thể dùng:

```csharp
if (jumpAction.WasPressedThisFrame())
{
    // Một lượt nhấn vừa vượt ngưỡng trong frame Input System này.
}
```

`WasPressedThisFrame()` không đồng nghĩa đọc giá trị hiện tại bằng `ReadValue<float>()` rồi kiểm tra `> 0`; nó giúp nhận biết **chuyển đổi qua ngưỡng nhấn**. Ngược lại, `IsPressed()` có thể là true trong nhiều frame nếu người chơi giữ nút.

Một số API truy vấn cạnh hoặc `triggered`/`WasPerformedThisFrame()` phụ thuộc vào **quy tắc action/interaction và input update**; không nên thay thế mọi nhu cầu sự kiện bằng một kiểm tra giá trị thô.

### 3.3. Polling không có nghĩa mọi input sẽ được thấy nguyên vẹn

Nếu một nút được nhấn và nhả rất nhanh **giữa hai lần mã gameplay đọc trạng thái**, giá trị hiện tại ở lần đọc tiếp theo có thể đã quay về 0. Với input update diễn ra nhiều lần, kiểm tra mức giữ hiện tại có thể không cho biết một nhấn-ngắn từng xảy ra.

Callback action hoặc phương thức như `WasPressedThisFrame()` phù hợp hơn khi cần nhận **sự kiện bấm**, nhưng vẫn phải cân nhắc lịch cập nhật của Input System và hành vi Interaction. Đừng cố mô phỏng "đã nhấn" bằng cách kiểm tra `ReadValue<float>() > 0` rồi phát sự kiện trong **mọi** frame.

## 4. Callback và ba phase: `started`, `performed`, `canceled`

`InputAction` có các sự kiện:

```csharp
moveAction.started += OnMoveStarted;
moveAction.performed += OnMovePerformed;
moveAction.canceled += OnMoveCanceled;
```

Mỗi handler nhận `InputAction.CallbackContext`, cho biết action, phase, thời điểm, Control và cho phép đọc **giá trị tại thời điểm callback** bằng `context.ReadValue<T>()`.

### 4.1. Hiểu phase trước khi gán ý nghĩa gameplay

| Phase | Ý nghĩa tổng quát | Không nên tự động suy ra |
| --- | --- | --- |
| **Waiting** | Action đã sẵn sàng, chưa ở một tương tác đang tiến hành. | Không có input nào đang được giữ trên toàn hệ thống. |
| **Started** | Một tương tác/điều kiện kích hoạt của action **bắt đầu**. | Nút đã được nhấn đủ ngưỡng hoặc hành động gameplay đã thành công. |
| **Performed** | Điều kiện action/interaction để **thực hiện** đã được đáp ứng. Có thể xảy ra nhiều lần tùy Action Type/Interaction. | Callback này sẽ được gọi mỗi frame hoặc chỉ đúng một lần cho mọi action. |
| **Canceled** | Tương tác/điều kiện đang tiến hành **kết thúc hoặc bị hủy**. | Chắc chắn người dùng đã chủ động thả nút, hay thao tác gameplay phải rollback. |
| **Disabled** | Action không bật/không tham gia xử lý. | Tương đương Waiting hoặc luôn có giá trị input sử dụng được. |

Một hành động cơ bản có thể chuyển:

```mermaid
stateDiagram-v2
    [*] --> Disabled
    Disabled --> Waiting: Enable()
    Waiting --> Started: Phát hiện bắt đầu tương tác
    Started --> Performed: Đủ điều kiện thực hiện
    Started --> Canceled: Bỏ trước khi thực hiện
    Performed --> Performed: Giá trị tiếp tục thay đổi (Value)
    Performed --> Canceled: Kết thúc tương tác
    Canceled --> Waiting: Sẵn sàng lượt tiếp
    Waiting --> Disabled: Disable()
    Started --> Disabled: Disable() (có thể phát canceled)
    Performed --> Disabled: Disable() (có thể phát canceled)
```

Đây là **sơ đồ trực quan hóa các đường thường gặp**, không phải định nghĩa rằng mọi Action Type đều phải đi qua mọi phase. `Pass Through` thường chỉ phát `performed`; `Value` và `Button` có quy tắc khác nhau; Interaction có thể thay đổi trình tự.

### 4.2. `started` không phải lúc nào cũng là "đã kích hoạt"

Với một **Button action** thông thường, `started` có thể xảy ra khi Input System bắt đầu nhận actuation, **trước khi giá trị đạt ngưỡng nhấn để `performed`**.

Ví dụ:

- Người chơi bóp nhẹ trigger tay cầm: `started` có thể xuất hiện.
- Bóp đủ sâu vượt ngưỡng: `performed` xuất hiện.
- Thả trigger: `canceled` xuất hiện theo vòng tương tác thông thường.

Nếu game cần **bắn một viên khi thực sự nhấn đủ ngưỡng**, dùng `performed` hoặc cơ chế cạnh nhấn phù hợp. Nếu game cần **hiển thị thanh đang giữ để charge**, `started` có thể đánh dấu bắt đầu quá trình.

### 4.3. `performed` không có nghĩa "mỗi frame"

`performed` được phát khi Input System phát hiện các điều kiện liên quan tới action/interaction tại các **input update**, không theo nhịp vẽ hình của `MonoBehaviour.Update`.

Ví dụ với `Move` kiểu Value:

1. Người chơi nhấn W: action đi vào các phase phù hợp và có thể phát `performed` với `(0, 1)`.
2. Giữ nguyên W, không có thay đổi giá trị: **không bắt buộc** phát thêm `performed` mỗi frame.
3. Nhấn thêm D làm vector thay đổi: `performed` có thể được phát lại với hướng chéo.
4. Thả hết phím để vector về mặc định: `canceled` có thể được phát.

Nếu bạn di chuyển GameObject **một lần mỗi `performed`**, nó có thể chỉ nhích lúc nhấn/thay đổi phím rồi đứng yên khi giữ. Với di chuyển liên tục, hãy **lưu vector trong callback** và sử dụng nó trong `Update`, hoặc polling `ReadValue<Vector2>()` trong `Update`.

### 4.4. `canceled` không chỉ đồng nghĩa nhả phím

`canceled` có thể xảy ra khi:

- Người chơi thả Control và action/interaction về trạng thái chờ.
- Một `Hold`/`Tap` bị **hủy trước khi đáp ứng điều kiện**.
- Mã gọi `Disable()` khi action **đang in progress**.
- Thay đổi thiết bị/Control, map hoặc tình trạng Input System dẫn đến quá trình đang diễn ra kết thúc.

Vì vậy, callback `canceled` của một action Jump có thể là **ngừng giữ, hủy tương tác hoặc chuyển ngữ cảnh**, không nhất thiết là một lệnh "nhảy lần thứ hai".

## 5. Action Type quyết định phần lớn ngữ nghĩa phase

Trong Input System, ba kiểu action thông dụng là **Value**, **Button** và **Pass Through**.

| Action Type | Hành vi thường gặp khi không thêm Interaction đặc biệt | Dùng cho |
| --- | --- | --- |
| **Value** | Theo dõi giá trị điều khiển; thường `started → performed` khi bắt đầu có giá trị, `performed` khi thay đổi, `canceled` khi trở về mặc định. Có cơ chế chọn Control khi nhiều Binding cùng kích hoạt. | Di chuyển analog, hướng, aim, điều khiển liên tục. |
| **Button** | Theo dõi ngưỡng actuation; `started` khi bắt đầu, `performed` khi vượt ngưỡng nhấn, `canceled` khi kết thúc/hủy. | Jump, Fire, Interact, Submit. |
| **Pass Through** | Thường phát `performed` trực tiếp khi giá trị từ Control thay đổi; không thực hiện disambiguation giữa nhiều Control theo cách Value action dùng, và thường không đi qua `started/canceled` khi không có Interaction. | Trường hợp muốn nhận từng thay đổi Control, chẳng hạn input pointer hoặc nhiều nguồn cần xử lý độc lập. |

**Chú ý:** bảng nói về **hành vi phổ biến không có Interaction tùy biến**. Khi action/binding có `Hold`, `Tap`, `Press` hay Interaction khác, `performed` và `canceled` phải được hiểu theo **Interaction thực sự đang điều khiển action**, không chỉ theo tên Action Type.

### 5.1. Action kiểu Value: phát hiện thay đổi, đọc liên tục

Ví dụ `Move` với composite WASD có kiểu `Vector2`:

```csharp
private void OnMovePerformed(InputAction.CallbackContext context)
{
    cachedMove = context.ReadValue<Vector2>();
}

private void OnMoveCanceled(InputAction.CallbackContext context)
{
    cachedMove = Vector2.zero;
}
```

Khi giá trị chuyển từ 0 sang hướng di chuyển và tiếp tục thay đổi, `cachedMove` được cập nhật. `Update` sẽ dùng `cachedMove` mỗi frame, bất kể callback có gọi ở frame đó hay không.

Khi action Value được `Enable()` trong lúc một Control đang có giá trị khác mặc định, Input System thường thực hiện **initial state check** trong lượt input update tiếp theo. Vì vậy, không nên giả định rằng “bật action khi đang giữ W thì phải thả và nhấn W lần nữa mới có input”.

### 5.2. Action kiểu Button: nhấn và giữ là hai nhu cầu khác nhau

`Jump` kiểu Button có thể xử lý:

```csharp
private void OnJumpPerformed(InputAction.CallbackContext context)
{
    JumpOnce();
}
```

Đây là **mã ý tưởng**: `JumpOnce` là phương thức gameplay do bạn tự viết. Với Button không có Interaction đặc biệt, `performed` thường ứng với một lần nhấn vượt ngưỡng. Nhưng nếu gắn Interaction thay đổi cách đánh giá, điều kiện performed sẽ đổi.

Nếu game cần **tăng lực nhảy khi giữ nút**, có thể kết hợp:

- `started`: bắt đầu tính charge.
- `performed`: khi `Hold` đủ thời lượng hoặc khi một điều kiện thiết kế được đáp ứng.
- `canceled`: dừng/hủy quá trình theo chính sách gameplay.

Không nên coi `started`, `performed` và `canceled` là ba thao tác gameplay mặc định "JumpBegin, Jump, JumpEnd" cho mọi Action Type.

### 5.3. Pass Through: đừng mặc định có `canceled`

Ví dụ theo dõi dịch chuyển chuột:

```csharp
InputAction pointerDelta = new InputAction(
    name: "PointerDelta",
    type: InputActionType.PassThrough,
    binding: "<Mouse>/delta",
    expectedControlType: "Vector2");

pointerDelta.performed += context =>
{
    Vector2 delta = context.ReadValue<Vector2>();
    Debug.Log($"Pointer delta: {delta}");
};

pointerDelta.Enable();

// Cuối vòng đời: Disable/Dispose và hủy đăng ký callback
// nếu instance action còn được dùng/tái sử dụng.
```

Đây chỉ là **đoạn minh họa**. Nếu có Interaction được thêm vào, quy tắc phase có thể khác. Với action Pass Through bình thường, không nên xây logic kết thúc chuyển động chỉ dựa vào `canceled`; thay vào đó hiểu Control bạn đang đọc và thời điểm giá trị trở về mặc định.

Một action `<Mouse>/delta` có thể phát nhiều thay đổi ở các input update, kể cả các lần reset giá trị, nên không nên suy từ số lần `performed` ra “mỗi frame đúng một lần”.

## 6. Interaction làm thay đổi ý nghĩa `performed`

Không ít lỗi xuất hiện khi người lập trình dùng **Action Type đúng** nhưng hiểu sai **Interaction** gắn trên Binding.

### 6.1. `Press`

Với Button kiểu nhấn bình thường, `performed` thường liên quan đến việc vượt **press point**. Interaction `Press` cho phép điều chỉnh ý nghĩa theo cấu hình như **Press Only**, **Release Only** hoặc **Press And Release**.

Điều đó nghĩa là `performed` có thể xảy ra lúc **ấn**, lúc **thả**, hoặc cả hai trong cùng một chu kỳ tùy thiết lập. Nếu gameplay cần "bắn ngay khi ấn", hãy kiểm tra cấu hình Interaction thực tế, không dùng mặc định “performed luôn là key down”.

### 6.2. `Hold`

Với Hold Interaction có thời lượng giả định **0,5 giây**:

1. Người chơi ấn nút → `started`: bắt đầu chờ Hold.
2. Giữ đủ thời lượng theo điều kiện Interaction → `performed`.
3. Thả quá sớm → `canceled` mà có thể **chưa từng performed**.
4. Sau khi đã performed, việc thả nút kết thúc quá trình theo cơ chế phase của Interaction.

`Hold` dùng được cho sạc đòn, mở cánh cửa khi giữ nút hoặc xác nhận hành động quan trọng. Đừng xử lý phần thưởng/gameplay ở `started` nếu yêu cầu là **giữ đủ thời lượng**.

### 6.3. `Tap`

`Tap` kiểm tra một nhấn và nhả trong **khoảng thời gian cho phép**. Nếu giữ quá lâu, một thao tác có thể bị canceled mà không performed, dù người chơi thực sự đã ấn nút.

Trong game, nếu muốn phân biệt **nhấn ngắn** với **giữ lâu**, cần cấu hình và thử Interaction; đừng coi mọi `canceled` đều có nghĩa người chơi nhả một thao tác **thành công**.

### 6.4. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Hành vi cần đọc input"]
    A --> B{"Cần giá trị liên tục?"}
    B -->|"Có"| C["Value Action"]
    C --> D{"Cần xử lý mỗi frame?"}
    D -->|"Có"| E["Poll ReadValue trong Update/FixedUpdate"]
    D -->|"Chỉ thay đổi khi input đổi"| F["Cache giá trị từ callbacks"]
    B -->|"Không"| G{"Cần nhận từng lần nhấn/giữ?"}
    G -->|"Nhấn"| H["Button + performed / WasPressedThisFrame"]
    G -->|"Giữ lâu/ngắn"| I["Button + Hold/Tap/Press Interaction"]
    G -->|"Giá trị mỗi Control độc lập"| J["Pass Through + performed"]
```

Không có nhánh nào bắt buộc “callback là tốt hơn polling”. Hãy chọn theo **dữ liệu cần lấy**, **thời điểm xử lý** và **cách hành vi gameplay sử dụng input**.

## 7. Thực hành: hai Cube di chuyển bằng polling và callback cache

Bạn sẽ xây dựng **một script hoàn chỉnh**, tự tạo InputAction bằng C#, không yêu cầu phải tạo `.inputactions` Asset. Cách này thích hợp để hiểu API trực tiếp. Khi làm dự án lớn, nên tổ chức các action trong **Input Actions Asset**/Action Map và cân nhắc `PlayerInput` ở mục 10.

**Mục tiêu quan sát:**

- Cube **PollingCube** đọc `Move.ReadValue<Vector2>()` trong mỗi `Update`.
- Cube **EventCube** chỉ cập nhật giá trị `cachedMove` khi nhận callback, sau đó vẫn di chuyển trong mỗi `Update`.
- Giữ WASD: hai Cube đều tiếp tục đi **dù không có `performed` mỗi frame**.
- Nhấn/thả Space: Console và HUD cho thấy các callback Button `started`, `performed`, `canceled`.

### 7.1. Tạo script `InputActionComparison.cs`

Trong `Assets/Scripts`, tạo tệp `InputActionComparison.cs`:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class InputActionComparison : MonoBehaviour
{
    [Header("Đối tượng trong Scene")]
    [SerializeField] private Transform pollingCube;
    [SerializeField] private Transform eventCube;
    [SerializeField, Min(0f)] private float moveSpeed = 3f;

    private InputAction moveAction;
    private InputAction jumpAction;

    private Vector2 cachedMove;
    private Vector2 lastPolledMove;
    private string lastMoveEvent = "chưa có";
    private string lastJumpEvent = "chưa có";

    private int moveStartedCount;
    private int movePerformedCount;
    private int moveCanceledCount;
    private int jumpStartedCount;
    private int jumpPerformedCount;
    private int jumpCanceledCount;

    private void Awake()
    {
        // Action kiểu Value cung cấp vector di chuyển liên tục.
        moveAction = new InputAction(
            name: "Move",
            type: InputActionType.Value,
            expectedControlType: "Vector2");

        moveAction.AddCompositeBinding("2DVector")
            .With("Up", "<Keyboard>/w")
            .With("Down", "<Keyboard>/s")
            .With("Left", "<Keyboard>/a")
            .With("Right", "<Keyboard>/d");

        moveAction.AddCompositeBinding("2DVector")
            .With("Up", "<Keyboard>/upArrow")
            .With("Down", "<Keyboard>/downArrow")
            .With("Left", "<Keyboard>/leftArrow")
            .With("Right", "<Keyboard>/rightArrow");

        moveAction.AddBinding("<Gamepad>/leftStick");

        // Action kiểu Button cho Jump.
        jumpAction = new InputAction(
            name: "Jump",
            type: InputActionType.Button,
            binding: "<Keyboard>/space");

        jumpAction.AddBinding("<Gamepad>/buttonSouth");
    }

    private void OnEnable()
    {
        moveAction.started += OnMoveStarted;
        moveAction.performed += OnMovePerformed;
        moveAction.canceled += OnMoveCanceled;

        jumpAction.started += OnJumpStarted;
        jumpAction.performed += OnJumpPerformed;
        jumpAction.canceled += OnJumpCanceled;

        // Bật SAU khi đăng ký để không bỏ qua callback hợp lệ.
        moveAction.Enable();
        jumpAction.Enable();
    }

    private void Update()
    {
        lastPolledMove = moveAction.ReadValue<Vector2>();

        // Cả hai đối tượng di chuyển mỗi frame: khác nhau ở nguồn giá trị.
        if (pollingCube != null)
        {
            Vector3 movement = new Vector3(
                lastPolledMove.x, 0f, lastPolledMove.y);
            pollingCube.position += movement * (moveSpeed * Time.deltaTime);
        }

        if (eventCube != null)
        {
            Vector3 movement = new Vector3(
                cachedMove.x, 0f, cachedMove.y);
            eventCube.position += movement * (moveSpeed * Time.deltaTime);
        }
    }

    private void OnMoveStarted(InputAction.CallbackContext context)
    {
        moveStartedCount++;
        cachedMove = context.ReadValue<Vector2>();
        lastMoveEvent = "started";
    }

    private void OnMovePerformed(InputAction.CallbackContext context)
    {
        movePerformedCount++;
        cachedMove = context.ReadValue<Vector2>();
        lastMoveEvent = "performed";
    }

    private void OnMoveCanceled(InputAction.CallbackContext context)
    {
        moveCanceledCount++;
        cachedMove = Vector2.zero;
        lastMoveEvent = "canceled";
    }

    private void OnJumpStarted(InputAction.CallbackContext context)
    {
        jumpStartedCount++;
        lastJumpEvent = "started";
        Debug.Log("Jump: started", this);
    }

    private void OnJumpPerformed(InputAction.CallbackContext context)
    {
        jumpPerformedCount++;
        lastJumpEvent = "performed";
        Debug.Log("Jump: performed — xử lý một lần nhấn", this);
    }

    private void OnJumpCanceled(InputAction.CallbackContext context)
    {
        jumpCanceledCount++;
        lastJumpEvent = "canceled";
        Debug.Log("Jump: canceled", this);
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(10f, 10f, 445f, 290f), GUI.skin.box);

        GUILayout.Label("INPUT ACTION: POLLING vs CALLBACK");
        GUILayout.Label($"Move polling: {lastPolledMove}");
        GUILayout.Label($"Move event cache: {cachedMove}");
        GUILayout.Label($"Move phase hiện tại: {moveAction.phase}");
        GUILayout.Label($"Move event gần nhất: {lastMoveEvent}");
        GUILayout.Label(
            $"Move S/P/C: {moveStartedCount}/" +
            $"{movePerformedCount}/{moveCanceledCount}");
        GUILayout.Label($"Jump phase hiện tại: {jumpAction.phase}");
        GUILayout.Label($"Jump event gần nhất: {lastJumpEvent}");
        GUILayout.Label($"Jump đang giữ (IsPressed): {jumpAction.IsPressed()}");
        GUILayout.Label(
            $"Jump S/P/C: {jumpStartedCount}/" +
            $"{jumpPerformedCount}/{jumpCanceledCount}");
        GUILayout.Label("WASD / mũi tên / Left Stick: di chuyển");
        GUILayout.Label("Space / Gamepad South: Jump");

        GUILayout.EndArea();
    }

    private void OnDisable()
    {
        // Disable có thể phát canceled nếu action đang in progress.
        // Gỡ callback sau khi Disable để quan sát đúng quá trình kết thúc.
        moveAction.Disable();
        jumpAction.Disable();

        moveAction.started -= OnMoveStarted;
        moveAction.performed -= OnMovePerformed;
        moveAction.canceled -= OnMoveCanceled;

        jumpAction.started -= OnJumpStarted;
        jumpAction.performed -= OnJumpPerformed;
        jumpAction.canceled -= OnJumpCanceled;

        cachedMove = Vector2.zero;
        lastPolledMove = Vector2.zero;
    }

    private void OnDestroy()
    {
        // Hai action này do script tự tạo và tự sở hữu.
        moveAction?.Dispose();
        jumpAction?.Dispose();
    }
}
```

### 7.2. Giải thích kiến trúc script

| Vị trí | Công việc | Vì sao? |
| --- | --- | --- |
| `Awake` | Tạo hai `InputAction` và Binding của chúng. | Các action tồn tại trước khi Component bắt đầu xử lý input. |
| `OnEnable` | Đăng ký handler rồi `Enable` hai action. | Chỉ nhận sự kiện khi Component đang được dùng; tránh bỏ lỡ callback sau enable. |
| `OnMoveStarted/Performed` | Nhận `CallbackContext` và cập nhật `cachedMove`. | Giá trị cache phản ánh những thay đổi input được Input System thông báo. |
| `OnMoveCanceled` | Đặt `cachedMove = Vector2.zero`. | Tránh tiếp tục di chuyển với hướng cũ khi input kết thúc. |
| `Update` | Đọc `ReadValue<Vector2>()` và dùng cả hai vector để di chuyển. | Cả polling và cache đều tạo chuyển động **liên tục** với tốc độ theo `deltaTime`. |
| `OnJumpPerformed` | Ghi Log hành động nhấn được xác nhận. | Phù hợp với Button mặc định; trong game thật nơi này có thể yêu cầu nhảy. |
| `OnGUI` | Hiển thị giá trị và số lượng callback. | Quan sát dễ dàng, không cần cài UI package khác. |
| `OnDisable` | Disable action, hủy đăng ký handler, reset input cache. | Ngăn input tiếp tục tác động khi Component tắt hoặc GameObject inactive. |
| `OnDestroy` | `Dispose` các `InputAction` **do script tạo**. | Tránh giữ tài nguyên action sau khi kết thúc vòng đời instance. |

Các handler chỉ **đọc và lưu input**, không `Instantiate` đạn, không điều khiển physics và không di chuyển Transform trực tiếp. Đây là ranh giới quan trọng: **input event biểu diễn ý định; vòng cập nhật gameplay áp dụng ý định đó**.

### 7.3. Vì sao dùng cả `started` và `performed` để cập nhật cache?

Với Value action thông thường, `performed` là nơi nhận giá trị đã được xử lý; `started` giúp quan sát giai đoạn ban đầu. Mã mẫu cập nhật cache ở cả hai để minh họa cách đọc context, nhưng **không nên giả định mọi Action Type đều bắt buộc đi qua `started`**. `Pass Through` thông thường khác, và các Interaction có thể thay đổi chuỗi sự kiện.

Điều kiện đảm bảo quan trọng trong ví dụ là **`canceled` đặt cache về zero**, cùng bước reset khi disable. Nếu chỉ lắng nghe `performed` mà không xử lý ngừng input, eventCube có thể tiếp tục dùng hướng cũ sau khi thả phím.

## 8. Thiết lập Scene và kiểm thử

### 8.1. Tạo các đối tượng

1. Trong Unity Editor, mở một Scene 3D có Camera nhìn thấy mặt phẳng XZ.
2. Tạo **Cube** tên `PollingCube` tại Position `(-2, 0.5, 0)`.
3. Tạo **Cube** tên `EventCube` tại Position `(2, 0.5, 0)`.
4. Tạo Empty GameObject tên `InputLab`, gắn Component `InputActionComparison`.
5. Kéo `PollingCube` và `EventCube` từ **Hierarchy** vào hai trường tương ứng trên Component.
6. Đặt `Move Speed = 3`. Tạo một Plane hoặc Grid nếu cần để dễ nhận biết hướng di chuyển.
7. Điều chỉnh Main Camera để nhìn thấy hai Cube, lưu Scene ở Edit Mode, ví dụ `Assets/Scenes/InputPhasesLab.unity`.

Trong bài này hai Cube không gắn Rigidbody động: script dịch chuyển `Transform.position` ở `Update` để đơn giản hóa quan sát. Nếu chuyển sang điều khiển Rigidbody động/kinematic, nên đọc hoặc cache input riêng rồi xử lý di chuyển bằng API vật lý trong `FixedUpdate` phù hợp.

### 8.2. Kịch bản kiểm thử

| Thao tác | Kết quả dự kiến |
| --- | --- |
| Nhấn **Play**, không chạm input. | Hai vector gần `(0, 0)`; hai Cube đứng yên. Action đang chờ khi không có tương tác. |
| Giữ **W** vài giây. | Hai Cube đi liên tục về Z dương. `Move performed` **không cần tăng mỗi frame** nếu giá trị giữ nguyên. |
| Giữ W và nhấn thêm D. | Vector thay đổi về hướng chéo; số `performed` có thể tăng khi giá trị thay đổi. |
| Thả hết các phím di chuyển. | Polling về zero; event cache cũng về zero theo `canceled` của Value action thông thường. Hai Cube dừng. |
| Nhấn và thả **Space**. | Quan sát Jump `started`, `performed` khi vượt ngưỡng, `canceled` khi kết thúc theo Button mặc định. |
| Giữ **Space**. | `IsPressed()` tiếp tục true khi đang nhấn; `performed` không nhất thiết phát mỗi frame. |
| Dùng **gamepad left stick / button South** nếu có. | Cùng hai action nhận input từ Binding khác, không cần sửa `Update`. |
| Tắt Component `InputActionComparison` khi đang giữ phím. | `OnDisable` vô hiệu hóa action và reset cache; callback `canceled` có thể được phát trong quá trình disable. |
| Bật lại Component. | Các handler được đăng ký lại **một lần**, hai action được bật lại; không tích lũy callback thừa. |

Sau mỗi kịch bản, quan sát **Game view**, HUD của `OnGUI` và **Console**. Có thể bật **Clear on Play** để tách Log giữa các lần chạy.

### 8.3. Diễn giải các trường hợp dễ hiểu nhầm

**Trường hợp 1 — HUD hiện `Move phase = Waiting` sau khi thả W:** điều này không mâu thuẫn với dòng “last event = canceled”. `phase` là trạng thái **hiện tại**, còn `lastMoveEvent` ghi **sự kiện cuối cùng đã được nhận**; callback canceled có thể kết thúc rồi action trở lại Waiting.

**Trường hợp 2 — vừa bật Component khi đang giữ W:** Value action có cơ chế kiểm tra trạng thái ban đầu sau enable; thời điểm callback có thể lệch một input update so với frame quan sát. Không nên dựa vào việc nó luôn khởi động với cache zero cho đến khi thả và nhấn lại.

**Trường hợp 3 — nhấn và thả Space rất nhanh:** số lần `performed` thể hiện những lần Input System nhận biết action hoàn thành theo các ngưỡng/cấu hình. Nếu cần bắt sự kiện rất ngắn, ưu tiên callback hoặc API cạnh nhấn và kiểm tra **Input System update mode**, thay vì polling giá trị nút ở nhịp không phù hợp.

**Trường hợp 4 — giật nhẹ hoặc hai Cube chênh vị trí:** hai cách lấy vector có thể phản ánh thời điểm input update/khởi tạo khác nhau trong một số tình huống. Bài demo kiểm chứng **mô hình xử lý**, không đảm bảo hai phép tích phân Transform luôn cho vị trí số học giống hệt dưới mọi chế độ input update và mức FPS.

### 8.4. Một thử nghiệm cho lỗi “performed là một bước di chuyển”

Hãy đọc mẫu sai sau:

```csharp
private void OnMovePerformed(InputAction.CallbackContext context)
{
    Vector2 input = context.ReadValue<Vector2>();
    transform.position +=
        new Vector3(input.x, 0f, input.y) * 0.1f;
}
```

Mã di chuyển **0,1 đơn vị mỗi lần performed**, không phải 0,1 đơn vị mỗi frame hay vận tốc được xác định bằng giây. Khi giữ W liên tục mà giá trị không đổi, đối tượng có thể không tiến thêm. Khi cần vận tốc liên tục, dùng callback để cache vector rồi áp dụng ở `Update`/`FixedUpdate`, hoặc polling trực tiếp.

## 9. Đọc callback value an toàn và tránh dữ liệu cũ

`InputAction.CallbackContext` biểu diễn **thông tin của một callback đang được thực thi**. Không nên giữ lại `CallbackContext` để đọc vào các frame sau vì ngữ cảnh và bộ nhớ liên quan chỉ được bảo đảm hợp lệ trong thời gian callback.

**Đúng:** sao chép giá trị cần dùng:

```csharp
private Vector2 currentMove;

private void OnMovePerformed(InputAction.CallbackContext context)
{
    currentMove = context.ReadValue<Vector2>();
}
```

**Không nên:** lưu `context` vào một field rồi đọc `ReadValue` trong `Update` sau khi callback đã kết thúc. Nếu cần dữ liệu như `control`, `time` hoặc `phase` cho log/recording, hãy trích xuất/sao chép phần phù hợp **ngay trong callback**.

### 9.1. Khởi tạo và reset input state

Một giá trị cache có thể trở nên **cũ** nếu:

- Không xử lý `canceled`.
- Action map bị disable do mở menu tạm dừng.
- Component dừng nhận input nhưng vẫn tiếp tục dùng `cachedMove`.
- Người chơi đổi thiết bị hoặc mất kết nối, hệ thống input phải hủy tương tác đang diễn ra.

Do đó, khi kết thúc một phiên sử dụng, reset rõ:

```csharp
private void OnDisable()
{
    moveAction.Disable();
    moveAction.performed -= OnMovePerformed;
    moveAction.canceled -= OnMoveCanceled;
    currentMove = Vector2.zero;
}
```

Đây là ví dụ rút gọn cho mô hình chỉ đăng ký hai callback. Trong code thật, tất cả handler đã `+=` đều phải `-=` đối xứng.

### 9.2. Double subscription tạo ra hành động nhân đôi

Ví dụ sai:

```csharp
private void OnEnable()
{
    jumpAction.performed += OnJumpPerformed;
}

private void OnDisable()
{
    // Không hủy đăng ký.
}
```

Nếu Component tắt/bật nhiều lần nhưng action còn sống, bạn có thể thêm cùng delegate nhiều lần. Một nút Jump sau đó kích hoạt gameplay nhiều lượt. Hãy ghép:

```csharp
private void OnDisable()
{
    jumpAction.performed -= OnJumpPerformed;
}
```

Lưu ý vị trí action được tạo/Dispose và thứ tự bật/tắt cũng cần nhất quán. Đừng cố chữa callback nhân đôi bằng cách đặt cờ ngẫu nhiên trong gameplay nếu nguyên nhân là đăng ký không cân xứng.

## 10. Input Action Asset, Action Map và `PlayerInput` trong dự án thực

Việc tự tạo action trong `Awake` dễ học nhưng không thuận tiện khi nhóm lớn cần sửa Binding, device schemes, rebinding và UI. Trong dự án thật, bạn thường tạo **Input Actions Asset** có đuôi `.inputactions` trong Project.

### 10.1. Tổ chức một Input Actions Asset

Ví dụ:

```text
GameControls.inputactions
├── Gameplay (Action Map)
│   ├── Move       (Value, Vector2)
│   ├── Jump       (Button)
│   └── Interact   (Button)
└── UI (Action Map)
    ├── Navigate   (Value, Vector2)
    ├── Submit     (Button)
    └── Cancel     (Button)
```

Trong cửa sổ Input Actions, bạn có thể:

1. Tạo Action Map `Gameplay`, Action `Move` với Type **Value** và Control Type **Vector2**.
2. Thêm Binding `2D Vector` cho WASD hoặc phím mũi tên; thêm Binding `Gamepad Left Stick` khi cần.
3. Tạo `Jump` với Type **Button**, Binding Space và `Gamepad Button South`.
4. Bổ sung Interaction `Hold` hoặc `Tap` nếu thiết kế yêu cầu, rồi **quan sát lại phase** vì ý nghĩa `performed` sẽ khác.
5. Thêm Action Map `UI` để tách bối cảnh thao tác menu khỏi gameplay.

**Quan trọng:** tên Action, Action Map và Binding là **hợp đồng chung** giữa mã gameplay, UI và người cấu hình input; đổi tên mà không cập nhật nơi dùng có thể làm mất kết nối.

### 10.2. `InputActionReference` và quyền bật/tắt action

Một Component có thể lưu `InputActionReference` để chọn action trong Inspector. Ví dụ **đoạn mẫu rút gọn**:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class ReferencedMoveReader : MonoBehaviour
{
    [SerializeField] private InputActionReference moveReference;

    private InputAction MoveAction => moveReference != null
        ? moveReference.action
        : null;

    private void Update()
    {
        InputAction action = MoveAction;
        if (action == null || !action.enabled)
        {
            return;
        }

        Vector2 move = action.ReadValue<Vector2>();
        // Truyền move cho bộ điều khiển gameplay.
    }
}
```

Đoạn trên **chỉ đọc** một action **được hệ thống khác sở hữu và bật**. Nó không tự Enable/Disable vì nhiều Component có thể cùng tham chiếu một Action Map/Action Asset. Nếu mỗi Component đều tự `Disable` cùng một action trong `OnDisable`, người đọc khác có thể mất input dù vẫn đang hoạt động.

Khi không có `PlayerInput`, hãy thiết kế một **Input Manager** hoặc lớp sở hữu Action Map quản lý bật/tắt theo ngữ cảnh. Khi sử dụng `PlayerInput`, nên để `PlayerInput` chịu trách nhiệm phiên action cho từng người chơi.

### 10.3. `PlayerInput` cung cấp nhiều cách nhận callback

Component `PlayerInput` hỗ trợ quản lý Action Asset, Default Action Map, Control Scheme và cách gửi thông báo. Những lựa chọn phổ biến là:

- **Send Messages / Broadcast Messages:** gọi phương thức theo quy ước tên và kiểu tham số tương ứng cấu hình.
- **Invoke Unity Events:** cấu hình callback trong Inspector.
- **Invoke C# Events:** cho phép mã đăng ký xử lý theo API event của `PlayerInput`.

Những cơ chế trên **không hoàn toàn giống** việc trực tiếp đăng ký `inputAction.started/performed/canceled`. Một callback do `PlayerInput` chuyển tiếp có thể dùng cấu hình notification của component; không nên sao chép nguyên chữ ký hàm giữa các chế độ mà không kiểm tra.

Với local multiplayer, `PlayerInput` có thể quản lý **các phiên/copy Action Asset riêng** theo người chơi. Vì vậy khi cần đọc action của một người chơi cụ thể, hãy kiểm tra `playerInput.actions` và cách PlayerInput quản lý instance, thay vì mặc định mọi `InputActionReference` trên Asset nguồn đều là action hiện đang xử lý input của đúng người chơi đó.

### 10.4. Chuyển giữa Gameplay và UI

Khi mở Pause Menu:

- Gameplay Map có thể bị disable theo thiết kế để nhân vật không di chuyển khi thao tác menu.
- UI Map được bật để nhận Navigate/Submit/Cancel.
- Input System có thể tiếp tục nhận sự kiện ngay cả khi `Time.timeScale = 0`, tùy update mode và cấu hình hệ thống.
- Giá trị Move được cache phải được reset hoặc ngừng áp dụng khi Gameplay Map không còn active.
- Nếu đang dùng EventSystem với Input System UI, cấu hình **InputSystemUIInputModule** và Action Map UI phải khớp, tránh vừa điều khiển UI qua hệ cũ vừa xử lý trùng qua hệ mới.

**Cốt lõi:** thay Action Map là thay đổi **ngữ cảnh nhận input**, không phải chỉ thay tốc độ di chuyển thành 0.

## 11. Lịch cập nhật Input System và `Update`/`FixedUpdate`

Input System thu thập sự kiện thiết bị và xử lý chúng theo **Update Mode**. Trong chế độ phổ biến **Process Events In Dynamic Update**, callback action thường được xử lý trước các `MonoBehaviour.Update` của frame tương ứng. Nếu cấu hình **Process Events In Fixed Update**, sự kiện được xử lý gắn với nhịp fixed.

| Công việc | Nơi thường dùng | Tư duy |
| --- | --- | --- |
| Lấy vector Move cho GameObject không dùng Rigidbody động | `Update` | Poll `ReadValue<Vector2>()` hoặc dùng giá trị callback đã cache. |
| Áp dụng input cho Rigidbody | `FixedUpdate` | Lưu/copy input rồi áp dụng qua API vật lý; xét input update mode. |
| Nhấn Jump tức thời | `performed` của Button hoặc truy vấn `WasPressedThisFrame()` | Xử lý một lượt nhấn, tránh nhảy liên tiếp mỗi frame khi nút giữ. |
| Chờ giữ nút đủ thời gian | `Hold` Interaction | `performed` khi đạt điều kiện Hold, không chỉ khi bắt đầu. |
| Cập nhật UI khi input thay đổi | Callback hoặc UI module | Tránh polling liên tục nếu chỉ cần phản hồi sự kiện thay đổi. |

### 11.1. Input cho vật lý cần tránh bỏ lỡ cạnh nhấn

Nếu action Jump phát một sự kiện nhấn giữa hai bước vật lý và bạn chỉ dùng một biến `bool jumpPressed` theo trạng thái **đang giữ** khi `FixedUpdate` chạy, một cú nhấn ngắn có thể đã kết thúc trước khi bước vật lý tới.

Một cách thiết kế là **lưu yêu cầu nhảy** khi callback performed, rồi tiêu thụ nó trong một bước vật lý hợp lệ:

```csharp
private bool jumpRequested;

private void OnJumpPerformed(InputAction.CallbackContext context)
{
    jumpRequested = true;
}

private void FixedUpdate()
{
    if (!jumpRequested)
    {
        return;
    }

    jumpRequested = false;
    // Thực hiện lệnh nhảy qua Rigidbody nếu trạng thái gameplay hợp lệ.
}
```

Đây là mẫu **đơn giản chỉ ghi nhận một yêu cầu đang chờ**. Với trò chơi cần xử lý nhiều lần nhấn trong cùng khoảng fixed hoặc yêu cầu có giới hạn thời gian (*input buffering*), có thể dùng queue/đếm yêu cầu và timestamp thay cho một bool. Đừng mặc định một cờ bool ghi lại được mọi sự kiện.

### 11.2. Input không tự chịu `Time.timeScale`

`Time.timeScale = 0` làm `Time.deltaTime` trong `Update` không tăng và có thể dừng bước mô phỏng vật lý, nhưng không đồng nghĩa Input Action tự `Disable()`. Callback input vẫn có thể chạy ở các cập nhật tương ứng khi ứng dụng xử lý input.

Vì vậy nếu muốn Pause ngăn bắn/nhảy, bạn phải có **quy tắc trạng thái gameplay hoặc Action Map** riêng. Đừng chỉ dựa vào việc di chuyển ngừng do `deltaTime = 0` rồi cho rằng toàn bộ input gameplay đã an toàn.

## 12. Debug và kiểm thử callback

### 12.1. Những công cụ hỗ trợ quan sát

- **Input Debugger** của Input System (trong menu Window/Analysis tùy phiên bản) cho phép xem thiết bị, Control và một số thông tin event.
- **Input Actions Editor** hiển thị Binding, Action Type, Interaction và Processor đã cấu hình.
- **Console** và breakpoint trong handler giúp quan sát `context.phase`, `context.control`, `context.time` và `context.ReadValue<T>()`.
- **Profiler** giúp xem chi phí do callback/GC phát sinh nếu bạn tạo nhiều phân bổ hoặc Log trong đường xử lý input thường xuyên.

Khi debug, ghi Log mỗi `performed` của Move có thể tạo rất nhiều dòng nếu gamepad thay đổi liên tục. Nên dùng HUD/biến đếm như bài thực hành, hoặc chỉ Log khi thật sự cần.

### 12.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không có callback, polling luôn zero | Package/Active Input Handling chưa phù hợp; action chưa `Enable`; binding sai Device/Control. | Kiểm tra Package Manager, Project Settings, Action enabled và đường dẫn Binding. |
| `performed` chỉ gọi một lần khi giữ W | Bình thường với Value action khi không có giá trị mới. | Di chuyển ở `Update` bằng `ReadValue` hoặc giá trị đã cache. |
| Nhảy liên tục khi giữ Space | Code kiểm tra `IsPressed()` rồi gọi nhảy mỗi frame. | Dùng Button `performed` hoặc `WasPressedThisFrame()` cho mỗi lần nhấn. |
| Nhấn Space nhưng chỉ thấy `started` rồi `canceled` | Chưa vượt press point hoặc Interaction `Hold/Tap` bị hủy. | Kiểm tra ngưỡng, Interaction và thời lượng người dùng giữ. |
| `canceled` phát khi tắt Component | `Disable()` hủy action đang in progress. | Không mặc định canceled luôn do người chơi thả nút. |
| EventCube tiếp tục đi sau khi thả phím | Cache không được reset ở `canceled` hoặc `OnDisable`. | Reset vector khi kết thúc interaction/map; xử lý lifecycle rõ ràng. |
| Hai lần bắn sau một lần nhấn | Subscribe `performed` lặp khi bật/tắt hoặc sử dụng Press And Release. | Kiểm tra `+=`/`-=` và cấu hình Interaction. |
| Input UI hoạt động nhưng nhân vật vẫn di chuyển | Gameplay action vẫn enabled hoặc cache Move vẫn còn. | Chuyển Action Map, reset trạng thái và chặn gameplay khi menu mở. |
| Script lỗi khi đọc `ReadValue<Vector2>()` | Action có Control Type/value không tương thích. | Kiểm tra composite, expectedControlType và kiểu T. |
| Đọc Button trong `FixedUpdate` bỏ lỡ nhấn ngắn | Cạnh nhấn không được lưu tới bước fixed. | Lưu yêu cầu từ callback hoặc dùng cơ chế buffering. |
| Callback context lưu vào field hoạt động sai | `CallbackContext` không được bảo đảm hợp lệ sau callback. | Sao chép ngay giá trị cần dùng, không giữ context lâu dài. |
| Local multiplayer điều khiển nhầm nhân vật | Dùng action từ Asset nguồn thay vì phiên PlayerInput đúng người chơi. | Truy cập `playerInput.actions` hoặc hệ Input Manager cho đúng player. |
| Pass Through không có `started/canceled` | Đó là hành vi thường thấy khi không có Interaction đặc biệt. | Xử lý `performed` và reset theo loại Control/ngữ cảnh. |
| Dùng Asset chung, tắt một Component làm tất cả mất input | Nhiều owner cùng gọi `Disable()` trên một action/map. | Giao quyền Enable/Disable cho một Manager/PlayerInput. |

### 12.3. Quy trình chẩn đoán theo thứ tự

1. **Device** có được hệ thống nhận diện? Kiểm tra bàn phím/gamepad trong Input Debugger.
2. **Binding** có trỏ đúng Control, composite đủ thành phần không?
3. **Action** có được Enable, thuộc đúng Action Map đang active không?
4. **Type và Interaction** có đúng ngữ nghĩa mong muốn không?
5. **Handler** có đăng ký một lần, hủy đăng ký khi không dùng không?
6. **Input update mode** và nhịp code đọc `Update/FixedUpdate` có khớp cách buffer sự kiện không?
7. **Gameplay** có áp dụng đúng dữ liệu đã đọc/cache và reset khi đổi Scene, Pause, Disable không?

Thứ tự này giúp tránh sửa sai ở tầng Transform hoặc Rigidbody khi lỗi thực tế là Action không được bật.

## 13. Chọn polling hay callback: ma trận quyết định

| Nhu cầu cụ thể | Lựa chọn thường phù hợp | Vì sao? |
| --- | --- | --- |
| Nhân vật chạy khi giữ WASD/left stick | Poll `Move.ReadValue<Vector2>()` trong `Update`. | Mỗi frame cần một hướng hiện tại; mã đơn giản, trực tiếp. |
| Cùng chuyển động nhưng hệ thống nhận input theo event | `performed/canceled` cache vector, `Update` áp dụng. | Tách đọc input khỏi mô phỏng; tránh hiểu performed là frame tick. |
| Bắn một phát khi nhấn nút | Button `performed` hoặc `WasPressedThisFrame()`. | Nhận một chuyển đổi qua ngưỡng thay vì bắn mỗi frame nút đang giữ. |
| Cường độ trigger phải được cập nhật liên tục | Poll `ReadValue<float>()` hoặc cache Value callbacks. | Giá trị analog có thể giữ nguyên giữa nhiều frame. |
| Nạp lực khi giữ nút | Button + `Hold` Interaction hoặc trạng thái/elapsed time riêng. | Phân biệt bắt đầu, đạt điều kiện và hủy. |
| Nhấn ngắn để xác nhận | Button + `Tap` khi cần đúng thời lượng. | `performed` phản ánh điều kiện Tap, không chỉ actuation bất kỳ. |
| Phản ứng từng biến đổi pointer delta | Pass Through `performed`, nếu đúng cấu hình và ngữ cảnh. | Thích hợp cho luồng thay đổi Control; không mặc định có canceled. |
| Nhập liệu UI trong menu | Action Map UI và Input System UI module. | Tách ngữ cảnh nhập UI khỏi gameplay. |
| Rigidbody nhảy tại bước vật lý | Buffer yêu cầu từ Button callback rồi xử lý ở `FixedUpdate`. | Tránh bỏ lỡ cạnh nhấn giữa các bước fixed. |
| Nhiều người chơi với gamepad riêng | `PlayerInput`/`PlayerInputManager` và action instance đúng người chơi. | Quyền sở hữu thiết bị và Action Map rõ ràng. |

**Quy tắc nhớ nhanh:** polling phù hợp cho **trạng thái hiện tại cần dùng liên tục**; callback phù hợp cho **sự kiện hoặc cập nhật trạng thái khi có thay đổi**. Cả hai đều cần quan tâm Action Type, Interaction, Enable/Disable và lịch update.

## 14. Bài tập tự kiểm tra

Hãy tự giải thích trước khi xem phần đối chiếu. Các bài độc lập, không cộng dồn trạng thái giữa bài.

### Bài 1 — Di chuyển liên tục

Một action `Move` kiểu Value trả `Vector2(0, 1)` khi giữ W. Callback `performed` chỉ phát lúc bắt đầu hoặc khi giá trị thay đổi. Lập trình viên di chuyển nhân vật 0,2 đơn vị trong `performed`.

1. Vì sao nhân vật không chạy liên tục khi giữ W?
2. Viết một cách sửa dựa vào polling trong `Update`.
3. Viết một cách sửa dựa vào cached value từ callback.

### Bài 2 — Ý nghĩa của phase

Người chơi bóp nhẹ trigger analog rồi thả trước khi đạt press point. Trong trường hợp Button action thông thường, bạn có thể thấy những phase nào? Tại sao không nên thực hiện hành động bắn ở `started` nếu quy tắc game là "bóp đủ ngưỡng"?

### Bài 3 — Hold Interaction

Một nút cần được giữ ít nhất **0,5 giây** để mở cửa. Nếu người chơi chỉ giữ 0,2 giây rồi thả, nên chấp nhận mở cửa không? Các callback nào phản ánh bắt đầu và hủy thao tác, và callback nào thường chỉ xuất hiện khi đã giữ đủ lâu?

### Bài 4 — Canceled khi disable

Người chơi đang giữ nút Aim, sau đó mở Pause Menu khiến Action Map Gameplay bị disable. Callback `canceled` chạy. Có thể kết luận người chơi đã thả nút Aim không? Bạn nên reset trạng thái Aim và xử lý menu thế nào?

### Bài 5 — Pass Through

Một action `PointerDelta` kiểu Pass Through, không có Interaction tùy biến, đang được xử lý bằng ba handler `started`, `performed`, `canceled`. Chương trình chỉ reset giá trị khi `canceled`. Rủi ro nằm ở đâu? Bạn sẽ quan sát và xử lý giá trị delta ra sao?

### Bài 6 — Đăng ký trùng

Một Component trong `OnEnable` dùng `jumpAction.performed += Fire;` nhưng bỏ trống `OnDisable`. Component bị bật/tắt ba lần. Một lần nhấn có thể dẫn tới nhiều lời gọi `Fire`. Hãy sửa logic vòng đời và nêu cách kiểm thử.

### Bài 7 — Input và vật lý

Người chơi nhấn Jump rất nhanh, giữa hai bước `FixedUpdate`. Một script chỉ gọi `jumpAction.IsPressed()` trong `FixedUpdate` rồi nhảy nếu true. Vì sao một lần nhấn ngắn có thể bị bỏ lỡ? Viết cách lưu yêu cầu nhảy.

### Bài 8 — Chuyển Action Map

Game có hai Action Map `Gameplay` và `UI`. Khi mở Pause, game dừng `Time.timeScale` nhưng nhân vật vẫn bắn nếu bấm chuột. Nêu hai nguyên nhân có thể và cách khắc phục.

### Bài 9 — Dự án nhiều người chơi

Hai nhân vật có `PlayerInput` riêng. Một script UI dùng `InputActionReference` từ Asset gốc để đọc Move của người chơi 2. Vì sao nó có thể nhận sai dữ liệu? Cần lấy action từ đâu?

### Bài 10 — So sánh lựa chọn

Chọn polling, callback hoặc kết hợp phù hợp cho: (a) chuyển động bằng left stick; (b) bắn từng phát; (c) giữ nút để charge; (d) popup UI chỉ thay đổi khi có xác nhận; (e) Rigidbody nhảy khi nhấn nhanh. Giải thích một câu cho mỗi lựa chọn.

### Tự đối chiếu

1. **Bài 1:** `performed` không phải Update tick. Poll trong `Update` bằng `move.ReadValue<Vector2>()` rồi nhân tốc độ với `Time.deltaTime`; hoặc cache vector ở `performed`, đặt zero ở `canceled`, sử dụng cache trong `Update`.
2. **Bài 2:** Có thể có `started` rồi `canceled` mà không performed nếu actuation không đạt điều kiện. Bắn ở `started` sẽ kích hoạt quá sớm.
3. **Bài 3:** Không mở cửa với 0,2 giây nếu yêu cầu là 0,5 giây; `started` báo bắt đầu, `canceled` báo hủy do thả sớm, `performed` thường báo đã đạt điều kiện Hold.
4. **Bài 4:** Không thể kết luận người chơi đã thả Aim; `Disable` cũng có thể phát canceled. Reset trạng thái gameplay, chuyển sang UI Map và khôi phục khi Resume theo quyền sở hữu Input Manager/PlayerInput.
5. **Bài 5:** Pass Through thường chỉ performed; không thể dựa vào canceled để reset. Phải xử lý thay đổi/giá trị mặc định của Control và ngữ cảnh action, hoặc chủ động reset cache khi đổi map/tắt Component.
6. **Bài 6:** Bổ sung `jumpAction.performed -= Fire;` ở `OnDisable` và thống nhất quyền sở hữu bật/tắt action. Kiểm thử nhiều chu kỳ bật/tắt, một lần nhấn chỉ tạo một hành động.
7. **Bài 7:** `IsPressed` chỉ phản ánh trạng thái hiện tại, nên một cạnh nhấn nhanh có thể qua đi trước bước fixed. Callback performed lưu `jumpRequested = true`; `FixedUpdate` tiêu thụ và đặt lại false khi xử lý.
8. **Bài 8:** `timeScale = 0` không tự disable InputAction, hoặc callback Fire thiếu kiểm tra trạng thái Pause. Chuyển Action Map/disable Gameplay theo chính sách rõ ràng, chặn logic bắn và reset state.
9. **Bài 9:** `PlayerInput` có thể dùng phiên action riêng theo từng người chơi; reference của Asset nguồn không đồng nghĩa action của Player 2. Lấy đúng instance từ `playerInput.actions` của người chơi 2 hoặc API Input Manager tương ứng.
10. **Bài 10:** (a) Poll hoặc cache Value vector rồi áp dụng mỗi frame; (b) Button performed/cạnh nhấn; (c) Hold Interaction + callbacks/đo thời gian; (d) callback theo sự kiện xác nhận; (e) callback nhận cạnh nhấn rồi buffer yêu cầu tới FixedUpdate.

## 15. Checklist trước khi tích hợp hệ thống nhập liệu

- [ ] Đã cài và cấu hình **Unity Input System**, không vô tình dùng API Legacy Input Manager trong mô hình mới.
- [ ] Mỗi action có Action Type, Control Type, Binding và Interaction phù hợp.
- [ ] Code phân biệt **giá trị hiện tại** (`ReadValue<T>()`) với **thời điểm interaction đạt điều kiện** (`performed`).
- [ ] Logic chuyển động liên tục không phụ thuộc số lần callback `performed` được gọi.
- [ ] Hành động một lần khi nhấn không bị thực hiện mỗi frame chỉ vì `IsPressed()` true.
- [ ] Không suy ra mọi action đều có đầy đủ `started/performed/canceled`, đặc biệt Pass Through.
- [ ] Callback không giữ `CallbackContext` để đọc sau khi handler kết thúc.
- [ ] Giá trị cache được reset khi action canceled, disable hoặc chuyển Action Map phù hợp.
- [ ] Mọi `+=` có `-=` đối xứng; chỉ một nơi sở hữu trách nhiệm Enable/Disable action chung.
- [ ] Action do script tự tạo được Dispose khi kết thúc vòng đời; action thuộc Asset/PlayerInput không bị một consumer tùy tiện Dispose.
- [ ] Input cho Rigidbody/cạnh nhấn có cơ chế buffer để không bỏ lỡ giữa các bước FixedUpdate.
- [ ] Ngữ cảnh UI/Gameplay và hành vi Pause được kiểm thử, kể cả khi `timeScale = 0`.
- [ ] Bàn phím, gamepad và thiết bị đích đã được thử với Binding/Control Scheme phù hợp.
- [ ] Console/Profiler không có callback lặp, spam Log hay cấp phát không cần thiết trong đường input thường xuyên.

## 16. Ghi nhớ

**`ReadValue<T>()`** trả lời câu hỏi **“input hiện có giá trị gì?”**; **`started`, `performed`, `canceled`** trả lời câu hỏi **“action hoặc interaction đang chuyển qua trạng thái nào?”**. Chúng khác nhau cả về **ý nghĩa** lẫn **nhịp cập nhật**.

Với chuyển động liên tục, hãy polling trong `Update` hoặc **cache vector từ callbacks rồi di chuyển mỗi frame**. Với hành động cần nhận một lần nhấn, dùng `Button.performed` hoặc API cạnh nhấn phù hợp. Với giữ/nhấn ngắn, kiểm tra Interaction `Hold`/`Tap`/`Press`. Với Input System hoạt động qua Scene, GameObject và Prefab, hãy kiểm soát Action Map, quyền Enable/Disable, việc hủy đăng ký và dữ liệu cache khi chuyển ngữ cảnh.

Khi người học hiểu rõ **Action Type**, **Interaction** và **vòng đời InputAction**, họ có thể thiết kế điều khiển nhất quán trên bàn phím, tay cầm và thiết bị di động, tránh lặp hành động và bỏ lỡ input, đồng thời tích hợp an toàn với vật lý, giao diện, âm thanh và các hệ thống gameplay trong Unity.
