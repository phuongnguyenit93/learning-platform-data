# Kiểm thử cảm giác điều khiển theo tốc độ khung hình và thiết bị

## 1. Mục tiêu: game chạy đúng chưa chắc đã điều khiển “đã tay”

Một nhân vật platformer Unity 2D có thể chạy đúng trên máy phát triển nhưng phản hồi chậm trên điện thoại, nhảy hụt ở màn hình 30 Hz và trượt quá đà khi dùng analog stick. Vấn đề không chỉ nằm ở FPS: **cảm giác điều khiển** là kết quả của cách đọc input, thời gian phản hồi, tham số gia tốc, bước mô phỏng vật lý, hình ảnh và thiết bị nhập liệu.

Trong phạm vi module `GAME_UNITY`, ta dùng `MonoBehaviour`, `Rigidbody2D`, Collider2D, Input System và Unity Profiler để thiết kế một **quy trình kiểm thử tái lập được**. Chủ đề không nhằm tạo một bộ điều khiển platformer “chuẩn” cho mọi game; mục tiêu là giữ quy tắc chuyển động nhất quán và nhận biết khác biệt thật sự giữa các thiết bị.

Sau bài học, bạn có thể:

1. Phân biệt **tốc độ khung hình hiển thị**, **tần số mô phỏng vật lý**, **thời điểm lấy input** và **độ trễ phản hồi**.
2. Tạo một bộ điều khiển thử có gia tốc, hãm, jump buffer và coyote time; không để logic di chuyển phụ thuộc số frame.
3. Lập ma trận thử **30/60/120 FPS** kết hợp bàn phím, tay cầm và cảm ứng.
4. Đo quãng đường, thời gian đổi hướng, độ cao nhảy, tỷ lệ nhấn nhảy thành công và frame time.
5. Khoanh vùng lỗi bằng Profiler, Physics Debugger và kiểm thử trên build thiết bị đích.

## 2. Những đại lượng quyết định cảm giác điều khiển

| Đại lượng | Ý nghĩa đối với người chơi | Đo hoặc quan sát bằng |
| --- | --- | --- |
| **Input-to-action latency** | Khoảng từ lúc nhấn đến khi gameplay có hành động hợp lệ | Ghi mốc sự kiện input và lúc hành động được áp dụng; đo hiển thị thực bằng thiết bị ghi hình khi cần. |
| **Gia tốc** | Thời gian đạt tốc độ chạy mục tiêu | Thời gian hoặc quãng đường từ đứng yên tới tốc độ mong muốn. |
| **Hãm / đổi hướng** | Mức trượt và độ gắt khi đảo chiều | Khoảng cách sau thả phím, thời gian từ +X sang -X. |
| **Độ cao, thời gian bay** | Cảm giác nặng/nhẹ và mức độ dễ căn nhảy | Vị trí cực đại, thời gian từ rời sàn đến chạm sàn. |
| **Coyote time** | Khả năng nhảy ngay sau khi rời mép nền | Số mili giây sau mép mà input vẫn được chấp nhận. |
| **Jump buffer** | Khả năng giữ lệnh nhảy ngay trước khi tiếp đất | Khoảng thời gian input sớm vẫn được thực hiện khi hạ cánh. |
| **Frame pacing** | Cảm giác mượt hay khựng dù FPS trung bình khá cao | Phân bố frame time, spike, 1% low, thời gian CPU/GPU. |
| **Độ ổn định thiết bị** | Hành vi nhất quán trên bàn phím, analog, touch | Ca thử giống nhau, so sánh kết quả và tỷ lệ thành công. |

Không dùng **FPS trung bình** thay thế mọi số đo. Hai bản chạy cùng 60 FPS trung bình có thể khác hoàn toàn: một bản có frame time gần 16,7 ms đều đặn; bản còn lại có những frame vượt 50 ms rồi bù bằng frame ngắn, làm thao tác có cảm giác “dính”.

### Khung hình và bước vật lý không phải một nhịp

- `Update` thường chạy mỗi frame render; phù hợp đọc input, cập nhật trạng thái UI và hiển thị.
- `FixedUpdate` được gọi theo lịch bước vật lý; với `Time.fixedDeltaTime = 0.02` giây, mô phỏng danh nghĩa là **50 bước/giây** (khi theo kịp).
- Ở 30 FPS, một frame hiển thị có thể chứa nhiều bước vật lý. Ở 120 FPS, có những frame **không có** bước `FixedUpdate`.
- `Rigidbody2D.interpolation` làm hình ảnh chuyển động trông mượt hơn giữa các bước, nhưng không tăng tần số mô phỏng và không tự giảm mọi độ trễ input.

