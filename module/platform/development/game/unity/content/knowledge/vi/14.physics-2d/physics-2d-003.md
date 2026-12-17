# Thiết kế di chuyển, nhảy và phát hiện nền

## Mục tiêu học tập

Trong game platformer 2D, nhân vật không chỉ cần đi trái/phải và nhảy: điều khiển còn phải phản hồi đúng lúc, va chạm ổn định, không bỏ lỡ thao tác nhảy ngắn và không coi cạnh tường là nền. Bài thuộc chương **Vật lý 2D** của module **GAME_UNITY**, trong bối cảnh làm việc với scene, GameObject, prefab, C# và `MonoBehaviour`, đồng thời kiểm thử vật lý, hình ảnh, âm thanh và hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

1. Chọn đúng `Rigidbody2D`, `Collider2D` và cơ chế điều khiển cho nhân vật.
2. Tách đọc input trong `Update`/callback khỏi áp dụng vận tốc trong `FixedUpdate`.
3. Phát hiện nền bằng `Physics2D.OverlapCircle` và `LayerMask`, hiểu giới hạn trên dốc, mép và tường.
4. Tính quan hệ giữa vận tốc nhảy, trọng lực, thời gian lên đỉnh và độ cao nhảy.
5. Thêm **coyote time** (nhảy ngay sau khi rời mép) và **jump buffer** (nhớ lệnh nhảy trước khi tiếp đất).
6. Kiểm thử moving platform, nền một chiều, tần số khung hình và bản build trên thiết bị đích.

> **Nguyên tắc:** input mô tả **ý định**; controller quyết định hành động hợp lệ; **Physics 2D** xử lý vận tốc và va chạm. Tránh ép `Transform.position` của một `Rigidbody2D Dynamic` thay đổi từng frame để bỏ qua physics.

---

## 1. Cấu hình nền tảng cho nhân vật 2D

Unity có hệ vật lý 2D riêng: `Rigidbody2D`, `Collider2D`, `Physics2D` và callback `OnCollisionEnter2D`/`OnTriggerEnter2D`. Chúng không tự tương tác với `Rigidbody`, `Collider` và `Physics` của hệ 3D.

| Thành phần | Vai trò | Quy tắc |
| --- | --- | --- |
| `Rigidbody2D Dynamic` | Chịu gravity, lực, xung lực và contact 2D. | Thích hợp platformer cần nhảy/rơi theo physics. |
| `Rigidbody2D Kinematic` | Di chuyển do mã điều khiển, không chịu gravity như Dynamic. | Thích hợp moving platform hoặc controller kinematic chuyên biệt. |
| `BoxCollider2D`, `CapsuleCollider2D` | Hình học va chạm. | Capsule thường giảm mắc vào góc, nhưng phải test trên hình học thực. |
| Collider2D không có Rigidbody2D | Thường được đối xử như collider tĩnh. | Dùng cho sàn/tường không di chuyển. |
| `PhysicsMaterial2D` | Ma sát và độ nảy của bề mặt. | Ma sát quá cao dễ khiến nhân vật bám tường. |
| `LayerMask` | Lọc collider trong phép truy vấn. | Mask ground không được gồm collider Player. |
| **Physics 2D Layer Collision Matrix** | Xác định cặp layer được mô phỏng va chạm. | Khác với mask của phép truy vấn ground. |

**Scene mẫu:**

~~~text
Level01
├── Player (Layer: Player)
│   ├── Rigidbody2D: Dynamic, Gravity Scale = 3, Freeze Rotation Z
│   ├── CapsuleCollider2D: Is Trigger = false
│   ├── PlatformerController2D
│   ├── Visual (SpriteRenderer)
│   └── GroundCheck (Transform ở sát chân)
└── Ground (Layer: Ground)
    └── BoxCollider2D: Is Trigger = false
~~~

Dùng **1 Unity unit ≈ 1 đơn vị khoảng cách gameplay** theo quy ước dự án; giữ tỉ lệ scene, gravity và collider nhất quán. Với camera theo Rigidbody2D, thử bật **Interpolation** để giảm giật hình do render và physics có tần số khác nhau.

