# Phân biệt root motion với chuyển động do mã điều khiển

Trong Unity, nhân vật có thể **trông như đang chạy** mà vị trí GameObject không thay đổi; ngược lại, một nhân vật có thể đi đúng tốc độ do C# quy định dù clip chạy chỉ lặp tại chỗ. Sự khác nhau nằm ở việc **ai sở hữu độ dịch chuyển của nhân vật**: dữ liệu animation (*root motion*) hay hệ thống điều khiển trong mã (*code-driven movement*).

Bài này thuộc chương **Animation** của module **GAME_UNITY**. Trong một trò chơi có scene, GameObject, prefab, Animator, `MonoBehaviour` và bộ điều khiển vật lý, lựa chọn nguồn chuyển động ảnh hưởng trực tiếp đến va chạm, gameplay, camera, hiệu ứng bước chân và hiệu năng ở thiết bị đích. Mục tiêu không phải tuyên bố một phương án tốt hơn trong mọi tình huống, mà là **chọn, cấu hình và kiểm chứng** đúng hành vi.

Sau bài học, bạn có thể:

- Phân biệt **animation làm thay đổi tư thế xương** với **root motion làm thay đổi vị trí/hướng của nhân vật**.
- Dự đoán khác biệt giữa clip *in-place* và clip có quãng đường chuyển động.
- Hiểu tác dụng của `Animator.applyRootMotion`, `OnAnimatorMove`, `Animator.deltaPosition` và `Animator.deltaRotation`.
- Xây dựng hai nhân vật thử nghiệm: một có vận tốc do code quyết định, một dùng độ dịch chuyển từ clip thông qua `CharacterController`.
- Chẩn đoán tình trạng **trôi chân**, tốc độ không khớp, quay sai hướng, nhân vật xuyên tường hoặc di chuyển hai lần.
- Quyết định khi nào dùng kết hợp hai kỹ thuật, với **một nguồn có thẩm quyền tại một thời điểm**.

## 1. Hai khái niệm không được đánh đồng

**Animation pose** là dữ liệu thay đổi tư thế của mô hình, chẳng hạn góc đầu gối, bước chân, vai, tay và các xương của rig. **Chuyển động nhân vật trong thế giới** là sự thay đổi vị trí hoặc rotation của GameObject/capsule đại diện cho nhân vật.

### Root motion

Root motion là **độ dịch chuyển và/hoặc độ quay được trích xuất từ animation** để áp dụng cho đối tượng trong scene. Ví dụ clip bước tới dài 1,5 m trong 1 giây có thể tạo chuyển động về phía trước khoảng 1,5 đơn vị thế giới trong một điều kiện scale và cấu hình nhất định.

Chuỗi ý nghĩa:

```text
Animation clip có chuyển động gốc
             |
             v
Animator đánh giá pose và root delta
             |
             +-- Áp root motion tự động (khi cấu hình cho phép)
             |
             +-- Hoặc OnAnimatorMove xử lý delta thủ công
             |
             v
Vị trí / rotation nhân vật thay đổi trong scene
```

### Code-driven movement

Code-driven movement có nghĩa **logic gameplay** quyết định hướng, vận tốc và độ dịch chuyển của nhân vật; clip animation chủ yếu **biểu diễn** trạng thái tương ứng.

```text
Input / AI / gameplay state
           |
           v
Character motor (Move / Rigidbody / controller khác)
           |
           +----> vị trí, rotation nhân vật
           |
           +----> Animator parameters
                         |
                         v
                    Pose chạy / đi / đứng
```

Một clip chạy *in-place* vẫn có chuyển động chân rất rõ nhưng không tạo quãng đường đáng kể cho root GameObject. Đó **không phải lỗi** nếu motor code đang thực hiện việc di chuyển.

| Câu hỏi | Root motion điều khiển chuyển động | Code điều khiển chuyển động |
| --- | --- | --- |
| Quãng đường đi tới đến từ đâu? | Delta được trích xuất từ animation clip/blend. | Vận tốc, input, AI và phép tính của motor. |
| Đổi tốc độ chạy bằng cách nào? | Đổi clip, tốc độ phát, blend, hoặc có quy tắc scale root delta. | Đổi tham số motor; điều chỉnh tốc độ animation cho khớp. |
| Clip khác có thể làm tốc độ thực khác? | Có, nếu root delta của các clip khác nhau. | Không nhất thiết, vì motor có thể giữ vận tốc độc lập clip. |
| Dễ khóa khoảng lao của animation tấn công? | Thường thuận tiện khi displacement được tác giả clip xác định. | Có thể làm được nhưng phải thiết kế đường lao bằng code. |
| Dễ làm điều khiển đổi hướng chính xác theo input? | Cần quy tắc chọn/hướng clip và xử lý root delta. | Thường trực tiếp hơn. |
| Va chạm vật lý tự được bảo đảm? | **Không**. Cần áp chuyển động qua cơ chế phù hợp. | Cũng **không tự động**: phụ thuộc motor được chọn. |

