# Chuyển đổi điểm, hướng và vector giữa các không gian trong Unity

## 1. Mục tiêu và bối cảnh

Khi phát triển trò chơi bằng **Unity**, một viên đạn cần xuất hiện tại nòng súng, nhân vật cần tiến theo hướng đang nhìn, camera theo dõi mục tiêu, và vật thể cần giữ đúng vị trí khi chuyển sang một GameObject cha khác. Những thao tác này liên quan đến `Transform` nhưng không dùng cùng một phép chuyển tọa độ. Một `Vector3` có thể biểu diễn **vị trí của điểm**, **vector độ dời** hoặc **hướng**; sai loại chuyển đổi có thể khiến prefab lệch vị trí, độ dài thay đổi ngoài ý muốn hay nhân vật chạy sai hướng khi cha bị scale.

Trong chương **GameObject và Transform**, bài này giúp bạn:

- Phân biệt local space, world space và hệ tọa độ của đối tượng cha.
- Chọn đúng `TransformPoint`, `TransformVector`, `TransformDirection` và các phép nghịch đảo.
- Hiểu vì sao position, rotation và scale ảnh hưởng khác nhau đến điểm, vector và hướng.
- Chuyển đổi dữ liệu giữa hai GameObject trong Hierarchy, sử dụng cho spawn, hướng ngắm, chuyển động và các ứng dụng 2D/3D.
- Tự kiểm tra kết quả bằng phép tính tay, script C# và Gizmos trong Unity Editor.

## 2. Local space, world space và các thuộc tính Transform

**World space** là hệ tọa độ chung của scene: `transform.position` là vị trí gốc của GameObject trong thế giới, `Vector3.up` luôn chỉ trục Y dương của thế giới.

**Local space** là hệ tọa độ gắn với một `Transform`: gốc local là `(0, 0, 0)` của nó, các trục local xoay theo đối tượng. Nếu GameObject có cha, `localPosition` và `localRotation` được hiểu tương đối với Transform cha; `localScale` là tỉ lệ tương đối theo trục local. Nếu không có cha, hệ tọa độ parent trùng với world space.

```text
Scene (world)
└── Player
    ├── Weapon
    │   └── Muzzle
    └── CameraAnchor
```

Nếu `Weapon.localPosition = (0, 1, 0)`, Weapon được đặt cách gốc Player 1 đơn vị theo trục Y của **Player**. Khi Player xoay, `Weapon.position` trong world sẽ đổi, dù `Weapon.localPosition` không đổi. Tương tự, Muzzle có local space riêng gắn với Weapon.

| Thuộc tính | Không gian | Ý nghĩa |
| --- | --- | --- |
| `position` | World | Vị trí gốc trong scene |
| `localPosition` | Local so với parent | Vị trí gốc tính trong hệ tọa độ cha |
| `rotation` | World | Góc xoay dưới dạng `Quaternion` |
| `localRotation` | Local so với parent | Góc xoay tương đối với cha |
| `localScale` | Local | Scale theo ba trục local |
| `forward` / `right` / `up` | World direction | Hướng của các trục local Z/X/Y sau khi xoay ra world |
| `lossyScale` | Giá trị world scale suy diễn | Có thể chỉ xấp xỉ khi các cấp cha xoay và scale không đồng nhất |

**Lưu ý:** `Vector3` chỉ chứa ba số thực, không lưu thông tin “local/world” hay “điểm/vector/hướng”. Người lập trình cần đặt tên biến và gọi API phản ánh đúng ý nghĩa đại lượng.

## 3. Ba loại đại lượng và cách Unity chuyển đổi

| Đại lượng | Translation (vị trí) | Rotation (xoay) | Scale | Local → world |
| --- | --- | --- | --- | --- |
| **Point** (tọa độ một điểm) | Có | Có | Có | `TransformPoint` |
| **Vector** (độ dời hoặc kích thước hình học) | Không | Có | Có | `TransformVector` |
| **Direction** (hướng di chuyển, hướng ngắm) | Không | Có | Không | `TransformDirection` |