| FPS mục tiêu | Ngân sách thời gian một frame | Quan hệ với physics 50 Hz |
| ---: | ---: | --- |
| 30 | ≈ 33,33 ms | Thường có 1–2 bước physics trong mỗi frame. |
| 60 | ≈ 16,67 ms | Có frame không có bước physics; trung bình ~50 bước mỗi giây. |
| 120 | ≈ 8,33 ms | Nhiều frame chỉ hiển thị trạng thái giữa các bước physics. |

Đây là mô tả ở trạng thái ổn định, không phải lịch tuyệt đối của engine. `Time.maximumDeltaTime`, `Time.timeScale`, spike CPU, pause và cấu hình mô phỏng có thể làm tình hình khác đi.

## 3. Tránh ba lỗi gây lệ thuộc FPS

**Lỗi 1: cộng khoảng cách cố định mỗi frame.**

```csharp
// Sai: nhanh gấp đôi nếu số Update mỗi giây tăng gấp đôi.
transform.position += Vector3.right * 0.1f;

// Đúng hướng cho chuyển động Transform đơn giản, không qua physics.
transform.position += Vector3.right * speed * Time.deltaTime;
```

**Lỗi 2: điều khiển Rigidbody2D bằng cách gán Transform trong Update.** Khi một đối tượng phải va chạm và chịu trọng lực, việc đặt `transform.position` liên tục có thể gây hành vi tiếp xúc khó dự đoán. Hãy sử dụng Rigidbody2D với velocity, lực hoặc MovePosition phù hợp và đồng bộ với bước mô phỏng; không kết hợp nhiều “người sở hữu” chuyển động của cùng một body.

**Lỗi 3: chỉ hỏi phím nhảy trong FixedUpdate.** Sự kiện nhấn rất nhanh có thể đến và kết thúc giữa hai bước vật lý. Thay vì dựa vào polling một lần mỗi bước, nên **ghi nhận sự kiện trong input callback/Update** rồi tiêu thụ ở FixedUpdate. Jump buffer cho phép thao tác sớm trước lúc chạm đất.

Nhớ rằng `Time.deltaTime` không làm mọi điều khiển tự trở nên độc lập FPS. Chẳng hạn cập nhật một biến `velocity += acceleration * Time.deltaTime` trong Update nhưng lại để Rigidbody2D tiêu thụ ở FixedUpdate có thể tạo cơ chế pha trộn khó đo; chọn **một nơi sở hữu tích phân vật lý** và giữ các đơn vị theo thời gian nhất quán.

## 4. Xây một nhân vật thử có thể đo được

Ta dùng **platformer 2D** để quan sát cùng một chuyển động dưới nhiều FPS và thiết bị. Cấu hình thử:

1. Tạo Scene `ControlFeelLab`, một nền `Ground` có `BoxCollider2D` trên Layer `Ground`.
2. Tạo GameObject `Player` chứa SpriteRenderer, `CapsuleCollider2D`, `Rigidbody2D` loại **Dynamic**. Cho `Gravity Scale = 2`, khóa `Rotation Z`, để `Collision Detection` phù hợp với tốc độ.
3. Tạo empty child `GroundProbe` ngay dưới chân Player; LayerMask trong script chỉ chọn `Ground`, không chọn collider của Player.
4. Tạo các mốc tại X=0, 5, 10, 15 unit để quan sát quãng đường. Đặt máy quay cố định, không dùng camera follow làm thay đổi cách quan sát.
5. Gắn `PlatformerMotor2D` dưới đây. Bộ đọc input sẽ gọi `SetMove` và `QueueJump`; phần vật lý chỉ nằm trong `FixedUpdate`.

