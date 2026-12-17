# Quay về mục tiêu và xử lý các hướng suy biến

Trong Unity, một tháp pháo cần hướng nòng súng về nhân vật, kẻ địch cần nhìn theo người chơi, còn camera có thể phải hướng về điểm quan tâm. Bài toán tưởng đơn giản — “xoay về mục tiêu” — dễ gặp lỗi khi hai đối tượng ở cùng vị trí, mục tiêu nằm ngay phía trên hoặc hướng nhìn gần song song với trục **up**. Nếu không xử lý, đối tượng có thể giật xoay, lật trục, sinh góc không hợp lệ hoặc ghi lỗi liên tục.

Bài thuộc chương **Toán chuyển động** của module **GAME_UNITY**. Các phép toán vector và quaternion ở đây được áp dụng khi dựng scene, điều khiển GameObject/prefab bằng C# và `MonoBehaviour`, gắn camera, mô hình nhân vật, hệ thống bắn đạn hoặc hiệu ứng; đồng thời cần lưu ý sự khác nhau giữa xoay `Transform` và xoay đối tượng chịu vật lý trên thiết bị đích.

**Mục tiêu học tập:**

- Tính vector từ vật thể đến mục tiêu và suy ra hướng quay trong 3D hoặc 2D.
- Biết khi nào dùng `Transform.LookAt`, `Quaternion.LookRotation`, `Mathf.Atan2` và `Quaternion.RotateTowards`.
- Nhận diện **hướng suy biến**: vector bằng/gần 0, hướng song song với `up`, hình chiếu lên mặt phẳng bằng 0 và tham chiếu mục tiêu bị hủy.
- Xử lý các trường hợp trên bằng kiểm tra độ dài, chọn trục tham chiếu dự phòng và giữ hướng hợp lệ gần nhất.
- Phân biệt quay tự do 3D với quay chỉ quanh trục Y (yaw) hoặc quay trên mặt phẳng XY của game 2D.

## 1. Từ vị trí đến vector hướng

Giả sử vật thể có vị trí thế giới **P**, mục tiêu có vị trí **T**. Vector hướng *từ vật thể đến mục tiêu* là:

```text
d = T - P
distance = |d|
forward = d / |d|        (chỉ hợp lệ khi |d| > 0)
```

Trong Unity:

```csharp
Vector3 direction = target.position - transform.position;
float distance = direction.magnitude;
Vector3 unitDirection = direction.normalized;
```

Các vị trí ở đây là `transform.position`, tức tọa độ **world**. Dấu trừ rất quan trọng: `target.position - transform.position` hướng **đến** mục tiêu; đổi thứ tự sẽ quay ra **xa** mục tiêu.

**Ví dụ số:** vật thể ở `P = (2, 0, 3)`, mục tiêu ở `T = (5, 0, 7)`:

- `d = (3, 0, 4)`.
- `|d| = √(3² + 4²) = 5`.
- Vector chuẩn hóa `forward = (0.6, 0, 0.8)`.

Vector `forward` chỉ biểu diễn **hướng**, không chứa khoảng cách. Muốn điều khiển vật thể quay về hướng này, ta cần đổi hướng thành **rotation**.

## 2. LookAt, LookRotation và quy ước trục hướng về trước

Unity coi **trục local +Z** của `Transform` là `transform.forward`, **+Y** là `transform.up` và **+X** là `transform.right`.

| API | Sử dụng khi | Lưu ý |
| --- | --- | --- |
| `transform.LookAt(targetPosition, up)` | Muốn xoay ngay Transform để trục +Z hướng về một **điểm**. | Cần vị trí khác nhau và một trục up hợp lệ để xác định cách nghiêng quanh trục nhìn. |
| `Quaternion.LookRotation(forward, up)` | Đã có **vector hướng**, muốn tạo một quaternion đích rồi gán/nội suy. | `forward` không được là vector 0; `forward` và `up` không nên thẳng hàng. |
| `Quaternion.RotateTowards(current, target, maxDegreesDelta)` | Xoay dần với giới hạn **độ mỗi lần cập nhật**. | Nhân tốc độ góc (độ/giây) với `Time.deltaTime`. |
| `Quaternion.Slerp(a, b, t)` | Nội suy từ một hướng đến hướng khác theo tiến độ `t` từ 0 đến 1. | `t` không phải tốc độ góc theo độ/giây. |

