# Xử lý tăng tốc, giảm tốc, nhảy, dốc và bậc thang trong Unity

> **Chương:** Nhân vật và camera  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành game bằng Unity; xây dựng scene, GameObject, prefab, script C# và `MonoBehaviour`; phối hợp chuyển động nhân vật với vật lý 3D, camera, animation, âm thanh và hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vận tốc mong muốn, vận tốc hiện tại, **gia tốc** và **giảm tốc** khi người chơi thay đổi input.
2. Xây dựng bộ điều khiển `CharacterController` có di chuyển mượt, lực nhảy tự tính, **coyote time** và **jump buffer**.
3. Cấu hình `slopeLimit`, `stepOffset`, `skinWidth` và hình capsule để nhân vật xử lý dốc, mép sàn và bậc thang hợp lý.
4. Phân biệt trạng thái **grounded**, tiếp xúc bề mặt dốc và va chạm tường; biết vì sao chỉ một phép raycast chưa đủ trong mọi trường hợp.
5. Phối hợp di chuyển nhân vật với camera qua `LateUpdate`, và lựa chọn `CharacterController` hay `Rigidbody` theo yêu cầu gameplay.
6. Thiết kế bài thử có số liệu, xác nhận không có nhảy lặp, xuyên vật hoặc giật khung hình trên thiết bị phát hành.

## 1. Chuyển động “có cảm giác” bắt đầu từ yêu cầu gameplay

Một nhân vật 3D có thể nhận cùng ý định `Move` từ WASD, tay cầm hoặc cần ảo. Input thường là `Vector2` trong khoảng -1 đến 1, nhưng **không nên coi input là khoảng dịch chuyển trực tiếp**.

```text
Keyboard / Gamepad / Touch
          |
          v
Move Vector2 + Jump Request
          |
          v
Character Motor
├── Hướng và tốc độ mong muốn
├── Gia tốc / giảm tốc / điều khiển trên không
├── Nhảy / trọng lực / kiểm tra chạm đất
└── Dốc / bậc thang / va chạm
          |
          v
CharacterController.Move
          |
          +--> Transform nhân vật
          +--> Animator và VFX theo trạng thái
          +--> Camera theo dõi trong LateUpdate
```

Ví dụ thiết kế: nhân vật chạy tối đa `5 m/s`; không lập tức đạt 5 m/s mà tăng dần, có thể dừng nhanh hơn khi nhả cần; nhảy cao khoảng `1,2 m`; vượt bậc `0,3 m` và leo dốc tối đa khoảng `45°`. Các số này là **giả định thực hành**, không phải cấu hình Unity bắt buộc.

**Định nghĩa rõ đơn vị:** khi dự án dùng quy ước `1 Unity unit ≈ 1 mét`, tốc độ tính bằng unit/giây, gia tốc bằng unit/giây². Dùng nhất quán cùng quy ước cho mesh, collider và gravity.

## 2. Chọn nền tảng chuyển động: CharacterController hay Rigidbody?

| Tiêu chí | `CharacterController` | `Rigidbody` động |
| --- | --- | --- |
| Ý định chính | Nhân vật được game điều khiển trực tiếp, cần đi dốc và vượt bậc theo luật rõ. | Nhân vật được mô phỏng bằng lực, quán tính, tương tác vật lý và va chạm động. |
| Di chuyển | Gọi `CharacterController.Move`; code tự tính hướng, nhảy và gravity. | Dùng API vận tốc/lực/`MovePosition` tùy thiết kế vật lý. |
| Gravity tự động | **Không.** `Move` không tự áp trọng lực. | Có nếu là Rigidbody động và bật gravity. |
| Dốc và bậc thang | Có `slopeLimit` và `stepOffset` để cấu hình khả năng di chuyển. | Không có bộ xử lý bậc kiểu CharacterController mặc định; phải thiết kế riêng. |
| Đẩy vật khác | Không tự tạo phản ứng khối lượng như Rigidbody động; cần logic đẩy nếu gameplay yêu cầu. | Có tương tác động lực học qua solver. |
| Nhịp cập nhật thông dụng | `Update` với `Time.deltaTime` cho một lần `Move`/frame. | `FixedUpdate` cho tác động vật lý, input được thu ở `Update`/callback. |

**Không thêm một Rigidbody động vào cùng root rồi để cả Rigidbody và CharacterController cùng điều khiển vị trí.** Hai cơ chế tranh quyền kiểm soát dễ tạo rung, xuyên vật hoặc kết quả khó dự đoán. Bài này dùng **CharacterController 3D** để tập trung vào tăng/giảm tốc, dốc và bậc. Phần 9 nêu khi nào chuyển sang mô hình Rigidbody.

## 3. Gia tốc và giảm tốc theo thời gian

### 3.1. Từ input đến vận tốc mục tiêu

Trong game 3D, input `(x, y)` thường được đổi thành một vector di chuyển trên mặt phẳng **XZ**:

```csharp
Vector3 requestedDirection =
    new Vector3(input.x, 0f, input.y);

requestedDirection = Vector3.ClampMagnitude(
    requestedDirection, 1f);

Vector3 targetVelocity = requestedDirection * maxSpeed;
```

Việc giới hạn độ dài vector ngăn nhân vật chạy nhanh hơn khi cùng nhấn hai hướng chéo. Với cần analog, độ lớn nhỏ hơn 1 có thể được giữ lại để nhân vật đi chậm hơn khi chỉ gạt nhẹ.

Nếu game dùng camera nhìn xoay, hãy chuyển hướng từ **không gian camera** về mặt phẳng XZ: chiếu `camera.forward` và `camera.right` xuống mặt phẳng ngang, chuẩn hóa rồi tổng hợp từ input. Đừng lấy trực tiếp `camera.forward` có thành phần Y làm nhân vật đi lên không trung khi camera cúi/ngẩng.

### 3.2. MoveTowards tạo gia tốc hữu hạn

