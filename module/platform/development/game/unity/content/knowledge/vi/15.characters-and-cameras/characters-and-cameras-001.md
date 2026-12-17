# Lựa chọn điều khiển nhân vật bằng Rigidbody hoặc CharacterController

Khi bắt đầu làm một nhân vật có thể đi, nhảy và va chạm trong Unity, có hai hướng phổ biến: cho **Rigidbody** tham gia mô phỏng vật lý, hoặc dùng **CharacterController** để chủ động yêu cầu nhân vật dịch chuyển và trượt theo bề mặt. Cả hai đều có thể tạo chuyển động 3D trông giống nhau, nhưng khác hẳn về **ai quyết định vị trí cuối cùng**, cách phản ứng với lực, xử lý mặt đất và tích hợp camera.

Bài thuộc chương **Nhân vật và camera** của module **GAME_UNITY**. Mục tiêu là chọn đúng nền tảng cho một prefab nhân vật có `MonoBehaviour` điều khiển, Collider, camera và animation; không cần làm lại hệ thống mỗi khi bổ sung bậc thang, dốc, nền tảng chuyển động hay hiệu ứng lực đẩy. Các lựa chọn cũng ảnh hưởng hiệu năng vật lý và cảm giác điều khiển trong bản Player trên thiết bị đích.

Sau bài học, bạn có thể:

- So sánh **Rigidbody động**, **Rigidbody kinematic** và **CharacterController** theo nhu cầu gameplay.
- Phân biệt chuyển động dựa trên lực/vận tốc với chuyển động do code trực tiếp quyết định.
- Thiết lập va chạm, nhảy, grounding, bậc thang và độ dốc ở mức cơ bản.
- Tạo hai bộ điều khiển 3D chạy được để kiểm tra cảm giác di chuyển.
- Chọn thời điểm cập nhật camera và tránh lỗi giật hình hoặc đi xuyên vật thể.
- Đưa ra quyết định kiến trúc phù hợp thay vì áp dụng một component cho mọi thể loại game.

## 1. Câu hỏi đầu tiên: nhân vật có cần chịu lực vật lý thật không?

Trước khi chọn API, hãy mô tả **quy tắc di chuyển của nhân vật**:

- Một quả cầu lăn, nhân vật ragdoll hoặc sinh vật bị đẩy mạnh bởi vụ nổ cần **động lực học**: lực, khối lượng, ma sát, va chạm và chuyển động phát sinh từ solver.
- Nhân vật FPS/TPS cần dừng và đổi hướng rất chính xác thường ưu tiên **điều khiển có chủ đích**; va chạm giữ nhân vật không xuyên tường, nhưng bản thân việc di chuyển không nhất thiết phải do lực vật lý quyết định.
- Một robot di chuyển theo đường cố định, platform tự động hoặc vật thể kinematic có thể dùng **Rigidbody kinematic** để tương tác với physics world mà vẫn chủ yếu làm theo lệnh từ code.

Không có lựa chọn “mạnh hơn” tuyệt đối. Câu hỏi là **mức tự do của vật lý** bạn muốn cho người chơi và mức **tính quyết định của motor** mà trò chơi cần.

## 2. Bảng quyết định nhanh

| Tiêu chí | Rigidbody động (*dynamic*) | Rigidbody kinematic | CharacterController |
| --- | --- | --- | --- |
| Ai quyết định chuyển động? | Physics solver kết hợp vận tốc, lực và va chạm. | Code đặt chuyển động theo các API vật lý phù hợp. | Code gọi `Move`; controller giải quyết va chạm theo chuyển động được yêu cầu. |
| Chịu trọng lực tự động? | Có nếu bật `useGravity`. | Không chịu trọng lực động lực học. | **Không**; code phải tính trọng lực. |
| Tương tác lực, xung lực, khối lượng? | Tự nhiên nhất, qua `AddForce`/`AddTorque` và solver. | Không phản ứng với lực như body động. | Không tự chịu `AddForce`; lực đẩy khác cần mô phỏng riêng. |
| Đi vào tường/dốc/bậc thang | Phụ thuộc hình học, ma sát, solver và motor tự viết. | Phụ thuộc API di chuyển và cách cấu hình tương tác. | Có `slopeLimit`, `stepOffset`, `skinWidth` hỗ trợ motor kiểu capsule. |
| Dừng/đổi hướng chính xác | Cần điều khiển vận tốc/lực, xử lý quán tính. | Code quyết định trực tiếp hơn. | Thường dễ làm chính xác và nhất quán hơn. |
| Nhảy | Áp vận tốc/xung lực sau khi kiểm tra grounded. | Tự lập trình chuyển động theo thời gian. | Tự tính vận tốc thẳng đứng và gọi `Move`. |
| Bị nổ đẩy/lăn/rơi tự nhiên | Phù hợp. | Phải chuyển chế độ hoặc lập trình thêm. | Phải tự bổ sung velocity/knockback. |
| Callback va chạm thường dùng | `OnCollisionEnter` và `OnTriggerEnter` trong điều kiện phù hợp. | Cần xét cặp collider/loại chuyển động. | `OnControllerColliderHit` khi `Move` gặp Collider; trigger có quy tắc riêng. |
| Camera theo nhân vật | Thường dùng `Rigidbody.interpolation` và camera trong `LateUpdate`. | Kiểm tra thời điểm cập nhật của motor/camera. | Khi di chuyển trong `Update`, camera thường theo trong `LateUpdate`. |