### Chọn cách thay đổi chuyển động

| Cách | Khi nên dùng | Giới hạn |
| --- | --- | --- |
| `body.linearVelocity = ...` | Cần điều khiển tốc độ arcade chính xác. | Ghi đè vận tốc có thể lấn át knockback/lực ngoài. |
| `body.AddForce(..., ForceMode2D.Force)` | Muốn tăng tốc bằng lực theo thời gian. | Phụ thuộc mass, gravity và damping. |
| `body.AddForce(..., ForceMode2D.Impulse)` | Muốn xung lực tức thời (bật nhảy, nổ). | Phụ thuộc mass, cần tính lực tương ứng. |
| `body.MovePosition(...)` | Đặc biệt phù hợp body **Kinematic** trong `FixedUpdate`. | Không thay thế logic gravity/va chạm cho Dynamic. |
| `transform.position += ...` | Object không do physics điều khiển. | Không phù hợp để lái Dynamic Rigidbody2D mỗi frame. |

Trong **Unity 6**, vận tốc 2D là `Rigidbody2D.linearVelocity` (đơn vị/giây); mã cho Unity Editor cũ có thể dùng tên `Rigidbody2D.velocity`. Đối chiếu đúng phiên bản đang sử dụng.

## 2. Input: đọc khi nào, áp dụng physics khi nào?

`Update` chạy theo frame hiển thị; `FixedUpdate` chạy theo timestep của vật lý (một cấu hình phổ biến là `Time.fixedDeltaTime = 0,02 s`). Không có bảo đảm mỗi `Update` tương ứng đúng một `FixedUpdate`.

~~~mermaid
flowchart LR
    A["Keyboard/Gamepad/Touch"] --> B["InputAction callback hoặc Update"]
    B --> C["Lưu moveAxis và jumpQueued"]
    C --> D["FixedUpdate: kiểm tra nền"]
    D --> E["Gán vận tốc, nhảy"]
    E --> F["Physics 2D: mô phỏng, contact"]
    F --> G["Render sprite và camera"]
~~~

- **Di chuyển** là trạng thái liên tục: đọc trục ngang `-1..1`, rồi áp dụng vào từng fixed tick.
- **Nhảy** là thao tác rời rạc: nhận nút nhấn trong callback `performed` hoặc `Update`, lưu cờ yêu cầu đến `FixedUpdate`.
- Với Input System xử lý trong **Dynamic Update**, không dựa riêng vào `WasPressedThisFrame` trong `FixedUpdate`; nếu lịch hai hệ lệch nhau, sự kiện ngắn có thể bị bỏ lỡ.
- Nếu nhiều lần nhấn trong cùng một tick phải tạo nhiều lệnh, dùng queue/counter có chính sách rõ; `bool` đơn giản sẽ gộp chúng.

**Sai thường gặp:**

~~~csharp
// Đang sử dụng Input System Dynamic Update:
private void FixedUpdate()
{
    if (jumpAction.WasPressedThisFrame())
        Jump(); // Có thể mất/nhận lặp sự kiện vì sai miền thời gian.
}
~~~

**Đúng hướng:** callback lưu ý định, `FixedUpdate` xử lý và clear cờ. Khi đặt `body.linearVelocity.x` bằng tốc độ mục tiêu, **không nhân thêm deltaTime**, vì đây đã là đơn vị/giây. Chỉ dùng `fixedDeltaTime` khi tính **bước gia tốc/thay đổi vị trí**.

## 3. Phát hiện nền: GroundCheck và LayerMask

### 3.1. Kiểm tra bằng vòng tròn dưới chân

Tạo một Empty GameObject `GroundCheck` làm con của Player, đặt sát **đáy** `CapsuleCollider2D`. Trên Player có field tham chiếu tới Transform này, một bán kính nhỏ và `LayerMask` chỉ chứa nền có thể đứng.