## 2. Root bone, root transform và clip in-place

Trong rig nhân vật có thể có xương tên `Root`, `Hips` hoặc `Pelvis`. Tuy nhiên, **tên xương không tự xác định cách Animator di chuyển GameObject**. Unity xử lý root motion dựa trên loại rig, dữ liệu clip và các thiết lập import/retargeting.

Hai tình huống phổ biến:

- **Clip in-place:** chân chạy và xương chuyển động, nhưng nhân vật ở gần cùng một vị trí gốc sau một chu kỳ. Motor phải tạo chuyển động trong thế giới nếu gameplay muốn nhân vật đi tới.
- **Clip có chuyển động tịnh tiến:** dữ liệu animation chứa tiến triển vị trí theo thời gian; Animator có thể trích xuất root delta để nhân vật dịch chuyển.

Ví dụ clip tấn công `DashAttack` đưa nhân vật tiến 2 m trong 0,5 giây. Nếu root delta được áp dụng đầy đủ, tốc độ **trung bình** xấp xỉ 4 m/s; tốc độ **tức thời** có thể thay đổi theo đường cong animation. Chỉnh `Animator.speed` hoặc thời gian phát clip có thể làm tốc độ di chuyển theo thời gian thực thay đổi.

**Quan trọng:** clip có vẻ bước tới trong cửa sổ preview **chưa chắc** đã tạo root motion đúng khi nhập vào prefab. Một số chuyển động có thể đang nằm ở pose/xương, đã được *bake into pose* hoặc không được xuất thành root trajectory. Vì vậy cần kiểm tra cả **dữ liệu clip** lẫn **thiết lập import**, không chỉ nhìn chân bước.

## 3. Thiết lập import animation ảnh hưởng root motion

Với clip nhập từ FBX và rig **Humanoid**, trong Inspector của model/Animation clip thường có các nhóm như:

| Nhóm thiết lập | Ý nghĩa | Hệ quả cần quan sát |
| --- | --- | --- |
| **Root Transform Rotation** | Quy định cách trích xuất rotation gốc; có tùy chọn *Bake Into Pose* và lựa chọn tham chiếu hướng. | Clip quay tại chỗ hay làm GameObject thực sự đổi hướng? |
| **Root Transform Position (Y)** | Quy định trích xuất chuyển động gốc theo phương đứng. | Nhảy/leo có điều khiển độ cao của root hay chỉ thay pose? |
| **Root Transform Position (XZ)** | Quy định trích xuất chuyển động ngang trên mặt phẳng. | Clip có thể tạo quãng đường tiến trong scene hay bị giữ tại chỗ? |
| **Based Upon / Offset** | Chọn tham chiếu và hiệu chỉnh hướng/vị trí gốc theo dữ liệu clip. | Root delta có thể đổi chiều hoặc có độ lệch ngoài ý muốn. |
| **Loop Pose / Loop Time** | Hỗ trợ lặp clip và chuyển tiếp pose. | Vòng chạy có bị giật tại điểm nối hay không? |

Với **Generic rig**, cơ chế root node và các tùy chọn import tương ứng có thể khác Humanoid. Hãy dựa vào dữ liệu rig thật và bản Unity đang sử dụng; không chép cứng cấu hình Humanoid sang mọi model.

**“Bake Into Pose” không phải nút bật/tắt animation tổng thể.** Nó ảnh hưởng việc chuyển động của thành phần root tương ứng được giữ trong pose hay đóng góp vào quãng đường/rotation gốc trích xuất. Muốn một clip đi bộ thực sự đẩy nhân vật tiến, hãy kiểm tra phần Position XZ và dữ liệu chuyển động nguồn. Với clip nhảy, cách xử lý Position Y phải nhất quán với nguồn trọng lực của game, nếu không nhân vật có thể nhảy “hai lần” hoặc bị khóa cao độ không mong muốn.

