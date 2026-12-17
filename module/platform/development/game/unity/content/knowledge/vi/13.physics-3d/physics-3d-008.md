# Sử dụng joint và ràng buộc cho cơ cấu vật lý

## 1. Bài toán: nối các vật thể mà vẫn để vật lý hoạt động

Trong Unity 3D, một cánh cửa cần xoay quanh bản lề, xích đu cần treo vào khung, các toa xe cần gắn với nhau và vật bị kéo có thể nối với một sợi dây đàn hồi. Nếu điều khiển từng `Transform` bằng cách gán vị trí và góc quay mỗi frame, các đối tượng có thể xuyên collider, lệch trục hoặc không phản ứng hợp lý với lực va chạm.

**Joint** là Component ràng buộc quan hệ vật lý giữa `Rigidbody` mang Joint và một `Rigidbody` khác, hoặc một điểm cố định trong thế giới. **Rigidbody Constraints** là cách khóa các bậc tự do của *một* Rigidbody. Hai công cụ này phục vụ những nhu cầu khác nhau:

- Joint trả lời: “Hai vật (hoặc vật và thế giới) được phép chuyển động **tương đối** như thế nào?”.
- Constraints trả lời: “Rigidbody này bị cấm tịnh tiến hoặc quay theo những **trục** nào?”.
- Collider và vật liệu vật lý vẫn quyết định **tiếp xúc/va chạm**; Joint không thay thế chúng.

Sau bài học, bạn sẽ chọn đúng loại Joint 3D, cấu hình `anchor`/`connectedAnchor`, tạo cửa bản lề điều khiển bằng C#, hiểu `ConfigurableJoint`, xử lý rung/đứt khớp và kiểm thử cơ cấu trên thiết bị đích.

## 2. Mô hình cơ bản: sáu bậc tự do

Một vật rắn trong không gian 3D có **sáu bậc tự do (degrees of freedom, DOF)**: ba tịnh tiến theo X/Y/Z và ba quay quanh X/Y/Z. Joint hạn chế một hoặc nhiều DOF **tương đối giữa hai vật**. Ví dụ:

| Cơ cấu | Tịnh tiến tương đối | Quay tương đối | Cách mô hình hóa |
| --- | --- | --- | --- |
| Hai vật hàn cứng | Khóa cả ba trục | Khóa cả ba trục | `FixedJoint`. |
| Cửa bản lề | Tâm khớp không được rời nhau | Chỉ quay quanh một trục | `HingeJoint`. |
| Dây đàn hồi/vật kéo lò xo | Có khoảng cách cho phép và lực phục hồi | Phụ thuộc cấu hình | `SpringJoint`. |
| Khớp vai ragdoll | Gần như giữ chung tâm khớp | Quay trong giới hạn góc | `CharacterJoint` hoặc `ConfigurableJoint`. |
| Cơ cấu trượt/tay máy phức tạp | Khóa, giới hạn hoặc cho phép từng trục | Khóa, giới hạn hoặc cho phép từng trục | `ConfigurableJoint`. |

Một cảnh Unity 3D phải dùng `Rigidbody`, `Collider` và các Joint 3D. Những kiểu `Rigidbody2D`, `HingeJoint2D`, `SpringJoint2D` thuộc **hệ vật lý 2D riêng**; không kết nối trực tiếp chúng với Joint 3D.

### Những thành phần bắt buộc và tùy chọn

Trong cơ cấu thực tế, GameObject chuyển động thường có `Rigidbody` và `Collider`. Joint được gắn lên GameObject có Rigidbody. `Connected Body` chỉ định Rigidbody còn lại; nếu bỏ trống, Joint gắn vào **một điểm trong thế giới**. Collider giúp vật thể tương tác với môi trường nhưng không phải mọi Joint đều bắt buộc phải có collider để được tạo.

```mermaid
flowchart LR
    Frame[Khung tĩnh hoặc điểm thế giới] ---|HingeJoint| Door[Rigidbody: cánh cửa]
    Door ---|BoxCollider| World[Va chạm với môi trường]
```

**Khuyến nghị tổ chức Prefab:** nếu hai Rigidbody phải nối với nhau, đặt chúng trong một Prefab cơ cấu hoặc bind `connectedBody` sau khi `Instantiate`. Đừng giữ một tham chiếu tới Rigidbody của một Scene đã bị unload trong một manager sống xuyên Scene.