### 4.1. `PlatformerMotor2D.cs` — chuyển động có gia tốc, jump buffer và coyote time

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class PlatformerMotor2D : MonoBehaviour
{
    [Header("Mặt đất")]
    [SerializeField] private Transform groundProbe;
    [SerializeField] private LayerMask groundLayers;
    [SerializeField, Min(0.01f)] private float probeRadius = 0.12f;

    [Header("Đi ngang (unit/giây và unit/giây²)")]
    [SerializeField, Min(0f)] private float maxRunSpeed = 5f;
    [SerializeField, Min(0f)] private float acceleration = 40f;
    [SerializeField, Min(0f)] private float braking = 60f;

    [Header("Nhảy")]
    [SerializeField, Min(0f)] private float jumpSpeed = 8f;
    [SerializeField, Min(0f)] private float coyoteTime = 0.10f;
    [SerializeField, Min(0f)] private float jumpBufferTime = 0.12f;

    private Rigidbody2D body;
    private float horizontalInput;
    private float coyoteRemaining;
    private float jumpBufferRemaining;
    private bool wasGrounded;
    private bool jumpedSinceLanding;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    // Được gọi từ adapter input trên main thread.
    public void SetMove(float x)
    {
        horizontalInput = Mathf.Clamp(x, -1f, 1f);
    }

    public void QueueJump()
    {
        // Không nhảy trực tiếp trong callback input.
        jumpBufferRemaining = jumpBufferTime;
    }

    public void ClearInput()
    {
        horizontalInput = 0f;
        jumpBufferRemaining = 0f;
    }

    private void OnDisable()
    {
        ClearInput();
    }

    private void FixedUpdate()
    {
        if (groundProbe == null) return;

        float dt = Time.fixedDeltaTime;
        bool grounded = Physics2D.OverlapCircle(
            groundProbe.position, probeRadius, groundLayers) != null;

        if (grounded)
        {
            coyoteRemaining = coyoteTime;
            if (!wasGrounded) jumpedSinceLanding = false;
        }
        else
        {
            coyoteRemaining = Mathf.Max(0f, coyoteRemaining - dt);
        }
        wasGrounded = grounded;

        Vector2 velocity = ReadVelocity();
        float targetX = horizontalInput * maxRunSpeed;
        float changeRate = Mathf.Abs(horizontalInput) > 0.01f
            ? acceleration : braking;

        velocity.x = Mathf.MoveTowards(
            velocity.x, targetX, changeRate * dt);

        if (jumpBufferRemaining > 0f &&
            coyoteRemaining > 0f && !jumpedSinceLanding)
        {
            velocity.y = jumpSpeed;
            jumpBufferRemaining = 0f;
            coyoteRemaining = 0f;
            jumpedSinceLanding = true;
        }

        jumpBufferRemaining = Mathf.Max(
            0f, jumpBufferRemaining - dt);

        WriteVelocity(velocity);
    }

    private Vector2 ReadVelocity()
    {
#if UNITY_6000_0_OR_NEWER
        return body.linearVelocity;
#else
        return body.velocity;
#endif
    }

    private void WriteVelocity(Vector2 value)
    {
#if UNITY_6000_0_OR_NEWER
        body.linearVelocity = value;
#else
        body.velocity = value;
#endif
    }

    private void OnDrawGizmosSelected()
    {
        if (groundProbe == null) return;
        Gizmos.DrawWireSphere(groundProbe.position, probeRadius);
    }
}
```

**Ý nghĩa:** `maxRunSpeed` là vận tốc mục tiêu, `acceleration` và `braking` là tốc độ đổi vận tốc, `jumpSpeed` là vận tốc Y đặt tại lúc nhảy. `coyoteTime` cho phép nhảy ngắn sau lúc rời sàn; `jumpBufferTime` nhận sớm thao tác ngay trước hạ cánh. Cờ `jumpedSinceLanding` tránh dùng lại quyền nhảy trong thời gian đầu vừa rời đất. Đây là **bộ điều khiển thử nghiệm**, chưa có nhảy cao thấp theo thời gian giữ nút, dốc phức tạp hoặc bậc thềm.

Đoạn mã dùng `Rigidbody2D.linearVelocity` trên Unity 6 và `Rigidbody2D.velocity` trên các phiên bản cũ qua define biên dịch. Giữ code tương ứng với phiên bản Unity thật của project. `Physics2D.OverlapCircle` kiểm tra va chạm 2D theo lớp; `GroundProbe` đặt sai vị trí hoặc LayerMask chưa đúng sẽ làm tính năng nhảy hoạt động sai, không phải do FPS.

### 4.2. `PlatformerInput2D.cs` — nhận sự kiện từ Input System

Nếu project dùng **Input System package**, tạo action `Gameplay/Move` (Value/Vector2) với WASD và gamepad stick; `Gameplay/Jump` (Button) với Space và gamepad nút phía dưới. Tham chiếu đến chúng bằng InputActionReference.

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class PlatformerInput2D : MonoBehaviour
{
    [SerializeField] private PlatformerMotor2D motor;
    [SerializeField] private InputActionReference move;
    [SerializeField] private InputActionReference jump;

    private void OnEnable()
    {
        if (move == null || jump == null) return;
        jump.action.performed += OnJumpPerformed;
        move.action.Enable();
        jump.action.Enable();
    }

    private void OnDisable()
    {
        if (jump != null)
        {
            jump.action.performed -= OnJumpPerformed;
            jump.action.Disable();
        }
        if (move != null) move.action.Disable();
        if (motor != null) motor.ClearInput();
    }

    private void Update()
    {
        if (motor == null) return;
        Vector2 input = move != null && move.action.enabled
            ? move.action.ReadValue<Vector2>()
            : Vector2.zero;
        motor.SetMove(input.x);
    }

    private void OnJumpPerformed(InputAction.CallbackContext context)
    {
        if (motor != null) motor.QueueJump();
    }
}
```