Khi clip được nhập và retarget sang avatar khác, hãy kiểm tra **khoảng dịch chuyển ở tốc độ phát thực tế**. Dáng chạy và chiều dài bước giữa các nhân vật có thể khác nhau, làm xuất hiện trôi chân nếu giữ cùng một quy tắc vận tốc mà không hiệu chỉnh.

## 4. Animator.applyRootMotion và OnAnimatorMove

`Animator` có thuộc tính `applyRootMotion`, thường xuất hiện dưới dạng **Apply Root Motion** trong Inspector.

**Trường hợp 1 — Animator tự áp root motion:** nếu không có callback `OnAnimatorMove` tự xử lý, bật `Apply Root Motion` để Animator sử dụng chuyển động gốc được trích xuất từ clip (khi dữ liệu clip thực sự có root delta). Cách này dễ thử nhanh với một GameObject không cần motor va chạm phức tạp.

**Trường hợp 2 — code sở hữu chuyển động:** tắt `Apply Root Motion` và cho motor tự cập nhật vị trí/hướng. Animator vẫn chơi clip chạy, nhưng không được thêm một quãng dịch chuyển root ngoài motor.

**Trường hợp 3 — xử lý root motion thủ công:** một `MonoBehaviour` trên GameObject có Animator triển khai `OnAnimatorMove()`. Khi callback này được triển khai, Unity giao trách nhiệm áp root motion cho code; việc bật/tắt `applyRootMotion` **không tự thay thế** xử lý đó. Trong callback, bạn có thể đọc:

```csharp
private Animator animator;

private void Awake()
{
    animator = GetComponent<Animator>();
}

private void OnAnimatorMove()
{
    Vector3 delta = animator.deltaPosition;
    Quaternion deltaRotation = animator.deltaRotation;
    // Tự quyết định cách áp vào motor/Transform/Rigidbody.
}
```

Đây là đoạn minh họa đặt trong lớp `MonoBehaviour` trên cùng đối tượng với Animator. `deltaPosition` là **độ dịch chuyển của lần đánh giá animation**, không phải vận tốc đơn vị/giây. Muốn tính vận tốc gần đúng, chia delta cho thời gian cập nhật tương ứng (khi thời gian đó lớn hơn 0).

**Tránh hiểu nhầm:** chỉ gắn `OnAnimatorMove` nhưng để phần thân rỗng có thể khiến Animator không tự áp root delta. Ngược lại, vừa cho Animator tự di chuyển vừa cho motor cộng thêm cùng delta khiến nhân vật đi quá xa hoặc trông như di chuyển hai lần.

Việc thay đổi `Animator.applyRootMotion` trong runtime có thể khiến Animator tái khởi tạo; vì vậy không nên bật/tắt liên tục mỗi frame để phối hợp clip. Với các trạng thái chuyển quyền sở hữu chuyển động phức tạp, hãy định nghĩa một **motor điều phối** rõ ràng thay vì thay cờ không kiểm soát.

## 5. Ví dụ A: nhân vật chạy bằng code, animation chỉ biểu diễn

Tạo một prefab `CodeDrivenPlayer` gồm `CharacterController`, `Animator` và model được gắn với Animator. Tạo Animator Controller có tham số float **`Speed`**, trạng thái Idle/Run hoặc Blend Tree phù hợp. Có thể dùng clip chạy in-place.

Tạo file **`CodeDrivenCharacterMotor.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(CharacterController), typeof(Animator))]
public sealed class CodeDrivenCharacterMotor : MonoBehaviour
{
    [SerializeField, Min(0f)] private float moveSpeed = 4f;
    [SerializeField, Min(0f)] private float gravity = 25f;

    private CharacterController controller;
    private Animator animator;
    private float verticalSpeed;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
        animator = GetComponent<Animator>();

        // Motor code giữ toàn quyền quyết định displacement.
        animator.applyRootMotion = false;
    }

    private void Update()
    {
        // Input Manager cũ; xem phần thiết lập bên dưới.
        Vector2 input = Vector2.ClampMagnitude(
            new Vector2(
                Input.GetAxisRaw("Horizontal"),
                Input.GetAxisRaw("Vertical")),
            1f);

        Vector3 horizontalVelocity =
            new Vector3(input.x, 0f, input.y) * moveSpeed;

        if (controller.isGrounded && verticalSpeed < 0f)
            verticalSpeed = -2f;

        verticalSpeed -= gravity * Time.deltaTime;

        Vector3 displacement =
            (horizontalVelocity + Vector3.up * verticalSpeed)
            * Time.deltaTime;

        controller.Move(displacement);

        // Animation nhận thông tin để biểu diễn, không quyết định tốc độ.
        animator.SetFloat(
            "Speed", input.magnitude, 0.12f, Time.deltaTime);
    }
}
```

