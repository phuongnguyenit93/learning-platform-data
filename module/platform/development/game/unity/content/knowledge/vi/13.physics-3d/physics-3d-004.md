# Đồng bộ điều khiển vật lý với FixedUpdate

> **Chương:** Vật lý 3D  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; viết hành vi C#/MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vòng cập nhật theo khung hình (`Update`) với bước mô phỏng vật lý (`FixedUpdate`) và giải thích vì sao chúng không chạy theo tỷ lệ 1:1.
2. Đưa **đọc input** và các quyết định theo frame vào nơi phù hợp, đồng thời áp dụng lực, xung lực và điều khiển `Rigidbody` tại bước vật lý.
3. Dùng `Time.fixedDeltaTime` đúng đơn vị; không nhân thời gian hai lần khi gọi `AddForce`.
4. Thiết lập `Rigidbody`, `Collider`, **interpolation** và chế độ phát hiện va chạm cho đối tượng 3D di chuyển.
5. Viết một bộ điều khiển có **input đệm** và `FixedUpdate` độc lập với hệ đọc phím; kiểm tra được chuyển động khi FPS và tần số physics khác nhau.
6. Chẩn đoán hiện tượng mất nút nhảy, chuyển động giật, xuyên vật cản, sai tốc độ hoặc tăng tải CPU trên thiết bị đích.

## 1. Hai nhịp cập nhật không giống nhau

Unity vừa phải dựng hình, đọc tương tác, chạy script, vừa phải giải bài toán chuyển động và tiếp xúc của vật thể. Hai nhóm công việc này không nhất thiết thực hiện với cùng nhịp:

| Vòng cập nhật | Được gọi khi nào? | Công việc phù hợp |
| --- | --- | --- |
| `Update()` | Thường một lần mỗi frame được render, thời gian giữa các frame biến động. | Đọc nút nhấn tức thời, xử lý camera/UI, cập nhật trạng thái đầu vào, logic không thuộc bước vật lý. |
| `FixedUpdate()` | Theo **fixed timestep** của vòng vật lý tự động; có thể chạy 0, 1 hoặc nhiều lần giữa hai frame. | Áp dụng `Rigidbody.AddForce`, `MovePosition`, tính toán lực/điều khiển vật lý theo bước cố định. |
| Bước mô phỏng physics | Trong luồng vật lý tự động, Unity xử lý lực, tốc độ, tiếp xúc và phản ứng. | Do physics engine thực hiện; các callback `OnCollision...`/`OnTrigger...` phản ánh kết quả tương tác. |
| `LateUpdate()` | Sau `Update()` trong chu kỳ frame thông thường. | Camera theo nhân vật hoặc chỉnh hiển thị sau khi logic frame cập nhật; không thay cho bước mô phỏng vật lý. |

Trong nhiều dự án, **Fixed Timestep mặc định là 0,02 giây**, tương đương khoảng 50 bước vật lý mỗi giây mô phỏng. Đây là **giá trị cấu hình**, không phải cam kết mọi thiết bị luôn chạy 50 bước thực tế mỗi giây. Khi FPS render 60, một frame dài khoảng 0,0167 giây; khi FPS 30, một frame dài khoảng 0,0333 giây. Vì vậy, không nên kỳ vọng `Update` và `FixedUpdate` xen kẽ đều đặn.

```mermaid
sequenceDiagram
    participant F as Frame/render loop
    participant U as Update: lấy ý định
    participant X as FixedUpdate: điều khiển
    participant P as Physics simulation
    F->>U: Nhận hướng và nút bấm
    Note over F,P: Tùy thời gian tích lũy, một frame có thể đi kèm 0 hoặc nhiều bước fixed
    F->>X: Khi đến fixed timestep
    X->>P: Áp lực/xung lực lên Rigidbody
    P-->>F: Trạng thái vật lý mới
    F->>F: Render; có thể nội suy hình ảnh
```

**Quy tắc thực hành:** lấy input ở vòng thích hợp với backend input đang dùng; **giữ lại ý định người chơi**; áp dụng thay đổi physics trong `FixedUpdate`. Việc đưa mọi dòng code vào `FixedUpdate` không làm hệ thống “chuẩn vật lý” hơn: đọc phím tức thời sai nơi có thể khiến thao tác bị bỏ lỡ.

## 2. Fixed Timestep, delta time và đơn vị