**Phạm vi demo:** adapter này tự `Enable`/`Disable` hai action và chỉ phù hợp với prototype **một người chơi, một chủ sở hữu action**. Nếu Scene đã dùng `PlayerInput`, bộ điều phối Action Map hoặc UI quản lý chung, không để adapter tắt map mà hệ thống khác vẫn cần. Lúc đó lấy action từ đúng `PlayerInput.actions` của người chơi và tập trung quyền sở hữu ở bộ điều phối input. Khi mở Pause/modal, phải chặn gameplay và gọi `motor.ClearInput()` để không mang lệnh nhảy cũ qua màn hình UI.

Thao tác chạm trên mobile có thể sử dụng `OnScreenStick` và `OnScreenButton` của Input System, với control path được gán tương ứng cho thiết bị ảo; hoặc dùng joystick UI riêng phát cùng một lệnh trừu tượng `SetMove`/`QueueJump`. Giữ **cùng một motor vật lý** cho mọi thiết bị để phép đo có ý nghĩa.

## 5. Hiểu các thông số trước khi bắt đầu đo

Với giá trị ví dụ của motor:

| Tham số | Giá trị | Kết quả tham khảo khi chưa bị va chạm |
| --- | --- | --- |
| Tốc độ X mục tiêu | 5 unit/s | Sau khi tăng tốc, vật đi khoảng 5 unit mỗi giây. |
| Gia tốc ngang | 40 unit/s² | Từ 0 lên 5 cần xấp xỉ `5 / 40 = 0,125 giây`. |
| Hãm ngang | 60 unit/s² | Từ 5 về 0 cần khoảng `0,083 giây` nếu không có lực ngoài làm thay đổi X. |
| Jump speed | 8 unit/s | Quyết định xung vận tốc Y ban đầu. |
| Gravity Scale | 2, trọng lực mặc định -9,81 | Độ lớn gia tốc trọng trường xấp xỉ `19,62 unit/s²`. |
| Coyote time | 0,10 giây | Cửa sổ tha thứ khoảng 100 ms sau lúc rời sàn. |
| Jump buffer | 0,12 giây | Cửa sổ ghi nhớ lệnh nhảy khoảng 120 ms. |

Trong mô hình liên tục lý tưởng, nếu nhảy thẳng đứng với `v0 = 8` và `g = 19,62`:

```text
t_đỉnh = v0 / g = 8 / 19,62 ≈ 0,408 giây
h_đỉnh = v0² / (2g) = 64 / 39,24 ≈ 1,63 unit
t_trở_lại_cùng_độ_cao ≈ 2 * v0 / g ≈ 0,816 giây
```

**Đây là đường chuẩn toán học, không phải cam kết kết quả của engine.** Mô phỏng thời gian rời rạc, collision solver, contact offset, vận tốc khi chạm đất và thay đổi trọng lực có thể khiến kết quả khác chút ít. Nếu project đổi `Physics2D.gravity` hoặc `gravityScale`, phải tính lại mốc.

### Vì sao “giữ sang phải hai giây” không phải đúng 10 unit?

Vì nhân vật **tăng tốc từ đứng yên**, không chạy ngay 5 unit/s ở thời điểm t=0. Ước lượng liên tục: thời gian tăng tốc `0,125 giây`, quãng tăng tốc `0,5 * 40 * 0,125² = 0,3125 unit`; 1,875 giây còn lại đi 9,375 unit, tổng ≈ **9,69 unit**. So sánh các điều kiện FPS dựa trên cùng đường chuẩn có gia tốc, thay vì ép mọi bài thử đúng 10 unit.

## 6. Ma trận kiểm thử FPS và thiết bị

Trước khi thử, cố định **cùng build, Scene, tham số motor, Physics 2D, chất lượng đồ họa và vị trí camera**. Chỉ thay đổi biến đang kiểm tra. Ghi riêng phiên bản Unity, Input System, nền tảng, độ phân giải và cấu hình VSync.