**Điều kiện để ví dụ hoạt động:**

1. `CodeDrivenCharacterMotor` và `Animator` nằm trên cùng root GameObject có `CharacterController`.
2. Animator Controller có tham số float tên đúng **`Speed`** và một Blend Tree/transition để hiển thị Idle/Run.
3. Nếu dùng `Input.GetAxisRaw`, dự án phải bật **Legacy Input Manager** hoặc chế độ **Both** trong Active Input Handling. Nếu dự án chỉ dùng **Input System Package (New)**, thay phần đọc input bằng Input Actions, không cần đổi ý tưởng motor.
4. Không có script `OnAnimatorMove` khác trên root đang bổ sung displacement.

Khi giữ phím di chuyển, nhân vật đi ở tốc độ đặt bởi `moveSpeed`; thay clip Run bằng một clip khác **không tự đổi tốc độ di chuyển** nếu các điều kiện motor giữ nguyên. Tuy nhiên, nếu tốc độ chân trong clip không khớp tốc độ thực, người chơi sẽ thấy **foot sliding**.

Ví dụ chỉ điều khiển chuyển động ngang theo trục XZ thế giới, chưa có nhảy, camera-relative movement, coyote time hoặc moving platform. Chúng thuộc trách nhiệm mở rộng của motor, không phải lý do để cho Animator âm thầm cộng chuyển động.

## 6. Ví dụ B: CharacterController nhận displacement từ root motion

Để va chạm có cơ hội xử lý đường đi do animation tạo ra, ta có thể lấy root delta từ Animator rồi đưa qua `CharacterController.Move` thay vì để Animator tự đặt Transform mà không qua motor.

Tạo file **`RootMotionCharacterMotor.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(CharacterController), typeof(Animator))]
public sealed class RootMotionCharacterMotor : MonoBehaviour
{
    [SerializeField, Min(0f)] private float gravity = 25f;

    private CharacterController controller;
    private Animator animator;
    private float verticalSpeed;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
        animator = GetComponent<Animator>();
    }

    private void OnAnimatorMove()
    {
        float dt = Time.deltaTime;
        if (dt <= 0f)
            return;

        // Ở ví dụ này: animation sở hữu XZ, code sở hữu độ cao.
        // Tránh dùng đồng thời root delta Y và gravity Y.
        Vector3 planarDelta = Vector3.ProjectOnPlane(
            animator.deltaPosition, Vector3.up);

        if (controller.isGrounded && verticalSpeed < 0f)
            verticalSpeed = -2f;

        verticalSpeed -= gravity * dt;

        controller.Move(
            planarDelta + Vector3.up * verticalSpeed * dt);

        // Rotation gốc do animation quyết định.
        transform.rotation *= animator.deltaRotation;
    }
}
```

**Thiết lập clip:** dùng clip đi/chạy có root displacement XZ hợp lệ và clip Idle không tự di chuyển quá mức. Trên prefab gắn `CharacterController`/`Animator`, chỉ dùng script này làm motor. `OnAnimatorMove` là nơi code **tự xử lý** root delta; không trông chờ ô Apply Root Motion tự thực hiện thay công việc trong callback.

Trong ví dụ, `Animator.deltaPosition` tạo **quãng đường theo mặt phẳng XZ** mỗi lần animator đánh giá; `gravity` riêng tính phần Y, nên không lấy `deltaPosition.y` để tránh hai nguồn điều khiển độ cao. `transform.rotation *= animator.deltaRotation` cho phép clip quay hướng nhân vật; nếu game muốn góc nhìn theo camera/input, phải quy định xem rotation của clip hay motor được ưu tiên.