Vào **Edit > Project Settings > Time**, bạn sẽ thấy các lựa chọn như **Fixed Timestep** và **Maximum Allowed Timestep** (tên/vị trí có thể khác chút giữa các phiên bản Unity). `Time.deltaTime` trong `Update()` mô tả khoảng thời gian giữa các frame; `Time.fixedDeltaTime` là độ dài bước thời gian cố định dùng cho vật lý. Khi viết phép tích phân chuyển động thủ công theo mỗi bước, sử dụng đúng \(\Delta t\) của vòng đó.

Ví dụ một đối tượng di chuyển liên tục với tốc độ 4 đơn vị/giây, nếu tính **quãng đường của một bước fixed 0,02 giây**:

\[
\Delta x = v\,\Delta t = 4\times0.02 = 0.08\;\text{đơn vị}.
\]

Sau tổng cộng 50 bước tương đương 1 giây **thời gian mô phỏng**, tổng quãng đường lý tưởng là 4 đơn vị nếu không có cản trở hay gia tốc khác. Trong physics thực, gia tốc, ma sát, va chạm và tốc độ thay đổi có thể làm quãng đường khác đi.

### Cách dùng thời gian với các API khác nhau

| Cách điều khiển | Ví dụ | Có tự nhân `fixedDeltaTime` trước lời gọi không? |
| --- | --- | --- |
| Dịch chuyển kinematic theo tốc độ | `rb.MovePosition(rb.position + direction * speed * Time.fixedDeltaTime)` | **Có**, vì đang tính khoảng cách từ tốc độ (đơn vị/giây). |
| Áp lực liên tục | `rb.AddForce(force, ForceMode.Force)` | **Không**, physics engine tích phân lực theo bước thời gian. |
| Áp gia tốc | `rb.AddForce(acceleration, ForceMode.Acceleration)` | **Không**, API đã mô tả gia tốc trên đơn vị thời gian. |
| Áp xung lực một lần | `rb.AddForce(impulse, ForceMode.Impulse)` | **Không**, đây là xung lực (N·s), không phải lực mỗi giây. |
| Thay đổi tốc độ một lần | `rb.AddForce(deltaVelocity, ForceMode.VelocityChange)` | **Không** nhân thêm, **nếu** đối số đã là \(\Delta v\) mong muốn. |

Lỗi điển hình là gọi `AddForce(force * Time.fixedDeltaTime, ForceMode.Force)` **ở mỗi FixedUpdate**: `ForceMode.Force` đã được hệ vật lý tích phân theo timestep nên cách này làm tác động của lực nhỏ hơn dự kiến và phụ thuộc thời gian sai cách. Ngược lại, khi tính \(\Delta v = a\Delta t\) rồi truyền `ForceMode.VelocityChange`, chỉ nhân \(\Delta t\) **một lần tại bước tính \(\Delta v\)**.

## 3. Cấu hình Rigidbody 3D trước khi lập trình

Tạo scene 3D đơn giản có sàn `Ground` và một Capsule `Player`:

1. Đặt sàn bằng Cube có `BoxCollider`, ví dụ tâm `(0, -0.5, 0)` và kích thước `(20, 1, 20)`; mặt trên nằm ở Y = 0. Đánh dấu layer riêng `Ground`.
2. Đặt Capsule `Player` ở `(0, 1, 0)`, giữ `CapsuleCollider`, thêm **`Rigidbody` 3D**; bật **Use Gravity**, tắt **Is Kinematic** vì bài đầu dùng **dynamic body**.
3. Dùng **Constraints > Freeze Rotation X và Z** để nhân vật không lật khi chạm sàn; giữ hướng quay Y nếu muốn xoay nhân vật.
4. Tạo child `GroundCheck` gần đáy capsule, ví dụ local position `(0, -0.98, 0)` với kích thước Capsule mặc định cao 2 đơn vị và scale bằng 1. Nó chỉ đánh dấu điểm kiểm tra tiếp đất, **không cần collider riêng**.
5. Đặt **Collision Detection** phù hợp tốc độ (bắt đầu từ Discrete), thiết lập **Interpolation** theo mục 8 nếu hình ảnh rung, và kiểm tra ma trận collision layer.