Hai cách đơn giản cho đối tượng 3D có trục mặt trước là +Z:

```csharp
// Biến target là Transform đã được gán và không trùng vị trí.
transform.LookAt(target.position, Vector3.up);

// Tương đương về ý định, nhưng giữ được quaternion đích để quay dần.
Vector3 forward = (target.position - transform.position).normalized;
Quaternion desired = Quaternion.LookRotation(forward, Vector3.up);
transform.rotation = desired;
```

Các đoạn trên **chỉ minh họa trường hợp hướng hợp lệ**. Trong code thực tế phải kiểm tra trường hợp suy biến trước khi gọi. `LookRotation` được thiết kế để định hướng trục **local +Z** theo `forward` và cố gắng đặt trục +Y theo `up`.

**Nếu mesh nhân vật hoặc nòng súng được dựng hướng về local +X hoặc −Z**, phép quay có thể đúng về mặt toán học nhưng mô hình vẫn “nhìn lệch”. Cách dễ bảo trì là dùng một **GameObject cha làm pivot chuẩn +Z**, đặt mesh làm con rồi xoay mesh cục bộ một lần theo hướng trục xuất phát; script điều khiển xoay pivot. Không nên bù góc ngẫu nhiên trong mọi phép tính hướng.

## 3. Hướng suy biến là gì?

Một phép xoay không chỉ cần vector tới mục tiêu mà còn cần một quy ước về **trục lên** để xác định hướng nghiêng (*roll*). Các trường hợp sau cần chính sách rõ ràng:

| Tình huống | Vì sao có vấn đề? | Xử lý an toàn |
| --- | --- | --- |
| `target.position == transform.position` | `d = Vector3.zero`, không có hướng nhìn duy nhất. | Bỏ qua cập nhật, giữ rotation gần nhất; hoặc dùng hướng mặc định đã xác định. |
| `|d|` rất nhỏ | Sai số số thực hoặc chuyển động nhỏ làm hướng thay đổi mạnh giữa các frame. | Dùng ngưỡng khoảng cách `epsilon` trước khi chuẩn hóa. |
| `forward` song song hoặc gần song song với `up` | Không xác định được một trục phải/trái ổn định chỉ từ hai vector gần thẳng hàng; phép quay quanh trục forward có nhiều đáp án. | Chiếu trục up cũ lên mặt phẳng vuông góc forward hoặc chọn trục up dự phòng không song song. |
| Chỉ quay trên mặt phẳng XZ nhưng mục tiêu nằm thẳng phía trên/dưới | Hình chiếu của `d` xuống mặt phẳng XZ bằng 0; **không có hướng yaw mới**. | Giữ yaw trước đó, không buộc quay về góc 0. |
| Mục tiêu bị `Destroy` hoặc chưa được gán | Tham chiếu không còn là đối tượng Unity hợp lệ. | Kiểm tra `target == null`, dừng/đổi mục tiêu theo thiết kế. |
| Tọa độ đầu vào có `NaN`/`Infinity` | Các phép toán sau có thể lan truyền giá trị không hợp lệ. | Xác thực dữ liệu đầu vào từ hệ thống bên ngoài hoặc phép tính có nguy cơ chia cho 0. |

Trong Unity, `Quaternion.LookRotation(Vector3.zero)` không phải cách diễn đạt một hướng hợp lệ và có thể ghi lỗi. Với hai hướng không độc lập tuyến tính (`forward` và `up` thẳng hàng), ngay cả khi Unity áp dụng cơ chế dự phòng nội bộ, **hướng roll do ứng dụng mong muốn vẫn không được xác định duy nhất**.

### Vì sao epsilon cần có đơn vị?

Nếu logic dùng **khoảng cách world**, hãy chọn một ngưỡng tương ứng kích thước scene, ví dụ `0.01` world unit đối với nhân vật. Kiểm tra bình phương để tránh phép căn bậc hai không cần thiết:

```csharp
Vector3 d = target.position - transform.position;
float epsilon = 0.01f;

if (d.sqrMagnitude <= epsilon * epsilon)
{
    // Đã ở quá gần; giữ hướng cũ.
    return;
}

Vector3 forward = d.normalized;
```

So với việc kiểm tra `d == Vector3.zero`, ngưỡng này có thể giảm hiện tượng rung hướng khi mục tiêu nằm sát vật thể. Nếu thế giới có tỉ lệ khác, hãy chọn epsilon theo **quy mô gameplay** chứ không sao chép một hằng số cho mọi hệ thống.