## 3. Chọn Joint theo yêu cầu

| Loại Joint | Nên dùng khi | Cấu hình quan trọng |
| --- | --- | --- |
| **`FixedJoint`** | Ghép hai Rigidbody thành cơ cấu cứng, có thể tách khi lực quá lớn | `connectedBody`, `breakForce`, `breakTorque`. Không phải phép gộp mesh/rigidbody thực sự. |
| **`HingeJoint`** | Cánh cửa, bánh xe, tay quay quay quanh một trục | `anchor`, `axis`, `useLimits`, `limits`, `useMotor`, `motor`, `useSpring`. |
| **`SpringJoint`** | Vật bị kéo bởi lò xo, dây đàn hồi mang tính xấp xỉ | `spring`, `damper`, `minDistance`, `maxDistance`, các anchor. |
| **`CharacterJoint`** | Khớp kiểu ragdoll cần giới hạn góc xoay | Swing/twist limits, trục và anchor; cần kiểm tra hướng cấu hình. |
| **`ConfigurableJoint`** | Piston, khớp nhiều trục, giới hạn quay phức tạp, cơ cấu có drive | X/Y/Z Motion, Angular X/Y/Z Motion, linear/angular limits, drives, projection. |

Không nên chọn `ConfigurableJoint` chỉ vì nó nhiều tùy chọn. Với một cánh cửa xoay một trục, `HingeJoint` thường dễ cấu hình và debug hơn. Với một vật cần chuyển động dọc một ray duy nhất nhưng các dạng Joint có sẵn không diễn đạt được, `ConfigurableJoint` là lựa chọn phù hợp hơn.

## 4. Hiểu đúng Anchor, Connected Anchor và Axis

Ba trường thường gây sai nhất khi ráp cơ cấu:

- **`anchor`:** vị trí điểm nối trong **tọa độ local của GameObject gắn Joint**.
- **`connectedAnchor`:** vị trí điểm nối trong **tọa độ local của connected Rigidbody**. Khi `connectedBody == null`, nó biểu diễn điểm nối **trong world space**.
- **`axis`:** hướng trục chính của Joint trong **tọa độ local của GameObject gắn Joint** (với Hinge, đây là trục quay).

Ví dụ cánh cửa rộng 1 unit với pivot Transform đặt tại **tâm cửa**. Mép bản lề bên trái ở `anchor = (-0.5, 0, 0)`. Nếu cửa đứng theo phương Y và mặt cánh cửa nằm trong mặt phẳng XY, trục xoay bản lề là `axis = (0, 1, 0)` ở local space. Cấu hình sẽ sai nếu dùng thế giới Y trong khi GameObject đã bị xoay khiến local Y không còn theo phương bản lề mong muốn.

| Tình huống | `Connected Body` | `Connected Anchor` |
| --- | --- | --- |
| Cửa gắn vào bản lề đứng yên trong thế giới | `None` | Tọa độ **world** của bản lề. |
| Cửa gắn với một khung có Rigidbody | Rigidbody của khung | Tọa độ **local** của khung tại bản lề. |
| Hai vật tạo một cơ cấu chuyển động cùng nhau | Rigidbody của vật thứ hai | Phải tính dựa trên vị trí tương ứng của khớp ở vật thứ hai. |

`Auto Configure Connected Anchor` giúp Unity tự đặt điểm nối phía bên kia dựa trên cấu hình hiện tại. Khi muốn điều khiển chính xác tâm cơ cấu bằng code hoặc khi cần một điểm neo cố định trong thế giới, có thể tắt nó và gán `connectedAnchor` thủ công. **Đừng đổi `anchor` rồi quên đồng bộ `connectedAnchor`** trong chế độ thủ công: solver sẽ tìm cách kéo hai điểm neo lại với nhau, gây giật ngay khi Play.

## 5. Thực hành chính: cửa bản lề 3D

### 5.1. Dựng Scene và Prefab

Tạo một Scene thử nghiệm gồm sàn có `BoxCollider`, một khung cửa đứng yên và GameObject `Door`. Trên `Door`:

1. Thêm `BoxCollider` vừa khít cánh cửa và một `Rigidbody` loại động (không bật `Is Kinematic`); đặt `Use Gravity` theo thiết kế, ví dụ có thể tắt cho cửa thử để dễ quan sát.
2. Thêm `HingeJoint`; để `Connected Body = None` vì khung cửa trong ví dụ cố định với thế giới.
3. Để Transform của cửa có scale `(1,1,1)` trong ví dụ. Chọn kích thước cánh cửa rộng 1 unit, điểm pivot ở giữa, cạnh trái là bản lề.
4. Đặt trục bản lề theo **local Y**. Bật `Use Limits` và đặt khoảng xoay khoảng `0° đến 100°` so với tư thế tham chiếu ban đầu.
5. Gắn `DoorHingeController` dưới đây. Dùng nút UI, `ContextMenu` trong Inspector hoặc code gameplay gọi `OpenDoor`/`CloseDoor`.

### 5.2. Mã cấu hình và điều khiển motor

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
[RequireComponent(typeof(HingeJoint))]
public sealed class DoorHingeController : MonoBehaviour
{
    [SerializeField] private Vector3 localHingePoint =
        new Vector3(-0.5f, 0f, 0f);
    [SerializeField, Min(0f)] private float motorForce = 80f;
    [SerializeField, Min(0f)] private float angularSpeed = 60f;

    private HingeJoint hinge;

    private void Awake()
    {
        hinge = GetComponent<HingeJoint>();

        // Không có connected Rigidbody: neo cửa vào thế giới.
        hinge.connectedBody = null;
        hinge.autoConfigureConnectedAnchor = false;
        hinge.anchor = localHingePoint;
        hinge.axis = Vector3.up; // local Y
        hinge.connectedAnchor =
            transform.TransformPoint(localHingePoint);

        JointLimits limits = hinge.limits;
        limits.min = 0f;
        limits.max = 100f;
        hinge.limits = limits;
        hinge.useLimits = true;
        hinge.useSpring = false;
        hinge.useMotor = false;
    }

    [ContextMenu("Demo/Open Door")]
    public void OpenDoor() => SetMotor(angularSpeed);

    [ContextMenu("Demo/Close Door")]
    public void CloseDoor() => SetMotor(-angularSpeed);

    public void StopMotor()
    {
        if (hinge != null)
            hinge.useMotor = false;
    }