`Vector3.MoveTowards(current, target, maxDistanceDelta)` tiến dần đến vận tốc đích với mức thay đổi tối đa mỗi lần:

```csharp
float rate = hasInput ? acceleration : deceleration;
currentVelocity = Vector3.MoveTowards(
    currentVelocity,
    targetVelocity,
    rate * Time.deltaTime);
```

Ví dụ `maxSpeed = 5`, `acceleration = 18`, `deceleration = 24`:

| Chỉ số lý tưởng, mặt phẳng và không va chạm | Phép tính | Kết quả gần đúng |
| --- | --- | --- |
| Thời gian từ đứng yên đến 5 unit/s | `5 / 18` | **0,278 s** |
| Thời gian từ 5 unit/s về 0 | `5 / 24` | **0,208 s** |
| Quãng đường dừng ở giảm tốc không đổi | `5² / (2 × 24)` | **0,521 unit** |

Đây là tính toán liên tục lý tưởng. Trong game, cập nhật theo frame rời rạc, collider, độ dốc và thay đổi input làm kết quả thực khác đôi chút. **Tốc độ** ảnh hưởng khoảng cách đi được mỗi giây; **gia tốc/giảm tốc** quyết định cảm giác nặng, trượt hoặc dừng gọn.

### 3.3. Điều khiển khi đang trên không

Trong nhiều game platformer, người chơi chỉ có thể điều chỉnh hướng một phần khi đang nhảy. Có thể dùng `airAcceleration` nhỏ hơn `groundAcceleration` để giữ quán tính ngang nhưng vẫn cho sửa hướng:

| Thông số demo | Giá trị | Cảm giác |
| --- | ---: | --- |
| `maxSpeed` | 5 unit/s | Tốc độ chạy thông thường. |
| `groundAcceleration` | 18 unit/s² | Tăng tốc rõ nhưng không tức thời. |
| `groundDeceleration` | 24 unit/s² | Nhả nút thì dừng tương đối nhanh. |
| `airAcceleration` | 7 unit/s² | Có quyền điều chỉnh trên không nhưng không đổi hướng tức khắc. |

Nếu gameplay đòi “đã nhảy thì không đổi hướng”, giảm `airAcceleration` gần 0; nếu muốn arcade phản hồi nhanh, tăng gần gia tốc mặt đất. Không có một giá trị chuẩn cho mọi thể loại.

## 4. Nhảy: trọng lực, coyote time và jump buffer

### 4.1. Tự tính vận tốc nhảy cho CharacterController

`CharacterController.Move` chỉ nhận **độ dời**, không tự sinh trọng lực. Với độ lớn trọng lực `g > 0` và chiều cao nhảy mong muốn `h`, vận tốc hướng lên ban đầu theo mô hình lý tưởng là:

\[
v_{\text{jump}} = \sqrt{2gh}
\]

Nếu `g = 25 unit/s²` và `h = 1,2 unit`:

\[
v_{\text{jump}} = \sqrt{2 \times 25 \times 1,2}
\approx 7,75\ \text{unit/s}
\]

Mỗi frame, cập nhật vận tốc đứng `verticalSpeed -= g × deltaTime`, sau đó chuyển thành độ dời `verticalSpeed × deltaTime`. Va chạm trần, dốc và cách tích phân làm chiều cao thực có thể lệch khỏi giá trị lý tưởng; phải test trong scene.

### 4.2. Hai kỹ thuật cải thiện cảm giác

**Coyote time:** người chơi vẫn được phép nhảy trong một khoảng ngắn, ví dụ `0,10 s` sau khi vừa rời mép sàn. Điều này tránh cảm giác “nhấn đúng lúc nhưng hụt” do timing giữa input và va chạm.

**Jump buffer:** nhận trước lệnh nhảy trong thời gian ngắn, ví dụ `0,12 s` khi nhân vật chuẩn bị chạm đất. Nếu tiếp đất trong thời hạn buffer, game có thể thực hiện nhảy ngay sau đó.

```text
Rời mép sàn             Chạm đất
    |                       |
    |--- coyote window ---| | <--- jump buffer đã ghi
    |   nhảy vẫn được phép  |      sẽ được thử khi đủ guard

Jump request -> kiểm tra grounded/coyote
             -> nếu chưa được, giữ trong buffer giới hạn
             -> không tự cho double jump nếu chưa rearm
```

Hai cơ chế phải có điều kiện chống **double jump ngoài ý muốn**. Khi đã dùng một cú nhảy, không được cho coyote timer cũ tiếp tục cấp quyền thêm cú nữa trong cùng lượt bay. Khi nhân vật thực sự hạ cánh, hệ thống mới cho phép nhảy tiếp.

### 4.3. Grounded không đơn giản là “Y == 0”

`CharacterController.isGrounded` phản ánh việc controller có chạm phía dưới trong **lần `Move` gần nhất**. Nó không phải phép kiểm tra liên tục độc lập với mọi chuyển động. Vì vậy:

- Dùng trạng thái từ lần Move trước để quyết định đầu frame, rồi xem `CollisionFlags.Below` của lần Move hiện tại.
- Khi đã chạm đất và đang rơi, giữ một **vận tốc xuống nhỏ** để controller bám mặt sàn; không đặt vận tốc lớn làm gây hiện tượng trôi/giật.
- Không coi chạm vách tường là grounded; kiểm tra mặt đất riêng khi cần xử lý dốc, mép sàn hoặc moving platform.
- Để thêm coyote/buffer, phân biệt **đã thực hiện cú nhảy** với **đã chạm đất trở lại**.

## 5. Ví dụ Unity C#: motor tăng/giảm tốc, nhảy và bám sàn

Tạo file **`CharacterMotor3D.cs`**, gắn lên root nhân vật có `CharacterController`. Mã tập trung vào một nhân vật ở scale `(1,1,1)`, root thẳng đứng, di chuyển trên mặt phẳng XZ và một controller `Move` mỗi `Update`.