**Quy tắc lựa chọn thực dụng:**

1. **Cần lực vật lý và phản ứng động lực học là một phần quan trọng của gameplay** → bắt đầu với `Rigidbody` động.
2. **Cần nhân vật kiểu FPS/TPS/phiêu lưu với điều khiển chính xác, đi dốc và bước lên bậc, ít chịu lực ngẫu nhiên** → cân nhắc `CharacterController`.
3. **Cần vật thể di chuyển do script, có Collider, tương tác ở một mức độ với physics world** → cân nhắc `Rigidbody` kinematic hoặc motor phù hợp.

Đây là **hướng khởi đầu**, không phải quy tắc bắt buộc theo thể loại. Một game hành động có thể dùng Rigidbody motor rất chính xác; một game CharacterController vẫn có thể mô phỏng knockback có chủ đích.

## 3. Rigidbody: đối tượng tham gia mô phỏng vật lý

Một GameObject 3D có `Rigidbody` và Collider phù hợp có thể chịu trọng lực, lực đẩy, va chạm và ràng buộc. Các thiết lập đáng chú ý trong Inspector:

| Thuộc tính | Ý nghĩa trong điều khiển nhân vật |
| --- | --- |
| `Mass` | Ảnh hưởng phản ứng với lực theo cơ chế vật lý; không nên dùng mass để “chữa” mọi lỗi motor. |
| `Use Gravity` | Bật/tắt gia tốc trọng trường của physics world đối với body động. |
| `Is Kinematic` | Khi bật, chuyển động do code/animation quyết định thay vì chịu lực như body động. |
| `Constraints` | Thường khóa xoay X/Z để capsule đứng thẳng khi đi trên nền. |
| `Interpolation` | Làm mượt tư thế hiển thị giữa các physics steps; không phải xử lý xuyên collider. |
| `Collision Detection` | Chọn cơ chế phát hiện va chạm, quan trọng khi nhân vật hoặc vật thể chuyển động nhanh. |
| `Drag` / giảm tốc | Tên và API có thể khác theo phiên bản Unity; ảnh hưởng độ trôi của body động. |

Một motor Rigidbody **không nên đồng thời** điều khiển `transform.position` mỗi `Update`. Cách này có thể bỏ qua diễn tiến vật lý hợp lý và làm sai ý nghĩa của va chạm hoặc CCD. Thay vào đó, đưa lệnh điều khiển tới `FixedUpdate` để áp lực, thay đổi vận tốc hoặc di chuyển kinematic theo API tương ứng.

### Dynamic và kinematic khác nhau thế nào?

- **Dynamic Rigidbody:** solver tính chuyển động và phản ứng với va chạm; thích hợp cho lực, ma sát, xung lực và quán tính.
- **Kinematic Rigidbody:** không chịu lực và trọng lực như dynamic body; code có thể điều khiển bằng `MovePosition`/`MoveRotation`, đặc biệt phù hợp với vật thể chuyển động theo lộ trình. Kinematic vẫn có thể tham gia tương tác collider theo những quy tắc cụ thể, nhưng không phải “dynamic body có mass vô hạn”.
- **Không có Rigidbody:** một Collider đứng yên thường được xem là static collider; không nên liên tục teleport một static collider đang chuyển động rồi kỳ vọng vật lý phản ứng như với Rigidbody kinematic.

Với nhân vật do người chơi điều khiển, hãy chọn **một nguồn sở hữu vị trí chính**. Nếu một script dùng `AddForce` nhưng script khác thay `Transform.position` liên tục, việc debug va chạm, animation và camera sẽ khó hơn nhiều.

## 4. CharacterController: motor capsule do code điều khiển