**Giới hạn cần hiểu:** đây là motor minh họa **đi/chạy trên mặt phẳng**. Nó chưa xử lý root motion nhảy/leo, chống giật khi mất tiếp xúc sàn, clipping ở bậc thang, nền chuyển động hoặc chính sách xoay dựa trên camera. Chỉ tính gravity khi `OnAnimatorMove` được gọi; nếu Animator bị tắt hoặc không còn được cập nhật, chu trình di chuyển của ví dụ cũng dừng. Đối với gameplay phức tạp, hãy thiết kế lifecycle và thời điểm cập nhật phù hợp.

## 7. Khi dùng Rigidbody thì xử lý khác thế nào?

Không nên lấy code của `RootMotionCharacterMotor` rồi thay `controller.Move` bằng `transform.position += delta` trên một **Rigidbody dynamic** đang chịu physics solver. Nếu cả animation và vật lý cùng sở hữu Transform, va chạm, velocity và interpolation dễ trở nên thiếu nhất quán.

| Loại nhân vật | Cách tổ chức phù hợp |
| --- | --- |
| **CharacterController** | Đưa độ dịch chuyển từ code hoặc root animation qua `CharacterController.Move`; tự xử lý gravity/jump. |
| **Rigidbody dynamic** | Để solver và motor vật lý quyết định chuyển động trong `FixedUpdate`; animation chủ yếu theo trạng thái motor, hoặc thiết kế riêng việc chuyển root delta thành mục tiêu vận tốc/lực. |
| **Rigidbody kinematic** | Có thể dùng root delta làm **mục tiêu di chuyển**, rồi áp dụng qua `Rigidbody.MovePosition`/`MoveRotation` trong bước vật lý thích hợp. |
| **Chỉ hiển thị/cinematic không cần va chạm** | Có thể thử Animator tự áp root motion trực tiếp lên Transform nếu không có motor khác tranh quyền. |

Nếu nhận delta trong `OnAnimatorMove` nhưng áp vào Rigidbody trong `FixedUpdate`, phải giải quyết **hai nhịp thời gian**: Animator có thể được đánh giá theo frame thường hoặc theo chế độ cập nhật vật lý, tùy cấu hình. Không nên gọi `MovePosition` rải rác từ các callback khác nhau rồi kỳ vọng chuyển động đồng đều; hãy đồng bộ cập nhật Animator và solver, hoặc tích lũy/tiêu thụ delta có kiểm soát, sau đó kiểm thử interpolation và CCD trên Player.

**Root motion không tự giải quyết tunneling.** Vật thể di chuyển nhanh xuyên Collider vẫn cần xem xét cấu hình va chạm, cách áp movement, độ dày collider, fixed timestep và loại Rigidbody. Ngược lại, chuyển động code-driven cũng có thể va chạm ổn định nếu được áp dụng qua motor đúng.

## 8. Tốc độ, blending và trôi chân

Một sai lệch rất hay gặp: clip đi bộ thể hiện bước dài 0,8 m trong 0,8 giây (trung bình 1 m/s), trong khi motor code di chuyển 4 m/s. Bàn chân sẽ **trượt trên sàn** vì hình ảnh không tương ứng quãng đường thực.

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Chân trượt khi code-driven | Tốc độ/chu kỳ chân không khớp tốc độ motor. | Đồng bộ `Animator` parameter, blend tree hoặc playback speed với velocity thực. |
| Root-motion clip mới làm nhân vật đi nhanh hơn | Clip có root delta mỗi giây lớn hơn clip cũ. | Kiểm tra quãng đường clip, tốc độ phát và thiết kế state/blend. |
| Root-motion gần như không di chuyển | Clip in-place, Position XZ đã bake hoặc import root không đúng. | Kiểm tra clip preview, import settings và `Animator.deltaPosition`. |
| Nhân vật đổi hướng đột ngột khi chuyển state | Clip có root rotation khác hoặc hướng tham chiếu import không nhất quán. | Kiểm tra Root Transform Rotation, góc offset, transition và hướng mô hình. |
| Đang lao thì bị chặn ở tường nhưng animation vẫn tiến | Collider/motor không di chuyển được trong khi clip tiếp tục mô tả bước. | Thiết kế stop, hit reaction, animation matching hoặc phát lại clip phù hợp. |
| Nhân vật đi thêm quãng đường ngoài dự kiến | Animator tự áp motion và motor cũng cộng displacement. | Xác định một nguồn sở hữu, không áp root hai lần. |

### Đo tốc độ từ deltaPosition

Trong `OnAnimatorMove`, có thể quan sát tốc độ ngang do clip tạo ra:

```csharp
Vector3 planarDelta = Vector3.ProjectOnPlane(
    animator.deltaPosition, Vector3.up);

float dt = Time.deltaTime;
float rootSpeed = dt > 0f
    ? planarDelta.magnitude / dt
    : 0f;
```

Khi clip blend giữa Idle và Run, root delta thường thay đổi theo blend. Đo tốc độ trên **đường thẳng trong một khoảng thời gian đủ dài** thay vì suy luận từ một frame chuyển trạng thái. Nếu chuyển động quay tại chỗ, độ dài deltaPosition không phản ánh góc quay; khi đó cần xem `deltaRotation`.

Với code-driven, `Animator.SetFloat("Speed", ...)` nên nhận một biến có **ngữ nghĩa rõ**. Nếu Blend Tree nhận tốc độ đơn vị m/s, truyền `CharacterController.velocity.magnitude` hoặc tốc độ motor đã đo (lọc thành phần Y nếu chỉ biểu diễn chạy ngang); nếu Blend Tree được thiết kế nhận giá trị 0–1, truyền một hệ số chuẩn hóa. Không lẫn hai kiểu đơn vị này.

## 9. Có thể kết hợp root motion và code-driven không?

Có. Nhiều game dùng **code-driven locomotion** cho chạy/nhảy thông thường nhưng dùng **root motion có kiểm soát** cho những động tác cần quãng đường chính xác theo clip như lunge, roll, leo qua vật cản hoặc animation tương tác.

Tuy nhiên, không nên để hai hệ cùng cập nhật vị trí trên cùng một frame. Hãy định nghĩa **chế độ chuyển động**:

```mermaid
stateDiagram-v2
    [*] --> CodeLocomotion
    CodeLocomotion --> AnimationAction: Bắt đầu dash/leo
    AnimationAction --> CodeLocomotion: Hoàn tất hoặc hủy
    CodeLocomotion --> Disabled: Chết / cutscene
    AnimationAction --> Disabled: Chết / cutscene
    Disabled --> CodeLocomotion: Spawn lại và bind motor
```

| Chế độ | Nguồn displacement | Lưu ý |
| --- | --- | --- |
| `CodeLocomotion` | Motor tính theo input/AI, collision và thời gian. | Animator chỉ phản ánh tốc độ/trạng thái. |
| `AnimationAction` | Motor nhận `Animator.deltaPosition` có chọn lọc. | Khóa hoặc hạn chế input theo luật động tác; áp qua cơ chế va chạm. |
| `Disabled` | Không motor nào tự dịch chuyển. | Có thể bàn giao quyền điều khiển cho cutscene, ragdoll hoặc scene flow. |

**Thiết kế khuyến nghị:** một motor/coordinator là nơi duy nhất áp displacement. Nó nhận dữ liệu code hoặc root delta tùy chế độ, rồi đưa qua `CharacterController.Move` hoặc motor vật lý đã chọn. Khi chuyển chế độ cần dọn velocity tạm, xác định điều gì xảy ra nếu animation bị ngắt và đồng bộ hướng nhìn/camera.

Tránh giải pháp “mỗi frame bật `Animator.applyRootMotion` khi đang attack, tắt khi đang run” mà không xem xét tái khởi tạo Animator, thứ tự cập nhật và khả năng hai hệ áp chuyển động. Một `OnAnimatorMove` có cơ chế kiểm soát rõ thường dễ dự đoán hơn cho hệ lai.

## 10. Bài thực hành: hai prefab, cùng một scene

**Mục tiêu:** tự quan sát nguồn chuyển động và kiểm tra sự khác biệt giữa clip in-place, root motion tự động và root delta được áp qua CharacterController.

### Chuẩn bị

1. Dùng một dự án Unity 3D có một model humanoid hoặc generic, một clip `Idle` và một clip `WalkForward`. Ưu tiên có **hai phiên bản** của WalkForward: **in-place** và **có root translation XZ**. Nếu chỉ có một clip, hãy thử thiết lập import để quan sát; không giả định mọi clip đều có chuyển động gốc.
2. Tạo scene `RootMotionLab` với sàn và tường có Collider, camera nhìn bao quát, một prefab `CodeDrivenPlayer` và một prefab `RootMotionPlayer`.
3. Hai prefab đều có `Animator` và `CharacterController` phù hợp với kích thước model, nhưng **chỉ bật một motor trong mỗi lượt**: `CodeDrivenCharacterMotor` hoặc `RootMotionCharacterMotor`.
4. Thiết kế Animator Controller có tham số `Speed` để điều khiển Idle/Run cho code-driven. Với root-motion player, đặt một clip WalkForward có root delta vào state mặc định và cho phát lặp để quan sát (đảm bảo hướng chạy không đi ra khỏi scene ngay).