```csharp
using UnityEngine;

[RequireComponent(typeof(CharacterController))]
public sealed class CharacterMotor3D : MonoBehaviour
{
    [Header("Direction")]
    [SerializeField] private Transform cameraReference;

    [Header("Horizontal Motion")]
    [SerializeField, Min(0f)] private float maxSpeed = 5f;
    [SerializeField, Min(0f)] private float groundAcceleration = 18f;
    [SerializeField, Min(0f)] private float groundDeceleration = 24f;
    [SerializeField, Min(0f)] private float airAcceleration = 7f;

    [Header("Jump & Gravity")]
    [SerializeField, Min(0.01f)] private float gravity = 25f;
    [SerializeField, Min(0.01f)] private float jumpHeight = 1.2f;
    [SerializeField, Min(0f)] private float coyoteSeconds = 0.10f;
    [SerializeField, Min(0.01f)] private float jumpBufferSeconds = 0.12f;
    [SerializeField, Min(0f)] private float groundStickSpeed = 2f;

    private CharacterController controller;
    private Vector2 moveInput;
    private Vector3 planarVelocity;
    private float verticalSpeed;
    private float coyoteLeft;
    private float jumpBufferLeft;
    private float normalStepOffset;

    // Một cú nhảy đã được dùng; chỉ rearm sau khi bay và chạm đất.
    private bool jumpConsumed;
    private bool leftGroundSinceJump;

    public Vector3 PlanarVelocity => planarVelocity;
    public bool Grounded => controller != null && controller.isGrounded;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
        normalStepOffset = controller.stepOffset;
    }

    // Input adapter gọi mỗi lần có giá trị Move mới hoặc mỗi frame.
    public void SetMoveInput(Vector2 value)
    {
        moveInput = Vector2.ClampMagnitude(value, 1f);
    }

    // Input adapter gọi khi có sự kiện bấm Jump (không gọi khi giữ).
    public void RequestJump()
    {
        jumpBufferLeft = jumpBufferSeconds;
    }

    public void ClearInput()
    {
        moveInput = Vector2.zero;
        jumpBufferLeft = 0f;
    }

    private void OnDisable()
    {
        ClearInput();
    }

    private void Update()
    {
        float dt = Time.deltaTime;
        if (dt <= 0f) return;

        // isGrounded thuộc lần Move trước, không phải một phép dò mới.
        bool wasGrounded = controller.isGrounded;

        if (wasGrounded && !jumpConsumed)
            coyoteLeft = coyoteSeconds;
        else
            coyoteLeft = Mathf.Max(0f, coyoteLeft - dt);

        jumpBufferLeft = Mathf.Max(0f, jumpBufferLeft - dt);

        Vector3 direction = GetPlanarDirection();
        Vector3 targetVelocity = direction * maxSpeed;
        float acceleration = wasGrounded
            ? (direction.sqrMagnitude > 0.0001f
                ? groundAcceleration : groundDeceleration)
            : airAcceleration;

        planarVelocity = Vector3.MoveTowards(
            planarVelocity, targetVelocity, acceleration * dt);

        if (wasGrounded && verticalSpeed < 0f)
            verticalSpeed = -groundStickSpeed;

        bool doJump = !jumpConsumed
            && jumpBufferLeft > 0f
            && coyoteLeft > 0f;

        if (doJump)
        {
            verticalSpeed = Mathf.Sqrt(2f * gravity * jumpHeight);
            jumpBufferLeft = 0f;
            coyoteLeft = 0f;
            jumpConsumed = true;
            leftGroundSinceJump = false;
        }

        // CharacterController.Move không tự áp dụng gravity.
        verticalSpeed -= gravity * dt;

        // Tránh cố vượt bậc ngay trong lúc bật nhảy/đang rơi.
        controller.stepOffset =
            (wasGrounded && !doJump) ? normalStepOffset : 0f;

        Vector3 displacement =
            (planarVelocity + Vector3.up * verticalSpeed) * dt;

        CollisionFlags hits = controller.Move(displacement);
        bool nowGrounded = (hits & CollisionFlags.Below) != 0;

        if (jumpConsumed && !nowGrounded)
            leftGroundSinceJump = true;

        if (jumpConsumed && leftGroundSinceJump && nowGrounded)
        {
            jumpConsumed = false;
            leftGroundSinceJump = false;
        }

        if (nowGrounded && verticalSpeed < 0f)
            verticalSpeed = -groundStickSpeed;

        // Đụng trần: loại bỏ vận tốc hướng lên còn lại.
        if ((hits & CollisionFlags.Above) != 0 && verticalSpeed > 0f)
            verticalSpeed = 0f;
    }

    private Vector3 GetPlanarDirection()
    {
        if (cameraReference == null)
            return new Vector3(moveInput.x, 0f, moveInput.y);

        Vector3 forward = cameraReference.forward;
        Vector3 right = cameraReference.right;
        forward.y = 0f;
        right.y = 0f;

        // Camera gần như nhìn thẳng xuống: có hướng dự phòng.
        if (forward.sqrMagnitude < 0.0001f
            || right.sqrMagnitude < 0.0001f)
            return new Vector3(moveInput.x, 0f, moveInput.y);

        forward.Normalize();
        right.Normalize();

        return Vector3.ClampMagnitude(
            right * moveInput.x + forward * moveInput.y, 1f);
    }
}
```

### 5.1. Ý nghĩa của các quyết định