`CharacterController` là component hỗ trợ dịch chuyển một nhân vật dạng capsule với xử lý va chạm/trượt khi bạn gọi `Move`. Nó **không phải Rigidbody động**, không tự chịu gravity và không tự được lực nổ đẩy đi.

Một số thuộc tính đặc thù:

| Thuộc tính | Tác dụng | Lưu ý |
| --- | --- | --- |
| `Height` / `Radius` / `Center` | Kích thước và vị trí capsule đại diện cho nhân vật. | Khớp với mesh nhưng không nhất thiết bao sát từng chi tiết hình ảnh. |
| `Slope Limit` | Giới hạn độ dốc mà controller được phép leo theo cơ chế hỗ trợ. | Thử trên dốc thực tế; không thay thế logic trượt dốc nếu game cần. |
| `Step Offset` | Hỗ trợ bước qua gờ thấp theo cấu hình. | Phải hợp lý với chiều cao capsule và kích thước bậc. |
| `Skin Width` | Khoảng dung sai tiếp xúc giúp tránh rung/kẹt do collider. | Quá nhỏ có thể khiến bám dính hoặc jitter; quá lớn gây khác biệt thấy được. |
| `Min Move Distance` | Ngưỡng chuyển động rất nhỏ có thể bị bỏ qua. | Thường để 0 nếu không có lý do điều chỉnh. |
| `isGrounded` | Cho biết trạng thái tiếp xúc nền từ **lần Move gần nhất**. | Không phải phép raycast toàn scene được cập nhật bất kỳ lúc nào. |
| `collisionFlags` | Kết quả va chạm của lần `Move` gần nhất. | Có thể dùng để nhận biết `Below`, `Above` hoặc `Sides`. |

Các API thường gặp:

```csharp
// motion là độ dịch chuyển trong lần gọi (world units),
// không phải vận tốc theo đơn vị/giây.
CollisionFlags flags = controller.Move(motion);

// SimpleMove nhận vận tốc theo world units/giây,
// sử dụng cơ chế gravity tích hợp của phương thức.
bool grounded = controller.SimpleMove(velocity);
```

Đây là đoạn minh họa đặt trong lớp đã có biến `CharacterController controller`. Với `Move`, bạn phải **tự tính gravity và nhân deltaTime** khi đưa vận tốc thành độ dịch chuyển. Với `SimpleMove`, truyền vận tốc (không nhân thêm `deltaTime`) và không tự cài thêm gravity lên cùng phương thức. Bài thực hành dưới đây dùng `Move` để chủ động kiểm soát bước nhảy.

**Lưu ý:** CharacterController có thể xử lý va chạm với static geometry và một số collider khác theo cách di chuyển của nó, nhưng **không tự dùng động lực học như Rigidbody**. Nếu muốn nhân vật đẩy thùng vật lý, hãy định nghĩa phản ứng trong `OnControllerColliderHit` hoặc một motor khác, không chờ `AddForce` tác động trực tiếp vào CharacterController.

## 5. Ví dụ A — điều khiển Rigidbody động

Ví dụ dùng đấu trường 3D mặt phẳng XZ, nhân vật là Capsule có `CapsuleCollider` và `Rigidbody`. Input lấy từ **Legacy Input Manager** để tập trung vào so sánh motor; nếu dự án chỉ dùng **Input System mới**, thay hàm đọc input bằng action `Move`/`Jump` của hệ đó, giữ nguyên phần FixedUpdate.