Với một Transform không có cha, có thể hình dung điểm local được **scale rồi xoay, sau đó cộng vị trí world**. Vector local được scale rồi xoay, **không cộng vị trí**. Direction local chỉ được xoay, giữ nguyên độ dài đầu vào. Trong hierarchy phức tạp, Unity kết hợp các phép biến đổi của nhiều cấp; nếu cha có rotation đi cùng non-uniform scale, phép biến đổi hình học có thể chứa shear.

### 3.1. TransformPoint: chuyển điểm

`TransformPoint(localPoint)` biến vị trí của một điểm trong local space của Transform thành world point.

```csharp
// gun và projectile là các reference hợp lệ.
Vector3 muzzleLocal = new Vector3(0f, 0f, 1f);
Vector3 muzzleWorld = gun.TransformPoint(muzzleLocal);
projectile.transform.position = muzzleWorld;
```

Khi súng xoay hoặc scale, điểm spawn đổi theo. Nếu có sẵn GameObject con `MuzzleMarker` đánh dấu vị trí, có thể đọc trực tiếp `muzzleMarker.position` (tọa độ world) thay vì tính lại offset bằng tay.

### 3.2. TransformVector: chuyển vector có tính scale

`TransformVector(localVector)` áp dụng rotation và scale lên **độ dời**, không cộng translation.

```csharp
Vector3 localOffset = Vector3.right * 2f;
Vector3 worldOffset = platform.TransformVector(localOffset);
Vector3 worldEndPoint = platform.position + worldOffset;
```

Nếu `platform` không có cha, không xoay và scale X bằng 3, vector local `(2,0,0)` thành vector world `(6,0,0)`. Phép này phù hợp khi độ dời phản ánh kích thước hình học trong không gian đã scale.

### 3.3. TransformDirection: chuyển hướng không tính scale

`TransformDirection(localDirection)` chỉ xét rotation; position và scale không ảnh hưởng. Unity **giữ nguyên độ dài** đầu vào, không tự chuẩn hóa mọi hướng thành vector đơn vị.

```csharp
Vector3 worldForward = player.TransformDirection(Vector3.forward);
player.position += worldForward * speed * Time.deltaTime;
```

Đoạn cập nhật trên được đặt trong một phương thức cập nhật phù hợp; `player` là `Transform`, `speed` là biến `float` đã khai báo. Nếu đầu vào là `Vector3.forward` (độ dài 1), `worldForward` cũng có độ dài 1, bất kể scale của Player. `player.forward` là cách viết ngắn cho hướng world của trục local Z dương. Tương tự, `player.right` và `player.up` là hướng world của các trục X/Y local.

**Quy tắc chọn:** Muốn **tọa độ điểm** theo object, dùng `TransformPoint`; muốn **độ dời hình học** có scale, dùng `TransformVector`; muốn **hướng điều khiển** độc lập scale, dùng `TransformDirection`.

## 4. Chuyển world về local bằng InverseTransform

| Local → world | World → local | Loại dữ liệu |
| --- | --- | --- |
| `TransformPoint(localPoint)` | `InverseTransformPoint(worldPoint)` | Điểm |
| `TransformVector(localVector)` | `InverseTransformVector(worldVector)` | Vector độ dời |
| `TransformDirection(localDirection)` | `InverseTransformDirection(worldDirection)` | Hướng |

Ví dụ, xác định vị trí world của Target khi nhìn từ local space của Player:

```csharp
Vector3 targetInPlayer = player.InverseTransformPoint(target.position);
if (targetInPlayer.z > 0f)
{
    Debug.Log("Target nằm ở phía local +Z của Player.");
}
```

Giá trị `target.position` là **điểm world**. Sau khi chuyển, dấu của thành phần Z thể hiện phía trước/sau đối với mặt phẳng XY local của Player (nếu trò chơi quy ước hướng nhìn là local +Z). Khi chỉ cần **hướng** về Target, không nên nhầm điểm với độ dời:

```csharp
Vector3 toTargetWorld = target.position - player.position;
if (toTargetWorld.sqrMagnitude > 0.000001f)
{
    Vector3 toTargetLocal =
        player.InverseTransformDirection(toTargetWorld.normalized);
    // toTargetLocal là hướng trong hệ trục Player, không bị scale.
}
```