    private void SetMotor(float targetVelocityDegPerSecond)
    {
        if (hinge == null) return;

        JointMotor motor = hinge.motor;
        motor.targetVelocity = targetVelocityDegPerSecond;
        motor.force = motorForce;
        motor.freeSpin = false;
        hinge.motor = motor;
        hinge.useMotor = true;
    }
}
```

**Cách chạy thử:** nhấn Play, chọn component trên `Door` và dùng menu thử `Demo/Open Door`, rồi `Demo/Close Door`. `targetVelocity` là tốc độ góc đích (độ/giây); `force` là giới hạn nỗ lực của motor để đạt tốc độ đó, không phải bảo đảm cửa luôn quay đúng số độ mỗi giây khi bị vật cản chặn.

Mẫu này giả định **cửa và tâm neo đã ở đúng tư thế đóng trước khi chạy `Awake`**. Nếu pivot GameObject nằm ngay mép bản lề thì `localHingePoint` nên là `Vector3.zero`, không phải `(-0.5,0,0)`. Nếu chuyển cửa sang nơi khác bằng cách dịch chuyển Transform sau khi Awake, điểm neo vào thế giới **không tự dời theo**; hãy cập nhật lại `connectedAnchor` hoặc mô hình cửa nối với Rigidbody của khung.

**Giới hạn của mẫu:** motor vẫn có thể tiếp tục ép ở giới hạn góc đến khi bạn gọi `StopMotor` hoặc đổi trạng thái. Trong game thật, nên xây state `Closed / Opening / Open / Closing`, đo `hinge.angle` cùng tốc độ, ngắt motor khi đạt ngưỡng và xử lý va chạm/vật cản. Không ép vị trí hay góc quay của Transform để “sửa” chuyển động ngay khi solver đang điều khiển cánh cửa.

### 5.3. Khi nên dùng Spring thay cho Motor?

`HingeJoint` còn có `useSpring` và `JointSpring` để cửa có xu hướng trở về một góc đích, ví dụ cửa tự đóng. Spring tạo lực phục hồi và thường cần `damper` để bớt dao động. Nếu muốn cảm giác **cửa có lò xo tự đóng**, dùng cấu hình spring; nếu muốn **cửa được mô-tơ chủ động mở theo tốc độ**, dùng motor. Tránh bật cả hai một cách tùy tiện vì hai cơ chế có thể cùng cố điều khiển chuyển động theo chính sách khác nhau.

## 6. SpringJoint và FixedJoint trong cơ cấu thực tế

### SpringJoint: giữ khoảng cách bằng lực đàn hồi

Giả sử một quả cầu được kéo về điểm neo. Gắn `Rigidbody` và `SphereCollider` vào cầu, thêm `SpringJoint` và cấu hình:

| Thuộc tính | Giá trị thử nghiệm | Ý nghĩa |
| --- | --- | --- |
| `Connected Body` | None | Neo vào một điểm trong thế giới. |
| `Auto Configure Connected Anchor` | Tắt nếu tự gán điểm neo | Cố định vị trí anchor theo ý muốn. |
| `Spring` | 25 | Độ mạnh lực đàn hồi; tăng quá cao có thể rung nếu solver và timestep không phù hợp. |
| `Damper` | 4 | Giảm dao động theo chuyển động tương đối. |
| `Min Distance` | 1 | Mức khoảng cách phía dưới của vùng mô hình lò xo. |
| `Max Distance` | 3 | Mức khoảng cách phía trên của vùng mô hình lò xo. |

SpringJoint dùng lực theo độ lệch khoảng cách và không có nghĩa một sợi dây cứng luôn giữ **đúng 3 unit**. Nếu muốn dây căng không dài quá một ngưỡng và không có lực nén khi chùng, hãy cân nhắc mô hình khoảng cách có giới hạn bằng `ConfigurableJoint` hoặc một giải pháp dây chuyên biệt, rồi kiểm thử hành vi cụ thể thay vì dùng spring và giả định nó là dây không giãn.

### FixedJoint: nối cứng nhưng vẫn là ràng buộc của solver

Trong một cơ cấu như khối hàng được chốt vào phương tiện, `FixedJoint` giữ vị trí và hướng tương đối giữa hai Rigidbody. Khi lực tác động quá lớn, Joint có thể **đứt** nếu cấu hình `breakForce` hoặc `breakTorque` phù hợp. Giá trị mặc định vô hạn có nghĩa Joint không được thiết kế để đứt bởi ngưỡng hữu hạn.

Ví dụ cảnh báo khi Joint bị đứt:

```csharp
using UnityEngine;

public sealed class JointBreakReporter : MonoBehaviour
{
    private void OnJointBreak(float breakForce)
    {
        Debug.Log(
            $"Joint 3D trên đối tượng này đã đứt. Lực báo cáo: {breakForce}",
            this);

        // VFX/âm thanh phải được xử lý qua cơ chế gameplay phù hợp.
    }
}
```

Gắn script này lên GameObject chứa Joint cần theo dõi. Callback `OnJointBreak` dành cho **Joint 3D**; Joint 2D có callback riêng. Việc Joint đứt không có nghĩa GameObject hoặc Rigidbody tự bị hủy. Dùng `breakForce`/`breakTorque` để tạo gameplay phá khớp có chủ đích, đừng xem việc khớp bị đứt ngoài ý muốn là giải pháp cho cơ cấu rung.

## 7. Rigidbody Constraints khác Joint như thế nào?

Trong Inspector của `Rigidbody`, mục **Constraints** cho phép khóa dịch chuyển và quay theo từng trục. Nó phù hợp với một số tình huống như thang máy chỉ đi thẳng đứng hoặc đạo cụ không được lật.

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class VerticalLiftConstraints : MonoBehaviour
{
    private void Awake()
    {
        Rigidbody body = GetComponent<Rigidbody>();
        // Chỉ cho phép tịnh tiến theo Y; khóa mọi góc quay.
        body.constraints =
            RigidbodyConstraints.FreezePositionX |
            RigidbodyConstraints.FreezePositionZ |
            RigidbodyConstraints.FreezeRotation;
    }
}
```