Tạo file **`RigidbodyCharacterMotor.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class RigidbodyCharacterMotor : MonoBehaviour
{
    [SerializeField, Min(0f)] private float moveSpeed = 5f;
    [SerializeField, Min(0f)] private float acceleration = 30f;
    [SerializeField, Min(0f)] private float jumpSpeed = 6f;
    [SerializeField] private Transform groundProbe;
    [SerializeField, Min(0.01f)] private float groundRadius = 0.18f;
    [SerializeField] private LayerMask groundLayers;

    private Rigidbody body;
    private Vector2 moveInput;
    private bool jumpQueued;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
        body.isKinematic = false;
        body.useGravity = true;

        // Giữ capsule đứng thẳng khi va chạm, vẫn cho phép xoay Y.
        body.constraints |= RigidbodyConstraints.FreezeRotationX
                         | RigidbodyConstraints.FreezeRotationZ;
    }

    private void Update()
    {
        moveInput = Vector2.ClampMagnitude(
            new Vector2(
                Input.GetAxisRaw("Horizontal"),
                Input.GetAxisRaw("Vertical")),
            1f);

        // Chốt một lần nhấn để FixedUpdate không bỏ lỡ frame.
        if (Input.GetButtonDown("Jump"))
            jumpQueued = true;
    }

    private void FixedUpdate()
    {
        Vector3 wanted = new Vector3(
            moveInput.x, 0f, moveInput.y) * moveSpeed;

        // GetPointVelocity tại tâm khối lượng = vận tốc tịnh tiến.
        // Tránh phụ thuộc tên property velocity/linearVelocity
        // khác nhau giữa các thế hệ Unity.
        Vector3 current = body.GetPointVelocity(
            body.worldCenterOfMass);
        Vector3 horizontal = new Vector3(current.x, 0f, current.z);

        Vector3 deltaV = Vector3.ClampMagnitude(
            wanted - horizontal,
            acceleration * Time.fixedDeltaTime);

        // Thay đổi vận tốc có giới hạn; solver xử lý va chạm.
        body.AddForce(deltaV, ForceMode.VelocityChange);

        bool grounded = groundProbe != null
            && Physics.CheckSphere(
                groundProbe.position,
                groundRadius,
                groundLayers,
                QueryTriggerInteraction.Ignore);

        if (jumpQueued && grounded)
        {
            float upwardDeltaV = Mathf.Max(0f, jumpSpeed - current.y);
            body.AddForce(
                Vector3.up * upwardDeltaV,
                ForceMode.VelocityChange);
        }

        jumpQueued = false;
    }
}
```

**Cấu hình trong scene:**

1. Tạo `RigidbodyPlayer` từ Capsule. Thêm Rigidbody, bật `Use Gravity`, bỏ `Is Kinematic` và giữ CapsuleCollider không trigger.
2. Gắn script, tạo child Empty GameObject `GroundProbe` ngay gần **đáy capsule**, gán vào field `Ground Probe`.
3. Tạo sàn có `BoxCollider` và đặt layer riêng `Ground`; gán `Ground Layers` chỉ gồm Ground, **loại khỏi Player layer** để tránh phép `CheckSphere` phát hiện chính nhân vật.
4. Đặt `Move Speed = 5`, `Acceleration = 30` và `Jump Speed = 6`. Đảm bảo `GroundProbe`/`Ground Radius` thực sự chạm sàn khi capsule đứng yên.
5. Nếu camera theo đối tượng vật lý, thử `Rigidbody.interpolation = Interpolate` để giảm giật hiển thị giữa fixed steps.

Trong code, giới hạn `acceleration × fixedDeltaTime` có đơn vị **m/s mỗi physics step**; `ForceMode.VelocityChange` áp thay đổi vận tốc mà không phụ thuộc mass. Khi gặp tường, solver vẫn có thể phản ứng theo va chạm, ma sát và lực khác.

**Giới hạn ví dụ:** motor này điều khiển vận tốc **theo trục XZ thế giới**, chưa đi theo hướng của camera và chưa giải quyết đầy đủ đứng trên dốc, coyote time, jump buffering, trượt dốc, nền chuyển động hay multiplayer. `GroundProbe` phải được đặt đúng và chỉ query layer mặt đất; nếu check sphere chạm cạnh tường hoặc sai collider, grounding có thể cho kết quả không mong muốn. Đây là một **bộ điều khiển tối thiểu để so sánh lựa chọn**, không phải character motor hoàn thiện cho sản phẩm.

## 6. Ví dụ B — điều khiển CharacterController

Tạo một Capsule khác tên `ControllerPlayer`, **không gắn Rigidbody**; thay bằng `CharacterController`. Gắn script **`CharacterControllerMotor.cs`** dưới đây:

```csharp
using UnityEngine;

[RequireComponent(typeof(CharacterController))]
public sealed class CharacterControllerMotor : MonoBehaviour
{
    [SerializeField, Min(0f)] private float moveSpeed = 5f;
    [SerializeField, Min(0.1f)] private float gravityMagnitude = 25f;
    [SerializeField, Min(0f)] private float jumpHeight = 1.3f;

    private CharacterController controller;
    private float verticalSpeed;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
    }

    private void Update()
    {
        Vector2 input = Vector2.ClampMagnitude(
            new Vector2(
                Input.GetAxisRaw("Horizontal"),
                Input.GetAxisRaw("Vertical")),
            1f);

        Vector3 horizontalVelocity =
            new Vector3(input.x, 0f, input.y) * moveSpeed;

        // isGrounded phản ánh lần Move trước.
        if (controller.isGrounded && verticalSpeed < 0f)
            verticalSpeed = -2f;

        if (controller.isGrounded && Input.GetButtonDown("Jump"))
        {
            // v0 = sqrt(2*g*h) với g là độ lớn gia tốc.
            verticalSpeed = Mathf.Sqrt(
                2f * gravityMagnitude * jumpHeight);
        }

        verticalSpeed -= gravityMagnitude * Time.deltaTime;

        // Move nhận độ dịch chuyển, không tự áp trọng lực.
        Vector3 displacement =
            (horizontalVelocity + Vector3.up * verticalSpeed)
            * Time.deltaTime;

        CollisionFlags flags = controller.Move(displacement);

        if ((flags & CollisionFlags.Above) != 0
            && verticalSpeed > 0f)
            verticalSpeed = 0f;

        if ((flags & CollisionFlags.Below) != 0
            && verticalSpeed < 0f)
            verticalSpeed = -2f;
    }
}
```