~~~csharp
bool isGrounded = Physics2D.OverlapCircle(
    groundCheck.position,
    groundRadius,
    groundLayers) != null;
~~~

`Physics2D.OverlapCircle` nhận tâm theo world space, bán kính và mask; trả một `Collider2D` phù hợp hoặc `null`. Đây là **phép truy vấn**, không phải lệnh tạo contact hay lực. <https://docs.unity3d.com/ScriptReference/Physics2D.OverlapCircle.html>

Các bước cấu hình:

1. Tạo Layer `Ground` hoặc `WorldGeometry`; gán cho sàn và nền đỡ nhân vật.
2. Đặt Player ở Layer `Player` khác với Ground.
3. Trong Inspector, chọn **chỉ Ground** ở `groundLayers`; nếu mask rỗng sẽ không tìm thấy nền.
4. Đặt `groundRadius` nhỏ hơn bề ngang collider; kiểm tra hình tròn gizmo trong Scene view.
5. Với ví dụ cơ bản, **không dùng trigger cho nền** và không để các trigger trang trí trên Ground. Query 2D có thể chạm trigger theo cấu hình physics, gây nhận nhầm nền.
6. Trong **Project Settings > Physics 2D**, bảo đảm cặp layer Player–Ground được phép va chạm. **Collision Matrix** và **LayerMask** là hai bộ lọc khác nhau.

**Giới hạn:** OverlapCircle chỉ xác nhận có Collider2D nằm trong vùng, **không xác nhận hướng bề mặt đang đỡ nhân vật**. Ở mép tường hoặc gần nền một chiều đang được xuyên qua, cảm biến có thể báo grounded sai. Dùng hình học và contact normal khi cần tiêu chuẩn chặt chẽ hơn.

### 3.2. Raycast kiểm tra hướng bề mặt

Một ray hướng xuống có thể trả `RaycastHit2D.normal`. Mặt sàn phẳng có normal gần `Vector2.up`; tường có normal gần trục X. Nếu giới hạn dốc tối đa là góc `θ` so với phương ngang, có thể chấp nhận:

\[
\mathbf{n}\cdot\mathbf{up} \ge \cos(\theta).
\]

Ví dụ giới hạn 45° tương ứng `normal.y ≥ 0,707`:

~~~csharp
using UnityEngine;

public sealed class WalkableGroundProbe : MonoBehaviour
{
    [SerializeField] private Transform rayOrigin;
    [SerializeField] private LayerMask groundLayers;
    [SerializeField, Min(0.01f)] private float rayLength = 0.30f;
    [SerializeField, Range(0f, 80f)] private float maxSlope = 45f;

    public bool HasWalkableGround()
    {
        if (rayOrigin == null)
            return false;

        RaycastHit2D hit = Physics2D.Raycast(
            rayOrigin.position, Vector2.down,
            rayLength, groundLayers);

        float minUp = Mathf.Cos(maxSlope * Mathf.Deg2Rad);
        return hit.collider != null &&
               hit.fraction > 0f &&
               hit.normal.y >= minUp;
    }
}
~~~

Đặt `rayOrigin` **nhích lên phía trên chân** để tránh bắt đầu bên trong collider. Unity có thể trả `hit.fraction == 0` khi ray bắt đầu **bên trong** Collider2D, với normal không phản ánh mặt đỡ thật; vì vậy ví dụ loại kết quả đó. Một ray giữa chân vẫn có thể **bỏ sót mép nền**; với nhân vật có bề rộng, cân nhắc hai ray ở hai cạnh, shape cast hoặc kiểm tra contact normal.

## 4. Tính vận tốc và độ cao nhảy

Với trọng lực xuống có độ lớn `g > 0`, vận tốc nhảy ban đầu `v₀ > 0`, bỏ qua lực khác và damping:

\[
t_{\text{đỉnh}}=\frac{v_0}{g},\qquad
h_{\text{đỉnh}}=\frac{v_0^2}{2g}.
\]