| Nhóm | Điều kiện đề xuất | Mục đích |
| --- | --- | --- |
| FPS hiển thị | 30, 60, 120 hoặc mức màn hình hỗ trợ | Quan sát tính ổn định của điều khiển khi render update khác nhịp physics. |
| Vật lý | Giữ `Time.fixedDeltaTime = 0.02` ở lượt so sánh FPS chính | Cô lập ảnh hưởng render FPS; không đổi cả timestep cùng lúc. |
| Bàn phím | WASD + Space, nhấn ngắn và giữ | Kiểm tra digital input 0/1, buffer và đảo hướng. |
| Gamepad | D-pad, analog stick, nút nhảy | Kiểm tra deadzone, độ lớn analog, chuyển hướng/nhấn gần mép. |
| Cảm ứng | On-screen stick/nút, một ngón và nhiều ngón | Kiểm tra touch target, ngón mất focus, chặn UI và độ trễ. |
| Tải máy | Scene ít đối tượng, Scene nhiều collider/particle | Xem spike CPU/GC/Physics có ảnh hưởng trải nghiệm không. |
| Thiết bị | Máy phát triển, máy yếu mục tiêu, điện thoại màn hình khác Hz | Xác nhận “đúng” trong Editor có giữ được khi build không. |

### 6.1. Giới hạn FPS để tạo điều kiện thử

`Application.targetFrameRate` có thể dùng thử một giá trị FPS, nhưng **không có nghĩa hệ thống sẽ đạt FPS đó**. Trên nhiều nền tảng desktop, `QualitySettings.vSyncCount` nếu đang bật có thể chi phối tốc độ render thay cho `targetFrameRate`. Trên mobile, chính sách VSync/FPS và tần số màn hình lại khác; có thể bị giới hạn theo khả năng hiển thị và OS.

Một **đoạn cấu hình dành riêng cho Scene thử nghiệm** có thể là:

```csharp
using UnityEngine;

public sealed class FrameRateTrial : MonoBehaviour
{
    [SerializeField] private int requestedFps = 60;

    private void Awake()
    {
        // Phục vụ đo thử: không xem đây là cấu hình tối ưu phát hành.
        QualitySettings.vSyncCount = 0;
        Application.targetFrameRate = requestedFps;
    }
}
```

Chỉ dùng trong build/phòng thử nghiệm có kiểm soát; ghi **FPS thực tế** từ Profiler thay vì ghi mỗi giá trị requested. Ở 120 FPS trên màn 60 Hz, không thể suy rằng người chơi nhìn thấy 120 khung hình độc lập. Trong lần đo chính, giữ nguyên `fixedDeltaTime`; nếu muốn thử 50 Hz so với 100 Hz vật lý, làm **thí nghiệm thứ hai**, vì chi phí CPU và hành vi solver cũng đổi.

### 6.2. Kịch bản đo có thể lặp lại

Mỗi ca nên thực hiện nhiều lượt (ví dụ 10 lần), cố định điểm bắt đầu:

1. **Chạy thẳng:** giữ phải 2 giây từ trạng thái đứng yên; ghi X cuối.
2. **Thả nút:** đạt gần tốc độ tối đa rồi thả; ghi quãng trượt X tới khi tốc độ gần 0.
3. **Đảo hướng:** chạy phải, chuyển ngay sang trái; đo thời gian vận tốc X đổi dấu.
4. **Nhảy đứng yên:** từ mặt phẳng y=0; ghi đỉnh nhảy và thời gian tiếp đất.
5. **Nhảy ở mép:** nhấn nhảy sau khi vừa rời nền một khoảng thời gian định trước (ví dụ 50/90/130 ms); ghi nhảy thành công hay không.
6. **Nhảy trước hạ cánh:** nhấn trước lúc chạm đất (ví dụ 50/100/150 ms); ghi có thực hiện nhảy sau khi hạ cánh hay không.
7. **Đồng thời:** giữ di chuyển và nhảy, thử thêm việc click nút UI trên mobile; kiểm tra thao tác không bị mất hoặc bị hiểu hai lần.
8. **Tải nặng:** lặp lại sau khi thêm collider/hiệu ứng được phép, theo dõi frame time và tính đúng đắn của motor.

Với ca coyote time/buffer, cần **hệ thống thử tự động hoặc video/mốc sự kiện** nếu muốn phân biệt chính xác các khoảng 50 và 90 ms. Chỉ dựa vào nhấn tay không tạo được lịch lặp chính xác ở mức vài chục mili giây.

## 7. Ghi số liệu và đặt tiêu chí chấp nhận

Bảng kết quả nên có **trạng thái đo**, không chỉ nhận xét “mượt”:

| Biến | Đơn vị | Lượt 30 FPS | Lượt 60 FPS | Lượt 120 FPS |
| --- | --- | --- | --- | --- |
| FPS thực tế trung bình / frame time P95 | FPS / ms | Ghi thực đo | Ghi thực đo | Ghi thực đo |
| Quãng đường sau 2 s giữ phải | unit | Ghi thực đo | Ghi thực đo | Ghi thực đo |
| Quãng trượt sau thả | unit | Ghi thực đo | Ghi thực đo | Ghi thực đo |
| Thời gian đảo hướng | ms | Ghi thực đo | Ghi thực đo | Ghi thực đo |
| Đỉnh nhảy | unit | Ghi thực đo | Ghi thực đo | Ghi thực đo |
| Nhảy coyote 90 ms | đạt/tổng lần | Ghi thực đo | Ghi thực đo | Ghi thực đo |
| Nhảy buffer 100 ms | đạt/tổng lần | Ghi thực đo | Ghi thực đo | Ghi thực đo |

**Ngưỡng ví dụ cho prototype** (nhóm tự điều chỉnh theo game): chênh quãng đường thử cùng điều kiện giữa các FPS không quá 0,15 unit; sai khác độ cao đỉnh không quá 0,1 unit; sự kiện nhảy hợp lệ được nhận ở ít nhất 9/10 lượt do bộ test điều khiển thời điểm chính xác; không có input bị xử lý hai lần. Đây là **tiêu chí thử do dự án đặt**, không phải chuẩn chung của Unity hoặc số liệu đã đo.

### Độ trễ nào đo được bằng script?

Ghi thời điểm **callback nhận input** và thời điểm **FixedUpdate áp dụng vận tốc** cho biết một phần độ trễ trong logic. Nó **không đo đầy đủ** khoảng từ tay bấm nút đến photon thay đổi trên màn hình: độ trễ thiết bị, OS, Input System update mode, render queue, VSync và màn hình còn góp phần.

Muốn đo end-to-end, dùng phương pháp phù hợp như camera tốc độ cao ghi cả thao tác và hình ảnh, hoặc thiết bị đo input-to-photon. Đừng trình bày số đo bằng `Time.realtimeSinceStartup` như “độ trễ tay người chơi” nếu thực tế chỉ ghi hai mốc bên trong engine.

## 8. Bàn phím, gamepad và cảm ứng không có cùng đặc tính

### Bàn phím: digital, có lúc mất sự kiện ngắn

WASD thường cho giá trị trục 0, +1 hoặc -1. Người chơi có thể nhấn rồi thả `Jump` trong một frame rất ngắn; nếu code chỉ kiểm tra `GetKeyDown` ở `FixedUpdate`, một số lần nhấn có thể bị bỏ lỡ. Nhận `performed` ở callback rồi `QueueJump` bảo toàn ý định cho bước vật lý kế tiếp.

Thử cả trường hợp **nhấn đồng thời hai hướng ngược**, mất focus cửa sổ và mở Pause; khi mất quyền điều khiển, xóa lệnh còn tồn đọng để Player không chạy mãi.

### Gamepad: analog, deadzone và phản hồi cơ học

Left stick có thể gửi giá trị nhỏ ngay cả khi buông tay do sai số phần cứng. Dùng processor **stickDeadzone** hoặc deadzone theo thiết kế thay vì tăng ngưỡng bằng cảm tính trong mọi nơi. Với motor ở trên, `SetMove(0.5)` tương ứng tốc độ X mục tiêu bằng nửa tối đa; nếu game muốn mọi lần gạt đủ hướng đều chạy tối đa, đặt ngưỡng và chuẩn hóa có chủ đích.

Thử **gạt nhẹ, gạt hết, đảo chiều**, dùng D-pad và thay tay cầm khác. Kiểm tra focus UI khi gamepad điều hướng menu: nút bấm UI không được đồng thời làm nhân vật nhảy/bắn. Một trải nghiệm “trễ” đôi khi do deadzone quá lớn, không do physics hay FPS.

### Cảm ứng: diện tích nút, nhiều ngón và thay đổi tư thế

On-screen stick thường có độ trễ/độ chính xác phụ thuộc cách kéo ngón, kích thước hit target, tần số lấy touch, độ phân giải và bố cục UI. Kiểm thử:

- Giữ ngón trái để di chuyển, nhấn nhảy bằng ngón phải; cả hai thao tác phải hoạt động.
- Nhấc ngón đang kéo: hướng di chuyển phải trở về 0, không “kẹt” analog.
- Kéo ra ngoài vùng nút, chạm mép màn hình/notch và thay đổi tỷ lệ giao diện.
- Mở/đóng Pause khi vẫn đang giữ stick: gameplay phải ngừng và reset input trước khi được mở lại.

Không dùng kiểm tra con trỏ chuột làm giải pháp duy nhất cho touch: nhiều ngón có pointer ID khác nhau. Với input UI trên Canvas, phải kiểm tra GraphicRaycaster, EventSystem và chính sách ưu tiên thao tác gameplay/GUI của từng ngữ cảnh.