Hiệu hai vị trí world là một **vector**, không còn là điểm. `InverseTransformPoint` trên hiệu đó sẽ áp dụng translation sai ý nghĩa. Chọn `InverseTransformVector` nếu vector biểu diễn độ dời hình học tính cả scale, hoặc `InverseTransformDirection` nếu chỉ cần hướng.

## 5. Ví dụ số: vì sao ba phép cho kết quả khác nhau?

Tạo `Platform` **không có parent** với cấu hình sau:

```text
Position   = (10, 0, 0)
Rotation   = (0, 90, 0)   // Euler, xoay +90 độ quanh trục Y
Scale      = (2, 1, 1)
Local data = (1, 0, 0)
```

Trong Unity, xoay +90° quanh Y chuyển trục local +X thành trục world −Z. Kết quả xấp xỉ (sai số số thực nhỏ có thể xuất hiện):

| Lệnh trên Platform | Kết quả world | Cách hiểu |
| --- | --- | --- |
| `TransformPoint(new Vector3(1,0,0))` | `(10,0,-2)` | Scale local X lên 2, xoay về −Z rồi cộng position X = 10 |
| `TransformVector(new Vector3(1,0,0))` | `(0,0,-2)` | Scale và xoay, không cộng position |
| `TransformDirection(new Vector3(1,0,0))` | `(0,0,-1)` | Chỉ xoay, giữ độ dài 1 |
| `InverseTransformPoint(new Vector3(10,0,-2))` | `(1,0,0)` | Đưa world point trở về local |
| `InverseTransformVector(new Vector3(0,0,-2))` | `(1,0,0)` | Đưa world vector trở về local |
| `InverseTransformDirection(new Vector3(0,0,-1))` | `(1,0,0)` | Đưa world direction trở về local |

Nếu đổi Scale X thành **4**, `TransformPoint` và `TransformVector` tạo độ dời theo −Z gấp đôi, còn `TransformDirection` tiếp tục trả `(0,0,-1)`. Đây là cách dễ nhất để phân biệt kích thước hình học và hướng đơn vị.

## 6. Demo trong Unity: in kết quả và quan sát Gizmos

Tạo tệp `SpaceConversionProbe.cs`, đặt lớp sau trong đó:

```csharp
using UnityEngine;

namespace MiniRunner.Transforms
{
    public sealed class SpaceConversionProbe : MonoBehaviour
    {
        [SerializeField] private Transform _reference;
        [SerializeField] private Transform _target;
        [SerializeField] private Vector3 _localPoint = Vector3.right;
        [SerializeField] private Vector3 _localVector = Vector3.right;

        [ContextMenu("Print Space Conversions")]
        private void PrintConversions()
        {
            if (_reference == null || _target == null)
            {
                Debug.LogWarning("Gán Reference và Target trong Inspector.", this);
                return;
            }

            Vector3 worldPoint = _reference.TransformPoint(_localPoint);
            Vector3 worldVector = _reference.TransformVector(_localVector);
            Vector3 worldDirection = _reference.TransformDirection(_localVector);
            Vector3 targetInLocal =
                _reference.InverseTransformPoint(_target.position);

            Debug.Log($"World point: {worldPoint}", this);
            Debug.Log($"World vector: {worldVector}", this);
            Debug.Log($"World direction: {worldDirection}", this);
            Debug.Log($"Target point in reference local: {targetInLocal}", this);
        }

        private void OnDrawGizmosSelected()
        {
            if (_reference == null)
            {
                return;
            }

            Vector3 origin = _reference.position;
            Vector3 point = _reference.TransformPoint(_localPoint);
            Vector3 vector = _reference.TransformVector(_localVector);
            Vector3 direction = _reference.TransformDirection(_localVector);

            Gizmos.color = Color.yellow; // Từ gốc tới điểm world.
            Gizmos.DrawSphere(point, 0.12f);
            Gizmos.DrawLine(origin, point);

            Gizmos.color = Color.cyan; // Vector chịu scale.
            Gizmos.DrawLine(origin, origin + vector);

            Gizmos.color = Color.green; // Direction không chịu scale.
            Gizmos.DrawLine(origin, origin + direction);
        }
    }
}
```