Trong một world 2D chỉ có gravity trục Y:

\[
g = |\text{Physics2D.gravity.y}|\times\text{Rigidbody2D.gravityScale}.
\]

**Ví dụ:** `Physics2D.gravity.y = -9,81`; `gravityScale = 3`; `jumpSpeed = 12`:

- `g = 29,43` unit/s².
- Thời gian tới đỉnh khoảng `12 / 29,43 ≈ 0,408 s`.
- Độ cao lý thuyết khoảng `144 / (2 × 29,43) ≈ 2,45 unit`.

Đây là **xấp xỉ từ mô hình liên tục**, không phải một kết quả đo Unity chắc chắn. Va chạm trần, solver, damping và fixed timestep sẽ ảnh hưởng kết quả thực.

~~~csharp
// Arcade: gán vận tốc Y để cú nhảy có độ mạnh ổn định.
Vector2 velocity = body.linearVelocity;
body.linearVelocity = new Vector2(velocity.x, jumpSpeed);

// Phương án khác: xung lực vật lý, chịu ảnh hưởng khối lượng.
body.AddForce(Vector2.up * jumpImpulse, ForceMode2D.Impulse);
~~~

Nếu muốn thay đổi vận tốc `Δv` bằng impulse và bỏ qua lực khác, công thức `J = mass × Δv` là điểm bắt đầu để tính xung lực. Không trộn hai phương án trong cùng một cú nhảy nếu chưa chủ đích thiết kế.

## 5. Controller 2D hoàn chỉnh: di chuyển + nhảy có dung sai

### 5.1. Coyote time và jump buffer

- **Coyote time:** sau khi rời mép nền, người chơi vẫn được nhảy một lần trong khoảng ngắn, ví dụ `0,10 s`.
- **Jump buffer:** một lệnh nhảy xảy ra **trước khi tiếp đất** được giữ ngắn, ví dụ `0,12 s`, và thực hiện khi có nền.
- **Chống nhảy lặp:** mỗi lần vào trạng thái đứng nền mới sẽ cấp lại một quyền nhảy; nhảy tiêu thụ quyền đó. Không đồng nghĩa với double jump.

Mẫu dưới đây dành cho **Unity 6 + Input System package**, có `Rigidbody2D Dynamic` và `Collider2D`. Mã tự tạo hai `InputAction` nên **không dùng một PlayerInput khác để xử lý lại chính các nút đó**.

Tạo `PlatformerController2D.cs`:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody2D), typeof(Collider2D))]
public sealed class PlatformerController2D : MonoBehaviour
{
    [Header("Run")]
    [SerializeField, Min(0f)] private float maxSpeed = 7f;
    [SerializeField, Min(0.01f)] private float acceleration = 50f;
    [SerializeField, Min(0.01f)] private float deceleration = 60f;

    [Header("Jump")]
    [SerializeField, Min(0f)] private float jumpSpeed = 12f;
    [SerializeField, Min(0f)] private float coyoteSeconds = 0.10f;
    [SerializeField, Min(0f)] private float bufferSeconds = 0.12f;

    [Header("Ground")]
    [SerializeField] private Transform groundCheck;
    [SerializeField, Min(0.01f)] private float groundRadius = 0.12f;
    [SerializeField] private LayerMask groundLayers;

    private Rigidbody2D body;
    private InputAction moveAction;
    private InputAction jumpAction;

    private float moveAxis;
    private float coyoteRemaining;
    private float bufferRemaining;
    private bool jumpQueued;
    private bool jumpConsumed;
    private bool wasGrounded;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();

        moveAction = new InputAction("Move", InputActionType.Value);
        moveAction.AddCompositeBinding("1DAxis")
            .With("Negative", "<Keyboard>/a")
            .With("Positive", "<Keyboard>/d");
        moveAction.AddCompositeBinding("1DAxis")
            .With("Negative", "<Keyboard>/leftArrow")
            .With("Positive", "<Keyboard>/rightArrow");
        moveAction.AddBinding("<Gamepad>/leftStick/x");