### Các lượt thử độc lập

| Lượt | Thiết lập | Điều cần quan sát |
| --- | --- | --- |
| A | Code-driven + clip Run in-place; `Apply Root Motion` tắt | Nhấn hướng di chuyển: vị trí đi theo `moveSpeed`, clip chỉ tạo pose. |
| B | Code-driven + clip Run có root translation, nhưng `Apply Root Motion` vẫn tắt | Tốc độ vị trí vẫn do motor quyết định; chân có thể trượt nếu tốc độ clip không khớp. |
| C | Tạm dùng Animator tự áp root motion, **không gắn motor/OnAnimatorMove**, với clip có root XZ và không có nhu cầu va chạm trong lượt này | Model dịch chuyển từ dữ liệu clip; kiểm tra quãng đường và rotation, lưu ý cách này chưa bảo đảm collision motor. |
| D | RootMotionCharacterMotor + clip có root XZ | Delta animation được chuyển thành yêu cầu `CharacterController.Move`; quan sát va tường. |
| E | RootMotionCharacterMotor + clip in-place | Model có thể chạy chân tại chỗ nhưng không tiến theo XZ vì root delta ngang gần 0. |

**Cách thực hiện lượt C an toàn:** dùng một **bản sao nhân vật** không có `RootMotionCharacterMotor` hay script di chuyển; Animator không có `OnAnimatorMove` tùy chỉnh; bật **Apply Root Motion** và đặt nhân vật ở nơi thoáng. Sau khi thử, quay lại prefab đúng cho các lượt khác. Không bật cùng lúc Animator tự dịch chuyển và CharacterController motor trên cùng nhân vật.

### Đo quãng đường

Giả sử một clip có root translation ngang 1 m trong 0,5 s, ở tốc độ phát 1 và không bị chặn:

```text
Tốc độ trung bình = quãng đường / thời gian
                  = 1 m / 0,5 s
                  = 2 m/s
```

Hãy thử thay `moveSpeed` từ 2 sang 4 trong code-driven; ghi xem **quãng đường thực** thay đổi thế nào. Sau đó ở root-motion, thay tốc độ phát clip hoặc blend để quan sát sự thay đổi root displacement theo thời gian thực. Các con số thực tế phải lấy từ **clip đang dùng**, không mặc định mọi WalkForward đều có quãng đường đúng như ví dụ.

### Tiêu chí hoàn thành

- Chỉ ra được **ai** quyết định vị trí thế giới trong từng lượt.
- Phân biệt clip chạy tại chỗ với clip tạo root translation.
- Hiểu vì sao `Apply Root Motion` và `OnAnimatorMove` không có vai trò giống nhau.
- Thử va chạm với tường mà không đồng thời cho hai motor tranh quyền.
- Giải thích được một trường hợp trôi chân và một cách đồng bộ clip với tốc độ di chuyển.
- Biết dùng log/Inspector để phân biệt animation pose đang chạy với root delta có giá trị thực.

## 11. Chẩn đoán và kiểm thử trên Player

Khi nhân vật có chuyển động bất thường, hãy kiểm tra theo thứ tự:

| Dấu hiệu | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Chân chạy nhưng GameObject đứng im | Clip in-place, Position XZ baked, root delta gần 0, hoặc Animator root bị tắt. | Chọn code-driven nếu đúng ý định, hoặc sửa nguồn/import root motion. |
| Nhân vật chạy nhanh gấp đôi | Có motor code và root delta đều được áp không? | Giữ một hệ áp displacement tại một thời điểm. |
| Model quay lệch | Trục forward của rig, import Root Transform Rotation, rotation của Animator và motor. | Quy định pivot/model offset và hệ chịu trách nhiệm xoay. |
| Chân trượt | Chu kỳ bước và tốc độ vị trí không khớp. | Hiệu chỉnh playback speed/blend hoặc tốc độ motor; đo thay vì đoán. |
| Đang root motion thì xuyên tường | Animation có thể đã đặt Transform mà không qua collision motor. | Dùng CharacterController hoặc motor Rigidbody phù hợp để áp delta. |
| Khi blend Idle–Run nhân vật đổi tốc độ lạ | Blend làm thay đổi root delta trong mỗi frame. | Kiểm tra blended clips và mục tiêu tốc độ của state. |
| Nhảy cao bất thường | Clip có root Y và code cũng cộng gravity/jump. | Chỉ một cơ chế quyết định dịch chuyển dọc; xử lý root Y có chủ đích. |
| Camera rung dù nhân vật đi đúng | Khác nhịp cập nhật Animator, motor, Rigidbody và camera. | Đồng bộ update mode, camera follow và interpolation nếu liên quan. |
| Chỉ sai trên thiết bị đích | FPS, animation evaluation, physics step hoặc tải CPU/GPU khác Editor. | Thử Player với Profiler và log nguồn delta/velocity theo trạng thái. |