Thao tác trong Unity Editor:

1. Tạo scene mới; thêm hai GameObject `Platform` và `Target`, để cả hai ở root của Hierarchy.
2. Đặt Platform Position `(10,0,0)`, Rotation `(0,90,0)`, Scale `(2,1,1)`. Đặt Target Position `(10,0,-2)`.
3. Tạo GameObject `ConversionDebug`, gắn `SpaceConversionProbe` và kéo Transform của Platform và Target vào hai field tương ứng.
4. Để `Local Point` và `Local Vector` bằng `(1,0,0)`. Mở menu ngữ cảnh component rồi chạy **Print Space Conversions**; xem kết quả trong Console.
5. Chọn ConversionDebug trong Scene view; bật **Gizmos** nếu chưa bật. Đường màu vàng đi tới point, màu cyan thể hiện vector, màu xanh lá thể hiện direction.
6. Đổi Scale X của Platform thành 4, chạy lại lệnh và so sánh độ dài của các đoạn. Tiếp tục thử đặt Platform dưới một parent có rotation/scale khác 1.

Script được dùng để quan sát các phép chuyển đổi, không điều khiển gameplay. Vì `OnDrawGizmosSelected` chỉ dùng để vẽ khi object được chọn, không cần `Debug.Log` trong `Update` ở mỗi frame.

## 7. Đổi tọa độ giữa hai Transform

Muốn chuyển **điểm** từ local space của A sang local space của B, hãy đi qua world space:

```csharp
// A và B là các Transform tham chiếu hợp lệ.
Vector3 pointInA = new Vector3(1f, 0f, 0f);
Vector3 pointInWorld = A.TransformPoint(pointInA);
Vector3 pointInB = B.InverseTransformPoint(pointInWorld);
```

```mermaid
flowchart LR
    A["Point trong local A"] -->|"A.TransformPoint"| W["Point trong world"]
    W -->|"B.InverseTransformPoint"| B["Point trong local B"]
```

Đối với **vector độ dời**, thay cặp bằng `A.TransformVector` và `B.InverseTransformVector`. Đối với **hướng**, thay bằng `A.TransformDirection` và `B.InverseTransformDirection`. Không trộn `TransformPoint` với `InverseTransformDirection` vì sẽ thêm hoặc bỏ ảnh hưởng translation/scale không đúng đại lượng.

### 7.1. Spawn theo socket của prefab

Nếu nòng súng có socket `muzzle`, để tạo đạn cách socket 0,2 **đơn vị local** theo trục +Z:

```csharp
Vector3 localSpawnOffset = new Vector3(0f, 0f, 0.2f);
Vector3 spawnWorld = muzzle.TransformPoint(localSpawnOffset);
projectile.transform.position = spawnWorld;
projectile.transform.rotation = muzzle.rotation;
```

Nếu khoảng cách spawn bắt buộc là **0,2 đơn vị world**, bất kể scale của nòng súng:

```csharp
Vector3 spawnWorld = muzzle.position + muzzle.forward * 0.2f;
```

Hai cách cho kết quả khác nhau khi hierarchy có scale ảnh hưởng trục local Z. Vì vậy cần chọn theo yêu cầu khoảng cách của trò chơi.

### 7.2. So hướng của A và B

```csharp
Vector3 aForwardWorld = A.TransformDirection(Vector3.forward);
Vector3 aForwardInB = B.InverseTransformDirection(aForwardWorld);
```

`aForwardInB` là hướng local +Z của A khi biểu diễn theo trục local của B. Dùng cách này cho việc điều chỉnh hướng AI, so góc giữa hai vật thể hoặc xử lý điều khiển theo hệ tọa độ camera.

## 8. Hierarchy, scale và những lỗi thường gặp

### 8.1. Đổi parent

```csharp
child.SetParent(newParent, true);  // Yêu cầu giữ world transform.
child.SetParent(newParent, false); // Giữ local transform, world có thể đổi.
```