## 9. Phân biệt lỗi physics với lỗi cảm giác hình ảnh

| Hiện tượng | Nguyên nhân có thể | Phép thử phân biệt |
| --- | --- | --- |
| Ở 120 FPS cảm giác “giật” dù vị trí cuối đúng | Physics 50 Hz nhưng không nội suy vị trí hiển thị | Thử `Rigidbody2D.interpolation = Interpolate`, đo lại input latency và frame pacing. |
| Nhân vật đi xa hơn khi FPS cao | Đổi Transform theo lượng cố định mỗi `Update` | So sánh code với `deltaTime` và cách tích phân ở `FixedUpdate`. |
| Nhấn Jump đôi khi không ăn ở 30 FPS | Poll input sai nhịp hoặc buffer quá ngắn | Ghi callback vs bước physics, bật jump buffer, dùng test phát sự kiện theo thời điểm. |
| Player trượt sau khi thả nút | Braking nhỏ, input còn được buffer hoặc ma sát vật lý | Ghi vận tốc X, thử giá trị braking và kiểm tra Collider/Physics Material 2D. |
| Đảo hướng khác giữa gamepad và bàn phím | Analog không đạt ±1, deadzone/processor khác | Log giá trị input trước khi vào motor, so sánh từng thiết bị. |
| Camera rung nhưng Player không rung | Camera theo dõi trong nhịp khác physics, thiếu nội suy | So sánh Transform Player/camera, cách camera follow trong `LateUpdate`. |
| Nhảy cao bất thường khi đổi máy | `gravityScale`, fixed timestep, code nhảy hoặc `timeScale` khác | Khóa cùng thông số, đo vận tốc Y sau `QueueJump` và đỉnh. |
| Va chạm hụt ở tốc độ rất cao | Collider/timestep/collision detection chưa phù hợp | Dùng Rigidbody2D, kiểm tra Continuous collision detection và độ dày collider. |
| Spike định kỳ khi nhiều kẻ địch xuất hiện | `Instantiate`, GC, Physics2D contacts và solver | Xem Unity Profiler Timeline và Physics2D, kiểm tra pooling khi cần. |

**Cảnh báo:** `Interpolate` chủ yếu giải quyết độ mượt **hiển thị** giữa các bước vật lý; bản thân nó không cho phép input tác động ngay lập tức trước physics step tiếp theo. Tăng tần số mô phỏng có thể cải thiện một số trường hợp nhưng tăng chi phí CPU, và không chữa cấu hình input hoặc camera sai.

## 10. Dùng Profiler và thiết bị đích để ra quyết định

Quy trình đo nên tách hai loại lỗi: **không nhất quán về gameplay** và **không nhất quán về hình ảnh/phản hồi**.

1. **Đo baseline:** build có cùng Scene, chất lượng và input, ghi FPS thực, frame time, chi phí `FixedUpdate`, Physics 2D, GC và thời gian hoàn thành hành động.
2. **Thay một biến:** thử 30 → 60 → 120 FPS trong khi giữ `fixedDeltaTime`; tránh vừa đổi tham số motor, vừa đổi Physics Material, vừa đổi frame cap.
3. **Tách lỗi:** nếu quãng đường sau 2 giây giống nhau nhưng hình ảnh giật, xem interpolation/camera/render. Nếu quãng đường khác, xem cách lấy input và update velocity.
4. **Đổi thiết bị:** thử cùng bài với keyboard, gamepad và touch; log giá trị input nhận được (ví dụ -1..1) để biết sự khác biệt xảy ra **trước hay sau** motor.
5. **Tăng tải thực tế:** chạy trên build có collider, animation, sprite, âm thanh và nhiều NPC ở mức đại diện, bởi thời gian CPU/GPU thật ảnh hưởng frame pacing.
6. **Kết luận bằng dữ liệu:** lưu bảng kết quả từng lần chạy, phân biệt trung vị và trường hợp xấu (P95/P99 frame time). Chỉ tối ưu nơi có bằng chứng.

**Ghi chú phát hành:** Unity Editor có chi phí khác Player build; Development Build và Profiler gắn kèm cũng thêm overhead. Nếu cần so sánh hiệu năng cuối cùng, chạy thêm build đại diện chế độ phát hành với công cụ đo phù hợp. Đối với điện thoại, thử cả máy nóng lên sau thời gian chơi, mức pin thấp và chế độ tiết kiệm năng lượng nếu liên quan đối tượng người dùng; không suy luận từ FPS mục tiêu đã đặt trong code.

## 11. Bài tập: kiểm thử một đoạn platformer 2D