        jumpAction = new InputAction("Jump", InputActionType.Button);
        jumpAction.AddBinding("<Keyboard>/space");
        jumpAction.AddBinding("<Gamepad>/buttonSouth");
    }

    private void OnEnable()
    {
        jumpAction.performed += OnJumpPerformed;
        moveAction.Enable();
        jumpAction.Enable();
    }

    private void OnDisable()
    {
        jumpAction.Disable();
        moveAction.Disable();
        jumpAction.performed -= OnJumpPerformed;

        moveAxis = 0f;
        jumpQueued = false;
        bufferRemaining = 0f;
        coyoteRemaining = 0f;
        jumpConsumed = false;
        wasGrounded = false;
    }

    private void Update()
    {
        moveAxis = Mathf.Clamp(
            moveAction.ReadValue<float>(), -1f, 1f);
    }

    private void OnJumpPerformed(InputAction.CallbackContext context)
    {
        QueueJump();
    }

    // Có thể gọi từ nút touch khi người chơi nhấn xuống.
    public void QueueJump()
    {
        jumpQueued = true;
        bufferRemaining = bufferSeconds;
    }

    private void FixedUpdate()
    {
        if (groundCheck == null)
            return;

        bool grounded = Physics2D.OverlapCircle(
            groundCheck.position,
            groundRadius,
            groundLayers) != null;

        // Chỉ cấp lại quyền nhảy khi vừa chạm nền.
        if (grounded && !wasGrounded)
            jumpConsumed = false;

        coyoteRemaining = grounded
            ? coyoteSeconds
            : Mathf.Max(
                0f, coyoteRemaining - Time.fixedDeltaTime);

        wasGrounded = grounded;

        Vector2 velocity = body.linearVelocity;
        float targetX = moveAxis * maxSpeed;
        float rate = Mathf.Abs(moveAxis) > 0.01f
            ? acceleration : deceleration;

        velocity.x = Mathf.MoveTowards(
            velocity.x, targetX,
            rate * Time.fixedDeltaTime);

        bool mayJump = grounded || coyoteRemaining > 0f;

        if (jumpQueued && mayJump && !jumpConsumed)
        {
            velocity.y = jumpSpeed;
            jumpConsumed = true;
            jumpQueued = false;
            bufferRemaining = 0f;
            coyoteRemaining = 0f;
        }
        else if (jumpQueued)
        {
            bufferRemaining -= Time.fixedDeltaTime;
            if (bufferRemaining <= 0f)
                jumpQueued = false;
        }

        body.linearVelocity = velocity;
    }

    private void OnDrawGizmosSelected()
    {
        if (groundCheck == null)
            return;

        Gizmos.color = Color.yellow;
        Gizmos.DrawWireSphere(
            groundCheck.position, groundRadius);
    }

    private void OnDestroy()
    {
        moveAction?.Dispose();
        jumpAction?.Dispose();
    }
}
~~~

### 5.2. Vì sao thiết kế như vậy?

1. `Move` là **trạng thái liên tục** đọc trong `Update`. `Jump` nhận `performed` một lần khi đủ điều kiện press, không chờ `FixedUpdate` để phát hiện cạnh nhấn.
2. `FixedUpdate` áp dụng X bằng `Mathf.MoveTowards` với tốc độ thay đổi `acceleration/deceleration × fixedDeltaTime`, nhưng không tự xóa vận tốc rơi theo Y.
3. Nhảy gán `velocity.y = jumpSpeed`. Nếu trước đó đang rơi, cú nhảy vẫn tạo cùng vận tốc bật lên, đúng thiết kế arcade.
4. `jumpConsumed` ngăn nhảy hai lần khi GroundCheck còn chạm mặt nền ngay sau khi vừa bật nhảy.
5. `coyoteRemaining` tính theo **thời gian physics**; `bufferRemaining` hết hạn khi đi qua các fixed ticks. Giá trị buffer `0` vẫn cho một lần thử ở fixed tick kế tiếp.
6. Khi component disable, trạng thái input được reset: không giữ một lệnh Jump đã bấm trước khi đưa object vào pool.
7. `OnDestroy` giải phóng các action đã tự tạo. Nếu project dùng action do `PlayerInput` sở hữu, không tự dispose action của hệ thống khác.
8. Mẫu là **arcade**: đặt vận tốc X liên tục có thể làm giảm tác dụng knockback, ma sát, moving platform và lực ngoài. Với game có lực phức tạp, cần mô hình vận tốc/lực riêng.