`SetParent(newParent, true)` thay đổi các giá trị local để giữ world position/rotation/scale trong phạm vi Unity có thể biểu diễn. `SetParent(newParent, false)` giữ các giá trị local tương đối nhưng world position/rotation/scale có thể đổi do parent mới. Với hierarchy có rotation kết hợp non-uniform scale, hình học có thể xuất hiện shear và không phải mọi world transform đều có thể giữ nguyên tuyệt đối chỉ bằng local TRS.

### 8.2. Scale không đồng nhất, scale âm và normal

`TransformPoint` và `TransformVector` tính scale cả ở cha; `TransformDirection` chỉ tính rotation, không phản chiếu/kéo dãn theo scale âm. Khi một mesh bị phản chiếu do scale âm, hãy phân biệt **hướng xoay của Transform** với **hướng thực của hình học đã phản chiếu**. Không cố phục hồi mọi phép biến đổi bằng phép nhân thủ công với `lossyScale`: trong hierarchy phức tạp, ma trận `localToWorldMatrix` và `worldToLocalMatrix` chứa thông tin hình học đầy đủ hơn.

Đối với **normal** của bề mặt trong trường hợp scale không đồng nhất, phép chuyển chuẩn dùng ma trận nghịch đảo chuyển vị (inverse transpose), không đồng nhất với cách chuyển vector độ dời. Khi làm shader hoặc xử lý mesh nâng cao, cần áp dụng phương pháp normal phù hợp.

### 8.3. Bảng lỗi phổ biến

| Biểu hiện / cách viết | Nguyên nhân | Hướng sửa |
| --- | --- | --- |
| `transform.position + localPoint` cho kết quả sai | Bỏ qua rotation và scale của Transform | `transform.TransformPoint(localPoint)` |
| `TransformPoint(Vector3.forward)` dùng làm hướng đi | Đã cộng translation vào một hướng | `TransformDirection(Vector3.forward)` hoặc `transform.forward` |
| Dùng `TransformDirection` cho độ dời có tính scale | Kích thước hình học bị bỏ scale | `TransformVector(localOffset)` |
| `worldPoint - transform.position` dùng làm local point | Chưa đảo rotation và scale | `InverseTransformPoint(worldPoint)` |
| Cập nhật `localPosition` bằng world velocity trực tiếp | Trộn không gian cha và world | Dùng `position` trong world hoặc chuyển world vector sang local của parent |
| Dùng `Vector3.forward` khi muốn hướng đang nhìn của Player | `Vector3.forward` cố định theo world | `player.forward` |
| `Normalize` vector bằng 0 rồi dùng như hướng hợp lệ | Không có hướng xác định | Kiểm tra `sqrMagnitude` với ngưỡng phù hợp |
| Dùng `TransformVector` để tính vận tốc 3 world unit/s nhưng parent bị scale | Scale làm đổi độ dài | Dùng `TransformDirection` trên hướng đơn vị |

Trong vật lý Unity, nhiều API như `Physics.Raycast` nhận origin và direction **trong world space**. Khi ray bắt đầu ở local offset của đối tượng, dùng `TransformPoint` cho origin; khi ray đi theo trục local, dùng `TransformDirection` cho hướng. Điều này cũng hữu ích khi kết hợp rigidbody, collider và hiệu ứng.

## 9. Liên hệ world space, camera space và screen space

Ngoài hệ tọa độ Transform, camera có phép chiếu từ **world** sang **screen** (pixel):

```csharp
// cam và enemyTransform đã được gán hợp lệ.
Vector3 screenPoint = cam.WorldToScreenPoint(enemyTransform.position);
if (screenPoint.z > 0f)
{
    // screenPoint.x/y là vị trí pixel trên màn hình.
    // Chuyển tiếp sang hệ tọa độ UI phù hợp với Canvas.
}
```

`Camera.WorldToScreenPoint` đổi world point sang tọa độ screen; thành phần z là khoảng cách của điểm theo hướng nhìn camera. Phép ngược `Camera.ScreenToWorldPoint` cần giá trị z/distance phù hợp, nhất là với camera perspective. Để lấy điểm dưới con trỏ chuột trên mặt đất, thông thường dùng `ScreenPointToRay` rồi tìm giao với mặt phẳng hoặc collider; không thể tùy ý gán z = 0 và kỳ vọng thu được đúng điểm trên mặt phẳng chơi.