| Quyết định | Mục đích | Giới hạn |
| --- | --- | --- |
| `Vector3.MoveTowards` | Giữ tốc độ thay đổi có giới hạn, dễ cân bằng. | Không thay thế mô phỏng lực/quán tính của Rigidbody động. |
| `airAcceleration` riêng | Cho cảm giác điều khiển trên không khác mặt đất. | Chưa xử lý dash, wall jump hay leo trèo. |
| `coyoteLeft`, `jumpBufferLeft` | Giảm cảm giác trễ input ở mép sàn/tiếp đất. | Buffer chỉ áp dụng khi vẫn còn thời hạn và guard cho phép. |
| `jumpConsumed` | Chặn một cú nhảy kích hoạt lại trước khi đã bay và hạ cánh. | Chỉ là **một** cơ chế nhảy; double jump cần luật riêng. |
| `Move` đúng một lần trong `Update` | Có trạng thái va chạm cuối frame dễ theo dõi. | Nếu script khác cũng gọi Move, giả định về `isGrounded` phải xem lại. |
| `stepOffset = 0` khi bay | Hạn chế xử lý bước lên bậc khi nhân vật ở trên không. | Không giải quyết mọi va chạm phức tạp ở mép bậc. |
| `CollisionFlags.Below/Above` | Cập nhật grounded và phản ứng khi chạm trần. | Không cung cấp đầy đủ mặt phẳng/độ dốc tiếp xúc. |

**Lưu ý về jump buffer:** ví dụ xử lý yêu cầu nhảy đang được giữ trước lần `Move` tiếp theo. Khi nhân vật tiếp đất trong lần Move này, lệnh nhảy trong buffer sẽ được xem xét ở **frame tiếp theo**. Nếu thiết kế đòi jump đúng tick vừa hạ cánh, cần mô hình trạng thái/di chuyển phức tạp hơn; không cố gọi `Move` nhiều lần tùy tiện để “sửa” độ trễ một frame.

**Lưu ý về hạ cánh:** ví dụ đặt lại quyền nhảy sau khi bộ điều khiển ghi nhận đã rời mặt đất rồi tiếp đất. Những tình huống đặc biệt như đầu chạm trần rất thấp, nền chuyển động mạnh hoặc nhân vật bị dịch chuyển đột ngột cần luật reset state bổ sung.

### 5.2. Input adapter đơn giản để chạy thử

Tạo file **`KeyboardMotorDemoInput.cs`** trên cùng GameObject với motor:

```csharp
using UnityEngine;

[RequireComponent(typeof(CharacterMotor3D))]
public sealed class KeyboardMotorDemoInput : MonoBehaviour
{
    private CharacterMotor3D motor;

    private void Awake()
    {
        motor = GetComponent<CharacterMotor3D>();
    }

    private void Update()
    {
        Vector2 move = new Vector2(
            Input.GetAxisRaw("Horizontal"),
            Input.GetAxisRaw("Vertical"));

        motor.SetMoveInput(move);

        if (Input.GetButtonDown("Jump"))
            motor.RequestJump();
    }

    private void OnDisable()
    {
        if (motor != null) motor.ClearInput();
    }
}
```

Script này dùng **Legacy Input Manager** với các trục `Horizontal`, `Vertical` và nút `Jump` (thường là Space trong cấu hình mẫu). Chạy được khi **Active Input Handling** hỗ trợ Input Manager cũ; nếu dự án chỉ dùng **Input System Package (New)**, hãy dùng callback `PlayerInput`/Input Actions để gọi `SetMoveInput(Vector2)` và `RequestJump()`, **không** giữ song song hai bộ xử lý input.

Vì hai component đều có `Update`, Unity không mặc định bảo đảm input adapter luôn chạy trước motor trong cùng frame. Một sự kiện mới có thể được motor tiêu thụ ở frame kế tiếp. Trong sản phẩm, có thể dùng **một điểm điều phối input–motor**, hoặc lưu input trong callback rồi xử lý ở một bước rõ ràng; không nên dựa vào thứ tự `Update` tình cờ.

### 5.3. Reset khi pause, chết hoặc respawn

Khi game chuyển sang Pause/Dead, controller phải dừng nhận ý định mới và gọi `ClearInput()` để không tiếp tục chạy bằng input cũ. `Time.timeScale = 0` có thể khiến `deltaTime = 0` nhưng **không phải** cơ chế hủy toàn bộ event hay reset state.

Khi respawn, ngoài xóa input phải reset **planarVelocity, verticalSpeed, coyote timer, jump buffer và jumpConsumed** theo chính sách của game; đồng thời đặt lại transform qua một quy trình có kiểm soát va chạm. Nếu teleport character controller tới vị trí mới, hãy đảm bảo điểm spawn không chồng collider và đồng bộ trạng thái grounded ở bước Move tiếp theo. Đừng mặc định `Awake` chạy lại khi lấy nhân vật từ object pool.

## 6. Dốc và bậc thang: luật của CharacterController

### 6.1. Cấu hình hình capsule

Một nhân vật cao khoảng **1,8 unit** có thể bắt đầu với cấu hình:

| Thuộc tính CharacterController | Giá trị tham khảo | Ý nghĩa |
| --- | ---: | --- |
| `Height` | 1,8 | Chiều cao capsule. |
| `Radius` | 0,35 | Bán kính thân; ảnh hưởng khoảng hở và va chạm tường. |
| `Center` | `(0, 0,9, 0)` | Khi root ở ngang bàn chân, capsule có đáy gần `y = 0`. |
| `Slope Limit` | 45° | Giới hạn góc dốc có thể đi lên theo cơ chế controller. |
| `Step Offset` | 0,3 | Độ cao bậc mà controller có thể thử bước lên. |
| `Skin Width` | 0,04 | Độ đệm tiếp xúc để giảm kẹt/rung. |
| `Min Move Distance` | 0 | Không bỏ qua những bước Move nhỏ chỉ do ngưỡng này. |

Các số là **điểm bắt đầu để thử**, không phải bảo đảm character vượt mọi bậc cao 0,3 hoặc đứng vững trên mọi dốc dưới 45°. Độ rộng bậc, hình capsule, tốc độ, hướng tiếp cận, khoảng trống phía trên, collider và timestep còn ảnh hưởng.