**Cấu hình Inspector:** gán `GroundCheck`, LayerMask Ground, Rigidbody2D Dynamic + Gravity Scale 3 + Freeze Rotation Z, CapsuleCollider2D không trigger; sàn BoxCollider2D không trigger. Trong **Input System Package Settings**, dùng chế độ update phù hợp với cách đọc input trong ví dụ (thông thường Dynamic Update).

### 5.3. Mở rộng cảm giác nhảy

Nếu muốn **giữ nút thì nhảy cao, nhả sớm thì nhảy thấp**, đọc sự kiện `Jump.canceled`, ghi cờ `jumpReleased` và xử lý trong `FixedUpdate`:

~~~csharp
// Đoạn gợi ý cho FixedUpdate khi đã theo dõi jumpReleased:
if (jumpReleased && body.linearVelocity.y > 0f)
{
    Vector2 velocity = body.linearVelocity;
    velocity.y *= 0.5f; // Hệ số ví dụ để "cắt" cú nhảy.
    body.linearVelocity = velocity;
}
jumpReleased = false;
~~~

Đoạn trên **chưa phải một script hoàn chỉnh**: cần khai báo `jumpReleased`, đăng ký/hủy `jumpAction.canceled`, thử trường hợp tap nhả trong cùng frame và xác định cách cắt Jump nếu nhả trước fixed tick. Đừng chỉ đưa điều chỉnh vận tốc vào callback input mà bỏ qua lịch physics.

## 6. Các trường hợp cần giải pháp bổ sung

### Dốc và cạnh tường

Vòng tròn dưới chân có thể chạm cạnh tường hoặc bề mặt quá dốc. Với game phức tạp, sử dụng **contact normal/shape cast** để chỉ cho grounded khi tiếp xúc một bề mặt đủ hướng lên. Có thể đọc `Collision2D.GetContact(i).normal`, hoặc dùng ray/cast. Nếu theo dõi nhiều contact từ nhiều collider, đừng đặt `grounded = false` ngay khi rời một collider trong khi vẫn đứng trên collider khác.

### Moving platform

Nền di chuyển thường dùng `Rigidbody2D Kinematic` với `MovePosition` trong `FixedUpdate`. Player cần kế thừa **chuyển động nền** theo cơ chế rõ ràng: delta vị trí nền, tốc độ nền hoặc constraint. Không giả định `player.transform.parent = platform.transform` luôn an toàn với Rigidbody2D Dynamic. Thử chuyển động ngang, dọc, đổi chiều, nhảy khỏi nền và tiếp đất trở lại.

### Nền một chiều

`PlatformEffector2D` cho phép thiết kế **one-way collision**, nhưng một cảm biến `OverlapCircle` có thể nhận collider nền **ngay cả khi physics đang bỏ qua contact từ phía dưới**. Khi hỗ trợ nền một chiều, ground detection phải phù hợp **hướng bề mặt, hướng rơi và contact đang thực sự đỡ người chơi**. Với thao tác thả xuống, tạm bỏ contact với đúng platform theo cơ chế được quản lý rồi khôi phục, không tắt toàn bộ collision matrix cho mọi nhân vật.

### Vật lý và hình ảnh