Với UI `RectTransform`, còn có không gian riêng của Canvas. Khi đưa tọa độ screen vào UI, cần cân nhắc render mode, camera UI và các API chuyển screen/local UI phù hợp, thay vì gán trực tiếp pixel vào `localPosition`.

## 10. Thực hành và tự đối chiếu

**Bối cảnh:** Một Robot có Position world `(10,0,0)`, Rotation Euler `(0,90,0)`, Scale `(2,1,1)` và chưa có parent. Cảm biến đặt tại local point `(1,0,0)`. Robot cần tiến theo hướng local +X với tốc độ **3 đơn vị world/giây**, không phụ thuộc scale.

**Đề bài:**

1. Tính tọa độ world của cảm biến và nêu rõ API thích hợp.
2. Tính world vector và world direction từ local `(1,0,0)`; giải thích vì sao độ dài khác nhau.
3. Viết một dòng C# để cập nhật `robot.position` theo hướng +X local và tốc độ 3 đơn vị world/giây bằng `Time.deltaTime`.
4. Chuyển world point `(10,0,-2)` thành local point của Robot.
5. Giả sử `Spawner` là Transform khác. Viết phép chuyển một local point của Robot thành local point của Spawner.
6. Thử thay Scale X thành 4, chạy `SpaceConversionProbe`, ghi lại phép nào đổi và phép nào giữ nguyên. Sau đó thêm parent có xoay và non-uniform scale để đối chiếu.

**Tự đối chiếu:**

- `robot.TransformPoint(new Vector3(1,0,0))` trả `(10,0,-2)`.
- `robot.TransformVector(Vector3.right)` trả `(0,0,-2)`; `robot.TransformDirection(Vector3.right)` trả `(0,0,-1)`.
- `robot.position += robot.TransformDirection(Vector3.right) * 3f * Time.deltaTime;` nếu không có hệ thống vật lý khác điều khiển chuyển động.
- `robot.InverseTransformPoint(new Vector3(10,0,-2))` trả `(1,0,0)`.
- `spawner.InverseTransformPoint(robot.TransformPoint(localPoint))` chuyển điểm local Robot sang local Spawner.
- Khi Scale X tăng từ 2 lên 4, điểm và vector chịu scale theo X local sẽ đổi; direction chỉ phụ thuộc rotation nên không đổi.

## 11. Ghi nhớ và tài liệu tham khảo

**Point** có position, rotation và scale; **vector độ dời** có rotation và scale; **direction** chỉ có rotation. Mỗi loại có cặp API thuận/nghịch:

- `TransformPoint` / `InverseTransformPoint` cho **tọa độ điểm**.
- `TransformVector` / `InverseTransformVector` cho **vector độ dời có scale**.
- `TransformDirection` / `InverseTransformDirection` cho **hướng không phụ thuộc scale**.

Hãy ghi rõ hệ tọa độ nguồn/đích trong tên biến và kiểm tra parent trước khi sử dụng. Đây là nền tảng để đặt prefab đúng vị trí, tạo đạn, điều khiển GameObject, dựng camera và tích hợp hệ thống vật lý/hình ảnh trong game Unity.

### Tài liệu Unity chính thức

- [Transform.TransformPoint — Scripting API](https://docs.unity3d.com/ScriptReference/Transform.TransformPoint.html)
- [Transform.TransformVector — Scripting API](https://docs.unity3d.com/ScriptReference/Transform.TransformVector.html)
- [Transform.TransformDirection — Scripting API](https://docs.unity3d.com/ScriptReference/Transform.TransformDirection.html)
- [Transform.InverseTransformPoint — Scripting API](https://docs.unity3d.com/ScriptReference/Transform.InverseTransformPoint.html)
- [Transform.InverseTransformVector — Scripting API](https://docs.unity3d.com/ScriptReference/Transform.InverseTransformVector.html)
- [Transform.InverseTransformDirection — Scripting API](https://docs.unity3d.com/ScriptReference/Transform.InverseTransformDirection.html)
- [Camera.WorldToScreenPoint — Scripting API](https://docs.unity3d.com/ScriptReference/Camera.WorldToScreenPoint.html)