## 4. Quay tự do 3D hay chỉ quay ngang?

Trước khi viết code, xác định vật thể được phép xoay trên những trục nào.

**Quay tự do 3D:** tháp pháo bay, mắt nhân vật hoặc camera có thể cần **pitch và yaw** để nhìn đến mục tiêu cao/thấp. Khi mục tiêu nằm sát trục up, cần xử lý roll như mục 3.

**Chỉ quay ngang (yaw-only):** nhân vật đứng trên sàn thường chỉ được phép quay quanh trục **Y thế giới**, không chúi đầu theo độ cao của mục tiêu. Khi đó hãy loại bỏ thành phần hướng theo Y:

```csharp
Vector3 displacement = target.position - transform.position;
Vector3 horizontal = Vector3.ProjectOnPlane(
    displacement, Vector3.up);

if (horizontal.sqrMagnitude > 0.0001f)
{
    Quaternion desired = Quaternion.LookRotation(
        horizontal.normalized, Vector3.up);
    transform.rotation = desired;
}
```

`Vector3.ProjectOnPlane(d, Vector3.up)` là phép chiếu vector xuống mặt phẳng **XZ**, tương đương đặt `d.y = 0` khi trục up là Y thế giới. Nếu mục tiêu ở thẳng phía trên hoặc ngay dưới nhân vật, `horizontal` bằng 0 và ta **giữ yaw cũ**.

Với mặt phẳng chuyển động nghiêng tùy ý, cần dùng **pháp tuyến của mặt phẳng** thay cho `Vector3.up` và bảo đảm nó không bằng 0. Đặc biệt, nếu nhân vật đứng trên mặt đất dốc, “quay theo trục up thế giới” và “quay quanh pháp tuyến mặt đất” là hai chính sách khác nhau.

## 5. Ví dụ hoàn chỉnh: xoay an toàn về mục tiêu trong 3D

Tạo `TargetFacing3D.cs`, gắn vào pivot của nhân vật hoặc tháp pháo. Gán `target` trong Inspector. Ví dụ có hai chế độ: **Yaw Only** cho vật thể trên sàn và **Full 3D** cho vật thể có thể nhìn lên/xuống.

```csharp
using UnityEngine;

public sealed class TargetFacing3D : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private bool yawOnly = true;
    [SerializeField, Min(0f)] private float turnSpeed = 180f;
    [SerializeField, Min(0.0001f)] private float minDirectionLength = 0.01f;
    [SerializeField] private Vector3 preferredUp = Vector3.up;

    private void Update()
    {
        if (target == null)
            return;

        // Hai world position: hướng từ pivot đến mục tiêu.
        Vector3 direction = target.position - transform.position;

        if (yawOnly)
        {
            // Chỉ xét hướng trên mặt phẳng XZ.
            direction = Vector3.ProjectOnPlane(direction, Vector3.up);
        }

        float epsilon = Mathf.Max(0.0001f, minDirectionLength);
        if (direction.sqrMagnitude <= epsilon * epsilon)
        {
            // Không có hướng hữu ích: giữ rotation hiện tại.
            return;
        }

        Vector3 forward = direction.normalized;
        Vector3 up = Vector3.up;

        if (!yawOnly)
        {
            up = preferredUp.sqrMagnitude > 0.000001f
                ? preferredUp.normalized
                : Vector3.up;

            // Khi up gần song song với forward, hướng roll mơ hồ.
            if (Vector3.Cross(forward, up).sqrMagnitude < 0.000001f)
            {
                // Ưu tiên giữ hướng up hiện tại, sau khi bỏ thành phần
                // song song forward, để giảm thay đổi roll đột ngột.
                Vector3 lastUp = Vector3.ProjectOnPlane(
                    transform.up, forward);

                if (lastUp.sqrMagnitude > 0.000001f)
                {
                    up = lastUp.normalized;
                }
                else
                {
                    // Chọn một trục chắc chắn không gần song song.
                    up = Mathf.Abs(Vector3.Dot(forward, Vector3.up)) < 0.9f
                        ? Vector3.up
                        : Vector3.right;
                }
            }
        }

        Quaternion desired = Quaternion.LookRotation(forward, up);

        // turnSpeed có đơn vị độ/giây.
        transform.rotation = Quaternion.RotateTowards(
            transform.rotation,
            desired,
            turnSpeed * Time.deltaTime);
    }
}
```