| Component / lựa chọn | Ý nghĩa | Lưu ý khi chọn |
| --- | --- | --- |
| `Rigidbody` | Vật thể 3D được physics engine quản lý. | Dùng cùng `Collider` 3D, không nhầm với `Rigidbody2D`/`Collider2D`. |
| `Is Kinematic = false` | Body động chịu tác động từ lực, trọng lực và tiếp xúc vật lý. | Phù hợp ví dụ nhân vật dùng `AddForce`. |
| `Is Kinematic = true` | Body được điều khiển bằng chuyển động đã chỉ định, không được lực thông thường đẩy theo cách body động. | Phù hợp một số nền tảng di chuyển, cửa tự động; dùng `MovePosition` có chủ đích. |
| Freeze Rotation | Giới hạn một số trục quay. | Giúp capsule đứng thẳng; không thay thế logic di chuyển. |
| `Interpolation` | Làm mượt **biểu diễn** vị trí giữa các bước physics. | Không tăng số bước mô phỏng thực tế. |

Không có `Rigidbody` thì một `Collider` tĩnh phù hợp cho sàn/tường. Nếu cố di chuyển một static collider liên tục bằng `transform.position`, physics engine phải cập nhật hình học/tiếp xúc ngoài ý muốn. Với đối tượng chuyển động có tương tác vật lý, hãy chọn body type và API điều khiển đúng mục tiêu.

## 4. Thiết kế luồng điều khiển: ý định và vận động

Một cách tổ chức dễ mở rộng là tách **bộ đọc input** khỏi **motor vật lý**:

```mermaid
flowchart LR
    K[Bàn phím / Input System / AI] --> I[Bộ đọc ý định mỗi frame]
    I --> B[Giữ MoveInput và yêu cầu Jump]
    B --> M[PhysicsMotor3D.FixedUpdate]
    M --> R[Rigidbody.AddForce]
    R --> P[Physics solver và Collider]
    P --> V[Transform / renderer / camera]
```

Với chuyển động liên tục, `MoveInput` là trạng thái mới nhất (ví dụ vector WASD). Với nút **nhấn một lần** như Jump, cần giữ một yêu cầu chờ tới bước fixed kế tiếp. Nếu chỉ đọc `Input.GetKeyDown(KeyCode.Space)` ngay trong `FixedUpdate`, một lần nhấn–nhả ngắn giữa hai bước vật lý có thể bị mất. Ngược lại, `Input.GetKey(KeyCode.Space)` trong mỗi bước có thể khiến một hành động đáng ra chỉ chạy một lần bị thực hiện nhiều lần.

Hai script sau minh họa luồng hoạt động. **Motor không phụ thuộc hệ input nào**; bridge sử dụng Input Manager cũ để người học có thể thử nhanh, với điều kiện tương thích ở mục 6.

## 5. Mã C#: motor dùng Rigidbody và FixedUpdate