Mẫu này chỉ **giới hạn hướng chuyển động**, không tự tạo lực nâng: vẫn cần logic điều khiển lực/vận tốc hợp lệ hoặc một cơ cấu vật lý khác. Các trục FreezePosition/FreezeRotation của Rigidbody được diễn giải theo hệ trục **world** trong mô hình Rigidbody thông thường; không coi chúng là trục tùy chỉnh của một ray nghiêng. Với cơ cấu trượt trên một hướng local bất kỳ hoặc phụ thuộc vào một Rigidbody khác, hãy dùng Joint thích hợp.

Không khóa toàn bộ Rotation của Rigidbody rồi kỳ vọng `HingeJoint` có thể quay cánh cửa. Nếu cả Joint và Constraints cùng cố giữ DOF trái ngược, solver không thể thực hiện chuyển động mong muốn.

## 8. ConfigurableJoint: thiết kế cơ cấu có nhiều DOF

`ConfigurableJoint` cho phép kiểm soát **sáu DOF tương đối**. Mỗi bậc tự do có chế độ `Locked`, `Limited` hoặc `Free`:

| Trường | Chức năng | Ví dụ |
| --- | --- | --- |
| `X Motion`, `Y Motion`, `Z Motion` | Hạn chế tịnh tiến tương đối theo hệ trục khớp | Piston chỉ được trượt dọc X: X = Limited, Y/Z = Locked. |
| `Angular X Motion` | Hạn chế quay quanh trục chính | Khớp chỉ được quay X trong giới hạn cho trước. |
| `Angular Y Motion`, `Angular Z Motion` | Hạn chế quay quanh hai trục góc còn lại | Khóa hai trục của khớp quay. |
| `Linear Limit` | Quy định phạm vi cho những trục tuyến tính ở chế độ Limited | Quãng trượt tối đa; cần xem ý nghĩa giới hạn và khung tọa độ. |
| `Low/High Angular X Limit`; `Angular Y/Z Limit` | Các giới hạn góc tương ứng | Biên độ khớp tay hoặc bản lề phức tạp. |
| `X/Y/Z Drive`; `Angular Drives` | Điều khiển bằng lực/lò xo đến vị trí hoặc vận tốc mục tiêu | Tay máy, piston có chủ động đẩy/kéo. |

Một thiết lập ý tưởng cho **piston chỉ chuyển động dọc trục X của Joint**:

```csharp
using UnityEngine;

[RequireComponent(typeof(ConfigurableJoint))]
public sealed class PistonJointSetup : MonoBehaviour
{
    [SerializeField, Min(0f)] private float travelLimit = 1f;

    private void Awake()
    {
        ConfigurableJoint joint = GetComponent<ConfigurableJoint>();
        joint.axis = Vector3.right;
        joint.secondaryAxis = Vector3.up;

        joint.xMotion = ConfigurableJointMotion.Limited;
        joint.yMotion = ConfigurableJointMotion.Locked;
        joint.zMotion = ConfigurableJointMotion.Locked;

        joint.angularXMotion = ConfigurableJointMotion.Locked;
        joint.angularYMotion = ConfigurableJointMotion.Locked;
        joint.angularZMotion = ConfigurableJointMotion.Locked;

        SoftJointLimit limit = joint.linearLimit;
        limit.limit = travelLimit;
        joint.linearLimit = limit;
    }
}
```

Đây là **cấu hình ràng buộc**, chưa phải motor. Cơ cấu chỉ dịch chuyển khi lực tác động hoặc khi được một drive phù hợp điều khiển. `axis` và `secondaryAxis` xác định khung tọa độ của Joint; nếu chúng không vuông góc hợp lý, hướng chuyển động có thể khác kỳ vọng. Trục `X` của Joint **không nhất thiết là X thế giới**.

Khi dùng `Target Position`, `Target Rotation` và `Drive`, cần hiểu không gian mục tiêu và các thông số spring/damper/maximum force. Tránh đưa trực tiếp tọa độ world vào field target của Joint mà chưa kiểm tra hệ tọa độ khớp và cấu hình `configuredInWorldSpace`; đây là nguồn gây rung hoặc chuyển động theo hướng ngược. Với ragdoll phức tạp, ưu tiên cấu hình từng khớp, kiểm thử tư thế nghỉ và giới hạn góc trước khi thêm drive.