**Cách đọc code:**

1. `target == null` bảo vệ trường hợp chưa gán hoặc đối tượng Unity đã bị hủy.
2. `ProjectOnPlane` bỏ độ cao khi chỉ quay yaw; nếu hình chiếu quá nhỏ thì giữ góc cũ thay vì quay ngẫu nhiên.
3. Trong Full 3D, `preferredUp` được chuẩn hóa và có phương án dự phòng nếu giá trị cấu hình gần 0.
4. `Cross(forward, up)` kiểm tra hai hướng gần thẳng hàng: độ dài tích có hướng rất nhỏ nghĩa là không thể suy ra hệ trục ổn định từ hai hướng đó.
5. `ProjectOnPlane(transform.up, forward)` cố gắng giữ hướng lên cũ để giảm nhảy roll; nếu cũng suy biến, chọn một trục khác không song song.
6. `RotateTowards` giới hạn **góc quay tối đa mỗi frame**; không tức thì quay thẳng về mục tiêu khi tốc độ hữu hạn.

Ví dụ giả định tọa độ là số hữu hạn; dữ liệu từ mạng/file hoặc phép tính tùy chỉnh có thể cần kiểm tra `float.IsNaN` và `float.IsInfinity` trước khi đưa vào rotation. Đừng dùng code này để trực tiếp điều khiển một `Rigidbody` động mà không tính đến solver vật lý.

**Điểm đánh đổi:** khi nhìn gần thẳng lên trời hoặc xuống đất, không tồn tại một đáp án roll duy nhất. Quy tắc giữ `transform.up` hiện tại giúp nhiều trường hợp mượt hơn, nhưng ở một đường chuyển động cắt qua “cực”, chuyển hướng trục up vẫn có thể gây thay đổi roll thấy được. Nếu camera hoặc turret cần hành vi đặc biệt tại cực, nên **chốt quy ước riêng** (ví dụ luôn giữ yaw khi pitch đạt giới hạn) thay vì kỳ vọng `LookRotation` tự định nghĩa ý đồ thiết kế.

## 6. Góc yaw bằng Atan2 và SignedAngle

Khi chỉ cần góc quay quanh Y, có thể tính trực tiếp từ hướng trên mặt phẳng XZ:

```csharp
Vector3 d = target.position - transform.position;
d.y = 0f;

if (d.sqrMagnitude > 0.0001f)
{
    float yawDegrees = Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg;
    Quaternion desired = Quaternion.Euler(0f, yawDegrees, 0f);
    transform.rotation = desired;
}
```

Hãy chú ý thứ tự đối số: **`Atan2(d.x, d.z)`** trong cách quy đổi này. Vì Unity dùng **+Z làm hướng forward mặc định**, dọc +Z là yaw 0°, dọc +X là yaw +90°.

Với ví dụ `d = (3, 0, 4)` ở mục 1:

```text
yaw = atan2(3, 4) × 180/π ≈ 36.87°
```

Một lựa chọn khác là `Vector3.SignedAngle` nếu cần đo góc có dấu giữa hai hướng **quanh một trục tham chiếu xác định**:

```csharp
float yaw = Vector3.SignedAngle(
    Vector3.forward, d.normalized, Vector3.up);
```

Đừng nhầm góc **Euler hiện tại** với hướng từ nhân vật tới mục tiêu. Khi tính góc mục tiêu, phải xuất phát từ `d`, không dùng `transform.eulerAngles.y` làm hướng mục tiêu.

## 7. Quay trong trò chơi 2D trên mặt phẳng XY

Trong 2D thông dụng, sprite di chuyển trên **XY**, camera nhìn dọc trục Z. Muốn mũi tên hoặc tàu vũ trụ hướng về mục tiêu, ta tính góc quanh **Z** bằng `Atan2(y, x)`.

Tạo `TargetFacing2D.cs` cho một sprite có phần đầu hướng theo **local +X**:

```csharp
using UnityEngine;

public sealed class TargetFacing2D : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0f)] private float turnSpeed = 270f;
    [SerializeField, Min(0.0001f)] private float minDistance = 0.01f;

    // 0° nếu hình được vẽ hướng local +X; -90° nếu hướng local +Y.
    [SerializeField] private float spriteAngleOffset = 0f;

    private void Update()
    {
        if (target == null)
            return;

        Vector2 delta = (Vector2)(target.position - transform.position);
        float epsilon = Mathf.Max(0.0001f, minDistance);

        if (delta.sqrMagnitude <= epsilon * epsilon)
            return;

        float angle = Mathf.Atan2(delta.y, delta.x) * Mathf.Rad2Deg;
        Quaternion desired = Quaternion.Euler(
            0f, 0f, angle + spriteAngleOffset);

        transform.rotation = Quaternion.RotateTowards(
            transform.rotation, desired, turnSpeed * Time.deltaTime);
    }
}
```

Nếu sprite ban đầu vẽ mũi tàu **hướng lên (+Y)**, để nhìn tới +X cần quay **−90°** quanh Z; vì vậy đặt `spriteAngleOffset = -90`. Đây là hiệu chỉnh **quy ước chiều của hình ảnh**, không phải cách xử lý vector suy biến.

Với game 2D dùng `Rigidbody2D` động, nên tính góc mục tiêu từ vị trí vật lý và thực hiện thay đổi rotation theo thiết kế vật lý, thường qua `Rigidbody2D.MoveRotation` trong `FixedUpdate` cho chuyển động kiểu kinematic, hoặc thông qua mô-men xoắn khi cần phản ứng lực. Đừng kết hợp thay đổi `transform.rotation` trong `Update` với hệ solver đang điều khiển cùng vật thể nếu không có quy tắc ưu tiên.

## 8. Xoay mượt: tốc độ góc và nội suy

Hai lựa chọn phổ biến có ý nghĩa khác nhau:

| Phương pháp | Ý nghĩa tham số | Hành vi |
| --- | --- | --- |
| `Quaternion.RotateTowards(current, target, angleStep)` | `angleStep` là số **độ tối đa** trong một lần cập nhật. | Phù hợp để quay với giới hạn độ/giây. |
| `Quaternion.Slerp(start, end, t)` | `t` là tiến độ nội suy (0 → 1). | Phù hợp với chuyển động được lập kế hoạch theo một khoảng thời gian. |

Để quay tối đa **90 độ/giây** trong `Update`:

```csharp
transform.rotation = Quaternion.RotateTowards(
    transform.rotation,
    desiredRotation,
    90f * Time.deltaTime);
```

Để một animation từ hướng `start` đến hướng `end` kéo dài đúng **0,5 giây gameplay** (về mặt tiến độ), có thể tăng `elapsed` bằng `Time.deltaTime` rồi dùng `Quaternion.Slerp(start, end, Mathf.Clamp01(elapsed / 0.5f))`. Không lấy hướng hiện tại làm `start` mới ở **mọi frame** nếu mục tiêu là hoàn tất đúng thời gian cố định; đó sẽ là một kiểu tiến dần theo tỉ lệ, không phải nội suy theo tiến độ được định trước.

Khi mục tiêu di chuyển, `RotateTowards` thường dễ kiểm soát hơn vì mỗi frame có thể tính lại hướng và vẫn giới hạn tốc độ góc. Nếu mục tiêu mất đi, hãy quyết định giữ góc, trở về hướng ban đầu hay chuyển sang mục tiêu khác; đây là quyết định gameplay, không phải lỗi của phép toán.

## 9. Transform, Rigidbody và không gian tọa độ

Những script `TargetFacing3D`/`TargetFacing2D` ở trên cập nhật `Transform` trực tiếp. Cách này phù hợp với pivot, mesh hiển thị, icon, camera phụ hoặc đối tượng không chịu vật lý động. Với nhân vật dùng `Rigidbody` hoặc `Rigidbody2D`, phải cân nhắc:

- **Không dùng hai bộ điều khiển cùng quyết định rotation**: ví dụ physics solver xoay Rigidbody nhưng script lại ghi đè `transform.rotation` mỗi `Update`.
- Tính toán hướng và cập nhật vật lý theo `FixedUpdate` hoặc kiến trúc motor rõ ràng khi đối tượng cần tuân theo va chạm và nội suy.
- Với đối tượng kinematic cần đổi góc theo vật lý, API `Rigidbody.MoveRotation`/`Rigidbody2D.MoveRotation` có thể phù hợp; với vật thể dynamic cần phản ứng lực, cân nhắc mô-men xoắn và ràng buộc rotation.
- Khi pivot chỉ dùng để xoay **hình ảnh/tháp pháo** trên Rigidbody, có thể tách một GameObject con cho phần hình ảnh quay riêng, tránh thay đổi orientation của toàn bộ body/collider.