Tạo file **`PhysicsMotor3D.cs`** và gắn lên Capsule `Player`. Ví dụ mô phỏng nhân vật 3D trên mặt đất XZ, sử dụng `ForceMode.VelocityChange` để giới hạn mức **thay đổi vận tốc ngang trên mỗi bước**. Đây là điều khiển kiểu arcade, không phải mô phỏng lực ngoài đời thực.

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class PhysicsMotor3D : MonoBehaviour
{
    [Header("Horizontal movement")]
    [SerializeField, Min(0f)] private float maxSpeed = 5f;
    [SerializeField, Min(0f)] private float acceleration = 25f;

    [Header("Jump")]
    [SerializeField, Min(0f)] private float jumpVelocityChange = 5f;
    [SerializeField] private Transform groundCheck;
    [SerializeField, Min(0.01f)] private float groundRadius = 0.15f;
    [SerializeField] private LayerMask groundLayers;

    private Rigidbody body;
    private Vector2 moveInput;
    private bool jumpQueued;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();

        if (groundCheck == null)
            Debug.LogWarning("Chưa gán GroundCheck: Jump bị vô hiệu.", this);

        if (body.isKinematic)
            Debug.LogWarning("Motor này dành cho Rigidbody dynamic.", this);
    }

    // Có thể được gọi từ Update, callback Input System hoặc AI.
    public void SetMoveInput(Vector2 input)
    {
        moveInput = Vector2.ClampMagnitude(input, 1f);
    }

    public void QueueJump()
    {
        jumpQueued = true;
    }

    public void ClearInput()
    {
        moveInput = Vector2.zero;
        jumpQueued = false;
    }

    private void OnDisable()
    {
        ClearInput();
    }

    private void FixedUpdate()
    {
        if (body.isKinematic)
        {
            jumpQueued = false;
            return;
        }

        // XZ theo trục world; motor không tự xoay theo camera.
        Vector3 desiredVelocity =
            new Vector3(moveInput.x, 0f, moveInput.y) * maxSpeed;

        // Tốc độ tại tâm khối lượng; không cần API velocity
        // có thể khác tên giữa các phiên bản Unity.
        Vector3 currentVelocity =
            body.GetPointVelocity(body.worldCenterOfMass);
        Vector3 horizontalVelocity =
            new Vector3(currentVelocity.x, 0f, currentVelocity.z);

        // Đổi vận tốc tối đa a * dt cho mỗi bước fixed.
        Vector3 deltaVelocity = Vector3.ClampMagnitude(
            desiredVelocity - horizontalVelocity,
            acceleration * Time.fixedDeltaTime);

        body.AddForce(deltaVelocity, ForceMode.VelocityChange);

        // Yêu cầu nhảy chỉ được xử lý một lần tại bước physics.
        if (jumpQueued)
        {
            jumpQueued = false;

            bool grounded = groundCheck != null && Physics.CheckSphere(
                groundCheck.position,
                groundRadius,
                groundLayers,
                QueryTriggerInteraction.Ignore);

            if (grounded)
                body.AddForce(Vector3.up * jumpVelocityChange,
                              ForceMode.VelocityChange);
        }
    }
}
```

**Giải thích những lựa chọn quan trọng:**

- `desiredVelocity` là vận tốc ngang mong muốn theo **world XZ** (đơn vị/giây). `ClampMagnitude` tránh đi chéo nhanh hơn mức `maxSpeed` khi nhấn hai phím cùng lúc.
- `GetPointVelocity(body.worldCenterOfMass)` đọc vận tốc tại tâm khối lượng. Điều này tránh lệ thuộc tên API vận tốc tuyến tính (`velocity` ở nhiều phiên bản trước, `linearVelocity` trong các phiên bản Unity mới); nếu dùng API tuyến tính trực tiếp, phải đối chiếu phiên bản đang cài.
- `deltaVelocity` bị giới hạn bởi `acceleration * Time.fixedDeltaTime`, nên với gia tốc 25 đơn vị/giây² và bước 0,02 giây, motor có thể sửa tối đa **0,5 đơn vị/giây vận tốc ngang cho mỗi bước**. `VelocityChange` nhận trực tiếp \(\Delta v\), vì vậy **không nhân thời gian thêm lần nữa** trong `AddForce`.
- Bộ điều khiển chỉ can thiệp vận tốc **ngang XZ**; trọng lực và xung lực nhảy xử lý theo Y. Motor phản hồi khi có lực va chạm; vì nó chủ động kéo vận tốc về giá trị mong muốn, có thể làm giảm hiệu ứng bị đẩy ngang. Đó là đánh đổi cần tinh chỉnh theo gameplay.
- `jumpQueued` được đặt về `false` sau khi xử lý, kể cả khi nhân vật chưa tiếp đất. Nhờ vậy một lần nhấn không tự phát lại ở thời điểm tiếp đất sau đó. Nếu muốn *jump buffering* giữ nút trong một khoảng ngắn, cần lưu thời điểm hết hạn, không để cờ tồn tại vô hạn.
- `Physics.CheckSphere` kiểm tra có collider trên `groundLayers` chạm vùng chân hay không. Hãy đặt **Ground** vào layer riêng, **Player ở layer khác**; nếu cho collider của Player lọt vào mask, nó có thể tự được nhận là mặt đất. Script không kiểm tra độ dốc hay mặt phẳng tiếp xúc, nên chỉ là ví dụ căn bản.

`[RequireComponent]` bảo đảm GameObject có `Rigidbody` khi thêm script theo quy trình thông thường; nó không bảo đảm `groundCheck`, layer, gravity hay constraints được cấu hình đúng. Những dữ liệu đó cần gán trong Inspector.

## 6. Mã C#: đọc input theo frame rồi chuyển cho motor

Tạo **`LegacyMotorInput3D.cs`** và gắn lên **cùng GameObject** với motor. Đây là **bridge dành cho dự án đang bật Input Manager (Old) hoặc Both** trong **Project Settings > Player > Active Input Handling**, không phải bridge cho chế độ New-only.

```csharp
using UnityEngine;

[RequireComponent(typeof(PhysicsMotor3D))]
public sealed class LegacyMotorInput3D : MonoBehaviour
{
    private PhysicsMotor3D motor;

    private void Awake()
    {
        motor = GetComponent<PhysicsMotor3D>();
    }

    private void Update()
    {
        float horizontal = Input.GetAxisRaw("Horizontal");
        float vertical = Input.GetAxisRaw("Vertical");

        motor.SetMoveInput(new Vector2(horizontal, vertical));

        if (Input.GetKeyDown(KeyCode.Space))
            motor.QueueJump();
    }