`Skin Width` không nên đặt quá nhỏ chỉ vì muốn hình va chạm “khít” với mesh. Skin quá nhỏ có thể gây kẹt/rung do sai số tiếp xúc. Nên giữ cấu hình tỷ lệ hợp lý với radius, sau đó thử trong scene thực.

### 6.2. Slope Limit không tự tạo “trượt dốc có vật lý”

`slopeLimit` là giới hạn **khả năng đi lên** mặt dốc theo cơ chế CharacterController. Nó không đồng nghĩa game sẽ tự có một hiệu ứng trượt chân chân thực trên mọi dốc vượt giới hạn. Tùy controller và cách gọi `Move`, nhân vật có thể dừng, va chạm, trôi nhẹ hoặc đứng ở rìa.

Nếu gameplay yêu cầu trượt trên dốc quá đứng, bạn cần một luật riêng, ví dụ:

1. Dò mặt đất gần chân và lấy **normal** của bề mặt.
2. Tính góc giữa normal và `Vector3.up`.
3. Nếu góc vượt giới hạn trượt, tính hướng xuống dốc bằng cách **chiếu vector gravity lên mặt phẳng**.
4. Áp chuyển động trượt có tốc độ/gia tốc giới hạn, đồng thời xử lý grounded, mép dốc và va chạm.

```csharp
// Minh họa toán học khi đã có hit.normal hợp lệ:
float slopeAngle = Vector3.Angle(
    hit.normal, Vector3.up);

Vector3 downhill = Vector3.ProjectOnPlane(
    Vector3.down, hit.normal).normalized;

// Chỉ trượt nếu hit là mặt đất cần xử lý và
// slopeAngle vượt ngưỡng theo luật gameplay.
```

Đừng áp `downhill` cho mọi raycast trúng collider: có thể đó là tường, cạnh bậc hoặc sàn bên dưới một khoảng xa. Cần lọc layer, khoảng cách, state grounded và ngưỡng góc; với mặt phẳng gần đứng, luật trượt có thể phải khác hoàn toàn.

### 6.3. Đo góc dốc để chẩn đoán

Trong một scene thử, bạn có thể dùng phép raycast từ gần tâm capsule hướng xuống để xem normal/góc dốc. Đoạn sau **chỉ chẩn đoán**, không dùng một raycast làm ground detector tuyệt đối:

```csharp
using UnityEngine;

[RequireComponent(typeof(CharacterController))]
public sealed class GroundSlopeDiagnostic : MonoBehaviour
{
    [SerializeField] private LayerMask groundLayers = ~0;
    [SerializeField, Min(0f)] private float extraDistance = 0.2f;

    private CharacterController controller;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
    }

    public bool TryGetSlopeAngle(out float angleDegrees)
    {
        angleDegrees = 0f;

        Vector3 origin =
            transform.TransformPoint(controller.center);
        float length =
            controller.height * 0.5f + extraDistance;

        if (!Physics.Raycast(
                origin,
                Vector3.down,
                out RaycastHit hit,
                length,
                groundLayers,
                QueryTriggerInteraction.Ignore))
            return false;

        angleDegrees = Vector3.Angle(hit.normal, Vector3.up);
        return true;
    }
}
```

Gán `groundLayers` chỉ gồm các lớp mặt đất mong muốn, loại trừ Player và trigger. Một ray từ tâm **có thể trượt khỏi mép sàn hoặc không biểu diễn đúng vùng chân capsule**, đặc biệt trên bậc thang và dốc gãy. Khi cần ground classification phục vụ gameplay, có thể kết hợp `CollisionFlags`, `OnControllerColliderHit`, sphere cast/đa điểm dò và trạng thái ở các fixed/update step tùy controller. Mỗi phương pháp đều có ngưỡng/sai số; hãy kiểm tra trực quan với Gizmos/Physics Debugger.

### 6.4. Step Offset không phải cơ chế leo tường

`stepOffset` hỗ trợ vượt **một bậc nhỏ** khi controller tiến tới phù hợp với địa hình và khoảng trống. Nếu đặt quá lớn, nhân vật có thể vượt vật cản ngoài ý định; nếu quá nhỏ, nhân vật mắc ở mép bậc thấp hoặc khe nối giữa mesh.

Trong motor ở phần 5, `stepOffset` chỉ được giữ khi đã grounded và không bắt đầu nhảy. Khi ở trên không, đặt về 0 nhằm tránh bước lên bậc trong trạng thái bay. Đây là một **quy tắc thiết kế**, không phải yêu cầu bắt buộc của API; game có cơ chế mantle, wall-climb hoặc ledge-grab cần xử lý riêng.

Để xác định một bậc có vượt được không, cần xem cả:

- **Chiều cao đứng** tương đối với đáy capsule.
- **Chiều rộng và mép** bậc; bậc quá mỏng hoặc lồi có thể va chạm khác.
- **Khoảng trống phía trên**, vì capsule cần đủ chỗ cho toàn thân.
- **Hướng tiếp cận, tốc độ, va chạm cạnh bậc** và collision layer.
- **Độ dốc tại mặt tiếp theo**: vừa vượt bậc nhưng gặp dốc quá đứng có thể vẫn bị chặn.

## 7. Dựng scene kiểm thử có số liệu

Tạo scene `CharacterTraversalTrial`, giữ các bề mặt test thành những **làn riêng** để tránh kết quả của bề mặt trước ảnh hưởng bề mặt sau.

```text
CharacterTraversalTrial
├── FlatGround                    (BoxCollider; không Rigidbody)
├── AccelerationLane              (đường thẳng dài)
├── Slopes
│   ├── Ramp_20deg
│   ├── Ramp_35deg
│   └── Ramp_55deg
├── Steps
│   ├── Step_015                  (cao 0,15 unit)
│   ├── Step_028                  (cao 0,28 unit)
│   └── Step_045                  (cao 0,45 unit)
├── JumpGap                       (hố có bề rộng đo được)
├── PlayerRoot
│   ├── CharacterController
│   ├── CharacterMotor3D
│   ├── KeyboardMotorDemoInput
│   └── VisualRoot
└── FollowCamera
```