Nếu mục tiêu và vật thể có **cha khác nhau**, lấy hiệu của hai `position` world để tránh nhầm local space. Nếu chỉ có `localPosition`, hai giá trị local không thể trừ trực tiếp trừ khi chúng được biểu diễn trong **cùng một hệ tọa độ**. Có thể dùng `TransformPoint` và `InverseTransformPoint` khi phải đổi hệ.

Với hierarchy có **scale không đều**, đặc biệt khi các cấp cha xoay khác nhau, hãy kiểm tra hướng hiển thị thực tế của mesh và camera; quy ước forward của một pivot và trục hình học nhìn thấy có thể không còn trực quan như một GameObject gốc scale (1,1,1).

## 10. Bài thực hành: tháp pháo theo dõi mục tiêu

**Bối cảnh:** scene 3D có một tháp pháo đặt trên sàn và một mục tiêu có thể kéo bằng công cụ Move. Tháp pháo chỉ quay ngang theo Y, sau đó thử chế độ Full 3D. Không dùng package ngoài hoặc hệ điều khiển vật lý đặc biệt.

**Các bước:**

1. Tạo Empty GameObject `TurretPivot` tại **(2, 0, 3)**. Đặt một Cube hoặc mesh làm con, điều chỉnh hình sao cho phần “mặt trước” của pivot ứng với **local +Z**.
2. Tạo Sphere tên `Target` ở **(5, 0, 7)**.
3. Gắn `TargetFacing3D` lên `TurretPivot`; kéo Sphere vào ô `Target`. Đặt `Yaw Only = true`, `Turn Speed = 90`, `Min Direction Length = 0.01`.
4. Play, quan sát pivot quay về mục tiêu. Đối chiếu hướng mong đợi khoảng **36,87° yaw** (theo ví dụ số) nếu pivot bắt đầu với rotation world bằng 0 và không có cha làm lệch hệ tọa độ.
5. Thử đưa `Target` tới **(2, 0, 3)** trùng vị trí pivot. Pivot phải **giữ hướng cuối**, không nhảy về góc 0 hay ghi lỗi LookRotation.
6. Đưa mục tiêu tới **(2, 5, 3)** (thẳng phía trên pivot). Ở chế độ Yaw Only, hình chiếu xuống XZ bằng 0, nên pivot **giữ yaw trước đó**.
7. Bỏ chọn `Yaw Only`, giữ mục tiêu phía trên. Pivot có thể ngẩng lên để nhìn mục tiêu; quan sát hành vi khi tiếp tục kéo mục tiêu qua hướng ngay trên đỉnh. Chế độ Full 3D sử dụng trục up dự phòng khi cần.
8. Kéo mục tiêu đi rất gần pivot nhưng không trùng hẳn và thay đổi nhẹ vị trí. Thử tăng/giảm ngưỡng `Min Direction Length` để xem cách hạn chế rung hướng.
9. Tạo một scene 2D riêng với sprite quay về mục tiêu, gắn `TargetFacing2D` và kiểm tra `spriteAngleOffset` theo chiều vẽ sprite.

### Bảng đối chiếu nhanh

Giả sử `TurretPivot` ở (2,0,3), không có cha, `Yaw Only = true`:

| World position của Target | Vector world tới mục tiêu | Hướng quay mong đợi |
| --- | --- | --- |
| (5,0,7) | (3,0,4) | Yaw ≈ 36,87°. |
| (2,0,8) | (0,0,5) | Yaw = 0° (+Z). |
| (7,0,3) | (5,0,0) | Yaw = 90° (+X). |
| (2,0,3) | (0,0,0) | Không có hướng mới; giữ rotation trước đó. |
| (2,5,3) | (0,5,0), hình chiếu XZ = (0,0,0) | Giữ yaw trước đó trong chế độ Yaw Only. |

**Chỉ số để tự kiểm tra:** không xuất hiện log lỗi vì vector zero; pivot không giật qua lại khi target đi rất gần; góc quay thay đổi có giới hạn bởi `turnSpeed × Time.deltaTime`; mesh thực sự hướng đúng phía mục tiêu sau khi xác định trục +Z; không điều khiển xoay Rigidbody dynamic bằng cách ghi Transform liên tục.