**Thiết lập:**

1. Trên `ControllerPlayer` chỉ giữ `CharacterController` như collider chuyển động chính; tránh gắn cùng lúc một Rigidbody dynamic và motor thay đổi cùng vị trí.
2. Điều chỉnh `Height`, `Radius` và `Center` để capsule tương ứng kích cỡ nhân vật.
3. Tạo sàn, tường, dốc và bậc có Collider thường, không phải trigger nếu chúng phải chặn đường.
4. Thử `Slope Limit`, `Step Offset`, `Skin Width` và di chuyển trên vật cản khác nhau.
5. Vì code dùng `Update` và `Time.deltaTime`, camera theo đối tượng có thể được cập nhật trong `LateUpdate`.

`verticalSpeed = -2f` khi chạm sàn là một giá trị nhỏ hướng xuống để controller tiếp tục nhận biết tiếp xúc mặt đất ổn định trong ví dụ. Nó không phải hằng số bắt buộc cho mọi scale nhân vật. Nếu thiết kế thay đổi trọng lực, kích thước capsule hoặc cơ chế grounding, cần hiệu chỉnh theo nhu cầu.

**Khác biệt cốt lõi:** `CharacterController.Move` xử lý chuyển động được code **yêu cầu** và phản hồi thông tin va chạm, nhưng bản thân nó không tạo cơ chế rơi/nhảy; chúng ta phải duy trì `verticalSpeed` và cập nhật mỗi frame.

## 7. So sánh khi va chạm, đi dốc và nhảy

### Va vào tường

- **Rigidbody:** chuyển động có thể chịu ma sát, nảy, phản lực, moment xoay và trạng thái của vật khác. Capsule bị đẩy hoặc lật nếu không khóa/điều khiển phù hợp.
- **CharacterController:** `Move` cố thực hiện độ dịch chuyển được yêu cầu trong giới hạn va chạm; nhân vật có thể trượt theo bề mặt mà không tự bật ra theo quán tính vật lý như một Rigidbody động.

### Đi lên dốc và bậc thang

- **Rigidbody:** motor phải xử lý chiếu vận tốc theo pháp tuyến mặt đất, độ bám, lực giữ trên dốc, trượt và bước lên bậc. Collider hình capsule hoặc sphere đơn lẻ không tự tạo cơ chế bước chân chuẩn gameplay.
- **CharacterController:** `slopeLimit` và `stepOffset` hỗ trợ một số tình huống phổ biến; vẫn phải kiểm thử ở mép bậc, dốc thay đổi đột ngột và nền chuyển động. Không tự giả định mọi cầu thang sẽ hoạt động như mong muốn khi chỉ tăng Step Offset.

### Nhảy và kiểm tra mặt đất

- **Rigidbody:** phải xác định grounding bằng raycast, sphere cast, overlap hoặc tiếp xúc collider; sau đó dùng lực/đổi vận tốc theo quy tắc nhảy.
- **CharacterController:** có `isGrounded` và `CollisionFlags.Below` từ lần `Move` gần nhất; cần phân biệt **trước khi Move** và **sau khi Move** để không cho nhảy hai lần hoặc bỏ lỡ bước tiếp đất.

Ở cả hai cách, game thực tế có thể cần **coyote time** (cho nhảy thêm một khoảng ngắn sau khi rời mép) và **jump buffer** (ghi nhớ một lần nhấn ngay trước khi chạm đất). Đây là logic gameplay bổ sung, không tự xuất hiện chỉ vì chọn Rigidbody hoặc CharacterController.

### Bị lực đẩy và đứng trên nền chuyển động

Với Rigidbody động, các tương tác lực và vật thể chuyển động trong solver có thể cho kết quả tự nhiên hơn, nhưng đòi hỏi kiểm soát mass, ma sát và constraints. Với CharacterController, muốn bị nổ đẩy hoặc đi theo platform thường phải **tự tích lũy vận tốc phụ** hay truyền độ dịch chuyển nền vào `Move`. Vì vậy, nếu game thường xuyên xoay quanh đẩy/kéo/ragdoll, Rigidbody dynamic thường phù hợp hơn.