    private void OnDisable()
    {
        if (motor != null)
            motor.ClearInput();
    }
}
```

Những tên trục `Horizontal`/`Vertical` phải tồn tại trong Input Manager của dự án; không giả định một Project đã tùy chỉnh vẫn giữ các trục mặc định. Với **New Input System**, thay bridge bằng bộ đọc `InputAction`:

- Action `Move` kiểu **Value/Vector2** cung cấp vector; bridge nhận/cập nhật vector rồi gọi `motor.SetMoveInput(value)`.
- Action `Jump` kiểu **Button**: ở pha nhấn phù hợp, bridge gọi `motor.QueueJump()` **một lần**.
- Bridge đăng ký callback trong `OnEnable`, hủy trong `OnDisable`; khi mất quyền điều khiển, gọi `ClearInput`.

Không cần đổi `PhysicsMotor3D` khi thay bàn phím bằng gamepad, cảm ứng hoặc AI. Đó là lợi ích trực tiếp của việc tách **ý định điều khiển** khỏi **cơ chế vật lý**.

### Thiết lập và chạy thử

1. Trên `Player`, thêm hai script trên; kéo `GroundCheck` child vào motor, chọn mask **chỉ chứa layer Ground**.
2. Đặt `Max Speed = 5`, `Acceleration = 25`, `Jump Velocity Change = 5`, `Ground Radius = 0.15`. Để Rigidbody **dynamic**, bật gravity và freeze rotation X/Z.
3. Nhấn Play, dùng W/A/S/D để di chuyển trên XZ và **Space** để nhảy; không di chuyển Player bằng `transform.position` ở một script khác.
4. Xác nhận nhân vật không thể nhảy vô hạn khi đang trên không. Thay đổi FPS render hoặc fixed timestep theo mục 9 để so sánh; giữ những giá trị thay đổi trong phạm vi hợp lý và trả về sau khi thử.

## 7. Dynamic, kinematic và CharacterController: chọn đúng công cụ

Không nên dùng `AddForce` để điều khiển mọi đối tượng 3D. Nhu cầu gameplay và dạng va chạm mới quyết định API:

| Đối tượng | Cách điều khiển phù hợp | Điều cần tránh |
| --- | --- | --- |
| **Rigidbody dynamic** chịu lực/va chạm | `AddForce`, `AddTorque`, hoặc điều khiển vận tốc có chủ đích ở bước vật lý. | Gán `transform.position` mỗi frame để xuyên qua solver. |
| **Rigidbody kinematic** chuyển theo quỹ đạo xác định | `MovePosition`/`MoveRotation` trong bước fixed cho chuyển động mô phỏng theo quỹ đạo. | Mong `AddForce` tự đẩy body kinematic như dynamic. |
| **CharacterController** | `CharacterController.Move` với thuật toán vận động nhân vật riêng. | Coi nó là Rigidbody nhận xung lực và trọng lực tự động. |
| **Vật trang trí thuần Transform** | Chỉnh Transform trong `Update`/animation khi không cần mô phỏng Rigidbody. | Thêm Rigidbody chỉ vì đối tượng có chuyển động hình ảnh. |

Ví dụ đối tượng **kinematic** di chuyển thẳng với vận tốc `speed` trên trục world X (đặt script lên Rigidbody có `Is Kinematic = true`):

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class KinematicPlatform3D : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 2f;
    private Rigidbody body;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
    }

    private void FixedUpdate()
    {
        Vector3 next = body.position
            + Vector3.right * (speed * Time.fixedDeltaTime);
        body.MovePosition(next);
    }
}
```

Đây chỉ là demo hướng đi thẳng; nền tảng thực tế nên có điểm đầu/cuối, đổi chiều và xác định cách nó tác động lên nhân vật đứng trên nó. Đừng đồng thời gắn `PhysicsMotor3D` của mục 5 lên chính Rigidbody kinematic này.

## 8. Vì sao nhìn giật dù physics chạy đúng nhịp?

Một Rigidbody có thể cập nhật ở 50 bước/giây trong khi màn hình hiển thị ở 60, 90 hoặc 120 FPS. Nếu render đúng các vị trí vật lý rời rạc, chuyển động có thể trông rung dù mô phỏng hợp lý.

**Rigidbody Interpolation** là công cụ giúp làm mượt biểu diễn vị trí/quay giữa các bước physics:

- **None:** không nội suy, hữu ích để chẩn đoán chuyển động vật lý thô.
- **Interpolate:** nội suy giữa các trạng thái physics, thường mượt hơn ở FPS render cao hơn tần số physics nhưng có độ trễ biểu diễn nhỏ.
- **Extrapolate:** dự đoán dựa trên trạng thái/động lượng gần nhất; có thể vượt quá vị trí đúng khi gặp va chạm hoặc đổi hướng đột ngột.

Interpolation **không tăng độ chính xác va chạm**, không thay đổi nhịp mô phỏng và không sửa lỗi input. Khi Unity/physics quản lý Transform của Rigidbody có interpolation, nên tránh để script khác liên tục ghi Transform ngoài cơ chế đã chọn; các thao tác teleport cần đồng bộ theo quy trình phù hợp và khi cần có thể phải gọi `Physics.SyncTransforms()` ở tình huống cụ thể, thay vì xem nó là phương án gọi mỗi frame.

### Collision Detection

Nếu vật thể nhỏ, di chuyển nhanh xuyên qua collider mỏng, nguyên nhân thường là **tunneling** giữa hai bước vật lý. Có thể cân nhắc các chế độ **Continuous/Continuous Dynamic/Continuous Speculative** phù hợp loại Rigidbody và phiên bản Unity; chúng có khả năng và chi phí khác nhau. Ngoài ra, kiểm tra kích thước collider, tốc độ, `Fixed Timestep` và ma trận collision layers. Đừng coi bật continuous cho mọi vật thể là tối ưu: nó có thể tăng CPU physics đáng kể.

### Quan sát đúng nguồn sự thật

Khi muốn biết Rigidbody thực sự đang chuyển động thế nào, dùng **trạng thái physics của Rigidbody** và công cụ Profiler/Physics Debugger; khi muốn đánh giá cảm giác nhìn, quan sát vị trí renderer/camera. Một camera theo Rigidbody trong `LateUpdate` có thể cần bám theo hình ảnh đã được nội suy thay vì một giá trị vật lý cập nhật theo bước khác; cách chọn phụ thuộc vào camera rig và render pipeline.

## 9. Cân nhắc thay đổi tần số physics và FPS

Tại 0,02 giây/bước, mục tiêu lý thuyết là 50 bước/giây mô phỏng. Khi đổi sang 0,01 giây/bước, số bước có thể tăng lên khoảng 100/giây, **tăng chi phí CPU** cho va chạm và các callback `FixedUpdate`. Đổi sang 0,04 giây/bước chỉ còn khoảng 25 bước/giây, có thể làm giảm chi phí nhưng khiến chuyển động và tiếp xúc kém mịn hơn nếu không có giải pháp phù hợp.

Một hệ thống điều khiển đúng đơn vị **không nên tự tăng gấp đôi tốc độ chỉ vì timestep giảm còn một nửa**. Cả lực tính theo giây lẫn mức thay đổi vận tốc `a * fixedDeltaTime` cần giữ ý nghĩa vật lý. Tuy nhiên, thuật toán tiếp xúc, solver, ranh giới frame và sai số số thực vẫn có thể tạo chênh lệch; không nên cam kết hai timestep cho kết quả pixel-perfect giống nhau.

**Maximum Allowed Timestep** giới hạn thời gian Unity có thể dành để bắt kịp mô phỏng fixed trong một frame khi máy quá chậm. Khi ứng dụng chịu tải, mô phỏng có thể không bắt kịp thời gian thực; đơn thuần giảm fixed timestep không khắc phục CPU quá tải. Cần kiểm tra Profiler và chi phí script/physics thay vì chỉ tinh chỉnh một con số trong Project Settings.

### Ma trận thử nghiệm

| Fixed Timestep | Nhịp mục tiêu | Điều cần quan sát |
| ---: | ---: | --- |
| `0.02 s` | 50 bước/giây | Mốc cấu hình thông dụng để bắt đầu. |
| `0.01 s` | 100 bước/giây | Tăng mức chi tiết nhưng đo CPU physics có tăng không. |
| `0.04 s` | 25 bước/giây | Kiểm tra độ mượt, nhảy, tiếp xúc và hiện tượng tunneling. |

Thử thêm nhiều mức FPS render bằng công cụ phù hợp, ví dụ giới hạn frame rate có chủ đích hoặc đo trên những thiết bị thực. `Application.targetFrameRate` có thể bị ảnh hưởng bởi VSync và nền tảng; điều quan trọng là **FPS đo được**, không chỉ giá trị mong muốn.