**Dữ kiện:** Player có `maxRunSpeed = 5`, `acceleration = 40`, `braking = 60` (đơn vị theo giây), `jumpSpeed = 8`, `gravityScale = 2`, trọng lực `-9,81`, `coyoteTime = 0,10 giây`, `jumpBufferTime = 0,12 giây`. Physics fixed timestep `0,02 giây`. Nền phẳng, không có lực ngoài theo trục X. Chọn 30, 60 và 120 FPS render, giữ thông số vật lý cố định.

**Yêu cầu:**

1. Giải thích tại sao cùng một lần nhấn nhảy ngắn có thể bị bỏ lỡ nếu chỉ hỏi phím trong `FixedUpdate`, và cách dùng input callback + buffer.
2. Tính thời gian tăng từ 0 lên 5 unit/s, thời gian hãm từ 5 về 0, độ cao nhảy lý tưởng và thời gian đạt đỉnh.
3. Lập bảng đo quãng đường sau 2 giây và đỉnh nhảy ở ba FPS; đưa ra ngưỡng chênh lệch cần kiểm tra thêm.
4. Thử coyote time tại 50, 90, 130 ms sau khi rời mép; dự đoán ca nào **về nguyên tắc** nên được chấp nhận.
5. Thiết kế test trên gamepad analog và màn hình cảm ứng để phát hiện trôi cần, mất input khi nhiều ngón và click xuyên UI.
6. Chỉ ra hai trường hợp “trông giật” nhưng gameplay vẫn đúng, và công cụ đo để phân biệt.

### Tự đối chiếu

- `t_tăng_tốc = 5/40 = 0,125 giây`; `t_hãm = 5/60 ≈ 0,083 giây` trong mô hình tuyến tính lý tưởng.
- `g_hiệu_dụng = 9,81 × 2 = 19,62 unit/s²`; `h_đỉnh ≈ 1,63 unit`; `t_đỉnh ≈ 0,408 giây`.
- Sau 2 giây giữ input từ trạng thái nghỉ, quãng đường lý tưởng xấp xỉ **9,69 unit**; kết quả physics rời rạc cần được so giữa các FPS thay vì ép khớp tuyệt đối.
- Coyote 50 và 90 ms nằm trong cửa sổ 100 ms; 130 ms nằm ngoài. Lịch `FixedUpdate` và thời điểm lấy mẫu có thể tạo biên sai số, vì vậy thử sát ranh giới cần công cụ phát input theo lịch.
- Nếu gamepad báo X=0,15 khi đã buông, nguyên nhân có thể là deadzone; nếu touch bị giữ hướng sau khi nhấc ngón, xem on-screen control và logic reset. Không đổ ngay cho `Rigidbody2D`.
- Nếu nhân vật đi đúng quãng đường nhưng hình ảnh bị giật, kiểm tra interpolation, camera và frame pacing; nếu vị trí thực khác, ưu tiên kiểm tra bước vật lý, input cache và phép tích phân.

## 12. Checklist trước khi chốt cảm giác điều khiển

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Có một nơi kiểm soát vận tốc/lực của Rigidbody2D không? | Không gán Transform từ script khác trong khi physics điều khiển. |
| Input ngắn được nhận trước khi bước physics chạy không? | Dùng callback/poll đúng nhịp và có buffer hợp lý. |
| Move/jump đã được reset khi mất focus, Pause hoặc đổi Scene chưa? | Không kẹt trạng thái và không nhảy bất ngờ khi Resume. |
| Kết quả có gần nhau giữa 30/60/120 FPS không? | So quãng đường, đỉnh nhảy, thời gian đổi hướng với cùng timestep. |
| Cảm giác theo gamepad/touch khác vì phần nào? | Đo input raw, deadzone, layout và motor riêng biệt. |
| Frame time có spike ở thiết bị đích không? | Xem Profiler CPU/Physics 2D/GC và build đại diện. |
| Ngưỡng chấp nhận do game đặt có rõ không? | Có bảng test, số lượt, đơn vị, sai số và quy tắc kết luận. |

**Kết luận:** kiểm thử cảm giác điều khiển 2D không dừng ở việc xem nhân vật “chạy được”. Ta phải tách input, physics timestep, render FPS và đặc tính thiết bị; thiết kế các phép đo lặp lại; rồi xác minh ở 30/60/120 FPS và build thật. Khi các đại lượng gameplay nhất quán nhưng cảm giác vẫn kém, hãy nhìn tiếp vào latency, camera, frame pacing và cách thiết bị truyền thao tác — thay vì sửa ngẫu nhiên vận tốc hoặc trọng lực.