## 8. Camera và thời điểm cập nhật

Camera bám theo nhân vật có thể làm lỗi giật hình rõ rệt hơn. Hãy phân biệt:

| Motor | Cập nhật nhân vật | Cách camera thường xử lý |
| --- | --- | --- |
| Rigidbody dynamic bằng lực/vận tốc | `FixedUpdate` và physics simulation | Cân nhắc `Interpolate` trên Rigidbody; camera bám `Transform` trong `LateUpdate`. |
| Rigidbody kinematic qua `MovePosition` | Thường trong `FixedUpdate` | Kiểm thử interpolation và cách camera đọc tư thế đã hiển thị. |
| CharacterController bằng `Move` | Thường trong `Update` | Camera đi theo trong `LateUpdate`, sau khi motor đã cập nhật. |

Một camera follow tối thiểu, dùng với cả hai mẫu trong bài:

```csharp
using UnityEngine;

public sealed class SimpleFollowCamera : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector3 offset = new Vector3(0f, 5f, -7f);
    [SerializeField, Min(0f)] private float sharpness = 10f;

    private void LateUpdate()
    {
        if (target == null)
            return;

        Vector3 wanted = target.position + offset;
        float blend = 1f - Mathf.Exp(-sharpness * Time.deltaTime);

        transform.position = Vector3.Lerp(
            transform.position, wanted, blend);
        transform.LookAt(target.position + Vector3.up * 1.2f);
    }
}
```

Ví dụ camera này **không** xử lý vật cản giữa camera và nhân vật, không có camera-relative movement và giả định `offset` không trùng điểm nhìn. Nếu dự án dùng Cinemachine, vẫn cần cấu hình thời điểm cập nhật phù hợp với motor và xác định camera đang bám `Transform` đã interpolation hay vị trí physics thô.

**Nhớ:** bật `Rigidbody.interpolation` có thể cải thiện độ mượt hiển thị nhưng không sửa một động cơ input chưa chuẩn, không tăng tốc độ va chạm vật lý và không ngăn vật thể xuyên tường ở vận tốc cao. Ngược lại, CharacterController di chuyển mỗi `Update` không có nghĩa frame rate không ảnh hưởng cảm giác điều khiển; vẫn phải đo độ trễ input và camera.

## 9. Trách nhiệm của prefab và thiết kế code

Nên giữ **input**, **motor**, **hình ảnh/Animator** và **camera** thành những vai trò riêng:

```text
Player
├── InputReader          → lệnh Move/Jump (gameplay)
├── CharacterMotor       → Rigidbody hoặc CharacterController
├── VisualRoot           → Animator, mesh, hiệu ứng
└── GroundProbe          → cảm biến mặt đất nếu cần

Scene
└── FollowCamera         → đọc Transform nhân vật
```

Hai script mẫu dùng Legacy Input trực tiếp để dễ thử độc lập. Khi làm sản phẩm, hãy cho một lớp **InputReader** xử lý Input System actions, rồi truyền dữ liệu tới motor. Khi đó thay tay cầm, bàn phím hay AI không bắt buộc sửa thuật toán di chuyển.

Một prefab chỉ nên có **một motor chịu trách nhiệm chính** đối với vị trí. Không bật đồng thời `RigidbodyCharacterMotor` và `CharacterControllerMotor` trên cùng GameObject rồi kỳ vọng Unity tự phân xử. Nếu game có chế độ chuyển từ điều khiển trực tiếp sang ragdoll, hãy thiết kế **trạng thái chuyển chế độ**: tắt motor cũ, thiết lập lại collision/physics và chuyển quyền sở hữu vị trí đúng cách.

**Về animation:** Root Motion có thể làm Animator quyết định độ dịch chuyển. Nếu cũng có motor di chuyển, phải định nghĩa ai là nguồn có thẩm quyền và làm sao trộn hoặc áp chuyển động animation; không để Animator, CharacterController và Rigidbody lần lượt ghi vào cùng vị trí không kiểm soát.

## 10. Thực hành đối chứng trong một scene

**Tình huống:** một scene Unity 3D có sàn phẳng, tường, dốc, bậc thang thấp, một thùng có Rigidbody và hai prefab người chơi. Mục tiêu là **quyết định motor bằng hành vi quan sát được**, không dựa vào tên component.

### Chuẩn bị