- **Tường bám dính:** kiểm tra `PhysicsMaterial2D.friction` và mô hình đẩy ngang; giảm friction chỉ giải quyết một phần.
- **Xuyên nền ở tốc độ cao:** kiểm tra Collision Detection phù hợp, kích thước collider và timestep; `Continuous` có thể hỗ trợ trường hợp cụ thể nhưng không bảo đảm chữa mọi lỗi.
- **Sprite/camera rung:** thử Rigidbody2D Interpolation, xử lý camera theo chu kỳ thích hợp và đo frame time. Không nhầm giật hình với input không được nhận.
- **Input touch:** gọi `QueueJump()` từ nút UI **khi nhấn xuống** nếu cần phản hồi nhanh, thay vì chỉ dùng `Button.onClick` phát khi nhả. Tích hợp EventSystem và `InputSystemUIInputModule` đúng cấu hình.

## 7. Kiểm thử và chẩn đoán

| Tình huống | Thao tác | Kết quả cần đạt |
| --- | --- | --- |
| Sàn phẳng | Đi trái/phải, dừng, nhảy | Tăng/giảm tốc rõ, không xuyên nền, nhảy đúng một lần. |
| Rời mép | Bấm sau khi rời trong `0,10 s` và trễ hơn | Trong cửa sổ coyote thì được nhảy; ngoài cửa sổ thì không. |
| Tiếp đất | Bấm trước khi chạm nền trong `0,12 s` | Jump buffer thực hiện cú nhảy khi chạm nền. |
| Giữ Jump | Giữ nút qua nhiều physics tick | Không tự nhảy lặp vì giữ nút. |
| Tường | Nhảy sát vách | Không được nhận nhầm grounded từ cạnh tường. |
| Dốc | Đi trên mặt dốc 30–45° | Grounded phản ánh góc được phép đi theo thiết kế. |
| Nền một chiều | Nhảy từ dưới lên, đứng, thả xuống | Collider effector và ground check có cùng quy tắc. |
| Moving platform | Đứng/nhảy trên nền đang chạy | Không trượt sai hoặc cộng vận tốc nền nhiều lần. |
| 30/60/120 FPS | Lặp thao tác nhảy nhanh | Không bị miss/double do chênh `Update/FixedUpdate`. |
| Object pooling | Disable/enable Player | Không còn input cũ hoặc đăng ký `performed` trùng. |

**Quy trình gỡ lỗi:**

1. **Không di chuyển:** kiểm tra Input System package, `moveAction.Enable`, binding, `moveAxis`, Rigidbody2D body type.
2. **Không nhảy:** xem Gizmo GroundCheck, groundLayers, collider/trigger, sự kiện `performed` và `jumpConsumed`.
3. **Nhảy hụt:** kiểm tra domain Input System, buffering, fixed timestep, layer mask và contact.
4. **Nhảy cạnh tường:** thay kiểm tra hiện diện collider bằng normal/shape cast.
5. **Rung hoặc chậm:** xem interpolation, contact solver, CPU/GPU và physics profiler; không in `Debug.Log` mỗi fixed tick khi đo FPS.

## 8. Bài thực hành: hoàn thiện Player prefab

### Dữ kiện

Xây scene 2D platformer có Player cao khoảng **1,8 unit**, sàn phẳng, một bậc cao **0,5 unit**, dốc **30°**, một tường đứng, nền một chiều và một nền di động. Thử các thông số **khởi đầu**, chưa phải mức tối ưu chung:

| Thuộc tính | Giá trị |
| --- | ---: |
| `maxSpeed` | `7 unit/s` |
| `acceleration/deceleration` | `50 / 60 unit/s²` |
| `Physics2D.gravity.y` | `-9,81 unit/s²` |
| `gravityScale` | `3` |
| `jumpSpeed` | `12 unit/s` |
| `coyoteSeconds` | `0,10 s` |
| `bufferSeconds` | `0,12 s` |
| `groundRadius` | `0,12 unit` |
| `Time.fixedDeltaTime` | `0,02 s` |

**Yêu cầu thực hiện:**