**Cấu hình gợi ý:** PlayerRoot có scale `(1,1,1)`, controller height 1,8, radius 0,35, center Y 0,9, slopeLimit 45°, stepOffset 0,3. Các ramp 20°/35°/55° phải có collider khớp bề mặt thực, không chỉ xoay model hiển thị. Các bậc thử đặt cách nhau đủ xa để không vô tình tạo một cầu thang nối tiếp khác với việc kiểm tra **từng bậc đơn lẻ**.

### 7.1. Câu hỏi quan sát có tiêu chí

| Test | Thao tác | Điều kiện đạt |
| --- | --- | --- |
| Tăng tốc | Trên sàn phẳng, giữ Move từ đứng yên. | Vận tốc ngang tăng dần, không vọt lên tốc độ tối đa ngay frame đầu. |
| Giảm tốc | Đang chạy 5 unit/s rồi thả input. | Dừng ổn định, không trôi vô hạn hoặc đảo hướng bất thường. |
| Nhảy tại chỗ | Nhấn Jump khi grounded. | Lên rồi hạ xuống, chạm đất trở lại; không nhảy kép vô ý. |
| Coyote | Bước khỏi mép rồi nhấn Jump rất sớm. | Nhảy trong cửa sổ đã định; quá hạn thì không được. |
| Jump buffer | Nhấn Jump ngay trước lúc tiếp đất. | Nhảy theo buffer nếu đến kịp; không tự nhảy khi yêu cầu đã hết hạn. |
| Dốc 20° và 35° | Tiến lên, tiến xuống và đổi hướng. | Di chuyển theo luật, không nảy mạnh hoặc kẹt bất thường. |
| Dốc 55° | Cố đi lên với slopeLimit 45°. | Không leo lên được theo luật; nếu yêu cầu trượt, phải có logic riêng. |
| Bậc 0,15 / 0,28 / 0,45 | Tiến thẳng tới từng bậc. | Các bậc thấp có thể vượt khi hợp hình học; bậc cao hơn ngưỡng không tự trèo. |
| Nhảy đụng trần | Thử dưới trần thấp rồi Jump. | Dừng vận tốc lên sau va trần, không xuyên/nhảy lặp. |
| Pause / respawn | Giữ Move, pause, respawn/restart. | Xóa input/tốc độ theo state, không tiếp tục tự chạy sau resume. |

**Không coi việc vượt đúng bậc 0,28 là cam kết tự động từ stepOffset 0,3.** Test phụ thuộc hình học và collider, nên phải ghi kết quả thực. Nếu không đạt, nhìn collision gizmos và điều kiện bước trước khi tăng offset.

## 8. Camera và animation đi cùng chuyển động

### 8.1. Camera follow sau khi nhân vật di chuyển

Với `CharacterController.Move` được gọi trong `Update`, một camera thông thường có thể đọc Transform nhân vật ở `LateUpdate` để giảm trường hợp camera đi theo **vị trí của frame trước**.

Tạo file **`SimpleFollowCamera.cs`** và gắn lên Camera:

```csharp
using UnityEngine;

public sealed class SimpleFollowCamera : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector3 offset =
        new Vector3(0f, 3f, -5f);
    [SerializeField, Min(0.01f)] private float smoothTime = 0.12f;

    private Vector3 followVelocity;

    private void LateUpdate()
    {
        if (target == null) return;

        Vector3 desiredPosition = target.position + offset;
        transform.position = Vector3.SmoothDamp(
            transform.position,
            desiredPosition,
            ref followVelocity,
            smoothTime);

        transform.LookAt(target.position + Vector3.up * 1.2f);
    }
}
```

Đây là follow camera tối thiểu, chưa xử lý **tường che**, góc nhìn xoay bằng chuột/touch hay giới hạn camera. Với camera collision, có thể dùng sphere cast từ mục tiêu tới vị trí camera mong muốn và giới hạn khoảng cách, nhưng phải tách chức năng khỏi motor để tránh hai hệ thống cùng sửa Transform nhân vật.

Nếu di chuyển bằng `Rigidbody` ở `FixedUpdate`, camera theo dõi nên xét **Rigidbody interpolation** hoặc luồng cập nhật phù hợp. Không tự ý cho camera chạy `FixedUpdate` chỉ vì vật thể dùng physics: nó có thể làm hình ảnh giật theo nhịp fixed khác render.

### 8.2. Animation không quyết định thay luật điều khiển

Motor cung cấp `PlanarVelocity` và `Grounded`; Animator có thể dùng độ lớn vận tốc ngang để blend Idle/Run và state không grounded để hiện animation Jump/Fall. Nếu nhân vật được điều khiển bằng motor, đừng bật đồng thời **Apply Root Motion** khiến Animator tự dời root theo một cách khác mà không có cơ chế phối hợp.

Khi animation chân tiếp đất phát âm thanh/VFX, kiểm tra state grounded và sự kiện animation để không nhân đôi footstep khi đứng yên trên dốc. Với moving platform, cần cơ chế theo chuyển động của platform hoặc tham chiếu vận tốc/platform displacement rõ ràng; bản motor demo **chưa** xử lý platform dịch chuyển.

## 9. Khi nào cần chuyển sang Rigidbody motor?

`CharacterController` thích hợp với điều khiển chủ động, nhưng nếu gameplay yêu cầu nhân vật có **khối lượng**, chịu va chạm dây chuyền, lực đẩy lớn, ragdoll hoặc cơ chế trượt động lực học, **Rigidbody** có thể hợp lý hơn.

Trong một motor dựa trên Rigidbody:

1. Input/callback cung cấp hướng di chuyển và yêu cầu nhảy.
2. `FixedUpdate` áp lệnh vật lý ở timestep cố định; dùng `Time.fixedDeltaTime` và đúng API vận tốc/lực.
3. Dò mặt đất bằng collider contacts hoặc cast có lọc, lấy normal để phân biệt ground, slope và wall.
4. Dùng gia tốc trên mặt phẳng phù hợp và xử lý ma sát/Physics Material để tránh trượt vô ý.
5. Tự xây **step solver** nếu cần vượt bậc: Rigidbody động không có thuộc tính `CharacterController.stepOffset`.
6. Kiểm soát interaction với physics engine; không liên tục đặt `transform.position` để giả lập vận tốc của dynamic body.

Các API vận tốc của Rigidbody có tên khác theo bản Unity (ví dụ `velocity` ở nhiều bản trước và `linearVelocity` trong Unity 6); luôn dùng tài liệu đúng phiên bản. Không chuyển đổi motor đang chạy chỉ bằng cách thay `CharacterController.Move` thành `Rigidbody.MovePosition` rồi giữ nguyên toàn bộ logic grounded/step offset.

**Lưu ý về Rigidbody và dốc:** chạm dốc là một bài toán tiếp xúc, ma sát và lực. Nếu muốn nhân vật đứng yên trên sườn dốc nhưng không trượt, chỉ đặt một Vector3 vận tốc XZ có thể chưa đủ; phải quyết định hướng vận tốc theo mặt phẳng đất, gravity, ma sát, snap-ground và trạng thái có quyền đứng. Đó là mô hình khác CharacterController và cần thử riêng.

## 10. Hiệu năng và debugging trên thiết bị đích

Trên PC mạnh, một motor đơn giản có thể rất nhẹ, nhưng trong game có nhiều NPC, camera, animation, AI và va chạm, chi phí cộng dồn. Những điểm cần xem:

- Số lời gọi `Move`/raycast/sphere cast mỗi frame, kể cả khi NPC không ở gần camera.
- Số `CharacterController`/Rigidbody active; collider và các layer có đang tương tác không cần thiết.
- Callback `OnControllerColliderHit`, animation và tìm object mỗi frame gây allocation/log.
- Camera raycast/obstruction, blend animation và UI có thể gây giật mà bị nhầm là lỗi motor.
- Việc thay đổi `stepOffset`, teleport hoặc khởi tạo prefab có đang tạo state bất thường không?

Dùng **Window > Analysis > Profiler** (CPU Usage/Timeline, Rendering, Physics và GC khi có), **Physics Debugger** và quan sát gizmos collider. Test trong **player build** của PC/Android hoặc thiết bị đích thật; so sánh cùng scene, số nhân vật, camera, FPS cap và chất lượng đồ họa.

Nếu mục tiêu 60 FPS, ngân sách trung bình toàn frame khoảng **16,67 ms**; không có “ngân sách 1 ms cho motor” áp dụng mọi game. Quan tâm **p95/p99 frame time**, spike khi nhảy qua bậc và cảm giác input/camera, không chỉ FPS trung bình.

### Quy trình tìm lỗi nhanh

| Hiện tượng | Kiểm tra theo thứ tự |
| --- | --- |
| Nhấn Jump nhưng không nhảy | Input callback có gọi `RequestJump` không; grounded/coyote còn hiệu lực không; `jumpConsumed` có reset sau landing không. |
| Nhảy được hai lần ngoài ý muốn | Có script khác cũng áp vận tốc/Move không; latch có bị reset khi chưa thực sự hạ cánh không. |
| Nhân vật bay hoặc đứng lơ lửng | Code có áp gravity không; `verticalSpeed` và `Move` có được cập nhật hằng frame; collider có chặn từ dưới không. |
| Đi dốc bị giật | Kiểm tra slope/stepOffset, skinWidth, cạnh collider, tốc độ dời, ground stick, camera follow. |
| Bị kẹt bậc thấp | Kiểm tra hình capsule, độ cao bậc, khoảng trống trên đầu, hướng tiến và collider thực của bậc. |
| Đi trên không vẫn vượt bậc | Xem điều kiện bật stepOffset khi airborne và trạng thái grounded trước/ sau Move. |
| Nhả input vẫn trượt dài | `groundDeceleration` thấp, input không được reset hoặc animation/root motion vẫn đẩy nhân vật. |
| Camera rung dù player Move ổn | Camera đang cập nhật trước motor, follow ở FixedUpdate không phù hợp, có hệ camera khác cùng sửa Transform. |

Đổi **một biến** trong mỗi phép thử: nếu sửa đồng thời `gravity`, `jumpHeight`, `slopeLimit` và `skinWidth`, sẽ khó biết yếu tố nào giải quyết vấn đề.

## 11. Bài thực hành tự đánh giá

**Bối cảnh:** Một game hành động 3D Unity dùng prefab `PlayerRoot` có CharacterController height 1,8, radius 0,35, center `(0,0,9,0)`. Tốc độ tối đa **5 unit/s**, gia tốc mặt đất **18 unit/s²**, giảm tốc **24 unit/s²**, gia tốc trên không **7 unit/s²**, gravity **25 unit/s²**, jump height mong muốn **1,2 unit**, coyote **0,10 s**, jump buffer **0,12 s**, slopeLimit **45°**, stepOffset **0,30 unit**. Scene có dốc 20°, 35°, 55° và các bậc 0,15; 0,28; 0,45 unit. Mục tiêu phát hành PC và Android.

**Yêu cầu:**