1. Tạo scene `MotorComparison` với sàn `Plane` hoặc `Cube` có Collider; đặt layer Ground riêng.
2. Tạo tường cao, dốc nghiêng khoảng 25–35° và vài bậc thấp. Đảm bảo chúng có Collider phù hợp và không phải trigger.
3. Tạo một Cube nhỏ có Rigidbody động làm `PushBox` để thử tương tác lực.
4. Tạo prefab `RigidbodyPlayer` và `ControllerPlayer` theo mục 5–6. Hai nhân vật nên cùng kích thước hình học cơ bản để đối chiếu công bằng.
5. Gắn `SimpleFollowCamera` lên Camera, gán target là nhân vật đang thử; chỉ **bật một motor/người chơi thử tại một thời điểm** để input không điều khiển hai nhân vật cùng lúc.

### Nhiệm vụ và quan sát

| Thử nghiệm | Rigidbody dynamic | CharacterController |
| --- | --- | --- |
| Đi, dừng, đổi hướng liên tiếp | Quan sát quán tính, lực và thời gian đạt tốc độ đích. | Quan sát tính đáp ứng theo lệnh `Move`. |
| Đâm vào tường | Va chạm do solver xử lý; kiểm tra có lật không. | Trượt/đứng lại theo va chạm của capsule. |
| Leo dốc | Có thể cần logic bám/chống trượt bổ sung. | Kiểm tra `Slope Limit` và sự thay đổi tốc độ. |
| Đi qua bậc thấp | Có thể vướng nếu không có thuật toán bước bậc. | Thử `Step Offset` tương ứng chiều cao capsule. |
| Nhảy tại chỗ | Kiểm tra `GroundProbe` và xung lực. | Kiểm tra `isGrounded`, gravity do code tính. |
| Chạm PushBox | Physics body có thể đẩy thùng tùy vận tốc/mass. | Không tự giả định thùng bị đẩy nếu chưa lập trình `OnControllerColliderHit`. |
| Camera theo khi render FPS dao động | So sánh khi bật/tắt Rigidbody interpolation. | Theo trong `LateUpdate` và quan sát độ trễ/giật. |

**Lưu ý phương pháp:** không so sánh hai motor bằng cách chỉnh tham số “ngẫu nhiên cho tới khi giống nhau”. Hãy ghi lại vận tốc, gia tốc, lực nhảy, độ dốc, chiều cao bậc, Fixed Timestep, mass và friction. Các kết quả tùy phụ thuộc cấu hình; mục tiêu là thấy **sự khác biệt về điều khiển và trách nhiệm**, không dự đoán điểm dừng chính xác cho mọi mô phỏng.

### Điều kiện vượt bài

- Giải thích được vì sao `Rigidbody` dynamic phản ứng với lực và ma sát, trong khi `CharacterController` cần code quản lý gravity.
- Hai motor không giành quyền điều khiển cùng một Transform.
- `RigidbodyCharacterMotor` đọc input tại `Update`, áp dụng lực trong `FixedUpdate`; `CharacterControllerMotor` gọi `Move` với độ dịch chuyển đã nhân `Time.deltaTime`.
- Cấu hình camera và các phép chạm sàn được kiểm tra với thiết bị build đích; không chỉ dựa vào Edit Mode.
- Có quyết định chọn motor cho **một game cụ thể**, nêu một lợi thế và một giới hạn của lựa chọn đó.

## 11. Tình huống mở rộng: chuyển từ di chuyển sang ragdoll

Một nhân vật sử dụng CharacterController khi còn sống nhưng chuyển sang ragdoll Rigidbody sau khi chết là kiến trúc có thể gặp trong game hành động. Đây **không phải** hai motor cùng hoạt động:

1. Nhận sự kiện chết từ gameplay state.
2. Tắt hành vi nhận input và controller chuyển động; ngừng animation/root motion theo quy tắc.
3. Bật hệ Rigidbody và Collider của ragdoll theo cấu trúc đã thiết kế; đặt velocity/force ban đầu nếu cần.
4. Chuyển camera sang theo ragdoll hoặc một điểm quan tâm khác.
5. Khi hồi sinh, tắt hoặc thu hồi ragdoll, chọn vị trí spawn an toàn, khôi phục controller/motor rồi mới bật input.

Một prefab dùng Rigidbody dynamic để di chuyển **không nhất thiết** có thể biến thành ragdoll chỉ bằng bật thêm vài Rigidbody con. Cần kiểm soát hệ khớp, Collider, Animator và camera để tránh các hệ thống tranh quyền.