## 9. Tại sao joint rung, nổ lực hoặc xuyên va chạm?

Solver của hệ vật lý tìm cách thỏa nhiều ràng buộc trong **các bước thời gian rời rạc**. Nếu đặt các Rigidbody chồng lên nhau, anchor lệch lớn, tỉ lệ khối lượng quá chênh hoặc motor quá mạnh, sai số có thể gây rung và chuyển động không thực tế.

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Bấm Play, cửa bị kéo giật khỏi vị trí | `anchor` và `connectedAnchor` không trùng vị trí world ở tư thế ban đầu | Hiển thị vị trí hai anchor, kiểm tra Auto Configure và local/world space. |
| Cửa không quay | Rigidbody kinematic, Rotation bị Freeze, `axis` sai hoặc motor chưa bật | Kiểm tra Rigidbody, Joint axis và Use Motor. |
| Cửa quay sai hướng hoặc giới hạn góc lạ | Local axis và tư thế tham chiếu không như dự kiến | Cấu hình lại pivot/axis, kiểm tra min/max trong Inspector. |
| Hai vật nối rung mạnh | Tỉ lệ mass quá chênh, collider xâm nhập, solver chưa hội tụ | Xử lý overlap, điều chỉnh mass hợp lý, kiểm tra solver iterations. |
| Vật nảy hoặc đẩy nhau ở ngay khớp | Hai Collider của hai vật nối vẫn va chạm khi thiết kế không cần | Kiểm tra `Enable Collision` của Joint và layer collision matrix. |
| Vật xuyên qua đối tượng ở tốc độ cao | Bước vật lý lớn, collision detection chưa phù hợp hoặc tốc độ quá cao | Kiểm tra `Fixed Timestep`, chế độ collision detection và collider. |
| Motor ép mãi ở góc giới hạn | `useMotor` giữ target velocity dù cửa đã chạm limit | Tắt/đổi motor bằng state machine hoặc dùng spring đúng mục đích. |
| Joint thường xuyên tự đứt | `breakForce`/`breakTorque` đặt quá thấp so với tải thực | Theo dõi lực và ngưỡng, phân biệt va chạm ngoài ý muốn. |
| Kết quả trong Editor khác trên thiết bị đích | Chênh lệch frame/physics settings, thời gian tải và chi phí CPU | Đo trên build cùng tham số; tránh dựa vào FPS của Scene View. |

### Những công cụ tinh chỉnh quan trọng

- **`Fixed Timestep`:** vật lý cập nhật theo nhịp cố định (thường `FixedUpdate`). Giảm bước có thể cải thiện độ ổn định nhưng tăng chi phí CPU; không phải chỉnh càng thấp càng tốt.
- **Solver iterations / velocity iterations:** có thể cải thiện hội tụ cho chuỗi nhiều Joint, nhất là tỉ lệ khối lượng khó; tăng chúng sẽ tốn CPU.
- **Interpolation:** giúp hình ảnh của Rigidbody mượt hơn giữa các bước vật lý, **không** thay thế việc sửa constraint sai.
- **Collision Detection:** xem chế độ phù hợp với tốc độ và loại body; CCD không bảo đảm chữa mọi trường hợp xuyên collider.
- **Projection của ConfigurableJoint:** giúp giảm sai lệch vị trí/góc khi solver không giữ được ràng buộc, nhưng có thể tạo hiệu chỉnh đột ngột; dùng sau khi sửa anchor, mass và cấu hình cơ bản.
- **`Enable Collision`:** cho phép các rigidbody được nối có thể va chạm với nhau khi cần. Mặc định các phần của một cơ cấu thường không cần tự va chạm ngay tại chỗ nối, nhưng lựa chọn phụ thuộc mô hình.
- **Mass Scale / Connected Mass Scale:** là trọng số khối lượng *dùng trong giải ràng buộc*, không thay đổi trực tiếp khối lượng vật lý thực tế; chỉ tinh chỉnh khi hiểu đánh đổi.

Đừng tăng đồng thời motor force, solver iterations và giảm timestep mà không có phép đo: khó biết điều gì thực sự khắc phục lỗi.