1. Tính thời gian tăng từ 0 lên 5 unit/s và thời gian dừng nếu không va chạm, theo mô hình gia tốc/giảm tốc không đổi.
2. Tính vận tốc nhảy ban đầu theo công thức `sqrt(2gh)`; nêu ít nhất hai lý do chiều cao thật có thể không đúng tuyệt đối con số thiết kế.
3. Giải thích hướng xử lý coyote và jump buffer trong hai tình huống: vừa bước khỏi mép 0,05 s; nhấn Jump trước khi chạm đất 0,08 s.
4. Với `slopeLimit = 45°`, dự đoán hướng xử lý ở dốc 35° và 55°. Nêu vì sao không thể kết luận nhân vật **tự trượt dốc 55°**.
5. Nêu bốn yếu tố ngoài `stepOffset = 0,30` quyết định có thể vượt bậc 0,28 hay không.
6. Thiết kế ít nhất **sáu test** bao gồm nhảy vào trần thấp, camera follow, pause/respawn và đo Profiler trên Android.

### Gợi ý tự đối chiếu

- `5 / 18 ≈ 0,278 s` để đạt tốc độ tối đa; `5 / 24 ≈ 0,208 s` để dừng trong điều kiện lý tưởng.
- `sqrt(2 × 25 × 1,2) = sqrt(60) ≈ 7,75 unit/s`. Kết quả thực khác do tích phân rời rạc theo frame, gravity trong Move, va chạm trần/dốc và trạng thái grounded.
- Sau khi rời mép **0,05 s**, vẫn trong coyote 0,10 s nếu chưa tiêu quyền nhảy, nên có thể nhảy. Bấm trước khi tiếp đất **0,08 s** nằm trong buffer 0,12 s; có thể nhảy ở frame sau khi xác nhận landing nếu không hết hạn/bị khóa.
- Dốc 35° về nguyên tắc nằm dưới slopeLimit, có thể đi lên nếu hình học hợp lệ; dốc 55° vượt limit, không nên cho leo lên theo cơ chế mặc định. Trượt xuống có cần **luật slide riêng**.
- Độ cao/hình capsule, khoảng trống trên đầu, hình học/mép bậc, hướng và tốc độ tiếp cận, mặt phẳng sau bậc, collider/layer đều có thể ảnh hưởng.
- Test nên có trường hợp đổi hướng khi nhảy, bấm Jump đúng lúc landing, đứng ở mép, va trần, các ramp và bậc, pause/resume xóa input, respawn reset state, camera LateUpdate và build Android xem frame time p95. Không coi mọi thất bại là do một tham số slope/step.

## 12. Checklist hoàn thiện motor nhân vật

- [ ] Input tách khỏi logic chuyển động; WASD, gamepad và touch có thể cùng gửi `Vector2`/Jump request.
- [ ] Tốc độ ngang được chuẩn hóa; gia tốc, giảm tốc và điều khiển khi bay có thông số riêng.
- [ ] `CharacterController.Move` chỉ dùng theo luồng điều phối rõ; gravity và jump được tính chủ động.
- [ ] Đã phân biệt `isGrounded` từ lần Move trước và `CollisionFlags` của lần Move hiện tại.
- [ ] Coyote/buffer có thời hạn và chống double jump; có chính sách reset khi respawn/pool.
- [ ] Step Offset, Slope Limit, Skin Width và capsule được thử với hình học scene thực.
- [ ] Không coi raycast một điểm là bằng chứng mặt đất đầy đủ; dốc quá đứng có luật trượt riêng nếu yêu cầu.
- [ ] Không gắn hai cơ chế cùng điều khiển Transform như CharacterController và dynamic Rigidbody.
- [ ] Camera/animation không giành quyền dịch chuyển với motor; camera theo dõi ở giai đoạn cập nhật phù hợp.
- [ ] Đã kiểm tra nhảy vào trần, chuyển scene, pause, các bậc/dốc, bề mặt động và device build.
- [ ] Đã dùng Profiler/Physics Debugger để phân biệt lỗi cảm giác di chuyển với frame spike và collider.

**Ghi nhớ:** Nhân vật di chuyển mượt không chỉ do một giá trị `speed`. Cần **hạn chế biến đổi vận tốc theo thời gian**, tính nhảy/gravity nhất quán, hiểu chính xác phép kiểm tra grounded, dùng dốc và bậc theo khả năng CharacterController và tách camera/animation khỏi quyền điều khiển vị trí. Các con số là điểm xuất phát cho thử nghiệm, còn **scene test và thiết bị đích** mới quyết định cảm giác gameplay đạt yêu cầu hay không.

## Tài liệu tham khảo chính thức

- [Unity Manual — Character Controller](https://docs.unity3d.com/Manual/class-CharacterController.html): capsule, slopeLimit, stepOffset và skinWidth.
- [Unity Scripting API — CharacterController.Move](https://docs.unity3d.com/ScriptReference/CharacterController.Move.html): thực hiện chuyển động, trả CollisionFlags, không tự áp gravity.
- [Unity Scripting API — CharacterController.isGrounded](https://docs.unity3d.com/ScriptReference/CharacterController-isGrounded.html): trạng thái chạm đất của lần Move gần nhất.
- [Unity Scripting API — CollisionFlags](https://docs.unity3d.com/ScriptReference/CollisionFlags.html): Above, Below, Sides.
- [Unity Scripting API — Vector3.MoveTowards](https://docs.unity3d.com/ScriptReference/Vector3.MoveTowards.html): cập nhật vận tốc có giới hạn.
- [Unity Scripting API — Vector3.ProjectOnPlane](https://docs.unity3d.com/ScriptReference/Vector3.ProjectOnPlane.html): phép chiếu hướng chuyển động lên một mặt phẳng.
- [Unity Manual — Order of execution for event functions](https://docs.unity3d.com/Manual/ExecutionOrder.html): Update, FixedUpdate, LateUpdate và vòng đời component.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): theo dõi CPU, physics, animation, camera và frame time.

> Tên property, khả năng va chạm, cách xử lý bậc và chi tiết component có thể khác giữa các phiên bản Unity. Khi triển khai game thật, dùng tài liệu đúng bản Editor đang chạy, kiểm thử với prefab/collider thực tế và xác minh trên player build của nền tảng đích.