## 12. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| CharacterController không rơi | `Move` không tự áp gravity. | Tích lũy vận tốc Y và đưa vào displacement mỗi frame. |
| Nhân vật Rigidbody rơi lật | Capsule bị torque khi va chạm. | Đặt Constraints hoặc thiết kế thân vật lý phù hợp. |
| Rigidbody giật theo camera | Camera/render không đồng bộ với fixed updates. | Thử interpolation và đọc target trong `LateUpdate`. |
| Nhân vật điều khiển chậm/nhanh theo FPS | Dùng độ dịch chuyển mỗi frame nhưng quên `Time.deltaTime`. | Phân biệt vận tốc (đơn vị/giây) với displacement (đơn vị/lần cập nhật). |
| CharacterController không qua bậc | `Step Offset`/`Height`/`Radius` không phù hợp hoặc collider bậc sai. | Kiểm tra capsule và hình học thực tế, đừng chỉ tăng tham số. |
| Bấm Jump nhưng không nhảy | Ground probe không chạm layer Ground hoặc `isGrounded` đang false. | Debug grounding theo cơ chế từng motor. |
| Lực đẩy không tác động lên CharacterController | Controller không phải Rigidbody dynamic. | Tự mô phỏng knockback hoặc đổi kiến trúc nếu lực vật lý là trung tâm gameplay. |
| Ragdoll và motor cùng di chuyển | Có nhiều nguồn sở hữu vị trí hoặc rotation. | Thiết kế trạng thái bật/tắt rõ ràng khi chuyển chế độ. |
| Collider hoạt động khác với hình ảnh | Mesh, collider và Animator không cùng quy ước vị trí/kích thước. | Kiểm tra hierarchy, center, radius và root motion. |
| Chỉ xảy ra lỗi trên thiết bị đích | FPS, physics step, input backend hoặc cấu hình build khác Editor. | Kiểm thử Player với Profiler và log ngữ cảnh. |

## 13. Tự kiểm tra

Hãy thử trả lời trước khi xem gợi ý:

1. Một nhân vật cần bị vụ nổ đẩy, trượt và va thùng gỗ tự nhiên. Bạn ưu tiên motor nào, vì sao?
2. `CharacterController.Move` có tự tính gravity và nhảy không?
3. Vì sao không nên dùng `transform.Translate` mỗi `Update` để điều khiển một Rigidbody dynamic có yêu cầu va chạm đáng tin cậy?
4. Tham số `Move` của CharacterController là **vận tốc** hay **độ dịch chuyển**?
5. Vì sao `isGrounded` có thể phản ánh kết quả lần `Move` trước, không phải “cảm biến mặt đất độc lập” luôn cập nhật?
6. Khi nào dùng `Rigidbody.interpolation` và nó không thể sửa lỗi nào?
7. Tại sao cần tách InputReader khỏi motor khi trò chơi hỗ trợ bàn phím, gamepad và AI?
8. Với một nhân vật FPS cần dừng chính xác, đi dốc/bậc nhưng ít bị lực vật lý tác động, vì sao CharacterController là lựa chọn hợp lý?

**Gợi ý đối chiếu:**

1. **Rigidbody dynamic**, vì solver và các lực/khối lượng/va chạm là phần quan trọng của gameplay.
2. **Không.** Với `Move`, script phải cập nhật vận tốc Y và tính displacement.
3. Ghi Transform trực tiếp có thể xung đột solver và làm vật thể di chuyển như teleport, ảnh hưởng phát hiện va chạm.
4. **Độ dịch chuyển** trong lần gọi; nếu có vận tốc đơn vị/giây thì nhân `Time.deltaTime`.
5. Vì controller cập nhật thông tin grounded thông qua quá trình di chuyển/va chạm khi `Move` được gọi.
6. Dùng khi Rigidbody chuyển động theo fixed steps nhưng render trông giật; nó **không** khắc phục tunneling hoặc motor sai cách.
7. Giữ luật chuyển động độc lập loại thiết bị và nguồn quyết định lệnh; dễ thay input, replay/AI hoặc test.
8. `CharacterController` cung cấp motor điều khiển capsule, trượt theo va chạm và hỗ trợ slope/step; đổi lại phải tự xử lý gravity, jump và lực bổ sung.

**Kết luận:** chọn `Rigidbody` khi bạn cần **vật lý quyết định đáng kể cách nhân vật chuyển động**, chọn `CharacterController` khi **quy tắc chuyển động do game quyết định** và chỉ cần một bộ xử lý va chạm hỗ trợ capsule. Cả hai đều cần grounding rõ ràng, camera cập nhật đúng nhịp và một nguồn sở hữu chuyển động duy nhất. Hãy thử với cảnh gameplay thật, rồi đo trên thiết bị đích trước khi chốt prefab nhân vật.