## 11. Sai lầm thường gặp

| Lỗi | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Vật thể quay ra xa mục tiêu | Lấy `transform.position - target.position`. | Đổi thành `target.position - transform.position`. |
| Gặp lỗi khi hai object trùng vị trí | Chuẩn hóa hoặc `LookRotation` với vector zero. | Kiểm tra `sqrMagnitude` bằng ngưỡng epsilon trước. |
| Nhân vật trên sàn ngẩng đầu theo mục tiêu trên cao | Tính hướng 3D dù chỉ muốn quay yaw. | Chiếu vector xuống mặt phẳng XZ. |
| Hướng bị lật khi nhìn thẳng lên/xuống | `forward` gần song song với `up`, roll không được xác định rõ. | Giữ up hợp lệ trước hoặc dùng trục dự phòng; giới hạn pitch nếu phù hợp. |
| Sprite 2D nhìn lệch 90° | Hình vẽ hướng +Y nhưng công thức giả định +X. | Hiệu chỉnh trục sprite hoặc offset góc tương ứng. |
| Quay mượt nhưng không đúng thời lượng | Dùng `Slerp(current, target, speed * deltaTime)` mỗi frame như một timer cố định. | Dùng tiến độ `elapsed/duration` hoặc `RotateTowards` nếu muốn tốc độ góc. |
| Rotation không ổn định khi có Rigidbody | Cả physics và script cùng ghi rotation. | Quy định một hệ thống điều khiển chính, cập nhật theo nhịp phù hợp. |
| Cùng số `localPosition` nhưng hướng thế giới sai | Trừ tọa độ local thuộc hai cha khác nhau. | Quy đổi cùng không gian rồi mới tính vector. |

## 12. Tự kiểm tra

Hãy trả lời trước khi xem phần đối chiếu:

1. Muốn vector từ A tới B, ta lấy `A - B` hay `B - A`?
2. Tại sao không nên gọi `Quaternion.LookRotation` khi khoảng cách đến mục tiêu gần 0?
3. Với nhân vật chỉ được xoay quanh Y, vì sao mục tiêu nằm thẳng phía trên không xác định một hướng yaw mới?
4. `Quaternion.LookRotation(forward, up)` dùng `up` để giải quyết điều gì ngoài hướng nhìn?
5. Với `d = (0,0,5)`, yaw là bao nhiêu? Với `d = (5,0,0)` thì sao?
6. Vì sao sprite vẽ hướng local +Y thường cần góc offset −90° khi dùng `Atan2(delta.y, delta.x)`?
7. `RotateTowards` và `Slerp` khác nhau ra sao về đơn vị tham số?
8. Với kẻ địch dùng Rigidbody động, vì sao cần cân nhắc trước khi gán `transform.rotation` trong `Update`?

**Gợi ý đối chiếu:**

1. Lấy **`B - A`**.
2. Không có hướng duy nhất; chuẩn hóa vector rất nhỏ còn có thể tạo rung do sai số. Giữ hướng cũ hoặc dùng hướng dự phòng có chủ đích.
3. Vector chiếu xuống mặt phẳng XZ bằng 0; quay quanh Y không giúp phân biệt mục tiêu nằm phía trên hay phía dưới.
4. `up` giúp xác định cách định hướng trục lên và roll quanh vector nhìn; khi nó song song forward thì roll bị mơ hồ.
5. Lần lượt **0°** và **90°** quanh Y theo quy ước forward +Z.
6. Công thức `Atan2` cho góc từ +X; sprite hướng +Y có trục mặt trước lệch 90°, nên cần bù −90°.
7. `RotateTowards` nhận số độ tối đa được xoay trong bước đó; `Slerp` nhận tiến độ nội suy từ 0 đến 1.
8. Solver vật lý và script có thể tranh quyền xoay, ảnh hưởng va chạm/nội suy; chọn motor vật lý hoặc pivot hiển thị riêng tùy trách nhiệm.

**Ghi nhớ:** quay về mục tiêu luôn bắt đầu bằng **hướng = mục tiêu − vị trí hiện tại**, nhưng chỉ tạo rotation khi hướng đủ tin cậy. Xử lý vector gần 0, hình chiếu suy biến và trục up song song sẽ giúp nhân vật, tháp pháo và camera hoạt động ổn định trong scene Unity, kể cả khi mục tiêu di chuyển bất thường.