## 10. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Nhấn Space rất nhanh nhưng đôi khi không nhảy | `GetKeyDown` được đọc trong `FixedUpdate`. | Bắt sự kiện trong `Update`/input callback, đệm yêu cầu rồi xử lý một lần trong `FixedUpdate`. |
| Một lần nhấn gây nhiều xung lực | Dùng `GetKey` hoặc giữ cờ nhảy qua nhiều bước fixed. | Dùng yêu cầu one-shot và xóa cờ ngay sau khi tiêu thụ. |
| Đối tượng chạy nhanh hơn khi tăng physics rate | Cộng vị trí hoặc vận tốc theo mỗi bước mà quên quy đổi thời gian. | Kiểm tra đơn vị; với dịch chuyển thủ công dùng `fixedDeltaTime`. |
| Lực yếu bất thường khi timestep nhỏ | Đã nhân `fixedDeltaTime` vào `ForceMode.Force` rồi engine lại tích phân. | Bỏ phần nhân thời gian thừa. |
| Người chơi giật dù tốc độ hợp lý | Physics timestep thưa, Rigidbody interpolation tắt, camera cập nhật lệch nhịp. | Thử Interpolate, đồng bộ camera, xem thống kê FPS và physics. |
| Player xuyên tường ở tốc độ cao | Collider mỏng, bước mô phỏng quá lớn hoặc collision detection chưa phù hợp. | Kiểm tra Collider, chế độ Continuous, tốc độ và timestep. |
| Nhân vật nhảy liên tục trên không | `GroundCheck` phát hiện chính collider Player hoặc lớp vật thể sai. | Chọn riêng `Ground` layer, điều chỉnh vị trí/radius và hiển thị vùng kiểm tra. |
| Player không di chuyển hoặc không rơi | Rigidbody đang kinematic, bị khóa Position hoặc script disabled. | Kiểm tra Is Kinematic, Constraints, Gravity, đầu vào và log cảnh báo. |
| Player bị xoay ngã | Va chạm gây mô-men xoắn làm capsule nghiêng. | Freeze Rotation X/Z nếu phù hợp kiểu nhân vật. |
| Input mới không chạy mẫu legacy | Project bật New-only, không có trục `Horizontal`/`Vertical`. | Dùng bridge Input System hoặc bật Old/Both có chủ đích; không trộn bộ điều khiển. |
| Tăng số Rigidbody gây giảm FPS | Nhiều va chạm, raycast, cập nhật fixed và solver iteration. | Profile trên build thiết bị đích, dùng layer collision và đơn giản collider khi có thể. |

## 11. Thực hành: điều khiển Capsule 3D bằng nhịp vật lý

**Bối cảnh:** bạn cần nguyên mẫu 3D có một nhân vật Capsule đứng trên sàn. Nhân vật phải di chuyển trên mặt phẳng XZ và nhảy khi chạm đất. Mục tiêu là thấy rõ khác biệt giữa **input theo frame** và **cập nhật Rigidbody theo fixed timestep**, không xây dựng bộ điều khiển nhân vật hoàn chỉnh.

### Bài tập

1. Tạo scene theo mục 3, gắn `PhysicsMotor3D` và `LegacyMotorInput3D` nếu dự án có Input Manager (Old/Both), hoặc viết bridge New Input System gọi đúng ba phương thức `SetMoveInput`, `QueueJump`, `ClearInput`.
2. Đặt `maxSpeed = 5`, `acceleration = 25`, `jumpVelocityChange = 5`, `groundRadius = 0.15`, gravity bật, freeze rotation X/Z và GroundCheck đúng vị trí. Dùng layer Ground chỉ cho sàn.
3. Dự đoán mức \(\Delta v\) ngang tối đa của một fixed step tại `0.02 s`, rồi kiểm tra phép tính `acceleration * fixedDeltaTime` trong motor.
4. Trong Play Mode, nhấn W, rồi W+D: mô tả vì sao bước chạy chéo không nên có vận tốc ngang lớn hơn 5 khi không có lực phụ khác. Nhấn Space rất ngắn và kiểm tra nhảy vẫn được nhận trong lần fixed phù hợp.
5. Tắt/bật `LegacyMotorInput3D`, so sánh trạng thái yêu cầu input với vận tốc vật lý thực tế. Việc xóa input **không tự teleport hoặc xóa mọi vận tốc**; motor giảm vận tốc ngang theo giới hạn gia tốc ở những bước tiếp theo.
6. Thử các fixed timestep `0.02`, `0.01` và `0.04` giây trong những lượt thử **riêng biệt**. Ghi FPS render, số fixed callback tương đối, chất lượng chuyển động và chi phí CPU nếu có Profiler.
7. Bật **Rigidbody Interpolate**, thử chuyển động và quan sát độ mượt. Sau đó tăng tốc một đối tượng thử nhỏ hoặc làm collider mỏng để thấy cần kiểm tra collision detection đúng chế độ; không đánh đồng interpolation với ngăn xuyên vật cản.
8. Nếu có thiết bị đích, build và theo dõi frame time/physics CPU. Giữ lại cấu hình ban đầu sau bài thực hành.