1. Tạo prefab Player với `Rigidbody2D` Dynamic, `CapsuleCollider2D`, `GroundCheck`; phân biệt layer Player và Ground.
2. Dùng `PlatformerController2D`, chạy bằng bàn phím và gamepad (khi có). Kiểm tra cờ Jump được xử lý đúng một lần.
3. Tính `g`, thời gian lên đỉnh và độ cao nhảy theo công thức ở mục 4; đo thực tế trong Play Mode để so sánh.
4. Bấm Jump trước khi tiếp đất, sau khi rời mép, thử thời gian ở trong và ngoài cửa sổ buffer/coyote.
5. Đặt chân nhân vật sát mép tường để quan sát giới hạn `OverlapCircle`; thêm phép kiểm tra normal phù hợp.
6. Thử dốc 30°, nền một chiều và moving platform; ghi lỗi về contact, trượt và va chạm.
7. Thử 30/60/120 FPS với fixed timestep giữ nguyên; đếm miss/double Jump.
8. Nếu có thiết bị đích, build và thử điều khiển, camera, animation/âm thanh phản hồi; đo frame time với Unity Profiler.

**Tự đối chiếu:** `g = 29,43`, `t_đỉnh ≈ 0,408 s` và `h_đỉnh ≈ 2,45 unit` khi không có lực/va chạm khác. Có LayerMask Ground đúng, không tự nhận Player là nền, không nhân thời gian hai lần vào vận tốc, và không lẫn `Physics2D` với `Physics` 3D.

## 9. Ghi nhớ

Một controller 2D bền vững cần **input đúng lịch**, **vận tốc hoặc lực đúng mô hình**, **ground check đúng hình học** và **test đúng tình huống biên**. `OverlapCircle` là điểm bắt đầu đơn giản, còn dốc, tường, moving platform và one-way platform cần xác nhận contact/bề mặt kỹ hơn. Coyote time và jump buffer làm điều khiển dễ chịu hơn nhưng không thay thế grounded logic đúng. Mọi điều chỉnh nên được kiểm chứng trên prefab, scene và thiết bị mục tiêu.

## Tài liệu tham khảo chính thức

1. Unity, [Rigidbody2D](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Rigidbody2D.html) và [Rigidbody2D.linearVelocity](https://docs.unity3d.com/ScriptReference/Rigidbody2D-linearVelocity.html): body 2D, vận tốc, gravity.
2. Unity, [Rigidbody2D.AddForce](https://docs.unity3d.com/ScriptReference/Rigidbody2D.AddForce.html) và [ForceMode2D.Impulse](https://docs.unity3d.com/ScriptReference/ForceMode2D.Impulse.html): lực và xung lực.
3. Unity, [Rigidbody2D.MovePosition](https://docs.unity3d.com/ScriptReference/Rigidbody2D.MovePosition.html): di chuyển body, đặc biệt kinematic.
4. Unity, [Physics2D.OverlapCircle](https://docs.unity3d.com/ScriptReference/Physics2D.OverlapCircle.html) và [Physics2D.Raycast](https://docs.unity3d.com/ScriptReference/Physics2D.Raycast.html): ground query, normal và giới hạn ray bắt đầu bên trong collider.
5. Unity, [Rigidbody2D body types](https://docs.unity3d.com/Manual/rigidbody2D-body-types.html): Dynamic, Kinematic và Static.
6. Unity, [PlatformEffector2D](https://docs.unity3d.com/ScriptReference/PlatformEffector2D.html): nền một chiều.
7. Unity, [2D game creation workflow](https://docs.unity3d.com/6000.1/Documentation/Manual/2d-game-creation-wokflow.html): Collider2D và trigger.
8. Unity Input System, [Actions](https://docs.unity.cn/Packages/com.unity.inputsystem%401.11/manual/Actions.html): InputAction, binding, performed, lifecycle.

> Các ví dụ hướng tới **Unity 6 + Input System package**. Nếu dùng Editor hoặc package khác, cần đối chiếu API, chạy thử và kiểm tra bản build trên thiết bị đích. Content QA chuyên môn được thực hiện ở STEP 6.