## 10. Vòng đời, Prefab và nguyên tắc cập nhật vật lý

Joint chịu sự chi phối của hệ vật lý. Các điểm đáng nhớ khi đưa vào gameplay:

1. **Tạo và bind trước khi mô phỏng:** nếu cả hai Rigidbody được spawn runtime, chỉ gán `connectedBody` sau khi hai instance tồn tại; đảm bảo anchor đúng theo tọa độ hiện tại. Tránh tạo một Prefab với serialized reference tới một Rigidbody chỉ có trong Scene khác.
2. **Điều khiển theo bước vật lý:** lực, mục tiêu Rigidbody và các lệnh điều khiển liên tục thường được chuẩn bị/áp dụng ở `FixedUpdate`. Đọc input ở `Update` rồi lưu trạng thái để sử dụng trong bước vật lý; không đồng nhất FPS render với số bước mô phỏng.
3. **Hạn chế gán trực tiếp Transform:** dịch/teleport Rigidbody động đang bị Joint ràng buộc có thể phá điều kiện neo. Nếu cần đặt lại toàn bộ cơ cấu, tạm dừng/điều phối trạng thái, đặt lại nhất quán các body và tham chiếu, tránh chỉ chuyển một đầu.
4. **Dọn đúng vòng đời:** khi Scene unload hoặc GameObject bị Destroy, các tham chiếu C# đang giữ Joint/Rigidbody có thể không còn hợp lệ. Đừng để manager `DontDestroyOnLoad` tiếp tục ra lệnh lên cơ cấu của Scene cũ.
5. **Tách định nghĩa và trạng thái:** Prefab giữ các tham số mặc định (Joint settings, khối lượng, collider); instance runtime giữ trạng thái đang mở/đóng, góc hiện tại, đã đứt hay chưa. Nếu reset level, tái tạo trạng thái có chủ đích.

Một Joint hoạt động đúng về ràng buộc **không** tự tạo logic gameplay: cửa khóa cần điều kiện mở, cầu treo cần phát âm thanh khi rung, khớp bị đứt cần VFX; các hành vi đó nên nằm trong MonoBehaviour hoặc hệ thống riêng.

## 11. Kiểm thử và đo hiệu năng

Trong Unity Editor, mở cửa sổ **Physics Debugger** (vị trí trong menu Window/Analysis phụ thuộc phiên bản) và bật hiển thị collider/Joint nếu có tùy chọn tương ứng. Khi test, có thể dùng `Gizmos` để vẽ hai điểm neo và trục quay giúp phát hiện lỗi tọa độ. Lặp lại ở bản build có cấu hình vật lý giống môi trường đích.

| Ca thử | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Cửa tự do | `HingeJoint`, motor/spring tắt, dùng lực nhẹ | Cửa quay quanh đúng local Y, tâm bản lề không trôi đáng kể. |
| Giới hạn góc | Limits từ 0° tới 100°, mở bằng motor | Không vượt giới hạn đáng kể khi solver hoạt động bình thường; không ép chuyển động vô hạn. |
| Đóng cửa | Motor target velocity âm, rồi StopMotor ở tư thế đóng | Cửa trở lại gần vị trí ban đầu mà không xoay sai trục. |
| Chặn vật lý | Đặt một BoxCollider ngăn cửa | Cửa phản ứng với va chạm; không xuyên dễ dàng trong điều kiện thử. |
| Neo có Rigidbody | Nối cửa với Rigidbody của khung, kiểm tra local connectedAnchor | Hai điểm neo tương ứng chuyển động hợp lý khi khung dịch chuyển. |
| Spring | Thả quả cầu lệch điểm neo, thử hai giá trị damper | Vật dao động với mức giảm chấn quan sát được, không bị giật vô hạn. |
| FixedJoint đứt | Đặt ngưỡng hữu hạn, tạo lực đủ lớn | Có thể kích hoạt callback `OnJointBreak`; hai body không bị xóa chỉ vì Joint đứt. |
| Piston | Khóa Y/Z và mọi quay, giới hạn tịnh tiến X | Di chuyển dọc đúng trục Joint dưới tác động lực. |
| Hiệu năng | Tăng số cơ cấu từ 5 lên 50, giữ Scene và đầu vào ổn định | Đo CPU Physics, FixedUpdate và thời gian frame; tìm ngưỡng phù hợp thiết bị. |