Một log chẩn đoán hữu ích cần có: **animation state**, `Animator.deltaPosition`, `Animator.deltaRotation`, displacement motor yêu cầu, vị trí thực sau xử lý va chạm và cờ đang dùng root motion hay code-driven. Không ghi log từng frame trong bản phát hành; dùng chế độ debug giới hạn và đo bằng Unity Profiler khi cần.

Nếu nhân vật thuộc dự án có **network multiplayer**, cần thêm quyết định về **quyền sở hữu trạng thái** và đồng bộ vị trí giữa máy: root motion không tự tạo ra netcode hoặc bảo đảm mọi máy mô phỏng hoàn toàn giống nhau. Với local multiplayer, mỗi player vẫn cần motor và Animator riêng để input của người này không làm đối tượng người khác di chuyển.

## 12. Câu hỏi tự kiểm tra

1. Clip chạy tại chỗ có bắt buộc phải làm `Transform.position` thay đổi không? Vì sao?
2. Trong code-driven movement, đâu là nơi quyết định quãng đường đi tới: Animator hay motor?
3. `Animator.deltaPosition` là **vận tốc** hay **độ dịch chuyển của một lần đánh giá animation**?
4. Khi đã triển khai `OnAnimatorMove`, có thể mặc định `Apply Root Motion` tự áp đầy đủ chuyển động cho mình không?
5. Vì sao dùng root motion không đồng nghĩa va chạm với tường sẽ tự được ngăn?
6. Khi clip nhảy có root translation theo Y, còn code cũng áp gravity/jump, nguy cơ nào xuất hiện?
7. Foot sliding xuất hiện khi nào trong một nhân vật code-driven và có thể xử lý ra sao?
8. Khi game dùng code-driven chạy bình thường nhưng root motion cho đòn lao, nên quản lý quyền điều khiển vị trí như thế nào?

**Đáp án đối chiếu:**

1. **Không.** Clip có thể chỉ đổi pose chân/xương mà root XZ gần 0, hoặc hệ thống được cấu hình bake/không áp chuyển động gốc.
2. **Motor** quyết định vận tốc và displacement; Animator biểu diễn pose theo trạng thái tương ứng.
3. **Độ dịch chuyển** của lần đánh giá; muốn ra vận tốc gần đúng thì chia cho delta thời gian phù hợp.
4. **Không.** Khi `OnAnimatorMove` được triển khai, code phải quyết định cách sử dụng root delta.
5. Root delta là dữ liệu chuyển động, không phải thuật toán va chạm; phải áp qua controller hoặc physics motor thích hợp.
6. **Hai nguồn dịch chuyển dọc** có thể cộng chồng, làm nhân vật nhảy/rơi không đúng.
7. Khi tốc độ chân/chu kỳ bước không tương ứng tốc độ thế giới; điều chỉnh playback/blend và motor trên cơ sở đo.
8. Dùng **một motor/coordinator**, xác định rõ mode, bàn giao quyền sở hữu displacement và dọn trạng thái khi vào/ra động tác.

**Kết luận:** root motion lấy quãng đường và hướng quay từ **animation**, còn code-driven lấy chúng từ **quy tắc gameplay**. Cả hai cùng có thể dùng Animator, CharacterController, Rigidbody và camera, nhưng phải có **một nơi quyết định chuyển động thực tế**. Hãy chọn theo độ chính xác điều khiển, yêu cầu tương tác vật lý và mức độ choreography của động tác, rồi kiểm chứng clip/import, collision và tốc độ trên Player của thiết bị đích.