### Tự đối chiếu phép tính

| Dữ kiện | Phép tính | Kết quả |
| --- | --- | --- |
| Gia tốc motor `25 đơn vị/s²`, timestep `0.02 s` | `25 × 0.02` | **0,5 đơn vị/s** thay đổi vận tốc ngang tối đa trong một bước. |
| Timestep `0.01 s` | `25 × 0.01` | **0,25 đơn vị/s** mỗi bước; có nhiều bước hơn trên một giây mô phỏng. |
| Timestep `0.04 s` | `25 × 0.04` | **1 đơn vị/s** mỗi bước; ít bước hơn trên một giây mô phỏng. |
| Body kinematic đi `2 đơn vị/s`, timestep `0.02 s` | `2 × 0.02` | **0,04 đơn vị** cho mỗi lần `MovePosition` theo ví dụ. |

Các con số là **mức thay đổi dự kiến do công thức điều khiển**, không phải cam kết quãng đường cuối trong môi trường có va chạm, ma sát, lực ngoài, solver hoặc giới hạn tải máy. Hãy thử mỗi cấu hình độc lập; đừng cộng các lần chạy thành một phép tính duy nhất.

### Câu hỏi kiểm tra

1. Vì sao `FixedUpdate` có thể được gọi nhiều lần trước một frame render, hoặc không gọi lần nào trong một frame?
2. Nếu đọc `Input.GetKeyDown` chỉ ở `FixedUpdate`, hiện tượng gì có thể xảy ra với lần nhấn rất nhanh?
3. Khi gọi `AddForce(force, ForceMode.Force)` ở mỗi fixed step, có cần tự nhân `fixedDeltaTime` vào `force` không?
4. Khác nhau giữa `ForceMode.Force`, `Impulse` và `VelocityChange` về ý nghĩa đối số là gì?
5. Tại sao `Rigidbody.Interpolation` có thể làm hình ảnh mượt hơn mà không làm collision chính xác hơn?
6. Khi nào nên dùng `Rigidbody.MovePosition` thay vì mô hình động `AddForce` của ví dụ?
7. Vì sao `Physics.CheckSphere` có thể nhận sai trạng thái tiếp đất nếu ground layer chứa Player?
8. Nếu giảm Fixed Timestep từ 0,02 xuống 0,01, có bảo đảm gameplay chính xác hơn và máy chạy mượt hơn không?

**Gợi ý tự đánh giá:** (1) Hai vòng theo hai đồng hồ khác nhau; physics cần bắt kịp lượng thời gian đã tích lũy. (2) Mất thao tác. (3) Không, engine tích phân lực. (4) Lực theo thời gian, xung lực một lần và thay đổi vận tốc trực tiếp. (5) Nội suy trạng thái hiển thị giữa các bước đã mô phỏng. (6) Khi điều khiển kinematic theo quỹ đạo và muốn API di chuyển của Rigidbody. (7) Sphere có thể chạm collider của chính nhân vật. (8) Không; còn chi phí CPU, giới hạn phần cứng, solver và sự khác biệt của bản build.

## Kết luận

Điều khiển vật lý ổn định trong Unity bắt đầu từ việc hiểu `Update` và `FixedUpdate` **không đồng bộ theo từng frame**. Người chơi phát sinh ý định ở nhịp input/frame; component motor giữ ý định đó và điều khiển `Rigidbody` trong bước vật lý, sử dụng đúng đơn vị thời gian và đúng loại lực. Dynamic và kinematic body cần chiến lược điều khiển khác nhau; interpolation cải thiện độ mượt hiển thị còn collision detection xử lý nguy cơ xuyên vật cản. Khi biết đệm thao tác một lần, chọn `fixedDeltaTime` hợp lý, tổ chức component rõ trách nhiệm và đo bằng Profiler trên bản build thiết bị đích, người phát triển có thể tạo chuyển động 3D dễ kiểm thử, bảo trì và mở rộng cùng scene, prefab và gameplay thực tế.