**Điều cần đo:** dùng Unity Profiler xem CPU Physics, số bước mô phỏng, các spike trong FixedUpdate và ảnh hưởng khi thêm nhiều Joint. Trên thiết bị yếu, hàng trăm cơ cấu nhiều body, solver iterations lớn và collider phức tạp có thể tốn đáng kể CPU. Cân nhắc tắt mô phỏng của cơ cấu ở xa, dùng hình ảnh/animation khi không cần vật lý tương tác, hoặc giảm số khớp, nhưng phải kiểm thử việc kích hoạt lại.

## 12. Bài tập vận dụng: cầu nâng và cửa điều khiển

Thiết kế một màn chơi Unity 3D có:

- Cửa rộng 1 unit, pivot ở giữa, bản lề ở mép trái; chỉ xoay quanh trục local Y, giới hạn mở `0° → 90°`.
- Một thang nâng chỉ đi theo trục Y thế giới, không được nghiêng khi mang Player.
- Một hàng hóa gắn cứng vào xe qua chốt, cần tách nếu lực quá lớn.
- Một vật phẩm được treo vào khung bằng SpringJoint, thử nhiều hệ số giảm chấn.

**Yêu cầu:**

1. Chọn Joint hoặc Rigidbody Constraints cho từng đối tượng và giải thích một câu về DOF được phép.
2. Ghi giá trị local `anchor` của cửa, cách xác định `connectedAnchor` nếu gắn vào world; giải thích điều gì thay đổi nếu gắn vào một khung có Rigidbody.
3. Viết quy tắc điều khiển cửa mở/đóng, bao gồm ngưỡng dừng motor, trường hợp vật cản và không sửa Transform trực tiếp.
4. Dự đoán lỗi nếu cửa có `FreezeRotationY` nhưng vẫn dùng HingeJoint quay quanh Y.
5. Lập ít nhất năm ca kiểm thử có một ca Joint bị đứt và một ca đo Physics Profiler khi nhiều cơ cấu hoạt động.

### Tự đối chiếu

| Đối tượng | Đáp án hợp lý |
| --- | --- |
| Cửa | `HingeJoint`; `anchor=(-0.5,0,0)`; connectedAnchor thế giới trùng điểm bản lề lúc đóng; giới hạn 0–90°; motor có state dừng. |
| Thang nâng | `RigidbodyConstraints.FreezePositionX/FreezePositionZ/FreezeRotation` nếu trục đi là Y thế giới; cần cơ chế sinh chuyển động riêng. |
| Hàng hóa gắn xe | `FixedJoint` nối hai Rigidbody với `breakForce`/`breakTorque` hữu hạn phù hợp, lắng nghe `OnJointBreak` khi cần. |
| Vật phẩm treo | `SpringJoint` với anchor đúng, `spring`/`damper` và khoảng cách được thiết kế; quan sát mức dao động. |
| Cửa bị FreezeRotationY | Ràng buộc bổ sung ngăn chính DOF cần cho Hinge quay; phải bỏ FreezeRotationY và kiểm tra joint/solver. |

## 13. Tổng kết

Để xây cơ cấu vật lý 3D trong Unity, hãy bắt đầu từ **bậc tự do mong muốn** rồi chọn công cụ nhỏ nhất diễn đạt đúng ràng buộc: `HingeJoint` cho bản lề, `FixedJoint` cho nối cứng, `SpringJoint` cho đàn hồi, `CharacterJoint` cho một số khớp ragdoll và `ConfigurableJoint` cho cơ cấu nhiều trục. Kiểm tra **hai điểm neo, hệ tọa độ, trục Joint và trạng thái Rigidbody** trước khi tăng lực motor hoặc số solver iteration.

Khi kết hợp Joint với MonoBehaviour, Prefab, Scene và collider, giữ việc điều khiển vật lý theo bước thích hợp, quản lý tham chiếu runtime và đo trên thiết bị đích. **Một cơ cấu tốt vừa có chuyển động đúng, vừa có thể giải thích lý do đúng từ các ràng buộc đã cấu hình**, không chỉ trông đúng trong một lần chạy Editor.
